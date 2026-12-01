# Kiểm chứng tương thích giữa các phiên bản ứng dụng cùng tồn tại

Trong một lần triển khai rolling, blue-green hoặc canary, nhiều phiên bản ứng dụng có thể cùng hoạt động trong một khoảng thời gian. Phiên bản mới được khởi động trước khi toàn bộ phiên bản cũ dừng; request đang chạy có thể tiếp tục trên instance cũ; worker cũ và mới có thể cùng đọc một queue; các job định kỳ có thể chạy từ cả hai phiên bản. Nếu một phiên bản thay đổi schema hoặc giao thức theo cách phiên bản còn lại không hiểu, hệ thống có thể lỗi dù từng phiên bản hoạt động tốt khi chạy riêng.

Kiểm chứng tương thích giữa các phiên bản cùng tồn tại là quá trình xác định và thử nghiệm những tổ hợp phiên bản ứng dụng, schema dữ liệu, API, message và cấu hình có thể xuất hiện trong lúc triển khai, rollback hoặc phục hồi. Mục tiêu là bảo đảm các phiên bản đang chạy có thể đọc, ghi, trao đổi và xử lý dữ liệu theo hợp đồng tương thích trong suốt cửa sổ chuyển đổi.

Trong Operational Readiness, nhóm cần chứng minh một release không yêu cầu mọi instance chuyển phiên bản cùng một lúc nếu chiến lược triển khai cho phép coexistence. Cần kiểm tra cả chiều tương thích ngược và tương thích xuôi, trình tự migration, hành vi worker, dữ liệu đang được ghi, rollback và điều kiện dọn bỏ cấu trúc cũ. Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đây là một phần của kiểm soát thay đổi dữ liệu, khả năng phục hồi, SLI/SLO và quyết định Go/No-Go trước production.

## Vì sao các phiên bản có thể cùng tồn tại?

Một hệ thống production hiếm khi thay toàn bộ tiến trình tại đúng một thời điểm. Các trường hợp phổ biến gồm:

- Rolling update thay từng replica trong khi replica cũ vẫn phục vụ.
- Blue-green giữ cả môi trường cũ và mới trong giai đoạn chuyển traffic.
- Canary chỉ đưa một phần request đến phiên bản mới.
- Autoscaling tạo instance mới trong khi instance cũ chưa bị loại bỏ.
- Worker, scheduler hoặc consumer được cập nhật theo từng nhóm độc lập với API.
- Request dài, WebSocket, stream hoặc job nền tiếp tục sau khi rollout bắt đầu.
- Rollback đưa phiên bản cũ trở lại sau khi phiên bản mới đã ghi dữ liệu.
- Nhiều region hoặc cluster triển khai ở thời điểm khác nhau.
- Ứng dụng mobile, desktop hoặc tích hợp đối tác cập nhật chậm hơn backend.

Vì vậy, cửa sổ tương thích có thể dài hơn thời gian rollout. Một API mới có thể được triển khai hôm nay nhưng client cũ vẫn gọi nó trong nhiều tuần. Một worker mới có thể ghi message theo schema mới trong khi consumer cũ vẫn còn chạy. Một migration có thể thêm cột mới nhưng phiên bản cũ vẫn ghi vào cột cũ cho đến khi được loại bỏ.

Không chỉ kiểm tra phiên bản `N` và `N+1` chạy riêng. Cần kiểm tra những cặp có thể thực sự gặp nhau: ứng dụng cũ với schema mới, ứng dụng mới với schema cũ trong giai đoạn trước migration, producer cũ với consumer mới, producer mới với consumer cũ, và phiên bản cũ sau khi phiên bản mới đã ghi dữ liệu.

## Các chiều tương thích cần xem xét

Tương thích không chỉ là ứng dụng có khởi động được với database. Các hợp đồng dữ liệu và giao tiếp khác nhau có thể thay đổi độc lập.

| Chiều tương thích | Điều cần xác minh | Ví dụ sai khác gây lỗi |
|---|---|---|
| Application ↔ Database schema | Cột, bảng, kiểu dữ liệu, constraint, index, default và semantics truy vấn | Phiên bản cũ insert không chỉ định cột mới `NOT NULL` không có default |
| Application ↔ API | Request/response fields, status, validation, semantics và authentication | Backend bỏ field mà client cũ còn đọc hoặc đổi ý nghĩa mã lỗi |
| Producer ↔ Consumer | Event/message schema, field bắt buộc, enum, ordering và version | Producer mới gửi enum value mà consumer cũ không nhận biết |
| Worker ↔ Queue/Job state | Payload, checkpoint, lock, lease, retry và trạng thái công việc | Worker cũ đọc message mới nhưng không hiểu trạng thái mới |
| Application ↔ Cache | Key format, serialization, TTL và invalidation | Phiên bản mới ghi object serialization mà phiên bản cũ không giải mã được |
| Application ↔ Session/Token | Session format, cookie, token claims và key rotation | Phiên bản cũ không đọc được session được phiên bản mới ghi |
| Application ↔ Search/Index | Mapping, analyzer, document shape và alias | Phiên bản cũ ghi document không phù hợp mapping mới |
| Application ↔ Configuration | Feature flag, environment variable và default | Phiên bản cũ không hiểu giá trị cấu hình mới hoặc flag bật quá sớm |
| Application ↔ File/Object format | Schema file, metadata, compression và encryption | Phiên bản cũ không đọc file mới được ghi trong shared bucket |
| Application ↔ External client | SDK, webhook, partner contract và protocol | Đối tác gửi payload cũ sau khi endpoint mới bỏ field tương thích |

Mỗi chiều cần ghi rõ ai là producer, ai là consumer, hợp đồng nào được dùng và khoảng thời gian hai phiên bản có thể cùng tồn tại. Nếu một thành phần không thể cập nhật đồng thời, cần đưa nó vào compatibility matrix.

## Tương thích ngược và tương thích xuôi

Hai thuật ngữ này cần được định nghĩa theo hướng thay đổi cụ thể, vì một nhóm có thể dùng chúng theo cách khác nhau.

- **Backward compatibility (tương thích ngược):** phiên bản mới có thể tiếp tục đọc hoặc xử lý dữ liệu, request hay message được tạo theo định dạng cũ.
- **Forward compatibility (tương thích xuôi):** phiên bản cũ có thể tiếp tục hoạt động khi gặp dữ liệu hoặc message được tạo theo định dạng mới, trong phạm vi hợp đồng đã thiết kế.

Ví dụ, phiên bản mới thêm một field tùy chọn `displayName` vào response. Client cũ thường có thể bỏ qua field không biết và tiếp tục hoạt động; phiên bản mới cũng có thể đọc bản ghi cũ khi field chưa có. Nhưng nếu phiên bản mới đổi kiểu `customerId` từ số sang chuỗi, cả client và dữ liệu cũ có thể bị ảnh hưởng.

Không mặc định mọi parser đều bỏ qua field lạ. Một số serializer, validator, generated client hoặc schema có cấu hình strict sẽ từ chối field chưa biết. Cần kiểm tra hành vi thực tế của thư viện, schema registry và client được sử dụng.

### Ma trận ví dụ

| Thay đổi | App mới đọc dữ liệu cũ | App cũ đọc dữ liệu mới | Nhận xét |
|---|---|---|---|
| Thêm cột nullable | Thường có thể | Thường có thể nếu app cũ không yêu cầu schema cố định | Cần kiểm tra ORM, `SELECT *`, trigger và schema validation |
| Thêm field response tùy chọn | Có thể đọc response cũ nếu có default | Chỉ có thể nếu client cũ bỏ qua field lạ | Kiểm thử parser/client thật |
| Đổi tên hoặc xóa cột | Không nếu chưa có lớp tương thích | Không | Cần expand-contract qua nhiều release |
| Đổi kiểu dữ liệu tại chỗ | Có thể cần chuyển đổi | Thường rủi ro cao | Dùng cột mới hoặc migration tương thích theo giai đoạn |
| Thêm enum value | App mới có thể xử lý giá trị cũ | App cũ có thể lỗi nếu parser strict hoặc switch không có default | Consumer cũ cần được nâng cấp hoặc producer chưa phát giá trị mới |
| Thêm field message tùy chọn | Consumer mới có thể đọc message cũ | Consumer cũ phụ thuộc khả năng bỏ qua field lạ | Dùng schema evolution và kiểm thử registry |
| Đổi serialization format | Chỉ tương thích nếu có reader cũ | Có thể không | Cần dual-read hoặc versioned envelope trong cửa sổ chuyển đổi |

Ma trận là gợi ý, không thay thế kiểm thử. Một thay đổi có vẻ tương thích ở tầng schema vẫn có thể phá ứng dụng do ORM, stored procedure, query `SELECT *`, generated code, cache hoặc trigger.

## Chiến lược Expand-Contract cho thay đổi schema

Expand-contract là cách triển khai thay đổi dữ liệu theo nhiều bước để phiên bản cũ và mới cùng hoạt động trong thời gian chuyển tiếp. Thay vì xóa hoặc đổi trực tiếp một cấu trúc đang được sử dụng, nhóm mở rộng schema để cả hai phiên bản có thể dùng, chuyển dần ứng dụng và dữ liệu, sau đó mới thu hẹp schema khi không còn consumer cũ.

### Giai đoạn 1: Expand

Thêm cấu trúc mới theo cách không phá vỡ phiên bản hiện tại. Ví dụ, thêm cột nullable, bảng mới, index mới hoặc field tùy chọn. Tránh thêm constraint bắt buộc ngay nếu phiên bản cũ chưa ghi giá trị đó. Với index lớn, dùng phương thức tạo index ít khóa hoặc online/concurrent theo khả năng database.

Ở giai đoạn này:

- Schema mới vẫn cho phép ứng dụng cũ tiếp tục đọc/ghi.
- Ứng dụng mới chưa bắt buộc phụ thuộc vào dữ liệu chưa được backfill.
- Migration có thể chạy độc lập, có timeout và kế hoạch xử lý lock.
- Các thay đổi destructive như drop column, rename tại chỗ hoặc đổi kiểu không tương thích chưa được thực hiện.

### Giai đoạn 2: Deploy phiên bản tương thích

Triển khai ứng dụng mới có thể làm việc với cả schema cũ và mới. Nếu cần chuyển dữ liệu, phiên bản này có thể dual-read hoặc dual-write trong thời gian giới hạn. Feature flag có thể điều khiển việc đọc/ghi đường mới để rollout và quan sát từng phần.

Điều kiện quan trọng là phiên bản mới phải tiếp tục xử lý các bản ghi cũ chưa có field mới. Nếu nó giả định cột mới luôn có giá trị ngay khi deploy, rollout có thể lỗi trước khi backfill hoàn tất.

### Giai đoạn 3: Backfill và chuyển đổi dữ liệu

Chạy backfill theo batch để điền dữ liệu mới từ dữ liệu cũ. Theo dõi tốc độ, lock, replication lag, dung lượng, lỗi và tiến độ. Backfill cần idempotent, có checkpoint và có thể tiếp tục sau khi worker bị dừng.

Trong thời gian backfill:

- Xác định cách xử lý bản ghi được cập nhật đồng thời.
- Tránh ghi đè dữ liệu mới bằng giá trị cũ từ batch chạy chậm.
- Đối soát số lượng và nội dung theo quy tắc nghiệp vụ.
- Chạy lại hoặc sửa những batch lỗi mà không tạo bản ghi trùng.
- Không chuyển reader hoàn toàn sang cột mới trước khi tiêu chí completeness đạt.

### Giai đoạn 4: Switch reads/writes

Khi dữ liệu mới đã đầy đủ và được xác minh, chuyển ứng dụng sang đọc hoặc ghi cấu trúc mới. Có thể dùng feature flag, tỷ lệ traffic hoặc từng tenant để chuyển dần. Quan sát lỗi, latency, tỷ lệ fallback và chênh lệch dữ liệu.

Nếu dual-write được sử dụng, cần có chiến lược xử lý trường hợp một lần ghi thành công ở nguồn này nhưng thất bại ở nguồn kia. Không coi hai lệnh ghi độc lập là một transaction nguyên tử. Có thể cần outbox, transaction cùng database, event replay hoặc reconciliation để phát hiện và sửa lệch.

Đặc biệt, trong lúc phiên bản cũ còn chạy, writer cũ có thể chỉ cập nhật cột hoặc format legacy. Nếu phiên bản mới đã ưu tiên đọc trường mới, dữ liệu mới có thể trở nên cũ ngay sau một lần ghi từ instance cũ. Trước khi switch reader, phải bảo đảm mọi writer đều cập nhật biểu diễn mới, hoặc có cơ chế đồng bộ tương thích được kiểm soát (chẳng hạn trigger tạm thời hay change capture) và có đối soát. Cần xác định một nguồn dữ liệu chuẩn cho từng giai đoạn để tránh hai phía ghi đè lẫn nhau.

### Giai đoạn 5: Contract

Chỉ sau khi mọi phiên bản cũ, worker cũ, client hoặc job phụ thuộc đã được loại bỏ mới xóa cấu trúc cũ. Xác minh qua inventory phiên bản, telemetry truy cập, query logs, consumer lag, lịch batch và thời gian rollback còn lại.

Contract có thể bao gồm drop cột cũ, xóa field legacy, dừng dual-write, bỏ adapter tương thích hoặc thu hồi feature flag. Đây là bước có thể phá hủy khả năng rollback, nên cần approval và bằng chứng riêng. Không thực hiện contract trong cùng đợt với expand nếu chiến lược triển khai yêu cầu phiên bản cũ cùng tồn tại.

```mermaid
flowchart TD
    A[Schema hiện tại và App N] --> B[Expand: thêm cấu trúc tương thích]
    B --> C[Deploy App N+1 có thể đọc schema cũ/mới]
    C --> D[Backfill và đối soát dữ liệu]
    D --> E[Switch reads/writes sang cấu trúc mới]
    E --> F[Quan sát và xác nhận không còn consumer cũ]
    F --> G[Contract: bỏ cấu trúc legacy]
    G --> H[Hoàn tất và cập nhật compatibility baseline]
```

## Ví dụ thay đổi tên cột trong database

Giả sử bảng `customers` đang có cột `full_name`, và phiên bản mới muốn dùng `display_name`. Đổi tên cột trực tiếp có thể khiến phiên bản cũ lỗi ngay khi nó chạy câu SQL tham chiếu `full_name`.

### Cách triển khai tương thích

1. **Expand:** thêm `display_name` nullable; giữ `full_name`.
2. **Deploy tương thích:** phiên bản mới đọc `display_name` nếu có, nếu chưa có thì fallback sang `full_name`. Khi ghi, cập nhật cả hai theo một cơ chế có thể đối soát.
3. **Backfill:** điền `display_name` cho các bản ghi cũ từ `full_name` theo batch. Bảo vệ bản ghi được cập nhật đồng thời bằng version/timestamp hoặc điều kiện update phù hợp.
4. **Verify:** so sánh số bản ghi, null count, giá trị sau chuẩn hóa và các cập nhật phát sinh trong lúc backfill.
5. **Switch:** phiên bản mới ưu tiên đọc/ghi `display_name`; dừng phiên bản cũ và xác minh không còn query dùng `full_name`.
6. **Contract:** sau cửa sổ rollback và khi đã xác nhận mọi consumer, bỏ dual-write rồi mới drop `full_name`.

Ví dụ migration mở rộng:

```sql
ALTER TABLE customers
  ADD COLUMN display_name text;
```

Ví dụ backfill theo batch đơn giản:

```sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL
  AND id >= :batch_start
  AND id < :batch_end;
```

Đoạn SQL chỉ minh họa ý tưởng. Cần chọn batch key, transaction size, lock timeout và điều kiện concurrency theo database thực tế. Nếu `full_name` có thể thay đổi trong lúc backfill, phải bảo đảm giá trị mới không bị một batch cũ ghi đè. Có thể dùng update có điều kiện theo version hoặc tạo cơ chế capture thay đổi để đối soát.

Không thêm `NOT NULL` cho `display_name` ngay khi mới thêm cột nếu dữ liệu chưa được backfill và phiên bản cũ chưa ghi cột đó. Sau khi completeness đạt và tất cả writer đã cập nhật cột mới, mới xem xét constraint trong một bước riêng, có kiểm tra tác động và khả năng rollback.

## Tương thích API trong thời gian rollout

Backend và client thường được phát hành độc lập. Một API mới có thể phải phục vụ mobile app cũ, tích hợp đối tác hoặc batch client không thể cập nhật cùng lúc.

Các thay đổi thường an toàn hơn nếu:

- Thêm field tùy chọn thay vì field bắt buộc.
- Giữ nguyên semantics và kiểu dữ liệu của field hiện có.
- Client bỏ qua field không biết nếu giao thức và parser hỗ trợ.
- Server chấp nhận request cũ trong khoảng tương thích đã công bố.
- Duy trì endpoint/version cũ trong thời gian deprecation đã xác định.
- Có default và validation phù hợp khi field mới vắng mặt.
- Không tái sử dụng tên field cũ với ý nghĩa khác.

Các thay đổi có rủi ro cao gồm xóa field, đổi kiểu, đổi đơn vị đo, đổi timezone semantics, thay đổi enum theo cách strict parser không chấp nhận, đổi thứ tự hoặc semantics nghiệp vụ, và làm trường trước đây tùy chọn trở thành bắt buộc.

### Deprecation và sunset

Nếu cần bỏ API hoặc field cũ, thông báo thời gian deprecation, phiên bản thay thế, cách chuyển đổi và mốc sunset. Dùng telemetry để xác định client còn gọi, phân biệt client nội bộ với đối tác và liên hệ owner của tích hợp. Không xóa API chỉ vì phiên bản backend mới đã được deploy nếu còn client cũ trong phạm vi hỗ trợ.

Trong rollout, server có thể hỗ trợ cả request cũ và mới, nhưng cần tránh để hai dạng tạo semantics khác nhau. Chuẩn hóa về một model nội bộ và kiểm thử các tổ hợp field vắng mặt, null, default và giá trị không hợp lệ.

## Tương thích message và event giữa producer/consumer

Trong hệ thống bất đồng bộ, producer và consumer thường được deploy độc lập. Một consumer có thể xử lý message đã nằm trong queue từ trước rollout nhiều giờ hoặc nhiều ngày. Do đó, compatibility window có thể dài hơn thời gian một request đồng bộ.

Các nguyên tắc schema evolution:

- Thêm field tùy chọn có default hoặc quy tắc xử lý khi thiếu.
- Consumer mới đọc được message cũ.
- Producer mới chỉ phát field/enum mới sau khi consumer cần thiết đã hỗ trợ.
- Consumer cũ xử lý an toàn field không biết nếu schema format cho phép.
- Không đổi semantics của field hiện có mà không version hóa hợp đồng.
- Giữ khả năng đọc message cũ trong thời gian retention, replay và DLQ.
- Có schema registry hoặc contract test nếu nền tảng hỗ trợ.

Nếu dùng Avro, Protobuf, JSON Schema hoặc format khác, phải cấu hình compatibility mode phù hợp và hiểu sự khác nhau giữa backward, forward và full compatibility. Quy tắc của schema registry không thay thế kiểm thử logic consumer: một schema hợp lệ vẫn có thể thay đổi ý nghĩa nghiệp vụ.

### Enum và giá trị chưa biết

Consumer cũ có thể dùng switch exhaustive hoặc parser strict. Khi producer mới gửi enum value mới, consumer cũ có thể crash hoặc đưa message vào DLQ. Có thể thêm nhánh `UNKNOWN`/fallback nếu semantics cho phép, nhưng không được ánh xạ mọi giá trị lạ thành một hành động nghiệp vụ có thể gây sai dữ liệu.

Trình tự an toàn thường là deploy consumer có khả năng hiểu giá trị mới trước, sau đó mới bật producer phát giá trị đó. Nếu consumer cũ còn tồn tại, producer cần tiếp tục phát giá trị cũ hoặc trì hoãn feature cho đến khi cửa sổ tương thích kết thúc.

### Message tồn tại lâu và replay

Message cũ có thể được replay từ DLQ hoặc event archive sau khi nhiều phiên bản đã được triển khai. Cần kiểm tra consumer mới có thể đọc schema cũ và consumer cũ có còn được phép nhận message mới hay không. Có thể giữ envelope chứa `eventType`, `schemaVersion`, `eventId` và timestamp UTC, nhưng schema version phải được dùng theo quy tắc cụ thể chứ không chỉ thêm một field để trang trí.

Nếu consumer cần nhiều phiên bản handler, định tuyến theo event type/schema version và có kiểm thử replay. Không xóa serializer hoặc adapter cũ trước khi hết retention, replay window và yêu cầu đối soát.

## Worker, scheduler và job đang chạy

Rolling deployment có thể tạo hai phiên bản worker cùng tiêu thụ queue hoặc cùng chạy lịch. Ngoài payload schema, cần kiểm tra tương thích về trạng thái job, checkpoint, lease, lock, idempotency key và cách ack message.

Ví dụ, phiên bản mới đổi trạng thái job từ `PENDING` sang `READY_TO_RUN`. Nếu worker cũ chỉ hiểu `PENDING`, nó có thể bỏ qua job hoặc xử lý sai. Một worker mới có thể ghi checkpoint theo format mới khiến worker cũ không thể tiếp tục sau rollback.

Trước rollout, xác định:

- Worker cũ và mới có thể cùng đọc/ghi bảng trạng thái không?
- Job đang chạy có được hoàn tất, drain hoặc chuyển giao không?
- Scheduler có thể tạo hai lần chạy cùng kỳ khi cả hai phiên bản hoạt động không?
- Lease và lock có fencing/version để ngăn holder cũ tiếp tục ghi không?
- Message được ack trước hay sau khi kết quả bền vững?
- Retry và DLQ có giữ schema tương thích với consumer còn lại không?
- Có thể rollback worker mà không làm mất checkpoint hoặc hiểu sai trạng thái không?

Nếu worker không thể cùng tồn tại an toàn, cần chiến lược dừng nhận việc, drain, chuyển đổi theo nhóm hoặc bảo đảm chỉ một phiên bản giữ quyền sở hữu tại một thời điểm. Quyết định đó phải được thể hiện trong rollout plan và runbook.

## Cache, session và dữ liệu tạm

Cache và session thường bị bỏ qua trong kiểm thử tương thích vì có thể xóa để khởi động lại. Nhưng xóa toàn bộ cache/session trong production có thể tạo tải đột biến, đăng xuất người dùng hoặc làm mất trạng thái chưa được lưu bền vững.

### Cache key và serialization

Nếu phiên bản mới thay đổi cache key hoặc format object, phiên bản cũ có thể không đọc được dữ liệu mới. Một số chiến lược:

- Version hóa namespace hoặc key prefix, ví dụ `customer:v2:{id}`.
- Cho phiên bản mới đọc cả format cũ và mới trong cửa sổ chuyển đổi.
- Ghi format mới vào namespace riêng, chuyển dần reader rồi mới xóa key cũ.
- Đặt TTL phù hợp để dữ liệu cũ tự hết hạn sau khi không còn reader.
- Kiểm tra cache stampede khi invalidate hoặc chuyển namespace.

### Session và token

Nếu session được lưu server-side hoặc cookie chứa serialized state, phiên bản mới cần đọc được session cũ trong thời gian coexistence. Có thể giữ format cũ, hỗ trợ dual-read hoặc dùng session store có schema ổn định. Khi thay signing key, cần chiến lược key rotation cho phép xác minh token được ký bằng key cũ trong thời gian hợp lệ, đồng thời giới hạn thời gian chấp nhận.

Không dùng xóa session hàng loạt làm giải pháp mặc định nếu người dùng đang có phiên hợp lệ. Nếu buộc phải invalidate, đánh giá tác động người dùng, bảo mật và tải đăng nhập lại.

## Kiểm thử compatibility matrix

Một compatibility matrix liệt kê các tổ hợp phiên bản và schema cần kiểm tra. Ma trận cần dựa trên chiến lược rollout, thời gian coexistence, client được hỗ trợ và khả năng rollback.

Ví dụ:

| Ứng dụng | Schema DB | Producer | Consumer | Mục tiêu kiểm tra |
|---|---|---|---|---|
| App N | Schema N | Event N | Consumer N | Baseline hiện tại |
| App N | Schema N+1 (expand) | Event N | Consumer N | App cũ vẫn hoạt động sau migration mở rộng |
| App N+1 | Schema N+1 (expand) | Event N | Consumer N | App mới đọc dữ liệu cũ và schema mở rộng |
| App N+1 | Schema N+1 | Event N+1 | Consumer N+1 | Đường mới hoạt động sau nâng cấp consumer |
| App N | Schema N+1 có dữ liệu do N+1 ghi | Event N+1 | Consumer N | Xác minh khả năng rollback/consumer cũ đọc dữ liệu mới nếu được phép |
| App N+1 | Schema N+1 sau backfill | Event N+1 | Consumer N+1 | Dữ liệu mới đầy đủ và luồng mới ổn định |
| App N+1 | Schema N+2 sau contract | Event N+2 | Consumer N+2 | Phiên bản cũ đã bị loại bỏ; xác minh baseline mới |

Không phải mọi tổ hợp đều hợp lệ. Ví dụ, App N với Schema N+2 sau contract có thể được cố ý loại trừ vì không còn nằm trong cửa sổ rollback. Tuy nhiên, nhóm phải ghi rõ thời điểm contract và bằng chứng rằng không còn instance hoặc client phụ thuộc.

### Các cấp kiểm thử

1. **Schema/contract test:** kiểm tra kiểu, field, constraint, enum, default và semantics giữa producer/consumer.
2. **Compatibility integration test:** chạy phiên bản cũ và mới với schema, queue hoặc API thật trong môi trường đại diện.
3. **Rolling deployment test:** mô phỏng instance cũ/mới cùng phục vụ và kiểm tra request, write, background job.
4. **Rollback test:** đưa phiên bản cũ trở lại sau khi phiên bản mới đã ghi dữ liệu và xác minh hành vi.
5. **Replay test:** xử lý message cũ, DLQ và event archive bằng consumer mới.
6. **Soak/observation:** duy trì coexistence đủ lâu để phát hiện job định kỳ, session dài và consumer lag.

### Kiểm tra dữ liệu và invariants

Sau khi chạy test, kiểm tra các invariant nghiệp vụ chứ không chỉ status code. Ví dụ:

- Một giao dịch chỉ có một kết quả cuối cùng dù hai phiên bản cùng xử lý retry.
- Mọi bản ghi mới có các field bắt buộc theo hợp đồng hiện hành.
- Giá trị cũ và mới được chuyển đổi tương đương theo quy tắc nghiệp vụ.
- Không có orphan record, duplicate event hoặc sequence bị lặp.
- Tổng số lượng hoặc tổng giá trị giữa hai biểu diễn khớp trong sai số đã xác định.
- Consumer không bỏ qua event mới hoặc đưa hàng loạt message hợp lệ vào DLQ.
- Rollback không làm mất dữ liệu được phiên bản mới ghi.

## Kiểm soát rollout và rollback

Compatibility test phải gắn với cách triển khai thật. Một bài test trên một process đơn lẻ không chứng minh rolling update an toàn nếu production có nhiều replica, worker độc lập và request dài.

### Trước rollout

- Xác định các phiên bản có thể cùng tồn tại và thời gian tối đa dự kiến.
- Xác nhận schema đã expand trước khi deploy app mới nếu app mới phụ thuộc cấu trúc đó.
- Xác nhận app mới đọc được dữ liệu cũ và app cũ không bị phá bởi schema mới.
- Kiểm tra producer/consumer, cache, session và client ngoài.
- Ghi điểm rollback cuối cùng và những migration nào chưa thể đảo ngược.
- Chuẩn bị dashboard, guardrail, canary và người có quyền dừng rollout.

### Trong rollout

Triển khai theo batch hoặc tỷ lệ traffic. Theo dõi lỗi theo phiên bản, latency, database query/error, migration lag, dual-write mismatch, queue lag, DLQ, cache miss và các metric nghiệp vụ. Nếu phiên bản mới làm sai lệch dữ liệu hoặc gây lỗi cho phiên bản cũ, dừng rollout trước khi mở rộng.

Khi cả hai phiên bản cùng chạy, kiểm tra traffic thực tế được phân phối ra sao. Load balancer có thể gửi request liên tiếp của cùng một người dùng đến các phiên bản khác nhau; session và cache phải hỗ trợ hành vi đó. Sticky session không nên là biện pháp duy nhất nếu nó không được bảo đảm trong kiến trúc.

### Rollback sau khi phiên bản mới đã ghi dữ liệu

Rollback binary không tự động rollback dữ liệu. Trước khi quay lại phiên bản cũ, xác định phiên bản cũ có thể đọc dữ liệu do phiên bản mới ghi không. Nếu schema đã được expand và app cũ bỏ qua cột mới, rollback có thể an toàn. Nếu app mới đã ghi giá trị enum hoặc format mà app cũ không hiểu, rollback có thể gây lỗi ngay khi khởi động hoặc xử lý request.

Một kế hoạch rollback cần nêu:

- Phiên bản ứng dụng và schema tương thích cuối cùng.
- Migration nào chỉ additive và migration nào destructive.
- Dữ liệu mới có thể được đọc bởi phiên bản cũ không.
- Có cần chuyển đổi ngược dữ liệu hay chỉ đổi traffic về binary cũ.
- Có thể tạm dừng producer/worker để tránh ghi thêm format mới không.
- Cách xử lý message, cache, session và job đã tạo bởi phiên bản mới.
- Điều kiện quyết định rollback, owner và bước xác minh sau rollback.

Không chạy down migration phá hủy dữ liệu như phản xạ khi rollback ứng dụng. Trong nhiều tình huống, giữ schema expand và rollback binary tương thích là lựa chọn ít rủi ro hơn. Down migration chỉ được thực hiện khi đã chứng minh dữ liệu có thể chuyển ngược an toàn và có backup/restore phù hợp.

### Điểm không thể quay lại (rollback boundary)

Contract migration thường tạo rollback boundary: sau khi cột cũ bị xóa hoặc dữ liệu được chuyển sang format không thể đọc bởi phiên bản cũ, quay lại binary cũ có thể không còn an toàn. Release plan cần nêu rõ boundary, thời điểm đạt boundary và approval cần có. Nếu cần rollback sau boundary, có thể phải phục hồi backup, chạy forward fix hoặc thực hiện migration chuyển đổi ngược có kiểm soát.

## Quan sát compatibility trong production

Trong thời gian coexistence, telemetry cần phân biệt phiên bản ứng dụng và đường dữ liệu. Nếu không có version tag, lỗi chỉ xảy ra trên instance cũ có thể bị che bởi tỷ lệ thành công chung.

Các tín hiệu nên theo dõi:

- Request rate, error rate và latency theo application version/build.
- Database query lỗi do missing column, type mismatch, constraint hoặc serialization.
- Tỷ lệ fallback từ field mới sang field cũ.
- Số bản ghi chưa backfill, null count và mismatch giữa hai cột.
- Dual-write success/failure và reconciliation backlog.
- Producer/consumer version, schema version, deserialization error và DLQ count.
- Cache key version, deserialization failure, miss ratio và eviction.
- Session/token validation failure theo phiên bản.
- Worker/job version, checkpoint format, duplicate execution và lock/lease conflict.
- Số instance/client còn dùng API hoặc field legacy.
- Thời gian kể từ lần cuối có truy cập cấu trúc cũ.

Metric nên dùng label có cardinality kiểm soát như release version, service, endpoint hoặc schema version. Không đưa user ID, request ID hay giá trị dữ liệu tùy ý vào label metric. Dùng log/trace có kiểm soát để điều tra chi tiết.

### Điều kiện kết thúc cửa sổ tương thích

Không nên contract chỉ vì rollout dashboard báo 100% instance mới. Cần xác nhận:

- Không còn instance, worker, scheduler hoặc job cũ hoạt động.
- Không còn client/partner trong phạm vi hỗ trợ gửi hợp đồng cũ hoặc đã có kế hoạch deprecation được phê duyệt.
- Không còn message cũ cần consumer legacy, hoặc consumer mới đã đọc được toàn bộ retention/replay window.
- Backfill đạt completeness và reconciliation không còn mismatch ngoài ngưỡng.
- Telemetry cho thấy không còn truy cập cấu trúc cũ trong khoảng quan sát phù hợp.
- Cửa sổ rollback đã kết thúc hoặc người có thẩm quyền chấp nhận mất khả năng rollback cũ.
- Backup và phương án phục hồi đáp ứng rủi ro của bước contract.

Nếu không thể chứng minh một consumer đã biến mất, giữ adapter tương thích hoặc tiếp tục trì hoãn contract. Không suy ra “không còn sử dụng” chỉ vì không thấy request trong một cửa sổ ngắn nếu client có lịch chạy theo tháng hoặc theo quý.

## Ví dụ triển khai một phiên bản API có schema mới

Một dịch vụ đơn hàng muốn thay `customer_name` bằng `display_name` và bổ sung trạng thái `PENDING_REVIEW`. Production đang có nhiều API replica, worker tiêu thụ event và một ứng dụng mobile cũ.

Nhóm triển khai theo trình tự:

1. Migration thêm `display_name` nullable, giữ `customer_name` và tạo index cần thiết theo phương thức ít khóa.
2. Phiên bản API mới được kiểm thử để đọc cả hai cột và fallback khi `display_name` chưa có. Khi ghi, nó cập nhật hai biểu diễn theo cơ chế được đối soát.
3. Worker mới được deploy trước khi producer phát `PENDING_REVIEW`. Consumer cũ được xác nhận không còn nhận enum mới trong thời gian coexistence.
4. Backfill dữ liệu cũ theo batch, kiểm tra concurrency và so sánh giá trị đã chuẩn hóa.
5. Canary chuyển một phần traffic sang API mới; dashboard theo dõi lỗi theo version, mismatch, fallback, queue lag và hành trình tạo đơn.
6. Khi backfill đạt, nhóm chuyển reader sang `display_name`, sau đó dừng dual-write sau thời gian quan sát và xác minh.
7. Nhóm xác nhận mobile client cũ vẫn dùng response contract tương thích và không còn worker cũ.
8. Sau cửa sổ rollback, owner phê duyệt contract: bỏ code fallback, dừng hỗ trợ field cũ và xóa `customer_name` trong một release riêng.

Nếu cần rollback ở bước 5, phiên bản cũ vẫn có thể đọc `customer_name` vì cột này còn tồn tại và được duy trì. Nếu rollback sau bước 8, binary cũ có thể không còn tương thích; khi đó release plan phải dùng forward fix hoặc quy trình phục hồi đã được phê duyệt thay vì giả định có thể quay lại bất kỳ phiên bản nào.

## Mẫu compatibility matrix và kế hoạch thay đổi

YAML sau minh họa cách lưu các tổ hợp được phép và điều kiện kiểm chứng. Đây không phải schema chuẩn bắt buộc; tổ chức có thể ánh xạ sang hệ thống release hoặc migration tracking.

```yaml
service: orders-api
change:
  id: DATA-CHANGE-024
  description: "Introduce display_name alongside customer_name"
  owner: "service-owner"
  compatibility_window: "until-legacy-consumers-retired"
versions:
  old_app: "2026.11"
  new_app: "2026.12"
  old_schema: "schema-v12"
  expanded_schema: "schema-v13-expand"
  contracted_schema: "schema-v14-contract"
matrix:
  - app: "2026.11"
    schema: "schema-v13-expand"
    allowed: true
    evidence: "test-old-app-expanded-schema"
  - app: "2026.12"
    schema: "schema-v13-expand"
    allowed: true
    evidence: "test-new-app-expanded-schema"
  - app: "2026.11"
    schema: "schema-v14-contract"
    allowed: false
    reason: "legacy column removed"
rollout:
  steps:
    - "expand schema"
    - "deploy compatible application and consumers"
    - "backfill and reconcile"
    - "switch reads/writes"
    - "observe and retire legacy consumers"
    - "contract schema after approval"
rollback:
  last_safe_version: "2026.11 with expanded schema"
  destructive_migration_applied: false
  owner: "release-manager"
```

Các version, ID và đường dẫn evidence trong ví dụ là giá trị minh họa. Ma trận thật phải liệt kê các tổ hợp có thể xuất hiện trong rollout, bao gồm worker, client và schema message nếu chúng liên quan.

## Tích hợp vào Operational Readiness Review

ORR cần xem xét tính tương thích trên toàn bộ cửa sổ triển khai, không chỉ trạng thái cuối cùng sau khi mọi instance đã nâng cấp. Người đánh giá nên kiểm tra:

1. Có inventory các phiên bản ứng dụng, worker, scheduler, client và consumer có thể cùng tồn tại không?
2. Có compatibility matrix cho schema database, API, message, cache, session và file format không?
3. Chiều backward/forward compatibility được định nghĩa theo producer/consumer cụ thể chưa?
4. Migration có dùng expand-contract và tránh thao tác destructive trong giai đoạn coexistence không?
5. Backfill có idempotent, checkpoint, giới hạn tải và reconciliation không?
6. Dual-write có xử lý trường hợp một phía thành công, phía kia thất bại không?
7. Worker và scheduler có tránh xử lý trùng hoặc ghi checkpoint không tương thích không?
8. Rollback có được thử sau khi phiên bản mới đã ghi dữ liệu không?
9. Có xác định rollback boundary và người phê duyệt contract không?
10. Telemetry có phân biệt lỗi theo version và theo schema không?
11. Có điều kiện rõ để kết thúc compatibility window và xóa cấu trúc legacy không?
12. Runbook có hướng dẫn dừng rollout, giữ schema, rollback binary hoặc forward fix không?

Bằng chứng có thể gồm migration plan, compatibility matrix, contract test, integration test với phiên bản cũ/mới, rolling deployment rehearsal, rollback report, backfill reconciliation, dashboard theo version và quyết định contract. Mọi bằng chứng cần gắn với release candidate, schema version, cấu hình và môi trường được kiểm thử.

Nếu chưa chứng minh được phiên bản cũ đọc được dữ liệu mới hoặc phiên bản mới đọc được dữ liệu cũ, không nên mở rộng rollout chỉ dựa trên việc từng phiên bản chạy riêng. Nếu một migration destructive là bắt buộc, cần xác định rollback boundary, phương án phục hồi và approval tương ứng trước khi thực hiện.

## Checklist kiểm chứng tương thích

- [ ] Liệt kê các phiên bản ứng dụng, worker, scheduler, client và consumer có thể cùng tồn tại.
- [ ] Liệt kê schema database, API, event/message, cache, session và file format liên quan.
- [ ] Định nghĩa backward/forward compatibility theo đúng hướng thay đổi.
- [ ] Kiểm tra parser strict, enum, default, null, kiểu dữ liệu và semantics nghiệp vụ.
- [ ] Migration expand được triển khai trước khi phiên bản mới phụ thuộc cấu trúc mới.
- [ ] Phiên bản mới xử lý được dữ liệu cũ và phiên bản cũ không bị phá bởi schema mở rộng.
- [ ] Backfill có batch, checkpoint, idempotency, concurrency control và reconciliation.
- [ ] Dual-write có xử lý partial failure và cơ chế phát hiện mismatch.
- [ ] Producer/consumer được nâng cấp theo thứ tự; message cũ, DLQ và replay window được bao phủ.
- [ ] Cache/session và token format tương thích trong thời gian coexistence.
- [ ] Rolling deployment và rollback được kiểm thử khi phiên bản mới đã ghi dữ liệu.
- [ ] Rollback boundary và bước contract destructive được phê duyệt riêng.
- [ ] Telemetry phân biệt lỗi, traffic và dữ liệu theo application/schema version.
- [ ] Có điều kiện đo được để kết thúc compatibility window.
- [ ] Runbook xác định người quyết định, điều kiện dừng, rollback và forward fix.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng từ đúng phiên bản và schema. Không kết luận tương thích chỉ vì migration thành công hoặc health check trả về xanh; cần chứng minh các tổ hợp coexistence thực tế hoạt động đúng.

## Những sai lầm thường gặp

- **Chỉ kiểm thử phiên bản mới với schema mới:** bỏ qua app cũ đang chạy trong rolling deployment. Thử các cặp phiên bản/schema có thể gặp nhau.
- **Rename hoặc drop cột trong cùng release:** phiên bản cũ có thể lỗi ngay khi còn tồn tại. Dùng expand-contract qua nhiều bước.
- **Thêm constraint bắt buộc trước backfill:** app cũ không ghi field mới và insert thất bại. Chỉ enforce sau khi mọi writer tương thích và dữ liệu đạt completeness.
- **Giả định field lạ luôn được bỏ qua:** parser hoặc generated client strict có thể từ chối. Kiểm thử serializer và client thật.
- **Phát enum mới trước khi consumer cũ được loại bỏ:** worker cũ có thể crash hoặc đưa message vào DLQ. Nâng consumer trước hoặc giữ producer ở giá trị cũ.
- **Dual-write không có reconciliation:** một phía ghi thành công còn phía kia thất bại, tạo dữ liệu lệch kéo dài. Dùng outbox, retry có kiểm soát và đối soát.
- **Backfill không xử lý cập nhật đồng thời:** batch cũ ghi đè giá trị mới. Dùng version/condition hoặc capture change để đồng bộ.
- **Coi rollback binary là rollback dữ liệu:** phiên bản cũ có thể không đọc được format mới đã ghi. Kiểm thử rollback sau khi có dữ liệu mới.
- **Contract ngay sau khi rollout đạt 100%:** client, worker hoặc job theo lịch vẫn có thể dùng cấu trúc cũ. Kiểm tra telemetry và toàn bộ compatibility window.
- **Bỏ qua message cũ và DLQ:** consumer mới có thể gặp payload từ nhiều tuần trước. Giữ reader tương thích trong thời gian replay/retention.
- **Xóa cache/session để giải quyết format:** có thể gây đăng xuất hoặc cache stampede. Version hóa key và chuyển đổi có kiểm soát.
- **Không định nghĩa rollback boundary:** nhóm phát hiện quá muộn rằng migration đã làm mất khả năng quay lại. Ghi rõ destructive step và approval trước contract.
- **Không quan sát theo version:** lỗi của một nhóm instance bị che bởi số liệu tổng. Gắn version vào metric, log và trace với cardinality phù hợp.

Kiểm chứng tương thích giữa các phiên bản cùng tồn tại giúp thay đổi dữ liệu diễn ra theo từng bước có thể kiểm soát. Khi schema được mở rộng trước, ứng dụng và consumer hỗ trợ cả hợp đồng cũ/mới, dữ liệu được backfill và đối soát, rồi cấu trúc legacy chỉ bị loại bỏ sau khi hết cửa sổ phụ thuộc, nhóm có thể rollout và rollback với rủi ro thấp hơn. Quyết định readiness cần dựa trên ma trận phiên bản, kết quả kiểm thử và bằng chứng vận hành của đúng các tổ hợp có thể xuất hiện trong production.
