# Đánh giá nguy cơ hai bản sao cùng ghi dữ liệu và cơ chế ngăn truy cập đồng thời

## Vì sao hai bản sao cùng ghi có thể làm hỏng dữ liệu?

Kubernetes thường chạy nhiều replica của một workload để tăng khả năng phục vụ và tự phục hồi khi Pod hoặc node gặp sự cố. Với ứng dụng stateless, nhiều replica có thể xử lý request độc lập vì trạng thái quan trọng nằm ở dịch vụ dùng chung như database, cache hoặc object storage. Với ứng dụng stateful, việc nhân bản tiến trình phức tạp hơn: hai bản sao có thể cùng nhìn thấy một tập dữ liệu và cùng thực hiện thao tác ghi.

Nếu hai tiến trình cùng cập nhật một bản ghi, file hoặc trạng thái nghiệp vụ mà không có cơ chế đồng bộ phù hợp, hệ thống có thể gặp **lost update**, ghi đè dữ liệu, đọc trạng thái chưa hoàn tất, tạo giao dịch trùng hoặc làm cấu trúc dữ liệu bị hỏng. Nếu mỗi tiến trình tin rằng mình là bản sao duy nhất được quyền ghi, một tình huống mất liên lạc hoặc failover chậm còn có thể tạo ra **split-brain**: hai writer cùng hoạt động và đưa ra các quyết định xung đột.

Tăng số replica không tự động làm dữ liệu an toàn hơn. Trước khi scale một workload có trạng thái, cần xác định rõ ai sở hữu quyền ghi, dữ liệu được chia sẻ ở đâu, thao tác nào phải nguyên tử, và hệ thống xử lý ra sao khi một bản sao mất kết nối nhưng vẫn tiếp tục chạy.

## Nhận diện các kiểu truy cập dữ liệu

Không phải mọi workload có nhiều replica đều cần một cơ chế khóa chung. Cần phân loại cách các bản sao sử dụng dữ liệu:

| Mô hình | Đặc điểm | Rủi ro chính |
|---|---|---|
| Mỗi replica có dữ liệu riêng | Mỗi Pod có PVC hoặc namespace dữ liệu riêng; không ghi chung một tập dữ liệu | Trùng xử lý cùng một nghiệp vụ nếu việc phân chia công việc không rõ |
| Nhiều replica đọc, một writer | Các bản sao đọc dữ liệu; một leader hoặc primary được quyền ghi | Hai writer xuất hiện khi leader cũ chưa dừng mà leader mới đã được bầu |
| Nhiều replica cùng ghi qua database | Các bản sao ghi vào cùng database qua transaction | Lost update, deadlock, duplicate operation hoặc vi phạm invariant nghiệp vụ nếu thiếu concurrency control |
| Nhiều replica cùng ghi file | Các Pod mount chung volume và cùng sửa file hoặc thư mục | Ghi đè, file hỏng, cập nhật metadata không nhất quán hoặc lock không được backend hỗ trợ đúng cách |
| Nhiều worker xử lý cùng hàng đợi | Nhiều consumer nhận message từ broker | Một message có thể được giao lại, xử lý trùng hoặc hoàn tất không đúng thứ tự |

Thiết kế phải dựa trên semantics của dữ liệu và storage backend. Chỉ nhìn số lượng Pod hoặc trạng thái `Running` không đủ để biết có bao nhiêu writer đang hoạt động.

## Race condition và split-brain

### Race condition: thao tác xen kẽ ngoài dự kiến

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự xen kẽ của nhiều thao tác đồng thời. Ví dụ, hai replica cùng đọc số dư 100, mỗi replica trừ 30 rồi ghi kết quả 70. Nếu cả hai lần ghi đều thành công theo kiểu read-modify-write không có khóa hoặc kiểm tra phiên bản, kết quả cuối là 70 thay vì 40. Một cập nhật đã bị ghi đè.

```text
Ban đầu: balance = 100

Replica A đọc balance = 100
Replica B đọc balance = 100
Replica A tính 100 - 30 = 70
Replica B tính 100 - 30 = 70
Replica A ghi balance = 70
Replica B ghi balance = 70

Kết quả sai: balance = 70
Kết quả đúng nếu cả hai giao dịch được tuần tự hóa: balance = 40
```

### Split-brain: nhiều bản sao cùng nhận quyền chủ động

Split-brain thường xuất hiện trong hệ thống active-passive hoặc leader-based. Giả sử replica A đang là leader và được phép ghi. A bị mất kết nối đến control plane hoặc hệ thống điều phối, nhưng tiến trình A vẫn chạy và còn truy cập được database. Hệ thống bầu replica B làm leader mới. Nếu B bắt đầu ghi trong khi A chưa bị ngăn, cả A và B có thể cùng cập nhật dữ liệu.

Đây không chỉ là vấn đề “hai Pod cùng tồn tại”. Hai Pod có thể cùng tồn tại an toàn nếu mỗi Pod sở hữu shard hoặc dữ liệu riêng. Nguy cơ xuất hiện khi nhiều tiến trình cùng tin mình có quyền độc quyền trên cùng một tài nguyên hoặc cùng thực hiện một nghiệp vụ không idempotent.

```mermaid
sequenceDiagram
    participant A as Replica A (leader cũ)
    participant C as Coordination store
    participant B as Replica B (leader mới)
    participant D as Shared data store
    A->>C: Gia hạn quyền leader
    C--xA: Mất liên lạc / không nhận phản hồi
    B->>C: Nhận quyền leader mới
    C-->>B: Cấp lease/term mới
    A->>D: Tiếp tục ghi do chưa biết mình đã mất quyền
    B->>D: Bắt đầu ghi với quyền leader mới
    Note over A,D: Nếu data store không chặn writer cũ, hai replica cùng ghi
```

Một lease hết hạn hoặc một leader election thành công chưa chắc đã dừng được tiến trình cũ. Tiến trình có thể bị pause lâu, mất mạng một chiều hoặc bị scheduler/runtime chậm, rồi tiếp tục chạy sau khi quyền đã chuyển sang replica khác. Vì vậy, cơ chế phân quyền ghi cần được kiểm tra tại nơi dữ liệu được cập nhật, không chỉ tại nơi bầu leader.

## Nguyên tắc đầu tiên: chỉ rõ quyền sở hữu dữ liệu

Trước khi chọn khóa hay leader election, hãy xác định phạm vi ownership:

- **Single-writer cho toàn bộ dữ liệu:** chỉ một tiến trình được ghi vào tập dữ liệu tại một thời điểm.
- **Single-writer theo shard/partition:** mỗi tiến trình sở hữu một phần dữ liệu; nhiều writer có thể hoạt động song song trên các phần không giao nhau.
- **Multi-writer có concurrency control:** nhiều tiến trình được phép ghi cùng dữ liệu, nhưng database hoặc storage bảo đảm transaction, version check, lock hay quy tắc hợp nhất.
- **Append-only/event log:** nhiều producer thêm sự kiện theo hợp đồng rõ ràng; hệ thống xử lý trùng và thứ tự ở tầng event/consumer.

Single-writer thường đơn giản hóa tính nhất quán nhưng có thể giới hạn throughput. Chia shard tăng khả năng song song nhưng cần cơ chế phân vùng, ownership và xử lý khi shard được chuyển giữa các replica. Multi-writer tăng tính linh hoạt nhưng yêu cầu storage có semantics đồng thời đủ mạnh.

Ownership phải gắn với tài nguyên cụ thể: một database primary, một partition, một file, một object key hoặc một nhiệm vụ. Nếu không xác định rõ phạm vi, hai tiến trình có thể tưởng rằng chúng đang thao tác trên hai phần riêng trong khi thực tế lại ghi chung.

## Dùng transaction và concurrency control của database

Nếu dữ liệu nằm trong database quan hệ hoặc database có hỗ trợ transaction, hãy ưu tiên cơ chế đồng bộ do database cung cấp thay vì tự viết lock phân tán trong ứng dụng.

### Transaction và row-level lock

Transaction giúp nhóm nhiều thao tác thành một đơn vị nguyên tử theo isolation level của database. Row-level lock có thể tuần tự hóa các cập nhật trên cùng bản ghi.

Ví dụ PostgreSQL minh họa việc khóa một hàng trước khi cập nhật số dư:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 42
FOR UPDATE;

UPDATE accounts
SET balance = balance - 30
WHERE account_id = 42;

COMMIT;
```

`SELECT ... FOR UPDATE` giữ khóa trên hàng cho đến khi transaction kết thúc. Một transaction khác muốn khóa cùng hàng phải chờ hoặc xử lý theo timeout/deadlock policy. Ứng dụng vẫn cần kiểm tra số dư, lỗi và rollback đúng cách; đoạn SQL chỉ minh họa cơ chế khóa, không phải toàn bộ quy trình nghiệp vụ chuyển tiền.

### Optimistic concurrency control

Khi xung đột hiếm, có thể dùng trường version hoặc compare-and-swap. Mỗi cập nhật chỉ thành công nếu version hiện tại vẫn là version mà client đã đọc.

```sql
UPDATE inventory
SET quantity = 8,
    version = version + 1
WHERE item_id = 1001
  AND version = 12;
```

Nếu số hàng được cập nhật là 1, client đã ghi thành công từ version 12. Nếu số hàng được cập nhật là 0, một transaction khác đã thay đổi dữ liệu trước đó hoặc bản ghi không tồn tại; client phải đọc lại và tính toán lại theo nghiệp vụ. Không được tự động coi lần cập nhật không thành công là thành công.

### Unique constraint và idempotency key

Hai replica có thể cùng nhận một request hoặc một message. Một unique constraint trên mã nghiệp vụ hoặc idempotency key giúp database từ chối thao tác tạo trùng.

```sql
CREATE TABLE payment_requests (
    idempotency_key TEXT PRIMARY KEY,
    payment_id BIGINT NOT NULL,
    result JSONB NOT NULL
);
```

Ứng dụng ghi kết quả theo idempotency key trong cùng transaction với thay đổi nghiệp vụ. Khi cùng request được gửi lại, replica thứ hai tra kết quả đã lưu thay vì thực hiện thanh toán lần nữa. Cách này đặc biệt hữu ích khi client timeout nhưng không biết transaction trước đã commit hay chưa.

### Isolation level và invariant nghiệp vụ

Transaction isolation quyết định mức độ các giao dịch đồng thời có thể quan sát thay đổi của nhau. `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` có semantics khác nhau tùy database. Một số lỗi như write skew có thể xảy ra nếu ứng dụng giả định rằng đọc nhiều hàng rồi cập nhật một hàng sẽ tự động được tuần tự hóa.

Hãy xác định invariant nghiệp vụ trước, chẳng hạn “chỉ một reservation được giữ chỗ cuối cùng” hoặc “tổng số tiền không âm”, rồi chọn transaction, khóa, constraint hay isolation level bảo đảm invariant đó. Không nên dựa vào một phép đọc trước khi ghi nếu database không bảo vệ khoảng thời gian giữa hai thao tác.

## Lease và leader election

Với workload cần một tiến trình chủ động tại một thời điểm, có thể dùng leader election. Các replica cùng tham gia một giao thức; một replica được chọn làm leader và những replica còn lại ở trạng thái standby. Leader định kỳ gia hạn quyền sở hữu. Nếu không gia hạn trong thời hạn quy định, một replica khác có thể giành quyền.

Kubernetes cung cấp API `Lease` trong API group `coordination.k8s.io`. Lease là đối tượng nhỏ dùng để ghi nhận thông tin holder, thời điểm gia hạn và thời lượng lease. Các thành phần như controller hoặc ứng dụng có thể dùng Lease để phối hợp leader election.

Ví dụ đối tượng Lease:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: orders-writer
  namespace: production
spec:
  holderIdentity: orders-worker-0
  leaseDurationSeconds: 15
  acquireTime: "2026-12-02T03:00:00Z"
  renewTime: "2026-12-02T03:00:05Z"
  leaseTransitions: 2
```

Các giá trị thời gian và holder trong ví dụ chỉ minh họa trạng thái Lease. Trong thực tế, thư viện leader election sẽ quản lý việc acquire/renew và cập nhật các trường; không nên tự hard-code thời gian timestamp như một manifest cố định để tạo cơ chế khóa.

Ứng dụng dùng client-go có thể sử dụng `LeaseLock` và leader election library. Mỗi replica cần danh tính holder riêng, có quyền đọc/tạo/cập nhật Lease phù hợp trong namespace. Các tham số thường gồm `LeaseDuration`, `RenewDeadline` và `RetryPeriod`; cần chọn sao cho `LeaseDuration` lớn hơn `RenewDeadline`, và `RenewDeadline` lớn hơn `RetryPeriod`. Thời gian nên tính đến độ trễ API server, network jitter, pause của tiến trình và yêu cầu failover.

Lease có ích để điều phối quyền leader nhưng cần hiểu giới hạn:

- Lease là thông tin phối hợp được lưu trong Kubernetes API; nó không tự khóa database hoặc file mà ứng dụng ghi.
- Khi leader cũ mất kết nối API server, nó có thể chưa biết lease đã được chuyển cho leader mới.
- Nếu tiến trình cũ tiếp tục chạy và còn kết nối được data store, nó có thể tiếp tục ghi nếu data store không kiểm tra quyền.
- `leaseDurationSeconds` hết hạn không phải lệnh cưỡng chế dừng tiến trình cũ.
- Cần xử lý trường hợp API server không khả dụng, clock skew, pause dài và cập nhật Lease bị chậm.

Vì vậy, leader election nên kết hợp với **fencing** hoặc cơ chế bảo vệ tại data store khi việc ghi đồng thời có thể gây hỏng dữ liệu.

## Fencing token: ngăn leader cũ tiếp tục ghi

Fencing token là một giá trị tăng đơn điệu theo mỗi lần cấp quyền sở hữu. Khi một replica nhận quyền writer mới, nó nhận token mới lớn hơn token của các leader trước. Data store ghi nhớ token cao nhất đã chấp nhận và từ chối mọi thao tác đến từ token thấp hơn.

Ví dụ:

```text
Replica A nhận fencing token = 41
Replica A ghi dữ liệu với token 41

Lease của A hết hạn; Replica B nhận token = 42
Data store ghi nhận token cao nhất = 42

Replica A thức dậy sau một pause dài và thử ghi với token 41
Data store từ chối vì 41 < 42
Replica B ghi với token 42 được chấp nhận
```

Điểm quan trọng là data store phải kiểm tra token ở cùng ranh giới nguyên tử với thao tác ghi. Nếu token chỉ được kiểm tra ở ứng dụng trước khi gọi database, tiến trình cũ có thể vượt qua kiểm tra rồi bị pause, trong lúc đó leader mới ghi; sau khi thức dậy, tiến trình cũ vẫn thực hiện được thao tác đã qua kiểm tra.

Một cách triển khai là để database cấp epoch tăng đơn điệu khi quyền writer được chuyển giao, sau đó yêu cầu mọi thao tác ghi mang epoch hiện tại. Ví dụ về ý tưởng trên cùng một hàng dữ liệu:

```sql
-- Bộ điều phối cấp quyền writer mới bằng cách tăng epoch nguyên tử
UPDATE protected_state
SET fencing_epoch = fencing_epoch + 1
WHERE resource_id = :resource_id
RETURNING fencing_epoch;

-- Writer chỉ được cập nhật nếu token của nó vẫn là epoch hiện tại
UPDATE protected_state
SET value = :new_value,
    version = version + 1
WHERE resource_id = :resource_id
  AND fencing_epoch = :current_epoch;
```

Hai câu lệnh trên là hai bước của một giao thức; quyền cấp epoch phải được giới hạn cho coordinator được tin cậy, còn mỗi thao tác ghi phải kiểm tra epoch trong chính câu lệnh cập nhật. Database khóa hàng khi cập nhật nên thao tác tăng epoch và thao tác ghi được sắp thứ tự trên cùng tài nguyên. Cơ chế cấp token phải bảo đảm token tăng đơn điệu, không bị cấp lại do restart hoặc khôi phục state cũ. Không dùng timestamp từ đồng hồ client làm fencing token nếu chưa có cơ chế bảo đảm thứ tự và tính duy nhất.

Fencing token không phải một tính năng tự động của Kubernetes Lease. Trường `leaseTransitions` có thể giúp quan sát số lần đổi holder, nhưng không nên mặc định dùng nó làm fencing token bền vững: Lease có thể bị xóa/tạo lại và data store không tự kiểm tra trường này. Ứng dụng và data store cần phối hợp triển khai token có tính tăng đơn điệu và được kiểm tra tại nơi ghi. Nếu database hoặc storage không thể kiểm tra token, cần chọn một cơ chế single-writer khác có bảo đảm tương đương hoặc thiết kế để các thao tác đồng thời vẫn an toàn.

## Distributed lock và những giới hạn cần biết

Distributed lock thường được xây dựng bằng database row, Redis, coordination service hoặc một hệ thống consensus. Client acquire lock, giữ quyền trong một khoảng thời gian, gia hạn khi còn hoạt động và release khi hoàn tất.

Một lock phân tán cần xử lý nhiều trường hợp:

- Client chết trước khi release lock.
- Network partition khiến client không thể gia hạn nhưng vẫn kết nối được data store.
- Client bị pause lâu hơn thời gian lease rồi thức dậy và tiếp tục chạy.
- Hai client cùng tin rằng mình đã acquire do lỗi triển khai hoặc semantics của lock store.
- Lock store failover hoặc mất dữ liệu làm trạng thái lock bị lùi.
- Thời gian client và server lệch nhau nếu thuật toán dựa vào clock.

TTL giúp lock không bị giữ vô hạn khi client chết, nhưng không tự ngăn một client cũ tiếp tục thao tác sau khi TTL hết hạn. Vì vậy, distributed lock dùng cho bảo vệ dữ liệu quan trọng nên kết hợp fencing token hoặc thao tác nguyên tử tại resource. Nếu chỉ cần bảo vệ một đoạn cập nhật database, transaction lock hoặc unique constraint thường đơn giản và đáng tin cậy hơn việc thêm một dịch vụ lock riêng.

Không nên xem Redis `SET key value NX PX ...` đơn lẻ là giải pháp hoàn chỉnh cho mọi bài toán khóa phân tán. Cần xem xét thuật toán acquire/release, token nhận dạng chủ lock, gia hạn, failover, replication semantics và fencing tại tài nguyên đích. Một lệnh release phải bảo đảm chỉ chủ sở hữu hiện tại mới xóa được lock; nếu không, client cũ có thể xóa lock của client mới.

## Kubernetes storage access modes không phải distributed lock

Kubernetes PersistentVolume có access modes như `ReadWriteOnce` (RWO), `ReadOnlyMany` (ROX), `ReadWriteMany` (RWX) và `ReadWriteOncePod` (RWOP). Các mode này mô tả cách volume có thể được mount theo khả năng của storage plugin; chúng không thay thế concurrency control ở tầng ứng dụng.

| Access mode | Ý nghĩa khái quát | Không bảo đảm điều gì? |
|---|---|---|
| `ReadWriteOnce` | Volume có thể được mount read-write bởi một node | Không có nghĩa chỉ một Pod hoặc một process được ghi; nhiều Pod trên cùng node có thể cùng truy cập tùy driver |
| `ReadOnlyMany` | Có thể mount read-only từ nhiều node nếu backend hỗ trợ | Không tự bảo đảm dữ liệu nguồn không bị thay đổi bởi writer khác |
| `ReadWriteMany` | Có thể mount read-write từ nhiều node nếu backend hỗ trợ | Không tự serialize thao tác file hoặc ngăn hai ứng dụng ghi cùng dữ liệu |
| `ReadWriteOncePod` | Giới hạn volume được mount bởi một Pod tại một thời điểm, khi CSI driver và cluster hỗ trợ | Không giới hạn số process/container bên trong Pod; không khóa database hoặc tài nguyên bên ngoài volume |

RWO là ràng buộc theo node, không phải khóa độc quyền theo Pod. Nếu hai replica được lập lịch trên cùng node và volume cho phép, cả hai vẫn có thể truy cập chung. RWOP chặt hơn ở phạm vi Pod nhưng không thay thế transaction hoặc file locking bên trong Pod.

Với filesystem chia sẻ qua RWX, khả năng khóa và cache coherence phụ thuộc hệ thống file thực tế. Một số network filesystem hỗ trợ locking phân tán; một số workload hoặc mount option có thể không cung cấp semantics mà ứng dụng kỳ vọng. Cần kiểm thử hành vi trên CSI driver và backend cụ thể. Không nên giả định access mode sẽ ngăn lost update hoặc split-brain.

## StatefulSet giúp định danh replica nhưng không tự tạo single-writer

StatefulSet cung cấp danh tính ổn định cho từng Pod, ordinal, network identity và thường là PVC riêng thông qua `volumeClaimTemplates`. Đây là nền tảng tốt cho database cluster hoặc hệ thống phân tán cần biết thành viên nào đang chạy.

Ví dụ headless Service và StatefulSet tạo PVC riêng cho mỗi replica:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger
  namespace: production
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: peer
      port: 7000
      targetPort: 7000
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: ledger
          image: registry.example.com/ledger:1.0.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-zonal
        resources:
          requests:
            storage: 20Gi
```

Mỗi Pod có PVC riêng, ví dụ `data-ledger-0`, `data-ledger-1`, `data-ledger-2`. Cách này tách dữ liệu theo replica và giảm việc nhiều Pod ghi cùng một filesystem. Nhưng StatefulSet không tự đồng bộ dữ liệu giữa các PVC, không tự bầu primary theo consensus và không bảo đảm một replica duy nhất có quyền ghi. Những chức năng đó phải do database, Operator hoặc ứng dụng phân tán thực hiện.

Nếu mọi replica cần ghi cùng một database bên ngoài, việc chúng chạy trong StatefulSet không làm các transaction tự an toàn. Nếu mỗi replica sở hữu một shard riêng, ứng dụng vẫn cần bảo đảm không có hai Pod cùng được giao cùng shard sau khi failover.

## Thiết kế active-passive và active-active

### Active-passive: một writer, các bản sao dự phòng

Trong mô hình active-passive, một replica giữ quyền ghi; các replica khác chờ hoặc chỉ đọc. Khi leader lỗi, hệ thống bầu leader mới. Để tránh split-brain, cần:

1. Giao thức bầu leader hoặc consensus có quy tắc rõ ràng.
2. Lease/heartbeat để phát hiện leader không còn gia hạn.
3. Fencing token hoặc data store kiểm tra epoch để từ chối leader cũ.
4. Cơ chế chuyển quyền ghi và cập nhật endpoint/connection đến primary.
5. Quy trình đồng bộ hoặc phục hồi dữ liệu trước khi leader mới nhận ghi.

Active-passive phù hợp khi hệ thống yêu cầu một writer duy nhất và có thể chấp nhận thời gian failover. Thời gian phát hiện lỗi quá ngắn có thể gây failover giả; quá dài làm downtime tăng. Cần cân bằng theo latency, network jitter và yêu cầu RTO.

### Active-active: nhiều writer có kiểm soát

Active-active cho phép nhiều replica cùng nhận thao tác ghi. Mô hình này không đồng nghĩa mọi replica cùng ghi tùy ý. Cần một trong các cách:

- Database hỗ trợ transaction và concurrency control trên dữ liệu dùng chung.
- Dữ liệu được chia partition/shard để mỗi writer có phạm vi ownership không chồng lấn.
- Hệ thống dùng consensus hoặc replication protocol hỗ trợ multi-writer và giải quyết conflict.
- Dữ liệu có thể hợp nhất theo quy tắc xác định, ví dụ CRDT hoặc event-based merge, nếu miền nghiệp vụ phù hợp.

Active-active có thể tăng throughput và khả năng phục vụ ở nhiều vùng, nhưng làm phức tạp xử lý conflict, thứ tự sự kiện, consistency và failover. Không nên tự triển khai multi-master bằng cách cho nhiều Pod ghi cùng file hoặc cùng bản ghi rồi hy vọng timestamp giải quyết được xung đột.

## Queue consumer và xử lý message trùng

Nhiều worker thường cùng consume từ một message broker để tăng throughput. Broker có thể giao lại message nếu consumer mất kết nối trước khi xác nhận (acknowledge), hoặc nếu xử lý xong nhưng ack không đến được broker. Vì vậy, một message có thể được xử lý nhiều lần ngay cả khi chỉ có một consumer hoạt động tại một thời điểm.

Thiết kế consumer nên:

- Dùng message ID hoặc business key để nhận diện thao tác đã xử lý.
- Lưu idempotency record cùng transaction với thay đổi dữ liệu.
- Chỉ ack sau khi xử lý đã được commit theo semantics cần thiết.
- Dùng visibility timeout/lease phù hợp với thời gian xử lý và gia hạn nếu broker hỗ trợ.
- Bảo đảm hai consumer không cùng xử lý một partition nếu broker yêu cầu single consumer per partition, hoặc dùng cơ chế claim/lock có fencing.
- Xử lý poison message bằng retry có giới hạn và dead-letter queue.

Consumer group hoặc partition assignment giúp điều phối ai nhận message, nhưng khi rebalance hoặc consumer cũ bị pause, một consumer mới có thể nhận partition trong khi consumer cũ chưa dừng hẳn. Nếu sink không kiểm tra generation/fencing hoặc idempotency, consumer cũ có thể ghi kết quả muộn sau consumer mới.

## Kiểm tra quyền writer trước khi ghi

Một hệ thống single-writer nên có một điểm kiểm tra cuối cùng ngay tại nơi dữ liệu được cập nhật. Ví dụ, database có thể lưu `owner_id` và `epoch`; mỗi transaction ghi phải gửi epoch hiện tại. Stored procedure hoặc điều kiện `WHERE epoch = :expected_epoch` xác minh quyền và cập nhật dữ liệu trong cùng transaction.

```sql
-- Minh họa ý tưởng fencing trong database; cần triển khai nguyên tử
UPDATE protected_state
SET value = :new_value,
    version = version + 1
WHERE resource_id = :resource_id
  AND fencing_epoch = :current_epoch;
```

Nếu câu lệnh không cập nhật hàng nào, writer không còn giữ epoch được chấp nhận hoặc tài nguyên không tồn tại. Ứng dụng phải dừng thao tác và làm mới quyền; không được tự bỏ qua lỗi này.

Trong hệ thống file, có thể dùng file lock nếu filesystem và runtime hỗ trợ semantics cần thiết. Tuy nhiên, file lock thường có phạm vi và độ bền khác nhau; process crash, node partition, stale file descriptor hoặc network filesystem có thể làm giả định sai. Với dữ liệu quan trọng, database transaction hoặc một storage service có API điều phối ghi rõ ràng thường dễ kiểm chứng hơn.

## Graceful shutdown không đủ để ngăn writer cũ

Kubernetes gửi tín hiệu kết thúc đến container khi Pod bị xóa hoặc thay thế, sau đó chờ trong thời gian grace period trước khi cưỡng chế dừng tiến trình. `preStop` hook và xử lý `SIGTERM` giúp ứng dụng dừng nhận công việc mới, hoàn tất hoặc hủy tác vụ đang chạy và giải phóng tài nguyên.

Đây là thực hành cần thiết nhưng không phải bảo đảm duy nhất cho single-writer. Node có thể mất điện, process có thể bị pause, network có thể phân vùng, hoặc kubelet không thể gửi tín hiệu đúng lúc. Leader cũ có thể vẫn ghi được vào data store sau khi control plane đã cấp quyền cho leader mới. Do đó graceful shutdown cần đi cùng lease/fencing và concurrency control ở nơi lưu dữ liệu.

Với StatefulSet, việc xóa Pod và tạo lại cùng ordinal cũng không tự bảo đảm tiến trình cũ đã dừng trên một node bị partition trước khi Pod thay thế chạy ở node khác. Storage attach/detach và CSI có thể ngăn một số trường hợp volume được attach đồng thời, nhưng không thay thế cơ chế bảo vệ dữ liệu khi backend cho phép nhiều writer hoặc khi ứng dụng ghi sang dịch vụ khác.

## Những lỗi thiết kế thường gặp

- **Cho rằng hai replica không thể cùng ghi vì dùng RWO:** RWO giới hạn node, không phải một Pod duy nhất.
- **Cho rằng StatefulSet bảo đảm single-writer:** StatefulSet quản lý danh tính và PVC; quyền writer là logic của ứng dụng/database.
- **Dùng Lease mà không fencing:** leader cũ có thể tiếp tục ghi nếu data store không từ chối token cũ.
- **Dùng TTL làm bằng chứng tiến trình cũ đã chết:** TTL chỉ làm quyền hết hạn trong lock store; nó không dừng process.
- **Dùng `replicas: 1` như cơ chế khóa:** rollout, node partition hoặc controller tạo Pod thay thế có thể tạo khoảng thời gian hai process cùng sống.
- **Chỉ dùng `preStop` để chuyển leader:** hook có thể không chạy khi node mất hoặc process bị cưỡng chế dừng.
- **Cho rằng message chỉ giao một lần:** nhiều broker dùng semantics at-least-once; consumer phải idempotent hoặc có deduplication.
- **Retry thao tác ghi mà không có idempotency:** timeout có thể xảy ra sau khi transaction đã commit, dẫn đến ghi hoặc thanh toán trùng.
- **Dùng đồng hồ client để phân xử writer:** clock skew và pause làm thứ tự timestamp không đáng tin nếu không có cơ chế fencing.
- **Dùng file lock trên backend chưa xác minh:** semantics khóa của local filesystem và network filesystem có thể khác nhau.

## Quy trình đánh giá nguy cơ hai writer

Trước khi scale hoặc triển khai failover cho workload stateful, hãy thực hiện các bước:

1. **Xác định tài nguyên được chia sẻ:** database, PVC, RWX filesystem, object key, queue partition hay thiết bị bên ngoài.
2. **Liệt kê writer có thể tồn tại:** Pod hiện tại, Pod cũ đang terminating, replica ở node partition, worker retry, cron job và công cụ quản trị.
3. **Xác định invariant dữ liệu:** những điều kiện nào phải luôn đúng, ví dụ số dư không âm hoặc chỉ một owner của partition.
4. **Chọn mô hình ownership:** single-writer, shard ownership hay multi-writer có transaction/merge rõ ràng.
5. **Chọn cơ chế đồng bộ:** database lock, optimistic version, unique constraint, lease/leader election, consensus hoặc partition assignment.
6. **Kiểm tra fencing:** xác minh data store từ chối thao tác từ leader cũ sau khi leader mới được cấp quyền.
7. **Kiểm thử lỗi thực tế:** kill Pod, mất kết nối API server, partition mạng, pause tiến trình, node NotReady và failover storage.
8. **Đối soát dữ liệu:** xác minh không có lost update, duplicate operation, stale write hoặc dữ liệu không nhất quán.
9. **Quan sát vận hành:** theo dõi leader identity, lease renew failures, fencing rejections, lock contention, transaction retries và duplicate message.

## Kiểm tra trên Kubernetes

Các lệnh sau giúp quan sát số replica, Pod, PVC, access mode và Lease. Chúng không tự chứng minh dữ liệu không bị ghi đồng thời; cần kết hợp với metrics và kiểm tra tại data store.

```bash
# Xem workload và các Pod hiện tại
kubectl get deployment,statefulset,pods -n production -o wide

# Xem PVC và access modes
kubectl get pvc -n production

# Xem PV và node affinity của volume
kubectl get pv
kubectl describe pv <pv-name>

# Xem Lease dùng cho leader election
kubectl get lease -n production
kubectl describe lease orders-writer -n production

# Xem sự kiện khi Pod bị thay thế hoặc volume attach lỗi
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Kiểm tra ServiceAccount có quyền thao tác Lease hay không
kubectl auth can-i get leases.coordination.k8s.io -n production
kubectl auth can-i create leases.coordination.k8s.io -n production
kubectl auth can-i update leases.coordination.k8s.io -n production
```

Ứng dụng dùng leader election cần Role/RoleBinding phù hợp để đọc, tạo và cập nhật Lease trong namespace. Chỉ cấp quyền trên Lease cần thiết; không cấp `cluster-admin` chỉ để chạy leader election. Nếu nhiều workload dùng Lease riêng, đặt tên và namespace rõ ràng để tránh tranh chấp nhầm.

## Tình huống tổng hợp: hai replica cùng ghi file dùng chung

Một ứng dụng xử lý báo cáo chạy hai replica. Cả hai Pod mount cùng PVC qua storage hỗ trợ RWX và cùng ghi file `/reports/current.csv`. Khi một Pod xử lý chậm, Pod kia bắt đầu tạo báo cáo mới. Nếu cả hai ghi đè cùng file mà không có lock hoặc ghi nguyên tử, nội dung có thể bị trộn, file bị truncate hoặc một bản báo cáo ghi đè bản còn lại.

Các lựa chọn thiết kế gồm:

- **Chia file theo job/partition:** mỗi replica ghi file riêng có tên duy nhất, sau đó một bước tổng hợp tạo bản cuối.
- **Dùng queue với consumer ownership:** mỗi job được claim rõ ràng; xử lý idempotent và kết quả lưu theo job ID.
- **Dùng lock có fencing:** một writer giữ quyền tạo file hiện hành; storage hoặc metadata store từ chối writer có token cũ.
- **Ghi file tạm và publish nguyên tử:** writer tạo file riêng, flush và hoàn tất rồi đổi tên hoặc cập nhật manifest theo semantics mà filesystem hỗ trợ. Cách này giảm nguy cơ file dở dang nhưng vẫn cần ownership nếu nhiều writer cùng publish cùng tên.
- **Dùng database/object store với conditional write:** lưu version/ETag và chỉ chấp nhận cập nhật nếu version hiện tại vẫn đúng.

Không nên chỉ giảm `replicas` về 1 rồi coi sự cố đã được giải quyết. Một Pod có thể bị thay thế trong khi process cũ chưa thực sự dừng; một CronJob hoặc tiến trình thủ công cũng có thể ghi cùng dữ liệu. Quyền ghi phải được bảo vệ tại nơi lưu dữ liệu.

## Nguyên tắc lựa chọn cơ chế

Nếu nhiều replica ghi vào cùng database, hãy ưu tiên transaction, constraint, version check và idempotency của database. Nếu cần một writer duy nhất cho workload, dùng leader election hoặc lease để phối hợp và fencing tại data store để ngăn writer cũ. Nếu dữ liệu có thể chia partition, gắn ownership với partition và bảo đảm việc chuyển ownership có epoch hoặc cơ chế đồng bộ tương đương. Nếu dùng volume chung, xác minh access mode và semantics của filesystem nhưng vẫn thiết kế khóa hoặc ghi nguyên tử ở tầng ứng dụng.

Self-healing có thể tạo Pod thay thế rất nhanh, nhưng việc khôi phục tiến trình không đồng nghĩa quyền ghi đã được chuyển an toàn. Một thiết kế bền vững phải xử lý cả trường hợp Pod mới đã chạy trong khi Pod cũ chưa biết mình mất quyền. Khi ownership, concurrency control và fencing được đặt đúng chỗ, Kubernetes có thể thay thế replica mà không để quá trình tự phục hồi tạo ra hai writer cùng phá vỡ trạng thái dữ liệu.
