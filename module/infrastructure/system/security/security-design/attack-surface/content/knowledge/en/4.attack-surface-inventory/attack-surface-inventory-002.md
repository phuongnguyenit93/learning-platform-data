# Service inventory: kiểm kê dịch vụ và điểm tương tác

**Service inventory** là danh mục có cấu trúc về các dịch vụ mà tổ chức cung cấp, vận hành hoặc phụ thuộc. Một dịch vụ có thể là ứng dụng web, API, backend xử lý nghiệp vụ, nền tảng dữ liệu, dịch vụ định danh, thành phần mạng, workload cloud hoặc dịch vụ SaaS của nhà cung cấp. Danh mục dịch vụ giúp trả lời các câu hỏi: dịch vụ nào đang tồn tại, phục vụ ai, ai chịu trách nhiệm, có thể được tiếp cận qua đâu, xử lý dữ liệu gì và phụ thuộc vào thành phần nào?

Trong quản lý bề mặt tấn công, kiểm kê dịch vụ là bước nối các tài sản kỹ thuật rời rạc thành những đơn vị có ý nghĩa vận hành và bảo mật. Một dịch vụ thường có nhiều tài nguyên phía dưới như load balancer, container, database, queue, role và secret. Ngược lại, một tài nguyên dùng chung có thể phục vụ nhiều dịch vụ. Vì vậy, danh mục dịch vụ cần giữ được quan hệ giữa dịch vụ logic, tài nguyên triển khai, giao diện, danh tính và luồng dữ liệu.

Mục tiêu của bài học là xây dựng danh mục dịch vụ đủ tin cậy để nhận diện điểm vào, xác định chủ sở hữu, phân tích đường tấn công, ưu tiên gia cố và theo dõi thay đổi. Danh mục cần được cập nhật liên tục vì dịch vụ có thể được tạo mới, đổi endpoint, thêm tích hợp, chuyển chủ sở hữu hoặc ngừng hoạt động.

## 1. Dịch vụ là đơn vị kiểm kê như thế nào?

Một dịch vụ là một năng lực kỹ thuật hoặc nghiệp vụ có mục đích và phạm vi trách nhiệm tương đối rõ. Ví dụ, “xử lý đơn hàng” có thể bao gồm API nhận đơn, dịch vụ tính giá, hàng đợi xử lý, database và tích hợp thanh toán. Các thành phần này phối hợp để cung cấp một năng lực cho người dùng hoặc dịch vụ khác.

Không nên đồng nhất dịch vụ với một máy chủ, một repository hoặc một hostname. Một ứng dụng có thể triển khai trên nhiều workload và nhiều region; một API gateway có thể phục vụ nhiều dịch vụ; một hostname có thể trỏ qua CDN đến nhiều backend. Kiểm kê cần xác định đơn vị logic trước, sau đó liên kết các thành phần kỹ thuật và điểm tương tác có liên quan.

| Đối tượng | Vai trò trong kiểm kê | Ví dụ |
|---|---|---|
| Dịch vụ (*service*) | Đơn vị cung cấp năng lực, có owner và mục đích | Order Processing, Identity Service |
| Ứng dụng (*application*) | Phần mềm hoặc nhóm phần mềm thực hiện chức năng | Web portal, mobile backend |
| Giao diện (*interface*) | Cách người hoặc hệ thống tương tác với dịch vụ | REST API, GraphQL, webhook, giao diện quản trị |
| Endpoint | Địa chỉ hoặc điểm định tuyến cụ thể của giao diện | `api.example.com/v1/orders` |
| Tài nguyên triển khai | Thành phần chạy hoặc hỗ trợ dịch vụ | Container, VM, database, queue, load balancer |
| Tích hợp (*integration*) | Quan hệ trao đổi dữ liệu hoặc lệnh với hệ thống khác | Payment provider, identity provider, SaaS connector |

Danh mục dịch vụ không thay thế inventory tài nguyên cloud, CMDB, danh mục ứng dụng hay SBOM. Nó liên kết những nguồn này theo một góc nhìn dịch vụ để người đánh giá hiểu thành phần nào đang hỗ trợ một năng lực và điểm tương tác nào có thể ảnh hưởng đến năng lực đó.

### 1.1. Phạm vi dịch vụ cần đưa vào danh mục

Phạm vi nên bao gồm dịch vụ do tổ chức tự phát triển, dịch vụ nền tảng dùng chung và dịch vụ bên ngoài mà hệ thống phụ thuộc. Có thể phân nhóm như sau:

- **Dịch vụ hướng người dùng:** website, mobile backend, cổng khách hàng, cổng đối tác và ứng dụng nội bộ.
- **Dịch vụ API và tích hợp:** REST, GraphQL, gRPC, webhook, message broker, event bus và API đối tác.
- **Dịch vụ nghiệp vụ phía sau:** xử lý thanh toán, quản lý đơn hàng, tìm kiếm, thông báo, xử lý tệp và báo cáo.
- **Dịch vụ nền tảng:** định danh, DNS, logging, monitoring, secrets, cấu hình, lưu trữ và cơ sở dữ liệu dùng chung.
- **Dịch vụ vận hành và phát hành:** CI/CD, artifact registry, quản lý cấu hình, công cụ hỗ trợ và truy cập quản trị.
- **Dịch vụ bên thứ ba:** SaaS, cổng thanh toán, gửi email/SMS, phân tích, hỗ trợ khách hàng và dịch vụ xác minh danh tính.

Một dịch vụ chỉ dùng nội bộ vẫn cần được kiểm kê nếu nó xử lý dữ liệu quan trọng, có quyền đặc quyền hoặc có thể tác động đến dịch vụ khác. Từ “internal” mô tả phạm vi dự kiến, không chứng minh rằng điểm vào chỉ có thể được tiếp cận bởi người đáng tin cậy.

## 2. Những thông tin cần ghi nhận cho mỗi dịch vụ

Một bản ghi dịch vụ nên đủ thông tin để đội ngũ hiểu mục đích, owner, mức độ quan trọng và bề mặt tương tác. Không phải trường nào cũng áp dụng cho mọi dịch vụ, nhưng trạng thái thiếu dữ liệu cần được thể hiện rõ.

| Nhóm thông tin | Trường nên ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Service ID, tên, mô tả, phiên bản hoặc trạng thái | Đây là dịch vụ nào và làm nhiệm vụ gì? |
| Trách nhiệm | Owner team, technical owner, kênh liên hệ, đơn vị nghiệp vụ | Ai xử lý thay đổi và sự cố? |
| Phân loại | Môi trường, mức độ quan trọng, tier, dữ liệu xử lý | Sự cố ảnh hưởng đến đâu và dữ liệu nào liên quan? |
| Khả năng tiếp cận | Public/private, hostname, endpoint, cổng, giao thức, vùng mạng | Ai hoặc hệ thống nào có thể gọi dịch vụ? |
| Xác thực và phân quyền | Cơ chế xác thực, danh tính workload, mô hình quyền | Ai được gọi và được thực hiện hành động gì? |
| Luồng dữ liệu | Nguồn, đích, loại dữ liệu, lưu trữ, chia sẻ | Dữ liệu đi qua những ranh giới nào? |
| Phụ thuộc | Dịch vụ gọi đến, dịch vụ được gọi, tài nguyên hỗ trợ | Sự cố ở đâu có thể ảnh hưởng dịch vụ? |
| Vận hành | Repository, pipeline, lịch triển khai, logging, monitoring | Dịch vụ được thay đổi và quan sát ra sao? |
| Vòng đời | Ngày tạo, ngày rà soát, trạng thái ngừng sử dụng | Thông tin còn đúng và dịch vụ còn cần thiết không? |

Nên có định danh ổn định như `service_id` thay vì chỉ dùng tên hiển thị. Tên có thể thay đổi khi tái thương hiệu hoặc tái cấu trúc; định danh ổn định giúp liên kết ticket, phát hiện, sơ đồ, repository và tài nguyên qua thời gian.

### 2.1. Ghi nhận giao diện và endpoint

Mỗi dịch vụ có thể có nhiều giao diện: giao diện người dùng, API công khai, API nội bộ, endpoint quản trị, webhook, cổng truyền tệp, giao tiếp qua queue hoặc kênh điều khiển. Hãy lập bản ghi cho từng giao diện thay vì chỉ ghi một hostname chung.

Với API, thông tin hữu ích gồm base URL, path hoặc nhóm route, phương thức, phiên bản, giao thức, loại dữ liệu, yêu cầu xác thực, kiểm tra quyền và giới hạn tốc độ. Với webhook, cần ghi nguồn gửi hợp lệ, cơ chế xác minh chữ ký hoặc token, cách chống phát lại và chính sách xử lý sự kiện trùng lặp. Với giao diện quản trị, cần ghi rõ mạng hoặc danh tính được phép truy cập và quy trình cấp quyền.

Không phải lúc nào cũng cần lưu mọi route ở cùng mức chi tiết. Có thể nhóm theo API product hoặc chức năng, nhưng các route nhạy cảm như quản trị, xuất dữ liệu, thay đổi quyền, hoàn tiền hoặc tải tệp cần được nhận diện riêng để đánh giá quyền và tác động.

### 2.2. Ghi nhận danh tính và quyền

Đối với mỗi giao diện, xác định ai có thể gọi: người dùng cuối, nhân viên, đối tác, service account hay workload identity. Ghi cơ chế xác thực như session, OAuth/OIDC, mutual TLS, signed request hoặc token dịch vụ. Sau đó xác định quyền được kiểm tra ở cấp chức năng, đối tượng và dữ liệu như thế nào.

Một dịch vụ có xác thực không đồng nghĩa mọi yêu cầu đã được phân quyền đúng. Ví dụ, API có thể xác minh token hợp lệ nhưng vẫn cho phép người dùng truy cập bản ghi của người khác nếu thiếu kiểm tra quyền theo đối tượng. Danh mục nên nêu cơ chế và phạm vi quyền cần xác minh, không chỉ đánh dấu “authentication enabled”.

## 3. Nguồn phát hiện và xây dựng danh mục dịch vụ

Không có một nguồn đơn lẻ phản ánh đầy đủ dịch vụ đang hoạt động. Nên tổng hợp từ nguồn khai báo, nguồn triển khai và nguồn quan sát runtime, đồng thời lưu nguồn gốc và thời điểm thu thập.

### 3.1. Nguồn quản lý và kiến trúc

Các nguồn ban đầu có thể gồm danh mục ứng dụng, CMDB, service catalog, sơ đồ kiến trúc, tài liệu API, danh sách owner, hồ sơ mua sắm SaaS và danh mục nhà cung cấp. Chúng giúp xác định mục đích nghiệp vụ, trách nhiệm và phụ thuộc đã biết. Tuy nhiên, tài liệu có thể lỗi thời hoặc chưa bao gồm dịch vụ mới.

### 3.2. Nguồn phát triển và triển khai

Repository, manifest triển khai, IaC, pipeline CI/CD, container registry, service mesh, Kubernetes service discovery và cấu hình API gateway có thể cho biết dịch vụ nào được build, triển khai hoặc định tuyến. Dữ liệu này giúp nối tên dịch vụ với workload và phiên bản đang chạy.

Một repository không nhất thiết tương ứng một dịch vụ; một dịch vụ có thể được tạo từ nhiều repository. Tương tự, một pipeline có thể triển khai nhiều service. Cần dùng metadata và quan hệ triển khai để liên kết, tránh suy luận chỉ từ tên repository.

### 3.3. Nguồn mạng và runtime

DNS, certificate inventory, load balancer, CDN, firewall, API gateway, ingress controller, service mesh, log truy cập và telemetry có thể cho thấy endpoint đang được sử dụng. Các nguồn này đặc biệt hữu ích để phát hiện hostname cũ, endpoint không có trong tài liệu hoặc dịch vụ được công khai ngoài dự kiến.

Quan sát runtime có thể không thấy dịch vụ ít được sử dụng hoặc chỉ được kích hoạt theo sự kiện. Vì vậy, kết quả không có traffic trong một khoảng thời gian không chứng minh dịch vụ không còn tồn tại. Cần đối chiếu với cấu hình, owner và lịch sử vận hành trước khi đưa ra quyết định.

### 3.4. Nguồn danh tính và bên thứ ba

Hệ thống IAM, SSO, OAuth application registry, danh sách service principal, secret manager, hệ thống quản lý nhà cung cấp và hồ sơ tích hợp giúp tìm dịch vụ hoặc kết nối có quyền truy cập dữ liệu. Đặc biệt, OAuth app và token cấp cho SaaS có thể tạo đường truy cập mà sơ đồ mạng truyền thống không thể hiện.

Với dịch vụ bên thứ ba, ghi nhận tên nhà cung cấp, chủ sở hữu nội bộ, mục đích, loại dữ liệu chia sẻ, quyền tích hợp, phương thức xác thực, vị trí xử lý dữ liệu nếu đã biết và cách thu hồi quyền. Hợp đồng hoặc hồ sơ mua sắm có thể xác nhận dịch vụ được phê duyệt, nhưng vẫn cần xác minh tích hợp nào thực sự đang hoạt động.

### 3.5. Hợp nhất và xác minh

Khi tổng hợp, chuẩn hóa Service ID, tên, owner, environment và loại giao diện. Dùng hostname, API identifier, deployment label, repository URL hoặc provider tenant ID làm khóa liên kết phù hợp. Giữ lại nguồn và thời điểm quan sát để có thể xử lý dữ liệu xung đột.

Một dịch vụ mới phát hiện từ runtime nhưng chưa có trong catalog cần được đưa vào trạng thái `pending-owner` hoặc `pending-validation`. Nhóm chịu trách nhiệm inventory có thể lần theo DNS, certificate, pipeline, IAM, repository và ticket để tìm owner; owner cần xác nhận mục đích và phạm vi trước khi bản ghi được coi là đã xác minh.

## 4. Mô hình hóa quan hệ giữa dịch vụ

Một dịch vụ hiếm khi hoạt động độc lập. Nó có thể nhận yêu cầu từ frontend, xác thực qua identity provider, ghi dữ liệu vào database, gửi sự kiện đến queue và gọi nhà cung cấp bên ngoài. Những quan hệ này tạo thành đường đi của dữ liệu và quyền, đồng thời cho biết sự cố có thể lan sang đâu.

Nên ghi nhận các kiểu quan hệ sau:

- **Consumes:** dịch vụ gọi hoặc sử dụng dịch vụ khác.
- **Provides to:** dịch vụ cung cấp API hoặc dữ liệu cho dịch vụ khác.
- **Authenticates with:** dịch vụ dựa vào nhà cung cấp danh tính nào.
- **Stores in:** dịch vụ lưu dữ liệu ở database, object storage hoặc data platform nào.
- **Publishes / subscribes:** dịch vụ gửi hoặc nhận sự kiện qua queue hay event bus.
- **Integrates with:** dịch vụ trao đổi dữ liệu với nhà cung cấp hoặc hệ thống đối tác nào.
- **Deployed by:** pipeline hoặc nền tảng nào triển khai dịch vụ.
- **Owned by:** nhóm nào chịu trách nhiệm và nhóm nào là bên phụ thuộc.

Ví dụ một luồng đặt hàng có thể được biểu diễn như sau:

```mermaid
flowchart LR
    USER[Khách hàng] --> WEB[Web storefront]
    WEB --> API[Order API]
    API --> IDP[Identity provider]
    API --> DB[(Orders database)]
    API --> QUEUE[Order event queue]
    QUEUE --> WORKER[Fulfillment worker]
    WORKER --> PAY[Payment provider]
    WORKER --> MSG[Notification service]
```

Sơ đồ cần được bổ sung nhãn về giao thức, loại dữ liệu, danh tính và ranh giới tin cậy khi áp dụng cho hệ thống thật. Ví dụ, cần phân biệt token người dùng được gửi đến Order API với danh tính workload mà worker dùng khi gọi Payment provider. Hai luồng có chủ thể, quyền và hậu quả khác nhau.

### 4.1. Dùng quan hệ để nhận diện đường tấn công

Giả sử một dịch vụ API công khai nhận yêu cầu, dùng role có quyền đọc dữ liệu đơn hàng và gửi sự kiện đến queue. Nếu API có lỗi phân quyền, dữ liệu có thể bị truy cập trái phép. Nếu queue cho phép producer không phù hợp gửi sự kiện giả, worker phía sau có thể thực hiện hành động ngoài ý muốn. Vì vậy, việc đánh giá API cần xem cả quyền truy cập dữ liệu, quyền publish sự kiện và hành vi của consumer.

Khi lập một đường tấn công, hãy mô tả điểm bắt đầu, dịch vụ trung gian, giao diện, danh tính, dữ liệu, ranh giới tin cậy và tài sản đích. Phân biệt bước đã xác minh với giả định cần kiểm thử. Một quan hệ phụ thuộc tự nó không chứng minh có thể khai thác; rủi ro hình thành từ cách kết hợp khả năng tiếp cận, quyền và điểm yếu.

## 5. Phân loại và ưu tiên dịch vụ

Danh mục cần giúp đội ngũ xác định dịch vụ nào cần rà soát trước. Có thể phân loại theo mức độ quan trọng nghiệp vụ, loại dữ liệu, phạm vi tiếp cận, quyền đặc quyền và vai trò trong kiến trúc.

### 5.1. Mức độ quan trọng

Một mô hình đơn giản có thể chia dịch vụ thành các mức:

| Mức | Đặc điểm tham khảo | Cách ưu tiên bảo mật |
|---|---|---|
| Critical | Hỗ trợ quy trình cốt lõi, xử lý dữ liệu nhạy cảm hoặc có quyền ảnh hưởng rộng | Owner rõ ràng, rà soát thay đổi chặt, giám sát liên tục và kiểm thử theo kế hoạch |
| High | Ảnh hưởng đáng kể đến khách hàng, dữ liệu hoặc nhiều dịch vụ khác | Kiểm kê giao diện và quyền đầy đủ, theo dõi phụ thuộc và xử lý phát hiện ưu tiên |
| Medium | Phạm vi ảnh hưởng có giới hạn, có biện pháp kiểm soát và phụ thuộc xác định | Rà soát theo chu kỳ, xác minh thay đổi và theo dõi rủi ro |
| Low | Dịch vụ ít quan trọng, không xử lý dữ liệu nhạy cảm và có phạm vi giới hạn | Duy trì owner, inventory và baseline phù hợp |

Tiêu chí cụ thể cần được tổ chức thống nhất. Một dịch vụ nội bộ có quyền quản trị trên nhiều account có thể có mức quan trọng cao dù không có endpoint công khai. Một website công khai chỉ cung cấp nội dung tĩnh có thể có tác động thấp hơn API quản lý giao dịch.

### 5.2. Đánh giá theo bề mặt tương tác

Với từng dịch vụ, xem xét:

- Có bao nhiêu giao diện và endpoint đang hoạt động?
- Những giao diện nào công khai, nội bộ, quản trị hoặc dành cho đối tác?
- Có cơ chế xác thực và phân quyền riêng cho từng loại tương tác không?
- Dịch vụ xử lý dữ liệu nhạy cảm hoặc có quyền đặc biệt nào?
- Có phụ thuộc vào dịch vụ dùng chung hoặc nhà cung cấp bên ngoài không?
- Có endpoint cũ, phiên bản không còn hỗ trợ hoặc tích hợp không còn sử dụng không?
- Có log, cảnh báo và owner đủ khả năng xử lý phát hiện không?

Không nên dùng số lượng endpoint làm thước đo rủi ro duy nhất. Một endpoint quản trị có quyền rộng có thể quan trọng hơn hàng trăm endpoint chỉ đọc dữ liệu công khai. Hãy kết hợp khả năng tiếp cận, quyền, dữ liệu, mức độ quan trọng và khả năng lan rộng.

## 6. Duy trì service inventory theo vòng đời

Danh mục dịch vụ cần thay đổi cùng hệ thống. Nên tích hợp việc cập nhật inventory vào quy trình tạo dịch vụ, phát hành, thay đổi kiến trúc, mua dịch vụ bên thứ ba và ngừng hoạt động.

Một vòng đời tham khảo gồm:

1. **Đăng ký:** khi đề xuất dịch vụ mới, cấp Service ID, xác định owner, mục đích, môi trường và mức độ quan trọng.
2. **Thiết kế:** khai báo giao diện, dữ liệu, danh tính, phụ thuộc và ranh giới tin cậy.
3. **Triển khai:** liên kết repository, pipeline, tài nguyên runtime, endpoint và cấu hình thực tế.
4. **Vận hành:** cập nhật thay đổi, theo dõi phơi lộ, quyền, dependency và cảnh báo.
5. **Rà soát:** owner xác nhận định kỳ rằng dịch vụ, endpoint và tích hợp còn cần thiết.
6. **Ngừng sử dụng:** thu hồi DNS, chứng thư, token, quyền, endpoint, secret và dữ liệu theo chính sách; cập nhật các dịch vụ phụ thuộc.

### 6.1. Xử lý endpoint và dịch vụ mồ côi

Endpoint mồ côi có thể xuất hiện khi dịch vụ đã chuyển phiên bản, đổi nhà cung cấp hoặc ngừng hoạt động nhưng DNS, certificate, API gateway route hay firewall rule vẫn còn. Những điểm này có thể tạo rủi ro chiếm quyền tên miền, truy cập nhầm backend hoặc để lộ giao diện cũ.

Trước khi xóa endpoint, xác minh traffic, owner, phụ thuộc và thời gian lưu giữ. Nếu endpoint không còn cần thiết, thu hồi route, DNS, certificate, token và rule liên quan theo quy trình thay đổi. Ghi nhận bằng chứng đã ngừng hoạt động để tránh endpoint được tái tạo ngoài ý muốn.

### 6.2. Phát hiện thay đổi dịch vụ

Các thay đổi cần được phản ánh vào danh mục gồm:

- Thêm hoặc xóa hostname, endpoint, route hoặc phiên bản API.
- Thay đổi phạm vi công khai, ingress, egress hoặc cơ chế định tuyến.
- Thay đổi xác thực, quyền, OAuth application hoặc danh tính workload.
- Thêm dữ liệu, database, queue hoặc nhà cung cấp mới.
- Thay đổi owner, repository, pipeline hoặc nền tảng triển khai.
- Thay đổi mức độ quan trọng hoặc trạng thái vòng đời.

Có thể dùng sự kiện từ API gateway, DNS, cloud audit, service mesh, CI/CD và hệ thống IAM để phát hiện thay đổi. Khi một thay đổi không khớp với hồ sơ được phê duyệt, cần xác định người thực hiện, mục đích và tác động trước khi cập nhật trạng thái chính thức.

## 7. Ví dụ bản ghi service inventory

Ví dụ dưới đây mô tả dịch vụ xử lý đơn hàng. Các giá trị chỉ nhằm minh họa cấu trúc bản ghi.

```yaml
service:
  id: SVC-ORDER-001
  name: Order API
  description: Receive and manage customer orders
  environment: production
  criticality: high
ownership:
  owner_team: commerce-platform
  technical_contact: commerce-oncall
  business_owner: order-operations
interfaces:
  - id: IF-ORDER-PUBLIC
    type: REST API
    endpoint: https://api.example.com/v1/orders
    exposure: public
    authentication: OIDC access token
    authorization: customer-and-order-level
    data: order-details
  - id: IF-ORDER-ADMIN
    type: Admin API
    endpoint: https://admin-api.example.com/orders
    exposure: restricted
    authentication: workforce-identity
    authorization: privileged-role
dependencies:
  consumes:
    - identity-provider
    - pricing-service
  stores_in:
    - orders-database
  publishes_to:
    - order-event-queue
integrations:
  - payment-provider
operations:
  repository: commerce/order-api
  deployment_pipeline: order-api-production
  logging: centralized-audit
lifecycle:
  state: active
  last_owner_review: "2026-11-28"
inventory:
  source: service-catalog-and-runtime-discovery
  validation_status: confirmed
```

Từ bản ghi, người đánh giá có thể nhận ra dịch vụ có hai giao diện với phạm vi truy cập khác nhau. API công khai dùng token người dùng và cần kiểm tra quyền theo khách hàng cùng đơn hàng; Admin API dùng danh tính nhân viên và vai trò đặc quyền. Các phụ thuộc cho biết cần xem xét identity provider, pricing service, database, queue và payment provider khi phân tích đường tấn công.

Thông tin trong catalog cần được xác minh với cấu hình đang chạy. Nếu `exposure: restricted` nhưng route thực tế có thể truy cập từ Internet, cần ghi nhận sai lệch và xử lý. Không coi bản ghi do nhóm phát triển tự khai báo là bằng chứng duy nhất cho trạng thái runtime.

## 8. Tự động hóa và đo lường chất lượng inventory

Ở quy mô lớn, có thể tự động hóa việc phát hiện endpoint, workload và quan hệ triển khai, sau đó hợp nhất vào service catalog. Tự động hóa nên giảm thời gian phát hiện và giúp so sánh thay đổi, trong khi owner vẫn xác nhận mục đích nghiệp vụ, mức độ quan trọng và trách nhiệm.

Một quy trình tự động hóa có thể thực hiện như sau:

1. Thu thập dịch vụ từ catalog, repository, IaC, pipeline, API gateway, DNS, certificate và runtime discovery.
2. Chuẩn hóa định danh, tên, environment, owner, endpoint và loại giao diện.
3. Ghép dịch vụ với tài nguyên triển khai và các dịch vụ phụ thuộc.
4. Phát hiện bản ghi trùng, endpoint không có owner và dịch vụ runtime chưa được đăng ký.
5. So sánh thay đổi với trạng thái đã xác nhận hoặc quy trình change management.
6. Gửi yêu cầu xác minh cho owner và theo dõi thời hạn.
7. Đưa điểm phơi lộ hoặc quyền bất thường vào quy trình quản lý rủi ro.

Chất lượng danh mục có thể được theo dõi bằng:

- Tỷ lệ dịch vụ quan trọng có owner được xác nhận.
- Tỷ lệ endpoint quan trọng có giao thức, exposure, cơ chế xác thực và owner.
- Tỷ lệ dịch vụ có dependency và luồng dữ liệu được ghi nhận.
- Số dịch vụ runtime chưa có trong catalog.
- Số endpoint không còn owner hoặc không có traffic nhưng chưa được xác minh.
- Thời gian từ khi endpoint mới xuất hiện đến khi được ghi nhận.
- Tỷ lệ dịch vụ được owner rà soát đúng chu kỳ.
- Thời gian xử lý thay đổi ngoài quy trình hoặc phát hiện rủi ro cao.

Chỉ số cần có phạm vi đo và mẫu số rõ ràng. Ví dụ, tỷ lệ endpoint có owner chỉ đáng tin khi nguồn phát hiện endpoint đủ bao phủ các vùng mạng, tài khoản và gateway trong phạm vi tổ chức.

## 9. Checklist kiểm kê dịch vụ

- [ ] Dịch vụ hướng người dùng, API, backend, nền tảng dùng chung và dịch vụ bên thứ ba đã được nhận diện.
- [ ] Mỗi dịch vụ có Service ID ổn định, mô tả, environment và trạng thái vòng đời.
- [ ] Owner team, technical contact và đơn vị nghiệp vụ được ghi nhận.
- [ ] Các giao diện công khai, nội bộ, quản trị và đối tác được liệt kê riêng.
- [ ] Endpoint có giao thức, phạm vi tiếp cận, cơ chế xác thực và kiểm tra quyền.
- [ ] Dữ liệu xử lý, nguồn, đích và ranh giới tin cậy được mô tả.
- [ ] Quan hệ giữa dịch vụ và tài nguyên triển khai được liên kết.
- [ ] Dịch vụ phụ thuộc, tích hợp và danh tính workload được ghi nhận.
- [ ] Repository, pipeline, nguồn artifact và hệ thống giám sát có thể truy vết.
- [ ] Dữ liệu từ catalog được đối chiếu với runtime, DNS, API gateway và IAM.
- [ ] Dịch vụ hoặc endpoint mồ côi có owner xác minh và kế hoạch xử lý.
- [ ] Thay đổi endpoint, quyền, tích hợp và owner được cập nhật theo vòng đời.
- [ ] Dịch vụ quan trọng được rà soát định kỳ và có bằng chứng xác nhận.

## Kết luận

Service inventory mô tả các dịch vụ logic mà tổ chức cung cấp hoặc phụ thuộc, cùng giao diện, endpoint, danh tính, dữ liệu, owner và quan hệ giữa chúng. Kết hợp nguồn catalog, phát triển, triển khai, mạng, runtime và IAM giúp phát hiện cả dịch vụ đã biết lẫn điểm tương tác phát sinh ngoài dự kiến. Khi danh mục được xác minh và duy trì theo vòng đời, đội ngũ có thể nhìn thấy đường đi của dữ liệu và quyền, xác định dịch vụ cần ưu tiên gia cố, đồng thời giao việc xử lý thay đổi và phát hiện cho đúng chủ sở hữu.
