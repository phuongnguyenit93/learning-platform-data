# Tự động hóa kiểm thử dbt, Spark và orchestration trong CI

Một pull request sửa điều kiện lọc đơn hàng có thể làm SQL trong dbt đúng nhưng logic Spark sai ở giá trị 0. Một thay đổi DAG có thể giữ nguyên dữ liệu nhưng làm bước công bố chạy trước kiểm tra chất lượng. Nếu CI chỉ kiểm tra cú pháp hoặc chỉ chạy một bộ test, các lỗi còn lại vẫn đi qua.

Tự động hóa kiểm thử pipeline cần kết nối ba lớp bằng chứng: logic biến đổi có đúng, engine có thực thi đúng ngữ nghĩa cần thiết và điều phối có giữ đúng thứ tự cùng điều kiện cho phép bước tiếp theo hay không. Kết quả phải gắn với đúng mã đang xét, đủ bộ kiểm tra bắt buộc và không bị chuyển thành thành công do lỗi thu thập báo cáo.

Bài này thiết kế một repository học tập có fixture chung, hai cách phân loại bằng dbt và Spark, kiểm thử DAG Airflow và một workflow CI tổng hợp. Mọi đoạn mã đều là nội dung thực hành để người học dựng trong môi trường riêng; bài không tạo repository, chạy CI, kết nối dịch vụ hoặc triển khai pipeline.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn các lớp kiểm thử phù hợp cho dbt, Spark và orchestration.
- Cô lập môi trường, dữ liệu, schema và thư mục của từng lần CI.
- Dùng fixture có biên và oracle độc lập thay cho dữ liệu sản xuất.
- Truyền đúng trạng thái lỗi của lệnh và kiểm tra độ đầy đủ của báo cáo.
- Gắn artifact với commit, run_id, lần thử và phiên bản fixture.
- Thiết kế một job tổng hợp không cho qua khi job bắt buộc bị lỗi, hủy hoặc bỏ qua.
- Phân biệt kiểm thử DAG, kiểm thử callable và chạy thử scheduler/executor.
- Chẩn đoán lỗi CI mà không che sai lệch bằng retry hoặc cache cũ.

## 1. CI phải chứng minh điều gì?

Continuous integration, viết tắt CI, chạy các kiểm tra tự động khi mã thay đổi. Đối với pipeline dữ liệu, “build thành công” không chỉ có nghĩa các file Python import được.

| Lớp | Câu hỏi | Bằng chứng điển hình |
|---|---|---|
| Cấu trúc | Project, model và DAG có hợp lệ không? | Parse/import, định danh và đồ thị |
| Logic | Biên, NULL, quy tắc và giá trị kỳ vọng có đúng không? | Fixture và so sánh đầu ra |
| Engine | SQL/DataFrame có chạy đúng trên nền tảng đã chọn không? | Kết quả từ engine thật của ca thử |
| Điều phối | Kiểm tra có chặn đúng bước sau không? | Cạnh DAG, trigger rule, gate callable |
| Tích hợp | Tác vụ có truyền đúng dữ liệu và trạng thái giữa hệ thống không? | Ca chạy với dịch vụ kiểm thử |
| Phục hồi | Retry/replay có làm thiếu hoặc nhân tác động không? | Ca có trạng thái và failpoint |
| Công bố | Chỉ phiên bản đã xác minh được phục vụ không? | Bằng chứng gate và phiên bản ứng viên |

Không cần đặt mọi ca vào một job dài. Nhưng cần biết job nào bảo vệ lớp nào và lớp nào chưa được kiểm tra.

### 1.1. Một tín hiệu xanh có thể thiếu bằng chứng

Những tình huống sau có thể tạo cảm giác thành công:

- dbt chỉ parse hoặc compile, chưa chạy dữ liệu.
- Pytest không chọn được ca nào nhưng shell bỏ qua exit code.
- Tất cả test Spark bị skip vì không có Java.
- DAG import thành công nhưng thiếu một cạnh trước công bố.
- Báo cáo của lần CI cũ được lấy từ cache.
- Một job bắt buộc bị skip nhưng job tổng hợp chỉ kiểm tra các job còn lại.
- Lệnh thất bại ở đầu pipeline shell, còn lệnh ghi log ở cuối trả 0.
- Artifact upload thành công được hiểu nhầm là kiểm thử thành công.

CI cần **bằng chứng dương**: đúng bộ kiểm tra đã chạy, kết quả được đọc và trạng thái lỗi không bị che.

### 1.2. CI và triển khai là hai quyết định

Bài học chỉ xây kiểm tra và một kế hoạch công bố giả lập. Không có bước deploy, merge tự động hoặc ghi môi trường sản xuất.

Một tổ chức có thể dùng kết quả CI làm điều kiện cho bước triển khai sau. Điều kiện đó cần gắn với đúng commit và artifact. Một báo cáo xanh của commit trước không chứng minh commit mới đã được kiểm tra.

## 2. Kiến trúc ba môi trường và một cổng tổng hợp

Tình huống học tập dùng bốn job:

```text
dbt_ci -----------\
                   \
spark_ci -----------> ci_gate
                   /
orchestration_ci --/
```

Ba job đầu độc lập về môi trường và có thể chạy đồng thời. Chúng dùng cùng hợp đồng fixture và cùng commit đã checkout. Cổng cuối kiểm tra cả trạng thái job lẫn receipt, tức bản ghi kết quả đã được xác nhận.

| Job | Môi trường | Phạm vi chứng minh |
|---|---|---|
| dbt_ci | Python, dbt-postgres, PostgreSQL tạm | Seed, model và data test trên PostgreSQL |
| spark_ci | Python, Java, PySpark local | DataFrame transform, biên, schema, phân vùng nhỏ |
| orchestration_ci | Python, Airflow riêng | Import DAG, cấu trúc và logic gate |
| ci_gate | Python chuẩn | Đủ kết quả của đúng commit/run/attempt |

Không cài cả ba bộ vào cùng virtual environment chỉ để tiết kiệm vài dòng YAML. Chúng có các phụ thuộc giao nhau và vòng đời phiên bản khác nhau. Cô lập giúp biết một lỗi cài đặt thuộc job nào.

### 2.1. Bộ phiên bản của ví dụ

Ví dụ dùng một bộ phiên bản học tập cố định:

| Thành phần | Giá trị minh họa |
|---|---|
| Python | 3.11 |
| Java cho Spark | 17 |
| PySpark | 3.5.6 |
| dbt-core | 1.9.4 |
| dbt-postgres | 1.9.0 |
| Airflow | 2.10.5 |
| PostgreSQL service | Nhánh 16 |
| Pytest trong job Spark | 8.3.5 |

Đây là mốc để đọc cú pháp và dựng bài, không phải khuyến nghị phiên bản mới nhất hoặc một bộ môi trường đã được chạy xác nhận trong bài. Các bản dbt được công bố với hỗ trợ Python 3.11; PySpark 3.5.6 có tài liệu yêu cầu Java phù hợp, trong đó có Java 17. [dbt-core 1.9.4](https://pypi.org/project/dbt-core/1.9.4/), [dbt-postgres 1.9.0](https://pypi.org/project/dbt-postgres/1.9.0/), [PySpark installation](https://spark.apache.org/docs/3.5.6/api/python/getting_started/install.html).

Pin phiên bản trực tiếp chưa khóa toàn bộ cây phụ thuộc. Muốn tái tạo chặt hơn cần lock/constraints hoặc image đã kiểm chứng, định danh bất biến cho image và action, cùng quy trình cập nhật. Lệnh `pip check` phát hiện một số xung đột dependency, không chứng minh logic hay mọi tương thích runtime.

Airflow có bộ constraints theo phiên bản Airflow và Python. Ví dụ dùng constraints cho 2.10.5/Python 3.11 khi cài Airflow, sau đó giữ pin Airflow khi thêm pytest. [Airflow installation from PyPI](https://airflow.apache.org/docs/apache-airflow/2.10.5/installation/installing-from-pypi.html).

### 2.2. Quy tắc dữ liệu và tài nguyên

- Chỉ có dữ liệu giả lập.
- PostgreSQL là service riêng của job, không dùng database đang phục vụ người dùng.
- Schema dbt có tên theo run và attempt.
- Spark dùng thư mục tạm riêng, UTC và số partition nhỏ.
- Airflow có thư mục home riêng trong runner.
- Không cần credential của hệ thống sản xuất.
- Báo cáo được tạo mới trong lần chạy, không tải từ cache kết quả.
- Mọi job bắt buộc phải trả PASS và có receipt hợp lệ.

Các giá trị mật khẩu trong ví dụ chỉ dùng cho PostgreSQL service ngắn hạn của ca học. Chúng không phải credential truy cập dịch vụ ngoài.

## 3. Fixture chung và oracle độc lập

**Mọi mã đơn, giới hạn và kết quả dưới đây là giả lập.** Pipeline phân loại đơn, không loại dòng khỏi đầu ra.

Quy tắc:

1. Đơn hợp lệ có `amount_minor` là số nguyên trong khoảng đóng `[0, 10000]`.
2. `customer_id` không được NULL, rỗng hoặc chỉ có khoảng trắng.
3. Dòng đạt cả hai điều kiện có `quality_status = ACCEPT`; còn lại REJECT.
4. Mỗi dòng đầu vào tạo đúng một dòng đầu ra với cùng order_id, amount_minor và customer_id.
5. Fixture có order_id duy nhất và không NULL.
6. Không chuyển tiền tệ, không cộng tổng và không gửi tác động ngoài.

Đơn vị số tiền là đơn vị nguyên giả lập gọi là **đơn vị nhỏ**. Tầng của bài nhận dữ liệu đã định kiểu, không kiểm tra parser cho chuỗi như "1.5".

### 3.1. Fixture CSV

File minh họa `dbt/seeds/orders_input.csv`:

```csv
order_id,amount_minor,customer_id
O01,0,C01
O02,10000,C02
O03,-1,C01
O04,10001,C01
O05,500,
O06,,C01
O07,250,C01
```

Ô trống của hai cột dữ liệu cần được bộ đọc coi là NULL. Spark sẽ đọc với schema và tùy chọn rõ; dbt seed có kiểu cột được cấu hình. Nếu đổi bộ đọc, cần giữ ca kiểm tra giải mã.

### 3.2. Oracle JSON dùng cho Spark

File minh họa `fixtures/expected_orders.json`:

```json
[
  {"order_id":"O01","amount_minor":0,"customer_id":"C01","quality_status":"ACCEPT"},
  {"order_id":"O02","amount_minor":10000,"customer_id":"C02","quality_status":"ACCEPT"},
  {"order_id":"O03","amount_minor":-1,"customer_id":"C01","quality_status":"REJECT"},
  {"order_id":"O04","amount_minor":10001,"customer_id":"C01","quality_status":"REJECT"},
  {"order_id":"O05","amount_minor":500,"customer_id":null,"quality_status":"REJECT"},
  {"order_id":"O06","amount_minor":null,"customer_id":"C01","quality_status":"REJECT"},
  {"order_id":"O07","amount_minor":250,"customer_id":"C01","quality_status":"ACCEPT"}
]
```

Có bảy dòng, ba ACCEPT và bốn REJECT. Hai giá trị biên 0 và 10.000 được nhận. Dòng O06 kiểm tra NULL ở số tiền; O05 kiểm tra NULL khách hàng.

Oracle được viết từ hợp đồng và đối chiếu bằng tay, không được sinh bằng hàm cần kiểm thử. Hai engine cùng trả sai không có nghĩa chúng đúng chỉ vì giống nhau.

### 3.3. Bố cục repository học tập

```text
.github/workflows/data-ci.yml
dbt/
  dbt_project.yml
  profiles.yml
  seeds/orders_input.csv
  models/classified_orders.sql
  models/schema.yml
  tests/exact_classification.sql
fixtures/
  expected_orders.json
pipeline/
  __init__.py
  spark_transform.py
  evidence.py
dags/
  training_evidence_gate.py
tests/
  spark/test_transform.py
  orchestration/test_dag.py
ci/
  verify.py
  final_gate.py
```

`pipeline/__init__.py` là file rỗng đánh dấu package trong ví dụ. Các phần tiếp theo cung cấp nội dung cần thiết; không có yêu cầu đọc một repository khác. Tên file là hướng dẫn dựng bài trong môi trường riêng, không phải file đã được tạo bởi bài học.


## 4. Job dbt: chạy model và kiểm tra dữ liệu thật của fixture

### 4.1. Project và profile cho CI

File `dbt/dbt_project.yml`:

```yaml
name: ci_training
version: "1.0.0"
config-version: 2
profile: ci_training

model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]
target-path: "target"

models:
  ci_training:
    +materialized: table

seeds:
  ci_training:
    orders_input:
      +column_types:
        order_id: text
        amount_minor: bigint
        customer_id: text
```

File `dbt/profiles.yml`:

```yaml
ci_training:
  target: ci
  outputs:
    ci:
      type: postgres
      host: "{{ env_var('DBT_HOST', '127.0.0.1') }}"
      port: 5432
      user: "{{ env_var('DBT_USER', 'ci_user') }}"
      password: "{{ env_var('DBT_PASSWORD') }}"
      dbname: ci_db
      schema: "{{ env_var('DBT_SCHEMA') }}"
      threads: 2
```

Profile nằm trong repository chỉ chứa tham chiếu biến môi trường. Workflow sẽ truyền mật khẩu của PostgreSQL service tạm.

Schema riêng tránh đụng dữ liệu khi có nhiều lần CI. Nó không thay thế quyền truy cập: tài khoản chỉ nên có quyền trong môi trường thử. Nếu dùng một database CI dùng chung thay service tạm, cần cả phân quyền, namespace và dọn dẹp có phạm vi.

### 4.2. Model và data test

File `dbt/models/classified_orders.sql`:

```sql
select
    o.order_id,
    o.amount_minor,
    o.customer_id,
    case
        when o.amount_minor between 0 and 10000
         and o.customer_id is not null
         and trim(o.customer_id) <> ''
        then 'ACCEPT'
        else 'REJECT'
    end as quality_status
from {{ ref('orders_input') }} as o
```

File `dbt/models/schema.yml`:

```yaml
version: 2
models:
  - name: classified_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
```

Hai kiểm tra khóa không chứng minh phép phân loại đúng. Cần một test so đầu ra với oracle.

File `dbt/tests/exact_classification.sql`, dùng cú pháp PostgreSQL:

```sql
with expected(order_id, amount_minor, customer_id, quality_status) as (
    values
        ('O01', 0::bigint,     'C01', 'ACCEPT'),
        ('O02', 10000::bigint, 'C02', 'ACCEPT'),
        ('O03', -1::bigint,    'C01', 'REJECT'),
        ('O04', 10001::bigint, 'C01', 'REJECT'),
        ('O05', 500::bigint,   null,  'REJECT'),
        ('O06', null::bigint,  'C01', 'REJECT'),
        ('O07', 250::bigint,   'C01', 'ACCEPT')
),
actual as (
    select order_id, amount_minor, customer_id, quality_status
    from {{ ref('classified_orders') }}
),
missing as (
    select * from expected
    except all
    select * from actual
),
unexpected as (
    select * from actual
    except all
    select * from expected
)
select 'MISSING' as discrepancy, * from missing
union all
select 'UNEXPECTED' as discrepancy, * from unexpected;
```

Test trả 0 dòng khi hai đa tập giống nhau. EXCEPT ALL giữ ảnh hưởng số lần xuất hiện: hai bản sao của O01 không bị mất bằng chứng do chuyển thành tập.

Oracle SQL và JSON có cùng nội dung được viết rõ. Trong dự án thật, có thể tạo công cụ giữ hai biểu diễn đồng bộ, nhưng không sinh oracle từ implementation. Nếu chỉ so dbt với Spark, hai bên vẫn có thể chia sẻ cùng một lỗi ranh giới.

### 4.3. Lệnh CI và điều cần đọc từ artifact

Trong thư mục gốc của repository học tập:

```bash
dbt debug --project-dir dbt --profiles-dir dbt --target ci
dbt build --project-dir dbt --profiles-dir dbt --target ci
```

`dbt build` chạy các tài nguyên được chọn theo phụ thuộc và tạo artifact về manifest/kết quả. Test lỗi có thể làm tài nguyên phía sau bị SKIP; SKIP không phải bằng chứng đã kiểm tra đạt. [Tài liệu dbt build](https://docs.getdbt.com/reference/commands/build).

Fixture không có packages nên không cần `dbt deps`. Nếu thêm package, cần khóa và cài phụ thuộc trước build, đồng thời đưa file khóa vào khóa cache.

Job cần xác nhận:

- Một seed orders_input thực sự được xây.
- Một model classified_orders thực sự được xây.
- Test exact_classification thực sự chạy và PASS.
- Hai test khóa not_null/unique thực sự chạy và PASS.
- Manifest và run_results thuộc cùng invocation.
- Không có kết quả warning/error/fail/skipped trong bộ bắt buộc của fixture.

Chỉ chạy `dbt parse` hoặc `dbt compile` chưa kiểm tra bảy dòng dữ liệu. Chỉ có manifest cũng chưa chứng minh build đã thực thi.

Bài này dùng data test sau khi model được xây. Một dự án có logic SQL phức tạp có thể bổ sung dbt unit test trên đầu vào tĩnh; không nên gọi data test ở trên là unit test.

## 5. Job Spark: kiểm tra DataFrame trên engine local

### 5.1. Giữ phép biến đổi không phụ thuộc SparkSession toàn cục

File `pipeline/spark_transform.py`:

```python
from pyspark.sql import functions as F

def classify_orders(df):
    valid_amount = F.col("amount_minor").between(0, 10000)
    valid_customer = (
        F.col("customer_id").isNotNull()
        & (F.length(F.trim(F.col("customer_id"))) > 0)
    )
    return df.select(
        "order_id",
        "amount_minor",
        "customer_id",
        F.when(valid_amount & valid_customer, F.lit("ACCEPT"))
         .otherwise(F.lit("REJECT"))
         .alias("quality_status"),
    )
```

Trong biểu thức, NULL ở amount không làm điều kiện WHEN thành true nên đi vào REJECT. Các ca fixture sẽ kiểm tra hành vi này trên Spark, không chỉ suy luận từ Python.

Không tạo SparkSession ở mức import của module biến đổi. Nhờ đó, việc nạp thư viện không tự khởi động engine, và test kiểm soát được session, timezone và thư mục.

### 5.2. Ba ca Spark bắt buộc

File `tests/spark/test_transform.py`:

```python
import json
from collections import Counter
from pathlib import Path

import pytest
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType
)

from pipeline.spark_transform import classify_orders

ROOT = Path(__file__).resolve().parents[2]
INPUT_SCHEMA = StructType([
    StructField("order_id", StringType(), True),
    StructField("amount_minor", LongType(), True),
    StructField("customer_id", StringType(), True),
])
OUTPUT_COLUMNS = [
    ("order_id", "string"),
    ("amount_minor", "bigint"),
    ("customer_id", "string"),
    ("quality_status", "string"),
]

@pytest.fixture(scope="module")
def spark(tmp_path_factory):
    warehouse = tmp_path_factory.mktemp("spark-warehouse")
    session = (
        SparkSession.builder
        .master("local[2]")
        .appName("training-ci")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.warehouse.dir", str(warehouse))
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )
    yield session
    session.stop()

def read_fixture(spark):
    return (
        spark.read
        .schema(INPUT_SCHEMA)
        .option("header", "true")
        .option("mode", "FAILFAST")
        .option("nullValue", "")
        .csv(str(ROOT / "dbt/seeds/orders_input.csv"))
    )

def rows_as_bag(df):
    columns = [name for name, _ in OUTPUT_COLUMNS]
    return Counter(tuple(row[name] for name in columns) for row in df.collect())

def expected_bag():
    data = json.loads(
        (ROOT / "fixtures/expected_orders.json").read_text(encoding="utf-8")
    )
    columns = [name for name, _ in OUTPUT_COLUMNS]
    return Counter(tuple(row[name] for name in columns) for row in data)

def test_fixture_matches_expected(spark):
    actual = classify_orders(read_fixture(spark))
    assert [(f.name, f.dataType.simpleString()) for f in actual.schema] == OUTPUT_COLUMNS
    assert rows_as_bag(actual) == expected_bag()
    assert actual.count() == 7

def test_empty_input_keeps_schema(spark):
    empty = spark.createDataFrame([], INPUT_SCHEMA)
    actual = classify_orders(empty)
    assert [(f.name, f.dataType.simpleString()) for f in actual.schema] == OUTPUT_COLUMNS
    assert actual.count() == 0

def test_input_order_and_partitioning(spark):
    source = read_fixture(spark).orderBy("order_id", ascending=False)
    for partitions in (1, 3):
        actual = classify_orders(source.repartition(partitions))
        assert rows_as_bag(actual) == expected_bag()
```

`Counter` giữ số lần xuất hiện nhưng không yêu cầu thứ tự DataFrame. Với bảy dòng, collect là phù hợp cho fixture; không dùng cách thu toàn bộ dữ liệu lớn về driver như một thiết kế kiểm thử hiệu năng.

Ca schema kiểm tra thứ tự tên cột và kiểu dữ liệu. Nó **chưa** kiểm tra toàn bộ nullable/metadata. Nếu những thuộc tính đó là hợp đồng, bổ sung kiểm tra tường minh thay vì nghĩ đoạn so kiểu đã bao phủ.

Spark có các tiện ích như assertDataFrameEqual/assertSchemaEqual và hỗ trợ tổ chức test bằng framework. Ví dụ dùng phép so đa tập của thư viện chuẩn để làm rõ cardinality và tránh phụ thuộc vào dung sai số thực ngoài ý muốn. [Testing PySpark 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/getting_started/testing_pyspark.html).

### 5.3. Local Spark có giới hạn

Các ca trên chạy qua engine Spark thật ở chế độ local, nhưng không chứng minh:

- Truy cập object storage, catalog hoặc cluster thật.
- Phân quyền và credential khi triển khai.
- Tính đúng của writer/merge hoặc checkpoint.
- Hiệu năng với shuffle lớn, skew hay executor mất.
- Tính tương thích của toàn bộ môi trường sản xuất.

Chọn thêm ca tích hợp theo thay đổi. Nếu sửa writer Delta, test thuần DataFrame không đủ. Nếu sửa một biểu thức phân loại nhỏ, khởi động cluster lớn cho mọi ca có thể tăng thời gian mà không thêm bằng chứng cần thiết.

## 6. Receipt: định danh bằng chứng của từng job

Artifact là file đầu ra của CI; receipt là bản ghi chuẩn hóa nói rằng bộ kiểm tra cụ thể đã được xác nhận. Receipt chỉ được tạo **sau** khi parser kiểm tra báo cáo công cụ.

Mẫu receipt:

```json
{
  "kind": "spark",
  "status": "PASS",
  "commit": "commit-duoc-ci-checkout",
  "run_id": "12345",
  "run_attempt": "1",
  "manifest_id": "orders-fixture-v1",
  "checks": 3
}
```

Giá trị commit trong ví dụ chỉ minh họa hình dạng. Mã CI sẽ dùng biến môi trường của lần chạy, không dùng chuỗi minh họa làm bằng chứng thật.

Bốn trường ngữ cảnh cần khớp:

- commit: mã được kiểm tra.
- run_id: định danh workflow run.
- run_attempt: lần thử của run đó.
- manifest_id: hợp đồng fixture của bài.

Receipt không phải chữ ký bảo mật. Nếu mã PR có thể tự sửa chương trình tạo receipt, chỉ receipt không đủ chống giả mạo. Nó phục vụ độ đầy đủ và truy vết trong workflow; các chính sách bảo vệ repository, review và thực thi mã là ranh giới khác.


## 7. Logic gate dùng chung và kiểm thử orchestration

### 7.1. Gate kiểm tra đủ kết quả và đúng ngữ cảnh

File `pipeline/evidence.py`:

```python
CONTEXT_KEYS = ("commit", "run_id", "run_attempt", "manifest_id")
MANIFEST_ID = "orders-fixture-v1"

def validate_receipts(receipts, expected, required):
    if not isinstance(expected, dict):
        raise ValueError("expected context must be a dictionary")
    for key in CONTEXT_KEYS:
        if not isinstance(expected.get(key), str) or not expected[key]:
            raise ValueError(f"missing expected context: {key}")
    if expected["manifest_id"] != MANIFEST_ID:
        raise ValueError("unsupported fixture manifest")
    if not isinstance(receipts, list):
        raise ValueError("receipts must be a list")

    found = {}
    for receipt in receipts:
        if not isinstance(receipt, dict):
            raise ValueError("receipt must be a dictionary")
        kind = receipt.get("kind")
        if not isinstance(kind, str) or kind not in required:
            raise ValueError("unexpected receipt kind")
        if kind in found:
            raise ValueError("duplicate receipt kind")
        if receipt.get("status") != "PASS":
            raise ValueError(f"{kind} is not PASS")
        if type(receipt.get("checks")) is not int or receipt["checks"] <= 0:
            raise ValueError("receipt must prove a positive number of checks")
        for key in CONTEXT_KEYS:
            if receipt.get(key) != expected[key]:
                raise ValueError(f"{kind}: context mismatch for {key}")
        found[kind] = receipt

    if set(found) != set(required):
        raise ValueError("missing required receipts")
    return found
```

Mất một receipt không được hiểu là “job không áp dụng”. Muốn một bộ kiểm tra là tùy chọn, phải có chính sách lựa chọn rõ trước khi chạy, không suy ra từ việc không tìm thấy file.

`checks > 0` chỉ là điều kiện độ đầy đủ cơ bản. Parser của từng công cụ ở phần sau còn yêu cầu các ca/tài nguyên cụ thể. Không dùng một receipt ghi checks=1 để thay toàn bộ một bộ test đã định.

### 7.2. DAG học tập kiểm tra bằng chứng, không chạy hai engine trong Airflow

Để giới hạn phạm vi rõ ràng, DAG sau **đọc hai receipt đã tồn tại**, kiểm tra gate và tạo một kế hoạch công bố trong bộ nhớ. Nó không khởi chạy dbt/Spark, không deploy và không công bố dữ liệu.

Cách này cho phép CI kiểm tra logic orchestration độc lập với hai môi trường engine. Một DAG vận hành thực sự gọi dbt/Spark còn cần ca kiểm thử operator, tham số kết nối, thực thi và trạng thái tác vụ.

File `dags/training_evidence_gate.py`, dùng API Airflow 2.10.5:

```python
import json
import os
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator

from pipeline.evidence import validate_receipts

def load_receipt(path_env):
    path = Path(os.environ[path_env])
    return json.loads(path.read_text(encoding="utf-8"))

def validate_from_xcom(ti, dag_run):
    expected = dag_run.conf["evidence_context"]
    receipts = [
        ti.xcom_pull(task_ids="load_dbt"),
        ti.xcom_pull(task_ids="load_spark"),
    ]
    validate_receipts(receipts, expected, {"dbt", "spark"})
    return {"ready": True, "context": expected}

def make_training_plan(ti):
    verdict = ti.xcom_pull(task_ids="quality_gate")
    if not isinstance(verdict, dict) or verdict.get("ready") is not True:
        raise ValueError("missing successful quality gate")
    return {
        "mode": "TRAINING_PLAN_ONLY",
        "context": verdict["context"],
    }

with DAG(
    dag_id="training_evidence_gate",
    start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
) as dag:
    load_dbt = PythonOperator(
        task_id="load_dbt",
        python_callable=load_receipt,
        op_kwargs={"path_env": "TRAINING_DBT_RECEIPT"},
    )
    load_spark = PythonOperator(
        task_id="load_spark",
        python_callable=load_receipt,
        op_kwargs={"path_env": "TRAINING_SPARK_RECEIPT"},
    )
    quality_gate = PythonOperator(
        task_id="quality_gate",
        python_callable=validate_from_xcom,
        retries=0,
    )
    publication_plan = PythonOperator(
        task_id="publication_plan",
        python_callable=make_training_plan,
        retries=0,
    )

    [load_dbt, load_spark] >> quality_gate >> publication_plan
```

Biến môi trường đường dẫn chỉ được đọc khi callable chạy, không đọc file trong lúc import DAG. Nếu thiếu file hoặc JSON lỗi, loader thất bại. Nếu receipt thiếu hoặc không PASS, quality_gate thất bại. Kế hoạch chỉ chạy theo trigger rule mặc định all_success.

Hai loader có thể thử lại lỗi đọc tạm thời theo chính sách fixture. Gate chất lượng có retries=0: chạy lại cùng bằng chứng sai không tự sửa nó. Trong hệ thống thật, cần phân biệt lỗi hạ tầng có thể thử lại với lỗi dữ liệu cần khắc phục.

Airflow khuyến nghị tránh truy cập database, mạng hoặc tính toán nặng ở mức top-level vì DAG được parse nhiều lần. [Airflow Best Practices 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html).

### 7.3. Bốn ca orchestration bắt buộc

File `tests/orchestration/test_dag.py`:

```python
from copy import deepcopy
from pathlib import Path

import pytest
from airflow.models import DagBag

from pipeline.evidence import validate_receipts

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "commit": "training-commit",
    "run_id": "100",
    "run_attempt": "1",
    "manifest_id": "orders-fixture-v1",
}

def good_receipts():
    return [
        dict(EXPECTED, kind="dbt", status="PASS", checks=3),
        dict(EXPECTED, kind="spark", status="PASS", checks=3),
    ]

@pytest.fixture(scope="module")
def bag():
    return DagBag(
        dag_folder=str(ROOT / "dags"),
        include_examples=False,
        safe_mode=False,
    )

def test_no_import_errors(bag):
    assert bag.import_errors == {}
    assert set(bag.dags) == {"training_evidence_gate"}

def test_graph_and_policy(bag):
    dag = bag.dags["training_evidence_gate"]
    assert set(dag.task_ids) == {
        "load_dbt", "load_spark", "quality_gate", "publication_plan"
    }
    edges = {
        task.task_id: set(task.downstream_task_ids)
        for task in dag.tasks
    }
    assert edges == {
        "load_dbt": {"quality_gate"},
        "load_spark": {"quality_gate"},
        "quality_gate": {"publication_plan"},
        "publication_plan": set(),
    }
    assert dag.catchup is False
    assert dag.max_active_runs == 1
    assert dag.get_task("quality_gate").trigger_rule == "all_success"
    assert dag.get_task("publication_plan").trigger_rule == "all_success"
    assert dag.get_task("quality_gate").retries == 0

def test_gate_accepts_complete_reports():
    actual = validate_receipts(
        good_receipts(), EXPECTED, {"dbt", "spark"}
    )
    assert set(actual) == {"dbt", "spark"}

def test_gate_rejects_nonpass():
    invalid_sets = []

    missing = good_receipts()[:1]
    invalid_sets.append(missing)

    duplicate = good_receipts()
    duplicate.append(deepcopy(duplicate[0]))
    invalid_sets.append(duplicate)

    for key, wrong_value in (
        ("status", "FAIL"),
        ("commit", "old-commit"),
        ("run_attempt", "0"),
        ("checks", 0),
        ("checks", True),
    ):
        changed = good_receipts()
        changed[0][key] = wrong_value
        invalid_sets.append(changed)

    for receipts in invalid_sets:
        with pytest.raises(ValueError):
            validate_receipts(receipts, EXPECTED, {"dbt", "spark"})
```

DagBag kiểm tra việc nạp DAG. Test đồ thị kiểm tra các cạnh và một số chính sách. Test gate gọi logic Python thuần.

Bộ này chưa chạy scheduler, executor, XCom backend hoặc từng PythonOperator như một task instance. Để mở rộng, cần ca tích hợp kiểm tra đường đi thất bại/thành công qua Airflow thật với metadata database và môi trường thử riêng. Không gọi bốn ca trên là một lần chạy DAG end-to-end.

Nếu callable lấy sai task_id trong xcom_pull, các test của hàm validate_receipts thuần chưa chắc phát hiện. Có thể bổ sung một test adapter với đối tượng ti giả kiểm tra task_id và dữ liệu được truyền, hoặc ca chạy task thực tế. Nêu rõ ranh giới giúp chọn đúng việc cần thêm khi sửa phần adapter.

## 8. Parser báo cáo: thiếu hoặc skip không được tạo receipt PASS

File `ci/verify.py` chạy ở thư mục gốc repository. Nó đọc báo cáo dbt hoặc JUnit của pytest, xác nhận bộ bắt buộc rồi ghi receipt.

### 8.1. Phần cấu hình và đọc JUnit

```python
import argparse
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

from pipeline.evidence import MANIFEST_ID

REQUIRED_TESTS = {
    "spark": {
        "test_fixture_matches_expected",
        "test_empty_input_keeps_schema",
        "test_input_order_and_partitioning",
    },
    "orchestration": {
        "test_no_import_errors",
        "test_graph_and_policy",
        "test_gate_accepts_complete_reports",
        "test_gate_rejects_nonpass",
    },
}

def verify_junit(kind, path):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    if not cases:
        raise ValueError("JUnit contains no test cases")
    identities = [
        (case.get("classname"), case.get("name"))
        for case in cases
    ]
    if len(set(identities)) != len(identities):
        raise ValueError("duplicate JUnit test identities")
    names = {case.get("name") for case in cases}
    if not REQUIRED_TESTS[kind].issubset(names):
        raise ValueError("missing required test names")
    for case in cases:
        for tag in ("failure", "error", "skipped"):
            if case.find(tag) is not None:
                raise ValueError(f"nonpassing JUnit case: {case.get('name')}")
    return len(cases)
```

Parser yêu cầu các tên test cụ thể, không chỉ một count. Đổi tên hoặc thêm tham số hóa cần cập nhật chính sách kiểm tra có chủ đích. Ví dụ này không có xfail; một xfail biểu diễn bằng skipped cũng không đủ điều kiện PASS trong bộ bắt buộc.

Pytest dùng exit code khác 0 khi không thu được test, có test thất bại hoặc lỗi chạy. Không ép những mã đó thành 0 chỉ để pipeline tiếp tục. [Pytest exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html).

### 8.2. Đọc dbt manifest và run_results

Nối tiếp trong cùng `ci/verify.py`:

```python
def verify_dbt(target):
    manifest = json.loads(
        (target / "manifest.json").read_text(encoding="utf-8")
    )
    results = json.loads(
        (target / "run_results.json").read_text(encoding="utf-8")
    )

    invocation = manifest["metadata"]["invocation_id"]
    if not invocation or results["metadata"]["invocation_id"] != invocation:
        raise ValueError("dbt artifacts have different invocations")

    model_id = "model.ci_training.classified_orders"
    seed_id = "seed.ci_training.orders_input"
    oracle_id = "test.ci_training.exact_classification"
    nodes = manifest["nodes"]

    generic = {}
    for unique_id, node in nodes.items():
        if node.get("resource_type") != "test":
            continue
        metadata = node.get("test_metadata") or {}
        name = metadata.get("name")
        parents = node.get("depends_on", {}).get("nodes", [])
        if name in {"unique", "not_null"} and model_id in parents:
            if name in generic:
                raise ValueError("duplicate expected generic dbt test")
            generic[name] = unique_id
    if set(generic) != {"unique", "not_null"}:
        raise ValueError("missing dbt key tests")

    expected_ids = {
        seed_id, model_id, oracle_id, *generic.values()
    }
    rows = results["results"]
    actual_ids = [row["unique_id"] for row in rows]
    if len(set(actual_ids)) != len(actual_ids):
        raise ValueError("duplicate dbt results")
    if set(actual_ids) != expected_ids:
        raise ValueError("dbt result coverage differs from the training project")

    for row in rows:
        node_id = row["unique_id"]
        expected_status = "pass" if node_id.startswith("test.") else "success"
        if row["status"] != expected_status:
            raise ValueError(f"nonpassing dbt result: {node_id}")
    return 3

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=("dbt", "spark", "orchestration"))
    parser.add_argument("source")
    parser.add_argument("receipt")
    args = parser.parse_args()

    source = Path(args.source)
    checks = (
        verify_dbt(source) if args.kind == "dbt"
        else verify_junit(args.kind, source)
    )
    receipt = {
        "kind": args.kind,
        "status": "PASS",
        "commit": os.environ["GITHUB_SHA"],
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "manifest_id": MANIFEST_ID,
        "checks": checks,
    }
    output = Path(args.receipt)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(receipt, sort_keys=True) + "\n", encoding="utf-8"
    )

if __name__ == "__main__":
    main()
```

Trong fixture, dbt có đúng năm tài nguyên được thực thi: một seed, một model và ba test. Giá trị checks=3 chỉ đếm test; parser vẫn yêu cầu seed/model thành công.

Các unique_id của generic test có thể có phần định danh do dbt sinh, nên parser tìm qua manifest theo metadata và phụ thuộc. Test singular có tên file xác định nên dùng unique_id dự kiến.

Parser này gắn chặt với project nhỏ. Khi thêm model, không bỏ kiểm tra độ phủ chỉ để cho qua. Hãy đổi danh sách bắt buộc và giải thích phạm vi mới.

Hai artifact cùng invocation vẫn có thể là artifact cũ nếu toàn bộ thư mục target được lấy từ cache. Workflow dưới đây tạo môi trường mới và không cache target; receipt chỉ được tạo sau lệnh chạy thành công của chính job. Với runner tái sử dụng, cần quản lý thư mục báo cáo theo run và dọn/khởi tạo đúng phạm vi trước lệnh chạy.


## 9. Job tổng hợp: trạng thái job và receipt đều phải hợp lệ

File `ci/final_gate.py`:

```python
import json
import os
import sys
from pathlib import Path

from pipeline.evidence import MANIFEST_ID, validate_receipts

def main():
    for variable in ("DBT_JOB", "SPARK_JOB", "ORCHESTRATION_JOB"):
        if os.environ.get(variable) != "success":
            raise ValueError(
                f"required job did not succeed: {variable}="
                f"{os.environ.get(variable)}"
            )

    root = Path(sys.argv[1])
    receipts = [
        json.loads((root / f"{kind}.json").read_text(encoding="utf-8"))
        for kind in ("dbt", "spark", "orchestration")
    ]
    expected = {
        "commit": os.environ["GITHUB_SHA"],
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "manifest_id": MANIFEST_ID,
    }
    validate_receipts(
        receipts, expected, {"dbt", "spark", "orchestration"}
    )
    print("Required CI evidence verified for the current run.")

if __name__ == "__main__":
    main()
```

Một file thiếu làm lệnh thất bại. Một job bị skipped, failure hoặc cancelled không đáp ứng success. Receipt cũ có commit/run/attempt khác cũng bị từ chối.

Job orchestration được kiểm tra như một bộ kiểm tra độc lập. DAG học tập chỉ yêu cầu receipt dbt/Spark để tạo kế hoạch; cổng CI còn yêu cầu chính bộ kiểm thử orchestration của commit đó đã qua.

## 10. Workflow GitHub Actions minh họa

File `.github/workflows/data-ci.yml` dưới đây dùng runner Ubuntu, ba môi trường tách biệt và một cổng tổng hợp. **Workflow chưa được chạy trong quá trình biên soạn.** Nó là cấu hình học tập cần được dựng và kiểm chứng trong repository riêng.

Các action dùng tag phiên bản để đoạn ví dụ dễ đọc. Tag và nhánh image không phải định danh bất biến; một quy trình cần tái tạo chặt nên dùng revision/digest đã được kiểm chứng và có kế hoạch cập nhật.

```yaml
name: data-pipeline-ci

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: data-ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

env:
  PYTHONUNBUFFERED: "1"

jobs:
  dbt_ci:
    runs-on: ubuntu-22.04
    timeout-minutes: 15
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: ci_user
          POSTGRES_PASSWORD: training_only_password
          POSTGRES_DB: ci_db
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U ci_user -d ci_db"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 12
    env:
      DBT_HOST: "127.0.0.1"
      DBT_USER: ci_user
      DBT_PASSWORD: training_only_password
      DBT_SCHEMA: ci_${{ github.run_id }}_${{ github.run_attempt }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install dbt environment
        run: |
          python -m pip install "dbt-core==1.9.4" "dbt-postgres==1.9.0"
          python -m pip check
      - name: Run dbt fixture
        shell: bash
        run: |
          set -euo pipefail
          dbt debug --project-dir dbt --profiles-dir dbt --target ci
          dbt build --project-dir dbt --profiles-dir dbt --target ci
      - name: Verify dbt evidence
        run: python -m ci.verify dbt dbt/target reports/dbt.json
      - name: Upload dbt receipt
        uses: actions/upload-artifact@v4
        with:
          name: dbt-receipt-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/dbt.json
          if-no-files-found: error
          retention-days: 3
      - name: Keep dbt diagnostics
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: dbt-diagnostics-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            dbt/target/
            dbt/logs/
          if-no-files-found: warn
          retention-days: 3

  spark_ci:
    runs-on: ubuntu-22.04
    timeout-minutes: 15
    env:
      SPARK_LOCAL_IP: "127.0.0.1"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - name: Install Spark environment
        run: |
          python -m pip install "pyspark==3.5.6" "pytest==8.3.5"
          python -m pip check
      - name: Run Spark fixture
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p reports
          python -m pytest tests/spark -q --junitxml=reports/spark.xml
      - name: Verify Spark evidence
        run: python -m ci.verify spark reports/spark.xml reports/spark.json
      - name: Upload Spark receipt
        uses: actions/upload-artifact@v4
        with:
          name: spark-receipt-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/spark.json
          if-no-files-found: error
          retention-days: 3
      - name: Keep Spark diagnostics
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: spark-diagnostics-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/spark.xml
          if-no-files-found: warn
          retention-days: 3

  orchestration_ci:
    runs-on: ubuntu-22.04
    timeout-minutes: 15
    env:
      AIRFLOW_HOME: /tmp/training-airflow-${{ github.run_id }}-${{ github.run_attempt }}
      AIRFLOW__CORE__LOAD_EXAMPLES: "False"
      AIRFLOW__CORE__UNIT_TEST_MODE: "True"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install Airflow environment
        run: |
          python -m pip install "apache-airflow==2.10.5" \
            --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt"
          python -m pip install "apache-airflow==2.10.5" "pytest==8.3.5"
          python -m pip check
      - name: Run orchestration checks
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p reports
          python -m pytest tests/orchestration -q --junitxml=reports/orchestration.xml
      - name: Verify orchestration evidence
        run: python -m ci.verify orchestration reports/orchestration.xml reports/orchestration.json
      - name: Upload orchestration receipt
        uses: actions/upload-artifact@v4
        with:
          name: orchestration-receipt-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/orchestration.json
          if-no-files-found: error
          retention-days: 3
      - name: Keep orchestration diagnostics
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: orchestration-diagnostics-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/orchestration.xml
          if-no-files-found: warn
          retention-days: 3

  ci_gate:
    if: always()
    needs: [dbt_ci, spark_ci, orchestration_ci]
    runs-on: ubuntu-22.04
    timeout-minutes: 5
    env:
      DBT_JOB: ${{ needs.dbt_ci.result }}
      SPARK_JOB: ${{ needs.spark_ci.result }}
      ORCHESTRATION_JOB: ${{ needs.orchestration_ci.result }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - uses: actions/download-artifact@v4
        with:
          pattern: "*-receipt-${{ github.run_id }}-${{ github.run_attempt }}"
          path: evidence
          merge-multiple: true
      - name: Require complete current evidence
        run: python -m ci.final_gate evidence
```

### 10.1. Cách đọc luồng trạng thái

Mỗi job engine đi qua:

```text
cài môi trường
  -> chạy bộ kiểm thử
  -> parser xác nhận độ phủ/kết quả
  -> tạo receipt
  -> upload receipt
```

Nếu bước chạy lỗi, bước parser mặc định không chạy, nên không có receipt PASS mới. Nếu parser lỗi, upload receipt không chạy. Bước diagnostics dùng always để giữ bằng chứng lỗi, nhưng không thay trạng thái thất bại của bước trước.

Cổng cuối yêu cầu cả trạng thái upstream lẫn nội dung receipt. Nếu upstream không thành công, cổng không được xem là đạt, kể cả một file receipt tồn tại. Nếu download thiếu artifact, bước đó hoặc việc đọc file ở final_gate sẽ làm kiểm tra không qua.

`if: always()` giúp job tổng hợp được xét sau các dependency ngay cả khi có lỗi theo ngữ nghĩa workflow, nhưng không phải bảo đảm một workflow bị dừng toàn bộ sẽ luôn tạo báo cáo hoàn chỉnh. Một lần bị hủy không phải lần kiểm tra đạt. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

### 10.2. Mạng PostgreSQL trong ví dụ

Job chạy trực tiếp trên runner, nên cổng PostgreSQL được map và profile dùng 127.0.0.1:5432. Nếu job chạy bên trong một container riêng, cách định danh host có thể dùng tên service trong mạng container thay vì localhost. Không sao chép cấu hình host giữa hai mô hình mà không xét mạng. [GitHub: PostgreSQL service containers](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers).

Health check giúp đợi service sẵn sàng trước các bước. `dbt debug` kiểm tra kết nối/profile; nó không thay cho data test.

### 10.3. Commit được kiểm tra trong pull request

Biến `GITHUB_SHA` mô tả commit mà workflow đang kiểm tra theo loại sự kiện. Với pull request, đó có thể là commit merge thử của nền tảng. Receipt trong bài gắn theo chính commit được checkout mặc định của workflow.

Nếu thay checkout để kiểm tra một ref khác, phải cập nhật cơ chế định danh để receipt mô tả commit thực sự được kiểm tra. Có thể ghi lại `git rev-parse HEAD` và đối chiếu với ngữ cảnh mong đợi. Không giữ receipt mang SHA A khi test thực tế chạy mã B.

Một lần retry từng job cũng cần chú ý run_attempt và artifact. Ví dụ yêu cầu đủ receipt của attempt hiện tại; rerun chỉ một phần mà giữ artifact cũ không được coi là một bộ bằng chứng mới đầy đủ. Có thể chọn chạy lại toàn workflow hoặc thiết kế chính sách tái sử dụng có kiểm chứng riêng.

## 11. Điều workflow này chưa tự làm

Bộ ví dụ chứng minh các thuộc tính cụ thể nếu được dựng và chạy thành công:

- Model dbt trên PostgreSQL có kết quả fixture đúng.
- Phép biến đổi Spark local có kết quả fixture đúng và schema cơ bản đúng.
- DAG nạp được, có cạnh và trigger rule đã định.
- Hàm gate từ chối một số trạng thái không đủ điều kiện.
- Cổng CI yêu cầu đầy đủ receipt của đúng ngữ cảnh.

Nó chưa thực hiện:

- Chạy DAG qua scheduler/executor.
- Gọi dbt hoặc Spark bằng operator Airflow thực.
- Kiểm tra XCom, connection hoặc remote executor.
- Ghi lakehouse, chạy merge, kiểm tra checkpoint/replay.
- Tương tác với dịch vụ sản xuất.
- Kiểm tra tải, skew hoặc phục hồi cluster.
- Deploy hoặc công bố dữ liệu.

Khi mở rộng, thêm ca ở đúng ranh giới. Ví dụ, sửa xcom_pull cần ca adapter hoặc task run; sửa writer cần dữ liệu đích có trạng thái; sửa package lock cần ca cài môi trường lạnh. Không kết luận vượt quá bằng chứng của job đang có.


## 12. Quản lý thời gian chạy, cache và phạm vi kiểm tra

### 12.1. Cache phụ thuộc, không cache bằng chứng đã đạt

Cache có thể giảm thời gian tải package hoặc khởi tạo môi trường, nhưng phải có khóa phù hợp:

- Hệ điều hành và kiến trúc.
- Phiên bản Python hoặc Java khi liên quan.
- Lock/constraints và phiên bản công cụ.
- Các thành phần native ảnh hưởng tương thích.

Không dùng cache để giữ `dbt/target`, receipt PASS hoặc kết quả test của commit cũ rồi coi là bằng chứng hiện tại. Cache đầu ra có thể là một kỹ thuật riêng trong hệ thống build có mô hình phụ thuộc chặt; ví dụ của bài không triển khai điều đó.

Một lần chạy “ấm” có thể che lỗi cài phụ thuộc hoặc thiếu file. Nên có cách chạy môi trường lạnh khi thay lock, image, runner hoặc cách đóng gói. Phân biệt lỗi cài môi trường với lỗi logic, nhưng cả hai đều ngăn việc kết luận bộ bắt buộc đã đạt.

### 12.2. Chạy chọn lọc phải giữ độ phủ

Với project lớn, chạy toàn bộ mọi thay đổi có thể tốn thời gian. Chọn lọc theo đồ thị hoặc file thay đổi có ích nếu có hợp đồng rõ.

| Thay đổi | Phạm vi cần xét |
|---|---|
| Model dbt | Model, kiểm tra trực tiếp và phần phụ thuộc bị ảnh hưởng |
| Macro dbt dùng chung | Các model/test sử dụng macro, không chỉ file vừa sửa |
| Hàm Spark | Các ca logic và writer/consumer liên quan nếu hợp đồng đổi |
| DAG | Import, đồ thị, policy và adapter/operator bị sửa |
| Fixture/oracle | Tất cả engine và parser dựa vào fixture |
| Gate hoặc workflow CI | Các nhánh thiếu/lỗi/skip và cơ chế artifact |
| Dependency/runner | Cài môi trường lạnh và các bộ liên quan |

Không chỉ dùng tên thư mục để kết luận ảnh hưởng. Một helper chung trong `pipeline/evidence.py` tác động cả test orchestration lẫn final_gate, dù nó không nằm trong thư mục DAG.

Nếu một bộ không áp dụng, trạng thái nên được giải thích theo chính sách đã định. Không cho phép “không thấy report” trở thành tín hiệu không áp dụng.

Ví dụ nhỏ chạy cả ba job cho mọi pull request để dễ kiểm chứng. Khi thêm điều kiện paths hoặc bộ chọn động, phải bổ sung một cách xác nhận rằng cổng tổng hợp vẫn chạy và hiểu đúng bộ bắt buộc của thay đổi đó.

### 12.3. Tối ưu có thể làm giảm bằng chứng

Một số tối ưu dễ gây hiểu nhầm:

- Chỉ parse dbt để thay cho build/data test.
- Giảm Spark test thành kiểm tra hàm trả về một DataFrame mà không gọi action.
- Mock toàn bộ operator rồi kết luận kết nối thật đúng.
- Dùng một database dùng chung đã có dữ liệu fixture từ lần trước.
- Bỏ ca rỗng hoặc biên để giảm vài giây.
- Chạy test với continue-on-error nhưng vẫn gắn nhãn bắt buộc.
- Upload mọi thư mục logs mà không xét nội dung nhạy cảm hoặc chi phí.

Spark thực thi nhiều phép biến đổi theo kiểu trì hoãn. Một test chỉ tạo kế hoạch có thể chưa chạm lỗi runtime; các ca ở bài gọi collect/count để buộc đánh giá dữ liệu.

Tối ưu nên bắt đầu bằng đo thời gian cài đặt, khởi động engine và từng nhóm test. Không bỏ oracle hoặc kiểm tra độ phủ chỉ vì một job đang chậm ở bước tải dependency.

## 13. Chính sách thất bại và thử lại

### 13.1. Phân loại lỗi để xử lý đúng

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Logic dữ liệu | Số tiền 0 bị REJECT | Sửa mã hoặc làm rõ hợp đồng |
| Lược đồ/hợp đồng | Đầu ra đổi Long thành Double | Xem thay đổi kiểu có được phép không |
| Điều phối | Thiếu cạnh gate → publication_plan | Sửa DAG và test cấu trúc |
| Hạ tầng tạm thời | Tải package bị gián đoạn | Có thể thử lại có giới hạn và giữ lần lỗi |
| Môi trường | Không có Java, dependency xung đột | Sửa cấu hình, không skip bộ bắt buộc |
| Bằng chứng | Thiếu JUnit, stale receipt | Sửa luồng báo cáo, không giả PASS |
| Không ổn định | Cùng commit, input nhưng kết quả lúc qua lúc trượt | Điều tra phụ thuộc ẩn hoặc race |

Thử lại một lỗi logic không làm kết quả sai trở thành đúng. Thử nhiều lần rồi chỉ giữ lần xanh có thể che lỗi không ổn định.

Nếu có chính sách retry hạ tầng, cần giới hạn số lần, ghi lý do và giữ lịch sử. Một bộ test bắt buộc chỉ được coi là qua theo chính sách đã công bố, không do lệnh shell bỏ qua lỗi.

### 13.2. Đừng biến skip thành thành công nghiệp vụ

Skip có thể hợp lý cho một ca không áp dụng trong một môi trường đã xác định. Nhưng phải phân biệt với:

- Thiếu Java nên skip mọi ca Spark.
- Không có credential nên skip ca tích hợp được tuyên bố bắt buộc.
- Không thu được test do đường dẫn sai.
- dbt bỏ qua model sau lỗi upstream.
- Job bị hủy khi có commit mới.
- Bộ chọn không tìm được node vì model bị đổi tên.

Trong fixture, không có skip được phép ở ba bộ bắt buộc. Parser từ chối JUnit skipped và dbt nonpass. Một bộ sản phẩm có quy định khác cần biểu diễn rõ ca nào được phép và vì sao.

### 13.3. Giữ bằng chứng khi lỗi

Artifact chẩn đoán có thể gồm:

| Công cụ | Bằng chứng có ích |
|---|---|
| dbt | Manifest, run_results, log đã kiểm soát |
| Spark | JUnit, lỗi thực thi, phiên bản Java/Spark, schema thực tế |
| Airflow | JUnit, import_errors, DAG/task id và policy được kiểm tra |
| CI | Commit, run/attempt, lệnh, exit code và trạng thái job |
| Gate | Các receipt nhận được và lý do từ chối |

Không cần in mọi biến môi trường hoặc file profile đã render. Artifact cũng là nơi dữ liệu có thể bị chia sẻ quá rộng. Với fixture giả lập, nguy cơ nội dung dữ liệu thấp hơn, nhưng workflow thật vẫn phải xem quyền truy cập, thời hạn lưu và phần log chứa truy vấn hoặc thông tin kết nối.

Một artifact diagnostics rỗng không nên che lỗi test. Trong workflow, if-no-files-found: warn chỉ áp dụng nơi thu thập chẩn đoán có thể chưa được tạo, còn receipt bắt buộc dùng error và vẫn được final_gate kiểm tra.

## 14. Kiểm tra chính cơ chế CI

CI là mã. Nếu sửa parser hoặc điều kiện gate, cần kiểm tra các trường hợp thất bại, không chỉ trường hợp xanh.

Một ma trận học tập có thể gồm:

| Đầu vào giả lập cho cơ chế CI | Kỳ vọng |
|---|---|
| Đủ ba receipt PASS đúng context và cả job success | Cổng đạt |
| Thiếu spark.json | Cổng thất bại |
| Spark job failure nhưng receipt PASS tồn tại | Cổng thất bại |
| Receipt commit cũ | Cổng thất bại |
| Run_attempt cũ trong cùng run_id | Cổng thất bại |
| Hai receipt cùng kind | Hàm validate_receipts từ chối |
| JUnit có 0 testcase | Parser từ chối |
| JUnit chỉ có ca khác, thiếu tên bắt buộc | Parser từ chối |
| JUnit có skipped | Parser từ chối theo fixture |
| dbt có test FAIL hoặc model SKIPPED | Parser từ chối |
| Manifest và run_results khác invocation | Parser từ chối |
| Thư mục report không có hoặc JSON/XML hỏng | Lệnh thất bại, không ghi receipt PASS |

Bảng là thiết kế ca kiểm thử, không phải báo cáo rằng các ca đã chạy. Với repository thật, có thể tạo report nhỏ giả lập cho parser và unit test cho gate. Không cần khởi động Spark để kiểm tra parser XML.

### 14.1. Lỗi ở pipeline shell

Đoạn sau có thể làm mất exit code của lệnh kiểm tra nếu shell không bật pipefail:

```bash
python -m pytest tests/spark | tee spark.log
```

Lệnh cuối của pipeline shell là tee; trạng thái chung có thể không phản ánh test lỗi theo cách bạn mong đợi. Nếu cần pipe để lưu log, dùng shell và thiết lập phù hợp:

```bash
set -euo pipefail
python -m pytest tests/spark | tee spark.log
```

Workflow chính tránh pipe và vẫn bật các lựa chọn rõ ràng ở các bước nhiều lệnh. Không thêm `|| true` hoặc `exit 0` vào lệnh bắt buộc để “giữ artifact”. Dùng bước thu thập diagnostics riêng với điều kiện chạy phù hợp.

### 14.2. Một lệnh thành công chưa chứng minh đủ tài nguyên

dbt có thể chạy thành công một tập chọn nhỏ hơn dự kiến. Pytest có thể chạy một ca chung trong khi ca biên bị đổi tên hoặc di chuyển. Đây là lý do parser kiểm tra định danh bắt buộc.

Tuy nhiên, parser không thể tự biết mọi hành vi cần được kiểm tra. Nếu xóa nội dung assert nhưng giữ nguyên tên test, báo cáo vẫn có thể PASS. Chất lượng của oracle và review thay đổi vẫn cần thiết.

Tương tự, receipt có manifest_id cố định nhưng file fixture đã bị sửa sẽ cần review hợp đồng. Một hệ thống chặt hơn có thể lưu checksum của input/oracle và phiên bản chính sách trong receipt, rồi đối chiếu với một định nghĩa đã được bảo vệ. Checksum chỉ cho biết nội dung khớp một định danh; nó không chứng minh nội dung đó đúng nghiệp vụ.

## 15. Bài tập thực hành

Các bài tập dùng repository và fixture giả lập trong bài. Không cần truy cập GitHub, database hoặc cluster để giải. Nếu thực hành chạy mã, dùng môi trường riêng và các phiên bản được kiểm chứng cho môi trường đó.

### Bài 1. Chọn lớp kiểm thử

Một pull request có các thay đổi độc lập:

- A: đổi `between(0, 10000)` thành `between(1, 10000)` trong Spark.
- B: bỏ cạnh quality_gate → publication_plan.
- C: đổi dbt profile sang sai port.
- D: đổi script thu JUnit để không kiểm tra skipped.
- E: sửa writer ghi Delta bằng MERGE.

Hãy chỉ ra job/ca của bài có thể phát hiện A–D. Với E, nêu vì sao bộ hiện tại chưa đủ và cần loại ca nào. Có nên tăng số dòng fixture để thay thế ca writer không?

### Bài 2. Đọc oracle và count

Với CSV bảy dòng:

1. Liệt kê các đơn ACCEPT và REJECT.
2. Giải thích vai trò O01, O02, O05 và O06.
3. Nếu Spark bỏ O06 khỏi đầu ra, phép kiểm tra nào phát hiện?
4. Nếu dbt trả O01 hai lần và thiếu O07, count vẫn là bảy. Test EXCEPT ALL có phát hiện không?
5. Vì sao chỉ so kết quả dbt với Spark chưa đủ?

### Bài 3. Lệnh lỗi nhưng CI xanh

Một bước CI:

```bash
python -m pytest tests/spark -q | tee result.log
echo "done"
```

Người viết thêm continue-on-error để bước upload artifact luôn chạy.

Hãy nêu hai cơ chế che lỗi. Viết lại cách tổ chức bước chạy và bước diagnostics ở mức nguyên tắc. Có nên cho parser tạo receipt nếu JUnit không tồn tại không?

### Bài 4. Thiếu và cũ trong receipt

Cổng nhận các dữ kiện:

| Job | Trạng thái job | Receipt |
|---|---|---|
| dbt | success | PASS, commit hiện tại, run hiện tại, attempt 2 |
| Spark | success | PASS, commit hiện tại, run hiện tại, attempt 1 |
| Orchestration | skipped | Không có |

Workflow hiện tại là attempt 2.

Hãy xác định cổng có được qua không và chỉ ra từng lý do. Nếu chỉ rerun job dbt, có đủ để tạo bộ bằng chứng attempt 2 theo chính sách của ví dụ không? Đề xuất cách xử lý phù hợp.

### Bài 5. Phân biệt các mức kiểm thử Airflow

Bộ test đã xác nhận DagBag không có import_errors, các cạnh đúng và validate_receipts từ chối receipt FAIL.

Hãy cho biết những điều nào đã được chứng minh và những điều nào chưa:

- DAG có thể được import.
- Scheduler thật đã lập lịch thành công.
- xcom_pull dùng đúng task_id.
- Gate logic thuần từ chối FAIL.
- PythonOperator chạy được với cấu hình connection thật.
- publication_plan có all_success.

Đề xuất hai ca bổ sung cho một thay đổi ở hàm validate_from_xcom.

### Bài 6. Cô lập môi trường và cache

Một đội cài Airflow, dbt và PySpark vào cùng environment, dùng schema cố định ci và cache toàn bộ thư mục target/reports.

Hãy nêu ba loại rủi ro có thể xảy ra. Thiết kế lại phạm vi môi trường, schema, thư mục và cache. Vì sao pip check và một commit SHA trong receipt vẫn chưa đủ nếu report được lấy từ cache cũ?

### Bài 7. Thiết kế kiểm tra parser

Bạn có thể tạo JUnit hoặc JSON nhỏ giả lập mà không khởi động engine.

Hãy mô tả ca đầu vào và kỳ vọng cho:

1. JUnit không có testcase.
2. JUnit có ba ca nhưng thiếu test_empty_input_keeps_schema.
3. JUnit có đủ ca, một ca skipped.
4. dbt có đúng số tài nguyên nhưng test exact_classification là FAIL.
5. dbt manifest và run_results khác invocation.
6. Có hai receipt kind=spark.

Vì sao “đúng số tài nguyên” khác “đúng danh tính và kết quả”?

### Bài 8. Báo cáo kết quả và mở rộng CI

Một nhóm dựng các đoạn mã của bài và chạy thành công ba job cùng cổng. Sau đó họ viết:

> Pipeline sản xuất đã được kiểm thử end-to-end, có exactly-once và sẵn sàng deploy.

Hãy sửa kết luận cho đúng phạm vi. Nêu ít nhất bốn phần cần bổ sung nếu mục tiêu thật là một DAG chạy dbt và Spark, ghi lakehouse rồi công bố dữ liệu. Phân biệt kiểm tra bắt buộc trước merge với kiểm tra tích hợp định kỳ hoặc kiểm tra theo thay đổi.

## 16. Đáp án và hướng dẫn giải

### Đáp án bài 1

- A bị phát hiện bởi test_fixture_matches_expected vì O01 có số tiền 0 phải ACCEPT. Ca phân vùng cũng dùng cùng oracle nên có thể phát hiện.
- B bị phát hiện bởi test_graph_and_policy vì danh sách cạnh phải khớp chính xác.
- C làm dbt debug hoặc build không kết nối đúng service; job không tạo receipt mới.
- D cần ca kiểm thử parser với một testcase skipped. Bộ test dữ liệu thông thường có thể không phát hiện nếu không có skip trong lần đó.
- E chưa được kiểm tra bởi hàm classify_orders và DataFrame local. Cần ca writer trên đích kiểm thử, có trạng thái ban đầu, ghi lần đầu, chạy lại, bản cũ/phiên bản mới và lỗi tại ranh giới commit theo hợp đồng.

Tăng số dòng không làm test thuần DataFrame đi qua writer. Cần đặt ca tại đúng ranh giới ghi.

### Đáp án bài 2

ACCEPT: O01, O02, O07. REJECT: O03, O04, O05, O06.

O01 bảo vệ biên dưới bao gồm 0. O02 bảo vệ biên trên bao gồm 10.000. O05 kiểm tra khách hàng NULL. O06 kiểm tra số tiền NULL và yêu cầu vẫn giữ dòng trong đầu ra.

Nếu Spark bỏ O06, so Counter với oracle sẽ thấy thiếu tuple; count=7 cũng phát hiện nhưng không đủ để chẩn đoán riêng mọi loại lỗi.

Nếu dbt nhân O01 và thiếu O07, EXCEPT ALL tìm O07 ở phía MISSING và bản O01 thừa ở phía UNEXPECTED. Count bằng nhau không che được sai khác đa tập.

Hai engine có thể cùng dùng sai ngưỡng hoặc cùng bỏ NULL. So với oracle độc lập theo hợp đồng là điểm neo; việc hai implementation giống nhau chỉ là một bằng chứng bổ sung.

### Đáp án bài 3

Hai cơ chế che lỗi là pipeline shell không giữ trạng thái pytest theo ý định và continue-on-error cho phép bước lỗi không chặn job theo cách được cấu hình. Lệnh echo cuối cũng có thể làm một script không dừng sớm trông như hoàn tất bình thường.

Tổ chức phù hợp:

- Bước chạy test bật chế độ shell xử lý lỗi phù hợp, không continue-on-error cho bộ bắt buộc.
- Nếu dùng tee, bật pipefail.
- Bước parser chỉ chạy sau lệnh test thành công và xác nhận báo cáo đầy đủ.
- Bước diagnostics dùng điều kiện always riêng để giữ log/JUnit cả khi lỗi.
- Receipt chỉ được upload khi parser thành công.

Không có JUnit thì parser phải thất bại, không tạo PASS. Có thể giữ một báo cáo chẩn đoán rằng thiếu bằng chứng, nhưng không đổi nó thành receipt PASS.

### Đáp án bài 4

Cổng không qua:

- Spark receipt thuộc attempt 1, không khớp attempt 2.
- Orchestration job bị skipped, không bằng success.
- Thiếu receipt orchestration bắt buộc.

Chỉ rerun dbt không tạo đủ bằng chứng mới theo chính sách chặt của ví dụ. Có thể chạy lại toàn workflow để cả ba job tạo receipt attempt hiện tại.

Một hệ thống khác có thể tái sử dụng kết quả của cùng commit theo chính sách rõ, nhưng phải chứng minh input, môi trường, fixture và phạm vi vẫn đúng, rồi ghi nguồn gốc tái sử dụng. Ví dụ hiện tại không triển khai chính sách đó nên không tự chấp nhận artifact cũ.

### Đáp án bài 5

Đã được chứng minh trong phạm vi bộ test:

- DAG được DagBag nạp không có lỗi import.
- Gate logic thuần từ chối trạng thái FAIL của dữ kiện được kiểm tra.
- publication_plan có trigger rule all_success theo test cấu trúc.

Chưa được chứng minh:

- Scheduler/executor thật đã chạy một DAG run.
- Adapter xcom_pull dùng đúng task_id và truyền đúng dữ liệu.
- PythonOperator thực thi được với các dependency/connection ngoài.
- Hành vi XCom backend thực tế.

Hai ca bổ sung cho validate_from_xcom:

1. Dùng ti giả ghi nhận các task_id được pull, trả hai receipt đúng và dag_run.conf đúng; xác nhận verdict ready và context.
2. Trả thiếu một receipt, receipt cũ hoặc conf thiếu; xác nhận callable thất bại và không tạo verdict ready.

Nếu thay đổi liên quan cơ chế task instance hoặc XCom thực, thêm ca tích hợp chạy task/DAG trong Airflow kiểm thử. Mock adapter chỉ chứng minh tương tác được mô phỏng.

### Đáp án bài 6

Rủi ro:

- Dependency của ba công cụ kéo hoặc hạ phiên bản lẫn nhau, làm môi trường khó tái tạo.
- Schema cố định khiến các lần CI ghi đè hoặc đọc dữ liệu của nhau.
- Target/reports cũ làm parser đọc bằng chứng không thuộc lần chạy hiện tại.

Thiết kế lại:

- Ba job/environment độc lập; pin và kiểm tra dependency từng bộ.
- PostgreSQL service tạm hoặc schema có run/attempt cùng quyền chỉ cho CI.
- Thư mục report/target của lần chạy hiện tại, được tạo mới.
- Spark warehouse và Airflow home riêng.
- Cache package theo lock/constraints/runtime; không cache receipt và kết quả đã đạt như bằng chứng hiện tại.

pip check không xác nhận report đã được tạo mới hoặc logic đã chạy. SHA trong receipt có thể được ghi từ biến môi trường hiện tại dù parser vô tình đọc báo cáo cũ. Cần bảo đảm nguồn artifact mới, định danh invocation và chuỗi thực thi thành công trước khi tạo receipt.

### Đáp án bài 7

| Ca | Đầu vào giả lập | Kỳ vọng |
|---|---|---|
| 1 | XML hợp lệ nhưng không có testcase | Từ chối |
| 2 | Có ba tên khác, thiếu tên bắt buộc | Từ chối |
| 3 | Đủ tên nhưng có phần tử skipped | Từ chối theo fixture |
| 4 | Năm tài nguyên đúng ID, oracle test status=fail | Từ chối |
| 5 | Metadata invocation_id khác nhau | Từ chối |
| 6 | Hai receipt spark trong cùng list | validate_receipts từ chối |

Có thể giữ đúng count bằng cách thay một ca bắt buộc bằng ca khác, hoặc có đủ tài nguyên nhưng một tài nguyên bị skip. Độ phủ cần danh tính, kết quả và ngữ cảnh, không chỉ số lượng.

Nên có cả ca dương đúng định dạng để xác nhận parser không từ chối mọi đầu vào. Một parser luôn ném lỗi có thể qua mọi test tiêu cực nhưng không dùng được.

### Đáp án bài 8

Một kết luận phù hợp:

> CI đã xác nhận fixture của model dbt trên PostgreSQL, phép biến đổi Spark local, cấu trúc DAG và logic gate trong phạm vi các ca được cấu hình. Ba receipt của đúng commit/run/attempt đã được kiểm tra. Chưa có bằng chứng cho chạy pipeline sản xuất end-to-end, writer lakehouse, replay hoặc triển khai.

Các phần cần bổ sung có thể gồm:

- Ca operator/adapter Airflow gọi đúng lệnh, tham số, cửa sổ và namespace.
- Chạy scheduler/executor và XCom/metadata backend trong môi trường kiểm thử.
- Writer lakehouse với merge, khóa, chạy lại và lỗi trước/sau commit.
- Đối soát đầu vào–đầu ra, replay và phục hồi checkpoint.
- Cổng công bố kiểm tra phiên bản ứng viên, tính nhất quán giữa bảng và dữ liệu ngoài phạm vi.
- Kiểm tra quyền, catalog/object storage và dependency runtime ở môi trường tích hợp.
- Kiểm tra tải/skew hoặc hạn tài nguyên khi thay đổi có ảnh hưởng.
- Tác động ngoài có khóa chống trùng nếu pipeline phát yêu cầu hoặc thông báo.

Các ca logic nhanh và gate độ đầy đủ phù hợp làm kiểm tra bắt buộc trước merge. Ca tích hợp tốn tài nguyên có thể chạy theo thay đổi, trên môi trường thử hoặc định kỳ theo chính sách. Một ca bắt buộc cho việc phát hành không được bỏ chỉ vì nó không chạy ở mọi pull request; cần điều kiện quyết định rõ cho thời điểm phát hành.

## 17. Tự đối chiếu trước khi dùng CI làm điều kiện tích hợp

Bạn nên có thể trả lời:

- Mỗi job đang chứng minh lớp nào của pipeline?
- Fixture có biên, NULL, đầu vào rỗng và oracle độc lập không?
- dbt thực sự chạy model/test hay chỉ parse?
- Spark test có action và kiểm tra dữ liệu/schema cần thiết không?
- DAG test có kiểm tra cạnh, trigger rule và adapter bị thay đổi không?
- Bộ bắt buộc có thể bị skip, chọn rỗng hoặc che exit code không?
- Artifact có thuộc đúng commit/run/attempt và invocation không?
- Cache có vô tình mang kết quả cũ vào lần chạy mới không?
- Môi trường và tài nguyên của các lần CI có được cô lập không?
- Kết luận cuối có nêu đúng các tích hợp và hành vi phục hồi chưa được kiểm tra không?

Một CI hữu ích biến mỗi thay đổi thành bộ bằng chứng có thể đọc và truy vết. Khi kết quả dữ liệu, chính sách điều phối và độ đầy đủ của báo cáo cùng được xác nhận, tín hiệu đạt mới có cơ sở để hỗ trợ quyết định tích hợp tiếp theo.
