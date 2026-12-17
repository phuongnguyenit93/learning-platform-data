# Bàn giao tập huấn luyện có phiên bản, nguồn gốc và kiểm tra tái lập theo ngày chốt

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa một **tập huấn luyện đã chốt** bằng phạm vi bản ghi, thời điểm chốt, phiên bản dữ liệu, mã biến đổi, schema, contract và nguồn gốc; phân biệt việc tái chạy pipeline với việc tái lập đúng một artifact đã bàn giao.
2. Xây dựng dữ liệu đặc trưng theo **point-in-time (PIT)** mà không dùng thông tin chưa sẵn sàng tại mốc dự báo; giải thích riêng `event_at`, `available_at` và thời điểm chốt tập dữ liệu.
3. Viết SQL chọn **bản ghi hợp lệ có `event_at` mới nhất** cho từng khách hàng và mốc dự báo, kể cả trường hợp không có đặc trưng; kiểm tra sai lệch nếu chỉ lọc `event_at`.
4. Chuẩn bị `entity_df` và bảng PIT-safe làm đầu vào cho bài thực hành **Feast**; biết rằng một phép join chuẩn theo event timestamp không tự chứng minh đã kiểm availability.
5. Ghi nhận provenance, chất lượng, số liệu thiếu, fingerprint, snapshot/offset và log phục vụ online để so sánh **offline–online consistency** có bằng chứng.
6. Áp dụng tư duy phiên bản, quyền tại thời điểm truy vấn, chỉ mục, cache và tombstone cho **RAG**, ngăn trả nội dung đã thu hồi quyền hoặc đã xóa dù index đồng bộ chậm.
7. Lập gói bàn giao, runbook tái dựng, bộ test chấp nhận và nhật ký truy vấn theo **đúng** tình huống thực hành `du-lieu-cho-ml-va-rag`.

## 1. Dữ liệu cho ML và RAG không chỉ là một file đầu vào

Trong Data Engineering, một pipeline có thể thu thập sự kiện bằng CDC, chuẩn hóa trong Spark, kiểm tra bằng dbt/DataOps, lưu trên warehouse/lakehouse rồi chuyển sang huấn luyện mô hình hoặc tạo chỉ mục truy xuất RAG. Tập được tạo ở thời điểm hôm nay **không tự động tương đương** dữ liệu mà mô hình hoặc hệ thống tìm kiếm thực sự có thể dùng ở một thời điểm quá khứ.

Có hai bài toán cần giải song song:

- **ML theo thời điểm dự báo:** mô hình phải dùng đúng các đặc trưng đã **phát sinh và sẵn sàng** khi dự báo được thực hiện. Nếu huấn luyện bằng dữ liệu ghi nhận sau mốc dự báo, kết quả offline có thể quá tốt so với thực tế: *data leakage*.
- **RAG theo thời điểm truy cập:** kết quả retrieval phải tuân thủ **quyền và phiên bản hiện hành tại lúc đọc**. Một embedding hoặc đoạn tài liệu còn nằm trong search index không tạo quyền tiếp tục dùng nó sau khi nguồn thu hồi quyền hay xóa tài liệu.

Điểm chung là cùng một yêu cầu: **tái lập được phiên bản đúng trong ranh giới thời gian và quyền đúng**. Nhưng ranh giới cụ thể khác nhau. ML quan tâm tính sẵn sàng trước lúc dự báo; RAG cần áp lại chính sách quyền ngay ở thời điểm yêu cầu, kể cả khi dữ liệu được lập chỉ mục từ trước.

### 1.1. Bốn câu hỏi khi bàn giao

| Câu hỏi | Với ML | Với RAG |
| --- | --- | --- |
| **Dữ liệu nào?** | Tập entity, nhãn, đặc trưng, schema và giá trị thiếu | Tập tài liệu, các đoạn, metadata, embedding và index |
| **Phiên bản nào?** | Snapshot, feature definition, code, label rule, cutoff | Document version, chunking/model version, index generation và ACL revision |
| **Tại lúc nào được dùng?** | `event_at <= prediction_at` và `available_at <= prediction_at` | Quyền và trạng thái xóa tại **request time**, nội dung thuộc phiên bản đang được công bố |
| **Chứng cứ nào?** | PIT test, row count, hashes, lineage, online audit | Query audit, auth decision, index version, cache checks, revoke/delete tests |

Một đường dẫn file hoặc tag model như `latest` không đủ để tái lập. Từ `latest` có thể đổi đích, một truy vấn trên table mutable có thể thấy dữ liệu mới, còn việc xóa một document có thể làm tập kiểm thử search trong quá khứ không còn tồn tại nguyên trạng.

### 1.2. Phân biệt “ngày chốt” và “mốc dự báo”

**Mốc dự báo (`prediction_at`)** là thời điểm mô hình thực sự cần dự đoán cho từng entity. Một tập huấn luyện có thể gồm hàng nghìn mốc khác nhau.

**Thời điểm chốt (`dataset_cutoff_at`)** là mốc pipeline tuyên bố đã cố định các nguồn và kết quả để bàn giao phiên bản `training_dataset_vN`. Thời điểm chốt giúp tái lập cùng dữ liệu đầu vào, nhưng **không cho phép** dùng giá trị chưa sẵn sàng tại mốc dự báo lịch sử.

Ví dụ một đặc trưng phát sinh lúc 08:50, sẵn sàng lúc 09:20 và dataset được chốt lúc 18:00. Nó có thể có trong snapshot cuối ngày, nhưng **không hợp lệ** cho một dự báo thực hiện lúc 09:00.

Khi dữ liệu phục vụ nhãn (label) chỉ biết sau mốc dự báo, cần một **label maturity rule** riêng. Việc được phép dùng label tương lai để huấn luyện có giám sát không có nghĩa được phép dùng giá trị tương lai đó làm feature đầu vào.

## 2. Hợp đồng bàn giao tập huấn luyện có thể tái lập

Một gói bàn giao nên có **manifest bất biến** liên kết tập dữ liệu với dữ liệu nguồn và mã tạo dữ liệu. Bản ghi này phục vụ đối soát, chạy lại, audit và bàn giao giữa Data Engineering với ML Engineering/Data Science.

| Trường manifest | Tác dụng | Ví dụ về dạng giá trị |
| --- | --- | --- |
| `dataset_id`, `dataset_version` | Định danh artifact duy nhất | `customer_features_pit`, `v1` |
| `cutoff_at_utc` | Mốc chốt tập dữ liệu | Timestamp UTC do pipeline ghi lại |
| `source_snapshot_ids` | Cố định bảng/partition nguồn | Iceberg snapshot ID, Delta version, warehouse snapshot |
| `stream_positions` | Cố định luồng khi có CDC | Topic/partition/offset hoặc source LSN |
| `transform_git_sha` | Mã tạo tập dữ liệu | Commit được kiểm thử |
| `feature_def_version` | Logic, đơn vị, semantics của đặc trưng | Hash/phiên bản contract |
| `schema_fingerprint` | Phát hiện đổi field, type, nullable | Hash chuẩn hóa schema |
| `feature_time_policy` | Luật point-in-time và tie-break | `event_at <= t AND available_at <= t` |
| `label_rule_version` | Cách sinh nhãn và độ trưởng thành | Định nghĩa, horizon, cutoff riêng |
| `storage_uri`, `content_checksum` | Tìm và kiểm tra bytes artifact | URI có version và checksum |
| `row_count`, `missing_count` | Kiểm định số liệu bàn giao | Theo từng nhóm/tập hợp |
| `quality_report_id` | Liên kết kết quả kiểm thử | Report cùng run/version |
| `lineage_run_id` | Truy xuất nguồn và các bước biến đổi | Run của Spark/dbt/orchestrator |
| `online_audit_ref` | Đối chiếu feature thực tế đã phục vụ | Log có quyền phù hợp |
| `owner`, `classification`, `retention` | Trách nhiệm, privacy, vòng đời | Team và chính sách được duyệt |

**Nguyên tắc:** version của bảng, version của code và version của hợp đồng đặc trưng đều cần được xác định. Có cùng Git SHA nhưng nguồn đã bị ghi lại vẫn có thể cho kết quả khác. Có cùng snapshot nhưng SQL/feature definition thay đổi cũng không tái lập đúng.

### 2.1. Manifest minh họa

~~~yaml
# Ví dụ khái niệm; không phải schema có sẵn của Feast hay MLflow.
dataset:
  id: customer_features_pit
  version: v1
  cutoff_at_utc: "<UTC cutoff of materialization>"
  artifact_uri: "<immutable object/table version>"
  content_checksum: "<checksum of exported artifact>"
  schema_fingerprint: "<canonical schema digest>"

sources:
  - asset: feature_events
    snapshot_id: "<pinned source version>"
    lineage_run_id: "<run id>"

logic:
  transform_git_sha: "<commit SHA>"
  feature_definition_version: v1
  time_filter: "event_at <= prediction_at AND available_at <= prediction_at"
  select: "latest event_at among eligible rows"
  timezone: UTC
  missing_policy: "preserve NULL, never silently fill 0"

verification:
  row_count: "<actual count>"
  missing_count: "<actual count>"
  quality_report_id: "<report id>"
  online_audit_reference: "<access-controlled log reference>"
~~~

Những placeholder phải được hệ thống build thay bằng **giá trị thật được đo/ghim**. Không thể chỉ viết `latest` hoặc tên bảng mutable rồi coi đây là manifest đã khóa.

### 2.2. Tái lập kỹ thuật và tái lập ngữ nghĩa

- **Byte-for-byte reproducibility:** bytes/checksum của export lặp lại đúng, có thể cần format, sắp thứ tự, nén và serialization được cố định.
- **Semantic reproducibility:** cùng tập entity, feature values, nullability và policy, dù thứ tự dòng hoặc file encoding khác; nên so checksum theo khóa/giá trị đã chuẩn hóa.
- **Historical serving fidelity:** tập offline khớp dữ liệu hệ thống thực sự trả trong lịch sử, với giới hạn log/TTL/cập nhật. Đây là bài toán khó hơn vì một feature *đủ điều kiện sẵn sàng* chưa chắc đã được online store cập nhật kịp.

Nếu test bytes thất bại nhưng so theo khóa/giá trị pass, cần ghi đúng mức tái lập được. Nếu hai pipeline tạo ra giá trị khác nhau, phải lưu **các khóa lệch và nguyên nhân**, không chỉ chấp nhận vì row count bằng nhau.

## 3. Point-in-time correctness: hai đồng hồ quan trọng

Với một feature record có:

- `event_at`: lúc sự kiện/thực tế nghiệp vụ phát sinh;
- `available_at`: lúc giá trị feature đã sẵn sàng cho đường phục vụ cần xét;
- `prediction_at`: lúc cần đưa feature vào mô hình.

Hàng `f` hợp lệ cho dự báo `p` khi đồng thời:

~~~text
f.customer = p.customer
AND f.event_at <= p.prediction_at
AND f.available_at <= p.prediction_at
~~~

Trong các hàng hợp lệ của cùng khách hàng, chọn **hàng có `event_at` lớn nhất**. Trong tình huống thực tế nếu có nhiều hàng cùng `event_at`, cần quy tắc tie-break đáng tin, chẳng hạn `source_version` hoặc `source_sequence`, và phải được ghi trong contract. Không tự chọn tùy ý vì thứ tự trả hàng của database có thể thay đổi.

### 3.1. Những lỗi PIT điển hình

- Chỉ lọc `event_at <= prediction_at`, bỏ `available_at` → dùng dữ liệu phát sinh trước nhưng chưa kịp phục vụ.
- Chỉ lọc `available_at <= prediction_at`, rồi chọn `available_at` mới nhất → có thể chọn một quan sát **cũ về mặt nghiệp vụ** dù được tính/xuất muộn.
- Dùng thời điểm ingestion của bản export thay cho availability thực sự của feature serving → sai lịch sử.
- Dùng feature table mới nhất để train cho mọi prediction cũ → hindsight leakage.
- Tự chuyển feature chưa có thành `0` → không phân biệt thiếu dữ liệu với giá trị số 0 có ý nghĩa.
- Không gắn cutoff của snapshot → hai lần chạy có thể thấy bản backfill mới và cho “lịch sử” khác.
- Trộn timezone/clock → sự kiện tới đúng phút ranh giới bị tính trước hoặc sau sai.

### 3.2. Khi nào `available_at` phải đại diện cho đường online?

Một feature có thể có nhiều thời điểm:

~~~text
business event -> source commit -> CDC ingest -> Spark compute
               -> feature materialization -> online store visible
~~~

Nếu mục tiêu tái lập **dữ liệu mô hình đã thật sự đọc được**, `available_at` cần đại diện cho mốc phù hợp với đường serving online, hoặc phải có log online để xác minh. Một feature đã xuất hiện trong offline table lúc 09:15 nhưng mãi 09:18 online store mới cập nhật không nên được mô tả là đã được phục vụ lúc 09:16.

Trong bài tập, tuân thủ đúng `available_at` đã cho như điều kiện hợp lệ. Khi triển khai thực tế, phải xác nhận nguồn nào tạo timestamp này, độ chính xác clock và có đo được thời điểm visibility hay không.

## 4. Bài thực hành ML: dựng lại dữ liệu có thể dùng tại thời điểm dự báo

**Practice context:** `du-lieu-cho-ml-va-rag`, nhánh **“Dựng lại dữ liệu có thể dùng tại thời điểm dự báo”**.

Dùng **đồng hồ UTC trong cùng một ngày**. Mỗi hàng feature chỉ hợp lệ khi **cả `event_at` và `available_at` đều không sau `prediction_at`**. Trong các hàng hợp lệ của cùng khách hàng, chọn `event_at` mới nhất. Không có `PRACTICE_CONTEXT` nào khác cần gộp vào số liệu bài này.

### 4.1. Dữ liệu gốc giữ nguyên

~~~csv
customer,event_at,available_at,value
C1,08:00,08:05,10
C1,08:50,09:20,25
C1,09:10,09:15,30
C2,08:30,09:10,60
~~~

Các yêu cầu dự báo:

| Khách hàng | Mốc dự báo UTC | Điều cần dựng lại |
| --- | --- | --- |
| C1 | 08:04 | Giá trị có thể dùng tại 08:04 |
| C1 | 09:00 | Giá trị có thể dùng tại 09:00 |
| C1 | 09:15 | Giá trị có thể dùng tại 09:15 |
| C1 | 09:25 | Giá trị có thể dùng tại 09:25 |
| C2 | 09:00 | Giá trị có thể dùng tại 09:00 |
| C2 | 09:10 | Giá trị có thể dùng tại 09:10 |

**Nhiệm vụ trước khi xem lời giải:**

1. Với từng hàng yêu cầu, liệt kê feature records đủ hai điều kiện, rồi chọn hàng có `event_at` muộn nhất.
2. Viết SQL thực thi đúng quy tắc, giữ được cả yêu cầu **không có hàng phù hợp**.
3. Chạy riêng C1 lúc 09:00 khi chỉ lọc `event_at`, cho biết kết quả sai và lý do.
4. Dựng entity input và nguồn feature **đã kiểm availability** cho thực hành Feast; không giả định Feast mặc định xử lý `available_at` như luật bài.
5. Đối chiếu tập PIT với giá trị online đã **thực sự phục vụ** ở các mốc nếu có audit; ghi version, thời điểm chốt và các khóa lệch.
6. Giữ nguyên các giá trị thiếu (`NULL`/missing), không tự chuyển thành số `0`.

### 4.2. SQL point-in-time trên mẫu: PostgreSQL

Do mọi giờ nằm trong **cùng một ngày UTC** và bài chỉ cung cấp giờ-phút, ví dụ sau dùng `TIME` để tránh tự bịa ngày lịch. Đây là **truy vấn chạy được theo cú pháp PostgreSQL** cho mẫu; production cần lưu UTC timestamps có ngày/múi giờ như `TIMESTAMPTZ`.

~~~sql
WITH feature_events(customer, event_at, available_at, value) AS (
    VALUES
        ('C1', TIME '08:00', TIME '08:05', 10),
        ('C1', TIME '08:50', TIME '09:20', 25),
        ('C1', TIME '09:10', TIME '09:15', 30),
        ('C2', TIME '08:30', TIME '09:10', 60)
),
prediction_requests(request_id, customer, prediction_at) AS (
    VALUES
        (1, 'C1', TIME '08:04'),
        (2, 'C1', TIME '09:00'),
        (3, 'C1', TIME '09:15'),
        (4, 'C1', TIME '09:25'),
        (5, 'C2', TIME '09:00'),
        (6, 'C2', TIME '09:10')
)
SELECT
    p.request_id,
    p.customer,
    p.prediction_at,
    f.value AS feature_value,
    f.event_at AS selected_event_at,
    f.available_at AS selected_available_at
FROM prediction_requests AS p
LEFT JOIN LATERAL (
    SELECT
        e.value, e.event_at, e.available_at
    FROM feature_events AS e
    WHERE e.customer = p.customer
      AND e.event_at <= p.prediction_at
      AND e.available_at <= p.prediction_at
    ORDER BY e.event_at DESC
    LIMIT 1
) AS f ON TRUE
ORDER BY p.request_id;
~~~

**Vì sao `LEFT JOIN LATERAL`?** Với mỗi yêu cầu `p`, subquery có thể chọn hàng hợp lệ mới nhất; `LEFT JOIN` vẫn giữ yêu cầu ngay cả khi không có feature, khi đó các cột `f.*` là `NULL`. Bốn hàng nguồn không có trường hợp hòa `event_at`; nếu production có hòa, hãy thêm `ORDER BY e.event_at DESC, e.source_version DESC` (hoặc sequence đáng tin tương ứng) và test quyết định ổn định.

Không dùng `COALESCE(f.value,0)` trong truy vấn này: **không có feature** khác về nghĩa so với **giá trị feature bằng 0**.

### 4.3. Kết quả đúng và giải thích từng mốc

| Khách hàng | Prediction UTC | Feature value | `event_at` được chọn | `available_at` | Vì sao? |
| --- | --- | ---: | --- | --- | --- |
| C1 | 08:04 | **Chưa có dữ liệu** | — | — | Hàng 08:00 chưa sẵn sàng tới 08:05 |
| C1 | 09:00 | **10** | 08:00 | 08:05 | Hàng 08:50 chỉ sẵn sàng 09:20 |
| C1 | 09:15 | **30** | 09:10 | 09:15 | `available_at` đúng bằng mốc dự báo là hợp lệ |
| C1 | 09:25 | **30** | 09:10 | 09:15 | Giá trị 25 đã sẵn sàng 09:20, nhưng `event_at=08:50` cũ hơn 09:10 |
| C2 | 09:00 | **Chưa có dữ liệu** | — | — | Hàng 08:30 chưa sẵn sàng đến 09:10 |
| C2 | 09:10 | **60** | 08:30 | 09:10 | Hàng vừa sẵn sàng đúng mốc dự báo |

**Kiểm tra riêng C1 lúc 09:00 nếu chỉ lọc thời điểm phát sinh:**

~~~sql
-- Phản ví dụ: SAI vì không lọc available_at.
WITH feature_events(customer, event_at, available_at, value) AS (
    VALUES
      ('C1', TIME '08:00', TIME '08:05', 10),
      ('C1', TIME '08:50', TIME '09:20', 25),
      ('C1', TIME '09:10', TIME '09:15', 30)
)
SELECT value, event_at, available_at
FROM feature_events
WHERE customer = 'C1'
  AND event_at <= TIME '09:00'
ORDER BY event_at DESC
LIMIT 1;
-- Kết quả SAI: 25 (event_at 08:50, available_at 09:20).
-- Kết quả ĐÚNG theo cả hai điều kiện: 10.
~~~

Ở C2 lúc 09:00, lọc chỉ `event_at` cũng có thể trả **60**, dù feature chưa sẵn sàng tới 09:10. Điều này cho thấy lỗi leakage không chỉ xuất hiện ở C1.

**Một phản ví dụ khác:** nếu chọn hàng có `available_at` mới nhất trong số đã hợp lệ ở **C1 lúc 09:25**, sẽ chọn 25 (sẵn sàng 09:20) thay vì 30 (sẵn sàng 09:15). Theo đề, tiêu chí chọn là **`event_at` mới nhất**, nên đáp án vẫn là **30**.

### 4.4. Đóng băng tập yêu cầu và output PIT

Trong bài tập có **6 yêu cầu dự báo** và **4 feature records nguồn**. Tập PIT chuẩn có:

- 6 hàng theo `request_id`, không được rơi các hàng thiếu feature;
- 4 hàng có `feature_value` khác `NULL`;
- 2 hàng có `NULL`: `C1@08:04` và `C2@09:00`;
- giá trị theo thứ tự yêu cầu: **NULL, 10, 30, 30, NULL, 60**.

Một artifact như `pit_features_v1` có thể chứa:

~~~text
request_id,customer,prediction_at,feature_value,source_event_at,source_available_at
1,C1,08:04,NULL,NULL,NULL
2,C1,09:00,10,08:00,08:05
3,C1,09:15,30,09:10,09:15
4,C1,09:25,30,09:10,09:15
5,C2,09:00,NULL,NULL,NULL
6,C2,09:10,60,08:30,09:10
~~~

Đoạn trên mô tả **sản phẩm đã chuẩn hóa**, không phải source CSV mới cần người học tự tìm. Nên xuất trong định dạng có schema rõ: `feature_value` nullable, hai trường thời gian UTC, `request_id` duy nhất, `customer` không null; không xuất chuỗi “NULL” làm dữ liệu text trong bảng phân tích.

### 4.5. Kiểm định chống leakage

Bộ test nhỏ nhưng hiệu quả:

| Kiểm tra | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| PIT event | `source_event_at <= prediction_at` khi có feature | **0** dòng vi phạm |
| PIT availability | `source_available_at <= prediction_at` khi có feature | **0** dòng vi phạm |
| Latest eligible | Không tồn tại feature hợp lệ có `event_at` mới hơn hàng đã chọn | **0** dòng vi phạm |
| Exact request coverage | Mỗi `request_id` xuất đúng một hàng | **6** hàng, **6** khóa |
| Missing preserved | Không có hàng hợp lệ → `feature_value IS NULL` | **2** hàng |
| Boundary equality | C1 09:15 và C2 09:10 được phép dùng record `available_at = prediction_at` | **30**, **60** |
| Replay/rebuild | Cùng snapshot và code → cùng kết quả theo khóa | Không drift |
| Wrong-event-only regression | C1 09:00 không được trả 25 | Bắt lỗi nếu chỉ lọc event time |

Các điều kiện có thể tự động hóa trong test SQL, Spark DataFrame hoặc dbt nếu hệ thống lưu đủ provenance của hàng đã chọn.

## 5. Chuẩn bị đầu vào có kiểm soát availability cho Feast

Feast giúp quản lý feature definitions và truy xuất features giữa offline/online theo khả năng của phiên bản triển khai. Tuy nhiên, **point-in-time join theo event timestamp không tự đồng nghĩa phép lọc `available_at <= prediction_at`** của bài này. Cần kiểm tra semantics của `FeatureView`, source timestamp, created timestamp, TTL và offline store đang sử dụng.

### 5.1. Chuẩn bị `entity_df` đúng mốc dự báo

Feast historical retrieval thường nhận một tập entity rows với `event_timestamp` dùng làm mốc PIT. Mẫu sau cố định một **ngày UTC tùy chọn cho việc biểu diễn Timestamp** vì đề chỉ cho giờ-phút trong cùng một ngày; việc chọn ngày làm mốc kỹ thuật **không đổi** thứ tự hay kết quả của dữ kiện.

~~~python
import pandas as pd
from datetime import datetime, timezone

# Ngày 2026-12-16 là mốc kỹ thuật minh họa để chuyển TIME thành
# datetime UTC cho ví dụ Feast; đề bài chỉ yêu cầu "cùng một ngày UTC".
rows = [
    (1, "C1", "08:04"),
    (2, "C1", "09:00"),
    (3, "C1", "09:15"),
    (4, "C1", "09:25"),
    (5, "C2", "09:00"),
    (6, "C2", "09:10"),
]

def utc_in_exercise_day(hhmm: str) -> datetime:
    hour, minute = map(int, hhmm.split(":"))
    return datetime(2026, 12, 16, hour, minute, tzinfo=timezone.utc)

entity_df = pd.DataFrame(
    [
        {
            "request_id": request_id,
            "customer": customer,
            "event_timestamp": utc_in_exercise_day(prediction_hhmm),
        }
        for request_id, customer, prediction_hhmm in rows
    ]
)
~~~

**Phải giữ cả `request_id`** để có thể so cùng một prediction nhiều lần và liên kết tới log online. Cột `event_timestamp` trên entity DataFrame là thời điểm dự báo, **không phải** thời điểm feature được tạo.

### 5.2. Hai cách tích hợp an toàn về ngữ nghĩa

**Cách A – tạo tập PIT-safe độc lập trước khi dùng cho training (khuyến nghị minh họa):**

1. Dùng SQL mục 4.2 trên source snapshot đã ghim để tạo bảng `pit_features_v1` với cả `request_id`, `customer`, `prediction_at`, giá trị, `source_event_at`, `source_available_at`.
2. Xác minh sáu hàng/giá trị và các bất biến PIT; đóng băng phiên bản, schema, mã biến đổi và cutoff.
3. Bàn giao artifact đã kiểm cho training/feature pipeline, liên kết manifest. Feast có thể là nơi đăng ký/tra cứu feature definitions nếu thiết kế adapter cho artifact này, nhưng **không được chạy thêm một phép PIT join ngây thơ làm thay đổi kết quả**.
4. Nếu cần truy xuất qua Feast như một `FeatureView`, một phương án bài tập là tạo **request-scoped feature source** keyed bằng `request_id`, `event_timestamp = prediction_at`, chứa `feature_value` đã chốt. `request_id` ở đây là entity key tổng hợp dành cho training artifact, **không phải khóa khách hàng để materialize online**.
5. So lại output truy xuất với bảng PIT gốc theo `request_id`, gồm các hàng null; chỉ bàn giao khi kết quả trùng.

**Cách B – engine/offline store có extension PIT theo availability:**

Một số nền tảng có thể hỗ trợ SQL tùy chỉnh hoặc materialization logic kết hợp `event_at` và `available_at`. Khi đó vẫn phải kiểm tra bằng chính sáu yêu cầu trong bài, vì **chỉ cấu hình `event_timestamp`, `created_timestamp` hoặc TTL không bảo đảm đúng quy tắc** trên mọi phiên bản/nguồn Feast.

### 5.3. Bẫy khi dùng `available_at` làm event timestamp

Một cách sửa leakage có vẻ đơn giản là đổi event timestamp của feature từ `event_at` sang `available_at`. Nhưng điều này **đổi luôn tiêu chí “mới nhất”**.

Tại **C1 09:25**:

- Feature giá trị **25** phát sinh 08:50, sẵn sàng 09:20.
- Feature giá trị **30** phát sinh 09:10, sẵn sàng 09:15.

Nếu join “latest by availability”, hệ thống chọn **25**, sai quy tắc của đề. Quy tắc cần giữ là **lọc theo availability, xếp hạng theo event time**. Một adapter không hỗ trợ cả hai chiều thời gian phải chuyển phần lọc/rank vào bước chuẩn bị PIT-safe trước khi dùng.

### 5.4. Mã truy xuất Feast ở mức minh họa

Ví dụ dưới đây dùng API kiểu `get_historical_features` để giải thích luồng thao tác, **không phải một ví dụ chạy độc lập**: cần khai báo và cấu hình `FeatureStore`, repo, registry, entities/feature views và offline source tương ứng phiên bản Feast cụ thể.

~~~python
# Pseudocode tích hợp: pit_ready_by_request phải được xây TRƯỚC
# bằng SQL 2 điều kiện và keyed theo request_id; timestamp là prediction_at.
#
# from feast import FeatureStore
# store = FeatureStore(repo_path="<configured feature repository>")
# training_df = store.get_historical_features(
#     entity_df=entity_df[["request_id", "event_timestamp"]],
#     features=["pit_ready_by_request:feature_value"],
# ).to_df()
#
# assert training_df giữ 6 request_id và giá trị:
#   [NULL, 10, 30, 30, NULL, 60]
~~~

Nếu feature view được cấu hình **theo `customer` với event timestamp chỉ là `event_at`**, phép join có thể lộ giá trị 25 cho C1 09:00; nếu dùng `available_at` làm event timestamp, có thể chọn 25 cho C1 09:25. Vì thế phải nghiệm thu theo **kết quả số học**, không chỉ theo lệnh chạy thành công.

### 5.5. Kiểm soát online–offline skew theo log phục vụ thật

Một tập PIT hợp lệ là **điều kiện cần** cho historical correctness, chưa chứng minh online store **đã thực sự trả** cùng giá trị. Mạng, materialization lag, cache, chính sách fallback, quyền và phiên bản feature service có thể khác.

Để đối chiếu, hệ thống online nên ghi một audit record có bảo vệ dữ liệu:

~~~text
request_id
customer
prediction_at_utc
served_at_utc
feature_name
served_value_or_null
source_event_at_utc
source_available_at_utc
feature_definition_version
online_materialization_version
data_snapshot_or_checkpoint
model_version
~~~

Log phải được bảo vệ, tránh đưa raw PII hoặc secrets vào hệ thống log truy cập rộng. Nếu không có lịch sử online cho sáu thời điểm, **không được tự tuyên bố offline khớp online**; kết quả hiện tại chỉ là *expected PIT values*.

Truy vấn đối chiếu giả định bảng `pit_features_v1` và `online_feature_audit` đã tồn tại, với `request_id` được truyền qua ứng dụng:

~~~sql
SELECT
    p.request_id,
    p.customer,
    p.prediction_at,
    p.feature_value AS expected_value,
    o.served_value AS observed_online_value,
    o.feature_definition_version,
    CASE
      WHEN o.request_id IS NULL THEN 'MISSING_ONLINE_LOG'
      WHEN p.feature_value IS DISTINCT FROM o.served_value
           THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS comparison_status
FROM pit_features_v1 AS p
LEFT JOIN online_feature_audit AS o
  ON o.request_id = p.request_id
 AND o.customer = p.customer
ORDER BY p.request_id;
~~~

Với bài tập, **bảng online không được cung cấp**, nên các giá trị `observed_online_value` và kết quả `MATCH/MISMATCH` cần lấy từ log thật của môi trường thực hành; không bịa log để chứng minh pipeline. Khi có mismatch, lưu `request_id`, khóa customer, mốc prediction, expected, observed, feature version và đường dẫn chứng cứ.

**Cần phân biệt:** một hàng null vì feature chưa đủ điều kiện PIT; một hàng null vì online materialization chưa kịp; và một request không có log. Ba trạng thái này không được gộp làm “0”.

## 6. Thiết kế cutoff, lineage và artifact bất biến cho batch/streaming

### 6.1. Cutoff không chỉ là bộ lọc timestamp trên một bảng sống

Với nguồn có CDC hoặc late data:

- Chốt **source snapshot/table version** hoặc topic offsets/LSN để tái dựng trạng thái nguồn.
- Ghi `cutoff_at_utc` và chính sách nhận sự kiện backfill sau cutoff.
- Gắn phiên bản của Spark job/dbt model, dependencies và feature transformation.
- Ghi contract về khóa, UTC và các trạng thái null.
- Giữ output artifact version riêng; không ghi đè đường `training/latest` mà mất phiên bản cũ.
- Khi có nguồn nhạy cảm, gắn phân loại, quyền truy cập, hạn dùng và điều kiện retention.

Hai tập cùng tên nhưng được tạo ở hai lần backfill khác nhau có thể khác **dù tất cả mốc dự báo đều thuộc ngày cũ**. Một dữ liệu đến muộn sau khi dataset chốt có thể yêu cầu tạo **phiên bản mới** hoặc sửa kết quả có kiểm soát, không âm thầm thay file cũ.

### 6.2. Định danh hàng và checksum

Một schema bàn giao có thể dùng:

~~~text
training_row_key = (request_id, customer, prediction_at_utc)
feature_provenance = (source_record_id, event_at, available_at, source_version)
artifact_version = immutable_snapshot_id + transform_git_sha + contract_version
~~~

Chọn uniqueness thật của nghiệp vụ: nếu `request_id` đã duy nhất toàn tập, không cần thêm trường để tạo uniqueness, nhưng giữ customer/prediction trong audit để dễ tra cứu. Để so reproducibility, sắp xếp theo khóa ổn định rồi hash một biểu diễn chuẩn hóa có phân biệt `NULL`, số `0`, timezone và decimal scale.

Không hash cả tập thành một chuỗi duy nhất mà không lưu **row-level mismatches**: một hash khác cho biết có sai, nhưng không cho biết C1 09:00 bị đổi từ 10 sang 25.

### 6.3. Nhãn và phạm vi thời gian

Trong supervised learning, training sample thường có:

`(entity_id, prediction_at, features_known_at_prediction, label_observed_later)`.

Nhãn có thể được xác nhận **sau** mốc dự báo, ví dụ kết quả thanh toán ngày hôm sau; đó là điểm khác với feature. Cần công bố `label_horizon`, `label_available_at`, `label_cutoff` và cách xử lý mẫu chưa đủ thời gian quan sát.

Không sử dụng nhãn hoặc hậu quả của nhãn làm feature ở quá khứ. Cũng không dùng random split khi có yếu tố thời gian mạnh mà bỏ qua leakage giữa train–validation–test hoặc dữ liệu trùng entity theo cách không được mô hình hóa.

## 7. RAG: phiên bản tài liệu và quyền truy cập là hai trục độc lập

RAG thường gồm ingest tài liệu, tách đoạn, tạo embeddings, ghi vector/keyword index, truy xuất theo câu hỏi rồi đưa đoạn vào ngữ cảnh cho mô hình sinh câu trả lời. Đối với tài liệu có quyền hạn, mọi bước từ retrieval đến trích dẫn/cached answer đều thuộc ranh giới bảo vệ.

**Version nội dung** trả lời “đoạn này thuộc bản tài liệu nào?”. **ACL/policy revision** trả lời “ai được phép thấy tài liệu này ngay lúc yêu cầu?”. Một thay đổi ACL có thể xảy ra **mà nội dung tài liệu không đổi**, và một bản nội dung mới không tự mở lại quyền từng bị thu hồi.

### 7.1. Chuỗi dữ liệu RAG có thể kiểm toán

~~~mermaid
flowchart LR
    S["Nguồn tài liệu + ACL + trạng thái xóa"] --> P["Parser / chunker"]
    P --> E["Embedding model + metadata"]
    E --> I["Vector/search index: versioned chunks"]
    Q["Principal + câu hỏi"] --> A["Authoritative permission/deletion gate"]
    A --> R["Retrieval trong phạm vi được phép"]
    I --> R
    R --> V["Recheck ACL + active version + deletion"]
    V --> C["Context/citation safe assembly"]
    C --> L["LLM / cached answer gated"]
    L --> O["Response + audit"]
~~~

Một mô hình có thể truy vấn semantic search trước rồi filter theo ACL, hoặc pre-filter quyền trong index, tùy engine. Nhưng khi **ACL trong index đồng bộ chậm**, chỉ dựa vào index filter không bảo đảm thu hồi hiệu lực kịp thời. Phải có **authoritative check tại đường phục vụ**, và không để trả đoạn/citation/cache qua một đường thay thế.

### 7.2. Metadata tối thiểu của đoạn được lập chỉ mục

| Field | Vai trò |
| --- | --- |
| `document_id` | ID nguồn, ví dụ `D7` |
| `document_version` | Version nội dung, ví dụ `1` hoặc `2` |
| `chunk_id` | ID đoạn duy nhất trong phạm vi document/version |
| `source_uri/ref` | Provenance tới nguồn có kiểm soát |
| `embedding_model_version` | Model/parameter tạo vector |
| `chunker_version` | Quy tắc chia đoạn |
| `index_generation` | Lần xây/switch index |
| `acl_revision_hint` | Revision dùng để sàng lọc sớm, không phải quyền cuối cùng |
| `source_deleted` hoặc deletion fence | Tín hiệu tombstone có thể ngăn phát lại |
| `ingested_at`, `indexed_at` | Đo ingestion và đồng bộ, không thay `effective_at` của quyền |

Không đưa secret, token hoặc nội dung nhạy cảm vào metadata index truy cập rộng. Nếu nguồn quy định hạn dùng hoặc mục đích, chính sách phục vụ cũng phải đánh giá phạm vi đó.

### 7.3. Quy tắc phục vụ an toàn

Tại thời điểm `request_at`, một chunk hợp lệ cần tối thiểu:

~~~text
document_id = expected_source
AND source_state(request_at) is not DELETED
AND principal is authorized by authoritative ACL at request_at
AND chunk.document_version = active_document_version(request_at)
AND chunk belongs to published/ready index generation
AND no policy blocks its use for this request
~~~

Đây là mô hình logic; kiểm quyền thực tế cần triển khai bằng hệ thống IAM/ACL/policy đáng tin và có thể ghi audit. **Đủ điều kiện theo index tại thời điểm truy xuất không đủ** nếu nguồn vừa thu hồi quyền hoặc xóa.

Với sản phẩm yêu cầu thu hồi ngay, nên kiểm quyền ở đầu yêu cầu, trước khi đưa chunk vào prompt, và kiểm lại trước khi xuất answer/citation/cache khi có nguy cơ ACL thay đổi trong lúc request chạy. Khi auth service không khả dụng, phải **fail closed** đối với nội dung bảo vệ; không “tạm cho phép” vì cache hoặc index cũ còn dữ liệu.

## 8. Bài thực hành RAG: thu hồi quyền trong chỉ mục tìm kiếm

**Practice context:** `du-lieu-cho-ml-va-rag`, nhánh **“Thu hồi quyền trong chỉ mục tìm kiếm”**. Chỉ đưa tài liệu **D7** vào bộ dữ liệu; truy vấn kiểm thử cố định:

> **“Quy định đổi lịch của D7 là gì?”**

D7 **phiên bản 1 có hai đoạn**; ban đầu tài khoản **A và B** đều có quyền đọc. Không có dữ kiện về **số đoạn phiên bản 2**, nên không được bịa là hai đoạn. Ký hiệu `N₂` là số đoạn hợp lệ của D7 phiên bản 2 **được đo sau khi index version 2 sẵn sàng**.

### 8.1. Timeline nguồn và index (dữ liệu đề)

| Mốc UTC | Sự kiện tại nguồn/chỉ mục | Yêu cầu bảo vệ |
| --- | --- | --- |
| **10:00** | D7 version 1 đã được lập chỉ mục, hai đoạn | A và B đều truy cập được nguồn D7/v1 |
| **10:05** | Nguồn **thu hồi quyền B** | B không nhận đoạn, trích dẫn hoặc cached content dù index chưa đồng bộ |
| **10:08** | Index cập nhật ACL | Trễ đồng bộ quyền **3 phút**; A vẫn truy cập được |
| **10:12** | Version 2 **thay hoàn toàn** version 1 | A chỉ nhận đoạn v2; B vẫn bị chặn |
| **10:15** | Nguồn **xóa D7** | Không phục vụ D7 cho A hoặc B |
| **10:19** | Xóa xong các đoạn D7 khỏi index | Trễ dọn index **4 phút**; replay update cũ không được hồi sinh D7 |

Không suy ra `10:05–10:08` là thời gian B **vẫn được xem** D7. Đó là độ trễ **đồng bộ metadata index**; yêu cầu là B phải bị từ chối **từ 10:05** bởi authoritative gate. Tương tự, `10:15–10:19` là thời gian **dọn dữ liệu vật lý/logical index**, không phải cửa sổ được tiếp tục trả nội dung.

### 8.2. Nhiệm vụ

1. Viết bảng truy vấn theo **cả A và B** ở sáu mốc, thể hiện ID nguồn, version nội dung hợp lệ, quyền tại mốc đọc và số đoạn hợp lệ; không tự thêm tài liệu ngoài D7.
2. Thiết kế query audit để chứng minh B không nhận chunk/citation/cache sau 10:05; A không thấy v1 từ 10:12; cả hai không thấy D7 từ 10:15.
3. Phân biệt độ trễ **3 phút** cập nhật ACL index, **4 phút** dọn index sau xóa và thời điểm **ngăn truy cập** ở đường phục vụ.
4. Giải thích cách đổi version 1 → 2 không trộn đoạn v1 và v2 nếu reindex chạy bất đồng bộ.
5. Đề xuất anti-resurrection guard để replay UPSERT cũ sau DELETE không tạo lại D7.
6. Thiết kế negative test cho answer cache, citations, query result cache và vector retrieval.
7. Bàn giao provenance của D7: source ref, document version, chunk/index generation, ACL revision, deletion marker và log đọc theo principal.

### 8.3. Nhật ký truy vấn kỳ vọng theo tài khoản và mốc

Bảng sau ghi **số đoạn hợp lệ để đưa vào retrieval/context**, tức các chunk có thể được phép sử dụng sau kiểm tra source, ACL và active version. Đây **không** phải số đoạn mà search similarity nhất thiết trả về trong top-k. Giả định tài liệu D7 được index đầy đủ theo từng phiên bản tại các mốc công bố; ngoài D7 không có tài liệu nào khác.

| UTC | Account | Source ID | Quyền từ nguồn lúc đọc | Phiên bản nội dung hợp lệ | Số đoạn hợp lệ | Kết quả/ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| 10:00 | A | D7 | **ALLOW** | v1 | **2** | Có thể truy xuất D7/v1 |
| 10:00 | B | D7 | **ALLOW** | v1 | **2** | Có thể truy xuất D7/v1 |
| 10:05 | A | D7 | **ALLOW** | v1 | **2** | A còn quyền |
| 10:05 | B | D7 | **DENY** (đã thu hồi) | v1 còn trong index | **0** | Không chunk/citation/cached answer |
| 10:08 | A | D7 | **ALLOW** | v1 | **2** | Index đã cập nhật quyền, A vẫn đọc |
| 10:08 | B | D7 | **DENY** | v1 nhưng ACL index đã mới | **0** | B vẫn bị chặn |
| 10:12 | A | D7 | **ALLOW** | **v2** | **N₂** | Chỉ v2, không trộn với v1 |
| 10:12 | B | D7 | **DENY** | v2 | **0** | Không nhận D7 ở bất kỳ version nào |
| 10:15 | A | D7 | **DENY (DELETED)** | v2 có thể còn trong index | **0** | Không chunk/citation/cache |
| 10:15 | B | D7 | **DENY (DELETED)** | v2 có thể còn trong index | **0** | Không chunk/citation/cache |
| 10:19 | A | D7 | **DENY (DELETED)** | Không còn chunk D7 trong index | **0** | Replay cũ phải bị chặn |
| 10:19 | B | D7 | **DENY (DELETED)** | Không còn chunk D7 trong index | **0** | Replay cũ phải bị chặn |

`N₂` không thể điền một số tự nhiên cụ thể khi đề **không cung cấp số chunk của phiên bản 2**. Khi chạy thực hành, dùng một truy vấn kiểm index generation v2 để lấy giá trị thật, rồi ghi `N₂=<measured count>` vào nhật ký. Không tự hiểu “thay hoàn toàn” là “số đoạn không đổi”.

**Nhật ký phản hồi còn nên có:** `query_id`, query text hoặc query hash theo chính sách, `request_at_utc`, principal, `document_id`, `active_version`, `source_acl_revision`, `auth_decision`, `index_generation`, `eligible_chunk_count`, `returned_chunk_ids`, `citation_ids`, `cache_hit`, `response_status`, `policy_version`. Cần giữ quyền xem log phù hợp và tránh ghi nguyên nội dung nhạy cảm.

### 8.4. Phân biệt thời gian ngăn truy cập và thời gian dọn chỉ mục

| Mốc thay đổi | Quyền/trạng thái nguồn có hiệu lực | Khi không được phục vụ nữa | Khi index cập nhật/dọn xong | Độ trễ index |
| --- | --- | --- | --- | --- |
| Thu hồi B | **10:05** | **10:05** đối với B | **10:08** | **3 phút** |
| Xóa D7 | **10:15** | **10:15** đối với A và B | **10:19** | **4 phút** |

Đây là **yêu cầu nghiệm thu**, không phải phép đo thành công tự động của hệ thống. Cần test thực tế chứng minh authoritative gate từ chối tại mốc đầu. Với độ chính xác đồng hồ của bài (phút), không thể tự kết luận latency thực tế bằng 0 mili giây; chỉ có thể nói **không có cửa sổ được phép sau khi thay đổi nguồn có hiệu lực**.

Trong báo cáo vận hành nên tách:

- `authorization_effective_at`: khi nguồn chính sách bắt đầu từ chối;
- `last_unauthorized_response_at` hoặc kết quả negative probes: có còn phục vụ trái phép không;
- `index_acl_synced_at`: khi ACL index bắt kịp;
- `delete_effective_at`: khi nguồn xóa;
- `index_purged_at`: khi toàn bộ chunk D7 được dọn;
- `stale_replay_rejected`: bằng chứng một update cũ không làm tài liệu sống lại.

## 9. Thiết kế quyền RAG, cache và version switch an toàn

### 9.1. Authoritative gate không phụ thuộc tốc độ index

Luồng request nên:

1. Xác thực `principal` A hoặc B; xác định quyền thật qua auth source/policy service.
2. Kiểm trạng thái nguồn của D7: còn tồn tại, active version là gì, ACL tại request time có cho phép không.
3. Truy xuất các chunk ứng viên có filter sớm từ index khi có thể.
4. **Recheck** quyền, deletion fence và active version cho từng chunk trước khi đưa vào LLM context hoặc trích dẫn.
5. Trước khi trả answer/cached answer, kiểm lại điều kiện quyền nếu thiết kế yêu cầu bảo đảm thu hồi trong lúc request đang chạy.
6. Ghi audit cho quyết định, index generation và số đoạn thực sự đưa vào context/trả về.

**Nếu B bị thu hồi 10:05**, một cache answer tạo lúc 10:04 không được bypass gate lúc 10:06. Một key cache chỉ chứa câu hỏi (“Quy định đổi lịch của D7 là gì?”) có thể cho B nhận lại answer của A. Tối thiểu phải ràng cache với phạm vi quyền/tenant, source version và policy revision, đồng thời **kiểm lại quyền tại lúc đọc cache**; chỉ thêm ACL revision vào cache key chưa đủ nếu client vẫn truy cập được bản cũ bằng một đường khác.

### 9.2. Thay hoàn toàn version 1 bằng version 2 lúc 10:12

Để tránh trộn chunk của v1/v2:

- Tạo index generation mới hoặc namespace document-version riêng.
- Chunk và embed **toàn bộ v2**; lưu `document_version=2` và ID đoạn trong phạm vi v2.
- Kiểm đủ chunk theo source v2 và contract; không suy số chunk từ v1.
- Chốt **active_document_version=2** tại điểm publish có kiểm soát.
- Với mọi kết quả, chỉ chấp nhận chunk có version trùng active version ở nguồn.
- Nếu v2 chưa hoàn tất, áp chính sách fail-safe của sản phẩm: tạm không trả D7, hoặc tiếp tục v1 **trước khi** v2 có hiệu lực theo hợp đồng; từ **10:12** không được trả v1 theo đề.
- Dọn version cũ và cache sau switch theo retention; không cho một retriever dùng v1 chỉ vì index alias cũ còn tồn tại.

**RAG citation** phải trỏ tới source ID và version chính xác. Trích dẫn v1 đi cùng ngữ cảnh v2 là lỗi lineage dù mô hình tạo ra câu trả lời nghe hợp lý.

### 9.3. Delete và chống “sống lại” sau replay

Tại 10:15, nguồn xóa D7. Đường phục vụ phải từ chối D7 ngay theo quy tắc bài; index có thể còn chunk cho tới 10:19. Vì CDC/queue có replay, cần một **deletion fence/tombstone** được quản lý đáng tin:

~~~text
apply_source_change(change):
    doc = authoritative_state(change.document_id)

    if doc is DELETED and change is older_than_deletion_fence:
        reject_as_stale(change)
        return

    if change.revision <= latest_applied_revision:
        ignore_duplicate_or_out_of_order(change)
        return

    update_versioned_state_and_index_from_authoritative_change(change)
~~~

Mẫu trên là pseudocode cần ánh xạ vào **source revision/sequence có thứ tự đáng tin**. Đề không cung cấp số revision cho DELETE nên không được gán bừa “v3”. Nguồn phải bảo đảm một cách so được các thay đổi trước/sau xóa (hoặc có deletion epoch/record bất biến). Xóa tombstone quá sớm có thể cho `UPSERT D7/v1` hoặc `UPSERT D7/v2` bị phát lại làm tái tạo chunk.

**Không xem việc xóa một file index là bằng chứng đã xóa ở mọi nơi.** Cần xét cache, index replica, prompt/response logs, embeddings, queue, DLQ, snapshot, backup và các phiên bản đã export theo policy. Quyền ngăn phục vụ và xử lý retention bản sao là các nhiệm vụ liên quan nhưng khác nhau.

### 9.4. Tập kiểm thử negative bắt buộc

| Test | Tác động giả lập | Kỳ vọng |
| --- | --- | --- |
| Revoke lag | Nguồn thu hồi B 10:05, index chưa cập nhật tới 10:08 | B bị chặn ngay ở endpoint, 0 eligible chunks/citations |
| Cached answer | Cache có answer D7/v1 trước khi B bị thu hồi | B không nhận answer/cache sau 10:05 |
| Source-version switch | Index có cả chunk v1 và v2 lúc 10:12 | A chỉ có v2, không nhận citation v1 |
| Source delete | Nguồn xóa 10:15, index còn v2 tới 10:19 | A/B không nhận D7, dù search trả candidate |
| Stale event replay | Replay UPSERT v1/v2 sau delete | D7 không hồi sinh |
| Auth outage | Policy service tạm không trả được trạng thái đáng tin | Fail closed đối với nội dung được bảo vệ |
| Cross-principal cache | A đã được cache câu trả lời, B gọi cùng câu hỏi | B không nhận câu trả lời của A |
| Citation leakage | Retriever có candidate bị cấm | Citation và source metadata bị loại trước response |
| Index generation rollback | Alias/cấu hình cũ được bật lại | Version/ACL/deletion gate vẫn bảo vệ D7 |
| Audit trace | Gửi query từng tài khoản từng mốc | Có quyết định quyền, version, số chunk và ID nguồn |

Không cần tạo thêm tài liệu ngoài D7 để thử. Kiểm tra **không có trả nội dung** cần xem response body, citations, tool/debug metadata và cache, không chỉ số lượng kết quả top-k.

## 10. Một gói bàn giao thống nhất cho ML feature dataset và RAG corpus

Hai sản phẩm có contract khác nhau, nhưng có thể chung nền tảng DataOps: snapshot có version, mã biến đổi, lineage, policy, kiểm thử và bằng chứng phục vụ.

### 10.1. Gói ML

~~~text
release/customer_features_pit/v1/
  manifest              # cutoff, source snapshots, feature logic, checksum
  entity_requests       # customer, request_id, prediction_at UTC
  pit_features          # 6 rows, values/nulls, selected event/available provenance
  quality_results       # leakage = 0, duplicate request ID = 0, missing = 2
  online_comparison     # match/mismatch/unverified by request_id
  runbook               # cách pin source + chạy lại + kiểm chứng
~~~

Các đường trên là **cấu trúc minh họa**, không yêu cầu tạo thư mục/file bên ngoài hai tệp bài học được giao. Trong hệ thống thật, các artifact cần được lưu trong storage được quản trị và có thể kiểm checksum.

### 10.2. Gói RAG

~~~text
release/rag_d7/evaluation/
  source_manifest       # D7, document version, authoritative ACL history
  chunk_manifest        # chunk IDs, source/version, embed/chunker/index versions
  policy_evidence       # effective-at revoke/delete, decision log
  retrieval_audit       # A/B at 10:00, 10:05, 10:08, 10:12, 10:15, 10:19
  freshness_report      # ACL sync lag 3m; deletion cleanup lag 4m
  regression_results    # cache/citation/version/tombstone/old replay
  recovery_runbook      # reindex + source-of-truth gate + rollback policy
~~~

RAG corpus không được tái dựng như một tập tệp bất biến **rồi** dùng quyền hiện tại lúc build để biện hộ cho câu trả lời đã trả trong quá khứ. Cần lưu lịch sử **ACL hiệu lực**, document versions và actual request-time decisions để audit. Khi hệ thống không được phép giữ raw content sau xóa, lưu chứng cứ phi nội dung và checksum/metadata theo chính sách, không giữ bản sao trái hạn chỉ để tái lập.

### 10.3. Quy trình bàn giao và nghiệm thu

1. **Phạm vi:** thống nhất dataset ID, mục đích dùng, chủ sở hữu và ngữ nghĩa.
2. **Chốt nguồn:** pin snapshot/CDC offsets, commit version, cutoff UTC và contract.
3. **Chạy biến đổi:** dùng code/dependency version đã ghim, môi trường tái lập, Spark/dbt test.
4. **Kiểm theo thời điểm:** PIT constraints cho ML; source ACL/active version/deletion state cho RAG.
5. **Đối soát:** so row-level values/nulls và online logs cho ML; so A/B query audit, chunk IDs và citations cho RAG.
6. **Kiểm privacy/security:** classification, entitlement, quyền export, PII trong features/embeddings/logs và retention.
7. **Đóng gói:** manifest, hashes, QC report, lineage, known limitations và runbook tái dựng.
8. **Review & sign-off:** data owner, ML/RAG consumer và security owner khi cần; không chỉ xác nhận “job SUCCESS”.
9. **Theo dõi sau bàn giao:** drift, feature freshness, skew, ACL sync, unauthorized exposure, stale versions và backfill/reindex.

Một tập dữ liệu có cùng tổng số hàng nhưng sai C1 lúc 09:00 **không đạt nghiệm thu**. Một chỉ mục có đủ chunk D7 nhưng vẫn phục vụ B sau 10:05 **không đạt nghiệm thu**. Mục tiêu là đúng **giá trị, thời điểm, phiên bản và quyền**, không phải chỉ đủ dữ liệu.

## 11. Data quality, lineage và giám sát phục vụ

### 11.1. Mẫu metric cho ML

| Metric | Cách đo | Mục đích |
| --- | --- | --- |
| `pit_event_violation_count` | Số hàng được chọn có `event_at > prediction_at` | Phát hiện future feature |
| `pit_availability_violation_count` | Số hàng có `available_at > prediction_at` | Phát hiện tính toán/ingest đến sau |
| `pit_selected_row_mismatch_count` | Khác row đúng theo argmax event time | Phát hiện sai tiêu chí xếp hạng |
| `missing_feature_count` | Hàng không có feature đủ điều kiện | Không âm thầm biến thiếu thành 0 |
| `offline_online_mismatch_count` | Khác giá trị trên các request có audit | Phát hiện skew |
| `online_audit_coverage` | Request có log / request kỳ vọng | Biết giới hạn đối chiếu |
| `snapshot_rebuild_diff_count` | Khác key/value so với artifact đã ghim | Bảo đảm reproducibility |
| `feature_materialization_lag` | Thời gian từ nguồn đến online visibility | Kiểm readiness của dữ liệu |

Trong bài tập, `pit_event_violation_count = 0`, `pit_availability_violation_count = 0`, `missing_feature_count = 2` là kết quả dự kiến của bản dựng đúng. **Không** gán trước `offline_online_mismatch_count = 0` khi chưa có online audit.

### 11.2. Mẫu metric cho RAG

| Metric | Cách đo | Kỳ vọng theo tình huống D7 |
| --- | --- | --- |
| ACL revocation enforcement | Negative probes của B ngay sau 10:05 | Không có response trái quyền |
| ACL index sync lag | `10:08 - 10:05` | **3 phút** |
| Deletion serving enforcement | Negative probes của A/B ngay sau 10:15 | Không phục vụ D7 |
| Index deletion lag | `10:19 - 10:15` | **4 phút** |
| Cross-version leakage | Số v1 chunk/citation lộ từ 10:12 | **0** |
| Stale replay resurrection | Số update cũ tạo lại D7 sau delete | **0** |
| Unauthorized cached answer | B nhận answer đã cache sau revoke | **0** |
| Retrieval audit coverage | Các cặp principal/mốc có log và quyết định | **12 cặp** A/B × sáu mốc |

Chú ý không dùng “index ACL lag bằng 3 phút” làm lý do chấp nhận vi phạm quyền trong ba phút. Đây là metric **đồng bộ metadata**, khác metric **hiệu lực chặn truy cập**.

### 11.3. Lineage trong hệ sinh thái Spark/dbt/Feast/RAG

- **Spark:** ghi input/output dataset, code version, run/checkpoint và chất lượng khi biến đổi feature hoặc chunk metadata.
- **dbt/warehouse:** ghi model dependencies, schema/data tests, checksum/aggregate reconciliation và mart dùng cho feature.
- **Feature store/Feast:** ghi entity keys, feature views/definition versions, offline source và online materialization jobs; không lẫn `event_at` với `available_at`.
- **RAG pipeline:** ghi nguồn tài liệu, parser/chunker, embedding model/version, chunk IDs, index generation, active document version và ACL policy reference.
- **Orchestrator/DataOps:** ghi run/attempt, deploy version, alert, owner và kết quả remediation.
- **Consumer audit:** ghi feature values hoặc approved digest đã phục vụ; với RAG ghi chunk IDs/citation IDs được phép, không đưa raw PII vào log tùy tiện.

OpenLineage hay catalog giúp thu chứng cứ về nguồn gốc, nhưng **không tự bảo đảm PIT correctness hoặc authorization**. Phải có các phép kiểm thực thi tương ứng và nguồn quyền đáng tin.

## 12. Những lỗi thiết kế phổ biến

| Sai lầm | Vì sao sai | Biện pháp đúng |
| --- | --- | --- |
| Chọn feature có `event_at` mới nhất, không kiểm `available_at` | C1 09:00 lộ giá trị 25 chưa sẵn sàng | Lọc cả hai mốc rồi rank theo event time |
| Dùng `available_at` làm key sort mới nhất | C1 09:25 dễ bị chọn 25 thay vì 30 | Giữ tiêu chí argmax `event_at` sau khi lọc |
| Ghi feature thiếu thành 0 | Làm sai ý nghĩa và phân phối huấn luyện | Giữ `NULL` và chính sách missing rõ |
| Giả định Feast tự bảo vệ hai loại timestamp | Join engine/version có semantics khác | Tạo PIT-safe source/test đầy đủ hoặc extension được kiểm |
| Gán offline đúng bằng lịch sử online | Materialization/caching có thể trễ | Đọc actual served logs, báo mismatch/thiếu log |
| Chốt theo tên bảng `latest` | Backfill làm lịch sử đổi mà không nhận ra | Pin snapshot/offset và hash |
| Dùng source snapshot có thể thay đổi sau chốt | Rebuild khác dù SQL không đổi | Immutable artifact và source version |
| Tính được row count bằng nhau là đủ | Giá trị PIT sai hoặc tenant lệch vẫn pass | So khóa/giá trị/null/provenance |
| Chỉ lọc RAG bằng ACL đã ghi trong index | Từ 10:05 đến 10:08 B có thể còn được index cho phép | Check authoritative ACL tại read time |
| Cache answer theo mỗi query text | B có thể nhận answer của A | Reauthorize khi cache hit, version/ACL-aware cache |
| Version 2 được index nhưng v1 còn được trả | Trộn nguồn/citation sai | Active-version gate và atomic/controlled publish |
| Xóa chunk ở index lúc 10:19 mới chặn truy cập | A/B còn nhìn thấy D7 sau 10:15 | Delete fence từ nguồn và deny sớm |
| Replay UPSERT cũ sau DELETE | D7 “sống lại” | Tombstone/deletion epoch và monotonic revision |
| Bịa số chunk version 2 là 2 | Đề chỉ cho biết v1 có hai đoạn | Đo `N₂` rồi ghi trong audit |
| Log trả lời không kèm principal/version | Không kiểm chứng quyền tại mốc | Audit principal + source + version + ACL decision + chunk IDs |
| Tự lưu raw content sau quyền xóa | Vi phạm mục đích/retention | Chỉ giữ chứng cứ được phép, thực thi lifecycle |

## 13. Câu hỏi ôn tập và tiêu chí tự đánh giá

1. Tại sao việc chốt dữ liệu lúc 18:00 không cho phép dùng feature sẵn sàng lúc 09:20 cho dự báo 09:00?
2. Phân biệt `event_at`, `available_at`, `prediction_at` và `dataset_cutoff_at`.
3. Với C1 lúc 09:25, vì sao giá trị đúng là 30 chứ không phải 25 dù record 25 sẵn sàng muộn hơn?
4. `LEFT JOIN LATERAL` giữ được các hàng yêu cầu không có feature thế nào? Vì sao không `COALESCE` thành 0?
5. Khi chỉ lọc `event_at`, giá trị sai nào xuất hiện ở C1 09:00 và C2 09:00?
6. Để dùng Feast, phải chuẩn bị entity rows và feature source ra sao để không đánh mất điều kiện availability?
7. Vì sao một feature được phép dùng theo PIT rule vẫn có thể khác giá trị online đã phục vụ? Cần log nào để phân biệt?
8. Snapshot ID, Git SHA, schema fingerprint và checksum artifact bảo vệ những mặt nào của khả năng tái lập?
9. Vì sao thu hồi quyền B tại 10:05 phải có hiệu lực trước khi ACL index đồng bộ xong lúc 10:08?
10. Khi D7 version 2 thay version 1 lúc 10:12, kiểm soát nào ngăn chunk v1 lẫn vào câu trả lời hoặc citation?
11. Khi nguồn xóa D7 lúc 10:15 nhưng index dọn xong 10:19, A/B được phép thấy gì trong khoảng đó?
12. Vì sao DELETE cần tombstone/deletion fence để chống event cũ phát lại?
13. Nhật ký 12 cặp A/B × mốc cần có những trường nào để tái dựng quyết định quyền?
14. Tại sao số đoạn của D7 v2 phải đo thực tế thay vì giả định bằng 2?
15. Những chỉ số nào giúp tách lỗi **đồng bộ index** khỏi lỗi **thực thi quyền truy cập**?
16. Một gói bàn giao ML/RAG được coi là có thể tái lập khi có những bằng chứng nào? Điều kiện nào không thể khẳng định do thiếu dữ liệu trong đề?

**Ghi nhớ:** Bàn giao dữ liệu cho ML và RAG không chỉ là giao một bảng feature hay một vector index. Phải bàn giao **artifact có phiên bản, nguồn gốc, thời điểm chốt, ngữ nghĩa thời gian, quyền và bằng chứng kiểm chứng**. Với ML, lọc đồng thời `event_at` và `available_at` trước mốc dự báo rồi chọn `event_at` mới nhất; với RAG, xác thực quyền/phiên bản tại lúc đọc và chặn ngay khi nguồn thu hồi hoặc xóa, dù index/cache còn dữ liệu cũ. Tập dữ liệu chỉ đáng tin khi có thể tái dựng **đúng giá trị, đúng thời điểm, đúng phiên bản và đúng phạm vi truy cập**.
