# Gửi lại dữ liệu an toàn, điểm trùng và giới hạn bảo đảm exactly-once

> **Chương:** Ghi dữ liệu  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế cơ chế retry và replay khi ghi metrics, cảm biến và sự kiện vào InfluxDB; hiểu danh tính point, xử lý điểm trùng theo từng thế hệ, phối hợp hàng đợi/Telegraf với write API, và xác định chính xác mức bảo đảm giao nhận có thể đạt được.

## 1. Sự cố kinh điển: server đã ghi nhưng client không nhận được phản hồi

Một gateway gửi số đo nhiệt độ của cảm biến s-17 tới InfluxDB. Server tiếp nhận và lưu point, nhưng kết nối mạng bị ngắt trước khi HTTP response quay về gateway. Client chỉ nhìn thấy timeout. Nó không biết request đã được ghi hay chưa.

Nếu client gửi lại:

- Nếu request đầu chưa tới server, lần gửi lại giúp dữ liệu được ghi.
- Nếu request đầu đã được ghi, lần gửi lại có thể tạo một point trùng.
- Nếu lần gửi lại dùng timestamp mới hoặc bỏ timestamp, nó có thể tạo point thứ hai như một lần đo mới dù thực tế chỉ có một sự kiện.
- Nếu hai lần gửi chứa giá trị field khác nhau, kết quả cuối phụ thuộc quy tắc xử lý duplicate point của phiên bản InfluxDB.

Đây là **kết quả không xác định ở phía client** sau một lỗi mạng: timeout không chứng minh server chưa ghi. Vì vậy, retry an toàn cần có danh tính point ổn định, payload có thể phát lại và hiểu rõ cách InfluxDB xử lý điểm trùng.

Sau bài học, người học có thể:

1. Phân biệt **at-most-once**, **at-least-once**, **exactly-once delivery** và **idempotent effect**.
2. Xác định một point có bị coi là trùng theo measurement/table, tag set và timestamp hay không.
3. So sánh quy tắc duplicate point của InfluxDB OSS 1.x/2.x với InfluxDB 3 Core.
4. Thiết kế retry/backoff, replay và xử lý timeout mà không vô tình đổi event time.
5. Phối hợp Telegraf output buffer, disk buffer và tracking metrics với hàng đợi MQTT/Kafka/AMQP.
6. Nhận biết khoảng trống giữa xác nhận của InfluxDB và xác nhận offset/ACK của nguồn.
7. Xây dựng phép kiểm chứng, đối soát và quy trình xử lý batch ghi một phần.

Bài này tập trung vào **tính đúng đắn khi gửi lại dữ liệu**. Nó không thay thế thiết kế schema tổng thể, tối ưu cardinality, cấu hình retention hay hướng dẫn cú pháp line protocol từ đầu.

## 2. Bốn khái niệm cần tách biệt

### 2.1. Event, write attempt, point và delivery

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Logical event** | Một sự kiện nghiệp vụ/đo lường xảy ra ở nguồn | Cảm biến s-17 đo 26,4°C lúc 10:00:00 |
| **Write attempt** | Một lần client gửi request tới InfluxDB | Gửi lần đầu, retry lần hai, replay sau restart |
| **Point** | Bản ghi time series được InfluxDB nhận diện theo khóa của phiên bản | Measurement/table + tag set + timestamp |
| **Delivery** | Việc chuyển message từ nguồn qua pipeline tới đích | Kafka record được consumer xử lý và xác nhận |

Một event có thể dẫn tới nhiều write attempts. Nhiều attempts có thể được InfluxDB xem là **một point trùng**, hoặc nhiều points khác nhau nếu timestamp/tags thay đổi. Do đó, đếm số request HTTP không đồng nghĩa đếm số event, và đếm số points cũng không nhất thiết bằng số lần nguồn phát message.

### 2.2. Ba mức bảo đảm giao nhận

| Mức | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| **At-most-once** | Một message được xử lý tối đa một lần; có thể mất nếu lỗi xảy ra trước khi đích nhận | Ít duplicate nhưng có thể mất dữ liệu |
| **At-least-once** | Nguồn tiếp tục gửi cho đến khi nhận ACK; message có thể được giao nhiều lần | Giảm nguy cơ mất dữ liệu nhưng phải xử lý duplicate |
| **Exactly-once** | Mỗi logical event có hiệu ứng đúng một lần trong phạm vi hệ thống được định nghĩa | Cần phối hợp giao dịch, định danh và khử trùng lặp; không tự có chỉ nhờ retry HTTP |

**At-least-once** thường là lựa chọn thực tế cho telemetry quan trọng: giữ message trong queue cho đến khi output báo thành công, rồi chấp nhận khả năng message được phát lại nếu tiến trình dừng ở một thời điểm nhạy cảm.

### 2.3. Exactly-once delivery khác idempotent effect

- **Exactly-once delivery** nói về việc message chỉ được giao/xử lý một lần.
- **Idempotent effect** nói rằng thực hiện cùng một thao tác nhiều lần vẫn tạo ra cùng trạng thái cuối như thực hiện một lần.

Ví dụ, ghi lại đúng cùng một point với cùng measurement, tags, timestamp và các field values có thể tạo **hiệu ứng trạng thái tương đương một lần ghi** trên một số phiên bản InfluxDB. Điều đó không chứng minh message chỉ được giao một lần, cũng không chứng minh InfluxDB đã đếm và lưu riêng từng event.

Một hệ thống có thể dùng **at-least-once delivery + thao tác idempotent** để đạt hiệu ứng gần như một lần đối với dữ liệu time series. Tuy nhiên, giới hạn của hiệu ứng này phụ thuộc quy tắc duplicate point, payload có bất biến hay không và phạm vi giao dịch của các thành phần liên quan.

## 3. Điểm nào được coi là trùng?

### 3.1. Khóa point trong InfluxDB OSS 1.x/2.x

Trong TSM, một point được nhận diện bởi:

**measurement + toàn bộ tag set + timestamp**

Ví dụ hai dòng:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=61.2 1765000000000000000
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=61.2 1765000000000000000
~~~

Có cùng measurement, cùng tags và cùng timestamp nên là cùng một point identity. Gửi lại dòng giống hệt không tạo thêm một lần đo độc lập trong kết quả time series.

Nếu thay timestamp hoặc thay một tag value, khóa point thay đổi:

~~~text
# Khác timestamp: point khác
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1765000000000000001

# Khác tag set: point khác
sensor_readings,device=s-18,site=plant-a temperature_c=26.4 1765000000000000000
~~~

Đây là lý do timestamp và tags phải ổn định giữa các lần retry. Không dùng thời gian hiện tại của lần retry để thay event time gốc.

### 3.2. Khóa point trong InfluxDB 3 Core

Trong InfluxDB 3 Core, point được nhận diện bởi:

**table + tag set + timestamp**

Cùng table, tag set và timestamp sẽ được coi là cùng danh tính hàng; các field set được hợp nhất. Tuy nhiên, khi các lần ghi trùng cùng đặt một field key với các giá trị khác nhau, **InfluxDB 3 Core không bảo đảm giá trị nào thắng**. Kết quả có thể phụ thuộc buffer, snapshot, compaction và node nhận dữ liệu.

### 3.3. Field set không nằm trong khóa định danh

Một lỗi phổ biến là nghĩ rằng thêm field mới sẽ biến một lần ghi trùng thành một point khác. Không phải vậy.

~~~text
sensor_readings,device=s-17 temperature_c=26.4,humidity_pct=61.2 1765000000000000000
sensor_readings,device=s-17 temperature_c=26.4,battery_pct=86.5 1765000000000000000
~~~

Hai dòng vẫn có cùng point identity. Trong TSM 1.x/2.x và 3 Core, field sets có thể được hợp nhất. Việc thêm field không phải cách tạo event identity mới.

## 4. Quy tắc xử lý duplicate point theo phiên bản

### 4.1. OSS 1.x và OSS 2.x: hợp nhất fields, xung đột lấy giá trị ghi sau

Khi hai point có cùng measurement, tag set và timestamp:

1. Field keys của hai lần ghi được hợp nhất thành một field set.
2. Nếu một field key chỉ xuất hiện ở lần ghi đầu, field đó vẫn còn sau lần ghi tiếp theo.
3. Nếu cùng field key xuất hiện ở cả hai lần ghi, giá trị từ point ghi sau thắng theo quy tắc duplicate point của TSM.

Ví dụ:

~~~text
# Lần ghi đầu
environment,device=s-17 temperature_c=26.4,humidity_pct=61.2 1765000000000000000

# Retry cùng point nhưng payload chỉ có temperature_c
environment,device=s-17 temperature_c=26.4 1765000000000000000

# Một lần ghi khác cập nhật nhiệt độ ở cùng timestamp
environment,device=s-17 temperature_c=27.0 1765000000000000000
~~~

Kết quả theo semantics duplicate point của OSS 1.x/2.x:

~~~text
environment,device=s-17 temperature_c=27.0,humidity_pct=61.2 1765000000000000000
~~~

Field humidity vẫn còn vì field set được hợp nhất. Điều này quan trọng nếu writer gửi payload không đầy đủ: **bỏ một field khỏi lần retry không có nghĩa xóa field cũ**.

### 4.2. InfluxDB 3 Core: hợp nhất nhưng không có last-write-wins xác định

Core cũng hợp nhất field sets của các point trùng khóa, nhưng khi cùng field key có nhiều giá trị, không có bảo đảm giá trị ghi sau sẽ thắng.

~~~text
# Lần ghi đầu
device_status,device_id=sensor01 status="active",temperature=72.5 1765000000000000000

# Lần ghi sau dùng cùng table, tags, timestamp nhưng đổi giá trị
device_status,device_id=sensor01 status="inactive",temperature=73.1 1765000000000000000
~~~

Không được giả định query sẽ luôn trả **inactive / 73.1**. Một phiên bản có thể xuất hiện trong kết quả; không nên dùng thao tác ghi đè này để quản lý trạng thái mới nhất.

### 4.3. Bảng so sánh

| Tình huống | OSS 1.x / OSS 2.x (TSM) | InfluxDB 3 Core |
| --- | --- | --- |
| Gửi lại cùng point, cùng values | Một point identity; trạng thái field tương đương | Một row identity; field values giống nhau |
| Gửi cùng khóa, thêm field mới | Field set được hợp nhất | Field set được hợp nhất |
| Gửi cùng khóa, field key trùng nhưng value khác | Giá trị của lần ghi sau thắng theo semantics TSM | Giá trị giữ lại không được bảo đảm |
| Muốn giữ hai sự kiện cùng thời điểm | Cần làm point identity khác, cân nhắc tag/timestamp | Cần append-only với timestamp duy nhất hoặc mô hình dữ liệu khác |
| Dùng cùng khóa để cập nhật “last value” | Có thể dựa vào last-write-wins trong phạm vi semantics TSM, nhưng cần kiểm soát retry và ordering | Không tin cậy; dùng append-only và query bản ghi mới nhất |

**Lưu ý:** quy tắc ở bảng là quy tắc duplicate point của các sản phẩm nêu trên, không phải một cam kết exactly-once của HTTP API hay hàng đợi.

## 5. Vì sao timeout tạo ra bài toán không thể tự đoán?

### 5.1. Hai diễn biến nhìn giống nhau từ phía client

~~~mermaid
sequenceDiagram
    participant C as Client
    participant I as InfluxDB
    C->>I: POST point P
    alt Server chưa nhận request
        I--xC: Kết nối lỗi trước khi ghi
        Note over C: Client thấy timeout
        C->>I: Retry point P
        I-->>C: 204 / success
    else Server đã ghi nhưng response thất lạc
        I->>I: Tiếp nhận và ghi P
        I--xC: Response không tới client
        Note over C: Client cũng thấy timeout
        C->>I: Retry point P
        I-->>C: 204 / success
    end
~~~

Ở cả hai trường hợp, client chỉ quan sát timeout. Không có một phép kiểm tra cục bộ nào chứng minh request đầu chưa ghi. Nếu retry bằng **cùng point identity và cùng payload**, hệ thống có thể chịu được việc gửi lại. Nếu tạo timestamp mới, hệ thống có thể ghi hai điểm.

### 5.2. ACK của queue cũng có một khoảng lỗi

~~~mermaid
sequenceDiagram
    participant Q as Durable queue
    participant T as Telegraf / consumer
    participant I as InfluxDB
    Q->>T: Deliver message M
    T->>I: Write point P
    I-->>T: Success response
    Note over T: Tiến trình dừng trước khi ACK nguồn
    T--xQ: ACK không được gửi/commit
    Q->>T: Redeliver message M
    T->>I: Retry point P
    I-->>T: Success response
    T-->>Q: ACK / commit offset
~~~

Queue có thể phát lại message nếu consumer chết sau khi ghi vào InfluxDB nhưng trước khi xác nhận offset/ACK. Đây là hành vi đúng của at-least-once: ưu tiên không mất message, đổi lại có thể xử lý trùng.

Muốn bỏ khoảng lỗi này cần giao dịch nguyên tử giữa **commit của nguồn** và **write của đích**, hoặc một cơ chế idempotency/deduplication ở đích. HTTP write API của InfluxDB không tự tham gia giao dịch phân tán với Kafka, MQTT broker hay database nghiệp vụ.

## 6. Thiết kế retry an toàn

### 6.1. Quy tắc cốt lõi: phát lại cùng event, không tạo event mới

Với mỗi event, giữ một bản mô tả bất biến:

| Trường | Ví dụ | Dùng để |
| --- | --- | --- |
| event_id | evt-20261207-000184 | Nhận diện logical event ở nguồn/queue |
| source_id | sensor-s-17 | Xác định nguồn phát |
| event_time | 2026-12-07T08:15:30.123Z | Thời điểm sự kiện xảy ra |
| source_sequence | 184 | Thứ tự tăng dần của nguồn nếu có |
| payload | temperature_c=26.4 | Nội dung sự kiện |
| attempt | 1, 2, 3... | Theo dõi số lần gửi; không dùng làm tag của point |

Mỗi lần retry, giữ nguyên **event_time**, nguồn, tags, field values và precision. Số attempt chỉ phục vụ log/metrics của client; không được đưa vào tag set của point vì như vậy mỗi retry sẽ thành một point mới.

Ví dụ point được serialize một lần rồi phát lại:

~~~text
sensor_events,device=s-17,site=plant-a temperature_c=26.4,source_sequence=184i,event_id="evt-20261207-000184" 1796631330123000000
~~~

Ở đây **event_id** là field string để truy vết, **source_sequence** là field integer, timestamp là event time đã chuyển sang ns. Việc đặt event_id ở field **không làm point identity duy nhất**; khóa vẫn là measurement + tag set + timestamp.

### 6.2. Đừng bỏ timestamp khi retry một event lịch sử

Nếu payload không có timestamp, InfluxDB dùng thời gian nhận ở server. Lần đầu và lần retry có thể được gán hai thời điểm khác nhau:

~~~text
# Hai lần gửi cùng một event nhưng không có timestamp:
sensor_events,device=s-17 temperature_c=26.4
sensor_events,device=s-17 temperature_c=26.4
~~~

Hai lần này có thể tạo hai points ở hai thời điểm nhận khác nhau. Với sự kiện đến trễ hoặc replay từ queue, hãy giữ **event timestamp gốc**. Có thể lưu thêm **ingest_time** ở field riêng nếu cần đo độ trễ; không thay event time bằng thời điểm retry.

### 6.3. Precision phải nhất quán

Hai timestamp có cùng ý nghĩa lịch nhưng bị serialize với precision khác nhau có thể tạo point identity khác nhau. Ngược lại, hai event khác nhau bị làm tròn xuống cùng millisecond có thể va chạm nếu measurement/tag set giống nhau.

- Chốt một precision trong hợp đồng writer, ví dụ **ns**.
- Lưu timestamp nguồn ở dạng số nguyên/kiểu thời gian đủ chính xác.
- Không chuyển qua floating-point nếu có thể mất chữ số.
- Kiểm tra precision của endpoint, nhất là khi có cả client OSS 2.x và native v3.
- Nếu nguồn chỉ có ms, không giả định rằng đổi số ms sang ns bằng cách nhân một triệu sẽ tạo ra độ chính xác thật đến ns; đó chỉ là biểu diễn cùng mốc ms.

### 6.4. Backoff và phân loại lỗi

Retry mọi lỗi với cùng một nhịp có thể làm hệ thống quá tải hơn khi server đang sự cố. Phân loại lỗi trước:

| Kết quả | Xử lý khuyến nghị |
| --- | --- |
| **Timeout / connection reset** | Kết quả có thể chưa xác định; retry cùng point identity và payload bất biến |
| **429 Too Many Requests** | Giảm tốc độ, backoff, tôn trọng Retry-After nếu có |
| **5xx** | Retry có giới hạn với exponential backoff và jitter; tiếp tục giữ event trong queue |
| **400 / 422 do payload hoặc schema** | Không retry nguyên payload sai; cách ly/quarantine và sửa dữ liệu |
| **401 / 403** | Dừng retry dồn dập; khắc phục token/quyền rồi mới gửi lại |
| **404 target/path** | Kiểm tra endpoint, bucket/database; không lặp request sai |
| **413 payload quá lớn** | Chia batch nhỏ hơn, giữ nguyên danh tính từng point |
| **2xx/204 thành công** | Đánh dấu write attempt thành công theo hợp đồng API; tiếp tục bước ACK/commit phù hợp |

Exponential backoff có thể dùng công thức:

\[
delay_n = \min(delay_{max}, delay_0 \times 2^n) + jitter
\]

Trong đó **n** là số lần retry, **delay0** là thời gian chờ ban đầu, **delaymax** là mức trần. Jitter giúp nhiều client không cùng retry vào một thời điểm. Cần có giới hạn số lần/thời gian retry; khi hết hạn thì giữ message trong queue, chuyển dead-letter/quarantine hoặc phát cảnh báo theo chính sách, không âm thầm xóa.

### 6.5. Giữ nguyên payload giữa các lần thử

Một lỗi tinh vi là client tạo lại payload từ trạng thái hiện tại thay vì phát lại message ban đầu. Ví dụ lần đầu ghi **temperature=26.4**, sau timeout, sensor đã có mẫu mới **temperature=26.8**. Nếu retry event cũ nhưng serialize lại trạng thái mới, client đã thay nội dung logical event.

Hãy lưu payload hoặc dữ liệu nguồn bất biến cùng event ID trước khi gửi. Nếu cần cập nhật trạng thái mới, tạo event mới với event time mới; không biến retry thành lần đo khác.

## 7. Khi nào retry trở thành duplicate point?

### 7.1. Cùng khóa, cùng nội dung

~~~text
# Attempt 1
environment,device=s-17 temperature_c=26.4 1796631330123000000

# Attempt 2: replay chính xác
environment,device=s-17 temperature_c=26.4 1796631330123000000
~~~

Cả hai attempts cùng khóa và cùng value. Trên TSM, trạng thái cuối của point không đổi khi replay; trên Core, hai lần ghi không xung đột giá trị. Tuy nhiên, InfluxDB vẫn không lưu một bản ghi riêng để đếm “đã nhận hai lần”. Đây là **idempotent state effect**, không phải exactly-once delivery.

### 7.2. Cùng khóa, field value khác

~~~text
# Attempt 1
environment,device=s-17 temperature_c=26.4 1796631330123000000

# Attempt 2 có payload khác
environment,device=s-17 temperature_c=27.1 1796631330123000000
~~~

- OSS 1.x/2.x: giá trị mới thắng theo semantics TSM.
- InfluxDB 3 Core: giá trị xung đột không có thứ tự thắng được bảo đảm.

Đây không còn là retry thuần túy của một payload bất biến. Cần điều tra tại sao cùng event identity lại tạo ra hai giá trị. Không dùng thứ tự request đến server như một cơ chế versioning đáng tin.

### 7.3. Cùng timestamp nhưng khác event

Hai message từ cùng sensor có thể xảy ra trong cùng millisecond, nhưng nguồn chỉ gửi timestamp ms. Nếu writer chuyển chúng về cùng timestamp ns bằng cách nhân 1.000.000, hai event có thể có cùng measurement/tag set/time và bị coi là duplicate.

Cách xử lý phụ thuộc ý nghĩa dữ liệu:

- Nếu đó là hai phép đo cần giữ riêng, hãy dùng timestamp nguồn đủ độ phân giải khi có thể.
- Nếu nghiệp vụ chủ đích tổng hợp các mẫu trong cùng tick, hãy aggregate rõ ràng trước khi ghi.
- Nếu phải giữ từng event riêng, thiết kế khóa event-level có chủ ý và đánh giá cardinality, hoặc dùng event store chuyên dụng.
- Không tự động tăng timestamp thêm 1 ns mà không ghi nhận rằng timestamp đã bị điều chỉnh.

### 7.4. Field event_id không làm point duy nhất

~~~text
sensor_events,device=s-17 event_id="evt-A",temperature_c=26.4 1796631330123000000
sensor_events,device=s-17 event_id="evt-B",temperature_c=26.5 1796631330123000000
~~~

Hai dòng có cùng measurement, tag set và timestamp. Việc đổi **event_id** trong field không thay đổi khóa point; field sets có thể hợp nhất và event ID xung đột theo quy tắc phiên bản. Nếu muốn event ID tham gia identity, phải đặt nó ở vị trí tag hoặc dùng mô hình lưu trữ sự kiện khác. Nhưng tag duy nhất mỗi event có thể gây high cardinality trên TSM.

## 8. Cách xử lý sự kiện trùng mà không làm sai dữ liệu

### 8.1. Chọn chiến lược theo mục tiêu

| Mục tiêu | Cách làm phù hợp | Giới hạn |
| --- | --- | --- |
| Chỉ cần trạng thái cuối cùng theo device | Append-only theo timestamp sự kiện; query bản ghi mới nhất | Không ghi đè cùng timestamp trên Core |
| Replay an toàn một metric đã xác định | Giữ nguyên measurement, tags, timestamp, fields và values | Chỉ bảo đảm trạng thái tương đương nếu duplicate semantics phù hợp |
| Đếm mỗi business event đúng một lần | Dùng event ledger/dedupe store có khóa event_id ở tầng nghiệp vụ | InfluxDB không tự cung cấp unique constraint theo event_id field |
| Giữ hai phép đo cùng thời điểm | Tăng độ phân giải timestamp thực hoặc định danh event có kiểm soát | Tag ID duy nhất có thể làm tăng cardinality TSM |
| Loại metric lặp hoàn toàn giống nhau | Dedup ở nguồn/processor nếu semantics cho phép | Không dùng dedup nếu các lần đo lặp là dữ liệu thật cần giữ |
| Lưu log/traces cần tra cứu từng event | Kho event/log/tracing phù hợp, InfluxDB lưu metrics tổng hợp | Tránh ép TSM thành hệ thống giao dịch sự kiện |

### 8.2. InfluxDB 3 Core: ưu tiên append-only cho lịch sử thay đổi

Core khuyến nghị không dùng cùng table + tag set + timestamp để ghi đè trạng thái. Mỗi thay đổi nên là point mới với **event timestamp duy nhất**; truy vấn giá trị mới nhất bằng SQL:

~~~sql
SELECT
  device_id,
  status,
  temperature,
  time
FROM device_status
WHERE time >= NOW() - INTERVAL '7 days'
  AND device_id = 'sensor01'
ORDER BY time DESC
LIMIT 1;
~~~

Ví dụ append-only:

~~~text
device_status,device_id=sensor01 status="active",temperature=72.5 1796631330123000000
device_status,device_id=sensor01 status="active",temperature=73.1 1796631630123000000
device_status,device_id=sensor01 status="inactive",temperature=73.1 1796631930123000000
~~~

Nếu cần lọc “có thay đổi kể từ thời điểm nào”, có thể lưu field **last_change_timestamp** riêng. Field đó giúp truy vấn nghiệp vụ nhưng **không thay đổi point identity**. Giữ timestamp sự kiện thật; nếu phải xử lý hai event cùng timestamp, cần quy tắc nguồn rõ ràng thay vì trông chờ overwrite.

### 8.3. OSS 1.x/2.x: hiểu last-write-wins nhưng không lạm dụng

Trong TSM, semantics field conflict favoring the new write có thể hữu ích khi phát lại đúng cùng point và cần sửa một giá trị. Nhưng không nên dùng làm cơ chế cập nhật trạng thái cạnh tranh giữa nhiều producer:

- Hai producer có thể gửi không đúng thứ tự sự kiện.
- Retry cũ đến muộn có thể ghi đè giá trị mới hơn.
- Field không có trong payload retry vẫn có thể còn ở point do union.
- Một HTTP response thất lạc làm client không biết lần ghi nào đã thắng.

Nếu cần cập nhật có thứ tự, hãy tạo event points với timestamp/sequence đáng tin và query latest theo quy tắc rõ ràng; nếu cần transaction/conditional update, dùng hệ thống quản lý trạng thái phù hợp.

## 9. Event ID, tag cardinality và nơi thực hiện deduplication

### 9.1. Event ID ở field hay tag?

| Vị trí | Tác động đến point identity | Phù hợp |
| --- | --- | --- |
| **Field string** | Không làm point khác | Đính kèm ID để đối chiếu; không phải unique key |
| **Tag** | Làm tag set khác, có thể tạo point identity khác | Trường hợp event-level cần filter theo ID và chấp nhận chi phí |
| **Timestamp** | Tham gia point identity | Phù hợp với event time duy nhất/độ phân giải đủ |
| **Dedupe ledger bên ngoài** | Không đổi point key | Đếm/khử trùng event ID ở tầng nghiệp vụ |

Trên OSS 1.x/2.x TSM, tag value duy nhất mỗi event tạo nhiều series keys, làm tăng cardinality và chi phí index. Đừng thêm **request_id**, **message_id** hoặc UUID vào tag chỉ để né duplicate point nếu mỗi giá trị xuất hiện đúng một lần.

Trên InfluxDB 3 Core, engine xử lý tag cardinality lớn tốt hơn TSM, nhưng mỗi cột/giá trị và row vẫn có chi phí lưu trữ, query và quản trị. Chỉ đưa event ID vào tag khi use case truy vấn event-level cần nó và schema đã được kiểm thử.

### 9.2. Tại sao event_id field không đủ để deduplicate?

InfluxDB không áp unique constraint lên field string event_id. Hai point có thể cùng event_id nhưng khác timestamp và vẫn là hai point; hai point có cùng timestamp/tag set nhưng event_id khác trong field lại có thể hợp nhất thành một point.

Nếu cần đảm bảo một event nghiệp vụ chỉ được tính một lần, dedup phải dùng **event_id ở hệ thống có khả năng lưu khóa/unique constraint hoặc cơ chế idempotency tương ứng**. Có thể dùng một bảng ledger lưu event ID đã xử lý, nhưng cần thiết kế tính nguyên tử giữa cập nhật ledger và ghi InfluxDB; nếu hai thao tác ở hai hệ thống không cùng transaction, vẫn còn cửa sổ crash giữa chúng.

### 9.3. Khi nào cần event store riêng?

Nếu yêu cầu bao gồm:
- tra cứu từng event theo ID;
- đảm bảo không mất hoặc không đếm hai lần;
- audit ai đã gửi gì và khi nào;
- cập nhật/trạng thái có điều kiện;
- giữ thứ tự sự kiện và replay theo offset;

thì nên giữ nguồn sự thật trong **durable event log, queue hoặc database nghiệp vụ**. InfluxDB nhận bản sao phục vụ phân tích time series: metrics, rollup, latency, sensor values và trạng thái theo thời gian. Không dùng dashboard time series làm ledger giao dịch duy nhất.

## 10. Telegraf: buffer, retry và tracking metrics

### 10.1. Output buffer xử lý lỗi đích thế nào?

Mỗi output plugin của Telegraf có buffer riêng. Khi đích không truy cập được, metric chờ trong buffer và được retry ở lần flush sau. Các tham số thường gặp:

- **metric_batch_size:** số metric tối đa trong một batch.
- **flush_interval:** chu kỳ flush nếu batch chưa đầy.
- **metric_buffer_limit:** số metric tối đa được giữ trong buffer của từng output.
- **buffer_strategy:** cách lưu buffer, ví dụ memory hoặc disk.

Theo tài liệu Telegraf, buffer mặc định ở memory: khi đầy, metric cũ nhất có thể bị loại để nhường chỗ cho metric mới; buffer trong RAM cũng mất khi tiến trình Telegraf dừng. Cấu hình **disk** lưu buffer của output xuống write-ahead log và tiếp tục flush sau restart, nhưng dung lượng file không được tự giới hạn; phải giám sát thư mục buffer để tránh đầy đĩa.

### 10.2. Cấu hình minh họa disk buffer

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "sensor_raw"
~~~

Đây là ví dụ **output OSS 2.x**; target, token và đường dẫn cần thay theo môi trường. Disk buffer giúp giữ metric đang chờ khi Telegraf restart, nhưng **không tự tạo exactly-once**. Nếu write đã thành công nhưng Telegraf không ghi nhận/hoàn tất trạng thái giao nhận trước khi crash, metric có thể được gửi lại.

### 10.3. Tracking metrics với queue-based inputs

Một số input plugins như Kafka, MQTT hoặc AMQP hỗ trợ **tracking metrics**. Với plugin nội bộ có hỗ trợ, Telegraf theo dõi metric từ input qua pipeline và chỉ ACK message về nguồn sau khi metric được chuyển tới các output. Nếu Telegraf dừng trước khi message được giao xong, nguồn có thể phát lại message.

Ví dụ cấu hình minh họa Kafka consumer dùng payload line protocol:

~~~toml
[[inputs.kafka_consumer]]
  brokers = ["kafka-1:9092", "kafka-2:9092"]
  topics = ["sensor-events"]
  consumer_group = "telegraf-sensor-metrics"
  offset = "oldest"
  max_undelivered_messages = 1000
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "sensor_raw"
~~~

**max_undelivered_messages** giới hạn lượng message đã đọc nhưng chưa được giao tới output. Cần chọn theo **metric_batch_size**, throughput và năng lực đích. Đặt quá cao có thể tạo luồng batch liên tục; đặt quá thấp có thể làm giảm hiệu quả flush.

Tracking metrics **không phải exactly-once**: vẫn có cửa sổ sau khi output đã ghi thành công nhưng trước khi queue commit ACK/offset. Ngoài ra, tài liệu Telegraf nêu ACK tracking chỉ áp dụng cho **internal plugins**; external plugins có thể ACK metric bất kể output thực tế. Kiểm tra khả năng hỗ trợ của đúng input plugin và phiên bản Telegraf trước khi dựa vào cơ chế này.

### 10.4. Hai lớp bảo vệ khác nhau

| Cơ chế | Bảo vệ điều gì? | Không bảo vệ điều gì? |
| --- | --- | --- |
| Output memory buffer | Giữ metric tạm khi output tạm lỗi | Restart, buffer đầy, duplicate effect |
| Output disk buffer | Giữ metric chờ qua restart | Đĩa đầy, ACK queue nguyên tử, exactly-once |
| Tracking metrics | Phối hợp ACK nguồn với giao metric tới output | Cửa sổ crash sau write trước ACK, external plugin limitation |
| Durable queue | Giữ message và replay theo offset/ACK | Không tự khử trùng tại InfluxDB |
| Stable point identity | Làm replay cùng point có thể idempotent | Không đếm riêng số lần giao; không giải quyết mọi conflict |
| Dedupe ledger | Chặn event ID đã xử lý nếu có cơ chế nguyên tử | Không tự transaction với InfluxDB nếu đặt ở hệ thống khác |

## 11. Batch, partial write và replay có kiểm soát

### 11.1. Batch không phải một event duy nhất

Một HTTP request có thể chứa hàng trăm hoặc hàng nghìn point. **Batch ID** giúp theo dõi request nhưng không làm các point bên trong trở thành một giao dịch duy nhất. Khi một dòng sai, hành vi chấp nhận một phần hay từ chối toàn bộ phụ thuộc endpoint/sản phẩm và tham số API.

Trước khi retry batch:

1. Lưu payload bất biến hoặc danh sách point có khóa xác định.
2. Đọc status code và response body; ghi nhận dòng/loại lỗi nếu server cung cấp.
3. Kiểm tra endpoint có thể chấp nhận một phần batch hay không.
4. Nếu không rõ những dòng nào đã được nhận, query/đối soát theo khóa point hoặc replay các dòng có semantics idempotent đã được kiểm chứng.
5. Không thay timestamp hoặc tags khi chia batch/retry.

Với **InfluxDB 3 Core**, native write API có tùy chọn **accept_partial**; trong smoke test có thể đặt **accept_partial=false** nếu muốn từ chối toàn bộ batch khi có dòng lỗi và API/phiên bản hỗ trợ tham số đó. Đừng áp dụng tham số này cho API v1/v2 nếu endpoint không hỗ trợ.

### 11.2. Chia batch không được thay danh tính point

Ví dụ batch gốc:

~~~text
environment,device=s-17 temperature_c=26.4 1765000000000000000
environment,device=s-18 temperature_c=31.2 1765000000000000000
environment,device=s-19 temperature_c=24.9 1765000000000000000
~~~

Nếu tách thành ba request, từng dòng vẫn giữ nguyên measurement, tags, fields và timestamp. Nếu retry request thứ hai, chỉ retry point của s-18 hoặc replay batch có khóa ổn định; không gán timestamp hiện tại mới cho cả batch.

### 11.3. Đối soát sau partial write

Đối với nguồn có event ID, có thể so:
- số message được đọc từ queue;
- số message đã ACK/commit;
- số point ghi thành công theo response;
- số event ID trong ledger hoặc DLQ;
- số point đọc lại theo time range và tags.

Không thể chỉ dùng **COUNT(points)** trong InfluxDB để chứng minh số event đã giao chính xác, vì duplicate points có thể bị hợp nhất. Đối soát event-level phải dựa trên định danh sự kiện ở nguồn hoặc kho ledger phù hợp.

## 12. Kiến trúc khuyến nghị cho pipeline telemetry

~~~mermaid
flowchart LR
    A["Sensor / Application"] --> B["Event ID + event_time + sequence"]
    B --> C["Durable queue / event log"]
    C --> D["Consumer / Telegraf"]
    D --> E["Validate + serialize immutable point"]
    E --> F["InfluxDB write API"]
    F --> G["Response / retry"]
    G -->|Success| H["ACK / commit source offset"]
    G -->|Transient failure| C
    G -->|Invalid payload| I["DLQ / quarantine"]
    F --> J["Readback / reconciliation"]
    J --> K["Metrics, dashboards, alerts"]
~~~

Một luồng vận hành vững chắc có thể chia thành các bước:

1. **Nguồn tạo event:** sinh event ID ổn định, event time và sequence nếu có; payload không đổi giữa các attempts.
2. **Durable queue:** giữ message đến khi consumer xác nhận theo semantics của broker; cấu hình retention/replication/ack phù hợp.
3. **Consumer:** parse và validate schema; giữ metadata event ID trong log/ledger; serialize line protocol một cách xác định.
4. **Write:** gửi batch với point identity ổn định; phân loại lỗi và retry theo backoff.
5. **ACK:** chỉ xác nhận nguồn sau khi output đã thành công theo cơ chế consumer; chấp nhận khả năng redelivery trong khoảng lỗi.
6. **DLQ:** cách ly message không hợp lệ hoặc lỗi không thể retry; không âm thầm bỏ.
7. **Reconciliation:** đối chiếu offset, event IDs, response logs và dữ liệu truy vấn; phát hiện backlog, duplicate hoặc missing events.

Nếu cần **exactly-once business processing**, phải xác định rõ nơi lưu trạng thái dedupe và cơ chế commit nguyên tử. Outbox pattern ở hệ thống nghiệp vụ giúp không mất sự kiện giữa transaction nghiệp vụ và publish queue; tuy nhiên, outbox + queue + InfluxDB vẫn là nhiều hệ thống khác nhau. Nếu không có transaction hoặc idempotent effect ở sink, crash giữa ghi InfluxDB và commit dedupe vẫn có thể tạo replay. Không quảng cáo pipeline này là exactly-once chỉ vì có outbox.

## 13. Thực hành kiểm tra duplicate và retry

### 13.1. Thí nghiệm trên OSS 2.x

Giả định bucket **retry_lab** đã tồn tại và token có quyền write/read. Ghi cùng point hai lần, giữ nguyên timestamp:

~~~text
retry_probe,device=s-17 value=26.4 1765000000000000000
retry_probe,device=s-17 value=26.4 1765000000000000000
~~~

Kỳ vọng chỉ có một point identity ở timestamp đó. Thử ghi lại cùng khóa nhưng field value khác:

~~~text
retry_probe,device=s-17 value=27.1 1765000000000000000
~~~

Theo semantics OSS 2.x, field value mới thay giá trị cũ. Thử thêm field khác:

~~~text
retry_probe,device=s-17 value=27.1,battery_pct=86.5 1765000000000000000
~~~

Field set được hợp nhất, vì vậy battery_pct xuất hiện cùng point.

Đọc bằng Flux:

~~~flux
from(bucket: "retry_lab")
  |> range(start: 2025-12-06T00:00:00Z, stop: 2025-12-07T00:00:00Z)
  |> filter(fn: (r) =>
    r._measurement == "retry_probe" and
    r.device == "s-17"
  )
~~~

Khoảng thời gian ở ví dụ là minh họa; chọn range thực sự chứa timestamp thử. Không dùng range hiện tại nếu timestamp được hardcode ở quá khứ.

### 13.2. Thí nghiệm trên InfluxDB 3 Core

Ghi hai point cùng table/tag set/time nhưng field khác nhau:

~~~text
retry_probe,device=s-17 value=26.4 1765000000000000000
retry_probe,device=s-17 value=27.1 1765000000000000000
~~~

Core xem chúng là cùng row identity. **Không viết bài kiểm tra mong đợi giá trị 27.1 luôn thắng**: kết quả xung đột không xác định. Để mô hình hóa thay đổi, ghi append-only với timestamp sự kiện khác nhau:

~~~text
retry_probe,device=s-17 value=26.4 1765000000000000000
retry_probe,device=s-17 value=27.1 1765000060000000000
~~~

Query bản ghi mới nhất:

~~~sql
SELECT time, device, value
FROM retry_probe
WHERE time >= TIMESTAMP '2025-12-06T00:00:00Z'
  AND device = 's-17'
ORDER BY time DESC
LIMIT 1;
~~~

### 13.3. Mô phỏng timeout và replay ở client

Trong một môi trường lab có thể mô phỏng trường hợp response thất lạc bằng proxy hoặc test client:

1. Client gửi point P với timestamp cố định.
2. Proxy chuyển request tới InfluxDB nhưng không chuyển response về client.
3. Client ghi nhận timeout và retry **cùng payload P**.
4. Query readback để kiểm tra point identity và giá trị.
5. Lặp lại với payload khác field value để quan sát khác biệt giữa TSM và Core.

Không thực hiện thử nghiệm này trên production hoặc với dữ liệu thật chưa có kế hoạch đối soát. Mục tiêu là xác minh ứng dụng giữ nguyên event time và payload qua retry.

## 14. Bảng chẩn đoán các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Query có một point dù queue báo hai delivery | Hai delivery có cùng point identity và được hợp nhất | Đối chiếu event ID ở nguồn, không đếm request |
| Cùng event xuất hiện hai timestamp | Retry bỏ timestamp, server gán ingest time mới | Giữ event_time gốc và precision |
| Giá trị cũ ghi đè giá trị mới trên Core | Duplicate point có field conflict, thứ tự không xác định | Chuyển sang append-only với timestamp duy nhất |
| Field cũ vẫn tồn tại sau retry payload ngắn hơn | Field set được hợp nhất; không có field delete | Ghi rõ semantics, dùng field/status version mới hoặc mô hình riêng |
| Telegraf mất metric khi restart | Buffer memory mặc định không bền | Cân nhắc disk buffer và giám sát dung lượng |
| Telegraf queue redeliver sau crash | Crash sau output success nhưng trước ACK/offset commit | Thiết kế idempotent replay và reconciliation |
| Buffer đầy nhưng server vẫn down | metric_buffer_limit đã đạt | Tăng năng lực đích, điều chỉnh queue/buffer, cảnh báo drop |
| Retry làm server quá tải hơn | Retry đồng loạt, không có backoff/jitter | Exponential backoff, jitter, rate limit |
| Batch trả lỗi nhưng một số point vẫn có mặt | Endpoint hỗ trợ partial write hoặc response không phản ánh toàn batch | Kiểm tra semantics API và đối soát từng point |
| Hai event khác nhau biến thành một point | Timestamp precision quá thấp hoặc tag set thiếu phân biệt | Dùng event time đủ độ phân giải, aggregate có chủ đích hoặc event store |
| Event ID field khác nhau nhưng vẫn hợp nhất | Field không tham gia point identity | Dùng ledger hoặc event-level key có thiết kế |
| Event ID tag làm series tăng nhanh trên TSM | Mỗi event tạo tag set riêng | Đưa ID về field/ledger hoặc dùng store phù hợp |

## 15. Checklist thiết kế retry trước khi production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Event có ID ổn định không? | Cùng logical event giữ cùng ID qua mọi attempts |
| Event time có được giữ không? | Retry không tạo timestamp mới |
| Precision có nhất quán không? | Mọi writer serialize theo cùng hợp đồng |
| Payload có bất biến không? | Không lấy lại giá trị mới rồi gọi đó là retry cũ |
| Duplicate semantics đã biết chưa? | Đã phân biệt TSM và InfluxDB 3 Core |
| Retry policy có phân loại lỗi không? | 4xx dữ liệu không bị retry mù; 429/5xx có backoff |
| Batch có được kiểm soát partial không? | Biết rõ endpoint có thể nhận một phần hay không |
| Queue ACK ở thời điểm nào? | Sau output thành công theo tracking/consumer contract |
| Buffer có bền vững không? | Hiểu memory vs disk, giới hạn và cảnh báo |
| DLQ có hoạt động không? | Payload lỗi được giữ để sửa và replay |
| Có reconciliation không? | So sánh offset, event ID, write logs và readback |
| Exactly-once được định nghĩa ở đâu? | Ranh giới hệ thống, khóa dedupe và transaction được nêu rõ |

## 16. Bài tập tự kiểm tra có đáp án

**Bài 1 — Timeout sau write.** Client gửi point, InfluxDB ghi thành công nhưng response bị mất. Client có nên tạo timestamp mới khi retry không?

**Đáp án:** Không. Retry cùng event phải giữ measurement/table, tag set, timestamp, precision và fields. Timestamp mới sẽ biến lần gửi lại thành một point khác.

**Bài 2 — Đếm event.** Kafka báo một record đã được giao hai lần, nhưng Flux chỉ thấy một point. Có phải Kafka sai không?

**Đáp án:** Không. Hai delivery có thể ghi cùng measurement + tag set + timestamp và được InfluxDB hợp nhất. Số lần delivery và số point là hai đại lượng khác nhau.

**Bài 3 — Field ID.** Hai dòng có cùng measurement, tags và timestamp nhưng field event_id khác nhau. Chúng có phải hai point không?

**Đáp án:** Không. Field không tham gia point identity. Field set có thể hợp nhất; event_id field không tạo unique key.

**Bài 4 — TSM và Core.** Hai write trùng khóa, cùng field key nhưng value khác. Kết quả khác nhau thế nào?

**Đáp án:** OSS 1.x/2.x TSM dùng giá trị của lần ghi sau theo duplicate point semantics; InfluxDB 3 Core không bảo đảm giá trị nào được giữ. Core nên dùng append-only cho lịch sử thay đổi.

**Bài 5 — ACK nguồn.** Consumer ghi InfluxDB thành công rồi crash trước khi commit offset. Queue redeliver. Đây là lỗi hay hành vi at-least-once?

**Đáp án:** Đây là cửa sổ redelivery bình thường của at-least-once. Sink cần xử lý replay an toàn; không thể suy ra queue đã giao sai.

**Bài 6 — Telegraf disk buffer.** Chuyển buffer từ memory sang disk có bảo đảm exactly-once không?

**Đáp án:** Không. Disk buffer giúp giữ metric chờ qua restart, nhưng không tạo transaction nguyên tử giữa output InfluxDB và ACK của nguồn. Replay vẫn có thể xảy ra.

**Bài 7 — Giảm cardinality.** Một nhóm thêm tag request_id mới cho mỗi event để giữ duplicate riêng. Có rủi ro gì trên TSM?

**Đáp án:** Mỗi request ID tạo tag set mới, cardinality tăng nhanh và làm tăng chi phí index. Nên cân nhắc field + event ledger hoặc event store chuyên dụng.

**Bài 8 — Partial batch.** Một batch gồm 100 point có một dòng lỗi. Có thể mặc định rằng không dòng nào đã ghi không?

**Đáp án:** Không. Phải kiểm tra semantics partial write của endpoint, response body và đối soát point. Nếu API v3 hỗ trợ, có thể đặt accept_partial=false cho phép thử toàn batch.

## 17. Tài liệu chính thức theo phiên bản

1. [InfluxDB OSS 1.x — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — khóa point và cách hợp nhất fields.
2. [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — field union, giá trị ghi sau, cách giữ các điểm riêng.
3. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — duplicate points, overwrite không xác định và append-only.
4. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/) — batch, duplicate data và hiệu năng ghi.
5. [Telegraf — Metrics and tracking metrics](https://docs.influxdata.com/telegraf/v1/concepts/metrics/) — buffer, tracking và ACK cho queue-based inputs.
6. [Telegraf — The data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/) — output buffer, retry, memory/disk buffer strategy.
7. [Telegraf — Kafka consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/kafka_consumer/) — max undelivered messages và tracking metrics.
8. [Telegraf — MQTT consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/) — persistent session, QoS và tracking.

> **Nguyên tắc vận hành:** Retry an toàn bắt đầu bằng việc giữ nguyên logical event, event time, precision và point identity. At-least-once giúp hạn chế mất message nhưng có thể phát lại; InfluxDB có quy tắc duplicate riêng theo engine. Hãy dùng idempotent replay khi phù hợp, append-only cho lịch sử thay đổi trên InfluxDB 3 Core, và một nguồn event/dedupe có thẩm quyền khi nghiệp vụ thực sự đòi hỏi exactly-once.
