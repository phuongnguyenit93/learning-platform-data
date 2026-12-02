# Xử lý tác vụ chậm, tác vụ bị chạy lại và nút ngừng hoạt động

> **Xử lý phân tán · DATA_PROCESSING** — Khi một pipeline dữ liệu được chia thành nhiều partition và giao cho nhiều worker, thời gian hoàn thành không chỉ phụ thuộc vào tốc độ tính toán trung bình. Một task có thể **chậm bất thường** (*straggler*), worker có thể **mất kết nối hoặc dừng đột ngột**, và bộ điều phối có thể phải **chạy lại cùng một tác vụ**. Nếu hai lần chạy đều ghi kết quả hoặc một worker cũ tiếp tục ghi sau khi đã mất quyền sở hữu, phép `SUM` đúng về toán học vẫn tạo doanh thu sai. Bài này trình bày cách theo dõi **logical task, attempt, lease, checkpoint, output commit và phiên bản**, xây dựng chương trình Java 17 minh họa các tình huống trên, và liên hệ với chuỗi chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp, batch, streaming, trạng thái, cửa sổ thời gian, điều tiết tải và đối soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tác vụ logic** (*logical task/partition*), **lần thử thực thi** (*attempt*), **worker/node**, **kết quả trung gian** (*partial result*) và **lần công bố cuối**.
2. Phân tích nguyên nhân task chậm: phân vùng lệch tải (*skew*), dữ liệu lớn, join fan-out, I/O, GC, state, checkpoint, mạng hoặc một node suy giảm hiệu năng.
3. Thiết kế chính sách **timeout, heartbeat, retry, backoff, speculative execution** và **giới hạn số attempt**, tránh khởi động quá nhiều bản sao làm hệ thống thêm quá tải.
4. Hiểu lý do một **heartbeat mất** không chứng minh worker đã chết; biết vai trò của **lease**, **fencing token/epoch** và commit có điều kiện để ngăn kết quả cũ ghi đè.
5. Thiết kế công bố **tối đa một kết quả được chọn cho mỗi logical partition** trong một generation và ngăn retry nhân đôi kết quả.
6. Biết cách xử lý dữ liệu trùng **xuyên partition**, cập nhật trạng thái nghiệp vụ, join không đúng cardinality, cửa sổ event time và nguồn CDC khi chạy lại.
7. Triển khai ví dụ Java 17 mô phỏng bốn partition, tác vụ chạy chậm, node mất, lỗi tạm thời và phản hồi kết quả lặp; kiểm chứng kết quả sau khi chỉ chọn một partial cho mỗi partition.
8. Áp dụng nguyên tắc với batch, micro-batch và streaming phân tán; xác định điểm checkpoint, tiến độ nguồn, state và idempotent sink.
9. Xây dựng bộ metric và bài kiểm thử lỗi giúp phân biệt **tính hoàn chỉnh**, **tính chính xác** và **khả năng vận hành**.

## 2. Tại sao một worker chậm có thể làm chậm cả job?

Giả sử một job batch có bốn partition độc lập:

```text
P0: Worker A hoàn thành sau  8 giây
P1: Worker B hoàn thành sau 65 giây   ← straggler
P2: Worker C hoàn thành sau  9 giây
P3: Worker D hoàn thành sau 10 giây
```

Nếu kết quả chỉ được công bố khi **cả bốn partition** xong, thời gian hoàn tất có thể gần bằng thời gian của **partition chậm nhất**, cộng thêm gộp kết quả và commit. Một phép tổng hợp từng partition rất nhanh không cứu được job nếu có một task kéo dài bất thường.

Đối với phần xử lý song song độc lập cùng khởi đầu, có thể hình dung:

\[
T_{\mathrm{stage}}\approx
\max(T_{P0},T_{P1},\ldots,T_{Pn})
+T_{\mathrm{merge}}+T_{\mathrm{commit}}.
\]

Đây là **mô hình đơn giản hóa**. Job thực tế còn có nhiều giai đoạn phụ thuộc, giới hạn slot, shuffle, startup, queue, retry và phân bổ tài nguyên.

### 2.1. Bốn kiểu sự cố hay bị gộp nhầm

| Tình huống | Quan sát | Có thể làm gì? | Điều không nên suy ra |
|---|---|---|---|
| **Straggler** | Task vẫn tiến triển, chậm hơn các task cùng loại | Phân tích skew/I/O; cân nhắc speculative attempt | “Worker đã chết” |
| **Task failure** | Một attempt báo lỗi hoặc bị kết thúc | Phân loại lỗi; retry có budget; lưu reason | “Mọi lỗi đều retry được” |
| **Node failure / unavailable** | Không nhận heartbeat, connection mất, process exit | Chuyển task sang worker khác; phục hồi state | “Task cũ chắc chắn không còn side effect” |
| **Duplicate/late completion** | Hai attempt cùng task hoặc cùng message kết quả được gửi lại | Chỉ nhận một winner; dedup/fencing tại commit | “Hai kết quả hợp lệ thì cộng cả hai” |

**Điểm mấu chốt:** lỗi thời gian/lỗi tiến trình và lỗi **ngữ nghĩa dữ liệu** là hai lớp khác nhau. Cần vừa phục hồi việc làm, vừa bảo vệ kết quả không bị nhân bản hoặc lùi phiên bản.

## 3. Những định danh phải tách rời

Ví dụ một job có partition `P1`:

```text
jobId               = sales-daily-2026-11-01
generation          = G17
inputSnapshot       = S42
logicalPartitionId  = P1

attempt 1:
  attemptId         = P1#1
  workerNode        = B
  state             = RUNNING / STRAGGLER

attempt 2:
  attemptId         = P1#2
  workerNode        = E
  state             = ACCEPTED

attempt 1 finishes later:
  completion        = IGNORED (P1 already has accepted result)
```

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| `jobId/runId` | Một lần thực thi hoặc một lần chạy của hợp đồng dữ liệu | Liên kết mọi hoạt động và audit |
| `inputSnapshot/manifestVersion` | Tập nguồn bất biến hoặc vị trí nguồn đã chốt | Retry đọc đúng dữ liệu |
| `logicalPartitionId` | Phạm vi công việc cần hoàn thành **một lần về mặt logic** | Đếm đủ các partition |
| `attemptId` | Một lần thử cụ thể của partition | Theo dõi retry/speculation/side effects |
| `workerId/nodeId` | Tài nguyên thực thi attempt | Xác định node chậm/mất |
| `leaseEpoch/fencingToken` | Quyền hiện tại để commit hoặc ghi state | Ngăn chủ sở hữu cũ ghi |
| `partialResultId` | Kết quả trung gian của attempt | Staging, checksum, đối soát |
| `outputGeneration` | Tập kết quả tổng thể được công bố | Không trộn batch/rebuild cũ và mới |

Một `logicalPartitionId` có thể có nhiều attempt nhưng **không được có nhiều đóng góp vào cùng kết quả cuối** nếu hợp đồng yêu cầu mỗi partition đúng một lần.

### 3.1. Không lấy workerId làm khóa idempotency

Worker B có thể xử lý P1 rồi sau đó xử lý P3; retry P1 có thể chạy trên Worker E. Nếu dedup theo workerId, không thể nhận ra P1#1 và P1#2 là hai lần của **cùng công việc**.

Một khóa partial phù hợp thường chứa:

```text
(jobId, manifestVersion, logicalPartitionId, algorithmVersion)
```

Trong bảng staging có thể lưu thêm `attemptId`; coordinator quyết định **attempt được chọn**. Nếu thay đổi thuật toán hoặc tập nguồn, cần **generation/contractVersion mới**, không dùng khóa cũ rồi gộp lẫn.

## 4. Tác vụ chậm: tìm nguyên nhân trước khi nhân bản

### 4.1. Các nguyên nhân thường gặp

1. **Data skew:** P1 chứa nhiều bản ghi hơn P0; một tenant/khóa nóng chiếm phần lớn dữ liệu.
2. **Join fan-out:** một khóa join với nhiều bản tham chiếu, tạo hàng nghìn dòng từ một bản ghi.
3. **Sắp xếp và shuffle:** P1 phải spill xuống đĩa hoặc chờ network truyền dữ liệu.
4. **Garbage collection:** JVM dừng lâu vì áp lực heap/state.
5. **Phụ thuộc ngoại vi:** enrich bằng HTTP hoặc DB chậm, connection pool đã đầy.
6. **Tài nguyên node:** CPU bị chia sẻ, ổ đĩa chậm, mạng lỗi, bộ nhớ thiếu.
7. **Checkpoint hoặc upload partial:** xử lý đã xong nhưng bước lưu trạng thái/ghi kết quả kéo dài.
8. **Lệch cấu hình:** một worker dùng phiên bản schema, query hoặc số slot khác.
9. **Queue wait:** task chưa chạy, chỉ đang chờ scheduler; không nên xem như CPU execution chậm.
10. **Partition quá lớn:** ranh giới chia dữ liệu không cân bằng ngay từ đầu.

**Task chậm không nhất thiết là node lỗi.** Nếu P1 có 100 lần dữ liệu P0, tạo bản sao P1 nguyên vẹn trên node khác có thể vẫn rất chậm và chiếm tài nguyên gấp đôi.

### 4.2. Phát hiện straggler

Những dấu hiệu thường được kết hợp:

- Stage đã hoàn tất tỷ lệ đủ lớn các partition, chỉ còn vài task kéo dài.
- `taskElapsedMs` cao so với p50/p95 của **các task cùng loại và tương đương kích thước**.
- `progressRate` thấp hơn mức dự kiến và không do queue wait.
- Node có CPU/IO/GC/network bất thường.
- Một partition có `bytesRead`, `joinOutputRows` hoặc `stateSize` lớn bất thường.

Không coi “quá 60 giây” là bằng chứng chung; một backfill chứa 20 GB dữ liệu có thể cần lâu hơn một partition 20 MB. Ngưỡng nên dựa trên **dữ liệu quan sát**, workload và SLA.

### 4.3. Khi nào speculative execution có ích?

**Speculative execution** khởi động thêm attempt của **cùng logical task** trên worker khác khi attempt hiện tại có dấu hiệu chậm. Nếu bản sao nhanh hơn, job có thể kết thúc sớm.

```mermaid
flowchart TB
    P["Logical task P1"] --> A["Attempt P1#1<br/>Worker B chậm"]
    P --> B["Speculative P1#2<br/>Worker E"]
    B --> C["P1#2 hoàn tất trước"]
    C --> D{"Coordinator<br/>chọn một winner"}
    A --> E["P1#1 trả kết quả muộn"]
    D --> F["Staging: chỉ P1#2<br/>được chấp nhận"]
    E --> G["P1#1 bị bỏ qua;<br/>không cộng lần hai"]
```

Speculation **không phải** lựa chọn mặc định cho mọi task:

- Nếu nguyên nhân là **skew dữ liệu**, bản sao đọc đúng cùng dữ liệu vẫn chậm.
- Nếu nguồn có quota đọc hoặc sink bị quá tải, chạy hai bản làm tốn gấp đôi I/O.
- Nếu task có side effect như trừ tiền, gửi email, ghi API không idempotent, **không thể** an toàn cho chạy bản sao tự do.
- Với streaming stateful operator, việc tạo bản sao phải có giao thức checkpoint/ownership/commit; không giống copy một hàm `map` thuần túy.
- Nếu tập dữ liệu trên node ban đầu là dữ liệu local và việc đọc lại qua mạng đắt đỏ, bản sao có thể chậm hơn.

**Nguyên tắc:** chỉ speculative các phần có **đầu vào cố định, tính toán xác định, output staging tách biệt theo attempt** và có cơ chế chọn winner nguyên tử.

## 5. Retry: một task được chạy nhiều lần nhưng đóng góp chỉ một lần

Một attempt có thể thất bại do timeout, node rớt kết nối hoặc lỗi mạng khi trả kết quả. Coordinator cần phân loại:

| Nguyên nhân | Nên retry? | Điều kiện |
|---|---|---|
| Worker bị kill/mất kết nối | Thường có | Nguồn còn đọc được, state khôi phục, slot mới |
| Đọc object storage bị timeout/503 | Có thể | Retry budget, backoff, version nguồn cố định |
| Database tạm thời quá tải | Có thể | Giới hạn request, tránh retry storm |
| File checksum khác manifest | **Không âm thầm retry bằng bản file mới** | Điều tra source version/mismatch |
| JSON/schema không hợp lệ | Không tự sửa dữ liệu bằng retry | Quarantine và lỗi dữ liệu |
| Business ID trùng nhưng payload khác | Không chọn bản đến sau tùy ý | Phát hiện conflict |
| Thuật toán có lỗi xác định | Retry nhiều lần thường vô ích | Sửa phiên bản code/test trước |
| Sink timeout sau khi có thể đã commit | Chưa biết trạng thái | Tra idempotency key/transaction rồi quyết định |

### 5.1. Cùng input phải có cùng định danh nội dung

Retry P1 cần cùng:

```text
snapshotVersion = S42
partitionRange  = P1
referenceVersion = R7
schemaVersion = v3
algorithmVersion = a5
eventTimeScope = [start,end)
```

Không để P1#1 đọc object phiên bản cũ còn P1#2 đọc object phiên bản mới nhưng coordinator coi đó là cùng logical task. Đọc cùng tên file hoặc cùng đường dẫn **chưa đủ** để chứng minh nội dung bất biến.

### 5.2. Retry budget và backoff

Có thể giới hạn theo:

- Số lần thử của một partition, ví dụ tối đa ba attempt.
- Tổng thời gian còn lại của job/stage và thời gian chờ queue.
- Tỷ lệ retry toàn cụm trên mỗi đơn vị thời gian.
- Loại lỗi (mạng tạm thời khác lỗi dữ liệu xác định).
- Khả năng của nguồn/sink và quota của dịch vụ ngoài.

```text
P2#1 → worker C mất
backoff có jitter
P2#2 → worker F phục hồi
P2#2 → partial thành công
```

Nếu 2.000 partition cùng retry tức thời sau một lỗi cụm, số request đọc/ghi có thể tăng gấp bội. Điều tiết bằng admission control, concurrency limit, rate limit và backpressure.

### 5.3. Mất ACK không đồng nghĩa tác vụ chưa thành công

Một tình huống:

```text
Worker A ghi partial P0 thành công
Coordinator đã accept P0
Gói phản hồi ACCEPT bị mất
Worker A gửi lại thông báo completion P0
```

Lần thứ hai phải trả trạng thái **đã chấp nhận/đã tồn tại**, không thêm một contribution mới. Nếu hai attempt P0#1 và P0#2 cùng hoàn thành thì coordinator cũng không được cộng cả hai.

Đảm bảo này phải được đặt ở **nơi commit có thẩm quyền**, không chỉ ở bộ nhớ tạm của worker.

## 6. Nút ngừng hoạt động: heartbeat, lease và giả định mạng

### 6.1. Phát hiện node mất không phải phát hiện chính xác tuyệt đối

Coordinator có thể dùng heartbeat:

```text
Worker C phát heartbeat mỗi 2 giây
Coordinator không nhận trong 10 giây
→ đánh dấu worker C là SUSPECT/UNAVAILABLE
→ lên kế hoạch retry phần việc cần phục hồi
```

Các số là ví dụ, không phải cấu hình nên áp dụng chung.

Heartbeat có thể trễ vì mạng bị phân vùng, GC pause, CPU bị nghẽn hoặc chính coordinator chậm. Một node **có thể vẫn đang chạy tác vụ** mặc dù coordinator không nhìn thấy nó. Vì vậy cần cơ chế **fencing quyền ghi**, không chỉ “tin rằng worker cũ đã chết”.

### 6.2. Lease và fencing token

**Lease** là quyền sở hữu có thời hạn theo một giao thức. Khi lease hết hoặc bị thay, coordinator có thể cấp quyền cho worker mới. Tuy nhiên worker cũ có thể tiếp tục xử lý do chưa biết mình đã mất quyền.

Một kỹ thuật là dùng **fencing token/epoch tăng đơn điệu** cho mỗi quyền sở hữu:

```text
P2 / owner=C / fencingEpoch=11
Coordinator mất heartbeat C, chuyển quyền:
P2 / owner=F / fencingEpoch=12

Worker C cố ghi với epoch=11 → bị storage/sink từ chối
Worker F ghi với epoch=12      → hợp lệ
```

**Điểm quyết định là nơi ghi kết quả phải kiểm tra epoch**, thường với transaction/conditional write. Chỉ gửi số epoch trong message nhưng sink không kiểm tra thì không ngăn được stale writer.

Cũng cần phân biệt:

- **Attempt number:** thứ tự các lần thử của task, có thể chỉ là thông tin điều phối.
- **Fencing epoch:** token được cơ chế sở hữu **có thẩm quyền** cấp và kiểm tra.
- **Business version:** version của đơn hàng hoặc bản ghi nghiệp vụ.
- **Output generation:** phiên bản toàn báo cáo.

Không lấy “attempt lớn nhất” làm business version của một đơn.

### 6.3. Split brain và coordinator failover

Nếu có hai coordinator cùng tin mình đang là leader, cả hai có thể cấp task hoặc commit output. Cần leader election/transaction có thẩm quyền, epoch và cơ chế kiểm tra khi cập nhật trạng thái điều phối.

Một coordinator mới khởi động phải đọc **trạng thái bền vững**: partition nào đã accepted, generation nào đã công bố, checkpoint nguồn nào đang có hiệu lực. Nếu chỉ dựa trên một `HashMap` trong process cũ, failover có thể khiến job xử lý/ghi lại toàn bộ theo nghĩa sai.

### 6.4. Hủy task cũ chỉ là tối ưu tài nguyên

Sau khi P1#2 thắng, coordinator có thể yêu cầu P1#1 hủy. Nhưng:

- Cancel có thể đến muộn.
- Thread có thể không hỗ trợ interruption.
- RPC hoặc database transaction có thể đã bắt đầu trước khi nhận cancel.
- Một response đã được gửi có thể tới sau khi coordinator đổi quyền.

Vì vậy **cancellation không thay cho idempotent commit và fencing**. Nó chủ yếu giúp giải phóng tài nguyên sớm.

## 7. Vòng đời task, attempt và kết quả

Một state machine gợi ý:

```mermaid
flowchart TB
    P["Logical task PENDING"] --> R["Một hoặc nhiều attempt RUNNING"]
    R -->|Chậm bất thường| S["SPECULATIVE attempt bổ sung"]
    R -->|Lỗi tạm thời/node mất| T["Retry khi còn budget"]
    S --> V["Attempt tạo partial trong staging"]
    T --> R
    R --> V
    V --> C{"Commit kiểm tra snapshot,<br/>partition, epoch, winner"}
    C -->|Đầu tiên hợp lệ| A["PARTITION ACCEPTED"]
    C -->|Đã có winner| I["DUPLICATE/STALE → bỏ"]
    C -->|Sai version/không còn quyền| F["FENCED / FAILED"]
    A --> Q["Đủ mọi partition?"]
    Q -->|Chưa| R2["Chờ những task còn lại"]
    Q -->|Đủ| G["Global dedup + merge + reconcile"]
    G --> U["Staging READY → atomic publish"]
```

### 7.1. Tại sao cần staging?

Nếu mỗi attempt ghi thẳng:

```text
INSERT INTO revenue_by_region(region, amount)
VALUES ('Bắc', 50000);
```

thì P1#1 và P1#2 có thể cùng ghi **50.000** cho một event. Coordinator chọn winner *sau khi cả hai đã ghi* là quá muộn để ngăn side effect.

Thiết kế tốt hơn:

1. Mỗi attempt tạo partial vào vùng riêng có khóa `(job,partition,attempt)`.
2. Xác thực snapshot, schema, checksum, các bộ đếm và phạm vi partition.
3. Chọn một attempt thắng **bằng transaction hoặc CAS** trên `(job,partition)`.
4. Chỉ merge các partial đã được accept.
5. Khi đủ partition và đối soát thành công, công bố **output generation** mới một cách nguyên tử.

Chỉ ghi đúng một partial **mỗi partition** chưa đủ nếu dữ liệu sự kiện **có trùng xuyên các partition** hoặc join làm nhân bản dòng. Cần kiểm chứng **cả phạm vi dữ liệu nghiệp vụ**.

### 7.2. Partial và output generation khác nhau

Một `Partial(P1)` có thể hợp lệ nhưng job tổng thể vẫn không được công bố vì P2 chưa hoàn tất. Khi đó partial ở trạng thái staging; dashboard hoặc API sản xuất không nên đọc dữ liệu nửa chừng.

Một generation chỉ đạt trạng thái `READY` khi tất cả partition bắt buộc đã thành công theo **cùng snapshot/algorithm**, rồi đạt `PUBLISHED` khi chuyển pointer/transaction công bố.

## 8. Java 17: mô phỏng straggler, node mất và retry đúng nghĩa

Bài thực hành dùng một coordinator **tuần tự trong bộ nhớ** và dữ liệu cố định, để mô phỏng các thông báo hoàn thành **theo nhiều thứ tự**. Chương trình không khởi động nhiều thread/node thật và không có heartbeat/lease/timer thực tế; nó minh họa **quyết định logic** về kết quả nào được nhận khi có nhiều attempt.

### 8.1. Dữ liệu và hợp đồng

- Bốn logical partition `P0,P1,P2,P3` thuộc snapshot giả lập `S42`, mỗi partition có **3 raw record**, tổng cộng 12.
- Một attempt có thể đọc lại đúng partition và tạo `Partial` chứa các kết quả parse/validate theo hợp đồng, bao gồm bản bị reject.
- `P0#1` thành công; `P1#1` chậm, attempt `P1#2` thắng, `P1#1` gửi kết quả muộn và bị bỏ qua.
- Worker C xử lý `P2#1` bị đánh dấu mất; một response cũ được mô phỏng tới sau và bị **FENCED**; `P2#2` chạy trên F và thành công.
- `P3#1` có lỗi I/O tạm thời; `P3#2` thành công, sau đó cùng thông báo completion được gửi lại, bị bỏ qua.
- Coordinator chỉ cho **một partial accepted mỗi logical partition**. Kết quả khác nội dung cho cùng partition/snapshot bị coi là conflict, không chọn ngẫu nhiên.
- Bản trùng eventId `E02` xuất hiện ở **hai partition P0 và P1**, nên phải dedup **toàn cục sau khi chọn partial thắng**. Đây là mô phỏng tập trung; production có thể shuffle theo eventId/state store.
- Chỉ `PAID` được tính doanh thu; `CANCELLED` bị lọc. Snapshot vùng `C01→Bắc`, `C02→Nam`; `C99` là unmatched.
- Group theo **tumbling window 5 phút UTC từ event time**, dùng `Instant`; amount VND nguyên không âm nhưng chính sách chỉ chấp nhận **dương**.
- Job chỉ được công bố nếu **đủ cả bốn partition**, đọc cùng `S42` và đối soát số dòng/kết quả.

### 8.2. Bảng dữ liệu nguồn cố định

| Partition | Event | Customer | Status | Amount (VND) | Event time (UTC) | Ý nghĩa |
|---|---|---|---|---:|---|---|
| P0 | E01 | C01 | PAID | 100000 | 09:00:10 | Bắc / cửa sổ 09:00 |
| P0 | E02 | C02 | PAID | 80000 | 09:01:00 | Nam / 09:00 |
| P0 | E03 | C01 | CANCELLED | 40000 | 09:03:00 | Filter nghiệp vụ |
| P1 | E04 | C01 | PAID | 50000 | 09:02:00 | Bắc / 09:00 |
| P1 | E05 | C02 | PAID | 70000 | 09:06:00 | Nam / 09:05 |
| P1 | E02 | C02 | PAID | 80000 | 09:01:00 | Bản sao E02 từ P0 |
| P2 | E06 | C01 | PAID | 30000 | 09:07:00 | Bắc / 09:05 |
| P2 | E07 | C99 | PAID | 20000 | 09:02:20 | Thiếu reference |
| P2 | E08 | C02 | PAID | `"bad"` | 09:04:00 | Invalid amount |
| P3 | E09 | C01 | PAID | 20000 | 09:05:15 | Bắc / 09:05 |
| P3 | E10 | C02 | PAID | 40000 | 09:09:00 | Nam / 09:05 |
| P3 | E11 | C02 | PAID | 60000 | 09:04:10 | Nam / 09:00 |

Dữ liệu có **12 raw**, **1 invalid**, **1 duplicate toàn cục**, **1 filtered**, **1 unmatched** và **8 event included**. Tổng đúng là **450.000 VND** ở bốn nhóm `(windowStart,region)`.

### 8.3. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class DistributedAttemptsDemo {
    enum Status { PAID, CANCELLED }

    record RawOrder(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Order(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(Order order) implements ParseResult {}
    record Bad(String eventId, String reason) implements ParseResult {}

    record Task(
        String partitionId, String snapshotId, List<RawOrder> rows
    ) {
        Task {
            rows = List.copyOf(rows);
        }
    }

    record Attempt(
        String partitionId, int number, String node, String snapshotId
    ) {}

    record Partial(
        String partitionId, String snapshotId, List<ParseResult> rows
    ) {
        Partial {
            rows = List.copyOf(rows);
        }
    }

    record Enriched(Order order, String region) {}
    record GroupKey(Instant start, String region) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }

    static String normalize(String text) {
        return text == null
            ? null : text.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String statusText = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Bad("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Bad(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Bad(id, "MISSING_CUSTOMER");
        if (!"PAID".equals(statusText)
                && !"CANCELLED".equals(statusText))
            return new Bad(id, "INVALID_STATUS");

        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+"))
            return new Bad(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Bad(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null
                || raw.occurredAtText().isBlank())
            return new Bad(id, "MISSING_TIMESTAMP");

        try {
            Instant eventTime = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();

            return new Good(new Order(
                id, orderId, customerId,
                Status.valueOf(statusText), amount, eventTime));
        } catch (DateTimeParseException ex) {
            return new Bad(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static Partial buildPartial(Task task) {
        return new Partial(
            task.partitionId(), task.snapshotId(),
            task.rows().stream()
                .map(DistributedAttemptsDemo::parse)
                .toList());
    }

    static final class Coordinator {
        private final Map<String, Task> manifest = new TreeMap<>();
        private final Map<String, Partial> accepted = new TreeMap<>();
        private final Map<String, Integer> attemptNumbers =
            new HashMap<>();
        private final Set<Attempt> issued = new HashSet<>();
        private final Set<Attempt> failed = new HashSet<>();
        private final Set<String> offlineNodes = new HashSet<>();

        private int attemptsStarted;
        private int acceptedCount, ignoredCount, fencedCount;
        private int failedCount, lostNodes;

        Coordinator(List<Task> tasks) {
            for (Task t : tasks) {
                if (manifest.putIfAbsent(
                        t.partitionId(), t) != null) {
                    throw new IllegalArgumentException(
                        "DUPLICATE_PARTITION " + t.partitionId());
                }
            }
        }

        Attempt start(String partition, String node) {
            Task task = manifest.get(partition);
            if (task == null || accepted.containsKey(partition)
                    || offlineNodes.contains(node)) {
                throw new IllegalStateException(
                    "CANNOT_START " + partition);
            }

            int number = attemptNumbers.merge(
                partition, 1, Integer::sum);
            Attempt attempt = new Attempt(
                partition, number, node, task.snapshotId());
            issued.add(attempt);
            attemptsStarted++;
            System.out.printf(
                "START %s#%d %s%n",
                partition, number, node);
            return attempt;
        }

        void nodeLost(String node) {
            if (offlineNodes.add(node)) {
                lostNodes++;
            }
            System.out.println("NODE_LOST " + node);
        }

        void markFailed(Attempt attempt, String reason) {
            if (!issued.contains(attempt) || !failed.add(attempt)) {
                throw new IllegalStateException(
                    "UNKNOWN_OR_ALREADY_FAILED_ATTEMPT");
            }
            failedCount++;
            System.out.printf(
                "FAILED %s#%d %s%n",
                attempt.partitionId(), attempt.number(), reason);
        }

        void finish(Attempt attempt, Partial partial) {
            if (!issued.contains(attempt)) {
                throw new IllegalStateException(
                    "UNISSUED_ATTEMPT");
            }
            if (offlineNodes.contains(attempt.node())
                    || failed.contains(attempt)) {
                fencedCount++;
                System.out.printf(
                    "FENCED %s#%d %s%n",
                    attempt.partitionId(), attempt.number(),
                    attempt.node());
                return;
            }

            Task expected = manifest.get(attempt.partitionId());
            if (expected == null
                    || !expected.snapshotId().equals(
                        attempt.snapshotId())
                    || !expected.snapshotId().equals(
                        partial.snapshotId())
                    || !attempt.partitionId().equals(
                        partial.partitionId())
                    || expected.rows().size() != partial.rows().size()) {
                throw new IllegalStateException(
                    "PARTIAL_MANIFEST_MISMATCH");
            }

            Partial previous = accepted.putIfAbsent(
                attempt.partitionId(), partial);
            if (previous != null) {
                if (!previous.equals(partial)) {
                    throw new IllegalStateException(
                        "CONFLICTING_PARTIAL");
                }
                ignoredCount++;
                System.out.printf(
                    "DUPLICATE_IGNORED %s#%d %s%n",
                    attempt.partitionId(), attempt.number(),
                    attempt.node());
                return;
            }

            acceptedCount++;
            System.out.printf(
                "ACCEPT %s#%d %s%n",
                attempt.partitionId(), attempt.number(),
                attempt.node());
        }

        boolean complete() {
            return accepted.keySet().equals(manifest.keySet());
        }

        List<ParseResult> acceptedRows() {
            if (!complete()) {
                throw new IllegalStateException(
                    "MISSING_PARTITION");
            }
            // Đọc các partial đã accept; KHÔNG đọc mọi attempt.
            return manifest.keySet().stream()
                .flatMap(id -> accepted.get(id).rows().stream())
                .toList();
        }

        void summary() {
            System.out.printf(
                "logicalTasks=%d attemptsStarted=%d accepted=%d " +
                "ignored=%d fenced=%d failedAttempts=%d " +
                "nodeFailures=%d complete=%s%n",
                manifest.size(), attemptsStarted, acceptedCount,
                ignoredCount, fencedCount, failedCount,
                lostNodes, complete());
        }
    }

    static Instant windowStart(Instant time) {
        long seconds = Math.floorDiv(
            time.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(seconds);
    }

    static RawOrder row(
        String eventId, String orderId, String customer,
        String status, String amount, String time
    ) {
        return new RawOrder(
            eventId, orderId, customer, status, amount, time);
    }

    public static void main(String[] args) {
        String snapshot = "S42";

        List<Task> tasks = List.of(
            new Task("P0", snapshot, List.of(
                row("E01", "O101", "C01", "PAID", "100000",
                    "2026-11-01T09:00:10Z"),
                row("E02", "O102", "C02", "PAID", "80000",
                    "2026-11-01T09:01:00Z"),
                row("E03", "O103", "C01", "CANCELLED", "40000",
                    "2026-11-01T09:03:00Z")
            )),
            new Task("P1", snapshot, List.of(
                row("E04", "O104", "C01", "PAID", "50000",
                    "2026-11-01T09:02:00Z"),
                row("E05", "O105", "C02", "PAID", "70000",
                    "2026-11-01T09:06:00Z"),
                row("E02", "O102", "C02", "PAID", "80000",
                    "2026-11-01T09:01:00Z")
            )),
            new Task("P2", snapshot, List.of(
                row("E06", "O106", "C01", "PAID", "30000",
                    "2026-11-01T09:07:00Z"),
                row("E07", "O107", "C99", "PAID", "20000",
                    "2026-11-01T09:02:20Z"),
                row("E08", "O108", "C02", "PAID", "bad",
                    "2026-11-01T09:04:00Z")
            )),
            new Task("P3", snapshot, List.of(
                row("E09", "O109", "C01", "PAID", "20000",
                    "2026-11-01T09:05:15Z"),
                row("E10", "O110", "C02", "PAID", "40000",
                    "2026-11-01T09:09:00Z"),
                row("E11", "O111", "C02", "PAID", "60000",
                    "2026-11-01T09:04:10Z")
            ))
        );

        Coordinator c = new Coordinator(tasks);
        Attempt p0a1 = c.start("P0", "A");
        Attempt p1a1 = c.start("P1", "B");
        Attempt p2a1 = c.start("P2", "C");
        Attempt p3a1 = c.start("P3", "D");

        c.finish(p0a1, buildPartial(tasks.get(0)));

        // Worker C bị đánh dấu ngừng hoạt động; callback cũ bị fence.
        c.nodeLost("C");
        c.finish(p2a1, buildPartial(tasks.get(2)));

        // P3 lỗi I/O tạm thời; coordinator sẽ retry.
        c.markFailed(p3a1, "TRANSIENT_IO");

        // P1#1 chậm; speculative attempt mới về trước.
        Attempt p1a2 = c.start("P1", "E");
        c.finish(p1a2, buildPartial(tasks.get(1)));
        c.finish(p1a1, buildPartial(tasks.get(1))); // late result

        Attempt p2a2 = c.start("P2", "F");
        c.finish(p2a2, buildPartial(tasks.get(2)));

        Attempt p3a2 = c.start("P3", "G");
        Partial p3Result = buildPartial(tasks.get(3));
        c.finish(p3a2, p3Result);
        c.finish(p3a2, p3Result); // completion ACK bị lặp

        c.summary();

        List<ParseResult> raw = c.acceptedRows();
        List<Bad> invalid = raw.stream()
            .filter(r -> r instanceof Bad)
            .map(r -> (Bad) r).toList();

        List<Order> valid = raw.stream()
            .filter(r -> r instanceof Good)
            .map(r -> ((Good) r).order()).toList();

        // Phải dedup xuyên P0 và P1, không chỉ theo từng worker.
        Map<String, Order> unique = new LinkedHashMap<>();
        int duplicateEvents = 0;
        for (Order order : valid) {
            Order before = unique.putIfAbsent(
                order.eventId(), order);
            if (before == null) continue;
            if (!before.equals(order)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID " + order.eventId());
            }
            duplicateEvents++;
        }

        List<Order> paid = unique.values().stream()
            .filter(o -> o.status() == Status.PAID)
            .toList();

        Map<String, String> reference = Map.of(
            "C01", "Bắc", "C02", "Nam");

        List<Order> unmatched = paid.stream()
            .filter(o -> !reference.containsKey(o.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(o -> Optional.ofNullable(
                    reference.get(o.customerId()))
                .map(region -> new Enriched(o, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = included.stream().collect(
            Collectors.toMap(
                e -> new GroupKey(
                    windowStart(e.order().occurredAt()),
                    e.region()),
                e -> new Totals(1L, e.order().amount()),
                Totals::merge
            )
        );

        System.out.printf(
            "raw=%d valid=%d invalid=%d duplicateEvents=%d " +
            "unique=%d filtered=%d paid=%d unmatched=%d " +
            "included=%d groups=%d%n",
            raw.size(), valid.size(), invalid.size(),
            duplicateEvents, unique.size(),
            unique.size() - paid.size(), paid.size(),
            unmatched.size(), included.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing(
                    (Map.Entry<GroupKey, Totals> e) ->
                        e.getKey().start())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                entry.getKey().start(),
                entry.getKey().region(),
                entry.getValue().count(),
                entry.getValue().revenue().toPlainString()));

        long reportCount = report.values().stream()
            .mapToLong(Totals::count).sum();
        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString());

        invalid.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(o ->
            System.out.println("UNMATCHED " + o.eventId()));

        if (!c.complete()
                || raw.size() != invalid.size() + valid.size()
                || valid.size() != duplicateEvents + unique.size()
                || unique.size()
                   != unique.size() - paid.size() + paid.size()
                || paid.size() != unmatched.size() + included.size()
                || reportCount != included.size()
                || revenue.compareTo(
                    new BigDecimal("450000")) != 0) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }
    }
}
```

### 8.4. Kết quả dự kiến

```text
START P0#1 A
START P1#1 B
START P2#1 C
START P3#1 D
ACCEPT P0#1 A
NODE_LOST C
FENCED P2#1 C
FAILED P3#1 TRANSIENT_IO
START P1#2 E
ACCEPT P1#2 E
DUPLICATE_IGNORED P1#1 B
START P2#2 F
ACCEPT P2#2 F
START P3#2 G
ACCEPT P3#2 G
DUPLICATE_IGNORED P3#2 G
logicalTasks=4 attemptsStarted=7 accepted=4 ignored=2 fenced=1 failedAttempts=1 nodeFailures=1 complete=true
raw=12 valid=11 invalid=1 duplicateEvents=1 unique=10 filtered=1 paid=9 unmatched=1 included=8 groups=4
2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
2026-11-01T09:00:00Z | Nam | count=2 | revenue=140000
2026-11-01T09:05:00Z | Bắc | count=2 | revenue=50000
2026-11-01T09:05:00Z | Nam | count=2 | revenue=110000
reportCount=8 reportRevenue=450000
REJECT E08 INVALID_AMOUNT
UNMATCHED E07
```

### 8.5. Hai tầng chống đếm trùng

Có **hai loại trùng** phải xử lý riêng.

**Tầng attempt/partition:**

```text
P1#1 và P1#2 cùng đọc P1.
Nếu cộng cả hai partial:
  mọi record ở P1 bị tính hai lần.

Coordinator chỉ ACCEPT một partial của P1.
```

**Tầng event nghiệp vụ:**

```text
P0 chứa E02.
P1 chứa E02 cùng nội dung.
Dù chọn đúng một partial P0 và một partial P1,
E02 vẫn xuất hiện hai lần ở hai logical partitions.

Global dedup theo eventId loại một bản E02.
```

Kết quả cuối cần **cả hai bảo đảm**, không chỉ một trong hai.

### 8.6. Đối soát từ đầu vào đến công bố

```text
Logical partitions:
  required = 4
  accepted = 4
  missing = 0

Attempt execution:
  started = 7
  accepted completion reports = 4
  ignored reports = 2
  fenced reports = 1
  failed attempt (không có completion report) = 1

Lưu ý: started không bằng tổng tất cả trạng thái
"completion report" theo từng lần gọi, vì một attempt
có thể phát nhiều completion message hoặc chưa phát.
Trong demo:
  7 distinct attempts started.
  P0#1, P1#2, P2#2, P3#2 accepted;
  P1#1 returned late, P3#2 returned twice;
  P2#1 response fenced; P3#1 failed.
  4 + 1 (P1#1) + 1 (P2#1) + 1 (P3#1) = 7 distinct attempts.

Raw data after accepting exactly one partial per partition:
  raw = 12
  invalid = 1
  valid = 11

  valid = duplicateEvents + unique
        = 1 + 10

  unique = filtered + paid
         = 1 + 9

  paid = unmatched + included
       = 1 + 8

  included = SUM(report.count) = 8

09:00 Bắc: 100000 + 50000 = 150000
09:00 Nam:  80000 + 60000 = 140000
09:05 Bắc:  30000 + 20000 =  50000
09:05 Nam:  70000 + 40000 = 110000

reportRevenue = 150000 + 140000 + 50000 + 110000
              = 450000 VND
```

Phân biệt **số lần gửi báo cáo hoàn tất** và **số attempt duy nhất**; một attempt có thể gửi completion nhiều lần do mất ACK, và một attempt thất bại có thể không gửi completion. Vì vậy không cộng máy móc `accepted + ignored + fenced + failed` rồi đồng nhất với số attempt trong mọi hệ thống.

### 8.7. Giới hạn của mô hình Java

- `Coordinator` dùng `HashMap`/`HashSet` và hoạt động **tuần tự trong một JVM**; `finish()` không phải giao dịch atomically giữa nhiều máy. Ở production phải dùng storage/transaction/CAS, leader epoch và giao thức commit bền vững.
- `nodeLost()` là một **sự kiện điều phối thủ công**, không phải phép phát hiện lỗi bằng heartbeat thực. `FENCED` chỉ là quyết định ở simulator; **không bảo vệ được external sink** nếu worker cũ có quyền ghi trực tiếp.
- `Partial` trong mô phỏng có `snapshotId` và kiểm tra số dòng. **Chưa kiểm tra checksum/bytes nguồn**; cùng snapshotId giả nhưng bytes khác vẫn có thể lọt qua. Production phải kiểm tra object version/manifest/checksum đáng tin cậy.
- `P1#1` và `P1#2` có cùng đầu vào; Java giả định chúng tạo cùng `Partial`. Nếu kết quả khác vì code không thuần túy, reference thay đổi hoặc sort/tie-break không xác định, `CONFLICTING_PARTIAL` phải được điều tra.
- `acceptedRows()` gom tất cả kết quả về một process để dễ diễn giải; engine phân tán có thể làm **shuffle global dedup và aggregation** theo key, không nên bắt coordinator giữ hàng tỷ event trong RAM.
- Chương trình chưa có **real-time scheduler**, thời gian chờ, retry budget, backpressure, state checkpoint, event-time watermark, idempotent database sink hoặc failure recovery thực.
- Ví dụ dùng các sự kiện thanh toán độc lập. Nếu là **state snapshot của cùng orderId qua nhiều version**, phải áp dụng business version và rút đóng góp cũ, không chỉ distinct eventId.
- `BigDecimal` đủ cho ví dụ VND; thực tế cần quy tắc currency/precision/rounding và kiểm tra overflow của bộ đếm.
- Demo minh họa **sự đúng logic**, không đưa ra bằng chứng về throughput, latency hay exactly-once end-to-end. Content QA STEP 6 và biên dịch/test nằm ngoài bước viết bài của worker.

## 9. Khi có hai kết quả hợp lệ của cùng partition

### 9.1. Hai attempt trả cùng nội dung

```text
P1#1 → checksum partial X
P1#2 → checksum partial X
```

Nếu snapshot và thuật toán được chốt và hai partial tương đương, coordinator chọn một kết quả. Không cần đếm lại P1 chỉ vì có hai worker tính ra cùng số.

### 9.2. Hai attempt trả kết quả khác nhau

```text
P1#1 → 3 records, sum=200000
P1#2 → 3 records, sum=210000
```

Đây là tín hiệu đáng điều tra:

- Đầu vào thay đổi giữa hai attempt.
- Join snapshot không đồng nhất.
- Thuật toán có state hoặc sử dụng `Instant.now()` không đúng hợp đồng.
- Dùng `double` và thay đổi thứ tự merge gây sai số máy.
- Cùng `eventId` nhưng nguồn có payload khác.
- Một attempt đọc thiếu/đọc trùng, hoặc task được phân chia sai.

Không “chọn bản lớn hơn” hoặc “chọn worker hoàn thành sau” nếu không có quy tắc đã được chứng minh. Cần đối chiếu source version, checksum, số dòng, output hash và log lineage.

### 9.3. Partial có state không kết hợp được

Một partial `SUM` và `COUNT` có thể merge theo `(sum,count)` sau khi bảo đảm phân vùng đúng. Nhưng:

- **AVG của các AVG** thường sai nếu mỗi partition có số phần tử khác nhau; giữ `(sum,count)`.
- **COUNT DISTINCT** xuyên partition không thể lấy tổng local distinct counts khi một ID xuất hiện nhiều partition; cần set/merge hoặc thuật toán sketch phù hợp.
- **MIN/MAX** có thể merge nhưng khi xóa/sửa cực trị, state chỉ lưu một giá trị không đủ để retract.
- **Median chính xác** không thể suy ra từ `(sum,count,min,max)` bất kỳ.
- **Join 1:N** có thể làm tăng số dòng trước aggregate; một phép cộng kết hợp không chữa được fan-out sai.

Tính kết hợp là **điều kiện của phép gộp partial**, không bảo đảm toàn pipeline đã giữ đúng ngữ nghĩa.

## 10. Khi node mất ngay giữa bước ghi sink

Tình huống khó:

```text
Worker A tính P0.
Worker A gửi INSERT tới database.
Database commit thành công.
ACK từ database bị mất.
Worker A chết.
Coordinator retry P0 trên Worker B.
Worker B gửi INSERT lần nữa.
```

Nếu câu lệnh ghi không có idempotency key, dữ liệu có thể bị nhân đôi. Phải thiết kế ở **phía nhận ghi**:

- Unique key cho đóng góp dựa trên eventId hoặc `(job,partition,generation)` tùy grain.
- Conditional `UPSERT`/CAS theo business version.
- Transaction để state/offset và output được phối hợp trong phạm vi khả thi.
- Outbox/inbox hoặc log mutation bền vững cho side effect qua nhiều hệ thống.
- Reconciliation để kiểm tra commit không chắc chắn trước khi retry.

**Client timeout hoặc worker chết không chứng minh sink chưa commit.**

### 10.1. Ví dụ ý tưởng chọn một winner bằng khóa duy nhất

```sql
-- SQL khái niệm theo cú pháp PostgreSQL.
-- Cần transaction và unique constraint thật ở production.
CREATE TABLE accepted_partition (
    job_id TEXT NOT NULL,
    manifest_version TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    partial_object_ref TEXT NOT NULL,
    PRIMARY KEY (job_id, manifest_version, partition_id)
);

INSERT INTO accepted_partition (
    job_id, manifest_version, partition_id,
    attempt_id, partial_object_ref
)
VALUES (
    :job_id, :manifest_version, :partition_id,
    :attempt_id, :partial_object_ref
)
ON CONFLICT (job_id, manifest_version, partition_id)
DO NOTHING;
```

Khóa chính giúp **một dòng winner mỗi partition** khi các writer cạnh tranh. Nhưng nó **chưa tự**:

- Xác thực partial có đúng checksum/schema/reference snapshot không.
- Kiểm tra writer còn quyền/epoch hợp lệ không.
- Ngăn attempt ghi **side effect khác** bên ngoài bảng.
- Công bố atomically toàn bộ report khi mới 3/4 partition.
- Xử lý hai kết quả khác nhau như một conflict có metric.

Cần kiểm tra quyền, tính toàn vẹn và kết quả commit trong giao thức tổng thể. Nếu `INSERT` thất bại do conflict, phải đọc bản đã được accept và so sánh metadata/hash chứ không suy “thành công” theo nghĩa report đã được công bố.

## 11. Khôi phục stateful streaming phức tạp hơn retry một batch shard

Một task batch bất biến có thể được tính lại từ đầu vào cố định. Nhưng streaming operator liên tục duy trì state, timer và tiến độ nguồn:

```text
Operator keyed state:
  eventId dedup
  orderId → currentOrderVersion
  (window,region) → (count,sum)
  timers, watermark

Source progress:
  offsets/sequence per partition

Sink:
  current result version / changelog transaction
```

Khi node giữ operator chết, không thể chỉ chạy `new Worker()` với `HashMap` rỗng rồi tiếp tục từ **offset mới nhất**. Như vậy mất tất cả state trước đó và bỏ qua event cần thiết.

### 11.1. Khôi phục từ checkpoint

Một giao thức điển hình ở mức khái niệm:

1. Engine tạo checkpoint **nhất quán** cho state và vị trí nguồn.
2. Khi worker lỗi, coordinator tìm checkpoint đã commit được phép khôi phục.
3. Worker mới restore state, timer, watermark và partition assignment theo bảo đảm của engine.
4. Source replay các bản sau checkpoint từ vị trí phù hợp.
5. Sink áp dụng output theo transactional/idempotent protocol để không đếm trùng.
6. Hệ thống giám sát backlog, thời gian catch-up và dữ liệu quá retention.

`Exactly-once` chỉ được bảo đảm **trong phạm vi mà source, state backend và sink tương thích với giao thức đó**. Một HTTP call bên ngoài không idempotent vẫn có thể được thực hiện lặp.

### 11.2. Checkpoint và offset phải nhất quán

Giả sử P1 đã cộng `E01` vào state nhưng crash:

| State khôi phục | Offset khôi phục | Nguy cơ |
|---|---|---|
| Đã có E01 | Vẫn trước E01 | Replay có thể cộng E01 lần hai |
| Chưa có E01 | Đã sau E01 | E01 có thể bị bỏ |
| Cặp state/offset nhất quán | Đúng mốc checkpoint | Có cơ sở xử lý lại theo bảo đảm của engine |

Nếu sink đã công bố output ngoài checkpoint, còn phải ngăn bản output cũ hoặc retry ghi sai thứ tự, ví dụ bằng resultVersion/generation hoặc transactional sink.

### 11.3. Rescale và re-partition

Khi cluster tăng/giảm worker, một khóa `orderId` có thể chuyển chủ sở hữu. Cần lưu và chuyển state theo khóa, đảm bảo old owner không tiếp tục commit sau khi new owner nhận quyền.

Việc di chuyển state, watermark/timer và hàng đợi còn phụ thuộc engine. Một phương pháp tự làm bằng nhiều `HashMap` ở các JVM khác nhau sẽ không tự đáp ứng yêu cầu nhất quán phân tán.

## 12. Event time, watermark và task chậm

Một worker chậm xử lý partition có thể ảnh hưởng **tiến triển watermark** của operator đọc nhiều nguồn. Ví dụ:

```text
Partition A đã xử lý tới eventTime 09:20
Partition B bị nghẽn, mới xử lý tới 09:04
Partition C tạm thời idle
```

Nếu hợp đồng watermark đợi partition chậm, cửa sổ `[09:00,09:05)` có thể chưa được chốt, mặc dù A đã tiến rất xa. Nếu đánh dấu B/C idle quá sớm để ép watermark tiến, sự kiện của chúng đến lại có thể thành **late**.

**Task elapsed time, processing-time timeout và event-time watermark không phải một.**

### 12.1. Hạn mức chờ không được làm mất event đúng ngày

Sự kiện có `occurredAt=09:02` nhưng bị backlog rồi mới xử lý lúc `09:15` vẫn thuộc event-time window `[09:00,09:05)`. Nó có được chấp nhận sau khi window đã phát hay không phụ thuộc:

- Watermark hiện tại và chính sách allowed lateness.
- State còn tồn tại/TTL.
- Output sink hỗ trợ update/retraction không.
- Có nhánh side output/backfill/correction cho dữ liệu quá hạn không.

Không được tự thay event time bằng processing time để làm cho sự kiện “không trễ”.

### 12.2. Speculation không thay thế watermark

Chạy bản sao task chậm có thể giúp hoàn thành một phần việc sớm hơn, nhưng **không bảo đảm** mọi event time cũ đã đến đủ từ những nguồn khác. Không dùng “có một attempt thắng” làm bằng chứng rằng cửa sổ hoặc kỳ kế toán đã chốt.

## 13. Batch, micro-batch và xử lý phân tán: điểm phục hồi khác nhau

| Mô hình | Đơn vị công việc | Khi lỗi | Phạm vi cần bảo vệ |
|---|---|---|---|
| **Batch với manifest bất biến** | File, range, partition, shuffle task | Retry task/attempt, recompute partial | Một accepted partial per partition, đúng snapshot, atomic publish |
| **Micro-batch** | Đoạn offset hữu hạn mỗi đợt | Replay micro-batch, restore state xuyên đợt | Checkpoint state+offset, sink idempotent |
| **Streaming liên tục** | Operator/keyed partition + state/timer | Restore checkpoint, rebalance, replay | State ownership, watermark, event-time correctness, output version |
| **Phân tán có side effects** | RPC/task có tác động bên ngoài | Trạng thái commit có thể bất định | Fencing, idempotency key, transaction/outbox |
| **Chạy bù/rebuild** | Snapshot lịch sử + catch-up CDC | Retry generation, không ghi đè live | Snapshot/H, staging, version, conditional cutover |

### 13.1. Batch retry không tự giải quyết global dedup

Nếu dữ liệu trong P0 và P1 đều chứa `E02`, việc accept chính xác **một partial P0 và một partial P1** vẫn giữ hai bản `E02`. Cần global dedup theo eventId trước khi cộng doanh thu, hoặc một giao thức định tuyến sự kiện cùng ID đến một owner.

### 13.2. Micro-batch retry không được nhân state

Giả sử micro-batch N tạo doanh thu tăng 100.000 và đã được ghi vào sink, nhưng checkpoint bị rollback rồi batch N chạy lại. Nếu sink nhận thêm một delta +100.000 không có mutation ID, tổng bị nhân. Cần cơ chế transactional commit hoặc idempotent mutation theo `(batchId,groupKey,sequence)`.

### 13.3. Backfill không được overwrite phiên bản live mới

Một job chạy bù đọc snapshot cũ có thể hoàn thành **sau** job live. Kết quả “hoàn thành sau” không mặc nhiên mới hơn về dữ liệu. Dùng source/business version hoặc generation/cutover có fence:

```text
1. Build G2 từ snapshot S42 trong staging.
2. Catch-up CDC sau mốc H tương ứng snapshot.
3. Dedup và đối soát G2 với nguồn.
4. Atomic CAS: publishedGeneration G1 → G2.
5. Các worker G1 cũ không được ghi đè G2.
```

Mốc `H` phải lấy theo giao thức snapshot/log nhất quán; một timestamp hệ thống tự đặt không thay thế log position.

## 14. Điều tiết tải và ngăn retry storm

### 14.1. Tăng bản sao có thể khiến straggler tệ hơn

Nếu P1 chậm vì object storage đang trả 503, chạy thêm 20 bản sao P1 có thể làm tăng số request và kéo dài sự cố.

Cần giới hạn:

- **Speculative attempts tối đa** cho một logical task.
- **Tỷ lệ task được speculation** trong một stage.
- **Max in-flight/slots** theo worker và cluster.
- **Retry budget**, exponential backoff và jitter.
- **Thời gian chờ queue** và deadline cho từng attempt.
- **Rate limit** theo nguồn, tenant, API và sink.
- **Buffer/state/memory** theo partition.
- **Độ ưu tiên** giữa retry thiết yếu và speculative attempt tối ưu hiệu năng.

### 14.2. Tối ưu nguyên nhân gốc

Nếu P1 chứa một hot key làm join fan-out, có thể cần:

- Chuẩn hóa/cardinality check trước join.
- Broadcast bảng tham chiếu nhỏ đúng snapshot.
- Chia nhỏ dữ liệu theo grain có thể cộng/gộp.
- Salt key hoặc multi-stage aggregation **nếu giữ được ngữ nghĩa**.
- Giới hạn bộ nhớ/shuffle và spill, tối ưu query và số phân vùng.
- Đặt resource requests/limits cân xứng với partition size.

Không chia tùy tiện một stateful operator theo key nếu hành động ấy làm cùng `orderId` có hai chủ sở hữu ghi cạnh tranh.

### 14.3. Backpressure phải đi cùng lưu dữ liệu an toàn

Khi consumer chậm và nguồn gửi liên tục, broker backlog tăng. Để giảm áp lực có thể pause/poll chậm, nhưng cần theo dõi **retention**; nếu consumer chưa kịp đọc mà nguồn đã xóa log, có thể mất dữ liệu.

Một giải pháp “timeout rồi ack bỏ event” không phù hợp với yêu cầu báo cáo chính xác nếu không có side output/bù. **Thất bại do quá tải phải được phân loại khác dữ liệu sai nghiệp vụ.**

## 15. Quan sát và tìm nguyên nhân khi job bị treo

### 15.1. Metric theo logical task và attempt

| Metric | Cần trả lời |
|---|---|
| `logical_tasks_expected` | Có bao nhiêu partition bắt buộc? |
| `logical_tasks_accepted` | Bao nhiêu partition đã có winner? |
| `logical_tasks_missing` | Còn thiếu partition nào trước khi publish? |
| `attempts_started_total` | Mỗi partition đang/đã có bao nhiêu lần thử? |
| `attempt_duration_ms_p50/p95/p99` | Độ lệch thời gian của các attempt cùng loại |
| `attempt_progress_rate` | Task đang tiến hay đứng? |
| `speculative_attempts_total` | Có bao nhiêu bản sao được khởi động? |
| `speculation_wins_total` | Bao nhiêu lần bản sao giúp hoàn tất nhanh hơn? |
| `stale_completion_ignored_total` | Bao nhiêu completion bị bỏ do winner đã tồn tại? |
| `fenced_writes_total` | Bao nhiêu writer mất quyền vẫn cố ghi? |
| `attempt_retry_total{reason}` | Retry do node, I/O, quota hay lỗi khác? |
| `node_heartbeat_age_ms` | Node nào có dấu hiệu unavailable? |
| `node_failures_total` | Có bao nhiêu lần chuyển trạng thái node? |
| `partial_checksum_mismatch_total` | Bao nhiêu partial không khớp nguồn? |
| `source_partition_bytes` | Skew do kích thước đầu vào? |
| `join_fanout_rows` | Một join có nhân dòng quá mức? |
| `state_bytes/GC_pause_ms` | Có bị nghẽn vì state/heap? |
| `checkpoint_duration_ms` | Thời gian lưu/khôi phục state |
| `sink_commit_conflicts_total` | Có cạnh tranh khi commit không? |
| `job_time_to_complete_ms` | SLA của toàn job |
| `consumer_lag/watermark_lag` | Streaming có chậm nguồn/event time không? |

**Không lấy attemptId hay eventId làm label metric cardinality không giới hạn.** Những ID chi tiết nên nằm trong trace/log có retention thích hợp; metric aggregate theo stage, node, reason hoặc phân nhóm hữu ích.

### 15.2. Nhật ký cần đủ để truy vết

Một log của partial nên có:

```json
{
  "jobId": "sales-daily-2026-11-01",
  "generation": "G17",
  "manifestVersion": "S42",
  "partitionId": "P1",
  "attemptId": "P1#2",
  "nodeId": "E",
  "algorithmVersion": "revenue-v2",
  "sourceVersion": "S42",
  "sourceChecksum": "checksum thực của phân vùng",
  "rowCount": 3,
  "commitDecision": "ACCEPTED"
}
```

Ở đây `sourceChecksum` là **tên trường khái niệm**, không phải checksum đã được tính trong ví dụ Java. Trong triển khai thật, cần ghi checksum từ bytes thực, đảm bảo log không lộ dữ liệu nhạy cảm, và liên kết trace giữa coordinator, worker và sink.

### 15.3. Phân biệt task chưa hoàn thành và task đã hoàn thành nhưng chưa commit

Một job có thể có:

```text
P0 completed + accepted
P1 computation completed, commit pending
P2 retry pending
P3 accepted
```

Nếu chỉ nhìn số task “đã xử lý xong” ở worker, có thể tưởng job hoàn tất dù P1 chưa được coordinator nhận và P2 chưa có partial. Số chính xác để cho phép công bố là **số logical partitions đã accepted** theo cùng manifest, không phải số attempt trả về.

## 16. Kiểm chứng lỗi: failure injection và đối soát

### 16.1. Những bài kiểm thử bắt buộc

| Kịch bản | Gây ra bằng cách nào | Điều phải đúng |
|---|---|---|
| Worker chậm nhưng còn sống | Làm một partition chậm hơn rõ rệt | Không báo node chết vô căn cứ; phát hiện skew |
| Speculative attempt thắng | Khởi động P1#2 trước khi P1#1 xong | Chỉ một partial accepted cho P1 |
| Attempt cũ về muộn | Gửi completion P1#1 sau P1#2 | Không cộng lại P1 |
| Completion ACK bị gửi lặp | Gửi cùng completion hai lần | Không tăng doanh thu |
| Node mất giữa xử lý | Kill/đánh dấu worker unavailable | Task được reschedule khi còn budget |
| Node cũ hồi phục | Worker cũ gửi kết quả sau chuyển owner | Fencing từ chối stale writer |
| Heartbeat trễ nhưng node vẫn sống | Chặn network tạm thời | Không làm kết quả bị nhân dù false suspicion |
| Coordinator crash/failover | Đổi leader trong lúc commit | Khôi phục accepted partitions từ storage bền vững |
| Source content đổi cùng path | Sửa bytes, giữ tên file | Checksum/object version phát hiện mismatch |
| Partial khác nhau giữa attempts | Cùng partition có output hash khác | Đánh conflict, không chọn lớn nhất |
| Cùng event ở hai partition | P0/P1 cùng E02 | Global dedup đúng phạm vi |
| Join N:M | Gắn nhiều item/promo vào đơn | Không nhân doanh thu sai |
| Sink đã commit nhưng mất ACK | Kill sau commit trước ACK | Retry idempotent, không nhân bản |
| Streaming state restore | Crash sau xử lý, trước checkpoint | State/offset/sink nhất quán |
| Watermark partition chậm | Delay một partition | Chính sách đóng window đúng |
| Retry storm | 503/timeout hàng loạt | Backoff, jitter, limit, không overload thêm |
| Backfill xong sau live | G2 chạy chậm hơn G1 | Generation/version không ghi đè ngược |
| Quá retention | Consumer lag lớn | Có cảnh báo hoặc quy trình khôi phục dữ liệu |
| Tập partition thiếu | Chỉ 3/4 partial | Không công bố generation hoàn chỉnh |
| Bản lỗi parse | Một amount không hợp lệ | Quarantine với reason, không biến mất âm thầm |

### 16.2. Bất biến ở cấp scheduler

```text
requiredLogicalPartitions = acceptedPartitions + missingPartitions

Trong một generation READY:
  missingPartitions = 0
  acceptedPartitions = requiredLogicalPartitions

Mỗi (job,manifest,partition):
  số winner được commit = 1

Mỗi partial winner:
  source snapshot/algorithm/reference contract phải phù hợp
```

Với *speculation*, **số attempt có thể lớn hơn số partition** và **số completion report có thể lớn hơn số attempt**. Không ép các bộ đếm ấy bằng nhau.

### 16.3. Bất biến ở cấp dữ liệu

```text
raw = invalid + valid
valid = duplicateEvents + uniqueEvents
uniqueEvents = filtered + businessEligible
businessEligible = unmatched + included

SUM(report.count) = included
SUM(report.revenue) = SUM(included.amount)
```

Những đẳng thức phụ thuộc **thứ tự phân loại** của pipeline và giả định một event đóng góp một nhóm. Với sliding windows, join nhiều–nhiều hoặc ledger có đóng góp âm, phải sửa định nghĩa tương ứng, không áp dụng máy móc.

### 16.4. So sánh với baseline

Trên cùng manifest, snapshot và algorithm:

1. Chạy tuần tự không lỗi để có baseline theo từng `(window,region)`.
2. Chạy phân tán với thứ tự attempt hoàn thành khác nhau.
3. Chạy lại một số partition, gửi completion lặp, làm node chết/đến lại.
4. So **count, sum, dedup/conflict counts, keys, source coverage** với baseline.
5. Kiểm tra sink chỉ có một generation công bố và không có stale writer ghi ngược.

Với tiền, dùng `BigDecimal` hoặc integer đơn vị nhỏ nhất, chốt rounding. Với `double`, kết quả bit-for-bit có thể thay đổi do thứ tự cộng; cần sai số/tolerance được xác định trước nếu dùng số thực dấu phẩy động.

## 17. Sai lầm thường gặp

1. **“Một partition có hai attempt thì có hai phần kết quả.”** Chỉ được nhận một winner theo hợp đồng.
2. **“Task chậm tức node đã chết.”** Có thể do skew, I/O, GC hoặc dependency.
3. **“Speculation luôn giúp nhanh hơn.”** Có thể nhân traffic và đẩy nguồn/sink vào overload.
4. **“Worker cũ đã cancel nên không thể ghi.”** I/O hoặc transaction có thể vẫn chạy.
5. **“Mất heartbeat chắc chắn worker đã dừng.”** Network partition và GC pause gây false suspicion.
6. **“Lease đã hết nghĩa là old owner không cần bị kiểm tra ở sink.”** Cần fencing có thẩm quyền.
7. **“Attempt number lớn hơn là version nghiệp vụ mới hơn.”** Đây là hai loại version khác nhau.
8. **“Có một winner mỗi partition là đã dedup toàn bộ event.”** Cùng eventId có thể ở hai partition.
9. **“Phép SUM kết hợp nên cộng mọi partial đều đúng.”** Tập đóng góp có thể bị lặp/thiếu.
10. **“Retry đọc cùng path nghĩa là cùng dữ liệu.”** File tại path có thể đã đổi.
11. **“Client timeout chứng minh server chưa commit.”** Commit có thể đã xảy ra.
12. **“Atomic flag hoàn thành của một worker đủ để công bố batch.”** Cần đủ mọi partition và đối soát.
13. **“Chỉ lưu checkpoint state, không cần source offset.”** Dễ mất/đếm trùng khi restart.
14. **“Checkpoint đã có thì HTTP API tự exactly-once.”** Side effect ngoài phạm vi cần idempotency.
15. **“Worker hoàn thành sau thì ghi đè worker hoàn thành trước.”** Có thể là phiên bản nguồn cũ.
16. **“Watermark một partition nhanh đại diện cả cluster.”** Partition chậm/idle có thể khiến event đến muộn.
17. **“Đã chạy bù xong thì replace kết quả live ngay.”** Cần catch-up, version và atomic cutover.
18. **“Dùng parallelStream là xử lý phân tán.”** Vẫn trong một JVM, không có coordinator/checkpoint đa node.
19. **“Chỉ nhìn thời gian task trung bình.”** Straggler tail có thể quyết định toàn job.
20. **“Retry mọi lỗi.”** Schema invalid/conflict/bug xác định không được chữa bằng retry vô hạn.
21. **“Ghi log là đủ chống trùng.”** Cần ràng buộc commit/idempotency tại nơi có thẩm quyền.
22. **“Tổng doanh thu toàn cục đúng thì mọi nhóm đúng.”** Có thể sai theo ngày/vùng do join/time zone.
23. **“Cứ tăng maxAttempts thật cao.”** Có thể làm bùng nổ tải và che nguyên nhân gốc.

## 18. Bài tập vận dụng

1. Giải thích sự khác nhau giữa `jobId`, `logicalPartitionId`, `attemptId`, `workerId`, `fencingEpoch` và `generation`.
2. Một stage có bốn task hoàn thành trong 8, 9, 10 và 65 giây. Vì sao stage bị giữ lại bởi task chậm nhất? Những trường hợp nào khiến speculation có ích?
3. P1#1 và P1#2 cùng hoàn tất với hai partial **giống nhau**. Coordinator nên giữ bao nhiêu partial và vì sao?
4. Nếu P1#1 và P1#2 trả kết quả **khác nhau** dù cùng manifest, hãy liệt kê ít nhất năm nguyên nhân có thể.
5. Worker mất heartbeat 10 giây rồi gửi lại kết quả sau khi task đã được reschedule. Vì sao cần fencing token ở sink?
6. Phân biệt **retry** vì attempt lỗi với **speculative execution** khi attempt đầu vẫn chạy. Cách giới hạn tài nguyên của chúng khác nhau ra sao?
7. Trong ví dụ Java, có bốn logical partition nhưng bảy attempt. Hãy giải thích tất cả bảy attempt và vì sao chỉ bốn kết quả được accept.
8. Vì sao `P2#1` bị FENCED và `P1#1` bị DUPLICATE_IGNORED? Hai loại từ chối khác nhau ở điều kiện nào?
9. Một completion của `P3#2` được gửi lại hai lần. Vì sao không được cộng hai lần partial P3?
10. Từ dữ liệu bảng, chứng minh `raw=12,valid=11,duplicateEvents=1,unique=10,filtered=1,unmatched=1,included=8`.
11. Tính doanh thu Bắc và Nam ở hai cửa sổ năm phút, kiểm tra tổng 450.000 VND.
12. Nếu loại dedup toàn cục E02 nhưng vẫn chỉ accept một partial/partition, tổng doanh thu sai thành bao nhiêu? (Gợi ý: tăng 80.000 VND.)
13. Nếu một order join tới hai khách hàng do bảng tham chiếu có hai phiên bản trùng hiệu lực, phép SUM sau join có thể sai như thế nào?
14. Một node gửi `INSERT`, database commit nhưng node chết trước ACK. Thiết kế unique key/idempotency/transaction để retry không gây ghi trùng.
15. Phân biệt task checksum mismatch và HTTP 503: lỗi nào không nên tự retry bằng phiên bản nguồn mới?
16. Một coordinator crash sau khi accept 3/4 partition. Khi khởi động lại cần đọc trạng thái gì để không chạy/accept sai?
17. Hãy đề xuất cách đặt retry budget, backoff và số speculative attempts tối đa cho một nguồn có quota 100 req/s toàn cụm.
18. Một hot key làm P1 chứa 90% dữ liệu. Vì sao tạo bản sao P1 có thể không giải quyết vấn đề? Đề xuất cách repartition an toàn.
19. Trong streaming, state đã cộng event E01 nhưng offset được khôi phục ở trước E01. Cần điều kiện gì để replay không nhân doanh thu?
20. Nếu worker cũ vẫn gửi cập nhật window state sau khi ownership chuyển sang worker mới, cần làm gì ở storage/sink?
21. Với event time `09:02` nhưng processing time `09:15`, task timeout và watermark có quyết định cùng một vấn đề không?
22. Một micro-batch được tính lại nhưng sink đã nhận delta của batch cũ. Làm sao bảo vệ mutation theo `(batchId,groupKey,sequence)`?
23. Nếu G2 chạy bù từ snapshot cũ hoàn tất sau G1 live, làm sao bảo đảm G2 chỉ publish sau khi bắt kịp CDC và đối soát?
24. Thiết kế dashboard metric cho stage phân tán: tối thiểu 10 chỉ số bao phủ stragglers, retries, fencing, node failure, lag và sink conflicts.
25. Xây một ma trận failure injection thử node kill, network partition, mất ACK, duplicate completion, partial mismatch, skew và crash giữa checkpoint.
26. So sánh **“đúng một partial được accept mỗi partition”** với **“mỗi event nghiệp vụ được tính một lần”**. Vì sao đây là hai bất biến độc lập?
27. Một phép `AVG` được tính cục bộ cho các shard có số dòng khác nhau. Cần partial state nào để gộp đúng sau retry và partition rebalancing?
28. Nếu sink không hỗ trợ transaction và có nhiều side effects ngoài database, bạn sẽ dùng outbox/inbox hoặc một cơ chế reconciliation nào?
29. Hãy mô tả một quy trình cảnh báo khi `taskElapsedP99` tăng nhưng `CPU` thấp và `externalDependencyLatency` cao. Có nên speculation ngay không?
30. Với một job 4 partition, chỉ 3 partition có winner và partition cuối bị lỗi dữ liệu xác định, khi nào được phép công bố? Cách thông báo BLOCKED/FAILED nên khác trạng thái COMPLETED ra sao?

**Ghi nhớ:** Trong **xử lý phân tán**, một **logical task** có thể chạy nhiều **attempt**, nhưng phải giữ đúng **phạm vi nguồn và chỉ một kết quả có thẩm quyền cho mỗi partition**. Straggler có thể cần tối ưu skew hoặc speculation có kiểm soát; retry phải có budget và idempotency; node mất cần phục hồi **state, offset, timer và quyền sở hữu**, đồng thời chặn stale writer bằng fencing tại sink. Sau đó vẫn phải xử lý **global dedup, join cardinality, event-time windows, state và output version**, vì gộp partial đúng toán học không tự tạo báo cáo nghiệp vụ đúng. Từ Java Collections/Stream API đến batch, streaming và hệ thống đa node của **DATA_PROCESSING**, chỉ công bố khi **mọi partition bắt buộc đã được accept, kết quả được đối soát và generation được commit nhất quán**.
