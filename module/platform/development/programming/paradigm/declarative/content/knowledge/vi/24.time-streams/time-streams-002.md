# Kết quả một lần, kết quả cập nhật và trạng thái luôn thay đổi

Trong lập trình khai báo, người viết mô tả kết quả cần có hoặc quan hệ cần được duy trì; engine quyết định cách tính và thời điểm thực thi. Nhưng “kết quả” không phải lúc nào cũng là một giá trị cố định. Một truy vấn có thể trả về ảnh chụp dữ liệu tại một thời điểm, một luồng xử lý có thể liên tục cập nhật kết quả khi sự kiện mới đến, còn một controller có thể liên tục điều chỉnh hệ thống để trạng thái thực tế tiến gần trạng thái mong muốn.

Ba cách làm này có vẻ giống nhau vì đều bắt đầu từ một đặc tả. Tuy nhiên, chúng có vòng đời và ngữ nghĩa thời gian khác nhau:

1. **Kết quả một lần:** tính trên một tập dữ liệu hoặc một snapshot, trả kết quả rồi kết thúc.
2. **Kết quả cập nhật:** duy trì một phép tính và phát ra thay đổi khi dữ liệu mới hoặc thay đổi đến.
3. **Trạng thái luôn thay đổi:** liên tục quan sát trạng thái thực tế, so sánh với trạng thái mong muốn và thực hiện điều chỉnh để hội tụ.

Muốn chọn đúng mô hình, cần nói rõ dữ liệu được xem tại thời điểm nào, kết quả có thể thay đổi hay không, sự kiện đến muộn được xử lý ra sao, trạng thái được lưu ở đâu và khi nào một kết quả được xem là cuối cùng.

## 1. Ba loại kết quả trong một ví dụ

Giả sử một hệ thống bán hàng cần theo dõi doanh thu và tồn kho.

### Kết quả một lần

Người quản lý chạy truy vấn “tổng doanh thu hôm qua”. Truy vấn đọc dữ liệu theo snapshot và trả về một con số tại thời điểm chạy. Nếu có đơn hàng được ghi nhận sau đó, kết quả đã trả về không tự thay đổi.

~~~sql
SELECT SUM(total_amount) AS revenue
FROM orders
WHERE paid_at >= :day_start
  AND paid_at < :next_day_start;
~~~

Muốn có số liệu mới, người dùng chạy truy vấn lại hoặc hệ thống chủ động tạo một snapshot mới.

### Kết quả cập nhật

Một dashboard muốn hiển thị doanh thu hôm nay và cập nhật khi có thanh toán mới. Hệ thống duy trì phép tổng hợp, nhận các sự kiện thanh toán và phát ra giá trị mới hoặc các thay đổi cần áp dụng vào view.

~~~text
revenueToday =
    SUM(amount)
    FOR payment events
    WHERE eventTime belongs to today
~~~

Giá trị hiển thị có thể tăng khi có thanh toán mới, giảm khi một sự kiện hoàn tiền được xử lý, hoặc được điều chỉnh khi sự kiện đến muộn được chấp nhận.

### Trạng thái luôn thay đổi

Một bộ điều khiển tồn kho được cấu hình:

~~~yaml
product: SKU-42
desiredAvailableQuantity: 20
~~~

Nếu số lượng khả dụng thực tế là 17, controller có thể yêu cầu bổ sung hàng hoặc điều chỉnh reservation để tiến về 20. Nó tiếp tục quan sát và reconcile khi có thay đổi, lỗi hoặc drift.

Kết quả ở đây là trạng thái thực tế đang được duy trì theo một đặc tả mong muốn. Nó không phải một truy vấn trả về xong là kết thúc, cũng không chỉ là một con số được tính lại khi có event.

## 2. So sánh snapshot, changelog và trạng thái được duy trì

| Đặc điểm | Kết quả một lần | Kết quả cập nhật | Trạng thái luôn thay đổi |
|---|---|---|---|
| Mục tiêu | Tính kết quả tại một thời điểm | Duy trì phép tính trên dữ liệu thay đổi | Đưa trạng thái thực tế về trạng thái mong muốn |
| Đầu vào | Snapshot hoặc tập hữu hạn | Sự kiện, thay đổi dữ liệu liên tục | Desired state và observed state |
| Vòng đời | Chạy rồi kết thúc | Chạy liên tục hoặc theo chu kỳ | Reconcile liên tục hoặc theo sự kiện |
| Đầu ra | Giá trị/bảng kết quả | Giá trị mới, changelog, upsert hoặc retract | Trạng thái thực tế và hành động điều chỉnh |
| Lưu trạng thái | Thường do database quản lý | Engine có thể giữ state của phép tính | Controller và hệ thống đích giữ observed state |
| Kết thúc | Khi truy vấn/job hoàn tất | Khi job bị dừng hoặc nguồn kết thúc | Khi controller ngừng quản lý; trạng thái vẫn có thể đổi |
| Ví dụ | SQL report, Java Stream trên collection | Stream aggregation, continuous query | Kubernetes controller, inventory reconciler |

Điểm khác biệt quan trọng là **kết quả cập nhật** và **trạng thái được duy trì** không đồng nghĩa. Stream processor có thể cập nhật một bảng tổng hợp, trong khi controller dùng desired state để quyết định cần tạo, xóa hoặc sửa tài nguyên nào.

## 3. Kết quả một lần: batch và truy vấn hữu hạn

Một phép tính hữu hạn có điểm bắt đầu và điểm kết thúc rõ ràng. Engine đọc dữ liệu, tính toán và trả kết quả.

Ví dụ:

- SQL query chạy trên một snapshot theo semantics của transaction/isolation.
- Java Stream xử lý một collection hữu hạn.
- Batch job tổng hợp các file của ngày hôm trước.
- Constraint solver tìm nghiệm cho một bộ ràng buộc đã cho.

### Đặc điểm của kết quả một lần

- Có thể xác định đầu vào của lần chạy.
- Có thể lưu kết quả cùng timestamp hoặc version.
- Dễ tái hiện nếu dữ liệu đầu vào và cấu hình được giữ lại.
- Không tự cập nhật khi nguồn dữ liệu thay đổi sau khi lần chạy kết thúc.
- Có thể chạy lại để tạo kết quả mới.

### Snapshot không có nghĩa là dữ liệu bất biến mãi mãi

Snapshot là cách mô tả tập dữ liệu mà một lần tính nhìn thấy. Database có thể cung cấp snapshot nhất quán theo transaction isolation; một hệ thống khác có thể đọc từng nguồn tại thời điểm khác nhau. Cần xem semantics cụ thể của engine.

Nếu một báo cáo cần so sánh theo đúng trạng thái dữ liệu tại 09:00, phải biết snapshot/version nào được sử dụng và liệu các nguồn có cùng mốc nhất quán hay không.

### Java Stream là phép tính hữu hạn một lần

Ví dụ:

~~~java
BigDecimal revenue = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .map(Order::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Stream mô tả pipeline xử lý dữ liệu. Các intermediate operation như filter và map thường lazy; terminal operation như reduce kích hoạt việc duyệt. Sau terminal operation, Stream đã được tiêu thụ và không thể dùng lại.

Java Stream API không tự biến một collection thành luồng sự kiện vô hạn. Nếu muốn xử lý dữ liệu đến liên tục, cần một nguồn event và runtime phù hợp, chẳng hạn Reactive Streams hoặc stream-processing engine. Những công nghệ đó có semantics thời gian, backpressure và state riêng.

## 4. Kết quả cập nhật: continuous query và stream processing

Trong xử lý luồng, dữ liệu được xem như các sự kiện hoặc thay đổi đến theo thời gian. Engine duy trì phép tính khi đầu vào tiếp tục xuất hiện.

Ví dụ:

~~~text
payments
  -> filter successful payments
  -> group by merchant
  -> sum amount per merchant
  -> publish updated revenue
~~~

Đặc tả mô tả phép tính. Engine quyết định cách phân vùng dữ liệu, duy trì aggregate, checkpoint state và phát kết quả.

### Stream có thể là hữu hạn hoặc vô hạn

- **Bounded stream:** nguồn có điểm kết thúc đã biết, ví dụ một tập file hoặc một khoảng dữ liệu đã đóng.
- **Unbounded stream:** nguồn tiếp tục phát sinh sự kiện, ví dụ click, giao dịch, telemetry hoặc thay đổi trạng thái thiết bị.

Một engine có thể xử lý cả hai. Khác biệt lớn là với nguồn vô hạn, không thể đợi “đọc hết dữ liệu” rồi mới có kết quả cuối cùng nếu không định nghĩa một ranh giới như window hoặc cutoff.

### Continuous query và snapshot query

Snapshot query trả lời: “Dữ liệu thỏa điều kiện tại lần đọc này là gì?”

Continuous query trả lời: “Khi dữ liệu thay đổi, kết quả của phép tính cần thay đổi như thế nào?”

Một số hệ quản trị hoặc nền tảng có change stream, materialized view refresh hoặc continuous query extension. Cần phân biệt rõ tính năng cụ thể của sản phẩm; câu lệnh SELECT thông thường không mặc nhiên đăng ký nhận cập nhật vô hạn.

### Bảng động và changelog

Có thể hình dung một stream liên tục làm thay đổi một bảng logic theo thời gian. Ở mỗi mốc, bảng động biểu diễn kết quả hiện tại của truy vấn. Changelog là cách biểu diễn các thay đổi cần áp dụng để biến phiên bản trước thành phiên bản mới.

Ví dụ, bảng doanh thu theo merchant ban đầu:

~~~text
merchant-17 -> 1,000,000
~~~

Khi có thanh toán mới, trạng thái bảng logic trở thành:

~~~text
merchant-17 -> 1,150,000
~~~

Engine có thể phát delta cho key merchant-17 thay vì gửi lại toàn bộ bảng. Với truy vấn phức tạp, một thay đổi đầu vào có thể ảnh hưởng đến nhiều hàng đầu ra; một hàng đầu ra cũng có thể phụ thuộc vào nhiều sự kiện.

Đặc tả khai báo mô tả bảng kết quả cần được duy trì. Engine chọn cách incremental computation, giữ state và phát changelog tương ứng. Không nên mặc định mỗi event sẽ khiến engine chạy lại toàn bộ truy vấn trên mọi dữ liệu.

## 5. Ba khái niệm thời gian phải phân biệt

Trong hệ thống sự kiện, một bản ghi có thể mang nhiều mốc thời gian:

- **Event time:** thời điểm sự việc thực sự xảy ra theo nguồn sự kiện.
- **Ingestion time:** thời điểm hệ thống nhận hoặc ghi sự kiện vào nền tảng.
- **Processing time:** thời điểm engine xử lý sự kiện.

Ví dụ, thiết bị ghi nhận một giao dịch lúc 10:00 nhưng mất kết nối. Sự kiện được gửi lên lúc 10:12 và được xử lý lúc 10:13.

| Loại thời gian | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Event time | 10:00 | Giao dịch xảy ra |
| Ingestion time | 10:12 | Nền tảng nhận dữ liệu |
| Processing time | 10:13 | Engine thực hiện phép tính |

Nếu báo cáo doanh thu theo thời điểm giao dịch, nên dùng event time. Nếu đo độ trễ từ lúc nền tảng nhận dữ liệu, ingestion time có thể phù hợp. Nếu cần lịch chạy tác vụ hoặc timeout, processing time có thể là tiêu chí phù hợp.

### Điều gì xảy ra nếu dùng sai thời gian?

Nếu nhóm giao dịch theo processing time, một giao dịch xảy ra lúc 10:00 nhưng gửi đến lúc 10:12 có thể bị tính vào khoảng 10:12. Dashboard có thể phản ánh thời điểm hệ thống xử lý thay vì thời điểm nghiệp vụ.

Không có một loại thời gian đúng cho mọi bài toán. Đặc tả phải nói rõ thời gian nào quyết định cửa sổ, hạn chót và thứ tự.

## 6. Event time và sự kiện đến không đúng thứ tự

Sự kiện trong thực tế có thể đến muộn hoặc sai thứ tự:

~~~text
Event A: occurred at 10:01, arrived at 10:02
Event C: occurred at 10:03, arrived at 10:04
Event B: occurred at 10:02, arrived at 10:10
~~~

Engine nhận A, C, rồi mới nhận B. Nếu dùng processing time, B xuất hiện sau C. Nếu dùng event time, B thuộc giữa A và C.

Các nguyên nhân thường gặp:

- Thiết bị offline.
- Mạng chậm hoặc retry.
- Partition có tốc độ khác nhau.
- Hệ thống nguồn gửi lại event.
- Queue bị backlog.
- Nhiều nguồn có clock không đồng bộ.

Nếu đặc tả không xác định cách xử lý out-of-order events, cùng một phép tổng hợp có thể cho kết quả khác nhau theo tốc độ mạng hoặc lịch chạy.

### Watermark là gì?

Watermark là ước lượng tiến độ event time của một luồng. Nó cho engine biết rằng phần lớn sự kiện có event time trước một mốc đã được quan sát, dựa trên giả định và chính sách của nguồn.

Watermark không phải bằng chứng tuyệt đối rằng sẽ không còn sự kiện cũ hơn. Một event đến sau watermark vẫn có thể xảy ra.

Ví dụ, watermark ở 10:05 có thể cho engine đóng hoặc phát kết quả tạm thời cho một số window trước 10:05. Nếu event lúc 10:02 đến sau đó, engine phải áp dụng chính sách late event.

### Chính sách late event

Một hệ thống có thể:

- Bỏ sự kiện đến quá muộn.
- Gửi sự kiện sang side output để xử lý riêng.
- Cho phép cập nhật kết quả trong một khoảng allowed lateness.
- Phát kết quả đã chốt và ghi correction riêng.
- Recompute lại một phần dữ liệu nếu chi phí cho phép.

Chọn cách nào phụ thuộc yêu cầu chính xác, độ trễ chấp nhận được, chi phí state và trách nhiệm nghiệp vụ. Không nên âm thầm bỏ dữ liệu muộn nếu dashboard được dùng cho đối soát tài chính.

## 7. Window biến luồng vô hạn thành các nhóm có ranh giới

Một phép tổng hợp trên luồng vô hạn thường cần định nghĩa phạm vi thời gian. Window chia dữ liệu thành các nhóm.

Window có thể dựa trên event time hoặc processing time. Window theo event time nhóm sự kiện theo lúc nghiệp vụ xảy ra; window theo processing time nhóm theo lúc engine xử lý. Hai lựa chọn có thể tạo kết quả khác nhau khi event đến muộn.

Nên quy định cả biên cửa sổ. Một quy ước thường dùng là khoảng nửa mở [start, end): sự kiện đúng tại start thuộc cửa sổ, sự kiện đúng tại end thuộc cửa sổ kế tiếp. Quy ước này tránh đếm một event ở hai cửa sổ kề nhau.

### Tumbling window

Các cửa sổ liên tiếp, không chồng lấp:

~~~text
10:00 - 10:05
10:05 - 10:10
10:10 - 10:15
~~~

Phù hợp với doanh thu theo từng khoảng năm phút hoặc số request mỗi phút.

### Sliding window

Cửa sổ có độ dài cố định nhưng trượt theo bước nhỏ hơn độ dài:

~~~text
10:00 - 10:10
10:01 - 10:11
10:02 - 10:12
~~~

Phù hợp với metric “10 phút gần nhất” cập nhật mỗi phút. Một sự kiện có thể thuộc nhiều window.

### Session window

Nhóm các sự kiện gần nhau theo một khoảng không hoạt động. Khi không có sự kiện mới trong thời gian gap, session có thể được xem là kết thúc.

Ví dụ, một phiên truy cập kết thúc sau 30 phút không có hoạt động. Session window có ranh giới phụ thuộc dữ liệu, nên một sự kiện đến muộn có thể nối hai session trước đó.

### Chọn window theo câu hỏi nghiệp vụ

| Câu hỏi | Window có thể phù hợp |
|---|---|
| Doanh thu mỗi 5 phút | Tumbling |
| Số request trong 10 phút gần nhất | Sliding |
| Hành vi trong một phiên người dùng | Session |
| Tổng doanh thu trong ngày lịch | Window theo calendar/time zone |

Ngày lịch không luôn bằng 24 giờ theo mọi timezone do quy tắc daylight saving ở một số khu vực. Nếu hệ thống đa quốc gia, phải định nghĩa timezone và ranh giới ngày.

## 8. Trigger và kết quả tạm thời hoặc cuối cùng

Window xác định tập sự kiện thuộc một nhóm. Trigger xác định khi nào engine phát kết quả.

Một hệ thống có thể phát:

- Early result: kết quả tạm thời trước khi window hoàn tất.
- On-time result: kết quả khi watermark đạt mốc đóng window.
- Late update: điều chỉnh khi sự kiện muộn được chấp nhận.

Ví dụ doanh thu 10:00–10:05:

| Thời điểm phát | Doanh thu | Ý nghĩa |
|---|---:|---|
| 10:03 | 1.000.000 | Tạm thời |
| 10:06 | 1.500.000 | Kết quả theo watermark |
| 10:08 | 1.650.000 | Điều chỉnh do event 10:04 đến muộn |

Người tiêu thụ cần biết một giá trị là provisional hay final. Nếu UI chỉ hiển thị một con số, người dùng có thể hiểu nhầm rằng số liệu đã được chốt.

### “Final” cần có hợp đồng

Một window có thể được đánh dấu final theo watermark và allowed lateness. Điều đó có nghĩa engine sẽ không tiếp tục cập nhật theo chính sách hiện tại, không có nghĩa thế giới không thể xuất hiện dữ liệu cũ hơn nữa.

Nếu hệ thống tài chính cần điều chỉnh sau khi chốt, có thể phát correction event hoặc thực hiện quy trình đối soát riêng.

## 9. Đầu ra của stream: append, upsert và retract

Khi kết quả thay đổi, engine cần một cách biểu diễn cho sink hoặc consumer.

### Append

Chỉ thêm kết quả mới; bản ghi đã phát không bị sửa.

Phù hợp khi mỗi output là một sự kiện độc lập hoặc khi kết quả window được phát một lần sau khi hoàn tất. Nếu late event được chấp nhận, hệ thống cần correction event riêng hoặc không thể thay đổi output cũ.

### Upsert

Gửi giá trị mới cho một key, thay thế giá trị hiện tại:

~~~text
key = merchant-17, revenue = 1500000
key = merchant-17, revenue = 1650000
~~~

Consumer lưu giá trị mới nhất theo key. Cần xác định key, version hoặc sequence để tránh một update cũ ghi đè update mới.

### Retract

Gửi thông tin thu hồi kết quả cũ và thêm kết quả mới:

~~~text
RETRACT merchant-17 revenue=1500000
ADD     merchant-17 revenue=1650000
~~~

Mô hình này biểu đạt rõ rằng một kết quả trước đó không còn đúng. Consumer phải hiểu và xử lý cả hai loại message.

### Chọn output mode

| Yêu cầu | Output mode có thể phù hợp |
|---|---|
| Sự kiện phát ra chỉ có giá trị một lần | Append |
| Bảng hiện trạng mới nhất theo key | Upsert |
| Cần biểu diễn thay đổi và thu hồi kết quả cũ | Retract/changelog |
| Cần lịch sử mọi lần điều chỉnh | Append change log kèm version |

Không nên coi mọi stream output là một danh sách sự kiện append-only. Một continuous query có thể tạo ra kết quả cập nhật hoặc thu hồi.

## 10. Trạng thái nội bộ của phép tính

Một phép tổng hợp liên tục thường cần state. Ví dụ SUM theo merchant phải nhớ tổng hiện tại của từng merchant.

~~~text
state[merchant-17] = 1,500,000
new payment = 150,000
state[merchant-17] = 1,650,000
~~~

State có thể chứa:

- Aggregate value.
- Các key đang mở.
- Window boundaries.
- Timer.
- Deduplication IDs.
- Join buffers.
- Watermark progress.
- Metadata để phát changelog hoặc correction.

### State làm thay đổi chi phí vận hành

Một query stateless như lọc từng event có thể không cần giữ nhiều dữ liệu giữa các lần xử lý. Aggregate, join, sessionization và dedup thường cần state.

Nếu state không được giới hạn hoặc dọn dẹp, nó có thể tăng mãi:

- Map theo user giữ mọi user từng xuất hiện.
- Join giữ event chờ vô hạn.
- Session không bao giờ đóng.
- Dedup store không xóa event ID cũ.

Đặc tả cần có retention, TTL, window hoặc quy tắc xóa phù hợp. Xóa state quá sớm có thể làm mất khả năng xử lý late event; giữ quá lâu có thể làm hệ thống hết bộ nhớ.

## 11. Checkpoint, replay và phục hồi

Một stream processor chạy liên tục có thể bị restart, mất máy hoặc deploy phiên bản mới. Để tiếp tục đúng, engine thường cần lưu:

- Vị trí đã đọc của nguồn (offset/sequence).
- State của phép tính.
- Watermark hoặc tiến độ event time.
- Thông tin transaction hoặc output commit tùy cơ chế.

Checkpoint ghi lại trạng thái tại một mốc nhất định. Sau sự cố, engine có thể khôi phục checkpoint và replay các event tiếp theo.

### Replay có thể xử lý một event nhiều lần

Nếu engine đọc lại một event sau khi restart, logic phải chịu được việc xử lý lặp hoặc có cơ chế bảo đảm phù hợp.

Ví dụ, phép cộng:

~~~text
total = total + payment.amount
~~~

nếu event được xử lý hai lần thì tổng bị tăng gấp đôi. Có thể cần deduplication theo event ID, transaction với offset, hoặc sink idempotent.

### Exactly-once cần hiểu theo phạm vi

Một engine có thể bảo đảm state nội bộ được cập nhật đúng một lần theo semantics của nó. Điều đó không tự động bảo đảm mọi side effect đến hệ thống ngoài đều exactly-once.

Nếu sink là API thanh toán không hỗ trợ idempotency, retry sau timeout có thể tạo thao tác trùng. Cần transaction, idempotency key, outbox hoặc giao thức tương ứng để mở rộng bảo đảm đến ranh giới bên ngoài.

### Event replay và thời gian

Khi replay, engine có thể xử lý event nhanh hơn thời gian thực. Nếu logic dùng processing time, kết quả có thể khác lần chạy ban đầu. Nếu logic dùng event time và state/watermark được phục hồi đúng, kết quả có thể tái lập tốt hơn, nhưng vẫn phụ thuộc nguồn dữ liệu, version logic và chính sách late event.

## 12. Trạng thái luôn thay đổi: desired state và reconciliation

Desired-state system mô tả trạng thái cần đạt. Controller quan sát trạng thái hiện tại, tính phần chênh lệch và thực hiện hành động để đưa hệ thống về gần mục tiêu.

~~~text
Desired state
      |
      v
Observe actual state
      |
      v
Compare desired and actual
      |
      v
Compute required changes
      |
      v
Apply changes
      |
      v
Observe again
      |
      +------> repeat
~~~

Ví dụ:

~~~yaml
deployment:
  name: checkout
  desiredReplicas: 3
~~~

Nếu chỉ có hai replica đang chạy, controller yêu cầu tạo thêm một replica. Nếu một replica bị lỗi, controller tiếp tục quan sát và điều chỉnh.

### Reconciliation khác stream aggregation

Stream aggregation tính toán một kết quả từ sự kiện:

~~~text
revenueByMerchant = SUM(payment events)
~~~

Reconciliation quản lý một trạng thái:

~~~text
actualReplicas should converge to desiredReplicas
~~~

Stream processor có thể phát update khi event đến. Controller có thể chạy theo event hoặc polling, nhưng mục tiêu là duy trì invariant hoặc desired state qua thời gian.

### Controller phải chịu được retry và quan sát lặp

Controller có thể đọc cùng một trạng thái nhiều lần, nhận event trùng hoặc chạy lại sau lỗi. Vì vậy:

- Reconcile nên idempotent hoặc có cơ chế tránh lặp hành động.
- Hành động cần kiểm tra version/resource trước khi áp dụng.
- Retry cần backoff và giới hạn.
- Status cần thể hiện progress, readiness và lỗi.
- Controller phải phát hiện drift và có chính sách xử lý.

Không nên giả định một lần reconcile sẽ hoàn thành toàn bộ mục tiêu. Trạng thái thực tế có thể hội tụ dần.

## 13. Drift, convergence và trạng thái mong muốn

Drift là khác biệt giữa desired state và observed state.

Ví dụ:

| Thuộc tính | Mong muốn | Thực tế | Drift |
|---|---:|---:|---|
| Replicas | 3 | 2 | Thiếu 1 |
| Memory limit | 1 GiB | 2 GiB | Cao hơn mong muốn |
| Feature flag | ON | OFF | Chưa đồng bộ |

Controller có thể:

- Tự sửa drift.
- Báo cảnh báo nhưng không tự sửa.
- Chờ phê duyệt.
- Từ chối thay đổi nếu có rủi ro.

Đặc tả phải nói rõ ai có quyền sửa, hệ thống nào là source of truth và hành vi khi người dùng chỉnh trực tiếp tài nguyên.

### Convergence không đồng nghĩa với thành công ngay lập tức

Một controller có thể liên tục thử nhưng không hội tụ do thiếu quota, lỗi mạng, dependency chưa sẵn sàng hoặc policy xung đột. Status nên phân biệt:

- Desired state đã đạt.
- Đang tiến hành.
- Bị chặn bởi dependency.
- Thất bại và có thể retry.
- Thất bại cần can thiệp.

Không chỉ trả một boolean ready nếu người vận hành cần hiểu nguyên nhân và bước tiếp theo.

## 14. Ba mô hình qua các công nghệ khai báo

### SQL

SQL query thông thường mô tả dữ liệu cần đọc từ database. Một lần thực thi trả kết quả theo snapshot và semantics transaction của hệ quản trị.

~~~sql
SELECT merchant_id, SUM(amount)
FROM payments
WHERE status = 'SUCCESS'
GROUP BY merchant_id;
~~~

Muốn kết quả cập nhật liên tục, cần cơ chế riêng như change data capture, materialized view refresh hoặc continuous query engine. Cần biết sản phẩm hỗ trợ loại nào và output semantics ra sao.

### Java Stream

Java Stream mô tả pipeline trên nguồn dữ liệu được duyệt. Với collection hữu hạn, terminal operation tính kết quả rồi kết thúc:

~~~java
long paidCount = orders.stream()
    .filter(order -> order.status() == PAID)
    .count();
~~~

Để xử lý event liên tục, cần một abstraction/runtime khác. Reactive Streams có backpressure để điều tiết luồng dữ liệu, nhưng bản thân backpressure không định nghĩa event-time window, watermark hay state recovery như một stream-processing engine.

### Logic và constraint

Constraint solver thường tìm nghiệm cho một bộ ràng buộc và dữ liệu đầu vào cụ thể. Kết quả có thể là một nghiệm hoặc kết luận không có nghiệm.

Nếu đầu vào thay đổi, hệ thống có thể chạy solver lại hoặc dùng solver hỗ trợ incremental solving. Không nên mặc định một lần giải constraint tự duy trì trạng thái khi thế giới thay đổi.

### DSL

DSL có thể diễn đạt rõ loại kết quả và semantics thời gian:

~~~text
query daily-revenue:
  snapshot at execution
  group payments by merchant
  sum amount
~~~

~~~text
view live-revenue:
  update continuously from payment events
  use event-time windows of 5 minutes
  allow late updates for 10 minutes
  publish upserts by merchant and window
~~~

~~~text
controller inventory-target:
  desired available quantity is 20
  reconcile when observed inventory changes
  retry transient failures with backoff
~~~

Đây là cú pháp minh họa. Engine phải định nghĩa đầy đủ snapshot consistency, event-time semantics, late event, output mode, retry và hành vi side effect.

## 15. Thời gian phải là một phần của hợp đồng khai báo

Một đặc tả liên tục không nên chỉ có biểu thức dữ liệu. Nó cần hợp đồng thời gian và vòng đời.

Các câu hỏi cần trả lời:

- Nguồn dữ liệu hữu hạn hay vô hạn?
- Kết quả được tính một lần hay được duy trì?
- Timestamp nào quyết định thứ tự và window?
- Window có loại nào và độ dài bao nhiêu?
- Watermark được tạo theo quy tắc nào?
- Cho phép late event trong bao lâu?
- Kết quả có thể bị sửa hoặc retract không?
- Khi nào kết quả được xem là final?
- State được lưu và dọn dẹp thế nào?
- Restart/replay có thể xử lý event lặp không?
- Side effect được bảo vệ bằng idempotency/transaction ra sao?
- Với desired state, ai là source of truth và controller xử lý drift thế nào?

### Ví dụ hợp đồng cho dashboard doanh thu

~~~yaml
view: merchant-revenue
source: payment-events
time:
  basis: event-time
  window:
    type: tumbling
    duration: 5m
  watermark:
    allowedLateness: 10m
output:
  mode: upsert
  key: [merchantId, windowStart]
  provisionalUpdates: true
  finalAfterWindowAndLateness: true
state:
  retention: 24h
~~~

Đây là ví dụ cấu trúc, không phải schema của một sản phẩm cụ thể. Mỗi field cần semantics và default rõ ràng.

## 16. Kiểm thử ba loại kết quả

### Kết quả một lần

- Cùng snapshot và cùng version logic cho kết quả xác định.
- Transaction isolation đúng yêu cầu.
- Empty input và null được xử lý rõ.
- Retry hoặc chạy lại không tạo side effect ngoài ý muốn.

### Kết quả cập nhật

- Event đến đúng thứ tự.
- Event đến sai thứ tự.
- Event đến muộn trước và sau watermark.
- Duplicate event.
- Window đóng và phát kết quả cuối.
- Late correction/upsert/retract.
- Restart từ checkpoint.
- Replay không làm tăng tổng hai lần.
- Backpressure và burst load.

### Trạng thái luôn thay đổi

- Actual state đã bằng desired state.
- Actual state bị drift.
- Dependency chưa sẵn sàng.
- Hành động reconcile thất bại.
- Retry và backoff.
- Hai controller hoặc hai tác nhân cùng sửa.
- Người dùng thay desired state trong khi reconcile đang chạy.
- Controller restart và tiếp tục từ observed state.

### Dùng virtual time trong test

Test theo thời gian thực thường chậm và dễ flaky. Nếu engine hỗ trợ test clock hoặc virtual time, có thể điều khiển timestamp, watermark, timer và timeout một cách xác định.

Ví dụ:

1. Đưa event có event time 10:01.
2. Đưa event có event time 10:04.
3. Tiến watermark tới 10:06.
4. Kiểm tra output window 10:00–10:05.
5. Đưa event có event time 10:03 sau watermark.
6. Kiểm tra chính sách late event có phát correction hay không.

Test phải xác nhận cả giá trị lẫn trạng thái final/provisional và loại output.

## 17. Quan sát hệ thống khi thời gian trôi

Một kết quả liên tục có thể sai hoặc chậm dù code không ném exception. Cần metric phản ánh tiến độ và state.

### Với stream processing

- Input event rate.
- Processing throughput.
- Consumer lag.
- Event-time skew.
- Watermark lag.
- Late event count.
- Dropped event count.
- State size và state growth.
- Checkpoint duration/failure.
- Output update/retraction count.
- End-to-end latency.

### Với desired-state controller

- Reconcile frequency.
- Reconcile duration.
- Desired/observed drift.
- Retry count và backoff.
- Dependency readiness.
- Action failure.
- Time-to-convergence.
- Resource quota hoặc API error.

### Với kết quả một lần

- Snapshot/version được đọc.
- Query duration.
- Input row count.
- Result version/time.
- Retry và lỗi transaction.

Nếu chỉ theo dõi CPU và exception, nhóm vận hành có thể không phát hiện watermark đứng yên, state tăng không giới hạn hoặc controller liên tục reconcile mà không hội tụ.

## 18. Những sai lầm thường gặp

### Coi Java Stream là stream processing

Java Stream API chủ yếu xử lý pipeline trên nguồn dữ liệu được duyệt, thường hữu hạn. Nó không tự cung cấp event-time, watermark, checkpoint hoặc continuous state.

### Dùng processing time khi nghiệp vụ cần event time

Sự kiện đến muộn có thể bị xếp sai ngày hoặc sai window. Hãy xác định timestamp theo ý nghĩa nghiệp vụ.

### Cho rằng watermark loại bỏ hoàn toàn late event

Watermark là tiến độ ước lượng theo chính sách. Sự kiện cũ hơn vẫn có thể đến; cần quy định allowed lateness, correction hoặc drop.

### Không giới hạn state

Aggregate, join và dedup có thể giữ dữ liệu vô hạn. Cần window, TTL, retention và chính sách xóa.

### Phát kết quả tạm thời như kết quả cuối

Consumer cần biết output có thể cập nhật hoặc retract. Nếu không, dashboard và báo cáo có thể tạo kết luận sai.

### Giả định exactly-once bao phủ mọi hệ thống ngoài

Engine có thể phục hồi state chính xác nhưng API bên ngoài vẫn nhận request trùng. Cần idempotency, transaction hoặc giao thức sink phù hợp.

### Nhầm stream aggregation với desired-state reconciliation

Aggregation tính kết quả từ event. Reconciliation so sánh desired và observed state rồi thực hiện thay đổi. Hai mô hình có failure mode và side effect khác nhau.

### Không định nghĩa ai sở hữu trạng thái

Nếu người dùng và controller cùng sửa một tài nguyên mà không có source of truth, hệ thống có thể liên tục ghi đè qua lại.

## 19. Quy trình chọn mô hình theo yêu cầu

1. Xác định câu hỏi người dùng cần trả lời.
2. Xác định dữ liệu là snapshot, tập hữu hạn hay luồng vô hạn.
3. Xác định kết quả cần trả một lần, phát thay đổi hay duy trì trạng thái.
4. Chọn timestamp có ý nghĩa: event, ingestion hay processing time.
5. Nếu là stream, định nghĩa window, watermark và late-event policy.
6. Chọn append, upsert hoặc retract cho output.
7. Xác định state cần giữ, retention và recovery.
8. Nếu là desired state, định nghĩa source of truth, drift và convergence.
9. Đặt hợp đồng retry, idempotency và side effect.
10. Xây test cho duplicate, out-of-order, late data, restart và drift.
11. Thiết lập metric cho latency, state, lag và tiến độ hội tụ.

### Bảng chọn nhanh

| Nếu câu hỏi là... | Mô hình phù hợp để xem xét |
|---|---|
| “Tại thời điểm chạy, dữ liệu là gì?” | Snapshot/batch query |
| “Khi có event mới, tổng hợp cần thay đổi thế nào?” | Continuous query/stream processing |
| “Làm sao để hệ thống luôn có ba replica?” | Desired-state controller/reconciliation |
| “Tính một lần trên collection trong ứng dụng?” | Java Stream hoặc collection API |
| “Tìm nghiệm cho bộ ràng buộc hiện tại?” | Constraint solver |

## 20. Checklist review đặc tả thời gian

- Đầu vào bounded hay unbounded?
- Kết quả one-shot, continuously updated hay maintained state?
- Snapshot consistency hoặc source version đã rõ chưa?
- Timestamp nào được dùng và timezone là gì?
- Event có thể đến muộn hoặc sai thứ tự không?
- Watermark và allowed lateness được định nghĩa chưa?
- Window và trigger có phù hợp câu hỏi nghiệp vụ không?
- Output là append, upsert hay retract?
- Consumer có phân biệt provisional và final không?
- State có retention/TTL và giới hạn kích thước không?
- Checkpoint, replay và duplicate handling đã rõ chưa?
- Side effect có idempotency hoặc transaction cần thiết không?
- Desired state có source of truth và quy tắc drift không?
- Có test bằng virtual time và failure injection không?
- Metric có phát hiện lag, watermark stall và thiếu convergence không?

## Kết luận

Kết quả một lần, kết quả cập nhật và trạng thái luôn thay đổi là ba hợp đồng thời gian khác nhau của hệ thống khai báo. Snapshot query tính trên dữ liệu tại một lần đọc; stream processing duy trì phép tính và phát ra append, upsert hoặc retract khi dữ liệu thay đổi; desired-state controller liên tục so sánh trạng thái mong muốn với trạng thái quan sát được và điều chỉnh để hội tụ. Để đặc tả có thể thực thi nhất quán, phải xác định boundedness, event/ingestion/processing time, window, watermark, late event, output mode, state retention, recovery và side effect. Khi những quyết định này được khai báo rõ, engine có thể tối ưu và vận hành phép tính mà người dùng vẫn hiểu kết quả đại diện cho thời điểm nào, có thể thay đổi đến đâu và khi nào trạng thái được xem là đạt mục tiêu.
