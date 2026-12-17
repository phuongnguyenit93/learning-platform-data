# Sử dụng biến, target và cấu hình theo môi trường

## 1. Mục tiêu: cùng mã nguồn, đúng ngữ cảnh chạy

Trong một hệ thống Data Engineering, cùng một model dbt có thể được chạy trên máy phát triển, trong CI hoặc bởi lịch vận hành. Mỗi nơi có thể dùng danh tính, schema đầu ra, nguồn đầu vào và ngân sách tài nguyên khác nhau. Ngoài ra, một lần chạy bù dữ liệu cần khoảng thời gian khác với lần chạy thường lệ.

Nếu những khác biệt này được viết trực tiếp vào nhiều bản SQL, các bản dễ lệch nhau. Nếu chúng được gom thành các biến tùy ý mà thiếu hợp đồng, người vận hành lại khó biết một kết quả được tạo bằng quy tắc nào. Mục tiêu là giữ mã biến đổi có thể quản lý phiên bản, đồng thời làm rõ các giá trị được lựa chọn cho từng invocation.

Sau bài học, bạn có thể:

- Chọn đúng giữa biến dự án `var()`, biến môi trường `env_var()`, đối tượng `target` và cấu hình tài nguyên `config()`.
- Giải thích thứ tự ưu tiên của biến và cấu hình mà không trộn hai cơ chế.
- Kiểm tra kiểu, miền giá trị và khoảng thời gian trước khi ghép biến vào SQL.
- Tách nguồn đọc, đích ghi và tham số nghiệp vụ giữa các môi trường.
- Đối chiếu SQL biên dịch, kết quả và bằng chứng của đúng lần chạy.

Các ví dụ có thể thực hành độc lập trên **dbt Core v1, mốc minh họa 1.10.13, adapter PostgreSQL tương thích**. SQL dùng cú pháp PostgreSQL. Bài giả định runtime, adapter, kết nối và vùng phát triển đã được chuẩn bị; không hướng dẫn cài lại công cụ. Mốc phiên bản này giúp xác định phạm vi ví dụ, không phải tuyên bố đó là phiên bản mới nhất.

Tài liệu dbt hiện có thêm cơ chế `vars.yml` từ v1.12. Bài dùng `vars:` trong `dbt_project.yml` và `--vars` cho nhánh đã chọn, không giả định mọi tính năng cấu hình mới đều có trong phiên bản cũ. Tham chiếu [Project variables](https://docs.getdbt.com/docs/build/project-variables).

Toàn bộ dữ liệu giao dịch trong bài là dữ liệu giả định. Các lệnh và kết quả kỳ vọng dùng cho học tập, chưa phải bằng chứng đã chạy trên một cơ sở dữ liệu thật.

## 2. Phân biệt bốn cơ chế thường bị gọi chung là biến

| Cơ chế | Nguồn giá trị | Vai trò phù hợp | Không tự làm được |
|---|---|---|---|
| `var('name')` | Khai báo `vars:` hoặc `--vars` | Tham số biên dịch của dự án/model | Không tự đọc biến hệ điều hành cùng tên |
| `env_var('NAME')` | Môi trường của tiến trình dbt | Cấu hình được cấp từ runner, thông tin kết nối, secret theo cơ chế phù hợp | Không tự chọn một target chỉ vì tên biến có chữ `PROD` |
| `target` | Target đang hoạt động trong cấu hình kết nối | Nhận biết tên target, adapter, schema và thuộc tính kết nối được hỗ trợ | Không bảo đảm target tên `dev` có quyền hạn phát triển |
| `config()` hoặc cấu hình YAML | Cấu hình tài nguyên theo phạm vi | Materialization, schema tùy chỉnh, tags và hành vi tài nguyên | Không phải một kho tham số thay thế `var()` |

Ví dụ cùng một lần chạy có thể có:

- `var('market') == 'VN'`: phạm vi dữ liệu nghiệp vụ được yêu cầu.
- `env_var('DBT_OUT_SCHEMA') == 'dbt_ci_482_1'`: giá trị runner cấp để dựng kết nối.
- `target.name == 'ci'`: tên output đang được chọn.
- Cấu hình model `materialized == 'view'`: cách materialize model.

Bốn giá trị này không tự đồng bộ với nhau. `--vars "{target: prod}"` chỉ cung cấp một biến dự án tên `target`; nó không tương đương `--target prod`. Đặt `$env:MARKET = 'VN'` cũng không khiến `var('market')` có giá trị nếu dự án chưa viết cơ chế nối rõ ràng.

```mermaid
flowchart LR
    A[vars trong dự án] --> C[var]
    B[--vars của invocation] --> C
    D[Biến môi trường runner] --> E[env_var]
    F[Profile và --target] --> G[target đang chọn]
    C --> H[Jinja và cấu hình]
    E --> H
    G --> H
    H --> I[SQL và relation được giải quyết]
    I --> J[Thực thi trên nền tảng dữ liệu]
```

Tham số nghiệp vụ, credential và cấu hình vật lý có vòng đời khác nhau. Khoảng ngày chạy cần được ghi nhận cùng kết quả; mật khẩu cần có nơi cấp và thu hồi; quyền ghi schema phải được thực thi bởi nền tảng dữ liệu. Không dùng một biến chung như `environment=prod` để thay thế toàn bộ các trách nhiệm đó.

## 3. Biến được áp dụng khi nào?

Trong model SQL của dbt, biểu thức Jinja thường được giải quyết trước khi SQL tương ứng được gửi đến nền tảng dữ liệu. Chẳng hạn:

```sql
select *
from some_relation
where market = '{{ var("market") }}'
```

Nếu `market` là `VN`, SQL biên dịch sẽ chứa một literal tương ứng. Đây không phải cơ chế bind parameter của một truy vấn ứng dụng. Một giá trị được chèn sai cách có thể làm sai cú pháp hoặc thay đổi ý nghĩa SQL. Các ví dụ hoàn chỉnh phía sau sẽ kiểm tra đầu vào trước khi chèn.

Có ba mốc cần phân biệt:

1. **Đọc và phân tích dự án:** dbt phát hiện tài nguyên, cấu hình và quan hệ phụ thuộc.
2. **Biên dịch:** Jinja/macro tạo SQL cụ thể theo ngữ cảnh.
3. **Thực thi:** nền tảng dữ liệu thực hiện SQL để tạo relation hoặc kiểm tra dữ liệu.

`execute` trong Jinja phân biệt pha phân tích với pha thực thi/biên dịch tương ứng của dbt, nhưng không phải công tắc chứng minh lệnh đang tạo model. Trong `compile`, `execute` cũng có thể là `True`. Vì vậy, đặt `run_query()` sau một điều kiện `if execute` không làm biên dịch trở thành thao tác offline. Xem [execute variable](https://docs.getdbt.com/reference/dbt-jinja-functions/execute).

Trong bài này, kiểm tra đầu vào chỉ dựa trên giá trị đã được cấp, không truy vấn database để quyết định cấu hình. Điều đó giúp việc giải thích cùng một bộ tham số đơn giản hơn. Những macro có introspection cần được đánh giá thêm về thời điểm và tác động truy vấn.

## 4. Khai báo và đọc biến dự án

Dự án tối thiểu có cấu trúc:

```text
de_env_lab/
├── dbt_project.yml
├── config/
│   └── profiles.yml
├── macros/
│   └── validate_revenue_scope.sql
├── models/
│   └── windowed_revenue.sql
└── tests/
    └── assert_revenue_scope.sql
```

Tạo `dbt_project.yml`:

```yaml
name: de_env_lab
version: '1.0.0'
config-version: 2
profile: de_env_lab
require-dbt-version: '==1.10.13'

model-paths: ['models']
macro-paths: ['macros']
test-paths: ['tests']

vars:
  window_start: '2026-11-01'
  window_end: '2026-11-04'
  market: 'VN'
  include_refunds: true

models:
  de_env_lab:
    +materialized: view
```

Các ngày mặc định trên chỉ dành cho fixture của bài. Trong một pipeline vận hành, không giữ một mốc ngày lab làm mặc định âm thầm cho mọi lịch chạy. Có thể bỏ mặc định của khoảng ngày để buộc scheduler cung cấp, hoặc có cơ chế dựng khoảng ngày và xác minh rõ ràng theo hợp đồng lịch chạy.

Đọc biến trong model hoặc macro:

```jinja
{% set selected_market = var('market') %}
{% set include_refunds = var('include_refunds', true) %}
```

`var('market')` yêu cầu có giá trị. Tham số thứ hai của `var()` là giá trị dự phòng khi biến chưa được định nghĩa; nó không ghi đè một giá trị đã được cung cấp. Nếu không có khai báo và không có mặc định tại điểm đọc, dbt báo lỗi thiếu biến. Xem [var function](https://docs.getdbt.com/reference/dbt-jinja-functions/var).

Không đặt Jinja bên trong khối `vars:` rồi kỳ vọng nó được đánh giá như một biểu thức động:

```yaml
# Minh hoa can tranh trong nhanh bai hoc
vars:
  market: "{{ env_var('DBT_MARKET') }}"
```

Giá trị trong khối này được hiểu theo quy tắc khai báo biến, không phải một bước render Jinja tùy ý. Nếu runner cấp `DBT_MARKET`, hãy đọc `env_var()` ở vị trí được hỗ trợ hoặc chuyển giá trị thành `--vars` qua một giao diện có kiểm soát. Không xây chuỗi cấu hình nhiều tầng mà người đọc không biết tầng nào chịu trách nhiệm đánh giá.

## 5. Thứ tự ưu tiên của `var()`

Trong phạm vi nhánh Core v1 của bài, có thể đọc thứ tự từ cao xuống thấp như sau:

1. Giá trị của invocation truyền bằng `--vars`.
2. Khai báo theo phạm vi package trong dự án gốc.
3. Khai báo toàn cục trong dự án gốc.
4. Với node thuộc package phụ thuộc, giá trị mà package tự khai báo.
5. Giá trị mặc định ở lời gọi `var()`, nếu có.

Tham chiếu [Variable precedence](https://docs.getdbt.com/docs/build/project-variables#variable-precedence). Khi dùng phiên bản có `vars.yml`, cần đọc thêm các lớp áp dụng cho phiên bản đó; không tự chèn một tệp mới vào dự án cũ.

Ví dụ minh họa riêng cho phạm vi package:

```yaml
vars:
  timezone: 'UTC'
  a_reporting_package:
    timezone: 'Asia/Ho_Chi_Minh'
```

Một node thuộc package `a_reporting_package` có thể nhận giá trị được đặt riêng cho package đó. Đây không phải cú pháp tạo một biến có tên chuỗi `a_reporting_package.timezone`. Bài thực hành chính không cài package này; đoạn trên chỉ giải thích ý nghĩa phạm vi.

Với `market: 'VN'` trong dự án, biểu thức `var('market', 'TH')` vẫn trả về `VN`. Nếu invocation cấp `market: 'TH'`, giá trị được sử dụng là `TH`. Mặc định `TH` tại điểm đọc chỉ được dùng khi không tìm thấy biến ở các lớp khai báo trước đó.

Đối với một biến là mapping, nên xem mapping được cấp là một cấu trúc có hợp đồng: cần đủ khóa bắt buộc và kiểm tra các khóa sau khi đọc. Không dựa vào giả định rằng mọi mapping lồng nhau sẽ được ghép sâu theo đúng ý mình khi ghi đè. Ví dụ chính dùng các khóa phẳng để làm rõ giá trị cuối cùng của từng tham số.

## 6. Kiểu dữ liệu, giá trị thiếu và mặc định

| Giá trị YAML | Ý nghĩa mong muốn | Lỗi thường gặp |
|---|---|---|
| `include_refunds: true` | Boolean | Nhầm với chuỗi `'true'` |
| `include_refunds: false` | Boolean false | Dùng truthiness của chuỗi `'false'` khiến nhánh vẫn chạy |
| `window_start: '2026-11-01'` | Chuỗi ngày có định dạng đã quy ước | Để parser suy diễn kiểu ngày ngoài ý muốn |
| `batch_size: 100` | Số | Nhận chuỗi từ môi trường nhưng chưa chuyển kiểu |
| `allowed_markets: ['VN', 'TH']` | Danh sách | Cấp một chuỗi chứa dấu phẩy rồi tưởng là danh sách |
| `optional_label: null` | Có khai báo với giá trị null | Tưởng null sẽ tự kích hoạt mặc định `var()` |

“Không tồn tại” và “được đặt bằng null” là hai tình huống khác nhau. Một hợp đồng tốt quy định trường nào bắt buộc, trường nào nhận null và giá trị nào được dùng khi thiếu. Đừng đặt mặc định chỉ để làm mọi lần chạy đều vượt qua bước biên dịch.

Biến môi trường đi vào dưới dạng chuỗi. Với trường cấu hình cần số, có thể dùng `int` hoặc cơ chế chuyển số thích hợp; với boolean, có bộ lọc `as_bool`. Ví dụ:

```yaml
# Doan cau hinh tai nguyen minh hoa, khong bo sung vao fixture mac dinh
models:
  de_env_lab:
    export_area:
      +enabled: "{{ env_var('DBT_ENABLE_EXPORT', False) | as_bool }}"
```

Bộ lọc `as_bool` chuyển kết quả Jinja thành boolean hoặc báo lỗi khi không biểu diễn được. Khi cấp chuỗi từ runner, phải kiểm chứng định dạng được phiên bản đang dùng chấp nhận; không coi mọi chuỗi như `yes`, `0`, `FALSE` đều tương đương nhau. Xem [as_bool filter](https://docs.getdbt.com/reference/dbt-jinja-functions/as_bool).

Với đầu vào nghiệp vụ của model chính, bài yêu cầu boolean YAML thật thay vì tự đoán ý nghĩa của chuỗi. Với ngày, bài kiểm tra cả định dạng chuẩn và quan hệ đầu/cuối. Đây là lựa chọn hợp đồng của ví dụ nhằm giúp lỗi đầu vào xuất hiện trước khi SQL được materialize.

## 7. Chọn target và đọc thông tin kết nối

Với CLI của nhánh bài học, `dbt_project.yml` tham chiếu profile `de_env_lab`. Tệp `config/profiles.yml` có thể khai báo hai output cho lab:

```yaml
de_env_lab:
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
    ci:
      type: postgres
      host: "{{ env_var('DBT_LAB_HOST') }}"
      port: 5432
      dbname: "{{ env_var('DBT_LAB_DATABASE') }}"
      user: "{{ env_var('DBT_LAB_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: dbt_ci_482_1
      threads: 2
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_LAB_CA') }}"
```

Giả định database và hai schema đã được chuẩn bị cho lab; danh tính được cấp chỉ có quyền phù hợp trong vùng thực hành. CA, host, database, user và secret phải do môi trường thực hành cung cấp. Nếu chính sách kết nối khác ví dụ TLS này, dùng cấu hình được quản trị xác nhận. `config/` phải được loại khỏi Git và không chia sẻ credential thật trong mẫu.

Trong lab, hai output cùng dùng cơ chế credential của vùng thử nghiệm để giảm số yếu tố phải thay đổi. Một CI thật nên có danh tính và cơ chế cấp secret riêng; không lấy credential cá nhân từ laptop. Schema CI theo từng job cũng phải được sinh và quản lý vòng đời, thay vì mọi runner dùng cố định tên ví dụ `dbt_ci_482_1`.

Chọn `--target ci` khiến dbt dùng output `ci` và `target.name` là `ci`. Các thuộc tính phổ biến gồm `target.profile_name`, `target.name`, `target.schema`, `target.type` và `target.threads`; thuộc tính còn lại phụ thuộc adapter. Không mặc định rằng thuộc tính của Snowflake, BigQuery và PostgreSQL giống nhau. Xem [target variables](https://docs.getdbt.com/reference/dbt-jinja-functions/target).

`target.schema` là schema nền của target, không nhất thiết là schema cuối cùng của mọi model. Nếu model có custom schema, quy tắc mặc định của dbt ghép target schema với custom schema. Ví dụ `dbt_lan` và `finance` tạo `dbt_lan_finance`; dự án có thể thay đổi quy tắc bằng macro đặt tên. Xem [Custom schemas](https://docs.getdbt.com/docs/build/custom-schemas).

Cấu hình dev/CI của bài không có output production. Nhãn `dev` không phải một ranh giới bảo mật: nếu ai đó thay host/schema hoặc cấp quyền quá rộng, tên nhãn vẫn không bảo vệ dữ liệu. Database, hệ thống danh tính và chính sách runner phải giới hạn quyền thực tế.

## 8. Cấu hình tài nguyên theo môi trường và thứ tự ưu tiên

Một khác biệt vật lý có thể hợp lý là dùng view khi phát triển và table ở một lớp phục vụ đã được thiết kế. Đoạn minh họa sau **không thay thế mặc định view của lab**:

```yaml
models:
  de_env_lab:
    serving:
      +materialized: "{{ 'table' if target.name == 'prod' else 'view' }}"
```

Biểu thức dùng `target` ở vị trí cấu hình được hỗ trợ trong `dbt_project.yml`. Không áp dụng các giả định về ngữ cảnh Jinja của model SQL cho mọi vị trí cấu hình. Đặc biệt trong nhánh của bài, tránh dựng một quan hệ vòng giữa `vars:` và cấu hình dự án bằng cách cố đọc biến mới khai báo ở cùng tệp. Xem [dbt_project.yml context](https://docs.getdbt.com/reference/dbt-jinja-functions/dbt-project-yml-context).

Cấu hình model có thể đến từ nhiều lớp. Với cấu hình thay thế đơn giản như `materialized`, hãy lần theo phạm vi:

| Lớp minh họa | Giá trị được đặt | Nếu không có lớp cụ thể hơn |
|---|---|---|
| Toàn dự án | `table` | Model dùng table |
| Thư mục chứa model | `view` | Model trong thư mục dùng view |
| `config:` của model trong YAML thuộc tính | `table` | Model đó dùng table |
| `config()` trong tệp SQL model | `view` | Model đó dùng view |

Đây là cơ chế kế thừa cấu hình tài nguyên, khác với thứ tự ưu tiên của `var()`. Không có quy tắc chung rằng truyền `--vars` sẽ tự động ghi đè mọi `config()`; muốn biến ảnh hưởng cấu hình thì mã phải đọc biến và dùng nó vào cấu hình đó. Ngoài ra, một số cấu hình có hành vi kết hợp riêng, chẳng hạn tags có tính cộng dồn. Xem [Define configs](https://docs.getdbt.com/reference/define-configs).

Đổi materialization có thể thay đổi quyền cần có, thời gian cập nhật và hành vi đọc. Dù SQL nghiệp vụ giống nhau, CI chỉ dùng view chưa chứng minh đầy đủ hành vi tạo table hoặc incremental trong production. Ma trận kiểm chứng phải bao phủ những khác biệt vật lý có ảnh hưởng.

Tránh quy tắc kiểu “mọi target khác dev đều là production”. Một tên `qa`, `ci` hoặc lỗi gõ nhãn không nên âm thầm nhận cấu hình production. Nếu dự án cần danh sách target hợp lệ, kiểm tra danh sách đó và báo lỗi cho giá trị lạ. Trong model của lab phía sau, chỉ `dev` và `ci` được chấp nhận.

## 9. Nguồn đọc và đích ghi là hai quyết định riêng

Giả sử đích ghi đã chuyển từ schema cá nhân sang schema CI. Điều đó chưa làm một câu SQL viết cố định `raw_prod.orders` chuyển sang dữ liệu kiểm thử. Cùng một model có thể ghi vào vùng CI nhưng vẫn đọc dữ liệu production, tạo chi phí lớn hoặc kết quả không tái lập.

Một hợp đồng cấu hình theo môi trường nên xác định cả hai phía:

| Target giả định | Nguồn đọc dự kiến | Đích ghi dự kiến | Phạm vi quyền |
|---|---|---|---|
| dev | Fixture hoặc nguồn phát triển được phép | Schema cá nhân | Chỉ tài nguyên phát triển cần thiết |
| ci | Fixture/snapshot kiểm thử có phiên bản | Schema theo job | Tài nguyên CI, có thời hạn |
| prod | Nguồn chính thức theo hợp đồng dữ liệu | Schema phục vụ được quản lý | Danh tính dịch vụ theo thiết kế vận hành |

Đối với một nguồn ngoài fixture, có thể dựng YAML nguồn theo thông tin runner cấp:

```yaml
# Vi du mo rong; khong bat buoc trong project fixture cua bai
version: 2
sources:
  - name: operational
    schema: "{{ env_var('DBT_SOURCE_SCHEMA') }}"
    tables:
      - name: orders
```

Model đọc nguồn bằng:

```sql
select * from {{ source('operational', 'orders') }}
```

Tên logic `operational` được giữ ổn định trong mã; `schema` chỉ vị trí vật lý. Với PostgreSQL, ví dụ giả định nguồn ở database đang kết nối. Không tự áp dụng mô hình truy vấn chéo database của warehouse khác. Tham chiếu [Source schema property](https://docs.getdbt.com/reference/resource-properties/schema).

`DBT_SOURCE_SCHEMA` không có mặc định `raw_prod` trong ví dụ. Nếu thiếu mapping nguồn, nhận lỗi sớm rõ ràng tốt hơn một lần chạy CI âm thầm đọc production. Tuy nhiên, một biến môi trường vẫn có thể được cấp sai: cần đối chiếu mapping đã duyệt và giới hạn quyền đọc bằng nền tảng dữ liệu.

Nếu dùng mapping theo `target.name`, hãy liệt kê rõ từng target hợp lệ và xử lý tên không biết bằng lỗi. Không đặt nhánh `else` thành một schema production để “luôn có giá trị”. Các kiểm tra về nguồn còn cần snapshot hoặc mốc dữ liệu đầu vào nếu mục tiêu là tái lập, vì cùng tên bảng ở hai thời điểm có thể chứa dữ liệu khác nhau.

## 10. Dữ kiện của ví dụ doanh thu có tham số

Fixture có sáu giao dịch, mọi số tiền dùng cùng một **đơn vị tiền quy ước**. Không có bài toán tỷ giá trong ví dụ. `amount` đã mang dấu: bán hàng dương, hoàn tiền âm.

| transaction_id | event_date | market | event_kind | amount |
|---|---|---|---|---|
| 1 | 2026-11-01 | VN | sale | 100 |
| 2 | 2026-11-02 | VN | refund | -20 |
| 3 | 2026-11-03 | VN | sale | 50 |
| 4 | 2026-11-04 | VN | sale | 40 |
| 5 | 2026-11-02 | TH | sale | 200 |
| 6 | 2026-10-31 | VN | sale | 30 |

Hợp đồng tham số:

| Biến | Kiểu yêu cầu | Miền giá trị của lab | Ý nghĩa |
|---|---|---|---|
| `window_start` | Chuỗi ngày chuẩn `YYYY-MM-DD` | Ngày hợp lệ | Đầu khoảng, được bao gồm |
| `window_end` | Chuỗi ngày chuẩn `YYYY-MM-DD` | Lớn hơn đầu khoảng | Cuối khoảng, không được bao gồm |
| `market` | Chuỗi | `VN` hoặc `TH` | Thị trường cần tổng hợp |
| `include_refunds` | Boolean | `true` hoặc `false` | Có tính giao dịch hoàn tiền hay không |

Khoảng thời gian được viết `[window_start, window_end)`. Với `2026-11-01` đến `2026-11-04`, các ngày 1, 2 và 3 được xét; ngày 4 không nằm trong khoảng. Cách này giúp ghép các khoảng liền nhau mà không tính trùng biên.

Với dữ liệu có timestamp thay vì date, cần quy định thêm múi giờ, kiểu cột và cách chuyển mốc. Không dùng ngày lịch của máy chạy thay cho một hợp đồng thời gian. Fixture dùng date để tập trung vào tham số và giúp tính tay kết quả.

Biến `include_refunds` được đưa vào để quan sát thay đổi SQL và kết quả. Đặt `false` thay đổi định nghĩa số tiền được tổng hợp; nó không phải một tối ưu tài nguyên vô hại. Trong model nghiệp vụ thật, chính sách tính hoàn tiền phải được quản lý như một phần hợp đồng chỉ số và được ghi nhận khi có ngoại lệ.

## 11. Kiểm tra đầu vào trước khi ghép vào SQL

Tạo `macros/validate_revenue_scope.sql`:

```jinja
{% macro validate_revenue_scope(window_start, window_end, market, include_refunds) %}
    {% if target.name not in ['dev', 'ci'] %}
        {% do exceptions.raise_compiler_error('Lab chi cho phep target dev hoac ci') %}
    {% endif %}

    {% if window_start is not string or window_end is not string %}
        {% do exceptions.raise_compiler_error('Hai moc ngay phai la chuoi YYYY-MM-DD') %}
    {% endif %}

    {% set start_dt = modules.datetime.datetime.strptime(window_start, '%Y-%m-%d') %}
    {% set end_dt = modules.datetime.datetime.strptime(window_end, '%Y-%m-%d') %}

    {% if start_dt.strftime('%Y-%m-%d') != window_start
          or end_dt.strftime('%Y-%m-%d') != window_end %}
        {% do exceptions.raise_compiler_error('Moc ngay phai o dang chuan YYYY-MM-DD') %}
    {% endif %}

    {% if end_dt <= start_dt %}
        {% do exceptions.raise_compiler_error('window_end phai lon hon window_start') %}
    {% endif %}

    {% if (end_dt - start_dt).days > 31 %}
        {% do exceptions.raise_compiler_error('Lab gioi han khoang chay toi da 31 ngay') %}
    {% endif %}

    {% if market not in ['VN', 'TH'] %}
        {% do exceptions.raise_compiler_error('market chi nhan VN hoac TH') %}
    {% endif %}

    {% if include_refunds is not boolean %}
        {% do exceptions.raise_compiler_error('include_refunds phai la boolean YAML') %}
    {% endif %}
{% endmacro %}
```

`modules.datetime` là một phần của namespace module được hỗ trợ trong Jinja dbt. Nó giúp phân tích ngày lịch thật; kiểm tra độ dài chuỗi hoặc vị trí dấu gạch ngang chưa phát hiện được một ngày như `2026-02-30`. Xem [modules variable](https://docs.getdbt.com/reference/dbt-jinja-functions/modules).

Nếu ngày không phân tích được, lời gọi `strptime` tự gây lỗi trước khi tạo literal SQL. Nếu phân tích được nhưng cách viết không chuẩn, phép đối chiếu `strftime` báo lỗi theo hợp đồng. Giới hạn 31 ngày là chính sách của lab, không phải giới hạn mặc định của dbt.

Macro không cần gọi database và không dùng thời gian hiện tại. Các kiểm tra đầu vào thuần này được phép làm invocation thất bại ngay khi được đánh giá; không cần chờ tạo relation mới phát hiện tham số sai. `exceptions.raise_compiler_error` cho phép phát sinh lỗi có thông điệp do dự án quy định. Xem [exceptions namespace](https://docs.getdbt.com/reference/dbt-jinja-functions/exceptions).

Danh sách thị trường cho phép và việc chuẩn hóa ngày giúp các literal trong model sau có cấu trúc xác định. Đây vẫn không phải cơ chế SQL parameter binding. Nếu sau này cho phép văn bản tự do, tên cột, tên bảng hoặc biểu thức SQL từ bên ngoài, phải thiết kế cách trích dẫn/allowlist theo đúng loại giá trị; không chỉ tái sử dụng cách ghép chuỗi của lab.

## 12. Model đầy đủ và phép kiểm tra phạm vi kết quả

Tạo `models/windowed_revenue.sql`:

```jinja
{% set window_start = var('window_start') %}
{% set window_end = var('window_end') %}
{% set market = var('market') %}
{% set include_refunds = var('include_refunds', true) %}

{% do validate_revenue_scope(window_start, window_end, market, include_refunds) %}

with fixture(transaction_id, event_date, market, event_kind, amount) as (
    values
        (1, date '2026-11-01', 'VN', 'sale', 100),
        (2, date '2026-11-02', 'VN', 'refund', -20),
        (3, date '2026-11-03', 'VN', 'sale', 50),
        (4, date '2026-11-04', 'VN', 'sale', 40),
        (5, date '2026-11-02', 'TH', 'sale', 200),
        (6, date '2026-10-31', 'VN', 'sale', 30)
),
scoped as (
    select *
    from fixture
    where event_date >= cast('{{ window_start }}' as date)
      and event_date < cast('{{ window_end }}' as date)
      and market = '{{ market }}'
      {% if not include_refunds %}
      and event_kind <> 'refund'
      {% endif %}
)

select
    cast('{{ window_start }}' as date) as window_start,
    cast('{{ window_end }}' as date) as window_end,
    cast('{{ market }}' as text) as selected_market,
    {{ 'true' if include_refunds else 'false' }} as includes_refunds,
    count(*) as transaction_count,
    coalesce(sum(amount), 0) as net_amount
from scoped
```

Không có `config()` trong SQL, nên cấu hình view ở `dbt_project.yml` vẫn áp dụng. Model tạo một dòng tổng hợp ngay cả khi không có giao dịch nào trong phạm vi; trường hợp đó `transaction_count = 0` và `net_amount = 0`. Bốn cột đầu ghi rõ phạm vi đã được áp dụng, giúp người đọc không nhầm một kết quả bán phần với toàn bộ dữ liệu.

Việc có cột phạm vi không thay thế một bảng audit hoặc nhật ký job cho dự án thật. Nó chỉ là cách làm rõ hành vi của ví dụ. Cũng không dùng một cột tự gắn nhãn `dev` làm bằng chứng duy nhất rằng relation được tạo đúng database/schema.

Tạo `tests/assert_revenue_scope.sql`:

```jinja
{% set window_start = var('window_start') %}
{% set window_end = var('window_end') %}
{% set market = var('market') %}
{% set include_refunds = var('include_refunds', true) %}

{% do validate_revenue_scope(window_start, window_end, market, include_refunds) %}

with inspected as (
    select
        count(*) as observed_rows,
        coalesce(
            sum(
                case
                    when window_start = cast('{{ window_start }}' as date)
                     and window_end = cast('{{ window_end }}' as date)
                     and selected_market = '{{ market }}'
                     and includes_refunds = {{ 'true' if include_refunds else 'false' }}
                    then 1 else 0
                end
            ),
            0
        ) as matching_rows
    from {{ ref('windowed_revenue') }}
)

select *
from inspected
where observed_rows <> 1
   or matching_rows <> 1
```

Đây là singular data test trả về dòng vi phạm. Nó kiểm tra relation có đúng một dòng và dòng đó mang phạm vi của invocation hiện tại. Nó có thể phát hiện việc tạo model bằng bộ biến A nhưng sau đó kiểm tra relation với bộ biến B mà chưa dựng lại model.

Test này chưa chứng minh công thức số tiền đúng. Việc đối chiếu `transaction_count` và `net_amount` với các kết quả tính tay ở phần sau là một phép kiểm tra riêng. Đừng biến một test phạm vi đạt thành kết luận đầy đủ về chất lượng chỉ số.

Trong ví dụ này, dữ liệu nằm ngay trong CTE nên không cần seed, bảng nguồn hoặc package macro bên ngoài. Khi chuyển sang source thật, phải bổ sung kiểm tra hợp đồng nguồn, sự đầy đủ dữ liệu và độ mới theo mục tiêu của pipeline.

## 13. Truyền biến và chạy một trường hợp có kiểm soát

### 13.1. Chuẩn bị ngữ cảnh lệnh

Các lệnh sau dùng PowerShell. Mở tại gốc `de_env_lab`; giả định executable nằm trong `.venv` và profile thực sự ở `config/`. Các biến kết nối của phần 7 phải được cấp qua cơ chế được chấp thuận trong chính tiến trình này. Không in secret ra terminal để kiểm tra.

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$pathArgs = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_env_lab'
)
$runVars = "{window_start: '2026-11-01', window_end: '2026-11-04', market: 'VN', include_refunds: true}"
$casePath = 'target/case_vn_all_dev'
```

`--vars` nhận một chuỗi mapping YAML. Chuỗi phía trên giữ ngày trong dấu nháy đơn của YAML và boolean không có dấu nháy. Cách truyền một biến PowerShell làm một đối số giúp tránh xây lại cả lệnh thành chuỗi. Nếu dùng Bash, YAML của scheduler hoặc một lớp template khác, phải xử lý trích dẫn theo lớp đó; không sao chép nguyên quy tắc escape giữa các shell.

`--vars` có phạm vi của invocation và có thể được các node/package liên quan đọc, không chỉ model được chọn. Một selector nhỏ không làm các biến mang tính cục bộ cho selector đó.

`--target-path` ở các lệnh sau chỉ vị trí artifact cục bộ. Nó không chọn database hoặc schema dữ liệu. Đừng nhầm nó với `--target`, là lựa chọn cấu hình kết nối.

### 13.2. Phân tích và xác minh kết nối

```powershell
& $dbt parse @pathArgs --target dev --vars $runVars --target-path $casePath
if ($LASTEXITCODE -ne 0) { throw 'Parse hoac kiem tra tham so that bai' }

& $dbt debug @pathArgs --target dev
if ($LASTEXITCODE -ne 0) { throw 'Kiem tra ket noi that bai' }
```

Parse giúp phát hiện cấu hình và tham số không đáp ứng hợp đồng; nó chưa chứng minh quyền tạo view. `debug` thử kết nối nhưng không kiểm tra đúng công thức doanh thu. Nếu thất bại ở lớp nào, khoanh vùng lớp đó trước khi gọi lệnh xây dựng.

### 13.3. Biên dịch và đối chiếu SQL

```powershell
& $dbt compile @pathArgs --target dev --vars $runVars --select windowed_revenue --target-path $casePath
if ($LASTEXITCODE -ne 0) { throw 'Bien dich that bai' }
```

Mở SQL biên dịch trong thư mục artifact của trường hợp này. Các điều kiện mong đợi phải tương ứng:

```sql
where event_date >= cast('2026-11-01' as date)
  and event_date < cast('2026-11-04' as date)
  and market = 'VN'
```

Với `include_refunds: true`, không có điều kiện loại hoàn tiền ở nhánh đó. Với `false`, SQL có thêm điều kiện loại `refund`. Đồng thời đối chiếu cấu hình relation được giải quyết trong artifact: adapter, schema và materialization cần khớp kế hoạch.

`compile` không materialize model như `run`, nhưng có thể kết nối và chạy truy vấn phục vụ biên dịch. Nó không phải một sandbox SQL tùy ý. Xem [dbt compile](https://docs.getdbt.com/reference/commands/compile).

### 13.4. Xây dựng và kiểm tra đúng phạm vi

Sau khi xác nhận đúng tài nguyên phát triển:

```powershell
& $dbt build @pathArgs --target dev --vars $runVars --select windowed_revenue --target-path $casePath
if ($LASTEXITCODE -ne 0) { throw 'Build hoac data test that bai' }
```

Trong dự án tối thiểu chỉ có các tệp đã trình bày, kỳ vọng model và singular test liên quan được xử lý. Đọc danh sách tài nguyên và kết quả thật; một lần không chọn được node không phải một lần kiểm chứng đạt.

Dùng SQL client kết nối vào đúng database lab rồi kiểm tra:

```sql
select window_start, window_end, selected_market, includes_refunds,
       transaction_count, net_amount
from dbt_lan.windowed_revenue;
```

Không chạy lại một câu SQL theo tên schema ví dụ nếu bạn thực tế được cấp tên khác. Đường dẫn profile, output và schema phải được đối chiếu bằng cấu hình thật trước.

## 14. Ma trận kết quả và thay đổi một yếu tố mỗi lần

Kết quả tính từ sáu dòng fixture:

| Trường hợp | Target | Khoảng `[start, end)` | Market | Tính refund | Số giao dịch | Tổng amount |
|---|---|---|---|---|---|---|
| A | dev | 01/11 đến 04/11/2026 | VN | true | 3 | 130 |
| B | dev | 01/11 đến 04/11/2026 | VN | false | 2 | 150 |
| C | dev | 01/11 đến 04/11/2026 | TH | true | 1 | 200 |
| D | ci | 01/11 đến 04/11/2026 | VN | true | 3 | 130 |
| E | dev | 04/11 đến 05/11/2026 | VN | true | 1 | 40 |
| F | dev | 05/11 đến 06/11/2026 | VN | true | 0 | 0 |

Ở A, các giao dịch 1, 2 và 3 được chọn: `100 - 20 + 50 = 130`. Giao dịch 4 ở đúng mốc cuối nên bị loại; giao dịch 5 khác thị trường; giao dịch 6 trước mốc đầu.

Ở B, giao dịch hoàn tiền số 2 bị loại, nên `100 + 50 = 150`. Đây là kết quả của một chính sách lọc khác, không phải việc pipeline đã tạo thêm tiền. So sánh A và B phải ghi kèm giá trị `include_refunds`.

Để chạy B, thay riêng bộ biến và thư mục artifact của trường hợp:

```powershell
$runVars = "{window_start: '2026-11-01', window_end: '2026-11-04', market: 'VN', include_refunds: false}"
$casePath = 'target/case_vn_no_refunds_dev'
& $dbt build @pathArgs --target dev --vars $runVars --select windowed_revenue --target-path $casePath
if ($LASTEXITCODE -ne 0) { throw 'Truong hop B that bai' }
```

Cả A và B đang ghi cùng relation `dbt_lan.windowed_revenue`. Thư mục artifact riêng không tạo relation riêng. Bản kết quả hiện tại của relation phản ánh lần xây dựng mới nhất; muốn giữ đồng thời kết quả nhiều phạm vi phải có thiết kế lưu trữ phù hợp, chẳng hạn thêm khóa phạm vi vào bảng kết quả nghiệp vụ hoặc dùng đích thử nghiệm riêng.

Để đối chiếu D với A, khôi phục đúng bộ biến A rồi chọn `--target ci`. Với fixture cố định và cùng logic, số giao dịch và tổng phải giống nhau, trong khi relation đầu ra nằm ở schema CI đã cấu hình. Việc đổi target tự nó không làm thị trường chuyển từ VN sang TH.

Trước mỗi trường hợp, ghi rõ bộ biến cuối cùng. Sau mỗi trường hợp, lưu artifact và kiểm tra relation tương ứng. Không cộng tổng A, B, C, D như bốn lô độc lập: chúng là các lần quan sát có thể chồng lặp hoặc thay chính sách trên cùng fixture.

## 15. Tham số lịch chạy, CI và chạy bù dữ liệu

Trong một pipeline theo lô, scheduler thường biết khoảng dữ liệu mà job cần xử lý. Hợp đồng tốt truyền hai mốc rõ ràng, thay vì để model tự lấy “hôm nay” theo đồng hồ của nơi biên dịch. Khi retry, dùng lại chính khoảng dữ liệu của job ban đầu, không tự dịch cửa sổ sang ngày mới.

Với backfill, một lần chạy cần biết ít nhất:

- Khoảng dữ liệu và quy ước biên đầu/cuối.
- Nguồn hoặc snapshot đầu vào để xác định dữ liệu được đọc.
- Các tham số có ảnh hưởng đến logic và phạm vi nghiệp vụ.
- Đích ghi và cách tránh va chạm với lịch chạy thường lệ.
- Materialization và cơ chế cập nhật/xử lý lại dữ liệu.

Đổi `window_start`/`window_end` chưa tự bảo đảm backfill đúng. Nếu một model materialize thành table bằng cách thay toàn bộ nội dung, chạy một cửa sổ nhỏ có thể khiến relation chỉ còn cửa sổ đó. Nếu dùng incremental, cần thiết kế khóa, điều kiện đọc/cập nhật và xử lý dữ liệu đến muộn. Biến thời gian là đầu vào của thuật toán, không thay thế thuật toán cập nhật.

Trong CI, nên cố định fixture và tham số để các lần chạy có thể so sánh. Khi cần kiểm tra nhiều cấu hình, đặt thành ma trận có tên: target, nguồn, khoảng, thị trường, chính sách refund và cấu hình vật lý. Không gọi một lần kiểm tra là “tương đương production” nếu nguồn dữ liệu hoặc materialization quan trọng còn khác.

Các cấu hình có thể khác theo môi trường gồm credential, đích ghi, ngân sách tài nguyên và vùng nguồn được phép. Các quy tắc xác định chỉ số như tính hoàn tiền, xử lý trạng thái hủy hoặc quy đổi tiền không nên âm thầm đổi chỉ vì `target.name`. Nếu cần đổi theo yêu cầu nghiệp vụ, biểu diễn rõ bằng phiên bản/hợp đồng và bằng chứng kiểm chứng.

Lab chỉ cho phép target dev/ci trong macro. Đưa mô hình này vào production cần thiết kế cấu hình và quyền vận hành riêng, đồng thời xem xét lại giới hạn tham số theo mục tiêu thật. Không mở target production trong máy phát triển chỉ để làm một ví dụ ở đây chạy qua.

## 16. Tái lập cấu hình và đọc artifact đúng invocation

Hai lần chạy cùng commit vẫn có thể khác nhau vì biến, target, nguồn dữ liệu hoặc phiên bản runtime khác. Biên bản chạy cần ghi giá trị cuối cùng có ảnh hưởng đến kết quả, không chỉ ghi “đã dùng cấu hình dev”.

Mẫu biên bản có thể gồm:

```yaml
source_revision: '<commit-thuc-te>'
runtime_version: '<dbt-version-da-quan-sat>'
adapter_version: '<adapter-version-da-quan-sat>'
profile_name: 'de_env_lab'
target_name: 'dev'
resolved_output_schema: '<schema-da-doi-chieu>'
selected_model: 'windowed_revenue'
resolved_variables:
  window_start: '2026-11-01'
  window_end: '2026-11-04'
  market: 'VN'
  include_refunds: true
input_revision: 'inline-fixture-six-transactions-v1'
artifact_directory: 'target/case_vn_all_dev'
invocation_id: '<gia-tri-thuc-te-neu-co>'
exit_code: '<ket-qua-thuc-te>'
model_result: '<chua-chay-hoac-ket-qua-da-quan-sat>'
test_result: '<chua-chay-hoac-ket-qua-da-quan-sat>'
```

Các dòng về kết quả cố ý chưa được điền. Chỉ ghi thành công sau khi có bằng chứng thật. Với nguồn ngoài, `input_revision` phải được thay bằng cách định danh dữ liệu đầu vào phù hợp; tên bảng đơn thuần thường chưa đủ để tái lập.

`manifest.json`, SQL biên dịch và `run_results.json` cung cấp các mặt khác nhau của quá trình: cấu trúc/cấu hình dự án, SQL đã dựng và kết quả các node của invocation tương ứng. Không suy ra rằng manifest tự chứa đầy đủ mọi giá trị cấu hình bên ngoài hoặc rằng một tệp artifact duy nhất là lịch sử toàn bộ pipeline. Xem [dbt artifacts](https://docs.getdbt.com/reference/artifacts/dbt-artifacts).

Không lưu secret trong `--vars` để thuận tiện làm audit. Tham số dòng lệnh và giá trị render có thể xuất hiện trong log, danh sách tiến trình hoặc artifact. Credential nên được cấp ở lớp kết nối bằng cơ chế secret phù hợp; các giá trị có tiền tố `DBT_ENV_SECRET` có giới hạn sử dụng trong dbt và không được đưa vào SQL model. Không log toàn bộ đối tượng `target` hoặc môi trường tiến trình chỉ để xem một tên target. Xem [env_var secrets](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var#secrets).

Một số trường hợp đổi cấu hình liên quan đến parsing cache. Trong nhánh Core v1, partial parsing tái sử dụng phần phân tích không thay đổi; những thuộc tính cấu trúc phụ thuộc giá trị biến động theo invocation có thể gây kết quả khó hiểu. Tránh dùng thời gian hiện tại, `invocation_id` hoặc flags biến động để quyết định phụ thuộc và cấu hình tài nguyên. Khi chẩn đoán nghi ngờ cache, có thể phân tích đầy đủ có chủ đích:

```powershell
& $dbt parse @pathArgs --target dev --vars $runVars --no-partial-parse --target-path $casePath
if ($LASTEXITCODE -ne 0) { throw 'Phan tich day du that bai' }
```

Đây là lệnh dành cho nhánh v1 của bài, không phải quy tắc áp dụng mọi runtime mới. Không xóa tùy tiện artifact đang cần làm bằng chứng. Tài liệu về [Project parsing](https://docs.getdbt.com/reference/parsing) giải thích cơ chế và giới hạn của partial parsing.

Dù có cache hay không, artifact phải được kiểm tra theo invocation thực sự vừa chạy. Một SQL biên dịch cũ còn trên đĩa không chứng minh rằng lệnh mới đã chọn đúng model hoặc hoàn thành.

## 17. Những lỗi cấu hình thường gặp

| Biểu hiện | Cách hiểu cần kiểm tra | Hướng xử lý |
|---|---|---|
| `Required var ... not found` | Biến chưa được khai báo trong phạm vi áp dụng | Kiểm tra tên, phạm vi và chuỗi `--vars`; xác định có nên bắt buộc hay có mặc định |
| Đặt biến môi trường nhưng `var()` không thấy | Hai cơ chế không tự nối | Đọc bằng `env_var()` tại vị trí hỗ trợ hoặc cấp `--vars` có chủ đích |
| Chuỗi Jinja xuất hiện nguyên văn trong SQL | Có thể đã đặt Jinja trong giá trị `vars:` | Di chuyển cơ chế đọc động ra vị trí được render đúng |
| `false` nhưng vẫn vào nhánh điều kiện | Có thể đang dùng chuỗi có nội dung | Cấp boolean YAML thật hoặc chuyển kiểu được kiểm chứng |
| Lỗi phân tích ngày | Sai kiểu, ngày không tồn tại hoặc định dạng khác hợp đồng | Cấp chuỗi ngày chuẩn và đối chiếu biên đầu/cuối |
| Giá trị không đổi dù sửa mặc định `var()` | Một lớp khai báo ưu tiên cao hơn đã có giá trị | Kiểm tra CLI, phạm vi package và biến dự án |
| Target không đổi khi cấp biến tên `target` | Nhầm `--vars` với `--target` | Chọn đúng output bằng `--target` |
| Schema thực tế có thêm hậu tố | Custom schema được ghép với target schema | Kiểm tra cấu hình và macro tạo tên schema |
| CI ghi schema riêng nhưng vẫn đọc production | Chưa định tuyến nguồn riêng | Đối chiếu mapping source và quyền đọc của danh tính CI |
| Đổi artifact path nhưng kết quả SQL bị ghi đè | Artifact path không phải đích dữ liệu | Tách schema/relation hoặc thiết kế lưu kết quả theo phạm vi |
| Test phạm vi lỗi sau một lần chạy khác | Model và test có thể dùng hai bộ biến | Dùng cùng hợp đồng invocation hoặc dựng lại model đúng phạm vi |
| Model dùng table trái kỳ vọng từ project | Có cấu hình cụ thể hơn hoặc override của dự án gốc | Lần theo cấu hình thư mục, YAML thuộc tính và `config()` |
| Mỗi ngày retry cho kết quả khác | Khoảng chạy hoặc nguồn đầu vào phụ thuộc thời điểm hiện tại | Cố định khoảng dữ liệu, ghi nhận nguồn và quy tắc dữ liệu đến muộn |

Khi sửa, thay một lớp liên quan rồi chạy lại đúng bước thất bại. Đừng đổi đồng thời target, host, biến ngày và materialization nếu chưa có bằng chứng nối các yếu tố đó với lỗi. Mục tiêu chẩn đoán là giải thích được vì sao giá trị cuối cùng đã thay đổi.

Trong báo cáo lỗi, giữ lại lệnh đã loại thông tin nhạy cảm, phiên bản, target, tên model, bộ biến không nhạy cảm và phần lỗi có ích. Không gửi credential để người khác “thử hộ”. Nếu lỗi chỉ xuất hiện trên runner, so sánh cả ngữ cảnh tiến trình, đường dẫn profile và nguồn biến được cấp.

## 18. Bài tập thực hành và phân tích

### Bài A — Xác định giá trị cuối cùng

Giả sử dự án gốc khai báo:

```yaml
vars:
  market: 'VN'
  include_refunds: true
  window_start: '2026-11-01'
  window_end: '2026-11-04'
```

Model đọc `var('market', 'TH')` và `var('include_refunds', false)`.

1. Nếu không có `--vars`, hai giá trị cuối cùng là gì?
2. Nếu invocation cấp `{market: 'TH'}`, giá trị của `include_refunds` là gì?
3. Nếu invocation cấp `{include_refunds: false}`, model tính số giao dịch và tổng bao nhiêu ở VN với cửa sổ trên?
4. Nếu xóa khai báo `market` ở dự án và không cấp CLI, giá trị ở lời gọi có mặc định là gì?
5. Nếu thay lời gọi bằng `var('market')` mà vẫn không khai báo ở đâu, hành vi mong đợi là gì?

Chỉ xét các khai báo đã nêu; không giả định có package hoặc lớp cấu hình khác.

### Bài B — Kiểm tra biên thời gian và kiểu

Dùng sáu giao dịch của fixture, không thay dữ liệu nguồn:

1. Tính kết quả cho `[2026-11-02, 2026-11-04)`, VN, có tính hoàn tiền.
2. Tính kết quả cho `[2026-11-04, 2026-11-05)`, VN, có tính hoàn tiền.
3. Cùng cửa sổ ở câu 1 nhưng cấp `include_refunds: 'false'`, model nên tự xem như false hay báo lỗi theo hợp đồng của bài?
4. Cấp hai mốc bằng nhau hoặc `2026-02-30` có được xem là một tập rỗng hợp lệ để tiếp tục không?
5. Vì sao không nên dùng `<= window_end` nếu hợp đồng là khoảng nửa mở?

### Bài C — Đổi target có đổi nghiệp vụ không?

Giả định profile dev ghi `dbt_lan`, profile ci ghi `dbt_ci_482_1`. Cả hai đều dùng fixture inline và bộ biến A. Không có custom schema và không có cấu hình khác.

1. Kết quả số giao dịch/tổng có được kỳ vọng khác chỉ vì đổi target không?
2. Relation đầu ra có khác không?
3. Nếu CI cho kết quả 150 trong khi dev cho 130, những giá trị nào cần đối chiếu trước?
4. Nếu model thêm custom schema `finance` với quy tắc đặt tên mặc định, hai schema kết quả là gì?
5. Hai runner CI cùng dùng `dbt_ci_482_1` đã được cô lập đầu ra đầy đủ chưa?

### Bài D — Phân tích một thiết kế có rủi ro

Một nhóm đề xuất:

- Mọi target khác `dev` đều đọc nguồn `raw_prod`.
- Trong dev bỏ hoàn tiền để truy vấn đơn giản hơn; trong prod tính hoàn tiền.
- Password truyền bằng `--vars` để nhìn được trong lịch sử job.
- Artifact của mọi job ghi vào một thư mục dùng chung.
- Retry tự lấy ngày hiện tại để không phải lưu ngày chạy cũ.

Hãy phân tích từng quyết định ảnh hưởng đến quyền, tính đúng hoặc khả năng tái lập như thế nào. Đề xuất một thay đổi cụ thể cho mỗi quyết định; không chỉ trả lời “cần cấu hình tốt hơn”.

### Bài E — Một lần chạy có thể bàn giao

Nếu đã được cấp môi trường lab, thực hiện một trường hợp A rồi một trường hợp C với artifact riêng. Trước mỗi lần, ghi đúng bộ biến; sau mỗi lần, đối chiếu SQL biên dịch, schema đầu ra và số liệu.

Biên bản cần có mã nguồn, phiên bản, profile/target, bốn biến cuối cùng, fixture, selector, kết quả model/test, số liệu quan sát và giới hạn kết luận. Nếu chưa có quyền kết nối/thực thi, chỉ hoàn thành phần tính tay và kế hoạch kiểm chứng, đánh dấu rõ các bước chưa chạy.

Cuối cùng, giải thích một tình huống: sau khi dựng model bằng market TH, bạn gọi riêng `dbt test` với market VN trên cùng schema mà không dựng lại model. Test phạm vi trong bài sẽ giúp phát hiện điều gì?

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

1. Giá trị là `VN` và boolean `true`; khai báo dự án có ưu tiên trước mặc định tại lời gọi.
2. Market là `TH`, còn `include_refunds` giữ giá trị `true` từ dự án. CLI không cần khai báo lại mọi khóa phẳng chưa đổi.
3. VN không tính hoàn tiền trong cửa sổ đã nêu chọn giao dịch 1 và 3: có 2 giao dịch, tổng 150.
4. Với `var('market', 'TH')`, khi không có khai báo ở các lớp trước, mặc định là `TH`.
5. Với `var('market')` không có giá trị ở đâu, mong đợi lỗi thiếu biến, không tự chọn một thị trường.

Nếu thêm package-scoped vars hoặc một cơ chế khai báo mới theo phiên bản, phải giải quyết lại theo đầy đủ thứ tự ưu tiên; không mở rộng kết luận của đề tối thiểu sang các lớp không được nêu.

### Đối chiếu bài B

1. Chọn giao dịch 2 và 3: 2 giao dịch, tổng `-20 + 50 = 30`.
2. Chọn giao dịch 4: 1 giao dịch, tổng 40.
3. `'false'` có dấu nháy là chuỗi; macro của bài yêu cầu boolean nên báo lỗi. Cấp `false` không có dấu nháy trong YAML để biểu diễn boolean.
4. Hai mốc bằng nhau vi phạm điều kiện cuối lớn hơn đầu; ngày không tồn tại vi phạm kiểm tra ngày. Cả hai phải bị từ chối theo hợp đồng, không được âm thầm đổi thành một kết quả 0.
5. Dùng `<=` sẽ bao gồm ngày cuối, làm giao dịch ở biên bị chọn lại khi chạy cửa sổ kế tiếp bắt đầu đúng ngày đó. Khoảng nửa mở cần điều kiện `< window_end`.

Một khoảng hợp lệ nhưng không có dữ liệu, chẳng hạn `[2026-11-05, 2026-11-06)`, khác với khoảng không hợp lệ. Với fixture này, khoảng hợp lệ đó trả 0 giao dịch và tổng 0.

### Đối chiếu bài C

1. Không kỳ vọng khác: cùng fixture và cùng bốn tham số thì kết quả nghiệp vụ là 3 giao dịch, tổng 130.
2. Có khác về vị trí vật lý: view ở schema dev hoặc CI tương ứng.
3. Đối chiếu `include_refunds` trước vì 150 phù hợp với việc loại giao dịch hoàn tiền. Đồng thời kiểm tra cửa sổ, market, mã nguồn, fixture và relation thật đã đọc; một con số phù hợp giả thuyết chưa phải bằng chứng duy nhất về nguyên nhân.
4. Theo quy tắc mặc định, schema là `dbt_lan_finance` và `dbt_ci_482_1_finance`.
5. Chưa. Nếu cả hai ghi cùng tên model ở cùng schema, chúng có thể thay kết quả của nhau. Cần đích riêng theo job hoặc cơ chế điều phối đồng thời được thiết kế rõ ràng.

### Đối chiếu bài D

- Nhánh “khác dev là production” khiến tên target lạ có thể đọc nguồn chính thức. Thay bằng mapping tường minh, từ chối tên không hợp lệ và giới hạn quyền nguồn ở nền tảng dữ liệu.
- Đổi chính sách hoàn tiền theo target khiến dev kiểm tra một chỉ số khác production. Giữ quy tắc nghiệp vụ thống nhất; nếu chỉ cần giảm tải, dùng fixture hoặc phạm vi dữ liệu được ghi nhận rõ.
- Password trong `--vars` có thể lộ qua dòng lệnh, log hoặc SQL/artifact được render. Cấp credential qua secret store và profile phù hợp, không coi bí mật là tham số audit công khai.
- Artifact chung có thể làm mất hoặc trộn bằng chứng giữa các invocation. Lưu theo định danh job/invocation, cùng chính sách phân quyền và thời hạn giữ.
- Retry lấy ngày hiện tại có thể xử lý một khoảng khác job ban đầu. Truyền lại khoảng dữ liệu đã định danh và ghi nhận nguồn đầu vào cần thiết để giải thích kết quả.

### Đối chiếu bài E

Trường hợp A kỳ vọng 3 giao dịch, tổng 130; C kỳ vọng 1 giao dịch, tổng 200. Mỗi lần cần có đúng bộ biến và artifact riêng. Nếu cùng schema, relation của lần sau phản ánh thị trường TH; muốn xem lại giá trị của A phải có bằng chứng đã lưu hoặc thiết kế lưu kết quả riêng.

Khi gọi riêng test với VN sau khi model đang chứa phạm vi TH, test đếm được một dòng nhưng không có dòng nào khớp bộ tham số VN. Nó trả một dòng vi phạm. Đây là bằng chứng rằng model và phép kiểm tra hiện tại không cùng phạm vi, chưa phải bằng chứng rằng công thức tổng của thị trường TH sai.

Một biên bản chỉ có câu “test thành công” mà thiếu bộ biến, target và invocation vẫn chưa đủ để người khác tái lập. Ngược lại, một kế hoạch chưa chạy nhưng được ghi đúng trạng thái giúp người nhận biết chính xác phần nào còn phải xác minh.

## 20. Tiêu chí hoàn thành việc cấu hình theo môi trường

Một thiết kế có thể được bàn giao khi người đọc xác định được:

- Biến nào điều khiển phạm vi nghiệp vụ, biến nào phục vụ hạ tầng và giá trị nào là secret.
- Giá trị cuối cùng đến từ lớp nào, có kiểu và miền hợp lệ ra sao.
- Target nào được phép dùng, nguồn nào được đọc và relation nào được ghi.
- Những cấu hình vật lý nào khác giữa dev, CI và production, cùng phạm vi kiểm chứng tương ứng.
- Bộ tham số nào đã được áp dụng cho từng invocation và nơi lưu bằng chứng thật.
- Cách xử lý retry, backfill và nhiều job đồng thời mà không làm mất ý nghĩa phạm vi dữ liệu.

Đối với lab này, mức hoàn thành được giới hạn ở việc giải quyết đúng tham số, dựng SQL và đối chiếu model fixture trong vùng dev/CI được cấp. Chưa có bằng chứng về nguồn nghiệp vụ thật, chất lượng ingestion, tải đại diện hay vận hành production. Các ranh giới này cần được giữ rõ khi đưa cùng nguyên tắc cấu hình vào pipeline warehouse hoặc lakehouse của nhóm Data Engineering.