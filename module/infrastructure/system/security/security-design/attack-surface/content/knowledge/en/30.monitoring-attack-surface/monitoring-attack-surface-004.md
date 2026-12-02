# New endpoint monitoring

## Mục tiêu

Endpoint mới có thể xuất hiện khi nhóm triển khai service, thêm route API, tạo hostname, bật chức năng quản trị, mở ingress, thay đổi gateway hoặc kết nối một dịch vụ bên thứ ba. Một endpoint chưa được ghi nhận có thể tạo điểm vào ngoài dự kiến, bỏ qua cơ chế xác thực tập trung hoặc làm lộ dữ liệu và chức năng nội bộ. Vì vậy, tổ chức cần theo dõi liên tục các endpoint được tạo, thay đổi, công bố và đưa vào sử dụng.

New endpoint monitoring là hoạt động thu thập tín hiệu từ thiết kế, mã nguồn, cấu hình triển khai và lưu lượng thực tế; đối chiếu chúng với baseline đã được phê duyệt; sau đó xác minh endpoint mới và đánh giá tác động đến bề mặt tấn công. Mục tiêu là phát hiện sớm endpoint chưa có chủ sở hữu, chưa được review, có exposure ngoài dự kiến hoặc thiếu kiểm soát bảo mật.

Sau bài học, người học có thể:

- Xác định các loại endpoint và nguồn dữ liệu cần theo dõi.
- Thiết lập baseline endpoint gắn với tài sản, owner, môi trường và thời điểm.
- Phát hiện endpoint mới từ thay đổi cấu hình, DNS, gateway, cloud và runtime telemetry.
- Phân loại mức phơi lộ, quyền truy cập, dữ liệu và rủi ro của endpoint.
- Thiết kế cảnh báo, quy trình xác minh, xử lý và đo lường độ bao phủ.

## 1. Endpoint là một điểm vào của bề mặt tấn công

Endpoint là địa chỉ hoặc giao diện mà client, người dùng, service hay hệ thống bên ngoài có thể gọi để truy cập một chức năng hoặc tài nguyên. Tùy kiến trúc, endpoint có thể là hostname, URL, API route, ingress rule, listener của service, webhook, callback, endpoint quản trị, cloud function URL hoặc giao diện điều khiển thiết bị.

Không phải mọi endpoint mới đều công khai trên Internet. Endpoint nội bộ cũng có thể tạo rủi ro nếu một workload bị xâm nhập có thể gọi nó, nếu quyền truy cập được tin cậy quá mức hoặc nếu endpoint xử lý dữ liệu nhạy cảm. Một endpoint chỉ dành cho quản trị vẫn cần được kiểm kê và bảo vệ vì nó có thể có quyền cao.

Các loại endpoint cần đưa vào phạm vi giám sát:

| Loại | Ví dụ | Ngữ cảnh bảo mật cần ghi nhận |
|---|---|---|
| Web/API public | Hostname, REST route, GraphQL endpoint | Authentication, authorization, dữ liệu, rate limit và exposure Internet |
| API nội bộ | Service-to-service route, gRPC service | Danh tính workload, network policy, trust boundary và consumer |
| Quản trị/vận hành | Admin console, health/debug endpoint | Quyền đặc biệt, nguồn truy cập và logging |
| Webhook/callback | Endpoint nhận sự kiện từ đối tác | Xác minh chữ ký, chống replay và giới hạn nguồn gửi |
| Cloud-managed | Function URL, API gateway, load balancer listener | Cloud account, policy, public access và role liên quan |
| Service mesh/cluster | Ingress, route, virtual service | Namespace, service account, mTLS và network segmentation |
| Endpoint dữ liệu/tệp | Upload, download, export hoặc import API | Phân quyền object, loại dữ liệu và giới hạn tài nguyên |
| Thiết bị/IoT/OT | Management API, telemetry endpoint | Vùng mạng, khả năng tác động vật lý và quyền điều khiển |

Khi ghi nhận endpoint, phân biệt địa chỉ vật lý, route logic và chức năng nghiệp vụ. Nhiều route có thể dùng chung hostname và listener nhưng có quyền, dữ liệu và mức rủi ro khác nhau.

## 2. Xác định phạm vi giám sát

Phạm vi cần bao gồm những hệ thống mà tổ chức sở hữu hoặc có trách nhiệm quản lý: domain và subdomain, repository, cloud account, cluster, gateway, load balancer, service mesh, ứng dụng, API và tích hợp đối tác. Bao gồm production và những môi trường thử nghiệm có thể truy cập từ mạng bên ngoài hoặc dùng dữ liệu thật.

Bắt đầu từ inventory tài sản và kiến trúc hiện có. Với mỗi hệ thống, xác định:

- Domain, hostname, IP hoặc định danh endpoint được quản lý.
- Ứng dụng/service sở hữu endpoint và nhóm phụ trách.
- Môi trường, cloud account, region, cluster và namespace.
- Điểm công bố: CDN, WAF, API gateway, ingress, load balancer hay service mesh.
- Consumer dự kiến: người dùng, ứng dụng, service, đối tác hoặc thiết bị.
- Loại dữ liệu và chức năng endpoint có thể truy cập.
- Cơ chế xác thực, phân quyền và kiểm soát mạng.
- Quy trình phê duyệt endpoint mới và nơi lưu bằng chứng.

Đặt ranh giới giám sát rõ ràng. Không chủ động quét hoặc gửi request đến hệ thống của bên thứ ba khi chưa có quyền. Với endpoint đối tác, dùng thông tin inventory, hợp đồng tích hợp, cấu hình và telemetry được phép truy cập; mọi hoạt động xác minh chủ động phải nằm trong phạm vi đã được thống nhất.

## 3. Thiết lập baseline endpoint

Baseline là trạng thái đã biết và được phê duyệt của endpoint tại một thời điểm. Baseline cần phản ánh cả endpoint được thiết kế và endpoint đang thực sự hoạt động. Nếu chỉ dựa vào tài liệu, endpoint runtime có thể bị bỏ sót; nếu chỉ dựa vào access log, endpoint ít được gọi có thể không xuất hiện.

Một bản ghi baseline nên có:

| Trường | Mục đích |
|---|---|
| Endpoint ID | Định danh ổn định cho route hoặc giao diện |
| Hostname/path/method/protocol | Xác định địa chỉ và operation |
| Service và owner | Gán trách nhiệm xử lý thay đổi |
| Environment/account/region | Xác định vị trí triển khai |
| Exposure | Internet, partner, internal, management hoặc isolated |
| Authentication/authorization | Cơ chế xác thực và quyền cần thiết |
| Data/function | Loại dữ liệu và hành động endpoint thực hiện |
| Network path | Gateway, ingress, proxy, listener và upstream |
| Lifecycle | Planned, active, deprecated, retired hoặc unknown |
| Approval/evidence | Change ID, commit, review và thời điểm xác minh |

Chuẩn hóa hostname, path, method, giao thức và version. Với route có tham số, lưu mẫu đường dẫn thay vì giá trị ID cụ thể. Gắn endpoint với asset ID hoặc service ID để theo dõi khi tên hiển thị thay đổi. Lưu digest hoặc version cấu hình nếu nguồn hỗ trợ để có thể so sánh trạng thái chính xác.

Baseline phải được cập nhật qua quy trình change management sau khi endpoint được phê duyệt và triển khai. Không tự động chấp nhận mọi endpoint vừa xuất hiện làm baseline mới; hành động đó sẽ biến thay đổi trái phép thành trạng thái được tin cậy.

## 4. Nguồn tín hiệu để phát hiện endpoint mới

Kết hợp dữ liệu trước triển khai, tại control plane và trong runtime:

| Nguồn | Tín hiệu có thể phát hiện | Điểm mù cần lưu ý |
|---|---|---|
| Source code/route registry | Route, controller, handler và API version mới | Có thể chưa được triển khai hoặc được sinh động lúc runtime |
| Pull request/commit | Thay đổi route, middleware, annotation và cấu hình | Không chứng minh endpoint đã hoạt động |
| API gateway/ingress | Host, path, upstream và rule mới | Không thấy endpoint bypass gateway hoặc mạng nội bộ |
| Load balancer/reverse proxy | Listener, virtual host và backend mới | Có thể thiếu ngữ nghĩa operation |
| DNS/certificate inventory | Hostname, subdomain và chứng thư mới | Không chứng minh hostname có endpoint hoạt động |
| Cloud audit/configuration | API gateway, function URL, public endpoint và resource mới | Cần thu thập trên mọi account/region |
| Kubernetes/service mesh | Ingress, service, route và workload endpoint mới | Cần xử lý workload tạm thời và namespace mới |
| Access log/telemetry | Route thực tế nhận request, caller và response | Chỉ phản ánh traffic trong khoảng thời gian lưu log |
| Service discovery | Service mới đăng ký hoặc thay đổi địa chỉ | Có thể chứa service thử nghiệm hoặc instance ngắn hạn |
| WAF/edge telemetry | Host/path mới đi qua lớp biên | Không bao phủ endpoint nội bộ hoặc luồng ngoài edge |

Mỗi nguồn cần có owner, tần suất thu thập, thời gian lưu, độ tin cậy và trạng thái kết nối. Ghi nhận cả sự kiện tạo, cập nhật, xóa và thay đổi exposure. Một endpoint đã tồn tại có thể trở thành rủi ro mới khi đổi từ internal sang public hoặc khi authorization middleware bị gỡ.

## 5. Phát hiện và đối chiếu thay đổi

Quy trình phát hiện nên chuẩn hóa dữ liệu trước khi so sánh:

1. Thu thập endpoint từ nguồn thiết kế, control plane và runtime.
2. Chuẩn hóa hostname, path, method, protocol, version và service identity.
3. Loại bỏ bản ghi trùng nhưng giữ liên kết đến từng nguồn bằng chứng.
4. Đối chiếu với baseline đã phê duyệt theo môi trường và tài sản.
5. Phân loại thay đổi: added, removed, modified, exposed, hidden hoặc owner-changed.
6. Làm giàu sự kiện bằng dữ liệu identity, network, asset, vulnerability và data classification.
7. Định tuyến cảnh báo đến owner và quy trình review tương ứng.

Ví dụ diff:

```text
Service: customer-profile
Environment: production
Change: cfg-2026-1184

ADDED    GET  /v3/export/{customerId}
HOST     api.example.internal -> api.example.com
EXPOSURE internal -> internet
AUTH     session-required -> no-auth-observed
OWNER    customer-platform
```

Diff cho thấy route export mới đồng thời được công bố ra Internet và telemetry chưa quan sát được cơ chế xác thực. Đây là tín hiệu cần xác minh khẩn cấp. Trước khi kết luận endpoint thực sự không có auth, kiểm tra lớp gateway, middleware, identity propagation và cách log biểu diễn trạng thái xác thực.

Sự kiện xóa endpoint cũng cần được theo dõi. Route có thể đã bị gỡ khỏi gateway nhưng vẫn tồn tại ở load balancer, DNS hoặc service nội bộ. Đối chiếu nhiều lớp để xác nhận endpoint đã ngừng hoạt động và không còn đường truy cập thay thế.

## 6. Đánh giá rủi ro của endpoint mới

Không đánh giá chỉ theo việc endpoint có mới hay không. Xem xét các chiều sau:

| Chiều | Câu hỏi |
|---|---|
| Exposure | Endpoint có thể truy cập từ Internet, đối tác hoặc mạng không tin cậy không? |
| Authentication | Caller phải chứng minh danh tính bằng cơ chế nào? |
| Authorization | Quyền được kiểm tra theo operation, object, tenant và trường dữ liệu không? |
| Function | Endpoint đọc, ghi, xóa, export, quản trị hay thực thi hành động nào? |
| Data sensitivity | Endpoint xử lý dữ liệu public, internal, confidential hay restricted? |
| Network path | Có đi qua WAF, gateway, mTLS, segmentation và policy cần thiết không? |
| Dependencies | Endpoint gọi service, queue, storage hoặc API bên thứ ba nào? |
| Abuse controls | Có rate limit, quota, timeout và giới hạn tài nguyên không? |
| Monitoring | Có log actor, operation, result, request ID và cảnh báo bất thường không? |
| Ownership | Có owner, change record và phê duyệt rõ ràng không? |

Endpoint public mới có thể hợp lệ nếu đã được review, nhưng vẫn cần kiểm tra xác thực, phân quyền, input validation và chống lạm dụng. Endpoint nội bộ mới cũng cần xem xét vì vị trí mạng không thay thế authorization. Endpoint quản trị hoặc export dữ liệu cần mức review cao hơn do tác động tiềm tàng.

Ưu tiên cảnh báo khi endpoint chưa có owner, chưa có change record, exposure tăng, xác thực bị thiếu, truy cập dữ liệu nhạy cảm, mở chức năng quản trị hoặc đi vòng qua gateway đã được phê duyệt. Kết hợp khả năng khai thác và tác động để tránh cảnh báo mọi route mới ở cùng mức nghiêm trọng.

## 7. Thiết kế cảnh báo và quy trình xác minh

Một cảnh báo endpoint mới cần cung cấp đủ ngữ cảnh để owner hành động:

- Endpoint và operation mới hoặc thay đổi.
- Service, asset ID, environment, account và region.
- Nguồn phát hiện và thời điểm đầu tiên quan sát.
- Baseline trước/sau và loại thay đổi.
- Exposure, auth, authorization, dữ liệu và chức năng liên quan.
- Change ID, commit hoặc cấu hình triển khai nếu tìm được.
- Owner, mức ưu tiên, bằng chứng và hướng xác minh an toàn.

Quy trình triage:

1. **Xác nhận sự kiện:** kiểm tra bản ghi có phải endpoint mới thực sự hay chỉ là cách biểu diễn khác của route cũ.
2. **Tìm nguồn thay đổi:** truy vết commit, pipeline, cloud audit, gateway config hoặc thao tác quản trị.
3. **Kiểm tra phê duyệt:** xác định change record, người review và owner.
4. **Đánh giá bảo mật:** xác minh exposure, auth, quyền, dữ liệu, network path và logging.
5. **Quyết định:** chấp nhận và cập nhật baseline; yêu cầu sửa; giới hạn truy cập; hoặc chặn/thu hồi endpoint theo quy trình.
6. **Xác minh sau xử lý:** kiểm tra endpoint và đường truy cập thực tế, lưu bằng chứng và đóng cảnh báo.

Nếu phát hiện endpoint không được phê duyệt có thể truy cập tài sản nhạy cảm, chuyển sang quy trình ứng phó hoặc containment phù hợp. Không xóa cấu hình ngay khi chưa ghi nhận bằng chứng cần thiết và đánh giá tác động vận hành, trừ khi nguy cơ đang diễn ra yêu cầu hành động khẩn theo thẩm quyền.

## 8. Kiểm soát ở pipeline và runtime

Giám sát hiệu quả khi có kiểm tra trước khi phát hành và đối chiếu sau triển khai.

### Trước triển khai

- Phân tích route và API spec trong pull request.
- Yêu cầu owner, mục đích, data classification và exposure cho endpoint mới.
- Review authentication, authorization, rate limit và network path.
- So sánh gateway/ingress/IaC diff với policy.
- Chặn endpoint quản trị hoặc public endpoint chưa có phê duyệt phù hợp.

### Khi triển khai

- Thu thập change event từ gateway, cloud control plane, cluster và service registry.
- Gắn endpoint với build, release và cấu hình cụ thể.
- So sánh endpoint thực tế với danh sách được duyệt trước khi mở traffic.
- Kiểm tra route, middleware và policy đã được áp dụng ở đúng môi trường.

### Sau triển khai

- Quan sát access log, WAF, service mesh và network telemetry.
- Phát hiện endpoint hoạt động nhưng không có trong catalog.
- Theo dõi thay đổi exposure, auth, owner và consumer.
- Chạy reconciliation định kỳ để tìm drift và endpoint ít được gọi.

Pipeline không nên tự tạo baseline từ mọi kết quả build. Chỉ endpoint đã qua review và đáp ứng policy mới được ghi thành trạng thái mong muốn. Runtime monitoring cần tiếp tục vì thay đổi có thể phát sinh ngoài pipeline qua thao tác thủ công hoặc API quản trị cloud.

## 9. Quản lý false positive và điểm mù

Một số thay đổi có thể tạo tín hiệu giả: route có tham số khác nhau, hostname alias, canary deployment, instance tạm thời hoặc endpoint health check. Chuẩn hóa và tương quan dữ liệu để giảm trùng lặp. Không loại bỏ cảnh báo chỉ dựa trên path hoặc hostname; giữ lại service identity, môi trường, method và exposure.

Phân biệt endpoint mới với endpoint mới được quan sát. Một route cũ có thể chỉ bắt đầu nhận traffic sau khi client mới phát hành. Tương tự, endpoint không xuất hiện trong log không có nghĩa đã bị gỡ. Lưu thời gian quan sát, độ bao phủ log và nguồn bằng chứng để diễn giải đúng.

Đánh giá điểm mù của từng nguồn: log không bao phủ traffic trực tiếp đến backend; gateway không thấy endpoint bypass; DNS không chứng minh route; source code không phản ánh cấu hình runtime; cloud inventory có thể thiếu region hoặc account. Định kỳ kiểm tra completeness của nguồn và cảnh báo khi pipeline thu thập bị gián đoạn.

## 10. Ví dụ: endpoint export mới được công bố

Một nhóm phát hành chức năng export hồ sơ khách hàng. Pull request thêm route `GET /v3/customers/{id}/export`; cấu hình gateway ban đầu dự kiến chỉ cho phép truy cập qua mạng đối tác. Sau deploy, hệ thống giám sát phát hiện hostname mới xuất hiện trong DNS công khai và route được gắn vào listener Internet-facing.

Tương quan với cloud audit cho thấy listener được cập nhật trong cùng cửa sổ triển khai, nhưng change record chỉ phê duyệt exposure partner. Log gateway ghi nhận request từ nguồn Internet và response có dữ liệu hồ sơ. Cảnh báo được chuyển đến owner và đội bảo mật với diff cấu hình, endpoint, thời điểm và request ID.

Nhóm xác minh rằng policy mạng bị mở rộng ngoài phạm vi. Họ giới hạn listener về nguồn đối tác đã phê duyệt, xác nhận endpoint kiểm tra quyền theo customer object và tenant, kiểm tra log truy cập trong khoảng thời gian exposure sai, sau đó đối chiếu lại DNS, gateway và load balancer. Baseline được cập nhật theo cấu hình đã phê duyệt; sự kiện và bằng chứng được liên kết với change record.

## 11. Chỉ số vận hành

Đo chất lượng monitoring bằng các chỉ số có mẫu số rõ ràng:

| Chỉ số | Ý nghĩa |
|---|---|
| Endpoint inventory coverage | Tỷ lệ service/host trong phạm vi có inventory endpoint cập nhật |
| Owner coverage | Tỷ lệ endpoint active có owner xác định |
| Approval coverage | Tỷ lệ endpoint mới có change record và review phù hợp |
| Detection latency | Thời gian từ khi endpoint xuất hiện đến khi được phát hiện |
| Triage latency | Thời gian từ cảnh báo đến khi owner xác nhận và phân loại |
| Unapproved endpoint count | Số endpoint hoạt động chưa có phê duyệt hợp lệ |
| Exposure drift | Số endpoint thay đổi từ internal/partner sang public ngoài dự kiến |
| Source health | Tỷ lệ nguồn dữ liệu thu thập thành công và cập nhật đúng hạn |
| Remediation time | Thời gian từ xác nhận đến khi endpoint được sửa hoặc thu hồi |

Không tối ưu bằng cách giảm số cảnh báo bằng mọi giá. Theo dõi cả endpoint bị bỏ sót, cảnh báo đóng nhầm và thời gian tồn tại của endpoint không có owner. Đánh giá mẫu phát hiện theo từng nguồn để hiểu khu vực nào chưa được quan sát.

## 12. Những lỗi thường gặp

- **Chỉ theo dõi DNS:** hostname mới không cho biết route, quyền hoặc backend. Kết hợp gateway, source, cloud và runtime telemetry.
- **Chỉ đọc API spec:** endpoint có thể được thêm trực tiếp trong cấu hình hoặc tồn tại ở runtime. Đối chiếu nhiều nguồn.
- **Tự động chấp nhận mọi route mới:** làm mất giá trị baseline. Yêu cầu review và phê duyệt trước khi cập nhật trạng thái mong muốn.
- **Coi endpoint nội bộ là an toàn:** bỏ qua service bị xâm nhập và quyền quá rộng. Đánh giá identity và authorization ở mọi trust boundary.
- **Không phân biệt route với operation:** nhiều method trên cùng path có quyền và tác động khác nhau. Ghi nhận method và operation riêng.
- **Không theo dõi exposure change:** endpoint cũ có thể trở thành public mà không có route mới. Phát hiện thay đổi listener, policy và network path.
- **Không gán owner:** cảnh báo không được xử lý. Liên kết service catalog và quy trình escalation.
- **Dựa vào log để kết luận endpoint đã biến mất:** endpoint ít dùng hoặc bị bypass có thể không xuất hiện. Đối chiếu cấu hình và active inventory.
- **Không giám sát sức khỏe nguồn:** mất log hoặc cloud audit tạo điểm mù kéo dài. Cảnh báo khi nguồn dữ liệu ngừng cập nhật.

## 13. Checklist new endpoint monitoring

- [ ] Xác định domain, service, cloud account, cluster, gateway và môi trường thuộc phạm vi.
- [ ] Kiểm kê endpoint theo hostname, path, method, protocol và version.
- [ ] Gắn owner, asset, exposure, auth, data classification và consumer.
- [ ] Thu thập tín hiệu từ source, pull request, gateway, ingress, DNS, cloud audit và runtime.
- [ ] Tạo baseline đã được phê duyệt và có thời điểm/version rõ ràng.
- [ ] Phát hiện added, removed, modified, exposed và owner-changed.
- [ ] Tương quan sự kiện với change record, commit và cấu hình triển khai.
- [ ] Ưu tiên endpoint không owner, chưa duyệt, public ngoài dự kiến hoặc thiếu auth.
- [ ] Thiết kế cảnh báo có bằng chứng, owner và hướng xác minh.
- [ ] Kiểm tra false positive, điểm mù và sức khỏe nguồn dữ liệu.
- [ ] Xác minh endpoint sau khắc phục và cập nhật baseline.
- [ ] Theo dõi detection latency, approval coverage, drift và remediation time.

## Kết luận

New endpoint monitoring giúp tổ chức phát hiện những điểm vào mới và thay đổi làm mở rộng bề mặt tấn công. Chương trình hiệu quả kết hợp baseline được phê duyệt với tín hiệu từ mã nguồn, control plane và runtime; gắn endpoint với owner, exposure, quyền và dữ liệu; sau đó xác minh và xử lý theo rủi ro. Duy trì sức khỏe nguồn dữ liệu và kiểm tra drift liên tục giúp giảm endpoint bị bỏ quên và phát hiện sớm thay đổi ngoài dự kiến.
