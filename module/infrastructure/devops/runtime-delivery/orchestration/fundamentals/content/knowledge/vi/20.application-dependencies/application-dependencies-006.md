# Giữ tương thích khi nhiều phiên bản ứng dụng cùng truy cập dữ liệu

Trong một lần triển khai Kubernetes, các Pod của phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian. Deployment tạo Pod mới, chờ chúng Ready rồi giảm dần Pod cũ. Trong thời gian đó, cả hai phiên bản có thể đọc và ghi cùng một database, cache, object storage hoặc message broker. Worker và CronJob cũ cũng có thể tiếp tục chạy sau khi API đã được cập nhật.

Nếu phiên bản mới đổi schema hoặc định dạng dữ liệu theo cách phiên bản cũ không hiểu, rollout có thể gây lỗi dù từng Pod đều Running. Ví dụ, code mới ghi một giá trị trạng thái mà code cũ không nhận diện, đổi tên cột khi Pod cũ vẫn truy vấn cột đó, hoặc ghi file theo định dạng mới trong khi worker cũ chỉ đọc định dạng cũ.

Để triển khai an toàn, thay đổi ứng dụng và thay đổi dữ liệu cần được phối hợp theo nhiều bước. Nguyên tắc thường dùng là **mở rộng trước, chuyển đổi sau, thu hẹp cuối cùng** (expand-and-contract). Trong giai đoạn chuyển tiếp, phiên bản cũ và mới phải cùng hiểu được dữ liệu đang tồn tại và dữ liệu mà phiên bản còn lại có thể ghi.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, nội dung này kết nối rolling update, vòng đời workload, Job/worker và quản lý dữ liệu. Mục tiêu là để người học thiết kế schema, migration và giao thức dữ liệu có thể chịu được việc nhiều phiên bản cùng hoạt động, kể cả khi rollout bị dừng hoặc cần rollback.

## 1. Vì sao nhiều phiên bản cùng truy cập dữ liệu?

Một ứng dụng trên cluster thường có nhiều loại workload:

- API Deployment nhận request từ người dùng.
- Worker Deployment đọc message từ queue.
- Job chạy một lần để backfill hoặc xử lý batch.
- CronJob chạy định kỳ để đối soát, tổng hợp hoặc dọn dữ liệu.
- Consumer khác thuộc một service khác cùng đọc event hoặc database.

Khi cập nhật một Deployment, chỉ các Pod thuộc Deployment đó được thay dần. Các worker, Job đã tạo, consumer khác hoặc client bên ngoài có thể vẫn chạy phiên bản cũ. Ngoài ra, rollout không thay thế tất cả Pod trong cùng một thời điểm.

~~~mermaid
flowchart TD
    C["Client requests"] --> S["Kubernetes Service"]
    S --> O["API Pods v1"]
    S --> N["API Pods v2"]
    O --> DB[("Shared database")]
    N --> DB
    W1["Worker v1"] --> DB
    W2["Worker v2"] --> DB
    J["Migration / batch Job"] --> DB
    DB --> Q[("Message broker")]
    Q --> W1
    Q --> W2
~~~

Trong giai đoạn chuyển tiếp, cả API v1, API v2 và worker có thể truy cập cùng dữ liệu. Vì vậy, một migration chỉ chạy đúng với code mới vẫn có thể phá hoạt động của code cũ.

### Tương thích có nhiều chiều

Khi đánh giá một thay đổi, cần hỏi:

1. Phiên bản cũ có đọc được dữ liệu do phiên bản mới ghi không?
2. Phiên bản mới có đọc được dữ liệu cũ chưa được chuyển đổi không?
3. Hai phiên bản có thể cùng ghi mà không ghi đè hoặc làm mất cập nhật không?
4. Worker, job và consumer cũ có hiểu schema hoặc event mới không?
5. Nếu rollback binary, phiên bản cũ có tiếp tục hoạt động với dữ liệu đã được phiên bản mới tạo ra không?

Chỉ kiểm tra ứng dụng mới với database mới là chưa đủ. Cần kiểm tra cả trạng thái dữ liệu trong giai đoạn chuyển tiếp.

## 2. Mô hình tương thích reader và writer

Một cách hữu ích để suy nghĩ về tương thích là tách khả năng đọc và khả năng ghi.

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Reader cũ | Có đọc được dữ liệu cũ và dữ liệu mới không? |
| Reader mới | Có đọc được dữ liệu cũ chưa backfill không? |
| Writer cũ | Có tiếp tục ghi đúng định dạng mà reader mới hiểu không? |
| Writer mới | Có ghi định dạng mà reader cũ vẫn hiểu không? |

Ví dụ, ứng dụng cũ dùng cột `full_name`. Ứng dụng mới muốn chuyển sang `display_name`.

- Nếu migration xóa `full_name` ngay, ứng dụng cũ sẽ lỗi khi truy vấn.
- Nếu ứng dụng mới chỉ ghi `display_name` trong khi ứng dụng cũ vẫn đọc `full_name`, phiên bản cũ có thể hiển thị dữ liệu rỗng hoặc cũ.
- Nếu backfill xong rồi vẫn còn writer cũ chỉ cập nhật `full_name`, `display_name` có thể nhanh chóng trở nên stale.

Tương thích phải bao phủ cả thời điểm đọc lẫn thời điểm ghi, không chỉ cấu trúc bảng tại thời điểm deploy.

### Backward và forward compatibility

- **Backward compatibility:** code mới đọc hoặc xử lý được dữ liệu đã được tạo theo định dạng cũ.
- **Forward compatibility:** code cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu được tạo theo định dạng mới.

Với JSON hoặc event, forward compatibility thường yêu cầu consumer bỏ qua field chưa biết và không giả định object chỉ có đúng một tập field cố định. Với database, code cũ thường không thể tự bỏ qua một cột bị xóa hoặc một enum value mới nếu logic ứng dụng dùng switch exhaustive.

Một thay đổi additive như thêm nullable column thường dễ tương thích hơn thay đổi destructive như xóa cột, đổi kiểu hoặc đổi ý nghĩa của field đang dùng.

## 3. Expand-and-contract: mở rộng trước, thu hẹp sau

Expand-and-contract chia một thay đổi lớn thành nhiều release nhỏ. Mỗi release giữ cho phiên bản đang chạy có thể tiếp tục truy cập dữ liệu.

Các giai đoạn phổ biến:

1. **Expand:** thêm cấu trúc mới mà không xóa cấu trúc cũ.
2. **Deploy compatibility:** triển khai code hiểu cả cấu trúc cũ và mới; khi cần, ghi cả hai định dạng.
3. **Backfill:** chuyển dữ liệu cũ theo từng batch có thể retry.
4. **Switch reads:** chuyển reader sang cấu trúc mới sau khi xác minh dữ liệu.
5. **Stop legacy writes:** bảo đảm mọi writer đã ngừng cập nhật cấu trúc cũ.
6. **Contract:** ở một release sau, xóa cấu trúc cũ khi không còn workload nào phụ thuộc.

~~~mermaid
flowchart TD
    A["Schema v1 only"] --> B["Expand: add schema v2"]
    B --> C["Deploy bridge code"]
    C --> D["Backfill and verify"]
    D --> E["Switch reads to v2"]
    E --> F["Stop writes to v1"]
    F --> G["Contract: remove v1"]
~~~

Không cần thực hiện mọi thay đổi bằng đúng sáu release riêng. Tuy nhiên, mỗi giai đoạn phải có điều kiện hoàn tất rõ ràng và có thể dừng lại an toàn. Với thay đổi rủi ro cao, tách thành nhiều release giúp giảm phạm vi ảnh hưởng và giữ được đường rollback.

### Vì sao không đổi schema và code cùng một lúc?

Kubernetes không cập nhật toàn bộ replica nguyên tử. Khi rollout, một phần request vẫn đến Pod cũ. Worker cũ có thể đang xử lý message. Một Job đã tạo có thể chưa kết thúc. Nếu migration phá hủy schema trước khi tất cả workload cũ dừng, chúng sẽ truy cập cấu trúc không còn tồn tại.

Expand-and-contract tạo một khoảng thời gian mà cả code cũ và mới có thể hoạt động với schema chung. Chỉ sau khi xác minh không còn reader/writer cũ mới loại bỏ phần tương thích cũ.

## 4. Ví dụ đổi tên cột an toàn

Giả sử bảng `customer` hiện có cột `full_name`. Phiên bản mới muốn dùng `display_name`.

### Bước 1: Expand schema

Thêm cột mới, giữ cột cũ:

~~~sql
ALTER TABLE customer
ADD COLUMN display_name TEXT;
~~~

Đây là thay đổi additive. Code cũ vẫn truy vấn và ghi `full_name` bình thường. Cột mới có thể NULL trong giai đoạn chuyển tiếp.

Với database lớn, cần xem xét thời gian giữ lock và ảnh hưởng DDL theo hệ quản trị. Không chạy một migration có thể khóa bảng lâu trong giờ cao điểm mà không thử nghiệm trước trên dữ liệu có quy mô tương tự.

### Bước 2: Deploy bridge version

Phiên bản trung gian (bridge) tiếp tục coi `full_name` là nguồn đọc chính, nhưng khi ghi sẽ cập nhật cả hai cột trong cùng transaction:

~~~sql
UPDATE customer
SET full_name = :name,
    display_name = :name
WHERE customer_id = :customer_id;
~~~

Trong lúc bridge và phiên bản cũ cùng chạy, phiên bản cũ vẫn có thể ghi `full_name` mà không cập nhật `display_name`. Vì bridge vẫn đọc `full_name`, nó chưa phụ thuộc vào giá trị mới có thể stale. Sau khi toàn bộ Pod cũ, worker cũ và job cũ đã được thay thế, mọi writer đang hoạt động đều ghi cả hai cột.

Nếu không thể bảo đảm writer cũ đã dừng hoặc có writer ngoài cluster, cần một cơ chế đồng bộ tạm thời ở database (ví dụ trigger được thiết kế, kiểm thử và có kế hoạch gỡ bỏ) hoặc giữ logic đọc cũ cho đến khi xác minh nguồn ghi cũ đã biến mất.

### Bước 3: Backfill dữ liệu cũ

Chuyển dữ liệu theo batch. Một câu lệnh minh họa:

~~~sql
UPDATE customer
SET display_name = full_name
WHERE display_name IS NULL
  AND customer_id > :last_id
  AND customer_id <= :next_id;
~~~

Điều kiện theo khoảng ID giúp chia nhỏ công việc. Điều kiện `display_name IS NULL` làm lần chạy lại không ghi đè giá trị mới đã được bridge version cập nhật. Với dữ liệu lớn, ghi checkpoint sau khi mỗi batch commit và giới hạn tốc độ để tránh tăng tải database.

Nếu dữ liệu có thể được chỉnh sửa đồng thời, cần định nghĩa quy tắc chọn giá trị có thẩm quyền. Không để backfill ghi đè một thay đổi mới hơn. Có thể dùng version column, updated_at hoặc điều kiện so sánh cụ thể; timestamp chỉ phù hợp nếu nguồn thời gian và semantics cập nhật đủ tin cậy.

### Bước 4: Verify

Đếm số bản ghi còn thiếu và so sánh dữ liệu:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE display_name IS NULL;

SELECT customer_id, full_name, display_name
FROM customer
WHERE display_name IS DISTINCT FROM full_name
LIMIT 100;
~~~

Hai truy vấn này chỉ phù hợp nếu hai cột được kỳ vọng giống nhau ở giai đoạn này. Nếu quy tắc chuyển đổi có chuẩn hóa hoặc thay đổi semantics, hãy so sánh bằng biểu thức chuyển đổi chính xác thay vì so sánh chuỗi trực tiếp.

### Bước 5: Switch reads

Sau khi backfill hoàn tất và mọi writer cập nhật cả hai cột, triển khai phiên bản đọc `display_name`. Trong giai đoạn rollout, bridge version vẫn ghi cả hai cột, nên reader mới và bridge cũ cùng tương thích.

~~~sql
SELECT customer_id, display_name
FROM customer
WHERE customer_id = :customer_id;
~~~

Nếu cần rollback về bridge version, cột `full_name` vẫn được cập nhật nên code cũ tiếp tục hoạt động.

### Bước 6: Stop legacy writes và contract

Sau khi tất cả workload đã chạy phiên bản đọc/ghi schema mới, triển khai phiên bản chỉ còn ghi `display_name`. Chờ đến khi không còn Pod, worker, CronJob, consumer, script vận hành hoặc client nào tham chiếu `full_name`. Sau đó mới xóa cột cũ trong migration riêng:

~~~sql
ALTER TABLE customer
DROP COLUMN full_name;
~~~

Đây là bước phá hủy và cần được thực hiện sau khi đã xác minh phụ thuộc cũ đã được gỡ. Nếu cần quay lại binary rất cũ sau bước này, phải có migration phục hồi dữ liệu hoặc một phiên bản tương thích khác; rollback Deployment đơn thuần không khôi phục cột đã xóa.

## 5. Dual read và dual write cần quy tắc rõ ràng

Dual read và dual write là kỹ thuật chuyển đổi, không phải giải pháp mặc định cho mọi schema change.

### Dual read

Ứng dụng đọc giá trị mới nếu có, nếu không thì fallback sang giá trị cũ:

~~~sql
SELECT COALESCE(display_name, full_name) AS effective_name
FROM customer
WHERE customer_id = :customer_id;
~~~

Cách này hữu ích khi dữ liệu mới chưa được backfill đầy đủ. Tuy nhiên, nếu writer cũ chỉ cập nhật `full_name` trong khi `display_name` đã có giá trị, biểu thức trên sẽ tiếp tục đọc giá trị mới cũ và bỏ qua cập nhật mới. Vì vậy, dual read với ưu tiên cột mới chỉ an toàn khi writer cũ không còn ghi hoặc có cơ chế đồng bộ legacy writes.

### Dual write

Ghi cả cấu trúc cũ và mới trong cùng transaction nếu chúng ở cùng database:

~~~sql
BEGIN;

UPDATE customer
SET full_name = :name,
    display_name = :name
WHERE customer_id = :customer_id;

COMMIT;
~~~

Nếu một trong hai cập nhật thất bại, transaction rollback cả hai. Không thực hiện hai lần ghi tách rời rồi giả định chúng luôn cùng thành công.

Nếu hai đích ghi thuộc hai hệ thống khác nhau, transaction cục bộ không thể bảo đảm cả hai cùng commit. Khi đó cần outbox, saga, retry có idempotency và reconciliation.

### Tránh dual write kéo dài

Dual write làm tăng độ phức tạp:

- Hai field có thể lệch nhau nếu có writer không tuân thủ.
- Mọi writer phải hiểu quy tắc cập nhật cả hai.
- Code và schema phải giữ hai đường tương thích lâu hơn.
- Rollback cần xác định field nào là nguồn có thẩm quyền.

Hãy đặt điều kiện kết thúc dual write và xóa nhánh cũ sau khi đã xác minh không còn consumer phụ thuộc.

## 6. Thay đổi kiểu dữ liệu và semantics

Không chỉ đổi tên cột mới gây mất tương thích. Đổi kiểu dữ liệu, độ chính xác hoặc ý nghĩa của field cũng có thể làm phiên bản cũ hiểu sai.

### Đổi kiểu dữ liệu

Ví dụ chuyển `amount` từ integer lưu đơn vị đồng sang decimal lưu đơn vị tiền tệ. Không nên thay kiểu và ý nghĩa ngay trong một lần deploy.

Một lộ trình:

1. Thêm cột mới với kiểu và đơn vị được định nghĩa rõ.
2. Triển khai code đọc được cột cũ và mới.
3. Ghi dữ liệu mới theo quy tắc chuyển đổi đã thống nhất.
4. Backfill giá trị cũ với phép chuyển đổi có kiểm thử.
5. So sánh tổng, min/max, số bản ghi và các trường hợp biên.
6. Chuyển reader sang cột mới.
7. Ngừng ghi cột cũ và xóa sau khi hết phụ thuộc.

Không đổi đơn vị từ đồng sang xu hoặc từ giây sang mili giây mà vẫn giữ nguyên tên field. Tên và schema cần thể hiện đơn vị hoặc contract phải được version hóa.

### Thêm enum value

Phiên bản cũ có thể dùng switch/case exhaustive và crash khi gặp trạng thái mới. Ví dụ trạng thái đơn hàng được thêm `RETURN_REQUESTED`.

Trình tự an toàn:

1. Triển khai reader cũ/new có thể xử lý hoặc bỏ qua trạng thái mới theo chính sách.
2. Xác nhận mọi consumer đã hỗ trợ trạng thái đó.
3. Sau đó mới cho writer bắt đầu phát trạng thái mới.
4. Theo dõi lỗi parse và số lượng trạng thái chưa biết.

Với PostgreSQL enum type, việc thêm giá trị dễ hơn việc loại bỏ hoặc đổi tên giá trị. Nếu trạng thái thay đổi thường xuyên, lookup table hoặc text với validation ở tầng ứng dụng có thể linh hoạt hơn, nhưng vẫn cần quy tắc tương thích.

### Null, default và ý nghĩa dữ liệu

Thêm nullable column có thể khiến code mới gặp NULL ở dữ liệu cũ. Cần xác định:

- NULL có nghĩa là chưa biết, chưa tính, không áp dụng hay giá trị rỗng?
- Giá trị mặc định có đúng với mọi bản ghi cũ không?
- Code mới có xử lý được NULL trong lúc backfill không?
- Khi nào có thể thêm NOT NULL constraint?

Không thay NULL bằng một giá trị giả như chuỗi rỗng hoặc số 0 nếu chúng mang ý nghĩa nghiệp vụ khác.

## 7. Tương thích với JSON, message và event schema

Database không phải nơi duy nhất nhiều phiên bản cùng truy cập. Message có thể nằm trong queue nhiều giờ hoặc nhiều ngày. Consumer cũ có thể đọc event được producer mới tạo sau khi rollout.

### Thay đổi additive

Thông thường an toàn hơn nếu:

- Thêm field tùy chọn.
- Giữ nguyên tên và ý nghĩa field hiện tại.
- Có default hoặc quy tắc fallback rõ.
- Consumer bỏ qua field chưa biết.
- Producer không yêu cầu consumer cũ phải hiểu field mới để hoàn tất xử lý.

Ví dụ event cũ:

~~~json
{
  "eventId": "evt-2048",
  "orderId": "ord-42",
  "status": "PAID"
}
~~~

Event mới thêm `currency`:

~~~json
{
  "eventId": "evt-2048",
  "orderId": "ord-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Consumer cũ có thể bỏ qua `currency` nếu logic của nó không cần field này. Consumer mới cần có fallback hoặc xác định cách xử lý event cũ không có `currency`.

### Thay đổi breaking

Đổi tên field, đổi kiểu, xóa field, đổi semantics hoặc thay cấu trúc lồng nhau có thể phá consumer cũ. Có thể:

- Dùng event version mới.
- Duy trì hai topic/contract trong thời gian chuyển đổi.
- Consumer mới đọc cả v1 và v2.
- Chuyển producer sau khi consumer đã hỗ trợ v2.
- Theo dõi consumer lag và thời hạn lưu message cũ trước khi ngừng v1.

Schema registry và compatibility checks có thể ngăn producer publish schema không tương thích với policy. Tuy nhiên, chúng không thay thế kiểm thử logic nghiệp vụ và không bảo đảm consumer thực sự xử lý đúng field.

### Event đã nằm trong queue

Một consumer mới có thể nhận message được tạo từ nhiều phiên bản trước đó. Vì vậy, không xóa parser cũ chỉ vì producer đã rollout xong. Chỉ gỡ support v1 sau khi:

- Queue không còn message v1.
- DLQ và replay store không còn event v1 cần xử lý.
- Không còn producer cũ.
- Consumer group và job replay đã được kiểm tra.

## 8. Cache, session và dữ liệu trong filesystem

Cache có thể tạo ra lỗi tương thích dù database schema vẫn đúng.

### Cache key và serialized value

Phiên bản cũ và mới có thể cùng đọc một key nhưng serialize object theo hai cấu trúc khác nhau. Nếu v2 ghi payload mới rồi v1 đọc, v1 có thể parse lỗi hoặc hiểu sai.

Các lựa chọn:

- Version hóa cache key, ví dụ `customer:v2:42`.
- Dùng schema có field tùy chọn và tolerant reader.
- Chấp nhận cache miss và nạp lại từ source of truth.
- Dual-read trong khoảng chuyển tiếp, nhưng phải giới hạn thời gian.

TTL không phải cơ chế tương thích đầy đủ. Nếu key cũ sống lâu hơn rollout, phiên bản mới vẫn có thể gặp payload cũ; nếu key mới được ghi trước khi Pod cũ dừng, phiên bản cũ có thể gặp payload mới.

### Session và token

Session store dùng chung phải có schema tương thích giữa phiên bản cũ và mới. Khi thêm field, giữ default hoặc fallback cho session cũ. Nếu thay đổi cấu trúc lớn, có thể version hóa session payload và hỗ trợ đọc hai version trong giai đoạn chuyển tiếp.

Không lưu session chỉ trong RAM của Pod nếu request có thể được chuyển đến replica khác hoặc Pod có thể bị thay thế.

### File và object storage

Nếu worker cũ đọc file format v1 còn worker mới ghi v2, cần giữ reader tương thích hoặc ghi ra object key/version mới. Có thể lưu metadata `formatVersion`, dùng converter, và chỉ xóa file cũ sau khi mọi consumer đã chuyển.

Không ghi đè file dùng chung bằng định dạng mới nếu tiến trình cũ vẫn cần đọc file đó. Dùng object key bất biến/versioned object và một bản ghi pointer có thể chuyển đổi có kiểm soát.

## 9. Migration dữ liệu lớn: chạy theo batch và có thể tiếp tục

Backfill hàng triệu bản ghi trong một transaction lớn có thể giữ lock lâu, tạo nhiều WAL/undo, tăng replication lag và ảnh hưởng request trực tuyến. Hãy chia migration thành batch có checkpoint.

Một worker backfill có thể:

1. Đọc một khoảng ID hoặc partition.
2. Chuyển đổi dữ liệu theo quy tắc xác định.
3. Ghi kết quả bằng update có điều kiện.
4. Commit batch.
5. Ghi checkpoint sau commit.
6. Chuyển sang batch tiếp theo.

~~~mermaid
flowchart TD
    A["Read checkpoint"] --> B["Fetch next ID range"]
    B --> C["Transform records"]
    C --> D["Conditional update"]
    D --> E["Commit batch"]
    E --> F["Persist checkpoint"]
    F --> G{"More records?"}
    G -->|"Yes"| B
    G -->|"No"| H["Verify completion"]
~~~

### Migration phải idempotent

Nếu worker crash sau khi commit batch nhưng trước khi ghi checkpoint, batch đó có thể chạy lại. Update có điều kiện, unique key và quy tắc chuyển đổi xác định giúp lần chạy lại không làm sai dữ liệu.

Không ghi checkpoint trước khi side effect của batch commit. Nếu checkpoint tiến trước, worker mới có thể bỏ qua dữ liệu chưa được chuyển đổi.

### Điều tiết tải

- Giới hạn batch size và số worker song song.
- Theo dõi CPU, I/O, lock wait, replication lag và query latency.
- Có thể tạm dừng backfill khi tải hệ thống vượt ngưỡng.
- Ưu tiên index phù hợp cho việc tìm bản ghi chưa chuyển đổi.
- Tránh tạo một đợt cập nhật lớn làm tăng bloat hoặc ảnh hưởng vacuum.
- Chạy migration trên bản sao dữ liệu có quy mô tương tự trước production.

Với PostgreSQL, một số thao tác như `CREATE INDEX CONCURRENTLY` có semantics riêng và không chạy bên trong transaction block thông thường. Cần xem tài liệu đúng phiên bản database trước khi chọn cách triển khai DDL online.

## 10. Kiểm soát ghi đồng thời từ nhiều phiên bản

Ngay cả khi schema tương thích, hai phiên bản có thể cùng cập nhật một bản ghi. Nếu cả hai đọc cùng một giá trị rồi ghi lại, cập nhật sau có thể ghi đè cập nhật trước.

### Optimistic concurrency

Dùng version column để cập nhật có điều kiện:

~~~sql
UPDATE customer
SET display_name = :new_name,
    version = version + 1
WHERE customer_id = :customer_id
  AND version = :expected_version;
~~~

Nếu số dòng cập nhật bằng 0, bản ghi đã bị thay đổi hoặc không tồn tại. Ứng dụng cần đọc lại và quyết định retry, merge hoặc trả conflict.

Version column cần được mọi phiên bản writer tôn trọng. Nếu một writer cũ cập nhật dữ liệu mà không kiểm tra/tăng version, optimistic concurrency có thể không phát hiện được thay đổi đó.

### Atomic update và constraint

Đối với counter hoặc số lượng, dùng phép cập nhật nguyên tử trong database thay vì đọc vào RAM rồi ghi lại:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

Kiểm tra số dòng được cập nhật để biết có đủ hàng hay không. Có thể thêm CHECK constraint để database bảo vệ invariant ngay cả khi nhiều phiên bản ứng dụng cùng ghi.

### Transaction và thứ tự cập nhật

Nếu một thay đổi liên quan nhiều bảng, dùng transaction để giữ invariant trong database. Chọn isolation level phù hợp và xác định cách xử lý deadlock/serialization failure. Không giả định thứ tự request đến Pod cũng là thứ tự commit tại database.

Nếu nghiệp vụ yêu cầu thứ tự theo account, order hoặc aggregate, dùng sequence/version có thẩm quyền và kiểm tra nó khi ghi.

## 11. Kubernetes rollout và thời gian coexistence

Deployment RollingUpdate cho phép Pod cũ và mới cùng chạy. Hai tham số `maxSurge` và `maxUnavailable` điều khiển số Pod thêm và số Pod không sẵn sàng trong quá trình cập nhật, nhưng không tạo ra transaction trên database.

Ví dụ ba replica với `maxSurge: 1` và `maxUnavailable: 0` có thể giữ đủ ba Pod Ready nếu cluster đủ capacity và Pod mới vượt readiness. Trong thời gian này, code v1 và v2 cùng có thể xử lý request.

### Readiness không kiểm tra schema compatibility

Readiness probe chỉ cho biết Pod có thể nhận traffic theo điều kiện mà ứng dụng khai báo. Một Pod có thể Ready nhưng vẫn ghi dữ liệu mà worker cũ không đọc được. Cần có kiểm thử contract và metrics để xác minh tương thích dữ liệu.

### Tính cả worker và Job

Khi đánh giá “đã hết phiên bản cũ chưa?”, cần kiểm tra:

- API Deployment và mọi ReplicaSet cũ.
- Worker Deployment/StatefulSet.
- Job đang chạy hoặc đã tạo nhưng chưa bắt đầu.
- CronJob và lần chạy được tạo từ template cũ.
- Consumer group, connector hoặc service khác đọc cùng queue.
- Script vận hành và công cụ nội bộ.

Pod cũ biến mất không có nghĩa mọi process cũ đã dừng. Job có thể tồn tại lâu hơn rollout của API.

### Migration Job

Có thể dùng Kubernetes Job để chạy migration, nhưng cần kiểm soát quyền và concurrency. Tránh để mọi Pod API tự chạy cùng migration lúc khởi động nếu migration không có cơ chế lock/serialization. Một pipeline hoặc migration Job riêng thường dễ kiểm soát thứ tự hơn.

Migration Job nên:

- Dùng image đã pin theo version/digest.
- Có quyền database tối thiểu cần thiết.
- Có timeout và retry phù hợp.
- Ghi log/checkpoint có thể truy vết.
- Dùng advisory lock hoặc cơ chế claim nguyên tử nếu có khả năng hai lần chạy đồng thời.
- Tách DDL destructive khỏi bước deploy code mới.

## 12. Rollback khi schema đã tiến lên

Rollback ứng dụng không đồng nghĩa rollback dữ liệu. Sau khi phiên bản mới ghi dữ liệu theo schema mới, binary cũ có thể không hiểu các giá trị đó.

### Giữ khả năng đọc ngược

Trong giai đoạn chuyển đổi:

- Giữ cột cũ và tiếp tục cập nhật nếu binary cũ còn có thể được khởi chạy lại.
- Không phát giá trị enum mới trước khi mọi reader cũ có cách xử lý.
- Giữ parser cho event cũ và mới.
- Giữ format file cũ hoặc converter trong thời hạn rollback.
- Chỉ contract sau khi rollback window đã đóng và đã xác minh.

### Rollback hay forward-fix?

| Tình huống | Hướng xử lý có thể phù hợp |
|---|---|
| Pod mới lỗi nhưng schema chỉ được mở rộng additive | Rollback binary về phiên bản tương thích |
| Dữ liệu mới đã được ghi nhưng cột cũ vẫn được dual-write | Có thể rollback về bridge version |
| Cột cũ đã bị xóa | Cần migration phục hồi hoặc phát hành code mới tương thích schema hiện tại |
| Event v2 đã phát ra và consumer cũ không hiểu | Dừng producer v2, hỗ trợ consumer hoặc chuyển event qua adapter |
| Dữ liệu bị biến đổi sai | Khôi phục từ backup/ledger hoặc chạy corrective migration có đối soát |

Trước khi contract, hãy xác định rõ thời điểm kết thúc rollback window. Nếu yêu cầu vận hành cần quay lại binary cũ trong 24 giờ, không nên xóa cột cũ ngay sau rollout thành công.

## 13. Kiểm thử ma trận tương thích

Kiểm thử một phiên bản đơn lẻ với schema mới không đủ. Cần kiểm tra những tổ hợp thực sự tồn tại trong rollout.

| Reader | Writer | Câu hỏi kiểm thử |
|---|---|---|
| v1 | v1 | Hành vi hiện tại có còn đúng không? |
| v1 | v2 | Reader cũ có hiểu dữ liệu mới ghi không? |
| v2 | v1 | Reader mới có xử lý dữ liệu cũ hoặc dữ liệu chưa backfill không? |
| v2 | v2 | Phiên bản mới có hoạt động đúng sau khi chuyển hoàn toàn không? |
| rollback v1 | dữ liệu đã ghi bởi v2 | Có thể rollback binary mà không làm lỗi đọc/ghi không? |

Các bài kiểm thử nên bao gồm:

1. Chạy integration test với schema trước migration và sau expand.
2. Chạy contract test cho reader cũ với payload do writer mới tạo.
3. Chạy contract test cho reader mới với dữ liệu cũ chưa backfill.
4. Rollout v2 khi v1 vẫn xử lý request và worker.
5. Dừng rollout giữa chừng rồi tiếp tục hoặc rollback.
6. Chạy backfill đồng thời với request cập nhật bản ghi.
7. Replay event cũ từ queue và DLQ.
8. Chạy migration Job hai lần để kiểm tra idempotency/locking.
9. Thử restore backup và kiểm tra khả năng đọc bằng phiên bản dự kiến.
10. Theo dõi lỗi parse, NULL, constraint, lock wait và replication lag.

### Kiểm thử N-1 và N+1

Ngoài kiểm tra v1 và v2, có thể kiểm tra phiên bản N-1 với schema mới và phiên bản N+1 với dữ liệu được tạo bởi phiên bản hiện tại. Điều này giúp phát hiện migration quá chặt khiến rollback hoặc release kế tiếp không thể hoạt động.

## 14. Quan sát trong giai đoạn chuyển đổi

Migration và rollout cần metrics để biết khi nào có thể chuyển giai đoạn.

| Chỉ số | Dấu hiệu cần theo dõi |
|---|---|
| Replica theo image/version | Còn Pod hoặc worker cũ không? |
| Request error rate | Có lỗi parse, missing column hoặc constraint không? |
| Database lock wait | DDL/backfill có chặn request không? |
| Query latency | Migration có làm chậm truy vấn trực tuyến không? |
| Backfill progress | Còn bao nhiêu bản ghi chưa chuyển? |
| Data mismatch count | Có bản ghi cũ/mới không đồng nhất không? |
| Consumer lag | Có message cũ còn chờ xử lý không? |
| Unknown enum/schema count | Có consumer không hiểu giá trị mới không? |
| Cache miss/deserialize error | Có xung đột payload giữa các phiên bản không? |
| Rollback readiness | Còn dữ liệu và schema cần thiết cho binary cũ không? |

Log nên ghi phiên bản ứng dụng, migration version, correlation ID và loại lỗi. Không ghi payload nhạy cảm hoặc secret để debug schema.

## 15. Quy trình phát hành có thay đổi dữ liệu

Một quy trình tham khảo:

1. **Inventory:** tìm mọi reader/writer của bảng, event, cache hoặc file bị ảnh hưởng; gồm API, worker, Job, CronJob và service bên ngoài.
2. **Design:** lập ma trận tương thích và xác định nguồn dữ liệu có thẩm quyền trong từng giai đoạn.
3. **Expand:** thêm cột, bảng, field hoặc event version mới theo cách additive.
4. **Deploy bridge:** phát hành code có thể đọc dữ liệu cũ và ghi theo quy tắc tương thích.
5. **Backfill:** chuyển dữ liệu theo batch, có checkpoint, retry an toàn và điều tiết tải.
6. **Verify:** so sánh số lượng, checksum, invariant và các trường hợp biên.
7. **Switch:** chuyển reader sang cấu trúc mới; theo dõi metrics và giữ đường rollback.
8. **Drain old versions:** xác nhận không còn Pod, worker, Job, CronJob hoặc consumer cũ.
9. **Stop legacy writes:** ngừng cập nhật schema/format cũ và theo dõi thêm một khoảng thời gian.
10. **Contract:** xóa cấu trúc cũ trong migration riêng sau khi rollback window kết thúc.

Mỗi giai đoạn nên có điều kiện dừng và cách tiếp tục. Không gộp backfill lớn, chuyển reader và xóa cột vào cùng một bước deploy.

## 16. Những nhầm lẫn thường gặp

**“Deployment rollout thay tất cả Pod cùng lúc.”** RollingUpdate thay Pod theo tiến độ; phiên bản cũ và mới có thể cùng tồn tại và truy cập dữ liệu trong thời gian chuyển tiếp.

**“Migration thêm cột là an toàn nên không cần kiểm tra code cũ.”** Thêm cột thường ít phá vỡ hơn xóa cột, nhưng code cũ vẫn có thể gặp lỗi nếu schema constraint, default hoặc trigger thay đổi hành vi ghi.

**“Backfill xong là có thể xóa cột cũ.”** Writer cũ có thể tiếp tục cập nhật cột cũ sau backfill. Phải xác minh mọi writer đã chuyển và dữ liệu không còn lệch.

**“Dual read tự giải quyết mọi trường hợp.”** Nếu reader ưu tiên cột mới trong khi writer cũ chỉ cập nhật cột cũ, dữ liệu mới có thể stale. Cần quy tắc nguồn có thẩm quyền và đồng bộ writer rõ ràng.

**“Dual write luôn nguyên tử.”** Chỉ khi cả hai ghi nằm trong cùng transaction store. Ghi sang hai hệ thống độc lập cần outbox/saga/reconciliation.

**“Readiness probe thành công nghĩa là dữ liệu tương thích.”** Readiness chỉ phản ánh điều kiện phục vụ do ứng dụng kiểm tra; nó không chứng minh reader/writer của các phiên bản khác hiểu cùng schema.

**“Rollback binary sẽ khôi phục database.”** Rollback Deployment không tự hoàn tác migration hoặc side effect đã commit. Cần schema tương thích ngược, corrective migration hoặc phục hồi dữ liệu.

**“CronJob cũ sẽ tự biến mất khi API rollout xong.”** Job đã tạo và worker theo lịch có thể vẫn dùng image hoặc logic cũ. Cần kiểm kê và drain chúng trước contract.

## 17. Checklist trước khi thay đổi schema hoặc data contract

| Câu hỏi | Điều kiện cần có |
|---|---|
| Ai đọc và ghi dữ liệu này? | Danh sách API, worker, Job, CronJob, consumer và external client |
| Phiên bản cũ đọc được dữ liệu mới không? | Contract test hoặc quy tắc tolerant reader |
| Phiên bản mới đọc được dữ liệu cũ không? | Fallback/backfill và xử lý NULL |
| Hai phiên bản cùng ghi có thể làm lệch dữ liệu không? | Dual-write atomic, trigger có kiểm soát hoặc nguồn có thẩm quyền |
| Backfill có thể chạy lại không? | Idempotent update và checkpoint sau commit |
| Có thể rollback binary không? | Schema và data giữ tương thích trong rollback window |
| Khi nào xóa cấu trúc cũ? | Sau khi mọi legacy writer/reader đã dừng và đã xác minh |
| Có thể phát hiện sai lệch không? | Metrics, data comparison, logs và reconciliation |
| Có thử trên quy mô gần production không? | Có thử nghiệm DDL, lock, latency và replication lag |

## 18. Tự kiểm tra

1. Vì sao Pod v1 và v2 có thể cùng truy cập database trong một lần rolling update?
2. Phân biệt backward compatibility và forward compatibility bằng ví dụ reader/writer.
3. Vì sao cần thêm cột mới trước khi triển khai code sử dụng cột đó?
4. Trong ví dụ đổi tên cột, vì sao bridge version tiếp tục đọc cột cũ trong khi v1 vẫn còn chạy?
5. Vì sao backfill cần checkpoint sau commit và phải có khả năng chạy lại?
6. Khi nào dual write nằm trong một transaction có thể bảo đảm nguyên tử? Khi nào cần outbox hoặc saga?
7. Vì sao reader mới ưu tiên cột mới có thể đọc dữ liệu stale nếu writer cũ còn cập nhật cột cũ?
8. Vì sao cần chờ worker, Job và CronJob cũ kết thúc trước khi xóa schema cũ?
9. Một event mới thêm enum value. Nên triển khai consumer và producer theo thứ tự nào?
10. Vì sao rollback Deployment không tự khôi phục dữ liệu đã được migration?

Giữ tương thích khi nhiều phiên bản cùng truy cập dữ liệu đòi hỏi phối hợp code, schema, event và vòng đời workload. Mở rộng schema trước, triển khai bridge code, backfill có thể tiếp tục, xác minh dữ liệu, chuyển reader và chỉ contract khi mọi legacy reader/writer đã dừng. Cách làm này cho phép Kubernetes rollout, scale và tự phục hồi trong khi dữ liệu vẫn giữ được ý nghĩa đối với mọi phiên bản đang hoạt động.
