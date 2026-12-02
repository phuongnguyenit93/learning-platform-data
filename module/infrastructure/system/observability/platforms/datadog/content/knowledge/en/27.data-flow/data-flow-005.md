# Đọc topology, pathway, throughput và payload size

Một pipeline có thể tiếp nhận nhiều message nhưng một nhánh xử lý đang ngừng phát dữ liệu. Một pipeline khác giữ nguyên số message nhưng lượng byte tăng vì payload lớn hơn. Nếu chỉ nhìn bản đồ hoặc một con số throughput, người vận hành dễ bỏ sót nơi dữ liệu đổi hướng, bị giữ lại hoặc làm tăng áp lực lên broker và consumer.

Bài học thuộc chương **Luồng dữ liệu**, sử dụng Datadog Data Streams Monitoring (DSM) để đọc topology, chọn pathway, phân tích throughput và payload size. Trọng tâm là ý nghĩa số liệu và phạm vi phép đo. Các service, topic, đường đi và con số trong bài là ví dụ tự dựng; không phải dữ liệu đã thu từ hệ thống thật.

## 1. Bốn khái niệm cần đọc cùng nhau

| Khái niệm | Câu hỏi trả lời | Điều không tự khẳng định |
| --- | --- | --- |
| Topology | Các thành phần và quan hệ dữ liệu nào được quan sát? | Đây là toàn bộ kiến trúc hoặc mọi event |
| Pathway | Dữ liệu được theo dõi đi theo chuỗi nào trong phạm vi chọn? | Mỗi đường hiển thị là một event duy nhất |
| Throughput | Có bao nhiêu hoạt động/message hoặc byte qua ranh giới trong thời gian? | Nghiệp vụ đã thành công tương ứng từng message |
| Payload size | Kích thước message được đo phân bố ra sao? | Đây là toàn bộ byte trên đường mạng hay hóa đơn |

DSM cung cấp topology để quan sát producer/consumer và queue dependencies, cùng các góc nhìn về sức khỏe luồng dữ liệu. Bắt đầu bằng environment, thời gian và pipeline cần điều tra, thay vì đọc bản đồ toàn hệ thống rồi chọn cạnh lớn nhất. [Datadog: Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

Một thao tác trong hệ thống có thể tạo nhiều message; một message có thể được nhiều nhánh xử lý. Vì vậy cần giữ riêng **event nghiệp vụ**, **lần gửi/nhận** và **quan sát telemetry** khi tính toán.

## 2. Xác nhận phạm vi instrumentation

Trước khi kết luận từ topology, kiểm tra tổ hợp ngôn ngữ, client library, transport, tracer và Agent được hỗ trợ. Có broker metrics không đồng nghĩa producer/consumer đã có DSM checkpoint và propagation.

Ghi hồ sơ ngắn:

```text
Environment và thời gian:
Producer/consumer đã instrument:
Broker, cluster, topic/queue và subscription/consumer group:
Bridge/connector hoặc đoạn HTTP/gRPC ở giữa nếu có:
Tính năng/metric đã được xác nhận:
Phần chưa có instrumentation hoặc chưa được hỗ trợ:
```

Context DSM cần đi cùng message để nối các điểm theo dõi. Với manual instrumentation, produce/consume checkpoints có vai trò riêng và cần đặt đúng ranh giới. Không ghi checkpoint lặp nếu integration đã tự làm. [Datadog: Manual DSM instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

Một node vắng mặt có thể do không có traffic trong cửa sổ, thiếu thu thập, scope filter hoặc đặc tính hỗ trợ. Nó chưa chứng minh service đã bị xóa. Một edge xuất hiện cũng chưa xác nhận mọi message trên edge ấy được xử lý đúng.

## 3. Dùng một pipeline giả định làm bản đồ tư duy

```mermaid
flowchart LR
    A[orders-api] --> Q1[orders.created]
    Q1 --> B[enricher]
    B --> Q2[orders.enriched]
    Q2 --> C[billing-worker]
    Q2 --> D[analytics-worker]
    B --> QR[orders.retry nếu có]
    QR --> B
```

Trong ví dụ, orders-api phát dữ liệu vào topic đầu. Enricher xử lý và phát sang topic tiếp; billing và analytics là hai nhánh có mục đích khác nhau. Retry là một đường cần có hợp đồng riêng, không phải mọi lỗi đều chắc chắn đi qua nó.

Bản đồ quan sát có thể gom nhiều replica của cùng service thành một node. Cạnh đại diện dữ liệu được thu theo phạm vi, không phải đường vật lý qua switch, số partition hay bản mô tả schema.

Khi dùng map thật, xác nhận node đang đại diện service, queue, connector hay nhóm khác. Nếu tên topic trùng ở hai cluster, giữ cluster/region/account context để tránh nối sai hai pipeline độc lập.

## 4. Đọc topology từ ranh giới vào tới kết quả cần kiểm tra

Xác định đầu vào mà nghiệp vụ quan tâm rồi theo từng quan hệ downstream. Ghi điểm nào tạo dữ liệu mới, lọc, biến đổi, gom hoặc chia nhánh. Dùng cấu trúc đó để biết throughput nào kỳ vọng bằng nhau và chỗ nào không nên bằng nhau.

Một bảng mô tả hợp đồng giả định:

| Bước | Hành vi dự kiến | Hệ quả khi so count |
| --- | --- | --- |
| orders-api produce | Một message cho một event được chấp nhận | Cần đối chiếu send result theo client |
| enricher consume | Có thể có redelivery | Consume attempts có thể vượt event duy nhất |
| enricher transform | Bỏ event không đủ điều kiện theo hợp đồng | Output có thể thấp hơn input hợp lệ đã nhận |
| billing consume | Xử lý một nhánh | Không đại diện nhánh analytics |
| analytics consume | Fan-out độc lập | Tổng hai nhánh không phải event mới |

Không áp một quy tắc “mọi edge phải cùng số message”. Hãy viết kỳ vọng theo thiết kế thực tế rồi so bằng chứng. Nếu chưa biết hợp đồng transform/filter, một chênh lệch chỉ là câu hỏi cần làm rõ.

## 5. Pathway giúp tránh trộn các nguồn dữ liệu

Hai nguồn có thể cùng đi qua enricher và tới billing nhưng có đặc tính khác nhau. Một đường là API đồng bộ tạo event; đường kia là import batch. Topology tổng hợp cho biết các quan hệ, còn lựa chọn pathway giúp khoanh chuỗi dữ liệu liên quan.

Ví dụ bổ sung:

```text
orders-api -> orders.created -> enricher -> orders.enriched -> billing
batch-import -> orders.created -> enricher -> orders.enriched -> billing
```

Nếu chỉ lọc service billing, số liệu có thể chứa cả hai nguồn. Tỷ lệ payload lớn hoặc latency tăng có thể do batch thay đổi tỷ trọng chứ không phải mọi event từ API chậm hơn.

Trong DSM, các tag như pathway mô tả chuỗi service; detailed pathway có thể gồm queue theo định nghĩa sản phẩm. Dùng giá trị thật của dữ liệu và filter được hỗ trợ, không tự ghép tên chuỗi rồi mặc định có metric tương ứng. [Datadog: Metrics and Tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Pathway là góc nhìn được instrumentation nối, không thay business correlation ID để tìm mọi kết quả của một event cụ thể. Khi cần điều tra một trường hợp, kết hợp log/trace hoặc trạng thái nghiệp vụ có ID phù hợp.

## 6. Chọn start/end và loại ranh giới có chủ ý

Với đường A→queue→B→queue→C, câu hỏi “từ nguồn A tới C” khác “riêng đoạn B tới C”. Trong metric DSM, `full` gắn với nguồn dữ liệu được theo dõi; `edge` mô tả đoạn producer–consumer; còn `internal` liên quan xử lý từ consume tới produce tiếp theo. [Datadog: định nghĩa pathway_type](https://docs.datadoghq.com/data_streams/metrics_and_tags/#data_streamslatency).

Nếu dữ liệu vốn bắt nguồn từ A, lọc `full` với start B không tự biến metric thành thời gian riêng B→C. Cần chọn phạm vi/loại đúng theo dữ liệu và giao diện.

Bài này không dùng latency để thay throughput. Việc cùng có start/end tags không chứng minh mọi metric đều có cùng tập quan sát ở mọi loại pathway. Kiểm tra metadata và query phát sinh từ view đang dùng trước khi xây widget riêng.

Khi pathway bị đứt hoặc có phần approximation do giới hạn instrumentation/transport, ghi điều đó trong báo cáo. Không tự nối hai đường từ hai nguồn khác nhau bằng hình vẽ rồi coi số đo end-to-end đã đầy đủ.

## 7. Khóa bộ lọc và cửa sổ trước khi so sánh

Ghi environment, time range, cluster/queue, service và direction. Xác nhận topic/consumer group khi transport có khái niệm ấy. Hai bảng cùng tên topic nhưng khác group hoặc môi trường không phải cùng tập dữ liệu.

Với một cửa sổ ngắn, điểm cuối có thể chưa nhận đủ telemetry. Tăng cửa sổ chỉ giúp có thêm dữ liệu, không chứng minh phần mới nhất đã hoàn tất. Ghi thời điểm dữ liệu nhìn thấy nếu đang điều tra một biến động sát hiện tại.

So rate với rate hoặc count/volume trong các cửa sổ bằng nhau. Nếu một view lấy trung bình theo thời gian còn view khác hiện tổng, đừng lấy chênh lệch trực tiếp để báo mất message.

Khi chuyển từ topology sang side panel, kiểm tra filter còn giữ không. Một panel mặc định tổng service có thể rộng hơn pathway vừa chọn; một bộ lọc quá hẹp có thể làm các nhánh chưa có tag biến mất khỏi câu chuyện.

## 8. Throughput cần đơn vị và điểm đo

Throughput có thể được biểu diễn bằng message/giây hoặc byte/giây. Số lượt trong một khoảng là count, lượng byte trong một khoảng là volume. Ghi rõ đang đọc gì trước khi nhận xét tăng/giảm.

```text
Message rate = số quan sát message phù hợp / thời gian
Byte rate    = tổng kích thước được đo ở ranh giới phù hợp / thời gian
```

Các công thức chỉ có ý nghĩa khi biết một quan sát đại diện một message, một attempt hay một batch ở integration cụ thể. Không lấy số request HTTP của producer làm số message tự động nếu ứng dụng có filter, batching hoặc fan-out.

Điểm produce, consume, ack/settle và nghiệp vụ hoàn tất là các ranh giới khác nhau. Consumer nhận được message chưa chứng minh transaction đã commit hoặc side effect thành công. Cần tín hiệu kết quả nghiệp vụ nếu đó là mục tiêu giám sát.

Tương tự, broker chấp nhận send khác việc mọi subscription đã tiêu thụ. Đừng dùng throughput đầu vào tăng để báo toàn bộ pipeline đang xử lý được nhiều công việc hơn.

## 9. Đọc inbound và outbound quanh một service

Chọn enricher trong topology rồi đọc phía vào/ra theo cùng cửa sổ và metric. Xác định throughput từ nguồn nào đóng góp vào tổng và output đi tới đâu; DSM có Throughput view hỗ trợ cách đọc lân cận service/queue. [Datadog: Explore Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

Giả sử giả định nghiệp vụ là một input tạo một output sau xử lý, không có filter/retry. Nếu input tăng còn output không tăng trong giai đoạn ổn định, có thể có bottleneck, lỗi hoặc backlog. Nhưng trong một cửa sổ ngắn, output còn có thể thuộc input của cửa sổ trước.

Khi service có nhiều đích, tách từng đích trước khi cộng. Một message có thể được phát sang billing và analytics, nên outbound tổng gấp đôi inbound có thể là đúng thiết kế.

Xem logs/errors và lượng công việc đang chờ để phân biệt chậm với mất dữ liệu. Throughput bằng nhau cũng chưa bảo đảm nội dung đúng, thứ tự đúng hay không có duplicate bù cho message thiếu.

## 10. Backlog chỉ suy được khi hai vế cùng ý nghĩa

Mô hình đơn giản trong điều kiện ổn định về hợp đồng:

```text
Mức thay đổi backlog ≈ tốc độ vào - tốc độ hoàn tất lấy khỏi backlog
```

Ví dụ queue lab nhận 1.200 message/giây, xử lý hoàn tất 1.000 message/giây liên tục một phút, không có yếu tố khác. Backlog có thể tăng khoảng 12.000 message trong mô hình đó.

Không thay “hoàn tất lấy khỏi backlog” bằng mọi consume attempt nếu message có thể bị giao lại. Expiry, DLQ, filter, compaction, xóa hoặc cách commit của transport cũng làm cách tính cần điều chỉnh.

Dùng broker lag/queue metrics phù hợp để kiểm tra backlog thực. DSM throughput cho ngữ cảnh nguồn/đích nhưng không tự thay tất cả định nghĩa offset, visibility hay acknowledgment của broker.

Nếu throughput consumer tăng nhưng backlog vẫn tăng, nguồn vào có thể tăng nhanh hơn. Nếu backlog giảm vì message hết hạn hoặc chuyển DLQ, đó không phải bằng chứng xử lý nghiệp vụ đã hồi phục.

## 11. Fan-out, fan-in và retry làm count khác nhau hợp lệ

| Mẫu xử lý | Điều có thể thấy | Cách diễn giải cần tránh |
| --- | --- | --- |
| Fan-out sang hai nhánh | Tổng consume ở hai nhánh lớn hơn produce nguồn | Gọi phần tăng là duplicate lỗi |
| Fan-in/gom nhiều input | Ít output hơn input | Gọi mọi chênh lệch là mất message |
| Filter theo hợp đồng | Một số input không có output | Ép output bằng input để đẹp chart |
| Retry/redelivery | Nhiều attempt cho một event | Gọi attempts là nhu cầu mới |
| Replay/backfill | Throughput tăng ngoài traffic hiện tại | Quy toàn bộ cho người dùng tăng tải |

Giữ ba con số nếu cần điều tra lặp: event duy nhất, lần giao/thực thi và kết quả nghiệp vụ. Chúng thường đến từ các nguồn khác nhau; cần mapping đúng, không dùng một metric như đại diện tuyệt đối cho cả ba.

Với retry quay lại cùng service, topology có thể gom theo các quy tắc của sản phẩm. Đừng dùng hình dạng node lặp hoặc không lặp để đếm chính xác số attempt. Lấy attempt từ nguồn có định nghĩa phù hợp.

## 12. Payload size là phân phối kích thước

`data_streams.payload_size` được Datadog định nghĩa là distribution metric về kích thước message theo byte. Nó không phải nội dung body và cũng không tự là traffic mạng vật lý. [Datadog: payload size metric](https://docs.datadoghq.com/data_streams/metrics_and_tags/#data_streamspayload_size).

Một distribution có thể dùng các phép tổng hợp như count, sum, avg, min/max và percentile khi được hỗ trợ/cấu hình. Chọn phép tính theo câu hỏi, giữ đúng tập quan sát. [Datadog: Distributions](https://docs.datadoghq.com/metrics/distributions/).

- Average size giúp thấy kích thước trung bình ở phạm vi đã chọn.
- Percentile phù hợp giúp đọc phần đuôi, nơi có thể gây áp lực lớn.
- Sum của các size là tổng byte được đo trong tập ấy.
- Count là số quan sát được ghi; chỉ gọi là số message khi instrumentation thực sự có ánh xạ tương ứng.

Không group toàn bộ start/end/pathway/direction rồi cộng mọi hàng như mỗi message chỉ xuất hiện một lần. Nó có thể được đo ở nhiều checkpoint hoặc nhánh; phép tổng phải có ranh giới duy nhất và mục đích rõ.

## 13. Từ message rate và size tới byte rate

Ví dụ giả định ranh giới đo cố định, mỗi message có một size observation phù hợp:

| Giai đoạn | Message rate | Average size | Byte rate minh họa |
| --- | --- | --- | --- |
| Trước | 1.000/s | 2KiB | 2.048.000B/s, khoảng 1,95MiB/s |
| Sau | 3.000/s | 4KiB | 12.288.000B/s, khoảng 11,72MiB/s |

Số message tăng ba lần và average size tăng hai lần, nên tổng byte rate trong ví dụ tăng sáu lần. Chỉ nhìn message rate sẽ đánh giá thiếu mức tăng áp lực dữ liệu.

Phép nhân rate với **mean size đúng cùng tập** có thể dùng để kiểm tra hợp lý. Không nhân message rate với p95 size rồi gọi kết quả là byte rate thực; percentile không phải trung bình.

Giữ hệ đơn vị rõ: KiB/MiB theo lũy thừa hai khác KB/MB thập phân. Byte/giây cũng khác bit/giây. Chú thích widget và số liệu báo cáo để tránh diễn giải một thay đổi đơn vị thành một sự cố payload.

## 14. Payload size được đo ở ranh giới nào?

Cần xác nhận integration đo body, giá trị serialized, tập record hoặc tham số size do manual instrumentation cung cấp. Định nghĩa có thể khác theo client/transport; đừng hứa mọi metric luôn bao gồm key, headers và envelope.

Các lớp kích thước có thể khác nhau:

```text
Đối tượng nghiệp vụ trong bộ nhớ
  -> dữ liệu serialized
  -> envelope/headers theo transport
  -> batch/compression của client/broker
  -> byte trên đường truyền và storage
```

Mã hóa ký tự, compression, protocol overhead, replication và retry có thể tạo khác biệt giữa các lớp. DSM payload size giúp hiểu dữ liệu tại điểm đo, nhưng không tự thay network bytes, broker storage hoặc billable units.

Với manual checkpoint, xác nhận cách tính size thống nhất giữa producer/consumer và các phiên bản. Một bên ghi độ dài chuỗi theo ký tự còn bên kia ghi byte UTF-8 có thể làm số liệu không tương đương dù nội dung logic giống nhau.

Không cần ghi payload thật để đo kích thước. Giữ size và metadata có kiểm soát, tránh log body nhạy cảm chỉ để giải thích phân phối.

## 15. Batch làm đổi đơn vị công việc

Một batch gửi có thể chứa một trăm record, còn transport có thể gọi nó là một request. Một message cũng có thể chứa mảng nhiều event nghiệp vụ. Cần hỏi: checkpoint nào tính record, message, batch hoặc thao tác API?

Ví dụ ứng dụng chuyển từ mỗi event một message sang mười event một message. Message rate có thể giảm mười lần trong khi event rate không giảm. Size/message tăng không tự có nghĩa hiệu quả xấu hơn; byte/event và chi phí/latency cần được đo theo mục tiêu.

Ngược lại, batching lớn hơn có thể làm tăng thời gian chờ, memory hoặc phạm vi phải retry khi một phần lỗi. Theo dõi cả số record trong batch, lỗi từng phần và kết quả nghiệp vụ nếu cần.

Không đặt ngưỡng “payload không được vượt X” từ một cấu trúc trước khi xác định contract mới. Nếu có giới hạn transport thật, so với kích thước theo định nghĩa giới hạn đó, không tự lấy một percentile DSM khác ranh giới làm bằng chứng tuân thủ tuyệt đối.

## 16. Phần đuôi payload có thể quan trọng hơn average

Average size ổn định có thể che một nhóm message lớn đang gây consumer lỗi hoặc chậm. Mở phân phối/percentile phù hợp và xem số mẫu; phân nhóm theo producer, pathway hoặc schema khi nguồn và chính sách cho phép.

Không lấy average p95 của từng service để tạo p95 toàn pipeline. Cũng không so p95 ở hai view có bộ lọc, cửa sổ và cơ chế đo khác rồi khẳng định payload đã tăng đúng một tỷ lệ.

Một payload lớn hơn có thể liên quan thêm field, serializer khác, compression đổi hoặc nhóm nghiệp vụ khác. Size chỉ là tín hiệu định hướng; muốn xác nhận schema thay đổi cần metadata schema hoặc contract/version phù hợp. Datadog có Schema Tracking cho các tổ hợp được hỗ trợ, đây là tính năng riêng cần kiểm tra phạm vi. [Datadog: Schema Tracking](https://docs.datadoghq.com/data_streams/schema_tracking/).

Đừng suy một số byte thành nội dung cụ thể hoặc PII. Phân phối size không tự giải thích tính đúng, dữ liệu nhạy cảm hay schema tương thích.

## 17. Tình huống: count ổn định nhưng byte throughput tăng

Giả sử billing nhận cùng mức message rate như trước, nhưng byte rate và p95 payload tăng sau deploy producer. Consumer CPU/memory tăng và processing errors xuất hiện với một nhóm message.

Quy trình điều tra:

1. Giữ cùng environment, queue, group, direction và cửa sổ tương đương.
2. Kiểm tra payload size tăng ở producer nào và pathway nào, không chỉ tổng queue.
3. Xác nhận serializer/schema/version hoặc mix dữ liệu có thay đổi không.
4. Đối chiếu consumer logs/trace và tài nguyên cho nhóm ảnh hưởng.
5. Thử dữ liệu giả đại diện và một thay đổi có kiểm soát trong lab/canary.

Có thể producer mới đưa thêm một mảng dữ liệu không cần thiết, nhưng cũng có thể batch nghiệp vụ lớn hơn hợp lệ. Kết luận phải theo bằng chứng. Không sửa bằng cách cắt dữ liệu tùy ý để giảm chart size.

Nếu instrumentation size cũng được nâng cùng deploy, xác nhận phép đo trước/sau cùng ranh giới. Một thay đổi cách tính byte có thể tạo spike telemetry mà payload thực không đổi tương ứng.

## 18. Tình huống: output giảm nhưng không có lỗi rõ

Input của enricher giữ ổn định, output tới orders.enriched giảm. Topology vẫn còn cả hai edge, logs không có exception đáng chú ý. Có ít nhất vài hướng cần tách:

| Giả thuyết | Bằng chứng kiểm tra |
| --- | --- |
| Xử lý chậm/backlog tăng | Queue lag, thời gian xử lý, công việc đang chờ |
| Filter theo hợp đồng tăng | Count theo kết quả hợp lệ/bỏ và loại input |
| Chuyển nhánh retry/DLQ | Throughput đích khác và retry/settle logs |
| Output thật có nhưng thiếu quan sát | Collector/checkpoint/context và dữ liệu broker |
| Workload đổi | Phân bố message, schema hoặc source pathway |

Không có exception không chứng minh thành công. Handler có thể nhận rồi giữ công việc nội bộ, hoặc logic chủ động bỏ một nhóm mà chưa ghi kết quả đủ rõ.

Giữ tiêu chí hoàn tất nghiệp vụ độc lập. Nếu thao tác cuối ghi database, output message hoặc consume count không tự chứng minh commit thành công. Bổ sung metric/result phù hợp trước khi xác nhận pipeline khỏe.

## 19. Topology/pathway khác trace và sơ đồ nghiệp vụ

DSM topology mô tả quan hệ được theo dõi qua các điểm instrumentation. APM trace có thể chi tiết hơn cho một số lần xử lý được giữ; log/event ID giúp tra trạng thái cụ thể. Không đòi mọi quan hệ DSM đều hiện thành một trace duy nhất.

Một đường business có thể chứa event được lưu và replay sau thời gian dài; tracing có sampling/retention riêng. Một topology đẹp cũng có thể đang phản ánh activity chưa hoàn tất nghiệp vụ.

Khi mở Infra, Logs hoặc Traces từ DSM, xác nhận filter, thời gian và service identity còn đúng. Giữ riêng dữ liệu tổng hợp với bằng chứng từng message. Một trace chậm có thể giải thích một trường hợp, chưa đại diện toàn pathway.

Không dùng topology như schema contract hoặc danh sách quyền truy cập đầy đủ. Một cạnh chưa thấy không chứng minh hệ thống cấm giao tiếp đó; nó có thể chỉ không xuất hiện trong cửa sổ hoặc nằm ngoài coverage.

## 20. Ghi mức đầy đủ trước khi nói “mất dữ liệu”

| Quan sát | Câu hỏi cần trả lời trước |
| --- | --- |
| Service/edge vắng | Không có traffic, bị filter hay thiếu instrumentation? |
| Pathway dừng giữa chừng | Context mất, async scope sai hay xử lý chưa tới checkpoint sau? |
| Count lớn bất thường | Fan-out, retry, batch hay checkpoint lặp? |
| Size bằng zero hoặc thiếu | Message thật nhỏ, integration không đo hay manual size chưa truyền? |
| Nhánh có broker metrics nhưng không có DSM | Client/transport/version và DSM enablement đã phù hợp? |
| Sau deploy có topology mới | Kiến trúc đổi thật hay service naming/tagging đổi? |

Không đổi tên service theo mỗi pod hoặc event để “thấy chi tiết”, vì việc đó có thể làm phân mảnh topology và tăng số nhóm. Dùng identity service ổn định, metadata tài nguyên phù hợp và đi sâu theo khả năng nguồn hỗ trợ.

Khi multi-thread xử lý hoặc transport có giới hạn propagation, xem cảnh báo/approximation và hướng dẫn riêng. Cần kiểm chứng trường hợp ứng dụng thật, không suy một demo tuần tự đã bảo đảm số liệu ở pipeline concurrency cao.

## 21. Dashboard và monitor theo quyết định cần làm

Một view vận hành có thể đặt cùng nhau: topology phạm vi nhỏ, throughput vào/ra theo message và byte, phân phối payload size, lag/latency và kết quả nghiệp vụ. Chú thích ranh giới, đơn vị và hướng mỗi widget.

Chọn monitor theo tác động: input vẫn có nhưng completion dừng, backlog tăng quá ngân sách, byte throughput hoặc phần đuôi size vượt đường cơ sở có ý nghĩa. Không cảnh báo mọi lần edge mới xuất hiện nếu rollout hoặc batch hợp lệ thường thay đổi topology.

Template DSM là điểm bắt đầu, cần chỉnh phạm vi queue/service/group và kiểm tra dữ liệu thật. Với tải thấp, phần trăm thay đổi và percentile từ ít mẫu có thể khó diễn giải; dùng quy tắc phù hợp thay vì ngưỡng giống service lưu lượng lớn.

No data phải được phân biệt với zero traffic. Nếu producer dự kiến im lặng ban đêm, đó khác collector hỏng giữa giờ tải. Ghi hợp đồng báo, đường kiểm tra nguồn và ai chịu trách nhiệm xử lý.

## 22. Thực hành đọc một pipeline lab

Chuẩn bị producer, consumer và queue thử được phép instrument, dữ liệu giả cùng hạn mức message. Không purge topic, reset offset hoặc redrive DLQ thật chỉ để làm số liệu khớp ví dụ.

### Bước 1: Xác định hợp đồng xử lý

Ghi mỗi event tạo bao nhiêu message, consumer có filter/fan-out/batch/retry không và điểm nào được coi hoàn tất nghiệp vụ. Chọn ranh giới để đếm, tránh tổng hợp mọi checkpoint.

### Bước 2: Kiểm tra topology và pathway

Gửi nhóm nhỏ từ một nguồn. Xác nhận node/edge và context nối theo phạm vi cần có. Nếu có hai nguồn, phân biệt đường từng nguồn thay vì chỉ đọc tổng ở consumer.

### Bước 3: Giữ size, đổi message rate

Dùng payload giả kích thước ổn định, tăng lượng gửi trong giới hạn lab. Ghi rate/count và byte throughput, so với kỳ vọng toán học sau khi xác nhận ranh giới đo.

### Bước 4: Giữ rate, đổi size

Dùng nhóm payload giả lớn hơn theo contract lab. Quan sát average/percentile và tài nguyên consumer. Không vượt giới hạn broker hoặc cố tạo OOM để có một sự cố mẫu.

### Bước 5: Thử một mẫu biến đổi

Chọn filter hoặc fan-out có kiểm soát. Ghi vì sao input/output count dự kiến khác. Nếu thử retry, phân biệt attempt và event duy nhất, giữ idempotency theo thiết kế.

### Bước 6: Nghiệm thu và kết thúc

Ghi query/filter, metric, đơn vị, thời gian và kết quả nghiệp vụ. Dừng nguồn thử, thu hồi debug/cấu hình không cần và xác nhận không còn tác vụ chạy ngoài kế hoạch. Phần thiếu dữ liệu hoặc chưa có khả năng hỗ trợ phải được ghi rõ.

## 23. Mẫu ghi nhận một phép đọc DSM

```text
Câu hỏi:
  Tác động hoặc thay đổi đang điều tra:

Phạm vi:
  Environment, thời gian, cluster, queue/topic, consumer group:
  Service/start/end/pathway và direction:
  Instrumentation, checkpoints và giới hạn hỗ trợ:

Topology/pathway:
  Node/edge có nghĩa gì, nguồn dữ liệu bắt đầu ở đâu:
  Nhánh filter/fan-out/fan-in/retry được kỳ vọng:

Throughput:
  Message/attempt/record hay thao tác nào được đếm:
  Count/rate, đơn vị và cửa sổ:
  Phép so input/output có cùng phạm vi không:

Payload:
  Ranh giới size, byte hay ký tự, serialization/compression:
  Average/percentile/sum và phần chưa đo:

Bằng chứng bổ sung:
  Broker lag, logs/traces, tài nguyên, schema và kết quả nghiệp vụ:

Kết luận:
  Điều xác nhận, giả thuyết, giới hạn và bước kiểm chứng:
```

Đọc topology và pathway giúp chọn đúng đường dữ liệu; đọc throughput và payload size giúp giải thích số công việc cùng lượng dữ liệu đi qua đường ấy. Kết luận đáng dùng cho vận hành cần giữ ranh giới đo, hợp đồng xử lý và độ đầy đủ instrumentation, rồi đối chiếu với kết quả nghiệp vụ thay vì chỉ dựa vào hình dạng bản đồ hoặc một đường rate.
