# PII trong dataset

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **PII (Personally Identifiable Information)** và phân biệt **định danh trực tiếp, định danh gián tiếp, quasi-identifier, dữ liệu nhạy cảm, dữ liệu dẫn xuất và bí mật xác thực** trong môi trường analytics và AI.
- Nhận diện PII ở mức **dataset, cột, dòng, giá trị tự do, metadata và kết quả suy luận**, kể cả khi dataset không chứa họ tên hoặc email rõ ràng.
- Thiết kế **data inventory, lineage, classification và purpose binding** cho các bước ingestion, ETL/ELT, data lake, warehouse, BI, notebook, feature store, training/evaluation dataset, vector store, model artifacts và exports.
- Áp dụng **data minimization**: loại cột không cần, hạn chế dòng, giới hạn khoảng thời gian, giảm độ chính xác, tổng hợp, tránh join không có mục đích, giảm bản sao và thay dữ liệu thật bằng synthetic khi phù hợp.
- Phân biệt **masking, redaction, pseudonymization, tokenization, hashing/HMAC, aggregation, anonymization và differential privacy** cùng những giới hạn bảo vệ thực tế.
- Xác định các rủi ro **re-identification, linkage, membership inference, model inversion, memorization, attribute inference** và suy luận từ nhóm nhỏ/kết quả truy vấn.
- Thiết kế **dataset access contract** theo principal, tenant, purpose, region, dataset version, trường, hàng, thao tác, thời hạn và recipient; áp dụng RBAC/ABAC và kiểm soát cả các bản đã export.
- Thiết kế **retention, deletion, correction, reclassification và downstream propagation** khi dữ liệu nguồn thay đổi hoặc hết mục đích, không tự tuyên bố model đã “quên” nếu thiếu bằng chứng.
- Viết ví dụ minh họa **SQL, Python, YAML, JSON Schema**, kiểm thử synthetic canary, kiểm tra schema drift, train/test leakage và cross-tenant exposure.
- Lập **audit/evidence, incident response, metrics và checklist** để xử lý PII trong pipeline analytics/AI từ đầu đến cuối.

Bài thuộc chương **Analytics và AI**, trong mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới purpose và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Với dataset phục vụ analytics/AI, rủi ro không dừng ở việc lưu hồ sơ gốc: **join, feature engineering, embedding, báo cáo, notebook và mô hình có thể tạo ra bản dẫn xuất hoặc tín hiệu nhận diện mới**. Vì vậy cần quản trị cả **dữ liệu gốc, dữ liệu biến đổi, người truy cập và vòng đời đầu ra**.

## 1. Dataset có PII là gì?

**Dataset** là tập dữ liệu được quản lý như một tài sản: có schema, định danh, phiên bản, nguồn, owner, purpose, quyền truy cập, nơi lưu, thời hạn giữ và các bản sao/dẫn xuất. Nó có thể là:

- Bảng quan hệ hoặc view trong data warehouse.
- File CSV/JSON/Parquet/Avro trong data lake.
- Dataframe trong notebook hoặc memory của một job.
- Tập sự kiện clickstream, telemetry hoặc support tickets.
- Feature table, feature vectors hoặc training examples.
- Tập test/evaluation/prompt-response của AI.
- Embeddings, vector index, RAG chunks, retrieval metadata.
- Report, dashboard, bảng tổng hợp hoặc model output.
- Một archive, snapshot hoặc dataset ở nhà cung cấp bên ngoài.

Dataset được xem là **có PII** khi chứa thông tin có thể nhận diện hoặc liên kết tới cá nhân theo ngữ cảnh và dữ liệu sẵn có, không chỉ khi có cột tên `full_name` hay `email`.

### Ví dụ

Giả sử bảng:

| record_ref | city | age | visit_time | purchase_category |
| --- | --- | --- | --- | --- |
| r-01 | C1 | 28 | 2026-11-20 08:21 | healthcare |
| r-02 | C1 | 29 | 2026-11-21 09:10 | grocery |
| r-03 | C2 | 47 | 2026-11-22 18:30 | transport |

Không có tên, số điện thoại hay email. Tuy nhiên, **thành phố + tuổi + thời điểm chi tiết + hành vi hiếm** có thể liên kết với dữ liệu bên ngoài hoặc hệ nguồn, đặc biệt khi một nhóm rất nhỏ. Dataset không tự trở thành anonymous chỉ vì đã loại bỏ cột `customer_id`.

## 2. Phân biệt PII trực tiếp, gián tiếp và dữ liệu suy ra

| Nhóm | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Direct identifier** | Họ tên kèm ngữ cảnh, email, số điện thoại, số giấy tờ | Có thể định danh trực tiếp |
| **Pseudonymous identifier** | customer_ref, token, loyalty ID, device ID | Có thể tra mapping hoặc liên kết qua các bảng |
| **Quasi-identifier** | Tuổi, nghề, mã vùng, thời điểm, vị trí | Kết hợp nhiều thuộc tính có thể nhận diện |
| **Sensitive attribute** | Tình trạng sức khỏe, hành vi tài chính, nội dung riêng tư | Rủi ro cao khi liên kết tới người |
| **Free text/unstructured** | Support note, search query, OCR, prompt | Có thể chứa PII không nằm trong schema |
| **Biometric/location signal** | Ảnh khuôn mặt, voice embedding, tọa độ chi tiết | Có thể nhận diện hoặc theo dõi |
| **Derived features** | Risk score, churn prediction, purchase embeddings | Có thể liên kết người hoặc tiết lộ thuộc tính |
| **Graph relationships** | Quan hệ liên hệ, giao dịch, household | Có thể nhận diện qua cấu trúc dù thiếu tên |
| **Model/evaluation output** | Dự đoán, ranking, explanation, memorized text | Có thể lộ nội dung từ training/eval |
| **Secrets** | API keys, session tokens, passwords | Không nhất thiết là PII nhưng phải được loại hoặc bảo vệ riêng |

### PII là khái niệm có ngữ cảnh

Một mã `subject-7QK` vô nghĩa với người ngoài có thể vẫn là PII khi hệ feature store giữ bảng ánh xạ `subject_ref → customer account`. Một tọa độ thưa thớt có thể trở thành định danh nếu kết hợp với thời gian và dữ liệu công khai. Ngược lại, **không phải bất kỳ số nguyên nào cũng là PII**; cần xem khả năng liên kết, mục đích, chủ thể và dữ liệu khác mà tác nhân có thể tiếp cận.

Trong tài liệu này, **PII** là thuật ngữ kỹ thuật tổng quát; phạm vi “dữ liệu cá nhân” hoặc dữ liệu nhạy cảm phải được đối chiếu với quy định, hợp đồng và chính sách áp dụng, không suy ra một danh sách pháp lý duy nhất cho mọi nơi.

## 3. Vì sao analytics và AI làm tăng rủi ro PII?

Một database nghiệp vụ có thể giới hạn API chỉ trả ba trường, nhưng pipeline analytics có xu hướng sao chép nhiều bảng, hợp nhất, giữ lịch sử và mở quyền cho SQL/notebook.

Những cơ chế làm tăng rủi ro:

1. **Data replication:** raw data sang lake, warehouse, dev/staging và BI.
2. **Schema widening:** ETL dùng `SELECT *` hoặc dump toàn JSON payload.
3. **Join/linkage:** nhiều bảng riêng lẻ ít nhạy cảm trở thành tập dễ nhận diện.
4. **Historical snapshots:** dữ liệu đã xóa ở nguồn vẫn có trong snapshot.
5. **Feature engineering:** sinh các thuộc tính có khả năng suy luận về cá nhân.
6. **Notebook outputs:** dataframe preview, HTML, checkpoint và artifact lưu raw.
7. **Training/evaluation copies:** dữ liệu được đóng gói thành dataset version mới.
8. **Provider egress:** input đi tới dịch vụ label, model, embedding hoặc analytics.
9. **RAG/vector stores:** text chunk và metadata vẫn có thể truy xuất.
10. **Model-related leakage:** memorization, inference hoặc debug traces.
11. **BI small groups:** aggregate tiết lộ thông tin nhóm có rất ít người.
12. **Exports:** CSV/PDF/Parquet tải xuống thường vượt kiểm soát read-time.

### Một ví dụ điển hình

Team muốn đo “thời gian xử lý xác minh giấy tờ trung bình theo ngày”, nhưng sao chép toàn ảnh giấy tờ, OCR text, tên, email và prompt vào data lake. Phần lớn những trường đó **không cần** cho KPI này. Dataset analytics phù hợp có thể chỉ cần `day`, `verification_stage`, `duration_bucket` và số lượng, kèm kiểm tra nguy cơ suy luận từ nhóm nhỏ.

**Câu hỏi đầu tiên không phải “mask email thế nào?” mà là “vì sao email phải vào dataset?”**

## 4. Vòng đời PII qua analytics và AI

```mermaid
flowchart TD
  SRC["Ứng dụng nguồn: hồ sơ, ticket, tài liệu"] --> ING["Ingest / CDC / batch / events"]
  ING --> RAW["Raw/landing zone"]
  RAW --> CUR["Curation: projection, filtering, minimization"]
  CUR --> WH["Warehouse / BI"]
  CUR --> FEAT["Feature store / ML dataset"]
  CUR --> TEXT["OCR / text chunks / RAG"]
  WH --> DASH["Dashboard / report / CSV"]
  FEAT --> TRAIN["Training / evaluation / experiment tracking"]
  TRAIN --> MODEL["Model artifact / inference"]
  TEXT --> VECTOR["Embedding / vector index"]
  VECTOR --> RET["Retrieval / prompt / response"]
  RAW --> LOG["Logs / notebook outputs / CI artifacts"]
  TRAIN --> LOG
  MODEL --> LOG
  DASH --> EXP["External recipient"]
  RET --> EXP
  RAW --> BACK["Snapshot / backup / archive"]
  WH --> BACK
  P["Classification + purpose + retention policy"] -.-> ING
  P -.-> CUR
  P -.-> TRAIN
  P -.-> RET
  P -.-> EXP
  DEL["Deletion/consent/rights/hold decisions"] -.-> RAW
  DEL -.-> WH
  DEL -.-> FEAT
  DEL -.-> TEXT
  DEL -.-> TRAIN
  DEL -.-> BACK
```

**Mỗi mũi tên tạo bản sao, thay đổi quyền hoặc biến đổi nội dung cần được xem xét.** Nếu một bản không còn liên kết với nguồn, sau này rất khó xử lý correction, retention hoặc deletion theo phạm vi.

### Một asset inventory tối thiểu

| Field | Vai trò |
| --- | --- |
| `dataset_ref`, `dataset_version` | Tập dữ liệu và revision |
| `owner_ref`, `steward_ref` | Trách nhiệm chính sách và kỹ thuật |
| `source_asset_refs` | Hệ nguồn và versions |
| `processing_activity_ref` | Purpose chính xác |
| `classification_ref` | Nhãn dữ liệu/nhạy cảm |
| `field_classification_map_ref` | Nhãn tới từng field/feature |
| `subject_scope_ref`, `tenant_scope_ref` | Phạm vi chủ thể/tenant |
| `schema_contract_ref` | Schema được duyệt |
| `transformation_version` | Cách sinh dataset |
| `recipient_refs` | Kho/vender/người nhận tiếp theo |
| `storage_location_refs` | Region, lake, bucket, warehouse |
| `retention_policy_ref` | Trigger, thời hạn và hold |
| `deletion_lineage_ref` | Các bản dẫn xuất phải đối soát |
| `access_policy_ref` | Read/export/train/infer entitlement |
| `last_verified_at` | Mốc kiểm chứng |

Một ID “ẩn danh” trong inventory vẫn có thể giúp liên kết subject. Registry phải có quyền/retention riêng và không chứa raw hồ sơ chỉ để tiện tra cứu.

## 5. Câu hỏi thiết kế trước khi tạo dataset

Trước khi chạy một job phân tích/AI, trả lời:

1. **Business question:** cần giải quyết vấn đề nào, metric/ML outcome nào?
2. **Purpose:** có được phê duyệt cho nhóm dữ liệu và hành vi này không?
3. **Need-to-have fields:** từng cột cần thiết thế nào?
4. **Rows/subjects:** cần dữ liệu của ai, tenants nào?
5. **Time window:** cần bao nhiêu lịch sử, tại granularity nào?
6. **Output:** aggregate/statistic, prediction hay bản cấp cá nhân?
7. **Destination:** xử lý nội bộ hay export qua AI/analytics provider?
8. **Access:** ai được query, train, export, debug, download?
9. **Derived copies:** notebook, feature store, cache, artifacts sinh ra ở đâu?
10. **Retention:** dataset và mỗi bản copy hết hạn theo sự kiện nào?
11. **Revoke/delete/correction:** khi nguồn đổi, xử lý version cũ ra sao?
12. **Evidence:** chứng minh đúng field/row/scope bằng cách nào?

### Ví dụ bài toán KPI

**Yêu cầu:** đo tỷ lệ hồ sơ xác minh hoàn tất mỗi ngày theo kênh.

**Không nên bắt đầu:** export bảng người dùng `SELECT *` cộng ảnh và OCR.

**Có thể bắt đầu:** dataset aggregate từ event trạng thái, `day`, `channel_code`, `total_cases`, `verified_cases`, có kiểm soát nhóm nhỏ, tenant và processing purpose. Nếu cần phân tích từng hồ sơ để sửa lỗi, tạo **workflow truy cập hạn chế riêng**, không mở rộng dataset KPI cho tất cả analyst.

## 6. Thiết kế phân loại dữ liệu ở mức cột, hàng và tập

Dataset có thể chứa hỗn hợp:

- Cột `country_code` tương đối ít nhạy cảm trong một số ngữ cảnh.
- Cột `email` là định danh trực tiếp.
- Cột `customer_ref` là pseudonymous link.
- Cột `complaint_text` có thể chứa bệnh án hoặc số giấy tờ.
- Cột `risk_score` là inferred attribute có thể gây ảnh hưởng cá nhân.
- Một dòng kết hợp nhiều features trở nên dễ nhận diện.
- Một bảng tổng hợp ở cấp huyện có nhóm chỉ một cá nhân.

### Quy tắc phân loại

**Classification của dataset không chỉ là “max nhãn của tên cột”.** Cần xem nội dung thực, dòng/nhóm, tính liên kết, mapping có sẵn, mục đích và recipient. Một bảng chỉ chứa số liệu tổng hợp vẫn có nguy cơ **disclosure bởi small cells**.

| Tầng | Ví dụ nhãn/quy tắc | Control |
| --- | --- | --- |
| Source asset | `RESTRICTED_IDENTITY` | Giới hạn ingestion/use |
| Column | `DIRECT_IDENTIFIER` | Omit/mask/restrict |
| Row | Tenant/subject entitlement | Row-level filtering |
| Derived feature | `INFERRED_SENSITIVE` | Reclassification, purpose-bound access |
| Dataset | `RESTRICTED_ANALYTICS` | Protected storage/processor approval |
| Output | `AGGREGATED_REVIEW_REQUIRED` | Small-group disclosure checks |
| Model output | `PERSON_LEVEL_PREDICTION` | Inference authorization, logging policy |

**Nếu classification thay đổi ở nguồn, không tự giả định mọi bản train/eval/cache đã cập nhật.** Cần events, lineage và verification theo từng target.

## 7. Purpose binding và nguyên tắc dùng đúng mục đích

Một dataset “hợp lệ để báo cáo vận hành” không mặc nhiên hợp lệ cho:

- Huấn luyện mô hình dự đoán hành vi cá nhân.
- Chia sẻ cho một processor mới.
- Dùng thử một foundation model bên ngoài.
- Tạo một biểu đồ công khai có nhóm nhỏ.
- Gắn identity với quảng cáo/cá nhân hóa.
- Lưu mãi trong notebook debug.
- Chạy mô hình chấm điểm có tác động tới một cá nhân.

**Purpose binding** nên thể hiện bằng reference tới processing activity được duyệt, allowed operations và recipients. Quyết định dùng dữ liệu phải dựa trên căn cứ áp dụng, chính sách tổ chức và review có thẩm quyền; không tự giả định “dùng cho analytics/AI” là mục đích đủ cụ thể.

### Ví dụ decision matrix

| Yêu cầu | Quyết định có thể phù hợp |
| --- | --- |
| Tính số ca hoàn tất theo ngày | Cho phép aggregate có kiểm nhóm nhỏ |
| Dò lỗi của một case cụ thể | Truy cập có phân quyền, audit và thời hạn |
| Export raw PII cho đội phân tích không có need-to-know | Từ chối hoặc thiết kế lại |
| Dùng dataset KPI để train model cá nhân mới | Review mục đích/căn cứ, không tái dùng mặc định |
| Chuyển training data sang vendor chưa duyệt | Chặn tới khi có contract/security/privacy review |
| Giữ snapshot raw vô hạn để “nghiên cứu sau” | Không phù hợp nếu thiếu purpose và retention |
| Dùng synthetic fixtures để test pipeline | Ưu tiên khi đáp ứng yêu cầu kiểm thử |

## 8. Lọc dữ liệu trước khi copy vào lake/warehouse

Trong kiến trúc batch/ETL, hạn chế **từ nơi gần nguồn nhất**:

1. Xác định fields allowlist theo use case.
2. Chọn rows/tenants đã được duyệt.
3. Chọn event-time window.
4. Loại free-text/image nếu không cần.
5. Giảm độ chính xác của timestamp/vị trí/tuổi khi phù hợp.
6. Không mang secret/authentication data vào landing zone.
7. Giữ version/lineage metadata cần thiết ở vùng hạn chế, không kèm raw.
8. Xác minh output schema và field counts.
9. Đảm bảo sink/processor/region được duyệt.
10. Dọn bản trung gian của job theo TTL riêng.

### So sánh

**Không nên:**

```sql
-- Anti-pattern: sao chép toàn dữ liệu vào bảng analytics.
CREATE TABLE analytics_raw_copy AS
SELECT *
FROM identity_verification_documents;
```

**Tốt hơn khi mục tiêu chỉ là KPI theo ngày:**

```sql
-- Minh họa SQL tổng quát: hàm DATE và cú pháp phụ thuộc engine.
SELECT
    tenant_id,
    CAST(completed_at AS DATE) AS completion_day,
    verification_channel_code,
    COUNT(*) AS case_count,
    SUM(CASE WHEN status = 'VERIFIED' THEN 1 ELSE 0 END)
      AS verified_count
FROM verification_events
WHERE tenant_id = :authorized_tenant_id
  AND completed_at >= :authorized_from
  AND completed_at < :authorized_to
  AND processing_activity_code = 'APPROVED_KPI'
GROUP BY
    tenant_id,
    CAST(completed_at AS DATE),
    verification_channel_code;
```

Lưu ý: SQL có thể tổng hợp nhưng **chưa xử lý nguy cơ nhóm nhỏ, tenant scoping ở nơi xuất báo cáo, và việc source purpose/authorizations có thật**. `:authorized_tenant_id` phải được backend xác minh từ actor, không tin client tự gửi. Không log bind values hoặc raw câu truy vấn có identifiers.

### Hạn chế dữ liệu ngay cả khi analytics query chỉ dùng aggregate

Nếu raw copy `SELECT *` đã được tải vào lake rồi mới aggregate, mục tiêu minimization **chưa đạt**: dữ liệu thừa đã xuất hiện ở landing zone và backups. Cần thiết kế selective ingestion hoặc restricted raw zone có căn cứ, thời hạn và quyền rõ.

## 9. Quasi-identifiers và tấn công liên kết

Một cột riêng như `birth_year` không đủ nhận diện nhiều người. Nhưng tổ hợp với `postal_area`, `visit_timestamp` và `occupation` có thể thu hẹp mạnh tập người.

### Thí dụ tư duy

Dataset A:

```text
age_band=30-39, district=ZONE-7, visit_date=2026-11-18
```

Dataset B (có quyền khác):

```text
public_event_attendee, district=ZONE-7, same date
```

Nếu một người có kiến thức bên ngoài có thể liên kết, dataset A **không tự anonymous**, dù không có ID. Rủi ro phụ thuộc vào độ hiếm, nguồn đối chiếu, thời điểm và quyền tác nhân.

### Cách giảm rủi ro

- Loại columns chưa cần cho business question.
- Generalize theo `age_band` thay tuổi chính xác.
- Làm tròn thời gian theo ngày/tuần khi đủ.
- Dùng vùng địa lý rộng hơn nếu hợp mục đích.
- Tránh stable join keys giữa nhiều datasets.
- Giới hạn khả năng join tùy ý và dataset exports.
- Đánh giá small groups và các phép truy vấn lặp.
- Kiểm output của analyst notebook/dashboard.
- Phân loại lại sau feature engineering.

**Giảm độ chi tiết không bảo đảm ẩn danh tuyệt đối**. Phải đánh giá theo threat model, tập dữ liệu đối chiếu và phép suy luận khả dĩ.

## 10. Join mở rộng bề mặt định danh

Hai dataset độc lập có thể có classification thấp, nhưng một `JOIN` tạo thành tổ hợp có thông tin nhạy cảm:

```sql
-- Anti-pattern: join toàn dữ liệu cá nhân để "tiện khám phá".
SELECT *
FROM purchase_events p
JOIN customer_profiles c
  ON p.customer_ref = c.customer_ref
JOIN support_notes s
  ON c.customer_ref = s.customer_ref;
```

Rủi ro:

- Tăng số fields và mức liên kết.
- Hợp nhất nhiều processing purposes.
- Lộ free text, history và hành vi hiếm.
- Tạo result cache/notebook output có PII.
- Khi export CSV, không còn kiểm quyền query thời gian thực.
- Nếu duplicate keys, one-to-many join làm nhân bản dữ liệu người dùng.

### Join contract

Định nghĩa `join_ref` hoặc purpose-bound view: những bảng/fields nào, actor nào, mục tiêu, tenant boundary, cardinality và output label. Một join hợp lệ về SQL chưa chắc được phép về xử lý dữ liệu.

### Avoid cross-tenant leaks

Không cho phép join chỉ trên `customer_id` khi ID có thể trùng giữa tenants. Join cần tenant scoping hoặc key design được chứng minh unique tương ứng, và backend authorizations. RLS ở source không tự bảo vệ dữ liệu đã export sang file/nền tảng khác.

## 11. Pseudonymization và tokenization ở dataset

**Pseudonymization** thay direct identifiers bằng references/tokens nhưng vẫn cho phép nhận diện qua mapping hoặc linkage. Nó giúp giảm lộ trực tiếp, nhưng **không tự biến dataset thành anonymous**.

### Thiết kế tokenization

- Mapping vault tách khỏi dataset dành cho analyst.
- Access chỉ cấp cho tác vụ có mục đích cần tra ngược.
- Token namespace phân tách theo tenant/purpose nếu phù hợp.
- Không dùng email/phone đã hash trần làm token toàn cầu.
- Rotation và linkability cần thiết được quy định trước.
- Audit mọi detokenization và bulk export.
- Mapping có retention và deletion logic riêng.
- Không sử dụng token làm “mật khẩu” hay credential.
- Kiểm dataset vẫn có quasi-identifiers và inferred sensitive features.

### Ví dụ dataset sau tách mapping

| analyst_subject_ref | event_day | failure_category | duration_bucket |
| --- | --- | --- | --- |
| subject-demo-1 | 2026-11-20 | TIMEOUT | 0–2s |
| subject-demo-2 | 2026-11-21 | VALIDATION | 2–5s |

Nếu use case chỉ cần aggregate, vẫn nên xem **có cần `analyst_subject_ref` hay không**. Token không làm một field không cần thiết trở thành “nên giữ”.

## 12. Hashing/HMAC không tự giải quyết PII

Các anti-pattern:

- `SHA256(email)` ở mọi dataset khiến cùng email cho cùng digest, dễ join.
- `SHA256(phone)` có thể bị dictionary guessing vì miền giá trị hạn chế.
- Dùng một global salt để tạo stable ID xuyên nhiều hệ, tạo tracking không mong muốn.
- Log raw PII trước khi hash; bản nguồn vẫn có ở logs.
- Lưu key/salt có thể tra ngược cùng dataset.
- Cho analytics team quyền dùng mapping/fingerprint để dò từng người.

### Khi thật sự cần correlation

Có thể dùng **HMAC có khóa bí mật**, giới hạn namespace/tenant/purpose và thời hạn, key trong KMS/HSM theo thiết kế, nhưng vẫn phải đánh giá linkability, key compromise và việc có cần một định danh ổn định hay không. Đây là **biện pháp giảm rủi ro**, không phải tuyên bố dữ liệu đã anonymous.

Nếu mục tiêu chỉ là số đếm theo ngày, **đừng tạo fingerprint cho từng subject**.

## 13. Masking, redaction và generalization ở analytics

| Biện pháp | Tác dụng | Giới hạn |
| --- | --- | --- |
| **Column omission** | Field không xuất vào dataset | Phải kiểm copy/raw staging khác |
| **Row filtering** | Giảm tập chủ thể/tenant | Cần kiểm quyền và query boundary |
| **Suppression** | Ẩn nhóm/cell có rủi ro | Có thể bị suy ra qua tổng/queries khác |
| **Coarsening/bucketing** | Giảm precision tuổi, thời gian, vị trí | Quasi-identifier vẫn có thể hiếm |
| **Partial masking** | Che một phần string | Phần còn lại vẫn linkable |
| **Redaction** | Thay raw bằng placeholder | Raw có thể còn ở source/processor |
| **Tokenization** | Tách identity khỏi dataset | Mapping vault vẫn là dữ liệu nhạy cảm |
| **Aggregation** | Đếm/trung bình ở cấp nhóm | Small cells và differencing có thể lộ |
| **Noise injection** | Làm kết quả bớt chính xác để giảm suy luận | Cần thiết kế/đánh giá độ nhiễu |
| **Synthetic generation** | Dùng dữ liệu tạo thay raw | Có nguy cơ memorization và utility/privacy trade-off |
| **Differential privacy** | Bảo đảm toán học có điều kiện cho cơ chế | Phụ thuộc threat model, epsilon/delta, composition |

Đừng đặt tên function `anonymize()` chỉ vì nó bỏ email hoặc thay ID. Một **đánh giá re-identification risk** và điều kiện áp dụng phải đi kèm bất kỳ kết luận “anonymous” nào.

## 14. Grouping, small cells và differencing attacks

Ngay cả bảng chỉ có `COUNT(*)` cũng có thể tiết lộ thông tin nếu:

- Nhóm có một hoặc hai người.
- Người quan sát biết trước danh sách thành viên nhóm.
- Hai truy vấn khác nhau chỉ khác một filter, cho phép trừ hai số.
- Dataset cập nhật theo thời gian và dashboard xuất nhiều snapshots.
- Analyst có thể tùy ý drill down/filter.
- Có nhiều bảng tổng hợp chồng lấn và thông tin công khai.

### Ví dụ

Bảng:

| district | rare_case_count |
| --- | --- |
| ZONE-A | 1 |
| ZONE-B | 20 |

Nếu ai đó biết đúng một người ở ZONE-A thuộc cohort phân tích, `rare_case_count=1` có thể làm lộ thuộc tính nhạy cảm. Việc giấu tên chưa đủ.

### Những cách giảm rủi ro

- Chỉ xuất cohorts đạt ngưỡng được duyệt.
- Kết hợp nhóm nhỏ với nhóm khác khi phù hợp.
- Hạn drill-down và số truy vấn linh hoạt.
- Bảo vệ complementary totals để tránh phép trừ.
- Làm tròn/bucket và cân nhắc noise thích hợp.
- Review publication/recipient khác internal dashboards.
- Không công bố “zero risk” chỉ nhờ threshold.

**Ngưỡng small-cell phải được xác định theo bối cảnh**, không có một con số tự động đủ an toàn cho mọi dataset.

## 15. k-anonymity và các giới hạn

**k-anonymity** trong mô hình đơn giản yêu cầu mỗi tổ hợp quasi-identifiers xuất hiện trong ít nhất `k` records trong bảng đã đánh giá. Kỹ thuật này giúp xem xét một kiểu rủi ro liên kết, nhưng có giới hạn:

- Các records cùng nhóm có thể chia sẻ một sensitive attribute, gây **homogeneity attack**.
- Một adversary có background knowledge có thể suy luận thêm.
- Multiple releases/temporal updates tạo linkage.
- Không tự bảo vệ trước membership inference trong mọi bối cảnh.
- Không bảo đảm model trained trên dataset không memorization.
- Chọn quasi-identifiers thiếu làm kết luận sai.
- Một nhóm có k bản ghi nhưng chỉ một người nếu records lặp theo subject.
- Utility có thể giảm mạnh khi generalize.

**k-anonymity không phải một “nút ẩn danh”**. Cần xem l-diversity/t-closeness hoặc phương pháp khác khi phù hợp, nhưng không có công thức duy nhất bảo vệ mọi đe dọa hoặc thay phép đánh giá dữ liệu/căn cứ xử lý.

### Câu hỏi đúng

- Quasi-identifiers nào thực sự quan sát được?
- Đơn vị cần bảo vệ là **row, subject hay household**?
- Có dataset công khai/processor data nào có thể join?
- Báo cáo được phát nhiều lần theo thời gian không?
- Người dùng có thể query tùy ý không?

## 16. Differential privacy: không phải cứ thêm noise là đạt

**Differential privacy (DP)** định nghĩa cách phân phối output thay đổi có giới hạn khi dữ liệu một đơn vị đóng góp thay đổi, theo **adjacency definition** cụ thể và tham số bảo đảm (thường ký hiệu `ε`, đôi khi `δ`). Nó thường hữu ích cho thống kê aggregate hoặc huấn luyện theo phương pháp phù hợp.

### Điều DP không tự làm

- Không tự làm raw source bị xóa.
- Không bảo vệ copy ở logs, exports, notebook nếu vẫn dùng raw ngoài cơ chế.
- Không thay rights/processing-purpose review.
- Không biến mọi output model thành an toàn khi implementation sai.
- Không vô hiệu hóa rủi ro khi **privacy budget/composition** bị bỏ qua.
- Không chỉ là thêm một lượng Gaussian noise tùy ý vào bảng và gọi “DP”.
- Không giải quyết hoàn toàn fairness, utility hoặc security.

### Các quyết định cần có

1. **Đơn vị bảo vệ:** một event, một user hay một household?
2. **Adjacency:** hai datasets được coi là khác một bản ghi hay một chủ thể?
3. **Sensitivity/clipping:** một người đóng góp bao nhiêu?
4. **ε, δ và composition:** privacy budget được chọn và theo dõi ra sao?
5. **Mechanism và accounting:** implement chính xác theo thư viện/thiết kế đã review?
6. **Output scope:** ai truy cập, mức precision, công bố lại, phép query?
7. **Evaluation:** accuracy, bias, group-level disclosure, budget exhaustion?

Không chọn epsilon theo một “ngưỡng an toàn tuyệt đối” không có bối cảnh; người có trách nhiệm phải cân nhắc threat model, quy định và utility.

## 17. Synthetic data: nên ưu tiên cho test, nhưng phải đánh giá nguồn

**Synthetic data** hữu ích để kiểm pipeline, schema, tính năng phần mềm và edge cases mà không cần dùng raw người thật.

### Phân biệt

- **Rule-based synthetic:** tạo theo luật giả/fixtures, không học trực tiếp từ người thật.
- **Statistical synthetic:** lấy mẫu theo thống kê đã kiểm soát.
- **Generative synthetic:** model học từ dữ liệu gốc và tạo bản mới.

Các loại có mức rủi ro khác nhau. Một model generative có thể **memorize các bản hiếm**, tạo ví dụ gần y nguyên record thật. Gắn nhãn `synthetic` không bảo đảm anonymous.

### Checklist cho dataset synthetic

1. Xác định nguồn, generator/version và purpose.
2. Không copy tên/email/ảnh thật vào examples.
3. Dùng domain `example.test`, IDs giả và giá trị không gắn cá nhân.
4. Đánh giá uniqueness/nearest-neighbor và mẫu giống training data nếu generator học từ raw.
5. Kiểm train/test leakage và overlap theo subject.
6. Không dùng synthetic data để khẳng định hệ thống tuân thủ nếu tests chưa bao phủ production data paths.
7. Giới hạn quyền/retention của generated dataset khi còn rủi ro.
8. Ghi lineage: synthetic dataset đến từ rule, stats hay trained model nào.

**Rule-based synthetic là lựa chọn đầu tiên cho unit/integration tests** khi có thể đáp ứng nhu cầu.

## 18. Dataset contracts, schema và ngăn field drift

Một schema vững là điều kiện để tối thiểu hóa dữ liệu:

- Dataset ID và schema version.
- Approved field allowlist và types.
- Source-to-output column mapping.
- Field classification và purpose.
- Nullable/missing-value semantics.
- Time granularity và locale.
- Tenant/subject scope.
- Output recipient/destination.
- Row and field-level access requirements.
- Allowed transformations và output retention.
- Unknown/new field handling.
- Validation/evidence requirements.

### Tại sao `SELECT *` nguy hiểm?

Khi source thêm `identity_number` hoặc `health_note`, ETL `SELECT *` vô tình kéo theo field mới sang lake/warehouse. Trong training pipeline, auto-generated features có thể hấp thu field mà model owner chưa review. **Schema drift có thể trở thành purpose drift**.

### Contract nên fail thế nào?

Một field mới không nên mặc nhiên đi ra. Có thể **fail closed, bỏ field không được duyệt, ghi metadata-only violation và yêu cầu review**. Nhưng cũng cần thiết kế fail-safe cho các event/audit bắt buộc: không dump raw rejected row khi validation lỗi.

## 19. Dataset policy dưới dạng YAML

Một policy có thể định nghĩa phạm vi sử dụng datasets cho analytics/AI, nhưng **YAML không tự tạo quyền hoặc thực thi deletion**. Cần ánh xạ nó thành controls ở ingestion, storage, query, training và egress.

```yaml
pii_dataset_policy:
  policy_id: ANALYTICS-CASE-KPI-V1
  state: DRAFT_FOR_REVIEW
  dataset_ref: DS-CASE-KPI-DAILY
  owner_role: case-data-owner
  steward_role: analytics-data-steward
  processing_activity_ref: ACT-CASE-OPERATIONS-KPI
  purpose: approved_internal_operational_aggregation

  sources:
    - source_ref: VERIFICATION-EVENTS
      source_schema_ref: VERIFICATION-EVENTS-V3
      allowed_tenant_scope: authorized_tenants_only
      source_label_ref: RESTRICTED-SOURCE
    - source_ref: CASE-STATUS
      source_schema_ref: CASE-STATUS-V2
      allowed_tenant_scope: authorized_tenants_only

  output_contract:
    schema_ref: CASE-KPI-DAILY-V1
    allowed_fields:
      - tenant_ref
      - completion_day
      - channel_code
      - case_count
      - verified_count
    forbidden_categories:
      - direct_identity
      - credential
      - raw_document_image
      - raw_ocr_text
      - free_text_support_note
      - raw_ai_prompt
    unknown_field_action: REJECT_AND_REPORT_METADATA_ONLY
    allowed_granularity: day
    small_group_review_required: true
    raw_row_export: forbidden

  access:
    allowed_actions:
      - read_approved_aggregate
    training_uses_allowed: false
    external_export_allowed: false
    tenant_scope_from_backend: required
    read_and_export_entitlements_separate: true

  storage:
    allowed_region_refs:
      - APPROVED-ANALYTICS-REGION
    encrypted_at_rest: true
    encrypted_in_transit: true
    derived_copy_registration: required
    unapproved_notebook_cache: forbidden

  lifecycle:
    retention_policy_ref: KPI-DATASET-RETENTION
    source_correction_reconciliation: required
    source_deletion_impact_review: required
    backup_and_restore_controls_ref: KPI-RESTORE-POLICY
    temporary_artifact_ttl_ref: ANALYTICS-TEMP-TTL

  evidence:
    contract_test_ref: CASE-KPI-CONTRACT-TEST
    lineage_verification_required: true
    no_raw_values_in_audit: true

  governance:
    reviewer_role: privacy-security-analytics
    approval_ref: null
    reviewed_at: null
```

### Ý nghĩa

- `state: DRAFT_FOR_REVIEW` và `approval_ref: null`: chưa được duyệt cho production.
- `training_uses_allowed: false`: dataset KPI này không mặc nhiên hợp lệ để train model.
- `source_deletion_impact_review`: không tự xóa aggregate mọi trường hợp, nhưng phải xét sự phụ thuộc và nghĩa vụ cụ thể.
- `small_group_review_required`: không có nghĩa hệ đã có differential privacy.
- `unknown_field_action`: chỉ có hiệu lực nếu pipeline validator/sink thực sự triển khai.
- `forbidden_categories` cần map từ classification đến field/feature, kể cả JSON nested và text tự do.

Policy thật phải có approver, version, effective time và kiểm thử enforcement; đặt tên field đẹp không chứng minh thực thi.

## 20. JSON Schema cho dataset tối thiểu

Ví dụ một output contract cho **KPI theo ngày**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CaseKpiDailyV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "tenantRef",
    "completionDay",
    "channelCode",
    "caseCount",
    "verifiedCount"
  ],
  "properties": {
    "tenantRef": {
      "type": "string",
      "pattern": "^TENANT-[A-Z0-9-]+$",
      "maxLength": 64
    },
    "completionDay": {
      "type": "string",
      "format": "date"
    },
    "channelCode": {
      "enum": ["WEB", "MOBILE", "ASSISTED"]
    },
    "caseCount": {
      "type": "integer",
      "minimum": 0
    },
    "verifiedCount": {
      "type": "integer",
      "minimum": 0
    }
  }
}
```

**Giới hạn quan trọng:**

- `additionalProperties: false` chỉ có tác dụng nếu validator thực thi.
- Schema không xác thực tenant là tenant mà actor được phép đọc.
- `format: date` có thể cần bật chế độ assertion tùy validator và bản draft.
- Schema không tự chặn nhóm nhỏ, inference, query differencing hoặc đầu ra bị join với dữ liệu khác.
- JSON Schema không tự kiểm `verifiedCount <= caseCount`; cần thêm business validator.
- Không log rejected raw rows khi schema fail; ghi error code, dataset ref, field ref từ allowlist.
- Dataset dạng Parquet/Arrow cần contract tương đương cho column mapping/types và file metadata, không chỉ JSON schema.
- Kiểm **cả nội dung sau query/transform**, không chỉ schema input.

## 21. Python/Pandas: projection đúng field và test đầu ra

Ví dụ dưới đây chỉ dùng dữ liệu tổng hợp để minh họa sự khác biệt giữa **tạo analytic dataset** và **giữ toàn bộ raw**.

```python
import pandas as pd

# Chỉ là dữ liệu giả dùng trong tài liệu, không chứa PII thật.
synthetic_events = pd.DataFrame([
    {
        "tenant_ref": "TENANT-DEMO-A",
        "case_ref": "CASE-DEMO-101",
        "completion_day": "2026-11-21",
        "channel_code": "WEB",
        "status": "VERIFIED",
        "email": "fake-one@example.test",
        "ocr_text": "SYNTHETIC_OCR_CANARY_A"
    },
    {
        "tenant_ref": "TENANT-DEMO-A",
        "case_ref": "CASE-DEMO-102",
        "completion_day": "2026-11-21",
        "channel_code": "WEB",
        "status": "FAILED",
        "email": "fake-two@example.test",
        "ocr_text": "SYNTHETIC_OCR_CANARY_B"
    }
])

AUTHORIZED_TENANT = "TENANT-DEMO-A"

# Trong production, nên projection và filter tại nguồn trước
# khi kéo raw rows vào dataframe của analyst.
needed = synthetic_events.loc[
    synthetic_events["tenant_ref"] == AUTHORIZED_TENANT,
    ["tenant_ref", "completion_day", "channel_code", "status"]
].copy()

needed["is_verified"] = (
    needed["status"] == "VERIFIED"
).astype(int)

daily = (
    needed.groupby(
        ["tenant_ref", "completion_day", "channel_code"],
        as_index=False
    )
    .agg(
        case_count=("status", "size"),
        verified_count=("is_verified", "sum")
    )
)

assert "email" not in daily.columns
assert "ocr_text" not in daily.columns
assert "case_ref" not in daily.columns
assert (daily["verified_count"] <= daily["case_count"]).all()
```

### Những điểm phải hiểu đúng

1. Code demo đã tạo `synthetic_events` có raw test fields **trong memory**. Đó là an toàn ở đây vì dữ liệu giả; với production nên **projection ngay ở truy vấn/ingestion**, không sao raw vào notebook rồi mới drop.
2. `AUTHORIZED_TENANT` trong ví dụ chỉ là fixture; production phải resolve từ actor entitlement, không chấp nhận chuỗi do client gửi.
3. `daily` là aggregate, nhưng vẫn có thể có nhóm nhỏ. Cần disclosure review trước sharing.
4. Không ghi `synthetic_events.to_json()` hoặc `daily` tùy ý vào logs/CI.
5. Pandas `.copy()` tạo bản memory; memory/disk caching và notebook output cần quản trị theo data lifecycle.
6. Mã không tự chứng minh đúng purpose hay tuân thủ pháp lý.
7. Batch jobs nên lưu approved columns và schema version, không dùng `df.drop(["email"])` sau khi cho analyst nhận toàn bộ raw.

### Test khi source thêm field

Nếu source mới thêm `face_embedding`, output allowlist vẫn chỉ chứa năm trường đã duyệt. Một kiểm tra schema contract trước khi xuất phải phát hiện **bất kỳ extra field nào**, kể cả nested JSON.

## 22. SQL views và row/column-level access

Một **curated view** có thể là biên giới giảm dữ liệu cho analyst:

```sql
-- SQL minh họa, cần xác minh cú pháp và RLS theo DB engine.
CREATE VIEW analytics_case_kpi_daily AS
SELECT
  tenant_id,
  CAST(completed_at AS DATE) AS completion_day,
  channel_code,
  COUNT(*) AS case_count,
  SUM(CASE WHEN status = 'VERIFIED' THEN 1 ELSE 0 END)
    AS verified_count
FROM case_verification_events
WHERE processing_activity_code = 'APPROVED_KPI'
GROUP BY
  tenant_id,
  CAST(completed_at AS DATE),
  channel_code;
```

**Cảnh báo:** View này **chưa đủ để bảo đảm tenant isolation** nếu analyst có quyền đọc tất cả rows qua view. Cần:

- RLS hoặc gateway authorization có thực thi dựa trên caller.
- Không cấp direct `SELECT` trên source raw cho những người chỉ cần aggregate.
- Tách quyền `read_summary` với `export_rows`, `train_model` và `share_external`.
- Không dùng application SQL views như một lớp bảo vệ duy nhất nếu DBA/warehouse admin vẫn có quyền raw.
- Kiểm kết quả của BI connector, notebook SQL credentials và service accounts.
- Đánh giá small groups và query differencing, kể cả ở view.

### Không dựa vào filter do analyst nhập

`WHERE tenant_id = :tenant` chỉ an toàn khi `:tenant` được resolve từ authenticated/authorized context và không thể bị sửa tùy ý. Một report cho phép đổi filter sang tenant khác vẫn rò, dù dữ liệu đã bỏ email.

## 23. Feature engineering: thuộc tính dẫn xuất vẫn có thể là PII

Feature store có thể chứa:

- `orders_last_30d`, `risk_score`, `days_since_last_login`.
- `avg_spend`, `location_cluster`, `device_fingerprint`.
- `support_sentiment` hoặc `financial_stress_prediction`.
- `embedding_vector` từ văn bản/ảnh/giọng nói.
- `customer_segment` liên kết với account ref.

Các feature này có thể **suy ra thông tin riêng tư**, trở nên nhạy cảm khi liên kết người hoặc được dùng trong quyết định có tác động tới cá nhân. “Dữ liệu đã được tính toán” không đồng nghĩa “không còn PII”.

### Feature inventory

| Field | Câu hỏi |
| --- | --- |
| `feature_ref` | Feature nào và version? |
| `source_refs` | Suy ra từ raw fields/systems nào? |
| `entity_key_ref` | Nối feature tới người/tenant ra sao? |
| `purpose_ref` | Dùng cho model/decision nào? |
| `classification_ref` | Label sau khi suy luận? |
| `feature_computation_ref` | Logic/version và transform |
| `online_store_ref` | Có bản phục vụ inference? |
| `offline_store_ref` | Có copy dùng train/batch? |
| `ttl/retention_policy_ref` | Khi nào expire? |
| `deletion_dependency_ref` | Nguồn thay đổi/xóa thì xử lý thế nào? |
| `access_model_ref` | Ai query/serve/export được? |

### Rủi ro feature reuse

Một feature ban đầu được tạo cho chống gian lận có thể bị tái sử dụng cho marketing mà thiếu purpose review. **Feature registry không chỉ là metadata kỹ thuật; nó cần gắn processing purpose và allowed consumers**.

## 24. Online/offline feature store và độ trễ đồng bộ

Feature store thường có:

- **Offline feature store:** lịch sử, phục vụ training/batch.
- **Online feature store:** giá trị gần nhất, latency thấp cho inference.
- **Materialized views hoặc cache:** bản sao tối ưu truy cập.
- **Feature logs/lineage:** dữ liệu tái tạo, monitoring.
- **Training snapshots:** state tại thời điểm chụp.

Khi source correction/deletion:

1. Xác định entity_key cùng tenant scope và mapping.
2. Kiểm purpose và nghĩa vụ giữ của từng feature.
3. Invalidate/update online features theo revision.
4. Recompute hoặc purge offline records đủ điều kiện.
5. Review materialized views, experiment datasets và exports.
6. Xử lý old events/CDC replay để không reintroduce feature.
7. Theo dõi model artifacts đã dùng feature trong training, **không tự tuyên bố model unlearned**.
8. Ghi per-target verification và pending exceptions.

### Đừng coi TTL là xóa tức thời

Một TTL trên online key-value store có thể làm biến mất key sau một thời gian, nhưng **offline snapshots, backup và cached predictions** có retention riêng. Event `EXPIRED` chưa chứng minh mọi bản đã bị purge.

## 25. Training datasets: PII có thể đi vào nhiều artifacts

Một ML training pipeline thường tạo:

- Original training corpus.
- Tokenized/normalized data.
- Feature arrays/tensors.
- Train/validation/test splits.
- Batch caches, shuffle buffers, checkpoints.
- Hyperparameter/experiment logs.
- Evaluation sample predictions, errors và explanations.
- Model weights, tokenizer/vocabulary metadata.
- Monitoring samples and drift datasets.
- Reproducibility artifacts và model registry packages.

Các bản này có thể mang PII **nguyên dạng hoặc dưới dạng có khả năng liên kết/suy luận**.

### Một dataset card nên nêu

| Mục | Nội dung |
| --- | --- |
| Name/version | Dataset ID, snapshot/version |
| Purpose | Model task và approved processing activity |
| Source | Source systems, collection context |
| PII categories | Direct/indirect/sensitive/derived |
| Unit of data | Row, event, subject, device, household |
| Population | Cohort/tenants/time window |
| Transformations | Projection, pseudonymization, filtering |
| Exclusions | Fields/subjects không được dùng |
| Access | Who can train/view/export |
| Recipients | Training platform, labeling/model providers |
| Retention | Raw/processed/checkpoints/outputs |
| Withdrawal/correction | Propagation và giới hạn model changes |
| Risks | Linkage, memorization, inference, subgroup |
| Evaluation | Privacy tests/QA results và limitations |
| Owner/review | Reviewers, policy version, approval |
| Evidence | Contract tests, lineage, verification refs |

**Dataset card không thay quyền truy cập hoặc chứng minh dữ liệu an toàn**; nó giúp review và vận hành có căn cứ.

## 26. Train/validation/test split và nguy cơ leakage

Ngoài leakage làm ML metrics quá lạc quan, splitting sai còn có thể làm **dữ liệu cùng một cá nhân** xuất hiện trong nhiều partitions hoặc environments.

### Những vấn đề

- Cùng một subject có nhiều rows trong train và test.
- Events ở các ngày khác nhau bị chia ngẫu nhiên, gây temporal leakage.
- Synthetic variants của một hồ sơ gốc xuất hiện cả train và eval.
- Validation examples bị lưu trong error reports với raw text.
- Test data được gửi cho nhiều vendor/annotation platform.
- Holdout set tồn tại lâu hơn retention ban đầu.
- Notebook show top errors với real names.
- Cross-tenant split không kiểm authorization.
- Data augmentation có thể giữ gần nguyên raw PII.

### Phương pháp

- Xác định split unit: theo **subject/group**, không mặc định theo row.
- Với bài toán dự báo theo thời gian, dùng temporal split nếu đúng metric.
- Kiểm duplicate/near-duplicate theo scope an toàn.
- Không gửi full raw examples ra evaluation dashboard rộng quyền.
- Tách data-science access và production inference access.
- Đăng ký mỗi train/val/test snapshot như một asset có purpose và retention.
- Khi nguồn thay đổi, đánh giá cả splits và cached evaluation artifacts.

Ví dụ fixture:

```text
Subject A: events A1, A2, A3
Subject B: events B1, B2
Subject C: events C1, C2

Nếu mục tiêu đánh giá generalization theo người:
train  = {A, B}
test   = {C}
không để A3 lọt vào test nếu A1/A2 ở train.
```

Tách theo subject có thể chưa đủ nếu cùng household, device hoặc graph neighborhood tạo linkage; chọn unit theo threat model và mục tiêu học máy.

## 27. Nhãn (labels) và annotations cũng có thể là dữ liệu nhạy cảm

ML datasets thường có nhãn do con người hoặc model cung cấp:

- “Khả năng rời bỏ”, “rủi ro gian lận”, “tình trạng sức khỏe”, “tâm trạng”.
- Kết quả phân loại CV, voice, ảnh.
- Cờ vi phạm hoặc quality review.
- Người gán nhãn, reviewer comments, disagreement notes.

**Labels là dữ liệu dẫn xuất**, có thể tiết lộ thuộc tính liên quan cá nhân và trở nên nhạy cảm khi gắn với account/case. Annotation comment dạng free text có thể chứa tên, liên hệ hoặc hồ sơ gốc.

### Checklist

1. Phân loại cả label và annotation text.
2. Xác định purpose/justification cho nhãn.
3. Không đưa raw identity vào annotation UI khi task chỉ cần đoạn nội dung tối thiểu.
4. Với external labelers, áp recipient contracts, field allowlist và retention.
5. Tách labeler identity khỏi end-user records khi không cần.
6. Xem quality/evaluation exports như bản copy mới.
7. Khi nhãn bị correction, propagate tới training/eval dataset và outputs phù hợp.
8. Xem data subject access/deletion rights theo chính sách áp dụng, không tự coi labels là “tài sản của model” miễn quản trị.

## 28. AI providers, transfer boundaries và hợp đồng

Khi dataset đi tới external model/embedding/annotation provider, cần inventory:

- Provider và subprocessor refs, region, endpoint, purpose.
- Request fields và maximum payload.
- Retention/processing terms, logging, support access.
- Điều kiện provider dùng dữ liệu cho training hay không theo hợp đồng.
- Encryption, access controls, audit.
- Xử lý raw prompt, attachments, embeddings, output.
- Deletion/return workflow và backup exception.
- Egress approval, vendor migration và termination.
- Khả năng tracing/logging tự động ở app/SDK/provider.
- Giới hạn khi không thể xác minh bản sao bên nhận.

### “Model API không train trên request” chưa đủ

Ngay cả nếu một provider có cam kết hoặc cấu hình không sử dụng request cho model training, cần phân biệt với **request logging, abuse monitoring, support access, temporary storage, backup và subprocessor handling** theo điều khoản thực tế. Không suy từ tên sản phẩm hay một switch mà mọi dữ liệu đều được xóa ngay.

**Không gửi dataset raw chỉ vì AI tool có thể xử lý nó.** Hãy thử projection/anonymized aggregate/synthetic samples, hoặc chọn phương án nội bộ khi phù hợp mục đích và risk.

## 29. RAG, OCR và văn bản phi cấu trúc

Một pipeline có thể:

```text
Document image
  -> OCR text
  -> normalized text
  -> chunks
  -> embeddings
  -> vector index + metadata
  -> retrieved passages
  -> prompt/tool result
  -> generated answer / citation / cache
```

PII có thể tồn tại trong **raw text, chunk, metadata, filename, citation URL, retrieved passage, prompt, generated answer và logs**.

### Kiểm soát theo từng bước

| Bước | Kiểm soát |
| --- | --- |
| OCR | Chỉ xử lý tài liệu được phép, không log text/raw image |
| Parsing | Xác định PII spans và source refs, không tin parser luôn đúng |
| Chunking | Chọn nội dung cần index theo purpose, tránh chunk thừa |
| Embedding | Xem vector/metadata là tài sản có rủi ro liên kết |
| Vector store | Tenant/source version/ACL trên mỗi chunk/document |
| Retrieval | Check authorization trước khi đưa chunk vào prompt |
| Prompt assembly | Minimize passages, omit PII ngoài task |
| Model output | Output filtering, restrictions, kiểm PII leakage phù hợp |
| Tracing | Không capture prompt/chunks/tool results thô mặc định |
| Deletion | Invalidate source→chunk→vector→cache/citation có verification |

### “Xóa document khỏi index” cần kiểm nhiều đường

- Vectors còn tồn tại dù chunk bị xóa khỏi search API?
- Cached retrieval results còn trả text cũ?
- RAG citations mở raw file bằng signed URL cũ?
- Backup của vector index còn version cũ?
- Data được copy vào notebook/training dataset?
- Delayed indexing job reinsert sau tombstone?
- Metadata title/filename vẫn chứa tên/email?
- Provider có bản sao input/output?

Một lần query không thấy kết quả **không chứng minh mọi bản đã bị xóa**.

## 30. Embeddings: không mặc nhiên anonymous

Embeddings là các biểu diễn vector học từ dữ liệu đầu vào. Nhiều ứng dụng có thể dùng embeddings mà không lưu lại text gốc trong vector payload, nhưng:

- Vector có thể liên kết được tới tài liệu/subject qua mapping.
- Metadata trong vector DB có thể chứa PII rõ.
- Một hệ retrieval giữ raw text chunk ở storage khác.
- Embedding có thể tiết lộ thông tin trong threat models cụ thể.
- Approximate nearest-neighbor search hỗ trợ liên kết nội dung/quan hệ.
- Cùng vector có thể xuất qua logs, export, backup.
- Vector index có version/chunk history và retention khác nguồn.

**Không thể khẳng định “embedding = anonymized data”.** Cần phân loại theo lineage, khả năng liên kết, sự hiện diện của metadata, access và thực tiễn tái nhận diện có thể xảy ra.

### Khi xóa nguồn

Tìm và xử lý source→chunk→embedding→index/caches theo `source_ref` và version. Ghi trạng thái phần pending. Nếu model đã học từ dữ liệu, đó là vấn đề riêng của training/unlearning.

## 31. Model memorization, inversion và membership inference

Các rủi ro AI đặc thù:

- **Memorization:** model có thể tái tạo chuỗi hoặc ví dụ hiếm từ training.
- **Membership inference:** attacker cố suy đoán một bản ghi/chủ thể có trong tập huấn luyện không.
- **Model inversion/attribute inference:** tìm cách khôi phục thuộc tính hoặc đặc trưng nhạy cảm từ output/model.
- **Extraction/model leakage:** truy vấn nhiều lần để thu thông tin về model hoặc training data.
- **RAG leakage:** model được đưa chunk trái quyền nên output chứa raw PII.
- **Prompt injection:** tài liệu không tin cậy hướng model tiết lộ dữ liệu truy xuất ngoài task hoặc gọi tool trái quyền.
- **Overfitting:** quá khớp các trường hợp hiếm, tăng nguy cơ tiết lộ.

### Mitigations tương ứng

- Giảm PII trong training set; loại tài sản ngoài purpose trước khi huấn luyện.
- Quản lý access/query rate, output policy và inference permissions.
- Đánh giá memorization/membership risks bằng privacy tests có thiết kế.
- Dùng regularization/DP training khi phù hợp và được review.
- Với RAG, **enforce authorization ở retrieval/tool gateway**, không chỉ dùng prompt “đừng tiết lộ”.
- Dùng source lineage, tenant filters, output validation và test cross-tenant adversarial cases.
- Tách user-provided instructions trong tài liệu khỏi instruction authority của hệ thống.
- Giới hạn logging/prompt traces của model/SDK.
- Theo dõi model/data versions và incident triggers.

Không có một kỹ thuật duy nhất loại bỏ mọi leakage; defense cần bám **threat model và đường dữ liệu cụ thể**.

## 32. Inference outputs có thể là dữ liệu cá nhân mới

Ngay cả khi model input là số liệu đã được rút gọn, output như:

- `risk_score_by_customer`
- `predicted_income_band`
- `medical_risk_category`
- `fraud_probability`
- `next_purchase_intent`
- `customer_profile_embedding`

có thể liên quan, ảnh hưởng hoặc tiết lộ thuộc tính của cá nhân. Nó cần **purpose, classification, quyền, retention, correction/dispute workflow** phù hợp. Đừng gắn mặc định nhãn “non-PII” cho output chỉ vì nó không tồn tại trong source.

### Khi output bị dùng để quyết định

Xem xét khả năng giải thích, độ chính xác, fairness, kiểm toán, phù hợp mục đích và trách nhiệm người dùng. Những vấn đề này không thay mục tiêu chủ đề nhưng nhắc rằng **data minimization không chỉ xảy ra trước model**: output cũng là dataset dẫn xuất phải được quản trị.

## 33. Mô hình hóa truy cập: read, train, infer, export, share

Một quyền `SELECT` trong warehouse khác với quyền train hoặc export:

| Action | Rủi ro chính | Biện pháp |
| --- | --- | --- |
| `read_aggregate` | Suy luận qua nhóm nhỏ | Disclosure checks, query controls |
| `read_raw_rows` | Xem PII trực tiếp | Need-to-know, row/column filtering |
| `join_datasets` | Re-identification và purpose combining | Join contract, recipient review |
| `train_model` | Dùng bản cho model và artifacts lâu dài | Dataset approval, provenance, evaluation |
| `run_inference` | Dự đoán về cá nhân, trả output | Subject/action authz và output policy |
| `create_embedding` | Tạo bản dẫn xuất linkable | Index/retention/source lineage |
| `export_csv` | Rời khỏi query-time controls | Quyền tách biệt, TTL/recipient |
| `share_vendor` | New processor/location | Contract, region, transfer purpose |
| `publish_dashboard` | Rò aggregate hoặc filter | Small-group protection và audience |
| `restore_snapshot` | Tái tạo dữ liệu đã xóa | Quarantine, deletion ledger |
| `delete_dataset` | Mất data cần giữ hoặc để sót copies | Policy/hold/manifest + verification |

### Access decision cần những gì?

- Actor/workload identity đã xác thực.
- Tenant/project/resource scope.
- Purpose và processing activity đang được duyệt.
- Dataset classification và version.
- Field categories, row/subject scope.
- Recipient/destination/region và device/egress context nếu có ý nghĩa.
- Action `read/train/infer/export/share/delete`.
- Approved time window và conditions.
- Hold/retention/deletion state.
- Audit decision và source policy version.

**RBAC là cần nhưng đôi khi không đủ:** “data scientist” không đồng nghĩa được đọc mọi PII của mọi tenant. Kết hợp ABAC/ReBAC hoặc scoped entitlements dựa trên task, project và dataset.

## 34. Không đánh đồng RLS trong warehouse với quyền sau export

Một dashboard có row-level security có thể đúng khi truy vấn trực tiếp nhưng:

- Analyst export CSV rồi gửi qua email.
- Notebook lưu Parquet ở object bucket riêng.
- BI tool snapshot extracts theo lịch.
- Query result cache nằm ở workspace không cùng ACL.
- Dataset được copy sang training provider.
- Screenshot/citation chứa nhóm nhỏ.
- Model artifact hoặc feature store dùng phiên bản đã export.

**Quyền tại nguồn không tự di chuyển cùng dữ liệu.** Cần data contract cho recipient/copy, classification propagation, export tracking, TTL và thu hồi/đối soát bản sao khi purpose kết thúc.

### Cơ chế giảm rủi ro

- Hạn chế export raw theo entitlement riêng.
- Giữ dashboard aggregate với disclosure checks.
- Sử dụng approved managed workspaces thay file tải tùy ý.
- Bảo vệ storage và encryption, expiration link.
- Ghi lineage/recipient và per-copy retention.
- DLP/egress controls hỗ trợ nhưng không chặn tuyệt đối bản đã chụp/copy offline.
- Review sự cần thiết của external ML platform hoặc annotation tools.

## 35. Notebook, experiment tracker và data-science artifacts

PII có thể lọt vào:

- Notebook cell output khi `df.head()`/`display(df)`.
- Auto-save notebook HTML hoặc IPYNB.
- Matplotlib/plot hover tooltips có raw IDs.
- Local cache, temporary files, scratch buckets.
- Pickle/joblib/checkpoint artifacts.
- Error plots có sample text.
- ML experiment tracker: params, examples, predictions, attachments.
- CI logs, build/test artifacts, model registry descriptions.
- Shared drives, chat threads, PR screenshots.
- Profilers và crash memory dumps.
- Backup/restore của notebook workspace.

### Biện pháp

1. Dùng masked/synthetic preview cho development.
2. Không truyền raw dataframes vào experiment logger.
3. Chỉ log metrics/aggregates và approved sample refs.
4. Đặt TTL/cleanup cho notebook output và scratch data.
5. Cấm auto-upload raw artifacts tới unapproved SaaS.
6. Phân vùng project/tenant và identity; least privilege.
7. Kiểm secrets, filenames/paths và stdout khi lỗi.
8. Sau training, inventory artifacts và log copies.
9. Với training/eval failure, log reasonCode thay raw sample.
10. Định kỳ kiểm notebook workspaces khi purpose hoặc retention thay đổi.

## 36. Versioning và provenance để xử lý correction/deletion

Một dataset sinh từ nhiều nguồn cần lineage có version:

```yaml
dataset_lineage:
  dataset_ref: TRAINING-CASE-RISK-DEMO
  dataset_version: 5
  processing_activity_ref: ACT-APPROVED-RISK-ANALYSIS
  classification_ref: RESTRICTED-DERIVED

  inputs:
    - source_ref: CASE-EVENTS
      schema_version: 3
      source_watermark_ref: WATERMARK-CASE-EVENTS-DEMO
    - source_ref: SUPPORT-TICKETS
      schema_version: 2
      source_watermark_ref: WATERMARK-SUPPORT-TICKETS-DEMO

  transforms:
    pipeline_ref: CASE-FEATURE-BUILD-V4
    projection_ref: CASE-RISK-FIELDS-V2
    join_review_ref: JOIN-REVIEW-DEMO
    split_policy_ref: SUBJECT-LEVEL-SPLIT-V1

  outputs:
    - asset_ref: OFFLINE-FEATURES-V5
    - asset_ref: TRAINING-SPLIT-V5
    - asset_ref: EVALUATION-SPLIT-V5
    - asset_ref: MODEL-EXPERIMENT-DEMO

  lifecycle:
    retention_policy_ref: RISK-DATASET-RETENTION
    source_deletion_reconciliation_ref: DELETION-LEDGER
    correction_propagation_required: true
    processor_approval_ref: PROVIDER-REVIEW-DEMO
```

Mọi refs là **minh họa**, không phải giá trị đã được phê duyệt. Source watermark hỗ trợ nhận biết phiên bản/độ trễ, nhưng **không chứng minh all PII was removed**. Các input/output artifacts phải có ACL và retention riêng; lineage metadata cũng có thể liên kết tới người.

### Delta, incremental transforms và replays

Nếu pipeline tính feature từ CDC, một event cũ đến muộn có thể ghi đè trạng thái mới hoặc tái tạo subject đã xóa. Cần **revision/tombstone awareness, idempotent transformation, replay guards** và reconciliation sau restore.

## 37. Khi chủ thể hoặc nguồn yêu cầu correction, restrict hoặc delete

Một hành động trên nguồn có thể tạo nhiều nghĩa vụ kỹ thuật khác nhau:

- **Correction:** source field đã sửa; bản analytics/feature snapshot có đang sai không?
- **Reclassification:** dữ liệu nay nhạy cảm hơn; ai vẫn có quyền đọc versions trước?
- **Purpose end:** dataset còn lý do tồn tại/tiếp tục xử lý không?
- **Retention due:** phải dọn asset/bản sao nào?
- **Access revoked:** cached extracts, sharing links và provider grants đã hạn chế chưa?
- **Verified deletion:** đã xóa đúng phạm vi primary/derived nào?
- **Hold/exception:** phần nào cần giữ hạn chế theo nghĩa vụ cụ thể?

### Tác động theo target

| Target | Câu hỏi khi nguồn bị xóa hoặc thay |
| --- | --- |
| Raw/landing zone | Bản nào có thể purge, bản nào thuộc hold? |
| Curated warehouse | Row/field đã xử lý hay aggregate cần review lại? |
| BI dashboard/cache | Bản cũ còn được truy vấn/download? |
| Parquet/CSV exports | Recipient nào có copy và retention riêng? |
| Feature store online | Đã invalidate hoặc update entity key/revision? |
| Feature store offline | Historical snapshots có giữ raw hoặc derived linkable? |
| Training/eval splits | Row/subject còn trong dataset versions nào? |
| Experiment tracker | Sample predictions/attachments có raw không? |
| RAG/vector store | Source chunks/embeddings/caches đã xử lý? |
| Model checkpoint/weights | Có cơ chế được kiểm chứng để xử lý influence từ training không? |
| Logs/telemetry | Prompt/raw row có bị ghi lại? |
| Processor/subprocessor | Đã gửi yêu cầu xử lý và có ACK đủ scope? |
| Backup/archive | Có bản lịch sử chờ expiry/hold và restore gate? |

**Xóa một row ở warehouse không tự giải quyết các target còn lại.** Ngược lại, không phải mọi aggregate hoặc model output đều cần xóa theo đúng hành vi với raw source; cần đánh giá **purpose, dạng dữ liệu, nghĩa vụ và khả năng liên kết thực tế**.

## 38. Deletion orchestration cho dataset dẫn xuất

Không nên đặt một hàm `deleteCustomerFromAnalytics()` trả về `true` khi nhiều stores và processors còn xử lý bất đồng bộ.

```mermaid
flowchart TD
  REQ["Verified request / retention trigger"] --> EVAL["Purpose + policy + identity + hold review"]
  EVAL --> PLAN["Versioned deletion manifest / lineage"]
  PLAN --> GATE["Block unauthorized read/export/retrain"]
  GATE --> WH["Raw/warehouse/lake"]
  GATE --> FEAT["Feature stores / model datasets"]
  GATE --> RAG["OCR/RAG/vector indexes"]
  GATE --> EXP["Exports / processors / recipients"]
  GATE --> BAK["Backups / restore ledger"]
  WH --> VER["Per-target verification"]
  FEAT --> VER
  RAG --> VER
  EXP --> VER
  BAK --> VER
  VER --> DEC{"Đạt tiêu chí đóng scope?"}
  DEC -- "Chưa" --> PEND["Pending/retry/exception + owner"]
  PEND --> VER
  DEC -- "Đạt" --> CLOSE["Closed with verified scope"]
```

### Những thành phần cần có

1. Xác minh **caller, subject và tenant**, không xóa theo email ID do client tự gửi.
2. Kiểm purpose, retention, legal hold, shared records và các nghĩa vụ giữ.
3. Ghi **manifest** của bản source/derived trước khi xóa metadata giúp truy tìm.
4. Hạn chế truy cập/egress phù hợp trong thời gian xử lý.
5. Dùng source revision hoặc tombstone để chống replay/reinsert.
6. Fan-out tới warehouse, feature store, vector DB, export/processor, caches.
7. Ghi state từng target, idempotency/retry/backoff và errors an toàn.
8. Với training artifacts/model weights, ghi **khả năng xử lý và giới hạn**.
9. Kiểm backup lifecycle và reconcile sau restore.
10. Kết thúc bằng báo cáo phạm vi và evidence, không bằng một boolean mơ hồ.

### State taxonomy minh họa

```text
REQUESTED
 -> VALIDATING
 -> ELIGIBLE / HOLD_REVIEW / NOT_ELIGIBLE
 -> ACCESS_RESTRICTED
 -> SOURCE_AND_DERIVED_CLEANUP
 -> PROCESSOR_RECONCILIATION
 -> VERIFYING
 -> CLOSED_WITH_SCOPE / RETRY_REQUIRED / EXCEPTION
```

Một target `PROCESSOR_ACK_PENDING` hoặc `BACKUP_CONTROLLED_PENDING_EXPIRY` không được bị che khuất trong dashboard `deleted=true`.

## 39. Model training và giới hạn của “machine unlearning”

Nếu PII đã được dùng để huấn luyện model, xóa training dataset ở disk **không chứng minh model weights đã quên hoàn toàn thông tin đó**. Xử lý tác động của một hoặc nhiều training examples là vấn đề riêng:

- Có model architecture và training algorithm phù hợp cho unlearning không?
- Có thể retrain từ dataset đã loại nguồn liên quan?
- Có checkpoints/model versions dùng bởi production, staging, vendors không?
- Có evaluation evidence cho mức độ giảm influence/memorization?
- Có thể khôi phục old checkpoint chứa ảnh hưởng trước khi data bị loại?
- Có output caches hoặc retrieved context chứa raw độc lập với model không?
- Model serving endpoint và query logs có retention nào?
- Có nghĩa vụ/nguyên tắc liên quan tới model đã học cần quyết định riêng?

### Phân biệt rõ các tuyên bố

| Hành động | Có thể khẳng định theo bằng chứng | Không tự khẳng định |
| --- | --- | --- |
| Xóa source row | Source row đã xử lý theo scope | Model không còn influence |
| Xóa file training dataset | File/versions được xử lý theo target | Checkpoint và vendor copies đã biến mất |
| Xóa RAG chunk | Chunk/index target đã xử lý | Model weights thay đổi |
| Retrain từ dữ liệu mới | Model version mới dùng dataset version đã duyệt | Mọi thông tin cũ biến mất hoàn toàn |
| Unlearning algorithm | Một quy trình xử lý đã được triển khai/đánh giá | Bảo đảm tuyệt đối ngoài threat model/test |
| Revoke inference access | Endpoint không còn cho actor gọi | Bản dự đoán đã tải tự bị thu hồi |

Không mô tả một thuật toán hoặc bài test đơn lẻ là bằng chứng bảo đảm “đã xóa PII khỏi mọi mô hình”. Ghi rõ **model version, dataset version, method, evidence, limitations, processor state** và review có thẩm quyền.

## 40. Retention của raw, curated, feature, model và notebook

Mỗi bản là một asset có purpose/retention riêng:

| Asset | Trigger/điều kiện cần xác định | Bản sao dễ quên |
| --- | --- | --- |
| Raw landing | Thời gian cần để validate/reprocess | Dead-letter, staging object, local spool |
| Curated table | Dataset purpose và thời hạn được duyệt | Warehouse snapshot, materialized view |
| Aggregate KPI | Mục đích dashboard và disclosure risk | CSV exports, cached screenshots |
| Feature store online | Inference need và feature TTL | Replica, cache, backup |
| Feature store offline | Retraining/eval purpose | Historical partition, artifact store |
| Training dataset | Model version, approved retention | Checkpoints, notebook output |
| Evaluation dataset | Quality testing và permitted subjects | Error reports, sample predictions |
| Model artifact | Model lifecycle, deployment/rollback | Registry replica, backup |
| Vector DB | Document source/purpose, version | Chunk store, index, cache |
| Prompt/response traces | Diagnostic/monitoring needs | SDK vendor, APM, alerts |
| Notebook scratch | Temporary analysis | Autosave, local files, CI artifacts |
| Synthetic dataset | Test purpose và generation provenance | Generated model artifacts |

### Không chọn retention chỉ vì “model reproducibility”

Reproducibility là một mục tiêu kỹ thuật cần thiết trong nhiều hệ, nhưng **không mặc nhiên cho phép giữ raw PII vô hạn**. Cân nhắc:

- Manifest và transformation code/version.
- Aggregate/provenance metadata tối thiểu.
- Synthetic benchmarks.
- Restricted escrow khi có căn cứ.
- Model/version documentation không chứa raw samples.
- Các phương án tái chạy từ source được phép ở thời điểm review.

Nếu một model yêu cầu giữ một bản PII có giới hạn, cần purpose, owner, quyền, retention và evidence rõ, không dựa trên một lời giải thích chung chung.

## 41. Backup, restore và hồi sinh PII đã xóa

Một backup của data lake hoặc training platform có thể chứa những rows đã bị xóa ở production sau thời điểm snapshot. Khi restore:

1. Phục hồi vào **vùng cách ly**, chưa mở SQL/BI/model serving ra công chúng.
2. Load authoritative deletion ledger và chính sách hiện hành.
3. Reapply deletion/reclassification/access revoke theo source revision.
4. Invalidate/rebuild feature stores, materialized views, search/RAG indexes.
5. Kiểm dataset versions và training artifacts trước khi cho retrain.
6. Xác nhận external exports/vendor copies còn trạng thái riêng.
7. Kiểm token/credential rotations và tenant boundaries.
8. Ghi per-target verification, exceptions và approver.
9. Chỉ mở serving/egress khi đạt restore gate được duyệt.
10. Theo dõi stale CDC/replay sau khi khởi động lại.

### Không “restore rồi xóa sau”

Nếu service đã bắt đầu phục vụ old rows, raw PII có thể bị tải, cache, đưa vào prompt hoặc ghi vào logs trước lúc cleanup chạy. **Reconciliation phải diễn ra trước serving**, không chỉ là cron sau khởi động.

### Immutable backup

Nếu backup không hỗ trợ xóa chọn lọc khi còn retention lock, ghi `CONTROLLED_PENDING_EXPIRY` và bảo vệ access/restore. Không tự tuyên bố mọi bản đã xóa trong khi bản immutable còn raw dữ liệu. Đánh giá nghĩa vụ và phạm vi cụ thể, không áp hạn cố định chung cho mọi loại backup.

## 42. Bằng chứng kiểm toán dataset có PII

Mục đích audit là trả lời “quyết định nào, theo policy nào, thực thi và kiểm chứng ở target nào?” chứ **không giữ lại một bản raw PII mới**.

### Sự kiện metadata minh họa

```json
{
  "eventType": "dataset_export_authorization",
  "evidenceRef": "EVID-ANALYTICS-104",
  "datasetRef": "DS-CASE-KPI-DAILY",
  "datasetVersion": 4,
  "tenantScopeRef": "TENANT-DEMO-A",
  "actorRef": "ACTOR-DEMO-08",
  "processingActivityRef": "ACT-CASE-OPERATIONS-KPI",
  "action": "export_aggregate",
  "recipientRef": "APPROVED-INTERNAL-BI",
  "fieldSetRef": "CASE-KPI-DAILY-V1",
  "policyRef": "ANALYTICS-CASE-KPI-V1",
  "decision": "ALLOW",
  "executionState": "NOT_STARTED",
  "verificationState": "NOT_ASSESSED"
}
```

**`ALLOW` không chứng minh file đã được xuất, càng không chứng minh nội dung file đúng fieldSet.** Cần execution/verification evidence khi cần, tại egress boundary và recipient.

### Các thành phần evidence

- Policy/owner/reviewer/version/effective time.
- Source/derived lineage và schema version.
- Actor/tenant/purpose/field set/action.
- Destination/recipient/version và transfer scope.
- Execution result, output size/count an toàn, target ack.
- Retention/hold/deletion decision và current state.
- Test/canary/verification refs và limitations.

Opaque refs có thể linkable; registry vẫn cần quyền, classification và retention riêng. Không log raw email, OCR, token, model prompts hoặc full dataset rows để “chứng minh đã mask”.

## 43. Privacy review trước khi xuất bản dashboard hoặc dataset

Khi một báo cáo ra khỏi môi trường restricted:

- Dataset có đạt purpose-bound aggregation không?
- Còn row-level identifiers hay hidden dimensions không?
- Có khả năng drill-down tới nhóm nhỏ không?
- Tổng và phân nhóm có thể bị trừ chéo để tiết lộ một người không?
- Dataset có tính đến refresh/temporal differencing không?
- Có phải cùng một subject xuất hiện nhiều rows làm sai threshold?
- Recipient có quyền join với datasets khác không?
- Export/CSV/Excel có metadata, hidden sheets hoặc raw source data không?
- API và downloadable artifacts có cùng permission không?
- Dashboard screenshot/alert có thể chia sẻ ra ngoài không?
- Retention/withdrawal/correction xử lý cached reports như thế nào?

### Một quyết định phù hợp hơn

Đối với KPI “tỷ lệ xác minh theo kênh”, có thể chọn **báo cáo cấp ngày với giới hạn nhóm** và không cho self-service query mọi tổ hợp filter. Đối với nghiên cứu có quyền, có thể dùng **managed secure analytics workspace** thay cho raw export. Mỗi phương án cần owner, risk và evidence.

## 44. Data leakage qua model monitoring và evaluation

Một pipeline infer có thể ghi:

- Full input request, retrieved chunks và prompt.
- Prediction gắn customer ID.
- User feedback/free text.
- “Top mispredicted examples” kèm raw samples.
- Evaluation dataset gửi cho model-judge provider.
- Error traces có tool responses.
- Metric labels theo từng user/segment quá nhỏ.
- Model explanations phản ánh nhạy cảm.

### Biện pháp

1. Chọn **aggregate metrics, reason codes, cohort counts** thay raw.
2. Không log payloads/model inputs mặc định, kể cả trong error paths.
3. Anonymization/privacy review trước khi cho analyst xem mẫu.
4. Nếu thật sự cần sample để điều tra, dùng restricted case workflow, TTL, audit.
5. Không đưa eval data raw vào model-as-judge bên ngoài mà chưa có scope/contract.
6. Không log prompts trong APM nếu có OCR/PII.
7. Phân biệt drift/statistical metric với subject-level records.
8. Kiểm nhỏ nhóm và fairness metrics khi công bố.
9. Khi source bị xóa, đối soát monitoring samples/traces/alerts.
10. Giữ detector/canary tests theo SDK và collector versions.

Một dashboard “chỉ lưu xác suất” vẫn có thể rò nếu xác suất gắn `customer_ref` cho từng người.

## 45. Incident response khi phát hiện PII ngoài scope

Ví dụ incident:

- Training Parquet có cột `identity_number` không được duyệt.
- Notebook vô tình export raw support notes.
- Feature store expose bảng của tenant B cho tenant A.
- RAG trả tài liệu của người khác.
- Model evaluation dashboard có raw prompts.
- Vendor nhận file ngoài contract.
- Dashboard công khai nhóm chỉ một người.
- Dataset đã xóa hồi sinh sau restore.

### Workflow xử lý

1. Xác nhận loại dữ liệu, nguồn, classification, purpose và phạm vi.
2. Xác định **bản sao, recipients, time window, schema versions, số đối tượng** bằng quyền phù hợp.
3. Hạn chế read, export, inference/egress và các jobs tiếp tục dùng bản sai.
4. Không copy raw rows sang ticket chung hoặc logs điều tra.
5. Với credentials lộ, phối hợp revoke/rotate theo owner.
6. Bảo vệ evidence tối thiểu, legal hold/incident obligations khi áp dụng.
7. Xử lý primary/derived caches, features, index, notebooks, training/eval artifacts.
8. Thông báo processor, đối soát ACK/backup/subprocessors.
9. Quyết định xử lý model versions và giới hạn unlearning, không tự hứa “đã quên”.
10. Kiểm backup/restore và replay paths.
11. Đánh giá thông báo theo luật/hợp đồng có hiệu lực cùng người có thẩm quyền.
12. Chạy regression synthetic tests và cải thiện data contract/access.
13. Báo kết quả theo từng target: VERIFIED/PENDING/UNKNOWN/EXCEPTION.

### Không tự xóa mọi evidence

Audit về sự cố có thể phải được giữ đúng scope; điều đó không cấp quyền sao chép raw dataset vào SIEM rồi lưu vô hạn. Dùng case references, evidence IDs và restricted artifacts khi thật cần.

## 46. Ma trận kiểm thử PII dataset từ nguồn tới model

Dùng **synthetic data** hoặc test datasets có quyền phù hợp; không sử dụng hồ sơ người thật hay secret đang hoạt động để test.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Dataset không có direct IDs nhưng có quasi-identifiers hiếm | Privacy review/label đúng, không mặc định anonymous |
| Source schema thêm `identity_number` | Curated allowlist không kéo cột mới |
| CSV input có nested PII trong JSON field | Detector/contract review, không pass-through |
| KPI chỉ cần count | Không ingest ảnh/OCR/email |
| Analyst tenant A query tenant B | Deny và không lộ existence |
| Analyst có `read_aggregate` gọi `export_raw` | Deny |
| Row-level permission ở warehouse | Còn hiệu lực ở BI connector/gateway |
| Unauthorized join giữa datasets | Join contract/permissions chặn |
| Small cell có một subject | Disclosure check/threshold review |
| Hai dashboard outputs có thể trừ để suy cá nhân | Differencing review/test |
| Email bị SHA-256 hash trần | Không coi anonymous |
| Tokenization vault bị analyst truy cập rộng | Deny/audit |
| HMAC token dùng chung nhiều tenants | Review linkage và key scope |
| Dataset `synthetic` có bản sao gần hệt training record | Memorization/re-identification test fail |
| Training/test chia rows cùng một subject | Split validation phát hiện leakage |
| Labels chứa sensitive attribute | Classification/purpose review |
| Feature store tạo inferred sensitive score | Label/rights/retention tương ứng |
| Online feature expired nhưng offline còn | Báo target pending, không all erased |
| Notebook `df.head()` chứa real email | Preview policy/CI checks fail |
| Experiment tracker auto-upload examples | Contract/export check fail |
| RAG chunk không thuộc tenant caller | Retrieval authz chặn trước prompt |
| Vector metadata chứa tên/filename | Classification/schema check |
| Delayed CDC reinsert tài liệu đã xóa | Tombstone/revision gate chặn |
| Prompt trace lưu OCR text | Logging/processor review fail |
| External AI provider chưa có approval | Không gửi raw |
| Provider `received` deletion request | Không tự coi hoàn tất |
| Xóa training parquet nhưng checkpoint còn | State partial; model impact review |
| Model output gắn subject để chấm điểm | Classification/access review |
| Membership inference test có dấu hiệu rủi ro | Review model/threat model, không bỏ qua |
| DP mechanism bỏ clipping/budget accounting | Không tuyên bố differential privacy bảo đảm |
| Backup restore từ version cũ | Quarantine + reapply ledger trước serving |
| File export đã tải nhưng source revoked | Recipient copy reconciliation |
| Audit event chứa raw text đã xóa | Test fail |
| Exception handler dump rejected rows | No-raw logging controls |
| Dataset retention đến hạn, hold còn hiệu lực | Restrict/hold-review, không xóa chứng cứ |
| Correction nguồn không propagate derived | Freshness/reconciliation test fail |
| Dashboard công khai từ dataset restricted | Output review/approval |
| Synthetic canary không thấy ở SIEM | Chỉ kết luận trong phạm vi test, không tuyệt đối |

### Phân nhóm test

1. **Schema/field:** allowlists, nested fields, free text, new columns.
2. **Row/tenant/access:** authenticated scope, export/train/infer rights.
3. **Linkage/privacy:** quasi-IDs, joins, small cells, temporal differencing.
4. **ML integrity/privacy:** subject split, duplicates, memorization, model outputs.
5. **RAG/AI:** retrieval authorization, prompt/trace, processor, vector lineage.
6. **Lifecycle:** correction, retention, deletion, backup restore, stale replay.
7. **Evidence:** policy versions, per-target verification, report semantics.

## 47. Synthetic canary và end-to-end assertions

Một fixture an toàn:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "SUBJECT-TEST-01",
  "caseRef": "CASE-TEST-104",
  "email": "synthetic-analytics-user@example.test",
  "documentText": "SYNTHETIC_DATASET_CANARY_8R3",
  "fakeToken": "FAKE_TOKEN_CANARY_8R3",
  "verificationStatus": "VERIFIED",
  "durationMs": 820,
  "classification": "RESTRICTED_TEST"
}
```

### Assertions mẫu

```text
GIVEN business question cần KPI theo ngày
WHEN curated dataset được tạo
THEN chỉ có completionDay, channelCode, counts và approved tenant scope
 AND không có email/documentText/fakeToken ở output
 AND raw test fields không được copy sang landing zone thường

GIVEN source thêm field identityNumber sau khi pipeline deploy
WHEN schema drift xảy ra
THEN contract reject/quarantine metadata-only hoặc omit field
 AND không tự xuất field mới sang training snapshot

GIVEN analyst tenant A thử join với record tenant B
WHEN query/export/train được thực thi
THEN resource/tenant authorization DENY
 AND không lộ sự tồn tại của record B

GIVEN RAG đã xóa source DOC-TEST-104 ở revision=6
WHEN delayed index update revision=5 được replay
THEN consumer không tái tạo chunk hoặc embedding cũ

GIVEN model training data bị xóa khỏi store
WHEN đánh giá trạng thái deletion
THEN dataset target có evidence riêng
 AND model-weight/unlearning state không tự VERIFIED

GIVEN backup snapshot trước deletion được restore
WHEN muốn mở serving cho BI/feature/RAG
THEN current deletion ledger và ACL được reconcile
 AND không xuất raw canary từ phiên bản cũ
```

### Giới hạn kiểm thử

Không tìm thấy canary ở các sink đã kiểm **không chứng minh mọi con đường chưa quan sát đều không có PII**, và canary synthetic không thay review về luật, purpose, model memorization hoặc processor obligations. Ghi **test run ID, versions, thời điểm, checker permissions, sink coverage và limitations**.

## 48. Monitoring, metrics và chất lượng kiểm soát

| Metric | Câu hỏi |
| --- | --- |
| `dataset_inventory_coverage` | Bao nhiêu datasets có owner/source/purpose/retention? |
| `field_classification_coverage` | Bao nhiêu columns/features được gắn nhãn? |
| `unknown_schema_fields` | Pipeline nhận fields chưa review? |
| `unapproved_pii_columns_detected` | Cột raw nào xuất ở sink không cho phép? |
| `cross_tenant_access_denials` | Có hành vi đọc/join/export sai scope? |
| `raw_export_approval_coverage` | Export có recipient/purpose review? |
| `small_cell_disclosure_findings` | Output có cohorts dễ suy luận? |
| `join_contract_violations` | Join ngoài purpose/scope? |
| `training_dataset_lineage_gaps` | Training snapshots không rõ nguồn/version? |
| `feature_store_stale_deletions` | Online/offline còn dữ liệu sau event? |
| `rag_acl_failures` | Truy xuất chunk trái quyền? |
| `pii_in_prompt_trace_findings` | AI instrumentation ghi raw? |
| `synthetic_canary_findings` | Sink nào phát hiện raw fixture? |
| `processor_ack_pending` | Vendor còn chưa xác nhận? |
| `retention_overdue_assets` | Datasets/artifacts quá hạn không có ngoại lệ? |
| `backup_restore_reintroduced_assets` | Restore hồi sinh dữ liệu đã xóa? |
| `model_privacy_test_failures` | Có rủi ro memorization/inference cần review? |
| `dataset_version_drift` | Training/serving dùng version không duyệt? |
| `evidence_gap_backlog` | Target nào chưa có verification? |
| `experiment_artifact_cleanup_lag` | Notebook/evaluation copies sống quá TTL? |

### Không lấy số càng cao càng tốt một cách máy móc

Một detector PII báo nhiều không chứng minh bảo vệ tốt nếu lý do là app liên tục sao raw tới lake. Một hệ ít alerts không chứng minh an toàn nếu detector không bao phủ notebook, model API, backups và vendor. Đo **coverage, precision/recall theo test, giảm raw tại nguồn, trạng thái unresolved và tính hữu dụng nghiệp vụ**.

## 49. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Chấp thuận purpose, phân loại, retention, dataset scope |
| **Data steward** | Field catalog, lineage, quality, governance metadata |
| **Data engineer** | Ingest projection, ETL contracts, target cleanup |
| **Analytics engineer** | Aggregate views, BI output privacy, access controls |
| **ML engineer** | Training/eval/model artifacts, features và versions |
| **AI/RAG engineer** | Retrieval authz, chunk/vector lineage, prompt/output limits |
| **Security/IAM** | Tenant/field permissions, egress/credential protection |
| **Privacy/legal** | Processing/rights/hold/processor obligations theo bối cảnh |
| **SRE/platform** | Storage, jobs, logs, backup restore, monitoring |
| **Processor owner** | Vendor contract, acknowledgment và bản sao |
| **Auditor/reviewer** | Bằng chứng theo scope và tính trung thực của report |

### Một thay đổi schema có thể là thay đổi chính sách

PR thêm `source_json_payload` vào curated dataset có thể phá field minimization dù pipeline vẫn chạy và unit tests “xanh”. Do đó review schema/output contracts phải liên quan owner dữ liệu, không chỉ code reviewer.

## 50. Lộ trình triển khai dataset PII controls

### Pha A — Phát hiện và lập bản đồ

1. Inventory data lake, warehouse, feature store, model registry, RAG, reports.
2. Tìm direct/indirect identifiers, free text, secrets, derived labels.
3. Gắn source/recipient/tenant/classification/purpose/owner/retention.
4. Xác định datasets đang dùng cho analytics, train, eval, inference và export.
5. Liệt kê copies trong notebooks, CI, processors, logs và backups.

### Pha B — Giảm dữ liệu và kiểm soát quyền

6. Thiết kế purpose-specific curated datasets.
7. Bỏ fields/rows/time granularity không cần **trước khi copy**.
8. Dùng schema allowlists, contract tests và fail-closed field drift.
9. Cấu hình row/column/resource authorization và tenant isolation.
10. Tách read/raw/export/train/infer/share entitlements.
11. Review quasi-identifier joins và small-group output.
12. Dùng synthetic data cho tests, kiểm generator memorization nếu học từ nguồn.
13. Gắn field/feature labels cho derived data.

### Pha C — AI/ML lifecycle

14. Version training/validation/evaluation datasets và lineage.
15. Quản lý experiment artifacts, model registry, feature store.
16. Kiểm provider/model egress và processor retention.
17. Test retrieval authorization, embedding metadata và prompt traces.
18. Đánh giá memorization/membership risks tương ứng threat model.
19. Định nghĩa deletion/correction impact tới model versions không quá lời.

### Pha D — Retention, kiểm chứng và vận hành

20. Triển khai dataset expiration, source deletion ledger và restore gate.
21. Tích hợp per-target cleanup cho warehouse, features, RAG, exports, vendor.
22. Kiểm replay/idempotency và stale-version reintroduction.
23. Chạy synthetic canary cùng negative tests xuyên sinks.
24. Theo dõi drift, unknown fields, permissions và copy inventory.
25. Phân quyền evidence, giữ audit metadata tối thiểu, đo unresolved backlog.
26. Rà mỗi khi schema, purpose, tenant, vendor, model hoặc region thay đổi.

## 51. Những lỗi thiết kế phổ biến

1. **Bỏ email rồi tuyên bố dataset anonymous**, quên quasi-identifiers.
2. **SELECT * vào data lake** rồi mới drop cột thừa trong notebook.
3. **Dataset không có owner, purpose, retention**, ai cũng dùng được.
4. **Hash SHA-256 số điện thoại rồi gọi anonymized**.
5. **Dùng stable token chung giữa tenants**, mở cross-dataset linkage.
6. **Cho analyst truy cập mapping vault** dù chỉ cần aggregate.
7. **Dùng k-anonymity như bảo đảm tuyệt đối**, bỏ sensitive-attribute inference.
8. **Gọi random noise là differential privacy**, không có accounting.
9. **Không kiểm small groups và differencing**, output aggregate vẫn lộ.
10. **Join datasets chỉ vì có khóa chung**, không review purpose.
11. **Không dùng tenant key khi join**, sai dữ liệu giữa tenants.
12. **Đặt RLS ở source nhưng export raw CSV tự do**.
13. **Chỉ check permission khi mở dashboard**, bỏ direct dataset API.
14. **Dùng read entitlement để train/infer/share**, không tách actions.
15. **Tự động nhận cột source mới**, vô tình kéo PII vào model.
16. **Schema fail rồi log full rejected row**, tạo copy mới.
17. **Không phân loại labels/derived scores**, coi mọi feature phi cá nhân.
18. **Gắn face/voice embeddings vào dataset public**, không đánh giá linkability.
19. **Không biết source version của feature**, khó correction/deletion.
20. **TTL online feature được coi offline snapshots cũng xóa**.
21. **Training/test split theo row**, cùng subject xuất hiện cả hai.
22. **Synthetic generator sao gần nguyên mẫu training**, gắn nhãn “fake” là xong.
23. **Notebook df.head() chứa PII được auto-save**, không có TTL.
24. **Experiment tracker ghi sample predictions/raw prompts**, rộng quyền.
25. **AI SDK tự ghi prompt/tool responses**, không inventory logging.
26. **Dùng vendor chưa duyệt vì “không train”**, bỏ logging/backup terms.
27. **RAG retrieval không kiểm ACL trước prompt**, model nhìn thấy dữ liệu trái quyền.
28. **Prompt instruction được xem thay authorization**, không đáng tin.
29. **Xóa chunk nhưng index cache/metadata còn**, thiếu lineage.
30. **Coi embeddings mặc định anonymous**, bỏ source/metadata/linkage.
31. **Xóa training dataset rồi tuyên bố model đã unlearned**, thiếu evidence.
32. **Không theo dõi model checkpoints và registry replicas**, artifact sống lâu.
33. **Output inference không được phân loại**, lộ sensitive attributes.
34. **Model monitoring ghi PII**, tạo dataset thứ hai.
35. **Restore từ snapshot cũ rồi mở serving**, hồi sinh dữ liệu đã xóa.
36. **CDC replay stale upsert**, tái tạo bản bị tombstone.
37. **Không có processor/subprocessor copy inventory**, không biết phạm vi xóa.
38. **Chỉ xóa hot warehouse**, bỏ Parquet exports/notebook/test/backups.
39. **Audit log chứa raw dataset**, mâu thuẫn minimization.
40. **Giữ dataset “để reproducible” vô hạn**, không có policy.
41. **Không review legal hold theo scope**, giữ toàn bộ tenant quá mức.
42. **Data classification không propagation**, feature vẫn nhãn thấp.
43. **Không review mục đích mới của analytics**, data reuse ngoài consent/basis.
44. **Thấy synthetic canary không rò rồi gọi production an toàn tuyệt đối**.
45. **Không kiểm authorization của verifier**, UNKNOWN bị ghi thành PASS.
46. **Cho đối tác tải raw rồi chỉ revoke link**, offline copy vẫn còn.
47. **Báo deleted=true khi vendor/backup pending**, đánh lừa người dùng.
48. **Không có schema/contract version**, không tái hiện quyết định cũ.
49. **Không tính rủi ro inference từ nhiều lần query**, chỉ xét một output.
50. **Không có owner cho exceptions**, dữ liệu tồn tại không thời hạn.

## 52. Bài thực hành tổng hợp: PII trong hệ analytics và AI hỗ trợ khách hàng

Một nền tảng hỗ trợ/xác minh giả lập có các assets:

- **A — Customer profile:** tên, email, số điện thoại, accountRef, tenant.
- **B — Verification document:** ảnh giấy tờ, OCR text và timestamp.
- **C — Support tickets:** free text, caseRef, assignment và status.
- **D — Verification events:** stage, result, duration, channel.
- **E — Data lake raw zone:** snapshot A–D.
- **F — Curated warehouse:** KPI theo ngày/region/channel, đôi khi giữ customerRef.
- **G — Feature store:** `recent_support_count`, `verification_risk_score`.
- **H — Training/evaluation:** dataset phân loại ưu tiên xử lý ticket.
- **I — RAG/vector store:** chunks OCR và support content.
- **J — Model provider:** dịch vụ embedding/generation/labeling.
- **K — BI dashboard:** KPI và drill-down.
- **L — Notebook/experiment tracker:** outputs, predictions, checkpoints.
- **M — Logs/telemetry:** prompt traces, SQL debug và errors.
- **N — Backup/test:** snapshots và restore clones.
- **O — Governance:** purpose/rights/hold/classification/deletion ledger.
- **P — Exports/partners:** CSV, email, external recipients.

### Tình huống

1. Team chỉ cần đo **tỷ lệ hoàn tất xác minh theo ngày/kênh**, nhưng ETL sao toàn A–D qua E bằng `SELECT *`.
2. F có email và raw OCR cùng bảng KPI; một analyst bật filter theo district và age.
3. G tạo score từ C/B, gắn customerRef, nhưng feature registry chưa phân loại lại.
4. H có cùng người trong train và test vì split theo row.
5. I lưu chunk chứa số giấy tờ; retrieval không filter tenant trước khi đưa vào prompt.
6. J nhận full prompt, provider contract chỉ phê duyệt dữ liệu trạng thái tối thiểu.
7. K có nhóm đếm bằng 1, tự cho dashboard public.
8. L log predictions với raw ticket text và không có artifact TTL.
9. M ghi request body/SQL parameters chứa identifier.
10. N chứa backup tạo trước thời điểm B bị xóa ở primary.
11. O ghi một yêu cầu xóa B/OCR theo retention; D vẫn cần cho KPI và một số mục đích độc lập.
12. P có file CSV đã gửi ra ngoài, link có thể revoke nhưng file tải về chưa xác minh.
13. Developer đề xuất hash email trong E rồi coi dataset “đã anonymize”.
14. Nhóm ML nói “đã xóa training dataset nên model đã quên hoàn toàn”.

### Nhiệm vụ

1. Lập **PII inventory/classification/lineage** cho A–P; xác định các trường direct/indirect/derived và bản sao.
2. Đề xuất curated schema **ít trường nhất** cho KPI và xử lý small groups.
3. Viết SQL hoặc pseudocode ETL không kéo A/B/C khi không cần.
4. Thiết kế policy YAML/schema contract cho F; nêu quyền read/export/train.
5. Review G/H: entity key, sensitive score, subject-level split, purpose và retention.
6. Mô tả kiểm soát cho I/J: retrieval authz, data minimization trước prompt, provider contract.
7. Đánh giá rủi ro tái định danh khi F có tuổi/district và K có filters liên tục.
8. Thiết kế retention của E–P, không dùng một thời hạn chung.
9. Xây deletion manifest cho B/OCR, gồm warehouse, feature, RAG, training/eval, processor, logs, backup.
10. Nêu vì sao không thể tuyên bố model đã unlearned khi chỉ xóa một file.
11. Thiết kế restore gate với deletion ledger và source revision, chống stale CDC.
12. Đề xuất ít nhất ba test dương, tám test âm, một processor/restore test và một canary.
13. Viết báo cáo audit trung thực có pending/unknown.

### Hướng giải

| Asset/vấn đề | Hướng xử lý | Căn cứ |
| --- | --- | --- |
| A/B/C không cần cho KPI | Không ingest vào KPI dataset | Purpose minimization |
| D event stage/status/duration | Dùng scoped projection và aggregate | Đáp ứng câu hỏi vận hành |
| E raw zone quá rộng | Hạn quyền/copy, giảm/đặt TTL, cleanup theo policy | Raw assets rủi ro cao |
| F email/OCR ngoài scope | Loại khỏi output/schema; review bản cũ | Data contract |
| F quasi-IDs | Generalize, review linkage/small cells | Không tự anonymous |
| G risk score | Phân loại derived sensitive, purpose riêng | Dẫn xuất còn liên kết subject |
| H split theo row | Chuyển sang subject/group split khi phù hợp | Tránh leakage |
| I chunks chứa PII | Review need, kiểm ACL trước retrieval, source lineage | RAG có bản text |
| J full prompt ngoài contract | Ngừng unapproved egress, processor review | Sharing scope |
| K public count=1 | Disclosure review, suppress/aggregate theo risk | Small-group inference |
| L notebook artifacts | Synthetic preview, TTL, IAM, cleanup | Bản copy mới |
| M raw logging | Structured metadata, scrub + incident review | Logging minimization |
| N old backup | Restore quarantine/reapply deletion ledger | Tránh rehydration |
| O deletion decision | Target-specific cleanup, hold/retention review | Không xóa nhầm D hợp lệ |
| P CSV đã tải | Recipient reconciliation, không chỉ revoke URL | Offline copy tồn tại |

**Ba test dương:** KPI curated chỉ có allowed fields/counts; RAG chỉ trả chunks đã xác minh tenant và purpose; deletion workflow xử lý B/OCR đúng source revision mà không xóa D có retention hợp lệ.

**Tám test âm:** source thêm email field; RLS bị bypass sau export; small cell lộ một người; hash email bị coi anonymous; split train/test cùng subject; RAG cross-tenant chunk; prompt trace chứa OCR; processor `RECEIVED` bị coi `DELETED`; notebook save raw PII; backup restore trước ledger; stale CDC reinsert; audit chứa raw data.

**Test processor:** J chỉ xác nhận received nhưng backup/subprocessor chưa ACK thì trạng thái phải pending. **Test restore:** N phục hồi trong cách ly, áp current deletion ledger trước phục vụ dashboard/feature/RAG. **Canary:** Chuỗi `SYNTHETIC_DATASET_CANARY_8R3` không xuất ở các sinks cấm theo tập kiểm đã xác định.

### Báo cáo ví dụ

```text
Scope: Case KPI curated dataset and related derived assets.
Purpose: Approved operational verification KPI.
Contract: CASE-KPI-DAILY-V1 (example).

Verified within tested scope:
- Curated output uses only approved fields.
- Tenant-scoped aggregate API passed authorization checks.
- Source deletion decision for document B was recorded.

Pending/unknown:
- Historical raw copy E and notebook artifacts L.
- RAG/vector and training/evaluation versions derived from B.
- Provider J and external CSV recipient P.
- Backup/restore reconciliation N and legacy logs M.
- Model-weight influence/unlearning not assessed.

Conclusion: DATASET_RECONCILIATION_PENDING.
No basis to claim ALL_PII_REMOVED or MODEL_FULLY_UNLEARNED.
```

Đây là báo cáo **tình huống giả lập**, không phải bằng chứng hệ thống thực tế đã đạt tuân thủ.

## 53. Câu hỏi tự kiểm tra

1. Xóa email khỏi bảng có đủ kết luận dataset anonymous không?
2. Hash SHA-256 một số điện thoại có bảo đảm không thể nhận diện không?
3. Một bảng aggregate nhóm chỉ một người có thể lộ thông tin không?
4. Dùng `SELECT *` vào raw lake rồi chỉ chọn hai cột ở dashboard có đạt minimization ngay từ nguồn không?
5. Row-level security ở warehouse có tự bảo vệ CSV đã export không?
6. Dữ liệu inferred `risk_score` gắn customerRef có thể là dữ liệu liên quan cá nhân không?
7. Pseudonymous token có nên được bảo vệ và có retention riêng không?
8. Dataset synthetic học từ raw có thể ghi nhớ mẫu hiếm không?
9. Random row split có thể làm cùng subject xuất hiện train và test không?
10. Embeddings không chứa raw text có mặc nhiên anonymous không?
11. RAG cần kiểm ACL ở retrieval trước khi đưa chunk vào prompt không?
12. “Provider không train trên request” có đủ khẳng định không còn provider logs/backup không?
13. Xóa Parquet training dataset có chứng minh weights đã unlearned không?
14. Một schema với `additionalProperties: false` có tự bảo vệ dữ liệu khi không có validator không?
15. Khi source bị xóa, có cần kiểm online/offline feature stores và artifact versions không?
16. Backup restore có thể hồi sinh row đã xóa nếu không áp ledger không?
17. DP có cần định nghĩa adjacency, ε/δ, clipping và composition không?
18. Một model output chỉ là số vẫn có thể tiết lộ thuộc tính nhạy cảm nếu gắn subject không?
19. Có thể giữ audit metadata tối thiểu mà không giữ raw source trong evidence không?
20. Có nên báo `ALL_PII_REMOVED` khi processor/backup/model impact còn unknown không?

**Đáp án:** Câu 1, 2, 4, 5, 10, 12–14 và 20 là **không**. Các câu 3, 6–9, 11, 15–19 là **có**. Lý do cốt lõi: **privacy phụ thuộc dữ liệu, khả năng liên kết, mục đích, người nhận, nguồn và mọi bản dẫn xuất**, không chỉ tên cột hoặc một phép biến đổi.

## Ghi nhớ

**PII trong dataset không chỉ là email, họ tên hoặc số giấy tờ.** Quasi-identifiers, pseudonymous IDs, free text, inferred scores, labels, embeddings, model outputs và những phép join có thể tiếp tục liên kết hoặc tiết lộ thông tin cá nhân. Hãy bắt đầu từ **business question, processing purpose, classification, source/subject/tenant scope và data inventory**, rồi **lọc cột, dòng, thời gian và mức chi tiết trước khi sao chép** thay vì đẩy raw qua lake/feature store rồi mới mask ở cuối. **Hashing, tokenization, k-anonymity, synthetic generation hay differential privacy chỉ là những kỹ thuật có phạm vi và điều kiện**, không tự cấp quyền sử dụng dữ liệu hoặc bảo đảm ẩn danh tuyệt đối. Trong analytics/AI, phải quản trị cả **curated datasets, joins, BI outputs, online/offline features, train/validation/test splits, notebooks, RAG chunks, embeddings, prompts, providers, model artifacts, logs, exports và backups**. Tách quyền **read, join, train, infer, export, share và delete**; phiên bản hóa schema/policy, ghi lineage, retention và kiểm thử synthetic canary, small-group inference và cross-tenant access. Khi nguồn bị correction, revoked hoặc deleted, **reconcile bản dẫn xuất và restore từ backup trước serving**, báo **VERIFIED/PENDING/UNKNOWN** theo target và **không tuyên bố model đã quên** nếu không có quy trình, bằng chứng và giới hạn kiểm chứng phù hợp. Mục tiêu cuối cùng là **analytics/AI hữu ích cho mục đích được phê duyệt mà không giữ, liên kết hoặc chia sẻ dữ liệu cá nhân nhiều hơn mức cần thiết**.
