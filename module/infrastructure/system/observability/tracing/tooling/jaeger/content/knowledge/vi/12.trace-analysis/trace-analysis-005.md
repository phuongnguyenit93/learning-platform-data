# Phân biệt lời gọi tuần tự, song song và các khoảng chờ

## Mục tiêu và bối cảnh

Một request thường thực hiện nhiều thao tác: kiểm tra dữ liệu, gọi dịch vụ khác, truy vấn database, đọc cache hoặc phát message. Khi xem trace trong Jaeger, các span được hiển thị trên timeline với thời điểm bắt đầu, kết thúc và quan hệ cha-con. Cách sắp xếp này giúp nhận ra thao tác nào chạy nối tiếp, thao tác nào chồng lấp và thời gian nào request dành để chờ.

Đọc đúng timeline quan trọng khi điều tra latency. Nếu cộng thời lượng tất cả span con, kết quả có thể lớn hơn nhiều so với thời gian request thực tế vì các nhánh song song chồng lấp. Nếu chỉ nhìn span cha dài nhất, ta có thể nhầm thời gian bao gồm các span con là thời gian xử lý nội bộ. Nếu thấy một khoảng trống giữa hai span, cũng chưa đủ để kết luận đó là network latency hay queue delay: có thể ứng dụng chưa instrument đoạn code đó.

Bài học này thuộc chương **Phân tích trace** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là dùng thời gian và quan hệ span để phân biệt lời gọi tuần tự, song song và các khoảng chờ; xác định critical path; rồi kiểm chứng giả thuyết bằng log, metric và dữ liệu của dependency.

## Cách đọc thời gian trên span

Mỗi span có thời điểm bắt đầu và thời điểm kết thúc. Thời lượng span được tính bằng hiệu giữa hai mốc này. Với span cha-con, span con thường nằm trong khoảng thời gian của span cha, nhưng không nhất thiết chiếm toàn bộ khoảng đó.

Các khái niệm cần phân biệt:

- **Start time:** thời điểm thao tác bắt đầu.
- **End time:** thời điểm thao tác hoàn tất.
- **Duration:** khoảng thời gian từ start đến end của span.
- **Parent-child:** quan hệ cấu trúc giữa thao tác bao ngoài và thao tác được gọi hoặc được thực hiện bên trong.
- **Overlap:** hai hoặc nhiều span có khoảng thời gian giao nhau.
- **Gap:** khoảng thời gian trên timeline không được span con nào mô tả trong phạm vi đang xem.
- **Critical path:** chuỗi phụ thuộc quyết định thời điểm request có thể hoàn tất.

Ví dụ, span cha bắt đầu ở 0 ms và kết thúc ở 500 ms. Hai span con lần lượt chạy từ 20 đến 100 ms và từ 120 đến 400 ms. Duration của span cha là 500 ms; tổng duration của hai span con là 360 ms. Phần thời gian còn lại có thể gồm khởi tạo, xử lý nội bộ, khoảng chờ chưa instrument hoặc các thao tác khác không xuất hiện thành span riêng.

Không nên giả định duration của span cha bằng tổng duration các span con. Span con có thể chạy song song, lồng nhau hoặc chỉ mô tả một phần công việc.

## Nhận diện lời gọi tuần tự

Lời gọi tuần tự xảy ra khi thao tác sau chỉ bắt đầu sau khi thao tác trước hoàn tất. Trên timeline, các span con thường nối tiếp nhau, ít hoặc không chồng lấp.

Ví dụ một request checkout cần xác thực giỏ hàng, kiểm tra tồn kho rồi mới tính phí:

```text
checkout-service  SERVER  POST /checkout
0 ms ------------------------------------------------------ 500 ms
  validate-cart       20 ms -------- 100 ms
  reserve-inventory                         120 ms ----------- 300 ms
  calculate-total                                             320 ms ----- 430 ms
```

Trong ví dụ, `reserve-inventory` bắt đầu sau `validate-cart`; `calculate-total` bắt đầu sau khi reserve hoàn tất. Các bước nằm trên cùng chuỗi phụ thuộc. Nếu mỗi bước tăng 50 ms, thời gian request có thể tăng gần tương ứng 50 ms cho mỗi bước nếu không có thay đổi khác.

Để xác định lời gọi có thực sự tuần tự:

1. Mở span cha của request trong Jaeger.
2. Quan sát start/end của từng span con trên timeline.
3. So sánh thời điểm kết thúc span trước với thời điểm bắt đầu span sau.
4. Kiểm tra code hoặc log để xác nhận thao tác sau phụ thuộc kết quả thao tác trước.
5. Kiểm tra retry hoặc backoff có kéo dài một span trước khi bước tiếp theo bắt đầu hay không.

Hai span nối tiếp trên timeline chưa chắc chứng minh có phụ thuộc logic. Scheduler, connection pool hoặc tải CPU có thể khiến một tác vụ được lên lịch muộn. Trace cho thấy thứ tự quan sát; code và log giúp xác định quan hệ phụ thuộc thực sự.

## Nhận diện lời gọi song song

Lời gọi song song xảy ra khi một request khởi chạy nhiều thao tác độc lập hoặc có thể thực thi đồng thời. Các span con có thời gian chồng lấp trên timeline. Request thường chỉ cần chờ nhánh hoàn tất muộn nhất hoặc một điều kiện đồng bộ cụ thể.

Ví dụ trang sản phẩm gọi pricing và recommendation song song:

```text
product-api  SERVER  GET /product
0 ms -------------------------------------------------------- 500 ms
  load-product       20 ms ---- 100 ms
  pricing                         120 ms ---------------- 350 ms
  recommendation                  125 ms ------------------------ 470 ms
```

Hai nhánh `pricing` và `recommendation` bắt đầu gần nhau và chồng lấp. Nếu ứng dụng chờ cả hai kết quả, thời gian hoàn tất bị chi phối bởi nhánh kết thúc muộn hơn, ở đây là `recommendation` tại 470 ms. Không cần cộng 230 ms của pricing với 345 ms của recommendation để tính thời gian request; chúng chạy đồng thời.

### So sánh thời gian tuần tự và song song

Giả sử hai dependency lần lượt mất 200 ms và 300 ms, bỏ qua overhead:

| Cách gọi | Thời gian hoàn tất gần đúng |
|---|---:|
| Tuần tự: gọi A rồi gọi B | 200 + 300 = 500 ms |
| Song song: gọi A và B cùng lúc, chờ cả hai | max(200, 300) = 300 ms |

Lợi ích thực tế phụ thuộc overhead tạo task, connection pool, tải CPU, network, retry và cách ứng dụng chờ kết quả. Nếu một nhánh không độc lập với nhánh khác, không thể chuyển sang chạy song song chỉ bằng cách thay API gọi mà vẫn giữ đúng logic nghiệp vụ.

### Cách đọc span anh em (sibling spans)

Các span có cùng `parent_span_id` thường là các thao tác con của cùng một span cha. Nếu chúng chồng lấp, đó là dấu hiệu của concurrency hoặc hoạt động bất đồng bộ. Tuy nhiên, sibling spans không nhất thiết được thực thi song song hoàn toàn: một span có thể khởi chạy task rồi kết thúc sớm, trong khi task con tiếp tục chạy tùy cách instrument; hoặc thời gian overlap có thể phản ánh nhiều công việc độc lập trong cùng request.

Hãy kiểm tra:

- Span có cùng parent hay chỉ cùng trace ID?
- Thời điểm bắt đầu/kết thúc có chồng lấp thực sự không?
- Parent span có đợi tất cả child hoàn tất trước khi kết thúc không?
- Các thao tác có dependency dữ liệu hay chỉ được khởi chạy cùng lúc?
- Có span link hoặc context khác thể hiện quan hệ bất đồng bộ thay vì parent-child không?

## Xác định critical path

Critical path là chuỗi thao tác và thời gian chờ quyết định thời điểm request có thể hoàn tất. Trong một nhánh tuần tự, nhiều thao tác cùng nằm trên critical path. Trong các nhánh song song mà request chờ tất cả, nhánh kết thúc muộn nhất thường quyết định thời gian hoàn tất. Một span có duration dài nhưng không nằm trên critical path có thể không làm tăng latency phản hồi.

Ví dụ:

```text
checkout  SERVER  0 ms ----------------------------------------- 900 ms
  validate-cart       20 ms ---- 90 ms
  inventory           100 ms ----------- 300 ms
  payment             110 ms -------------------------------- 850 ms
    authorize         130 ms ----------------------------- 790 ms
    db-write          160 ms -- 250 ms
  publish-event                                             860 ms -- 880 ms
```

Trong ví dụ, `payment` là nhánh chi phối request. `db-write` chỉ mất 90 ms và không giải thích toàn bộ 740 ms của nhánh payment. Cần mở span `authorize` để xem phần thời gian còn lại là chờ provider, retry, xử lý nội bộ hay khoảng trống instrumentation. `publish-event` bắt đầu sau payment và cũng nằm trên đoạn cuối của request.

Một cách thực hành là lần theo nhánh kết thúc muộn nhất từ span gốc, rồi tiếp tục đi sâu vào span con kết thúc muộn nhất trong nhánh đó. Lặp lại cho đến khi gặp thao tác có thể giải thích được hoặc đoạn thời gian không có span chi tiết. Đoạn không được instrument cần được kiểm tra bằng log, metric hoặc bổ sung instrumentation.

Không phải UI nào cũng tự tính critical path theo mọi loại quan hệ. Hãy xem timeline và các timestamp, đặc biệt khi trace có links, messaging, fan-out/fan-in hoặc clock skew.

## Phân biệt các loại khoảng chờ

Một khoảng trống giữa các span là dấu hiệu cần điều tra, không phải kết luận nguyên nhân. Có nhiều loại chờ khác nhau và mỗi loại cần tín hiệu bổ sung.

| Dấu hiệu | Khả năng | Bằng chứng cần kiểm tra |
|---|---|---|
| Khoảng trống trước khi span con đầu tiên bắt đầu | Xử lý nội bộ chưa instrument, chờ scheduler hoặc lấy connection | Log ứng dụng, profiling, thread pool và connection pool metrics. |
| Client span dài hơn nhiều so với server span tương ứng | Thời gian mạng, proxy, queue trước server instrumentation hoặc client-side overhead | Client/server timestamps, gateway/proxy metrics, DNS/connect/TLS instrumentation. |
| Producer hoàn tất sớm, consumer span bắt đầu muộn | Message chờ trong broker | Queue depth, oldest message age, enqueue/dequeue timestamp và consumer lag. |
| Span có nhiều lần thử hoặc event retry | Backoff/retry khi dependency lỗi hoặc chậm | Retry count, retry delay, status từng lần gọi và log dependency. |
| Span database bắt đầu muộn sau khi ứng dụng vào handler | Chờ connection pool, lock hoặc scheduler trước query | Pool wait metrics, database lock/wait metrics và log driver. |
| Khoảng trống dài giữa hai span con tuần tự | Code không instrument, chờ semaphore/rate limit hoặc logic nghiệp vụ | Log mốc xử lý, profiler, queue/thread metrics và source code. |
| Span con chạy xong nhưng span cha còn kéo dài | Xử lý sau dependency, serialize response, cleanup hoặc chờ nhánh khác | Các sibling spans, log và instrumentation trong phần cuối handler. |

### Chờ mạng và thời gian xử lý ở dependency

Span `CLIENT` thường bao gồm thời gian từ khi client bắt đầu thao tác đến khi nhận kết quả. Span `SERVER` ở dependency mô tả phần thời gian server instrument đã xử lý request. Client span dài hơn server span là dấu hiệu để điều tra phần chênh lệch, nhưng không phải phép đo chính xác network latency.

Phần chênh lệch có thể bao gồm DNS, kết nối TCP/TLS, proxy, truyền request/response, queue trước server instrumentation, client-side serialization hoặc thời gian sau khi server span kết thúc. Nếu cần phân tách chính xác, bổ sung instrumentation phù hợp và đối chiếu metric ở network/proxy/client.

### Chờ trong message broker

Với xử lý bất đồng bộ, producer span có thể kết thúc khi message được publish, còn consumer span chỉ bắt đầu khi worker nhận message. Khoảng giữa hai thời điểm có thể là queue delay. Trace có thể nối producer và consumer bằng propagated context hoặc span links, tùy semantic conventions và mô hình messaging.

Để xác nhận queue delay:

1. Tìm producer span và ghi nhận thời điểm publish.
2. Tìm consumer span liên quan và ghi nhận thời điểm bắt đầu xử lý.
3. Đối chiếu message timestamp, broker enqueue/dequeue timestamp và consumer lag.
4. Kiểm tra consumer concurrency, partition assignment, retry và dead-letter queue.
5. Tách queue delay khỏi thời gian xử lý trong consumer span.

Nếu context không được truyền hoặc trace bị sampling/filter, producer và consumer có thể không xuất hiện trong cùng một trace. Không kết luận broker đã mất message chỉ vì Jaeger không nối được hai span.

### Chờ do retry và backoff

Retry thường làm một thao tác mất thời gian lâu hơn dù mỗi lần gọi dependency không quá chậm. Một span client có thể bao gồm nhiều lần thử hoặc instrumentation tạo span riêng cho từng attempt. Khoảng nghỉ giữa các lần thử có thể được ghi thành event hoặc chỉ thể hiện bằng khoảng trống trên timeline.

Khi thấy retry:

- Xác định số attempt và thời lượng từng attempt.
- Tìm status/error của từng lần gọi.
- Kiểm tra backoff cố định hay exponential backoff, có jitter hay không.
- Kiểm tra retry có nằm trên critical path của request không.
- Đối chiếu retry rate với dependency error rate và tải tăng thêm.

Retry có thể làm khuếch đại tải khi dependency đang quá tải. Không chỉ tăng timeout hoặc retry count để xử lý latency mà chưa kiểm tra sức khỏe dependency.

## Khoảng trống không đồng nghĩa với network latency

Jaeger chỉ hiển thị các span đã được tạo, export, ingest và lưu. Nếu code không tạo span cho một đoạn xử lý, timeline sẽ có khoảng trống. Khoảng đó có thể là:

- Logic nghiệp vụ đồng bộ chưa được instrument.
- Thread bị chờ hoặc task đang đợi slot trong executor.
- Ứng dụng chờ connection pool, semaphore, lock hoặc rate limiter.
- Serialization/deserialization hoặc xử lý response không có span riêng.
- Span bị sampling hoặc filter loại khỏi dữ liệu.
- Context propagation bị mất nên thao tác tiếp theo không còn nằm trong trace.
- Span bị mất trên đường export/ingest/storage.

Để phân biệt, đối chiếu log timestamp, metric queue/pool, thread dump hoặc profiling. Nếu cần theo dõi đoạn code đó lâu dài, thêm custom span hoặc instrumentation phù hợp thay vì suy đoán từ khoảng trống.

## Đọc timeline trong Jaeger UI

Khi mở một trace trong Jaeger UI, có thể thực hiện theo trình tự:

1. Xác định root span và tổng duration của request.
2. Mở các span con và quan sát thanh thời gian theo trục ngang.
3. So sánh start/end để xác định span tuần tự hay overlap.
4. Nhóm sibling spans theo parent và kiểm tra các nhánh song song.
5. Tìm nhánh kết thúc muộn nhất để xác định critical path tiềm năng.
6. Mở sâu span dài để xem child spans, attributes, events, status và links.
7. Tìm khoảng trống không có span và đối chiếu log/metric để hiểu phần chưa được instrument.
8. So sánh với một trace thành công hoặc nhanh hơn của cùng operation.

Khi chọn trace để phân tích, nên lọc cùng service, operation và khoảng thời gian có sự cố. Chọn nhiều trace chậm thay vì chỉ một mẫu để tránh kết luận từ một request bất thường. So sánh cả duration và cấu trúc: cùng một operation có thể có nhánh dependency khác nhau tùy cache hit, feature flag hoặc dữ liệu đầu vào.

## Ví dụ phân tích một request có nhánh song song

Giả sử `GET /product/{id}` thực hiện ba công việc:

- Lấy thông tin sản phẩm từ catalog: 120 ms.
- Lấy giá từ pricing: 250 ms.
- Lấy đề xuất từ recommendation: 420 ms.

Catalog chạy trước vì cần xác nhận sản phẩm; sau đó pricing và recommendation chạy song song. Thời gian gần đúng:

```text
product-api       0 ms ------------------------------------------ 600 ms
catalog           20 ms -------- 140 ms
pricing                              150 ms ---------------- 400 ms
recommendation                       155 ms --------------------------- 575 ms
```

Nếu request phải chờ cả pricing và recommendation, nhánh recommendation là nhánh chậm hơn. Cần xác định vì sao recommendation mất 420 ms: span con có thể cho thấy remote model service, cache, database hoặc đoạn xử lý nội bộ.

Nếu nghiệp vụ cho phép trả response mà không chờ recommendation, có thể xem xét trả kết quả catalog/pricing trước và tải recommendation bất đồng bộ. Đây là quyết định thiết kế sản phẩm và consistency, không chỉ là thay đổi tracing. Trace cung cấp dữ liệu về chi phí latency của từng nhánh để đội kỹ thuật và sản phẩm đánh giá trade-off.

## Ví dụ phân tích một request có khoảng chờ tuần tự

Giả sử checkout trace cho thấy:

```text
checkout             0 ms ----------------------------------------- 1000 ms
validate             20 ms --- 80 ms
reserve              350 ms -------- 520 ms
charge               700 ms -------------------------- 950 ms
```

Khoảng trống từ 80 đến 350 ms và từ 520 đến 700 ms chưa được span con giải thích. Không thể kết luận ngay đó là network delay. Các khả năng gồm:

- Code kiểm tra điều kiện hoặc tính toán nội bộ chưa instrument.
- Request chờ connection pool trước khi gọi reserve.
- Ứng dụng chờ lock hoặc semaphore.
- Có một dependency call chưa được instrument.
- Một task được submit vào executor và chờ worker rảnh.

Hãy thêm log mốc hoặc span nội bộ ở các ranh giới quan trọng, rồi đối chiếu thread/connection pool metrics. Nếu sau khi instrument phát hiện khoảng 270 ms là thời gian chờ pool, giải pháp sẽ khác hoàn toàn so với việc dependency reserve mất 270 ms trên mạng.

## Clock skew và timestamp giữa nhiều máy

Các span ở nhiều service được ghi timestamp trên các máy khác nhau. Nếu đồng hồ hệ thống lệch, span con có thể hiển thị bắt đầu trước span cha hoặc có quan hệ thời gian không hợp lý. Sai lệch này thường rõ hơn khi thao tác ngắn hoặc khi các span sát nhau.

Khi phân tích:

- Đồng bộ thời gian node/container host bằng cơ chế thời gian của nền tảng.
- Không suy luận thứ tự nhân quả chỉ từ chênh lệch vài millisecond nếu clock chưa đáng tin.
- Dùng parent-child, trace context và event timestamps cùng với timeline.
- Kiểm tra cơ chế clock skew adjustment của phiên bản Jaeger đang chạy nếu UI cung cấp.
- Với client/server span, so sánh timestamp và duration nhưng lưu ý hai máy có thể lệch giờ.

Clock skew không phải lúc nào cũng giải thích được duration bất thường. Duration của một span thường được tính trong cùng tiến trình, nhưng so sánh thời gian tuyệt đối giữa hai tiến trình chịu ảnh hưởng đồng hồ riêng.

## Những giới hạn của việc suy luận từ trace

Trace mô tả những gì instrumentation đã ghi lại và pipeline đã giữ lại. Một trace không nhất thiết chứa mọi thao tác hoặc mọi request:

- Sampling có thể loại toàn bộ trace hoặc một số dữ liệu trước khi tới Jaeger.
- Filter processor có thể loại span và làm quan hệ parent-child bị đứt.
- Instrumentation tự động có thể không bao phủ mọi thư viện hoặc đoạn code.
- Context propagation có thể thất bại qua thread pool, Reactor hoặc message broker.
- Storage retention có thể xóa trace cũ.
- Các span song song có thể chồng lấp và không thể cộng duration như các bước tuần tự.

Khi một span không xuất hiện, không thể kết luận thao tác chưa xảy ra. Hãy kiểm tra sampling, instrumentation, exporter, Collector pipeline và storage trước khi đưa ra kết luận.

## Quy trình điều tra latency bằng trace

1. **Xác định phạm vi:** chọn service, operation, environment và khoảng thời gian mà metric cho thấy latency tăng.
2. **Chọn trace đại diện:** lấy một số trace chậm, trace bình thường và trace lỗi của cùng operation.
3. **Đọc root span:** ghi lại tổng duration và các thuộc tính request an toàn.
4. **Phân loại quan hệ:** xác định các span tuần tự, sibling spans chồng lấp, links và nhánh bất đồng bộ.
5. **Tìm critical path:** lần theo nhánh phụ thuộc hoàn tất muộn nhất.
6. **Phân rã khoảng chờ:** kiểm tra client/server, queue, retry, connection pool, executor và đoạn chưa instrument.
7. **Đối chiếu tín hiệu khác:** dùng log theo trace/span ID, metric dependency, queue depth, pool utilization và profiling.
8. **Kiểm chứng giả thuyết:** so sánh nhiều trace, kiểm tra phiên bản triển khai và thay đổi cấu hình.
9. **Ghi kết luận có bằng chứng:** nêu span, khoảng thời gian, dependency và tín hiệu xác nhận; tách rõ điều quan sát được với giả thuyết chưa kiểm chứng.

## Checklist đọc lời gọi và khoảng chờ

- [ ] Đã xác định root span và duration toàn request.
- [ ] Đã nhóm span theo parent để nhận diện sibling spans.
- [ ] Đã phân biệt span tuần tự với span chồng lấp.
- [ ] Không cộng duration của các span chạy song song để tính wall-clock latency.
- [ ] Đã xác định critical path tiềm năng và nhánh kết thúc muộn nhất.
- [ ] Đã kiểm tra client/server span trước khi kết luận về network latency.
- [ ] Đã kiểm tra producer/consumer và broker metrics khi nghi queue delay.
- [ ] Đã kiểm tra retry, backoff, connection pool và executor khi có khoảng chờ.
- [ ] Không xem khoảng trống không instrument là bằng chứng chắc chắn của một loại chờ.
- [ ] Đã xem xét clock skew giữa các tiến trình.
- [ ] Đã đối chiếu log, metric hoặc profiling và so sánh nhiều trace.

## Ghi nhớ

Lời gọi tuần tự thường xuất hiện nối tiếp trên timeline; lời gọi song song có các span chồng lấp. Khi request chờ nhiều nhánh song song, nhánh hoàn tất muộn nhất thường chi phối latency. Không cộng duration của các nhánh chồng lấp để tính thời gian toàn request.

Khoảng trống giữa các span có thể là xử lý chưa instrument, chờ executor/connection pool/lock, queue delay, network/proxy overhead hoặc dữ liệu bị sampling/filter. Hãy xem client/server span, producer/consumer, retry và metric của dependency để phân loại. Trace giúp tìm critical path và khoanh vùng; log, metric, profiling và kiểm tra code giúp xác nhận nguyên nhân.

## Tài liệu tham khảo

- [Jaeger – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): xem trace, span và timeline trong Jaeger UI.
- [Jaeger – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): mô hình trace backend, ingest và query.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, parent-child, links và thời gian span.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): SpanContext, SpanKind, links, events và vòng đời span.
- [OpenTelemetry Semantic Conventions – HTTP](https://opentelemetry.io/docs/specs/semconv/http/): thuộc tính và quan hệ span client/server.
- [OpenTelemetry Semantic Conventions – Messaging](https://opentelemetry.io/docs/specs/semconv/messaging/): producer/consumer, context propagation và links cho messaging.
