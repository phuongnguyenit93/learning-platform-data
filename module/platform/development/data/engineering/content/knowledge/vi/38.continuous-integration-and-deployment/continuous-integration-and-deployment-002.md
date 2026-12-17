# Chạy kiểm thử, contract check và kiểm tra bảo mật trước khi hợp nhất

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao pull request (PR) của một pipeline dữ liệu cần được kiểm tra **trước khi hợp nhất (merge)** và phân biệt những gì CI chứng minh được với những gì chỉ xác minh sau triển khai.
2. Thiết kế chuỗi kiểm thử phù hợp với Data Engineering: kiểm tra tĩnh, unit test cho SQL/Python/Spark, test dữ liệu với dbt, integration test trên môi trường cô lập và kiểm tra DAG/streaming.
3. Xây dựng **data contract** và xác định các thay đổi có khả năng phá vỡ consumer: tên cột, kiểu dữ liệu, tính bắt buộc, khóa, giá trị hợp lệ, ngữ nghĩa, freshness và chính sách dữ liệu.
4. Thiết kế kiểm tra bảo mật trong CI: secrets, dependencies, source code, cấu hình hạ tầng, phân quyền, thông tin cá nhân và đường truyền dữ liệu.
5. Cấu hình **required checks** làm điều kiện merge, quản lý fixture/secret của CI, xử lý lỗi và lưu chứng cứ có thể kiểm toán.
6. Thực hiện bài đánh giá một PR thay đổi mô hình Spark/dbt và quyết định khi nào phải chặn merge, khi nào có thể cho phép sau khi sửa và bổ sung kiểm tra.

## 1. CI trước khi merge bảo vệ điều gì trong hệ thống dữ liệu?

Trong module **DATA_ENGINEERING**, nhóm phát triển có thể thiết kế kho dữ liệu và lakehouse, thu thập dữ liệu theo lô hoặc thời gian thực, dùng Spark để biến đổi, dbt để tạo data mart, Airflow hoặc bộ điều phối tương tự để chạy tác vụ, đồng thời dùng DataOps để kiểm tra chất lượng và theo dõi lineage. Một sửa đổi nhỏ ở SQL, schema hay quyền truy cập có thể ảnh hưởng đồng thời nhiều thành phần.

**Continuous Integration (CI)** trong bối cảnh này là quy trình tự động chạy khi có thay đổi mã hoặc cấu hình, đặc biệt khi mở/cập nhật PR. CI cung cấp bằng chứng sớm để đánh giá tính đúng đắn, tương thích và an toàn của thay đổi trước khi đưa vào nhánh tích hợp.

**Merge** đưa thay đổi vào nhánh nguồn được quản lý; **deploy** đưa artifact/cấu hình/job vào môi trường thực thi. Hai thời điểm có thể gần nhau trong một tổ chức nhưng không tương đương. CI trước merge không chứng minh một pipeline đã được triển khai thành công ở production, dữ liệu đang mới hay consumer ngoài hệ thống không còn rủi ro.

### 1.1. Ví dụ pipeline xuyên suốt

Giả sử công ty có luồng:

~~~mermaid
flowchart LR
    P["PostgreSQL: public.orders"] --> K["CDC / Kafka: orders"]
    K --> B["Lakehouse: bronze.orders"]
    B --> S["Spark: silver.orders"]
    S --> D["dbt: mart.partner_daily_revenue"]
    D --> R["Warehouse / BI báo cáo"]
    O["Airflow: lịch + dependency"] --> S
    O --> D
~~~

Một developer sửa job Spark từ cột `amount_usd` kiểu `DECIMAL(12,2)` sang cột `gross_amount` kiểu chuỗi. Tác vụ Spark vẫn có thể khởi động và ghi output, nhưng model dbt downstream gọi `SUM(amount_usd)` sẽ có khả năng lỗi. Nếu code mới cũng vô tình đưa `customer_email` vào mart chia sẻ, lỗi đã vượt phạm vi tính toán và trở thành rủi ro bảo mật.

Do đó, CI cần trả lời **ít nhất ba câu hỏi riêng**:

- **Test:** phần xử lý được sửa có cho kết quả đúng trên những trường hợp kiểm thử được định nghĩa hay không?
- **Contract check:** producer còn giữ được những cam kết mà consumer đang phụ thuộc hay không?
- **Security check:** thay đổi có đưa secret, quyền quá rộng, dữ liệu nhạy cảm hoặc đường truy cập trái chính sách vào hệ thống hay không?

Một kết quả `pytest` thành công không tự trả lời hai câu hỏi sau. Tương tự, việc schema tương thích không chứng minh phép tính kinh doanh chính xác.

### 1.2. Cổng kiểm tra (merge gate) và bằng chứng

| Lớp kiểm tra | Ví dụ bằng chứng | Nếu thất bại |
| --- | --- | --- |
| Cú pháp/định dạng | SQL/Python/YAML parse được, linter pass | Sửa trước merge |
| Unit test | Chuyển đổi Spark trên fixture cho output mong đợi | Sửa logic và bổ sung case |
| Integration/data test | dbt build/test trong schema CI, dữ liệu nguồn giả lập đúng | Điều tra config, dependency, dữ liệu và SQL |
| Contract check | Schema mới tương thích hợp đồng đã công bố | Giữ tương thích, version, hoặc phối hợp migration consumer |
| Security | Không có secret trong diff; policy quyền/PII đạt yêu cầu | Loại bỏ rủi ro, rà soát quyền và kiểm tra lại |
| Required status | Tất cả job bắt buộc đều **success** trên commit PR hiện tại | Không cho merge khi thiếu, failed hoặc chưa chạy |

Điều kiện merge phải được bảo vệ bởi cấu hình quản lý nhánh hoặc cơ chế tương đương. Một job CI có tên đẹp nhưng không được đặt làm **required check** vẫn có thể bị bỏ qua khi merge.

## 2. Thiết kế kiểm thử theo mức độ và chi phí

Không nên chạy toàn bộ lakehouse production cho mỗi PR. Một chiến lược hiệu quả bắt đầu bằng kiểm tra nhanh, cô lập, có khả năng lặp lại; mở rộng sang integration hoặc kiểm tra tác động khi cần.

| Mức | Phạm vi | Ví dụ | Chi phí tương đối | Kỳ vọng trước merge |
| --- | --- | --- | --- | --- |
| Static check | Cú pháp, định dạng, dependency graph, lint | Python import/syntax, SQL lint, dbt parse, kiểm tra DAG | Thấp | Hầu hết PR |
| Unit test | Một hàm hoặc phép biến đổi với fixture nhỏ | Hàm chuẩn hóa mã vùng, Spark DataFrame transform | Thấp–vừa | Thay đổi logic |
| Data test | Quy tắc đúng của dữ liệu đầu ra | `not_null`, `unique`, khóa tham chiếu, mức giá trị hợp lệ | Vừa | Model và asset quan trọng |
| Integration test | Các thành phần hoạt động cùng nhau | Source fixture → Spark → dbt → bảng CI | Vừa–cao | Thay đổi giao diện/pipeline |
| Contract check | Consumer có bị phá vỡ bởi producer mới? | Schema diff, API/schema registry, data product contract | Thấp–vừa | Thay đổi asset hoặc schema |
| Security/permission check | Code và cấu hình không tạo đường rò rỉ | Secret scan, scan dependency/IaC, thử quyền từ chối | Thấp–cao | Mọi PR; thử runtime với thay đổi nhạy cảm |
| End-to-end quy mô lớn | Luồng thực tế trên lượng dữ liệu rộng | Load/soak test, DR, tối ưu Spark streaming | Cao | Theo rủi ro; thường ở môi trường chuyên dụng hoặc sau merge trước phát hành |

### 2.1. Kiểm tra tĩnh

Kiểm tra tĩnh giúp phát hiện sai sớm mà không cần nạp dữ liệu:

- Python: cú pháp, import, type/lint ở mức được dự án quy định.
- SQL: parse/lint theo **dialect đích**, kiểm tra tên model, macro, quy ước định danh.
- dbt: parse project, xác minh tên model/source, cấu hình và đồ thị tham chiếu; `dbt compile` có thể cần kết nối hoặc adapter-specific behavior trong một số dự án.
- Airflow: import/parse DAG, kiểm tra task ID trùng, dependency bất thường, lịch, lỗi cấu hình và kiểm tra cấu trúc DAG theo quy ước.
- YAML/Terraform/IaC: validate schema, kiểm tra sai tài nguyên/địa chỉ, diff phần thay đổi quyền và vị trí storage.
- Schema Registry/Avro/Protobuf/JSON Schema: parse file định nghĩa, so với schema gốc bằng công cụ tương ứng.

**Giới hạn:** SQL parse thành công không bảo đảm tên cột có tồn tại khi engine chạy. DAG parse được không chứng minh job đọc đúng bảng. Static check là lớp đầu, không phải toàn bộ kiểm chứng.

### 2.2. Unit test cho logic biến đổi

Unit test nên đo hành vi có ý nghĩa, không chỉ gọi lại cùng phép toán mà implementation đã viết. Với dữ liệu, fixture phải gồm trường hợp biên:

- Bản ghi trùng khóa, đến muộn hoặc không đúng thứ tự.
- Cột nullable, chuỗi rỗng, giá trị âm/hủy giao dịch theo quy tắc nghiệp vụ.
- Decimal và làm tròn, timezone, ngày đầu/cuối tháng, daylight saving khi có.
- Khóa không khớp, ký tự Unicode, mã khu vực chưa biết.
- Dữ liệu cho nhiều tenant để phát hiện lỗi lọc sai.
- Streaming: retry hoặc replay cùng event, watermark và cập nhật trạng thái theo mốc thời gian.

Ví dụ kiểm thử một hàm Spark nhận/hoàn trả DataFrame. Giả sử project đã định nghĩa `normalize_orders` trong `orders_transform.py`; đoạn dưới chỉ là test minh họa, cần fixture `spark` được cấu hình riêng cho dự án.

~~~python
from decimal import Decimal
from pyspark.sql import Row
from orders_transform import normalize_orders

def test_normalize_orders_preserves_amount_and_filters_invalid(spark):
    source = spark.createDataFrame(
        [
            Row(order_id=1, tenant_id="a", amount_usd=Decimal("10.25")),
            Row(order_id=2, tenant_id="a", amount_usd=Decimal("0.00")),
        ]
    )

    output = normalize_orders(source)
    actual = {
        r["order_id"]: r["amount_usd"]
        for r in output.select("order_id", "amount_usd").collect()
    }

    # Quy tắc nghiệp vụ ví dụ: cả số tiền 0 và số dương đều hợp lệ.
    assert actual == {
        1: Decimal("10.25"),
        2: Decimal("0.00"),
    }
~~~

Với một bài toán thực tế, cần thống nhất schema của fixture và kiểu Decimal do Spark suy ra; test phải chạy trong môi trường Spark phù hợp. Nếu business rule cho phép hoàn tiền âm, không tự thêm assertion cấm mọi số tiền âm.

**Test tốt** so sánh kết quả với quy tắc nghiệp vụ độc lập và có trường hợp mà implementation lỗi sẽ thật sự bị phát hiện. Chỉ kiểm tra `output.count() > 0` khó bắt sai công thức tổng doanh thu.

### 2.3. dbt tests: khai báo kỳ vọng và kiểm tra dữ liệu

Trong dbt, model có thể có generic tests như `not_null`, `unique`, `relationships`, `accepted_values` khi phù hợp. Cấu hình minh họa dưới đây dùng quy ước YAML schema của dbt; cú pháp property/test có thể có khác biệt theo version dự án:

~~~yaml
version: 2

models:
  - name: partner_daily_revenue
    description: "Doanh thu theo ngày và đối tác"
    columns:
      - name: report_date
        data_tests:
          - not_null
      - name: partner_id
        data_tests:
          - not_null
      - name: total_amount_usd
        data_tests:
          - not_null
      - name: order_count
        data_tests:
          - not_null
~~~

Những test này bắt giá trị null trên bảng kết quả, nhưng **không chứng minh** tổng doanh thu được tính đúng. Cần thêm fixture có tổng kỳ vọng hoặc singular test/đối soát nguồn–đích.

Ví dụ một **singular dbt test** cho bảng kết quả không được có số lượng đơn âm, với giả định `order_count` đúng là phép đếm số đơn sau lọc:

~~~sql
-- Test trả về 0 dòng nếu pass.
SELECT report_date, partner_id, order_count
FROM {{ ref('partner_daily_revenue') }}
WHERE order_count < 0
~~~

Cần phân biệt:

- `dbt parse`: xác minh cấu trúc project/manifest có thể parse được.
- `dbt compile`: kiểm tra quá trình render SQL trong bối cảnh adapter/profile.
- `dbt test`: chạy các phép kiểm thử đối với dữ liệu đã có trong target.
- `dbt build`: chạy tài nguyên được chọn theo thứ tự phụ thuộc và thực hiện test theo lựa chọn/lệnh. Cần kiểm tra selection, loại tài nguyên và exit code của lần chạy cụ thể.

Một test `not_null` pass trên bảng **rỗng** không phải chứng cứ pipeline đã nạp đúng dữ liệu. Có thể cần thêm test về row count, freshness và đối soát với fixture nguồn, tùy ngữ cảnh.

### 2.4. Kiểm thử integration với môi trường cô lập

Một luồng integration test đáng tin có thể:

1. Tạo database/schema/bucket/topic **riêng cho PR** hoặc namespace tạm theo run ID.
2. Nạp fixture **giả lập/đã được cho phép** với schema đúng và đủ case.
3. Chạy phần Spark/dbt liên quan, dùng danh tính CI chỉ có quyền trong tài nguyên tạm.
4. Đọc bảng output và so với kỳ vọng, bao gồm những dòng **không được xuất hiện**.
5. Thu thập log, test result và metadata để chẩn đoán.
6. Dọn tài nguyên tạm theo cơ chế tự động, kể cả job thất bại; đặt TTL nếu cleanup bị gián đoạn.

CI không nên tạo bảng thử với cùng tên và cùng schema dùng bởi production. Cũng không nên lấy dữ liệu thật chứa thông tin cá nhân nạp lên dịch vụ CI bên ngoài nếu chưa có cơ sở cho phép.

Khi thay đổi SQL chỉ ảnh hưởng một nhóm model, có thể chọn subgraph liên quan để giảm chi phí. Với dbt, state-based selection như `state:modified+` và defer có thể giúp tập trung phạm vi, nhưng cần **manifest nền đáng tin**, target cô lập và hiểu rằng defer có thể đọc đối tượng upstream hiện có ở môi trường khác. Không mặc định đây là môi trường hoàn toàn tách dữ liệu nhạy cảm.

### 2.5. Batch, streaming và tính xác định

Data Engineering có các lỗi khó tái hiện hơn phần mềm request/response:

- **Batch:** chạy lặp cùng input có idempotent không? Có tạo bản ghi trùng hoặc ghi đè partition sai không?
- **Streaming:** retry/replay cùng event có nhân đôi tiền hoặc đơn hàng không?
- **Out-of-order:** event đến trễ có được hợp nhất theo event time/version đúng không?
- **Watermark/checkpoint:** cửa sổ trễ được xử lý ra sao, và dữ liệu hoàn tất ở mốc nào?
- **Backfill:** chạy lại dữ liệu cũ có giữ chính sách transformation tại thời điểm tương ứng không?
- **Time zone/decimal:** phép cộng, group và partition có tạo kết quả khác giữa local và CI không?

Các bài test nên gắn với hợp đồng đầu ra, ví dụ với một event `order_id=101` gửi hai lần thì bảng silver chỉ có một trạng thái hợp lệ, hoặc tổng tiền không tăng gấp đôi. Dùng thời gian/seed cố định để test ổn định; không phụ thuộc “ngày hôm nay” của máy runner trừ khi đang kiểm tra chính logic ngày hiện tại.

## 3. Data contract check trước khi hợp nhất

**Data contract** là thỏa thuận về giao diện và kỳ vọng sử dụng của data product giữa producer và consumer. Nó có thể bao gồm schema, nghĩa cột, khóa, giá trị hợp lệ, chất lượng, độ mới, quyền và chính sách thay đổi. Data contract không đồng nghĩa file YAML; file chỉ là một cách biểu diễn và cần cơ chế kiểm tra/thực thi tương ứng.

Ví dụ producer là job Spark tạo `silver.orders`; consumer là model dbt `partner_daily_revenue`, một notebook phân tích và một hệ thống khác đọc qua API.

### 3.1. Nội dung hợp đồng tối thiểu

| Nhóm điều khoản | Ví dụ `silver.orders` | Cách xác minh |
| --- | --- | --- |
| Định danh | `catalog=analytics`, `schema=silver`, `table=orders` | Metadata/catalog, mapping định danh |
| Schema | `order_id BIGINT`, `partner_id TEXT`, `amount_usd DECIMAL(12,2)` | Schema diff, compile/build với adapter đích |
| Nullability | `order_id`, `partner_id`, `amount_usd` không null | Contract diff + test dữ liệu |
| Khóa | `order_id` duy nhất trong phạm vi snapshot phù hợp | Unique test sau dedup |
| Ngữ nghĩa | `amount_usd` là giá trị giao dịch theo quy tắc được công bố | Example-based test, review nghiệp vụ |
| Tính cập nhật | Dữ liệu có mặt sau đợt ingest theo SLO được chấp thuận | Runtime/freshness test; thường cần hậu triển khai |
| Phân loại | Email chỉ trong raw được kiểm soát, không có trong mart công bố | Kiểm schema output và lineage/security review |
| Consumer | dbt model, BI và ứng dụng được đăng ký | Lineage/catalog và danh sách owner |
| Version | `v1` có changelog và chính sách deprecation | Contract registry, review thay đổi |

Đối với các điều khoản **thực thi bằng code** như schema, type và tập field, CI có thể kiểm chứng khá chính xác. Đối với chất lượng trên toàn bộ dữ liệu production, độ mới trong ngày tới hoặc sự phù hợp mục đích của đối tác, CI cần được bổ sung bằng kiểm soát runtime và phê duyệt tương ứng.

### 3.2. Ví dụ contract khai báo

Đây là YAML **khái niệm cho bài học**, không phải schema được mọi công cụ tự nhận. Nhóm phải chọn định dạng chính thức và mapping sang engine của mình.

~~~yaml
contract:
  asset: analytics.silver.orders
  version: "1.0"
  owner: commerce-data-team
  consumers:
    - dbt:partner_daily_revenue
    - bi:partner_revenue
  columns:
    - name: order_id
      type: BIGINT
      nullable: false
      unique: true
    - name: partner_id
      type: STRING
      nullable: false
    - name: amount_usd
      type: DECIMAL(12,2)
      nullable: false
      meaning: "Giá trị giao dịch theo USD"
    - name: order_ts
      type: TIMESTAMP
      nullable: false
  classification:
    allowed_in_shared_mart: [order_id, partner_id, amount_usd, order_ts]
    forbidden_in_shared_mart: [customer_email]
  compatibility:
    policy: consumer-impact-review
~~~

Contract checker phải biết cách đối chiếu `STRING` với `TEXT` hoặc kiểu tương đương của từng engine. Không được so sánh chuỗi kiểu một cách ngây thơ khi các hệ thống biểu diễn kiểu khác nhau nhưng semantics tương đồng, và cũng không được coi mọi phép đổi kiểu là an toàn.

### 3.3. Thay đổi có thể tương thích và thay đổi phá vỡ

Một thay đổi chỉ thật sự tương thích **theo consumer, ngôn ngữ truy vấn, định dạng và contract đã thỏa thuận**. Bảng sau là hướng đánh giá ban đầu:

| Thay đổi ở producer | Mức rủi ro | Cách đánh giá |
| --- | --- | --- |
| Thêm cột nullable không nhạy cảm | Thường thấp đối với consumer chọn cột tường minh | Kiểm tra consumer dùng `SELECT *`, schema strict, parser/schema registry |
| Đổi `amount_usd` thành `gross_amount` và bỏ tên cũ | Cao | SQL/model/API đang tham chiếu tên cũ sẽ lỗi hoặc sai |
| Đổi `DECIMAL(12,2)` sang `STRING` | Cao | `SUM`, so sánh, sort và rounding có thể đổi semantics |
| Thêm `NOT NULL` cho cột trước đây nullable | Phụ thuộc phía ghi và dữ liệu | Backfill, kiểm dữ liệu hiện tại, kiểm producer/consumer theo hướng tương thích |
| Bỏ cột `partner_id` | Cao nếu dùng khóa join/lọc tenant | Kiểm tác động và security boundary |
| Thêm giá trị `CANCELLED` vào enum trạng thái | Phụ thuộc consumer có xử lý unknown không | Kiểm parser, mapping, biểu thức CASE |
| Đổi timezone hoặc đơn vị tiền | Rủi ro ngữ nghĩa rất cao dù schema không đổi | Review nghiệp vụ, fixture chuyển đổi, version và tài liệu |
| Đổi độ mới từ 15 phút sang 24 giờ | Có thể phá SLO consumer dù schema giữ nguyên | So hợp đồng freshness và nhu cầu BI |
| Thêm email khách hàng vào mart dùng chung | Rủi ro bảo mật nghiêm trọng | Phân loại, chính sách công bố và kiểm đường truy cập |

Một cách chuyển đổi an toàn cho rename có thể là mô hình **expand–migrate–contract**:

1. Producer giữ `amount_usd`, bổ sung cột mới khi cần, đảm bảo giá trị nhất quán.
2. Thông báo và kiểm thử consumer đã chuyển sang cột mới.
3. Đổi version hoặc cập nhật hợp đồng theo lịch được đồng ý.
4. Chỉ bỏ cột cũ sau khi các consumer phụ thuộc đã chuyển và được xác minh.

Không suy ra “thêm cột luôn backward compatible”: consumer serialize toàn bộ hàng, kiểm schema chính xác hoặc xử lý `SELECT *` có thể bị ảnh hưởng. Với Avro/Protobuf/JSON Schema, khái niệm **backward/forward/full compatibility** phụ thuộc hướng writer/reader, quy tắc evolution và cấu hình Registry; CI phải dùng checker của định dạng và chính sách thực tế, không dùng quy tắc SQL chung thay thế.

### 3.4. Baseline phải có nguồn rõ ràng

Một contract check hữu ích so sánh phiên bản đề xuất với **phiên bản đã được phê duyệt/đang phục vụ consumer**, không chỉ hai file trong cùng nhánh PR. Có thể lấy baseline từ nhánh chính, artifact của release gần nhất hoặc registry hợp đồng có version.

Cần ghi vào kết quả CI:

- Baseline contract version, commit/release ID;
- Candidate contract version, commit PR;
- Những field/policy thay đổi và hướng tương thích đã kiểm;
- Consumer nào bị ảnh hưởng và bằng chứng đã kiểm;
- Kết quả `compatible`, `incompatible` hoặc `needs-review` với lý do.

Nếu không lấy được baseline, trạng thái đúng là **không thể xác minh**; không đánh dấu “compatible” chỉ vì diff rỗng hoặc checker bỏ qua.

### 3.5. Contract tests và data quality tests có phần giao nhau nhưng không trùng nhau

| Trường hợp | Contract check | Data test |
| --- | --- | --- |
| Cột `order_id` được khai báo không null | Kiểm định nghĩa schema/contract | Quét kết quả kiểm có null thực tế không |
| `amount_usd` đổi từ DECIMAL sang STRING | Phát hiện thay đổi type | Kiểm phép tính và phân phối giá trị nếu chạy được |
| Cột bị xóa | Phát hiện phá giao diện | Build consumer có thể lỗi khi tham chiếu |
| Khóa ngoại `partner_id` | Khẳng định ràng buộc mong đợi | Test quan hệ với bảng đối tác |
| Freshness 15 phút | Kiểm cam kết không bị chỉnh trái quy trình | So thời gian dữ liệu thực tế với kỳ vọng theo môi trường |
| Email cấm ở mart | Kiểm danh sách cột/nhãn chính sách | Kiểm output không chứa cột hay mẫu dữ liệu nhạy cảm theo cơ chế được phê duyệt |

Bài học quan trọng: **contract là điều cam kết**, test là một phần chứng cứ rằng sản phẩm đáp ứng cam kết trong phạm vi được khảo sát.

## 4. Kiểm tra bảo mật trước merge

Data pipeline có các đường nhạy cảm đặc thù: secret kết nối database, object storage, file mẫu, thông tin cá nhân, script SQL động, quyền service account, hạ tầng cloud và dữ liệu vận hành trong log.

### 4.1. Những nhóm kiểm tra bảo mật cần ưu tiên

| Loại | Rủi ro | Kiểm tra CI |
| --- | --- | --- |
| Secret scanning | API key, mật khẩu, token, private key bị commit | Quét thay đổi và lịch sử liên quan; chặn secret có độ tin cậy cao |
| SAST | SQL injection trong dynamic query, chạy lệnh không kiểm soát, insecure deserialization | Phân tích tĩnh theo Python/SQL/IaC; review findings |
| SCA/dependency | Thư viện/connector có lỗ hổng hoặc license chưa đáp ứng | Quét lockfile và dependency tree; đánh giá mức ảnh hưởng thực tế |
| IaC/policy | Bucket công khai, role quyền `*`, vùng replication sai, không mã hóa theo yêu cầu | IaC scanner, policy-as-code và review diff |
| Data classification | PII đi từ raw sang mart/share, log hoặc fixture | Schema/tag/lineage policy checks; kiểm tra output |
| Permission regression | Quyền rộng hơn khi chạy job/dbt mới | Diff grants/RLS/masking, positive/negative test bằng role CI |
| CI supply chain | PR không tin cậy chạy với credential prod hoặc token ghi repo | Giới hạn permissions runner, tách trust boundary, pin/duyệt dependency CI |
| Artifact | Package/image chưa xác minh nguồn hoặc chứa secret | Scan image/artifact, provenance/hash hoặc chữ ký nếu có cơ chế hỗ trợ |

**SAST/SCA không thể bảo đảm “không có lỗ hổng” chỉ vì pass.** Cần phạm vi, rule set, kết quả theo version và chính sách xử lý findings. Kiểm tra quyền runtime có thể đòi hỏi staging environment hoặc sự hỗ trợ của platform; static analysis không đủ chứng minh truy cập đã bị chặn.

### 4.2. Bảo vệ bí mật và dữ liệu trong CI

Các nguyên tắc thiết kế runner:

1. **Không commit secrets** trong code, profile dbt, notebook, log hoặc fixture. Dùng secret manager hoặc cơ chế CI secret phù hợp, cấp đúng phạm vi và thời hạn.
2. Runner phục vụ PR không tin cậy nên có **token quyền tối thiểu**. Không cung cấp production database credentials cho mã PR tùy ý. Tách job không cần secret khỏi job integration có secret.
3. Ưu tiên **danh tính tạm thời/short-lived** và scoped credentials khi hạ tầng hỗ trợ, tránh key tồn tại vô hạn.
4. Không upload artifact chứa schema nhạy cảm, query literal có thông tin cá nhân, dữ liệu sản xuất, access token hoặc file profile có password.
5. Logs phải được redact; không bật `set -x` hoặc chế độ debug in toàn bộ environment khi có secret.
6. Giới hạn network egress của runner, nơi lưu cache và retention của artifacts theo chính sách.
7. Test dữ liệu dùng fixture tổng hợp/giả lập; nếu buộc dùng dữ liệu thực, cần phê duyệt, hạn chế quyền và bảo vệ môi trường.

Một điểm quan trọng đối với GitHub Actions hoặc nền tảng CI tương tự: workflow chạy mã từ PR bên ngoài có thể là **mã không tin cậy**. Không dùng cấu hình đặc quyền để checkout và thực thi mã PR cùng secret/credential có quyền ghi chỉ để chạy test. Cách phân quyền tùy provider, vì vậy phải kiểm tra ngữ nghĩa sự kiện và quyền token trong nền tảng cụ thể.

### 4.3. Kiểm tra PII và quyền sau biến đổi

Giả sử `bronze.orders` có `customer_email`, còn `mart.partner_daily_revenue` chỉ được chứa `report_date, partner_id, order_count, total_amount_usd`. Những kiểm tra có thể có:

- Contract mart xác định **allowlist field**; field mới ngoài danh sách yêu cầu duyệt.
- Policy-as-code cấm đưa cột có nhãn `PII` vào dataset chia sẻ công khai hoặc đối tác trừ khi được phê duyệt.
- Lineage từ raw sang mart được đối chiếu để phát hiện dữ liệu nhạy cảm đi vào output khác.
- Test quyền: principal BI chỉ đọc bảng/mart được phép, không đọc raw object storage, không xem hàng tenant khác.
- Kiểm IaC: bucket/role/endpoint không tạo đường direct file access vượt qua RLS hoặc masking.

**Chỉ gắn tag PII trong catalog không tạo ra enforcement.** CI phải kiểm được cấu hình engine, IAM, storage và các đường truy vấn có liên quan; với tính năng không thể kiểm tự động, đưa vào review bắt buộc kèm bằng chứng.

### 4.4. Phân loại findings để ra quyết định nhất quán

Một chính sách merge có thể dùng ba nhóm:

- **Block:** secret đang dùng trong diff, policy vượt quyền hoặc dữ liệu nhạy cảm bị công bố sai, contract breaking không có kế hoạch tương thích, test bắt buộc fail.
- **Needs approved exception:** finding có ảnh hưởng và kiểm soát bù trừ, phải có người phê duyệt, lý do, thời hạn và tracking; exception không được trở thành allowlist vĩnh viễn không rà soát.
- **Informational:** gợi ý cải thiện không thuộc merge gate hiện tại; vẫn có owner theo dõi.

Ngưỡng fail theo mức độ lỗ hổng, tính khai thác, môi trường triển khai và policy của tổ chức. Một dependency scan có thể có false positive; cần triage có chứng cứ thay vì tắt scanner cho toàn repository.

## 5. Thiết kế pipeline CI trước khi merge

Một quy trình tốt xác định rõ **khi nào kích hoạt, tài nguyên nào chạy, kết quả nào chặn merge và ai sở hữu lỗi**.

~~~mermaid
flowchart TD
    A["PR mở hoặc cập nhật commit"] --> B["Kiểm tra nguồn: lint, parse, format"]
    A --> C["Secret, SAST, SCA, IaC"]
    B --> D["Unit tests + fixture"]
    B --> E["Contract diff với baseline"]
    D --> F["Integration trên namespace CI"]
    E --> F
    C --> G{"Required checks đều đạt?"}
    F --> G
    G -->|Không| H["Block merge + gửi kết quả về PR"]
    G -->|Có| I["Review/approval theo policy"]
    I --> J["Cho phép merge"]
    J --> K["Triển khai/canary/monitor ở bước riêng"]
~~~

### 5.1. Mẫu cấu hình logic

Đây là cấu hình **mang tính diễn đạt**, không phải YAML chạy trực tiếp bởi GitHub Actions, GitLab CI, Jenkins hay một sản phẩm cụ thể. Runner thực tế cần ánh xạ các công việc sang cú pháp và command của dự án.

~~~yaml
# Pseudocode cấu hình CI; cần chuyển sang cú pháp CI thực tế.
trigger: pull_request_on_open_or_update

required_jobs:
  - static_and_unit
  - contracts
  - security
  - integration

jobs:
  static_and_unit:
    checks:
      - lint_python_sql_yaml
      - parse_dbt_and_dags
      - run_unit_tests_with_synthetic_fixtures

  contracts:
    needs: [static_and_unit]
    checks:
      - compare_candidate_to_approved_contract
      - inspect_downstream_consumer_impact
      - check_schema_semantics_and_classification

  security:
    checks:
      - secret_scan
      - source_and_dependency_scan
      - infrastructure_policy_scan
      - inspect_sensitive_columns_and_egress

  integration:
    needs: [static_and_unit, contracts]
    environment: isolated_ephemeral_ci
    checks:
      - build_selected_spark_and_dbt_assets
      - run_data_quality_and_permission_tests
      - verify_expected_output_from_fixtures
    cleanup: always

merge_policy:
  require_current_commit_checks: all_success
  require_approved_review: true
~~~

Một số test có thể chạy song song. Những job phụ thuộc môi trường integration phải chờ tài nguyên được tạo và đủ trạng thái sẵn sàng; teardown phải chạy cả khi build thất bại. Trong CI provider cụ thể, cần khai báo cơ chế cleanup/timeout/retention thực sự.

### 5.2. Lệnh minh họa khi project dùng Python và dbt

Các lệnh dưới đây chỉ là **ví dụ công việc**; giả sử runner đã cài dependency và có profile dbt phù hợp. Chọn lệnh tương ứng theo phiên bản project, adapter và điều kiện truy cập:

~~~bash
# Kiểm thử các hàm chuyển đổi đã được tách độc lập.
python -m pytest -q tests/unit

# Lấy dependency và kiểm tra cú pháp/khai báo project dbt.
dbt deps
dbt parse

# Khi đã có schema CI và dữ liệu fixture hợp lệ:
dbt build --select partner_daily_revenue --target ci
~~~

Nếu dùng `dbt build`, test chạy trên dữ liệu của target và có thể tạo/sửa đối tượng. **Không** trỏ `--target ci` vào môi trường production chỉ vì tên target là “ci”; phải xác minh profile/credential/schema thật.

Với lựa chọn chỉ chạy model thay đổi:

~~~bash
# Chỉ dùng nếu có manifest baseline chính xác ở ./baseline-state.
# Defer có thể đọc các asset upstream được tham chiếu ở môi trường khác;
# phải kiểm soát quyền và classification của dữ liệu upstream.
dbt build --select 'state:modified+' --state ./baseline-state --defer --target ci
~~~

Việc `state:modified+` có chọn đủ consumer chịu tác động hay không phụ thuộc graph dbt và phạm vi nguồn ngoài graph. Consumer là BI, ứng dụng ngoài hoặc một bảng được tạo bằng Spark không tự xuất hiện đủ trong dbt selection. Cần phối hợp catalog/contract registry để kiểm tác động rộng hơn.

### 5.3. Chọn ma trận chạy theo phạm vi thay đổi

| Loại PR | Những kiểm tra cần ưu tiên | Vì sao |
| --- | --- | --- |
| Sửa logic Spark transform | Unit + fixture biên, integration, schema output, regression quality | Có thể đổi giá trị hoặc hình dạng dữ liệu |
| Sửa model dbt | Parse/compile, build/test model liên quan, contract output, consumer impact | SQL có thể đúng cú pháp nhưng sai ngữ nghĩa |
| Sửa CDC/Kafka schema | Schema Registry compatibility, producer/consumer fixture, replay | Event schema thay đổi có thể phá consumer đang chạy |
| Sửa Airflow DAG | DAG import/structure, job identity, dependency, retry/idempotency và smoke | Chạy sai thứ tự/trigger tạo thiếu hoặc trùng dữ liệu |
| Sửa quyền IAM/catalog | IaC/policy scan, negative test truy cập, kiểm vùng/storage | Có thể mở đường bypass RLS/PII |
| Sửa tài liệu thuần túy | Kiểm tra nhẹ phù hợp và security diff theo policy | Không nhất thiết khởi chạy Spark cluster nếu không ảnh hưởng runtime |
| Nâng cấp runtime/package | Dependency/security scan, contract test, integration trên version mới | Hành vi adapter/library có thể thay đổi |

Không nên “skip mọi thứ” chỉ vì PR thay đổi số ít file. Kỹ thuật xác định thay đổi cần hiểu **tác động phụ thuộc**, ví dụ thay đổi macro dbt có thể ảnh hưởng hàng trăm model dù chỉ một file được sửa.

## 6. Làm cho CI có thể tin cậy và tái lập

### 6.1. Cô lập dữ liệu và tránh ảnh hưởng chéo

Tên schema CI nên xác định từ run/PR với quy tắc an toàn, giới hạn chiều dài và xử lý trùng. Không đặt tên phụ thuộc trực tiếp vào chuỗi không được xác thực rồi chèn vào SQL. Mỗi runner có credential chỉ truy cập tài nguyên của mình; không cho PR A đọc dữ liệu fixture hoặc artifact của PR B nếu không cần.

Với Spark, cần cố định hoặc công bố version Spark/Python/Java và dependency để giảm kết quả khác giữa máy local và runner. Với dbt, ghi rõ dbt Core/adapter/package versions và profile target. Với warehouse, giữ cấu hình compatibility và SQL dialect tương ứng nơi sẽ chạy thật.

### 6.2. Fixture phải đại diện và độc lập

Một bộ fixture có thể gồm:

- **Happy path:** các bản ghi hợp lệ theo nghiệp vụ.
- **Boundary:** số tiền 0, cuối tháng, giá trị decimal lớn trong phạm vi type, timezone.
- **Negative:** null ở cột required, khóa trùng, trạng thái ngoài enum hoặc thiếu FK.
- **Multi-tenant:** ít nhất hai tenant để kiểm bộ lọc và quyền.
- **Security:** cột PII giả lập và principal không được phép.
- **Temporal/streaming:** cùng event được replay, late-arrival, delete event và backfill.

Test nên chỉ rõ expected output, không dùng sản phẩm vừa tính làm “đáp án” cho chính nó. Khi fixture được sinh ngẫu nhiên, seed cố định và log seed để có thể tái hiện. Không lấy số liệu production như email hoặc token thật để tạo fixture.

### 6.3. Fail, flaky và skip phải có ngữ nghĩa

- **Failure xác định:** test chỉ ra sai lệch ổn định; cần sửa code/contract trước merge.
- **Flaky:** lúc pass lúc fail trên cùng commit/fixture; cần điều tra clock, race condition, phân vùng, network, resource hoặc assertion không xác định. Retry có thể hỗ trợ chẩn đoán, không nên âm thầm biến fail thành pass.
- **Skipped:** chỉ hợp lệ khi có lý do theo policy, ví dụ test backend không áp dụng với PR tài liệu. Các kiểm tra bắt buộc không được bị đánh dấu skip rồi vẫn được hiểu là success nếu policy yêu cầu kết quả chạy.
- **Infrastructure failure:** runner không tạo được schema CI, dependency registry lỗi, cluster không khởi động. Kết quả là **chưa xác minh**, không phải test chức năng pass.

Khi CI gặp lỗi hạ tầng, cần cơ chế retry có giới hạn và ghi rõ kết quả cuối. Tránh cho phép merge qua một cổng quan trọng chỉ vì dịch vụ test đang lỗi.

### 6.4. Artifact và khả năng truy vết

Mỗi lần CI nên lưu các thông tin không nhạy cảm cần thiết:

- PR/commit SHA, trạng thái job, thời điểm và version tool;
- Contract baseline/candidate và diff;
- Test summary, tên test lỗi, fixture version và log đã redact;
- Dữ liệu về coverage/policy findings theo mức độ;
- Manifest hoặc dependency graph đã kiểm (chỉ công bố phần được phép);
- ID môi trường CI tạm và kết quả cleanup;
- Link đến approval/exception khi có.

Artifact CI cần thời hạn lưu và quyền truy cập phù hợp; một báo cáo lỗi có thể chứa path nội bộ, SQL text hoặc mẫu dữ liệu nhạy cảm. Chỉ giữ nội dung tối thiểu có ích cho điều tra.

## 7. Kết hợp kiểm thử với đánh giá an toàn thay đổi

### 7.1. Trình tự gợi ý khi nhận một PR

1. **Nhận diện thay đổi:** code, schema, contract, IAM, pipeline scheduling, dependency hoặc data product mới.
2. **Xác định upstream/downstream:** dùng dbt graph, Spark source/sink, Airflow DAG, catalog và lineage; phân biệt dependency khai báo với quan sát runtime.
3. **Đánh giá độ rủi ro:** có làm thay đổi interface, số liệu kinh doanh, dữ liệu nhạy cảm, môi trường hoặc quyền không?
4. **Chọn test:** ít nhất bộ kiểm tra bắt buộc; bổ sung integration/negative tests cho luồng nguy cơ cao.
5. **Chạy kiểm tra:** cùng commit PR, runner/fixture/version đã công bố.
6. **Tổng hợp bằng chứng:** kết quả test, compatibility, security findings và những điểm **chưa xác minh**.
7. **Quyết định merge:** tất cả required checks pass, review/exception hợp lệ, chính sách branch protection được đáp ứng.
8. **Giám sát sau merge/triển khai:** canary, data quality, schema drift, freshness, job status, lineage và rollback khi cần.

Một code review tốt phải biết **ranh giới của bằng chứng**. Ví dụ test dbt CI trên 100 dòng giả lập không chứng minh toàn bộ partition sản xuất sẽ được xử lý trong thời gian cam kết.

### 7.2. Quy trình khi contract thay đổi có chủ đích

Nếu thay đổi là hợp lý nhưng phá consumer hiện có:

1. Xác định consumer và chủ sở hữu qua registry/catalog/lineage.
2. Đề xuất schema mới và version, lý do chuyển đổi, ngày bắt đầu và lộ trình deprecation.
3. Nếu được, duy trì giao diện cũ đồng thời phát giao diện mới trong giai đoạn chuyển tiếp.
4. Viết contract tests cho cả giao diện cũ và mới trong thời gian tồn tại song song.
5. Thu thập xác nhận consumer đã chuyển và kiểm lại sau deploy.
6. Chỉ bỏ giao diện cũ khi điều kiện hợp đồng được thỏa và các kiểm tra hậu triển khai đạt.

Việc được một reviewer đồng ý không thể thay thế tự động toàn bộ các phép kiểm compatibility và permission. Cần cả review có ngữ cảnh lẫn kết quả kỹ thuật.

### 7.3. Không phải vấn đề nào cũng cần chặn merge vô thời hạn

Một đội có thể áp dụng policy theo mức độ quan trọng:

- Test tính đúng của đường thanh toán/tổng doanh thu, data contract đã công bố và bảo mật nhạy cảm: **required**.
- Benchmark quy mô lớn, kiểm thử tải hàng giờ, kiểm kê production định kỳ: chạy ở môi trường chuyên dụng hoặc sau merge trước phát hành, có cổng tương ứng.
- Kiểm tra mang tính nâng cao như cảnh báo performance nhẹ: có thể cảnh báo thay vì block nếu không vượt SLO bắt buộc.

Cần ghi rõ **cổng nào là điều kiện merge**, cổng nào là điều kiện deploy và cổng nào chỉ giám sát. “Không chặn merge” không đồng nghĩa “không cần xử lý”.

## 8. Tình huống thực hành: đánh giá PR trên pipeline Spark + dbt

### 8.1. Đề bài

Một nhóm Data Engineering chạy:

~~~text
PostgreSQL public.orders
  -> Kafka CDC
  -> Lakehouse bronze.orders
  -> Spark silver.orders
  -> dbt mart.partner_daily_revenue
  -> BI đối tác
~~~

Contract của `silver.orders` phiên bản 1.0 quy định:

| Cột | Kiểu | Bắt buộc? | Ngữ nghĩa |
| --- | --- | --- | --- |
| `order_id` | BIGINT | Có | Khóa đơn hàng duy nhất sau dedup |
| `partner_id` | STRING | Có | Khóa đối tác, dùng làm ranh giới phân quyền |
| `amount_usd` | DECIMAL(12,2) | Có | Số tiền USD của đơn theo quy tắc đã duyệt |
| `order_ts` | TIMESTAMP | Có | Thời điểm đơn hàng theo quy ước đã công bố |

Nguồn raw còn có cột `customer_email` được phân loại PII, **không được phép xuất hiện trong mart chia sẻ cho đối tác**. Model dbt downstream tính:

~~~sql
SELECT
    CAST(order_ts AS DATE) AS report_date,
    partner_id,
    COUNT(*) AS order_count,
    SUM(amount_usd) AS total_amount_usd
FROM {{ ref('silver_orders') }}
GROUP BY 1, 2
~~~

Trong thực tế, cần đảm bảo cách `CAST` timestamp ra date phù hợp timezone nghiệp vụ; ở bài tập này tất cả timestamps đã được quy ước là UTC.

Dữ liệu fixture giả lập:

| order_id | partner_id | order_ts (UTC) | amount_usd |
| ---: | --- | --- | ---: |
| 101 | A | 2026-12-01 08:00 | 100.00 |
| 102 | A | 2026-12-01 09:00 | 200.00 |
| 103 | A | 2026-12-01 10:00 | 300.00 |
| 104 | B | 2026-12-01 08:30 | 80.00 |
| 105 | B | 2026-12-01 09:30 | 160.00 |
| 106 | B | 2026-12-01 11:30 | 200.00 |

PR `#218` đưa ra các thay đổi sau:

1. Spark bỏ cột `amount_usd`, tạo `gross_amount` kiểu STRING chứa các số tiền trên.
2. Spark thêm cột `campaign_code` kiểu STRING, nullable, mặc định null cho đơn cũ.
3. Một model mart dùng chung có thêm `customer_email` từ raw để “dễ debug”.
4. Cấu hình service identity dùng cho job analytics được đề xuất mở quyền đọc toàn bộ prefix chứa dữ liệu raw của mọi đối tác.
5. Tác giả chạy một unit test chỉ xác nhận `silver_orders.count() == 6`; test pass. Chưa có contract diff, security scan, integration test hoặc test quyền.

### 8.2. Yêu cầu

1. Phân loại mỗi thay đổi là tương thích, cần xem xét hay phá contract/bảo mật; giải thích bằng chứng.
2. Xác định tối thiểu ba **required checks** mà PR phải vượt trước merge.
3. Viết expected output của `mart.partner_daily_revenue` trên fixture theo từng đối tác ngày 01/12/2026, gồm `order_count` và `total_amount_usd`.
4. Nêu một test mà `count()==6` sẽ bỏ sót và một **negative security test** chứng minh principal đối tác A không đọc được raw của B.
5. Đề xuất sửa PR để duy trì tương thích, loại dữ liệu nhạy cảm và giới hạn đúng quyền.
6. Nêu hai điều mà CI trên fixture không thể chứng minh dứt điểm về hệ thống production.

### 8.3. Tự đối chiếu

**Phân loại:**

| Thay đổi | Đánh giá | Lý do |
| --- | --- | --- |
| Bỏ `amount_usd`, đổi tên/kiểu sang `gross_amount` STRING | **Block** theo contract hiện tại | dbt vẫn dùng `SUM(amount_usd)`; việc bỏ trường và đổi type phá consumer |
| Thêm `campaign_code` nullable | **Có thể tương thích**, phải kiểm | Consumer chọn cột rõ ràng thường không bị ảnh hưởng; kiểm schema strict, policy và downstream |
| Đưa `customer_email` vào mart dùng chung | **Block bảo mật** | PII được cấm theo quy định của data product |
| Mở quyền đọc toàn bộ raw prefix | **Block bảo mật** | Vi phạm least privilege, có thể bỏ qua lọc tenant ở engine |
| Chỉ kiểm `count()==6` | **Thiếu kiểm chứng** | Không phát hiện sai số tiền, sai partner, mất cột hoặc lộ email |

**Kết quả mong đợi trên dữ liệu phiên bản 1.0:**

| report_date (UTC) | partner_id | order_count | total_amount_usd |
| --- | --- | ---: | ---: |
| 2026-12-01 | A | 3 | 600.00 |
| 2026-12-01 | B | 3 | 440.00 |

Tổng cả hai đối tác là **6 đơn, 1040.00 USD** (một nghìn không trăm bốn mươi đô la Mỹ).

**Bộ kiểm tra cần thiết:**

- Contract checker so baseline v1.0 với candidate và chỉ rõ cột bị xóa/đổi type cùng consumer bị ảnh hưởng.
- Integration test trong schema CI build Spark → dbt, so expected count và tổng tiền như bảng trên.
- Security check phát hiện cột PII trong mart và quyền object storage quá rộng; dùng principal đối tác A thử truy cập raw B, kỳ vọng **bị từ chối**.
- Test riêng trường hợp `campaign_code = null` không làm mất bản ghi, hỏng serialization hoặc sai phép tính.

**Hướng sửa:** giữ `amount_usd` kiểu decimal cho consumer hiện tại; nếu cần tên mới thì thêm field/phiên bản mới có kế hoạch migration. Bỏ `customer_email` khỏi mart công bố; nếu cần debug PII thì có môi trường và quyền riêng được phê duyệt. Giới hạn IAM vào nguồn/đích đúng job, không mở toàn bộ raw prefix.

**Giới hạn CI:** fixture không chứng minh job Spark sản xuất chịu được tải, late events hoặc mọi giá trị dữ liệu thật; cũng không chứng minh object storage và các engine/BI ở production đã được triển khai đúng policy sau merge. Cần test và giám sát ở các cổng triển khai và runtime.

## 9. Checklist review một PR Data Engineering

Có thể dùng checklist ngắn sau trong template PR; mỗi ô phải gắn được kết quả test hoặc bằng chứng review:

- [ ] Thay đổi và phạm vi upstream/downstream đã được mô tả, kể cả job Spark, model dbt, bảng lakehouse và consumer ngoài dbt.
- [ ] SQL/Python/DAG/YAML parse/lint hợp lệ; không có lỗi dependency cơ bản.
- [ ] Unit tests kiểm logic và trường hợp biên; expected output độc lập với implementation.
- [ ] Integration/data tests trên namespace CI cô lập và dữ liệu giả lập đạt yêu cầu.
- [ ] Contract diff có baseline đáng tin; thay đổi breaking đã được xử lý/version hoặc đang bị chặn.
- [ ] Chất lượng dữ liệu kiểm null, uniqueness, relationships, nghiệp vụ, replay/idempotency khi phù hợp.
- [ ] Secret/SAST/dependency/IaC scanners chạy và findings được triage đúng chính sách.
- [ ] PII, row/column policies, service identity, object storage và export/region impacts được kiểm.
- [ ] Runner không dùng production secrets hoặc dữ liệu thật trái quy định; artifacts/log đã được bảo vệ.
- [ ] Required checks ứng với **commit hiện tại** đều success và review/approval theo quy trình đã đạt.
- [ ] Có kế hoạch rollout, quan sát runtime, alert và rollback cho thay đổi rủi ro.
- [ ] Ngoại lệ kiểm tra (nếu có) có owner, lý do, phạm vi, thời hạn và phê duyệt phù hợp.

## 10. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ chạy unit test và `dbt parse` rồi cho rằng dữ liệu đúng | Sai công thức hoặc schema vẫn lọt vào merge | Bổ sung contract, fixture và integration/data tests |
| So candidate contract với file cùng nhánh PR | Không nhận ra thay đổi phá baseline | So với contract/version đã duyệt, ghi commit/registry ID |
| Mọi thay đổi schema đều coi là an toàn nếu code compile | Consumer ngoài repo hoặc semantics có thể hỏng | Kiểm tác động và compatibility theo consumer |
| Chạy CI bằng quyền production rộng | Mã PR có thể đọc/sửa dữ liệu thật | Tách trust boundary, dùng scoped credential và namespace tạm |
| Dùng PII sản xuất làm test fixture | Tăng phạm vi rò rỉ qua runner/cache/log | Sinh fixture tổng hợp hoặc dùng dữ liệu được phê duyệt |
| Bỏ qua scan vì “chỉ đổi YAML” | IAM hoặc bucket policy bị mở quá mức | Chọn kiểm tra theo tác động, scan thay đổi cấu hình |
| Có security scan nhưng không review kết quả | Critical finding bị coi như thông báo | Gắn severity/policy với required status và exception có kiểm soát |
| Tắt failing test hoặc retry vô hạn để pass | Lỗi hoặc race bị che | Điều tra flaky, ghi lý do skip, chặn khi chưa xác minh |
| Test trên schema CI nhưng defer sang raw production không được phép | Đọc dữ liệu/PII ngoài phạm vi kiểm thử | Kiểm profile, state, quyền, nơi dữ liệu đi qua |
| Đánh đồng merge gate với bảo đảm production | Vấn đề tải, môi trường, dữ liệu thật xuất hiện sau deploy | Kết hợp canary, runtime tests, monitoring và rollback |
| Chỉ test positive quyền đọc | Không phát hiện quyền vượt tenant hoặc direct file bypass | Negative tests bằng principal đại diện và mọi đường truy cập |
| Đánh dấu success khi runner không lấy được baseline hoặc môi trường lỗi | “Pass” giả do check không chạy | Trả về trạng thái chưa xác minh và fail required gate theo policy |

## 11. Câu hỏi ôn tập

1. Vì sao CI trước merge cần đồng thời kiểm tra logic, contract và bảo mật?
2. Phân biệt `dbt parse`, `dbt compile`, `dbt test` và `dbt build`; lệnh nào chưa thể chứng minh số liệu kinh doanh đúng?
3. Tại sao test `COUNT(*) > 0` có thể pass khi dữ liệu downstream bị sai?
4. Producer đổi tên cột `amount_usd` thành `gross_amount`: cần kiểm loại consumer nào, với bằng chứng nào?
5. Khi nào thêm một nullable column có thể vẫn làm hỏng consumer?
6. Mức độ khác nhau giữa “contract schema compatible” và “data quality pass” là gì?
7. Vì sao CI trên PR không nên chạy mã không tin cậy với production credentials?
8. Kiểm thử nào có thể chứng minh principal đối tác A **không** đọc được raw data của B?
9. Khi runner không thể lấy baseline contract hoặc cluster integration lỗi, trạng thái merge gate nên được xử lý thế nào?
10. Một thay đổi làm job Spark idempotent trên fixture có thể vẫn gặp rủi ro nào trong streaming production?
11. Những kết quả nào nên được lưu làm CI artifact, và thông tin nào không được phép ghi vào artifacts?
12. Vì sao cần phân biệt cổng trước merge, cổng trước deploy và monitoring sau deploy?

**Ghi nhớ:** CI cho Data Engineering phải kiểm tra **hành vi biến đổi**, **lời hứa dữ liệu với consumer** và **ranh giới bảo mật** trước khi hợp nhất. Unit test, dbt/Spark integration, contract compatibility, security/policy scan và negative permission test tạo ra bằng chứng bổ sung cho nhau. Chỉ cho merge khi các required checks trên commit hiện tại đạt yêu cầu, đồng thời tiếp tục xác minh dữ liệu, lineage, chất lượng và quyền trong giai đoạn triển khai/vận hành.
