# Thiết lập môi trường phát triển có thể tái lập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **môi trường phát triển có thể tái lập** trong Data Engineering và phân biệt tái lập môi trường, thực thi và kết quả.
2. Nhận diện những thành phần phải được khai báo hoặc khóa phiên bản: runtime, thư viện, cấu hình, dịch vụ, dữ liệu thử, quyền truy cập và trạng thái pipeline.
3. Thiết lập một dự án DataOps nhỏ dùng Python, dbt, DuckDB, tệp khóa phụ thuộc, seed cố định và các phép kiểm thử có kết quả kỳ vọng.
4. Dùng cùng một quy trình dựng và kiểm tra trên máy cá nhân và môi trường tích hợp liên tục (CI), đồng thời tách biệt local, staging và production.
5. Giải thích cách mở rộng nguyên tắc tái lập cho Spark, lakehouse, các nguồn CDC/streaming, checkpoint và tác vụ chạy bù.
6. Đề xuất tiêu chí nghiệm thu để đồng nghiệp có thể dựng lại dự án từ một checkout sạch mà không dựa vào trạng thái máy của người viết.

## 1. Tái lập có ý nghĩa gì trong DataOps?

Một pipeline có thể chạy tốt trên máy tác giả nhưng lỗi trên máy đồng nghiệp hoặc CI do khác phiên bản Python, thư viện, SQL engine, biến môi trường, dữ liệu đầu vào, múi giờ hoặc quyền storage. Khi phát triển kho dữ liệu, kiến trúc lakehouse và luồng batch/streaming, các sai khác này làm việc review, điều tra lỗi và triển khai trở nên khó kiểm soát.

**Môi trường phát triển có thể tái lập (reproducible development environment)** cho phép một người có đủ quyền dựng lại các công cụ và điều kiện chạy từ khai báo đã lưu, sau đó thực hiện một quy trình kiểm tra để thu được hành vi tương đương trên cùng đầu vào.

Nên phân biệt ba cấp độ:

| Cấp độ | Câu hỏi | Bằng chứng |
|---|---|---|
| **Tái lập môi trường** | Có dựng lại cùng runtime, dependency và cấu hình không? | Tệp pin phiên bản, lockfile, container image, manifest dịch vụ |
| **Tái lập thực thi** | Có chạy lại đúng pipeline với cùng tham số và đầu vào không? | Câu lệnh, seed/snapshot, checkpoint, run ID, thứ tự phụ thuộc |
| **Tái lập kết quả** | Đầu ra có thỏa giá trị hoặc bất biến đã công bố không? | Test chất lượng, đối soát, dữ liệu kỳ vọng, dung sai nếu có |

Không phải mọi kết quả đều cần giống nhau từng byte. Spark có thể ghi nhiều file theo thứ tự khác nhau; một job có thể sinh log chứa thời điểm chạy khác nhau. Điều cần bảo đảm là các **giá trị nghiệp vụ và bất biến đã xác định**, đồng thời ghi nhận phần nào được phép khác.

Mục tiêu DataOps là làm cho đường đi **mã nguồn → môi trường local → CI → staging → production** có thể giải thích, kiểm tra và khôi phục. Môi trường có thể tái lập không tự động bảo đảm bảo mật hoặc chất lượng dữ liệu; phải kết hợp kiểm thử, phân quyền và giám sát.

## 2. Danh sách những thành phần cần quản lý

Trước khi triển khai, hỏi: **Nếu máy hiện tại mất toàn bộ trạng thái sinh ra, chỉ với repository và các đầu vào được cấp phép, có dựng lại được không?**

| Thành phần | Cần khai báo hoặc khóa | Rủi ro khi bỏ sót |
|---|---|---|
| **Runtime** | Phiên bản Python, JDK, Spark, dbt, hệ điều hành hoặc image nền được hỗ trợ | Cú pháp, xử lý ngày giờ hoặc SQL thay đổi |
| **Thư viện** | Phụ thuộc trực tiếp và gián tiếp trong lockfile; digest của image quan trọng | Lệnh cài đặt kéo về phiên bản khác |
| **Hạ tầng** | Database, Kafka, object storage, port, volume, healthcheck và network | Phụ thuộc dịch vụ có sẵn nhưng không khai báo |
| **Cấu hình** | Target, schema, đường dẫn, timezone, batch size, retry, feature flag | Chạy nhầm môi trường hoặc kết quả khác |
| **Danh tính và bí mật** | Tên biến, cách nhận credential, quyền tối thiểu; không ghi giá trị thật | Máy tác giả có token riêng, CI thiếu quyền hoặc lộ bí mật |
| **Đầu vào** | Fixture, seed, schema, snapshot/version, checksum, thời điểm as-of | Nguồn thay đổi khiến cùng mã cho kết quả khác |
| **Trạng thái xử lý** | Offset, watermark, checkpoint, phân vùng, quy tắc chạy lại | Dữ liệu thiếu hoặc nhân đôi sau restart |
| **Lệnh vận hành** | Bootstrap, test, run, cleanup và thứ tự thực thi | Phụ thuộc thao tác thủ công không được ghi |
| **Kiểm chứng** | Test schema, ràng buộc khóa, metric, đối soát và điều kiện phát hành | Job báo thành công nhưng số liệu sai |

Nguyên tắc thực hành: **mọi cấu hình không bí mật có thể khai báo nên ở trong mã nguồn; mọi phụ thuộc cần được khóa; mọi đầu vào thử nghiệm cần xác định; và mọi kết quả sinh ra cần có vòng đời quản lý rõ ràng**.

## 3. Kiến trúc local, CI, staging và production

~~~mermaid
flowchart LR
    G["Git: mã, lockfile, cấu hình, fixture"] --> L["Local: runtime cô lập"]
    G --> C["CI: môi trường sạch"]
    L --> T["dbt/Spark + kiểm thử"]
    C --> T
    T --> A["Artifacts và log đối chiếu"]
    A --> R["Code review"]
    R --> S["Staging"]
    S --> P["Production và giám sát"]
~~~

Máy local không nhất thiết có cùng số CPU hoặc lượng dữ liệu như production. Phải nhất quán ở **hợp đồng dữ liệu, logic biến đổi, phiên bản tương thích, các đầu vào kiểm thử và lệnh kiểm chứng**. Khác biệt nào không thể mô phỏng cần được ghi rõ để bổ sung integration test ở staging.

Ví dụ xuyên suốt của bài dùng **dbt + DuckDB** để chạy trên máy cá nhân không cần tài khoản cloud. Các nguyên tắc tương tự áp dụng khi xây pipeline với dbt, Spark, hệ thống điều phối, lakehouse và các công cụ DataOps.

## 4. Tình huống thực hành: tái lập một pipeline GMV

Một nền tảng bán hàng có dữ liệu **orders**, cần tạo sản phẩm dữ liệu **mart_daily_gmv** theo tenant và ngày. Mỗi bản ghi đơn gồm:

- **order_id**: mã đơn duy nhất;
- **tenant_id**: đơn vị sở hữu giao dịch;
- **business_date**: ngày kinh doanh theo lịch được thống nhất;
- **payment_status**: SUCCEEDED hoặc FAILED;
- **amount_vnd**: giá trị tiền VND của đơn.

Giả định đơn giản của bài: **GMV = SUM(amount_vnd)** cho các đơn có trạng thái **SUCCEEDED**, nhóm theo **tenant_id, business_date**; chưa xét hoàn tiền, thuế, phí và thanh toán từng phần. Đây là metric mẫu để luyện tính tái lập, không phải định nghĩa doanh thu kế toán.

### 4.1. Cấu trúc repository

~~~text
dataops-lab/
├── .python-version
├── .gitignore
├── .env.example
├── pyproject.toml
├── uv.lock
├── dbt_project.yml
├── profiles.yml
├── seeds/
│   └── orders.csv
├── models/
│   ├── stg_orders.sql
│   ├── mart_daily_gmv.sql
│   └── schema.yml
└── tests/
    ├── assert_unique_mart_key.sql
    └── assert_sample_totals.sql
~~~

**Git quản lý** mã SQL, cấu hình, tệp khóa và seed giả lập. **Không commit** virtual environment, database DuckDB sinh ra, log, mật khẩu, token hoặc bản sao dữ liệu production.

### 4.2. Chốt runtime và dependency

Ví dụ chọn **Python 3.12.7** để minh họa cách pin một bản vá cụ thể; đây không phải khẳng định phiên bản mới nhất.

Tệp **.python-version**:

~~~text
3.12.7
~~~

Tệp **pyproject.toml**:

~~~toml
[project]
name = "dataops-lab"
version = "0.1.0"
description = "DataOps reproducibility lab"
requires-python = ">=3.12,<3.13"
dependencies = [
    "dbt-duckdb>=1.9,<2.0"
]
~~~

Khoảng phiên bản trên cho phép trình giải phụ thuộc lựa chọn một bản tương thích. **uv.lock**, được tạo bởi **uv lock**, ghi chính xác các gói được giải, kể cả phụ thuộc gián tiếp. Vì vậy cần commit lockfile cùng mã.

Các lệnh thiết lập lần đầu sau khi đã cài công cụ **uv** theo hướng dẫn của tổ chức:

~~~bash
uv python pin 3.12.7
uv lock
uv sync --locked
uv run --locked dbt --version
~~~

Trong những lần clone tiếp theo, chỉ cần **uv sync --locked** để đồng bộ theo lockfile và từ chối việc phải viết lại lock do khai báo không tương thích. Khi nâng phụ thuộc, cập nhật khai báo và lockfile **có chủ đích**, review diff và chạy lại bộ kiểm thử. Với yêu cầu tái lập nghiêm ngặt, pin cả phiên bản của **uv** trong image/bootstrap và lưu digest hoặc checksum của công cụ cài đặt.

### 4.3. Khai báo project và profile

Tệp **dbt_project.yml**:

~~~yaml
name: "dataops_lab"
version: "1.0.0"
config-version: 2
profile: "dataops_lab"
model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]
models:
  dataops_lab:
    +materialized: view
~~~

Tệp **profiles.yml**:

~~~yaml
dataops_lab:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: "{{ env_var('DBT_DB_PATH', 'dataops.duckdb') }}"
      schema: main
      threads: 2
~~~

Đường dẫn mặc định **dataops.duckdb** là file database local; có thể đặt biến **DBT_DB_PATH** để mỗi nhà phát triển hoặc job CI có đường dẫn riêng. Tệp **.env.example** chỉ minh họa biến tùy chọn:

~~~dotenv
DBT_DB_PATH=dataops.duckdb
~~~

**Lưu ý:** các lệnh ở bài này không tự nạp tệp .env hay .env.example. Muốn dùng giá trị tùy chỉnh, người chạy phải thiết lập biến vào shell hoặc dùng cơ chế nạp môi trường đã thống nhất. Không đặt mật khẩu thật trong tệp mẫu. Cấu hình production phải dùng profile và credential riêng, có bước xác nhận target trước khi chạy.

### 4.4. Đầu vào cố định

Tệp **seeds/orders.csv**:

~~~csv
order_id,tenant_id,business_date,payment_status,amount_vnd
O101,T_A,2026-12-10,SUCCEEDED,200000
O102,T_A,2026-12-10,SUCCEEDED,100000
O201,T_B,2026-12-10,SUCCEEDED,400000
O202,T_B,2026-12-10,FAILED,50000
~~~

Đây là dữ liệu giả lập không chứa PII thật. Kết quả hợp lệ cần có hai hàng: **T_A = 300000 VND**, **T_B = 400000 VND** cho **2026-12-10**; đơn **O202** bị loại vì FAILED.

Fixture nên ổn định và được version trong Git. Nếu dữ liệu nguồn dùng để test quá lớn hoặc nhạy cảm, có thể lưu trong khu vực test có kiểm soát cùng **snapshot ID và checksum**, không cần commit bản sao vào repository.

### 4.5. Mô hình biến đổi

Tệp **models/stg_orders.sql**:

~~~sql
SELECT
    CAST(order_id AS VARCHAR) AS order_id,
    CAST(tenant_id AS VARCHAR) AS tenant_id,
    CAST(business_date AS DATE) AS business_date,
    UPPER(TRIM(CAST(payment_status AS VARCHAR))) AS payment_status,
    CAST(amount_vnd AS DECIMAL(18, 0)) AS amount_vnd
FROM {{ ref('orders') }}
~~~

Tệp **models/mart_daily_gmv.sql**:

~~~sql
{{ config(materialized='table') }}

SELECT
    tenant_id,
    business_date,
    SUM(amount_vnd) AS gmv_vnd
FROM {{ ref('stg_orders') }}
WHERE payment_status = 'SUCCEEDED'
GROUP BY tenant_id, business_date
~~~

**ref('orders')** trỏ tới seed; **ref('stg_orders')** trỏ tới model staging. dbt có thể suy ra quan hệ phụ thuộc và thứ tự build từ các ref. Việc ép kiểu ngày và tiền ở staging tránh dựa hoàn toàn vào cơ chế suy đoán kiểu của file CSV. Kiểu **DECIMAL(18,0)** phù hợp dữ liệu VND nguyên của bài; dự án xử lý số tiền lẻ phải thiết kế precision/scale và quy tắc làm tròn tương ứng.

### 4.6. Kiểm thử tính đúng đắn

Tệp **models/schema.yml**:

~~~yaml
version: 2
models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - unique
          - not_null
      - name: tenant_id
        data_tests:
          - not_null
      - name: payment_status
        data_tests:
          - accepted_values:
              values: ["SUCCEEDED", "FAILED"]
      - name: amount_vnd
        data_tests:
          - not_null
  - name: mart_daily_gmv
    columns:
      - name: tenant_id
        data_tests:
          - not_null
      - name: business_date
        data_tests:
          - not_null
      - name: gmv_vnd
        data_tests:
          - not_null
~~~

Tệp **tests/assert_unique_mart_key.sql**: đây là một singular test; truy vấn trả **bất kỳ hàng nào** thì dbt coi là thất bại.

~~~sql
SELECT tenant_id, business_date
FROM {{ ref('mart_daily_gmv') }}
GROUP BY tenant_id, business_date
HAVING COUNT(*) > 1
~~~

Tệp **tests/assert_sample_totals.sql** kiểm chứng cả hàng thiếu, hàng thừa và giá trị khác dự kiến:

~~~sql
WITH expected AS (
    SELECT 'T_A' AS tenant_id,
           DATE '2026-12-10' AS business_date,
           CAST(300000 AS DECIMAL(18, 0)) AS gmv_vnd
    UNION ALL
    SELECT 'T_B', DATE '2026-12-10', CAST(400000 AS DECIMAL(18, 0))
),
actual AS (
    SELECT tenant_id, business_date, gmv_vnd
    FROM {{ ref('mart_daily_gmv') }}
),
missing AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
)
SELECT * FROM missing
UNION ALL
SELECT * FROM unexpected
~~~

Kiểm thử tổng tiền này **chỉ phù hợp với target dùng fixture cố định** của bài lab. Trên staging/production với dữ liệu thực, cần loại test cố định này khỏi selector chạy mặc định hoặc thay bằng kiểm tra động dựa trên hợp đồng dữ liệu, chứ không áp điều kiện “phải có đúng hai hàng” vào một bảng tăng trưởng.

### 4.7. Cài và chạy từ checkout sạch

Sau khi repository đã có **uv.lock**, dùng các lệnh tại thư mục gốc:

~~~bash
uv sync --locked
uv run --locked dbt debug --profiles-dir .
uv run --locked dbt build --profiles-dir .
~~~

**dbt build** sẽ chọn các seed, model và test theo đồ thị phụ thuộc. Kỳ vọng: các bước được chọn **PASS**, có bảng mart tương ứng và đúng hai hàng **300000** và **400000**. Có thể mở file DuckDB bằng công cụ SQL phù hợp để kiểm tra thêm. Một lần chạy dbt thành công nhưng test tổng tiền thất bại **không được xem là đầu ra đúng**.

Để kiểm chứng từ trạng thái sạch, chỉ xóa **artifact của riêng bài lab** như file **dataops.duckdb**, thư mục **target/** và **logs/** trong môi trường local có kiểm soát, rồi thực hiện lại lệnh dựng. Không xóa dữ liệu của dự án khác hoặc tài nguyên production.

Tệp **.gitignore**:

~~~gitignore
.venv/
.env
target/
logs/
*.duckdb
*.duckdb.wal
__pycache__/
.pytest_cache/
~~~

Với cách này, mã SQL, profile mẫu, seed, test, **pyproject.toml**, **uv.lock** và **.python-version** đều được commit; kết quả biên dịch, cache, database và credential không bị commit.

## 5. Tách môi trường và cấu hình đúng vai trò

| Môi trường | Đầu vào và tài nguyên | Quyền và quy trình |
|---|---|---|
| **Local** | Fixture giả lập, database riêng, dễ reset | Quyền thấp; không đọc/ghi production |
| **CI** | Checkout sạch, fixture cố định, database dùng riêng từng job | Runner/secret ngắn hạn; xuất log và test artifact |
| **Staging** | Hạ tầng gần production, dữ liệu đã giảm nhạy cảm hoặc bộ test được kiểm soát | Tài khoản và namespace riêng; integration test |
| **Production** | Lakehouse và luồng dữ liệu thật, lịch chạy và giám sát | Workload identity riêng, quyền tối thiểu và thay đổi có phê duyệt |

Phân loại cấu hình theo:

- **Ổn định trong Git:** phiên bản runtime, tên model, schema/hợp đồng dữ liệu, rule chất lượng.
- **Thay đổi theo target:** host, bucket, catalog, dataset, kích thước cluster, quyền truy cập.
- **Thay đổi theo lần chạy:** business_date, as_of_time, run_id, phạm vi partition, offset và checkpoint.
- **Bí mật:** password, token, private key; lấy từ secret manager hoặc hệ thống danh tính, không ghi thẳng vào SQL/YAML.

Khi cần chạy lại báo cáo ngày 10/12, truyền tham số ngày cụ thể thay vì dùng **CURRENT_DATE** trong mọi phép tính. Nếu target, timezone hoặc kỳ dữ liệu không được ghi rõ, cùng đoạn SQL có thể cho đầu ra khác nhau.

Đường kết nối production không được làm mặc định cho local; CI cũng không cần credential ghi vào production. Trước khi thực thi task có khả năng ghi dữ liệu, nên kiểm tra target, namespace và quyền hiện tại, tránh sử dụng thông tin xác thực trên máy cá nhân một cách ngầm định.

## 6. Tái lập quy trình trên CI

CI cung cấp một phép thử độc lập: cùng commit, cùng lockfile và fixture có thể build được từ máy mới. Thứ tự quy trình mẫu:

~~~text
1. Checkout repository tại commit SHA cụ thể.
2. Cài/kiểm chứng bản Python và uv đã chốt.
3. Tạo workspace, database và profile cô lập.
4. Chạy uv sync --locked.
5. Chạy uv run --locked dbt debug --profiles-dir .
6. Chạy uv run --locked dbt build --profiles-dir .
7. Thu thập exit code, manifest, run_results và log kiểm thử.
8. Hủy tài nguyên tạm của CI sau khi thu thập bằng chứng.
~~~

Nếu dự án có package dbt trong **packages.yml**, cần chạy **dbt deps** theo phiên bản đã khóa trước khi build. Bài lab hiện tại không có package dbt ngoài nên không cần bước này. Cache của CI có thể tăng tốc nhưng phải được khóa theo phiên bản Python, nền tảng và nội dung **uv.lock**; **không phụ thuộc cache** để quyết định dependency.

Pull request nên bị chặn khi lockfile không phù hợp, mã không build được từ checkout sạch, data test thất bại, fixture đầu vào bị thay không có chủ đích, hoặc có nguy cơ đưa bí mật/dữ liệu nhạy cảm vào Git. Thay đổi schema hoặc định nghĩa metric cần có thử nghiệm tương thích và cập nhật hợp đồng cho downstream consumer.

CI PASS là bằng chứng cho **commit, dữ liệu thử và môi trường CI đã chạy**; để bảo đảm khả năng triển khai thật, vẫn cần kiểm tra ở staging những khác biệt về SQL dialect, connector, IAM, hiệu năng, lịch chạy và tích hợp với hệ thống nguồn.

## 7. Mở rộng cho Spark và kiến trúc lakehouse

### 7.1. Runtime Spark còn những phụ thuộc nào?

Với Spark, pin thư viện Python là chưa đủ. Cần quản lý:

- Phiên bản **Spark**, **JDK** và connector tương thích (JDBC, Kafka, định dạng bảng lakehouse).
- Phiên bản thư viện JVM/Scala và cấu hình runtime nếu job có dependency đặc thù.
- **SQL session timezone**, ANSI mode, cách xử lý số thập phân, schema inference và phép chuyển timestamp.
- Đầu vào xác định bởi **snapshot/table version**, **file manifest/checksum** hoặc **offset**.
- Chính sách chọn bản ghi khi trùng, thứ tự ổn định để phá hòa, checkpoint và trạng thái output.

Ví dụ trích đoạn cấu hình Spark local cho **một bài tích hợp riêng**, chưa có trong dependency của lab dbt-DuckDB:

~~~python
from pyspark.sql import SparkSession

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("dataops-repro-lab")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)
~~~

Để chạy đoạn này phải cài **Spark/PySpark** và JDK tương thích, rồi đưa các phiên bản vào manifest/lock của môi trường. Không phụ thuộc thứ tự dòng ngầm định trong Spark DataFrame: nhiều phép toán phân tán không bảo đảm thứ tự nếu thiếu **ORDER BY** rõ ràng.

### 7.2. Tái lập đầu vào thay đổi theo thời gian

| Nguồn | Bằng chứng cần lưu cho một lần chạy |
|---|---|
| **CSV/Parquet** | URI/phiên bản, checksum, danh sách file, schema |
| **Delta/Iceberg/Hudi hoặc bảng có snapshot** | Snapshot ID/table version và schema áp dụng |
| **PostgreSQL qua CDC** | Snapshot ban đầu, mốc log/transaction, thứ tự update/delete |
| **Kafka** | Topic, partition, offset bắt đầu–kết thúc, schema ID, event-time rule |
| **API ngoài** | Tham số request, mốc as-of và snapshot kết quả được lưu có kiểm soát |

Một truy vấn chạy lại hôm sau trên bảng nguồn đang thay đổi không bảo đảm ra cùng kết quả. Nếu hệ thống không giữ version cũ do retention hoặc đã xóa offset, hãy ghi rõ **giới hạn có thể tái lập**, tránh tuyên bố “có thể replay bất cứ lúc nào”.

### 7.3. Idempotency và trạng thái pipeline

**Idempotency** giúp chạy lại một tác vụ với cùng đầu vào mà không tạo tác dụng phụ lặp. Với bảng GMV cho ngày D, một quy trình phù hợp:

1. Chọn đúng snapshot/offset và kỳ dữ liệu D.
2. Tính output ở vùng tạm, đối soát số dòng và khóa **(tenant_id, business_date)**.
3. Dùng **MERGE theo khóa** hoặc ghi đè phân vùng D có kiểm soát thay vì append gây trùng.
4. Kiểm tra chất lượng, commit rồi công bố output version đã hợp lệ.
5. Ghi **run_id, code_version, input_snapshot_id, output_version** để truy vết và có thể chạy bù.

Với streaming, checkpoint lưu tiến độ; **checkpoint không tự bảo đảm exactly-once ở mọi hệ thống đích**. Phải xem xét semantics nguồn/sink, retry sau lỗi giữa write và commit, deduplication và các tác vụ bên ngoài như gọi API hoặc gửi sự kiện.

## 8. Mô phỏng dịch vụ phụ trợ bằng container

Nếu một pipeline cần PostgreSQL, Kafka, MinIO hoặc dịch vụ khác để thử ingest, Docker Compose hay Infrastructure as Code có thể mô tả dịch vụ cục bộ. Để có tính tái lập:

1. Pin image theo **digest** hoặc artifact bất biến; tránh nhãn **latest**. Lưu phiên bản Compose/engine cần thiết.
2. Khai báo port, network, volume, healthcheck, đường dẫn migration và cách seed dữ liệu.
3. Tránh dùng chung volume, database, bucket hay credential giữa local và production.
4. Tạo lại trạng thái ban đầu từ migration/seed; không trông chờ volume còn dữ liệu từ lần trước.
5. Định nghĩa lệnh reset **chỉ tài nguyên của lab**; chạy kiểm tra đường dẫn và namespace trước thao tác có khả năng xóa.
6. Giữ secret ở .env local hoặc secret manager đã được Git bỏ qua, cấp quyền nhỏ nhất cho connector.

~~~mermaid
flowchart TB
    A["Git + lockfile + compose + migration"] --> B["Local stack"]
    A --> C["CI ephemeral stack"]
    B --> D["Postgres/Kafka/object storage"]
    C --> E["Integration tests"]
    D --> F["Ingest + dbt/Spark"]
    F --> G["Quality + lineage + output"]
    E --> G
~~~

Container giải quyết được phần lớn khác biệt runtime và dịch vụ, nhưng không tự giải quyết quyền IAM, cấu hình mạng cloud, nguồn dữ liệu động hay các đặc tính hiệu năng của production. Các giới hạn này cần được chuyển thành giả định và test trên staging.

## 9. Những lỗi phổ biến khi môi trường thiếu tính tái lập

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Chạy trên máy tác giả nhưng CI lỗi import | Package được cài tay hoặc Python khác bản | Khai báo dependency, commit lockfile, pin runtime và dựng CI sạch |
| Local và CI ra số GMV khác nhau | Fixture/target/timezone khác hoặc database cũ | Kiểm seed/checksum, biến môi trường, target và reset output có mục tiêu |
| Lần chạy hai tăng gấp đôi GMV | Append kết quả không có khóa hoặc checkpoint sai | MERGE/overwrite partition, test chạy lại và khóa dedup |
| Job vô tình ghi production từ máy local | Profile/credential dùng chung, default target quá rộng | Tách danh tính, secret và namespace; validate target trước khi ghi |
| Spark cho kết quả khác thứ tự | Không có thứ tự dòng mặc định hoặc tie-breaker | Quy tắc sắp xếp rõ ràng và khóa phá hòa ổn định |
| Cùng mã nhưng dữ liệu API khác | Đầu vào động, không lưu snapshot | Lưu as-of, request parameter và phiên bản response |
| Test DuckDB pass nhưng warehouse lỗi | SQL dialect, kiểu dữ liệu, quyền hoặc connector khác | Thử integration trên engine đích ở staging |
| Streaming restart gây trùng/thiếu | Phạm vi offset và sink semantics không được quản lý | Lưu checkpoint/offset, dedup, commit idempotent và thử replay |

### Definition of Done cho môi trường phát triển

Một bản bàn giao đạt yêu cầu tối thiểu khi:

- Người khác có thể dựng lại từ **commit SHA + hướng dẫn + lockfile**, trong môi trường sạch và không cần package cài tay.
- Các dependency và cấu hình runtime có thể kiểm chứng phiên bản; không dùng đường dẫn riêng của máy tác giả trong mã.
- Có **fixture/seed hoặc snapshot đã xác định**, schema và ít nhất một phép đối soát dữ liệu có kết quả kỳ vọng.
- Các lệnh local và CI dùng cùng quy trình, chạy đủ test và báo lỗi qua exit code.
- Chạy lại cùng yêu cầu không tạo bản ghi trùng hoặc tác dụng phụ không mong muốn.
- Secrets, quyền truy cập, dữ liệu nhạy cảm và target được cô lập đúng môi trường.
- Log kết quả có commit, input version, run ID, output version và trạng thái kiểm thử; khi thiếu metadata phải nói rõ giới hạn truy vết.

## 10. Bài thực hành tự kiểm tra

**Đề bài.** Một đồng nghiệp clone dự án mẫu từ cùng commit và dùng Python 3.12.7. Với dữ liệu seed, kết quả chuẩn phải là:

| tenant_id | business_date | gmv_vnd |
|---|---|---:|
| T_A | 2026-12-10 | 300000 |
| T_B | 2026-12-10 | 400000 |

Nhưng nhóm phát hiện ba vấn đề độc lập:

1. Máy A chỉ chạy được sau khi tác giả tự cài thêm một package ngoài lockfile.
2. Một phiên bản pipeline ghi bằng append tạo kết quả tăng gấp đôi khi chạy lại cùng ngày.
3. CI đọc file CSV khác với local do biến môi trường trỏ tới thư mục không được khai báo.

**Yêu cầu:**

1. Xác định phần nào của tính tái lập bị vi phạm trong từng tình huống và biện pháp sửa.
2. Nêu tối thiểu sáu thông tin cần ghi lại để có thể đối chiếu một lần build của **mart_daily_gmv**.
3. Nêu thứ tự dựng lại dự án từ checkout sạch và giải thích vì sao chỉ thấy **dbt build PASS** chưa đủ để kết luận chạy production an toàn.
4. Với Spark đọc Kafka và ghi lakehouse, hãy nêu thêm ít nhất bốn yếu tố phải lưu để chạy lại cùng phạm vi dữ liệu.

### Gợi ý tự đối chiếu

1. **Thiếu package:** dependency chưa được khai báo/khóa; sửa pyproject, cập nhật uv.lock có chủ đích và chạy CI sạch. **Append trùng:** chưa idempotent; MERGE/overwrite theo khóa, test retry. **CSV khác:** đầu vào/chỉ dẫn path chưa xác định; dùng fixture được version hoặc manifest/checksum và validate config.
2. Nên ghi **commit SHA**, runtime/tool versions, hash lockfile, target/config không bí mật, input snapshot/checksum, business_date, as-of, run ID, kết quả test và output version. Không ghi token/secret vào log.
3. Kiểm Python/uv → **uv sync --locked** → **uv run --locked dbt debug --profiles-dir .** → **uv run --locked dbt build --profiles-dir .** → đối chiếu hai hàng. Production cần thêm test connector, SQL dialect, quyền, dữ liệu thật, hiệu năng và khôi phục.
4. Cần có **Spark/JDK/connector versions**, Kafka topic/partition/offset range, schema ID, checkpoint/watermark, timezone, table snapshot/version, dedup rule và run ID.

## Ghi nhớ

Môi trường phát triển DataOps có thể tái lập gồm **runtime và dependency được khóa, cấu hình xác định, dữ liệu đầu vào phiên bản hóa, lệnh chạy nhất quán, kiểm thử có giá trị kỳ vọng và quyền tách theo môi trường**. Bắt đầu từ một pipeline nhỏ có fixture cố định, kiểm chứng trên local và CI; sau đó mở rộng sang Spark, CDC, streaming và lakehouse bằng snapshot/offset, idempotency và integration test. Khi người khác giải thích được **mã nào + môi trường nào + dữ liệu nào → kết quả nào**, nhóm đã có nền tảng để review, triển khai và vận hành pipeline theo DataOps.
