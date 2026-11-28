# Rà soát thiết kế theo độ an toàn dữ liệu, bảo mật và chi phí vận hành

## 1. Mục tiêu của bài thực hành

Một hệ thống dùng RabbitMQ có thể chạy đúng trong bài demo nhưng vẫn gặp sự cố nghiêm trọng khi vận hành: thông điệp bị mất lúc service khởi động lại, một đơn hàng bị xử lý hai lần, dữ liệu nhạy cảm bị đọc bởi ứng dụng không liên quan, hoặc chi phí cluster tăng mạnh khi tồn đọng queue. Bài thực hành này đưa người học vào vai **người phản biện kiến trúc (design reviewer)** trước khi một hệ thống nhắn tin bất đồng bộ được đưa vào production.

Sau khi hoàn thành, bạn sẽ biết cách:

1. Vẽ lại luồng **publisher → exchange → binding → queue → consumer** và xác định ranh giới cam kết dữ liệu của RabbitMQ, ứng dụng Java/Spring AMQP và cơ sở dữ liệu.
2. Phát hiện lỗ hổng về **publisher confirms, consumer acknowledgements, idempotency, retry, dead-letter queue, quorum queue** và khôi phục sự cố.
3. Đánh giá cách quản lý tài khoản, vhost, phân quyền, TLS, bí mật và mặt phẳng quản trị RabbitMQ.
4. Ước lượng tài nguyên broker từ thông lượng, kích thước payload, mức tồn đọng, số bản sao và mức dự phòng; liên hệ với chi phí compute, storage, network, giám sát và nhân sự vận hành.
5. Lập **risk register**, xác định kiểm thử cần thực hiện, chấm kết quả nghiệm thu và ra quyết định **GO / GO WITH CONDITIONS / NO-GO** có bằng chứng.

> Đây là bài thực hành rà soát thiết kế của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, tập trung vào hệ thống tích hợp bất đồng bộ với RabbitMQ, routing, độ tin cậy, bảo mật và vận hành cụm. Các tên service, số liệu, chi phí và kết quả đánh giá bên dưới là **giả định phục vụ bài tập**; không coi chúng là thông số của hệ thống đang chạy thật.

## 2. Tình huống: luồng xử lý đơn hàng

Một cửa hàng trực tuyến có ba service:

- **Order Service** (Java/Spring Boot) lưu đơn hàng trong PostgreSQL, sau đó phát sự kiện `order.created.v1`.
- **Billing Service** nhận sự kiện, khởi tạo hóa đơn và lưu trạng thái thanh toán. Nếu một event đến lặp lại, hệ thống **không được tạo thêm hóa đơn hoặc thu tiền lần hai**.
- **Notification Service** nhận cùng event để gửi thông báo. Thông báo chậm vài phút có thể chấp nhận được, nhưng không được làm gián đoạn luồng lập hóa đơn.

Nhu cầu do nhóm sản phẩm đưa ra:

| Tiêu chí | Yêu cầu cần thẩm định |
| --- | --- |
| Tải thường ngày | Trung bình **100 event/giây**, payload trung bình **2 KiB/event**. |
| Mất dữ liệu | Không được đánh mất event đã được broker xác nhận trong sự cố mất một node đơn lẻ, nếu đa số bản sao queue còn an toàn. |
| Xử lý lặp | Tác động nghiệp vụ của Billing phải **idempotent** theo `eventId`. |
| Khả dụng | Khi một node RabbitMQ dừng, luồng quan trọng được phục hồi trong mục tiêu **2 phút**; cần kiểm thử để chứng minh. |
| Consumer outage | Có thể gặp sự cố Billing ngừng tiêu thụ tới **24 giờ**; hệ thống phải dự trù backlog và kế hoạch thoát tồn đọng. |
| Khả năng phục hồi | Khi Billing phục hồi, mục tiêu xử lý hết backlog 24 giờ trong **1 giờ**, đồng thời theo kịp luồng mới. |
| Bảo mật | Mọi kết nối production dùng TLS, phân quyền theo service/vhost, không để tài khoản quản trị trong cấu hình ứng dụng. |
| Kiểm soát chi phí | Phải giải thích được chi phí của từng bản sao, mức backlog, đường truyền liên vùng và dự phòng dung lượng. |

### Thiết kế ban đầu cần phản biện

Nhóm phát triển đang đề xuất: một broker RabbitMQ; Order Service ghi DB rồi `basicPublish` trực tiếp; exchange `ex.orders.events` kiểu `topic`; hai queue không khai báo durable; consumer chạy `autoAck=true`; nếu xử lý lỗi thì gửi lại vào queue ngay và thử vô hạn; mọi service dùng chung tài khoản quản trị `admin`; AMQP sử dụng cổng `5672` không TLS. Chưa có giới hạn backlog, DLQ, giám sát xác nhận publish hoặc dự báo chi phí.

Thiết kế này giúp tạo được luồng sự kiện, nhưng **chưa đáp ứng các yêu cầu ở bảng trên**. Nhiệm vụ của bạn là đề xuất thay đổi có lý do, kiểm chứng bằng bằng chứng và nêu tác động vận hành của các thay đổi đó.

## 3. Sơ đồ kiến trúc được đề xuất để đánh giá

```mermaid
flowchart LR
    subgraph O["Order Service"]
        API["REST API"] --> DB[("Orders DB")]
        DB --> OUT[("Transactional outbox")]
        OUT --> PUB["Outbox publisher + confirms"]
    end
    PUB -->|"order.created.v1"| EX["topic exchange: ex.orders.events"]
    EX -->|"binding"| QB["q.billing.orders · quorum (3 members)"]
    EX -->|"binding"| QN["q.notify.orders · queue theo SLO"]
    QB --> BC["Billing consumer · manual ack"]
    BC --> ID[("Idempotency + Billing DB")]
    BC -->|"lỗi tạm thời, retry có giới hạn"| R["Retry delay / backoff"]
    R --> QB
    BC -->|"hết lượt thử hoặc lỗi không khắc phục được"| DLQ["q.billing.dlq"]
    QN --> NC["Notification consumer"]
```

Sơ đồ trên mô tả **mục đích thiết kế**, không ngầm khẳng định mọi mũi tên đều được RabbitMQ cấu hình tự động. Cần kiểm tra queue, exchange, binding, DLX, retry policy và consumer code thực tế trước khi duyệt.

**Luồng đáng tin cậy cho Order → Billing:**

1. Order Service lưu bản ghi đơn hàng và bản ghi **outbox** trong **cùng giao dịch database**. Nếu transaction rollback, không phát một event không có đơn hàng tương ứng.
2. Outbox publisher đọc bản ghi chưa gửi, publish với `messageId/eventId` ổn định, `deliveryMode=2` và `mandatory=true`, đồng thời đợi **publisher confirm** và xử lý `basic.return` nếu không route được. Chỉ sau xác nhận thành công mới đánh dấu outbox là đã gửi.
3. Exchange `topic` định tuyến `order.created.v1` tới queue của Billing và Notification bằng các binding phù hợp; tên/routing key được quản lý bằng cấu hình có phiên bản.
4. Billing consumer nhận event với **manual ack**. Nó kiểm tra `eventId` trong bảng idempotency có ràng buộc **unique** rồi commit việc tạo hóa đơn và dấu vết xử lý trong **cùng transaction DB**. Chỉ sau commit thành công mới `basicAck`.
5. Nếu consumer dừng sau DB commit nhưng trước `basicAck`, broker có thể **redeliver**. Kiểm tra idempotency giúp không lặp tác động nghiệp vụ, sau đó vẫn ack thông điệp.
6. Khi xử lý lỗi tạm thời, consumer đưa event vào cơ chế retry có backoff và giới hạn số lần; trường hợp lỗi cố định hoặc quá số lần sẽ đi DLQ để phân loại, xử lý và replay có kiểm soát.

**Ranh giới cần ghi nhớ:** publisher confirm xác nhận broker đã chấp nhận thông điệp theo cơ chế của queue; nó **không** chứng minh consumer đã xử lý xong. Consumer ack xác nhận với broker rằng delivery được xử lý; nó **không** thay thế transaction/idempotency của nghiệp vụ. Thiết kế này hướng tới **at-least-once delivery + idempotent processing**, không hứa exactly-once xuyên suốt nhiều hệ thống.

## 4. Phần A — Rà soát an toàn dữ liệu

### A1. Tìm điểm mất dữ liệu theo từng chặng

Điền cột *Bằng chứng cần lấy* sau khi khảo sát hệ thống thật. Dùng bảng sau làm checklist khi review mã Java/Spring AMQP và cấu hình RabbitMQ:

| Chặng / tình huống | Rủi ro nếu thiếu kiểm soát | Kiểm soát đề xuất | Bằng chứng cần lấy |
| --- | --- | --- | --- |
| DB commit thành công, app chết trước publish | Đơn hàng tồn tại nhưng event không được gửi | Transactional outbox, job quét và retry | Transaction DB chứa cả order + outbox; test crash |
| Publisher gửi nhưng không nhận confirm | Không biết event có được broker lưu hay chưa | Publisher confirms + lưu trạng thái chưa biết + retry cùng `eventId` | Log confirm/return/timeout; bản ghi outbox |
| Exchange không route đến queue | `basicPublish` có thể thành công trên đường truyền nhưng không đến consumer | `mandatory=true`, `basic.return`, kiểm tra binding/topology | Test sai routing key; quan sát `basic.return` |
| Node đang giữ leader dừng | Gián đoạn bầu lại leader, client mất connection | Quorum queue 3 member trên 3 node, đa số còn sống; kết nối lại qua node sống | `quorum_status`, outage duration, confirm sau failover |
| Mất 2/3 quorum member | Không còn đa số để commit các thay đổi mới | Alert theo quorum health; khôi phục node cũ; runbook | Publisher không được confirm thành công trong tình huống mất quorum |
| Consumer chết trước ack | Thông điệp sẽ được redeliver | `autoAck=false`; chỉ ack sau business transaction | Test dừng consumer và quan sát redelivery |
| Consumer chết sau commit, trước ack | Tác động nghiệp vụ có thể lặp lại | `eventId` + unique constraint + idempotent logic | Hai lần delivery nhưng chỉ một hóa đơn |
| Lỗi tạm thời bị requeue ngay vô hạn | Retry storm, CPU/network tăng, queue bị nghẽn | Retry có delay/backoff và giới hạn; DLQ | Đo retry count, DLQ count, tải broker |
| DLQ không xử lý | Message tích tụ hoặc bị xóa sai | Owner, retention, cảnh báo, quy trình redrive | Runbook và diễn tập replay từng lô |
| Người dùng xóa nhầm queue | Replication cũng sao chép trạng thái xóa | IaC/definitions, RBAC, thay đổi có kiểm soát, phương án replay/DR | Diễn tập khôi phục topology và nguồn sự kiện |

**Bài tập A1:** Chọn tối thiểu **sáu** dòng ở bảng trên. Với mỗi dòng, ghi `PASS`, `FAIL` hoặc `NOT VERIFIED` cho thiết kế ban đầu. Mỗi `FAIL` phải có một thay đổi kiến trúc và một phép thử để chứng minh thay đổi hoạt động. Không được xem `NOT VERIFIED` là `PASS`.

### A2. Chọn queue, độ bền và topology phù hợp

| Thành phần | Đề xuất trong tình huống này | Lý do / lưu ý |
| --- | --- | --- |
| `ex.orders.events` | Topic exchange **durable** | Tách producer khỏi queue đích; route theo routing key có version. |
| `q.billing.orders` | **Quorum queue**, 3 member đặt trên 3 RabbitMQ node có failure domain độc lập | Cần đa số `2/3`; phù hợp dữ liệu nghiệp vụ quan trọng. Quorum queue phải được lập đúng membership và theo dõi leader. |
| `q.notify.orders` | Đánh giá theo SLO và khả năng phát lại thông báo | Nếu mất thông báo là không chấp nhận được, cần mức an toàn tương ứng; không mặc định mọi queue đều cần 3 bản sao. |
| `q.billing.retry` | Hàng đợi/luồng trì hoãn có TTL hoặc scheduler, với retry có giới hạn | Tránh vòng lặp `requeue` liên tục; xác nhận rõ lúc nào event từ retry trở về queue chính. |
| `q.billing.dlq` | Queue bền vững, có chủ sở hữu và cảnh báo | DLQ cũng có thể mất dữ liệu; chọn loại queue và chiến lược dead-letter phù hợp yêu cầu. |
| Producers | Persistent message, publisher confirms, `mandatory`, timeout và idempotent retry | Kiểm tra cả phản hồi `basic.return` và publisher confirm. |
| Consumers | Manual ack, prefetch hữu hạn, transaction nghiệp vụ, idempotency | Tránh ack sớm, bảo vệ DB khi backlog lớn, chặn duplicate business effect. |

Với **quorum queue 3 thành viên**, `2/3` cho phép tiếp tục commit; `1/3` không đủ majority. Cần phân biệt **quorum queue replication** với **backup**: bản sao giúp chịu được lỗi node, nhưng không tự khôi phục logic sai, event đã bị xóa, mất toàn bộ failure domain hoặc xóa queue có quyền. Cần có phương án phát lại từ outbox/event store và khôi phục definitions, credentials, policies theo quy trình riêng.

Không tăng số replica theo cảm tính. Với `N` thành viên, ngưỡng đa số là `floor(N/2) + 1`. Cluster 3 member có thể chịu hỏng 1; 5 member chịu hỏng 2, nhưng phải trả thêm disk, network, I/O, chi phí đồng thuận và thao tác vận hành. Việc một cluster có 3 RabbitMQ node **không tự động đảm bảo mọi quorum queue có đủ 3 member**; phải kiểm tra từng queue.

### A3. Thiết kế retry/dead-letter tránh mất hoặc nhân bản dữ liệu

**Phân loại lỗi trước khi retry:**

| Loại lỗi | Ví dụ | Xử lý phù hợp |
| --- | --- | --- |
| Tạm thời | DB timeout, dịch vụ phụ thuộc trả `503`, network ngắt ngắn | Backoff tăng dần có jitter, giới hạn số lần và tổng thời gian thử. |
| Không thể tự phục hồi | JSON sai schema, business rule bị vi phạm, ID không hợp lệ | Chuyển sang DLQ để điều tra; đừng lặp vô hạn. |
| Không rõ kết quả | Producer mất kết nối trong lúc chờ confirm; consumer chết giữa commit và ack | Dùng `eventId`, trạng thái bền vững, xử lý idempotent; điều tra trước khi replay. |

Một phương án minh họa: thử lại sau **10 giây, 1 phút, 5 phút**; sau ba lần lỗi đưa vào DLQ. Đây chỉ là chính sách bài tập: hãy điều chỉnh theo thời gian hết hạn nghiệp vụ, tỷ lệ phục hồi và dung lượng dự phòng thực tế. Cần xác định event **đang nằm ở đâu trong mỗi giai đoạn**, ai ack bản gốc và khi nào. Nếu ứng dụng tự publish bản retry, phải kiểm soát confirm của bản mới **trước khi ack bản cũ**; khoảng đứt giữa hai thao tác vẫn cần khả năng xử lý trùng.

Đối với dead-lettering từ quorum queue, reviewer phải kiểm tra **chiến lược an toàn khi dead-letter** theo phiên bản RabbitMQ. Cơ chế mặc định và cơ chế **at-least-once dead-lettering** không có cùng bảo đảm; muốn tránh làm mất event khi chuyển sang DLQ, cần cấu hình đúng các điều kiện hỗ trợ và kiểm thử ngay cả khi queue đích tạm ngừng. Không mặc định rằng việc khai báo `x-dead-letter-exchange` là đủ để có end-to-end at-least-once khi chuyển DLQ.

### A4. Thực nghiệm bắt buộc trước nghiệm thu

| Mã | Tác động cần tạo trong môi trường test | Bằng chứng để PASS |
| --- | --- | --- |
| D-01 | Dừng publisher ngay sau DB commit, trước publish | Khi publisher phục hồi, outbox được gửi và Billing nhận event. |
| D-02 | Chặn/gián đoạn kết nối khi đang chờ confirm | Không đánh dấu `SENT` khi chưa có confirm; retry cùng ID và không tạo tác động lặp. |
| D-03 | Publish routing key không có binding | Quan sát `basic.return` hoặc cơ chế xử lý unroutable rõ ràng. |
| D-04 | Dừng leader của quorum queue 3 member | Queue bầu leader mới khi 2/3 còn sống; publisher phục hồi xác nhận sau failover. |
| D-05 | Dừng thêm node để chỉ còn 1/3 | Không có publisher confirm thành công cho thay đổi mới; phục hồi node cũ để quay về 2/3. |
| D-06 | Kill Billing consumer sau transaction DB nhưng trước ack | Event redeliver; DB có duy nhất một business effect cho `eventId`. |
| D-07 | Gửi một event lỗi schema hoặc lỗi tạm thời lặp lại | Retry hữu hạn, cuối cùng vào DLQ; có cảnh báo và cách redrive kiểm soát được. |
| D-08 | Dừng Billing 24 giờ bằng dữ liệu test có kích thước/tốc độ đại diện | Không chạm disk alarm ngoài dự kiến; đo tốc độ thoát backlog sau phục hồi. |

> **Yêu cầu an toàn của lab:** dùng môi trường test cô lập, dữ liệu giả và không làm gián đoạn một broker chia sẻ với production. Ghi thời gian bắt đầu/kết thúc, phiên bản RabbitMQ, tên queue, `eventId`, kết quả confirm/ack và số bản ghi nghiệp vụ sau mỗi phép thử.

## 5. Phần B — Rà soát bảo mật

### B1. Mô hình đe dọa đơn giản

Đặt giả định rằng một service bị lộ mật khẩu hoặc có một ứng dụng khác cùng kết nối vào broker. Hãy trả lời: **kẻ tấn công có thể publish vào exchange nào, consume queue nào, xóa queue nào, đọc được dữ liệu gì và quản trị được gì?**

| Tài sản cần bảo vệ | Đe dọa | Kiểm soát kiến trúc | Bằng chứng kiểm tra |
| --- | --- | --- | --- |
| Event đơn hàng | Bị nghe lén hoặc sửa trên đường truyền | AMQPS/TLS giữa client và broker, xác minh chứng chỉ/hostname | Kết nối TLS hợp lệ thành công; plaintext bị chặn theo policy môi trường. |
| Dữ liệu Billing | Service khác consume queue Billing | Vhost tách biệt, user riêng và quyền `read` tối thiểu | Test truy cập queue bằng user Notification bị từ chối. |
| Exchange/events | Tài khoản lạ publish sự kiện giả | Quyền `write` theo exchange, kiểm tra nguồn gửi và business validation | Test user chỉ có quyền đọc không publish được. |
| Topology | Xóa/đổi queue, exchange, binding | Hạn chế quyền `configure`; triển khai bằng tài khoản/IaC riêng | Tài khoản ứng dụng không xóa hoặc tạo lại topology. |
| Management UI/API | Chiếm quyền điều khiển broker | Mạng quản trị riêng, SSO/VPN/ACL thích hợp, RBAC, audit | Quét các cổng public; test account không có quyền quản trị. |
| Thông tin xác thực | Lộ qua source, log, container image | Secret manager, rotation, không ghi log password; tài khoản riêng | Kiểm tra repo/config và diễn tập thay vòng khóa. |
| Broker cluster | Đọc/sửa lưu lượng internode, lộ Erlang cookie | Bảo vệ mạng cluster, cookie và TLS nội bộ nếu yêu cầu | Kiểm tra port internode, secret scope, chính sách firewall. |
| Sự kiện trong DLQ | Lưu payload nhạy cảm lâu hơn dự kiến | Data minimization, retention và ACL của DLQ | Kiểm tra payload, lịch xóa hợp lệ, audit quyền truy cập. |

RabbitMQ phân quyền bằng **user, vhost và quyền `configure` / `write` / `read` với biểu thức chính quy**. Vhost giúp cô lập tên và quyền nhưng **không** thay thế cô lập tài nguyên vật lý hoặc quota toàn cluster. Không dùng chung một tài khoản quản trị cho producer và consumers. Một ví dụ phân quyền tối thiểu:

| Tài khoản giả định | Phạm vi | `configure` | `write` | `read` |
| --- | --- | --- | --- | --- |
| `orders-publisher` | Vhost `orders` | Không | Exchange `ex.orders.events` | Không |
| `billing-consumer` | Vhost `orders` | Không | Exchange retry/DLX được cho phép **nếu consumer trực tiếp republish** | Queue `q.billing.orders` |
| `notification-consumer` | Vhost `orders` | Không | Không | Queue `q.notify.orders` |
| `topology-deployer` | Vhost `orders` | Chỉ tên topology thuộc ứng dụng | Theo nhu cầu khai báo/binding | Theo nhu cầu khai báo/binding |
| `broker-operator` | Management | Theo nhiệm vụ quản trị | Theo nhiệm vụ quản trị | Theo nhiệm vụ quản trị |

Tên quyền trong bảng là **quyền nghiệp vụ mong muốn**, không phải đoạn lệnh cấu hình trực tiếp. Khi triển khai phải chuyển thành regex đúng với các exchange/queue hiện có và kiểm thử bằng tài khoản thực. Quá trình khai báo queue cũng cần quyền cấu hình thích hợp; nếu giao topology cho `topology-deployer`, ứng dụng không nên tự tạo/sửa lại queue lúc runtime.

### B2. Checklist cấu hình và quản lý bí mật

**TLS và mạng:** production sử dụng TLS cho AMQP (thông thường cổng `5671`), xác minh CA và hostname máy chủ, chính sách phiên bản TLS/cipher được cập nhật; cân nhắc mTLS nếu mô hình tin cậy yêu cầu. TLS cho AMQP **không tự động mã hóa** management API, các kết nối giữa cluster nodes hoặc lưu trữ trên đĩa. Rà soát từng luồng riêng: kết nối từ service, giao diện quản trị, Erlang distribution/internode, monitoring và backup. Giới hạn cổng AMQP/management vào đúng mạng có quyền; không để management UI công khai Internet.

**Identity:** cấp user riêng cho từng nhóm consumer và publisher, tách tài khoản triển khai topology khỏi runtime, không dùng `guest`/mật khẩu mặc định trên môi trường thật, xoay vòng secret, vô hiệu hóa tài khoản không dùng và kiểm tra danh sách role quản trị.

**Data handling:** payload chỉ chứa dữ liệu tối thiểu (ví dụ `orderId` và `eventId` thay vì thông tin thẻ thanh toán); không log toàn bộ payload hoặc credentials, đặt giới hạn kích thước message, chính sách retention/erasure cho queue/DLQ và mã hóa đĩa theo mức nhạy cảm của dữ liệu.

**Patch & audit:** lưu phiên bản RabbitMQ/Erlang, plugin, Java client, Spring AMQP; có lịch nâng cấp vá lỗi, theo dõi CVE, thử tương thích trong staging; kiểm soát việc thay đổi definitions/policies và nhật ký các thao tác quản trị.

### B3. Ba phép thử phân quyền

1. Đăng nhập bằng `notification-consumer` và thử **consume** `q.billing.orders`: kết quả mong đợi là bị RabbitMQ từ chối do thiếu quyền `read`.
2. Đăng nhập bằng `orders-publisher` và thử **declare/delete** exchange hoặc queue: kết quả mong đợi là bị từ chối do thiếu `configure`.
3. Đăng nhập bằng `billing-consumer` và thử **publish** vào `ex.orders.events`: kết quả mong đợi là bị từ chối nếu quyền `write` chỉ dành cho exchange retry được cho phép.

Ghi cả **thao tác được chấp nhận hợp lệ** để tránh cấu hình chặn nhầm luồng nghiệp vụ. Dùng tài khoản test giả lập đúng chính sách nhưng không đưa mật khẩu vào log nộp bài. Với Java, lỗi quyền thường thể hiện qua AMQP channel exception; kết quả cần được nhận diện rõ thay vì âm thầm retry vô hạn.

## 6. Phần C — Ước lượng tải, backlog và chi phí vận hành

### C1. Mô hình công suất cơ bản

Đặt:

- `R`: số message publish mỗi giây.
- `S`: số byte **payload trung bình** mỗi message; metadata, log và overhead khác phải được đo thêm hoặc dự phòng qua `H`.
- `T`: thời gian backlog tích tụ, tính theo giây.
- `N`: số member của quorum queue.
- `H`: hệ số dự phòng (headroom) cho indexing, log, disk compaction, burst, retry và sai số ước lượng.

Tính mức tải thô của **một queue** (chưa tính các queue khác):

```text
messages_backlog    = R × T                       (message)
logical_backlog     = R × S × T                   (byte)
replicated_backlog  ≈ logical_backlog × N        (byte trên toàn bộ N member)
capacity_target    ≈ replicated_backlog × H     (byte trên toàn bộ N member)
drain_rate_needed  = messages_backlog / recovery_time + R
```

Trong đó `replicated_backlog` chỉ là **ước tính bậc lớn** cho số byte dữ liệu trên replicas. Quorum queue dùng Raft log, có metadata và cơ chế cleanup riêng; **không thể lấy công thức này làm số đo chính xác về disk usage**. Nếu consumer vẫn đang xử lý với tốc độ `C` message/giây trong thời gian backlog, tốc độ tích lũy đúng hơn là `max(R − C, 0)` chứ không luôn bằng `R`.

Với case study: `R = 100 msg/s`, `S = 2 KiB = 2.048 byte`, `T = 24 giờ = 86.400 giây`, `N = 3` và `H = 2`:

| Đại lượng | Phép tính | Kết quả xấp xỉ |
| --- | --- | --- |
| Message tồn sau 24 giờ nếu Billing dừng hoàn toàn | `100 × 86.400` | **8.640.000 message** |
| Payload một bản logic | `8.640.000 × 2.048` | **16,48 GiB** |
| Dữ liệu payload ở 3 replicas | `16,48 × 3` | **49,44 GiB** trên toàn cluster |
| Headroom minh họa gấp 2 | `49,44 × 2` | **98,88 GiB** dung lượng dự trù trên cluster, tức khoảng **32,96 GiB/member** chỉ cho backlog này |
| Consumer throughput để xóa backlog trong 1 giờ và theo kịp event mới | `8.640.000 / 3.600 + 100` | **2.500 message/giây** |

**Điểm cần phản biện:** năng lực consumer cần đạt **25 lần tốc độ luồng vào thông thường** để xử lý hết 24 giờ tồn đọng trong 1 giờ, nếu mọi điều kiện khác giữ nguyên. Nếu Billing DB chỉ commit được 400 giao dịch/giây, mục tiêu phục hồi 1 giờ không khả thi dù broker có đủ đĩa. Phải kiểm tra cả worker concurrency, DB, network và giới hạn prefetch để tính lại SLO.

Với một queue riêng, phương án thử nghiệm có thể cấp **60 GiB dung lượng đĩa/member** cho 3 member để có thêm chỗ cho log/metadata/alarm margin. Đây **không** phải khuyến nghị chung cho mọi hệ thống. Nếu cùng node còn giữ queue khác, retry queue, DLQ, log broker hoặc backup cục bộ, cần cộng tất cả tải và giới hạn theo disk alarm trước khi chốt dung lượng.

### C2. Network và quorum replication

Với 3 replicas, leader truyền dữ liệu tới tối đa 2 follower. Một ước tính sơ bộ về payload nhân bản nội bộ khi mỗi event đi vào queue một lần là:

```text
replication_payload_per_day ≈ R × S × 86.400 × (N − 1)
                            = 100 × 2.048 × 86.400 × 2
                            ≈ 32,96 GiB/ngày
                            ≈ 989 GiB/30 ngày
```

Con số này là **payload replication lý thuyết**, chưa bao gồm protocol overhead, network của client, redelivery, retry, DLQ, recovery catch-up và routing tới nhiều queue. Nó cũng **không có nghĩa tất cả lưu lượng đó đều bị tính phí liên vùng**: hóa đơn phụ thuộc cách đặt nodes, đường đi thực tế và giá của nhà cung cấp. Đặt 3 replicas ở 3 availability zones tăng khả năng chịu lỗi vùng nhưng có thể làm tăng latency và phí liên vùng.

### C3. Ví dụ tính tổng chi phí tháng

Giá dưới đây là **giả định để thực hành tính toán**, không phải báo giá cloud và không khẳng định đã sizing đủ CPU/RAM/IOPS.

| Hạng mục | Giả định đơn giá | Số lượng/công thức | Thành tiền giả định |
| --- | ---: | --- | ---: |
| Compute cho RabbitMQ | 120 USD/node/tháng | 3 node | **360 USD** |
| Storage | 0,10 USD/GiB/tháng | 3 × 60 GiB | **18 USD** |
| Data transfer bị tính phí | 0,02 USD/GiB | Tạm giả định 989 GiB/tháng có tính phí | **19,78 USD** |
| Monitoring/logging | 40 USD/tháng | Dashboard, metric, log | **40 USD** |
| Backup/DR tools | 20 USD/tháng | Definitions, cấu hình, diễn tập/phương tiện lưu trữ | **20 USD** |
| **Tổng ví dụ** | | | **457,78 USD/tháng** |

Chi phí thực tế có thể khác nhiều vì giá compute, storage IOPS, retention, egress, khối lượng retry, replication placement, số queue, hỗ trợ quản trị, labor on-call và khả năng dự phòng. Đặc biệt **backup/DR tools không có nghĩa bản thân quorum queue đã được backup đầy đủ**; phải chứng minh được khả năng khôi phục hoặc phát lại dữ liệu theo cam kết nghiệp vụ.

### C4. Ba phương án để so sánh

| Phương án | An toàn dữ liệu | Bảo mật | Chi phí/tác động vận hành | Đề xuất |
| --- | --- | --- | --- | --- |
| A. Single node, non-durable, auto-ack | Không đạt yêu cầu chống lỗi node và xử lý lại | Thiết kế ban đầu dùng shared admin và plaintext | Chi phí hạ tầng thấp hơn nhưng rủi ro downtime và khắc phục sự cố cao | **NO-GO** cho Billing |
| B. 3-node quorum cho Billing, confirms/outbox/idempotency | Có cơ sở đạt mục tiêu sau khi kiểm thử failover và replay | RBAC, TLS, secrets và audit riêng theo service | Tăng tài nguyên và độ phức tạp giám sát; đo theo công suất thực | **Ưu tiên đem đi kiểm thử nghiệm thu** |
| C. 5-node quorum cho mọi queue | Chịu được thêm lỗi member cho queue có đủ 5 replicas | Không tự tăng bảo mật nếu IAM/TLS yếu | Thêm compute/storage/network; có thể vượt nhu cầu của Notification | Chỉ cân nhắc khi SLO và failure model chứng minh cần |

Không phê duyệt chỉ dựa trên **chi phí cloud hằng tháng**. Khi so sánh phương án, đưa thêm chi phí của mất đơn hàng, thời gian gián đoạn, xử lý sự cố thủ công và yêu cầu nhân lực vận hành. Những chi phí này khó đo chính xác nhưng phải được nêu thành rủi ro và giới hạn của mô hình.

## 7. Phần D — Thu thập bằng chứng vận hành

Khi được cấp quyền đọc trên **staging/lab**, reviewer có thể dùng các lệnh sau để ghi nhận hiện trạng RabbitMQ. Những lệnh này chỉ đọc thông tin, không thay đổi queue hoặc cluster. Đổi vhost `orders` và tên queue theo môi trường thực; không dán credentials vào biên bản.

```bash
# Cluster nodes, running state, alarms
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# Danh sách queue, trạng thái backlog và consumer
rabbitmqctl list_queues -p orders name type durable messages_ready messages_unacknowledged consumers

# Exchange / binding dùng để đối chiếu routing
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders source_name destination_name routing_key

# Quorum membership và leader của queue quan trọng
rabbitmq-queues quorum_status --vhost orders q.billing.orders

# Runtime policies và permissions (chỉ dùng quyền kiểm tra phù hợp)
rabbitmqctl list_policies -p orders
rabbitmqctl list_permissions -p orders
```

Nếu dùng Docker, Kubernetes hoặc broker quản lý, thực hiện các lệnh thông qua cơ chế truy cập được cấp phép của môi trường đó. Quorum status chỉ hữu ích nếu queue thực sự là quorum; lệnh không thành công có thể do quyền, phiên bản, vhost hoặc trạng thái cluster. Không tự đổi cấu hình để “làm cho checklist PASS”.

Ngoài dữ liệu ở CLI, nên thu thập các biểu đồ trong **ít nhất một chu kỳ tải đại diện**:

| Nhóm metric | Quan sát | Ngưỡng/diễn giải cần thiết |
| --- | --- | --- |
| Producer | Publish rate, confirm ACK/NACK, confirm latency p95/p99, unroutable returns | Nhận biết broker không xác nhận, sai routing hoặc độ trễ tăng. |
| Queue | `messages_ready`, `messages_unacknowledged`, total depth, message age | Backlog tăng liên tục, consumer chậm, event có nguy cơ vượt SLA. |
| Consumer | Ack rate, consumer count, redelivery, processing error/latency | Đánh giá throughput thực và duplicate/retry. |
| Quorum/cluster | Leader, số member online, node restarts, replication health | Mất majority và gián đoạn election. |
| Tài nguyên | Memory/disk alarms, CPU, RAM, disk free, IOPS, network | Quyết định ngưỡng scaling và headroom; disk alarms có thể chặn publish. |
| An toàn/bảo mật | Login failed, quyền bị từ chối, thay đổi topology, audit trail | Phát hiện credentials lỗi, thay đổi trái phép, vận hành sai. |
| Kinh tế | Compute hours, disk provisioned, cross-zone transfer, metric/log retention | Đối chiếu công thức chi phí với hóa đơn thực tế. |

Một dashboard hiển thị `queue_depth = 0` **không đủ** để kết luận an toàn dữ liệu: queue có thể không nhận được publish, producer có thể đang lỗi hoặc consumer auto-ack quá sớm. Luôn đối chiếu publish/confirm, routing, consume/ack và trạng thái nghiệp vụ.

## 8. Phần E — Lập risk register và quyết định nghiệm thu

### E1. Cách chấm điểm

Với từng rủi ro, chấm **Impact (I)** và **Likelihood (L)** từ 1 đến 5. Điểm ưu tiên `Risk = I × L` dùng để sắp thứ tự xử lý; đây là công cụ trao đổi trong bài học, **không phải công thức dự đoán xác suất sự cố**.

| Điểm | Impact (mức ảnh hưởng) | Likelihood (mức khả năng) |
| --- | --- | --- |
| 1 | Ảnh hưởng nhỏ, dễ sửa | Hiếm, có bảo vệ/kiểm thử thường xuyên |
| 2 | Chậm trễ nhỏ, ít người dùng | Thỉnh thoảng, ít điều kiện kích hoạt |
| 3 | Vi phạm SLA, cần khắc phục thủ công | Có thể xảy ra khi tải hoặc phụ thuộc lỗi |
| 4 | Mất hoặc xử lý sai nhiều đơn hàng | Đã thấy trong test/lịch sử một số lần |
| 5 | Mất dữ liệu nghiêm trọng, rò rỉ dữ liệu/thu tiền trùng | Lặp lại thường xuyên hoặc dễ kích hoạt |

Quy ước ưu tiên: `1–5 = thấp`, `6–11 = trung bình`, `12–19 = cao`, `20–25 = rất cao`. Rủi ro ảnh hưởng trực tiếp **mất event đã xác nhận, xử lý tài chính trùng, lộ dữ liệu nhạy cảm hoặc thiếu majority mà không có runbook** là **điểm chặn nghiệm thu** dù tổng điểm checklist trông tốt.

### E2. Risk register mẫu (tình huống giả định)

| ID | Phát hiện và bằng chứng | I | L | Điểm | Phương án sửa | Owner | Điều kiện đóng |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| R-01 | Order Service commit DB rồi publish không có outbox; crash có thể mất event | 5 | 4 | **20** | Transactional outbox + publisher confirm | Order Team | D-01 và D-02 PASS |
| R-02 | Billing consumer `autoAck=true`; crash mất cơ hội xử lý lại | 5 | 4 | **20** | Manual ack sau transaction + idempotency | Billing Team | D-06 PASS, không có double charge |
| R-03 | Broker một node, queue non-durable | 5 | 3 | **15** | 3-node quorum, durable topology, reconnect strategy | Platform Team | D-04/D-05 PASS và RTO được đo |
| R-04 | Shared admin password, AMQP plaintext | 5 | 4 | **20** | User riêng, RBAC, TLS, secret rotation | Security/Platform | B3 PASS, chứng cứ TLS và IAM |
| R-05 | Retry vô hạn không backoff, chưa có DLQ | 4 | 4 | **16** | Bounded retry/backoff/DLQ + alert | Billing Team | D-07 PASS |
| R-06 | Chưa tính backlog 24h, ước lượng disk chỉ theo bình quân | 4 | 3 | **12** | Sizing, cảnh báo, load test + thử drain | SRE/Platform | D-08 PASS, lưu đồ thị và dự báo |

**Bài tập E2:** cập nhật các điểm `I` và `L` theo **bằng chứng thực tế** của môi trường bạn khảo sát. Ví dụ, nếu hệ thống có idempotency ở database đã kiểm chứng, `R-02` sẽ có điểm residual risk thấp hơn; vẫn cần kiểm tra `autoAck` và chính sách requeue. Thêm ít nhất một rủi ro của **management API** và một rủi ro của **dead-lettering**.

### E3. Phiếu quyết định kiến trúc

Sao chép mẫu sau vào biên bản review. Mỗi kết luận cần một liên kết tới log, ảnh dashboard, cấu hình được review hoặc báo cáo thử nghiệm; không chỉ ghi “đã kiểm tra”.

```text
DESIGN REVIEW — RabbitMQ / Order Events
Ngay review: ______________    RabbitMQ version: __________
Reviewer: _________________   Team owners: ______________
Topology: vhost / exchange / queue / membership: __________

DATA SAFETY
[ ] Transactional outbox + confirm + return paths reviewed
[ ] Queue durability / quorum membership / leader verified
[ ] Consumer manual ack + idempotency verified by crash test
[ ] Retry/backoff/DLQ/redrive and recovery evidence attached

SECURITY
[ ] Per-service identity, vhost, RBAC confirmed
[ ] TLS and network exposure checked on every relevant path
[ ] Secrets rotation, audit, management permissions reviewed
[ ] Payload / DLQ data minimization and retention reviewed

OPERATIONS & COST
[ ] 24h backlog + headroom estimate documented
[ ] Drain-time/load test proves business SLO feasible
[ ] Cluster alarms, queue metrics and actionable alerts configured
[ ] Monthly compute/storage/network/monitoring estimate reviewed
[ ] Failure and recovery runbook exercised

BLOCKING RISKS / EVIDENCE:
- ID: ______  Owner: ______  Deadline: ______  Evidence: ______
- ID: ______  Owner: ______  Deadline: ______  Evidence: ______

DECISION: [ ] GO  [ ] GO WITH CONDITIONS  [ ] NO-GO
Rationale: ____________________________________________
Residual risks accepted by: ___________________________
Re-review date: _______________________________________
```

**Quy tắc ra quyết định:**

- **GO:** tất cả yêu cầu bắt buộc đã được chứng minh bằng cấu hình, code và test; các rủi ro còn lại đã được owner chấp nhận ở mức phù hợp.
- **GO WITH CONDITIONS:** không còn rủi ro chặn nghiệp vụ/bảo mật, nhưng có hạng mục vận hành hoặc đo đạc còn hạn xử lý và có cơ chế theo dõi rõ ràng.
- **NO-GO:** còn thiếu bằng chứng hoặc kiểm soát cho một điểm chặn như mất event khi DB commit, thu tiền trùng, lộ quyền quản trị, không có quorum phù hợp hoặc không đáp ứng khả năng phục hồi.

Trong **thiết kế ban đầu của tình huống**, kết luận hợp lý là **NO-GO** vì có nhiều rủi ro chặn: không có outbox, queue không bền vững, auto-ack, shared admin và kết nối không TLS. Với phương án B, quyết định chỉ có thể đổi thành GO sau khi **D-01 đến D-08**, các phép thử quyền ở B3 và kiểm thử throughput/backlog cung cấp bằng chứng đạt SLO.

## 9. Bài thực hành nộp kết quả

Hãy tự đóng vai hội đồng review trong một buổi thảo luận 45–90 phút. Đầu vào là tình huống ở Mục 2; nếu có staging thật, thay các giả định bằng dữ liệu đo được. Kết quả nộp gồm:

1. **Sơ đồ đề xuất**: node, vhost, exchange, binding, queue types, số member, consumer, retry và DLQ; ghi rõ nơi đặt transactional outbox và idempotency.
2. **Bảng an toàn dữ liệu**: ít nhất 6 failure paths ở A1, kết quả test D-01 đến D-08 hoặc lý do vì sao chưa thực hiện.
3. **Bảng bảo mật**: tài khoản/vhost/quyền, các luồng TLS, quản lý secrets, ba phép thử truy cập không hợp lệ.
4. **Bảng chi phí**: công thức backlog, dung lượng cho từng node, tốc độ drain cần thiết và bảng USD/tháng với giả định rõ ràng.
5. **Risk register và decision**: tối thiểu 8 rủi ro, điểm Impact/Likelihood, owner, mitigation, bằng chứng và kết luận nghiệm thu.

### Thang đánh giá gợi ý (100 điểm)

| Nhóm | Điểm | Đạt mức đầy đủ khi |
| --- | ---: | --- |
| An toàn dữ liệu | **45** | Phân biệt confirm/ack/business commit; outbox + idempotency; queue/quorum; retry/DLQ; test failover và duplicate. |
| Bảo mật | **25** | Threat model, tài khoản/vhost/RBAC, TLS, secrets, quản trị và kiểm thử quyền. |
| Tài nguyên và chi phí | **20** | Công thức đúng, đơn vị nhất quán, tính backlog/replication/drain, giải thích chi phí và headroom. |
| Bằng chứng và quyết định | **10** | Risk register rõ owner, log/metric/test, quyết định GO/NO-GO có cơ sở. |

Điểm số hỗ trợ đánh giá chất lượng bài làm; nó **không thay thế điều kiện chặn** khi triển khai thật. Một bài đạt 90/100 nhưng bỏ qua nguy cơ thu tiền lặp hoặc lộ quyền quản trị vẫn chưa đủ điều kiện đưa vào production.

## 10. Câu hỏi thảo luận và mở rộng

1. Vì sao `publisher confirm = ACK` không có nghĩa `Billing` đã ghi hóa đơn? Còn thiếu tín hiệu nào để xác nhận nghiệp vụ đã hoàn thành?
2. Nếu producer bị timeout sau publish, nó có thể retry an toàn ra sao? Vì sao phải giữ nguyên `eventId` và consumer phải có unique constraint?
3. Quorum queue 3 member có thể hoạt động khi 1 node dừng, vậy vì sao vẫn phải thiết kế khả năng reconnect của Java/Spring AMQP client?
4. Khi một số queue quan trọng dùng quorum còn các queue khác dùng phương án rẻ hơn, cần những tiêu chí nào để phân loại?
5. Nếu dữ liệu nhạy cảm xuất hiện trong DLQ, quy trình giữ lại/replay/xóa nên khác message thông thường thế nào?
6. Nếu DB xử lý tối đa 400 event/giây nhưng muốn drain 24h backlog trong 1 giờ, bài toán còn lại nằm ở broker hay ở kiến trúc xử lý của consumer?
7. Có nên tăng `prefetch` và số consumer vô hạn để thoát backlog nhanh hơn không? Hãy phân tích DB contention, memory, ordering và redelivery.
8. Tại sao sao chép quorum không thể thay thế backup, audit và kế hoạch phát lại sự kiện sau thao tác xóa nhầm?
9. Khi giá mạng liên availability zones tăng, có thể gộp 3 nodes vào cùng một zone để tiết kiệm không? Hãy trình bày đánh đổi với khả năng chịu lỗi của SLO.
10. Khi nào cần cân nhắc hệ thống streaming/event log khác RabbitMQ, thay vì mở rộng quorum queue để giữ backlog rất dài? Nêu yêu cầu đọc lại lịch sử và mô hình consumer của hệ thống.

## 11. Tài liệu tham khảo để đối chiếu khi triển khai

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): phạm vi cam kết, manual acknowledgements và redelivery.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority, replication, leader election, delivery limit và dead-lettering.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher/consumer failure, message durability và recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, dead-letter routing và chính sách cấu hình.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts và quyền configure/write/read.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS, certificates và xác thực kênh truyền.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics, alarms, thông lượng và health checks.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): cấu hình và điều kiện vận hành cần xác minh.

**Kết quả mong đợi sau bài học:** người học không chỉ nêu “dùng quorum queue là an toàn”, mà phải chứng minh được đường đi của một event từ giao dịch Order tới kết quả Billing, quyền truy cập của từng service, giới hạn xử lý khi sự cố và mức tài nguyên/chi phí mà thiết kế buộc phải trả.
