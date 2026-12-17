# Kiểm tra độ tươi nguồn và xử lý cảnh báo theo mức ảnh hưởng

## 1. Kiểm tra nguồn có mới là một quyết định vận hành

Một bảng có thể đúng kiểu, không trùng khóa và có đầy đủ các cột, nhưng dữ liệu mới nhất đã dừng từ ba giờ trước. Nếu pipeline tiếp tục dựng dashboard như thường lệ, người dùng có thể hiểu số liệu cũ là trạng thái hiện tại. Kiểm tra độ tươi nguồn giúp phát hiện loại chậm trễ này trước hoặc trong quá trình phục vụ dữ liệu.

Tuy nhiên, một timestamp mới không chứng minh lô đã nạp đủ. Một dòng heartbeat hoặc một partition mới có thể làm giá trị lớn nhất trông rất mới, trong khi phần dữ liệu quan trọng khác còn thiếu. Cách chọn marker và chính sách phản ứng vì vậy quan trọng ngang với cú pháp YAML.

Sau bài học, bạn có thể:

- Chọn timestamp hoặc dấu mốc hoàn tất phù hợp với ý nghĩa độ tươi cần đo.
- Khai báo source freshness, chạy đúng nguồn và đọc bằng chứng của một lần đo.
- Phân biệt pass, warn, error do trễ, lỗi đo và nguồn chưa được kiểm tra.
- Chọn tần suất đo, ngưỡng và hành động theo mức ảnh hưởng tới consumer.
- Điều tra nguyên nhân, khôi phục và công bố lại dữ liệu bằng bằng chứng.

Bài dùng **dbt Core v1, mốc minh họa 1.10.13, adapter PostgreSQL tương thích và SQL PostgreSQL**. Dùng lệnh `dbt source freshness` cùng artifact `sources.json` của nhánh này. Các phiên bản dbt mới có thể có lệnh freshness cho cả model; không trộn cú pháp và khả năng của nhánh mới vào ví dụ v1. Xem [Source command](https://docs.getdbt.com/reference/commands/source).

Tất cả nguồn, consumer và cam kết thời gian trong bài là giả định học tập. Không có dataset ngoài được cung cấp. Các lệnh là hướng dẫn; chưa được chạy trên database thật trong quá trình soạn bài. Runtime, adapter và profile được giả định đã chuẩn bị cho vùng lab riêng.

## 2. Độ tươi đang đo mốc thời gian nào?

| Mốc | Câu hỏi được trả lời | Giới hạn |
|---|---|---|
| `event_at` | Sự kiện nghiệp vụ mới nhất xảy ra lúc nào? | Nguồn ít sự kiện có thể trông cũ dù ingestion vẫn hoạt động |
| `source_updated_at` | Hệ thống nguồn cập nhật dòng lần cuối khi nào? | Dữ liệu đến muộn hoặc marker không đổi có thể làm sai suy luận |
| `loaded_at` | Dòng được nạp vào nền tảng dữ liệu khi nào? | Một dòng mới không chứng minh toàn bộ lô mới đã đủ |
| `batch_completed_at` | Một lô đã xác nhận hoàn tất lúc nào? | Lô phải gắn với đúng tập dữ liệu/partition cần phục vụ |
| Thời điểm relation bị sửa | Đối tượng vật lý/metadata được cập nhật lúc nào? | Thao tác quản trị có thể không mang dữ liệu nghiệp vụ mới |
| Thời điểm mart được công bố | Consumer có bản phục vụ mới nhất lúc nào? | Cần xác minh dữ liệu đầu vào và chất lượng của bản đó |

Một nguồn giao dịch có thể nạp đều mỗi năm phút nhưng chứa các sự kiện xảy ra hôm qua do backfill. Độ mới theo loaded_at khi ấy khác độ mới theo event_at. Một nguồn tỷ giá chỉ được phát hành theo lịch cũng khác một dòng sự kiện liên tục.

Bài lab chọn loaded_at của dữ liệu đã nạp, rồi bổ sung ví dụ về lô hoàn tất. Đây là lựa chọn đo lường cụ thể, không phải quy tắc rằng mọi nguồn đều phải dùng cùng tên cột.

Trong warehouse hoặc lakehouse, hợp đồng ingestion nên nêu rõ ai tạo marker, có ghi lại khi retry không, timestamp có bị thay ở bước sao chép không và nguồn nào chứng minh lô hoàn tất. Nếu mỗi lần đọc đều gán `current_timestamp` cho loaded_at, phép đo sẽ luôn trông mới dù dữ liệu không thay đổi.

## 3. Cách tính tuổi dữ liệu và ngưỡng

Với loaded_at_field, ý tưởng phép đo là:

```text
max_loaded_at = timestamp lớn nhất trong tập nguồn được đo
age = thời điểm đo - max_loaded_at
```

Một truy vấn tương đương về mục tiêu trên PostgreSQL:

```sql
select max(loaded_at) as max_loaded_at,
       current_timestamp as snapshotted_at
from some_source;
```

Adapter thực hiện truy vấn và chuẩn hóa thời gian theo cơ chế của nó. Không lấy đồng hồ laptop rồi so với timestamp không rõ múi giờ để giải thích một sai lệch của runner. Triển khai mặc định của phép thu thập dùng max cùng timestamp hiện tại và có thể áp filter. Xem [Macro collect_freshness](https://raw.githubusercontent.com/dbt-labs/dbt-adapters/main/dbt-adapters/src/dbt/include/global_project/macros/adapters/freshness.sql).

Giả sử warn_after là 60 phút và error_after là 120 phút. Trong nhánh Core đã chọn, ngưỡng được xét theo điều kiện tuổi **lớn hơn** giới hạn, ưu tiên error trước warn:

| Tuổi quan sát chính xác | Trạng thái theo hai ngưỡng |
|---|---|
| 59 phút | pass |
| Đúng 60 phút | pass |
| 61 phút | warn |
| Đúng 120 phút | warn |
| 121 phút | error |

Đối chiếu triển khai [FreshnessThreshold của Core 1.10.13](https://raw.githubusercontent.com/dbt-labs/dbt-core/v1.10.13/core/dbt/artifacts/resources/v1/components.py). Thực hành thật có thêm giây, nên đừng dùng hai mốc nhìn giống nhau khi làm tròn phút để kết luận dbt so sai.

Cấu hình cần đầy đủ count/period; period dùng minute, hour hoặc day. Nên đặt ngưỡng cảnh báo thấp hơn ngưỡng lỗi theo cùng đơn vị quy đổi. `warn_after` không phải thời gian sẽ ngủ chờ, và `error_after` không tự tạo một lần retry. Chúng là tiêu chí đánh giá tại thời điểm phép đo được thực hiện.

## 4. Hợp đồng độ tươi khác lịch chạy và khác cam kết phục vụ

Ví dụ một nguồn được nạp mỗi 30 phút, còn báo cáo chấp nhận dữ liệu chậm tối đa 120 phút. Có thể chọn một ngưỡng cảnh báo sớm để nhóm xử lý trước khi vượt mức phục vụ. Việc chọn số cụ thể cần tính thời gian phát hiện, chẩn đoán, nạp bù và dựng downstream.

Một cách lập ngân sách giả định:

```text
Thời gian còn trước mức không chấp nhận được
    >= độ trễ phát hiện + thời gian phản ứng + thời gian khôi phục/công bố lại
```

Đây là quy tắc thiết kế của bài, không phải công thức dbt tự áp dụng. Nếu kiểm tra mỗi 30 phút, một lần vượt ngưỡng có thể mất gần 30 phút mới được phát hiện, chưa kể job kiểm tra lỗi hoặc bị xếp hàng. Bật ngưỡng rất chặt nhưng chỉ đo mỗi ngày không tạo khả năng phản ứng trong vài phút.

Cần phân biệt:

- **Lịch ingest:** khi nguồn dự kiến được nạp.
- **Lịch đo freshness:** khi hệ thống đánh giá tình trạng nguồn.
- **Lịch dựng downstream:** khi model/mart được cập nhật.
- **Lịch phục vụ:** lúc consumer cần một bản dữ liệu chấp nhận được.

Nguồn pass không chứng minh mart đã chạy sau lần nạp mới. Ngược lại, mart có thể đang giữ một bản đã được chấp nhận trước đó dù nguồn hiện tại bị trễ. Chính sách tiếp tục phục vụ bản cũ cần có giới hạn tuổi, nhãn thời điểm và người chịu trách nhiệm.

Lịch kinh doanh cũng quan trọng. Một nguồn chỉ phát hành vào ngày làm việc có thể cần kiểm tra mốc lô dự kiến hoặc lịch riêng. Ngưỡng “tuổi dòng cuối lớn hơn N giờ” là kiểm tra tuổi đơn giản, không tự hiểu ngày nghỉ, lịch phát hành hoặc hạn chót 08:00 của từng thị trường.

## 5. Tách trạng thái freshness khỏi mức ảnh hưởng

Một kết quả warn/error cho biết tuổi nguồn so với cấu hình, chưa tự là độ nghiêm trọng của sự cố. Cần xem nguồn đang phục vụ ai và khả năng thay thế nào có thật.

| Câu hỏi ảnh hưởng | Dữ kiện cần có |
|---|---|
| Consumer nào phụ thuộc? | Lineage, model trung gian, dashboard và tác vụ xuất dữ liệu |
| Cần quyết định lúc nào? | Hạn chót phục vụ, kỳ báo cáo, người dùng đang hoạt động |
| Phần dữ liệu nào thiếu? | Toàn nguồn hay một tenant, partition, vùng nghiệp vụ |
| Còn bản được chấp nhận không? | Mốc dữ liệu đã xác minh, tuổi và khả năng truy cập |
| Có thể khôi phục kịp không? | Trạng thái upstream, backlog, thời gian nạp và dựng lại |
| Ai xác nhận phục vụ lại? | Owner dữ liệu cùng owner consumer theo hợp đồng |

Một nguồn error ít được dùng trong ca hiện tại vẫn cần xử lý, nhưng có thể không cần cùng cách thông báo với một nguồn warn sắp làm lỡ hạn chót quan trọng. Ngược lại, tên nguồn có vẻ nhỏ không đủ để đánh giá ảnh hưởng nếu nó cấp dữ liệu cho một quyết định có thời hạn.

Nên gắn hai thông tin độc lập trong biên bản: trạng thái đo của dbt và mức ưu tiên xử lý theo ảnh hưởng. Không đổi error_after trong lúc sự cố chỉ để biến màu đỏ thành vàng; nếu cần điều chỉnh hợp đồng, thực hiện có lý do và quản lý phiên bản riêng.

## 6. Cấu hình nguồn trên nhánh dbt của bài

Ví dụ YAML tối thiểu:

```yaml
version: 2
sources:
  - name: ops_lab
    schema: dbt_freshness_lab
    config:
      loaded_at_field: loaded_at
      freshness:
        warn_after: {count: 60, period: minute}
        error_after: {count: 120, period: minute}
    tables:
      - name: payments_recent
```

`schema` trỏ vị trí nguồn; khai báo source không tạo bảng ở đó. `loaded_at_field` trong config là tên cột/biểu thức dùng cho phép đo, không phải thông báo rằng dbt sẽ nạp dữ liệu vào cột này. `freshness` đặt ngưỡng cho nguồn.

Cấu hình có thể được đặt ở mức source và ghi đè ở mức table. Với nhánh bài học, freshness nằm trong config từ v1.9; loaded_at_field nằm trong config từ v1.10. Không sao chép một cấu trúc cũ rồi bỏ qua cảnh báo phiên bản. Xem [Freshness config](https://docs.getdbt.com/reference/resource-configs/freshness).

Có thể đặt `freshness: null` để loại một bảng khỏi phép đo theo cấu hình, nhưng trạng thái đó phải được ghi là không kiểm tra, không phải pass. Việc không có kết quả cho một source cũng có thể do selector sai hoặc invocation lỗi; luôn đối chiếu danh sách nguồn cần đo với bằng chứng thật.

Trong ví dụ dùng PostgreSQL và cột loaded_at rõ ràng. Không mặc định bỏ cột này sẽ được adapter tự thay bằng metadata tương đương. Khả năng và ý nghĩa metadata khác theo nền tảng; tuổi relation vừa bị sửa không nhất thiết là tuổi dữ liệu đã nạp đầy đủ.

## 7. Fixture có thời gian cố định và giới hạn thực hành

Lab tạo một bảng vật lý chứa timestamp được tính đúng một lần từ đồng hồ database. Các view nguồn chỉ đọc bảng đó; chúng không tự gán lại loaded_at khi query. Vì vậy, tuổi dữ liệu tăng theo thời gian thật thay vì luôn giữ một số phút cố định.

Dùng ký hiệu T0 là thời điểm tạo bảng fixture:

| Source logic | Số dòng | Marker lớn nhất | Kỳ vọng khi đo trong 15 phút từ T0 |
|---|---|---|---|
| payments_recent | 2 | T0 - 10 phút | pass |
| orders_delayed | 2 | T0 - 90 phút | warn |
| inventory_stale | 1 | T0 - 180 phút | error |
| orders_partial | 1 | T0 - 10 phút | pass về tuổi marker, chưa đủ lô |
| future_marker | 1 | T0 + 60 phút | Timestamp tương lai cần kiểm tra riêng |
| missing_marker | 1 | NULL | Không có phép đo tuổi hợp lệ từ marker |

Hai dòng cuối là ca chẩn đoán bổ sung; không đưa vào lần đo baseline bốn nguồn đầu. Lô orders_partial có manifest dự kiến 100 dòng nhưng hiện chỉ có 1, trạng thái in_progress. Các feed khác trong manifest lab đã hoàn tất số dòng theo dữ kiện cho trước.

Mọi con số là giả định học tập. Không dùng các ngưỡng này làm cam kết mặc định cho một nguồn thật. Thực hiện kiểm tra baseline trong 15 phút sau tạo fixture để tuổi không đi qua các mốc kỳ vọng; nếu đã quá thời gian đó, tính lại từ timestamp thật hoặc dùng một schema lab mới. Không sửa timestamp của dữ liệu production để tạo một kết quả pass.

## 8. Chuẩn bị project và tạo nguồn lab

Cấu trúc tối thiểu:

```text
de_freshness_lab/
├── dbt_project.yml
├── config/
│   └── profiles.yml
└── models/
    └── sources.yml
```

Tạo `dbt_project.yml`:

```yaml
name: de_freshness_lab
version: '1.0.0'
config-version: 2
profile: de_freshness_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
```

Template profile cho vùng thực hành:

```yaml
de_freshness_lab:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_LAB_HOST') }}"
      port: 5432
      dbname: "{{ env_var('DBT_LAB_DATABASE') }}"
      user: "{{ env_var('DBT_LAB_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: dbt_freshness_lab
      threads: 2
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_LAB_CA') }}"
```

Endpoint, CA và credential phải do môi trường được cấp cung cấp. Nếu chính sách kết nối khác, dùng cấu hình đã được quản trị xác nhận. Database và schema riêng phải tồn tại; tài khoản lab cần quyền tạo các đối tượng fixture và đọc chúng. Giữ `config/`, secret, `.venv/`, `target/` và `logs/` ngoài Git.

Các câu SQL bên dưới được thực hiện trong SQL client đã kết nối đúng database lab. Chỉ dùng schema mới, chưa có các tên này. Không có lệnh drop, xóa hoặc ghi đè lịch sử để chuẩn bị bài.

```sql
create table dbt_freshness_lab.freshness_fixture as
with anchor as (
    select current_timestamp as fixture_anchor
), rows(feed, event_id, event_age_minutes, loaded_age_minutes) as (
    values
        ('payments', 'P01', 15, 10),
        ('payments', 'P02', 20, 10),
        ('orders', 'O01', 150, 90),
        ('orders', 'O02', 160, 90),
        ('inventory', 'I01', 200, 180),
        ('partial_orders', 'Q01', 15, 10),
        ('future', 'F01', 20, -60),
        ('missing', 'M01', 20, null::integer)
)
select
    r.feed,
    r.event_id,
    a.fixture_anchor - r.event_age_minutes * interval '1 minute' as event_at,
    a.fixture_anchor - r.loaded_age_minutes * interval '1 minute' as loaded_at,
    a.fixture_anchor
from rows r
cross join anchor a;

create view dbt_freshness_lab.payments_recent as
select * from dbt_freshness_lab.freshness_fixture where feed = 'payments';

create view dbt_freshness_lab.orders_delayed as
select * from dbt_freshness_lab.freshness_fixture where feed = 'orders';

create view dbt_freshness_lab.inventory_stale as
select * from dbt_freshness_lab.freshness_fixture where feed = 'inventory';

create view dbt_freshness_lab.orders_partial as
select * from dbt_freshness_lab.freshness_fixture where feed = 'partial_orders';

create view dbt_freshness_lab.future_marker as
select * from dbt_freshness_lab.freshness_fixture where feed = 'future';

create view dbt_freshness_lab.missing_marker as
select * from dbt_freshness_lab.freshness_fixture where feed = 'missing';
```

Tạo manifest lô giả định từ cùng mốc T0:

```sql
create table dbt_freshness_lab.batch_manifest as
with anchor as (
    select min(fixture_anchor) as fixture_anchor
    from dbt_freshness_lab.freshness_fixture
), batches(dataset, expected_rows, observed_rows, batch_status, age_minutes) as (
    values
        ('payments_recent', 2, 2, 'complete', 10),
        ('orders_delayed', 2, 2, 'complete', 90),
        ('inventory_stale', 1, 1, 'complete', 180),
        ('orders_partial', 100, 1, 'in_progress', null::integer)
)
select
    b.dataset,
    b.expected_rows,
    b.observed_rows,
    b.batch_status,
    a.fixture_anchor - b.age_minutes * interval '1 minute' as completed_at
from batches b
cross join anchor a;
```

Trong hệ thống thật, observed_rows phải được đo/đối soát từ cơ chế có trách nhiệm, không chỉ do một job tự ghi cùng một con số vào hai cột. Manifest cần gắn đúng mã lô, phạm vi và trạng thái commit; heartbeat của một pipeline khác không thay nó được.

Quan sát fixture:

```sql
select feed, count(*) as row_count,
       max(event_at) as latest_event_at,
       max(loaded_at) as latest_loaded_at
from dbt_freshness_lab.freshness_fixture
group by feed
order by feed;
```

Các view trả timestamp lưu trong bảng. Nếu thay bằng `select current_timestamp as loaded_at`, phép thử không còn mô phỏng một nguồn đã dừng nạp.

## 9. Khai báo sáu source và chạy baseline bốn source

Tạo `models/sources.yml`:

```yaml
version: 2
sources:
  - name: ops_lab
    schema: dbt_freshness_lab
    description: Nguon gia dinh de hoc freshness.
    config:
      loaded_at_field: loaded_at
      freshness:
        warn_after: {count: 60, period: minute}
        error_after: {count: 120, period: minute}
    tables:
      - name: payments_recent
      - name: orders_delayed
      - name: inventory_stale
      - name: orders_partial
      - name: future_marker
      - name: missing_marker
```

Sáu table ở đây là các relation nguồn đã tạo bằng SQL ở phần trước. Không có model phải được dựng mới chỉ để lệnh freshness đọc chúng. Ngược lại, viết YAML không tự nạp dữ liệu hoặc làm view tồn tại.

Mở PowerShell ở gốc project, trong phiên đã được cấp các biến kết nối:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_freshness_lab',
    '--target', 'dev'
)
$baselineSources = 'source:ops_lab.payments_recent source:ops_lab.orders_delayed source:ops_lab.inventory_stale source:ops_lab.orders_partial'
```

Chỉ rõ profile/target để tránh dùng cấu hình cá nhân hoặc schema khác. Đường dẫn executable trong `.venv` là giả định của lab; dùng đường dẫn đã được kiểm chứng nếu môi trường chuẩn bị khác.

```powershell
& $dbt parse @common --target-path target/lab_parse
if ($LASTEXITCODE -ne 0) { throw 'Cau hinh chua duoc phan tich thanh cong' }

& $dbt ls @common --resource-type source --select $baselineSources
if ($LASTEXITCODE -ne 0) { throw 'Khong liet ke duoc nguon baseline' }

& $dbt debug @common
if ($LASTEXITCODE -ne 0) { throw 'Ket noi lab chua dat' }
```

Đối chiếu đúng bốn nguồn được chọn. `ls` giúp xem lựa chọn tài nguyên; chưa chứng minh freshness đã được đo hoặc nguồn có dữ liệu. Tham chiếu [Selection syntax](https://docs.getdbt.com/reference/node-selection/syntax).

Thực hiện phép đo:

```powershell
& $dbt source freshness @common --select $baselineSources --target-path target/baseline_freshness --log-path logs/baseline_freshness
$baselineExitCode = $LASTEXITCODE
```

Không mặc định throw ở bước này chỉ vì mã khác 0: fixture cố ý có nguồn error. Phải đọc kết quả và xác định đó là nguồn quá ngưỡng hay lỗi quyền/cú pháp/kết nối. Đây là chuỗi thử có chủ đích; trong pipeline vận hành, cách chặn/đi tiếp phải theo chính sách đã thiết kế.

Kỳ vọng khi đo trong cửa sổ 15 phút:

| Nguồn | Trạng thái tuổi marker | Chưa thể kết luận |
|---|---|---|
| payments_recent | pass | Dữ liệu và các model downstream đều đúng |
| orders_delayed | warn | Nguyên nhân chậm đã được biết hoặc đã hết ảnh hưởng |
| inventory_stale | error | Database mất kết nối; đây có thể là kết quả đo thành công một nguồn cũ |
| orders_partial | pass | Lô dự kiến 100 dòng đã đủ |

Bảng này là kỳ vọng để đối chiếu, không phải kết quả đã chạy. Nếu đo muộn hơn, tính tuổi thật trước khi đánh giá khác biệt. Nếu không có đủ bốn kết quả, không điền các nguồn thiếu thành pass.

## 10. Đọc `sources.json` cùng log và phạm vi lựa chọn

Trong nhánh của bài, kết quả freshness được ghi ở `sources.json` trong target path của invocation. Các thông tin quan trọng gồm source ID, marker lớn nhất, thời điểm đo, tuổi theo giây, criteria và status. Xem [Sources artifact](https://docs.getdbt.com/reference/artifacts/sources-json).

Đọc kết quả baseline:

```powershell
$freshnessPath = Join-Path $projectDir 'target\baseline_freshness\sources.json'
if (-not (Test-Path -LiteralPath $freshnessPath)) {
    throw 'Thieu artifact freshness; can doc log va trang thai invocation'
}
$freshness = Get-Content -LiteralPath $freshnessPath -Raw | ConvertFrom-Json
$freshness.results | Select-Object unique_id, status, max_loaded_at,
    snapshotted_at, max_loaded_at_time_ago_in_s
```

Định danh của nguồn trong lab có dạng `source.de_freshness_lab.ops_lab.payments_recent`. Đối chiếu tập nguồn mong đợi với tập result, không chỉ đếm số phần tử. Bốn result của bốn nguồn khác vẫn không chứng minh baseline đã đo đúng.

Trạng thái cần được diễn giải theo hai lớp:

| Quan sát | Ý nghĩa có thể kết luận | Hành động đầu |
|---|---|---|
| pass với tuổi hợp lệ | Marker đạt ngưỡng trong phạm vi đo | Kết hợp kiểm tra sẵn sàng/chất lượng khác |
| warn | Tuổi vượt ngưỡng cảnh báo | Đánh giá hạn chót và ảnh hưởng |
| error do quá tuổi | Đo được nguồn nhưng tuổi vượt ngưỡng lỗi | Xử lý độ trễ theo chính sách |
| Lỗi thực thi phép đo | Chưa có đánh giá tuổi đáng tin | Điều tra quyền, query, marker, mạng |
| Thiếu result/không được chọn | Chưa đủ bằng chứng đã kiểm tra | Kiểm tra selector, config, log và artifact |

Một số lỗi sớm không tạo đủ kết quả trong artifact; không dựa vào việc không thấy error record để khẳng định mọi nguồn đều pass. Cần lưu exit code, log và danh sách tài nguyên thực tế bên cạnh result. Cấu trúc ghi artifact có khác biệt theo phiên bản; tham chiếu triển khai [Freshness artifact của Core 1.10.13](https://raw.githubusercontent.com/dbt-labs/dbt-core/v1.10.13/core/dbt/artifacts/schemas/freshness/v3/freshness.py) khi dựng bộ đọc tự động.

`max_loaded_at_time_ago_in_s` là số giây, không phải phút. Chuyển đơn vị rõ ràng trước khi so với bảng mốc. `snapshotted_at` ở artifact freshness là thời điểm đo, không phải một bảng SCD snapshot giữ lịch sử thuộc tính.

Không dùng một `sources.json` cũ ở cùng đường dẫn để chứng minh invocation mới đã thành công. Giữ artifact theo mã job/lần đo, đối chiếu metadata invocation/thời điểm và lưu lịch sử nếu cần phân tích xu hướng. Tệp result mới nhất không tự là kho lịch sử cảnh báo.

## 11. Những kết quả mới có thể che một nguồn chưa sẵn sàng

### 11.1. Chỉ một dòng mới cũng đủ làm max mới

Trong orders_partial, một dòng vừa nạp làm tuổi marker khoảng 10 phút, nên phép đo tuổi có thể pass. Manifest lại cho thấy cần 100 dòng và lô chưa hoàn tất.

```sql
select dataset, expected_rows, observed_rows, batch_status, completed_at
from dbt_freshness_lab.batch_manifest
where dataset = 'orders_partial';

select count(*) as actual_rows
from dbt_freshness_lab.orders_partial;
```

Kỳ vọng lô có trạng thái in_progress, completed_at null, observed_rows và số dòng thật đều là 1, so với expected_rows 100. Không có mâu thuẫn: hai phép đo trả lời hai câu khác nhau, tuổi dòng mới nhất và mức hoàn tất lô.

Max toàn nguồn cũng có thể bị một tenant đang chạy tốt che một tenant đã dừng, một partition mới che các partition thiếu hoặc một heartbeat che dữ liệu nghiệp vụ. Hợp đồng phục vụ cần có phạm vi kiểm tra theo nhóm và tín hiệu hoàn tất tương ứng.

Đừng tăng tần suất kiểm tra max rồi coi đã giải quyết sự đầy đủ. Nếu quy tắc đo không bao phủ vấn đề, đo nhiều hơn chỉ tạo nhiều kết quả pass không đủ ý nghĩa.

### 11.2. Marker tương lai tạo tuổi âm

Trong ca future_marker, loaded_at được đặt T0 + 60 phút. Khi đo gần T0, tuổi là số âm, nên phép so “lớn hơn ngưỡng tuổi” không tự phát hiện lỗi tương lai.

Có thể kiểm tra timestamp bất thường riêng:

```sql
select event_id, event_at, loaded_at
from dbt_freshness_lab.future_marker
where loaded_at > current_timestamp + interval '5 minutes';
```

Năm phút là dung sai giả định để thực hành, không phải mặc định của dbt. Hợp đồng thật cần xác định độ lệch cho phép và đồng hồ nào tạo marker. Điều tra timezone, epoch giây/millisecond, lỗi parse offset hoặc đồng hồ nguồn; không chỉ cộng/trừ vài giờ cho đến khi cảnh báo biến mất.

Nếu gọi freshness riêng cho ca này, giữ artifact riêng và đối chiếu tuổi âm với kiểm tra tương lai:

```powershell
& $dbt source freshness @common --select 'source:ops_lab.future_marker' --target-path target/future_marker --log-path logs/future_marker
$futureExitCode = $LASTEXITCODE
```

Một trạng thái tuổi pass trong ca này không được chấp nhận như nguồn sẵn sàng. Nó cho thấy cần kiểm tra chất lượng marker ngoài ngưỡng tuổi tối đa.

### 11.3. Marker NULL hoặc nguồn không có dòng

```sql
select count(*) as rows_seen,
       count(loaded_at) as non_null_markers,
       max(loaded_at) as latest_marker
from dbt_freshness_lab.missing_marker;
```

Kỳ vọng một dòng dữ liệu nhưng không có marker hợp lệ. Nguồn rỗng, tất cả marker null và filter loại hết dữ liệu đều có thể làm max không có giá trị.

Cách adapter biểu diễn một phép đo không có marker có thể khác theo phiên bản: có thể phát lỗi đo hoặc dùng một giá trị quy ước rất cũ. Hợp đồng vận hành phải coi đây là tình trạng thiếu bằng chứng tuổi hợp lệ, không điền tuổi 0 hoặc pass. Giữ log và kết quả thật nếu thử ca này riêng.

Nếu chỉ một phần marker null, max có thể vẫn lấy được từ phần còn lại và báo tuổi mới. Cần kiểm tra tỷ lệ/số dòng thiếu marker theo phạm vi; freshness không tự thay `not_null` trên timestamp ingestion.

### 11.4. Filter và metadata có giới hạn riêng

Filter trong freshness chỉ thay tập dữ liệu được đo, không làm sạch source cho các model dùng `source()`. Nếu chỉ đo một vùng, kết luận phải mang tên vùng đó; không công bố cả nguồn đạt.

Một filter tối ưu quét partition phải giữ đủ phạm vi để phát hiện dừng nạp và các partition bắt buộc. Khi filter cho tập rỗng, xử lý tình trạng không đo được; không đổi filter thành “dòng nào còn tồn tại” để có một mốc mới đẹp hơn.

Với metadata freshness, cần kiểm chứng thao tác nào làm metadata thay đổi và độ trễ cập nhật của metadata. Một câu lệnh quản trị, thay schema hoặc copy relation có thể không đồng nghĩa lô nghiệp vụ mới đã hoàn tất. Marker ingestion có chất lượng tốt và metadata nền tảng có ý nghĩa khác nhau; chọn theo tín hiệu cần đo.

## 12. Đo mốc lô hoàn tất và giữ kiểm tra sẵn sàng riêng

Nếu mục tiêu là lô đã hoàn tất, có thể dùng bảng kiểm soát thay cho max của bất kỳ dòng dữ liệu nào. Trong nhánh Core v1.10, `loaded_at_query` cho phép cung cấp truy vấn lấy marker; không khai báo đồng thời loaded_at_field trên cùng tài nguyên.

Ví dụ mở rộng độc lập, không thay YAML baseline trong lúc đang đối chiếu kết quả:

```yaml
version: 2
sources:
  - name: ops_completed_batches
    schema: dbt_freshness_lab
    tables:
      - name: orders_partial
        config:
          loaded_at_query: |
            select max(completed_at)
            from dbt_freshness_lab.batch_manifest
            where dataset = 'orders_partial'
              and batch_status = 'complete'
          freshness:
            warn_after: {count: 60, period: minute}
            error_after: {count: 120, period: minute}
```

Truy vấn phải trả một marker timestamp phù hợp, trong một hàng/một cột theo cơ chế được adapter hỗ trợ. Quyền đọc bảng manifest cũng cần được cấp. Mã task của nhánh bài phân biệt custom SQL với loaded_at_field và dùng kết quả để tính tuổi. Xem [Freshness runner Core 1.10.13](https://raw.githubusercontent.com/dbt-labs/dbt-core/v1.10.13/core/dbt/task/freshness.py).

Trong manifest fixture, orders_partial chưa có lô complete nào, nên truy vấn trên không có timestamp hoàn tất hợp lệ. Đó là tín hiệu chưa sẵn sàng cần xử lý, không phải lý do thay completed_at bằng current_timestamp. Nếu hệ thống có lô hoàn tất cũ, tuổi đo được là tuổi lô hoàn tất cũ đó.

Một lô cũ còn nằm trong ngưỡng cũng chưa chứng minh lô dự kiến mới nhất đã sẵn sàng. Ví dụ hợp đồng yêu cầu lô 12:00, trong khi lô 11:30 vẫn đủ mới theo ngưỡng 60 phút: điều kiện tuổi có thể đạt nhưng lô 12:00 còn chưa complete. Cần kiểm tra mã lô, partition hoặc mốc coverage được yêu cầu.

Bảng kiểm soát nên ghi thời điểm commit thành công sau khi dữ liệu thật có thể đọc theo phạm vi đúng. Nếu job ghi complete trước khi transaction dữ liệu thành công, bạn chỉ chuyển một tín hiệu sai từ marker dòng sang marker lô.

Không áp filter mặc định của freshness cho custom query rồi giả định nó tự giới hạn manifest. Với custom SQL, viết điều kiện phạm vi ngay trong query và đối chiếu SQL thực tế. Nếu chuyển cách đo trên hệ thống đang chạy, lưu cả bằng chứng cũ/mới để giải thích sự khác nhau của tuổi và cảnh báo.

## 13. Phân loại ảnh hưởng bằng một tình huống có thời điểm rõ

Giả sử một lần đo riêng diễn ra đúng **12:00 UTC ngày 10/11/2026**, dùng ngưỡng warn 60 phút, error 120 phút. Đây là bài tính tay độc lập, không lấy timestamp tương đối của lab làm các mốc cố định dưới đây.

| Nguồn | Max loaded_at | Tuổi | Trạng thái đo |
|---|---|---|---|
| payments | 11:50 cùng ngày | 10 phút | pass |
| orders | 10:30 cùng ngày | 90 phút | warn |
| inventory | 09:00 cùng ngày | 180 phút | error |

Thêm dữ kiện consumer:

- Orders phục vụ một báo cáo phải có số liệu mới lúc 12:10. Ước lượng nạp bù và dựng mart cần 45 phút. Chưa có nguồn thay thế được chấp thuận cho báo cáo này.
- Inventory phục vụ một báo cáo theo ngày có hạn kế tiếp 12:00 hôm sau. Bản được chấp nhận trước đó còn trong giới hạn phục vụ đã thống nhất, và không có consumer thời gian thực đang dùng nguồn này trong tình huống.
- Payments đã pass tuổi marker, nhưng chỉ được coi là sẵn sàng sau các kiểm tra lô/chất lượng khác của nó.

Với orders, còn 10 phút tới hạn nhưng cần 45 phút khôi phục theo ước lượng; nguy cơ lỡ hạn đã rõ. Dù trạng thái dbt chỉ là warn, cần ưu tiên cao và báo ảnh hưởng sớm theo quy trình của tổ chức. Không đợi tuổi vượt 120 phút mới bắt đầu xử lý.

Với inventory, error vẫn phải được điều tra và theo dõi, nhưng dữ kiện không đòi cùng phản ứng khẩn với báo cáo orders sắp đến hạn. Sự chấp thuận dùng bản cũ phải có mốc, giới hạn và owner; không suy ra từ tên inventory rằng luôn ít quan trọng.

Một chính sách phản ứng giả định:

| Mức ảnh hưởng | Điều kiện tình huống | Hành động chính |
|---|---|---|
| Cao | Có nguy cơ lỡ hạn quan trọng, công bố sai trạng thái hoặc thiếu bản thay thế được phép | Giữ công bố phần bị ảnh hưởng, phân công xử lý ngay, thông tin cho owner consumer |
| Vừa | Có consumer bị ảnh hưởng nhưng còn phương án đã được chấp thuận hoặc còn đủ thời gian xử lý | Tạo sự cố có owner và thời hạn, theo dõi tới lúc xác minh khôi phục |
| Thấp | Chưa có consumer tới hạn, ảnh hưởng giới hạn, nằm trong lịch nguồn đã được giải thích | Ghi nhận, theo dõi và xử lý theo lịch; vẫn có điều kiện nâng mức |
| Chưa xác định | Không đo được hoặc thiếu lineage/hạn chót | Điều tra khả năng quan sát và consumer, không tự hạ mức |

Các mức này là ví dụ nội bộ của bài, không phải tên severity mặc định của dbt. Trạng thái đo và mức ảnh hưởng phải cùng xuất hiện trong biên bản để người đọc hiểu vì sao một warn được ưu tiên cao hơn một error ở nhánh khác.

## 14. Quy trình phản ứng có thể thực hiện được

### Bước 1: xác nhận tín hiệu và ngữ cảnh

Kiểm tra source ID, target, relation, marker, thời điểm đo, đơn vị và ngưỡng. Xác nhận artifact mới, nguồn được chọn đúng và marker có ý nghĩa. Phân biệt một nguồn cũ được đo thành công với lỗi đo do mất quyền hoặc cột bị đổi.

Một lần đo lại có ích khi bằng chứng cũ không đủ hoặc nguồn đã thay đổi. Không tạo một vòng retry nhanh vô hạn chỉ để hy vọng màu cảnh báo đổi; query freshness cũng có tải và có thể tiếp tục lỗi cùng nguyên nhân.

### Bước 2: khoanh vùng ảnh hưởng

Theo lineage tới model và consumer, kiểm tra hạn phục vụ, partition/tenant bị trễ và thời điểm dữ liệu cuối đã được chấp nhận. Dùng thông tin lịch nạp để biết đang trễ một lô dự kiến hay chỉ có nguồn ít phát sinh nghiệp vụ.

Nếu nhiều bảng cùng dừng ở một mốc, điều tra thành phần chung như connector, mạng hoặc job nạp. Nhóm chúng theo sự cố có nguyên nhân liên quan nhưng vẫn giữ danh sách consumer và mức ảnh hưởng riêng; không phát hàng chục cảnh báo trùng mà không ai biết sự cố gốc.

### Bước 3: chọn cách phục vụ trong thời gian xử lý

Các khả năng phải dựa vào hợp đồng có thật: giữ bản đã được chấp nhận trước đó với nhãn thời điểm, tạm giữ công bố một nhánh, hoặc dùng nguồn thay thế đã được kiểm chứng. Không tự chuyển sang nguồn khác chỉ vì nó có timestamp mới hơn.

Một dashboard vẫn truy cập được có thể cần hiển thị mốc dữ liệu và trạng thái chậm. Một tác vụ xuất dữ liệu có hạn cứng có thể cần dừng chờ quyết định. Việc ngừng mọi pipeline không liên quan có thể mở rộng ảnh hưởng, nên khoanh đúng nhánh được dữ kiện xác định.

### Bước 4: điều tra và khôi phục nguồn

Kiểm tra job extract/load, backlog, checkpoint, số dòng, lỗi commit và thay đổi schema. Xác minh nguồn phát có dữ liệu mới hay không, rồi so với dữ liệu đã nạp. Nếu cần chạy bù, giữ đúng phạm vi lô và chính sách chống trùng/cập nhật, thay vì nạp lại toàn bộ không kiểm soát.

Tăng ngưỡng, cập nhật marker thủ công hoặc chạy lại một model downstream không làm dữ liệu nguồn mới lên. Sửa marker chỉ thích hợp khi đã chứng minh lỗi marker và có kế hoạch bảo toàn ý nghĩa lịch sử; không dùng nó như thao tác đóng cảnh báo.

### Bước 5: xác minh trước khi công bố lại

Đo freshness mới, xác nhận lô/partition cần thiết hoàn tất và chạy các kiểm tra chất lượng liên quan. Sau đó dựng lại các model bị ảnh hưởng theo phạm vi, đối soát số liệu và xác nhận thời điểm công bố mà consumer đang thấy.

Một lần nguồn pass sau khôi phục chưa có nghĩa các bảng materialized downstream đã tự cập nhật. Nếu pipeline có incremental, xem xét dữ liệu đến muộn có nằm trong vùng được xử lý không. Khôi phục ingestion mà không xử lý phần bị bỏ qua ở mart có thể để dashboard vẫn sai.

### Bước 6: đóng sự cố bằng kết quả thật

Ghi marker trước/sau, lô khôi phục, thời gian phục vụ lại, test và consumer đã xác nhận. Nêu phần còn chưa được khôi phục hoặc giới hạn của dữ liệu. Chỉ thay trạng thái sự cố khi có bằng chứng phù hợp mức ảnh hưởng ban đầu.

## 15. Đưa freshness vào điều phối mà giữ rõ chính sách

`dbt build` không tự bao gồm bước source freshness trong nhánh ví dụ. Cần gọi phép đo riêng hoặc cấu hình job tương ứng, rồi xác định kết quả có chặn các bước sau hay chỉ ghi nhận. Tài liệu về [Source freshness jobs](https://docs.getdbt.com/docs/deploy/source-freshness) cũng phân biệt các cách cấu hình có thể dẫn tới hành vi tiếp tục/chặn khác nhau.

Với scheduler bên ngoài, có thể thiết kế các bước:

```mermaid
flowchart TD
    A[Kiểm tra ingestion và trạng thái lô] --> B[Đo source freshness]
    B --> C[Đối chiếu đủ nguồn và marker hợp lệ]
    C --> D{Đạt chính sách cho nhánh này?}
    D -->|Có| E[Dựng và kiểm tra model cần thiết]
    E --> F[Xác minh và công bố dữ liệu]
    D -->|Chưa| G[Giữ công bố hoặc dùng bản đã được chấp thuận]
    G --> H[Điều tra theo ảnh hưởng và owner]
```

Một command không tự biết consumer nào cần dừng ở warn. Muốn nhánh báo cáo quan trọng chỉ chạy khi nguồn bắt buộc pass, phải viết chính sách rõ và đọc trạng thái từng nguồn. Không chỉ dựa vào exit code 0 để kết luận không có warn; cũng không bỏ qua mã lỗi toàn invocation chỉ vì trong đó có một source không quan trọng.

Mẫu logic chính sách, không phải cú pháp dbt:

```text
Với mỗi nguồn bắt buộc của nhánh:
    nếu không có kết quả mới và duy nhất cho nguồn -> chưa cho công bố
    nếu phép đo lỗi hoặc marker không hợp lệ -> chưa cho công bố
    nếu status khác pass và hợp đồng yêu cầu pass -> chưa cho công bố
    nếu lô/coverage được yêu cầu chưa hoàn tất -> chưa cho công bố
Chỉ chuyển sang dựng/kiểm tra/công bố khi đủ các điều kiện của nhánh.
```

Nếu nhánh khác được phép tiếp tục ở warn, ghi rõ ai chấp thuận, giới hạn tuổi và thời hạn ngoại lệ. Ngoại lệ cần phạm vi nguồn/consumer và mốc hết hiệu lực, không phải một cờ toàn hệ thống “bỏ qua freshness”.

Nên tách các nguồn có nhu cầu phản ứng khác nhau thành lựa chọn/task thích hợp. Tuy nhiên, phải giữ một phép theo dõi tổng thể để nguồn bị loại khỏi task chặn vẫn còn owner và lịch kiểm tra. Một nhánh không bị chặn không có nghĩa sự cố upstream đã hết.

Trong dbt platform, checkbox kiểm tra freshness và một command đặt thành run step có thể có hành vi chặn khác; cần đọc cấu hình job đang dùng. Trong Airflow hoặc một hệ thống khác, trạng thái task, trigger rule và retry cũng phải phù hợp chính sách. Không suy diễn từ YAML freshness ra hành vi scheduler chưa được cấu hình.

## 16. Chọn tần suất, thiết kế cảnh báo và tiêu chí hồi phục

### 16.1. Ngân sách thời gian có thể không đủ dù còn một giờ

Giả định error_after 120 phút, warn_after 60 phút, kiểm tra mỗi 10 phút. Sau khi phát hiện, cần 10 phút phản ứng, 30 phút khôi phục ingestion và 15 phút dựng/công bố downstream.

Trong trường hợp xấu theo lịch kiểm tra:

```text
10 phút chờ phát hiện + 10 phút phản ứng + 30 phút khôi phục + 15 phút dựng
= 65 phút
```

Khoảng từ warn 60 tới error 120 chỉ là 60 phút, ít hơn ngân sách 65. Nếu chọn warn ở 45 phút, khoảng còn lại là 75 phút, có dư 10 phút theo chính các giả định này. Không coi đó là bảo đảm thật: hàng đợi, job đo lỗi và thời gian phục hồi biến động cần được quan sát thêm.

Tần suất cao hơn cũng làm tăng tải đo. Một nguồn lớn không có chỉ mục/partition phù hợp có thể làm `max` tốn công. Đánh giá query plan, cơ chế audit lô hoặc metadata có ý nghĩa trước khi tăng số lần kiểm tra. Không giảm tải bằng cách đổi marker sang một giá trị không đo cùng điều kiện phục vụ.

### 16.2. Cảnh báo cần đủ dữ kiện để nhận việc

Một thông báo có ích nên có source, thời điểm đo, marker mới nhất, tuổi, ngưỡng, ảnh hưởng, owner và liên kết bằng chứng. Mẫu cho tình huống orders ở phần 13:

```text
Nguồn orders được đo lúc 12:00 UTC ngày 10/11/2026.
Marker mới nhất 10:30 UTC, tuổi 90 phút; warn_after 60, error_after 120.
Báo cáo tới hạn 12:10; ước lượng khôi phục và dựng lại 45 phút.
Ảnh hưởng: nguy cơ lỡ hạn, chưa có nguồn thay thế được chấp thuận.
Hành động: giữ công bố bản mới của nhánh này, kiểm tra lô ingestion và báo owner báo cáo.
Cập nhật tiếp: theo thời hạn đã phân công; đính kèm artifact và trạng thái lô thực tế.
```

Đây là mẫu nội dung, không phải một tin nhắn đã gửi. Không đưa credential hoặc dữ liệu cá nhân vào cảnh báo. Nếu thông tin ước lượng chưa chắc, ghi là ước lượng và cập nhật khi có bằng chứng.

Nhóm các cảnh báo cùng nguyên nhân giúp tránh lặp thông báo; giữ nhãn consumer/partition bị ảnh hưởng để không mất phạm vi. Duy trì cập nhật khi tình trạng đổi hoặc tới hạn đã hẹn, thay vì phát một thông báo mới giống nhau mỗi lần đo.

### 16.3. Hồi phục cần hơn một màu pass

Có thể quy định tiêu chí hồi phục gồm marker mới hợp lệ, lô yêu cầu hoàn tất, đối soát đạt và downstream đã được công bố lại. Nếu nguồn thường dao động, có thể cần nhiều lần quan sát đạt hoặc một bằng chứng lô chắc chắn; số lần phải xuất phát từ chính sách cụ thể.

Đừng đợi thêm nhiều lần pass chỉ vì thói quen nếu một lô hoàn tất đáng tin và các kiểm tra đã đủ. Ngược lại, một dòng mới vừa nạp không xóa được bằng chứng lô thiếu trước đó. Mục tiêu là chứng minh điều kiện phục vụ đã được khôi phục, không chỉ giảm số cảnh báo trên bảng theo dõi.

## 17. Chẩn đoán bằng SQL và lưu biên bản có thể kiểm tra lại

### 17.1. Quan sát marker và phạm vi dữ liệu

Một truy vấn điều tra trên nguồn lab:

```sql
select count(*) as total_rows,
       count(*) filter (where loaded_at is null) as null_markers,
       count(*) filter (
           where loaded_at > current_timestamp + interval '5 minutes'
       ) as future_markers,
       min(loaded_at) as first_loaded_at,
       max(loaded_at) as last_loaded_at,
       max(event_at) as last_event_at,
       current_timestamp as checked_at
from dbt_freshness_lab.orders_delayed;
```

Nó giúp xác định dữ liệu nào đang được đọc và marker có dấu hiệu bất thường hay không. Các min/max không phải chứng minh mọi partition đầy đủ. Với nguồn đa nhóm, cần query theo nhóm phải được phục vụ và đối chiếu danh sách nhóm dự kiến; nhóm hoàn toàn không có dòng sẽ không tự xuất hiện trong một GROUP BY thông thường.

| Triệu chứng | Giả thuyết cần phân biệt | Bằng chứng cần lấy |
|---|---|---|
| Nhiều nguồn cùng cũ | Thành phần ingestion chung bị dừng | Job upstream, checkpoint, backlog và mốc lô |
| loaded_at mới, event_at cũ | Backfill hợp lệ hoặc nguồn không phát sinh sự kiện mới | Hợp đồng hai timestamp và dữ liệu nguồn phát |
| loaded_at mới, lô thiếu | Nạp dở, heartbeat hoặc coverage chưa đủ | Manifest, expected partitions/rows và commit |
| Tuổi âm | Timestamp tương lai hoặc lỗi timezone/đơn vị | Giá trị gốc, kiểu dữ liệu và quy tắc chuyển đổi |
| Không tính được tuổi | Null, nguồn rỗng, filter rỗng, kiểu sai | Count, max, SQL thực tế, log lỗi |
| Cột hoặc relation không tồn tại | Schema/target sai hoặc nguồn thay đổi | Relation đã giải quyết và schema nguồn |
| Permission denied | Danh tính runner thiếu quyền đọc | User/role và statement bị từ chối |
| Chỉ một tenant không mới | Max toàn bảng che phần bị chậm | Marker/coverage theo tenant cùng danh sách kỳ vọng |
| Nguồn pass nhưng dashboard cũ | Downstream chưa cập nhật hoặc chưa công bố | Run results, mốc mart và cache/consumer |
| File freshness vẫn báo pass cũ | Đọc artifact sai invocation hoặc job chưa chạy | Metadata, log, lịch và đường dẫn output |

### 17.2. Biên bản sự cố và kiểm chứng khôi phục

```yaml
source: '<source-id-thuc-te>'
input_scope: '<lo-partition-tenant-can-phuc-vu>'
profile_target: '<profile-va-target-da-xac-nhan>'
measurement_invocation: '<id-hoac-ma-job-thuc-te>'
measurement_time: '<moc-thoi-gian-co-timezone>'
marker_definition: '<y-nghia-loaded-at-hoac-completed-at>'
max_marker: '<gia-tri-da-do-neu-hop-le>'
age_seconds: '<so-thuc-te-neu-do-duoc>'
thresholds: '<warn-va-error-da-ap-dung>'
dbt_status: '<pass-warn-error-hoac-loi-do-thuc-te>'
impact_priority: '<muc-anh-huong-va-ly-do>'
affected_consumers: '<consumer-va-han-phuc-vu>'
source_completeness: '<bang-chung-lo-hoac-coverage>'
serving_action: '<giu-cong-bo-tiep-tuc-theo-hop-dong-hoac-khac>'
owner: '<vai-tro-chiu-trach-nhiem>'
root_cause: '<chua-xac-dinh-hoac-ket-luan-co-bang-chung>'
recovery_evidence: '<marker-lo-test-downstream-da-xac-minh>'
remaining_limits: '<phan-chua-khoi-phuc-hoac-chua-chung-minh>'
```

Giữ phân biệt kết quả đo, suy luận nguyên nhân và quyết định phục vụ. Ví dụ tuổi 180 phút là quan sát; connector lỗi là giả thuyết cho đến khi có log phù hợp; giữ công bố là quyết định theo chính sách.

Lưu lịch sử theo thời gian để đánh giá xu hướng, tần suất cảnh báo sai, thời gian phát hiện và thời gian hồi phục. Nếu dùng số liệu này để điều chỉnh ngưỡng, xem cả các lần đo thiếu hoặc lỗi; chỉ tính trên những lần có result đẹp sẽ làm hệ thống trông tin cậy hơn thực tế.

## 18. Bài tập thực hành và phân loại ảnh hưởng

### Bài A — Tính tuổi và kiểm tra biên

Dùng Core v1.10.13 với warn_after 60 phút, error_after 120 phút. Thời điểm đo chính xác là 12:00 UTC ngày 10/11/2026.

1. Marker lần lượt là 11:00, 10:30, 10:00 và 09:59 UTC cùng ngày: tuổi và trạng thái tương ứng là gì?
2. Marker là 12:30: vì sao một phép so ngưỡng tuổi tối đa có thể không báo trễ nhưng dữ liệu vẫn có vấn đề?
3. Có được dùng một timestamp không có timezone, biết là giờ địa phương, như UTC mà không chuyển đổi không?
4. Nếu file kết quả không có source được yêu cầu, có được coi source đó pass không?

### Bài B — Dự đoán lab và kiểm chứng thật

Theo fixture, thực hiện baseline trong 15 phút từ T0. Hãy dự đoán bốn trạng thái rồi đối chiếu sources.json, log và marker thật. Kiểm tra orders_partial với manifest và actual row count.

Sau đó quan sát future_marker và missing_marker bằng SQL. Nếu có quyền và cần quan sát hành vi adapter, chạy freshness riêng từng ca và giữ artifact/log riêng. Không gộp kết quả lỗi đo với trạng thái nguồn quá tuổi. Nếu chưa có tài nguyên, chỉ tính tay và ghi rõ các bước chưa thực hiện.

### Bài C — Ưu tiên xử lý

Dùng đúng tình huống 12:00 của phần 13:

1. Vì sao orders warn có thể cần phản ứng khẩn hơn inventory error?
2. Có được đổi error_after của orders từ 120 thành 180 để giải quyết nguy cơ lỡ hạn 12:10 không?
3. Payments pass có đủ cho phép công bố báo cáo nếu lô còn thiếu partition bắt buộc không?
4. Nêu ba thông tin cần có trước khi quyết định tiếp tục dùng một bản mart cũ.

### Bài D — Ngân sách phát hiện và khôi phục

Error_after là 120 phút; kiểm tra mỗi 10 phút, phản ứng 10 phút, khôi phục ingestion 30 phút, dựng/công bố 15 phút.

1. Tổng ngân sách từ lúc vượt cảnh báo tới khi có thể phục vụ lại là bao nhiêu theo trường hợp chờ phát hiện xấu nhất đã cho?
2. Warn ở 60 phút có đủ khoảng cách tới error không?
3. Warn ở 45 phút còn dư bao nhiêu thời gian theo mô hình này?
4. Kết quả đó có bảo đảm mọi sự cố thật được xử lý kịp không? Nêu một giả định có thể không còn đúng.

### Bài E — Chọn marker cho nguồn ít thay đổi

Một bảng danh mục chỉ được phát hành khi nghiệp vụ sửa danh mục, có thể nhiều ngày không đổi. Pipeline kiểm tra nguồn mỗi giờ và ghi lại trạng thái đồng bộ thành công, kể cả khi không có dòng mới.

Hãy phân biệt câu hỏi “có bản danh mục nghiệp vụ mới không?” và “pipeline đã kiểm tra/đồng bộ gần đây chưa?”. Đề xuất các tín hiệu cần theo dõi để không báo sai vì dữ liệu ít thay đổi, đồng thời không cho heartbeat che việc phiên bản mới chưa được nạp đầy đủ.

### Bài F — Kiểm chứng hồi phục

Sau sự cố, một dòng orders mới làm max loaded_at trở nên mới. Manifest còn in_progress và mart vẫn mang mốc công bố trước sự cố.

Viết trình tự cần kiểm tra trước khi đóng sự cố và công bố lại. Nêu rõ điều kiện nào thuộc freshness, điều kiện nào thuộc completeness, điều kiện nào thuộc downstream. Không tự điền các bước chưa chạy là thành công.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

Tuổi tương ứng 60, 90, 120 và 121 phút. Theo điều kiện vượt ngưỡng của nhánh bài, trạng thái lần lượt là pass, warn, warn và error. Phải so tuổi chính xác, không chỉ phút đã làm tròn trên giao diện.

Marker 12:30 tạo tuổi -30 phút nên không vượt ngưỡng tuổi tối đa; cần kiểm tra timestamp tương lai và hợp đồng đồng hồ. Timestamp giờ địa phương phải được xử lý theo timezone gốc, không tự gắn nhãn UTC. Source thiếu kết quả chưa được chứng minh pass; kiểm tra lựa chọn, config, lỗi và artifact mới.

### Đối chiếu bài B

Payments_recent pass, orders_delayed warn, inventory_stale error, orders_partial pass về tuổi trong cửa sổ đã cho. Orders_partial vẫn chưa sẵn sàng vì chỉ có 1/100 dòng và trạng thái in_progress. Không được gọi bốn kết quả này là “bốn nguồn đạt chất lượng”.

Future_marker cần kiểm tra marker tương lai; missing_marker không có timestamp hợp lệ. Ghi hành vi adapter thực tế nếu chạy, không suy diễn một result không có thành tuổi 0. Các timestamp được lưu lúc tạo fixture nên sẽ già đi; nếu thực hành muộn, phải tính lại tuổi trước khi so với kỳ vọng.

### Đối chiếu bài C

Orders chỉ còn 10 phút tới hạn nhưng ước lượng khôi phục cần 45 phút và không có phương án thay thế được phép. Inventory còn thời gian và có bản phục vụ đã được chấp thuận theo dữ kiện. Mức ưu tiên phản ánh ảnh hưởng; nó không đổi trạng thái tuổi đo được.

Tăng error_after chỉ đổi tiêu chí hiển thị, không tạo thêm thời gian trước hạn báo cáo hoặc nạp dữ liệu mới. Payments pass marker không bù cho partition thiếu. Khi dùng bản cũ, cần mốc dữ liệu/tuổi của bản, phạm vi và giới hạn được consumer chấp thuận, cùng owner/quy trình kết thúc ngoại lệ.

### Đối chiếu bài D

Ngân sách là `10 + 10 + 30 + 15 = 65` phút. Khoảng từ warn 60 đến error 120 là 60 phút nên thiếu 5 phút theo giả định. Warn 45 có khoảng 75 phút, dư 10 phút.

Đây không phải bảo đảm: thời gian khôi phục có thể dài hơn, job đo có thể lỗi hoặc xếp hàng, hay downstream có dữ liệu tới muộn cần xử lý riêng. Cần quan sát thực tế và cơ chế báo khi chính hệ thống đo không hoạt động.

### Đối chiếu bài E

Tuổi event hoặc thời điểm sửa danh mục đo trạng thái nghiệp vụ; heartbeat đồng bộ đo hoạt động pipeline. Có thể theo dõi phiên bản danh mục nguồn, phiên bản đã nạp/đối soát, lần kiểm tra thành công và coverage của phiên bản cần phục vụ. Một danh mục không đổi không tự là stale, nhưng một phiên bản nguồn mới chưa tới đích vẫn là vấn đề dù heartbeat đang mới.

Hợp đồng cần xác định lịch phát hành và tiêu chí “không có thay đổi mới” có bằng chứng. Không thay mọi loaded_at bằng heartbeat rồi bỏ kiểm tra phiên bản dữ liệu.

### Đối chiếu bài F

Trước hết xác minh marker mới hợp lệ và phép đo thuộc đúng source/invocation. Sau đó xác nhận lô/partition yêu cầu đã commit đầy đủ, kiểm tra dữ liệu và đối soát phù hợp. Tiếp tục dựng các model bị ảnh hưởng, xử lý vùng dữ liệu tới muộn nếu cần, xác minh mốc mart và trạng thái consumer, rồi công bố lại theo chính sách.

Trong đề, freshness có thể đã mới nhưng completeness và downstream chưa đạt. Không đóng sự cố chỉ từ một dòng mới hoặc một nguồn pass; ghi những phần đang chờ và thời điểm cập nhật tiếp theo.

## 20. Tiêu chí bàn giao kiểm tra độ tươi nguồn

Một kiểm tra freshness có thể được bàn giao khi người nhận biết được:

- Marker biểu diễn sự kiện, nạp dữ liệu hay lô hoàn tất, với timezone và phạm vi rõ ràng.
- Ngưỡng, lịch đo và ngân sách xử lý được chọn theo nhu cầu phục vụ nào.
- Nguồn nào thực sự được đo và bằng chứng nào thuộc đúng invocation.
- Cách phát hiện marker sai, nguồn rỗng, dữ liệu thiếu nhóm hoặc lô chưa hoàn tất.
- Cách chuyển trạng thái đo thành hành động theo consumer, hạn chót và owner.
- Điều kiện khôi phục bao gồm cả ingestion, chất lượng và downstream trước khi công bố lại.

Lab cho thấy một nguồn quá tuổi có thể được đo thành công, còn một nguồn pass tuổi có thể vẫn thiếu phần lớn lô. Khi đưa source freshness vào pipeline warehouse hoặc lakehouse, giữ rõ hai lớp đo lường và ảnh hưởng đó để cảnh báo dẫn tới một quyết định phục vụ có bằng chứng.