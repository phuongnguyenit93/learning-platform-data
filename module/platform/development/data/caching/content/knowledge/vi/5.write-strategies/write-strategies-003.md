# Chiến lược write-behind và hàng đợi ghi trì hoãn

## Mục tiêu học tập

Trong chương **Chiến lược ghi** của module **DATA_CACHING**, bài này tập trung vào cách giảm độ trễ ghi và tải lên nguồn dữ liệu bằng cách hoãn việc ghi xuống database/API. Sau bài học, bạn có thể:

- Mô tả **write-behind** (còn gọi là *write-back*) và phân biệt với write-through, cache-aside/write-around.
- Giải thích sự khác biệt giữa **đã tiếp nhận lệnh ghi**, **đã ghi bền vững vào hàng đợi** và **đã commit vào nguồn dữ liệu có thẩm quyền**.
- Thiết kế luồng ghi trì hoãn bằng hàng đợi, worker và cache, có giới hạn thời gian chờ, dung lượng, độ mới và khả năng phục hồi.
- Phân tích tính đúng đắn: thứ tự cập nhật theo key, ghi trùng, idempotency, giao dịch, phiên bản, đọc sau ghi và xung đột.
- Đánh giá batch, coalescing, retry, dead-letter queue (DLQ), backpressure, cache eviction và nguy cơ mất dữ liệu khi tiến trình lỗi.
- Liên hệ các thành phần **Caffeine, Redis và Spring Cache** với thiết kế write-behind; đo lợi ích thực tế và các chi phí/rủi ro vận hành.

## 1. Write-behind giải quyết vấn đề gì?

Giả sử một hệ thống quản lý cài đặt hiển thị. Người dùng kéo một thanh điều chỉnh liên tục và tạo ra nhiều thao tác cập nhật cùng một cài đặt. Nếu mỗi thao tác đều chờ database commit, thời gian phản hồi sẽ phụ thuộc vào kết nối, transaction và khả năng ghi của database. Các lần ghi liên tiếp có thể cũng chỉ để lại **giá trị cuối cùng** nếu nghiệp vụ cho phép thay thế trạng thái.

**Write-behind** tách **đường tiếp nhận thao tác ghi** khỏi **đường ghi dữ liệu xuống nguồn gốc**:

1. Ứng dụng nhận lệnh cập nhật và kiểm tra các điều kiện cần thiết.
2. Hệ thống lưu lệnh ghi vào một cơ chế đệm/hàng đợi; có thể cập nhật bản sao phục vụ đọc theo chính sách.
3. Ứng dụng trả kết quả tiếp nhận trước khi database commit.
4. Worker đọc các lệnh đang chờ và ghi xuống database/API nguồn vào thời điểm sau đó.
5. Sau khi nguồn xác nhận commit, hệ thống cập nhật trạng thái lệnh, xác nhận xử lý hàng đợi và đồng bộ/invalidate cache liên quan.

Việc trì hoãn **có thể giảm độ trễ cảm nhận của thao tác tiếp nhận**, giảm số lượt ghi nguồn nếu gộp được thay đổi, và làm phẳng các đợt ghi dồn dập. Đổi lại, hệ thống phải quản lý một **khoảng thời gian dữ liệu đang chờ ghi**, cùng những vấn đề về bền vững, thứ tự, xung đột và khả năng quan sát.

**Cảnh báo ngữ nghĩa:** một response “đã nhận để xử lý” khác với “thay đổi đã được commit thành công vào database”. API cần phản ánh trung thực sự khác biệt này.

## 2. So sánh với các chiến lược ghi khác

| Chiến lược | Đường ghi chính | Khi nào client có thể coi ghi thành công? | Đánh đổi chính |
| --- | --- | --- | --- |
| **Write-through** | Ghi đồng bộ qua lớp cache xuống nguồn theo quy tắc triển khai | Khi nguồn đã xác nhận thành công theo hợp đồng | Độ trễ ghi phụ thuộc nguồn; dễ xác định trạng thái commit hơn |
| **Write-behind / write-back** | Lưu thao tác trong tầng đệm/hàng đợi, flush xuống nguồn bất đồng bộ | Có thể xác nhận **đã tiếp nhận** trước khi nguồn commit | Giảm độ trễ tiếp nhận; tăng rủi ro dữ liệu chờ ghi, tính nhất quán và vận hành |
| **Write-around** | Ghi trực tiếp nguồn; không nhất thiết đưa giá trị mới vào cache ngay | Khi nguồn commit thành công | Tránh ô nhiễm cache bởi dữ liệu ít đọc; lần đọc sau có thể cache miss |
| **Cache-aside khi cập nhật** | Ứng dụng ghi nguồn trước, rồi xóa/làm mới cache | Thường sau khi ghi nguồn thành công | Điều khiển tường minh; cần xử lý race/invalidation |

*Write-behind* là một mô hình luồng dữ liệu, không phải tên của một lệnh `SET` Redis hoặc một annotation Spring. Việc ghi vào cache mà **không** có đường chuyển dữ liệu đáng tin cậy đến nguồn gốc chỉ đơn thuần tạo thêm một bản sao, không hoàn thành write-behind.

### 2.1. Khi nào write-behind có thể phù hợp?

Ví dụ:

- Cập nhật trạng thái giao diện, bộ đếm hoặc thống kê có thể hợp nhất theo quy tắc rõ ràng.
- Thu thập sự kiện hoặc log mà điểm tiếp nhận có thể được bảo đảm bằng một log/hàng đợi bền vững.
- Ghi một lượng lớn thay đổi nhỏ và có thể **batch** để giảm số transaction/round trip.
- Một workload mà nghiệp vụ chấp nhận **eventual consistency** giữa trạng thái vừa được tiếp nhận và database nguồn.

Trường hợp cần thận trọng: chuyển tiền, giảm tồn kho để xác nhận đơn hàng, quyền truy cập, ghi nhận thanh toán và các thao tác đòi kết luận giao dịch **đã commit** trước khi báo thành công. Nếu không có hợp đồng rõ cho tình trạng đang chờ, write-behind có thể biến lỗi ghi nguồn thành một thành công giả.

## 3. Luồng tổng thể và điểm xác nhận lệnh ghi

```mermaid
flowchart TD
    A[Client gửi lệnh cập nhật] --> B[API kiểm tra quyền, dữ liệu và định danh thao tác]
    B --> C[Đưa lệnh vào hàng đợi bền vững]
    C -->|Đã xác nhận lưu bền vững| D[Trả ACCEPTED kèm operationId]
    C -->|Lỗi enqueue| E[Trả lỗi, không xác nhận đã tiếp nhận]
    C --> F[Worker nhận lệnh theo chính sách thứ tự]
    F --> G[Transaction ghi nguồn và lưu kết quả xử lý]
    G -->|Commit thành công| H[Phát invalidation/làm mới cache]
    H --> I[Acknowledge lệnh trong hàng đợi]
    G -->|Lỗi có thể thử lại| J[Retry theo giới hạn, quan sát backlog]
    J --> F
    G -->|Lỗi không thể xử lý tự động| K[Ghi trạng thái FAILED, DLQ hoặc can thiệp]
```

Sơ đồ minh họa một thiết kế chọn **hàng đợi bền vững làm nơi lưu lệnh ghi đã được chấp nhận**. Điểm trả `ACCEPTED` xảy ra **sau khi cơ chế hàng đợi xác nhận mức bền vững đã cam kết**. Nó không đồng nghĩa với nguồn đã commit.

Có thể phân loại ba mốc:

| Mốc | Điều thực sự đã xảy ra | Phản hồi thích hợp |
| --- | --- | --- |
| **RECEIVED** | API đã nhận request nhưng chưa lưu an toàn | Chưa xác nhận đã tiếp nhận thành công |
| **ACCEPTED / DURABLY_QUEUED** | Lệnh đã được lưu theo mức bền vững của cơ chế hàng đợi | Có thể trả `202 Accepted` hoặc trạng thái nghiệp vụ `PENDING` |
| **COMMITTED** | Worker đã commit thay đổi ở nguồn có thẩm quyền | Trạng thái `COMMITTED`; có thể thông báo kết quả cuối cùng |
| **REJECTED / FAILED** | Nguồn từ chối vì xung đột hoặc xử lý không hoàn thành | Trả trạng thái cuối và lý do an toàn để client xử lý |

`202 Accepted` trong HTTP chỉ cho biết yêu cầu đã được chấp nhận để xử lý; **không tự bảo đảm xử lý cuối cùng sẽ thành công**. Nếu client cần biết kết quả cuối, cung cấp một cơ chế truy vấn/truyền trạng thái theo `operationId`.

Khi API cần bảo đảm thành công ở nguồn trước khi trả response, hãy chọn đường ghi đồng bộ hoặc một giao thức nghiệp vụ riêng. Không gọi `ACCEPTED` là `COMMITTED` trong metric, audit hoặc UI.

## 4. Hàng đợi trì hoãn ghi phải chứa những gì?

Một lệnh ghi được đưa vào queue nên có đủ thông tin để worker xử lý và thử lại mà không cần suy đoán ngữ cảnh:

```json
{
  "operationId": "op-7dc2",
  "aggregateKey": "settings:tenant-42:device-17",
  "operationType": "REPLACE_STATE",
  "expectedVersion": 8,
  "payload": {
    "brightness": 75
  },
  "acceptedAt": "2026-12-05T03:12:00Z",
  "schemaVersion": 1
}
```

| Trường | Vai trò |
| --- | --- |
| `operationId` | Nhận diện thao tác để chống áp dụng trùng khi retry |
| `aggregateKey` | Khóa định tuyến, giữ thứ tự và nhóm thao tác cùng entity |
| `operationType` | Phân biệt thay thế trạng thái, tăng/giảm, xóa, thêm sự kiện... |
| `expectedVersion` | Điều kiện đồng thời/lạc quan nếu nghiệp vụ cần |
| `payload` | Dữ liệu đủ để worker thực thi theo hợp đồng |
| `acceptedAt` | Đo thời gian chờ từ lúc tiếp nhận đến commit |
| `schemaVersion` | Kiểm soát thay đổi định dạng thông điệp |

**Không đưa bí mật hoặc dữ liệu nhạy cảm không cần thiết vào queue.** Hàng đợi thường có retention, log, retry và DLQ; cần cùng chính sách mã hóa, quyền truy cập và xóa dữ liệu tương ứng. Với payload lớn, cân nhắc lưu dữ liệu ở kho bền vững và đưa **reference an toàn** vào lệnh, nhưng phải đảm bảo reference còn hiệu lực khi retry.

### 4.1. Tách “hàng đợi lệnh” khỏi “cache phục vụ đọc”

Hai mục đích không giống nhau:

- **Queue/log:** ghi nhận các thao tác cần được xử lý; thứ tự, retry và bền vững là trọng tâm.
- **Cache:** cung cấp bản sao đọc nhanh; TTL, eviction và tiết kiệm bộ nhớ là trọng tâm.

Nếu đặt lệnh chưa flush **chỉ trong cache RAM**, một lần crash hoặc eviction có thể làm mất cập nhật đã báo thành công. Một hệ thống write-behind đáng tin cậy thường cần **hàng đợi/log bền vững** hoặc cơ chế phục hồi tương đương trước khi xác nhận tiếp nhận.

**Redis dùng làm cache** và **Redis Streams dùng như hàng đợi** là hai vai trò khác nhau. Cả hai có thể được triển khai trên Redis, nhưng chính sách bền vững, cấu hình persistence, nhân bản, giới hạn bộ nhớ và xử lý lỗi phải đáp ứng yêu cầu riêng của từng vai trò. Redis AOF/replication không nên được mặc định coi là cam kết “không bao giờ mất thao tác”.

## 5. Quyết định bền vững và điểm ACK

### 5.1. Vì sao chỉ ghi Caffeine rồi trả thành công là rủi ro?

Giả sử request cập nhật `brightness=75`:

```text
T1  API ghi Caffeine trong RAM và trả "thành công"
T2  Ứng dụng crash trước khi worker ghi database
T3  Tiến trình khởi động lại, bản cache RAM biến mất
T4  Database vẫn giữ brightness=30
```

Người dùng nhận được thông báo thành công nhưng thay đổi không tồn tại ở nguồn. Nếu nghiệp vụ chỉ xem đây là một cập nhật có thể mất (*best effort*), có thể chấp nhận sau khi nói rõ hợp đồng. Nếu muốn lưu thay đổi đáng tin cậy, cách làm trên không đủ.

### 5.2. Mức bền vững của queue phải được định nghĩa

Một số lựa chọn và giới hạn:

| Cơ chế | Ưu điểm | Giới hạn cần đánh giá |
| --- | --- | --- |
| Hàng đợi trong RAM của JVM | Rất nhanh, triển khai đơn giản | Mất dữ liệu khi crash/restart nếu không có log phục hồi |
| Redis Streams | Consumer group, pending entry và cơ chế ack/reclaim | Phụ thuộc cấu hình persistence, replication, eviction, trimming, failover và khả năng vận hành |
| Log/message broker bền vững | Replay, phân vùng theo key, lưu giữ message | Cần xác định mức ack, replication, thứ tự và vòng đời dữ liệu |
| Bảng command/outbox bền vững trong database | Có thể tận dụng transaction để lưu yêu cầu | API phải chịu chi phí ghi vào kho bền vững; thiết kế polling/cleanup phù hợp |

**Nhìn vào chữ “durable” trong tên công nghệ là chưa đủ.** Cần biết sự kiện mất điện, failover, mất node, replication chưa hoàn tất và retention tác động thế nào đến những lệnh đã được API xác nhận.

### 5.3. Không ACK queue trước khi nguồn commit

Trong thiết kế worker theo kiểu *at-least-once*:

1. Worker nhận một message.
2. Thực thi thay đổi trong transaction nguồn; lưu kết quả chống trùng và thông tin invalidation nếu cần.
3. Sau khi transaction **commit thành công**, ACK message để queue có thể bỏ trạng thái cần xử lý.
4. Nếu worker crash trước ACK, message có thể được chuyển giao lại; **idempotency** phải ngăn cập nhật lặp.

Nếu ACK trước commit và sau đó worker crash, queue có thể bỏ message dù nguồn chưa nhận thay đổi. Ngược lại, commit thành công nhưng ACK thất bại khiến message được xử lý lại; đây là lý do cần thiết kế **at-least-once + idempotency**, thay vì kỳ vọng tự nhiên có “exactly once” trên nhiều hệ thống độc lập.

Với event invalidation, nếu phát trực tiếp sau commit mà process crash trước khi phát, cache có thể cũ. Một **transactional outbox ở nguồn** có thể lưu sự kiện invalidation trong cùng transaction với cập nhật nghiệp vụ, sau đó một publisher phát sự kiện; subscriber vẫn cần xử lý lặp/trễ và kiểm soát phiên bản.

## 6. Đảm bảo thứ tự, idempotency và tránh ghi lùi

### 6.1. Thứ tự phải xác định theo key hoặc aggregate

Giả sử hai lệnh đến theo thứ tự:

```text
op-101: SET brightness = 20
op-102: SET brightness = 75
```

Nếu worker xử lý `op-102` trước, rồi `op-101` sau, database kết thúc ở `20` dù thao tác cuối của người dùng là `75`.

Khi thứ tự có ý nghĩa, cần:

- Định tuyến lệnh của **cùng aggregateKey** vào cùng một partition hoặc kênh có cơ chế bảo đảm thứ tự thích hợp.
- Kiểm soát concurrency trong worker; có partition không đồng nghĩa các handler bất đồng bộ luôn commit đúng thứ tự.
- Sử dụng version/sequence **có phạm vi theo key**; nguồn có thể bỏ qua hoặc từ chối lệnh cũ.
- Nếu có nhiều điểm phát sinh cùng key, thống nhất nơi cấp sequence và chính sách giải quyết xung đột.

Không cần một thứ tự tuyệt đối cho toàn hệ thống nếu nghiệp vụ chỉ yêu cầu thứ tự theo từng entity. Một global queue duy nhất có thể tạo điểm nghẽn không cần thiết.

### 6.2. Idempotency phải tồn tại tại ranh giới ghi nguồn

Ví dụ, `ADD inventory + 5` không idempotent nếu thực thi hai lần. Cùng một message có thể được nhận lại sau khi worker commit thành công nhưng mất ACK.

Giải pháp thường gặp: trong **cùng transaction nguồn**, kiểm tra `operationId` đã xử lý chưa, áp dụng nghiệp vụ nếu chưa, rồi ghi lại kết quả xử lý. Nếu transaction rollback, cả thao tác và ghi nhận idempotency rollback cùng nhau.

Ví dụ mã giả:

```java
void process(WriteCommand command) {
    database.inTransaction(tx -> {
        if (tx.wasProcessed(command.operationId())) {
            return;
        }

        ApplyResult result = tx.applyWithVersionCheck(
                command.aggregateKey(),
                command.expectedVersion(),
                command.payload());

        tx.recordOperationResult(command.operationId(), result);
        if (result.isCommitted()) {
            tx.recordInvalidationEvent(command.aggregateKey(),
                                       result.newVersion());
        }
    });

    // Chỉ ACK khi transaction ở trên đã commit thành công.
    queue.ack(command);
}
```

Đây là **mã giả**, không phải API của một framework. Trong thực tế phải định nghĩa rõ cách xử lý kết quả `CONFLICT` hoặc `REJECTED`: ghi trạng thái cuối, thông báo client và ACK nếu không cần retry; không lặp vô hạn một lệnh đã bị từ chối theo quy tắc nghiệp vụ.

Nếu commit thành công nhưng ACK thất bại, lần xử lý tiếp theo tìm thấy `operationId` đã xử lý và có thể ACK an toàn. Bảo vệ này đòi **kho dedup bền vững với thời gian giữ đủ dài**; cache RAM chỉ lưu operation ID có thể mất sau restart.

### 6.3. Ghi điều kiện theo version

Một thao tác thay thế có thể dùng `expectedVersion` hoặc `sequence` trong database:

```sql
UPDATE device_settings
SET brightness = :brightness,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND device_id = :device_id
  AND version = :expected_version;
```

Nếu số hàng cập nhật bằng `0`, có thể đã xảy ra xung đột phiên bản hoặc entity không tồn tại. Worker phải phân biệt và xử lý theo hợp đồng; không trả về thành công cuối cùng khi nguồn từ chối ghi. Trường hợp ứng dụng sử dụng cơ chế “giá trị cuối thắng”, vẫn cần quy tắc xác định thế nào là “cuối” dựa trên sequence đáng tin, thay vì thời điểm worker bất kỳ hoàn thành.

### 6.4. Không có giao dịch nguyên tử xuyên queue, cache và database chỉ bằng vài lệnh

Một ví dụ thường thấy:

```text
1. cache.put(key, newValue)
2. queue.publish(updateCommand)
3. return success
```

Nếu bước 1 thành công nhưng bước 2 lỗi, người dùng có thể đọc giá trị “mới” từ cache nhưng database không bao giờ cập nhật. Đảo thứ tự hai bước giảm một dạng lỗi, nhưng nếu enqueue thành công rồi cache update thất bại, read-your-writes có thể không được đáp ứng.

Một cách thiết kế rõ ràng hơn là:

1. **Ghi lệnh bền vững thành công trước** rồi xác nhận `ACCEPTED`.
2. Cập nhật cache ở chế độ **best effort**, gắn trạng thái `PENDING`; đọc qua cache có thể xem đây là giá trị tạm, không phải dữ liệu đã commit.
3. Có endpoint hoặc subscription tra cứu **operation status** từ kho trạng thái bền vững.
4. Khi nguồn commit, phát invalidation/làm mới cache dựa trên version và kết quả cuối cùng.

Điều này vẫn **không tự bảo đảm read-your-writes** nếu một cache instance không thấy giá trị đang chờ. Nếu cần cam kết đó, phải thiết kế cách đọc theo phiên/operation từ nguồn trạng thái pending đáng tin cậy, hoặc dùng đường ghi đồng bộ cho trường hợp yêu cầu.

## 7. Tác động đến các mô hình nhất quán

Với write-behind, giữa lúc API trả `ACCEPTED` và database commit có một **cửa sổ bất đồng bộ**.

| Mức kỳ vọng | Ý nghĩa | Điều cần thiết |
| --- | --- | --- |
| **Eventual consistency** | Khi queue được xử lý thành công và không còn cập nhật, nguồn cuối cùng sẽ phản ánh trạng thái mới | Queue không mất message, worker hoạt động, retry/reconciliation |
| **Read-your-writes** | Client nhìn thấy cập nhật của chính mình sau khi được tiếp nhận | Overlay pending được chia sẻ/định tuyến hoặc chờ commit trước khi đọc |
| **Monotonic reads** | Client không thấy phiên bản thấp hơn sau khi từng thấy phiên bản cao hơn | Version-aware reads, session tracking hoặc quy tắc chọn tầng cache |
| **Strong consistency tại commit** | Khi báo ghi thành công, nguồn có thẩm quyền đã commit | Xác nhận sau commit; write-behind thuần với ACK sớm không đáp ứng |

Lưu ý: nếu cache tiếp tục trả giá trị `PENDING` nhưng worker cuối cùng từ chối thao tác do vi phạm constraint, ứng dụng phải **rollback/đánh dấu rejected** ở cache và phản ánh trạng thái chính xác cho người dùng. Việc kiểm tra định dạng trước enqueue không thay thế kiểm tra constraint, tồn kho hay xung đột ở nguồn tại thời điểm commit.

Đặc biệt, nguồn có các writer **bỏ qua hàng đợi** sẽ làm tăng khả năng xung đột và ghi đè. Cần xác định điểm ghi duy nhất hoặc có version/transaction xử lý tất cả writer.

## 8. Batch và coalescing: hai cách giảm số lần ghi nguồn khác nhau

### 8.1. Batch nhiều lệnh

Batching gom nhiều thao tác để gửi nguồn trong một lần trao đổi hoặc một transaction phù hợp:

```text
Queue: op1, op2, op3, op4, op5
Worker: flush batch [op1..op5] -> database
```

Lợi ích có thể gồm giảm overhead round trip, amortize transaction và tăng throughput. Tuy nhiên:

- Một batch lỗi cần được **phân loại**: retry cả batch có thể gây xử lý trùng nếu một phần đã commit.
- Một lệnh lỗi có thể cản nhiều lệnh hợp lệ khác nếu không có chính sách tách batch.
- Batch quá lớn tăng latency commit và bộ nhớ worker, gây áp lực lock/transaction lên database.
- Không đảm bảo giữ đúng thứ tự theo key nếu các batch xử lý song song tùy ý.

Ví dụ chính sách `flush khi đạt 200 message hoặc sau 100 ms` chỉ là điểm bắt đầu để thử, không phải mức cấu hình tối ưu phổ quát.

### 8.2. Coalescing nhiều lần ghi cùng key

Nếu nghiệp vụ có thao tác **thay thế toàn bộ trạng thái**:

```text
SET brightness = 20
SET brightness = 45
SET brightness = 75

Trạng thái cuối mong muốn: brightness = 75
```

Trong một khoảng gom, worker có thể chỉ cần ghi `75` nếu chắc chắn **các trạng thái trung gian không có hiệu ứng nghiệp vụ cần giữ**, thứ tự theo key được bảo đảm và hệ thống không phải phát kết quả riêng cho từng cập nhật trung gian.

Không thể tùy tiện coalesce:

- `INCREMENT counter BY 1` nếu bỏ mất tác vụ tăng.
- `DEBIT balance 100` hoặc `RESERVE stock 1` vì từng thao tác mang tác dụng nghiệp vụ.
- Sự kiện bắt buộc được lưu audit nguyên vẹn.
- Các lệnh với điều kiện version/constraint khác nhau cần phản hồi riêng.

**Bền vững của dữ liệu nhận vào vẫn phải tính đủ.** Nếu coalescing chỉ xảy ra trong RAM trước khi lệnh được lưu bền vững, crash có thể làm mất các thao tác đã được công nhận. Một thiết kế có thể giữ các lệnh trong durable log rồi coalesce ở worker; khi đó giảm số ghi vào database nhưng không giảm số message ghi vào log.

### 8.3. Ví dụ số liệu giảm tải

Giả sử một bộ cấu hình nhận `1.000 cập nhật/giây`, tập trung vào `100 key`. Nếu trong mỗi cửa sổ 1 giây, mỗi key được cập nhật nhiều lần và **chỉ giá trị cuối cùng có ý nghĩa**, worker có thể ghi tối đa khoảng `100 trạng thái/giây` thay vì 1.000, tức giảm số phép ghi nguồn đến **90%** trong giả định này.

Con số đó không bao gồm chi phí ghi 1.000 command vào queue, việc giữ trạng thái pending, retry, invalidation và các ràng buộc khác. Nếu 1.000 cập nhật đều có tác dụng nghiệp vụ riêng, **không được suy ra có thể giảm còn 100 ghi**.

## 9. TTL, eviction và dirty entry trong write-behind

Một entry **dirty/pending** là giá trị đã được chấp nhận ở tầng đệm nhưng nguồn chưa commit thay đổi tương ứng.

Điểm dễ sai: áp TTL hoặc eviction cache theo quy tắc đọc mà không quan tâm việc **lệnh ghi đã được lưu bền vững hay chưa**.

| Tình huống | Nếu thiết kế sai | Thiết kế cần hướng tới |
| --- | --- | --- |
| Pending value bị eviction khỏi Caffeine | Có thể mất cập nhật nếu chỉ lưu trong RAM | Durable queue/log giữ lệnh độc lập với tuổi cache |
| Redis cache key hết TTL | Đọc lại nguồn cũ trước khi worker flush | Định nghĩa đọc pending hoặc trạng thái `ACCEPTED`; không hứa read-your-writes nếu chưa đáp ứng |
| Một pending value cũ ghi đè value mới | Cache bị “đi lùi” | Version/sequence, ghi có điều kiện và invalidation đúng |
| Flush batch quá chậm | Queue backlog tăng, dữ liệu nguồn cũ lâu | Giám sát lag, autoscale trong giới hạn nguồn, backpressure |
| Cache server restart | Bản sao có thể mất; queue cũng có thể mất nếu dùng chung mà persistence không đủ | Tách yêu cầu bền vững của queue và bộ nhớ cache, kiểm thử phục hồi |

**TTL không phải bộ hẹn giờ bảo đảm flush thành công.** Một entry có TTL 5 phút không đảm bảo worker đã ghi DB trước 5 phút; cần SLA riêng cho **accepted-to-commit latency**, timeout, retry và trạng thái lỗi.

Nếu chọn thiết kế lưu dirty state trong cache, phải có cơ chế **không làm mất dirty state khi eviction**, ghi bền vững trước eviction hoặc phục hồi từ durable log. Trong nhiều kiến trúc, việc để queue là nguồn thao tác pending giúp tách nhiệm vụ này rõ hơn.

## 10. Retry, DLQ, backpressure và phục hồi lỗi

### 10.1. Retry cần phân loại lỗi

| Lỗi | Hành vi thường phù hợp |
| --- | --- |
| Database timeout hoặc mất kết nối tạm thời | Retry có backoff/jitter và giới hạn |
| Deadlock/serialization failure có thể thử lại | Retry transaction một cách an toàn, idempotent |
| Vi phạm constraint nghiệp vụ không thể tự sửa | Ghi `REJECTED`, phản hồi kết quả cuối; không retry vô hạn |
| Message sai schema/poison message | Cách ly trong DLQ và cảnh báo |
| Worker đã commit nhưng mất ACK | Có thể phát lại; idempotency tránh áp dụng hai lần |
| Queue/persistence gặp sự cố | Ngừng xác nhận `ACCEPTED` khi không đạt cam kết bền vững |

**DLQ không tự sửa lỗi**. Cần có người/cơ chế kiểm tra, sửa và replay theo thứ tự/version; một message cũ replay sai có thể ghi đè dữ liệu hiện tại. Một command bị từ chối vì xung đột không nhất thiết phù hợp gửi DLQ để tự chạy lại mãi.

### 10.2. Backpressure là bắt buộc khi tốc độ vào vượt tốc độ ra

Gọi:

- `λ`: số lệnh mới được chấp nhận mỗi giây.
- `μ`: số lệnh worker xử lý và đưa tới kết quả cuối mỗi giây.
- `B`: backlog hiện tại.

Xấp xỉ trên một khoảng đo `Δt`:

```text
B_new ≈ max(0, B_old + (λ - μ) × Δt)
```

Ví dụ:

- API tiếp nhận `1.000 lệnh/giây`.
- Worker xử lý được `800 lệnh/giây`.
- Backlog tăng khoảng `200 lệnh/giây`.
- Sau `5 phút`, nếu bắt đầu từ 0 và tốc độ không đổi, backlog khoảng `60.000 lệnh`.
- Nếu mỗi message trung bình `2 KiB` payload, dữ liệu thuần đã khoảng `117 MiB`, chưa tính index, overhead, replica và retention.

Khi nguồn xử lý chậm lâu dài, **chỉ tăng dung lượng queue sẽ trì hoãn sự cố**. Cần áp dụng backpressure: giới hạn số lệnh đang chờ theo tenant/endpoint, giảm tốc độ tiếp nhận, thông báo tạm quá tải, tăng worker khi nguồn còn năng lực, hoặc chọn chế độ xử lý đồng bộ/thất bại có kiểm soát.

### 10.3. Quy trình phục hồi phải có

Một runbook tối thiểu trả lời:

1. Khi queue đầy hoặc không bền vững, API có dừng xác nhận ghi mới hay không?
2. Nếu worker restart, message chưa ACK được tìm và xử lý lại bằng cách nào?
3. Khi cùng `operationId` được giao nhiều lần, dedup tồn tại bao lâu?
4. Nếu database phục hồi sau outage, có thể tăng tốc drain queue đến mức nào mà không gây quá tải?
5. Nếu có poison message hoặc conflict, làm sao cập nhật `FAILED/REJECTED` cho client?
6. Khi cần replay, có đảm bảo không đảo thứ tự theo aggregate hoặc ghi đè phiên bản mới?
7. Có đối soát giữa **lệnh ACCEPTED**, **lệnh COMMITTED** và **lệnh còn pending** để phát hiện mất message không?

Nên kiểm thử có chủ đích: crash sau enqueue, crash trước commit, crash sau commit nhưng trước ACK, mạng chia cắt, failover queue, database chậm, dữ liệu cache bị eviction và replay sau DLQ.

## 11. Triển khai tham khảo với Caffeine, Redis và Spring Cache

Ba công nghệ phục vụ các phần khác nhau của thiết kế. Chúng **không mặc định cùng nhau tạo ra một pipeline write-behind an toàn**.

### 11.1. Caffeine: cache tại JVM, không phải durable write queue

Caffeine phù hợp với cache gần ứng dụng, số lượng key và TTL được giới hạn. Nó không biến các lần `put` thành transaction ghi xuống database khi ứng dụng crash.

Ví dụ minh họa lưu trạng thái pending để đọc nhanh trong một instance:

```java
record PendingView<T>(
        T value,
        String operationId,
        String status
) {}

Cache<String, PendingView<DeviceSettings>> localView =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build();
```

Phần quan trọng là **lệnh ghi đã được đưa vào durable queue trước khi API xác nhận tiếp nhận**. `localView` chỉ là một bản sao phục vụ đọc có thể bị eviction. Không lấy Caffeine làm sổ cái duy nhất của các lệnh đang chờ. Khi có nhiều instance, Caffeine ở instance A không tự đồng bộ giá trị pending sang instance B.

### 11.2. Redis: cache dùng chung và lựa chọn Redis Streams làm queue

Redis có thể lưu cache theo key, hoặc dùng **Streams** làm hàng đợi. Ví dụ lệnh minh họa:

```text
XADD device-write-commands * operationId op-7dc2 aggregateKey settings:tenant-42:device-17 value 75
```

Ứng dụng có thể nhận stream ID sau `XADD`, nhưng **nhận stream ID không tự chứng minh mức lưu bền vững đủ theo yêu cầu khi mất node/failover**. Cần thiết kế cấu hình persistence/replication và cơ chế xác nhận phù hợp trước khi trả `ACCEPTED`.

Consumer group đọc message, worker ghi DB rồi mới `XACK`; message chưa ACK có thể nằm trong pending entries list và cần cơ chế claim/recovery khi consumer chết. Cần kiểm soát `XTRIM`/retention để không loại các message chưa được xử lý mà hệ thống vẫn cần. Các consumer chạy song song không mặc định bảo đảm **thứ tự commit cho cùng aggregate**; phải bổ sung partitioning, điều phối hoặc version.

Nếu dùng Redis vừa để cache vừa để chứa stream, cần kiểm tra tác động của `maxmemory` và chính sách eviction. **Không để chính sách giữ cache thông thường khiến hàng đợi ghi đã được xác nhận bị mất.** Với tính bền vững yêu cầu cao, có thể cần triển khai queue trên hạ tầng tách biệt với cache.

### 11.3. Spring Cache: annotation không tự triển khai write-behind

`@CachePut` thường cập nhật entry cache khi phương thức được gọi, còn `@CacheEvict` xóa cache theo quy tắc proxy; **chúng không tự tạo durable queue hay worker commit sau đó**. Ví dụ sau minh họa *đường tiếp nhận*:

```java
public record AcceptedWrite(String operationId, String status) {}

public AcceptedWrite acceptUpdate(UpdateCommand command) {
    validateRequest(command);

    // publishDurably phải chỉ trả về sau khi cơ chế queue
    // xác nhận mức bền vững đã cam kết.
    durableQueue.publishDurably(
            command.aggregateKey(),
            command.operationId(),
            command);

    // Cập nhật cache chỉ best effort, không phải nguồn chân lý.
    try {
        pendingViewCache.put(command.aggregateKey(),
                new PendingView<>(command.newValue(),
                                  command.operationId(),
                                  "PENDING"));
    } catch (RuntimeException cacheFailure) {
        metrics.recordPendingViewFailure(cacheFailure);
    }

    return new AcceptedWrite(command.operationId(), "ACCEPTED");
}
```

Các interface trên là **mã giả theo phong cách Java**, không phải API thật của Spring hay Redis. Worker cần có transaction nguồn, dedup theo `operationId`, version check, trạng thái cuối và ACK sau commit như phần trước. Nếu cache pending ghi thất bại, response vẫn có thể là `ACCEPTED` vì queue đã lưu thành công, nhưng ứng dụng **không được hứa** rằng mọi lần đọc ngay lập tức đều thấy giá trị mới.

Trong Spring, có thể dùng các thành phần khác như thư viện client message broker, transaction service, repository, scheduler và Redis/Caffeine cache provider để lắp ghép. `@Transactional` chỉ bảo đảm transaction trên tài nguyên được quản lý; nó **không tự tạo một giao dịch nguyên tử giữa database và một broker độc lập**.

## 12. Đo hiệu quả vận hành đúng nghĩa

Write-behind có thể cải thiện **latency nhận lệnh** nhưng làm tăng **latency đến commit**. Vì vậy phải báo cáo hai loại độ trễ riêng, tránh dùng một chỉ số trung bình để tạo cảm giác hệ thống nhanh hơn toàn diện.

| Chỉ số | Ý nghĩa | Dấu hiệu cần cảnh báo |
| --- | --- | --- |
| **Accepted latency p50/p95/p99** | Thời gian từ request tới khi hàng đợi xác nhận tiếp nhận | Enqueue chậm, queue overload |
| **Accepted-to-commit p50/p95/p99** | Thời gian từ lúc nhận lệnh đến khi nguồn commit | Dữ liệu chờ lâu, không đạt SLA độ mới |
| **Queue backlog (count/bytes)** | Số lượng/dung lượng lệnh đang chờ | Lượng nhận vào vượt lượng xử lý |
| **Oldest pending age** | Tuổi lệnh lâu nhất chưa hoàn thành | Có message kẹt, poison message hoặc partition chậm |
| **Enqueue/commit rate** | Tốc độ nhận vào và xử lý cuối | Chênh lệch dài hạn, backlog tăng |
| **Retry, duplicate, DLQ, failed rate** | Độ tin cậy của pipeline | Lỗi kéo dài, conflict, retry vô hạn |
| **Source write QPS và transaction cost** | Mức giảm tải ghi xuống database | Chỉ batch/coalesce mới chắc chắn có cơ hội giảm lượt ghi |
| **Read-after-write inconsistency** | Tỷ lệ đọc thấy trạng thái cũ so với lệnh đã nhận | Cam kết đọc sau ghi không đạt |
| **Cache hit/miss, eviction, memory** | Hiệu quả và chi phí tầng cache | Pending view bị đẩy, giá trị cũ bị phục vụ |
| **Reconciliation mismatch** | Lệnh ACCEPTED thiếu kết quả cuối hoặc không khớp database | Có nguy cơ mất dữ liệu/log và lỗi ghi |

Ngoài p95/p99, nên xem phân bố theo **tenant, domain, aggregate nóng và partition**. Một key cực nóng có thể làm tắc một partition dù độ trễ trung bình toàn queue vẫn tốt.

### 12.1. So sánh trước và sau cần có cùng điều kiện

Ví dụ, với một workload gồm các cập nhật trạng thái có thể coalesce:

- Trước: 1.000 request ghi/giây, mỗi request chờ database; độ trễ phản hồi p95 là 180 ms.
- Sau: 1.000 request/giây được ghi vào durable queue; p95 của `ACCEPTED` là 20 ms.
- Nhưng p95 accepted-to-commit là 1,5 giây và số cập nhật không có kết quả cuối cần được theo dõi.

Có thể nói **độ trễ tiếp nhận giảm** theo giả định; không được nói “database luôn ghi nhanh hơn” hoặc “mọi thay đổi đã hoàn tất trong 20 ms”. Cần kiểm chứng dữ liệu không bị mất, yêu cầu về độ mới được đáp ứng và chi phí queue/worker không vượt lợi ích.

### 12.2. Đặt SLA cho độ trễ và trạng thái chờ

Một hợp đồng có thể quy định:

- `ACCEPTED` chỉ sau khi enqueue bền vững; trả `operationId` để tra cứu.
- Bình thường, 99% lệnh đạt `COMMITTED` trong 5 giây (mục tiêu minh họa).
- Khi queue không đảm bảo mức bền vững, tạm từ chối tiếp nhận thay vì trả thành công giả.
- Khi conflict hoặc lỗi không phục hồi, lệnh chuyển `REJECTED/FAILED` và có cơ chế thông báo.
- Có quy tắc giới hạn backlog và cảnh báo khi `oldest pending age` vượt ngân sách.

Đây là **ví dụ mục tiêu vận hành**; giá trị thật phải do nghiệp vụ, năng lực nguồn dữ liệu và kịch bản lỗi quyết định.

## 13. Bài tập tình huống

Dịch vụ cấu hình thiết bị nhận **1.000 thao tác thay đổi/giây**. Có 100 thiết bị đang hoạt động, mỗi thao tác `SET brightness` thay thế giá trị trước. Nhóm muốn chuyển từ write-through sang write-behind. Worker ghi DB bền vững, queue nhận message đã được lưu bền vững. Trong lúc database chậm, hàng đợi có tốc độ nhận `1.000 lệnh/giây` nhưng worker chỉ xử lý `800 lệnh/giây`.

**Câu hỏi:**

1. Khi API trả `202 Accepted`, liệu giá trị mới đã commit xuống database chưa? Client cần cơ chế nào để biết kết quả cuối?
2. Nếu nhóm chỉ ghi giá trị vào Caffeine trước rồi trả thành công, sự cố gì xảy ra khi JVM crash?
3. Vì sao coalescing có thể giảm số ghi database với `SET brightness` nhưng không được bỏ bớt các lệnh `INCREMENT balance`?
4. Nếu backlog bắt đầu bằng 0, sau 5 phút với tốc độ vào/ra trên sẽ có khoảng bao nhiêu message tồn?
5. Nếu mỗi message trung bình 2 KiB, backlog này chứa khoảng bao nhiêu dữ liệu thuần?
6. Worker A đã commit lệnh nhưng crash trước ACK, còn queue phát lại message đó: điều gì cần có để tránh áp dụng hai lần?
7. Nếu lệnh cập nhật thứ hai hoàn thành trước lệnh đầu tiên cho cùng thiết bị, cần cơ chế nào để không ghi lùi?
8. Cache pending hết TTL trước khi worker ghi nguồn: chỉ riêng TTL có bảo đảm dữ liệu không mất và read-your-writes không?
9. Những chỉ số nào sẽ cho biết việc đáp ứng API nhanh hơn đang đánh đổi bằng thời gian chờ commit quá lâu?
10. Nếu hệ thống dùng Spring Cache + Redis, hai annotation `@CachePut` và `@CacheEvict` có đủ để tạo pipeline write-behind đáng tin cậy không?

**Gợi ý đối chiếu:**

- `202` nên biểu thị **đã tiếp nhận để xử lý**; cần `operationId` và trạng thái `PENDING/COMMITTED/REJECTED`.
- Caffeine chỉ ở RAM; mất tiến trình trước flush có thể mất thao tác nếu chưa có durable queue.
- `SET` chỉ cần trạng thái cuối **khi không có hiệu ứng trung gian bắt buộc**; `INCREMENT`, giao dịch hoặc audit có thể không được coalesce.
- Backlog tăng khoảng `1.000 - 800 = 200 message/giây`; 5 phút là `300 giây` nên có `200 × 300 = 60.000 message`.
- Dữ liệu thuần là `60.000 × 2 KiB = 120.000 KiB ≈ 117,2 MiB`, chưa tính overhead và nhân bản.
- Dedup bền vững theo `operationId` trong cùng transaction nguồn và ACK sau commit ngăn áp dụng trùng.
- Định tuyến theo aggregate, đảm bảo xử lý theo thứ tự và/hoặc version check tại database giúp chống ghi lùi.
- TTL/eviction cache không phải cơ chế bền vững cho lệnh. Read-your-writes cần overlay pending hoặc chờ commit theo thiết kế riêng.
- Quan sát **accepted-to-commit p95/p99, oldest pending age, backlog, retry/DLQ và độ lệch đọc sau ghi**.
- Spring Cache quản lý thao tác cache; cần thêm durable queue/log, worker, transaction nguồn, idempotency, xử lý trạng thái và cơ chế phục hồi.

## Ghi nhớ

**Write-behind giảm độ trễ tiếp nhận bằng cách trì hoãn ghi vào nguồn có thẩm quyền; nó đưa tính nhất quán và độ bền của dữ liệu đang chờ thành trách nhiệm thiết kế.** Hãy phân biệt `ACCEPTED` và `COMMITTED`, lưu thao tác vào cơ chế bền vững phù hợp trước khi xác nhận, xử lý mỗi thao tác với thứ tự/version và idempotency rõ ràng, rồi ACK sau khi nguồn commit. Batch/coalescing chỉ hợp lệ khi giữ đúng ngữ nghĩa nghiệp vụ. TTL và eviction của cache không thay thế durable queue; retry, DLQ, backpressure và đối soát là một phần của hệ thống. Caffeine, Redis và Spring Cache có thể đảm nhiệm các phần của kiến trúc, nhưng cần tự thiết kế đường ghi trì hoãn và xác minh bằng số liệu về **độ trễ tiếp nhận, độ trễ commit, tải nguồn, dung lượng và tính đúng đắn**.
