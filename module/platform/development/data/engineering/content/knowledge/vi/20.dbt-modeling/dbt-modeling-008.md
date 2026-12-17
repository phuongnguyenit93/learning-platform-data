# Phân biệt sinh SQL lúc biên dịch với truy vấn dữ liệu lúc chạy

## 1. Mục tiêu của bài học

Trong dbt, một tệp model thường chứa cả SQL và Jinja. Jinja có thể tạo ra một chuỗi SQL; macro lại có thể gửi một truy vấn đến warehouse để lấy kết quả rồi dùng kết quả đó tạo SQL khác. Hai hoạt động này thường bị gọi chung là “chạy model”, nhưng chúng xảy ra ở các thời điểm và có tác động khác nhau.

Sau bài học, bạn có thể:

- Phân biệt parse, compile và execute trong vòng đời một invocation dbt.
- Giải thích `execute`, `run_query()`, `flags.WHICH` và `ref()` ảnh hưởng thế nào đến việc sinh SQL và truy vấn dữ liệu.
- Viết macro dùng kết quả truy vấn mà không làm parse thất bại.
- Ngăn DDL/DML ngoài ý muốn chạy trong `dbt compile` hoặc `dbt docs generate`.
- Đọc SQL đã biên dịch, log và kết quả để chứng minh câu lệnh nào thật sự đã được gửi tới nền tảng dữ liệu.
- Phân biệt việc một model biên dịch được với việc model, test hoặc hook thực thi thành công.

Bài dùng **dbt Core v1, mốc minh họa 1.10.13, `dbt-postgres` 1.9.1 và SQL PostgreSQL**. Các phiên bản chỉ xác định phạm vi ví dụ; không phải thông báo bản mới nhất hoặc kết quả đã chạy trên môi trường của bạn. Runtime, adapter và kết nối được giả định đã chuẩn bị sẵn.

Các bảng và dữ liệu trong bài là fixture giả định. Các lệnh chỉ là hướng dẫn thực hành; chưa có invocation dbt nào được thực thi trong quá trình soạn bài. Nếu dự án dùng adapter, release track hoặc cơ chế artifact khác, cần đối chiếu tài liệu đúng phiên bản.

## 2. Một câu lệnh dbt đi qua những pha nào?

Có thể hình dung một invocation qua chuỗi sau:

```mermaid
flowchart LR
    A[Đọc file dự án] --> B[Parse: dựng manifest và DAG]
    B --> C[Compile: render Jinja thành SQL]
    C --> D[Execute: gửi SQL tới nền tảng dữ liệu]
    D --> E[Artifact, log và trạng thái]
```

### Parse

dbt đọc model, macro, YAML, `ref()` và `source()` để xây manifest và đồ thị phụ thuộc. Trong pha parse, SQL của model chưa được gửi tới warehouse; biến Jinja `execute` là `False` theo tài liệu dbt. Parse phát hiện nhiều lỗi cấu trúc, Jinja và DAG, nhưng không chứng minh câu SQL cuối cùng hợp lệ trên database.

### Compile

dbt giải quyết Jinja, macro, biến, `ref()` và cấu hình để tạo SQL cụ thể. Với một kết nối sống, bước compile có thể chạy truy vấn introspection hoặc `run_query()` để lấy dữ liệu phục vụ việc render. Vì thế compile không đồng nghĩa với “không có truy vấn”. SQL biên dịch thường được ghi dưới `target/`.

### Execute

dbt gửi câu lệnh tạo relation, kiểm tra dữ liệu hoặc thực hiện hook tới nền tảng dữ liệu. Trong giai đoạn compile/execute có kết nối, `execute` là `True`. Tuy nhiên, `execute == True` không chỉ xuất hiện khi model được materialize; `dbt compile` cũng có thể đánh giá Jinja trong ngữ cảnh này.

Tài liệu [execute variable](https://docs.getdbt.com/reference/dbt-jinja-functions/execute) mô tả parse không chạy SQL, còn compile/run giải quyết và thực thi các đoạn cần kết nối. Tài liệu [compile command](https://docs.getdbt.com/reference/commands/compile) cũng lưu ý compile tạo SQL nhưng không phải bước bắt buộc trước run.

## 3. “Sinh SQL” khác “truy vấn dữ liệu” như thế nào?

Xét model đơn giản:

```jinja
select
    order_id,
    amount * {{ var('tax_rate', 1.1) }} as gross_amount
from {{ ref('stg_orders') }}
```

Ở đây, Jinja sinh ra các mảnh văn bản:

- `var('tax_rate', 1.1)` có thể trở thành literal `1.1`.
- `ref('stg_orders')` trở thành tên relation đã được dbt giải quyết.
- Phần `select` cuối cùng được gửi đến database khi model thực thi.

Nếu `tax_rate` là `1.1`, SQL biên dịch có thể là:

```sql
select
    order_id,
    amount * 1.1 as gross_amount
from "analytics_lab"."dbt_lan"."stg_orders"
```

Việc thay `{{ ... }}` bằng văn bản chưa đọc một dòng nào từ `stg_orders`. Dữ liệu chỉ được đọc khi câu SQL được database phân tích/thực thi, hoặc khi một macro riêng gửi truy vấn để lấy dữ liệu trong lúc compile.

Ngược lại, macro sau vừa đọc dữ liệu vừa dựng câu SQL:

```jinja
{% set q %}
    select distinct payment_method
    from {{ ref('stg_orders') }}
    order by 1
{% endset %}
{% set result = run_query(q) %}
```

`run_query(q)` không trả về chuỗi SQL. Nó gửi `q` tới warehouse khi dbt đang ở ngữ cảnh có thể thực thi, rồi trả một bảng kết quả để Jinja xử lý. Một câu lệnh `select` trong `q` có thể không tạo relation, nhưng vẫn là truy vấn dữ liệu thật và chịu ảnh hưởng của mạng, quyền, tải và trạng thái nguồn.

Để chẩn đoán, hãy luôn hỏi hai câu riêng:

1. SQL cuối cùng được **sinh ra** là gì?
2. Câu lệnh nào đã **được gửi** tới nền tảng dữ liệu, ở pha nào và với danh tính nào?

Một SQL compiled đẹp không chứng minh các truy vấn phụ trợ đã thành công. Một truy vấn phụ trợ thành công cũng không chứng minh SQL model cuối cùng đúng logic.

## 4. `execute` không phải là cờ “đang chạy model”

`execute` là biến Jinja cho biết dbt đang ở pha xử lý có thể thực thi. Mẫu an toàn khi dùng kết quả truy vấn là:

```jinja
{% set payment_methods = [] %}

{% if execute %}
    {% set q %}
        select distinct payment_method
        from {{ ref('stg_orders') }}
        order by 1
    {% endset %}
    {% set result = run_query(q) %}
    {% if result is not none and result|length > 0 %}
        {% set payment_methods = result.columns[0].values() %}
    {% endif %}
{% endif %}

select
    order_id,
    {% for method in payment_methods %}
        sum(case when payment_method = '{{ method }}' then amount end)
            as {{ method }}_amount
        {% if not loop.last %},{% endif %}
    {% endfor %}
from {{ ref('stg_orders') }}
group by order_id
```

Trong parse, `payment_methods` giữ danh sách rỗng nên Jinja không cố đọc `result.columns`. Nếu bỏ guard và truy cập thuộc tính của kết quả khi parse chưa có, model có thể lỗi với thông báo kiểu `'None' has no attribute ...`.

Nhưng guard chỉ với `execute` **không ngăn truy vấn trong `dbt compile`**. Khi compile có kết nối, dbt cũng đánh giá Jinja với `execute == True`; `run_query()` có thể chạy trong compile, docs generate hoặc các workflow khác. Tài liệu [run_query](https://docs.getdbt.com/reference/dbt-jinja-functions/run_query) và [execute](https://docs.getdbt.com/reference/dbt-jinja-functions/execute) nêu rõ giới hạn này.

Nếu mục tiêu là chỉ đọc dữ liệu khi model thực sự được xây dựng, cần thêm điều kiện command:

```jinja
{% set payment_methods = [] %}

{% if execute and flags.WHICH in ['run', 'build'] %}
    {% set q %}
        select distinct payment_method
        from {{ ref('stg_orders') }}
        order by 1
    {% endset %}
    {% set result = run_query(q) %}
    {% if result is not none and result|length > 0 %}
        {% set payment_methods = result.columns[0].values() %}
    {% endif %}
{% endif %}
```

Khi truy vấn bị bỏ qua trong compile/docs, phần còn lại của macro phải xử lý `result = none` hoặc danh sách rỗng. Không viết code tiếp theo giả định lúc nào cũng có result.

## 5. `flags.WHICH` và tác động của từng lệnh

`flags` chứa các cờ của invocation. `flags.WHICH` giúp macro phân biệt command hiện tại, chẳng hạn `run`, `build` hoặc `compile`. Không nên dùng các cờ biến động để định nghĩa phụ thuộc parse-time; partial parsing có thể giữ cấu hình cũ nếu thiết kế sai. Xem [flags variable](https://docs.getdbt.com/reference/dbt-jinja-functions/flags).

| Lệnh | Có parse | Có compile/render | Có thể execute SQL model | `run_query()` có thể chạy nếu có kết nối |
|---|---:|---:|---:|---:|
| `dbt parse` | Có | Không tạo SQL thực thi cho node | Không | Không ở pha execute |
| `dbt compile` | Có | Có | Không materialize model | Có, nếu macro được chạm tới |
| `dbt run` | Có | Có | Có | Có |
| `dbt build` | Có | Có | Có model/test/resource được chọn | Có |
| `dbt test` | Có | Có test SQL | Chạy test | Có trong compile phụ trợ |
| `dbt docs generate` | Có | Thường compile dự án | Không xây model | Có nếu Jinja gọi query |

Bảng này nói về hành vi tổng quát; selector, macro, hook và adapter có thể làm invocation cụ thể phức tạp hơn. `dbt run` chỉ chạy model, không tự chạy test, snapshot hoặc seed; `dbt build` có thể phối hợp nhiều loại tài nguyên. Xem [run command](https://docs.getdbt.com/reference/commands/run).

Nếu macro chứa DDL/DML, hãy thiết kế điều kiện command thật chặt. Một macro được gọi từ model có thể bị chạm tới trong compile dù bạn chỉ định gọi “khi chạy”. Không dùng tên file hoặc lời bình luận để suy ra thời điểm thực thi; chỉ hành vi command và điều kiện Jinja mới quyết định.

## 6. `ref()` được phát hiện ở parse-time

`ref()` có hai vai trò:

1. Trả relation phù hợp với target khi SQL được render.
2. Đăng ký quan hệ phụ thuộc để dbt sắp xếp DAG.

Ví dụ:

```sql
select *
from {{ ref('stg_orders') }}
```

Ngay khi parse model, dbt có thể thấy `ref('stg_orders')` và tạo cạnh phụ thuộc. Khi compile/execute, relation được giải quyết theo database, schema, alias và target.

Một lỗi dễ gặp là giấu `ref()` trong nhánh chỉ được đánh giá khi execute:

```jinja
{% if execute %}
    {% set q %}
        select max(order_id)
        from {{ ref('stg_orders') }}
    {% endset %}
    {% set result = run_query(q) %}
{% endif %}

select 1 as probe
```

Trong parse, nhánh có thể không được đi qua nên dbt không ghi nhận dependency. Khi execute, `ref()` xuất hiện bất ngờ và dbt có thể báo lỗi dependency. Nếu cần dependency luôn được nhận diện, đặt `ref()` trong một vị trí parse được hoặc khai báo phụ thuộc theo cơ chế được tài liệu hỗ trợ. Tài liệu [ref function](https://docs.getdbt.com/reference/dbt-jinja-functions/ref) cảnh báo về `ref()` ẩn trong nhánh điều kiện.

Có thể tách relation thành biến ngoài nhánh:

```jinja
{% set orders_relation = ref('stg_orders') %}

{% if execute and flags.WHICH in ['run', 'build'] %}
    {% set q %}
        select max(order_id) from {{ orders_relation }}
    {% endset %}
    {% set result = run_query(q) %}
{% endif %}

select * from {{ orders_relation }}
```

Cách này giúp parse thấy `ref()` và model chính vẫn có dependency rõ. Tuy nhiên, nếu query chỉ là introspection và bị bỏ qua ở parse, cần xử lý trường hợp `result` không có dữ liệu.

Không đặt `ref()` trong một chuỗi SQL chưa được dbt nhìn thấy rồi kỳ vọng DAG tự phát hiện. Nếu bạn dựng tên relation bằng nối chuỗi hoặc đọc từ dữ liệu, hãy cân nhắc liệu dependency có còn tĩnh và giải thích được không.

## 7. Compile cần kết nối trong nhiều trường hợp

`dbt compile` thường được hiểu là chỉ viết SQL vào `target/`, nhưng với project có introspection, dbt có thể cần kết nối để:

- Xây relation cache.
- Kiểm tra trạng thái relation hiện có.
- Thực hiện macro `run_query()`.
- Giải quyết thông tin phụ thuộc vào adapter hoặc catalog.

Tài liệu [compile FAQ](https://docs.getdbt.com/reference/commands/compile#why-dbt-compile-needs-a-data-platform-connection) nêu rằng compile có thể chạy truy vấn introspection và có `execute == True`. Nếu muốn chỉ đọc/validate mã mà không cần data platform, dùng `dbt parse` và hiểu rằng manifest không có compiled SQL đầy đủ.

`compile` không phải tiền đề bắt buộc của `run`; các lệnh build tự compile. Gọi compile trước run vẫn hữu ích khi cần xem SQL, nhưng nó có thể phát sinh tải và truy vấn mà người vận hành không dự tính. Nếu macro có side effect, compile trước run còn có thể thay đổi trạng thái ngoài ý muốn.

Khi dùng SQL client để chạy SQL compiled thủ công, nhớ rằng SQL đó có thể đã được sinh với target/schema/biến của một invocation khác. Đối chiếu commit, target, profile, biến, artifact path và thời điểm. Không coi việc chạy thành công trong client quyền cao là bằng chứng model sẽ chạy thành công trong dbt runner.

## 8. Dự án fixture để quan sát hai pha

Dự án `de_compile_lab` dùng database giả định `analytics_lab`, schema phát triển `dbt_compile_lab` và target `dev`. Không dùng nguồn production. Cấu trúc:

```text
de_compile_lab/
├── dbt_project.yml
├── config/profiles.yml
├── models/
│   ├── raw_orders.sql
│   ├── order_metrics.sql
│   └── models.yml
├── macros/
│   ├── get_payment_methods.sql
│   └── emit_audit_query.sql
└── tests/
    └── assert_order_metrics.sql
```

Tệp `dbt_project.yml`:

```yaml
name: de_compile_lab
version: '1.0.0'
config-version: 2
profile: de_compile_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
macro-paths: ['macros']
test-paths: ['tests']
models:
  de_compile_lab:
    +materialized: view
```

Tệp `config/profiles.yml` nhận credential qua môi trường:

```yaml
de_compile_lab:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_LAB_HOST') }}"
      port: 5432
      dbname: "{{ env_var('DBT_LAB_DATABASE') }}"
      user: "{{ env_var('DBT_LAB_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: dbt_compile_lab
      threads: 2
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_LAB_CA') }}"
```

Tên host, database, CA và credential là giá trị do môi trường cấp; đoạn này không tạo kết nối thật. Tách `config/`, `.venv/`, `target/`, `logs/` và secret khỏi Git. Chỉ chạy các ví dụ có side effect trong schema lab mới.

Tạo `models/raw_orders.sql`:

```sql
{{ config(materialized='view') }}

with fixture(order_id, payment_method, amount) as (
    values
        (101, 'card', 100),
        (102, 'cash', 80),
        (103, 'card', 50)
)
select order_id, payment_method, amount
from fixture
```

Tạo `models/models.yml`:

```yaml
version: 2
models:
  - name: raw_orders
    columns:
      - name: order_id
        data_tests: [not_null, unique]
```

Model fixture có ba dòng, hai phương thức thanh toán và tổng tiền 230. Vì nguồn nằm trong CTE, bài không cần seed hoặc bảng ngoài. Khi học cách compile/run, điều này giúp phân biệt vấn đề Jinja với vấn đề ingestion.

## 9. Macro trả danh sách dữ liệu để sinh SQL

Tạo `macros/get_payment_methods.sql`:

```jinja
{% macro get_payment_methods() %}
    {% set methods = [] %}

    {% if execute and flags.WHICH in ['run', 'build'] %}
        {% set q %}
            select distinct payment_method
            from {{ ref('raw_orders') }}
            order by payment_method
        {% endset %}
        {% set result = run_query(q) %}

        {% if result is not none and result|length > 0 %}
            {% set methods = result.columns[0].values() %}
        {% endif %}
    {% endif %}

    {% do return(methods) %}
{% endmacro %}
```

`return` giữ kiểu dữ liệu danh sách trong ngữ cảnh macro; dùng `{% do return(...) %}` để không chèn biểu diễn danh sách vào SQL. Xem [return function](https://docs.getdbt.com/reference/dbt-jinja-functions/return).

Macro này cố ý chỉ đọc warehouse khi command là `run` hoặc `build`. Khi compile, nó trả danh sách rỗng nên model vẫn cần có SQL hợp lệ trong trường hợp không có phương thức. Đây là một lựa chọn thiết kế: compile sẽ không dựng các cột động từ dữ liệu hiện tại. Nếu yêu cầu compile phải hiển thị cột động, cần chấp nhận kết nối/query trong compile và ghi rõ chi phí cùng phụ thuộc đó.

Tạo `models/order_metrics.sql`:

```jinja
{% set methods = get_payment_methods() %}

select
    count(*) as order_count,
    sum(amount) as total_amount
    {% for method in methods %}
        , sum(case when payment_method = '{{ method }}'
                   then amount else 0 end) as {{ method }}_amount
    {% endfor %}
from {{ ref('raw_orders') }}
```

Nếu `dbt compile` được gọi trước `run`, `methods` rỗng và SQL compiled chỉ có `order_count`/`total_amount`. Khi `dbt run`, macro có thể đọc `card`, `cash` và sinh thêm hai cột. Sự khác nhau này có thể gây bất ngờ cho người review artifact: SQL compile không nhất thiết giống SQL run nếu macro phụ thuộc dữ liệu và cố ý lọc command.

Một thiết kế cần artifact compile ổn định hơn có thể dùng danh sách cấu hình tĩnh (`vars`), mapping được quản lý phiên bản hoặc model pivot khác. Không dùng dữ liệu hiện tại để thay đổi schema output của model nếu downstream cần contract cột ổn định.

Để giữ schema ổn định cho lab, có thể thay macro bằng danh sách tĩnh:

```jinja
{% set methods = ['card', 'cash'] %}
```

Khi đó compile và run sinh cùng cột, còn query dữ liệu chỉ nằm trong `from {{ ref(...) }}` lúc execute. Lựa chọn động hay tĩnh phải gắn với hợp đồng output, không chỉ sự tiện lợi của Jinja.

## 10. `run_query()` có thể đọc, ghi và gây side effect

`run_query()` là wrapper cho statement block, trả bảng kết quả nếu query có result; DDL/DML thường trả `none`. Nó không tự bắt đầu một transaction. Quan trọng hơn, query chạy trong mọi workflow compile có kết nối nếu code chạm tới macro. Xem [run_query](https://docs.getdbt.com/reference/dbt-jinja-functions/run_query).

Macro nguy hiểm:

```jinja
{% macro reset_lab_marker() %}
    {% set q %}
        delete from {{ target.schema }}.lab_marker
    {% endset %}
    {% do run_query(q) %}
{% endmacro %}
```

Nếu model gọi `{{ reset_lab_marker() }}`, lệnh xóa có thể chạy trong compile, docs generate hoặc run, tùy command và guard. Không gọi macro như vậy trong model có thể được compile tự động.

Nếu thật sự cần một thao tác maintenance có chủ ý, giới hạn command và đưa macro vào invocation riêng:

```jinja
{% macro reset_lab_marker() %}
    {% if execute and flags.WHICH == 'run-operation' %}
        {% set q %}
            delete from {{ target.schema }}.lab_marker
        {% endset %}
        {% do run_query(q) %}
    {% endif %}
{% endmacro %}
```

Ngay cả guard này cũng chưa thay thế xác nhận quyền, transaction, idempotency và selector. `run-operation` có thể được gọi bởi người dùng hoặc scheduler; cần xác nhận arguments và đích. Không đặt DDL/DML “ẩn” trong model chỉ để chạy thuận tiện.

Một thao tác đọc metadata cũng có chi phí. Ví dụ gọi `select count(*)` trên bảng lớn trong compile có thể quét dữ liệu trước khi bất kỳ model nào materialize. Nếu chỉ cần metadata, ưu tiên catalog/information schema hoặc cơ chế adapter phù hợp; vẫn phải xem tải và quyền.

Không dùng `run_query()` để thay một model SQL chỉ vì muốn “đọc trước rồi sinh bảng”. Khi logic có thể biểu diễn bằng quan hệ SQL, để database tối ưu một query model thường dễ theo dõi hơn. Dùng Jinja để điều khiển cấu trúc và tạo SQL; dùng model/materialization để tạo kết quả dữ liệu.

## 11. Statement block và giới hạn phiên bản

Statement block linh hoạt hơn `run_query`, có thể chọn fetch result hoặc không. Tài liệu hiện tại ghi rõ statement block theo cú pháp mới áp dụng dbt v2.0 trở lên; ví dụ bài cố định dbt Core v1 nên không lấy cú pháp v2 làm lệnh bắt buộc cho project này. Xem [statement blocks](https://docs.getdbt.com/reference/dbt-jinja-functions/statement-blocks).

Nguyên tắc không phụ thuộc phiên bản:

- Khi cần kết quả để dựng SQL, phải xử lý parse không có result.
- Khi không cần kết quả, không cố đọc `.columns` hoặc `.table` của `none`.
- Khi có DDL/DML, giới hạn command và ghi rõ transaction/rollback.
- Không trộn cú pháp statement của v2 vào bộ runtime v1 chỉ vì tài liệu web đang hiển thị v2.

Ví dụ ý tưởng đọc result trong dbt v1 dùng `run_query()`:

```jinja
{% set values = [] %}
{% if execute and flags.WHICH == 'run' %}
    {% set result = run_query('select code from ' ~ ref('dim_codes')) %}
    {% if result is not none %}
        {% set values = result.columns[0].values() %}
    {% endif %}
{% endif %}
```

Nếu query có thể trả NULL, xử lý kiểu dữ liệu trước khi dùng làm tên cột hoặc literal. Không đưa trực tiếp giá trị dữ liệu vào identifier chưa được allowlist. `run_query()` không tự sanitize tên cột và không phải cơ chế parameter binding.

Trong model, một giá trị dữ liệu như `card` có thể được dùng trong string literal an toàn hơn khi đã allowlist; vẫn cần escape nếu domain cho phép dấu nháy. Một tên cột động cần quy tắc identifier riêng; không biến mọi giá trị nguồn thành SQL bằng nối chuỗi.

## 12. Literal SQL, identifier và dữ liệu đều có rủi ro khác nhau

Jinja thường nối chuỗi, nhưng ba loại đầu vào cần cách xử lý khác:

| Loại | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Literal | `'VN'`, `date '2026-11-01'` | Đã quote/escape đúng kiểu chưa? |
| Identifier | Tên cột `card_amount` | Có nằm trong allowlist, quy tắc tên và adapter không? |
| Đoạn SQL | `where amount > 0` | Ai được phép định nghĩa? Có thể đưa DML/DDL ngoài ý muốn không? |

Một biến `var('market')` nên được kiểm tra trong allowlist trước khi chèn:

```jinja
{% set market = var('market') %}
{% if market not in ['VN', 'TH'] %}
    {% do exceptions.raise_compiler_error('market khong hop le') %}
{% endif %}

select *
from {{ ref('orders') }}
where market = '{{ market }}'
```

Đoạn này vẫn giả định các literal allowlist không chứa ký tự cần escape. Với miền tự do, dùng cơ chế quote/cast phù hợp của adapter hoặc thiết kế input khác; không chỉ nối dấu nháy quanh chuỗi.

Đừng dùng `env_var()` để đưa secret vào SQL model. Secret dùng cho profile/package theo cơ chế dbt có thể bị cấm ở model SQL và được scrub log; dữ liệu nghiệp vụ không nên bị trộn với credential. Xem [env_var secrets](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var#secrets).

## 13. Compile artifact và SQL thực sự gửi đi

Tạo artifact path riêng cho từng câu hỏi:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_compile_lab',
    '--target', 'dev'
)
```

Phân tích cấu trúc mà không query warehouse:

```powershell
& $dbt parse @common --target-path target/parse_only
if ($LASTEXITCODE -ne 0) { throw 'Parse that bai' }
```

Biên dịch với kết nối:

```powershell
& $dbt compile @common --select order_metrics --target-path target/compile_order_metrics --log-path logs/compile_order_metrics
if ($LASTEXITCODE -ne 0) { throw 'Compile that bai' }
```

Mở SQL dưới `target/compile_order_metrics/compiled/...`. Với macro lọc `flags.WHICH in ['run','build']`, compile không đọc methods nên artifact không có cột động `card_amount`/`cash_amount`. Đây là hành vi được thiết kế, không tự là lỗi.

Chạy model:

```powershell
& $dbt run @common --select raw_orders order_metrics --target-path target/run_order_metrics --log-path logs/run_order_metrics
if ($LASTEXITCODE -ne 0) { throw 'Run that bai' }
```

Trong run, upstream `raw_orders` được dựng trước nhờ `ref()`. Macro có thể đọc `raw_orders`, sinh SQL có cột thanh toán, rồi model được materialize. Artifact `target/run_order_metrics` và log cần được đọc cùng invocation; không so compiled của compile trước với output run sau mà không ghi khác biệt.

Nếu muốn compile SQL của đúng command run mà không materialize, không có một cờ biến compile thành “compile như run” một cách chung cho mọi macro. Có thể dùng biến cấu hình tĩnh hoặc thiết kế macro cho phép chế độ preview riêng, nhưng phải ghi rõ preview có đọc warehouse hay không.

`target/compiled` thường chứa select đã render; `target/run` có SQL xây dựng theo materialization. Câu lệnh introspection từ `run_query()` có thể không nằm trong một file model compiled; cần đọc log/query history để chứng minh nó đã chạy. Artifact không phải toàn bộ lịch sử statement của nền tảng.

## 14. Bài kiểm tra nhỏ cho model động

Tạo `tests/assert_order_metrics.sql`:

```sql
with inspected as (
    select
        count(*) as observed_rows,
        coalesce(sum(order_count), 0) as observed_orders,
        coalesce(sum(total_amount), 0) as observed_total
    from {{ ref('order_metrics') }}
)
select *
from inspected
where observed_rows <> 1
   or observed_orders <> 3
   or observed_total <> 230
```

Test này chỉ kiểm tra các cột ổn định `order_count` và `total_amount`; nó không yêu cầu cột động được macro sinh ra. Vì macro chỉ lấy methods khi `run`/`build`, `dbt test` riêng có thể không sinh cùng schema động nếu macro vẫn lọc command. Đây là một ví dụ quan trọng: code macro phải thiết kế cho mọi command mà resource được compile.

Để test/run có schema ổn định, chuyển danh sách phương thức thành cấu hình tĩnh:

```jinja
{% set methods = ['card', 'cash'] %}
```

Hoặc sửa macro cho phép một biến `preview_methods` được cấp bằng `--vars` trong compile/test, rồi kiểm tra giá trị đó có khớp contract. Không để `dbt test` vô tình bỏ các cột mà model run đã tạo nếu test cần đọc chúng.

Một test đạt với cột ổn định không chứng minh cột động đúng. Nếu contract yêu cầu `card_amount=150` và `cash_amount=80`, thêm kiểm tra explicit sau khi output đã ổn định; đừng dựa trên một vòng lặp Jinja đọc dữ liệu ngẫu nhiên ở mỗi command.

## 15. Partial parsing và giá trị có thể bị cũ

dbt có thể dùng partial parsing để không đọc lại toàn bộ project sau mỗi invocation. Cơ chế này lưu manifest nội bộ và chỉ xử lý file được cho là thay đổi. Điều đó giúp vòng lặp phát triển nhanh hơn, nhưng có giới hạn khi parse-time config/phụ thuộc dùng giá trị biến động như flags, `run_started_at` hoặc `invocation_id`.

Không dùng một giá trị thay đổi mỗi invocation để quyết định `ref()`, dependency hoặc thuộc tính parse-time. Ví dụ nguy hiểm:

```jinja
# Không dùng như cấu hình parse-time trong bài
{% if invocation_id() == 'mot-gia-tri-thay-doi' %}
  # cấu hình/phụ thuộc khác nhau
{% endif %}
```

Một giá trị thay đổi có thể khiến manifest cũ được tái sử dụng không đúng mong đợi. Tài liệu [Project parsing](https://docs.getdbt.com/reference/parsing) khuyến cáo tránh dùng context biến động cho dependencies/config/properties.

Trong chẩn đoán, nếu vừa sửa macro, profile, `dbt_project.yml` hoặc biến môi trường mà kết quả dường như không đổi, ghi nhận tình trạng partial parsing và thực hiện một lần parse đầy đủ có chủ đích ở vùng an toàn:

```powershell
& $dbt parse @common --no-partial-parse --target-path target/parse_full
if ($LASTEXITCODE -ne 0) { throw 'Parse day du that bai' }
```

Cờ này thuộc nhánh v1 của bài; đừng sao chép vào dbt v2 nếu phiên bản đó đã thay đổi cờ. Parse đầy đủ không sửa logic sai; nó chỉ giúp loại một giả thuyết về cache. Sau đó đối chiếu manifest, compiled SQL và invocation mới.

Đừng xóa `partial_parse.msgpack`, `target/` hoặc log trong production chỉ vì nghi ngờ cache mà chưa giữ bằng chứng. Trước hết lưu artifact cần thiết, rồi dọn trong workspace thử nghiệm theo quy trình.

## 16. Hooks, macros và thứ tự thực thi

SQL model không phải nơi duy nhất có thể tạo truy vấn. Các nguồn khác gồm:

- `pre-hook` trước materialization.
- `post-hook` sau materialization.
- `on-run-start`/`on-run-end` ở cấp invocation.
- Macro được gọi trong model hoặc hook.
- Materialization tùy chỉnh của package.

Một compile artifact của model có thể không hiển thị toàn bộ DDL/hook. Khi job ảnh hưởng dữ liệu ngoài relation chính, đọc log/query history và cấu hình hook tương ứng.

Ví dụ hook có side effect:

```yaml
# Minh họa, không đưa vào fixture mặc định
models:
  de_compile_lab:
    order_metrics:
      +post-hook: "grant select on {{ this }} to role_reporting"
```

Hook này không phải dữ liệu nghiệp vụ, nhưng vẫn cần quyền và có thể thất bại sau khi model đã được tạo. Nếu hook gọi macro có `run_query`, compile/build có thể có truy vấn phụ trợ tùy cách hook được đánh giá. Ghi rõ owner, quyền và khả năng retry.

Không dùng `if execute` để giả định hook chỉ chạy trong `run`; một workflow compile có thể đánh giá Jinja. Cần kiểm tra command bằng `flags.WHICH` nếu side effect phải giới hạn. Với DDL/DML, cân nhắc tách thành `run-operation` hoặc task maintenance riêng để người vận hành nhìn thấy rõ tác động.

Một macro có thể được gọi từ nhiều model và nhiều command. Khi sửa macro, lập danh sách resource bị ảnh hưởng, không chỉ chạy một model đại diện rồi kết luận mọi nơi an toàn.

## 17. Chẩn đoán theo bằng chứng, không theo tên pha

| Triệu chứng | Câu hỏi phân biệt | Bằng chứng cần lấy |
|---|---|---|
| Parse lỗi thuộc tính của result | Jinja đọc `result` khi `execute=False`? | Model/macro, stack trace, command |
| Compile chạy truy vấn bất ngờ | Có `run_query()` hoặc introspection nào được chạm tới? | Query history, log, macro và `flags.WHICH` |
| SQL compile thiếu cột động | Macro có chủ đích bỏ query ngoài run/build? | Compiled SQL, command, output contract |
| Run lỗi relation chưa tồn tại | `ref()` có được nhận ở parse và upstream đã chạy? | Manifest DAG, selector, target schema |
| Test lỗi cột không tồn tại | Test compile trong command khác làm schema model khác? | Compiled test/model, config, relation columns |
| DML chạy khi docs generate | Macro chỉ guard `execute`, không guard command? | Log docs, query history, macro condition |
| Sửa macro nhưng output không đổi | Partial parsing hoặc artifact cũ? | Invocation ID, manifest metadata, parse mode |
| Query phụ trợ đọc dữ liệu sai target | Profile/target/schema của compile khác run? | `target` context, log args, relation name |
| Model chạy nhưng số liệu sai | SQL sinh đúng nhưng logic/nguồn/grain sai? | SQL, dữ liệu fixture, test độc lập |

Trình tự khoanh vùng:

1. Ghi command, commit, runtime, profile, target và đường dẫn artifact.
2. Xác định lỗi xảy ra ở parse, compile hay execute từ log/error.
3. Mở SQL compiled của đúng invocation, không lấy tệp cũ cùng tên.
4. Liệt kê mọi macro/hook/query phụ trợ có thể chạy trong command.
5. Đối chiếu relation, quyền và trạng thái dữ liệu ở nền tảng.
6. Tái hiện bằng selector nhỏ và fixture ổn định.
7. Sửa một lớp, chạy lại bước cần thiết và ghi giới hạn kết luận.

Một lệnh `dbt compile` có exit code 0 chỉ nói invocation compile hoàn tất theo phạm vi; nó không bảo đảm một lệnh `run` sau đó không lỗi. Một `run` thành công cũng không chứng minh test, hook sau đó hoặc query consumer đúng.

## 18. Artifact và log cần nối cùng invocation

Manifest mô tả node, config và dependencies của project. `run_results.json` mô tả trạng thái các node đã thực thi trong một invocation; nó không chứa toàn bộ node chưa chạy. SQL compiled cho biết kết quả render ở một thời điểm, còn log/query history cho biết truy vấn phụ trợ và statement được gửi.

Mẫu PowerShell nối result với manifest:

```powershell
$root = Join-Path $projectDir 'target\run_order_metrics'
$results = Get-Content (Join-Path $root 'run_results.json') -Raw | ConvertFrom-Json
$manifest = Get-Content (Join-Path $root 'manifest.json') -Raw | ConvertFrom-Json

$results.results |
    Select-Object unique_id, status, execution_time, message

$nodeId = 'model.de_compile_lab.order_metrics'
$node = $manifest.nodes.PSObject.Properties[$nodeId].Value
$node | Select-Object original_file_path, database, schema, alias, relation_name
$node.depends_on.nodes
```

Các field cụ thể có thể phụ thuộc schema artifact của phiên bản. Đối chiếu metadata, thời điểm và commit trước khi nối. Một manifest từ compile trước khi sửa có thể cùng `unique_id` với run results sau sửa nhưng không mô tả cùng SQL nguồn.

Log `logs/dbt.log` thường chứa mức chi tiết và thread; query history của PostgreSQL/warehouse mới là nơi xác nhận câu lệnh phụ trợ thật sự đến nền tảng. Không in password, token hoặc toàn bộ biến môi trường khi thu bằng chứng.

Nếu `run_query()` trả result trong run nhưng compiled SQL không chứa query `select distinct`, đó là bình thường: query phụ trợ dùng để sinh SQL không nhất thiết được ghi như một phần của câu SELECT model. Tìm nó trong log/query history và ghi command đã kích hoạt.

Artifact path không tách database state. Hai thư mục `target/compile_a` và `target/compile_b` vẫn có thể cùng compile trước một relation đã thay đổi. Nếu cần tái lập, dùng schema/fixture/target riêng hoặc đóng băng đầu vào phù hợp.

## 19. Bài tập thực hành và phân tích

### Bài A — Phân loại câu lệnh

Với từng đoạn sau, cho biết nó là sinh SQL, truy vấn phụ trợ, hay SQL materialization; nêu pha có thể xảy ra:

```jinja
select * from {{ ref('stg_orders') }}
```

```jinja
{% set r = run_query('select max(order_id) from ' ~ ref('stg_orders')) %}
```

```sql
create or replace view dbt_compile_lab.order_metrics as select ...
```

Câu trả lời phải nêu điều gì có thể xảy ra trong parse, compile và execute, không chỉ gắn nhãn “Jinja” hoặc “SQL”.

### Bài B — Sửa macro thiếu guard

Macro lỗi:

```jinja
{% macro get_latest_order() %}
    {% set q %}
        select max(order_id) from {{ ref('raw_orders') }}
    {% endset %}
    {% set result = run_query(q) %}
    {{ return(result.columns[0].values()[0]) }}
{% endmacro %}
```

1. Vì sao parse có thể lỗi?
2. Vì sao thêm `if execute` nhưng không thêm `flags.WHICH` vẫn có thể query trong compile?
3. Viết nguyên tắc sửa để macro trả giá trị dự phòng khi không có result.
4. Nếu macro dùng giá trị để dựng WHERE clause, cần kiểm tra thêm gì trước khi chèn?

### Bài C — Dự đoán output động

Macro `get_payment_methods()` của bài chỉ query khi `flags.WHICH in ['run','build']`.

1. SQL compiled của `dbt compile --select order_metrics` có các cột `card_amount`, `cash_amount` không?
2. SQL được render khi `dbt run` có thể có chúng không?
3. Vì sao một test chạy riêng có thể không thấy cùng schema output?
4. Nêu hai thiết kế để compile/test/run có schema ổn định.

### Bài D — Phát hiện side effect

Một macro gọi:

```jinja
{% do run_query('delete from ' ~ target.schema ~ '.lab_marker') %}
```

Một model gọi macro đó. Nhóm muốn chạy `dbt docs generate` trước khi triển khai.

1. Rủi ro là gì?
2. Guard nào cần có nếu thao tác chỉ dành cho `run-operation`?
3. Vì sao quyền database và transaction vẫn cần được thiết kế sau guard?
4. Nơi nào cần kiểm tra để chứng minh DELETE đã xảy ra hoặc không xảy ra?

### Bài E — Nối artifact sai invocation

Bạn có `manifest.json` từ commit A, SQL compiled từ target cũ, run results từ commit B và log gồm ba job. Tên model đều giống nhau.

Nêu các trường cần đối chiếu trước khi kết luận SQL nào đã tạo relation. Nếu không đủ bằng chứng, ghi biên bản thế nào?

### Bài F — Thực hành có kiểm soát

Nếu có schema lab mới, tạo fixture, macro và model như bài. Thực hiện parse, compile, run và test ở các thư mục artifact riêng. Thu log/query history cho truy vấn phụ trợ nếu macro được phép query lúc run. So sánh SQL compiled với relation thật và ghi những khác biệt có chủ đích.

Nếu chưa có kết nối, chỉ hoàn thành phân tích tĩnh và tính tổng fixture 230; đánh dấu bước compile/run/query history chưa thực hiện. Không tạo log giả.

## 20. Gợi ý tự đối chiếu và tiêu chí bàn giao

### Đối chiếu bài A

`ref()` trong SELECT giúp render tên relation và đăng ký dependency; truy vấn dữ liệu xảy ra khi SELECT được thực thi. `run_query()` gửi truy vấn phụ trợ khi code được đánh giá ở ngữ cảnh có thể execute, kể cả compile có kết nối nếu không giới hạn command. `create view` là materialization thực thi trên nền tảng, có thể được dbt sinh thêm quanh SQL model.

### Đối chiếu bài B

Parse có thể lỗi vì `result` chưa có bảng kết quả khi `execute=False`. Guard `execute` bảo vệ truy cập trong parse nhưng không ngăn compile có kết nối; thêm `flags.WHICH` nếu query chỉ dành cho run/build. Giá trị dự phòng nên là `none`, danh sách rỗng hoặc một giá trị tĩnh đã được contract cho phép; phần SQL sau đó phải xử lý trường hợp này. Trước khi chèn vào WHERE, kiểm tra kiểu, allowlist, quote và khả năng giá trị chứa ký tự SQL.

### Đối chiếu bài C

Compile theo thiết kế không đọc methods nên không có cột động; run có thể đọc `card`/`cash` và sinh hai cột. Test command khác có thể lại bỏ query, dẫn tới schema/compiled SQL khác. Để ổn định, dùng danh sách tĩnh/vars được quản lý hoặc tách bước pivot dữ liệu thành model SQL với contract cột rõ ràng.

### Đối chiếu bài D

DELETE có thể chạy trong compile/docs nếu macro chạm tới `run_query()` với kết nối. Guard `execute and flags.WHICH == 'run-operation'` giới hạn command, nhưng vẫn cần xác nhận target/schema, quyền, transaction, idempotency và người được phép gọi operation. Kiểm tra log dbt và query history của database theo invocation; artifact model không nhất thiết chứa statement DELETE.

### Đối chiếu bài E

Đối chiếu commit/revision, invocation ID, thời điểm, profile/target, args, artifact path và metadata runtime. Nếu không chứng minh được các tệp cùng invocation, ghi “không đủ bằng chứng để nối SQL với relation” và thu lại một lần tái hiện nhỏ có định danh; không chọn tệp gần nhất theo tên.

### Tiêu chí bàn giao

Một bài chẩn đoán đạt khi người nhận biết được:

- SQL nào được sinh ở compile và statement nào được gửi lúc execute.
- Macro nào có thể query warehouse, ở command nào và với side effect nào.
- Dependency nào được dbt phát hiện ở parse, selector nào được chạy và relation nào được tạo.
- Artifact/log nào thuộc đúng invocation, cùng các giới hạn bằng chứng.
- Cách test trường hợp không có result, giá trị null, nguồn rỗng và output động.
- Vì sao kết luận “compile đạt” không mở rộng thành “run/test/business logic đạt”.

Fixture của bài chỉ có ba dòng và tổng 230. Nó đủ để minh họa thời điểm sinh cột và truy vấn phụ trợ, nhưng không đủ để đánh giá tải warehouse, độ an toàn của dữ liệu thật hoặc tính đúng của mọi macro. Khi đưa Jinja và truy vấn dữ liệu vào pipeline Data Engineering, phải giữ ranh giới rõ giữa mã tạo câu lệnh, câu lệnh đọc dữ liệu và thao tác materialize/kiểm tra trên nền tảng.