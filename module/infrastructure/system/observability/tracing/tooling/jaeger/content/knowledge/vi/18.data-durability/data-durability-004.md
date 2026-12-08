# Ảnh hưởng của batch processor đến việc xác nhận trước khi dữ liệu được ghi

Trong Jaeger v2, trace thường đi từ ứng dụng qua OTLP receiver, các processor của OpenTelemetry Collector, exporter và cuối cùng đến trace storage. Khi thêm `batch` processor, Collector có thể trả lời thành công cho phía gửi sau khi span đã được nhận vào bộ đệm trong RAM, trong khi việc export và ghi vào storage vẫn diễn ra sau đó. Vì vậy, **OTLP request thành công không đồng nghĩa trace đã được lưu bền vững**.

Đây là một ranh giới quan trọng khi thiết kế độ bền dữ liệu. Batch giúp giảm số lần gọi exporter và cải thiện throughput, nhưng tạo ra một khoảng thời gian mà dữ liệu chỉ tồn tại trong bộ nhớ tiến trình. Nếu Collector bị OOMKilled, crash hoặc node mất điện trước khi batch được flush và ghi xuống storage, các span đã được receiver chấp nhận vẫn có thể mất. Muốn đánh giá đúng mức bảo đảm, cần phân biệt acknowledgment ở từng lớp: client, receiver, processor, exporter, queue và backend.

## 1. Đường đi của một span và các mốc xác nhận

Một pipeline traces điển hình:

```text
Ứng dụng / OpenTelemetry SDK
             |
             | OTLP Export request
             v
        OTLP receiver
             |
             | pipeline nhận telemetry
             v
     memory_limiter / filter
             |
             v
        batch processor
       [buffer trong RAM]
             |
       đủ batch hoặc timeout
             v
       storage exporter
             |
             v
       Jaeger storage
             |
             v
        Jaeger Query
```

Để phân tích độ bền, hãy đánh dấu các mốc sau:

| Mốc | Điều đã xảy ra | Điều chưa thể kết luận |
|---|---|---|
| A. Ứng dụng gửi request | SDK đã tạo payload OTLP và gửi đến receiver | Receiver chưa chắc đã nhận hoặc chấp nhận payload |
| B. Receiver trả success | Receiver và pipeline đã chấp nhận dữ liệu theo hợp đồng xử lý của chúng | Storage chưa chắc đã nhận span |
| C. Batch nhận span | Span nằm trong bộ đệm của batch processor | Dữ liệu có thể chỉ tồn tại trong RAM và chưa được export |
| D. Exporter nhận batch | Batch đã được chuyển đến exporter hoặc queue của exporter | Queue có thể vẫn nằm trong RAM; backend chưa chắc đã ghi dữ liệu |
| E. Exporter báo thành công | Exporter hoàn tất thao tác gửi theo semantics của component | Chưa chắc dữ liệu đã được replicate hoặc flush bền vững theo yêu cầu của hệ thống |
| F. Backend xác nhận ghi | Storage đã xác nhận thao tác ghi theo cấu hình backend | Mức bền vững cuối cùng còn phụ thuộc replication, fsync, quorum và chính sách backend |
| G. Jaeger Query tìm thấy trace | Dữ liệu đã có thể được truy vấn qua đường Query hiện tại | Không chứng minh mọi span của trace đều đã được nhận hoặc mọi replica đã đồng bộ |

Phản hồi OTLP thường chỉ xác nhận receiver/pipeline đã xử lý request ở mức mà component đó cam kết. Khi batch processor buffer dữ liệu bất đồng bộ, phản hồi có thể được trả trước mốc export. Không được dùng HTTP 200 hoặc gRPC success làm bằng chứng duy nhất rằng trace đã đến Elasticsearch, OpenSearch, Cassandra hoặc backend khác.

## 2. Batch processor ảnh hưởng đến acknowledgment như thế nào?

Batch processor gom nhiều span trước khi chuyển chúng xuống exporter. Nó thường flush khi đạt ngưỡng kích thước hoặc hết timeout. Trong lúc chờ, span được giữ trong bộ nhớ của Collector.

Ví dụ cấu hình:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 2s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Trong ví dụ:

- `send_batch_size` là ngưỡng kích hoạt flush khi batch đạt số phần tử tương ứng; nó không phải giới hạn tối đa cứng.
- `send_batch_max_size` đặt giới hạn tối đa cho kích thước batch khi cần chia lô.
- `timeout` cho phép flush batch chưa đạt ngưỡng sau khoảng thời gian chờ.
- `memory_limiter` giúp kiểm soát áp lực bộ nhớ, nhưng không ghi dữ liệu xuống đĩa và không biến batch thành persistent queue.

Khi batch processor đã nhận span vào buffer, upstream có thể nhận kết quả thành công trước khi exporter thực hiện thao tác ghi. Nếu export sau đó thất bại, lỗi phát sinh ở thời điểm flush và thường không thể được trả ngược về OTLP request ban đầu vì request đó đã kết thúc. Cách log, retry và xử lý lỗi phụ thuộc processor/exporter và phiên bản Collector; cần theo dõi lỗi ở phía downstream thay vì chỉ nhìn response từ ứng dụng.

## 3. Khoảng thời gian có nguy cơ mất dữ liệu

Giả sử batch có timeout 2 giây và chưa đạt ngưỡng. Một request OTLP được receiver chấp nhận ở thời điểm `t0`; batch giữ span trong RAM. Nếu tiến trình bị dừng ở `t0 + 500 ms`, span có thể chưa được gửi đến exporter.

```text
t0                 t0 + 500 ms                t0 + 2 s
|-----------------------|--------------------------|
Receiver nhận span      Collector crash           Timeout dự kiến
OTLP success            Batch chưa flush           Không xảy ra
                        Có thể mất span
```

Đây là failure window do batching. Kích thước cửa sổ không nhất thiết bằng timeout trong mọi trường hợp: batch có thể flush sớm khi đạt ngưỡng; ngược lại, downstream chậm có thể khiến dữ liệu đã flush tiếp tục chờ ở exporter hoặc queue.

Các tình huống có thể làm mất dữ liệu trong cửa sổ này:

- Container bị OOMKilled hoặc process crash.
- Pod bị xóa cưỡng chế hoặc nhận tín hiệu dừng nhưng không đủ thời gian shutdown.
- Node reboot, mất điện hoặc kernel crash.
- Deployment rollout làm process dừng trước khi flush hoàn tất.
- Batch đã flush nhưng exporter không có queue/retry phù hợp và backend đang lỗi.
- Queue chỉ nằm trong RAM bị mất khi process restart.

Batch giảm overhead ghi, nhưng bản thân nó không cung cấp durability. Muốn giảm rủi ro, cần kết hợp graceful shutdown, persistent queue nếu exporter hỗ trợ, retry có giới hạn phù hợp và backend có durability được cấu hình đúng.

## 4. Batch processor không phải persistent queue

Hai cơ chế đều có thể giữ dữ liệu tạm thời, nhưng mục đích và mức bảo vệ khác nhau:

| Cơ chế | Dữ liệu được giữ ở đâu? | Tác dụng | Rủi ro khi process crash |
|---|---|---|---|
| Batch processor | Bộ nhớ RAM | Gom span để giảm số lần export | Batch chưa flush có thể mất |
| Exporter sending queue trong RAM | Bộ nhớ RAM của exporter | Tách tốc độ nhận từ processor khỏi tốc độ gửi | Queue có thể mất khi process dừng |
| Persistent exporter queue | Storage bền vững được exporter hỗ trợ, thường qua `file_storage` | Giữ request chờ gửi qua một số lần restart | Vẫn phụ thuộc filesystem, queue implementation và mức ghi bền vững |
| Kafka | Broker và log segment được replicate theo cấu hình | Đệm phân tán, retention và replay | Phụ thuộc replication, ISR, retention, producer acknowledgment và broker health |
| Jaeger trace storage | Backend lưu trace | Phục vụ Search/Query sau khi ghi | Phụ thuộc durability/replication của backend |

Nếu batch đã chuyển dữ liệu xuống một sending queue persistent, rủi ro mất dữ liệu giảm đáng kể so với chỉ buffer trong RAM. Tuy nhiên, không phải mọi exporter đều hỗ trợ sending queue hoặc persistent storage; cấu hình chính xác phụ thuộc component. Cần kiểm tra schema và tài liệu của exporter đang dùng, đặc biệt với Jaeger storage exporter.

Không thêm các khóa `sending_queue` hoặc `retry_on_failure` vào exporter chỉ vì một ví dụ Collector khác có chúng. Nếu component không hỗ trợ các tùy chọn đó, cấu hình có thể bị từ chối hoặc không có tác dụng như kỳ vọng.

## 5. Retry giúp gì và không giúp gì?

Retry cho phép exporter thử gửi lại khi backend tạm thời không khả dụng hoặc trả lỗi có thể phục hồi. Retry hữu ích sau khi batch đã được flush, nhưng chỉ bảo vệ dữ liệu còn được giữ trong trạng thái xử lý hoặc queue.

Một cấu hình exporter Collector có hỗ trợ queue/retry có thể có dạng minh họa:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp:
    endpoint: downstream-collector:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage]
```

Ví dụ trên minh họa một exporter OTLP có hỗ trợ persistent sending queue. Nó không khẳng định `jaeger_storage_exporter` trong mọi Jaeger v2 release có cùng schema hoặc hỗ trợ cùng tùy chọn. Nếu storage exporter không hỗ trợ queue, có thể dùng một Collector trung gian với OTLP exporter/receiver và persistent queue, hoặc Kafka, rồi để tầng sau ghi Jaeger storage.

Retry có giới hạn. Khi hết `max_elapsed_time`, queue đầy hoặc backend lỗi kéo dài, dữ liệu vẫn có thể bị drop hoặc bị từ chối tùy component. Retry cũng có thể tạo duplicate nếu backend đã ghi thành công nhưng phản hồi bị mất trước khi exporter nhận được. Không mặc định retry tạo exactly-once delivery.

## 6. Phân biệt acknowledgment của OTLP với durability của storage

OTLP là giao thức truyền telemetry. Response thành công từ receiver cho biết request đã được tiếp nhận theo hợp đồng receiver/pipeline; giao thức không tự yêu cầu receiver phải đợi mọi backend flush dữ liệu xuống thiết bị lưu trữ bền vững.

Độ bền cuối cùng phụ thuộc từng lớp:

1. **SDK/exporter phía ứng dụng:** có retry khi kết nối thất bại không, queue có giới hạn không, process shutdown có flush không?
2. **Collector receiver:** request được chấp nhận khi pipeline xử lý đến đâu?
3. **Processor:** batch hoặc processor bất đồng bộ có buffer dữ liệu trong RAM không?
4. **Exporter queue:** queue ở RAM hay persistent; queue có đầy không?
5. **Storage exporter:** thành công được xác định theo response nào từ backend?
6. **Backend:** write acknowledgment có chờ replica/quorum hay chỉ xác nhận node nhận request?
7. **Query path:** dữ liệu có cần refresh/indexing trước khi tìm thấy hay không?

Một trace chưa xuất hiện trong Jaeger Search ngay sau OTLP success chưa chắc đã mất. Nó có thể đang ở batch buffer, exporter queue, Kafka hoặc đang chờ backend refresh/index. Ngược lại, OTLP success cũng không bảo đảm dữ liệu sẽ sống sót qua một crash nếu chỉ mới nằm trong RAM.

## 7. Backend xác nhận ghi ở mức nào?

Khi exporter gửi batch đến storage, backend có thể xác nhận theo các semantics khác nhau. Ví dụ:

- Elasticsearch/OpenSearch có thể xác nhận write trên primary trước khi mọi replica đã hoàn tất đồng bộ, tùy cấu hình và response semantics.
- Cấu hình `wait_for_active_shards` có thể yêu cầu số shard copy hoạt động trước khi xử lý write, nhưng không tự thay thế mọi bảo đảm về fsync hoặc disaster recovery.
- Cassandra consistency level quyết định số replica cần phản hồi cho thao tác ghi; mức consistency phải được chọn theo replication factor và mục tiêu durability.
- Backend embedded như Badger ghi vào filesystem cục bộ; khả năng phục hồi phụ thuộc volume persistence, filesystem và backup.

Không thể suy ra một mức durability thống nhất chỉ từ việc exporter trả success. Cần hiểu storage backend cụ thể, cấu hình replication/consistency, cơ chế flush và snapshot. Jaeger Query tìm thấy trace là bằng chứng hữu ích rằng dữ liệu đã được index/đọc được, nhưng không phải bài kiểm tra đầy đủ cho khả năng chịu lỗi node hoặc mất cả vùng.

## 8. Thứ tự processor và tác động đến acknowledgment

Batch thường được đặt sau các processor cần lọc hoặc biến đổi telemetry và gần exporter để gom dữ liệu đã xử lý. Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 1s
    send_batch_size: 800

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [jaeger_storage_exporter]
```

Thứ tự này giúp giới hạn bộ nhớ, loại dữ liệu nhạy cảm rồi mới gom lô. Tuy nhiên, mọi processor có thể ảnh hưởng cách dữ liệu được chấp nhận hoặc loại bỏ. Filter có thể chủ động drop span; memory limiter có thể từ chối dữ liệu khi áp lực bộ nhớ vượt ngưỡng. Những trường hợp đó khác với mất dữ liệu sau khi đã được backend xác nhận.

Nếu batch nằm trước một processor khác, downstream processor có thể nhận dữ liệu theo các batch thay vì theo request ban đầu. Hãy kiểm tra thứ tự pipeline và semantics của từng processor; không suy luận acknowledgment chỉ từ vị trí của một component trong YAML.

## 9. Graceful shutdown và Kubernetes termination

Collector thường có cơ chế shutdown các component theo lifecycle để cố gắng flush dữ liệu đang giữ. Batch processor có thể đẩy phần dữ liệu còn lại khi được shutdown đúng cách; exporter/queue cũng có thể hoàn tất các request đang xử lý. Đây là cơ chế best effort phụ thuộc phiên bản, component, thời gian shutdown và trạng thái backend, không phải cam kết chống mất dữ liệu trong mọi tình huống.

Trong Kubernetes, cần phối hợp:

- `terminationGracePeriodSeconds` đủ dài cho Collector đóng receiver, flush batch và hoàn tất export theo mục tiêu.
- Readiness/draining để Pod ngừng nhận traffic mới trước khi shutdown.
- `preStop` chỉ khi thực sự cần và phải tính thời gian hook vào grace period.
- Không dùng `kubectl delete pod --force --grace-period=0` như quy trình rollout thông thường.
- Theo dõi log shutdown, exporter queue và backend trong thời gian rollout.
- Với persistent queue, mount storage bền vững và bảo đảm chỉ một process truy cập queue directory theo yêu cầu component.

Ví dụ cấu hình Pod:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: collector
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

Đoạn này chỉ minh họa grace period và hook; không nên thêm `sleep` máy móc nếu tiến trình đã có cơ chế drain phù hợp. Chọn thời gian dựa trên kích thước batch, queue backlog, tốc độ export và timeout thực tế. Nếu backend đang down lâu hơn grace period, shutdown vẫn có thể kết thúc khi dữ liệu chưa ghi xong.

## 10. Bộ nhớ, batch size và xác suất mất dữ liệu

Batch lớn giữ nhiều span trong RAM hơn và có thể kéo dài khoảng chờ flush khi lưu lượng thấp. Batch nhỏ flush thường xuyên hơn, giảm thời gian buffer nhưng tăng số lần gọi exporter và overhead.

Ước lượng sơ bộ số span có thể nằm trong batch trong một khoảng timeout:

\[
N \approx R \times T
\]

Trong đó \(R\) là tốc độ span mỗi giây và \(T\) là timeout tính bằng giây. Đây là ước lượng lưu lượng, không phải giới hạn chính xác cho mỗi batch vì còn có ngưỡng kích thước, burst, metadata grouping và nhiều replica.

Ví dụ, với 2.000 span/giây và timeout 2 giây, có thể có khoảng 4.000 span đi vào trong một khoảng timeout nếu chưa flush theo ngưỡng. Nếu process dừng đột ngột trong thời gian này, dữ liệu đang nằm trong buffer có nguy cơ mất. Giảm timeout có thể giảm cửa sổ chờ trung bình, nhưng không loại bỏ rủi ro crash ngay sau khi receiver đã xác nhận.

Đừng tăng batch size chỉ để tăng throughput mà không tính bộ nhớ. Đừng giảm timeout cực thấp khi backend đã quá tải, vì số lần export tăng có thể làm áp lực downstream lớn hơn. Đo memory, export latency, queue utilization và storage throughput trước khi chọn giá trị.

## 11. Bảng failure window theo từng lớp

| Sự cố xảy ra ở thời điểm | Dữ liệu có thể còn ở đâu? | Rủi ro và cách giảm |
|---|---|---|
| Trước khi receiver nhận request | SDK hoặc mạng | SDK retry; theo dõi exporter phía ứng dụng |
| Receiver đang xử lý nhưng chưa trả response | Request trong tiến trình | Client có thể retry; kiểm tra idempotence/duplicate và receiver errors |
| Receiver đã trả success, batch chưa flush | RAM batch processor | Có thể mất khi crash; graceful shutdown và queue persistent phía sau không bảo vệ dữ liệu chưa rời batch |
| Batch đã flush, exporter queue chỉ ở RAM | RAM exporter queue | Có thể mất khi process restart; dùng persistent queue nếu exporter hỗ trợ |
| Exporter đang retry backend | Request/queue đang xử lý | Retry có giới hạn; theo dõi queue đầy và thời gian outage |
| Persistent queue đã ghi xuống volume | Queue storage | Có thể sống qua process restart; vẫn phụ thuộc volume, filesystem và cơ chế flush |
| Backend đã nhận write nhưng chưa replicate đủ | Backend primary/replica | Cấu hình durability/consistency phù hợp và backup |
| Backend đã ghi nhưng Query chưa thấy | Backend index/refresh path | Kiểm tra refresh/index latency; không kết luận mất dữ liệu quá sớm |

Điểm dễ bị bỏ sót: persistent exporter queue chỉ bảo vệ dữ liệu sau khi batch đã chuyển nó đến queue. Nếu batch processor là nơi giữ span cuối cùng trong RAM và Collector crash trước khi flush, queue bền vững phía exporter chưa từng nhận span để lưu.

## 12. At-least-once, at-most-once và duplicate

Trong một pipeline telemetry, semantics giao nhận là kết quả của nhiều cơ chế phối hợp:

- Nếu dữ liệu được xác nhận trước khi có bản sao bền vững và không được retry khi crash, có nguy cơ at-most-once/loss.
- Nếu exporter/consumer retry cho đến khi nhận xác nhận, một message có thể được gửi hoặc xử lý nhiều lần, tạo khả năng at-least-once và duplicate.
- Exactly-once end-to-end cần sự phối hợp giữa nguồn, queue, consumer offset và storage transaction/idempotency; không thể suy ra chỉ từ Kafka, batch hoặc OTLP response.

Với Kafka, consumer có thể đọc lại record sau rebalance hoặc crash nếu offset chưa commit; nếu storage đã ghi trước khi offset commit, lần đọc lại có thể ghi lặp. Với exporter retry, backend có thể đã nhận write nhưng response bị mất, khiến exporter gửi lại. Trace ID và span ID giúp nhận diện bản ghi logic, nhưng cách storage xử lý duplicate phụ thuộc backend và exporter.

Hãy xác định rõ ưu tiên của hệ thống: chấp nhận duplicate để giảm nguy cơ mất trace, hay giới hạn retry để tránh tăng tải khi backend lỗi. Theo dõi duplicate và exporter errors để đánh giá tác động.

## 13. Quan sát các mốc acknowledgment bằng metrics và logs

Không có một metric đơn lẻ thể hiện toàn bộ chuỗi từ OTLP request đến durable storage. Hãy ghép số liệu theo từng lớp:

| Lớp | Chỉ số hoặc log cần theo dõi | Câu hỏi |
|---|---|---|
| Ứng dụng | OTLP export success/failure, retry, queue size nếu SDK expose | SDK đã gửi và nhận phản hồi chưa? |
| Receiver | `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans` nếu có | Collector đã nhận bao nhiêu span và từ chối bao nhiêu? |
| Processor | Memory usage, refused data, batch flush/error logs nếu expose | Span còn trong buffer hay bị từ chối? |
| Exporter | `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, queue size/capacity nếu có | Dữ liệu đã được gửi đến backend hay đang retry? |
| Backend | Write latency, rejected writes, replica/consistency health, disk/heap | Storage đã xác nhận ghi ở mức nào? |
| Query | Search latency, refresh/index status và kết quả trace ID | Dữ liệu đã truy vấn được chưa? |

Tên metric và labels có thể thay đổi theo phiên bản Collector/Jaeger. Xác nhận metric thực tế được expose trong môi trường. Nếu backend exporter không expose per-span acknowledgment, kết hợp exporter logs, backend metrics và kiểm tra trace ID mẫu.

Để xác định độ trễ từ receiver đến Query, gửi trace thử có trace ID biết trước, ghi timestamp gửi, timestamp receiver accepted nếu có, exporter sent và thời điểm Search tìm thấy. Chênh lệch giữa các mốc giúp khoanh vùng buffer, export, indexing hoặc query.

## 14. Quy trình điều tra khi OTLP success nhưng trace không xuất hiện

1. Ghi lại trace ID, thời điểm gửi, service name và endpoint OTLP.
2. Kiểm tra SDK export result, retry và sampling policy.
3. Kiểm tra receiver accepted/refused metrics cùng log Collector.
4. Xác định pipeline có batch processor không; xem timeout, size threshold và trạng thái shutdown.
5. Kiểm tra exporter sent/failed, retry và queue utilization.
6. Nếu có Kafka hoặc persistent queue, kiểm tra topic/queue có record, consumer lag và oldest message age.
7. Kiểm tra storage backend write errors, capacity, authentication, index và replication health.
8. Kiểm tra Jaeger Query đang đọc đúng backend, tenant và time range.
9. Phân biệt trace chưa index/refresh với trace bị mất.
10. Nếu có crash/restart, đối chiếu thời điểm sự cố với batch timeout, exporter queue và shutdown logs.

Không chỉ tăng `timeout` hoặc `send_batch_size` khi trace bị mất. Nếu nguyên nhân là batch chưa flush, tăng timeout còn làm dữ liệu nằm trong RAM lâu hơn. Nếu nguyên nhân là backend chậm, giảm batch có thể tăng số request và làm backend quá tải hơn. Điều chỉnh phải dựa trên ranh giới nơi dữ liệu ngừng tiến triển.

## 15. Bài thực hành: chứng minh OTLP success chưa phải durable write

Thực hiện trong môi trường local/staging, với Jaeger v2 và một backend có thể kiểm tra trace:

1. Cấu hình OTLP receiver, batch processor với timeout đủ dài và Jaeger storage exporter.
2. Gửi một trace duy nhất, ghi lại trace ID và thời điểm client nhận OTLP success.
3. Trong lúc batch chưa đạt ngưỡng và chưa hết timeout, kiểm tra Jaeger Search để quan sát trace chưa xuất hiện.
4. Đợi batch flush, sau đó tìm lại trace ID và ghi thời điểm Search thấy trace.
5. Lặp lại với timeout ngắn hơn để so sánh độ trễ hiển thị.
6. Trong một lab có thể reset an toàn, gửi trace mới rồi dừng Collector đột ngột trước khi batch flush; xác nhận trace có thể không xuất hiện sau restart. Không thực hiện phép thử gây mất dữ liệu trên production.
7. Bật persistent sending queue cho một exporter hỗ trợ, mount queue directory lên volume bền vững và lặp lại thử nghiệm với dữ liệu đã được queue nhận.
8. So sánh kết quả giữa dữ liệu còn nằm trong batch RAM và dữ liệu đã ghi vào persistent queue.
9. Ghi lại receiver response, exporter metrics, queue state, backend logs và trace visibility.

Kết quả đạt yêu cầu khi chỉ ra được ít nhất ba mốc riêng: OTLP receiver chấp nhận, batch flush/export và trace xuất hiện trong Jaeger Query. Người học cần giải thích vì sao persistent queue phía exporter không bảo vệ batch chưa flush, và vì sao backend success vẫn phải được hiểu theo durability semantics của storage.

## 16. Checklist thiết kế acknowledgment và durability

- [ ] Đã xác định acknowledgment của SDK/OTLP receiver có nghĩa gì trong pipeline.
- [ ] Đã biết batch processor giữ dữ liệu trong RAM và có failure window trước flush.
- [ ] `send_batch_size`, `send_batch_max_size` và `timeout` được chọn theo tải và độ trễ mục tiêu.
- [ ] `memory_limiter` được hiểu là bảo vệ bộ nhớ, không phải persistence.
- [ ] Đã kiểm tra exporter cụ thể có hỗ trợ sending queue, retry và persistent storage không.
- [ ] Nếu dùng persistent queue, queue directory nằm trên volume bền vững và có backup/permission phù hợp.
- [ ] Đã đánh giá retry/duplicate và không giả định exactly-once end-to-end.
- [ ] Backend write acknowledgment, replication và consistency được cấu hình theo yêu cầu.
- [ ] Graceful shutdown, readiness/drain và Kubernetes grace period đã được kiểm thử.
- [ ] Có metric/log cho receiver, processor, exporter, queue, backend và Query.
- [ ] Đã thử outage/restart trong staging và đo được trace loss/visibility.
- [ ] Runbook phân biệt dữ liệu chưa flush, queue backlog, backend write failure và query/index delay.

Batch processor có thể khiến Collector xác nhận OTLP request trước khi trace được ghi vào Jaeger storage, bởi span được giữ trong buffer RAM và chỉ export khi đủ batch hoặc hết timeout. Vì thế, acknowledgment từ receiver chỉ là bằng chứng dữ liệu đã được tiếp nhận ở một lớp của pipeline. Muốn nâng mức bảo đảm, cần hiểu semantics của từng exporter/backend, dùng queue bền vững khi component hỗ trợ, cấu hình retry và storage replication phù hợp, đồng thời kiểm thử shutdown và crash. Chỉ khi theo dõi được toàn bộ mốc từ receiver đến Query mới có thể xác định chính xác dữ liệu đã được chấp nhận, đã được ghi hay vẫn còn nằm trong bộ đệm.

## Tài liệu tham khảo

- [OpenTelemetry Collector - Batch processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor)
- [OpenTelemetry Collector - Resiliency and queues](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Protocol - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector Contrib - File Storage extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
