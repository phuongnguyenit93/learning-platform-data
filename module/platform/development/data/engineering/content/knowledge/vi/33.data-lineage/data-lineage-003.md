# Thu thập lineage từ truy vấn, artifact dbt và job Spark

## Mục tiêu học tập

Trong kỹ thuật dữ liệu, *data lineage* (nguồn gốc và luồng biến đổi dữ liệu) trả lời ba câu hỏi: dữ liệu đến từ đâu, đã đi qua những phép xử lý nào và đang được sử dụng ở đâu. Một sơ đồ lineage có ích cho phân tích tác động, điều tra sai lệch số liệu, kiểm toán và vận hành pipeline. Tuy nhiên, sơ đồ chỉ đáng tin khi có bằng chứng rõ ràng về cách từng quan hệ được tạo ra.

Sau bài này, người học có thể:

- Phân biệt lineage **khai báo** (dependency trong dbt), **suy luận** (phân tích SQL) và **quan sát lúc chạy** (sự kiện từ Spark).
- Thu thập quan hệ đầu vào/đầu ra ở mức bảng và mức cột, đồng thời nêu được giới hạn của từng cách.
- Đọc các artifact chính của dbt, đặc biệt là `manifest.json` và `run_results.json`, để liên kết mô hình với dữ liệu vật lý.
- Thiết kế đường đi thu thập, chuẩn hóa định danh, loại trùng, lưu bằng chứng và kiểm tra một đồ thị lineage thống nhất.
- Nhận biết các tình huống khó như CTE, mô hình dbt `ephemeral`, SQL động, job thất bại và Spark Structured Streaming.

Bài học thuộc chủ đề **Nguồn gốc dữ liệu** của module **DATA_ENGINEERING**: thiết kế kho dữ liệu/lakehouse, xây dựng luồng biến đổi theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng và vận hành với dbt, Spark cùng công cụ DataOps. Lineage là lớp siêu dữ liệu liên kết các công việc đó: khi một bảng nguồn đổi cấu trúc, đội vận hành có thể lần theo các mô hình và job có nguy cơ bị ảnh hưởng.

## 1. Một pipeline có ba nguồn bằng chứng

Xét hệ thống thương mại điện tử có các bảng đầu vào `raw.orders` và `raw.customers`. dbt chuẩn hóa dữ liệu thành `analytics.stg_orders`, `analytics.stg_customers`, sau đó kết hợp thành `analytics.fct_order_revenue`. Một job Spark tổng hợp doanh thu theo ngày vào `gold.daily_revenue`.

```mermaid
flowchart LR
    O["raw.orders"] --> SO["analytics.stg_orders"]
    C["raw.customers"] --> SC["analytics.stg_customers"]
    SO --> F["analytics.fct_order_revenue"]
    SC --> F
    F --> S["Spark: daily_revenue"]
    S --> G["gold.daily_revenue"]
```

Ta có thể nhìn pipeline qua ba cửa sổ khác nhau:

| Nguồn thu thập | Bằng chứng thu được | Câu hỏi trả lời tốt | Giới hạn chính |
| --- | --- | --- | --- |
| Lịch sử truy vấn / SQL đã biên dịch | SQL đọc bảng nào, ghi bảng nào, cột đầu ra phụ thuộc biểu thức nào | Phép biến đổi SQL có luồng dữ liệu ra sao? | SQL động, UDF, bảng tạm và tên không được phân giải có thể làm suy luận thiếu chính xác |
| Artifact dbt | `ref()`, `source()`, quan hệ phụ thuộc giữa node, cấu hình materialization | Mô hình được thiết kế phụ thuộc vào gì? | Quan hệ khai báo không khẳng định job đã chạy thành công; `ephemeral` không có bảng vật lý riêng |
| Sự kiện job Spark | Job/run nào đọc hoặc ghi dataset nào, trạng thái và thời điểm thực thi | Một lần chạy đã thực sự đi qua những đầu vào/đầu ra nào? | Mức độ ghi nhận tùy connector, phiên bản, nguồn dữ liệu và kiểu ghi |

**Không nên lấy một nguồn làm sự thật duy nhất.** dbt cung cấp cấu trúc phụ thuộc; SQL giải thích các quan hệ và phép biến đổi; Spark cung cấp bối cảnh lần chạy. Khi hợp nhất, giữ lại từng bằng chứng để phân biệt *được khai báo*, *được suy luận* và *đã được quan sát*.

## 2. Mô hình lineage cần lưu những gì?

Một hệ thống thu thập cần thống nhất các khái niệm trước khi viết connector:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dataset | Bảng, view, file/object path, topic hoặc tập dữ liệu có định danh ổn định | `analytics.fct_order_revenue` |
| Job | Đơn vị xử lý tạo hoặc tiêu thụ dữ liệu | `dbt model fct_order_revenue`, `Spark daily_revenue` |
| Run | Một lần thực thi của job | Một `runId` và thời điểm chạy |
| Data flow | Quan hệ một dataset đầu vào ảnh hưởng dataset đầu ra | `stg_orders → fct_order_revenue` |
| Column lineage | Quan hệ giữa cột nguồn và cột đích, có thể kèm biểu thức | `stg_orders.amount → fct_order_revenue.amount` |
| Evidence | Nguồn bằng chứng, thời điểm, phiên bản và mức tin cậy | `manifest.json` của commit A, query ID B, Spark run C |

Cần tách **lineage ở mức dataset** khỏi **lineage ở mức cột**. Quan hệ `orders → revenue` cho biết bảng phụ thuộc; nó chưa chứng minh cột `orders.amount` tác động thế nào đến `revenue`. Ở mức cột còn có sự khác nhau giữa *phụ thuộc giá trị trực tiếp* (ví dụ `SUM(amount)`) và *phụ thuộc điều kiện* (ví dụ `WHERE status = 'paid'` quyết định dòng nào được tính).

Tương tự, **phụ thuộc điều phối** (job A phải hoàn tất trước job B) không tự động đồng nghĩa với **luồng dữ liệu** (B thực sự đọc đầu ra của A). Trong kiến trúc lakehouse, cần lưu cả quan hệ giữa dataset và liên kết job/run để có thể xem đồ thị ở nhiều mức chi tiết.

Một định danh vật lý tối thiểu cần giữ **môi trường + hệ thống/catalog + namespace/schema + tên đối tượng**. Chẳng hạn, bảng `prod.analytics.orders` và `dev.analytics.orders` là hai dataset khác nhau. Với file cần đường dẫn chuẩn và nơi lưu trữ; với topic cần cluster và topic. Việc viết thường tên phải theo quy tắc phân biệt hoa/thường của chính hệ thống nguồn, không áp một luật cho mọi engine.

## 3. Thu thập lineage từ câu truy vấn SQL

### 3.1. Lấy truy vấn ở đâu?

Nguồn thực tế có thể là query history/audit log của data warehouse, log của orchestrator, SQL đã biên dịch từ dbt hoặc các sự kiện truy vấn của engine. Một bản ghi hữu ích nên có:

- `query_id`, engine và SQL dialect;
- SQL hoặc tham chiếu an toàn tới SQL đã được che thông tin nhạy cảm;
- catalog/schema mặc định, principal hoặc service account thực thi;
- thời điểm bắt đầu/kết thúc, trạng thái thành công/thất bại;
- job/run liên quan nếu có, cùng commit/code version khi truy vết được.

Thông tin catalog mặc định rất quan trọng. Câu `SELECT * FROM orders` không thể được gán chắc chắn cho `prod.raw.orders` nếu không biết session đang ở database/schema nào. Log có thể bị lấy mẫu, hết hạn lưu, thiếu truy vấn hoặc không cho quyền đọc; lineage thu được từ log luôn cần ghi rõ phạm vi bao phủ.

### 3.2. Phân tích cú pháp thay vì chỉ tìm chuỗi

Giả sử một truy vấn được dbt biên dịch rồi thực thi:

```sql
INSERT INTO analytics.fct_order_revenue
    (order_id, order_date, amount, segment)
SELECT
    o.order_id,
    CAST(o.created_at AS DATE) AS order_date,
    o.amount,
    c.segment
FROM analytics.stg_orders AS o
LEFT JOIN analytics.stg_customers AS c
    ON o.customer_id = c.customer_id;
```

Đối với truy vấn này:

1. **Đích ghi** là `analytics.fct_order_revenue`, được xác định từ câu `INSERT INTO`.
2. **Nguồn đọc** là `analytics.stg_orders` và `analytics.stg_customers`.
3. Các quan hệ mức cột gồm `stg_orders.order_id → fct_order_revenue.order_id`, `stg_orders.created_at → fct_order_revenue.order_date` qua phép `CAST`, `stg_orders.amount → fct_order_revenue.amount` và `stg_customers.segment → fct_order_revenue.segment`.
4. Hai cột `customer_id` tham gia điều kiện ghép. Chúng có thể ảnh hưởng dòng và giá trị `segment` nhưng không nhất thiết là nguồn giá trị trực tiếp của từng cột đầu ra.

Để khai thác tự động, nên dùng **parser hiểu dialect và cây cú pháp trừu tượng (AST)**, sau đó phân giải alias/scope. Biểu thức `o.amount` phải được nối về bảng ứng với alias `o`; CTE phải được lần qua truy vấn con. Ví dụ sau là thuật toán khái quát, **không phải một parser SQL hoàn chỉnh**:

```text
parse(sql, dialect)
  -> nhận diện thao tác đọc/ghi (INSERT, CTAS, MERGE, VIEW, ...)
  -> phân giải catalog, schema mặc định, alias và CTE theo scope
  -> trích các nguồn là bảng vật lý và các đích ghi
  -> lần biểu thức SELECT tới cột nguồn (nếu hỗ trợ)
  -> xuất edge + độ tin cậy + query_id + trạng thái thực thi
```

Với câu:

```sql
WITH paid_orders AS (
    SELECT order_id, amount
    FROM raw.orders
    WHERE status = 'paid'
)
SELECT SUM(amount)
FROM paid_orders;
```

`paid_orders` chỉ là **CTE trong phạm vi câu lệnh**, không mặc nhiên là một dataset vật lý. Nguồn đọc thực tế là `raw.orders`. `status` tạo phụ thuộc lọc, còn `amount` đi vào phép tổng hợp. Vì câu lệnh trên chỉ `SELECT` và chưa có đích ghi, không được tự tạo một cạnh vật lý từ `raw.orders` sang một bảng đích tưởng tượng.

Các kiểu SQL cần xử lý riêng:

| Kiểu câu lệnh | Cách ghi lineage |
| --- | --- |
| `INSERT INTO … SELECT` / `CREATE TABLE AS SELECT` | Tạo cạnh từ nguồn đọc đến bảng ghi khi có đủ thông tin |
| `CREATE VIEW … AS SELECT` | Ghi phụ thuộc của view vào nguồn; chú thích đây là định nghĩa view |
| `MERGE` / `UPDATE … FROM` | Phân tích nguồn, đích và điều kiện; thận trọng với phụ thuộc dữ liệu cũ ở đích |
| `SELECT` thuần | Lưu nguồn đọc của query/job; chỉ gắn đích nếu biết consumer thực tế |
| SQL động, UDF, bảng tạm, wildcard | Ghi nhận phần phân giải được, đánh dấu chưa đầy đủ; tránh tự suy ra mọi cạnh |

Tách hai bước **phân tích SQL** và **xác nhận thực thi**. AST có thể cho biết truy vấn *có ý định* ghi bảng, nhưng query lỗi hoặc bị rollback không chứng minh bảng đích đã có dữ liệu mới. Ngược lại, lineage của view là phụ thuộc theo định nghĩa, không phải bằng chứng view đã được truy vấn.

### 3.3. Khi nào dùng execution plan?

Với CTE phức tạp, macro, view lồng nhau hoặc tên được ánh xạ qua catalog, logical/analyzed plan do engine sinh ra có thể giúp nhận diện các relation đã phân giải. Plan vẫn cần được gắn với query/run tương ứng và đúng quyền truy cập; một `EXPLAIN` chưa thực thi không thể thay thế bằng chứng chạy thành công. Việc suy luận tới từng cột từ plan còn phụ thuộc API và phiên bản engine.

## 4. Thu thập lineage từ artifact dbt

dbt tạo DAG ở mức tài nguyên dựa trên `ref()` và `source()`. Khi biên dịch, dbt còn áp dụng macro, cấu hình database/schema/alias, và materialization để tạo SQL cho adapter đích. Các artifact thường nằm trong thư mục `target/` của dự án.

| Artifact | Vai trò trong lineage | Cần lưu ý |
| --- | --- | --- |
| `manifest.json` | Danh sách `nodes`, `sources`, định danh `unique_id`, `depends_on.nodes` và cấu hình | Nguồn chính cho DAG **khai báo**; không đồng nghĩa lần chạy thành công |
| `run_results.json` | Kết quả thực thi của các node được chọn, trạng thái/thời gian thực thi | Có thể không chứa node không được chạy; cần ghép bằng `unique_id` |
| SQL được compile | Biểu thức SQL sau khi xử lý Jinja/macro, hữu ích cho lineage mức cột | Có thể chỉ xuất hiện khi đã compile/run, tùy phiên bản và loại node |
| `catalog.json` (khi được tạo) | Thông tin bảng/cột do adapter introspect | Hỗ trợ bổ sung schema; không thay thế quan hệ phụ thuộc |

Thông thường, `dbt parse` tạo `manifest.json`; `dbt compile` hoặc các lệnh thực thi phù hợp giúp lấy SQL đã biên dịch; `dbt run`/`dbt build` tạo kết quả chạy. Cần kiểm tra phiên bản dbt và cách CI lưu artifact để không giả định mọi artifact luôn tồn tại.

### 4.1. Đọc quan hệ khai báo

Một phần nội dung rút gọn, mang tính minh họa:

```json
{
  "nodes": {
    "model.shop.fct_order_revenue": {
      "resource_type": "model",
      "name": "fct_order_revenue",
      "depends_on": {
        "nodes": [
          "model.shop.stg_orders",
          "model.shop.stg_customers"
        ]
      },
      "config": {"materialized": "table"}
    }
  }
}
```

Từ đó có thể ghi hai cạnh **dependency logic**:

```text
model.shop.stg_orders     -> model.shop.fct_order_revenue
model.shop.stg_customers  -> model.shop.fct_order_revenue
```

Mã Python sau chỉ trích quan hệ phụ thuộc giữa **node dbt**, chưa chuyển node thành tên bảng vật lý và chưa xử lý lineage cột:

```python
import json
from pathlib import Path

manifest = json.loads(
    Path("target/manifest.json").read_text(encoding="utf-8")
)
resources = {
    **manifest.get("sources", {}),
    **manifest.get("nodes", {}),
}

for child_id, child in manifest.get("nodes", {}).items():
    if child.get("resource_type") not in {"model", "snapshot"}:
        continue
    for parent_id in child.get("depends_on", {}).get("nodes", []):
        if parent_id in resources:
            print(parent_id, "->", child_id)
```

Đây là bước trích DAG. Một hệ thống production cần thêm các bước sau:

1. Từ `unique_id` tìm `database`, `schema`, `alias`/`identifier` hoặc `relation_name` để xác định **đúng đối tượng ở hệ thống đích**; tên model trong dbt không nhất thiết trùng tên bảng vật lý.
2. Phân biệt `source`, `model`, `seed`, `snapshot` và các loại resource khác. Không biến test, metric hay exposure thành bảng vật lý chỉ vì chúng có dependency.
3. Với model có `materialized: ephemeral`, giữ node biến đổi logic hoặc lần về các nguồn vật lý được inlined vào SQL của model downstream. Không tạo một bảng `ephemeral` không tồn tại.
4. Dùng SQL đã biên dịch để tìm quan hệ mức cột; `depends_on.nodes` tự nó **không đủ** để khẳng định cột nguồn tác động cột đích.
5. Lưu `invocation_id`, phiên bản artifact, commit và môi trường của lần xây dựng để tránh ghép metadata của hai lần triển khai khác nhau.

### 4.2. Ghép với kết quả chạy

Giả sử `manifest.json` cho biết model `fct_order_revenue` phụ thuộc hai model staging. `run_results.json` có kết quả `success` của chính node đó ở lần chạy gần nhất. Hệ thống nên giữ **hai thông tin riêng**:

- *Declared:* Trong phiên bản dự án này, `fct_order_revenue` có hai phụ thuộc đã khai báo.
- *Observed/verified execution:* Node này đã có kết quả thành công trong một lần chạy cụ thể, theo artifact và adapter tương ứng.

Một model không xuất hiện trong `run_results.json` có thể đơn giản là **không được chọn chạy**; không được diễn giải thành lỗi. Ngược lại, `success` của dbt là bằng chứng về thực thi node, nhưng mức độ xác nhận thay đổi dữ liệu còn phụ thuộc materialization, transaction và cách adapter ghi.

## 5. Thu thập lineage từ Spark

Spark có thể đọc/ghi bảng catalog, Delta/Iceberg/Hudi, Parquet, JDBC, Kafka, object storage và nhiều loại nguồn khác. Lineage của Spark thường cần quan sát **tác vụ đã thực thi**, vì tên bảng/đường dẫn có thể được truyền qua tham số lúc chạy thay vì nằm cố định trong mã.

Ví dụ job PySpark:

```python
from pyspark.sql import functions as F

source = spark.read.table("analytics.fct_order_revenue")
daily = source.groupBy("order_date").agg(
    F.sum("amount").alias("revenue")
)

daily.write.mode("overwrite").saveAsTable("gold.daily_revenue")
```

Lineage ở mức dataset là `analytics.fct_order_revenue → gold.daily_revenue`, thông qua job `daily_revenue`. Ở mức cột: `fct_order_revenue.amount → daily_revenue.revenue` qua `SUM`; `order_date → order_date` là khóa nhóm. Việc chuyển đổi/ghi thực tế cần được quan sát ở bước action/write; một DataFrame được khai báo nhưng không chạy action chưa đủ chứng minh dữ liệu đã được ghi.

### 5.1. Sự kiện từ Spark listener và OpenLineage

Một hướng phổ biến là dùng tích hợp OpenLineage cho Spark (phụ thuộc bản Spark và connector) để phát sự kiện về **job**, **run**, **inputs**, **outputs** và thời điểm/trạng thái. OpenLineage mô tả các dataset bằng `namespace` và `name`; các facet có thể bổ sung thông tin schema, version, cột, hoặc thông tin khác khi integration hỗ trợ.

Ví dụ sự kiện đã giản lược để minh họa các trường cốt lõi:

```json
{
  "eventType": "COMPLETE",
  "eventTime": "2026-12-01T09:30:00Z",
  "run": {"runId": "b532e865-11ae-4fc6-89a4-9d70a0451f84"},
  "job": {
    "namespace": "spark://production",
    "name": "daily_revenue"
  },
  "inputs": [
    {
      "namespace": "warehouse://production",
      "name": "analytics.fct_order_revenue"
    }
  ],
  "outputs": [
    {
      "namespace": "warehouse://production",
      "name": "gold.daily_revenue"
    }
  ],
  "producer": "https://example.org/lineage/spark-integration"
}
```

Đây là **minh họa dạng event**, không phải một log đã được thu từ hệ thống thật. Khi triển khai cần cấu hình listener/agent, transport tới backend thu thập, quyền truy cập và phiên bản tích hợp phù hợp. Không mặc định rằng connector quan sát được mọi source/sink, mọi biểu thức cột hoặc phép biến đổi tùy chỉnh.

Một quy trình thu thập thực tế:

1. Gắn tên job và định danh run duy nhất khi submit Spark; truyền thêm môi trường, phiên bản code và tham số hữu ích.
2. Bật integration/listener tương thích, cấu hình đường gửi sự kiện tới collector và xác minh sự kiện có tới backend.
3. Chuẩn hóa input/output, đặc biệt là path cloud, tên catalog, database và table.
4. Ghép `START`, `COMPLETE`, `FAIL`/`ABORT` theo run; không suy diễn đầu ra thành công từ một event bắt đầu.
5. Đối chiếu với log Spark và metadata của bảng đích khi cần kiểm chứng một ca mất lineage.

Với **Structured Streaming**, một ứng dụng có thể có nhiều micro-batch, checkpoint và restart. Cần giữ ổn định danh tính pipeline, nhưng phân biệt từng run/epoch hoặc batch khi integration cung cấp. Nếu mỗi micro-batch gửi một quan hệ giống nhau, đồ thị dataset nên khử trùng lặp cạnh; lịch sử sự kiện vẫn phải lưu để tra cứu thời điểm và độ trễ. Việc xử lý chính xác giao dịch và output sau retry phải dựa trên bằng chứng thực thi của sink, không dựa vào số lần sự kiện được phát.

### 5.2. Trường hợp không quan sát được đầy đủ

Một listener có thể thấy việc đọc/ghi bảng catalog nhưng không nhận ra việc ghi qua JDBC custom, UDF gọi dịch vụ ngoài hoặc đường dẫn được tạo động. Spark logical plan cũng không nhất thiết cho phép suy ra mọi chuyển đổi ở mức cột một cách chắc chắn. Khi thiếu thông tin, gắn trạng thái `partial/unknown`, giữ log tham chiếu và ghi rõ nguồn bằng chứng; không bù vào bằng các cạnh phỏng đoán có vẻ hợp lý.

## 6. Kiến trúc thu thập và hợp nhất

```mermaid
flowchart TB
    Q["Query history / compiled SQL"] --> P["SQL parser + scope resolver"]
    D["dbt manifest + run_results"] --> A["dbt artifact extractor"]
    S["Spark / OpenLineage events"] --> E["Run event collector"]
    P --> N["Chuẩn hóa định danh & bằng chứng"]
    A --> N
    E --> N
    N --> R["Khử trùng lặp & đối chiếu"]
    R --> G["Lineage graph + event history"]
    G --> I["Impact analysis / DataOps / catalog"]
```

Các thành phần nên có trách nhiệm rõ ràng:

**Ingestion:** nhận log/artifact/event; lưu dấu mốc hoặc offset để đọc tiếp; bảo vệ thông tin nhạy cảm trong SQL; hỗ trợ retry.

**Parsing/extraction:** trích dataset, job/run, dependency và cột khi có; ghi cả lỗi phân tích, dialect, phiên bản parser và độ bao phủ.

**Normalization:** chuyển tên logic và tên vật lý về định danh thống nhất. Ví dụ, `model.shop.fct_order_revenue` là một node dbt, còn `warehouse://production + analytics.fct_order_revenue` là dataset vật lý mà node đó tạo; lưu quan hệ ánh xạ giữa hai đối tượng.

**Reconciliation:** giữ các bằng chứng khác nhau cho cùng một cạnh, phát hiện mâu thuẫn, chọn cách hiển thị theo tiêu chí (đã quan sát gần đây, khai báo trong phiên bản hiện tại, hoặc chỉ suy luận).

**Storage/serving:** truy vấn upstream/downstream, xem trạng thái run và nguồn chứng cứ, tính tác động khi đổi schema, kết nối catalog hoặc hệ thống cảnh báo chất lượng.

### 6.1. Thiết kế bản ghi cạnh

Một bản ghi minh họa có thể có dạng:

```json
{
  "upstream": "warehouse://production/analytics.stg_orders",
  "downstream": "warehouse://production/analytics.fct_order_revenue",
  "granularity": "dataset",
  "relation": "DATA_FLOW",
  "evidence": [
    {
      "type": "DBT_MANIFEST",
      "ref": "model.shop.fct_order_revenue",
      "state": "DECLARED"
    },
    {
      "type": "QUERY_LOG",
      "ref": "query-4812",
      "state": "EXECUTION_SUCCEEDED"
    }
  ]
}
```

Định dạng URI trên là **quy ước nội bộ minh họa**, không phải một URI chuẩn bắt buộc của OpenLineage. Nếu dùng OpenLineage, cần ánh xạ nhất quán sang cặp `namespace/name`. Bản ghi production thường thêm thời gian quan sát, env, catalog, job/run, phiên bản, mức confidence, loại phụ thuộc cột và liên kết đến log/artifact gốc.

**Cạnh và bằng chứng không nên có cùng khóa duy nhất.** Cạnh mức dataset có thể được định danh bởi cặp nguồn–đích, môi trường và kiểu quan hệ; nhiều sự kiện dbt/SQL/Spark cùng chứng minh cạnh đó. Mỗi sự kiện riêng cần khóa chống trùng, ví dụ `source_system + source_event_id`, hoặc `job_namespace + job_name + run_id + event_type + event_time` khi không có ID riêng. Thiết kế phải chịu được retry và event đến không đúng thứ tự.

### 6.2. Nguyên tắc khi các nguồn không khớp nhau

| Tình huống | Cách xử lý |
| --- | --- |
| dbt khai báo dependency nhưng chưa chạy | Hiển thị là dependency khai báo; không gắn nhãn đã quan sát |
| SQL log xác nhận đọc thêm bảng không thấy trong manifest | Giữ cạnh SQL có bằng chứng; kiểm tra macro, view, SQL động hoặc version manifest |
| dbt `ephemeral` nằm giữa hai model vật lý | Giữ bước biến đổi logic; không tạo bảng vật lý ảo |
| Spark phát sự kiện `START` rồi `FAIL` | Lưu dấu vết chạy thất bại; không kết luận output đã được cập nhật thành công |
| Hai nguồn dùng tên bảng khác nhau cho cùng một đối tượng | Ánh xạ qua catalog, env, schema/alias và metadata; không chỉ ghép theo phần tên cuối |
| Parser không giải được một phần SQL | Đánh dấu lineage không đầy đủ; không âm thầm bỏ lỗi hoặc tự đoán |

Với lineage mức cột, nên lưu dạng biến đổi như `DIRECT`, `CAST`, `AGGREGATE`, `JOIN_PREDICATE` hoặc `FILTER_PREDICATE` nếu nguồn bằng chứng đủ để phân loại. Việc một cột xuất hiện trong `WHERE` hoặc `JOIN ON` không đồng nghĩa nó trực tiếp tạo giá trị cột output, nhưng vẫn có thể ảnh hưởng số lượng và tập dòng.

## 7. Thực hành: xây đồ thị từ ba nguồn

Mục tiêu của bài thực hành là tạo và đối chiếu **năm cạnh mức dataset** trong pipeline ở mục 1. Đây là tình huống minh họa: người học tự thay schema, tên dự án, công cụ và đường lưu artifact theo môi trường đang có.

### Bước 1 — Xác định nguồn và đích dbt

Dự án có hai model staging và một model fact:

```sql
-- models/staging/stg_orders.sql
SELECT order_id, customer_id, created_at, amount
FROM {{ source('shop', 'orders') }}
```

```sql
-- models/staging/stg_customers.sql
SELECT customer_id, segment
FROM {{ source('shop', 'customers') }}
```

```sql
-- models/marts/fct_order_revenue.sql
SELECT
    o.order_id,
    CAST(o.created_at AS DATE) AS order_date,
    o.amount,
    c.segment
FROM {{ ref('stg_orders') }} AS o
LEFT JOIN {{ ref('stg_customers') }} AS c
    ON o.customer_id = c.customer_id
```

Giả định cấu hình dbt ánh xạ hai `source()` về `raw.orders`, `raw.customers`; các model `stg_*` và `fct_*` được materialize thành bảng trong schema `analytics`. Đây là **giả định cần kiểm tra trong manifest của dự án thật**. Các ví dụ SQL trên mô tả cùng một phép biến đổi như mục 3; không cần chạy thêm lệnh `INSERT` minh họa ở mục 3 sau khi đã chạy model dbt, vì làm vậy có thể ghi dữ liệu trùng.

Khi làm trên môi trường dbt đã cấu hình, có thể tạo artifact bằng các lệnh:

```bash
dbt parse
dbt build --select +fct_order_revenue
```

Lưu `target/manifest.json` và `target/run_results.json` kèm mã phiên bản dự án và môi trường. Trích dependency từ `manifest.json`, rồi tra kết quả thực thi tương ứng trong `run_results.json`. Việc `dbt build` chạy được hay không còn tùy kết nối, quyền ghi và dữ liệu nguồn ở môi trường thực hành.

### Bước 2 — Đối chiếu với SQL đã biên dịch

Tìm compiled SQL của `fct_order_revenue` (trong artifact hoặc thư mục compile, tùy phiên bản dbt). Phân tích relation thực mà `ref()` đã được thay thế, rồi so với các cạnh dbt đã khai báo. Nếu engine ghi query history, tìm query ID và trạng thái chạy tương ứng; gắn query ID này làm bằng chứng mới cho cạnh đã có, thay vì nhân đôi quan hệ.

Khi kiểm tra mức cột, kỳ vọng `stg_orders.amount → fct_order_revenue.amount` và `stg_customers.segment → fct_order_revenue.segment`. Điều kiện join được ghi riêng nếu bộ phân tích hỗ trợ loại phụ thuộc này.

### Bước 3 — Chạy hoặc quan sát job Spark

Dùng job Spark ở mục 5 để tạo `gold.daily_revenue`. Bật cơ chế thu thập sự kiện phù hợp với Spark deployment, thu một run hoàn tất thành công và kiểm tra xem cặp input/output có được nhận diện chính xác. Nếu connector không hỗ trợ sink, đánh dấu ca thiếu coverage rồi bổ sung nguồn chứng cứ khác; không giả mạo event.

### Bước 4 — Hợp nhất và đối chiếu năm cạnh

Kết quả **mong đợi theo thiết kế bài thực hành**, với điều kiện các bước xây dựng/ghi thực sự thành công:

| Upstream | Downstream | Bằng chứng ưu tiên kiểm tra |
| --- | --- | --- |
| `raw.orders` | `analytics.stg_orders` | dbt `source()`/manifest, compiled SQL hoặc query log |
| `raw.customers` | `analytics.stg_customers` | dbt `source()`/manifest, compiled SQL hoặc query log |
| `analytics.stg_orders` | `analytics.fct_order_revenue` | dbt `ref()`/manifest + SQL |
| `analytics.stg_customers` | `analytics.fct_order_revenue` | dbt `ref()`/manifest + SQL |
| `analytics.fct_order_revenue` | `gold.daily_revenue` | Sự kiện Spark job thành công |

Thử truy vấn **upstream của `gold.daily_revenue`**: kỳ vọng đi qua `fct_order_revenue`, hai bảng staging rồi về hai bảng `raw`. Thử truy vấn **downstream của `raw.orders`**: kỳ vọng tới `stg_orders`, `fct_order_revenue` và `daily_revenue`. Cạnh được thấy ở cả manifest và query history phải xuất hiện **một lần trong đồ thị**, nhưng mở chi tiết vẫn phải thấy đủ hai nguồn bằng chứng.

### Bước 5 — Tự thử tình huống thay đổi

Giả sử kiểu dữ liệu `raw.orders.amount` được thay đổi. Dựa trên graph, hãy xác định các đối tượng cần kiểm tra: model staging, model fact và Spark aggregate. Sau đó xem lineage cột để phân biệt tác động lên phép tính `revenue` với các cột không liên quan. Đây là ứng dụng trực tiếp của lineage trong quản trị thay đổi schema và điều tra kết quả chất lượng dữ liệu.

## 8. Kiểm thử độ tin cậy của lineage

Không chỉ kiểm tra collector có chạy. Cần kiểm tra **lineage có đúng và đủ trong phạm vi đã công bố hay không**.

| Kiểm thử | Kết quả cần đạt |
| --- | --- |
| Một CTE đọc `raw.orders` | Không tạo dataset vật lý có tên CTE |
| Một truy vấn `SELECT` không có output | Không bịa bảng đích |
| Model dbt `ephemeral` | Không xuất hiện như bảng vật lý độc lập |
| Một cạnh được dbt và SQL cùng xác nhận | Một cạnh hợp nhất với hai evidence |
| Một Spark run thất bại | Run có trạng thái lỗi; không hiển thị là ghi output thành công |
| Sự kiện Spark gửi lại do retry | Không tăng số cạnh dataset |
| Model không nằm trong `run_results.json` | Đánh dấu chưa có kết quả ở lần chạy này, không tự gắn lỗi |
| Hai env có cùng schema/table name | Không trộn lineage giữa dev và production |
| SQL parser không hiểu dialect | Trả về partial/error có thể kiểm tra |

Trong giám sát DataOps, nên quan sát số event nhận được, độ trễ ingestion, tỷ lệ parser thành công, tỷ lệ dataset chưa được ánh xạ, số cạnh thiếu evidence và tỷ lệ job có input/output được ghi nhận. So sánh những chỉ số này qua các lần triển khai sẽ cho biết chất lượng lineage có suy giảm sau khi nâng cấp dbt/Spark/connector hay không.

## 9. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / khắc phục |
| --- | --- | --- |
| dbt DAG đúng nhưng thiếu lineage ở bảng vật lý | Sai ánh xạ database/schema/alias hoặc model `ephemeral` | Đối chiếu `relation_name`, materialization và compiled SQL |
| Có nhiều cạnh trùng | Collector nhập cả artifact và query log mà không hợp nhất | Chuẩn hóa ID; tách khóa cạnh khỏi khóa evidence |
| Thiếu bảng nguồn sau khi parse SQL | CTE, view, macro, quoted identifier hoặc dialect không đúng | Dùng parser theo dialect, scope resolver và analyzed plan nếu có |
| Spark không phát output | Sink/format chưa được agent hỗ trợ, listener cấu hình sai hoặc job chưa tới action | Kiểm tra version, log tích hợp, sự kiện và thao tác write |
| Hiển thị output dù job lỗi | Dùng event `START` như chứng cứ thành công | Xem trạng thái run cuối và xác minh write/commit |
| Hai graph ở dev/prod dính nhau | Định danh dataset thiếu namespace/môi trường | Bổ sung môi trường và catalog vào khóa nhận diện |
| Lineage cột thiếu sau dbt parse | Manifest chỉ có dependency; compiled SQL chưa sẵn | Compile/run để lấy SQL, dùng parser phù hợp và ghi nhận giới hạn |
| Streaming tạo quá nhiều cạnh | Mỗi micro-batch được lưu như cạnh mới | Giữ lịch sử run/batch, khử trùng lặp ở lớp graph |

## 10. Những giới hạn cần công bố với người dùng đồ thị

- **Lineage không phải kiểm chứng chất lượng dữ liệu.** Một cạnh đúng không đảm bảo dữ liệu sạch, đầy đủ hoặc phép tính đúng nghiệp vụ.
- **Lineage khai báo và runtime có độ mạnh khác nhau.** Một `ref()` cho thấy phụ thuộc thiết kế; event hoặc query log cho thấy điều được quan sát ở một thời điểm. Cả hai đều có giới hạn.
- **Lineage ở mức cột không phải luôn là dòng chảy giá trị thuần túy.** Filter, join, aggregate, window function và UDF có thể tạo ra phụ thuộc gián tiếp hoặc khó xác định.
- **Không thể đòi hỏi coverage 100% bằng một connector.** SQL động, thủ tục lưu trữ, ứng dụng ngoài, file side effect và custom sink có thể đòi hỏi collector bổ sung hoặc khai báo thủ công có gắn nhãn.
- **Phiên bản và thời điểm rất quan trọng.** Graph hiện hành và graph đúng tại một lần chạy trong quá khứ có thể khác nhau; cần biết artifact/commit, run, environment và thời điểm quan sát.

## Kết luận

Thu thập lineage đáng tin bắt đầu bằng việc ghi rõ **định danh dữ liệu, nguồn bằng chứng và bối cảnh thực thi**. Phân tích SQL giúp hiểu quan hệ bảng/cột; artifact dbt cho biết DAG khai báo và ánh xạ model; sự kiện Spark bổ sung thông tin job/run và việc đọc/ghi được quan sát. Sau khi chuẩn hóa, hợp nhất và giữ nguồn gốc của từng bằng chứng, đồ thị lineage mới có thể hỗ trợ phân tích tác động, kiểm toán, xử lý sự cố và vận hành lakehouse một cách có căn cứ.
