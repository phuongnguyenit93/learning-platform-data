# Xây dựng pipeline dbt tăng dần có kiểm thử và tài liệu

## 1. Mục tiêu của bài thực hành

Trong chương **Thực hành tổng hợp** của DATA_ENGINEERING, bạn sẽ xây dựng một pipeline dbt biến nhật ký thay đổi đơn hàng thành bảng trạng thái hiện tại. Pipeline phải xử lý được bản ghi lặp, dữ liệu đến muộn, cập nhật sai thứ tự và thông báo xóa; đồng thời có kiểm thử, tài liệu và bằng chứng chạy lại an toàn.

Đây là bài thực hành xử lý theo lô. dbt đảm nhiệm biến đổi dữ liệu trong hệ phân tích, không thay thế công cụ thu thập CDC, hàng đợi hay bộ điều phối. Trong kiến trúc kho dữ liệu hoặc lakehouse, pipeline này nằm sau tầng raw/bronze và cung cấp dữ liệu đã kiểm soát cho tầng phục vụ phân tích.

Sau bài học, bạn cần chứng minh được:

- Mỗi đơn hàng chỉ có một trạng thái mới nhất theo phiên bản nguồn.
- Chạy lại cùng một lô không làm thay đổi kết quả nghiệp vụ.
- Phiên bản cũ đến sau không ghi đè phiên bản mới.
- Chạy tăng dần và xây dựng lại toàn bộ cho cùng mốc dữ liệu cho kết quả giống nhau.
- Kiểm thử trả về lỗi khi hợp đồng dữ liệu bị vi phạm.
- Người khác đọc tài liệu có thể hiểu grain, khóa, thời gian, quy tắc xóa và cách khôi phục pipeline.

> Các lệnh trong bài là hướng dẫn cho môi trường lab cục bộ. Không cần tài khoản cloud, dữ liệu thật hay triển khai vào hệ thống đang phục vụ người dùng.

## 2. Bài toán và tiêu chí thành công

Một hệ thống bán hàng phát sinh nhiều phiên bản của cùng đơn hàng. Tầng raw lưu nối tiếp các lần tiếp nhận, còn đội phân tích cần một bảng có **grain một dòng cho một order_id**, bao gồm cả đơn đã nhận thông báo xóa.

Ba lớp biến đổi:

```mermaid
flowchart LR
    A["raw_order_events: dữ liệu lab"] --> B["stg_order_events: chuẩn hóa kiểu và tên"]
    B --> C["fct_orders: trạng thái mới nhất, incremental"]
    C --> D["mart_order_status: tổng hợp đơn đang hoạt động"]
    B --> E["Kiểm thử hợp đồng nguồn"]
    C --> F["Kiểm thử khóa và đối chiếu"]
    B --> G["Tài liệu và lineage qua ref"]
    C --> G
    D --> G
```

Tên `fct_orders` trong bài chỉ bảng trạng thái hiện tại, không phải nhật ký giao dịch và cũng không phải bảng SCD Type 2. Khi trạng thái thay đổi, bản cũ bị thay thế. Muốn phân tích lịch sử chuyển trạng thái, phải giữ nhật ký nguồn hoặc thiết kế bảng lịch sử riêng.

### 2.1. Hợp đồng dữ liệu

| Cột | Ý nghĩa và ràng buộc |
|---|---|
| `event_id` | Định danh duy nhất của một lần tiếp nhận trong lab; không rỗng |
| `order_id` | Khóa nghiệp vụ của đơn hàng; không rỗng |
| `source_revision` | Số nguyên dương, tăng theo từng thay đổi của một đơn hàng tại nguồn |
| `order_status` | Một trong `pending`, `paid`, `cancelled` |
| `amount_vnd` | Số tiền nguyên VND, không âm; tránh phép tính tiền bằng số thực |
| `is_deleted` | Cờ xóa mềm; thông báo xóa vẫn chứa đủ các trường nghiệp vụ |
| `updated_at` | Thời điểm nguồn tạo phiên bản đó |
| `ingested_at` | Thời điểm tầng tiếp nhận ghi nhận bản ghi, không đổi sau khi ghi |

Toàn bộ thời gian trong lab đã chuẩn hóa UTC, biểu diễn bằng `timestamp` không kèm múi giờ. Với dữ liệu thật, hãy chuyển múi giờ rõ ràng trước khi áp dụng các biểu thức này.

Những điều kiện quan trọng:

1. `source_revision` chỉ so sánh trong cùng `order_id`, không phải số thứ tự toàn cục.
2. Có thể thiếu các revision trung gian; không bắt buộc nhận được revision 1 trước revision 2.
3. Cùng `order_id + source_revision` phải có cùng nội dung nghiệp vụ và `updated_at`. Các lần tiếp nhận lại có thể khác `event_id` và `ingested_at`.
4. Nếu nguồn gửi hai nội dung khác nhau cho cùng một revision, pipeline phải báo lỗi, không tự chọn một nội dung.
5. `ingested_at` do tầng tiếp nhận quản lý. Dữ liệu mới đến không được tùy tiện ghi vào phân vùng cũ với một giá trị `ingested_at` trong quá khứ.

Nếu nguồn không có revision đáng tin cậy, cần một hợp đồng khác, chẳng hạn vị trí CDC có thể so sánh theo khóa. Không thay thế bằng `updated_at` một cách máy móc vì đồng hồ có thể lệch và hai thay đổi có thể có cùng timestamp.

### 2.2. Những điều không được kết luận từ mô hình này

- Tổng tiền của các đơn hiện đang `paid` không tự động là doanh thu kế toán trong kỳ.
- `is_deleted = true` chỉ loại đơn khỏi mart đang hoạt động, không phải chứng nhận đã xóa dữ liệu cá nhân khỏi mọi hệ thống.
- `unique_key` là cấu hình để materialization xác định dòng cần thay thế, không tự tạo bảo đảm rằng dữ liệu đầu vào duy nhất.
- Incremental không đồng nghĩa với exactly-once. Kết quả đúng cần khóa, phiên bản, xử lý lặp và quy trình retry phù hợp.

## 3. Dữ liệu lab và kết quả cần đạt

Tạo seed `seeds/raw_order_events.csv` với nội dung sau trong dự án lab:

```csv
event_id,order_id,source_revision,order_status,amount_vnd,is_deleted,updated_at,ingested_at
e01,1001,1,pending,120000,false,2025-01-10 08:00:00,2025-01-10 08:05:00
e02,1002,2,paid,200000,false,2025-01-10 09:00:00,2025-01-10 09:05:00
e03,1001,1,pending,120000,false,2025-01-10 08:00:00,2025-01-10 09:10:00
e04,1001,2,paid,120000,false,2025-01-10 11:00:00,2025-01-10 12:10:00
e05,1003,1,paid,300000,false,2025-01-10 06:00:00,2025-01-10 12:20:00
e06,1002,1,pending,180000,false,2025-01-09 18:00:00,2025-01-10 12:25:00
e07,1002,3,cancelled,200000,false,2025-01-10 13:00:00,2025-01-10 13:05:00
e08,1001,2,paid,120000,false,2025-01-10 11:00:00,2025-01-10 13:10:00
e09,1003,2,paid,350000,false,2025-01-10 23:00:00,2025-01-11 01:00:00
e10,1001,3,paid,120000,true,2025-01-11 02:00:00,2025-01-11 02:01:00
```

Seed chứa sẵn cả ba lô để kết quả có thể tái tạo. `batch_end` sẽ mô phỏng dữ liệu nhìn thấy tại từng thời điểm. Không được để model đọc các sự kiện có `ingested_at >= batch_end`.

| Lô | batch_start | batch_end, không bao gồm |
|---|---|---|
| A | 2025-01-10 00:00:00 | 2025-01-10 12:00:00 |
| B | 2025-01-10 12:00:00 | 2025-01-11 00:00:00 |
| C | 2025-01-11 00:00:00 | 2025-01-11 12:00:00 |

Các điểm gây lỗi có chủ ý:

- `e03` và `e08` tiếp nhận lại phiên bản đã có.
- `e05` đến muộn so với thời gian nghiệp vụ của nó.
- `e06` là phiên bản cũ đến sau phiên bản mới.
- `e09` sửa số tiền của một đơn đã tồn tại.
- `e10` là thông báo xóa; không được bỏ nó trước khi cập nhật trạng thái hiện tại.

### Yêu cầu trước khi xem phần tự đối chiếu

1. Dự đoán nội dung `fct_orders` sau mỗi lô.
2. Dự đoán số đơn và tổng tiền ở mỗi trạng thái trong mart.
3. Chỉ rõ câu SQL nào ngăn `e06` ghi đè dữ liệu mới.
4. Giải thích vì sao lọc tăng dần theo `updated_at` của nguồn có thể bỏ sót `e05`.
5. Thiết kế một thử nghiệm làm pipeline thất bại khi hai bản ghi cùng revision có nội dung khác nhau.

## 4. Khởi tạo dự án dbt cục bộ

Ví dụ SQL bên dưới sử dụng DuckDB với adapter dbt-duckdb và chiến lược `delete+insert`. Đây không phải SQL dùng nguyên xi cho mọi kho dữ liệu. Khi chuyển sang Spark, BigQuery, Snowflake hoặc adapter khác, phải kiểm tra lại chiến lược được hỗ trợ, cú pháp thời gian, kiểu dữ liệu, transaction và cách cập nhật bảng.

Chọn cặp phiên bản dbt Core và adapter tương thích, cài trong môi trường riêng và lưu phiên bản thực tế vào tệp khóa môi trường. Không chỉ ghi yêu cầu “bản mới nhất”. Các ví dụ YAML dùng `data_tests`; dự án cũ cần kiểm tra cú pháp tương ứng của phiên bản đang khóa.

Cấu trúc tối thiểu:

```text
orders_capstone/
├── dbt_project.yml
├── seeds/
│   └── raw_order_events.csv
├── models/
│   ├── staging/
│   │   └── stg_order_events.sql
│   ├── marts/
│   │   ├── fct_orders.sql
│   │   └── mart_order_status.sql
│   ├── schema.yml
│   └── docs.md
└── tests/
    ├── assert_stg_order_contract.sql
    └── assert_no_conflicting_order_versions.sql
```

`dbt_project.yml`:

```yaml
name: orders_capstone
version: '1.0.0'
config-version: 2
profile: orders_capstone

model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]

models:
  orders_capstone:
    +materialized: view
```

Trong `profiles.yml` của môi trường lab, cấu hình hai đích hoàn toàn tách biệt:

```yaml
orders_capstone:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: orders_dev.duckdb
      schema: main
      threads: 1
    verify:
      type: duckdb
      path: orders_verify.duckdb
      schema: main
      threads: 1
```

`verify` dùng để đối chiếu full refresh, không dùng chung tệp cơ sở dữ liệu với `dev`. Trong môi trường thật, hãy tách schema hoặc database theo môi trường và giới hạn quyền ghi; không đưa thông tin xác thực vào Git.

Kiểm tra cấu hình bằng `dbt debug`. Nếu adapter không hỗ trợ `delete+insert`, dừng và chọn materialization tương ứng với adapter, không âm thầm đổi thành `append`.

## 5. Chuẩn hóa tầng staging

`models/staging/stg_order_events.sql`:

```sql
select
    cast(event_id as varchar) as event_id,
    cast(order_id as bigint) as order_id,
    cast(source_revision as bigint) as source_revision,
    lower(trim(cast(order_status as varchar))) as order_status,
    cast(amount_vnd as bigint) as amount_vnd,
    cast(is_deleted as boolean) as is_deleted,
    cast(updated_at as timestamp) as updated_at,
    cast(ingested_at as timestamp) as ingested_at
from {{ ref('raw_order_events') }}
```

Staging giữ nguyên mọi lần tiếp nhận. Không bỏ bản ghi lặp, bản ghi đến muộn hoặc thông báo xóa ở đây. Quy tắc chọn phiên bản mới nhất nằm trong model trạng thái hiện tại.

Dùng `cast` có chủ ý: một timestamp sai định dạng phải làm lab thất bại thay vì biến thành null mà không ai biết. Khi dùng cơ chế ép kiểu an toàn và quarantine trong thực tế, phải ghi nhận số dòng bị loại, nguyên nhân, nơi lưu và người xử lý.

Trong pipeline thật, tầng raw thường được khai báo bằng `sources:` và đọc bằng `source()`. Seed ở đây chỉ là bộ dữ liệu kiểm thử nhỏ, không phải phương án nạp CDC sản xuất. Source freshness cũng không thay cho kiểm thử nội dung: nguồn có thể mới về thời gian nhưng sai dữ liệu.

## 6. Xây dựng model tăng dần có thể chạy lại

### 6.1. Tách cửa sổ tiếp nhận khỏi thứ tự nghiệp vụ

Bộ điều phối truyền hai mốc cố định của lô:

- `batch_start`: đầu khoảng tiếp nhận cần xử lý.
- `batch_end`: cuối khoảng, không bao gồm.
- Lab đọc chồng lại 48 giờ trước `batch_start` để có dư địa replay.

Một bản ghi có `updated_at` rất cũ nhưng vừa được tiếp nhận vẫn được đọc nếu `ingested_at` nằm trong khoảng. Sau đó, `source_revision` quyết định nó có được thay thế trạng thái đích hay không.

Không lấy `max(updated_at)` của bảng đích làm tiến độ tiếp nhận. Đừng mặc định `max(ingested_at)` của các dòng còn lại trong bảng trạng thái là checkpoint hoàn chỉnh: một lô chỉ có sự kiện lặp hoặc phiên bản cũ có thể không thay đổi bất kỳ dòng đích nào.

Checkpoint chính thức thuộc bộ điều phối hoặc bảng audit riêng. Lab dùng các mốc truyền qua biến để hành vi không phụ thuộc thời điểm chạy trên máy.

### 6.2. Mã model

`models/marts/fct_orders.sql`:

```sql
{{
    config(
        materialized='incremental',
        unique_key='order_id',
        incremental_strategy='delete+insert',
        on_schema_change='fail'
    )
}}

with incoming_events as (
    select *
    from {{ ref('stg_order_events') }}
    where ingested_at < cast('{{ var("batch_end") }}' as timestamp)

    {% if is_incremental() %}
      and ingested_at >=
          cast('{{ var("batch_start") }}' as timestamp)
          - interval '2 days'
    {% endif %}
),

ranked as (
    select
        *,
        row_number() over (
            partition by order_id
            order by
                source_revision desc,
                ingested_at desc,
                event_id desc
        ) as version_rank
    from incoming_events
),

candidates as (
    select
        order_id,
        source_revision,
        order_status,
        amount_vnd,
        is_deleted,
        updated_at as source_updated_at,
        ingested_at as source_ingested_at,
        event_id as source_event_id
    from ranked
    where version_rank = 1
)

select c.*
from candidates c

{% if is_incremental() %}
left join {{ this }} t
    on c.order_id = t.order_id
where t.order_id is null
   or c.source_revision > t.source_revision
{% endif %}
```

### 6.3. Vì sao từng phần cần thiết?

**`is_incremental()`** chỉ áp dụng nhánh đọc chồng và so sánh đích khi dbt thực sự chạy tăng dần trên bảng đã tồn tại. Lần tạo bảng đầu tiên và lần full refresh phải dựng trạng thái từ toàn bộ dữ liệu còn lưu trước `batch_end`.

**`row_number()`** tạo nhiều nhất một ứng viên cho mỗi khóa trong lô. Nếu không khử trùng trước khi ghi, một số materialization có thể lỗi vì nhiều dòng nguồn cùng khớp một dòng đích; chiến lược khác có thể để lại dữ liệu không duy nhất.

**`source_revision desc`** có ưu tiên cao hơn thời điểm tiếp nhận. Thứ tự nhận không phải thứ tự thay đổi tại nguồn.

**`ingested_at, event_id`** là các khóa phụ để việc chọn một lần tiếp nhận của cùng revision có tính xác định. Chúng không giải quyết xung đột nghiệp vụ; kiểm thử hợp đồng phải chặn xung đột đó.

**So sánh với `{{ this }}`** ngăn một ứng viên cũ trong cửa sổ đang đọc làm lùi revision đích. Revision bằng nhau được coi là replay và không cập nhật. Điều này cũng giữ ổn định các cột truy vết nếu chạy lại cùng một lô.

**`unique_key='order_id'`** cho biết khóa dùng để thay thế dòng đích. Với `delete+insert`, dbt thay những khóa xuất hiện trong tập ứng viên hợp lệ, không xóa toàn bộ bảng. Tuy vậy, tính duy nhất vẫn cần kiểm thử.

**`on_schema_change='fail'`** buộc thay đổi schema đi qua quyết định có kiểm soát. Cấu hình này không thay cho kiểm thử kiểu dữ liệu hoặc kế hoạch backfill các cột mới.

### 6.4. Giữ tombstone để chống “hồi sinh” dữ liệu

Không thêm `where not is_deleted` vào model incremental. Nếu loại thông báo xóa trước khi thay thế dòng cũ, đơn đã xóa có thể vẫn xuất hiện dưới trạng thái trước đó.

Bảng đích giữ revision mới nhất cùng `is_deleted=true`. Mart mới lọc bản ghi này. Tombstone cũng ngăn một phiên bản cũ được phát lại làm đơn xuất hiện trở lại.

Nếu hệ thống cho phép khôi phục một đơn, nguồn phải phát một revision cao hơn với `is_deleted=false`. Nếu chính sách yêu cầu xóa cứng, thiết kế thêm quy trình xóa và ngăn replay riêng; không coi cờ xóa mềm là đủ.

## 7. Tạo mart với ngữ nghĩa rõ ràng

`models/marts/mart_order_status.sql`:

```sql
{{ config(materialized='view') }}

select
    order_status,
    count(*) as order_count,
    sum(amount_vnd) as amount_vnd
from {{ ref('fct_orders') }}
where not is_deleted
group by order_status
```

Grain của mart là **một dòng cho mỗi trạng thái đang có đơn hoạt động**. Trạng thái không có đơn sẽ không sinh dòng. Nếu dashboard cần hiện số 0 cho mọi trạng thái, bổ sung bảng danh mục trạng thái và phép nối phù hợp.

Đây là ảnh chụp trạng thái hiện tại. Không nhóm theo ngày `source_updated_at` rồi gọi đó là doanh thu theo ngày: đơn cập nhật sang ngày mới sẽ chuyển nhóm dù ngày tạo hoặc ngày thanh toán có thể không đổi.

## 8. Kiểm thử: từ hợp đồng nguồn đến tính đúng của trạng thái

Một pipeline có nhiều test “xanh” chưa chắc xử lý đúng tăng dần. Cần ít nhất bốn nhóm kiểm tra:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Cấu trúc | Khóa có rỗng hoặc lặp không? |
| Miền giá trị | Trạng thái, tiền và phiên bản có hợp lệ không? |
| Quy tắc thay đổi | Replay, đến muộn, xóa và thứ tự revision có đúng không? |
| Đối chiếu | Incremental có bằng full refresh tại cùng cutoff không? |

### 8.1. Generic data tests và mô tả cột

`models/schema.yml`:

```yaml
version: 2

seeds:
  - name: raw_order_events
    description: "Fixture append-only mô phỏng ba lô CDC; không phải nguồn sản xuất."

models:
  - name: stg_order_events
    description: "Chuẩn hóa kiểu dữ liệu; giữ mọi lần tiếp nhận."
    columns:
      - name: event_id
        description: "Khóa của một lần tiếp nhận trong fixture."
        data_tests:
          - not_null
          - unique
      - name: order_id
        description: "Khóa nghiệp vụ của đơn."
        data_tests:
          - not_null
      - name: source_revision
        description: "Phiên bản nguồn, chỉ so sánh trong một order_id."
        data_tests:
          - not_null

  - name: fct_orders
    description: "{{ doc('orders_current_state') }}"
    columns:
      - name: order_id
        description: "Grain: một dòng cho một đơn, kể cả tombstone."
        data_tests:
          - not_null
          - unique
      - name: source_revision
        description: "Revision cao nhất đã chấp nhận tại cutoff xử lý."
        data_tests:
          - not_null
      - name: order_status
        description: "Trạng thái nguồn của revision đã chấp nhận."
        data_tests:
          - not_null
      - name: amount_vnd
        description: "Giá trị đơn tính bằng VND nguyên; không phải doanh thu ghi nhận."
        data_tests:
          - not_null
      - name: is_deleted
        description: "True nghĩa là không phục vụ trong mart hoạt động."
        data_tests:
          - not_null
      - name: source_updated_at
        description: "Thời điểm tạo revision tại nguồn, UTC."
      - name: source_ingested_at
        description: "Thời điểm tiếp nhận của sự kiện được chọn, UTC."
      - name: source_event_id
        description: "Tham chiếu lần tiếp nhận giúp truy ngược về raw."

  - name: mart_order_status
    description: "Tổng hợp trạng thái hiện tại; loại tombstone."
    columns:
      - name: order_status
        description: "Khóa của nhóm trạng thái; nhóm rỗng không có dòng."
        data_tests:
          - not_null
          - unique
      - name: order_count
        description: "Số đơn hoạt động trong trạng thái."
      - name: amount_vnd
        description: "Tổng giá trị hiện tại của các đơn trong trạng thái."
```

Không cần test `unique` trên `source_revision` riêng lẻ: nhiều đơn có thể cùng revision 1. Đặt kiểm thử đúng grain, không đặt theo cảm giác.

### 8.2. Singular test cho miền dữ liệu

`tests/assert_stg_order_contract.sql`:

```sql
select *
from {{ ref('stg_order_events') }}
where event_id is null
   or order_id is null
   or source_revision is null
   or source_revision < 1
   or order_status is null
   or order_status not in ('pending', 'paid', 'cancelled')
   or amount_vnd is null
   or amount_vnd < 0
   or is_deleted is null
   or updated_at is null
   or ingested_at is null
```

Data test thành công khi truy vấn không trả dòng. Điều kiện `is null` phải viết riêng vì biểu thức như `amount_vnd < 0` không bắt được null theo logic SQL.

### 8.3. Singular test cho xung đột phiên bản

`tests/assert_no_conflicting_order_versions.sql`:

```sql
with business_versions as (
    select distinct
        order_id,
        source_revision,
        order_status,
        amount_vnd,
        is_deleted,
        updated_at
    from {{ ref('stg_order_events') }}
)

select order_id, source_revision
from business_versions
group by order_id, source_revision
having count(*) > 1
```

Test loại khỏi phép so sánh các trường thuần tiếp nhận `event_id` và `ingested_at`. Hai lần tiếp nhận cùng nội dung hợp lệ không phải xung đột.

Trong lab, kiểm thử quét toàn bộ fixture. Khi raw rất lớn, có thể kiểm thử theo lô nhưng vẫn cần đối chiếu với phiên bản đã lưu trước đó; chỉ kiểm tra trong riêng lô mới sẽ bỏ sót xung đột với dữ liệu cũ.

### 8.4. Kiểm thử hành vi tăng dần là bắt buộc

Bộ kiểm thử tích hợp phải bao gồm:

1. Tạo bảng từ lô A.
2. Chạy lại A và so sánh toàn bộ các dòng với lần trước.
3. Chạy B, xác nhận đơn 1002 không lùi về revision 1.
4. Chạy lại B, xác nhận không có thêm dòng hoặc thay đổi truy vết.
5. Chạy C, xác nhận sửa tiền và thông báo xóa có hiệu lực.
6. Chạy lại C, xác nhận kết quả ổn định.
7. Dựng lại toàn bộ tại cutoff cuối C trong môi trường riêng và đối chiếu.
8. Cố ý tạo dữ liệu sai để xác nhận kiểm thử có thể thất bại.

Có thể thêm unit tests cho logic chọn ứng viên khi phiên bản dbt/adapter đã khóa hỗ trợ cú pháp bạn dùng. Unit tests không thay thế kiểm thử materialization thực tế: lỗi `unique_key`, quyền ghi hoặc hành vi adapter chỉ lộ khi ghi vào cơ sở dữ liệu.

## 9. Viết tài liệu đủ để người khác vận hành

`models/docs.md`:

```markdown
{% docs orders_current_state %}

Bảng trạng thái hiện tại của đơn hàng, grain một dòng cho một order_id.

- Nguồn lab: raw_order_events thông qua stg_order_events.
- Thứ tự nghiệp vụ: source_revision, không phải thời điểm tiếp nhận.
- Cùng order_id và revision phải có cùng nội dung nghiệp vụ.
- Giữ thông báo xóa trong bảng bằng is_deleted; mart hoạt động lọc cờ này.
- Pipeline đọc theo ingested_at với cutoff batch_end không bao gồm.
- Chạy tăng dần đọc chồng 48 giờ trước batch_start.
- Full refresh dựng lại từ toàn bộ raw còn lưu trước batch_end.
- amount_vnd là giá trị đơn, không phải doanh thu kế toán.
- Không chứa lịch sử mọi trạng thái; không dùng để tính thời gian chuyển trạng thái.

Vận hành: kiểm tra hợp đồng staging trước khi cập nhật bảng trạng thái.
Chỉ công bố kết quả sau khi các kiểm thử và đối chiếu bắt buộc thành công.
Khi raw thiếu lịch sử hoặc có xung đột revision, dừng và điều tra trước khi rebuild.

{% enddocs %}
```

Tài liệu bàn giao còn cần có:

- Chủ sở hữu dữ liệu và người xử lý cảnh báo.
- Lịch chạy, múi giờ, SLA độ mới và cách nhận biết lô chưa hoàn tất.
- Ý nghĩa mỗi cột truy vết và thời gian giữ raw/tombstone.
- Cách truyền biến, replay một lô, backfill và dựng lại toàn bộ.
- Chính sách thay đổi schema và giới hạn của cửa sổ đọc chồng.
- Phạm vi dữ liệu nhạy cảm, quyền đọc và cách xử lý yêu cầu xóa nếu có.

`ref()` giúp dbt dựng DAG và lineage giữa các model. Lineage này không tự mô tả đầy đủ CDC trước tầng raw hoặc người dùng dashboard phía sau; cần bổ sung metadata vận hành tương ứng.

Các artifact như `manifest.json`, `run_results.json` và tài liệu đã sinh giúp truy lại phiên chạy. Kiểm tra quyền truy cập trước khi chia sẻ vì chúng có thể chứa tên hệ thống, SQL biên dịch hoặc thông tin schema nội bộ.

## 10. Chạy pipeline và tự đối chiếu

### 10.1. Nạp fixture và kiểm tra staging

Tại dự án lab đã cấu hình:

```bash
dbt debug
dbt seed --select raw_order_events --full-refresh
dbt build --select stg_order_events
```

Chỉ tiếp tục khi staging và các test đi kèm thành công. Đọc lựa chọn node trong log để xác nhận các singular test của staging đã được chọn.

Giai đoạn này là một cổng riêng có chủ ý. Một lệnh `dbt build` không phải transaction bao trùm toàn bộ DAG và không tự rollback mọi model đã ghi nếu test phía sau thất bại.

### 10.2. Chạy A, B, C với mốc cố định

Ví dụ dùng shell hỗ trợ giữ nguyên chuỗi JSON trong dấu nháy đơn. Với shell khác, điều chỉnh cách escape mà không thay đổi giá trị biến.

```bash
dbt build --select fct_orders+ --vars '{"batch_start":"2025-01-10 00:00:00","batch_end":"2025-01-10 12:00:00"}'

dbt build --select fct_orders+ --vars '{"batch_start":"2025-01-10 12:00:00","batch_end":"2025-01-11 00:00:00"}'

dbt build --select fct_orders+ --vars '{"batch_start":"2025-01-11 00:00:00","batch_end":"2025-01-11 12:00:00"}'
```

Thực hiện kiểm tra và chạy lặp sau từng lệnh, không chỉ sau khi hoàn tất cả ba. Ký hiệu `fct_orders+` chọn model cùng các node phía sau; staging được chuẩn bị và kiểm tra ở bước trước.

Truy vấn kiểm tra trực tiếp:

```sql
select
    order_id,
    source_revision,
    order_status,
    amount_vnd,
    is_deleted,
    source_event_id
from fct_orders
order by order_id;

select *
from mart_order_status
order by order_status;
```

### 10.3. Phần tự đối chiếu

Sau A:

| order_id | revision | trạng thái | amount_vnd | is_deleted | sự kiện |
|---|---:|---|---:|---|---|
| 1001 | 1 | pending | 120000 | false | e03 |
| 1002 | 2 | paid | 200000 | false | e02 |

Hai lần tiếp nhận của revision 1 cho đơn 1001 có cùng nội dung; `e03` được chọn do tiếp nhận sau. Mart có một đơn pending trị giá 120000 VND và một đơn paid trị giá 200000 VND.

Sau B:

| order_id | revision | trạng thái | amount_vnd | is_deleted | sự kiện |
|---|---:|---|---:|---|---|
| 1001 | 2 | paid | 120000 | false | e08 |
| 1002 | 3 | cancelled | 200000 | false | e07 |
| 1003 | 1 | paid | 300000 | false | e05 |

Mart có hai đơn paid, tổng 420000 VND, và một đơn cancelled, tổng 200000 VND. Không còn nhóm pending.

Sau C:

| order_id | revision | trạng thái | amount_vnd | is_deleted | sự kiện |
|---|---:|---|---:|---|---|
| 1001 | 3 | paid | 120000 | true | e10 |
| 1002 | 3 | cancelled | 200000 | false | e07 |
| 1003 | 2 | paid | 350000 | false | e09 |

Bảng trạng thái vẫn có ba dòng, nhưng mart chỉ tính hai đơn hoạt động: một cancelled trị giá 200000 VND và một paid trị giá 350000 VND.

Không cộng tổng kết quả A, B, C để tính doanh thu: đây là ba ảnh chụp nối tiếp của cùng tập đơn, không phải ba tập giao dịch độc lập.

### 10.4. Chứng minh idempotency bằng so sánh dữ liệu

Trước khi chạy lại một lô, lưu một bản chụp `fct_orders` trong cơ sở dữ liệu lab, chẳng hạn `before_retry`. Sau retry, chạy:

```sql
select 'before_only' as difference_side, d.*
from (
    select * from before_retry
    except all
    select * from fct_orders
) d

union all

select 'after_only' as difference_side, d.*
from (
    select * from fct_orders
    except all
    select * from before_retry
) d;
```

Kết quả phải không có dòng. Chụp lại riêng cho từng lô, không dùng bản chụp của A để đánh giá retry C.

Lab không có cột `processed_at = current_timestamp` trong model nghiệp vụ để phép so sánh toàn dòng có ý nghĩa. Thời gian chạy, run ID và tiến độ nên lưu trong audit riêng. Nếu dự án thật có cột kỹ thuật thay đổi theo lần chạy, phải định nghĩa rõ những cột nào nằm trong tiêu chí idempotency.

Chỉ so sánh `count(*)` là chưa đủ: bảng có thể giữ nguyên số dòng nhưng sai trạng thái hoặc số tiền.

### 10.5. Đối chiếu incremental với full refresh

Dựng lại từ fixture trong đích `verify`:

```bash
dbt build --target verify --full-refresh --select +mart_order_status --vars '{"batch_start":"2025-01-10 00:00:00","batch_end":"2025-01-11 12:00:00"}'
```

Dấu `+` phía trước chọn cả các node tổ tiên, bao gồm seed và staging trong lab. Trước khi chạy, xác nhận target là `verify`, không phải nơi chứa kết quả incremental cần giữ.

So sánh `fct_orders` của hai cơ sở dữ liệu tại cùng cutoff bằng phép hiệu hai chiều trên các cột:

```text
order_id, source_revision, order_status, amount_vnd, is_deleted,
source_updated_at, source_ingested_at, source_event_id
```

Có thể gắn hai tệp DuckDB vào cùng một phiên đọc để dùng `EXCEPT ALL`, hoặc xuất hai kết quả đã sắp xếp theo `order_id` và so sánh dữ liệu. Phải kiểm tra cả hai chiều để bắt cả dòng thiếu lẫn dòng thừa.

Kết quả mong đợi của fixture là không có khác biệt. Đây là bằng chứng cho bộ tình huống đã kiểm tra, không phải chứng minh mọi dữ liệu trong tương lai đều đúng.

## 11. Thử nghiệm lỗi có chủ đích

Chỉ sửa fixture trong nhánh hoặc bản sao lab. Sau mỗi ca, khôi phục dữ liệu trước khi chạy ca tiếp theo.

| Ca độc lập | Thay đổi | Kết quả mong đợi |
|---|---|---|
| Khóa tiếp nhận lặp | Thêm một dòng dùng lại event_id e01 | Test unique của staging thất bại |
| Xung đột revision | Thêm sự kiện mới cho 1001, revision 2, tiền khác 120000 | Test xung đột phiên bản thất bại |
| Tiền âm | Đổi amount_vnd của một sự kiện thành -1 | Test hợp đồng thất bại |
| Trạng thái lạ | Dùng trạng thái mystery | Test hợp đồng thất bại |
| Kiểu thời gian sai | Dùng chuỗi không thể ép thành timestamp | Model staging thất bại khi thực thi |
| Phiên bản cũ phát lại | Thêm revision 1 của 1002 sau C, payload khớp revision 1 cũ | Staging hợp lệ; trạng thái đích không lùi |
| Khôi phục hợp lệ | Thêm revision 4 của 1001 với is_deleted=false | Đơn xuất hiện lại khi lô mới được xử lý |

Đối với hai ca cuối, dùng `event_id` mới, `ingested_at` trong lô mới và truyền mốc lô mới tương ứng. Không chỉ thêm dữ liệu vào seed rồi chạy lại cutoff C, vì sự kiện mới có thể chưa thuộc phạm vi đọc.

Lưu log của ít nhất một ca thất bại và giải thích test nào đã chặn nó. Không chuyển test quan trọng sang mức cảnh báo chỉ để làm pipeline xanh.

## 12. Điều phối, kiểm soát công bố và phục hồi

Một luồng vận hành đề xuất:

```text
Chốt batch_start, batch_end và run_id
→ xác nhận dữ liệu raw trong khoảng đã sẵn sàng
→ chuẩn hóa và kiểm thử hợp đồng staging
→ cập nhật bảng trạng thái trong vùng ứng viên
→ kiểm thử đích, kiểm tra chỉ số và đối chiếu cần thiết
→ công bố phiên bản dữ liệu đã đạt kiểm tra
→ ghi audit thành công và tiến độ lô
```

### 12.1. Không đồng nhất “đã ghi bảng” với “đã công bố”

Trong lab, mart là view để dễ quan sát. Nó tham chiếu trực tiếp bảng trạng thái, nên thay đổi bảng có thể nhìn thấy trước khi toàn bộ test hoàn tất.

Với dữ liệu sản xuất, tách vùng ứng viên khỏi điểm đọc của người dùng. Tùy nền tảng, có thể xây bảng hoặc schema phiên bản mới rồi chuyển view/pointer sau khi đạt kiểm tra. Cần xác minh tính nguyên tử của thao tác công bố trên nền tảng cụ thể.

Nếu model đã ghi nhưng test thất bại:

- Không đánh dấu lô là đã công bố.
- Giữ kết quả và log để điều tra trong vùng cách ly.
- Giữ nguyên phiên bản đã công bố trước đó nếu kiến trúc hỗ trợ.
- Sửa nguyên nhân, rồi retry với đúng mốc lô cũ.
- Không chỉ tăng checkpoint để bỏ qua phần lỗi.

### 12.2. Audit tối thiểu

| Trường audit | Mục đích |
|---|---|
| run_id và commit mã | Xác định lần chạy và logic sử dụng |
| batch_start, batch_end | Tái hiện chính xác phạm vi tiếp nhận |
| target và phiên bản adapter | Phân biệt môi trường và hành vi thực thi |
| số sự kiện trong khoảng | Theo dõi lượng dữ liệu nhận |
| số khóa ứng viên, số khóa thực sự thay đổi | Phân biệt replay với cập nhật mới |
| số test pass/fail và trạng thái công bố | Không nhầm lệnh thành công với dữ liệu đạt chuẩn |
| thời gian bắt đầu/kết thúc, thông báo lỗi | Theo dõi SLA và khắc phục |
| tiến độ đã xử lý và tiến độ đã công bố | Biết dữ liệu nào thực sự có thể sử dụng |

Không dùng số dòng bị ảnh hưởng do adapter báo làm định nghĩa duy nhất của “số đơn cập nhật”. Các nền tảng có thể đếm thao tác delete/insert khác nhau.

### 12.3. Tránh hai tiến trình ghi đồng thời

Hai lần chạy cùng cập nhật `fct_orders` có thể cạnh tranh hoặc đọc trạng thái đích không nhất quán. Lab chạy tuần tự. Trong sản xuất, dùng khóa điều phối hoặc chính sách một writer cho cùng bảng và khoảng dữ liệu.

Chạy lô cũ sau lô mới trong mô hình này không làm lùi revision, nhưng không có nghĩa pipeline hỗ trợ mọi dạng chạy đồng thời. Tính nguyên tử của từng materialization và việc công bố cả DAG là hai vấn đề khác nhau.

## 13. Giới hạn cửa sổ tăng dần và bài toán backfill

Cửa sổ đọc chồng 48 giờ không phải cam kết rằng mọi dữ liệu trễ đều được sửa.

### 13.1. Đến muộn theo thời gian nghiệp vụ

Một sự kiện có `updated_at` cách đây một tháng nhưng được gán `ingested_at` là hôm nay vẫn được xử lý trong lô hôm nay. Đây là lý do tách hai loại thời gian.

### 13.2. Bổ sung vật lý vào vùng tiếp nhận cũ

Nếu hệ thống chèn thêm sự kiện với `ingested_at` cũ hơn cửa sổ mà không phát tín hiệu backfill, incremental có thể bỏ sót. Cần một trong các cơ chế:

- Tiếp nhận lại với thời điểm ingest mới nhưng giữ nguyên thời gian nghiệp vụ.
- Giao một lô backfill bao phủ phạm vi ingest cần sửa.
- Dùng manifest/file inventory hoặc offset của hệ thống thu thập để nhận biết phần dữ liệu thay đổi.
- Full refresh có kiểm soát nếu raw còn đủ lịch sử và chi phí cho phép.

### 13.3. Không lùi bảng hiện tại bằng cách truyền cutoff cũ

Điều kiện revision chỉ tăng giúp bảo vệ trạng thái hiện tại. Nếu bảng đã xử lý C rồi bạn chạy lại A, kết quả không trở thành ảnh chụp của A.

Muốn dựng trạng thái “as of A”, hãy tạo bảng riêng bằng full refresh với cutoff A hoặc dùng thiết kế lịch sử phù hợp. Không dùng lại bảng hiện tại và mong nó tự lùi thời gian.

### 13.4. Full refresh chỉ đúng khi còn đủ dữ liệu

Nếu raw đã xóa lịch sử của những đơn không thay đổi gần đây, full refresh có thể làm mất chúng. Trước khi rebuild, phải xác nhận:

- Raw hoặc snapshot nền bao phủ mọi khóa cần giữ.
- Các sự kiện xóa và quy tắc retention tương thích.
- Logic chọn phiên bản giống logic tăng dần.
- Các nguồn được chốt tại cutoff nhất quán.

Thêm cột mới cũng không tự lấp dữ liệu cho các dòng đích không nằm trong cửa sổ. Cần quyết định backfill hoặc dựng lại, kèm đánh giá chi phí.

## 14. Hiệu năng và khả năng mở rộng

Tính đúng phải được giữ khi tối ưu.

- Đặt dữ liệu tiếp nhận theo partition phù hợp với `ingested_at` để giảm lượng raw đọc.
- Giữ điều kiện lọc thời gian đủ đơn giản cho engine có thể đẩy xuống tầng lưu trữ.
- Đo số dòng và dung lượng thực tế được quét; incremental ở dbt không bảo đảm nguồn đã được đọc ít hơn.
- Đánh giá chi phí window function trên cửa sổ và phép nối với đích.
- Với lakehouse/Spark, cân nhắc định dạng bảng hỗ trợ cập nhật, bố trí tệp và bảo trì theo đặc tính engine; không giả định mọi bảng Parquet hỗ trợ upsert.
- Với `merge`, vẫn khử trùng nguồn trước khi ghi và vẫn cần kiểm thử grain.
- Nếu thêm điều kiện chỉ tìm trong một phần bảng đích, phải chứng minh mọi khóa có thể cập nhật đều nằm trong phần đó. Lọc đích quá hẹp có thể bỏ qua dòng cũ và tạo dữ liệu trùng.
- Cửa sổ đọc chồng rộng hơn tăng chi phí nhưng không thay thế cơ chế backfill có chủ đích.

Ở quy mô lớn, staging dạng view có thể bị thực thi lại nhiều lần bởi model và test. Có thể materialize vùng dữ liệu của từng lô để các bước kiểm tra và biến đổi dùng cùng một tập dữ liệu đã chốt.

## 15. Sinh tài liệu và đóng gói bàn giao

Sau lô C, sinh tài liệu với cùng biến cutoff:

```bash
dbt docs generate --vars '{"batch_start":"2025-01-11 00:00:00","batch_end":"2025-01-11 12:00:00"}'
dbt docs serve
```

Mở tài liệu cục bộ, kiểm tra:

1. Đồ thị thể hiện raw → staging → trạng thái hiện tại → mart.
2. Mô tả model và cột quan trọng hiển thị đúng.
3. Grain, đơn vị VND, UTC, revision và tombstone không bị hiểu nhầm.
4. Những test cần thiết có mặt trên các node tương ứng.
5. Người mới có thể tìm được cách chạy và phục hồi từ tài liệu bàn giao.

Không đưa dữ liệu cá nhân thật vào fixture hoặc artifact minh họa. Chỉ công bố tài liệu ra ngoài sau khi kiểm tra phạm vi người đọc.

### Bộ bằng chứng cần nộp

- Mã dự án và danh sách phiên bản phụ thuộc đã khóa.
- Fixture gốc và mô tả ba lô A, B, C.
- Kết quả truy vấn sau mỗi lô và sau retry.
- Phép đối chiếu incremental/full refresh không có sai khác.
- Ít nhất một bằng chứng test chặn dữ liệu lỗi.
- Tài liệu model, DAG và runbook khôi phục.
- Ghi chú những giới hạn chưa giải quyết: CDC thật, công bố nguyên tử, retention, phân quyền và tải lớn.

## 16. Tiêu chí tự đánh giá

| Mức | Bằng chứng |
|---|---|
| Chưa đạt | Chỉ có model chạy được, chưa kiểm tra lặp, đến muộn hoặc xóa |
| Đạt cơ bản | Đúng grain, đủ ba lô, có kiểm thử khóa và miền dữ liệu |
| Đạt yêu cầu capstone | Replay an toàn, chống lùi revision, giữ tombstone, đối chiếu full refresh và tài liệu đầy đủ |
| Mở rộng tốt | Có cổng công bố, audit, điều phối một writer, kế hoạch backfill và đo chi phí thực thi |

### Câu hỏi tổng kết

- Nếu dùng `append` thay `delete+insert`, grain nào sẽ bị phá vỡ?
- Nếu bỏ phép so sánh revision với bảng đích, cửa sổ chồng có đủ ngăn phiên bản cũ ghi đè không?
- Vì sao một data test thất bại không có nghĩa các bảng đã ghi đều tự quay về trạng thái trước đó?
- Khi nào replay một lô không tương đương với tái tạo ảnh chụp lịch sử?
- Bảng đích không thay đổi trong một lô có chứng minh nguồn không có dữ liệu mới không?
- Khi raw chỉ giữ 30 ngày, điều kiện nào cần đáp ứng trước khi full refresh?

## Kết luận

Pipeline dbt tăng dần đáng tin cậy không chỉ là thêm `is_incremental()` vào một câu SQL. Nó là sự kết hợp của hợp đồng dữ liệu, grain rõ ràng, cách chọn phiên bản có tính xác định, cơ chế xử lý lặp và xóa, kiểm thử hành vi, tài liệu và quy trình công bố.

Bộ thực hành này tạo một nền tảng có thể kiểm chứng tại máy cá nhân. Khi đưa vào kho dữ liệu hoặc lakehouse thực tế, giữ nguyên các bất biến về dữ liệu trước, rồi mới thay adapter, cơ chế lưu trữ và cách điều phối cho phù hợp.

