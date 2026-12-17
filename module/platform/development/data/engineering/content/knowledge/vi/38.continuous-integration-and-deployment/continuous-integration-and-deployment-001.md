# Thiết kế pipeline CI cho SQL, dbt, Spark và cấu hình điều phối

Một thay đổi nhỏ trong kho dữ liệu có thể làm hỏng nhiều hệ thống cùng lúc: truy vấn SQL đổi tên cột, mô hình dbt vẫn tham chiếu tên cũ, phép biến đổi Spark xử lý thiếu trường hợp null và DAG điều phối chạy task tổng hợp trước khi dữ liệu nguồn sẵn sàng. Chạy thủ công từng thành phần trên máy lập trình viên khó phát hiện đầy đủ các lỗi này, nhất là khi nhiều nhóm cùng sửa mã.

**Continuous Integration (CI – tích hợp liên tục)** là quy trình tự động kiểm tra thay đổi khi mã được đẩy lên repository hoặc mở pull request/merge request. Với **Data Engineering**, một pipeline CI hiệu quả phải kiểm tra được **SQL, dbt, Spark, cấu hình điều phối và các ràng buộc dữ liệu**, đồng thời cung cấp kết quả đủ rõ để quyết định có cho phép hợp nhất thay đổi hay không.

Bài học thuộc chương **CI và triển khai** của module **DATA_ENGINEERING**, gắn với thiết kế kho dữ liệu/lakehouse, luồng xử lý theo lô hoặc thời gian thực và vận hành DataOps. Phạm vi ở đây là **thiết kế và kiểm thử pipeline CI**; triển khai lên môi trường production là bước tiếp theo được kiểm soát bởi quy trình **Continuous Delivery/Deployment (CD)**.

## 1. Mục tiêu học tập và phạm vi CI

Sau bài này, bạn có thể:

1. Phân rã CI thành các cổng kiểm tra nhanh, kiểm thử logic và kiểm thử tích hợp có dữ liệu.
2. Chọn công cụ và cách kiểm chứng phù hợp cho SQL thuần, mô hình dbt, code Spark và cấu hình Airflow/bộ điều phối.
3. Thiết kế cách ly dữ liệu, môi trường, thông tin xác thực và kết quả chạy CI.
4. Xây quy trình phản hồi trên pull request với tiêu chí PASS/FAIL và bằng chứng rõ ràng.
5. Nhận diện các lỗi mà lint, compile hoặc unit test **không đủ** để phát hiện.

| Khái niệm | Ý nghĩa trong dự án dữ liệu |
| --- | --- |
| **CI** | Tự động kiểm tra mỗi thay đổi mã/cấu hình trước khi tích hợp vào nhánh chung. |
| **CD** | Đóng gói, phát hành và triển khai kết quả đã được kiểm tra theo chính sách môi trường; mức tự động có thể khác nhau. |
| **Static check** | Lint, format, phân tích cú pháp, kiểm tra cấu trúc mà không nhất thiết thực thi trên dữ liệu thật. |
| **Unit test** | Kiểm tra một hàm, phép biến đổi hoặc quy tắc nghiệp vụ trên tập dữ liệu nhỏ, kiểm soát được. |
| **Integration test** | Kiểm tra nhiều thành phần phối hợp, ví dụ dbt với warehouse hoặc Spark với định dạng bảng lakehouse. |
| **Data quality gate** | Điều kiện chất lượng dữ liệu phải đạt trước khi chấp nhận một kết quả hoặc công bố dữ liệu. |
| **Merge gate** | Nhóm điều kiện bắt buộc để PR/MR được hợp nhất, gồm check tự động và review theo chính sách. |

CI chạy **thành công** chỉ chứng minh các kiểm tra được cấu hình đã đạt trên phiên bản mã, môi trường và dữ liệu được thử. Nó **không tự chứng minh** dữ liệu production đúng mọi nghiệp vụ, pipeline chắc chắn đúng giờ hoặc một thay đổi không ảnh hưởng consumer chưa được kiểm kê.

## 2. Từ một thay đổi đến các lớp kiểm chứng

Một kiến trúc CI điển hình:

~~~mermaid
flowchart TD
    A["Push commit / tạo PR"] --> B["Kiểm tra phạm vi thay đổi và dependency"]
    B --> C["Fast checks: format, lint, cú pháp, cấu hình"]
    C --> D{"Fast checks đạt?"}
    D -- "Không" --> E["Báo lỗi, dừng các bước phụ thuộc"]
    D -- "Có" --> F["Unit tests: SQL logic, Spark, helper functions"]
    F --> G["dbt parse/compile và DAG import/validation"]
    G --> H{"Checks đạt?"}
    H -- "Không" --> E
    H -- "Có" --> I["Integration: build trong schema cô lập"]
    I --> J["Data tests, đối soát, kiểm tra consumer"]
    J --> K{"Gate và review đạt?"}
    K -- "Không" --> E
    K -- "Có" --> L["Cho phép merge; lưu artifact và bằng chứng"]
    L -. "Bước CD riêng" .-> M["Triển khai và kiểm tra sau phát hành"]
~~~

Tổ chức các bước theo chi phí và phản hồi:

- **Nhanh và độc lập**: format, lint, validate YAML/JSON, kiểm tra cấu trúc tệp, parse SQL; nên chạy thường xuyên trên mọi PR.
- **Có logic nhưng ít phụ thuộc ngoài**: unit test PySpark local, test Python helpers, kiểm tra toán học và các trường hợp biên.
- **Cần dependency của framework**: dbt parse/compile, DAG import, kiểm tra tham chiếu, kiểm tra phiên bản package.
- **Cần môi trường dữ liệu**: dbt build, truy vấn warehouse, Spark integration, đối soát hợp đồng/schema/quality; có thể chạy trên môi trường tạm hoặc nhánh bảo vệ theo điều kiện.

Tùy độ phức tạp, nhiều job có thể chạy **song song**. Tuy nhiên **job dùng cùng schema/test data** phải được cô lập để không ghi đè nhau; job cần artifact từ bước trước phải có dependency rõ ràng.

### 2.1. CI cho pull request khác CI trên nhánh chính

| Thời điểm | Kiểm tra khuyến nghị | Điều cần hạn chế |
| --- | --- | --- |
| PR/MR | Lint, unit test, dbt parse/compile, DAG validation, integration an toàn với fixture. | Không ghi production, không đưa secret production vào runner không đáng tin. |
| Sau merge vào nhánh chính | Chạy lại bộ bắt buộc trên chính commit được hợp nhất; đóng gói artifact có phiên bản. | Không giả định kết quả CI của commit PR là kết quả của merge commit khác nội dung. |
| Trước CD production | Kiểm tra artifact, quyền, cấu hình môi trường, kế hoạch migration/backfill và điều kiện triển khai. | Không coi toàn bộ CD là một phần mặc định của CI. |
| Sau deploy | Smoke test, freshness, data quality, lineage/run metadata và theo dõi rollback. | Không bỏ qua lỗi dữ liệu chỉ vì triển khai code thành công. |

Các nhánh có thay đổi từ người đóng góp bên ngoài không nên được tự động nhận thông tin xác thực nhạy cảm. Nếu cần kiểm thử với warehouse thật, tổ chức phải xác định **nguồn PR đáng tin**, quyền runner và phạm vi dữ liệu trước khi cấp credential.

## 3. Thiết kế repository để CI biết phải kiểm tra gì

Một ví dụ bố trí mã của một sản phẩm dữ liệu về doanh thu:

~~~text
revenue-data-platform/
├── sql/
│   ├── transforms/
│   │   └── eligible_orders.sql
│   └── tests/
│       └── no_duplicate_order_key.sql
├── dbt/
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/
│   │   └── marts/
│   └── tests/
├── spark/
│   └── revenue_job.py
├── dags/
│   └── daily_revenue.py
├── config/
│   └── daily_revenue.yml
├── tests/
│   ├── spark/
│   │   └── test_revenue_job.py
│   ├── orchestration/
│   │   └── test_dag_import.py
│   └── config/
│       └── test_pipeline_config.py
├── ci/
│   ├── profiles/
│   └── validate_configs.py
└── requirements-ci.txt
~~~

**Đây là cấu trúc minh họa.** Trên dự án thật, tên thư mục, adapter dbt, orchestration tool, cấu hình profile và cách chia repository có thể khác. Một pipeline CI có thể dùng GitHub Actions, GitLab CI, Jenkins hoặc nền tảng tương đương.

Nên phân biệt ba loại thông tin:

1. **Mã được kiểm tra**: SQL, Python, YAML, cấu hình framework, khai báo dependency.
2. **Dữ liệu thử**: fixture tổng hợp nhỏ, không chứa dữ liệu khách hàng thật, có expected output rõ ràng.
3. **Bằng chứng CI**: log, kết quả test, bản compiled SQL, manifest dbt và artifact có thời hạn lưu; không chứa secret.

Các dependency quan trọng như Python packages, dbt adapter, Spark/Java, SQL dialect và phiên bản orchestrator cần được **pin hoặc quản lý theo lock/constraints phù hợp** để tránh runner hôm nay cho kết quả khác runner hôm sau chỉ vì cập nhật thư viện.

## 4. Kiểm tra SQL: từ cú pháp đến kết quả nghiệp vụ

SQL có thể hợp lệ về cú pháp nhưng vẫn sai logic. Vì vậy hãy chia kiểm tra thành nhiều mức:

| Mức | Ví dụ | Không chứng minh được |
| --- | --- | --- |
| **Format/lint** | Quy ước viết tên, dấu phẩy, indentation, các biểu thức dễ gây hiểu lầm. | Không chứng minh truy vấn trả kết quả đúng. |
| **Parse/dialect** | SQL biên dịch hoặc được engine nhận với đúng dialect. | Không chứng minh schema/permission/dữ liệu thật đáp ứng. |
| **Compile/plan** | Truy vấn tham chiếu được bảng/cột; EXPLAIN hợp lệ trong môi trường phù hợp. | Có thể không phát hiện nhân bản ghi do join. |
| **Unit/fixture** | Dữ liệu nhỏ có kết quả kỳ vọng, gồm null/trùng/missing keys. | Không bảo đảm hiệu năng hay dữ liệu lớn trong production. |
| **Integration/quality** | Chạy trên schema cô lập, kiểm tra khóa, completeness, aggregate, lineage. | Không thay cho giám sát sau triển khai. |

### 4.1. Ví dụ lỗi join làm nhân doanh thu

Giả sử **orders** có một đơn **O101** trị giá **500.000 VND**, còn bảng **customers** xuất hiện hai dòng cho cùng **customer_id = C01**. Truy vấn:

~~~sql
SELECT SUM(o.amount_vnd) AS revenue_vnd
FROM staging.orders AS o
JOIN staging.customers AS c
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

SQL có thể parse và chạy thành công, nhưng kết quả là **1.000.000 VND** thay vì **500.000 VND** vì join nhân đôi hàng. Bộ test phải kiểm tra **độ chi tiết (grain)**, khóa duy nhất của bảng đối chiếu hoặc quy tắc chọn bản ghi khách hàng có hiệu lực.

Một singular data-quality test đơn giản để tìm khóa trùng:

~~~sql
-- Truy vấn trả về hàng có vấn đề; không nên trả dòng nào.
SELECT customer_id, COUNT(*) AS n
FROM staging.customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

Nếu bảng khách hàng cố ý lưu lịch sử SCD Type 2 thì uniqueness theo **customer_id** đơn thuần không phải quy tắc phù hợp. Khi đó cần test về **khoảng thời gian hiệu lực không chồng lấn** và join theo thời điểm của đơn hàng. **Kiểm thử phải bám ngữ nghĩa dữ liệu, không chỉ sự tiện lợi của một câu SQL.**

### 4.2. Lint với đúng dialect và templater

Các lệnh minh họa:

~~~bash
# SQL thuần; thay dialect cho phù hợp engine đang dùng.
sqlfluff lint sql/ --dialect postgres

# Nếu mô hình chứa Jinja/ref/source của dbt, cần cấu hình
# SQLFluff dbt templater, dbt profile và dependencies tương ứng.
sqlfluff lint dbt/models/ --templater dbt
~~~

Lệnh cho dbt chỉ dùng được khi **SQLFluff dbt templater được cài và cấu hình** cùng dbt project/profile phù hợp. Không dùng một dialect mặc định cho SQL chạy trên Spark SQL, Snowflake, BigQuery hoặc engine khác. CI nên lưu log chỉ ra **tệp và dòng lỗi** để người sửa PR xử lý nhanh.

Một số truy vấn SQL động/UDF/templating phức tạp không thể xác thực đầy đủ bằng static parser; hãy thêm integration test trên engine đích.

## 5. Kiểm tra dbt: dự án, đồ thị phụ thuộc, model và data tests

dbt hỗ trợ quản lý các model SQL và phụ thuộc qua **ref()**, **source()**, package và manifest. CI có thể kiểm tra:

- **Project validity:** file cấu hình, packages, model references, macros và khả năng parse/compile.
- **Schema contracts:** các cột/kiểu đầu ra đã cam kết khi model và adapter hỗ trợ; việc thực thi constraints tùy adapter và materialization.
- **Data tests:** uniqueness, not_null, relationships, accepted_values, và singular tests do dự án định nghĩa.
- **Business assertions:** tổng đối soát, logic trạng thái, cách xử lý tiền/tỷ giá và dữ liệu đến muộn.
- **Impact:** các model downstream phụ thuộc vào model được sửa, dựa trên graph/manifest chứ không chỉ tên tệp thay đổi.

### 5.1. Lệnh CI thường dùng

~~~bash
# Lấy dependency đã khai báo và khóa phiên bản theo quy trình dự án.
dbt deps --project-dir dbt

# Kiểm tra tính hợp lệ của đồ thị dự án và tham chiếu.
dbt parse --project-dir dbt --profiles-dir ci/profiles --target ci

# Biên dịch SQL/model với target CI phù hợp.
dbt compile --project-dir dbt --profiles-dir ci/profiles --target ci

# Chạy model và data tests trong môi trường warehouse cô lập.
dbt build --project-dir dbt --profiles-dir ci/profiles --target ci \
  --select +fct_revenue_daily
~~~

**Lưu ý:** target **ci** và profile phải được cấu hình thực sự trong dự án; lệnh **compile/build** có thể cần quyền kết nối warehouse, tùy adapter và macro. **dbt parse** kiểm tra cấu trúc/đồ thị; **dbt build** thực sự chạy phần được chọn và có thể tạo/ghi bảng. Vì vậy, chỉ chạy **build** trên schema/dataset kiểm thử do CI sở hữu, với credential có quyền tối thiểu.

Ký hiệu **+fct_revenue_daily** chọn model cùng các node upstream theo cú pháp selection của dbt. Ở dự án lớn, có thể tối ưu bằng **state selection/defer** khi có manifest tham chiếu đáng tin và môi trường dữ liệu phù hợp. Cần hiểu **các node không được build trong PR vẫn là phần chưa được kiểm chứng đầy đủ**; tối ưu thời gian không được khiến thay đổi upstream quan trọng bị bỏ kiểm tra.

### 5.2. Ví dụ khai báo tests

~~~yaml
# dbt/models/marts/fct_revenue_daily.yml
version: 2
models:
  - name: fct_revenue_daily
    description: "Doanh thu theo ngày kinh doanh, đơn vị VND."
    columns:
      - name: business_date
        description: "Ngày kinh doanh theo giờ Việt Nam."
        data_tests:
          - not_null
          - unique
      - name: revenue_vnd
        description: "Tổng tiền đơn PAID theo định nghĩa doanh thu đã chốt."
        data_tests:
          - not_null
~~~

Ví dụ trên giả định **fct_revenue_daily có đúng một hàng cho mỗi business_date**. Nếu model thực tế nhóm theo cả quốc gia, uniqueness của **business_date** sẽ sai; cần test **khóa tổ hợp (business_date, country_code)** bằng giải pháp phù hợp (custom singular test hoặc package có kiểm soát phiên bản).

Khi thay đổi nghĩa **revenue_vnd**, test **not_null** vẫn có thể xanh dù số tiền sai. Nên bổ sung fixture/đối soát bằng ví dụ nghiệp vụ và xem đây là thay đổi có thể ảnh hưởng đến data contract.

## 6. Kiểm tra Spark: unit test cục bộ trước khi chạy trên cụm

PySpark có thể được kiểm thử bằng **SparkSession chạy local** với dữ liệu giả lập nhỏ. CI kiểm tra code Python, phép biến đổi DataFrame, xử lý null, join, schema và tính ổn định trước khi đưa job lên cluster.

Ví dụ phép biến đổi tổng doanh thu:

~~~python
# spark/revenue_job.py
from pyspark.sql import DataFrame, functions as F

def paid_revenue_by_date(orders: DataFrame) -> DataFrame:
    return (
        orders
        .filter(F.col("status") == "PAID")
        .groupBy("business_date")
        .agg(F.sum("amount_vnd").alias("revenue_vnd"))
    )
~~~

Test bằng dữ liệu tổng hợp; cột tiền ở ví dụ này có kiểu **long** chứa số VND nguyên:

~~~python
# tests/spark/test_revenue_job.py
import pytest
from pyspark.sql import SparkSession
from spark.revenue_job import paid_revenue_by_date

@pytest.fixture(scope="session")
def spark():
    session = (
        SparkSession.builder
        .master("local[2]")
        .appName("revenue-ci-test")
        .getOrCreate()
    )
    yield session
    session.stop()

def test_only_paid_orders_are_aggregated(spark):
    orders = spark.createDataFrame(
        [
            ("2026-12-15", "PAID", 500_000),
            ("2026-12-15", "PAID", 300_000),
            ("2026-12-15", "CANCELLED", 200_000),
            ("2026-12-16", "PAID", 100_000),
        ],
        "business_date string, status string, amount_vnd long",
    )
    result = paid_revenue_by_date(orders)
    actual = {
        row["business_date"]: row["revenue_vnd"]
        for row in result.collect()
    }
    assert actual == {
        "2026-12-15": 800_000,
        "2026-12-16": 100_000,
    }
~~~

Để test chạy được, cấu trúc Python package/import path phải phù hợp repository, môi trường CI cần có **PySpark và Java phiên bản tương thích**. Khi triển khai thật, cần nhất quán Python/Spark version với môi trường chạy trên cluster.

Các ca test tiếp theo nên bao gồm:

- **NULL và dữ liệu không hợp lệ**: trạng thái rỗng, số tiền thiếu, kiểu dữ liệu thay đổi.
- **Join và duplicate**: cùng khóa xuất hiện nhiều lần, kiểm tra nguy cơ nhân dòng.
- **Idempotency**: chạy lại cùng input không làm số liệu đầu ra tăng bất thường.
- **Thời gian**: đổi múi giờ UTC sang ngày kinh doanh, trường hợp sát nửa đêm và dữ liệu tới muộn.
- **Schema/data contract**: kiểu decimal/precision, tên cột, tính tương thích khi thêm cột.

Unit test **local** không chứng minh job có thể chạy đủ bộ nhớ, tương thích runtime/JAR trên cluster hoặc đạt hiệu năng với hàng tỷ bản ghi. Nên có **integration test riêng** trên môi trường Spark đại diện và test I/O với định dạng bảng đích (Delta/Iceberg hoặc hệ thống đang sử dụng) theo phạm vi rủi ro.

## 7. Kiểm tra cấu hình điều phối: không chỉ parse được DAG

Một DAG có thể được import thành công nhưng vẫn có lỗi lịch chạy, phụ thuộc, retry hoặc phân quyền kết nối. Với Airflow, kiểm tra thường bao gồm:

1. **DAG import** không phát sinh exception và không chạy thao tác có side effect lúc import module.
2. **DAG ID/task ID** không trùng, các task cần thiết có mặt, dependency đúng chiều và không tạo chu trình.
3. **Lịch chạy/timezone** phù hợp cam kết dữ liệu; có chiến lược cho catchup, start_date và backfill.
4. **Retries, timeout, SLA/cảnh báo** được định nghĩa theo yêu cầu thực tế; tránh retry gây ghi trùng dữ liệu.
5. **Connection/secret** được tham chiếu bằng tên cấu hình hợp lệ, không hardcode credential.
6. **Nhánh lỗi** có xử lý, không publish mart khi job chuẩn hóa hoặc kiểm tra dữ liệu chưa đạt.

### 7.1. Ví dụ test DAG import

~~~python
# tests/orchestration/test_dag_import.py
from airflow.models import DagBag

def test_dags_import_without_errors():
    bag = DagBag(dag_folder="dags", include_examples=False)
    assert not bag.import_errors, bag.import_errors
    assert "daily_revenue" in bag.dags

def test_daily_revenue_has_required_tasks():
    bag = DagBag(dag_folder="dags", include_examples=False)
    dag = bag.get_dag("daily_revenue")
    assert dag is not None
    expected = {"ingest_orders", "validate_orders", "build_revenue"}
    assert expected.issubset(set(dag.task_ids))

    ingest = dag.get_task("ingest_orders")
    validate = dag.get_task("validate_orders")
    build = dag.get_task("build_revenue")
    assert "validate_orders" in ingest.downstream_task_ids
    assert "build_revenue" in validate.downstream_task_ids
~~~

Test này giả định tên DAG/task như trên và môi trường đã cài Airflow đúng phiên bản ứng dụng. **DAG import thành công không chứng minh task chạy thành công**; cần thêm test cấu hình và integration/smoke test có kết nối giả lập hoặc tài nguyên thử.

Khi chạy import test, không để file DAG tự kết nối production API/database khi được import; các thao tác đó phải nằm trong task lúc thực thi. Nếu DAG cần biến cấu hình, CI phải cấp giá trị **không nhạy cảm** phù hợp môi trường test.

### 7.2. Kiểm tra cấu hình YAML hoặc JSON của pipeline

Ví dụ file cấu hình minh họa:

~~~yaml
# config/daily_revenue.yml
pipeline_id: daily_revenue
environment: ci
schedule: "0 1 * * *"
schedule_timezone: UTC
catchup: false
max_active_runs: 1
retries: 2
retry_delay_minutes: 10
source: staging.orders
target: ci_marts.revenue_daily
quality_gate: required
~~~

Trong ví dụ, cron **01:00 UTC** tương đương **08:00 theo Asia/Ho_Chi_Minh** vì Việt Nam dùng UTC+07. Đây chỉ là **lịch minh họa**; nếu dữ liệu đầu vào cần sẵn sàng trước 07:00, lịch báo cáo phải xét thời gian xử lý và quy ước data interval của orchestrator. Không thể kết luận DAG đáp ứng deadline chỉ từ biểu thức cron.

Bộ kiểm tra cấu hình nên xác minh: trường bắt buộc, kiểu dữ liệu, enum môi trường, ràng buộc timeout/retries, tên resource theo allowlist, target của CI không trỏ prod, và các điều kiện logic như **quality_gate: required** trước bước publish. Có thể dùng JSON Schema, Pydantic hoặc cơ chế validation của công cụ; cần version hóa schema cùng cấu hình.

**Phân biệt:** **schedule** là dự kiến kích hoạt workflow, **data interval** là phạm vi dữ liệu xử lý, còn **freshness SLO** là thời điểm dữ liệu đúng phải sẵn sàng. Ba khái niệm này không thể thay thế lẫn nhau.

## 8. Kiểm thử tích hợp với dữ liệu và môi trường cô lập

Đây là chỗ CI dữ liệu thường khác CI của ứng dụng thuần: cần kiểm tra **tính đúng của dữ liệu được tạo ra**, trong khi các phép build có thể ghi bảng hoặc tiêu thụ tài nguyên đắt tiền.

### 8.1. Nguyên tắc cô lập

| Thành phần | Cách thiết kế CI an toàn |
| --- | --- |
| Warehouse/lakehouse | Dùng database/schema/bucket/test catalog riêng cho từng PR hoặc run ID; không dùng target prod. |
| Fixture | Dữ liệu tổng hợp nhỏ, có expected output, phiên bản hóa và loại bỏ dữ liệu nhạy cảm. |
| Credential | Identity riêng cho CI, quyền tối thiểu, secret manager/OIDC khi nền tảng hỗ trợ; không hardcode trong Git. |
| Tài nguyên | Giới hạn compute, thời gian chạy, số lần retry và dung lượng; có cleanup sau job. |
| Kết quả | Lưu logs/test reports/compiled SQL/manifest có thời hạn, làm sạch secret và thông tin nhạy cảm. |
| Song song | Dùng namespace riêng theo run để hai PR không ghi chồng, tránh trạng thái test không xác định. |
| Cleanup | Xóa artifact tạm có kiểm soát khi hoàn tất hoặc hết TTL; bảo đảm chỉ xóa tài nguyên do CI tạo. |

Ví dụ khi PR sửa model doanh thu: CI tạo schema **ci_pr_184** với các bảng giả lập, chạy dbt build vào schema này, so **revenue_vnd**, xác minh khóa và kiểm tra consumer query. Khi PR 185 chạy cùng lúc, nó dùng **ci_pr_185**, tránh đọc kết quả của PR 184.

Với pipeline streaming, integration test có thể dùng topic/test consumer group tạm, offset/checkpoint cô lập và dữ liệu giả; tránh publish event test vào topic production. Với lakehouse có transaction log/snapshot, cần xác minh write mode, partition overwrite và khả năng retry.

### 8.2. Điều kiện dữ liệu phải có trong test

Một bộ fixture có ích nên gồm:

- **Happy path**: đơn PAID hợp lệ có doanh thu đúng.
- **Bản ghi không hợp lệ**: amount null, status lạ, schema thiếu cột.
- **Khóa trùng/join 1-n**: phát hiện nguy cơ nhân dòng.
- **Dữ liệu trễ và cập nhật**: CDC upsert/delete, dữ liệu đến sau cutoff, backfill.
- **Trường hợp biên thời gian**: gần 00:00 theo múi giờ kinh doanh, đầu tháng/năm.
- **Lặp lại/idempotency**: chạy hai lần cùng input không nhân số hàng/tiền.
- **Đường thất bại**: data quality gate fail thì không phát hành bảng kết quả.

Test fixture cần biểu diễn **ngữ nghĩa đã chốt**, không chỉ mô phỏng code hiện tại. Nếu người viết test sao chép nguyên công thức sai từ mã, cả code và test vẫn có thể cùng “PASS”.

## 9. Một pipeline CI minh họa với GitHub Actions

YAML sau minh họa ba job độc lập: **static**, **spark-unit**, **orchestration-tests**. Nó giả định repository có các thư mục và tệp đã giới thiệu, **requirements-ci.txt** cài đúng SQLFluff, dbt adapter, pytest, PySpark, Airflow và các phụ thuộc. Tên workflow và phiên bản actions là ví dụ; dự án thực tế cần chọn/pin action và runtime theo chính sách tổ chức.

~~~yaml
# .github/workflows/data-ci.yml -- ví dụ tham khảo
name: Data Engineering CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  static-checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install CI dependencies
        run: python -m pip install -r requirements-ci.txt
      - name: Lint standalone SQL
        run: sqlfluff lint sql/ --dialect postgres
      - name: Validate orchestration config
        run: python ci/validate_configs.py
      - name: Parse dbt project
        run: |
          dbt deps --project-dir dbt
          dbt parse --project-dir dbt --profiles-dir ci/profiles --target ci

  spark-unit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install CI dependencies
        run: python -m pip install -r requirements-ci.txt
      - name: Test Spark transformations
        run: python -m pytest -q tests/spark

  orchestration-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install Airflow test dependencies
        run: python -m pip install -r requirements-ci.txt
      - name: Validate DAG imports and dependencies
        run: python -m pytest -q tests/orchestration
~~~

**Đọc ví dụ một cách chính xác:**

1. Đây là **khung CI**, không tự chạy integration trên warehouse và **không deploy production**. Muốn chạy được, cần tệp dependency/profile/validator tương ứng trong repository thật.
2. **Airflow** có ràng buộc tương thích Python/constraint và cấu hình môi trường riêng; cần dùng dependency/constraint phù hợp phiên bản Airflow của dự án. Spark cũng yêu cầu phiên bản Python/Java tương thích.
3. Bước **sqlfluff lint sql/** giả định thư mục SQL thuần sử dụng dialect PostgreSQL; mô hình dbt hoặc Spark SQL cần cấu hình dialect/templater riêng.
4. **dbt parse** có thể cần profile và adapter phù hợp, không thay cho **dbt compile/build** trên engine mục tiêu.
5. Nếu muốn integration test với warehouse, hãy thêm **job riêng được kiểm soát quyền**, schema cô lập và quy tắc chỉ cung cấp credential trong ngữ cảnh tin cậy. Sau đó đặt job này thành required check theo chính sách merge nếu cần.
6. Với production, nên pin các GitHub Actions bằng phiên bản/commit tin cậy và quản lý provenance của dependency; đừng thay đổi phiên bản runtime âm thầm qua mỗi lần CI.

Một thiết kế hoàn thiện còn có thể thêm **cache dependency có khóa theo lockfile**, báo cáo coverage/pytest XML, artifact dbt manifest/compiled SQL, thống kê thời gian từng bước và thông báo đúng người sở hữu khi lỗi.

## 10. Chọn merge gate và xử lý thay đổi phá vỡ tương thích

Các thay đổi có rủi ro khác nhau, nên không nhất thiết tốn cùng chi phí kiểm thử. Nhưng **kiểm tra tối thiểu** vẫn phải có trên mọi thay đổi thuộc phạm vi.

| Loại thay đổi | Gate tối thiểu | Gate bổ sung nên có |
| --- | --- | --- |
| SQL chỉnh format/chú thích | Lint và xác minh diff | Review khi câu SQL được dựng động hoặc có side effect ngoài dự kiến. |
| SQL đổi join/filter/aggregate | Lint/parse, unit fixture | Integration, đối soát số hàng/tổng tiền, impact test downstream. |
| dbt đổi model/ref/schema | dbt deps/parse/compile | Build + data tests trên target CI; test downstream và hợp đồng cột. |
| Spark đổi phép biến đổi | Lint Python, pytest local | Test I/O trên engine/format thật, idempotency và hiệu năng nếu thay đổi lớn. |
| DAG đổi dependency/schedule | DAG import, cấu hình, test task graph | Smoke test workflow, kiểm tra freshness/catchup/retry/timeout. |
| Thay đổi credential/role/config prod | Static policy validation, review đúng owner | Kiểm thử quyền, môi trường staging và cơ chế rollback. |
| Đổi ý nghĩa dữ liệu nhưng giữ schema | Review nghiệp vụ + fixture có expected value | Thỏa thuận data contract, consumer regression và kế hoạch migration. |

**Ví dụ:** người phát triển đổi **amount_vnd** từ “tiền sau giảm giá, trước hoàn tiền” sang “tiền đã trừ hoàn tiền”. Kiểu vẫn là **decimal(18,2)**; format, parse và not_null có thể đều PASS. CI phải có **test ngữ nghĩa**:

| Đơn | Giá gốc | Giảm giá | Hoàn tiền | Theo định nghĩa cũ | Theo code mới |
| --- | ---: | ---: | ---: | ---: | ---: |
| O102 | 300.000 VND | 20.000 VND | 100.000 VND | 280.000 VND | 180.000 VND |

Chênh **100.000 VND** là thay đổi nghiệp vụ có thể phá vỡ báo cáo. Quy trình phải đánh giá tương thích, phê duyệt thay đổi hợp đồng và kiểm tra consumer trước khi merge/deploy theo chính sách.

### 10.1. Khi một job fail thì làm gì?

- **Lint/parse fail:** xác định tệp và dòng; sửa hoặc loại bỏ giả định cú pháp sai, không tắt toàn bộ job để “chạy cho xanh”.
- **Unit test fail:** so expected output và logic; nếu nghiệp vụ thay đổi có chủ đích, cần cập nhật contract/fixtures cùng review.
- **Integration fail:** xác minh môi trường test, dữ liệu cô lập, quyền, dependency; phân biệt lỗi hạ tầng với lỗi code bằng log/run ID.
- **Flaky test:** tìm nguyên nhân không xác định (đồng hồ, thứ tự hàng, dùng chung schema, network, retry); không dùng retry vô hạn để che lỗi.
- **Data quality fail:** không công bố kết quả không đạt hợp đồng; tạo bằng chứng và chỉ cho phép ngoại lệ theo quy trình rõ ràng.

Một test không ổn định hoặc quá chậm có thể khiến nhóm bỏ qua CI. Hãy ưu tiên fixture nhỏ, test không phụ thuộc thứ tự hàng không được bảo đảm và sử dụng namespace theo từng run; tối ưu thời gian sau khi đã biết kiểm tra nào đang mang lại giá trị.

## 11. Theo dõi hiệu quả CI như một hệ thống DataOps

Pipeline CI cũng cần quan sát và cải tiến:

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| **CI pass rate** | Tỷ lệ lần chạy đạt toàn bộ required checks. | Không dùng riêng chỉ số này để kết luận chất lượng; có thể cao vì thiếu tests. |
| **Time to feedback** | Thời gian từ push/PR đến lỗi đầu tiên có ích. | Ưu tiên fast checks; lỗi cú pháp không nên chờ integration lâu. |
| **Duration by stage** | Thời gian static, unit, dbt, integration. | Xác định nút thắt và cơ hội chạy song song/cache. |
| **Flaky-test rate** | Tỷ lệ test thay đổi kết quả khi chạy lại không đổi code/input. | Cần điều tra môi trường, clock, thứ tự hoặc dữ liệu dùng chung. |
| **Escaped defect** | Lỗi chỉ được phát hiện sau merge/deploy dù thuộc phạm vi nên test. | Bổ sung fixture/validator tương ứng để tránh tái diễn. |
| **Data contract coverage** | Tỷ lệ điều khoản quan trọng có test và owner. | Không tính nội dung văn bản chưa có cách kiểm chứng là đã được bảo đảm. |
| **Test isolation incidents** | Số lần hai run ảnh hưởng lẫn nhau hoặc chạm tài nguyên ngoài phạm vi. | Ưu tiên sửa quyền và namespace trước khi mở rộng chạy song song. |

Để điều tra lỗi, mỗi CI run nên lưu tối thiểu **commit SHA, run ID, phiên bản runtime/dependency, target/environment, tập test đã chạy và kết quả**. Integration test nên lưu thêm **ID schema/tài sản thử**, phiên bản fixture và kết quả quality check. Tránh đưa credentials hoặc dữ liệu cá nhân vào log/artifact.

Một CI chạy xanh trên **commit A** không tự chứng minh **commit B** an toàn. Trước CD cần xác định artifact thực sự triển khai được build từ commit nào và có các kết quả kiểm tra tương ứng.

## 12. Bài thực hành: thiết kế CI cho pipeline doanh thu

### Bối cảnh

Nhóm Data Engineering có repository với bốn loại thay đổi: truy vấn SQL, mô hình dbt **fct_revenue_daily**, hàm Spark **paid_revenue_by_date** và DAG **daily_revenue**. Dữ liệu đơn hàng có các trường **order_id, customer_id, business_date, status, amount_vnd**; doanh thu trong bài chỉ tính đơn **PAID**, đơn vị VND. Dữ liệu ngày D phải sẵn sàng cho dashboard trước **08:00 D+1 theo Asia/Ho_Chi_Minh**. Mọi bài thử đều dùng dữ liệu tổng hợp.

Hãy xét **ba PR độc lập**:

- **PR-A (SQL/dbt):** sửa join với bảng khách hàng nhưng không kiểm tra grain. Trong fixture, đơn O101 trị giá **500.000 VND** tham chiếu C01; bảng khách hàng có **hai bản ghi C01**. Kết quả đầu ra thành **1.000.000 VND**.
- **PR-B (Spark):** bỏ điều kiện lọc **status = 'PAID'**. Fixture gồm hai đơn PAID giá **500.000** và **300.000 VND**, một đơn CANCELLED giá **200.000 VND**, cùng ngày kinh doanh.
- **PR-C (orchestration):** DAG vẫn import được nhưng thay phụ thuộc để **build_revenue** có thể chạy trước **validate_orders**, và đổi lịch từ **01:00 UTC** sang **03:00 UTC**.

### Yêu cầu

1. Thiết kế thứ tự CI checks tối thiểu cho một PR thay đổi cả SQL/dbt, Spark và DAG. Check nào chạy nhanh, check nào cần warehouse cô lập?
2. Với PR-A, chỉ ra vì sao lint/compile có thể PASS; nêu test dữ liệu phát hiện sai doanh thu và kiểm tra khóa/grain cần bổ sung.
3. Với PR-B, tính expected **revenue_vnd** và doanh thu sai; xác định unit test Spark và gate phù hợp.
4. Với PR-C, so sánh **01:00 UTC**, **03:00 UTC** với giờ Việt Nam; nêu test DAG dependency và rủi ro đối với lịch dashboard 08:00.
5. Đề xuất quy tắc merge gate và ít nhất ba thông tin cần lưu trong báo cáo CI để reviewer có thể truy vết.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** Bắt đầu bằng lint/format SQL/Python, validate cấu hình, dbt deps/parse, DAG import; tiếp theo unit test Spark và kiểm tra graph/task dependency. Sau đó compile/build dbt trên target CI, chạy test dữ liệu/join/revenue và smoke/integration liên quan. Tài nguyên warehouse/schema nên tách theo PR, có quyền tối thiểu và dữ liệu tổng hợp.

**Câu 2.** Truy vấn hợp cú pháp nên lint/compile không nhất thiết bắt được join 1-n. Kỳ vọng **500.000 VND** nhưng ra **1.000.000 VND**. Cần fixture cho nhiều bản ghi C01, assertion tổng tiền, kiểm tra uniqueness của khóa join theo grain hoặc lựa chọn bản ghi hiệu lực nếu dimension lưu lịch sử.

**Câu 3.** Doanh thu đúng = **500.000 + 300.000 = 800.000 VND**. Nếu bỏ lọc, kết quả = **1.000.000 VND**, chênh **200.000 VND**. Unit test ở mục 6 sẽ fail; nên đặt thành required check trên PR sửa Spark.

**Câu 4.** **01:00 UTC = 08:00** và **03:00 UTC = 10:00** theo giờ Việt Nam. Cả lịch 08:00 lẫn 10:00 đều cần đánh giá thời gian pipeline so với deadline dashboard; lịch mới 10:00 rõ ràng quá muộn để chạy và tạo dữ liệu mới cho dashboard trước 08:00 cùng ngày. DAG import không phát hiện việc đảo dependency; cần test assert **validate_orders** là upstream của **build_revenue**, kiểm tra lịch và cảnh báo độ mới.

**Câu 5.** Bắt buộc các static checks, dbt parse/compile, unit tests, DAG graph tests, integration/data tests tương ứng vùng ảnh hưởng và review khi thay đổi nghiệp vụ. Báo cáo gồm **commit SHA**, **run ID**, **phiên bản dependency/runtime**, **target CI/schema**, **fixture version**, **kết quả/đường dẫn log**. Không merge khi required gate fail hoặc khi đánh giá tác động breaking change còn mở.

</details>

## 13. Checklist khi đưa CI vào dự án thật

- [ ] Mỗi PR kích hoạt đúng bộ kiểm tra tương ứng mã SQL, dbt, Spark và cấu hình điều phối.
- [ ] SQL lint dùng đúng dialect/templater; có test ngữ nghĩa cho các join và phép tính quan trọng.
- [ ] dbt parse/compile có profile hợp lệ; dbt build/test dùng môi trường CI cô lập.
- [ ] PySpark unit test chạy local với Java/Spark/Python tương thích và fixture có expected output.
- [ ] DAG import, task graph, lịch chạy, timezone, retry, timeout và quality gate được kiểm tra.
- [ ] Kiểm thử có ca null, trùng khóa, trạng thái lạ, dữ liệu muộn, idempotency và đường thất bại.
- [ ] CI identity chỉ có quyền tối thiểu; không có hardcoded secret và không ghi vào production.
- [ ] Mỗi lần chạy lưu commit, dependency, test report và artifact cần thiết để truy vết.
- [ ] Required checks, reviewer, điều kiện exception và đánh giá thay đổi hợp đồng được quy định rõ.
- [ ] Sau merge và trước/sau CD có kiểm tra lại đúng commit, artifact và kết quả dữ liệu ở môi trường triển khai.

**Ghi nhớ:** CI cho Data Engineering không chỉ trả lời “mã có chạy được không?” mà còn phải kiểm chứng **phép biến đổi có đúng trên dữ liệu thử, các mô hình có tương thích, lịch điều phối có hợp lệ và việc kiểm thử có đủ an toàn để chạy liên tục hay không**. Kết hợp SQL, dbt, Spark, orchestration, hợp đồng dữ liệu và DataOps trong một chuỗi kiểm tra nhất quán giúp phát hiện lỗi sớm trước khi chúng lan tới kho dữ liệu và báo cáo.
