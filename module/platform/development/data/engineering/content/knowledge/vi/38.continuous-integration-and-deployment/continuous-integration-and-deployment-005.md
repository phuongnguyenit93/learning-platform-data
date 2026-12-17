# Tách triển khai mã khỏi thay đổi schema và tái xử lý dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **triển khai mã xử lý (code deployment)**, **thay đổi cấu trúc dữ liệu (schema migration)** và **tái xử lý dữ liệu lịch sử (backfill/replay)** theo đối tượng, rủi ro và khả năng hoàn tác.
2. Thiết kế các bước CI/CD, cổng kiểm tra (quality gate) và phụ thuộc phát hành cho pipeline Spark, mô hình dbt và bảng lakehouse.
3. Áp dụng chiến lược **expand → migrate → contract**, phân tích tương thích reader–writer trước khi đổi schema hoặc ngữ nghĩa dữ liệu.
4. Lập kế hoạch backfill có phạm vi, nguồn đầu vào tái lập được, cơ chế idempotent, kiểm tra kết quả và phương án khôi phục.
5. Phân biệt rollback mã, xử lý migration và khôi phục dữ liệu; tránh nhầm “deploy xanh” với “dữ liệu đúng và đã sẵn sàng”.

Trong **Data Engineering**, thay đổi một dòng SQL có thể kéo theo thay đổi schema, lịch sử dữ liệu và hàng chục consumer. Pipeline nạp batch/streaming, job Spark, model dbt, orchestration, data contract và lineage đều có vòng đời khác nhau. Một quy trình CI/CD đáng tin cậy cần cho phép **mã được phát hành độc lập**, **schema được mở rộng theo kế hoạch** và **dữ liệu cũ được tái tính có kiểm soát**, đồng thời vẫn phối hợp chúng bằng những điều kiện phụ thuộc rõ ràng.

> Các tên dataset, phiên bản, ngày tháng, số liệu, policy và cấu hình trong bài là **ví dụ đào tạo**. Cú pháp SQL, chức năng transaction/time travel, cách cưỡng chế constraint và khả năng rollback khác nhau theo Spark, dbt adapter, query engine và định dạng bảng (như Delta Lake hoặc Apache Iceberg); cần xác minh trên nền tảng đang vận hành.

## 1. Ba loại thay đổi thường bị gộp nhầm

Một yêu cầu “thêm chỉ số giá trị đơn sau giảm giá” có thể chứa ba thay đổi hoàn toàn khác nhau:

| Loại thay đổi | Thứ thực sự thay đổi | Kết quả mong muốn | Rủi ro đặc trưng |
| --- | --- | --- | --- |
| **Code release** | Phiên bản Spark application, SQL/dbt model, cấu hình orchestrator, image/job | Các lần chạy tiếp theo dùng logic mới | Mã mới không tương thích dữ liệu hiện có; job lỗi hoặc tính sai |
| **Schema migration** | Cột, kiểu dữ liệu, bảng/view, ràng buộc, contract, quyền hoặc metadata | Reader/writer có cấu trúc mới để trao đổi dữ liệu | Đổi tên/xóa cột làm consumer cũ hỏng; thay kiểu bị mất dữ liệu |
| **Data backfill/replay** | **Giá trị dữ liệu đã lưu** trong một khoảng thời gian/snapshot | Sửa hoặc tính lại lịch sử theo quy tắc mới | Quét lại lượng lớn dữ liệu, ghi trùng, làm lệch số liệu, ảnh hưởng phục vụ |

Một lệnh `git revert` hoặc đưa lại image cũ chỉ thay **mã**. Nó **không tự xóa cột đã thêm, khôi phục dòng đã UPDATE hoặc hoàn tác các sự kiện đã xuất đi**. Ngược lại, rollback snapshot dữ liệu không tự phục hồi cấu hình reader/writer nếu chương trình đã triển khai kỳ vọng schema khác.

### 1.1. Ví dụ hệ thống

Giả sử nền tảng có luồng:

~~~mermaid
flowchart LR
    A["Ứng dụng / CDC"] --> K["Broker hoặc batch ingestion"]
    K --> S["Spark: Bronze → Silver"]
    S --> L["Lakehouse: silver.orders"]
    L --> D["dbt: gold.daily_orders"]
    D --> B["BI / Dashboard"]
    G["Catalog / Contract / Lineage"] -.-> L
    G -.-> D
    O["Orchestrator + DataOps"] -.-> S
    O -.-> D
~~~

Trong thay đổi mới, nhóm cần:

- Phát hành phiên bản Spark tính `net_amount_vnd` cho đơn mới.
- Thêm `discount_amount_vnd` và `net_amount_vnd` vào bảng Silver.
- Tính lại các đơn cũ và kiểm chứng báo cáo Gold trong phạm vi đã định.

Nếu ba thao tác diễn ra trong một job “deploy” không có trạng thái độc lập, khi lỗi xảy ra khó xác định **lỗi mã, lỗi migration hay dữ liệu đang backfill**. Cũng khó giới hạn phạm vi sửa và tái chạy an toàn.

## 2. Ranh giới sở hữu và phiên bản cho từng thành phần

Thiết kế ba đơn vị phát hành có định danh và nhật ký riêng:

| Thành phần | Định danh/version nên ghi | Trạng thái vòng đời | Người kiểm soát điển hình |
| --- | --- | --- | --- |
| Code artifact | Git commit, image digest, package hash, build ID | BUILT → TESTED → DEPLOYED → ROLLED_BACK | Nhóm Data Engineering và CI/CD |
| Schema/contract | Migration ID, schema version, contract version, catalog asset ID | PROPOSED → APPROVED → APPLIED → VERIFIED | Data owner + platform + consumer bị ảnh hưởng |
| Backfill run | Run ID, partition range, input snapshot, code/schema version, output snapshot | PLANNED → RUNNING → VALIDATING → ACCEPTED / FAILED | DataOps + data owner |

Không nên dùng chung một biến `release_version` để suy ra cả ba đã đồng bộ. Ví dụ `orders-code:2.3.0` có thể tương thích với **hai schema version**, còn backfill lịch sử chỉ hoàn thành đến ngày 07/12; ba trạng thái này phải đọc được độc lập trên hệ thống vận hành.

Một **release manifest** giúp liên kết:

~~~yaml
# Manifest minh họa, không phải cấu hình tự động chạy của sản phẩm cụ thể.
releaseId: orders-rollout-2026-12
code:
  artifactDigest: sha256:example-image-digest
  commit: example-commit-id
  compatibleSchemas: [orders-v1, orders-v2-expand]
schema:
  targetVersion: orders-v2-expand
  migrationId: mig-orders-add-discount-002
backfill:
  requiredForConsumerCutover: true
  planId: bf-orders-dec01-dec07
  status: pending
gates:
  - schema_compatible_for_current_readers
  - code_smoke_test_passed
  - backfill_validation_passed_before_consumer_cutover
~~~

Thông tin trên cần lấy từ **artifact thực tế đã triển khai và kết quả job**, không điền PASS thủ công trong tài liệu. Một `status: pending` là trạng thái hợp lệ của kế hoạch, không được diễn giải là đã hoàn thành.

## 3. CI/CD cho mã: xây, kiểm tra, triển khai và đo

### 3.1. Phạm vi của pipeline mã

Một pipeline CI cho Spark/dbt nên thực hiện những kiểm tra phù hợp với mã đang đổi:

1. **Static checks:** kiểm tra cú pháp SQL/YAML, format/lint, tham chiếu cấu hình và quy tắc không đưa secret vào repository.
2. **Unit tests:** kiểm tra phép biến đổi với dữ liệu mẫu, bao gồm NULL, ngày qua ranh giới timezone, mã trạng thái mới và số tiền biên.
3. **Contract/compatibility tests:** chứng minh mã mới **đọc được schema đang triển khai** và **ghi ra schema dự kiến**; kiểm tra phụ thuộc của dbt model/downstream.
4. **Integration tests:** chạy pipeline trên staging hoặc sandbox với dữ liệu không nhạy cảm/snapshot kiểm soát, kiểm tra input–output và quyền service account.
5. **Build immutable artifact:** đóng gói image/JAR/package/manifest/dbt project, ghi commit, dependency lock và digest có thể đối chiếu.
6. **Promotion có giám sát:** triển khai artifact đã kiểm thử sang môi trường tiếp theo, chạy smoke test, đo lỗi, độ trễ, freshness và quality.

Lý tưởng là **build một lần, promote cùng một artifact**, thay vì build lại khi lên production và vô tình nhận dependency khác. Môi trường có thể khác credential, endpoint và tài nguyên, nhưng khác biệt đó cần là cấu hình có version và kiểm tra.

### 3.2. Tách code deploy khỏi chạy dữ liệu lịch sử

Đưa code mới vào repository/cluster **không nên tự phát lệnh cập nhật toàn bộ lịch sử** khi container khởi động hoặc khi dbt deploy. Ví dụ:

~~~text
CI pipeline
  → kiểm tra code + compatibility
  → xuất bản artifact orders-spark@sha256:...
  → deploy định nghĩa job cho dữ liệu mới
  → smoke test bản ghi mới

Backfill workflow (độc lập)
  → nhận phạm vi ngày và phiên bản artifact đã phê duyệt
  → đọc input snapshot cố định
  → ghi staging và kiểm tra
  → áp dụng thay đổi theo từng partition/transaction
  → báo kết quả + lineage + checkpoint
~~~

Như vậy, sửa một lỗi trong job chạy hằng ngày không kéo theo việc tự động tái chạy 12 tháng lịch sử. Cũng tránh tình huống rollback image mới làm workflow backfill quay về logic cũ ngoài ý muốn.

**Lưu ý với dbt:** chạy `dbt run` hoặc `dbt build` có thể tự tạo/ghi lại model và thực hiện materialization, nên **chỉ deploy project** không đồng nghĩa “không thay đổi dữ liệu”. Phải xem xét cụ thể `table`, `incremental`, `view`, `materialized view`, hook và `full-refresh`; tách workflow viết dữ liệu thường ngày khỏi tác vụ migration/backfill có tác động rộng.

### 3.3. Canary và ranh giới rollback mã

Khi logic có nguy cơ ảnh hưởng lớn, có thể chạy **shadow job** với dữ liệu mẫu hoặc song song đầu ra mới/đầu ra cũ trong phạm vi kiểm soát, so sánh chỉ tiêu trước khi chuyển consumer. Với streaming, có thể triển khai một nhóm job mới ở topic/consumer group và sink tách biệt, tránh cho hai job cùng ghi vào một đích mà chưa có cơ chế phối hợp.

Rollback code chỉ an toàn khi **mã cũ vẫn đọc và ghi được schema hiện tại**. Vì thế trong giai đoạn chuyển tiếp cần duy trì tương thích ngược, ví dụ schema mở rộng bằng cột nullable và consumer cũ vẫn tiếp tục đọc các cột hiện hữu.

## 4. Schema evolution: thay đổi cấu trúc với khả năng tương thích

### 4.1. Tương thích ở hai phía

Khi schema chuyển từ `S1` sang `S2`, cần kiểm tra **writer** (job ghi dữ liệu) và **reader** (Spark, dbt, BI, API) theo các tổ hợp thực tế:

| Writer | Reader | Câu hỏi cần xác minh |
| --- | --- | --- |
| W1 phát schema S1 | R1 đọc S1 | Hệ thống hiện tại vẫn hoạt động? |
| W1 phát schema S1 | R2 đọc S1 và S2 | Reader mới có chịu được dữ liệu chưa có cột mới? |
| W2 phát schema S2 | R1 đọc S1 | Reader cũ có bỏ qua cột mới và không dùng SELECT * theo thứ tự cứng? |
| W2 phát schema S2 | R2 đọc S2 | Logic và dữ liệu mới có đúng? |

Không thể tuyên bố “thêm cột luôn tương thích” một cách tuyệt đối. Reader có thể kiểm tra **exact schema**, deserialize theo vị trí, dùng `SELECT *` hoặc xuất CSV yêu cầu số cột cố định. Với event Avro/Protobuf/JSON Schema, đánh giá backward/forward/full compatibility phải theo cách serialization và schema registry cụ thể. Với bảng SQL/lakehouse, còn phải xét công cụ BI, view và dbt contract.

### 4.2. Chiến lược expand → migrate → contract

~~~mermaid
flowchart TD
    A["S1: schema cũ + reader/writer cũ"] --> B["EXPAND: thêm cấu trúc tương thích"]
    B --> C["DEPLOY: writer mới và reader đọc được cả hai dạng"]
    C --> D["MIGRATE: backfill + đối soát + kiểm tra contract"]
    D --> E{"Dữ liệu và consumer đã sẵn sàng?"}
    E -->|Không| D
    E -->|Có| F["CUTOVER: consumer dùng logic mới"]
    F --> G["CONTRACT: bỏ đường cũ sau deprecation"]
~~~

**Expand:** thêm cột nullable, view mới hoặc bảng mới; không xóa/đổi tên cột đang được consumer dùng. **Migrate:** cập nhật reader/writer và backfill dữ liệu lịch sử theo kế hoạch. **Contract:** sau khi đã xác nhận consumer không còn phụ thuộc, mới bỏ cột/đường cũ và cập nhật contract. Từ “contract” ở đây có nghĩa **thu gọn cấu trúc**, không nên nhầm với **data contract** là cam kết chất lượng/ngữ nghĩa.

Các nguyên tắc:

- **Cột mới chưa có giá trị lịch sử:** cho phép NULL ở giai đoạn expand; không gán mặc định 0 nếu 0 làm thay đổi nghĩa nghiệp vụ.
- **Đổi tên cột:** cân nhắc tạo cột mới + dual-write/alias view và deprecate tên cũ sau khi consumer chuyển.
- **Đổi kiểu hoặc timezone:** coi là thay đổi có khả năng phá vỡ dữ liệu/ý nghĩa; cần dữ liệu mẫu, thử chuyển kiểu, kiểm tra overflow/rounding và thường cần đường chuyển tiếp riêng.
- **Loại bỏ cột:** chỉ làm khi dependency/lineage và kiểm thử consumer cho thấy đường đọc cũ đã hết sử dụng; tính cả scheduled reports, notebook và external export.
- **Schema registry/contract/catalog:** cập nhật phiên bản và mối quan hệ, đảm bảo producer và consumer biết thay đổi ở thời điểm nào.

**Một migration DDL có thể chưa hồi phục được bằng rollback tự động.** Thao tác drop, overwrite, đổi partition layout hoặc rewrite table có thể không đảo ngược bằng câu lệnh đối ứng; phụ thuộc transaction support, snapshot retention, object storage và bản sao đã mất.

### 4.3. Migration không phụ thuộc vào việc khởi động ứng dụng

Migration cần có ID, preconditions, trạng thái áp dụng và người chịu trách nhiệm:

~~~yaml
# Kế hoạch schema migration mang tính minh họa.
migrationId: mig-orders-add-discount-002
asset: lakehouse.prod.silver.orders
fromSchema: orders-v1
toSchema: orders-v2-expand
operations:
  - add_nullable_column: discount_amount_vnd
    dataType: decimal(18,2)
  - add_nullable_column: net_amount_vnd
    dataType: decimal(18,2)
preconditions:
  - current_schema_is_orders_v1
  - consumers_support_additional_columns
  - permission_to_alter_table
postconditions:
  - both_columns_present_with_expected_types
  - existing_rows_preserved
onFailure: stop_dependent_code_promotion_and_investigate
~~~

Migration runner phải đánh dấu **applied** chỉ khi engine xác nhận và kiểm tra postcondition đạt; chạy lại cần phát hiện migration đã áp dụng, tránh tự thêm cột lần thứ hai. Nếu DDL đã thay đổi nhưng bước ghi trạng thái lỗi, không được đoán rằng rollback DDL đã xảy ra: phải **đọc schema thực tế** để đối soát trước khi retry.

## 5. Tái xử lý dữ liệu: một workflow quản trị riêng

**Backfill** là tính lại dữ liệu quá khứ vì vừa bổ sung trường, sửa thuật toán hoặc thay nguồn. **Replay** là phát/đọc lại event hoặc batch theo thứ tự/phạm vi đã xác định. Cả hai đều có thể tạo tác động thật đến bảng, chỉ tiêu, storage và consumer.

### 5.1. Kế hoạch backfill phải mô tả đầy đủ

| Thành phần | Cần ghi | Ví dụ |
| --- | --- | --- |
| Phạm vi | Dataset, partition, khóa, ngày bắt đầu/kết thúc, timezone | `2026-12-01 <= business_date < 2026-12-08` |
| Nguồn đầu vào | Snapshot/offset/watermark, version và quy tắc late event | Đọc snapshot `orders-120` và `discounts-35` đã chốt |
| Logic | Code artifact, tham số, phiên bản contract/metadata | Spark artifact v2.3.0, phép tính tiền bằng DECIMAL |
| Đích và cô lập | Staging table/path, quyền, transaction, snapshot output | `staging.orders_backfill_202612` |
| Idempotency | Khóa bản ghi, cách upsert, xung đột với cập nhật mới | MERGE theo `order_id` và điều kiện source version |
| Chia nhỏ | Kích thước partition, điều tiết tải, checkpoint tiến độ | Theo ngày; không ghi đồng thời các vùng khóa xung đột |
| Kiểm chứng | Count, uniqueness, null, phép tính, totals, so sánh consumer | Kiểm tra mỗi ngày và toàn giai đoạn |
| Phục hồi | Snapshot trước khi thay đổi, quyết định resume/rollback, thông báo | Giữ previous valid snapshot và manifest kết quả |

Không dùng `NOW()`, dữ liệu nguồn hiện tại không chốt hoặc `LIMIT` không có thứ tự để tính kết quả lịch sử cần tái lập. Mỗi lần chạy phải biết **dữ liệu đầu vào nào** đã được sử dụng; nếu nguồn đã thay đổi, đó là **một lần tính lại khác**, cần ghi phiên bản và so sánh tác động.

### 5.2. Idempotency và cạnh tranh với luồng hằng ngày

Một backfill tốt có tính **idempotent**: chạy lại cùng một input snapshot, logic và phạm vi tạo cùng trạng thái mong đợi, không nhân bản ghi hay cộng số tiền nhiều lần. Không làm kiểu:

~~~sql
-- Phản ví dụ: chạy hai lần sẽ cộng hai lần.
UPDATE lakehouse.prod.silver.orders
SET net_amount_vnd = net_amount_vnd - discount_amount_vnd
WHERE business_date >= DATE '2026-12-01';
~~~

Thay bằng tính **giá trị cuối cùng từ các trường nguồn đã chuẩn hóa**, sau đó `MERGE/UPSERT` theo khóa ổn định. Với writer streaming đang chạy đồng thời, xác định thứ tự nguồn và snapshot mà backfill được phép cập nhật. Nếu một dòng đã có phiên bản nguồn mới hơn, backfill cũ không được ghi đè; phải ghi nhận xung đột và tái đối soát.

**Không đánh đồng idempotent với exactly-once toàn hệ thống.** Giữa source, Spark checkpoint, table transaction và downstream API có nhiều điểm có thể retry; cần cơ chế chống trùng ở sink và định danh batch/run. Nếu job còn phát thông báo, cập nhật cache hay gọi API bên ngoài, phải xét cả các side effect đó.

### 5.3. Staging trước khi công bố

Luồng nên là:

~~~mermaid
flowchart LR
    A["Input snapshot đã chốt"] --> B["Backfill job + code version"]
    B --> S["Staging / candidate dataset"]
    S --> Q["Schema + quality + reconciliation"]
    Q --> G{"Gate đạt?"}
    G -->|Không| R["Giữ bản phục vụ hiện tại + báo lỗi"]
    G -->|Có| C["Commit / MERGE / publish snapshot"]
    C --> V["Verify trên phiên bản đã publish"]
    V --> O["Catalog, lineage, audit, consumer readiness"]
~~~

Tùy hệ thống, staging và publish có thể dùng snapshot transaction/atomic swap hoặc giao thức commit nhiều bước. Nếu không có transaction xuyên nhiều bảng, cần thiết kế **phát hành theo phiên bản** và một cờ/cột mốc consumer-visible chỉ chuyển sau khi mọi bảng liên quan đạt; không báo “tất cả đã cập nhật” khi mới có một bảng thành công.

### 5.4. Các phép kiểm tra trước khi công bố

- **Shape:** đúng schema, kiểu, partition, ràng buộc NOT NULL và điều kiện theo status.
- **Key:** không có khóa trùng sau join; không phát sinh row multiplication.
- **Semantics:** phép tính bằng số thập phân có độ chính xác phù hợp và đúng timezone/cách ghi nhận.
- **Completeness:** mọi bản ghi thuộc phạm vi có dữ liệu nguồn đủ để tái tính; thiếu nguồn phải được đánh dấu, không gán 0 để lấp chỗ trống.
- **Reconciliation:** count theo ngày/trạng thái, tổng tiền trước/sau, số dòng thay đổi và tỷ lệ chênh lệch phải được giải thích.
- **Consumer check:** báo cáo/SQL dựa vào schema mới cho kết quả kỳ vọng; lineage và hợp đồng được cập nhật.
- **Operational check:** thời gian chạy, phí quét/storage, lag ingest thường ngày và khả năng khôi phục nằm trong giới hạn chấp nhận.

Một job Spark “success” chỉ chứng minh job kết thúc không lỗi theo engine. Chấp nhận dữ liệu sau backfill cần **kiểm chứng dữ liệu đã commit**, có thể bởi job kiểm tra độc lập.

## 6. Ví dụ đầy đủ: thêm giá trị đơn sau giảm giá

### 6.1. Bối cảnh, ngữ nghĩa và phạm vi

Giả sử bảng `lakehouse.prod.silver.orders` có **một dòng trạng thái hiện tại cho mỗi `order_id`**, với:

- `order_id` là khóa logic duy nhất.
- `business_date` là ngày đơn theo `Asia/Ho_Chi_Minh`.
- `gross_amount_vnd` là giá trị đơn **trước giảm giá**, đơn vị VND, kiểu `DECIMAL(18,2)`.
- `source_version` là số thứ tự tăng theo phiên bản cập nhật đơn từ nguồn, dùng để chống ghi đè sự kiện mới bằng bản cũ.
- Nguồn giảm giá chuẩn hóa `silver.order_discounts` có đúng một `discount_amount_vnd` cho mỗi `order_id` và một phiên bản nguồn tương ứng. Trong thực tế phải kiểm tra uniqueness và thời điểm hiệu lực trước khi JOIN.

Nhu cầu mới là thêm:

~~~text
discount_amount_vnd DECIMAL(18,2)  -- số tiền giảm, >= 0
net_amount_vnd      DECIMAL(18,2)  -- gross_amount_vnd - discount_amount_vnd
~~~

Định nghĩa `net_amount_vnd` ở đây là **giá trị đơn sau giảm giá nhưng trước hoàn tiền**, không tự động là doanh thu thuần. Hai trường mới sẽ dùng cho Gold và dashboard sau khi producer xác nhận ý nghĩa và consumer kiểm thử.

**Phạm vi backfill minh họa:** từ **01/12/2026 đến hết 07/12/2026**, theo ngày nghiệp vụ Việt Nam, biểu diễn bằng khoảng nửa mở:

~~~sql
WHERE business_date >= DATE '2026-12-01'
  AND business_date <  DATE '2026-12-08'
~~~

Giả định có **250.000 đơn/ngày**, tổng cộng **1.750.000 đơn/7 ngày**. Trong snapshot nguồn đã chốt có **1.748.000** đơn với dữ liệu giảm giá đáng tin và **2.000** đơn chưa đủ dữ kiện. Không được đặt `discount_amount_vnd = 0` cho 2.000 đơn nếu chưa xác nhận thực sự không có giảm giá; đó là nghĩa khác với “thiếu dữ liệu”.

### 6.2. Bước A — Đánh giá tác động và chuẩn bị code

Kiểm tra lineage từ Silver đến dbt Gold, dashboard, notebook và ứng dụng khác. Ghi các consumer đang đọc `gross_amount_vnd` và những consumer dự kiến đọc `net_amount_vnd`. Chuẩn bị code Spark **có thể đọc cả schema mở rộng và dữ liệu cũ chưa backfill**, nhưng không công bố trường mới như số liệu hoàn chỉnh khi còn NULL. Viết test công thức `net = gross - discount`, test nonnegative, kiểm tra tỷ lệ đủ dữ liệu và test timezone.

Build artifact đã kiểm thử, ghi image digest và code version. Chưa chạy backfill.

### 6.3. Bước B — Expand schema an toàn

Minh họa cú pháp SQL trên engine hỗ trợ `ADD COLUMNS`:

~~~sql
ALTER TABLE lakehouse.prod.silver.orders
ADD COLUMNS (
  discount_amount_vnd DECIMAL(18,2),
  net_amount_vnd DECIMAL(18,2)
);
~~~

Phải kiểm tra **trước/sau migration**: đúng bảng production, schema hiện tại, quyền ALTER, loại file/table và phiên bản schema đã đăng ký. Sau khi thêm, các dòng cũ có thể là NULL; đó là **trạng thái chuyển tiếp được ghi nhận**. Không lập tức áp constraint NOT NULL cho toàn bảng và không yêu cầu consumer mới SELECT trường chưa đầy đủ.

### 6.4. Bước C — Deploy writer mới cho dữ liệu phát sinh

Writer v2 nhận dữ liệu đơn và nguồn giảm giá tương ứng, tính:

~~~text
net_amount_vnd = gross_amount_vnd - discount_amount_vnd
~~~

Chỉ tính khi đầu vào đủ và hợp lệ. Writer nên ghi cả cột cũ và mới trong giai đoạn chuyển tiếp để reader cũ tiếp tục chạy. Ghi version/lineage, chạy smoke test trên bản ghi mới và đo tỷ lệ NULL cho từng lứa dữ liệu. Nếu source giảm giá đến muộn, giữ trạng thái chưa đủ dữ kiện hoặc dùng cơ chế sửa trễ có kiểm soát; không tự suy rằng giảm giá bằng 0.

### 6.5. Bước D — Backfill lịch sử theo partition

Trước tiên cố định input snapshot của bảng đơn và giảm giá. Kiểm tra `order_id` không bị nhân sau JOIN và `source_version` khớp; ghi staging candidate. Pseudocode SQL minh họa (cú pháp `MERGE` phụ thuộc engine):

~~~sql
-- Staging đã được kiểm tra UNIQUE(order_id), và lấy từ snapshot nguồn chốt.
-- Mỗi row có version của đơn đã dùng để tính kết quả.
MERGE INTO lakehouse.prod.silver.orders AS target
USING staging.orders_backfill_candidate AS src
ON target.order_id = src.order_id
WHEN MATCHED
  AND target.source_version = src.source_version
  AND target.business_date >= DATE '2026-12-01'
  AND target.business_date <  DATE '2026-12-08'
THEN UPDATE SET
  target.discount_amount_vnd = src.discount_amount_vnd,
  target.net_amount_vnd = src.net_amount_vnd;
~~~

`source_version` tránh ghi đè lên đơn đã được cập nhật mới hơn giữa lúc backfill đang chạy; **nhưng đây chưa đủ** nếu nguồn giảm giá có nhiều phiên bản độc lập. Khi discount thay đổi riêng, candidate cần mang `discount_source_version` hoặc event time/watermark có thẩm quyền và logic tương ứng. Các row không khớp version phải được **đếm và đối soát**, không coi đã xử lý.

Backfill từng ngày hoặc nhóm partition nhỏ, có checkpoint trạng thái từng phần; ghi `runId`, phạm vi, input/output snapshot ID, số dòng đủ điều kiện, số dòng MERGE, số dòng bị bỏ qua do version mismatch, số dòng thiếu nguồn và lỗi.

**Số liệu đối soát minh họa:**

| Chỉ số | Giá trị | Kết luận |
| --- | ---: | --- |
| Đơn trong phạm vi | 1.750.000 | Tập mục tiêu 7 ngày |
| Đơn có input giảm giá hợp lệ | 1.748.000 | Có thể tính ứng viên |
| Đơn thiếu input đáng tin | 2.000 | Phải sửa nguồn hoặc xử lý theo policy |
| Tỷ lệ đủ nguồn | 99,8857% | Chưa đạt yêu cầu nếu policy bắt buộc 100% |
| Số bản ghi còn NULL được phép sau cutover | 0 (giả định quality gate) | **Chưa thể cutover** khi 2.000 đơn chưa giải quyết |

Phép tính:

\[
\frac{1\,748\,000}{1\,750\,000}\times100\% \approx 99{,}8857\%;\qquad
\frac{2\,000}{1\,750\,000}\times100\% \approx 0{,}1143\%.
\]

Nếu còn 2.000 đơn chưa đủ dữ kiện, có thể hoàn thành **phần backfill hợp lệ** rồi báo trạng thái `PARTIAL_VALIDATED`, nhưng phải giữ consumer sử dụng logic cũ hoặc truy cập dataset mới dưới cờ “chưa đầy đủ” theo chính sách. Không đánh dấu `BACKFILL_ACCEPTED` nếu gate yêu cầu đủ 100%.

### 6.6. Bước E — Kiểm chứng và chuyển consumer

Kiểm tra ít nhất:

1. `COUNT(DISTINCT order_id)` bằng tổng dòng sau MERGE trong phạm vi (nếu mọi dòng phải có `order_id` không NULL), không có khóa trùng.
2. Với mỗi dòng đã hoàn thành, `net_amount_vnd = gross_amount_vnd - discount_amount_vnd`, `discount_amount_vnd >= 0` và `net_amount_vnd >= 0` theo quy tắc nghiệp vụ đã duyệt.
3. Không còn NULL bất thường trong khoảng phải backfill; những dòng thiếu nguồn được giải quyết và có bằng chứng.
4. Tổng doanh số theo ngày/trạng thái giữa candidate và Gold ở cùng snapshot khớp định nghĩa và ngưỡng đã duyệt; không so sánh “gross” với “net” rồi coi chênh lệch là lỗi.
5. Snapshot mới, lineage, job/run ID và phiên bản schema/contract được ghi nhận; báo cáo thử nghiệm/consumer contract test đạt.

Sau khi toàn bộ gate đạt, chuyển Gold/dbt và consumer sang `net_amount_vnd` theo lịch. Chỉ sau thời gian quan sát và deprecation hợp lý mới cân nhắc bỏ đường cũ (nếu thực sự không còn consumer). Đây là bước **contract** của schema migration.

## 7. Điều phối ba workflow mà vẫn tách trạng thái

~~~mermaid
flowchart TB
    S["Đánh giá tác động + consumer agreement"] --> T["CI code: lint, tests, build artifact"]
    S --> M["Schema migration: plan, approve, apply"]
    T --> G{"Code compatible với schema?"}
    M --> G
    G -->|Không| H["Dừng promotion"]
    G -->|Có| C["Deploy writer mới cho dữ liệu mới"]
    C --> N["Smoke tests + monitoring"]
    N --> B["Backfill workflow riêng"]
    B --> V{"Reconciliation + verification đạt?"}
    V -->|Không| F["Sửa nguồn, retry phạm vi lỗi, giữ consumer cũ"]
    F --> B
    V -->|Có| U["Cutover reader/dbt/BI"]
    U --> W["Theo dõi freshness, số liệu và dependency"]
    W --> D["Deprecate cấu trúc cũ sau xác nhận"]
~~~

Trạng thái kỹ thuật nên tách như sau:

| Code deployment | Schema migration | Backfill | Có được chuyển consumer mới? |
| --- | --- | --- | --- |
| Chưa triển khai | Chưa áp dụng | Chưa chạy | Không |
| Artifact v2 đã kiểm thử | Expand đã xác minh | Chưa chạy | Không, nếu consumer cần lịch sử |
| Writer v2 hoạt động | Expand đã xác minh | Đang chạy | Không nếu chưa đạt gate |
| Writer v2 hoạt động | Expand đã xác minh | Verified/Accepted | Có thể, sau consumer test và phê duyệt |
| Writer v2 lỗi | Expand còn tồn tại | Đã chạy một phần | Đánh giá rollback code và cô lập data; không tự rollback schema |

Đây là **cổng phụ thuộc** giữa các pipeline, không phải một script khổng lồ. Orchestrator có thể dùng dependency sensors, events hoặc trạng thái phát hành từ registry; mỗi công việc vẫn có cơ chế retry, audit và quyền riêng.

### 7.1. Tránh race condition giữa migration và job thường ngày

- Không cho writer mới ghi cột chưa được tạo; kiểm tra schema tại runtime.
- Không chạy migration thay đổi cấu trúc trong khi writer không chịu được schema mới; dùng bước tạm dừng/rolling migration hoặc schema compatibility đã thử.
- Không cho backfill overwrite dữ liệu streaming mới; dùng source version, khóa và vùng partition với chiến lược ghi nhất quán.
- Không cho consumer đọc dữ liệu dở dang: dùng view versioned, snapshot release pointer hoặc feature flag có kiểm soát.
- Không xóa cột cũ khi vẫn còn notebook, BI report hoặc scheduled job phụ thuộc.

## 8. Khi lỗi xảy ra: rollback cái gì?

| Lỗi xảy ra | Hành động trước mắt | Giới hạn và cách khôi phục |
| --- | --- | --- |
| Code v2 lỗi trước khi ghi dữ liệu mới | Dừng job lỗi, rollback artifact/feature flag nếu compatible | Xác nhận reader/writer cũ vẫn hỗ trợ schema hiện tại |
| Expand schema thêm cột nhưng writer mới chưa chạy | Dừng promotion, để cột nullable không gây hại nếu đã chứng minh tương thích | Không cần vội drop cột; ghi trạng thái migration |
| Migration lỗi giữa chừng | Dừng bước phụ thuộc, đọc schema thực tế và migration ledger | Không tự chạy DDL đảo chiều mà chưa biết tác động |
| Backfill ghi sai một ngày | Cô lập output, dừng cutover, xác định output snapshot/partition lỗi | Restore snapshot hoặc tính lại từ input chốt; kiểm tra quyền/time travel và hậu quả với consumer |
| Backfill bị retry và sinh duplicate | Ngăn phát hành, tìm duplicate/key collision | Sửa logic dedup/upsert, chạy lại trên staging rồi kiểm chứng |
| Code đã rollback nhưng bảng chứa dữ liệu mới | Đánh giá khả năng đọc của bản cũ, trạng thái tính toán đã ghi | Rollback code không tự phục hồi rows, phải điều tra data rollback |
| Consumer đã cutover rồi phát hiện sai số liệu | Dừng dùng chỉ tiêu mới, chuyển view/feature flag về bản đã xác minh nếu phù hợp | Khôi phục số liệu/Gold và thông báo ảnh hưởng; xem xét cache/export đã nhận |

**Data rollback không phải hành động không rủi ro.** Trả một bảng về snapshot cũ có thể làm mất các ghi hợp lệ sau thời điểm đó. Nếu cần phục hồi, cân nhắc tạo **bảng phục hồi riêng, đối chiếu delta và merge sửa có chọn lọc**, hoặc chạy lại từ input kiểm chứng, theo khả năng engine. Các hoạt động đã xuất ra ngoài lakehouse (CSV, BI extract, API response) cần kế hoạch thông báo/sửa riêng.

### 8.1. “Rollback” trong streaming

Streaming thường có checkpoint chứa offset/state và output đã commit. Đổi code có thể đổi schema state hoặc logic dedup khiến checkpoint cũ không còn tương thích. **Không xóa checkpoint để thử lại production**, vì có thể replay và ghi trùng hoặc mất trạng thái. Trước khi đổi phiên bản, xác nhận khả năng nâng cấp checkpoint, cơ chế savepoint/state migration (nếu nền tảng hỗ trợ), consumer offset và idempotency của sink. Nếu cần chạy song song, dùng checkpoint/sink tách biệt và kế hoạch cutover rõ ràng.

## 9. Bản thiết kế CI/CD và DataOps tham khảo

Ví dụ cấu trúc pipeline khai báo **vendor-neutral**:

~~~yaml
# Pseudocode workflow: không phải cú pháp chạy trực tiếp của GitHub Actions,
# GitLab CI hay Airflow.
pipelines:
  code_ci:
    triggers: [pull_request, main_branch]
    steps:
      - lint_spark_and_dbt
      - run_unit_tests
      - validate_contract_and_schema_compatibility
      - run_integration_tests
      - build_and_sign_immutable_artifact
    outputs: [artifact_digest, test_report]

  schema_migration:
    triggers: [approved_change_request]
    requires: [impact_review, migration_plan, rollback_assessment]
    steps:
      - inspect_live_schema
      - apply_expand_migration_idempotently
      - verify_schema_and_existing_reader_compatibility
    outputs: [migration_id, schema_version, verification_ref]

  code_deployment:
    requires: [artifact_digest, compatible_schema_verified]
    steps:
      - deploy_existing_artifact
      - smoke_test_new_writer
      - monitor_quality_and_freshness
    outputs: [deployed_artifact, runtime_health]

  backfill:
    triggers: [approved_backfill_plan]
    requires: [deployed_artifact, schema_version, frozen_input_refs]
    steps:
      - compute_staging_by_partition
      - validate_candidate_and_detect_conflicts
      - merge_or_publish_with_transaction
      - verify_published_snapshots
    outputs: [backfill_run_id, output_snapshot_ids, quality_report]

  consumer_cutover:
    requires: [accepted_backfill_report, consumer_tests_passed]
    steps:
      - switch_versioned_view_or_flag
      - verify_downstream_outputs
      - record_lineage_and_release_decision
~~~

Mỗi workflow nên có **least-privilege identity**: code CI chỉ cần build/test; schema migration được phép ALTER đúng tài sản; backfill được đọc/ghi đúng dataset/partition; consumer cutover có quyền thay view/flag đã phê duyệt. Không dùng một service account có quyền quản trị toàn bộ warehouse để làm mọi việc.

### 9.1. Bằng chứng triển khai cần lưu

Để phân biệt nguyên nhân sự cố, mỗi giai đoạn lưu:

| Chặng | Bằng chứng |
| --- | --- |
| CI | Commit, dependency lock, artifact digest, kết quả unit/integration/contract test |
| Schema | Migration ID, pre/post schema, approver, query/transaction ID, catalog version |
| Deploy | Environment, thời điểm, identity, artifact đang chạy, smoke test và canary metrics |
| Backfill | Scope, input snapshots, code/schema version, run ID, output snapshots, rows changed/skipped, quality checks |
| Consumer cutover | View/flag version, báo cáo đối chiếu, người chấp thuận, thời điểm và kiểm tra downstream |
| Incident/rollback | Trigger, phạm vi dữ liệu ảnh hưởng, quyết định, thao tác sửa, kiểm tra sau khôi phục |

Không đưa PII, credential hoặc toàn bộ payload dữ liệu vào CI logs. Metadata/bằng chứng cũng cần phân quyền và thời hạn lưu.

## 10. Thước đo vận hành và bộ tình huống kiểm thử

### 10.1. Các chỉ số

| Nhóm | Chỉ số | Cách dùng |
| --- | --- | --- |
| CI/deploy | Tỷ lệ build/test thành công, change failure rate, thời gian rollback mã | Phát hiện mã dễ gây sự cố |
| Schema | Số migration chưa xác minh, lỗi tương thích reader/writer, consumer còn dùng cột deprecated | Giảm rủi ro cutover |
| Backfill | Số partition đã xử lý/đã xác minh, rows skipped do version, độ lệch count/aggregate | Biết liệu lịch sử đã thực sự được sửa |
| Chất lượng | NULL sau migration, uniqueness violations, freshness, mức lệch chỉ tiêu | Cảnh báo dữ liệu chưa đủ điều kiện công bố |
| Vận hành | Latency nguồn, retry count, chi phí compute/I/O, lag của job streaming thường ngày | Không làm backfill chiếm hết tài nguyên |
| Truy vết | Tỷ lệ release có đủ code/schema/input/output snapshot references | Trả lời thay đổi nào tạo ra kết quả nào |

### 10.2. Kiểm thử tối thiểu

| Tình huống | Kết quả cần đạt |
| --- | --- |
| Deploy writer v2 khi schema vẫn ở S1 | Compatibility gate chặn trước khi job ghi sai |
| Thêm cột nullable, reader v1 chỉ đọc cột cũ | Reader cũ tiếp tục chạy trên schema mở rộng |
| Reader cũ kiểm tra schema exact hoặc dùng SELECT * theo vị trí | Test phát hiện không tương thích, không tuyên bố expand an toàn |
| Backfill chạy hai lần cùng input snapshot | Không sinh duplicate/không trừ tiền hai lần; kết quả bằng nhau |
| Discount nguồn bị thiếu cho một nhóm đơn | Đánh dấu thiếu dữ liệu, không tự dùng 0; consumer cutover bị chặn nếu gate yêu cầu đầy đủ |
| Streaming ghi một order phiên bản mới khi backfill đang chạy | Backfill không overwrite bản ghi mới, có log conflict |
| Schema migration DDL thành công nhưng ledger ghi lỗi | Runner đọc schema thực tế, đối soát và retry an toàn |
| Spark job kết thúc nhưng candidate có khóa trùng | Quality gate chặn publish dù job success |
| Quay lại code v1 trong thời gian còn cột v2 | Có kiểm tra schema compatibility; dữ liệu đã sửa vẫn được theo dõi riêng |
| Rollback một snapshot có ghi mới sau mốc cần phục hồi | Kế hoạch phát hiện dữ liệu hợp lệ có nguy cơ mất, chọn restore/merge phù hợp |
| Backfill đang chạy thì source snapshot đổi | Không dùng lẫn phiên bản dữ liệu; chạy mới có manifest riêng |
| Chuyển Gold sang logic mới trước khi backfill xong | Consumer gate từ chối; dashboard không nhận kết quả chưa đủ |

## 11. Bài tập thiết kế và gợi ý tự đối chiếu

### Đề bài

Hệ thống Data Engineering dùng Spark xử lý event đơn hàng, bảng `silver.orders` lưu ở lakehouse và dbt dựng `gold.sales_daily`. Bảng Silver đang có `order_id`, `business_date`, `gross_amount_vnd`, `source_version`; đội cần thêm `discount_amount_vnd` và `net_amount_vnd = gross_amount_vnd - discount_amount_vnd`, trước hoàn tiền. Báo cáo mới cần 7 ngày dữ liệu từ **01/12/2026 đến hết 07/12/2026** (Asia/Ho_Chi_Minh). Có **250.000 đơn/ngày**; trong snapshot đầu vào đã chốt, **2.000 đơn chưa có số tiền giảm giá đáng tin**. Writer streaming vẫn có thể cập nhật đơn trong khi backfill chạy. Cơ chế lưu trữ hỗ trợ transaction/snapshot, nhưng chưa xác định có thể restore toàn bộ production an toàn khi nhiều writer chạy đồng thời hay không.

Hãy thiết kế:

1. **Ba workflow độc lập** cần triển khai, mỗi workflow nêu input, output, người/nhóm phê duyệt và điều kiện hoàn thành.
2. Thứ tự **expand → deploy → backfill → consumer cutover → contract**, phân tích reader/writer nào phải tương thích ở từng bước.
3. Hai biện pháp tránh backfill cũ ghi đè phiên bản đơn mới, cùng cách xử lý 2.000 đơn thiếu nguồn.
4. Các cổng kiểm tra cần có trước khi bật báo cáo Gold mới. Tính số đơn đủ điều kiện và tỷ lệ còn thiếu.
5. Nếu Spark v2 có lỗi sau khi schema đã expand và một số partition đã backfill, chỉ ra phần nào có thể rollback bằng code, phần nào cần sửa dữ liệu/snapshot riêng.

### Gợi ý tự đối chiếu

- **Code release** sản sinh artifact, kiểm tra compatibility và smoke test writer mới; **schema migration** kiểm chứng cột mới nullable và reader cũ còn chạy; **backfill** có input snapshot, phạm vi/partition, idempotency, quality report và output snapshot riêng.
- Không chuyển consumer khi lịch sử còn NULL chưa giải quyết. Khi thay đổi ngữ nghĩa tiền, data contract và consumer test cần xác nhận; không lấy `COALESCE(discount, 0)` làm đường tắt.
- Hai biện pháp là dùng **source_version condition** trong MERGE và **cô lập/cấp phát quyền ghi theo partition hoặc snapshot**; với discount thay đổi độc lập cần thêm version/offset của chính nguồn discount.
- Tổng mục tiêu: \(7 \times 250.000 = 1.750.000\) đơn. Đủ nguồn: \(1.750.000 - 2.000 = 1.748.000\) đơn; tỷ lệ chưa đủ \(\approx 0{,}1143\%\). Nếu gate yêu cầu 100% thì trạng thái vẫn chờ khắc phục.
- Rollback artifact Spark là **một việc riêng**; schema expand có thể tiếp tục tồn tại ở dạng compatible; các partition đã UPDATE cần kiểm chứng hoặc phục hồi theo snapshot/logic tính lại, có bảo vệ những ghi mới hợp lệ. Không tự chạy `DROP COLUMN` hoặc restore toàn bảng khi chưa đánh giá consumer và concurrent writers.

## 12. Danh sách kiểm tra trước khi chấp thuận phát hành

1. Đã xác định rõ thay đổi thuộc **code, schema hay data**, với version/run ID và quyền thực thi riêng?
2. Đã xác minh **backward/forward compatibility** giữa reader/writer đang chạy và phiên bản mới?
3. Migration có preconditions, postconditions, evidence và cơ chế retry an toàn?
4. Backfill có input snapshot, phạm vi ngày/partition, idempotency, kiểm soát dữ liệu đến muộn và test chất lượng?
5. Consumer chỉ được cutover sau khi **data gate** và kiểm tra kết quả trên snapshot đã publish đạt?
6. Có phân biệt **rollback code**, **sửa schema** và **khôi phục dữ liệu**, bao gồm các ghi hợp lệ sau điểm restore?
7. CI/CD có bảo vệ secret, tách quyền workflow, ghi audit và đo ảnh hưởng lên pipeline thường ngày?
8. Catalog, data contract, lineage, tài liệu và người tiêu thụ dữ liệu đã được thông báo và cập nhật?

**Điểm cần ghi nhớ:** tách triển khai mã, migration schema và tái xử lý dữ liệu là cách kiểm soát ba dạng tác động khác nhau trong hệ thống Data Engineering. Cần **đồng bộ bằng compatibility gates, phiên bản dữ liệu, kiểm chứng kết quả và kế hoạch cutover**, trong khi mỗi thay đổi vẫn có lịch chạy, bằng chứng và phương án khôi phục riêng. Khi triển khai như vậy, một lỗi code không mặc nhiên gây backfill ngoài ý muốn, một cột mới không tự phá consumer cũ và một job “thành công” không che giấu dữ liệu lịch sử chưa đúng.
