# Giới hạn trạng thái của phép ghép và phát hiện mẫu liên tiếp

Một pipeline xử lý dữ liệu theo luồng nhận sự kiện liên tục từ nhiều nguồn. Khi cần **ghép** đơn hàng với thanh toán, bộ xử lý phải nhớ các đơn hàng chưa có thanh toán và các thanh toán đến trước bản ghi đơn hàng tương ứng. Khi cần **phát hiện mẫu liên tiếp**, chẳng hạn ba lần đăng nhập thất bại trong mười phút, bộ xử lý phải nhớ các lần thất bại trước đó và nhận biết sự kiện thành công có cắt đứt chuỗi hay không.

Giữ toàn bộ lịch sử trong `HashMap` hoặc `List` có thể giúp trả lời nhiều truy vấn, nhưng state sẽ tăng không giới hạn nếu luồng không kết thúc. Xóa tùy tiện các phần tử cũ để tiết kiệm RAM lại có thể khiến một phép ghép hợp lệ bị bỏ sót hoặc một chuỗi sự kiện được phát hiện sai. Vì vậy, **giới hạn trạng thái** không chỉ là tối ưu bộ nhớ: đó là quyết định về **hợp đồng thời gian, khả năng khớp trong tương lai, độ trễ và độ chính xác**.

Bài thuộc chương **Luồng sự kiện** của module **DATA_PROCESSING**. Nội dung liên hệ đến pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời phân biệt batch, streaming và xử lý phân tán, với các vấn đề trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao stream–stream join và phát hiện mẫu sự kiện (*complex event processing*, CEP) cần lưu **trạng thái xuyên nhiều bản ghi**.
2. Định nghĩa phạm vi ghép theo **khóa và khoảng thời gian**, cùng chính sách cho bản ghi đến sớm, đến muộn hoặc không có cặp khớp.
3. Phân biệt **event time**, **processing time**, watermark, độ trễ cho phép, TTL và thời điểm state được phép hết hạn.
4. Xác định khi nào có thể xóa state phía trái hoặc phía phải của interval join mà không bỏ mất một cặp hợp lệ.
5. Phân biệt mẫu **liên tiếp nghiêm ngặt**, mẫu cho phép bỏ qua sự kiện xen giữa, các trường hợp khớp chồng nhau và timeout.
6. Ước lượng kích thước state từ tốc độ đầu vào, số khóa phân biệt, độ trễ, số cửa sổ và số nhánh khớp dở.
7. Viết ví dụ Java 17 dùng `Map`, `List`, `Deque` và watermark để minh họa giới hạn state.
8. Chọn phản ứng an toàn khi state vượt dung lượng và thiết kế checkpoint, retry, quan sát, kiểm thử cho batch/streaming/phân tán.

## 2. Hai bài toán phải nhớ quá khứ

### 2.1. Ghép hai luồng sự kiện

Giả sử nguồn A phát `OrderPlaced(orderId, eventTime)` và nguồn B phát `PaymentCaptured(orderId, eventTime)`. Hợp đồng nghiệp vụ:

> Chỉ ghép một thanh toán với một đơn hàng khi cùng `orderId` và thanh toán xảy ra từ thời điểm tạo đơn đến tối đa năm phút sau đó.

Điều kiện:

```text
order.orderId = payment.orderId
AND order.eventTime <= payment.eventTime
AND payment.eventTime <= order.eventTime + 5 phút
```

Một payment có thể đến **trước** order tại worker vì hai nguồn/partition có độ trễ khác nhau, dù `payment.eventTime` sau `order.eventTime`. Nếu bỏ payment ngay khi chưa thấy order, hệ thống có thể mất một cặp ghép hợp lệ.

### 2.2. Phát hiện chuỗi sự kiện

Nguồn đăng nhập phát `LoginAttempt(userId, outcome, eventTime)`. Hợp đồng minh họa:

> Phát cảnh báo khi một người dùng có ba lần đăng nhập **FAILED liên tiếp** trong tối đa mười phút, theo thứ tự thời gian sự kiện. Một lần `SUCCESS` nằm giữa các lần đó sẽ cắt đứt chuỗi. Trong một đợt thất bại liên tục, chỉ phát một cảnh báo; khi chuỗi hết hạn hoặc có SUCCESS thì cho phép bắt đầu đợt mới.

```text
Alice: FAILED 10:01 -> FAILED 10:03 -> FAILED 10:05
       => ALERT

Bob:   FAILED 10:01 -> SUCCESS 10:02 -> FAILED 10:03
       => CHƯA ALERT
```

Bộ xử lý không thể đánh giá một sự kiện đơn lẻ mà không biết các lần trước. Nhưng cũng **không cần giữ mọi lần đăng nhập kể từ khi tài khoản được tạo**: nếu hợp đồng chỉ quan tâm mười phút, có thể giữ trạng thái giới hạn theo horizon và chính sách phát cảnh báo.

## 3. Phân biệt state, cửa sổ, thời gian và tiến độ

| Khái niệm | Ý nghĩa trong phép ghép/mẫu liên tiếp | Không được nhầm với |
|---|---|---|
| **Keyed state** | Dữ liệu nhớ theo `orderId` hoặc `userId` | Một biến global chung cho mọi khóa |
| **Event time** | Thời điểm nghiệp vụ xảy ra sự kiện | Thời điểm worker nhận message |
| **Processing time** | Thời điểm code xử lý message | Thứ tự sự kiện nghiệp vụ |
| **Watermark** | Tín hiệu tiến độ event time để chốt/giải phóng state theo chính sách | Cam kết vật lý rằng không có sự kiện đến muộn |
| **Allowed lateness** | Quy định có thể tiếp nhận/cập nhật đối với sự kiện cũ đến muộn đến mức nào | Một công thức TTL dùng được cho mọi engine |
| **TTL** | Chính sách hết hạn state | Bằng chứng mọi match hợp lệ đã xuất hiện |
| **Join interval** | Khoảng thời gian giữa hai sự kiện được phép ghép | Kích thước cửa sổ tính tổng cố định |
| **Pattern horizon** | Khoảng thời gian tối đa từ đầu đến cuối một mẫu | Thời gian giữ mọi lịch sử của người dùng |
| **Checkpoint** | Mốc state và tiến độ nguồn có thể phục hồi | Ghi tạm một `HashMap` ra file |

### Một bản ghi có thể đến không theo thứ tự

| Thứ tự worker nhận | Loại | `eventTime` |
|---:|---|---|
| 1 | PaymentCaptured/O-7 | 10:04 |
| 2 | OrderPlaced/O-7 | 10:01 |
| 3 | PaymentCaptured/O-8 | 10:02 |

Nếu join chỉ so theo **thứ tự nhận**, O-7 có thể không được ghép dù cặp này hợp lệ theo event time. Nếu CEP xử lý chuỗi theo thứ tự nhận thay vì thứ tự đã được định nghĩa, SUCCESS đến muộn có thể không kịp cắt đứt ba FAILED trước đó.

**Phải chọn một trục thời gian và giữ nhất quán.** Event-time processing thường cần buffer/sắp sự kiện đến muộn cho đến khi watermark cho phép đưa ra quyết định. Processing-time processing có thể đơn giản hơn nhưng kết quả có thể khác khi replay, khi backlog thay đổi hoặc khi job tăng số worker.

## 4. Giới hạn state của interval join

Xét điều kiện `orderTime <= paymentTime <= orderTime + 5 phút`. Ta giữ hai dạng trạng thái theo `orderId`:

```text
ordersById[orderId]   -> các OrderPlaced chưa hết cơ hội match
paymentsById[orderId] -> các PaymentCaptured chưa hết cơ hội match
```

Khi nhận order, tìm những payment đã lưu có khóa tương ứng và nằm trong interval. Khi nhận payment, tìm những order đã lưu thỏa interval. Một cặp có thể được phát **khi sự kiện thứ hai được nhận**, bất kể phía nào đến trước.

### 4.1. Không thể dùng TTL năm phút theo đồng hồ worker một cách mù quáng

Giả sử order có event time 10:00, nhưng worker chỉ nhận nó lúc 10:20 do nguồn tắc nghẽn. Payment có event time 10:03 có thể đến lúc 10:22. Nếu tính TTL đơn giản từ lúc worker nhận order đến 10:21, order đã bị xóa trước khi payment đến. Khoảng cách **processing time** không chứng minh hai event không khớp về **event time**.

Ngược lại, nếu chỉ đợi đúng năm phút event time nhưng watermark của luồng thanh toán bị treo, xóa state cũng chưa an toàn theo chính sách tiếp nhận sự kiện muộn. Watermark và allowed lateness phải được đưa vào quyết định.

### 4.2. Quy tắc xóa mỗi phía

Giả sử watermark `W_order` và `W_payment` có ngữ nghĩa: **sự kiện mới thuộc luồng tương ứng có eventTime không lớn hơn watermark bị xem là quá muộn và không được ghép theo đường thông thường**. Cho phép ghép tại cả hai đầu mút của interval năm phút.

| Bản ghi đang lưu | Sự kiện đối diện nào vẫn có thể match? | Khi nào có thể giải phóng? |
|---|---|---|
| Order tại `tO` | Payment có thời điểm `[tO, tO+5m]` | Khi `W_payment >= tO+5m` |
| Payment tại `tP` | Order có thời điểm `[tP-5m, tP]` | Khi `W_order >= tP` |

Đây là điểm dễ nhầm: **expiry của state order phụ thuộc tiến độ phía payment**; expiry của state payment phụ thuộc tiến độ phía order. Không được dùng watermark của chính phía đang giữ bản ghi để suy rằng luồng bên kia không thể gửi sự kiện khớp nữa.

Nếu một framework có chính sách **tiếp nhận sự kiện trễ sau watermark thêm `L`**, ranh giới dọn state phải được điều chỉnh theo chính sách đó. Ví dụ, một mô hình bảo thủ có thể giữ order cho đến khi watermark payment vượt hạn ghép **cộng phần lateness mà framework còn chấp nhận**. Chi tiết dấu `<`, `<=`, thời điểm timer nổ và định nghĩa lateness phải bám đúng engine; không tự áp công thức này như một API của mọi framework.

### Ví dụ timeline

```text
event time: 10:00      10:03       10:05       10:08
             |-----------|------------|-----------|
Order O-7    ●
Payment P-1              ●   MATCH với O-7
Hết phạm vi                           ↑
Payment P-2                                      ● NO MATCH
```

Khi watermark payment đã đạt 10:05 và hệ thống không tiếp nhận payment có event time `<= 10:05` nữa, order tại 10:00 không còn khả năng tạo match mới và có thể bị dọn. Nếu watermark payment mới chỉ đạt 10:02, không được xóa order chỉ vì đồng hồ worker đang là 10:30.

### 4.3. Inner join và outer join khác nhau

Với **inner join**, một order không có payment trong khoảng thời gian sẽ không tạo cặp đầu ra. Với **left outer join** “mọi order phải có kết quả kể cả không thanh toán”, hệ thống phải quyết định **khi nào đủ an toàn để kết luận không có payment**.

Phát ngay `(order, null)` lúc nhận order là kết quả tạm thời nếu payment có thể đến sau. Một số framework hỗ trợ phát kết quả tạm rồi cập nhật/retract; framework khác đợi đến khi phạm vi thời gian được watermark xác nhận đã kết thúc. Phải định nghĩa thời điểm công bố, kết quả cuối và khả năng cập nhật ở sink.

### 4.4. Match nhiều-nhiều và khử trùng lặp

Nếu một `orderId` có hai order event và ba payment event thỏa điều kiện, phép join có thể tạo nhiều cặp. **Giới hạn state không thay đổi ngữ nghĩa cardinality.** Nếu nghiệp vụ chỉ cho phép một OrderPlaced hoặc một PaymentCaptured hợp lệ, hãy kiểm tra unique key hoặc dedup trước join; không dùng `Map<String, Event>` ghi đè âm thầm để “giảm state”.

Khi cùng một payment message được phát lại, output join có thể bị phát lặp. Chặn trùng bằng ID sự kiện, khóa cặp `(orderEventId, paymentEventId)` hoặc idempotency ở sink theo hợp đồng. Watermark và TTL **không tự tạo exactly-once**.

## 5. Giới hạn state của mẫu liên tiếp (CEP)

**Phát hiện mẫu sự kiện** thường được biểu diễn bằng một máy trạng thái hoặc một tập các **partial matches**. Một partial match là phần đầu của mẫu đã khớp nhưng còn chờ các sự kiện tiếp theo.

Ví dụ ba FAILED liên tiếp:

```text
START --FAILED--> F1 --FAILED--> F2 --FAILED--> ALERT
   ^                 ^
   |---- SUCCESS -----|      (SUCCESS kết thúc chuỗi)
```

Nếu mỗi lần FAILED đều có thể khởi tạo một nhánh khớp mới, một khóa nóng có thể tích lũy rất nhiều partial match. Các mẫu có lựa chọn, lặp hoặc phép `A+`, `B*` có thể tạo **nhiều nhánh ứng viên** cho cùng một chuỗi đầu vào; mức tăng phụ thuộc ngữ nghĩa khớp và chính sách bỏ qua/đè lấp, thậm chí có thể rất lớn nếu không có giới hạn.

### 5.1. “Liên tiếp” cần được định nghĩa chính xác

| Câu hỏi | Hai cách hiểu có thể cho kết quả khác |
|---|---|
| Giữa các FAILED có event `PASSWORD_CHANGED` | Event khác loại được bỏ qua khi lọc đầu vào, hay làm đứt chuỗi? |
| Có `SUCCESS` đến giữa hai FAILED | Đặt lại state, hay vẫn tìm subsequence bỏ qua SUCCESS? |
| Có bốn FAILED trong mười phút | Phát một cảnh báo cho cả đợt, hay phát hai mẫu ba lần chồng nhau? |
| Hai lần FAILED có cùng timestamp | Dựa thêm vào sequence nào để quyết định thứ tự? |
| Một FAILED bị gửi lại | Nó có được tính là lần thất bại thứ hai không? |
| Sự kiện đến muộn chen giữa mẫu đã phát | Có retract/cập nhật cảnh báo cũ không? |

Trong bài này, quy tắc minh họa là **strict consecutive** trên chuỗi **các lần thử đăng nhập của cùng người dùng**, sắp theo `(eventTime, sourceSequence)`. Các loại event không phải login attempt được loại trước; `SUCCESS` cắt chuỗi; một đợt FAILED liên tục chỉ phát một cảnh báo khi đủ ba lần trong mười phút. Đây là **một hợp đồng** chứ không phải ngữ nghĩa mặc định của mọi thư viện CEP.

### 5.2. Giới hạn theo khoảng thời gian và số nhánh

Với mẫu kéo dài tối đa mười phút:

- Mỗi FAILED có thể giữ timestamp và ID cho đến khi không còn khả năng tham gia mẫu hợp lệ.
- Có thể dọn các lần thất bại trước `currentEventTime - 10 phút` nếu thuật toán đã xử lý tuần tự theo event time.
- Nếu chỉ quan tâm ba lần liên tiếp và một cảnh báo mỗi đợt, có thể chỉ lưu tối đa **ba timestamp gần nhất** cho mỗi người dùng trong máy trạng thái minh họa.
- Với mẫu tổng quát, cần giới hạn **số partial match trên mỗi key**, **số key hoạt động**, **thời gian chờ** và **số kết quả phát**.
- State theo thời gian chỉ thực sự được dọn nếu watermark/timer có thể tiến. Partition im lặng hoặc watermark bị giữ lại có thể khiến state tồn tại lâu.

**Không đánh đồng mẫu ba FAILED với đếm ba FAILED bất kỳ trong cửa sổ.** Một SUCCESS ở giữa có thể khiến count của FAILED vẫn đạt ba trong mười phút, nhưng điều kiện “liên tiếp” không còn thỏa.

### 5.3. Chính sách khớp chồng nhau

Với chuỗi:

```text
FAILED, FAILED, FAILED, FAILED
```

Có ít nhất hai bộ ba chồng nhau theo chỉ số `[1,2,3]` và `[2,3,4]`. Nhưng hợp đồng “một cảnh báo mỗi đợt” chỉ phát **một** cảnh báo khi đạt bộ ba đầu, rồi chờ SUCCESS hoặc trạng thái hết hạn để cho phép một đợt mới. Nếu cần phát mọi bộ ba, thuật toán phải giữ/chuyển state và phát nhiều kết quả, làm tăng tải xuống sink.

Với CEP dạng `A → B → C` có sự kiện xen giữa, cần quy định các chính sách như **strict next**, **skip-till-next-match** hoặc **skip-till-any-match**. Những chính sách này ảnh hưởng trực tiếp đến số nhánh partial match và số kết quả.

## 6. Ước lượng chi phí bộ nhớ và nguyên nhân state tăng

Ký hiệu:

- `λO` và `λP`: tốc độ bản ghi order/payment **cần giữ** mỗi giây.
- `H_O` và `H_P`: khoảng thời gian thực tế mỗi phía còn nằm trong state.
- `bO` và `bP`: byte trung bình mỗi bản ghi trong state, gồm overhead.
- `A`: số khóa user/order hoạt động.
- `q`: số partial match trung bình của mỗi khóa trong CEP.

Ước lượng sơ bộ khi tốc độ ổn định:

```text
Join state entries ≈ λO × H_O + λP × H_P

Join state bytes ≈ λO × H_O × bO
                 + λP × H_P × bP

CEP partial state ≈ A × q × bytesPerPartialMatch
```

Ví dụ:

```text
Order cần giữ: 2.000 bản ghi/giây × 300 giây = 600.000 entry
Payment cần giữ: 1.000 bản ghi/giây × 300 giây = 300.000 entry
Tổng sơ bộ: 900.000 entry

Giả định đo thử trung bình 160 byte/entry:
900.000 × 160 ≈ 144 MB
```

**Đây không phải trần RAM chắc chắn.** Watermark của một phía có thể đứng yên, tốc độ có thể tăng đột biến, nhiều key có danh sách match rất lớn, bản ghi cần lưu thêm payload hoặc timer, và state backend có metadata/checkpoint riêng. Cần đo trên hệ thống thực tế thay vì tin vào kích thước object ước lượng.

### Tăng trưởng theo nhiều chiều

| Nguồn tăng state | Điều nên theo dõi |
|---|---|
| Nhiều event/giây | Ingress rate, số event đang chờ |
| Nhiều khóa phân biệt | Active keys, memory/key |
| Watermark chậm | Watermark lag theo từng input/partition |
| Khóa nóng | Max events/key, p95/p99 state size/key |
| Nhiều match | Join fanout, matches/event, sink throughput |
| CEP có nhánh | Partial matches/key, timeouts, branch expansions |
| Nhiều cửa sổ | Open windows, timer count |
| Checkpoint chậm | State bytes, snapshot duration, restore duration |

**TTL theo thời gian không bảo đảm trần bộ nhớ tuyệt đối** nếu lượng dữ liệu trong khoảng còn hiệu lực có thể tăng tùy ý. Cần thêm giới hạn entry/byte, số key, số match và cơ chế backpressure.

## 7. Chính sách khi state đầy: giữ đúng hợp đồng

| Tình huống | Hành động an toàn cần cân nhắc | Vì sao |
|---|---|---|
| Buffer join sắp hết RAM | Tạm ngừng poll/giảm tốc, spill sang state backend, mở rộng phân vùng | Không xóa event còn cơ hội ghép |
| Một key có hàng triệu payment | Kiểm tra fanout và hợp đồng cardinality, giới hạn output in-flight | Có thể là dữ liệu nguồn bất thường hoặc nhiều-nhiều hợp lệ |
| Partial match CEP vượt ngưỡng | Backpressure, state store lớn hơn, hạn chế pattern theo hợp đồng hoặc quarantine | Cắt bớt nhánh âm thầm làm mất kết quả |
| Watermark không tiến | Kiểm tra partition idle/chậm, chính sách idleness có kiểm soát | Không tự nâng watermark để giải phóng RAM mà bỏ late event |
| Event quá muộn theo hợp đồng | Side output/quarantine, metric, backfill nếu cần | Không thể giả vờ event chưa từng tồn tại |
| Dùng cấu trúc xấp xỉ | Chỉ sau khi có ngân sách sai số và sự đồng ý nghiệp vụ | Bloom false positive có thể làm bỏ match hoặc bỏ cảnh báo |

Không nên tự động đuổi các phần tử chưa hết hạn theo LRU chỉ để vừa bộ nhớ, trừ khi **thay đổi ngữ nghĩa** đã được công khai, chẳng hạn “best effort pattern detection” cho telemetry không quan trọng. Với nghiệp vụ nhạy cảm, ưu tiên dừng/điều tiết và báo lỗi hơn là silently dropping.

## 8. Sơ đồ pipeline điển hình

```mermaid
flowchart TD
    A[Luồng OrderPlaced] --> B[Parse và chuẩn hóa orderId/eventTime]
    C[Luồng PaymentCaptured] --> D[Parse và chuẩn hóa orderId/eventTime]
    B --> E[Phân vùng theo orderId]
    D --> E
    E --> F[Interval join: keyed state hai phía]
    F --> G[Giới hạn bằng watermark của luồng đối diện]
    G --> H[Ghép thành công / late / unmatched]
    H --> I[Dedup kết quả + tổng hợp + sink]
    J[Luồng LoginAttempt] --> K[Chuẩn hóa userId và thứ tự event time]
    K --> L[CEP: keyed partial matches]
    L --> M[Timeout + watermark + giới hạn state]
    M --> N[Alert / late / overflow policy]
    F --> O[Checkpoint state + source positions]
    L --> O
    O --> P[Khôi phục sau lỗi]
```

Sơ đồ thể hiện luồng logic, không có nghĩa mọi framework thực thi chính xác cùng thứ tự operator. Cần xem nguồn phát watermark, vị trí dedup, chính sách sink và ngữ nghĩa checkpoint thực tế.

## 9. Java 17: interval join với state có giới hạn

Ví dụ sau thực hiện **inner equi-join theo `orderId`** với điều kiện `orderTime <= paymentTime <= orderTime + 5 phút`. Nó nhận watermark của **hai luồng** từ bên ngoài, không tự đoán watermark từ `Instant.now()` hoặc sự kiện mới nhất.

Quy ước của riêng ví dụ:

1. Mỗi watermark tăng đơn điệu. Event mới có `eventTime <= watermark` của chính luồng bị phân loại `TOO_LATE` và không vào join.
2. Cửa sổ ghép bao gồm cả hai đầu mút; khi watermark phía đối diện chạm thời điểm tối đa có thể ghép, bản ghi lưu có thể dọn.
3. Một bản ghi có thể khớp nhiều bản ghi phía kia; ví dụ **không** tự dedup `eventId`. Đầu vào cần được dedup trước nếu nghiệp vụ yêu cầu.
4. Khi số bản ghi giữ vượt trần, chương trình **ném lỗi dung lượng trước khi thêm state/phát match**, để caller áp dụng backpressure hoặc chuyển sang state backend khác.
5. `synchronized` chỉ bảo vệ một instance trong **một JVM**, không bảo vệ nhiều worker hoặc sink.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Predicate;

public class BoundedIntervalJoinDemo {
    record Order(String eventId, String orderId, Instant at) {}
    record Payment(String eventId, String orderId, Instant at) {}
    record Match(String orderEventId, String paymentEventId) {}

    enum Decision { ACCEPTED, TOO_LATE }
    record Result(Decision decision, List<Match> matches) {}

    static final class Joiner {
        private final Duration maxPaymentDelay = Duration.ofMinutes(5);
        private final int maxStoredEvents;
        private final int maxMatchesPerEvent;
        private final Map<String, List<Order>> orders = new HashMap<>();
        private final Map<String, List<Payment>> payments = new HashMap<>();

        // Watermark của mỗi luồng, do nguồn/engine cung cấp.
        private Instant orderWm = Instant.MIN;
        private Instant paymentWm = Instant.MIN;
        private int stored = 0;

        Joiner(int maxStoredEvents, int maxMatchesPerEvent) {
            if (maxStoredEvents <= 0 || maxMatchesPerEvent <= 0) {
                throw new IllegalArgumentException("Giới hạn phải dương");
            }
            this.maxStoredEvents = maxStoredEvents;
            this.maxMatchesPerEvent = maxMatchesPerEvent;
        }

        static void validate(String id, String key, Instant at) {
            if (id == null || id.isBlank() || key == null
                    || key.isBlank() || at == null) {
                throw new IllegalArgumentException("Sự kiện thiếu khóa/time");
            }
        }

        private void addMatch(List<Match> out, Match match) {
            if (out.size() >= maxMatchesPerEvent) {
                throw new IllegalStateException(
                        "Quá nhiều match/event; cần điều tiết output");
            }
            out.add(match);
        }

        synchronized Result onOrder(Order order) {
            Objects.requireNonNull(order);
            validate(order.eventId(), order.orderId(), order.at());
            if (!order.at().isAfter(orderWm)) {
                return new Result(Decision.TOO_LATE, List.of());
            }

            List<Match> matches = new ArrayList<>();
            Instant latestPayment = order.at().plus(maxPaymentDelay);
            for (Payment payment : payments.getOrDefault(
                    order.orderId(), List.of())) {
                if (!payment.at().isBefore(order.at())
                        && !payment.at().isAfter(latestPayment)) {
                    addMatch(matches, new Match(
                            order.eventId(), payment.eventId()));
                }
            }

            // Chỉ giữ order nếu vẫn có thể có payment tương lai.
            if (paymentWm.isBefore(latestPayment)) {
                if (stored >= maxStoredEvents) {
                    throw new IllegalStateException("State join đã đầy");
                }
                orders.computeIfAbsent(order.orderId(),
                        k -> new ArrayList<>()).add(order);
                stored++;
            }
            return new Result(Decision.ACCEPTED, List.copyOf(matches));
        }

        synchronized Result onPayment(Payment payment) {
            Objects.requireNonNull(payment);
            validate(payment.eventId(), payment.orderId(), payment.at());
            if (!payment.at().isAfter(paymentWm)) {
                return new Result(Decision.TOO_LATE, List.of());
            }

            List<Match> matches = new ArrayList<>();
            for (Order order : orders.getOrDefault(
                    payment.orderId(), List.of())) {
                if (!payment.at().isBefore(order.at())
                        && !payment.at().isAfter(
                                order.at().plus(maxPaymentDelay))) {
                    addMatch(matches, new Match(
                            order.eventId(), payment.eventId()));
                }
            }

            // Một order đến muộn nhưng hợp lệ còn có at <= payment.at.
            if (orderWm.isBefore(payment.at())) {
                if (stored >= maxStoredEvents) {
                    throw new IllegalStateException("State join đã đầy");
                }
                payments.computeIfAbsent(payment.orderId(),
                        k -> new ArrayList<>()).add(payment);
                stored++;
            }
            return new Result(Decision.ACCEPTED, List.copyOf(matches));
        }

        private static <T> int removeExpired(
                Map<String, List<T>> buckets, Predicate<T> expired
        ) {
            int removed = 0;
            Iterator<Map.Entry<String, List<T>>> it =
                    buckets.entrySet().iterator();
            while (it.hasNext()) {
                List<T> values = it.next().getValue();
                int before = values.size();
                values.removeIf(expired);
                removed += before - values.size();
                if (values.isEmpty()) it.remove();
            }
            return removed;
        }

        synchronized void advanceOrderWatermark(Instant next) {
            Objects.requireNonNull(next);
            if (next.isBefore(orderWm)) {
                throw new IllegalArgumentException("Watermark đi lùi");
            }
            orderWm = next;

            // Payment tP chỉ cần chờ order có time <= tP.
            stored -= removeExpired(payments,
                    p -> !p.at().isAfter(orderWm));
        }

        synchronized void advancePaymentWatermark(Instant next) {
            Objects.requireNonNull(next);
            if (next.isBefore(paymentWm)) {
                throw new IllegalArgumentException("Watermark đi lùi");
            }
            paymentWm = next;

            // Order tO chỉ cần chờ payment đến tO + 5 phút.
            stored -= removeExpired(orders,
                    o -> !o.at().plus(maxPaymentDelay)
                            .isAfter(paymentWm));
        }

        synchronized int storedEvents() {
            return stored;
        }
    }

    public static void main(String[] args) {
        Joiner joiner = new Joiner(1000, 100);
        Order order = new Order("O-E1", "O-7",
                Instant.parse("2026-11-29T10:00:00Z"));
        Payment p1 = new Payment("P-E1", "O-7",
                Instant.parse("2026-11-29T10:03:00Z"));
        Payment p2 = new Payment("P-E2", "O-7",
                Instant.parse("2026-11-29T10:08:00Z"));

        System.out.println(joiner.onOrder(order).matches().size());
        System.out.println(joiner.onPayment(p1).matches().size());
        System.out.println(joiner.onPayment(p2).matches().size());

        joiner.advancePaymentWatermark(
                Instant.parse("2026-11-29T10:05:00Z"));
        joiner.advanceOrderWatermark(
                Instant.parse("2026-11-29T10:09:00Z"));

        System.out.println(joiner.storedEvents());
        System.out.println(joiner.onOrder(order).decision());
    }
}
```

Kết quả kỳ vọng:

```text
0
1
0
0
TOO_LATE
```

Ban đầu order chưa có payment nên có 0 match. P-E1 ở 10:03 ghép hợp lệ với order 10:00; P-E2 ở 10:08 nằm ngoài năm phút nên không ghép. Watermark payment đạt 10:05 cho phép dọn order; watermark order đạt 10:09 cho phép dọn các payment còn lưu. Khi nhận lại order có event time 10:00, nó bị phân loại `TOO_LATE` theo chính sách ví dụ.

### Giới hạn của ví dụ

- Đây là **inner join event-time trong một JVM**, dữ liệu đầu vào đã được chuẩn hóa. Không có snapshot/checkpoint, state backend bền vững, phân phối khóa giữa nhiều worker hoặc transactional sink.
- Ví dụ áp **zero allowed lateness** so với watermark được cung cấp. Framework thật có thể dùng lateness/timer khác; phải đổi điều kiện nhận và dọn state cùng nhau, không sao chép máy móc.
- `maxStoredEvents` chỉ chặn số **event còn lưu**, chưa tính kích thước byte của key/payload, overhead map/list, số khóa, số kết quả đang nằm ở sink và chi phí checkpoint.
- `maxMatchesPerEvent` giới hạn danh sách trả về của một event. Khi vượt ngưỡng, code báo lỗi chứ **không tự cắt bớt** các match hợp lệ. Trong production cần streaming emission/backpressure và quản lý retry để tránh đã phát một phần cặp trước khi lỗi.
- Phép `removeExpired` duyệt mọi key khi watermark thay đổi; ví dụ ưu tiên dễ hiểu. Hệ lớn thường dùng **timer theo khóa** hoặc state backend có chỉ mục hết hạn.
- Đoạn mã **không dedup eventId**. Nếu cùng order/payment được replay, phải có dedup và bảo đảm sink phù hợp; điều này khác vấn đề giải phóng state đã hết cơ hội ghép.
- Có thể có nhiều Order/Payment cùng `orderId` theo dữ liệu đầu vào. Nếu nghiệp vụ muốn một-một, cần kiểm tra cardinality và quyết định chọn bản ghi, không âm thầm loại chúng.

## 10. Java 17: máy trạng thái cho ba FAILED liên tiếp

Ví dụ CEP sau giả định upstream đã **giải phóng sự kiện theo đúng thứ tự `(eventTime, sourceSequence)`** nhờ buffer/watermark hoặc một batch hữu hạn được sắp. Mỗi người dùng giữ tối đa ba timestamp FAILED gần nhất, cùng một cờ cho biết đã cảnh báo trong đợt hiện tại. SUCCESS làm đứt chuỗi. Một watermark được cung cấp để dọn những user không còn partial state hợp lệ.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class ConsecutivePatternDemo {
    enum Outcome { FAILED, SUCCESS }

    record Login(
            String eventId,
            String userId,
            Instant at,
            long sourceSequence,
            Outcome outcome
    ) {}

    record Alert(String userId, Instant first, Instant third) {}

    static final class Detector {
        private final Duration horizon = Duration.ofMinutes(10);
        private final int maxActiveUsers;
        private final Map<String, Deque<Instant>> failures =
                new HashMap<>();
        private final Set<String> alerted = new HashSet<>();
        private Instant lastProcessedEventTime = Instant.MIN;
        private Instant watermark = Instant.MIN;

        Detector(int maxActiveUsers) {
            if (maxActiveUsers <= 0) {
                throw new IllegalArgumentException("maxActiveUsers");
            }
            this.maxActiveUsers = maxActiveUsers;
        }

        List<Alert> onEvent(Login event) {
            if (event == null || event.eventId() == null
                    || event.userId() == null || event.userId().isBlank()
                    || event.at() == null || event.outcome() == null) {
                throw new IllegalArgumentException("Event không hợp lệ");
            }
            if (event.at().isBefore(lastProcessedEventTime)) {
                throw new IllegalArgumentException(
                        "Upstream chưa sắp theo event time");
            }
            if (!event.at().isAfter(watermark)) {
                throw new IllegalArgumentException(
                        "Event đã quá muộn theo watermark");
            }

            // Nếu state không đủ chứa key mới, báo lỗi để
            // caller áp backpressure. Không lặng lẽ bỏ event.
            if (event.outcome() == Outcome.FAILED
                    && !failures.containsKey(event.userId())
                    && failures.size() >= maxActiveUsers) {
                throw new IllegalStateException("CEP state đã đầy");
            }
            lastProcessedEventTime = event.at();

            if (event.outcome() == Outcome.SUCCESS) {
                failures.remove(event.userId());
                alerted.remove(event.userId());
                return List.of();
            }

            Deque<Instant> recent = failures.computeIfAbsent(
                    event.userId(), k -> new ArrayDeque<>());
            Instant cutoff = event.at().minus(horizon);
            while (!recent.isEmpty()
                    && recent.peekFirst().isBefore(cutoff)) {
                recent.removeFirst();
            }
            if (recent.size() < 3) {
                alerted.remove(event.userId());
            }
            recent.addLast(event.at());
            while (recent.size() > 3) recent.removeFirst();

            if (recent.size() == 3
                    && alerted.add(event.userId())) {
                return List.of(new Alert(event.userId(),
                        recent.peekFirst(), event.at()));
            }
            return List.of();
        }

        void advanceWatermark(Instant next) {
            if (next == null || next.isBefore(watermark)) {
                throw new IllegalArgumentException("Watermark đi lùi");
            }
            // Caller chỉ gọi sau khi đã xử lý mọi event được chấp nhận
            // có eventTime <= next.
            watermark = next;
            Instant cutoff = watermark.minus(horizon);
            var it = failures.entrySet().iterator();
            while (it.hasNext()) {
                var entry = it.next();
                Deque<Instant> recent = entry.getValue();
                while (!recent.isEmpty()
                        && recent.peekFirst().isBefore(cutoff)) {
                    recent.removeFirst();
                }
                if (recent.isEmpty()) {
                    alerted.remove(entry.getKey());
                    it.remove();
                } else if (recent.size() < 3) {
                    alerted.remove(entry.getKey());
                }
            }
        }

        int activeUsers() {
            return failures.size();
        }
    }

    public static void main(String[] args) {
        List<Login> input = List.of(
                new Login("E-3", "alice",
                        Instant.parse("2026-11-29T10:05:00Z"),
                        3, Outcome.FAILED),
                new Login("E-1", "alice",
                        Instant.parse("2026-11-29T10:01:00Z"),
                        1, Outcome.FAILED),
                new Login("E-4", "bob",
                        Instant.parse("2026-11-29T10:06:00Z"),
                        4, Outcome.SUCCESS),
                new Login("E-2", "alice",
                        Instant.parse("2026-11-29T10:03:00Z"),
                        2, Outcome.FAILED)
        );

        // Chỉ để mô phỏng bằng batch hữu hạn. Stream vô hạn
        // cần event-time buffer + watermark, KHÔNG sort toàn luồng.
        List<Login> ordered = input.stream()
                .sorted(Comparator.comparing(Login::at)
                        .thenComparingLong(Login::sourceSequence))
                .toList();
        Detector detector = new Detector(1000);
        List<Alert> alerts = new ArrayList<>();
        for (Login event : ordered) {
            alerts.addAll(detector.onEvent(event));
        }
        System.out.println(alerts.size()); // 1
        System.out.println(alerts.get(0).userId()); // alice

        detector.advanceWatermark(
                Instant.parse("2026-11-29T10:30:00Z"));
        System.out.println(detector.activeUsers()); // 0
    }
}
```

Ba FAILED của Alice ở 10:01, 10:03 và 10:05 tạo **một** cảnh báo. Khi watermark tiến tới 10:30, state của đợt thất bại đó đã quá hạn mười phút và được dọn. Bob chỉ có SUCCESS nên không giữ state.

### Những giới hạn phải công khai

- `input.stream().sorted()` chỉ mô phỏng thứ tự trên **tập hữu hạn**. Với luồng vô hạn, không thể sort toàn bộ; cần buffer có giới hạn, watermark và chính sách xử lý event quá muộn.
- Nếu event có **cùng timestamp** và thứ tự SUCCESS/FAILED ảnh hưởng mẫu, cần một thứ tự nguồn có ý nghĩa nghiệp vụ, chẳng hạn sequence đơn điệu **trong mỗi user**. `sourceSequence` trong ví dụ dùng làm tie-break; không thể tự suy thứ tự nghiệp vụ từ `eventId`.
- `Detector` giả định **upstream đã dedup eventId**. Nếu replay một FAILED trước khi watermark chốt, nó có thể bị tính thành một lần thất bại khác. Dedup cần state và retention riêng.
- `maxActiveUsers` giới hạn số user đang có state; mỗi user lưu tối đa ba timestamp. Tuy nhiên, số lượng user có thể tăng đến trần trước khi watermark tiến; ví dụ ném lỗi thay vì bỏ ngầm. Nó không đo byte heap thật.
- Một máy CEP phức tạp hơn có thể cần giữ **nhiều partial match cho mỗi key**; cách giữ ba timestamp này **chỉ đúng với hợp đồng một cảnh báo mỗi đợt ba FAILED liên tiếp** đã nêu, không tương đương mọi biểu thức CEP.
- Cảnh báo đã phát có thể cần idempotency/retraction nếu event đến muộn thay đổi kết quả. Ví dụ không có sink giao dịch hay xử lý correction.
- Trong source stream thật, khi có nhiều partition, watermark tổng hợp có thể phụ thuộc partition chậm/idle; caller không được tùy tiện đẩy watermark về 10:30 nếu còn dữ liệu hợp lệ ở 10:05 chưa được giải phóng.

## 11. Khi event đến muộn hoặc không đúng thứ tự

### 11.1. Buffer theo event time

Đối với CEP yêu cầu thứ tự nghiêm ngặt, một kiến trúc thường dùng:

```text
Nguồn event (có thể out-of-order)
  -> chuẩn hóa time/sequence
  -> dedup nếu cần
  -> buffer theo key + eventTime/sequence
  -> watermark tiến và giải phóng các event đủ điều kiện
  -> máy trạng thái CEP xử lý theo thứ tự đã định
  -> phát match/timeout
```

Buffer này cũng là **state** và phải được giới hạn. Khi watermark không tiến, số event chờ sắp thứ tự có thể tăng mà máy CEP chưa được phép xử lý chúng. Nếu chọn buffer bằng `PriorityQueue`, phải tính cả chi phí queue, key metadata, serialization và checkpoint.

### 11.2. Chính sách late event

| Tình huống | Hướng xử lý | Tác động |
|---|---|---|
| Event đến muộn nhưng còn được chấp nhận | Ghép/cập nhật state theo policy | Có thể tạo match muộn hoặc đổi kết quả tạm |
| Event quá muộn sau ranh giới final | Side output, quarantine, batch correction nếu cần | Không làm thay đổi kết quả final trong đường chính |
| SUCCESS đến muộn chen giữa ba FAILED đã cảnh báo | Re-evaluate và retract/update nếu hợp đồng hỗ trợ; hoặc đánh dấu cảnh báo chỉ là kết quả tạm | Nếu không xử lý, cảnh báo có thể là false positive theo event time |
| Payment đến muộn sau khi order state đã dọn | Không ghép trong đường chính; chuyển đối soát/backfill theo SLA | Không được giả vờ join vẫn chính xác trên toàn lịch sử |
| Event có timestamp bất thường quá xa tương lai | Kiểm tra/quarantine theo policy | Không để một bản ghi lỗi kéo watermark và dọn state sai |

**Watermark không tự nhận ra sự kiện tương lai sai.** Nếu engine lấy maximum event time làm cơ sở watermark mà không kiểm soát outlier/partition, một timestamp sai có thể làm các bản ghi hợp lệ khác bị coi là quá muộn.

### 11.3. Hai kiểu giới hạn thời gian

- **Thời hạn nghiệp vụ:** ví dụ payment chỉ hợp lệ trong năm phút sau order.
- **Mức chấp nhận dữ liệu đến muộn:** ví dụ nguồn thanh toán có thể trễ so với watermark thêm hai phút.

Hai đại lượng này cần được xét **cùng nhau** khi dọn state; không được nhầm “cửa sổ ghép năm phút” với “giữ state trong năm phút processing time”.

## 12. Streaming, batch và phân tán khác nhau thế nào?

### 12.1. Batch hữu hạn

Với hai danh sách đã có đủ dữ liệu:

- Có thể sort mỗi phía theo `(key, eventTime)` rồi dùng thuật toán join có điều kiện thời gian.
- Có thể sort log đăng nhập theo `(userId, eventTime, sequence)` trước khi phát hiện chuỗi.
- Nếu đủ RAM, `HashMap`/`ArrayList` giúp triển khai dễ hiểu; khi không đủ, dùng external sort hoặc partition.
- Vì biết điểm cuối của input, có thể **flush** state và xác nhận các trường hợp unmatched tại end-of-input, theo chính sách nghiệp vụ.

Tuy vậy, chia batch thành nhiều file hoặc nhiều ngày vẫn cần lưu **các bản ghi nằm sát ranh giới** nếu join interval hoặc pattern horizon có thể vượt qua ranh giới ấy. Xử lý mỗi ngày độc lập rồi xóa toàn bộ state lúc 00:00 có thể bỏ mẫu/hợp lệ.

### 12.2. Streaming liên tục

Streaming không có một end-of-input toàn cục. State được dọn bằng watermark/timer/TTL và chính sách late event. Cần quyết định khi nào phát output tạm, khi nào xem là final, và liệu sink hỗ trợ **upsert hoặc retraction** khi có dữ liệu muộn.

Nếu chỉ dùng **processing-time TTL**, nguồn backlog sau sự cố có thể khiến replay có kết quả khác. Khi cần khả năng tái lập theo event time, ưu tiên thiết kế theo event-time logic và khôi phục state/tiến độ tương thích.

### 12.3. Phân tán và key partitioning

Các sự kiện cần ghép theo `orderId` phải đi tới **cùng chủ sở hữu state** hoặc một cơ chế lưu trữ/tra cứu phối hợp đúng. Sự kiện CEP của cùng `userId` cũng cần một chuỗi xử lý có thứ tự thống nhất. Có thể repartition theo key:

```text
Order stream   -- keyBy(orderId) --> keyed join state
Payment stream -- keyBy(orderId) --> keyed join state

Login stream   -- keyBy(userId)  --> keyed CEP state
```

Tuy nhiên, **partition theo key không tự tạo thứ tự event time**; vẫn cần watermark/buffer. Nếu một key có hàng triệu sự kiện, tất cả chúng có thể dồn vào một worker (**hot key**). Phải đánh giá:

- Có thể chia cùng key sang nhiều worker mà vẫn bảo toàn đúng **tập cặp join** và thứ tự pattern không?
- Nếu dùng local partial state, merge có giữ toàn bộ partial match còn sống không?
- Có nên tách theo time bucket có overlap kiểm soát và dedup output không?
- Output nhiều-nhiều có fanout lớn đến mức sink là nút nghẽn không?

Đối với một chuỗi strict consecutive của cùng user, việc rải tùy ý các attempt của user sang nhiều worker rồi nối các cảnh báo **không tương đương** xử lý một chuỗi có thứ tự toàn cục của user. Phải dùng cơ chế bàn giao state/chia range có ranh giới và thứ tự rõ ràng.

## 13. Checkpoint, retry và sink idempotent

Giả sử join đã phát `(Order O-7, Payment P-1)`, nhưng tiến trình chết trước checkpoint. Khi khôi phục:

1. Nguồn có thể phát lại order/payment.
2. State đã khôi phục có thể tương ứng với một checkpoint cũ hơn.
3. Nếu sink đã nhận cặp khớp trước lỗi, phát lại không kiểm soát có thể tạo một cặp trùng.

Với CEP, cảnh báo `alice/10:01–10:05` cũng có thể bị gửi lần nữa sau replay.

State cần checkpoint không chỉ gồm danh sách event đang giữ:

| Thành phần | Vì sao cần |
|---|---|
| State join hai phía theo key | Tránh mất những cặp chưa thể kết luận |
| Partial matches/flags của CEP | Không quên mẫu dở hoặc phát cảnh báo lại tùy tiện |
| Watermark và timer | Giữ đúng quyết định hết hạn |
| Source offset/sequence từng partition | Replay cùng prefix dữ liệu nhất quán |
| Rule/schema/reference version | Khôi phục theo cùng ngữ nghĩa |
| Kết quả đã phát hoặc idempotency key | Chống ghi trùng khi sink không nằm chung transaction |

Một khóa kết quả join có thể là `(orderEventId, paymentEventId, joinRuleVersion)`; khóa cảnh báo có thể là `(userId, patternVersion, episodeStartEventId)` nếu hợp đồng xác định được *episode*. Cần bảo đảm tính duy nhất thực tế của khóa và thời gian giữ dấu idempotency phù hợp với thời gian replay.

**Lưu state vào file không đồng nghĩa exactly-once.** Cần checkpoint nhất quán với offset nguồn và transaction/idempotency ở sink; các hệ xử lý phân tán có cơ chế riêng, phải kiểm chứng chúng cùng với dữ liệu và cấu hình thực tế.

## 14. Giới hạn state có thể thay đổi tính đúng như thế nào?

Có ba dạng chính sách, cần được ghi rõ trong tài liệu thiết kế:

| Chính sách | Hành vi | Độ đúng |
|---|---|---|
| **Exact trong horizon** | Không xóa trước ngưỡng watermark/timeout, trần RAM được bảo vệ bằng backpressure/state backend | Bảo toàn hợp đồng cho event được chấp nhận |
| **Bounded best effort** | Khi đầy, bỏ phần state cũ/ít ưu tiên và gắn nhãn kết quả thiếu bảo đảm | Có thể bỏ match/cảnh báo; chỉ dùng khi nghiệp vụ chấp nhận |
| **Approximate** | Dùng Bloom/sketch/sampling để giảm bộ nhớ | Có sai số xác suất; không tự thay state chính xác của join/CEP |

**Không dùng Bloom filter thay thế toàn bộ state join**: Bloom chỉ trả lời “có thể tồn tại khóa”, không giữ payload/time cần thiết để tạo cặp khớp. Dùng nó để loại những khóa “có thể đã thấy” còn có nguy cơ false positive. Đối với cảnh báo bảo mật có tác động cao, không nên để xác suất sai ẩn trong cấu trúc xấp xỉ quyết định việc chặn tài khoản nếu chưa có kiểm tra chính xác và đánh giá rủi ro.

Nếu yêu cầu vừa “không bao giờ mất một match hợp lệ”, vừa “RAM tối đa cố định”, vừa “luồng có thể đến trễ vô hạn và lưu lượng vô hạn”, thì ba điều kiện có thể **không cùng đạt được** nếu không có storage/throughput bổ sung hoặc thay đổi hợp đồng. Cần giới hạn dữ liệu đầu vào, độ trễ, phạm vi thời gian, hoặc sử dụng lưu trữ bền vững thay vì cam kết quá mức.

## 15. Kiểm chứng và quan sát trong vận hành

### 15.1. Bất biến join

Đối với nguồn hữu hạn đã dedup và cùng chính sách xử lý thời gian:

```text
ExpectedPairs =
  { (o, p) |
      o.orderId = p.orderId
      AND o.time <= p.time <= o.time + 5 phút }

ObservedPairs (sau khi đã xử lý hết và chốt)
  phải bằng ExpectedPairs dưới dạng đa tập
```

Không chỉ so `outputCount`, vì hai tập cặp sai vẫn có thể có cùng số lượng. Với inner join, mỗi cặp hợp lệ phải xuất hiện theo **đúng cardinality đầu vào**; nếu ID nguồn có thể trùng, cần quyết định so sánh theo record occurrence hay theo event ID đã dedup.

### 15.2. Bất biến CEP

Với hợp đồng ba FAILED liên tiếp trong mười phút và một cảnh báo mỗi đợt:

- Một SUCCESS **nằm giữa** ba FAILED theo thứ tự đã định phải ngăn cảnh báo của bộ ba ấy.
- Bốn FAILED liên tiếp trong mười phút **không** tạo hai cảnh báo khi chính sách là một cảnh báo mỗi đợt.
- Hai lần FAILED cách nhau quá mười phút không thể thuộc cùng bộ ba nếu khoảng từ lần đầu đến lần thứ ba vượt horizon.
- Thay đổi thứ tự **worker nhận** nhưng giữ cùng thứ tự logic và watermark/late policy phải cho kết quả tương đương khi toàn bộ dữ liệu được chấp nhận.
- Event quá muộn, retry và correction phải có kết quả/metric đúng chính sách; không âm thầm tính thêm.

### 15.3. Ma trận kiểm thử

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Order đến trước payment hợp lệ | Phát một cặp khi nhận phía sau |
| Payment đến trước order nhưng event time hợp lệ | Vẫn phát một cặp sau khi nhận order |
| Payment đúng tại `orderTime + 5m` | Được ghép theo interval đóng của bài |
| Payment sau `orderTime + 5m` | Không ghép |
| Watermark payment đạt hạn cuối order | Dọn order; không nhận payment cũ theo policy |
| Watermark order đạt event time payment | Dọn payment không còn khả năng ghép |
| Watermark một luồng đứng yên | State phía đối diện có thể tiếp tục chờ; quan sát lag |
| Một khóa có nhiều match | Phát đúng số cặp hoặc báo quá hạn theo giới hạn output |
| State đạt trần | Backpressure/lỗi an toàn, không bỏ bản ghi hợp lệ âm thầm |
| FAILED–FAILED–FAILED | Một cảnh báo |
| FAILED–SUCCESS–FAILED–FAILED | Không có cảnh báo nếu chỉ hai FAILED liên tiếp sau SUCCESS |
| FAILED–FAILED–FAILED–FAILED | Một cảnh báo cho cùng đợt |
| FAILED quá xa horizon | Loại timestamp cũ khỏi partial state |
| SUCCESS đến muộn sau cảnh báo | Đúng chính sách retraction/side-output |
| Replay cùng event ID | Dedup/idempotency ngăn nhân đôi cặp hoặc alert |
| Checkpoint/restore giữa mẫu | Không mất partial match và không phát lại sai |
| Scale lại worker và repartition | State theo khóa được bảo toàn và kết quả tương đương |
| Input timestamp/khóa không hợp lệ | Quarantine/báo lỗi, không ghép bằng khóa rỗng |

### 15.4. Metric cần theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Join state | `orders_buffered`, `payments_buffered`, `active_join_keys` | State tăng theo input/khóa |
| Pattern state | `active_pattern_keys`, `partial_matches`, `timeouts` | Áp lực CEP và số lần chờ quá hạn |
| Watermark | `watermark_lag_left`, `watermark_lag_right`, `idle_partitions` | Phía nào ngăn dọn state |
| Kết quả | `join_pairs_emitted`, `matches_per_event`, `alerts_emitted` | Fanout hoặc cảnh báo tăng bất thường |
| Late/error | `too_late_count`, `invalid_count`, `capacity_rejections` | Dữ liệu bị loại hoặc chưa xử lý |
| Tài nguyên | `state_bytes`, `checkpoint_duration`, `restore_duration` | Bộ nhớ và chi phí phục hồi |
| Tải | `backpressure_time`, `queue_depth`, `sink_latency` | Pipeline có bị nghẽn |
| Tính đúng | `duplicate_output_rejected`, `reconciliation_diff` | Retry hoặc sai lệch nghiệp vụ |

Đừng đưa mỗi `orderId` hoặc `userId` làm nhãn metric vì cardinality có thể quá cao. Có thể giữ mẫu key nóng, top fanout và audit log theo chính sách bảo mật để điều tra.

## 16. Những sai lầm thường gặp

1. **Chỉ giới hạn TTL theo processing time** trong khi hợp đồng join dùng event time; bản ghi đến trễ có thể bị mất match.
2. **Dọn state order theo watermark order** thay vì tiến độ phía payment, dù payment vẫn có thể đến.
3. **Dọn state payment khi order watermark mới tới `paymentTime - 5m`**, trong khi vẫn có thể có order trong khoảng đó đến muộn.
4. **Coi watermark là cam kết tuyệt đối không có late event**, rồi bỏ qua chính sách dữ liệu đến muộn.
5. **Chọn một TTL cố định nhưng không tính tốc độ, cardinality và watermark stall**; RAM vẫn có thể tăng vượt khả năng.
6. **Xóa partial match đang hợp lệ khi state đầy** mà không ghi rõ giới hạn độ chính xác hoặc cảnh báo.
7. **Nhầm ba FAILED trong cửa sổ với ba FAILED liên tiếp**, quên SUCCESS ở giữa.
8. **Không quy định tie-break cho các event cùng timestamp**, khiến CEP thay đổi kết quả khi chia partition.
9. **Không kiểm soát số nhánh khớp của pattern tùy chọn/lặp**, có thể tạo state và output khổng lồ.
10. **Dùng `Map<orderId, Event>` ghi đè** khi một khóa có nhiều bản ghi cần ghép, làm mất cặp hợp lệ.
11. **Cho rằng `keyBy` tự sắp theo event time**, dù hai partition/luồng có thể đến lệch thứ tự.
12. **Cho rằng checkpoint một `HashMap` là đủ**, bỏ qua offset nguồn, timer, watermark và sink.
13. **Dùng kết quả xấp xỉ không được phê duyệt** trong phát hiện giao dịch hoặc cảnh báo có tác động lớn.
14. **Chỉ kiểm tra số lượng output**, không so tập cặp join hoặc số cảnh báo đúng theo ngữ nghĩa.

## 17. Bài tập vận dụng

**Bài 1 — Khoảng ghép.** Order O-1 có event time 10:00. Ba payment cùng khóa có event time 09:59:59, 10:05:00 và 10:05:01. Với interval đóng `[orderTime, orderTime + 5m]`, những payment nào hợp lệ?

**Bài 2 — Watermark hai phía.** Một order ở 10:00 còn lưu. Watermark order = 10:20, watermark payment = 10:03. Có thể xóa order chưa? Nếu watermark payment tăng lên 10:05, kết luận thay đổi thế nào?

**Bài 3 — Payment đến trước order.** Payment O-7 có event time 10:04 đến worker trước order O-7 có event time 10:01. Hãy mô tả state cần giữ, lúc nào phát kết quả, và watermark phía order nào cho phép dọn payment.

**Bài 4 — Định nghĩa liên tiếp.** Cho chuỗi của cùng user theo event time: FAILED 10:01, FAILED 10:02, SUCCESS 10:03, FAILED 10:04, FAILED 10:05, FAILED 10:06. Có bao nhiêu cảnh báo theo hợp đồng của bài? Nếu dùng count FAILED trong cửa sổ 10 phút, khác biệt là gì?

**Bài 5 — Khớp chồng nhau.** Chuỗi năm FAILED liên tục trong hai phút. So sánh chính sách phát một cảnh báo cho cả đợt với chính sách phát mọi bộ ba liên tiếp; dự đoán tác động đến state/output.

**Bài 6 — Ước lượng RAM.** Luồng order có 5.000 event/giây, thời gian giữ trung bình 400 giây; payment có 4.000 event/giây, giữ 200 giây. Tính số entry sơ bộ và byte nếu đo được 192 byte/entry. Vì sao phải có headroom khi watermark của một partition chậm?

**Bài 7 — Hot key.** Một `orderId` xuất hiện 100.000 lần ở cả hai phía, mọi cặp đều thỏa interval. Ước tính số cặp đầu ra và giải thích vì sao tăng RAM không giải quyết hoàn toàn vấn đề.

**Bài 8 — CEP out-of-order.** Worker nhận theo thứ tự FAILED 10:05, FAILED 10:01, SUCCESS 10:03, FAILED 10:04. Tại sao không được chạy máy trạng thái strict consecutive theo arrival order? Hãy nêu cách xử lý event time, watermark và tie-break.

**Bài 9 — Đầy state.** CEP đang giữ tối đa 10.000 user hoạt động, một user mới phát FAILED khi watermark đứng yên. Hãy so sánh backpressure, state backend ngoài heap và bỏ LRU về ảnh hưởng tính đúng.

**Bài 10 — Khôi phục.** Join đã phát cặp `(O-E1, P-E1)` nhưng crash trước checkpoint; sau restart hai event được replay. Thiết kế khóa idempotency và dữ liệu cần lưu để không tạo tác dụng phụ trùng ở sink.

**Bài 11 — Sửa pattern.** Thay yêu cầu thành “FAILED → PASSWORD_RESET → SUCCESS trong 30 phút”. Cần state gì? Điều gì thay đổi nếu cho phép nhiều PASSWORD_RESET chen giữa hoặc nhiều partial match cùng tồn tại?

**Bài 12 — Dữ liệu muộn.** Một payment thỏa điều kiện event time nhưng đến sau khi watermark đã cho phép dọn order. Hãy đề xuất chính sách side output, đối soát/backfill và cách giải thích SLA cho người sử dụng kết quả.

### Gợi ý bài 2

Không thể xóa order 10:00 chỉ vì **watermark order** đã đạt 10:20: phía payment mới đạt 10:03 nên một payment event time 10:04 vẫn có thể đến và ghép. Theo chính sách zero-lateness của ví dụ, khi **watermark payment** đạt 10:05, không còn payment event time `<= 10:05` nào được chấp nhận, nên order có thể được dọn.

## 18. Ghi nhớ

**Giới hạn trạng thái đúng không phải xóa càng sớm càng tốt.** Với stream–stream join, mỗi bản ghi chỉ được dọn khi **luồng đối diện** không còn khả năng gửi một sự kiện khớp được chấp nhận theo hợp đồng khóa, khoảng thời gian và watermark/lateness. Với CEP, phải định nghĩa chính xác “liên tiếp”, sự kiện cắt chuỗi, khoảng thời gian tối đa, cách xử lý khớp chồng nhau và số partial match được giữ.

Trong DATA_PROCESSING, cả join và CEP đều là các phép biến đổi **có trạng thái**; áp lực RAM đến từ tốc độ dữ liệu, cardinality, khóa nóng, nhiều nhánh, watermark chậm và số cửa sổ chưa đóng. Hãy dùng timer/state backend và backpressure để bảo vệ tính đúng thay vì bỏ dữ liệu âm thầm; kiểm chứng state/offset/timer khi checkpoint và đối soát tập cặp ghép, chuỗi cảnh báo, late event và retry. Một pipeline đáng tin cậy **đúng theo hợp đồng thời gian** và có mức sử dụng tài nguyên được kiểm soát, kể cả khi sự kiện đến sai thứ tự hoặc hệ thống phải khôi phục sau lỗi.
