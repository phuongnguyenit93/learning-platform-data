# Thiết kế incremental model theo khả năng của adapter

## 1. Incremental là một thiết kế trạng thái, không chỉ là một bộ lọc

Một model thông thường có thể đọc toàn bộ nguồn rồi tạo lại kết quả. Một incremental model giữ lại bảng đích từ lần trước và chỉ áp dụng một phần công việc ở lần sau. Đổi lại phần thời gian và chi phí có thể tiết kiệm, người thiết kế phải xác định chính xác phần nào cần đọc lại, cách khớp bản ghi cũ và điều gì xảy ra khi dữ liệu đến muộn, bị xóa hoặc được chạy lại.

Cùng một câu `SELECT` có thể cho kết quả khác khi đặt sau các chiến lược ghi khác nhau:

- Append thêm mọi dòng đầu ra vào bảng đích.
- Merge có thể cập nhật dòng khớp khóa và thêm dòng chưa có.
- Delete+insert thay tập dòng theo khóa mà đầu ra cung cấp.
- Insert overwrite thường thay một phạm vi hoặc partition theo cơ chế của adapter.
- Microbatch chia công việc theo các khoảng thời gian và cấu hình tương ứng.

Không có chiến lược nào tự biết “bản nào là mới nhất theo nghiệp vụ” nếu SQL và hợp đồng nguồn không diễn đạt điều đó. Cũng không thể coi việc warehouse có câu lệnh MERGE là bằng chứng mọi phiên bản adapter đều hỗ trợ một cấu hình dbt cụ thể.

Sau bài học, người học cần thiết kế được một incremental model có grain/khóa rõ ràng, chọn strategy dựa trên adapter và nền tảng thực tế, kiểm tra cả lần đầu lẫn lần chạy tiếp, và giải thích cách xử lý replay, cập nhật muộn, xóa cùng full refresh.

Ví dụ chính dùng dbt-postgres và bảng trạng thái thuê bao. Đây là fixture tự chứa dành riêng cho bài; không giả định dữ liệu thực hành từ bài khác. Các ví dụ lakehouse, BigQuery và microbatch minh họa quyết định thiết kế, không yêu cầu chạy cùng một bộ SQL trên mọi adapter.

## 2. Bốn câu hỏi phải trả lời trước cấu hình

### 2.1. Một dòng của đích đại diện cho điều gì?

So sánh hai yêu cầu:

| Yêu cầu | Grain phù hợp | Khóa có thể dùng |
|---|---|---|
| Giữ mọi sự kiện thay đổi thuê bao | Một dòng/sự kiện | `event_id` |
| Giữ trạng thái mới nhất của thuê bao | Một dòng/thuê bao | `subscription_id` |

Một nguồn event có thể có nhiều dòng cho một thuê bao. Nếu đích giữ trạng thái hiện tại, không thể đưa toàn bộ các phiên bản vào một merge và giả định engine tự chọn bản cuối.

Ngược lại, nếu đích là lịch sử sự kiện, dùng `subscription_id` để thay dòng sẽ làm mất lịch sử cần giữ. Chọn khóa bắt đầu từ grain, không bắt đầu từ cột có tên `id`.

### 2.2. Làm sao nhận biết dữ liệu cần xử lý?

Có thể dựa trên:

- Vị trí nạp hoặc offset được quản lý.
- Thời điểm ingestion.
- Thời điểm cập nhật nghiệp vụ có bảo đảm rõ.
- Danh sách khóa hoặc partition bị tác động.
- Cửa sổ event time theo mô hình microbatch.

Các tín hiệu này không có cùng ý nghĩa. Một sự kiện nghiệp vụ xảy ra hôm qua có thể mới được nạp hôm nay; một cập nhật của bản ghi cũ có thể nằm ngoài partition “ngày tạo” gần nhất.

Thiết kế phải nêu rõ dữ liệu được đưa vào batch theo đồng hồ hoặc vị trí nào, và tín hiệu nào dùng để phân xử bản mới hơn của cùng một khóa.

### 2.3. Bảng đích được thay đổi bằng cách nào?

`materialized='incremental'` chọn loại materialization. `incremental_strategy` chọn cách adapter thực hiện phần ghi theo các khả năng mà nó hỗ trợ.

Phần SQL của model tạo ra tập đầu vào cần áp dụng. Materialization lấy tập đó để cập nhật bảng đích. Cần hiểu cả hai; một bộ lọc đúng không cứu được một chiến lược ghi sai grain.

### 2.4. Nền tảng thực tế bảo đảm điều gì?

Tối thiểu cần ghi lại:

```text
dbt engine/phiên bản:
adapter và phiên bản:
warehouse/runtime và phiên bản:
catalog và định dạng bảng nếu có:
incremental strategy:
khóa/grain:
khả năng xử lý update/delete:
phạm vi transaction/commit:
chính sách cạnh tranh và retry:
cách kiểm chứng SQL thực tế:
```

Đây là một bản ghi năng lực của cấu hình triển khai, không phải bảng đánh dấu chung cho mọi hệ thống mang cùng tên.

## 3. Đọc năng lực adapter trước khi chọn strategy

### 3.1. Hỗ trợ phụ thuộc cả adapter, phiên bản và môi trường

Tài liệu dbt liệt kê hỗ trợ incremental strategies theo adapter và release track. Các tính năng có thể chưa có trong một phiên bản cũ hoặc cần điều kiện riêng của nền tảng. Phải đối chiếu bản đang cài thay vì lấy mặc định ở một bài hướng dẫn khác. [Bảng strategies theo adapter của dbt](https://docs.getdbt.com/docs/build/incremental-strategy).

Ví dụ các điểm cần kiểm tra:

| Môi trường | Câu hỏi cần xác minh |
|---|---|
| PostgreSQL/dbt-postgres | Adapter có hỗ trợ strategy định chọn không; phiên bản PostgreSQL có đáp ứng SQL được sinh không? |
| BigQuery/dbt-bigquery | Merge theo khóa hay thay partition; partition filter và tập partition thay được xác định thế nào? |
| Spark/dbt-spark | Table format, catalog và runtime có hỗ trợ thao tác được sinh không? |
| Databricks/dbt-databricks | Strategy, cấu hình Delta/catalog và runtime đang dùng có những điều kiện gì? |
| Snowflake/dbt-snowflake | Strategy, cấu hình khóa/cột cập nhật và schema-change có phù hợp phiên bản adapter không? |

Bảng là danh sách câu hỏi, không cam kết mọi strategy đều có ở mọi dòng.

### 3.2. Đừng suy từ tên strategy sang mọi chi tiết thực thi

Tên `delete+insert` gợi ý hai thao tác, nhưng cần đọc cách adapter thực hiện, bảng staging, transaction và điều kiện xóa thực tế. Tên `insert_overwrite` không bảo đảm mọi adapter đều thay đúng cùng phạm vi partition.

Cần xem cả SQL model đã biên dịch và câu DML/DDL mà materialization thực thi. SQL SELECT trong thư mục compiled chưa đủ cho biết toàn bộ cách bảng đích được cập nhật; log và mã materialization của phiên bản adapter liên quan có thể cần thiết để hiểu phần ghi.

Một bài thử trên schema riêng nên bao gồm replay và lỗi giữa chừng để xác minh hành vi, thay vì chỉ chạy một batch toàn dòng mới.

### 3.3. Ví dụ chọn PostgreSQL cho fixture

Ví dụ chính dùng strategy tường minh:

```jinja
{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='subscription_id',
        on_schema_change='fail'
    )
}}
```

Tài liệu dbt-postgres có mô tả hỗ trợ `delete+insert` cùng các strategy khác. Bài chọn nó để minh họa thay trạng thái theo khóa, không phụ thuộc vào giả định rằng mọi hệ PostgreSQL/adapter đều dùng merge làm mặc định. [Tài liệu cấu hình PostgreSQL của dbt](https://docs.getdbt.com/reference/resource-configs/postgres-configs).

Trước khi áp dụng, xác nhận bộ phiên bản đang dùng hỗ trợ cấu hình. Nếu chuyển adapter, phải đánh giá lại strategy và SQL, không chỉ thay `type` trong profile.

## 4. Hiểu cơ chế cơ bản của incremental model

### 4.1. Lần đầu khác lần chạy tiếp

Với thiết kế incremental thông thường:

- Lần đầu chưa có bảng đích, model phải tạo được toàn bộ trạng thái cần khởi tạo.
- Lần incremental tiếp theo đọc phạm vi thay đổi đã xác định rồi áp dụng vào bảng đang tồn tại.
- Full refresh yêu cầu xây lại theo nhánh không incremental và nguồn đủ để khôi phục kết quả.

Macro `is_incremental()` xét những điều kiện như model được cấu hình incremental, bảng đích đã tồn tại và không ở chế độ full refresh tương ứng. SQL phải hợp lệ ở cả nhánh true và false. [Hướng dẫn cấu hình incremental model](https://docs.getdbt.com/docs/build/incremental-models).

Không tham chiếu `{{ this }}` ở nhánh cần chạy khi bảng chưa tồn tại, trừ khi có logic xử lý thích hợp.

### 4.2. this không phải nguồn dữ liệu mới

`{{ this }}` đại diện Relation của chính model đang xây. Trong incremental run, nó thường hữu ích để đọc trạng thái đích hiện tại hoặc tính một mốc lọc có chủ đích.

Nhưng `max(updated_at)` hoặc `max(ingest_seq)` trong bảng đích không tự là checkpoint hoàn chỉnh. Một số thay đổi có thể đã được đọc mà không tạo dòng mới; một số khóa bị xóa; một bộ lọc nghiệp vụ có thể loại bản ghi có vị trí lớn nhất.

Bài này sẽ giữ checkpoint đọc ở cơ chế điều phối bên ngoài, còn bảng đích giữ phiên bản của từng thuê bao. Hai loại trạng thái có mục đích khác nhau.

### 4.3. unique_key là cấu hình khớp, không tự kiểm tra dữ liệu

`unique_key='subscription_id'` cho adapter biết khóa dùng cho thao tác incremental theo strategy phù hợp. Nó không tự tạo một hợp đồng chất lượng hoàn chỉnh và không tự thay mọi test/constraint.

Cần kiểm tra:

- Khóa không null.
- Đầu ra batch có tối đa một dòng cho một khóa cần cập nhật.
- Bảng trạng thái hiện hữu cũng có tối đa một dòng/khóa.
- Khóa gồm đủ thành phần của grain.

Khóa ghép có thể được khai báo bằng danh sách cột khi adapter hỗ trợ. Các thành phần null dễ làm điều kiện khớp không như dự định. [Tài liệu unique_key](https://docs.getdbt.com/reference/resource-configs/unique_key).

Nếu tenant khác nhau có cùng `subscription_id`, grain thật có thể là `tenant_id + subscription_id`. Ví dụ của bài giả định mã thuê bao là duy nhất trong toàn bộ phạm vi được xử lý.

## 5. Fixture: trạng thái thuê bao với dữ liệu đến muộn và xóa

### 5.1. Hợp đồng nguồn

Nguồn logic `billing.subscription_events` đã được ingestion tạo thành một sổ sự kiện bất biến. Các cột:

| Cột | Ý nghĩa |
|---|---|
| `event_id` | Mã sự kiện duy nhất |
| `ingest_seq` | Vị trí nạp dùng để chọn cửa sổ đọc |
| `subscription_id` | Khóa thuê bao, không null |
| `source_version` | Phiên bản có thứ tự tăng theo từng thuê bao |
| `operation` | `upsert` hoặc `delete` |
| `monthly_fee_vnd` | Phí tháng, đơn vị đồng Việt Nam; null với delete |

Các điều kiện bắt buộc của fixture:

1. Sự kiện bất biến sau khi được công bố; `event_id` và `ingest_seq` duy nhất.
2. Mỗi cặp `subscription_id, source_version` chỉ có một sự kiện chuẩn hóa. Bản sao giao nhận được chuẩn hóa upstream, không đưa thành hai sự kiện mâu thuẫn.
3. `source_version` là số nguyên không null và xác định bản mới hơn **trong cùng thuê bao**.
4. Upsert có phí không null, không âm; delete có phí null.
5. Một sự kiện upsert chứa đủ trạng thái cần lưu cho thuê bao, không chỉ một phần cột thay đổi.
6. Ingestion có cơ chế công bố mốc hoàn tất: khi cho phép đọc mọi `ingest_seq < U`, sẽ không thêm mới hoặc sửa một sự kiện phía dưới mốc U đó sau này.
7. Sổ nguồn giữ đủ lịch sử hoặc dữ liệu bootstrap để dựng lại trạng thái qua cutoff được yêu cầu.

Vị trí nạp và phiên bản nghiệp vụ là hai trật tự khác nhau. Một phiên bản nghiệp vụ cũ vẫn có thể đến với `ingest_seq` lớn hơn; model phải đọc nó nhưng không để nó làm lùi trạng thái.

Giả định thứ 6 không được bảo đảm chỉ bằng việc chạy `max(ingest_seq)` trên một bảng đang nạp dở. Nó phải đến từ hợp đồng ingestion như manifest/cutoff đã công bố.

### 5.2. Trạng thái trước batch

Bảng `subscription_state` đang có:

| subscription_id | source_version | is_deleted | monthly_fee_vnd | last_ingest_seq | source_event_id |
|---|---:|---|---:|---:|---|
| S1 | 3 | false | 100000 | 100 | E100 |
| S2 | 2 | false | 50000 | 101 | E101 |
| S3 | 1 | false | 20000 | 102 | E102 |

Ba dòng này tương ứng với ba sự kiện upsert gốc trong lịch sử, có cùng id/version/fee/seq/event_id như bảng. Không có sự kiện nào khác dưới cutoff 200 trong fixture.

Trạng thái được xác nhận đã xử lý tới mốc ngoài `next_ingest_seq = 200`, nghĩa là phạm vi nhỏ hơn 200 của nguồn đã được xem xét. Tổng phí của ba thuê bao đang hoạt động là **170000 đồng/tháng**.

Giữa các vị trí 102 và 200 không có sự kiện trong fixture. Số thứ tự không cần xuất hiện liên tục, nhưng không được nạp bù phía dưới một mốc đã cam kết hoàn tất.

### 5.3. Batch B17: cửa sổ [200, 206)

Ingestion đã công bố đủ sáu sự kiện và cho phép cutoff 206:

| ingest_seq | event_id | subscription_id | source_version | operation | monthly_fee_vnd |
|---:|---|---|---:|---|---:|
| 200 | E200 | S1 | 4 | upsert | 120000 |
| 201 | E201 | S2 | 3 | upsert | 60000 |
| 202 | E202 | S4 | 1 | upsert | 30000 |
| 203 | E203 | S2 | 4 | delete | null |
| 204 | E204 | S1 | 2 | upsert | 90000 |
| 205 | E205 | S4 | 2 | upsert | 35000 |

Có 6 sự kiện nhưng chỉ 3 khóa bị tác động: S1, S2 và S4.

- S1 phải lấy version 4, không lấy dòng đến sau ở seq 204 vì nó là version 2.
- S2 phải kết thúc bằng tombstone version 4.
- S4 phải lấy version 2.
- S3 không xuất hiện trong batch, nên phải được giữ nguyên.

### 5.4. Kết quả mong đợi

Sau batch, bảng trạng thái phải là:

| subscription_id | source_version | is_deleted | monthly_fee_vnd | last_ingest_seq | source_event_id |
|---|---:|---|---:|---:|---|
| S1 | 4 | false | 120000 | 200 | E200 |
| S2 | 4 | true | null | 203 | E203 |
| S3 | 1 | false | 20000 | 102 | E102 |
| S4 | 2 | false | 35000 | 205 | E205 |

Bảng trạng thái có **4 dòng**, trong đó **3 thuê bao live**, tổng phí live là **175000 đồng/tháng**. Sáu sự kiện đầu vào, ba khóa cập nhật và bốn dòng trạng thái là ba cách đếm khác nhau.

Tombstone được giữ để biết S2 đã bị xóa ở version 4. Một view dành cho người sử dụng có thể lọc `is_deleted = false` để chỉ trả các thuê bao còn hoạt động.

## 6. Model SQL cho PostgreSQL

### 6.1. Khai báo nguồn

Trong dự án thực hành, source có thể khai báo:

```yaml
version: 2

sources:
  - name: billing
    schema: landing_billing
    tables:
      - name: subscription_events
```

Nguồn vật lý được giả định là `landing_billing.subscription_events` trong database mà profile kết nối. Việc tạo/nạp nguồn thuộc ingestion; source YAML không tự tạo sổ sự kiện.

### 6.2. Các biến cửa sổ là dữ liệu điều phối

Model dùng:

- `through_ingest_seq`: cutoff trên, không bao gồm giá trị này.
- `from_ingest_seq`: mốc dưới, có bao gồm; chỉ cần khi model thực sự chạy incremental.

Hai biến phải là số nguyên không âm. Điều phối chỉ đưa vào cutoff đã được ingestion xác nhận hoàn tất. Mốc dưới đến từ trạng thái điều phối đã chấp nhận của chính model/phạm vi nguồn, không lấy từ biến toàn cục dùng chung mọi pipeline.

Mỗi model đích chỉ có một writer tại một thời điểm trong thiết kế mẫu. Không chạy hai khoảng ghi chồng nhau hoặc full refresh đồng thời với incremental trên cùng bảng.

### 6.3. Nội dung subscription_state.sql

```sql
{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='subscription_id',
        on_schema_change='fail'
    )
}}

{% set through_seq = var('through_ingest_seq') %}

{% if through_seq is not integer %}
    {{ exceptions.raise_compiler_error(
        "through_ingest_seq must be an integer"
    ) }}
{% endif %}

{% if through_seq < 0 %}
    {{ exceptions.raise_compiler_error(
        "through_ingest_seq must be non-negative"
    ) }}
{% endif %}

{% if is_incremental() %}
    {% set from_seq = var('from_ingest_seq') %}

    {% if from_seq is not integer %}
        {{ exceptions.raise_compiler_error(
            "from_ingest_seq must be an integer"
        ) }}
    {% endif %}

    {% if from_seq < 0 or from_seq > through_seq %}
        {{ exceptions.raise_compiler_error(
            "invalid incremental window"
        ) }}
    {% endif %}
{% endif %}

with source_rows as (
    select
        event_id,
        ingest_seq,
        subscription_id,
        source_version,
        operation,
        monthly_fee_vnd
    from {{ source('billing', 'subscription_events') }}
    where ingest_seq < {{ through_seq }}

    {% if is_incremental() %}
      and ingest_seq >= {{ from_seq }}
    {% endif %}
),

ranked as (
    select
        event_id,
        ingest_seq,
        subscription_id,
        source_version,
        operation,
        monthly_fee_vnd,
        row_number() over (
            partition by subscription_id
            order by source_version desc, ingest_seq desc
        ) as version_rank
    from source_rows
),

latest_in_scope as (
    select
        subscription_id,
        source_version,
        operation = 'delete' as is_deleted,
        monthly_fee_vnd,
        ingest_seq as last_ingest_seq,
        event_id as source_event_id
    from ranked
    where version_rank = 1
),

accepted as (
    select
        s.subscription_id,
        s.source_version,
        s.is_deleted,
        s.monthly_fee_vnd,
        s.last_ingest_seq,
        s.source_event_id
    from latest_in_scope as s

    {% if is_incremental() %}
    left join {{ this }} as t
        on t.subscription_id = s.subscription_id
    where t.subscription_id is null
       or s.source_version > t.source_version
    {% endif %}
)

select
    subscription_id,
    source_version,
    is_deleted,
    monthly_fee_vnd,
    last_ingest_seq,
    source_event_id
from accepted
```

Đây là SQL theo PostgreSQL cùng Jinja/dbt. Điều kiện kiểu `integer` chặn đưa chuỗi hoặc biểu thức tùy ý vào vị trí số của SQL; các biến được truyền bằng số nguyên YAML/JSON.

Code không tự thực hiện tất cả kiểm tra hợp đồng nguồn. Những điều kiện không null, miền operation, khóa duy nhất và phiên bản không mâu thuẫn phải được kiểm tra trước bước ghi bằng quy trình chất lượng đã nêu, không lặng lẽ trông chờ row_number sửa dữ liệu sai.

### 6.4. Từng lớp có một nhiệm vụ

| CTE | Nhiệm vụ |
|---|---|
| `source_rows` | Chọn đúng phạm vi đã công bố |
| `ranked` | Xếp theo phiên bản nguồn của từng thuê bao |
| `latest_in_scope` | Chỉ giữ một trạng thái/khóa trong phạm vi đọc |
| `accepted` | Không cho phiên bản cũ hoặc replay bằng version làm lùi đích |
| SELECT cuối | Trả tập delta trạng thái cho materialization |

Với batch B17, latest_in_scope trả S1 v4, S2 v4 delete và S4 v2. Cả ba mới hơn trạng thái tương ứng hoặc chưa có trong đích, nên accepted có 3 dòng.

Materialization thay các khóa S1/S2/S4 theo strategy được cấu hình. S3 không có trong delta, vì vậy giữ nguyên. Đây là thay theo khóa của delta, không phải thay toàn bộ bảng bằng ba dòng SELECT.

## 7. Chạy lần đầu, incremental và replay

### 7.1. Khởi tạo trạng thái tới cutoff 200

Khi chưa có bảng `subscription_state`, lệnh thực hành có thể là:

```bash
dbt build --select "subscription_state" --vars "{through_ingest_seq: 200}"
```

`is_incremental()` là false, nên không cần biến mốc dưới và không đọc `this`. Model đọc mọi sự kiện đã có với `ingest_seq < 200` rồi chọn version cao nhất theo thuê bao.

Với lịch sử bootstrap đã cho, kết quả là ba dòng S1/S2/S3 của trạng thái ban đầu. Lệnh không khẳng định một bảng nguồn bị cắt mất lịch sử có thể tự khôi phục đầy đủ.

Các câu lệnh ở đây là hướng dẫn chạy trong môi trường thực hành đã cấu hình; bài không tuyên bố đã chạy chúng trên một warehouse thật.

### 7.2. Áp dụng batch B17

Khi bảng đã có:

```bash
dbt build --select "subscription_state" --vars "{from_ingest_seq: 200, through_ingest_seq: 206}"
```

Cửa sổ dưới bao gồm 200, trên không bao gồm 206. Mọi sự kiện trong batch đã được công bố trước khi job bắt đầu và không thay đổi trong lúc xử lý.

Sau khi model cùng các kiểm tra chấp nhận đã đạt, điều phối có thể ghi mốc tiếp theo là 206 theo giao thức quản lý của nó. Model SQL trong bài không tự cập nhật một bảng checkpoint bên ngoài.

Nếu build lỗi, không tự nhảy mốc chỉ vì quan sát thấy một phần dữ liệu ở đích. Cần xác định trạng thái ghi và khả năng replay.

### 7.3. Chạy lại cùng batch

Nếu chạy lại [200,206) sau khi đã áp dụng thành công:

- ranked vẫn chọn S1 v4, S2 v4 và S4 v2.
- Phiên bản ứng viên bằng phiên bản đã có.
- accepted không có dòng mới cần áp dụng.
- Trạng thái đích giữ nguyên.

Tính lặp lại được trong ví dụ dựa trên nguồn bất biến, canonical event, so phiên bản và single writer. Nó không phải một thuộc tính tự động của mọi model có cấu hình incremental.

Một tác động ngoài database như gửi thông báo trong hook vẫn có thể bị lặp khi chạy lại. Idempotency của trạng thái bảng không tự bao phủ mọi side effect của job.

### 7.4. Batch đã được đọc nhưng không làm đổi dòng nào

Sau B17, giả sử batch B18 là [206,208):

| ingest_seq | event_id | subscription_id | source_version | operation | monthly_fee_vnd |
|---:|---|---|---:|---|---:|
| 206 | E206 | S1 | 1 | upsert | 80000 |
| 207 | E207 | S2 | 1 | upsert | 40000 |

Đây là hai phiên bản cũ chưa xuất hiện trước đó trong sổ chuẩn hóa. Chúng đến muộn, không vi phạm điều kiện một sự kiện cho một cặp thuê bao/version.

Cả hai đều bị accepted loại vì không mới hơn trạng thái hiện tại. Sau khi đọc và chấp nhận batch, checkpoint điều phối có thể tiến đến 208 nhưng `max(last_ingest_seq)` trong bảng đích vẫn là 205.

Ví dụ này chứng minh không thể lấy max vị trí trên bảng trạng thái để đại diện đầy đủ “đã đọc hết đầu vào đến đâu”.

### 7.5. Cùng version nhưng nội dung khác phải bị coi là lỗi hợp đồng

Nếu một sự kiện mới khai S1 version 4 nhưng phí 130000, trong khi E200 đã xác định version đó là 120000, không có cơ sở để chọn “dòng nạp sau” làm sự thật mà không có chính sách nguồn.

Fixture yêu cầu loại mâu thuẫn này trước khi ghi. Nếu chỉ dùng điều kiện `s.source_version > t.source_version`, sự kiện mâu thuẫn version bằng nhau có thể bị bỏ qua mà không báo; đó là lý do preflight chất lượng không được bỏ.

Nguồn thay hệ thống, tái sử dụng ID hoặc reset version cần thêm generation/namespace và kế hoạch khởi tạo lại phù hợp. Không so các version từ hai hệ thứ tự độc lập như thể chúng thuộc cùng một chuỗi.

## 8. So sánh strategy theo ý nghĩa của đầu ra

### 8.1. Append cho dữ liệu bất biến phù hợp với grain sự kiện

Append thêm những dòng SELECT trả ra. Nó có thể phù hợp với một bảng sự kiện đã được chọn đúng phạm vi và có cơ chế chống trùng/ghi lại phù hợp.

Nhưng nếu dùng append cho bảng trạng thái của fixture, S1 và S2 có thể tồn tại nhiều dòng sau batch. Tổng phí và số thuê bao sẽ phụ thuộc cách người đọc tự lọc phiên bản.

Ngay cả bảng sự kiện cũng cần xử lý replay. Đọc lại cùng phạm vi rồi append không tự loại event đã có chỉ vì `event_id` có trong dữ liệu. Khóa, constraint hoặc cơ chế ghi cần được thiết kế và kiểm tra theo adapter.

Không chọn append chỉ vì nguồn là event log; cần xem grain đích muốn giữ event hay muốn giữ current state.

### 8.2. Merge cần đầu vào một dòng/khóa và chính sách phiên bản

Merge thường phù hợp với đầu ra upsert theo khóa khi adapter/nền tảng hỗ trợ.

Một cấu hình minh họa:

```jinja
{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='subscription_id'
    )
}}
```

Đoạn này chưa phải toàn bộ thiết kế. Nó không tự:

- Chọn version lớn nhất khi batch có nhiều sự kiện/khóa.
- Ngăn một bản cũ ghi đè bản mới.
- Xác định tombstone cần giữ hay cần DELETE vật lý.
- Kiểm chứng khóa không null/không trùng.
- Khôi phục các cột bị thiếu trong một payload cập nhật từng phần.

Khi chuyển model mẫu sang merge, vẫn cần logic chuẩn hóa, deduplicate và bảo vệ phiên bản. Các cấu hình chỉ cập nhật một số cột, điều kiện match nâng cao hoặc hành vi delete phải theo adapter và phiên bản cụ thể.

Một standard merge upsert không tự xóa mọi dòng đích không xuất hiện trong delta. “Không có trong batch” có nghĩa không có thay đổi được chọn, không có nghĩa đối tượng đã bị xóa.

### 8.3. Delete+insert thay theo khóa có trong delta

Trong thiết kế mẫu, delete+insert dùng các khóa của tập ứng viên được chấp nhận để thay trạng thái tương ứng. Với B17, các khóa đó là S1/S2/S4; S3 không bị tác động.

Nếu lỡ viết một hook xóa toàn bộ bảng rồi chỉ insert delta ba dòng, sẽ mất S3. Đó là thay toàn bộ phạm vi bằng một tập không đầy đủ, khác với ý nghĩa thay theo khóa.

Cũng không được đưa nhiều dòng/khóa vào tập insert rồi coi việc đã delete bản cũ là đủ. Bản thân tập mới vẫn có thể chứa trùng.

Phạm vi transaction, staging và rollback phải được xác minh trên bộ adapter/database đang dùng. Không giả định hai thao tác độc lập ở mọi nền tảng đều là một commit nguyên tử chỉ vì tên strategy giống nhau.

### 8.4. Insert overwrite cần ảnh cuối đầy đủ của phạm vi thay

Giả sử một bảng báo cáo được partition theo ngày và hôm nay cần thay partition ngày 10. Nếu partition đang có 100 dòng nhưng SELECT chỉ trả 3 dòng thay đổi, thay cả partition bằng ba dòng đó sẽ mất 97 dòng không thay đổi.

Hợp đồng đúng cho chiến lược thay partition là:

1. Xác định tập partition cần thay.
2. Tính lại **đầy đủ ảnh cuối** cho mỗi partition trong tập đó.
3. Dùng cơ chế overwrite phù hợp để thay đúng phạm vi.

Đối với BigQuery, tài liệu dbt mô tả insert_overwrite thay toàn partition và có cách xác định partition động hoặc tĩnh. Không dùng `unique_key` của upsert để suy rằng chiến lược này chỉ thay từng khóa. [Cấu hình incremental BigQuery](https://docs.getdbt.com/reference/resource-configs/bigquery-configs).

Hai trường hợp cần xử lý rõ:

- Một bản ghi chuyển ngày/partition: phải làm sạch trạng thái cũ và tạo trạng thái mới ở các phạm vi liên quan, không chỉ thêm vào partition mới.
- Một partition sau tính lại có 0 dòng: nếu chỉ suy partition cần thay từ những dòng đầu ra, partition rỗng có thể không xuất hiện trong tập suy ra. Phải có cách chỉ định/phản ánh phạm vi cần làm rỗng theo khả năng adapter.

Đừng nhầm “SELECT trả 0 dòng” với “engine đã xóa đúng partition cũ”.

### 8.5. Spark/lakehouse cần kiểm tra table format và catalog

Cùng dùng Spark không có nghĩa mọi bảng đều hỗ trợ cùng một đường ghi. Một bảng file định dạng đơn giản, bảng Delta, Iceberg hoặc Hudi có thể khác khả năng update/merge/overwrite cùng điều kiện runtime/catalog.

Tài liệu dbt-spark mô tả những điều kiện theo định dạng và strategy; đây là cấu hình cần đọc cùng hạ tầng thực tế. [Tài liệu incremental trên Spark](https://docs.getdbt.com/reference/resource-configs/spark-configs).

Không chuyển model PostgreSQL sang Spark chỉ bằng đổi tên strategy. Cần kiểm tra kiểu dữ liệu, cú pháp, cách tạo bảng tạm, tên Relation, format, commit và quyền storage/catalog.

Commit nguyên tử của một bảng lakehouse cũng không tự tạo một snapshot chung cho nhiều model dbt. Nếu một báo cáo cần cùng thế hệ của nhiều bảng, phải có cơ chế phối hợp/công bố tương ứng.

### 8.6. Microbatch phù hợp với khoảng thời gian có thể xử lý lại

Microbatch của dbt chia model thành các batch theo `event_time` và cấu hình thời gian. Hỗ trợ của adapter cùng cấu hình upstream quyết định cách giới hạn dữ liệu và thực hiện từng batch. [Tài liệu microbatch incremental](https://docs.getdbt.com/docs/build/incremental-microbatch).

Nó phù hợp để xem xét khi:

- Dữ liệu có trục thời gian đáng tin cậy.
- Có thể xác định cách tính lại một khoảng độc lập.
- Có chính sách xử lý sự kiện đến muộn/backfill.
- Grain và quan hệ upstream không làm kết quả một batch phụ thuộc ngầm vào toàn bộ lịch sử không được đọc.

Không dùng microbatch như một từ đồng nghĩa với “chạy job thường xuyên”. Model trạng thái hiện tại theo thuê bao của fixture có phiên bản đến muộn và tombstone; nếu chuyển sang xử lý theo ngày, vẫn cần chứng minh một batch ngày biết đủ trạng thái để không làm lùi các khóa đã có.

## 9. Bộ lọc incremental phải bao phủ mọi thay đổi có ảnh hưởng

### 9.1. created_at thường không phát hiện cập nhật đối tượng cũ

Nếu thuê bao tạo từ đầu năm nhưng đổi phí hôm nay, lọc theo ngày tạo trong hai ngày gần nhất có thể bỏ sót nó. Cần tín hiệu cập nhật hoặc event log tương ứng với thay đổi, không chỉ ngày sinh của đối tượng.

Tương tự, một tombstone không có đầy đủ các cột ngày/phí như upsert có thể bị bộ lọc nghiệp vụ loại mất nếu đặt điều kiện chưa đúng.

### 9.2. Dấu > và >= không thay cho chính sách đến muộn

Một mẫu thường gặp là lấy `updated_at >= max(updated_at)` của đích. Dấu `>=` có thể giúp đọc lại nhóm cùng timestamp ở biên, nhưng chỉ hữu ích khi chiến lược ghi và dedup chịu được đọc lại.

Nếu bản ghi đến muộn với updated_at nhỏ hơn max, nó vẫn bị bỏ. Có thể dùng lookback, chẳng hạn đọc lại một khoảng phía trước watermark, nhưng lookback hữu hạn chỉ bao phủ độ trễ trong cửa sổ đó.

Cần nêu rõ giới hạn độ trễ và cách bắt bù dữ liệu ngoài cửa sổ, thay vì gọi một lookback tùy ý là bảo đảm không mất cập nhật.

Fixture dùng vị trí nạp đã công bố để thu đủ sự kiện đến muộn, rồi dùng source_version để chọn trạng thái. Nó cần hợp đồng ingestion mạnh tương ứng; nếu nguồn không cung cấp hợp đồng đó, phải thiết kế cách đọc và kiểm tra khác.

### 9.3. Join làm phạm vi ảnh hưởng rộng hơn dòng mới của bảng chính

Giả sử model tổng hợp thuê bao join bảng phân nhóm khách hàng. Hôm nay một khách hàng đổi nhóm nhưng bản ghi thuê bao không đổi.

Nếu chỉ lọc thuê bao mới, các thuê bao cũ của khách hàng đó có thể không được tính lại theo nhóm mới. Cần xác định:

- Kết quả theo nhóm hiện tại hay nhóm tại thời điểm phát sinh?
- Có cần đưa các khóa bị tác động bởi thay đổi dimension vào phạm vi?
- Có dùng lịch sử dimension và join theo hiệu lực không?
- Phạm vi cập nhật lại nào đủ cho downstream?

Incremental hóa một câu SELECT có join không thể chỉ thêm WHERE ở một bảng rồi bỏ qua những đầu vào khác.

### 9.4. Aggregate cần tính lại grain đích hoặc thiết kế phép cộng bù

Nếu batch chỉ có 2 giao dịch mới của một ngày, `sum(amount)` trên batch chỉ là tổng 2 giao dịch đó. Dùng merge để ghi đè tổng ngày bằng con số này sẽ làm mất đóng góp của các giao dịch cũ.

Có hai hướng khác nhau:

- Tính lại tổng đầy đủ cho ngày/khóa tổng hợp bị ảnh hưởng.
- Thiết kế phép delta cộng/trừ có thông tin trước/sau, xử lý replay và idempotency phù hợp.

Không dùng ngầm hướng thứ hai khi SQL chỉ thể hiện hướng thứ nhất trên một tập đầu vào bị cắt.

Fixture trạng thái thuê bao không cộng dồn phí từ các event. Nó chọn ảnh trạng thái đầy đủ mới nhất, rồi tổng live được tính từ bảng trạng thái cuối.

## 10. Tối ưu chi phí mà vẫn giữ đúng điều kiện khớp

### 10.1. Lọc nguồn và giới hạn quét đích là hai việc khác nhau

Điều kiện trong `source_rows` giảm phạm vi đầu vào đọc từ nguồn. Một cấu hình như `incremental_predicates` có thể tác động phần quét/khớp trên bảng đích theo cơ chế adapter.

Những predicate ở phần match không chỉ là một gợi ý hiệu năng vô hại. Nếu khiến dòng đích đang tồn tại không còn được nhìn thấy để khớp, model có thể thêm một dòng trùng hoặc không thay được dòng cần thay.

Ví dụ: đích có thuê bao S1 lưu từ tháng trước; source hôm nay có thay đổi S1. Nếu điều kiện match chỉ cho nhìn dòng đích trong 7 ngày gần đây, S1 cũ có thể nằm ngoài phạm vi khớp. Khóa có tồn tại nhưng điều kiện đầy đủ vẫn không match.

Trước khi dùng predicate như vậy, phải chứng minh mọi khóa của batch cần cập nhật đều có dòng đích nằm trong phạm vi đó hoặc có chiến lược xử lý khác. Không tối ưu bằng cách loại bỏ những dòng đích mà logic cần nhận diện.

### 10.2. Đánh giá cả ba chi phí

Một incremental run có thể tốn ở:

1. Đọc nguồn và biến đổi.
2. Tra cứu/khớp trạng thái đích.
3. Ghi lại bảng, partition hoặc file.

Giảm số dòng SELECT chưa chắc giảm tổng chi phí nếu merge phải quét đích rất lớn hoặc overwrite tạo lại nhiều file. Với PostgreSQL có thể cần chỉ mục phù hợp; với kho phân tán/lakehouse có thể cần partition, clustering hoặc tổ chức file theo khả năng nền tảng.

Đo chi phí trên dữ liệu đại diện và giữ các kiểm tra đúng đắn. Không đánh giá incremental chỉ bằng việc lần chạy đầu thử nhanh với vài dòng fixture.

## 11. Schema change, thay logic và full refresh

### 11.1. Thêm cột không tự tính lại lịch sử

Các lựa chọn `on_schema_change` như fail, thêm cột mới hoặc đồng bộ cột có hành vi riêng theo adapter. Việc thêm một cột vật lý không tự backfill giá trị đúng cho tất cả dòng cũ. [Tài liệu xử lý schema change](https://docs.getdbt.com/docs/build/incremental-models#what-if-the-columns-of-my-incremental-model-change).

Fixture dùng `on_schema_change='fail'` để một khác biệt cột không bị tự chấp nhận ngoài kế hoạch. Đây không phải yêu cầu duy nhất cho mọi dự án; đó là một lựa chọn giúp bài thực hành có cấu trúc ổn định.

Nếu thêm `plan_type` vào trạng thái thuê bao, cần quyết định dữ liệu lịch sử lấy từ đâu và xử lý các thuê bao không xuất hiện trong batch mới thế nào. Thêm cột mới rồi chỉ xử lý thuê bao thay đổi gần đây có thể để nhiều dòng cũ không có giá trị.

### 11.2. Đổi công thức nhưng giữ nguyên schema vẫn có thể cần rebuild

Giả sử SQL đổi cách chuẩn hóa phí nhưng tên và kiểu cột giữ nguyên. Schema-change check có thể không thấy khác biệt nào. Những dòng không nằm trong batch tiếp theo vẫn giữ kết quả theo công thức cũ.

Cần xác định phạm vi backfill:

- Chỉ một số khóa/partition chịu ảnh hưởng?
- Có thể tính lại từ nguồn đầy đủ không?
- Có cần tạo bảng mới, đối chiếu rồi chuyển người đọc không?
- Downstream nào cần làm mới theo dữ liệu đã sửa?

Không dùng `on_schema_change` để thay thế kế hoạch thay đổi logic.

### 11.3. Full refresh chỉ đúng khi nhánh đầy đủ thực sự đầy đủ

Với fixture, để xây lại trạng thái tới cutoff 206:

```bash
dbt build --full-refresh --select "subscription_state" --vars "{through_ingest_seq: 206}"
```

Nhánh không incremental đọc mọi sự kiện nhỏ hơn 206, xếp version theo thuê bao và dựng lại bốn dòng kết quả mong đợi. Không dùng mốc dưới 200 để cắt lịch sử ở lần rebuild.

Nếu nguồn chỉ còn batch B17 sau khi bị xóa lịch sử, full refresh sẽ không thấy S3. Cần nguồn bootstrap, snapshot có phiên bản/tombstone hoặc một kế hoạch khôi phục phù hợp; không thể tạo lại dữ liệu đã không còn đầu vào chỉ bằng một cờ.

Nếu cấu hình `full_refresh` ở project/model có thể ghi đè hành vi của cờ dòng lệnh, phải kiểm tra cấu hình có hiệu lực. Cũng cần hiểu phạm vi selector: thêm `+` có thể đưa nhiều downstream incremental vào lần full refresh và làm tăng đáng kể công việc.

### 11.4. Full refresh và incremental không được ghi đồng thời trong thiết kế mẫu

Một full refresh có thể thay toàn bộ Relation trong khi incremental đang đọc `this` hoặc áp dụng delta. Fixture không thiết kế khả năng phối hợp hai writer kiểu đó.

Điều phối phải bảo đảm một writer cho đích, khóa phạm vi chạy theo model/môi trường và ngăn các job dùng cửa sổ không hợp lệ. Khi lỗi khiến không rõ writer cũ còn chạy hay không, không chỉ khởi động một writer mới rồi giả định không có cạnh tranh.

Với một hệ thống cần nhiều writer, phải có thiết kế cạnh tranh được nền tảng hỗ trợ, điều kiện phiên bản ở điểm ghi hoặc giao thức tương ứng. Kiểm tra version bằng SELECT trước khi ghi không tự chống mọi race nếu hai job có thể đọc cùng trạng thái cũ.

## 12. Kiểm chứng model trước khi chấp nhận một batch

### 12.1. Kiểm tra hợp đồng nguồn trước khi ghi

Các kiểm tra bắt buộc cho fixture:

| Kiểm tra | Mục tiêu |
|---|---|
| Event ID/vị trí nạp duy nhất | Nhận diện sự kiện và cửa sổ ổn định |
| Khóa thuê bao/version không null | Có thể nhóm và so trạng thái |
| Không trùng cặp thuê bao/version | Không có hai sự thật cho một phiên bản |
| Operation hợp lệ | Không biến một thao tác không biết thành live |
| Phí phù hợp operation | Upsert có phí hợp lệ; delete có null |
| Cutoff đã công bố, cửa sổ không bỏ khoảng | Không bỏ mất thay đổi |
| Source generation/định danh ổn định | Không so nhầm hai chuỗi version |
| Đích không trùng khóa/version null | Điều kiện so với this có ý nghĩa |

Ví dụ truy vấn tìm cặp phiên bản bị trùng trong phạm vi lịch sử đã công bố:

```sql
select
    subscription_id,
    source_version,
    count(*) as event_count
from {{ source('billing', 'subscription_events') }}
where ingest_seq < {{ var('through_ingest_seq') }}
group by
    subscription_id,
    source_version
having count(*) > 1
```

Đây là truy vấn kiểm tra có thể dùng trong analysis/test của dự án thực hành; biến cutoff vẫn phải được kiểm tra kiểu và công bố đúng như hợp đồng. Truy vấn phải trả 0 dòng. Nếu trả dữ liệu, không tiếp tục model trạng thái chỉ để row_number chọn một dòng tùy tiện.

Các kiểm tra để chặn dữ liệu sai phải được điều phối như cổng trước bước ghi. Không giả định chỉ cần đặt một data test bất kỳ trong project là nó luôn chạy trước mọi materialization liên quan.

### 12.2. Kiểm tra khóa và cột bắt buộc của bảng đích

Một properties YAML cho model:

```yaml
version: 2

models:
  - name: subscription_state
    description: Một dòng cho mỗi thuê bao, gồm cả tombstone mới nhất.
    columns:
      - name: subscription_id
        data_tests:
          - not_null
          - unique
      - name: source_version
        data_tests:
          - not_null
      - name: is_deleted
        data_tests:
          - not_null
      - name: last_ingest_seq
        data_tests:
          - not_null
      - name: source_event_id
        data_tests:
          - not_null
```

Thêm quy tắc trạng thái/phí bằng một singular data test có thể viết:

```sql
select *
from {{ ref('subscription_state') }}
where
    (is_deleted and monthly_fee_vnd is not null)
    or
    (
        not is_deleted
        and (monthly_fee_vnd is null or monthly_fee_vnd < 0)
    )
```

Test phải trả 0 dòng. Kiểm tra not_null cho `is_deleted` vẫn cần thiết, vì biểu thức boolean với null không tự làm mọi trường hợp đó xuất hiện trong truy vấn lỗi.

Các test này không xác nhận mọi điều kiện nguồn hoặc completeness; chúng kiểm tra những giả định cụ thể đã nêu.

### 12.3. Đối chiếu định lượng fixture

Sau B17:

```sql
select
    count(*) as state_row_count,
    sum(case when not is_deleted then 1 else 0 end)
        as live_subscription_count,
    sum(
        case when not is_deleted
             then monthly_fee_vnd
             else 0
        end
    ) as live_monthly_fee_vnd
from {{ ref('subscription_state') }}
```

Kết quả mong đợi:

```text
state_row_count        = 4
live_subscription_count = 3
live_monthly_fee_vnd    = 175000
```

Cần đối chiếu từng khóa với bảng kết quả mong đợi, vì tổng đúng chưa chứng minh phân bổ đúng. Chẳng hạn tăng nhầm một thuê bao và giảm nhầm một thuê bao cùng số tiền có thể giữ nguyên tổng.

Các con số là oracle của fixture, không phải ngưỡng cố định cho dữ liệu production.

### 12.4. Kiểm tra nhánh đầy đủ so với nhánh incremental

Trên hai schema thử nghiệm có cùng nguồn bất biến và cutoff:

- Schema thứ nhất khởi tạo tới 200 rồi áp dụng [200,206).
- Schema thứ hai rebuild từ toàn lịch sử tới 206.

So kết quả theo `subscription_id` và toàn bộ cột trạng thái. Với fixture đã chuẩn hóa, hai đường phải bằng nhau.

Đây là một kiểm chứng có giá trị vì nó thử hành vi trạng thái qua các lần chạy, không chỉ lặp lại một biểu thức SQL trên cùng một tập đầu vào.

Không chạy full refresh lên bảng production đang phục vụ chỉ để làm phép so này. Dùng vùng thử nghiệm hoặc kế hoạch rebuild/công bố đã được thiết kế.

### 12.5. Test sau build không tự rollback dữ liệu đã commit

Một model có thể đã được ghi rồi data test phía sau mới thất bại. Không suy rằng toàn bộ dữ liệu đích tự quay về trước batch khi lệnh build báo thất bại.

Cần xác định:

- Adapter đã commit đến đâu?
- Có Relation nào đã thay đổi?
- Checkpoint điều phối đã tiến chưa?
- Người đọc có được nhìn thấy trạng thái chưa chấp nhận không?
- Có thể replay an toàn hay cần phục hồi/correction?

Nếu yêu cầu chỉ công bố khi nhiều model cùng đạt kiểm tra, cần một giao thức publication hoặc cơ chế nền tảng tương ứng. Incremental materialization của một model không tự đáp ứng một transaction bao trùm mọi model, tests và checkpoint ngoài hệ thống.

## 13. Bộ trường hợp kiểm tra tối thiểu

| Tình huống | Kỳ vọng của thiết kế mẫu |
|---|---|
| Lần đầu chưa có đích | Nhánh đầy đủ tạo được trạng thái tới cutoff |
| Batch chỉ có khóa mới | Thêm đúng một dòng trạng thái/khóa |
| Cập nhật khóa cũ | Thay đúng phiên bản, không thêm bản live trùng |
| Nhiều phiên bản/khóa trong batch | Chọn version lớn nhất, không chọn theo thứ tự nạp đơn thuần |
| Version cũ đến muộn | Đọc được sự kiện nhưng không làm lùi trạng thái |
| Tombstone mới | Giữ marker mới nhất, loại khỏi view live |
| Upsert cũ sau tombstone | Không hồi sinh thuê bao |
| Replay cùng cửa sổ | Trạng thái và các cột canonical không đổi |
| Batch không có ứng viên mới | Đích không đổi, điều phối vẫn ghi nhận đã đọc nếu batch được chấp nhận |
| Null/trùng khóa hoặc version mâu thuẫn | Bị chặn bởi kiểm tra hợp đồng trước ghi |
| Schema thay đổi ngoài kế hoạch | Báo lỗi theo cấu hình fail và xử lý bằng kế hoạch migration |
| Mất phản hồi ở gần commit | Xác minh trạng thái, replay theo giao thức; không tự nhảy mốc |
| Hai writer cạnh tranh | Bị cơ chế điều phối ngăn trong thiết kế mẫu |

Một lỗi mạng gần commit không luôn có nghĩa database chưa ghi gì. Nếu không rõ kết quả, cần kiểm tra nguồn/đích và nhận diện run/cửa sổ; replay idempotent là một thành phần giúp phục hồi, không phải lý do bỏ qua việc theo dõi kết quả.

Trường hợp lỗi giữa delete và insert cần được thử trên môi trường kiểm tra theo transaction thực tế của adapter. Không khẳng định một lời gọi dbt duy nhất luôn làm mọi thao tác và hook ở mọi nền tảng cùng rollback.

## 14. Bài tập

Các bài tập dùng nguyên fixture thuê bao và những giả định đã nêu. Không áp dụng dữ liệu của bài học khác.

### Bài 1 — Xác định grain và strategy

Có hai đầu ra:

A. Bảng lưu mọi event với `event_id` duy nhất.

B. Bảng lưu trạng thái hiện tại của từng thuê bao, gồm tombstone.

1. Nêu grain và khóa của mỗi bảng.
2. Vì sao dùng `subscription_id` để thay dòng trong A có thể làm mất dữ liệu cần giữ?
3. Vì sao append tất cả event vào B không đáp ứng trực tiếp yêu cầu current state?
4. Nếu replay cùng cửa sổ vào A bằng append, cần lưu ý điều gì?

### Bài 2 — Tính batch B17

Từ sáu sự kiện [200,206):

1. Liệt kê dòng được chọn cuối cho mỗi khóa trong batch.
2. Giải thích tại sao E204 không thắng E200 dù ingest_seq lớn hơn.
3. Liệt kê toàn bộ bốn dòng bảng đích sau batch.
4. Tính số live và tổng phí live.
5. S3 không xuất hiện trong batch có bị xóa không? Vì sao?

### Bài 3 — Replay và checkpoint

Sau B17 thành công, chạy lại đúng [200,206):

1. accepted còn bao nhiêu dòng cần áp dụng?
2. Trạng thái đích có thay đổi không?
3. Với B18 [206,208) chỉ có S1 v1 và S2 v1, đích có thay đổi không?
4. Khi B18 được đọc/chấp nhận đầy đủ, checkpoint điều phối có thể là bao nhiêu?
5. Vì sao max(last_ingest_seq) trên đích không thay được checkpoint?

### Bài 4 — Tombstone và hồi sinh sai

Một người sửa SQL để loại `operation = 'delete'` trước khi xếp version, vì muốn bảng trạng thái “chỉ có dữ liệu đang hoạt động”.

1. Với S2 trong B17, thiết kế đó có thể chọn phiên bản nào?
2. Vì sao dữ liệu live có thể sai?
3. Nếu xóa vật lý S2 khỏi bảng trạng thái và không giữ version đã xóa ở đâu khác, một upsert S2 v1 đến sau có nguy cơ gì?
4. Nên lọc tombstone ở lớp nào trong thiết kế mẫu?

### Bài 5 — Chọn strategy theo adapter và phạm vi

A. Một nhóm chuyển từ PostgreSQL sang BigQuery và giữ nguyên `delete+insert` mà không đọc tài liệu adapter.

1. Thiếu bước xác minh nào?
2. Nếu chọn merge thay thế, có được bỏ dedup/version guard không?

B. Một bảng partition có 100 dòng trong ngày 10. Job chỉ trả 3 dòng thay đổi rồi dùng insert_overwrite cho cả partition ngày 10.

1. Điều gì có thể xảy ra với 97 dòng còn lại?
2. Phải thay đổi hợp đồng đầu ra như thế nào?
3. Nếu partition cuối cùng rỗng và tập partition được suy từ dòng kết quả, cần xử lý thêm điều gì?

### Bài 6 — Nguồn không đủ để full refresh

Sổ nguồn đã xóa mọi dữ liệu nhỏ hơn 200 và chỉ giữ batch B17. Một người chạy full refresh tới cutoff 206.

1. Có khôi phục được S3 không?
2. Vì sao cờ full refresh không giải quyết việc thiếu dữ liệu?
3. Cần loại đầu vào hoặc quy trình nào để rebuild đúng?
4. Với nguồn đầy đủ của fixture, nhánh full refresh có dùng mốc dưới 200 không?

### Bài 7 — Tối ưu sai điều kiện match

Một merge chỉ cho match dòng đích có ngày cập nhật trong 7 ngày gần nhất. S1 ở đích được cập nhật lần cuối 30 ngày trước; hôm nay có sự kiện mới của S1.

1. Dòng đích S1 có thể bị bỏ khỏi điều kiện match không?
2. Hậu quả có thể có là gì?
3. Cần chứng minh điều gì trước khi giới hạn phạm vi khớp?
4. Một bộ lọc nguồn đúng có tự làm predicate phía đích an toàn không?

### Bài 8 — Thiết kế kiểm chứng

Đề xuất các kiểm tra cho một incremental model trước khi đưa vào vận hành:

1. Nhánh đầu tiên và nhánh incremental.
2. Khóa, phiên bản và payload của nguồn.
3. Replay, late version và delete.
4. Kết quả incremental so với rebuild cùng cutoff.
5. Lỗi sau khi model ghi nhưng test thất bại.
6. Concurrency và ownership của checkpoint.
7. Chi phí đọc nguồn/khớp đích/ghi.

Phân biệt những kiểm tra phải chặn trước ghi với các kiểm tra dùng để chấp nhận và công bố kết quả sau build.

## 15. Hướng dẫn tự đối chiếu

### Đáp án bài 1

A có grain một dòng/event, khóa `event_id`. B có grain một dòng/thuê bao, khóa `subscription_id` trong phạm vi định danh đã giả định.

Dùng khóa thuê bao để thay dòng trong A sẽ ghi đè các event lịch sử của cùng thuê bao. Append mọi event vào B tạo nhiều dòng/thuê bao, chưa cho một bảng current state có grain đã yêu cầu.

Append vào A khi replay cần cơ chế tránh nạp event đã có hoặc một cơ chế ghi idempotent phù hợp. Việc cột event_id tồn tại trong SELECT không tự làm append bỏ trùng.

### Đáp án bài 2

Dòng cuối của ba khóa trong batch:

| Khóa | Event thắng | Version | Trạng thái/phí |
|---|---|---:|---|
| S1 | E200 | 4 | Live, 120000 |
| S2 | E203 | 4 | Deleted, null |
| S4 | E205 | 2 | Live, 35000 |

E204 là S1 version 2 nên cũ hơn version 4 của E200. Vị trí nạp dùng chọn phạm vi, không quyết định thứ tự phiên bản nghiệp vụ.

Đích gồm S1 v4 live 120000, S2 v4 deleted null, S3 v1 live 20000, S4 v2 live 35000. Các cột event/seq tương ứng là E200/200, E203/203, E102/102 và E205/205.

Có 3 live, tổng `120000 + 20000 + 35000 = 175000` đồng/tháng.

S3 được giữ vì delta chỉ thay những khóa có ứng viên được chấp nhận. Không xuất hiện trong batch không phải một tín hiệu delete.

### Đáp án bài 3

1. accepted có 0 dòng trong replay, vì version ứng viên bằng version đã có.
2. Trạng thái không đổi theo các giả định nguồn bất biến/canonical và single writer.
3. B18 không làm đổi đích: cả hai version 1 đều cũ hơn.
4. Checkpoint có thể tiến tới 208 sau khi batch và kiểm tra chấp nhận hoàn tất theo giao thức điều phối.
5. Bảng trạng thái vẫn có max(last_ingest_seq) bằng 205. Những vị trí 206–207 đã được xem xét nhưng không thắng phiên bản nào, nên không nằm trong metadata đích.

Checkpoint mô tả phạm vi đầu vào đã xử lý; last_ingest_seq mô tả sự kiện tạo ra trạng thái từng khóa. Hai đại lượng không có cùng ngữ nghĩa.

### Đáp án bài 4

Nếu loại delete trước khi xếp version, S2 có thể chọn E201 version 3 upsert 60000 thay vì E203 version 4 deleted. Thuê bao đáng lẽ đã bị xóa lại xuất hiện live.

Nếu xóa vật lý mọi dấu vết S2 và không giữ version xóa ở nơi khác, upsert cũ có thể được coi là khóa mới và làm hồi sinh dữ liệu. Tombstone/version ledger giúp nhận diện sự kiện cũ.

Trong thiết kế mẫu, bảng trạng thái giữ tombstone; lớp view phục vụ live mới lọc `is_deleted = false`. Việc giữ/xóa marker lâu dài phải đi cùng chính sách retention và bảo đảm không nhận lại phiên bản cũ vượt khả năng chống hồi sinh.

### Đáp án bài 5

A. Phải xác minh strategy được dbt-bigquery phiên bản đang dùng hỗ trợ, yêu cầu nền tảng, SQL được sinh và tính đúng của model sau chuyển đổi. Không dựa vào việc một tên strategy có ở adapter cũ.

Đổi sang merge không bỏ được dedup hoặc version guard. Merge không tự chọn phiên bản nghiệp vụ đúng cho nhiều dòng cùng khóa và không tự ngăn mọi cập nhật cũ.

B. Ghi đè partition bằng 3 dòng delta có thể làm mất 97 dòng không thay đổi. Đầu ra phải là ảnh cuối đầy đủ của partition được thay, không chỉ delta.

Nếu partition cuối rỗng, phải có cơ chế xác định phạm vi cần làm rỗng mà không chỉ dựa vào các partition hiện diện trong những dòng kết quả. Cách biểu diễn cụ thể phải theo adapter.

### Đáp án bài 6

Không thể khôi phục S3 từ B17 vì batch không chứa nó. Full refresh chỉ tính lại từ dữ liệu đọc được; không tạo lại thông tin đã không còn trong nguồn.

Cần lịch sử đầy đủ hoặc bootstrap/snapshot đủ trạng thái và version/tombstone, cùng cách áp dụng sự kiện phía sau bootstrap. Một kế hoạch phục hồi phải chứng minh nguồn đó bao phủ mọi khóa còn cần giữ.

Với nguồn đầy đủ của fixture, nhánh full refresh không dùng mốc dưới 200. Nó đọc toàn bộ `ingest_seq < 206` rồi lấy version cuối theo khóa.

### Đáp án bài 7

Predicate có thể khiến dòng đích S1 không được xét khớp dù khóa S1 tồn tại. Tùy SQL và constraint, có thể thêm dòng trùng, gặp lỗi hoặc không cập nhật đúng trạng thái.

Trước khi giới hạn match, phải chứng minh mọi khóa đầu vào cần cập nhật đều tìm thấy dòng đích đúng trong phạm vi được xét, hoặc thiết kế một đường xử lý khác bao phủ các khóa ngoài vùng.

Bộ lọc nguồn đúng không tự sửa một điều kiện match đích sai. Chúng tác động hai phía khác nhau của thao tác incremental.

### Đáp án bài 8

Một kế hoạch kiểm chứng phù hợp:

| Nhóm | Trường hợp cần có |
|---|---|
| Khởi tạo | Chưa có đích, nguồn đầy đủ tới cutoff, SQL nhánh false hợp lệ |
| Incremental | Insert mới, update khóa cũ, nhiều version/khóa, batch rỗng |
| Hợp đồng trước ghi | Khóa/version không null, event/cặp version duy nhất, operation và payload hợp lệ, cutoff hoàn tất |
| Thứ tự | Sự kiện đến muộn với version thấp không làm lùi đích |
| Delete | Tombstone thắng, upsert cũ không hồi sinh |
| Replay | Cùng cửa sổ không đổi kết quả canonical |
| Đối chiếu | Incremental bằng rebuild cùng mã, nguồn và cutoff |
| Sự cố | Mất phản hồi gần commit, lỗi materialization, lỗi test sau ghi |
| Cạnh tranh | Single writer được thực thi; không trùng full refresh/incremental |
| Checkpoint | Thuộc model/phạm vi nguồn đúng; không tiến do phỏng đoán hoặc max trên đích |
| Hiệu năng | Đọc nguồn, match đích và ghi được đo riêng trên dữ liệu đại diện |

Kiểm tra hợp đồng đầu vào và điều kiện cửa sổ phải chặn trước ghi. Kiểm tra khóa/giá trị đầu ra, so fixture hoặc đối chiếu dữ liệu sau build là cơ sở chấp nhận kết quả; nếu chúng thất bại, cần xử lý trạng thái đã ghi và cơ chế publication, không mặc định rollback tự động.

## 16. Bản ghi thiết kế trước khi triển khai

Một incremental model nên có một mô tả ngắn đủ để đồng đội vận hành:

```text
Grain đích:
Khóa khớp:
Nguồn và điều kiện đầy đủ:
Cách chọn phạm vi đọc:
Quy tắc phân xử phiên bản:
Chính sách delete/tombstone:
Adapter/engine/table format và phiên bản:
Strategy và SQL ghi đã kiểm chứng:
Cách khởi tạo/rebuild:
Cách replay và phục hồi lỗi:
Giới hạn writer:
Cách quản lý checkpoint:
Kiểm tra trước ghi và kiểm tra chấp nhận:
Yêu cầu công bố cho người đọc:
Chỉ số thời gian/chi phí/chất lượng:
```

Cấu hình incremental đúng phải khớp cả hợp đồng dữ liệu và khả năng của adapter. Khi hai phần này được mô tả rõ, việc chạy ít dữ liệu hơn mới đi cùng khả năng cập nhật đúng trạng thái, chạy lại có kiểm soát và phục hồi khi có lỗi.
