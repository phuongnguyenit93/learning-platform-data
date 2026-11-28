# Entry point inventory

## Mục tiêu bài học

Một ứng dụng có thể được truy cập qua website, API, cổng quản trị, webhook, hàng đợi, dịch vụ cloud, luồng tải tệp hoặc tích hợp với đối tác. Một số điểm vào đã được thiết kế và ghi trong tài liệu; một số khác xuất hiện khi triển khai tính năng mới, bật dịch vụ thử nghiệm hoặc thay đổi cấu hình hạ tầng. Nếu không có danh mục điểm vào đáng tin cậy, đội bảo mật khó xác định phạm vi kiểm thử và dễ bỏ sót đường truy cập ít được chú ý.

Sau bài học, người học có thể:

- Giải thích điểm vào và phân biệt nó với tài sản hoặc thành phần hệ thống.
- Thu thập điểm vào từ mã nguồn, cấu hình, cloud, mạng và quan sát runtime.
- Chuẩn hóa thông tin về giao thức, xác thực, dữ liệu, ranh giới tin cậy và chủ sở hữu.
- Đối chiếu danh mục dự kiến với điểm vào đang hoạt động, ưu tiên kiểm chứng và duy trì inventory theo vòng đời.

## 1. Điểm vào là gì?

**Điểm vào (entry point)** là giao diện hoặc cơ chế qua đó người dùng, hệ thống khác hay dữ liệu bên ngoài có thể gửi yêu cầu, lệnh hoặc dữ liệu vào một thành phần. Điểm vào có thể nằm ở lớp mạng, ứng dụng, danh tính, tích hợp hoặc nền tảng cloud.

Ví dụ thường gặp:

- Website, trang đăng nhập, biểu mẫu và endpoint của ứng dụng web.
- API REST, GraphQL, gRPC, API nội bộ và API dành cho đối tác.
- Cổng quản trị, SSH, RDP, VPN, bastion và giao diện điều khiển cloud.
- Webhook, callback URL, event bus, message queue và tác vụ nhận sự kiện.
- Luồng tải tệp, import dữ liệu, xử lý email, SFTP và thư mục dùng chung.
- Public bucket, database endpoint, serverless function URL và cổng của dịch vụ managed.
- Luồng xác thực liên kết, OAuth redirect URI, SSO assertion endpoint và tích hợp danh tính.

Một tài sản có thể có nhiều điểm vào. Một máy chủ ứng dụng có thể phục vụ HTTPS công khai, API nội bộ, endpoint health check và kênh quản trị. Ngược lại, một điểm vào logic có thể đi qua nhiều thành phần vật lý: API gateway, load balancer, service mesh rồi tới service đích.

Điểm vào không đồng nghĩa với lỗ hổng. Nó là nơi cần hiểu và kiểm soát vì dữ liệu hoặc quyền từ một miền tin cậy khác đi vào hệ thống tại đó. Mỗi điểm vào cần có chủ sở hữu, mục đích, phạm vi truy cập và cách xác minh phù hợp.

## 2. Phân loại điểm vào theo bề mặt tấn công

| Nhóm | Ví dụ | Câu hỏi bảo mật chính |
|---|---|---|
| Người dùng và trình duyệt | Website, login, form, upload, mobile backend | Có thể truy cập từ đâu? Xác thực và phân quyền được áp dụng ở đâu? Đầu vào được kiểm tra như thế nào? |
| API và dịch vụ | REST, GraphQL, gRPC, service endpoint | Route và method nào được mở? Có API cũ hoặc route không được tài liệu hóa? Quyền được kiểm tra theo từng đối tượng không? |
| Quản trị và vận hành | SSH, RDP, admin console, bastion, monitoring endpoint | Ai được truy cập? Có giới hạn nguồn, MFA, ghi log và quy trình cấp quyền không? |
| Tích hợp hệ thống | Webhook, callback, OAuth, SSO, API đối tác | Ai có thể gửi sự kiện? Chữ ký, audience, state và quyền token được xác minh ra sao? |
| Dữ liệu và tệp | Upload, import, email gateway, SFTP, object storage | Loại dữ liệu nào được nhận? Có kiểm tra nội dung, kích thước, quyền truy cập và cách ly không? |
| Sự kiện và tác vụ nền | Queue, topic, event bus, scheduled job, serverless trigger | Ai có thể phát sự kiện? Payload có được xác thực và kiểm tra? Tác vụ chạy với quyền nào? |
| Hạ tầng cloud và mạng | Public IP, load balancer, database endpoint, VPN, private link | Có thể truy cập từ Internet hoặc mạng khác không? Luật mạng và route nào cho phép đường đi đó? |

Phân loại giúp tổ chức chọn nguồn dữ liệu và cách kiểm thử. Một endpoint HTTPS cần được rà soát route, method, xác thực và kiểm tra đầu vào; một queue cần được rà soát quyền publish/consume, payload, danh tính workload và khả năng phát lại thông điệp.

## 3. Nguồn dữ liệu để lập inventory

Không có một nguồn duy nhất chứa toàn bộ điểm vào. Cần hợp nhất thông tin từ thiết kế, mã nguồn, cấu hình triển khai và trạng thái thực tế.

### 3.1. Tài liệu và thiết kế

Thu thập sơ đồ kiến trúc, sơ đồ luồng dữ liệu, tài liệu API, hợp đồng tích hợp, danh mục dịch vụ và yêu cầu thay đổi. OpenAPI, AsyncAPI hoặc tài liệu tương đương có thể cung cấp route, method, schema và cơ chế xác thực dự kiến. Tài liệu giúp xác định điểm vào được phê duyệt, nhưng có thể chậm hơn hệ thống đang chạy.

### 3.2. Mã nguồn và cấu hình ứng dụng

Rà soát route registration, controller, middleware, router, cấu hình reverse proxy, API gateway, webhook handler, upload handler và các cấu hình bật/tắt tính năng. Tìm cả route được tạo động, route theo plugin và endpoint chỉ bật trong một môi trường. Đối chiếu với tài liệu để phát hiện route không được công bố hoặc tài liệu đã lỗi thời.

### 3.3. Hạ tầng và control plane

Thu thập DNS record, load balancer listener, ingress, firewall rule, security group, public IP, API gateway, service mesh route, cloud endpoint, function URL, bucket policy và cấu hình truy cập database. Nguồn này cho thấy điểm nào có thể được tiếp cận theo cấu hình hạ tầng.

### 3.4. Quan sát runtime

Sử dụng access log, API gateway log, service mesh telemetry, network flow, WAF, DNS resolver và log xác thực để xác nhận điểm vào đang hoạt động. Quan sát runtime có thể phát hiện endpoint ít được tài liệu hóa, nhưng không chứng minh mọi endpoint đều đã được gọi. Điểm vào không có lưu lượng trong khoảng quan sát vẫn có thể tồn tại và cần được kiểm tra theo cấu hình.

### 3.5. Kiểm kê và hệ thống thay đổi

Kết nối inventory với CMDB, cloud asset inventory, hệ thống quản lý thay đổi, CI/CD và danh mục dịch vụ. Các sự kiện tạo, sửa, xóa tài nguyên giúp biết điểm vào xuất hiện khi nào và ai chịu trách nhiệm. Nếu có nhiều nguồn, lưu nguồn gốc và thời điểm cập nhật cho từng bản ghi.

## 4. Các trường thông tin cần lưu

Một bản ghi inventory cần đủ thông tin để xác định điểm vào, hiểu rủi ro và giao việc xác minh. Tùy quy mô hệ thống, có thể bắt đầu với các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Định danh | ID ổn định hoặc khóa duy nhất của điểm vào |
| Tên và mô tả | Tên dịch vụ, endpoint hoặc giao diện; chức năng nghiệp vụ |
| Tài sản đích | Ứng dụng, API, workload, account hoặc dịch vụ tiếp nhận yêu cầu |
| Vị trí và môi trường | Domain, IP, region, account, project, production/staging/development |
| Giao thức và giao diện | HTTP method/path, gRPC service, port/protocol, queue/topic hoặc loại trigger |
| Khả năng tiếp cận | Public, private, nội bộ, đối tác, VPN hoặc giới hạn theo nguồn |
| Xác thực và phân quyền | Anonymous, user session, mTLS, API key, OAuth, workload identity và phạm vi quyền |
| Dữ liệu đầu vào | Loại dữ liệu, nguồn, định dạng, độ nhạy và giới hạn kích thước |
| Ranh giới tin cậy | Miền gửi dữ liệu, miền tiếp nhận và nơi xác thực hoặc kiểm tra dữ liệu |
| Chủ sở hữu | Đội kỹ thuật, người vận hành và đầu mối xử lý sự cố |
| Trạng thái | Được phê duyệt, đang hoạt động, thử nghiệm, ngừng dùng hoặc chưa xác minh |
| Bằng chứng | Tài liệu, commit, cấu hình, log và thời điểm xác minh gần nhất |

Không nên lưu secret, token, mật khẩu hoặc dữ liệu người dùng thật trong inventory. Chỉ ghi loại cơ chế xác thực, định danh tham chiếu và liên kết tới kho thông tin được bảo vệ khi cần.

## 5. Quy trình xây dựng và xác minh inventory

### Bước 1: Xác định phạm vi

Chốt hệ thống, domain, cloud account, môi trường, mạng, dịch vụ và bên thứ ba nằm trong phạm vi. Ghi rõ phạm vi bị loại trừ và người phê duyệt. Nếu kiểm thử hoặc khám phá chủ động được thực hiện, phải tuân thủ phạm vi và phương pháp đã được cho phép.

### Bước 2: Thu thập điểm vào dự kiến

Lấy danh sách từ sơ đồ kiến trúc, tài liệu API, mã nguồn, cấu hình IaC, gateway, ingress, load balancer và hệ thống thay đổi. Chuẩn hóa các tên khác nhau trỏ tới cùng một điểm vào, đồng thời giữ lại các endpoint riêng biệt nếu khác method, quyền hoặc môi trường.

### Bước 3: Thu thập điểm vào quan sát được

Đối chiếu DNS, cấu hình mạng, cloud asset inventory, log truy cập và telemetry. Ghi nhận điểm vào có thể truy cập theo cấu hình, điểm vào đã có lưu lượng và điểm vào chỉ tồn tại trong mã nguồn. Ba trạng thái này có ý nghĩa khác nhau.

### Bước 4: Chuẩn hóa và liên kết

Liên kết từng điểm vào với tài sản đích, chủ sở hữu, luồng dữ liệu, danh tính và thay đổi đã tạo ra nó. Chuẩn hóa hostname, route, port, giao thức, môi trường và ID cloud để tránh đếm trùng hoặc bỏ sót.

### Bước 5: Xác minh thực tế

So sánh điểm vào được phê duyệt với cấu hình đang chạy. Xác minh route, listener, policy, yêu cầu xác thực, phân quyền và hành vi từ nguồn được phép. Dùng kiểm tra thụ động hoặc ca kiểm thử có phạm vi để xác nhận; không tự động gửi payload gây tác động vào hệ thống ngoài phạm vi.

### Bước 6: Phân loại sai lệch và xử lý

Phân loại điểm vào thành:

- **Đã biết và được phê duyệt:** có chủ sở hữu, mục đích, kiểm soát và bằng chứng phù hợp.
- **Đã biết nhưng cần cải thiện:** tồn tại hợp lệ nhưng thiếu xác thực, giới hạn truy cập, log hoặc tài liệu.
- **Không được nhận diện hoặc không được phê duyệt:** endpoint, listener, route hay tích hợp không có chủ sở hữu hoặc không có lý do vận hành rõ ràng.
- **Không còn hoạt động:** cấu hình hoặc tài liệu cũ cần được xác nhận và loại bỏ an toàn.

Điểm vào không được phê duyệt cần được chuyển cho chủ sở hữu dịch vụ và nhóm bảo mật để đánh giá. Nếu tạo ra rủi ro cao, giới hạn truy cập hoặc tạm dừng theo quy trình thay đổi và ứng phó của tổ chức.

### Bước 7: Cập nhật và duy trì

Gắn inventory với quy trình tạo dịch vụ, thay đổi API, triển khai cloud và phát hành ứng dụng. Khi có thay đổi domain, route, listener, quyền hoặc tích hợp, cập nhật bản ghi và xác minh lại. Đặt chu kỳ rà soát theo mức độ rủi ro và tự động cảnh báo khi điểm vào không có chủ sở hữu hoặc đã quá hạn xác minh.

## 6. Đối chiếu và phát hiện điểm vào bị bỏ sót

Đối chiếu nhiều góc nhìn giúp tìm ra sai lệch:

| So sánh | Có thể phát hiện |
|---|---|
| Tài liệu API với route trong mã nguồn | Route nội bộ, route cũ hoặc method chưa được tài liệu hóa |
| Mã nguồn với gateway và ingress | Route đã viết nhưng chưa được triển khai, hoặc listener đang mở nhưng không còn handler tương ứng |
| IaC với cloud control plane | Thay đổi thủ công, cấu hình drift, public IP hoặc rule ngoài pipeline |
| DNS với chứng thư và load balancer | Hostname cũ, subdomain không rõ chủ sở hữu hoặc endpoint còn được định tuyến |
| Danh mục dịch vụ với log runtime | Dịch vụ đang nhận yêu cầu nhưng chưa có owner hoặc chưa có hồ sơ |
| Danh tính và policy với sơ đồ luồng | Tài khoản hoặc tích hợp có thể gọi tài nguyên ngoài mục đích đã khai báo |

Các sai lệch phổ biến gồm API thử nghiệm bị quên, endpoint quản trị tạm thời, webhook không còn chủ sở hữu, listener được mở để xử lý sự cố nhưng chưa đóng, bucket có quyền chia sẻ ngoài dự kiến và phiên bản API cũ vẫn được duy trì.

Không xóa ngay bản ghi chỉ vì không thấy lưu lượng. Xác nhận endpoint đã bị gỡ khỏi mã nguồn, gateway, DNS, hạ tầng và các cấu hình triển khai. Với điểm vào không còn dùng, phối hợp chủ sở hữu để tắt theo quy trình, kiểm tra phụ thuộc và lưu bằng chứng đóng.

## 7. Ưu tiên kiểm chứng theo rủi ro

Khi inventory lớn, ưu tiên các điểm vào có một hoặc nhiều đặc điểm sau:

- Có thể truy cập công khai hoặc từ mạng đối tác chưa được tin cậy.
- Không yêu cầu xác thực, hoặc dùng cơ chế xác thực yếu và quyền quá rộng.
- Nhận dữ liệu không tin cậy, tệp, câu truy vấn hoặc thông điệp sự kiện.
- Có quyền truy cập dữ liệu nhạy cảm, secret, chức năng quản trị hoặc hệ thống cốt lõi.
- Nằm ở ranh giới giữa Internet và mạng nội bộ, giữa các tài khoản hoặc giữa các mức phân loại dữ liệu.
- Thiếu log, không có owner, chưa được xác minh trong thời gian dài hoặc vừa thay đổi cấu hình.

Đánh giá cả khả năng bị lạm dụng và tác động. Một endpoint nội bộ có thể có rủi ro cao nếu được nhiều workload gọi và có quyền đọc dữ liệu quan trọng. Một endpoint public có xác thực mạnh vẫn cần được kiểm tra vì phạm vi người có thể gửi yêu cầu lớn.

## 8. Ví dụ: phát hiện API cũ còn hoạt động

Một nhóm phát triển công bố API `/v2/orders` trong tài liệu hiện hành. Khi rà soát, đội bảo mật phát hiện gateway còn route `/v1/orders/export`, dù route này không xuất hiện trong tài liệu mới. Log cho thấy route cũ vẫn nhận yêu cầu từ một ứng dụng đối tác. Endpoint sử dụng token có phạm vi đọc rộng và có chức năng xuất dữ liệu đơn hàng.

Đội rà soát thực hiện các bước:

1. Tra cứu route trong mã nguồn, gateway, lịch sử thay đổi và danh mục tích hợp để xác định chủ sở hữu.
2. Kiểm tra token, scope, đối tác được cấp quyền, dữ liệu trả về và log sử dụng.
3. Xác minh liệu đối tác còn phụ thuộc vào route cũ hay không; đối chiếu với hợp đồng và kế hoạch chuyển phiên bản.
4. Nếu route không còn cần thiết, phối hợp thu hồi quyền, gỡ route và kiểm tra không còn đường truy cập khác.
5. Nếu cần duy trì trong giai đoạn chuyển tiếp, giới hạn đối tác và scope, thêm thời hạn ngừng hỗ trợ, tăng giám sát và ghi nhận ngoại lệ.
6. Kiểm tra lại từ gateway và log runtime sau thay đổi; cập nhật inventory với trạng thái và bằng chứng mới.

Ví dụ cho thấy tài liệu API chỉ là một nguồn. Trạng thái gateway và log runtime mới xác nhận endpoint còn có thể được truy cập và đang được sử dụng.

## 9. Mẫu bản ghi inventory

Mẫu sau minh họa các trường cần thiết cho một API. Điều chỉnh tên trường theo hệ thống quản lý tài sản hoặc công cụ inventory đang dùng.

```yaml
entry_point_id: EP-ORDERS-API-017
name: "Orders export API v1"
asset: "orders-service-prod"
environment: "production"
location: "api.example.internal"
interface:
  protocol: "HTTPS"
  method: "GET"
  path: "/v1/orders/export"
  gateway: "partner-api-gateway"
exposure: "partner"
authentication: "OAuth2 access token"
authorization_scope: "orders.export"
input_data: "order query parameters"
output_data: "order records"
trust_boundary: "partner integration to production service"
owner: "Orders platform team"
approval: "CHG-2026-0441"
status: "active; migration review"
last_verified: "2026-11-28"
evidence:
  - "gateway-route-config"
  - "api-access-log-review"
```

Không đưa token thật hoặc dữ liệu đơn hàng vào bản ghi. Dùng ID tham chiếu tới cấu hình, log hoặc ticket có quyền truy cập phù hợp.

## 10. Checklist kiểm kê điểm vào

- [ ] Phạm vi hệ thống, domain, account, môi trường và bên thứ ba đã được xác định.
- [ ] Đã thu thập điểm vào từ tài liệu, mã nguồn, IaC, gateway, mạng, cloud và runtime.
- [ ] Mỗi điểm vào có định danh, tài sản đích, giao thức, vị trí và chủ sở hữu.
- [ ] Khả năng tiếp cận, xác thực, phân quyền và dữ liệu đầu vào đã được ghi nhận.
- [ ] Ranh giới tin cậy và luồng dữ liệu liên quan đã được liên kết.
- [ ] Điểm vào dự kiến đã được so sánh với cấu hình thực tế và log quan sát.
- [ ] Route, listener, webhook, queue và endpoint quản trị không rõ chủ sở hữu đã được điều tra.
- [ ] Sai lệch có mức ưu tiên, người xử lý, thời hạn và bằng chứng xác minh.
- [ ] Điểm vào ngừng sử dụng đã được gỡ an toàn khỏi các lớp cấu hình liên quan.
- [ ] Inventory được cập nhật theo thay đổi và có lịch rà soát định kỳ.

## 11. Kết luận

Inventory điểm vào cho biết hệ thống có thể nhận yêu cầu hoặc dữ liệu từ đâu, qua giao diện nào, bằng danh tính nào và tới thành phần nào. Danh mục đáng tin cậy cần kết hợp tài liệu, mã nguồn, cấu hình hạ tầng và trạng thái runtime; mỗi bản ghi phải có chủ sở hữu và bằng chứng xác minh. Đối chiếu thường xuyên giúp phát hiện endpoint bị quên, route không được phê duyệt và thay đổi làm mở rộng bề mặt tấn công.
