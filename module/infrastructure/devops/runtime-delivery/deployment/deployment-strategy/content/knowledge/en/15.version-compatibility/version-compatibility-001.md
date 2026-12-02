# Thiết kế khả năng tương thích khi phiên bản N và N+1 cùng tồn tại

## 1. Vì sao phải thiết kế cho hai phiên bản cùng chạy?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Trong các chiến lược triển khai này, phiên bản N và N+1 thường cùng tồn tại trong một khoảng thời gian.

Với Rolling Update, Pod mới được thay thế dần nên request có thể đi tới cả hai phiên bản. Với Blue-Green, hai môi trường chạy song song trước và sau cutover. Với Canary, một phần traffic đến N+1 trong khi phần còn lại vẫn dùng N. Ngay cả khi traffic đã chuyển hết, worker, CronJob, client mobile cũ hoặc consumer của queue có thể tiếp tục chạy phiên bản N trong nhiều giờ hoặc nhiều tuần.

Do đó, một release chỉ an toàn khi các thành phần cần giao tiếp trong giai đoạn overlap có thể hiểu dữ liệu và contract của nhau. Nếu N+1 ghi một giá trị mà N không đọc được, một lần rollback ứng dụng có thể biến thành sự cố dữ liệu. Nếu producer mới phát event mà consumer cũ không hiểu, queue có thể tích backlog hoặc dead-letter. Nếu cache đổi serializer nhưng dùng chung key, request tiếp theo tới N có thể lỗi dù traffic N+1 rất nhỏ.

Sau bài học, bạn có thể:

- Phân biệt backward compatibility và forward compatibility.
- Xác định ma trận tương thích giữa reader, writer và các phiên bản đang chạy.
- Thiết kế thay đổi API, database schema, event, cache, session và cấu hình theo hướng tương thích.
- Áp dụng quy trình Expand → Migrate → Contract và trì hoãn thay đổi phá hủy.
- Lập kế hoạch rollout, rollback và kiểm thử version skew khi N và N+1 cùng tồn tại.

## 2. Hiểu đúng backward và forward compatibility

Hai khái niệm này mô tả hướng tương thích giữa phiên bản dữ liệu/contract và thành phần xử lý.

- **Backward compatibility (tương thích ngược):** phiên bản mới N+1 có thể đọc hoặc xử lý dữ liệu/contract được tạo bởi phiên bản cũ N. Ví dụ code mới đọc được record database chưa có cột mới, event schema cũ hoặc response API cũ.
- **Forward compatibility (tương thích xuôi):** phiên bản cũ N có thể tiếp tục đọc hoặc xử lý dữ liệu/contract mới do N+1 tạo ra. Ví dụ code cũ bỏ qua field tùy chọn mới hoặc xử lý được enum mới theo nhánh fallback an toàn.

Trong rollout có overlap và có khả năng rollback, thường cần cả hai hướng ở những ranh giới dữ liệu dùng chung:

1. N+1 phải đọc được dữ liệu đang tồn tại trước release.
2. N phải đọc được dữ liệu N+1 có thể ghi trong thời gian N vẫn chạy hoặc còn là phương án rollback.

Không phải mọi thay đổi đều cần tương thích hai chiều. Nếu một hệ thống bảo đảm dừng hoàn toàn writer cũ trước khi dữ liệu mới được ghi, có thể giảm yêu cầu forward compatibility. Tuy nhiên, điều đó đòi hỏi một cutover có kiểm soát, fencing writer cũ, xử lý transaction đang mở và xác minh không còn consumer/client cũ. Với Rolling Update và Canary thông thường, giả định an toàn hơn là N và N+1 có thể cùng đọc/ghi trạng thái chung.

### 2.1. Ví dụ đơn giản

Phiên bản N lưu trạng thái đơn hàng với các giá trị `PENDING`, `PAID`, `FAILED`. Phiên bản N+1 bổ sung `AWAITING_PAYMENT`.

- N+1 đọc record cũ có trạng thái `PENDING`: cần backward compatibility.
- N ghi hoặc đọc record `AWAITING_PAYMENT` do N+1 tạo: cần forward compatibility nếu N vẫn chạy.
- Nếu N dùng `switch` không có nhánh mặc định và lỗi khi gặp giá trị lạ, release không an toàn dù chỉ 1% traffic đến N+1.

Giải pháp có thể là triển khai code N trước đó đã được cập nhật để hiểu trạng thái mới nhưng chưa tạo trạng thái đó; hoặc trì hoãn ghi enum mới cho đến khi không còn N. Một phương án khác là dùng trạng thái trung gian mà N và N+1 cùng hiểu.

## 3. Ma trận tương thích reader/writer

Khi thiết kế thay đổi, hãy xác định ai tạo dữ liệu (writer) và ai đọc dữ liệu (reader). Một phiên bản có thể vừa là writer vừa là reader; ngoài API service còn có worker, batch job, analytics, client mobile và công cụ quản trị.

| Reader | Writer | Điều cần bảo đảm |
| --- | --- | --- |
| N | N | Hành vi hiện tại vẫn hoạt động |
| N+1 | N | N+1 hiểu dữ liệu cũ, field thiếu, null/default và format cũ |
| N | N+1 | N hiểu dữ liệu mới hoặc N+1 chưa ghi format/giá trị mà N không hỗ trợ |
| N+1 | N+1 | Phiên bản mới đọc được dữ liệu do chính nó tạo ra và các luồng nghiệp vụ vẫn đúng |

Với event hoặc API, bổ sung cả producer/consumer:

| Producer | Consumer | Câu hỏi kiểm tra |
| --- | --- | --- |
| N | N+1 | Consumer mới có đọc event cũ không? |
| N+1 | N | Consumer cũ có đọc event mới không? |
| N+1 | N+1 | Contract mới có được triển khai đúng không? |

Không chỉ kiểm tra cặp ứng dụng N/N+1. Hãy lập danh sách mọi consumer còn hoạt động và thời gian tối đa chúng có thể tồn tại. Một mobile app cũ có thể kết nối lại sau vài tuần; một consumer queue có thể xử lý message cũ sau khi release đã hoàn tất.

### 3.1. Compatibility matrix cho release

Trước khi merge thay đổi, tạo bảng quyết định như sau:

| Thành phần | N đọc dữ liệu hiện tại | N+1 đọc dữ liệu cũ | N đọc dữ liệu N+1 ghi | Hành động |
| --- | --- | --- | --- | --- |
| Database `orders.status` | PASS | PASS | FAIL nếu có enum mới | Thêm khả năng hiểu giá trị mới vào N trước, hoặc trì hoãn write mới |
| API response | PASS | PASS | FAIL nếu field bắt buộc mới | Giữ field cũ, thêm field mới dạng optional |
| Event `OrderCreated` | PASS | PASS | FAIL nếu schema mới phá consumer N | Consumer hỗ trợ schema mới trước khi producer phát |
| Cache `cart` | PASS | PASS | FAIL nếu serializer đổi | Version hóa key hoặc triển khai reader đa format |
| Session/token | PASS | PASS | FAIL nếu claim mới bị N từ chối | Giữ claim cũ, thêm claim optional và kiểm tra fallback |

Giá trị PASS/FAIL ở đây minh họa một thay đổi có nguy cơ phá tương thích. Mỗi nhóm cần xác minh bằng test thực tế trên schema, payload và binary tương ứng.

## 4. Nguyên tắc thiết kế contract an toàn

Khi N và N+1 cùng tồn tại, hãy ưu tiên thay đổi có tính bổ sung và duy trì hành vi cũ trong giai đoạn chuyển tiếp.

### 4.1. Ưu tiên additive changes

Các thay đổi thường dễ tương thích hơn:

- Thêm field optional có default hợp lý.
- Thêm endpoint mới trong khi giữ endpoint cũ.
- Thêm bảng/cột/index mà code cũ không cần biết đến.
- Thêm event field optional mà consumer cũ có thể bỏ qua.
- Thêm cache namespace mới thay vì đổi format tại key cũ.

Các thay đổi thường có nguy cơ phá tương thích:

- Xóa hoặc đổi tên field/column/endpoint đang được sử dụng.
- Đổi kiểu dữ liệu, đơn vị hoặc ý nghĩa của field.
- Thêm enum value mà consumer cũ không xử lý.
- Đổi thứ tự hoặc semantics của tham số positional.
- Đổi serialization tại cùng cache key.
- Làm field optional trở thành required trước khi mọi writer đã cung cấp nó.

Additive không tự động có nghĩa an toàn. Thêm một field có giá trị mặc định sai có thể làm sai nghiệp vụ; thêm index lớn có thể gây tải/lock; thêm enum vẫn có thể phá consumer cũ. Cần kiểm tra semantics, hiệu năng và khả năng bỏ qua của reader.

### 4.2. Reader nên chịu được dữ liệu cũ và trường tùy chọn

Reader N+1 nên xử lý:

- Field chưa tồn tại trong record cũ.
- Giá trị null hoặc default theo schema.
- Event cũ không có metadata mới.
- Payload có field bổ sung mà N+1 chưa biết, nếu contract cho phép.
- Giá trị enum lạ theo fallback được định nghĩa rõ.

Không áp dụng “tolerant reader” một cách mù quáng. Nếu một field quyết định số tiền, quyền truy cập hoặc trạng thái thanh toán, bỏ qua giá trị không hiểu có thể nguy hiểm hơn việc từ chối request. Với field critical, nên fail closed hoặc đưa message vào luồng xử lý lỗi có thể điều tra thay vì tự chọn một giá trị mặc định sai.

### 4.3. Giữ semantics ổn định

Một field `amount` đổi từ đơn vị đồng sang đơn vị xu vẫn có cùng kiểu số nhưng semantics đã đổi. Một field `created_at` chuyển từ local time sang UTC có thể gây sai lệch nếu reader cũ hiểu khác. Contract cần mô tả kiểu, đơn vị, timezone, nullability, giới hạn, enum, thứ tự và ý nghĩa nghiệp vụ.

Khi không thể giữ semantics cũ, tạo field/version mới, triển khai reader hiểu cả hai, chuyển dữ liệu và chỉ ngừng field cũ khi không còn consumer phụ thuộc.

## 5. Tương thích API giữa N và N+1

### 5.1. Thay đổi response

Ví dụ response N:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID"
}
```

Response N+1 bổ sung field optional:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID",
  "delivery_window": "10:00-12:00"
}
```

Nếu client cũ bỏ qua field không biết, thay đổi có thể tương thích. Nhưng nếu client dùng schema strict hoặc deserialize không cho phép unknown field, cần kiểm thử trước. Không đổi field cũ thành bắt buộc mới khi client cũ vẫn có thể gửi request thiếu field đó.

### 5.2. Thay đổi request

Khi server N+1 nhận request từ client N:

- Giữ endpoint và field cũ trong thời gian client cũ còn hoạt động.
- Field mới nên optional hoặc có default an toàn.
- Không yêu cầu client gửi field mới trước khi đã có cơ chế nâng cấp client.
- Nếu cần thay đổi không tương thích, tạo endpoint/API version mới và có kế hoạch deprecation rõ.

### 5.3. Enum và giá trị mở rộng

Enum là nguồn lỗi phổ biến. Nếu server mới trả `PARTIALLY_REFUNDED` mà client cũ chỉ biết `PAID` và `REFUNDED`, client có thể crash hoặc hiển thị sai. Trước khi phát giá trị mới, kiểm tra mọi consumer. Có thể dùng một trạng thái tổng quát tương thích trong giai đoạn overlap, hoặc cập nhật client/consumer trước khi server bắt đầu ghi giá trị mới.

### 5.4. Deprecation và versioning

Khi cần bỏ endpoint/field cũ:

1. Công bố endpoint/field mới và tài liệu migration.
2. Cập nhật client và consumer trước.
3. Theo dõi usage của field/endpoint cũ theo client version và caller.
4. Gửi cảnh báo deprecation và thời hạn hỗ trợ.
5. Chỉ xóa khi usage đã về 0 trong cửa sổ đủ dài và các caller đã xác nhận chuyển đổi.

Không dựa vào một snapshot usage bằng 0 để xóa ngay nếu client có thể chỉ kết nối theo chu kỳ dài hoặc batch job chạy hàng tuần.

## 6. Tương thích database schema: Expand → Migrate → Contract

Đây là quy trình phổ biến để thay đổi schema khi nhiều phiên bản ứng dụng cùng truy cập database.

### 6.1. Expand — mở rộng schema

Thêm cấu trúc mới theo cách code N hiện tại vẫn hoạt động:

- Thêm cột nullable hoặc có default phù hợp.
- Thêm bảng mới mà không xóa bảng cũ.
- Thêm index theo cách ít khóa hoặc online nếu hệ quản trị hỗ trợ.
- Thêm constraint ở trạng thái chưa validate rồi validate theo kế hoạch nếu phù hợp với database.
- Giữ cột/field cũ để N tiếp tục đọc/ghi.

Ví dụ PostgreSQL thêm cột mới:

```sql
ALTER TABLE orders
ADD COLUMN delivery_window TEXT;
```

Lệnh này là ví dụ đơn giản; cần đánh giá lock, thời gian chạy và phiên bản PostgreSQL thực tế. Với bảng lớn, migration phải được thử trên dữ liệu và quy mô tương đương, có timeout/lock timeout và kế hoạch quan sát.

### 6.2. Migrate — chuyển đổi code và dữ liệu

Triển khai N+1 có thể đọc cả cột cũ và cột mới. Nếu cần backfill, chạy theo batch có giới hạn, có thể resume và có metric tiến độ. Tránh chạy một transaction khổng lồ gây lock hoặc tăng WAL/replication lag.

Nếu phải dual-write hai cột:

- Xác định field nào là nguồn dữ liệu chuẩn.
- Đảm bảo hai lần ghi nằm trong cùng transaction khi cùng database và phù hợp semantics.
- Có cách phát hiện record chỉ được cập nhật một bên.
- Backfill không ghi đè dữ liệu mới hơn.
- Đặt thời điểm ngừng dual-write và cách xử lý lỗi.

Dual-write qua hai hệ thống độc lập không có tính atomic mặc định. Nếu một lần ghi thành công và lần còn lại thất bại, cần outbox, retry idempotent, reconciliation hoặc quy trình saga phù hợp.

### 6.3. Contract — loại bỏ cấu trúc cũ

Chỉ xóa cột cũ hoặc ngừng field cũ sau khi:

- Tất cả ứng dụng/worker/client cần hỗ trợ đã dùng cấu trúc mới.
- Không còn query, report, job hoặc integration phụ thuộc cột cũ.
- Backfill hoàn tất và invariant dữ liệu đạt.
- Cửa sổ rollback về N đã kết thúc hoặc N đã được nâng cấp để hiểu schema mới.
- Có backup/restore và kế hoạch phục hồi phù hợp.

Ví dụ xóa cột cũ:

```sql
ALTER TABLE orders
DROP COLUMN legacy_delivery_slot;
```

Đây là thao tác phá hủy và không nên chạy cùng lúc với lần rollout N+1 nếu N còn cần cột đó. Thường nên thực hiện trong một release sau khi đã xác nhận không còn consumer cũ.

### 6.4. Ví dụ trình tự thay cột

Giả sử N đang dùng `customer_name`, N+1 muốn dùng `buyer_name`:

| Giai đoạn | Schema | Code N | Code N+1 | Trạng thái |
| --- | --- | --- | --- | --- |
| Ban đầu | Chỉ có `customer_name` | Đọc/ghi cột cũ | Chưa deploy | Ổn định |
| Expand | Thêm `buyer_name` nullable | Vẫn đọc/ghi cột cũ | Chưa deploy | N không bị ảnh hưởng |
| Compatibility release | Có cả hai cột | Có thể đọc/ghi cũ và mới nếu đã nâng cấp | Chưa bật ghi mới | Tạo nền tương thích |
| Migrate | Có cả hai cột, backfill | Đọc được dữ liệu mới | Đọc cả hai, ghi theo quy tắc đã chọn | Hai dạng cùng tồn tại |
| Contract-ready | Dữ liệu mới đầy đủ, không còn caller cũ | Đã hết N cũ hoặc không cần rollback | Dùng cột mới | Chờ xác nhận cuối |
| Contract | Xóa cột cũ | Không còn binary phụ thuộc | Chỉ dùng cột mới | Kết thúc migration |

Nếu không thể phát hành compatibility release cho N trước, N+1 phải giữ cách đọc/ghi tương thích hoặc cần cutover có quiesce writer cũ. Không bỏ qua bước này chỉ vì ứng dụng chạy Rolling Update nhanh.

## 7. Tương thích event và message queue

Trong hệ thống bất đồng bộ, producer và consumer có thể nâng cấp ở thời điểm khác nhau. Message có thể nằm trong queue lâu hơn thời gian rollout, nên consumer N+1 phải đọc được event cũ và consumer N phải xử lý được event mới nếu chúng cùng nhận message.

### 7.1. Quy tắc schema event

- Thêm field optional có default rõ ràng.
- Không đổi kiểu hoặc ý nghĩa field hiện có tại cùng schema version.
- Không tái sử dụng field/tag number đã xóa trong protocol có định danh field như Protocol Buffers.
- Thêm enum value chỉ khi consumer cũ có fallback an toàn hoặc đã được cập nhật trước.
- Có schema version hoặc event type version khi thay đổi semantics lớn.
- Giữ khả năng replay message cũ; không giả định queue chỉ chứa event vừa phát.

Ví dụ event mới thêm field:

```json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "event_id": "evt-901",
  "order_id": "ORD-1001",
  "created_at": "2026-11-30T07:00:00Z",
  "delivery_window": null
}
```

Consumer N cần bỏ qua field optional không biết hoặc dùng fallback đã được định nghĩa. Nếu `delivery_window` là thông tin bắt buộc để xử lý một loại giao dịch, producer không được phát event mới cho đến khi consumer hỗ trợ hoặc có route/topic version riêng.

### 7.2. Trình tự nâng cấp producer/consumer

Một trình tự an toàn thường là:

1. Nâng cấp consumer trước để hiểu cả event cũ và event mới, nhưng chưa yêu cầu field mới.
2. Deploy producer mới nhưng vẫn phát event tương thích cũ hoặc dual-publish có kiểm soát.
3. Bật dần việc phát field/format mới sau khi xác nhận toàn bộ consumer đã hỗ trợ.
4. Theo dõi lỗi deserialize, retry, consumer lag và dead-letter queue.
5. Chỉ ngừng event format cũ sau khi queue cũ đã drain và không còn consumer phụ thuộc.

Nếu dùng topic mới, cần xác định cách đồng bộ/định tuyến message và tránh xử lý trùng khi chuyển consumer. Event phải có ID/idempotency để replay không tạo side effect hai lần.

## 8. Tương thích cache, session và token

### 8.1. Cache serialization

Nếu N và N+1 dùng chung cache key nhưng khác format, N có thể đọc dữ liệu không hiểu do N+1 ghi. Có ba cách phổ biến:

- Giữ format cũ trong suốt overlap.
- Nâng cấp reader để hiểu cả format cũ và mới trước khi writer đổi format.
- Version hóa key, ví dụ `cart:v1:{id}` và `cart:v2:{id}`, rồi có kế hoạch chuyển/expire dữ liệu.

Không đổi serializer tại cùng key nếu N vẫn có thể đọc key đó. Khi cache miss tăng do đổi namespace, kiểm tra database capacity và tránh cache stampede.

### 8.2. Session và authentication token

Session/token có thể tồn tại lâu hơn rollout. N+1 nên hiểu session do N tạo ra. Nếu thay đổi claim hoặc token format, giữ claim cũ trong thời gian chuyển tiếp và kiểm tra validator của N. Không đổi signing key hoặc thuật toán theo cách khiến binary cũ không xác minh được token còn hiệu lực, trừ khi có kế hoạch key rotation/versioning rõ ràng.

### 8.3. Cấu hình runtime

N và N+1 có thể đọc chung ConfigMap, environment variable hoặc remote config. Khi đổi tên key hoặc semantics, hãy thêm key mới, hỗ trợ đọc cả hai, chuyển cấu hình và chỉ xóa key cũ khi không còn binary N. Cần xác định fallback khi config service lỗi hoặc key thiếu.

## 9. Client cũ, worker và tác vụ nền

Ứng dụng mobile/desktop có vòng đời nâng cấp khác server. Client N có thể gọi server N+1 trong thời gian dài. Thiết kế API phải có deprecation policy, version support window và telemetry theo client version.

Worker và CronJob cũng cần được đưa vào compatibility matrix:

- Worker N có thể xử lý message do producer N+1 tạo không?
- Job N có thể đọc schema mới hoặc ghi dữ liệu mà server N+1 hiểu không?
- Hai phiên bản có thể cùng chạy cùng một job không, hay cần leader election/lease?
- Job đang chạy dở khi rollout được drain hay tiếp tục bằng binary cũ?
- Retry/DLQ có giữ message qua thời điểm contract không?

Không coi rollout Deployment hoàn tất là bằng chứng không còn code N. Hãy kiểm tra StatefulSet, Deployment worker, CronJob, scheduled job ngoài cluster, serverless function, client và integration đối tác.

## 10. Kiểm thử version skew trước khi phát hành

Kiểm thử chỉ N với N+1 riêng rẽ là chưa đủ. Cần kiểm tra các cặp producer/consumer và reader/writer trong giai đoạn overlap.

### 10.1. Các loại test cần có

| Test | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Contract test | Xác minh API/event không phá consumer | Client N gửi request tới server N+1 |
| Compatibility test | Xác minh đọc dữ liệu cũ/mới | Binary N đọc record do N+1 tạo |
| Migration test | Xác minh schema upgrade an toàn | Chạy expand/backfill trên bản sao dữ liệu lớn |
| Mixed-version integration test | Kiểm tra N và N+1 giao tiếp trong cùng môi trường | Hai Deployment cùng dùng DB/queue test |
| Replay test | Xử lý message/record cũ | Replay event từ queue/DLQ vào consumer N+1 |
| Rollback test | Xác minh quay về N sau khi N+1 đã ghi dữ liệu | N đọc record và event mới |
| Load/soak test | Đánh giá tác động khi hai phiên bản cùng chạy | Connection pool, lock, cache miss, queue lag |

### 10.2. Test ma trận đọc/ghi

Tạo fixture dữ liệu từ N và N+1, rồi chạy cả reader cũ và mới:

| Dữ liệu tạo bởi | Đọc bằng N | Đọc bằng N+1 |
| --- | --- | --- |
| Schema/event N | Phải đạt nếu N vẫn hỗ trợ | Phải đạt để N+1 tương thích ngược |
| Schema/event N+1 | Phải đạt nếu N còn chạy/rollback | Phải đạt |

Nếu ô N đọc dữ liệu N+1 không đạt, cần một trong các phương án: thay đổi dữ liệu N+1 để vẫn tương thích; nâng cấp tất cả N trước khi tạo dữ liệu mới; hoặc dừng writer N và chấp nhận quy trình cutover có kiểm soát. Không được mặc định rollback workload luôn an toàn.

### 10.3. Kiểm thử migration với dữ liệu thực tế đã được bảo vệ

Migration cần được chạy thử trên bản sao có quy mô và phân bố dữ liệu tương đương production. Kiểm tra:

- Thời gian thực thi, lock, I/O, WAL/replication lag và dung lượng.
- Record null, duplicate, orphan và dữ liệu legacy bất thường.
- Backfill có thể resume và không ghi đè dữ liệu mới.
- Query của N và N+1 hoạt động trong mọi trạng thái schema trung gian.
- Backup/restore và rollback/forward-fix theo RPO/RTO.

Không dùng dữ liệu production chưa mask trong môi trường test nếu chưa được phép theo chính sách dữ liệu.

## 11. Quy trình rollout và rollback có version overlap

Một quy trình tham khảo cho release có thay đổi database và API:

1. **Inventory:** liệt kê service, client, worker, consumer, job và integration có thể chạy N trong thời gian overlap.
2. **Contract design:** lập ma trận reader/writer và xác định backward/forward compatibility cần có.
3. **Expand:** thêm schema/event/API field theo cách N vẫn chạy được.
4. **Compatibility release (nếu cần):** cập nhật N để đọc được dữ liệu/contract mới nhưng chưa bật writer mới.
5. **Deploy N+1:** dùng Rolling Update, Blue-Green hoặc Canary; cả N và N+1 vẫn hoạt động an toàn.
6. **Migrate:** backfill và chuyển dần read/write theo feature flag; theo dõi lỗi và invariant dữ liệu.
7. **Observe:** xác nhận v1/v2, worker, queue, cache, DB và client cũ không bị lỗi.
8. **Rollback window:** giữ schema và contract tương thích để có thể quay về N.
9. **Contract:** chỉ xóa cấu trúc cũ sau khi hết nhu cầu rollback và không còn consumer cũ.
10. **Close:** xóa code/config cũ, cập nhật tài liệu và lưu bằng chứng hoàn tất.

### 11.1. Điều kiện rollback

Trước khi rollback workload về N, xác nhận:

- N có thể khởi động trên schema hiện tại.
- N đọc được giá trị và record mà N+1 đã ghi.
- Event mới đã được consumer N hỗ trợ hoặc được giữ lại để xử lý sau.
- Cache/session/token còn tương thích.
- Không có migration phá hủy đã loại bỏ cấu trúc N cần.
- Worker/consumer N không tạo duplicate hoặc xử lý sai message.

Nếu không thể bảo đảm, cân nhắc rollback traffic nhưng giữ database/schema ở trạng thái mới, hoặc forward-fix ứng dụng thay vì đảo dữ liệu. Rollback binary và rollback dữ liệu là hai thao tác khác nhau; không gộp chúng thành một lệnh duy nhất.

## 12. Ví dụ thực hành trên Kubernetes

Giả sử Deployment `orders-api` có 4 replica, đang chạy image N. N+1 thêm cột `delivery_window` và có thể ghi trạng thái `AWAITING_PAYMENT`. Trong thời gian rollout, Pod N và N+1 cùng nhận request.

### 12.1. Kiểm tra rollout và version đang chạy

```bash
# Xác nhận đúng cluster/context.
kubectl config current-context

# Kiểm tra Deployment, ReplicaSet và Pod theo version.
kubectl -n orders get deployment orders-api -o wide
kubectl -n orders get replicasets -l app=orders-api
kubectl -n orders get pods -l app=orders-api -L version -o wide

# Quan sát trạng thái rollout.
kubectl -n orders rollout status deployment/orders-api --timeout=180s
kubectl -n orders describe deployment orders-api
```

Gắn label version vào Pod template để truy vấn và dashboard phân biệt N/N+1. Label không thay thế release metadata trong log/trace; cần instrument version nhất quán ở ứng dụng.

### 12.2. Xem lịch sử và rollback workload

```bash
kubectl -n orders rollout history deployment/orders-api
kubectl -n orders rollout undo deployment/orders-api
kubectl -n orders rollout status deployment/orders-api --timeout=180s
```

Các lệnh chỉ minh họa rollback Pod template. Chỉ thực hiện khi xác nhận N tương thích với schema và dữ liệu hiện tại. `rollout undo` không rollback migration database, event, cache hoặc side effect ngoài cluster.

### 12.3. Kiểm tra migration theo giai đoạn

Migration nên chạy qua job/pipeline có quản lý, có lock hoặc cơ chế chống chạy đồng thời, có timeout và log kết quả. Tránh để mỗi Pod khởi động đều tự chạy migration phá hủy. Nếu dùng Kubernetes Job, kiểm soát quyền, retry, idempotency và đảm bảo chỉ một migration runner được phép thực thi bước thay đổi schema.

## 13. Những anti-pattern thường gặp

**Đổi tên hoặc xóa cột cùng lúc deploy N+1.** Pod N còn chạy có thể lỗi ngay. Hãy thêm cột mới, chuyển code, backfill và xóa cột cũ ở release sau.

**Thêm enum mới mà không kiểm tra consumer cũ.** Consumer có thể crash, bỏ message hoặc gán sai trạng thái. Cập nhật consumer trước hoặc dùng giá trị trung gian tương thích.

**Dual-write mà không có quy tắc nguồn dữ liệu chuẩn.** Hai bản ghi có thể lệch khi một lần ghi thất bại. Dùng transaction phù hợp, outbox, retry idempotent và reconciliation.

**Cho N+1 đổi cache serializer tại key cũ.** N có thể đọc dữ liệu không hiểu. Dùng key versioned hoặc reader hỗ trợ cả hai format.

**Xóa endpoint cũ ngay khi server mới deploy xong.** Client mobile và integration cũ có thể vẫn gọi endpoint. Theo dõi usage và có deprecation window.

**Chỉ test N+1 với database sạch.** Dữ liệu production có thể chứa null, giá trị legacy, duplicate hoặc record chưa backfill. Test trên fixture đại diện và bản sao đã bảo vệ.

**Cho rằng rollback image là đủ.** N có thể không đọc được dữ liệu do N+1 ghi. Kiểm tra compatibility trước khi mở cửa sổ rollback.

**Để từng Pod tự chạy migration.** Nhiều Pod có thể chạy đồng thời, gây lock hoặc race. Dùng migration job/pipeline được điều phối.

## 14. Bài thực hành: triển khai N+1 trong khi N còn hoạt động

Một dịch vụ `orders-api` chạy N trên 6 replica. N+1 cần:

1. Thêm cột `delivery_window` vào bảng `orders`.
2. Bổ sung enum `AWAITING_PAYMENT`.
3. Thay event `OrderCreated` bằng schema mới có field `delivery_window`.
4. Đổi cache giỏ hàng từ JSON format cũ sang format mới.

Rolling Update sẽ khiến N và N+1 cùng chạy khoảng 10 phút. Worker N có thể tiếp tục consume queue trong 24 giờ. Client mobile N có thể kết nối trong 30 ngày. Hệ thống cần giữ khả năng rollback ứng dụng về N trong 2 giờ đầu sau rollout.

Hãy lập kế hoạch:

1. Xây compatibility matrix cho API, database, event, cache và session.
2. Xác định thay đổi nào cần triển khai trước N+1.
3. Viết thứ tự Expand → Migrate → Contract cho cột `delivery_window`.
4. Thiết kế cách xử lý enum mới để worker N và client N không lỗi.
5. Chọn cách version hóa event và trình tự nâng cấp producer/consumer.
6. Chọn cách chuyển cache format mà không làm N đọc nhầm key.
7. Đặt điều kiện rollback trong cửa sổ 2 giờ.
8. Xác định khi nào được xóa schema/event/cache format cũ, có xét worker N 24 giờ và client N 30 ngày.
9. Viết test cần chạy trước và trong rollout.

### Hướng giải quyết tham khảo

**Database:** thêm `delivery_window` nullable trước. N vẫn hoạt động vì chưa cần cột mới. N+1 đọc được record cũ khi cột null. Backfill theo batch sau khi triển khai reader tương thích. Chưa xóa field/cột cũ trong cửa sổ rollback.

**Enum:** nếu worker N không hiểu `AWAITING_PAYMENT`, chưa phát giá trị này khi worker N còn chạy. Có thể nâng cấp worker trước để hiểu enum mới với hành vi tương thích, hoặc dùng trạng thái trung gian mà N đã hỗ trợ. Chỉ bắt đầu ghi enum mới khi mọi reader còn hoạt động đã hỗ trợ.

**Event:** triển khai consumer hỗ trợ cả schema cũ và mới trước producer. Giữ field mới optional hoặc phát event version mới theo topic/schema riêng. Theo dõi queue lag, lỗi deserialize và DLQ; giữ khả năng replay message cũ.

**Cache:** dùng key versioned như `cart:v1` và `cart:v2`, hoặc nâng reader để hiểu cả hai format trước khi writer đổi. Không ghi JSON format mới vào cùng key mà N còn đọc.

**Rollback:** trong 2 giờ đầu, N phải đọc được mọi dữ liệu do N+1 đã ghi. Nếu chưa chứng minh được, giới hạn hoặc tắt write mới, hoặc giữ database ở schema mở rộng và forward-fix thay vì rollback dữ liệu. Worker N 24 giờ và client N 30 ngày có thể kéo dài yêu cầu tương thích lâu hơn cửa sổ rollback ứng dụng; chỉ contract sau khi đã nâng cấp hoặc hết thời hạn hỗ trợ và telemetry chứng minh không còn caller cũ.

## 15. Checklist trước khi cho N và N+1 cùng tồn tại

- [ ] Đã lập danh sách tất cả reader, writer, producer, consumer, client và job có thể chạy N.
- [ ] Đã xác định backward và forward compatibility cần thiết cho từng contract.
- [ ] API request/response giữ tương thích; field mới có default/nullability và deprecation plan rõ.
- [ ] Enum mới, semantics mới và thay đổi đơn vị đã được kiểm tra với mọi consumer.
- [ ] Database schema được mở rộng trước; không có migration phá hủy trong overlap.
- [ ] Backfill có giới hạn, có thể resume và không ghi đè dữ liệu mới hơn.
- [ ] Event consumer hiểu schema mới trước khi producer phát dữ liệu mới.
- [ ] Cache key/serializer được version hóa hoặc reader hỗ trợ nhiều format.
- [ ] Session, token, config và feature flag có fallback phù hợp.
- [ ] Có mixed-version integration test, replay test và rollback test.
- [ ] Dashboard phân biệt version và theo dõi dependency dùng chung.
- [ ] Runbook nêu rõ điều kiện rollback binary, dữ liệu và event riêng biệt.
- [ ] Chỉ chạy Contract sau khi hết nhu cầu rollback và không còn consumer cũ.

## 16. Nguyên tắc vận hành cần nhớ

Khi N và N+1 cùng tồn tại, mọi ranh giới giao tiếp đều có thể trở thành điểm mất tương thích: API, database, event, cache, session, token, config và client. Hãy xác định reader/writer, kiểm tra cả dữ liệu cũ lẫn mới và ưu tiên thay đổi bổ sung. Dùng Expand → Migrate → Contract để kéo dài thời gian tương thích, nâng consumer trước producer khi cần, và chỉ xóa cấu trúc cũ sau khi không còn binary/client/job phụ thuộc.

Một rollout hoàn tất ở tầng Deployment chưa chắc hoàn tất ở tầng dữ liệu. Khả năng rollback chỉ đáng tin khi phiên bản N còn có thể chạy trên trạng thái mà N+1 đã tạo ra, hoặc có một kế hoạch forward-fix/phục hồi dữ liệu đã được kiểm chứng. Hãy thiết kế điều đó trước khi bắt đầu release, không đợi đến lúc cần quay lại mới kiểm tra.
