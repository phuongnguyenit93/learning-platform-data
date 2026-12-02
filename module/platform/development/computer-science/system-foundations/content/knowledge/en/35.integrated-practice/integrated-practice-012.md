# Thiết kế sơ đồ toàn hệ thống kèm giả định, ranh giới tin cậy và phương án phục hồi

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối biểu diễn dữ liệu, CPU, bộ nhớ, hệ điều hành, lưu trữ, mạng, bảo mật, ảo hóa, container và hệ phân tán để giải thích hiệu năng, đồng bộ và độ tin cậy. Bài thực hành này tổng hợp các lớp đó trong một thiết kế hệ thống hoàn chỉnh. Nhiệm vụ là vẽ sơ đồ kiến trúc, ghi rõ giả định, xác định ranh giới tin cậy, lần theo luồng dữ liệu và mô tả cách hệ thống phục hồi khi một thành phần gặp sự cố.

Mục tiêu không phải tạo ra sơ đồ có thật nhiều hộp. Một sơ đồ tốt giúp người đọc trả lời được: ai gửi dữ liệu cho ai, dữ liệu đi qua mạng nào, thành phần nào có quyền truy cập dữ liệu nhạy cảm, nơi nào là điểm lỗi, hệ thống phát hiện lỗi bằng cách nào và dịch vụ được khôi phục ra sao.

## 1. Bối cảnh bài toán

Hãy thiết kế nền tảng bán hàng trực tuyến cho một cửa hàng có website và ứng dụng di động. Người dùng có thể xem sản phẩm, đăng nhập, tạo đơn hàng, thanh toán qua nhà cung cấp bên ngoài và theo dõi trạng thái giao hàng. Nhân viên cửa hàng quản lý danh mục, tồn kho và đơn hàng qua giao diện quản trị.

Hệ thống cần hỗ trợ các luồng chính:

1. Khách hàng mở website hoặc ứng dụng và tải danh mục sản phẩm.
2. Khách hàng đăng nhập, xem thông tin tài khoản và tạo đơn hàng.
3. Hệ thống kiểm tra tồn kho, giữ hàng cho đơn và ghi nhận đơn hàng.
4. Dịch vụ thanh toán bên ngoài xử lý thanh toán và gửi kết quả về hệ thống.
5. Worker nền xử lý tác vụ sau khi đặt hàng, ví dụ gửi thông báo và yêu cầu chuẩn bị giao hàng.
6. Nhân viên quản trị cập nhật sản phẩm, giá và trạng thái đơn.

Đây là bài thiết kế tham khảo cho một hệ thống quy mô vừa. Khi làm bài, có thể thay đổi giả định nếu ghi rõ lý do và cập nhật các luồng, ranh giới tin cậy cùng phương án phục hồi tương ứng.

## 2. Ghi giả định trước khi vẽ

Sơ đồ chỉ có ý nghĩa khi người thiết kế nói rõ điều gì được giả định. Nếu không, người đọc có thể hiểu nhầm rằng một thành phần đã được triển khai hoặc một mục tiêu đã được bảo đảm.

| Nhóm | Giả định minh họa | Ảnh hưởng tới thiết kế |
|---|---|---|
| Phạm vi triển khai | Một khu vực địa lý, triển khai qua hai vùng sẵn sàng (availability zones) | Có dự phòng khi một vùng sẵn sàng gặp sự cố; chưa giải quyết thảm họa toàn khu vực |
| Tải | Khoảng 100 request/giây ở giờ cao điểm, có đợt tăng tải ngắn khi khuyến mãi | API cần scale ngang; phải giới hạn hàng đợi và kết nối DB |
| Dữ liệu | Danh mục đọc nhiều; đơn hàng và tồn kho cần cập nhật nhất quán | Có thể cache danh mục; ghi đơn hàng qua DB chính và transaction |
| Độ trễ | p95 của API đọc mục tiêu dưới 300 ms trong điều kiện tải đã thống nhất | Cần đo theo endpoint và tách thời gian chờ DB, mạng, ứng dụng |
| Sẵn sàng | Mục tiêu dịch vụ 99,9% theo tháng; RTO cơ sở dữ liệu không quá 60 phút | Cần giám sát, backup, standby và diễn tập phục hồi |
| Mất dữ liệu | RPO mục tiêu không quá 5 phút cho dữ liệu đơn hàng đã commit | Cần xác định chế độ replication và lưu trữ WAL/log đáp ứng mục tiêu |
| Thanh toán | Nhà cung cấp thanh toán là hệ thống bên ngoài; không lưu số thẻ đầy đủ | Chỉ lưu mã tham chiếu/token và trạng thái giao dịch cần thiết |
| Xác thực | Dùng nhà cung cấp danh tính hỗ trợ OIDC; API tự kiểm tra token | Có ranh giới tin cậy riêng với identity provider và quản lý khóa |
| Khôi phục | Có backup mã hóa, lưu tách quyền truy cập và kiểm thử restore định kỳ | Backup phải tồn tại ngoài miền lỗi của DB chính |
| Vận hành | Có đội ngũ trực, theo dõi metric/log/trace và quản lý cấu hình tập trung | Cần phân quyền vận hành và quy trình xử lý sự cố |

Các con số trên chỉ là giả định cho bài tập, không phải cam kết hiệu năng hay cấu hình mặc định. Ví dụ, RPO 5 phút chỉ đạt được nếu cơ chế sao chép hoặc lưu log thực tế bảo vệ dữ liệu trong giới hạn đó; một bản backup mỗi ngày không đáp ứng RPO này. Nếu tổ chức không cần RPO thấp như vậy, có thể chọn thiết kế đơn giản hơn và chấp nhận mất nhiều dữ liệu hơn khi khôi phục.

### Phân biệt các mục tiêu phục hồi

- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** khoảng dữ liệu tối đa có thể mất, tính lùi từ thời điểm sự cố.
- **SLO (Service Level Objective):** mục tiêu đo lường mức dịch vụ, chẳng hạn tỷ lệ request thành công hoặc độ trễ p95.

RTO và RPO phải được xác định theo từng loại dữ liệu hoặc dịch vụ. Website danh mục có thể chấp nhận phục hồi chậm hơn vài phút so với luồng ghi nhận đơn hàng. Không nên gán một con số chung cho mọi thành phần mà không xem tác động nghiệp vụ.

## 3. Yêu cầu chức năng và phi chức năng

Trước khi chọn công nghệ, hãy chuyển yêu cầu nghiệp vụ thành các điều kiện có thể kiểm tra.

### Yêu cầu chức năng

- Người dùng xem danh mục, tìm kiếm sản phẩm và xem chi tiết.
- Người dùng xác thực và chỉ xem dữ liệu tài khoản của mình.
- Một đơn hàng phải giữ được giá, số lượng và trạng thái tại thời điểm đặt.
- Không được bán vượt tồn kho theo chính sách của cửa hàng.
- Mỗi yêu cầu thanh toán phải có mã định danh để tránh thu tiền lặp khi retry.
- Kết quả thanh toán và trạng thái giao hàng được cập nhật theo luồng có thể truy vết.
- Nhân viên chỉ thực hiện thao tác quản trị phù hợp với vai trò.

### Yêu cầu phi chức năng

- **Hiệu năng:** đo p50/p95/p99, thông lượng và thời gian chờ theo từng endpoint.
- **Khả năng mở rộng:** API và worker có thể tăng số instance độc lập; DB được bảo vệ bằng giới hạn kết nối.
- **Tính nhất quán:** ghi đơn hàng và giữ tồn kho trong một transaction; trạng thái thanh toán được cập nhật qua sự kiện có kiểm soát.
- **Bảo mật:** mã hóa dữ liệu trên đường truyền và khi lưu; phân quyền tối thiểu; bí mật không nằm trong mã nguồn hoặc image container.
- **Độ tin cậy:** có timeout, retry có giới hạn, idempotency, backup và quy trình phục hồi.
- **Khả năng quan sát:** request có correlation ID; metric, log và trace giúp lần theo sự cố qua nhiều thành phần.
- **Khả năng vận hành:** có health check, triển khai có kiểm soát, rollback và tài liệu xử lý sự cố.

## 4. Sơ đồ kiến trúc tổng thể

Sơ đồ dưới đây minh họa một triển khai trong hai vùng sẵn sàng. Các đường biên nét đứt biểu thị những vùng tin cậy khác nhau. Đây là sơ đồ logic: khi triển khai thực tế, một số hộp có thể là dịch vụ quản lý của nhà cung cấp cloud hoặc sản phẩm nội bộ.

```mermaid
flowchart TB
    subgraph B0[TB-0: Thiết bị và mạng công cộng - không tin cậy]
        U[Trình duyệt / ứng dụng di động]
        A[Nhân viên quản trị]
    end

    subgraph B1[TB-1: Biên công khai]
        DNS[DNS công khai]
        WAF[CDN / WAF / bộ cân bằng tải]
    end

    subgraph B2[TB-2: Mạng ứng dụng riêng]
        GW[Ingress / API gateway]
        subgraph AZ1[Vùng sẵn sàng A]
            API1[API container A]
            WK1[Worker container A]
        end
        subgraph AZ2[Vùng sẵn sàng B]
            API2[API container B]
            WK2[Worker container B]
        end
        Q[Message broker / queue]
        R[Outbox relay]
        CACHE[Cache danh mục]
    end

    subgraph B3[TB-3: Mạng dữ liệu riêng]
        DBP[(DB primary)]
        DBS[(DB standby / replica)]
        OBJ[(Object storage)]
        BK[(Backup mã hóa / PITR logs)]
    end

    subgraph B4[TB-4: Hệ thống đối tác bên ngoài]
        IDP[Identity provider / OIDC]
        PAY[Payment provider]
        SHIP[Đối tác giao hàng]
    end

    subgraph B5[TB-5: Mặt phẳng vận hành hạn chế quyền]
        OBS[Metrics / logs / traces / alerting]
        SEC[Secrets / KMS / cấu hình]
        OPS[Admin bastion / CI-CD]
    end

    U -->|DNS query| DNS
    DNS -->|A/AAAA/HTTPS answer| U
    A -->|DNS query| DNS
    DNS -->|A/AAAA answer| A
    U -->|HTTPS| WAF
    A -->|VPN + MFA| OPS
    WAF --> GW
    GW --> API1
    GW --> API2
    API1 -->|TLS nội bộ| DBP
    API2 -->|TLS nội bộ| DBP
    API1 --> CACHE
    API2 --> CACHE
    DBP -->|Outbox records| R
    R -->|Publish events| Q
    Q --> WK1
    Q --> WK2
    WK1 -->|TLS nội bộ| DBP
    WK2 -->|TLS nội bộ| DBP
    DBP -->|Replication| DBS
    DBP -->|Backup / WAL archive| BK
    API1 --> OBJ
    API2 --> OBJ
    U <-->|OIDC redirect / callback| IDP
    API1 -->|JWKS / metadata| IDP
    API2 -->|JWKS / metadata| IDP
    WK1 --> PAY
    WK2 --> PAY
    PAY -->|Webhook HTTPS| WAF
    WK1 --> SHIP
    WK2 --> SHIP
    API1 -.-> OBS
    API2 -.-> OBS
    WK1 -.-> OBS
    WK2 -.-> OBS
    DBP -.-> OBS
    Q -.-> OBS
    SEC -.-> API1
    SEC -.-> API2
    SEC -.-> WK1
    SEC -.-> WK2
    OPS --> GW
    OPS -.-> SEC
```

### Cách đọc sơ đồ

- Người dùng tra cứu DNS công khai để nhận địa chỉ của lớp biên, sau đó gửi HTTPS tới WAF/CDN. WAF/CDN có thể lọc request, chống một số kiểu tấn công web và cache nội dung công khai.
- Ingress/API gateway định tuyến request vào các instance API trong mạng riêng. API được triển khai ở ít nhất hai vùng sẵn sàng để một vùng có thể tiếp tục phục vụ khi vùng kia lỗi.
- API xử lý nghiệp vụ đồng bộ và ghi dữ liệu có thẩm quyền vào DB primary. Cache chỉ giữ dữ liệu có thể tái tạo hoặc có chính sách hết hạn rõ ràng.
- API ghi sự kiện outbox cùng transaction nghiệp vụ trong DB; outbox relay publish event sang message broker để worker xử lý tác vụ nền. Worker có thể gọi đối tác thanh toán hoặc giao hàng mà không giữ request HTTP của người dùng mở trong suốt quá trình.
- DB standby nhận replication từ primary. Backup và log phục hồi được lưu ở kho riêng với quyền truy cập tách biệt.
- Identity provider và payment provider là hệ thống bên ngoài; chúng nằm ngoài ranh giới tin cậy của ứng dụng.
- Hệ thống quan sát, quản lý bí mật và CI/CD thuộc mặt phẳng vận hành. Quyền truy cập vào chúng phải được giới hạn và ghi nhật ký.

Sơ đồ cần được cập nhật nếu thiết kế thực tế dùng một DB duy nhất không có standby, không có broker, hoặc không có nhiều vùng sẵn sàng. Không nên vẽ thành phần như thể đã có nếu chưa nằm trong phạm vi triển khai.

## 5. Ranh giới tin cậy và kiểm soát truy cập

**Ranh giới tin cậy (trust boundary)** là điểm mà dữ liệu hoặc lệnh đi từ một vùng có mức tin cậy, quyền kiểm soát hoặc chủ thể khác sang vùng khác. Mỗi lần vượt ranh giới cần xác thực, kiểm tra đầu vào, giới hạn quyền và ghi nhận hoạt động phù hợp.

| Ranh giới | Luồng đi qua | Rủi ro chính | Kiểm soát cần có |
|---|---|---|---|
| TB-0 → TB-1: Internet tới biên | HTTPS request từ khách hàng và quản trị viên | Bot, DDoS, request độc hại, dò mật khẩu, lạm dụng API | TLS, WAF/rate limit, bảo vệ DDoS, kiểm tra kích thước request, xác thực quản trị mạnh |
| TB-1 → TB-2: Biên tới ứng dụng | Request đã qua lớp biên | Giả mạo header, truy cập trực tiếp backend, lạm dụng endpoint nội bộ | Chỉ cho phép ingress gọi API; kiểm tra header tin cậy; xác thực service-to-service |
| TB-2 → TB-3: Ứng dụng tới dữ liệu | SQL, cache, message, object storage | Lộ dữ liệu, SQL injection, truy cập quá quyền, xóa hoặc sửa nhầm | Private network, TLS, parameterized query, IAM/DB role tối thiểu, audit log, mã hóa lưu trữ |
| TB-2 → TB-4: Ứng dụng tới đối tác | OIDC, payment API, shipping API, webhook | Token bị lộ, endpoint giả, webhook giả, đối tác gián đoạn | TLS, xác minh issuer/audience, quản lý secrets, chữ ký webhook, timeout và idempotency |
| TB-5 → các vùng khác: Vận hành | SSH/console, CI/CD, secrets, cấu hình | Chiếm quyền quản trị, thay đổi trái phép, rò rỉ khóa | MFA, quyền theo vai trò, bastion/VPN, phê duyệt thay đổi, audit, khóa ngắn hạn |
| TB-3 → backup riêng | Dữ liệu DB và log phục hồi | Ransomware hoặc tài khoản DB xóa cả backup | Tài khoản backup riêng, mã hóa, immutable retention, kiểm thử restore |

Không nên xem mạng riêng là bằng chứng rằng mọi request bên trong đều đáng tin. Một container bị xâm nhập có thể gửi truy vấn hoặc request độc hại tới thành phần khác nếu quyền mạng và quyền ứng dụng quá rộng. Mỗi dịch vụ cần danh tính riêng, chỉ được truy cập tài nguyên và hành động cần cho nhiệm vụ của nó.

### Phân loại dữ liệu

| Loại dữ liệu | Ví dụ | Cách xử lý |
|---|---|---|
| Công khai | Tên sản phẩm, mô tả, ảnh đã duyệt | Có thể cache công khai; vẫn kiểm soát tính toàn vẹn và nguồn phát hành |
| Nội bộ | Trạng thái xử lý kho, báo cáo vận hành | Chỉ cho tài khoản và dịch vụ nội bộ có quyền |
| Cá nhân | Tên, email, địa chỉ giao hàng | Hạn chế truy cập, mã hóa khi truyền/lưu, chỉ log dữ liệu cần thiết |
| Nhạy cảm về xác thực | Mật khẩu băm, token, khóa API, session secret | Dùng thuật toán và kho bí mật phù hợp; không ghi vào log hoặc image |
| Thanh toán | Payment token, mã giao dịch của đối tác | Hạn chế phạm vi lưu; không lưu dữ liệu thẻ đầy đủ nếu không có yêu cầu và kiểm soát chuyên biệt |
| Sao lưu | Snapshot DB, WAL, object version | Mã hóa, giới hạn quyền, lưu tách miền lỗi và kiểm soát thời hạn |

## 6. Luồng truy cập và luồng đặt hàng

### Truy cập website

1. Trình duyệt phân tích URL HTTPS và tra cứu DNS nếu chưa có kết quả phù hợp trong cache.
2. Trình duyệt thiết lập TCP/TLS cho HTTP/1.1 hoặc HTTP/2, hoặc QUIC/TLS 1.3 cho HTTP/3 nếu được hỗ trợ.
3. WAF/CDN kiểm tra request và có thể trả nội dung tĩnh từ cache. Request động được chuyển tới API gateway.
4. API xác thực token, kiểm tra quyền và truy vấn cache hoặc DB primary theo loại dữ liệu.
5. API trả status, header và body HTTP. Trình duyệt tiếp tục tải tài nguyên tĩnh hoặc gọi API khác.

### Đặt hàng và thanh toán

Đặt hàng là luồng quan trọng vì cần tránh ghi nhận đơn trùng, bán vượt tồn kho hoặc thu tiền hai lần. Một thiết kế tham khảo:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Order API
    participant DB as DB Primary
    participant R as Outbox Relay
    participant Q as Message Broker
    participant W as Payment Worker
    participant P as Payment Provider

    C->>API: POST /orders + idempotency key
    API->>API: Xác thực token, kiểm tra request
    API->>DB: BEGIN transaction
    API->>DB: Kiểm tra/giữ tồn kho, tạo order PENDING
    API->>DB: Ghi event vào outbox
    API->>DB: COMMIT
    API-->>C: 202 Accepted + order ID
    R->>DB: Đọc outbox chưa phát
    R->>Q: Publish OrderCreated
    Q-->>R: ACK publish
    R->>DB: Đánh dấu event đã phát
    Q->>W: Deliver OrderCreated
    W->>P: Create payment với idempotency key
    P-->>W: Payment reference / kết quả tạm thời
    W->>DB: Cập nhật trạng thái thanh toán
    W->>Q: ACK message sau khi lưu kết quả
    P-->>API: Webhook kết quả cuối cùng (nếu có)
    API->>API: Xác minh chữ ký và chống xử lý lặp
    API->>DB: Cập nhật trạng thái order/payment
```

Sơ đồ là một luồng logic. Tùy nhà cung cấp thanh toán, kết quả có thể đến ngay trong API response, qua webhook hoặc cả hai. Hệ thống cần định nghĩa trạng thái đơn hàng rõ ràng, ví dụ `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`, `CANCELLED` và `FULFILLING`.

### Vì sao dùng transactional outbox?

Nếu API commit đơn hàng vào DB rồi mới gửi message, tiến trình có thể bị dừng giữa hai thao tác. Khi đó đơn hàng tồn tại nhưng event không được gửi. Nếu gửi message trước rồi transaction DB rollback, worker có thể xử lý một đơn hàng chưa tồn tại.

Transactional outbox giải quyết khoảng trống này bằng cách ghi dữ liệu nghiệp vụ và bản ghi event trong cùng transaction DB. Một relay đọc outbox và publish event sau commit. Relay có thể publish lặp nếu bị dừng sau khi broker nhận message nhưng trước khi DB đánh dấu event đã gửi; vì vậy consumer vẫn cần idempotency.

Message broker thường cung cấp giao nhận ít nhất một lần (at-least-once) trong cấu hình phổ biến. Ứng dụng không nên giả định message chỉ đến đúng một lần. Consumer lưu event ID hoặc idempotency key đã xử lý, thực hiện thay đổi trạng thái có điều kiện và chỉ ACK khi kết quả đã được lưu bền vững. Nếu xử lý lỗi tạm thời, message có thể được retry; lỗi không thể khắc phục sau số lần thử giới hạn nên được đưa vào dead-letter queue để điều tra.

### Xử lý thanh toán không chắc chắn

Một timeout khi gọi payment provider không chứng minh giao dịch đã thất bại. Đối tác có thể đã nhận yêu cầu và thu tiền nhưng phản hồi bị mất trên mạng. Worker cần truy vấn trạng thái theo payment reference hoặc gửi lại cùng idempotency key theo hợp đồng của nhà cung cấp. Không tạo một giao dịch thanh toán mới với key khác chỉ vì request trước bị timeout.

Không giữ transaction DB mở trong lúc chờ API thanh toán. Ghi trạng thái `PENDING_PAYMENT`, commit, sau đó worker gọi đối tác. Khi nhận kết quả, worker hoặc webhook cập nhật trạng thái trong một transaction mới. Nếu thanh toán thất bại, quy trình nghiệp vụ có thể giải phóng tồn kho bằng một thao tác bù (compensating action) có kiểm soát.

## 7. Gắn các lớp hệ thống vào kiến trúc

Sơ đồ toàn hệ thống cần cho thấy thành phần logic dựa trên tài nguyên vật lý và hệ điều hành nào.

| Lớp nền tảng | Thành phần trong thiết kế | Điều cần mô tả |
|---|---|---|
| CPU và xử lý | API, worker, DB engine, broker | Số vCPU, mức đồng thời, giới hạn CPU và điểm bão hòa |
| Bộ nhớ | Heap ứng dụng, cache, buffer DB, page cache hệ điều hành | Giới hạn RAM, memory pressure, swap và nguy cơ OOM |
| Hệ điều hành | VM/node chạy container, process, thread, scheduler | Giới hạn file descriptor, thread, cgroup và cập nhật bảo mật |
| Lưu trữ | Volume DB, WAL, object storage, backup | Độ bền, IOPS, latency, encryption, retention và restore |
| Mạng | VPC/subnet, route, firewall, TCP/QUIC, DNS | Đường đi, cổng cho phép, timeout, TLS và vùng lỗi mạng |
| Ảo hóa/container | VM, container image, runtime, orchestrator | Resource request/limit, health check, rollout và isolation |
| Dữ liệu | DB, cache, queue, object store | Nguồn dữ liệu có thẩm quyền, consistency, TTL và idempotency |
| Quan sát | Metrics, logs, traces, alerting | Correlation ID, dashboard, ngưỡng cảnh báo và lưu trữ log |

### Máy ảo và container

Một lựa chọn phổ biến là chạy container API và worker trên các VM hoặc node quản lý bởi orchestrator. Container đóng gói ứng dụng và thư viện cần thiết; kernel của host vẫn quản lý process, memory, network và filesystem. Container không phải VM đầy đủ và không tự tạo ra một kernel độc lập.

Nên đặt CPU/memory request và limit phù hợp với tải. Limit quá thấp có thể gây throttling CPU hoặc OOM kill; không có giới hạn có thể để một worker chiếm tài nguyên của các workload khác. Dữ liệu DB cần lưu trên volume bền vững hoặc dịch vụ DB quản lý; filesystem writable của container thường được xem là tạm thời và không nên là nơi duy nhất lưu đơn hàng.

### Tách dữ liệu bền vững và dữ liệu có thể tái tạo

- DB primary lưu trạng thái nghiệp vụ có thẩm quyền.
- Cache lưu dữ liệu có thể nạp lại từ DB hoặc nguồn gốc khác; cache mất không được làm mất đơn hàng.
- Queue lưu event đang chờ xử lý; cần cấu hình durability, replication, retention và dead-letter.
- Object storage giữ ảnh sản phẩm, tài liệu hoặc file tải lên; cần versioning và lifecycle policy phù hợp.
- Backup giữ bản sao phục hồi độc lập với DB đang chạy.

## 8. Mạng và giao thức giữa các thành phần

Vẽ đường mạng rõ ràng để người đọc biết thành phần nào được phép nói chuyện với thành phần nào.

| Nguồn | Đích | Giao thức minh họa | Quy tắc |
|---|---|---|---|
| Trình duyệt/ứng dụng | WAF/CDN | HTTPS qua TCP/TLS hoặc QUIC/HTTP/3 | Chỉ cổng công khai cần thiết; chứng thư hợp lệ |
| WAF/CDN | Ingress | HTTPS hoặc kết nối riêng có xác thực | Backend không nhận truy cập Internet trực tiếp |
| API | DB primary | Giao thức DB qua TLS | Chỉ subnet/service identity cần thiết; pool có giới hạn |
| API | Cache | Giao thức cache qua mạng riêng/TLS nếu hỗ trợ | Không cho Internet truy cập trực tiếp |
| API/worker | Broker | Giao thức broker có TLS và xác thực | Tách quyền publish và consume theo topic/queue |
| Worker | Payment/shipping provider | HTTPS API | Timeout, retry có giới hạn, idempotency và kiểm tra chứng thư |
| DB primary | DB standby | Kênh replication được bảo vệ | Chỉ cho phép node/port replication đã định danh |
| DB/backup agent | Object/backup storage | HTTPS hoặc giao thức lưu trữ riêng | Tài khoản backup chỉ có quyền cần thiết |
| Node/container | Hệ thống quan sát | Agent/exporter hoặc OTLP | Không gửi secrets hoặc dữ liệu cá nhân không cần thiết |

Không nên mở toàn bộ subnet cho mọi cổng chỉ để các thành phần “dễ kết nối”. Quy tắc mạng nên theo hướng mặc định từ chối, sau đó cho phép các luồng cần thiết. Cần tính cả lưu lượng trả về, health check, DNS, đồng bộ thời gian và đường quản trị.

### DNS, TLS và đồng bộ thời gian

DNS giúp client tìm địa chỉ dịch vụ, nhưng DNS cache và TTL cần được tính đến khi thay endpoint. TLS bảo vệ kênh truyền; dịch vụ nội bộ có thể dùng mTLS để xác thực cả client lẫn server. Chứng thư cần được gia hạn tự động và cảnh báo trước khi hết hạn.

Các máy nên đồng bộ thời gian qua nguồn tin cậy. Timestamp phục vụ log và truy vết nên lưu theo UTC, đồng thời giữ correlation ID để liên kết request qua nhiều máy. Đồng hồ hệ thống có thể lệch; không nên dựa riêng vào timestamp từ nhiều node để xác định thứ tự tuyệt đối của sự kiện. Với nghiệp vụ cần thứ tự, dùng sequence, version, transaction hoặc cơ chế đồng bộ phù hợp.

## 9. Dữ liệu, nhất quán và nguồn sự thật

Mỗi loại dữ liệu cần có một nguồn có thẩm quyền. Ví dụ:

| Dữ liệu | Nguồn có thẩm quyền | Bản sao hoặc cache |
|---|---|---|
| Đơn hàng | DB primary | Read replica, cache màn hình nếu chấp nhận dữ liệu trễ |
| Tồn kho | DB primary hoặc dịch vụ inventory có quyền ghi duy nhất | Cache chỉ để hiển thị tham khảo; kiểm tra lại khi đặt hàng |
| Danh mục sản phẩm | DB primary/CMS | CDN và cache ứng dụng |
| Ảnh sản phẩm | Object storage | CDN cache |
| Trạng thái thanh toán | Kết quả đã xác minh từ payment provider được ghi vào DB | Event và read model |
| Event chưa xử lý | Broker cùng trạng thái outbox/inbox | Consumer checkpoint hoặc event ID đã xử lý |

Nếu đọc từ read replica, dữ liệu có thể trễ so với primary. Luồng cần đọc ngay sau ghi, chẳng hạn trang xác nhận đơn hàng, có thể đọc từ primary hoặc dùng cơ chế đảm bảo read-your-writes. Không nên dùng cache làm nguồn sự thật cho tồn kho hoặc số dư nếu không có cơ chế nhất quán tương ứng.

Transaction DB bảo đảm một nhóm cập nhật cục bộ được commit hoặc rollback cùng nhau. Khi nghiệp vụ đi qua DB, broker và payment provider, không có một transaction ACID duy nhất bao trùm toàn bộ hệ thống. Cần dùng state machine, outbox, idempotency và thao tác bù để xử lý tiến trình nhiều bước.

## 10. Phân tích hiệu năng và ngân sách tài nguyên

Sơ đồ cần ghi được những giới hạn quan trọng, không chỉ tên thành phần. Ví dụ:

- API có giới hạn request đồng thời và timeout tới DB, cache, broker.
- Connection pool của mỗi replica phải được tính theo số replica tối đa, bao gồm rollout và autoscaling.
- Worker có giới hạn concurrency để không làm DB hoặc payment provider quá tải.
- Queue có ngưỡng độ dài và tuổi message; khi vượt ngưỡng phải cảnh báo hoặc giảm tốc producer.
- Cache có TTL, giới hạn bộ nhớ và chính sách xử lý cache miss đồng loạt.
- DB cần theo dõi CPU, RAM, IOPS, connection, lock wait, replication lag và dung lượng.
- Object storage và backup cần giới hạn băng thông hoặc lịch chạy để không ảnh hưởng lưu lượng phục vụ.

Định luật Little có thể giúp ước lượng công việc đồng thời:

\[
L = \lambda \times W
\]

Nếu API nhận 100 request mỗi giây và mỗi request chiếm worker trung bình 0,2 giây, số request trung bình đang xử lý hoặc chờ trong phạm vi đo là khoảng 20. Đây không phải số worker bắt buộc; cần đo phân bố thời gian, burst, queue và mức sử dụng CPU/DB để chọn giới hạn.

Nếu mỗi request giữ một kết nối DB trung bình 50 ms và có 100 thao tác DB mỗi giây, nhu cầu kết nối đang được mượn trung bình theo mô hình đơn giản là:

\[
100 \times 0.05 = 5\text{ kết nối}
\]

Pool tối đa không nên được chọn chỉ bằng phép tính trung bình. Phải tính tải đỉnh, transaction dài, số replica tối đa và ngân sách kết nối DB tổng. Tăng pool khi DB đã bão hòa có thể làm thời gian truy vấn tăng thêm.

### Backpressure và overload

Khi API hoặc worker không theo kịp tải, hệ thống cần giới hạn hàng đợi, từ chối sớm hoặc giảm tốc producer. Retry phải có backoff, jitter và số lần thử tối đa. Retry ngay lập tức từ hàng nghìn client có thể tạo retry storm.

Đối với queue, cần theo dõi:

- Số message đang chờ và tuổi message lâu nhất.
- Tốc độ publish so với tốc độ consume.
- Số lần retry, số message vào dead-letter queue.
- Thời gian xử lý trung bình và p95 của consumer.
- Số consumer đang hoạt động và lỗi kết nối broker.

Đối với API, theo dõi request rate, p95/p99, error rate, saturation CPU/RAM, pool wait, timeout và tỷ lệ retry. Với DB, theo dõi query latency, connection, lock, I/O, replication lag và backup status.

## 11. Phương án phục hồi theo từng sự cố

Phương án phục hồi phải nêu được cách phát hiện, tác động, hành động tự động, hành động của người vận hành và điều kiện xác nhận đã phục hồi.

| Sự cố | Dấu hiệu phát hiện | Tác động | Phương án phục hồi |
|---|---|---|---|
| Một API container bị crash | Health check fail, restart count tăng, 5xx tăng | Một phần request lỗi hoặc chậm | Orchestrator loại instance khỏi load balancer và khởi động lại; kiểm tra log, memory limit và nguyên nhân crash |
| Một vùng sẵn sàng mất kết nối | Health check vùng lỗi, timeout mạng tăng | Giảm công suất; một số request có thể lỗi | Chuyển traffic sang vùng còn hoạt động; kiểm tra capacity còn lại và khôi phục node sau khi vùng ổn định |
| DB primary hỏng | Kết nối DB thất bại, health check và replication monitor báo lỗi | Ghi đơn hàng tạm dừng | Xác minh standby đủ mới, fencing primary cũ, promote standby, cập nhật endpoint và kiểm tra consistency trước khi mở ghi |
| DB có lỗi logic hoặc xóa nhầm dữ liệu | Audit/log, đối soát nghiệp vụ hoặc cảnh báo bất thường | Dữ liệu sai dù máy vẫn hoạt động | Dừng tác vụ gây lỗi, giữ bằng chứng, khôi phục PITR sang môi trường riêng, xác minh rồi áp dụng quy trình chuyển dữ liệu an toàn |
| Queue không sẵn sàng | Publish/consume error, queue lag tăng | Tác vụ nền bị chậm; outbox tích tụ | Giữ event trong outbox, khôi phục broker, phát lại event; consumer idempotent để xử lý trùng |
| Cache mất dữ liệu | Cache miss tăng, hit ratio giảm | DB chịu tải tăng | Khởi tạo lại cache có kiểm soát, giới hạn concurrency và dùng TTL/jitter để tránh cache stampede |
| Payment provider timeout | Timeout hoặc trạng thái giao dịch không xác định | Đơn hàng ở trạng thái chờ | Không tạo giao dịch mới; tra cứu bằng idempotency key/reference, chờ webhook hoặc đối soát trước khi đổi trạng thái |
| Object storage gián đoạn | Lỗi upload/download, latency tăng | Ảnh/file không tải được | Retry có giới hạn; giữ metadata và trạng thái upload; dùng version/replica theo SLA lưu trữ nếu có |
| Lộ thông tin xác thực | Alert IAM, hành vi truy cập bất thường | Có nguy cơ truy cập trái phép | Thu hồi/rotate credential, cô lập principal, kiểm tra audit log, đánh giá phạm vi ảnh hưởng và khôi phục khóa an toàn |
| Khu vực cloud gặp thảm họa | Nhiều dịch vụ cùng mất khả năng truy cập | Toàn hệ thống có thể ngừng | Kích hoạt kế hoạch DR liên vùng nếu mục tiêu yêu cầu; khôi phục dữ liệu và dịch vụ theo thứ tự phụ thuộc |

Không phải mọi sự cố đều nên tự động failover. Chuyển DB primary khi chưa xác định trạng thái node cũ có thể tạo split-brain hoặc mất dữ liệu. Quy trình cần fencing để ngăn node cũ tiếp tục ghi, xác minh replication lag và xác định điểm phục hồi phù hợp.

## 12. Backup, replication và khôi phục dữ liệu

Ba cơ chế này giải quyết các vấn đề khác nhau:

- **Replication** duy trì bản sao dữ liệu trên node khác. Nó giúp chuyển đổi khi node chính hỏng, nhưng lỗi logic hoặc lệnh xóa nhầm có thể được sao chép sang standby.
- **Backup** tạo bản sao phục hồi độc lập theo thời điểm. Nó hỗ trợ khôi phục sau hỏng dữ liệu, thao tác nhầm hoặc sự cố diện rộng.
- **Point-in-time recovery (PITR)** kết hợp backup nền với log giao dịch (ví dụ WAL) để khôi phục về một thời điểm trước lỗi, trong phạm vi log còn được lưu.

Một chính sách tham khảo:

1. Tạo backup đầy đủ theo lịch và kiểm tra kết quả backup.
2. Lưu WAL hoặc transaction log liên tục tới kho backup riêng để đạt RPO đã đặt.
3. Mã hóa backup khi truyền và khi lưu; quyền xóa backup phải tách khỏi quyền quản trị DB thông thường.
4. Dùng immutable retention hoặc cơ chế chống xóa/sửa trong khoảng thời gian cần thiết.
5. Lưu bản sao ở miền lỗi khác với DB primary; với yêu cầu DR khu vực, lưu bản sao ở khu vực khác.
6. Theo dõi tuổi backup gần nhất, độ trễ archive log, dung lượng backup và lỗi job.
7. Kiểm thử restore định kỳ vào môi trường cô lập; xác minh dữ liệu, schema, quyền và ứng dụng có thể đọc được.

Một backup job báo thành công không chứng minh hệ thống khôi phục được. Chỉ khi restore thử nghiệm hoàn tất và dữ liệu được kiểm tra mới có bằng chứng về khả năng phục hồi. Cần đo thời gian restore để biết RTO thực tế có đạt mục tiêu hay không.

### Trình tự khôi phục DB minh họa

1. Tuyên bố sự cố và dừng các tác vụ ghi có thể làm tình trạng tệ hơn.
2. Xác định phạm vi lỗi: node hỏng, vùng lỗi, dữ liệu bị hỏng hay credential bị xâm nhập.
3. Nếu chỉ primary hỏng, kiểm tra standby, replication lag và fencing; sau đó mới promote.
4. Nếu dữ liệu bị hỏng logic, xác định thời điểm cuối cùng dữ liệu còn đúng và chọn PITR tới môi trường riêng.
5. Xác minh số lượng đơn, tổng tiền, trạng thái tồn kho, constraint và tính toàn vẹn tham chiếu.
6. Cập nhật endpoint/route, mở lại ghi theo từng bước và theo dõi lỗi, replication cùng độ trễ.
7. Ghi nhận dữ liệu có thể mất, thao tác bù cần thực hiện và bài học sau sự cố.

## 13. Phục hồi ứng dụng và tác vụ nền

### API

- Triển khai API stateless để instance mới có thể nhận traffic mà không cần khôi phục session trong bộ nhớ cục bộ.
- Lưu session hoặc trạng thái cần chia sẻ ở kho phù hợp, có TTL và kiểm soát truy cập.
- Dùng readiness probe để chỉ nhận traffic khi instance sẵn sàng; liveness probe để phát hiện process không thể tiếp tục.
- Triển khai rolling hoặc canary; có health check và khả năng rollback image/config.
- Giữ cấu hình và image đã phát hành có version; không phụ thuộc file tạm trên container.

### Worker và message broker

- Lưu trạng thái tiến trình nghiệp vụ trong DB, không chỉ trong RAM worker.
- Consumer idempotent và ACK sau khi commit kết quả.
- Retry lỗi tạm thời với backoff/jitter; giới hạn số lần retry.
- Đưa message lỗi kéo dài vào dead-letter queue, có dashboard và quy trình phát lại.
- Khi broker phục hồi, tăng consumer từ từ để tránh tạo tải đột biến lên DB và đối tác.

### Cache và object storage

- Cache có thể dựng lại từ DB; khi cache mất, giới hạn tốc độ nạp lại và dùng TTL có jitter.
- Object storage cần versioning hoặc cơ chế khôi phục file đã xóa nếu nghiệp vụ yêu cầu.
- Metadata của file cần nhất quán với trạng thái upload; tránh ghi nhận file hoàn tất trước khi object đã được lưu bền vững.

## 14. Khả năng quan sát và vận hành

Một kiến trúc không thể phục hồi tốt nếu không biết sự cố xảy ra ở đâu. Hệ thống cần ba loại tín hiệu bổ sung cho nhau:

- **Metrics:** số liệu theo thời gian như request rate, error rate, latency, CPU, RAM, queue lag, DB connections và replication lag.
- **Logs:** sự kiện chi tiết có timestamp, severity, service name, version, request ID và thông tin lỗi. Không ghi token, mật khẩu hoặc dữ liệu cá nhân không cần thiết.
- **Traces:** chuỗi span cho một request qua gateway, API, DB, broker và worker; dùng trace ID để liên kết các bước đồng bộ và bất đồng bộ.

### Bộ chỉ số tối thiểu

| Thành phần | Chỉ số nên theo dõi | Cảnh báo ví dụ |
|---|---|---|
| Edge/API | Request rate, p95/p99, 4xx/5xx, TLS error, rate-limit hit | 5xx tăng, p99 vượt SLO, lỗi chứng thư |
| API container | CPU throttling, memory working set, restart, OOM kill, worker saturation | Restart/OOM tăng hoặc hàng đợi request kéo dài |
| DB primary | CPU, RAM, I/O latency, connections, lock wait, query latency, disk free | Connection gần max, I/O bão hòa, dung lượng thấp |
| DB standby | Replication lag, replay status, WAL backlog | Lag vượt ngưỡng RPO hoặc standby không theo kịp |
| Broker | Queue depth, oldest message age, publish/consume rate, DLQ | Tuổi message tăng hoặc DLQ tăng bất thường |
| Worker | Processing latency, retry, failure, concurrency | Tỷ lệ lỗi hoặc retry tăng kéo dài |
| Cache | Hit ratio, eviction, memory, latency | Hit ratio giảm mạnh gây DB load tăng |
| Object/backup | Upload error, storage usage, last successful backup, restore test age | Backup quá hạn hoặc restore test thất bại |
| Security | Login failure, privilege change, secret access, webhook signature failure | Hành vi bất thường hoặc truy cập trái quyền |

### Correlation ID và trace

Khi API nhận request, tạo hoặc xác thực một request ID. Khi phát event, đưa correlation ID và event ID vào metadata message. Worker ghi lại các ID này trong log và trace. Nhờ vậy, người vận hành có thể nối một request tạo đơn với event, lần gọi payment provider và kết quả webhook dù các bước diễn ra ở nhiều thời điểm.

Metric cần gắn nhãn vừa đủ để phân tích. Tránh dùng user ID, email hoặc order ID làm label có cardinality cao; những giá trị này phù hợp hơn trong log/traces đã kiểm soát quyền và thời hạn lưu.

## 15. Triển khai, thay đổi schema và quản lý bí mật

Thiết kế hệ thống phải bao gồm cả cách đưa phiên bản mới vào production.

- Image container cần được build từ pipeline kiểm soát, quét lỗ hổng và gắn version bất biến.
- Secret như DB password, API key và signing key được lấy từ secret manager/KMS lúc chạy; không commit vào Git hoặc đóng gói trong image.
- Quyền CI/CD chỉ đủ để triển khai dịch vụ tương ứng; quyền production và quyền thay đổi dữ liệu nhạy cảm cần kiểm soát riêng.
- Database migration nên theo mô hình tương thích ngược: thêm cấu trúc trước, triển khai ứng dụng có thể đọc/ghi cả dạng cũ và mới, chuyển dữ liệu, rồi mới loại bỏ cấu trúc cũ sau khi xác minh.
- Rolling deploy cần xử lý kết nối cũ, message đang xử lý và worker shutdown mềm.
- Có khả năng rollback ứng dụng; với migration phá hủy dữ liệu, rollback có thể không đơn giản nên cần backup và kế hoạch forward-fix.

Không nên để hai phiên bản ứng dụng cùng chạy nhưng dùng schema không tương thích. Cũng không nên thu hồi ngay khóa đang được dùng bởi phiên bản cũ trước khi rollout hoàn tất và xác nhận không còn traffic sử dụng khóa đó.

## 16. Thứ tự phục hồi theo phụ thuộc

Khi toàn hệ thống gặp sự cố, không phải thành phần nào cũng nên khởi động lại cùng lúc. Hãy xác định thứ tự phụ thuộc:

1. **Hạ tầng nền:** mạng, DNS nội bộ, định tuyến, KMS/secret manager và quyền truy cập quản trị.
2. **Kho dữ liệu có thẩm quyền:** DB primary hoặc node được promote; xác minh trạng thái ghi và dữ liệu.
3. **Broker và kho lưu trữ:** khôi phục queue, object storage và kiểm tra backlog/retention.
4. **API và worker:** khởi động với concurrency thấp, kiểm tra kết nối và health check.
5. **Lớp biên:** mở lại traffic từng phần, theo dõi lỗi và độ trễ.
6. **Đối soát nghiệp vụ:** kiểm tra đơn hàng, thanh toán, tồn kho, message chờ và tác vụ chưa hoàn tất.

Thứ tự này là khung tham khảo. Nếu dịch vụ danh mục chỉ đọc có thể chạy từ cache trong lúc DB phục hồi, có thể mở phần đó sớm hơn. Nhưng không nên cho phép luồng đặt hàng ghi khi DB chưa có nguồn dữ liệu có thẩm quyền hoặc khi trạng thái thanh toán chưa thể đối soát.

## 17. Bài thực hành: tự thiết kế và hoàn thiện sơ đồ

Hãy dùng bối cảnh cửa hàng ở phần đầu hoặc chọn một hệ thống tương đương. Hoàn thành từng bước và lưu quyết định cùng sơ đồ trong một tài liệu thiết kế.

### Bước 1 — Viết giả định

Ghi tối thiểu:

- Số người dùng và tải cao điểm dự kiến.
- Dữ liệu chính, tốc độ tăng và loại thao tác đọc/ghi.
- SLO về độ trễ và tỷ lệ thành công.
- RTO/RPO cho dữ liệu quan trọng.
- Khu vực triển khai và miền lỗi cần chịu được.
- Ràng buộc ngân sách, nhân lực và hệ thống đối tác.

Đánh dấu giả định nào đã được đo, giả định nào mới là ước lượng và giả định nào cần được xác nhận với chủ sản phẩm.

### Bước 2 — Vẽ thành phần và đường đi dữ liệu

Sơ đồ cần có ít nhất:

- Client, DNS và lớp biên công khai.
- Gateway hoặc load balancer.
- Thành phần ứng dụng và worker.
- DB, cache, queue và nơi lưu file nếu nghiệp vụ cần.
- Hệ thống bên ngoài như identity provider hoặc payment provider.
- Backup, quan sát và mặt phẳng quản trị.

Gắn mũi tên có nhãn giao thức hoặc loại dữ liệu. Đánh dấu luồng đồng bộ và bất đồng bộ. Phân biệt đường ghi chính với đường đọc cache/replica.

### Bước 3 — Vẽ ranh giới tin cậy

Đánh dấu ít nhất các vùng: Internet, edge, ứng dụng riêng, dữ liệu, đối tác và vận hành. Với mỗi đường vượt ranh giới, ghi:

- Chủ thể gọi và danh tính được xác minh.
- Dữ liệu nào đi qua.
- Cách mã hóa và xác thực.
- Quyền tối thiểu cần cấp.
- Log/audit cần lưu.
- Hành động khi xác thực hoặc kiểm tra dữ liệu thất bại.

### Bước 4 — Lần theo hai luồng nghiệp vụ

Vẽ sequence diagram cho:

1. Một request đọc danh mục từ client qua edge, API, cache/DB rồi trả response.
2. Một request đặt hàng đi qua DB transaction, outbox, queue, worker, payment provider và webhook.

Với từng bước, ghi nơi có thể timeout, retry, tạo bản ghi trùng hoặc nhận dữ liệu cũ.

### Bước 5 — Lập bảng sự cố và phục hồi

Chọn ít nhất năm sự cố, trong đó có:

- Một lỗi ở tầng ứng dụng.
- Một lỗi ở DB hoặc lưu trữ.
- Một lỗi mạng hoặc vùng sẵn sàng.
- Một lỗi ở queue/worker.
- Một lỗi từ đối tác bên ngoài.

Với mỗi sự cố, mô tả tín hiệu phát hiện, tác động người dùng, hành động tự động, hành động vận hành, RTO/RPO liên quan và điều kiện xác nhận phục hồi.

### Bước 6 — Kiểm tra tải và giới hạn

Ước lượng số request đồng thời, số connection DB, queue backlog và mức tiêu thụ CPU/RAM. Xác định điểm bão hòa và chính sách khi vượt ngưỡng: queue hữu hạn, rate limit, timeout, retry có giới hạn, từ chối sớm hoặc giảm tính năng không thiết yếu.

### Bước 7 — Kiểm tra khả năng phục hồi

Mô phỏng hoặc diễn tập các trường hợp: API container bị dừng, DB primary mất kết nối, broker tạm ngừng, payment provider timeout và restore DB từ backup. Ghi thời gian thực tế và so sánh với RTO/RPO giả định.

## 18. Sản phẩm cần nộp

Một bài thiết kế hoàn chỉnh nên có:

1. Sơ đồ kiến trúc tổng thể có tên thành phần, vùng triển khai và hướng luồng dữ liệu.
2. Bảng giả định và yêu cầu chức năng/phi chức năng.
3. Sơ đồ hoặc bảng ranh giới tin cậy, kèm kiểm soát bảo mật.
4. Sequence diagram cho ít nhất một luồng đọc và một luồng ghi bất đồng bộ.
5. Bảng nguồn dữ liệu có thẩm quyền, cache, replica và chính sách nhất quán.
6. Bảng sự cố, phát hiện, tác động và phương án phục hồi.
7. Chính sách backup, replication, RTO/RPO và bằng chứng kiểm thử restore.
8. Danh sách metric, log, trace và cảnh báo cần thiết.
9. Ghi chú đánh đổi: chi phí, điểm lỗi còn lại, giới hạn tải và các giả định chưa được xác minh.

## 19. Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Phạm vi | Sơ đồ phản ánh đúng yêu cầu và giả định được ghi rõ |
| Luồng dữ liệu | Có thể lần theo request, transaction và event từ nguồn đến đích |
| Ranh giới tin cậy | Mọi đường vượt ranh giới đều có xác thực, phân quyền và kiểm soát dữ liệu |
| Nguồn dữ liệu | Biết thành phần nào có quyền ghi và cache/replica có thể trễ ở đâu |
| Tài nguyên | Có giới hạn CPU, RAM, connection, queue và lưu trữ phù hợp |
| Phục hồi | Có hành động cụ thể cho lỗi node, DB, queue, mạng và đối tác |
| Backup | Có bản sao độc lập và bằng chứng restore được kiểm thử |
| Quan sát | Có metric, log, trace đủ để xác định điểm lỗi và ảnh hưởng |
| Vận hành | Có rollout, rollback, quản lý secret và quy trình xử lý sự cố |
| Đánh đổi | Nêu được giới hạn còn lại và lý do chọn kiến trúc hiện tại |

Một sơ đồ có nhiều thành phần nhưng thiếu đường dữ liệu, danh tính, ranh giới tin cậy hoặc phương án phục hồi chưa thể xem là thiết kế hoàn chỉnh. Ngược lại, một kiến trúc ít thành phần vẫn có thể đạt yêu cầu nếu giả định rõ ràng, kiểm soát đúng và đã kiểm chứng khả năng phục hồi.

## 20. Những lỗi thiết kế thường gặp

- **Vẽ thành phần mà không vẽ luồng:** không thể biết API gọi DB nào, worker nhận message ở đâu hoặc dữ liệu đi qua ranh giới nào.
- **Coi subnet riêng là đủ an toàn:** không có xác thực service-to-service và quyền tối thiểu thì một thành phần bị xâm nhập có thể lan sang thành phần khác.
- **Dùng cache làm nguồn dữ liệu chính:** cache mất hoặc stale có thể làm sai tồn kho, trạng thái thanh toán hoặc dữ liệu tài khoản.
- **Gửi message sau commit mà không có outbox:** tiến trình có thể dừng giữa commit và publish, làm mất event.
- **Giả định message chỉ được giao một lần:** retry hoặc redelivery có thể tạo xử lý trùng nếu consumer không idempotent.
- **Retry không giới hạn:** sự cố ngắn có thể biến thành retry storm và làm hệ thống phục hồi chậm hơn.
- **Chuyển DB primary mà không fencing:** node cũ vẫn có thể ghi và tạo split-brain.
- **Đồng nhất replication với backup:** dữ liệu bị xóa nhầm có thể được sao chép sang standby.
- **Không kiểm thử restore:** không biết backup có đủ dữ liệu, khóa giải mã và thời gian khôi phục thực tế.
- **Không giới hạn tài nguyên container:** một worker lỗi có thể chiếm RAM/CPU và làm ảnh hưởng workload khác.
- **Log dữ liệu nhạy cảm:** token, password hoặc thông tin cá nhân có thể bị lộ qua hệ thống quan sát.
- **Không có correlation ID:** khó liên kết request đồng bộ với event và worker bất đồng bộ.

## 21. Tự kiểm tra

**Tình huống 1:** API đã commit đơn hàng nhưng process bị dừng trước khi gửi event sang queue. Làm sao tránh đơn hàng bị bỏ quên?

**Gợi ý:** Ghi bản ghi outbox cùng transaction với đơn hàng. Relay đọc và publish lại các event chưa được xác nhận; consumer xử lý idempotent.

**Tình huống 2:** Worker gọi payment provider bị timeout. Làm sao tránh thu tiền hai lần?

**Gợi ý:** Giữ trạng thái giao dịch chưa xác định, dùng cùng idempotency key/reference để tra cứu hoặc retry theo hợp đồng provider, rồi đối soát trước khi tạo thao tác mới.

**Tình huống 3:** DB primary và standby đều hoạt động nhưng replication lag vượt RPO. Có nên tự động promote standby ngay không?

**Gợi ý:** Không nên chỉ dựa vào trạng thái node. Cần xác định primary còn ghi được không, fencing, lượng log chưa áp dụng và mức mất dữ liệu được phép. Có thể phải chọn giữa tính sẵn sàng và mất dữ liệu theo chính sách đã thống nhất.

**Tình huống 4:** Cache bị xóa sau một lần triển khai và DB đột ngột nhận lượng truy vấn lớn. Biện pháp nào giúp hệ thống tránh quá tải?

**Gợi ý:** Nạp cache có giới hạn, request coalescing, TTL có jitter, rate limit và bảo vệ DB bằng connection pool/backpressure.

**Tình huống 5:** Một container API bị chiếm quyền và có thể kết nối tới DB, broker, object storage bằng một tài khoản dùng chung. Lỗi thiết kế nào đã xuất hiện?

**Gợi ý:** Danh tính và quyền truy cập quá rộng. Cần service identity riêng, quyền tối thiểu theo tài nguyên và hành động, xoay khóa, audit log và giới hạn đường mạng.

**Tình huống 6:** Backup DB hoàn tất mỗi đêm nhưng doanh nghiệp yêu cầu RPO 5 phút. Thiết kế hiện tại đã đáp ứng chưa?

**Gợi ý:** Chưa. Cần lưu transaction log/WAL thường xuyên hoặc dùng cơ chế replication/backup phù hợp, đồng thời đo độ trễ archive và kiểm thử PITR. Backup đêm vẫn hữu ích nhưng không đạt riêng mục tiêu RPO 5 phút.

Khi hoàn thành bài này, người học cần có khả năng giải thích một request đi qua hệ thống như thế nào, dữ liệu được bảo vệ ở đâu, tài nguyên nào có thể bão hòa, một lỗi lan truyền ra sao và hệ thống trở lại trạng thái phục vụ bằng quy trình nào. Đó là cách chuyển kiến thức từng lớp thành một thiết kế hệ thống có thể kiểm tra, vận hành và phục hồi.
