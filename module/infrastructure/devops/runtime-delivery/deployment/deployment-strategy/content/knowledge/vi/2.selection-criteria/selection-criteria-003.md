# Phân loại ứng dụng không trạng thái, có trạng thái và tác vụ nền

> **Chương:** Tiêu chí lựa chọn  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — lựa chọn giữa Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên, rủi ro; thực hành chuyển lưu lượng, health check, quan sát bản phát hành, tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **ứng dụng không trạng thái (stateless)**, **ứng dụng có trạng thái (stateful)** và **tác vụ nền (background workload)** dựa trên nơi lưu trạng thái, vòng đời xử lý và điều kiện dừng an toàn.
2. Nhận biết rằng **stateless/stateful** mô tả cách quản lý trạng thái, còn **chạy nền** mô tả cách nhận và xử lý công việc: một worker nền vẫn có thể có trạng thái.
3. Xác định hệ quả của từng loại workload đối với các chiến lược **Recreate, Rolling Update, Blue-Green, Canary**.
4. Đặt câu hỏi đúng về downtime, số replica, lưu trữ, hàng đợi, tương thích dữ liệu, sức khỏe ứng dụng và khả năng rollback.
5. Lập kế hoạch triển khai thực tế trên Kubernetes với các biện pháp hạn chế mất dữ liệu, xử lý trùng và gián đoạn dịch vụ.

## 1. Vì sao phải phân loại workload trước khi chọn chiến lược?

Giả sử nhóm vận hành cần phát hành phiên bản mới cho ba thành phần của một hệ thống đặt hàng:

- **API giỏ hàng** chạy nhiều replica, lưu đơn hàng trong PostgreSQL và phiên đăng nhập trong Redis.
- **Cụm PostgreSQL** giữ dữ liệu giao dịch trên ổ đĩa bền vững.
- **Worker gửi email xác nhận** đọc thông điệp từ hàng đợi và xử lý trong nhiều giây.

Thay toàn bộ Pod của ba thành phần bằng cùng một lệnh cập nhật có thể tạo ra ba vấn đề khác nhau: API trả lỗi khi chuyển lưu lượng, cơ sở dữ liệu mất khả năng ghi hoặc worker bỏ dở một thông điệp rồi xử lý lại. Ngược lại, chọn chiến lược từ tên công nghệ như “đều là container” cũng không phản ánh ràng buộc của chúng.

**Đơn vị cần phân loại là từng workload/deployment unit, không phải toàn bộ sản phẩm.** Một sản phẩm thường chứa cả API stateless, cơ sở dữ liệu stateful và công việc chạy nền. Cũng cần phân biệt **trạng thái của tiến trình** với **trạng thái của toàn hệ thống**: API có thể không lưu dữ liệu bền vững trong Pod nhưng vẫn phụ thuộc cơ sở dữ liệu có trạng thái.

Sơ đồ luồng dữ liệu điển hình:

```mermaid
flowchart LR
    U[Người dùng] --> I[Ingress / Load Balancer]
    I --> A[API replica A]
    I --> B[API replica B]
    A --> DB[(Database / PVC)]
    B --> DB
    A --> Q[(Hàng đợi)]
    B --> Q
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    W1 --> E[Email provider]
    W2 --> E
```

Ở sơ đồ này, **API** có thể triển khai kiểu Rolling Update hoặc Canary nếu phiên bản cũ/mới cùng truy cập được dữ liệu; **database** đòi hỏi kế hoạch riêng cho lưu trữ, replication và schema; **worker** cần bảo đảm thông điệp đang xử lý được hoàn tất hoặc khôi phục.

## 2. Ba nhóm workload và dấu hiệu nhận biết

### 2.1. Ứng dụng không trạng thái (stateless)

Một instance **stateless** có thể bị thay thế mà không làm mất trạng thái cần thiết để tiếp tục phục vụ yêu cầu sau đó. Trạng thái bền vững — nếu có — nằm ở dịch vụ ngoài như database, object storage, cache phân tán hay session store. Các replica đủ tương đương để load balancer chuyển một request mới sang replica khác.

**Ví dụ:** frontend tĩnh, HTTP API lưu dữ liệu vào PostgreSQL, gateway có cấu hình tập trung, dịch vụ đọc dữ liệu từ nguồn ngoài. API “stateless” vẫn có thể giữ biến tạm hoặc cache trong RAM; điều kiện quan trọng là mất RAM của một Pod **không làm hỏng nghiệp vụ hoặc mất dữ liệu không thể khôi phục**.

**Điểm cần kiểm tra:**

- Request mới có thể đến bất cứ replica nào hay phải đi đúng Pod cũ (sticky session)?
- Token/session, tệp upload tạm, giao dịch đang mở, bộ đếm hoặc khóa có bị lưu độc quyền trong RAM/ổ đĩa của Pod?
- Kết nối dài (WebSocket, streaming, gRPC stream) có cơ chế reconnect hoặc drain an toàn không?
- Khi Pod nhận `SIGTERM`, nó có dừng nhận việc mới và hoàn tất request đang xử lý trong thời gian cho phép không?
- Mọi replica cũ và mới có dùng chung API, cache và schema dữ liệu tương thích không?

**Hệ quả triển khai:** stateless thường là nhóm dễ dùng Rolling Update, Blue-Green và Canary nhất, nhưng **stateless không đồng nghĩa chắc chắn zero downtime**. Muốn không gián đoạn còn cần đủ replica, capacity, readiness probe, timeout, graceful shutdown và cách định tuyến chính xác.

### 2.2. Ứng dụng có trạng thái (stateful)

Một instance **stateful** phải bảo toàn một hoặc nhiều yếu tố giữa các lần khởi động: dữ liệu bền vững, danh tính/địa chỉ ổn định, thứ tự khởi động, trạng thái replication, vị trí phân vùng hoặc quyền leader. Việc thay Pod sai thứ tự hoặc gắn nhầm volume có thể gây lỗi dữ liệu, mất quorum hay split-brain.

**Ví dụ:** PostgreSQL/MySQL, Kafka broker, Elasticsearch/OpenSearch data node, Redis có bật persistence, hệ thống lưu file cục bộ, dịch vụ gắn ổ lưu trữ riêng theo instance.

**Điểm cần kiểm tra:**

- Dữ liệu đang nằm trong PVC/volume nào? Có backup và quy trình khôi phục đã thử nghiệm chưa?
- Các replica là bản sao **thay thế lẫn nhau** hay mỗi replica giữ **dữ liệu/phân vùng riêng**?
- Hệ thống có leader, quorum, replication lag, thứ tự nâng cấp và quy tắc version skew không?
- Thay một node có làm mất quorum hoặc làm gián đoạn ghi không? Một replica duy nhất có chấp nhận downtime không?
- Bản mới có thay đổi định dạng dữ liệu trên đĩa, log, protocol hoặc schema theo cách bản cũ không đọc được không?

**Hệ quả triển khai:** không được suy từ việc có nhiều replica rằng có thể tăng/giảm Pod như API. Stateful thường cần **rollout tuần tự theo tài liệu của hệ quản trị**, theo dõi replication và khả năng failover. Trên Kubernetes, `StatefulSet` thường hữu ích vì cung cấp danh tính Pod ổn định và hỗ trợ mẫu PVC theo Pod; bản thân StatefulSet **không** cung cấp backup, replication, quorum hay migration an toàn.

### 2.3. Tác vụ nền (background workload)

Tác vụ nền **không nhất thiết nhận request trực tiếp từ người dùng**. Nó nhận việc từ queue, scheduler, sự kiện, luồng dữ liệu hoặc thực hiện một job hữu hạn. Vì thế cần phân loại **thêm một chiều**: worker/job đó có trạng thái khôi phục được hay không.

Các dạng phổ biến:

- **Queue worker:** lấy thông điệp, tính toán và ACK sau khi xử lý; ví dụ gửi email, tạo hóa đơn, xử lý ảnh.
- **Scheduled job:** chạy định kỳ; ví dụ tổng hợp báo cáo hằng đêm, dọn dữ liệu cũ.
- **Batch/one-off job:** chạy đến khi hoàn tất rồi dừng; ví dụ backfill dữ liệu, nhập dữ liệu lớn.
- **Stream consumer:** xử lý luồng liên tục, duy trì checkpoint/offset, đôi khi gắn với partition cụ thể.

**Điểm cần kiểm tra:**

- Sau khi tiến trình chết giữa chừng, công việc còn trong queue hay bị mất?
- Hệ thống có thể **giao lại một thông điệp** không? Thao tác có **idempotent** để tránh ghi tiền/gửi email hai lần không?
- Worker có ACK trước hay sau khi commit tác dụng phụ? Có dead-letter queue và retry/backoff không?
- Job dài bao lâu, cần checkpoint hay có thể chạy lại từ đầu?
- Khi deploy hai phiên bản đồng thời, chúng có thể cùng lấy và xử lý việc không? Payload/offset/khóa có tương thích không?
- Với CronJob, chạy chồng lịch có được phép không?

**Hệ quả triển khai:** thay Pod worker không làm mất traffic HTTP nhưng vẫn có thể làm mất việc, xử lý trùng hoặc trì hoãn backlog. Cần **graceful drain**, cơ chế retry và idempotency. Kubernetes `Deployment` phù hợp worker chạy liên tục; `Job` dành cho việc chạy đến hoàn thành; `CronJob` lập lịch tạo Job. Cách đóng gói không tự bảo đảm ngữ nghĩa xử lý “exactly once”.

### 2.4. Bảng so sánh theo hành vi

| Câu hỏi | Stateless service | Stateful service | Background worker / job |
|---|---|---|---|
| Đầu vào chính | Request qua HTTP/gRPC, traffic từ load balancer | Kết nối đọc/ghi, replication, thông điệp nội bộ | Queue, event, lịch hoặc batch |
| Trạng thái cần giữ | Chủ yếu ở dịch vụ ngoài; instance thay thế được | Dữ liệu/identity/quorum/checkpoint gắn với node hoặc cụm | Công việc đang chạy, ACK, offset, checkpoint; có thể stateless hoặc stateful |
| Khi một Pod mất | Request đang chạy có thể đứt; request mới chuyển Pod khác nếu cấu hình đúng | Có thể mất leader, quorum hoặc cần gắn lại volume/đồng bộ | Việc dở dang phải retry, resume hoặc được xử lý an toàn |
| Điều kiện triển khai an toàn | Readiness, drain, capacity, tương thích với dependencies | Backup, replication, thứ tự nâng cấp, failover, tương thích dữ liệu | Stop fetching, finish/ACK, retry, idempotency, xử lý backlog |
| Kubernetes thường gặp | `Deployment` + `Service` | `StatefulSet` + PVC/Operator; đôi khi dịch vụ managed | `Deployment` cho consumer, `Job` / `CronJob` cho việc hữu hạn |
| Tín hiệu quan sát quan trọng | 5xx, latency, request success, Pod Ready | Read/write availability, replication lag, quorum, integrity | Queue depth, oldest message age, retries, duplicate effects, job failures |

**Chú ý:** cột “background” mô tả **kiểu thực thi**, khác trục với hai cột đầu. Ví dụ một Kafka consumer có thể là background **và** stateful vì nó cần giữ offset/partition assignment; một worker gửi email có thể là background **và** gần như stateless nếu queue giữ trạng thái còn ACK được quản lý đúng.

## 3. Quy trình phân loại một workload

Phân loại bắt đầu từ **hành vi khi thay instance**, không từ tên ngôn ngữ hoặc hình thức container:

1. **Vẽ đường đi của dữ liệu:** ai gọi thành phần này; yêu cầu, thông điệp và kết quả đi đâu?
2. **Tắt giả định một instance:** trạng thái nào mất, yêu cầu nào lỗi, có cách khôi phục nào?
3. **Xác định cơ chế thay thế:** request mới chuyển instance khác, node khác tiếp quản replica, hay message được phát lại?
4. **Xác định tương thích lúc chạy song song:** hai phiên bản có cùng đọc/ghi schema, payload, protocol và định dạng lưu trữ không?
5. **Ghi nhận thời gian dừng tối đa và độ an toàn:** request/job dài bao lâu; giới hạn downtime, backlog, RTO/RPO và tài nguyên là bao nhiêu?

```mermaid
flowchart TD
    S[Bắt đầu với một workload] --> A{Nhận và phục vụ request trực tiếp?}
    A -->|Có| B{Pod khác thay thế được mà không mất state thiết yếu?}
    B -->|Có| C[Stateless service]
    B -->|Không| D[Stateful service]
    A -->|Không / chủ yếu nhận việc| E{Nhận việc qua queue, lịch, event hoặc batch?}
    E -->|Có| F[Background workload]
    E -->|Không| G[Kiểm tra lại topology và hành vi]
    F --> H{Có dữ liệu, offset hoặc identity bắt buộc gắn với instance?}
    H -->|Có| I[Background + stateful]
    H -->|Không; trạng thái ngoài có thể khôi phục| J[Background + stateless]
```

**Ví dụ phân loại:**

| Thành phần | Phân loại đúng hơn | Lý do cần quan tâm khi phát hành |
|---|---|---|
| REST API nhiều replica, session trong Redis | Stateless service | Có thể chuyển request nhưng phải tương thích session/schema |
| API lưu tệp upload chưa xử lý vào `/tmp` trong Pod | Chưa đủ điều kiện stateless an toàn | Pod mới có thể không nhìn thấy tệp; cần chuyển sang object storage hoặc quy trình resume |
| WebSocket gateway giữ kết nối đang mở trong RAM | Stateless đối với dữ liệu bền vững, **có trạng thái kết nối** | Drain/reconnect hoặc affinity có thể cần thiết |
| PostgreSQL primary và standby | Stateful service | Quorum/failover, replication, PVC và data compatibility |
| Worker lấy đơn hàng từ queue rồi gửi email | Background, thường stateless khi queue bền vững | ACK, retry, idempotency, graceful shutdown |
| Kafka consumer lưu offset và xử lý theo partition | Background + có trạng thái tiến độ xử lý | Rebalance, commit offset, replay và tương thích sự kiện |
| CronJob chạy báo cáo ngày | Background job | Chạy chồng, chạy lại, giới hạn lịch và tính duy nhất kết quả |
| Job thay đổi schema dữ liệu | Background job **có tác động lên state chung** | Phải có thứ tự triển khai, migration và rollback riêng |

## 4. Ghép loại workload với chiến lược triển khai

### 4.1. Bốn chiến lược cần phân biệt

- **Recreate:** dừng phiên bản cũ rồi tạo phiên bản mới. Có khoảng trống phục vụ nếu không có đường thay thế; ít tốn capacity chạy đồng thời, tránh hai phiên bản ứng dụng cùng hoạt động.
- **Rolling Update:** thay dần một phần replica. Cũ và mới cùng chạy tạm thời; mức gián đoạn phụ thuộc health, capacity, số replica và giới hạn `maxSurge`/`maxUnavailable`.
- **Blue-Green:** chuẩn bị môi trường mới (“green”) song song với môi trường đang phục vụ (“blue”), kiểm tra rồi chuyển traffic hoặc điểm truy cập. Có thể chuyển lại nhanh **khi** dữ liệu, kết nối và hợp đồng tương thích; thường cần nhiều tài nguyên hơn.
- **Canary:** cho một tỷ lệ nhỏ request, người dùng hoặc công việc chạy bản mới, quan sát rồi tăng dần. Cần đo lường tốt và cơ chế điều hướng/giảm tải có kiểm soát; thêm độ phức tạp và giai đoạn nhiều phiên bản cùng tồn tại.

### 4.2. Ma trận định hướng

| Loại workload | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| **Stateless API** | Phù hợp khi downtime chấp nhận được hoặc không thể chạy chồng | **Lựa chọn mặc định thường hợp lý** nếu có nhiều replica, capacity và readiness tốt | Phù hợp khi cần kiểm thử môi trường đầy đủ và cắt chuyển có kiểm soát; tốn tài nguyên | Phù hợp với thay đổi rủi ro, có metrics và traffic router |
| **Stateful database/service** | Có thể cần cho nâng cấp không hỗ trợ chạy chồng; phải dự trù downtime, backup | **Chỉ khi sản phẩm hỗ trợ** nâng cấp từng node và giữ quorum, volume, version compatibility | Nhân đôi dữ liệu/đồng bộ phức tạp; không được vô ý tạo hai nguồn ghi | Trên **tập khách hàng/read path** hoặc replica hỗ trợ; không tùy tiện canary một phần node ghi |
| **Queue worker liên tục** | Có thể tạo khoảng trống xử lý, queue phải giữ việc | Thường phù hợp với drain và retry; kiểm tra xử lý trùng | Phải ngăn hai tập consumer gây tác dụng phụ không mong muốn | Có thể canary nhóm worker/partition/queue riêng, nhưng % Pod **không mặc nhiên bằng % công việc** |
| **Job/CronJob** | Chạy job mới theo lịch/kế hoạch; tránh hủy job cũ giữa chừng | Không áp dụng cơ học như web Deployment; cần tạo Job version mới | Chạy thử với dữ liệu/đầu ra cô lập | Chạy thử trên subset dữ liệu/sự kiện có kiểm soát, có cơ chế đối soát |

Ma trận này là **điểm khởi đầu**. Quyết định cuối cùng còn phụ thuộc RTO/RPO, hợp đồng dữ liệu, khả năng chạy cùng lúc, quan sát được lỗi và ngân sách tài nguyên.

### 4.3. Những lựa chọn dễ nhầm

**Một Pod stateless:** Rolling Update không tự biến thành không downtime. Nếu cụm không còn capacity để tạo Pod mới trước khi gỡ Pod cũ, rollout có thể bị kẹt hoặc gây gián đoạn; readiness sai còn làm Pod nhận traffic quá sớm.

**Ba Pod database:** tăng số replica không bảo đảm thay thế độc lập. Replication/quorum và role của từng Pod mới là yếu tố quyết định.

**Hai Pod worker:** có thể cùng kéo job và hoàn tất theo tốc độ khác nhau; thêm Pod không phải là canary cố định 50% thông điệp. Nếu muốn kiểm tra 5% dữ liệu, phải có cách phân luồng dữ liệu/sự kiện phù hợp.

**Blue-Green với database chung:** cắt traffic API nhanh không có nghĩa rollback dữ liệu nhanh. Nếu green ghi dữ liệu dưới định dạng blue không hiểu, đổi lại route chưa đủ để khôi phục.

## 5. Các tiêu chí kỹ thuật phải khóa trước khi triển khai

### 5.1. Downtime, năng lực phục vụ và mức rủi ro

Nên ghi bằng chỉ tiêu đo được thay vì nói chung “không được downtime”:

| Tiêu chí | Câu hỏi kiểm tra | Ảnh hưởng đến chiến lược |
|---|---|---|
| Downtime/SLO | Cho phép bao nhiêu request lỗi hoặc phút gián đoạn? | Recreate có thể không phù hợp với đường phục vụ nghiêm ngặt |
| Replica & capacity | Có đủ CPU/RAM/quota cho Pod chạy đồng thời? | Rolling cần tài nguyên surge; Blue-Green gần như nhân đôi phần ứng dụng |
| Thời gian xử lý | Request/Job dài nhất bao lâu? | Xác định drain và `terminationGracePeriodSeconds` |
| Bán kính ảnh hưởng | Lỗi bản mới được phép ảnh hưởng bao nhiêu người dùng/job? | Canary giúp giới hạn phơi nhiễm nếu định tuyến chính xác |
| Quan sát | Có đủ error rate, latency, saturation, queue lag, kiểm thử nghiệp vụ? | Không nên mở rộng Canary khi không thể phát hiện lỗi |
| Tương thích | Cũ/mới có cùng dùng dữ liệu, API, message schema? | Rolling/Blue-Green/Canary thường cần giai đoạn chạy song song |
| Khôi phục | Rollback image đã thử? Dữ liệu có giữ được khả năng đọc ngược? | Rollback code dễ hơn rollback schema hoặc sự kiện đã phát |

**Tài nguyên phải tính trên đỉnh rollout**, không chỉ lúc ổn định: một Deployment có `replicas: 3` và `maxSurge: 1` có thể cần sức chứa cho **4 Pod** trong quá trình thay thế. Với Blue-Green, tính capacity cho cả hai màu và các dependency liên quan.

### 5.2. Health check không giống kiểm thử nghiệp vụ

Với Kubernetes:

- **`startupProbe`:** cho ứng dụng khởi động chậm đủ thời gian trước khi áp dụng các kiểm tra khác.
- **`readinessProbe`:** xác định Pod có nên nhận traffic qua Service hay không; phải phản ánh mức sẵn sàng phục vụ.
- **`livenessProbe`:** phát hiện tiến trình kẹt không thể phục hồi, để Kubernetes khởi động lại. Không nên cho liveness phụ thuộc máy móc vào một hệ thống ngoài đang lỗi tạm thời vì dễ tạo vòng restart hàng loạt.

Probe qua HTTP thành công chỉ là **một tín hiệu**. Trong rollout còn phải theo dõi hành trình người dùng, tỷ lệ lỗi, độ trễ p95/p99, truy vấn database, queue lag, retry và các sự kiện Kubernetes. Hãy thiết kế cửa sổ quan sát đủ dài để lỗi phát sinh dưới tải thực xuất hiện.

### 5.3. Tương thích dữ liệu khi nhiều version cùng hoạt động

Chiến lược Rolling/Canary/Blue-Green thường có **khoảng thời gian phiên bản cũ và mới tồn tại đồng thời**. Khi đó cần kiểm tra cả:

- **Backward compatibility:** phiên bản mới đọc được dữ liệu/message do bản cũ tạo.
- **Forward compatibility:** bản cũ còn đọc được dữ liệu/message do bản mới tạo, ít nhất trong khoảng rollout và rollback dự kiến.
- **API/protocol compatibility:** contract từ client, worker, producer/consumer, DB driver và cache key không bị phá vỡ.

Một mẫu migration an toàn thường dùng **expand → migrate → contract**:

1. **Expand:** bổ sung schema mới theo cách bản cũ vẫn chạy được, ví dụ thêm cột nullable hoặc bảng mới; tránh xóa/đổi nghĩa cột đang được dùng.
2. **Deploy compatible code:** bản mới hỗ trợ đọc dữ liệu cũ và dữ liệu mới; nếu dual-write, cần thiết kế xử lý lỗi và đối soát rõ ràng.
3. **Backfill/verify:** chuyển dữ liệu theo lô, giám sát chênh lệch và xác minh integrity.
4. **Switch:** chuyển luồng đọc/ghi theo kế hoạch, theo dõi cả hai loại version.
5. **Contract:** chỉ loại bỏ schema/hành vi cũ sau khi không còn consumer phụ thuộc và qua cửa sổ rollback đã định.

Nếu bản mới ghi định dạng mà bản cũ không hiểu, **rollback ứng dụng có thể không an toàn** dù `kubectl rollout undo` thành công. Cần phương án dữ liệu riêng (backup/PITR/restore, chuyển đổi ngược hoặc forward fix) đã được xem xét trước phát hành.

## 6. Ví dụ thực hành trên Kubernetes

Các ví dụ sau minh họa nguyên tắc. Thay tên image, resource, probe, quota và cấu hình bằng giá trị thực của hệ thống trước khi sử dụng.

### 6.1. Stateless API: rolling an toàn cần readiness và capacity

Ví dụ Deployment ba replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  progressDeadlineSeconds: 300
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example.registry/orders-api:v2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
```

**Diễn giải:** `maxSurge: 1` cho phép tạo thêm một Pod; `maxUnavailable: 0` yêu cầu giữ số replica available theo điều kiện rollout; readiness không đưa Pod mới vào Service trước khi sẵn sàng. Đây là **điều kiện cần**, chưa phải bảo chứng tuyệt đối về zero downtime: ứng dụng còn phải xử lý SIGTERM, request đang chạy, kết nối dài, load balancer, thời gian propagation và tài nguyên thực.

Các lệnh quan sát mẫu:

```bash
kubectl apply -f orders-api.yaml
kubectl rollout status deployment/orders-api --timeout=5m
kubectl get deployment orders-api
kubectl get pods -l app=orders-api -o wide
kubectl describe deployment orders-api
```

Trong môi trường đã kiểm thử tương thích dữ liệu, có thể quay lại revision Deployment trước:

```bash
kubectl rollout history deployment/orders-api
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api --timeout=5m
```

**Lưu ý:** `rollout undo` thay revision Deployment; nó không hoàn tác dữ liệu đã ghi hoặc tác dụng phụ của phiên bản mới.

### 6.2. Stateful: nâng cấp từng node phải dựa trên tính chất cụm

Kubernetes `StatefulSet` thường có các thành phần như:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: example-db
spec:
  serviceName: example-db-headless
  replicas: 3
  selector:
    matchLabels:
      app: example-db
  updateStrategy:
    type: RollingUpdate
  template:
    metadata:
      labels:
        app: example-db
    spec:
      containers:
        - name: db
          image: example.registry/example-db:v2
          volumeMounts:
            - name: data
              mountPath: /var/lib/example-db
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 10Gi
```

Đây **chỉ là cấu trúc minh họa**, không phải manifest PostgreSQL/Kafka sẵn sàng production: chưa có Service headless, cấu hình replication, secrets, bảo mật, backup, leader election hay health check theo sản phẩm. Không tự áp dụng manifest này vào database thật.

Quy trình chọn strategy cho stateful nên dựa trên thông tin từ hệ quản trị:

1. Kiểm tra backup và khôi phục thử, tình trạng replica/leader/quorum, disk, replication lag.
2. Xác nhận lộ trình version upgrade và quy tắc tương thích protocol/data format.
3. Chọn thứ tự nâng cấp node, quy tắc failover và thời điểm dừng ghi nếu cần.
4. Theo dõi read/write availability, lag, catch-up, failover và dữ liệu sau từng bước.
5. Chỉ nâng cấp node tiếp theo khi cụm ổn định; chuẩn bị phục hồi dữ liệu nếu bản mới thay đổi định dạng bất tương thích.

```bash
kubectl get statefulset example-db
kubectl get pods -l app=example-db -o wide
kubectl get pvc
kubectl rollout status statefulset/example-db --timeout=10m
```

**Không kết luận** “StatefulSet RollingUpdate = nâng cấp database không downtime”. Kubernetes quản lý Pod; ứng dụng/operator mới biết khi nào có thể chuyển leader, bảo toàn quorum và khôi phục dữ liệu.

### 6.3. Worker nhận queue: drain và idempotency

Giả sử worker xử lý `order.created`:

```text
receive(message)
  -> kiểm tra idempotency_key đã hoàn tất hay chưa
  -> thực thi tác dụng phụ theo cơ chế chống trùng phù hợp
  -> ghi nhận kết quả bền vững
  -> ACK thông điệp

khi nhận SIGTERM
  -> dừng nhận thông điệp mới
  -> hoàn tất hoặc chuyển giao an toàn việc đang xử lý
  -> ACK chỉ với việc đã hoàn tất
  -> thoát trước khi hết grace period nếu có thể
```

Nếu worker ACK **trước** khi lưu kết quả, crash có thể làm mất việc. Nếu ACK **sau**, crash giữa lúc đã gửi email/ghi tiền nhưng chưa ACK có thể khiến queue giao lại; vì vậy phải thiết kế idempotency bằng **khóa nghiệp vụ duy nhất**, transaction/outbox hoặc khả năng đối soát ở hệ thống đích. Không giả định queue cung cấp exactly-once end-to-end.

Ví dụ cấu hình phần Pod cho worker chạy liên tục:

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: example.registry/email-worker:v2
          # Ứng dụng tự bắt SIGTERM, ngừng lấy việc mới,
          # hoàn tất hoặc checkpoint việc đang chạy.
```

Giới hạn 120 giây chỉ hợp lý nếu thời gian xử lý tối đa và hành vi shutdown đã được đo. Với job kéo dài hàng giờ, cần **checkpoint/resume hoặc cơ chế retry bền vững**, không chỉ tăng thời gian chờ. Khi Rolling hay Canary worker, theo dõi queue depth, tuổi thông điệp lâu nhất, lỗi retry, dead-letter và tác dụng phụ trùng.

### 6.4. Job và CronJob: bảo đảm tính hữu hạn và chống chồng lịch

Với một tác vụ tổng hợp chạy mỗi đêm, `CronJob` có thể dùng:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example.registry/report-job:v2
```

`concurrencyPolicy: Forbid` tránh việc hai Job từ **cùng CronJob** chạy đồng thời khi lần trước chưa kết thúc; có thể bỏ qua một lần chạy nếu lịch mới đến lúc Job cũ vẫn hoạt động. Nó **không** bảo đảm toàn hệ thống chỉ xử lý nghiệp vụ một lần: scheduler, retry hoặc các nguồn phát việc khác vẫn đòi hỏi idempotency và kiểm soát kết quả. Nếu muốn canary một batch, nên chia tập dữ liệu đầu vào hoặc chạy dry-run/đối soát với đầu ra cô lập, thay vì đổi image của toàn bộ lịch sản xuất ngay.

## 7. Thực hành chọn chiến lược theo ba tình huống

### Tình huống A — API thanh toán có database dùng chung

**Hiện trạng:** API ba replica, session lưu ngoài Pod; thay đổi logic tính phí; database dùng chung cho hai phiên bản. Mục tiêu là hạn chế tối đa request lỗi, phát hiện sớm lỗi tính tiền.

**Phân loại:** API stateless về dữ liệu của Pod nhưng nghiệp vụ nhạy cảm; database là dependency stateful.

**Lựa chọn gợi ý:** Canary cho nhóm người dùng hoặc tỷ lệ request có kiểm soát, với điều kiện có routing thật và metrics nghiệp vụ; Rolling Update cũng có thể phù hợp cho bản sửa nhỏ đã đủ kiểm thử. Chuẩn bị migration tương thích ngược trước khi canary.

**Kiểm chứng:** success rate thanh toán, giá trị đơn/đối soát, 5xx, p95 latency, số lần ghi trùng. Nếu vượt ngưỡng lỗi, ngừng tăng canary và đưa traffic về bản ổn định; đối soát những giao dịch bản canary đã thực hiện. Không xem việc trả traffic là hoàn tác giao dịch.

### Tình huống B — Cụm database ba node

**Hiện trạng:** mỗi node giữ dữ liệu/role riêng; có replication và quy tắc version upgrade do sản phẩm quy định. Mục tiêu giữ read/write availability trong khi nâng phiên bản.

**Phân loại:** stateful; cần giữ identity, PVC, quorum/replication và tương thích định dạng.

**Lựa chọn gợi ý:** dùng quy trình nâng cấp lần lượt từng node **nếu** sản phẩm/operator xác nhận hỗ trợ và cụm đủ redundancy. Nếu nâng cấp không hỗ trợ chạy đồng thời các phiên bản, phải cân nhắc cửa sổ bảo trì/Recreate hoặc giải pháp chuyển đổi được sản phẩm hỗ trợ.

**Kiểm chứng:** backup khôi phục được, các replica khỏe trước từng bước, replication lag, failover test theo tài liệu, đọc/ghi sau từng bước và toàn vẹn dữ liệu. Không tạo “green database” rồi chuyển traffic ghi khi chưa có giải pháp nhất quán dữ liệu và vai trò writer.

### Tình huống C — Worker xử lý ảnh từ queue

**Hiện trạng:** mỗi job mất 2–4 phút, queue lưu bền vững, worker có thể xử lý cùng lúc nhiều job; phiên bản mới thay thư viện nén ảnh.

**Phân loại:** background, tiến trình gần stateless nhưng có **in-flight jobs** và trạng thái kết quả.

**Lựa chọn gợi ý:** Rolling Update với worker biết dừng nhận job, checkpoint/retry và idempotency; nếu thay đổi có nguy cơ tạo file sai, thử Canary trên queue/partition/nhóm job tách biệt trước.

**Kiểm chứng:** queue backlog và độ tuổi job, số kết quả hỏng, retry và duplicate file, tỷ lệ hoàn thành, thời gian chờ drain. Với quá trình > grace period, phải chuyển công việc về queue/checkpoint an toàn; không giết giữa chừng rồi coi như thành công.

## 8. Checklist triển khai và rollback theo loại workload

Sử dụng checklist này khi lập kế hoạch phát hành:

| Thời điểm | Stateless API | Stateful service | Background workload |
|---|---|---|---|
| **Trước rollout** | Xác nhận replica, request routing, probes, surge capacity, API/schema compatibility | Kiểm tra backup, replication, quorum, PVC, version skew, failover plan | Kiểm tra ACK/retry, tính idempotent, thời gian job, queue retention, checkpoint |
| **Trong rollout** | Kiểm tra Pod Ready, 5xx, latency, saturation, chuyển lưu lượng | Theo dõi role/leader, catch-up, lag, ghi/đọc, dừng theo cổng an toàn | Theo dõi backlog, độ trễ job, retry, dead-letter, in-flight jobs |
| **Quyết định tiếp tục** | Error budget ổn, business metrics ổn | Cụm nhất quán và redundancy đạt yêu cầu | Kết quả đúng, không trùng/mất việc, backlog không tăng bất thường |
| **Rollback** | Đưa traffic/revision về bản cũ nếu dữ liệu tương thích | Theo runbook ứng dụng/operator; có thể cần restore/forward fix | Dừng version lỗi, bảo toàn in-flight, kiểm tra retry và đối soát tác dụng phụ |

Một **runbook** tối thiểu phải trả lời được: ai có quyền dừng rollout, chỉ số nào là ngưỡng dừng, chờ quan sát bao lâu, thao tác đảo traffic hay thay image, dữ liệu nào cần đối soát, và làm thế nào biết hệ thống đã ổn định.

**Các cạm bẫy hay gặp:**

1. **Đồng nhất “không lưu database trong Pod” với stateless hoàn toàn.** Session cục bộ, WebSocket hoặc tệp tạm vẫn có thể ràng buộc instance.
2. **Dùng liveness để kiểm tra phụ thuộc ngoài quá nhạy.** Hỏng database tạm thời có thể khiến mọi Pod ứng dụng bị restart liên tục.
3. **Cho rằng thêm replica giải quyết mọi downtime.** Quorum, storage, capacity và startup vẫn có thể là nút thắt.
4. **Coi Canary của Deployment là chia phần trăm request chính xác.** Số Pod không chắc phản ánh tỷ lệ traffic hoặc số job; cần router và cách phân luồng có thể đo.
5. **Chỉ rollback image.** Schema, message, tiền, email, tệp và cache đã thay đổi cần kế hoạch dữ liệu/tác dụng phụ độc lập.
6. **Giết worker rồi dựa vào retry mà không chống trùng.** Retry giúp chống mất việc nhưng có thể thực hiện tác dụng phụ nhiều lần.

## 9. Câu hỏi tự kiểm tra

**Câu 1.** Một API có ba replica, dữ liệu đơn hàng lưu trong PostgreSQL, nhưng session đăng nhập lưu trong RAM từng Pod. Có thể khẳng định API stateless hoàn toàn và Rolling Update không downtime không?

*Gợi ý trả lời:* Không. Session phụ thuộc Pod; cần externalize session hoặc cơ chế phiên phù hợp, rồi kiểm tra readiness, capacity và drain trước khi chọn Rolling.

**Câu 2.** Một queue worker hoàn tất giao dịch ở hệ thống ngoài nhưng crash trước khi ACK. Khi khởi động lại, queue giao lại thông điệp. Cơ chế nào cần ưu tiên?

*Gợi ý trả lời:* Idempotency key/đối soát hoặc transaction/outbox phù hợp; tránh lặp tác dụng phụ. Đổi image hay tăng grace period không giải quyết triệt để cửa sổ lỗi này.

**Câu 3.** Blue-Green API với database chung đã cắt sang green, bản green ghi thêm một loại bản ghi mà blue không đọc được. Việc trỏ traffic về blue có phải rollback an toàn?

*Gợi ý trả lời:* Không. Cần thiết kế compatibility và migration dữ liệu; rollback code không tự đảo dữ liệu.

**Câu 4.** Khi nào được Rolling Update một cluster database ba node?

*Gợi ý trả lời:* Khi sản phẩm hỗ trợ nâng cấp từng node theo đúng thứ tự, còn đủ quorum/replication, tương thích version/data và có backup, giám sát, runbook failover/rollback đáng tin cậy. “Ba replica” riêng lẻ chưa đủ.

**Câu 5.** Một CronJob đặt `concurrencyPolicy: Forbid` đã bảo đảm báo cáo chỉ tạo một lần cho mỗi ngày chưa?

*Gợi ý trả lời:* Chưa. Chính sách chỉ hạn chế chồng Job từ cùng CronJob; retry, lịch bỏ lỡ và nguồn thực thi khác vẫn yêu cầu khóa nghiệp vụ, idempotency hoặc kiểm tra đầu ra.

## Kết luận

Khi chọn chiến lược deployment, hãy **phân loại mỗi thành phần theo nơi giữ trạng thái và cách tiếp nhận công việc**, rồi đánh giá điều kiện vận hành cụ thể:

- **Stateless** dễ thay instance và chuyển traffic hơn, nhưng vẫn cần đủ capacity, health check, drain và contract tương thích.
- **Stateful** ưu tiên bảo toàn dữ liệu, định danh, quorum và thứ tự nâng cấp trước khi tối ưu thời gian rollout.
- **Background workload** ưu tiên không mất việc, không lặp tác dụng phụ, checkpoint/retry và kiểm soát backlog; có thể đồng thời mang tính stateful hoặc stateless.

Sau khi hiểu rõ các đặc tính đó, mới dùng yêu cầu **downtime, tài nguyên và mức rủi ro** để lựa chọn Recreate, Rolling Update, Blue-Green hoặc Canary, kèm kế hoạch quan sát, chuyển lưu lượng và rollback **cả ứng dụng lẫn dữ liệu**.
