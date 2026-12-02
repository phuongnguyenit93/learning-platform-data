# Đặt giới hạn lưu trạng thái sau khi cửa sổ kết thúc

> **Chương:** Thời gian và cửa sổ  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Xác định khi nào một cửa sổ đã đủ điều kiện phát kết quả, khi nào còn chấp nhận sự kiện đến muộn, khi nào chốt kết quả, và khi nào có thể xóa trạng thái mà không làm sai hợp đồng xử lý.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **window end**, **watermark**, **on-time emission**, **allowed lateness**, **finalization**, **state retention/TTL** và **physical cleanup**.
2. Viết một hợp đồng lưu state với thời hạn rõ ràng theo **event time**, có chính sách riêng cho bản ghi đến muộn, replay, correction và backfill.
3. Lý giải vì sao **cửa sổ đã kết thúc theo thời gian không đồng nghĩa có thể xóa ngay state**, và vì sao một window được gắn `FINAL` cũng không tự chứng minh mọi sự kiện tương lai đều đã tới.
4. Tính giới hạn số cửa sổ đang giữ, số khóa, kích thước accumulator, lịch sử dedup và ảnh hưởng của watermark/partition chậm đến bộ nhớ.
5. Thiết kế **dọn state** cùng cơ chế checkpoint, sink idempotent, output version và các ngưỡng backpressure; tránh khởi tạo lại cửa sổ đã bị chốt khi gặp sự kiện cũ.
6. Viết ví dụ **Java 17 với Collections và Stream API** mô phỏng cửa sổ 5 phút, chờ dữ liệu muộn 2 phút, lưu state thêm 1 phút, cập nhật kết quả theo phiên bản rồi giải phóng state.
7. Kiểm thử những tình huống biên trong **batch, streaming và hệ thống phân tán**, bao gồm watermark nhảy mốc, sự kiện đúng biên, crash/replay, session merge, TTL và late-event policy.

## 1. Vấn đề: cửa sổ kết thúc lúc 10:05, vậy khi nào được xóa state?

Giả sử pipeline tính tổng doanh thu theo SKU trong cửa sổ **5 phút theo event time**:

~~~text
Window W0 = [10:00, 10:05)
  PEN  10:01 → 100 đơn vị
  BOOK 10:02 →  50 đơn vị
  PEN  10:04 →  30 đơn vị
~~~

Đến khi hệ thống quan sát watermark đạt **10:05**, nó có thể phát kết quả đúng giờ:

~~~text
W0 / PEN  = 130
W0 / BOOK = 50
~~~

Nhưng lúc **10:05:20**, một sự kiện hợp lệ xảy ra lúc **10:04:50** mới được giao tới pipeline:

~~~text
PEN, occurredAt=10:04:50, value=20
~~~

Nếu đã xóa state lúc watermark vừa đạt 10:05, pipeline không còn tổng 130 để cập nhật thành **150**. Nó có thể đánh rơi sự kiện, mở một accumulator mới thành 20, hoặc cộng sai vào cửa sổ 10:05–10:10.

Ngược lại, nếu giữ **mọi cửa sổ mãi mãi**, bộ nhớ của hệ thống chạy liên tục sẽ tăng theo số khóa và số cửa sổ đã qua. Khi gặp hàng triệu khóa, thiết kế này có thể gây **GC, checkpoint lớn, backpressure và hết bộ nhớ**.

**Bài toán thực tế:** chọn một **horizon chấp nhận thay đổi** và một **horizon lưu state** vừa đáp ứng yêu cầu dữ liệu muộn, vừa có giới hạn tài nguyên, đồng thời đưa ra hành vi được xác định cho những sự kiện đến sau horizon đó.

### 1.1. Vị trí của state trong DATA_PROCESSING

~~~mermaid
flowchart LR
    A["Nguồn event"] --> B["Decode, parse, validate"]
    B --> C["Chuẩn hóa key + event time"]
    C --> D["Dedup / filter"]
    D --> E["Gán event vào window"]
    E --> F["Cập nhật keyed window state"]
    F --> G["Phát snapshot/version"]
    F --> H["Timer + watermark"]
    H --> I["Finalization"]
    I --> J["State cleanup"]
    B -->|Sai hợp đồng| Q["Quarantine"]
    E -->|Quá muộn| L["Late-event policy"]
~~~

Window state thường giữ kết quả **gom nhóm/tổng hợp** cho từng `(key,window)`; dedup, join và metadata cửa sổ có thể cần những vùng state **khác**. Xóa một map của aggregate không có nghĩa toàn bộ trạng thái liên quan của pipeline đã được giải phóng.

## 2. Những khái niệm thời gian phải tách biệt

| Khái niệm | Ý nghĩa | Không được đồng nhất với |
| --- | --- | --- |
| **Event time** | Thời điểm nghiệp vụ gắn với sự kiện | Thời điểm message tới consumer |
| **Processing time** | Thời điểm processor xử lý/đếm giờ | Thời điểm sự kiện thật sự xảy ra |
| **Window end** | Biên trên loại trừ của một khoảng thời gian | Thời điểm đã nhận đủ mọi sự kiện thuộc window |
| **Watermark** | Tín hiệu tiến độ event time theo ngữ nghĩa engine/nguồn | Global log offset hay chứng cứ tuyệt đối không còn late event |
| **On-time emission** | Bản kết quả phát tại mốc hoàn thành đúng giờ quy định | Kết quả bất biến vĩnh viễn |
| **Allowed lateness** | Horizon cho phép update/retraction đối với window đã qua mốc on-time | Khoảng lưu state query hoặc retention của broker |
| **Finalization** | Mốc ứng dụng/engine không còn nhận sửa window theo chính sách hiện hành | Xóa vật lý state hoặc xóa bản báo cáo đã lưu |
| **State retention/TTL** | Thời hạn giữ một phần state đã định | Tự động bảo đảm replay/idempotency của toàn hệ |
| **Cleanup** | Tác vụ xóa state vật lý hoặc đánh dấu có thể thu gom | Thời điểm cần xóa dữ liệu ở sink |
| **Sink retention** | Thời gian giữ kết quả đã công bố | Thời gian giữ state tính toán trong processor |

Trong thực tế, một số framework dùng tên timer, trigger, allowed lateness, state TTL hoặc cleanup khác nhau. Bài này định nghĩa **hợp đồng minh họa riêng** để phân biệt các mốc; không nên suy rằng bất kỳ framework nào cũng triển khai chính xác các mốc bằng cùng API.

### 2.1. Cửa sổ nửa kín

Một tumbling window 5 phút có dạng:

\[
W_0=[10{:}00,10{:}05),\qquad
W_1=[10{:}05,10{:}10)
\]

Sự kiện có `eventTime = 10:04:59.999` thuộc **W0**; sự kiện tại **đúng 10:05:00** thuộc **W1**. Khoảng nửa kín tránh một sự kiện ở biên bị tính vào hai cửa sổ liền nhau.

### 2.2. Cửa sổ kết thúc theo event time chưa chắc đã đóng với processor

Nếu đồng hồ tường trên máy đã là **10:06**, không thể từ đó suy rằng watermark theo event time đã đi qua **10:05**. Một partition nguồn có thể chậm, mất kết nối hoặc vẫn phát sự kiện mang timestamp cũ.

Đối với xử lý event time, trạng thái “cửa sổ đã có thể phát/chốt” phải dựa trên **quy tắc tiến độ event time của hệ thống**, không đơn giản lấy `Instant.now()` so với `windowEnd`.

## 3. Hợp đồng ba mốc: phát on-time, chốt final, dọn state

Đặt:

- \(E\): **endExclusive** của cửa sổ.
- \(W\): watermark hiện tại, tiến không lùi trong phạm vi xử lý.
- \(L\): thời gian chấp nhận late event sau end.
- \(H\): thời gian lưu state bổ sung **sau final** cho mục đích query/chẩn đoán/đối chiếu.

Với hợp đồng của bài:

\[
T_{\mathrm{onTime}}=E
\]

\[
T_{\mathrm{final}}=E+L
\]

\[
T_{\mathrm{cleanup}}=E+L+H
\]

Một `window/key` có state sẽ trải qua các mốc:

| Điều kiện của watermark | Trạng thái logic | Có được nhận sự kiện cho window? | Có thể làm gì? |
| --- | --- | --- | --- |
| \(W<E\) | `OPEN` | Có, nếu event hợp lệ | Cập nhật accumulator |
| \(E\le W<E+L\) | `ON_TIME_EMITTED` | Có theo late policy | Phát revision/upsert nếu đóng góp đổi |
| \(E+L\le W<E+L+H\) | `FINAL_RETAINED` | **Không** theo hợp đồng này | Giữ state để truy vấn/đối soát, không sửa |
| \(W\ge E+L+H\) | `CLEANED` | **Không** | Thu gom state tính toán; giữ metadata/sink theo chính sách khác |

**Biên được tính nhất quán:** với điều kiện trong bảng, một sự kiện đến khi **`W == E + L`** đã **quá muộn**. Không diễn giải “allowed lateness 2 phút” thành có thể nhận thay đổi đến bất cứ lúc nào trên đồng hồ tường trước 10:07.

### 3.1. Ví dụ cụ thể

Cho W0 là `[10:00,10:05)` và:

~~~text
WINDOW_SIZE      = 5 phút
ALLOWED_LATENESS = 2 phút
POST_FINAL_HOLD  = 1 phút
~~~

Ta có:

~~~text
10:00                  10:05        10:07       10:08
  |----------------------|------------|-----------|
     W0: event time      ON_TIME      FINAL       CLEANUP
                         cho phép     từ chối     xóa state
                         late update  late event  xử lý
~~~

Ví dụ:

- Watermark tiến tới **10:05**: phát snapshot on-time cho các key đã thấy trong W0.
- Một sự kiện W0 đến khi watermark **10:05:30**: còn nằm trong horizon chấp nhận, được thêm vào state và phát bản cập nhật.
- Watermark tới **10:07**: phát `FINAL`, từ đây từ chối các thay đổi W0 mới theo policy.
- Watermark tới **10:08**: xóa accumulator và dedup state của W0 khỏi processor.

**Thời điểm giữa 10:07 và 10:08**, state vẫn tồn tại nhưng **không được sửa**. Đây là một thiết kế giữ lại có chủ đích, không phải cửa sổ “mở lại”.

### 3.2. `H = 0` có hợp lệ không?

Có thể. Nếu không có nhu cầu giữ state sau final, đặt \(H=0\) và xóa ngay sau khi chốt, **sau khi** kết quả đã được bảo toàn theo hợp đồng commit/checkpoint.

Một số ứng dụng chọn \(H>0\) để debug hoặc phục vụ truy vấn trạng thái cuối trong processor. Điều này tiêu tốn bộ nhớ và **không làm allowed lateness dài thêm**.

### 3.3. `FINAL` là quyết định hợp đồng, không phải chân lý tuyệt đối

Watermark và late-event horizon phản ánh **giả định/điều kiện vận hành**. Dữ liệu có timestamp cũ có thể tới **sau** khi window final, chẳng hạn do mạng, nguồn khôi phục, dữ liệu nhập muộn hoặc backfill.

Khi ấy hệ thống cần chính sách:

- Bỏ và ghi chỉ số theo nguồn (chỉ phù hợp khi nghiệp vụ chấp nhận mất phần đóng góp muộn).
- Chuyển sang nhánh `TOO_LATE`/quarantine có khả năng audit.
- Đưa vào quy trình **backfill/recompute** và công bố phiên bản mới.
- Đánh dấu báo cáo đã chốt cần correction ngoài luồng.

Không có lựa chọn đúng cho mọi ứng dụng. Báo cáo tiền, giao dịch hoặc tồn kho có thể không được phép âm thầm bỏ dữ liệu muộn.

## 4. TTL của state khác allowed lateness và khác retention của sink

Một nguồn lỗi phổ biến là đặt `state.ttl = 5 minutes` rồi cho rằng window 5 phút sẽ được xử lý đúng.

Nếu một window bắt đầu 10:00, kết thúc 10:05 và cho late event tới watermark 10:07, TTL 5 phút tính từ **lần cập nhật đầu tiên lúc 10:00** có thể hết hạn **trước khi window được chốt**. Hệ thống có thể mất state khi vẫn còn phải nhận late events.

### 4.1. Những clock dùng cho TTL

| Kiểu giới hạn | Đồng hồ/cơ sở tiến độ | Rủi ro |
| --- | --- | --- |
| **Event-time cleanup** | Watermark và mốc end/final/cleanup | State giữ lâu khi watermark đứng yên |
| **Processing-time TTL** | Thời gian chạy của processor | Có thể xóa trước khi event time đủ điều kiện final |
| **Idle timeout** | Thời gian không có event của key | Một key ít hoạt động vẫn có window chưa chốt |
| **Checkpoint/sink retention** | Chính sách lưu trữ bền vững | Không phản ánh tự động late-event horizon |
| **Dedup TTL** | Theo event age, processing age hoặc horizon replay | Replay sau TTL có thể được tính lần nữa |

Đừng trộn lẫn các TTL vào một tham số tên chung `retentionMinutes`. Một tài liệu thiết kế nên chỉ rõ **đối tượng cần giữ, đồng hồ bắt đầu, điều kiện xóa, nguồn quyết định và hậu quả của dữ liệu tới sau đó**.

### 4.2. Cần phân biệt ít nhất bốn loại state

| Loại state | Nội dung điển hình | Điều kiện dọn gợi ý |
| --- | --- | --- |
| **Window accumulator** | Count, sum, min/max, histogram | Khi không còn nhận sửa window và output đã an toàn |
| **Dedup state** | Event ID, source position, fingerprint | Theo horizon replay/idempotency **được cam kết**, có thể dài hơn window |
| **Join/reference state** | Bản ghi từ nguồn khác chờ join | Theo thời gian chờ join, update/retraction và chính sách lateness riêng |
| **Sink/result state** | Snapshot final, version, audit manifest | Theo quy định báo cáo, truy vấn, kiểm toán và backfill |

Một pipeline có thể xóa **accumulator W0** nhưng vẫn cần giữ **idempotency key** lâu hơn để chống trùng khi nguồn phát lại. Ngược lại, nếu toàn bộ sự kiện có timestamp W0 sau final đều bị từ chối, thì dedup **cục bộ cho W0** có thể được xóa cùng window; phải chứng minh điều đó phù hợp với hợp đồng.

### 4.3. Xóa vật lý có thể không xảy ra đúng lúc mốc logic

Trong engine thực tế, state expiration có thể được thực hiện **lười** khi đọc/ghi, theo background compaction hoặc timer. Do đó:

- **Không chấp nhận late event sau final** là điều kiện logic.
- **Giải phóng bytes trên đĩa/RAM đúng thời điểm** là hoạt động tài nguyên có thể trễ.

Nếu thiết kế yêu cầu “mọi state biến mất chính xác tại 10:08:00”, phải xác nhận engine/backend có bảo đảm đó không. Không nên suy từ `TTL=1 minute` rằng tất cả bản ghi đã được xóa vật lý ngay vào giây cuối của phút ấy.

## 5. Chính sách cho sự kiện đến sau khi window đã chốt

Sau `FINAL`, nhận một sự kiện có event time thuộc window cũ đặt ra câu hỏi: **giữ nguyên final hay cập nhật lại lịch sử?**

| Chính sách | Cách xử lý | Khi có thể phù hợp | Phải công bố |
| --- | --- | --- | --- |
| `DROP_WITH_METRIC` | Không thay state, đếm too-late | Chỉ số realtime chấp nhận sai lệch late | Tỷ lệ bỏ, phạm vi bảo đảm |
| `SIDE_OUTPUT` | Chuyển bản ghi sang kênh trễ | Cần audit/điều tra và xử lý riêng | Đường tái xử lý, retention |
| `QUARANTINE` | Giữ bản ghi với reason và lineage | Bản ghi trễ là vi phạm SLA dữ liệu | Quy trình xử lý và phê duyệt |
| `BACKFILL` | Tái tính lịch sử từ nguồn chuẩn | Báo cáo cần completeness cao | Phiên bản báo cáo thay thế và đối soát |
| `RETRACTION`/`REVISION` | Rút/cập nhật kết quả đã công bố | Sink và người dùng hỗ trợ bản sửa | Khóa, version, thứ tự áp dụng |

**Không tự tạo lại `window state` rỗng** sau khi đã cleanup chỉ vì một sự kiện cũ đến. Nếu W0 đã chốt với 150, tạo một state mới tổng=20 rồi phát `W0=20` là ghi đè sai; phát thêm `W0 delta=20` cũng có thể sai nếu sự kiện là replay.

### 5.1. `TOO_LATE` và `INVALID` khác nhau

Một sự kiện có timestamp hợp lệ 10:04 nhưng tới sau khi watermark đạt 10:07 không sai cú pháp hay số tiền. Nó là sự kiện **quá muộn theo hợp đồng window**.

Một timestamp không parse được, quantity âm trái contract hoặc value overflow là **invalid** trước khi xét lateness. Tách các nhóm giúp vận hành thấy:

- Nguồn có chất lượng dữ liệu kém hay không?
- Watermark/allowed lateness có phù hợp với độ trễ thực tế không?
- Có sự kiện nào bị mất khỏi báo cáo chính thức?

### 5.2. Replay sau cleanup và giữ lịch sử dedup

Giả sử `E-01` từng được cộng 100 vào W0. Sau cleanup, nguồn phát lại cùng event:

- Nếu policy từ chối **mọi sự kiện W0 sau final**, nó sẽ bị đánh dấu `TOO_LATE`, **không mở lại state**.
- Nếu hệ thống vẫn cho phép backfill hay revision muộn, cần biết `E-01` đã được tính trước đó, hoặc phải **tái tính từ nguồn canonical**. Nếu không, có nguy cơ đếm trùng.

Không nói “dedup có TTL bằng window size” như một quy tắc chung. **Horizon dedup phải đủ để đáp ứng horizon mà cùng event còn có thể tạo tác động ở sink.**

## 6. Xác định giới hạn bộ nhớ từ khóa, số cửa sổ và lateness

Gọi:

- \(K\): số khóa hoạt động đồng thời.
- \(D\): độ dài tumbling window.
- \(L\): allowed lateness.
- \(H\): post-final retention.
- \(B\): số byte state trung bình trên một `(key,window)` **bao gồm overhead đã ước lượng**.

Với tốc độ tiến watermark đều, các cửa sổ có thể cùng tồn tại trong vùng horizon:

\[
R=D+L+H
\]

Một **ước lượng minh họa** cho số window đang giữ trên mỗi khóa:

\[
N_{\mathrm{windows/key}}\approx
\left\lceil\frac{D+L+H}{D}\right\rceil
\]

Nếu \(D=5\) phút, \(L=2\) phút, \(H=1\) phút thì:

\[
\left\lceil\frac{5+2+1}{5}\right\rceil=2
\]

Đây là **ước lượng theo mô hình tumbling, đồng đều và watermark tiến đều**, không phải một hard bound cho mọi engine. Tại các mốc biên, số window có state có thể phụ thuộc thứ tự tạo/xóa và các key không hoạt động. Các event timestamp ở tương lai rất xa, checkpoint bị giữ, state stale hoặc nguồn đứng watermark có thể làm số state thực **vượt ước lượng**.

Với \(K=100000\) khóa và trung bình \(B=240\) byte trên mỗi `(key,window)`, một ước lượng thô:

\[
M\approx K\times2\times240
=48000000\ {\rm bytes}\approx45{,}8\ {\rm MiB}
\]

**Không dùng con số này làm ngân sách heap đã được đo.** Nó chưa kể:

- Dedup IDs, hash tables, state store index, Java object headers và GC metadata.
- Serialized state, checkpoint, copies/replicas, pending writes và compaction.
- Join/side output, late-event buffer, network queue và các cửa sổ session/sliding.
- Skew/hot keys và hệ số dữ liệu đỉnh cao hơn trung bình.

### 6.1. Sliding window và session window có chi phí khác

- **Tumbling:** sự kiện thường thuộc một cửa sổ không chồng lấn ở một độ dài cố định.
- **Sliding:** một sự kiện có thể thuộc **nhiều cửa sổ**, số đóng góp/state có thể lớn hơn tumbling tùy slide và size.
- **Session:** cửa sổ có biên **phụ thuộc khoảng cách giữa sự kiện**; một late event có thể **nối hai session** và buộc merge state/retact output.

Không được áp dụng công thức tumbling như hard limit cho mọi loại cửa sổ.

### 6.2. Watermark đứng yên là rủi ro giữ state

Nếu cleanup chỉ dựa trên event-time watermark mà watermark **không tiến**:

1. Các mốc final/cleanup không được kích hoạt.
2. State cũ không tự được giải phóng theo đồng hồ tường.
3. Sự kiện thuộc các window mới hoặc key mới có thể tiếp tục tạo state, làm memory tăng.

Hệ thống phân tán có thể cần **idle-partition detection**, nguồn watermark policy và giới hạn queue/memory; mọi cơ chế “đẩy watermark hộ” đều phải được cân nhắc với rủi ro **loại nhầm dữ liệu đến muộn**.

### 6.3. Quy định giới hạn cứng khi tài nguyên không đủ

Ví dụ một worker có thể đặt:

~~~text
maxActiveWindowsPerWorker = 250000
maxDedupEntriesPerWorker  = 2000000
maxPendingBytes           = 256 MiB
maxCheckpointDuration     = ngưỡng SLO đã phê duyệt
~~~

Đây là **giá trị minh họa, không phải mức mặc định được khuyến nghị**. Khi chạm giới hạn, không được tự xóa state chưa final để “giải phóng RAM”.

Chiến lược đúng hơn có thể là **backpressure, spill/state backend khác, tăng partition, giảm độ giữ lại sau final, hoặc đổi chính sách lateness với sự phê duyệt nghiệp vụ**.

## 7. Xử lý đóng cửa sổ không đồng nghĩa xóa ngay

Một thiết kế an toàn nên tách các bước:

~~~mermaid
flowchart TD
    A["OPEN: nhận event hợp lệ"] --> B{"watermark >= end?"}
    B -->|Chưa| A
    B -->|Có| C["Emit ON_TIME snapshot"]
    C --> D["Cho phép late update khi W < end+L"]
    D -->|Late hợp lệ| E["Update state + emit revision"]
    E --> D
    D -->|W >= end+L| F["Emit FINAL + chốt window"]
    F --> G["Giữ state thêm H, không nhận sửa"]
    G -->|W >= end+L+H| I["Cleanup state khi output đã an toàn"]
    F --> J["Từ chối/side-output late beyond policy"]
    I --> J
~~~

### 7.1. “Đã gửi FINAL” vẫn có thể chưa được phép xóa

Ngay cả khi event-time timer cho biết có thể chốt, processor còn phải xét:

- Sink đã chấp nhận kết quả `FINAL` theo hợp đồng hay chưa?
- Checkpoint đã bảo toàn state và offset/nguồn liên quan chưa?
- Kết quả có bị ghi thành nhiều bản duplicate khi retry không?
- Có cleanup timer/metadata cần lưu cho crash recovery không?

Ví dụ: emit `FINAL W0=150` thành công ở sink nhưng crash trước checkpoint. Sau restart, processor có thể replay late event và phát lại FINAL. Nếu sink chỉ `APPEND` cộng số tiền, tổng sẽ sai. Sink nên hiểu các bản ghi là **snapshot/upsert có phiên bản**, hoặc dùng transaction/idempotency tương ứng.

### 7.2. Xóa có điều kiện theo acknowledgment/commit

Một số kiến trúc cần **điều kiện kép**:

~~~text
eligibleForCleanup =
    eventTimePassedCleanupDeadline
    AND requiredFinalOutputCommitted
    AND state/offsetCheckpointConsistent
~~~

Không nhất thiết mọi engine biểu diễn điều kiện dưới dạng boolean trong code; nhiều framework phối hợp qua checkpoint và operator lifecycle. Nhưng thiết kế phải nêu được **bằng chứng nào cho phép dọn state mà không mất dữ liệu cần thiết để phục hồi**.

### 7.3. Nếu publish `FINAL` thất bại?

Không đổi `window.state=SUCCESS` rồi xóa tất cả thông tin cần để retry. Có thể:

- Giữ window trong `FINAL_PENDING_COMMIT`.
- Persist snapshot và idempotency key để retry.
- Dừng tiến độ/điều tiết upstream hoặc checkpoint theo cơ chế engine.
- Chuyển lỗi sang đường vận hành nếu hết retry budget.

**Lỗi sink và quá muộn của event là hai loại vấn đề khác nhau.** Cái thứ nhất cần phục hồi công bố; cái thứ hai cần hợp đồng dữ liệu.

## 8. Ví dụ thực hành: cửa sổ 5 phút, L=2 phút, H=1 phút

Ta xây một bộ xử lý mô phỏng cho **hai khóa `A`,`B`**. Mỗi event có:

- `eventId`: định danh duy nhất **trong phạm vi `(key,window)`** ở ví dụ.
- `key`: `A` hoặc `B`.
- `eventTime`: `Instant` theo UTC.
- `amount`: số nguyên dương; tổng dùng `Math.addExact`.

**Lưu ý:** Nếu nguồn cam kết ID **toàn cục** hoặc có thể phát cùng ID vào một window khác, production cần dedup xuyên window với phạm vi/horizon tương ứng. Ở bài này, dedup được giữ **trong state của `(key,window)`**.

### 8.1. Dòng sự kiện và tiến độ watermark

| Bước | Hành động | Watermark tại lúc nhận | Kết quả |
| --- | --- | --- | --- |
| 1 | `E-01 A 10:01 +100` | 10:00 | Accepted W0/A |
| 2 | `E-02 B 10:02 +50` | 10:00 | Accepted W0/B |
| 3 | `E-03 A 10:04:30 +30` | 10:00 | Accepted W0/A |
| 4 | Replay `E-02` giống hệt | 10:00 | `DUPLICATE`, không cộng |
| 5 | `E-02` cùng ID, amount=70 | 10:00 | `CONFLICT`, không cộng |
| 6 | Nâng watermark lên **10:05** | 10:05 | `ON_TIME`: W0/A=130, W0/B=50 |
| 7 | `E-04 A 10:04:50 +20` | 10:05 | Accepted late; W0/A thành **150**, phát revision |
| 8 | `E-05 A 10:06 +40` | 10:05 | Accepted W1/A |
| 9 | Nâng watermark lên **10:07** | 10:07 | `FINAL`: W0/A=150, W0/B=50 |
| 10 | `E-06 B 10:03 +10` | 10:07 | `TOO_LATE`, không sửa W0 |
| 11 | Nâng watermark lên **10:08** | 10:08 | Cleanup state W0/A và W0/B |
| 12 | Replay `E-01 A 10:01 +100` | 10:08 | `TOO_LATE`, không mở lại W0 |
| 13 | Watermark lên **10:10** | 10:10 | `ON_TIME`: W1/A=40 |
| 14 | Watermark lên **10:12** | 10:12 | `FINAL`: W1/A=40 |
| 15 | Watermark lên **10:13** | 10:13 | Cleanup state W1/A |

**Các mốc trong cột watermark là tiến độ event time do bộ mô phỏng điều khiển**, không phải thời điểm đồng hồ thực tế của một máy.

### 8.2. Bản kết quả được công bố

| `(key,window)` | ON_TIME | Update sau on-time | FINAL | Cleanup |
| --- | ---: | ---: | ---: | --- |
| `(A,[10:00,10:05))` | 130 | 150 | **150** | 10:08 |
| `(B,[10:00,10:05))` | 50 | — | **50** | 10:08 |
| `(A,[10:05,10:10))` | 40 | — | **40** | 10:13 |

Tổng ba kết quả **FINAL**:

\[
150+50+40=240
\]

Đối soát số **delivery lần nhận**:

\[
9=5_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+
1_{\mathrm{conflict}}+
2_{\mathrm{tooLate}}
\]

Trong 5 accepted có **1 sự kiện được chấp nhận sau ON_TIME nhưng trước FINAL**. Có 3 nhóm `(key,window)` nhận dữ liệu, nên kết thúc ví dụ kỳ vọng:

~~~text
onTimeEmissions=3
lateUpserts=1
finalEmissions=3
cleanedWindows=3
activeWindowStates=0
~~~

### 8.3. Phải phát phiên bản, không cộng các snapshot

Với W0/A:

~~~text
ON_TIME  version=1 amount=130
REVISION version=2 amount=150
FINAL   version=3 amount=150
~~~

Đó là **ba snapshot cùng khóa kết quả `(A,W0)`**, không phải ba delta được phép cộng. Sink dạng upsert có thể giữ **bản phiên bản cao nhất**; downstream không được cộng `130+150+150` thành 430.

Nếu dùng sink chỉ nhận delta, giao thức phải khác: phiên bản/sự kiện delta duy nhất và khả năng idempotent, hoặc retraction rõ. Ví dụ Java chọn **snapshot versioned** để minh họa.

## 9. Java 17: phát kết quả, nhận late update rồi dọn state

Chương trình dùng:

- `Instant` và `Duration` để biểu diễn thời gian; không đoán epoch seconds/millis.
- `record KeyWindow(key,start)` làm khóa của state.
- `TreeMap<KeyWindow,WindowState>` lưu state theo khóa/cửa sổ.
- `Map<eventId,Fingerprint>` nhận diện duplicate và conflict **trong window còn mở**.
- `advanceWatermark(...)` kích hoạt `ON_TIME`, `FINAL`, `CLEANUP` theo hợp đồng ở mục 3.
- `Math.addExact` kiểm tra các phép cộng và số phiên bản.
- `List<Emission>` cùng `Map<KeyWindow,Emission>` mô phỏng lịch sử phát và bản cuối ở sink.
- Stream API để đối soát số lần nhận và tổng các **snapshot FINAL**, không cộng những snapshot trung gian.

**Phạm vi demo:** xử lý tuần tự, watermark được cung cấp thủ công, state và sink ở RAM, không có broker/checkpoint/transaction. Chương trình tập trung vào **thời hạn nhận late event và dọn state**, không thay thế một stream processing framework.

### 9.1. Chương trình hoàn chỉnh

Lưu thành **WindowStateRetentionDemo.java**, biên dịch bằng Java 17 trở lên:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class WindowStateRetentionDemo {
    private static final long WINDOW_SECONDS = 5L * 60L;
    private static final Duration WINDOW = Duration.ofMinutes(5);
    private static final Duration LATENESS = Duration.ofMinutes(2);
    private static final Duration POST_FINAL_HOLD = Duration.ofMinutes(1);

    record Event(
        String eventId, String key,
        Instant eventTime, long amount
    ) {}

    record KeyWindow(String key, Instant start) {
        Instant end() {
            return start.plus(WINDOW);
        }
        Instant finalAt() {
            return end().plus(LATENESS);
        }
        Instant cleanupAt() {
            return finalAt().plus(POST_FINAL_HOLD);
        }
    }

    record Fingerprint(Instant eventTime, long amount) {}

    record Emission(
        KeyWindow keyWindow, String kind, long version,
        long eventCount, long amountSum
    ) {}

    private static final Comparator<KeyWindow> WINDOW_ORDER =
        Comparator.comparing(KeyWindow::start)
            .thenComparing(KeyWindow::key);

    static final class WindowState {
        long eventCount = 0L;
        long amountSum = 0L;
        long outputVersion = 0L;
        boolean onTimeEmitted = false;
        boolean finalized = false;

        // Chinh xac trong pham vi key+window khi state con ton tai.
        final Map<String, Fingerprint> seen = new HashMap<>();
    }

    static KeyWindow windowOf(Event event) {
        long second = event.eventTime().getEpochSecond();
        long bucket = Math.floorDiv(second, WINDOW_SECONDS);
        long startSecond = Math.multiplyExact(
            bucket, WINDOW_SECONDS);
        return new KeyWindow(
            event.key(), Instant.ofEpochSecond(startSecond));
    }

    static final class Engine {
        private final NavigableMap<KeyWindow, WindowState> states =
            new TreeMap<>(WINDOW_ORDER);
        private final List<Emission> history = new ArrayList<>();
        private final Map<KeyWindow, Emission> latest =
            new TreeMap<>(WINDOW_ORDER);

        private Instant watermark =
            Instant.parse("2026-11-01T10:00:00Z");

        long received = 0L;
        long accepted = 0L;
        long duplicate = 0L;
        long conflict = 0L;
        long tooLate = 0L;
        long invalid = 0L;
        long lateUpserts = 0L;
        long onTimeEmissions = 0L;
        long finalEmissions = 0L;
        long cleanedWindows = 0L;

        String ingest(Event event) {
            received = Math.addExact(received, 1L);
            if (event == null
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.key() == null
                || !Set.of("A", "B").contains(event.key())
                || event.eventTime() == null
                || event.amount() <= 0L) {
                invalid = Math.addExact(invalid, 1L);
                return "INVALID";
            }

            KeyWindow window = windowOf(event);
            // Check deadline TRUOC khi tao state.
            // Neu da final/cleanup thi khong duoc mo lai window.
            if (!watermark.isBefore(window.finalAt())) {
                tooLate = Math.addExact(tooLate, 1L);
                return "TOO_LATE";
            }

            WindowState state = states.computeIfAbsent(
                window, ignored -> new WindowState());
            Fingerprint fp = new Fingerprint(
                event.eventTime(), event.amount());
            Fingerprint old = state.seen.get(event.eventId());
            if (old != null) {
                if (old.equals(fp)) {
                    duplicate = Math.addExact(duplicate, 1L);
                    return "DUPLICATE";
                }
                conflict = Math.addExact(conflict, 1L);
                return "CONFLICT";
            }

            // Stage phep cong co kiem tra truoc khi thay state.
            long nextCount = Math.addExact(state.eventCount, 1L);
            long nextSum = Math.addExact(
                state.amountSum, event.amount());
            long nextAccepted = Math.addExact(accepted, 1L);

            state.seen.put(event.eventId(), fp);
            state.eventCount = nextCount;
            state.amountSum = nextSum;
            accepted = nextAccepted;

            // Late so voi moc ON_TIME, nhung CHUA qua final.
            boolean afterOnTime = !watermark.isBefore(window.end());
            if (afterOnTime) {
                // Upsert ca khi key moi xuat hien muon lan dau.
                state.onTimeEmitted = true;
                emit("LATE_UPSERT", window, state);
                lateUpserts = Math.addExact(lateUpserts, 1L);
                return "ACCEPTED_LATE";
            }
            return "ACCEPTED";
        }

        private void emit(
            String kind, KeyWindow window, WindowState state
        ) {
            long nextVersion = Math.addExact(
                state.outputVersion, 1L);
            Emission item = new Emission(
                window, kind, nextVersion,
                state.eventCount, state.amountSum);

            Emission previous = latest.get(window);
            if (previous != null
                && item.version() <= previous.version()) {
                throw new IllegalStateException(
                    "NON_MONOTONIC_OUTPUT_VERSION");
            }
            state.outputVersion = nextVersion;
            history.add(item);
            latest.put(window, item);

            System.out.printf(Locale.ROOT,
                "emit=%s window=%s key=%s version=%d"
                    + " count=%d amount=%d%n",
                kind, window.start(), window.key(),
                nextVersion,
                state.eventCount, state.amountSum);
        }

        void advanceWatermark(Instant next) {
            if (next == null || next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MUST_NOT_DECREASE");
            }
            watermark = next;
            System.out.println("watermark=" + watermark);

            // Khong dung forEach roi xoa Map truc tiep.
            Iterator<Map.Entry<KeyWindow, WindowState>> it =
                states.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<KeyWindow, WindowState> entry =
                    it.next();
                KeyWindow window = entry.getKey();
                WindowState state = entry.getValue();

                if (!state.onTimeEmitted
                    && !watermark.isBefore(window.end())) {
                    emit("ON_TIME", window, state);
                    state.onTimeEmitted = true;
                    onTimeEmissions = Math.addExact(
                        onTimeEmissions, 1L);
                }

                if (!state.finalized
                    && !watermark.isBefore(window.finalAt())) {
                    emit("FINAL", window, state);
                    state.finalized = true;
                    finalEmissions = Math.addExact(
                        finalEmissions, 1L);
                }

                if (!watermark.isBefore(window.cleanupAt())) {
                    if (!state.finalized) {
                        throw new IllegalStateException(
                            "CLEANUP_BEFORE_FINAL");
                    }
                    it.remove();
                    cleanedWindows = Math.addExact(
                        cleanedWindows, 1L);
                    System.out.printf(
                        "cleanup window=%s key=%s%n",
                        window.start(), window.key());
                }
            }
        }

        int activeStateCount() {
            return states.size();
        }

        Map<KeyWindow, Emission> latestSnapshots() {
            return Collections.unmodifiableMap(latest);
        }

        List<Emission> outputHistory() {
            return Collections.unmodifiableList(history);
        }
    }

    static Event e(
        String id, String key, String eventTime, long amount
    ) {
        return new Event(
            id, key, Instant.parse(eventTime), amount);
    }

    static void deliver(Engine engine, Event event) {
        String outcome = engine.ingest(event);
        System.out.printf(
            "receive=%s outcome=%s%n",
            event.eventId(), outcome);
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        // W0=[10:00,10:05). L=2 phut. H=1 phut.
        Event e1 = e(
            "E-01", "A", "2026-11-01T10:01:00Z", 100);
        Event e2 = e(
            "E-02", "B", "2026-11-01T10:02:00Z", 50);
        Event e3 = e(
            "E-03", "A", "2026-11-01T10:04:30Z", 30);

        deliver(engine, e1);
        deliver(engine, e2);
        deliver(engine, e3);
        deliver(engine, e2); // Replay.
        deliver(engine, e(
            "E-02", "B", "2026-11-01T10:02:00Z", 70));

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:05:00Z"));

        deliver(engine, e(
            "E-04", "A", "2026-11-01T10:04:50Z", 20));
        deliver(engine, e(
            "E-05", "A", "2026-11-01T10:06:00Z", 40));

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:07:00Z"));
        deliver(engine, e(
            "E-06", "B", "2026-11-01T10:03:00Z", 10));

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:08:00Z"));
        deliver(engine, e1); // Replay cu SAU cleanup.

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:10:00Z"));
        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:12:00Z"));
        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:13:00Z"));

        KeyWindow a0 = new KeyWindow(
            "A", Instant.parse("2026-11-01T10:00:00Z"));
        KeyWindow b0 = new KeyWindow(
            "B", Instant.parse("2026-11-01T10:00:00Z"));
        KeyWindow a1 = new KeyWindow(
            "A", Instant.parse("2026-11-01T10:05:00Z"));

        Map<KeyWindow, Long> expected = Map.of(
            a0, 150L, b0, 50L, a1, 40L);
        Map<KeyWindow, Emission> latest =
            engine.latestSnapshots();
        Map<KeyWindow, Long> actual = latest.entrySet().stream()
            .collect(Collectors.toMap(
                Map.Entry::getKey,
                entry -> entry.getValue().amountSum()
            ));

        long finalTotal = latest.values().stream()
            .map(Emission::amountSum)
            .reduce(0L, Math::addExact);

        long onTimeOutputCount = engine.outputHistory().stream()
            .filter(o -> o.kind().equals("ON_TIME"))
            .count();
        long finalOutputCount = engine.outputHistory().stream()
            .filter(o -> o.kind().equals("FINAL"))
            .count();
        long lateOutputCount = engine.outputHistory().stream()
            .filter(o -> o.kind().equals("LATE_UPSERT"))
            .count();

        if (engine.received != 9L
            || engine.accepted != 5L
            || engine.duplicate != 1L
            || engine.conflict != 1L
            || engine.tooLate != 2L
            || engine.invalid != 0L
            || engine.received
                != engine.accepted + engine.duplicate
                    + engine.conflict + engine.tooLate
                    + engine.invalid
            || engine.onTimeEmissions != 3L
            || engine.finalEmissions != 3L
            || engine.lateUpserts != 1L
            || engine.cleanedWindows != 3L
            || engine.activeStateCount() != 0
            || !actual.equals(expected)
            || !latest.values().stream()
                .allMatch(o -> o.kind().equals("FINAL"))
            || onTimeOutputCount != 3L
            || finalOutputCount != 3L
            || lateOutputCount != 1L
            || finalTotal != 240L) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
                + " conflict=%d tooLate=%d invalid=%d%n",
            engine.received, engine.accepted,
            engine.duplicate, engine.conflict,
            engine.tooLate, engine.invalid);
        System.out.printf(Locale.ROOT,
            "onTimeEmissions=%d lateUpserts=%d"
                + " finalEmissions=%d cleanedWindows=%d%n",
            engine.onTimeEmissions, engine.lateUpserts,
            engine.finalEmissions, engine.cleanedWindows);
        System.out.println(
            "activeWindowStates=" + engine.activeStateCount());
        System.out.println("finalTotal=" + finalTotal);
        System.out.println("readback=PASS");
    }
}
~~~

Chạy trong thư mục có JDK 17:

~~~bash
javac WindowStateRetentionDemo.java
java WindowStateRetentionDemo
~~~

### 9.2. Các dòng đầu ra quan trọng

Để dễ theo dõi, dưới đây là **những dòng đầu ra tiêu biểu**, theo thứ tự xảy ra trong chương trình; còn các dòng `receive` và `watermark` trung gian vẫn được chương trình in:

~~~text
emit=ON_TIME window=2026-11-01T10:00:00Z key=A version=1 count=2 amount=130
emit=ON_TIME window=2026-11-01T10:00:00Z key=B version=1 count=1 amount=50
emit=LATE_UPSERT window=2026-11-01T10:00:00Z key=A version=2 count=3 amount=150
emit=FINAL window=2026-11-01T10:00:00Z key=A version=3 count=3 amount=150
emit=FINAL window=2026-11-01T10:00:00Z key=B version=2 count=1 amount=50
cleanup window=2026-11-01T10:00:00Z key=A
cleanup window=2026-11-01T10:00:00Z key=B
emit=ON_TIME window=2026-11-01T10:05:00Z key=A version=1 count=1 amount=40
emit=FINAL window=2026-11-01T10:05:00Z key=A version=2 count=1 amount=40
cleanup window=2026-11-01T10:05:00Z key=A
received=9 accepted=5 duplicate=1 conflict=1 tooLate=2 invalid=0
onTimeEmissions=3 lateUpserts=1 finalEmissions=3 cleanedWindows=3
activeWindowStates=0
finalTotal=240
readback=PASS
~~~

### 9.3. Tại sao E-06 và replay E-01 không mở lại state?

Ở thời điểm E-06 được nhận, watermark đã là **10:07**, bằng ngưỡng \(E+L\) của W0. Chương trình kiểm tra:

~~~java
if (!watermark.isBefore(window.finalAt())) {
    return "TOO_LATE";
}
~~~

**Trước khi** gọi `states.computeIfAbsent(...)`. Vì vậy, không có state mới bị tạo khi window đã final; sau cleanup thì điều kiện vẫn đúng.

Đây là **rào chắn logic** bảo vệ ngữ nghĩa, độc lập với việc vật lý của state W0 còn trong RAM hay đã được xóa.

### 9.4. Vì sao `latestSnapshots` sống lâu hơn window state?

Trong demo, `latest` mô phỏng **bản kết quả đã công bố ở sink**, còn `states` là **working state** của processor. Sau cleanup, `states` rỗng nhưng `latest` vẫn giữ 3 kết quả FINAL để kiểm chứng.

Ở production, bộ lưu kết quả sẽ có **chính sách retention và chi phí tài nguyên riêng**; không nên dùng chính `Map` trong RAM của demo làm hệ lưu báo cáo bền vững.

### 9.5. Giới hạn và điểm cần nâng cấp

- `Engine.advanceWatermark` nhận watermark **được cung cấp thủ công**; không tự tính từ partition hoặc đồng hồ.
- `TreeMap` chứa state trong RAM; `latest` và `history` cũng nằm trong RAM, không có transaction hay checkpoint qua crash.
- Trình tự `emit → update map → cleanup` không phải một atomic transaction với sink thực tế.
- Logic late event sau on-time dùng **versioned upsert**; sink thật phải triển khai kiểm tra version hoặc idempotency.
- Nếu một key **lần đầu xuất hiện sau on-time nhưng trước final**, code phát `LATE_UPSERT` phiên bản 1. Đây là **lần công bố đầu của key đó**, không phải yêu cầu sink phải có bản on-time trước.
- `seen` dedup theo `(key,window)` và chỉ tồn tại đến cleanup; production có thể cần dedup horizon dài hơn/namespace toàn cục.
- Với `EVENT_TIME` quá xa miền hỗ trợ, các phép cộng `Instant.plus(...)` có thể ném lỗi; dữ liệu thật nên kiểm tra miền timestamp trong validation.
- State sau cleanup không hỗ trợ tự sửa lịch sử; muốn backfill phải có nguồn chuẩn và giao thức snapshot/revision khác.
- Không có sliding/session windows hoặc join state trong chương trình; chúng được phân tích riêng ở các phần sau.

## 10. Sliding windows, session windows và timer cleanup

### 10.1. Sliding window: một sự kiện có thể thuộc nhiều window

Ví dụ cửa sổ dài **10 phút**, trượt mỗi **2 phút**. Một sự kiện có thể đóng góp vào **5 cửa sổ** (ở vị trí bên trong một khoảng điển hình). State có thể tăng đáng kể so với tumbling.

Với sliding windows, cần:

- Tính đúng tập cửa sổ mà sự kiện thuộc về.
- Tạo timer/cleanup **cho từng cửa sổ**, hoặc dùng cấu trúc pane/aggregation tối ưu nhưng tương đương ngữ nghĩa.
- Nếu một late event còn thuộc 3 window chưa final nhưng 2 window đã final, xử lý theo late policy cho **từng window**, không chỉ một quyết định chung.
- Đối soát rằng một sự kiện đóng góp vào nhiều window là **đúng định nghĩa**, không phải duplicate trong cùng window.

### 10.2. Session window: cuối cửa sổ có thể thay đổi

Với session gap 10 phút:

~~~text
Event A lúc 10:00
Event B lúc 10:05
Event C lúc 10:20
~~~

Có thể có session thứ nhất chứa A/B và session thứ hai chứa C, tùy định nghĩa gap và tính inclusive/exclusive của engine.

Nhưng nếu một late event xuất hiện lúc **10:13**, khoảng cách giữa B và late event là 8 phút, giữa late event và C là 7 phút; nó có thể **nối hai session** thành một.

Vì vậy, với session window:

- `windowEnd` có thể thay đổi khi event mới xuất hiện.
- Cleanup timer cũ có thể cần hủy/ghi đè sau khi session merge.
- Aggregate hai session cần gộp theo phép toán tương thích.
- Các bản kết quả đã phát có thể phải **retract** trước khi công bố session hợp nhất.

**Không áp dụng một timer cố định theo end ban đầu** cho session có thể mở rộng hoặc hợp nhất.

### 10.3. Timer trùng và callback sau recovery

Một số framework có thể tái đăng ký hoặc khôi phục timer cùng state sau checkpoint. Thiết kế nên làm callback **idempotent theo phiên bản/mốc**:

- Nếu `ON_TIME` đã phát cho version 1, không phát lần nữa như một delta mới.
- Nếu `FINAL` đã commit, callback lặp không được xóa nhầm một state vừa tái khởi tạo thuộc epoch khác.
- Nếu timer cleanup chạy sau khi window đã được chuyển giao partition, owner cũ phải bị **fence** hoặc không còn quyền ghi.

Timer nên mang khóa đầy đủ `(key,window,run/epoch)` hoặc thông tin tương đương tùy framework; tránh dùng chỉ `key` rồi dọn nhầm window mới.

## 11. Window state sau final trong hệ thống phân tán

### 11.1. Mỗi partition có tiến độ event time riêng

Một nguồn có 3 partition:

~~~text
P0 watermark = 10:10
P1 watermark = 10:08
P2 watermark = 10:02  (đang chậm)
~~~

Watermark hợp nhất của một operator nhiều input có thể bị ràng buộc bởi **partition chậm nhất**, tùy ngữ nghĩa engine. Nếu dùng mốc 10:10 của P0 để dọn mọi state, có nguy cơ bỏ dữ liệu từ P2 còn ở 10:02.

**Không lấy watermark lớn nhất của các partition làm tiến độ hợp nhất** khi engine không cam kết điều đó. Cần hiểu:

- Watermark được sinh ở đâu và truyền thế nào?
- Partition idle có được phát hiện/loại khỏi phép tính hợp nhất tạm thời không?
- Nếu partition quay lại, late-event policy xử lý dữ liệu cũ thế nào?
- Có transaction/cross-partition barrier nào cần chờ không?

### 11.2. State owner và rescaling

Khi tăng số worker, một `(key,window)` có thể chuyển owner. State migration phải bảo toàn:

1. Accumulator và phiên bản output đã phát.
2. Dedup history cần thiết.
3. Dấu `ON_TIME`/`FINAL` và timer cleanup.
4. Nguồn offset/checkpoint tương ứng.
5. Fencing để worker cũ không còn quyền cập nhật sau khi chuyển giao.

Nếu chỉ chuyển `sum` mà quên `finalized` hoặc `outputVersion`, owner mới có thể phát bản snapshot sai hoặc mở lại window đã chốt.

### 11.3. Checkpoint phải nhất quán với việc thu gom

Kịch bản rủi ro:

~~~text
10:07  Emit FINAL W0=150 ra sink thành công
10:08  Xóa W0 state khỏi RAM
10:08  Crash trước checkpoint state/output liên quan
Restart: khôi phục snapshot cũ, phát lại sự kiện hoặc timer
~~~

Nếu sink đã append FINAL mà processor phát lại nó, downstream có thể tính trùng. Một thiết kế đúng cần **transactional sink hoặc idempotent upsert** cùng source progress/state checkpoint phù hợp. Khi chưa bảo đảm, đừng đánh dấu xóa state đã được checkpoint bền vững chỉ dựa vào thao tác `Map.remove()`.

## 12. Batch, micro-batch và streaming khác nhau ở đâu?

| Khía cạnh | Batch hữu hạn | Micro-batch | Streaming liên tục |
| --- | --- | --- | --- |
| **Phạm vi input** | Snapshot/range đã đóng | Các đoạn offset/epoch | Luồng chưa biết điểm cuối |
| **Cửa sổ** | Có thể tính lại từ toàn batch | Phải giữ window giữa các batch | Keyed window state lâu dài |
| **Kết thúc** | Khi đủ toàn bộ input + đối soát | Khi micro-batch commit | Theo window/watermark và contract |
| **Dữ liệu đến muộn** | Rerun/backfill batch | Có thể cập nhật window cũ ở batch kế tiếp | Late updates/retractions |
| **Retention** | Có thể giải phóng sau khi job commit | Xóa state ở mốc watermark/checkpoint an toàn | TTL/timers/state backend |
| **Recovery** | Restart/rerun job | Replay micro-batch và state | Checkpoint + replay source |
| **Backpressure** | Chunk size, I/O và staging quota | Batch size/frequency | Bounded queues và state budget |

### 12.1. Batch một lần có cần allowed lateness không?

Nếu batch đọc **một snapshot bất biến, đã đủ mọi dữ liệu thuộc kỳ**, không cần chờ late event trong chính lần tính đó; nó có thể tạo báo cáo cuối rồi giải phóng state sau khi commit.

Tuy nhiên, nếu nguồn có thể bổ sung dữ liệu lịch sử trong các batch sau, nghiệp vụ vẫn cần **cơ chế backfill/revision**. Không nhầm “đã xử lý hết file snapshot” với “sẽ không bao giờ có dữ liệu lịch sử mới”.

### 12.2. Micro-batch: giữ state xuyên nhiều lần chạy

Ví dụ W0 có sự kiện trong micro-batch #10, on-time trong #11 và late update trong #12. Nếu xóa window state sau #11 vì “lô #11 đã xong”, #12 không thể cập nhật tổng.

Micro-batch cần:

- State backend tồn tại giữa những lô.
- Offset/epoch checkpoint nhất quán với state.
- Watermark, lateness và retention theo **toàn luồng**, không theo tuổi riêng của một micro-batch.
- Sink upsert/transaction để retry một batch không nhân đôi các snapshot/delta.

### 12.3. Streaming: cleanup là điều kiện để chạy lâu dài

Với luồng vô hạn, số window cũ tăng liên tục nếu không có cleanup. Do đó state lifecycle là **phần của thuật toán**, không chỉ một mẹo tối ưu bộ nhớ.

Nhưng giảm lateness từ 2 phút xuống 10 giây để giảm state sẽ làm thay đổi tập sự kiện được chấp nhận. Đây là **thay đổi contract đầu ra**, không chỉ thay đổi cấu hình GC.

## 13. Chọn allowed lateness và retention bằng dữ liệu vận hành

### 13.1. Đo độ trễ theo event time

Một đại lượng quan sát hữu ích:

\[
deliveryLag = processingReceivedAt - eventTime
\]

Đại lượng này **không luôn không âm** nếu đồng hồ producer lệch hoặc eventTime biểu diễn một mốc tương lai; phải xác minh semantics và đồng bộ đồng hồ trước khi dùng.

Thay vì tùy chọn “2 phút có vẻ đủ”, hãy phân tích:

- Phân bố lag p50/p90/p99/p99.9 và đuôi dài theo nguồn.
- Thời gian mạng lỗi, restart/replay và backfill theo chu kỳ.
- Partition chậm/idle, watermark policy và skew.
- Tác động nghiệp vụ khi một event bị xếp `TOO_LATE`.
- Số key/window, kích thước state, checkpoint và SLO độ trễ báo cáo.

### 13.2. Lựa chọn có đánh đổi

| Quyết định | Lợi ích | Cái giá |
| --- | --- | --- |
| **L nhỏ** | Chốt nhanh, giữ ít state hơn | Nhiều late rejection/recompute hơn |
| **L lớn** | Nhận được nhiều late events | State lâu hơn, final chậm, nhiều revisions |
| **H=0** | Xóa sớm sau final | Ít khả năng truy vấn/debug state trong processor |
| **H lớn** | Có thời gian đối chiếu/troubleshoot | Tăng live set/checkpoint/storage |
| **Side-output + backfill** | Có thể giảm state online nhưng vẫn có đường sửa lịch sử | Hạ tầng vận hành và versioning phức tạp |
| **Giữ dedup lâu hơn window** | Giảm nguy cơ replay tính trùng qua horizon dài | Tốn state và cần retention quản trị |

Không thể chọn tối ưu chỉ theo lượng RAM. Cần định nghĩa **sai lệch chấp nhận được**, mục tiêu thời gian có final, chi phí vận hành và bằng chứng chất lượng dữ liệu.

### 13.3. Nhiều tầng thời hạn

Một chính sách production có thể gồm:

~~~text
window D              = 5 phút
allowed lateness L    = 2 phút event time
post-final hold H     = 1 phút event time
dedup horizon         = 24 giờ hoặc theo source replay policy
quarantine retention  = 30 ngày theo quản trị dữ liệu
report retention      = 1 năm theo quy định nghiệp vụ
~~~

Các giá trị ngoài D/L/H ở đây là **ví dụ minh họa**, không phải lời khuyên mặc định. Mỗi tầng cần owner, cách đo mốc và hậu quả khi hết hạn.

## 14. Kiểm thử các mốc biên

### 14.1. Bảng kiểm thử time semantics

| Tình huống | Kỳ vọng theo hợp đồng bài |
| --- | --- |
| Event tại `10:04:59.999` | Thuộc W0 `[10:00,10:05)` |
| Event tại `10:05:00.000` | Thuộc W1 `[10:05,10:10)` |
| `W=10:04:59.999` | W0 chưa phát on-time |
| `W=10:05:00.000` | W0 phát `ON_TIME` cho key có state |
| Event W0 đến khi `W=10:06:59.999` | Vẫn có thể cập nhật/revision |
| Event W0 đến khi `W=10:07:00.000` | `TOO_LATE`, không thay W0 |
| `W=10:07:00.000` | W0 phát `FINAL`, state vẫn được giữ H |
| `W=10:07:59.999` | W0 chưa đạt cleanup |
| `W=10:08:00.000` | W0 đủ điều kiện cleanup |
| Event W0 đến sau khi cleanup | Không mở state mới; late policy |
| Watermark nhảy thẳng từ 10:04 đến 10:09 | Xử lý các mốc logic cần thiết, bảo đảm output/commit trước cleanup |
| Watermark giảm từ 10:07 về 10:06 | Từ chối trong mô phỏng hoặc theo cơ chế engine, không đảo final |
| Sink lỗi khi emit FINAL | Không ghi job/window thành công rồi xóa state không thể phục hồi |
| Crash giữa emit và checkpoint | Replay an toàn với idempotent sink/state recovery |
| Key mới có event W0 sau on-time nhưng trước final | `LATE_UPSERT` tạo snapshot key có version |
| Duplicate trong window còn state | Không tăng count/sum |
| Same-ID conflict trong window | Báo conflict, không tự ghi đè |
| Replay sau dedup TTL nhưng trong horizon còn nhận event | Phải có cơ chế chống trùng khác hoặc chấp nhận thay đổi hợp đồng |
| Event thuộc sliding windows nhiều mốc | Xử lý lateness từng window |
| Session late event nối hai session | Merge và retraction, không cleanup theo timer cũ |
| Partition watermark đứng | Theo dõi state tăng và backpressure/idle policy |

### 14.2. Những bất biến cần đối soát

Với mỗi keyed window hợp lệ:

\[
aggregate_{k,w}=
\sum_{\substack{e\in accepted\\key(e)=k\\window(e)=w}}
amount(e)
\]

và:

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}+
N_{\mathrm{tooLate}}+
N_{\mathrm{invalid}}
\]

Sau cleanup, **đối soát trên output FINAL/snapshot đã lưu** hoặc nguồn canonical, không chỉ trên state đang sống (vì state đã được chủ động xóa).

### 14.3. Property testing

Để tăng độ tin cậy:

1. Tạo một tập event với event ID và event time xác định.
2. Tính **oracle** tổng theo window từ subset được hợp đồng chấp nhận.
3. Xáo arrival order trong phạm vi watermark/lateness cho phép.
4. Thêm duplicate/conflict; kiểm tra không thay state hợp lệ.
5. Cho watermark tiến qua các biên, kể cả bước nhảy lớn.
6. So `FINAL` theo `(key,window)` và version với oracle.
7. Kiểm tra state cũ không được tạo lại sau cleanup.
8. Mô phỏng crash ngay trước/sau emit FINAL hoặc cleanup; xác minh recovery.

**Đừng chỉ kiểm tra tổng cuối bằng một con số.** Hai window có thể sai bù trừ nhau. Phải so theo **key + window + version**, cùng các count lỗi và phạm vi đầu vào.

## 15. Giám sát và cảnh báo vòng đời state

| Chỉ số | Ý nghĩa |
| --- | --- |
| `active_keyed_windows` | Số `(key,window)` đang có state |
| `state_bytes`, `state_backend_disk_bytes` | Kích thước state RAM/đĩa |
| `dedup_entries`, `dedup_state_bytes` | Chi phí chống replay |
| `open_windows`, `final_retained_windows` | Phân biệt state còn sửa với state chỉ giữ thêm H |
| `watermark_lag`, `idle_partitions` | Vì sao cleanup chưa tiến |
| `on_time_emissions`, `late_upserts`, `final_emissions` | Số lần công bố/đổi phiên bản |
| `too_late_count`, `late_event_age_p95` | Phần dữ liệu vượt lateness |
| `cleanup_due_count`, `cleanup_completed_count` | Có chậm dọn state vật lý không |
| `cleanup_delay_seconds` | Trễ từ lúc đủ điều kiện đến lúc giải phóng |
| `checkpoint_age`, `checkpoint_duration` | State có được lưu và khôi phục kịp không |
| `sink_revision_conflicts`, `publish_failures` | Rủi ro output sai/không đồng bộ |
| `consumer_lag`, `backpressure_events`, `queue_depth` | Tải đầu vào so với khả năng xử lý |
| `memory_budget_exceeded_count` | Có vượt ngân sách state không |
| `reconciliation_mismatch_count` | Aggregate final lệch nguồn/oracle |

### 15.1. Alert đúng lý do

`active_keyed_windows` tăng có thể do:

- **Nhiều khóa mới hợp lệ:** tăng quy mô nghiệp vụ.
- **Watermark đứng:** timer cleanup chưa chạy.
- **L/H tăng:** chính sách giữ state lâu hơn.
- **Cleanup lỗi:** state đã đủ điều kiện nhưng chưa được xóa.
- **Dedup/reference state giữ quá lâu:** không phải vấn đề của accumulator.

Các nguyên nhân cần hành động khác nhau. Không tự đặt cron xóa state cũ theo processing time khi chưa chứng minh điều kiện final.

### 15.2. Data quality sau khi chốt

Nếu `too_late_count` tăng đột biến sau đổi watermark policy, phải xem:

- Có nguồn bị lag/replay không?
- Watermark có tiến quá nhanh do cấu hình idle partition không?
- Event timestamp có sai múi giờ hoặc đơn vị epoch không?
- Có nguồn bổ sung lịch sử mà pipeline chưa có cơ chế backfill không?

Sự kiện bị đánh `TOO_LATE` có thể là **tín hiệu pipeline/nguồn có vấn đề**, không đơn giản là “dữ liệu xấu” của người tạo event.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng |
| --- | --- |
| “Đúng 10:05 theo đồng hồ tường thì cửa sổ event time 10:00–10:05 đã đủ.” | Phải xét watermark và hợp đồng nguồn. |
| “Window end là lúc được xóa ngay state.” | Có thể cần allowed lateness và retention/commit. |
| “ON_TIME là kết quả bất biến.” | Có thể có late update/revision trước final. |
| “FINAL chứng minh tuyệt đối không còn sự kiện cũ.” | FINAL là chốt theo policy, late ngoài horizon vẫn có thể tới. |
| “Allowed lateness và TTL là một tham số.” | Lateness quyết định khả năng nhận sửa, TTL quyết định lưu/thu gom state. |
| “Giữ state sau final nghĩa là late event vẫn được cộng.” | Không theo hợp đồng bài; retained state có thể chỉ để query/debug. |
| “Xóa vật lý xảy ra chính xác khi đến TTL.” | Backend có thể lazy cleanup/compaction. |
| “Giảm RAM bằng cách xóa sớm hơn là tối ưu thuần túy.” | Có thể làm thay đổi tính đầy đủ và chất lượng kết quả. |
| “Sau cleanup cứ gặp event cũ thì tạo accumulator mới.” | Có thể làm hỏng kết quả đã chốt; cần late policy. |
| “Dedup state luôn xóa cùng window.” | Chỉ đúng khi replay horizon/contract cho phép. |
| “Sink giữ report 1 năm nên processor phải giữ state 1 năm.” | Hai retention khác nhau, quản lý độc lập. |
| “Watermark là global offset của broker.” | Watermark là tiến độ event time, offset là vị trí log. |
| “Lấy watermark lớn nhất trong ba partition để cleanup nhanh.” | Có nguy cơ xóa trước khi partition chậm cung cấp dữ liệu. |
| “Một event sliding chỉ thuộc một cửa sổ.” | Có thể thuộc nhiều cửa sổ và cần cập nhật từng state. |
| “Session cleanup timer luôn bất biến.” | Late events có thể làm session mở rộng/hợp nhất. |
| “Ghi FINAL xong rồi xóa RAM là exactly-once.” | Phải phối hợp sink idempotency/transaction và checkpoint/offset. |
| “Một con số tổng đúng chứng minh mọi cửa sổ đúng.” | Các window có thể sai bù trừ; cần đối soát theo `(key,window)`. |

## 17. Tự kiểm tra

### Câu hỏi

1. Phân biệt window end, watermark, allowed lateness, finalization, TTL và cleanup.
2. Với W0 `[10:00,10:05)`, L=2 phút, H=1 phút, hãy ghi chính xác ba mốc ON_TIME, FINAL và CLEANUP.
3. Khi watermark bằng **10:06:59.999**, một event W0 mới được nhận có được cộng không? Khi watermark bằng **10:07:00** thì sao?
4. Vì sao watermark đạt end của window không chứng minh mọi sự kiện đã tới?
5. `state.ttl = 5 phút` tính từ lần cập nhật đầu có luôn phù hợp cửa sổ 5 phút cho phép late 2 phút không?
6. W0 đã ON_TIME là 130, rồi nhận thêm amount 20 hợp lệ. Snapshot cập nhật nên là bao nhiêu? Downstream có được cộng 130 với 150 không?
7. W0 đã FINAL rồi cleanup. Một replay E-01 tới với event time 10:01. Điều gì phải xảy ra để không tạo tổng sai?
8. Vì sao có thể xóa window accumulator nhưng vẫn giữ dedup history hoặc sink report lâu hơn?
9. Tại sao một late event có thể tác động nhiều sliding windows với trạng thái final khác nhau?
10. Một session có event A lúc 10:05 và C lúc 10:20, late event B lúc 10:13. Với session gap 10 phút, rủi ro là gì?
11. Nếu watermark của P0=10:10, P1=10:08, P2=10:02, có được dùng 10:10 để xóa mọi window state không?
12. Nếu state đã phát FINAL nhưng crash trước checkpoint, những gì có thể xảy ra khi replay? Cần cơ chế nào để tránh tác động trùng?
13. Vì sao mô hình \(K\times\lceil(D+L+H)/D\rceil\times B\) không phải hard bound bộ nhớ cho mọi trường hợp?
14. Với ví dụ 9 lần nhận, có bao nhiêu accepted, duplicate, conflict, too-late và kết quả cuối của 3 keyed windows?
15. Vì sao `activeWindowStates=0` sau cleanup không đồng nghĩa kết quả báo cáo đã bị xóa?
16. Nếu hệ thống muốn báo cáo chính xác tuyệt đối nhưng vẫn chốt nhanh, có phương án gì ngoài việc giữ mọi window trong RAM mãi mãi?
17. Một nguồn dùng epoch seconds nhưng parser hiểu là milliseconds. Lỗi đó có thể ảnh hưởng window lifecycle ra sao?
18. Khi đổi `allowedLateness` từ 2 phút xuống 10 giây, đây là tối ưu tài nguyên hay thay đổi hợp đồng kết quả?

### Gợi ý trả lời

1. `end` là biên window; watermark là tiến độ event time; lateness cho biết window còn nhận sửa tới khi nào; final là mốc chốt logic; TTL/retention nói về giữ state; cleanup là thu gom vật lý.
2. **ON_TIME 10:05, FINAL 10:07, CLEANUP 10:08** theo watermark.
3. **Có** khi W còn nhỏ hơn 10:07 và event hợp lệ; **không** khi W đúng 10:07 theo hợp đồng biên này.
4. Vì nguồn có thể chậm, mạng lỗi, replay/backfill và watermark mang bảo đảm theo policy chứ không phải chứng minh toán học mọi event cũ biến mất.
5. **Không.** TTL tính từ lần cập nhật có thể hết trước final, làm mất state còn cần nhận sửa.
6. **150**; hai số 130 và 150 là **hai snapshot cùng khóa**, phải upsert theo version, không cộng thành 280.
7. Không mở lại accumulator. Áp dụng `TOO_LATE`/side-output/backfill theo chính sách, giữ dedup/lineage phù hợp nếu cho phép sửa lịch sử.
8. Vì bản ghi/ID có thể còn replay và báo cáo có thời gian lưu/query/kiểm toán riêng, không phụ thuộc accumulator online.
9. Một event có thể thuộc nhiều sliding windows; từng window có mốc end/final riêng nên cần xử lý lateness riêng.
10. Late B có thể **nối hai session**; phải merge state, điều chỉnh output và hủy/đổi timer cleanup cũ.
11. **Không tự động.** Phải theo ngữ nghĩa watermark hợp nhất/idle policy của engine; partition chậm có thể còn sự kiện cũ.
12. Replay có thể phát lại FINAL hoặc cộng delta hai lần. Cần checkpoint state/offset và sink có transaction/idempotency/versioned upsert.
13. Vì bỏ qua dedup, join, backend/GC overhead, sliding/session, watermark đứng, future timestamps, partition skew và checkpoint copies.
14. **5 accepted, 1 duplicate, 1 conflict, 2 too-late**; FINAL W0/A=**150**, W0/B=**50**, W1/A=**40**, tổng=**240**.
15. Processor đã giải phóng **working state**, còn sink/report storage có lifecycle riêng và có thể giữ các bản FINAL đã publish.
16. Dùng side-output + backfill từ nguồn chuẩn, lưu trữ kết quả versioned, state backend ngoài RAM và chính sách correction được quy định.
17. Event có thể bị gán nhầm vào cửa sổ sai hàng chục năm, khiến timer/late policy và cleanup sai hoàn toàn; phải kiểm tra đơn vị trước window assignment.
18. **Cả hai**, nhưng quan trọng là **thay đổi ngữ nghĩa tập sự kiện được chấp nhận**, cần đánh giá/chấp thuận nghiệp vụ và đo late rejection.

## Ghi nhớ

- **Window end, on-time, final và cleanup là những mốc khác nhau.** Một window có thể đã phát kết quả nhưng vẫn cần giữ state cho late update.
- **Allowed lateness quyết định khi còn được sửa kết quả**; post-final retention quyết định giữ state thêm bao lâu, **không tự kéo dài thời gian nhận late event**.
- **Cleanup là cả một quyết định logic lẫn hoạt động vật lý**; backend có thể thu gom lười, nhưng không được mở lại cửa sổ đã chốt chỉ vì state đã bị xóa.
- **Dedup, join, accumulator và sink result có vòng đời khác nhau**; không dùng một TTL cho tất cả khi phạm vi replay/correction khác nhau.
- **Watermark đứng, partition chậm và sliding/session windows** có thể làm state tăng vượt ước lượng đơn giản; cần memory budget, backpressure, checkpoint và giám sát.
- **Snapshot phiên bản cao thay thế snapshot cũ** khi phát revision/final. Retry/correction cần idempotency, không cộng nhiều bản công bố của cùng window.
- Trong **batch, micro-batch, streaming và xử lý phân tán**, không công bố `FINAL` hoặc dọn state cho đến khi **tính đầy đủ theo hợp đồng, state/checkpoint và sink** được xử lý nhất quán.

Trong **DATA_PROCESSING**, giới hạn lưu state sau khi cửa sổ kết thúc là một phần của **hợp đồng tính đúng dữ liệu**, không chỉ là nút điều chỉnh RAM. Hãy xác định rõ **khi nào còn nhận sự kiện, khi nào ngừng sửa kết quả, khi nào được xóa state và cách phục hồi nếu dữ liệu đến sau mốc ấy** trước khi triển khai pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp.
