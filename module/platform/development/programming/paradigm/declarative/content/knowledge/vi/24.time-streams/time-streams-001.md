# Đặc tả trên tập dữ liệu hữu hạn và trên luồng liên tục

## 1. Hai cách nhìn về dữ liệu

Một chương trình khai báo mô tả dữ liệu cần lấy, điều kiện cần thỏa mãn hoặc kết quả cần duy trì. Cách đặc tả thay đổi đáng kể tùy dữ liệu là một tập hữu hạn đã có đủ phần tử hay một luồng sự kiện tiếp tục xuất hiện theo thời gian.

Ví dụ cùng một câu hỏi nghiệp vụ:

**Có bao nhiêu đơn hàng được thanh toán trong mỗi 5 phút?**

Với tập dữ liệu hữu hạn, hệ thống có thể đọc toàn bộ đơn hàng trong khoảng cần xét, nhóm theo khoảng 5 phút và trả một bảng kết quả hoàn tất.

Với luồng liên tục, hệ thống phải tiếp nhận sự kiện mới, cập nhật kết quả của từng khoảng thời gian, xử lý sự kiện đến trễ, giữ trạng thái nhóm và tiếp tục chạy cho đến khi truy vấn bị dừng.

Sự khác nhau không chỉ nằm ở cách đọc dữ liệu. Nó ảnh hưởng tới ý nghĩa của kết quả, thời điểm kết quả được xem là hoàn chỉnh, bộ nhớ cần giữ, khả năng khôi phục và cách kiểm thử.

## 2. Tập dữ liệu hữu hạn (bounded data)

Tập dữ liệu hữu hạn là nguồn có số phần tử hữu hạn và có thể xác định một thời điểm kết thúc.

Ví dụ:

- Danh sách đơn hàng của một ngày đã đóng sổ.
- File CSV đã tải lên.
- Một bảng dữ liệu trong database tại snapshot cụ thể.
- Một collection Java đã được tạo trong bộ nhớ.
- Kết quả của một truy vấn lịch sử.

Khi engine đã đọc hết nguồn và hoàn tất các phép tính, kết quả có thể được xem là kết quả cuối của lần chạy đó.

Tập hữu hạn không nhất thiết nhỏ hoặc đã nằm trong RAM. Một file nhiều terabyte vẫn là dữ liệu hữu hạn. Engine có thể đọc theo partition, page hoặc chunk mà không cần nạp toàn bộ dữ liệu cùng lúc.

Điểm quan trọng là nguồn có một ranh giới hoàn tất có ý nghĩa.

## 3. Luồng liên tục (unbounded stream)

Luồng liên tục là chuỗi sự kiện mà hệ thống không biết một thời điểm kết thúc tự nhiên:

~~~text
event 1 -> event 2 -> event 3 -> event 4 -> ...
                     thời gian tiếp tục trôi
~~~

Ví dụ:

- Sự kiện click từ website.
- Giao dịch thanh toán.
- Telemetry từ thiết bị.
- Log từ các service.
- Thay đổi trạng thái đơn hàng.
- Sự kiện vị trí từ phương tiện.

Một luồng có thể tiếp tục vô hạn theo góc nhìn của ứng dụng, dù mỗi process hoặc mỗi partition có thể được restart.

Vì không có thời điểm đọc hết toàn bộ nguồn, một truy vấn trên luồng thường là truy vấn liên tục. Nó tạo ra kết quả mới hoặc cập nhật kết quả cũ khi sự kiện đến.

## 4. Bounded/unbounded khác với batch/stream processing

Hai cặp khái niệm này có liên quan nhưng không đồng nghĩa:

| Trục phân loại | Một phía | Phía còn lại |
| --- | --- | --- |
| Dữ liệu | Bounded: có điểm kết thúc | Unbounded: không có điểm kết thúc tự nhiên |
| Cách thực thi | Batch: xử lý một tập theo lần chạy | Streaming: xử lý liên tục khi dữ liệu đến |

Một nguồn hữu hạn có thể được xử lý bằng streaming engine theo từng record. Một nguồn liên tục có thể được chia thành các khoảng thời gian để tạo batch nhỏ hoặc micro-batch.

Ví dụ:

- Batch engine xử lý log của ngày hôm qua là bounded batch.
- Streaming engine đọc một file hữu hạn theo record là bounded streaming.
- Micro-batch engine đọc sự kiện Kafka theo các đợt ngắn là unbounded micro-batch.
- Một truy vấn liên tục xử lý từng sự kiện mới là unbounded record-at-a-time streaming.

Khi mô tả hệ thống, cần nói rõ cả hình dạng nguồn dữ liệu và mô hình thực thi.

## 5. Đặc tả khai báo trên tập hữu hạn

Với dữ liệu hữu hạn, truy vấn thường mô tả một relation đầu ra:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Ý nghĩa:

- Chọn các đơn đã thanh toán.
- Nhóm theo khách hàng.
- Tính tổng tiền của mỗi nhóm.
- Trả về bảng kết quả sau khi query hoàn tất.

Người viết không chỉ định vòng lặp đọc từng row hay cấu trúc hash map để cộng tổng. Database hoặc query engine chọn execution plan phù hợp.

Nếu dữ liệu nguồn không thay đổi trong snapshot và phép tính xác định, cùng query trên cùng snapshot thường cho cùng kết quả.

## 6. Đặc tả khai báo trên luồng liên tục

Trên luồng, cùng yêu cầu cần thêm khái niệm thời gian và phạm vi tích lũy:

~~~text
Với mỗi khách hàng và mỗi cửa sổ 5 phút,
tính tổng giá trị các đơn đã thanh toán.
Tiếp tục cập nhật khi sự kiện mới đến.
~~~

Một đặc tả streaming cần làm rõ:

- Sự kiện thuộc cửa sổ theo thời điểm nào?
- Cửa sổ bắt đầu và kết thúc ra sao?
- Sự kiện đến trễ có được chấp nhận không?
- Khi nào kết quả được phát ra?
- Kết quả đã phát có thể bị sửa lại không?
- Engine giữ state bao lâu?
- Nếu process restart thì state được khôi phục thế nào?
- Khi nguồn phát nhanh hơn consumer, backpressure được xử lý ra sao?

Không có các quyết định này, câu hỏi nghiệp vụ chưa đủ chính xác để tạo một truy vấn streaming có semantics ổn định.

## 7. Relation tĩnh và stream các thay đổi

Một relation tĩnh mô tả trạng thái dữ liệu tại một snapshot. Một stream có thể mô tả:

- Các sự kiện mới được thêm vào.
- Các thay đổi đối với bản ghi đã có.
- Các bản ghi bị xóa.
- Các cập nhật kết quả của một truy vấn liên tục.

Ví dụ một bảng khách hàng có thể thay đổi:

~~~text
INSERT customer 42, tier = GOLD
UPDATE customer 42, tier = PLATINUM
DELETE customer 42
~~~

Đây là một changelog: luồng biểu diễn lịch sử thay đổi của relation.

Một stream event thuần append-only khác với changelog có update/delete. Query engine cần biết nguồn thuộc loại nào để diễn giải đúng aggregation, join và output.

## 8. Append-only, upsert và retract stream

Ba dạng dữ liệu thường gặp:

| Dạng | Nội dung | Ví dụ |
| --- | --- | --- |
| Append-only | Chỉ thêm record mới | Click event |
| Upsert | Thêm hoặc thay giá trị theo key | Bản ghi trạng thái mới nhất |
| Retract/changelog | Thêm, sửa hoặc rút lại kết quả trước | Kết quả aggregate được cập nhật |

Append-only thuận tiện cho đếm sự kiện và tính tổng nếu không có correction.

Upsert yêu cầu key ổn định để xác định bản ghi nào được thay thế.

Retract stream có thể phát một kết quả âm hoặc thông điệp xóa để báo rằng output cũ không còn đúng. Consumer phải hiểu changelog thay vì chỉ cộng mọi record nhận được.

Không được cộng một bản cập nhật upsert như thể đó là một sự kiện nghiệp vụ mới. Làm vậy sẽ đếm trùng trạng thái.

## 9. Một truy vấn liên tục tạo ra kết quả thay đổi

Giả sử stream nhận các đơn hàng:

~~~text
10:01:05  customer=A  total=100
10:02:10  customer=A  total=50
10:03:40  customer=B  total=80
~~~

Trong cửa sổ 5 phút bắt đầu lúc 10:00, tổng hiện tại có thể là:

~~~text
customer A -> 150
customer B -> 80
~~~

Nếu một sự kiện mới của A đến, kết quả có thể cập nhật thành 175. Nếu sự kiện cũ đến trễ sau khi cửa sổ đã được phát kết quả, engine có thể phát correction hoặc bỏ qua tùy chính sách.

Vì vậy kết quả của streaming query thường là một chuỗi phiên bản kết quả theo thời gian, không phải một bảng cuối duy nhất.

## 10. Event time, ingestion time và processing time

Một sự kiện có thể mang nhiều mốc thời gian:

- **Event time:** thời điểm sự kiện thực sự xảy ra trong domain.
- **Ingestion time:** thời điểm hệ thống nhận sự kiện vào nguồn hoặc broker.
- **Processing time:** thời điểm operator xử lý sự kiện.

Ví dụ:

~~~text
Sự kiện thanh toán xảy ra: 10:00:03
Broker nhận sự kiện:       10:00:08
Consumer xử lý:            10:00:11
~~~

Nếu truy vấn thống kê doanh thu theo thời điểm thanh toán, event time thường phản ánh ý nghĩa nghiệp vụ tốt hơn.

Nếu mục tiêu là đo độ trễ hệ thống, ingestion time hoặc processing time có thể phù hợp hơn.

Không nên dùng processing time thay event time chỉ vì nó dễ lấy. Hai lựa chọn trả lời hai câu hỏi khác nhau.

## 11. Sự kiện đến sai thứ tự

Trong hệ thống phân tán, thứ tự sự kiện đến không nhất thiết trùng với thứ tự xảy ra:

~~~text
Event time:
  10:00 -> 10:01 -> 10:02 -> 10:03

Arrival order:
  10:00 -> 10:03 -> 10:01 -> 10:02
~~~

Nguyên nhân có thể là:

- Network delay.
- Retry.
- Nhiều producer.
- Partition khác nhau.
- Thiết bị offline rồi gửi lại dữ liệu.
- Broker hoặc consumer xử lý song song.

Nếu engine nhóm theo event time nhưng giả định dữ liệu đến đúng thứ tự, nó có thể đóng cửa sổ quá sớm và bỏ sót sự kiện.

## 12. Watermark là gì?

Watermark là mốc tiến độ event-time mà engine dùng để biểu thị rằng nó đang xem các sự kiện có event time nhỏ hơn mốc đó là đã đến đủ theo giả định của nguồn và chiến lược watermark.

Ví dụ:

~~~text
Watermark = 10:05
~~~

có thể được hiểu là engine đang giả định các sự kiện có event time trước 10:05 đã được quan sát. Đây là giả định về tiến độ, không phải bằng chứng tuyệt đối rằng không có late event nào xuất hiện nữa.

Watermark giúp engine quyết định khi nào một cửa sổ có thể phát kết quả hoặc khi nào state cũ có thể được dọn.

Watermark được tạo theo quy tắc của nguồn hoặc engine, ví dụ dựa trên maximum observed event time trừ đi một khoảng out-of-order bound. Khoảng này là cách ước lượng độ trễ khi tạo watermark; nó không nhất thiết giống allowed lateness dùng để giữ state sau khi cửa sổ đã phát kết quả.

Trong nguồn có nhiều partition, watermark tổng hợp thường bị giới hạn bởi partition đang tiến chậm nhất. Một partition tạm thời không có dữ liệu có thể làm watermark đứng yên và giữ state lâu hơn. Engine có thể hỗ trợ đánh dấu partition idle sau một khoảng không hoạt động, nhưng quyết định đó cần thận trọng: nếu partition thực ra chỉ bị chậm rồi gửi lại event cũ, watermark có thể đã tiến quá xa.

## 13. Watermark không phải thời điểm đóng cửa tuyệt đối

Một sự kiện có event time nhỏ hơn watermark vẫn có thể đến sau đó.

Ví dụ:

~~~text
Watermark hiện tại: 10:10
Sự kiện mới đến:   event time = 10:04
~~~

Sự kiện này là late event theo watermark hiện tại.

Hệ thống phải có chính sách:

- Bỏ qua sự kiện quá trễ.
- Chấp nhận trong một khoảng allowed lateness.
- Cập nhật kết quả cũ và phát correction.
- Ghi sự kiện vào luồng xử lý riêng để backfill.
- Đưa vào dead-letter hoặc quarantine để điều tra.

Chọn chính sách nào phụ thuộc yêu cầu nghiệp vụ và chi phí lưu state.

## 14. Cửa sổ thời gian (window)

Một stream vô hạn thường cần chia thành các phạm vi hữu hạn để tính aggregate:

- Đếm click trong mỗi phút.
- Tổng doanh thu trong mỗi giờ.
- Số lỗi trong 10 phút gần nhất.
- Trung bình nhiệt độ theo phiên thiết bị.

Window giới hạn tập sự kiện tham gia một phép tính. Nhờ đó engine có thể duy trì state theo từng cửa sổ và dọn state khi không còn cần thiết.

Window phải định nghĩa:

- Kích thước hoặc quy tắc bắt đầu/kết thúc.
- Time attribute được dùng.
- Timezone nếu dùng lịch địa phương.
- Trigger phát kết quả.
- Chính sách late event.
- Thời điểm dọn state.

## 15. Tumbling window

Tumbling window có độ dài cố định, không chồng lấn:

~~~text
|---- 5 phút ----|---- 5 phút ----|---- 5 phút ----|
10:00          10:05          10:10          10:15
~~~

Mỗi event time thuộc đúng một cửa sổ nếu các biên được định nghĩa rõ.

Ví dụ:

- 10:00:00 đến trước 10:05:00 thuộc cửa sổ đầu.
- 10:05:00 đến trước 10:10:00 thuộc cửa sổ thứ hai.

Một cách quy định phổ biến là khoảng nửa mở [start, end), bao gồm start và không bao gồm end. Điều này tránh một sự kiện ở đúng biên bị tính vào hai cửa sổ.

## 16. Sliding hoặc hopping window

Sliding window có thể chồng lấn:

~~~text
Window A: |------ 10 phút ------|
Window B:       |------ 10 phút ------|
Window C:             |------ 10 phút ------|
~~~

Ví dụ cửa sổ dài 10 phút, trượt mỗi 1 phút. Một sự kiện có thể thuộc nhiều cửa sổ.

Hopping window thường được mô tả bằng hai tham số:

- Size: độ dài cửa sổ.
- Slide: khoảng cách giữa hai lần bắt đầu.

Nếu slide nhỏ hơn size, cửa sổ chồng lấn. Nếu slide bằng size, kết quả tương tự tumbling window với cùng cách căn biên.

Sliding/hopping window hữu ích cho rolling metrics nhưng cần nhiều state và phép tính hơn tumbling window.

## 17. Session window

Session window nhóm các sự kiện gần nhau theo một khoảng không hoạt động (inactivity gap):

~~~text
Events:  10:00  10:01  10:02            10:20  10:21
Gap:       |-----|-----|                 |-----|

Session 1: 10:00 - 10:02
Session 2: 10:20 - 10:21
~~~

Ví dụ session gap 5 phút:

- Các sự kiện liên tiếp cách nhau không quá 5 phút thuộc cùng phiên.
- Khi khoảng cách vượt quá gap, phiên trước có thể kết thúc.

Một sự kiện đến trễ có thể nối hai session trước đó thành một session lớn hơn. Vì vậy session window có thể phải merge state và phát correction.

## 18. Window theo thời gian và window theo số lượng

Không phải mọi window đều dựa trên thời gian:

- Time window: nhóm theo event time hoặc processing time.
- Count window: nhóm mỗi N sự kiện.
- Session window: nhóm theo khoảng cách giữa các sự kiện.
- Global window: gom toàn bộ sự kiện vào một phạm vi logic, cần trigger riêng để phát kết quả.

Count window phụ thuộc thứ tự nhận hoặc thứ tự partition. Nó không nhất thiết tương ứng một khoảng thời gian nghiệp vụ.

Global window trên nguồn vô hạn không thể tự hoàn tất nếu không có trigger, eviction hoặc điều kiện dừng.

## 19. Biên cửa sổ và timezone

Một ngày nghiệp vụ không nhất thiết là 24 giờ UTC. Ví dụ ngày tại một timezone có thể có 23 hoặc 25 giờ khi chuyển đổi daylight saving time.

Nếu yêu cầu là doanh thu theo ngày địa phương:

- Xác định timezone nghiệp vụ.
- Chuyển mốc event time sang lịch địa phương theo quy tắc rõ.
- Xác định biên ngày theo timezone đó.
- Xử lý thay đổi offset theo lịch.
- Lưu hoặc truyền Instant cùng timezone/calendar context cần thiết.

Không cộng cố định 24 giờ để tìm đầu ngày kế tiếp nếu domain dùng timezone có daylight saving time.

## 20. Trigger: khi nào phát kết quả?

Window xác định sự kiện nào thuộc phạm vi. Trigger xác định khi nào engine phát kết quả.

Một engine có thể phát:

- Khi event đầu tiên đến.
- Sau mỗi sự kiện.
- Theo chu kỳ processing time.
- Khi watermark đi qua cuối cửa sổ.
- Khi có late event trong allowed lateness.
- Khi điều kiện số lượng hoặc trạng thái được thỏa.

Trigger sớm có thể cho kết quả nhanh hơn nhưng kết quả có thể chưa hoàn chỉnh. Trigger muộn chờ nhiều dữ liệu hơn nhưng tăng latency.

Đặc tả cần phân biệt early result, on-time result và late correction nếu engine hỗ trợ các loại output này.

## 21. Allowed lateness và correction

Allowed lateness là khoảng thời gian engine tiếp tục giữ state để chấp nhận event đến sau khi watermark đã đi qua cuối cửa sổ.

Allowed lateness thường được tính theo tiến độ watermark, không đơn giản là số phút đồng hồ thực đã trôi qua. Engine có thể giữ state tới khi watermark vượt qua window end cộng allowed lateness; quy tắc biên chính xác phụ thuộc framework.

Ví dụ:

- Window kết thúc tại 10:05.
- Watermark đạt 10:05 lúc 10:07.
- Allowed lateness là 2 phút.
- State có thể được giữ tới khoảng watermark 10:07, tùy semantics engine.

Nếu event thuộc cửa sổ đến trong thời gian được chấp nhận, engine có thể cập nhật aggregate và phát một bản ghi correction.

Khi hết allowed lateness, event muộn hơn có thể bị drop hoặc đưa sang side output. Thời điểm và quy tắc chính xác tùy engine.

## 22. Kết quả append, update hay retract

Một streaming query có thể phát kết quả theo nhiều dạng:

**Append output:** chỉ phát row mới, không sửa row đã phát.

**Upsert output:** phát bản ghi mới thay thế giá trị cũ theo key.

**Retract output:** phát thông điệp rút lại kết quả cũ rồi thêm kết quả mới.

Ví dụ aggregate của cửa sổ:

~~~text
10:00-10:05, customer=A, total=100
~~~

Khi late event làm tổng thành 125, engine có thể:

- Upsert total=125 cho key cửa sổ/khách hàng.
- Retract total=100 rồi add total=125.
- Chỉ phát correction ở một output topic riêng.

Consumer phải hiểu output contract. Nếu consumer cộng cả 100 và 125 như hai kết quả mới, nó sẽ tính sai.

## 23. Stateful và stateless operators

Stateless operator chỉ cần xử lý từng record mà không phải nhớ lịch sử để tính kết quả:

- Map field.
- Filter theo một event.
- Parse schema.
- Chuyển đổi định dạng.

Stateful operator cần nhớ thông tin qua nhiều event:

- Count hoặc sum theo key.
- Deduplication trong một khoảng thời gian.
- Join hai stream.
- Sessionization.
- Pattern detection.
- Window aggregate.

State có thể tăng theo số key, số cửa sổ, thời gian giữ và cardinality dữ liệu. Đặc tả streaming cần nói rõ state lifetime và điều kiện cleanup.

## 24. Keyed state và aggregation

Ví dụ tính tổng tiền theo customer:

~~~text
key = customer_id
state[key] = running_total

on event:
  state[key] += event.total
~~~

Đây là cách minh họa trạng thái, không phải yêu cầu người viết DSL phải mô tả vòng lặp cập nhật. Đặc tả khai báo có thể chỉ nói:

~~~text
GROUP BY customer_id
COMPUTE SUM(total)
~~~

Engine chọn cách lưu state, partition key, checkpoint và cập nhật kết quả.

Key cần ổn định và có semantics rõ. Nếu key thay đổi, engine có thể xem đó là một nhóm khác và không tự biết cần chuyển state cũ.

## 25. State không thể tăng vô hạn mà không có chính sách

Một aggregation theo key trên stream vô hạn có thể giữ một entry cho mỗi key đã từng xuất hiện. Nếu key cardinality tăng liên tục, state có thể tăng mãi.

Các chiến lược:

- Window state có thời hạn.
- TTL theo thời gian processing hoặc event.
- Giới hạn số key.
- Approximate aggregation.
- Compaction hoặc materialized state.
- Lưu state ngoài bộ nhớ.
- Xóa state khi nhận tombstone hoặc kết thúc session.

TTL làm giảm state nhưng có thể thay đổi semantics nếu event đến sau thời hạn. Cần xác định state expiry là một phần của hợp đồng nghiệp vụ hay chỉ là giới hạn vận hành.

## 26. Stream-stream join

Join hai stream thường cần giữ state của cả hai phía vì một event có thể đến trước event ghép cặp:

~~~text
Orders stream ----\
                   +---- Join by customer/order key
Payments stream --/
~~~

Ví dụ ghép OrderCreated với PaymentReceived theo order_id. Nếu payment đến trước hoặc sau order, engine cần giữ một phía để chờ phía còn lại.

Không giới hạn thời gian, state có thể tăng vô hạn. Vì vậy stream-stream join thường cần time window, temporal bound hoặc chính sách retention.

## 27. Window join và temporal join

Window join chỉ ghép sự kiện nằm trong phạm vi thời gian được định nghĩa:

~~~text
Order event time:   10:00
Payment event time: 10:03
Join interval:      ±5 phút
Result:             match
~~~

Temporal join có thể ghép event với phiên bản dimension hoặc bảng trạng thái tại một thời điểm xác định.

Ví dụ đơn hàng cần được gắn với tier khách hàng tại thời điểm tạo đơn, không phải tier hiện tại ở thời điểm query chạy.

Đặc tả phải nêu:

- Join key.
- Time attribute của mỗi phía.
- Khoảng thời gian cho phép.
- Chính sách late event.
- Chính sách khi có nhiều phiên bản phù hợp.
- Cách xử lý unmatched event.

## 28. Stream-table duality

Một bảng có thể được xem như trạng thái hiện tại của các thay đổi đã nhận. Một stream changelog có thể được áp dụng để duy trì bảng đó.

~~~text
Initial table
    |
    v
Changes: insert/update/delete
    |
    v
Materialized current table
~~~

Ngược lại, thay đổi của một bảng có thể được phát thành stream để downstream xử lý.

Stream-table duality giúp kết nối truy vấn lịch sử và xử lý sự kiện liên tục, nhưng phải xác định:

- Key của bảng.
- Semantics của update/delete.
- Snapshot ban đầu.
- Offset hoặc vị trí bắt đầu changelog.
- Cách đồng bộ snapshot và stream để không mất hoặc lặp thay đổi.

## 29. Incremental view maintenance

Một truy vấn batch có thể được hiểu như định nghĩa một view. Khi dữ liệu nguồn thay đổi, engine có thể cập nhật view bằng phần chênh lệch thay vì tính lại toàn bộ.

Ví dụ view:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
GROUP BY customer_id;
~~~

Nếu thêm một đơn hàng mới của customer A trị giá 50, aggregate có thể cập nhật bằng cách cộng 50 vào state của A.

Nếu một đơn hàng bị xóa hoặc total thay đổi, engine cần biết delta âm và delta dương để điều chỉnh kết quả. Đây là lý do changelog và retract semantics quan trọng.

Incremental view maintenance là một cách triển khai hiệu quả cho truy vấn liên tục. Nó không thay đổi định nghĩa logic của view, nhưng yêu cầu engine duy trì đủ state để tính delta chính xác.

## 30. Aggregate trên stream và ý nghĩa của kết quả

Các aggregate có đặc điểm state khác nhau:

| Aggregate | State điển hình | Ghi chú |
| --- | --- | --- |
| COUNT | Bộ đếm | Có thể điều chỉnh bằng delta |
| SUM | Tổng tích lũy | Cần xử lý update/delete |
| AVG | Sum và count | Không chỉ giữ giá trị trung bình |
| MIN/MAX | Giá trị cực trị và cấu trúc hỗ trợ | Xóa giá trị cực trị có thể cần state bổ sung |
| DISTINCT count | Tập key hoặc cấu trúc xấp xỉ | State có thể lớn |
| Percentile | Cấu trúc thống kê | Có thể dùng thuật toán xấp xỉ |

Một aggregate được cập nhật tăng dần không nhất thiết chỉ cần một biến scalar. Ví dụ AVG phải giữ tổng và số phần tử; nếu xóa một phần tử, cần trừ giá trị và giảm count.

## 31. Approximate aggregation

Với luồng lớn, một số thống kê có thể chấp nhận sai số:

- Cardinality estimate.
- Frequency heavy hitters.
- Quantile/percentile.
- Distinct count.

Các cấu trúc như HyperLogLog hoặc Count-Min Sketch giảm bộ nhớ nhưng trả kết quả ước lượng.

Đặc tả phải nêu:

- Sai số kỳ vọng hoặc giới hạn.
- Confidence level nếu có.
- Kích thước state.
- Khả năng merge giữa partition.
- Hành vi khi có delete/retract.

Không được trình bày kết quả xấp xỉ như giá trị chính xác. Một số thuật toán phù hợp với append-only stream nhưng khó hỗ trợ retract; cần kiểm tra capability của engine.

## 32. Exactly-once không chỉ là một từ khóa

Streaming system thường nói về các mức xử lý:

- **At-most-once:** một event có thể bị mất nhưng không được xử lý lặp theo contract.
- **At-least-once:** event được xử lý ít nhất một lần, có thể lặp.
- **Exactly-once effect:** kết quả quan sát được tương đương như mỗi event chỉ được áp dụng một lần trong phạm vi được bảo đảm.

Exactly-once thường phụ thuộc vào:

- Source offset hoặc vị trí đọc.
- Checkpoint state.
- Transactional sink hoặc idempotent write.
- Khả năng khôi phục nhất quán giữa state và output.
- Ranh giới của hệ thống được bảo đảm.

Không nên hiểu exactly-once là event chỉ đi qua mạng đúng một lần. Retry và replay vẫn có thể xảy ra; điều cần bảo đảm là hiệu ứng cuối cùng không bị nhân đôi trong phạm vi contract.

## 33. Idempotency và deduplication

Một sink idempotent có thể nhận cùng một thao tác nhiều lần mà trạng thái cuối không thay đổi thêm.

Ví dụ ghi trạng thái đơn hàng theo event_id hoặc version:

~~~text
UPSERT order_state
KEY order_id
APPLY only if event_version > stored_version
~~~

Deduplication có thể dùng event_id và state lưu các ID đã xử lý trong một khoảng thời gian.

Deduplication cần retention policy. Nếu quên ID quá sớm, một retry cũ có thể bị coi là event mới. Nếu giữ mãi, state có thể tăng không giới hạn.

Idempotency ở sink không tự giải quyết việc cập nhật state và commit offset không nhất quán. Cần xem toàn bộ transaction/checkpoint boundary.

## 34. Checkpoint và recovery

Checkpoint lưu trạng thái cần thiết để tiếp tục xử lý sau lỗi:

- Source offsets.
- Window state.
- Keyed aggregate state.
- Join buffers.
- Timers.
- Watermark progress.
- Sink transaction metadata nếu được hỗ trợ.

Khi restart, engine khôi phục checkpoint rồi replay phần dữ liệu chưa được commit theo contract.

Checkpoint quá thường xuyên có thể tốn I/O; quá thưa có thể tăng thời gian recovery và lượng replay. Đặc tả cần xác định recovery objective và durability yêu cầu.

## 35. Backpressure và tốc độ nguồn

Nếu producer phát nhanh hơn tốc độ consumer xử lý, queue hoặc buffer sẽ tăng.

~~~text
Producer rate: 100,000 events/s
Consumer rate:  60,000 events/s
Backlog:       tăng theo thời gian
~~~

Backpressure là cơ chế điều tiết để consumer báo khả năng tiếp nhận hoặc hệ thống giảm tốc nguồn khi có thể.

Các chiến lược:

- Demand-based flow control.
- Bounded buffer.
- Pause/resume partition.
- Scale out consumer.
- Drop hoặc sample theo policy.
- Tăng parallelism nếu bottleneck có thể chia.

Không nên âm thầm drop event nghiệp vụ quan trọng để giữ latency thấp. Nếu cần sampling, đó phải là semantics được công bố.

## 36. Ordering và partitioning

Một stream có thể được chia partition để xử lý song song. Thứ tự thường chỉ được bảo đảm trong một partition hoặc theo key tùy nền tảng.

Nếu cần thứ tự theo order_id:

- Partition theo order_id.
- Xác định event sequence/version.
- Xử lý duplicate và out-of-order.
- Không giả định thứ tự toàn cục giữa mọi partition.

Partition key không cân bằng có thể gây hot partition. Một customer có lưu lượng quá lớn có thể làm một worker quá tải dù tổng cluster còn tài nguyên.

## 37. Event schema và schema evolution

Event stream tồn tại lâu, producer và consumer có thể được triển khai ở các thời điểm khác nhau. Schema cần có version và quy tắc tương thích:

- Thêm field optional.
- Thay đổi type.
- Đổi tên field.
- Thay enum value.
- Thay semantics của timestamp.
- Thay key hoặc partition strategy.

Thêm field bắt buộc mà consumer cũ không hiểu có thể làm pipeline lỗi. Đổi ý nghĩa field mà giữ nguyên tên có thể nguy hiểm hơn lỗi parse vì kết quả vẫn có vẻ hợp lệ.

Schema registry hoặc contract version giúp producer/consumer kiểm tra tương thích trước khi phát hành.

## 38. Null, missing và tombstone trong stream

Trong event stream, cần phân biệt:

- Field không xuất hiện.
- Field có giá trị null.
- Event chứa tombstone biểu thị xóa key.
- Event có giá trị mặc định.

Một tombstone không giống một event với payload null tùy ý. Với compacted topic hoặc upsert changelog, tombstone có thể có semantics xóa trạng thái hiện tại của key.

Query cần xác định missing/null ảnh hưởng đến filter, join và aggregate ra sao. Không nên coi thiếu field là 0 hoặc false nếu contract không quy định.

## 39. Java Stream và luồng dữ liệu liên tục

Java Stream API trong java.util.stream mô tả pipeline thao tác trên nguồn dữ liệu. Nó thường được dùng với collection hữu hạn:

~~~java
List<Order> paid = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .toList();
~~~

Pipeline chỉ thực sự duyệt khi có terminal operation. Với nguồn hữu hạn, terminal operation như toList có thể hoàn tất.

Java Stream cũng có thể được tạo từ nguồn không kết thúc:

~~~java
Stream<Long> sequence = Stream.iterate(0L, n -> n + 1);
~~~

Nếu gọi terminal operation cần duyệt toàn bộ stream, chương trình có thể không bao giờ kết thúc. Có thể giới hạn:

~~~java
List<Long> firstTen = sequence.limit(10).toList();
~~~

Java Stream không tự cung cấp đầy đủ semantics của event-time windows, watermark, checkpoint, durable state hay distributed recovery. Đó là trách nhiệm của streaming framework hoặc ứng dụng khác.

## 40. Reactive Streams và demand

Reactive Streams mô tả giao tiếp bất đồng bộ giữa Publisher và Subscriber, trong đó Subscriber có thể yêu cầu số phần tử muốn nhận qua demand.

Điều này giúp điều tiết tốc độ truyền và hạn chế buffer không giới hạn.

Java Flow API cung cấp các interface Publisher, Subscriber, Subscription và Processor. Một framework streaming có thể xây dựng trên cơ chế này.

Backpressure giải quyết luồng dữ liệu và khả năng tiếp nhận. Nó không tự giải quyết event-time semantics, windowing, late event hoặc exactly-once.

## 41. SQL batch và continuous SQL

SQL truyền thống thường mô tả truy vấn trên dữ liệu hiện có:

~~~sql
SELECT customer_id, COUNT(*)
FROM orders
GROUP BY customer_id;
~~~

Continuous SQL áp dụng ý tưởng truy vấn quan hệ cho nguồn thay đổi liên tục. Kết quả được cập nhật khi có event hoặc changelog mới.

Một cú pháp minh họa theo một số streaming SQL dialect:

~~~sql
SELECT
    customer_id,
    window_start,
    window_end,
    COUNT(*) AS order_count
FROM TABLE(
    TUMBLE(
        TABLE orders,
        DESCRIPTOR(event_time),
        INTERVAL '5' MINUTE
    )
)
GROUP BY customer_id, window_start, window_end;
~~~

Cú pháp window function và watermark khác nhau giữa các engine. Ví dụ này minh họa ý tưởng, không phải SQL portable cho mọi database.

## 42. Continuous query có thể phát changelog

Một query GROUP BY trên stream có thể cập nhật tổng sau mỗi event. Output không nhất thiết chỉ là append row:

~~~text
Initial:
  customer=A, count=1

After next event:
  customer=A, count=2
~~~

Nếu sink chỉ hỗ trợ append, consumer có thể nhận cả hai phiên bản và phải hiểu chúng là snapshot/correction theo contract. Nếu sink hỗ trợ upsert, engine có thể ghi đè theo key.

Đặc tả output cần nói rõ:

- Primary key của kết quả.
- Append/upsert/retract mode.
- Có thể phát update trước khi window hoàn tất không?
- Có correction sau watermark không?
- Consumer phải xử lý version như thế nào?

## 43. DSL cho bounded và unbounded query

Một DSL có thể biểu diễn cùng phép tính trên hai loại nguồn:

~~~text
query PaidOrders {
  from orders
  where status == PAID
  select customerId, total
}
~~~

Với bounded source, query trả kết quả sau khi đọc hết nguồn.

Với unbounded source, query có thể chạy liên tục nhưng cần output mode và state policy. Nếu có aggregate, cần window hoặc một chiến lược state lifetime phù hợp.

Một DSL nên buộc người viết khai báo những thông tin cần thiết thay vì tự giả định:

- Source bounded hay unbounded.
- Time attribute.
- Window strategy.
- Watermark/late data policy.
- Output mode.
- Retention và state limit.
- Delivery/recovery contract.

## 44. Execution engine và plan cho stream

Một streaming plan có thể gồm:

~~~text
Source
  |
  v
Parse / Validate
  |
  v
Assign event time
  |
  v
Watermark generation
  |
  v
Key / Window
  |
  v
Stateful aggregate
  |
  v
Trigger / Changelog
  |
  v
Sink
~~~

Engine có thể chạy record-at-a-time hoặc micro-batch. Dù cách thực thi khác nhau, semantics của event time, window, late event và output phải được định nghĩa.

Plan cũng cần mô tả partitioning, parallelism, state backend, checkpoint interval và sink transaction nếu các yếu tố đó ảnh hưởng đến bảo đảm kết quả.

## 45. Determinism và replay

Một truy vấn có thể được replay từ đầu hoặc từ checkpoint để khôi phục kết quả. Để replay tái lập:

- Event có ID hoặc offset ổn định.
- Schema version được giữ.
- Function trong query có semantics xác định.
- Event time lấy từ payload hoặc nguồn đã xác định.
- Không phụ thuộc clock hiện tại ngầm định.
- External lookup có version/snapshot hoặc được ghi nhận.
- Randomness phải được seed hoặc loại khỏi phép tính cần tái lập.

Nếu query gọi API lấy tỷ giá hiện tại, replay một tháng sau có thể cho kết quả khác. Cần dùng rate snapshot tại thời điểm nghiệp vụ hoặc lưu kết quả lookup vào event.

## 46. Xử lý lỗi và dead-letter stream

Một event có thể không parse được hoặc vi phạm schema:

- Thiếu key.
- Timestamp sai format.
- Decimal không hợp lệ.
- Enum value không biết.
- Payload vượt kích thước.
- Version không tương thích.

Chính sách:

- Fail pipeline.
- Bỏ event có ghi nhận.
- Đưa event vào dead-letter stream.
- Quarantine theo partition/key.
- Retry nếu lỗi tạm thời.

Không nên retry vô hạn lỗi dữ liệu không thể sửa. Dead-letter record nên chứa source offset, schema version, error code và metadata đủ để điều tra mà không lộ dữ liệu nhạy cảm.

## 47. Testing bounded query

Với dữ liệu hữu hạn, test thường:

1. Tạo fixture.
2. Chạy query.
3. Đọc kết quả hoàn tất.
4. So sánh với expected result.

Nên kiểm thử:

- Empty input.
- Một phần tử.
- Duplicate.
- Null/missing.
- Boundary value.
- Ordering nếu contract yêu cầu.
- Aggregation và join.
- Schema version.

Với query SQL, cần phân biệt bag semantics có duplicate với set semantics nếu test so sánh kết quả.

## 48. Testing stream query

Test stream cần điều khiển thời gian và thứ tự sự kiện:

- Event đến đúng thứ tự.
- Event đến sai thứ tự.
- Event đúng tại window boundary.
- Event đến sau watermark.
- Event trong allowed lateness.
- Event đến sau khi state bị cleanup.
- Duplicate event và retry.
- Restart từ checkpoint.
- Backpressure.
- Schema evolution.

Không nên chỉ dùng sleep theo thời gian thật để kiểm thử watermark. Test harness nên cung cấp virtual clock, event timestamp và watermark có thể điều khiển.

## 49. Deterministic stream test với virtual time

Một test minh họa:

~~~text
Given:
  window size = 5 minutes
  allowed lateness = 2 minutes

Send:
  event A at 10:01, amount=100
  event B at 10:03, amount=50

Advance watermark to 10:05
Expect:
  window [10:00, 10:05), total=150

Send late event C at 10:04, amount=25
Advance watermark within allowed lateness
Expect:
  correction total=175
~~~

Test cần chỉ rõ output mode để biết correction được biểu diễn bằng upsert hay retract/add.

## 50. Kiểm thử recovery và delivery guarantees

Để kiểm thử exactly-once effect:

1. Gửi một tập event có ID xác định.
2. Cho engine cập nhật state.
3. Inject failure quanh checkpoint hoặc sink commit.
4. Restart từ checkpoint.
5. Cho replay hoàn tất.
6. Kiểm tra output không bị mất hoặc nhân đôi theo contract.

Test nên bao phủ lỗi trước/sau commit, timeout khi sink chưa rõ trạng thái và retry cùng event.

Chỉ kiểm tra consumer nhận mỗi message một lần là chưa đủ. Cần kiểm tra hiệu ứng ở sink hoặc bảng trạng thái cuối.

## 51. Quan sát và vận hành streaming job

Các chỉ số hữu ích:

- Input events per second.
- Processing throughput.
- Backlog và consumer lag.
- Event-time lag so với watermark.
- Late event count.
- Dropped/quarantined event count.
- State size.
- Checkpoint duration/failure.
- Restart count.
- Sink commit latency.
- Output correction/retraction count.
- P50/P95/P99 processing latency.

Watermark bị chậm có thể khiến window state không được dọn và output cuối bị trì hoãn. Throughput thấp hơn input rate làm backlog tăng. State tăng bất thường có thể chỉ ra key cardinality hoặc TTL sai.

## 52. Chọn semantics theo yêu cầu nghiệp vụ

| Câu hỏi | Lựa chọn cần xác định |
| --- | --- |
| Dữ liệu có điểm kết thúc không? | Bounded hoặc unbounded |
| Cần kết quả cuối hay cập nhật liên tục? | Batch result hoặc continuous output |
| Thời gian nào định nghĩa sự kiện? | Event, ingestion hoặc processing time |
| Cần nhóm theo khoảng nào? | Tumbling, hopping, session hoặc count window |
| Khi nào kết quả được phát? | Trigger và watermark |
| Có chấp nhận event muộn không? | Allowed lateness/correction |
| Output có sửa kết quả cũ không? | Append, upsert hoặc retract |
| State giữ bao lâu? | Window, TTL và cleanup |
| Khi lỗi thì xử lý ra sao? | Checkpoint, replay, idempotency |
| Tốc độ vượt khả năng xử lý? | Backpressure và capacity policy |

Không có một cấu hình streaming tối ưu cho mọi domain. Chọn semantics theo câu hỏi nghiệp vụ trước, sau đó mới chọn engine và cấu hình vận hành.

## 53. Ví dụ end-to-end: doanh thu theo cửa sổ 5 phút

### Đặc tả

~~~text
Với mỗi customer:
  tính tổng amount của các payment thành công
  theo cửa sổ event-time 5 phút.

Watermark:
  event-time out-of-order bound là 2 phút.

Allowed lateness:
  giữ state thêm 2 phút theo watermark sau cuối cửa sổ.

Output:
  upsert theo (window_start, customer_id).

Late event:
  cập nhật tổng và phát correction trong allowed lateness.
~~~

### Event schema

~~~json
{
  "eventId": "evt-1001",
  "customerId": "cust-42",
  "status": "SUCCEEDED",
  "amount": {
    "value": "125.00",
    "currency": "USD"
  },
  "eventTime": "2026-12-09T10:02:15Z"
}
~~~

### Logical plan

~~~text
Source(payments)
  |
Validate schema and deduplicate eventId
  |
Assign eventTime
  |
Watermark(eventTime, outOfOrderness=2m)
  |
Filter(status = SUCCEEDED)
  |
TumblingWindow(size=5m, allowedLateness=2m)
  |
GroupBy(window_start, customer_id)
  |
Sum(amount)
  |
Upsert(key=(window_start, customer_id))
  |
Sink(revenue_by_customer_5m)
~~~

### Một chuỗi sự kiện

~~~text
10:01 event A, customer 42, amount 100
10:03 event B, customer 42, amount 25
10:06 observe event with eventTime 10:07; watermark passes 10:05
10:07 late event C, eventTime 10:04, amount 10
  (watermark chưa vượt 10:07)
~~~

Kết quả cửa sổ [10:00, 10:05):

- Kết quả ban đầu: 125 USD.
- Sau late event: 135 USD.
- Sink upsert cùng key với giá trị mới.

Kết quả này đúng nếu late event vẫn nằm trong allowed lateness, watermark/trigger của engine cho phép correction và amount được cộng theo cùng currency. Nếu có nhiều currency, query phải group theo currency hoặc có quy tắc quy đổi có thời điểm hiệu lực.

## 54. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Coi unbounded stream như một List | Terminal operation không bao giờ hoàn tất | Định nghĩa query liên tục và output |
| Dùng processing time thay event time | Báo cáo sai theo thời điểm nghiệp vụ | Chọn time attribute tường minh |
| Giả định event luôn đúng thứ tự | Bỏ sót late event | Watermark và lateness policy |
| Không giới hạn state | Bộ nhớ tăng không ngừng | Window, TTL, cleanup |
| Cộng mọi upsert như event mới | Đếm trùng | Key và changelog semantics |
| Gọi correction là append mới | Consumer tính sai tổng | Định nghĩa output mode |
| Dùng exactly-once mà không xét sink | Hiệu ứng vẫn có thể lặp | Transaction/idempotency |
| Test bằng sleep thực | Flaky và chậm | Virtual time |
| Không kiểm soát backpressure | Queue tăng và job trễ | Demand, bounded buffer, capacity |
| Replay phụ thuộc clock ngoài | Kết quả không tái lập | Snapshot input và function |

## 55. Checklist thiết kế đặc tả cho bounded và unbounded data

Trước khi triển khai, hãy xác định:

- Source bounded hay unbounded?
- Có snapshot hoặc điểm bắt đầu rõ ràng không?
- Query trả kết quả hoàn tất hay continuous changelog?
- Event time, ingestion time hay processing time là chuẩn?
- Có partition key và ordering contract không?
- Window loại nào, size/slide/gap bao nhiêu?
- Window boundary và timezone được định nghĩa thế nào?
- Watermark được tạo ra sao?
- Allowed lateness và late-event output là gì?
- Trigger phát kết quả khi nào?
- Output append, upsert hay retract?
- Stateful operator giữ key/state bao lâu?
- Stream-stream join có time bound không?
- Deduplication key và retention là gì?
- Checkpoint và recovery bảo đảm tới đâu?
- Exactly-once effect có bao phủ sink không?
- Backpressure và overload policy là gì?
- Schema evolution tương thích ra sao?
- Test có virtual time, replay và fault injection không?
- Metrics có theo dõi lag, state, watermark và late events không?

## Kết luận

Đặc tả trên tập dữ liệu hữu hạn thường mô tả một kết quả có thể hoàn tất sau khi engine đọc hết nguồn. Đặc tả trên luồng liên tục mô tả một phép tính sống theo thời gian, liên tục cập nhật khi sự kiện đến. Vì vậy, streaming cần thêm semantics về event time, watermark, window, late data, state, output changelog, recovery và backpressure.

Bounded/unbounded mô tả dữ liệu có kết thúc hay không; batch/stream mô tả cách thực thi. Hai trục này có thể kết hợp theo nhiều cách. Hãy xác định câu hỏi nghiệp vụ và output contract trước khi chọn engine. Khi time attribute, window boundary, lateness, state lifetime và delivery guarantee được mô tả tường minh, engine mới có thể thực thi, tối ưu và kiểm thử đặc tả một cách nhất quán.
