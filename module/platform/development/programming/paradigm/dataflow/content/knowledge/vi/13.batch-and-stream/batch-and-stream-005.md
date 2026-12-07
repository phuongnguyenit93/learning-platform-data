# Toán tử chặn toàn bộ dữ liệu và toán tử có thể phát sớm

Trong lập trình **batch**, một tác vụ thường nhận một tập dữ liệu hữu hạn, xử lý tập đó rồi trả kết quả. Trong **stream processing**, dữ liệu đến theo thời gian và pipeline cố gắng xử lý từng phần tử hoặc từng nhóm nhỏ ngay khi đủ điều kiện. Sự khác biệt này thể hiện rất rõ ở các toán tử: có toán tử có thể phát kết quả ngay khi nhận một token, nhưng cũng có toán tử phải đợi thêm dữ liệu, thậm chí đợi **toàn bộ input kết thúc** mới có thể phát kết quả đầu tiên.

Ví dụ, `map(x -> x * 2)` có thể biến đổi từng phần tử độc lập; khi nhận `3`, nó có thể phát `6` ngay. Ngược lại, `sorted()` không thể chắc chắn phần tử nhỏ nhất khi chưa biết những phần tử còn lại có thể đến sau hay không. `count()` cũng không thể công bố tổng cuối cùng trước khi biết nguồn đã kết thúc. Các toán tử kiểu này tạo ra một **barrier** trong pipeline: dữ liệu upstream có thể đã đến nhưng downstream chưa nhận được kết quả hoàn chỉnh.

Bài này thuộc chương **Lô và luồng** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ phân biệt toán tử phát sớm, toán tử chờ đủ dữ liệu và toán tử chờ toàn bộ input; tìm hiểu cửa sổ thời gian, watermark, join, memory, latency và backpressure; sau đó liên hệ với Java Stream, `CompletableFuture` và Reactive Streams.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại toán tử theo thời điểm chúng có thể phát kết quả đầu tiên và kết quả cuối cùng.
2. Giải thích vì sao `map`, `filter`, `flatMap` thường phát sớm, còn `sort`, `count` và global aggregation cần biết thêm dữ liệu.
3. Phân biệt **streaming**, **blocking**, **stateful**, **terminal** và **short-circuiting** operations.
4. Dùng window và watermark để biến một bài toán trên luồng vô hạn thành các phạm vi hữu hạn có thể chốt kết quả.
5. Ước lượng chi phí buffer, latency và tác động của backpressure khi đặt một barrier vào graph.
6. Chọn API phù hợp với dữ liệu hữu hạn hoặc liên tục và hiểu giới hạn của từng abstraction.

## 1. Thời điểm phát kết quả là một thuộc tính của toán tử

Xét một pipeline đơn giản:

```mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> M["map"]
    M --> F["filter"]
    F --> O["Sink"]
```

Khi nguồn phát một token `x`, `map` có thể tính `f(x)` và chuyển ngay sang `filter`; nếu điều kiện đúng, `filter` có thể phát token đó tới sink. Hai toán tử này không cần biết nguồn còn bao nhiêu phần tử. Chúng có thể làm việc theo **prefix**: mỗi phần dữ liệu đã nhận đủ để quyết định đầu ra của phần đó.

Ngược lại, nếu đặt `sort` giữa `filter` và sink:

```mermaid
flowchart LR
    S["Nguồn"] --> M["map / filter"]
    M --> B["Sort: buffer input"]
    B -.->|"Chờ end-of-stream"| E["Đầu vào đã kết thúc"]
    E --> O["Phát thứ tự đã sắp xếp"]
```

`sort` có thể nhận và lưu token liên tục, nhưng chưa phát được phần tử đầu tiên của kết quả sắp xếp toàn cục cho đến khi biết phạm vi input đã đóng. Vì vậy, cần xem riêng hai câu hỏi:

- **First-result latency:** mất bao lâu từ khi có dữ liệu đầu vào đến khi downstream nhận được kết quả đầu tiên?
- **Completion latency:** mất bao lâu để biết và phát xong toàn bộ kết quả của phạm vi xử lý?

Một toán tử có thể phát sớm nhưng vẫn cần chờ EOS để biết stream đã hoàn tất. `map` là ví dụ: nó phát từng phần tử sớm, nhưng chỉ biết pipeline hoàn thành khi nguồn hoàn tất và mọi tác vụ đang xử lý đã xong.

## 2. Phân loại các toán tử theo khả năng phát sớm

| Nhóm | Ví dụ | Có thể phát trước EOS? | Cần giữ trạng thái gì? |
| --- | --- | --- | --- |
| **Per-item streaming** | `map`, `filter`, `peek` | Có, sau khi xử lý từng token | Thường không cần giữ toàn bộ input; có thể có state nhỏ tùy operator. |
| **Expansion / flattening** | `flatMap`, `concatMap` | Có, khi inner stream phát dữ liệu | Theo dõi các inner stream và thứ tự/hoàn tất của chúng. |
| **Prefix / short-circuit** | `take(k)`, `limit(k)`, `findFirst` | Có; có thể kết thúc sớm | Đếm hoặc giữ ứng viên hiện tại. |
| **Incremental aggregation** | `sum`, `count`, `average` dạng accumulator | Có thể phát snapshot cập nhật; kết quả cuối cần EOS | Accumulator và trạng thái tổng hợp. |
| **Global blocking** | `sorted`, global `min/max` nếu cần kết quả cuối, `toList` | Thường không phát kết quả hoàn chỉnh trước EOS | Toàn bộ tập hoặc cấu trúc ứng viên đủ để chứng minh kết quả cuối. |
| **Global join/grouping** | Join hai tập hữu hạn, group-by toàn cục | Thường cần chờ một/both input đóng hoặc có ranh giới rõ | Hash table, state theo key và quy tắc đóng nhóm. |
| **Windowed stateful** | Window aggregate, window sort, window join | Có thể phát khi cửa sổ đủ điều kiện đóng | State trong từng cửa sổ, watermark và allowed lateness. |

Đây là phân loại theo ngữ nghĩa phổ biến; framework có thể cung cấp biến thể incremental, approximate hoặc materialized khác nhau. Cần kiểm tra hợp đồng cụ thể của operator, đặc biệt với thứ tự, buffering và tín hiệu hoàn tất.

### Streaming không đồng nghĩa stateless

`map` thường là stateless nếu kết quả chỉ phụ thuộc token hiện tại. `distinct`, `deduplicate`, `runningSum` hoặc `groupBy` có thể phát sớm nhưng vẫn phải giữ trạng thái. Một toán tử **stateful** không nhất thiết là blocking toàn bộ; nó có thể cập nhật state rồi phát kết quả theo từng token.

### Terminal không đồng nghĩa blocking

Trong Java Stream, `collect`, `count` hay `toList` là terminal operations vì chúng kích hoạt và kết thúc một lần duyệt pipeline. Một số terminal operation cần duyệt hết nguồn, nhưng `findFirst`, `anyMatch` hoặc `limit` có thể short-circuit. Ngược lại, `sorted()` là intermediate operation nhưng vẫn là stateful và cần buffer phạm vi đầu vào trước khi phát kết quả sắp xếp.

## 3. Các toán tử cần biết toàn bộ input

Một toán tử phải chờ toàn bộ input khi **không thể xác định kết quả đúng chỉ từ phần dữ liệu đã nhận**. Tín hiệu EOS hoặc một ranh giới tương đương cho biết tập dữ liệu đã hoàn chỉnh.

### Sort toàn cục

Với input `[8, 3, 9, 1, 5]`, sort tăng dần cần trả `[1, 3, 5, 8, 9]`. Khi mới nhận `8`, không thể phát `8` vì một giá trị nhỏ hơn có thể đến sau. Sort thường phải buffer toàn bộ phạm vi, rồi sắp xếp và phát kết quả.

Nếu có `n` phần tử, sort so sánh điển hình có thời gian `O(n log n)` và cần lưu dữ liệu hoặc tham chiếu tương ứng `O(n)` trong cách triển khai in-memory. Nếu dữ liệu vượt RAM, runtime có thể dùng external sort: sort các chunk rồi merge các run trên disk; khi đó bộ nhớ RAM giảm nhưng I/O và latency tăng.

`sorted().limit(k)` vẫn thường phải đọc toàn bộ input để xác định k phần tử nhỏ nhất. Nếu chỉ cần top-k, có thể giữ heap kích thước k trong lúc đọc: bộ nhớ `O(k)`, thời gian điển hình `O(n log k)`, nhưng vẫn phải đọc đến EOS để chắc chắn không có ứng viên tốt hơn.

### Count và aggregate toàn cục

`count()` không thể biết tổng cuối cùng trước EOS. Tuy vậy, nó có thể cập nhật accumulator sau mỗi token:

```text
input:        4, 7, 2, 9, EOS
runningCount: 1, 2, 3, 4
finalCount:   4 (chỉ chốt khi nhận EOS)
```

Tương tự, `sum` có thể duy trì tổng chạy (*running sum*) và phát snapshot cập nhật nếu giao thức yêu cầu. Nếu consumer cần một **kết quả cuối cùng chính xác**, phải biết input đã kết thúc. `average` cần giữ tối thiểu tổng và số lượng; không cần giữ mọi phần tử nếu chỉ cần average cuối.

### Min và max: state nhỏ, nhưng kết quả cuối vẫn cần EOS

Để tìm giá trị nhỏ nhất, có thể giữ ứng viên `currentMin` và cập nhật khi token mới nhỏ hơn. Bộ nhớ chỉ `O(1)` đối với một luồng scalar. Tuy nhiên, nếu phát `currentMin` như kết quả cuối trước EOS, một token nhỏ hơn có thể đến sau và làm kết quả trước đó không còn đúng. Có thể phát **provisional update** với ngữ nghĩa rõ, hoặc chờ EOS để phát kết quả final.

### Global group-by và join

Group-by toàn cục cần biết những record nào thuộc cùng một key. Một implementation có thể tạo group và cập nhật dần, nhưng để khẳng định group đã hoàn tất phải biết không còn record nào của key đó sẽ đến. Với nguồn hữu hạn, điều này thường gắn với EOS; với stream vô hạn, cần timeout, window, watermark hoặc chính sách state TTL.

Batch join hai tập hữu hạn thường phải giữ ít nhất một phía trong hash table hoặc sắp xếp hai phía để ghép. Một stream join không có ranh giới thời gian/key retention có thể phải giữ state vô hạn. Chọn join algorithm vì vậy ảnh hưởng trực tiếp đến memory và thời điểm phát kết quả.

| Toán tử | Có thể cập nhật nội bộ sớm? | Khi nào chốt kết quả hoàn chỉnh? |
| --- | --- | --- |
| `sort` | Có thể thu thập và tạo run trung gian | Khi phạm vi sort đã đóng (EOS/window close). |
| `count` / `sum` | Có, cập nhật accumulator mỗi token | Khi input kết thúc hoặc khi phát snapshot có phiên bản. |
| `min` / `max` | Có, cập nhật ứng viên hiện tại | Khi input kết thúc hoặc phạm vi được đóng. |
| `groupBy` | Có, tạo và cập nhật group | Khi key/window được xác định đã hoàn tất hoặc state hết hạn theo hợp đồng. |
| Batch join | Có, xây index/hash state | Khi có đủ thông tin từ các input theo semantics join. |

## 4. Toán tử có thể phát sớm theo từng token

### Map

`map(f)` nhận một token, áp dụng `f` và phát kết quả. Nếu `f` là phép tính đồng bộ hữu hạn và không cần dữ liệu khác, operator không phải chờ token tiếp theo.

```text
Input:  2  4  6  8
Map(x*2):
Output: 4  8 12 16
         ↑ mỗi token được phát sau khi xử lý xong
```

Map vẫn có thể tạo latency nếu hàm `f` chậm, gọi I/O blocking hoặc chờ dịch vụ ngoài. Streaming mô tả khả năng phát theo từng phần tử, không đảm bảo mỗi phần tử hoàn tất tức thì.

### Filter

`filter(predicate)` có thể quyết định ngay cho mỗi token: phát nếu predicate đúng, bỏ nếu sai. Không cần đợi toàn bộ nguồn. Tốc độ output có thể thấp hơn input vì một số token bị loại.

### FlatMap

`flatMap(f)` biến một token thành không, một hoặc nhiều token. Nó có thể phát các phần tử của inner stream khi chúng xuất hiện. Tuy nhiên, khi nhiều inner stream hoạt động đồng thời, cần xác định thứ tự merge, giới hạn số inner stream, prefetch và cách xử lý lỗi.

### Prefix và short-circuit

`take(k)`/`limit(k)` chỉ cần k phần tử đầu theo thứ tự được định nghĩa. Khi đã nhận đủ k, operator có thể hủy hoặc ngừng yêu cầu thêm dữ liệu upstream. `findFirst` có thể dừng sau khi tìm được phần tử đầu; `anyMatch` có thể dừng khi predicate đúng; `allMatch` có thể dừng ngay khi tìm thấy phần tử sai.

Nếu nguồn kết thúc trước khi đủ k phần tử, `limit(k)` trả số phần tử thực có. Short-circuit có hiệu quả khi upstream hỗ trợ cancellation/demand; nếu upstream đã tạo sẵn batch lớn hoặc có side effect không thể dừng, một phần công việc vẫn có thể đã xảy ra.

## 5. Batch, micro-batch và stream liên tục

Ba kiểu xử lý thường gặp:

| Kiểu | Đơn vị xử lý | Thời điểm phát kết quả | Đánh đổi |
| --- | --- | --- | --- |
| **Batch** | Tập dữ liệu hữu hạn | Sau khi một phần hoặc toàn bộ batch được xử lý | Throughput tốt, dễ sort/join toàn cục; latency thường cao hơn. |
| **Micro-batch** | Nhóm nhỏ theo thời gian hoặc số lượng | Khi batch nhỏ được chốt | Cân bằng overhead và latency; có độ trễ chờ gom batch. |
| **Continuous stream** | Token đến liên tục | Có thể phát sau từng token hoặc theo state/window | Latency thấp; cần quản lý state, backpressure, late event và memory. |

```mermaid
flowchart TD
    I["Input events"] --> B["Batch: chờ tập hữu hạn"]
    I --> M["Micro-batch: gom theo thời gian/số lượng"]
    I --> S["Stream: xử lý từng token"]
    B --> O1["Batch result"]
    M --> O2["Kết quả theo batch nhỏ"]
    S --> O3["Kết quả tăng dần"]
```

Batch không có nghĩa mọi toán tử đều phải đợi toàn bộ batch: một batch có thể được chia partition và xử lý song song. Stream cũng không có nghĩa không buffer: operator có state, reorder, window hoặc join có thể cần buffer đáng kể.

## 6. Window: tạo phạm vi hữu hạn trên stream vô hạn

Một stream có thể không bao giờ phát EOS. Nếu cần sort, aggregate hoặc join trên toàn bộ stream, kết quả cuối có thể không bao giờ xuất hiện. **Window** chia stream thành các phạm vi hữu hạn theo thời gian, số lượng phần tử hoặc một điều kiện phiên; khi window được đóng theo hợp đồng, toán tử có thể chốt kết quả của phạm vi đó.

| Loại window | Cách gom | Ví dụ |
| --- | --- | --- |
| **Tumbling** | Các cửa sổ liền nhau, không chồng lấn | Tổng doanh thu mỗi phút. |
| **Sliding** | Cửa sổ trượt, có thể chồng lấn | Trung bình 5 phút gần nhất, cập nhật mỗi phút. |
| **Session** | Gom theo khoảng hoạt động, đóng sau một thời gian không có sự kiện | Phiên truy cập kết thúc sau 30 phút không hoạt động. |
| **Count window** | Gom đủ N phần tử rồi đóng | Tính trung bình mỗi 100 mẫu. |

```mermaid
flowchart LR
    S["Unbounded event stream"] --> W["Assign window"]
    W --> B["Buffer per window"]
    T["Window close / trigger"] --> B
    B --> A["Aggregate / sort / join"]
    A --> O["Emit window result"]
```

Ví dụ tumbling window 1 phút có thể phát tổng hợp cho khoảng `[10:00, 10:01)` sau khi runtime quyết định cửa sổ đã đủ điều kiện đóng. Pipeline không cần đợi toàn bộ stream; nó chỉ cần đợi **phạm vi hiện tại** kết thúc.

### Event time và processing time

- **Event time:** thời điểm sự kiện thực sự xảy ra, được ghi trong payload hoặc metadata.
- **Processing time:** thời điểm hệ thống xử lý sự kiện.

Hai thời điểm có thể khác nhau vì mạng chậm, retry, queue hoặc clock skew. Nếu cửa sổ nghiệp vụ dựa trên lúc sự kiện xảy ra, nên dùng event time; nếu chỉ quan tâm thời điểm xử lý, processing time có thể đủ.

### Watermark và late events

Watermark biểu diễn tiến độ event time mà runtime dùng để suy luận rằng các sự kiện trước một mốc đã đến đủ theo chính sách của hệ thống. Watermark cho phép đóng window hoặc phát kết quả, nhưng không nhất thiết bảo đảm không còn late event. Cần quy định:

- **Allowed lateness:** chấp nhận sự kiện đến muộn trong bao lâu sau khi window được chốt lần đầu.
- **Late-event handling:** cập nhật kết quả, phát side output, lưu cách ly hoặc loại sự kiện quá muộn.
- **Early firing:** có phát kết quả tạm thời trước khi window đóng không; consumer phải hiểu kết quả có thể được cập nhật.
- **State retention:** giữ state của window đến thời điểm nào rồi mới giải phóng.

Windowed operator có thể phát sớm nhiều lần (early updates), phát một lần khi đóng, hoặc phát lại khi có late event. “Phát sớm” ở đây phụ thuộc trigger và semantics của framework; không có nghĩa kết quả đã final.

## 7. Join trên stream: phải biết khi nào kết quả đã đủ

Join hai luồng có thể phát kết quả sớm nếu một cặp record đã thỏa điều kiện ghép. Nhưng việc biết **không còn cặp nào khác có thể xuất hiện** là vấn đề khác.

Ví dụ stream `Orders` và `Payments` được ghép theo `orderId`. Khi nhận `Order(42)`, hệ thống có thể giữ nó chờ payment tương ứng. Khi `Payment(42)` đến, join có thể phát cặp ngay. Tuy nhiên, nếu muốn biết một order không bao giờ có payment, cần timeout hoặc một ranh giới hoàn tất khác.

### Các kiểu join và state

| Kiểu | Khi có thể phát | State cần giữ |
| --- | --- | --- |
| **Inner stream join theo key** | Khi có cặp phù hợp ở cả hai phía | Các record chưa ghép theo key. |
| **Left outer join** | Có thể phát match; muốn phát `no match` cần biết phía phải đã hết khả năng match | Record bên trái pending và tiến độ/timeout của phía phải. |
| **Window join** | Khi có cặp trong cùng phạm vi window; kết quả final khi window đóng theo chính sách | Record của hai phía trong window. |
| **Batch hash join** | Thường sau khi index/hash table cần thiết đã được dựng | Một phía hoặc cả hai tập input. |

### Join vô hạn cần retention policy

Nếu một key có thể xuất hiện bất cứ lúc nào trong tương lai, state chờ match có thể tồn tại vô hạn. Cần giới hạn theo window, TTL, watermark hoặc chính sách unmatched record. Nếu xóa state quá sớm, match đến muộn sẽ bị bỏ; nếu giữ quá lâu, bộ nhớ tăng liên tục.

## 8. Barrier, latency và bộ nhớ trong pipeline

Một **blocking barrier** chia pipeline thành hai vùng: upstream có thể phải xử lý và giữ dữ liệu trước barrier, trong khi downstream chưa thể nhận kết quả cuối từ barrier. Với global sort, barrier thường giữ toàn bộ input của phạm vi. Với count, barrier có thể chỉ cần một accumulator nhỏ. Vì vậy, **blocking về thời điểm phát không đồng nghĩa luôn cần giữ toàn bộ payload**.

| Toán tử | First-result latency | Bộ nhớ điển hình |
| --- | --- | --- |
| `map` / `filter` | Có thể gần với thời gian xử lý một token | `O(1)` state cho operator stateless, chưa tính queue upstream/downstream. |
| Running `count` / `sum` | Có thể phát snapshot sớm | `O(1)` accumulator. |
| Global `count` final | Chỉ chốt sau EOS | `O(1)` accumulator. |
| Global `sort` | Sau khi phạm vi đóng và sort/merge đủ điều kiện | `O(n)` in-memory hoặc chunk + disk spill. |
| Top-k | Kết quả final sau EOS; có thể phát provisional updates | `O(k)` heap. |
| Window aggregate | Sau trigger hoặc window close | State tỷ lệ với số key và dữ liệu trong các window còn mở. |
| Stream join | Có thể phát khi match xuất hiện | State unmatched records theo key/window/TTL. |

### Throughput không phải latency

Một pipeline có thể đạt throughput cao sau khi barrier bắt đầu phát, nhưng token đầu tiên vẫn phải đợi lâu. Ví dụ, batch sort 1 triệu record có thể xử lý nhiều record song song và sau đó phát kết quả nhanh, nhưng first-result latency vẫn bao gồm thời gian nhận toàn bộ batch và sort. Ngược lại, `map` có thể phát token đầu tiên rất sớm nhưng throughput tổng thể bị giới hạn bởi hàm map chậm.

Khi đo hiệu năng, nên tách:

- **Input-to-first-output latency:** từ token đầu vào đầu tiên tới output đầu tiên.
- **Per-item processing time:** thời gian xử lý từng token.
- **Throughput:** số token được xử lý/phát trong một đơn vị thời gian.
- **Completion latency:** thời gian đến khi phạm vi/batch/window hoàn tất.
- **Queueing delay:** thời gian token chờ trước khi được operator xử lý.

### Backpressure và queue trước barrier

Nếu upstream phát nhanh hơn tốc độ barrier tiếp nhận, queue trước barrier có thể tăng. Nếu barrier giữ toàn bộ input trong RAM, memory có thể tăng theo kích thước batch. Tăng capacity chỉ hấp thụ burst; nếu tốc độ đến dài hạn lớn hơn tốc độ xử lý hoặc nguồn không có điểm kết thúc, buffer vẫn tăng.

Ví dụ, producer phát `50.000 record/s`, operator chỉ tiếp nhận `30.000 record/s`. Nếu không có backpressure hoặc spill, backlog tăng khoảng `20.000 record/s`, tức `1.200.000 record` sau 60 giây. Với record trung bình 1 KB, riêng payload backlog xấp xỉ 1,2 GB (chưa tính object overhead và queue metadata).

### Các cách giảm chi phí

1. Thay global sort bằng top-k nếu nghiệp vụ chỉ cần k phần tử tốt nhất.
2. Dùng window để giới hạn phạm vi state và thời gian chờ.
3. Dùng external sort hoặc spill-to-disk khi cần sắp xếp toàn bộ batch lớn.
4. Dùng incremental aggregate thay vì thu thập mọi record nếu phép tổng hợp cho phép.
5. Giới hạn concurrency, prefetch và queue capacity.
6. Chọn micro-batch size phù hợp để cân bằng overhead và latency.

## 9. Ví dụ Java: cùng dữ liệu, vị trí barrier khác nhau

Java Stream có pipeline lazy: intermediate operations chưa duyệt dữ liệu cho tới terminal operation. Tuy nhiên, một intermediate operation như `sorted()` có thể cần buffer toàn bộ input hữu hạn trước khi phát output đầu tiên.

```java
import java.util.List;

public class BatchAndStreamOperatorsDemo {
    public static void main(String[] args) {
        List<Integer> input = List.of(8, 3, 9, 1, 5);

        // Map/filter có thể xử lý từng phần tử khi terminal operation duyệt nguồn.
        List<Integer> streamed = input.stream()
                .filter(value -> value > 2)
                .map(value -> value * 2)
                .toList();
        System.out.println(streamed); // [16, 6, 18, 10]

        // Sort toàn cục phải biết toàn bộ input trước khi phát thứ tự hoàn chỉnh.
        List<Integer> globallySortedPrefix = input.stream()
                .sorted()
                .limit(3)
                .toList();
        System.out.println(globallySortedPrefix); // [1, 3, 5]

        // Limit trước sort chỉ sắp xếp ba phần tử đầu vào.
        List<Integer> sortedInputPrefix = input.stream()
                .limit(3)
                .sorted()
                .toList();
        System.out.println(sortedInputPrefix); // [3, 8, 9]
    }
}
```

Ví dụ cho thấy vị trí toán tử thay đổi **ngữ nghĩa**: `sorted().limit(3)` trả ba giá trị nhỏ nhất trong toàn input; `limit(3).sorted()` chỉ sắp xếp ba phần tử đầu tiên. Nếu input là nguồn vô hạn, `sorted()` không thể hoàn tất và downstream sẽ không nhận phần tử nào; `limit(3).sorted()` có phạm vi hữu hạn ba phần tử và có thể hoàn tất.

### `CompletableFuture`: batch boundary rõ ràng

Nếu một future trả về toàn bộ danh sách hữu hạn, `thenApply` có thể chạy sort sau khi batch đã được tải xong:

```java
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.CompletableFuture;

record Event(String id, long timestamp) {}

class BatchSort {
    static CompletableFuture<List<Event>> sortBatch(
            CompletableFuture<List<Event>> fetched) {
        return fetched.thenApply(events -> events.stream()
                .sorted(Comparator.comparingLong(Event::timestamp)
                        .thenComparing(Event::id))
                .toList());
    }
}
```

`CompletableFuture<List<Event>>` là một kết quả batch: stage sort chỉ nhận danh sách khi future nguồn hoàn tất bình thường. Đây không phải stream liên tục; nếu danh sách quá lớn, toàn bộ batch có thể đã nằm trong RAM trước khi sort bắt đầu. Với nhiều record đến theo thời gian, cần Publisher/Subscriber hoặc một abstraction streaming khác.

## 10. Reactive Streams: phát theo demand

Trong Reactive Streams, `Publisher` phát dữ liệu tới `Subscriber` theo demand được gửi qua `Subscription.request(n)`. Subscriber có thể chỉ yêu cầu thêm phần tử sau khi đã xử lý xong phần tử trước, nhờ đó giới hạn số item đang được giao cho consumer.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: request(1)
    P-->>S: onNext(A)
    Note over S: Xử lý A
    S->>P: request(1)
    P-->>S: onNext(B)
    Note over S: Xử lý B
    S->>P: request(1)
    P-->>S: onNext(C)
```

Ví dụ Java 17 với `Flow.Subscriber` yêu cầu từng phần tử:

```java
import java.util.concurrent.Flow;
import java.util.function.Consumer;

public final class OneAtATimeSubscriber<T> implements Flow.Subscriber<T> {
    private final Consumer<T> processor;
    private Flow.Subscription subscription;

    public OneAtATimeSubscriber(Consumer<T> processor) {
        this.processor = processor;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            processor.accept(item);
            subscription.request(1); // Chỉ yêu cầu tiếp sau khi xử lý xong.
        } catch (RuntimeException error) {
            subscription.cancel();
            onError(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

Subscriber này xử lý đồng bộ trong `onNext`, vì vậy chỉ yêu cầu phần tử tiếp theo sau khi xử lý hiện tại hoàn tất. Nếu `processor` chỉ nộp tác vụ bất đồng bộ rồi trả về ngay, demand sẽ được tăng trước khi tác vụ thực sự hoàn thành; khi đó cần quản lý số tác vụ in-flight và chỉ request thêm khi có capacity. Đây là ví dụ về demand, không phải một operator sort hoặc aggregate.

### Demand không loại bỏ mọi buffer

Một Publisher hoặc operator trung gian có thể prefetch dữ liệu, giữ queue nội bộ hoặc chạy nhiều tác vụ song song. `request(1)` ở subscriber không có nghĩa toàn graph chỉ giữ tối đa một token. Cần kiểm tra cấu hình prefetch, concurrency, buffer và semantics cancellation của thư viện cụ thể.

## 11. Chọn toán tử theo yêu cầu dữ liệu

| Yêu cầu | Cách tiếp cận | Vì sao |
| --- | --- | --- |
| Biến đổi từng record ngay khi đến | `map` | Không cần dữ liệu tương lai. |
| Chỉ giữ record thỏa điều kiện | `filter` | Quyết định độc lập cho mỗi token. |
| Phát tối đa N phần tử đầu | `limit` / `take` | Short-circuit sau N token nếu upstream hỗ trợ. |
| Tính tổng cuối của file | Incremental accumulator + EOS | Không cần giữ mọi record, nhưng cần biết nguồn đã kết thúc. |
| Lấy toàn bộ record theo thứ tự | Global sort hoặc external sort | Phải biết phạm vi đã đóng. |
| Lấy k giá trị tốt nhất | Top-k heap | Đọc hết phạm vi hữu hạn nhưng chỉ giữ k ứng viên. |
| Tổng hợp theo phút trên stream vô hạn | Event-time window + watermark | Mỗi window tạo một phạm vi có thể chốt. |
| Ghép order với payment | Keyed stream join + timeout/window | Có thể phát khi match đến; cần chính sách unmatched và state retention. |

### Câu hỏi trước khi đặt một operator vào graph

1. Operator có cần token tương lai để quyết định output hiện tại không?
2. Nó có thể phát provisional update hay chỉ được phát kết quả final?
3. Điều gì đóng phạm vi: EOS, count, timer, watermark hay timeout?
4. Nó cần giữ bao nhiêu state: một accumulator, k ứng viên, toàn batch hay state theo key/window?
5. Nếu nguồn vô hạn hoặc không phát EOS, operator có tiếp tục tạo output không?
6. Backpressure, cancellation và lỗi được truyền qua operator ra sao?

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đặt global sort trước `limit(k)` rồi kỳ vọng chỉ đọc k record | Sort vẫn cần toàn bộ phạm vi để xác định thứ tự | Dùng top-k nếu chỉ cần k ứng viên tốt nhất. |
| Dùng `count()` để mong nhận snapshot liên tục | Terminal result chỉ có khi nguồn kết thúc | Dùng running count và phát snapshot có version/timestamp. |
| Global group-by trên stream vô hạn không có TTL/window | State theo key tăng mãi | Window, TTL, watermark hoặc giới hạn key. |
| Join stream mà không có retention policy | Record unmatched bị giữ vô hạn | Window/timeout/TTL và nhánh unmatched. |
| Coi mọi streaming operator là stateless | Bỏ qua buffer/state nội bộ | Đánh giá state, prefetch và concurrency từng operator. |
| Coi `request(n)` là giới hạn tuyệt đối toàn pipeline | Operator có thể prefetch hoặc giữ buffer nội bộ | Kiểm tra demand propagation và giới hạn từng stage. |
| Phát provisional result nhưng consumer coi là final | Kết quả bị cập nhật có thể làm sai downstream | Đánh dấu version/finality và định nghĩa retraction/update. |
| Không xử lý late event sau watermark | Kết quả window có thể thiếu dữ liệu | Allowed lateness, side output hoặc correction policy. |

## 13. Quy trình thiết kế và kiểm thử

Khi thiết kế một pipeline batch/stream, có thể làm theo thứ tự:

1. **Xác định nguồn:** hữu hạn hay vô hạn; có EOS không; event time có đáng tin không?
2. **Ghi hợp đồng output:** cần output từng token, snapshot tạm thời hay kết quả final?
3. **Phân loại operator:** stateless streaming, stateful incremental, short-circuit, blocking toàn phạm vi hay windowed.
4. **Xác định ranh giới:** batch size, window, watermark, timeout hoặc EOS.
5. **Ước lượng state và buffer:** số record, số key, kích thước payload, concurrency và prefetch.
6. **Chọn backpressure/cancellation:** upstream có thể giảm tốc không; tác vụ đang chạy có dừng được không?
7. **Đo cả first-result latency lẫn completion latency:** không chỉ đo throughput.

### Các ca kiểm thử quan trọng

- Nguồn phát chậm từng token: xác minh `map/filter` phát sớm.
- Nguồn hữu hạn: xác minh sort/count chỉ chốt kết quả final sau EOS.
- Nguồn vô hạn: xác minh global blocking operator không được đặt mà không có window/boundary.
- `limit(k)` đủ phần tử: xác minh cancellation hoặc ngừng demand upstream.
- Window có event đến muộn: xác minh allowed lateness và correction.
- Join thiếu một phía: xác minh timeout, unmatched output và state cleanup.
- Consumer chậm: đo buffer occupancy, queueing delay và backpressure.
- Hủy pipeline: xác minh buffer/state được giải phóng và không còn tác vụ không cần thiết.

### Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `operator_first_output_seconds{operator}` | Thời gian từ input đầu tiên đến output đầu tiên. |
| `operator_completion_seconds{operator}` | Thời gian để chốt phạm vi/batch/window. |
| `operator_buffer_records{operator}` | Số record đang buffer. |
| `operator_state_keys{operator}` | Số key đang được giữ state. |
| `operator_late_events_total{operator}` | Số event đến muộn. |
| `operator_dropped_total{operator,reason}` | Số record bị drop theo lý do. |
| `operator_backpressure_seconds{operator}` | Thời gian bị chậm do demand/capacity downstream. |

Không dùng `eventId`, `userId` hoặc key dữ liệu có cardinality lớn làm label metrics. Dùng tên operator và nhóm nguyên nhân hữu hạn; dữ liệu cần điều tra chi tiết thuộc log/trace có kiểm soát truy cập.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao `map(x -> x * 2)` có thể phát output trước EOS, còn global `sorted()` thường không thể phát phần tử đầu tiên trước EOS?

**Đáp án:** `map` chỉ cần token hiện tại để tính output tương ứng. `sorted()` phải biết không còn token nào có thể đứng trước phần tử sắp phát; nếu nguồn chưa kết thúc, một token nhỏ hơn vẫn có thể đến sau.

**Câu 2.** `count()` có cần giữ toàn bộ input để tính kết quả cuối không? Nó cần chờ điều gì?

**Đáp án:** Không cần giữ mọi record; có thể duy trì accumulator `count`. Nhưng kết quả final chỉ được chốt khi nhận EOS hoặc tín hiệu đóng phạm vi tương đương.

**Câu 3.** Với input `[8, 3, 9, 1, 5]`, so sánh `sorted().limit(3)` và `limit(3).sorted()`.

**Đáp án:** `sorted().limit(3)` trả `[1, 3, 5]`, ba giá trị nhỏ nhất toàn input. `limit(3).sorted()` trả `[3, 8, 9]`, sắp xếp ba phần tử đầu tiên.

**Câu 4.** Một stream vô hạn cần tính tổng theo từng phút. Vì sao window phù hợp hơn global aggregate?

**Đáp án:** Global aggregate final không có EOS nên không thể chốt. Window chia stream thành phạm vi hữu hạn; mỗi phút có thể được chốt theo event time/watermark và phát kết quả riêng.

**Câu 5.** Một stream join theo `orderId` giữ các order chưa có payment. Điều gì xảy ra nếu không có timeout, window hoặc TTL?

**Đáp án:** State của các order unmatched có thể tồn tại vô hạn và làm bộ nhớ tăng liên tục. Cần retention policy và cách phát unmatched record khi hết hạn.

**Câu 6.** Subscriber xử lý bất đồng bộ trong `onNext` nhưng gọi `request(1)` ngay khi vừa submit tác vụ. Demand có phản ánh đúng số tác vụ đang chạy không?

**Đáp án:** Không. Tác vụ có thể chưa hoàn tất khi subscriber đã request thêm; cần theo dõi số in-flight và chỉ tăng demand khi có capacity.

**Câu 7.** Một toán tử phát running minimum mỗi khi giá trị nhỏ hơn xuất hiện. Có thể gọi mỗi giá trị phát ra là final minimum của toàn stream không?

**Đáp án:** Không. Đó là provisional update theo prefix hiện tại. Một giá trị nhỏ hơn có thể đến sau; chỉ khi phạm vi đóng mới có thể chốt minimum cuối cùng.

## Ghi nhớ

- **Toán tử phát sớm** như `map`, `filter` và `flatMap` có thể xử lý theo từng token; điều đó không bảo đảm latency thấp nếu hàm xử lý hoặc upstream chậm.
- **Toán tử blocking toàn phạm vi** như global `sort` cần EOS/window close trước khi phát thứ tự hoàn chỉnh; `count` và aggregate có thể dùng state nhỏ nhưng chỉ chốt final khi phạm vi đóng.
- **Terminal và blocking là hai khái niệm khác nhau.** Java Stream có terminal operation short-circuit; `sorted()` là intermediate nhưng stateful và buffering.
- **Top-k** giảm state từ `O(n)` xuống `O(k)` khi chỉ cần k ứng viên, nhưng vẫn phải đọc hết phạm vi hữu hạn để biết kết quả final.
- **Window và watermark** tạo ranh giới trên stream vô hạn; late event và allowed lateness phải có chính sách rõ.
- **Stream không đồng nghĩa không buffer.** Join, group, reorder, prefetch và window đều có thể giữ state.
- **Backpressure và cancellation** quyết định lượng dữ liệu đang in-flight; cần đo first-result latency, completion latency, throughput và queueing delay riêng.
- `CompletableFuture<List<T>>` thường biểu diễn batch hoàn tất một lần; Reactive Streams biểu diễn nhiều phần tử theo demand nhưng operator vẫn có thể buffer/prefetch.

Khi đặt một toán tử vào graph, hãy hỏi **nó cần biết bao nhiêu dữ liệu để quyết định output, điều gì đóng phạm vi và nó giữ state ở đâu**. Trả lời được ba câu hỏi đó sẽ giúp chọn đúng giữa batch, streaming, micro-batch và windowed processing, đồng thời dự đoán được độ trễ và chi phí bộ nhớ trước khi triển khai.
