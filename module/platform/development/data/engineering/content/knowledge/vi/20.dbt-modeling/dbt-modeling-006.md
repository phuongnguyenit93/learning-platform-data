# Tổ chức seed và dữ liệu tham chiếu có kiểm soát

## 1. Seed nhỏ nhưng có thể thay đổi ý nghĩa của cả báo cáo

Một bảng ánh xạ vài dòng có thể quyết định đơn hàng nào được tính doanh số, mã nào thuộc một nhóm nghiệp vụ hoặc dữ liệu nào cần được loại khỏi phân tích. Nếu bảng đó bị sửa mà không kiểm tra, tác động có thể lan đến rất nhiều dòng fact dù bản thân dữ liệu giao dịch không đổi.

Trong dbt, seed là một tệp CSV của dự án được nạp thành bảng trong kho dữ liệu. Model downstream có thể tham chiếu seed bằng `ref()`. Vì CSV đi cùng repository, nội dung có thể được quản lý phiên bản và xem xét thay đổi cùng mã. Seed phù hợp nhất với tập dữ liệu tham chiếu nhỏ, tương đối ổn định; không nên biến nó thành một pipeline nạp giao dịch hay nơi lưu dữ liệu nhạy cảm. [Hướng dẫn seeds của dbt](https://docs.getdbt.com/docs/build/seeds).

“Tổ chức có kiểm soát” có nghĩa nhiều hơn việc đặt CSV vào đúng folder:

- Có người chịu trách nhiệm về ý nghĩa của từng mã.
- Grain, khóa và kiểu dữ liệu được định nghĩa.
- CSV được nạp nhất quán giữa môi trường.
- Dữ liệu trùng, sai miền hoặc thiếu ánh xạ được phát hiện.
- Thay đổi được đánh giá tác động, triển khai và truy vết.
- Có chính sách rõ cho lịch sử và model incremental chịu ảnh hưởng.

Sau bài này, người học cần tạo được một seed có cấu hình kiểu cột, nối nó vào DAG, kiểm tra cấu trúc lẫn độ bao phủ, và giải thích một thay đổi tham chiếu sẽ tác động đến dữ liệu đang phục vụ như thế nào.

Ví dụ chính dùng PostgreSQL với dbt. Những khái niệm tương tự áp dụng cho kho dữ liệu và lakehouse có adapter phù hợp, nhưng kiểu cột, quyền tạo bảng và hành vi reload phải theo nền tảng thực tế.

## 2. Khi nào nên dùng seed?

### 2.1. Phân biệt reference data, master data và dữ liệu giao dịch

| Loại dữ liệu | Ví dụ | Cách quản lý thường phù hợp |
|---|---|---|
| Reference data | Bảng mã trạng thái, danh mục nhóm nghiệp vụ | Seed nếu nhỏ/ít đổi và được quản lý cùng mã, hoặc bảng quản trị chuyên dụng |
| Master data | Danh sách khách hàng, sản phẩm đang hoạt động | Hệ thống nguồn/master-data và ingestion có kiểm soát |
| Transaction/event | Đơn hàng, thanh toán, clickstream | Pipeline ingestion, lịch sử và quy tắc vận hành tương ứng |
| Cấu hình bí mật | Password, token, private key | Hệ thống quản lý bí mật và quyền truy cập |
| Fixture kiểm thử | Tập dữ liệu tổng hợp rất nhỏ | Cơ chế fixture/test phù hợp, có thể dùng seed nếu mục đích rõ |

Không lấy kích thước nhỏ tại thời điểm hiện tại làm lý do duy nhất chọn seed. Một danh sách khách hàng thật chỉ có 20 người vẫn có thể là dữ liệu nhạy cảm và không phù hợp đưa vào Git.

Ngược lại, một tập mã chỉ vài trăm dòng nhưng đổi nhiều lần trong ngày bởi bộ phận nghiệp vụ cũng có thể phù hợp hơn với một ứng dụng quản trị hoặc bảng nguồn được kiểm toán thay vì quy trình sửa CSV và triển khai dbt liên tục.

### 2.2. Những dấu hiệu seed phù hợp

Một seed thường hợp lý khi:

1. Tập dữ liệu đủ nhỏ để đọc diff và xem xét từng thay đổi.
2. Nội dung không chứa bí mật hoặc dữ liệu cá nhân ngoài chính sách cho phép.
3. Tần suất thay đổi phù hợp nhịp triển khai dự án.
4. Có định nghĩa thống nhất và người sở hữu nghiệp vụ.
5. Có thể dựng lại bảng từ phiên bản CSV đã xác định.
6. Không cần giả làm một hệ thống giao dịch nhiều người sửa đồng thời.

Không có một ngưỡng số dòng hoặc số MB duy nhất phù hợp cho mọi adapter. Nếu việc nạp seed trở thành một phần đáng kể của thời gian job hoặc diff quá lớn để kiểm soát, cần đánh giá lại cơ chế quản lý.

### 2.3. Seed không tự là một dimension có lịch sử

Seed có thể trở thành đầu vào cho một dimension. Nhưng nạp lại CSV không tự tạo lịch sử trước/sau cho từng mã.

Nếu yêu cầu là “phân loại theo quy tắc có hiệu lực tại thời điểm giao dịch”, cần trường hiệu lực hoặc một nguồn lịch sử phù hợp. Git lưu các phiên bản của tệp, nhưng câu SQL đang join một bảng seed hiện tại không tự tìm phiên bản Git đúng của từng ngày quá khứ.

## 3. Fixture tự chứa: chuẩn hóa trạng thái đơn hàng

### 3.1. Yêu cầu nghiệp vụ

Dự án `retail_reference` nhận đơn hàng từ hai hệ thống `web` và `app`. Mỗi hệ thống có bộ mã riêng. Một chuỗi mã giống nhau giữa hai hệ thống không nhất thiết có cùng nghĩa.

Mục tiêu:

- Giữ một dòng cho mỗi đơn hàng.
- Chuẩn hóa trạng thái về nhóm dùng chung.
- Đánh dấu đơn được tính vào doanh số theo quy tắc của bài.
- Giữ lại đơn không ánh xạ được để điều tra, không làm mất dòng.
- Chỉ công bố báo cáo chính thức khi độ bao phủ ánh xạ đạt yêu cầu.

Fixture chỉ xét số tiền đơn hàng theo **đồng Việt Nam**. Không có thuế, hoàn tiền một phần, nhiều dòng hàng, tỷ giá hoặc thời điểm ghi nhận doanh thu kế toán. Cờ `is_revenue` ở đây là quy tắc chỉ tiêu học tập, không phải một chính sách kế toán phổ quát.

### 3.2. Seed phiên bản R1

Tệp `seeds/reference/ref_order_status_map.csv`:

```csv
source_system,status_code,status_group,is_revenue,reference_version
web,001,open,false,R1
web,010,paid,true,R1
web,020,refunded,false,R1
app,001,paid,true,R1
app,090,cancelled,false,R1
```

Grain là **một dòng cho mỗi cặp `source_system, status_code` trong một bản phát hành ánh xạ hiện tại**.

Khóa gồm cả hai cột. `status_code = '001'` có hai nghĩa hợp lệ:

- Trong web: open.
- Trong app: paid.

`reference_version` là mã của **bản phát hành đầy đủ**. Nó không phải ngày hiệu lực của từng giao dịch và không phải phiên bản riêng của từng dòng. Ở R1, cả năm dòng cùng mang R1.

### 3.3. Đơn hàng đầu vào

Giả sử bảng nguồn logic `commerce.orders` đã có dữ liệu:

| order_id | source_system | status_code | amount_vnd |
|---|---|---|---:|
| O1 | web | 001 | 40000 |
| O2 | web | 010 | 100000 |
| O3 | web | 020 | 30000 |
| O4 | app | 001 | 70000 |
| O5 | app | 090 | 20000 |
| O6 | web | 999 | 50000 |

Các cột source_system và status_code là chuỗi trong hợp đồng nguồn. Mã 001 không phải số 1.

Sáu `order_id` duy nhất, amount không null/không âm, tổng số tiền là **310000 đồng**. Bộ fixture này độc lập; không cần dữ liệu từ bài học khác.

### 3.4. Kết quả trung gian mong đợi với R1

| order_id | status_group | is_revenue | mapping_state | applied_reference_version |
|---|---|---|---|---|
| O1 | open | false | mapped | R1 |
| O2 | paid | true | mapped | R1 |
| O3 | refunded | false | mapped | R1 |
| O4 | paid | true | mapped | R1 |
| O5 | cancelled | false | mapped | R1 |
| O6 | unmapped | null | unmapped | R1 |

Có 5 đơn ánh xạ được, 1 đơn chưa ánh xạ. Tổng số tiền thuộc nhóm chưa ánh xạ là **50000 đồng**.

Phần đã ánh xạ cho doanh số tạm tính là `100000 + 70000 = 170000` đồng. Đây chưa phải kết quả được chấp nhận để công bố theo chính sách strict của bài, vì chưa biết mã 999 có được tính hay không.

O6 giữ `is_revenue = null` để biểu diễn “chưa biết”. Đừng biến nó thành false chỉ để phép tổng không báo lỗi; việc chưa ánh xạ không đồng nghĩa chắc chắn không có doanh số.

### 3.5. Chính sách chấp nhận của fixture

- Seed đúng cấu trúc, đúng miền giá trị và không trùng khóa mới được dùng cho bước biến đổi được chấp nhận.
- Model enriched giữ mọi đơn và trạng thái ánh xạ.
- Nếu có bất kỳ đơn unmapped trong phạm vi báo cáo, không công bố báo cáo chính thức.
- Người sở hữu nghiệp vụ xác định mã mới, rồi nhóm phát hành bản seed tiếp theo và làm mới những kết quả chịu ảnh hưởng.

Như vậy các kiểm tra cấu trúc seed có thể pass ở R1, nhưng kiểm tra coverage cố ý fail vì O6. Đây là một tình huống cần xử lý trong fixture, không phải lỗi tính toán của ví dụ.

## 4. Tổ chức file và cấu hình nạp

### 4.1. Cấu trúc dự án thực hành

```text
dbt_project.yml
seeds/
  reference/
    ref_order_status_map.csv
  _reference_seeds.yml
models/
  staging/
    _commerce__sources.yml
    stg_orders.sql
  intermediate/
    int_orders_status_enriched.sql
tests/
  test_ref_order_status_map_key.sql
  test_ref_order_status_map_domain.sql
  test_ref_order_status_map_release.sql
  test_orders_status_coverage.sql
```

Các đường dẫn minh họa cho dự án thực hành của người học. Bài viết không yêu cầu tạo các tệp này ở một nơi khác của nền tảng học tập.

Đặt tên seed thể hiện nội dung, tránh một tệp tên `config.csv` gom nhiều bảng không liên quan. Không chia một bảng mã nhỏ thành quá nhiều tệp chỉ vì từng người phụ trách một vài dòng; việc đó dễ làm mất kiểm tra khóa trên toàn phạm vi.

### 4.2. dbt_project.yml

```yaml
name: retail_reference
version: '1.0.0'
config-version: 2

profile: retail_reference
model-paths: ['models']
seed-paths: ['seeds']
test-paths: ['tests']

seeds:
  retail_reference:
    reference:
      +quote_columns: false
      +tags: ['reference_data']
      ref_order_status_map:
        +column_types:
          source_system: varchar(8)
          status_code: varchar(3)
          status_group: varchar(16)
          is_revenue: boolean
          reference_version: varchar(16)
```

Giả định profile và adapter PostgreSQL đã được cài/cấu hình phù hợp. Kiểu cột ở đây là kiểu của PostgreSQL, không phải một danh sách kiểu dùng được trên mọi warehouse.

Cấu hình seeds dùng project name `retail_reference` và đúng thư mục `reference`. Cấu hình đặt sai cấp có thể không áp dụng cho tệp dự định. Seed được cấu hình qua YAML; không đặt một khối `config()` vào giữa CSV. [Tài liệu seed configurations](https://docs.getdbt.com/reference/seed-configs).

### 4.3. Vì sao cần column_types?

Nếu chỉ để suy luận từ dữ liệu, một cột có toàn chuỗi trông như số có thể bị hiểu theo kiểu không phù hợp. `status_code` cần giữ số 0 ở đầu, nên được định nghĩa là chuỗi.

CSV có `001` mà bảng nạp thành số `1` thì chuyển lại sang text sau đó chỉ tạo chuỗi `'1'`. Không thể mặc định khôi phục đúng mã bằng cast. Padding thành ba ký tự chỉ đúng nếu hợp đồng mã đã cho phép và không có ý nghĩa khác.

`column_types` chỉ định kiểu cột của seed theo kiểu dữ liệu hợp lệ của nền tảng. Nếu đã nạp seed và thay kiểu, thường cần rebuild seed theo hướng dẫn của phiên bản đang dùng. [Tài liệu column_types](https://docs.getdbt.com/reference/resource-configs/column_types).

Kiểm tra cả nội dung sau khi nạp: `'001'`, `'010'` và `'090'` phải còn nguyên độ dài và giá trị.

### 4.4. quote_columns không phải dấu nháy bao dữ liệu CSV

`quote_columns: false` kiểm soát việc quote **tên cột** khi tạo bảng. Nó không có nghĩa bỏ quy tắc dấu nháy cho các giá trị trong CSV. [Tài liệu quote_columns](https://docs.getdbt.com/reference/resource-configs/quote_columns).

Ví dụ một mô tả có dấu phẩy cần CSV quoting thích hợp:

```csv
status_code,status_description
010,"Đã thanh toán, chờ xử lý"
```

Nếu một giá trị chứa dấu nháy kép, phải escape theo quy tắc CSV mà công cụ sử dụng. Không dựa vào việc nhìn bằng mắt thấy các cột “có vẻ thẳng hàng”.

Trong fixture, tên cột dùng chữ thường và dấu gạch dưới để giảm vấn đề quote/casing. Nếu thay tên header, phải cập nhật cấu hình kiểu, mô tả và SQL liên quan.

### 4.5. Encoding, delimiter và dữ liệu do spreadsheet xuất

Quy ước nên ghi rõ:

- UTF-8 cho nội dung văn bản.
- Một header ổn định, không trùng tên cột.
- Delimiter thống nhất.
- Quy tắc dấu nháy/escape.
- Cách biểu diễn boolean, số, ngày và giá trị thiếu.
- Không có dòng comment hoặc tổng cộng được chèn vào thân dữ liệu.

Mặc định seed dùng dấu phẩy; cấu hình delimiter khác phụ thuộc phiên bản hỗ trợ và cần khớp chính xác tệp. [Tài liệu delimiter](https://docs.getdbt.com/reference/resource-configs/delimiter).

Khi sửa qua spreadsheet, kiểm tra nguy cơ mất số 0 đầu, đổi mã thành ngày, biến số dài thành ký pháp khoa học hoặc xuất delimiter khác. Diff CSV trong Git vẫn cần được đọc, không chỉ xem bảng tính hiển thị đẹp.

Không dùng ô trống như một mã nghiệp vụ nếu chưa định nghĩa cách loader và SQL diễn giải. Fixture yêu cầu khóa và các trường ánh xạ đều có giá trị; is_revenue false là một giá trị hợp lệ, khác với null.

## 5. Khai báo properties và kiểm tra grain

### 5.1. Mô tả seed và các cột

Nội dung `seeds/_reference_seeds.yml`:

```yaml
version: 2

seeds:
  - name: ref_order_status_map
    description: >
      Bản phát hành ánh xạ trạng thái hiện tại.
      Một dòng cho mỗi source_system và status_code.
      Dữ liệu không chứa PII hoặc credentials.
    columns:
      - name: source_system
        description: Hệ thống sở hữu bộ mã.
        data_tests:
          - not_null
      - name: status_code
        description: Mã nguồn dạng chuỗi, giữ số 0 ở đầu.
        data_tests:
          - not_null
      - name: status_group
        description: Nhóm chuẩn hóa được nghiệp vụ chấp thuận.
        data_tests:
          - not_null
      - name: is_revenue
        description: Có tính vào chỉ tiêu doanh số của ví dụ hay không.
        data_tests:
          - not_null
      - name: reference_version
        description: Mã bản phát hành đầy đủ của bảng ánh xạ.
        data_tests:
          - not_null
```

Properties của seed có thể chứa mô tả và data tests giống các tài nguyên dữ liệu khác theo cấu hình dbt. [Tài liệu seed properties](https://docs.getdbt.com/reference/seed-properties).

Không đặt unique riêng cho `status_code` trong fixture vì 001 hợp lệ ở cả web và app. Cần kiểm tra khóa ghép.

### 5.2. Test khóa ghép

`tests/test_ref_order_status_map_key.sql`:

```sql
select
    source_system,
    status_code,
    count(*) as mapping_count
from {{ ref('ref_order_status_map') }}
group by
    source_system,
    status_code
having count(*) > 1
```

Data test này phải trả 0 dòng. Not-null ở hai cột vẫn cần, vì một kiểm tra không trùng không tự cấm khóa null.

Một dòng mapping trùng có thể làm đơn hàng nhân đôi sau join. Không dùng `distinct` ở SELECT cuối để che một bảng tham chiếu sai grain.

### 5.3. Test miền giá trị và quy ước

`tests/test_ref_order_status_map_domain.sql` theo PostgreSQL:

```sql
select *
from {{ ref('ref_order_status_map') }}
where
    source_system is null
    or source_system not in ('web', 'app')
    or source_system <> lower(trim(source_system))
    or status_code is null
    or status_code !~ '^[0-9]{3}$'
    or status_group is null
    or status_group not in (
        'open', 'paid', 'refunded', 'cancelled'
    )
    or is_revenue is null
    or (
        status_group = 'paid'
        and is_revenue is not true
    )
    or (
        status_group <> 'paid'
        and is_revenue is not false
    )
```

Biểu thức regex và boolean ở đây dùng cú pháp PostgreSQL. Khi chuyển adapter, sửa cách kiểm tra tương ứng.

Quan hệ “chỉ paid có is_revenue=true” là hợp đồng cụ thể của fixture. Nếu nghiệp vụ thay đổi các nhóm/ý nghĩa, phải sửa cùng kiểm tra này; không đưa một tập allowed values vào test rồi quên cập nhật chính sách.

### 5.4. Test một bản phát hành không rỗng

`tests/test_ref_order_status_map_release.sql`:

```sql
select
    count(*) as row_count,
    count(distinct reference_version) as version_count
from {{ ref('ref_order_status_map') }}
having
    count(*) = 0
    or count(distinct reference_version) <> 1
    or count(reference_version) <> count(*)
```

Test trả lỗi nếu bảng rỗng, có null version hoặc trộn nhiều release. Trong fixture R1 phải có năm dòng và một release R1.

Số dòng 5 dùng để đối chiếu fixture, không đóng cứng thành hợp đồng mọi bản phát hành vì R2 sẽ có thêm một mã. Nếu muốn phát hiện giảm số lượng bất thường, cần một chính sách thay đổi/đối chiếu phù hợp thay vì luôn giữ cùng số dòng.

## 6. Nối seed vào luồng biến đổi bằng ref

### 6.1. Khai báo source giao dịch

`models/staging/_commerce__sources.yml`:

```yaml
version: 2

sources:
  - name: commerce
    schema: landing_commerce
    tables:
      - name: orders
```

Source là đầu vào đã được ingestion quản lý. Seed ánh xạ là tài nguyên do dự án dbt nạp từ CSV. Hai vai trò được phân biệt trong SQL bằng `source()` và `ref()`.

### 6.2. Staging chỉ chuẩn hóa theo hợp đồng đã định nghĩa

`models/staging/stg_orders.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(order_id as text) as order_id,
    lower(trim(cast(source_system as text))) as source_system,
    trim(cast(status_code as text)) as status_code,
    cast(amount_vnd as bigint) as amount_vnd
from {{ source('commerce', 'orders') }}
```

Staging chuẩn hóa khoảng trắng và source_system theo quy ước. Nó không tự thêm số 0 cho mã đã mất định dạng, không sửa mã 999 thành một mã gần giống và không đoán nhóm nghiệp vụ.

Hợp đồng nguồn phải bảo đảm status_code đã là chuỗi đầy đủ. Nếu upstream lưu số 1 thay cho mã 001, cần làm rõ cách khôi phục mã tại đúng lớp theo hợp đồng; cast trong staging không chứng minh đã sửa được sự mất mát đó.

Kiểm tra khóa đơn không null/duy nhất và amount không null/không âm là điều kiện đầu vào riêng. Seed đúng không làm dữ liệu giao dịch sai trở thành hợp lệ.

### 6.3. Model enriched giữ dòng chưa ánh xạ

`models/intermediate/int_orders_status_enriched.sql`:

```sql
{{ config(materialized='table') }}

with orders as (
    select
        order_id,
        source_system,
        status_code,
        amount_vnd
    from {{ ref('stg_orders') }}
),

status_map as (
    select
        source_system,
        status_code,
        status_group,
        is_revenue,
        reference_version
    from {{ ref('ref_order_status_map') }}
),

reference_release as (
    select
        min(reference_version) as applied_reference_version
    from status_map
)

select
    o.order_id,
    o.source_system,
    o.status_code,
    o.amount_vnd,
    coalesce(m.status_group, 'unmapped') as status_group,
    m.is_revenue,
    case
        when m.source_system is null then 'unmapped'
        else 'mapped'
    end as mapping_state,
    r.applied_reference_version
from orders as o
left join status_map as m
    on o.source_system = m.source_system
   and o.status_code = m.status_code
cross join reference_release as r
```

Hai điều kiện join diễn đạt đúng khóa ghép. `left join` giữ O6 và cho phép nhìn thấy mã chưa được xử lý.

`reference_release` là một aggregate luôn trả một dòng, nhằm gắn bản ánh xạ đã dùng lên cả các đơn unmapped. Nó chỉ có ý nghĩa khi test “seed không rỗng, một release, version không null” đã đạt. `min()` ở đây không phải cách chọn một release từ bảng đang trộn nhiều phiên bản.

Nếu test release không đạt, không chấp nhận output chỉ vì aggregate vẫn trả ra một giá trị. Cũng không đưa reference_version vào khóa join như thể đơn nguồn đã biết bản release hiện tại.

### 6.4. DAG của ví dụ

```mermaid
flowchart LR
    SRC["source: commerce.orders"] --> STG["stg_orders"]
    STG --> ENR["int_orders_status_enriched"]
    SEED["seed: ref_order_status_map"] --> ENR
    ENR --> COVER["test: coverage"]
```

Seed là một nút phụ thuộc thực sự. Khi người xem đọc lineage, họ biết kết quả enriched phụ thuộc cả dữ liệu giao dịch lẫn bảng ánh xạ.

Viết trực tiếp tên relation seed như `analytics.ref_order_status_map` có thể làm mất mô tả quan hệ trong dự án và gắn chặt với một môi trường. Dùng `ref('ref_order_status_map')` để dbt giải tên theo cấu hình.

### 6.5. Kiểm tra grain sau join

Bảng enriched phải có đúng một dòng/order. Có thể bổ sung properties:

```yaml
version: 2

models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: amount_vnd
        data_tests:
          - not_null

  - name: int_orders_status_enriched
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: applied_reference_version
        data_tests:
          - not_null
```

Không đặt unique order_id ở enriched chỉ để “có test”. Mục đích là phát hiện một join làm nhân dòng do seed sai grain hoặc điều kiện join thiếu thành phần.

Nếu đầu vào có 6 đơn nhưng sau join có 8 dòng, phải tìm nguyên nhân. `count(distinct order_id) = 6` vẫn có thể đúng trong khi tổng tiền bị phóng đại, nên không dùng nó thay cho kiểm tra grain một dòng/order.

## 7. Kiểm tra độ bao phủ và chính sách mã chưa biết

### 7.1. Test coverage theo chính sách strict

`tests/test_orders_status_coverage.sql`:

```sql
select
    order_id,
    source_system,
    status_code,
    amount_vnd,
    applied_reference_version
from {{ ref('int_orders_status_enriched') }}
where mapping_state = 'unmapped'
```

Test phải trả 0 dòng để công bố chính thức theo chính sách của bài. Ở R1, nó trả O6, web, 999, 50000, R1 nên lần chấp nhận bị chặn.

Đây là khác biệt giữa:

- Kiểm tra seed không có khóa trùng.
- Kiểm tra mọi mã đang xuất hiện trong giao dịch có ánh xạ.

Một seed hoàn toàn hợp lệ vẫn có thể chưa bao phủ một mã mới từ nguồn.

### 7.2. Báo cáo số lượng và số tiền chưa ánh xạ

Truy vấn điều tra:

```sql
select
    source_system,
    status_code,
    applied_reference_version,
    count(*) as order_count,
    sum(amount_vnd) as amount_vnd
from {{ ref('int_orders_status_enriched') }}
where mapping_state = 'unmapped'
group by
    source_system,
    status_code,
    applied_reference_version
```

Kết quả fixture R1:

| source_system | status_code | release | order_count | amount_vnd |
|---|---|---|---:|---:|
| web | 999 | R1 | 1 | 50000 |

Chỉ đếm mã lạ chưa đủ cho vận hành. Một mã lạ có thể ảnh hưởng nhiều tiền hoặc nhiều đơn; cần giữ số dòng, số tiền và phạm vi liên quan theo chỉ tiêu phù hợp.

Không cần đưa thông tin cá nhân của người mua vào seed hoặc báo cáo lỗi chỉ để xác định mã trạng thái chưa biết.

### 7.3. Giữ unknown khác với phân loại nó thành một nhóm hợp lệ

Các lựa chọn đều có thể tồn tại nhưng phải là quyết định rõ:

| Chính sách | Ý nghĩa | Điều cần kiểm soát |
|---|---|---|
| Strict | Có unknown thì chặn kết quả chính thức | Có quy trình xử lý và SLA phản hồi |
| Quarantine | Tách dòng unknown khỏi phần được chấp nhận | Báo rõ phần loại, số tiền/số dòng và điều kiện dùng phần còn lại |
| Nhóm unknown được phép | Giữ một nhóm trình bày rõ trong báo cáo | Không ngầm tính như paid hoặc non-revenue; người dùng biết giới hạn |
| Mapping fallback | Một luật chung đã được nghiệp vụ định nghĩa | Có căn cứ, phạm vi và test; không dùng để che mã sai |

Fixture chọn strict. Doanh số 170000 ở R1 chỉ là số của phần đã biết, không được báo như doanh số cuối của cả sáu đơn.

Không giảm severity của test từ error thành warn chỉ để job xanh nếu chính sách chấp nhận vẫn yêu cầu không có unknown. Nếu thay đổi chính sách, phải sửa mô tả, báo cáo giới hạn và cơ chế chấp nhận tương ứng.

### 7.4. Inner join và coalesce có thể che thiếu ánh xạ

Nếu đổi sang inner join, O6 biến mất; người dùng có thể chỉ thấy 5 dòng và không biết tổng phạm vi ban đầu là 310000.

Nếu giữ left join nhưng dùng `coalesce(is_revenue, false)`, O6 bị diễn giải thành chắc chắn không tính doanh số. Khi mã đó thực sự là paid, kết quả bị thiếu.

Một tên nhóm “other” cũng không giải quyết việc thiếu hiểu biết nếu người dùng tưởng other là một nhóm hợp lệ đã xét duyệt. Trạng thái unmapped phải có dấu hiệu riêng và số liệu theo dõi rõ.

## 8. Nạp seed, kiểm tra và xây downstream

### 8.1. seed nạp dữ liệu; test đánh giá các giả định

Các lệnh thực hành:

```bash
dbt seed --select "ref_order_status_map"
dbt test --select "ref_order_status_map"
```

Lệnh seed tải CSV thành bảng. Không coi thông báo nạp thành công là bằng chứng bảng đó không có khóa trùng hoặc nội dung đã được nghiệp vụ đồng ý. [Tài liệu lệnh seed](https://docs.getdbt.com/reference/commands/seed).

Sau khi các kiểm tra seed đạt, có thể xây hai model:

```bash
dbt run --select "stg_orders int_orders_status_enriched"
dbt test --select "int_orders_status_enriched"
```

Với R1, test coverage phải phát hiện O6. Không tự sửa fixture để làm mất lỗi coverage; đây là dữ kiện cần xử lý.

### 8.2. Build theo DAG có cả seed và model

Có thể kiểm tra tập chọn rồi dùng build:

```bash
dbt ls --select "+int_orders_status_enriched" --output name
dbt build --select "+int_orders_status_enriched"
```

Tập model/seed trọng tâm gồm stg_orders, ref_order_status_map và int_orders_status_enriched; output đầy đủ có thể có source và tests. `dbt build` xử lý những tài nguyên được hỗ trợ theo DAG trong phạm vi chọn. [Tài liệu lệnh build](https://docs.getdbt.com/reference/commands/build).

Giữ các test cấu trúc seed ở mức lỗi phù hợp để chặn downstream khi kiểm tra thất bại, đồng thời xem log thực tế và cấu hình selection/test của phiên bản dùng.

Không giả định `dbt seed --select "ref_order_status_map+"` sẽ xây mọi model con: lệnh seed chỉ thực hiện loại tài nguyên seed. Tương tự, `dbt run` không tự nạp lại seed vừa sửa trong Git nếu chỉ chạy model downstream.

### 8.3. Reload không phải một phép merge nghiệp vụ tự động

Đối với seed, CSV mô tả nội dung cần nạp lại. Khi thêm, sửa hoặc bỏ một dòng, phải hiểu adapter xử lý bảng hiện hữu và cấu trúc như thế nào.

Không mô tả seed như một incremental upsert tự quản lý lịch sử của các dòng ánh xạ. Việc nạp lại không tự lưu bản trước hoặc phát hiện ý nghĩa của một dòng bị xóa.

Khi đổi cấu trúc như header/kiểu cột, có thể cần:

```bash
dbt seed --select "ref_order_status_map" --full-refresh
```

Phải kiểm tra hành vi của adapter, grants và downstream sau rebuild. Cờ full refresh của seed không tự tính lại mọi model đã lưu kết quả từ seed cũ.

### 8.4. Các lệnh trong bài là hướng dẫn thực hành

Ví dụ giả định có profile, adapter, quyền đọc source và tạo/thay seed/model trong schema thực hành. Bài không khẳng định các lệnh đã được chạy trên một warehouse thật.

Không cần tạo seed chứa dữ liệu sản xuất chỉ để kiểm tra những thao tác này. Fixture mã và đơn tổng hợp đã đủ để người học đối chiếu grain, coverage và tác động thay đổi.

## 9. Quy trình thay đổi reference data

### 9.1. Ai quyết định ý nghĩa và ai triển khai?

Nên phân biệt các trách nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| Người sở hữu nghiệp vụ | Xác nhận mã/nhóm/quy tắc tính chỉ tiêu |
| Người phụ trách nguồn | Xác nhận mã mới và phạm vi hệ thống tạo mã |
| Người phát triển dữ liệu | Sửa seed, cấu hình, test và đánh giá tác động |
| Người xem xét thay đổi | Kiểm tra diff, bằng chứng và các điều kiện áp dụng |
| Người vận hành triển khai | Nạp đúng release, làm mới output và lưu bằng chứng |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng câu hỏi “ai xác nhận mã 999 là paid?” vẫn cần câu trả lời rõ.

Quy trình kiểm soát không có nghĩa mọi lần nạp đều cần một cuộc họp mới. Nó có nghĩa thay đổi ý nghĩa dữ liệu có căn cứ, người chịu trách nhiệm và kết quả có thể truy vết.

### 9.2. Phân biệt ba loại thay đổi

| Thay đổi | Ví dụ | Tác động cần xem |
|---|---|---|
| Thêm mã | Thêm web/999 | Dòng trước đây unmapped có thể được phân loại |
| Đổi nghĩa | web/020 chuyển nhóm hoặc cờ | Có thể đổi số lịch sử và các chỉ tiêu |
| Sửa cấu trúc | Thêm cột, đổi kiểu, đổi khóa | Có thể cần migration/reload và sửa SQL/test |

Không chỉ nhìn số dòng diff. Đổi một giá trị false thành true có thể làm thay đổi doanh số của nhiều năm.

Đổi một mô tả hiển thị cũng có thể ảnh hưởng dashboard hoặc nhóm báo cáo nếu downstream đang dùng chính chuỗi mô tả làm khóa. Vì vậy khóa ổn định và label nên có vai trò tách biệt.

### 9.3. Phát hành R2 để giải quyết mã 999

Giả sử chủ sở hữu web xác nhận 999 là một trạng thái đã thanh toán và quyết định ánh xạ theo quy tắc hiện tại của fixture. R2 là:

```csv
source_system,status_code,status_group,is_revenue,reference_version
web,001,open,false,R2
web,010,paid,true,R2
web,020,refunded,false,R2
app,001,paid,true,R2
app,090,cancelled,false,R2
web,999,paid,true,R2
```

Cả sáu dòng cùng mang R2 vì đây là bản phát hành đầy đủ mới. Năm dòng cũ giữ ý nghĩa; thêm một khóa mới web/999.

Sau khi nạp R2 và tính lại enriched cho cả sáu đơn:

- 6 dòng, 6 order_id duy nhất.
- Không có unmapped.
- O6 trở thành paid, is_revenue=true.
- applied_reference_version của mọi dòng là R2.
- Doanh số theo quy tắc của bài là **220000 đồng**.
- Phần không tính doanh số là **90000 đồng**.
- Tổng tiền toàn phạm vi vẫn là **310000 đồng**.

Chênh lệch phần doanh số đã biết là `220000 - 170000 = 50000` đồng, đúng bằng số tiền O6. Đây là tác động của thay đổi tham chiếu; giao dịch nguồn không cần phát sinh thêm.

### 9.4. Bằng chứng nên có trong thay đổi

Một nội dung bàn giao có thể ghi:

```text
Mục đích:
  Bổ sung ánh xạ web/999 đã được người sở hữu mã xác nhận.

Phạm vi:
  Seed ref_order_status_map, release R2.

Thay đổi nội dung:
  Thêm một khóa; không đổi nghĩa năm khóa hiện có.

Tác động fixture:
  Unknown: 1 → 0 đơn.
  Doanh số đã biết: 170000 → 220000 đồng.
  Tổng số đơn và tổng tiền: giữ 6 đơn / 310000 đồng.

Cách triển khai:
  Nạp seed ở vùng kiểm tra, chạy test và làm mới output chịu ảnh hưởng.

Bằng chứng:
  Revision mã/CSV, release, kết quả kiểm tra và phạm vi output được cập nhật.
```

Với dữ liệu thật, điền số liệu và người xác nhận thật theo quy trình của nhóm. Không coi bản ghi fixture là phê duyệt một mã nghiệp vụ của hệ thống đang vận hành.

## 10. Truy vết phiên bản từ repository đến warehouse

### 10.1. Git revision và reference_version có vai trò khác nhau

Git revision xác định trạng thái mã/tệp của dự án. reference_version là nhãn phát hành dữ liệu tham chiếu do nhóm định nghĩa. Để tái hiện một lần build, nên biết cả revision, cấu hình chạy và release thực tế đã nạp.

Chỉ nhìn file CSV ở nhánh hiện tại không chứng minh bảng warehouse đang dùng cùng nội dung. Có thể code đã lên R2 nhưng seed chưa được nạp; cũng có thể bảng seed bị sửa tay.

### 10.2. Kiểm tra release đã nạp

Truy vấn:

```sql
select
    reference_version,
    count(*) as mapping_count
from {{ ref('ref_order_status_map') }}
group by reference_version
```

R1 phải cho một dòng R1/5; R2 phải cho một dòng R2/6 trong fixture. Với quy trình nghiêm ngặt, còn cần đối chiếu nội dung hoặc fingerprint chuẩn hóa của tập dữ liệu, vì một nhãn đúng không chứng minh các dòng bên trong đúng.

Nếu dùng hash, phải định nghĩa cách chuẩn hóa thứ tự, biểu diễn null, encoding và kiểu dữ liệu. Không gọi hai cách hash khác nhau rồi coi khác biệt là lỗi dữ liệu chắc chắn.

### 10.3. Quyền sửa seed trong warehouse

Runtime triển khai có quyền nạp/thay seed theo vùng được giao; người đọc downstream thường chỉ cần quyền đọc. Hạn chế sửa tay trực tiếp để bảng không lệch khỏi CSV được quản lý.

Nếu cần một chỉnh sửa khẩn cấp, ghi lại thay đổi, đồng bộ vào nguồn quản lý chính thức và triển khai lại theo quy trình. Nếu không, lần seed tiếp theo có thể ghi đè chỉnh sửa hoặc tạo kết quả khác với điều người vận hành đang tin.

Không cất password, token, thông tin cá nhân hoặc các danh sách nhạy cảm trong seed chỉ vì quyền warehouse đang giới hạn. CSV còn đi qua repository, clone, CI và artifact với một vòng đời khác.

## 11. Khi cần lịch sử hiệu lực, phải thiết kế grain khác

### 11.1. Ánh xạ hiện tại và ánh xạ tại thời điểm phát sinh

Fixture R1/R2 dùng chính sách **phân loại lại toàn bộ phạm vi theo bộ mã hiện tại**. Khi R2 thêm web/999, O6 được tính lại theo R2 dù giao dịch nguồn không đổi.

Một yêu cầu khác là: “Dùng quy tắc có hiệu lực vào ngày đơn hàng phát sinh.” Khi đó, bảng tham chiếu cần mô tả thời gian hiệu lực, không chỉ một release hiện tại.

Cần trả lời rõ:

- Quy tắc mới áp dụng cho quá khứ hay chỉ từ một thời điểm?
- Thời điểm hiệu lực khác thời điểm nhóm nhận được thay đổi hay không?
- Báo cáo cần tái hiện cách phân loại đã công bố lúc trước hay cách phân loại được sửa đúng theo hiểu biết hiện tại?
- Mã nguồn có được tái sử dụng cho nghĩa khác không?

Không đổi một CSV hiện tại rồi kỳ vọng mọi câu hỏi lịch sử tự có đáp án.

### 11.2. Ví dụ độc lập về khoảng hiệu lực

Ví dụ dưới đây độc lập với R1/R2, chỉ minh họa cách thiết kế lịch sử. Giả sử web/777 thuộc nhóm review trước ngày 01/07/2026 và thuộc nhóm paid từ ngày đó.

| source_system | status_code | valid_from | valid_to | status_group | is_revenue |
|---|---|---|---|---|---|
| web | 777 | 2026-01-01 | 2026-07-01 | review | false |
| web | 777 | 2026-07-01 | null | paid | true |

Khoảng hiệu lực là **[valid_from, valid_to)**: gồm ngày đầu, không gồm ngày cuối. Null ở valid_to nghĩa chưa có ngày kết thúc.

Grain đổi thành một dòng/`source_system + status_code + valid_from`. Khóa hiện tại của fixture hai cột không còn duy nhất cho bảng lịch sử này.

Giả sử ngày nghiệp vụ của đơn đã được tính theo một múi giờ thống nhất:

| order_id | source_system | status_code | order_date | amount_vnd |
|---|---|---|---|---:|
| T1 | web | 777 | 2026-06-30 | 80000 |
| T2 | web | 777 | 2026-07-01 | 90000 |

Kết quả theo hiệu lực: T1 là review và không tính doanh số; T2 là paid và tính 90000 đồng.

Không cộng các đơn T1/T2 vào sáu đơn O1–O6. Đây là một ca minh họa riêng, không làm thay đổi oracle của fixture chính.

### 11.3. Join thời gian phải có đúng phạm vi

Một phần SQL minh họa:

```sql
left join {{ ref('ref_status_history') }} as m
    on o.source_system = m.source_system
   and o.status_code = m.status_code
   and o.order_date >= m.valid_from
   and (
       m.valid_to is null
       or o.order_date < m.valid_to
   )
```

Kiểu cột valid_from/valid_to phải là date ở ví dụ này. Nếu nghiệp vụ có hiệu lực theo timestamp, dùng timestamp với quy tắc múi giờ rõ ràng thay vì cắt ngày tùy ý.

Bảng lịch sử cần thêm kiểm tra:

- Khóa ghép mới không trùng, các thành phần bắt buộc không null.
- valid_to lớn hơn valid_from khi có ngày kết thúc.
- Không có hai khoảng chồng lấn cho cùng mã nguồn.
- Có hoặc không có khoảng trống phải theo chính sách.
- Mỗi giao dịch được ánh xạ tối đa một khoảng; coverage vẫn được kiểm tra.

Hai khoảng chồng lấn có thể làm một đơn join hai lần dù khóa ba cột không trùng. Một test unique khóa không thay được test không overlap.

Nếu muốn giữ cả “hiệu lực trong nghiệp vụ” và “thời điểm hệ thống ghi nhận quy tắc”, cần mô hình lịch sử sâu hơn. Một cột reference_version đơn lẻ không tự tạo được hai trục thời gian đó.

### 11.4. Mã hết hiệu lực không nên bị xóa mù quáng

Nếu một mã không còn xuất hiện ở dữ liệu mới nhưng vẫn tồn tại ở dữ liệu lịch sử, xóa nó khỏi bảng tham chiếu có thể tạo unknown khi rebuild quá khứ.

Các lựa chọn cần được thống nhất:

- Giữ mã để tiếp tục giải nghĩa lịch sử.
- Dùng khoảng hiệu lực hoặc cờ trạng thái quản trị.
- Duy trì bộ tham chiếu lịch sử riêng.
- Có kế hoạch migration khi mã bị gộp hoặc thay thế.

Một cờ inactive không có nghĩa phải bỏ mã khỏi mọi join. Nó có thể chỉ có nghĩa nguồn không được phép tạo thêm giao dịch mới với mã đó. Phải tách chính sách nhận dữ liệu mới khỏi khả năng đọc hiểu dữ liệu cũ.

## 12. Seed thay đổi ảnh hưởng tới model incremental như thế nào?

### 12.1. Nạp R2 không tự làm order cũ “mới” lại

Trong fixture, enriched là table và được tính lại toàn bộ nên sáu đơn dùng R2 sau rebuild.

Nếu enriched được đổi thành incremental và chỉ chọn đơn có updated_at mới, O6 cũ có thể không nằm trong lần chạy tiếp. Nó tiếp tục giữ mapping_state=unmapped và release R1 dù bảng seed hiện tại đã là R2.

Cạnh DAG cho biết dependency và thứ tự. Nó không tự phát hiện mọi dòng lịch sử bị ảnh hưởng bởi một thay đổi tham chiếu.

### 12.2. Chọn cách cập nhật theo quy mô và ý nghĩa

Các hướng có thể phù hợp:

| Hướng | Khi xem xét | Điều phải chứng minh |
|---|---|---|
| Rebuild đầy đủ model | Kích thước/chi phí chấp nhận được, nguồn còn đầy đủ | Kết quả mới bao phủ mọi dòng cần tính lại |
| Tính lại tập khóa bị ảnh hưởng | Mapping thay đổi có thể xác định rõ mã/khóa giao dịch | Tập khóa đủ và thao tác ghi thay đúng grain |
| Tính lại partition bị ảnh hưởng | Đầu ra theo partition, dữ liệu có thể tái dựng | Mỗi partition thay có ảnh cuối đầy đủ |
| Join reference hiện tại ở lớp view | Yêu cầu luôn dùng ánh xạ hiện tại, chi phí phù hợp | Không mất truy vết hoặc gây trộn phiên bản ngoài dự định |
| Ánh xạ theo hiệu lực | Yêu cầu point-in-time | Khoảng thời gian, join và lịch sử tham chiếu đầy đủ |

Nếu có nhiều model downstream lưu cờ is_revenue hoặc các tổng đã tính, phải xét cả chuỗi. Chỉ rebuild enriched nhưng không làm mới bảng mart đã lưu vẫn có thể để người đọc thấy số cũ.

### 12.3. Xác định diff của mapping có thể hỗ trợ backfill

Ví dụ R1→R2:

```text
Khóa thêm: (web, 999)
Khóa đổi nghĩa: không có
Khóa xóa: không có
```

Tập đơn chịu ảnh hưởng theo khóa là mọi đơn web/999 trong phạm vi cần phân loại, không chỉ O6 của fixture. Nếu số liệu thật có hàng triệu đơn cũ mang mã này, phạm vi backfill lớn hơn một dòng.

Đổi source_system hoặc status_code của một mapping có thể tương đương xóa khóa cũ và thêm khóa mới, không chỉ sửa một nhãn. Cần phân tích dòng nào mất ánh xạ và dòng nào được ánh xạ mới.

Không dùng diff văn bản CSV làm bằng chứng duy nhất cho mọi thay đổi nghiệp vụ; di chuyển thứ tự dòng không đổi tập mapping, còn đổi một boolean có thể đổi nhiều kết quả.

### 12.4. Rollback cần khôi phục cả dữ liệu đã phụ thuộc

Nếu R2 sai và quyết định quay lại R1:

1. Xác định phiên bản CSV/mã được chấp nhận để khôi phục.
2. Nạp đúng nội dung R1 vào vùng/cơ chế triển khai tương ứng.
3. Tính lại các output đã chịu tác động của R2 theo chính sách.
4. Đối chiếu release, số lượng, coverage và chỉ tiêu.
5. Chỉ công bố lại khi thỏa điều kiện chấp nhận.

Trong fixture, quay lại R1 làm web/999 trở thành unmapped lần nữa; chính sách strict vì vậy không cho công bố báo cáo đầy đủ. “Quay lại release cũ” không đồng nghĩa “mọi điều kiện chất lượng tự đạt”.

Nếu cần giữ báo cáo đã công bố theo R2 để audit, phải có snapshot/artifact hoặc cơ chế lưu kết quả phù hợp, không ghi đè mất mọi dấu vết rồi dựa vào trí nhớ.

## 13. Triển khai có kiểm soát và quan sát sau nạp

### 13.1. Tách candidate khỏi kết quả đang phục vụ khi có yêu cầu

Một data test thất bại sau seed không tự hoàn tác mọi bảng đã nạp trước đó. Trong một lần build, seed có thể đã đổi trong khi một output downstream chưa chạy hoặc bị lỗi.

Nếu nhiều người đọc cần cùng một bộ seed/model đã chấp nhận, có thể dùng vùng candidate, bảng versioned hoặc một giao thức publication phù hợp với nền tảng. Sau kiểm tra mới chuyển người đọc sang bộ dữ liệu được chấp nhận.

Không giả định một lệnh dbt build tạo transaction duy nhất bao trùm mọi seed, model, tests và dashboard. Phải xác minh khả năng thực tế của engine/catalog và thiết kế cách công bố tương ứng.

Với một dự án nhỏ, mức kiểm soát có thể đơn giản hơn nhưng vẫn cần biết dữ liệu nào đã thay đổi khi job thất bại và cách phục hồi.

### 13.2. Ngăn hai job thay cùng seed ngoài kế hoạch

Nếu hai job dùng các revision khác nhau cùng nạp một relation seed, nội dung cuối có thể phụ thuộc job nào chạy sau. Một model đang xây có thể đọc release khác với release người vận hành dự định.

Cần quản lý:

- Một đường triển khai chịu trách nhiệm cho seed production.
- Revision và release được gắn với từng job.
- Giới hạn các writer đồng thời vào cùng tài nguyên.
- Quyền nạp seed tách khỏi người chỉ đọc.
- Cách kiểm tra nội dung sau nạp và trước chấp nhận.

Giữ seed nhỏ không loại bỏ vấn đề cạnh tranh giữa các job.

### 13.3. Các chỉ số quan sát hữu ích

| Chỉ số | Điều có thể phát hiện |
|---|---|
| Số mapping theo release | Bảng rỗng, giảm/tăng bất thường, trộn release |
| Số khóa trùng/null | Sai grain và hợp đồng |
| Số mã chưa ánh xạ | Nguồn có mã mới hoặc cấu hình seed cũ |
| Số dòng/tiền chưa ánh xạ | Quy mô tác động nghiệp vụ |
| Số dòng trước và sau join | Rơi dòng hoặc nhân dòng |
| Tổng tiền trước và sau join | Sai phép join hoặc loại dữ liệu ngầm |
| Release thực tế ở đầu ra | Output cũ hoặc trộn quá trình triển khai |
| Thời gian từ xác nhận mã tới triển khai | Độ trễ quy trình xử lý reference data |

Chỉ số cần có người theo dõi và hành động tương ứng. Đếm unknown rồi không có ai xử lý không tạo ra kiểm soát đầy đủ.

### 13.4. Dấu hiệu nên chuyển khỏi seed

Xem xét nguồn quản trị chuyên dụng khi:

- Tập dữ liệu trở nên lớn hoặc nạp bằng seed gây chi phí không phù hợp.
- Nhiều người nghiệp vụ cần sửa đồng thời mà không dùng quy trình code.
- Cần hiệu lực, audit hoặc phê duyệt ở mức từng dòng phức tạp.
- Cần đổi thường xuyên hơn nhịp triển khai mã.
- Dữ liệu có yêu cầu bảo mật không phù hợp vòng đời repository.
- Có nhiều ứng dụng cần dùng cùng một nguồn tham chiếu chính thức.

Khi chuyển cơ chế, vẫn giữ grain, khóa, nguồn gốc, kiểm tra chất lượng và chính sách unknown. Thay công cụ quản lý không làm những yêu cầu đó biến mất.

## 14. Bài tập

Dùng fixture chính R1/R2 với sáu đơn O1–O6, trừ bài nói rõ ví dụ hiệu lực T1/T2. Không cộng hai ca độc lập.

### Bài 1 — Chọn dữ liệu nào phù hợp làm seed

Đánh giá các trường hợp:

1. Bảng mã quốc gia nhỏ, ít đổi, không có PII.
2. Danh sách khách hàng thật gồm tên, email và số điện thoại.
3. File giao dịch đơn hàng xuất mỗi giờ.
4. Danh mục nhóm nghiệp vụ nhỏ, đổi theo một quy trình triển khai.
5. Password kết nối warehouse.
6. Bảng giá được nhiều nhân viên sửa nhiều lần trong ngày và cần lịch sử từng thay đổi.

Với mỗi trường hợp, nêu seed có phù hợp không hoặc điều kiện cần làm rõ.

### Bài 2 — Xác định khóa và kiểu

Theo seed R1:

1. Grain là gì?
2. Có nên đặt unique cho riêng status_code không?
3. Tại sao web/001 và app/001 không trùng khóa?
4. Vì sao status_code cần là chuỗi?
5. Nếu nạp mã 001 thành số 1 rồi cast về text, có tự khôi phục đúng mã không?

### Bài 3 — Phân tích join sai

Một người viết:

```sql
select
    o.order_id,
    o.amount_vnd,
    m.status_group
from {{ ref('stg_orders') }} as o
join {{ ref('ref_order_status_map') }} as m
    on o.status_code = m.status_code
```

1. Thiếu thành phần nào trong điều kiện join?
2. Dòng nào của fixture có thể khớp nhiều mapping?
3. Join loại này có giữ O6 không?
4. Với R1, tính số dòng và tổng amount_vnd của kết quả truy vấn trên.
5. Vì sao count(distinct order_id) hoặc DISTINCT không phải cách sửa đúng?

### Bài 4 — Tính coverage và chỉ tiêu

Với SQL left join đúng và seed R1:

1. Có bao nhiêu dòng enriched?
2. Đơn nào unmapped và tổng tiền unmapped là bao nhiêu?
3. Doanh số phần đã biết là bao nhiêu?
4. Có được công bố con số đó như kết quả đầy đủ theo chính sách strict không?
5. Nếu coalesce is_revenue null thành false, thông tin gì bị mất?

### Bài 5 — Phát hành R2

Chủ sở hữu mã xác nhận web/999 là paid. Nhóm phát hành R2 như bài.

1. Khóa nào được thêm và những khóa nào đổi nghĩa?
2. Vì sao năm dòng cũ cũng đổi reference_version sang R2?
3. Sau rebuild đầy đủ, tính số đơn, số unknown, doanh số, phần không doanh số và tổng tiền.
4. Nếu chỉ nạp R2 nhưng không làm mới table enriched, có bảo đảm O6 đã dùng R2 không?
5. Nếu enriched incremental chỉ chọn order updated mới, cần đánh giá gì?

### Bài 6 — Hiệu lực theo thời gian

Chỉ dùng ca T1/T2 với web/777:

1. Grain bảng mapping lịch sử khác bảng hiện tại thế nào?
2. T1 ngày 30/06/2026 khớp dòng nào?
3. T2 ngày 01/07/2026 khớp dòng nào?
4. Tổng tiền tính doanh số của hai đơn là bao nhiêu?
5. Vì sao cần khoảng nửa mở và test không chồng lấn?
6. Git có các phiên bản CSV có tự làm SQL hiện tại join theo hiệu lực không?

### Bài 7 — Kiểm tra và phạm vi lệnh

Đánh giá:

1. “dbt seed thành công nên khóa mapping chắc chắn duy nhất.”
2. “dbt run downstream tự nạp seed CSV mới.”
3. “dbt seed chọn seed+ thì mọi model downstream đều được build.”
4. “Test seed pass nhưng coverage fail là điều có thể xảy ra.”
5. “Một data test fail sẽ tự rollback mọi seed/model đã commit trong job.”

Nêu cách kiểm tra phù hợp thay cho những kết luận thiếu cơ sở.

### Bài 8 — Kế hoạch thay đổi có kiểm soát

Thiết kế một kế hoạch cho lần đổi reference data tiếp theo, gồm:

- Người xác nhận ý nghĩa.
- Diff nội dung và phạm vi ảnh hưởng.
- Kiểm tra cấu trúc, coverage và số liệu.
- Revision/release thực tế sau nạp.
- Cách làm mới output đã lưu.
- Quyền sửa/nạp và giới hạn job cạnh tranh.
- Điều kiện công bố và cách quay lại nếu sai.

Không cần thực hiện các bước trên hệ thống thật; mô tả dữ kiện và bằng chứng cần có.

## 15. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Trường hợp | Đánh giá |
|---|---|
| Mã quốc gia nhỏ/ít đổi | Thường phù hợp nếu có nguồn gốc và quy trình cập nhật |
| Khách hàng có thông tin cá nhân | Không phù hợp đưa vào repository seed theo tình huống; cần nguồn và quản lý truy cập phù hợp |
| Giao dịch xuất mỗi giờ | Nên dùng ingestion, không dùng seed như pipeline giao dịch |
| Nhóm nghiệp vụ nhỏ | Có thể phù hợp nếu nhịp thay đổi và ownership rõ |
| Password | Không dùng seed; dùng cơ chế quản lý bí mật |
| Bảng giá sửa nhiều lần/ngày | Thường cần hệ thống quản trị có audit/hiệu lực; làm rõ yêu cầu trước khi chọn seed |

Quyết định không chỉ dựa trên số dòng. Cần xét nhạy cảm, tần suất, lịch sử, người sửa và vòng đời triển khai.

### Đáp án bài 2

Grain là một dòng/cặp source_system và status_code trong bản phát hành hiện tại. Khóa ghép của R1 là hai cột đó.

Không đặt unique riêng cho status_code vì 001 có ở cả web và app, với nghĩa khác nhau. Hai dòng không trùng khóa vì source_system khác.

Status code là mã định danh chuỗi; số 0 đầu là một phần giá trị. Số 1 cast thành text là “1”, không tự thành “001”. Chỉ padding khi có hợp đồng rõ; cấu hình đúng kiểu trước khi mất thông tin là cách cần làm.

### Đáp án bài 3

Điều kiện thiếu source_system.

O1 và O4 đều có mã 001. Mỗi đơn khớp cả web/001 và app/001 nên tạo hai dòng. O2, O3 và O5 mỗi đơn khớp một dòng. O6 mã 999 không khớp và bị inner join loại.

Số dòng kết quả là `2 + 1 + 1 + 2 + 1 = 7`. Tổng tiền là:

```text
2 × 40000 + 100000 + 30000 + 2 × 70000 + 20000
= 370000 đồng
```

Kết quả vừa mất O6 vừa nhân dòng cho O1/O4. Count distinct order_id chỉ thấy 5 order_id, không xử lý được số tiền bị nhân. DISTINCT có thể không gộp các dòng vì nhóm trạng thái khác nhau, và dù có gộp một số trường hợp vẫn không khôi phục điều kiện join đúng.

Sửa bằng khóa đầy đủ và left join theo chính sách giữ unknown, rồi kiểm tra grain/coverage.

### Đáp án bài 4

Enriched có 6 dòng, 6 order_id. O6 là unmapped, số tiền 50000 đồng.

Doanh số phần đã biết là O2 100000 cộng O4 70000 bằng 170000 đồng. Không công bố như kết quả đầy đủ theo strict vì chưa biết cách tính O6.

Coalesce null thành false làm mất trạng thái “chưa biết quy tắc”, biến nó thành “đã xác nhận không tính doanh số”. Giữ mapping_state và giá trị null giúp ngăn suy diễn đó.

### Đáp án bài 5

Thêm khóa web/999; không đổi nghĩa năm khóa hiện có. reference_version là nhãn bản phát hành đầy đủ nên mọi dòng của bảng hiện tại cùng mang R2.

Kết quả sau rebuild:

| Đại lượng | Giá trị |
|---|---:|
| Số đơn | 6 |
| Unknown | 0 |
| Doanh số | 220000 đồng |
| Phần không doanh số | 90000 đồng |
| Tổng tiền | 310000 đồng |

Chỉ nạp seed không bảo đảm table enriched đã được tính lại. Với incremental, phải xác định mọi đơn/partition bị tác động bởi mapping mới, kể cả các đơn không có updated_at mới; chọn rebuild hoặc backfill phù hợp và làm mới downstream đã lưu.

### Đáp án bài 6

Grain lịch sử thêm valid_from vào source_system/status_code. Một mã có thể có nhiều khoảng nên khóa hai cột không còn duy nhất.

T1 khớp khoảng [2026-01-01,2026-07-01), nhóm review, không tính doanh số. T2 khớp khoảng từ 2026-07-01 trở đi, nhóm paid, tính 90000 đồng.

Tổng doanh số của ca riêng này là 90000 đồng.

Khoảng nửa mở giúp biên 01/07 chỉ khớp một phía. Test không chồng lấn ngăn một giao dịch khớp nhiều khoảng; unique khóa lịch sử không đủ để chứng minh điều đó.

Git lưu tệp nhưng không tự thêm điều kiện temporal vào SQL. Phải có dữ liệu hiệu lực và điều kiện join tương ứng.

### Đáp án bài 7

1. Không đủ. Nạp thành công không thay test khóa; chạy các kiểm tra not_null, khóa ghép và miền giá trị.
2. Không. Run model có thể đọc seed đã tồn tại; cần nạp seed hoặc dùng build với phạm vi thích hợp.
3. Không. Lệnh seed chỉ xử lý seed trong tập phù hợp, không chạy model downstream.
4. Có. Seed R1 đúng cấu trúc nhưng chưa bao phủ web/999 nên coverage fail.
5. Không. Cần xem trạng thái commit thực tế và cơ chế chấp nhận/công bố; test fail không tự khôi phục mọi tài nguyên đã thay.

Kiểm tra phạm vi bằng ls, đọc log và đối chiếu dữ liệu thực tế, không chỉ suy từ câu lệnh hoặc một trạng thái tổng.

### Đáp án bài 8

Một kế hoạch có thể gồm:

| Nội dung | Bằng chứng cần có |
|---|---|
| Ý nghĩa thay đổi | Mã/hệ thống, người sở hữu và quyết định nghiệp vụ |
| Diff | Khóa thêm/xóa/đổi nghĩa, cột/kiểu thay đổi |
| Phạm vi tác động | Model downstream và tập giao dịch/partition chịu ảnh hưởng |
| Kiểm tra seed | Không rỗng, đúng release, khóa/miền/kiểu hợp lệ |
| Kiểm tra kết quả | Grain, coverage, tổng và các trường hợp đại diện |
| Triển khai | Mã revision, release, target, seed thực tế sau nạp |
| Backfill | Phương án làm mới output đã lưu và bằng chứng bao phủ |
| Quyền/cạnh tranh | Danh tính được nạp, quyền đọc và một đường triển khai được quản lý |
| Công bố | Điều kiện chấp nhận và bộ dữ liệu người đọc sẽ dùng |
| Quay lại | Phiên bản khôi phục, output cần tính lại, cách đối chiếu và lưu audit |

Phạm vi kiểm soát nên phù hợp quy mô dự án. Điều cốt yếu là không để một thay đổi CSV âm thầm đổi ý nghĩa dữ liệu mà thiếu người xác nhận, kiểm tra và bằng chứng phiên bản.

## 16. Những câu hỏi cần trả lời trước khi dùng seed trong báo cáo

- Một dòng đại diện cho mã hiện tại hay một khoảng hiệu lực?
- Khóa có bao gồm hệ thống sở hữu mã không?
- Những mã trông như số đã được giữ đúng dạng chuỗi chưa?
- Kiểm tra cấu trúc và kiểm tra độ bao phủ có được tách rõ không?
- Unknown được giữ, báo cáo và xử lý theo chính sách nào?
- Seed thực tế trong warehouse thuộc revision/release nào?
- Model incremental và các tổng đã lưu có cần backfill khi mapping đổi không?
- Ai có quyền sửa nội dung và ai xác nhận ý nghĩa?
- Nếu triển khai lỗi, người đọc có thể thấy bộ seed/output chưa cùng phiên bản không?
- Có đủ dữ liệu và bằng chứng để tái hiện hoặc khôi phục kết quả không?

Một seed được quản lý tốt giúp các quy tắc tham chiếu trở thành phần rõ ràng của mô hình dữ liệu. Giá trị của nó nằm ở nội dung có chủ sở hữu, grain đúng, kiểm tra có mục đích và quá trình thay đổi có thể truy vết, chứ không chỉ ở việc nạp thành công một tệp CSV.
