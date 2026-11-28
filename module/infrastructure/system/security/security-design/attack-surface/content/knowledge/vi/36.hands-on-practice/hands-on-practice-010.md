# Đóng một endpoint không cần thiết

## Mục tiêu thực hành

Endpoint không còn phục vụ nhu cầu nghiệp vụ vẫn có thể tạo điểm vào cho người dùng, service hoặc hệ thống bên ngoài. Một route cũ có thể còn được công bố qua API gateway, ingress, load balancer, reverse proxy hoặc cấu hình cloud; một endpoint nội bộ có thể vẫn được gọi bởi job theo lịch hoặc tích hợp ít hoạt động. Nếu đóng vội mà chưa xác định consumer, thay đổi có thể gây gián đoạn. Nếu chỉ xóa route ở một lớp, đường truy cập có thể vẫn tồn tại ở lớp khác.

Bài thực hành này hướng dẫn xử lý một endpoint được xác định là không còn cần thiết: xác minh phạm vi và owner, tìm consumer, đánh giá tác động, lập kế hoạch thay đổi, đóng endpoint theo từng lớp, kiểm tra các đường truy cập và cập nhật inventory. Mục tiêu là giảm bề mặt tấn công mà vẫn duy trì dịch vụ hợp lệ và có thể khôi phục khi phát hiện phụ thuộc bị bỏ sót.

Sau bài học, người học có thể:

- Xác định endpoint ứng viên cần đóng dựa trên inventory và bằng chứng sử dụng.
- Truy vết consumer, phụ thuộc, quyền và dữ liệu liên quan.
- Phân biệt endpoint không cần thiết với endpoint ít được gọi hoặc chỉ dùng theo chu kỳ.
- Thiết kế kế hoạch đóng có phê duyệt, kiểm soát tác động và phương án rollback.
- Thực hiện thay đổi ở đúng lớp triển khai và xác minh endpoint không còn truy cập được.
- Cập nhật baseline, tài liệu, cảnh báo và bằng chứng sau khi hoàn tất.

## 1. Phạm vi và nguyên tắc thực hành

Thực hiện bài tập trên môi trường lab hoặc hệ thống mà nhóm có quyền quản lý. Chọn một endpoint cụ thể đã được owner xác nhận là không còn mục đích sử dụng. Không tự ý đóng endpoint production, endpoint của đối tác hoặc endpoint thuộc hệ thống khác khi chưa có phê duyệt và kế hoạch thay đổi.

Một endpoint có thể được biểu diễn ở nhiều lớp:

| Lớp | Ví dụ | Việc cần xác minh |
|---|---|---|
| Ứng dụng | Route trong controller, handler hoặc router | Route còn được đăng ký và có consumer không? |
| API gateway | Host/path/method và upstream mapping | Có route, policy hoặc version cũ không? |
| Ingress/reverse proxy | Virtual host, path rule và backend | Có đường công bố khác tới cùng service không? |
| Load balancer | Listener, target group và health check | Listener có phục vụ endpoint này hay dùng chung nhiều route? |
| Cloud/network | Function URL, firewall, security group và route | Có đường truy cập trực tiếp bypass gateway không? |
| DNS/certificate | Hostname và record liên quan | Hostname có còn cần cho dịch vụ khác không? |
| Consumer | Web/mobile client, batch job, partner hoặc service | Có caller hợp lệ còn hoạt động không? |

Đóng endpoint không nhất thiết đồng nghĩa xóa toàn bộ service hoặc hostname. Phải xác định chính xác đối tượng cần loại bỏ và các tài nguyên dùng chung trước khi thay đổi.

## 2. Chọn endpoint ứng viên

Tạo danh sách endpoint có dấu hiệu không còn cần thiết. Nguồn phát hiện có thể gồm:

- Inventory/API catalog ghi trạng thái deprecated hoặc không có owner.
- Access log và telemetry không ghi nhận request trong khoảng thời gian quan sát.
- Source code hoặc cấu hình chứa route cũ không còn tài liệu nghiệp vụ.
- Gateway/ingress còn route trỏ đến service đã ngừng vận hành.
- DNS hoặc listener còn tồn tại sau khi migration hoàn tất.
- Owner xác nhận chức năng đã được thay thế hoặc tích hợp đã chấm dứt.
- Kết quả review attack surface cho thấy endpoint mở rộng quyền truy cập không cần thiết.

Không dùng riêng việc “không thấy traffic” để kết luận endpoint vô dụng. Endpoint có thể chỉ được gọi vào cuối kỳ, trong quy trình khẩn cấp, khi đối soát hoặc bởi consumer theo mùa. Xác định thời gian quan sát đủ bao phủ chu kỳ nghiệp vụ và kiểm tra log có đầy đủ trước khi đưa ra quyết định.

Ví dụ endpoint ứng viên trong lab:

```text
Service: customer-profile
Environment: staging
Endpoint: GET /v1/customer/export-preview
Exposure: internal
Owner: customer-platform
Last observed request: 120 days ago
Documented replacement: GET /v2/customers/{id}/export
Candidate reason: old route appears superseded
```

Thông tin này chỉ tạo giả thuyết. Trước khi đóng, cần xác nhận route cũ không còn consumer, không được dùng bởi quy trình dự phòng và không còn phụ thuộc ở các môi trường khác.

## 3. Xác minh danh tính endpoint và owner

Chuẩn hóa định danh endpoint để tránh nhầm với route tương tự. Ghi hostname, path pattern, method, protocol, API version, environment, gateway, upstream và service ID. Với route có tham số, dùng mẫu đường dẫn thay vì một ID cụ thể.

Xác nhận owner ở cả hai phía:

- **Provider owner:** nhóm chịu trách nhiệm ứng dụng hoặc service cung cấp endpoint.
- **Consumer owner:** nhóm sở hữu client, job, integration hoặc service đang gọi endpoint.

Nếu endpoint có nhiều owner hoặc thuộc nền tảng dùng chung, chỉ định người điều phối thay đổi và người phê duyệt cuối cùng. Kiểm tra change record, API catalog, repository, cấu hình IaC và cloud resource để xác nhận đối tượng chính xác. Không dùng tên route đơn lẻ làm căn cứ xóa vì nhiều service có thể dùng cùng path.

## 4. Tìm consumer và phụ thuộc

Truy vết ai đang gọi endpoint và endpoint phụ thuộc vào thành phần nào. Kết hợp các nguồn:

| Nguồn | Cách tìm phụ thuộc |
|---|---|
| Access log/API gateway | Caller identity, client ID, source, method, path và thời điểm |
| Service mesh/network flow | Workload gọi, workload nhận và quan hệ kết nối |
| Application telemetry | Trace, span, request ID và tên operation |
| Repository/source code | URL, SDK, route reference, feature flag và integration config |
| CI/CD và scheduler | Job định kỳ, pipeline, smoke test và automation |
| API consumer catalog | Consumer được đăng ký và owner liên hệ |
| Partner/integration record | Webhook, callback, hợp đồng và lịch chuyển đổi |
| Support/operations runbook | Endpoint dùng trong hỗ trợ, khẩn cấp hoặc phục hồi |

Lập danh sách consumer đã xác nhận, consumer có khả năng tồn tại và consumer chưa rõ. Ghi bằng chứng, khoảng thời gian quan sát và độ tin cậy. Nếu log không có caller identity hoặc chỉ lưu một phần traffic, đánh dấu đây là điểm mù và bổ sung xác minh với owner.

Kiểm tra cả phụ thuộc gián tiếp: một endpoint có thể được gọi bởi gateway, gateway gọi service khác, hoặc job nội bộ dùng endpoint để tạo dữ liệu cho quy trình tiếp theo. Kiểm tra retry, callback, webhook, cache, queue và cơ chế fallback. Đừng chỉ tìm các request đồng bộ.

## 5. Đánh giá rủi ro và tác động khi đóng

Trước khi thay đổi, trả lời các câu hỏi:

- Endpoint có public, partner, internal hay management exposure?
- Endpoint có truy cập dữ liệu nhạy cảm hoặc chức năng đặc quyền không?
- Có consumer hợp lệ, batch job hoặc quy trình khẩn cấp nào còn sử dụng không?
- Việc đóng có ảnh hưởng đến SLA, hợp đồng, đối soát, phục hồi hoặc hỗ trợ không?
- Có endpoint thay thế đã được triển khai và xác minh chưa?
- Endpoint có dùng chung hostname, listener, policy hoặc upstream với chức năng khác không?
- Có thể đóng theo từng giai đoạn và theo dõi lỗi không?
- Cần lưu bằng chứng nào trước khi thay đổi?

Đánh giá hai nhóm rủi ro cùng lúc: rủi ro khi giữ endpoint (điểm vào dư thừa, thiếu owner, policy cũ, nguy cơ bị khai thác) và rủi ro khi đóng (gián đoạn consumer, mất chức năng fallback, ảnh hưởng tích hợp). Ưu tiên đóng khi lợi ích giảm bề mặt tấn công đã rõ và phụ thuộc đã được giải quyết.

## 6. Lập kế hoạch đóng endpoint

Kế hoạch thay đổi cần có:

| Nội dung | Yêu cầu |
|---|---|
| Đối tượng | Hostname, path, method, version, environment và resource ID chính xác |
| Lý do | Bằng chứng endpoint không còn cần và rủi ro nếu giữ lại |
| Owner/approval | Provider owner, consumer owner và người phê duyệt |
| Phụ thuộc | Consumer đã xác nhận, chưa rõ và phương án chuyển đổi |
| Phạm vi thay đổi | Ứng dụng, gateway, ingress, load balancer, cloud hoặc DNS |
| Thời điểm | Cửa sổ thay đổi, chu kỳ nghiệp vụ và thời gian theo dõi |
| Kiểm tra trước/sau | Request hợp lệ, request bị chặn, log và health check |
| Rollback | Điều kiện kích hoạt và cách khôi phục cấu hình |
| Truyền thông | Nhóm bị ảnh hưởng, thông báo và đầu mối hỗ trợ |
| Bằng chứng | Baseline, cấu hình trước/sau, change ID và kết quả xác minh |

Nếu còn consumer hợp lệ, thông báo deprecation và chuyển consumer sang endpoint thay thế trước khi đóng. Với tích hợp đối tác, xác nhận thời điểm chuyển đổi và đầu mối liên hệ. Đối với endpoint public có rủi ro cao, có thể cần rút ngắn thời gian tồn tại nhưng vẫn phải tuân theo thẩm quyền và quy trình ứng phó đã được phê duyệt.

## 7. Thực hiện đóng theo từng lớp

Thực hiện trong cửa sổ đã duyệt và theo đúng thứ tự phụ thuộc. Một trình tự tham khảo:

1. **Đóng băng thay đổi liên quan:** tránh deploy đồng thời làm khó xác định nguyên nhân.
2. **Thông báo và chuyển consumer:** xác nhận client, job và tích hợp đã ngừng gọi route cũ hoặc dùng route thay thế.
3. **Gỡ route ở ứng dụng:** xóa đăng ký handler hoặc áp dụng cấu hình trả trạng thái phù hợp theo kế hoạch.
4. **Gỡ mapping ở gateway/ingress:** xóa route và policy riêng của endpoint sau khi xác nhận không dùng chung.
5. **Gỡ listener hoặc resource riêng:** chỉ thực hiện nếu listener/resource chỉ phục vụ endpoint đã đóng.
6. **Xử lý DNS/certificate:** chỉ gỡ record hoặc chứng thư khi xác nhận không phục vụ host hay service khác.
7. **Cập nhật policy mạng:** thu hồi rule hoặc đường truy cập chỉ dành cho endpoint này.
8. **Cập nhật inventory:** chuyển lifecycle sang retired/removed, lưu change ID và bằng chứng.

Không xóa một listener, hostname hoặc service dùng chung nếu chỉ một route không còn cần. Có thể chỉ cần gỡ route cụ thể và giữ hạ tầng phục vụ các endpoint khác. Thực hiện thay đổi qua pipeline/IaC hoặc cơ chế quản lý cấu hình chính thức để tránh drift và có thể rollback.

## 8. Ví dụ thao tác cấu hình trong lab

Giả sử một API gateway có route cũ:

```yaml
routes:
  - id: customer-export-preview-v1
    host: api-staging.example.test
    path: /v1/customer/export-preview
    methods: [GET]
    upstream: customer-profile
    auth_policy: employee-session
    owner: customer-platform
```

Sau khi owner xác nhận route đã được thay thế, change review có thể loại bỏ đúng entry này khỏi cấu hình được quản lý. Đây là ví dụ minh họa; cấu trúc thật phụ thuộc gateway và repository của tổ chức.

Trước khi áp dụng:

- Xác nhận route ID và host/path/method trùng với đối tượng được duyệt.
- Kiểm tra upstream còn phục vụ endpoint khác không.
- Kiểm tra policy `employee-session` có được route khác dùng chung không.
- Chạy validation cấu hình và review diff.
- Chuẩn bị phiên bản cấu hình trước thay đổi để rollback.

Sau khi deploy cấu hình mới, đọc trạng thái gateway thực tế và kiểm tra các route còn lại vẫn hoạt động. Không coi việc xóa một dòng cấu hình là bằng chứng endpoint đã biến mất khỏi mọi đường truy cập.

## 9. Xác minh endpoint đã được đóng

Kiểm tra từ nhiều lớp và nhiều nguồn quan sát:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Route trong application/router | Không còn đăng ký route cũ trong environment mục tiêu |
| API gateway/ingress | Không còn mapping cũ hoặc mapping trả hành vi từ chối đã định |
| Load balancer/proxy | Không còn rule riêng trỏ tới endpoint đã đóng |
| Cloud/network policy | Rule chỉ phục vụ endpoint đã được thu hồi; đường khác không bị ảnh hưởng |
| DNS/hostname | Chỉ gỡ record nếu không còn service nào phụ thuộc |
| Request từ nguồn hợp lệ cũ | Bị từ chối hoặc không còn route theo thiết kế |
| Request tới endpoint thay thế | Hoạt động và được xác thực/phân quyền đúng |
| Access log/telemetry | Không còn request hợp lệ tới route cũ sau giai đoạn chuyển đổi |
| Các endpoint dùng chung | Vẫn hoạt động bình thường |

Thực hiện request kiểm tra không gây side effect từ môi trường được phép. Kiểm tra response code và body, nhưng không dựa riêng vào 404 vì gateway có thể trả 404 chung trong khi backend vẫn truy cập trực tiếp. Nếu có backend bypass, xác minh từ các vùng mạng phù hợp theo kế hoạch.

Theo dõi log sau thay đổi trong khoảng thời gian bao phủ chu kỳ nghiệp vụ đã xác định. Nếu xuất hiện request tới route cũ, truy tìm caller và đánh giá đó là retry, consumer chưa chuyển đổi hay truy cập bất thường. Không tự động mở lại endpoint chỉ vì có request; xác minh owner và mục đích trước.

## 10. Rollback và xử lý phụ thuộc bị bỏ sót

Rollback cần có điều kiện rõ ràng, ví dụ consumer quan trọng bị lỗi, chức năng thay thế không đáp ứng yêu cầu hoặc thay đổi ảnh hưởng endpoint dùng chung. Khi kích hoạt:

- Ghi nhận tín hiệu lỗi, thời điểm và tác động.
- Khôi phục phiên bản cấu hình đã lưu hoặc triển khai phương án thay thế đã phê duyệt.
- Chỉ mở lại route trong phạm vi và thời gian cần thiết.
- Bảo đảm authentication, authorization, logging và giới hạn nguồn vẫn được áp dụng.
- Thông báo owner và người điều phối thay đổi.
- Điều tra phụ thuộc bị bỏ sót và lập kế hoạch đóng lại.

Nếu endpoint được mở lại tạm thời, đặt expiry, owner, source restriction và cảnh báo theo dõi. Ghi rõ lý do rollback và điều kiện thử lại. Không để trạng thái tạm thời trở thành cấu hình vĩnh viễn mà không qua review.

## 11. Ví dụ thực hành hoàn chỉnh

Nhóm nền tảng phát hiện endpoint `GET /v1/customer/export-preview` không có request trong 120 ngày. API catalog đánh dấu deprecated và tài liệu sản phẩm chỉ còn endpoint `/v2/customers/{id}/export`. Nhóm chưa kết luận ngay rằng route cũ không còn cần; họ kiểm tra log theo chu kỳ nghiệp vụ, trace, scheduler, source repository và danh sách consumer.

Owner xác nhận ứng dụng web đã chuyển sang v2, job đối soát không dùng route preview, và không có partner integration nào phụ thuộc. Nhóm kiểm tra route cũ chỉ được công bố qua gateway, không có listener hoặc backend riêng. Họ lập change record, thông báo nhóm hỗ trợ, chuẩn bị rollback và chạy kiểm tra cấu hình trong staging.

Sau khi gỡ route khỏi gateway và ứng dụng, nhóm kiểm tra request tới path cũ từ mạng nội bộ được phép và xác nhận không còn route. Endpoint v2 vẫn hoạt động với kiểm tra quyền theo customer object. Trong giai đoạn theo dõi, không xuất hiện consumer hợp lệ gọi route cũ; một request thử nghiệm từ scanner được phân loại và xử lý riêng. Inventory được cập nhật thành retired, change record đính kèm diff, kết quả kiểm tra và thời điểm xác minh.

Nếu phát hiện một batch job cũ vẫn gọi endpoint, nhóm sẽ dừng bước đóng tiếp theo, phối hợp owner chuyển job sang v2 hoặc loại bỏ job đã lỗi thời, rồi thực hiện lại kế hoạch sau khi xác minh. Điều này tránh làm gián đoạn quy trình nghiệp vụ do phụ thuộc ít được sử dụng.

## 12. Bằng chứng cần lưu

Lưu hồ sơ đủ để chứng minh endpoint được chọn đúng, thay đổi được phê duyệt và đường truy cập đã được loại bỏ:

- Inventory trước thay đổi với endpoint ID, host, path, method, owner và exposure.
- Bằng chứng sử dụng/không sử dụng cùng khoảng thời gian và giới hạn log.
- Danh sách consumer đã xác nhận và ý kiến owner.
- Đánh giá tác động, change approval và kế hoạch rollback.
- Diff source/IaC/gateway/ingress và release ID.
- Kết quả kiểm tra cấu hình trước/sau.
- Request test, response, log và nguồn kiểm tra.
- Theo dõi sau thay đổi và các request còn sót.
- Inventory cập nhật lifecycle, ngày đóng và người xác minh.

Không đưa token, cookie, dữ liệu khách hàng hoặc nội dung nhạy cảm vào báo cáo nếu không cần. Che thông tin định danh và lưu bằng chứng gốc trong kho được kiểm soát theo chính sách retention của tổ chức.

## 13. Chỉ số và tiêu chí hoàn tất

Một endpoint chỉ được coi là đóng hoàn tất khi có bằng chứng về cả thay đổi cấu hình và kết quả runtime. Các chỉ số có thể dùng:

| Chỉ số | Cách đánh giá |
|---|---|
| Endpoint retirement completion | Tỷ lệ endpoint được phê duyệt đóng và xác minh ở mọi lớp liên quan |
| Consumer confirmation coverage | Tỷ lệ consumer đã được xác nhận chuyển đổi hoặc ngừng sử dụng |
| Residual request count | Số request còn tới endpoint sau thời điểm đóng |
| Verification coverage | Tỷ lệ kiểm tra route, gateway, network và endpoint dùng chung đã hoàn tất |
| Rollback rate | Tỷ lệ thay đổi phải khôi phục do phụ thuộc hoặc tác động bị bỏ sót |
| Time to retire | Thời gian từ xác nhận không cần thiết đến khi endpoint được đóng và xác minh |
| Attack surface reduction | Số endpoint/exposure/route không cần thiết được loại bỏ có bằng chứng |

Tiêu chí hoàn tất tối thiểu:

- Owner và lý do đóng đã được xác nhận.
- Consumer đã được chuyển đổi hoặc xác nhận không còn cần.
- Thay đổi được phê duyệt và triển khai đúng phạm vi.
- Endpoint không còn được phục vụ qua các đường truy cập liên quan.
- Endpoint thay thế và chức năng dùng chung vẫn hoạt động.
- Không có lỗi nghiệp vụ chưa xử lý trong giai đoạn theo dõi.
- Inventory, tài liệu và bằng chứng đã được cập nhật.

## 14. Những lỗi thường gặp

- **Đóng chỉ vì không có traffic gần đây:** bỏ sót batch, tác vụ theo mùa hoặc quy trình khẩn cấp. Kiểm tra chu kỳ nghiệp vụ và owner.
- **Chỉ xóa route trong source:** gateway, ingress hoặc backend bypass vẫn có thể phục vụ endpoint. Xác minh toàn bộ đường công bố.
- **Xóa listener dùng chung:** gây gián đoạn các route khác. Xác định quan hệ phụ thuộc trước khi thay đổi.
- **Không kiểm tra consumer:** client cũ hoặc đối tác tiếp tục gọi route. Dùng log, catalog, repository và xác nhận owner.
- **Không chuẩn bị rollback:** làm tăng thời gian gián đoạn khi phụ thuộc bị bỏ sót. Lưu cấu hình trước và điều kiện khôi phục.
- **Dựa vào một response 404:** có thể chỉ là hành vi của gateway. Kiểm tra backend và các đường truy cập khác.
- **Không theo dõi sau đóng:** bỏ lỡ request retry hoặc consumer chưa chuyển đổi. Theo dõi residual traffic theo chu kỳ phù hợp.
- **Không cập nhật inventory:** endpoint đã đóng vẫn xuất hiện như active hoặc bị tạo lại. Cập nhật lifecycle và gắn change ID.
- **Không xử lý tài nguyên phụ:** DNS, firewall rule, token hoặc secret riêng có thể còn tồn tại. Rà soát và thu hồi đúng phạm vi.
- **Không lưu bằng chứng:** khó chứng minh thay đổi và xác minh hiệu quả. Lưu diff, approval, test và kết quả runtime.

## 15. Checklist đóng endpoint không cần thiết

- [ ] Chọn đúng endpoint, method, host, path, version và environment.
- [ ] Xác nhận provider owner và consumer owner.
- [ ] Thu thập log đủ bao phủ chu kỳ nghiệp vụ; ghi rõ điểm mù.
- [ ] Truy vết client, service, job, partner, retry, callback và fallback.
- [ ] Xác nhận endpoint thay thế và kiểm tra chức năng của nó.
- [ ] Đánh giá exposure, dữ liệu, quyền và tác động khi đóng.
- [ ] Kiểm tra tài nguyên dùng chung như hostname, listener, gateway và upstream.
- [ ] Có change approval, thời điểm, thông báo và rollback plan.
- [ ] Gỡ route/config ở đúng lớp qua quy trình quản lý thay đổi.
- [ ] Kiểm tra request tới endpoint cũ và endpoint thay thế từ nguồn phù hợp.
- [ ] Xác minh các endpoint và chức năng dùng chung vẫn hoạt động.
- [ ] Theo dõi residual traffic và lỗi trong giai đoạn sau thay đổi.
- [ ] Thu hồi rule/tài nguyên phụ không còn cần thiết.
- [ ] Cập nhật inventory, lifecycle, owner, change ID và bằng chứng.

## Kết luận

Đóng endpoint không cần thiết là một thay đổi có kiểm soát trong vòng đời bề mặt tấn công. Cần xác minh đúng endpoint, hiểu consumer và phụ thuộc, đánh giá tác động, được phê duyệt, triển khai ở mọi lớp liên quan và kiểm tra trạng thái runtime sau thay đổi. Khi có rollback rõ ràng, theo dõi residual traffic và cập nhật inventory cùng bằng chứng, tổ chức có thể loại bỏ điểm vào dư thừa mà vẫn bảo vệ tính liên tục của dịch vụ hợp lệ.
