# Data Streams Monitoring và quan sát ứng dụng hướng sự kiện

Trong ứng dụng hướng sự kiện, API có thể trả lời rất nhanh trong khi công việc vẫn nằm trong queue nhiều phút. Broker còn sống không có nghĩa dữ liệu đã tới consumer; consumer đang đọc cũng không có nghĩa tác động nghiệp vụ đã hoàn tất. Để vận hành dựa trên dữ liệu, cần theo dõi cả đường đi của event lẫn các mốc xử lý mà người dùng thực sự quan tâm.

Datadog Data Streams Monitoring (DSM) giúp quan sát pipeline qua producer, queue/topic và consumer, từ đó tìm nơi tăng latency, backlog hoặc thay đổi throughput. Bài này giải thích mô hình dữ liệu, giới hạn diễn giải và cách kiểm chứng một pipeline Kafka lab có instrumentation ở hai đầu.

## 1. Bắt đầu từ câu hỏi về công việc

Giả sử hệ thống nhận đơn rồi xử lý bất đồng bộ:

```mermaid
flowchart LR
    A[orders-api] -->|order.created| Q[Topic orders-lab]
    Q --> B[fulfillment-worker]
    B -->|result event| R[Topic results-lab]
    R --> C[notification-worker]
```

Những câu hỏi vận hành khác nhau cần bằng chứng khác nhau:

| Câu hỏi | Tín hiệu phù hợp |
|---|---|
| Event đang đi qua những service và topic nào? | Topology/checkpoints của pipeline |
| Mất bao lâu từ producer tới consumer? | Latency có mốc đầu/cuối rõ ràng |
| Consumer có đang theo kịp lượng vào? | Throughput, lag/backlog và tài nguyên |
| Vì sao worker xử lý chậm? | Traces, logs, profiling hoặc dependency metrics |
| Đơn hàng đã hoàn tất đúng một lần chưa? | Trạng thái nghiệp vụ, idempotency và bằng chứng xử lý |

DSM bổ sung góc nhìn pipeline, không thay hệ thống lưu kết quả nghiệp vụ. Một edge có dữ liệu cho biết đã quan sát một phần luồng theo instrumentation; nó không phải cam kết every event đã xử lý thành công hoặc dữ liệu payload đúng.

Mục tiêu observability nên viết rõ: “theo dõi dữ liệu từ orders-api đến điểm nhận ở fulfillment-worker” hoặc “đo tới lúc kết quả xử lý đã được phát sang results-lab”. Hai mục tiêu dùng mốc kết thúc khác nhau.

## 2. DSM bổ sung cho broker metrics và APM

| Nguồn dữ liệu | Góc nhìn | Giới hạn cần nhớ |
|---|---|---|
| Broker/queue integration | Tài nguyên, queue/topic và trạng thái nền tảng | Chưa chắc biết service nào tạo toàn bộ đường đi |
| DSM | Quan hệ producer–queue–consumer và dữ liệu đường truyền event | Phụ thuộc checkpoints, context và tổ hợp hỗ trợ |
| APM | Thao tác ứng dụng trong những lần thực thi được instrument | Không thay metric backlog tổng thể |
| Logs | Mốc và lỗi cụ thể do ứng dụng phát | Cần đúng schema, phạm vi và thời gian tìm |
| Custom business metric | Kết quả như đơn hoàn tất, thất bại cuối cùng | Cần định nghĩa đơn vị và cơ chế đếm đáng tin cậy |

Datadog DSM cung cấp topology và khả năng theo dõi latency qua pipeline, đồng thời hỗ trợ đi sang tín hiệu ứng dụng/hạ tầng liên quan. Các ngôn ngữ, thư viện và công nghệ được hỗ trợ cần đối chiếu trong ma trận setup. [Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

Có Kafka broker metrics trong Datadog chưa chứng minh DSM đã instrument producer/consumer. Có trace cho thao tác gửi message cũng chưa chứng minh context DSM đã đi qua mọi adapter giữa các chặng.

DSM còn khác pipeline xử lý telemetry: ở đây đối tượng đang quan sát là event của ứng dụng và luồng công việc qua queue/stream, không phải mọi bước ingest logs hoặc metrics vào Datadog.

## 3. Context đi cùng event để nối các checkpoint

Có thể hình dung đường tối thiểu như sau:

```text
Producer tạo/phát event
  -> produce checkpoint và metadata context
  -> queue/topic giữ message cùng metadata phù hợp
  -> consumer nhận event và extract context
  -> consume checkpoint
  -> xử lý rồi có thể produce event tiếp theo
```

Ở đường được hỗ trợ tự động, SDK ghi nhận và truyền thông tin cần thiết qua integration của message client. Với đường không có auto-instrumentation phù hợp, cần thiết kế manual checkpoints và carrier tương ứng. [DSM manual instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

Metadata cần theo đúng message qua những bước trung gian. Một adapter chỉ lấy body rồi dựng message mới có thể bỏ context, làm pipeline thành các đoạn rời dù business payload vẫn đúng.

Không tự dùng event ID thay context DSM. Business ID phục vụ đối soát công việc; metadata của công cụ phục vụ liên kết đường quan sát. Hai loại ID có vòng đời và cách diễn giải khác nhau.

Với fan-out, một event tạo nhiều nhánh. Với fan-in, một thao tác có thể chịu ảnh hưởng từ nhiều event. Không ép mọi quan hệ thành một chuỗi tuyến tính nếu mô hình xử lý thực tế không như vậy. Khi thêm concurrency hoặc batch, kiểm tra cách context được duy trì cho từng đơn vị xử lý.

## 4. Định nghĩa latency trước khi đọc số

Cùng metric latency có thể mang ý nghĩa khác theo tags và mốc đo. Các loại pathway được DSM phân biệt gồm:

| Loại | Ý nghĩa khái quát |
|---|---|
| `full` | Từ nguồn dữ liệu được theo dõi tới một điểm phía sau |
| `edge` | Từ produce của upstream tới consume của downstream |
| `partial_edge` | Một phần quan hệ khi thiếu producer hoặc consumer được instrument |
| `internal` | Từ consume tới thao tác produce tiếp theo trong service |

Chọn đúng `start`, `end`, `pathway_type` và scope khi truy vấn. `full` bắt đầu tại nguồn của pathway, không có nghĩa tùy chọn một service giữa đường rồi coi nó là nguồn mới. [DSM metrics and tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Xét timeline giả định, đơn vị ms từ khi event được phát:

```text
0      orders-api produce order.created
1200   fulfillment-worker consume
1700   fulfillment-worker produce result
1900   notification-worker consume result
2100   thông báo nghiệp vụ hoàn tất
```

Trong ví dụ này:

- Edge đầu tới fulfillment-worker khoảng 1.200 ms.
- Khoảng consume → produce trong fulfillment-worker khoảng 500 ms.
- Tới điểm nhận ở notification-worker khoảng 1.900 ms từ nguồn.
- Hoàn tất thông báo ở mốc 2.100 ms là một mốc nghiệp vụ khác.

Không gọi metric tới mốc consume là “thời gian hoàn tất đơn hàng” nếu chưa đo phần xử lý sau consume. Consumer chỉ đọc message rồi còn chờ API bên ngoài có thể làm người dùng chờ lâu dù edge latency thấp.

Các percentile ở những chặng khác nhau cũng không được cộng tùy ý: p95 của edge A và p95 của edge B có thể thuộc những event khác nhau. Dùng pathway phù hợp để đánh giá độ trễ toàn đoạn và giữ distribution đúng scope.

## 5. Throughput, lag và payload size trả lời câu hỏi riêng

| Tín hiệu | Câu hỏi | Sai lầm cần tránh |
|---|---|---|
| Throughput theo message | Có bao nhiêu thao tác produce/consume? | Đồng nhất với số công việc nghiệp vụ duy nhất |
| Throughput theo bytes | Dữ liệu truyền lớn tới mức nào? | Coi volume lớn chắc chắn là lỗi |
| Lag/backlog | Consumer đang ở sau dữ liệu nguồn ra sao? | Coi offset lag bằng thời gian hoàn tất nghiệp vụ |
| Latency | Dữ liệu mất bao lâu giữa các mốc theo dõi? | Không xem mốc đầu/cuối |
| Payload size | Kích thước message thay đổi thế nào? | Coi đây là nội dung payload đã được xem |
| Lỗi/retry/DLQ | Có công việc cần xử lý lại hoặc đã rời đường chính không? | Dùng mỗi lỗi invocation để đếm record thất bại |

Trong Kafka, nhiều consumer groups có thể đọc cùng topic độc lập. Lag phải được hiểu theo group và partition, không chỉ theo tên topic. Một group theo kịp không chứng minh group khác cũng theo kịp.

Ví dụ tổng hợp: producer phát 120 events/s, consumer xử lý bền vững 100 events/s. Nếu các điều kiện giữ nguyên, tồn đọng có xu hướng tăng khoảng 20 events/s. Sau 60 giây là khoảng 1.200 events thêm, trước khi xét retry, filtering, batching hoặc thay đổi capacity.

Khi input dừng, latency của các event còn trong backlog vẫn có thể cao dù throughput đầu vào bằng 0. Nếu consumer đã ngừng hoàn toàn, không có mẫu latency mới cũng không có nghĩa pipeline khỏe. Xem lag/backlog, nhịp hoạt động và outcome cùng nhau.

## 6. Chọn tổ hợp triển khai có thể kiểm chứng

DSM instrument message clients; hỗ trợ phụ thuộc ngôn ngữ, thư viện, Agent và công nghệ. Với Python/Kafka, `confluent-kafka` là một đường hỗ trợ được liệt kê; cần chọn phiên bản SDK và client tương thích, cố định trong môi trường lab. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Không tự suy ra một thư viện có APM integration thì cũng có DSM auto-instrumentation. Không mặc định upstream OpenTelemetry SDK cung cấp DSM giống Datadog SDK; đối chiếu đường instrumentation được sản phẩm hỗ trợ trước khi chọn kiến trúc.

Bản ghi preflight có thể gồm:

```text
Datadog site và khả năng sử dụng DSM:
Runtime / SDK / message client:
Agent version và đường gửi dữ liệu:
Broker/queue technology và cách hosting:
Producer / consumer services:
Topics/queues và consumer groups:
Adapter, batch, concurrency và retry:
Mốc nghiệp vụ cần quan sát:
```

Giữ phạm vi nhỏ ở lần thử đầu: một producer, một topic, một consumer, xử lý tuần tự. Sau khi kiểm chứng mới mở rộng nhiều nhánh hoặc worker song song.

## 7. Chuẩn bị Kafka lab và bật DSM ở ứng dụng

Lab dùng một topic riêng, ban đầu rỗng, chẳng hạn `dsm-orders-lab`, và consumer group riêng `dsm-lab-worker`. Dùng Kafka lab đã được cấu hình; không nối ví dụ vào topic production hoặc thay offsets của group phục vụ nghiệp vụ thật.

Chuẩn bị các điều kiện:

1. Producer và consumer tới được bootstrap servers cùng advertised endpoints của Kafka.
2. Credentials/ACL chỉ phục vụ phạm vi topic/group lab cần dùng.
3. Agent và đường gửi DSM telemetry hoạt động.
4. Dependencies Python gồm `ddtrace` và `confluent-kafka` được pin tương thích.
5. Đồng hồ các máy đúng và quy tắc đặt service/environment nhất quán.

Ở cả producer và consumer, cấp cấu hình trước khi khởi động process:

```text
DD_DATA_STREAMS_ENABLED=true
DD_ENV=lab
DD_VERSION=1.0
LAB_KAFKA_TOPIC=dsm-orders-lab
LAB_KAFKA_CLIENT_CONFIG=<JSON_KAFKA_CLIENT_CONFIG_DO_MOI_TRUONG_LAB_CAP>
```

Producer dùng `DD_SERVICE=dsm-order-producer`. Consumer dùng `DD_SERVICE=dsm-order-worker` và `LAB_KAFKA_GROUP=dsm-lab-worker`. Hai service giữ danh tính riêng để đọc được quan hệ producer–consumer.

Python DSM dùng auto-instrumentation để inject/extract metadata; Kafka dùng message headers để truyền context. Đối chiếu yêu cầu message format và thư viện của đường đang dùng. [Setup DSM for Python](https://docs.datadoghq.com/data_streams/setup/language/python/).

`LAB_KAFKA_CLIENT_CONFIG` là cấu hình client được cấp an toàn cho lab, có thể gồm bootstrap servers cùng TLS/SASL cần thiết. Hai script đọc nó nhưng không in giá trị. Đây là ký hiệu thiết kế cấp cấu hình, không phải lời khuyên lưu credentials trong repository.

Không chỉ đặt `DD_DATA_STREAMS_ENABLED` trên broker hoặc Agent rồi mặc định các process ứng dụng đã nhận được. Kiểm tra cấu hình hiệu lực của cả hai phía và khởi tạo instrumentation trước khi message client được dùng.

## 8. Producer gửi một đợt event có giới hạn

Ví dụ tạo 30 messages tổng hợp. `event_id` giúp đối soát lab, còn DSM context do instrumentation của client xử lý.

```python
# producer_lab.py
import json
import os
import time
import uuid

from confluent_kafka import Producer


def main():
    config = json.loads(os.environ["LAB_KAFKA_CLIENT_CONFIG"])
    producer = Producer(config)
    topic = os.environ["LAB_KAFKA_TOPIC"]
    run_id = str(uuid.uuid4())
    state = {"delivered": 0, "failed": False}

    def on_delivery(error, message):
        if error is not None:
            state["failed"] = True
            return
        state["delivered"] += 1
        print(json.dumps({
            "stage": "broker_delivery_confirmed",
            "run_id": run_id,
            "topic": message.topic(),
            "partition": message.partition(),
            "offset": message.offset(),
        }))

    for sequence in range(30):
        event = {
            "event_type": "order.created.lab",
            "event_id": str(uuid.uuid4()),
            "run_id": run_id,
            "sequence": sequence,
        }
        producer.produce(
            topic,
            key=str(sequence),
            value=json.dumps(event).encode("utf-8"),
            on_delivery=on_delivery,
        )
        producer.poll(0)
        time.sleep(0.05)

    remaining = producer.flush(10)
    if remaining or state["failed"] or state["delivered"] != 30:
        raise RuntimeError("lab_delivery_not_fully_confirmed")

    print(json.dumps({
        "stage": "producer_lab_completed",
        "run_id": run_id,
        "delivered": state["delivered"],
    }))


if __name__ == "__main__":
    main()
```

`produce` có thể đưa message vào hàng đợi nội bộ của client; callback và `flush` giúp kiểm tra kết quả delivery theo cơ chế producer được cấu hình. Nó chưa chứng minh consumer xử lý thành công. [Confluent Python Producer API](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html#producer).

Khởi động bằng đường auto-instrumentation đã chọn:

```sh
ddtrace-run python producer_lab.py
```

Chỉ chạy sau khi topic/configuration lab đã sẵn sàng. Với topic cũ có dữ liệu, lập một kế hoạch offset/group rõ ràng thay vì coi 30 event đầu consumer đọc chắc chắn là đợt vừa gửi.

## 9. Consumer xử lý tuần tự và ghi mốc hoàn tất riêng

Consumer sau dùng group lab, tắt auto commit và commit sau xử lý tổng hợp. Thời gian xử lý có thể tăng bằng cấu hình lab để tạo tồn đọng nhỏ.

```python
# consumer_lab.py
import json
import os
import time

from confluent_kafka import Consumer


def main():
    config = json.loads(os.environ["LAB_KAFKA_CLIENT_CONFIG"])
    config.update({
        "group.id": os.environ["LAB_KAFKA_GROUP"],
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "enable.auto.offset.store": False,
    })
    consumer = Consumer(config)
    consumer.subscribe([os.environ["LAB_KAFKA_TOPIC"]])
    delay = min(1.0, max(0.0, float(os.getenv("LAB_PROCESS_DELAY", "0"))))
    deadline = time.monotonic() + 90
    processed = 0

    try:
        while processed < 30 and time.monotonic() < deadline:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                raise RuntimeError("lab_consumer_poll_error")

            event = json.loads(message.value().decode("utf-8"))
            print(json.dumps({
                "stage": "processing_started",
                "event_id": event["event_id"],
                "run_id": event["run_id"],
                "partition": message.partition(),
                "offset": message.offset(),
            }))

            time.sleep(delay)
            # Không gọi thanh toán, gửi thư hoặc ghi dữ liệu thật.
            print(json.dumps({
                "stage": "processing_completed",
                "event_id": event["event_id"],
                "run_id": event["run_id"],
            }))
            consumer.commit(message=message, asynchronous=False)
            processed += 1
    finally:
        consumer.close()

    if processed != 30:
        raise RuntimeError("lab_consumer_incomplete")


if __name__ == "__main__":
    main()
```

Chạy consumer trong process/terminal riêng với service identity của worker:

```sh
ddtrace-run python consumer_lab.py
```

`auto.offset.reset=earliest` chỉ áp dụng khi group chưa có offset hợp lệ theo điều kiện của client; nó không tự tua lại mọi group đã chạy trước. Quy trình commit phải được hiểu riêng với xử lý nghiệp vụ và delivery lặp. [Confluent Python Consumer API](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html#consumer).

Code chỉ phục vụ lab tuần tự. Nó chưa triển khai idempotency, dead-letter routing hoặc bảo đảm side effects và offset commit là một giao dịch nguyên tử. Không dùng một log completed hay commit offset như lời cam kết exactly-once cho hệ thống thực tế.

### Chạy baseline và đợt xử lý chậm

Với topic lab ban đầu rỗng, khởi động consumer rồi producer. Xác nhận cả producer delivery và 30 mốc consumer completed theo run ID. Sau đó chạy đợt khác, giữ group/topic đã hiểu offsets, đặt `LAB_PROCESS_DELAY=0.4` cho process consumer mới rồi gửi thêm 30 event.

Producer phát nhanh hơn khả năng xử lý tuần tự 0,4 giây/event nên backlog ngắn có thể hình thành. Đây là tải nhỏ có giới hạn, không phải bài kiểm thử sức chịu tải của Kafka.

Quan sát một điểm quan trọng: delay xảy ra sau consume. Edge latency của message vừa được nhận không tự bao gồm phần sleep sau đó. Nhưng các message tới sau có thể phải đợi lâu hơn trước lần poll tiếp theo, nên latency tới consume và lag có thể tăng dần.

## 10. Đọc topology và metric của đợt thử

Trong DSM, chọn environment `lab` và cửa sổ thời gian của đợt chạy. Tìm producer, topic và consumer theo tên thực tế. Không bắt đầu bằng một filter topic/service chưa có dữ liệu mà chưa xác nhận giá trị đã xuất hiện.

Kiểm tra:

| Bằng chứng | Kỳ vọng lab |
|---|---|
| Producer service | Có activity phát tới topic lab |
| Topic/queue node | Danh tính khớp cấu hình và cluster thực tế |
| Consumer service | Có activity nhận từ đúng topic/group |
| Edge/pathway | Phản ánh đoạn được instrument, không tự kéo dài tới kết quả nghiệp vụ |
| Throughput | Có đợt vào và ra phù hợp thời gian thử |
| Logs | Run ID/event ID cho thấy xử lý tổng hợp hoàn tất |

Nếu topic có nhiều cluster cùng tên, xác định cluster endpoint và metadata liên quan. Nếu consumer group cũ còn worker khác, messages có thể được phân phối sang instance khác; hãy kiểm soát group lab thay vì coi đó là mất message.

Tìm pathway latency phù hợp mốc producer → consumer. Khi xem metric `data_streams.latency`, luôn giữ loại pathway và hai điểm đúng trong filter; không trộn nhiều đoạn có ý nghĩa khác nhau vào một đường trung bình.

Nếu cần đo thời gian tới hoàn tất nghiệp vụ trong lab này, dùng mốc ứng dụng đã thiết kế riêng. Log completed giúp kiểm chứng thứ tự và kết quả tổng hợp; muốn định lượng end-to-end đáng tin cậy cần thêm định nghĩa clock, mốc nguồn, retry và cách tập hợp kết quả. Không chỉ đổi tên chart DSM thành “order completed latency”.

## 11. Chẩn đoán pathway thiếu hoặc bị tách

Khi chỉ thấy một đầu, phân biệt lỗi nghiệp vụ với khoảng trống telemetry:

| Hiện tượng | Khả năng cần kiểm tra | Probe tiếp theo |
|---|---|---|
| Không thấy producer | DSM flag hoặc instrumentation chưa hiệu lực | Process config, driver và kết quả delivery |
| Producer có, consumer thiếu | Consumer chưa chạy, sai group/topic hoặc thiếu telemetry | Logs poll, assignment, SDK và đường gửi |
| Hai service có nhưng pathway rời | Context không qua adapter hoặc thiếu checkpoint | Carrier/header và các bước chuyển đổi message |
| Topic có tên khác dự kiến | Alias, cluster khác hoặc cấu hình thực tế khác | Endpoint, cluster và giá trị topic thực tế |
| Latency có vẻ rất thấp | Sai mốc, thiếu đoạn hoặc chỉ thấy events mới | Pathway type, origin/end và coverage |
| Lag cao nhưng worker không bận | Poll/assignment, group hoặc lỗi upstream | Broker/group evidence và logs |
| Không có latency mới | Không có events được quan sát hoặc collector lỗi | Throughput, backlog và positive control |

Bắt đầu từ bằng chứng delivery/consume của event lab. Nếu producer chưa xác nhận gửi, chưa cần sửa metadata DSM. Nếu consumer đã log hoàn tất nhưng topology thiếu, kiểm tra instrumentation và đường gửi dữ liệu riêng.

Không tự tạo manual checkpoints chồng lên integration tự động chỉ để làm map xuất hiện. Đếm trùng hoặc đặt checkpoint sai vị trí có thể làm metric khó hiểu hơn. Xác định đoạn nào chưa được hỗ trợ rồi mới dùng API và hướng dẫn manual đúng runtime.

Với middleware tùy biến, kiểm tra context có được chuyển khi message được serialize lại, đổi queue hoặc gom batch không. Không chép context của record đầu cho toàn bộ batch nhiều nguồn. Nếu chưa biểu diễn được quan hệ đầy đủ, ghi nhận đoạn ước lượng hoặc coverage chưa đạt.

## 12. Những giới hạn quan trọng ở pipeline thực tế

### Xử lý nhiều luồng và batch

Một service có thể poll nhiều messages rồi đẩy vào thread pool. Nếu context của message không đi đúng task, produce tiếp theo có thể bị gán sai nguồn. Datadog ghi nhận các pathway nhiều luồng có thể cần manual instrumentation để latency chính xác; một số view sẽ thể hiện độ trễ xấp xỉ. [DSM latency troubleshooting](https://docs.datadoghq.com/data_streams/#troubleshooting).

Bắt đầu bằng xử lý tuần tự trong lab giúp tạo baseline. Khi đưa lại concurrency, kiểm chứng context và throughput theo partition/group, không chỉ xem tổng toàn service. Một partition nóng có thể tồn đọng dù trung bình CPU và throughput toàn nhóm trông ổn.

### Fan-out, fan-in và chuyển đổi event

Một input có thể tạo hai output cho hai nhánh, hoặc nhiều input hợp thành một output. Vì vậy input throughput không luôn bằng output throughput. Chênh lệch còn có thể do filtering hợp lệ, batching, lỗi hoặc retry.

Ghi cardinality nghiệp vụ mong đợi: “mỗi order tạo một fulfillment event và một audit event” khác với “mỗi input phải tạo một output”. DSM hỗ trợ tìm nơi luồng thay đổi, còn kiểm tra tính đầy đủ/đúng đắn của nghiệp vụ cần luật và dữ liệu ứng dụng.

### Retry, replay và dead-letter

Một message bị nhận lại có thể làm tăng số thao tác quan sát mà số công việc duy nhất không tăng. Replay có thể mang dữ liệu cũ đi qua pathway mới trong thời gian hiện tại. Hãy ghi cả mục đích replay, nguồn và cách phân biệt lần thử.

Queue chính giảm backlog vì messages chuyển sang DLQ không có nghĩa hệ thống đã hoàn tất công việc. Đọc lượng tồn và lỗi của đường xử lý thất bại cùng với kết quả nghiệp vụ. Trước khi replay, sửa nguyên nhân và xác định side effects/idempotency.

### Công nghệ khác có carrier và giới hạn khác

Không chuyển nguyên giả định Kafka headers sang mọi công nghệ. Ví dụ SQS DSM sử dụng message attribute và cần chừa dung lượng thuộc tính theo giới hạn dịch vụ. [DSM for Amazon SQS](https://docs.datadoghq.com/data_streams/setup/technologies/sqs/).

Một số đường có cách xấp xỉ hoặc yêu cầu riêng khi thiếu nơi truyền context. Lập ma trận theo technology, thư viện và phiên bản ở từng chặng; thấy một node trên topology chưa chứng minh toàn pathway có cùng mức chính xác.

### Lag không đồng nghĩa thời gian hoàn tất nghiệp vụ

Offset/consumer lag gắn với những vị trí mà nguồn metric theo dõi. Client có thể prefetch hoặc ứng dụng có buffer; chính sách commit cũng ảnh hưởng cách đọc từng loại lag. Kiểm tra metric cụ thể và điểm xử lý mà nó đại diện.

Tương tự, `data_streams.payload_size` mô tả distribution kích thước bytes của messages được quan sát. Muốn suy ra volume hoặc throughput, dùng đúng phép tổng hợp và đơn vị của dữ liệu đang có; không đặt tên một distribution size thành rate mà chưa có phép tính phù hợp.

## 13. Từ một đường chậm tới nguyên nhân có thể sửa

Xét một pipeline giả định:

```text
order-api -> orders-topic -> worker -> results-topic -> notifier
```

Người dùng báo nhận kết quả chậm. Đừng tăng tất cả consumer replicas ngay từ đầu. Kiểm tra theo chuỗi:

1. Chậm tới checkpoint nào: worker consume, worker produce hay notifier consume?
2. Throughput đầu vào có tăng hoặc payload lớn hơn không?
3. Lag tập trung ở topic/group/partition nào?
4. Worker có lỗi, retry, CPU/memory hoặc dependency bất thường không?
5. Broker/queue integration có giới hạn nền tảng liên quan không?
6. Tính năng quan sát có bỏ lỡ adapter hoặc xử lý nhiều luồng không?

Các kiểu bằng chứng dẫn tới hành động khác nhau:

| Bằng chứng | Giả thuyết | Hành động cần đánh giá |
|---|---|---|
| Input tăng, worker xử lý ổn nhưng không theo kịp | Thiếu capacity cho mức tải mới | Scale trong giới hạn partition và dependency |
| Internal segment tăng cùng HTTP call chậm | Dependency sau consumer gây nghẽn | Điều tra API bên ngoài và retry budget |
| Một partition lag cao, phần khác ổn | Key skew hoặc hot partition | Phân bố key và khả năng song song |
| Consume vẫn đều, completed logs thiếu | Lỗi xử lý sau checkpoint | Code/error handling và kết quả nghiệp vụ |
| Backlog giảm, DLQ tăng | Đang đẩy lỗi khỏi đường chính | Lỗi payload/logic và kế hoạch xử lý DLQ |

Kafka broker/consumer integration hoặc managed-service integration bổ sung sức khỏe nền tảng; khả năng lag và các metric khác cần được kiểm tra theo đường thu thực tế. DSM app instrumentation không thay mọi integration của broker. [Kafka deployment integrations](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/#supported-kafka-deployments).

Sau thay đổi, xác nhận dữ liệu đang tiếp tục hoàn tất, latency về baseline và backlog được xử lý đúng. Throughput về 0 có thể làm một chart nhìn yên, nhưng không phải tiêu chí phục hồi nếu hệ thống ngừng tiêu thụ.

## 14. Cảnh báo, quyền dữ liệu và chi phí

Chọn mốc đầu/cuối trước khi đặt ngưỡng pathway latency. Nếu mục tiêu là thời gian từ lúc nhận yêu cầu đến khi dữ liệu sẵn sàng cho người dùng, một DSM checkpoint tới consume có thể chỉ bao một phần mục tiêu. Bổ sung metric kết quả nghiệp vụ cho phần còn lại.

Một bộ cảnh báo có ích có thể bao gồm:

- Latency của pathway quan trọng vượt baseline đủ lâu.
- Lag/backlog tăng bền vững trong group/queue cần theo dõi.
- Consumer không hoạt động trong khi vẫn có input hoặc backlog.
- Lỗi cuối cùng hoặc DLQ tăng cần người xử lý.

Dùng templates và metric hiện có làm điểm xuất phát, rồi chỉnh scope, cửa sổ, missing-data behavior và lượng traffic tối thiểu cho pipeline. Một threshold cho mọi topic có thể tạo nhiều cảnh báo không có hành động rõ ràng.

Giữ tags có tập giá trị hữu hạn như `env`, `service`, technology, topic/group được quản lý. Event ID, run ID, customer ID và payload đầy đủ phù hợp hơn với dữ liệu điều tra có chọn lọc; không đưa chúng thành service name hoặc metric dimensions tăng vô hạn.

Không cần bật tính năng xem/capture message body chỉ để quan sát topology, kích thước và độ trễ. Kiểm tra các tính năng thu payload riêng nếu được sử dụng, cùng quyền xem và vòng đời dữ liệu. Tên topic, group hoặc metadata cũng không nên chứa secret hay thông tin khách hàng.

Context observability làm thay đổi metadata vận chuyển; xem giới hạn kích thước, schema và adapter cần bảo toàn nó. Đo overhead và telemetry volume khi mở rộng từ lab sang pipeline lớn. Thay đổi sampling/collection tạm thời cần được ghi lại và khôi phục theo mục tiêu vận hành.

## 15. Hoàn thành bài thực hành bằng một hợp đồng quan sát

Với lab Kafka, lưu cả cấu hình và bằng chứng:

```text
Môi trường / Datadog site:
Runtime / SDK / client / Agent versions:
Producer và consumer service identities:
Cluster endpoint, topic và group lab:
Số event phát và delivery đã xác nhận:
Số event completed theo run ID:
Mốc produce/consume/complete được định nghĩa:
Pathway type, start và end đang xem:
Throughput, lag và latency đã quan sát:
Khác biệt baseline với worker delay:
Những phần chưa có metric hoặc đang xấp xỉ:
Tín hiệu logs/traces/broker dùng để đối chiếu:
Cấu hình tạm thời và tài nguyên cần dọn:
```

Kết thúc bằng việc dừng đúng process lab, kiểm tra offsets/backlog theo phạm vi thử và gỡ tài nguyên do bạn sở hữu khi không dùng nữa. Không xóa topic hoặc reset group dùng chung để làm dashboard trở về 0.

Bạn đạt mục tiêu khi đọc được đường producer–queue–consumer, giải thích đúng latency giữa các checkpoint và dùng lag/throughput để chọn chặng điều tra tiếp. Kết quả nghiệp vụ, retry và thời điểm hoàn tất vẫn có bằng chứng riêng; nhờ đó một pipeline trông “đang chạy” không bị nhầm với một hệ thống đã giao công việc đúng hạn cho người dùng.