# Đọc SQL đã biên dịch và chẩn đoán lỗi thực thi

## 1. Mục tiêu và phạm vi

Khi một model dbt thất bại, tệp SQL trong repository chỉ là điểm bắt đầu. Jinja, `ref()`, macro, cấu hình và adapter có thể làm câu lệnh gửi tới nền tảng dữ liệu khác đáng kể so với những gì người viết nhìn thấy ở mã nguồn. Chẩn đoán tốt cần nối được thông báo lỗi với đúng node, đúng invocation và đúng câu lệnh.

Sau bài học, bạn có thể:

- Phân biệt SQL nguồn, SQL đã biên dịch và SQL dùng để materialize model.
- Đọc log, manifest và run results để xác định tài nguyên và bước thất bại.
- Tách lỗi cấu hình/Jinja, lỗi quan hệ phụ thuộc, lỗi database và lỗi dữ liệu nghiệp vụ.
- Tạo một tình huống tái hiện nhỏ trong môi trường phát triển, sửa đúng nguyên nhân và kiểm chứng lại.
- Lập biên bản sự cố có bằng chứng mà không nhầm một model chạy được với toàn bộ pipeline đúng.

Bài dùng **dbt Core v1, mốc minh họa 1.10.13, adapter PostgreSQL tương thích**, với SQL PostgreSQL. Giả định runtime và kết nối đã được chuẩn bị. Các vị trí artifact, trường JSON và cách logging có thể khác theo nhánh dbt/adapter; cần đối chiếu phiên bản đang dùng khi áp dụng ngoài phạm vi này.

Dữ liệu và lỗi dưới đây đều là ví dụ học tập. Bài không chứa log đã thu từ một hệ thống thật và không khẳng định các lệnh đã được thực thi sẵn. Không có dữ liệu tình huống bên ngoài cần tải thêm.

Trong Data Engineering, việc đọc đúng SQL thực thi giúp nối khâu phát triển với vận hành warehouse/lakehouse: biết model đọc nguồn nào, ghi relation nào, dùng quyền nào và có thể ảnh hưởng các node downstream ra sao. Đây là một phần của DataOps, cùng với theo dõi chất lượng, lineage và trạng thái job.

## 2. Ba dạng SQL và một lớp ngữ cảnh

| Dạng thông tin | Nội dung | Dùng để trả lời |
|---|---|---|
| SQL nguồn | SQL cùng Jinja trong `models/` | Người phát triển định nghĩa logic gì? |
| SQL biên dịch | Jinja đã được giải quyết, `ref()` thành relation cụ thể | Truy vấn dữ liệu được dựng ra như thế nào? |
| SQL materialization | Câu lệnh tạo/thay đổi relation theo chiến lược của adapter | dbt tạo view/table hoặc cập nhật dữ liệu bằng thao tác gì? |
| Ngữ cảnh invocation | Phiên bản, target, biến, quyền, trạng thái relation và dữ liệu | Vì sao cùng mã có thể có hành vi khác ở lần chạy khác? |

Ví dụ SQL nguồn:

```jinja
select *
from {{ ref('stg_lab_orders') }}
where order_status = '{{ var("accepted_status", "paid") }}'
```

Một SQL biên dịch minh họa có thể là:

```sql
select *
from "analytics_lab"."dbt_lan"."stg_lab_orders"
where order_status = 'paid'
```

Tên relation thực tế phụ thuộc target, alias, cấu hình schema/database, quy tắc trích dẫn và adapter. Không suy ra tên vật lý chỉ từ tên tệp model. Với PostgreSQL, khi chạy thủ công trong client đã kết nối vào database tương ứng, thường có thể dùng tên `schema.relation`; không sao chép quy tắc truy vấn chéo database từ một nền tảng khác.

Nếu model được materialize thành view, SQL xây dựng có thể bọc truy vấn bằng DDL tương ứng. Với table, incremental hoặc materialization tùy chỉnh, còn có thể có quan hệ tạm, thao tác đổi tên, merge hoặc các bước khác. Không giả định mỗi model chỉ gửi đúng một câu `SELECT`.

Tài liệu hướng dẫn chẩn đoán phân biệt `target/compiled`, `target/run` và log truy vấn. Đường dẫn thực tế phải lấy từ invocation đang xét. Xem [Debug errors](https://docs.getdbt.com/guides/debug-errors?step=1).

## 3. Biên dịch thành công chưa chứng minh SQL chạy được

`dbt compile` tạo SQL từ tài nguyên nguồn và hữu ích để xem kết quả Jinja/macro. Nó không materialize model như `run`. Lệnh xây dựng tự xử lý biên dịch, nên không bắt buộc phải gọi `compile` trước mỗi `run`. Khi chỉ cần đọc/kiểm tra cấu trúc dự án mà không kết nối warehouse, `parse` là bước khác với `compile`. Xem [dbt compile](https://docs.getdbt.com/reference/commands/compile).

Một biểu thức như `sum(refund_amout)` có thể là SQL văn bản hợp lệ để dbt render, nhưng database không tìm thấy cột đó khi phân tích câu lệnh. Khi ấy compile có thể đạt mà run thất bại. Ngược lại, một macro dùng truy vấn introspection có thể gặp lỗi database ngay trong quá trình compile.

Cần tách các bằng chứng:

- Parse đạt: dự án qua bước phân tích tương ứng; chưa chứng minh query chạy đúng.
- Compile đạt: SQL được dựng cho phạm vi được xử lý; chưa chứng minh materialization thành công.
- Run đạt: model được xây dựng theo ngữ cảnh; chưa chứng minh test hoặc đối soát nghiệp vụ đạt.
- Test đạt: các kiểm tra đã chọn đạt trên dữ liệu được kiểm tra; chưa bao phủ mọi yêu cầu ngoài phạm vi đó.

Đừng gọi compile là một sandbox offline. Macro, introspection và adapter có thể cần kết nối hoặc thực thi truy vấn phục vụ biên dịch. Khi nhận một dự án mới, phải hiểu mã macro/hook và quyền trước khi gọi lệnh có kết nối.

## 4. Phân loại lỗi trước khi sửa

| Lớp lỗi | Ví dụ | Bằng chứng ưu tiên |
|---|---|---|
| Khởi tạo/cấu hình | Sai profile, thiếu adapter, biến kết nối không tồn tại | Đường dẫn, phiên bản, cấu hình đã được chọn |
| Phân tích/Jinja | Thiếu dấu đóng, biến bắt buộc chưa được cấp | Tệp nguồn, dòng lỗi và ngữ cảnh biến |
| Đồ thị phụ thuộc | `ref()` tới node không tồn tại, vòng phụ thuộc | Tên node, manifest, quan hệ upstream/downstream |
| Biên dịch có introspection | Macro đọc relation chưa có hoặc bị thiếu quyền | Macro, câu truy vấn phục vụ compile, log kết nối |
| Database thực thi | Cột không tồn tại, cú pháp SQL sai, thiếu quyền tạo view | SQL gửi đi, mã lỗi database, danh tính và relation |
| Tài nguyên/đồng thời | Timeout, khóa, thiếu bộ nhớ, xung đột cập nhật | Query history, thời điểm, tải, các job đang chạy |
| Dữ liệu/nghiệp vụ | Join nhân bản, tổng sai, filter sai | Kết quả, kiểm tra chất lượng, grain và đối soát |

Một nhãn như `Database Error` giúp khoanh vùng, nhưng không tự chỉ ra nguyên nhân cuối cùng. “Relation không tồn tại” có thể do node upstream chưa được dựng, chọn sai target, mapping nguồn sai hoặc tên relation sai. Chỉ tạo một relation trống cho hết lỗi có thể che khuất nguyên nhân và làm kết quả nghiệp vụ sai.

Trong nhiều luồng chạy song song, thông báo cuối cùng chưa chắc là lỗi gốc. Một node downstream bị bỏ qua có thể chỉ là hậu quả của upstream thất bại. Hãy xác định các node phát sinh lỗi đầu tiên theo quan hệ phụ thuộc và thời gian, thay vì sửa mọi dòng `SKIP` như các lỗi độc lập.

## 5. Tìm đúng bộ artifact của lần chạy

Với cấu hình mặc định của nhánh bài học, artifact thường nằm dưới `target/`, log dưới `logs/`. Có thể đổi bằng `--target-path` và `--log-path`. Hai đường dẫn này là vị trí tệp cục bộ, không chọn schema dữ liệu. Cờ tắt ghi JSON cũng có thể làm thiếu manifest/run results mới. Xem [JSON artifacts](https://docs.getdbt.com/reference/global-configs/json-artifacts).

| Nguồn bằng chứng | Thông tin có ích | Điều dễ hiểu sai |
|---|---|---|
| `target/compiled/...` | SQL truy vấn đã render | Tưởng là toàn bộ DDL và hook đã gửi đi |
| `target/run/...` | SQL xây dựng được ghi cho model/materialization | Tưởng luôn có mọi statement của một job hoặc mọi adapter |
| `manifest.json` | Node, cấu hình, đường dẫn nguồn, quan hệ phụ thuộc | Tưởng mọi node trong manifest đều đã chạy |
| `run_results.json` | Kết quả node của invocation tương ứng | Tưởng là lịch sử cộng dồn của mọi lệnh trước |
| `logs/dbt.log` | Sự kiện, ngữ cảnh, truy vấn theo mức log | Ghép nhầm đoạn log của nhiều invocation |
| Query history của nền tảng | Statement, trạng thái và chi phí mà nền tảng ghi nhận | Tưởng lúc nào adapter cũng cung cấp query ID trong cùng một trường |

Một invocation mới có thể ghi đè artifact ở đường dẫn cũ; một invocation thất bại rất sớm có thể không sinh đủ artifact mới. Vì vậy, thấy tệp trên đĩa chưa đủ để khẳng định tệp thuộc lần lỗi vừa xảy ra. Đối chiếu invocation ID, thời điểm, lệnh và metadata có sẵn trước.

Không sửa trực tiếp `target/compiled` hoặc `target/run` rồi coi đó là bản sửa dự án. Chúng là sản phẩm sinh ra và có thể bị ghi lại. Bản sửa bền vững phải nằm trong SQL nguồn, macro, cấu hình hoặc hợp đồng dữ liệu tương ứng.

Khi cần giữ bằng chứng, dùng thư mục artifact/log riêng theo lần chẩn đoán hoặc lưu bản sao có định danh. Trước khi chia sẻ, kiểm tra SQL đã render và log có chứa tên tài nguyên, dữ liệu hoặc tham số nhạy cảm nào không. Không đính kèm nguyên credential hoặc toàn bộ môi trường tiến trình.

## 6. Dự án nhỏ để tái hiện lỗi

Dự án `de_sql_debug_lab` dùng database giả định `analytics_lab`, schema phát triển `dbt_lan` và target `dev`. Tài khoản được cấp quyền tạo/đọc view của chính mình trong schema này. Không cần truy cập dữ liệu production.

Cấu trúc:

```text
de_sql_debug_lab/
├── dbt_project.yml
├── config/profiles.yml
├── models/
│   ├── stg_lab_orders.sql
│   └── fct_lab_revenue.sql
└── tests/
    └── assert_lab_revenue.sql
```

Tệp `dbt_project.yml`:

```yaml
name: de_sql_debug_lab
version: '1.0.0'
config-version: 2
profile: de_sql_debug_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
test-paths: ['tests']
vars:
  accepted_status: 'paid'
models:
  de_sql_debug_lab:
    +materialized: view
```

Tệp profile của lab có thể dùng template sau; các biến kết nối được cấp riêng qua cơ chế được chấp thuận:

```yaml
de_sql_debug_lab:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_LAB_HOST') }}"
      port: 5432
      dbname: "{{ env_var('DBT_LAB_DATABASE') }}"
      user: "{{ env_var('DBT_LAB_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: dbt_lan
      threads: 2
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_LAB_CA') }}"
```

Database, schema, endpoint và chứng thư phải phù hợp tài nguyên được cấp; tên trên là giả định. Không đưa thư mục `config/`, secret, `.venv/`, `target/` hoặc `logs/` vào Git. Nếu môi trường dùng chính sách kết nối khác, thay cấu hình theo hợp đồng đã được quản trị xác nhận.

Tạo `models/stg_lab_orders.sql`:

```sql
with fixture(order_id, order_date, order_status, gross_amount, refund_amount) as (
    values
        (1, date '2026-11-01', 'paid', 120, 0),
        (2, date '2026-11-01', 'paid', 80, 20),
        (3, date '2026-11-02', 'pending', 50, 0)
)

select
    order_id,
    order_date,
    cast(order_status as text) as order_status,
    cast(gross_amount as numeric(12, 2)) as gross_amount,
    cast(refund_amount as numeric(12, 2)) as refund_amount
from fixture
```

Mọi số tiền dùng cùng đơn vị quy ước; hoàn tiền ở đây được biểu diễn bằng số dương cần trừ khỏi gross. Không có xử lý tỷ giá. Grain của staging là một dòng cho mỗi đơn hàng trong fixture.

Tạo `models/fct_lab_revenue.sql` với **lỗi có chủ đích**:

```jinja
{% set accepted_status = var('accepted_status', 'paid') %}
{% if accepted_status not in ['paid', 'pending'] %}
    {% do exceptions.raise_compiler_error('accepted_status chi nhan paid hoac pending trong lab') %}
{% endif %}

select
    order_date,
    count(*) as orders_count,
    sum(gross_amount - refund_amout) as net_revenue
from {{ ref('stg_lab_orders') }}
where order_status = '{{ accepted_status }}'
group by order_date
```

Tên đúng của cột là `refund_amount`, trong khi model downstream đang viết `refund_amout`. Khoan sửa ngay nếu mục tiêu là thực hành đọc bằng chứng. Lỗi này được chọn vì không cần dữ liệu ngoài mà vẫn thể hiện ranh giới giữa render SQL và kiểm tra SQL ở database.

## 7. Từ compile đạt đến lỗi database

Mở PowerShell ở gốc dự án. Giả định runtime đã ở `.venv`, kết nối và biến môi trường đã được cấp trong chính phiên shell này:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_sql_debug_lab',
    '--target', 'dev'
)
$runVars = "{accepted_status: 'paid'}"
```

Đầu tiên dựng đúng upstream để tránh trộn lỗi thiếu relation với lỗi tên cột:

```powershell
& $dbt run @common --vars $runVars --select stg_lab_orders --target-path target/diag_upstream --log-path logs/diag_upstream
if ($LASTEXITCODE -ne 0) { throw 'Upstream chua duoc dung thanh cong' }
```

Tiếp theo biên dịch model lỗi:

```powershell
& $dbt compile @common --vars $runVars --select fct_lab_revenue --target-path target/diag_compile --log-path logs/diag_compile
if ($LASTEXITCODE -ne 0) { throw 'Compile that bai; can chan doan truoc khi tiep tuc' }
```

Với mã tối thiểu này, kỳ vọng compile có thể tạo ra SQL chứa `refund_amout`. Nếu compile thực tế lỗi, không giả vờ đã đạt: đọc lỗi và xử lý ngữ cảnh trước. Đặc biệt, adapter hoặc cấu hình ngoài ví dụ có thể thêm hành vi biên dịch khác.

Mở tệp SQL dưới `target/diag_compile/compiled/de_sql_debug_lab/models/`. Nội dung cần đối chiếu gồm:

- `ref()` đã trỏ đúng staging trong vùng lab chưa?
- Filter đã thành `order_status = 'paid'` chưa?
- Tên cột `refund_amout` có còn trong SQL không?
- SQL và artifact có thuộc đúng lệnh compile vừa gọi không?

Sau đó thử chạy riêng model có lỗi trong schema thực hành:

```powershell
& $dbt run @common --vars $runVars --select fct_lab_revenue --target-path target/diag_run_bad --log-path logs/diag_run_bad
$failureExitCode = $LASTEXITCODE
if ($failureExitCode -eq 0) { throw 'Loi ten cot du kien khong xuat hien; can doi chieu lai ma va moi truong' }
```

Kỳ vọng database báo cột `refund_amout` không tồn tại. Thông điệp và số dòng cụ thể tùy phiên bản, adapter và câu lệnh bọc; đây không phải bản log đã được thu sẵn. Ghi lại lỗi thật, không thay nó bằng chuỗi lỗi minh họa của bài.

Lệnh `run` xây dựng model bằng SQL và materialization tương ứng trên target. Nó không tự chạy các data test của dự án. Xem [dbt run](https://docs.getdbt.com/reference/commands/run).

## 8. Nối vị trí lỗi với đúng SQL

Một thông báo lỗi có thể chứa nhiều vị trí:

| Vị trí | Chỉ đến đâu? | Cách sử dụng |
|---|---|---|
| Đường dẫn model nguồn | Tệp người phát triển quản lý | Tìm nơi cần sửa sau khi xác định nguyên nhân |
| Đường dẫn compiled/run | Sản phẩm SQL được sinh cho node | Đọc đúng SQL đã render hoặc được bọc |
| Số dòng/caret của database | Dòng trong statement database nhận được | Đối chiếu statement, không áp thẳng vào tệp nguồn |
| Node ID | Tài nguyên logic trong dbt | Nối result với manifest và DAG |
| Query ID, nếu được cung cấp | Truy vấn trên nền tảng dữ liệu | Đối chiếu query history theo quyền được cấp |

SQL materialization có thể thêm comment và DDL trước phần `SELECT`; macro cũng có thể tạo nhiều dòng. Vì vậy, lỗi “dòng 12” không nhất thiết là dòng 12 trong `models/fct_lab_revenue.sql`. Đừng sửa một dòng nguồn chỉ vì số dòng trùng nhau.

Cách lần theo ở lab:

1. Xác định node lỗi `model.de_sql_debug_lab.fct_lab_revenue`.
2. Lấy artifact/log thuộc invocation `diag_run_bad`.
3. Tìm statement của node và vị trí cột được báo lỗi.
4. So sánh với SQL compiled: lỗi tên cột đã tồn tại trong phần truy vấn dữ liệu.
5. So sánh upstream đã dựng: schema thực tế có `refund_amount`.
6. Sửa nguồn downstream thay vì thêm một cột sai tên vào upstream cho query chạy qua.

Với `ephemeral`, một upstream có thể được chèn thành CTE trong SQL downstream thay vì relation vật lý riêng. Khi đó lỗi trong phần CTE có thể được báo dưới node materialized phía downstream. Cần dùng tên CTE, SQL compiled và DAG để lần lại nguồn phát sinh, không chỉ dựa vào tên node ở dòng cuối.

Nếu vấn đề là macro dùng chung, xác định macro đã sinh ra đoạn SQL nào và những node nào dùng nó. Sửa cục bộ một bản SQL sinh ra sẽ không giải quyết các lần biên dịch tiếp theo hoặc các model khác cùng dùng macro đó.

## 9. Đọc mã lỗi database để chọn giả thuyết

PostgreSQL gán SQLSTATE gồm năm ký tự cho lỗi. Mã này hữu ích hơn việc chỉ tìm một câu thông báo vốn có thể thay theo ngôn ngữ. Một số mã thường gặp:

| SQLSTATE | Loại lỗi | Giả thuyết cần kiểm tra |
|---|---|---|
| `42703` | Cột không tồn tại | Lỗi chính tả, schema nguồn thay đổi, alias ngoài phạm vi |
| `42P01` | Relation không tồn tại | Chưa dựng upstream, target/schema sai, tên relation sai |
| `42601` | Cú pháp SQL | Macro sinh thiếu dấu phẩy/ngoặc, sai dialect |
| `42883` | Hàm/toán tử không được tìm thấy | Kiểu đối số hoặc hàm không phù hợp |
| `42501` | Thiếu quyền | Quyền đọc nguồn hoặc quyền tạo/thay đối tượng đích |
| `22012` | Chia cho 0 | Dữ liệu hoặc biểu thức không xử lý mẫu số 0 |
| `40001` | Serialization failure | Xung đột giao dịch theo mức cô lập |
| `40P01` | Deadlock | Vòng chờ khóa giữa các giao dịch |
| `57014` | Query bị hủy | Người dùng, timeout hoặc cơ chế điều phối hủy truy vấn |

Nguồn đối chiếu: [PostgreSQL error codes](https://www.postgresql.org/docs/current/errcodes-appendix.html). Không áp bảng này cho mọi warehouse; nền tảng khác có hệ mã và cơ chế truy vấn lịch sử khác.

Một mã lỗi tạo ra hướng điều tra, chưa tự cho biết bản sửa. Với `42501`, cần biết statement đang đọc bảng nguồn hay đang tạo view đích. Với `42P01`, cần đối chiếu tên relation đã được giải quyết và trạng thái upstream. Với `57014`, cần xem ai hủy, lúc nào và truy vấn có còn chạy không; tăng timeout không tự xử lý một join sai làm dữ liệu phình lớn.

Không retry lặp lại lỗi chính tả `42703` rồi kỳ vọng một lần sau thành công. Các lỗi giao dịch tạm thời có thể phù hợp một chính sách retry giới hạn, nhưng phải xem lại phạm vi giao dịch, tính an toàn khi chạy lại và tải. SQLSTATE không thay thế thiết kế idempotency của pipeline.

## 10. Tách lỗi truy vấn dữ liệu khỏi lỗi materialization

Giả sử truy vấn `SELECT` trong compiled chạy thủ công được nhưng dbt run vẫn thất bại. Một kết luận phù hợp là cần xem phần ngoài truy vấn, không phải “dbt bị lỗi” ngay lập tức.

Các lớp tiếp theo cần kiểm tra:

- Tài khoản/role trong SQL client có giống lần dbt chạy không?
- Có quyền tạo/thay view hoặc table ở đúng schema không?
- Relation cũ thuộc ai, có kiểu/cấu trúc gì, có đối tượng phụ thuộc không?
- Pre-hook/post-hook hoặc cấu hình cấp dự án có đang lỗi không?
- Có statement đổi tên, cấp quyền, dùng bảng tạm hoặc xử lý giao dịch bị thất bại không?
- Có job khác cùng ghi tên relation đó trong thời gian này không?

Một model materialized thành view không thực hiện cùng chuỗi thao tác với một model incremental. Thành công của `SELECT` riêng cũng không chứng minh một câu `MERGE`, thao tác thay bảng hoặc hook có thể thành công.

`target/run` giúp xem phần SQL xây dựng được ghi ra cho node, còn log/query history giúp xác định statement nào thực sự phát sinh lỗi. Với một số adapter hoặc macro động, không nên kỳ vọng chỉ một tệp run sẽ chứa toàn bộ hoạt động của invocation. Đối chiếu nhiều nguồn bằng chứng khi câu lệnh trong lỗi không xuất hiện trong compiled.

Cũng không mặc định model lỗi sẽ giữ nguyên mọi dữ liệu cũ hoặc rollback toàn bộ job. Hành vi phụ thuộc nền tảng, materialization và phạm vi giao dịch. Sau lỗi, xác minh trạng thái relation đích trước khi chạy lại hoặc kết luận dữ liệu phục vụ vẫn sẵn sàng.

## 11. Nối run results với manifest theo node ID

`run_results.json` ghi kết quả của invocation tạo nó. Mỗi phần tử có thể có `unique_id`, trạng thái, thời gian, thông điệp và phản hồi adapter. Thông tin chi tiết của node được nối qua `unique_id` sang manifest; không cần đoán bằng tên relation vật lý. `adapter_response` có cấu trúc khác theo adapter, không bảo đảm luôn có số dòng hoặc query ID dùng được. Xem [Run results JSON](https://docs.getdbt.com/reference/artifacts/run-results-json).

Ví dụ đọc bằng PowerShell trong lab:

```powershell
$caseRoot = Join-Path $projectDir 'target\diag_run_bad'
$resultsPath = Join-Path $caseRoot 'run_results.json'
$manifestPath = Join-Path $caseRoot 'manifest.json'

if (-not (Test-Path -LiteralPath $resultsPath)) {
    throw 'Khong co run_results moi; can doi chieu log va metadata truoc'
}
$runResults = Get-Content -LiteralPath $resultsPath -Raw | ConvertFrom-Json
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json

$runResults.results | Select-Object unique_id, status, execution_time, message

$nodeId = 'model.de_sql_debug_lab.fct_lab_revenue'
$node = $manifest.nodes.PSObject.Properties[$nodeId].Value
$node | Select-Object original_file_path, database, schema, alias, relation_name
$node.config.materialized
$node.depends_on.nodes
$node.compiled_code
```

Đường dẫn và ID trong ví dụ chỉ phù hợp dự án đã nêu. Nếu model đổi tên hoặc package khác, lấy `unique_id` thật từ result. Nếu lỗi xảy ra trước khi node biên dịch xong, một số thuộc tính SQL có thể chưa có; đừng diễn giải giá trị rỗng là một query trống đã chạy thành công.

Manifest mô tả tài nguyên và cấu hình của dự án, không chỉ những node được chọn thực thi. `original_file_path` giúp tìm nguồn; `depends_on.nodes` giúp theo phụ thuộc; các trường SQL biên dịch phụ thuộc trạng thái xử lý node và schema artifact của phiên bản. Xem [Manifest JSON](https://docs.getdbt.com/reference/artifacts/manifest-json).

Trước khi nối hai tệp, đối chiếu `metadata` và ngữ cảnh. Nếu manifest thuộc một compile trước khi sửa còn run results thuộc một run sau sửa, phép nối theo cùng ID vẫn có thể thành công về kỹ thuật nhưng bằng chứng không còn nhất quán. Tên node ổn định không thay thế định danh invocation và phiên bản mã nguồn.

Một result `success` trong invocation `compile` có nghĩa khác với `success` trong invocation `run`. Phải đọc lệnh tạo artifact và giai đoạn xử lý; không chỉ lọc mọi status thành một bảng “model đã xây dựng”. Cũng không coi `rows_affected = -1` khi tạo view là bằng chứng view có âm một dòng dữ liệu.

## 12. Đọc log khi có nhiều node chạy song song

dbt phát sinh sự kiện ở console và log file. Trong nhánh của bài, `logs/dbt.log` cung cấp ngữ cảnh chi tiết; vị trí thực tế có thể đã được đổi. Dòng log gồm thời điểm và ngữ cảnh thread giúp theo dõi công việc, nhưng output của nhiều thread có thể xen kẽ. Xem [Events and logs](https://docs.getdbt.com/reference/events-logging).

Trong lab có thể tìm các đoạn liên quan bằng `rg` nếu công cụ đã có:

```powershell
rg -n 'fct_lab_revenue|refund_amout' logs/diag_run_bad/dbt.log
```

Các dòng tìm được là điểm vào, không phải toàn bộ câu chuyện. Đọc thêm ngữ cảnh trước/sau để biết statement, kết nối và lỗi gốc. Không ghép hai dòng có cùng thread ở hai invocation khác nhau thành một truy vấn.

Khi thông tin hiện có chưa đủ, có thể thu một lần tái hiện có chủ đích với debug logging trong vùng lab:

```powershell
& $dbt run @common --vars $runVars --select fct_lab_revenue --debug --log-format json --target-path target/diag_run_bad_json --log-path logs/diag_run_bad_json
$debugExitCode = $LASTEXITCODE
```

Không cần gọi lại lệnh này nếu đã đủ bằng chứng. `--debug` tăng thông tin hiển thị/logging; nó khác lệnh `dbt debug` dùng kiểm tra thiết lập và kết nối. JSON giúp hệ thống xử lý sự kiện nhưng schema có thể khác theo phiên bản; không ép mọi dòng vào một tập trường giả định chung cho mọi runtime. Xem [Logs configuration](https://docs.getdbt.com/reference/global-configs/logs).

Những câu hỏi nên trả lời khi đọc log:

1. Invocation bắt đầu khi nào, dùng runtime/adapter và target nào?
2. Model nào được chọn, có thật sự bắt đầu hay bị bỏ qua?
3. Statement lỗi thuộc query model, DDL, hook hay truy vấn introspection?
4. Database trả mã/thông điệp nào đầu tiên cho node đó?
5. Có statement rollback, cleanup hoặc lỗi thứ cấp theo sau không?
6. Các node downstream thất bại độc lập hay chỉ không được chạy vì upstream?

Trong một job có nhiều nhánh, có thể có hơn một lỗi gốc. Thứ tự timestamp hỗ trợ phân tích nhưng không tự chứng minh quan hệ nhân quả. Kết hợp DAG, node ID, thông điệp và trạng thái node để chọn phạm vi sửa.

Nếu truy vấn đã được gửi nhưng client mất kết nối, trạng thái tiến trình dbt có thể không đủ để xác định truy vấn nền tảng đã dừng. Người vận hành cần đối chiếu query history theo quyền được cấp trước khi retry một công việc ghi dữ liệu.

## 13. Tái hiện SQL trong client mà giữ đúng ngữ cảnh

Chạy SQL compiled trong SQL client có thể giúp thu nhỏ lỗi, nhưng phép thử chỉ có giá trị khi ngữ cảnh tương ứng. Đối chiếu tối thiểu database, schema nguồn/đích, user/role, tham số, trạng thái relation và dữ liệu đầu vào.

Trong client PostgreSQL có thể quan sát:

```sql
select current_database() as connected_database,
       current_user as connected_user;

show search_path;
show statement_timeout;
```

Không đưa kết quả chứa thông tin môi trường ra ngoài phạm vi được phép. Mục tiêu là so sánh, không sao chép credential của một tài khoản quyền cao để làm cho query chạy được.

Với lab, trước hết xác nhận cột staging:

```sql
select column_name, data_type
from information_schema.columns
where table_schema = 'dbt_lan'
  and table_name = 'stg_lab_orders'
order by ordinal_position;
```

Sau đó có thể cô lập phần biểu thức gây lỗi:

```sql
select gross_amount, refund_amount
from dbt_lan.stg_lab_orders
where order_status = 'paid';
```

Nếu hai cột đúng tồn tại, đối chiếu với `refund_amout` trong compiled. Bằng chứng hỗ trợ giả thuyết chính tả, thay vì giả thuyết upstream thiếu dữ liệu. Việc đổi `search_path` không sửa được một tên cột đã gõ sai.

Khi query dài, thu nhỏ theo cấu trúc: giữ FROM/JOIN và từng CTE cần thiết, kiểm tra projection, điều kiện, phép tính và tổng hợp. Mỗi bước phải bảo toàn những yếu tố liên quan đến lỗi. Nếu bỏ một JOIN rồi lỗi biến mất, cần xem cột/alias/grain của JOIN đó, không kết luận việc bỏ JOIN là bản sửa hợp lệ.

`LIMIT` không phải bảo đảm truy vấn nhẹ: nền tảng vẫn có thể phải thực hiện nhiều công việc trước khi trả số dòng giới hạn, đặc biệt khi có join, sort hoặc aggregate. Tương tự, `EXPLAIN ANALYZE` thực thi truy vấn; không dùng như một thao tác xem kế hoạch vô tác động. Với dữ liệu thật, chọn phạm vi và hạn mức theo chính sách môi trường.

Không dán nguyên SQL DDL/DML từ `target/run` vào client production chỉ để thử. Tái hiện bằng phần truy vấn đọc nhỏ trong vùng được cấp nếu đủ chẩn đoán; khi vấn đề nằm ở quyền hoặc materialization, cần kiểm tra thao tác tương ứng trong đích thử nghiệm phù hợp.

## 14. Sửa nguồn và kiểm chứng ba lớp

Trong `models/fct_lab_revenue.sql`, thay đúng tên cột:

```sql
sum(gross_amount - refund_amount) as net_revenue
```

Giữ nguyên fixture và filter `accepted_status = 'paid'` để kết quả trước/sau có cùng phạm vi. Không sửa đồng thời trạng thái chấp nhận hoặc số tiền nguồn chỉ để nhận được một tổng mong muốn.

### 14.1. Kiểm tra SQL mới

```powershell
& $dbt compile @common --vars $runVars --select fct_lab_revenue --target-path target/diag_compile_fixed --log-path logs/diag_compile_fixed
if ($LASTEXITCODE -ne 0) { throw 'Compile sau sua chua dat' }
```

Mở artifact mới, xác nhận tên đúng đã xuất hiện, filter và relation upstream vẫn giữ nguyên. Một compiled cũ còn tên sai ở thư mục `diag_compile` không có nghĩa lần biên dịch mới thất bại; cần đọc đúng thư mục.

### 14.2. Kiểm tra khả năng thực thi

```powershell
& $dbt run @common --vars $runVars --select fct_lab_revenue --target-path target/diag_run_fixed --log-path logs/diag_run_fixed
if ($LASTEXITCODE -ne 0) { throw 'Model sau sua van loi' }
```

Vì staging đã được dựng và không thay, lần này chọn riêng downstream để giữ phạm vi nhỏ. Nếu upstream đã đổi hoặc chưa tồn tại, phải dựng phần phụ thuộc cần thiết. Không giả định `--select fct_lab_revenue` tự tạo mọi parent.

Dấu `+` đứng trước selector có thể mở rộng sang ancestors; đứng sau mở rộng sang descendants. Trước khi dùng `+fct_lab_revenue` trên dự án thật, xem phạm vi được mở rộng vì ancestors có thể lớn hoặc có tác động ghi khác. Xem [Graph operators](https://docs.getdbt.com/reference/node-selection/graph-operators).

### 14.3. Kiểm tra nội dung nghiệp vụ

Truy vấn view trong database lab:

```sql
select order_date, orders_count, net_revenue
from dbt_lan.fct_lab_revenue;
```

Với `accepted_status = 'paid'`, kỳ vọng:

| order_date | orders_count | net_revenue |
|---|---|---|
| 2026-11-01 | 2 | 180.00 |

Phép tính là `(120 - 0) + (80 - 20) = 180`. Đơn pending ngày 2 không nằm trong phạm vi. Nếu sửa thành `sum(gross_amount)` thì query có thể chạy nhưng tổng là 200; đó là sai logic theo hợp đồng fixture.

Để lưu phép kiểm tra hồi quy cho đúng trường hợp fixture mặc định, tạo `tests/assert_lab_revenue.sql`:

```sql
with inspected as (
    select
        count(*) as observed_rows,
        coalesce(
            sum(
                case
                    when order_date = date '2026-11-01'
                     and orders_count = 2
                     and net_revenue = 180.00
                    then 1 else 0
                end
            ),
            0
        ) as expected_rows
    from {{ ref('fct_lab_revenue') }}
)

select *
from inspected
where observed_rows <> 1
   or expected_rows <> 1
```

Test dựa trên kết quả tính tay của fixture, không chép lại phép tổng hợp từ model. Nó yêu cầu đúng một dòng và đúng nội dung; relation rỗng cũng vi phạm.

Chạy test với cùng bộ biến paid:

```powershell
& $dbt test @common --vars $runVars --select fct_lab_revenue --target-path target/diag_test_fixed --log-path logs/diag_test_fixed
if ($LASTEXITCODE -ne 0) { throw 'Doi soat fixture chua dat' }
```

Test này cố định hợp đồng paid của bài. Nếu chủ đích kiểm tra trạng thái pending, cần thiết kế trường hợp và kỳ vọng riêng; không dùng test paid rồi giải thích mọi lỗi là lỗi thực thi model.

## 15. Một quy trình chẩn đoán có thể lặp lại

```mermaid
flowchart TD
    A[Nhận lỗi và giữ bằng chứng invocation] --> B[Xác định node và giai đoạn lỗi]
    B --> C{SQL đã được dựng chưa?}
    C -->|Chưa| D[Kiểm tra cấu hình, Jinja, biến và DAG]
    C -->|Đã dựng| E[Đọc compiled, run và statement lỗi]
    E --> F{Lỗi thuộc lớp nào?}
    F --> G[Tên relation, cột, kiểu hoặc cú pháp]
    F --> H[Quyền, materialization hoặc hook]
    F --> I[Tài nguyên, khóa hoặc kết nối]
    D --> J[Tái hiện nhỏ và sửa nguồn đúng lớp]
    G --> J
    H --> J
    I --> J
    J --> K[Kiểm tra SQL mới, thực thi và kết quả]
    K --> L[Lưu bằng chứng, phạm vi và phần còn lại]
```

Quy trình này không yêu cầu chạy lại toàn bộ dự án sau mỗi giả thuyết. Ưu tiên phép kiểm tra nhỏ đủ phân biệt các nguyên nhân. Ví dụ, kiểm tra schema staging giúp phân biệt lỗi tên cột với thay đổi schema; thử quyền tạo view trong vùng lab giúp phân biệt quyền đọc với quyền ghi.

Sau một sửa đổi có tác động rộng, phạm vi xác minh cũng phải phù hợp. Sửa một tên cột cục bộ khác với sửa macro dùng chung, quy tắc schema hoặc credential. Trường hợp sau cần xác định các node/ngữ cảnh chịu ảnh hưởng rồi chọn kiểm chứng đại diện theo rủi ro và hợp đồng dữ liệu.

Không thay lỗi bằng dữ liệu giả, bỏ một filter nghiệp vụ hoặc tắt test chỉ để job kết thúc thành công. Nếu quyết định thay đổi hợp đồng là cần thiết, phải mô tả như một thay đổi hành vi với kỳ vọng mới, không gọi đó là bản sửa thuần kỹ thuật cho lỗi cũ.

## 16. Phân biệt sửa lỗi với che triệu chứng

| Cách xử lý hấp tấp | Vì sao chưa giải quyết nguyên nhân | Cách tiếp cận có bằng chứng |
|---|---|---|
| Sửa tệp compiled | Sản phẩm sinh ra sẽ bị ghi lại | Sửa nguồn/macro/cấu hình đã sinh SQL |
| Tạo thêm cột `refund_amout` | Lan truyền tên sai vào hợp đồng dữ liệu | Đối chiếu schema, sửa đúng tên ở model |
| Dùng tài khoản quản trị để mọi query chạy | Che lỗi phân quyền và tăng phạm vi tác động | Xác định statement và quyền tối thiểu cần thiết |
| Tăng timeout cho mọi lỗi chậm | Có thể che join nhân bản hoặc truy vấn kém hiệu quả | Kiểm tra phạm vi, kế hoạch, tải và ngữ cảnh khóa |
| Retry mọi lỗi cùng một cách | Lỗi xác định như sai tên cột sẽ lặp lại | Phân loại lỗi và thiết kế retry theo trường hợp |
| Thêm `distinct` để hết dòng trùng | Có thể che sai grain hoặc JOIN nhiều-nhiều | Kiểm tra khóa và cardinality trước/sau JOIN |
| Full refresh để chữa mọi lỗi | Có thể tốn tài nguyên và thay dữ liệu ngoài phạm vi | Xác định vấn đề có thật sự liên quan trạng thái incremental không |
| Bỏ test hoặc đổi kỳ vọng cho khớp dữ liệu sai | Chỉ làm mất tín hiệu kiểm soát | Đối chiếu hợp đồng và dữ kiện độc lập |
| Chạy lại toàn DAG ngay | Mở rộng tác động khi chưa biết nguyên nhân | Tái hiện nhỏ, sửa đúng lớp, rồi xác minh phạm vi ảnh hưởng |

Đôi khi một biện pháp tạm thời là cần thiết để khôi phục phục vụ, nhưng cần tách nó khỏi bản sửa nguyên nhân. Chẳng hạn dừng job xung đột có thể giảm deadlock hiện tại, còn thiết kế thứ tự ghi và lịch chạy mới giải quyết nguy cơ lặp lại. Biên bản cần nêu rõ đây là khôi phục tạm thời hay đã thay đổi cơ chế gây lỗi.

Với model incremental, trạng thái relation cũ có thể ảnh hưởng SQL và hành vi chạy. Một lần dựng mới trên schema trống không luôn tái hiện đường đi khi relation đã tồn tại. Nếu lỗi phụ thuộc trạng thái, ghi lại trạng thái cần có và thiết kế phép thử tương ứng trong vùng được phép. Không dùng việc một schema mới chạy được để kết luận dữ liệu hiện hữu đã được sửa.

Trong lakehouse hoặc warehouse khác PostgreSQL, còn cần kiểm tra các khái niệm tương ứng như catalog, dataset, quyền trên storage, schema evolution và cơ chế commit của nền tảng. Giữ phương pháp truy vết node → SQL → statement → phản hồi nền tảng; thay công cụ quan sát và mã lỗi cho đúng engine.

## 17. Biên bản chẩn đoán đủ để bàn giao

Một người khác cần biết lỗi nào đã được xác định, bằng chứng hỗ trợ ra sao và bản sửa đã được kiểm chứng đến đâu. Mẫu sau có các trường kết quả để trống có chủ đích:

```yaml
incident_scope: 'Lab fct_lab_revenue'
source_revision_before: '<ma-phien-ban-truoc-sua>'
source_revision_after: '<ma-phien-ban-sau-sua>'
runtime_version: '<phien-ban-da-quan-sat>'
adapter_version: '<phien-ban-da-quan-sat>'
profile: 'de_sql_debug_lab'
target: 'dev'
resolved_output_schema: '<schema-thuc-te>'
selected_node: 'model.de_sql_debug_lab.fct_lab_revenue'
nonsecret_variables:
  accepted_status: 'paid'
input_data: 'Inline fixture 3 orders cua bai'
failed_invocation: '<id-hoac-dinh-danh-run-thuc-te>'
failed_artifacts: 'target/diag_run_bad'
failed_logs: 'logs/diag_run_bad'
observed_database_error: '<ma-va-thong-diep-thuc-te>'
root_cause: '<ket-luan-dua-tren-bang-chung>'
change_applied: '<thay-doi-nguon-da-thuc-hien>'
compile_verification: '<chua-chay-hoac-ket-qua-thuc-te>'
execution_verification: '<chua-chay-hoac-ket-qua-thuc-te>'
result_verification: '<chua-chay-hoac-ket-qua-thuc-te>'
remaining_limits: '<phan-chua-duoc-kiem-chung>'
```

Đối với ví dụ, nếu đã quan sát đủ bằng chứng, nguyên nhân có thể được mô tả là model downstream tham chiếu `refund_amout` trong khi staging cung cấp `refund_amount`. Bản sửa là đổi tham chiếu trong nguồn downstream. Chưa được ghi “đã khắc phục” chỉ vì nhìn thấy lỗi chính tả nếu chưa có kết quả kiểm chứng tương ứng.

Lưu cả bằng chứng trước sửa và sau sửa theo định danh riêng. Kết quả lỗi giúp giải thích nguyên nhân; kết quả thành công sau sửa giúp chứng minh bản sửa đã tác động. Không giữ hai tệp cùng tên rồi để lần sau ghi đè, khiến người nhận không thể phân biệt.

Exit code là một tín hiệu của invocation. Theo tài liệu nhánh dbt tương ứng, 0 biểu diễn hoàn tất không lỗi; mã khác 0 biểu diễn lỗi hoặc kết thúc không thành công theo loại được quy định. Hệ thống điều phối cần nhận tín hiệu này, đồng thời lưu trạng thái node và phạm vi thực sự được chọn. Một invocation không chọn tài nguyên mong muốn không trở thành phép kiểm chứng nghiệp vụ chỉ nhờ exit code 0. Xem [Exit codes](https://docs.getdbt.com/reference/exit-codes).

Nếu bằng chứng chỉ bao phủ lab fixture, ghi rõ chưa kiểm tra dữ liệu thật, tải lớn, hook ngoài ví dụ hoặc chạy đồng thời. Nếu chưa có quyền truy cập hệ thống, báo trạng thái chưa tái hiện và liệt kê bằng chứng còn thiếu thay vì suy đoán một nguyên nhân đã chắc chắn.

## 18. Bài tập tự thực hành

### Bài A — Đọc các dạng SQL

Dùng hai model của lab và bộ biến `accepted_status: 'paid'`.

1. Chỉ ra đoạn nào trong SQL nguồn cần dbt giải quyết trước khi gửi tới database.
2. Dự đoán tên cột sai có còn trong SQL compiled hay không.
3. Giải thích vì sao một lỗi báo ở dòng DDL không thể được áp thẳng vào cùng số dòng của tệp model.
4. Nêu hai thông tin có thể làm relation được `ref()` giải quyết khác giữa hai lần chạy.
5. Nếu dùng tên custom schema `finance`, bạn cần kiểm tra tên schema cuối ở đâu thay vì tự đoán chỉ là `finance`?

### Bài B — Tái hiện và sửa lỗi có chủ đích

Nếu đã có tài nguyên lab phù hợp, thực hiện các bước:

1. Dựng staging và ghi lại ngữ cảnh kết nối.
2. Compile downstream có lỗi; giữ SQL biên dịch.
3. Run downstream có lỗi; giữ thông điệp database, artifact và log của đúng invocation.
4. Nối result với manifest theo node ID; chỉ ra nguồn và relation liên quan.
5. Sửa đúng tên cột trong nguồn, không sửa fixture.
6. Compile/run lại, rồi kiểm tra dữ liệu và singular test paid.
7. Viết biên bản phân biệt kết quả kỳ vọng và kết quả đã quan sát.

Nếu chưa có tài nguyên, làm phần phân tích và tính tay; đánh dấu các bước chạy là chưa thực hiện. Không dùng một log tự viết để điền thay bằng chứng thực thi.

### Bài C — Phân loại ba tình huống

Các tình huống độc lập, không cộng dồn:

- **Tình huống 1:** dbt báo không tìm thấy node trong `ref('stg_lab_order')`; chưa có statement tạo model được gửi đi.
- **Tình huống 2:** SQL compiled dùng đúng cột và chạy được trong client với tài khoản A, nhưng dbt dùng tài khoản B báo thiếu quyền khi tạo view ở schema đích.
- **Tình huống 3:** run thành công, hai đơn paid được tổng gross là 200, trong khi hợp đồng tính net sau refund.

Với mỗi tình huống, nêu lớp lỗi, bằng chứng tiếp theo cần lấy và điều gì không được kết luận từ thông tin hiện có.

### Bài D — Theo quan hệ phụ thuộc

Giả định DAG là `stg_lab_orders → fct_lab_revenue → mart_daily`. Một invocation ghi nhận:

| Node | Trạng thái giả định |
|---|---|
| stg_lab_orders | success |
| fct_lab_revenue | error, cột không tồn tại |
| mart_daily | skipped vì upstream |

1. Node nào cần điều tra trước?
2. Có cần sửa mã `mart_daily` chỉ từ bảng trạng thái này không?
3. Sau khi sửa fct, vì sao lần kiểm chứng có thể cần bao gồm mart?
4. Nếu compile của fct đã đạt trước đó, điều này có bác bỏ lỗi database không?
5. Vì sao không dùng tổng thời gian cả invocation làm thời gian riêng của fct?

### Bài E — Nhận diện bằng chứng không cùng lần chạy

Bạn có một manifest từ commit trước, một run results sau sửa và một tệp log chứa nhiều invocation. Tên node giống nhau trong cả ba nguồn.

Hãy nêu cách phát hiện và xử lý sự không nhất quán trước khi kết luận bản sửa đã đúng. Sau đó đề xuất cách đặt thư mục artifact/log cho hai lần “trước sửa” và “sau sửa” để người khác có thể đọc lại.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

`ref()` và `var()` cần được giải quyết theo ngữ cảnh; Jinja tạo điều kiện hoặc giá trị literal trong SQL tương ứng. Tên sai `refund_amout` nằm trong phần SQL thông thường nên không tự được dbt sửa thành cột đúng. Với ví dụ không có cơ chế kiểm tra cột bổ sung, nó có thể tồn tại đến lúc database phân tích statement.

Dòng lỗi của database thuộc statement nhận được, có thể gồm comment và DDL do materialization thêm. Cần tìm statement rồi đối chiếu đoạn SQL, không sửa tệp nguồn theo một số dòng trùng ngẫu nhiên.

Target/database/schema, custom alias hoặc macro đặt tên có thể làm tên relation khác. Với custom schema, kiểm tra quy tắc tạo tên và relation được giải quyết trong artifact/log; không mặc định custom schema thay hoàn toàn target schema.

### Đối chiếu bài B

Bằng chứng mong muốn nối được chuỗi: upstream có cột `refund_amount`; SQL downstream sau render vẫn tham chiếu `refund_amout`; database từ chối tên đó; bản sửa nguồn đổi sang tên đúng; SQL mới, run và đối soát sau sửa đạt trong cùng hợp đồng paid.

Kết quả tính tay đúng là 2 đơn ngày 2026-11-01, net 180.00. Một query không trừ refund sẽ cho 200 và không đáp ứng hợp đồng. Biên bản chỉ được ghi đạt khi có quan sát thực tế; nếu chỉ phân tích tĩnh thì ghi là phân tích tĩnh.

### Đối chiếu bài C

1. Lỗi thuộc lớp phân tích/phụ thuộc dự án do tên node trong `ref()` không khớp. Kiểm tra tên resource, đường dẫn và manifest phù hợp. Chưa có cơ sở kết luận database thiếu quyền hoặc phải tạo một bảng mới theo tên gõ sai.
2. Lỗi đang liên quan danh tính/quyền materialization. Cần statement thực tế, database/schema đích, user/role của dbt và quyền tương ứng. Thành công của client tài khoản A chưa chứng minh tài khoản B có cùng quyền.
3. Lỗi logic nghiệp vụ dù khả năng thực thi đạt. Cần đối chiếu công thức, dữ liệu refund và test tính từ hợp đồng độc lập. Không sửa bằng cách tăng timeout hoặc cấp quyền rộng hơn.

### Đối chiếu bài D

Điều tra `fct_lab_revenue` trước vì đây là node phát sinh lỗi được nêu. `mart_daily` bị bỏ qua là hậu quả theo DAG; bảng chưa chứng minh mã mart sai. Sau khi sửa fct, cần xác minh mart trong phạm vi phù hợp vì thay đổi cột/dữ liệu upstream có thể ảnh hưởng khả năng chạy và kết quả downstream.

Compile đạt không bác bỏ lỗi database: render SQL và kiểm tra cột/thao tác thực thi là các lớp khác nhau. Thời gian invocation còn chứa parsing, biên dịch, các node khác và overhead; dùng timing của node/statement tương ứng khi phân tích thời gian fct.

### Đối chiếu bài E

Đối chiếu commit hoặc mã gói triển khai, metadata invocation, thời điểm, lệnh, target, biến và đường dẫn. Tên node giống nhau chỉ giúp nhận diện tài nguyên, không chứng minh các tệp ghi cùng một trạng thái mã nguồn.

Nếu không ghép được bằng chứng, giữ nguyên và ghi rõ giới hạn; thu lại một lần tái hiện nhỏ có định danh nếu được phép và cần thiết. Có thể dùng `target/before_fix`, `logs/before_fix` rồi `target/after_fix`, `logs/after_fix`, kèm mã invocation trong biên bản. Trong hệ thống thật nên thêm mã job/lần chạy để tránh va chạm giữa nhiều người hoặc runner.

## 20. Tiêu chí kết thúc một lần chẩn đoán

Một lần chẩn đoán có thể bàn giao khi đã làm rõ:

- Node, invocation và giai đoạn xảy ra lỗi.
- SQL thực tế và ngữ cảnh đủ để giải thích thông điệp database hoặc lỗi dbt.
- Nguyên nhân được hỗ trợ bằng bằng chứng, cùng sự khác biệt giữa nguyên nhân và hậu quả downstream.
- Nơi sửa trong nguồn/cấu hình/hợp đồng và phạm vi tài nguyên chịu ảnh hưởng.
- Kết quả kiểm chứng SQL, khả năng thực thi và nội dung dữ liệu phù hợp với thay đổi.
- Artifact/log được lưu nhất quán và những phần còn chưa xác minh.

Với bài lab, một tên cột được sửa đúng mới là phần thay đổi mã. Việc khẳng định khắc phục còn cần SQL sau sửa, kết quả run và phép đối soát 180 theo fixture paid. Giữ ba lớp bằng chứng này giúp nhóm Data Engineering đưa việc xử lý lỗi dbt vào quy trình vận hành có thể kiểm tra lại, trước khi mở rộng kết luận sang dữ liệu nguồn thật hoặc lịch chạy production.