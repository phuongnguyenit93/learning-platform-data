# API discovery

## Mục tiêu

API discovery là quá trình tìm, xác minh và lập danh mục các giao diện lập trình mà hệ thống cung cấp hoặc sử dụng. API có thể được công bố qua API gateway, web server, service mesh, ứng dụng di động, đối tác, cloud function hoặc một dịch vụ nội bộ. Nếu tổ chức chỉ dựa vào tài liệu do nhóm phát triển cung cấp, các endpoint cũ, API thử nghiệm, phiên bản chưa được công bố hoặc giao diện phát sinh từ cấu hình có thể bị bỏ sót.

API chưa được kiểm kê làm suy yếu khả năng kiểm thử và quản lý bề mặt tấn công. Một endpoint không có chủ sở hữu có thể vẫn chấp nhận request, truy cập dữ liệu hoặc dùng cơ chế xác thực cũ. API discovery cần kết hợp nhiều nguồn bằng chứng, xác định ranh giới và quyền truy cập, sau đó đối chiếu danh mục thực tế với thiết kế được phê duyệt.

Sau bài học, người học có thể:

- Xác định nguồn dữ liệu và phương pháp khám phá API phù hợp.
- Phân biệt API đã biết, API chưa được tài liệu hóa, API cũ và API bên thứ ba.
- Lập inventory có chủ sở hữu, phiên bản, phương thức, dữ liệu và cơ chế xác thực.
- Thực hiện khám phá chủ động trong phạm vi được phép và giới hạn tác động.
- Đối chiếu kết quả với kiến trúc, tài liệu và cấu hình để xử lý điểm mù.

## 1. API là một phần của bề mặt tấn công

API xác định cách một thành phần tương tác với thành phần khác. Mỗi endpoint có thể mở một điểm vào, nhận dữ liệu không tin cậy, thực hiện hành động với quyền của service hoặc trả về dữ liệu nhạy cảm. Bề mặt tấn công không chỉ là các API công khai. API nội bộ, quản trị, debug, callback, webhook, GraphQL, gRPC, RPC và API do nhà cung cấp cung cấp đều có thể tạo đường truy cập.

Các loại API cần xem xét:

| Loại | Ví dụ | Rủi ro cần kiểm kê |
|---|---|---|
| Public API | API cho khách hàng hoặc ứng dụng bên ngoài | Lạm dụng xác thực, phân quyền và giới hạn tài nguyên |
| Partner API | API dành cho đối tác hoặc nhà cung cấp | Quyền tích hợp, dữ liệu chia sẻ và vòng đời credential |
| Internal API | API giữa các service | Tin cậy nội bộ quá mức, thiếu xác thực hoặc phân đoạn |
| Administrative API | API quản trị, vận hành và cấu hình | Quyền đặc biệt, endpoint ít được kiểm thử |
| Legacy API | Phiên bản cũ vẫn hoạt động | Chính sách yếu, thiếu bản vá hoặc không còn chủ sở hữu |
| Machine/API integration | Webhook, callback, service endpoint | Xác minh nguồn gọi, secret và xử lý sự kiện lặp |
| API bên thứ ba | Dịch vụ SaaS, payment, identity hoặc analytics | Ranh giới dữ liệu và quyền truy cập do nhà cung cấp quản lý |

API discovery cần trả lời được API nào tồn tại, ở đâu, ai sở hữu, ai có thể gọi, dữ liệu gì đi qua, quyền nào được sử dụng và API có còn cần thiết hay không.

## 2. Xây dựng phạm vi khám phá

Xác định tổ chức, tài khoản cloud, domain, môi trường, repository, gateway, cluster và mạng thuộc phạm vi. Liệt kê cả hệ thống sản xuất, staging và môi trường thử nghiệm có thể truy cập từ bên ngoài. Với API của đối tác, xác định ranh giới trách nhiệm và quyền khám phá được cấp.

Phạm vi nên dựa trên inventory tài sản và luồng dữ liệu. Bắt đầu từ domain và service đã biết, sau đó mở rộng theo quan hệ gọi, certificate, DNS, gateway route, service mesh và cấu hình cloud. Ghi rõ phạm vi được phép kiểm tra, thời gian, nguồn gửi request, giới hạn tốc độ và đầu mối liên hệ khi có tác động ngoài dự kiến.

Không thực hiện active discovery trên hệ thống không thuộc quyền quản lý hoặc chưa được cho phép. Với môi trường production, ưu tiên nguồn thụ động và kiểm tra nhẹ; mọi thử nghiệm có thể thay đổi dữ liệu, kích hoạt giao dịch hoặc gây tải phải được đánh giá và phê duyệt theo quy trình.

## 3. Nguồn dữ liệu để phát hiện API

Không có một nguồn duy nhất phản ánh toàn bộ API. Kết hợp nguồn thiết kế, nguồn triển khai và nguồn quan sát thực tế:

| Nguồn | Có thể phát hiện | Giới hạn |
|---|---|---|
| OpenAPI/Swagger, AsyncAPI, protobuf | Endpoint, schema, operation và version được tài liệu hóa | Có thể cũ hoặc không khớp runtime |
| Source code và route table | Route, controller, handler, middleware và feature flag | Có thể bỏ sót route sinh động hoặc cấu hình runtime |
| API gateway/ingress | Route công khai, policy, hostname và upstream | Không bao phủ mọi API nội bộ hoặc bypass gateway |
| DNS và certificate inventory | Domain, subdomain, hostname và dịch vụ có chứng thư | Không chứng minh endpoint đang hoạt động |
| Access log và telemetry | API thực sự được gọi, client, thời điểm và lỗi | Chỉ thấy traffic trong thời gian lưu log |
| Service mesh và network flow | Quan hệ gọi giữa service và endpoint nội bộ | Có thể thiếu chi tiết về schema hoặc ngữ nghĩa |
| Cloud inventory | API gateway, function, load balancer và endpoint managed service | Cần đối chiếu cấu hình và tài khoản khác |
| Ứng dụng client | Endpoint được nhúng trong web/mobile/desktop client | Có thể có endpoint không còn dùng hoặc chỉ xuất hiện ở runtime |
| Nhà cung cấp và đối tác | API tích hợp, webhook và callback | Phụ thuộc dữ liệu và quyền truy cập từ đối tác |

Ghi lại thời điểm, phương pháp, tài khoản và phạm vi của từng nguồn. Khi hai nguồn mâu thuẫn, không tự động chọn nguồn mới nhất theo timestamp; cần xác minh API có được triển khai và sử dụng thực tế hay không.

## 4. Phương pháp khám phá thụ động và chủ động

### Khám phá thụ động

Khám phá thụ động thu thập dữ liệu đã tồn tại mà không gửi request kiểm tra mới đến endpoint. Có thể phân tích tài liệu API, mã nguồn, cấu hình gateway, log truy cập, DNS, certificate, service mesh, telemetry và danh mục nhà cung cấp.

Ưu điểm là ít ảnh hưởng đến dịch vụ và có thể cho biết cách API được sử dụng thực tế. Hạn chế là phụ thuộc vào độ bao phủ log và thời gian quan sát; endpoint ít được gọi hoặc chỉ được kích hoạt theo điều kiện đặc biệt có thể không xuất hiện. Vì vậy, cần lưu khoảng thời gian quan sát và độ tin cậy của từng phát hiện.

### Khám phá chủ động

Khám phá chủ động gửi request có kiểm soát để xác nhận hostname, path, method, giao thức, trạng thái phản hồi và một số thuộc tính an toàn. Có thể sử dụng tài liệu API để kiểm tra endpoint đã biết, dò route trong môi trường được phép hoặc xác minh các phiên bản được công bố.

Thiết lập giới hạn trước khi chạy: danh sách đích, phương thức cho phép, tốc độ request, thời gian, danh tính thử nghiệm, dữ liệu không nhạy cảm và điều kiện dừng. Ưu tiên request không thay đổi trạng thái. Tránh gửi payload gây tác động, thử đăng nhập hàng loạt, tạo giao dịch hoặc truy cập dữ liệu thật khi chưa có kế hoạch kiểm thử riêng.

Phản hồi 401 hoặc 403 vẫn có thể chứng minh endpoint tồn tại. Phản hồi 404 không nhất thiết chứng minh endpoint không tồn tại vì gateway có thể che giấu route. Kết quả cần được đối chiếu với log, cấu hình và tài liệu.

## 5. Chuẩn hóa inventory API

Mỗi API hoặc operation nên có định danh ổn định và các thuộc tính đủ để quản lý:

- Tên API, service, domain/hostname và endpoint/path.
- Giao thức và kiểu API: REST, GraphQL, gRPC, SOAP, webhook hoặc loại khác.
- Method hoặc operation, phiên bản API và schema tham chiếu.
- Môi trường, vùng triển khai, gateway, upstream và chủ sở hữu kỹ thuật.
- Mục đích nghiệp vụ, consumer, đối tác và nhóm người dùng.
- Cơ chế xác thực, authorization scope, role và danh tính gọi.
- Loại dữ liệu được nhận/trả, mức nhạy cảm và luồng dữ liệu liên quan.
- Mức phơi lộ: Internet, đối tác, nội bộ hoặc quản trị.
- Trạng thái vòng đời: planned, active, deprecated, retired hoặc unknown.
- Nguồn bằng chứng, thời điểm quan sát và mức độ tin cậy.

Chuẩn hóa hostname, path, method, version và tên service để tránh tạo nhiều bản ghi cho cùng một operation. Với API động, ghi lại mẫu route và quy tắc tham số thay vì lưu giá trị ID cụ thể. Không đưa token, secret, dữ liệu cá nhân hoặc nội dung request nhạy cảm vào inventory.

## 6. Phát hiện API shadow, orphaned và zombie

API shadow là API đang hoạt động nhưng không xuất hiện trong danh mục hoặc quy trình quản lý chính thức. API orphaned có thể tồn tại nhưng không còn chủ sở hữu rõ ràng. API zombie là endpoint cũ hoặc phiên bản đã được tuyên bố ngừng dùng nhưng vẫn có thể truy cập.

Đối chiếu nhiều tập dữ liệu để tìm điểm bất thường:

- Endpoint trong access log không có trong OpenAPI hoặc catalog.
- Route được cấu hình tại gateway nhưng không có service owner.
- Domain hoặc certificate trỏ đến dịch vụ không còn trong inventory.
- API cũ vẫn nhận request sau thời điểm deprecation.
- Service có route quản trị hoặc debug không xuất hiện trong tài liệu.
- API được triển khai ở staging hoặc tài khoản cloud ít được kiểm soát.
- Client hoặc đối tác tiếp tục gọi version đã bị thay thế.

Trước khi xóa hoặc chặn một API, xác minh consumer và tác động phụ thuộc. API không xuất hiện trong log một thời gian chưa chắc không còn được dùng; có thể là endpoint theo mùa, phục vụ batch hoặc chỉ được gọi khi xảy ra sự cố. Xác định chủ sở hữu, thời hạn thông báo deprecation và kế hoạch chuyển đổi.

## 7. Đánh giá bề mặt tấn công của API

Sau khi phát hiện, đánh giá các thuộc tính có ảnh hưởng đến rủi ro:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Authentication | API có xác thực mọi request cần bảo vệ không? Token có thời hạn và audience phù hợp không? |
| Authorization | Quyền được kiểm tra ở cấp operation và object hay chỉ ở gateway? |
| Input | Schema, kiểu dữ liệu, kích thước và giá trị biên có được xác thực không? |
| Output | Response có tiết lộ trường nội bộ hoặc dữ liệu vượt quyền không? |
| Rate/resource limit | Có giới hạn request, kích thước payload, concurrency và chi phí không? |
| Network exposure | Endpoint có thể truy cập từ vùng ngoài dự kiến không? |
| Version/lifecycle | Version cũ còn hoạt động không và có kế hoạch loại bỏ không? |
| Logging | Có ghi nhận actor, operation, kết quả và correlation ID phù hợp không? |
| Dependency/integration | API gọi dịch vụ nào, chia sẻ secret nào và tin cậy callback ra sao? |

Discovery không tự động chứng minh API an toàn. Inventory cung cấp phạm vi và ngữ cảnh để lập kế hoạch xác minh bảo mật, kiểm thử phân quyền, validation, giới hạn tài nguyên và xử lý lỗi. Không đánh đồng việc endpoint phản hồi đúng với việc kiểm soát bảo mật hoạt động đúng.

## 8. Quy trình API discovery có thể lặp lại

```mermaid
flowchart TD
    A[Phạm vi domain, cloud, repo và service] --> B[Thu thập tài liệu, cấu hình, code, log]
    B --> C[Chuẩn hóa endpoint và operation]
    C --> D[Đối chiếu nguồn và phát hiện chênh lệch]
    D --> E[Khám phá chủ động có kiểm soát]
    E --> F[Phân loại public, internal, admin, legacy]
    F --> G[Đánh giá owner, auth, data và exposure]
    G --> H[Cập nhật inventory và backlog]
    H --> I[Theo dõi drift và discovery định kỳ]
```

Quy trình nên có các hoạt động sau:

1. **Lập phạm vi:** xác định domain, account, cluster, repository và môi trường được phép.
2. **Thu thập:** lấy dữ liệu từ tài liệu, source code, gateway, DNS, log, service mesh và nhà cung cấp.
3. **Chuẩn hóa:** gộp bản ghi trùng, chuẩn hóa operation và gắn nguồn bằng chứng.
4. **Đối chiếu:** tìm endpoint chỉ xuất hiện ở một nguồn, route không có owner và version không khớp.
5. **Xác minh:** thực hiện kiểm tra chủ động nhẹ trong phạm vi được phê duyệt.
6. **Phân loại:** đánh dấu mức phơi lộ, loại dữ liệu, auth, lifecycle và mức tin cậy.
7. **Xử lý:** gán owner, tài liệu hóa, giới hạn truy cập, deprecate hoặc retire API không cần thiết.
8. **Duy trì:** cập nhật theo release, thay đổi cấu hình và chu kỳ quét định kỳ.

## 9. Ví dụ: phát hiện API quản trị bị bỏ quên

Inventory chính thức của một dịch vụ chỉ liệt kê các endpoint `/v2/orders` và `/v2/customers`. Khi đối chiếu access log với route table và cấu hình gateway, nhóm phát hiện một endpoint `/internal/diagnostics` vẫn nhận request từ một dải mạng đối tác. Endpoint này được tạo cho hoạt động hỗ trợ cũ, không có trong tài liệu API và không có owner hiện tại.

Nhóm xác minh endpoint trong staging trước, sau đó kiểm tra production bằng request không làm thay đổi trạng thái theo phạm vi được duyệt. Log cho thấy endpoint trả về thông tin phiên bản và một phần cấu hình. Nhóm xác định consumer, kiểm tra quyền gateway và đánh giá dữ liệu trả về. Sau khi xác nhận không còn consumer hợp lệ, nhóm gỡ route, kiểm tra endpoint không còn truy cập được từ các vùng nguồn, cập nhật inventory và lưu bằng chứng thay đổi.

Nếu endpoint vẫn cần cho vận hành, nhóm phải gán owner, giới hạn truy cập vào mạng quản trị, yêu cầu xác thực mạnh, loại bỏ dữ liệu nhạy cảm khỏi response và thêm log. Kết quả discovery được chuyển thành công việc kiểm soát cụ thể.

## 10. Chỉ số và bằng chứng

Đánh giá chương trình discovery bằng các chỉ số có thể đối chiếu:

| Chỉ số | Ý nghĩa |
|---|---|
| Độ bao phủ domain/service | Tỷ lệ phạm vi được kiểm kê và có nguồn dữ liệu cập nhật |
| API có owner | Tỷ lệ API active được gán chủ sở hữu chịu trách nhiệm |
| API shadow | Số endpoint thực tế chưa có trong catalog hoặc tài liệu |
| API zombie/legacy | Số endpoint cũ vẫn hoạt động sau deprecation |
| Độ trễ cập nhật inventory | Thời gian từ khi API thay đổi đến khi catalog phản ánh |
| API có auth và data classification | Tỷ lệ operation được mô tả về quyền và dữ liệu |
| Phát hiện được xác minh | Tỷ lệ endpoint mới được xác nhận bằng nhiều nguồn |

Lưu bằng chứng gồm danh sách phạm vi, nguồn thu thập, thời điểm, kết quả diff, request kiểm tra được phép, log phản hồi, owner xác nhận và thay đổi xử lý. Giới hạn quyền truy cập vào inventory vì nó có thể tiết lộ endpoint quản trị, cấu trúc nội bộ và luồng dữ liệu.

## 11. Lỗi thường gặp

- **Chỉ đọc tài liệu OpenAPI:** bỏ sót endpoint chưa được tài liệu hóa hoặc cấu hình runtime. Kết hợp code, gateway và telemetry.
- **Chỉ quét hostname công khai:** không thấy API nội bộ, quản trị hoặc cloud endpoint. Bổ sung service mesh và inventory cloud.
- **Dùng active scan không có phạm vi:** có thể gây tải, tạo dữ liệu hoặc kích hoạt giao dịch. Xác định đích, tốc độ, phương thức và điều kiện dừng.
- **Coi 401/403 là không có API:** phản hồi có thể chứng minh endpoint tồn tại nhưng yêu cầu quyền. Ghi nhận trạng thái và xác minh bằng nguồn khác.
- **Không phân loại API theo dữ liệu và quyền:** khiến endpoint rủi ro cao bị đánh giá như API thông thường. Gắn data classification và authorization.
- **Xóa API cũ ngay khi không thấy traffic:** có thể làm hỏng batch hoặc tích hợp theo mùa. Xác minh consumer và thông báo deprecation.
- **Inventory không có owner:** phát hiện không được chuyển thành hành động. Gán nhóm chịu trách nhiệm và SLA cập nhật.
- **Không cập nhật sau release:** catalog nhanh chóng lỗi thời. Tích hợp discovery với quy trình build, deploy và review kiến trúc.

## 12. Checklist API discovery

- [ ] Xác định domain, account cloud, repository, gateway, cluster và môi trường được phép.
- [ ] Thu thập tài liệu API, source code, route, gateway, DNS, certificate, log và telemetry.
- [ ] Ghi rõ thời gian quan sát, phương pháp và giới hạn của từng nguồn.
- [ ] Chuẩn hóa endpoint, method, protocol, version và service owner.
- [ ] Phân loại API public, partner, internal, administrative, legacy và third-party.
- [ ] Gắn authentication, authorization, dữ liệu và mức phơi lộ cho từng operation.
- [ ] Đối chiếu để tìm shadow, orphaned, zombie và endpoint không có tài liệu.
- [ ] Chỉ thực hiện active discovery trong phạm vi được phê duyệt và có giới hạn tải.
- [ ] Xác minh consumer trước khi deprecate hoặc retire API.
- [ ] Cập nhật inventory sau thay đổi và theo dõi drift định kỳ.

## Kết luận

API discovery giúp tổ chức biết các giao diện thực sự đang tồn tại và cách chúng mở rộng bề mặt tấn công. Kết quả đáng tin cậy cần kết hợp tài liệu, mã nguồn, cấu hình triển khai và hoạt động runtime; phân loại quyền, dữ liệu và mức phơi lộ; đồng thời gán owner cho từng API. Khi discovery được lặp lại sau mỗi thay đổi và được chuyển thành hành động xử lý, tổ chức có thể giảm API bị bỏ quên và xác minh hệ thống trong phạm vi đầy đủ hơn.
