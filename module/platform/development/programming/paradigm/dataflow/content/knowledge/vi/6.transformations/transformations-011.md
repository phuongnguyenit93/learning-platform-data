# Sắp xếp, giới hạn và thao tác cần biết điểm kết thúc

Trong lập trình **dataflow**, các phép biến đổi nhận dữ liệu từ upstream, xử lý rồi chuyển kết quả tới downstream. Một số phép biến đổi có thể xử lý từng phần tử ngay khi nó đến; một số khác phải giữ dữ liệu lại để có đủ thông tin mới phát kết quả. **Sắp xếp**, **giới hạn số phần tử** và các thao tác tổng hợp là ví dụ điển hình cho khác biệt này.

Sắp xếp toàn cục cần biết các phần tử còn lại có thể đứng trước phần tử đang xét hay không. Vì vậy, với một nguồn hữu hạn, nút sort thường phải đợi **tín hiệu kết thúc đầu vào** rồi mới phát ra thứ tự hoàn chỉnh. `limit(k)` có thể dừng sớm khi đã nhận đủ `k` phần tử, nhưng nếu đứng sau một nút sort cần đọc toàn bộ nguồn thì nó không giúp sort bỏ qua phần dữ liệu còn lại. Với luồng vô hạn, sắp xếp toàn cục không thể hoàn tất nếu không chia dữ liệu thành cửa sổ hoặc đặt một giới hạn rõ ràng.

Bài này thuộc chương **Phép biến đổi** của module `DATAFLOW_PROGRAMMING`, tập trung vào ý nghĩa và hệ quả vận hành của sort, limit, top-k và các thao tác cần biết điểm kết thúc. Các ví dụ dùng Java Stream, `CompletableFuture` và Reactive Streams để nối khái niệm đồ thị với cách triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao sắp xếp toàn cục thường là phép biến đổi có trạng thái và cần biết điểm kết thúc nguồn.
2. Phân biệt `limit(k)` trước và sau `sorted()`, cũng như ý nghĩa của top-k.
3. Chọn comparator ổn định, có thứ tự xác định và phù hợp với kiểu dữ liệu.
4. Nhận diện thao tác nào có thể phát kết quả từng phần tử, thao tác nào phải đợi end-of-stream.
5. Thiết kế cách sắp xếp dữ liệu hữu hạn, dữ liệu phân tán và dữ liệu streaming theo cửa sổ.
6. Ước lượng chi phí bộ nhớ, độ trễ, shuffle, backpressure và kiểm soát hủy khi dùng sort/limit.

## 1. Vì sao sắp xếp cần biết nhiều hơn một phần tử?

Giả sử nguồn phát các giá trị theo thứ tự đến:

```text
Nguồn: [8, 3, 9, 1, 5]
```

Nếu yêu cầu đầu ra tăng dần, kết quả phải là:

```text
Sort:  [1, 3, 5, 8, 9]
```

Khi mới nhận `8`, nút sort chưa thể phát `8` một cách chắc chắn: về sau có thể xuất hiện `1`, và `1` phải đứng trước. Ngay cả khi đã nhận `8, 3, 9, 1`, nút vẫn chưa thể khẳng định `5` là phần tử cuối hay còn giá trị nhỏ hơn chưa đến.

Với đầu vào hữu hạn, runtime thường xử lý như sau:

```mermaid
flowchart LR
    S["Nguồn hữu hạn"] -->|"item đến dần"| B["Sort: giữ dữ liệu trong buffer"]
    S -.->|"end-of-stream"| B
    B -->|"sau khi biết đầu vào đã hết"| O["Phát các item theo thứ tự"]
    O --> L["Limit / Sink"]
```

Sort là một **stateful operation**: nó cần lưu trạng thái, thường là tập phần tử đã nhận, để so sánh và sắp xếp. Nó thường tạo một **barrier** trong pipeline: các phép biến đổi phía sau chưa thể nhận phần tử đã sắp xếp cho tới khi sort có đủ dữ liệu cần thiết.

### Sắp xếp không đồng nghĩa với xử lý tuần tự

Thuật toán sort có thể dùng nhiều thread, chia dữ liệu thành các phần rồi ghép, hoặc dùng thuật toán ngoài bộ nhớ. Nhưng dù thực thi song song, sort toàn cục vẫn cần đủ thông tin để xác lập thứ tự cuối cùng. **Song song hóa giảm thời gian tính toán; nó không loại bỏ phụ thuộc vào dữ liệu chưa đến.**

### Khi nào có thể phát sớm?

Một số trường hợp không cần chờ toàn bộ nguồn:

- Dữ liệu đã được cam kết theo thứ tự từ upstream và hợp đồng đảm bảo không có phần tử đến muộn đứng trước phần tử đã phát.
- Chỉ cần **top-k** và dùng cấu trúc giữ k ứng viên tốt nhất; vẫn phải đọc hết nguồn hữu hạn để chắc chắn không còn ứng viên tốt hơn, nhưng không cần lưu tất cả phần tử.
- Sắp xếp trong **cửa sổ hữu hạn** và có tín hiệu watermark/đóng cửa sổ cho biết không còn sự kiện hợp lệ sớm hơn trong cửa sổ đó theo chính sách lateness.
- Chỉ yêu cầu phần tử kế tiếp theo một thứ tự do nguồn đảm bảo, thay vì yêu cầu sort toàn cục.

Những trường hợp này thay đổi lượng dữ liệu cần giữ hoặc phạm vi thứ tự cần đảm bảo. Chúng không làm biến mất yêu cầu phải có **một hợp đồng rõ về dữ liệu còn có thể đến**.

## 2. Comparator và hợp đồng thứ tự

Sắp xếp cần biết cách so sánh hai phần tử. Comparator phải mô tả thứ tự nhất quán để thuật toán có thể sắp xếp và các nút khác có thể diễn giải kết quả giống nhau.

Với hai phần tử `a`, `b`, comparator trả về:

- Số âm nếu `a` đứng trước `b`.
- `0` nếu chúng tương đương theo khóa so sánh.
- Số dương nếu `a` đứng sau `b`.

Một comparator hợp lệ cần giữ các tính chất của quan hệ thứ tự mà API yêu cầu, đặc biệt tính bắc cầu. Không viết comparator dựa vào giá trị thay đổi trong lúc sort, thời gian hệ thống hoặc trạng thái bên ngoài; kết quả có thể không nhất quán giữa các lần so sánh.

### Ví dụ: sắp xếp đơn hàng theo thời gian và mã

Giả sử có các bản ghi:

```text
OrderEvent(orderId="ORD-12", occurredAt="10:05:00Z", amount=90000)
OrderEvent(orderId="ORD-10", occurredAt="10:03:00Z", amount=50000)
OrderEvent(orderId="ORD-11", occurredAt="10:05:00Z", amount=70000)
```

Nếu chỉ so sánh `occurredAt`, `ORD-12` và `ORD-11` bằng nhau theo comparator. Nếu cần thứ tự tái lập, thêm khóa phụ `orderId`:

\[
order = (occurredAt, orderId)
\]

| Trường hợp | Quy tắc nên xác định |
| --- | --- |
| Hai timestamp bằng nhau | Thêm khóa phụ, ví dụ `orderId` hoặc `eventId`. |
| Trường sort có thể `null` | Chọn `nullsFirst` hoặc `nullsLast`, hoặc từ chối từ đầu vào. |
| Chuỗi tiếng Việt/đa ngôn ngữ | Xác định collation/locale nếu thứ tự ngôn ngữ có ý nghĩa. |
| Tiền và số đo | So sánh bằng kiểu số chính xác và đơn vị thống nhất, tránh so chuỗi. |
| Nhiều phần tử cùng khóa | Xác định có cần bảo toàn thứ tự đầu vào hay thêm tie-breaker duy nhất. |

### Stable sort và thứ tự xác định

**Stable sort** giữ nguyên thứ tự tương đối của các phần tử có khóa so sánh bằng nhau. Đây là thuộc tính hữu ích khi thứ tự đầu vào có ý nghĩa. Tuy nhiên, stable sort không tự tạo ra thứ tự toàn cục xác định nếu upstream đã phát dữ liệu theo thứ tự không xác định hoặc xử lý song song làm thay đổi thứ tự đến.

Trong Java Stream, `sorted()` trên stream có encounter order phải giữ ổn định thứ tự các phần tử bằng nhau; với stream không có encounter order, không có bảo đảm ổn định tương tự. Nếu cần kết quả giống nhau qua nhiều lần chạy phân tán, nên thêm tie-breaker duy nhất thay vì dựa vào thứ tự đến tình cờ.

## 3. `limit(k)`: giới hạn số phần tử đầu ra

`limit(k)` giữ lại tối đa `k` phần tử đầu theo encounter order của luồng và bỏ phần còn lại. Đây là một thao tác có thể **short-circuit**: khi đã có đủ `k` phần tử, nó không cần yêu cầu thêm phần tử upstream nếu các toán tử phía trước có thể dừng theo yêu cầu.

Ví dụ:

```text
Input:        [8, 3, 9, 1, 5]
limit(3):     [8, 3, 9]
```

### Vị trí của limit làm thay đổi kết quả

```mermaid
flowchart TD
    S["Nguồn: 8, 3, 9, 1, 5"] --> A["Sort tăng dần"]
    A --> B["Limit 3"]
    B --> C["Kết quả: 1, 3, 5"]
    S --> D["Limit 3"]
    D --> E["Sort tăng dần"]
    E --> F["Kết quả: 3, 8, 9"]
```

| Biểu thức | Ý nghĩa | Kết quả |
| --- | --- | --- |
| `sort(input).limit(3)` | Ba phần tử nhỏ nhất trong toàn bộ input | `[1, 3, 5]` |
| `limit(3).sort()` | Sắp xếp ba phần tử đến đầu tiên | `[3, 8, 9]` |

Đây là khác biệt về **ngữ nghĩa**, không chỉ là tối ưu hiệu năng. Đưa `limit` lên trước sort có thể giảm bộ nhớ và thời gian, nhưng chỉ đúng khi yêu cầu nghiệp vụ là “sắp xếp ba phần tử đầu vào”, không phải “lấy ba phần tử nhỏ nhất trong toàn bộ tập dữ liệu”.

### Offset pagination và cursor pagination

Một cách phân trang phổ biến là bỏ qua `offset` phần tử rồi lấy `pageSize` phần tử. Cách này có thể tốn chi phí khi offset lớn, và nếu dữ liệu thay đổi giữa hai lần truy vấn, bản ghi có thể bị lặp hoặc bỏ sót.

Với dữ liệu lớn hoặc thay đổi liên tục, **cursor/keyset pagination** thường ổn định hơn: dùng khóa sort cuối cùng của trang trước làm mốc cho trang kế tiếp. Ví dụ sort theo `(occurredAt, orderId)`, truy vấn trang sau chỉ lấy phần tử có tuple lớn hơn tuple cuối trang trước. Cần bảo đảm comparator và khóa cursor giống hệt nhau, đồng thời xác định snapshot/độ mới dữ liệu.

## 4. Top-k: lấy k phần tử tốt nhất mà không nhất thiết sort toàn bộ

Nếu chỉ cần `k` phần tử nhỏ nhất/lớn nhất, có thể dùng thuật toán top-k thay cho full sort.

Giả sử cần 10 giao dịch có số tiền lớn nhất trong một tập 10 triệu bản ghi. Full sort yêu cầu sắp xếp tất cả bản ghi; top-k có thể giữ một heap có tối đa 10 phần tử:

```text
for each item x:
    if heap.size < k:
        heap.add(x)
    else if x better than heap.worst:
        heap.replaceWorst(x)

sort(heap)  // Chỉ sắp xếp k ứng viên cuối cùng.
```

Với min-heap hoặc max-heap được chọn phù hợp, chi phí thường là:

| Cách làm | Thời gian điển hình | Bộ nhớ phụ |
| --- | --- | --- |
| Sort toàn bộ `n` phần tử | `O(n log n)` | `O(n)` nếu cần giữ toàn bộ dữ liệu |
| Top-k bằng heap | `O(n log k + k log k)` | `O(k)` |

Đây là ước lượng cho một lần quét, giả định thao tác so sánh có chi phí hằng số. Nếu `k` gần bằng `n`, lợi ích giảm. Nếu nguồn không hữu hạn, top-k có thể giữ một danh sách ứng viên hiện tại nhưng **không thể biết đây là top-k cuối cùng** khi nguồn vẫn có thể phát phần tử tốt hơn; cần thời hạn, cửa sổ hoặc snapshot kết thúc.

### Top-k phân tán

Với `P` partition, có thể lấy local top-k trên từng partition, sau đó hợp nhất tối đa `P × k` ứng viên và chọn top-k toàn cục. Cách này đúng với cùng comparator: một phần tử không nằm trong top-k của partition chứa nó thì đã có ít nhất k phần tử trong partition đó tốt hơn nó, nên nó không thể thuộc top-k toàn cục.

```mermaid
flowchart TD
    S["Dataset"] --> P1["Partition 1: local top-k"]
    S --> P2["Partition 2: local top-k"]
    S --> P3["Partition P: local top-k"]
    P1 --> M["Merge tối đa P × k ứng viên"]
    P2 --> M
    P3 --> M
    M --> G["Chọn top-k toàn cục"]
```

Top-k cục bộ không thay thế được full sort khi cần **toàn bộ dữ liệu theo thứ tự**. Nó là tối ưu đúng cho câu hỏi “k phần tử tốt nhất”, không phải cho câu hỏi “mọi phần tử được sắp xếp”.

## 5. Những thao tác cần biết điểm kết thúc

Trong dataflow, **end-of-stream (EOS)** là tín hiệu điều khiển cho biết nguồn đã kết thúc và không còn token dữ liệu nào được phát trên luồng đó. EOS không phải một giá trị dữ liệu bình thường và không nên dùng `null` làm dấu kết thúc nếu `null` cũng có thể là dữ liệu hợp lệ.

Một nguồn hữu hạn có thể báo EOS khi đọc hết file, đóng cursor hoặc hoàn thành danh sách. Với Reactive Streams, `onComplete()` báo hoàn tất bình thường; `onError(error)` báo kết thúc do lỗi. Hai tín hiệu kết thúc này có ngữ nghĩa khác nhau.

### Phân loại theo khả năng phát kết quả trước EOS

| Thao tác | Có thể xử lý từng phần tử khi dữ liệu đến? | Khi nào có kết quả cuối cùng? |
| --- | --- | --- |
| `map`, `filter` | Có | Từng đầu vào tạo quyết định đầu ra; luồng hoàn tất khi nguồn kết thúc. |
| `flatMap` | Có, tùy inner flow | Có thể phát 0..n phần tử cho mỗi đầu vào; hoàn tất khi nguồn và các inner flow hoàn tất. |
| `limit(k)` | Có | Có thể hoàn tất sớm khi đủ `k` phần tử; nếu nguồn kết thúc trước thì trả ít hơn `k`. |
| `findFirst`, `anyMatch` | Có thể short-circuit | Khi tìm được kết quả đủ điều kiện hoặc khi biết nguồn đã hết. |
| `count`, `toList` | Có thể tích lũy dần | Thông thường cần EOS để xác định tổng số/phần tử đầy đủ. |
| `reduce` | Có thể cập nhật accumulator dần | Kết quả cuối cùng cần EOS, trừ khi có một điều kiện dừng riêng. |
| `min`, `max` | Có thể giữ ứng viên hiện tại | Cần EOS để biết không còn phần tử tốt hơn. |
| `sorted` toàn cục | Thường phải thu thập/buffer toàn bộ input | Cần EOS để phát thứ tự hoàn chỉnh. |
| `groupBy`/gom nhóm toàn cục | Có thể tạo nhóm dần | Muốn chốt nhóm đầy đủ cần biết không còn phần tử thuộc nhóm; với stream vô hạn cần cửa sổ/TTL hoặc chính sách khác. |

Một số terminal operation có thể được runtime tối ưu nếu biết kích thước nguồn mà không cần duyệt từng phần tử. Bảng trên mô tả **ngữ nghĩa thông thường của kết quả đầy đủ**, không phải cam kết mọi implementation phải thực hiện cùng số bước.

### Kết thúc bình thường, kết thúc do lỗi và hủy

- **EOS bình thường:** nguồn đã phát xong dữ liệu; sort có thể chốt thứ tự và phát kết quả.
- **Lỗi:** nguồn không hoàn tất bình thường. Pipeline cần chính sách fail, retry, khôi phục hoặc phát kết quả một phần; không được tự coi lỗi là EOS thành công.
- **Hủy:** consumer không còn cần kết quả. Runtime có thể dừng yêu cầu dữ liệu tiếp, nhưng các tác vụ đã chạy hoặc side effect đã hoàn tất không tự động được rollback.

Với sort toàn cục, nếu consumer hủy trước khi EOS thì phần lớn công việc buffer/sort có thể trở nên lãng phí. Runtime nên truyền cancellation ngược upstream khi có thể và giải phóng bộ nhớ/temporary files.

## 6. Luồng vô hạn và sắp xếp theo cửa sổ

Một luồng sự kiện cảm biến có thể tiếp tục vô hạn:

```text
sensor-1: 21.4, 21.6, 21.5, 21.7, ... (không có EOS dự kiến)
```

Nếu nút `sort` đợi toàn bộ nguồn, nó sẽ **không bao giờ phát kết quả hoàn chỉnh**. Cách tiếp cận thường dùng là giới hạn phạm vi sort:

- **Tumbling window:** chia thời gian thành các cửa sổ rời nhau, ví dụ mỗi phút.
- **Sliding window:** cửa sổ trượt, ví dụ 5 phút gần nhất cập nhật mỗi 1 phút.
- **Session window:** gom sự kiện theo khoảng không hoạt động của một thực thể.

Mỗi cửa sổ tạo một tập dữ liệu hữu hạn hoặc có quy tắc đóng. Khi cửa sổ được chốt, có thể sắp xếp các sự kiện trong cửa sổ theo `eventTime`.

### Watermark và dữ liệu đến muộn

Trong xử lý event-time, watermark là một ước lượng/khẳng định theo semantics của hệ thống về tiến độ thời gian sự kiện: hệ thống cho rằng các sự kiện có timestamp trước một mốc đã đến đủ theo chính sách lateness. Watermark cho phép đóng hoặc phát kết quả cửa sổ, nhưng **không có nghĩa không bao giờ có sự kiện đến muộn**. Hệ thống cần định nghĩa allowed lateness, cập nhật kết quả, side output hoặc loại bỏ dữ liệu quá muộn.

```mermaid
flowchart LR
    E["Sự kiện liên tục"] --> W["Gán cửa sổ theo eventTime"]
    W --> B["Buffer các sự kiện trong cửa sổ"]
    WM["Watermark vượt cuối cửa sổ"] --> B
    B --> S["Sort trong cửa sổ"]
    S --> O["Phát kết quả cửa sổ"]
    B --> L["Chính sách late event"]
```

Không nên áp dụng sort toàn cục lên nguồn vô hạn nếu mục tiêu thực tế chỉ là sắp xếp trong từng cửa sổ. Xác định rõ **thời gian sự kiện**, **thời gian xử lý**, **độ trễ cho phép** và **cách xử lý late event** trước khi triển khai.

## 7. Sort trong hệ thống phân tán

Sắp xếp toàn cục trên nhiều partition thường cần trao đổi dữ liệu qua mạng. Một quy trình phổ biến là:

1. Đọc dữ liệu từ các partition nguồn.
2. Sort cục bộ để giảm chi phí merge.
3. Phân phối lại dữ liệu (*shuffle*) theo range hoặc key để các partition đích nhận những khoảng giá trị có thứ tự.
4. Sort/merge tại partition đích và bảo đảm thứ tự giữa các partition.
5. Ghép kết quả hoặc đọc các partition theo thứ tự range đã xác lập.

| Phương pháp | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| **Range partitioning** | Chia miền khóa thành các khoảng có thứ tự | Cần output toàn cục theo khóa. |
| **Local sort + k-way merge** | Mỗi partition tạo run đã sort; coordinator hoặc tầng merge ghép các run | Có thể đọc lần lượt các run và cần thứ tự toàn cục. |
| **Top-k local + global merge** | Mỗi partition chỉ giữ k ứng viên tốt nhất | Chỉ cần k phần tử tốt nhất, không cần toàn bộ kết quả. |

### Những chi phí phải tính đến

- **Network shuffle:** dữ liệu phải di chuyển giữa máy; đây thường là chi phí lớn.
- **Data skew:** một khoảng khóa có nhiều dữ liệu hơn các khoảng khác khiến một số partition trở thành nút thắt.
- **Spill to disk:** khi dữ liệu vượt bộ nhớ, runtime có thể ghi các run tạm xuống đĩa rồi merge; điều này cần dung lượng và dọn dẹp đúng cách.
- **Global ordering:** sort cục bộ ở từng partition chưa đủ để kết luận toàn bộ output đã có thứ tự toàn cục.
- **Tie-breaking:** nếu comparator chỉ dựa vào trường không duy nhất, thứ tự giữa partition có thể thay đổi; thêm khóa phụ để có thứ tự xác định.

### `limit(k)` phân tán không phải chỉ limit ở mỗi partition

Nếu có `P` partition, mỗi partition lấy `k` phần tử đầu thì tổng có thể còn `P × k` phần tử. Muốn lấy **k phần tử đầu toàn cục**, coordinator vẫn phải hợp nhất các ứng viên theo cùng comparator. Nếu pipeline có global sort, cách thực hiện chính xác là phân phối/merge để xác lập thứ tự toàn cục rồi lấy prefix k, hoặc dùng top-k local và merge khi chỉ cần top-k.

Đối với truy vấn `offset + limit`, nếu offset lớn, mỗi partition có thể phải giữ nhiều ứng viên hơn `k`; cách phân bổ chính xác phụ thuộc chiến lược query planner. Không nên lấy `limit(k)` độc lập ở từng partition rồi nối kết quả theo thứ tự tùy ý.

## 8. Ví dụ Java: sort, limit và thao tác kết thúc

### Java Stream trên tập hữu hạn

Ví dụ dùng Java 17 và dữ liệu đã nằm trong bộ nhớ:

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

public class SortLimitDemo {
    record Event(String id, Instant occurredAt, long amountVnd) {}

    public static void main(String[] args) {
        List<Event> events = List.of(
                new Event("EV-3", Instant.parse("2026-12-06T10:05:00Z"), 90_000),
                new Event("EV-1", Instant.parse("2026-12-06T10:03:00Z"), 50_000),
                new Event("EV-2", Instant.parse("2026-12-06T10:05:00Z"), 70_000),
                new Event("EV-4", Instant.parse("2026-12-06T10:02:00Z"), 40_000));

        Comparator<Event> order = Comparator
                .comparing(Event::occurredAt)
                .thenComparing(Event::id);

        List<Event> earliestThree = events.stream()
                .sorted(order)
                .limit(3)
                .toList();

        earliestThree.forEach(System.out::println);
    }
}
```

`sorted(order)` định nghĩa thứ tự theo thời điểm rồi đến mã sự kiện; `limit(3)` lấy ba phần tử đầu trong **toàn bộ danh sách đã sắp xếp**; `toList()` thu thập kết quả thành danh sách bất biến theo hợp đồng API. Vì `events` là danh sách hữu hạn, nguồn có điểm kết thúc xác định.

`sorted()` là một **stateful intermediate operation**. Mặc dù Java Stream dùng đánh giá lazy cho pipeline, khi terminal operation kích hoạt pipeline thì sort thường phải thu thập đủ dữ liệu đầu vào trước khi phát phần tử đầu tiên đã sort. Do đó `sorted().limit(3)` vẫn thường phải đọc toàn bộ nguồn; `limit(3).sorted()` chỉ đọc ba phần tử đầu nhưng có ngữ nghĩa khác.

### `CompletableFuture`: đợi nguồn hoàn tất rồi sort

Nếu một tác vụ bất đồng bộ tải về danh sách hữu hạn, có thể sort sau khi future hoàn thành:

```java
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.CompletableFuture;

record Product(String id, long priceVnd) {}

CompletableFuture<List<Product>> fetched = fetchProducts();

CompletableFuture<List<Product>> cheapestFive = fetched.thenApply(products ->
        products.stream()
                .sorted(Comparator.comparingLong(Product::priceVnd)
                        .thenComparing(Product::id))
                .limit(5)
                .toList());
```

`fetchProducts()` ở đây là hàm giả định trả `CompletableFuture<List<Product>>`. Stage `thenApply` chỉ nhận danh sách khi future nguồn hoàn tất bình thường; sau đó Stream mới sort. `CompletableFuture` biểu diễn **một kết quả danh sách**, không phải một luồng vô hạn các product. Nếu danh sách rất lớn, việc materialize toàn bộ vào RAM trước khi sort có thể không phù hợp; cần API streaming hoặc thuật toán top-k/bộ nhớ ngoài.

### Cách top-k bằng heap khi chỉ cần k phần tử

Ví dụ sau giữ tối đa `k` sản phẩm rẻ nhất bằng một `PriorityQueue` có phần tử đắt nhất ở đầu hàng đợi để dễ thay thế:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKDemo {
    record Product(String id, long priceVnd) {}

    static List<Product> cheapest(List<Product> input, int k) {
        if (k < 0) throw new IllegalArgumentException("k must be >= 0");
        if (k == 0) return List.of();

        Comparator<Product> bestFirst = Comparator
                .comparingLong(Product::priceVnd)
                .thenComparing(Product::id);
        PriorityQueue<Product> heap = new PriorityQueue<>(bestFirst.reversed());

        for (Product product : input) {
            if (heap.size() < k) {
                heap.add(product);
            } else if (bestFirst.compare(product, heap.peek()) < 0) {
                heap.poll();
                heap.add(product);
            }
        }

        List<Product> result = new ArrayList<>(heap);
        result.sort(bestFirst);
        return List.copyOf(result);
    }
}
```

Thuật toán vẫn đọc **mọi phần tử của nguồn hữu hạn** để biết không còn sản phẩm rẻ hơn, nhưng chỉ giữ tối đa `k` ứng viên trong heap. Nếu `input` đã là danh sách lớn trong RAM, ví dụ chưa giải quyết chi phí đọc/materialize; với nguồn streaming, có thể áp dụng cùng nguyên tắc trong lúc đọc từng phần tử.

### Reactive Streams và giới hạn của sort

Một subscriber có thể gọi `request(n)` để nhận tối đa `n` item theo demand. Tuy nhiên, một toán tử **global sort** phải biết tất cả item trong phạm vi sort trước khi phát item đầu tiên. Vì thế, subscriber yêu cầu `request(1)` không làm cho sort toàn cục chỉ đọc một item upstream; toán tử có thể phải tiếp tục buffer cho tới EOS hoặc ranh giới cửa sổ.

Với stream vô hạn, cần thay global sort bằng một phạm vi hữu hạn: sort theo window, top-k theo khoảng thời gian, hoặc duy trì một cấu trúc xấp xỉ nếu nghiệp vụ chấp nhận. Cần kiểm tra thư viện cụ thể về prefetch, buffer, spill, cancellation và cách truyền demand; `request(n)` không tự bảo đảm toàn bộ pipeline dùng bộ nhớ hữu hạn.

## 9. Chi phí vận hành và cách giảm rủi ro

### Bộ nhớ và external sort

Sort toàn bộ `n` phần tử thường cần giữ dữ liệu hoặc ít nhất các tham chiếu/record cần thiết để sắp xếp. Nếu không đủ RAM, có thể dùng **external merge sort**:

1. Đọc một chunk vừa bộ nhớ.
2. Sort chunk và ghi thành run đã sắp xếp ra đĩa.
3. Lặp lại cho đến EOS.
4. K-way merge các run, chỉ giữ một phần tử đầu của mỗi run trong heap.

Cách này giảm yêu cầu RAM nhưng tăng I/O, thời gian và nhu cầu dung lượng tạm. Phải quản lý file tạm khi lỗi/hủy và bảo vệ quyền truy cập dữ liệu ghi ra đĩa.

### Backpressure và buffer

Giả sử nguồn phát `50.000 item/s`, nút sort chỉ có thể nhận và xử lý bền vững `30.000 item/s` trong giai đoạn chuẩn bị dữ liệu. Nếu không điều tiết, chênh lệch `20.000 item/s` có thể làm buffer tăng khoảng **1.200.000 item trong 60 giây**. Khi sort cần đợi EOS, việc buffer không giới hạn có thể làm cạn bộ nhớ trước khi có kết quả.

Các lựa chọn gồm:

- Giới hạn kích thước đầu vào hoặc phạm vi thời gian sort.
- Dùng cửa sổ và watermark để đóng tập dữ liệu theo event-time.
- Dùng top-k nếu chỉ cần một số phần tử tốt nhất.
- Dùng external sort/spill nếu bắt buộc sort đầy đủ nhưng dữ liệu lớn.
- Truyền backpressure hoặc giảm tốc nguồn khi runtime hỗ trợ.
- Từ chối hoặc cách ly batch vượt giới hạn thay vì âm thầm tiêu thụ hết RAM.

**Đặt `limit(k)` sau sort không phải là giới hạn bộ nhớ cho sort.** Nếu sort cần đọc toàn bộ input, nó vẫn cần xử lý toàn bộ phạm vi trước khi biết k phần tử đầu. Nếu yêu cầu thực sự là top-k, dùng thuật toán phù hợp thay vì dựa vào vị trí của `limit` để mong tiết kiệm tài nguyên.

### Timeout, cancellation và lỗi

Sort có thể kéo dài do nguồn không kết thúc, partition chậm hoặc dữ liệu quá lớn. Thiết kế nên xác định timeout của batch/window, cách xử lý partition lỗi, liệu có phát kết quả một phần hay fail toàn bộ, và cách hủy tác vụ đang sort. Nếu một phần dữ liệu bị thiếu mà vẫn phát “kết quả đã sắp xếp đầy đủ”, consumer có thể hiểu sai kết quả.

## 10. Chọn phép biến đổi theo yêu cầu

| Yêu cầu nghiệp vụ | Phép biến đổi phù hợp | Lưu ý |
| --- | --- | --- |
| Lấy toàn bộ bản ghi theo thời gian tăng dần | Full sort | Cần phạm vi hữu hạn/EOS hoặc sort theo cửa sổ. |
| Lấy 20 giá thấp nhất | Top-k | Đọc hết phạm vi nhưng chỉ giữ 20 ứng viên nếu dùng heap. |
| Lấy 20 sự kiện đầu tiên theo thứ tự đến | `limit(20)` | Không cần sort; thứ tự đến phải là thứ tự nghiệp vụ mong muốn. |
| Sắp xếp 20 sự kiện đầu vào rồi trả lại | `limit(20).sorted(...)` | Khác với 20 sự kiện nhỏ nhất toàn cục. |
| Sắp xếp sự kiện trong từng phút | Window + sort | Cần event-time, watermark và chính sách late event. |
| Lấy phần tử kế tiếp từ nguồn đã có thứ tự | Pull/iterator hoặc ordered stream | Không cần global sort nếu hợp đồng nguồn bảo đảm thứ tự. |
| Đếm toàn bộ bản ghi | `count`/aggregate | Kết quả cuối cùng thường chỉ biết sau EOS; có thể duy trì counter cập nhật liên tục nếu không cần kết quả cuối. |

Trước khi thêm sort vào đồ thị, hãy hỏi **thứ tự có thật sự cần không**, **phạm vi sort là gì**, **có thể dừng sớm không**, và **consumer cần toàn bộ dữ liệu hay chỉ top-k**. Những câu hỏi này thường giúp tránh một barrier đắt đỏ không cần thiết.

## 11. Bài tập tự kiểm tra

**Câu 1.** Với input `[8, 3, 9, 1, 5]`, kết quả của `sorted().limit(3)` và `limit(3).sorted()` khác nhau thế nào?

**Đáp án:** `sorted().limit(3)` cho `[1, 3, 5]`, ba phần tử nhỏ nhất toàn bộ input. `limit(3).sorted()` cho `[3, 8, 9]`, sắp xếp ba phần tử đến đầu tiên.

**Câu 2.** Vì sao `sorted().limit(5)` trên một nguồn hữu hạn lớn vẫn có thể phải đọc toàn bộ nguồn?

**Đáp án:** Sort toàn cục không thể xác định năm phần tử đầu đã đúng thứ tự khi chưa biết phần tử nào còn có thể đến sau và đứng trước chúng. `limit` nằm sau sort nên không bỏ được phụ thuộc đó.

**Câu 3.** Consumer gọi `request(1)` trên một pipeline có global sort. Có thể kết luận upstream chỉ cần phát một item rồi sort phát ngay không?

**Đáp án:** **Không.** Sort cần biết toàn bộ phạm vi dữ liệu hoặc ranh giới cửa sổ đã đóng trước khi phát item đầu tiên. Demand một item ở downstream không xóa được nhu cầu buffer ở sort.

**Câu 4.** Một stream sự kiện không bao giờ kết thúc. Cần sắp xếp sự kiện theo thời gian xảy ra. Có thể dùng một global sort rồi chờ hoàn tất không?

**Đáp án:** Không thể có kết quả global sort hoàn chỉnh nếu không có điểm kết thúc. Cần xác định cửa sổ, watermark/lateness hoặc một phạm vi hữu hạn khác.

**Câu 5.** Có 8 partition và chỉ cần 10 giá trị nhỏ nhất toàn cục. Mỗi partition giữ local top-10 rồi merge có đủ không?

**Đáp án:** Có, nếu mỗi partition áp dụng cùng comparator và dữ liệu thuộc một snapshot/phạm vi thống nhất. Mỗi phần tử top-10 toàn cục phải nằm trong top-10 của partition chứa nó; sau đó merge tối đa 80 ứng viên để chọn 10 kết quả cuối.

**Câu 6.** Một comparator chỉ so sánh `occurredAt`; nhiều sự kiện có cùng timestamp. Nếu cần thứ tự đầu ra giống nhau qua các lần chạy phân tán, cần bổ sung gì?

**Đáp án:** Thêm khóa phụ ổn định và đủ duy nhất, ví dụ `eventId` hoặc `(partitionId, sequenceNumber)`, để tạo thứ tự xác định.

## Ghi nhớ

- **Sort toàn cục là phép biến đổi có trạng thái và thường cần EOS** để biết thứ tự cuối cùng; nó có thể trở thành barrier trong pipeline.
- **`limit(k)` phụ thuộc vị trí:** sau sort là k phần tử đầu của thứ tự toàn cục; trước sort là sort k phần tử đầu vào.
- **Top-k** phù hợp khi chỉ cần k phần tử tốt nhất: có thể đọc toàn bộ nguồn nhưng chỉ giữ `O(k)` ứng viên bằng heap.
- **EOS là tín hiệu điều khiển**, khác với một giá trị dữ liệu; kết thúc bình thường, lỗi và hủy cần chính sách riêng.
- **Nguồn vô hạn cần phạm vi hữu hạn** như window hoặc top-k theo thời hạn; watermark phải đi kèm chính sách dữ liệu đến muộn.
- **Sort phân tán cần global ordering**, không thể chỉ sort từng partition rồi nối tùy ý; limit toàn cục cũng cần phối hợp.
- **Backpressure và giới hạn buffer** phải được thiết kế ở runtime; `limit` sau sort không làm sort đọc ít dữ liệu hơn.

Khi đặt sort hoặc limit vào một đồ thị dataflow, hãy xác định rõ **thứ tự nào được cam kết, dữ liệu thuộc phạm vi nào, tín hiệu kết thúc đến từ đâu và consumer thực sự cần bao nhiêu phần tử**. Những điều đó quyết định cả tính đúng của kết quả lẫn chi phí vận hành.
