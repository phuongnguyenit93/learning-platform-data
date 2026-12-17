# Khai báo kiểm tra khóa duy nhất, null, quan hệ và miền giá trị

## 1. Từ hợp đồng dữ liệu đến kiểm tra có thể thực thi

Một model chạy thành công có thể vẫn chứa đơn hàng trùng, thiếu khách hàng hoặc trạng thái không được nghiệp vụ công nhận. Nếu những dòng này đi vào mart, dashboard có thể cộng tiền hai lần hoặc mất giao dịch khi join. Trong Data Engineering, cần biến những yêu cầu như “mỗi đơn chỉ có một dòng” thành kiểm tra được chạy và có người xử lý khi vi phạm.

Bài tập trung vào bốn generic data test có sẵn trong dbt:

- `unique`: phát hiện giá trị khóa lặp trong phạm vi kiểm tra.
- `not_null`: phát hiện giá trị SQL NULL ở cột bắt buộc.
- `relationships`: phát hiện khóa con không tìm thấy khóa tương ứng ở bảng cha.
- `accepted_values`: phát hiện giá trị nằm ngoài danh sách cho phép.

Sau bài học, bạn có thể khai báo YAML đúng ngữ cảnh, dự đoán các kiểm tra trên một fixture nhỏ, chạy và đọc kết quả từng test, rồi phân biệt lỗi dữ liệu với lỗi truy vấn test. Bạn cũng sẽ biết những gì bốn kiểm tra này chưa chứng minh, chẳng hạn dữ liệu đầy đủ, mới hoặc chính xác về số tiền.

Ví dụ dùng **dbt Core v1, mốc 1.10.13, adapter PostgreSQL tương thích và SQL PostgreSQL**. Cú pháp `arguments:` trong generic test phù hợp mốc v1.10.5 trở lên. Nếu dùng bản cũ, phải đối chiếu cú pháp của phiên bản đó. Mốc bài học không phải thông báo về phiên bản mới nhất.

Toàn bộ khách hàng, đơn hàng và cách sửa ở lab là dữ kiện giả định. Không có bộ dữ liệu bên ngoài. Các câu lệnh là hướng dẫn thực hành, chưa được chạy sẵn; kết quả bên dưới là kỳ vọng tính từ fixture, không phải log đã thu trên một hệ thống thật.

## 2. Data test kiểm tra dữ liệu hiện có, không tự ngăn dữ liệu sai được ghi

Một generic data test là logic SQL được tham số hóa. YAML gắn logic đó với model/cột và đối số cần thiết. dbt dựng truy vấn tìm các trường hợp vi phạm; với chính sách mặc định, không có kết quả vi phạm thì test đạt. Tham chiếu [Data tests](https://docs.getdbt.com/docs/build/data-tests).

```mermaid
flowchart LR
    A[Hợp đồng dữ liệu] --> B[Khai báo test trong YAML]
    B --> C[dbt dựng truy vấn kiểm tra]
    D[Relation đã có trên nền tảng dữ liệu] --> C
    C --> E[Trường hợp vi phạm]
    E --> F[Trạng thái và bằng chứng]
    F --> G[Điều tra, sửa nguồn hoặc logic]
```

Các test trong bài là truy vấn kiểm tra sau khi relation tồn tại. Chúng không tự thêm PRIMARY KEY, NOT NULL hay FOREIGN KEY vào database; không tự sửa/xóa các dòng vi phạm. Ràng buộc được nền tảng thực thi là cơ chế khác, có hỗ trợ tùy adapter và materialization. Xem [Constraints](https://docs.getdbt.com/reference/resource-properties/constraints).

Điều này có hệ quả vận hành: `dbt run` có thể tạo một bảng chứa dữ liệu sai trước khi `dbt test` phát hiện. Muốn người dùng không đọc trạng thái chưa được chấp nhận, cần thiết kế quy trình công bố, vùng kiểm tra hoặc cách chuyển dữ liệu phục vụ phù hợp. Một test thất bại không tự rollback mọi model đã được tạo trước đó.

Data test cũng khác unit test của logic SQL: data test quan sát các relation được chọn trong một ngữ cảnh chạy; unit test kiểm tra hành vi biến đổi với đầu vào/kỳ vọng được thiết kế riêng. Bốn test ở đây là nền tảng kiểm soát dữ liệu, chưa thay thế toàn bộ kiểm chứng thuật toán.

## 3. Bắt đầu bằng grain, khóa và quy tắc null

Trước khi viết YAML, định nghĩa ý nghĩa một dòng. Cùng cột `order_id` có thể duy nhất ở bảng đơn hàng nhưng lặp hợp lệ ở bảng chi tiết đơn hàng.

| Relation | Grain giả định | Khóa cần kiểm tra | Các quy tắc liên quan |
|---|---|---|---|
| `dq_customers` | Một dòng cho mỗi khách hàng hiện tại | `customer_id` | Không null, duy nhất |
| `dq_orders` | Một dòng cho mỗi đơn hàng | `order_id` | Không null, duy nhất |
| `dq_orders.customer_id` | Khách hàng sở hữu đơn | Khóa con tới khách hàng | Bắt buộc và phải tồn tại |
| `dq_orders.status` | Trạng thái hiện tại của đơn | Không phải khóa | Bắt buộc, thuộc miền đã thống nhất |

Nếu khách vãng lai được phép không có customer_id, có thể giữ relationship test và không đặt not_null cho trường đó, hoặc dùng quy tắc điều kiện riêng. Không tuyên bố “mọi khóa ngoại đều bắt buộc” khi nghiệp vụ chưa yêu cầu.

Với dimension lịch sử SCD Type 2, customer_id lặp giữa các phiên bản là đúng grain. Khi cần join theo thời gian, relationship theo customer_id đơn thuần không chứng minh mỗi fact khớp đúng một phiên bản. Phải chọn khóa phiên bản hoặc kiểm tra quan hệ thời gian phù hợp.

Khóa ghép cũng cần xét trên tổ hợp. Hai cột order_id và line_number có thể đều lặp riêng nhưng cặp của chúng duy nhất. Không đặt `unique` riêng lên từng cột để thay cho kiểm tra tổ hợp; cũng không nối chuỗi thiếu dấu phân cách/chuẩn hóa null rồi mặc định không thể va chạm.

## 4. `unique`: duy nhất trong phạm vi nào, theo grain nào?

Khai báo đơn giản:

```yaml
models:
  - name: dq_orders
    columns:
      - name: order_id
        data_tests:
          - unique
```

Triển khai mặc định nhóm theo cột, loại NULL và trả các nhóm có số dòng lớn hơn một. Vì thế, nếu O102 xuất hiện hai lần, thường có **một nhóm vi phạm**, gồm hai dòng dữ liệu. Nếu O103 xuất hiện ba lần nữa, có hai nhóm vi phạm, năm dòng thuộc các nhóm đó và ba dòng dư so với một dòng/khóa.

Ba chỉ số đó khác nhau:

| Chỉ số | Với O102 hai dòng và O103 ba dòng |
|---|---|
| Số nhóm khóa trùng | 2 |
| Số dòng thuộc các nhóm trùng | 5 |
| Số dòng dư so với một dòng/khóa | 3 |

Không đọc `failures = 2` của một unique test rồi kết luận chỉ có hai dòng nguồn cần xử lý. Cần xem SQL đã biên dịch và phép tính failures của test đang dùng. Triển khai mặc định có thể được adapter/package/dự án ghi đè. Tham chiếu [SQL mặc định của unique](https://raw.githubusercontent.com/dbt-labs/dbt-adapters/main/dbt-adapters/src/dbt/include/global_project/macros/generic_test_sql/unique.sql).

Một giá trị NULL không được unique test này xem là nhóm khóa trùng. Muốn một khóa bắt buộc và duy nhất, cần ghép `not_null` với `unique`. Đặt unique chỉ vì cột mang tên `_id` mà không hiểu grain có thể tạo nhiều báo động sai.

Khi thấy trùng, điều tra nguồn lặp, join nhiều-nhiều, xử lý lại lô, hoặc thiếu điều kiện chọn phiên bản. `select distinct` có thể xóa một bản sao hoàn toàn giống nhau nhưng không giải thích hai dòng cùng khóa có amount khác nhau. Việc chọn dòng nào cần căn cứ nghiệp vụ và thứ tự đáng tin.

## 5. `not_null`: SQL NULL khác chuỗi rỗng và giá trị giả

```yaml
models:
  - name: dq_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
```

Test tìm các dòng có giá trị `IS NULL`. Tùy cấu hình lưu lỗi, kết quả có thể chỉ chứa cột đang kiểm tra hoặc thêm thông tin dòng. Xem [SQL mặc định của not_null](https://raw.githubusercontent.com/dbt-labs/dbt-adapters/main/dbt-adapters/src/dbt/include/global_project/macros/generic_test_sql/not_null.sql).

Trên PostgreSQL, các giá trị sau không đồng nghĩa:

| Giá trị | `not_null` có xem là SQL NULL không? | Điều cần thiết kế thêm |
|---|---|---|
| NULL | Có | Quy tắc thiếu dữ liệu |
| `''` | Không | Có chấp nhận chuỗi rỗng không? |
| `'   '` | Không | Có cần trim và kiểm tra trống không? |
| `'NULL'` | Không | Chuỗi placeholder có được phép không? |
| `'UNKNOWN'` | Không | Đây là thành viên mặc định hợp lệ hay dữ liệu lỗi? |

Engine khác có thể xử lý chuỗi rỗng khác; cần đối chiếu nền tảng đang dùng. Khi chuyển dữ liệu từ CSV/API, phải biết parser đã biến giá trị thiếu thành gì trước khi đánh giá độ đầy đủ.

Không thay mọi NULL bằng một chuỗi giả chỉ để test xanh. Nếu cần một “khách hàng chưa xác định”, phải định nghĩa thành viên đó và ý nghĩa báo cáo, giữ tín hiệu chưa xác định, rồi bảo đảm khóa con trỏ đúng. Lấp NULL không tự làm thông tin khách hàng trở nên chính xác.

Đặt not_null ở các cột mà hợp đồng thực sự bắt buộc. Một ghi chú tùy chọn có NULL hợp lệ không nên làm dừng pipeline chỉ vì nhóm áp một template cho mọi cột.

## 6. `relationships`: kiểm tra tồn tại theo một chiều

```yaml
models:
  - name: dq_orders
    columns:
      - name: customer_id
        data_tests:
          - relationships:
              arguments:
                to: ref('dq_customers')
                field: customer_id
```

Cột đang gắn test là khóa phía con. `to` chỉ relation cha; `field` chỉ cột trong cha. Trong ví dụ, đơn hàng phải tìm thấy customer_id trong danh sách khách hàng; không phải mọi khách hàng đều phải có đơn.

Triển khai mặc định bỏ NULL ở phía con rồi tìm các giá trị không có đối ứng. Vì vậy, relationship đạt không chứng minh cột customer_id bắt buộc. Cần not_null riêng nếu không cho phép thiếu. Xem [SQL mặc định của relationships](https://raw.githubusercontent.com/dbt-labs/dbt-adapters/main/dbt-adapters/src/dbt/include/global_project/macros/generic_test_sql/relationships.sql).

Relationship cũng không bảo đảm khóa cha duy nhất. Nếu khách hàng C01 có hai dòng trong cha, một đơn C01 vẫn tìm thấy đối ứng, nhưng phép join downstream có thể nhân đôi đơn. Bộ kiểm soát quan hệ một-nhiều cần gồm kiểm tra khóa cha, sự tồn tại khóa con và chính sách null.

Ngược chiều cũng không được suy ra: cha không có đơn không làm test trên bảng con thất bại. Muốn tìm khách chưa có đơn là một câu hỏi khác.

Nếu ingestion tải đơn hàng trước khách hàng, một khóa mồ côi có thể do độ trễ chứ chưa chắc mã khách sai. Cần quyết định thời điểm kiểm tra và chính sách chờ/đối soát, không tự thêm mã khách giả để loại lỗi. Với nguồn đa hệ thống, xác định khóa có cần namespace theo hệ thống/tenant hay không.

## 7. `accepted_values`: miền giá trị không tự bao gồm quy tắc bắt buộc

Ví dụ miền trạng thái đơn:

```yaml
models:
  - name: dq_orders
    columns:
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: ['paid', 'shipped', 'cancelled', 'pending']
```

Danh sách thể hiện các trạng thái được chấp thuận trong hợp đồng của lab. Nó không được tự mở rộng bằng `select distinct status` từ chính bảng cần kiểm tra, vì như vậy giá trị lạ hiện có cũng trở thành hợp lệ.

Triển khai mặc định nhóm theo giá trị rồi lọc những giá trị không nằm trong danh sách. SQL NULL không bị bắt bởi điều kiện NOT IN này; muốn status bắt buộc, thêm not_null. Một giá trị sai lặp nhiều lần có thể được báo thành một nhóm, nên cần xem `n_records` hoặc truy vấn dữ liệu để biết số dòng bị ảnh hưởng. Xem [SQL mặc định của accepted_values](https://raw.githubusercontent.com/dbt-labs/dbt-adapters/main/dbt-adapters/src/dbt/include/global_project/macros/generic_test_sql/accepted_values.sql).

Đối với mã số, dùng đối số quote phù hợp:

```yaml
# Ví dụ riêng cho một cột mã số, không thêm vào fixture chính
columns:
  - name: status_code
    data_tests:
      - accepted_values:
          arguments:
            values: [1, 2, 3, 4]
            quote: false
```

Mặc định danh sách được quote như chuỗi; với kiểu số/boolean cần xác định literal SQL đúng. Không biến null thành chuỗi `'null'` rồi thêm vào values để thay cho chính sách thiếu dữ liệu.

Miền có thể phụ thuộc tenant, quốc gia hoặc ngày hiệu lực. Khi đó một danh sách tĩnh chung có thể quá rộng hoặc quá hẹp. Có thể cần bảng tham chiếu được quản lý và test quan hệ/điều kiện tương ứng. accepted_values trên status cũng không kiểm tra trình tự chuyển trạng thái: paid và cancelled đều hợp lệ không có nghĩa mọi chuyển đổi giữa chúng đều được nghiệp vụ cho phép.

Các kiểm tra chuỗi chịu ảnh hưởng kiểu cột, collation và cách chuẩn hóa. Hãy quyết định chữ hoa/thường, khoảng trắng và alias trạng thái ở lớp hợp đồng. Không âm thầm trim/lower chỉ để test đạt nếu việc đó có thể gộp những mã vốn có ý nghĩa khác nhau.

## 8. Viết YAML đúng vị trí và đúng phiên bản

Tệp thuộc tính được đặt trong một đường dẫn model mà dự án quét, thường là `models/`. Tên tệp có thể mô tả nhóm dữ liệu; không bắt buộc tên `schema.yml`.

| Thành phần YAML | Ý nghĩa |
|---|---|
| `version: 2` | Định dạng tệp thuộc tính, không phải phiên bản runtime |
| `models: - name:` | Model logic cần gắn thuộc tính; tên phải khớp tài nguyên |
| `columns: - name:` | Cột được kiểm tra trong model đó |
| `data_tests:` | Các instance kiểm tra gắn với tài nguyên/cột |
| `arguments:` | Đối số cho logic generic test ở nhánh bài học |
| `config:` | Chính sách chạy/báo kết quả như severity hoặc where |
| `name:` trong một instance test | Tên rõ ràng để chọn và đọc test |

Trong ví dụ có đối số, `config:` là cùng cấp với `arguments:`, không đặt severity vào danh sách đối số của relationships. `to: ref('dq_customers')` là tham chiếu relation, không phải tên cột cha. Tham chiếu cú pháp [Data test properties](https://docs.getdbt.com/reference/resource-properties/data-tests).

`data_tests:` phân biệt kiểm tra dữ liệu với các dạng kiểm tra khác; `tests:` vẫn là alias được hỗ trợ theo tài liệu hiện tại. Bài dùng một cách viết nhất quán và không dùng tính năng mới của nhánh khác mà chưa xác nhận.

Một tệp YAML hợp lệ chưa chứng minh các test đã được dbt phát hiện. Sai tên model có thể dẫn đến cảnh báo không khớp; sai đường dẫn có thể khiến tài liệu không được đọc như dự kiến. Luôn liệt kê test được chọn và đối chiếu số lượng trước khi diễn giải một lệnh hoàn tất là “mọi kiểm tra đều đạt”.

## 9. Dữ kiện fixture và tám kiểm tra cần khai báo

Khách hàng hợp lệ gồm C01, C02, C03, mỗi mã có đúng một dòng. Đơn hàng trạng thái `bad` có chín dòng:

| fixture_row | order_id | customer_id | status | amount |
|---|---|---|---|---|
| 1 | O101 | C01 | paid | 100 |
| 2 | O102 | C02 | paid | 80 |
| 3 | O102 | C02 | paid | 80 |
| 4 | O103 | C99 | shipped | 50 |
| 5 | O104 | NULL | cancelled | 20 |
| 6 | NULL | C01 | paid | 30 |
| 7 | O105 | C03 | unknown | 40 |
| 8 | O106 | C03 | NULL | 60 |
| 9 | O107 | C01 | pending | 70 |

`fixture_row` chỉ là mã dòng của bài để khoanh vùng. Nó không thay order_id làm khóa nghiệp vụ. Amount dùng cùng một đơn vị quy ước; chưa có yêu cầu tỷ giá hoặc phân loại doanh thu.

Tám kiểm tra của dự án tối thiểu:

| Relation/cột | Các test |
|---|---|
| customers.customer_id | not_null, unique |
| orders.order_id | not_null, unique |
| orders.customer_id | not_null, relationships tới customers.customer_id |
| orders.status | not_null, accepted_values theo bốn trạng thái |

Bảng fixed được định nghĩa bằng dữ kiện đã được xác nhận **riêng cho bài**:

- Dòng 3 là bản sao nạp lại của dòng 2 và cần loại.
- Customer đúng của dòng 4 là C03, của dòng 5 là C02.
- Order ID của dòng 6 là O109.
- Status đúng của dòng 7 và dòng 8 là pending.
- Các amount và dòng còn lại giữ nguyên.

Đây là đáp án sửa được đề cung cấp, không phải suy luận rằng mọi C99 trong production đều nên đổi thành C03 hoặc mọi status null đều là pending. Không tự bịa giá trị khi nguồn thật thiếu bằng chứng.

Bản fixed có tám dòng, tổng amount 450. Bản bad có tổng 530 vì chứa bản sao 80; các sửa khóa/status không thay số tiền của các dòng còn lại. Những tổng này để đối chiếu fixture, không phải tất cả đều là doanh thu ghi nhận theo nghiệp vụ.

## 10. Tạo dự án và hai model tự chứa

Cấu trúc:

```text
de_dq_lab/
├── dbt_project.yml
├── config/profiles.yml
└── models/
    ├── dq_customers.sql
    ├── dq_orders.sql
    └── quality_properties.yml
```

Giả định executable được chuẩn bị trong `.venv`, profile `de_dq_lab` có target dev kết nối PostgreSQL lab, schema riêng `dbt_dq_lab`. Người học chỉ có quyền phù hợp cho vùng thực hành. Credential cấp qua cơ chế của môi trường; không lưu secret trong model hoặc tệp thuộc tính dùng chung.

Tạo `dbt_project.yml`:

```yaml
name: de_dq_lab
version: '1.0.0'
config-version: 2
profile: de_dq_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
vars:
  fixture_variant: 'bad'
models:
  de_dq_lab:
    +materialized: table
data_tests:
  de_dq_lab:
    +severity: error
    +error_if: '!= 0'
    +warn_if: '!= 0'
    +tags: ['dq_core']
```

Bài không đặt filter, limit hoặc fail_calc tùy chỉnh. Chính sách này làm phép đọc kết quả rõ ràng: có vi phạm thì fail, không phải warn. Các model là table để lần kiểm tra đọc đúng dữ liệu đã dựng; đổi biến cho riêng lệnh test không tự dựng lại table.

Tạo `models/dq_customers.sql`:

```sql
with fixture(customer_id) as (
    values ('C01'), ('C02'), ('C03')
)
select cast(customer_id as text) as customer_id
from fixture
```

Tạo `models/dq_orders.sql`:

```jinja
{% set variant = var('fixture_variant', 'bad') %}
{% if variant not in ['bad', 'fixed', 'empty'] %}
    {% do exceptions.raise_compiler_error('fixture_variant chi nhan bad, fixed hoac empty') %}
{% endif %}

with fixture(fixture_row, order_id, customer_id, status, amount) as (
    values
        (1, 'O101', 'C01', 'paid', 100),
        (2, 'O102', 'C02', 'paid', 80),
        (3, 'O102', 'C02', 'paid', 80),
        (4, 'O103', 'C99', 'shipped', 50),
        (5, 'O104', null, 'cancelled', 20),
        (6, null, 'C01', 'paid', 30),
        (7, 'O105', 'C03', 'unknown', 40),
        (8, 'O106', 'C03', null, 60),
        (9, 'O107', 'C01', 'pending', 70)
)
select
    fixture_row,
    cast(
        case when '{{ variant }}' = 'fixed' and fixture_row = 6
             then 'O109' else order_id end
        as text
    ) as order_id,
    cast(
        case
            when '{{ variant }}' = 'fixed' and fixture_row = 4 then 'C03'
            when '{{ variant }}' = 'fixed' and fixture_row = 5 then 'C02'
            else customer_id
        end as text
    ) as customer_id,
    cast(
        case when '{{ variant }}' = 'fixed' and fixture_row in (7, 8)
             then 'pending' else status end
        as text
    ) as status,
    amount
from fixture
where '{{ variant }}' <> 'empty'
  and not ('{{ variant }}' = 'fixed' and fixture_row = 3)
```

Variant được kiểm tra allowlist trước khi chèn vào literal. Trong hệ thống thật, ưu tiên sửa upstream hoặc logic biến đổi theo hợp đồng; không đưa một tập CASE gắn cứng theo số dòng này vào sản phẩm nghiệp vụ.

`empty` cố ý dựng bảng đơn rỗng để kiểm chứng giới hạn. Bảng khách hàng vẫn có ba dòng. Mỗi variant là một trạng thái lab độc lập tại thời điểm dựng; không cộng số liệu của bad và fixed như hai lô dữ liệu khác nhau.

## 11. Khai báo đầy đủ tám instance test

Tạo `models/quality_properties.yml`:

```yaml
version: 2
models:
  - name: dq_customers
    description: Mot dong cho moi khach hang hien tai trong fixture.
    columns:
      - name: customer_id
        data_tests:
          - not_null:
              name: customers_customer_id_not_null
          - unique:
              name: customers_customer_id_unique

  - name: dq_orders
    description: Mot dong cho moi don hang theo hop dong fixture.
    columns:
      - name: order_id
        data_tests:
          - not_null:
              name: orders_order_id_not_null
          - unique:
              name: orders_order_id_unique
      - name: customer_id
        data_tests:
          - not_null:
              name: orders_customer_id_not_null
          - relationships:
              name: orders_customer_id_relationships
              arguments:
                to: ref('dq_customers')
                field: customer_id
      - name: status
        data_tests:
          - not_null:
              name: orders_status_not_null
          - accepted_values:
              name: orders_status_accepted_values
              arguments:
                values: ['paid', 'shipped', 'cancelled', 'pending']
```

Tên rõ ràng giúp chọn từng test mà không phụ thuộc tên tự sinh dài chứa đối số. Tên phải duy nhất trong phạm vi tài nguyên của bài. Các `name` trên là nhãn test; chúng không đổi tên cột, model hoặc thêm ràng buộc vào database.

Relationship tạo dependency tới hai model. Cả parent và child phải có relation đúng môi trường trước khi test. `ref()` trong test giúp dbt biết quan hệ; nó không làm một lệnh `dbt test` tự xây các bảng còn thiếu.

Nếu chỉ muốn kiểm tra source thật, cấu trúc khai báo tương tự đặt dưới source/table/cột thích hợp và relationship có thể tham chiếu `source()`. Tuy nhiên, quyền truy cập, hợp đồng nguồn và lịch đồng bộ phải được xác định riêng. Không đổi từ ref sang một tên bảng production để làm ví dụ chạy được khi chưa có nguồn lab.

## 12. Chạy đúng phạm vi và dự đoán kết quả trước khi xem log

### 12.1. Chỉ rõ môi trường và kiểm tra test được phát hiện

Mở PowerShell tại gốc dự án đã chuẩn bị kết nối:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_dq_lab',
    '--target', 'dev'
)
$badVars = "{fixture_variant: 'bad'}"
$fixedVars = "{fixture_variant: 'fixed'}"
$emptyVars = "{fixture_variant: 'empty'}"
```

Mọi đường dẫn chỉ ví dụ cho môi trường đã có. Nếu executable ở nơi khác, dùng đường dẫn được xác nhận. Không trỏ lab sang schema dùng chung chứa model nghiệp vụ.

```powershell
& $dbt parse @common --vars $badVars --target-path target/bad_parse
if ($LASTEXITCODE -ne 0) { throw 'Parse chua dat' }

& $dbt ls @common --vars $badVars --resource-type test --select tag:dq_core
if ($LASTEXITCODE -ne 0) { throw 'Khong liet ke duoc test' }
```

Đối chiếu tám tên test đã khai báo, không chỉ nhìn exit code. Một test chưa được phát hiện hoặc chưa được chọn không có trạng thái pass; nó chưa được thực hiện.

### 12.2. Dựng bad rồi thực thi test

```powershell
& $dbt debug @common
if ($LASTEXITCODE -ne 0) { throw 'Ket noi lab chua dat' }

& $dbt run @common --vars $badVars --select 'dq_customers dq_orders' --target-path target/bad_models --log-path logs/bad_models
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc model bad' }

& $dbt test @common --vars $badVars --select tag:dq_core --target-path target/bad_tests --log-path logs/bad_tests
$badTestExitCode = $LASTEXITCODE
if ($badTestExitCode -eq 0) { throw 'Khong thay vi pham du kien; can doi chieu test va fixture' }
```

`dbt test` kiểm tra relation đã tồn tại; nó không cập nhật dữ liệu chỉ vì được cấp biến khác. Xem [Test command](https://docs.getdbt.com/reference/commands/test).

Với tám test mặc định và fixture bad đúng như đề:

| Test | Trường hợp vi phạm | Số kết quả vi phạm kỳ vọng | Trạng thái |
|---|---|---|---|
| customers_customer_id_not_null | Không có | 0 | PASS |
| customers_customer_id_unique | Không có | 0 | PASS |
| orders_order_id_not_null | Dòng 6 | 1 | FAIL |
| orders_order_id_unique | Nhóm O102 ở dòng 2/3 | 1 nhóm | FAIL |
| orders_customer_id_not_null | Dòng 5 | 1 | FAIL |
| orders_customer_id_relationships | C99 ở dòng 4 | 1 | FAIL |
| orders_status_not_null | Dòng 8 | 1 | FAIL |
| orders_status_accepted_values | Nhóm unknown ở dòng 7 | 1 nhóm | FAIL |

Kỳ vọng 2 test đạt, 6 test phát hiện vi phạm; không có lỗi SQL, không bỏ qua test. Đầu ra console có thể dùng nhãn tổng hợp khác để đếm test thất bại; đối chiếu trạng thái node và SQL thật thay vì sao chép một dòng log cố định của phiên bản khác.

Số nhóm/dòng kết quả bằng 1 trong cả sáu test không có nghĩa chỉ sáu dòng nguồn sai. Trong fixture, các dòng 2, 3, 4, 5, 6, 7, 8 cùng bị ảnh hưởng bởi ít nhất một quy tắc: tổng bảy dòng khác nhau. Ở dữ liệu khác, một dòng có thể vi phạm nhiều quy tắc, nên cộng failures giữa test không cho ra số dòng lỗi duy nhất.

Dòng 5 có customer_id null làm not_null fail nhưng không làm relationship fail; dòng 8 có status null tương tự không bị accepted_values bắt. Những trường hợp này giải thích vì sao cần ghép quy tắc, không phải chỉ chọn một test cho mỗi cột.

### 12.3. Phân biệt thất bại dữ liệu và lỗi thực thi

Mã khác 0 là tín hiệu cần xử lý, chưa chứng minh đúng sáu lỗi dữ liệu trên. Nếu relation không tồn tại, quyền bị từ chối hoặc SQL test sai, invocation cũng có thể không thành công nhưng chưa đưa ra kết luận hợp lệ về dữ liệu.

Phân biệt:

- **PASS:** truy vấn đã kiểm tra phạm vi và không vượt điều kiện vi phạm.
- **FAIL:** truy vấn thực thi được, kết quả vượt điều kiện đã đặt.
- **WARN:** vi phạm được xử lý theo chính sách cảnh báo.
- **ERROR:** lỗi thực thi/biên dịch/cấu hình khiến chưa có phép kiểm tra dữ liệu hoàn chỉnh.
- **SKIP hoặc không được chọn:** không có bằng chứng test đã đánh giá dữ liệu ở invocation này.

Các nhãn cụ thể cần đọc theo artifact/phiên bản. Tránh mô tả “dữ liệu hợp lệ” chỉ vì không thấy dòng lỗi trên console bị lọc bớt log.

## 13. Đọc SQL test và tìm dữ liệu vi phạm

### 13.1. Khóa trùng và các dòng thuộc nhóm trùng

Đọc SQL biên dịch của `orders_order_id_unique` trong artifact `bad_tests`. Để đối chiếu thủ công tại đúng database/schema lab:

```sql
select order_id, count(*) as n_records
from dbt_dq_lab.dq_orders
where order_id is not null
group by order_id
having count(*) > 1;
```

Kỳ vọng một dòng `O102 / 2`. Muốn thấy hai dòng dữ liệu:

```sql
with duplicate_keys as (
    select order_id
    from dbt_dq_lab.dq_orders
    where order_id is not null
    group by order_id
    having count(*) > 1
)
select o.*
from dbt_dq_lab.dq_orders o
join duplicate_keys d on o.order_id = d.order_id
order by o.fixture_row;
```

Kết quả là dòng 2 và 3. Trong lab, đề xác nhận dòng 3 là bản sao. Ngoài lab, cần bằng chứng trước khi quyết định giữ/xóa; unique test chỉ chỉ ra nhóm vi phạm.

### 13.2. Null bắt buộc

```sql
select fixture_row, order_id, customer_id, status
from dbt_dq_lab.dq_orders
where order_id is null
   or customer_id is null
   or status is null
order by fixture_row;
```

Kỳ vọng dòng 5, 6, 8. Truy vấn này dùng OR để khoanh vùng ba trường bắt buộc; từng generic not_null test vẫn có kết quả riêng theo cột. Một dòng thiếu hai cột có thể xuất hiện trong hai test nhưng chỉ một lần trong truy vấn OR.

### 13.3. Khóa con không có đối ứng

```sql
select o.fixture_row, o.order_id, o.customer_id
from dbt_dq_lab.dq_orders o
where o.customer_id is not null
  and not exists (
      select 1
      from dbt_dq_lab.dq_customers c
      where c.customer_id = o.customer_id
  );
```

Kỳ vọng dòng 4 có C99. Đây là truy vấn khoanh vùng có cùng mục tiêu tồn tại, không yêu cầu sao chép từng ký tự SQL macro. `NOT EXISTS` cũng giúp tránh một số bẫy của `NOT IN (select ...)` khi tập cha có null. Kiểm tra khóa cha vẫn cần chạy riêng.

### 13.4. Trạng thái lạ và trạng thái thiếu

```sql
select status, count(*) as n_records
from dbt_dq_lab.dq_orders
where status not in ('paid', 'shipped', 'cancelled', 'pending')
group by status;
```

Kỳ vọng một nhóm unknown. Muốn điều tra cả trạng thái thiếu, thêm truy vấn `status is null` hoặc dùng điều kiện OR thích hợp; đừng suy ra từ truy vấn NOT IN trên rằng mọi dòng đều có status.

Không thêm `'unknown'` vào miền chỉ để test đạt nếu hợp đồng chưa chấp thuận. Một giá trị mới có thể là trạng thái sản phẩm hợp lệ cần cập nhật contract, hoặc mã lỗi cần sửa mapping; test chỉ phát tín hiệu để chủ sở hữu phân loại.

### 13.5. Bằng chứng thuộc đúng invocation

`run_results.json` lưu kết quả theo node; `unique_id` nối với manifest để biết test, cột, arguments và dependencies. Kết quả của lệnh test mới có thể ghi đè tệp cùng tên cũ; artifact compile không thay cho artifact test. Xem [Run results JSON](https://docs.getdbt.com/reference/artifacts/run-results-json).

Ví dụ đọc kết quả của đúng bước bad:

```powershell
$caseRoot = Join-Path $projectDir 'target\bad_tests'
$resultsPath = Join-Path $caseRoot 'run_results.json'
$runResults = Get-Content -LiteralPath $resultsPath -Raw | ConvertFrom-Json
$runResults.results |
    Select-Object unique_id, status, failures, message
```

Nếu `failures` rỗng hoặc node có error, xem thông điệp và log trước khi dùng như số 0. Không nối tệp kết quả bad với manifest fixed chỉ vì tên node giống nhau.

## 14. Sửa theo dữ kiện, dựng lại rồi kiểm tra lại

Đổi sang fixed bằng cách dựng model, không chỉ đổi biến ở lệnh test:

```powershell
& $dbt run @common --vars $fixedVars --select 'dq_customers dq_orders' --target-path target/fixed_models --log-path logs/fixed_models
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc model fixed' }

& $dbt test @common --vars $fixedVars --select tag:dq_core --target-path target/fixed_tests --log-path logs/fixed_tests
if ($LASTEXITCODE -ne 0) { throw 'Fixed chua vuot qua cac test da khai bao' }
```

Kỳ vọng cả tám test PASS. Kiểm tra thêm dữ liệu fixture:

```sql
select count(*) as order_rows,
       count(distinct order_id) as distinct_order_ids,
       sum(amount) as total_amount
from dbt_dq_lab.dq_orders;
```

Kỳ vọng 8 / 8 / 450. Phép kiểm tra số liệu này không tự sinh từ tám generic test; nó là đối chiếu độc lập dựa trên dữ kiện lab. Bốn loại test không kiểm tra công thức amount hoặc xác nhận đầy đủ mọi đơn từ hệ thống nguồn.

Một quy trình xử lý vi phạm nên ghi rõ:

1. Quy tắc và phạm vi bị ảnh hưởng.
2. Bằng chứng về nguyên nhân, gồm nguồn/biến đổi/lịch nạp.
3. Quyết định sửa có chủ sở hữu và hợp đồng đi kèm.
4. Kết quả trước/sau trên cùng tập kiểm tra có ý nghĩa.
5. Dữ liệu downstream nào cần xử lý lại vì đã đọc trạng thái sai.

Không sửa bản compiled hoặc bảng audit rồi xem nguồn đã sạch. Nếu một lần nạp sau tiếp tục sinh lỗi, bản sửa chưa chạm tới nguyên nhân. Cũng không bỏ bản ghi mồ côi bằng inner join chỉ để relationship đạt; cách đó có thể làm mất đơn và giảm tổng số liệu mà không được phép.

Sau sửa, giữ artifact bad và fixed riêng. Tên `target/fixed_tests` là vị trí bằng chứng, không phải vùng dữ liệu fixed độc lập: relation trong schema lab đã bị dựng lại. Muốn lưu đồng thời hai trạng thái vật lý phải dùng schema/alias hoặc bản lưu được thiết kế riêng.

## 15. Vì sao bảng rỗng vẫn có thể vượt qua cả tám test?

Thực hiện một trường hợp có chủ đích sau khi đã giữ bằng chứng fixed:

```powershell
& $dbt run @common --vars $emptyVars --select dq_orders --target-path target/empty_orders
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc fixture empty' }

& $dbt test @common --vars $emptyVars --select tag:dq_core --target-path target/empty_tests
if ($LASTEXITCODE -ne 0) { throw 'Khac voi ky vong empty; can doc ket qua thuc te' }
```

Bảng khách hàng vẫn có ba dòng hợp lệ; bảng đơn hàng không có dòng nào. Không có khóa trùng, null, khóa con mồ côi hoặc status ngoài miền để các test trả ra. Tám test có thể đều PASS, trong khi `count(*)` của orders là 0.

Điều được chứng minh là các ràng buộc trên dữ liệu hiện có không tìm thấy vi phạm. Chưa chứng minh lô đã đến, đủ số dòng hay còn mới. Tính đầy đủ cần kiểm tra khác: nguồn báo lô hoàn tất, row count/đối soát, freshness, hoặc test số dòng tối thiểu có hợp đồng rõ.

Ví dụ SQL mở rộng, không thuộc tám test mặc định:

```sql
select count(*) as observed_rows
from dbt_dq_lab.dq_orders
having count(*) = 0;
```

Nó phát hiện rỗng bằng một dòng vi phạm, nhưng cũng cần biết một ngày không có đơn có hợp lệ không. Không đặt ngưỡng >0 cho mọi partition mà chưa hiểu nghiệp vụ.

Để kết thúc lab ở trạng thái fixed, dựng lại orders với `$fixedVars` rồi kiểm tra lại tag `dq_core` và số dòng/tổng như phần 14. Đây là phục hồi sau một ca thử có chủ đích, không phải lặp test không có lý do.

## 16. Severity, phạm vi và việc lưu bằng chứng lỗi

### 16.1. Chính sách cảnh báo không thay đổi dữ liệu được kiểm tra

Lab dùng severity error với ngưỡng vi phạm khác 0. Một hệ thống thật có thể cần cảnh báo cho một quy tắc chưa chặn phục vụ, nhưng phải có chủ sở hữu và thời hạn xử lý. Chuyển FAIL thành WARN không làm các dòng sai trở nên đúng.

Ví dụ riêng, không thay mặc định của lab:

```yaml
- relationships:
    name: orders_customer_id_relationships
    arguments:
      to: ref('dq_customers')
      field: customer_id
    config:
      severity: error
      error_if: '> 10'
      warn_if: '> 0'
```

Theo cấu hình minh họa, số failures từ 1 đến 10 phát cảnh báo; trên 10 là lỗi; 0 đạt. Nhưng cần hiểu failures đang đếm gì trước khi đặt ngưỡng: một unique test đếm nhóm khóa khác với relationship thường trả khóa con vi phạm theo dòng. Đừng gọi một ngưỡng nguyên là “tỷ lệ lỗi” nếu chưa có mẫu số.

Với `severity: warn`, dbt kiểm tra điều kiện cảnh báo tương ứng thay vì ưu tiên error_if như severity error. Một cấu hình nâng cảnh báo thành lỗi ở invocation cũng có thể đổi kết quả vận hành. Do đó biên bản phải ghi chính sách cuối cùng, không chỉ logic SQL. Xem [severity, error_if, warn_if](https://docs.getdbt.com/reference/resource-configs/severity).

Ngưỡng chấp nhận phụ thuộc hậu quả. Một dòng trùng khóa làm nhân số liệu có thể cần chặn ngay; một khóa con tới muộn có thể có cơ chế chờ và kiểm tra lại theo hợp đồng. Không dùng ngưỡng để che backlog lỗi lâu dài hoặc hạ cảnh báo cho một ca đang chưa tìm được nguyên nhân.

### 16.2. `where` thay phạm vi kết luận

Ví dụ minh họa kiểm tra trên một phần dữ liệu:

```yaml
- not_null:
    config:
      where: "order_date >= date '2026-11-01'"
```

Đoạn này giả định model có cột order_date; fixture chính không có cột đó nên không thêm nguyên vào lab. Generic test chỉ đánh giá phần relation sau filter. Xem [where config](https://docs.getdbt.com/reference/resource-configs/where).

Nếu chỉ kiểm tra hôm nay, một khóa mới trùng với khóa lịch sử ngoài filter có thể không bị phát hiện bởi unique trong cửa sổ. “Không trùng ở phần dữ liệu hôm nay” khác “khóa duy nhất trên toàn bảng”. Nếu cần kiểm soát khóa mới so với lịch sử, phải thiết kế query/phạm vi tương ứng.

Relationship cũng cần đọc SQL thực tế để biết phía con/cha nào bị giới hạn. Một filter phía con không tự làm cha phản ánh cùng snapshot thời gian. Với nguồn cập nhật liên tục, hãy xác định trạng thái đầu vào để kết quả kiểm tra có thể giải thích.

Giới hạn số kết quả hoặc thay `fail_calc` có thể đổi ý nghĩa số failures. Lab giữ mặc định để đối chiếu dễ dàng; khi tối ưu tải thật, đánh giá ảnh hưởng đến khả năng phát hiện và cách tính ngưỡng. Không giới thiệu một phép kiểm tra mẫu như bằng chứng toàn bộ dữ liệu đạt.

### 16.3. Lưu dòng vi phạm có chủ đích

Có thể dùng `store_failures` khi môi trường cho phép tạo đối tượng audit. Việc này ghi kết quả truy vấn test vào database để điều tra; nó không chuyển dòng khỏi model và không tự cách ly dữ liệu lỗi.

Ví dụ một instance:

```yaml
- unique:
    name: orders_order_id_unique
    config:
      store_failures: true
```

Trước khi dùng, xác nhận schema audit, quyền và thuộc tính được lưu. Kết quả unique thường là nhóm khóa/n_records, không mặc định có mọi dòng nguồn; muốn điều tra chi tiết vẫn cần nối lại theo khóa. Với not_null hoặc test tùy chỉnh, dữ liệu lưu có thể rộng hơn dự kiến.

Bảng lỗi của cùng test có thể được thay bằng kết quả lần sau, kể cả khi đã hết vi phạm; nó không phải kho lịch sử sự cố cộng dồn. Muốn audit nhiều invocation, lưu định danh, metadata và bằng chứng phù hợp trước khi chúng bị ghi lại. Xem [store_failures](https://docs.getdbt.com/reference/resource-configs/store_failures).

Trong production, tối thiểu hóa dữ liệu nhạy cảm trong bản ghi điều tra và giới hạn người đọc. Artifact/log không nên chứa credential hoặc toàn bộ nội dung cá nhân chỉ để minh họa một khóa null.

## 17. Đưa bốn kiểm tra vào luồng DataOps

Một luồng có thể gồm ingestion → kiểm tra nguồn → biến đổi → kiểm tra đầu ra → công bố dữ liệu theo hợp đồng. Chọn vị trí test theo nơi ràng buộc bắt đầu có ý nghĩa và nơi vi phạm có thể gây hậu quả downstream.

| Vị trí | Câu hỏi phù hợp | Cách dùng kết quả |
|---|---|---|
| Nguồn đã nạp | Khóa và mã nguồn có đáp ứng hợp đồng extract không? | Phân biệt lỗi nguồn/nạp với lỗi biến đổi |
| Staging | Chuẩn hóa có giữ grain, null và miền như dự kiến không? | Phát hiện mapping/ép kiểu sai sớm |
| Dimension | Khóa dùng để join có duy nhất theo grain phục vụ không? | Tránh nhân fact hoặc mất quan hệ |
| Fact/mart | Khóa, quan hệ và miền đầu ra có đáp ứng consumer không? | Hỗ trợ quyết định công bố và đối soát |

Không nhất thiết sao chép mọi test vào mọi tầng. Đặt các ràng buộc có chủ sở hữu và mục đích rõ, rồi đo tải thực thi. Một lớp staging có thể cho phép null để giữ nguyên dữ kiện nguồn, còn mart phục vụ yêu cầu xử lý thiếu theo chính sách đã duyệt; phải mô tả khác biệt đó.

Một bước `dbt build` có thể phối hợp xây dựng tài nguyên và test theo DAG. Test lỗi ở upstream có thể khiến phần downstream phụ thuộc bị bỏ qua theo quy tắc của build; điều đó giúp giữ thứ tự kiểm soát. Tuy nhiên, model đã materialize không tự bị xóa hoặc rollback toàn invocation khi test dữ liệu phát hiện vi phạm. Xem [Build command](https://docs.getdbt.com/reference/commands/build).

Với test tham chiếu nhiều tài nguyên, lựa chọn gián tiếp có thể kéo test vào dù chỉ chọn một parent. Trước khi test một phần DAG, dùng `dbt ls` và xem mode indirect selection. Không chạy relationship trên bảng cha chưa dựng rồi kết luận nguồn con sai. Tham chiếu [Test selection](https://docs.getdbt.com/reference/node-selection/test-selection-examples).

Tín hiệu phải đến được người có trách nhiệm xử lý. Một báo cáo vận hành nên có:

```yaml
rule: '<ten-test-va-hop-dong>'
resource: '<model-column-thuc-te>'
source_revision: '<commit-thuc-te>'
input_scope: '<lo-partition-hoac-trang-thai-nguon>'
profile_target: '<profile-va-target-thuc-te>'
invocation_id: '<id-thuc-te-neu-co>'
status: '<pass-fail-warn-error-skip-da-quan-sat>'
failure_metric: '<nhom-khoa-hay-dong-vi-pham>'
observed_failures: '<so-thuc-te-neu-truy-van-da-chay>'
policy: '<severity-va-nguong-cuoi-cung>'
evidence: '<artifact-log-va-vi-tri-du-lieu-duoc-phep>'
owner: '<nhom-hoac-vai-tro-chiu-trach-nhiem>'
resolution: '<chua-xu-ly-hoac-ket-qua-da-kiem-chung>'
```

Các trường kết quả phải được điền từ bằng chứng thật. “Có tám test trong YAML” là bằng chứng khai báo, không phải “tám test đã chạy”. “Tám test pass” cũng không đủ nếu không biết kiểm tra toàn bảng hay một partition rỗng.

Khi source tiếp tục đổi sau model build, test có thể quan sát dữ liệu khác với một đối soát trước đó. Với các kiểm tra liên bảng quan trọng, thiết kế mốc đọc/lô/snapshot phù hợp. Kết nối tới cùng database không tự bảo đảm mọi relation cùng độ mới.

## 18. Bài tập dự đoán, thực hành và phân tích

### Bài A — Dự đoán trước khi chạy fixture bad

Dùng đúng chín dòng bad và ba khách hàng trong đề, không bổ sung dữ kiện khác.

1. Tám instance test có bao nhiêu PASS và bao nhiêu phát hiện vi phạm theo cấu hình lab?
2. Unique trên order_id trả bao nhiêu nhóm khóa trùng? Có bao nhiêu dòng thuộc nhóm đó?
3. Vì sao relationship không báo dòng 5 có customer_id null?
4. Vì sao accepted_values không báo dòng 8 có status null?
5. Nếu chỉ cộng sáu failures, có biết số dòng khác nhau vi phạm ít nhất một quy tắc không?
6. Dòng 9 pending có hợp lệ theo miền đã khai báo không?

### Bài B — Một test không thay thế test khác

Các ca độc lập:

- Khóa con C01 tồn tại trong cha, nhưng cha có hai dòng C01.
- Child có customer_id null và chỉ được gắn relationships.
- Cột status chứa chuỗi rỗng, chỉ gắn not_null.
- Bảng đơn hàng rỗng, các test của lab đều được chạy.

Với mỗi ca, chỉ ra test nào có thể vẫn pass và yêu cầu nào chưa được chứng minh. Nêu kiểm tra hoặc thay đổi hợp đồng cần thêm, không tự đề xuất sửa dữ liệu khi đề chưa cho giá trị đúng.

### Bài C — Grain và khóa ghép

Một bảng dòng hàng có dữ liệu:

| order_id | line_number | product_id |
|---|---|---|
| O201 | 1 | P01 |
| O201 | 2 | P02 |
| O202 | 1 | P03 |

Grain là một dòng hàng, khóa là cặp order_id/line_number.

1. Unique riêng order_id có phù hợp không?
2. Unique riêng line_number có phù hợp không?
3. Nếu thêm một dòng O201/2/P99, quy tắc tổ hợp có vi phạm không?
4. Ngoài kiểm tra tổ hợp duy nhất, cần quyết định chính sách thiếu cho hai thành phần khóa thế nào?
5. Vì sao nối chuỗi không có quy tắc mã hóa là cách biểu diễn khóa tổ hợp cần thận trọng?

### Bài D — Ngưỡng và phạm vi

Một unique test trên toàn bảng trả hai nhóm khóa trùng: K1 có 4 dòng, K2 có 2 dòng. Cấu hình là severity error, error_if `> 2`, warn_if `> 0`, fail_calc mặc định.

1. Test có PASS, WARN hay FAIL theo chính sách này?
2. Có bao nhiêu dòng thuộc các nhóm trùng và bao nhiêu dòng dư so với một dòng/khóa?
3. Nếu đổi error_if thành `> 1`, trạng thái là gì?
4. Nếu chỉ kiểm tra các dòng hôm nay và mỗi khóa có một dòng hôm nay, một dòng lịch sử ở ngoài cửa sổ, test cửa sổ có chứng minh duy nhất toàn bảng không?
5. Có được diễn giải failures = 2 thành tỷ lệ 2% không khi chưa có mẫu số?

### Bài E — Xử lý quan hệ tới muộn

Bảng đơn có C09, bảng khách hàng chưa có C09. Nhật ký lô cho biết extract khách hàng chưa hoàn tất; chưa có bằng chứng mã C09 sai.

Hãy nêu cách giữ tín hiệu lỗi, xác nhận nguồn sẵn sàng và kiểm tra lại. Phân tích vì sao thêm một dòng khách hàng giả C09 hoặc inner join làm rơi đơn có thể làm test xanh mà không giải quyết đúng vấn đề. Sau đó chỉ ra chủ sở hữu nào cần tham gia xác định hợp đồng độ trễ.

### Bài F — Thực hành có biên bản

Nếu có vùng lab và quyền phù hợp, tạo ba tệp model/YAML cùng cấu hình, liệt kê đủ tám test rồi chạy bad → fixed → empty → khôi phục fixed. Lưu artifact từng bước và đối chiếu số dòng/tổng fixture.

Biên bản cần ghi những phép thử thật sự đã chạy, failures đếm đơn vị gì và những điều chưa kiểm tra. Nếu chưa có tài nguyên, thực hiện tính tay và kế hoạch lệnh, đánh dấu kết nối/thực thi chưa thực hiện. Không ghi một kết quả dự đoán thành log đã chạy.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

Hai test trên customers PASS, sáu test trên orders phát hiện vi phạm. Unique trả một nhóm O102 có hai dòng. Relationship bỏ qua null ở child, nên dòng 5 cần not_null riêng; accepted_values cũng không thay not_null cho status dòng 8.

Có bảy dòng bị ảnh hưởng ít nhất một quy tắc: 2, 3, 4, 5, 6, 7, 8. Sáu failures của các test không bằng số dòng lỗi duy nhất; ở dữ liệu khác có thể có nhiều vi phạm chồng trên một dòng. Pending ở dòng 9 thuộc miền hợp lệ nên không vi phạm các quy tắc đã nêu.

Các nhận xét này không chứng minh amount dòng 9 chính xác hoặc đơn đã được ingestion đầy đủ. Đề chỉ cho đủ dữ kiện đánh giá bốn loại ràng buộc.

### Đối chiếu bài B

Khóa C01 tồn tại nên relationship có thể pass dù parent trùng; cần unique/not_null trên khóa cha theo grain thích hợp. Một child null không vi phạm relationships mặc định, nên nếu bắt buộc phải có khách thì cần not_null.

Chuỗi rỗng không là SQL NULL trên PostgreSQL, nên not_null có thể pass. Cần quy tắc về trống/chuẩn hóa hoặc miền tùy ý nghĩa cột. Bảng rỗng không có dòng vi phạm bốn loại test; cần bằng chứng hoàn tất lô, đầy đủ và kiểm tra số lượng phù hợp, không áp mọi bảng một ngưỡng tùy ý.

### Đối chiếu bài C

Unique từng cột đều không đúng yêu cầu của bảng: order_id và line_number có thể lặp riêng. Tổ hợp trong ba dòng ban đầu duy nhất; thêm O201/2/P99 tạo hai dòng cùng khóa tổ hợp dù product_id khác. Cần kiểm tra tổ hợp và chính sách không thiếu cho từng thành phần bắt buộc.

Nối hai chuỗi không phân cách có thể làm các cặp khác nhau tạo cùng kết quả; null, kiểu và ký tự phân cách cũng cần xử lý. Có thể dùng query nhóm trực tiếp theo hai cột hoặc generic test tổ hợp được triển khai/kiểm chứng phù hợp, không cần thêm package chỉ để gọi một cái tên thuận tiện trong bài.

### Đối chiếu bài D

Failures là 2 nhóm, chưa lớn hơn 2 nên không đạt error_if; điều kiện warn_if đúng nên WARN. Có 6 dòng trong các nhóm, 4 dòng dư so với một dòng/khóa. Khi error_if là `> 1`, trạng thái trở thành FAIL.

Một test unique chỉ trong hôm nay có thể thấy một dòng mỗi khóa và PASS, dù từng khóa còn một dòng lịch sử ngoài cửa sổ. Kết luận chỉ áp dụng tập được kiểm tra. Không có mẫu số và định nghĩa tỷ lệ thì không được gọi 2 failures là 2%.

### Đối chiếu bài E

Giữ danh sách/định danh đơn liên quan và trạng thái lô, báo đúng quy tắc relationship trong phạm vi hiện tại. Chờ hoặc xử lý lô khách hàng theo hợp đồng vận hành, rồi dựng/đọc đúng trạng thái và kiểm tra lại. Nếu vẫn không có đối ứng sau khi nguồn đã đầy đủ, điều tra mã và mapping với chủ sở hữu nguồn cùng nhóm ingestion/modeling.

Thêm khách giả có thể tạo một đối ứng kỹ thuật nhưng thông tin khách không được chứng minh. Inner join có thể làm rơi đơn, làm test trên phần còn lại không còn thấy C09 trong khi dữ liệu nghiệp vụ bị mất. Chính sách độ trễ cần được thống nhất giữa nguồn phát, nhóm ingestion và nhóm dùng dimension/fact; không tự biến một lỗi chậm lô thành sửa mã khách.

### Đối chiếu bài F

Kỳ vọng bad có 9 dòng/tổng 530 và sáu test vi phạm; fixed có 8 dòng/tổng 450, tám test đạt; empty có 0 đơn và vẫn có thể đạt tám test; sau khôi phục fixed phải đối chiếu lại trạng thái 8/450. Không cộng các số dòng/tổng qua các variant vì đó là các trạng thái thử khác nhau.

Kết quả thật cần có đúng command, target, fixture, số test được chọn và trạng thái từng test. Nếu bad báo error do quyền hoặc relation thiếu, chưa tái hiện sáu lỗi dữ liệu. Nếu chỉ viết YAML mà chưa chạy, báo mức hoàn tất là khai báo và tính tay, không phải kiểm chứng trên database.

## 20. Tiêu chí bàn giao các kiểm tra nền tảng

Một bộ kiểm tra có thể được bàn giao khi người nhận hiểu được:

- Grain và khóa nào cần duy nhất, cột nào bắt buộc và quan hệ kiểm tra theo chiều nào.
- Miền giá trị xuất phát từ hợp đồng nào, ai được phép cập nhật nó.
- Các test xử lý null, nhóm khóa, kiểu literal và phạm vi filter ra sao.
- Test nào đã chạy, bằng chứng thuộc invocation nào và failures đang đếm gì.
- Khi vi phạm, ai xử lý, dữ liệu phục vụ được kiểm soát thế nào và downstream nào có thể cần chạy lại.
- Những yêu cầu chưa được bốn test bao phủ, nhất là sự đầy đủ, độ mới, grain của join và tính đúng số liệu.

Bốn generic test là cách diễn đạt các ràng buộc dữ liệu rõ ràng và lặp lại được trong dbt. Hiệu quả của chúng phụ thuộc hợp đồng đúng, phạm vi đúng và quy trình xử lý có bằng chứng. Khi đưa chúng vào luồng warehouse hoặc lakehouse, giữ giới hạn kết luận đó để một báo cáo test xanh không che mất lô rỗng, nguồn trễ hoặc một phép biến đổi nghiệp vụ sai.