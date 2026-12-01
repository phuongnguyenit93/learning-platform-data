# Kiểm chứng dữ liệu trước khi thu hẹp schema và kết thúc chuyển đổi

## 1. Vì sao phải kiểm chứng trước khi thu hẹp schema?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi thay đổi database trong lúc triển khai, nhóm thường dùng quy trình Expand → Migrate → Contract để giữ phiên bản cũ và mới cùng hoạt động.

Ở giai đoạn Expand, nhóm thêm cấu trúc mới nhưng vẫn giữ cấu trúc cũ. Ở giai đoạn Migrate, ứng dụng được chuyển dần sang đọc/ghi cấu trúc mới và dữ liệu cũ được backfill. Chỉ sau khi xác minh dữ liệu đầy đủ, ứng dụng không còn phụ thuộc cấu trúc cũ và cửa sổ rollback đã kết thúc, nhóm mới thực hiện Contract để xóa cột/bảng cũ, constraint cũ hoặc đường ghi tương thích.

Thao tác Contract thường khó đảo ngược hơn các bước trước. Nếu xóa cột cũ khi một worker cũ vẫn đọc nó, job chạy theo lịch có thể lỗi. Nếu backfill bỏ sót record, dữ liệu mới có thể sai dù dashboard tổng thể vẫn xanh. Nếu CDC chưa bắt kịp hoặc phép so sánh dùng hai thời điểm khác nhau, nhóm có thể kết luận nhầm rằng nguồn và đích đã đồng nhất.

Vì vậy, trước khi thu hẹp schema, cần có bằng chứng cho ba câu hỏi:

1. **Dữ liệu có đúng và đầy đủ không?** Record, quan hệ, trạng thái và invariant nghiệp vụ đã được chuyển chính xác chưa?
2. **Không còn thành phần nào cần schema cũ không?** Ứng dụng, worker, report, client, job, integration và công cụ vận hành đã chuyển sang contract mới chưa?
3. **Có thể phục hồi nếu phát hiện sai lệch không?** Backup, log thay đổi, cách forward-fix hoặc rollback dữ liệu đã được kiểm chứng chưa?

Sau bài học, bạn có thể lập kế hoạch kiểm chứng dữ liệu nguồn/đích, chọn phép đo phù hợp, kiểm tra backfill và CDC, đặt cổng trước Contract, lưu bằng chứng và quyết định khi nào an toàn để kết thúc migration.

## 2. Vị trí của kiểm chứng trong Expand → Migrate → Contract

```mermaid
flowchart TD
    A[Schema và ứng dụng hiện tại] --> B[EXPAND: thêm cấu trúc mới tương thích]
    B --> C[Deploy reader hỗ trợ cả cũ và mới]
    C --> D[MIGRATE: backfill / dual-write / CDC]
    D --> E[Chuyển dần reader và writer]
    E --> F[Kiểm chứng dữ liệu và consumer]
    F --> G{Tất cả cổng Contract đạt?}
    G -->|Không| H[Giữ schema cũ, điều tra và sửa sai lệch]
    H --> D
    G -->|Có| I[CONTRACT: dừng tương thích cũ và thu hẹp schema]
    I --> J[Kiểm chứng sau Contract]
    J --> K[Đóng migration và lưu bằng chứng]
```

Các bước Expand và Migrate thường có thể triển khai trong nhiều release. Contract là một thay đổi riêng, có cổng phê duyệt riêng. Không nên gộp xóa cấu trúc cũ vào cùng lần deploy đầu tiên của ứng dụng mới nếu vẫn cần khả năng rollback.

| Giai đoạn | Trạng thái dữ liệu | Việc cần kiểm chứng |
| --- | --- | --- |
| Trước Expand | Chỉ có schema cũ | Baseline, backup, owner, invariant và cách phục hồi |
| Sau Expand | Có schema cũ và mới | Ứng dụng cũ vẫn chạy; schema mới không phá reader/writer hiện tại |
| Trong Migrate | Dữ liệu có thể ở dạng cũ, mới hoặc cả hai | Backfill, dual-write/CDC, độ trễ, sai lệch và khả năng chạy lại |
| Trước Contract | Dữ liệu mới đã là nguồn chuẩn | Đầy đủ dữ liệu, không còn reader/writer cũ, rollback window đã đóng |
| Sau Contract | Chỉ còn schema mới | Ứng dụng và tác vụ chạy đúng; không còn truy vấn hoặc phụ thuộc cấu trúc đã xóa |

## 3. Xác định nguồn dữ liệu chuẩn và phạm vi migration

Trước khi so sánh dữ liệu, phải biết chính xác dữ liệu nào đang được chuyển và hệ thống nào có thẩm quyền ghi.

Ghi rõ:

- Database/schema/table nguồn và đích.
- Khóa chính, khóa ngoại, partition key và phạm vi tenant.
- Cột được copy, đổi tên, tính lại, chuẩn hóa hoặc loại bỏ.
- Những bảng có thể thay đổi trong khi backfill.
- Writer hiện tại: API, worker, batch, CDC consumer, admin tool hoặc integration.
- Reader hiện tại: service, report, analytics, export, search index và tác vụ định kỳ.
- Nguồn dữ liệu chuẩn trong từng giai đoạn và thời điểm chuyển quyền ghi.
- Mục tiêu RPO/RTO, cửa sổ rollback và người phê duyệt.

Không giả định bảng nguồn là nguồn chuẩn nếu ứng dụng đã bắt đầu ghi sang bảng đích. Trong giai đoạn dual-write, có thể có record chỉ tồn tại ở một bên hoặc hai bên khác nhau. Cần quy tắc xác định nguồn chuẩn theo từng loại record và thời điểm.

### 3.1. Lập inventory các đối tượng cần kiểm tra

| Đối tượng | Ví dụ | Kiểm chứng cần có |
| --- | --- | --- |
| Bảng giao dịch | `orders`, `payments`, `refunds` | Count, khóa, trạng thái, tổng tiền và quan hệ |
| Bảng con | `order_items`, `order_events` | Không orphan, số dòng theo parent và tổng hợp nghiệp vụ |
| Bảng danh mục | `products`, `shipping_methods` | Khóa duy nhất, mã tham chiếu và giá trị hợp lệ |
| Dữ liệu lớn | JSON, binary, large object | Kích thước, checksum hoặc hash theo chunk |
| Sequence/identity | ID tự tăng | Giá trị tiếp theo không trùng khóa đã dùng |
| Index/constraint | Unique, FK, check | Tồn tại, trạng thái validate và hiệu quả thực tế |
| Trigger/procedure/view | Logic trong database | Được chuyển đổi, kiểm thử và không còn phụ thuộc schema cũ |
| Metadata vận hành | Role, grant, owner, partition | Quyền đúng, không mất policy và partition cần thiết |

Inventory cần bao gồm cả đối tượng không nằm trong bảng chính. Một migration có thể copy đủ record nhưng bỏ quên view, trigger, sequence, extension, quyền truy cập hoặc job gọi stored procedure cũ.

## 4. Xây dựng baseline trước khi backfill

Baseline là ảnh chụp trạng thái ban đầu dùng để đối chiếu tiến độ và kết quả. Nên thu thập trước khi bắt đầu thay đổi dữ liệu.

Các thông tin nên lưu:

- Tổng số record và số record theo partition/tenant/trạng thái.
- Min/max khóa hoặc thời gian tạo/cập nhật.
- Số lượng null, duplicate, orphan và giá trị ngoài miền hợp lệ.
- Tổng hợp nghiệp vụ như tổng tiền theo currency, số đơn theo trạng thái, số payment/refund.
- Phiên bản schema và migration đã áp dụng.
- Watermark/log position nếu dùng CDC.
- Thời điểm snapshot, isolation level và cách xử lý dữ liệu phát sinh trong lúc đo.
- Tải hệ thống khi chạy truy vấn baseline.

Baseline phải có timestamp và cách tạo rõ ràng. Nếu dữ liệu đang thay đổi liên tục, hai lần count ở hai thời điểm khác nhau không thể dùng trực tiếp để kết luận thiếu hoặc thừa record. Cần snapshot nhất quán hoặc watermark để xác định cùng một tập thay đổi.

### 4.1. Xác định invariant nghiệp vụ

Invariant là điều kiện phải luôn đúng bất kể schema hoặc cách lưu thay đổi. Ví dụ:

- Tổng tiền các dòng hàng cộng phí và thuế bằng tổng tiền đơn theo quy tắc làm tròn.
- Payment đã capture không thể đồng thời ở trạng thái chưa thanh toán.
- Mọi `order_item.order_id` phải tham chiếu đến một order tồn tại.
- Mỗi giao dịch ngoài có một idempotency key duy nhất trong phạm vi đã định.
- Số dư ledger sau migration phải cân bằng theo từng currency.
- Một đơn hàng không có hai record active cho cùng khóa nghiệp vụ.

Chọn invariant quan trọng hơn chỉ so sánh số lượng dòng. Hai database có cùng count nhưng có thể chứa những record khác nhau hoặc tổng tiền bị sai.

## 5. Kiểm chứng độ đầy đủ của dữ liệu

### 5.1. So sánh số lượng record

Count theo bảng là bước đầu tiên, không phải bằng chứng duy nhất.

```sql
SELECT COUNT(*) AS source_count FROM source_db.public.orders;
SELECT COUNT(*) AS target_count FROM target_db.public.orders;
```

Hai câu lệnh trên chỉ mang tính minh họa; cú pháp truy cập database khác nhau theo hệ quản trị. Với hai database độc lập, cần chạy truy vấn ở từng phía rồi so sánh kết quả từ cùng snapshot hoặc cùng watermark.

Nên chia count theo:

- Partition hoặc khoảng khóa.
- Tenant/customer.
- Trạng thái nghiệp vụ.
- Khoảng thời gian tạo/cập nhật.
- Loại record hoặc nguồn phát sinh.

Nếu tổng count bằng nhau nhưng một partition thiếu record và partition khác thừa record, count tổng sẽ che mất sai lệch.

### 5.2. Kiểm tra khóa thiếu và khóa dư

Nếu nguồn và đích có thể truy vấn trong cùng hệ thống hoặc qua công cụ đối chiếu, dùng anti-join hoặc phép so sánh tập khóa. Ví dụ SQL khái niệm:

```sql
-- Các order có ở nguồn nhưng chưa có ở đích.
SELECT s.id
FROM source_orders s
LEFT JOIN target_orders t ON t.id = s.id
WHERE t.id IS NULL;

-- Các order có ở đích nhưng không có ở nguồn.
SELECT t.id
FROM target_orders t
LEFT JOIN source_orders s ON s.id = t.id
WHERE s.id IS NULL;
```

Với bảng lớn, chạy theo chunk/partition để giới hạn tải và có thể tiếp tục từ checkpoint. Lưu số lượng và danh sách khóa sai lệch theo quyền truy cập phù hợp; tránh xuất payload nhạy cảm không cần thiết.

### 5.3. Kiểm tra quan hệ và record mồ côi

Ví dụ tìm order item không có order cha:

```sql
SELECT COUNT(*) AS orphan_items
FROM target_order_items i
LEFT JOIN target_orders o ON o.id = i.order_id
WHERE o.id IS NULL;
```

Kiểm tra cả chiều ngược nếu mô hình có quan hệ bắt buộc: order phải có ít nhất một item, payment phải gắn với order hợp lệ, refund phải tham chiếu payment đã tồn tại. Không phải mọi quan hệ đều là FK vật lý; có thể cần truy vấn theo invariant nghiệp vụ.

## 6. Kiểm chứng nội dung và tính đúng đắn

Count bằng nhau không chứng minh nội dung bằng nhau. Cần so sánh các trường quan trọng và những phép biến đổi đã thực hiện.

### 6.1. So sánh theo khóa và trường

Chọn các trường đại diện:

- ID và foreign key.
- Trạng thái nghiệp vụ.
- Số tiền, currency, thuế, phí và tỷ lệ.
- Timestamp và timezone.
- Các field được đổi tên hoặc đổi kiểu.
- Field mới được backfill hoặc tính toán.
- Field JSON/metadata nếu chúng ảnh hưởng hành vi.

So sánh theo primary key, không so sánh theo thứ tự dòng vì thứ tự truy vấn không được đảm bảo nếu không có `ORDER BY`. Chuẩn hóa representation trước khi hash hoặc diff: decimal precision, timezone, null/default, encoding và thứ tự key JSON phải được thống nhất.

### 6.2. Hash/checksum theo chunk

Với bảng lớn, có thể tính hash ổn định theo từng khoảng khóa hoặc partition để phát hiện khác biệt mà không phải xuất toàn bộ dữ liệu. Quy trình tham khảo:

1. Chọn chunk theo khóa hoặc partition.
2. Chọn tập cột và quy tắc canonicalization.
3. Tạo hash cho từng record hoặc nhóm record theo thứ tự khóa xác định.
4. So sánh hash nguồn/đích cùng snapshot hoặc watermark.
5. Nếu hash khác, chia nhỏ chunk để tìm record sai lệch.
6. Ghi lại thuật toán, version code, phạm vi và thời điểm chạy.

Hash chỉ đáng tin khi hai bên dùng cùng cách chuẩn hóa và cùng tập dữ liệu. Không hash trực tiếp JSON nếu thứ tự key hoặc biểu diễn số có thể khác mà semantics không đổi. Hash khớp cũng không thay thế kiểm tra invariant nghiệp vụ và kiểm tra quan hệ.

### 6.3. Kiểm tra tổng hợp nghiệp vụ

Ví dụ kiểm tra tổng tiền theo currency và trạng thái:

```sql
SELECT currency, status, COUNT(*) AS order_count,
       SUM(total_amount) AS total_amount
FROM target_orders
GROUP BY currency, status
ORDER BY currency, status;
```

So sánh với kết quả nguồn trên cùng tập record. Không cộng các currency khác nhau vào một tổng duy nhất. Kiểm tra precision và quy tắc làm tròn; `SUM` có thể che hai sai lệch trái dấu nên cần phân tích theo nhóm và record quan trọng.

### 6.4. Kiểm tra null, default và miền giá trị

Ví dụ:

```sql
SELECT COUNT(*) AS missing_delivery_window
FROM target_orders
WHERE delivery_window IS NULL;

SELECT status, COUNT(*)
FROM target_orders
GROUP BY status
ORDER BY status;
```

Null không nhất thiết là lỗi nếu field được phép thiếu. Cần so sánh với quy tắc migration: field nào bắt buộc, record nào được miễn, default nào được áp dụng và có bao nhiêu record chưa backfill.

## 7. Kiểm tra chuyển đổi kiểu dữ liệu và semantics

Migration thường thay đổi cách biểu diễn dữ liệu. Các phép chuyển đổi phải được kiểm tra ở cấp giá trị và nghiệp vụ.

| Thay đổi | Rủi ro | Kiểm chứng |
| --- | --- | --- |
| Integer sang decimal | Mất precision hoặc overflow | So sánh giá trị gốc, scale, rounding và giới hạn |
| Local time sang UTC | Lệch giờ, DST hoặc diễn giải sai timezone | So sánh instant, timezone nguồn và trường hợp DST |
| String sang enum | Giá trị legacy không map được | Đếm giá trị ngoài mapping, kiểm tra fallback |
| Text sang JSON | JSON không hợp lệ hoặc mất field | Parse, schema validate, kiểm tra null và encoding |
| Đổi đơn vị tiền | Nhầm đồng/xu hoặc currency | So sánh theo currency và quy tắc quy đổi |
| Tách một cột thành nhiều cột | Mất thông tin hoặc mapping mơ hồ | Kiểm tra mapping hai chiều và record ngoại lệ |
| Gộp nhiều bảng | Trùng khóa hoặc mất nguồn gốc | Kiểm tra cardinality, provenance và duplicate |

Không chỉ kiểm tra conversion không ném exception. Ví dụ `2026-11-30 09:00` không có timezone có thể được diễn giải thành UTC hoặc giờ địa phương tùy code. Cần định nghĩa timezone nguồn và đích trước khi so sánh.

Với decimal, không chuyển tiền qua floating point nếu cần độ chính xác tài chính. Dùng kiểu decimal/numeric phù hợp và kiểm tra quy tắc rounding tại mọi bước.

## 8. Kiểm chứng backfill và dual-write

### 8.1. Backfill phải có thể tiếp tục và chạy lại an toàn

Backfill trên bảng lớn nên chia batch, có checkpoint, giới hạn tốc độ và metric tiến độ. Một batch cần có thể chạy lại mà không tạo duplicate hoặc ghi đè dữ liệu mới hơn.

Thiết kế backfill cần xác định:

- Phạm vi khóa bắt đầu/kết thúc và checkpoint đã hoàn thành.
- Điều kiện chỉ cập nhật record chưa được migrate hoặc có version cũ.
- Cách xử lý record bị xóa hoặc cập nhật trong lúc chạy.
- Retry, timeout, deadlock và batch thất bại.
- Số record đọc, ghi, bỏ qua, lỗi và retry.
- Tốc độ tối đa để không gây tải quá mức lên production.
- Cách xác minh mỗi batch sau khi hoàn tất.

Nếu ứng dụng đang ghi đồng thời, backfill không được ghi đè giá trị mới hơn. Có thể dùng version, `updated_at`, sequence hoặc điều kiện compare-and-set để chỉ cập nhật khi record chưa thay đổi kể từ lúc đọc. Điều kiện cụ thể phụ thuộc hệ quản trị và mô hình dữ liệu.

### 8.2. Dual-write cần reconciliation

Nếu ứng dụng ghi cả cấu trúc cũ và mới, một giao dịch có thể thành công ở một nơi nhưng thất bại ở nơi còn lại. Với cùng database, transaction có thể giúp atomic trong phạm vi transaction đó; với hai database hoặc hệ thống ngoài, không có atomicity mặc định.

Kiểm chứng dual-write bằng cách:

1. Ghi nhận một transaction ID/correlation ID cho mỗi thao tác.
2. So sánh kết quả hai phía theo khóa nghiệp vụ.
3. Đếm trường hợp chỉ ghi một phía, ghi trùng hoặc ghi sai thứ tự.
4. Xác minh retry có idempotent và không nhân đôi side effect.
5. Chạy reconciliation theo lô và lưu danh sách ngoại lệ.
6. Chỉ tắt dual-write khi reader/writer mới đã là nguồn chuẩn và có quyết định rõ.

Không dừng dual-write chỉ vì số lượng mismatch trong một lần query bằng 0. Cần quan sát qua cửa sổ đủ dài, bao phủ retry, job nền và những luồng ghi ít xảy ra.

## 9. Kiểm chứng CDC và replication watermark

Khi dùng Change Data Capture (CDC) hoặc replication, snapshot ban đầu chỉ chứa dữ liệu đến một thời điểm. Các thay đổi phát sinh sau snapshot phải được apply đầy đủ trước khi cutover hoặc kết luận dữ liệu đã đồng bộ.

Các khái niệm cần theo dõi:

- **Snapshot position:** vị trí log hoặc watermark tại thời điểm snapshot nhất quán.
- **Source high watermark:** vị trí thay đổi mới nhất đã commit ở nguồn.
- **Target applied watermark:** vị trí đích đã apply thành công.
- **Replication lag:** chênh lệch theo thời gian hoặc vị trí log, tùy hệ thống.
- **Apply error:** record/event không thể áp dụng do schema, constraint, conflict hoặc lỗi mạng.

Trước khi cutover, xác nhận target đã apply đến watermark yêu cầu, không còn lỗi chưa xử lý và mọi bảng/partition cần thiết đều nằm trong scope CDC. Một metric lag thấp không đủ nếu một bảng quan trọng bị loại khỏi capture hoặc apply error đang bị retry vô hạn.

### 9.1. Kiểm tra phạm vi CDC

Xác minh:

- Bảng và cột nào được capture; có filter theo row/column không?
- DDL/schema change có được capture và áp dụng không?
- Delete, truncate, large object, sequence và partition có được xử lý không?
- Transaction nhiều bảng có giữ thứ tự/atomicity cần thiết không?
- Có message bị skip, dead-letter hoặc transform error không?
- Watermark có được so sánh cùng hệ quy chiếu và snapshot không?

### 9.2. Ví dụ điều kiện cutover với CDC

Một runbook có thể yêu cầu:

- Source writer đã được quiesce hoặc có cơ chế xác định điểm chốt cuối.
- Target applied watermark bằng hoặc vượt final source watermark.
- Không có apply error chưa giải quyết.
- Count/checksum/invariant ở các partition quan trọng đạt.
- Sequence/identity và quyền ghi đã được kiểm tra.
- Người phụ trách dữ liệu xác nhận bằng chứng.

Không dùng một ngưỡng lag chung cho mọi hệ thống. Với dữ liệu tài chính, yêu cầu có thể là bắt kịp hoàn toàn đến final watermark. Với dữ liệu analytics có thể chấp nhận độ trễ khác, nhưng phải ghi rõ RPO và mục đích sử dụng.

## 10. Kiểm tra constraint, index, sequence và metadata

Trước Contract, kiểm tra không chỉ record mà cả cấu trúc bảo vệ dữ liệu.

### 10.1. Constraint

- Primary key và unique constraint không có duplicate.
- Foreign key không có orphan record và đã validate.
- Check constraint phản ánh đúng miền giá trị mới.
- NOT NULL chỉ được bật khi không còn record hợp lệ bị null.
- Default có semantics đúng cho insert từ code cũ và mới.

Ví dụ tìm duplicate theo business key:

```sql
SELECT external_order_id, COUNT(*) AS duplicate_count
FROM target_orders
GROUP BY external_order_id
HAVING COUNT(*) > 1;
```

### 10.2. Index và query plan

Index mới có tồn tại và được sử dụng bởi query dự kiến không? Kiểm tra index validity, kích thước, write amplification, query plan và latency. Một index có thể được tạo nhưng invalid hoặc không được planner sử dụng. Việc xóa index cũ cần dựa trên query telemetry và thời gian quan sát đủ dài.

### 10.3. Sequence/identity

Nếu đích dùng sequence hoặc identity, giá trị tiếp theo phải lớn hơn mọi ID đã dùng và phù hợp với cơ chế cấp ID. Nếu sequence bị copy từ snapshot cũ, lần insert đầu tiên sau cutover có thể trùng primary key.

Ví dụ kiểm tra khái niệm với PostgreSQL cần xác minh tên sequence thực tế:

```sql
SELECT MAX(id) FROM target_orders;
SELECT last_value, is_called FROM target_orders_id_seq;
```

Không chỉnh sequence theo một câu lệnh chung nếu chưa xác minh quyền, cache sequence, concurrent writer và cách hệ quản trị cập nhật `is_called`. Việc đồng bộ sequence nên là bước riêng trong runbook cutover.

### 10.4. Metadata và quyền

Kiểm tra owner, role, grant, row-level security, policy, trigger, function, view, extension, partition, encryption và backup. Không sao chép quyền rộng hơn cần thiết. Xác minh service account của ứng dụng mới có đúng quyền và không còn phụ thuộc credential cũ.

## 11. Kiểm chứng trong khi dữ liệu vẫn thay đổi

Đây là một trong những nguồn gây kết luận sai phổ biến. Nếu nguồn và đích vẫn nhận write, chạy `COUNT(*)` ở hai thời điểm khác nhau có thể cho kết quả lệch dù replication hoạt động đúng.

Có ba cách tiếp cận thường gặp:

1. **Consistent snapshot:** chạy đối chiếu trên snapshot nhất quán của cả hai phía tại cùng mốc logic.
2. **Watermark-based comparison:** chốt một vị trí log/sequence và so sánh tất cả thay đổi đến mốc đó.
3. **Quiesce writes:** tạm dừng hoặc xếp hàng thao tác ghi, drain transaction đang mở, chờ replication catch up rồi so sánh trạng thái cuối.

Chọn cách theo yêu cầu downtime, khả năng database và RPO. Nếu không thể dừng write, cần có cách định danh các thay đổi sau snapshot để tránh so sánh hai tập dữ liệu khác nhau.

### 11.1. Tránh dùng timestamp làm watermark nếu không đủ tin cậy

`updated_at` có thể có độ phân giải thấp, clock skew, update không đổi timestamp hoặc transaction commit sau một record có timestamp sớm hơn. Nếu dùng timestamp, phải hiểu semantics và bảo đảm không bỏ sót thay đổi. Log sequence number, GTID, transaction sequence hoặc CDC offset thường phù hợp hơn khi hệ thống hỗ trợ.

### 11.2. Đối chiếu transaction đang mở

Trước khi chốt cutover, xác định transaction dài, batch job, worker đang xử lý và message đã nhận nhưng chưa commit. Drain hoặc xử lý theo quy trình để không có thao tác ghi hoàn tất ở nguồn sau khi đích đã được coi là đồng bộ.

## 12. Cổng quyết định trước khi chạy Contract

Contract không nên được kích hoạt chỉ vì một dashboard hiển thị “migration complete”. Cần một checklist có owner và bằng chứng cho từng điều kiện.

| Cổng | Điều kiện cần đạt | Bằng chứng |
| --- | --- | --- |
| Data completeness | Không thiếu/duplicate record ngoài sai lệch đã được chấp nhận | Count theo partition, anti-join, chunk report |
| Data correctness | Field, mapping, trạng thái và invariant nghiệp vụ đúng | Checksum, diff, aggregate và business reconciliation |
| Referential integrity | Không có orphan hoặc constraint violation | FK/unique/check validation report |
| Backfill | Mọi batch hoàn tất, retry/error đã xử lý | Checkpoint, batch metrics và exception list |
| CDC/replication | Đạt final watermark, không có apply error | Source/target watermark và CDC dashboard |
| Reader migration | Không còn ứng dụng/job đọc schema cũ | Code inventory, query telemetry, release matrix |
| Writer migration | Không còn writer ghi schema cũ hoặc dual-write đã kết thúc có kiểm soát | Runtime config, audit log và writer inventory |
| Rollback window | Đã hết hoặc có quyết định chính thức đóng rollback | Release owner approval và runbook status |
| Recovery | Backup/restore hoặc forward-fix đã được thử | Restore rehearsal, RPO/RTO evidence |
| Operations | Alert, dashboard, quyền và runbook mới hoạt động | Monitoring review và owner sign-off |

Một cổng chưa đạt hoặc chưa có dữ liệu phải giữ schema cũ. Nếu còn ngoại lệ được chấp nhận, ghi rõ phạm vi, tác động, owner, thời hạn và người có thẩm quyền chấp thuận.

## 13. Xác định không còn reader/writer cũ

Đây là điều kiện dễ bị bỏ sót nhất. Không đủ khi chỉ tìm kiếm trong repository của API chính.

Kiểm tra các nguồn:

- Deployment, StatefulSet, DaemonSet và worker riêng.
- CronJob trong cluster và scheduled job ngoài cluster.
- Serverless function, ETL, report, BI, export/import và data pipeline.
- Mobile/desktop client, SDK và partner integration.
- Admin tool, script vận hành, notebook và migration utility.
- Consumer queue, DLQ replay, event archive và job chạy lại dữ liệu lịch sử.
- Read replica, view, stored procedure và trigger.

Kết hợp static search với runtime telemetry. Search không thấy tham chiếu có thể bỏ sót query động; metric không thấy query trong một ngày có thể bỏ sót job chạy hàng tuần. Cần cửa sổ quan sát bao phủ chu kỳ hoạt động tối đa hoặc xác nhận bằng inventory/owner.

### 13.1. Dùng query telemetry có kiểm soát

Nếu database hỗ trợ query statistics hoặc audit, có thể tìm truy vấn tham chiếu cột/bảng cũ. Tuy nhiên, query text có thể bị chuẩn hóa, sampling hoặc không lưu đủ; dynamic SQL và stored procedure có thể che tên cột. Xác minh cách công cụ thu thập và thời gian lưu dữ liệu trước khi dựa vào kết quả.

### 13.2. Deprecation window

Đặt thời hạn hỗ trợ rõ cho client/consumer cũ. Nếu client mobile có thể tồn tại 30 ngày offline, không xóa API/schema mà client cần sau một tuần chỉ vì server rollout xong. Nếu queue có retention 14 ngày và DLQ có thể replay 30 ngày, consumer/schema cũ cần được hỗ trợ hoặc message phải được chuyển đổi trước khi contract.

## 14. Cutover và chốt dữ liệu cuối

Khi đã đạt các cổng trước Contract, nhóm vẫn cần một quy trình cutover có kiểm soát nếu nguồn/đích hoặc writer authority thay đổi.

Trình tự tham khảo:

1. Thông báo cửa sổ cutover, owner và điều kiện dừng.
2. Ngừng nhận write mới ở nguồn hoặc chuyển request sang hàng đợi tạm theo thiết kế.
3. Drain request, transaction, worker và batch đang chạy.
4. Ghi nhận final source watermark/position.
5. Chờ CDC/replication apply đến final watermark.
6. Chạy kiểm chứng cuối theo partition, khóa, invariant và constraint.
7. Xác nhận sequence/identity, quyền ghi và endpoint ứng dụng.
8. Fencing nguồn cũ để không thể tiếp tục ghi sau khi quyền đã chuyển.
9. Bật writer ở đích và chuyển traffic theo kế hoạch.
10. Theo dõi lỗi, latency, dữ liệu và queue sau cutover.

Không mở writer đích trước khi nguồn cũ đã được fencing nếu hệ thống yêu cầu một writer có thẩm quyền duy nhất. Nếu cả hai phía cùng nhận write, cần một thiết kế conflict resolution và reconciliation rõ ràng; không dựa vào thời gian timestamp để tự chọn record thắng.

## 15. Kế hoạch phục hồi khi kiểm chứng thất bại

Nếu phát hiện sai lệch trước Contract, thường có thể giữ schema cũ và sửa backfill/CDC. Cần phân loại nguyên nhân:

| Dấu hiệu | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Thiếu record ở đích | Batch chưa chạy, CDC filter, apply error | Xác định phạm vi, chạy lại idempotent, đối chiếu watermark |
| Record trùng | Retry không idempotent, key mapping sai | Dừng bước ghi, xác định bản chuẩn, xử lý duplicate theo nghiệp vụ |
| Field sai nhưng count đúng | Mapping, timezone, unit hoặc rounding sai | Sửa transform, backfill lại phạm vi bị ảnh hưởng và so sánh invariant |
| FK orphan | Thứ tự copy sai hoặc parent bị lọc | Chuyển parent trước, đối soát và validate constraint |
| CDC lag tăng | Tải nguồn/đích, apply chậm hoặc lỗi | Giảm backfill, xử lý lỗi, tăng capacity có kiểm soát |
| Sequence trùng | Sequence đích chưa đồng bộ | Dừng insert nếu cần, đồng bộ sequence an toàn và xác minh khóa |
| Reader cũ còn hoạt động | Inventory thiếu hoặc job theo lịch | Trì hoãn Contract, nâng cấp consumer và mở rộng cửa sổ quan sát |

Không sửa dữ liệu trực tiếp bằng câu `UPDATE` đại trà khi chưa có danh sách khóa, quy tắc nghiệp vụ, backup và phương án chạy lại. Tạo remediation script có phạm vi rõ, idempotent nếu có thể, review và log số record bị tác động.

### 15.1. Nếu sai lệch chỉ phát hiện sau Contract

Sau khi cột/bảng cũ đã bị xóa, rollback có thể cần restore từ backup, replay log hoặc forward-fix. Trước khi thao tác:

- Xác định dữ liệu nào đã mất hoặc bị diễn giải sai.
- Xác định thời điểm bắt đầu và số giao dịch bị ảnh hưởng.
- Giữ lại log, backup và bằng chứng để không ghi đè dữ liệu cần điều tra.
- Chọn phục hồi toàn bộ hay sửa theo phạm vi; tính RPO/RTO và side effect.
- Đối soát với hệ thống ngoài như payment provider, ledger, queue và object storage.

Không khôi phục snapshot cũ một cách máy móc nếu sẽ làm mất giao dịch hợp lệ sau snapshot. Với dữ liệu giao dịch, forward-fix hoặc reconciliation có thể an toàn hơn rollback toàn bộ database.

## 16. Ví dụ kiểm chứng trước khi xóa cột cũ

Giả sử bảng `orders` có `legacy_delivery_slot` và cột mới `delivery_window`. Ứng dụng đã backfill dữ liệu mới và chuyển reader sang cột mới. Trước khi xóa cột cũ, nhóm có thể thực hiện các bước:

### 16.1. Kiểm tra record chưa có dữ liệu mới

```sql
SELECT COUNT(*) AS missing_new_value
FROM orders
WHERE legacy_delivery_slot IS NOT NULL
  AND delivery_window IS NULL;
```

Kết quả cần được diễn giải theo quy tắc mapping. Có thể có record hợp lệ không cần `delivery_window`; cần xác định rõ ngoại lệ thay vì yêu cầu mọi row đều khác null.

### 16.2. Kiểm tra mapping hai chiều

```sql
SELECT COUNT(*) AS mismatched_rows
FROM orders
WHERE normalize_delivery_window(legacy_delivery_slot)
      IS DISTINCT FROM delivery_window;
```

`normalize_delivery_window` là hàm minh họa. Cần dùng cùng quy tắc chuyển đổi đã được review; nếu mapping không một-một, so sánh theo invariant thay vì so sánh chuỗi trực tiếp.

### 16.3. Kiểm tra query usage

Đối chiếu code search, query telemetry, report, job và integration để xác nhận không còn tham chiếu `legacy_delivery_slot`. Cửa sổ quan sát phải bao phủ lịch chạy dài nhất của các job liên quan.

### 16.4. Chạy Contract riêng

Chỉ sau khi các kiểm tra đạt, cửa sổ rollback đóng và owner phê duyệt, mới lên lịch migration xóa cột cũ. Sau migration, chạy smoke test, kiểm tra query plan, lỗi ứng dụng và xác nhận không còn lỗi `column does not exist`.

## 17. Bằng chứng và record quyết định Contract

Mỗi lần quyết định thu hẹp schema cần có record để reviewer và người vận hành sau này hiểu căn cứ.

| Trường | Nội dung cần lưu |
| --- | --- |
| Migration ID | Tên migration, release và commit/build |
| Scope | Database, schema, bảng, cột/constraint bị thu hẹp |
| Source of truth | Hệ thống và watermark cuối được xác nhận |
| Data validation | Count, anti-join, checksum, invariant và ngoại lệ |
| Backfill/CDC | Batch hoàn tất, final watermark, lỗi chưa xử lý |
| Compatibility | Reader/writer/client/job cũ đã được kiểm tra |
| Rollback | Cửa sổ đã đóng, RPO/RTO và recovery plan |
| Approval | Data owner, service owner, DBA/on-call và người phê duyệt |
| Execution | Thời gian, người chạy, migration result và log |
| Post-check | Smoke test, query errors, latency và data invariants |

Ví dụ record minh họa:

```yaml
migration_id: orders-delivery-window-contract
release: orders-api-v42
scope:
  database: orders-prod
  table: orders
  remove:
    - legacy_delivery_slot
validation:
  source_watermark: "LSN:0/7A120000"
  target_applied_watermark: "LSN:0/7A120000"
  missing_rows: 0
  mismatched_rows: 0
  orphan_rows: 0
  unresolved_cdc_errors: 0
compatibility:
  old_readers_remaining: 0
  old_writers_remaining: 0
  rollback_window_closed: true
decision: approved-for-contract
approvals:
  data_owner: orders-data-owner
  service_owner: orders-service-team
```

Các giá trị chỉ là ví dụ; watermark, tên owner và tiêu chí phải lấy từ môi trường thực tế. Không đưa credential, dữ liệu cá nhân hoặc payload nhạy cảm vào record. Nếu có ngoại lệ, ghi rõ phạm vi và lý do thay vì chỉ ghi `PASS`.

## 18. Bài thực hành: kiểm chứng trước khi xóa schema cũ

Một nền tảng thương mại điện tử chuyển dữ liệu từ cột `customer_name` sang `buyer_name` trong bảng `orders`. Ứng dụng N+1 đọc `buyer_name`, nhưng trong 14 ngày đầu vẫn dual-write cả hai cột để N có thể rollback. Backfill đã báo hoàn tất. Một số worker cũ chạy mỗi tuần và một báo cáo tài chính chạy vào ngày đầu tháng. Database dùng CDC sang hệ thống phân tích.

Dashboard hiện ghi:

| Chỉ báo | Kết quả |
| --- | --- |
| Tổng row nguồn và đích | Bằng nhau |
| Số row `buyer_name` null | 12 |
| Anti-join theo `order_id` | 0 thiếu, 0 dư |
| Chunk checksum | 99,98% chunk khớp |
| CDC lag | 3 giây |
| CDC apply error | 2 lỗi chưa xử lý |
| Query telemetry `customer_name` | Không có trong 48 giờ |
| Worker cũ | Chạy theo lịch hàng tuần |
| Report tài chính | Chạy ngày đầu tháng |

Hãy trả lời:

1. Có đủ điều kiện xóa `customer_name` chưa? Vì sao tổng row bằng nhau chưa đủ?
2. Cần phân loại 12 row `buyer_name` null như thế nào?
3. 0 anti-join và 99,98% checksum cho biết điều gì; cần xử lý chunk lệch ra sao?
4. Hai CDC apply error ảnh hưởng thế nào đến quyết định Contract?
5. Query telemetry không thấy cột cũ trong 48 giờ có đủ chứng minh không còn reader không?
6. Cần kiểm tra worker hàng tuần và report ngày đầu tháng thế nào?
7. Đặt lại cổng dữ liệu, compatibility, rollback và approval trước khi Contract.
8. Nếu sau Contract phát hiện report vẫn cần `customer_name`, phương án phục hồi nào cần cân nhắc?

### Hướng xử lý tham khảo

Chưa được xóa `customer_name`. Count bằng nhau chỉ chứng minh số lượng tổng, không chứng minh giá trị tương ứng. 12 row null cần phân loại theo quy tắc: giá trị cũ có null hợp lệ không, mapping có thể tạo null không, hay backfill bỏ sót. Các chunk checksum lệch cần được chia nhỏ, so sánh theo khóa và trường, tìm nguyên nhân canonicalization hoặc dữ liệu thực sự khác; không được bỏ qua 0,02% chỉ vì tỷ lệ nhỏ.

Hai CDC apply error phải được điều tra và giải quyết hoặc có đánh giá tác động được phê duyệt. CDC lag 3 giây không chứng minh không có lỗi apply. Query telemetry 48 giờ chưa bao phủ worker chạy hàng tuần và report ngày đầu tháng. Cần inventory owner, kiểm tra code/config và chờ qua chu kỳ chạy phù hợp; có thể chủ động chạy thử report trên schema mới.

Trước Contract, yêu cầu mọi row hợp lệ được mapping, chunk lệch được giải thích, CDC không còn lỗi, worker/report đã chuyển hoặc hết thời gian hỗ trợ, rollback window đã đóng và owner dữ liệu/service phê duyệt. Nếu sau Contract phát hiện report cũ còn phụ thuộc, đánh giá restore/forward-fix và khôi phục logic cần thiết; không chỉ tạo lại cột rỗng vì có thể không còn giá trị lịch sử để phục hồi.

## 19. Checklist trước khi thu hẹp schema

### Dữ liệu

- [ ] Đã xác định nguồn chuẩn, snapshot/watermark và phạm vi bảng/partition.
- [ ] Count theo partition/tenant/trạng thái đã được đối chiếu.
- [ ] Anti-join không còn thiếu/dư record ngoài ngoại lệ đã duyệt.
- [ ] Checksum/diff theo chunk đã khớp hoặc mọi khác biệt được giải thích.
- [ ] Null/default, duplicate, orphan và miền giá trị đã được kiểm tra.
- [ ] Invariant nghiệp vụ và tổng hợp tài chính đã đạt.
- [ ] Mapping kiểu dữ liệu, timezone, precision và semantics đã được xác minh.

### Backfill và đồng bộ

- [ ] Mọi batch đã hoàn tất; retry/error và checkpoint được lưu.
- [ ] Backfill chạy lại an toàn và không ghi đè dữ liệu mới hơn.
- [ ] Dual-write mismatch đã được reconciliation.
- [ ] CDC/replication đã bắt kịp final watermark; không còn apply error chưa xử lý.
- [ ] Sequence/identity, index, constraint, trigger, view và quyền đã được kiểm tra.

### Compatibility và rollback

- [ ] Không còn reader/writer cũ, worker, CronJob, report hoặc integration phụ thuộc.
- [ ] Cửa sổ client cũ, queue retention và lịch batch đã được tính đến.
- [ ] N không còn là phương án rollback hoặc đã chứng minh chạy được trên trạng thái mới.
- [ ] Backup/restore hoặc forward-fix/reconciliation đã được diễn tập.
- [ ] RPO/RTO, owner và người phê duyệt đã được xác nhận.

### Contract và hậu kiểm

- [ ] Có record quyết định Contract và bằng chứng cho từng cổng.
- [ ] Migration Contract được chạy riêng, có thời điểm và người chịu trách nhiệm.
- [ ] Sau Contract đã chạy smoke test và kiểm tra lỗi query/schema.
- [ ] Dashboard, alert và tài liệu đã cập nhật; không còn tham chiếu cấu trúc cũ.
- [ ] Có kế hoạch theo dõi sau migration và xử lý sai lệch phát hiện muộn.

## 20. Nguyên tắc vận hành cần nhớ

Thu hẹp schema là bước cuối của một migration, không phải dấu hiệu migration đã hoàn tất chỉ vì backfill báo xong. Trước khi xóa cấu trúc cũ, hãy chứng minh dữ liệu đầy đủ và đúng bằng nhiều phép kiểm tra: count theo phạm vi, anti-join, checksum, constraint và invariant nghiệp vụ. Khi dữ liệu còn thay đổi, dùng snapshot hoặc watermark nhất quán để tránh so sánh sai thời điểm.

Tiếp đó, xác minh không còn reader/writer cũ, kể cả worker theo lịch, report, client offline và message có thể replay. Đóng cửa sổ rollback có chủ đích, chuẩn bị recovery và ghi lại bằng chứng cùng người phê duyệt. Chỉ khi tất cả cổng đạt mới chạy Contract; sau đó tiếp tục quan sát để phát hiện phụ thuộc cũ hoặc sai lệch xuất hiện muộn.
