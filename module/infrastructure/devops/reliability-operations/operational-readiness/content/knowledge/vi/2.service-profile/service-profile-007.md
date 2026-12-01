# Kiểm kê phụ thuộc nội bộ, bên ngoài và tài nguyên dùng chung

Một dịch vụ hiếm khi hoạt động độc lập. Để xử lý một yêu cầu, dịch vụ có thể gọi API của nhóm khác, đọc dữ liệu từ database, gửi sự kiện qua message broker, lấy danh tính từ hệ thống xác thực hoặc sử dụng một nền tảng chạy chung. Khi một mắt xích chậm, hết quota hoặc ngừng hoạt động, ảnh hưởng có thể lan qua nhiều dịch vụ.

Vì vậy, hồ sơ dịch vụ cần có một bản kiểm kê phụ thuộc đủ rõ để trả lời: dịch vụ đang cần những thành phần nào, ai sở hữu chúng, chúng được dùng theo cách nào, điều gì xảy ra khi chúng gặp lỗi và nhóm sẽ phát hiện, giảm thiểu, phục hồi ra sao. Bản kiểm kê này là đầu vào quan trọng cho đánh giá sẵn sàng production và Operational Readiness Review (ORR).

## 1. Phụ thuộc là gì và vì sao phải kiểm kê?

**Phụ thuộc (dependency)** là một dịch vụ, hệ thống, thành phần kỹ thuật, dữ liệu, tài nguyên hoặc năng lực của một nhóm khác mà dịch vụ cần để xây dựng, triển khai, xử lý lưu lượng, bảo vệ hoặc vận hành.

Ví dụ, một API đặt hàng có thể phụ thuộc vào:

- Dịch vụ danh mục và tồn kho do các nhóm nội bộ cung cấp.
- Nhà cung cấp thanh toán hoặc dịch vụ xác minh danh tính bên ngoài.
- Database, message broker, cache và cụm Kubernetes được nhiều dịch vụ sử dụng chung.
- DNS, certificate, hệ thống quản lý secret, IAM, logging, metrics và tracing.
- Pipeline CI/CD, kho artifact và hệ thống quản lý cấu hình cần thiết để phát hành hoặc khôi phục.

Nếu hồ sơ chỉ liệt kê các API mà ứng dụng gọi trực tiếp, nhóm có thể bỏ sót các phụ thuộc gián tiếp như DNS, chứng thư, mạng, identity provider hoặc nền tảng lưu trữ. Một số phụ thuộc chỉ xuất hiện khi build, deploy, rotate secret, restore dữ liệu hoặc xử lý sự cố. Phạm vi kiểm kê vì thế cần bao gồm cả vòng đời phát triển và vận hành, với trọng tâm rõ ràng là các thành phần có thể ảnh hưởng đến dịch vụ production.

Kiểm kê giúp nhóm:

- Xác định đường đi của request và dữ liệu, bao gồm các mắt xích trực tiếp và gián tiếp.
- Tìm điểm lỗi đơn, phụ thuộc có mức độ quan trọng cao và vùng lỗi chung.
- Đánh giá độ trễ, tính sẵn sàng, năng lực, giới hạn và rủi ro bảo mật của chuỗi phụ thuộc.
- Xác định owner, kênh hỗ trợ, cơ chế escalation và thỏa thuận dịch vụ cần thiết.
- Chuẩn bị timeout, retry, fallback, cache, queue, circuit breaker và kế hoạch khôi phục phù hợp.
- Ước lượng ảnh hưởng khi một nhà cung cấp, cụm dùng chung hoặc nhóm nội bộ thay đổi.
- Cung cấp bằng chứng cho quyết định go-live và bàn giao vận hành.

## 2. Phân loại phụ thuộc theo nguồn cung cấp

### Phụ thuộc nội bộ

Phụ thuộc nội bộ do tổ chức hoặc các nhóm trong cùng tổ chức sở hữu và vận hành. Chúng có thể là một dịch vụ nghiệp vụ, nền tảng dữ liệu, thư viện dùng chung, hệ thống định danh, nền tảng triển khai hoặc một nhóm hỗ trợ.

Ví dụ:

- Dịch vụ hồ sơ khách hàng cung cấp thông tin người mua.
- Dịch vụ tồn kho xác nhận số lượng hàng có thể bán.
- Identity service cấp token hoặc xác thực service-to-service.
- Nhóm Platform cung cấp cluster, ingress, service mesh hoặc secret store.
- Nhóm Data vận hành kho dữ liệu, luồng sự kiện hoặc nền tảng phân tích.

Không nên mặc định phụ thuộc nội bộ luôn dễ phối hợp hoặc luôn sẵn sàng hơn phụ thuộc bên ngoài. Nhóm cung cấp có thể có lịch bảo trì riêng, giới hạn năng lực, SLO khác, quy trình thay đổi khác hoặc không có ca trực trùng với nhóm tiêu thụ. Hồ sơ cần ghi nhận thỏa thuận thực tế giữa hai bên.

### Phụ thuộc bên ngoài

Phụ thuộc bên ngoài do một nhà cung cấp hoặc tổ chức khác cung cấp. Thành phần này có thể là SaaS, API đối tác, cloud service, dịch vụ thanh toán, email, SMS, CDN, bản đồ, xác minh danh tính hoặc nguồn dữ liệu bên thứ ba.

Khi đánh giá, cần xem xét:

- Tên nhà cung cấp, dịch vụ, gói sử dụng, vùng triển khai và đầu mối hỗ trợ.
- API hoặc giao thức, phiên bản, phương thức xác thực, giới hạn request và quota.
- Cam kết SLA của hợp đồng, trạng thái dịch vụ, thông báo bảo trì và kênh báo sự cố.
- Thời gian thông báo khi thay đổi hoặc ngừng phiên bản API.
- Vị trí xử lý và lưu trữ dữ liệu, loại dữ liệu được chia sẻ, yêu cầu bảo mật và tuân thủ.
- Khả năng xuất dữ liệu, chuyển nhà cung cấp hoặc vận hành ở chế độ suy giảm khi dịch vụ không khả dụng.
- Rủi ro tập trung: nhiều chức năng quan trọng cùng phụ thuộc vào một nhà cung cấp, vùng cloud hoặc tuyến mạng.

SLA trong hợp đồng mô tả cam kết của nhà cung cấp theo định nghĩa và điều kiện hợp đồng. Nó không tự động chứng minh trải nghiệm đầu cuối của dịch vụ đạt SLO. Nhóm vẫn cần đo thời gian phản hồi, tỷ lệ lỗi và ảnh hưởng thực tế từ phía mình.

### Tài nguyên dùng chung

Tài nguyên dùng chung là hạ tầng hoặc năng lực được nhiều dịch vụ, nhóm hay tenant cùng sử dụng. Một tài nguyên có thể do tổ chức sở hữu hoặc do nhà cung cấp bên ngoài vận hành. Vì vậy, “dùng chung” mô tả cách tiêu thụ tài nguyên, còn “nội bộ/bên ngoài” mô tả nguồn sở hữu; hai cách phân loại này có thể giao nhau.

Các ví dụ phổ biến:

| Nhóm tài nguyên | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Compute và container | Kubernetes cluster, node pool, VM host, serverless quota | Thiếu CPU/RAM, quota, noisy neighbor, lỗi node hoặc lỗi control plane |
| Lưu trữ và dữ liệu | Database cluster, object storage, shared filesystem, backup platform | Cạn dung lượng, connection exhaustion, IOPS, khóa dữ liệu, ảnh hưởng chéo giữa tenant |
| Messaging và streaming | Kafka cluster, RabbitMQ, queue service, event bus | Partition mất cân bằng, backlog, quota, broker lỗi, consumer chậm |
| Network và phân giải tên | DNS, NAT gateway, load balancer, ingress, service mesh | Mất kết nối, cạn port, giới hạn băng thông, lỗi cấu hình hoặc chứng thư |
| Identity và bảo mật | IAM, identity provider, secret manager, KMS, certificate authority | Không xác thực được, không lấy được secret, hết hạn certificate, sai quyền |
| Quan sát và vận hành | Logging, metrics, tracing, alert manager, incident platform | Mất tín hiệu, trễ cảnh báo, hết quota ingest, không truy cập được công cụ vận hành |
| Phát hành và cấu hình | CI/CD runner, artifact registry, package repository, configuration service | Không build hoặc deploy được, artifact không truy xuất được, cấu hình sai |

Với tài nguyên dùng chung, nhóm cần biết ranh giới tenant, cách phân bổ năng lực, quota, giới hạn, chính sách ưu tiên và người chịu trách nhiệm. Một cluster khỏe ở mức tổng thể vẫn có thể làm một dịch vụ bị ảnh hưởng nếu namespace, pool kết nối, partition hoặc quota riêng của dịch vụ đã cạn.

## 3. Phân loại theo cách phụ thuộc được sử dụng

Phân loại theo nguồn sở hữu chưa đủ để hiểu hành vi khi lỗi. Mỗi phụ thuộc nên được mô tả thêm theo cách dịch vụ sử dụng nó.

### Phụ thuộc lúc chạy, build và vận hành

- **Runtime dependency:** cần thiết khi xử lý request hoặc tác vụ production, ví dụ database, API tồn kho, broker hoặc identity provider.
- **Build/deploy dependency:** cần thiết để tạo artifact, lấy package, triển khai hoặc cấu hình dịch vụ, ví dụ CI runner, artifact registry, package repository và hệ thống quản lý cấu hình.
- **Operational dependency:** cần thiết để quan sát, hỗ trợ, bảo vệ hoặc khôi phục, ví dụ logging, alerting, secret manager, backup platform, DNS quản trị và incident management.

Một thành phần có thể thuộc nhiều loại. Ví dụ, secret manager có thể được pipeline dùng khi deploy và ứng dụng dùng lúc khởi động hoặc xoay vòng thông tin xác thực. Hồ sơ nên ghi rõ từng luồng sử dụng vì tác động của lỗi phụ thuộc vào thời điểm và hành động đang diễn ra.

### Phụ thuộc đồng bộ và bất đồng bộ

Với phụ thuộc **đồng bộ**, request của dịch vụ chờ phản hồi từ thành phần khác. Độ trễ và lỗi của thành phần đó thường truyền trực tiếp về caller. Cần xem xét timeout đầu cuối, deadline, retry, giới hạn đồng thời, circuit breaker và hành vi khi không có phản hồi.

Với phụ thuộc **bất đồng bộ**, dịch vụ gửi message hoặc event và xử lý kết quả sau. Cần xem xét khả năng lưu message, thời gian lưu giữ, thứ tự, giao nhận lặp, idempotency, retry, dead-letter queue, backlog và thời gian xử lý hết hàng đợi. Việc producer gửi message thành công không đồng nghĩa consumer đã hoàn thành công việc.

### Phụ thuộc dữ liệu và điều khiển

- **Data dependency:** database, object storage, cache, data stream hoặc nguồn dữ liệu tham chiếu.
- **Control-plane dependency:** API quản lý cluster, orchestration, service discovery, policy, scheduler hoặc hệ thống cấu hình.
- **Security dependency:** IAM, token issuer, KMS, secret store, certificate và policy engine.
- **Network dependency:** DNS, routing, firewall, NAT, proxy, ingress và kết nối riêng.

Phân biệt data plane và control plane giúp đánh giá đúng tác động. Ví dụ, control plane của nền tảng container không khả dụng có thể ngăn tạo workload mới hoặc thay đổi cấu hình trong khi workload đang chạy vẫn tiếp tục phục vụ. Hành vi thực tế phụ thuộc vào nền tảng và cách triển khai, vì vậy cần kiểm chứng bằng tài liệu kỹ thuật và diễn tập phù hợp.

### Phụ thuộc bắt buộc và phụ thuộc có thể suy giảm

Với từng luồng nghiệp vụ, xác định phụ thuộc nào là bắt buộc để hoàn tất giao dịch và phụ thuộc nào có thể trì hoãn, dùng dữ liệu cache, bỏ qua hoặc cung cấp chức năng giới hạn.

Ví dụ, API đặt hàng có thể cần xác thực và ghi nhận đơn hàng để hoàn tất giao dịch, nhưng có thể tạm thời không hiển thị được gợi ý sản phẩm nếu dịch vụ gợi ý gặp lỗi. Cách phân loại này phải dựa trên yêu cầu nghiệp vụ và chính sách dữ liệu. Không được tự ý bỏ qua kiểm tra bảo mật hoặc tính toàn vẹn chỉ để giữ cho request trả về thành công.

## 4. Xây dựng sổ đăng ký phụ thuộc

Sổ đăng ký phụ thuộc (dependency register) là danh sách có cấu trúc, có owner và được cập nhật theo thay đổi. Mỗi dòng nên đại diện cho một thành phần hoặc một quan hệ sử dụng có ý nghĩa. Nếu cùng một hệ thống được dùng qua hai luồng với hành vi lỗi khác nhau, nên ghi thành hai quan hệ riêng hoặc mô tả rõ sự khác biệt.

### Trường thông tin tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Định danh và tên | ID ổn định, tên dịch vụ/tài nguyên, môi trường và vùng liên quan |
| Phân loại | Nội bộ, bên ngoài, dùng chung; runtime, build/deploy hoặc operational; đồng bộ/bất đồng bộ nếu phù hợp |
| Mục đích | Nghiệp vụ hoặc năng lực mà phụ thuộc cung cấp |
| Consumer và provider | Dịch vụ đang sử dụng và thành phần cung cấp; owner ở mỗi phía |
| Giao diện và phiên bản | API, topic, schema, protocol, driver, SDK hoặc loại kết nối |
| Luồng sử dụng | Request, event, dữ liệu, chiều giao tiếp, tần suất và thời điểm được gọi |
| Mức độ quan trọng | Mức ảnh hưởng nếu phụ thuộc chậm, lỗi hoặc không khả dụng; giao dịch/chức năng bị ảnh hưởng |
| Mục tiêu và giới hạn | SLO/SLA liên quan, timeout, quota, rate limit, concurrency, capacity và retention |
| Dữ liệu và bảo mật | Loại dữ liệu, phân loại nhạy cảm, vị trí xử lý, mã hóa, xác thực và quyền truy cập |
| Hành vi khi lỗi | Failure mode, timeout, retry, fallback, queue, cache, circuit breaker hoặc fail-safe behavior |
| Phát hiện và phục hồi | Dashboard, alert, log/trace, runbook, backup/restore, escalation và phương án khôi phục |
| Quản lý thay đổi | Phiên bản, lịch bảo trì, quy trình thông báo, tương thích và thời gian hỗ trợ |
| Bằng chứng và cập nhật | Link tài liệu/kiểm thử, ngày xác minh gần nhất, người xác minh và trạng thái còn hiệu lực |

Không phải trường nào cũng có ý nghĩa với mọi phụ thuộc. Ví dụ, retention có thể quan trọng với queue nhưng không áp dụng cho DNS; RTO/RPO có thể quan trọng với database nhưng không phải thuộc tính trực tiếp của một API xác thực. Ghi “không áp dụng” khi phù hợp và giải thích các giá trị quan trọng; tránh để trống khiến người review không biết thông tin chưa được tìm hiểu hay không liên quan.

### Ví dụ sổ đăng ký cho API đặt hàng

Bảng sau minh họa cách ghi nhận. Tên hệ thống và giá trị là giả định để giải thích phương pháp, không phải cấu hình hay cam kết của một tổ chức cụ thể.

| Phụ thuộc | Loại | Mục đích và luồng | Rủi ro chính | Bằng chứng cần có |
|---|---|---|---|---|
| Inventory Service | Nội bộ, runtime, đồng bộ | Kiểm tra và giữ tồn kho khi đặt hàng | Timeout hoặc lỗi có thể chặn giao dịch; giữ hàng không nhất quán | Owner hai nhóm, API contract, timeout, SLO, kiểm thử lỗi và runbook |
| Payment Provider | Bên ngoài, runtime, đồng bộ | Tạo yêu cầu thanh toán và nhận kết quả | Nhà cung cấp gián đoạn, rate limit, kết quả không rõ sau timeout | Hợp đồng, quota, idempotency key, đối soát, webhook và escalation |
| Orders Database | Dùng chung, runtime, dữ liệu | Ghi đơn hàng và trạng thái giao dịch | Cạn connection, storage hoặc ảnh hưởng từ workload khác | Owner nền tảng, quota, capacity, backup/restore, quyền và dashboard |
| Event Broker | Dùng chung, runtime, bất đồng bộ | Phát sự kiện đơn hàng cho downstream | Backlog, consumer chậm, message trùng hoặc hết retention | Topic owner, schema, retention, lag alert, DLQ và diễn tập replay |
| Identity Provider | Nội bộ hoặc bên ngoài tùy tổ chức, runtime và security | Xác thực người dùng hoặc service | Token không cấp được, key/certificate hết hạn | Owner, issuer/keys, cache policy, expiry alert và quy trình rotate |
| DNS và Secret Manager | Dùng chung, runtime/operational | Phân giải endpoint và cấp secret | DNS lỗi hoặc không lấy được secret khi khởi động/rotate | Owner, TTL, quyền, cache behavior, audit, alert và runbook |

## 5. Lập bản đồ quan hệ và đường đi của yêu cầu

Sổ đăng ký cho biết có những phụ thuộc nào; dependency map cho biết chúng liên hệ với nhau ra sao. Nên thể hiện:

- Các thành phần và ranh giới sở hữu.
- Quan hệ consumer/provider và hướng dữ liệu hoặc request.
- Phụ thuộc trực tiếp và phụ thuộc gián tiếp.
- Luồng đồng bộ, bất đồng bộ và các kênh quản trị.
- Môi trường, vùng, cluster hoặc failure domain liên quan.
- Thành phần dùng chung và các dịch vụ khác có thể cùng chịu ảnh hưởng.

Một sơ đồ tổng quan có thể bắt đầu từ luồng chính, sau đó mở rộng các phụ thuộc nền tảng và vận hành. Không nên đưa mọi tài nguyên nhỏ vào một sơ đồ duy nhất khiến nó không thể đọc được. Có thể tách sơ đồ theo luồng nghiệp vụ, hạ tầng, bảo mật và vận hành, rồi liên kết bằng ID nhất quán trong sổ đăng ký.

```mermaid
flowchart LR
    U[Người dùng] --> API[Order API]
    API --> INV[Inventory Service\nNội bộ]
    API --> PAY[Payment Provider\nBên ngoài]
    API --> DB[(Orders Database\nDùng chung)]
    API --> BUS[Event Broker\nDùng chung]
    BUS --> SHIP[Shipping Service\nNội bộ]
    API -. xác thực .-> IDP[Identity Provider]
    API -. phân giải tên .-> DNS[DNS]
    API -. lấy secret .-> SEC[Secret Manager]
    API -. telemetry .-> OBS[Logging / Metrics / Tracing]
```

Sơ đồ này chỉ là ví dụ logic. Trong hệ thống thực tế, nhóm cần xác minh đường đi từ cấu hình, telemetry, tài liệu và người sở hữu. Một kết nối xuất hiện trong code không nhất thiết được sử dụng ở mọi request; một phụ thuộc nền tảng có thể không xuất hiện như một lời gọi API trong code ứng dụng.

### Phụ thuộc trực tiếp và gián tiếp

Nếu Order API gọi Inventory Service, còn Inventory Service gọi Product Database, Product Database là phụ thuộc gián tiếp của luồng đặt hàng. Khi điều tra sự cố, nhóm cần biết chuỗi này để hiểu vì sao API đầu vào bị chậm dù chính Order API không có lỗi nội bộ.

Nên ghi rõ mức độ sâu và đường đi quan trọng. Không nhất thiết phải mở rộng mọi nhánh vô hạn: ưu tiên các nhánh ảnh hưởng đến giao dịch quan trọng, dữ liệu nhạy cảm, tính sẵn sàng, năng lực hoặc khả năng phục hồi. Với phụ thuộc nhiều tầng, yêu cầu nhóm cung cấp công bố các phụ thuộc quan trọng và thay đổi có ảnh hưởng.

### Xác định điểm lỗi chung và blast radius

Một phụ thuộc dùng chung có thể tạo ra **blast radius** lớn: một sự cố tại đó ảnh hưởng nhiều dịch vụ cùng lúc. Ví dụ, nhiều API độc lập có thể cùng phụ thuộc vào một DNS resolver, identity provider, NAT gateway, cluster database hoặc nền tảng logging.

Khi review dependency map, hãy hỏi:

- Có thành phần nào là điểm lỗi đơn (single point of failure) cho luồng quan trọng không?
- Nhiều dịch vụ có cùng phụ thuộc vào một cluster, vùng, tài khoản cloud, tuyến mạng hoặc nhà cung cấp không?
- Quota, pool kết nối, worker, partition hoặc dung lượng có được chia sẻ giữa các tenant không?
- Một workload tăng đột biến có thể làm cạn tài nguyên của dịch vụ khác không?
- Có cơ chế cô lập lỗi và giới hạn ảnh hưởng theo tenant, namespace, pool hoặc failure domain không?
- Khi phụ thuộc chính mất khả năng phục vụ, nhóm có phương án duy trì chức năng tối thiểu hoặc chuyển hướng không?

Hai instance không đồng nghĩa với hai failure domain độc lập. Nếu cùng chạy trên một node, một vùng, một control plane hoặc cùng tuyến mạng, chúng vẫn có thể cùng lỗi. Nhóm cần xác minh kiến trúc dự phòng và diễn tập failover thay vì suy ra tính độc lập từ số lượng replica.

## 6. Đánh giá rủi ro và hành vi khi phụ thuộc gặp lỗi

Với mỗi phụ thuộc quan trọng, mô tả ít nhất các trạng thái: hoạt động bình thường, chậm, trả lỗi, không thể kết nối, quá tải, dữ liệu không hợp lệ và khôi phục sau sự cố. Một dependency map chỉ thể hiện kết nối mà không thể hiện hành vi lỗi chưa đủ cho ORR.

### Độ trễ, timeout và retry

Timeout cần được đặt theo deadline của luồng nghiệp vụ và ngân sách độ trễ đầu cuối. Nếu mỗi tầng chờ quá lâu hoặc retry nhiều lần, một request có thể vượt thời gian người dùng chấp nhận và làm tăng tải lên phụ thuộc đang gặp vấn đề.

Retry chỉ phù hợp với lỗi tạm thời và thao tác có ngữ nghĩa an toàn khi thực hiện lại. Với thao tác tạo giao dịch, thanh toán hoặc ghi dữ liệu, cần idempotency key, kiểm tra trạng thái hoặc cơ chế đối soát để tránh thực hiện trùng. Retry nên có giới hạn, backoff và jitter; tránh retry đồng loạt khiến sự cố lan rộng.

### Circuit breaker, bulkhead và giới hạn tải

- **Circuit breaker** tạm ngừng gọi phụ thuộc khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, sau đó thử lại có kiểm soát.
- **Bulkhead** cô lập pool kết nối, thread, worker hoặc quota để một phụ thuộc lỗi không chiếm hết tài nguyên của các luồng khác.
- **Rate limit và concurrency limit** kiểm soát tốc độ và số thao tác đồng thời gửi đến phụ thuộc.
- **Backpressure** làm chậm hoặc từ chối nhận thêm công việc khi downstream không xử lý kịp.

Các cơ chế này cần có ngưỡng, hành vi và tín hiệu quan sát rõ ràng. Circuit breaker mở có thể bảo vệ hệ thống nhưng cũng làm chức năng phụ thuộc tạm thời không khả dụng; nhóm cần biết ai được cảnh báo và điều kiện phục hồi.

### Fallback và chế độ suy giảm

Fallback có thể là dùng cache, xếp hàng chờ, cung cấp chức năng giới hạn hoặc trả thông báo có thể hành động. Cần xác định:

- Dữ liệu fallback cũ tối đa bao lâu và có phù hợp với nghiệp vụ không?
- Công việc được xếp hàng sẽ lưu ở đâu, giữ bao lâu và xử lý lại thế nào?
- Người dùng hoặc hệ thống downstream có nhận biết trạng thái chờ hay kết quả chưa xác nhận không?
- Khi phụ thuộc hồi phục, làm sao tránh phát lại giao dịch trùng hoặc tạo tải đột biến?
- Có trường hợp nào phải fail closed để bảo vệ bảo mật, quyền truy cập hoặc tính toàn vẹn dữ liệu không?

Không phải phụ thuộc nào cũng có fallback an toàn. Ví dụ, nếu không thể xác minh quyền, dịch vụ không nên tự động cho phép truy cập. Nếu kết quả thanh toán không rõ do timeout, cần đối soát hoặc truy vấn trạng thái trước khi gửi lại thao tác có thể tạo giao dịch mới.

### Độ bền dữ liệu và khôi phục

Với database, object storage, queue và event stream, cần kiểm tra backup, retention, replication, consistency, restore và khả năng replay. Ghi nhận RTO/RPO phù hợp với yêu cầu nghiệp vụ và bằng chứng diễn tập. Với event-driven system, xác định cách xử lý message lỗi, message trùng, thứ tự sự kiện và dead-letter queue.

### Đánh giá mức độ quan trọng

Có thể phân loại phụ thuộc theo tác động của việc mất dịch vụ:

- **Critical:** mất phụ thuộc làm dừng giao dịch cốt lõi, gây mất dữ liệu hoặc tạo rủi ro bảo mật nghiêm trọng.
- **High:** làm suy giảm đáng kể chức năng hoặc SLO, nhưng có thể duy trì một phần hoạt động trong thời gian giới hạn.
- **Medium:** ảnh hưởng một số chức năng phụ trợ hoặc làm giảm chất lượng nhưng có phương án xử lý tạm thời.
- **Low:** ít ảnh hưởng đến luồng production quan trọng hoặc chỉ tác động đến tác vụ không khẩn cấp.

Đây là cách phân nhóm tham khảo. Tổ chức cần dùng hệ thống phân loại rủi ro riêng nếu đã có. Mức độ quan trọng nên xét cả khả năng xảy ra, tác động người dùng, thời gian chịu gián đoạn, dữ liệu, bảo mật, tuân thủ và khả năng thay thế. Không nên chỉ dựa vào tên hệ thống hoặc việc nó do nhóm nội bộ sở hữu.

## 7. Kiểm kê năng lực và giới hạn của tài nguyên dùng chung

Với từng tài nguyên dùng chung có ảnh hưởng đáng kể, ghi nhận:

- Owner nền tảng, owner tenant và kênh yêu cầu hỗ trợ.
- Vùng, cluster, namespace, database, topic, bucket hoặc pool mà dịch vụ sử dụng.
- Quota được cấp, mức dùng hiện tại, ngưỡng cảnh báo và quy trình xin tăng quota.
- Giới hạn kết nối, request/second, concurrent job, partition, IOPS, storage, bandwidth hoặc retention.
- Cơ chế phân bổ và cô lập: quota, priority, resource request/limit, pool riêng, tenant isolation hoặc admission control.
- Lịch bảo trì, nâng cấp, thay đổi cấu hình và cách thông báo cho consumer.
- Hành vi khi cạn tài nguyên, cách mở rộng và thời gian cần để tăng năng lực.

Đánh giá capacity cần dựa trên tải dự kiến, đỉnh tải, tăng trưởng và tải khi một vùng hoặc instance bị mất. Không chỉ xem mức dùng trung bình: spike ngắn, burst, queue backlog hoặc kết nối đồng thời có thể gây lỗi dù CPU trung bình thấp.

Với tài nguyên chia sẻ, cần đánh giá cả tác động ngược. Dịch vụ của mình có thể là consumer bị ảnh hưởng bởi noisy neighbor, nhưng cũng có thể chính nó tạo ra tải làm ảnh hưởng các consumer khác. Rate limit, quota, autoscaling, connection pool và backpressure phải được thiết kế để kiểm soát cả hai phía.

## 8. Cách thu thập và xác minh thông tin phụ thuộc

Không nên dựa vào trí nhớ của một kỹ sư hoặc một sơ đồ kiến trúc cũ. Kết hợp nhiều nguồn để phát hiện các phụ thuộc khác nhau:

1. **Trao đổi với owner và nhóm vận hành:** xác nhận mục đích, ranh giới trách nhiệm, lịch hỗ trợ, giới hạn và quy trình thay đổi.
2. **Đọc tài liệu kiến trúc và API contract:** tìm service call, event, schema, data store và luồng tích hợp.
3. **Kiểm tra cấu hình triển khai và Infrastructure as Code:** xem endpoint, namespace, secret reference, service account, resource quota, network policy và tài nguyên được khai báo.
4. **Kiểm tra mã nguồn và pipeline:** tìm thư viện, SDK, package repository, build artifact, job, migration và bước deploy.
5. **Quan sát runtime:** dùng distributed trace, access log, DNS query, network flow, metrics và service map để phát hiện kết nối thực tế.
6. **Kiểm tra nền tảng và tài khoản:** đối chiếu resource tag, cloud inventory, cluster, database, broker, bucket, certificate và quota.
7. **Diễn tập có kiểm soát:** thử timeout, mất kết nối, cạn quota, consumer chậm, failover hoặc khôi phục trong môi trường phù hợp để xác minh giả định.

Mỗi nguồn có giới hạn. Code có thể chứa đường gọi không còn hoạt động; telemetry có thể không bắt được luồng ít xảy ra; IaC có thể không bao phủ tài nguyên tạo thủ công; tài liệu có thể lỗi thời. Khi các nguồn mâu thuẫn, ghi nhận sai khác và nhờ owner xác minh. Không tự kết luận một phụ thuộc đã bị loại bỏ chỉ vì không thấy nó trong một lần trace.

## 9. Duy trì sổ đăng ký và quản lý thay đổi

Sổ đăng ký phụ thuộc là tài liệu sống. Cần cập nhật khi:

- Thêm, xóa hoặc thay thế API, database, queue, nhà cung cấp hoặc tài nguyên dùng chung.
- Thay đổi endpoint, vùng, network route, schema, protocol, phiên bản SDK hoặc cơ chế xác thực.
- Thay đổi quota, SLO, timeout, retry, retention, backup hoặc chính sách dữ liệu.
- Tách hoặc hợp nhất dịch vụ, chuyển nhóm sở hữu hoặc thay đổi lịch hỗ trợ.
- Có sự cố cho thấy bản đồ phụ thuộc hoặc giả định về hành vi lỗi chưa chính xác.

Nên gắn cập nhật dependency vào quy trình thiết kế, pull request, thay đổi hạ tầng và release. Mỗi mục quan trọng có owner và ngày xác minh. Đặt chu kỳ review theo mức độ rủi ro; phụ thuộc critical hoặc bên ngoài có thể cần xác nhận thường xuyên hơn các thư viện ít ảnh hưởng.

Khi nhà cung cấp thông báo ngừng phiên bản hoặc thay đổi điều khoản, đánh giá thời hạn hỗ trợ, khả năng tương thích, chi phí chuyển đổi và phương án exit. Khi một nhóm nội bộ thay đổi SLO hoặc lịch bảo trì, cập nhật lại tác động đến dịch vụ tiêu thụ và thông tin escalation.

## 10. Dùng dependency inventory trong Operational Readiness Review

Trong ORR, dependency inventory cần trả lời được các câu hỏi có thể kiểm chứng:

- Những phụ thuộc nào nằm trên đường đi của giao dịch hoặc tác vụ quan trọng?
- Có phụ thuộc gián tiếp hoặc tài nguyên dùng chung nào chưa được ghi nhận không?
- Mỗi phụ thuộc quan trọng có owner, giao diện, phiên bản, SLO/giới hạn và kênh hỗ trợ rõ ràng không?
- Khi phụ thuộc chậm, lỗi hoặc mất kết nối, dịch vụ biểu hiện thế nào và ai nhận cảnh báo?
- Timeout, retry, idempotency, circuit breaker, queue, fallback và rate limit đã được kiểm chứng chưa?
- Có quota và capacity đủ cho tải dự kiến, tăng trưởng và tình huống suy giảm không?
- Dữ liệu gửi ra ngoài có đúng mục đích, phân loại, vị trí xử lý và quyền truy cập được phê duyệt không?
- Có điểm lỗi chung hoặc blast radius lớn nào cần cô lập, dự phòng hoặc chấp nhận rủi ro không?
- Nhóm đã diễn tập khôi phục, failover, replay hoặc quy trình liên hệ nhà cung cấp chưa?

Bằng chứng có thể gồm dependency register, sơ đồ kiến trúc có ngày cập nhật, API/event contract, danh sách owner, hợp đồng hoặc SLA liên quan, dashboard, trace mẫu, quota report, kết quả kiểm thử lỗi, biên bản diễn tập và runbook. Mỗi bằng chứng cần chỉ rõ môi trường, thời điểm và phạm vi được kiểm tra.

Một mục phụ thuộc chưa có owner, không rõ dữ liệu được gửi đi đâu, không có cách phát hiện khi lỗi hoặc có quota thấp hơn tải dự kiến có thể là blocker. Mức độ blocker cần dựa trên tác động và khẩu vị rủi ro của tổ chức; mọi ngoại lệ phải có người có thẩm quyền chấp nhận, biện pháp giảm thiểu, hạn xử lý và điều kiện review lại.

## 11. Ví dụ phân tích sự cố lan truyền

Giả sử Order API gọi Inventory Service đồng bộ, ghi đơn vào Orders Database và phát event sang Event Broker. Ba thành phần này cùng chạy trên nền tảng có một số tài nguyên dùng chung.

Khi một consumer khác tăng tải, broker dùng chung bị backlog. Event của đơn hàng được nhận nhưng xử lý downstream chậm. Nếu Order API coi việc publish thành công là hoàn tất toàn bộ quy trình, giao diện có thể hiển thị trạng thái chưa phản ánh việc giao hàng đã được tạo. Nhóm cần phân biệt trạng thái “đã ghi nhận đơn”, “đã phát event” và “downstream đã xử lý”, đồng thời giám sát consumer lag và có cách xử lý backlog.

Trong một tình huống khác, database dùng chung cạn connection do một workload khác. Order API có thể tăng timeout; retry không giới hạn sẽ làm số kết nối và request chờ tăng thêm. Nếu không có pool giới hạn, timeout và bulkhead, sự cố có thể lan đến thread pool và ảnh hưởng cả endpoint không dùng database đó.

Dependency inventory giúp nhóm nhận ra broker và database là tài nguyên dùng chung, tìm đúng owner, kiểm tra quota và failure domain, rồi xây dựng alert và runbook tương ứng. Diễn tập consumer chậm hoặc database connection exhaustion trong môi trường kiểm thử giúp xác minh hành vi trước khi đưa thay đổi quan trọng vào production.

## 12. Checklist hoàn thiện hồ sơ phụ thuộc

Trước khi kết luận hồ sơ dịch vụ đủ dùng cho readiness review, hãy kiểm tra:

1. Đã liệt kê phụ thuộc nội bộ, bên ngoài, dùng chung và phụ thuộc build/deploy/vận hành có ảnh hưởng chưa?
2. Đã xác định phụ thuộc trực tiếp, gián tiếp và đường đi của các giao dịch quan trọng chưa?
3. Mỗi phụ thuộc quan trọng có consumer, provider, owner, giao diện, phiên bản và mục đích rõ ràng chưa?
4. Đã ghi luồng dữ liệu, phân loại dữ liệu, xác thực, vị trí xử lý và quyền truy cập chưa?
5. Đã xác minh SLO/SLA, timeout, quota, capacity, retention và lịch thay đổi chưa?
6. Đã đánh giá failure mode, điểm lỗi đơn, vùng lỗi chung, blast radius và noisy neighbor chưa?
7. Đã xác định hành vi khi lỗi, retry an toàn, idempotency, fallback, backpressure và điều kiện fail closed chưa?
8. Có dashboard, alert, runbook, owner hỗ trợ và escalation cho các phụ thuộc critical chưa?
9. Có bằng chứng kiểm thử tải, kiểm thử lỗi, failover, restore hoặc replay phù hợp chưa?
10. Sổ đăng ký có ngày xác minh, nguồn bằng chứng và người chịu trách nhiệm cập nhật chưa?

Nếu một thông tin chưa xác minh được, hãy ghi rõ khoảng trống, người phụ trách và thời hạn. Một dependency inventory đáng tin cậy không cần giả vờ rằng mọi rủi ro đã được loại bỏ; nó cần làm cho các quan hệ, giới hạn và rủi ro còn lại đủ rõ để nhóm đưa ra quyết định vận hành có trách nhiệm.
