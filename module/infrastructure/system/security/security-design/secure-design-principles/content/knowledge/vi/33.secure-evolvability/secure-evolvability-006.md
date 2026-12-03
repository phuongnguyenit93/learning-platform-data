# Migration schema có kiểm soát: Tiến hóa dữ liệu mà không phá vỡ ranh giới bảo mật

## 1. Vì sao thay đổi schema là một quyết định kiến trúc bảo mật?

Một hệ thống quản lý hóa đơn ban đầu chỉ phục vụ một tổ chức. Sau khi mở rộng thành SaaS đa tenant, đội phát triển thêm cột tenant_id vào bảng hóa đơn. Migration chạy thành công, ứng dụng khởi động bình thường và bộ kiểm thử CRUD đều qua. Tuy nhiên, một số bản ghi cũ không có tenant_id; một API truy vấn không lọc theo tenant đã vô tình trả hóa đơn của tổ chức khác. Đây là sự cố rò rỉ dữ liệu do **quá trình tiến hóa schema thiếu kiểm soát ranh giới tin cậy**, mặc dù lệnh thay đổi cấu trúc database về mặt cú pháp là hợp lệ.

**Migration schema có kiểm soát** là cách thay đổi cấu trúc, ràng buộc, quan hệ và ý nghĩa dữ liệu theo một chuỗi bước có thể quan sát, kiểm chứng và phục hồi. Quá trình phải tính cả ứng dụng đang chạy phiên bản cũ/mới, dữ liệu lịch sử, dịch vụ phụ thuộc, công cụ phân tích, backup và chính sách truy cập. Mục tiêu là bảo đảm hệ thống tiếp tục vận hành **và** giữ được các bất biến bảo mật trước, trong và sau migration.

Trong module **Secure Design Principles**, chủ đề này gắn trực tiếp với:

- **Đặc quyền tối thiểu:** tài khoản migration có quyền cần thiết, trong phạm vi và thời gian cần thiết.
- **Mặc định an toàn:** dữ liệu chưa được phân loại hoặc chuyển đổi đầy đủ không được tự động xem là hợp lệ hay công khai.
- **Phòng vệ chiều sâu:** kiểm soát ở API, dịch vụ, database, công cụ deploy và giám sát.
- **Xử lý lỗi theo hướng bảo vệ:** khi một bước migration thất bại, không mở rộng quyền hoặc âm thầm bỏ qua ràng buộc.
- **Ranh giới tin cậy:** nhận diện đường đi của dữ liệu giữa tenant, hệ thống và các phiên bản hợp đồng.
- **Giảm bề mặt tấn công:** loại bỏ các cột, endpoint, compatibility path và quyền tạm thời khi giai đoạn chuyển tiếp kết thúc.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt migration database, migration dữ liệu và tiến hóa API/event schema.
2. Xác định bất biến bảo mật, phạm vi phụ thuộc và rủi ro tương thích ngược.
3. Thiết kế chiến lược **expand → migrate → contract** cho hệ thống đang phục vụ lưu lượng.
4. Lập kế hoạch backfill, bảo vệ dữ liệu lịch sử, validation, rollout và rollback.
5. Xây dựng các điểm kiểm soát trong CI/CD, IAM, audit và vận hành cho migration.
6. Nhận diện trường hợp cần dừng triển khai, sửa tiến hoặc khôi phục từ bản sao đã được kiểm chứng.

## 2. “Schema” bao gồm những gì?

Schema không chỉ là tập lệnh CREATE TABLE hay ALTER TABLE. Nó là **hợp đồng về cấu trúc và ý nghĩa dữ liệu** mà các thành phần của hệ thống dựa vào.

| Phạm vi | Ví dụ thay đổi | Rủi ro quan trọng |
| --- | --- | --- |
| Database vật lý | Thêm/xóa cột, index, foreign key, constraint, partition | Lock, downtime, mất dữ liệu, thay đổi quyền truy cập |
| Mô hình dữ liệu | Chuyển giá trị sang bảng mới, tách tenant, chuẩn hóa định danh | Mapping sai, rò rỉ chéo tenant, tính toàn vẹn lịch sử |
| API request/response | Đổi tên field, đổi kiểu, thay required/optional | Client cũ hiểu sai hoặc bỏ qua kiểm soát |
| Event/message | Đổi cấu trúc payload, version, khóa partition hoặc semantics | Consumer cũ lỗi, replay làm dữ liệu bị ghi đè |
| Cấu hình/chính sách | Thêm role, enum trạng thái, policy version | Cấp quyền rộng, default sai, bỏ qua kiểm soát |
| Search/analytics | Rebuild index, tạo materialized view, đổi schema warehouse | Dữ liệu nhạy cảm xuất sang miền quyền khác |
| Mã hóa/định danh | Đổi định dạng ciphertext, key ID hoặc subject ID | Không giải mã được lịch sử, thay đổi ranh giới privacy |

**Schema migration** thay đổi hợp đồng. **Data migration** chuyển dữ liệu thực tế để phù hợp hợp đồng. Chúng thường phối hợp nhưng không đồng nhất: thêm một cột là thay đổi schema; điền giá trị cho hàng triệu bản ghi là data migration; xác nhận rằng mọi bản ghi đều thuộc đúng tenant là kiểm tra **ngữ nghĩa và bảo mật**.

### Bốn tiêu chí thành công

1. **Tương thích:** các phiên bản ứng dụng còn hoạt động đọc/ghi dữ liệu đúng.
2. **Toàn vẹn:** dữ liệu không bị mất, nhân đôi, tráo quan hệ hoặc diễn giải sai.
3. **Bảo mật:** chính sách authorization, mã hóa, retention và cách ly tenant vẫn được thực thi.
4. **Khả năng phục hồi:** có phương án dừng, sửa tiến, rollback ứng dụng hoặc khôi phục dữ liệu theo giới hạn thực tế.

“Migration chạy exit code 0” chỉ chứng minh một bước kỹ thuật kết thúc, chưa chứng minh bốn tiêu chí trên.

## 3. Xác định bất biến bảo mật trước khi viết migration

**Bất biến (invariant)** là điều kiện phải luôn đúng, kể cả khi hệ thống đồng thời tồn tại hai schema hoặc hai phiên bản ứng dụng. Đây là nền tảng cho thiết kế, kiểm thử và điều kiện dừng.

Ví dụ với nền tảng hóa đơn đa tenant:

- Mỗi hóa đơn chỉ thuộc một tenant hợp lệ.
- Chủ thể không có quyền không thể đọc hoặc cập nhật hóa đơn của tenant khác.
- tenant_id không được nhận từ tham số client rồi tin ngay; phải được ràng buộc với tài khoản và danh tính được xác thực.
- Hóa đơn cũ chưa xác định được tenant **không được trả vào luồng truy vấn thông thường**.
- Kết quả di chuyển không làm thay đổi số tiền, đơn vị tiền, trạng thái thanh toán, chủ sở hữu hoặc thời điểm lập hóa đơn.
- Dữ liệu đã xóa hoặc hết hạn retention không được tái tạo chỉ vì có backfill/replay.
- Khóa mã hóa, AAD và định danh dùng để giải mã vẫn còn tương thích với dữ liệu lịch sử.

Một số bất biến cần có **chế độ áp dụng tạm thời** trong migration. Ví dụ lúc mới thêm cột, dữ liệu cũ có thể chưa có tenant_id. Khi đó thiết kế phải cho biết rõ “bản ghi chưa phân loại chỉ được xử lý bởi backfill có quyền; API thông thường phải từ chối”, sau đó chuyển sang điều kiện “mọi bản ghi đều có tenant_id hợp lệ”.

### Mẫu bảng bất biến và bằng chứng

| Bất biến | Kiểm soát khi triển khai | Cách xác minh |
| --- | --- | --- |
| Không truy cập chéo tenant | Authorization theo tenant tại API và DB policy nếu phù hợp | Thử principal A đọc/ghi bản ghi của tenant B |
| Không ghi nhầm quan hệ | Mapping dựa trên nguồn tin cậy, FK/constraint | Đối soát join và số bản ghi sai lệch bằng 0 |
| Không mất giao dịch | Backfill idempotent, xử lý đồng thời có kiểm soát | So sánh count, aggregate, checksum theo lô |
| Không ghi thêm PII vào log | Masking, telemetry theo ID không nhạy cảm | Kiểm tra log khi lỗi/retry |
| Không lạm quyền DDL | IAM theo môi trường, phê duyệt, credential có hạn | Audit phiên thay schema |
| Không làm sống lại dữ liệu đã xóa | Deletion marker/journal và quy trình replay | Kiểm thử restore, rebuild, event replay |

Không nên chỉ viết “giữ nguyên bảo mật” trong change request; cần chuyển điều đó thành **điều kiện kiểm tra cụ thể**.

## 4. Threat modeling cho migration

Migration tạo một thời kỳ nhạy cảm: schema chưa đồng nhất, tài khoản deploy có quyền cao, job đụng vào dữ liệu khối lượng lớn, lỗi thường được xử lý thủ công.

### Tài sản cần bảo vệ

- Dữ liệu production và bản lịch sử; đặc biệt PII, payment, token và bí mật.
- Quan hệ định danh giữa account, tenant, resource và policy.
- Danh sách phiên bản schema, migration ledger, mã deploy và cấu hình feature flag.
- Khóa mã hóa, metadata, quy tắc retention và trạng thái xóa.
- Chứng cứ migration: audit, approval, log thực thi và kết quả validation.

### Tác nhân và đường tấn công

| Nguồn nguy cơ | Kịch bản | Ảnh hưởng |
| --- | --- | --- |
| Lập trình viên thao tác nhầm | Chạy migration production trên database staging/nhầm tenant | Dữ liệu sai, downtime hoặc mất dữ liệu |
| Tài khoản CI/CD bị chiếm | Sửa migration để đọc xuất dữ liệu hoặc xóa constraint | Lộ dữ liệu diện rộng, bỏ hàng rào bảo vệ |
| Mã ứng dụng phiên bản cũ | Ghi theo semantics cũ sau khi schema mới đã áp dụng | Mất hoặc ghi đè dữ liệu |
| Backfill thiếu kiểm tra | Lấy tenant từ email hay trường không đáng tin | Truy cập chéo tenant |
| Dịch vụ phụ thuộc | Consumer cũ diễn giải field mới theo nghĩa khác | Sai authorization hoặc workflow |
| Replay/restore | Đưa record cũ, bị xóa hoặc phiên bản schema cũ trở lại | Data resurrection, sai trạng thái |
| Job retry | Thực hiện lại phép biến đổi không idempotent | Nhân đôi giao dịch, tăng số dư hoặc sai quan hệ |
| Thao tác khẩn cấp | Tắt audit hoặc bỏ constraint để “đi tiếp” | Mất kiểm soát và khó điều tra |

### Các ranh giới tin cậy cần vẽ

1. Người phê duyệt và công cụ phát hành → tài khoản có quyền migration.
2. Ứng dụng cũ/mới → database đang dùng schema chuyển tiếp.
3. Production → staging, backup, snapshot và môi trường kiểm tra.
4. Nguồn dữ liệu lịch sử → job backfill → bảng đích.
5. Event producer → broker/schema registry → consumer.
6. Tenant A/B → shared database, cache, search và analytics.
7. Dữ liệu đã xóa → kho sao lưu/replay → pipeline rebuild.

**Nguyên tắc:** mỗi biên giới phải có kiểm tra danh tính, quyền, tính toàn vẹn và semantics phù hợp. Đừng mặc định rằng dữ liệu “đi từ trong hệ thống” nên đáng tin.

## 5. Phân loại thay đổi theo mức tương thích và hậu quả

### Tương thích về kỹ thuật chưa chắc tương thích về bảo mật

Thêm một trường optional có thể không làm client cũ crash nhưng vẫn có thể làm lộ PII nếu serializer trả toàn bộ object cho người dùng. Ngược lại, thêm một ràng buộc NOT NULL có lợi cho tính toàn vẹn nhưng dễ phá vỡ ứng dụng cũ chưa ghi trường mới.

| Loại thay đổi | Khả năng tương thích | Kiểm soát cần xem xét |
| --- | --- | --- |
| Thêm cột nullable | Thường tương đối dễ nếu client bỏ qua field mới | Default không lộ dữ liệu; không dùng NULL như “public” |
| Thêm index | Không đổi hợp đồng dữ liệu | Lock, CPU, I/O, ảnh hưởng transaction và hiệu năng |
| Thêm constraint | Có thể chặn dữ liệu cũ hoặc write path cũ | Audit dữ liệu trước, validate theo giai đoạn |
| Đổi kiểu int → bigint | Thường cần xem cả ứng dụng, serialization | Overflow, cast, thay đổi ordering/semantics |
| Đổi tên cột | Phá caller tham chiếu tên cũ | Dùng expand/compatibility rồi contract |
| Xóa cột | Mất dữ liệu, có thể phá client cũ | Inventory dependency, retention, backup, lịch xóa |
| Tách bảng hoặc khóa tenant | Ảnh hưởng joins và authorization | Mapping có nguồn tin cậy, tránh cross-tenant |
| Đổi enum/trạng thái | Consumer cũ không biết giá trị mới | Định nghĩa unknown/deny và version compatibility |
| Đổi API/event field | Tùy consumer và compatibility policy | Version rõ, kiểm tra semantics và phạm vi dữ liệu |
| Đổi định dạng mã hóa | Có thể không đọc được dữ liệu lịch sử | Key version, AAD, thuật toán, kế hoạch re-encrypt |

### Hai trục cần đánh giá riêng

- **Độ tương thích:** có phá request, query, event hoặc binary cũ không?
- **Mức độ rủi ro:** có liên quan quyền, định danh, dữ liệu nhạy cảm, mất dữ liệu hoặc thao tác khó phục hồi không?

Thêm một cột tenant_id nullable thường là thay đổi cú pháp đơn giản nhưng rủi ro bảo mật **cao**. Chỉ xếp hạng rủi ro theo kích thước DDL sẽ bỏ qua điều quan trọng nhất.

## 6. Khảo sát phụ thuộc trước khi thay đổi

Trước khi viết ALTER TABLE, cần xác định ai đang đọc/ghi schema và phiên bản nào còn sống:

- Backend API, batch jobs, workers và cron jobs.
- Dịch vụ mobile/desktop cũ không thể cập nhật đồng loạt.
- ETL, dashboard, reporting, search index và materialized views.
- Event consumers, topic replay, CDC và data lake.
- Stored procedures, triggers, DB views, RLS policies và ORM mappings.
- Backup/restore scripts, replication, DR và công cụ audit.
- Tài khoản vận hành, query thủ công và tích hợp đối tác.

### Mẫu dependency matrix

| Consumer | Đọc | Ghi | Phiên bản còn hoạt động | Tiêu chí chuyển đổi |
| --- | --- | --- | --- | --- |
| Billing API | invoices, accounts | invoices | v1 và v2 | Mọi request xác định tenant từ phiên |
| Export worker | invoices | File CSV | v1 | Không xuất bản ghi chưa có tenant |
| Search indexer | CDC invoices | Search | v1 và v2 | Mapping tenant đúng, rebuild hoàn tất |
| Warehouse ETL | Snapshot + events | Warehouse | v1 | Không bỏ sót deletion/retention |
| Mobile client | Hóa đơn qua API | Không ghi DB trực tiếp | Các bản cũ | API giữ hợp đồng tương thích hoặc có version |
| DR restore | Snapshot + migration ledger | DB khôi phục | Theo checkpoint | Restore + replay migration + security validation |

Một migration chỉ an toàn khi **toàn bộ consumer liên quan** được xác nhận đã chuyển hoặc vẫn tương thích theo hợp đồng đã thử nghiệm. Những công việc ít chạy như báo cáo cuối tháng và hệ thống DR thường là nguồn phá vỡ muộn.

## 7. Mẫu chuẩn: Expand → Migrate → Contract

Đối với hệ thống luôn hoạt động, cách phổ biến là **mở rộng schema tương thích**, chuyển dữ liệu và traffic theo từng đợt, xác minh, cuối cùng mới loại bỏ cấu trúc cũ.

~~~mermaid
flowchart LR
    A["Schema cũ đang phục vụ"] --> B["EXPAND: thêm cấu trúc tương thích"]
    B --> C["WRITE/READ PATH: áp dụng ứng dụng mới có kiểm soát"]
    C --> D["MIGRATE: backfill dữ liệu theo lô"]
    D --> E["VALIDATE: kiểm tra toàn vẹn và bảo mật"]
    E --> F["SWITCH: đọc/ghi theo hợp đồng mới"]
    F --> G["CONTRACT: siết constraint, bỏ đường cũ"]
    G --> H["Theo dõi và đóng migration"]
    E -->|"Không đạt"| I["Dừng / sửa / phục hồi theo kế hoạch"]
    I --> D
~~~

### Giai đoạn 1 — Expand

- Thêm cột/bảng/field mới mà phiên bản ứng dụng cũ vẫn chạy được.
- Tạo index và cấu trúc phụ trợ theo cơ chế ít gây lock của nền tảng.
- Chuẩn bị metadata, kiểm soát quyền, compatibility code và telemetry.
- Không gán default rộng quyền cho dữ liệu chưa có thông tin đầy đủ.
- Không xóa trường cũ hoặc áp constraint phá dữ liệu lịch sử quá sớm.

### Giai đoạn 2 — Migrate

- Cập nhật luồng ghi để tạo dữ liệu mới theo hợp đồng mới.
- Backfill dữ liệu cũ bằng mapping có thể chứng minh, theo lô nhỏ và idempotent.
- Xử lý đồng thời với traffic hiện tại, trạng thái chuyển tiếp và các trường hợp xung đột.
- Theo dõi dữ liệu chưa phân loại, bản ghi lỗi và mối quan hệ nhạy cảm.
- Đối soát các bất biến và chạy thử đọc theo schema mới trong phạm vi an toàn.

### Giai đoạn 3 — Contract

- Chỉ chuyển toàn bộ đọc/ghi sau khi có bằng chứng chất lượng dữ liệu và compatibility.
- Siết NOT NULL, FK, unique, check, policy theo thứ tự phù hợp với engine.
- Xóa nhánh đọc trường cũ, code dual-write, endpoint compatibility và quyền migration khi đã hết dùng.
- Sau thời gian quan sát xác định, loại bỏ cột/bảng/field cũ theo chính sách retention và backup.
- Kiểm tra lại toàn bộ diện tấn công để chắc không còn đường truy cập schema cũ.

**Expand–migrate–contract không bảo đảm zero downtime tự động.** Khóa DDL, bảng lớn, deployment topology, phiên bản database và cách driver xử lý metadata có thể gây gián đoạn. Cần đo và thử chính xác trên nền tảng đang dùng.

## 8. Chiến lược tương thích khi ứng dụng cũ và mới cùng chạy

Một deployment rolling, canary hay blue-green có thể tồn tại các tổ hợp phiên bản:

| Ứng dụng | Schema | Yêu cầu |
| --- | --- | --- |
| Cũ | Cũ | Baseline còn hoạt động trước migration |
| Cũ | Mở rộng | Không lỗi query/write; không thấy dữ liệu trái phép |
| Mới | Mở rộng | Hoạt động, ghi đúng field mới và giữ invariant |
| Mới | Đã contract | Hợp đồng mới hoạt động sau khi hết phụ thuộc cũ |
| Cũ | Đã contract | Thường không an toàn; phải bị ngăn bằng rollout gate |

Tránh lệnh xóa cột ngay sau khi deploy ứng dụng mới bởi một phần traffic có thể vẫn đi đến pod cũ hoặc job cũ chưa được nâng cấp. Tương tự, API client trên thiết bị người dùng có vòng đời khác server, nên có thể cần versioning hoặc translation layer lâu hơn.

### Read path và write path phải có quy tắc rõ

- **Read old + new:** trong chuyển tiếp, ứng dụng có thể ưu tiên trường mới nếu hợp lệ; fallback sang trường cũ chỉ trong phạm vi được cho phép.
- **Write new:** sau khi deploy, mọi bản ghi mới phải có cấu trúc mới; nếu cần dual-write, cần xử lý atomicity và source of truth.
- **Dual-write tạm thời:** dễ lệch nếu hai hệ thống hoặc hai cột được ghi bằng transaction khác nhau. Phải có reconciliation và kế hoạch kết thúc.
- **Feature flag:** tách thời điểm deploy code, chạy backfill và bật tính năng; không dùng flag để vô hiệu hóa authorization.
- **Unknown state:** với trạng thái quyền chưa được phân loại, **deny/đưa vào xử lý có kiểm soát** thay vì suy diễn quyền mặc định.

### Compatibility contract minh họa

~~~yaml
schema_version: 2
minimum_writer_version: 2
reads:
  prefer: tenant_id
  legacy_fallback: authorized_backfill_only
writes:
  tenant_id: required_for_new_records
security:
  unknown_tenant: deny
  cross_tenant_query: forbidden
retirement:
  requires_no_legacy_readers: true
  requires_validation_pass: true
~~~

Đoạn YAML này minh họa **hợp đồng triển khai**, không phải cú pháp của một framework cụ thể. Các điều kiện phải được diễn dịch thành kiểm tra ở runtime, test và pipeline; lưu văn bản YAML mà không thực thi không có giá trị bảo vệ.

## 9. Ví dụ xuyên suốt: thêm tenant_id cho hóa đơn

**Bối cảnh giả định:** database PostgreSQL có bảng accounts (id, tenant_id) và invoices (id, account_id, amount_minor, currency_code). Mỗi invoice thuộc một account và account thuộc đúng một tenant. Hệ thống chuyển từ mô hình một tenant sang nhiều tenant, nên invoices cần tenant_id riêng để lọc và đánh giá quyền.

### Bất biến mục tiêu

1. invoice.tenant_id phải bằng tenant_id của account gốc theo nguồn dữ liệu tin cậy.
2. Tất cả invoice được tạo mới đều có tenant_id hợp lệ.
3. Các bản ghi lịch sử chưa mapping được bị hạn chế truy cập, không hiện ở truy vấn khách hàng.
4. Không có query từ tenant A đọc hoặc sửa hóa đơn của tenant B.
5. amount_minor và currency_code không bị thay đổi trong migration.

### Bước A — Expand schema

~~~sql
-- Minh họa PostgreSQL. Chạy trong môi trường được kiểm soát,
-- dùng quyền và timeout phù hợp; không sao chép thẳng vào production.
ALTER TABLE invoices ADD COLUMN tenant_id uuid;

-- CREATE INDEX CONCURRENTLY phải chạy ngoài transaction block
-- trong PostgreSQL và vẫn tiêu tốn tài nguyên/khả năng chờ.
CREATE INDEX CONCURRENTLY invoices_tenant_id_id_idx
    ON invoices (tenant_id, id);
~~~

Ở thời điểm này, cột mới có thể NULL cho bản ghi cũ. **Không triển khai API đọc đơn thuần bằng điều kiện tenant_id IS NULL OR tenant_id = :tenant**, bởi điều kiện đó cho phép mọi tenant nhìn thấy bản ghi chưa được phân loại. API bình thường phải yêu cầu tenant_id khớp với danh tính/ủy quyền đáng tin.

### Bước B — Đưa write path mới vào vận hành

Ứng dụng lấy tenant_id từ account đã được xác thực và liên kết có kiểm chứng, không chấp nhận tenant_id tự ý từ request body. Thao tác tạo hóa đơn dùng transaction phù hợp để lấy account và tạo invoice nhất quán. Trong thời gian chuyển tiếp, nếu không xác định được tenant thì **từ chối ghi mới hoặc chuyển sang hàng đợi xử lý được bảo vệ**, tùy chính sách; không lấp bằng tenant mặc định.

Pseudocode minh họa:

~~~typescript
async function createInvoice(actor: Principal, input: CreateInvoiceInput) {
  const account = await accounts.getAuthorizedFor(actor, input.accountId);
  if (!account?.tenantId) throw new SafeAuthorizationError();

  return database.transaction(async (tx) => {
    // Transaction thực tế phải kiểm tra quan hệ và chính sách tại lúc ghi
    // để tránh TOCTOU nếu account hoặc quyền có thể thay đổi.
    await tx.requireAccountTenantMatch(account.id, account.tenantId);
    return tx.insertInvoice({
      accountId: account.id,
      tenantId: account.tenantId,
      amountMinor: input.amountMinor,
      currencyCode: input.currencyCode
    });
  });
}
~~~

Đây là pseudocode cho hợp đồng bảo mật, không phải hàm production hoàn chỉnh. Cần xác thực số tiền, currency, idempotency, policy, transaction, audit và các trường hợp race theo nền tảng thực tế.

### Bước C — Backfill theo nguồn tin cậy

Không suy tenant từ domain email, tên khách hàng hoặc header không xác thực. Giả sử account.tenant_id là quan hệ chuẩn đã được xác nhận, backfill từ bảng accounts trong lô nhỏ. Một mẫu PostgreSQL:

~~~sql
-- Gọi lặp với transaction ngắn theo batch, theo dõi số hàng đã xử lý.
WITH batch AS (
  SELECT i.id, a.tenant_id
  FROM invoices AS i
  JOIN accounts AS a ON a.id = i.account_id
  WHERE i.tenant_id IS NULL AND a.tenant_id IS NOT NULL
  ORDER BY i.id
  LIMIT 1000
  FOR UPDATE OF i SKIP LOCKED
)
UPDATE invoices AS i
SET tenant_id = batch.tenant_id
FROM batch
WHERE i.id = batch.id
  AND i.tenant_id IS NULL;
~~~

Hàng không join được hoặc có quan hệ mâu thuẫn phải nằm trong **danh sách ngoại lệ được kiểm soát**. Không gán chúng vào một tenant chung chỉ để giảm số NULL. Công việc phải idempotent, không ghi đè các giá trị đã được xác minh từ luồng write mới và có checkpoint/log đếm tổng hợp, tránh ghi thông tin khách hàng trong log.

### Bước D — Kiểm tra trước khi siết constraint

~~~sql
-- Kiểm tra dữ liệu chưa được gán tenant.
SELECT COUNT(*) AS missing_tenant
FROM invoices
WHERE tenant_id IS NULL;

-- Kiểm tra quan hệ tenant không khớp nguồn chuẩn.
SELECT COUNT(*) AS tenant_mismatch
FROM invoices AS i
JOIN accounts AS a ON a.id = i.account_id
WHERE i.tenant_id IS DISTINCT FROM a.tenant_id;

-- Kiểm tra invoice không tìm được account.
SELECT COUNT(*) AS missing_account
FROM invoices AS i
LEFT JOIN accounts AS a ON a.id = i.account_id
WHERE a.id IS NULL;
~~~

Các truy vấn đếm không chứng minh được tính toàn vẹn tuyệt đối. Cần thêm kiểm tra giao dịch trong quá trình backfill, so sánh aggregate tiền theo nhóm trước/sau, kiểm thử tenant A/B, kiểm tra authorization API, index và hiệu năng. Dữ liệu không thể gắn tenant hợp lệ cần có chủ sở hữu nghiệp vụ giải quyết.

### Bước E — Siết bất biến ở database

Sau khi xác nhận đã cập nhật toàn bộ writer, backfill và kiểm tra quyền, có thể tăng bảo vệ bằng constraints. Ví dụ PostgreSQL:

~~~sql
-- Điều kiện tiên quyết: accounts(id, tenant_id) có unique key hợp lệ.
-- Cần tạo khóa/unique index riêng theo cơ chế ít lock phù hợp.
ALTER TABLE invoices
  ADD CONSTRAINT invoices_account_tenant_fk
  FOREIGN KEY (account_id, tenant_id)
  REFERENCES accounts (id, tenant_id)
  NOT VALID;

-- Chỉ thực hiện khi dữ liệu cũ đã được sửa và ghi mới phù hợp.
ALTER TABLE invoices
  VALIDATE CONSTRAINT invoices_account_tenant_fk;

ALTER TABLE invoices
  ADD CONSTRAINT invoices_tenant_present_chk
  CHECK (tenant_id IS NOT NULL)
  NOT VALID;

ALTER TABLE invoices
  VALIDATE CONSTRAINT invoices_tenant_present_chk;

-- Xem xét bước SET NOT NULL riêng sau khi đo locking với engine/version.
ALTER TABLE invoices
  ALTER COLUMN tenant_id SET NOT NULL;
~~~

**Quan trọng:** FOREIGN KEY ghép hai cột cần một unique/primary key tương thích trên bảng accounts; script trên **không tự tạo** điều kiện đó. Constraint NOT VALID vẫn kiểm tra các row mới được insert/update theo quy tắc PostgreSQL, nên không thêm quá sớm khi write path cũ còn hoạt động. Các lệnh DDL có locking và khả năng chờ; triển khai thực tế phải tách migration có đo đạc, lock_timeout và quan sát long-running transaction.

### Bước F — Contract

Khi phiên bản cũ đã được loại bỏ và mọi đường đọc/ghi mới hoạt động:

- Xóa fallback đọc dữ liệu chưa xác định tenant.
- Bỏ code backfill tạm và quyền sửa tenant_id ngoài luồng nghiệp vụ được phép.
- Cập nhật search, warehouse, export và các consumer liên quan.
- Bổ sung hoặc kiểm tra RLS nếu kiến trúc sử dụng, bảo đảm policy hoạt động theo đúng principal và transaction context.
- Xóa flag tạm, compatibility endpoint, migration credential và dữ liệu trung gian đã hết retention.

Không xóa trường/đường cũ khi chưa chứng minh không còn client hoặc job nào phụ thuộc.

## 10. RLS và authorization trong quá trình đổi schema

Với database đa tenant, Row-Level Security (RLS) có thể cung cấp thêm phòng vệ, nhưng cần hiểu giới hạn:

- Application role và các view/procedure phải được xét về quyền thực thi.
- Một số role như superuser, chủ sở hữu bảng hoặc role có BYPASSRLS có thể vượt RLS theo đặc điểm PostgreSQL; cần cấu hình và thử nghiệm quyền tương ứng.
- Nếu ứng dụng đặt tenant context trên connection pool, phải tránh rò context giữa request; thiết kế transaction-scoped context và reset đúng.
- Kiểm tra quyền ở API/service vẫn cần thiết, đặc biệt đối với thao tác business logic phức tạp.
- Bản ghi tenant_id NULL hoặc mapping không rõ phải bị chặn theo chính sách, không được xem là “global”.
- Cần kiểm tra query join, export, background worker và stored procedure riêng.

Không nên triển khai migration rồi **tạm tắt RLS cho toàn bộ ứng dụng** để xử lý nhanh dữ liệu lịch sử. Nếu backfill phải có quyền đặc biệt, dùng principal và môi trường có kiểm soát, phạm vi hữu hạn, audit và giới hạn thời gian.

## 11. Quy tắc xử lý dữ liệu trong backfill an toàn

Backfill có thể quét hàng triệu bản ghi và dễ tạo tác dụng phụ dù không thay schema nữa.

### 11.1. Idempotency và checkpoint

Một job có thể chạy lại sau crash, timeout hoặc failover. Mỗi bước cần điều kiện xác định được dữ liệu **chưa xử lý**, hoặc phép biến đổi lặp lại cho cùng kết quả. Ghi checkpoint sau khi công việc đã commit, không trước. Tránh cập nhật tài khoản hai lần nếu phép biến đổi có tính cộng dồn.

### 11.2. Chia lô và giới hạn tải

Chọn batch size, nhịp nghỉ, mức song song, lock_timeout và ngưỡng tải dựa trên đo đạc thực tế. Dùng primary key/index ổn định để phân trang, tránh OFFSET lớn. Theo dõi replication lag, CPU, I/O, thời gian khóa, lỗi deadlock và latency API. Có cơ chế tạm dừng không làm hỏng dữ liệu.

### 11.3. Giữ nguyên semantics

- So sánh count theo tenant, các tổng và phân phối trước/sau.
- Giữ chính xác số tiền dưới dạng integer minor unit hoặc kiểu số chính xác; không chuyển qua floating-point một cách vô ý.
- Đánh giá timezone, encoding, collation, Unicode normalization và NULL semantics.
- Bảo toàn ID, lịch sử giao dịch, quan hệ tham chiếu và thời hạn retention.
- Kiểm tra key version và encryption context trước khi di chuyển dữ liệu mã hóa.
- Với dữ liệu đã xóa hoặc yêu cầu xóa đang chờ, không được backfill từ snapshot cũ làm dữ liệu xuất hiện lại.

### 11.4. Xử lý bản ghi ngoại lệ

Không nên sửa dữ liệu mâu thuẫn bằng giá trị “unknown”, “global” hay ID mặc định có quyền rộng. Cần:

1. Đưa vào danh mục ngoại lệ có ID nội bộ và nguyên nhân, không sao chép toàn bộ PII vào ticket.
2. Giới hạn truy cập/khả năng phục vụ những bản ghi chưa được xác minh.
3. Giao người sở hữu nghiệp vụ giải quyết mapping hoặc xác nhận dữ liệu không còn hợp lệ.
4. Chạy lại validator sau khi sửa và chỉ chuyển giai đoạn khi đạt ngưỡng đã được phê duyệt.

## 12. Sự đồng thời: dual-write, CDC, event replay và race

### Dual-write không phải phép màu đồng bộ

Trong giai đoạn chuyển tiếp, một ứng dụng có thể ghi cả schema cũ và mới. Nếu hai ghi nằm trong hai database hoặc service khác nhau, **không có transaction ACID chung** theo mặc định. Lỗi giữa chừng sẽ tạo sai lệch.

Các chiến lược có thể dùng tùy hệ thống:

- Dùng một transaction khi hai trường nằm cùng database và ràng buộc cho phép.
- Định nghĩa một **nguồn sự thật (source of truth)**; trường kia chỉ là bản dẫn xuất có thể xây lại.
- Sử dụng transactional outbox/CDC khi xuất sự kiện, kết hợp retry và consumer idempotent.
- Ghi nhận version/generation và giải quyết xung đột; không tin hoàn toàn thứ tự đến của message.
- Chạy reconciliation định kỳ với điều kiện dừng và quyền vận hành rõ ràng.

### Backfill và live writes phải có giao thức rõ

Ví dụ backfill đọc giá trị cũ ở thời điểm T1; người dùng sửa dữ liệu tại T2; backfill ghi đè bằng giá trị T1 ở T3. Để tránh mất cập nhật, có thể dùng version check, optimistic concurrency, transaction/lock thích hợp hoặc đánh dấu những bản ghi cần xử lý lại từ CDC.

Không chọn cơ chế nào chỉ vì tốc độ. Cần chứng minh nó bảo vệ các bất biến trong tình huống nhiều writer, replica lag và retry.

### Event replay và schema registry

- Không đổi ý nghĩa của một field cũ nhưng giữ nguyên tên và kiểu chỉ để pass compatibility check.
- Với event format, định nghĩa version rõ và kiểm thử cả producer cũ với consumer mới lẫn producer mới với consumer cũ nếu cần.
- Không tái sử dụng field hoặc enum value đã bỏ cho semantics khác.
- Xử lý unknown enum theo hướng an toàn, đặc biệt với trạng thái cấp quyền hoặc thanh toán.
- Consumer replay không được ghi đè trạng thái mới hơn hoặc tái tạo dữ liệu đã xóa.
- Schema registry kiểm tra một phần tương thích cú pháp; **chính sách quyền và ý nghĩa dữ liệu vẫn cần được kiểm chứng riêng**.

## 13. Migration API và event schema có kiểm soát

Migration database thường đi kèm thay đổi hợp đồng API và event. Ví dụ hệ thống đổi đối tượng owner_id thành tenant_id + actor_id, trong khi các client cũ chỉ gửi owner_id.

### Chiến lược version hóa

| Chiến lược | Dùng khi | Lưu ý |
| --- | --- | --- |
| Thêm trường optional | Trường mới không thay semantics cũ | Kiểm tra serialization và lộ PII |
| Thêm API version | Hợp đồng mới phá hành vi cũ | Có thời hạn hỗ trợ/loại bỏ và ràng buộc authorization |
| Adapter/translation layer | Client cũ chưa thể nâng cấp ngay | Adapter phải giữ policy, không trở thành đường bypass |
| Event version + schema registry | Hệ thống nhiều consumer độc lập | Kiểm thử khả năng đọc lịch sử và event replay |
| Dual-publish trong cửa sổ ngắn | Chuyển consumer theo đợt | Ngăn xử lý trùng; có kế hoạch dừng phiên bản cũ |

### Ví dụ thay đổi semantics dễ bị bỏ qua

Phiên bản API cũ có trường is_admin (boolean). Phiên bản mới chuyển sang permissions (danh sách scope). Một adapter không được suy “is_admin = false” thành “được mọi quyền trừ quản trị” nếu mô hình quyền mới yêu cầu role cụ thể. Giá trị thiếu hoặc không xác định phải map sang **quyền tối thiểu hoặc trạng thái chưa được phép**, theo chính sách xác định trước.

Tương tự, nếu schema event thêm trường visibility = public/private, việc để consumer cũ mặc định public khi field thiếu có thể rò dữ liệu. Cần kiểm tra hợp đồng xuyên phiên bản và chọn giá trị fallback an toàn.

## 14. Migration dữ liệu nhạy cảm và mã hóa

Khi đổi dữ liệu định danh, phương pháp mã hóa hoặc storage domain, migration có thể làm tăng bề mặt tấn công tạm thời.

### Các kiểm soát cốt lõi

- Không giải mã toàn bộ dữ liệu nhạy cảm sang file CSV tạm nếu không thật sự cần.
- Ưu tiên phép biến đổi trong môi trường có kiểm soát; giới hạn quyền đọc và xuất dữ liệu.
- Nếu phải tái mã hóa, quản lý đầy đủ key ID, key version, nonce/IV, tag, AAD và format version.
- Không lưu plaintext, secret, access token hoặc thông tin khách hàng vào CI log, trace hay exception.
- Mã hóa kết nối, kiểm soát storage tạm và chính sách xóa sau khi hoàn tất.
- Đảm bảo dữ liệu khôi phục được ở format mới; giữ key/version cũ khi còn ciphertext hợp lệ cần giải mã.
- Với dữ liệu thuộc retention hoặc legal hold, migration phải tôn trọng chính sách; không tự kéo dài thời gian lưu.
- Trường nhạy cảm mới phải được bảo vệ trong API, audit, analytics, search và backup như trường cũ.

### Chuyển plaintext sang ciphertext

Một luồng an toàn thường gồm: thêm cột ciphertext và metadata; deploy writer mới ghi ciphertext; backfill theo lô qua KMS/crypto service có quyền hạn; kiểm tra decrypt bằng canary; chuyển read path; ngăn write plaintext; chỉ sau đó xóa plaintext theo chính sách và xác minh bản sao/backup. Trong giai đoạn chuyển tiếp **cả plaintext lẫn ciphertext có thể tồn tại**, nên phải giảm thời gian phơi bày và không cấp quyền đọc cả hai cho mọi service.

**Không được coi thêm mã hóa là đã khắc phục lộ dữ liệu cũ**: nếu plaintext đã được xuất hoặc ghi log trước đó, kế hoạch phải xử lý các bản sao liên quan.

## 15. DDL và quyền chạy migration: least privilege ở tầng triển khai

DDL thường cần đặc quyền cao hơn hoạt động CRUD thông thường. Nếu mọi service đều có quyền ALTER/DROP, việc chiếm một service có thể dẫn đến sửa schema hoặc tắt constraint.

### Mô hình trách nhiệm minh họa

| Vai trò | Quyền cần thiết | Không nên mặc định có |
| --- | --- | --- |
| Ứng dụng phục vụ request | SELECT/INSERT/UPDATE/DELETE có hạn theo tài nguyên, policy | ALTER, DROP, quyền bỏ RLS, export tất cả |
| Migration runner | DDL được phê duyệt trên phạm vi schema đích trong cửa sổ deploy | Quyền quản trị toàn cluster thường trực |
| Backfill worker | Đọc/ghi những bảng/cột cần thiết theo kế hoạch, theo phiên | Quyền đọc PII của mọi tenant mà không có giới hạn |
| Reviewer/security owner | Xem diff, threat model, evidence | Tự động có quyền thực thi thay đổi |
| Incident operator | Dừng, rollback phù hợp, kích hoạt runbook | Quyền vô hạn và không được audit |

Trong nhiều database, DDL chỉ có thể chạy dưới owner role hoặc quyền đặc biệt. Khi không thể giới hạn theo từng statement, hãy giới hạn **thời gian, danh tính, môi trường, kênh thực thi, tài khoản và phê duyệt**, đồng thời ghi log và kiểm soát thay đổi. Đừng gán thông tin mật khẩu hoặc khóa production vào repository để CI sử dụng.

### Pipeline phát hành an toàn

~~~mermaid
flowchart TD
    A["Commit migration có review"] --> B["Static analysis và kiểm tra policy"]
    B --> C["Test với schema/dữ liệu mẫu nhạy cảm giả lập"]
    C --> D["Dry run / đo lock và thời gian trên bản sao phù hợp"]
    D --> E{"Review mức rủi ro và phê duyệt"}
    E -->|"Không đạt"| X["Dừng, yêu cầu chỉnh sửa"]
    E -->|"Đạt"| F["Cấp quyền migration tạm"]
    F --> G["Expand rollout có telemetry và stop conditions"]
    G --> H["Backfill + đối soát + kiểm thử bảo mật"]
    H --> I{"Đạt các gate?"}
    I -->|"Không"| Y["Dừng/sửa/khôi phục theo runbook"]
    I -->|"Có"| J["Contract + thu hồi quyền tạm"]
    J --> K["Audit, quan sát, đóng thay đổi"]
~~~

Đối với dữ liệu production nhạy cảm, nên ưu tiên dữ liệu giả lập hoặc đã khử định danh để thử tải; bản sao production chỉ dùng khi có chính sách, môi trường, quyền và cơ chế bảo vệ tương xứng. Không phát tán snapshot production tùy tiện để chạy migration trên laptop cá nhân.

## 16. Migration ledger, integrity và thay đổi có kiểm soát

Một công cụ migration thường lưu lịch sử version/changelog/checksum; cần vận hành đúng:

- Tên/version của migration phải duy nhất và ổn định.
- Không tự sửa nội dung một migration đã áp dụng ở production nếu thay đổi làm checksum và trạng thái các môi trường mâu thuẫn; dùng migration tiếp theo theo quy trình.
- Chỉ cho một writer/migration runner phù hợp nắm quyền đổi schema cùng lúc; tránh hai pipeline đua nhau.
- Có cơ chế khóa hoặc điều phối migration nhưng phải xét trường hợp lock bị giữ sau sự cố.
- Ghi nhận người duyệt, commit/build, thời điểm chạy, môi trường, kết quả và bản kiểm tra.
- Checksum có ích để phát hiện thay đổi ngoài ý muốn, nhưng không tự chứng minh mã an toàn; review và integrity của pipeline vẫn cần.
- Audit sự kiện quyền cao bằng kênh khó bị thay đổi bởi chính principal thực thi.

Các thay đổi ad hoc bằng tài khoản admin có thể tạo **schema drift**, khiến migration tự động về sau thất bại hoặc gây hỏng dữ liệu. Cần phát hiện drift trước khi áp dụng migration, có cơ chế khôi phục về nguồn sự thật đã được duyệt.

## 17. Thử nghiệm tương thích và bảo mật theo nhiều phiên bản

### Ma trận test tối thiểu

1. **Old application + expanded schema:** phiên bản cũ không crash, không bỏ qua chính sách.
2. **New application + expanded schema:** thao tác ghi mới chứa metadata mới, kiểm soát quyền đúng.
3. **Mixed versions:** rolling deploy không tạo record sai hoặc race giữa các writer.
4. **Historical data:** bản ghi cũ, NULL, sai kiểu, quan hệ mồ côi, tenant chưa phân loại.
5. **Backfill restart:** chạy lại sau khi crash, duplicate message hoặc timeout vẫn idempotent.
6. **Authorization:** tenant A không đọc/ghi được dữ liệu B qua API, export, search, job.
7. **Constraint:** FK/unique/check đều đúng sau dữ liệu chuyển đổi.
8. **Rollback application:** binary cũ còn tương thích trong giai đoạn đang cho phép quay lại.
9. **Data restore:** backup và migration ledger phục hồi được hệ thống trong phạm vi RTO/RPO.
10. **Security telemetry:** log không chứa plaintext nhạy cảm, audit đầy đủ, alert khi invariant sai.
11. **Performance:** p95/p99 latency, lock waits, replication lag và thời gian backfill trong giới hạn.
12. **Event replay:** schema consumer và version check không tạo dữ liệu ngoài phạm vi hoặc dữ liệu đã xóa.

### Tạo test mang ý nghĩa thay vì chỉ test cú pháp

Test thêm cột thành công quá đơn giản để phát hiện lỗi tenant. Một bộ dữ liệu mẫu nên có ít nhất:

- Hai tenant với định danh hóa đơn gần giống nhau.
- Một bản ghi thiếu tenant đang chờ mapping.
- Một account đã chuyển trạng thái hoặc đã bị khóa.
- Một invoice có quan hệ account lỗi để kiểm tra đường ngoại lệ.
- Một dữ liệu cũ có yêu cầu xóa/retention.
- Các phiên bản API hoặc event cũ và mới.

Đối với dữ liệu tài chính, so sánh các aggregate theo tenant và currency thay vì chỉ đếm tổng hàng. Với dữ liệu mã hóa, dùng canary decrypt hoặc đối soát có kiểm soát, không xuất plaintext rộng để “so checksum”.

## 18. Observability và điều kiện dừng trong migration

Một migration lớn cần dashboard và ngưỡng rõ ràng, không chỉ một log “Migrating...”.

| Chỉ số | Ý nghĩa | Dấu hiệu cần can thiệp |
| --- | --- | --- |
| Rows processed / remaining | Tiến độ backfill | Dừng tăng lâu bất thường |
| Null / orphan / mismatch count | Mức dữ liệu chưa đạt invariant | Không giảm hoặc xuất hiện sai lệch mới |
| Cross-tenant authorization failure | Kiểm tra cách ly theo policy | Tăng đột biến hoặc test canary vi phạm |
| Write/read error rate | Ảnh hưởng đến ứng dụng | Vượt ngưỡng SLO, lỗi version |
| p95/p99 API latency | Tác động thời gian đáp ứng | Lock hoặc I/O gây suy giảm |
| DB lock wait / deadlock | Rủi ro DDL và backfill | Chờ quá lâu, deadlock tăng |
| Replication lag | Độ trễ follower/CDC | Không kịp phục hồi hoặc mất đồng bộ |
| Dual-write divergence | Sai lệch giữa hợp đồng cũ/mới | Tăng hoặc không được reconciliation |
| DLQ/replay backlog | Consumer không đọc được event | Vượt ngưỡng, dữ liệu ngừng cập nhật |
| Sensitive data exposure signal | PII trong log/export, sai quyền | Dừng luồng và điều tra ngay |

**Stop conditions** phải xác định trước: ví dụ canary truy cập chéo tenant trả dữ liệu trái phép, mismatch count tăng, error rate vượt giới hạn, replication lag quá cao hoặc xuất hiện mất dữ liệu. Các giá trị ngưỡng số cụ thể tùy hệ thống, được xác định từ SLO và tải thực tế. Với lỗi bảo mật nghiêm trọng, cần dừng ngay dù các chỉ số hiệu năng vẫn tốt.

Tách quyền dừng migration khỏi quyền sửa dữ liệu hàng loạt. Người trực sự cố cần cách **pause/disable rollout** đã thử nghiệm, đồng thời giữ audit và trạng thái để đội xử lý tiếp.

## 19. Rollback, roll-forward và các giới hạn thực tế

Không phải mọi migration đều có thể rollback hoàn toàn bằng một script “down”. Ví dụ đã xóa cột hoặc chuyển đổi mất thông tin; chạy câu lệnh tạo lại cột không thể khôi phục các giá trị đã mất.

### Các mức độ có thể phục hồi

| Loại thay đổi | Phương án thường khả thi | Giới hạn |
| --- | --- | --- |
| Thêm cột chưa dùng | Dừng feature, để cột tồn tại rồi xử lý sau | Xóa cột có thể cần migration riêng |
| Deploy read path mới | Tắt flag/quay ứng dụng về phiên bản tương thích | Chỉ an toàn nếu schema và dữ liệu vẫn hỗ trợ |
| Backfill idempotent | Pause, sửa dữ liệu lỗi rồi chạy lại | Cần audit mapping và kiểm tra tính đúng |
| Thêm constraint | Gỡ/sửa constraint theo phê duyệt nếu cần | Không nên phá ranh giới bảo mật để chạy tiếp |
| Đổi kiểu dữ liệu mất thông tin | Restore từ backup/nguồn chuẩn hoặc roll-forward có mapping | Có thể mất cập nhật mới nếu restore toàn DB |
| Xóa cột/bảng | Khôi phục dữ liệu từ backup hoặc bản sao đủ độ tin cậy | RTO/RPO, dữ liệu mới và nghĩa vụ retention phải được tính |
| Sự cố authorization | Dừng traffic/feature, phục hồi policy và rà soát truy cập | Không đảo ngược được dữ liệu đã bị lộ |

**Rollback ứng dụng** và **rollback dữ liệu** là hai vấn đề khác nhau. Một script down thành công về mặt SQL không đảm bảo hồi phục semantics hoặc quyền. Đối với thay đổi không dễ đảo ngược, cần chuẩn bị phương án **roll-forward có kiểm soát** và checkpoint.

### Quy trình khi migration lỗi

1. Đánh giá tác động và phân loại: dữ liệu sai, bảo mật, tính sẵn sàng hay performance.
2. Dừng rollout, pause backfill và hạn chế write path có nguy cơ gây thêm sai lệch.
3. Bảo toàn log, trạng thái migration, checksum, sự kiện và bằng chứng; tránh ghi plaintext nhạy cảm.
4. Chọn cách phục hồi theo loại lỗi: sửa mapping, retry idempotent, revert ứng dụng tương thích, sửa tiến hoặc restore cách ly.
5. Đối soát dữ liệu mới đã ghi từ checkpoint để không làm mất cập nhật hợp lệ.
6. Kiểm tra lại invariant, an toàn tenant, retention và canary trước khi mở dịch vụ.
7. Thu hồi quyền khẩn cấp, cập nhật runbook và ghi postmortem.

Không restore trực tiếp một snapshot cũ lên production chỉ vì migration khó xử lý: thao tác đó có thể làm mất giao dịch phát sinh từ thời điểm snapshot và làm sống lại dữ liệu đã bị xóa. Cần đánh giá bảo toàn thay đổi mới, khôi phục có chọn lọc và chính sách dữ liệu.

## 20. Quy trình triển khai mẫu với các cổng kiểm soát

Một kế hoạch rõ ràng có **phân đoạn, người chịu trách nhiệm, bằng chứng và điều kiện chuyển bước**:

| Giai đoạn | Việc làm | Gate để chuyển tiếp | Người chịu trách nhiệm |
| --- | --- | --- | --- |
| 0. Thiết kế | Inventory, dependency, invariant, threat model, rollback | Review bảo mật và nghiệp vụ đạt | Tech lead + security owner |
| 1. Chuẩn bị | Backup được kiểm tra, test tương thích, phân quyền JIT | Restore/canary và load test đạt | SRE/DBA + phát triển |
| 2. Expand | Thêm schema/index tương thích | Không lock ngoài ngưỡng, old app vẫn chạy | Migration runner |
| 3. Writer rollout | Chuyển ghi mới theo hợp đồng | Có tenant đúng, không có error/PII leak | Backend owner |
| 4. Backfill | Xử lý dữ liệu lịch sử theo batch | Mismatch, missing, ngoại lệ được giải quyết | Data owner + DBA |
| 5. Read switch | Chuyển luồng đọc, quan sát canary | API, search, export và authorization qua | Backend + security |
| 6. Contract | Siết constraint, bỏ đường cũ khi hết phụ thuộc | Không còn legacy writer/reader; retention rõ | Tech lead + DBA |
| 7. Đóng | Thu hồi quyền, cập nhật tài liệu và audit | Evidence đầy đủ, theo dõi ổn định | Release owner |

Ví dụ yêu cầu gate ở giai đoạn 4:

~~~text
Change: CHG-2026-142 (minh họa)
Mục tiêu: hóa đơn có tenant_id đúng và bảo vệ isolation
Trạng thái:
  missing_tenant_count = 0
  tenant_mismatch_count = 0
  missing_account_count = 0
  cross_tenant_canary = DENIED
  legacy_writer_instances = 0
  backup_restore_canary = PASS
  data_reconciliation = PASS
Quyết định: cho phép chuyển bước sau khi các giá trị được
  xác nhận bởi người chịu trách nhiệm và ghi bằng chứng.
~~~

Các giá trị là tiêu chí minh họa; không khẳng định hệ thống thực đã đạt. Trong một dự án, cần bổ sung điều kiện về lock, error budget, tính đầy đủ của consumer và nghĩa vụ tuân thủ tùy rủi ro.

## 21. Những lỗi thiết kế thường gặp

| Anti-pattern | Tại sao nguy hiểm | Thực hành thay thế |
| --- | --- | --- |
| ALTER rồi xóa cột cũ ngay | Client/job cũ còn đọc schema cũ | Expand–migrate–contract |
| Backfill mọi NULL bằng tenant mặc định | Có thể tạo truy cập chéo tenant | Mapping có nguồn tin cậy và quarantine |
| Tắt authorization/RLS để chạy nhanh | Đường vượt quyền có thể bị lạm dụng | Principal migration riêng, quyền và thời hạn hẹp |
| Sử dụng migration tài khoản superadmin thường trực | Chiếm CI/CD là chiếm toàn DB | Quyền JIT, approval, audit độc lập |
| Sửa migration đã phát hành | Lịch sử/checksum môi trường bất nhất | Migration mới có version và review |
| Chỉ chạy test schema trên DB trống | Bỏ qua dữ liệu lịch sử, lock và edge case | Test trên dữ liệu mẫu có phân phối thực tế |
| Dual-write vô thời hạn | Hai nguồn dữ liệu lệch dần và tăng bề mặt tấn công | Source of truth, reconciliation và lịch contract |
| “Default = public” khi thiếu trường | Lỗi phiên bản trở thành rò dữ liệu | Unknown → deny/điều tra |
| Chuyển đổi số tiền qua float | Sai lệch, ảnh hưởng tài chính | Kiểu số chính xác và kiểm tra aggregate |
| Bỏ qua CDC/replay | Dữ liệu sai hoặc đã xóa tái xuất hiện | Versioned events, tombstone, kiểm thử replay |
| Log toàn bộ row lỗi | Lộ PII hoặc secret qua log | ID nội bộ, mã lỗi, quyền log và retention |
| Coi rollback là restore snapshot cũ | Mất giao dịch mới, làm sống lại dữ liệu đã xóa | Kế hoạch khôi phục có đối soát |
| Chỉ đo số row processed | Không phát hiện mapping sai hoặc truy cập chéo tenant | Kiểm tra invariant và canary bảo mật |
| Xóa compatibility flag nhưng giữ endpoint cũ | Đường truy cập cũ vẫn tồn tại | Kiểm kê và loại bỏ bề mặt tấn công |
| Không phân biệt migration và feature release | Không thể cô lập nguyên nhân khi có sự cố | Tách deploy code, thay schema, backfill và bật tính năng |

## 22. Ba tình huống thực hành

### Tình huống A — Đổi tên trường chứa dữ liệu nhạy cảm

**Bối cảnh:** API đổi contact_email thành notification_email. Một mobile client cũ tiếp tục gửi contact_email; backend mới chỉ ghi notification_email, dẫn đến dữ liệu cũ âm thầm ghi đè hoặc mất liên hệ.

**Phương án:** mở rộng schema trước, adapter có version và policy rõ, kiểm soát nguồn sự thật, ghi nhận client còn dùng field cũ, chạy backfill và consistency check. Khi toàn bộ client đủ điều kiện đã chuyển hoặc thời hạn hỗ trợ đã kết thúc hợp lệ, mới bỏ field cũ. Xóa data bản sao đúng retention. Không cho adapter nhận email từ tenant khác chỉ vì field có tên mới.

**Câu hỏi:** Làm thế nào ngăn tình trạng client cũ ghi giá trị stale sau khi người dùng đổi email ở client mới? Cần version check, cập nhật theo nguồn chuẩn hoặc giao thức đồng bộ có thứ tự.

### Tình huống B — Thêm chính sách phân loại dữ liệu

**Bối cảnh:** Một dịch vụ tài liệu thêm nhãn sensitivity = public/internal/confidential. Hàng triệu tài liệu cũ chưa có nhãn. Một nhóm đề xuất NULL tương đương public để khỏi làm gián đoạn chức năng chia sẻ.

**Phương án:** định nghĩa trạng thái unknown/quarantine, từ chối chia sẻ công khai khi nhãn chưa được xác minh, backfill dựa trên metadata tin cậy, theo dõi ngoại lệ và chỉ mở tính năng mới khi classification đạt. Có thể chọn default bảo thủ như restricted theo chính sách, nhưng cần đánh giá tác động nghiệp vụ và không đồng nhất điều đó với kết quả phân loại thực sự.

**Câu hỏi:** Nếu tài liệu cũ bị giới hạn truy cập trong giai đoạn migration, làm sao hỗ trợ người dùng hợp lệ mà không mở quyền tùy tiện? Thiết kế đường review và phê duyệt có audit, không thay mặc định thành public.

### Tình huống C — Chuyển định danh từ int sang UUID

**Bối cảnh:** Một bảng có primary key integer; nhiều foreign key, event consumer và URL dùng ID cũ. Đội muốn đổi toàn bộ ID trong một đêm.

**Phương án:** thêm UUID song song, tạo mapping có uniqueness và kiểm tra toàn vẹn, cập nhật các FK/consumer theo giai đoạn, duy trì adapter có thời hạn, không cho client tự tạo mapping đến ID người khác. Quan sát collision/duplicate, drift và khả năng replay. Chỉ contract sau khi dependency inventory và các cửa sổ lưu event/backup tương ứng được xử lý.

**Câu hỏi:** Một UUID khó đoán có tự động là authorization không? **Không.** Server vẫn phải kiểm tra quyền đối với resource được tham chiếu.

## 23. Bài tập thiết kế: Migration vai trò RBAC sang scope-based access

**Bối cảnh:** Ứng dụng B2B đang dùng cột users.role với ba giá trị reader/editor/admin. Nhóm sản phẩm cần mô hình quyền linh hoạt: permissions (read, write, export, manage_users) theo tenant, có thời hạn và điều kiện. Một số ứng dụng mobile cũ vẫn gửi role, nhiều job dựa vào giá trị admin. Hệ thống đang có 300.000 tài khoản, nhiều khách hàng có cấu hình tùy chỉnh.

Yêu cầu bài tập:

1. Định nghĩa các **bất biến về quyền** bắt buộc trong mọi giai đoạn migration.
2. Đề xuất thứ tự expand, chuyển writer, backfill mapping, switch reader và contract.
3. Phân biệt mapping từ role cũ sang scope mới với quyết định cấp thêm quyền chưa có trong mô hình cũ.
4. Thiết kế các phép thử phát hiện escalation, cross-tenant access và lỗi từ client cũ.
5. Nêu kế hoạch dừng, rollback hoặc roll-forward nếu dữ liệu quyền mapping sai.

### Gợi ý lời giải

**Bất biến:** không người dùng nào tự có quyền rộng hơn policy đã phê duyệt chỉ vì record thiếu field mới; mọi scope phải gắn tenant và nguồn cấp; phần chưa chuyển đổi hoặc mâu thuẫn phải deny/đưa vào xử lý kiểm soát; quyền quản trị vẫn cần phê duyệt, audit và có thể có thời hạn.

**Expand:** tạo bảng hoặc cấu trúc permission grants và policy version, index/ràng buộc tenant, cơ chế ghi nhận nguồn cấp. Backend triển khai authorization hỗ trợ đánh giá hợp đồng mới nhưng chưa bỏ bảng role cũ; chuẩn bị compatibility cho mobile. Không tự suy role thiếu thành admin.

**Migrate:** lập bảng mapping được security owner phê duyệt. Ví dụ reader → read; editor → read/write; admin → tập scope được chính sách định nghĩa, tránh cấp mặc định mọi scope mới. Backfill theo lô, idempotent; đối soát grant count, tenant, principal, thời hạn và nguồn cấp. Với cấu hình tùy chỉnh, phân loại ngoại lệ để chủ sở hữu duyệt.

**Switch:** bật authorization mới từng tenant/canary, so sánh quyết định chính sách cũ/mới bằng shadow evaluation chỉ để quan sát; không cho shadow result tự cấp quyền. Chạy test đặc biệt cho scope export/manage_users, API gọi trực tiếp, tài khoản vô hiệu, cross-tenant và token cũ.

**Contract:** chỉ bỏ role cũ khi mọi caller đã chuyển hoặc adapter còn hạn được bảo vệ. Xóa dual-write, thu hồi quyền migration, cập nhật audit, docs và policy review.

**Xử lý lỗi:** nếu một role được chuyển thành scope rộng hơn, dừng switch, thu hồi grant sai theo phạm vi, rà soát truy cập đã xảy ra và đối soát từng tenant. Rollback application chỉ hợp lệ nếu dữ liệu và authorization của phiên bản cũ vẫn nhất quán; trường hợp không, dùng roll-forward được kiểm chứng và thông báo sự cố theo yêu cầu.

### Tiêu chí tự đánh giá

Giải pháp tốt phải giữ nguyên hoặc thu hẹp quyền theo policy đã duyệt, cho phép các phiên bản sống cùng lúc trong cửa sổ chuyển tiếp, có cách đo sai lệch quyền và dừng nhanh khi phát hiện escalation. Một mapping “admin → mọi quyền hiện tại và tương lai” là thiếu an toàn, dù dễ triển khai.

## 24. Checklist review trước khi chạy migration

- [ ] Mục tiêu nghiệp vụ, thay đổi schema và semantics dữ liệu được mô tả chính xác.
- [ ] Đã lập inventory ứng dụng cũ/mới, job, consumer, API, event, search, analytics và DR.
- [ ] Có danh sách bất biến bảo mật, thử nghiệm riêng cho tenant, quyền, PII và retention.
- [ ] Đánh giá mức rủi ro theo mức độ phá vỡ tương thích **và** tác động an ninh.
- [ ] Thiết kế expand–migrate–contract với từng điểm chuyển giai đoạn được kiểm tra.
- [ ] Có quy tắc cho NULL/unknown; giá trị thiếu không thành quyền public/admin.
- [ ] Backfill có nguồn mapping tin cậy, idempotency, checkpoint và cơ chế xử lý ngoại lệ.
- [ ] Đã giải quyết race với live writes, dual-write, CDC, replay và trạng thái đa phiên bản.
- [ ] Cấu trúc mới có constraints, uniqueness, FK, index và policy phù hợp với engine.
- [ ] Có quyền migration hạn chế, phê duyệt, audit và phương thức thu hồi credential.
- [ ] Đã thử migration với dữ liệu có đặc điểm gần thực tế và đo lock/performance.
- [ ] API và event schema cũ/mới đã có compatibility contract và test.
- [ ] Không có secret/PII trong log hoặc các bản xuất phục vụ migration.
- [ ] Kế hoạch dừng, rollback ứng dụng, sửa tiến và phục hồi dữ liệu đã được diễn tập.
- [ ] Backup/restore không làm mất giao dịch mới hoặc tái tạo dữ liệu đã bị xóa.
- [ ] Có dashboard về dữ liệu chưa xử lý, invariant, error budget, replication và canary.
- [ ] Contract chỉ chạy khi không còn dependency, bản sao dữ liệu cũ xử lý theo retention.
- [ ] Có báo cáo đóng thay đổi, hậu kiểm và chủ sở hữu theo dõi sau phát hành.

## 25. Kết luận

**Migration schema có kiểm soát** là một bài toán tiến hóa kiến trúc, không chỉ là chạy DDL. Rủi ro xuất hiện từ các hệ thống dùng chung hợp đồng dữ liệu, dữ liệu lịch sử chưa được phân loại, quyền cao của pipeline, thay đổi semantics, race giữa các phiên bản và các bản sao được khôi phục về sau.

Thiết kế an toàn bắt đầu từ **bất biến cần bảo vệ**, sau đó áp dụng **expand → migrate → validate → contract** với dependency inventory, quyền tối thiểu, default an toàn, kiểm tra tương thích, backfill có thể chạy lại, giám sát và cơ chế dừng. Chỉ khi chứng minh được rằng dữ liệu và quyền vẫn đúng qua cả trạng thái chuyển tiếp thì migration mới thật sự hoàn tất.
