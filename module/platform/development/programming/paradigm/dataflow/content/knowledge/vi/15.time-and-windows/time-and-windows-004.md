# Cửa sổ cố định, cửa sổ trượt và cửa sổ phiên

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích window trong stream processing và vai trò của key, timestamp, window assigner, trigger và state.
- Phân biệt **cửa sổ cố định (tumbling/fixed)**, **cửa sổ trượt (sliding)** và **cửa sổ phiên (session)** theo quy tắc gom sự kiện.
- Tính cửa sổ mà một event thuộc về, xử lý ranh giới thời gian và nhận diện trường hợp một event xuất hiện trong nhiều sliding windows.
- Thiết kế session theo key với inactivity gap, hiểu cách event đến trễ có thể mở rộng hoặc hợp nhất các session.
- Phân biệt event time, ingestion time và processing time khi gán event vào window.
- Giải thích watermark, allowed lateness, early/late trigger và vòng đời state của window.
- Chọn loại window dựa trên yêu cầu nghiệp vụ, latency, freshness, bộ nhớ và độ chính xác của kết quả.
- Hiện thực ví dụ Java 17 để gán fixed/sliding windows và gom session theo key.

Trong **Dataflow Programming**, dữ liệu thường đến liên tục và không có một điểm kết thúc tự nhiên. Muốn tính tổng doanh thu mỗi phút, số lần truy cập trong 5 phút gần nhất hoặc thời gian hoạt động liên tục của một người dùng, hệ thống cần xác định **những sự kiện nào thuộc cùng một phạm vi tính toán**. Window (cửa sổ) tạo ra phạm vi đó bằng cách nhóm event theo thời gian, theo key hoặc theo một quy tắc hoạt động.

Ba loại phổ biến có cách nhìn khác nhau:

- **Fixed/tumbling window:** chia timeline thành các khoảng cố định, không chồng lấn.
- **Sliding window:** các khoảng có độ dài cố định nhưng dịch chuyển theo bước nhỏ hơn độ dài, nên có thể chồng lấn.
- **Session window:** nhóm hoạt động thành phiên dựa trên khoảng im lặng giữa các event; thời điểm kết thúc thay đổi theo dữ liệu đến.

Loại window quyết định event nào được gom chung, khi nào kết quả có thể được phát và state phải được giữ trong bao lâu.

## 1. Window trong stream processing

Một window thường có các thành phần:

- **Timestamp:** thời điểm được dùng để gán event vào window.
- **Key:** khóa phân vùng/nhóm, chẳng hạn `userId`, `deviceId` hoặc `accountId`.
- **Window assigner:** quy tắc xác định event thuộc window nào.
- **Window state:** dữ liệu/tổng hợp đang được giữ cho window.
- **Trigger:** điều kiện phát kết quả, ví dụ watermark vượt cuối window hoặc timer đến hạn.
- **Evict/cleanup:** quy tắc giải phóng state sau khi không còn cần xử lý event đến trễ.

```mermaid
flowchart LR
    E["Incoming events"] --> TS["Extract timestamp + key"]
    TS --> ASSIGN["Window assigner"]
    ASSIGN --> STATE["Window state / aggregate"]
    STATE --> TRIGGER["Trigger"]
    TRIGGER --> OUT["Window result"]
    OUT --> CLEAN["Cleanup state"]
```

Ví dụ, với sự kiện mua hàng, `key=customerId`, timestamp là thời điểm giao dịch và aggregate là tổng tiền. Cửa sổ 10:00–10:05 cho một khách hàng sẽ gom những giao dịch có timestamp thuộc khoảng đó.

### 1.1. Quy ước khoảng thời gian

Trong bài này, window dùng khoảng nửa mở:

\[
[start,end)
\]

Nghĩa là bao gồm `start` nhưng không bao gồm `end`. Một event có timestamp đúng bằng `end` thuộc window kế tiếp nếu hai window liền nhau. Quy ước này tránh một event nằm đồng thời ở hai fixed windows kề nhau.

Ví dụ:

```text
[10:00, 10:01) chứa event từ 10:00:00.000 đến trước 10:01:00.000
[10:01, 10:02) bắt đầu đúng tại 10:01:00.000
```

Các framework có thể biểu diễn window boundary bằng timestamp nội bộ hoặc API khác nhau; khi tích hợp phải kiểm tra semantics cụ thể của engine.

### 1.2. Window không đồng nghĩa với trigger

Window xác định **event nào thuộc nhóm**. Trigger xác định **khi nào phát kết quả của nhóm**. Một window 1 phút có thể phát kết quả provisional nhiều lần trong phút đó, rồi phát kết quả cuối sau khi watermark vượt cuối window và allowed lateness kết thúc.

Vì vậy, “window đã có event” không đồng nghĩa “window đã hoàn tất”; và “window đã phát một kết quả” không nhất thiết có nghĩa state đã được xóa.

## 2. Cửa sổ cố định (fixed/tumbling window)

Fixed window chia timeline thành các khoảng có cùng độ dài `W`, thường bắt đầu theo một mốc căn chỉnh `offset`. Các window liền nhau không chồng lấn và phủ liên tục timeline.

```mermaid
flowchart LR
    W1["10:00–10:01"] --> W2["10:01–10:02"]
    W2 --> W3["10:02–10:03"]
    W3 --> W4["10:03–10:04"]
```

Ví dụ tổng doanh thu theo từng phút:

| Event time | Amount | Window |
| --- | ---: | --- |
| 10:00:05 | 100 | 10:00–10:01 |
| 10:00:48 | 250 | 10:00–10:01 |
| 10:01:00 | 80 | 10:01–10:02 |
| 10:02:15 | 120 | 10:02–10:03 |

### 2.1. Công thức gán fixed window

Gọi:

- `t`: event timestamp.
- `W`: window size, phải lớn hơn 0.
- `o`: offset/alignment origin.
- `k`: chỉ số window nguyên.

Window bắt đầu tại:

\[
start=o+\left\lfloor\frac{t-o}{W}\right\rfloor W
\]

và kết thúc tại:

\[
end=start+W
\]

Event thuộc window `[start,end)`. Dùng phép floor là quan trọng với timestamp trước epoch hoặc offset âm; phép chia số nguyên cắt về 0 có thể cho kết quả sai ở miền âm.

### 2.2. Ưu điểm và giới hạn

**Ưu điểm:**

- Dễ hiểu, dễ tính và dễ đối soát theo các khoảng thời gian cố định.
- Mỗi event thuộc đúng một fixed window theo một key và timestamp.
- State có thể được gom và cleanup theo ranh giới rõ ràng.
- Phù hợp báo cáo theo phút/giờ/ngày, đếm request theo bucket và thống kê định kỳ.

**Giới hạn:**

- Sự kiện nằm hai phía ranh giới có thể được tính ở hai báo cáo khác nhau dù cách nhau chỉ vài mili giây.
- Kết quả cuối thường phải chờ window đóng theo trigger/watermark.
- Nếu nghiệp vụ hỏi “5 phút gần nhất tại mọi thời điểm”, fixed window không diễn tả đúng vì nó không trượt liên tục.

### 2.3. Ranh giới và offset

Nếu window dài 1 giờ, cần xác định căn theo UTC, múi giờ nghiệp vụ hay một offset cụ thể. Ví dụ báo cáo ngày theo múi giờ Việt Nam cần căn theo đầu ngày tại `Asia/Ho_Chi_Minh`; dùng epoch UTC mà không đổi timezone có thể làm ngày nghiệp vụ bắt đầu lúc 07:00 theo giờ địa phương.

Nên lưu timestamp chuẩn hóa và chỉ áp dụng timezone tại lớp gán window hoặc trình bày theo hợp đồng rõ ràng. Cần xét thay đổi giờ mùa hè ở các khu vực có DST; Việt Nam hiện không áp dụng DST, nhưng dữ liệu đa quốc gia có thể có.

## 3. Cửa sổ trượt (sliding window)

Sliding window có độ dài `W` và bước dịch `S` (*slide/advance*). Khi `S < W`, các window chồng lấn; một event có thể thuộc nhiều window. Khi `S = W`, cách phân vùng tương đương tumbling windows nếu cùng alignment.

Ví dụ window dài 10 phút, dịch mỗi 5 phút:

```mermaid
flowchart LR
    W1["10:00–10:10"]
    W2["10:05–10:15"]
    W3["10:10–10:20"]
    W4["10:15–10:25"]
```

Event lúc 10:07 thuộc cả `[10:00,10:10)` và `[10:05,10:15)`. Đây là hành vi mong muốn khi cần tính “10 phút gần nhất, cập nhật mỗi 5 phút”.

### 3.1. Công thức gán sliding window

Gọi `W` là window size, `S` là slide và `o` là offset. Các window có điểm bắt đầu:

\[
start_k=o+kS
\]

Event timestamp `t` thuộc mọi window thỏa:

\[
start_k\leq t < start_k+W
\]

Do đó, một event có thể được gán vào nhiều window. Với kích thước và slide cố định, số window tối đa cho một event xấp xỉ:

\[
N_{windows}=\left\lceil\frac{W}{S}\right\rceil
\]

Ví dụ `W=10 phút`, `S=3 phút`: một event có thể thuộc tối đa 4 window.

### 3.2. Ví dụ cụ thể

Với `W=10 phút`, `S=5 phút`, offset 00:00:

| Event time | Các window chứa event |
| --- | --- |
| 10:02 | 10:00–10:10, 09:55–10:05? |
| 10:07 | 10:00–10:10, 10:05–10:15 |
| 10:12 | 10:05–10:15, 10:10–10:20 |

Ở dòng 10:02, window `[09:55,10:05)` cũng chứa event vì window bắt đầu theo bội số 5 phút và kết thúc sau 10:02. Ví dụ này cho thấy cần xét cả window bắt đầu trước event; chỉ lấy window bắt đầu gần nhất sẽ bỏ sót một số window chồng lấn.

### 3.3. Chi phí của overlap

Sliding window tăng chi phí so với tumbling window:

- Một event có thể cập nhật nhiều window state.
- Số phép aggregate và số kết quả tăng.
- State cần được giữ lâu hơn, đặc biệt khi window size lớn.
- Event đến trễ có thể cập nhật nhiều window đang còn allowed lateness.

Nếu `W=60 phút`, `S=1 phút`, một event có thể tham gia tới 60 window. Cần đánh giá chi phí CPU, state và output trước khi chọn slide quá nhỏ.

### 3.4. Khi nào dùng sliding window?

- Tính số request trong 5 phút gần nhất, cập nhật mỗi 30 giây.
- Theo dõi doanh thu 15 phút gần nhất, làm mới mỗi phút.
- Phát hiện burst hoặc bất thường trong một khoảng thời gian di động.
- Tạo rolling average/rolling sum cho telemetry.

Nếu yêu cầu là “mỗi phút tính tổng riêng của phút đó”, tumbling window thường đơn giản và ít tốn state hơn. Nếu yêu cầu là “luôn nhìn lại N phút vừa qua”, sliding window phù hợp hơn.

## 4. Cửa sổ phiên (session window)

Session window nhóm các event của cùng một key thành một phiên hoạt động. Một session tiếp tục khi event mới đến trước khi hết **khoảng im lặng (inactivity gap)**. Khi không có event mới trong khoảng gap, session được xem là đã kết thúc theo event time.

Ví dụ theo `userId`, inactivity gap 30 phút:

```mermaid
flowchart LR
    E1["09:00 login"] --> E2["09:05 view"]
    E2 --> E3["09:22 click"]
    E3 --> GAP["Không có event > 30 phút"]
    GAP --> E4["10:10 login: session mới"]
```

Các event 09:00, 09:05 và 09:22 thuộc cùng session vì khoảng cách giữa các event liên tiếp nhỏ hơn 30 phút. Event 10:10 bắt đầu session mới vì khoảng cách từ 09:22 vượt gap.

### 4.1. Session được xác định theo key

Thông thường session window được tính riêng cho mỗi key:

```text
user-1: 09:00, 09:05, 09:22, 10:10
user-2: 09:02, 09:40, 09:45
```

Với gap 30 phút:

- `user-1`: session `[09:00,09:52)` và `[10:10,10:40)`.
- `user-2`: session `[09:02,09:32)` và `[09:40,10:15)`.

Ở đây end được minh họa bằng `lastEventTime + gap`. Quy ước nhập session trong bài là hai event thuộc cùng session khi khoảng cách giữa chúng **nhỏ hơn** gap; nếu khoảng cách bằng hoặc lớn hơn gap thì mở session mới. Một số engine có chi tiết biên hoặc cách biểu diễn khác, vì vậy phải xác nhận semantics khi triển khai.

### 4.2. Session có độ dài động

Khác fixed/sliding window, session không có độ dài cố định trước. Một phiên có thể kéo dài vài phút hoặc nhiều giờ nếu liên tục có event trong gap. Do đó:

- Không thể xác định end cuối cùng chỉ từ event đầu tiên.
- State phải được giữ đến khi session đủ điều kiện đóng.
- Một key hoạt động liên tục có thể tạo session rất dài.
- Event đến trễ có thể mở rộng session đã hình thành hoặc nối hai session trước đó.

### 4.3. Late event có thể hợp nhất session

Giả sử gap là 10 phút và cùng một user có các event:

```text
10:00, 10:18
```

Theo dữ liệu hiện có, có hai session vì khoảng cách là 18 phút. Nếu event đến trễ lúc 10:09, các khoảng cách liên tiếp là 9 phút và 9 phút; cả ba event có thể tạo thành một session duy nhất. Engine hỗ trợ session merging phải gộp state của hai session cũ và cập nhật kết quả đã phát nếu cần.

Đây là lý do session windows cần chính sách late data rõ ràng. Nếu kết quả session đã được gửi ra ngoài và không thể sửa, hệ thống cần phát correction/retraction, lưu phiên bản kết quả hoặc chấp nhận bỏ event quá trễ.

## 5. So sánh ba loại window

| Tiêu chí | Fixed/tumbling | Sliding | Session |
| --- | --- | --- | --- |
| Cách xác định | Khoảng thời gian cố định, không chồng lấn | Khoảng cố định, dịch theo slide | Khoảng hoạt động, ngăn bởi inactivity gap |
| Kích thước | Cố định | Cố định | Thay đổi theo event |
| Chồng lấn | Không | Có nếu `slide < size` | Có thể merge khi late event nối các phiên |
| Event thuộc bao nhiêu window | Một window cho mỗi key/assigner | Có thể nhiều window | Một session hiện hành cho key, có thể được mở rộng/merge |
| State lifecycle | Dễ dự đoán theo ranh giới | Nhiều state hơn do overlap | Phụ thuộc thời điểm event cuối và gap |
| Ví dụ | Doanh thu mỗi phút | Request trong 5 phút gần nhất, cập nhật mỗi 30 giây | Phiên truy cập của người dùng |
| Rủi ro chính | Boundary effect | Chi phí state/compute tăng | Session dài, merge và late event |

### 5.1. Chọn theo câu hỏi nghiệp vụ

| Câu hỏi | Window phù hợp |
| --- | --- |
| “Mỗi phút có bao nhiêu đơn?” | Fixed 1 phút |
| “Trong 10 phút gần nhất, cứ 1 phút cập nhật một lần?” | Sliding size 10 phút, slide 1 phút |
| “Một người dùng hoạt động trong phiên nào?” | Session theo userId với inactivity gap |
| “Thiết bị gửi dữ liệu theo từng chu kỳ 5 giây, cần tổng hợp từng chu kỳ?” | Fixed 5 giây nếu cần bucket rời nhau |
| “Phát hiện số request tăng bất thường trong khoảng 2 phút gần nhất?” | Sliding 2 phút với slide phù hợp độ nhạy |

## 6. Event time, ingestion time và processing time

Window chỉ có ý nghĩa khi biết timestamp nào được dùng để gán event.

- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp trong dữ liệu.
- **Ingestion time:** thời điểm hệ thống tiếp nhận event ở ranh giới ingest.
- **Processing time:** thời điểm operator xử lý event trên worker.

Ví dụ một thiết bị ghi nhận nhiệt độ lúc 10:00:00 nhưng mạng gián đoạn, đến hệ thống lúc 10:02:00 và được xử lý lúc 10:02:05. Ba timestamp khác nhau:

| Loại thời gian | Giá trị |
| --- | --- |
| Event time | 10:00:00 |
| Ingestion time | 10:02:00 |
| Processing time | 10:02:05 |

Nếu window theo event time, event thuộc khoảng chứa 10:00. Nếu window theo processing time, nó thuộc khoảng chứa 10:02:05. Hai kết quả có thể khác nhau đáng kể khi mạng chậm hoặc dữ liệu được replay.

### 6.1. Khi nào dùng từng loại thời gian?

| Time basis | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Event time | Báo cáo theo thời điểm nghiệp vụ, dữ liệu có thể đến trễ/sai thứ tự | Cần watermark và xử lý late events |
| Ingestion time | Muốn phân tích thời điểm hệ thống tiếp nhận dữ liệu | Không phản ánh chính xác lúc sự kiện xảy ra |
| Processing time | Giám sát tải và phản hồi theo đồng hồ worker | Kết quả nhạy với scheduling, queue và tốc độ máy |

Với analytics nghiệp vụ, event time thường quan trọng hơn vì sự kiện đến trễ vẫn nên được tính vào thời điểm thực tế của nó. Với vận hành hệ thống, processing time và ingestion time cũng quan trọng để đo queue lag và sức khỏe pipeline.

### 6.2. Clock skew và timestamp không đáng tin cậy

Event time có thể sai nếu đồng hồ thiết bị lệch, timestamp thiếu timezone hoặc producer phát timestamp tương lai. Nên xác định:

- Timestamp được chuẩn hóa về UTC hay giữ timezone nguồn?
- Có giới hạn event time tương lai/quá khứ không?
- Nguồn nào được tin cậy để tạo timestamp?
- Event không có timestamp hoặc timestamp không hợp lệ đi vào nhánh lỗi nào?
- Có cần lưu cả `eventTime` và `ingestionTime` để điều tra không?

Không nên âm thầm thay timestamp lỗi bằng processing time nếu điều đó làm sai báo cáo nghiệp vụ; hãy ghi rõ fallback và metric.

## 7. Watermark và dữ liệu đến trễ

Với event time, event có thể đến không theo thứ tự. Watermark là một ước lượng về tiến độ event time của nguồn hoặc operator, dùng để quyết định khi nào một window đủ điều kiện phát kết quả theo chính sách.

Ví dụ:

```mermaid
flowchart LR
    E["Events by event time"] --> W["Window state"]
    WM["Watermark advances"] --> TRIGGER["Window trigger"]
    W --> TRIGGER
    TRIGGER --> RESULT["Emit result"]
    LATE["Late event"] --> POLICY["Allowed lateness / side output"]
    POLICY --> RESULT
```

Watermark không chứng minh tuyệt đối rằng không còn event cũ hơn. Nó là tiến độ được suy ra theo đặc tính nguồn, partition và cấu hình runtime. Một event có event time nhỏ hơn watermark vẫn có thể đến sau.

### 7.1. Allowed lateness

Sau khi watermark vượt `windowEnd`, engine có thể phát kết quả chính. **Allowed lateness** quy định khoảng thời gian state tiếp tục được giữ để chấp nhận event đến trễ và cập nhật window.

Ví dụ:

- Window: `[10:00,10:01)`.
- Watermark vượt 10:01, kết quả ban đầu được phát.
- Allowed lateness: 30 giây.
- Event có timestamp 10:00:50 đến lúc watermark là 10:01:20: có thể được chấp nhận và làm kết quả cập nhật nếu engine/policy hỗ trợ.
- Sau thời điểm cleanup theo cấu hình, event đến muộn hơn có thể bị bỏ hoặc chuyển sang late-data stream.

Chi tiết thời điểm cleanup và xử lý event đúng ranh giới phụ thuộc engine. Phải kiểm tra semantics thực tế thay vì chỉ dựa trên tên cấu hình.

### 7.2. Early, on-time và late trigger

Một window có thể phát nhiều kết quả:

- **Early firing:** phát provisional result trước khi watermark tới cuối window, ví dụ theo processing-time timer hoặc đủ số event.
- **On-time firing:** phát khi watermark cho biết window đã đến thời điểm hoàn tất theo chính sách.
- **Late firing:** phát correction/update khi event đến trễ trong allowed lateness.

Downstream cần biết kết quả là provisional hay final. Nếu sink chỉ hỗ trợ append và không thể sửa bản ghi cũ, có thể phát các phiên bản có `windowId` và `revision`, hoặc gửi correction event.

### 7.3. Late event với từng loại window

| Window | Ảnh hưởng có thể xảy ra |
| --- | --- |
| Fixed | Cập nhật aggregate của bucket cũ nếu state còn được giữ |
| Sliding | Cập nhật nhiều window chồng lấn cùng lúc |
| Session | Mở rộng session hoặc merge hai session nếu event nối được khoảng cách |

Late event trong sliding window có thể tốn kém hơn vì một event đã thuộc nhiều window ngay cả khi đến đúng hạn. Với session, merge có thể làm thay đổi ranh giới và danh tính session đã phát trước đó.

## 8. Trigger, aggregation và vòng đời state

Window assigner chỉ gán event. Để tạo kết quả, engine cần một hàm tổng hợp và trigger.

### 8.1. Các kiểu aggregation

- **Count:** đếm số event.
- **Sum:** cộng giá trị số.
- **Min/Max:** lấy cực trị.
- **Average:** thường giữ sum và count thay vì lưu toàn bộ event.
- **Distinct count:** cần cấu trúc state phù hợp, có thể tốn bộ nhớ đáng kể.
- **Custom process:** giữ state nghiệp vụ và phát nhiều kết quả theo trigger.

Với aggregate có thể cập nhật tăng dần, engine thường giữ state gọn hơn so với lưu toàn bộ event. Tuy nhiên, nếu cần correction khi late event đến, aggregate phải hỗ trợ cập nhật sau khi đã phát kết quả.

### 8.2. Window lifecycle

Một window có thể đi qua:

1. **Created:** event đầu tiên làm window có state.
2. **Accumulating:** event tiếp tục được thêm vào.
3. **Early emitted:** phát kết quả tạm thời nếu trigger yêu cầu.
4. **On-time emitted:** watermark/trigger đạt điều kiện.
5. **Late update:** event trong allowed lateness cập nhật state và có thể phát correction.
6. **Cleaned up:** state bị xóa khi hết thời gian giữ.

Không phải engine nào cũng có đủ mọi bước hoặc gọi chúng bằng cùng tên. Đây là mô hình lifecycle khái niệm để thiết kế state và sink.

### 8.3. State và bộ nhớ

State window có thể tăng theo:

- Số key hoạt động.
- Số window đang mở trên mỗi key.
- Kích thước window và allowed lateness.
- Số event hoặc kích thước aggregate state.
- Mức độ overlap của sliding windows.
- Số session chưa đóng và session dài bất thường.

Các biện pháp kiểm soát:

- Dùng incremental aggregation thay vì lưu toàn bộ event khi có thể.
- Đặt retention/allowed lateness phù hợp với yêu cầu dữ liệu trễ.
- Theo dõi key cardinality và hot keys.
- Giới hạn session gap hoặc phát hiện session kéo dài bất thường theo nghiệp vụ.
- Partition theo key và tránh một key quá nóng làm nghẽn worker.
- Có checkpoint/recovery cho state lớn và window đang mở.

## 9. Java 17: gán fixed và sliding windows

Ví dụ sau dùng epoch milliseconds và khoảng nửa mở `[start,end)`. `fixedWindow` trả về đúng một window; `slidingWindows` trả về tất cả window chồng lấn chứa timestamp.

```java
import java.util.ArrayList;
import java.util.List;

public class TimeWindowAssignment {
    record Window(long startInclusive, long endExclusive) {}

    static Window fixedWindow(long timestamp, long size, long offset) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        long index = Math.floorDiv(timestamp - offset, size);
        long start = Math.addExact(offset, Math.multiplyExact(index, size));
        long end = Math.addExact(start, size);
        return new Window(start, end);
    }

    static List<Window> slidingWindows(
        long timestamp,
        long size,
        long slide,
        long offset
    ) {
        if (size <= 0 || slide <= 0) {
            throw new IllegalArgumentException("size and slide must be positive");
        }

        long latestStart = Math.addExact(
            offset,
            Math.multiplyExact(Math.floorDiv(timestamp - offset, slide), slide)
        );

        List<Window> result = new ArrayList<>();
        for (long start = latestStart; ; start = Math.subtractExact(start, slide)) {
            long end = Math.addExact(start, size);
            if (timestamp >= end) {
                break;
            }
            if (timestamp >= start) {
                result.add(new Window(start, end));
            }
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        long minute = 60_000L;
        long timestamp = 10 * minute + 7_000L;

        System.out.println("Fixed: " + fixedWindow(timestamp, minute, 0));
        System.out.println("Sliding: " + slidingWindows(
            timestamp, 10 * minute, 5 * minute, 0));
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac TimeWindowAssignment.java
java TimeWindowAssignment
```

Với timestamp 10 phút 7 giây sau epoch minh họa, fixed window là bucket một phút chứa timestamp; sliding windows là các khoảng 10 phút bắt đầu tại các bội số 5 phút và chứa timestamp đó. Trong ứng dụng thực tế, `timestamp`, `size`, `slide` và `offset` phải cùng đơn vị; với epoch milliseconds, mọi duration cũng phải được đổi sang milliseconds.

**Giới hạn:** code minh họa phép gán theo timestamp và không triển khai watermark, trigger, allowed lateness, state backend hoặc timezone nghiệp vụ. Cần kiểm tra miền giá trị để tránh overflow khi trừ timestamp/offset hoặc tính window end ở gần giới hạn `long`.

## 10. Java 17: gom session theo key

Ví dụ sau gom các event đã có trong một tập hữu hạn. Event được nhóm theo `userId`, sắp xếp theo event time rồi nối vào cùng session nếu khoảng cách với event trước nhỏ hơn inactivity gap. End của session là `lastEventTime + gap` theo quy ước của bài.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SessionWindowAssignment {
    record Event(String userId, Instant eventTime, String type) {}
    record Session(String userId, Instant start, Instant end, List<Event> events) {}

    static List<Session> assign(List<Event> input, Duration gap) {
        if (gap.isNegative() || gap.isZero()) {
            throw new IllegalArgumentException("gap must be positive");
        }

        Map<String, List<Event>> byUser = new HashMap<>();
        for (Event event : input) {
            byUser.computeIfAbsent(event.userId(), ignored -> new ArrayList<>())
                .add(event);
        }

        List<Session> sessions = new ArrayList<>();
        for (var entry : byUser.entrySet()) {
            List<Event> events = entry.getValue();
            events.sort(Comparator.comparing(Event::eventTime));

            List<Event> current = new ArrayList<>();
            Instant start = null;
            Instant last = null;

            for (Event event : events) {
                if (current.isEmpty()) {
                    current.add(event);
                    start = event.eventTime();
                    last = event.eventTime();
                    continue;
                }

                Duration idle = Duration.between(last, event.eventTime());
                if (idle.compareTo(gap) < 0) {
                    current.add(event);
                    last = event.eventTime();
                } else {
                    sessions.add(new Session(entry.getKey(), start,
                        last.plus(gap), List.copyOf(current)));
                    current = new ArrayList<>();
                    current.add(event);
                    start = event.eventTime();
                    last = event.eventTime();
                }
            }

            if (!current.isEmpty()) {
                sessions.add(new Session(entry.getKey(), start,
                    last.plus(gap), List.copyOf(current)));
            }
        }

        sessions.sort(Comparator.comparing(Session::start));
        return List.copyOf(sessions);
    }

    public static void main(String[] args) {
        List<Event> events = List.of(
            new Event("u-1", Instant.parse("2026-12-06T02:00:00Z"), "login"),
            new Event("u-1", Instant.parse("2026-12-06T02:05:00Z"), "view"),
            new Event("u-1", Instant.parse("2026-12-06T02:22:00Z"), "click"),
            new Event("u-1", Instant.parse("2026-12-06T03:10:00Z"), "login")
        );

        assign(events, Duration.ofMinutes(30)).forEach(System.out::println);
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac SessionWindowAssignment.java
java SessionWindowAssignment
```

Với gap 30 phút, ba event đầu tạo một session; event lúc 03:10Z bắt đầu session mới. Code sắp xếp toàn bộ event đầu vào nên chỉ phù hợp minh họa tập hữu hạn hoặc một batch đã được chốt.

**Giới hạn:** đây chưa phải session window engine streaming. Runtime thật phải quản lý event đến trễ, watermark, session merge, timer, checkpoint, state TTL và kết quả đã phát. Nếu event đến sau khi session đã cleanup, nó có thể bị xử lý theo late-data policy thay vì sửa session cũ.

## 11. Chọn window theo yêu cầu hệ thống

Trước khi chọn, hãy trả lời:

1. Câu hỏi nghiệp vụ cần bucket rời nhau, rolling horizon hay phiên hoạt động?
2. Timestamp nào là nguồn chân lý: event time, ingestion time hay processing time?
3. Kết quả cần phát một lần khi đóng window hay cần cập nhật provisional liên tục?
4. Dữ liệu trễ tối đa bao lâu và có được sửa kết quả đã phát không?
5. Có bao nhiêu key hoạt động đồng thời và key nào có thể trở thành hot key?
6. Sliding overlap làm tăng state/compute bao nhiêu lần?
7. Session gap có phản ánh đúng khái niệm “ngừng hoạt động” của nghiệp vụ không?
8. Khi restart, state window và timer được khôi phục ra sao?

### 11.1. Ví dụ quyết định

| Yêu cầu | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Tổng số giao dịch theo từng phút | Tumbling 1 phút | Bucket rời nhau, dễ đối soát |
| Trung bình nhiệt độ 10 phút gần nhất, cập nhật mỗi phút | Sliding 10 phút / 1 phút | Rolling horizon có overlap |
| Thời gian một người dùng hoạt động liên tục trên ứng dụng | Session theo user, gap theo nghiệp vụ | Phiên phụ thuộc khoảng im lặng |
| Đếm request trong 60 giây gần nhất để cảnh báo burst | Sliding hoặc rolling counter | Cần phản ánh cửa sổ di động |
| Tổng hợp sự kiện theo ngày địa phương | Fixed 1 ngày với timezone rõ | Ranh giới theo lịch nghiệp vụ |

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng processing time cho báo cáo event time | Event đến trễ bị tính sang bucket sai | Gán window theo event timestamp và xử lý watermark |
| Không định nghĩa `[start,end)` | Event ở ranh giới có thể bị đếm trùng hoặc bỏ sót | Công bố quy tắc boundary rõ ràng |
| Chỉ gán sliding event vào window gần nhất | Bỏ sót các window chồng lấn | Tạo mọi window thỏa `start <= t < end` |
| Chọn slide quá nhỏ | Tăng state, CPU và output | Tính overlap `ceil(W/S)` và benchmark |
| Coi session gap là window size cố định | Session end sai khi có event tiếp theo | Gia hạn end theo event cuối |
| Không xử lý late event nối hai session | Kết quả session bị tách sai | Hỗ trợ merge/correction hoặc quy định late policy |
| Xóa state ngay khi phát on-time result | Không thể sửa kết quả trong allowed lateness | Giữ state đến cleanup time |
| Nhầm watermark với bảo đảm không còn late event | Bỏ dữ liệu đến trễ hợp lệ | Theo dõi late events và allowed lateness |
| Không phân vùng state theo key | Event của hai người dùng có thể bị gom chung | Dùng key đúng nghiệp vụ |
| Không giới hạn key/session state | Bộ nhớ tăng khi nhiều key hoặc session kéo dài | TTL, state backend, hot-key handling và monitoring |

## 13. Quan sát và kiểm thử window

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `active_windows` | Số window đang giữ state |
| `window_state_bytes` | Bộ nhớ state window |
| `window_events_total` | Số event được gán vào window |
| `window_firing_total{type}` | Số early/on-time/late firing |
| `window_late_events_total` | Số event đến trễ |
| `watermark_lag_seconds` | Độ trễ watermark theo định nghĩa engine |
| `window_cleanup_total` | Số window state đã cleanup |
| `session_merge_total` | Số lần session được merge |
| `session_duration_seconds` | Độ dài session |
| `window_result_revision` | Phiên bản kết quả nếu sink hỗ trợ correction |

Đây là tên metric minh họa. Không dùng `userId` hoặc `deviceId` riêng lẻ làm metric label nếu cardinality cao; dùng log/trace cho key cụ thể.

### 13.1. Kịch bản kiểm thử

1. Event đúng bằng `windowStart` được đưa vào window.
2. Event đúng bằng `windowEnd` không thuộc window trước theo quy ước nửa mở.
3. Sliding event được gán vào mọi window chồng lấn cần thiết.
4. Timestamp âm/trước epoch và offset khác 0 được gán đúng.
5. Event đến sai thứ tự nhưng vẫn nằm trong allowed lateness được xử lý đúng.
6. Event đến sau cleanup được drop hoặc đưa sang late-data branch theo policy.
7. Session event cách nhau nhỏ hơn gap được nối; cách nhau bằng hoặc lớn hơn gap tạo session mới theo quy ước bài.
8. Late event nối hai session cũ tạo merge/correction đúng nếu engine hỗ trợ.
9. Hai key khác nhau không chia sẻ window/session state.
10. Restart khôi phục window state, watermark và timer theo checkpoint.

## 14. Bài tập thực hành

### Bài 1: fixed window và boundary

Fixed window size 5 phút, offset 00:00, quy ước `[start,end)`. Xác định window cho các event:

```text
10:04:59.999
10:05:00.000
10:09:59.999
10:10:00.000
```

### Bài 2: sliding window

Sliding window size 12 phút, slide 4 phút, offset 00:00. Event đến lúc 10:10.

1. Liệt kê tất cả window chứa event.
2. Một event có thể thuộc tối đa bao nhiêu window?
3. So sánh chi phí state với tumbling window 12 phút.

### Bài 3: session window

Một user có event time:

```text
09:00, 09:05, 09:22, 10:10, 10:25
```

Inactivity gap là 30 phút. Hãy xác định session và end time theo quy ước end = last event + gap; khoảng cách đúng bằng gap mở session mới.

### Bài 4: late event merge session

Gap là 10 phút. Một user có hai event 10:00 và 10:18 nên ban đầu được gán thành hai session. Event 10:09 đến trễ trong allowed lateness.

1. Sau khi nhận event trễ, các event có thể thuộc bao nhiêu session?
2. Vì sao engine có thể phải merge state?
3. Nếu kết quả session cũ đã phát, sink cần hỗ trợ điều gì?

### Bài 5: chọn time basis

Event xảy ra lúc 10:00, ingest lúc 10:03 và được xử lý lúc 10:03:02.

1. Event thuộc window nào nếu dùng event time?
2. Điều gì thay đổi nếu dùng processing time?
3. Loại thời gian nào phù hợp hơn cho báo cáo doanh thu theo thời điểm giao dịch? Vì sao?

### Bài 6: watermark và allowed lateness

Window `[10:00,10:01)` đã phát on-time result khi watermark vượt 10:01. Allowed lateness là 20 giây. Event timestamp 10:00:50 đến khi watermark là 10:01:15.

1. Event có thể được chấp nhận không?
2. Kết quả window có thể thay đổi như thế nào?
3. Điều gì xảy ra nếu event đến sau thời điểm cleanup?

### Đáp án tham khảo

- **Bài 1:** 10:04:59.999 thuộc `[10:00,10:05)`; 10:05:00.000 thuộc `[10:05,10:10)`; 10:09:59.999 thuộc `[10:05,10:10)`; 10:10:00.000 thuộc `[10:10,10:15)`.
- **Bài 2:** Các window bắt đầu tại 09:... theo bội số 4 phút và chứa 10:10 là `[10:00,10:12)`, `[10:04,10:16)`, `[10:08,10:20)`. Một event thuộc tối đa `ceil(12/4)=3` window. Sliding cần cập nhật nhiều state hơn tumbling; event có thể đóng góp vào ba aggregate thay vì một.
- **Bài 3:** Session 1 gồm 09:00, 09:05, 09:22; end = 09:52. Session 2 gồm 10:10, 10:25; end = 10:55. Khoảng cách 09:22→10:10 là 48 phút nên mở phiên mới; 10:10→10:25 là 15 phút nên cùng phiên.
- **Bài 4:** Event 10:09 cách event 10:00 là 9 phút và cách 10:18 là 9 phút; cả ba có thể trở thành một session `[10:00,10:28)`. Engine phải merge state của hai session cũ. Sink cần hỗ trợ correction/retraction, revision hoặc upsert theo session identity.
- **Bài 5:** Nếu event time, event thuộc window chứa 10:00. Nếu processing time, event thuộc window chứa 10:03:02. Báo cáo doanh thu theo thời điểm giao dịch nên dùng event time, kèm watermark/late-event policy.
- **Bài 6:** Event đến 15 giây sau mốc 10:01 và nằm trong allowed lateness 20 giây nên có thể được chấp nhận theo policy. Aggregate có thể phát late update/correction. Sau cleanup, state có thể đã bị xóa; event cần được drop, side-output hoặc xử lý bù theo hợp đồng.

## Tổng kết

Fixed/tumbling windows chia timeline thành bucket cố định, không chồng lấn; sliding windows tạo các khoảng chồng lấn để biểu diễn rolling horizon; session windows gom event theo hoạt động và khoảng im lặng, nên có độ dài động và có thể merge khi event đến trễ. Việc chọn window phải gắn với timestamp được dùng, quy ước boundary, key, trigger, watermark, allowed lateness và vòng đời state. Window xác định event thuộc nhóm nào; trigger quyết định khi nào phát kết quả. Khi thiết kế đúng cả hai, pipeline có thể cân bằng độ mới của kết quả, tính đầy đủ dữ liệu, chi phí state và khả năng xử lý event đến sai thứ tự.
