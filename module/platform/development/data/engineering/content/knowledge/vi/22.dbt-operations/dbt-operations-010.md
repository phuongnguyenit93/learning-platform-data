# Xây dựng quy trình điều tra lỗi từ model đến dữ liệu nguồn

Một model dbt có thể chạy thành công nhưng tạo ra kết quả sai. Ngược lại, một model bị báo lỗi có thể chỉ là nơi đầu tiên dữ liệu không hợp lệ được dùng đến. Điều tra hiệu quả cần nối được thông báo lỗi, mã đã thực thi, relation thực tế, grain của dữ liệu và hợp đồng của nguồn.

Bài học xây dựng một quy trình dùng được khi vận hành biến đổi dữ liệu trong kho dữ liệu hoặc lakehouse: bắt đầu từ đầu ra bị ảnh hưởng, lần theo lineage đến nguồn, lập giả thuyết có thể kiểm chứng rồi sửa và phục hồi phạm vi cần thiết. Trọng tâm là bằng chứng và quan hệ nhân quả, không chỉ tìm cách làm job chuyển xanh.

Sau bài học, người học có thể:

- Phân biệt lỗi biên dịch, lỗi thực thi, lỗi test, dữ liệu sai và dữ liệu chậm.
- Gắn kết quả của một invocation với model, test và dữ liệu mà nó thực sự đọc.
- Tìm điểm đầu tiên vi phạm grain hoặc quy tắc trong chuỗi nguồn → staging → trung gian → mart.
- Dùng truy vấn nhỏ để kiểm tra giả thuyết, giữ mẫu lỗi có thể tái lập.
- Xác định cách sửa, phạm vi chạy bù và điều kiện đóng sự cố.

## 1. Điều tra phải trả lời được câu hỏi nào?

Một cuộc điều tra hoàn chỉnh cần trả lời năm câu hỏi:

1. **Điều gì sai?** Lỗi kỹ thuật, giá trị sai, thiếu dữ liệu hay chậm dữ liệu?
2. **Phần nào bị ảnh hưởng?** Model, ngày dữ liệu, khóa, sản phẩm và người dùng nào?
3. **Sai từ đâu?** Biến đổi nào tạo ra sai lệch, hay nguồn đã vi phạm hợp đồng?
4. **Vì sao lọt qua?** Kiểm tra, lịch chạy hoặc bước công bố nào chưa phát hiện/chặn được?
5. **Khôi phục và ngăn tái diễn thế nào?** Sửa logic, sửa dữ liệu, chạy bù và xác minh đầu ra nào?

Ví dụ “test unique thất bại ở staging” mới là một triệu chứng có vị trí. Nó chưa chứng minh hệ thống nguồn gửi dữ liệu sai. Nguồn có thể lưu nhiều phiên bản hợp lệ của một đơn hàng, còn staging được cam kết có một hàng cho mỗi đơn hiện tại nhưng chưa chọn phiên bản mới nhất.

Ngược lại, thêm `row_number()` để giữ một hàng có thể che giấu một xung đột nguồn mà không giải quyết được. Phải hiểu grain nguồn và quy tắc chọn trước khi quyết định loại hàng nào.

## 2. Phân loại triệu chứng để chọn hướng kiểm tra

| Nhóm triệu chứng | Ví dụ | Bằng chứng đầu tiên |
|---|---|---|
| Cấu hình/parse/compile | Không tìm thấy ref, Jinja sai, macro thiếu | Log, file và dòng lỗi, dependency của dự án |
| Kết nối/quyền/hạ tầng | Timeout, permission denied | Target, tài khoản, SQLSTATE/query id nếu có |
| Thực thi SQL | Cast thất bại, cột không tồn tại | SQL biên dịch và SQL thực thi, schema nguồn |
| Data test | Unique, not_null hoặc assertion fail | Node test, SQL test và tập hàng vi phạm |
| Sai nghiệp vụ | Tổng tăng bất thường dù SQL thành công | Đối soát có cửa sổ, khóa và định nghĩa rõ |
| Thiếu/chậm dữ liệu | Nguồn chưa đủ batch hoặc mart quá hạn | Watermark, lịch nguồn, freshness và khoảng trống |
| Trạng thái còn sót | Bảng cũ sau node skip, ref đọc sai schema | Kết quả từng node, relation thực tế và thời điểm |

Exit code giúp tự động hóa nhận biết invocation có thành công hay không; nó không thay thế thông tin của từng node hoặc kiểm tra nghiệp vụ. Tài liệu dbt mô tả các mã hoàn thành và lỗi của invocation. [Exit codes](https://docs.getdbt.com/reference/exit-codes).

Hai bẫy phổ biến:

- Một model `skipped` có thể vẫn có bảng từ lần chạy cũ. Bảng tồn tại không có nghĩa lần này đã được cập nhật.
- `dbt run` chỉ chạy model; nó không tự chạy các data test. Một lượt run thành công không chứng minh những test đã khai báo đã được thực thi. [Lệnh run](https://docs.getdbt.com/reference/commands/run).

## 3. Chuỗi điều tra từ đầu ra về nguồn

```mermaid
flowchart TD
    A[Xác nhận triệu chứng và phạm vi] --> B[Giữ mã, artifact và bối cảnh của lần lỗi]
    B --> C[Xác định node cùng relation thực tế]
    C --> D[Đọc SQL và quy tắc của model]
    D --> E[Đo grain, khóa và chỉ tiêu ở từng tầng]
    E --> F[Kiểm tra khóa đại diện tại nguồn]
    F --> G[Đối chiếu hợp đồng nguồn và lịch nạp]
    G --> H[Kiểm chứng giả thuyết và nguyên nhân]
    H --> I[Sửa, chạy bù, kiểm tra hồi quy]
    I --> J[Xác nhận sản phẩm phục hồi và ghi bài học]
```

Đây là một vòng thu hẹp giả thuyết. Nếu có bằng chứng sai schema hoặc chưa nạp đủ batch, xử lý hướng đó trước khi sửa công thức. Nếu nguồn đúng và sai lệch bắt đầu sau một phép join, tập trung vào grain và điều kiện join.

Mỗi truy vấn nên có mục đích: đo số hàng, tìm khóa lỗi, xác nhận phiên bản, kiểm tra null hoặc đối soát chênh lệch. Tránh quét toàn bộ nguồn rồi chờ một bất thường tự xuất hiện.

## 4. Giữ bối cảnh trước khi chạy lại

Lần chạy lại có thể ghi đè artifact, cập nhật bảng và khiến triệu chứng không còn tái hiện. Trước một hành động làm thay đổi trạng thái, giữ tối thiểu:

| Nhóm | Thông tin cần giữ |
|---|---|
| Nhận diện | Mã sự cố, thời điểm, múi giờ, sản phẩm và ngày dữ liệu |
| Mã | Revision, file model/test, package lock và phiên bản runtime |
| Thực thi | Lệnh, selector, target, biến không nhạy cảm, invocation_id |
| Artifact | Manifest, run results, log và SQL liên quan của đúng invocation |
| Dữ liệu | Relation, watermark/batch, mẫu khóa lỗi và kết quả truy vấn |
| Tác động | Consumer bị ảnh hưởng, lần phục vụ đúng gần nhất, trạng thái công bố |

Không chỉ giữ tên model. Cùng tên logic có thể được áp dụng vào nhiều database/schema, phiên bản model hoặc nhánh mã. Nếu dùng defer, một SQL có thể kết hợp relation của nhiều môi trường; phải ghi nơi từng ref đã được giải quyết.

Log dbt được xuất ra terminal và tệp log, có thể cấu hình vị trí. Log chi tiết hữu ích để gắn lỗi với sự kiện và ngữ cảnh thực thi. [Events and logs](https://docs.getdbt.com/reference/events-logging).

Với dữ liệu vận hành có thông tin nhạy cảm, giữ mẫu tối thiểu gồm khóa kỹ thuật và các cột liên quan, trong nơi lưu trữ được phép. Không đưa toàn bộ hàng nguồn hoặc bí mật kết nối vào báo cáo điều tra.

## 5. Dùng artifact đúng vai trò

| Bằng chứng | Giúp trả lời | Không đủ để khẳng định |
|---|---|---|
| `manifest.json` | Node, cấu hình, đường dẫn và phụ thuộc | Mọi node trong đó đã chạy thành công |
| `run_results.json` | Kết quả của invocation và unique_id của node | Dữ liệu nghiệp vụ đã đúng nếu thiếu assertion |
| Log | Trình tự sự kiện, thông báo, SQL và ngữ cảnh tùy runtime | Mỗi sự kiện thuộc cùng lần chạy nếu log nối nhiều invocation |
| SQL compiled | Jinja/ref/source giải quyết thành SQL nào | SQL đó đã tạo bảng thành công |
| SQL materialization/run | Câu lệnh được dùng để xây relation | Consumer đã làm mới hoặc đọc relation mới |
| Truy vấn dữ liệu | Trạng thái quan sát tại thời điểm truy vấn | Trạng thái chính xác ở lần lỗi nếu dữ liệu đã đổi |

Manifest có thể chứa cả tài nguyên không được chọn trong lượt chạy; các bản đồ `parent_map`, `child_map` mô tả phụ thuộc trực tiếp. [Manifest artifact](https://docs.getdbt.com/reference/artifacts/manifest-json).

Run results gắn trạng thái, thời gian và thông báo với unique_id. Dùng unique_id để nối ngược đến node trong manifest, đồng thời giữ đúng cặp artifact của invocation. [Run results artifact](https://docs.getdbt.com/reference/artifacts/run-results-json).

Không bắt đầu sửa dữ liệu chỉ dựa vào tên test được in trên terminal. Hãy tìm test node, các cha mà test đọc và SQL thực tế của test đó.

## 6. Chuẩn bị lab và hợp đồng nguồn

Lab là một tình huống học tập tự tạo. Các lệnh và kết quả là hướng dẫn cùng kỳ vọng; bài không khẳng định đã chạy chúng trong một môi trường cụ thể.

Môi trường tham chiếu:

- dbt Core `1.10.13`, `dbt-postgres 1.9.1`, PostgreSQL `16`.
- Môi trường dbt đã được cài và khóa phụ thuộc tương thích; kiểm tra bằng `dbt --version`.
- Một database thử nghiệm, hai schema mới được cấp riêng: `raw_incident` và `dbt_incident`.
- Tài khoản lab được tạo bảng nguồn mẫu ở `raw_incident`, đọc bảng đó và tạo model trong `dbt_incident`.
- Không có job khác sửa dữ liệu trong lúc thực hành.
- Các lệnh PowerShell chạy từ gốc dự án; SQL chạy bằng client kết nối đúng database lab.

Không chạy phần tạo lỗi này trên dữ liệu sản xuất.

Hợp đồng của bảng nguồn `raw_incident.order_events`:

- Grain: **một hàng cho mỗi event_id**.
- Mỗi sự kiện là một ảnh đầy đủ của đơn hàng ở một `source_version`, không phải một khoản tiền cần cộng thêm.
- `source_version` tăng theo phiên bản nghiệp vụ của từng order_id.
- Có thể có nhiều sự kiện cho cùng order_id.
- Trong fixture không có xóa, không có hai payload xung đột cho cùng order/version và không có event_id lặp.
- Model staging cần tạo **một hàng cho mỗi đơn hàng hiện tại**, dùng phiên bản lớn nhất.
- Sau khi chọn trạng thái hiện tại mới lọc những đơn có status paid.
- Chỉ tiêu cần kiểm tra là tổng giá trị hiện tại của đơn paid, không phải tổng mọi sự kiện thanh toán trong lịch sử.

Nguồn và staging có grain khác nhau một cách có chủ đích. Đây là điều kiện cốt lõi để giải thích ca lỗi.

Cấu trúc dự án:

```text
incident_lab/
├── dbt_project.yml
├── profiles.yml
├── models/
│   ├── sources.yml
│   ├── schema.yml
│   ├── stg_orders_current.sql
│   ├── int_paid_orders.sql
│   └── mart_revenue_daily.sql
└── tests/
    └── mart_revenue_fixture.sql
```

`dbt_project.yml`:

```yaml
name: incident_lab
version: '1.0.0'
config-version: 2
profile: incident_lab
model-paths: ["models"]
test-paths: ["tests"]
models:
  incident_lab:
    +materialized: table
```

`profiles.yml` tại gốc lab:

```yaml
incident_lab:
  target: lab
  outputs:
    lab:
      type: postgres
      host: "{{ env_var('INCIDENT_PGHOST') }}"
      port: 5432
      user: "{{ env_var('INCIDENT_PGUSER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_INCIDENT_PGPASSWORD') }}"
      dbname: "{{ env_var('INCIDENT_PGDATABASE') }}"
      schema: dbt_incident
      threads: 2
```

Đặt các biến môi trường theo PostgreSQL lab. Không ghi mật khẩu vào mã nguồn. Giữ macro sinh schema/alias mặc định trong bài này để các truy vấn dùng đúng relation minh họa.

## 7. Tạo nguồn mẫu và dự đoán sai lệch

Chạy SQL dưới đây đúng một lần trong database lab với schema `raw_incident` mới được cấp. Không thêm `DROP` hoặc `TRUNCATE` để chạy lại trên một schema không rõ trạng thái; nếu bảng đã tồn tại, kiểm tra quyền sở hữu và dữ liệu trước.

```sql
create table raw_incident.order_events (
    event_id bigint not null,
    order_id integer not null,
    order_date date not null,
    status text not null,
    amount numeric(12, 2) not null,
    source_version integer not null,
    source_updated_at timestamptz not null,
    ingested_at timestamptz not null
);

insert into raw_incident.order_events (
    event_id, order_id, order_date, status, amount,
    source_version, source_updated_at, ingested_at
)
values
    (9001, 801, date '2026-12-01', 'paid',    120.00, 1,
     timestamptz '2026-12-01 08:00:00+00',
     timestamptz '2026-12-01 08:01:00+00'),
    (9002, 802, date '2026-12-01', 'paid',     80.00, 1,
     timestamptz '2026-12-01 08:10:00+00',
     timestamptz '2026-12-01 08:11:00+00'),
    (9003, 802, date '2026-12-01', 'paid',     70.00, 2,
     timestamptz '2026-12-01 08:20:00+00',
     timestamptz '2026-12-01 08:21:00+00'),
    (9004, 803, date '2026-12-01', 'pending',  50.00, 1,
     timestamptz '2026-12-01 08:30:00+00',
     timestamptz '2026-12-01 08:31:00+00');
```

Bảng nguồn:

| event_id | order_id | status | amount | source_version |
|---:|---:|---|---:|---:|
| 9001 | 801 | paid | 120.00 | 1 |
| 9002 | 802 | paid | 80.00 | 1 |
| 9003 | 802 | paid | 70.00 | 2 |
| 9004 | 803 | pending | 50.00 | 1 |

Đơn 802 có bản mới thay số tiền từ 80.00 thành 70.00. Theo hợp đồng, bản mới **thay trạng thái hiện tại** của đơn, không được cộng cả hai số tiền.

Kỳ vọng độc lập:

```text
Nguồn: 4 sự kiện, 3 order_id.
Đơn hiện tại: 801 = paid 120; 802 = paid 70; 803 = pending 50.
Đơn paid hiện tại: 2.
Tổng đúng: 120 + 70 = 190.00.
Nếu cộng mọi sự kiện paid: 120 + 80 + 70 = 270.00.
Phần cộng thừa: 80.00, từ phiên bản cũ của đơn 802.
```

Đây là đáp án dự kiến từ dữ kiện và hợp đồng. Không lấy tổng mà mart đang trả về làm chuẩn để tự kiểm tra chính mart đó.

## 8. Khai báo nguồn, model có lỗi và test

Nội dung `models/sources.yml`:

```yaml
version: 2

sources:
  - name: commerce_events
    schema: raw_incident
    tables:
      - name: order_events
        description: >
          Một hàng mỗi sự kiện; mỗi sự kiện là ảnh đầy đủ của một
          phiên bản đơn hàng. source_version tăng theo từng order_id.
        columns:
          - name: event_id
            data_tests:
              - not_null
              - unique
          - name: order_id
            data_tests:
              - not_null
          - name: source_version
            data_tests:
              - not_null
```

Khai báo source cho phép model dùng `source()`, tạo lineage đến bảng nạp từ bên ngoài và gắn test với giả định nguồn. Nó không tạo hoặc nạp bảng nguồn thay cho hệ thống thu thập. [Nguồn trong dbt](https://docs.getdbt.com/docs/build/sources).

Tạo **bản có lỗi** của `models/stg_orders_current.sql`:

```sql
select
    event_id as source_event_id,
    order_id,
    order_date,
    status,
    amount,
    source_version,
    source_updated_at,
    ingested_at
from {{ source('commerce_events', 'order_events') }}
```

Tên model nói “current” nhưng SQL chưa chuyển grain từ sự kiện sang đơn hiện tại. Giữ bản có lỗi này để thực hành điều tra.

Nội dung `models/int_paid_orders.sql`:

```sql
select
    order_id,
    order_date,
    amount
from {{ ref('stg_orders_current') }}
where status = 'paid'
```

Nội dung `models/mart_revenue_daily.sql`:

```sql
select
    order_date,
    count(*)::integer as paid_order_count,
    sum(amount)::numeric(12, 2) as total_amount
from {{ ref('int_paid_orders') }}
group by order_date
```

Nội dung `models/schema.yml`:

```yaml
version: 2

models:
  - name: stg_orders_current
    description: Một hàng cho mỗi đơn hiện tại.
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique

  - name: int_paid_orders
    description: Một hàng cho mỗi đơn hiện tại có trạng thái paid.
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique

  - name: mart_revenue_daily
    columns:
      - name: order_date
        data_tests:
          - not_null
          - unique
```

Nội dung `tests/mart_revenue_fixture.sql`:

```sql
with observed as (
    select
        count(*) as row_count,
        min(order_date) as first_day,
        min(paid_order_count) as paid_order_count,
        min(total_amount) as total_amount
    from {{ ref('mart_revenue_daily') }}
)
select *
from observed
where row_count <> 1
   or first_day is distinct from date '2026-12-01'
   or paid_order_count is distinct from 2
   or total_amount is distinct from 190.00::numeric
```

Test fixture chỉ phù hợp bộ dữ liệu cố định của lab. Trong hệ thống có dữ liệu liên tục, cần assertion nghiệp vụ theo cửa sổ, khóa hoặc nguồn đối soát, không cố định tổng tiền của fixture.

## 9. Tái hiện có kiểm soát và giữ lần lỗi

Lab cố ý tách `run` và `test` để tạo được cả mart sai, rồi quan sát lỗi lan qua các tầng. Chỉ làm trong schema thử nghiệm đã tách riêng. Quy trình vận hành có thể dùng `dbt build` và bước công bố sau các cổng chất lượng để tránh phục vụ dữ liệu đã biết là sai.

```powershell
dbt --version

dbt debug --profiles-dir . --target lab
if ($LASTEXITCODE -ne 0) { throw 'Kết nối lab không hợp lệ' }

dbt run --profiles-dir . --target lab --target-path target/incident_001_run --log-path logs/incident_001_run
if ($LASTEXITCODE -ne 0) { throw 'Lỗi kỹ thuật khi dựng model; điều tra trước khi tiếp tục ca logic' }

dbt test --profiles-dir . --target lab --indirect-selection eager --target-path target/incident_001_test --log-path logs/incident_001_test
$incidentTestExit = $LASTEXITCODE
"Exit code của lượt test có chủ đích: $incidentTestExit"
```

Trong ca dữ liệu đúng như đã cho, kỳ vọng run model thành công nhưng lượt test trả mã khác 0. Cần mở artifact để xác nhận đó là test fail vì dữ liệu, không phải error do kết nối hoặc thiếu relation.

Những test dự kiến thất bại:

- Unique order_id của `stg_orders_current`.
- Unique order_id của `int_paid_orders`.
- Singular test `mart_revenue_fixture`.

Những kiểm tra như event_id nguồn unique và order_date của mart unique vẫn có thể đạt. Mart có đúng một hàng trong ngày vẫn có thể cộng thừa tiền.

`dbt test` kiểm tra các tài nguyên đã tồn tại; nó không tự build lại model trước mỗi test. Vì vậy luôn xác nhận relation mà test đang đọc được tạo bởi phiên bản mã và dữ liệu nào. [Lệnh test](https://docs.getdbt.com/reference/commands/test).

Sau lần lỗi, không sửa SQL ngay. Ghi lại trạng thái mart:

```sql
select order_date, paid_order_count, total_amount
from dbt_incident.mart_revenue_daily;
```

Kỳ vọng `2026-12-01 | 3 | 270.00`. Triệu chứng được phát biểu rõ: “Với bộ dữ liệu 4 sự kiện đã cho, mart báo 3 đơn paid và 270.00 thay vì 2 đơn hiện tại và 190.00.”

Nếu giá trị khác, chưa được dùng tiếp các kết luận số học của ca. Kiểm tra bảng nguồn có bị nạp nhiều lần, profile, schema, revision và các tác vụ khác.

## 10. Xác định node lỗi, lineage và relation thực tế

Đọc kết quả của lượt test:

```powershell
$testResults = Get-Content -LiteralPath 'target/incident_001_test/run_results.json' -Raw | ConvertFrom-Json

$testResults.metadata.invocation_id
$testResults.results |
    Select-Object unique_id, status, failures, message
```

Lấy các trạng thái cần xem, đồng thời giữ toàn bộ kết quả gốc:

```powershell
$testResults.results |
    Where-Object { $_.status -in @('fail', 'error', 'warn', 'skipped') } |
    Select-Object unique_id, status, failures, message
```

`fail` của test và `error` khi thực thi test cần xử lý khác nhau. Lỗi quyền khiến test không chạy không chứng minh dữ liệu vi phạm assertion.

Dùng manifest tương ứng để xem cha của test và model:

```powershell
$manifest = Get-Content -LiteralPath 'target/incident_001_test/manifest.json' -Raw | ConvertFrom-Json

$manifest.nodes.'model.incident_lab.mart_revenue_daily'.depends_on.nodes
$manifest.nodes.'model.incident_lab.int_paid_orders'.depends_on.nodes
$manifest.nodes.'model.incident_lab.stg_orders_current'.depends_on.nodes

$failedTests = @($testResults.results | Where-Object { $_.status -eq 'fail' })
foreach ($result in $failedTests) {
    $property = $manifest.nodes.PSObject.Properties[$result.unique_id]
    if ($null -ne $property) {
        $node = $property.Value
        [pscustomobject]@{
            unique_id = $result.unique_id
            file = $node.original_file_path
            parents = ($node.depends_on.nodes -join ', ')
        }
    }
}
```

Đồ thị mong đợi:

```mermaid
flowchart LR
    S[source: commerce_events.order_events] --> G[stg_orders_current]
    G --> I[int_paid_orders]
    I --> M[mart_revenue_daily]
    G -.-> TG[unique order_id]
    I -.-> TI[unique order_id]
    M -.-> TM[mart_revenue_fixture]
```

Liệt kê tổ tiên của mart:

```powershell
dbt ls --profiles-dir . --target lab --select '+mart_revenue_daily' --resource-type model --output name --target-path target/incident_001_list
if ($LASTEXITCODE -ne 0) { throw 'Không liệt kê được lineage model' }

dbt ls --profiles-dir . --target lab --select '+mart_revenue_daily' --resource-type source --output name --target-path target/incident_001_list_sources
if ($LASTEXITCODE -ne 0) { throw 'Không liệt kê được source của mart' }
```

Dấu cộng phía trước mở rộng lên các tổ tiên; phía sau mở rộng xuống hậu duệ. Xem trước danh sách giúp tránh chạy nhầm phạm vi khi sửa và chạy bù. [Toán tử đồ thị](https://docs.getdbt.com/reference/node-selection/graph-operators).

Đọc SQL đã được biên dịch trong lần run ban đầu:

```powershell
Get-Content -LiteralPath 'target/incident_001_run/compiled/incident_lab/models/stg_orders_current.sql'
Get-Content -LiteralPath 'target/incident_001_run/compiled/incident_lab/models/int_paid_orders.sql'
Get-Content -LiteralPath 'target/incident_001_run/compiled/incident_lab/models/mart_revenue_daily.sql'
```

Xác nhận source là `raw_incident.order_events` và model nằm ở `dbt_incident`. Không chỉ đọc file Jinja rồi giả định tên relation sau macro/ref/source.

## 11. Đo grain và khoanh khóa sai lệch

Bắt đầu bằng các đại lượng có thể giải thích được, trong cùng bộ dữ liệu đang đứng yên của lab:

```sql
select 'raw_events' as layer,
       count(*) as row_count,
       count(distinct order_id) as distinct_orders
from raw_incident.order_events
union all
select 'staging',
       count(*),
       count(distinct order_id)
from dbt_incident.stg_orders_current
union all
select 'paid',
       count(*),
       count(distinct order_id)
from dbt_incident.int_paid_orders;
```

Kỳ vọng ở bản lỗi:

| layer | row_count | distinct_orders | Diễn giải |
|---|---:|---:|---|
| raw_events | 4 | 3 | Hợp lệ vì grain nguồn là sự kiện |
| staging | 4 | 3 | Vi phạm grain một hàng mỗi đơn hiện tại |
| paid | 3 | 2 | Đơn 802 xuất hiện hai lần trong tập cộng tiền |

So sánh số hàng với số khóa phân biệt không phải một phép kiểm tra grain hoàn chỉnh trong mọi trường hợp. Ví dụ khóa null cần kiểm tra riêng; grain nhiều cột cần nhóm theo đủ các cột. Ở fixture này, order_id không null nên phép đo phù hợp.

Tìm khóa vi phạm ở staging:

```sql
select order_id, count(*) as rows_per_order
from dbt_incident.stg_orders_current
group by order_id
having count(*) > 1
order by order_id;
```

Kỳ vọng: order_id 802, rows_per_order = 2.

Kiểm tra đóng góp vào tổng tại tầng paid:

```sql
select
    order_id,
    count(*) as contributing_rows,
    sum(amount) as contribution
from dbt_incident.int_paid_orders
group by order_id
order by order_id;
```

Kỳ vọng:

| order_id | contributing_rows | contribution |
|---:|---:|---:|
| 801 | 1 | 120.00 |
| 802 | 2 | 150.00 |

Đơn 802 đúng ra chỉ đóng góp 70.00 nhưng hiện đóng góp 150.00. Đây là mẫu nhỏ để lần ngược nguồn, thay vì chỉ nói tổng toàn bảng tăng.

Với dữ liệu lớn, trước tiên giới hạn ngày/batch/key theo phạm vi sự cố và khả năng phân vùng của nền tảng. Chỉ dùng `LIMIT` có thể giảm số hàng hiển thị mà không giảm chi phí quét. Chọn điều kiện lọc phù hợp và lưu cả mẫu số để biết phạm vi quan sát.

## 12. Lần ngược đến nguồn và kiểm tra hợp đồng

Truy vấn toàn bộ lịch sử của khóa đại diện:

```sql
select
    event_id,
    order_id,
    order_date,
    status,
    amount,
    source_version,
    source_updated_at,
    ingested_at
from raw_incident.order_events
where order_id = 802
order by source_version, event_id;
```

Kỳ vọng hai hàng 9002 và 9003, version 1 và 2. Chúng khác amount và là hai ảnh trạng thái hợp lệ theo hợp đồng nguồn.

Kiểm tra event_id lặp:

```sql
select event_id, count(*) as rows_per_event
from raw_incident.order_events
group by event_id
having count(*) > 1;
```

Kỳ vọng không hàng. Nếu có event_id lặp, cần phân tích tính chất phát lại hoặc ghi trùng; đó là giả thuyết bổ sung, không được tự áp dụng kết luận của fixture.

Kiểm tra các order/version có nhiều hàng:

```sql
select order_id, source_version, count(*) as rows_per_version
from raw_incident.order_events
group by order_id, source_version
having count(*) > 1;
```

Kỳ vọng không hàng trong lab. Với nguồn thật, nhiều hàng ở cùng version có thể là bản phát lại giống hệt hoặc payload xung đột. Cần so sánh các trường nghiệp vụ, định danh sự kiện và quy tắc producer trước khi chọn một hàng. Một khóa kỹ thuật lớn hơn không tự chứng minh trạng thái nghiệp vụ đúng hơn.

Đặt cạnh nhau grain và phép biến đổi:

| Điểm quan sát | Hợp đồng | Bản lỗi đang làm |
|---|---|---|
| Nguồn | Một hàng mỗi event_id | Có 4 sự kiện hợp lệ |
| Staging current | Một hàng mỗi order_id, version lớn nhất | Sao chép cả 4 sự kiện |
| Paid | Lọc trạng thái hiện tại paid | Lọc cả phiên bản cũ và mới |
| Mart | Cộng mỗi đơn hiện tại một lần | Cộng ba hàng paid, gồm hai bản đơn 802 |

**Điểm đầu tiên vi phạm hợp đồng là staging**, không phải phép `sum()` tại mart. Mart đã cộng đúng tập hàng mà nó nhận, nhưng tập đó sai grain.

Phát biểu nguyên nhân có thể kiểm chứng:

> Model stg_orders_current chưa chuyển dữ liệu ảnh phiên bản thành trạng thái hiện tại. Nó giữ cả version 1 và 2 của đơn 802, làm int_paid_orders giữ hai hàng cùng khóa và mart cộng thừa 80.00.

Giới hạn của kết luận: nguyên nhân này giải thích fixture và các khóa đã được kiểm tra. Trước khi áp dụng cho toàn bộ dữ liệu sản xuất, cần đo phạm vi tất cả khóa vi phạm, kiểm tra giả định version, xóa dữ liệu, dữ liệu trễ và các kỳ bị ảnh hưởng.

## 13. Lập giả thuyết và bác bỏ bằng phép kiểm tra nhỏ

Một bảng giả thuyết giúp tránh sửa theo cảm giác:

| Giả thuyết | Dấu hiệu dự đoán | Phép kiểm tra | Kết quả kỳ vọng trong lab |
|---|---|---|---|
| Mart cộng sai công thức | Paid đúng nhưng tổng mart lệch | Cộng lại paid theo cùng ngày | Tổng paid cũng 270; chưa phải lỗi phép sum |
| Join gây nhân hàng | Số hàng tăng sau một join | Đọc compiled SQL và grain trước/sau join | Chuỗi model không có join |
| Nguồn ghi trùng event_id | Cùng event xuất hiện nhiều lần | Nhóm theo event_id | Không event_id lặp |
| Nguồn có nhiều phiên bản đơn hợp lệ | Một order có version tăng và giá trị mới | Lịch sử order 802, đối chiếu hợp đồng | Có version 1 = 80 và version 2 = 70 |
| Staging chưa chọn hiện tại | Staging vẫn chứa cả hai version | Xem SQL và hàng staging | Đúng với bản lỗi |
| Đọc nhầm môi trường | Compiled relation khác nơi kiểm tra | SQL, target và tên relation | Phải khớp raw_incident/dbt_incident |
| Dữ liệu chưa nạp đủ | Thiếu batch hoặc version kỳ vọng | Watermark và đối soát nguồn | Không phải nguyên nhân trong fixture đứng yên |

“Không có join” bác bỏ giả thuyết join trong ca này, không chứng minh mọi dự án bị tăng tổng đều do dedup.

Phép kiểm tra độc lập cho trạng thái hiện tại, sau khi đã xác nhận mỗi order/version có một hàng trong fixture:

```sql
with latest_version as (
    select order_id, max(source_version) as source_version
    from raw_incident.order_events
    group by order_id
),
current_orders as (
    select e.*
    from raw_incident.order_events e
    join latest_version v
      on e.order_id = v.order_id
     and e.source_version = v.source_version
)
select
    count(*) as paid_order_count,
    sum(amount)::numeric(12, 2) as total_amount
from current_orders
where status = 'paid';
```

Kỳ vọng: 2 và 190.00. Truy vấn này diễn đạt quy tắc đã cho theo cách khác với bản sửa dùng window function bên dưới, giúp giảm nguy cơ dùng cùng một lỗi cho cả model và phép kiểm tra.

Nếu source_version không mang thứ tự nghiệp vụ như đã giả định, không được dùng `max()` theo thói quen. Phải tìm quy tắc đúng: số thứ tự CDC, thời điểm hiệu lực, cờ bản hiện tại hoặc cơ chế giải quyết xung đột do nguồn cung cấp.

## 14. Sửa tại nơi đổi grain và kiểm tra phản ví dụ

Sau khi giữ bằng chứng bản lỗi, thay `models/stg_orders_current.sql` bằng:

```sql
with ranked as (
    select
        event_id,
        order_id,
        order_date,
        status,
        amount,
        source_version,
        source_updated_at,
        ingested_at,
        row_number() over (
            partition by order_id
            order by
                source_version desc,
                source_updated_at desc,
                ingested_at desc,
                event_id desc
        ) as row_num
    from {{ source('commerce_events', 'order_events') }}
)
select
    event_id as source_event_id,
    order_id,
    order_date,
    status,
    amount,
    source_version,
    source_updated_at,
    ingested_at
from ranked
where row_num = 1
```

Version nghiệp vụ là tiêu chí chính. Những trường đứng sau tạo thứ tự xác định khi cần, nhưng **không thay thế chính sách xử lý payload xung đột**. Trong lab đã kiểm tra không có hai hàng cùng order/version. Nguồn thật phải có quy tắc phát lại, xung đột và xóa được xử lý rõ.

Không đặt `where status = 'paid'` bên trong tập nguồn trước khi chọn phiên bản mới nhất. Nếu một đơn từng paid sau đó bị cancelled, lọc paid trước sẽ giữ nhầm bản cũ và vẫn cộng doanh thu.

Phản ví dụ để tự kiểm tra tư duy, chưa cần sửa fixture chính:

```text
Đơn 802:
version 1: paid, amount 80
version 2: paid, amount 70
version 3: cancelled, amount 70
```

Theo chỉ tiêu của bài, trạng thái hiện tại của đơn 802 là cancelled nên không đóng góp. Paid hiện tại chỉ còn đơn 801, tổng 120.00. Một thuật toán lọc paid rồi chọn version lớn nhất sẽ vẫn giữ version 2 và cho tổng 190.00, sai yêu cầu.

Tương tự, nếu version 1 đến muộn hơn version 2, chỉ chọn theo `ingested_at` lớn nhất có thể quay trạng thái về bản cũ. Thời gian nạp và thứ tự nghiệp vụ trả lời hai câu hỏi khác nhau.

Đừng sửa mart bằng `sum(distinct amount)`. Hai đơn khác nhau cùng amount là hợp lệ; distinct theo giá trị tiền sẽ làm mất doanh thu. `count(distinct order_id)` có thể sửa số đếm hiển thị nhưng vẫn để tổng tiền sai. `select distinct` toàn hàng cũng không gộp được hai phiên bản có amount khác nhau.

## 15. Xác minh bản sửa và phục hồi đúng phạm vi

Xem trước phạm vi từ staging xuống các hậu duệ:

```powershell
dbt ls --profiles-dir . --target lab --select 'stg_orders_current+' --resource-type model --output name --target-path target/incident_001_fix_list
if ($LASTEXITCODE -ne 0) { throw 'Không xác định được model cần phục hồi' }

dbt ls --profiles-dir . --target lab --select 'stg_orders_current+' --resource-type test --indirect-selection eager --output name --target-path target/incident_001_fix_tests
if ($LASTEXITCODE -ne 0) { throw 'Không xác định được test cần kiểm tra lại' }
```

Với đúng dự án lab, phạm vi model gồm staging, paid và mart. Test chọn theo các model đó dự kiến có 7 data test: 2 của staging, 2 của paid, 2 của mart và 1 singular test.

Kiểm tra riêng hợp đồng nguồn:

```powershell
dbt test --profiles-dir . --target lab --select 'source:commerce_events.order_events' --target-path target/incident_001_source_check --log-path logs/incident_001_source_check
if ($LASTEXITCODE -ne 0) { throw 'Nguồn chưa đạt các kiểm tra đã khai báo' }
```

Nguồn trong lab có 4 test đã khai báo. Những test này kiểm tra một số điều kiện; chúng chưa bao phủ mọi giả định về version hoặc payload. Kết quả source test xanh không chứng minh staging đã diễn giải nguồn đúng.

Biên dịch bản sửa vào thư mục mới, giữ artifact bản lỗi:

```powershell
dbt compile --profiles-dir . --target lab --select 'stg_orders_current+' --target-path target/incident_001_fix_compile --log-path logs/incident_001_fix_compile
if ($LASTEXITCODE -ne 0) { throw 'Compile bản sửa thất bại' }

Get-Content -LiteralPath 'target/incident_001_fix_compile/compiled/incident_lab/models/stg_orders_current.sql'
```

`dbt compile` giúp xem SQL sau khi giải quyết Jinja, macro và tham chiếu; nó có thể truy cập warehouse cho metadata hoặc truy vấn introspection. Không coi compile là một bước hoàn toàn không có kết nối và không dùng compile thành công làm bằng chứng model đã được xây. [Lệnh compile](https://docs.getdbt.com/reference/commands/compile).

Build phần đã xác định:

```powershell
dbt build --profiles-dir . --target lab --select 'stg_orders_current+' --indirect-selection eager --target-path target/incident_001_fixed_build --log-path logs/incident_001_fixed_build
if ($LASTEXITCODE -ne 0) { throw 'Phục hồi chưa đạt; tiếp tục đọc kết quả từng node' }
```

`dbt build` chạy tài nguyên và test theo thứ tự DAG trong phạm vi chọn. Test lỗi ở thượng nguồn có thể khiến tài nguyên phụ thuộc bị skip; đây là lý do phải xem kết quả của toàn bộ tập cần phục hồi. [Lệnh build](https://docs.getdbt.com/reference/commands/build).

Đối soát trạng thái sau sửa:

```sql
select
    source_event_id, order_id, status, amount, source_version
from dbt_incident.stg_orders_current
order by order_id;

select order_id, amount
from dbt_incident.int_paid_orders
order by order_id;

select order_date, paid_order_count, total_amount
from dbt_incident.mart_revenue_daily;
```

Kỳ vọng staging:

| source_event_id | order_id | status | amount | source_version |
|---:|---:|---|---:|---:|
| 9001 | 801 | paid | 120.00 | 1 |
| 9003 | 802 | paid | 70.00 | 2 |
| 9004 | 803 | pending | 50.00 | 1 |

Paid có hai hàng: 801 = 120.00, 802 = 70.00. Mart có một hàng ngày 2026-12-01, số đơn 2, tổng 190.00.

Bảng nguồn vẫn phải có 4 sự kiện. Bản sửa không xóa version 1 của đơn 802 khỏi nguồn; lịch sử nguồn có ích cho truy vết. Việc chuyển grain được thực hiện ở tầng chịu trách nhiệm diễn giải trạng thái hiện tại.

Đọc artifact sửa:

```powershell
$fixedResults = Get-Content -LiteralPath 'target/incident_001_fixed_build/run_results.json' -Raw | ConvertFrom-Json
$fixedResults.metadata.invocation_id
$fixedResults.results |
    Select-Object unique_id, status, failures, execution_time, message
```

Kỳ vọng 3 model success và 7 test pass trong điều kiện dự án đúng như đã mô tả. Báo cáo theo danh sách thực tế, không điền con số kỳ vọng nếu artifact khác.

Để kiểm tra tính lặp lại trong lab với nguồn đứng yên, có thể chạy lại cùng lệnh build với một target-path/log-path mới rồi so sánh dữ liệu đầu ra. Đây là kiểm tra bổ sung có mục đích; không cần chạy lặp không giới hạn sau khi đã có đủ bằng chứng.

## 16. Freshness, tính đầy đủ và thứ tự sự kiện

Dữ liệu mới nhất và dữ liệu đầy đủ là hai thuộc tính khác nhau. Một nguồn có thể có một sự kiện vừa được nạp nhưng còn thiếu nhiều partition hoặc batch cũ.

Đọc các mốc thời gian của fixture:

```sql
select
    count(*) as event_count,
    min(ingested_at) as first_ingested_at,
    max(ingested_at) as last_ingested_at,
    max(source_updated_at) as last_source_updated_at,
    timestamptz '2026-12-01 08:40:00+00' - max(ingested_at)
        as age_at_fixed_reference
from raw_incident.order_events;
```

Kỳ vọng event_count = 4, last_ingested_at = 08:31 UTC, last_source_updated_at = 08:30 UTC và tuổi tại mốc cố định = 9 phút.

Mốc 08:40 được dùng để phép tính lab có thể tái lập. Nó không phải thời gian hiện tại. Nếu kiểm tra freshness của các timestamp cố định này nhiều ngày sau, nguồn có thể được báo cũ đúng theo đồng hồ thực; không đổi timestamp để làm kiểm tra chuyển xanh rồi cho rằng đã sửa nguyên nhân cộng thừa.

Freshness trong dbt sử dụng cấu hình thời gian tải và ngưỡng phù hợp phiên bản. Với Core v1.10, kiểm tra nguồn dùng `dbt source freshness` khi nguồn đã được cấu hình; các engine mới có giao diện freshness rộng hơn. Phải dùng tài liệu đúng runtime, không sao chép cờ của một engine khác. [Cấu hình freshness](https://docs.getdbt.com/reference/resource-configs/freshness).

Lab chính chưa khai báo ngưỡng freshness vì tập dữ liệu có ngày cố định. Một hệ thống thật cần bổ sung kiểm tra theo SLA, đồng thời kiểm tra:

| Thuộc tính | Câu hỏi | Bằng chứng |
|---|---|---|
| Độ mới | Hàng mới nhất đã cũ bao lâu? | loaded timestamp và thời điểm kiểm tra |
| Tính đầy đủ | Đã đủ batch/partition kỳ vọng chưa? | Manifest nạp, số lượng hoặc watermark từ producer |
| Thứ tự nghiệp vụ | Phiên bản hiện tại là phiên bản nào? | source_version hoặc thứ tự CDC đáng tin cậy |
| Độ trễ | Sự kiện được nạp chậm bao lâu? | source_updated_at và ingested_at có cùng chuẩn thời gian |
| Tính liên tục | Có khoảng trống hoặc lệch số thứ tự không? | Kiểm tra theo khóa, phân vùng hoặc sequence được cam kết |

Chỉ sử dụng `max(ingested_at)` không phát hiện đầy đủ mất dữ liệu. Chỉ so sánh `source_updated_at` cũng có thể sai nếu đồng hồ producer lệch hoặc thời gian nghiệp vụ không phải thời gian phát sinh thay đổi.

Trong pipeline thực, nếu dữ liệu thay đổi trong lúc điều tra, dùng snapshot, time travel hoặc ràng buộc batch/watermark theo khả năng nền tảng. Khi chưa cố định được đầu vào, ghi rõ mỗi truy vấn quan sát trạng thái ở thời điểm nào; không cộng ghép những kết quả khác thời điểm thành một bằng chứng nhất quán.

## 17. Điều chỉnh quy trình cho các loại lỗi khác

Quy trình lần ngược nguồn vẫn có ích ngoài ca nhiều phiên bản, nhưng phép kiểm tra phải phù hợp triệu chứng.

### Lỗi cast hoặc dữ liệu không đúng định dạng

Ở một nguồn khác có cột tiền dạng chuỗi, một hàng không hợp lệ có thể khiến cast thất bại. Cần xác định:

- SQL và cột cast thực tế.
- Khóa/batch chứa giá trị không hợp lệ.
- Quy ước thập phân, dấu phân cách và giá trị rỗng đã cam kết.
- Dữ liệu bắt đầu đổi từ lúc nào.
- Consumer nên từ chối, cách ly hay chấp nhận một giá trị thay thế theo hợp đồng nào.

Không tự đổi cast lỗi thành null cho toàn bộ nguồn rồi đóng sự cố. Cách đó có thể khiến pipeline chạy nhưng làm mất giá trị tiền. Nếu cần cách ly, đếm các hàng bị cách ly, giữ khóa truy vết và báo phần dữ liệu chưa được phục vụ.

Ca này độc lập với fixture chính: bảng nguồn của lab đã có amount dạng numeric nên chuỗi sai định dạng không thể được nạp nguyên dạng vào cột đó.

### Join làm tăng số hàng

Khi có phép join, kiểm tra grain và số hàng theo khóa ở **cả hai phía**. Một fact một hàng mỗi order join với dimension nhiều hàng cho mỗi khóa có thể làm nhân giá trị.

Cần kiểm tra điều kiện khóa, khoảng hiệu lực của dimension, null và tính duy nhất tại thời điểm join. Nếu nguồn dimension lưu lịch sử, việc có nhiều hàng theo khóa tự nhiên có thể hợp lệ; model phải chọn hoặc join đúng phiên bản hiệu lực. Không dùng distinct sau join để che hậu quả mà chưa hiểu quan hệ.

### Không có hàng ở đầu ra

Kiểm tra lần lượt đầu vào có hàng trong cửa sổ không, điều kiện thời gian và múi giờ, status filter, inner join loại mất khóa, và các giá trị null. Một `where` trên cột phía phải sau left join có thể vô tình loại các hàng không khớp.

So sánh số hàng còn lại sau từng CTE hoặc điều kiện trong một tập dữ liệu đã giới hạn. Đọc cả SQL biên dịch, vì biến/macro có thể thay phạm vi thời gian so với file nguồn nhìn thấy.

### Lỗi quyền, timeout hoặc tài nguyên

Xác định relation và vai trò thực tế trước khi nghi ngờ dữ liệu. Giữ query id hoặc SQLSTATE nếu adapter/nền tảng cung cấp; nó có thể cần được lấy từ log hoặc lịch sử warehouse, không phải adapter nào cũng ghi đủ trong run_results.

Chạy lại có thể phù hợp một lỗi hạ tầng tạm thời, nhưng chưa đủ cho lỗi quyền hoặc lỗi logic. Nếu truy vấn tiêu tốn bất thường, kiểm tra dữ liệu quét, kế hoạch thực thi, điều kiện partition và concurrency; một số lượng hàng đầu ra nhỏ không bảo đảm truy vấn rẻ.

### Incremental hoặc dữ liệu đến trễ

Xác định hàng sửa có nằm trong cửa sổ được xử lý lại không, unique_key có đúng grain không và chiến lược cập nhật có thay hàng cũ không. `max(timestamp)` từ target có thể bỏ sót một thay đổi cũ đến trễ nếu không có chính sách phù hợp.

Giữ trạng thái trước chạy và một batch thay đổi đại diện để tái lập. Full refresh có thể xóa triệu chứng do trạng thái cũ nhưng không chứng minh nhánh tăng dần đã đúng. Phải kiểm tra cả lần nạp ban đầu lẫn lần cập nhật kế tiếp theo chính sách vận hành.

## 18. Biến phát hiện thành kiểm soát hữu ích

Một bản sửa cần đi cùng kiểm tra gần nơi có thể phát hiện nguyên nhân:

| Phát hiện trong ca | Kiểm soát phù hợp |
|---|---|
| Staging cam kết một hàng mỗi đơn | Unique và not_null cho khóa tại staging |
| Raw giữ nhiều phiên bản | Kiểm tra grain event và hợp đồng version riêng |
| Trạng thái có thể đổi paid → cancelled | Trường hợp hồi quy chọn mới nhất trước khi lọc |
| Sự kiện cũ có thể đến muộn | Kiểm tra thứ tự theo version, không chỉ ingestion |
| Tổng mart không thể tự chứng minh đúng | Đối soát độc lập theo tập khóa/cửa sổ |
| Model sai vẫn được phục vụ trước test | Đặt cổng chất lượng trước công bố sản phẩm |

Không thêm unique order_id ở nguồn nếu nguồn được thiết kế là lịch sử sự kiện. Một test sai grain sẽ tạo cảnh báo giả và có thể thúc đẩy việc xóa dữ liệu hợp lệ.

Nếu muốn giữ hàng vi phạm tự động, dbt hỗ trợ `store_failures`. Cần cấp đúng quyền schema audit, giới hạn dữ liệu được lưu và giữ bản bằng chứng của sự cố trước khi chạy lại. Kết quả failure của cùng test có thể bị thay thế trong lần chạy sau, kể cả khi test đã hết lỗi. [Lưu hàng vi phạm](https://docs.getdbt.com/reference/resource-configs/store_failures).

Lab không bắt buộc dùng store_failures; các truy vấn khóa lỗi đã đủ để quan sát tập nhỏ. Trong hệ thống thật, chọn cách lưu mẫu dựa trên khối lượng và quyền truy cập.

Đọc cấu hình severity và ngưỡng của test khi xác định vì sao job vẫn xanh. Test được cấu hình warn có thể báo vi phạm mà không chặn invocation theo chính sách hiện tại. Thay severity để job chạy tiếp không sửa dữ liệu; nếu có ngoại lệ chấp nhận tạm thời, cần phạm vi, thời hạn và bằng chứng thay thế rõ ràng. [Severity và ngưỡng test](https://docs.getdbt.com/reference/resource-configs/severity).

Đừng tạo kiểm soát chỉ có tên chung “check data”. Viết rõ quy tắc, grain, cửa sổ, đơn vị, điều kiện fail và người xử lý. Một cảnh báo hành động được phải dẫn đến câu hỏi kiểm tra cụ thể.

## 19. Đóng sự cố khi dữ liệu và sản phẩm đã phục hồi

Sửa đúng model là một mốc, chưa phải toàn bộ công việc phục hồi. Nếu dữ liệu sai đã đi xuống các mart, tệp xuất hoặc cache, phải kiểm tra và xử lý những đầu ra đó.

Điều kiện đóng sự cố nên bao gồm:

1. Triệu chứng được tái hiện hoặc giải thích bằng bằng chứng đủ mạnh.
2. Nguyên nhân chỉ rõ hợp đồng bị vi phạm và phép biến đổi tạo ra sai lệch.
3. Bản sửa đã qua kiểm tra kỹ thuật, dữ liệu và phản ví dụ liên quan.
4. Phạm vi dữ liệu bị ảnh hưởng được xác định và đã chạy bù hoặc ghi rõ phần còn tồn.
5. Consumer quan trọng đã đọc được đầu ra đúng, đủ mới.
6. Các lần chạy tiếp theo hoặc trạng thái tăng dần cần thiết đã được kiểm tra theo mức độ sự cố.
7. Kiểm soát bổ sung, owner và bước theo dõi có trách nhiệm rõ ràng.

Trong fixture, phạm vi biết chắc là ngày 2026-12-01 và đơn 802; tổng giảm 80.00 khi bỏ bản cũ. Trong production, không suy ra mọi ngày đều chỉ ảnh hưởng một đơn. Cần đo các khóa có nhiều phiên bản trên toàn phạm vi liên quan và xác định thời điểm logic sai bắt đầu được áp dụng.

Dùng lineage để lập danh sách hậu duệ, sau đó bổ sung consumer ngoài dbt. Nếu một bảng tổng hợp được xây lại nhưng một tệp đã gửi đi vẫn chứa số cũ, báo cáo phục hồi phải nêu rõ trạng thái tệp. Việc gửi lại hoặc điều chỉnh cần theo hợp đồng của hệ thống nhận.

Phân biệt các mốc trong nhật ký:

| Mốc | Ý nghĩa |
|---|---|
| Phát hiện | Triệu chứng lần đầu được quan sát |
| Khoanh vùng | Đã biết đầu ra và dữ liệu nào có thể bị ảnh hưởng |
| Chặn lan truyền | Ngăn công bố thêm đầu ra sai theo khả năng vận hành |
| Xác nhận nguyên nhân | Có bằng chứng giải thích được cơ chế gây lỗi |
| Áp dụng sửa | Mã hoặc dữ liệu đã được điều chỉnh ở môi trường cần thiết |
| Phục hồi | Dữ liệu và consumer trong phạm vi đã đạt điều kiện phục vụ |
| Đóng | Hoàn tất xác nhận và bàn giao việc theo dõi |

Không gộp thời điểm merge mã với thời điểm người dùng đã nhận dữ liệu đúng.

Một báo cáo nguyên nhân ngắn cho lab, chỉ điền dưới dạng kết quả quan sát sau khi người học thực sự chạy:

> Mart báo ba đơn paid và tổng 270.00 do staging giữ cả hai phiên bản của đơn 802. Nguồn lưu bốn sự kiện hợp lệ, có hai phiên bản với amount 80.00 và 70.00. Staging vi phạm grain một hàng mỗi đơn hiện tại; bản sửa chọn version mới nhất trước khi lọc paid. Sau khi xây lại staging, paid và mart, đầu ra kỳ vọng là hai đơn và tổng 190.00. Dữ liệu nguồn giữ nguyên bốn sự kiện.

Mẫu hồ sơ điều tra:

```text
Mã sự cố:
Triệu chứng và sai lệch quan sát:
Sản phẩm, relation và cửa sổ dữ liệu:
Revision, runtime, target và invocation_id:
Artifact/log/SQL của lần lỗi:
Grain và hợp đồng từng tầng:
Khóa mẫu cùng nguồn gốc sự kiện:
Các giả thuyết đã kiểm tra, bằng chứng và kết luận:
Điểm đầu tiên vi phạm hợp đồng:
Nguyên nhân và giới hạn kết luận:
Bản sửa cùng các trường hợp hồi quy:
Phạm vi chạy bù và kết quả:
Consumer đã xác minh hoặc phần chưa phục hồi:
Kiểm soát bổ sung, owner và thời hạn:
Trạng thái hiện tại:
```

Các trường chưa có bằng chứng phải ghi “chưa xác minh” hoặc “chưa thực hiện”. Không chép kết quả kỳ vọng của bài thành dữ liệu đo được.

## 20. Bài tập và phần tự đối chiếu

### Đề bài

1. Với fixture, hãy tính số sự kiện nguồn, số đơn hiện tại, số đơn paid hiện tại và tổng tiền đúng.
2. Vì sao event_id nguồn unique vẫn đạt nhưng order_id staging unique lại thất bại? Có nên thêm unique order_id vào nguồn để “sửa” không?
3. Nêu bằng chứng cho thấy lỗi đầu tiên nằm ở staging thay vì ở `sum()` của mart.
4. Tại sao `count(distinct order_id)` tại mart có thể làm báo cáo trông hợp lý hơn nhưng chưa sửa được ca lỗi?
5. Nếu hai đơn khác nhau đều amount 120.00, điều gì xảy ra khi dùng `sum(distinct amount)`?
6. Thêm vào bài toán tư duy một version 3 của đơn 802, status cancelled, amount 70.00. Kỳ vọng paid hiện tại là gì? Vì sao phải chọn phiên bản trước khi lọc status?
7. Nếu version 1 của một đơn được nạp sau version 2, chọn ingestion mới nhất có đáng tin không? Cần giả định nào về version?
8. Một test có status error do permission denied. Có thể kết luận dữ liệu vi phạm unique không? Bước kiểm tra tiếp theo là gì?
9. Source freshness đạt ngưỡng có chứng minh đủ mọi batch không? Cần thêm bằng chứng nào?
10. Build bản sửa đã xanh nhưng dashboard vẫn hiện tổng cũ. Lập thứ tự kiểm tra từ consumer đến dữ liệu.
11. Chỉ số nào cần giữ để xác định phạm vi chạy bù nếu lỗi này tồn tại qua nhiều ngày?
12. Viết hồ sơ điều tra cho lab theo mẫu mục 19. Tách rõ kỳ vọng, quan sát thực tế và phần chưa được chạy.

### Tự đối chiếu

1. Có 4 sự kiện, 3 đơn hiện tại, 2 đơn paid hiện tại. Tổng đúng `120 + 70 = 190.00`. Bản lỗi cộng `120 + 80 + 70 = 270.00`, thừa 80.00.
2. Nguồn có grain event, còn staging có grain order hiện tại. Nhiều version cùng order_id hợp lệ tại nguồn. Thêm unique order_id ở nguồn sẽ kiểm tra sai hợp đồng và có thể dẫn đến xóa lịch sử hợp lệ.
3. Raw có bốn event_id riêng biệt và version 1/2 của đơn 802 đúng hợp đồng. Staging giữ cả hai trong khi cam kết một hàng mỗi đơn; paid cũng có hai hàng đơn 802. Cộng độc lập paid cho cùng tổng 270.00. Mart nhận đầu vào sai grain.
4. Số đơn có thể thành 2, nhưng tổng vẫn cộng cả amount 80 và 70 của đơn 802. Cần sửa tập đơn hiện tại tại nơi đổi grain.
5. Hai khoản tiền bằng nhau của hai đơn hợp lệ sẽ chỉ được cộng một lần theo giá trị phân biệt, làm thiếu tổng. Giá trị tiền không phải khóa nhận diện đơn.
6. Chỉ còn đơn 801 paid và tổng 120.00. Nếu lọc paid trước, version cancelled bị loại, khiến version 2 paid của đơn 802 vẫn được giữ và cộng sai.
7. Không tự đáng tin. Theo hợp đồng lab, source_version là thứ tự nghiệp vụ tăng theo từng đơn, nên version 2 vẫn mới hơn dù đến trước. Nguồn thực phải có quy tắc version/CDC hoặc thời gian hiệu lực được xác minh.
8. Không. Test chưa kiểm tra dữ liệu thành công. Xác định relation, vai trò và quyền cần thiết; chạy lại phép kiểm tra khi truy cập hợp lệ, giữ riêng lỗi kỹ thuật với kết quả assertion.
9. Không. Một hàng mới có thể xuất hiện dù thiếu batch khác. Cần đối chiếu manifest nạp, partition hoặc watermark/sequence được producer cam kết và số lượng theo cửa sổ phù hợp.
10. Kiểm tra truy vấn và kết nối dashboard, trạng thái cache/làm mới, relation mart thực tế, artifact build của môi trường đích, fact/staging mà mart đọc và thời điểm dữ liệu. Không sửa lại công thức chỉ vì dashboard chưa cập nhật.
11. Revision và thời điểm bắt đầu lỗi; các ngày/batch bị tác động; danh sách hoặc thống kê khóa có nhiều phiên bản; phần tiền cộng thừa theo khóa/ngày; model và consumer chịu ảnh hưởng; watermark đầu vào và lần phục vụ đúng gần nhất.
12. Hồ sơ chỉ ghi “đã chạy/đã đạt” khi có kết quả thật. Nếu chỉ đọc bài, giữ các số liệu là kỳ vọng và đánh dấu mọi bước thực thi là chưa thực hiện.

Một cuộc điều tra tốt để lại được đường đi từ triệu chứng đến khóa lỗi, từ khóa đến nguồn và từ hợp đồng đến bản sửa. Nhờ đó, người vận hành có thể giải thích vì sao kết quả sai, vì sao cách sửa đúng và dữ liệu nào đã được phục hồi.