# Áp dụng review mã, kiểm tra định dạng và phân tích tĩnh

## Mục tiêu học tập

Một pipeline có thể chạy thành công trên máy của người viết nhưng thất bại trong lịch điều phối, làm sai chỉ số hoặc lộ dữ liệu khi triển khai. Trong **DataOps**, chất lượng mã cần được kiểm tra ngay từ lúc phát triển: mã dễ đọc và nhất quán, lỗi phổ biến được phát hiện tự động, còn quyết định liên quan dữ liệu và vận hành được đánh giá qua **code review**.

Bài này thuộc chương **Phát triển theo DataOps** của module **DATA_ENGINEERING**. Trong phạm vi thiết kế warehouse/lakehouse, xử lý batch và thời gian thực, điều phối, kiểm tra chất lượng, theo dõi lineage và vận hành với dbt, Spark cùng các công cụ DataOps, người học sẽ thực hành đặt các hàng rào chất lượng trước khi thay đổi được hợp nhất vào nhánh chính.

Sau khi học, người học có thể:

- Phân biệt **formatter**, **linter**, **phân tích tĩnh**, **compile/parse**, **test** và **review thủ công**; biết mỗi bước phát hiện được loại lỗi nào.
- Chuẩn bị pull request (PR) có phạm vi rõ ràng, bối cảnh dữ liệu, bằng chứng kiểm thử và kế hoạch rollback.
- Xây quy tắc định dạng và kiểm tra mã cho SQL/dbt, Python/PySpark, YAML và cấu hình điều phối.
- Nhận xét mã dựa trên tác động đến tính đúng đắn, chi phí, bảo mật, khả năng phục hồi và consumer downstream.
- Thiết kế pre-commit và CI gate có thể tái lập, tránh biến kiểm tra tự động thành việc phụ thuộc máy cá nhân.
- Thực hành review một thay đổi làm tính tổng doanh thu bị sai đơn vị và gây rủi ro xuất dữ liệu nhạy cảm.

## 1. Đặt ba lớp kiểm soát vào quy trình phát triển

Ví dụ một kho dữ liệu có đường đi:

```mermaid
flowchart LR
    A["raw.orders"] --> B["dbt: stg_orders"]
    B --> C["dbt: fct_revenue"]
    C --> D["Spark: daily_revenue"]
    D --> E["gold.daily_revenue"]
```

Một thay đổi nhỏ trong `stg_orders`, chẳng hạn đổi cách chuyển `amount_cents` thành đơn vị tiền, có thể ảnh hưởng cả mô hình doanh thu và job Spark phía sau. Vì vậy cần kiểm tra trên **cả bản diff và tác động downstream**, không chỉ xem file có chạy được hay không.

```mermaid
flowchart TD
    D["Developer thay đổi mã"] --> F["Format + lint tại máy"]
    F --> P["Parse / static checks"]
    P --> PR["Mở PR: diff, tác động, bằng chứng"]
    PR --> CI["CI kiểm tra độc lập"]
    CI --> G{"Checks đạt?"}
    G -- Không --> D
    G -- Có --> R["Reviewer đánh giá logic dữ liệu và vận hành"]
    R --> A{"Review được chấp thuận?"}
    A -- Cần sửa --> D
    A -- Có --> M["Merge theo policy"]
    M --> T["Triển khai + giám sát"]
```

Các bước bổ sung cho nhau:

| Cơ chế | Cách hoạt động | Phát hiện tốt | Không đủ để kết luận |
| --- | --- | --- | --- |
| **Formatter** | Viết mã theo một quy tắc định dạng cố định | Thụt lề, khoảng trắng, xuống dòng, dấu nháy theo công cụ | Truy vấn có đúng nghiệp vụ hoặc tối ưu hay không |
| **Linter** | Kiểm tra quy tắc phong cách và một số lỗi mã thường gặp | Import không dùng, tên sai quy ước, SQL viết khó đọc, anti-pattern hỗ trợ bởi rule | Không phải mọi bug logic đều có rule |
| **Phân tích tĩnh** | Phân tích mã/AST, kiểu, dependency hoặc mẫu rủi ro mà không chạy workload dữ liệu | Biến chưa xác định, lỗi type được công cụ hỗ trợ, API dùng sai, một số điểm rủi ro bảo mật | Không chứng minh dữ liệu thực tế đúng hoặc không có rủi ro |
| **Parse/compile** | Engine hoặc framework đọc, biên dịch cấu hình/câu lệnh | Sai cú pháp, thiếu macro, tài nguyên không phân giải được trong phạm vi công cụ | Không đảm bảo truy vấn chạy thành công với dữ liệu thật |
| **Test** | Thực thi kiểm thử trên fixture, staging hoặc môi trường phù hợp | Kết quả, ràng buộc dữ liệu, tích hợp, hành vi khi lỗi | Không thể bao phủ mọi trạng thái và tập dữ liệu |
| **Code review** | Người có chuyên môn đọc diff và ngữ cảnh | Sai ngữ nghĩa, ảnh hưởng consumer, migration, bảo mật, vận hành | Cần được hỗ trợ bằng tự động hóa và bằng chứng, không thay thế test |

**Lưu ý thuật ngữ:** nhiều công cụ linter cũng dùng AST và được coi là phân tích tĩnh. Cách tách trong bảng nhằm phân biệt *mục đích kiểm tra*, không khẳng định đây là các nhóm công cụ hoàn toàn độc lập.

## 2. Review mã Data Engineering cần tập trung vào điều gì?

Ở dự án ứng dụng, reviewer thường quan tâm lỗi chức năng và cấu trúc mã. Với Data Engineering, phải xem thêm **dữ liệu đầu vào/đầu ra**, ràng buộc thời gian, độ tin cậy của pipeline, nguồn gốc dữ liệu và quyền truy cập.

### 2.1. Ma trận review theo loại thay đổi

| Phạm vi | Câu hỏi reviewer nên hỏi | Ví dụ rủi ro |
| --- | --- | --- |
| **SQL/dbt** | Cột nào được chọn? Join có làm nhân dòng? Filter null hay timezone được hiểu ra sao? | `SUM(amount_cents)` nhưng dashboard tưởng đơn vị tiền; join nhiều–nhiều làm tăng doanh thu |
| **Schema/contract** | Kiểu, tên cột, ý nghĩa, độ tươi, key hoặc quyền có đổi không? | Bỏ cột `customer_id` khiến model downstream thất bại |
| **Spark** | Shuffle, partition, skew, cache, collect, write mode và checkpoint có phù hợp không? | Gọi `collect()` trên tập lớn; `overwrite` xóa ngoài partition dự kiến |
| **Orchestration** | Dependency, retry, timeout, lịch, idempotency, backfill và cảnh báo có đúng không? | Retry ghi trùng; backfill chạy cùng lịch hằng ngày |
| **Data quality** | Kiểm tra tính duy nhất, null, accepted values, phân bố và độ tươi ở đâu? | Mã chạy nhưng trả thiếu đơn hàng |
| **Bảo mật/riêng tư** | Có PII, secret, xuất file, log giá trị nhạy cảm hoặc quyền quá rộng không? | Đưa email vào log/debug hoặc export vào storage công khai |
| **Data lineage** | Input/output, schema, catalog, môi trường và consumer nào thay đổi? | Sửa model tiền doanh thu mà bỏ sót job downstream |
| **Vận hành/chi phí** | Có tăng scan/shuffle, thay đổi cardinality, SLA hoặc tài nguyên đáng kể không? | Truy vấn không giới hạn thời gian quét nhiều năm dữ liệu |

Ví dụ không thể đánh giá `df.groupBy("customer_id")` chỉ từ cú pháp. Reviewer cần biết `customer_id` có phải PII, phân bố khóa có skew không, dữ liệu có nhiều bản ghi/customer hay không và kết quả nhóm dùng cho mục đích nào.

### 2.2. Tách ba mức nhận xét

Sử dụng quy ước review dễ hiểu:

- **Blocker:** lỗi có thể tạo kết quả sai, lộ dữ liệu, phá backward compatibility, gây mất dữ liệu hoặc không thể vận hành; phải xử lý trước khi merge theo policy.
- **Major:** lỗi chất lượng hoặc khả năng bảo trì đáng kể, cần sửa hoặc ghi quyết định có chủ sở hữu rõ.
- **Suggestion:** cải tiến về cách đặt tên, cấu trúc và tính dễ đọc, có thể áp dụng ở PR này hoặc công việc tiếp theo.

Một nhận xét tốt chỉ ra **dòng mã, tình huống kích hoạt, hậu quả và hành động đề nghị**. Ví dụ:

> **Blocker – mô hình doanh thu:** `amount_cents` đang được dùng trực tiếp để tính `daily_revenue`, trong khi downstream báo cáo theo đơn vị tiền. Với một đơn 85000 cents, kết quả bị lớn hơn 100 lần nếu không chuyển đơn vị. Hãy chuẩn hóa thành `amount` ở staging, thêm test bằng bản ghi có kết quả biết trước và xác nhận định nghĩa metric với owner.

Không nên chỉ ghi “logic này sai” hoặc “nên tối ưu hơn” mà không có căn cứ để tác giả sửa và kiểm chứng.

## 3. Chuẩn bị một pull request có thể review được

### 3.1. Bắt đầu bằng thay đổi nhỏ, có ngữ cảnh

Một PR tốt thường có **một mục tiêu kỹ thuật/nghiệp vụ rõ**, diff tập trung, mô tả đầu vào/đầu ra trước và sau, hướng kiểm thử và tình huống ảnh hưởng. Với pipeline, nên nêu:

1. **Vấn đề/động cơ:** metric nào sai, schema nào thay đổi hoặc sự cố nào cần giải quyết?
2. **Phạm vi:** file dbt/Spark/orchestrator nào đổi, bảng nào được đọc/ghi, có backfill hay không?
3. **Tương thích:** có thay contract, semantics, lịch cập nhật hoặc consumer downstream không?
4. **Bằng chứng:** lệnh kiểm tra, môi trường/fixture, kết quả DQ, dữ liệu đối soát, query plan khi liên quan.
5. **Triển khai:** migration, thứ tự deploy, feature flag/canary nếu có, giám sát và điều kiện rollback.
6. **Quyền dữ liệu:** có PII, dữ liệu nhạy cảm, credential hay thay đổi truy cập không?

Mẫu mô tả PR:

```markdown
## Mục tiêu
Chuẩn hóa amount_cents sang amount trong model stg_orders.

## Thay đổi
- Chỉ chọn các cột cần thiết; ép kiểu và đổi đơn vị.
- Bổ sung kiểm thử khóa, null và bản ghi mẫu.
- Đánh giá downstream: fct_revenue, gold.daily_revenue.

## Kiểm tra
- Format/lint/parse: [lệnh và kết quả thực tế]
- Data tests: [tên test, môi trường]
- Đối soát: [cùng snapshot/time range, kết quả]

## Phát hành và rollback
- Cách deploy/backfill:
- Cách phát hiện sai lệch:
- Điều kiện rollback, owner:
```

Trường trong ngoặc vuông là nơi tác giả **điền bằng chứng thật**, không phải khẳng định các bước đã thành công.

### 3.2. Chuẩn bị diff dễ hiểu

Nên tách thay đổi định dạng hàng loạt khỏi thay đổi nghiệp vụ khi có thể, để reviewer nhìn thấy logic thực sự đã đổi. Nếu bắt buộc đổi đồng thời, mô tả rõ phần diff nào do formatter tạo ra và phần nào thay đổi kết quả.

Không đưa vào PR: file `target/` được build tự động không cần quản lý phiên bản, secret, dữ liệu thô, log chứa PII, dump từ notebook hoặc file tạm. Một số dự án có chủ đích version hóa artifact; khi đó phải có policy rõ, không tự động coi tất cả artifact đều phải loại.

## 4. Kiểm tra định dạng và lint SQL, dbt, Python

### 4.1. Quy ước SQL dễ đọc và ít lỗi

Một chuẩn SQL hữu ích nên thống nhất:

- Cách viết keyword, alias, tên CTE và tên bảng/cột.
- Mỗi cột đầu ra ở dòng riêng; ưu tiên tên cột rõ ràng và tránh `SELECT *` ở các giao diện ổn định.
- Viết rõ điều kiện `JOIN ON`, bộ lọc thời gian, cách xử lý NULL và định nghĩa đơn vị.
- Đặt tên CTE phản ánh vai trò; tách bước đọc/chuẩn hóa/tổng hợp nếu điều đó giúp review.
- Dùng các template có cú pháp hợp lệ cho dialect và dbt adapter đang sử dụng.

SQL dễ đọc:

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        customer_id,
        amount_cents,
        order_date
    FROM {{ source('sales', 'orders') }}
    WHERE order_status = 'paid'
)

SELECT
    order_id,
    customer_id,
    CAST(amount_cents / 100.0 AS DECIMAL(18, 2)) AS amount,
    order_date
FROM paid_orders
```

Đây là ví dụ minh họa, **chưa phải lời giải đầy đủ**: cần xác minh kiểu của `amount_cents`, ràng buộc số âm/null, giới hạn precision, quy tắc làm tròn và cách chia số của SQL dialect thực tế.

SQLFluff là ví dụ công cụ hỗ trợ lint/fix cho nhiều dialect. Với dự án dbt, SQL chứa Jinja, `ref()`, `source()` và macro; để phân tích đúng, cần cấu hình templater phù hợp. Ví dụ cấu hình `.sqlfluff` cho dự án chạy Spark SQL:

```ini
[sqlfluff]
dialect = sparksql
templater = dbt
max_line_length = 100

[sqlfluff:templater:dbt]
project_dir = .
profiles_dir = ./.dbt
```

Khi dùng `templater = dbt`, cần cài plugin tương ứng (ví dụ `sqlfluff-templater-dbt`) và dbt adapter tương thích; `profiles_dir` phải trỏ tới cấu hình dành cho môi trường kiểm tra. Nếu môi trường chạy engine khác Spark SQL, phải chọn dialect đúng và thử parsing thực tế. Templating/compile có thể sử dụng macro, adapter hoặc credential; CI cần quyền tối thiểu và cách ly phù hợp. Không mặc định linter chạy thuần văn bản với mọi dự án dbt.

Lệnh minh họa:

```bash
sqlfluff lint models/
sqlfluff fix models/
```

Chỉ chạy `fix` trong bản làm việc của tác giả, sau đó **xem diff** trước khi commit vì một số quy tắc có thể viết lại mã hoặc gặp giới hạn parser. Trên CI nên dùng lệnh kiểm tra chỉ đọc và trả exit code thất bại khi có vi phạm.

### 4.2. Python/PySpark: format và lint

Ruff là ví dụ công cụ Python có formatter và linter. Cấu hình tham khảo trong `pyproject.toml`:

```toml
[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]
```

Đây là cấu hình minh họa; `target-version` phải phù hợp bản Python chạy trên cluster và runner, không sao chép máy móc. Có thể mở thêm nhóm rule một cách có kiểm soát khi codebase đã đáp ứng.

```bash
# Kiểm tra không sửa file, phù hợp CI
ruff format --check pipelines/
ruff check pipelines/

# Chạy cục bộ khi tác giả muốn tự định dạng/sửa rule hỗ trợ
ruff format pipelines/
ruff check --fix pipelines/
```

Formatter giúp nhất quán style; linter phát hiện import thừa, tên chưa định nghĩa hoặc một số lỗi lập trình thông dụng. Tuy nhiên, đoạn sau vẫn có thể qua formatter/lint:

```python
from pyspark.sql import functions as F

orders = spark.read.table("raw.orders")
totals = orders.groupBy("customer_email").agg(
    F.sum("amount_cents").alias("daily_revenue")
)
rows = totals.collect()
```

Vấn đề **nghiệp vụ** ở đây: nhóm theo email có thể không phù hợp quyền truy cập; tên `daily_revenue` gây hiểu nhầm vì chưa chuyển cents sang đơn vị tiền và chưa nhóm theo ngày. Vấn đề **vận hành**: `collect()` kéo toàn bộ kết quả về driver, có thể gây thiếu bộ nhớ nếu số nhóm lớn. Static lint cơ bản không chứng minh được những điều đó; reviewer và test thực thi cần kiểm tra.

### 4.3. YAML, cấu hình và notebook

Với file YAML của dbt hoặc công cụ điều phối, kiểm tra:

- YAML parse được, các khóa và kiểu theo schema công cụ tương ứng.
- Indent, thứ tự trường, khoảng trắng và dấu nháy tuân theo quy ước dự án.
- Tên model/source/test, schedule, timezone, retry và environment được khai báo đúng.
- Secret không bị hardcode; tham chiếu qua secret manager hoặc cơ chế cấu hình được cấp quyền.

Một YAML parser có thể chấp nhận cấu trúc cú pháp hợp lệ nhưng **không biết** tên `ref()` trong dbt có tồn tại hay lịch chạy có gây trùng dữ liệu. Cần thêm kiểm tra nhận biết framework, như `dbt parse`/`dbt compile`, kiểm tra DAG hoặc bài test tích hợp.

Notebook dễ chứa output, token đăng nhập, dữ liệu mẫu nhạy cảm và trạng thái chạy ẩn. Trước review cần làm rõ phần mã nguồn được version hóa, đầu vào được cố định và có thể tái chạy theo quy trình dự án; output chứa dữ liệu thật phải được làm sạch và quản lý quyền.

## 5. Phân tích tĩnh: phát hiện được gì và giới hạn ra sao?

### 5.1. Python: AST, kiểu và rủi ro bảo mật

Các nhóm kiểm tra thường dùng:

| Loại kiểm tra | Ví dụ | Giá trị | Hạn chế |
| --- | --- | --- | --- |
| AST/lint | Import không dùng, biến chưa định nghĩa, cú pháp nguy cơ lỗi | Bắt lỗi trước khi chạy cluster | Không hiểu đầy đủ dữ liệu và logic nghiệp vụ |
| Type checking | Kiểu tham số/giá trị trả về trong các hàm Python có annotation | Phát hiện không nhất quán ở code thuần Python | Nhiều biểu thức Spark DataFrame được phân giải runtime, độ chính xác phụ thuộc type stubs |
| Security scanning | Secret lộ trong source, cách gọi API nguy hiểm, mẫu SQL injection | Chặn một số lỗi nghiêm trọng trước khi commit | False positive/false negative; cần review mô hình quyền thực |
| Dependency/config scanning | Gói hoặc phiên bản có cảnh báo bảo mật đã biết, cấu hình quyền sai | Hỗ trợ bảo trì và giảm rủi ro | Kết quả phụ thuộc cơ sở dữ liệu cảnh báo và môi trường thực tế |

Ví dụ kiểm tra type cho một hàm xử lý cấu hình thuần Python:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class RevenueSettings:
    currency: str
    max_retries: int


def next_retry_count(current: int, settings: RevenueSettings) -> int:
    return min(current + 1, settings.max_retries)
```

Các công cụ type checker như mypy hoặc Pyright có thể kiểm tra phần code kiểu tĩnh này nếu được cấu hình phù hợp. Với PySpark, `DataFrame` có schema tại runtime: type checker **không thể tự xác nhận** cột `order_date` tồn tại hay `amount` có đúng DECIMAL trong catalog. Cần schema validation và integration test bổ sung.

Trong security review, tránh nối thẳng đầu vào người dùng vào SQL hoặc đường dẫn ghi:

```python
# Ví dụ anti-pattern; không sử dụng với đầu vào không tin cậy.
sql = f"SELECT * FROM {table_name} WHERE customer_id = '{customer_id}'"
```

Với giá trị dữ liệu, ưu tiên cơ chế binding/parameterization mà engine hỗ trợ. Với tên bảng/cột không thể bind theo cách thông thường, dùng **allowlist và phân giải identifier an toàn** thay vì ghép chuỗi tự do. Tên bảng cung cấp từ config cũng cần được kiểm soát.

### 5.2. SQL/dbt: parse, compile và rule kiểm tra

Các bước không hoàn toàn giống nhau:

- **SQL lint/parse:** kiểm tra quy tắc SQL và cây cú pháp theo dialect; nếu có templater, phải xử lý Jinja/macro đúng ngữ cảnh.
- **`dbt parse`:** đọc cấu trúc dự án, model, macro, configuration, dependency và sinh artifact theo hành vi của phiên bản dbt; hữu ích để nhận lỗi cấu hình/tài nguyên.
- **`dbt compile`:** tạo SQL đã xử lý Jinja/macro để có thể kiểm tra relation và biểu thức; mức độ cần adapter/profile phụ thuộc dự án và macro.
- **`dbt build`/test:** thực thi các thao tác được chọn, đọc dữ liệu và kiểm thử ràng buộc; đây **không còn là bước phân tích tĩnh thuần túy**.

Lệnh minh họa khi profile/adapter đã được cấp quyền cho môi trường CI:

```bash
dbt deps
dbt parse
dbt compile --select +fct_revenue
```

Không chạy `dbt build` trên production chỉ để kiểm tra PR nếu chưa có kế hoạch dữ liệu/quyền phù hợp. Trong một số dự án, macro có thể gọi database ngay khi compile; vì vậy cả parse/compile cũng cần môi trường an toàn và hạn chế quyền.

Linter không biết chắc câu `SELECT COUNT(*)` có đang đếm **đơn hàng**, **dòng sự kiện**, hay **khách hàng**. Việc chứng minh business semantics cần schema contract, fixture, owner và data tests.

### 5.3. Phân tích tĩnh cho Spark và orchestration

Reviewer nên nhận diện những mẫu có rủi ro:

- `collect()`, `toPandas()`, `show()` trên dữ liệu không giới hạn hoặc nhạy cảm.
- `repartition(1)`, shuffle/join lớn, `crossJoin` hoặc hành vi driver-heavy không có cơ sở.
- `mode("overwrite")`, cập nhật bảng/partition hoặc sink có thể mất dữ liệu khi retry.
- Gọi API không idempotent trong logic xử lý phân tán.
- Tên bảng/path được lắp từ input chưa kiểm soát.
- Logging toàn bộ bản ghi hoặc SQL chứa thông tin cá nhân.
- DAG dùng lịch, sensor, retry hay phụ thuộc mà không xét timezone, backfill và chạy chồng.

Không phải mẫu nào cũng luôn sai: `collect()` trên kết quả giới hạn vài dòng có thể hợp lý; `overwrite` trên bảng tạm được quản lý có thể là chủ đích. Muốn chuyển thành rule tự động cần thêm điều kiện và ngoại lệ có ghi chép, tránh chặn các trường hợp hợp lệ.

## 6. Tình huống xuyên suốt: review thay đổi mô hình doanh thu

Giả định dự án có nguồn `raw.orders`, được khai báo trong dbt bằng `source('sales', 'orders')`; mỗi `order_id` tương ứng một đơn trong snapshot đã chốt; `amount_cents` là **số nguyên biểu diễn đơn vị nhỏ nhất của cùng một đồng tiền**, `order_status` là trạng thái nghiệp vụ, `order_date` là ngày đã chuẩn hóa theo timezone được công bố. Producer không thay đổi định nghĩa `paid` trong PR này.

Consumer downstream gồm:

- dbt model `fct_revenue` tính tổng tiền.
- Job Spark `daily_revenue` ghi bảng `gold.daily_revenue`.
- Dashboard doanh thu kỳ vọng giá trị ở **đơn vị tiền chính**, không phải cents.

### 6.1. Đoạn mã trong PR chưa đạt

```sql
-- models/staging/stg_paid_orders.sql
select *
from {{ source('sales', 'orders') }}
where order_status = 'paid'
```

```python
# pipelines/daily_revenue.py
from pyspark.sql import functions as F

orders = spark.read.table("analytics.stg_paid_orders")
result = orders.groupBy("order_date").agg(
    F.sum("amount_cents").alias("daily_revenue")
)
result.toPandas().to_csv("/tmp/revenue.csv")
```

Các vấn đề có thể review được:

1. **Formatter/linter:** SQL chưa tuân quy ước nhất quán; `SELECT *` tạo nguy cơ thay đổi đầu ra không chủ đích nếu nguồn thêm cột.
2. **Business correctness:** tổng `amount_cents` đặt tên `daily_revenue` nhưng dashboard kỳ vọng đơn vị tiền chính; kết quả có thể chênh 100 lần.
3. **Data contract:** `amount_cents` có thể null/không cast được hoặc có sai kiểu; chưa thấy xử lý/kiểm tra theo quy tắc đã thống nhất.
4. **Operational safety:** `toPandas()` chuyển dữ liệu về driver; đường file `/tmp/revenue.csv` không phải sink bảng gold đã yêu cầu và có thể thiếu phân quyền/retention.
5. **Lineage và consumer:** bảng gold không được ghi như kỳ vọng; downstream có thể vẫn đọc dữ liệu cũ.

Một PR có lint xanh **không giải quyết** các lỗi 2–5.

### 6.2. Phiên bản sửa có ý nghĩa rõ

Đưa chuẩn hóa đơn vị vào dbt staging, chọn cột tường minh:

```sql
-- models/staging/stg_paid_orders.sql
WITH paid_orders AS (
    SELECT
        order_id,
        order_date,
        CAST(amount_cents AS DECIMAL(18, 0)) AS amount_cents
    FROM {{ source('sales', 'orders') }}
    WHERE order_status = 'paid'
)

SELECT
    order_id,
    order_date,
    CAST(amount_cents / 100.0 AS DECIMAL(18, 2)) AS amount
FROM paid_orders
```

Lưu ý **công thức và precision phải được kiểm chứng trên dialect thật**. Ví dụ này áp dụng giả định cents chia 100, không đề cập tỷ giá; nếu `amount_cents` có giá trị không hợp lệ, cast có thể lỗi hoặc trả NULL tùy engine và cấu hình. Phải chốt chính sách: fail pipeline/quarantine bản ghi, hay cơ chế xử lý riêng được data contract cho phép. Không âm thầm bỏ dòng lỗi.

Job Spark đọc cột đã chuẩn hóa:

```python
from pyspark.sql import DataFrame, functions as F


def aggregate_daily_revenue(orders: DataFrame) -> DataFrame:
    return orders.groupBy("order_date").agg(
        F.sum(F.col("amount")).alias("daily_revenue")
    )


source_df = spark.read.table("analytics.stg_paid_orders")
daily_df = aggregate_daily_revenue(source_df)

# Ví dụ ghi toàn bảng cho bài thực hành. Trong production cần
# chiến lược refresh, partition/atomic replace, retry và rollback.
daily_df.write.mode("overwrite").saveAsTable("gold.daily_revenue")
```

Tách phép tổng hợp thành hàm giúp kiểm thử với dữ liệu mẫu. Việc thay `toPandas()` bằng thao tác ghi phân tán giảm rủi ro kéo dữ liệu lớn về driver. Tuy nhiên `overwrite` có thể xóa cả bảng đích; chưa thể kết luận production-safe nếu thiếu chiến lược ghi theo partition, transaction, khóa và yêu cầu dữ liệu lịch sử. Nếu `order_date` chứa nhiều timezone hoặc dữ liệu cập nhật trễ, còn phải kiểm chứng định nghĩa ngày và backfill.

### 6.3. Kiểm tra dbt cần đi cùng review

Nếu mỗi đơn chỉ có một dòng trong snapshot, khai báo các ràng buộc ở model:

```yaml
version: 2
models:
  - name: stg_paid_orders
    description: "Đơn đã thanh toán, amount ở đơn vị tiền chính."
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: order_date
        data_tests:
          - not_null
      - name: amount
        data_tests:
          - not_null
```

`unique` chỉ đúng dưới **giả định một dòng/một đơn**. Nếu bảng nguồn là CDC hoặc line item có nhiều dòng/đơn, cần deduplicate hoặc dùng khóa khác; tự đặt test không phù hợp sẽ tạo cảnh báo giả, hoặc tệ hơn là che lấp vấn đề mô hình hóa.

Ngoài tests ở mức cột, cần một fixture có kết quả biết trước:

| order_id | order_status | amount_cents | order_date | Kỳ vọng trong `stg_paid_orders` |
| --- | --- | ---: | --- | --- |
| O-001 | paid | 85000 | 2026-10-01 | `amount = 850.00` |
| O-002 | paid | 12550 | 2026-10-01 | `amount = 125.50` |
| O-003 | cancelled | 99900 | 2026-10-01 | Không nằm trong output |

Với hai dòng `paid`, tổng doanh thu ngày `2026-10-01` phải bằng **975.50 đơn vị tiền**, không phải `97550`. Dữ liệu là ví dụ minh họa, không đại diện chính sách thuế/hoàn tiền thực tế. Trong production cần kiểm thử bổ sung null, cents âm, rounding, bản ghi trùng, late-arriving, tỷ giá hoặc nhiều loại tiền nếu xuất hiện.

Kiểm tra bằng một cùng phạm vi dữ liệu/snapshot trước và sau thay đổi sẽ giúp phân biệt sai số do code và sai số do nguồn dữ liệu thay đổi trong lúc test.

## 7. Thiết lập pre-commit và CI gate

### 7.1. Pre-commit: phản hồi trước khi PR

Hook chạy tại máy tác giả giúp phát hiện lỗi nhỏ ngay khi commit. Ví dụ file `.pre-commit-config.yaml` sử dụng **local hooks** với công cụ đã cài trong môi trường của dự án:

```yaml
repos:
  - repo: local
    hooks:
      - id: ruff-format-check
        name: Python formatting
        entry: ruff format --check
        language: system
        types: [python]

      - id: ruff-lint
        name: Python lint
        entry: ruff check
        language: system
        types: [python]

      - id: sqlfluff-lint
        name: SQL lint
        entry: sqlfluff lint
        language: system
        types: [sql]
```

Đây là **cấu hình minh họa**; nó đòi hỏi `pre-commit`, Ruff, SQLFluff, plugin dbt templater và adapter/profile phù hợp đã được cài trên máy. Với local hook, phiên bản công cụ không được pin bởi cấu hình trên; để mọi người dùng kết quả thống nhất, cần khóa version trong môi trường dev/CI (lockfile, image hoặc phương án quản lý dependency của dự án). Có thể thay local hooks bằng hook từ upstream với phiên bản/commit được pin sau khi xác minh tính tương thích.

```bash
pre-commit install
pre-commit run --all-files
```

Hook không thay thế kiểm tra CI: mỗi người có thể chưa cài hook, dùng môi trường khác hoặc cố ý bỏ qua hook. CI phải kiểm tra lại trên runner được kiểm soát.

### 7.2. CI chạy lại các kiểm tra theo thứ tự có chủ đích

Một job CI tham khảo dành cho repo có dbt và Python:

```bash
# 1. Tạo môi trường từ dependency lock của dự án trước đó.
# 2. Cấu hình profile CI với quyền tối thiểu, không dùng secrets thật trong PR không tin cậy.

ruff format --check pipelines/
ruff check pipelines/

dbt deps
dbt parse
sqlfluff lint models/

# Bước bổ sung khi môi trường compile được cấp phép:
dbt compile --select +fct_revenue
```

Các lệnh trên là **các bước để đưa vào CI**, không phải workflow đầy đủ có thể chạy độc lập khi thiếu dependency, profile và target phù hợp. Chúng cần được bọc thành job của GitHub Actions, GitLab CI, Jenkins hoặc nền tảng tổ chức đang dùng. Môi trường CI chỉ được cấp quyền tối thiểu; PR từ nguồn không tin cậy không được tự động nhận credential có thể truy cập dữ liệu nhạy cảm.

Một chiến lược gate có thể gồm:

| Cổng | Cách kiểm tra | Điều kiện chặn |
| --- | --- | --- |
| Format | Formatter ở chế độ `--check` | Mã không tuân chuẩn |
| Lint/static | SQLFluff, Ruff, type/security checks được cấu hình | Lỗi ở mức severity phải xử lý theo policy |
| Parse/compile | dbt và cấu hình điều phối ở môi trường an toàn | Sai cấu trúc, dependency/compilation không hợp lệ |
| Contract/data tests | Test schema, uniqueness, null, accepted values, fixture | Vi phạm hợp đồng đã công bố |
| Integration/quality | Chạy staging có dữ liệu phù hợp, đối soát downstream | Sai kết quả, quyền, SLA, performance đã cam kết |
| Human review | Người có trách nhiệm xem diff, rủi ro và migration | Còn blocker hoặc chưa có approval bắt buộc |

Không phải tất cả cổng đều cần chạy sau **mọi lần gõ phím**. Format/lint nên nhanh để phản hồi sớm; integration hay backfill test lớn có thể chạy ở CI với cơ chế chọn phạm vi theo DAG/lineage, nhưng không được bỏ các kiểm tra bắt buộc khi ảnh hưởng lớn.

### 7.3. Baseline, suppressions và ngoại lệ

Với repo cũ có hàng nghìn lỗi format, cố sửa toàn bộ trong PR nghiệp vụ có thể che khuất diff quan trọng. Cách làm có kiểm soát:

1. Thống nhất file/scope phải đạt chuẩn cho thay đổi mới và lên kế hoạch dọn nợ kỹ thuật.
2. Thiết lập baseline rõ, có hạn xử lý; theo dõi số vi phạm mới, tránh cho chất lượng giảm tiếp.
3. Chỉ suppress một rule tại vị trí thật sự cần, với **lý do và ticket**; không tắt linter toàn dự án để qua CI.
4. Với cảnh báo security hoặc data loss, yêu cầu người có quyền duyệt ngoại lệ, mô tả biện pháp giảm thiểu và thời hạn hết hiệu lực.

Không dùng tự động sửa code trên CI rồi âm thầm commit vào PR: tác giả và reviewer cần đọc chính xác diff sẽ được merge. Formatter chạy cục bộ; CI dùng chế độ check và đưa thông báo cụ thể.

## 8. Tại sao static checks vẫn cần test và quan sát runtime?

Phân tích tĩnh có thể xác nhận một biểu thức hợp cú pháp, nhưng **không biết dữ liệu thực tế**:

```sql
SELECT
    customer_id,
    SUM(order_total) AS revenue
FROM orders
JOIN payments USING (order_id)
GROUP BY customer_id
```

Nếu `payments` có hai dòng cho một đơn, phép join có thể nhân đôi doanh thu. SQLFluff có thể chấp nhận toàn bộ query; logic chỉ được xác minh khi biết **cardinality** và ràng buộc nguồn. Reviewer nên yêu cầu test key và case nhiều payment/đơn.

Ví dụ các lớp xác minh bổ sung:

| Sai lệch | Cách xác minh |
| --- | --- |
| Join nhân dòng | Test key uniqueness/cardy, đối soát số đơn trước và sau join |
| Tổng tiền sai đơn vị | Fixture với kết quả đã tính tay, so sánh metric downstream |
| Input thiếu partition | Kiểm tra range/watermark, plan và số partition được đọc |
| Spark shuffle/skew nặng | EXPLAIN, Spark UI/metrics và kiểm thử với kích thước đại diện |
| Retry ghi trùng | Test idempotency khi chạy lại cùng input và run ID |
| CDC/out-of-order | Test event trễ, cập nhật, delete và checkpoint |
| Data contract breaking | Compatibility test và xác nhận consumer downstream |
| Rò PII | Test bằng role giới hạn, kiểm tra log/export và audit |

Khi pipeline có tác động thật tới bảng production, việc **merge pass** mới là sự chấp nhận cho mã; **deploy pass và giám sát sau deploy** mới cho biết lần chạy thực tế đáp ứng kỳ vọng trong phạm vi quan sát.

## 9. Giao tiếp trong review và quy tắc hoàn tất

### 9.1. Trách nhiệm của tác giả và reviewer

**Tác giả PR** cần mô tả thay đổi, tự chạy kiểm tra, nêu giả định, ghi phạm vi dữ liệu được test, cập nhật tài liệu/contract và phản hồi từng nhận xét bằng thay đổi cụ thể hoặc lý do kỹ thuật.

**Reviewer** cần đọc cả diff lẫn ngữ cảnh; ưu tiên tính đúng đắn, rủi ro dữ liệu, vận hành và bảo mật; phân biệt blocker với gợi ý; đề nghị evidence kiểm tra và chỉ approve khi đã giải quyết các điểm chặn. Với thay đổi data contract, owner của metric hoặc consumer quan trọng cũng có thể cần tham gia.

**CI** cung cấp bằng chứng tái lập nhưng không có thẩm quyền thay người đánh giá semantic/data ownership. Không dùng nhãn “reviewed” khi chỉ có lint tự động mà thiếu phê duyệt theo policy.

Một phản hồi reviewer có thể theo mẫu:

```text
Mức độ: Blocker
Vị trí: models/staging/stg_paid_orders.sql, biểu thức amount
Tình huống: raw.amount_cents được lưu bằng cents
Hậu quả: dashboard kỳ vọng đơn vị tiền chính, có thể sai 100 lần
Đề nghị: chuẩn hóa decimal/đơn vị tại staging, thêm fixture 85000 -> 850.00
Bằng chứng để đóng: dbt test + đối soát fct_revenue và gold.daily_revenue
```

Khi tác giả sửa mã, reviewer cần xem lại **diff mới**, kết quả check mới và ảnh hưởng từ các lần sửa. Một approval cũ có thể cần đánh giá lại khi phần code liên quan đã đổi.

### 9.2. Definition of Done cho PR pipeline

Một PR được coi là sẵn sàng merge khi:

- Phạm vi và mục đích thay đổi rõ; các file không liên quan được tách nếu cần.
- Formatter/linter/static checks bắt buộc đạt hoặc có ngoại lệ được duyệt.
- dbt/SQL/config được parse/compile trong phạm vi kiểm tra đã khai báo; không giấu lỗi.
- Data tests, fixture và đối soát cần thiết đã có kết quả; ngưỡng và tập dữ liệu kiểm thử được ghi.
- Thay đổi schema/metric/SLA được thông báo cho owner và consumer liên quan theo policy.
- Không lộ secret/PII vào diff, log, notebook hoặc file xuất.
- Có kế hoạch triển khai, giám sát, retry/backfill/rollback cho thay đổi có tác động.
- Đã giải quyết các blocker review và có đủ approval từ vai trò được chỉ định.

Sau merge, theo dõi lỗi vận hành và các chỉ số chất lượng để điều chỉnh quy tắc lint, test hoặc checklist khi một loại sự cố lặp lại. Đây là vòng phản hồi quan trọng của DataOps.

## 10. Thực hành: review một PR chưa đủ bằng chứng

### 10.1. Đề bài

Một PR mới đổi SQL staging từ `SELECT *` sang khai báo cột tường minh, bổ sung trường `amount` bằng phép chia `amount_cents / 100.0`, đồng thời đổi job Spark ghi bảng `gold.daily_revenue` bằng `mode("overwrite")`. CI hiện mới chạy `ruff check` và `dbt parse`, cả hai đều xanh.

Yêu cầu nghiệp vụ đã thống nhất:

- `amount_cents` từ nguồn là số nguyên, giá trị 85000 tương ứng 850.00 đơn vị tiền.
- Dataset nguồn có thể chứa bản ghi đến trễ trong vòng 3 ngày.
- Bảng `gold.daily_revenue` có các phân vùng lịch sử dùng cho báo cáo; downstream chạy sau bước ghi.
- Một consumer ngoài nhóm cần SLA bảng gold được cập nhật trước 07:00 hằng ngày.
- Mọi PR đổi metric phải có xác nhận của metric owner.

Hãy thực hiện:

1. Chỉ ra ba lỗi/rủi ro mà formatter, Ruff và `dbt parse` có thể **không phát hiện**.
2. Đề xuất tối thiểu hai static/config checks và ba data/integration checks bổ sung.
3. Viết một nhận xét blocker về `overwrite` có đầy đủ tình huống, hậu quả, đề nghị và bằng chứng đóng.
4. Nêu ai phải tham gia review, dữ liệu nào cần đối soát và điều kiện nào cho phép merge.
5. Giải thích vì sao “CI xanh” chưa chứng minh đáp ứng SLA 07:00.

### 10.2. Hướng tự đối chiếu

1. Ba rủi ro tiêu biểu: phép chia/ép kiểu sai với dữ liệu không hợp lệ hoặc precision; `overwrite` làm mất phân vùng lịch sử/không an toàn khi retry; late-arriving orders không được cập nhật đúng vào ba ngày trước. Ngoài ra còn rủi ro downtime, consumer dùng metric cũ và thiếu người xác nhận ý nghĩa.
2. Static/config: thêm SQL lint theo dialect, kiểm tra schema contract và cấu hình write mode, kiểm tra lộ secret; khi có thể, `dbt compile` trên profile kiểm thử. Data/integration: fixture tiền 85000 → 850.00; đối soát ngày hiện tại và ba ngày gần nhất; thử lại job với cùng input để xác minh idempotency; kiểm tra phân vùng lịch sử và hiệu năng trong môi trường đại diện.
3. Một blocker mẫu: “`mode("overwrite")` có thể ghi đè toàn bộ `gold.daily_revenue`, trong khi consumer còn cần lịch sử. Hãy mô tả chiến lược overwrite partition/transactional replace theo engine đang dùng, thử với dữ liệu có nhiều partition, xác minh không mất bản ghi cũ và có rollback.”
4. Reviewer nên gồm người hiểu dbt/Spark và vận hành, owner metric, owner dữ liệu/downstream khi thay contract hoặc SLA. Merge chỉ khi cổng kiểm tra phù hợp đạt, blocker được xử lý và đúng người phê duyệt.
5. Parse/lint xanh chỉ xác nhận phần mã/cấu hình trong phạm vi các công cụ. SLA còn phụ thuộc dung lượng dữ liệu, scheduler, tài nguyên Spark, độ trễ nguồn, retry, thời điểm phân vùng hoàn tất và dashboard/alert vận hành.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao có hại | Cách xử lý |
| --- | --- | --- |
| Chỉ chạy formatter và coi là đủ | Mã đẹp vẫn có thể cho kết quả sai | Kết hợp lint, review, data tests |
| Bật mọi rule một lần trên repo cũ | Hàng nghìn lỗi khiến team bỏ qua gate | Baseline và kế hoạch nâng dần có kiểm soát |
| Suppress toàn bộ rule khó xử lý | Mất khả năng phát hiện lỗi mới | Suppress đúng vị trí, có lý do và hạn |
| Review cả trăm file định dạng cùng một thay đổi logic | Reviewer khó nhận biết phần thay đổi nghiệp vụ | Tách PR hoặc commit rõ phạm vi |
| Lint dbt SQL như SQL thuần không có templater | Lỗi giả hoặc bỏ qua macro/ref | Cấu hình đúng dialect, dbt plugin, profile an toàn |
| Chỉ kiểm tra code, bỏ qua schema/lineage downstream | Gây lỗi consumer dù model biên dịch được | Impact assessment, contract tests và thông báo |
| Dùng unit test rất nhỏ để khẳng định Spark tối ưu | Không lộ skew/shuffle hoặc memory pressure | Test dữ liệu đại diện, xem plan/metrics |
| Tự động cho `overwrite` chạy khi merge | Có thể phá bảng hoặc dữ liệu lịch sử | Review sink semantics, partition và rollback |
| Lộ credential ở PR/CI từ nguồn không tin cậy | Tăng khả năng truy cập hệ thống nhạy cảm | Runner/profiles giới hạn, secret scanning, phân quyền |
| Approve khi còn blocker chưa có bằng chứng | Rủi ro không được xử lý, trách nhiệm không rõ | Chỉ đóng blocker sau khi sửa và kiểm chứng |

## 12. Checklist dùng trong dự án thật

- [ ] Mục tiêu PR, input/output, bảng/cột thay đổi, owner và consumer được ghi rõ.
- [ ] Có formatter/linter thống nhất cho SQL, Python và cấu hình; phiên bản công cụ được kiểm soát.
- [ ] Static checks phù hợp với dialect, dbt adapter, Python/Spark runtime và security policy.
- [ ] Có kiểm tra syntax/parse/compile bằng môi trường an toàn; không vô ý chạy production workload.
- [ ] Đã đọc diff để nhận diện thay đổi semantics, join cardinality, null, đơn vị và timezone.
- [ ] Có data quality/contract tests và fixture cho các quy tắc nghiệp vụ quan trọng.
- [ ] Đã xem ảnh hưởng Spark shuffle, collect, sink write, retry, checkpoint và backfill khi liên quan.
- [ ] Lineage và consumer downstream đã được xem xét; trường hợp breaking được điều phối.
- [ ] CI dùng lệnh kiểm tra không sửa code; kết quả có thể tái lập và thiếu bằng chứng được báo rõ.
- [ ] Reviewer đủ thẩm quyền đã approve; blocker được đóng bằng mã và kết quả kiểm chứng.
- [ ] Có kế hoạch deploy, giám sát chất lượng/SLA, rollback và owner trực xử lý.

## Kết luận

Áp dụng review mã, kiểm tra định dạng và phân tích tĩnh là bước nền của **phát triển theo DataOps**. Formatter tạo tính nhất quán; linter và static analysis phát hiện lỗi thường gặp; parse/compile kiểm tra cấu trúc dự án; còn reviewer đánh giá những rủi ro về ngữ nghĩa dữ liệu, chi phí, bảo mật và vận hành mà công cụ tự động khó chứng minh.

Khi các bước này được gắn vào PR, pre-commit và CI, và được bổ sung bằng kiểm thử dữ liệu cùng giám sát sau triển khai, thay đổi trong dbt, Spark và lakehouse trở nên dễ xem xét, dễ truy vết và an toàn hơn cho các consumer downstream.
