# Đánh giá model contract và giới hạn kiểm tra ở từng adapter

## 1. Model contract bảo vệ giao diện nào?

Một mart đang được nhiều nhóm đọc có thể đổi kiểu customer_id từ chuỗi sang số hoặc bỏ một cột sau khi người phát triển sửa SQL. Truy vấn mới có thể vẫn chạy thành công, nhưng consumer nhận một giao diện khác với giao diện đã thống nhất. Model contract giúp dbt kiểm tra hình dạng đầu ra thay vì để sự thay đổi đó chỉ được phát hiện ở dashboard.

Đánh giá contract cần trả lời cả “dbt kiểm tra được gì?” và “database thật sự chặn được điều gì?”. Một khai báo khóa chính ở warehouse này có thể chỉ là metadata, trong khi một database khác từ chối dữ liệu trùng. Cùng một tệp YAML vì vậy không tạo cùng mức bảo đảm trên mọi adapter.

Sau bài học, bạn có thể:

- Tách kiểm tra cấu trúc của contract, constraint của nền tảng và data test.
- Khai báo đầy đủ tên/kiểu cột cùng constraint được hỗ trợ cho một SQL model.
- Đánh giá theo runtime, adapter, engine, loại bảng và materialization cụ thể.
- Thử các trường hợp sai tên/kiểu, null, trùng khóa, mã lạ và dữ liệu rỗng.
- Lập kế hoạch thay đổi giao diện hoặc chuyển adapter mà không bỏ mất kiểm soát dữ liệu.

Lab dùng **dbt Core v1, mốc 1.10.13, `dbt-postgres` 1.9.1 và PostgreSQL 16**. Đây là phạm vi minh họa, không phải thông báo phiên bản mới nhất. Các adapter/nền tảng khác được so sánh về giới hạn cần đánh giá; bài không tuyên bố đã chạy lab trên các nền tảng đó.

Mọi dữ liệu đơn hàng là giả định tự chứa. Không có dataset ngoài được cung cấp. Các lệnh chưa được thực thi trong quá trình soạn; số liệu và lỗi mô tả là kỳ vọng cần đối chiếu khi thực hành trên vùng được cấp.

## 2. Ba lớp bảo đảm phải được phân biệt

| Lớp | Kiểm tra chính | Thời điểm và giới hạn |
|---|---|---|
| Model contract của dbt | Bộ tên và kiểu cột đầu ra có khớp khai báo không? | Được kiểm tra trong luồng xây model được hỗ trợ; không chứng minh công thức nghiệp vụ đúng |
| Constraint trên nền tảng | Dữ liệu ghi vào relation có vi phạm ràng buộc được thực thi không? | Phụ thuộc engine, loại bảng, adapter và DDL đã tạo |
| Data test | Các ràng buộc/query kiểm tra có tìm thấy vi phạm trên dữ liệu được chọn không? | Cần relation phù hợp và invocation test; thường phát hiện sau khi dữ liệu đã được tạo |

`contract.enforced: true` không có nghĩa mọi dòng YAML dưới constraints đều được nền tảng cưỡng chế. Nó bật cơ chế contract trong ngữ cảnh hỗ trợ. Constraint không được hỗ trợ hoặc chỉ có tính thông tin vẫn có giới hạn riêng.

Một cột amount có đúng kiểu numeric vẫn có thể tính bằng gross thay vì net. Một bảng đúng cấu trúc vẫn có thể trống hoặc thiếu một partition. Cần đặt contract bên cạnh các kiểm tra grain, miền, đối soát và độ mới phù hợp pipeline warehouse/lakehouse.

```mermaid
flowchart LR
    A[SQL model và khai báo cột] --> B[dbt kiểm tra cấu trúc đầu ra]
    B --> C[Adapter dựng thao tác tạo hoặc cập nhật relation]
    C --> D[Engine thực thi constraint có hiệu lực]
    D --> E[Data test và đối soát trên dữ liệu]
    E --> F[Quyết định công bố cho consumer]
```

Các bước có thể phát hiện lỗi ở những điểm khác nhau. Không giả định một lỗi data test sẽ rollback mọi relation đã dựng trước đó; cũng không coi một lỗi constraint ở engine là lỗi cú pháp YAML.

## 3. Phạm vi resource và materialization

Contract áp dụng cho SQL model ở các materialization được hỗ trợ. Phân biệt rõ bảng năng lực sau với việc một resource đơn thuần có YAML mô tả cột:

| Trường hợp | Cách đánh giá |
|---|---|
| SQL model dạng table | Có thể dùng contract và constraint theo adapter |
| SQL model dạng view | Có thể kiểm tra tên/kiểu; không kỳ vọng constraint dữ liệu của table được áp lên view |
| SQL model dạng incremental | Cần cấu hình schema change phù hợp và kiểm chứng cả đường tạo mới/lần cập nhật |
| Ephemeral | Không có relation riêng để áp cơ chế contract như table/view được hỗ trợ |
| Python model | Không mặc định có hỗ trợ contract như SQL model của bài |
| Source, seed, snapshot | Không bật model contract chỉ vì có danh sách columns |
| Custom materialization | Phải kiểm tra tác giả đã triển khai luồng contract chưa |

Tài liệu [Model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts) mô tả phạm vi hỗ trợ và các ngoại lệ. Một chức năng mới ở engine không tự được adapter hoặc materialization tùy chỉnh sử dụng.

Với incremental ở nhánh của bài, contract yêu cầu on_schema_change thuộc cách được hỗ trợ, như fail hoặc append_new_columns. Điều này liên quan trạng thái bảng cũ; không chỉ truy vấn SQL mới. Phần migration phía sau giải thích vì sao thêm cột ở YAML chưa chứng minh bảng đang có đã đổi đúng.

Không lấy thành công trên view để kết luận null sẽ bị chặn khi chuyển sang table; ngược lại, không áp kỳ vọng về constraint table lên view. Tên model và tầng staging/mart không quyết định năng lực; cấu hình vật lý cuối cùng mới là dữ kiện cần xem.

## 4. Khai báo mọi cột và dùng kiểu của nền tảng

Một ví dụ PostgreSQL:

```yaml
version: 2
models:
  - name: contract_orders
    config:
      materialized: table
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: text
      - name: customer_id
        data_type: text
      - name: amount
        data_type: numeric(12, 2)
      - name: status
        data_type: text
```

Mọi cột trả ra phải có tên/kiểu khớp contract. Nếu query bỏ status, thêm debug_flag hoặc trả amount dưới dạng text, đó là những ca cần bị phát hiện theo hợp đồng này. Description hỗ trợ người đọc nhưng không tự biến thành điều kiện kiểm tra dữ liệu.

Bài dùng tên kiểu PostgreSQL cụ thể để giảm yếu tố ngoài mục tiêu lab. dbt có cơ chế alias kiểu và có thể tắt bằng alias_types, nhưng việc chấp nhận một alias không làm cấu trúc kiểu giống nhau trên mọi engine. Tham chiếu [Contract configuration](https://docs.getdbt.com/reference/resource-configs/contract).

Ví dụ text, string, varchar có cách ánh xạ khác theo adapter. Timestamp có/không timezone, boolean so với integer và numeric so với floating point không được lựa chọn chỉ vì một query có thể ép kiểu qua lại. Hợp đồng cần giữ ý nghĩa mà consumer dựa vào.

Cast tường minh trong SQL giúp giảm phụ thuộc suy luận kiểu của engine. Với hằng NULL, một nhánh CASE hoặc UNION, kiểu suy luận có thể khác dự đoán; hãy cast theo hợp đồng rồi kiểm tra kết quả thực tế. Cast không tự sửa dữ liệu: chuỗi không thể chuyển thành số có thể làm query lỗi hoặc bị biến thành NULL trong cơ chế chuyển kiểu an toàn khác.

## 5. Cùng kiểu tổng quát chưa đủ bảo vệ mọi chi tiết

Cơ chế đối chiếu kiểu không nên được xem là kiểm tra tuyệt đối mọi độ dài, precision, scale hoặc cấu trúc nội bộ. Cần xác nhận mức chi tiết adapter/runtime thật sự so sánh, và kiểm tra DDL cùng dữ liệu sau khi ghi.

Ví dụ trên PostgreSQL:

```sql
select cast(100.125 as numeric(12, 2)) as stored_scale_example;
```

Kết quả được làm tròn theo kiểu numeric đích; nếu nghiệp vụ cần giữ ba chữ số lẻ, một cột hai chữ số lẻ là quyết định không đúng yêu cầu dù vẫn là numeric. Không chỉ thêm `data_type: numeric` rồi giả định tiền sẽ được giữ chính xác theo mọi nguồn.

Các tình huống cần kiểm tra thêm:

- Giá trị vượt phạm vi số được chọn hoặc ký tự dài hơn vùng lưu trữ.
- Timezone bị mất khi chuyển timestamp, dù chuỗi hiển thị vẫn có cùng ngày.
- JSON/VARIANT/STRUCT có cấu trúc bên trong thay đổi trong khi cột ngoài vẫn thuộc cùng loại.
- Leading zero của mã định danh mất khi đổi chuỗi sang số.
- Một phép cast hợp lệ nhưng làm tròn hoặc gộp các giá trị có ý nghĩa khác.

Dùng query đối soát và test giá trị biên theo yêu cầu thật. Bảo đảm kiểu không bao phủ toàn bộ bảo đảm ý nghĩa. Ghi rõ đơn vị amount và precision/scale cần giữ trước khi quyết định kiểu vật lý.

## 6. Đánh giá constraint theo ba trạng thái hỗ trợ

Với mỗi loại ràng buộc, phải xác định:

| Trạng thái | Bằng chứng cần tìm | Hệ quả |
|---|---|---|
| Khai báo được và được thực thi | DDL tạo được, dữ liệu vi phạm bị chặn ở đường ghi tương ứng | Có một cơ chế ngăn vi phạm ở phạm vi đã xác minh |
| Khai báo được nhưng không được thực thi | Metadata có constraint, dữ liệu vi phạm vẫn có thể vào | Cần data test/đối soát để xác nhận dữ liệu tuân thủ |
| Không được hỗ trợ qua cơ chế đang dùng | Adapter không sinh được hoặc nền tảng không chấp nhận DDL | Không có bảo đảm chỉ nhờ khai báo YAML |

Các lựa chọn `warn_unenforced` và `warn_unsupported` điều khiển cảnh báo về các giới hạn này. Tắt cảnh báo không bật enforcement và không làm một constraint bị bỏ qua xuất hiện trong database. Xem [Constraints reference](https://docs.getdbt.com/reference/resource-properties/constraints).

Một foreign key được thực thi còn có điều kiện về bảng cha, khóa tham chiếu, kiểu và thứ tự triển khai. Một check constraint phụ thuộc biểu thức và quy tắc NULL của engine. Ví dụ PostgreSQL, CHECK đơn thuần không thay NOT NULL nếu bạn muốn loại giá trị NULL; cần thiết kế cả hai. Xem [PostgreSQL 16 constraints](https://www.postgresql.org/docs/16/ddl-constraints.html).

Không coi `unique_key` của incremental là PRIMARY KEY hoặc constraint unique vật lý. Nó cung cấp thông tin cho chiến lược cập nhật, không tự bảo đảm mọi dữ liệu đầu vào/đầu ra không trùng. Tương tự, generic test tên unique không tự thêm unique constraint.

Một đánh giá có thể kiểm tra lại phải ghi riêng “đã khai báo”, “adapter đã sinh DDL”, “engine đã tạo” và “đã thử dữ liệu vi phạm”. Một dấu tick chung “contract enabled” che mất các bước chưa được chứng minh.

## 7. So sánh adapter và nền tảng theo điều kiện cụ thể

Bảng sau là điểm bắt đầu để đánh giá các nền tảng thường gặp, không phải giấy chứng nhận rằng cùng bộ YAML đã được chạy ở mọi nơi. Một platform có tính năng mới trong năm hiện tại có thể vẫn đi sau hoặc đi trước phần tích hợp của adapter đã cài.

| Ngữ cảnh | Khả năng và giới hạn cần phân biệt | Hệ quả khi đánh giá |
|---|---|---|
| dbt-postgres, bảng PostgreSQL | Engine thực thi NOT NULL, UNIQUE, PRIMARY KEY, FOREIGN KEY và CHECK nếu DDL hợp lệ | Có thể thử ca vi phạm trực tiếp; vẫn phải xác nhận constraint thực tế và quyền |
| dbt-snowflake, standard table | PK/UNIQUE/FK ở standard table không tự ngăn vi phạm; NOT NULL có enforcement | Giữ test khóa/quan hệ, không suy ra dữ liệu duy nhất từ catalog |
| Snowflake hybrid table | Engine có hành vi enforcement khóa khác standard table | Không dùng kết quả của hybrid để chứng minh standard, hoặc mặc định materialization đang dùng tạo hybrid |
| dbt-bigquery, bảng BigQuery | PK/FK có tính thông tin, không được engine cưỡng chế; khả năng NOT NULL khác với bảo đảm khóa | Cần test và bảo đảm dữ liệu thật tuân thủ khai báo khóa |
| dbt-redshift | Theo bảng hỗ trợ dbt, NOT NULL được thực thi; các khai báo khóa phổ biến có giới hạn enforcement | Không coi metadata khóa là phép kiểm tra duy nhất dữ liệu |
| dbt-databricks, Delta | Delta có NOT NULL/CHECK được thực thi; các ràng buộc khóa có thể là thông tin, tùy runtime/catalog | Kiểm tra cách adapter tạo bảng và thêm constraint, thời điểm kiểm tra và giao dịch |
| dbt-spark, provider được chọn | Khả năng phụ thuộc provider, catalog, adapter và đường tạo/ghi bảng | Không suy ra mọi bảng Spark có bảo đảm của Delta hoặc một adapter khác |

Đối chiếu khả năng phía dbt ở [Bảng hỗ trợ constraint theo adapter](https://raw.githubusercontent.com/dbt-labs/docs.getdbt.com/current/website/snippets/_constraints-table.md). Bảng tổng hợp này không thay tài liệu của đúng phiên bản đang triển khai.

Với PostgreSQL, adapter công bố các constraint trên là enforced; lab sẽ thử NOT NULL trên table. Việc quan sát engine có khả năng không tự chứng minh DDL của model đã chứa ràng buộc đó. Xem [Postgres adapter constraint support](https://raw.githubusercontent.com/dbt-labs/dbt-adapters/main/dbt-postgres/src/dbt/adapters/postgres/impl.py).

Với Snowflake, tài liệu nền tảng phân biệt standard và hybrid rõ ràng. Tài liệu hiện tại cũng mô tả CHECK được hỗ trợ; không dùng một bảng khả năng dbt hoặc adapter cũ để mặc định tính năng engine mới đã đi vào DDL model. Đánh giá phải đối chiếu cả hai phía và thử đường ghi đang dùng. Xem [Snowflake constraints](https://docs.snowflake.com/en/sql-reference/constraints-overview).

Với BigQuery, khai báo PK/FK có thể được optimizer sử dụng nhưng không được cưỡng chế. Người quản lý dữ liệu phải bảo đảm các giả định khai báo đúng; không bỏ test chỉ vì query chạy nhanh hơn sau khi thêm metadata khóa. Xem [BigQuery primary and foreign keys](https://docs.cloud.google.com/bigquery/docs/primary-foreign-keys).

Với Databricks, tài liệu engine mô tả constraint trên Delta, điều kiện runtime/catalog cho các tính năng và hạn chế của CTAS. Khả năng engine có ràng buộc không đồng nghĩa adapter áp nó trước khi ghi mọi dòng; một luồng tạo bảng rồi ALTER có trạng thái lỗi cần được kiểm tra riêng. Xem [Databricks constraints](https://docs.databricks.com/aws/en/tables/constraints).

Khi các tài liệu dường như mâu thuẫn, trước hết kiểm tra chúng đang nói về engine, adapter, loại bảng hay thời điểm áp ràng buộc. Ghi nhận phần chưa được xác minh thay vì chọn tài liệu thuận tiện nhất rồi hứa enforcement cho consumer.

## 8. Quy trình đánh giá một tổ hợp triển khai

Một “adapter hỗ trợ contract” chưa đủ cụ thể. Cần một tổ hợp nhận diện được:

```text
Runtime dbt + phiên bản adapter và phụ thuộc
+ engine/runtime nền tảng + catalog/provider/loại bảng
+ materialization và chiến lược cập nhật
+ cấu hình contract/constraint cuối cùng + đường ghi thực tế
```

Quy trình thực hành:

1. Ghi yêu cầu consumer: tên/kiểu, grain, khóa, đơn vị, null và miền dữ liệu.
2. Đối chiếu phạm vi contract/materialization của đúng phiên bản.
3. Đọc khả năng constraint của adapter và nền tảng, gồm loại bảng và điều kiện catalog.
4. Dựng một bản tốt trong schema mới; xem metadata và DDL thực tế.
5. Thử từng ca sai cấu trúc để xem lớp dbt chặn điều gì.
6. Thử từng ca sai dữ liệu để xem engine chặn, test phát hiện hay chưa được bao phủ.
7. Xem trạng thái relation sau lỗi; xác minh cách phục hồi, không mặc định mọi thao tác nguyên tử.
8. Lưu bằng chứng và viết kết luận theo đúng phạm vi đã thử.

Ca vi phạm có chủ đích phải ở vùng lab. Không chèn dữ liệu sai vào bảng phục vụ đang có người đọc để kiểm chứng. Với bảng có nhiều đường ghi, đánh giá thêm những đường không đi qua dbt; contract trong project không tự giám sát mọi client khác.

Thử dữ liệu tốt chỉ chứng minh một trường hợp được chấp nhận. Muốn tuyên bố một ràng buộc được cưỡng chế, cần một ca sai thực sự bị chặn đúng nguyên nhân, với constraint/DDL đã xác nhận. Một lỗi permission denied không phải bằng chứng NOT NULL đã hoạt động.

## 9. Dữ kiện và các ca thử của lab

Giao diện yêu cầu cho đơn hàng:

| Cột | Kiểu PostgreSQL | Yêu cầu dữ liệu |
|---|---|---|
| order_id | text | Bắt buộc, một dòng cho mỗi đơn |
| customer_id | text | Tham chiếu khách hàng được định nghĩa |
| amount | numeric(12, 2) | Cùng một đơn vị tiền quy ước, không âm trong lab |
| status | text | paid hoặc pending trong lab |

Nguồn khách hàng gồm C01 và C02, mỗi khóa một dòng. Bản good có hai đơn:

| fixture_row | order_id | customer_id | amount | status |
|---|---|---|---|---|
| 1 | O101 | C01 | 100.00 | paid |
| 2 | O102 | C02 | 80.00 | paid |

Tổng good là 180.00. Không có yêu cầu tỷ giá hoặc ghi nhận doanh thu phức tạp trong đề; đây là dữ liệu để thử lớp kiểm soát.

Mỗi variant chỉ đổi yếu tố đã nêu:

| Variant | Thay đổi so với good | Điều cần kiểm chứng |
|---|---|---|
| good | Không đổi | Đường thành công ban đầu |
| wrong_type | amount được trả như text | Kiểm tra kiểu cột của contract |
| missing_column | Không trả status | Kiểm tra thiếu cột |
| extra_column | Thêm debug_flag kiểu integer | Kiểm tra thêm cột ngoài khai báo |
| null_key | order_id dòng 1 là NULL có kiểu text | Constraint NOT NULL trên bảng |
| duplicate | Thêm O101/C01/50.00/paid | Shape vẫn đúng, cần test unique |
| orphan | customer_id dòng 2 là C99 | Shape vẫn đúng, cần test quan hệ |
| bad_status | status dòng 2 là unknown | Shape vẫn đúng, cần test miền |
| negative | amount dòng 2 là -80.00 | Shape vẫn đúng, cần test giá trị |
| empty | Không trả dòng nào, vẫn giữ các cột | Contract không tự bảo đảm có dữ liệu |

Các ca độc lập. Không cộng good và duplicate thành hai lô, cũng không suy ra từ orphan rằng C99 phải được tự đổi thành C02. Giá trị sửa production cần bằng chứng riêng.

Trong lab, chỉ thêm constraint NOT NULL cho order_id và amount. Không tạo unique/FK/CHECK constraint cho các quy tắc còn lại, để quan sát rõ sự khác nhau giữa cấu trúc đúng, engine chặn null và test phát hiện lỗi dữ liệu.

## 10. Project, profile và tên relation theo từng ca

Cấu trúc cần tạo:

```text
de_contract_lab/
├── dbt_project.yml
├── config/profiles.yml
├── models/
│   ├── contract_customers.sql
│   ├── contract_orders.sql
│   └── contracts.yml
└── tests/
    └── assert_contract_orders_non_negative.sql
```

Tạo `dbt_project.yml`:

```yaml
name: de_contract_lab
version: '1.0.0'
config-version: 2
profile: de_contract_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
test-paths: ['tests']
vars:
  contract_case: 'good'
models:
  de_contract_lab:
    +materialized: table
```

Profile thực tế được cấp cho PostgreSQL 16 trong schema riêng `dbt_contract_lab`. Template:

```yaml
de_contract_lab:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_LAB_HOST') }}"
      port: 5432
      dbname: "{{ env_var('DBT_LAB_DATABASE') }}"
      user: "{{ env_var('DBT_LAB_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: dbt_contract_lab
      threads: 2
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_LAB_CA') }}"
```

Endpoint, database, credential và CA phải phù hợp môi trường được cấp. Schema đã được chuẩn bị cho tài khoản lab tạo/đọc các bảng của chính nó. Nếu chính sách kết nối khác, dùng cấu hình được quản trị xác nhận. Loại `config/`, secret, `.venv/`, `target/` và `logs/` khỏi Git.

Để giữ các ca độc lập, model dùng alias `orders_<variant>`. Ví dụ good tạo orders_good, duplicate tạo orders_duplicate trong cùng schema lab. Artifact path riêng cũng được dùng, nhưng artifact path không tự tách dữ liệu database; alias mới là phần tách relation của các ca này.

Chỉ dùng quy tắc alias động như một thiết kế kiểm thử có allowlist. Giao diện production cần tên ổn định hoặc versioning được quản lý; không đổi tên bảng serving theo một biến tự do rồi coi consumer vẫn dùng đúng bản.

## 11. SQL model, contract và data test của lab

Tạo `models/contract_customers.sql`:

```sql
select cast(customer_id as text) as customer_id
from (values ('C01'), ('C02')) as fixture(customer_id)
```

Tạo `models/contract_orders.sql`:

```jinja
{% set case = var('contract_case', 'good') %}
{% set allowed = ['good', 'wrong_type', 'missing_column', 'extra_column',
                  'null_key', 'duplicate', 'orphan', 'bad_status',
                  'negative', 'empty'] %}
{% if case not in allowed %}
    {% do exceptions.raise_compiler_error('contract_case khong hop le cho lab') %}
{% endif %}
{{ config(alias='orders_' ~ case) }}

with fixture(fixture_row, order_id, customer_id, amount, status) as (
    values
        (1, 'O101', 'C01', 100.00, 'paid'),
        (2, 'O102', 'C02', 80.00, 'paid'),
        (3, 'O101', 'C01', 50.00, 'paid')
), prepared as (
    select
        cast(case when '{{ case }}' = 'null_key' and fixture_row = 1
                  then null else order_id end as text) as order_id,
        cast(case when '{{ case }}' = 'orphan' and fixture_row = 2
                  then 'C99' else customer_id end as text) as customer_id,
        cast(case when '{{ case }}' = 'negative' and fixture_row = 2
                  then -80.00 else amount end as numeric(12, 2)) as amount,
        cast(case when '{{ case }}' = 'bad_status' and fixture_row = 2
                  then 'unknown' else status end as text) as status
    from fixture
    where '{{ case }}' <> 'empty'
      and (fixture_row <= 2 or '{{ case }}' = 'duplicate')
)
select
    order_id,
    customer_id,
    {% if case == 'wrong_type' %}
        cast(amount as text) as amount
    {% else %}
        amount
    {% endif %}
    {% if case != 'missing_column' %}
        , status
    {% endif %}
    {% if case == 'extra_column' %}
        , cast(1 as integer) as debug_flag
    {% endif %}
from prepared
```

Biến Jinja case và từ khóa CASE trong SQL được dùng ở hai ngữ cảnh khác nhau: Jinja quyết định SQL được sinh, SQL tính giá trị trên dữ liệu fixture. Allowlist giữ alias/literal trong phạm vi các ca đã cho.

Tạo `models/contracts.yml`:

```yaml
version: 2
models:
  - name: contract_customers
    columns:
      - name: customer_id
        data_tests: [not_null, unique]

  - name: contract_orders
    description: Mot dong moi don, cung don vi tien quy uoc trong lab.
    config:
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: text
        constraints:
          - type: not_null
        data_tests: [not_null, unique]
      - name: customer_id
        data_type: text
        data_tests:
          - not_null
          - relationships:
              arguments:
                to: ref('contract_customers')
                field: customer_id
      - name: amount
        data_type: numeric(12, 2)
        constraints:
          - type: not_null
        data_tests: [not_null]
      - name: status
        data_type: text
        data_tests:
          - not_null
          - accepted_values:
              arguments:
                values: ['paid', 'pending']
```

Các test trùng mục tiêu NOT NULL với constraint vẫn có vai trò quan sát qua command test, nhưng không thay hiệu lực chặn của engine khi ghi. Cú pháp arguments trong ví dụ phù hợp mốc dbt đã chọn; kiểm tra lại nếu dùng bản cũ.

Tạo `tests/assert_contract_orders_non_negative.sql`:

```sql
select order_id, amount
from {{ ref('contract_orders') }}
where amount < 0
```

Đây là singular data test trả dòng âm. NULL được kiểm tra riêng; query này không tự bắt null. Bộ kiểm soát cũng chưa yêu cầu orders có ít nhất một dòng, để quan sát giới hạn của ca empty.

## 12. Dựng ca good và xác minh bảng đã tạo

Mở PowerShell ở gốc project, trong phiên đã được cấp biến kết nối:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_contract_lab',
    '--target', 'dev'
)
$goodVars = "{contract_case: 'good'}"
```

Xác nhận đúng runtime/adapter và database/schema lab; executable `.venv` là giả định đường dẫn của bài. Không chạy ca vi phạm vào các bảng đang được consumer dùng.

```powershell
& $dbt --version
& $dbt debug @common
if ($LASTEXITCODE -ne 0) { throw 'Ket noi lab chua dat' }

& $dbt parse @common --vars $goodVars --target-path target/good_parse
if ($LASTEXITCODE -ne 0) { throw 'Cau hinh lab chua duoc phan tich thanh cong' }

& $dbt run @common --vars $goodVars --select 'contract_customers contract_orders' --target-path target/good_run --log-path logs/good_run
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc ca good' }

& $dbt test @common --vars $goodVars --select 'contract_customers contract_orders' --target-path target/good_test --log-path logs/good_test
if ($LASTEXITCODE -ne 0) { throw 'Data test ca good chua dat' }
```

Với đúng các tệp tối thiểu trong bài, kỳ vọng có hai model dựng thành công và mười data test liên quan đạt. Phải đọc danh sách tài nguyên thực sự chạy; một invocation không chọn đúng node chưa chứng minh ca đã được kiểm tra.

Bảng orders_good cần có bốn cột đã khai báo, hai dòng và tổng 180.00. Trong SQL client đã kết nối cùng database:

```sql
select order_id, customer_id, amount, status
from dbt_contract_lab.orders_good
order by order_id;

select count(*) as row_count, coalesce(sum(amount), 0) as total_amount
from dbt_contract_lab.orders_good;
```

Kiểm tra metadata PostgreSQL:

```sql
select column_name, data_type, is_nullable,
       numeric_precision, numeric_scale
from information_schema.columns
where table_schema = 'dbt_contract_lab'
  and table_name = 'orders_good'
order by ordinal_position;
```

Kỳ vọng order_id và amount không nullable theo constraint đã tạo; customer_id/status chưa được gắn constraint NOT NULL trong lab dù có test not_null. Một lần test pass trên hai dòng không tự biến is_nullable thành NO.

Kiểm tra ràng buộc check của PostgreSQL, gồm cách engine biểu diễn NOT NULL ở phiên bản đang dùng, bằng metadata phù hợp. Ví dụ dưới lấy các check constraint hiển thị qua information_schema:

```sql
select tc.constraint_name, cc.check_clause
from information_schema.table_constraints tc
join information_schema.check_constraints cc
  on tc.constraint_catalog = cc.constraint_catalog
 and tc.constraint_schema = cc.constraint_schema
 and tc.constraint_name = cc.constraint_name
where tc.table_schema = 'dbt_contract_lab'
  and tc.table_name = 'orders_good'
  and tc.constraint_type = 'CHECK';
```

Không chỉ dựa vào số constraint trả về vì metadata có thể gồm biểu diễn hệ thống. Đối chiếu is_nullable, DDL/log và ca ghi NULL phía sau để chứng minh mục tiêu cụ thể. Nếu thiếu quyền xem metadata, ghi rõ giới hạn quan sát; không điền “constraint không tồn tại” chỉ từ một query catalog không thấy gì.

## 13. Sai cấu trúc và NULL bị chặn ở hai lớp khác nhau

### 13.1. Các ca wrong_type, missing_column và extra_column

Bắt đầu bằng wrong_type:

```powershell
$caseVars = "{contract_case: 'wrong_type'}"
& $dbt run @common --vars $caseVars --select contract_orders --target-path target/wrong_type_run --log-path logs/wrong_type_run
$caseExitCode = $LASTEXITCODE
if ($caseExitCode -eq 0) { throw 'Ca sai kieu khong bi chan nhu ky vong; can dieu tra' }
```

Kỳ vọng contract báo amount trong query có kiểu text khác numeric khai báo. Không xem một lỗi kết nối, thiếu quyền hoặc biến sai là bằng chứng kiểm tra kiểu đã hoạt động.

Thực hiện riêng cùng mẫu với `contract_case: 'missing_column'` rồi `'extra_column'`, dùng target/log path có tên tương ứng. Kỳ vọng thiếu status và thừa debug_flag bị phát hiện. Không sửa YAML cho khớp code mới chỉ để hết lỗi khi consumer vẫn cần giao diện cũ.

Giữ bằng chứng từng ca gồm nguồn SQL, YAML contract, alias đã giải quyết, phiên bản và thông điệp lỗi thật. Không sao chép một dòng lỗi được tưởng tượng vào biên bản rồi xem như log thực thi.

### 13.2. Ca null_key giữ đúng kiểu nhưng vi phạm NOT NULL

```powershell
$nullVars = "{contract_case: 'null_key'}"
& $dbt run @common --vars $nullVars --select contract_orders --target-path target/null_key_run --log-path logs/null_key_run
$nullExitCode = $LASTEXITCODE
if ($nullExitCode -eq 0) { throw 'Ca NULL khong bi chan nhu ky vong; can kiem tra DDL' }
```

Query vẫn có đủ bốn cột, order_id được cast thành text. Việc NULL có kiểu text không phá shape, nhưng PostgreSQL cần từ chối dòng khi ghi vào cột NOT NULL được adapter tạo trong table materialization của lab.

Bằng chứng cần phân biệt hai lớp:

| Ca | Hình dạng query | Nguyên nhân lỗi kỳ vọng |
|---|---|---|
| wrong_type | amount là text | Contract không khớp kiểu |
| missing_column | Thiếu status | Contract không khớp bộ cột |
| extra_column | Có thêm debug_flag | Contract không khớp bộ cột |
| null_key | Đủ cột và đúng kiểu | Engine từ chối dữ liệu vi phạm NOT NULL |

Một điều kiện not_null data test chưa cần chạy để engine chặn ca NULL này. Ngược lại, không tuyên bố dbt đã đọc mọi giá trị NULL trong bước so kiểu; dữ liệu bị chặn nhờ constraint được thực thi khi ghi.

### 13.3. Trạng thái sau lỗi là một phần cần quan sát

Ca lab dùng alias riêng để không đè orders_good. Sau lỗi, kiểm tra relation orders_null_key hoặc orders_wrong_type có tồn tại không và có đối tượng tạm còn lại không, theo quyền và cơ chế thực tế. Không mặc định mọi adapter có cùng rollback hoặc cách đổi tên bảng.

Không gọi `dbt test` trên một relation cũ còn tồn tại sau khi lần run mới thất bại rồi dùng kết quả pass để tuyên bố bản mã lỗi đã đạt. Artifact path mới không đảm bảo dữ liệu ở đích cũng mới. Luôn nối kết quả test với lần model materialize thành công tương ứng.

## 14. Đúng contract nhưng dữ liệu chưa đạt

### 14.1. Khóa trùng vẫn được dựng nếu chưa có unique constraint

```powershell
$duplicateVars = "{contract_case: 'duplicate'}"
& $dbt run @common --vars $duplicateVars --select contract_orders --target-path target/duplicate_run --log-path logs/duplicate_run
if ($LASTEXITCODE -ne 0) { throw 'Ca duplicate chua dung duoc; can doc nguyen nhan' }

& $dbt test @common --vars $duplicateVars --select contract_orders --target-path target/duplicate_test --log-path logs/duplicate_test
$duplicateTestExit = $LASTEXITCODE
if ($duplicateTestExit -eq 0) { throw 'Khong thay vi pham unique du kien' }
```

Kỳ vọng orders_duplicate có ba dòng, tổng 230.00 và O101 xuất hiện hai lần. Contract shape và hai NOT NULL constraint đều được đáp ứng. Unique data test mới tìm thấy nhóm O101 trùng; trong lab chưa khai báo unique constraint vật lý cho order_id.

Một mã test khác 0 chưa chứng minh đúng lỗi unique: đọc trạng thái từng node, thông điệp và kết quả vi phạm. Nếu test không chạy do mất quyền, chưa có phép kiểm tra dữ liệu hoàn chỉnh.

### 14.2. Các ca orphan, bad_status và negative

Áp dụng cùng trình tự run rồi test, mỗi ca dùng đúng biến và path riêng:

| Variant | Relation | Run kỳ vọng | Data test kỳ vọng phát hiện |
|---|---|---|---|
| orphan | orders_orphan | Thành công | relationships cho C99 không có trong customers |
| bad_status | orders_bad_status | Thành công | accepted_values cho unknown |
| negative | orders_negative | Thành công | singular test phát hiện amount = -80.00 |

Các cột vẫn có kiểu và tên phù hợp. Không có constraint tương ứng được thêm cho ba quy tắc trên, nên không kỳ vọng contract tự từ chối chúng.

Với orphan, không thêm khách hàng giả C99 chỉ để có đối ứng. Với bad_status, không mở miền sang mọi giá trị hiện có. Với negative, không ép amount thành giá trị tuyệt đối nếu nghiệp vụ chưa xác nhận. Test chỉ ra vi phạm; bản sửa đúng phải theo hợp đồng và bằng chứng nguồn.

### 14.3. Ca empty có thể đạt mọi lớp đang khai báo

```powershell
$emptyVars = "{contract_case: 'empty'}"
& $dbt run @common --vars $emptyVars --select contract_orders --target-path target/empty_run --log-path logs/empty_run
if ($LASTEXITCODE -ne 0) { throw 'Ca empty khac ky vong; can doi chieu' }

& $dbt test @common --vars $emptyVars --select 'contract_customers contract_orders' --target-path target/empty_test --log-path logs/empty_test
if ($LASTEXITCODE -ne 0) { throw 'Test empty khac ky vong; can doc ket qua' }
```

SQL vẫn trả cấu trúc bốn cột nhưng không có dòng nào. Không có NULL, trùng, khóa mồ côi, status lạ hoặc amount âm để test trả vi phạm; parent customers vẫn hợp lệ. Vì vậy các kiểm tra hiện có có thể đều đạt.

Muốn cam kết có dữ liệu hoặc đủ partition cần thêm kiểm tra completeness/coverage theo nghiệp vụ. Không tự áp `count(*) > 0` cho mọi ngày nếu có ngày hợp lệ không có giao dịch. Contract cũng không chứng minh độ mới; một bảng cũ đúng cấu trúc vẫn có thể không đáp ứng consumer.

## 15. Xác minh ở adapter khác bằng ma trận bằng chứng

Khi chuyển lab sang nền tảng khác, không chỉ đổi type: postgres trong profile. Cần đổi cài đặt/runtime thích hợp, cú pháp SQL fixture, kiểu dữ liệu, tên relation, provider và cấu hình materialization. Giữ các ca về ý nghĩa để so sánh, nhưng không tạo một khác biệt giả do cú pháp không tương thích.

Mẫu kết quả đánh giá:

| Yêu cầu | Khai báo | Adapter sinh DDL | Engine chặn | Test phát hiện | Bằng chứng |
|---|---|---|---|---|---|
| Tên/kiểu cột | Contract enforced | Theo luồng được hỗ trợ | Không phải một data constraint cùng nghĩa | Không thay contract | Ca thiếu/thừa/sai kiểu |
| Không null khóa | Constraint NOT NULL | Phải xác nhận | Phải thử trên đường ghi | not_null | Ca NULL cùng kiểu |
| Khóa duy nhất | Có hoặc không tùy thiết kế | Phải xác nhận | Có thể chỉ là thông tin | unique | Dữ liệu trùng đã biết |
| Quan hệ cha/con | Có hoặc không tùy thiết kế | Phải xác nhận | Phụ thuộc nền tảng và cấu trúc cha | relationships | Khóa mồ côi đã biết |
| Không âm | CHECK hoặc test theo thiết kế | Phải xác nhận | Tùy biểu thức/adapter | Singular test | Giá trị âm |
| Đầy đủ/mới | Cơ chế riêng | Không tự suy ra | Không được shape bảo đảm | Kiểm tra riêng | Lô, coverage và mốc dữ liệu |

Điền từng ô bằng kết quả quan sát hoặc trạng thái chưa kiểm chứng. Nếu chỉ đọc tài liệu, ghi “theo tài liệu, chưa chạy”, không ghi “đã pass trên adapter”. Một thử nghiệm lỗi vì cú pháp không chứng minh nền tảng không hỗ trợ ràng buộc theo mọi cách.

Có thể thấy DDL chứa PK nhưng dòng trùng vẫn vào standard warehouse table. Đó là một kết quả có ý nghĩa về ràng buộc thông tin, không phải lý do xóa test. Cũng có thể engine hỗ trợ CHECK mới nhưng adapter đã cài chưa sinh nó; cần nâng/đổi cách triển khai có kiểm chứng nếu muốn dùng, không chỉ tắt cảnh báo.

Khi constraint được thêm sau tạo bảng, thử cả dữ liệu ban đầu và lần ghi tiếp theo. Cần biết lỗi khi thêm constraint có để lại relation mới hay không, ai có thể đọc nó và quy trình công bố xử lý trạng thái đó thế nào. Đừng chỉ thử một INSERT sau khi mọi constraint đã có rồi suy ra lần build ban đầu cũng được bảo vệ giống nhau.

Giữ test logic nghiệp vụ và test ràng buộc quan trọng khi chuyển adapter, ngay cả khi nơi cũ có native enforcement. Đích mới có thể chỉ giữ metadata. Các test cũng cần được đối chiếu về NULL, collation, casting và phạm vi, không mặc định cùng SQL tạo cùng nghĩa trên mọi engine.

## 16. Thay đổi contract là thay đổi giao diện

Một contract được consumer sử dụng là giao diện, không phải chỉ metadata trong repository. Thay đổi có thể là:

| Thay đổi | Rủi ro |
|---|---|
| Đổi tên cột | Query consumer lỗi ngay hoặc trả sai nếu có alias bù |
| Bỏ cột | Consumer/semantic model thiếu field |
| Đổi kiểu tương thích một phần | Cast ngầm, mất precision hoặc điều kiện so sánh đổi |
| Thêm cột | Consumer chọn `*`, schema registry hoặc contract downstream phản ứng khác nhau |
| Đổi precision/scale | Giá trị bị làm tròn hoặc lỗi ở biên |
| Thay materialization/engine | Constraint và cách cập nhật thay đổi |
| Đổi khóa/foreign key | Quan hệ downstream và grain thay đổi |

Quy trình đề xuất:

1. Liệt kê consumer, query, semantic layer và job phụ thuộc model.
2. Xác định thay đổi có tương thích hay breaking theo hợp đồng.
3. Dựng bản candidate ở schema/alias/version riêng.
4. Chạy contract, data test, đối soát giá trị và kiểm tra đường ghi.
5. Cho consumer chuyển đổi hoặc dùng hai version trong thời gian có chủ đích.
6. Công bố và theo dõi artifact, quyền, lineage cùng mốc ngừng bản cũ.

Contract hiện có thể làm rollback khó hơn vì cột/kiểu đã trở thành cam kết. Không bật enforcement trên mọi model đang thay đổi nhanh chỉ vì muốn nhiều “green checks”; chọn model có giao diện ổn định và consumer thật sự cần bảo vệ.

### 16.1. Thêm cột vào incremental có contract

Với incremental, nếu thêm cột vào SQL và YAML nhưng giữ on_schema_change ignore, bảng cũ có thể không nhận cột mới trong lần chạy; contract YAML và relation thực tế lệch nhau. Contract của incremental cần chiến lược schema change được hỗ trợ, như append_new_columns hoặc fail theo tài liệu. Xem [Incremental contracts](https://docs.getdbt.com/reference/resource-configs/contract#incremental-models-and-on_schema_change).

Thêm cột không tự backfill giá trị cũ. Cần quyết định default, backfill và tính tương thích dữ liệu. Nếu xóa cột trong contract, coi đó là breaking change; không chọn sync_all_columns cho một model contracted mà chưa nâng version/consumer.

### 16.2. Đổi kiểu hoặc tên trên PostgreSQL

Trước khi đổi `amount` từ numeric(12,2) sang numeric(20,4), kiểm tra consumer và precision dữ liệu. Contract có thể chấp nhận kiểu tổng quát nhưng không phản ánh mọi scale; test giá trị biên và đối soát số tiền vẫn cần.

Đổi `customer_id` từ text sang bigint có thể làm mất leading zero. Một cast thành công không chứng minh khóa giữ ý nghĩa. Tạo version/cột mới với mapping rõ nếu đây là thay đổi nghiệp vụ, thay vì ép consumer đoán.

## 17. Ghi bằng chứng và đọc artifact contract

Mỗi ca thử nên có:

```yaml
case: '<good-or-violation>'
source_revision: '<commit-thuc-te>'
runtime: '<dbt-core-version>'
adapter: '<adapter-package-version>'
engine: '<database-runtime-va-loai-bang>'
profile_target: '<profile-va-target>'
model_alias: '<relation-thuc-te>'
materialized: '<table-view-incremental>'
contract_enforced: true
columns_declared: '<danh-sach-da-xac-nhan>'
constraints_declared: '<loai-va-pham-vi>'
expected_behavior: '<chan-o-contract-engine-test-hoac-cho-phep>'
observed_result: '<ket-qua-thuc-te>'
run_artifact: '<thu-muc-run>'
test_artifact: '<thu-muc-test>'
ddl_or_relation_metadata: '<vi-tri-bang-chung>'
limitations: '<phan-chua-chung-minh>'
```

`manifest.json` giúp nối node với config, columns và contract; `run_results.json` cho biết node nào đã chạy và trạng thái; SQL compiled cho biết truy vấn/DDL logic đã được dựng trong invocation. Không xem một manifest từ parse cũ là bằng chứng relation hiện tại vẫn khớp.

Mẫu đọc result:

```powershell
$runRoot = Join-Path $projectDir 'target\good_run'
$testRoot = Join-Path $projectDir 'target\good_test'
$manifest = Get-Content (Join-Path $runRoot 'manifest.json') -Raw | ConvertFrom-Json
$runResults = Get-Content (Join-Path $runRoot 'run_results.json') -Raw | ConvertFrom-Json
$testResults = Get-Content (Join-Path $testRoot 'run_results.json') -Raw | ConvertFrom-Json

$node = $manifest.nodes.PSObject.Properties['model.de_contract_lab.contract_orders'].Value
$node | Select-Object original_file_path, database, schema, alias, relation_name, config
$runResults.results | Select-Object unique_id, status, message
$testResults.results | Select-Object unique_id, status, failures, message
```

Paths/schema artifact thay đổi theo invocation; dùng ID thật sau khi liệt kê. Không đưa password, token hoặc dữ liệu nhạy cảm vào biên bản/ảnh chụp DDL. Nếu query metadata bị từ chối, ghi giới hạn quyền thay vì suy luận không có constraint.

Đối với ca sai cấu trúc, artifact compile/run có thể chứa thông báo contract trước khi relation được tạo. Đối với ca sai dữ liệu chỉ có test bắt, relation vẫn tồn tại; test result và query vi phạm là bằng chứng khác với DDL. Đối với ca constraint engine bắt, đọc log statement và trạng thái relation sau lỗi để biết thao tác đã rollback/không tạo hay còn đối tượng trung gian.

## 18. Bài tập kiểm chứng và đánh giá giới hạn

### Bài A — Phân lớp bằng chứng

Với các kết luận sau, chỉ ra lớp nào cần bằng chứng:

1. “Query có đúng bốn cột và kiểu đã khai báo.”
2. “NULL order_id không thể được ghi vào bảng.”
3. “Không có hai đơn cùng order_id trong dữ liệu hiện tại.”
4. “Mọi đơn đều có khách hàng tồn tại.”
5. “Bảng không rỗng và đã cập nhật trong kỳ báo cáo.”

Một kết luận có thể cần hơn một lớp. Không gộp tất cả thành “contract pass”.

### Bài B — Dự đoán ca lab

Dùng fixture good và các variant, không chạy vào schema khác:

1. Variant nào dự kiến fail contract trước khi materialize?
2. Variant nào giữ shape và có thể materialize, nhưng data test phát hiện?
3. Ca nào PostgreSQL NOT NULL có thể chặn trước data test?
4. Ca empty có thể đạt contract và test nào? Cần kiểm tra gì thêm nếu mart bắt buộc có dữ liệu?
5. Vì sao duplicate có thể được tạo ở lab dù order_id có data test unique?

### Bài C — So sánh PostgreSQL, Snowflake standard, BigQuery và Databricks Delta

Lập một bảng với các hàng not_null, primary_key, unique, foreign_key, check. Cho mỗi nền tảng ghi “dbt có thể khai báo”, “engine enforcement”, “data test vẫn cần?”. Dẫn nguồn tài liệu nền tảng và tài liệu dbt; nếu chưa xác minh đúng runtime/loại bảng, đánh dấu chưa xác minh.

### Bài D — Đổi contract có breaking change

Consumer dùng:

```sql
select order_id, amount, status
from analytics.orders
where status = 'paid';
```

Nhóm muốn đổi amount sang text và đổi status thành order_state.

1. Đây là những thay đổi nào về giao diện?
2. Contract sẽ bắt được phần nào?
3. Dữ liệu test/consumer nào cần chạy ngoài contract?
4. Đề xuất lộ trình version/alias hoặc migration để không làm query đột ngột lỗi.

### Bài E — Constraint được khai báo nhưng không được cưỡng chế

Một warehouse standard cho phép khai báo primary_key/foreign_key nhưng tài liệu engine nói chúng không enforced. Dữ liệu có duplicate/mồ côi vẫn được ghi.

Hãy viết kết luận ngắn phân biệt metadata constraint, data test, và hành động để giữ consumer không đọc dữ liệu sai. Không đề xuất tắt cảnh báo unenforced như một cách làm dữ liệu đúng.

### Bài F — Thực hành có biên bản

Nếu có vùng PostgreSQL lab, chạy good rồi từng variant ở alias/schema riêng; giữ artifact, log, trạng thái relation, metadata cột/constraint và test result. Sau đó dựng lại good.

Nếu chưa có kết nối, phân tích tĩnh và dự đoán; ghi rõ ca engine/test chưa chạy. Không tạo log thành công giả. Kết quả cuối phải cho biết phần nào chứng minh contract, phần nào chứng minh enforcement và phần nào chỉ là data test.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

1. Contract/manifest/DDL hoặc metadata cột cho tên và kiểu; không chỉ data test.
2. Constraint NOT NULL được engine thực thi trên đường ghi, hoặc bằng chứng PostgreSQL đã tạo nó; test not_null là lớp quan sát bổ sung.
3. Unique data test/unique constraint có phạm vi và trạng thái cụ thể; cần biết test đã chạy trên relation nào.
4. Relationship test hoặc foreign key được engine cưỡng chế; parent key/grain cũng cần kiểm tra.
5. Freshness/completeness/đối soát downstream, không thuộc contract shape đơn thuần.

### Đối chiếu bài B

Wrong_type, missing_column và extra_column kỳ vọng bị contract chặn trước khi materialize đúng relation. Null_key giữ shape và có thể bị PostgreSQL NOT NULL constraint chặn. Duplicate, orphan, bad_status và negative giữ kiểu/tên nên có thể tạo bảng rồi bị data test phát hiện; không có unique/FK/CHECK constraint tương ứng trong lab.

Empty có đủ cột và không có dòng vi phạm, nên contract/test có thể đạt. Cần thêm quy tắc completeness hoặc kiểm tra lô nếu mart bắt buộc có dữ liệu. Duplicate được tạo vì data test chạy sau materialization và không có unique constraint vật lý trong lab.

### Đối chiếu bài C

PostgreSQL trong bảng hỗ trợ dbt được ghi là có enforcement cho các loại chính ở tổ hợp được hỗ trợ. Snowflake standard không enforce PK/UNIQUE/FK, còn BigQuery khai báo PK/FK nhưng không enforce. Databricks Delta enforce NOT NULL/CHECK theo điều kiện, còn PK/FK/UNIQUE informational theo tài liệu engine hiện tại. Đánh dấu các chi tiết phụ thuộc runtime/catalog và vẫn giữ data test cho khóa/quan hệ khi engine không cưỡng chế.

### Đối chiếu bài D

Đổi amount sang text là thay đổi kiểu; đổi status thành order_state là đổi tên/cột contract. Contract có thể chặn mismatch tên/kiểu nhưng không bảo đảm semantics status paid vẫn được map đúng hoặc amount không mất precision. Cần test giá trị, consumer query, đối soát và lộ trình version/alias có thời gian chuyển.

### Đối chiếu bài E

Constraint metadata mô tả ý định/quan hệ và có thể hỗ trợ optimizer/catalog; nó không chặn duplicate/mồ côi nếu engine không enforcement. Giữ data tests/đối soát và chính sách công bố chặn dữ liệu không đạt. Tắt cảnh báo chỉ làm mất tín hiệu, không tạo ràng buộc.

### Đối chiếu bài F

Good kỳ vọng hai dòng/tổng 180 và mọi test đạt. Các variant sai cấu trúc hoặc NULL phải được đọc theo lớp lỗi thật; duplicate/orphan/status/negative có thể materialize rồi test fail. Alias và artifact riêng không thay thế bằng chứng metadata engine. Khi dựng lại good, lưu rõ relation nào được thay và test nào đã chạy sau phục hồi.

## 20. Tiêu chí bàn giao đánh giá contract

Một đánh giá contract có thể bàn giao khi người nhận biết được:

- Giao diện tên/kiểu cột nào được contract bảo vệ và model/materialization nào nằm trong phạm vi.
- Constraint nào được khai báo, adapter có sinh được không và engine có enforcement ở loại bảng cụ thể không.
- Data test nào chạy trên dữ liệu thật, trong phạm vi nào, với kết quả và giới hạn ra sao.
- Những ca NULL, trùng, mồ côi, miền sai, âm, rỗng và thiếu partition đã được kiểm tra thế nào.
- Thay đổi contract sẽ tác động consumer, incremental state, migration và rollback ra sao.
- Bằng chứng nào thuộc đúng runtime/adapter/engine/invocation, phần nào chỉ theo tài liệu chưa chạy.

Một contract mạnh giúp consumer tin vào hình dạng model, nhưng không tự biến mọi nền tảng thành cơ sở dữ liệu giao dịch. PostgreSQL có thể chặn nhiều constraint, Snowflake standard/BigQuery thường giữ một số constraint ở mức thông tin, còn Databricks phụ thuộc Delta và loại ràng buộc. Nhóm Data Engineering cần giữ data test, đối soát và chính sách công bố phù hợp khi chuyển adapter hoặc mở rộng từ warehouse sang lakehouse.