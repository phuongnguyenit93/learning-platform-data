# Tăng giảm tài nguyên và di chuyển trạng thái

## 1. Vì sao phải scale và di chuyển trạng thái?

Trong **DATAFLOW_PROGRAMMING**, một pipeline phân tán được thực thi bởi nhiều task trên các worker hoặc node khác nhau. Khi lưu lượng tăng, số lượng dữ liệu cần xử lý có thể vượt năng lực CPU, bộ nhớ, mạng hoặc I/O hiện tại. Khi lưu lượng giảm, hệ thống có thể đang cấp nhiều tài nguyên hơn mức cần thiết. Vì vậy, runtime cần khả năng tăng tài nguyên (*scale out/up*) và giảm tài nguyên (*scale in/down*).

Với pipeline stateless, tăng số worker thường chủ yếu là phân phối thêm phần việc. Nhưng pipeline stateful còn giữ trạng thái như tổng theo khách hàng, cửa sổ thời gian, phiên người dùng, join buffer, timer và vị trí xử lý. Khi số worker hoặc parallelism thay đổi, trạng thái phải được phân phối lại để mỗi task mới tiếp tục đúng từ tiến độ trước đó.

Ví dụ một pipeline tính tổng giao dịch theo tài khoản. Ban đầu có hai worker, mỗi worker giữ state cho một nhóm tài khoản. Khi tăng lên bốn worker, state của một số tài khoản cần chuyển sang worker mới. Nếu chỉ khởi chạy worker mà không di chuyển state nhất quán, các worker mới có thể tính từ số dư rỗng, trong khi worker cũ vẫn giữ bản sao cũ; kết quả sẽ thiếu, trùng hoặc bị ghi đè.

```mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> P["Operator stateful"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    W1 -. "Rescale" .-> W3["Worker 3"]
    W2 -. "Rescale" .-> W4["Worker 4"]
    W1 --> C["Checkpoint / snapshot"]
    W2 --> C
    C --> R["Phân phối state"]
    R --> W1
    R --> W2
    R --> W3
    R --> W4
```

Bài học thuộc chương **Thực thi phân tán** trong module **DATAFLOW_PROGRAMMING**. Module này học cách thiết kế pipeline theo đồ thị phụ thuộc, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào việc thay đổi năng lực thực thi mà vẫn giữ tính đúng đắn của trạng thái.

Sau bài học, bạn có thể:

- Phân biệt scale up, scale out, scale in và scale down.
- Tách parallelism logic khỏi số worker, CPU và bộ nhớ được cấp.
- Ước lượng số worker cần thiết từ throughput và mức sử dụng mục tiêu.
- Nhận biết khi nào autoscaling thực sự giải quyết bottleneck.
- Phân biệt keyed state, operator state và broadcast state.
- Giải thích checkpoint nhất quán và vai trò của source offset, timer, watermark.
- Mô tả quy trình rescale up/down và phân phối lại state.
- Nhận diện hot key, state skew, chi phí migration và rủi ro rollback.

## 2. Tài nguyên, worker và parallelism

Các khái niệm sau liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa |
|---|---|
| **Worker / node** | Máy hoặc tiến trình cung cấp tài nguyên để chạy task |
| **CPU / memory quota** | Tài nguyên vật lý hoặc quota được cấp cho worker/container |
| **Task / subtask** | Một đơn vị thực thi của operator |
| **Parallelism** | Số subtask có thể xử lý cùng một operator tại một thời điểm |
| **Slot / execution capacity** | Đơn vị tài nguyên logic mà runtime dùng để xếp task, tùy nền tảng |
| **State partition** | Phần trạng thái được gán cho một task hoặc một nhóm task |

Tăng số worker không nhất thiết tự tăng parallelism của operator. Ngược lại, tăng parallelism nhưng không cấp thêm CPU, memory hoặc slot có thể chỉ tạo thêm cạnh tranh tài nguyên. Khi lập kế hoạch, cần xem đồng thời cấu hình graph, năng lực worker và cách state được phân vùng.

### 2.1. Scale up và scale out

- **Scale up (vertical scaling):** tăng tài nguyên cho một worker, ví dụ thêm CPU hoặc RAM. Cách này có thể giảm overhead giao tiếp và phù hợp khi ứng dụng chưa phân tán tốt, nhưng bị giới hạn bởi kích thước máy và giới hạn quota.
- **Scale out (horizontal scaling):** thêm worker hoặc subtask để chia công việc. Cách này tăng năng lực tổng thể và khả năng chịu lỗi, nhưng phát sinh giao tiếp mạng, điều phối và di chuyển state.

### 2.2. Scale down và scale in

- **Scale down:** giảm CPU/RAM được cấp cho worker hiện tại.
- **Scale in:** giảm số worker hoặc số subtask.

Giảm tài nguyên khi hệ thống đang có backlog hoặc checkpoint kéo dài có thể làm pipeline chậm hơn và tăng thời gian xử lý. Với stateful operator, scale in còn yêu cầu gom state từ nhiều task cũ về ít task mới hơn.

### 2.3. Stateless và stateful scaling

| Loại operator | Ví dụ | Điều cần quan tâm khi rescale |
|---|---|---|
| Stateless | Parse, validate, map độc lập từng event | Phân phối input và bảo toàn thứ tự cần thiết |
| Keyed stateful | Tổng theo accountId, session theo userId | Chuyển toàn bộ state của một key tới owner mới |
| Operator stateful | Buffer, batch accumulator, reader state | Chia hoặc hợp nhất state theo semantics operator |
| Broadcast state | Quy tắc cấu hình gửi tới mọi subtask | Mọi subtask mới phải có cùng phiên bản state |

Stateless task thường có thể khởi động lại từ input chưa commit. Stateful task cần phục hồi state và tiến độ nguồn tương ứng; chỉ khởi chạy lại code không đủ.

## 3. Ước lượng năng lực cần thiết

Trước khi scale, cần đo tốc độ dữ liệu đến và tốc độ xử lý bền vững của một worker.

Gọi:

- \\(\\lambda\\): tốc độ dữ liệu đến, tính bằng record/giây;
- \\(\\mu\\): năng lực xử lý bền vững của một worker, tính bằng record/giây;
- \\(n\\): số worker tương đương;
- \\(u\\): mức sử dụng mục tiêu, nhỏ hơn 1 để chừa headroom.

Một ước lượng ban đầu:

\\[
n\\ge\\left\\lceil\\frac{\\lambda}{u\\mu}\\right\\rceil
\\]

Ví dụ nguồn phát 900 record/giây, mỗi worker xử lý ổn định 250 record/giây và mục tiêu sử dụng là 75%:

\\[
n\\ge\\left\\lceil\\frac{900}{0.75\\times250}\\right\\rceil=5
\\]

Ước lượng cần năm worker tương đương. Con số này giả định công việc có thể chia đều, worker có năng lực tương đương và không bị bottleneck ở sink, network hoặc state backend. Trong thực tế, nên đo theo từng operator vì throughput của cả graph bị giới hạn bởi nút nghẽn.

### 3.1. Backlog và thời gian bắt kịp

Nếu tốc độ đến là \\(\\lambda\\), tổng năng lực xử lý là \\(C\\), backlog thay đổi gần đúng theo:

\\[
\\frac{dB}{dt}=\\lambda-C
\\]

Khi \\(C>\\lambda\\), pipeline mới có thể xử lý backlog cũ. Nếu backlog hiện tại là \\(B_0\\), thời gian bắt kịp lý tưởng:

\\[
t_{catchup}\\approx\\frac{B_0}{C-\\lambda}
\\]

Nếu năng lực chỉ vừa bằng tốc độ đến, backlog không tăng thêm nhưng cũng không giảm. Vì vậy, mục tiêu autoscaling cần tính cả thời gian drain backlog, không chỉ CPU utilization.

### 3.2. Tài nguyên không chỉ là CPU

Một operator có thể bị giới hạn bởi:

- CPU do serialize, deserialize, nén hoặc phép tính nặng;
- heap/RAM do state, cache, queue và object allocation;
- garbage collection do tạo nhiều object hoặc giữ reference lâu;
- network do shuffle, broadcast hoặc state transfer;
- disk/object storage do checkpoint và state backend;
- connection pool hoặc quota của dịch vụ ngoài;
- sink throughput hoặc transaction commit rate.

Thêm worker không giải quyết được bottleneck nếu mọi worker cùng chờ một database có giới hạn 500 request/giây. Khi đó cần điều tiết concurrency, batch, cache, tối ưu truy vấn hoặc tăng năng lực dịch vụ đích.

## 4. Autoscaling và chính sách thay đổi tài nguyên

Autoscaling điều chỉnh số worker hoặc parallelism dựa trên tín hiệu vận hành. Chỉ nhìn CPU có thể dẫn tới quyết định sai: CPU thấp nhưng queue tăng có thể do I/O hoặc downstream bị chặn; CPU cao nhưng throughput vẫn đạt mục tiêu có thể không cần scale ngay.

Các tín hiệu nên kết hợp:

| Tín hiệu | Điều nó cho biết |
|---|---|
| Input rate và output rate | Tốc độ đến có vượt năng lực xử lý không |
| Queue depth / consumer lag | Backlog đang tích lũy ở đâu |
| Busy time / backpressure | Operator nào đang bận hoặc bị chặn |
| CPU utilization | Có thiếu năng lực CPU không |
| Heap, GC pause và memory pressure | Có nguy cơ thiếu bộ nhớ hoặc giữ state quá lớn không |
| Network throughput | Shuffle hoặc state transfer có bị giới hạn không |
| Checkpoint duration/failure | Snapshot có trở thành bottleneck không |
| State size | Chi phí di chuyển và khôi phục có thể lớn tới đâu |
| Sink latency / rejection | Dịch vụ đích có phải nút nghẽn không |

### 4.1. Hysteresis và cooldown

Nếu scale ngay khi CPU vượt một ngưỡng trong vài giây, hệ thống có thể tăng/giảm liên tục. Một chính sách ổn định thường có:

- ngưỡng scale out và scale in khác nhau;
- điều kiện phải kéo dài qua nhiều chu kỳ đo;
- cooldown sau một lần thay đổi;
- bước thay đổi tối đa trong một lần;
- min/max worker và ngân sách tài nguyên;
- thời gian chờ migration hoàn tất trước khi quyết định tiếp.

Ví dụ chỉ scale out khi backlog tăng liên tục 3 phút và utilization vượt 75%; chỉ scale in khi backlog gần 0, utilization dưới 35% trong 15 phút và không có checkpoint/maintenance đang diễn ra. Đây là ví dụ minh họa; ngưỡng thực tế phải dựa trên SLA và đặc tính tải.

### 4.2. Scale đúng operator

Một pipeline có thể có các operator với parallelism khác nhau. Nếu source đọc nhanh nhưng một operator join chậm, tăng worker cho source không giải quyết được vấn đề. Hãy xác định bottleneck bằng throughput, busy/backpressure time, queue depth và state size, rồi điều chỉnh operator phù hợp cùng các upstream/downstream liên quan.

### 4.3. Không scale theo một spike ngắn

Một burst 10 giây có thể được hấp thụ bằng bounded buffer hoặc backpressure. Nếu rescale cần vài phút để khởi động worker và di chuyển state, scale out vì spike ngắn có thể hoàn tất sau khi tải đã giảm. Cần so sánh thời gian phản ứng autoscaler với thời gian tồn tại của tải và chi phí migration.

## 5. Các loại state trong pipeline phân tán

Di chuyển state chỉ đúng khi runtime hiểu state đó thuộc về ai và có thể chia/hợp nhất như thế nào.

### 5.1. Keyed state

Keyed state gắn với một khóa logic như accountId, customerId hoặc deviceId. Tất cả dữ liệu cần tuần tự hóa theo key thường được định tuyến tới cùng một owner để cập nhật state nhất quán.

Ví dụ:

```text
account-A -> balance=1200, lastSequence=42
account-B -> balance=850,  lastSequence=19
account-C -> balance=430,  lastSequence=77
```

Khi rescale, state của account-A có thể chuyển từ worker 1 sang worker 3. Điều quan trọng là toàn bộ state liên quan tới account-A — số dư, version, timer và metadata — phải được phục hồi nhất quán ở owner mới.

### 5.2. Operator state

Operator state gắn với instance của operator thay vì một key nghiệp vụ. Ví dụ một source reader giữ danh sách partition đang đọc, offset của từng partition hoặc một buffer nội bộ.

Khi rescale, runtime/operator cần định nghĩa cách chia và hợp nhất:

- **Split/distributed list state:** state được chia thành các phần và phân phối cho subtask mới.
- **Union/broadcast-like restore:** mỗi subtask mới nhận toàn bộ một tập state, nếu semantics yêu cầu.
- **Custom redistribution:** operator tự định nghĩa cách phân chia state theo partition hoặc ownership.

Không được mặc định mọi operator state có thể chia đều bằng cách cắt list. Ví dụ hai offset của cùng một partition không thể được giao cho hai reader độc lập nếu giao thức nguồn yêu cầu một owner.

### 5.3. Broadcast state

Broadcast state là dữ liệu được phân phối tới mọi subtask, ví dụ rule set hoặc bảng cấu hình nhỏ. Khi scale out, task mới phải nhận đúng phiên bản cấu hình đang có hiệu lực. Nếu mỗi subtask phục hồi từ version khác nhau, cùng một event có thể được xử lý theo các quy tắc khác nhau.

## 6. Phân vùng keyed state

Một chiến lược phổ biến là ánh xạ key vào partition hoặc key group, rồi ánh xạ partition đó tới subtask. Việc này tách assignment logic khỏi số lượng worker cụ thể.

```mermaid
flowchart TB
    K["Business key"] --> H["Hash / key-group assignment"]
    H --> G1["Key groups 0..3"]
    H --> G2["Key groups 4..7"]
    H --> G3["Key groups 8..11"]
    G1 --> T1["Subtask A"]
    G2 --> T2["Subtask B"]
    G3 --> T3["Subtask C"]
```

Khi parallelism thay đổi, runtime gán lại các key group cho các subtask mới. Mọi key trong cùng một key group được chuyển cùng nhau, nhờ đó state của một key không bị chia đôi giữa hai owner.

Một số runtime như Apache Flink dùng khái niệm key group và max parallelism để hỗ trợ phân phối lại keyed state. Đây là chi tiết của runtime cụ thể, không phải một yêu cầu bắt buộc của mọi hệ thống dataflow. Với framework khác, đơn vị phân vùng có thể là partition, shard hoặc virtual node.

### 6.1. Scale out

Giả sử có 8 key group đang được chia cho 2 subtask, mỗi subtask giữ 4 group. Khi tăng lên 4 subtask, mỗi subtask mới có thể nhận khoảng 2 group. State được di chuyển theo group; không cần tính lại toàn bộ state từ đầu.

### 6.2. Scale in

Khi giảm từ 4 subtask xuống 2, mỗi subtask mới có thể nhận các group từ hai subtask cũ. State của các key khác nhau được hợp nhất vào cùng process, nhưng không được cộng gộp tùy tiện nếu chúng là các key riêng biệt. Chỉ những aggregate cùng key hoặc cùng phạm vi logic mới được kết hợp theo phép toán đã định nghĩa.

### 6.3. Thay đổi partition scheme

Nếu đổi hash function, serializer, key extractor hoặc số key group, assignment có thể thay đổi. Cần bảo đảm runtime có thể đọc state cũ và xác định mapping mới. Thay đổi schema state cũng cần migration/versioning; không nên xem việc đổi code như một lần rescale thuần túy.

## 7. Checkpoint nhất quán trước khi di chuyển state

Không thể chụp state tùy ý trong khi nhiều task đang cập nhật và kỳ vọng snapshot luôn nhất quán. Runtime cần một điểm cắt nhất quán (*consistent cut*) giữa input, state và output.

Một checkpoint phân tán thường phối hợp:

- state của các operator/subtask;
- vị trí đọc của source (offset, sequence hoặc partition position);
- tiến độ của các luồng dữ liệu giữa operator;
- timer, window và metadata cần để tiếp tục;
- trạng thái giao dịch của sink nếu cần bảo đảm output nhất quán.

### 7.1. Checkpoint barrier

Trong mô hình barrier-based, source chèn checkpoint barrier vào luồng dữ liệu. Operator ghi nhận barrier trên các input theo quy tắc của runtime, snapshot state và chuyển barrier tới downstream. Khi checkpoint hoàn tất, runtime có một điểm phục hồi thống nhất cho graph.

```mermaid
sequenceDiagram
    participant S as Source
    participant A as Operator A
    participant B as Operator B
    participant C as Checkpoint store
    S->>A: Records + barrier 42
    A->>A: Snapshot state
    A->>B: Records + barrier 42
    A->>C: Persist snapshot A
    B->>B: Snapshot state
    B->>C: Persist snapshot B
    C-->>S: Checkpoint 42 completed
```

Với operator nhiều input, aligned checkpoint có thể chờ barrier từ các input để tránh trộn dữ liệu trước/sau checkpoint. Unaligned checkpoint ở một số runtime có thể snapshot cả dữ liệu đang nằm trong network buffer để giảm thời gian chờ alignment khi backpressure cao; đổi lại snapshot có thể lớn hơn. Chi tiết phụ thuộc runtime.

### 7.2. Checkpoint và savepoint

Checkpoint thường được runtime tạo định kỳ để phục hồi lỗi. Savepoint thường là snapshot do người vận hành chủ động kích hoạt để nâng cấp, thay đổi cấu hình hoặc di chuyển job. Tên gọi và khả năng tương thích phụ thuộc nền tảng, nhưng cả hai cần tạo một trạng thái có thể phục hồi theo hợp đồng.

### 7.3. Snapshot không chỉ là map dữ liệu

Một pipeline stateful có thể cần lưu:

- keyed/operator state;
- source offsets và split assignment;
- event-time timers và processing-time timers;
- watermark hoặc tiến độ event-time;
- window state và allowed-lateness metadata;
- sequence number, deduplication state và version;
- trạng thái sink transaction hoặc commit protocol;
- thông tin schema/serializer cần để đọc state.

Nếu chỉ chuyển map nghiệp vụ mà bỏ timer hoặc offset, pipeline có thể phát timer sai, đọc lại dữ liệu hoặc bỏ sót event.

## 8. Quy trình rescale và state migration

Quy trình tổng quát cho một lần thay đổi parallelism của pipeline stateful:

1. **Xác định mục tiêu:** operator nào là bottleneck, parallelism mới bao nhiêu, cần thêm CPU/RAM/network nào.
2. **Kiểm tra tương thích:** state schema, serializer, key assignment, source/sink connector và phiên bản runtime có hỗ trợ restore/rescale không.
3. **Chọn điểm nhất quán:** tạo checkpoint/savepoint hoặc dùng cơ chế live rescale có bảo đảm tương đương.
4. **Ngừng hoặc điều tiết nhận dữ liệu:** drain nguồn/queue hoặc để runtime điều phối barrier; tránh có hai owner cùng ghi một key.
5. **Tính mapping mới:** xác định subtask mới nhận partition/key group/operator state nào.
6. **Chuyển và phục hồi state:** đọc snapshot, phân phối phần state cho owner mới, khôi phục timer và metadata.
7. **Khôi phục tiến độ nguồn:** tiếp tục từ offset/sequence đã gắn với checkpoint.
8. **Mở lại xử lý:** cho phép input và output tiếp tục theo thứ tự.
9. **Xác minh:** so sánh state, throughput, lag, checkpoint và kết quả sink.
10. **Giữ đường rollback:** chỉ xóa snapshot cũ khi đã qua thời gian xác nhận và có checkpoint mới ổn định.

### 8.1. Stop-and-restore

Một chiến lược đơn giản là dừng job có kiểm soát, tạo savepoint, khởi động lại với parallelism mới và restore state từ savepoint. Cách này dễ quan sát và thường phù hợp cho migration có kế hoạch, nhưng tạo khoảng gián đoạn.

### 8.2. Live rescaling

Một số runtime hỗ trợ thay đổi parallelism trong khi job đang chạy. Runtime phối hợp checkpoint, tái phân vùng state và chuyển task. Cách này giảm gián đoạn nhưng đòi hỏi hỗ trợ cụ thể từ runtime, connector và state backend. Không nên giả định mọi framework có thể live-rescale mọi loại state.

### 8.3. Drain trước khi dừng

Với pipeline cần hoàn tất event đã nhận, có thể ngừng nhận input mới, chờ queue/in-flight task được xử lý, flush batch cuối và commit sink trước khi snapshot/dừng. Tuy nhiên, drain vô hạn có thể không kết thúc nếu nguồn tiếp tục phát; cần một ranh giới input hoặc deadline rõ ràng.

## 9. Di chuyển state khi scale out và scale in

### 9.1. Scale out: chia state

Khi tăng parallelism, state cũ được chia cho nhiều subtask hơn. Nếu state được phân vùng theo key group, runtime giữ nguyên group và đổi owner. Mỗi key vẫn có một owner tại một thời điểm theo semantics của operator.

Lợi ích là nhiều worker có thể xử lý key độc lập. Chi phí gồm serialize, đọc snapshot, truyền network, ghi state backend và khởi tạo cache/index.

### 9.2. Scale in: hợp nhất state

Khi giảm parallelism, mỗi subtask mới nhận state từ nhiều subtask cũ. Cần tránh:

- mất một partition do mapping không đầy đủ;
- nạp cùng một partition hai lần;
- gộp hai key khác nhau thành một state;
- áp dụng lại delta đã commit;
- xóa tombstone/version còn cần cho replay;
- làm mất timer hoặc window đang mở.

### 9.3. State lớn và incremental checkpoint

Với state lớn, full snapshot mỗi lần có thể tốn thời gian và băng thông. Một số state backend hỗ trợ incremental checkpoint, chỉ ghi phần thay đổi so với snapshot trước. Khi migration, runtime vẫn cần xác định snapshot chain hoặc materialize state theo cách mà task mới có thể restore độc lập.

Incremental checkpoint giảm lượng dữ liệu ghi trong vận hành thường ngày nhưng không đảm bảo mọi lần rescale chỉ cần chuyển phần delta nhỏ. Cần xem định dạng snapshot, cơ chế handle/reference và hỗ trợ của backend.

## 10. State nào cần di chuyển cùng operator?

Một số trạng thái dễ bị bỏ sót khi chỉ nhìn vào business map:

| State | Vì sao quan trọng | Rủi ro nếu bỏ sót |
|---|---|---|
| Keyed state | Kết quả tích lũy theo key | Mất hoặc nhân đôi kết quả |
| Window/buffer state | Event đang chờ đóng cửa sổ hoặc đủ batch | Kết quả thiếu hoặc phát lặp |
| Timer | Hẹn callback theo event/processing time | Timer không chạy hoặc chạy hai lần |
| Watermark | Tiến độ event time | Đóng window quá sớm hoặc bị treo |
| Source offset/split | Vị trí đọc của nguồn | Bỏ sót hoặc đọc lại event |
| Dedup/version state | Chặn event replay hoặc stale | Cộng trừ delta hai lần |
| Async in-flight metadata | Request đã gửi nhưng chưa có kết quả | Mất correlation hoặc phát kết quả trùng |
| Sink transaction | Output đã chuẩn bị/commit tới đâu | Side effect trùng hoặc thiếu |

Với async I/O, cần định nghĩa rõ request đang bay được checkpoint như thế nào. Một số runtime chờ request hoàn tất trước checkpoint; số khác snapshot metadata để gửi lại sau restore. Nếu request có side effect, retry phải có idempotency key.

## 11. Hot key và data skew

Tăng parallelism không đảm bảo tải được chia đều. Nếu 40% event thuộc cùng một accountId, tất cả event của key đó có thể vẫn được xử lý bởi một owner. Worker chứa key nóng sẽ bận trong khi các worker khác nhàn rỗi.

```mermaid
flowchart TB
    I["Input events"] --> P["Partition by key"]
    P --> A["Worker A: 70% tải"]
    P --> B["Worker B: 10% tải"]
    P --> C["Worker C: 10% tải"]
    P --> D["Worker D: 10% tải"]
```

Các hướng xử lý:

- **Salting / key splitting:** thêm shard suffix để chia key nóng thành nhiều key con; cần bước merge kết quả sau đó.
- **Two-stage aggregation:** tính partial aggregate song song rồi hợp nhất thành aggregate cuối.
- **Adaptive partitioning:** thay đổi mapping dựa trên thống kê tải, nếu semantics và runtime hỗ trợ.
- **Separate hot-key path:** xử lý key nóng bằng tài nguyên hoặc operator chuyên biệt.
- **Batching và local combine:** gom nhiều update cùng key trước khi gửi qua network.

Không thể tùy tiện chia một key có yêu cầu thứ tự tuần tự hoặc state machine độc lập thành nhiều worker. Salting chỉ an toàn khi phép tính có thể kết hợp partial result hoặc có cơ chế đồng bộ cuối cùng. Với state phụ thuộc thứ tự từng event, phải giữ thứ tự theo key hoặc thiết kế lại semantics.

## 12. Chi phí và thời gian di chuyển

Di chuyển state có thể là thao tác tốn kém. Một ước lượng tối thiểu cho thời gian truyền:

\\[
T_{transfer}\\ge\\frac{S}{B_{effective}}
\\]

Trong đó:

- \\(S\\): dung lượng state cần di chuyển;
- \\(B_{effective}\\): băng thông hữu hiệu sau khi trừ overhead, contention và serialization.

Ví dụ có 600 GB state và băng thông hữu hiệu 300 MB/giây:

\\[
T_{transfer}\\ge\\frac{600.000\\text{ MB}}{300\\text{ MB/s}}
=2.000\\text{ s}\\approx33,3\\text{ phút}
\\]

Đây chỉ là cận dưới lý tưởng. Thời gian thực tế còn gồm tạo snapshot, đọc/ghi storage, deserialize, khôi phục index, khởi tạo timer, đồng bộ barrier và warm-up cache.

### 12.1. Giảm chi phí migration

- giữ state cần thiết, loại cache có thể tái tạo khỏi checkpoint nếu runtime cho phép;
- dùng incremental checkpoint hoặc backend phù hợp;
- phân phối state theo nhiều luồng có giới hạn concurrency;
- tránh rescale liên tục khi state còn đang di chuyển;
- chọn thời điểm tải thấp nếu SLA cho phép;
- theo dõi restore time và checkpoint size qua nhiều lần chạy;
- giữ schema/serializer ổn định để tránh chuyển đổi state không cần thiết.

Không nên giảm snapshot bằng cách loại bỏ state nghiệp vụ chỉ để rescale nhanh. Nếu dữ liệu có thể tái tạo, phải có nguồn replay và ranh giới offset nhất quán.

## 13. Failure, rollback và tương thích state

Migration có thể thất bại ở nhiều giai đoạn: checkpoint không hoàn tất, worker mới thiếu tài nguyên, state không deserialize được, network transfer timeout hoặc sink không khôi phục transaction.

Một kế hoạch an toàn cần:

- giữ checkpoint/savepoint nguồn cho tới khi job mới ổn định;
- ghi lại parallelism cũ/mới, runtime version và state schema;
- xác minh tất cả partition/key group đã được gán đúng một lần;
- kiểm tra source offset không có gap và không vượt quá commit;
- dùng sink idempotent/transactional để xử lý replay;
- chỉ dọn snapshot cũ theo retention đã định;
- có quy trình restore về cấu hình cũ nếu migration không đạt tiêu chí.

### 13.1. Thay đổi schema cùng lúc với rescale

Thay đổi parallelism và thay đổi schema state trong cùng một lần làm tăng số biến cần kiểm tra. Nếu có thể, tách hai thay đổi để dễ xác định nguyên nhân lỗi. Nếu buộc phải làm đồng thời, serializer cần hỗ trợ migration từ schema cũ sang schema mới và phải kiểm thử restore trên bản snapshot đại diện.

### 13.2. Đừng chạy hai phiên bản cùng ghi một key

Trong cutover, hai job cũ và mới không nên đồng thời sở hữu và ghi cùng state/output trừ khi có giao thức fencing hoặc ownership lease. Nếu không, cả hai có thể phát kết quả khác nhau hoặc ghi đè nhau. Cần một điểm chuyển quyền rõ ràng và sink kiểm tra generation/epoch nếu có nguy cơ split-brain.

## 14. Java 17: minh họa phân phối lại keyed state

Ví dụ sau mô phỏng state theo account key được chuyển từ một parallelism cũ sang parallelism mới. Mỗi key được gán cho đúng một worker mới bằng hash modulo parallelism. Đây chỉ là ví dụ về mapping và kiểm tra bảo toàn dữ liệu; hệ thống production cần checkpoint nhất quán, key-group assignment ổn định, serializer tương thích, source offsets và giao thức cutover.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class StateRescaleDemo {
    static Map<Integer, Map<String, Long>> rescale(
            Map<Integer, Map<String, Long>> oldState,
            int newParallelism) {
        if (newParallelism <= 0) {
            throw new IllegalArgumentException("parallelism must be positive");
        }

        List<Map<String, Long>> newState = new ArrayList<>();
        for (int i = 0; i < newParallelism; i++) {
            newState.add(new LinkedHashMap<>());
        }

        for (Map<String, Long> oldPartition : oldState.values()) {
            for (Map.Entry<String, Long> entry : oldPartition.entrySet()) {
                String key = entry.getKey();
                int owner = Math.floorMod(key.hashCode(), newParallelism);
                Long previous = newState.get(owner).putIfAbsent(
                        key, entry.getValue());
                if (previous != null) {
                    throw new IllegalStateException(
                            "Duplicate key in old state: " + key);
                }
            }
        }

        Map<Integer, Map<String, Long>> result = new LinkedHashMap<>();
        for (int i = 0; i < newState.size(); i++) {
            result.put(i, Map.copyOf(newState.get(i)));
        }
        return Map.copyOf(result);
    }

    static long total(Map<Integer, Map<String, Long>> state) {
        long result = 0;
        for (Map<String, Long> partition : state.values()) {
            for (long value : partition.values()) {
                result = Math.addExact(result, value);
            }
        }
        return result;
    }

    static void printState(String label,
            Map<Integer, Map<String, Long>> state) {
        System.out.println(label);
        new TreeMap<>(state).forEach((worker, values) ->
                System.out.println("worker-" + worker + " " + new TreeMap<>(values)));
        System.out.println("total=" + total(state));
    }

    public static void main(String[] args) {
        Map<Integer, Map<String, Long>> oldState = Map.of(
                0, Map.of("account-A", 120L, "account-C", 90L),
                1, Map.of("account-B", 50L, "account-D", 140L));

        printState("Before: parallelism=2", oldState);

        Map<Integer, Map<String, Long>> scaledOut = rescale(oldState, 4);
        printState("After scale out: parallelism=4", scaledOut);

        Map<Integer, Map<String, Long>> scaledIn = rescale(scaledOut, 2);
        printState("After scale in: parallelism=2", scaledIn);
    }
}
```

Lưu thành StateRescaleDemo.java, biên dịch và chạy bằng JDK 17:

```bash
javac StateRescaleDemo.java
java StateRescaleDemo
```

Tổng state phải luôn là 400 trong cả ba lần in. Mỗi account xuất hiện đúng một lần ở state mới. Ví dụ dùng String.hashCode để dễ đọc; hệ thống phân tán thực tế phải dùng partitioning/key-group scheme ổn định, có version và tương thích giữa các lần chạy. Nếu hash function hoặc serializer thay đổi, mapping có thể không còn khôi phục đúng.

## 15. Kiểm tra sau khi rescale

Không nên chỉ xác nhận job đã chuyển sang trạng thái RUNNING. Cần kiểm tra cả tính đúng đắn và năng lực:

1. **Coverage:** mọi key group, partition hoặc operator state đều được restore.
2. **Uniqueness:** không có hai subtask cùng sở hữu một key trong cùng generation.
3. **State equivalence:** tổng count/sum hoặc checksum theo partition khớp với checkpoint nguồn.
4. **Source progress:** offset/sequence tiếp tục đúng, không có gap ngoài chính sách.
5. **Timer/window:** timer và watermark tiếp tục hợp lệ; window không bị đóng lặp.
6. **Output:** sink không mất hoặc ghi trùng do replay/cutover.
7. **Backpressure:** queue và consumer lag giảm theo kỳ vọng.
8. **Resource headroom:** CPU, heap, network và disk không vượt ngưỡng mới.
9. **Checkpoint health:** checkpoint hoàn tất ổn định sau migration.
10. **Rollback readiness:** snapshot cũ vẫn còn và có thể restore trong thời gian cam kết.

### 15.1. Metric nên theo dõi

| Metric | Dùng để đánh giá |
|---|---|
| operator_parallelism | Số subtask hiện tại |
| worker_cpu_utilization | Năng lực CPU còn dư |
| worker_memory_pressure | Rủi ro thiếu RAM/GC |
| input_rate / output_rate | Năng lực xử lý thực tế |
| consumer_lag / queue_depth | Backlog |
| state_bytes | Kích thước state cần quản lý |
| checkpoint_duration | Chi phí snapshot |
| checkpoint_alignment_time | Thời gian chờ barrier alignment |
| restore_duration | Thời gian khôi phục state |
| state_migration_bytes | Lượng state được chuyển |
| partition_skew | Chênh lệch tải giữa subtask |
| failed_restore_count | Lỗi tương thích hoặc phục hồi |

## 16. Bài tập tự thực hành

**Bài 1 — Ước lượng parallelism.** Nguồn phát 1.200 event/giây. Mỗi worker xử lý bền vững 300 event/giây. Mục tiêu utilization là 80%. Cần ít nhất bao nhiêu worker tương đương?

**Bài 2 — Phân biệt bottleneck.** CPU chỉ 25%, nhưng queue depth tăng liên tục và sink latency tăng mạnh. Có nên chỉ tăng parallelism của source không? Hãy nêu các kiểm tra cần làm.

**Bài 3 — Keyed state.** Một key account-A có balance, version, timer và dedup state. Khi key chuyển sang worker mới, những thành phần nào phải đi cùng nhau? Vì sao chỉ chuyển balance là chưa đủ?

**Bài 4 — Scale out và scale in.** Có 12 key group. Ban đầu 3 subtask chia đều. Khi tăng lên 6 subtask, mỗi subtask nhận bao nhiêu group nếu phân phối đều? Khi giảm từ 6 về 2, điều gì xảy ra với state?

**Bài 5 — Checkpoint.** Vì sao snapshot state mà không lưu source offset có thể làm event bị đọc lại hoặc bỏ sót sau restore? Nêu vai trò của consistent cut.

**Bài 6 — Hot key.** Một account chiếm 45% tổng event. Vì sao tăng parallelism từ 4 lên 16 chưa chắc cải thiện throughput? Nêu một cách xử lý và điều kiện để cách đó an toàn.

**Bài 7 — Chi phí migration.** State cần chuyển là 900 GB, băng thông hữu hiệu 300 MB/giây. Tính cận dưới thời gian truyền theo đơn vị GB thập phân. Vì sao thời gian thực tế dài hơn?

**Bài 8 — Rollback.** Job mới restore thành công nhưng sink phát hiện output trùng sau cutover. Hãy nêu các cơ chế cần xem xét trước khi thử lại migration.

### Gợi ý đáp án

- **Bài 1:** Mỗi worker được dùng ở mức mục tiêu là 300 × 0,8 = 240 event/giây. Số worker tối thiểu là ceil(1.200 / 240) = 5.
- **Bài 2:** Chưa. Sink latency cao có thể là bottleneck. Kiểm tra sink throughput/quota, network, connection pool, backpressure propagation và queue tại từng operator; scale đúng nút nghẽn hoặc giảm tốc nguồn.
- **Bài 3:** Balance, version, timer, dedup state và metadata liên quan tới cùng key phải được phục hồi nhất quán. Nếu thiếu version/dedup có thể áp dụng event cũ hoặc trùng; nếu thiếu timer có thể bỏ lỡ hành động đã hẹn.
- **Bài 4:** Với 12 group chia đều, 3 subtask nhận 4 group mỗi subtask; 6 subtask nhận 2 group mỗi subtask. Khi giảm về 2, mỗi subtask nhận khoảng 6 group, state của nhiều owner cũ được hợp nhất nhưng key riêng vẫn phải giữ độc lập.
- **Bài 5:** Nếu state phản ánh dữ liệu tới offset N nhưng restore source từ offset khác, có thể bỏ sót hoặc áp dụng lại event. Consistent cut gắn state với đúng tiến độ input và trạng thái output cần thiết.
- **Bài 6:** Key account-A vẫn được định tuyến tới một owner nên owner đó vẫn chịu phần lớn tải. Có thể salting và partial aggregation nếu phép tính có thể kết hợp kết quả một cách xác định; với state machine cần thứ tự từng event, phải giữ serialization theo key.
- **Bài 7:** 900.000 MB / 300 MB/s = 3.000 giây, khoảng 50 phút. Thời gian thực tế còn có snapshot, serialization, storage I/O, restore, index/timer initialization, contention và warm-up.
- **Bài 8:** Kiểm tra sink transaction/idempotency key, checkpoint-offset alignment, hai generation có cùng ghi output không, fencing/ownership epoch, dedup state và quy trình rollback về snapshot cũ. Không chạy hai job cùng sở hữu key nếu không có giao thức fencing.

## 17. Tổng kết

Scale tài nguyên điều chỉnh năng lực thực thi; rescale operator điều chỉnh số subtask; state migration bảo đảm các task mới tiếp tục từ trạng thái và tiến độ nhất quán. Stateless operator thường dễ phân phối lại hơn, trong khi keyed state, operator state, timer, watermark, source offset và sink transaction đều cần được xử lý theo semantics cụ thể.

Trong **DATAFLOW_PROGRAMMING**, hãy xác định bottleneck trước khi tăng worker, ước lượng năng lực có headroom, dùng autoscaling có hysteresis và tránh rescale liên tục. Với pipeline stateful, hãy tạo checkpoint/savepoint nhất quán, phân phối state theo key/partition, phục hồi metadata và xác minh output trước khi xóa snapshot cũ. Hot key, state skew, schema compatibility và chi phí truyền state có thể giới hạn lợi ích của việc tăng parallelism; migration chỉ hoàn tất khi cả tính đúng đắn lẫn năng lực vận hành đã được kiểm chứng.
