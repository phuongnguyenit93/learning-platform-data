# Dead-letter queue, chạy lại sự kiện và phục hồi đồng bộ

Một pipeline đồng bộ Elasticsearch có thể gặp những lỗi không thể giải quyết ngay tại thời điểm nhận sự kiện: dữ liệu không đúng mapping, payload bị lỗi, phiên bản ứng dụng chưa hỗ trợ schema mới, cluster quá tải hoặc một dịch vụ phụ thuộc tạm thời mất kết nối. Nếu consumer bỏ message, dữ liệu trong Elasticsearch sẽ thiếu. Nếu consumer gửi lại vô hạn, một message lỗi có thể chiếm tài nguyên và chặn các message phía sau.

Dead-letter queue (DLQ) cung cấp nơi lưu giữ những sự kiện đã vượt qua chính sách retry hoặc cần người vận hành xử lý. DLQ chỉ là một phần của quy trình phục hồi. Để đồng bộ trở lại chính xác, hệ thống còn cần phân loại lỗi, lưu đủ ngữ cảnh, sửa nguyên nhân, replay có kiểm soát, bảo toàn thứ tự và đối soát kết quả với nguồn.

Trong phạm vi Elasticsearch, hãy xem dữ liệu nguồn là căn cứ để phục hồi và xem Elasticsearch là bản chiếu phục vụ tìm kiếm, phân tích hoặc truy vấn. Pipeline cần có khả năng tái tạo bản chiếu khi một phần sự kiện bị mất, đến sai thứ tự hoặc không thể xử lý trong lần đầu.

## 1. DLQ giải quyết vấn đề gì?

DLQ là nơi lưu các message không thể tiếp tục xử lý theo luồng bình thường. Nó giúp tách một message lỗi khỏi luồng chính, giữ lại bằng chứng để điều tra và cho phép xử lý lại sau khi nguyên nhân được khắc phục.

DLQ không tự sửa dữ liệu và cũng không tự bảo đảm đồng bộ chính xác. Một message nằm trong DLQ có nghĩa là hệ thống đã cách ly nó; trạng thái nghiệp vụ tương ứng trong Elasticsearch có thể vẫn chưa được cập nhật.

DLQ có thể được triển khai bằng nhiều hình thức:

| Nơi lưu | Trường hợp sử dụng | Điểm cần quản lý |
|---|---|---|
| Kafka DLQ topic | Pipeline dùng Kafka làm message broker | Partition, retention, quyền truy cập và offset của topic gốc |
| Queue riêng của broker | Hệ thống dùng RabbitMQ hoặc broker có dead-letter exchange | Routing key, dead-letter policy, TTL và giới hạn queue |
| Logstash Dead Letter Queue | Pipeline Logstash cần giữ event bị output từ chối | Cấu hình DLQ theo pipeline, dung lượng đĩa và cách đọc lại |
| Cơ sở dữ liệu hoặc object storage | Cần lưu hồ sơ lỗi dài hạn, payload lớn hoặc quy trình phê duyệt | Khóa duy nhất, phân quyền, mã hóa, retention và công cụ replay |

Elasticsearch không tự cung cấp một message queue tổng quát để thay thế broker. Có thể lưu hồ sơ DLQ trong một index Elasticsearch riêng, nhưng cần bảo đảm chính lỗi khiến thao tác ghi index đích thất bại không làm mất luôn bản ghi DLQ. Với pipeline quan trọng, hãy dùng một nơi lưu độc lập hoặc một cơ chế ghi bền vững đã được kiểm chứng.

DLQ phù hợp với lỗi gắn với một message hoặc một nhóm message. Nếu cluster Elasticsearch ngừng hoạt động, thông tin xác thực hết hạn hoặc index đích bị xóa, đó có thể là lỗi hệ thống. Đưa toàn bộ message vào DLQ trong tình huống này chỉ che giấu sự cố và làm tăng lượng dữ liệu cần replay. Hãy tạm dừng hoặc giảm tốc consumer, khắc phục hệ thống rồi tiếp tục từ checkpoint.

## 2. Phân loại lỗi trước khi retry hoặc đưa vào DLQ

Không phải mọi lỗi đều cần retry và không phải mọi lỗi đều nên đưa vào DLQ. Hãy phân loại dựa trên nguyên nhân, trạng thái hệ thống và khả năng thành công khi thực hiện lại cùng payload.

| Nhóm lỗi | Ví dụ | Hành động đề xuất |
|---|---|---|
| Lỗi tạm thời | Timeout, mất kết nối ngắn, HTTP 429, 502, 503 hoặc 504 | Retry có backoff; kiểm tra tình trạng cluster và giới hạn tốc độ |
| Lỗi dữ liệu | Mapping conflict, sai kiểu field, JSON không hợp lệ, thiếu khóa bắt buộc | Cách ly vào DLQ sau khi xác nhận lỗi thuộc message; sửa dữ liệu hoặc mapping rồi replay |
| Lỗi schema hoặc phiên bản | Consumer chưa hiểu schema mới, converter chưa hỗ trợ một enum | Giữ nguyên payload, cập nhật consumer hoặc chuyển đổi có kiểm soát rồi replay |
| Lỗi định danh hoặc thứ tự | Thiếu event ID, source version không hợp lệ, version conflict bất thường | Cách ly hoặc giữ lại để điều tra; không tự ý tạo ID hay đổi version |
| Lỗi cấu hình hoặc quyền | Sai credentials, thiếu quyền ghi, index/alias đích không tồn tại | Dừng hoặc tạm dừng pipeline và sửa cấu hình; tránh DLQ hàng loạt |
| Lỗi logic nghiệp vụ | Event vi phạm invariant hoặc không thể áp dụng với trạng thái hiện tại | Cách ly, xác minh với nguồn hoặc chủ sở hữu dữ liệu rồi mới quyết định replay |

Một HTTP response `200` từ Bulk API không có nghĩa mọi document đều được ghi thành công. Phải đọc trường `errors` và kết quả của từng item. Ví dụ, một batch có thể chứa item thành công, item bị `429` và item bị `400` do mapping. Retry toàn bộ batch mà không phân loại có thể lặp lại công việc đã xong và tiếp tục gửi payload sai.

Ví dụ một phản hồi Bulk API có lỗi ở một item:

```json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-v1",
        "_id": "p1_abc",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "products-v1",
        "_id": "p1_def",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price]"
        }
      }
    }
  ]
}
```

Consumer cần phân loại theo từng item: item đầu đã hoàn tất; item thứ hai cần điều tra hoặc chuyển DLQ. Trong thực tế cần đọc đầy đủ phần `error` và metadata trả về để xác định chính sách phù hợp. Không chỉ dựa vào mã HTTP của request bên ngoài.

Mã `409` cũng cần được phân loại theo ngữ cảnh. Với external versioning, version conflict có thể là event cũ đến muộn hoặc replay của cùng version; đây có thể là kết quả mong đợi nếu trạng thái hiện tại đã mới hơn. Nhưng hai payload khác nhau dùng cùng version có thể chỉ ra lỗi ở nguồn. Không biến mọi `409` thành DLQ hoặc bỏ qua mà không kiểm tra.

## 3. Thiết kế retry có giới hạn

Retry xử lý lỗi có khả năng tự hết. Một chính sách retry cần có giới hạn số lần thử, tổng thời gian chờ, khoảng nghỉ tăng dần và điều kiện dừng. Không retry vô hạn trong vòng lặp đồng bộ vì một message lỗi có thể giữ worker mãi mãi.

### Exponential backoff và jitter

Một công thức thường dùng cho lần thử thứ `n` là:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Có thể thêm full jitter bằng cách chọn thời gian chờ ngẫu nhiên trong khoảng từ 0 đến `d_n`. Jitter giúp nhiều consumer không cùng retry vào một thời điểm sau khi cluster phục hồi. Nếu server trả về `Retry-After`, hãy cân nhắc tôn trọng giá trị đó theo chính sách của client.

Ví dụ cấu hình minh họa:

```yaml
retry:
  max-attempts: 6
  base-delay: 500ms
  max-delay: 30s
  max-elapsed-time: 3m
  jitter: full
  retryable-statuses:
    - 429
    - 502
    - 503
    - 504
```

Các giá trị trên chỉ là điểm khởi đầu. Hãy điều chỉnh theo latency, tải của cluster, throughput nguồn và thời hạn xử lý của nghiệp vụ. Nếu retry nhiều lớp cùng lúc, ví dụ HTTP client retry, Elasticsearch client retry và message consumer retry, tổng số lần gửi có thể nhân lên ngoài dự kiến. Cần xác định một retry budget chung và ghi nhận attempt count xuyên suốt các lớp.

### Retry tại chỗ và retry topic

Retry tại chỗ giữ message hiện tại và đợi trước khi thử lại. Cách này dễ triển khai nhưng có thể chặn các message khác trong cùng partition hoặc worker, đặc biệt khi broker bảo đảm thứ tự theo partition.

Retry topic hoặc delayed queue chuyển message sang một luồng chờ riêng với thời điểm thử lại. Cách này giải phóng consumer chính, nhưng có thể làm thay đổi thứ tự xử lý. Nếu các event của cùng một entity là delta cần áp dụng tuần tự, hãy giữ chúng theo cùng khóa và bảo đảm event version thấp hơn được xử lý trước, hoặc dùng cơ chế phát hiện gap và chờ event còn thiếu.

Không đưa lỗi tạm thời vào DLQ ngay sau một lần thất bại. Hãy dùng retry topic hoặc lịch retry có giới hạn trước; chỉ chuyển sang DLQ khi đã hết retry budget hoặc lỗi được xác định là không thể tự phục hồi bằng retry.

### Backpressure và circuit breaker

Khi Elasticsearch trả nhiều `429`, cluster có thể đang chịu áp lực. Tăng tốc retry sẽ làm tình trạng xấu hơn. Consumer nên giảm concurrency, điều tiết tốc độ bulk, tạm dừng nhận thêm hoặc mở circuit breaker theo ngưỡng đã định. Sau khi cluster phục hồi, tăng tải dần và quan sát queue lag, write rejection, heap, disk và latency.

Nếu lỗi cấu hình như `401` hoặc `403` xảy ra trên mọi message, hãy dừng pipeline và cảnh báo. Không biến lỗi quyền truy cập thành hàng nghìn bản ghi DLQ.

## 4. Thiết kế bản ghi DLQ có đủ ngữ cảnh

Một bản ghi DLQ cần cho phép người vận hành tái hiện lỗi, tìm lại message nguồn, sửa nguyên nhân và replay an toàn. Chỉ lưu nội dung payload là chưa đủ.

Ví dụ một envelope có thể dùng cho Kafka DLQ topic hoặc kho lưu trữ riêng:

```json
{
  "dlq_id": "consumer-products:evt-8f21",
  "event_id": "evt-8f21",
  "consumer_name": "products-indexer-v2",
  "source": {
    "topic": "product-events",
    "partition": 4,
    "offset": 91822,
    "message_key": "tenant-7:product-1007",
    "published_at": "2026-11-29T08:30:00Z"
  },
  "event": {
    "schema_version": 3,
    "source_version": 42,
    "type": "ProductUpdated",
    "payload": {
      "tenant_id": "tenant-7",
      "product_id": "product-1007",
      "price": "invalid-value"
    }
  },
  "target": {
    "index_alias": "products-write",
    "routing": "tenant-7"
  },
  "failure": {
    "category": "DATA_MAPPING",
    "error_type": "mapper_parsing_exception",
    "message": "failed to parse field [price]",
    "first_failed_at": "2026-11-29T08:31:00Z",
    "last_failed_at": "2026-11-29T08:34:00Z",
    "attempt_count": 6,
    "consumer_version": "2.4.1"
  },
  "trace_id": "trace-71d2",
  "status": "QUARANTINED"
}
```

Các trường quan trọng thường gồm:

- Payload gốc và headers gốc, giữ đúng kiểu dữ liệu và encoding.
- Event ID, business key, source version và schema version.
- Topic/queue nguồn, partition, offset hoặc delivery tag, message key và thời điểm phát.
- Consumer, phiên bản ứng dụng, pipeline và index/alias đích.
- Routing, ingest pipeline hoặc các tham số cần để tái tạo thao tác ghi.
- Loại lỗi, mã lỗi, thông báo đã làm sạch, số lần thử và mốc thời gian lỗi đầu/cuối.
- Trace ID hoặc correlation ID để nối log giữa publisher, broker và consumer.

Không lưu credentials, access token hoặc bí mật trong DLQ. Nếu payload có dữ liệu cá nhân hoặc thông tin nhạy cảm, áp dụng mã hóa, giới hạn người đọc, chính sách retention và quy trình xóa phù hợp. Stack trace có thể chứa đường dẫn nội bộ hoặc dữ liệu nhạy cảm; hãy lưu phiên bản đã kiểm soát và giữ log chi tiết trong hệ thống log có quyền truy cập phù hợp.

Khóa DLQ nên giúp nhận diện bản ghi lặp. Một lựa chọn là ghép consumer với event ID. Tuy nhiên, nếu cùng một event có thể lỗi nhiều lần vì những nguyên nhân khác nhau, hãy lưu lịch sử attempt hoặc bản ghi failure riêng để không ghi đè mất bằng chứng. DLQ cũng cần lưu trạng thái xử lý, người phê duyệt, lý do sửa và thời điểm replay.

## 5. Bảo đảm message không bị mất khi chuyển vào DLQ

Consumer thường có hai thao tác độc lập: ghi message vào DLQ và xác nhận/commit message ở broker nguồn. Nếu commit trước khi DLQ được ghi bền vững, tiến trình có thể dừng giữa hai bước và làm mất message. Nếu ghi DLQ thành công nhưng commit thất bại, message có thể được phát lại và tạo bản ghi DLQ trùng.

Quy trình cơ bản phải tuân theo nguyên tắc: chỉ xác nhận message nguồn sau khi kết quả xử lý chính đã thành công hoặc bản ghi DLQ đã được lưu bền vững. Vì hai thao tác có thể không nằm trong cùng transaction, thiết kế cần chấp nhận duplicate và loại bỏ chúng bằng khóa idempotency.

Với Kafka, nếu producer gửi DLQ topic và consumer commit offset cùng nằm trong một cụm Kafka, có thể dùng transaction của Kafka để gửi bản ghi DLQ và đưa offset nguồn vào cùng transaction. Điều này giúp tránh trạng thái chỉ hoàn thành một nửa trong phạm vi Kafka. Tuy nhiên, thao tác ghi Elasticsearch vẫn ở ngoài transaction đó, nên consumer vẫn cần document ID ổn định, source version và quy trình retry an toàn.

Nếu không có transaction chung, có thể ghi DLQ với khóa xác định, đợi xác nhận lưu bền vững rồi mới commit offset. Khi xảy ra crash, cùng message có thể tạo bản ghi DLQ lặp; công cụ replay phải nhận diện theo event ID và consumer name. Với broker khác, hãy dùng cơ chế xác nhận và dead-letter routing được hỗ trợ, đồng thời kiểm tra chính xác thời điểm message được ack.

Tránh cấu hình dead-letter routing quay lại chính queue đang lỗi. Một vòng lặp DLQ có thể làm tăng số lần phát message liên tục và chiếm hết tài nguyên. DLQ nên là đích cách ly rõ ràng, có cảnh báo và quy trình tiêu thụ riêng.

## 6. Quy trình điều tra và sửa lỗi trước khi replay

Replay một message sai dữ liệu mà chưa sửa nguyên nhân sẽ tạo thêm một lần thất bại. Trước khi phát lại, hãy xác định loại lỗi và phạm vi ảnh hưởng.

Một quy trình triage có thể gồm:

1. **Xác định phạm vi:** tìm consumer, topic, partition, offset, event ID, tenant, source version và index đích.
2. **Nhóm lỗi:** phân biệt lỗi tạm thời, lỗi mapping, schema, dữ liệu nghiệp vụ, quyền truy cập và lỗi thứ tự.
3. **Đo phạm vi ảnh hưởng:** một event, một tenant, một schema version hay toàn bộ pipeline; tìm các event liên quan bị cách ly cùng thời điểm.
4. **Kiểm tra nguồn:** xác minh payload gốc, trạng thái hiện tại và lịch sử version ở hệ thống nguồn.
5. **Sửa nguyên nhân:** cập nhật mapping/index, triển khai consumer tương thích, sửa dữ liệu qua quy trình có audit hoặc điều chỉnh cấu hình.
6. **Thử nghiệm:** chạy một số event đại diện trong môi trường kiểm thử hoặc trên một index đích tách biệt.
7. **Phê duyệt replay:** xác nhận quy tắc chuyển đổi, version, routing, index và giới hạn tốc độ.

Nếu lỗi là mapping, hãy kiểm tra kiểu field đã được lập chỉ mục và khả năng tương thích của dữ liệu mới. Một field đã được tạo với kiểu không phù hợp có thể không đổi kiểu trực tiếp; có thể cần tạo index mới với mapping đúng và reindex hoặc backfill. Không thay mapping chỉ để chấp nhận một giá trị sai mà không xác định hợp đồng dữ liệu.

Nếu lỗi do schema mới, giữ payload gốc và schema version. Viết converter có phiên bản rõ ràng để chuyển schema cũ sang dạng mà consumer hiện tại hiểu. Không sửa payload DLQ tại chỗ mà không lưu bản gốc, người thực hiện và quy tắc chuyển đổi.

Nếu lỗi do dữ liệu nguồn, phối hợp với chủ sở hữu nguồn để sửa hoặc phát event hiệu chỉnh có version mới. Không tự ý gán source version mới cho payload cũ; làm vậy có thể khiến dữ liệu cũ thắng dữ liệu mới trong cơ chế external versioning.

## 7. Replay an toàn và có thể tiếp tục

Replay là đưa một event đã bị cách ly trở lại quy trình xử lý. Công cụ replay nên là một consumer riêng hoặc một job có checkpoint, giới hạn tốc độ và log audit. Không cần thay đổi event ID khi replay; event được phát lại vẫn là cùng một thay đổi nghiệp vụ.

### Giữ nguyên danh tính và ngữ cảnh

Replay cần giữ nguyên hoặc tái tạo chính xác:

- Event ID và business key.
- Source version và schema version gốc.
- Quy tắc tạo document ID, routing và index đích.
- Event timestamp và correlation ID khi các giá trị đó là một phần của hợp đồng dữ liệu.
- Trạng thái deduplication và lịch sử attempt.

Nếu cần chuyển đổi payload, hãy ghi rõ converter version và lưu cả payload gốc lẫn payload sau chuyển đổi. Không tạo event ID mới chỉ để vượt qua cơ chế deduplication. Nếu nghiệp vụ thực sự phát sinh một thay đổi mới, nguồn phải tạo event mới với ID và version mới.

### Dùng source version để chống ghi đè dữ liệu mới

Giả sử document sản phẩm hiện có `source_version=50`, còn một event trong DLQ mang version 47. Khi replay, thao tác ghi với external version 47 sẽ bị Elasticsearch từ chối vì trạng thái hiện tại mới hơn. Đây thường là kết quả đúng: không để event cũ ghi đè trạng thái mới.

Nếu replay event version 51, thao tác có thể được chấp nhận. Nếu version hiện tại và event bằng nhau, hãy so sánh event ID và payload để phân biệt replay cùng sự kiện với hai nội dung mâu thuẫn. Chỉ dùng `external_gte` khi nguồn bảo đảm một version luôn tương ứng với một payload bất biến.

Với event dạng delta, chẳng hạn tăng số lượng tồn kho thêm 3, không thể bỏ qua một event chỉ vì một event khác có version cao hơn nếu delta trước đó chưa được áp dụng. Cần phát hiện gap, replay theo đúng thứ tự hoặc tái dựng trạng thái từ snapshot nguồn. External versioning ngăn ghi cũ lên document nhưng không tự tái tạo các phép cộng dồn đã bị bỏ qua.

### Chạy replay theo lô nhỏ

Một lượt replay nên có các bước:

1. Chọn một tập DLQ theo loại lỗi, thời gian, tenant hoặc schema version.
2. Kiểm tra số lượng và chạy chế độ dry-run để xác nhận index, routing, converter và số event dự kiến.
3. Chạy canary với một nhóm nhỏ, đọc kết quả từng Bulk item và kiểm tra dữ liệu sau ghi.
4. Tăng dần batch size và concurrency theo khả năng của Elasticsearch.
5. Lưu checkpoint sau mỗi nhóm đã xử lý; không đánh dấu DLQ record thành công trước khi kết quả ghi được xác nhận.
6. Dừng khi tỷ lệ lỗi, latency, queue lag hoặc write rejection vượt ngưỡng.
7. Đánh dấu trạng thái `REPLAYED` chỉ sau khi đã xử lý kết quả; giữ lại lịch sử và bằng chứng.

Ví dụ trạng thái quản lý DLQ:

```text
QUARANTINED
    -> TRIAGED
    -> READY_TO_REPLAY
    -> REPLAYING
    -> REPLAYED

Các nhánh kết thúc khác:
    TRIAGED -> REJECTED
    REPLAYING -> QUARANTINED (nếu replay thất bại)
```

Mỗi lần replay cần có `replay_run_id`, người hoặc service khởi chạy, thời gian, bộ lọc, converter version, target alias và kết quả. Điều này giúp trả lời event nào đã được replay, event nào còn tồn và lượt replay nào tạo ra lỗi mới.

### Không tạo vòng lặp vô hạn

Nếu replay thất bại lần nữa, không tự động ghi lại DLQ với một bản sao mới rồi replay liên tục. Cập nhật attempt history, giữ nguyên event ID và chuyển trạng thái về cách ly. Áp dụng giới hạn số lượt replay tự động; những trường hợp cần sửa dữ liệu hoặc phê duyệt phải dừng để người phụ trách quyết định.

Nếu replay vào cùng pipeline xử lý ban đầu, hãy thêm metadata nguồn replay để ngăn một message lỗi bị gửi lại DLQ nhiều lần mà không có thay đổi. Tuy vậy, không dùng cờ replay để bỏ qua validation hoặc idempotency.

## 8. Khôi phục đồng bộ tăng dần

Khôi phục tăng dần phù hợp khi biết rõ checkpoint hoặc khoảng event bị thiếu và nguồn vẫn còn lưu đủ lịch sử thay đổi.

Có thể thực hiện theo trình tự:

1. Khắc phục lỗi khiến consumer dừng hoặc message bị đưa vào DLQ.
2. Xác định checkpoint cuối cùng đã được xử lý thành công và checkpoint đầu tiên có khả năng bị thiếu.
3. Kiểm tra retention của broker hoặc outbox để bảo đảm các event trong khoảng đó còn khả dụng.
4. Phát lại từ checkpoint hoặc chọn các bản ghi DLQ theo đúng phạm vi.
5. Dùng document ID ổn định và source version để ngăn bản ghi cũ ghi đè bản mới.
6. Theo dõi consumer lag, số event replay, version conflict và lỗi Bulk API.
7. Đối soát nguồn với Elasticsearch sau khi bắt kịp.

Checkpoint phải phản ánh ranh giới xử lý thực sự. Với Kafka, offset đã commit là vị trí consumer tuyên bố đã xử lý; nó không chứng minh mọi document trong Elasticsearch đã được ghi nếu ứng dụng commit quá sớm. Nếu consumer xử lý song song trong một partition, cần quản lý offset theo thứ tự hoàn tất hoặc lưu checkpoint riêng để không bỏ qua message chưa xong.

Khi replay từ broker, không đặt offset lùi trên consumer group sản xuất nếu điều đó làm ảnh hưởng các consumer khác hoặc gây phát lại ngoài phạm vi dự kiến. Có thể dùng consumer group riêng cho backfill/replay, lọc theo partition và offset, rồi ghi vào cùng index bằng quy tắc idempotent. Cần bảo đảm replay không cạnh tranh sai thứ tự với luồng live.

Nếu nguồn là transactional outbox hoặc change data capture (CDC), hãy xác định checkpoint theo log sequence, binlog position hoặc token tương ứng. Không suy ra checkpoint từ thời gian nhận ở consumer vì độ trễ và retry có thể làm sai thứ tự.

## 9. Full resync và xây dựng lại index

Khi lịch sử event đã hết retention, DLQ bị mất, checkpoint không đáng tin cậy hoặc phát hiện sai lệch diện rộng, replay từng message có thể không đủ. Khi đó cần xây dựng lại bản chiếu Elasticsearch từ nguồn chuẩn.

### Phân biệt restore snapshot và full resync

Restore snapshot Elasticsearch khôi phục trạng thái đã được backup tại một thời điểm. Đây là lựa chọn cho disaster recovery khi cần khôi phục index hoặc cluster. Nếu snapshot đã chứa sai lệch dữ liệu, restore sẽ khôi phục cả sai lệch đó.

Full resync đọc lại dữ liệu chuẩn từ hệ thống nguồn và tạo lại document. Cách này phù hợp khi cần sửa mapping, chuyển đổi schema, sửa logic ingest hoặc bảo đảm bản chiếu phản ánh trạng thái hiện tại của nguồn. Hai phương án có thể kết hợp: restore để phục hồi hạ tầng, sau đó đối soát hoặc resync phần dữ liệu bị lệch.

### Snapshot cộng với CDC để tránh bỏ sót thay đổi

Một quy trình rebuild có thể dùng snapshot nhất quán và CDC:

1. Chọn thời điểm hoặc checkpoint nguồn `T0` có thể xác định chính xác.
2. Bắt đầu giữ lại mọi thay đổi phát sinh sau `T0` bằng CDC hoặc outbox.
3. Đọc snapshot dữ liệu tại `T0` và bulk index vào index mới.
4. Áp dụng lần lượt các event có vị trí nguồn sau `T0`, giữ nguyên source version.
5. Tiếp tục tiêu thụ CDC cho đến khi index mới bắt kịp luồng live.
6. Đối soát số lượng, khóa, version và checksum theo từng phân vùng.
7. Chuyển alias đọc/ghi sang index mới bằng thao tác alias phù hợp khi đã xác minh.
8. Giữ index cũ trong thời gian rollback đã định, sau đó dọn theo chính sách lưu trữ.

Điểm quan trọng là snapshot và luồng CDC phải có ranh giới nhất quán. Nếu snapshot được đọc trong lúc nguồn tiếp tục thay đổi mà không có checkpoint chung, có thể bỏ sót hoặc áp dụng hai lần một thay đổi. Duplicate có thể xử lý bằng idempotency; missing event cần được ngăn bằng cơ chế snapshot/CDC đúng.

### Rebuild bằng index mới và alias

Không nên thay mapping quan trọng trên index đang phục vụ truy vấn nếu thay đổi không tương thích. Hãy tạo index mới, ví dụ `products-v2`, với mapping và settings đã kiểm tra. Backfill dữ liệu, áp dụng CDC, chạy đối soát rồi chuyển alias đọc sang index mới. Nếu hệ thống có write alias, cập nhật alias ghi cùng kế hoạch để mọi writer đi đến đúng index.

Alias action có thể nhóm thao tác remove và add trong một request để chuyển điểm truy cập một cách nguyên tử ở cấp cluster state:

```http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add":    { "index": "products-v2", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add":    { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

Ví dụ giả định hai alias đang tồn tại và mọi writer đều dùng alias. Hãy kiểm tra cấu hình thực tế, quyền truy cập, routing, ingest pipeline và ứng dụng có đang ghi trực tiếp vào tên index vật lý hay không trước khi chuyển. Một writer vẫn ghi thẳng vào `products-v1` có thể làm index cũ tiếp tục thay đổi sau cutover.

Nếu cần rollback, phải biết index cũ có còn nhận ghi hay không và cách đồng bộ những thay đổi phát sinh sau cutover. Chỉ đổi alias trở lại không tự động đưa các thay đổi mới từ index mới về index cũ.

## 10. Đối soát sau replay hoặc resync

Một lượt replay hoàn tất về mặt kỹ thuật chưa chứng minh dữ liệu đã đồng bộ chính xác. Cần kiểm tra kết quả theo nhiều cấp độ.

| Kiểm tra | Cách thực hiện | Mục đích |
|---|---|---|
| Số lượng bản ghi | Đếm theo tenant, loại thực thể hoặc khoảng khóa | Phát hiện thiếu hoặc tăng bất thường |
| Tập khóa | So sánh business key giữa nguồn và Elasticsearch | Tìm document thiếu hoặc thừa |
| Source version | So sánh version theo từng entity | Phát hiện document cũ hơn nguồn |
| Checksum | Tính trên các field nghiệp vụ đã chuẩn hóa | Phát hiện payload khác nhau dù số lượng bằng nhau |
| DLQ còn tồn | Đếm theo trạng thái, loại lỗi và thời gian | Xác nhận phạm vi cách ly đã được xử lý |
| Consumer lag | So sánh checkpoint với vị trí mới nhất ở nguồn | Xác nhận pipeline đã bắt kịp |

Khi so sánh checksum, phải dùng cùng thứ tự field, chuẩn hóa giá trị ngày giờ, số thập phân, null và Unicode. Không băm JSON tùy tiện nếu thứ tự field hoặc cách serialize có thể khác nhau. Với index lớn, chia đối soát theo tenant, hash bucket hoặc khoảng khóa để có thể chạy lại từng phần.

Nếu truy vấn ngay sau bulk index, cần hiểu refresh interval của Elasticsearch. Một document đã được ghi thành công có thể chưa xuất hiện trong search ngay lập tức. Đừng kết luận dữ liệu bị mất chỉ vì truy vấn search tức thời chưa thấy document; hãy phân biệt write acknowledgement với khả năng tìm kiếm sau refresh. Chỉ dùng `refresh=wait_for` cho các trường hợp thực sự cần chờ search visibility, vì lạm dụng có thể ảnh hưởng hiệu năng.

Kết quả đối soát nên được lưu theo lần chạy, checkpoint, index, thời điểm và phạm vi khóa. Các chênh lệch chưa giải quyết phải có owner và trạng thái xử lý; không chỉ ghi nhận một con số tổng thể rồi kết thúc.

## 11. Quan sát và vận hành DLQ

DLQ cần được xem là một hàng đợi công việc có tuổi đời, dung lượng và trạng thái. Một DLQ không tăng số lượng nhưng chứa message cũ nhiều tháng vẫn có thể là rủi ro lớn.

Nên theo dõi các chỉ số sau:

- Tổng số DLQ record và số record mới theo thời gian.
- Tuổi của record cũ nhất chưa xử lý.
- Số lượng theo loại lỗi, consumer, schema version, tenant và index đích.
- Retry rate, số lần thử trung bình và tỷ lệ retry thành công.
- Replay throughput, replay failure rate và thời gian phục hồi dự kiến.
- Consumer lag, checkpoint, số event bị bỏ qua do version conflict.
- Elasticsearch bulk item error, `429`, indexing latency, write rejection và tình trạng cluster.
- Số lượng event đã xử lý nhưng chưa được đối soát.

Alert nên dựa trên cả tốc độ tăng và tuổi tồn đọng. Một lượng nhỏ DLQ có thể bình thường trong hệ thống lớn, nhưng một record có tuổi vượt SLA hoặc một loại lỗi tăng đột ngột có thể cần xử lý ngay.

Đặt retention đủ dài để điều tra và phục hồi, nhưng có giới hạn dung lượng và chính sách dọn dữ liệu. Trước khi xóa DLQ record, phải xác minh nó đã được replay thành công, bị từ chối có lý do hoặc được lưu trữ theo quy định. Không xóa bản ghi chỉ vì đã quá cũ nếu chưa đánh giá tác động đến khả năng phục hồi.

## 12. Runbook phục hồi mẫu

Khi phát hiện DLQ tăng nhanh hoặc dữ liệu Elasticsearch lệch nguồn, người vận hành có thể đi theo quy trình sau:

1. **Ổn định pipeline:** kiểm tra cluster, broker, consumer và hệ thống nguồn; giảm tốc hoặc tạm dừng consumer nếu lỗi mang tính hệ thống.
2. **Khoanh vùng:** xác định thời điểm bắt đầu, consumer, tenant, index, schema version, partition và checkpoint bị ảnh hưởng.
3. **Bảo toàn bằng chứng:** xác nhận DLQ ghi bền vững, lưu log và metadata, không xóa hoặc chỉnh payload gốc.
4. **Chọn chiến lược:** retry lỗi tạm thời, replay DLQ có chọn lọc, đọc lại CDC hoặc full resync từ snapshot nguồn.
5. **Sửa và thử nghiệm:** sửa mapping, converter, quyền hoặc dữ liệu; kiểm tra bằng một tập event đại diện.
6. **Phục hồi có kiểm soát:** chạy canary, giới hạn tốc độ, theo dõi từng Bulk item và lưu checkpoint replay.
7. **Đối soát:** so sánh key, version, checksum, lag và DLQ còn tồn.
8. **Đóng sự cố:** ghi nguyên nhân gốc, phạm vi dữ liệu, số event replay, chênh lệch còn lại và biện pháp ngăn tái diễn.

Ví dụ pseudocode cho quyết định của consumer:

```text
result = write_event_to_elasticsearch(event)

if result.success:
    acknowledge_source_message()
else:
    category = classify(result, event)

    if category == TRANSIENT and retry_budget_available(event):
        schedule_retry_with_backoff(event)
    elif category == SYSTEMIC:
        pause_or_throttle_consumer()
        raise_operational_alert()
    else:
        persist_dlq_record(event, result, category)
        wait_until_dlq_is_durable()
        acknowledge_source_message()
```

Đây là luồng khái niệm. Trong triển khai thật, `schedule_retry` phải bảo đảm message không bị ack trước khi lịch retry được lưu bền vững; `persist_dlq_record` cần xử lý trường hợp ghi DLQ thành công nhưng ack nguồn thất bại; và Bulk API cần phân loại theo từng item thay vì một kết quả chung cho cả request.

## 13. Những sai lầm thường gặp

- **Đưa mọi lỗi vào DLQ:** lỗi cấu hình hoặc cluster down sẽ tạo ra lượng DLQ lớn và che giấu sự cố hệ thống. Hãy phân loại lỗi trước.
- **Retry vô hạn:** message lỗi có thể chiếm worker và làm nghẽn partition. Hãy đặt retry budget, backoff và giới hạn thời gian.
- **Commit offset trước khi lưu DLQ:** crash có thể làm mất message. Chỉ ack sau khi xử lý chính hoặc lưu DLQ bền vững.
- **Chỉ kiểm tra HTTP status của Bulk API:** request có thể trả thành công trong khi một số item lỗi. Hãy kiểm tra từng item.
- **Replay payload mà không giữ event ID:** có thể phá deduplication và chạy side effect nhiều lần. Hãy giữ nguyên event identity.
- **Replay event cũ lên trạng thái mới:** có thể làm document lùi version. Hãy dùng source version và quy tắc thứ tự.
- **Replay delta ngoài thứ tự:** các phép cộng dồn hoặc chuyển trạng thái có thể tạo kết quả sai. Hãy phục hồi đúng thứ tự hoặc dựng lại từ snapshot.
- **Sửa payload gốc trực tiếp:** mất bằng chứng và không thể tái hiện lỗi. Hãy lưu bản gốc, converter version và audit trail.
- **Replay toàn bộ DLQ cùng lúc:** có thể gây write rejection và ảnh hưởng luồng live. Hãy canary, rate limit và checkpoint.
- **Coi restore snapshot là đã sửa sai lệch:** snapshot có thể chứa dữ liệu sai từ trước. Hãy đối soát hoặc full resync từ nguồn chuẩn.
- **Chuyển alias khi backfill chưa bắt kịp CDC:** dữ liệu sau snapshot có thể bị thiếu. Hãy xác minh checkpoint và độ trễ trước cutover.
- **Xóa DLQ ngay sau khi gửi replay:** replay có thể thất bại sau đó. Hãy chỉ kết thúc record khi kết quả được xác nhận và audit đã lưu.

## 14. Checklist thiết kế trước khi đưa vào production

Trước khi vận hành pipeline, hãy xác nhận:

1. Lỗi nào được retry, lỗi nào chuyển DLQ và lỗi hệ thống nào khiến consumer phải dừng?
2. Retry budget, backoff, jitter, concurrency và circuit breaker được cấu hình ở đâu?
3. DLQ lưu payload gốc, event ID, source version, schema version, offset, routing, lỗi và trace ID chưa?
4. Message nguồn chỉ được ack sau khi ghi Elasticsearch thành công hoặc DLQ đã bền vững chưa?
5. Có xử lý duplicate DLQ record khi crash giữa ghi DLQ và commit offset không?
6. Replay có dry-run, canary, rate limit, checkpoint, audit và cơ chế dừng khẩn cấp không?
7. Replay có giữ nguyên event ID, document ID, source version và routing không?
8. Event delta có được phục hồi đúng thứ tự hoặc tái dựng từ snapshot không?
9. Có chiến lược full resync khi event retention hoặc checkpoint không còn đủ không?
10. Snapshot và CDC có một ranh giới nhất quán để không bỏ sót thay đổi không?
11. Index mới được kiểm tra mapping, count, key, version và checksum trước khi chuyển alias chưa?
12. DLQ có retention, phân quyền, mã hóa, cảnh báo tuổi tồn đọng và owner xử lý chưa?

Một pipeline phục hồi tốt có thể giải thích mỗi event đang ở đâu, vì sao nó thất bại, lần cuối đã thử khi nào và cách đưa nó trở lại trạng thái đúng. Kết hợp DLQ bền vững, retry có giới hạn, replay idempotent, checkpoint rõ ràng và đối soát từ nguồn chuẩn sẽ giúp Elasticsearch phục hồi sau lỗi mà không âm thầm bỏ sót hoặc làm lùi dữ liệu.
