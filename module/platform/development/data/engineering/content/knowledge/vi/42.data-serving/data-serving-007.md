# Quản lý tính nhất quán theo thời điểm cho dữ liệu học máy

## 1. Vấn đề: một đặc trưng “đúng hôm nay” có thể sai tại thời điểm dự đoán

Trong nền tảng **Data Engineering**, dữ liệu cho mô hình học máy thường đi qua ingestion, biến đổi bằng Spark/dbt, lưu trong warehouse hoặc lakehouse, rồi được cung cấp cho hai kiểu sử dụng: **huấn luyện/đánh giá offline** và **dự đoán online hoặc theo lô**. Cùng một đặc trưng (feature) như `total_spend_7d`, `last_login_at` hoặc `orders_30d` có thể có giá trị khác nhau ở từng thời điểm.

Giả sử mô hình dự báo gian lận cần chấm điểm giao dịch lúc **10:00 UTC**. Trong kho dữ liệu hiện nay có một bản ghi hành vi khách hàng với `event_time=09:55`, nhưng bản ghi này chỉ tới hệ thống và được cung cấp lúc **10:07**. Dùng bản ghi ấy để huấn luyện lại quyết định ở 10:00 tạo ra **rò rỉ thông tin tương lai** (*data leakage*): mô hình được biết điều mà hệ thống production chưa thể biết vào lúc quyết định.

Một sai lầm khác là dữ liệu offline và online dùng cùng tên feature nhưng khác logic chuẩn hóa, cập nhật hoặc TTL. Mô hình có thể đạt độ chính xác rất cao trên bộ dữ liệu huấn luyện, song dự đoán kém sau khi triển khai. Đây là một dạng **training–serving skew**.

**Tính nhất quán theo thời điểm** (*point-in-time correctness*, *temporal consistency*) trong data serving có nghĩa là mỗi dòng đặc trưng được ghép vào một mẫu huấn luyện hay yêu cầu dự đoán chỉ sử dụng thông tin **hợp lệ và có thể biết được ở thời điểm tham chiếu đã định nghĩa**. Ngoài ra, cách tính và cách cung cấp đặc trưng offline/online phải tuân thủ cùng một hợp đồng dữ liệu.

Bài học thuộc chương **Cung cấp dữ liệu** của module `DATA_ENGINEERING`: xây dựng warehouse/lakehouse, luồng batch và streaming, dbt/Spark, điều phối, kiểm tra chất lượng, lineage và DataOps. Sau bài, người học có thể:

1. Phân biệt thời điểm sự kiện, thời điểm hệ thống biết, thời điểm xuất bản, thời điểm dự đoán và thời điểm nhãn được xác nhận.
2. Thiết kế **point-in-time join** an toàn, bao gồm dữ liệu đến muộn, chỉnh sửa và feature bị thiếu.
3. Quản lý sự nhất quán giữa lịch sử offline và trạng thái online, kể cả TTL, freshness và phiên bản feature.
4. Tái tạo tập huấn luyện theo lịch sử mà không dùng nhầm trạng thái hiện tại hoặc snapshot tương lai.
5. Kiểm thử temporal leakage, xây monitoring và quy trình backfill/replay có kiểm soát.

## 2. Hai trục nhất quán phải tách riêng

| Trục | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Point-in-time correctness** | Dữ liệu dùng cho mẫu tại thời điểm T có thực sự tồn tại và được phép biết ở T? | Dùng giao dịch `09:55` nhưng tới hệ thống lúc `10:07` để dự đoán ở `10:00` |
| **Offline–online consistency** | Cùng entity, timestamp tham chiếu, logic/version và dữ liệu sẵn có có cho cùng giá trị đặc trưng ở hai đường phục vụ? | Offline dùng chuẩn UTC, online dùng múi giờ máy chủ; offline cập nhật hằng giờ, online còn cache cũ |

Hai trục liên quan nhưng không đồng nghĩa. Có thể xây một offline point-in-time join đúng hoàn toàn nhưng online feature store lại lưu giá trị khác do lỗi materialization. Ngược lại, offline và online có thể cùng một giá trị **sai theo thời gian** nếu cả hai đều dùng dữ liệu không sẵn có tại thời điểm quyết định.

Từ “consistency” ở đây cũng không mặc nhiên có nghĩa mọi cơ sở dữ liệu cung cấp **linearizable read** hay mọi hệ lưu trữ có transaction phân tán. Ta đang bàn về tính nhất quán **theo ngữ nghĩa thời gian của feature và quyết định dự đoán**; các guarantee giao dịch, replication hoặc eventual consistency phải được mô tả riêng.

## 3. Mô hình thời gian: không chỉ có một timestamp

Một bản ghi thường có nhiều mốc thời gian:

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `event_time` hoặc `feature_event_at` | Khi sự kiện nghiệp vụ diễn ra hoặc giá trị feature có hiệu lực theo nghiệp vụ | Ngăn dùng sự kiện xảy ra **sau** thời điểm cần dự đoán |
| `source_recorded_at` | Khi hệ thống nguồn ghi nhận sự kiện | Phân tích trễ ở nguồn; không nhất thiết là thời điểm online đã đọc được |
| `ingested_at` | Khi pipeline tiếp nhận dữ liệu | Theo dõi ingestion lag và khả năng xử lý dữ liệu trễ |
| `computed_at` | Khi job tính xong giá trị feature | Truy vết phiên bản computation và độ trễ tính toán |
| `available_at` hoặc `visible_at` | Khi giá trị thực sự có thể được một đường serving cụ thể đọc | Điều kiện cốt lõi chống nhìn trước |
| `prediction_at` / `decision_at` | Thời điểm quyết định mà mô hình đang mô phỏng hoặc thực hiện | Mốc cắt feature cho ví dụ trong bài |
| `label_observed_at` | Khi nhãn kết quả được biết chắc chắn | Ngăn dùng nhãn tương lai như feature; quyết định lúc nào mẫu đủ trưởng thành |
| `ingestion_run_id` / `snapshot_id` | Mốc thực thi và phiên bản snapshot, **không phải timestamp nghiệp vụ** | Truy vết và tái tạo input đã dùng |

**Điểm quyết định:** `event_time` cũ không bảo đảm dữ liệu đã **đến và được công bố** trước thời điểm mô hình dự đoán. Với một feature được tính bằng Spark rồi đồng bộ sang online store, `available_at` phải phản ánh lúc giá trị có thể được truy vấn ở **đường serving đang xét**, chứ không chỉ khi một record thô đã vào Kafka.

Ví dụ:

```text
09:55  Người dùng thực hiện hành động X         [event_time]
10:02  Event được ghi nhận ở hệ thống nguồn     [source_recorded_at]
10:05  Ingestion nhận event vào lakehouse       [ingested_at]
10:06  Spark tính xong feature                   [computed_at]
10:07  Online store công bố feature             [available_at]
10:00  Model phải dự đoán giao dịch             [prediction_at]
```

Trong trường hợp này event X **không đủ điều kiện** làm feature cho dự đoán ở 10:00, dù việc đọc lakehouse ngày hôm sau dễ dàng nhìn thấy nó.

### “Thời điểm quyết định” cần được định nghĩa trước

Nếu tác vụ chạy **real-time tại 10:00**, `decision_at=10:00`. Nếu hệ thống chạy **batch lúc 02:00 để ra quyết định cho 02:00**, hãy dùng 02:00 làm mốc knowledge cutoff. Nếu một batch chạy lúc 02:00 để **mô phỏng quyết định lẽ ra phải thực hiện lúc 00:00**, knowledge cutoff cần là 00:00 (trừ khi bài toán nghiệp vụ cho phép thông tin cập nhật sau đó).

Không nên mặc định `batch_run_time`, `transaction_time` và `decision_at` là một; hãy công bố mốc nào dùng cho dữ liệu đặc trưng, mốc nào dùng cho nhãn.

## 4. Quy tắc cắt dữ liệu theo thời gian

Với một sự kiện dự đoán `e`, một dòng feature lịch sử `f` được xem là đủ điều kiện trong ví dụ cơ bản khi:

\[
f.\mathrm{feature\_event\_at}\;\leq\; e.\mathrm{decision\_at}
\]

và:

\[
f.\mathrm{available\_at}\;\leq\; e.\mathrm{decision\_at}
\]

Nếu feature có thời gian sử dụng tối đa `TTL`, còn cần:

\[
0\;\leq\;
e.\mathrm{decision\_at}-f.\mathrm{feature\_event\_at}
\;\leq\;\mathrm{TTL}
\]

Trong số những bản ghi đủ điều kiện, nhiều loại feature lấy giá trị có `feature_event_at` mới nhất, rồi giải quyết hòa bằng `available_at`, source version và một ID ổn định. Tuy nhiên, **không phải mọi feature đều dùng “bản gần nhất”**: feature dạng tổng hợp cửa sổ 7 ngày, số dư tại thời điểm T hoặc lịch sử hành vi cần đúng quy tắc tính của chúng.

Một đặc tả chính xác phải trả lời:

- Khóa thực thể là `customer_id`, `account_id`, `device_id` hay khóa kết hợp?
- Mốc cắt là `decision_at` hay thời điểm cutoff nghiệp vụ khác?
- Có giới hạn TTL/nhu cầu dữ liệu mới nhất không?
- Feature lấy bản gần nhất, tổng hợp trong cửa sổ hay nối SCD Type 2?
- Khi cùng thời điểm có nhiều bản, nguồn version nào là bản hợp lệ?
- Feature thiếu được trả `NULL`, một giá trị mặc định có ý nghĩa hay cờ `is_missing`?
- Một bản chỉnh sửa đến muộn có được dùng hồi tố hay chỉ từ lúc có thể nhìn thấy nó?

Không đưa các quy tắc đó vào các câu `WHERE` tùy tiện khác nhau giữa notebook, Spark và dịch vụ online; hãy quản lý qua **feature contract** và kiểm thử.

## 5. Ví dụ xuyên suốt: đặc trưng chi tiêu của khách hàng

Mô hình cần lấy đặc trưng `customer_spend_7d_vnd` cho từng thời điểm quyết định. Giả sử các giá trị dưới đây **đã được tính sẵn**; `feature_event_at` biểu diễn thời điểm giá trị tính theo nghiệp vụ, còn `available_at` là thời điểm online store có thể đọc được nó. Các mốc là **dữ liệu học tập giả định theo UTC**.

### Các yêu cầu dự đoán

| Prediction ID | Customer | `decision_at` |
| --- | --- | --- |
| P01 | C01 | 10/05/2027 10:00 |
| P02 | C01 | 10/05/2027 10:20 |
| P03 | C02 | 10/05/2027 12:00 |
| P04 | C03 | 10/05/2027 12:10 |

### Lịch sử đặc trưng

| Feature record | Customer | `feature_event_at` | `available_at` | Giá trị (VND) |
| --- | --- | --- | --- | ---: |
| F01 | C01 | 10/05 09:40 | 10/05 09:44 | 120.000 |
| F02 | C01 | 10/05 09:55 | 10/05 10:07 | 150.000 |
| F03 | C01 | 10/05 10:12 | 10/05 10:13 | 160.000 |
| F04 | C02 | 10/05 11:30 | 10/05 11:31 | 0 |
| F05 | C02 | 10/05 11:50 | 10/05 12:05 | 70.000 |

### Tự kiểm tra theo hai điều kiện thời gian

| Prediction | Bản ghi được chọn | Kết quả (VND) | Vì sao |
| --- | --- | ---: | --- |
| P01 | F01 | 120.000 | F02 có event trước 10:00 nhưng **chỉ khả dụng lúc 10:07** |
| P02 | F03 | 160.000 | F03 đã có hiệu lực và khả dụng trước 10:20 |
| P03 | F04 | 0 | F05 chưa khả dụng tại 12:00 |
| P04 | Không có | `NULL` / missing theo contract | C03 chưa có feature đủ điều kiện |

Nếu chỉ `JOIN` theo customer và `MAX(feature_event_at) <= decision_at`, P01 sẽ nhận nhầm **150.000** và P03 nhận nhầm **70.000**, dù cả hai giá trị đều được xuất bản sau quyết định. Nếu join với bảng current snapshot không có điều kiện thời gian, P01 còn có thể nhận nhầm **160.000**.

**0 và NULL là hai trạng thái khác nhau.** C02 có chi tiêu 0 theo bản F04; C03 chưa có feature. Không thay mọi NULL thành 0 nếu contract không nói “thiếu nghĩa là 0”. Nên lưu một cờ như `feature_missing` và theo dõi tỷ lệ thiếu.

## 6. Kiến trúc cung cấp feature offline và online

```mermaid
flowchart LR
    A["Nguồn nghiệp vụ / CDC / Kafka"] --> B["Ingestion có event/recorded time"]
    B --> L["Lakehouse / Warehouse: raw + lịch sử phiên bản"]
    L --> C["Spark/dbt feature transformations có version"]
    C --> H["Offline feature history: event_at + available_at"]
    C --> M["Materialization / update stream"]
    M --> O["Online feature store / key-value store"]
    O --> S["Service dự đoán realtime"]
    H --> J["Point-in-time join"]
    P["Prediction events + decision_at"] --> J
    J --> T["Training / backtest dataset"]
    S --> ALOG["Prediction + feature-read audit"]
    ALOG --> Q["Parity / freshness / skew monitoring"]
    H --> Q
    T --> Q
```

Một kiến trúc tốt có các trách nhiệm tách biệt:

| Thành phần | Trách nhiệm | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Raw/change log** | Lưu bản ghi gốc và mốc thời gian có thể truy vết | Không biết dữ liệu đến muộn/chỉnh sửa khi nào |
| **Feature definition** | Quản lý logic, đơn vị, schema, entity key, window, version | Offline và online áp hai công thức khác nhau |
| **Offline history** | Lưu giá trị feature theo thời gian, gồm thời điểm khả dụng | Không thể tạo bộ training point-in-time đúng |
| **Online materialization** | Đồng bộ giá trị theo quy tắc cập nhật và TTL | Online có giá trị trễ/nhảy lùi hoặc stale |
| **Point-in-time join** | Tạo training feature tại mốc quyết định | Rò rỉ thông tin tương lai |
| **Prediction log** | Ghi request time, model version, feature version và mức độ sẵn có theo chính sách | Không đo được training–serving skew |
| **Observability** | Theo dõi freshness, parity, lỗi/thiếu và lag | Dự đoán kém nhưng pipeline vẫn báo SUCCESS |

Một **feature store** có thể cung cấp một số chức năng này, nhưng không tự động giải quyết tất cả. Phải xác minh sản phẩm đang dùng có lưu lịch sử availability hay chỉ lưu theo `event_timestamp`, cơ chế TTL, backfill, xử lý late arrivals và dữ liệu sửa đổi.

## 7. Thiết kế data contract cho feature theo thời điểm

Ví dụ YAML sau là **schema hợp đồng nội bộ minh họa**, không phải format bắt buộc của một sản phẩm feature store:

```yaml
feature_id: commerce.customer.customer_spend_7d_vnd
version: 1.2.0
owner: team-commerce-ml-data
entity_keys: [customer_id]
value:
  type: decimal(18, 2)
  unit: VND
  nullable: true
definition:
  description: "Chi tiêu hợp lệ trong cửa sổ 7 ngày theo hợp đồng nghiệp vụ"
  window: "7 days"
  timezone: UTC
  aggregation: sum
temporal:
  feature_event_field: feature_event_at
  available_field: available_at
  decision_time_field: decision_at
  lookback_ttl: "30 minutes"
  late_data_policy: "visible_only_after_publication"
  tie_break: [feature_event_at_desc, available_at_desc, source_version_desc]
  missing_policy: "NULL plus feature_missing flag"
serving:
  offline_asset: lakehouse.features.customer_spend_history
  online_key_namespace: customer_spend_7d_v1
  max_publication_lag: "5 minutes"
governance:
  classification: internal
  training_allowed: true
  prediction_audit: "record IDs and versions, no raw PII"
```

**Phân biệt cửa sổ tính và TTL:** `window: 7 days` nói feature tổng hợp hành vi trong bảy ngày, còn `lookback_ttl: 30 minutes` cho biết bản feature đã tính cách thời điểm ra quyết định quá 30 phút thì không được xem là đủ mới. Hai thông số **không thay thế nhau**.

Phần `available_at` phải được định nghĩa theo lớp serving: có thể là `online_visible_at` hoặc `batch_available_at`. Nếu cùng feature được đồng bộ tới hai vùng khác nhau có độ trễ khác nhau, cần ghi đúng thời điểm khả dụng của từng vùng thay vì dùng một timestamp giả định chung.

Để contract có hiệu lực, hệ CI/runtime phải ánh xạ các trường sang bộ kiểm tra, cấu hình writer/reader, chính sách freshness và monitoring. Chỉ ghi YAML mà không có kiểm tra tương ứng **không ngăn được leakage**.

## 8. Point-in-time join bằng SQL

Một cách trực quan là lấy ứng viên mới nhất thỏa hai điều kiện `feature_event_at <= decision_at` và `available_at <= decision_at`. Câu SQL sau dùng **PostgreSQL `LEFT JOIN LATERAL`**, chỉ là ví dụ một dialect; trên warehouse khác có thể dùng `ROW_NUMBER()` với điều kiện tương đương.

Giả sử:

- `prediction_events(prediction_id, customer_id, decision_at)` có `prediction_id` duy nhất.
- `customer_feature_history(feature_record_id, customer_id, feature_event_at, available_at, source_version, value_vnd)` giữ đủ lịch sử **append-only hoặc versioned**.
- Tất cả timestamp là những instant chuẩn UTC; kiểu tiền dùng `NUMERIC(18,2)`.
- Lấy feature gần nhất nhưng không cũ hơn **30 phút**; nếu không có thì NULL.

```sql
SELECT
    p.prediction_id,
    p.customer_id,
    p.decision_at,
    f.feature_record_id,
    f.value_vnd,
    f.feature_event_at,
    f.available_at,
    (f.feature_record_id IS NULL) AS feature_missing
FROM prediction_events AS p
LEFT JOIN LATERAL (
    SELECT
        h.feature_record_id,
        h.value_vnd,
        h.feature_event_at,
        h.available_at
    FROM customer_feature_history AS h
    WHERE h.customer_id = p.customer_id
      AND h.feature_event_at <= p.decision_at
      AND h.available_at <= p.decision_at
      AND h.feature_event_at >= p.decision_at - INTERVAL '30 minutes'
    ORDER BY
        h.feature_event_at DESC,
        h.available_at DESC,
        h.source_version DESC,
        h.feature_record_id DESC
    LIMIT 1
) AS f ON TRUE;
```

Ở ví dụ phần 5, P01 chọn F01 (20 phút tuổi), P02 chọn F03 (8 phút), P03 chọn F04 (30 phút), P04 thiếu. Trong production phải thống nhất **điều kiện biên TTL**: `>=` như SQL trên nghĩa là đúng 30 phút vẫn hợp lệ.

### Các lỗi SQL thường gặp

```sql
-- SAI về mặt temporal correctness: chỉ chọn bản mới nhất hiện tại.
SELECT *
FROM prediction_events p
LEFT JOIN customer_feature_current f
  ON p.customer_id = f.customer_id;
```

```sql
-- CHƯA ĐỦ: event đúng trước quyết định nhưng có thể publish sau.
SELECT *
FROM prediction_events p
LEFT JOIN customer_feature_history f
  ON p.customer_id = f.customer_id
 AND f.feature_event_at <= p.decision_at;
```

Ngoài leakage, join thiếu bước chọn đúng một dòng sẽ tạo **nhiều mẫu training cho cùng prediction**, nhân bản label và làm sai phân phối dữ liệu. Cần test số dòng sau join và khóa duy nhất.

### Hiệu năng khi dữ liệu lớn

`LATERAL` hữu ích để giải thích nhưng không phải lúc nào tốt nhất cho hàng trăm triệu prediction. Tùy engine, có thể dùng **AS OF JOIN** bản địa, range join tối ưu, window function, partition pruning hoặc feature retrieval API có hỗ trợ point-in-time. Không dùng một phép `JOIN` theo customer tạo tích Descartes khổng lồ rồi `ROW_NUMBER` sau mà không đo chi phí.

Các chiến lược hay dùng:

- Phân vùng lịch sử theo thời gian, clustering/index theo entity + event time theo khả năng engine.
- Chỉ đọc tập entity và cửa sổ thời gian cần thiết, cộng khoảng lookback TTL.
- Tách biến thể feature có TTL khác nhau; tránh ép chung một cửa sổ cho mọi feature.
- Khử trùng phiên bản bản ghi trước hoặc dùng quy tắc tie-break ổn định.
- Dùng snapshot/manifest cố định cho training để bảo đảm lặp lại được kết quả.

## 9. Point-in-time join bằng PySpark

PySpark có thể thực hiện cùng ý tưởng bằng join điều kiện và window. Mẫu dưới đây minh họa tính đúng, **không cam kết tối ưu** cho bảng quá lớn.

```python
from pyspark.sql import functions as F
from pyspark.sql.window import Window

# predictions: prediction_id, customer_id, decision_at
# history: feature_record_id, customer_id, feature_event_at,
#          available_at, source_version, value_vnd
# Timestamp đã chuẩn hóa UTC; mỗi prediction_id là duy nhất.

p = predictions.alias("p")
h = history.alias("h")

joined = (
    p.join(
        h,
        (F.col("p.customer_id") == F.col("h.customer_id"))
        & (F.col("h.feature_event_at") <= F.col("p.decision_at"))
        & (F.col("h.available_at") <= F.col("p.decision_at"))
        & (
            F.col("h.feature_event_at")
            >= (F.col("p.decision_at") - F.expr("INTERVAL 30 MINUTES"))
        ),
        how="left",
    )
    .select(
        F.col("p.prediction_id").alias("prediction_id"),
        F.col("p.customer_id").alias("customer_id"),
        F.col("p.decision_at").alias("decision_at"),
        F.col("h.feature_record_id").alias("feature_record_id"),
        F.col("h.feature_event_at").alias("feature_event_at"),
        F.col("h.available_at").alias("available_at"),
        F.col("h.source_version").alias("source_version"),
        F.col("h.value_vnd").alias("value_vnd"),
    )
)

rank = Window.partitionBy("prediction_id").orderBy(
    F.col("feature_event_at").desc_nulls_last(),
    F.col("available_at").desc_nulls_last(),
    F.col("source_version").desc_nulls_last(),
    F.col("feature_record_id").desc_nulls_last(),
)

result = (
    joined
    .withColumn("_rank", F.row_number().over(rank))
    .filter(F.col("_rank") == 1)
    .drop("_rank")
    .withColumn("feature_missing", F.col("feature_record_id").isNull())
)
```

**Lưu ý kỹ thuật:** phép trừ timestamp và biểu thức `INTERVAL 30 MINUTES` cần được kiểm tra theo phiên bản Spark thực tế. Nếu API/phiên bản không hỗ trợ phép toán này hoặc có khác biệt về kiểu timestamp, hãy tạo cột `cutoff_minus_ttl` đã chuẩn hóa UTC trước khi join và dùng điều kiện so sánh cột. Cần `explain()` và integration test trên Spark/cluster thực tế.

Cách này chỉ đúng nếu mỗi `prediction_id` là duy nhất, lịch sử giữ được `available_at`, quy tắc tie-break có nghĩa nghiệp vụ và việc join không nhân bản ngoài dự kiến. Với lượng dữ liệu lớn, nên **giới hạn thời gian và entity trước join**, rồi đo shuffle/skew. Không thu thập toàn bộ kết quả bằng `collect()` để kiểm tra trên driver.

### Tính toán nhiều feature khác nhau

Nếu có `spend_7d`, `login_count_24h`, `device_risk_score`, mỗi feature có TTL, nguồn và thời điểm khả dụng khác nhau. Một join duy nhất theo cột `updated_at` chung có thể sai. Hãy xác định **mỗi feature** là một hàm của lịch sử quan sát đến `decision_at`, sau đó ghép kết quả theo khóa prediction ổn định.

## 10. Feature tổng hợp theo cửa sổ: tránh vô tình dùng dữ liệu tương lai

Một feature như “tổng chi tiêu trong 7 ngày gần nhất” không phải chỉ lấy bản ghi mới nhất bất kỳ. Cần tính trên một **cửa sổ thời gian** và cả điều kiện đã biết dữ liệu:

\[
\mathrm{spend\_7d}(e) =
\sum_{\substack{x:\ e.t-7\mathrm{d}<x.\mathrm{event\_at}\leq e.t \\
x.\mathrm{available\_at}\leq e.t}}
x.\mathrm{amount}
\]

Ở đây `e.t = decision_at` và loại bỏ những event đến sau thời điểm quyết định, ngay cả khi `event_at` nằm trong 7 ngày.

Nhưng có một điểm thiết kế quan trọng: nếu online feature **được tính định kỳ** từ các event và publish lúc 09:55, lúc 10:00 mô hình thường đọc giá trị đã publish lúc 09:55, **không tự động** tính lại một tổng hoàn hảo cho từng decision. Để training mô phỏng đúng online, cần lấy **bản materialized feature có sẵn lúc 10:00** hoặc tái tạo đúng lịch publish, watermark và điều kiện đủ dữ liệu của producer.

Do đó có hai mục tiêu khác nhau:

1. **Event-time retrospective truth:** tổng hợp các event hợp lệ theo logic và lịch sử được chọn.
2. **Historical online-available truth:** giá trị mà online serving thật sự có thể trả về tại thời điểm quyết định.

Khi bài toán đánh giá mô hình triển khai thực tế, mục tiêu thứ hai thường quan trọng. Nếu chỉ có event log và không lưu lịch publish, ta có thể dựng một **ước tính**, nhưng không nên gọi đó là bản tái tạo hoàn hảo của online serving.

### Window kết thúc tại đâu?

- Một feature `count_24h` cần xác định dùng khoảng `(t-24h, t]` hay `[t-24h, t)`.
- Với fraud scoring ngay lúc nhận giao dịch, cần quyết định **có tính giao dịch đang chấm điểm vào tổng 24h hay không**. Nếu không, dùng ranh giới loại trừ sự kiện hiện tại hoặc khóa định danh event.
- Với batch report theo ngày, chỉ có dữ liệu chốt lúc 02:00 nhưng `business_date` là ngày hôm trước; công bố timezone và lịch đóng sổ.
- Khi có các sự kiện trùng và CDC corrections, không đơn thuần cộng mọi record đến: phải loại duplicate và áp dụng quy tắc latest version.

Một chi tiết về ranh giới thời gian có thể tạo ra **label leakage** rất khó phát hiện nếu mô hình nhận được thống kê có chứa chính kết quả đang cần dự đoán.

## 11. Late data, sửa dữ liệu và khái niệm hai chiều thời gian

Có ít nhất hai câu hỏi độc lập:

- **Valid time:** giá trị được xem là đúng cho thời điểm nghiệp vụ nào?
- **System/knowledge time:** hệ thống biết hoặc lưu phiên bản giá trị ấy từ khi nào?

Một mô hình **bitemporal** có thể dùng hai khoảng `valid_from/valid_to` và `recorded_from/recorded_to`:

| Trường | Ý nghĩa |
| --- | --- |
| `valid_from`, `valid_to` | Khoảng thời gian giá trị có hiệu lực trong nghiệp vụ |
| `recorded_from`, `recorded_to` | Khoảng thời gian phiên bản này có mặt trong lịch sử hệ thống |
| `source_version` | Thứ tự bản ghi/correction có kiểm chứng |
| `published_at` | Thời điểm đưa phiên bản sang online serving (nếu khác `recorded_from`) |

Ví dụ hồ sơ khách hàng ban đầu ghi phân khúc `silver` có hiệu lực từ 01/05 và được công bố ngay 01/05. Ngày 12/05, dữ liệu nguồn được sửa lại: phân khúc đúng từ 01/05 phải là `gold`. Với quyết định ở 08/05, hệ thống **chỉ biết `silver` vào thời điểm đó**, dù hôm nay lịch sử nghiệp vụ nói `gold`.

Một bảng SCD Type 2 chỉ lưu khoảng **valid time** có thể tái dựng “nghiệp vụ bây giờ coi thời điểm đó là gì”, nhưng chưa đủ để tái dựng “lúc ấy hệ thống thực sự biết gì” nếu không lưu lịch sử cập nhật/availability.

### Điều kiện cho bitemporal join

Với các khoảng **trái đóng, phải mở** `[from, to)` và `decision_at=t`, một dòng dimension được chọn khi:

```sql
-- Minh họa logic ở một thời điểm t (kiểu timestamp UTC).
valid_from <= t
AND (valid_to > t OR valid_to IS NULL)
AND recorded_from <= t
AND (recorded_to > t OR recorded_to IS NULL)
```

Nếu `published_at` khác `recorded_from`, cần thêm điều kiện phiên bản ấy đã được publish đến đúng môi trường serving trước `t`. Khi có nhiều phiên bản đáp ứng, contract phải quyết định ưu tiên, không cho phép join nhân nhiều dòng.

### Backfill không được “du hành thời gian”

Backfill một lịch sử feature với công thức sửa lỗi có thể tạo giá trị chính xác hơn **theo chuẩn hiện tại**. Nhưng nếu gắn `available_at=event_time` cho các giá trị vừa được tính lại hôm nay, training sẽ giả vờ rằng model trong quá khứ đã biết phiên bản mới.

Phân biệt rõ:

- **Historical availability replay:** khôi phục những gì thực sự được phục vụ lúc đó, dựa trên lịch sử publication/audit đầy đủ.
- **Recomputed counterfactual:** tính lại feature theo logic mới, dữ liệu/snapshot chỉ được phép dùng theo một giả định mô phỏng cụ thể.
- **Corrected offline truth:** làm sạch lịch sử để phục vụ phân tích hoặc nhãn đúng, **không tự đồng nghĩa** với feature đã khả dụng tại thời điểm gốc.

Mỗi bộ training phải khai báo nó thuộc trường hợp nào. Không trộn ba nghĩa trong cùng một trường `available_at`.

## 12. Snapshot/time travel không tự giải quyết leakage

Lakehouse thường hỗ trợ snapshot hoặc time travel theo khả năng table format. Điều này rất hữu ích để biết **đúng các file và phiên bản dữ liệu** đã được đọc. Tuy nhiên:

- Snapshot của bảng tại **ngày xây training** có thể đã chứa event đến muộn từ nhiều tháng trước.
- Snapshot `as of` của lakehouse không đồng nhất với **snapshot online feature store** nếu hai hệ được publish ở các thời điểm khác.
- Nếu lịch sử feature bị overwrite thay vì giữ phiên bản và `available_at`, snapshot hiện tại không thể suy ra thời điểm hệ thống từng biết giá trị cũ.
- Thời gian giữ snapshot có thể ngắn hơn nhu cầu tái tạo lịch sử huấn luyện, và vacuum/retention có thể khiến snapshot cũ không còn truy cập được.

Vì thế cần **cả snapshot để tái lập input** lẫn **metadata thời gian để lọc point-in-time**. Một lựa chọn tốt là giữ event/change log đủ lâu và ghi dấu thời điểm feature được công bố; khi việc tái dựng online history là yêu cầu quan trọng, có thể cần log thực tế kết quả online feature retrieval.

## 13. Giữ nhất quán khi materialize sang online feature store

Dữ liệu offline thường có lịch sử, còn online store chủ yếu phục vụ **giá trị hiện hành theo entity/key**, có TTL hoặc cache. Hai tầng có thể khác nhau ở:

| Vấn đề | Offline | Online | Cách kiểm soát |
| --- | --- | --- | --- |
| Version transform | dbt/Spark job v2 | Stream processor còn v1 | Dùng feature definition/version được kiểm soát, parity tests |
| Độ trễ | Backfill theo ngày/giờ | Materialization theo micro-batch | Theo dõi `computed_at`, `published_at`, lag |
| Dữ liệu đến muộn | Có thể truy lại mọi phiên bản | Có thể đã giữ bản mới hơn | Conditional update theo event version/time |
| Cache/TTL | Lịch sử không nhất thiết bị TTL | Key có thể expire | Quy tắc missing/default thống nhất |
| Null/cast | Decimal/nullable rõ | JSON/float/string hoặc serializer khác | Schema contract và test chuyển đổi |
| Múi giờ | Timestamp UTC trong lakehouse | App lấy timezone địa phương | Chuẩn hóa UTC, không dùng giờ máy |
| Khóa | `customer_id` | `tenant_id:customer_id` | Key mapping có version và test |
| Correction | Lưu bản ghi đã sửa | Giá trị cũ có thể chưa cập nhật | Versioned update và replay policy |
| ACL/masking | Warehouse có row/column policy | Store khác quyền | Bảo mật và phân loại phải nhất quán |

### Không để late event ghi đè giá trị mới hơn

Giả sử online store đã lưu feature `customer=C01`, `feature_event_at=10:12`, `value=160000`. Một event đến muộn từ `09:55` không được đơn giản `SET value=150000` chỉ vì nó đến sau trên network.

Pseudo-code:

```text
write_feature(key, candidate):
    current = online_store.get(key)

    if current is absent:
        insert_if_absent(candidate)
    else if candidate.feature_event_at > current.feature_event_at:
        compare_and_set_if_version_unchanged(candidate)
    else if candidate.feature_event_at == current.feature_event_at
         and candidate.source_version > current.source_version:
        compare_and_set_if_version_unchanged(candidate)
    else:
        no_change_or_quarantine(candidate)
```

**Đây là thuật toán minh họa**, không phải API dùng được ngay. So sánh–cập nhật phải **nguyên tử hoặc có optimistic concurrency control** theo khả năng online store, nếu không hai writer song song vẫn có thể gây lost update. Với corrections ảnh hưởng tổng hợp cửa sổ, một event cũ có thể làm thay đổi giá trị feature **mới nhất**; cần tính lại aggregation và phát hành version mới hợp lệ, không bỏ qua correction chỉ vì event gốc cũ.

### Quy tắc xuất bản an toàn

1. Tính feature theo version/contract đã duyệt.
2. Kiểm tra schema, entity key, null, uniqueness và giới hạn giá trị.
3. Gắn `feature_event_at`, `computed_at`, `published_at`, `feature_version`.
4. Upsert có điều kiện để bản đến muộn không ghi đè trái contract.
5. Ghi kết quả publish/commit và lag; retry idempotent với khóa ổn định.
6. Kiểm thử read-after-write và parity trên một tập entity mẫu.
7. Nếu publish thất bại, giữ freshness cảnh báo và chính sách fallback rõ ràng.

Không khai báo “đồng bộ offline–online” khi pipeline chỉ gửi thành công message nhưng online store chưa commit và người dùng chưa đọc được giá trị.

## 14. Mô hình đặc trưng online: TTL, default và freshness

Khi serving, **dữ liệu quá cũ** không nhất thiết tốt hơn dữ liệu thiếu. Contract phải xác định cách xử lý feature vượt TTL hoặc chưa được publish.

Ví dụ tại `decision_at=10:20`, bản feature mới nhất có `feature_event_at=09:40`: tuổi 40 phút, vượt TTL 30 phút nên phải được xem là **stale**, không tự trả 120.000 như feature hợp lệ. Với C01 ở phần 5, F03 lúc 10:12 còn đủ mới nên không gặp vấn đề này.

Chính sách khả dĩ:

| Trạng thái | Biểu diễn | Hành động serving |
| --- | --- | --- |
| **Available + fresh** | Có giá trị, phiên bản và thời điểm hợp lệ | Dùng bình thường |
| **Missing** | Không có bản nào cho entity | Sử dụng missing flag, default có nghĩa hoặc fallback theo contract |
| **Stale** | Có bản nhưng tuổi vượt TTL | Cảnh báo; xử lý riêng, không âm thầm giả fresh |
| **Invalid** | Sai schema/giá trị ngoài miền hợp lệ | Không đưa trực tiếp vào model, quarantine/error path |
| **Serving timeout** | Không biết store đã trả giá trị gì | Fallback với dấu vết và giới hạn latency |
| **Version mismatch** | Online feature definition khác model yêu cầu | Ngừng/điều hướng tới version tương thích |

Default phải có **ngữ nghĩa**. Với `number_of_purchases_7d`, 0 có thể hợp lý nếu contract xác nhận thật sự không có giao dịch. Với `customer_risk_score`, 0 có thể được hiểu là “ít rủi ro” và tạo sai lệch nghiêm trọng nếu giá trị thật chỉ là “chưa được tính”. Có thể dùng missing indicator hoặc model được huấn luyện với missingness tương ứng.

### Cache và thời gian quan sát

Nếu online store cập nhật lúc 10:05 nhưng API cache đến 10:10 mới expire, giá trị **có thể đọc bởi service dự đoán** tại 10:07 chưa chắc là bản ở store. Cần xác định `available_at` theo **điểm quan sát của mô hình** và ghi cache version/TTL nếu cache có ảnh hưởng. Quá trình backtest mô phỏng production không nên coi “đã ghi trong database” đồng nghĩa “mọi client đã thấy”.

## 15. Training–serving skew: kiểm thử đúng điều gì?

Training–serving skew có nhiều dạng:

- **Transform skew:** offline tính normalized amount bằng Decimal, online dùng float với quy tắc làm tròn khác.
- **Temporal skew:** offline lấy giá trị as-of decision, online bị trễ 15 phút hoặc ngược lại offline dùng bản đến muộn.
- **Schema/key skew:** offline dùng `customer_id`, online dùng nhầm khóa `account_id`; mất mapping tenant.
- **Missing/default skew:** training thay NULL bằng trung vị toàn tập tính từ tương lai, online dùng 0.
- **Distribution drift:** hành vi khách hàng thay đổi thật sau triển khai; dù pipeline nhất quán, phân phối vẫn khác training.
- **Availability skew:** nguồn hiện nay đã backfill nhưng dữ liệu cũ chưa từng xuất hiện trong online store khi mẫu training được ghi.

**Distribution drift không phải bằng chứng pipeline temporal sai**; cần phân biệt drift do thế giới thay đổi với lỗi pipeline/serving.

### Parity test có thể thực hiện

1. Chọn tập prediction ID có log online rõ `decision_at`, `feature_version`, `feature_record_id` và missing flag.
2. Tái dựng offline features từ lịch sử đúng phiên bản và snapshot, áp cùng cutoff.
3. So từng feature theo entity/decision: giá trị, null semantics, timestamp, version và freshness.
4. Với Decimal/ID, thường kỳ vọng chính xác tuyệt đối; với float, dùng dung sai được phê duyệt.
5. Đo tỷ lệ mismatch theo từng feature/version/nhóm khách hàng/môi trường.
6. Khi lỗi, tra đường lineage: nguồn, materialization, late data, cache, serializer, TTL và thời gian request.
7. Đưa test thành gate phát hành trước khi thay logic hoặc online store connector.

Nếu hệ thống online **không log giá trị/ID feature đọc được**, chỉ so sánh với trạng thái online hiện tại là chưa đủ để xác nhận một dự đoán lịch sử. Có thể ghi **feature reference/version/hash** theo chính sách bảo mật, hoặc lưu sampling có kiểm soát để phục vụ audit; tránh lộ PII trong prediction log.

## 16. Dữ liệu nhãn và thời điểm đủ điều kiện huấn luyện

Nhãn (*label*) thường chỉ được biết sau quyết định. Ví dụ mô hình dự đoán giao dịch có bị hoàn tiền trong **7 ngày tiếp theo** hay không. Với giao dịch lúc `2027-05-10T10:00Z`:

- Mô hình tại 10:00 chỉ được dùng feature biết tới 10:00.
- Để gán nhãn đủ 7 ngày, cần đợi tới ít nhất `2027-05-17T10:00Z`, cộng độ trễ nguồn/khóa sổ nếu hợp đồng yêu cầu.
- Nhãn có thể được tính từ sự kiện tương lai **vì đó chính là target**, nhưng không được đưa target hoặc biến thể của target vào feature.
- Khi tách train/validation/test, chia theo **thời gian quyết định** và kiểm soát overlap của label horizon để tránh leakage giữa các cửa sổ.

Ví dụ lỗi: một bảng hiện tại có cột `chargeback_confirmed` (chỉ biết ngày hôm sau), rồi notebook join vào cả feature và label cho giao dịch hôm trước. Model học được câu trả lời thay vì tín hiệu có sẵn lúc ra quyết định.

### Không dùng tương lai trong normalization và thống kê

Ngay cả khi point-in-time join dữ liệu gốc đúng, việc tính **global mean, standard deviation, target encoding, imputation hay vocabulary** từ toàn bộ dữ liệu bao gồm test/future cũng gây leakage. Những phép fit preprocessing có tham số học từ dữ liệu phải nằm **trong phạm vi training fold/window**, rồi áp dụng cùng artifact cho validation/test và online inference.

Data Engineering bảo đảm lịch sử feature đúng, còn ML pipeline phải quản lý preprocessing và label horizon tương ứng; cả hai cần cùng metadata và kiểm thử.

## 17. Backfill và replay giữ được sự nhất quán thế nào?

Backfill có thể cần khi sửa lỗi tính feature, đổi logic hoặc bổ sung lịch sử trước khi train model mới. Nhưng backfill có thể làm thay đổi dữ liệu nhiều tháng, gây offline–online mismatch và làm hỏng khả năng tái tạo bộ training cũ.

Một kế hoạch an toàn:

1. **Xác định mục đích:** sửa lỗi nguồn, bổ sung lịch sử thiếu, tái huấn luyện theo logic mới hay phục hồi online state?
2. **Chọn contract/version:** không âm thầm sửa nội dung feature đã xuất bản dưới cùng version nếu semantics thay đổi.
3. **Khóa phạm vi:** entity, partition, timestamp start/end, input snapshots và mã transform.
4. **Phân loại thời gian:** giữ `feature_event_at` nghiệp vụ và ghi `recomputed_at` thực tế. Không gán `available_at` quá khứ giả tạo cho bản mới.
5. **Chọn cách publish:** offline history version mới; nếu cập nhật online store, dùng cutover/parallel version và rule late-update.
6. **Kiểm tra dữ liệu:** uniqueness, window boundaries, value parity, null/missing, keys, label leakage.
7. **Chạy idempotent:** commit theo partition/manifest, retry an toàn; không append vô điều kiện.
8. **Thông báo consumer:** model nào dùng feature version cũ, model nào dùng version mới, ảnh hưởng training/retraining.
9. **Đối soát và lưu bằng chứng:** file snapshot, code/config SHA, input watermark, job run, kết quả test, thời điểm publish.
10. **Rollback có phạm vi:** khôi phục feature version/cutover nếu cần; đừng giả định rollback code tự xóa được dữ liệu sai đã ghi.

### Phiên bản hóa logic và dữ liệu

Nếu `spend_7d_v1` tính chi tiêu đã trừ hoàn tiền, còn `spend_7d_v2` tính chi tiêu trước hoàn tiền, đây là **thay đổi ngữ nghĩa**. Nên phát hành feature ID/version mới có migration thay vì ghi đè v1. Nếu v1 chỉ sửa một lỗi triển khai mà kết quả đã thay đổi, vẫn cần xem tác động đến model và training artifacts; không tự coi đó là hotfix không ảnh hưởng.

Ở hệ streaming, replay event cũ vào online store cần kiểm tra current watermark, source version và idempotency. Một record quá khứ có thể bổ sung **lịch sử offline**, nhưng không được xóa nhầm giá trị feature mới nhất đang phục vụ.

## 18. CI/CD và các kiểm tra DataOps cho point-in-time correctness

```mermaid
flowchart TD
    A["PR: feature logic/contract/config"] --> B["Schema + temporal contract checks"]
    B --> C["Unit tests: boundary / late / missing / correction"]
    C --> D["Spark/dbt integration point-in-time join"]
    D --> E["Staging parity với online serving"]
    E --> F{"Đạt quality và approval?"}
    F -- "Không" --> A
    F -- "Có" --> G["Promote artifact + feature version"]
    G --> H["Materialize/serve có giám sát"]
    H --> I["Drift, freshness, skew, audit, rollback"]
```

### Gate trước merge

- Bắt buộc khai báo `entity_keys`, `feature_event_at`, `available_at`, cutoff, TTL, window, version và owner.
- Kiểm tra field có timezone/kiểu thống nhất (ví dụ UTC TIMESTAMP; không trộn local date và instant).
- Unit test trường hợp dữ liệu đến sau decision: `event_time < decision_at < available_at` phải bị loại.
- Unit test record future: `feature_event_at > decision_at` phải bị loại.
- Test tie-break cùng event timestamp với nhiều correction; kết quả ổn định qua rerun.
- Test entity không có feature: vẫn giữ một dòng prediction, `NULL`/missing đúng contract.
- Test biên TTL và window: tại đúng 30 phút, quá 30 phút, đúng mốc 7 ngày.
- Test kết quả `COUNT(*)` sau join bằng số prediction đầu vào và `prediction_id` duy nhất.
- Test tránh dùng label/target trong feature hoặc preprocessing fit trên dữ liệu future.

### Gate trước phát hành production

- Training point-in-time join được thử với snapshot/feature version và dữ liệu có late arrivals.
- Version transform offline/online khớp hoặc có kết quả parity test được chấp nhận.
- Online materialization có watermark/freshness và retry idempotent; không bị late event ghi đè sai.
- Có policy quyền đọc feature nhạy cảm, phân loại dữ liệu, retention và audit.
- Có rollback/cutover nếu đổi tên feature, TTL, missing policy hoặc materialization logic.
- Release lưu Git commit, artifact digest, contract/feature version và config revision.

Không dùng ngưỡng “tỷ lệ leakage dưới 1%” cho lỗi dùng thông tin tương lai nếu contract yêu cầu **không có**. Một phát hiện future feature phải được điều tra, phân loại và sửa hoặc loại bỏ mẫu; không giải quyết bằng cách tăng dung sai mà không có cơ sở nghiệp vụ.

### Kiểm thử dbt/Spark

Có thể dùng dbt để quản lý model SQL, nguồn và test chất lượng, Spark để tính feature cửa sổ và as-of join, orchestrator để lập lịch/materialize. Nhưng **`dbt test` hoặc Spark job thành công không tự động kiểm chứng point-in-time correctness**; cần test riêng cho `available_at`, cutoff và late/correction cases.

## 19. Các truy vấn kiểm tra chất lượng dữ liệu

Giả sử một training dataset đã lưu `prediction_id`, `decision_at`, `feature_record_id`, `feature_event_at`, `available_at`, `value_vnd`.

### 19.1. Phát hiện dùng thông tin tương lai

```sql
SELECT prediction_id, feature_record_id
FROM training_features
WHERE feature_record_id IS NOT NULL
  AND (
    feature_event_at > decision_at
    OR available_at > decision_at
  );
```

Kỳ vọng **0 dòng**. Kết quả 0 dòng chưa chứng minh lịch sử `available_at` là đúng; nó chỉ chứng minh các timestamp đã lưu thỏa điều kiện. Cần audit cách ghi timestamp ngay từ producer.

### 19.2. Phát hiện prediction bị nhân bản

```sql
SELECT prediction_id, COUNT(*) AS n
FROM training_features
GROUP BY prediction_id
HAVING COUNT(*) <> 1;
```

Kỳ vọng **0 dòng** nếu contract yêu cầu một dòng/decision và cả missing vẫn được giữ bằng `LEFT JOIN`. Cần so thêm số `prediction_id` từ tập sự kiện gốc để phát hiện prediction bị bỏ mất hoàn toàn.

### 19.3. Tỷ lệ thiếu và quá cũ

```sql
SELECT
    COUNT(*) AS total_predictions,
    SUM(CASE WHEN feature_record_id IS NULL THEN 1 ELSE 0 END)
        AS missing_predictions,
    SUM(
        CASE WHEN feature_record_id IS NOT NULL
              AND feature_event_at < decision_at - INTERVAL '30 minutes'
             THEN 1 ELSE 0 END
    ) AS stale_predictions
FROM training_features;
```

Câu SQL mang tính minh họa theo PostgreSQL và cần điều chỉnh dialect khác. Nếu join đã loại mọi bản vượt TTL, `stale_predictions` thường bằng 0 và các trường hợp “chỉ có bản cũ” xuất hiện như `missing`. Muốn phân biệt **never existed** với **stale-only**, cần truy vấn hoặc metadata riêng cho bản gần nhất **trước khi áp TTL**.

### 19.4. Đối soát snapshot và nguồn

Ngoài SQL, cần ghi các con số kiểm chứng:

- Số prediction gốc và sau join.
- Số entity duy nhất, số dòng feature candidate và số dòng được chọn.
- Số feature bị loại vì event time tương lai, available time tương lai, quá TTL, sai version.
- Số correction/late arrival, tỉ lệ missing, phân vị freshness lag.
- Kết quả so sánh offline–online trên các prediction có log serving thật.

Một dataset với **0 lỗi ràng buộc timestamp nhưng 90% feature missing** có thể vẫn không hữu ích. Data quality phải đánh giá đủ cả correctness, completeness và timeliness.

## 20. Observability và SLO cho dữ liệu ML

| Chỉ số | Định nghĩa gợi ý | Cần tránh |
| --- | --- | --- |
| **Point-in-time violation count** | Số feature được chọn có event/available time sau decision | Chỉ kiểm tra `event_time`, bỏ `available_at` |
| **Serving freshness age** | `decision_at - feature_event_at` của bản đang phục vụ | Nhầm với `now - ingestion_time` |
| **Publication lag** | `online_visible_at - feature_event_at` hoặc `computed_at` theo contract | Nhầm job FINISHED với value đã đọc được |
| **Missing/stale rate** | Tỉ lệ request có missing hoặc vượt TTL, theo feature/entity cohort | Gộp NULL và giá trị 0 |
| **Offline–online parity mismatch** | Sai khác khi cùng request/feature version/cutoff | So offline lịch sử với online giá trị hiện tại |
| **Materialization backlog** | Event/changelog chưa được công bố trong online store | Chỉ nhìn hàng đợi ingestion, bỏ writer lỗi |
| **Late/correction rate** | Tỷ lệ event đến trễ hoặc có bản sửa | Bỏ event quá watermark không ghi DLQ |
| **Training dataset reproducibility** | Tái dựng được số dòng, feature IDs/values trên snapshot/version cũ | Chỉ lưu tên bảng mà không lưu phiên bản |
| **Serving latency p95/p99** | Thời gian lấy feature và tính điểm | Tăng độ chính xác bằng cách chờ nguồn vô hạn |
| **Feature drift** | Phân phối feature thay đổi theo thời gian | Tự kết luận thay đổi phân phối là leakage |

Ví dụ một SLO nội bộ: “99% online lookups của `spend_7d` có feature không quá 30 phút, và p95 API feature retrieval dưới 50 ms”. Các ngưỡng là **giả định**, cần xác định thời gian đo, tỷ lệ missing và cách xử lý khi nguồn chưa có dữ liệu. Không đánh đổi correctness bằng cách trả một giá trị sai nhưng đủ nhanh.

Khi xảy ra sự cố, dashboard cần giúp trả lời: **feature bị sai từ nguồn, tính toán, lịch publish, cache, checkpoint, đọc online hay bước ghép training?** Gắn metrics với `feature_id`, version, environment, job/run, nguồn và materialization lag để khoanh vùng.

## 21. Bảo mật, quyền truy cập và khả năng tái lập

Feature ML có thể chứa dữ liệu hành vi cá nhân, vị trí, hồ sơ tài chính hoặc thông tin sức khỏe. Tái lập huấn luyện không đồng nghĩa cho phép lưu mọi giá trị nhạy cảm vô thời hạn.

Các yêu cầu vận hành:

- Phân loại feature và entity key, giới hạn quyền theo môi trường và mục đích huấn luyện/serving.
- Mã hóa khi truyền và lưu, bảo vệ quyền đọc lịch sử offline và online.
- Không ghi raw feature chứa PII vào application logs, traces hoặc ví dụ benchmark không được phê duyệt.
- Prediction audit nên ghi `prediction_id`, model version, feature version, record ID/timestamp và trạng thái freshness; nếu cần giá trị mẫu phải có chính sách sampling/redaction.
- Retention của raw events, offline history, checkpoint, snapshot và prediction logs phải được phối hợp để đủ tái tạo trong phạm vi được phép.
- Khi dữ liệu bị xóa theo chính sách, mô tả giới hạn khả năng tái tạo và bảo đảm các bản phục vụ online được cập nhật/thu hồi phù hợp.
- Sử dụng các kiểm soát DataOps như audit quyền, lineage, CI/CD approval và kiểm tra dữ liệu theo contract.

Không suy rằng vì dữ liệu từng tồn tại trong training set thì có thể tiếp tục sử dụng nó sau khi chính sách quyền sử dụng thay đổi.

## 22. Những lỗi phổ biến khi triển khai

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng feature bảng hiện tại để train lịch sử | Model nhìn trước tương lai | Dùng feature history và point-in-time join |
| Chỉ lọc `event_time <= decision_at` | Dùng dữ liệu đến muộn chưa khả dụng | Thêm `available_at` được đo tại serving boundary |
| Gán `available_at = event_time` khi backfill | Ngụy tạo lịch sử khả dụng | Giữ publication/knowledge timestamp thật, phân loại counterfactual |
| Dùng `ingested_at` của raw làm online availability | Đánh giá cao khả năng online store | Đo commit/visibility ở lớp phục vụ |
| `SELECT MAX(feature_event_at)` nhưng không tie-break | Chọn correction không xác định | Version và record ID ổn định |
| Join nhiều dòng feature vào một prediction | Nhân bản label và lệch phân phối | Chọn một bản theo quy tắc, test unique |
| Biến NULL thành 0 không có hợp đồng | Che dấu missing, sai quyết định | Missing indicator, defaults theo semantics |
| Offline và online khác TTL | Training có feature online không dùng được | Dùng cùng contract và test parity |
| Late event ghi đè feature mới | Online feature nhảy lùi | Conditional update/optimistic concurrency |
| SCD2 chỉ lưu valid time | Không biết hệ thống từng nhìn thấy phiên bản nào | Lưu knowledge/system time và publication |
| Chỉ có snapshot hiện tại | Không tái dựng giá trị serving lịch sử | Version/snapshot + lịch publish/serving logs |
| Tính normalization từ toàn bộ dữ liệu | Leakage qua thống kê preprocessing | Fit trên training window/fold |
| Thay feature logic mà không version | Model cũ đọc giá trị mang nghĩa mới | Versioned contract, canary và migration |
| Chỉ so aggregate offline/online | Che sai lệch theo entity/cohort | Row-level parity theo prediction ID có sampling |
| Benchmark point-in-time không có case late/correction | Lỗi chỉ lộ trong production | Fault injection và test theo các mốc thời gian |

## 23. Bài thực hành: dựng bảng huấn luyện tại thời điểm quyết định

### Đề bài

Một mô hình đánh giá rủi ro của khách hàng dùng đặc trưng `customer_spend_7d_vnd`. Với mỗi yêu cầu dự đoán, chỉ được lấy bản feature **có event time không muộn hơn decision time, đã khả dụng ở decision time**, và **không cũ hơn 30 phút**. Nếu không có bản phù hợp, trả `NULL` và `feature_missing=true`. Tất cả giờ bên dưới ở UTC và dữ liệu là giả định.

**Các dự đoán:**

| ID | Customer | Decision time |
| --- | --- | --- |
| P1 | A | 20/06/2027 10:00 |
| P2 | A | 20/06/2027 10:20 |
| P3 | B | 20/06/2027 11:00 |
| P4 | C | 20/06/2027 11:10 |
| P5 | A | 20/06/2027 11:00 |

**Lịch sử feature:**

| Feature ID | Customer | Event time | Available time | Value (VND) | Ghi chú |
| --- | --- | --- | --- | ---: | --- |
| F1 | A | 09:40 | 09:45 | 100.000 | Bản đầu |
| F2 | A | 09:55 | 10:05 | 130.000 | Đến sau P1 |
| F3 | A | 10:10 | 10:12 | 140.000 | Bản mới |
| F4 | B | 10:35 | 10:36 | 0 | Hợp lệ, không có chi tiêu |
| F5 | B | 10:50 | 11:03 | 60.000 | Đến sau P3 |
| F6 | C | 10:20 | 10:21 | 90.000 | Cũ hơn TTL tại P4 |

Giả định mọi `source_version` không xung đột và không có bản ghi khác. Production hiện tại lưu trong online store giá trị mới nhất của A = 140.000, B = 60.000, C = 90.000, **không có lịch sử đầy đủ** trên online store. Một nhóm khác đề xuất lấy trực tiếp ba giá trị current đó để dựng toàn bộ training set.

**Yêu cầu:**

1. Chọn bản feature cho từng prediction P1–P5 theo hai điều kiện thời gian và TTL. Ghi rõ khi thiếu và tại sao.
2. Tính số prediction có feature hợp lệ và tỷ lệ missing trong năm mẫu.
3. Chỉ ra ít nhất ba dòng sẽ sai nếu join với current online values mà không xét thời gian.
4. Viết điều kiện `WHERE` và thứ tự `ORDER BY` cho point-in-time join; nêu cách bảo đảm một dòng/prediction.
5. Giải thích vì sao F2 không thể dùng cho P1 dù `event_time` của F2 là 09:55.
6. Giả sử ngày 22/06 job backfill sửa giá trị F1 từ 100.000 thành 110.000 theo dữ liệu hiện được xác minh; liệu có được thay thế giá trị dùng ở P1 như thể phiên bản sửa đã có từ 20/06 không?
7. Nếu online store trả 130.000 cho A tại 10:20 trong khi offline join chọn 140.000, cần điều tra những trường/nguồn log nào?
8. Đề xuất ít nhất sáu kiểm tra tự động và một chỉ số monitoring để ngăn lỗi quay lại.
9. Đề xuất metadata tối thiểu để lưu một training snapshot có thể tái tạo được, kể cả khi feature logic sau này đổi phiên bản.
10. Giải thích khác nhau giữa `window=7 days` và `lookback_ttl=30 minutes`.

### Tự đối chiếu

| Prediction | Kết quả đúng | Giá trị (VND) | Lập luận |
| --- | --- | ---: | --- |
| P1 | F1 | 100.000 | F2 chỉ khả dụng 10:05, F1 cách decision 20 phút |
| P2 | F3 | 140.000 | F3 đã publish 10:12, event 10:10; cách 10 phút |
| P3 | F4 | 0 | F5 chỉ publish 11:03, F4 cách 25 phút |
| P4 | Missing | `NULL` | F6 cách decision 50 phút, vượt TTL 30 phút |
| P5 | Missing | `NULL` | F3 ở 10:10 cách 11:00 50 phút; không có bản mới đủ TTL |

Có **3/5 prediction** có feature hợp lệ, **2/5 thiếu**, nên tỷ lệ missing = **40%**.

Đọc current online store sẽ sai ở P1 (lấy 140.000 thay vì 100.000), P3 (lấy 60.000 thay vì 0), P4 (trả 90.000 thay vì missing) và P5 (trả 140.000 thay vì missing). P2 tình cờ trùng current value nhưng điều đó **không chứng minh cách join current là đúng**.

Khi F1 được sửa ngày 22/06, muốn tái tạo **lịch sử thực tế phục vụ tại P1** thì giữ bản F1 cũ 100.000 và thời gian khả dụng gốc. Bản sửa cần có version và thời gian recorded/published đúng, hoặc tạo dataset counterfactual được ghi nhãn rõ; không giả mạo khả dụng ngày 20/06.

Nếu offline chọn F3 nhưng online thực tế trả F2 ở P2, cần kiểm tra materialization lag, online write/commit, cache, event ordering, feature version, request ID, TTL và timestamp quan sát. Không thể tự khẳng định phía online sai nếu chưa xác minh đường serving, version và freshness contract.

Các test quan trọng gồm: unique `prediction_id`, không có future `feature_event_at`, không có future `available_at`, biên TTL, late arrival, missing/zero, tie-break correction, feature version, parity offline–online và consistency của timezone. Dataset manifest nên lưu prediction snapshot, feature history snapshot, feature definition/code SHA, join policy, data contract version, timestamps, transform/dependency versions và kết quả kiểm thử.

## 24. Checklist triển khai trong dự án DataOps

### Thiết kế dữ liệu và hợp đồng

- [ ] Định nghĩa rõ `decision_at`, `event_time`, `available_at` và múi giờ UTC.
- [ ] Chứng minh `available_at` phản ánh sự khả dụng ở đúng đường serving, không chỉ ingestion.
- [ ] Có entity key, feature version, source version, tie-break, TTL, window và missing policy.
- [ ] Phân biệt valid time với knowledge/system time nếu dữ liệu có correction.
- [ ] Có nhãn và label horizon riêng, không đưa thông tin của target tương lai vào feature.

### Thu thập, xử lý và lưu trữ

- [ ] Ingestion lưu mốc thời gian và event ID có nguồn gốc kiểm chứng.
- [ ] Spark/dbt biến đổi cùng feature definition; materialization có version/lineage.
- [ ] Offline feature history giữ đủ phiên bản hoặc log cần thiết cho point-in-time join.
- [ ] Online writer có idempotency, version check, conditional update và monitoring.
- [ ] Backfill không tự gán lại `available_at` của quá khứ; có kế hoạch version/cutover.
- [ ] Có snapshot, retention và chính sách bảo mật phù hợp khả năng tái tạo.

### Phát hành và vận hành

- [ ] CI test late data, future data, TTL, correction, missing, uniqueness và parity.
- [ ] Training set giữ một dòng/decision cùng metadata/version có thể tái lập.
- [ ] Theo dõi online lag, stale/missing, parity mismatch, feature drift và lỗi retrieval.
- [ ] Có prediction log/feature audit an toàn, đủ truy vết khi điều tra sai lệch.
- [ ] Thay logic/TTL/default/materialization phải được review theo mức ảnh hưởng.
- [ ] Có runbook khôi phục, replay và rollback, không làm sai lịch sử feature.
- [ ] Đo cost/performance cho join lịch sử và serving latency, không đánh đổi correctness.

## 25. Ghi nhớ cốt lõi

Trong hệ thống dữ liệu học máy, câu hỏi không phải chỉ là **“giá trị feature nào đúng?”** mà còn là **“giá trị nào đã được biết và có thể được mô hình sử dụng tại chính thời điểm quyết định?”**. `event_time` giúp loại dữ liệu của tương lai nghiệp vụ; `available_at` giúp loại dữ liệu đến hoặc được công bố sau thời điểm quyết định; TTL và feature contract giúp tránh dùng giá trị quá cũ hay sai nghĩa.

Với warehouse/lakehouse, dbt, Spark, ingestion batch/streaming và DataOps, cần giữ lịch sử có phiên bản, thiết kế point-in-time join, đồng bộ offline/online với ngữ nghĩa rõ, kiểm thử các ca late/correction và quan sát feature thực sự được phục vụ. Khi đó, tập huấn luyện mới phản ánh điều hệ thống có thể biết ở production, giảm leakage và giúp mô hình được triển khai đáng tin cậy hơn.

