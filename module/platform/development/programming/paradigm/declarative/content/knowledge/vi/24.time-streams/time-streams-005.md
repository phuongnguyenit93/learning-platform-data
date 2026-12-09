# Thời gian sự kiện, thời gian xử lý và ý nghĩa cửa sổ tổng hợp

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt event time, processing time và ingestion time trong một hệ thống stream.
- Giải thích vì sao event có thể đến trễ hoặc không theo thứ tự timestamp.
- Chọn timestamp có ý nghĩa đúng với câu hỏi nghiệp vụ.
- Phân biệt tumbling window, sliding window, session window và global window.
- Giải thích cách gán event vào window và cách xác định thời điểm window có thể phát kết quả.
- Hiểu watermark, trigger, allowed lateness và late event.
- Phân biệt kết quả tạm thời, kết quả cập nhật và kết quả cuối của một window.
- Quản lý state, retention và chi phí khi window được giữ lâu.
- Thiết kế phép tổng hợp và join theo thời gian.
- Xử lý clock skew, timezone, daylight saving time và timestamp không hợp lệ.
- Kiểm thử dữ liệu đến trễ, dữ liệu ngoài thứ tự và hành vi của window.

## 1. Vì sao thời gian quan trọng trong xử lý stream?

Một hệ thống stream nhận các event liên tục: click, thanh toán, cảm biến, log, thay đổi trạng thái đơn hàng hoặc giao dịch. Mỗi event thường có timestamp, nhưng timestamp đó có thể nói về những thời điểm khác nhau.

Ví dụ một cảm biến ghi nhận nhiệt độ lúc 10:00:05, gửi dữ liệu qua mạng và hệ thống xử lý nhận được lúc 10:00:12. Hai thời điểm này khác nhau bảy giây.

Nếu câu hỏi là "nhiệt độ trung bình đã được đo trong phút 10:00 đến 10:01 là bao nhiêu?", thời điểm đo có ý nghĩa. Nếu câu hỏi là "hệ thống đã nhận bao nhiêu message trong phút 10:00 đến 10:01?", thời điểm nhận có ý nghĩa.

Một stream engine cần biết đang nhóm và tính toán theo loại thời gian nào. Nếu chọn sai, kết quả có thể hợp lệ về mặt kỹ thuật nhưng trả lời sai câu hỏi nghiệp vụ.

~~~text
Event occurs            Event reaches broker       Operator processes
10:00:05                10:00:12                   10:00:14
    |                         |                          |
    v                         v                          v
Event time              Ingestion time              Processing time
~~~

Thời gian không chỉ là một field để sắp xếp. Nó quyết định event thuộc cửa sổ nào, khi nào cửa sổ được phát kết quả, dữ liệu trễ có được chấp nhận hay không và state có thể được giải phóng lúc nào.

## 2. Ba loại thời gian thường gặp

### 2.1. Event time

Event time là thời điểm sự kiện thực sự xảy ra theo nguồn phát hoặc theo nghiệp vụ.

Ví dụ:

- Thời điểm khách hàng nhấn nút mua.
- Thời điểm máy đo ghi nhận nhiệt độ.
- Thời điểm ngân hàng xác nhận giao dịch.
- Thời điểm đơn hàng chuyển sang trạng thái PAID.

Event time thường được mang trong payload hoặc metadata của event. Nó phù hợp với phân tích theo thời điểm nghiệp vụ, nhưng phụ thuộc vào đồng hồ và cách nguồn gán timestamp.

Một event có thể được tạo ở thiết bị offline rồi gửi lên sau nhiều phút. Event time vẫn phản ánh lúc sự kiện xảy ra, trong khi thời gian nhận phản ánh lúc hệ thống biết đến sự kiện.

### 2.2. Processing time

Processing time là thời điểm operator hoặc stream processor thực sự xử lý event.

Processing time phụ thuộc vào:

- Thời điểm message đến worker.
- Độ trễ network.
- Backlog của broker.
- Tốc độ consumer.
- Scheduling và tải của runtime.
- Việc pause, retry hoặc phục hồi sau sự cố.

Processing time dễ lấy và thường phù hợp với giám sát hệ thống, throughput hoặc SLA xử lý. Tuy nhiên, nó có thể làm thay đổi kết quả window khi cùng một event được xử lý ở thời điểm khác nhau do replay hoặc backlog.

### 2.3. Ingestion time

Ingestion time là thời điểm event được hệ thống tiếp nhận vào một tầng ingest, chẳng hạn broker hoặc connector.

Tùy kiến trúc, ingestion time có thể được gán ở gateway, broker hoặc source connector. Nó thường nằm giữa event time và processing time, nhưng không nhất thiết luôn nằm giữa nếu các clock khác nhau.

Ingestion time hữu ích khi cần đo độ trễ từ lúc hệ thống nhận message đến các bước tiếp theo. Nó cũng có thể là lựa chọn thay thế khi producer không cung cấp event timestamp đáng tin cậy.

### 2.4. Bảng so sánh

| Loại thời gian | Đại diện cho | Phù hợp với | Hạn chế |
|---|---|---|---|
| Event time | Lúc sự kiện xảy ra | Báo cáo nghiệp vụ, phân tích lịch sử | Có thể đến trễ, sai clock hoặc thiếu timestamp |
| Ingestion time | Lúc hệ thống tiếp nhận | Theo dõi ingest, đo độ trễ đầu vào | Không phản ánh chính xác lúc nghiệp vụ xảy ra |
| Processing time | Lúc operator xử lý | Giám sát runtime, xử lý gần thời gian thực | Phụ thuộc tải và thứ tự xử lý |

Không có một loại thời gian tốt nhất cho mọi pipeline. Hãy chọn theo ý nghĩa của phép đo.

## 3. Một event có thể đến trễ hoặc ngoài thứ tự

Stream thường không bảo đảm event được xử lý theo thứ tự event time.

Ví dụ các event được tạo theo thứ tự:

~~~text
Event A: eventTime = 10:00:01
Event B: eventTime = 10:00:03
Event C: eventTime = 10:00:02
~~~

Do network, partition, retry hoặc producer, processor có thể nhận:

~~~text
A (10:00:01)
B (10:00:03)
C (10:00:02)
~~~

C đến sau B dù timestamp của C sớm hơn. Đây là out-of-order event.

Một event có event time 10:00 nhưng chỉ đến processor lúc 10:07 là late event theo góc nhìn của một pipeline đã xử lý qua thời điểm đó.

### 3.1. Nguồn gây out-of-order

- Network delay khác nhau giữa các producer.
- Nhiều partition được tiêu thụ song song.
- Producer gửi lại sau timeout.
- Thiết bị offline rồi đồng bộ dữ liệu cũ.
- Consumer retry hoặc phục hồi từ checkpoint.
- Đồng hồ giữa các nguồn không đồng bộ.
- Một số event đi qua nhiều hệ thống trung gian.

### 3.2. Thứ tự broker không đồng nghĩa thứ tự event time

Một broker có thể bảo đảm thứ tự trong một partition theo offset, nhưng điều đó không bảo đảm timestamp nghiệp vụ tăng dần. Nếu dữ liệu được phân tán qua nhiều partition, không có một thứ tự toàn cục tự nhiên trừ khi hệ thống xây thêm cơ chế sắp thứ tự.

Không nên dựa vào thứ tự message đến để tính các cửa sổ theo event time nếu nghiệp vụ cần phân loại theo thời điểm xảy ra.

### 3.3. Clock skew

Nếu đồng hồ producer nhanh hoặc chậm so với thời gian thực, event time có thể nằm quá xa trong tương lai hoặc quá khứ.

Cần xác định:

- Đồng hồ nguồn được đồng bộ bằng cơ chế nào?
- Timestamp có timezone hoặc offset không?
- Có giới hạn độ lệch chấp nhận được không?
- Timestamp tương lai có bị từ chối hoặc đưa vào quarantine không?
- Có lưu cả source timestamp và receive timestamp để điều tra không?

Không nên âm thầm thay event time bằng processing time khi timestamp sai. Cần ghi nhận nguồn gốc và chính sách sửa dữ liệu rõ ràng.

## 4. Chọn timestamp theo câu hỏi nghiệp vụ

Trước khi tạo window, hãy xác định timestamp đang đại diện cho điều gì.

Ví dụ hệ thống thanh toán có thể có:

- orderCreatedAt: lúc đơn hàng được tạo.
- paymentAuthorizedAt: lúc cổng thanh toán cấp phép.
- paymentCapturedAt: lúc tiền được thu.
- eventPublishedAt: lúc producer phát message.
- brokerReceivedAt: lúc broker nhận message.
- processedAt: lúc consumer xử lý.

Các thời điểm này không thể thay thế nhau.

Nếu báo cáo doanh thu theo ngày thanh toán, dùng paymentCapturedAt. Nếu đo thời gian từ đặt hàng đến thanh toán, cần cả orderCreatedAt và paymentCapturedAt. Nếu đo độ trễ pipeline, so eventPublishedAt hoặc brokerReceivedAt với processedAt.

### 4.1. Một event có thể có nhiều timestamp

Có thể giữ nhiều timestamp với tên rõ ràng:

~~~json
{
  "eventId": "evt-901",
  "eventType": "PaymentCaptured",
  "occurredAt": "2026-12-09T10:00:05Z",
  "publishedAt": "2026-12-09T10:00:07Z",
  "receivedAt": "2026-12-09T10:00:12Z"
}
~~~

Không nên đặt một field chung tên time nếu consumer có thể hiểu theo nhiều cách. Timestamp cần có contract về ý nghĩa, timezone, độ chính xác và nguồn gán.

### 4.2. Event time không phải thời gian commit

Thời điểm sự kiện nghiệp vụ xảy ra có thể khác thời điểm transaction database commit. Ví dụ hệ thống có thể ghi nhận event với occurredAt do producer cung cấp, nhưng commit vào database sau đó.

Nếu cần kiểm toán, nên lưu cả thời điểm nghiệp vụ và thời điểm hệ thống ghi nhận, cùng correlation ID hoặc event ID.

## 5. Window là gì?

Window chia một stream vô hạn thành những tập con hữu hạn theo thời gian hoặc theo quy tắc khác. Mỗi event được gán vào một hoặc nhiều window để có thể tính count, sum, average, min/max hoặc một phép tổng hợp khác.

Ví dụ cần tính số đơn hàng được thanh toán mỗi phút:

~~~text
Stream of PaymentCaptured events
             |
             v
       Assign event time
             |
             v
       Group into 1-minute windows
             |
             v
       Count per window
             |
             v
       Emit window results
~~~

Window cho phép một luồng liên tục được xử lý bằng các phép toán trên tập dữ liệu có phạm vi xác định.

### 5.1. Window có ranh giới

Một window thường có:

- Start time.
- End time.
- Quy tắc biên, chẳng hạn khoảng nửa mở [start, end).
- Key hoặc nhóm dữ liệu nếu là keyed aggregation.
- Trạng thái aggregate.
- Quy tắc trigger và cleanup.

Cần định nghĩa rõ event đúng tại ranh giới thuộc window nào. Với window nửa mở [10:00, 10:01), event timestamp đúng 10:01 thuộc window tiếp theo.

### 5.2. Window theo event time hay processing time?

Window có thể dựa trên event time hoặc processing time. Cùng độ dài một phút nhưng kết quả khác nhau:

- Event-time window gom các sự kiện xảy ra trong cùng phút nghiệp vụ.
- Processing-time window gom các sự kiện được processor xử lý trong cùng phút runtime.

Khi consumer bị backlog, processing-time window có thể gom nhiều event cũ vào một phút hiện tại. Event-time window vẫn xếp chúng về phút mà sự kiện xảy ra, nếu timestamp hợp lệ và window còn được chấp nhận.

## 6. Tumbling window

Tumbling window là các cửa sổ cố định, không chồng lấn và liên tiếp nhau.

Ví dụ cửa sổ một phút:

~~~text
10:00:00       10:01:00       10:02:00       10:03:00
    |--------------|--------------|--------------|
       Window 1       Window 2       Window 3
~~~

Mỗi event thuộc đúng một window nếu dùng cùng một timestamp và quy tắc biên.

Phù hợp với:

- Doanh thu theo phút hoặc giờ.
- Số request mỗi phút.
- Số giao dịch theo ngày.
- Tổng hợp telemetry theo khoảng cố định.

### 6.1. Tính tổng theo tumbling window

Ví dụ các event:

| Event time | Amount |
|---|---:|
| 10:00:10 | 20 |
| 10:00:35 | 30 |
| 10:01:05 | 15 |
| 10:01:45 | 25 |

Với tumbling window 1 phút:

| Window | Tổng |
|---|---:|
| [10:00, 10:01) | 50 |
| [10:01, 10:02) | 40 |

Tumbling window dễ giải thích vì mỗi event chỉ được tính vào một bucket.

### 6.2. Alignment và offset

Window có thể được căn theo mốc epoch, múi giờ hoặc offset được cấu hình. Nếu một window 5 phút bắt đầu từ 10:02 thay vì 10:00, kết quả sẽ khác.

Hệ thống cần công bố cách căn cửa sổ. Đặc biệt với báo cáo theo ngày hoặc giờ địa phương, cần xử lý timezone và daylight saving time.

## 7. Sliding window

Sliding window có độ dài cố định nhưng được dịch chuyển theo một bước nhỏ hơn độ dài, nên các cửa sổ chồng lấn.

Ví dụ độ dài 10 phút, bước 5 phút:

~~~text
10:00             10:10
   |-----------------|
          Window A

10:05             10:15
       |-----------------|
              Window B

10:10             10:20
           |-----------------|
                  Window C
~~~

Một event có thể thuộc nhiều window.

Phù hợp với:

- Trung bình trượt 10 phút, cập nhật mỗi phút.
- Đếm hoạt động trong 5 phút gần nhất, phát kết quả mỗi 30 giây.
- Phát hiện hành vi tăng đột biến theo khoảng trượt.

### 7.1. Chi phí của chồng lấn

Nếu độ dài window là 10 phút và bước là 1 phút, một event có thể tham gia khoảng 10 window. Điều này làm tăng số lần cập nhật state và chi phí lưu trữ.

Bước càng nhỏ so với độ dài, kết quả càng được cập nhật thường xuyên nhưng công việc và state có thể tăng.

### 7.2. Sliding window không giống session window

Sliding window dựa trên độ dài và bước cố định. Session window dựa trên khoảng cách giữa các event của một key và có thể có độ dài khác nhau.

## 8. Session window

Session window gom các event gần nhau theo một khoảng inactivity gap. Khi không có event mới trong khoảng gap, session được xem là kết thúc theo quy tắc engine.

Ví dụ gap 5 phút:

~~~text
User A:
10:00  10:02  10:04              10:15  10:17
  |------ Session 1 ends --------|  |-- Session 2

User B:
10:01  10:03  10:06
  |--------- Session 1
~~~

Session window thường được tạo riêng theo key như userId, deviceId hoặc accountId.

Phù hợp với:

- Phiên truy cập website.
- Chuỗi hoạt động của người dùng.
- Phiên sử dụng thiết bị.
- Một đợt tương tác liên tục với dịch vụ.

### 8.1. Session có thể được hợp nhất

Giả sử hai nhóm event ban đầu cách nhau hơn inactivity gap nên tạo thành hai session. Một event đến trễ có timestamp nằm giữa có thể nối hai nhóm thành một session dài hơn.

Điều này làm session window phức tạp hơn tumbling window: start/end có thể thay đổi khi event muộn được chấp nhận.

### 8.2. Session gap là quy tắc miền

Gap 5 phút không phải giá trị phổ quát. Với ứng dụng đọc tin, inactivity 30 phút có thể hợp lý; với thiết bị phát heartbeat mỗi vài giây, gap cần ngắn hơn.

Chọn gap theo cách nghiệp vụ định nghĩa một phiên, sau đó đo tác động của event trễ và phân mảnh session.

## 9. Global window và window không theo thời gian

Global window gom toàn bộ event vào một phạm vi logic duy nhất hoặc theo key mà không tự chia thành các bucket thời gian hữu hạn.

Global window hữu ích khi cần giữ state tích lũy hoặc dùng trigger tùy chỉnh. Nhưng vì window không tự kết thúc, engine cần quy tắc trigger và cleanup rõ ràng.

Một số hệ thống cũng hỗ trợ count window, batch window hoặc window theo session/event count. Chúng không nhất thiết dựa trên event time.

Không nên dùng global window cho một stream vô hạn mà không có chiến lược giới hạn state, nếu không bộ nhớ hoặc state store có thể tăng không giới hạn.

## 10. So sánh các loại window

| Loại | Cách tạo | Event có thể thuộc | Ví dụ |
|---|---|---|---|
| Tumbling | Độ dài cố định, không overlap | Một window | Tổng doanh thu mỗi phút |
| Sliding | Độ dài cố định, dịch theo bước | Nhiều window | Trung bình trượt 10 phút |
| Session | Khoảng cách giữa event cùng key | Một session, có thể merge | Phiên hoạt động user |
| Global | Một phạm vi logic không tự kết thúc | Một global window | State tích lũy với trigger riêng |

Chọn window từ câu hỏi nghiệp vụ:

- Cần bucket rời rạc? Tumbling.
- Cần góc nhìn trượt thường xuyên? Sliding.
- Cần nhóm hoạt động theo khoảng nghỉ? Session.
- Cần tự kiểm soát thời điểm phát kết quả? Global hoặc custom window/trigger.

## 11. Watermark là gì?

Trong event-time processing, engine cần quyết định khi nào đã nhận đủ dữ liệu để phát kết quả của một window. Nhưng stream không có tín hiệu tự nhiên báo rằng "không còn event cũ nào nữa".

Watermark là một tín hiệu tiến triển thời gian, thường biểu thị rằng engine tin rằng event có timestamp nhỏ hơn hoặc bằng một mốc nhất định sẽ không còn đến trong điều kiện vận hành giả định.

Ví dụ watermark = 10:05 có thể được hiểu là engine đang xem dữ liệu tới khoảng 10:05 đã đủ tiến triển để xử lý các window kết thúc trước mốc này theo chính sách hiện tại.

Watermark không phải bằng chứng tuyệt đối rằng không còn event cũ hơn. Nó là một cơ chế ước lượng/điều phối dựa trên giả định về độ trễ và tiến triển của nguồn.

### 11.1. Vì sao cần watermark?

Nếu chờ vô hạn để chắc chắn không có event đến trễ, engine không bao giờ biết khi nào phát kết quả cuối.

Nếu phát ngay khi thấy event đầu tiên của window, kết quả có thể thiếu event đến sau.

Watermark tạo thỏa hiệp giữa:

- Độ trễ kết quả.
- Mức đầy đủ của dữ liệu.
- Chi phí giữ state.
- Khả năng sửa kết quả khi event đến muộn.

### 11.2. Watermark không phải processing time

Processing time là thời điểm runtime đang xử lý. Watermark là mốc tiến triển event time do engine sử dụng.

Một worker có thể đang chạy lúc 10:10 processing time nhưng watermark mới ở 10:03 do một partition chậm. Ngược lại, watermark có thể tiến nhanh khi nguồn đã phát dữ liệu tới timestamp tương lai.

### 11.3. Watermark trong nhiều partition

Khi một operator nhận dữ liệu từ nhiều partition hoặc upstream, watermark tổng hợp thường bị giới hạn bởi nguồn chậm nhất hoặc theo chính sách kết hợp watermark của engine.

Một partition bị idle có thể giữ watermark đứng yên nếu engine không có cơ chế nhận diện idle input. Cơ chế idle timeout hoặc watermark alignment có thể giúp, nhưng cách hoạt động tùy engine.

Cần theo dõi watermark lag theo partition để phát hiện nguồn bị chậm hoặc ngừng phát event.

## 12. Allowed lateness và late event

Allowed lateness là khoảng thời gian engine tiếp tục giữ state hoặc chấp nhận event đến muộn sau mốc window đã được xem là hoàn tất theo watermark.

Ví dụ:

- Window: [10:00, 10:01).
- Watermark đã vượt 10:01.
- Allowed lateness: 2 phút.

Một event có event time 10:00:45 đến lúc watermark đã là 10:02 có thể vẫn được chấp nhận nếu nằm trong chính sách lateness của engine.

Khi vượt thời gian cho phép, event có thể:

- Bị drop.
- Được gửi sang side output hoặc dead-letter stream.
- Được ghi nhận để xử lý offline.
- Được xử lý bằng một pipeline correction riêng.

Hành vi cụ thể phụ thuộc framework và cấu hình. Cần công bố rõ để consumer hiểu liệu kết quả window có thể thay đổi sau khi đã phát hay không.

### 12.1. Watermark và allowed lateness làm hai việc khác nhau

- Watermark cho biết engine đã tiến tới đâu trong event time.
- Allowed lateness quyết định giữ state thêm bao lâu và cho phép sửa kết quả tới mức nào sau watermark.

Watermark giúp window bắt đầu phát kết quả. Allowed lateness tạo khoảng thời gian để chấp nhận dữ liệu đến muộn và cập nhật kết quả.

### 12.2. Late event cần được quan sát

Nên đo:

- Số event đến sau watermark.
- Độ trễ event time so với processing time.
- Số event được chấp nhận trong allowed lateness.
- Số event bị drop hoặc chuyển side output.
- Số window được cập nhật sau lần phát đầu.
- Watermark lag và partition chậm.

Nếu late event tăng đột biến, có thể producer offline, broker backlog hoặc clock nguồn bị lệch.

## 13. Trigger và nhiều lần phát kết quả

Window assignment không tự quyết định mọi thời điểm output được phát. Trigger là quy tắc xác định khi nào window phát kết quả.

Các trigger có thể dựa trên:

- Watermark vượt end time.
- Processing-time timer.
- Số lượng event.
- Một điều kiện hoặc tín hiệu tùy chỉnh.
- Kết hợp nhiều trigger.

Một window có thể phát nhiều lần:

1. Early firing: phát kết quả tạm thời trước khi window được xem là hoàn tất.
2. On-time firing: phát khi watermark đạt điều kiện.
3. Late firing: phát lại khi event đến trễ được chấp nhận.

### 13.1. Accumulating và discarding panes

Nếu window phát nhiều lần, cần xác định mỗi lần output mang ý nghĩa gì.

**Accumulating mode**: pane sau chứa kết quả tích lũy từ các event đã được chấp nhận trong window.

**Discarding mode**: mỗi pane chỉ chứa phần dữ liệu mới kể từ lần firing trước, tùy semantics của engine.

Ví dụ tổng tiền:

~~~text
Early pane:  total = 100
Late event:  +20

Accumulating:
  Next pane total = 120

Discarding:
  Next pane delta = 20
~~~

Consumer phải biết output là tổng tích lũy hay phần tăng thêm. Nếu consumer cộng một accumulating pane như một delta, tổng sẽ bị đếm lặp.

### 13.2. Output cần có định danh và version

Nếu một window có thể phát nhiều lần, nên gắn metadata:

- Window start/end.
- Key.
- Pane hoặc revision number.
- Firing type.
- Event-time watermark hoặc processing timestamp.
- Whether result is final theo contract.

Consumer có thể dùng key và revision để upsert thay vì cộng mọi message như một kết quả độc lập.

## 14. Ví dụ tổng hợp event time với tumbling window

Giả sử cần đếm PaymentCaptured theo từng phút.

Event:

| Event | Event time | Processing time |
|---|---|---|
| A | 10:00:10 | 10:00:11 |
| B | 10:00:40 | 10:00:45 |
| C | 10:00:30 | 10:02:10 |
| D | 10:01:15 | 10:01:18 |

C đến sau D về processing time nhưng thuộc window [10:00, 10:01) theo event time.

Nếu engine chỉ dùng processing-time window, C có thể được tính vào bucket 10:02. Nếu dùng event-time window và late event policy cho phép, C được tính vào bucket 10:00.

### 14.1. Diễn tiến minh họa

~~~text
10:00 window receives A, B
       |
       v
Watermark passes 10:01
       |
       v
Emit on-time count = 2
       |
       v
C arrives with eventTime 10:00:30
       |
       v
Allowed lateness still active
       |
       v
Emit updated count = 3
~~~

Nếu allowed lateness đã hết và state được cleanup, C có thể bị drop hoặc đưa sang side output. Vì vậy, kết quả on-time không nhất thiết là kết quả cuối cùng.

## 15. State của window và vòng đời cleanup

Window aggregation cần state để giữ aggregate theo key và window.

Ví dụ count theo user và cửa sổ:

~~~text
State key = (userId, windowStart, windowEnd)
Value     = count
~~~

Mỗi event cập nhật state tương ứng.

### 15.1. State tăng theo cardinality

State có thể tăng theo:

- Số key khác nhau.
- Số window đang mở.
- Window overlap.
- Allowed lateness.
- Kích thước aggregate.
- Số event cần giữ để tính toán.
- Số phiên session chưa kết thúc.

Sliding window với overlap lớn có thể tạo nhiều state entry hơn tumbling window. Session window có thể giữ state lâu nếu key liên tục hoạt động.

### 15.2. Cleanup

Khi window đã qua watermark và allowed lateness, engine có thể cleanup state theo chính sách.

Nếu cleanup quá sớm, late event không thể cập nhật kết quả. Nếu giữ state quá lâu, storage và memory tăng.

Cần cân bằng completeness với state cost.

### 15.3. State backend và checkpoint

Một số stream processor giữ state trong heap, local state store hoặc storage bền vững. Checkpoint/snapshot ghi nhận state và vị trí source để phục hồi sau sự cố.

Checkpoint giúp khôi phục trạng thái xử lý, nhưng không tự động giải quyết mọi vấn đề side effect ngoài hệ thống. Khi output được gửi sang external service, cần sink semantics, transaction integration hoặc idempotency để tránh duplicate khi replay.

## 16. Join theo thời gian

Stream join cần xác định event nào có thể ghép với event nào và trong khoảng thời gian nào.

Ví dụ ghép Click với Purchase của cùng user trong vòng 30 phút:

~~~text
Click(user=42, time=10:00)
Purchase(user=42, time=10:18)
       |
       v
Join if same user and within 30-minute interval
~~~

Nếu không có giới hạn thời gian, state có thể phải giữ event rất lâu hoặc vô hạn để chờ match.

### 16.1. Window join

Window join chỉ ghép các event nằm trong cùng window hoặc các window tương thích theo semantics engine.

Phù hợp khi hai stream được tổng hợp theo bucket thời gian chung.

### 16.2. Interval join

Interval join xác định quan hệ thời gian giữa hai event, ví dụ event B xảy ra trong khoảng từ 5 phút trước tới 10 phút sau event A.

Cần xác định:

- Key join.
- Lower/upper time bound.
- Event time hay processing time.
- Xử lý event đến trễ.
- Khi nào có thể cleanup state vì không còn match hợp lệ.

### 16.3. Temporal table join

Một stream có thể được join với bảng dimension thay đổi theo thời gian, chẳng hạn lấy giá sản phẩm có hiệu lực tại thời điểm đơn hàng được tạo.

Nếu chỉ đọc giá hiện tại, việc replay event lịch sử có thể tạo kết quả khác. Temporal join cần lưu version hoặc validity interval của dữ liệu dimension.

## 17. Timezone, UTC và daylight saving time

Timestamp tuyệt đối và thời gian lịch địa phương là hai khái niệm khác nhau.

Một instant như 2026-12-09T10:00:00Z biểu diễn một thời điểm duy nhất. Thời gian địa phương như 17:00 tại một khu vực phụ thuộc timezone rule tại thời điểm đó.

### 17.1. Lưu instant, hiển thị theo timezone

Với event stream, thường nên lưu timestamp tuyệt đối hoặc epoch time theo contract rõ ràng. Khi hiển thị hoặc tạo báo cáo theo lịch, chuyển sang timezone nghiệp vụ.

Ví dụ:

- Lưu occurredAt ở UTC.
- Báo cáo doanh thu theo ngày tại Asia/Ho_Chi_Minh.
- Hệ thống toàn cầu có thể cần timezone riêng theo cửa hàng hoặc khách hàng.

Không nên lưu local date-time không có timezone nếu cần xác định một instant duy nhất.

### 17.2. Daylight saving time

Ở khu vực có daylight saving time, một ngày địa phương có thể không dài đúng 24 giờ:

- Đồng hồ có thể nhảy qua một khoảng thời gian.
- Một khoảng giờ địa phương có thể lặp lại hai lần.

Do đó, "mỗi ngày" theo lịch không nhất thiết tương đương 24 giờ liên tục. Window theo ngày lịch nên dùng timezone và calendar boundary phù hợp, thay vì cộng cứng 24 giờ.

### 17.3. Timestamp thiếu hoặc sai

Cần quy định khi:

- Timestamp không parse được.
- Timestamp nằm quá xa trong tương lai.
- Timestamp cũ hơn retention.
- Timestamp thiếu timezone.
- Producer gửi timestamp với precision khác nhau.
- Nguồn đổi clock hoặc schema.

Có thể từ chối, gán quarantine status hoặc dùng fallback timestamp được công bố. Không nên thay thế im lặng vì làm mất khả năng giải thích kết quả.

## 18. Processing-time window vẫn có chỗ dùng

Processing-time window phù hợp khi câu hỏi quan tâm hoạt động của hệ thống tại thời điểm nó xử lý dữ liệu.

Ví dụ:

- Bao nhiêu message worker xử lý trong mỗi phút?
- Throughput thực tế của consumer là bao nhiêu?
- Số request API đến gateway trong một khoảng runtime.
- Kích thước backlog được tiêu thụ trong từng phút.

Processing-time window đơn giản và thường phát kết quả nhanh hơn vì không phải chờ watermark hoặc late-event policy.

Nhưng khi consumer bị dừng rồi chạy lại, cùng event có thể được xử lý vào một processing-time window khác. Do đó, processing-time aggregation không nhất thiết tái lập cùng kết quả khi replay.

## 19. Kiểm thử window và thời gian

Test theo thời gian cần kiểm soát clock và thứ tự event. Không nên dựa vào sleep thực tế vì test chậm và dễ flaky.

### 19.1. Test boundary

Với window [10:00, 10:01), kiểm tra event tại:

- 09:59:59.999.
- 10:00:00.000.
- 10:00:59.999.
- 10:01:00.000.

Xác minh event được gán đúng window theo quy tắc biên.

### 19.2. Test out-of-order và late event

Tạo event theo processing order khác event time:

~~~text
A eventTime 10:00:10
B eventTime 10:00:50
C eventTime 10:00:30, arrives after watermark progress
~~~

Xác minh:

- C được chấp nhận hay bị từ chối.
- Window state có được cập nhật không.
- Output có phát lại không.
- Consumer xử lý revision đúng không.
- State được cleanup khi nào.

### 19.3. Test watermark

Kiểm tra:

- Watermark tiến khi nguồn phát timestamp tăng.
- Một partition chậm ảnh hưởng watermark tổng hợp thế nào.
- Idle partition được nhận diện ra sao.
- Event timestamp tương lai có làm watermark nhảy sai không.
- Replay hoặc restore có khôi phục watermark phù hợp không.

### 19.4. Test window types

- Tumbling: event chỉ thuộc một bucket.
- Sliding: event có thể thuộc nhiều bucket.
- Session: gap tạo session mới và late event có thể merge session.
- Global: state chỉ được phát/cleanup theo trigger và policy.

### 19.5. Test timezone

Kiểm tra ngày đổi tháng/năm, leap day, timezone offset, DST gap và overlap nếu hệ thống phục vụ khu vực có DST.

Dùng clock abstraction hoặc test harness của stream engine để điều khiển thời gian giả lập.

## 20. Quan sát vận hành

Một stream pipeline nên theo dõi:

- Event-time lag so với processing time.
- Watermark lag theo source/partition.
- Số late event và độ trễ của chúng.
- Số window đang mở.
- Window state size.
- State cleanup rate.
- Trigger/firing frequency.
- Số output update sau on-time firing.
- Số event bị drop hoặc chuyển side output.
- Checkpoint duration và restore duration.
- Backpressure và source backlog.

Các metric này giúp phân biệt vấn đề dữ liệu đến trễ với vấn đề processor chậm hoặc state tăng.

## 21. Những hiểu lầm thường gặp

**"Event time và processing time là một."** Không đúng. Event time nói về lúc sự kiện xảy ra; processing time nói về lúc runtime xử lý.

**"Message đến trước thì event xảy ra trước."** Không đúng. Network, retry và partition có thể làm thứ tự đến khác event time.

**"Watermark chứng minh sẽ không còn event cũ."** Không đúng. Watermark là tín hiệu tiến triển dựa trên giả định và chính sách của engine.

**"Window phát kết quả là đã final."** Không nhất thiết. Late event có thể cập nhật kết quả trong allowed lateness.

**"Tumbling và sliding window giống nhau."** Không đúng. Tumbling không overlap; sliding có thể cho một event thuộc nhiều window.

**"Session window có độ dài cố định."** Không đúng. Session được hình thành từ khoảng cách giữa event và có thể thay đổi khi event đến trễ.

**"Allowed lateness làm event đến muộn tự động được xử lý vô hạn."** Không đúng. Nó có giới hạn và engine có thể drop hoặc chuyển event sau thời hạn.

**"Processing-time window tái lập giống nhau khi replay."** Không bảo đảm. Processing time phụ thuộc lịch chạy thực tế.

**"Một ngày luôn là 24 giờ."** Không đúng với window theo lịch tại khu vực có daylight saving time.

**"Checkpoint bảo đảm side effect ngoài hệ thống chỉ xảy ra một lần."** Không đúng. Sink và external side effect cần transaction integration hoặc idempotency.

## 22. Quy trình thiết kế window

Khi thiết kế một phép tổng hợp theo thời gian, hãy đi theo trình tự:

1. **Viết câu hỏi nghiệp vụ**: cần nhóm theo lúc xảy ra, lúc nhận hay lúc xử lý?
2. **Chọn timestamp**: định nghĩa nguồn, timezone, precision và fallback.
3. **Xác định key**: toàn stream, user, account, device hay tenant?
4. **Chọn loại window**: tumbling, sliding, session hoặc global.
5. **Định nghĩa boundary**: start/end, offset và quy tắc event đúng tại biên.
6. **Chọn aggregate**: count, sum, average, distinct hoặc custom state.
7. **Định nghĩa watermark**: nguồn phát watermark và chính sách partition chậm.
8. **Chọn trigger**: early, on-time, late hoặc custom.
9. **Đặt allowed lateness**: dựa trên phân phối độ trễ và yêu cầu completeness.
10. **Quy định output semantics**: accumulating, discarding, revision và finality.
11. **Quản lý state**: retention, cleanup, checkpoint và memory budget.
12. **Xác định late-event path**: update, drop, side output hoặc correction pipeline.
13. **Kiểm thử concurrency/replay**: duplicate, out-of-order, restart và restore.
14. **Theo dõi vận hành**: watermark lag, late rate, state size và output correction.

## Kết luận

Event time, ingestion time và processing time mô tả các thời điểm khác nhau trong vòng đời của một event. Chọn đúng timestamp là điều kiện để kết quả stream trả lời đúng câu hỏi nghiệp vụ. Vì event có thể đến trễ hoặc ngoài thứ tự, event-time processing cần watermark và chính sách late data thay vì giả định message luôn đến theo thứ tự xảy ra.

Tumbling window chia thời gian thành bucket rời rạc; sliding window tạo các khoảng chồng lấn; session window gom hoạt động theo khoảng nghỉ; global window cần trigger và cleanup riêng. Trigger quyết định lúc phát kết quả, allowed lateness quyết định thời gian tiếp tục nhận event muộn, còn accumulation mode quyết định output là tổng tích lũy hay phần mới.

Một thiết kế window đáng tin cậy phải làm rõ timestamp, timezone, ranh giới cửa sổ, watermark, lateness, state retention và semantics của output. Hãy kiểm thử event tại biên, out-of-order, late event, replay và phục hồi; theo dõi watermark lag cùng state size để cân bằng độ đầy đủ, độ trễ và chi phí thực thi.
