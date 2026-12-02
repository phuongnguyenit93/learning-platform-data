# Kiểm tra tương thích giữa phiên bản hàm, cấu hình và nguồn sự kiện

> **Chương: Triển khai Serverless.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào triển khai serverless: kiểm tra phiên bản function, runtime configuration và event source có thể phối hợp an toàn trong cùng một release hay không.

## 1. Vì sao phải kiểm tra cả ba thành phần?

Một serverless function không hoạt động độc lập. Kết quả xử lý phụ thuộc ít nhất ba phần:

- **Function version:** code, runtime, dependency, handler, memory, timeout và logic xử lý.
- **Configuration:** environment variables, secret references, feature flags, IAM permissions, concurrency và các tham số vận hành.
- **Event source:** loại trigger, event schema, delivery semantics, batch size, retry, filtering, ordering, concurrency và destination khi xử lý thất bại.

Một function mới có thể chạy tốt khi gọi trực tiếp nhưng lỗi khi nhận event thật vì producer đã đổi schema, trigger gửi batch lớn hơn, IAM không còn quyền đọc object hoặc retry tạo side effect trùng. Ngược lại, event source có thể gửi đúng dữ liệu nhưng function mới đọc nhầm config, dùng secret đã hết hạn hoặc giả định sai thứ tự event.

Ví dụ:

1. Function v1 nhận event đơn có trường \`customerId\`.
2. Producer bắt đầu phát event v2 với \`customer.id\` và thêm trường \`currency\`.
3. Function v2 đã được triển khai nhưng event source mapping vẫn trỏ tới v1.
4. Nếu v1 không hiểu schema mới, message bắt đầu retry hoặc bị đưa vào DLQ.
5. Khi rollback alias về v1, các event v2 vẫn còn trong queue và tiếp tục được giao cho function cũ.

Vì vậy, release serverless phải xác minh **tổ hợp function + config + event contract + trigger settings**, không chỉ kiểm tra code đã deploy thành công.

## 2. Mô hình tương thích tổng thể

Một luồng event điển hình:

~~~text
Producer / upstream service
          |
          v
 Event schema + envelope
          |
          v
 Event source
 Queue / Stream / HTTP / Schedule / Object event
          |
          v
 Trigger / event source mapping
          |
          v
 Function version or alias
          |
          +----> Runtime configuration / secrets
          |
          +----> IAM identity / downstream permissions
          |
          v
 Business processing + side effects
          |
          +----> Database / API / object store
          |
          +----> Retry / DLQ / failure destination
~~~

Trước khi phát hành, kiểm tra từng mối nối:

| Mối nối | Câu hỏi tương thích |
| --- | --- |
| Producer → Event source | Producer có gửi đúng envelope, schema và content type không? |
| Event source → Trigger | Trigger có hỗ trợ loại event, batch, filter và delivery mode này không? |
| Trigger → Function | Payload thực tế có đúng định dạng function mong đợi không? |
| Function → Config | Tất cả key bắt buộc, kiểu dữ liệu và default có hợp lệ không? |
| Function → Secret/IAM | Function có quyền và credential hợp lệ để truy cập dependency không? |
| Function → Downstream | Request/API contract, timeout và idempotency có tương thích không? |
| Function → Retry/DLQ | Lỗi được retry, ack, checkpoint hoặc chuyển DLQ đúng semantics không? |

## 3. Phân biệt function version, alias và event source configuration

Nhiều nền tảng serverless hỗ trợ version bất biến hoặc deployment slot. Tên gọi và semantics khác nhau theo nhà cung cấp; cần kiểm tra tài liệu của nền tảng đang dùng.

| Thành phần | Vai trò | Thay đổi thường gặp |
| --- | --- | --- |
| Function version | Định danh một bản code/runtime đã publish | Handler, dependency, runtime, memory, timeout |
| Alias/slot/stage | Tên ổn định trỏ tới version hoặc deployment target | Chuyển traffic, promotion, rollback |
| Runtime configuration | Giá trị ứng dụng đọc khi chạy | Environment variables, feature flags, secret references |
| Event source mapping/trigger | Kết nối nguồn sự kiện với function | Batch size, polling, filter, retry, concurrency |
| Event schema/contract | Định nghĩa payload và semantics | Field, type, enum, event version, required/optional |
| Execution identity | Quyền function dùng khi xử lý | Role, policy, workload identity, resource permission |

Không nên gom tất cả vào một “function version”. Một số nền tảng snapshot một phần cấu hình vào published version; các tham số trigger, alias routing hoặc secret resolution có thể được quản lý riêng. Release record cần ghi nhận đúng những gì nền tảng thực sự version hóa.

### 3.1. Version bất biến giúp rollback có kiểm soát

Một function version bất biến giúp xác định chính xác code đã chạy. Alias hoặc stage có thể là điểm gọi ổn định để:

- Chuyển dần traffic sang version mới.
- Giữ nguyên endpoint/trigger reference.
- Chuyển lại version trước nếu gate thất bại.
- Tách tên logic của function khỏi version cụ thể.

Tuy nhiên, chuyển alias không làm event đã xử lý biến mất, không đảo side effect và không tự thay đổi schema trong queue/stream. Các event đang chờ vẫn phải tương thích với version mà alias trỏ tới sau rollback.

## 4. Event contract: payload và ý nghĩa nghiệp vụ

Event contract không chỉ là cấu trúc JSON. Nó bao gồm:

- Tên event và phiên bản schema.
- Ý nghĩa của từng field.
- Required, optional, nullable và default.
- Kiểu dữ liệu, đơn vị đo, timezone và format.
- Enum và state transition hợp lệ.
- Event ID, aggregate/entity ID và correlation ID.
- Thời điểm xảy ra so với thời điểm phát/nhận.
- Quy tắc ordering, duplicate và replay.
- Chính sách tương thích khi thêm/bỏ field.

Hai payload có cùng tên field nhưng khác semantics vẫn không tương thích. Ví dụ \`amount\` trước đây tính theo đồng, phiên bản mới đổi sang đơn vị nhỏ nhất của tiền tệ mà không đổi tên hoặc schema version. Function vẫn parse được nhưng có thể tạo giao dịch sai.

### 4.1. Event envelope minh họa

~~~json
{
  "id": "evt-10001",
  "type": "order.paid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T09:15:00Z",
  "producer": "checkout-api",
  "correlationId": "corr-781",
  "data": {
    "orderId": "ord-1001",
    "customer": {
      "id": "cus-201"
    },
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Đây là event mẫu. Hệ thống thực tế cần định nghĩa rõ \`amount\` dùng đơn vị nào, \`occurredAt\` có timezone nào, \`id\` có ổn định khi retry hay không và schema version được quản lý ở đâu.

### 4.2. Thêm field và bỏ field

| Thay đổi schema | Rủi ro | Cách triển khai thường dùng |
| --- | --- | --- |
| Thêm field optional | Consumer cũ có thể bỏ qua nếu tolerant reader | Thêm trước, xác minh consumer, sau đó producer mới gửi |
| Thêm field required | Consumer cũ không có giá trị để xử lý | Default có semantics rõ hoặc versioned event |
| Đổi tên field | Consumer cũ có thể không tìm thấy field | Giai đoạn dual-write/dual-read, sau đó deprecate field cũ |
| Đổi kiểu dữ liệu | Parse/runtime error hoặc sai giá trị | Tạo field mới hoặc schema version mới |
| Xóa field | Consumer cũ có thể phụ thuộc field | Ngừng phát, đo usage, đợi hết retention/replay window rồi mới xóa |
| Thêm enum value | Consumer exhaustive switch có thể fail | Consumer phải xử lý unknown value hoặc version event |
| Đổi semantics | Lỗi nghiệp vụ dù parse thành công | Contract version mới và kiểm thử consumer |

### 4.3. Tolerant reader có giới hạn

Consumer có thể bỏ qua field không biết, nhưng không nên bỏ qua field ảnh hưởng tới tiền, quyền, trạng thái hoặc tính toàn vẹn. Với enum chưa biết, cần chọn hành vi an toàn: từ chối có kiểm soát, quarantine hoặc route tới handler tương thích; không tự đoán trạng thái.

## 5. Delivery semantics của từng loại event source

Không thể dùng một chính sách retry/ordering chung cho mọi trigger. Phải xác định nguồn sự kiện thực tế và semantics mà nền tảng cam kết.

| Nguồn | Cách giao event thường gặp | Điều cần xác minh |
| --- | --- | --- |
| Queue | Thường có thể giao ít nhất một lần | Duplicate, visibility/lease timeout, ack/delete, retry và DLQ |
| Stream | Theo partition/shard hoặc sequence | Ordering, checkpoint/offset, retry blocking, replay và retention |
| HTTP/API | Invocation đồng bộ hoặc bất đồng bộ tùy cấu hình | Status/response contract, timeout, retry của caller/gateway |
| Object storage | Event thông báo object create/update/delete | Duplicate, version ID, object key encoding, event ordering |
| Scheduler/cron | Event theo lịch | Missed run, duplicate invocation, timezone, overlap và idempotency |
| Pub/Sub/event bus | Theo subscription/filter/delivery policy | Retry, ack deadline, ordering key, dead-letter và fan-out |
| Database change stream | Thay đổi row/document hoặc transaction log | Resume token, schema evolution, ordering và snapshot boundary |

Một nền tảng có thể cung cấp semantics khác nhau tùy dịch vụ và cấu hình. Ví dụ queue, stream và event bus không nhất thiết có cùng cơ chế ack, retry hoặc checkpoint. Đọc contract của trigger cụ thể thay vì suy ra từ tên “event-driven”.

## 6. Queue trigger: batch, retry và visibility timeout

Với queue, function có thể nhận nhiều message trong một invocation. Một lỗi ở một message có thể khiến cả batch được retry nếu trigger không hỗ trợ hoặc chưa cấu hình partial batch response.

Kiểm tra:

- Batch size và maximum batching window.
- Thời gian function timeout so với visibility/lease timeout.
- Số lần receive/retry tối đa.
- Partial batch failure semantics.
- Dead-letter queue/redrive policy.
- Message retention và replay window.
- Message group/order key nếu queue hỗ trợ ordering.
- Idempotency key cho mỗi business operation.

### 6.1. Partial batch failure

Giả sử một batch có 10 message và message thứ 7 lỗi:

- Nếu function báo invocation thất bại cho cả batch, nhiều message đã xử lý thành công có thể được giao lại.
- Nếu trigger hỗ trợ partial batch response, function có thể báo cụ thể message chưa xử lý thành công.
- Nếu message được ack/delete quá sớm trước khi side effect commit, có thể mất công việc.

Function phải chỉ xác nhận message thành công sau khi xử lý và lưu state cần thiết theo contract. Với partial failure, cần kiểm thử chính xác định dạng response và hành vi của event source mapping.

### 6.2. Timeout và retry

Một nguyên tắc cần kiểm tra là thời gian function xử lý batch phải nằm trong giới hạn timeout của invocation và phù hợp với visibility/lease của queue. Nếu visibility timeout hết trước khi xử lý xong, message có thể được giao lại khi invocation trước vẫn đang chạy.

Không đặt timeout bằng cách đoán. Dùng thời gian xử lý p95/p99, batch size, cold start, downstream latency và retry margin; xác minh giới hạn theo dịch vụ queue cụ thể.

### 6.3. DLQ không phải nơi bỏ quên message

DLQ cần có:

- Owner và cảnh báo theo tuổi/số lượng message.
- Quy trình phân loại lỗi dữ liệu, code, permission và dependency.
- Công cụ inspect payload an toàn.
- Quy tắc redrive/replay và kiểm tra idempotency.
- Retention phù hợp.
- Schema compatibility khi redrive message cũ vào function mới.

Một message trong DLQ có thể mang schema cũ hoặc chứa dữ liệu nhạy cảm. Không replay hàng loạt trước khi kiểm tra consumer version và downstream side effect.

## 7. Stream trigger: ordering, checkpoint và replay

Với stream, function thường đọc theo shard/partition và lưu checkpoint hoặc offset. Cách xử lý lỗi có thể ảnh hưởng đến các event sau trong cùng shard/partition.

Kiểm tra:

- Partition/shard key và ordering guarantee.
- Checkpoint/offset được commit khi nào.
- Function có dừng shard khi một record lỗi không?
- Retry có thể block record tiếp theo bao lâu?
- Có hỗ trợ bisect batch hoặc giới hạn retry không?
- Có thể khởi động lại từ timestamp/sequence nào?
- Retention có đủ dài cho quá trình rollback/repair không?
- Parallelization factor hoặc concurrency có làm thay đổi thứ tự xử lý không?

### 7.1. Event cũ có thể được replay sau rollback

Nếu version mới đã xử lý một phần stream rồi thất bại, khi chuyển về version cũ:

- Checkpoint có thể đã tiến qua một số record.
- Record lỗi có thể được retry hoặc replay.
- Record cũ có thể còn trong retention.
- Downstream có thể đã nhận side effect từ version mới.

Vì vậy, version cũ phải hiểu các event có thể được giao lại trong khoảng retention. Nếu không, giữ checkpoint/replay plan và roll-forward consumer tương thích thay vì rollback mù.

## 8. HTTP/API trigger và synchronous invocation

HTTP trigger thường có client chờ response. Tương thích cần xem cả request lẫn response:

- Method, path, header, content type.
- Required/optional field và validation error.
- Status code và response body.
- Authentication/authorization.
- Timeout ở client, gateway và function.
- CORS, payload size và streaming response nếu có.
- Retry của client/gateway và idempotency.
- Rate limit và concurrency.

Nếu function mới đổi response từ 200 sang 202 hoặc thay cấu trúc body, client hiện tại có thể lỗi dù function health endpoint vẫn đạt.

### 8.1. Đồng bộ và bất đồng bộ

Invocation đồng bộ trả kết quả cho caller. Invocation bất đồng bộ có thể chỉ xác nhận đã nhận event, sau đó function xử lý nền. Hai chế độ có semantics lỗi khác nhau:

- Với sync, caller có thể retry khi timeout hoặc 5xx.
- Với async, nền tảng có thể retry và gửi failure destination sau một số lần.
- Một timeout không chứng minh function chưa tạo side effect.

Không retry một request tạo payment/order nếu chưa có idempotency key hoặc cách query trạng thái giao dịch.

## 9. Object storage, scheduler và event bus

### 9.1. Object storage trigger

Function xử lý object cần kiểm tra:

- Bucket/container và prefix/suffix filter.
- Object key encoding và ký tự đặc biệt.
- Object version ID và overwrite semantics.
- Event có thể duplicate hoặc đến không theo thứ tự.
- Object có còn tồn tại khi function xử lý không?
- Quyền đọc object và metadata.
- Kích thước file, multipart upload và format.

Nếu event chỉ chứa key, function có thể đọc object đã bị overwrite sau lúc event phát. Nếu nghiệp vụ cần đúng nội dung tại thời điểm event, dùng version ID hoặc immutable object key.

### 9.2. Scheduler trigger

Kiểm tra:

- Timezone và daylight saving behavior nếu áp dụng.
- Lịch có thể chạy trùng hoặc chạy muộn không?
- Có missed invocation khi platform outage không?
- Hai invocation có thể overlap không?
- Job có cần lock/lease hoặc idempotency key theo kỳ không?
- Thay đổi lịch có làm chạy lại kỳ cũ không?

Không giả định mỗi lịch chỉ tạo đúng một invocation. Job cần nhận biết business period và chống xử lý trùng.

### 9.3. Event bus và fan-out

Một event có thể được gửi tới nhiều subscription. Thay schema producer có thể ảnh hưởng consumer mà nhóm phát hành không trực tiếp quản lý.

Trước khi thay đổi:

- Kiểm tra registry/schema contract.
- Liệt kê consumer/subscription đang active.
- Xác định consumer cũ còn trong retention/replay window.
- Dùng versioned event type hoặc additive change.
- Có test contract cho các consumer quan trọng.
- Theo dõi delivery failure theo subscription.

## 10. Runtime configuration phải tương thích với function version

Function version mới có thể yêu cầu key cấu hình mới, kiểu dữ liệu mới hoặc secret mới. Cấu hình thiếu có thể làm function fail ngay khi khởi chạy hoặc chỉ lỗi khi một nhánh event hiếm được gọi.

Mỗi config key nên có:

- Tên, kiểu dữ liệu, đơn vị và range.
- Bắt buộc hay optional.
- Default có semantics rõ.
- Phiên bản function bắt đầu yêu cầu.
- Môi trường/region được phép dùng.
- Nguồn config và revision.
- Có cần restart/redeploy hay hỗ trợ reload.

### 10.1. Compatibility matrix cho config

| Function | Config cũ | Config mới | Kết quả cần xác minh |
| --- | --- | --- | --- |
| v1 | Supported | Supported nếu giữ key cũ | Có thể rollback v1 khi config mới được promote |
| v2 | Supported trong giai đoạn migration | Supported | Candidate chính |
| v1 | Thiếu key v1 cần | Không hỗ trợ | Rollback có thể fail |
| v2 | Thiếu key mới bắt buộc | Không hỗ trợ | Không được promote |

Không xóa config key cũ trong cùng release đầu tiên cần key mới nếu alias/trigger vẫn có thể gọi function cũ.

### 10.2. Expand-migrate-contract cho config

1. Thêm key mới, giữ key cũ.
2. Deploy function có thể đọc cả hai.
3. Chuyển config source sang key mới.
4. Xác minh mọi version đang được gọi đều hoạt động.
5. Chờ hết rollback window và event retention/replay window cần thiết.
6. Xóa key cũ trong một release sau.

Nếu config là environment variable được snapshot vào function version, hãy publish version mới sau khi cập nhật config và ghi rõ revision thực tế.

## 11. Secret, IAM và quyền của event source

Function version có thể chạy với execution role hoặc workload identity. Event source mapping có thể cần quyền poll/consume; function có thể cần quyền đọc object, ghi database hoặc publish event.

Phân biệt hai phía:

- **Trigger/source permission:** nền tảng hoặc mapping được phép đọc event từ queue/stream/bucket.
- **Function execution permission:** code được phép gọi downstream và đọc secret.

Kiểm tra:

- Role/identity đúng môi trường.
- Trust policy cho phép đúng service/trigger.
- Resource ARN/namespace/bucket/topic đúng phạm vi.
- Secret reference đang active và còn hạn.
- KMS/key policy cho phép decrypt nếu cần.
- Quyền mới đã có hiệu lực ở thời điểm function bắt đầu xử lý.
- Permission cũ không bị xóa trước khi version cũ ngừng chạy.

Một release có thể pass unit test nhưng fail production vì IAM policy chưa được cập nhật. Test quyền bằng identity thật trong staging hoặc môi trường kiểm thử tương đương; không nhúng credential dài hạn vào payload event.

## 12. Trigger configuration cũng là một phần của release

Ngoài code và config, các thuộc tính event source mapping có thể làm thay đổi đáng kể hành vi:

- Batch size và batching window.
- Maximum concurrency/reserved concurrency.
- Polling/scaling configuration.
- Filter criteria.
- Retry limit và event age limit.
- DLQ hoặc on-failure destination.
- Bisect batch và partial batch response.
- Starting position/checkpoint.
- Enable/disable state của mapping.

Thay đổi batch size từ 1 lên 100 có thể làm function chạm memory/timeout dù code không đổi. Tăng concurrency có thể vượt database connection limit. Thay filter có thể khiến một loại event không còn được xử lý.

### 12.1. Kiểm tra capacity end-to-end

Đánh giá:

- Function concurrency tối đa.
- Queue/stream throughput và backlog.
- Downstream connection pool/rate limit.
- Batch processing duration.
- Memory và ephemeral storage.
- Cold start và runtime initialization.
- Thời gian retry và backlog recovery.

Không tăng trigger concurrency chỉ để xóa backlog nếu downstream chưa đủ capacity. Điều đó có thể biến một backlog có thể kiểm soát thành sự cố database hoặc API.

## 13. Version routing, alias và progressive delivery

Với nền tảng hỗ trợ version/alias hoặc deployment stage, có thể triển khai:

1. Publish function version mới bất biến.
2. Gắn config và permission phù hợp.
3. Chạy test trực tiếp candidate bằng payload đại diện.
4. Chuyển một phần invocation sang candidate nếu nền tảng hỗ trợ weighted routing.
5. Quan sát error, latency, throttling và business outcome.
6. Promotion alias/trigger sang version mới khi gate đạt.

### 13.1. Canary cho invocation đồng bộ

Với HTTP/API hoặc invocation sync có routing layer hỗ trợ:

- Chọn cohort theo user/tenant/region/header.
- Gắn version vào log/trace.
- Giữ stable control group.
- So business outcome và error/latency.
- Tăng traffic theo bước có giới hạn.

Không giả định mọi serverless platform đều hỗ trợ chia traffic theo alias cho mọi loại trigger. Xác minh trigger có gọi alias/stage hay gọi version/function ARN trực tiếp.

### 13.2. Canary cho queue/stream

Queue và stream có semantics khác HTTP. Không tự ý gắn hai consumer độc lập vào cùng nguồn chỉ để chia 10/90, vì có thể tạo:

- Mỗi consumer nhận cùng message (nếu dùng subscription/group khác).
- Cạnh tranh hoặc thay đổi partition ownership.
- Ordering bị phá vỡ.
- Side effect trùng.
- Checkpoint/offset không nhất quán.

Các cách kiểm soát candidate có thể gồm:

- Shadow copy/test topic nếu event có thể sao chép an toàn.
- Filter cohort theo key/tenant.
- Versioned queue/topic và controlled producer routing.
- Weighted alias nếu nền tảng hỗ trợ và semantics đã được xác minh.
- Replay một tập event đã ẩn danh hoặc synthetic trong môi trường cô lập.

Chọn cách phù hợp với queue/stream cụ thể và không để shadow consumer tạo side effect production.

## 14. Rollback serverless không hoàn tác event đã xử lý

Khi rollback alias hoặc stage về version cũ:

- Invocation mới có thể đi tới version cũ.
- Invocation đang chạy có thể vẫn hoàn tất ở version mới.
- Message retry có thể được giao lại cho version cũ.
- Event đang chờ trong queue/stream không tự đổi schema.
- Side effect mà version mới đã tạo vẫn tồn tại.
- Checkpoint/offset có thể đã tiến lên.

Do đó rollback function version cần kiểm tra:

1. Version cũ có hiểu event mới đang chờ không?
2. Config cũ có còn hợp lệ và secret còn active không?
3. IAM permission của version cũ có đủ không?
4. Trigger retry/timeout/batch có tương thích không?
5. Event đã xử lý một phần có thể bị giao lại không?
6. Side effect có idempotency hoặc reconciliation không?
7. Checkpoint/offset có thể tiếp tục an toàn không?

Nếu câu trả lời chưa rõ, pause trigger/promotion theo runbook, bảo toàn event và điều tra trước khi chuyển alias.

### 14.1. In-flight invocation

Chuyển alias không nhất thiết dừng invocation đang chạy. Một invocation dài có thể tiếp tục dùng version/config đã resolve lúc bắt đầu. Hãy kiểm tra platform semantics, timeout tối đa và thời gian drain trước khi thu hồi permission hoặc secret mà invocation đó cần.

### 14.2. Queue backlog sau rollback

Backlog có thể chứa event được tạo trong lúc version mới đã phát hành. Nếu producer đã chuyển schema, function cũ có thể không xử lý được backlog. Có ba lựa chọn:

- Duy trì consumer tương thích với cả schema cũ và mới.
- Transform/re-enqueue event qua bước migration có audit.
- Roll-forward consumer để xử lý schema mới.

Không xóa backlog hoặc replay toàn bộ mà không xác minh duplicate và side effect.

## 15. Idempotency và side effect

Event source có thể giao lại event. Function phải được thiết kế để cùng một business event không tạo side effect trùng.

Các kỹ thuật:

- Event ID ổn định.
- Idempotency key theo business operation.
- Conditional write/unique constraint.
- Inbox/outbox pattern.
- Deduplication store có retention phù hợp.
- State machine kiểm soát chuyển trạng thái.
- Reconciliation với external provider.

Ví dụ pseudocode:

~~~typescript
async function handleOrderPaid(event) {
  const key = event.id;

  const claimed = await idempotencyStore.claim(key);
  if (!claimed) {
    return { status: "duplicate_ignored" };
  }

  try {
    await ledger.recordPayment({
      orderId: event.data.orderId,
      amount: event.data.amount,
      currency: event.data.currency,
      idempotencyKey: key
    });
    await idempotencyStore.complete(key);
    return { status: "processed" };
  } catch (error) {
    await idempotencyStore.releaseOrMarkRetryable(key);
    throw error;
  }
}
~~~

Đây là pseudocode. Việc claim, commit ledger và đánh dấu complete phải được thiết kế để tránh khoảng hở gây mất event hoặc duplicate side effect. Nếu không thể dùng transaction chung, cần state machine/inbox pattern và recovery cho trạng thái pending.

## 16. Compatibility test matrix

Trước release, kiểm tra nhiều tổ hợp thay vì chỉ test version mới với event mới.

| Function | Event schema cũ | Event schema mới | Config cũ | Config mới |
| --- | --- | --- | --- | --- |
| v1 | Phải đạt | Phải đạt nếu v1 còn nhận event mới | Phải đạt | Phải đạt nếu rollback target dùng config mới |
| v2 | Phải đạt trong migration window | Phải đạt | Phải đạt nếu cần rollback config | Phải đạt |

Không phải mọi ô đều cần được hỗ trợ vô thời hạn. Ghi rõ compatibility window và điều kiện loại bỏ:

- v1 nhận schema v1/v2 trong giai đoạn producer migration.
- v2 nhận schema v1/v2 trong giai đoạn consumer migration.
- Config cũ/new có key tương thích cho version đang được gọi.
- Trigger cũ/new có retry, batch và permission hợp lệ.

### 16.1. Test các tình huống biên

- Field optional bị thiếu.
- Field mới có giá trị null.
- Enum không nhận diện.
- Timestamp ngoài thứ tự.
- Event trùng ID.
- Event đến muộn hoặc replay.
- Payload sai schema/oversized.
- Batch có một record lỗi.
- Downstream timeout sau khi side effect có thể đã commit.
- Secret hết hạn hoặc permission bị từ chối.
- Config key mới thiếu hoặc sai kiểu.
- Function timeout/throttling/cold start.

### 16.2. Contract test producer-consumer

Producer cần kiểm tra event được phát đúng schema/version. Consumer cần kiểm tra có thể đọc các schema được cam kết hỗ trợ. Với nhiều consumer, dùng schema registry hoặc consumer-driven contract để biết consumer nào còn phụ thuộc field sắp bỏ.

Test không chỉ xác nhận JSON parse được. Cần xác minh business semantics, state transition, unit, authorization và side effect.

## 17. Observability theo function version, config và event source

Dashboard release nên phân tách:

| Lớp | Chỉ báo |
| --- | --- |
| Function | Invocations, errors, duration p50/p95/p99, throttles, concurrent executions, cold starts |
| Runtime/config | Init error, config validation failure, secret access error, config revision |
| Event source | Queue age/backlog, iterator age/lag, delivery failure, batch size, retry count |
| Retry/DLQ | Retry attempts, DLQ depth/age, redrive count, partial batch failures |
| Business | Order/payment/job completion, duplicate side effect, data mismatch |
| Downstream | DB latency/connections, API error, rate limit, timeout |
| Release | Function version, alias/stage, config revision, trigger mapping revision |

Gắn version/config revision/event schema version vào log hoặc trace để xác định tổ hợp gây lỗi. Tránh đưa event payload nhạy cảm hoặc customer identifiers dạng rõ vào metric label.

### 17.1. Các dấu hiệu cần pause hoặc rollback

- Error/throttle tăng sau khi alias chuyển.
- Queue age hoặc stream lag tăng liên tục.
- DLQ tăng với cùng một schema/exception.
- Batch failure lặp lại ở cùng record.
- Business completion giảm hoặc duplicate tăng.
- Config/secret/IAM initialization failure.
- Consumer cũ không đọc được event mới.
- Downstream saturation do concurrency/batch thay đổi.

Metric thiếu hoặc ingestion lag không được coi là pass. Pause promotion khi không đủ dữ liệu để đánh giá gate quan trọng.

## 18. Quy trình phát hành an toàn

### Giai đoạn A — Chuẩn bị contract

1. Ghi schema/event version và consumer inventory.
2. Xác định delivery semantics của trigger.
3. Kiểm tra version function cũ/mới với event cũ/mới.
4. Xác minh config key, secret reference và IAM permissions.
5. Kiểm tra retry, batch, checkpoint, DLQ và idempotency.

### Giai đoạn B — Phát hành candidate

1. Build và publish function artifact bất biến.
2. Publish function version hoặc deployment slot.
3. Tạo config revision tương thích.
4. Kiểm tra execution role và trigger/source permissions.
5. Test bằng synthetic event hoặc bản sao an toàn.
6. Không để test tạo side effect production ngoài ý muốn.

### Giai đoạn C — Chuyển traffic/trigger

1. Cập nhật alias, stage hoặc trigger target theo cơ chế nền tảng.
2. Bắt đầu với cohort/weight nhỏ nếu loại trigger hỗ trợ.
3. Giữ producer/event contract tương thích trong migration window.
4. Theo dõi function, trigger, retry, DLQ và business metric.
5. Chỉ tăng exposure khi đủ mẫu và gate đạt.

### Giai đoạn D — Hoàn tất

1. Xác nhận consumer mới xử lý backlog và replay window.
2. Xác nhận không còn invocation/consumer dùng version cũ nếu chuẩn bị loại bỏ.
3. Chỉ sau đó deprecate schema/config key cũ.
4. Lưu release record, compatibility evidence và rollback boundary.

## 19. Áp dụng Recreate, Rolling, Blue-Green và Canary cho serverless

| Chiến lược | Cách áp dụng | Điều cần lưu ý |
| --- | --- | --- |
| Recreate | Thay target function/config/trigger trong một bước hoặc dừng rồi chuyển | Có thể tạo khoảng gián đoạn khi trigger disabled hoặc version mới chưa sẵn sàng; backlog/retry vẫn tồn tại |
| Rolling Update | Cập nhật từng function/consumer/region hoặc từng mapping theo thứ tự | Có thể có mixed versions; mọi version phải tương thích với event/config trong giai đoạn chuyển |
| Blue-Green | Giữ hai function version/slot, test Green riêng rồi chuyển alias/trigger | Cần kiểm soát side effect, trigger ownership, duplicate processing và backlog |
| Canary | Chuyển một phần invocation/cohort sang candidate rồi tăng dần | Phụ thuộc trigger hỗ trợ routing; queue/stream không được chia consumer tùy tiện |

### 19.1. Recreate

Recreate phù hợp với function ít traffic hoặc có thể chấp nhận khoảng dừng ngắn. Trước khi disable trigger, xác định event có được giữ lại, mất, retry hay hết hạn. Với queue, backlog có thể tăng; với scheduler, invocation theo lịch có thể bị bỏ lỡ tùy nền tảng.

### 19.2. Rolling Update

Có thể cập nhật các function/region/consumer group theo thứ tự. Trong giai đoạn mixed-version, producer phải phát event mà mọi consumer đang active đều hiểu. Không xóa config key hoặc quyền của version cũ quá sớm.

### 19.3. Blue-Green

Giữ function version cũ và mới. Dùng alias/stage hoặc trigger mapping riêng để kiểm tra candidate. Tránh để hai consumer cùng xử lý một queue production nếu không có cơ chế phân phối/ownership rõ và idempotency.

### 19.4. Canary

Phù hợp nhất với HTTP invocation hoặc nền tảng hỗ trợ weighted alias. Với queue/stream, dùng cohort/filter/topic copy hoặc replay an toàn thay vì mặc định nhân đôi consumer. Tăng traffic chỉ khi business outcome và trigger health đạt.

## 20. Bài thực hành: nâng cấp consumer xử lý order event

### Bối cảnh

Một function \`order-processor\` v1 nhận event:

~~~json
{
  "eventType": "order.paid",
  "orderId": "ord-1001",
  "amount": 125000
}
~~~

Producer chuẩn bị phát schema v2:

~~~json
{
  "type": "order.paid",
  "schemaVersion": 2,
  "id": "evt-10001",
  "data": {
    "orderId": "ord-1001",
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Function v2 yêu cầu config key \`LEDGER_API_URL\` và quyền ghi ledger. Trigger hiện đọc queue theo batch 10, retry tối đa 5 lần và gửi message lỗi sang DLQ. Release dự kiến rollback alias về v1 nếu business gate fail.

### Nhiệm vụ

1. Xác định các điểm không tương thích giữa event v1 và v2.
2. Thiết kế giai đoạn để v1 và v2 cùng nhận event trong migration window.
3. Xác minh config, secret và IAM của function v2.
4. Xác định batch/retry/visibility timeout và DLQ cần test.
5. Thiết kế idempotency để tránh ghi ledger trùng khi retry.
6. Xác định điều kiện rollback alias về v1.
7. Giải thích phải làm gì nếu queue còn event schema v2 sau rollback.

### Gợi ý lời giải

Schema v2 đổi envelope từ \`eventType\` và \`orderId\` ở root sang \`type\`, \`schemaVersion\` và \`data.orderId\`; v1 không thể giả định đọc được v2. Có thể triển khai v1 tương thích trước bằng adapter đọc cả hai schema, sau đó triển khai v2 consumer; hoặc dùng event versioned topic/queue và chuyển producer theo giai đoạn. Không phát schema v2 trước khi mọi consumer nhận event trên queue có thể đọc nó.

Kiểm tra config \`LEDGER_API_URL\`, secret reference và execution role có quyền gọi ledger đúng môi trường. Kiểm thử batch có record lỗi, partial failure semantics, timeout và visibility/lease. Idempotency key nên gắn với event ID hoặc business payment/order operation, lưu trạng thái xử lý bền vững trước khi xác nhận message thành công.

Chỉ rollback alias về v1 khi v1 hiểu tất cả event có thể còn trong queue hoặc queue đã được drain/transform an toàn. Nếu backlog có schema v2, tiếp tục dùng consumer tương thích hoặc roll-forward; không chuyển về v1 rồi để message retry vô hạn. Đối soát ledger để xác định event nào đã tạo side effect trước khi replay.

## 21. Bài thực hành: stream consumer có checkpoint

### Bối cảnh

Một function đọc stream theo shard. Version v2 cải thiện xử lý nhưng có một record schema mới gây exception. Một phần shard đã checkpoint qua record trước đó, shard khác đang retry batch. Nhóm muốn chuyển alias về v1.

### Nhiệm vụ

1. Xác định checkpoint/sequence nào đã commit.
2. Kiểm tra v1 có hiểu record schema mới không.
3. Xác định retry có block các record tiếp theo trong shard không.
4. Đánh giá side effect của các record v2 đã xử lý.
5. Chọn rollback, transform record hay roll-forward.

### Gợi ý lời giải

Không đổi alias trước khi xác định checkpoint và replay behavior của trigger. Kiểm tra record lỗi, schema version và các record sau nó. Nếu v1 không hiểu schema mới, alias rollback không giải quyết được poison record. Có thể roll-forward với parser tương thích, sửa producer contract hoặc transform record trong một bước có audit. Đối soát side effect của record đã xử lý để tránh duplicate khi replay. Chỉ mở lại processing khi checkpoint/retry state và data integrity đã rõ.

## 22. Checklist tương thích function, config và event source

### Function version

- [ ] Artifact/runtime/dependency có version và digest xác định.
- [ ] Handler và input/output contract được kiểm tra.
- [ ] Function version cũ/mới có compatibility window rõ.
- [ ] Memory, timeout, concurrency và ephemeral storage phù hợp.
- [ ] Cold start và initialization behavior đã đo.

### Configuration và security

- [ ] Config key có schema, type, range và default.
- [ ] Config revision gắn với function release.
- [ ] Secret reference active, đúng môi trường và còn hạn.
- [ ] Execution role có least privilege.
- [ ] Trigger/source permissions và function permissions được phân biệt.
- [ ] Config cũ không bị xóa khi version cũ còn có thể chạy.

### Event source và contract

- [ ] Event schema/version và semantics được tài liệu hóa.
- [ ] Producer/consumer contract test đạt.
- [ ] Delivery semantics, ordering và duplicate behavior đã xác định.
- [ ] Batch size/window, timeout và concurrency đã kiểm tra.
- [ ] Retry, ack/checkpoint, partial failure và DLQ được kiểm thử.
- [ ] Retention/replay window tương thích với consumer cũ/mới.
- [ ] Scheduler/object/HTTP trigger edge cases đã được kiểm tra nếu áp dụng.

### Release và recovery

- [ ] Trigger target trỏ đúng function version/alias/stage.
- [ ] Canary routing được trigger/platform hỗ trợ.
- [ ] Candidate test không tạo side effect production ngoài ý muốn.
- [ ] Dashboard tách function version, config revision và event schema.
- [ ] Rollback target xử lý được event backlog và in-flight invocation.
- [ ] Idempotency/reconciliation bảo vệ side effect.
- [ ] Chỉ loại bỏ schema/config cũ sau khi hết compatibility và replay window.

## Ghi nhớ

Trong serverless, function version chỉ là một phần của release. Runtime configuration, secret, IAM permission, event schema và trigger settings cùng quyết định function có thể xử lý event thật hay không. Xác định delivery semantics của từng nguồn, kiểm tra compatibility giữa event cũ/mới và function cũ/mới, đồng thời version hóa config và trigger mapping.

Queue và stream có thể retry, replay, batch hoặc giữ backlog sau rollback; alias switch không đảo invocation đang chạy, checkpoint hay side effect. Thiết kế idempotency, DLQ và reconciliation trước khi phát hành. Với HTTP có thể dùng weighted routing nếu platform hỗ trợ; với queue/stream phải kiểm soát ownership, ordering và duplicate trước khi chạy consumer song song. Chỉ promotion hoặc rollback khi function, config, secret, trigger và event contract đều tương thích với trạng thái dữ liệu hiện tại.
