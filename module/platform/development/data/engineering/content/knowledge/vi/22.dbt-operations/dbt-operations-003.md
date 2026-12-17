# Sử dụng state và defer để giảm phạm vi xây dựng khi phù hợp

Trong một dự án dbt lớn, sửa một công thức ở tầng trung gian không nhất thiết đòi hỏi xây lại toàn bộ kho dữ liệu để nhận phản hồi. Có thể chọn phần thay đổi cùng các model chịu ảnh hưởng, xây chúng trong schema kiểm tra và đọc các bảng nền đã có. Cách làm này hữu ích khi vận hành luồng biến đổi dữ liệu trong kho dữ liệu hoặc lakehouse, nhưng kết luận kiểm thử phải phản ánh đúng phần đã xây và dữ liệu đã dùng.

Bài học sử dụng **local artifact state**: thư mục chứa artifact từ một lần chạy dbt trước đó. Các ví dụ không giả định bật sản phẩm dbt State được quản lý. Tài liệu phân biệt cơ chế local này với trải nghiệm quản lý state. [Tham khảo local state](https://docs.getdbt.com/reference/node-selection/state-selection).

Sau bài học, người học có thể:

- Phân biệt so sánh định nghĩa, tái sử dụng quan hệ đã xây và kiểm tra độ mới của dữ liệu.
- Chọn đúng manifest nền, xem trước phạm vi bằng `dbt ls` và giải thích các model được chọn.
- Dùng `--defer`, nhận biết tác động của `--favor-state` và kiểm tra SQL đã biên dịch.
- Thiết kế một lượt kiểm tra phạm vi hẹp có bằng chứng, đồng thời xác định khi cần mở rộng phạm vi hoặc xây lại.

## 1. Bốn loại trạng thái cần phân biệt

Một manifest ghi lại cấu trúc dự án tại thời điểm dbt tạo artifact. Nó không chứa bản sao các hàng dữ liệu của bảng.

| Khía cạnh | Câu hỏi cần trả lời | Bằng chứng nên dùng |
|---|---|---|
| Định nghĩa logic | SQL, cấu hình và phụ thuộc nào khác với bản nền? | Manifest hiện tại và manifest nền |
| Quan hệ đã áp dụng | Bảng/view nào đã được tạo thành công, ở đâu? | Artifact của lần build, kết quả chạy và kiểm tra trong cơ sở dữ liệu |
| Kết quả thực thi | Node nào thành công, thất bại hoặc bị bỏ qua? | `run_results.json`, log của đúng invocation |
| Dữ liệu hiện tại | Nguồn có thêm hàng, đổi giá trị hoặc quá hạn không? | Truy vấn dữ liệu, freshness, đối soát, watermark |

Ví dụ: SQL tổng doanh thu không thay đổi, nhưng nguồn nhận thêm 10.000 đơn hàng. So sánh mã có thể chọn không model nào trong khi bảng báo cáo vẫn cần được cập nhật. Ngược lại, SQL thay đổi một phép tính có thể cần được kiểm tra dù dữ liệu nguồn đứng yên.

Trong bài này, **baseline** là bản nền được chọn để so sánh; **candidate** là phiên bản đang cần kiểm tra. Một baseline tốt cần có mã nguồn xác định, môi trường xác định và bằng chứng build thành công. Việc chỉ chạy parse rồi có `manifest.json` chưa chứng minh các relation được mô tả trong manifest đã tồn tại.

## 2. Vai trò riêng của state selection và defer

`--state <thư_mục>` cung cấp artifact nền. Phần `state:...` trong selector quyết định tài nguyên nào thuộc phạm vi chọn. `--defer` điều chỉnh nơi giải quyết một số `ref()` đến tài nguyên không được chọn. Kết hợp hai cơ chế này thường được gọi là Slim CI. [Cơ chế local state](https://docs.getdbt.com/reference/node-selection/state-selection).

| Cơ chế | Trách nhiệm trong bài |
|---|---|
| `state:modified` | Chọn tài nguyên mới hoặc có định nghĩa thay đổi theo tiêu chí của dbt |
| Toán tử đồ thị `+` | Mở rộng tập chọn theo quan hệ phụ thuộc |
| `--defer` | Có thể đọc relation nền thay vì đòi hỏi xây mọi model cha trong target kiểm tra |
| `--favor-state` | Ưu tiên relation nền cho tài nguyên không được chọn khi dùng defer |
| Materialization dạng bảng | Tạo kết quả vật lý của những model được xây |
| Lịch chạy cập nhật dữ liệu | Quyết định khi nào xử lý dữ liệu mới, độc lập với việc mã có thay đổi |

Defer không tạo bản sao dữ liệu và không tự triển khai candidate vào production. Nó cũng không mở kết nối xuyên máy chủ cho SQL của hệ quản trị. Cần thiết kế trước nơi dữ liệu nền có thể được truy vấn và quyền truy cập của tài khoản kiểm tra.

## 3. Chọn tài nguyên và mở rộng đồ thị

Các selector cơ bản:

| Selector | Ý nghĩa |
|---|---|
| `state:new` | Không có node cùng `unique_id` trong manifest nền |
| `state:old` | Có node cùng `unique_id` trong manifest nền |
| `state:modified` | Node mới và node cũ có thay đổi được dbt nhận diện |
| `state:unmodified` | Node đã tồn tại và không có thay đổi theo phép so sánh |

Các biến thể như `state:modified.body`, `.configs`, `.relation`, `.macros`, `.persisted_descriptions` và `.contract` chỉ xét một nhóm tiêu chí. Đặc biệt, `.body` không thay thế toàn bộ `state:modified`; nó có thể bỏ qua thay đổi cấu hình hoặc macro. `.relation` xét cấu hình vị trí relation theo quy tắc so sánh, không đơn thuần coi mỗi lần đổi target là thay đổi mọi model. [Chi tiết selector](https://docs.getdbt.com/reference/node-selection/methods).

Toán tử đứng sau mở rộng xuống các hậu duệ; đứng trước mở rộng lên các tổ tiên. `@model` còn thu thập các tổ tiên cần cho hậu duệ của model đó. Phạm vi `@` vì vậy khác với chỉ thêm `+` ở cuối. [Toán tử đồ thị](https://docs.getdbt.com/reference/node-selection/graph-operators).

Ví dụ đồ thị model:

```mermaid
flowchart LR
    S[stg_orders] --> I[int_paid_orders]
    I --> M[mart_net]
    D[dim_customers] -. phụ thuộc kiểm tra .-> T[relationships]
    I -. phụ thuộc kiểm tra .-> T
    X[inventory_status]
```

Giả sử chỉ SQL của `int_paid_orders` thay đổi:

| Selector | Phạm vi model mong đợi trong đồ thị này |
|---|---|
| `state:modified` | `int_paid_orders` |
| `state:modified+` | `int_paid_orders`, `mart_net` |
| `+state:modified` | `stg_orders`, `int_paid_orders` |

Dấu `+` phía sau không tự thêm tất cả model cha. `dim_customers` là cha của một test nhiều phụ thuộc; nó không trở thành cha SQL của `int_paid_orders`. Phải xem riêng model và test để hiểu đầy đủ tập thực thi.

## 4. Một ref sẽ đọc ở đâu?

Với model vật lý có bản tương ứng trong manifest nền và bật defer, có thể dùng bảng quyết định sau:

| Model được `ref()` có thuộc tập chọn? | Relation ở target hiện tại có tồn tại? | `--favor-state` | Nơi dự kiến đọc |
|---|---|---|---|
| Có | Có hoặc chưa có | Bật hoặc tắt | Target hiện tại |
| Không | Không | Tắt | Relation trong manifest nền |
| Không | Có | Tắt | Target hiện tại |
| Không | Có hoặc không | Bật | Relation trong manifest nền |

Ephemeral được biên dịch thành CTE, không được defer như một bảng lưu sẵn. Bảng trên giả định node và relation nền hợp lệ, có thể truy vấn được. [Quy tắc defer](https://docs.getdbt.com/reference/node-selection/defer). Với nhánh Core dùng trong lab, có thể đối chiếu cách giải quyết relation trong [mã nguồn Core 1.10.13](https://raw.githubusercontent.com/dbt-labs/dbt-core/v1.10.13/core/dbt/context/providers.py).

Một hệ quả vận hành dễ bỏ sót: schema CI có một bảng cha cũ thì lệnh defer mặc định có thể đọc bảng cũ đó. Chỉ nhìn tên target của lệnh không đủ để biết mọi đầu vào đến từ đâu. Cần xem SQL biên dịch và kiểm tra relation thực tế.

`source()` tiếp tục phụ thuộc cấu hình source của dự án. Không dùng defer như bằng chứng rằng mọi source đã được chuyển sang dữ liệu thử nghiệm.

## 5. Khi nào nên giảm phạm vi?

Ưu tiên cách này khi thay đổi có phạm vi rõ, đồ thị phụ thuộc đáng tin cậy, dữ liệu nền có thể truy cập và các phép kiểm tra vẫn có ý nghĩa khi kết hợp nền với candidate.

| Tình huống | Hướng xử lý |
|---|---|
| Sửa phép tính ở một model trung gian | Chọn thay đổi cùng hậu duệ, dùng nền ổn định cho cha chưa xây |
| Thêm model mới đọc từ model nền đã tồn tại | Xây model mới và phần chịu ảnh hưởng; xác minh ref nền |
| Chỉ thêm test | Chọn test và bảo đảm relation được test tồn tại hoặc được defer đúng |
| Thay macro dùng rộng | Xem tập chọn thực tế; chấp nhận phạm vi lớn khi nhiều node chịu ảnh hưởng |
| Cần kiểm tra nạp dữ liệu nguồn mới mỗi ngày | Có lịch cập nhật riêng; không chỉ dựa vào thay đổi mã |
| Thay grain, khóa hoặc chính sách lịch sử | Mở rộng đối soát và kế hoạch chuyển đổi dữ liệu |
| Nền thiếu, không đáng tin hoặc không còn relation | Khôi phục nền hợp lệ hoặc xây phạm vi rộng hơn có chủ đích |

Tiết kiệm tài nguyên là mục tiêu sau khi đã xác định được bằng chứng cần thu. Không lấy số model ít hơn làm tiêu chí duy nhất để bỏ một nhánh có tác động nghiệp vụ.

## 6. Chuẩn bị lab có thể tự dựng

Lab sau là ví dụ học tập tự tạo, không phải dữ liệu được cung cấp từ hệ thống sản xuất. Các lệnh và kết quả là hướng dẫn cùng kỳ vọng; bài không khẳng định chúng đã được thực thi trong một môi trường cụ thể.

Môi trường tham chiếu:

- dbt Core `1.10.13`, `dbt-postgres 1.9.1`, PostgreSQL `16`.
- Môi trường dbt đã được cài đặt và khóa các phụ thuộc tương thích; kiểm tra bằng `dbt --version` trước khi làm.
- Một database PostgreSQL thử nghiệm duy nhất, có hai schema trống dành riêng cho lab: `dbt_state_base` và `dbt_state_ci`.
- Tài khoản lab có quyền tạo bảng trong hai schema, đọc bảng nền và truy cập database. Không trỏ profile này vào schema sản xuất.
- Dùng PowerShell, chạy các lệnh từ thư mục gốc dự án lab. `psql` có sẵn để đối soát SQL.

Phiên bản adapter trên công bố phụ thuộc `dbt-core>=1.8.0`; vẫn cần giữ lock thực tế của cả môi trường để tái lập. [Metadata dbt-postgres 1.9.1](https://pypi.org/pypi/dbt-postgres/1.9.1/json). Không suy ra số phiên bản adapter phải bằng số phiên bản Core.

PostgreSQL trong lab đọc chéo schema của **cùng một database**. Không đặt baseline ở một database hoặc máy chủ khác rồi kỳ vọng defer tự tạo khả năng truy vấn chéo đó.

Tạo dự án mới với cấu trúc:

```text
state_defer_lab/
├── dbt_project.yml
├── profiles.yml
├── models/
│   ├── stg_orders.sql
│   ├── dim_customers.sql
│   ├── int_paid_orders.sql
│   ├── mart_net.sql
│   ├── inventory_status.sql
│   └── schema.yml
└── tests/
    └── mart_net_one_row.sql
```

Nội dung `dbt_project.yml`:

```yaml
name: state_defer_lab
version: '1.0.0'
config-version: 2
profile: state_defer_lab
model-paths: ["models"]
test-paths: ["tests"]
models:
  state_defer_lab:
    +materialized: table
```

Không thêm custom schema hoặc macro đổi tên schema trong lab này. Các model dùng trực tiếp schema của target. `profiles.yml` đặt trong thư mục lab, truyền rõ `--profiles-dir .` trong các lệnh:

```yaml
state_defer_lab:
  target: ci
  outputs:
    baseline:
      type: postgres
      host: "{{ env_var('LAB_PGHOST') }}"
      port: 5432
      user: "{{ env_var('LAB_PGUSER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PGPASSWORD') }}"
      dbname: "{{ env_var('LAB_PGDATABASE') }}"
      schema: dbt_state_base
      threads: 2
    ci:
      type: postgres
      host: "{{ env_var('LAB_PGHOST') }}"
      port: 5432
      user: "{{ env_var('LAB_PGUSER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PGPASSWORD') }}"
      dbname: "{{ env_var('LAB_PGDATABASE') }}"
      schema: dbt_state_ci
      threads: 2
```

Đặt các biến môi trường theo dịch vụ PostgreSQL lab đã được cấp. Không ghi mật khẩu vào mã nguồn. `psql` có thể dùng cùng giá trị `LAB_PGHOST`, `LAB_PGUSER`, `LAB_PGDATABASE` và cơ chế xác thực riêng đã cấu hình, chẳng hạn tệp mật khẩu PostgreSQL. Không đưa mật khẩu vào đối số lệnh.

## 7. Dữ liệu và model của bản nền R1

Ba đơn hàng đầu vào dùng đơn vị tiền giả định, có hai chữ số thập phân:

| order_id | customer_id | status | gross_amount | refund_amount |
|---|---|---|---:|---:|
| 101 | C01 | paid | 120.00 | 0.00 |
| 102 | C02 | paid | 80.00 | 20.00 |
| 103 | C02 | pending | 50.00 | 0.00 |

Quy tắc nghiệp vụ đích: chỉ đơn `paid` đóng góp vào báo cáo, số tiền thuần bằng số tiền gốc trừ tiền hoàn. Đơn 103 chưa thanh toán nên không được cộng. Bản R1 cố ý còn dùng số tiền gốc cho các đơn đã thanh toán; đây là lỗi công thức mà R2 sẽ sửa.

Tạo `models/stg_orders.sql`:

```sql
select
    order_id::integer as order_id,
    customer_id::text as customer_id,
    status::text as status,
    gross_amount::numeric(12, 2) as gross_amount,
    refund_amount::numeric(12, 2) as refund_amount
from (
    values
        (101, 'C01', 'paid',    120.00,  0.00),
        (102, 'C02', 'paid',     80.00, 20.00),
        (103, 'C02', 'pending',  50.00,  0.00)
) as t(order_id, customer_id, status, gross_amount, refund_amount)
```

Tạo `models/dim_customers.sql`:

```sql
select customer_id::text as customer_id
from (values ('C01'), ('C02')) as t(customer_id)
```

Tạo **phiên bản R1** của `models/int_paid_orders.sql`:

```sql
select
    order_id,
    customer_id,
    gross_amount as net_amount
from {{ ref('stg_orders') }}
where status = 'paid'
```

Tạo `models/mart_net.sql`:

```sql
select
    count(*)::integer as paid_order_count,
    sum(net_amount)::numeric(12, 2) as total_net_amount
from {{ ref('int_paid_orders') }}
```

Tạo một nhánh độc lập `models/inventory_status.sql`:

```sql
select
    'SKU01'::text as sku,
    7::integer as quantity
```

Model độc lập giúp quan sát một nhánh không cần xây lại khi sửa công thức đơn hàng. Dữ liệu fixture được viết trực tiếp để người học kiểm soát đầu vào; dự án thực tế thường thay bằng `source()`, seed được quản lý hoặc bảng staging.

## 8. Khai báo test và kỳ vọng nghiệp vụ

Nội dung `models/schema.yml`:

```yaml
version: 2

models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique

  - name: dim_customers
    columns:
      - name: customer_id
        data_tests:
          - not_null
          - unique

  - name: int_paid_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: customer_id
        data_tests:
          - not_null
          - relationships:
              arguments:
                to: ref('dim_customers')
                field: customer_id
```

Cú pháp `arguments` ở trên dùng cho nhánh Core tham chiếu của bài; khi chuyển sang bản cũ hơn phải kiểm tra cú pháp được hỗ trợ. Ví dụ chính thức cũng ghi mốc hỗ trợ từ v1.10.5. [Ví dụ test với defer](https://docs.getdbt.com/reference/node-selection/defer).

Nội dung singular test `tests/mart_net_one_row.sql`:

```sql
select count(*) as actual_rows
from {{ ref('mart_net') }}
having count(*) <> 1
```

Một data test thành công khi truy vấn trả về không hàng lỗi. Test này chỉ bảo đảm bảng tổng hợp có đúng một hàng; nó không xác nhận tổng tiền đúng.

Trong dự án vừa tạo có **5 model và 9 data test**:

- `stg_orders`: 2 test.
- `dim_customers`: 2 test.
- `int_paid_orders`: 4 test.
- `mart_net`: 1 singular test.

Kỳ vọng tự tính độc lập:

```text
R1, công thức cũ: 120.00 + 80.00 = 200.00
R2, công thức đích: (120.00 - 0.00) + (80.00 - 20.00) = 180.00
Số đơn paid ở cả hai bản: 2
Chênh lệch tổng R2 so với R1: -20.00
```

Các test đang khai báo đều có thể đạt ở cả R1 và R2. Vì vậy, một lượt build xanh chưa đủ chứng minh đã sửa đúng công thức tiền thuần. Phần đối soát riêng ở dưới phải kiểm tra giá trị `180.00`.

## 9. Xây baseline và giữ artifact riêng

Từ thư mục dự án, kiểm tra hai kết nối và xây R1:

```powershell
dbt --version

dbt debug --profiles-dir . --target baseline
if ($LASTEXITCODE -ne 0) { throw 'Kết nối baseline không hợp lệ' }

dbt debug --profiles-dir . --target ci
if ($LASTEXITCODE -ne 0) { throw 'Kết nối CI không hợp lệ' }

dbt build --profiles-dir . --target baseline --target-path target/baseline_build
if ($LASTEXITCODE -ne 0) { throw 'Build baseline thất bại; không chốt state' }
```

Không tạo candidate R2 trước bước này. Bản nền phải phản ánh đúng mã R1. Nếu có test fail, model error hoặc bị skip do phụ thuộc lỗi, cần xử lý nguyên nhân trước khi dùng nó làm nền cho lab.

Truy vấn sau trong database lab để xác nhận baseline thực sự có dữ liệu:

```sql
select paid_order_count, total_net_amount
from dbt_state_base.mart_net;
-- Kỳ vọng: 2 | 200.00
```

Ví dụ gọi SQL bằng PowerShell và `psql`:

```powershell
psql -X -v ON_ERROR_STOP=1 -h $env:LAB_PGHOST -U $env:LAB_PGUSER -d $env:LAB_PGDATABASE -c 'select paid_order_count, total_net_amount from dbt_state_base.mart_net;'
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được baseline' }
```

Sau khi kiểm tra kết quả đúng, sao chép artifact vào **thư mục mới**:

```powershell
$baselineDir = Join-Path (Get-Location).Path 'state/baseline_r1'
if (Test-Path -LiteralPath $baselineDir) {
    throw 'baseline_r1 đã tồn tại; chọn mã baseline mới để tránh ghi đè'
}

$baselineBuildDir = (Resolve-Path -LiteralPath 'target/baseline_build').Path
$manifestSource = Join-Path $baselineBuildDir 'manifest.json'
$resultsSource = Join-Path $baselineBuildDir 'run_results.json'

if (-not (Test-Path -LiteralPath $manifestSource)) {
    throw 'Thiếu manifest của baseline'
}
if (-not (Test-Path -LiteralPath $resultsSource)) {
    throw 'Thiếu run_results của baseline'
}

New-Item -ItemType Directory -Path $baselineDir | Out-Null
Copy-Item -LiteralPath $manifestSource -Destination $baselineDir
Copy-Item -LiteralPath $resultsSource -Destination $baselineDir

$stateDir = (Resolve-Path -LiteralPath $baselineDir).Path
$baselineManifest = Join-Path $stateDir 'manifest.json'
$stateHashBefore = (Get-FileHash -LiteralPath $baselineManifest -Algorithm SHA256).Hash
$stateHashBefore
```

Đặt `--state` và `--target-path` ở hai thư mục khác nhau để lần parse tiếp theo không ghi đè manifest dùng làm nền. [Cảnh báo ghi đè artifact](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats).

Ghi lại trong báo cáo lab: revision R1 hoặc mã định danh bản mã, Core/adapter, thời điểm build, database/schema, trạng thái build và hash manifest. Đối với pipeline nhóm, lưu baseline ở nơi chỉ đọc đối với job candidate, gắn với revision thay vì tên thư mục luôn bị thay nội dung.

Baseline của lab là các bảng vật lý. Giữ nguyên chúng trong quá trình kiểm tra R2 để số liệu nền ổn định. Artifact bất biến không khiến dữ liệu của một môi trường production đang chạy trở nên bất biến.

## 10. Sửa đúng một file thành candidate R2

Thay toàn bộ `models/int_paid_orders.sql` bằng:

```sql
select
    order_id,
    customer_id,
    gross_amount - refund_amount as net_amount
from {{ ref('stg_orders') }}
where status = 'paid'
```

Giữ nguyên bốn model còn lại, schema tests, profile và fixture. Thay đổi này giữ nguyên grain một hàng mỗi đơn đã thanh toán, giữ tên cột đầu ra và sửa giá trị `net_amount`.

Nếu đồng thời đổi các cấu hình khác, tập chọn có thể rộng hơn dự kiến. Khi học cơ chế, nên tách thay đổi để giải thích được từng node. Trong dự án thực tế, phạm vi lớn hơn có thể hoàn toàn hợp lý và không nên bị ép thu nhỏ.

Xem model thay đổi trực tiếp:

```powershell
if (-not (Test-Path -LiteralPath (Join-Path $stateDir 'manifest.json'))) {
    throw 'Không tìm thấy manifest nền'
}

dbt ls --profiles-dir . --target ci --select 'state:modified' --state $stateDir --resource-type model --output name --target-path target/ci_list_direct
if ($LASTEXITCODE -ne 0) { throw 'Không xác định được tập thay đổi' }
```

Với đúng dự án và thay đổi đã mô tả, danh sách model mong đợi chỉ gồm:

```text
int_paid_orders
```

Xem phạm vi model sau khi mở rộng xuống hậu duệ:

```powershell
dbt ls --profiles-dir . --target ci --select 'state:modified+' --state $stateDir --resource-type model --output name --target-path target/ci_list_models
if ($LASTEXITCODE -ne 0) { throw 'Không liệt kê được model CI' }
```

Tập model kỳ vọng, không yêu cầu thứ tự in ra:

```text
int_paid_orders
mart_net
```

`mart_net` không đổi SQL nhưng đọc giá trị từ model đã thay đổi, nên cần xây lại để kiểm tra tác động. `stg_orders`, `dim_customers` và `inventory_status` không được xây trong lượt candidate này.

Nếu danh sách không khớp, dừng trước build và kiểm tra: có đúng manifest R1, đúng revision R2, đúng target, có thay macro/cấu hình ngoài ý muốn hay không. Không tự coi danh sách rỗng là thành công của bài thực hành.

## 11. Kiểm tra phạm vi test trước khi chạy

Xem riêng các test trong phạm vi:

```powershell
dbt ls --profiles-dir . --target ci --select 'state:modified+' --state $stateDir --resource-type test --indirect-selection eager --output name --target-path target/ci_list_tests
if ($LASTEXITCODE -ne 0) { throw 'Không liệt kê được test CI' }
```

Trong lab không có test mới, package bổ sung hoặc tài nguyên ngoài các file đã nêu. Phạm vi mong đợi gồm 4 test của `int_paid_orders` và singular test của `mart_net`, tổng cộng 5 test. Đối chiếu danh sách thực tế trước khi ghi con số này vào báo cáo.

Test `relationships` cần đọc cả `int_paid_orders` lẫn `dim_customers`. Việc không xây dim trong schema CI không đồng nghĩa nên bỏ test. Trong lab, dim nền chứa đúng tập khách hàng của fixture và có thể được sử dụng làm phía tham chiếu.

Về test được chọn gián tiếp, `eager` nhận test khi có ít nhất một cha được chọn, `cautious` yêu cầu tất cả cha được chọn, còn `buildable` mở rộng điều kiện đến các tổ tiên của tập chọn. `empty` không thêm test gián tiếp. Chọn trực tiếp test và chọn test qua model cần được phân biệt; dùng `dbt ls` để xác nhận, không suy số test chỉ từ số model. [Các chế độ chọn test](https://docs.getdbt.com/reference/node-selection/test-selection-examples).

## 12. Biên dịch và xây phần candidate

Lab dùng thêm `--favor-state` để ưu tiên baseline cho model không được chọn. Vì schema CI ban đầu trống, defer mặc định cũng phải dùng nền cho các cha này; cờ bổ sung làm ý định tái sử dụng nền rõ ràng hơn.

Biên dịch với cùng selector và các cờ sẽ dùng khi build:

```powershell
dbt compile --profiles-dir . --target ci --select 'state:modified+' --state $stateDir --defer --favor-state --indirect-selection eager --target-path target/ci_compile
if ($LASTEXITCODE -ne 0) { throw 'Compile candidate thất bại' }
```

Xem các file SQL được sinh ra:

```powershell
Get-Content -LiteralPath 'target/ci_compile/compiled/state_defer_lab/models/int_paid_orders.sql'
Get-Content -LiteralPath 'target/ci_compile/compiled/state_defer_lab/models/mart_net.sql'

Get-ChildItem -LiteralPath 'target/ci_compile/compiled/state_defer_lab' -Recurse -Filter '*.sql' |
    Select-String -Pattern 'dbt_state_base|dbt_state_ci'
```

Các đường dẫn trên theo tên dự án `state_defer_lab`. Với dự án khác, xem cây thư mục artifact thực tế thay vì sao chép tên dự án một cách máy móc.

Kiểm tra ba điểm:

1. `int_paid_orders` lấy đầu vào từ `dbt_state_base.stg_orders`.
2. `mart_net` lấy đầu vào từ `dbt_state_ci.int_paid_orders`.
3. Test quan hệ tham chiếu `dbt_state_ci.int_paid_orders` và `dbt_state_base.dim_customers`.

Adapter có thể thêm tên database và dấu nháy vào relation; điều cần xác nhận là database/schema/identifier thực tế. Compile thành công chưa chứng minh kết quả đúng hoặc build thành công.

Sau khi kiểm tra SQL, xây candidate:

```powershell
dbt build --profiles-dir . --target ci --select 'state:modified+' --state $stateDir --defer --favor-state --indirect-selection eager --target-path target/ci_build
if ($LASTEXITCODE -ne 0) { throw 'Build candidate thất bại' }
```

Model được chọn vẫn được xây tại target CI. Dùng favor-state không khiến `mart_net` đọc bản `int_paid_orders` cũ ở baseline khi `int_paid_orders` thuộc cùng tập chọn của lượt build.

Một chi tiết khi tách lệnh: tập chọn của **mỗi invocation** được xét riêng. Nếu sau đó chỉ chạy `dbt test` và bật `--favor-state`, các model mà test đọc có thể không nằm trong tập chọn của lệnh test đó. Khi ấy test có thể đọc baseline thay vì bảng candidate mong muốn. Không tách bước build/test rồi mặc định cho rằng ref vẫn giống lệnh `dbt build` phía trên. Hãy xem SQL của đúng invocation hoặc thiết kế tập chọn thích hợp.

## 13. Đối soát kết quả và artifact

Đọc `run_results.json` của **lệnh build candidate**, không đọc nhầm artifact của compile hay baseline:

```powershell
$ciResultPath = 'target/ci_build/run_results.json'
$ciResults = Get-Content -LiteralPath $ciResultPath -Raw | ConvertFrom-Json
$ciResults.results |
    Select-Object unique_id, status, execution_time

$builtModels = @($ciResults.results | Where-Object { $_.unique_id -like 'model.*' })
$executedTests = @($ciResults.results | Where-Object { $_.unique_id -like 'test.*' })

"Models trong kết quả: $($builtModels.Count)"
"Tests trong kết quả: $($executedTests.Count)"
```

Với lab như đã mô tả, kỳ vọng có 2 model trạng thái `success` và 5 test trạng thái `pass`. Nếu kết quả có `error`, `fail`, `warn` hoặc `skipped`, đọc nguyên nhân và chính sách severity; không chỉ đếm số dòng artifact rồi kết luận đạt.

Chạy SQL đối soát trong database lab:

```sql
select 'baseline' as environment, paid_order_count, total_net_amount
from dbt_state_base.mart_net
union all
select 'candidate', paid_order_count, total_net_amount
from dbt_state_ci.mart_net;
```

Kỳ vọng:

| environment | paid_order_count | total_net_amount |
|---|---:|---:|
| baseline | 2 | 200.00 |
| candidate | 2 | 180.00 |

Kiểm tra chi tiết candidate:

```sql
select order_id, customer_id, net_amount
from dbt_state_ci.int_paid_orders
order by order_id;
```

Kỳ vọng:

| order_id | customer_id | net_amount |
|---:|---|---:|
| 101 | C01 | 120.00 |
| 102 | C02 | 60.00 |

Truy vấn assertion độc lập sau phải trả về **không hàng**:

```sql
select 'candidate_value_mismatch' as failure
where not exists (
    select 1
    from dbt_state_ci.mart_net
    where paid_order_count = 2
      and total_net_amount = 180.00
);
```

Đây là kiểm tra giá trị riêng cho R2, không phải một test đã được chạy tự động trong lệnh build. Muốn đưa vào CI thật, cần bổ sung assertion hoặc unit/data test tương ứng và xem lại tập chọn. Không gắn kỳ vọng `180.00` vào baseline R1 rồi đòi hỏi baseline sai công thức vẫn vượt qua nó.

Kiểm tra các bảng có mặt:

```sql
select table_schema, table_name
from information_schema.tables
where table_schema in ('dbt_state_base', 'dbt_state_ci')
  and table_type = 'BASE TABLE'
order by table_schema, table_name;
```

Trong điều kiện hai schema ban đầu trống và không có tác vụ khác can thiệp:

- Baseline có 5 bảng model.
- CI chỉ có `int_paid_orders` và `mart_net`.
- CI không cần có `stg_orders`, `dim_customers`, `inventory_status`.

Cuối cùng xác nhận manifest nền không bị thay:

```powershell
$stateHashAfter = (Get-FileHash -LiteralPath $baselineManifest -Algorithm SHA256).Hash
if ($stateHashBefore -ne $stateHashAfter) {
    throw 'Manifest nền đã thay đổi trong lượt kiểm tra'
}
```

Hash giống nhau chỉ chứng minh tệp manifest không đổi. Nó không xác nhận dữ liệu nền hoặc quyền trong database không đổi. Trong lab có thể giữ nền cố định; với production cần ghi thêm thời điểm dữ liệu và chính sách nhất quán đầu vào.

## 14. Hai tình huống cần chủ động thử nghiệm tư duy

### Schema CI có bảng cha cũ

Giả sử trước đó `dbt_state_ci.stg_orders` đã tồn tại nhưng chứa dữ liệu khác fixture. Khi chạy không có favor-state, `int_paid_orders` có thể đọc bảng đó. Khi có favor-state và stg không được chọn, ref ưu tiên bảng stg nền.

Cách phân tích:

1. Liệt kê model được chọn trong invocation.
2. Kiểm tra relation cha có tồn tại ở target hiện tại không.
3. Kiểm tra có dùng favor-state không.
4. Đối chiếu SQL biên dịch với bảng quyết định ở mục 4.
5. Chỉ báo cáo kết quả sau khi biết đúng tập đầu vào.

Không cần sửa hoặc xóa bảng của một môi trường dùng chung để thực hiện lab. Khi muốn chạy tình huống này, dùng một schema lab riêng được cấp cho lượt thử mới.

### Không có thay đổi được chọn

Giả sử so sánh R2 với artifact cũng của R2, hoặc người học chưa sửa công thức. Nếu không node nào phù hợp, cần báo rõ: **lượt này không xây model vì tập chọn rỗng**.

Đó không phải bằng chứng tổng tiền đã bằng `180.00`, cũng không phải bằng chứng dữ liệu mới đã được cập nhật. Trong tự động hóa, xử lý riêng hai trường hợp: không có thay đổi hợp lệ và không đọc được nền. Thiếu manifest, lỗi parse hoặc sai đường dẫn không được chuyển thành một lượt “không có việc” thành công.

## 15. Có thể tách baseline logic và baseline để defer

Trong quy trình nâng cao, bản mã dùng làm mốc so sánh có thể khác môi trường chứa relation muốn đọc. `--state` dùng cho so sánh; `--defer-state` cung cấp manifest dùng để defer. Nếu không chỉ định defer-state, defer dùng manifest ở state. [Cấu hình hai nguồn state](https://docs.getdbt.com/reference/node-selection/configure-state).

Ví dụ khái niệm, **không phải bước tiếp theo bắt buộc của lab**:

```powershell
$logicalStateDir = (Resolve-Path -LiteralPath 'state/released_logic').Path
$appliedStateDir = (Resolve-Path -LiteralPath 'state/validated_relations').Path

dbt build --profiles-dir . --target ci --select 'state:modified+' --state $logicalStateDir --defer --defer-state $appliedStateDir --favor-state --indirect-selection eager --target-path target/ci_split_state
if ($LASTEXITCODE -ne 0) { throw 'Build với hai nguồn state thất bại' }
```

Hai thư mục ví dụ phải được chuẩn bị và xác minh trước, mỗi thư mục chứa manifest đúng vai trò. Không tạo tệp rỗng chỉ để lệnh chạy qua.

Cần chứng minh revision, hợp đồng cột, cấu trúc phụ thuộc và dữ liệu của các relation áp dụng phù hợp với candidate. Nếu baseline logic nói một model đã đổi nhưng nền áp dụng chưa chứa cột mà candidate cần, defer không giải quyết được sự lệch đó. Với nhóm mới triển khai Slim CI, dùng cùng một baseline đã build thành công thường dễ kiểm soát hơn.

Đường dẫn state trong bài được chuyển thành tuyệt đối. Các engine có quy tắc giải quyết đường dẫn tương đối khác nhau; artifact cũng cần có schema tương thích với runtime đọc nó. [Lưu ý đường dẫn và tương thích](https://docs.getdbt.com/reference/node-selection/configure-state).

## 16. Những thay đổi đòi hỏi kiểm tra rộng hơn

### Dữ liệu thay đổi nhưng mã không đổi

Một lịch biến đổi hằng ngày phải xử lý dữ liệu mới theo SLA. Nếu chỉ dùng selector thay đổi mã, lịch có thể không chọn gì dù nguồn đã nhận thêm đơn. Thiết kế lịch cập nhật riêng theo miền, nguồn, cửa sổ thời gian hoặc phụ thuộc dữ liệu; dùng Slim CI để phản hồi thay đổi mã.

Tương tự, baseline có thể là view đọc nguồn đang thay đổi. Cùng một manifest không bảo đảm hai lần kiểm tra dùng cùng tập hàng. Khi cần so sánh kết quả, cố định cửa sổ, watermark hoặc bản dữ liệu theo khả năng của nền tảng.

### Macro, biến môi trường và seed

Thay macro có thể khiến nhiều node phụ thuộc được nhận diện thay đổi. Giá trị `var()` hoặc `env_var()` đổi không phải lúc nào cũng tạo được dấu vết cần thiết trong state comparison. Seed lớn có giới hạn so sánh nội dung. Cần bổ sung quy tắc phạm vi khi đầu vào dạng này thay đổi, thay vì chỉ nhìn diff SQL. [Các giới hạn state comparison](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats).

Ví dụ quy tắc đội nhóm: khi đổi tham số múi giờ nghiệp vụ, chủ động chọn các model xử lý thời gian và phần hậu duệ được xác định trước, rồi kiểm tra tập chọn bằng `dbt ls`. Không giả định thay giá trị biến sẽ luôn có tác động giống sửa trực tiếp nội dung SQL.

### Model bị xóa, đổi tên hoặc bị vô hiệu hóa

Node không còn trong đồ thị hiện tại không thể được xây như một model đang tồn tại. Khi xóa hay đổi tên, cần kiểm tra consumer, ref, lịch vận hành và kế hoạch dọn relation cũ. Lượt Slim CI thành công không tự loại bỏ bảng cũ hoặc chứng minh mọi báo cáo bên ngoài dbt đã chuyển sang tên mới. Cách xử lý node bị loại trong nhánh tham chiếu có thể xem ở [StateSelectorMethod của Core 1.10.13](https://raw.githubusercontent.com/dbt-labs/dbt-core/v1.10.13/core/dbt/graph/selector_methods.py).

### Incremental và snapshot

Lab dùng bảng đầy đủ để tập trung vào state/defer. Một incremental model mới ở schema trống có thể đi qua nhánh thực thi khác với model đã có bảng và chạy tăng dần. Build candidate thành công chưa chứng minh logic merge, cập nhật hàng cũ, xử lý trễ hoặc `unique_key` hoạt động đúng trên trạng thái production.

Khi kiểm tra incremental, xác định rõ cần một bảng ban đầu đại diện, một lần nạp kế tiếp và những hàng phải được thêm/sửa. Có thể cần clone hoặc chuẩn bị dữ liệu có lịch sử trước khi chạy; phải kiểm tra khả năng adapter/nền tảng và quyền của môi trường cụ thể. `--full-refresh` là một quyết định xây lại dữ liệu, không phải tác dụng tự động của defer.

Snapshot theo dõi lịch sử cần dữ liệu và trạng thái lịch sử phù hợp. Không dùng kết quả một lượt đọc nền để kết luận việc đóng/mở phiên bản lịch sử đã đúng. Chuyển đổi grain, kiểu dữ liệu hoặc khóa nghiệp vụ cũng cần kế hoạch dữ liệu riêng.

## 17. Test qua hai môi trường phải còn ý nghĩa

Trong lab, test quan hệ đối chiếu khách hàng candidate với dim nền là hợp lý vì cả hai dùng cùng bộ khách hàng đã xác định. Trong kho thực tế, hai bên có thể khác cửa sổ thời gian hoặc chính sách lấy mẫu:

- CI lấy đơn của ngày hôm nay nhưng dim nền chỉ cập nhật đến hôm qua.
- CI chỉ giữ một nhóm khách hàng trong khi một test tổng hợp so với toàn bộ nền.
- Candidate tạo khóa mới theo quy tắc mới, còn dim nền vẫn dùng quy tắc cũ.

Các trường hợp này cần giải thích được dữ liệu kỳ vọng. Không loại toàn bộ test quan hệ chỉ để lượt kiểm tra chuyển xanh. Có thể xây thêm dim liên quan, dùng một bộ dữ liệu nhất quán hoặc chuyển một phần assertion sang môi trường kiểm tra phù hợp hơn.

Đổi từ eager sang cautious có thể giảm test được chọn mà không sửa nguyên nhân lệch dữ liệu. Báo cáo phải ghi test nào đã chạy, test nào vắng mặt và bằng chứng nào thay thế. Trong lab này, nếu chuyển cautious làm mất test quan hệ với dim không được chọn, số test ít hơn không chứng minh chất lượng tốt hơn.

Một test fail cũng không mặc nhiên là “do defer”. Trước hết đọc SQL test, xác định relation từng bên, kiểm tra mẫu khóa lỗi, thời điểm dữ liệu và quy tắc nghiệp vụ. Khi đầu vào nhất quán mà khóa không hợp lệ, đó là lỗi cần xử lý.

## 18. Đo mức tiết kiệm và ghi rõ giới hạn kết luận

Với đúng dự án lab:

| Chỉ tiêu phạm vi | Build baseline đầy đủ | Build candidate phạm vi hẹp |
|---|---:|---:|
| Model dự kiến được xây | 5 | 2 |
| Data test dự kiến | 9 | 5 |
| Model cha tái sử dụng qua defer | Không cần | stg_orders, dim_customers |
| Nhánh inventory_status được xây | Có | Không |

Về số lượng model, phần giảm là `(5 - 2) / 5 = 60%`. Đây chỉ là giảm **số model xây**, không phải khẳng định tiết kiệm 60% thời gian, chi phí hay lượng dữ liệu quét.

Một model tổng hợp lớn có thể chiếm phần lớn chi phí. Truy vấn candidate vẫn có thể quét bảng nền lớn. Chi phí compile, truy vấn catalog, test và hàng đợi cũng còn tồn tại. Fixture nhỏ không đại diện cho hiệu năng của một kho dữ liệu lớn.

Khi đánh giá trong hệ thống thật, so sánh các lượt có điều kiện đầu vào tương đương và ghi:

- Tổng thời gian từ đầu đến cuối; có bao gồm lấy artifact và compile hay không.
- Thời gian model/test, lượng dữ liệu quét và chi phí theo khả năng quan sát của warehouse.
- Tập model và test thực thi, kết quả và phần bị bỏ qua.
- Cache, concurrency, quy mô dữ liệu và các tác vụ cạnh tranh.
- Baseline, revision candidate, các relation được defer và thời điểm dữ liệu.

Tổng `execution_time` của từng node có thể khác thời gian thực của job do thực thi song song. Không cộng thời gian node rồi gọi đó là thời gian người dùng chờ.

Mẫu kết luận phù hợp với lab sau khi **người học thực sự chạy và thu bằng chứng**:

> Candidate xây hai model và chạy năm test theo tập chọn đã kiểm tra. SQL của model trung gian đọc stg nền; báo cáo đọc model trung gian CI. Đối soát cho hai đơn đã thanh toán và tổng thuần 180.00, giảm 20.00 so với công thức R1. Lượt này không kiểm tra lịch nạp dữ liệu mới, trạng thái incremental hay nhánh tồn kho.

## 19. Chẩn đoán lỗi theo bằng chứng

| Dấu hiệu | Kiểm tra trước | Cách xử lý |
|---|---|---|
| Không tìm thấy comparison manifest | Đường dẫn tuyệt đối, tệp manifest, quyền đọc | Khôi phục đúng artifact; không báo là không có thay đổi |
| Tập chọn rộng hơn dự kiến | Revision nền, runtime, macro, config và diff của candidate | Giải thích từng nhóm node; sửa mốc sai nếu có |
| Tập chọn rỗng sau khi chắc đã sửa SQL | Đúng file dự án, đúng state và artifact có bị ghi đè không | Dừng build, xác nhận lại baseline R1 |
| Relation không tồn tại | Tập chọn có model cha không; ref đã defer tới đâu | Dùng nền đã áp dụng hoặc xây thêm cha cần thiết |
| Có relation nền nhưng permission denied | Quyền database/schema/table và tài khoản CI | Cấp quyền đọc theo phạm vi cần thiết trong môi trường được phép |
| Candidate vẫn tổng 200.00 | File R2, SQL biên dịch, target/schema và bảng đang truy vấn | Xác định candidate thực sự đã xây và đang đọc đúng relation |
| Test quan hệ thất bại | Khóa lỗi và dữ liệu hai phía | Đối soát thời điểm, phạm vi dữ liệu và quy tắc khóa |
| Chỉ test thành công nhưng chưa có candidate | SQL của đúng invocation test, tác động favor-state | Xây/test theo kế hoạch có ref candidate được xác minh |
| Artifact đọc không tương thích | Schema artifact và phiên bản dbt | Dùng runtime tương thích hoặc tạo lại nền qua quy trình được kiểm soát |
| CI xanh nhưng báo cáo nguồn mới vẫn cũ | Lịch cập nhật dữ liệu và model thực sự được xây | Tách lịch dữ liệu khỏi lựa chọn theo thay đổi mã |

Một trình tự gỡ lỗi ngắn: kiểm tra đầu vào artifact → xem tập chọn → xem relation trong SQL → xem kết quả build/test → đối soát dữ liệu. Tránh sửa selector nhiều lần mà không lưu lại tập chọn đã dẫn đến kết quả.

## 20. Bài tập và phần tự đối chiếu

### Đề bài

1. Chỉ SQL của `int_paid_orders` đổi. Vì sao dùng `state:modified+` thay vì chỉ `state:modified` trong lab?
2. Nếu schema CI đã có `stg_orders` cũ và không bật favor-state, model trung gian có chắc đọc nền không? Cần bằng chứng nào?
3. Vì sao R1 có thể đạt cả 9 test dù tổng thuần chưa đúng quy tắc nghiệp vụ?
4. Chỉ thêm một test trên model không đổi. Vì sao không được mặc định bỏ qua test mới hoặc bắt buộc xây lại toàn bộ dự án?
5. Với dữ liệu fixture, hãy tự tính số đơn paid, tổng R1, tổng R2 và chênh lệch. Không dùng giá trị trả về của model làm đáp án chuẩn duy nhất.
6. Có 2 model và 5 test thành công ở CI. Có thể kết luận hệ thống tiết kiệm 60% chi phí và mọi luồng nạp dữ liệu đều đúng không?
7. Thiết kế một kiểm tra bổ sung nếu `int_paid_orders` chuyển sang incremental và cần xử lý đơn 102 được hoàn thêm 5.00 ở lần nạp kế tiếp.
8. Lập báo cáo gồm baseline, candidate, tập chọn, relation nền, kết quả nghiệp vụ và giới hạn bằng chứng. Ghi “chưa chạy” cho trường chưa có dữ liệu thực nghiệm.

### Tự đối chiếu

1. `mart_net` không đổi mã nhưng phụ thuộc đầu ra đã đổi, nên phải được xây lại để kiểm tra tổng mới. Chỉ chọn model sửa trực tiếp sẽ không tự cập nhật bảng mart.
2. Không chắc. Khi relation target đã tồn tại, defer mặc định có thể dùng nó. Xem tập chọn, trạng thái tồn tại, cờ favor-state và SQL biên dịch của đúng lượt chạy.
3. Các test đang kiểm tra khóa, null, quan hệ khách hàng và số hàng tổng hợp. Không test nào khẳng định công thức tiền thuần hay tổng `180.00`.
4. Test mới cũng là tài nguyên có thể được chọn. Nó cần relation hợp lệ để đọc; có thể dùng defer nếu dữ liệu nền phù hợp hoặc xây phần phụ thuộc cần thiết.
5. Có 2 đơn paid. R1 là `200.00`, R2 là `180.00`, chênh lệch `-20.00`. Đơn pending không đóng góp.
6. Không. Chỉ biết phạm vi và kết quả các tài nguyên đã thực thi. Cần phép đo chi phí riêng và kiểm tra các yêu cầu dữ liệu khác.
7. Chuẩn bị trạng thái ban đầu đại diện, sau đó cập nhật nguồn để refund của đơn 102 thành `25.00`. Chạy tăng dần theo chính sách đã xác định; kỳ vọng đơn 102 còn `55.00`, tổng còn `175.00`, vẫn 2 đơn và không trùng order_id. Nếu thiết kế chỉ thêm mới mà không cập nhật hàng cũ, kiểm tra này phải phát hiện sai lệch.
8. Báo cáo phải phân biệt kỳ vọng thiết kế với kết quả quan sát, nêu đúng các schema/ref và không coi số liệu giả định là benchmark.

Mẫu phiếu thực hành:

```text
Baseline: revision / thời điểm / Core-adapter / schema / hash manifest
Bằng chứng baseline đã áp dụng: build result và kiểm tra relation
Candidate: revision / file thay đổi / quy tắc nghiệp vụ
Selector và các cờ: state / defer / favor-state / indirect-selection
Model được chọn:
Test được chọn và test thực sự chạy:
Relation dùng làm đầu vào cho từng nhánh:
Kết quả build/test:
Đối soát số đơn và tiền thuần:
Thời gian hoặc chi phí đã đo:
Những phần chưa được kiểm tra:
Quyết định tiếp theo và lý do:
```

State và defer có giá trị khi giúp nhận phản hồi sớm với một phạm vi được giải thích rõ. Người vận hành vẫn cần biết đang so sánh với bản nào, đang đọc dữ liệu ở đâu và bằng chứng của lượt chạy đủ để trả lời câu hỏi nghiệp vụ nào.