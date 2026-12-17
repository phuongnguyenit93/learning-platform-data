# Sử dụng unit test cho logic biến đổi khi phiên bản hỗ trợ

## 1. Kiểm tra logic trước khi đưa vào dữ liệu lớn

Một model dbt có thể tạo bảng thành công nhưng vẫn sai ở những trường hợp ít xuất hiện: đơn đúng ngưỡng miễn phí bị tính phí, null bị hiểu như số 0 hoặc một nhánh CASE được đặt sai thứ tự. Chờ dữ liệu thực tế tạo ra đúng tình huống lỗi thường khiến phản hồi chậm và khó tái hiện.

Unit test giúp đưa một tập đầu vào nhỏ, cố định vào logic model rồi so kết quả với đầu ra mong đợi. Người viết có thể kiểm tra các trường hợp biên trước khi materialize model đầy đủ.

Unit test tích hợp được dbt giới thiệu từ v1.8. Trước khi dùng, cần kiểm tra engine, adapter và phiên bản thực tế, thay vì chỉ nhìn cú pháp trong một bài hướng dẫn. [Hướng dẫn unit tests của dbt](https://docs.getdbt.com/docs/build/unit-tests).

Bài này dùng ví dụ tính phí giao hàng theo vùng và giá trị giỏ hàng. Các fixture hoàn toàn tự chứa, dùng dữ liệu tổng hợp. Phần sau bổ sung một ví dụ incremental nhỏ để phân biệt kiểm tra SQL của model với kiểm tra thao tác ghi thật vào bảng.

Mục tiêu là biết chọn những quy tắc đáng kiểm tra, viết `given`/`expect` rõ ràng, chạy test trong môi trường phù hợp và diễn giải đúng giới hạn của một kết quả pass.

## 2. Unit test, data test và kiểm thử tích hợp trả lời khác nhau

| Loại kiểm tra | Đầu vào | Câu hỏi chính | Ví dụ |
|---|---|---|---|
| Unit test | Fixture nhỏ, cố định | Với đầu vào này, logic model có trả đúng kết quả không? | Giỏ 500000 đồng ở metro có phí 0 không? |
| Data test | Dữ liệu đang có trong relation | Dữ liệu hiện tại có vi phạm giả định không? | Khóa đơn có trùng, phí có âm, vùng có được ánh xạ không? |
| Kiểm thử tích hợp | Model/nguồn và thao tác thật trong môi trường thử | Các thành phần có làm việc đúng cùng nhau không? | Incremental ghi, replay và quyền tạo/thay bảng có đúng không? |
| Kiểm tra vận hành | Trạng thái job, nguồn, thời gian và publication | Dữ liệu có hoàn tất, đúng hạn và được công bố đúng không? | Job hoàn tất nhưng bảng nguồn đã đủ kỳ chưa? |

Một unit test dùng hai dòng rule duy nhất không chứng minh bảng rule production không có khóa trùng. Một data test not_null pass cũng không chứng minh điều kiện miễn phí đã dùng `>=` thay vì `>`.

Các kiểm tra bổ sung cho nhau. Không dùng một loại để tuyên bố thay thế mọi loại còn lại.

Một khác biệt dễ gây nhầm:

- Singular data test thường là câu SQL trả về **các dòng vi phạm**; 0 dòng là không tìm thấy vi phạm theo truy vấn.
- Unit test khai báo **đầu vào và đầu ra đúng** cho logic model; `expect.rows: []` có nghĩa model phải trả một tập rỗng trong ca đó.

Đặt nhầm một tập đầu ra đúng vào thư mục data tests không biến nó thành unit test tích hợp.

## 3. Kiểm tra khả năng hỗ trợ trước khi viết YAML

### 3.1. Ghi nhận bộ phiên bản đang dùng

Trong môi trường thực hành:

```bash
dbt --version
dbt test --help
```

Ghi lại engine, adapter và phiên bản tương thích. Khi tổ chức dùng release track, cần biết track và tính năng được cung cấp cho môi trường đó.

Không suy rằng số phiên bản dbt tối thiểu là điều kiện đủ cho mọi model. Có những giới hạn theo loại SQL, materialization, fixture và adapter.

### 3.2. Phạm vi model của ví dụ

Ví dụ chính là SQL model trong project hiện tại, dùng join có alias và các biểu thức CASE thông thường. Nó không dùng recursive SQL, truy vấn introspection hoặc materialized view.

Theo tài liệu unit test, những đặc điểm như loại model, nơi khai báo test và việc liệt kê input ref/source cần tuân thủ điều kiện hỗ trợ. YAML unit test nằm trong `model-paths`, thường là `models/`. [Tài liệu thuộc tính unit_tests](https://docs.getdbt.com/reference/resource-properties/unit-tests).

Các giới hạn có thể thay đổi theo phiên bản. Với model có STRUCT/nested types hoặc đầu vào ephemeral, kiểm tra hướng dẫn adapter/fixture tương ứng trước khi áp dụng ví dụ.

### 3.3. Unit test mặc định vẫn có thể cần warehouse

Fixture nhỏ không có nghĩa lệnh luôn chạy hoàn toàn offline. Trong đường chạy thông thường, dbt dùng môi trường dữ liệu để thực thi SQL test và có thể cần metadata của các relation cha.

Một số phiên bản/engine có thêm khả năng thực thi khác. Bài không giả định các tính năng thử nghiệm hoặc local compute; các ví dụ dùng đường kiểm tra PostgreSQL trong môi trường dev/CI đã cấu hình.

Không cấp credential production cho một tiến trình chỉ vì nó đang “chạy test”. Mã model, macro và các bước của job vẫn phải phù hợp mức quyền được cấp.

### 3.4. Nếu chưa được hỗ trợ

Nếu phiên bản hoặc adapter chưa hỗ trợ ca cần dùng:

- Không thêm `unit_tests:` vào một phiên bản không hiểu cú pháp rồi coi việc bỏ qua là test pass.
- Có thể lập kế hoạch nâng cấp trong môi trường thử, đối chiếu thay đổi adapter.
- Có thể dùng một dự án/schema thử với fixture và câu truy vấn đối chiếu, hoặc công cụ kiểm thử phù hợp đã được nhóm chấp nhận.
- Phân biệt rõ cơ chế thay thế đó với unit test tích hợp của dbt.

Kiểm tra chưa chạy vì thiếu hỗ trợ phải được báo là chưa được xác minh bằng cơ chế đó, không ghi nhận như một kết quả thành công.

## 4. Fixture chính: báo giá phí giao hàng

### 4.1. Grain và đầu vào

Model `int_shipping_quotes` có grain **một dòng/yêu cầu báo giá**, khóa `request_id`.

Nó đọc hai model cha:

1. `stg_checkout_requests`:
   - `request_id`: chuỗi, không null, duy nhất trong hợp đồng dữ liệu.
   - `destination_zone`: mã vùng có thể có khoảng trắng/casing hoặc null.
   - `order_status`: trạng thái có thể có khoảng trắng/casing hoặc null.
   - `basket_vnd`: giá trị giỏ, đơn vị đồng Việt Nam; có thể null/sai để model phân loại.
2. `stg_shipping_rules`:
   - `zone_code`: mã vùng chuẩn, không null và duy nhất.
   - `free_from_vnd`: ngưỡng miễn phí, không null, không âm.
   - `base_fee_vnd`: phí dưới ngưỡng, không null, không âm.

Fixture rule:

| zone_code | free_from_vnd | base_fee_vnd |
|---|---:|---:|
| metro | 500000 | 30000 |
| remote | 1000000 | 60000 |

Quy tắc không bao gồm thuế, khuyến mại khác, khối lượng hay tiền tệ khác. Không suy từ ví dụ này sang một chính sách vận chuyển thực tế.

### 4.2. Thứ tự ưu tiên nghiệp vụ

Model xử lý theo thứ tự:

1. Chuẩn hóa zone và status bằng trim/lower.
2. Nếu status khác confirmed hoặc null: `quote_status = 'not_ready'`, phí null.
3. Nếu basket null hoặc âm: `invalid_amount`, phí null.
4. Nếu không tìm thấy rule vùng: `unknown_zone`, phí null.
5. Nếu basket **lớn hơn hoặc bằng** ngưỡng: `free`, phí 0.
6. Còn lại: `charged`, phí bằng base_fee_vnd.

Thứ tự là một phần của hợp đồng. Một yêu cầu cancelled có basket âm vẫn là not_ready theo quy tắc này. Một yêu cầu confirmed ở vùng chưa biết nhưng basket âm là invalid_amount trước khi xét unknown_zone.

Không dùng null và 0 thay thế nhau:

- Phí 0 nghĩa đã xác định được báo giá miễn phí.
- Phí null nghĩa chưa có báo giá hợp lệ theo trạng thái phân loại.

### 4.3. Ma trận kết quả mong đợi

| Mã | Zone đầu vào | Status | Basket, đồng | Kết quả | Phí, đồng |
|---|---|---|---:|---|---:|
| Q1 | ` METRO ` | confirmed | 499999 | charged | 30000 |
| Q2 | metro | confirmed | 500000 | free | 0 |
| Q3 | remote | confirmed | 999999 | charged | 60000 |
| Q4 | remote | confirmed | 1000000 | free | 0 |
| Q5 | metro | confirmed | null | invalid_amount | null |
| Q6 | island | confirmed | -1 | invalid_amount | null |
| Q7 | island | confirmed | 300000 | unknown_zone | null |
| Q8 | null | confirmed | 100000 | unknown_zone | null |
| Q9 | metro | cancelled | 600000 | not_ready | null |
| Q10 | metro | null | -1 | not_ready | null |

Bốn dòng Q1–Q4 có tổng phí xác định là **90000 đồng**. Các dòng Q5–Q10 không có báo giá, nên không dùng một phép sum bỏ null để kết luận chúng đã được tính phí đầy đủ.

Mỗi dòng tồn tại vì nó kiểm tra một nhánh hoặc ranh giới. Không cần tạo hàng nghìn dòng ngẫu nhiên để chứng minh riêng lỗi `>` so với `>=`.

## 5. Model SQL được kiểm tra

### 5.1. Khai báo hai source cho môi trường thực hành

`models/staging/_shop__sources.yml`:

```yaml
version: 2

sources:
  - name: shop
    schema: landing_shop
    tables:
      - name: checkout_requests
      - name: shipping_rules
```

Hai bảng nguồn vật lý phải được chuẩn bị bởi môi trường thực hành. Unit test sẽ mock đầu vào trực tiếp của model mục tiêu; khai báo source không tự tạo dữ liệu thật hoặc bỏ yêu cầu metadata của adapter.

### 5.2. Hai model staging tạo giao diện có kiểu

`models/staging/stg_checkout_requests.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(request_id as text) as request_id,
    cast(destination_zone as text) as destination_zone,
    cast(order_status as text) as order_status,
    cast(basket_vnd as bigint) as basket_vnd
from {{ source('shop', 'checkout_requests') }}
```

`models/staging/stg_shipping_rules.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(zone_code as text) as zone_code,
    cast(free_from_vnd as bigint) as free_from_vnd,
    cast(base_fee_vnd as bigint) as base_fee_vnd
from {{ source('shop', 'shipping_rules') }}
```

Fixture của unit test được đưa vào tại hai điểm `ref()` này. Test của `int_shipping_quotes` không tự kiểm tra cả logic cast/đọc source của staging. Nếu staging chứa logic đáng kiểm tra, tạo ca cho chính staging ở đúng ranh giới.

### 5.3. Nội dung int_shipping_quotes.sql

`models/intermediate/int_shipping_quotes.sql`:

```sql
{{ config(materialized='table') }}

with requests as (
    select
        q.request_id,
        lower(trim(q.destination_zone)) as zone_code,
        lower(trim(q.order_status)) as normalized_status,
        q.basket_vnd
    from {{ ref('stg_checkout_requests') }} as q
),

rules as (
    select
        r.zone_code,
        r.free_from_vnd,
        r.base_fee_vnd
    from {{ ref('stg_shipping_rules') }} as r
),

classified as (
    select
        q.request_id,
        q.zone_code,
        q.basket_vnd,
        r.base_fee_vnd,
        case
            when q.normalized_status is null
              or q.normalized_status <> 'confirmed'
                then 'not_ready'
            when q.basket_vnd is null
              or q.basket_vnd < 0
                then 'invalid_amount'
            when r.zone_code is null
                then 'unknown_zone'
            when q.basket_vnd >= r.free_from_vnd
                then 'free'
            else 'charged'
        end as quote_status
    from requests as q
    left join rules as r
        on q.zone_code = r.zone_code
)

select
    request_id,
    zone_code,
    quote_status,
    case
        when quote_status = 'free' then cast(0 as bigint)
        when quote_status = 'charged' then base_fee_vnd
        else cast(null as bigint)
    end as shipping_fee_vnd
from classified
```

Các relation tham gia join đều có alias. Left join giữ cả yêu cầu chưa có rule. Model giả định bảng rules đúng grain và giá trị như hợp đồng; unit test không âm thầm sửa hoặc chọn một rule khi nguồn có khóa trùng.

Kiểu text/bigint và các hàm trong ví dụ dùng PostgreSQL. Khi chuyển adapter phải đối chiếu SQL/kiểu và fixture theo engine thực tế.

## 6. Unit test đầu tiên: đúng phía của ngưỡng

### 6.1. YAML nằm bên model, không đặt ở tests/

`models/intermediate/_shipping_unit_tests.yml`:

```yaml
version: 2

unit_tests:
  - name: shipping_quotes_thresholds
    model: int_shipping_quotes
    given:
      - input: ref('stg_checkout_requests')
        rows:
          - request_id: Q1
            destination_zone: ' METRO '
            order_status: confirmed
            basket_vnd: 499999
          - request_id: Q2
            destination_zone: metro
            order_status: confirmed
            basket_vnd: 500000
          - request_id: Q3
            destination_zone: remote
            order_status: confirmed
            basket_vnd: 999999
          - request_id: Q4
            destination_zone: remote
            order_status: confirmed
            basket_vnd: 1000000
      - input: ref('stg_shipping_rules')
        rows:
          - zone_code: metro
            free_from_vnd: 500000
            base_fee_vnd: 30000
          - zone_code: remote
            free_from_vnd: 1000000
            base_fee_vnd: 60000
    expect:
      rows:
        - {request_id: Q1, zone_code: metro, quote_status: charged, shipping_fee_vnd: 30000}
        - {request_id: Q2, zone_code: metro, quote_status: free, shipping_fee_vnd: 0}
        - {request_id: Q3, zone_code: remote, quote_status: charged, shipping_fee_vnd: 60000}
        - {request_id: Q4, zone_code: remote, quote_status: free, shipping_fee_vnd: 0}
```

`name` đặt tên ca; `model` là model mục tiêu; `given` thay đầu vào trực tiếp; `expect` mô tả kết quả đúng.

`input` là chuỗi biểu diễn lời gọi `ref('...')`, không có dấu `{{ }}` như trong model SQL. Nếu model đọc source trực tiếp, dùng chuỗi `source('source_name', 'table_name')` tương ứng. [Tài liệu input của unit test](https://docs.getdbt.com/reference/resource-properties/unit-test-input).

Bài khai báo mọi cột đầu ra trong expect để cả mã vùng chuẩn hóa, trạng thái và phí đều thuộc phạm vi kiểm tra. Không so riêng tổng phí rồi bỏ qua việc một yêu cầu bị tính sai và được bù bởi yêu cầu khác.

### 6.2. Test này bắt được những sai lệch nào?

| Thay đổi sai trong SQL | Ca có thể phát hiện |
|---|---|
| Dùng `>` thay `>=` | Q2 và Q4 |
| Quên lower/trim vùng | Q1 |
| Dùng cùng ngưỡng cho mọi vùng | Q3 hoặc Q4 |
| Luôn trả base fee | Q2/Q4 |
| Luôn trả 0 cho vùng đã biết | Q1/Q3 |

Đầu ra mong đợi được tính từ hợp đồng nghiệp vụ, không được sinh bằng chính CASE của model rồi chép lại như một “oracle”.

Không kiểm tra bản thân phép so sánh bigint của warehouse. Giá trị của ca nằm ở việc quy tắc cụ thể của dự án dùng đúng ngưỡng và đúng vùng.

## 7. Kiểm tra null, nhánh lỗi và thứ tự ưu tiên

Thêm ca sau vào cùng danh sách `unit_tests` của file đã tạo; không tạo thêm một khóa YAML `unit_tests` trùng trong cùng tài liệu:

```yaml
  - name: shipping_quotes_invalid_unknown_and_not_ready
    model: int_shipping_quotes
    given:
      - input: ref('stg_checkout_requests')
        rows:
          - {request_id: Q5, destination_zone: metro, order_status: confirmed, basket_vnd: null}
          - {request_id: Q6, destination_zone: island, order_status: confirmed, basket_vnd: -1}
          - {request_id: Q7, destination_zone: island, order_status: confirmed, basket_vnd: 300000}
          - {request_id: Q8, destination_zone: null, order_status: confirmed, basket_vnd: 100000}
          - {request_id: Q9, destination_zone: metro, order_status: cancelled, basket_vnd: 600000}
          - {request_id: Q10, destination_zone: metro, order_status: null, basket_vnd: -1}
      - input: ref('stg_shipping_rules')
        rows:
          - {zone_code: metro, free_from_vnd: 500000, base_fee_vnd: 30000}
          - {zone_code: remote, free_from_vnd: 1000000, base_fee_vnd: 60000}
    expect:
      rows:
        - {request_id: Q5, zone_code: metro, quote_status: invalid_amount, shipping_fee_vnd: null}
        - {request_id: Q6, zone_code: island, quote_status: invalid_amount, shipping_fee_vnd: null}
        - {request_id: Q7, zone_code: island, quote_status: unknown_zone, shipping_fee_vnd: null}
        - {request_id: Q8, zone_code: null, quote_status: unknown_zone, shipping_fee_vnd: null}
        - {request_id: Q9, zone_code: metro, quote_status: not_ready, shipping_fee_vnd: null}
        - {request_id: Q10, zone_code: metro, quote_status: not_ready, shipping_fee_vnd: null}
```

### 7.1. Tại sao cần Q6 và Q10?

Q6 vừa có vùng chưa biết vừa có amount âm. Theo hợp đồng, invalid_amount có ưu tiên trước unknown_zone. Nếu SQL đổi thứ tự hai nhánh, ca này sẽ phát hiện sự thay đổi.

Q10 vừa thiếu status vừa có amount âm. Nó phải là not_ready. Một ca chỉ chứa status null nhưng basket dương sẽ không chứng minh thứ tự ưu tiên giữa hai điều kiện lỗi.

Một test có nhiều dòng vẫn nên có một chủ đề rõ. Khi quy tắc tăng phức tạp, có thể tách các nhóm nhánh thành những ca độc lập để lỗi dễ xác định.

### 7.2. Null thật khác chuỗi "null"

Trong YAML:

```yaml
basket_vnd: null
```

là giá trị thiếu. Còn:

```yaml
basket_vnd: 'null'
```

là một chuỗi ký tự, có thể gây lỗi ép kiểu hoặc không mô tả tình huống mong muốn.

Tương tự, không dùng chuỗi rỗng như đại diện tùy ý cho null. Chuỗi zone rỗng sau trim là một mã chưa ánh xạ trong model này, không tự trở thành SQL null.

Nếu có mã như `001`, nên quote trong fixture khi nó có nghĩa chuỗi. Với ngày, timestamp và số thập phân, cần biểu diễn có chủ đích và xác nhận kiểu trên adapter.

### 7.3. Không coalesce để làm test dễ pass

Nếu SQL biến mọi phí null thành 0, các ca lỗi trở thành một “báo giá miễn phí” dù chưa đủ điều kiện tính. Đây là thay đổi nghĩa dữ liệu.

Kết quả đúng phải được quyết định từ hợp đồng trước khi xem output thực tế. Khi test fail, đọc diff để biết SQL sai, fixture sai kiểu hay quy tắc đã đổi; không thay expect bằng actual chỉ để có trạng thái xanh.

## 8. Hai ca rỗng có ý nghĩa khác nhau

### 8.1. Không có yêu cầu thì không tạo dòng giả

Thêm vào danh sách unit_tests:

```yaml
  - name: shipping_quotes_no_requests
    model: int_shipping_quotes
    given:
      - input: ref('stg_checkout_requests')
        rows: []
      - input: ref('stg_shipping_rules')
        rows:
          - {zone_code: metro, free_from_vnd: 500000, base_fee_vnd: 30000}
          - {zone_code: remote, free_from_vnd: 1000000, base_fee_vnd: 60000}
    expect:
      rows: []
```

Model phải trả 0 dòng. Không được tự tạo một dòng tổng mặc định hoặc một request null chỉ vì bảng rules có dữ liệu.

Đầu vào rỗng vẫn cần schema/kiểu để engine hiểu model. Fixture `rows: []` không thay thế yêu cầu metadata của môi trường.

### 8.2. Không có rule vẫn phải giữ yêu cầu

Ca này kiểm tra một lỗi khác: dùng inner join hoặc một điều kiện WHERE trên rule làm rơi dòng.

Tạo fixture SQL minh họa tại `tests/fixtures/shipping_rules_empty.sql`:

```sql
select
    cast(null as text) as zone_code,
    cast(null as bigint) as free_from_vnd,
    cast(null as bigint) as base_fee_vnd
where false
```

Nó mô tả một relation rỗng với đủ ba cột của input rules. Không phải một bảng thực sự có một dòng null.

Ca unit test:

```yaml
  - name: shipping_quotes_keep_requests_without_rules
    model: int_shipping_quotes
    given:
      - input: ref('stg_checkout_requests')
        rows:
          - {request_id: Q11, destination_zone: metro, order_status: confirmed, basket_vnd: 500000}
      - input: ref('stg_shipping_rules')
        format: sql
        fixture: shipping_rules_empty
    expect:
      rows:
        - {request_id: Q11, zone_code: metro, quote_status: unknown_zone, shipping_fee_vnd: null}
```

Tên fixture không có đuôi `.sql` trong YAML. Đường dẫn fixture phải theo cấu hình/thư mục fixture mà phiên bản dbt dùng. Bài dùng quy ước `tests/fixtures/`.

Trong ca này không có rule metro nên không được kết luận miễn phí chỉ vì basket bằng 500000. Ngưỡng là dữ liệu rule; không có rule thì model phải báo unknown_zone.

### 8.3. Chọn dict, CSV hay SQL

| Format | Khi phù hợp | Điều cần chú ý |
|---|---|---|
| dict | Vài dòng, muốn đọc ngay trong YAML | Quote chuỗi có nghĩa định danh; null/số/boolean đúng kiểu |
| CSV | Tập fixture dạng bảng thuận tiện theo dõi | Header, quoting, delimiter và kiểu được hiểu đúng |
| SQL | Cần cast rõ kiểu hoặc biểu diễn tập rỗng/phức tạp | Dùng cú pháp adapter; cung cấp đủ các cột cần theo yêu cầu format |

dbt hỗ trợ các format dict, CSV và SQL; SQL fixture yêu cầu mô tả đầy đủ cột của input. [Tài liệu data formats cho unit test](https://docs.getdbt.com/reference/resource-properties/data-formats).

Nếu parent là ephemeral, đọc yêu cầu fixture SQL của phiên bản đang dùng trước khi áp dụng một ca dict có sẵn. Không chuyển materialization rồi mặc định fixture còn hoạt động giống cũ.

Giữ fixture nhỏ và gần ca kiểm tra. Không dùng một CSV khổng lồ chia sẻ cho mọi test khiến người đọc không biết dòng nào là điều kiện quyết định.

## 9. Chuẩn bị môi trường và chạy đúng phạm vi

### 9.1. Direct parents cần giao diện mà dbt nhận diện được

Trong đường chạy ví dụ, các model cha trực tiếp phải tồn tại để dbt lấy thông tin schema. Có thể chuẩn bị chúng rỗng trong schema dev/CI:

```bash
dbt run --target dev --select "stg_checkout_requests stg_shipping_rules" --empty
```

Điều kiện là target dev đã trỏ đúng schema riêng, nguồn vật lý/cột tồn tại và quyền phù hợp. `--empty` không tạo source bị thiếu và không kiểm chứng dữ liệu production. [Hướng dẫn chuẩn bị parents cho unit tests](https://docs.getdbt.com/docs/build/unit-tests).

Đây vẫn là câu lệnh thực thi SQL và có thể tạo/thay relation trong target. Không chạy nó lên output đang phục vụ để “chỉ kiểm tra nhanh”.

Các ví dụ không có hook hoặc truy vấn introspection tùy biến. Với dự án có các thành phần đó, cần xét tác động ngoài việc giới hạn dòng của ref/source.

### 9.2. Xem test được chọn

```bash
dbt ls --target dev --select "int_shipping_quotes,test_type:unit" --output name
```

Dấu phẩy nối hai điều kiện là giao: lấy unit tests của model mục tiêu. Nếu dùng dấu cách, người đọc phải tính lại ý nghĩa phạm vi thay vì cho rằng nó là cùng biểu thức.

Sau khi thêm đủ bốn ca của phần chính, tập dự kiến gồm:

```text
shipping_quotes_thresholds
shipping_quotes_invalid_unknown_and_not_ready
shipping_quotes_no_requests
shipping_quotes_keep_requests_without_rules
```

Tập thực tế còn phụ thuộc project và cấu hình. Không ghi nhận test đã chạy chỉ vì YAML tồn tại hoặc lệnh ls thấy tên.

### 9.3. Các cách thực thi

Chạy một ca:

```bash
dbt test --target dev --select "shipping_quotes_thresholds"
```

Chạy unit tests của model:

```bash
dbt test --target dev --select "int_shipping_quotes,test_type:unit"
```

Chạy toàn bộ unit tests được chọn theo project hiện tại:

```bash
dbt test --target dev --select "test_type:unit"
```

Muốn chạy riêng data tests, dùng `test_type:data`. Lệnh test có thể chạy cả unit và data tests; chọn theo model đơn thuần không nên được diễn giải mặc nhiên là “chỉ unit”. [Tài liệu lệnh test](https://docs.getdbt.com/reference/commands/test).

Các lệnh trong bài là hướng dẫn thực hành, không phải lời khẳng định đã được chạy trên một warehouse thật.

### 9.4. Kết hợp với build

Khi build có unit tests được chọn, dbt kiểm tra logic unit trước khi materialize model đó, rồi chạy data tests theo luồng. Cần xem log và cấu hình phạm vi thực tế. [Tài liệu lệnh build](https://docs.getdbt.com/reference/commands/build).

Ví dụ sau khi nguồn/môi trường đã sẵn sàng:

```bash
dbt build --target dev --select "+int_shipping_quotes"
```

Dấu cộng đưa cả upstream vào phạm vi, phù hợp khi cần xây chuỗi trong schema thực hành. Nó không biến fixture thành dữ liệu của bảng thật: bước materialize model dùng đầu vào thực tế của môi trường đó.

Unit tests pass nhưng build thật có thể lỗi vì quyền, schema, dữ liệu không thỏa hợp đồng hoặc điều kiện vận hành khác. Phải phân biệt kết quả của từng bước.

## 10. Đọc một kết quả fail để sửa đúng vấn đề

### 10.1. Có lỗi thực thi hay có khác biệt actual/expected?

| Loại kết quả | Câu hỏi đầu tiên |
|---|---|
| Không tìm thấy test | YAML ở đúng model-paths, tên và phiên bản có đúng không? |
| Không tìm thấy input | Ref/source trong given có khớp model không? |
| Không có relation/schema | Parents/metadata đã được chuẩn bị ở đúng target chưa? |
| Lỗi cast/cú pháp | Fixture và SQL có đúng kiểu/cú pháp adapter không? |
| Actual khác expected | Logic, quy tắc nghiệp vụ hay oracle có sai lệch? |

Một test không chạy được không phải là bằng chứng logic model đã trả kết quả sai. Ngược lại, lỗi môi trường không được đổi thành pass để pipeline tiếp tục mà không có bằng chứng.

### 10.2. Ví dụ sai điều kiện ngưỡng

Nếu model dùng:

```sql
when q.basket_vnd > r.free_from_vnd then 'free'
```

thì Q2 và Q4 có thể trở thành charged. Diff phải cho thấy khác biệt ở trạng thái và phí của những request đó.

Cách sửa là trả lại điều kiện `>=` theo quy tắc đã xác nhận. Không sửa expect Q2 thành phí 30000 vì model đang trả như vậy.

### 10.3. Ví dụ sai join

Nếu dùng inner join, Q7/Q8 và Q11 có thể biến mất. Test thất bại vì output thiếu request, chứ không chỉ sai một giá trị fee.

Nếu rules bị nhân dòng, output cũng có thể nhiều dòng cho một request. Data test unique request_id trên relation thật vẫn cần thiết để phát hiện dữ liệu nguồn production trùng, dù unit fixture được thiết kế đúng grain.

### 10.4. Không dựa vào thứ tự hiển thị dòng

Một quan hệ SQL không có thứ tự hiển thị mặc định. Đừng thêm ORDER BY vào model chỉ để bảng diff trông giống thứ tự YAML.

Dùng khóa request_id để nhận diện trường hợp. Nếu logic thật sự dùng window/order để chọn dòng, phải có thứ tự phân xử xác định trong chính biểu thức đó; đây là một yêu cầu khác với cách UI hiển thị output test.

Khi đọc kết quả, so trạng thái, giá trị null, số dòng và các cột đã chọn kiểm tra. Không chỉ xem tổng số test pass mà bỏ qua một ca bị skip hoặc không được chọn.

## 11. Fixture có tính quyết định và vừa đủ

### 11.1. Tránh phụ thuộc ngày giờ hiện tại ngoài ý muốn

Nếu model dùng current_date hoặc một biến môi trường thay đổi theo ngày, cùng fixture có thể cho kết quả khác giữa local và CI.

Có thể thiết kế logic nhận một mốc tham chiếu rõ, hoặc dùng cơ chế overrides của unit test cho macro, vars và env vars khi thích hợp. [Tài liệu unit test overrides](https://docs.getdbt.com/reference/resource-properties/unit-test-overrides).

Không mock trực tiếp mọi công thức cần kiểm tra. Nếu một macro chứa chính quy tắc tính phí mà test thay kết quả macro bằng 0, ca đó có thể chỉ kiểm tra phần bao quanh và bỏ qua lỗi trong macro.

Model shipping của bài không dùng đồng hồ hiện tại nên không cần override để chạy các ca chính.

### 11.2. Expected phải độc lập với implementation

Một oracle tốt có thể xuất phát từ:

- Quy tắc nghiệp vụ đã viết thành lời.
- Một bảng tính tay nhỏ được kiểm tra độc lập.
- Trường hợp lỗi trước đây có kết quả được xác nhận.
- Các ranh giới cụ thể như ngay dưới, đúng bằng và ngay trên ngưỡng.

Nếu expected được tính bằng cách chạy cùng logic CASE rồi chép output, model và expected có thể cùng sai một cách nhất quán.

### 11.3. Tập trung vào rủi ro logic của dự án

Không cần một unit test cho mọi cột đổi tên đơn giản hoặc cho chính hàm cộng số của database. Ưu tiên:

- Điều kiện nghiệp vụ nhiều nhánh.
- Ranh giới số/ngày.
- Null và dữ liệu không biết.
- Join có nguy cơ rơi/nhân dòng.
- Window function có thứ tự phân xử.
- Những lỗi đã từng xảy ra.
- Nhánh incremental/full của một model có điều kiện.

Một bộ ít ca nhưng mỗi ca phát hiện được một sai lệch có thể xảy ra thường dễ duy trì hơn một tập rất lớn sao chép implementation.

## 12. Unit test cho hai nhánh của incremental model

### 12.1. Ca bổ sung độc lập với báo giá giao hàng

Ví dụ này dùng sự kiện phí đã được chuẩn hóa, không dùng Q1–Q11. Không cộng số tiền hai tình huống với nhau.

Đầu vào `stg_fee_events` có:

| event_id | ingest_seq | fee_vnd |
|---|---:|---:|
| F1 | 10 | 5000 |
| F2 | 11 | 7000 |
| F3 | 12 | 0 |

Hợp đồng minh họa:

- Một dòng/event_id; event_id và ingest_seq duy nhất, không null.
- Sự kiện bất biến, phí hợp lệ.
- Vị trí nạp không bị bổ sung muộn phía dưới mốc đã hoàn tất.
- Đích chỉ có một writer; không có update/delete event trong ví dụ.
- Nguồn đủ cho nhánh khởi tạo/rebuild cần dùng.

Nhờ những điều kiện đó, ví dụ có thể dùng mốc ingest_seq của đích để lọc append. Đây là giả định riêng cho ca học tập, không phải lời khuyên dùng max trên mọi bảng incremental.

Nếu có late insert dưới watermark, bản ghi cập nhật hoặc sự kiện bị lọc khỏi đích, phải thiết kế checkpoint/cửa sổ và strategy khác phù hợp. Unit test của SQL không tự sửa một hợp đồng ingestion yếu.

### 12.2. Giao diện staging

Một source bổ sung trong project thực hành:

```yaml
version: 2

sources:
  - name: billing
    schema: landing_billing
    tables:
      - name: fee_events
```

`stg_fee_events.sql`:

```sql
{{ config(materialized='view') }}

select
    cast(event_id as text) as event_id,
    cast(ingest_seq as bigint) as ingest_seq,
    cast(fee_vnd as bigint) as fee_vnd
from {{ source('billing', 'fee_events') }}
```

Source phải tồn tại trong môi trường thử nếu cần tạo relation staging để lấy metadata. Mỗi unit test phía dưới mock trực tiếp staging, không đọc các dòng event thật.

### 12.3. Model incremental được kiểm tra

`int_new_fee_events.sql`:

```sql
{{
    config(
        materialized='incremental',
        incremental_strategy='append'
    )
}}

select
    e.event_id,
    e.ingest_seq,
    e.fee_vnd
from {{ ref('stg_fee_events') }} as e

{% if is_incremental() %}
where e.ingest_seq > (
    select coalesce(max(t.ingest_seq), -1)
    from {{ this }} as t
)
{% endif %}
```

Đây là ví dụ PostgreSQL với append cho event bất biến và hợp đồng nạp đã xác định. Nó không phải model current state theo khóa có thể cập nhật.

`is_incremental()` quyết định nhánh SQL. Unit test có thể override macro để kiểm tra từng nhánh mà không phải sửa model giữa hai lần test.

### 12.4. Ca nhánh đầy đủ

Khai báo trong một YAML dưới models:

```yaml
version: 2

unit_tests:
  - name: new_fee_events_full_mode
    model: int_new_fee_events
    overrides:
      macros:
        is_incremental: false
    given:
      - input: ref('stg_fee_events')
        rows:
          - {event_id: F1, ingest_seq: 10, fee_vnd: 5000}
          - {event_id: F2, ingest_seq: 11, fee_vnd: 7000}
          - {event_id: F3, ingest_seq: 12, fee_vnd: 0}
    expect:
      rows:
        - {event_id: F1, ingest_seq: 10, fee_vnd: 5000}
        - {event_id: F2, ingest_seq: 11, fee_vnd: 7000}
        - {event_id: F3, ingest_seq: 12, fee_vnd: 0}
```

Macro false làm nhánh lọc không xuất hiện. Ca này không cần mock this vì SQL của nhánh không đọc this.

Nó kiểm tra output của nhánh đầy đủ, chưa chứng minh toàn bộ cơ chế full refresh đã thay relation và grants đúng khi chạy thật.

### 12.5. Ca nhánh incremental có trạng thái đã tồn tại

Thêm vào cùng danh sách unit_tests:

```yaml
  - name: new_fee_events_incremental_mode
    model: int_new_fee_events
    overrides:
      macros:
        is_incremental: true
    given:
      - input: ref('stg_fee_events')
        rows:
          - {event_id: F1, ingest_seq: 10, fee_vnd: 5000}
          - {event_id: F2, ingest_seq: 11, fee_vnd: 7000}
          - {event_id: F3, ingest_seq: 12, fee_vnd: 0}
      - input: this
        rows:
          - {event_id: F1, ingest_seq: 10, fee_vnd: 5000}
    expect:
      rows:
        - {event_id: F2, ingest_seq: 11, fee_vnd: 7000}
        - {event_id: F3, ingest_seq: 12, fee_vnd: 0}
```

Mốc đã có là 10. SQL cần trả F2/F3, không trả F1.

Đặc biệt, `expect` **không chứa cả bảng sau append**. Nó chứa tập model trả ra để được insert/merge theo materialization. Unit test này không thực hiện một bằng chứng đầy đủ rằng adapter đã ghi trạng thái cuối đúng. [Hướng dẫn unit test cho incremental model](https://docs.getdbt.com/docs/build/unit-tests#unit-testing-incremental-models).

Sau một append thật đúng điều kiện, bảng đích có thể gồm F1/F2/F3. Đó là kết quả cần kiểm tra qua integration run và truy vấn đích, không phải điều phải đưa vào expect của ca incremental phía trên.

### 12.6. Chuẩn bị metadata và chạy

Theo yêu cầu của đường chạy unit test incremental, chuẩn bị cả model đích và parent trong schema thử riêng khi chúng chưa tồn tại:

```bash
dbt run --target dev --select "+int_new_fee_events" --empty
dbt test --target dev --select "int_new_fee_events,test_type:unit"
```

Không chạy lệnh chuẩn bị trên output production chỉ để có relation rỗng. Cần nguồn, quyền và bộ phiên bản có hỗ trợ.

Các ca bổ sung đáng có:

| Tình huống mock this | Kỳ vọng của SQL minh họa |
|---|---|
| Rỗng | Mốc coalesce là -1, các event seq 10–12 đều được chọn |
| Có seq cao nhất 12 | Không còn event mới trong fixture, output rỗng |
| Có seq cao nhất 10 | Chỉ F2/F3 |
| Nguồn rỗng | Output rỗng |

Một unit test pass ở tất cả các ca vẫn chưa thử failure giữa chừng, concurrency, quyền hoặc việc append trùng do replay của hệ thống thực tế. Cần integration test với thao tác ghi thật để xác nhận các khả năng đó.

## 13. Giữ data tests cho dữ liệu thật

### 13.1. Hợp đồng khóa của inputs không được chứng minh bằng fixture đẹp

Rule fixture chỉ có một dòng/zone. Production có thể có hai dòng metro. Khi join, một request có thể nhân đôi dù cả bốn unit tests chính pass.

Cần data tests trên `stg_shipping_rules`:

```yaml
version: 2

models:
  - name: stg_shipping_rules
    columns:
      - name: zone_code
        data_tests:
          - not_null
          - unique
      - name: free_from_vnd
        data_tests:
          - not_null
      - name: base_fee_vnd
        data_tests:
          - not_null

  - name: int_shipping_quotes
    columns:
      - name: request_id
        data_tests:
          - not_null
          - unique
      - name: quote_status
        data_tests:
          - not_null
```

Thêm kiểm tra ngưỡng/phí không âm và miền trạng thái theo chính sách. Các mẫu not_null/unique là data tests, dù được khai báo trong YAML dưới models giống vị trí của unit test.

### 13.2. Kiểm tra dữ liệu và chấp nhận nghiệp vụ

Model chủ động giữ invalid_amount/unknown_zone để quan sát. Việc nó trả đúng những trạng thái đó trong unit test không có nghĩa mọi dòng như vậy ở production đều được chấp nhận để công bố.

Có thể có chính sách:

- Có unknown_zone thì chặn output báo giá chính thức.
- Invalid_amount được cách ly và trả cho chủ nguồn xử lý.
- not_ready là trạng thái bình thường của yêu cầu chưa confirmed.

Những lựa chọn cần dựa vào mục đích sản phẩm. Unit test kiểm tra model phân loại đúng theo hợp đồng; data tests/điều phối quyết định dữ liệu thật có vượt điều kiện chấp nhận không.

### 13.3. Dữ liệu rỗng cũng cần được diễn giải theo mục tiêu

Ca no_requests yêu cầu model trả rỗng khi input mock rỗng. Nó không nói một bảng production rỗng luôn là bình thường.

Nếu trong kỳ lẽ ra có hàng nghìn yêu cầu mà source rỗng do ingestion lỗi, một SQL model trả rỗng đúng logic vẫn không đáp ứng completeness. Cần theo dõi số lượng, thời hạn nguồn, batch và các kiểm tra vận hành tương ứng.

Không dùng unit test input rỗng pass như bằng chứng nguồn đã tải đầy đủ.

## 14. Đưa unit tests vào vòng phát triển và CI

### 14.1. Trình tự phản hồi phù hợp

Một quy trình thực hành:

1. Viết quy tắc và bảng kết quả mong đợi nhỏ.
2. Tạo ca unit cho ranh giới hoặc lỗi quan trọng.
3. Chuẩn bị metadata/môi trường thử theo yêu cầu.
4. Chạy unit test của model đang sửa.
5. Sửa logic, giữ nguyên expected nếu hợp đồng chưa đổi.
6. Build trong schema thử và chạy data tests.
7. Chạy integration cases liên quan nếu có incremental, schema change, grants hoặc thay materialization.
8. Ghi nhận phạm vi và kết quả trong thay đổi mã.

Không phải mọi chỉnh sửa đơn giản đều cần thêm test mới. Thêm hoặc giữ ca khi nó bảo vệ một hành vi có ý nghĩa mà thay đổi có thể làm sai.

### 14.2. Chọn tests theo tác động

Khi sửa model shipping, chạy các unit tests của chính nó là phản hồi ban đầu nhanh. Nếu thay một macro dùng chung hoặc giao diện input, cần xét những model khác dùng phần đó.

Nếu fixture mock upstream, thay đổi logic upstream không tự được kiểm tra bởi unit test downstream. Chạy test của đúng ranh giới cùng integration build cần thiết.

Không giảm phạm vi chỉ vì một test đang khó dựng fixture, nếu rủi ro thật nằm ở logic đó. Có thể cần tách model để đầu vào/đầu ra rõ hơn hoặc chọn cơ chế kiểm tra phù hợp khác.

### 14.3. Tránh lặp fixture máy móc

Khi quy tắc thay đổi hợp lệ, sửa SQL và các expected chịu tác động, đồng thời ghi rõ lý do nghiệp vụ. Không đổi toàn bộ fixture không liên quan chỉ để mọi ca có cùng hình dạng.

Tên ca nên mô tả hành vi:

```text
shipping_quotes_thresholds
shipping_quotes_keep_requests_without_rules
new_fee_events_incremental_mode
```

Những tên như test1, happy_case_2 hoặc fixed_bug không giúp người đọc biết điều gì đang được bảo vệ.

Có thể tái sử dụng một fixture chung cho đầu vào chuẩn, nhưng cần giữ nhìn thấy các dòng quyết định của mỗi ca. Một thay đổi fixture chung không nên âm thầm đổi ý nghĩa hàng chục test mà không được xem xét.

### 14.4. Lưu bằng chứng đúng phạm vi

Một báo cáo kiểm tra ngắn có thể ghi:

```text
Mã/phiên bản:
  revision của thay đổi; dbt engine và adapter.

Môi trường:
  target dev/CI, schema riêng.

Đã chạy:
  4 unit tests của int_shipping_quotes.
  Các data tests và integration cases được chọn thực tế.

Kết quả:
  Tên ca pass/fail/error/skip theo log.

Giới hạn:
  Những adapter, nhánh hoặc thao tác ghi chưa được kiểm tra.
```

Không ghi “đã kiểm thử toàn bộ” khi chỉ chạy ca ngưỡng. Test không được chọn hoặc bị skip chưa có kết quả pass.

Không đưa credentials hoặc dữ liệu cá nhân thật vào fixture, log đối chiếu hay ticket. Dữ liệu tổng hợp đủ đại diện giúp kiểm tra logic mà không mở rộng vòng đời dữ liệu nhạy cảm.

## 15. Bài tập

Các bài về Q1–Q11 dùng quy tắc shipping của bài. Các bài F1–F3 là ca incremental riêng.

### Bài 1 — Chọn loại kiểm tra

Chọn unit test, data test, integration test hoặc kiểm tra vận hành cho từng mục tiêu; có thể cần nhiều loại:

1. Đơn đúng ngưỡng 500000 ở metro phải miễn phí.
2. Bảng rules hiện tại không có hai dòng cùng zone_code.
3. Một incremental run thật append đúng và replay không tạo trùng theo thiết kế.
4. Nguồn hôm nay đã được ingestion tải hoàn tất.
5. Yêu cầu cancelled với amount âm phải là not_ready.
6. Runtime có quyền thay relation trong schema đích.
7. Các request thật không có unknown_zone trước công bố.

### Bài 2 — Tính expected theo thứ tự ưu tiên

Với rules của fixture, tính quote_status và shipping_fee_vnd:

| request_id | zone | status | basket_vnd |
|---|---|---|---:|
| X1 | metro | confirmed | 500001 |
| X2 | remote | confirmed | 500000 |
| X3 | island | confirmed | -10 |
| X4 | metro | null | 700000 |
| X5 | ` REMOTE ` | ` CONFIRMED ` | 1000000 |

Giải thích trường hợp X3 và X4 dựa vào thứ tự nhánh.

### Bài 3 — Tìm fixture yếu

Một test chỉ có Q2 ở đúng ngưỡng metro, expect fee=0 và không kiểm tra các cột khác.

1. Nó có phát hiện lỗi luôn trả 0 cho mọi request không?
2. Nó có phát hiện mất request ở vùng unknown không?
3. Bổ sung tối thiểu những loại trường hợp nào để kiểm tra các rủi ro đó?
4. Vì sao không chỉ so tổng shipping_fee_vnd?

### Bài 4 — Sửa YAML và vị trí khai báo

Một người đặt YAML sau trong `tests/shipping_unit.yml`:

```yaml
unit_tests:
  - name: check_shipping
    model: int_shipping_quotes
    given:
      - input: "{{ ref('stg_checkout_requests') }}"
        rows:
          - {request_id: Z1, destination_zone: metro, order_status: confirmed, basket_vnd: 'null'}
    expect:
      rows:
        - {request_id: Z1, shipping_fee_vnd: 0}
```

1. Vị trí file cần điều chỉnh thế nào theo cấu hình mặc định?
2. Cú pháp input cần sửa gì?
3. Còn input trực tiếp nào thiếu?
4. Nếu muốn basket null thật và kiểm tra đúng hợp đồng, expected cần là gì?
5. Nếu unit test chưa được phiên bản hỗ trợ, có được coi file này là kiểm tra đã pass không?

### Bài 5 — Phân biệt lỗi logic và lỗi môi trường

Nêu hướng kiểm tra đầu tiên:

1. dbt không tìm thấy unit test.
2. Test lỗi vì parent relation không tồn tại.
3. Test lỗi cast khi basket_vnd là chuỗi “null”.
4. Test chạy được nhưng Q2 actual charged, expected free.
5. Test chạy được nhưng Q11 biến mất khi rules rỗng.
6. Unit tests pass nhưng build thật báo unique request_id fail.

### Bài 6 — Nhánh incremental và trạng thái cuối

Với F1/F2/F3 và SQL int_new_fee_events:

1. Override is_incremental=false thì expected gồm gì?
2. Override true, this có F1 seq10 thì expected gồm gì?
3. Expected ở câu 2 có phải cả bảng sau append không?
4. Nếu this đã có seq cao nhất 12, SQL trả gì?
5. Nếu this rỗng, coalesce trong SQL có tác dụng gì?
6. Unit tests này có chứng minh append thật, rollback và concurrency đều đúng không?

### Bài 7 — Đánh giá giới hạn bằng chứng

Đánh giá các phát biểu:

1. “Fixture không đọc dòng production nên unit test luôn chạy offline.”
2. “Unit test dùng rule không trùng nên production chắc chắn không trùng rule.”
3. “Unit test input rỗng pass chứng minh nguồn hôm nay đủ dữ liệu.”
4. “Expected được sinh từ chính model sẽ chắc chắn đúng hơn tính tay.”
5. “Override một macro chứa toàn bộ công thức phí bằng 0 vẫn kiểm tra được công thức phí đó.”
6. “Test bị skip hoặc không được chọn có thể tính vào số ca đã pass.”

### Bài 8 — Thiết kế một ca mới có mục đích

Nhóm cần bảo vệ hai hành vi:

A. Zone và status có casing/khoảng trắng vẫn được chuẩn hóa.

B. Nhánh incremental không bỏ hết event khi đích chưa có dòng nào.

Với mỗi hành vi:

1. Nêu model mục tiêu và input trực tiếp.
2. Tạo một fixture nhỏ nhất có thể đọc hiểu.
3. Viết expected.
4. Nêu một thay đổi sai trong SQL mà ca sẽ phát hiện.
5. Nêu điều ca đó chưa chứng minh về môi trường/dữ liệu thật.

## 16. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Mục tiêu | Loại kiểm tra phù hợp |
|---|---|
| Đúng ngưỡng miễn phí | Unit test |
| Không trùng rules hiện tại | Data test |
| Ghi incremental/replay thật | Integration test, kèm data tests trên đích |
| Nguồn nạp hoàn tất | Kiểm tra vận hành/completeness |
| Thứ tự cancelled và amount lỗi | Unit test |
| Quyền thay relation | Kiểm tra quyền và integration run trong vùng được phép |
| Không unknown trước công bố | Data test/điều kiện chấp nhận trên dữ liệu thật |

Không loại nào tự thay thế toàn bộ các loại khác.

### Đáp án bài 2

| Request | quote_status | shipping_fee_vnd |
|---|---|---:|
| X1 | free | 0 |
| X2 | charged | 60000 |
| X3 | invalid_amount | null |
| X4 | not_ready | null |
| X5 | free | 0 |

X2 chưa đạt ngưỡng remote 1000000. X3 có amount âm nên invalid_amount trước unknown_zone. X4 thiếu status nên not_ready trước mọi điều kiện sau.

X5 kiểm tra cả trim/lower cho zone/status và dấu bằng tại ngưỡng remote.

### Đáp án bài 3

Một implementation luôn trả 0 vẫn có thể pass ca chỉ có Q2. Ca đó cũng chưa tạo tình huống unknown nên không xác minh việc giữ dòng.

Cần thêm một request dưới ngưỡng được tính phí và một request confirmed có amount hợp lệ ở vùng không có rule, expect unknown_zone/null. Thêm các cột khóa/trạng thái cần kiểm tra để phát hiện sai phân loại.

So tổng có thể che sai lệch bù nhau, bỏ request hoặc gán phí nhầm request. Oracle theo từng khóa làm rõ trường hợp nào sai.

### Đáp án bài 4

1. Đặt YAML dưới model-paths, mặc định là models, ví dụ `models/intermediate/_shipping_unit_tests.yml`.
2. Dùng `input: ref('stg_checkout_requests')` dưới dạng chuỗi lời gọi, không có cặp Jinja braces.
3. Thiếu `ref('stg_shipping_rules')`.
4. Dùng YAML null thật; với confirmed/metro và basket null, kết quả là invalid_amount, fee null. Expected đầy đủ:

```yaml
expect:
  rows:
    - {request_id: Z1, zone_code: metro, quote_status: invalid_amount, shipping_fee_vnd: null}
```

5. Không. Cần có hỗ trợ thực tế hoặc chọn phương pháp khác và ghi đúng giới hạn, không suy pass từ sự tồn tại của file.

### Đáp án bài 5

1. Kiểm tra phiên bản, vị trí model-paths, cấu trúc YAML, tên và selector.
2. Chuẩn bị parent schema/metadata trong đúng target; dùng empty build phù hợp trong vùng thử khi được hỗ trợ.
3. Sửa fixture từ chuỗi sang null thật hoặc xác định lại kiểu dữ liệu mà ca muốn thử.
4. Kiểm tra điều kiện >= và rule/expected đã xác nhận; không đổi expected để theo implementation sai.
5. Kiểm tra inner join hoặc điều kiện sau join làm rơi dòng chưa có rule.
6. Kiểm tra dữ liệu thật của rules và grain/join; fixture unit pass không chứng minh uniqueness production.

Lỗi môi trường và diff logic cần được báo khác nhau, dù cả hai đều ngăn ghi nhận ca thành công.

### Đáp án bài 6

1. Nhánh false trả F1, F2, F3.
2. Nhánh true với max seq10 trả F2 và F3.
3. Không. Đó là tập đầu ra chuẩn bị ghi. Bảng sau append thật còn có F1 đã tồn tại.
4. Trả tập rỗng vì không có seq lớn hơn 12.
5. Đặt mốc về -1 để các event hợp lệ trong fixture được chọn thay vì so với null rồi không có dòng nào thỏa.
6. Không. Cần integration test theo adapter, strategy và điều phối thực tế để kiểm chứng ghi/replay/lỗi/concurrency.

Các kết luận này dựa trên hợp đồng event bất biến và mốc ingestion của ví dụ, không bảo đảm một nguồn có late insert phía dưới watermark được xử lý đúng.

### Đáp án bài 7

Cả sáu phát biểu đều thiếu cơ sở hoặc sai:

1. Đường chạy thông thường vẫn có thể dùng warehouse và cần metadata/kiểu của parents.
2. Rule fixture đẹp không xác nhận rules production; cần data test.
3. SQL trả rỗng đúng không chứng minh source hoàn tất; cần bằng chứng ingestion/completeness.
4. Dùng chính implementation làm oracle dễ sao chép cùng lỗi; cần kết quả theo hợp đồng độc lập.
5. Override thay kết quả macro làm phần công thức bị bỏ qua trong ca; cần kiểm tra đúng phần logic muốn bảo vệ.
6. Skip hoặc chưa chọn không phải pass; đọc trạng thái thực thi.

### Đáp án bài 8

A. Model mục tiêu `int_shipping_quotes`. Mock đủ hai input. Một request Z2 có zone `' REMOTE '`, status `' CONFIRMED '`, basket 1000000; rule remote có threshold 1000000/base fee 60000.

Expected:

```yaml
expect:
  rows:
    - {request_id: Z2, zone_code: remote, quote_status: free, shipping_fee_vnd: 0}
```

Ca phát hiện bỏ trim/lower ở zone hoặc status, và sai dấu tại ngưỡng. Nó không chứng minh rule production đúng grain hoặc nguồn thật có dữ liệu đầy đủ.

B. Model mục tiêu `int_new_fee_events`, override is_incremental=true. Mock source một event và this rỗng:

```yaml
unit_tests:
  - name: new_fee_events_empty_target
    model: int_new_fee_events
    overrides:
      macros:
        is_incremental: true
    given:
      - input: ref('stg_fee_events')
        rows:
          - {event_id: F4, ingest_seq: 0, fee_vnd: 1000}
      - input: this
        rows: []
    expect:
      rows:
        - {event_id: F4, ingest_seq: 0, fee_vnd: 1000}
```

Nếu bỏ coalesce và so seq với max null, ca có thể phát hiện output rỗng sai. Nó kiểm tra nhánh SQL khi đích mock rỗng; không chứng minh relation vật lý được tạo hay append thực tế hoạt động đúng.

## 17. Câu hỏi tự kiểm tra trước khi tin một bộ unit tests

- Phiên bản/adapter có thực sự hỗ trợ model và format đang dùng không?
- Ca đang kiểm tra model nào và mock ở ranh giới nào?
- Mọi input trực tiếp cần thiết đã được khai báo chưa?
- Expected có nguồn gốc từ hợp đồng độc lập với implementation không?
- Có ca cho ranh giới, null, unknown và thứ tự ưu tiên quan trọng không?
- Fixture có kiểu dữ liệu rõ và không phụ thuộc đồng hồ/môi trường ngoài ý muốn không?
- Với incremental, expect đang mô tả delta SQL hay bị nhầm thành toàn bộ trạng thái cuối?
- Những giả định nào vẫn cần data tests, integration tests hoặc kiểm tra vận hành?
- Log có xác nhận ca đã chạy, thay vì chỉ tồn tại hoặc được chọn không?

Unit test có giá trị khi nó bảo vệ một hành vi cụ thể và thất bại khi hành vi đó bị làm sai. Khi kết hợp fixture rõ ràng với kiểm tra dữ liệu thật và thao tác tích hợp, nhóm có thể phát hiện lỗi biến đổi sớm mà vẫn hiểu đúng phạm vi của bằng chứng.
