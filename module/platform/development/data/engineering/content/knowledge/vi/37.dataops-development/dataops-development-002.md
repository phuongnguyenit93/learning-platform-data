# Tổ chức repository, package và ranh giới trách nhiệm

Một hệ thống dữ liệu thường bắt đầu từ vài script SQL và Python trong cùng một repository. Khi số lượng nguồn tăng lên, các nhóm xây dựng ingestion, biến đổi Spark, mô hình dbt, lịch điều phối và giám sát cùng thay đổi mã nguồn, rất dễ xảy ra tình trạng một sửa đổi nhỏ khiến nhiều pipeline phải triển khai lại, không rõ ai duyệt thay đổi schema hoặc ai chịu trách nhiệm khi báo cáo sai. **Tổ chức repository, package và ranh giới trách nhiệm** là cách biến hệ thống dữ liệu thành những thành phần có chủ sở hữu, giao diện và quy trình thay đổi rõ ràng.

Bài học thuộc chương **Phát triển theo DataOps** của module **DATA_ENGINEERING**. Các nguyên tắc áp dụng cho kho dữ liệu, kiến trúc lakehouse, thu thập và biến đổi dữ liệu batch/streaming, điều phối tác vụ, kiểm soát chất lượng, theo dõi lineage và vận hành với dbt, Spark cùng các công cụ DataOps. Ví dụ bên dưới dùng một hệ thống đơn hàng giả định; đường dẫn và tên nhóm là minh họa, không phải cấu trúc bắt buộc cho mọi tổ chức.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **repository**, **module/package**, **pipeline/workload**, **data product** và **data contract**.
2. Lựa chọn monorepo, multirepo hoặc mô hình kết hợp theo quyền sở hữu, tốc độ phát hành, phụ thuộc và phạm vi kiểm thử.
3. Thiết kế cấu trúc mã nguồn cho ingestion, Spark, dbt, orchestration, contract, kiểm thử và hạ tầng mà không để các lớp phụ thuộc vòng.
4. Xác định trách nhiệm của domain producer, Data Platform, Analytics, Security và consumer bằng ma trận có người chịu trách nhiệm cuối cùng.
5. Thiết kế quy tắc phiên bản, dependency, CI/CD, môi trường và quản trị thay đổi để các package có thể tái sử dụng an toàn.
6. Phân tích một tình huống nhiều nhóm cùng dùng package hoặc dataset, đề xuất ranh giới và kế hoạch xử lý breaking change.

## 2. Năm khái niệm không nên đánh đồng

| Khái niệm | Định nghĩa | Ví dụ | Điều không tự động được bảo đảm |
|---|---|---|---|
| **Repository (repo)** | Không gian quản lý lịch sử, review, nhánh, quy tắc merge và mã nguồn | `data-platform` hoặc `orders-data` | Một repo không có nghĩa chỉ có một sản phẩm hay một lần phát hành. |
| **Module/package** | Đơn vị mã có giao diện, dependency, phiên bản và cơ chế phân phối | Python package `orders_transform`; bộ macro dbt | Package không tự sở hữu dữ liệu do nó xử lý. |
| **Workload/pipeline** | Đơn vị thực thi trong một môi trường, có lịch, cấu hình, quyền và giám sát | Job Spark chuẩn hóa đơn hàng hằng giờ | Một pipeline có thể dùng nhiều package và tạo nhiều dataset. |
| **Data product/dataset** | Tài sản dữ liệu được cung cấp cho consumer với ý nghĩa, owner và cam kết rõ | `gold.fct_orders` cùng mô tả, SLO và kiểm thử | Đặt dữ liệu vào Gold không tự biến nó thành sản phẩm đáng tin. |
| **Data contract** | Giao diện producer–consumer về cấu trúc, ngữ nghĩa, chất lượng và vận hành | Sự kiện `orders.completed` v2, trường và quy tắc | Contract không tự được thực thi nếu thiếu kiểm thử/policy. |

**Đơn vị quản lý mã không nhất thiết là đơn vị chịu trách nhiệm dữ liệu.** Chẳng hạn Data Platform có thể duy trì connector ingestion dùng chung, còn nhóm Orders vẫn sở hữu định nghĩa và chất lượng của trường `order_status`. Muốn làm rõ quyền quyết định phải gắn ownership vào cả **mã**, **contract**, **dataset** và **workload**.

## 3. Xác định ranh giới trước khi chọn cấu trúc thư mục

Một cấu trúc DataOps tốt bắt đầu từ **nhiệm vụ nghiệp vụ** và **giao diện giữa các nhóm**:

- **Ranh giới domain:** nhóm Orders hiểu đơn hàng; nhóm Payments hiểu thanh toán; nhóm Analytics hiểu báo cáo và chỉ tiêu. Mỗi nhóm chịu trách nhiệm về ngữ nghĩa phần mình sở hữu.
- **Ranh giới nền tảng:** Data Platform cung cấp runtime, mẫu dự án, image, thư viện chung, secrets integration, CI, observability và catalog; hạn chế đưa quy tắc đơn hàng cụ thể vào nền tảng chung.
- **Ranh giới dữ liệu:** raw/Bronze giữ dữ liệu nguồn, Silver chuẩn hóa, Gold phục vụ phân tích. Cấp lớp lưu trữ là *một thuộc tính kiến trúc*, không tự quyết định nhóm nào sở hữu quy tắc nghiệp vụ.
- **Ranh giới hợp đồng:** nơi producer phát hành schema/contract, consumer chấp nhận phiên bản và kiểm thử giao diện. Không để consumer đọc trực tiếp bảng tạm hoặc cấu trúc riêng của producer mà không có cam kết.
- **Ranh giới triển khai:** những thành phần phải được xây dựng, kiểm thử hoặc phát hành cùng nhau có thể ở một đơn vị deploy; những thành phần cần nâng cấp độc lập nên có artifact và version riêng.
- **Ranh giới bảo mật:** secrets, dữ liệu cá nhân và quyền production không nên lan sang package, notebook hoặc workflow chỉ vì cùng repo.

Ví dụ về luồng quyền sở hữu:

```mermaid
flowchart LR
    O["Orders domain<br/>Ý nghĩa sự kiện & contract"] --> E["orders.completed<br/>Contract được công bố"]
    E --> I["Ingestion do Platform vận hành"]
    I --> B["Bronze / Raw"]
    B --> S["Silver / Chuẩn hóa<br/>Orders sở hữu quy tắc"]
    S --> G["Gold / Chỉ số Orders<br/>Analytics + Orders thống nhất"]
    G --> C["BI & Consumer"]
    P["Data Platform<br/>CI, runtime, observability"] -. "cung cấp năng lực dùng chung" .-> I
    P -. "cung cấp năng lực dùng chung" .-> S
    P -. "cung cấp năng lực dùng chung" .-> G
    D["Catalog / Lineage / Data quality"] -. "owner, contract, trạng thái" .-> E
    D -. "owner, contract, trạng thái" .-> G
```

Sơ đồ chỉ là **một cách phân công**, không phải mọi doanh nghiệp đều tổ chức nhóm tương tự. Khi phân tích, câu hỏi chính là: *Ai có quyền thay đổi định nghĩa? Ai duyệt giao diện? Ai vận hành khi lỗi? Ai nhận ảnh hưởng downstream?*

## 4. Monorepo, multirepo và mô hình kết hợp

Không có lựa chọn nào tốt cho tất cả tổ chức. Một repo có thể chứa nhiều package độc lập; ngược lại một sản phẩm dữ liệu có thể phụ thuộc artifact thuộc nhiều repo.

| Tiêu chí | **Monorepo** | **Multirepo** | **Kết hợp (hybrid)** |
|---|---|---|---|
| Cách tổ chức | Nhiều thành phần trong cùng repo | Domain/team/package có repo riêng | Repo nền tảng dùng chung và repo theo domain/data product |
| Thay đổi xuyên thành phần | Dễ review một commit hoặc PR tác động nhiều phần | Cần phối hợp version/release giữa repo | Giữ thay đổi gắn chặt trong một repo; qua ranh giới dùng version |
| Quyền sở hữu | Dùng CODEOWNERS, path rules và review có phạm vi | Quyền repo riêng khá rõ | Kết hợp hai lớp |
| CI/CD | Cần lọc theo path và dependency graph để tránh chạy toàn bộ | Pipeline của repo độc lập | Pipeline theo repo và contract tests xuyên repo |
| Phụ thuộc | Có nguy cơ import trực tiếp mã chưa được phát hành | Bắt buộc qua package/artifact/API được phiên bản hóa | Cần quy ước dependency rõ ràng |
| Trường hợp phù hợp | Nhóm nhỏ, thay đổi liên quan thường xuyên, tooling tốt | Domain tự chủ, nhịp phát hành khác nhau, ranh giới quản trị rõ | Nhiều domain cùng chia sẻ nền tảng và chuẩn chung |

**Quy tắc lựa chọn thực tế:**

1. Liệt kê các *đơn vị triển khai* và nhóm chịu trách nhiệm, không bắt đầu bằng việc tạo repo theo từng công cụ.
2. Xem tần suất thay đổi cùng nhau. Nếu ingestion, contract và transform một domain luôn cần cập nhật trong cùng PR, chúng có lý do ở gần nhau.
3. Xác định phần nào cần phát hành riêng: Python library dùng chung, container runtime Spark, dbt package, project dbt và DAG điều phối có vòng đời khác nhau.
4. Tính khả năng review và vận hành: repo quá lớn nhưng CI luôn chạy toàn bộ sẽ chậm; repo quá nhỏ khiến một thay đổi đơn giản đòi hỏi hàng loạt PR và phát hành thủ công.
5. Ghi rõ **nguyên tắc tách repo** và **cách chia sẻ artifact** để tránh phụ thuộc vào cấu trúc filesystem của máy phát triển.

Ví dụ: nhóm có ba domain (Orders, Payments, Marketing) và một Data Platform có thể chọn **repo theo domain** cho contract, ingestion và transform; **repo nền tảng** cho shared templates/CI; **repo phân tích** cho các mô hình Gold dùng nhiều domain. Cách này chỉ hợp lý nếu quy trình kiểm thử contract và phiên bản đã được thiết kế.

## 5. Cấu trúc repository tham khảo

Một **monorepo theo domain** giả định có thể tổ chức như sau:

```text
data-workspace/
├── domains/
│   ├── orders/
│   │   ├── contracts/
│   │   │   ├── orders-completed-v1.json
│   │   │   └── CHANGELOG.md
│   │   ├── ingestion/
│   │   │   ├── src/
│   │   │   └── tests/
│   │   ├── transforms/
│   │   │   ├── pyproject.toml
│   │   │   ├── src/orders_transform/
│   │   │   │   ├── __init__.py
│   │   │   │   └── normalize.py
│   │   │   └── tests/
│   │   ├── dbt/
│   │   │   ├── dbt_project.yml
│   │   │   ├── models/
│   │   │   ├── macros/
│   │   │   └── tests/
│   │   ├── orchestration/
│   │   │   └── orders_daily.py
│   │   └── README.md
│   └── payments/
│       └── ...
├── platform/
│   ├── spark-runtime/
│   ├── shared-libraries/
│   ├── cicd-templates/
│   └── observability/
├── infrastructure/
│   ├── modules/
│   └── environments/
├── docs/
│   └── architecture/
├── .github/
│   ├── workflows/
│   └── CODEOWNERS
└── README.md
```

**Ý nghĩa của ranh giới trong cấu trúc này:**

- `contracts/` lưu phiên bản giao diện và lịch sử thay đổi; không thay schema hiện hành mà không lưu được tác động/kiểm thử tương thích.
- `ingestion/` tập trung tiếp nhận, xác thực đầu vào, ghi metadata nguồn và raw; không chứa KPI doanh thu của BI.
- `transforms/` tạo package có API rõ ràng cho các phép biến đổi Spark/Python và bài test tương ứng.
- `dbt/` quản lý DAG mô hình dữ liệu dạng SQL, kiểm thử, mô tả và quan hệ `source/ref`; phân tách mô hình staging, intermediate và marts theo mục đích.
- `orchestration/` định nghĩa thứ tự, tham số, retry, SLA/SLO và quan sát job; không nhét toàn bộ logic chuyển đổi vào DAG.
- `platform/` chứa năng lực dùng chung ít phụ thuộc nghiệp vụ; cần review riêng khi thay đổi ảnh hưởng nhiều domain.
- `infrastructure/` mô tả tài nguyên triển khai, policy và môi trường; secrets thật và dữ liệu thật không lưu trong repo.

Trong multirepo, các thư mục trên có thể được tách thành repo, nhưng **giao diện và trách nhiệm** vẫn giữ nguyên. Đường dẫn `contracts/orders-completed-v1.json` là tên minh họa cho bản hợp đồng; định dạng thực tế có thể là Avro, Protobuf, JSON Schema, YAML hoặc hợp đồng bảng tùy hệ thống.

### 5.1. Tổ chức theo khả năng thay đổi độc lập

Đừng tách mọi script thành một repo chỉ để “trông có tính mô-đun”. Cũng đừng để một package dùng chung import ngược mã nguồn từ các domain. Cấu trúc tốt có ba thuộc tính:

1. **Cohesion:** các phần của một package giải quyết cùng một vấn đề và có lý do thay đổi tương tự.
2. **Low coupling:** giao tiếp qua API, data contract và artifact có version; không đọc trực tiếp file nội bộ của repo khác.
3. **Clear ownership:** mỗi thành phần có owner kỹ thuật và đầu mối nghiệp vụ; thay đổi ảnh hưởng consumer phải qua review thích hợp.

Ví dụ “đổi cách parse timestamp UTC” có thể là sửa thư viện chung. “Doanh thu hoàn tiền được tính thế nào” là quy tắc của domain Payments/Finance, không nên bị đẩy vào tiện ích chung vì hai trường hợp đều dùng kiểu `Decimal`.

## 6. Package Python/Spark: tái sử dụng có giới hạn

Tách **logic biến đổi**, **tương tác hạ tầng** và **cấu hình runtime** giúp test được các quy tắc dữ liệu mà không cần chạy cả pipeline production.

Một ví dụ khai báo Python package tối giản cho `domains/orders/transforms/pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=69", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "orders-transform"
version = "0.2.0"
description = "Quy tắc chuẩn hóa dữ liệu đơn hàng"
requires-python = ">=3.10"
dependencies = []

[tool.setuptools.packages.find]
where = ["src"]
```

`dependencies = []` ở đây chỉ minh họa package chứa logic không yêu cầu cài phụ thuộc tại bước build; khi chạy Spark, dependency như PySpark, Java và adapter storage phải được quản lý trong **runtime đã kiểm soát phiên bản**. Không lấy một file cấu hình ví dụ làm bằng chứng ứng dụng chạy được trên mọi cluster.

Ví dụ API biến đổi sử dụng DataFrame:

```python
# src/orders_transform/normalize.py
from pyspark.sql import DataFrame, functions as F


def normalize_orders(raw: DataFrame) -> DataFrame:
    """Chuẩn hóa trường; kiểm thử dữ liệu lỗi ở bước kiểm soát chất lượng."""
    return raw.select(
        F.col("order_id").cast("string").alias("order_id"),
        F.col("amount").cast("decimal(18,2)").alias("amount"),
        F.col("currency").cast("string").alias("currency"),
        F.col("event_time").cast("timestamp").alias("event_time"),
    )
```

Hàm minh họa này **chưa đủ là pipeline production**: phép ép kiểu không hợp lệ có thể tạo `NULL` hoặc lỗi tùy cấu hình Spark; cần kiểm tra schema đầu vào, timezone, chính sách parse và cách ly dòng lỗi. Nên để điều kiện dữ liệu như `order_id IS NOT NULL`, `amount >= 0`, tính duy nhất theo khóa nghiệp vụ trong test/quality gate rõ ràng.

**Ranh giới package nên hướng tới:**

- API công khai có hợp đồng đầu vào/đầu ra và tên hàm được duy trì; các helper riêng nằm sau API.
- Quy tắc chung (parse cấu hình, kết nối telemetry, chuẩn hóa timestamp) chỉ được đưa vào thư viện shared khi đã có nhu cầu lặp lại và không bị khóa bởi một domain.
- Package biến đổi nên nhận DataFrame hoặc cấu hình rõ ràng, thay vì tự đọc secrets, truy cập kho dữ liệu và ghi output trong cùng một hàm khó test.
- Artifact cần được build, kiểm tra và định danh bằng version/hash. Với PySpark có thể **cài wheel trong image/môi trường của driver và executor**, hoặc phân phối module Python theo phương thức được Spark hỗ trợ; đừng mặc định mọi bản Spark đều cài wheel trực tiếp qua `--py-files`.
- Với Spark Scala/Java, package có thể là JAR được build/publish và cung cấp qua `--jars` hoặc cơ chế của nền tảng. Quản lý dependency cùng runtime để tránh xung đột phiên bản.

Một ví dụ kiểm thử logic đơn giản bằng `pytest` có thể dùng fixture DataFrame do SparkSession test tạo:

```python
# tests/test_normalize.py
from orders_transform.normalize import normalize_orders


def test_normalize_preserves_order_id(spark):
    raw = spark.createDataFrame(
        [("O-001", "19.50", "USD", "2026-12-15 10:00:00")],
        ["order_id", "amount", "currency", "event_time"],
    )
    result = normalize_orders(raw)
    assert result.select("order_id").first()[0] == "O-001"
    assert result.schema["amount"].dataType.simpleString() == "decimal(18,2)"
```

Fixture `spark` phải được cung cấp bởi bộ test của dự án; ví dụ này cố ý kiểm tra hai tính chất cụ thể, chưa thay thế kiểm thử schema, dữ liệu biên, null, unit/currency và idempotency. Các kiểm tra dữ liệu thật ở quy mô lớn nên chạy trong môi trường integration phù hợp.

## 7. Project dbt và package macro: phân biệt lớp phục vụ

**Project dbt** thường là đơn vị chạy `dbt build` với profile, models, sources, tests và target. **Package dbt** cho phép chia sẻ macro hoặc các mô hình được thiết kế để tái sử dụng theo giao diện có phiên bản. Không nên giả định mọi mô hình SQL trong một project đều là API công khai cho project khác.

Cấu trúc project minh họa:

```text
dbt/
├── dbt_project.yml
├── models/
│   ├── sources.yml
│   ├── staging/orders/stg_orders.sql
│   ├── intermediate/orders/int_order_lines.sql
│   ├── marts/orders/fct_orders.sql
│   └── marts/orders/schema.yml
├── macros/
│   └── safe_divide.sql
├── tests/
└── packages.yml
```

Các lớp này có ý nghĩa khác nhau:

- **Sources:** khai báo bảng từ upstream và độ mới được cam kết; là điểm tích hợp với nguồn.
- **Staging:** chuẩn hóa kiểu, tên, mã trạng thái theo contract upstream; hạn chế chèn logic KPI dùng riêng cho một dashboard.
- **Intermediate:** ghép và biến đổi phục vụ một nhóm mô hình, có thể không là giao diện ổn định cho consumer ngoài domain.
- **Marts:** dữ liệu phục vụ mục đích đã công bố, có mô tả grain, khóa, chất lượng, owner và quyền đọc.
- **Macros/package:** logic có thể dùng chung; cần version và kiểm thử vì thay đổi ảnh hưởng nhiều project.

Ví dụ mô hình staging:

```sql
-- models/staging/orders/stg_orders.sql
select
    cast(order_id as varchar) as order_id,
    cast(amount as decimal(18, 2)) as amount,
    currency,
    event_time
from {{ source('orders_raw', 'orders') }}
```

Cú pháp ép kiểu và tên kiểu SQL phải được điều chỉnh theo adapter/warehouse thực tế; đây là ví dụ mô tả giao diện dữ liệu, không phải mã SQL bảo đảm chạy giống nhau trên mọi engine.

Ví dụ khai báo source và test trên **một bản ghi cho mỗi đơn hàng**, giả định được xác nhận trong contract:

```yaml
version: 2

sources:
  - name: orders_raw
    tables:
      - name: orders

models:
  - name: stg_orders
    description: "Một hàng cho một đơn hàng; amount tính theo currency."
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: currency
        data_tests:
          - not_null
```

Nếu bảng nguồn là **event stream có nhiều sự kiện trên một đơn hàng**, test `unique` cho `order_id` tại staging sẽ sai. Khi đó phải xác định grain là `event_id` hoặc tạo mô hình trạng thái hiện hành bằng quy tắc dedup đã công bố rồi mới kiểm tra unique theo `order_id`.

Để chia sẻ package dbt giữa repo, quản lý dependency theo release đã được duyệt và kiểm thử trên phiên bản dbt/adapter sử dụng:

```yaml
# packages.yml - ví dụ dùng Git package nội bộ giả định
packages:
  - git: "https://git.example.org/data/dbt-shared-macros.git"
    revision: "v1.4.2"
```

Địa chỉ trên chỉ là **placeholder minh họa**, không trỏ tới hệ thống thật. Khi dùng thực tế, cần pin revision/commit theo chính sách tổ chức, kiểm tra license và nguồn artifact; khóa phiên bản của adapter/dbt cũng cần được kiểm soát trong môi trường chạy. CI nên chạy `dbt deps`, `dbt compile` và các kiểm thử có ý nghĩa; không chỉ xác nhận cú pháp SQL.

## 8. Orchestration giữ nhiệm vụ điều phối, không làm nơi chứa logic nghiệp vụ

Một DAG tốt nên mô tả **điều kiện bắt đầu, dependency, retry, timeout, lịch, cảnh báo, idempotency và metadata lần chạy**. Logic biến đổi được gọi thông qua job/package/CLI có version đã kiểm thử.

Ví dụ dạng mô tả luồng, độc lập với phiên bản công cụ:

```yaml
workflow: orders_daily
schedule: "06:00 Asia/Ho_Chi_Minh"
steps:
  - id: ingest_orders
    workload: orders-ingest
    artifact: orders-ingest@sha256:<digest>
  - id: normalize_silver
    depends_on: [ingest_orders]
    workload: spark-orders-normalize
    artifact: orders-transform:0.2.0
  - id: build_gold
    depends_on: [normalize_silver]
    workload: dbt-orders
    command: "dbt build --select +fct_orders"
  - id: publish_catalog_status
    depends_on: [build_gold]
    workload: data-quality-publisher
```

Đây là **pseudocode kiến trúc** (không phải YAML chạy trực tiếp trong Airflow/Dagster/Argo). Các trường `artifact`, `schedule` cần ánh xạ sang cú pháp và executor cụ thể; chuỗi `<digest>` là giá trị mẫu cần thay bằng digest thực khi build. Luồng production phải xử lý trường hợp partial failure, backfill, idempotency, dependency trên dữ liệu và điều kiện chỉ công bố Gold sau khi kiểm thử đạt.

### 8.1. Khác nhau giữa phụ thuộc build và phụ thuộc dữ liệu

| Loại phụ thuộc | Ví dụ | Cơ chế quản lý |
|---|---|---|
| **Build dependency** | Package `orders-transform` cần thư viện Python và phiên bản Spark phù hợp | Lockfile, artifact repository, image digest, kiểm thử tương thích |
| **Runtime dependency** | Job cần quyền tới object storage và service account theo môi trường | IaC, secrets manager, policy, runtime config |
| **Data dependency** | Gold chỉ được xây khi Silver của đúng kỳ đã sẵn sàng và đạt chất lượng | DAG, data interval/watermark, quality gate, source freshness |
| **Contract dependency** | Analytics cần `orders.completed` v2 với trường `currency` hợp lệ | Contract version, compatibility tests, owner review |
| **Operational dependency** | Dashboard cần data mart trước 08:00 | SLO, cảnh báo, runbook, incident ownership |

Một pipeline chạy thành công ở cấp process chưa chắc Gold đã đúng kỳ hoặc đủ dữ liệu. Điều phối phải gắn với **dữ liệu đầu vào, watermark và cam kết chất lượng**, không chỉ trạng thái exit code.

## 9. Phân định trách nhiệm bằng ownership và điểm bàn giao

Có thể lập ma trận trách nhiệm cho ví dụ Orders. “A” là **người chịu trách nhiệm cuối cùng về quyết định/kết quả**; “R” là **người trực tiếp thực hiện**. Mỗi hàng nên có **một A rõ ràng**, còn R có thể do một hoặc nhiều nhóm phối hợp.

| Hạng mục | A — Chịu trách nhiệm cuối cùng | R — Thực hiện | Bên cần tham vấn/được thông báo |
|---|---|---|---|
| Ý nghĩa trường, khóa và contract sự kiện `orders.completed` | Orders domain | Orders producer | Analytics, Data Platform, consumer |
| Connector ingestion, retry, quarantine và raw delivery | Data Platform | Ingestion/Data Engineering | Orders domain, Security |
| Quy tắc làm sạch và mô hình Silver của Orders | Orders data owner | Domain Data Engineering | Data Platform, downstream consumer |
| KPI/Gold dùng trong báo cáo tài chính | Finance/Analytics data owner theo KPI | Analytics Engineering | Orders, Finance, Data Platform |
| Runtime Spark, công cụ CI/CD, template và thư viện hạ tầng dùng chung | Data Platform | Platform Engineering | Các domain, Security |
| Chính sách IAM, phân loại, retention và xử lý dữ liệu nhạy cảm | Security/Governance owner được chỉ định | Security và các đội triển khai | Data owners, Platform |
| Ứng phó sự cố dataset Gold sai số liệu | Owner Gold được chỉ định | Analytics Engineering phối hợp upstream | Orders, Data Platform, consumer |

Ma trận chỉ minh họa; quyền duyệt thực tế phải được thống nhất theo mô hình tổ chức. Trách nhiệm “vận hành connector” khác với trách nhiệm “đúng ngữ nghĩa dữ liệu nguồn”. Khi xảy ra sự cố, một đầu mối điều phối có thể chịu trách nhiệm phục hồi end-to-end nhưng vẫn phải có owner kỹ thuật từng thành phần.

### 9.1. CODEOWNERS và review theo đường dẫn

Trong hệ thống quản lý mã nguồn hỗ trợ CODEOWNERS, có thể minh họa:

```text
# .github/CODEOWNERS (ví dụ)
/domains/orders/            @example-org/orders-data
/domains/payments/          @example-org/payments-data
/platform/                  @example-org/data-platform
/infrastructure/            @example-org/data-platform @example-org/security
```

Các nhóm `@example-org/...` là tên minh họa. File CODEOWNERS giúp gợi ý/yêu cầu reviewer khi kết hợp với quy tắc bảo vệ nhánh; **không tự kiểm soát IAM, quyền production hay dữ liệu đã phát hành**. Contract có thể cần review từ **producer owner và consumer bị ảnh hưởng** dù hai nhóm không sở hữu cùng đường dẫn.

### 9.2. Quy tắc bàn giao qua hợp đồng

Trước khi một domain cung cấp dataset/sự kiện cho nhóm khác, nên có:

1. **Định danh ổn định:** tên, môi trường, contract/schema version, phạm vi dữ liệu, grain và khóa.
2. **Ngữ nghĩa:** ý nghĩa cột, đơn vị, timezone, trạng thái enum, quy tắc cập nhật/xóa và late arrival.
3. **SLO/chất lượng:** tần suất, độ mới, giới hạn sai lệch, test critical và hành vi khi không đạt.
4. **Bảo mật:** classification, chính sách masking/row filter, retention, consumer được phép.
5. **Change policy:** backward/forward compatibility theo định dạng thực tế, thời gian thông báo, deprecation và rollback.
6. **Vận hành:** owner, kênh nhận sự cố, dashboard, runbook, lineage và lịch sử phát hành.

Consumer có quyền kỳ vọng **giao diện đã cam kết**, không nên dựa vào các bảng tạm, macro riêng hay path nội bộ không được hỗ trợ. Producer phải đo tác động downstream trước khi đổi hợp đồng; hai bên cần contract tests có thể chạy trong CI.

## 10. Phiên bản, phát hành và quản lý dependency

Mỗi loại thành phần có vòng đời riêng:

| Thành phần | Định danh phiên bản nên theo dõi | Kiểm tra trước phát hành |
|---|---|---|
| Python/Scala package | Phiên bản package, commit SHA, artifact hash | Unit test, integration test với runtime, dependency scan |
| Spark runtime/container | Image digest, runtime version, cấu hình cluster | Kiểm tra thư viện/adapter, quyền, kết nối, smoke test |
| dbt project/package | Git commit/tag, dbt/adapter version, package lock/dependency | Compile, source/model tests, semantic regression |
| Contract/schema | Version/hash schema, ngày hiệu lực, compatibility mode | So sánh và kiểm thử đọc dữ liệu cũ/mới, consumer impact |
| DAG/workflow | Phiên bản DAG, tham số, artifact được gọi | Dependency, retry, idempotency, lịch và dữ liệu đúng kỳ |
| Data product | Dataset release/snapshot hoặc thời điểm xuất bản, run ID | Quality gate, lineage, freshness, xác nhận owner |

Không nên thay nội dung của một artifact đã gắn tag phiên bản mà giữ nguyên tag đó. Nếu deploy `orders-transform:0.2.0` hôm nay và ngày mai lại build nội dung khác dưới cùng nhãn, khó tái hiện và đối soát kết quả. Nên lưu **digest/commit** cùng phiên bản ở metadata lần chạy, trong khi release mới dùng version mới.

### 10.1. CI theo phạm vi thay đổi, gate xuyên ranh giới khi cần

Một pipeline CI/CD có thể thiết kế:

1. Kiểm tra format, lint và static checks chỉ cho phần bị ảnh hưởng.
2. Unit test Python, SQL/model tests, kiểm thử logic Spark trên fixture nhỏ.
3. Build artifact có version/digest, chạy dependency và security scans phù hợp.
4. Test schema/data contract trên cặp producer–consumer, kể cả dữ liệu lịch sử còn được hỗ trợ.
5. Integration test trong môi trường không dùng credential production; kiểm tra quyền và data quality.
6. Promote **cùng artifact đã kiểm thử** qua staging tới production, thay đổi cấu hình môi trường qua hệ thống được kiểm soát.
7. Sau triển khai, giám sát SLI/SLO, test chất lượng, lineage và canary/shadow nếu hợp lý; rollback khi điều kiện thất bại.

Trong monorepo, CI nên dùng **path filter cộng dependency graph**. Sửa `domains/orders/dbt/models` có thể chỉ cần bộ kiểm tra Orders nếu không chạm shared contracts; đổi `platform/shared-libraries` cần kích hoạt test consumer hoặc integration matrix tương ứng, dù các thư mục domain không đổi.

### 10.2. Cấu hình môi trường và bí mật

Cấu hình nên tách:

- **Code/package không đổi theo môi trường:** transform, SQL logic, rule kiểm thử được version hóa.
- **Cấu hình môi trường:** endpoint, region, warehouse, topic/bucket, concurrency, retry, timeout, lịch, kích thước compute; được quản lý/kiểm duyệt.
- **Secrets và danh tính:** cấp qua secret manager/identity của runtime; không commit secret, token, khóa riêng hoặc file profile kết nối production vào repo.
- **Chính sách truy cập:** cấu hình IAM/RBAC/grant theo nguyên tắc đặc quyền tối thiểu; tách dev/test/prod và service account theo workload.

Mã nguồn có thể chứa **tên biến cấu hình** và cấu hình mẫu an toàn; không chứa giá trị bí mật thật. Cách tổ chức repo không thay cho phân vùng mạng, quyền dữ liệu và kiểm soát xuất dữ liệu.

## 11. Những thiết kế thường gây nợ kỹ thuật

| Dấu hiệu | Hệ quả | Điều chỉnh |
|---|---|---|
| Một thư mục `utils/` chứa cả xử lý ngày tháng và công thức doanh thu riêng của Orders | Không rõ owner, thay đổi thư viện chung tác động nhiều domain | Tách tiện ích thuần kỹ thuật khỏi logic domain; công bố API rõ |
| Mỗi DAG copy SQL/Python vào file điều phối | Khó unit test, khó version và tái sử dụng | DAG gọi artifact/job đã build, log version rõ |
| Consumer đọc trực tiếp bảng tạm của producer | Refactor nội bộ làm consumer lỗi | Xuất bản view/dataset có contract và chính sách deprecation |
| Hai repo import mã nguồn qua đường dẫn Git hoặc thư mục máy chạy | Không tái hiện được phiên bản, môi trường khác hoạt động khác | Publish package/version hoặc giao tiếp bằng API/contract |
| Dùng `latest` cho image, package hoặc schema production | Triển khai khác thời điểm cho kết quả không xác định | Pin immutable artifact và lưu hash trong run metadata |
| Một service account dùng cho toàn bộ pipeline | Mở rộng vùng ảnh hưởng khi lộ quyền, khó truy trách nhiệm | Identity riêng theo job/môi trường và grant tối thiểu |
| Chỉ test success của Spark job, không test dữ liệu đầu ra | Pipeline xanh nhưng Gold trùng/thiếu/sai KPI | Quality gate, semantic tests, đối soát nguồn–đích |
| Dùng submodule/package cho mọi file chia sẻ | Chi phí version và tích hợp vượt lợi ích | Chỉ tách khi có nhu cầu tái sử dụng, release và ownership độc lập |
| Không có owner cho shared macro | Sửa macro làm nhiều project sai mà không ai nhận cảnh báo | Owner, changelog, compatibility tests, danh sách consumer |

### 11.1. Khi một package chung gây sự cố

Giả sử `data-utils` phiên bản `1.5.0` thay đổi cách parse timestamp, làm job Spark của Orders dịch ngày giao dịch theo timezone local. Quy trình xử lý:

1. **Khoanh vùng:** truy vết artifact hash, package version, run ID, lineage và những consumer đã triển khai `1.5.0`.
2. **Chặn lan truyền:** ngưng promotion của version lỗi; nếu cần rollback về artifact đã kiểm thử trước đó.
3. **Xác minh dữ liệu:** phát hiện partition/nhóm đơn hàng bị ảnh hưởng, kiểm tra chất lượng và KPI; không chỉ xác nhận job chạy lại thành công.
4. **Khắc phục:** sửa package, thêm test timestamp/timezone, build version mới, chạy regression test trên các domain liên quan.
5. **Khôi phục:** backfill/replay idempotent khi cần, đối soát đầu ra, cập nhật catalog/trạng thái dataset và thông báo consumer bị ảnh hưởng.
6. **Phòng ngừa:** bổ sung contract cho semantics timestamp, consumer compatibility tests và quy định rollout shared package.

Ranh giới package tốt cho phép xác định **chính xác phiên bản gây lỗi** và những workload đang dùng phiên bản đó. Ranh giới dữ liệu tốt cho phép xác định **dataset và khoảng thời gian bị ảnh hưởng**.

## 12. Bài thực hành: tổ chức hệ thống Orders–Payments–Analytics

Một nhóm Data Engineering cần tổ chức phần mềm cho hệ thống:

| Thành phần | Tác vụ | Nhóm hiểu nghiệp vụ / chủ sở hữu đề xuất |
|---|---|---|
| `orders.completed` | Sự kiện theo một đơn hàng, gồm `order_id`, `amount`, `currency`, `occurred_at` | Orders |
| `payments.settled` | Sự kiện thanh toán, gồm `payment_id`, `order_id`, `paid_amount`, `currency` | Payments |
| `spark-orders-clean` | Đọc raw Orders, chuẩn hóa schema, lọc lỗi và ghi Silver | Orders Data Engineering |
| `spark-payments-clean` | Đọc raw Payments, chuẩn hóa rồi ghi Silver | Payments Data Engineering |
| `dbt-revenue` | Ghép dữ liệu đã chuẩn hóa và tạo `gold.fct_revenue` | Analytics/Finance |
| `data-runtime` | Image Spark, CI template, chất lượng và quan sát chung | Data Platform |

Giả định:

- Ba nhóm nghiệp vụ có lịch phát hành khác nhau.
- Dữ liệu từ hai nguồn được dùng chung ở Gold; nhóm Analytics không sở hữu định nghĩa sự kiện nguồn.
- Một thư viện Python chung cung cấp hàm parse timestamp UTC và ghi metrics; **không chứa công thức tính doanh thu**.
- Trong production, mỗi workload có service account và dữ liệu nguồn/đích riêng.
- Một thay đổi sắp đến: producer Payments muốn thêm giá trị trạng thái `reversed` vào enum; dashboard hiện chỉ biết trạng thái `settled` và `failed`.

**Yêu cầu thực hành:**

1. Chọn monorepo, multirepo hoặc hybrid cho tình huống và trình bày ba tiêu chí quyết định. Vẽ cây thư mục hoặc sơ đồ repo với contract, transforms, dbt, orchestration, tests, platform và IaC.
2. Xác định package nào cần publish/version, phần nào chỉ nên là nội bộ một domain; nêu nơi lưu artifact và cách pin dependency.
3. Lập ma trận **A/R** cho thay đổi schema Payments, cập nhật Spark Payments, tính doanh thu Gold và deployment runtime.
4. Đề xuất CI pipeline khi thay thư viện parse timestamp chung. Giải thích vì sao phải test Orders và Payments dù chỉ thư mục platform thay đổi.
5. Phân loại tác động của giá trị enum `reversed`, chỉ ra consumer nào cần sửa trước và kế hoạch triển khai có thể rollback.
6. Nêu cách giữ bí mật cấu hình production ngoài repo và cách ghi version của source package/contract trong run metadata để xử lý sự cố.

### Gợi ý tự đối chiếu

- Mô hình hybrid có thể phù hợp vì các domain phát hành độc lập, nhưng vẫn cần contract testing và phân phối shared package qua artifact version; monorepo cũng có thể tốt nếu path-based CI và ownership được thiết kế rõ.
- Thư viện parse UTC là ứng viên package chung có version; quy tắc xử lý `reversed` và công thức doanh thu thuộc domain/Gold tương ứng. DAG không nên nhân bản logic hai nơi.
- Payments owner quyết định ngữ nghĩa event/status; Analytics chịu trách nhiệm cách Gold diễn giải `reversed` và tác động báo cáo; Data Platform đảm bảo năng lực CI/runtime.
- Nếu reader cũ có enum đóng thì thêm `reversed` có thể **breaking theo chiều forward**. Cần cập nhật consumer hoặc hỗ trợ giao diện phiên bản song song trước khi producer phát giá trị mới.
- Với thay đổi parse timestamp, phải đối chiếu timezone, ngày kinh doanh, late events và Gold KPI bằng bộ dữ liệu cố định, sau đó backfill có kiểm soát nếu dữ liệu đã bị sai.
- Bất cứ chọn repo nào, owner, artifact digest, contract version, data snapshot và kết quả quality test phải truy vết được.

## 13. Checklist đánh giá một repository DataOps

- [ ] Mỗi repo, package, workload, data product và contract có tên, mục đích, owner và vòng đời được công bố.
- [ ] Quyết định mono/multi/hybrid xuất phát từ quyền sở hữu, phạm vi thay đổi và cách phát hành, không chỉ sở thích tổ chức thư mục.
- [ ] Logic domain, thư viện nền tảng, điều phối và hạ tầng có ranh giới rõ, không phụ thuộc vòng hoặc import mã nội bộ xuyên repo.
- [ ] Package dùng chung có API, version, artifact bất biến, danh sách consumer và kiểm thử hồi quy.
- [ ] Contract giữa producer và consumer có schema, ngữ nghĩa, chất lượng, bảo mật, SLO và chính sách thay đổi.
- [ ] CI chạy đúng các kiểm thử chịu ảnh hưởng, bao gồm kiểm thử xuyên repo/package khi sửa thành phần dùng chung.
- [ ] Dev/test/prod dùng cấu hình, danh tính và secrets phù hợp; không lưu dữ liệu hay thông tin xác thực nhạy cảm trong repo.
- [ ] Mỗi lần chạy lưu mã nguồn/commit, artifact digest, contract version, dataset snapshot và kết quả kiểm thử để truy vết.
- [ ] Có quy trình review, deprecation, rollback/backfill và runbook với đầu mối chịu trách nhiệm cuối cùng.

**Kết luận:** Repo là ranh giới quản lý mã, package là ranh giới tái sử dụng và phân phối, workload là ranh giới thực thi, còn data contract là ranh giới trách nhiệm giữa producer và consumer. DataOps hoạt động hiệu quả khi các ranh giới đó có **owner rõ, dependency được phiên bản hóa, kiểm thử phù hợp và dấu vết vận hành đầy đủ**. Khi ấy, mỗi nhóm có thể thay đổi thành phần mình sở hữu mà vẫn bảo vệ tính đúng đắn và độ tin cậy của dữ liệu dùng chung.
