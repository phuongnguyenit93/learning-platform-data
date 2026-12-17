# Quản lý producer acknowledgment, retry và khả năng phát trùng

Một producer gửi thông điệp rồi gặp timeout. Có hai khả năng rất khác nhau: broker chưa ghi thông điệp, hoặc broker đã ghi nhưng phản hồi bị mất. Nếu producer bỏ qua, có thể mất dữ liệu. Nếu gửi lại, có thể tạo hai bản của cùng sự kiện.

Quản lý publish đáng tin cậy không chỉ là bật retry. Cần hiểu acknowledgment xác nhận điều gì, giữ được danh tính sự kiện qua các lần thử và giới hạn retry/buffer khi broker chậm. Bài học trình bày các nguyên tắc đó, minh họa bằng Kafka và RabbitMQ, đồng thời liên hệ tới luồng thu thập cho kho dữ liệu và lakehouse.

Sau bài học, bạn có thể:

- Phân biệt send cục bộ, broker acknowledgment và consumer/sink commit.
- Xử lý trạng thái publish chưa rõ mà không giả định thông điệp chưa tồn tại.
- Thiết kế danh tính event, attempt và correlation.
- Chọn retry có giới hạn, backoff và backpressure.
- Giải thích phạm vi của idempotent producer và nguy cơ đảo thứ tự.
- Kiểm thử mất ack, crash và phát lại, rồi đối soát theo event ID.

## 1. Một lần publish có nhiều mốc

```text
Ứng dụng có ý định phát
    → serialize/kiểm tra
    → client nhận vào buffer
    → request đi tới broker
    → broker đạt điều kiện chấp nhận
    → broker gửi ack
    → producer nhận và lưu kết quả
    → consumer đọc
    → sink xử lý/commit
```

Không phải mỗi API `send` hoặc `publish` quay về đều có nghĩa broker đã xác nhận. Một số client chỉ báo đã nhận vào hàng đợi cục bộ; kết quả thật đến qua callback, future hoặc confirm bất đồng bộ.

Ví dụ KafkaProducer có `send()` bất đồng bộ và buffer gửi. Cần quan sát kết quả hoàn tất, không chỉ việc gọi hàm không ném exception tức thời. [KafkaProducer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)

### Ba loại xác nhận khác nhau

| Mốc | Nó xác nhận | Nó chưa xác nhận |
|---|---|---|
| Client nhận record cục bộ | Client có thể tiếp tục gửi theo API | Broker đã ghi hoặc dữ liệu bền qua crash producer |
| Broker ack/confirm | Điều kiện chấp nhận của broker/protocol đã đạt | Consumer đã xử lý hoặc warehouse đã commit |
| Consumer/sink kết quả | Phạm vi xử lý phía nhận đã hoàn tất theo hợp đồng | Mọi hệ thống khác cũng hoàn tất |

Một publisher confirm của RabbitMQ không phải consumer acknowledgment. Hai cơ chế bao phủ hai chiều giao tiếp riêng. [RabbitMQ: Publisher confirms and consumer acknowledgements](https://www.rabbitmq.com/docs/confirms)

Từ góc nhìn DataOps, cần lưu/đo từng mốc đúng tên. Một dashboard “publish success” không nên được diễn giải thành “báo cáo đã cập nhật”.

## 2. Ack là một hợp đồng, không phải từ đồng nghĩa với mọi độ bền

Hỏi rõ:

- Broker xác nhận sau điều kiện nào?
- Điều kiện replication/persistence nào đã bật?
- Thông điệp có được route tới đích cần thiết không?
- Nếu kết nối hoặc leader lỗi, còn bản sao nào được cam kết?
- Ack gắn với record, batch hay transaction nào?
- Producer đã nhận ack hay mới chỉ thấy broker có thể đã gửi?

Một cấu hình ưu tiên latency có thể trả ack ở mốc sớm hơn cấu hình ưu tiên độ bền. Tuy nhiên, chỉ tăng mức ack không tự khử mọi bản sao hoặc bảo đảm delivery qua mọi dạng hỏng storage.

### Minh họa các mức acks của Kafka

| Cấu hình | Ý nghĩa phạm vi producer cần hiểu |
|---|---|
| `acks=0` | Không chờ broker response để xác nhận từng publish |
| `acks=1` | Chờ leader ghi theo semantics cấu hình, chưa chờ đầy đủ follower |
| `acks=all` | Chờ điều kiện xác nhận của tập ISR theo chính sách replication áp dụng |

Với mô hình ISR được mô tả trong tài liệu topic, `min.insync.replicas` đặt điều kiện tối thiểu khi dùng `acks=all`; nó không có nghĩa broker chỉ cần chờ đúng từng ấy replica dù ISR còn lớn hơn. Ví dụ replication factor 3, ISR có cả ba và min ISR 2 thì write all vẫn liên quan cả ba ISR; khi ISR không đáp ứng tối thiểu, write có thể bị từ chối. Các tính năng replication khác có thể thay semantics, nên đối chiếu cấu hình/version thực tế. [Apache Kafka: min.insync.replicas](https://kafka.apache.org/44/configuration/topic-configs/)

Không kết luận `acks=all` nghĩa là mọi broker trong cluster hoặc mọi replica đã cấu hình đều luôn có cùng record tại mọi thời điểm. Cũng không coi một exception sau append là bằng chứng record chưa từng được ghi.

## 3. Phân biệt ba kết quả của một lần thử

| Kết quả | Producer biết gì? | Hướng xử lý |
|---|---|---|
| Confirmed | Đã nhận xác nhận tương ứng với publish | Lưu kết quả; không gửi lại chỉ vì bước phía sau chậm |
| Rejected/failed có ý nghĩa rõ | Có lỗi cụ thể ở một giai đoạn đã xác định | Phân loại và xử lý theo semantics lỗi |
| Unknown | Không biết broker đã chấp nhận chưa | Giữ ý định, identity và quy trình retry/đối soát an toàn |

“Failed” là trạng thái của lần gọi/attempt, chưa chắc là mệnh đề “record không tồn tại”. Cần xem exception, API và thời điểm lỗi.

### Một số lỗi cần được phân loại

| Ví dụ | Nhận định thận trọng |
|---|---|
| Validation/serialize lỗi trước khi client gửi record này | Sửa dữ liệu/hợp đồng; gửi lại nguyên lỗi thường không giúp |
| Không có quyền publish | Sửa quyền/cấu hình; không retry vòng kín để mong tự hết |
| Broker tạm thời không sẵn sàng | Có thể retry theo protocol và ngân sách |
| Timeout sau khi request đã rời producer | Có thể broker đã ghi; kết quả còn chưa rõ |
| Mất kết nối khi có nhiều request in-flight | Những request chưa được xác nhận cần được khôi phục theo giao thức |
| Route không có đích | Kiểm tra topology/contract, không coi mọi confirm là đủ |
| Callback báo lỗi vì hết thời gian client | Xem khả năng record đã tới broker; giữ bằng chứng/identity |

Đừng gom mọi exception vào một nhánh “retry ngay”. Cũng đừng đánh dấu thành công sau khi đã catch exception chỉ để job điều phối không báo lỗi.

### Timeout không phải rollback

```text
Producer                  Broker
   | ---- publish E ---->    |
   |                         | ghi E
   | <--- ack bị mất ----    |
   | ... timeout ...         |
```

Record có thể tồn tại dù producer chưa có xác nhận. Hệ thống phân tán không cho caller biết kết quả chỉ từ việc đồng hồ cục bộ hết hạn.

## 4. Vì sao retry có thể phát trùng?

Giả sử sự kiện nghiệp vụ:

```json
{
  "event_id": "evt-201",
  "entity_id": "order-42",
  "entity_version": 1,
  "status": "CREATED"
}
```

Các giá trị là dữ liệu minh họa. Một sự kiện tiếp theo của cùng đơn có thể là `evt-202`, version 2, status CONFIRMED. Nó là sự kiện mới hợp lệ, không phải bản sao.

Kịch bản:

1. Producer gửi evt-201.
2. Broker ghi record đầu.
3. Ack mất trên đường về.
4. Producer retry mà broker không nhận diện lần gửi lại.
5. Broker ghi record thứ hai cùng event ID.

Lúc này có hai record vận chuyển nhưng chỉ một sự kiện nghiệp vụ.

Nếu không retry khi chưa nhận ack, hệ thống có thể mất sự kiện ở trường hợp request chưa tới broker. Nếu retry không có cơ chế chống lặp, hệ thống có thể phát trùng ở trường hợp broker đã ghi.

RabbitMQ mô tả rõ khả năng này khi publisher phải gửi lại những thông điệp chưa nhận confirm sau lỗi kết nối. Consumer cần có thiết kế dedup hoặc lũy đẳng phù hợp. [RabbitMQ: Publisher data safety](https://www.rabbitmq.com/docs/reliability)

### Phát trùng không chỉ đến từ retry của client

- Hai worker cùng đọc một outbox row.
- Ứng dụng retry toàn giao dịch publish với identity mới.
- Tiến trình đã được ack nhưng crash trước khi lưu trạng thái “đã phát”.
- Người vận hành replay một phạm vi đã được công bố.
- Hai hệ thống cùng phát một nghiệp vụ mà chưa có quy tắc sở hữu.
- Một event được ghi vào hai vị trí vận chuyển khác nhau rồi downstream hợp nhất.

Vì vậy, tắt retry chỉ loại một nguồn thử lại và có thể tăng mất dữ liệu; nó không giải quyết toàn bộ bài toán danh tính nghiệp vụ.

## 5. Tách event ID, attempt ID và identity của protocol

| Danh tính | Vai trò | Có đổi khi retry cùng ý định không? |
|---|---|---|
| Event ID | Nhận diện sự kiện nghiệp vụ logic | Không |
| Entity/business key | Nhận diện thực thể như order-42 | Nhiều event hợp lệ có thể cùng key |
| Entity version | Thứ tự/phiên bản nghiệp vụ nếu có | Giữ nguyên với cùng event |
| Publish attempt ID | Theo dõi từng lần thử ở ứng dụng | Có thể đổi |
| Producer/session/sequence | Giao thức nhận diện retry của client/broker | Do protocol/client quản lý |
| Broker position | Vị trí record đã được broker ghi | Được biết theo kết quả protocol |

Không dùng attempt ID sinh mới làm event ID mỗi lần retry. Không dùng entity ID làm event ID nếu một đơn có nhiều thay đổi.

Một envelope nên giữ payload nghiệp vụ ổn định qua retry, còn số lần thử/thời gian gửi là metadata riêng. Nếu retry sửa timestamp nghiệp vụ hoặc nội dung, downstream khó xác định đây là bản sao hay một correction.

Cùng event ID khác payload phải được báo xung đột. So sánh có thể dựa trên bản chuẩn hóa/fingerprint đã định nghĩa, không dựa vào byte serialize tình cờ có thứ tự trường khác.

Broker position khác nhau không chứng minh hai nghiệp vụ khác nhau. Ngược lại, hai event có payload giống hệt vẫn có thể là hai nghiệp vụ hợp lệ nếu có identity riêng.

## 6. Idempotent producer bảo vệ phần nào?

Idempotent producer dùng thông tin của protocol để broker nhận diện một số lần gửi lại của cùng lần phát và tránh thêm bản sao trong log. Điều đó khác dedup theo event ID nghiệp vụ.

Nếu ứng dụng gọi send mới hoặc tiến trình phục hồi tạo một publish mới, không được mặc định broker suy ra nó trùng với record trước chỉ vì payload/key giống nhau.

Tài liệu KafkaProducer phân biệt retry nội bộ với việc ứng dụng chủ động gửi lại. Transaction và identity ổn định giữa các phiên cũng có cơ chế riêng; chỉ bật idempotence chưa làm mọi side effect ngoài broker thành exactly once. [KafkaProducer: Idempotent and transactional producer](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)

```text
Client retry có cùng identity protocol
    → có thể được broker nhận diện trong phạm vi giao thức

Ứng dụng tạo lần send mới cho cùng nghiệp vụ
    → có thể thành record mới
    → vẫn cần event ID và xử lý phù hợp ở cấp nghiệp vụ
```

Đừng tự gán sequence nội bộ của client để thay broker protocol. Dùng API chính thức và hiểu các điều kiện phiên bản/cấu hình của nó.

## 7. Mô hình Python: hai record hay một record?

Đoạn mã sau là mô hình tuần tự trong bộ nhớ, không phải triển khai Kafka/RabbitMQ và không có durability. `transport_token` chỉ giúp minh họa danh tính protocol; API thật do client/broker quản lý.

```python
from dataclasses import dataclass


class AckLost(TimeoutError):
    pass


@dataclass(frozen=True)
class Event:
    event_id: str
    entity_id: str
    entity_version: int
    status: str


class ModelBroker:
    def __init__(self, protocol_dedup):
        self.protocol_dedup = protocol_dedup
        self.records = []
        self.tokens = {}

    def publish(self, event, transport_token, drop_reply=False):
        if self.protocol_dedup and transport_token in self.tokens:
            offset, original = self.tokens[transport_token]
            if original != event:
                raise ValueError("PROTOCOL_TOKEN_PAYLOAD_CONFLICT")
        else:
            offset = len(self.records)
            self.records.append(event)
            if self.protocol_dedup:
                self.tokens[transport_token] = (offset, event)

        # Broker đã xử lý; phản hồi có thể không tới producer.
        if drop_reply:
            raise AckLost("BROKER_RESULT_NOT_OBSERVED")

        return {
            "offset": offset,
            "event_id": event.event_id,
        }


def run_case(name, protocol_dedup, new_application_send):
    broker = ModelBroker(protocol_dedup)
    event = Event("evt-201", "order-42", 1, "CREATED")

    try:
        broker.publish(
            event,
            transport_token="producer-session-1:sequence-1",
            drop_reply=True,
        )
    except AckLost:
        retry_token = (
            "producer-session-2:sequence-1"
            if new_application_send
            else "producer-session-1:sequence-1"
        )
        result = broker.publish(event, retry_token)

    print(
        name,
        "broker_records=", len(broker.records),
        "business_event_ids=",
        {record.event_id for record in broker.records},
        "observed_ack=", result,
    )


run_case(
    "No protocol dedup",
    protocol_dedup=False,
    new_application_send=False,
)
run_case(
    "Recognized protocol retry",
    protocol_dedup=True,
    new_application_send=False,
)
run_case(
    "New application send",
    protocol_dedup=True,
    new_application_send=True,
)
```

Kỳ vọng số record lần lượt là 2, 1 và 2. Cả ba trường hợp chỉ có một business event ID là evt-201.

- Trường hợp đầu cho thấy ack mất cộng retry có thể tạo bản trùng.
- Trường hợp thứ hai cho thấy nhận diện retry có thể ngăn ghi thêm.
- Trường hợp thứ ba cho thấy chống trùng protocol không tự dedup mọi lần send mới của ứng dụng.

Mô hình không chứng minh bảo đảm của một broker thật. Nó tách hai loại identity để người học thiết kế diễn tập tích hợp đúng điểm lỗi.

Một consumer thử nghiệm cần đếm cả record vận chuyển lẫn event nghiệp vụ, đồng thời kiểm tra cùng ID khác payload. Chỉ đếm ID phân biệt có thể che giấu việc broker đã nhận nhiều bản sao.

## 8. Cấu hình Kafka cần được xem như một tập

Một cấu hình minh họa cho producer ưu tiên retry có kiểm soát, theo Kafka 4.4:

```properties
acks=all
enable.idempotence=true
max.in.flight.requests.per.connection=5

delivery.timeout.ms=120000
request.timeout.ms=30000
linger.ms=5

retry.backoff.ms=100
retry.backoff.max.ms=1000
max.block.ms=60000
```

Đây không phải cấu hình đầy đủ để kết nối: còn serializer, bootstrap, bảo mật và các yêu cầu môi trường. Các giá trị là điểm bắt đầu minh họa, không phải khuyến nghị hiệu năng cho mọi workload.

Idempotence cần `acks=all`, retry được cho phép và giới hạn in-flight tương thích. `delivery.timeout.ms` giới hạn thời gian báo kết quả sau khi send trở về; request timeout và max-block phục vụ các khoảng chờ khác. Giá trị delivery cần tương thích request timeout cộng linger. [Apache Kafka: Producer configuration](https://kafka.apache.org/44/configuration/producer-configs/)

Chương trình phải quan sát cấu hình có hiệu lực và lỗi khởi tạo, không chỉ file cấu hình mong muốn. Kiểm tra overrides từ framework, biến môi trường hoặc wrapper mà ứng dụng thực sự sử dụng.

### Các loại thời gian không thay thế nhau

Về mặt thiết kế, thường có:

| Ngân sách | Câu hỏi |
|---|---|
| Thời gian chờ nhận vào client | Metadata/buffer còn thiếu bao lâu trước khi lần gọi thất bại? |
| Thời gian một request | Chờ phản hồi của lần giao tiếp này bao lâu? |
| Delivery budget của client | Client được trì hoãn/retry record trong bao lâu? |
| Deadline nghiệp vụ | Sau bao lâu ý định phát cần được nâng xử lý hoặc chuyển trạng thái? |
| Thời gian giữ ý định bền vững | Còn có thể phục hồi/gửi lại sau crash tới khi nào? |

Một deadline ở tầng HTTP gọi producer có thể hết trước khi client publish hoàn tất. Cancel future hoặc ngừng chờ không được mặc định là đã hủy record ở broker.

Nếu ứng dụng lập tức gọi send mới trong khi lần cũ vẫn in-flight, nó có thể tạo hai lần phát chồng nhau. Thiết kế cần giữ correlation và trạng thái pending cho lần cũ.

Không dùng timeout thấp bất thường để “phát hiện lỗi nhanh” mà không đo latency đuôi; nó có thể tăng số lần kết quả chưa rõ và retry.

## 9. Retry có ngân sách, backoff và một nơi chịu trách nhiệm

Một retry policy cần định nghĩa:

- Lỗi nào được thử lại tự động.
- Lỗi nào cần sửa dữ liệu/cấu hình.
- Tổng thời gian và số lần thử tối đa ở từng tầng.
- Backoff, jitter và cách tôn trọng throttling nếu có.
- Nơi lưu ý định chưa hoàn tất.
- Cách xử lý khi hết ngân sách.
- Ai sở hữu việc phát lại sau restart.

### Backoff với jitter

Một mô hình phổ biến:

```text
bound_n = min(cap, base × 2^n)
delay_n được chọn ngẫu nhiên trong [0, bound_n]
```

Đây là full-jitter minh họa, không phải tuyên bố mọi client dùng cùng công thức. Mục tiêu là tránh nhiều producer cùng retry đúng một thời điểm và tạo thêm tải khi broker đang phục hồi.

Không retry tight loop khi lỗi quyền hoặc payload không hợp lệ. Backoff chỉ giãn thời gian; nó không sửa một lỗi cố định.

### Tránh retry nhân tầng không được phối hợp

Giả sử HTTP wrapper, thư viện ứng dụng và lớp gửi thấp hơn mỗi nơi cho tối đa ba attempt. Trong kịch bản tất cả tầng đều thử lại toàn bộ phần bên dưới, một thao tác có thể tạo tới `3×3×3=27` attempt thấp nhất.

Đây là giới hạn minh họa theo cách lồng retry, không phải số record broker chắc chắn nhận. Một attempt có thể chưa tới broker, được protocol dedup hoặc chứa nhiều record.

Ưu tiên để client xử lý các lỗi transient mà protocol đã hỗ trợ. Tầng ứng dụng giữ ý định, deadline và phục hồi dài hạn; không bao mỗi lỗi bằng một vòng send mới vô hạn.

### Hết ngân sách không đồng nghĩa ý định đã biến mất

Khi client hết delivery budget, ứng dụng có thể chuyển ý định sang trạng thái cần retry sau hoặc cần điều tra. Nếu hợp đồng cho phép bỏ theo TTL nghiệp vụ, phải ghi rõ lý do và số lượng; không âm thầm bỏ rồi báo mọi event đã được phát.

Không gửi một message “publish failed” vào cùng broker đang lỗi rồi coi đó là kênh lưu duy nhất. Cần nơi lưu có khả năng tồn tại qua chính lỗi đang xử lý.

## 10. Giữ ý định phát bền vững và trạng thái monotonic

Một outbox hoặc bảng ý định có thể lưu:

```text
event_id
entity_id / entity_version
schema_version
payload hoặc tham chiếu payload bất biến
payload_identity
created_at
status
last_attempt_id
attempt_count
next_attempt_at
confirmed_broker_metadata
last_error_class
```

Chi tiết từng attempt nên được giữ riêng khi cần audit. Không thay payload đã gắn với event ID trong lúc retry.

State machine minh họa:

```text
READY → IN_FLIGHT → CONFIRMED
           |
           ├→ UNKNOWN → RETRY_WAIT → IN_FLIGHT
           |
           └→ NEEDS_FIX / QUARANTINED

READY có thể chuyển NEEDS_FIX nếu lỗi trước khi gửi.
```

CONFIRMED là bằng chứng producer đã nhận ack phù hợp, không phải tên thay cho “consumer xử lý xong”.

### Crash sau ack nhưng trước lưu trạng thái

Broker đã nhận record và producer đã thấy ack, nhưng tiến trình dừng trước khi ghi outbox là CONFIRMED. Khi phục hồi, row vẫn pending.

Gửi lại có thể cần thiết để không bỏ ý định, nhưng có thể tạo bản vận chuyển mới. Giữ event ID ổn định và consumer lũy đẳng/dedup giúp bảo vệ tác dụng nghiệp vụ.

Một transaction Kafka có thể hỗ trợ phạm vi Kafka cụ thể, nhưng nó không tự commit cùng một database outbox ngoài Kafka nếu chưa có cơ chế phối hợp.

### Callback đến muộn và attempt chồng nhau

Một timeout đã kích hoạt retry, rồi ack của attempt cũ tới. Phải correlation đúng attempt/event/session để không gán ack cho một event khác.

State không nên bị cập nhật từ CONFIRMED về UNKNOWN chỉ vì một callback lỗi cũ tới sau. Đồng thời, cần biết có bao nhiêu attempt còn in-flight và liệu chúng có thể tạo thêm bản sao.

Không dựa vào thứ tự callback để suy thứ tự nghiệp vụ. Metadata broker và event version phục vụ mục đích khác nhau.

### Nhiều publisher đọc cùng outbox

Dùng cơ chế claim/lease và ownership phù hợp để tránh hai worker chủ động phát cùng ý định. Lease hết hạn không đảm bảo worker cũ đã dừng; có thể cần fencing hoặc sink-side idempotency theo kiến trúc.

Outbox giảm khoảng mất giữa nghiệp vụ và ý định phát khi được ghi trong cùng transaction. Nó không tự tạo cơ chế dedup cho broker hoặc cho mọi consumer.

## 11. Retry và thứ tự thông điệp

Giả sử evt-201 version 1 và evt-202 version 2 của order-42 được gửi cùng miền thứ tự:

```text
Gửi version 1 → lỗi transient
Gửi version 2 → thành công
Retry version 1 → tới sau
```

Nếu giao thức/cấu hình không bảo toàn thứ tự phù hợp, broker có thể thấy version 2 trước version 1. Consumer chỉ lấy “bản đến cuối” có thể làm trạng thái lùi.

Cần xác định:

- Key/partition/routing cho cùng thực thể.
- Số request in-flight và semantics retry của client.
- Nhiều producer có cùng phát một thực thể không.
- Sau restart/đổi partition còn giữ thứ tự theo hợp đồng không.
- Sink có version guard hoặc quy tắc xử lý event cũ không.

Giảm in-flight có thể giảm một loại rủi ro đảo thứ tự nhưng tác động throughput. Nó không tự tạo thứ tự toàn cục giữa nhiều producer/partition hoặc sửa các sự kiện nghiệp vụ vốn được tạo sai thứ tự.

Idempotent producer cũng không biến key entity thành một bản ghi duy nhất. Hai version hợp lệ vẫn phải được giữ hoặc áp dụng theo hợp đồng.

Với hệ thống cần đúng thứ tự nghiệp vụ, dùng version/sequence từ nguồn có ý nghĩa rõ; timestamp gửi hoặc callback không phải thay thế đáng tin cậy.

## 12. RabbitMQ: confirm, routing và connection scope

Trong RabbitMQ, publisher confirm cho biết broker đã xử lý publish theo phạm vi xác nhận; cần xét loại queue và cấu hình độ bền. Một thông điệp không route được tới queue vẫn có thể được confirm.

Nếu hợp đồng đòi phải route tới ít nhất một queue, dùng cơ chế phù hợp như `mandatory` và xử lý return, thay vì chỉ nhìn positive confirm. Tài liệu nêu return của message mandatory không route được được gửi trước confirm tương ứng. [RabbitMQ: When messages are confirmed](https://www.rabbitmq.com/docs/confirms)

Publisher cần theo dõi những publish đang chờ confirm và correlation theo channel/session của client. Khi kết nối được tạo lại, không coi sequence number của channel mới là bằng chứng cho các publish cũ chưa rõ.

Sau connection failure, tập chưa nhận confirm có thể bao gồm cả message broker đã nhận. Reconnect thành công chỉ phục hồi đường truyền, chưa xác nhận hay tự gửi lại toàn bộ ý định theo đúng hợp đồng ứng dụng. [RabbitMQ: Connection failure and publisher recovery](https://www.rabbitmq.com/docs/reliability)

Không đánh đồng publisher nack với consumer nack/requeue. Chúng ở hai giai đoạn khác nhau; đọc đúng API và metadata của từng chiều.

## 13. Buffer và backpressure khi broker chậm

Retry không làm producer có bộ nhớ vô hạn. Nếu tốc độ nhận event lớn hơn tốc độ phát thành công, hàng chờ tăng.

Giả sử ví dụ học tập:

- 10.000 event/giây.
- Payload trung bình 1 KiB.
- Broker không nhận được trong 60 giây.
- Chưa tính overhead, compression hoặc batching.

Dữ liệu payload tích lũy:

```text
10.000 × 60 = 600.000 event
600.000 KiB ≈ 585,94 MiB
```

Nếu chỉ có ngân sách buffer payload 100 MiB:

```text
Thời gian lấp đầy lý tưởng
    = 100 × 1.024 KiB / 10.000 KiB/s
    = 10,24 giây
```

Thực tế có metadata và các cấu trúc khác, nên không coi đây là bảo đảm buffer sẽ giữ đủ từng ấy giây.

Cần một chiến lược rõ:

- Chặn hoặc giảm tốc upstream theo hợp đồng.
- Giữ ý định ở outbox/journal bền vững có capacity phù hợp.
- Giới hạn số publish đang chờ và số retry đồng thời.
- Trả lỗi admission rõ ràng khi chưa nhận trách nhiệm lưu dữ liệu.
- Cảnh báo tuổi bản ghi cũ nhất và dung lượng còn lại.

Không đánh dấu đầu vào upstream là đã được tiếp nhận an toàn chỉ vì nằm trong một queue RAM có thể mất khi producer crash.

Nếu outbox/journal đã ghi bền và trở thành nơi chịu trách nhiệm replay, có thể bàn giao tiến độ upstream theo thiết kế đó. Bảo đảm nằm ở bản sao bền vững và hợp đồng ownership, không bắt buộc mọi nguồn đều phải chờ cùng một loại broker ack.

### In-flight records khác in-flight requests

Trong một trạng thái ổn định lý tưởng, tốc độ 10.000 record/giây và thời gian chờ ack trung bình 50 ms tương ứng khoảng:

```text
10.000 × 0,05 = 500 record đang chờ trung bình
```

Đây là số record theo giả định ổn định, không phải giá trị nên đặt cho một cấu hình đếm request theo connection. Một request có thể chứa batch nhiều record; còn tail latency, queue và retry làm phân bố pending khác.

Không dùng một công thức trung bình để cam kết không đầy buffer ở tải đỉnh.

### Khi broker hồi phục

Producer cần vừa giải phóng backlog vừa nhận event mới. Nếu capacity thành công chỉ ngang tốc độ input dài hạn, backlog có thể không giảm.

Tăng concurrency để catch-up có thể gây quá tải mới. Dùng giới hạn tải phù hợp, theo dõi throttling, error và ack latency, thay vì cho mọi ý định pending retry cùng lúc sau reconnect.

## 14. Đối soát publish trong pipeline dữ liệu

Ở một đường thu thập:

```text
Nguồn/file/API/CDC
    → ý định publish
    → broker record
    → consumer
    → file/table đích
    → sản phẩm dữ liệu
```

Mỗi tầng cần số đếm phù hợp:

| Số đo | Đếm đối tượng nào? |
|---|---|
| Accepted logical events | Những event ứng dụng đã nhận trách nhiệm xử lý |
| Publish attempts | Các lần thử gửi ở tầng được đo |
| Confirmed intents | Ý định đã có ack/kết quả xác nhận phù hợp |
| Unknown intents | Ý định chưa biết trạng thái broker |
| Broker records | Bản ghi vận chuyển thực tế |
| Distinct event IDs | Danh tính nghiệp vụ trong phạm vi đối soát |
| Applied business effects | Tác dụng được đích công nhận |
| Payload conflicts | Cùng identity khác nội dung |

Không cộng các cột này như những phần rời của cùng một tổng. Một event có thể có nhiều attempt, một số attempt chưa tới broker, một ack có thể bao phủ batch theo protocol.

### Ví dụ đối soát

Ứng dụng có 100 event ID hợp lệ. Sau sự cố, 98 ý định được xác nhận, 2 còn UNKNOWN. Audit broker cho thấy 101 record và đối chiếu chi tiết xác nhận đủ đúng 100 ID kỳ vọng, không có ID thừa hoặc payload xung đột.

Có thể kết luận:

- Hai UNKNOWN không đồng nghĩa hai event bị mất.
- Broker đang có toàn bộ ID kỳ vọng theo phạm vi audit.
- Có một lần xuất hiện record dư so với một bản cho mỗi ID.
- Cần liên kết kết quả audit để giải quyết trạng thái chưa rõ.
- Vẫn chưa biết consumer đã áp dụng đủ hay chưa nếu chưa đo ở consumer/sink.

Nếu audit chỉ nói “100 ID phân biệt” mà không so tập ID, chưa đủ: có thể một ID thừa bù một ID thiếu.

Khi xác nhận qua đối soát, lưu loại bằng chứng đó; không bịa một ack gốc chưa từng được producer nhận.

### Bảo vệ tác dụng ở đích

Với dữ liệu có delta hoặc thao tác tạo tác dụng, consumer có thể cần receipt theo event ID và cập nhật trong cùng transaction. Với file/table, cần commit protocol và danh sách artifact được công bố.

Chỉ dedup trên order ID có thể xóa các event version mới hợp lệ. Chỉ dedup trên broker offset không ngăn một nghiệp vụ được producer phát thành hai record khác offset.

Đối với Spark/dbt và lakehouse, giữ event ID, nguồn, schema và version nghiệp vụ cần thiết để đối soát. Một bảng tổng cuối có thể che mất bằng chứng producer đã phát trùng.

## 15. Shutdown và phục hồi producer

Một quy trình dừng có kiểm soát có thể gồm:

1. Ngừng nhận ý định mới hoặc bàn giao chúng sang nơi bền vững.
2. Chờ các publish đang in-flight trong thời hạn đã đặt.
3. Ghi lại những kết quả đã được xác nhận.
4. Giữ trạng thái chưa rõ cho các ý định còn pending.
5. Đóng client và giải phóng tài nguyên theo API.
6. Khi khởi động lại, phục hồi danh tính và claim các ý định cần tiếp tục.

Một lệnh flush/close chỉ có phạm vi mà API công bố. Nó không tự ghi RAM application vào outbox hoặc làm consumer xử lý xong.

Nếu tiến trình bị kill đột ngột, không có bước shutdown nào được bảo đảm sẽ chạy. Những event chỉ ở RAM có thể mất; ý định bền vững vẫn cần xử lý khoảng “broker đã nhận nhưng trạng thái cục bộ chưa cập nhật”.

Không sinh lại event ID mới khi replay ý định cũ. Đồng thời, không dùng lại một protocol/session identity trái API chỉ vì muốn broker tự chống trùng; cần cơ chế client hỗ trợ.

### Cursor hoặc batch đầu vào

Nếu tiến độ nguồn là cursor có thứ tự, không nhảy qua một ý định chưa được nhận trách nhiệm bền vững chỉ vì các ý định sau đã confirmed.

Nếu nguồn hỗ trợ ack độc lập từng message, cách cập nhật có thể khác. Xác định ranh giới tiến độ theo protocol nguồn, không áp một quy tắc max offset cho mọi hệ.

Batch công bố cũng cần danh tính ổn định và nội dung không đổi. Retry cùng batch có thể tạo thêm record vận chuyển, nên đối soát theo event ID và commit ở đích vẫn cần thiết.

## 16. Quan sát producer và phân loại cảnh báo

Các metric hữu ích:

- Tốc độ tạo event logic và tốc độ publish attempt.
- Số ý định READY, IN_FLIGHT, UNKNOWN, CONFIRMED, NEEDS_FIX.
- Tuổi ý định chưa hoàn tất lâu nhất.
- Ack latency và tỷ lệ lỗi theo loại, topic/routing và broker.
- Số retry nội bộ so với send mới ở ứng dụng nếu client cung cấp.
- Buffer/pending bytes, thời gian block, throttling và reconnect.
- Outbox backlog, disk/capacity và thời gian catch-up.
- Broker record trùng theo event ID và payload conflict ở audit/consumer.
- Thời gian từ ý định tới broker confirm, tách khỏi end-to-end tới sink.

Tên metric và đơn vị của client cụ thể cần được kiểm tra. Không dùng record retry rate để kết luận chính xác số business event trùng nếu chúng đếm khác đối tượng.

Một ack latency tăng có thể do replication, storage, network, batching hoặc tải. Tăng timeout có thể giảm số timeout giả nhưng không giải quyết nguyên nhân nghẽn.

### Cảnh báo phải dẫn tới hành động phù hợp

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| UNKNOWN tăng sau reconnect | Pending nào có thể đã được broker nhận, identity và audit |
| NEEDS_FIX tăng theo schema | Serializer, schema contract và dữ liệu nguồn |
| Buffer đầy, retry tăng | Broker/network/throttling, tốc độ admission, backlog bền |
| Confirm có nhưng không có hàng đích | Consumer, sink, routing/retention và phạm vi ack |
| Cùng event ID khác payload | Producer ownership, mapping/version hoặc dữ liệu bị sửa |
| Outbox không giảm sau hồi phục | Capacity thành công so với input và worker claim |
| Lag thấp nhưng output bị lặp | Sink idempotency và send mới ở ứng dụng |

Giữ event ID và metadata đủ để truy vết, nhưng không đổ toàn payload hoặc bí mật vào log chỉ vì một lần timeout. Nội dung nhạy cảm có thể được tham chiếu từ nơi lưu được phân quyền.

## 17. Diễn tập lỗi để xác nhận hợp đồng

Bộ thử nên gồm:

| Ca | Điều phải kiểm tra |
|---|---|
| Lỗi serialize trước gửi | Event không bị báo confirmed; lỗi có thể điều tra |
| Broker chưa nhận request | Ý định được giữ và retry đúng |
| Broker ghi nhưng ack mất | Không đánh đồng timeout với không tồn tại |
| Mất kết nối có nhiều publish pending | Correlation và tập cần phục hồi chính xác |
| Ack tới muộn sau timeout | Không gán nhầm event hoặc làm lùi trạng thái |
| Crash sau ack trước ghi outbox | Event ID giữ nguyên; downstream chống lặp phù hợp |
| Client retry nội bộ | Điều kiện idempotence/ordering thực sự có hiệu lực |
| Ứng dụng send mới cùng event | Phát hiện bản sao nghiệp vụ có thể xuất hiện |
| Cùng ID khác payload | Báo xung đột, không nuốt như duplicate |
| Hai publisher claim cùng ý định | Ownership và cơ chế phục hồi không tạo mất dữ liệu |
| Broker chậm lâu hơn buffer giữ được | Backpressure/admission và nơi lưu ý định bền |
| Route không tồn tại | Return/error được xử lý theo hợp đồng |
| Retry làm event cũ tới sau event mới | Không làm state nghiệp vụ lùi |

So sánh các nhánh thử độc lập. Đối chiếu tập ID, payload và kết quả đích ở cả hai chiều; không chỉ nhìn số message nhận được.

Đếm được một record cho mỗi ID trong một bài thử chưa chứng minh mọi crash/restart đều an toàn. Ghi rõ điểm lỗi, phiên bản client/broker, cấu hình và phạm vi mà kết quả hỗ trợ.

Mô hình Python ở phần 7 giúp hiểu nguyên nhân, còn bài thử tích hợp mới kiểm tra được giao thức broker, durable storage, topology và client thực tế.

## 18. Bài tập thực hành

### Bài 1 — Broker đã ghi nhưng producer timeout

Một producer gửi evt-201, broker ghi thành công, ack bị mất. Ứng dụng đánh dấu “không gửi được” và xóa payload.

Chỉ ra lỗi suy luận và những thông tin cần giữ. Nếu gửi lại mà không có chống lặp protocol, số record có thể thay đổi thế nào? Consumer commit có được suy ra từ broker ack không?

### Bài 2 — Ba trường hợp trong mô hình

Chạy hoặc đọc mô hình phần 7 theo ba nhánh độc lập. Nêu số broker record, số business event ID và lý do.

Nếu ứng dụng retry bằng event ID mới evt-999 nhưng payload nghiệp vụ còn lại giống cũ, downstream dựa trên event ID sẽ hiểu ra sao?

### Bài 3 — Acks và ISR

Trong mô hình ISR của phần 2, topic có replication factor 3, min ISR 2 và hiện cả ba replica đều ở ISR. Producer dùng acks=all.

Nêu vì sao không nên nói “chỉ cần hai replica xác nhận”. Khi ISR còn một replica, điều kiện an toàn đặt ra dẫn tới hành vi nào? Vì sao đây chưa phải exactly once tới warehouse?

### Bài 4 — Retry nhân tầng và buffer

Mỗi một trong ba tầng retry cho tối đa ba attempt toàn bộ tầng thấp hơn. Producer nhận 10.000 event/giây, payload 1 KiB, broker gián đoạn 60 giây và chỉ có 100 MiB buffer payload.

Tính số attempt thấp nhất tối đa theo mô hình lồng, lượng payload tích lũy và thời gian đầy buffer lý tưởng. Đề xuất điều gì phải xảy ra trước khi hết bộ nhớ.

### Bài 5 — Crash và callback đến muộn

Broker đã confirm evt-201, producer crash trước ghi trạng thái CONFIRMED. Sau restart, nó phát lại ý định. Trong một lần thử khác, callback lỗi của attempt cũ tới sau khi một attempt đã confirmed.

Thiết kế trạng thái/correlation cho hai ca. Vì sao đổi event ID hoặc cho mọi callback ghi đè trạng thái hiện tại đều có thể sai?

### Bài 6 — Confirm nhưng không có dữ liệu ở đích

Một publisher RabbitMQ chỉ đếm positive confirm. Một routing key không có queue phù hợp vẫn được broker xử lý; dashboard báo thành công nhưng consumer không có dữ liệu.

Nêu kiểm tra cần thêm và sự khác nhau giữa publisher confirm, routing và consumer acknowledgment. Nếu warehouse không có hàng, còn những tầng nào cần điều tra?

### Bài 7 — Đối soát 100 ý định

Có 100 event ID kỳ vọng, 98 confirmed, 2 UNKNOWN. Audit cho 101 record và xác nhận chính xác đủ 100 ID kỳ vọng, payload khớp, không có ID thừa.

Nêu những kết luận có thể và chưa thể đưa ra. Nếu audit chỉ cho số distinct ID bằng 100 mà không so tập, bằng chứng còn thiếu gì?

## 19. Gợi ý tự đối chiếu

### Bài 1

Timeout chỉ cho biết producer chưa quan sát được kết quả trong thời hạn, không chứng minh broker chưa ghi. Xóa payload làm mất đường phục hồi/đối soát.

Giữ event ID, payload/schema, source reference, attempt/correlation, kết quả lỗi và trạng thái chưa rõ. Gửi lại không được nhận diện có thể tạo thêm record cùng event ID. Broker ack không chứng minh consumer đã xử lý hoặc warehouse commit.

### Bài 2

Số record lần lượt là 2, 1 và 2; cả ba chỉ có một business event ID evt-201. Điểm khác là broker có nhận diện retry theo protocol và ứng dụng có tạo publish identity mới hay không.

Nếu đổi thành evt-999, dedup chỉ theo event ID coi nó là một event khác. Payload giống nhau chưa đủ để biết đó là bản sao hay một nghiệp vụ hợp lệ lặp nội dung. Vì vậy identity của cùng ý định phải giữ ổn định.

### Bài 3

Min ISR là điều kiện tối thiểu, không phải số cố định để ngừng chờ dù ISR còn lớn hơn. Với ISR có cả ba theo mô hình đang xét, acks=all dựa trên xác nhận của tập ISR đó.

Khi ISR không đủ min 2, write có thể bị từ chối theo cơ chế nguồn thay vì hạ ngầm điều kiện an toàn. Đây là bảo đảm publish/replication trong phạm vi broker; consumer, checkpoint và sink ngoài vẫn có khoảng lỗi/replay riêng.

### Bài 4

Có thể tới 27 attempt thấp nhất trong mô hình retry lồng, không có nghĩa chắc chắn 27 broker record.

Sau 60 giây có 600.000 event, payload khoảng 585,94 MiB. Buffer 100 MiB đầy lý tưởng sau 10,24 giây, chưa tính overhead.

Cần giới hạn admission/in-flight, backoff, giảm tốc upstream hoặc chuyển ý định sang nơi bền vững đủ capacity. Không chờ đến hết RAM rồi bỏ message đã nhận trách nhiệm mà vẫn báo thành công.

### Bài 5

Ý định giữ event ID và payload cũ, attempt mới có correlation riêng. Replay có thể tạo record mới, nên phía nhận cần cơ chế bảo vệ tác dụng theo hợp đồng.

Ack/error phải gắn đúng event/attempt/session. Không để callback cũ đổi CONFIRMED về UNKNOWN, không dùng sequence của session mới để nhận diện nhầm publish cũ. Cùng ID khác payload phải được báo xung đột.

### Bài 6

Cần kiểm tra routing và cơ chế return/mandatory phù hợp khi hợp đồng yêu cầu message tới queue. Positive confirm không tự chứng minh đã có consumer xử lý.

Publisher confirm bao phủ broker tiếp nhận publish; consumer acknowledgment bao phủ xử lý/nhận của consumer theo protocol; warehouse commit là mốc khác nữa. Điều tra topology, consumer, retention, mapping và sink, không kết luận producer ack sai chỉ từ việc chưa có hàng đích.

### Bài 7

Audit chứng minh broker có đủ những ID kỳ vọng trong phạm vi đã kiểm tra và có một lần xuất hiện record dư so với một bản cho mỗi ID. Hai UNKNOWN không phải bằng chứng hai event bị mất.

Có thể dùng bằng chứng audit để giải quyết trạng thái chưa rõ theo quy trình, nhưng không bịa ack gốc. Chưa biết consumer/sink đã áp dụng đủ hoặc không lặp tác dụng nếu chưa đo ở đó.

Nếu chỉ biết distinct count=100, còn có khả năng một ID thừa bù một ID thiếu hoặc cùng ID khác payload. Cần so tập ID hai chiều và nội dung theo từng identity.
