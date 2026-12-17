# Sử dụng snapshot để lưu lịch sử thuộc tính thay đổi

## 1. Khi trạng thái hiện tại không đủ để trả lời câu hỏi

Một bảng khách hàng có thể chỉ giữ hạng thành viên và khu vực hiện tại. Khi khách hàng lên hạng hoặc chuyển khu vực, giá trị cũ bị ghi đè. Nếu dùng bảng này để phân tích đơn hàng trước đây, doanh thu quá khứ có thể bị gán lại theo thuộc tính mới.

Snapshot của dbt giúp lưu những phiên bản mà quá trình chụp quan sát được từ một nguồn có thể thay đổi. Mục tiêu không chỉ là giữ thêm dòng, mà còn làm rõ khóa thực thể, khoảng hiệu lực, cách phát hiện thay đổi và giới hạn của lịch sử đã thu thập.

Sau bài học, bạn có thể:

- Mô tả lịch sử thuộc tính theo SCD Type 2 và phân biệt khóa thực thể với khóa phiên bản.
- Chọn chiến lược `timestamp` hoặc `check` theo hợp đồng nguồn.
- Cấu hình một snapshot, chạy qua nhiều trạng thái nguồn và đọc metadata được sinh ra.
- Truy vấn phiên bản hiện tại hoặc phiên bản tại một thời điểm, rồi nối fact với lịch sử đúng khoảng.
- Kiểm tra khóa, số phiên bản hiện tại, khoảng hiệu lực và sự đầy đủ của nguồn.
- Vận hành snapshot như một tài sản lịch sử cần bảo vệ, thay vì một bảng có thể tùy ý dựng lại.

Bài dùng **dbt Core v1, mốc minh họa 1.10.13, `dbt-postgres` 1.9.1 và SQL PostgreSQL**. Snapshot được khai báo theo YAML của nhánh v1.9 trở lên. Đây là phạm vi ví dụ, không phải tuyên bố về bản mới nhất hoặc môi trường đã được kiểm thử trên máy bạn. Các lệnh dưới đây chưa được thực thi sẵn.

Không có dữ liệu thực hành bên ngoài. Tình huống và dữ liệu khách hàng đều giả định. Trong một kiến trúc Data Engineering thật, nguồn có thể đến từ ingestion theo lô hoặc CDC; snapshot là một lớp sử dụng trạng thái đầu vào, không tự bảo đảm ingestion đầy đủ.

## 2. Grain của lịch sử: một thực thể có nhiều phiên bản

SCD Type 2 lưu nhiều phiên bản thuộc tính của một thực thể, thay vì ghi đè toàn bộ quá khứ bằng giá trị mới. dbt snapshots áp dụng cách lưu này trên nguồn thay đổi. Tham chiếu [Snapshots](https://docs.getdbt.com/docs/build/snapshots).

Ví dụ một khách hàng có lịch sử:

| customer_id | tier | region | valid_from | valid_to |
|---|---|---|---|---|
| C01 | silver | HN | 01/11 lúc 08:00 | 03/11 lúc 10:00 |
| C01 | gold | HN | 03/11 lúc 10:00 | 05/11 lúc 12:00 |
| C01 | gold | HCM | 05/11 lúc 12:00 | NULL |

Trong bảng này:

- `customer_id` xác định thực thể, xuất hiện ở nhiều dòng là đúng thiết kế.
- Mỗi dòng biểu diễn một phiên bản thuộc tính trong một khoảng hiệu lực.
- `valid_to = NULL` là quy ước phiên bản đang mở trong ví dụ.
- Grain là một phiên bản của một khách hàng, không còn là một dòng cho mỗi khách hàng.

Không đặt một kiểm tra `unique` lên toàn bộ `customer_id` của bảng lịch sử rồi xem nhiều phiên bản là lỗi. Cần kiểm tra một dòng nguồn cho mỗi thực thể, khóa phiên bản duy nhất và tối đa một phiên bản đang mở cho mỗi thực thể.

Snapshot cũng khác một bảng current-state cập nhật theo khóa: bảng current chỉ cần giữ trạng thái mới nhất; snapshot phải giữ được các phiên bản cũ đã quan sát. Hai loại có thể cùng tồn tại để phục vụ các câu hỏi khác nhau.

## 3. Phân biệt thời gian nguồn, thời gian quan sát và thời gian nghiệp vụ

| Mốc | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| Timestamp cập nhật nguồn | Nguồn khai báo dòng được cập nhật lúc nào | Mọi trạng thái trung gian đã được warehouse quan sát |
| Thời điểm snapshot chạy | Khi quá trình chụp đọc và xử lý nguồn | Thay đổi nghiệp vụ thật sự bắt đầu đúng lúc đó |
| Thời điểm hiệu lực nghiệp vụ | Thuộc tính được nghiệp vụ coi là áp dụng từ lúc nào | Luôn bằng timestamp cập nhật hệ thống |
| Thời điểm fact xảy ra | Khi giao dịch/sự kiện cần được phân loại | Thuộc tính hiện tại là thuộc tính đúng của sự kiện cũ |

Các mốc có thể trùng trong một nguồn được thiết kế tốt, nhưng phải chứng minh qua hợp đồng. Một nhân viên sửa thông tin ngày 5/11 và yêu cầu có hiệu lực từ 1/11 là một ví dụ hai thời gian khác nhau.

Với timestamp strategy, các mốc hiệu lực cho phiên bản cập nhật thường dựa vào timestamp được cấu hình từ nguồn. Với check strategy không cấu hình timestamp nguồn, mốc ghi nhận thường dựa vào thời gian xử lý snapshot. Vì vậy, cùng tên `dbt_valid_from` không đủ để kết luận nó là thời gian nghiệp vụ chính xác cho mọi snapshot.

Lần chụp đầu cũng không tạo lại lịch sử đã mất. Nếu lần đầu chụp ngày 10/11 nhìn thấy C01 đang gold và timestamp cập nhật là 3/11, có thể có mốc metadata từ 3/11; điều đó không chứng minh warehouse đã ghi nhận C01 từ ngày 3 hoặc đã biết mọi thuộc tính trước ngày đó.

Khi cần trả lời “nghiệp vụ có hiệu lực lúc nào?” và “hệ thống đã biết điều đó lúc nào?”, cần thiết kế lưu cả hai chiều thời gian thích hợp. Một snapshot có một cặp khoảng hiệu lực không tự trở thành mô hình bitemporal đầy đủ.

## 4. Chọn timestamp hoặc check theo tính tin cậy của nguồn

| Tiêu chí | `timestamp` | `check` |
|---|---|---|
| Phát hiện thay đổi | So timestamp cập nhật với phiên bản đã ghi | So các cột được chỉ định |
| Hợp đồng quan trọng | Timestamp phản ánh mọi thay đổi cần theo dõi và tiến lên đúng | Danh sách cột so sánh đầy đủ, ổn định, không chứa nhiễu |
| Rủi ro điển hình | Thuộc tính đổi nhưng timestamp không đổi | Bỏ quên cột cần theo dõi hoặc tạo phiên bản do cột kỹ thuật |
| Cấu hình riêng | `updated_at` | `check_cols` |

Snapshot cần cấu hình strategy rõ ràng. Xem [strategy](https://docs.getdbt.com/reference/resource-configs/strategy).

### Timestamp: kiểm tra hợp đồng trước khi dùng

Cần biết timestamp có được cập nhật khi đổi hạng, khu vực hoặc trạng thái xóa mềm không. Cần kiểm tra null, timezone, độ chính xác và trường hợp timestamp bị lùi hoặc bằng nhau giữa các thay đổi. Thuộc tính đổi nhưng marker không tiến có thể bị bỏ qua.

Cột `updated_at` là cột trong kết quả nguồn của snapshot. Nếu cần hợp nhất `created_at` và `updated_at`, phải dựng một cột có ý nghĩa rõ ràng ở lớp chuẩn hóa phù hợp, không đưa một biểu thức tùy ý vào chỗ yêu cầu tên cột. Xem [updated_at config](https://docs.getdbt.com/reference/resource-configs/updated_at).

Đừng thay timestamp nguồn bằng `current_timestamp` ở mỗi lần đọc chỉ để hết null. Cách đó có thể làm một dòng không đổi trông như vừa thay đổi ở mọi invocation và làm lịch sử phình ra.

### Check: chọn đúng thuộc tính cần ghi lịch sử

Một ví dụ cấu hình khác, dùng cho một snapshot mới độc lập khi không có marker đáng tin:

```yaml
snapshots:
  - name: customer_history_check
    relation: ref('raw_customer_fixture')
    config:
      strategy: check
      unique_key: customer_id
      check_cols: [tier, region]
      hard_deletes: invalidate
```

Đây là phương án thay thế để phân tích, không yêu cầu tạo thêm vào lab chính. Không thay strategy trên một bảng snapshot đã có lịch sử mà chưa thiết kế chuyển đổi.

`check_cols` có thể liệt kê cột hoặc dùng `all`. Danh sách tường minh giúp người đọc hiểu hợp đồng thay đổi; `all` có thể kéo cả cột nạp dữ liệu hoặc cột audit thay đổi mỗi lần vào việc tạo phiên bản. Tham chiếu [check_cols](https://docs.getdbt.com/reference/resource-configs/check_cols).

Check strategy vẫn so trạng thái quan sát được khi chạy. Nó không khôi phục một trạng thái đã xuất hiện rồi biến mất giữa hai lần chụp.

## 5. Hợp đồng đầu vào quyết định chất lượng lịch sử

Trước khi chụp, cần xác nhận:

1. Khóa thực thể ổn định, không null và duy nhất trong kết quả nguồn hiện tại.
2. Phạm vi nguồn là đầy đủ cho tập thực thể cần quản lý, đặc biệt nếu dùng phát hiện mất dòng.
3. Timestamp hoặc các cột so sánh đáp ứng ý nghĩa thay đổi đã thống nhất.
4. Trạng thái đọc là nhất quán đủ để phân biệt thay đổi thật với nguồn đang được nạp dở.
5. Các phép chuẩn hóa có chủ đích và không tự thay đổi theo mỗi lần chạy.

Không chụp một bảng join đã làm một khách hàng nhân thành nhiều dòng nếu unique_key vẫn chỉ là customer_id. Nếu nguồn là bảng dòng chi tiết, chọn grain và khóa đúng với thực thể cần lưu; không dùng `distinct` để che nhiều bản ghi mâu thuẫn.

Một bộ lọc như “chỉ khách hàng hoạt động trong bảy ngày gần đây” cũng thay đổi ý nghĩa. Khách hàng ra khỏi cửa sổ không nhất thiết bị xóa khỏi hệ thống. Nếu bật hard-delete invalidation, sự vắng mặt do filter có thể bị diễn giải thành kết thúc phiên bản.

Với production, ưu tiên nguồn thay đổi được quản lý gần dữ liệu gốc và tối thiểu phép biến đổi. Nếu snapshot một model nghiệp vụ có logic thay đổi thường xuyên, mỗi lần sửa logic có thể tạo ra thay đổi thuộc tính giả do code, không phải do hệ thống nguồn. Lab dùng model fixture chỉ để mô phỏng nguồn tự chứa.

## 6. Xử lý dòng bị xóa hoặc không còn xuất hiện

Phải phân biệt hard delete với soft delete. Soft delete giữ dòng cùng một cờ/trạng thái; snapshot có thể ghi nhận thay đổi đó nếu strategy và marker/cột kiểm tra bao phủ. Hard delete làm khóa không còn trong kết quả nguồn.

Các lựa chọn `hard_deletes` của nhánh bài học:

| Giá trị | Hành vi cần hiểu |
|---|---|
| `ignore` | Không đóng phiên bản chỉ vì dòng không còn xuất hiện |
| `invalidate` | Đóng phiên bản đang mở của dòng mất tại thời điểm phát hiện tương ứng |
| `new_record` | Biểu diễn mất dòng bằng một phiên bản xóa và metadata `dbt_is_deleted` |

Cấu hình mới này có từ v1.9 trên các adapter hỗ trợ, gồm PostgreSQL. Không dùng đồng thời với cấu hình legacy `invalidate_hard_deletes`. Chuyển một bảng cũ sang cách mới cần kế hoạch migration. Xem [hard_deletes](https://docs.getdbt.com/reference/resource-configs/hard-deletes).

Lab chọn `invalidate` cho một snapshot mới. Một khách hàng bị mất sẽ không còn phiên bản mở; lịch sử cũ vẫn được giữ. Không có thêm một dòng tombstone mang cờ xóa trong cấu hình này.

Mốc mất dòng không thể suy ra chính xác nếu nguồn không cung cấp sự kiện xóa. Nếu snapshot chạy lúc R và thấy khách hàng vắng mặt, R là mốc phát hiện/phản ánh xử lý, không tự là thời điểm người dùng xóa khách hàng trong ứng dụng.

Khi ingestion lỗi và trả nguồn rỗng, không nên để snapshot tự diễn giải mọi khách hàng là bị xóa thật. Cần có kiểm tra hoàn tất lô, phạm vi và cảnh báo độ sụt dữ liệu thích hợp trước bước chụp. Ngưỡng số dòng hỗ trợ phát hiện bất thường nhưng không thay thế bằng chứng nguồn đầy đủ.

## 7. Dữ kiện lab: khách hàng đổi hạng, đổi khu vực và mất dòng

Nguồn là trạng thái hiện tại tại mỗi phiên bản, không phải log tất cả thay đổi. Timestamp dưới đây đều có offset `+00`, dùng cùng chuẩn UTC.

| Phiên bản | customer_id | tier | region | source_updated_at |
|---|---|---|---|---|
| 1 | C01 | silver | HN | 2026-11-01 08:00+00 |
| 1 | C02 | bronze | HCM | 2026-11-01 09:00+00 |
| 2 | C01 | gold | HN | 2026-11-03 10:00+00 |
| 2 | C02 | bronze | HCM | 2026-11-01 09:00+00 |
| 2 | C03 | silver | DN | 2026-11-03 11:00+00 |
| 3 | C01 | gold | HCM | 2026-11-05 12:00+00 |
| 3 | C03 | silver | DN | 2026-11-03 11:00+00 |

Chuyển từ 1 sang 2: C01 đổi hạng; C03 mới xuất hiện; C02 không đổi. Chuyển từ 2 sang 3: C01 đổi khu vực; C02 không còn trong nguồn; C03 không đổi.

Giả định của lab:

- Mỗi phiên bản là một trạng thái nguồn đầy đủ cho ba khách hàng đang xét.
- Snapshot quan sát lần lượt 1 → 2 → 3, không bỏ qua phiên bản 2.
- Khóa và timestamp có chất lượng đúng như bảng.
- Các invocation thực hành diễn ra sau các timestamp nguồn đã cho.
- Schema thử nghiệm mới chưa có bảng `customer_history` từ lần thực hành khác.

Mốc D ở phần kết quả là giá trị thực tế dbt dùng để đóng C02 khi phát hiện mất dòng ở lần chụp phiên bản 3. Không đặt sẵn D bằng ngày 5/11 vì nguồn không có sự kiện xóa với timestamp đó.

Ba phiên bản là ba trạng thái kế tiếp, không phải bảy khách hàng độc lập. Trong mỗi lần chạy chỉ chọn đúng một phiên bản nguồn. Không đưa thêm dữ kiện CDC hoặc tình huống khác vào phép tính của bài.

## 8. Tạo nguồn mô phỏng có thể điều khiển

Dự án tối thiểu:

```text
de_snapshot_lab/
├── dbt_project.yml
├── config/profiles.yml
├── models/
│   ├── raw_customer_fixture.sql
│   └── source_properties.yml
├── snapshots/
│   └── customer_history.yml
└── tests/
    ├── assert_customer_single_current.sql
    ├── assert_customer_valid_intervals.sql
    ├── assert_customer_no_overlap.sql
    └── assert_customer_current_matches_source.sql
```

Chuẩn bị toàn bộ các tệp được trình bày trong bài trước khi thực thi chuỗi lệnh. Runtime/adapter đã được cài riêng. Profile `de_snapshot_lab` có output `dev`, dùng database lab và schema riêng `dbt_snapshot_lab`; credential do cơ chế được chấp thuận cấp. Giữ thư mục `config/`, secret và artifact ngoài Git.

Tạo `dbt_project.yml`:

```yaml
name: de_snapshot_lab
version: '1.0.0'
config-version: 2
profile: de_snapshot_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
snapshot-paths: ['snapshots']
test-paths: ['tests']
vars:
  fixture_version: 1
models:
  de_snapshot_lab:
    +materialized: view
```

Tạo `models/raw_customer_fixture.sql`:

```jinja
{{ config(materialized='view') }}
{% set fixture_version = var('fixture_version', 1) %}
{% if fixture_version is not integer or fixture_version not in [1, 2, 3] %}
    {% do exceptions.raise_compiler_error('fixture_version phai la so nguyen 1, 2 hoac 3') %}
{% endif %}

with versions(fixture_version, customer_id, tier, region, source_updated_at) as (
    values
        (1, 'C01', 'silver', 'HN',
            timestamptz '2026-11-01 08:00:00+00'),
        (1, 'C02', 'bronze', 'HCM',
            timestamptz '2026-11-01 09:00:00+00'),
        (2, 'C01', 'gold', 'HN',
            timestamptz '2026-11-03 10:00:00+00'),
        (2, 'C02', 'bronze', 'HCM',
            timestamptz '2026-11-01 09:00:00+00'),
        (2, 'C03', 'silver', 'DN',
            timestamptz '2026-11-03 11:00:00+00'),
        (3, 'C01', 'gold', 'HCM',
            timestamptz '2026-11-05 12:00:00+00'),
        (3, 'C03', 'silver', 'DN',
            timestamptz '2026-11-03 11:00:00+00')
)

select
    cast(customer_id as text) as customer_id,
    cast(tier as text) as tier,
    cast(region as text) as region,
    source_updated_at
from versions
where fixture_version = {{ fixture_version }}
```

View này chỉ mô phỏng một nguồn current-state. Biến phiên bản được nhúng khi dựng view; truyền `--vars` cho riêng `dbt snapshot` không tự dựng lại view ở phiên bản khác. Chuỗi lệnh phải có bước cập nhật nguồn fixture trước mỗi lần chụp.

Tạo `models/source_properties.yml`:

```yaml
version: 2
models:
  - name: raw_customer_fixture
    columns:
      - name: customer_id
        data_tests: [not_null, unique]
      - name: source_updated_at
        data_tests: [not_null]
```

Trong lab, so bảng dữ kiện để xác nhận nguồn đầy đủ. Các test trên phát hiện null/trùng theo cột đã nêu, chưa chứng minh một lần extract thật đã lấy đủ khách hàng. Một nguồn rỗng cũng có thể vượt qua các kiểm tra null/unique; cần kiểm tra hoàn tất lô và số liệu nguồn tương ứng trước bước snapshot thật.

## 9. Khai báo snapshot YAML và đọc metadata

Tạo `snapshots/customer_history.yml`:

```yaml
snapshots:
  - name: customer_history
    relation: ref('raw_customer_fixture')
    description: Lich su hang va khu vuc khach hang trong fixture.
    config:
      strategy: timestamp
      unique_key: customer_id
      updated_at: source_updated_at
      hard_deletes: invalidate
    columns:
      - name: customer_id
        data_tests: [not_null]
      - name: dbt_scd_id
        data_tests: [not_null, unique]
      - name: dbt_valid_from
        data_tests: [not_null]
```

YAML định nghĩa snapshot bằng `relation`, strategy và khóa; còn các thuộc tính cột gắn kiểm tra. Xem [Snapshot properties](https://docs.getdbt.com/reference/snapshot-properties) và [Snapshot configurations](https://docs.getdbt.com/reference/snapshot-configs).

Trong dự án tối thiểu, không đặt custom schema hay đổi macro đặt tên, nên snapshot dùng schema target của lab. Nếu dự án thật có cấu hình schema/database riêng, phải kiểm tra relation được giải quyết trước khi chạy. Đừng mặc định snapshot luôn nằm cùng chỗ với model nguồn hoặc luôn ở một schema tên `snapshots`.

Các cột cần quan sát:

| Cột | Cách sử dụng trong bài |
|---|---|
| `customer_id` | Khóa thực thể từ nguồn, có thể có nhiều phiên bản |
| `tier`, `region`, `source_updated_at` | Thuộc tính và marker nguồn của phiên bản |
| `dbt_scd_id` | Định danh phiên bản do cơ chế snapshot tạo; không phải số thứ tự nghiệp vụ |
| `dbt_valid_from` | Mốc đầu khoảng của phiên bản theo strategy |
| `dbt_valid_to` | Mốc cuối; NULL khi đang mở theo cấu hình mặc định của bài |
| `dbt_updated_at` | Metadata marker được snapshot sử dụng, không mặc định là thời điểm job chạy |

Không hardcode giá trị hash của `dbt_scd_id` trong bài kiểm tra. Cần biết quan hệ giữa phiên bản và thực thể, không cần biến một chi tiết sinh mã thành khóa nghiệp vụ. Các metadata có thể được đổi tên theo cấu hình; code bài giữ tên mặc định.

Cấu hình `dbt_valid_to_current` có thể dùng một biểu thức tĩnh làm giá trị cuối cho phiên bản mở thay NULL. Bài không bật nó, nên các truy vấn dùng `IS NULL`. Thay quy ước trên bảng đã có lịch sử cần migration; cấu hình mới không tự cập nhật mọi dòng mở cũ. Xem [dbt_valid_to_current](https://docs.getdbt.com/reference/resource-configs/dbt_valid_to_current).

Không trộn hai quy ước NULL và ngày tương lai trong truy vấn rồi mặc định mọi consumer vẫn đúng. Nếu tổ chức dùng sentinel, định nghĩa lại rõ điều kiện current và khoảng hiệu lực cho cả dữ liệu cũ lẫn mới.

## 10. Chạy lần đầu rồi chụp lại cùng một trạng thái

Mở PowerShell ở gốc dự án, trong phiên đã được cấp môi trường kết nối:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_snapshot_lab',
    '--target', 'dev'
)
$v1 = '{fixture_version: 1}'
$v2 = '{fixture_version: 2}'
$v3 = '{fixture_version: 3}'
```

Xác nhận database/schema là vùng lab mới và bảng lịch sử chưa có. Nếu đã tồn tại từ một bài thực hành trước, dùng một schema thử nghiệm mới theo quy trình thay vì xóa lịch sử đang có. Có thể kiểm tra trong SQL client PostgreSQL:

```sql
select to_regclass('dbt_snapshot_lab.customer_history') as existing_snapshot;
```

Giá trị NULL biểu diễn không tìm thấy relation theo tên đó; vẫn phải chắc client đang kết nối đúng database. Trong dự án có tên khác, thay bằng relation đã được giải quyết.

Dựng và kiểm tra nguồn phiên bản 1:

```powershell
& $dbt debug @common
if ($LASTEXITCODE -ne 0) { throw 'Ket noi lab chua dat' }

& $dbt run @common --vars $v1 --select raw_customer_fixture --target-path target/v1_source
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc nguon v1' }

& $dbt test @common --vars $v1 --select raw_customer_fixture --indirect-selection cautious --target-path target/v1_source_test
if ($LASTEXITCODE -ne 0) { throw 'Nguon v1 vi pham kiem tra' }
```

`cautious` ở bước test nguồn nhằm tránh kéo vào phép đối chiếu nhiều parent khi snapshot chưa được tạo. Nó không chứng minh source hoàn chỉnh; vẫn đối chiếu hai khách hàng đúng fixture trước bước tiếp theo.

```powershell
& $dbt snapshot @common --vars $v1 --select customer_history --target-path target/v1_snapshot
if ($LASTEXITCODE -ne 0) { throw 'Snapshot v1 that bai' }
```

`dbt snapshot` thực thi tài nguyên snapshot được chọn, khác với `dbt run` chỉ dựng model. Cần lịch gọi phù hợp để tích lũy lịch sử. Xem [dbt snapshot command](https://docs.getdbt.com/reference/commands/snapshot).

Quan sát bảng:

```sql
select customer_id, tier, region, source_updated_at,
       dbt_valid_from, dbt_valid_to, dbt_scd_id
from dbt_snapshot_lab.customer_history
order by customer_id, dbt_valid_from;
```

Kỳ vọng có 2 dòng đang mở, một cho C01 và một cho C02. Với timestamp strategy này, mốc đầu tương ứng marker nguồn đã cho; không diễn giải chúng là bằng chứng warehouse đã thực thi snapshot vào đúng ngày đó.

Chụp lại mà không đổi view nguồn:

```powershell
& $dbt snapshot @common --vars $v1 --select customer_history --target-path target/v1_repeat
if ($LASTEXITCODE -ne 0) { throw 'Chup lai v1 that bai' }
```

Kỳ vọng vẫn 2 dòng, 2 dòng mở. Không có lý do tạo một phiên bản mới chỉ vì job được gọi lại khi marker và trạng thái nguồn giữ nguyên. Ghi kết quả thật vào biên bản; đây mới là kỳ vọng của trường hợp kiểm thử cụ thể.

## 11. Ghi nhận thay đổi và phát hiện mất dòng

Chuyển nguồn sang phiên bản 2, kiểm tra nguồn rồi chụp:

```powershell
& $dbt run @common --vars $v2 --select raw_customer_fixture --target-path target/v2_source
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc nguon v2' }

& $dbt test @common --vars $v2 --select raw_customer_fixture --indirect-selection cautious --target-path target/v2_source_test
if ($LASTEXITCODE -ne 0) { throw 'Nguon v2 vi pham kiem tra' }

& $dbt snapshot @common --vars $v2 --select customer_history --target-path target/v2_snapshot
if ($LASTEXITCODE -ne 0) { throw 'Snapshot v2 that bai' }
```

Kỳ vọng C01 silver được đóng ở marker mới `2026-11-03 10:00+00`, C01 gold/HN được thêm, C02 giữ phiên bản cũ, C03 được thêm. Tổng có 4 dòng lịch sử, trong đó 3 dòng mở.

Sau đó thực hiện cùng chuỗi với phiên bản 3:

```powershell
& $dbt run @common --vars $v3 --select raw_customer_fixture --target-path target/v3_source
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc nguon v3' }

& $dbt test @common --vars $v3 --select raw_customer_fixture --indirect-selection cautious --target-path target/v3_source_test
if ($LASTEXITCODE -ne 0) { throw 'Nguon v3 vi pham kiem tra' }

& $dbt snapshot @common --vars $v3 --select customer_history --target-path target/v3_snapshot
if ($LASTEXITCODE -ne 0) { throw 'Snapshot v3 that bai' }
```

Trước snapshot v3, phải xác nhận nguồn đúng hai khách hàng C01/C03 và sự vắng mặt C02 là có chủ đích theo fixture. Đừng coi một source test đạt là tự động đủ điều kiện đóng lịch sử mất dòng.

Sau v3, bảng kỳ vọng theo các cột chính:

| Khách | Hạng | Khu vực | dbt_valid_from, UTC | dbt_valid_to, UTC |
|---|---|---|---|---|
| C01 | silver | HN | 01/11/2026 08:00 | 03/11/2026 10:00 |
| C01 | gold | HN | 03/11/2026 10:00 | 05/11/2026 12:00 |
| C01 | gold | HCM | 05/11/2026 12:00 | NULL |
| C02 | bronze | HCM | 01/11/2026 09:00 | D, mốc phát hiện thực tế |
| C03 | silver | DN | 03/11/2026 11:00 | NULL |

Có 5 dòng lịch sử và 2 dòng đang mở. C02 giữ dòng lịch sử đã đóng; không có dòng xóa riêng vì lab dùng `invalidate`.

D phải được lấy từ dữ liệu thật của invocation, không tự điền ngày 5/11. Nếu thực hành trong tháng 12, C02 có thể được đóng ở mốc tháng 12 dù các thay đổi thuộc tính dùng marker nguồn tháng 11. Sự khác nhau đó là một giới hạn ngữ nghĩa cần công bố, không phải lỗi định dạng ngày.

## 12. Truy vấn hiện tại và truy vấn tại một thời điểm

### 12.1. Lấy các phiên bản đang mở

```sql
select customer_id, tier, region
from dbt_snapshot_lab.customer_history
where dbt_valid_to is null;
```

Sau v3, kỳ vọng C01 gold/HCM và C03 silver/DN. Điều này phản ánh trạng thái mở theo cấu hình invalidate và những lần chụp đã hoàn tất; không chứng minh nguồn hiện tại không tiếp tục đổi sau lần chụp gần nhất.

Nếu dùng `new_record`, một phiên bản mở có thể là tombstone xóa. Khi đó chỉ lọc valid_to là chưa đủ để lấy khách hàng hoạt động; cần xử lý cờ xóa theo cấu hình và kiểu dữ liệu thực tế. Không tái sử dụng truy vấn của lab cho mọi hard-delete policy.

### 12.2. Lấy thuộc tính của C01 tại một mốc

Quy ước khoảng trong bài là nửa mở `[valid_from, valid_to)`: bao gồm đầu, loại cuối.

```sql
with point_in_time as (
    select timestamptz '2026-11-04 12:00:00+00' as observed_time
)
select h.customer_id, h.tier, h.region,
       h.dbt_valid_from, h.dbt_valid_to
from dbt_snapshot_lab.customer_history h
cross join point_in_time p
where h.customer_id = 'C01'
  and p.observed_time >= h.dbt_valid_from
  and (p.observed_time < h.dbt_valid_to or h.dbt_valid_to is null);
```

Kỳ vọng C01 gold/HN. Nếu dùng thời điểm đúng `2026-11-03 10:00+00`, phiên bản mới gold/HN được chọn; silver/HN đã kết thúc tại mốc đó. `BETWEEN` bao gồm cả hai biên có thể làm chọn hai phiên bản ở mốc chuyển, nên không dùng thay cho điều kiện nửa mở này.

Không tìm thấy phiên bản trước mốc đầu không đồng nghĩa đã chứng minh khách hàng không tồn tại trong thế giới thực. Có thể lịch sử mới bắt đầu thu thập hoặc lần đầu quan sát chỉ chứa trạng thái gần nhất. Phải nêu rõ phạm vi lịch sử mà hệ thống đủ bằng chứng trả lời.

### 12.3. Câu hỏi “tại thời điểm” nào đang được trả lời?

Với C01, bài chủ đích coi marker nguồn là mốc áp dụng cho thuộc tính trong fixture. Với C02, mốc D chỉ là phát hiện mất dòng. Vì vậy, một phép truy vấn C02 tại tháng 11 có thể còn thấy phiên bản trước D nếu D thực tế nằm ở tháng 12, dù fixture v3 đã không chứa C02.

Không sửa tùy ý D thành thời gian thuộc tính của C01 để làm bảng trông đồng nhất. Nếu cần thời điểm xóa nghiệp vụ chính xác, phải thu sự kiện hoặc cột nguồn có ý nghĩa đó. Nếu cần biết “tại một ngày báo cáo trước đây hệ thống đã biết gì”, cần lưu cả thời điểm quan sát và chính sách tái lập báo cáo.

## 13. Nối giao dịch với phiên bản khách hàng đúng thời gian

Dùng bốn sự kiện giả định, cùng một đơn vị tiền quy ước:

| event_id | customer_id | event_at, UTC | amount |
|---|---|---|---|
| E01 | C01 | 02/11/2026 12:00 | 100 |
| E02 | C01 | 04/11/2026 12:00 | 150 |
| E03 | C01 | 06/11/2026 12:00 | 200 |
| E04 | C03 | 02/11/2026 12:00 | 50 |

Cần phân loại theo lịch sử ở thời điểm sự kiện, không phải hạng/khu vực hiện tại. Sau khi đã chụp đủ v1 → v2 → v3:

```sql
with events(event_id, customer_id, event_at, amount) as (
    values
        ('E01', 'C01', timestamptz '2026-11-02 12:00:00+00', 100),
        ('E02', 'C01', timestamptz '2026-11-04 12:00:00+00', 150),
        ('E03', 'C01', timestamptz '2026-11-06 12:00:00+00', 200),
        ('E04', 'C03', timestamptz '2026-11-02 12:00:00+00', 50)
)
select
    e.event_id,
    e.customer_id,
    e.event_at,
    e.amount,
    h.dbt_scd_id as customer_version_id,
    h.tier,
    h.region
from events e
left join dbt_snapshot_lab.customer_history h
    on e.customer_id = h.customer_id
   and e.event_at >= h.dbt_valid_from
   and (e.event_at < h.dbt_valid_to or h.dbt_valid_to is null)
order by e.event_id;
```

Kỳ vọng:

| Sự kiện | Thuộc tính khớp | Giải thích |
|---|---|---|
| E01 | silver / HN | Nằm trong phiên bản đầu của C01 |
| E02 | gold / HN | Sau đổi hạng, trước đổi khu vực |
| E03 | gold / HCM | Sau đổi khu vực |
| E04 | Không khớp lịch sử | Trước mốc đầu của C03 trong dữ liệu đã có |

Giữ left join để E04 không bị âm thầm bỏ khỏi số liệu. Tổng đầu vào là 500; phần có lịch sử khớp là 450, phần chưa khớp là 50. Cách biểu diễn nhóm chưa khớp phải được thiết kế rõ cho báo cáo, không tự gán thuộc tính hiện tại của C03 cho sự kiện trước mốc đầu.

Nếu chỉ join theo customer_id, ba sự kiện của C01 có thể khớp cả ba phiên bản, làm nhân số dòng và tổng. Nếu join chỉ current, cả ba có thể thành gold/HCM, khiến lịch sử bị phân loại lại sai yêu cầu. Điều kiện khoảng và việc không chồng khoảng là hai lớp kiểm soát phải đi cùng nhau.

Với dữ liệu thật, cần kiểm tra mỗi fact khớp tối đa một phiên bản và theo dõi tỷ lệ không khớp. Fact tới muộn có thể vẫn join đúng nếu thời gian sự kiện và lịch sử còn đầy đủ; lịch sử thiếu không được chữa bằng một phép `coalesce` sang current mà không công bố thay đổi ý nghĩa.

Một dimension phục vụ có thể giữ `dbt_scd_id` làm liên kết phiên bản theo thiết kế của nhóm, nhưng phải xem xét sự ổn định khi migration hoặc sửa lịch sử. Không đồng nhất nó với khóa khách hàng của ứng dụng.

## 14. Kiểm tra lịch sử theo grain và khoảng hiệu lực

Các data test dưới đây trả dòng vi phạm. Chúng bổ sung cho kiểm tra metadata/khóa đã khai báo trong YAML.

### 14.1. Tối đa một phiên bản mở cho mỗi khách hàng

Tạo `tests/assert_customer_single_current.sql`:

```sql
select customer_id
from {{ ref('customer_history') }}
where dbt_valid_to is null
group by customer_id
having count(*) > 1
```

Không yêu cầu mọi khách hàng từng xuất hiện đều có một phiên bản mở: C02 đã bị invalidate ở v3 nên có 0 phiên bản mở là đúng. “Tối đa một” và “đúng một cho mọi khách hàng đang có trong nguồn đầy đủ” là hai phép kiểm tra khác nhau.

### 14.2. Khoảng đóng có thứ tự đúng

Tạo `tests/assert_customer_valid_intervals.sql`:

```sql
select customer_id, dbt_scd_id, dbt_valid_from, dbt_valid_to
from {{ ref('customer_history') }}
where dbt_valid_from is null
   or (dbt_valid_to is not null and dbt_valid_to <= dbt_valid_from)
```

Fixture dùng các mốc phân biệt rõ, nên yêu cầu khoảng đóng có độ dài dương. Nếu một hệ thống có thể quan sát nhiều thay đổi cùng độ chính xác timestamp, cần định nghĩa thứ tự/độ phân giải và chính sách cho khoảng bằng 0; không bỏ kiểm tra mà không có hợp đồng mới.

### 14.3. Các khoảng của cùng khách hàng không chồng nhau

Tạo `tests/assert_customer_no_overlap.sql`:

```sql
with sequenced as (
    select
        customer_id,
        dbt_scd_id,
        dbt_valid_from,
        dbt_valid_to,
        lead(dbt_valid_from) over (
            partition by customer_id
            order by dbt_valid_from, dbt_scd_id
        ) as next_valid_from
    from {{ ref('customer_history') }}
)
select *
from sequenced
where next_valid_from is not null
  and (dbt_valid_to is null or dbt_valid_to > next_valid_from)
```

Khoảng kết thúc đúng ở mốc đầu khoảng kế tiếp không chồng theo quy ước nửa mở. Một khoảng còn mở trong khi đã có phiên bản sau cũng vi phạm. Khoảng trống có thể hợp lệ khi thực thể bị mất rồi xuất hiện lại; test không tự buộc lịch sử liên tục khi hợp đồng chưa yêu cầu.

### 14.4. Phiên bản mở khớp nguồn đầy đủ hiện tại

Tạo `tests/assert_customer_current_matches_source.sql`:

```sql
with current_history as (
    select customer_id, tier, region, source_updated_at
    from {{ ref('customer_history') }}
    where dbt_valid_to is null
)
select
    coalesce(s.customer_id, h.customer_id) as customer_id,
    s.tier as source_tier,
    h.tier as history_tier
from {{ ref('raw_customer_fixture') }} s
full outer join current_history h
    on s.customer_id = h.customer_id
where s.customer_id is null
   or h.customer_id is null
   or s.tier is distinct from h.tier
   or s.region is distinct from h.region
   or s.source_updated_at is distinct from h.source_updated_at
```

Phép kiểm tra phù hợp fixture nguồn đầy đủ và `hard_deletes: invalidate`. Nó không áp nguyên trạng cho `ignore` hoặc `new_record`. Với nguồn thật, phải bảo đảm bảng so sánh vẫn là cùng trạng thái đầu vào; nếu nguồn tiếp tục thay sau snapshot, sai lệch có thể do chênh thời điểm chứ không phải snapshot xử lý sai.

Sau mỗi lần chụp thành công, có thể chạy mọi test trong đúng dự án tối thiểu:

```powershell
& $dbt test @common --vars $v3 --target-path target/v3_history_test
if ($LASTEXITCODE -ne 0) { throw 'Lich su hoac nguon vi pham kiem tra' }
```

Ở v1/v2, dùng bộ biến và thư mục artifact tương ứng. Việc test đạt không chứng minh đã ghi được trạng thái giữa hai lần chụp hoặc thời gian nghiệp vụ chính xác ngoài hợp đồng đã nêu. Nó chứng minh các ràng buộc được kiểm tra trên dữ liệu hiện có.

## 15. Những thay đổi snapshot không thể tự khôi phục

### Nhiều trạng thái giữa hai lần chạy

Giả sử giữa hai lần chụp, C01 chuyển silver → gold → silver và marker cuối có tiến lên. Timestamp strategy có thể thêm một phiên bản silver mới vì marker đã đổi, nhưng thuộc tính gold trung gian không còn trong current-state để chụp. Với check chỉ theo tier/region, nếu giá trị trở lại như trước, có thể không ghi thêm phiên bản nào.

Nếu nguồn xóa rồi tạo lại cùng khóa giữa hai lần chụp và khóa đang có mặt lúc đọc, việc đã từng mất dòng cũng có thể không được phát hiện. Tăng tần suất có thể giảm khoảng mù nhưng không biến polling thành log đầy đủ mọi sự kiện.

### Thuộc tính đổi nhưng timestamp không tiến

Trong timestamp strategy, tier đổi mà marker không mới hơn có thể không tạo phiên bản mới. Khi đó, phép current-versus-source có thể phát hiện khác biệt thuộc tính, nhưng lịch sử đã bị thiếu thông tin về thời điểm thật. Chọn check hoặc sửa hợp đồng nguồn cần được đánh giá như thay đổi thiết kế, không chỉ một cấu hình để chạy qua.

### Dữ liệu cũ hoặc backfill

Nạp một trạng thái nguồn cũ sau một trạng thái mới không có nghĩa snapshot sẽ chèn đúng phiên bản quá khứ vào giữa lịch sử hiện có. Strategy timestamp dựa vào quan hệ marker của trạng thái đang quản lý; snapshot không phải thuật toán tổng quát để sắp lại mọi sự kiện đến sai thứ tự.

Nếu đã có event log hoặc bảng lịch sử đầy đủ từ nguồn, có thể xây dimension lịch sử trực tiếp từ dữ liệu đó với quy tắc rõ ràng. Không nhất thiết phải bỏ log về current-state rồi trông chờ snapshot khôi phục lịch sử vốn đã có.

### Đổi logic trong query đầu vào

Một thay đổi chuẩn hóa region, sửa mapping hoặc đổi kiểu dữ liệu có thể làm giá trị khác dù ứng dụng nguồn không đổi. Cần phân biệt lịch sử do sự kiện nghiệp vụ với thay đổi do code. Giữ query snapshot gần nguồn và quản lý migration khi đổi logic giúp giảm việc lịch sử chứa những phiên bản không giải thích được.

## 16. Vận hành snapshot như một tài sản lịch sử

### Lịch chụp và thứ tự xử lý

Một chuỗi vận hành có thể gồm: ingestion hoàn tất → kiểm tra trạng thái nguồn → snapshot → kiểm tra lịch sử → dựng dimension phục vụ → công bố dữ liệu theo hợp đồng. Việc có file snapshot trong Git không làm lịch sử tự tích lũy nếu scheduler chưa gọi nó.

Chọn lịch theo tốc độ thay đổi và mức chi tiết cần phân tích. Nếu phải ghi mọi lần đổi trạng thái nhanh hoặc thời điểm xóa chính xác, cần đánh giá CDC/event log thay vì chỉ tăng polling. Lưu rõ các lần chạy bị bỏ lỡ; một lần chạy bù không tự đọc lại những trạng thái đã bị ghi đè trong khoảng gián đoạn.

Một snapshot relation cần cơ chế tránh hai writer cùng cập nhật ngoài thiết kế. CI và máy phát triển dùng schema riêng; không chụp thử bằng cùng đích chứa lịch sử production. Tên output `dev` cũng không thay thế giới hạn quyền ở database.

### Giữ lịch sử khi triển khai mã nguồn

Snapshot table chứa thông tin có thể không còn trong current-state nguồn. Xóa nó rồi chạy lại chỉ tạo lịch sử từ trạng thái còn nhìn thấy; không khôi phục các phiên bản đã mất.

Không dùng quy trình dọn các bảng model tạm để dọn luôn snapshot. Cũng không xem cờ full refresh của workflow model là một bản backup hoặc cách dựng lại lịch sử: snapshot không được xử lý như một model table tùy ý. Tài liệu mô tả snapshot giữ lịch sử khi chạy và không dùng full refresh để tái tạo bảng từ đầu. Xem [Snapshot run behavior](https://docs.getdbt.com/docs/build/snapshots#how-snapshots-work).

Đổi khóa, strategy, metadata column names, hard-delete policy hoặc vị trí lưu là một migration trạng thái. Cần ghi nhận bảng hiện tại, có phương án phục hồi, kiểm chứng trên bản thử nghiệm và đối chiếu downstream trước khi chuyển. Một lần parse thành công không chứng minh bảng cũ đã tương thích cấu hình mới.

Backup phải giữ dữ liệu cùng metadata cần dùng; chỉ giữ mã YAML không đủ. Chính sách retention cần tính cả nhu cầu phân tích lịch sử, khả năng phục hồi và phạm vi thuộc tính được phép lưu. Việc nguồn xóa một khách hàng không tự xóa mọi phiên bản khỏi snapshot; đó là quyết định dữ liệu riêng cần được xử lý theo yêu cầu thực tế.

### Bằng chứng cho một lần chụp

Mẫu biên bản:

```yaml
source_revision: '<commit-thuc-te>'
runtime_version: '<phien-ban-da-quan-sat>'
adapter_version: '<phien-ban-da-quan-sat>'
profile: 'de_snapshot_lab'
target: 'dev'
snapshot_name: 'customer_history'
resolved_relation: '<database-schema-relation-thuc-te>'
strategy: 'timestamp'
unique_key: 'customer_id'
updated_at_column: 'source_updated_at'
hard_deletes: 'invalidate'
input_revision: '<phien-ban-fixture-hoac-lo-nguon-thuc-te>'
source_completeness: '<bang-chung-nguon-day-du>'
invocation_id: '<id-thuc-te-neu-co>'
artifact_directory: '<thu-muc-cua-buoc-chup>'
observed_total_versions: '<so-thuc-te>'
observed_current_versions: '<so-thuc-te>'
history_tests: '<chua-chay-hoac-ket-qua-da-quan-sat>'
limitations: '<khoang-mu-va-moc-thoi-gian-chua-duoc-chung-minh>'
```

Trong lab, các mốc kỳ vọng là:

| Bước | Tổng phiên bản | Phiên bản mở | Điều được kiểm tra |
|---|---|---|---|
| Chụp v1 | 2 | 2 | Tạo lịch sử ban đầu |
| Chụp lại v1 | 2 | 2 | Nguồn không đổi không sinh thêm phiên bản |
| Chụp v2 | 4 | 3 | Đổi hạng và thêm khách mới |
| Chụp v3 | 5 | 2 | Đổi khu vực và invalidate C02 |

Lưu artifact từng bước để không mất bằng chứng do invocation sau ghi lại cùng đường dẫn. Đường dẫn `target/v3_snapshot` là thư mục artifact; nó không tạo một schema lịch sử mới và không tách trạng thái database khỏi các bước trước.

## 17. Khoanh vùng lỗi và sai lệch lịch sử

| Biểu hiện | Điều cần kiểm tra trước | Hướng xử lý có ích |
|---|---|---|
| Không thấy phiên bản mới dù thuộc tính đổi | Strategy timestamp và marker nguồn | So marker đã chụp với marker hiện tại; kiểm tra hợp đồng nguồn |
| Mỗi lần chạy lại thêm một phiên bản | Timestamp được sinh lại, cột check có nhiễu hoặc logic không ổn định | Xác định cột/biểu thức thay đổi mà không có sự kiện nghiệp vụ |
| Nhiều dòng mở cho một khóa | Nguồn trùng/null khóa, chạy đồng thời hoặc migration lỗi | Giữ bằng chứng, kiểm tra source grain và trạng thái bảng |
| Nhiều khách hàng bị đóng cùng lúc | Nguồn thiếu, filter mới hoặc extract chưa hoàn tất | Kiểm tra nguồn đầy đủ trước khi tiếp tục chụp |
| Cột mới có NULL trong lịch sử cũ | Dữ liệu trước đây chưa lưu thuộc tính đó | Không tự bịa giá trị quá khứ; đánh giá nguồn bổ sung nếu có |
| Join làm doanh thu tăng bất thường | Thiếu điều kiện thời gian hoặc khoảng chồng | Kiểm tra một fact khớp tối đa một phiên bản |
| Khách hàng xóa vẫn có dòng current | Policy ignore hoặc chưa có lần chụp sau xóa | Đối chiếu policy và trạng thái nguồn tại lần đọc |
| Truy vấn current không còn đúng sau đổi cấu hình | Đã dùng sentinel hoặc tombstone thay quy ước cũ | Sửa truy vấn theo hợp đồng mới và migrate dữ liệu cũ |
| Snapshot target thiếu metadata | Đích không phải snapshot table đúng cấu trúc hoặc trùng tên relation | Kiểm tra relation đích và lịch sử triển khai, không xóa tùy tiện |
| Thời gian bị lệch vài giờ | Timezone hoặc kiểu timestamp giữa nguồn và đích | Đối chiếu giá trị tuyệt đối/offset, không chỉ chuỗi hiển thị |
| Sự kiện cũ không khớp dimension | Ngoài phạm vi lịch sử, gap hoặc time contract sai | Giữ fact ở nhóm chưa khớp và điều tra nguồn lịch sử |

Các sửa đổi lịch sử cần có bằng chứng trước/sau. Đừng update hàng loạt valid_from/valid_to chỉ để làm test không chồng khoảng đạt mà chưa xác định khoảng đúng. Một bảng vượt qua test cấu trúc vẫn có thể biểu diễn lịch sử sai nghiệp vụ.

Nếu một lần snapshot lỗi, xem trạng thái relation thực tế theo cơ chế giao dịch của adapter/engine trước khi retry. Không suy ra mọi thao tác đã rollback chỉ từ việc tiến trình trả mã lỗi; cũng không giả định mọi lỗi làm mất bảng lịch sử. Dùng log, artifact và dữ liệu đích để xác định phần đã hoàn thành.

Khi nhờ hỗ trợ, cung cấp strategy, khóa, marker/check_cols, hard-delete policy, phiên bản, relation và một ví dụ trước/sau đã loại thông tin nhạy cảm. Đính kèm đúng invocation và chỉ rõ sai lệch mong đợi; không chỉ gửi câu “snapshot có dòng trùng”.

## 18. Bài tập thực hành và phân tích

### Bài A — Dự đoán lịch sử của fixture

Dùng đúng v1 → v2 → v3 và cấu hình timestamp/invalidate của bài.

1. Sau mỗi bước có bao nhiêu tổng phiên bản và bao nhiêu phiên bản mở?
2. Vì sao customer_id không được unique trên toàn bộ bảng lịch sử?
3. Mốc đóng của phiên bản C01 silver đến từ đâu?
4. Mốc đóng C02 có được đặt bằng `2026-11-05 12:00+00` chỉ vì đó là timestamp mới nhất còn thấy trong v3 không?
5. Chụp lại v1 ngay sau lần v1 đầu, trước khi chuyển sang v2, kỳ vọng có thêm phiên bản không?

### Bài B — Truy vấn theo thời gian

Sau khi đã lưu đủ ba trạng thái:

1. C01 ở đúng `2026-11-03 10:00+00` thuộc phiên bản nào?
2. Ba sự kiện E01/E02/E03 lần lượt mang hạng và khu vực nào?
3. E04 được gán silver/DN từ current có đúng câu hỏi phân loại theo lịch sử ở thời điểm sự kiện không?
4. Nếu giữ left join, tổng tiền vào và tổng tiền chưa khớp là bao nhiêu?
5. Một temporal join trả hai dòng cho cùng một event có thể báo hiệu những lỗi nào?

### Bài C — Bỏ lỡ một lần chụp

Đây là ca phân tích độc lập; không chạy ngược lên lịch sử lab đang có. Giả sử snapshot chỉ quan sát v1 rồi v3, chưa từng thấy v2.

1. Có thu được phiên bản C01 gold/HN trong v2 không?
2. Tổng phiên bản sau v3 dự kiến là bao nhiêu theo dữ kiện này?
3. Metadata có thể làm C01 silver kéo dài đến marker 5/11; điều đó có chứng minh khách thật sự còn silver ngày 4/11 không?
4. Có thể chạy lại snapshot ngày hôm sau để tự khôi phục v2 từ nguồn current v3 không?
5. Nguồn dữ liệu nào có thể giúp khôi phục nếu có?

### Bài D — Chọn chiến lược

Hai tình huống độc lập:

- Nguồn A có marker đáng tin, cập nhật khi tier/region thay và có quy ước UTC rõ.
- Nguồn B không có marker, nhưng có các cột tier/region ổn định và một cột `loaded_at` thay mỗi lần ingest dù nghiệp vụ không đổi.

Chọn strategy ban đầu và nêu cấu hình cần thiết. Với B, phân tích việc dùng `check_cols: all`. Với A, nêu một phép kiểm chứng để phát hiện thuộc tính đổi mà marker không tiến.

### Bài E — Chuẩn bị vận hành

Một nhóm muốn bật hard-delete invalidation trên nguồn được nạp theo lô. Thỉnh thoảng lô trả về thiếu 40% khóa do lỗi phía extract, rồi lần sau lại đủ.

Hãy đề xuất điều kiện cho phép snapshot chạy, tín hiệu cảnh báo và cách giữ bằng chứng khi nguồn thiếu. Giải thích vì sao null/unique test trên nguồn có thể vẫn đạt. Sau đó nêu những việc cần làm trước khi đổi hard-delete policy trên một snapshot table đã có lịch sử.

### Bài F — Thực hành có biên bản

Nếu đã có vùng lab mới và quyền phù hợp, tạo đầy đủ các tệp rồi chạy chuỗi trong bài. Lưu số phiên bản, phiên bản mở, các mốc hiệu lực C01 và mốc D thật của C02; chạy data test và truy vấn fact theo thời gian.

Nếu chưa có tài nguyên, hoàn thành tính tay và thiết kế lệnh, đánh dấu các bước kết nối/thực thi là chưa chạy. Không tự tạo một log thành công để điền biên bản. Trong cả hai trường hợp, nêu rõ dữ kiện nào không đủ để kết luận thời điểm xóa nghiệp vụ của C02.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

Sau v1 có 2 phiên bản/2 mở; chụp lại cùng v1 vẫn 2/2; v2 là 4/3; v3 là 5/2. C01 có ba phiên bản nên khóa thực thể lặp là đúng. Khóa phiên bản và các ràng buộc khoảng cần được kiểm tra riêng.

Mốc đóng C01 silver lấy từ marker mới 3/11 lúc 10:00 theo strategy của fixture. Mốc D của C02 là phát hiện mất dòng trong lần chụp tương ứng; không được mượn timestamp của C01 làm thời điểm xóa C02. Không có một sự kiện xóa nguồn trong đề để suy ra thời gian nghiệp vụ chính xác.

### Đối chiếu bài B

Tại biên 3/11 lúc 10:00, điều kiện nửa mở chọn gold/HN. E01 là silver/HN, E02 gold/HN, E03 gold/HCM. E04 trước mốc đầu lịch sử C03 nên chưa khớp; gán current sẽ thay câu hỏi được trả lời.

Tổng là `100 + 150 + 200 + 50 = 500`, phần chưa khớp là 50. Hai dòng/event có thể do thiếu điều kiện khoảng, khoảng chồng, trùng phiên bản hoặc fact không còn đúng grain; cần khoanh vùng theo key và thời gian, không thêm `distinct` để che nguyên nhân.

### Đối chiếu bài C

Không thu được gold/HN vì v2 chưa được quan sát. Sau v3 có hai phiên bản C01, một phiên bản C02 đã đóng và một C03: tổng 4 phiên bản, 2 mở.

Khoảng silver kéo đến marker mới không chứng minh source không từng ở gold/HN trước đó. Nó chỉ là lịch sử được dựng từ các trạng thái đã thấy và quy tắc timestamp. Chạy lại trên cùng v3 không làm v2 xuất hiện trở lại. Một event log, CDC, backup hoặc bảng lịch sử đáng tin từ nguồn có thể cung cấp dữ kiện để thiết kế khôi phục; cần giữ thứ tự và ý nghĩa thời gian của dữ liệu đó.

### Đối chiếu bài D

Nguồn A là ứng viên cho timestamp với khóa thực thể và cột marker được cấu hình. Cần kiểm tra thuộc tính current so với phiên bản mở sau chụp, đồng thời có kiểm soát chất lượng marker; khi thuộc tính khác nhưng marker không tiến, test current-versus-source có thể báo lệch.

Nguồn B là ứng viên cho check với `check_cols: [tier, region]` theo yêu cầu lưu lịch sử đó. `all` kéo loaded_at vào tập so sánh có thể tạo phiên bản mỗi lần ingest. Mốc check không cấu hình timestamp nguồn chủ yếu phản ánh thời gian quan sát/xử lý, không tự là hiệu lực nghiệp vụ.

Cả hai strategy vẫn bỏ lỡ những trạng thái không còn trong nguồn khi chúng chạy. Nếu phải ghi đầy đủ các lần chuyển, cần nguồn lịch sử/sự kiện phù hợp.

### Đối chiếu bài E

Cần bằng chứng lô hoàn tất và đúng phạm vi trước snapshot: trạng thái extract/load, đối chiếu manifest/số lượng/khóa hoặc các tín hiệu sẵn sàng theo thiết kế nguồn. Độ sụt bất thường là tín hiệu cảnh báo để điều tra, không tự là bằng chứng 40% khách đã bị xóa.

Null/unique có thể đạt vì phần còn lại vẫn có khóa hợp lệ và duy nhất. Nếu nguồn thiếu, không cho bước chụp biến sự thiếu đó thành kết thúc lịch sử; giữ dữ kiện nguồn, trạng thái job và các mốc thời gian để xử lý lại đúng thiết kế.

Đổi hard-delete policy trên bảng cũ cần đánh giá cấu hình/metadata hiện tại, ý nghĩa downstream, khả năng phục hồi và migration đã kiểm chứng ở vùng riêng. Không mặc định thêm một dòng YAML sẽ tự chuyển đổi chính xác mọi lịch sử cũ.

### Đối chiếu bài F

Một biên bản đạt cần nối được source version, invocation, cấu hình, relation, kết quả test và dữ liệu quan sát. Các số 5 phiên bản/2 mở hoặc tổng fact 500 là kỳ vọng để đối chiếu, không thay thế kết quả thật.

Mốc D cho biết khi snapshot phát hiện/phản ánh sự vắng mặt theo policy đã chọn. Dữ liệu không có thời điểm xóa tại ứng dụng, cũng không có mọi trạng thái trung gian; phải giữ giới hạn đó trong kết luận.

## 20. Tiêu chí bàn giao lịch sử snapshot

Một snapshot có thể được bàn giao khi người nhận xác định được:

- Thực thể, grain nguồn, khóa ổn định và các thuộc tính cần giữ lịch sử.
- Strategy phát hiện thay đổi, chất lượng marker/cột so sánh và phạm vi nguồn đầy đủ.
- Ý nghĩa của valid_from/valid_to, timezone, quy ước current và hard-delete policy.
- Lịch chụp, thứ tự với ingestion, cách phát hiện bỏ lỡ và nguồn bằng chứng cho từng invocation.
- Các kiểm tra khóa, khoảng, current, temporal join và những kết luận chưa thể chứng minh.
- Nơi bảo vệ dữ liệu lịch sử, cách migration và phục hồi nếu triển khai hoặc nguồn xảy ra lỗi.

Trong fixture, snapshot giữ được các thay đổi đã quan sát của C01 và phát hiện mất C02, đồng thời cho thấy thời gian nguồn và thời gian phát hiện xóa có thể khác nhau. Đưa cơ chế này vào warehouse hoặc lakehouse cần giữ nguyên sự rõ ràng về hợp đồng thời gian và phạm vi lịch sử, trước khi dùng nó để phân loại giao dịch hay giải thích biến động chỉ số nghiệp vụ.