# Tổ chức model, source, seed, snapshot và cấu hình

Một dự án dbt cần nhiều hơn một thư mục chứa SQL. Nó cần phân biệt dữ liệu nguồn đã tồn tại, logic tạo mô hình phân tích, bảng tham chiếu được quản lý cùng mã nguồn và lịch sử trạng thái được ghi nhận qua các lần quan sát. Cấu hình phải gắn đúng tài nguyên, đúng môi trường và đúng trách nhiệm.

Tổ chức tốt giúp người đọc trả lời nhanh: bảng này lấy dữ liệu từ đâu, mỗi hàng có ý nghĩa gì, vì sao nó được lưu thành table hay view, dữ liệu tham chiếu nào đang được dùng và thay đổi nào cần chạy một bước riêng. Chia nhiều thư mục mà không có những hợp đồng đó chỉ làm dự án dài hơn.

Bài học xây dựng một dự án minh họa cho đơn hàng và lịch sử phân khúc khách hàng. Các đường dẫn, YAML, SQL và dữ liệu là ví dụ học tập, không phải những tệp đã được tạo hoặc các lệnh đã thực thi. Cú pháp snapshot minh họa dùng dạng SQL block cho môi trường hỗ trợ dạng khai báo đó; khi triển khai phải thống nhất phiên bản dbt, adapter và cách cấu hình snapshot của chính dự án.

## 1. Tài nguyên nào chịu trách nhiệm gì?

| Tài nguyên | Vai trò | Điều không tự phát sinh chỉ nhờ khai báo |
|---|---|---|
| Source | Đặt tên và metadata cho dữ liệu nguồn đã có thể truy cập | Không tự chạy ingestion, CDC hoặc tạo đủ dữ liệu nguồn |
| Model | Mô tả phép biến đổi và một đầu ra theo grain/hợp đồng | Không tự chọn đúng ngữ nghĩa metric hoặc sửa nguồn thiếu |
| Seed | Nạp một tập dữ liệu nhỏ được quản lý như mã nguồn | Không tự làm mapping đúng nghiệp vụ hoặc có lịch sử hiệu lực |
| Snapshot | Giữ những thay đổi trạng thái quan sát được theo chiến lược cấu hình | Không tự khôi phục mọi trạng thái từng tồn tại ở nguồn |
| Configuration | Điều khiển cách các tài nguyên được tìm, biên dịch và hiện thực | Không thay các ràng buộc dữ liệu, quyền thực tế hoặc giao thức công bố |

Kiểm tra, mô tả và metadata đi cùng các tài nguyên để giải thích và kiểm chứng hợp đồng. Chúng không phải phần trang trí thêm sau khi mọi SQL đã viết xong.

### 1.1. Khai báo tài nguyên khác với thực thi nó

Một source được khai báo không có nghĩa bảng nguồn đã được tạo. Một seed file có trong repository chưa có nghĩa relation seed đã được nạp vào target. Một file snapshot tồn tại không có nghĩa lịch sử đã được thu nhận đều đặn.

Người vận hành cần biết bước nào tạo hoặc cập nhật tài nguyên nào. Đồ thị phụ thuộc hỗ trợ thứ tự, nhưng một model tham chiếu tới seed/snapshot chưa tự bảo đảm chúng đã có đúng phiên bản dữ liệu trong mọi phạm vi lệnh được chọn.

### 1.2. Ranh giới logic khác ranh giới vật lý

Model có thể là view, table, incremental hoặc được nội tuyến theo khả năng và cấu hình. Một thư mục `intermediate` không bắt buộc mọi model trong đó phải có cùng materialization.

Source và model có thể cùng trỏ tới các relation trong một nền tảng, nhưng chúng khác trách nhiệm: source do một đường cấp dữ liệu cung cấp, model là đầu ra mà dự án biến đổi quản lý. Không khai báo cùng một relation vừa là nguồn tự có vừa là đầu ra tự tạo mà không hiểu vòng đời và phụ thuộc.

Một snapshot cũng tạo quan hệ lưu trữ, nhưng có vòng đời giữ lịch sử riêng. Không chuyển nó thành model table được thay toàn bộ mỗi lần chỉ vì cả hai cùng trả hàng SQL.

## 2. Hợp đồng của dự án minh họa

Dự án có tên `commerce_analytics`. Nguồn `checkout` đã được tải bằng một cơ chế ngoài phạm vi bài vào schema raw phù hợp môi trường. dbt có quyền đọc các relation nguồn đó.

Có hai luồng chức năng:

```text
Đơn hàng hiện tại:
    source orders_current
    -> staging chuẩn hóa status
    -> kết hợp seed mapping
    -> fact đơn hàng hiện tại
    -> metric PAID theo ngày tạo UTC

Hồ sơ khách hàng:
    source customers_current
    -> snapshot theo thay đổi được quan sát
    -> lịch sử để dùng ở các mô hình có hợp đồng thời gian phù hợp
```

Bài không tự join fact đơn hàng lịch sử vào snapshot khách hàng như thể snapshot đã có lịch sử nghiệp vụ đầy đủ. Muốn enrichment theo thời điểm, cần xác định loại thời gian và khoảng có thể sử dụng trước khi thêm quan hệ đó.

### 2.1. Năm hàng đơn hàng nguồn

Grain của `orders_current` là một hàng cho mỗi order ID trong nguồn checkout, đã có trạng thái hiện tại theo hợp đồng nguồn. Dữ liệu không phải log nhiều phiên bản và không có bản giao lặp trong fixture.

Tất cả ngày là ngày UTC năm 2026. Amount đã là kiểu số và dùng chung một đơn vị học tập, không chỉ định loại tiền.

| Order ID | Customer ID | Created date UTC | Raw status | Amount |
|---|---|---|---|---:|
| O1 | C1 | 2026-05-01 | ` paid ` | 100 |
| O2 | C1 | 2026-05-01 | `completed` | 80 |
| O3 | C2 | 2026-05-02 | `cancelled` | 50 |
| O4 | C2 | 2026-05-02 | `PAID` | 40 |
| O5 | C3 | 2026-05-02 | `created` | 30 |

Tổng amount nguồn là 300. Không gọi đây là doanh thu đã thu: mỗi hàng là ảnh trạng thái một đơn và không phải mọi trạng thái thuộc metric muốn tính.

Nguồn cho phép bỏ khoảng trắng hai đầu và đổi status ASCII sang hoa để tra mapping. Quy tắc này không tự áp dụng cho order ID hoặc customer ID.

### 2.2. Mapping trạng thái được quản lý bằng seed

| Source status đã chuẩn hóa | Canonical status | Include in paid metric |
|---|---|---|
| CREATED | CREATED | false |
| PAID | PAID | true |
| COMPLETED | PAID | true |
| CANCELLED | CANCELLED | false |

Mapping COMPLETED sang PAID là quyết định nghiệp vụ được cho trong bài, không phải quy tắc dùng chung cho mọi hệ thống. Một nguồn khác có cùng chuỗi COMPLETED có thể mang ý nghĩa khác.

Metric minh họa đếm đơn và cộng amount hiện tại của các đơn được mapping xác nhận thuộc tập PAID, nhóm theo ngày tạo UTC. Nó không tính số giao dịch, số khách hay số lần đổi trạng thái.

### 2.3. Hai lần quan sát khách hàng

Nhánh snapshot được quan sát lần đầu vào ngày 2026-05-03 UTC:

| Customer ID | Segment | Source updated at UTC |
|---|---|---|
| C1 | RETAIL | 2026-05-01 08:00:00 |
| C2 | SMB | 2026-05-01 09:00:00 |

Tới lần snapshot tiếp theo ngày 2026-05-05 UTC, nguồn cho thấy:

| Customer ID | Segment | Source updated at UTC |
|---|---|---|
| C1 | VIP | 2026-05-05 10:00:00 |
| C2 | SMB | 2026-05-01 09:00:00 |

Giả định timestamp nguồn tăng khi trạng thái cần theo dõi thay đổi, khóa khách hàng không null/không trùng và không có hard delete trong ví dụ này. C1 có thay đổi được quan sát, C2 không đổi.

Hai lần quan sát không chứng minh C1 chưa từng qua một phân khúc khác giữa hai lần chạy. Dữ kiện cũng không cung cấp một cột hiệu lực nghiệp vụ độc lập để giải thích mọi sự kiện đơn hàng quá khứ.

### 2.4. Đề tự thực hành

Hãy xác định tài nguyên nào nên là source, model, seed và snapshot; grain của từng đầu ra; và cấu hình nào thay đổi khi chuyển từ môi trường phát triển sang sản xuất.

Sau đó tính metric từ năm đơn hàng, xác định số phiên bản khách hàng được quan sát trong nhánh snapshot và giải thích những gì vẫn chưa thể kết luận về lịch sử nghiệp vụ. Phần ví dụ tiếp theo cung cấp một cấu trúc để tự đối chiếu.

## 3. Cấu trúc thư mục theo trách nhiệm

Một cây dự án minh họa:

```text
commerce_analytics/
    dbt_project.yml
    models/
        staging/
            checkout/
                _checkout__sources.yml
                _checkout__models.yml
                stg_checkout__orders.sql
        intermediate/
            int_orders__classified.sql
        marts/
            orders/
                fct_orders_current.sql
                mart_paid_orders_by_created_day.sql
                _orders__models.yml
    seeds/
        checkout_status_map.csv
        _checkout_status_map.yml
    snapshots/
        snp_checkout_customers.sql
    tests/
        assert_status_map_is_unambiguous.sql
        assert_orders_have_status_mapping.sql
    macros/
        README hoặc macro dự án khi thật sự cần
```

Tên các file YAML bắt đầu bằng `_` là quy ước sắp xếp của ví dụ, không tạo một loại tài nguyên đặc biệt. Tên file property có thể khác; nội dung YAML mới xác định nó mô tả source, model hay seed nào.

Thư mục `macros` không cần một macro giả chỉ để cây dự án trông đầy đủ. Nó chỉ là chỗ dành cho logic biên dịch được tái sử dụng có chủ đích. Ví dụ không tạo file README thật hoặc đọc bất kỳ tệp nào khác.

### 3.1. Tên file model và tên relation

Tên file model thường cung cấp tên tài nguyên được tham chiếu trong dự án. Relation vật lý còn có thể chịu cấu hình database/catalog, schema, alias và cơ chế đặt tên của adapter/dự án.

Không dùng một đường dẫn đầy đủ đến relation production trong mọi SQL nếu muốn dự án giải quyết phụ thuộc theo môi trường. Dùng `ref()` và `source()` cho đúng vai trò, rồi quản lý nơi hiện thực ở cấu hình phù hợp.

Tên có tiền tố nguồn như `stg_checkout__orders` giúp giảm mơ hồ nếu nhiều nguồn có bảng orders. Double underscore trong ví dụ là quy ước dễ đọc, không phải yêu cầu bắt buộc của dbt.

### 3.2. Không tạo vòng phụ thuộc giữa các lớp

Staging đọc source; intermediate đọc staging/seed theo thiết kế; mart đọc các model có hợp đồng. Không để staging đọc lại mart chỉ để lấy một cột tiện có sẵn, tạo vòng hoặc quan hệ ngược khó quản lý.

Nếu logic thật sự dùng chung, đưa nó về một node có grain rõ và để các bên cùng phụ thuộc. Không chuyển SQL sang macro chỉ để giấu một vòng dữ liệu; macro sinh SQL không làm quan hệ dữ liệu biến mất.

## 4. Cấu hình gốc trong dbt_project.yml

Ví dụ cấu hình cơ bản:

```yaml
name: commerce_analytics
version: '1.0.0'
config-version: 2
profile: commerce_analytics

model-paths: [models]
seed-paths: [seeds]
snapshot-paths: [snapshots]
test-paths: [tests]
macro-paths: [macros]

vars:
  checkout_source_schema: raw_checkout_dev

models:
  commerce_analytics:
    +materialized: view
    staging:
      +materialized: view
    intermediate:
      +materialized: view
    marts:
      +materialized: table

seeds:
  commerce_analytics:
    +schema: reference
```

`version: '1.0.0'` ở đây là phiên bản dự án minh họa, không phải tuyên bố phiên bản dbt cần cài. Phiên bản engine/adapter được quản lý theo môi trường thực hành riêng.

Các đường dẫn giúp tìm tài nguyên. Chúng không khiến mọi file trong mọi thư mục thành model. Seed CSV, snapshot block và model SQL vẫn có cách khai báo/chu kỳ chạy khác nhau.

### 4.1. Namespace cấu hình phải khớp tên dự án

Khóa `commerce_analytics` dưới `models` và `seeds` xác định phạm vi cấu hình cho các tài nguyên dự án này. Gõ nhầm tên có thể làm cấu hình không áp như người viết mong muốn.

Thư mục `marts` nằm dưới model path và được đặt materialization table trong ví dụ. Staging/intermediate dùng view để thuận tiện quan sát. Đây là lựa chọn minh họa, không phải quy tắc mọi dự án cần giữ.

Dấu `+` đánh dấu cấu hình trong cấu trúc phân cấp, giúp phân biệt với các mức tài nguyên/thư mục. Cần xem cấu hình hiệu lực thực tế sau khi dự án được phân tích, không chỉ nhìn một dòng mặc định trong file gốc.

### 4.2. Schema tùy chỉnh không luôn là tên schema cuối cùng

Cấu hình seed `+schema: reference` được đưa qua logic tạo schema của dự án. Với cơ chế đặt tên mặc định thường dùng, schema tùy chỉnh được kết hợp với target schema, giúp cô lập môi trường, thay vì chỉ dùng đúng chuỗi `reference`.

Ví dụ nếu target schema là `analytics_dev`, seed có thể được tạo trong `analytics_dev_reference` theo quy tắc mặc định đó. Nếu dự án thay macro tạo schema hoặc adapter có quy tắc riêng, cần kiểm tra relation thực tế được giải quyết.

Không cấp quyền hoặc viết đường dẫn downstream theo phỏng đoán chỉ từ chuỗi `reference`. Khi kiểm chứng, xác nhận database/catalog, schema và identifier cuối cùng của từng tài nguyên.
## 5. Khai báo source riêng với model biến đổi

### 5.1. Property file cho nguồn checkout

Ví dụ `models/staging/checkout/_checkout__sources.yml`:

```yaml
version: 2

sources:
  - name: checkout
    schema: "{{ var('checkout_source_schema') }}"
    description: Dữ liệu checkout đã được tải vào vùng raw của môi trường.
    tables:
      - name: orders_current
        description: Một hàng cho mỗi đơn hàng hiện tại theo hợp đồng nguồn.
      - name: customers_current
        description: Hồ sơ khách hàng hiện tại dùng làm đầu vào quan sát snapshot.
```

`checkout` là tên source logic trong dự án. `checkout_source_schema` là biến cấu hình trỏ tới schema nguồn; mặc định của ví dụ là raw_checkout_dev. Tên bảng logic trong ví dụ trùng identifier vật lý, nhưng hệ thống có thể cấu hình khác nếu cần và được quản lý rõ.

Property file nằm trong cây models để dễ gắn với staging của nguồn. Điều này không biến source thành một model do dbt tự tạo từ SQL. Các relation nguồn phải được ingestion hoặc một bên cấp dữ liệu tạo sẵn.

### 5.2. Source selection theo môi trường không tự đổi cùng target

Nếu chuyển target ghi sang sản xuất nhưng vẫn giữ biến source schema là raw_checkout_dev, model có thể đọc dữ liệu phát triển rồi ghi vào nơi sản xuất nếu quyền cho phép.

Vì vậy, kiểm chứng cả phía đọc và phía ghi. Không chỉ xác nhận target có tên `prod` rồi suy mọi source declaration, var, đường dẫn lưu trữ và quyền đã thay đúng.

Có thể cấp giá trị biến theo cấu hình triển khai được kiểm soát hoặc dùng một thiết kế ánh xạ môi trường phù hợp. Điều cần giữ là giá trị hiệu lực được biết và không bị suy từ một tên lịch chạy không có ràng buộc thực tế.

### 5.3. Staging đọc source bằng tên logic

Ví dụ `stg_checkout__orders.sql`:

```sql
SELECT
    'checkout' AS source_system,
    order_id,
    customer_id,
    order_created_date,
    raw_status,
    UPPER(TRIM(raw_status)) AS status_lookup_key,
    amount
FROM {{ source('checkout', 'orders_current') }}
```

Các cột ngày/amount đã có kiểu đúng theo fixture. Khi nguồn thật có chuỗi số hoặc timestamp, staging cần quy tắc parse, timezone và hồ sơ lỗi; bài không gán ngầm `CAST` nào có thể bỏ hoặc đổi dữ liệu sai.

Grain staging vẫn là một đơn hàng hiện tại trong input snapshot, vì source đã có grain đó. Không thêm một bước `ROW_NUMBER()` chỉ vì nghĩ mọi staging đều bắt buộc khử trùng.

Nếu source thực sự có nhiều lần giao hoặc nhiều version, cần sửa hợp đồng và xử lý tương ứng. Tên `orders_current` hoặc tiền tố staging không tự cưỡng chế uniqueness.

## 6. Seed quản lý mapping nhỏ cùng dự án

### 6.1. Nội dung CSV

Ví dụ `seeds/checkout_status_map.csv`:

```csv
source_status,canonical_status,include_in_paid_metric
CREATED,CREATED,false
PAID,PAID,true
COMPLETED,PAID,true
CANCELLED,CANCELLED,false
```

Seed này chỉ áp cho miền status của nguồn checkout. Nếu nhiều nguồn dùng chung một bảng, thêm source/domain vào grain và điều kiện join; không dùng code trần để đoán chung ý nghĩa.

Seed được nạp vào nền tảng đích trước khi model phụ thuộc sử dụng đúng phiên bản của nó. Một file CSV đã đổi nhưng relation seed còn bản cũ có thể làm model tiếp tục dùng mapping cũ.

Cần xác nhận kiểu cột khi seed được nạp. Ví dụ SQL phía sau giả định `include_in_paid_metric` là boolean thật, không phải chuỗi chưa được chuyển kiểu. Nếu adapter suy kiểu không phù hợp, khai báo kiểu cột bằng cơ chế cấu hình seed của môi trường đó và kiểm chứng schema hiệu lực.

### 6.2. Property file cho seed

Ví dụ `seeds/_checkout_status_map.yml`:

```yaml
version: 2

seeds:
  - name: checkout_status_map
    description: Mapping trạng thái checkout đã được review theo định nghĩa metric.
    columns:
      - name: source_status
        description: Mã nguồn sau UPPER và TRIM theo hợp đồng checkout.
      - name: canonical_status
        description: Trạng thái chuẩn dùng trong giao diện phân tích.
      - name: include_in_paid_metric
        description: Cờ boolean xác nhận đơn thuộc tập metric PAID của ví dụ.
```

Mô tả không tạo unique constraint. Cần kiểm tra source_status không null/không trùng, canonical status thuộc miền được chấp nhận và cờ boolean hợp lệ trước khi công bố model phụ thuộc.

Nếu cùng source_status có hai hàng khác nội dung, không chọn hàng đầu để tránh nhân fact. Phân giải mapping hoặc chặn phạm vi công bố; một seed nhỏ vẫn có thể gây lỗi lớn khi join vào nhiều fact.

### 6.3. Đổi seed là thay logic dữ liệu

Thay mapping COMPLETED không chỉ thay một nhãn trong repository. Nó có thể đổi count/sum các đơn được tính vào metric và làm các kỳ lịch sử được phân loại lại.

Cần có chủ nghiệp vụ review, version code và kế hoạch cập nhật các model đã materialize. Chạy lại một mart incremental chỉ đọc đơn mới có thể không sửa các đơn cũ đã được phân loại theo seed trước đó.

Nếu mapping cần hiệu lực theo ngày, seed có thể phải có thêm trường hiệu lực và hợp đồng temporal, hoặc chuyển sang một nguồn tham chiếu được quản lý phù hợp. Một file hiện tại overwritten không tự giữ lịch sử nguồn đầy đủ.

### 6.4. Dùng ref để tham chiếu seed

Ví dụ `int_orders__classified.sql`:

```sql
SELECT
    o.source_system,
    o.order_id,
    o.customer_id,
    o.order_created_date,
    o.amount,
    o.raw_status,
    o.status_lookup_key,
    m.canonical_status AS order_status,
    m.include_in_paid_metric,
    CASE
        WHEN m.source_status IS NULL THEN 'MISSING'
        ELSE 'MATCHED'
    END AS status_mapping_state
FROM {{ ref('stg_checkout__orders') }} o
LEFT JOIN {{ ref('checkout_status_map') }} m
    ON o.status_lookup_key = m.source_status
```

`ref()` ở đây có thể trỏ tới seed, không chỉ model SQL. Nó giúp giải quyết relation theo cấu hình và biểu diễn phụ thuộc vào tài nguyên seed.

LEFT JOIN giữ đơn chưa mapping để kiểm chứng. Không đổi cờ thiếu thành false một cách mặc định rồi làm người dùng nghĩ nguồn đã xác nhận đơn không thuộc PAID. MISSING là một vấn đề cần xử lý, khác một mapping hợp lệ có cờ false.

Trong fixture, bốn code đều được ánh xạ nên năm đơn có status_mapping_state MATCHED. Với dữ liệu khác, phép aggregate chỉ lọc true có thể không nhìn thấy các đơn chưa mapping; cổng chất lượng phải kiểm soát điều đó theo hợp đồng công bố.

## 7. Model phục vụ có grain và contract riêng

### 7.1. Fact đơn hàng hiện tại

Ví dụ `fct_orders_current.sql`:

```sql
SELECT
    source_system,
    order_id,
    customer_id,
    order_created_date,
    order_status,
    amount,
    include_in_paid_metric,
    status_mapping_state
FROM {{ ref('int_orders__classified') }}
```

Model này cung cấp tên và tập cột công khai cho consumer. Nó không loại CANCELLED hoặc CREATED để các metric khác vẫn có thể dùng toàn bộ current-state fact theo hợp đồng.

Năm hàng phải còn nguyên sau join vì seed có một mapping cho mỗi source status. Nếu đầu ra có nhiều hơn năm hàng, cần xem cardinality và key nguồn trước khi dùng DISTINCT để ép count về đúng.

Một projection ngắn vẫn có thể là giao diện ổn định đáng giữ. Nhưng không bắt buộc materialize nó thành bản sao thứ hai nếu một view đáp ứng nhu cầu; quyết định đó thuộc cấu hình và điều kiện phục vụ.

### 7.2. Property file mô tả model

Ví dụ `_orders__models.yml`:

```yaml
version: 2

models:
  - name: fct_orders_current
    description: Một hàng cho mỗi đơn checkout hiện tại trong phạm vi đầu vào đã chốt.
    columns:
      - name: order_id
        description: Khóa đơn trong namespace source_system.
      - name: order_created_date
        description: Ngày tạo đơn theo UTC, dùng để nhóm metric của bài.
      - name: order_status
        description: Trạng thái chuẩn từ seed mapping đã được áp dụng.
      - name: amount
        description: Giá trị hiện tại của đơn trong đơn vị chung của fixture.
      - name: status_mapping_state
        description: Phân biệt mapping đã tìm được với giá trị nguồn chưa ánh xạ.
  - name: mart_paid_orders_by_created_day
    description: Count và amount của các đơn thuộc tập PAID, nhóm ngày tạo UTC.
```

Các mục `models` trong property file tham chiếu model đã khai báo qua SQL. Chúng không tạo một model biến đổi thứ hai chỉ vì tên xuất hiện thêm trong YAML.

Cùng một mô tả có thể đi kèm kiểm tra/cấu hình theo cú pháp của phiên bản dự án. Nên tránh khai báo nhiều nguồn cấu hình trùng lặp mà không rõ chỗ nào là chủ. Kiểm tra cấu hình đã được resolve sau khi đổi cấu trúc property file.

### 7.3. Mart theo ngày tạo

Ví dụ `mart_paid_orders_by_created_day.sql`:

```sql
SELECT
    order_created_date,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_order_amount
FROM {{ ref('fct_orders_current') }}
WHERE include_in_paid_metric = TRUE
GROUP BY order_created_date
```

Theo cấu hình gốc, các model trong marts được materialize thành table trong ví dụ. Query vẫn cần snapshot input và mapping đúng phiên bản nếu muốn tái lập kết quả; materialization table không tự chốt mọi phụ thuộc trên toàn dự án.

Tự đối chiếu:

| Ngày tạo UTC | Order thuộc metric | Count | Amount sum |
|---|---|---:|---:|
| 2026-05-01 | O1, O2 | 2 | 180 |
| 2026-05-02 | O4 | 1 | 40 |

Tổng là ba đơn và amount 220. Current fact vẫn có năm đơn với tổng amount 300. Hai số khác nhau vì metric chỉ chọn một tập trạng thái, không phải vì model làm mất hàng.

O3 CANCELLED/50 và O5 CREATED/30 được giữ trong fact nhưng không góp vào metric. Đó là các quyết định khác với một giá trị status không mapping được.

## 8. Snapshot tổ chức lịch sử quan sát

### 8.1. Chọn key và chiến lược theo hợp đồng nguồn

Nhánh khách hàng dùng key customer_id và một timestamp nguồn tăng khi thay đổi cần theo dõi xảy ra. Đây là điều kiện để minh họa chiến lược timestamp.

Nếu source_updated_at không đổi khi segment đổi, một chiến lược dựa vào timestamp có thể không phát hiện thay đổi đó. Nếu key null/trùng, snapshot cũng không thể tự tạo một lịch sử thực thể đáng tin cậy chỉ từ cấu hình unique_key.

Không chọn thời gian chạy job thay source_updated_at cho mọi hàng rồi coi là cách phát hiện thay đổi nguồn tương đương. Nó có thể làm các hàng không đổi trông như đã đổi, hoặc làm mất ý nghĩa các mốc nguồn cần giữ.

### 8.2. Ví dụ snapshot SQL block

Ví dụ `snapshots/snp_checkout_customers.sql` cho môi trường hỗ trợ cách khai báo này:

```sql
{% snapshot snp_checkout_customers %}

{{
    config(
        target_schema=target.schema ~ '_history',
        unique_key='customer_id',
        strategy='timestamp',
        updated_at='source_updated_at'
    )
}}

SELECT
    customer_id,
    segment,
    source_updated_at
FROM {{ source('checkout', 'customers_current') }}

{% endsnapshot %}
```

`target.schema ~ '_history'` là biểu thức minh họa chọn schema lịch sử tách theo target trong cấu hình này. Cần xác nhận tên relation và quyền thực tế sau khi dự án xử lý cấu hình, đặc biệt nếu dùng một dạng khai báo snapshot hoặc quy tắc tạo schema khác.

Ví dụ không khai báo xử lý hard delete và không có hard delete trong fixture. Không từ đó suy rằng hàng biến mất khỏi nguồn luôn được đóng lịch sử đúng ý trong mọi cấu hình. Khi có yêu cầu xóa, chọn hành vi được phiên bản/runtime hỗ trợ và kiểm chứng riêng.

### 8.3. Snapshot không phải bảng được ghi đè toàn bộ

Lần đầu, snapshot ghi nhận C1 RETAIL và C2 SMB đang thấy. Lần sau, C1 đổi thành VIP với source timestamp mới; cơ chế snapshot theo cấu hình giữ lịch sử của C1 thay vì chỉ ghi đè segment RETAIL.

C2 không đổi nên không cần một phiên bản nghiệp vụ mới chỉ vì job được chạy lần nữa. Sau hai lần quan sát của fixture, mong đợi ba hàng phiên bản được giữ: hai cho C1 và một cho C2, với trạng thái hiện hành phù hợp.

Cách đặt tên các cột metadata và cách tính giá trị khoảng trong relation snapshot cần theo chiến lược/cấu hình của dự án. Các cột như dbt_valid_from/dbt_valid_to khi có không được tự diễn giải là thời gian hiệu lực nghiệp vụ độc lập mà nguồn chưa cung cấp.

Đặc biệt, lần quan sát đầu vào 03-05 đang thấy một trạng thái có source_updated_at từ 01-05. Điều đó không tái tạo mọi trạng thái khách hàng trước lần quan sát đầu. Lịch sử đã bị nguồn overwritten trước khi snapshot bắt đầu có thể không còn để thu lại.

### 8.4. Snapshot và dimension phân tích là hai bước có thể khác nhau

Snapshot lưu bằng chứng thay đổi được quan sát theo cơ chế của nó. Một dimension phục vụ có thể cần chọn trường, quản lý surrogate key, unknown member và xác định thời gian join với fact.

Model downstream có thể dùng `ref('snp_checkout_customers')` khi tài nguyên được khai báo và quan hệ đã được tạo đúng. Tuy nhiên, không tự join một đơn tạo ngày 01-05 vào snapshot thu từ 03-05 rồi tuyên bố đã có segment nghiệp vụ tại ngày tạo.

Cần biết câu hỏi đang là trạng thái nguồn được quan sát, bản phân loại hiện tại hay hiệu lực nghiệp vụ tại một mốc. Nếu cần mốc chưa có trong dữ liệu, ghi rõ giới hạn thay vì điền một segment cho đủ tỷ lệ khớp.
## 9. Cấu hình có nhiều nơi khai báo, nhưng cần một ý định rõ

### 9.1. Phạm vi rộng và ngoại lệ cục bộ

Có thể đặt mặc định theo dự án/thư mục trong dbt_project.yml, thuộc tính/cấu hình cho một tài nguyên trong property file và cấu hình cục bộ trong SQL theo cách tài nguyên hỗ trợ.

Đối với cấu hình model thông dụng, cấu hình cục bộ trong model có thể ghi đè các mức mặc định của tài nguyên; cấu hình tài nguyên trong property file cụ thể hơn mặc định trong project. Cần hiểu quy tắc hiệu lực của loại cấu hình và phiên bản dự án, nhất là khi liên quan package hoặc các giá trị có hành vi merge.

Không coi mọi cấu hình là một chuỗi chuỗi ký tự “dòng cuối thắng”. Một số metadata/cấu hình có cách kết hợp riêng; cần kiểm tra kết quả đã resolve thay vì đoán chỉ từ thứ tự file trên đĩa.

### 9.2. Ví dụ ngoại lệ materialization

Nếu một model trong marts cần là view thay vì mặc định table, SQL của chính model có thể có cấu hình:

```sql
{{ config(materialized='view') }}

SELECT ...
FROM {{ ref('int_orders__classified') }}
```

Đây là ví dụ ngoại lệ độc lập, không phải yêu cầu thêm vào mọi model đã viết ở trên. Nếu áp dụng nó, kiểm chứng materialization hiệu lực và lý do ngoại lệ, thay vì tiếp tục cho rằng toàn bộ marts là table theo một dòng cấu hình gốc.

Không lặp một cấu hình giống nhau trong ba nơi chỉ để chắc chắn nó được áp. Dư thừa có thể làm người sau sửa một chỗ rồi tưởng hành vi đã đổi, trong khi một override ở chỗ khác vẫn còn hiệu lực.

### 9.3. Description và configuration khác nhau

`description` giải thích tài nguyên hoặc cột. Một description nói “order_id duy nhất” không tạo kiểm tra uniqueness, càng không mặc định tạo database constraint.

Tương tự, thư mục `marts`, tag hoặc tên model có thể giúp tổ chức/chọn tài nguyên nhưng không tự tạo quality gate, quyền đọc hoặc giới hạn tài nguyên. Những hành vi đó cần cấu hình/thực thi và cơ chế nền tảng tương ứng.

Một property file có thể chứa cả mô tả, kiểm tra và cấu hình theo khả năng phiên bản dự án. Người review cần xem từng phần thực hiện việc gì, không gọi mọi YAML là “schema được database cưỡng chế”.

### 9.4. Các trường version không có cùng vai trò

Trong ví dụ có ít nhất ba khái niệm dễ bị nhầm:

```text
version: 2 trong property YAML:
    định dạng khai báo property của ví dụ.

version: '1.0.0' trong dbt_project.yml:
    phiên bản dự án được ghi ở cấu hình minh họa.

Phiên bản dbt/adapter/runtime:
    xác định khả năng thực thi và cú pháp môi trường đang hỗ trợ.
```

Thay số version của một property file không nâng cấp engine. Thay version dự án cũng không tự thay metric hoặc chuyển toàn bộ cấu trúc state/snapshot theo một quy tắc nghiệp vụ.

Khi cần thay định nghĩa model có consumer sử dụng, giữ quy trình review, tương thích/công bố và lịch sử mã nguồn phù hợp; không dùng một con số version không được điều phối thay các trách nhiệm đó.

## 10. Kết nối, target và môi trường

### 10.1. Project trỏ tới một cấu hình kết nối phù hợp

`profile: commerce_analytics` trong ví dụ xác định tên profile được môi trường chạy sử dụng theo cơ chế kết nối của nó. Chi tiết adapter, endpoint, database/catalog, schema, credential và target cần được cung cấp ở đúng nơi mà môi trường hỗ trợ.

Bài không đưa một profile giả có `type` hoặc trường kết nối chưa thuộc một adapter xác định. Khi thực hành, dùng cấu hình đúng nền tảng và kiểm chứng kết nối, quyền cùng relation được giải quyết.

Không lưu mật khẩu, token hoặc private key vào model/seed/property file trong repository. Có thể tham chiếu bí mật bằng cơ chế quản lý của môi trường, nhưng phải bảo đảm log/compiled output không làm lộ chúng qua cách sử dụng không phù hợp.

### 10.2. Cô lập nơi đọc và nơi ghi

Một bảng cấu hình kiểm chứng có thể gồm:

| Thành phần | Môi trường phát triển minh họa | Sản xuất cần được xác nhận riêng |
|---|---|---|
| Target model schema | analytics_dev | Schema sản xuất được cấp đúng quyền |
| Source schema var | raw_checkout_dev | Giá trị nguồn sản xuất có thẩm quyền |
| Seed schema | Theo target và quy tắc reference | Theo target cùng cơ chế đặt tên đã kiểm chứng |
| Snapshot schema | Theo biểu thức target.schema và hậu tố history của ví dụ | Nơi giữ lịch sử sản xuất được cấu hình rõ |
| Credential | Định danh workload phát triển | Định danh/quyền đúng phạm vi sản xuất |

Tên target `dev` không phải hàng rào quyền nếu credential vẫn được phép sửa production. Tương tự, một view trong schema phát triển có thể đọc nguồn sản xuất nếu source var hoặc quyền được đặt như vậy; cần quyết định có cho phép hay không theo mô hình dữ liệu của môi trường.

Có thể cho phép dev đọc một nguồn đã được giảm nhạy cảm hoặc một snapshot có phạm vi. Nếu dùng dữ liệu thật, quyền và vòng đời của các bản sao candidate cần phù hợp mức nhạy cảm; tên schema không làm dữ liệu tự được bảo vệ.

### 10.3. Var dùng cho tham số có hợp đồng

Biến `checkout_source_schema` giúp tránh lặp đường dẫn nguồn trong nhiều SQL. Nhưng một tham số làm đổi cách đọc cũng cần chủ sở hữu và phạm vi cho phép.

Không truyền tùy ý mọi tên relation hoặc biểu thức SQL từ nguồn không được kiểm soát vào Jinja. Giữ cấu hình triển khai có thể review, quyền tối thiểu và kiểm chứng tên relation cuối để tránh chạy đúng cú pháp nhưng sai phạm vi dữ liệu.

Tham số metric, ngày chốt hoặc reference version nếu có cũng cần được ghi cùng manifest/run metadata để tái lập. Một giá trị mặc định trong project không chứng minh lần chạy đã dùng nó nếu môi trường có override.

## 11. Kiểm chứng tài nguyên trước khi cho consumer dùng

### 11.1. Kiểm tra seed trước join

Ví dụ `tests/assert_status_map_is_unambiguous.sql`:

```sql
SELECT
    source_status,
    COUNT(*) AS row_count
FROM {{ ref('checkout_status_map') }}
GROUP BY source_status
HAVING source_status IS NULL
    OR COUNT(*) > 1
```

Seed của bài phải có key không null và một hàng cho mỗi source status. Kể cả hai hàng trùng hệt nhau cũng có thể nhân fact trong một join trực tiếp nên cần được xử lý trước khi công bố.

Kiểm tra này chưa bao phủ mọi điều kiện payload: còn cần canonical status hợp lệ và cờ metric đúng kiểu/không null. Một query không trả hàng vi phạm chỉ chứng minh những điều kiện đã được viết trong nó.

### 11.2. Kiểm tra fact chưa ánh xạ

Ví dụ `tests/assert_orders_have_status_mapping.sql`:

```sql
SELECT
    source_system,
    order_id,
    status_lookup_key,
    status_mapping_state
FROM {{ ref('int_orders__classified') }}
WHERE status_mapping_state <> 'MATCHED'
   OR order_status IS NULL
   OR include_in_paid_metric IS NULL
```

Với fixture, query không có hàng vi phạm. Nếu xuất hiện code mới không có seed mapping, giữ raw/status lookup key và không tự gán false để khiến test qua.

Một test có thể được cấu hình như lỗi chặn hoặc cảnh báo theo hợp đồng dự án. Workflow phải thực sự đánh giá kết quả và dừng/chặn công bố khi điều kiện bắt buộc không đạt. Chỉ tạo file test chưa chứng minh cổng này đã hoạt động.

### 11.3. Kiểm tra model và snapshot ở đúng grain

Current fact cần duy nhất theo source/order, không bị tăng số hàng qua join, và giữ đúng năm fact trong fixture. Mart cần hai nhóm ngày với các count/sum đã định nghĩa.

Nguồn snapshot cần customer ID không null/không trùng và timestamp phù hợp chiến lược. Relation snapshot có thể chứa nhiều hàng C1 qua lịch sử nên không đặt test customer_id duy nhất lên toàn bộ lịch sử rồi coi các phiên bản hợp lệ là lỗi.

Muốn kiểm tra trạng thái hiện hành trong snapshot, phải dùng đúng biểu diễn khoảng hiện hành của cấu hình đang áp dụng. Không hard-code một điều kiện current-row khác với sentinel hoặc metadata mà dự án đã cấu hình.

Các expected ba phiên bản khách hàng sau hai lần quan sát chỉ thuộc fixture. Trong hệ thống thật, count phụ thuộc lịch sử nguồn và lịch chạy; cần các invariant phù hợp thay vì áp con số cố định đó cho mọi lần snapshot.

### 11.4. Kiểm tra hậu quả của cấu hình

Ngoài dữ liệu, có thể kiểm chứng:

```text
source() đã resolve đúng source schema/topic relation của môi trường chưa?
ref() của seed có trỏ đúng bản đã nạp không?
model ngoại lệ có materialization đúng không?
snapshot có ghi đúng schema lịch sử và key/strategy mong muốn không?
workload phát triển có thể ghi ngoài phạm vi được cấp không?
```

Đây là tiêu chí để triển khai kiểm chứng trong môi trường thực hành. Bài không báo cáo các SQL, lệnh hoặc kiểm tra trên đã được chạy.

## 12. Chu kỳ thực thi và đồ thị phụ thuộc

### 12.1. Phân biệt các nhóm công việc

Có thể xem các nhóm thao tác ở mức khái niệm:

- Nạp seed để relation mapping phản ánh file được review.
- Chạy snapshot để ghi nhận trạng thái nguồn tại lần quan sát theo cấu hình.
- Chạy model để tạo/cập nhật staging, intermediate và serving.
- Chạy kiểm tra để đánh giá các điều kiện của tài nguyên đã có.
- Kiểm chứng và công bố để consumer dùng bản được xác nhận.

Một lệnh chỉ thực thi model không tự chạy mọi chu kỳ lịch sử snapshot hoặc bảo đảm relation seed đã khớp file mới nhất. Một lần test trên seed cũ cũng không chứng minh CSV mới sẽ được nạp đúng kiểu.

### 12.2. Các lệnh minh họa không phải một release tự động đầy đủ

Trong một môi trường phát triển đã có profile/adapter và source hợp lệ, một trình tự minh họa cho nhánh đơn hàng có thể là:

```shell
dbt seed --select checkout_status_map
dbt test --select assert_status_map_is_unambiguous
dbt run --select +mart_paid_orders_by_created_day
dbt test --select assert_orders_have_status_mapping
```

Ký hiệu `+` phía trước selector model thể hiện chọn cả các phụ thuộc phía trước theo cú pháp chọn tài nguyên. Phạm vi `run` vẫn là thực thi model; không từ việc một seed nằm trong đồ thị suy rằng mọi thao tác seed/snapshot khác đều đã được thực thi đúng như một workflow hoàn chỉnh.

Các lệnh trên được đưa như các bước riêng để giải thích. Người điều phối phải kiểm tra kết quả từng bước và ngừng bước phụ thuộc nếu điều kiện bắt buộc thất bại. Không ghép một chuỗi bỏ qua mã lỗi rồi báo mart đã qua quality gate.

Nhánh khách hàng có bước snapshot riêng, ví dụ:

```shell
dbt snapshot --select snp_checkout_customers
```

Lịch chạy nhánh này quyết định khi nào trạng thái được quan sát. Chạy model mart không tự thay một lần snapshot bị bỏ lỡ trong quá khứ.

Công cụ có thể cung cấp cách chạy kết hợp các tài nguyên theo selection/configuration. Dù chọn cách điều phối nào, vẫn cần xác nhận tài nguyên nào đã được tạo/cập nhật, bộ dữ liệu nào được dùng và kết quả test/công bố nào được bảo vệ.

### 12.3. Đồ thị dữ liệu của ví dụ

```mermaid
flowchart LR
    A[source checkout.orders_current] --> B[stg_checkout__orders]
    C[seed checkout_status_map] --> D[int_orders__classified]
    B --> D
    D --> E[fct_orders_current]
    E --> F[mart_paid_orders_by_created_day]
    G[source checkout.customers_current] --> H[snp_checkout_customers]
```

Hai nhánh cùng dự án nhưng không tự có quan hệ dữ liệu giữa H và F. Nếu sau này thêm enrichment, phải biểu diễn phụ thuộc và thiết kế ngữ nghĩa thời gian cho quan hệ đó.

Một sơ đồ DAG chỉ thể hiện quan hệ đã được khai báo/thu thập. Tên bảng hard-code trong một công việc ngoài dự án hoặc dashboard có thể không tự nằm trong cùng đồ thị. Giữ contract và kiểm tra consumer quan trọng khi thay tài nguyên.

## 13. Vòng đời nâng cấp và công bố

### 13.1. Sửa model khác sửa seed hoặc snapshot

Sửa tên cột staging có thể làm model downstream không còn biên dịch hoặc chạy được. Sửa seed có thể đổi phân loại của các fact cũ mà SQL không đổi. Sửa unique key/strategy của snapshot có thể làm cách tạo lịch sử khác hẳn dù query SELECT vẫn tương tự.

Mỗi thay đổi cần mô tả loại tác động, input/ref version và phạm vi tính lại. Không coi mọi diff trong repository là một lần chạy lại model thông thường không ảnh hưởng lịch sử.

Đổi tên tài nguyên cũng cần kiểm tra consumer và quan hệ vật lý cũ. Không mặc định relation cũ được dọn đúng mọi trường hợp chỉ vì file đã đổi tên. Snapshot chứa lịch sử đặc biệt cần kế hoạch di chuyển/bảo toàn, không bỏ nó rồi bắt đầu lại mà vẫn gọi là toàn bộ lịch sử.

### 13.2. Candidate và dữ liệu đang phục vụ

Nếu model được ghi trực tiếp vào relation consumer đang đọc, test chạy sau đó không tự rollback mọi tác động hay thu hồi những lần đọc đã xảy ra. Khi cần chỉ phục vụ dữ liệu đạt kiểm tra, tạo candidate hoặc một ranh giới công bố thích hợp với nền tảng.

Có thể dùng schema/snapshot riêng để review, kiểm chứng grain, metric và relation names trước khi chuyển tham chiếu phục vụ. Giao thức chuyển cần được điều phối với writer khác, không để một job cũ ghi lại mapping hoặc candidate cũ sau bản mới.

Một run được đánh dấu thành công cần gắn với input coverage, logic/seed/reference version và publication reference. Không chỉ ghi giờ job kết thúc rồi coi đó là bằng chứng mọi nguồn, snapshot và mart đều mới tương ứng.

### 13.3. Tái lập kết quả và giữ lịch sử

Replay model đơn hàng với cùng source snapshot, cùng CSV mapping và cùng logic nhằm tái tạo hai dòng metric 180 và 40. Nếu đổi mapping hoặc đọc orders_current ở một thời điểm khác, cùng câu SQL có thể cho kết quả khác hợp lệ theo đầu vào mới.

Nhánh snapshot không thể tái lập lịch sử chưa từng quan sát chỉ bằng cách chạy hôm nay nhiều lần. Cần dữ liệu nguồn lịch sử hoặc một log đủ để tái dựng nếu yêu cầu vượt những trạng thái đã thu được.

Các artifact như metadata dự án và kết quả chạy hữu ích để biết cấu hình/phụ thuộc/thao tác đã dùng. Chúng không tự chứa một bản sao đầy đủ của source và mọi seed relation/reference cần cho việc tái lập.
## 14. Bài tập củng cố

Dùng đúng năm đơn hàng, seed mapping và hai lần quan sát khách hàng của ví dụ. Các tình huống bổ sung là độc lập; không tự thêm dữ liệu vào metric 220 hoặc lịch sử snapshot chính.

### Bài 1: Chọn tài nguyên

Phân loại những thành phần sau: bảng orders_current đã do ingestion tạo; SQL chuẩn hóa status; CSV mapping; SQL tổng hợp theo ngày; cơ chế giữ thay đổi khách hàng qua các lần quan sát; file đặt mặc định materialization theo thư mục. Vì sao chỉ đưa mọi thứ vào models không làm chúng có cùng vòng đời?

### Bài 2: Source và môi trường

Project dùng target schema sản xuất nhưng biến checkout_source_schema vẫn bằng raw_checkout_dev. Có thể kết luận source cũng đã chuyển sang sản xuất chỉ từ tên target không? Cần kiểm chứng những relation và quyền nào trước khi chạy?

### Bài 3: Seed và cardinality

Nếu seed có hai hàng PAID giống nhau, join trực tiếp có thể làm gì với O1/O4? Nếu hai hàng PAID khác nội dung, dùng DISTINCT hoặc chọn dòng đầu có giải quyết đúng không? Nêu điều kiện cần xác nhận trước khi làm giàu fact.

### Bài 4: Metric và phần không tham gia

Tính số hàng và tổng amount của fact hiện tại, rồi tính hai dòng mart. Vì sao không loại O3/O5 ở staging chỉ để mọi bảng đều có amount 220? Cờ false có khác một mã chưa tìm được mapping không?

### Bài 5: Cấu hình mặc định và ngoại lệ

Marts được đặt table trong dbt_project.yml nhưng một model có config cục bộ materialized view. Khi review, nên xác nhận điều gì thay vì chỉ nhìn mặc định gốc? Description ghi order ID duy nhất có tự tạo test hoặc unique constraint không?

### Bài 6: Snapshot đúng grain

Sau hai lần quan sát đã cho, C1/C2 có bao nhiêu phiên bản được giữ theo hợp đồng fixture? Vì sao đặt customer ID duy nhất lên toàn relation snapshot là sai? Nếu source updated timestamp không đổi khi segment đổi, điều kiện nào của chiến lược minh họa không còn thỏa?

### Bài 7: Lịch sử chưa quan sát

Có thể từ snapshot bắt đầu ngày 03-05 khẳng định phân khúc nghiệp vụ của mọi đơn tạo ngày 01-05 không? Có thể chạy snapshot nhiều lần hôm nay để thu lại một trạng thái trung gian đã biến mất giữa hai lần quan sát trước không? Cần dữ kiện nào nếu muốn enrichment lịch sử đó?

### Bài 8: Chạy và công bố

Một file seed vừa được sửa nhưng chỉ chạy model mart; relation seed vẫn là bản cũ. Ref có tự bảo đảm mapping mới đã được dùng không? Nếu model đã ghi trực tiếp rồi test mapping thất bại, có được mặc định consumer chưa thấy dữ liệu mới và mọi ghi đã rollback không?

### Bài 9: Đổi snapshot và tái lập

Một người đổi unique key hoặc schema lịch sử của snapshot rồi bắt đầu thu lại như mới, không chuyển dữ liệu cũ. Vì sao cần kế hoạch riêng thay vì coi là đổi thư mục vô hại? Với nhánh mart, chỉ giữ Git commit có đủ tái lập nếu source current đã đổi không?

## 15. Tự đối chiếu

**Bài 1.** Orders_current là source; chuẩn hóa và aggregate là model; CSV là seed; giữ thay đổi quan sát là snapshot; mặc định theo thư mục là cấu hình dự án. Các tài nguyên có cách khai báo và thao tác cập nhật khác nhau. Đường dẫn giúp tìm chúng, không thay hợp đồng nguồn, nạp tham chiếu hoặc thu lịch sử.

**Bài 2.** Không. Var nguồn không tự đổi cùng target theo cấu hình ví dụ. Cần xác nhận source relation đã resolve, các relation ghi của model/seed/snapshot, identity kết nối và quyền hiệu lực. Một credential có quyền rộng có thể khiến job chạy được nhưng đọc/ghi nhầm môi trường.

**Bài 3.** Cùng key lặp có thể làm O1/O4 thành nhiều hàng và amount bị cộng lặp. Nếu nội dung khác, không có thẩm quyền chọn chỉ nhờ DISTINCT hoặc thứ tự kỹ thuật. Seed phải duy nhất theo khóa miền, payload hợp lệ và được review; candidate cần chặn nếu mapping chưa được phân giải.

**Bài 4.** Fact có năm hàng, tổng 300. Mart ngày 01-05 count 2/sum 180, ngày 02-05 count 1/sum 40; tổng ba đơn/220. O3 CANCELLED và O5 CREATED vẫn là các state nguồn hợp lệ phục vụ những metric khác. Cờ false là quyết định mapping đã xác nhận; MISSING là chưa có quyết định và không nên bị đổi ngầm thành false.

**Bài 5.** Kiểm tra cấu hình hiệu lực của chính tài nguyên, lý do override và relation được tạo. Không suy tất cả model trong thư mục vẫn là table nếu có ngoại lệ cụ thể hơn. Description chỉ mô tả ý định; test và constraint tại nền tảng là các cơ chế khác cần được khai báo/kiểm chứng riêng.

**Bài 6.** C1 có hai phiên bản quan sát, C2 một, tổng ba trong fixture. Customer ID lặp qua lịch sử là có chủ đích; uniqueness cần ở source/current projection phù hợp chứ không trên mọi version lịch sử. Nếu timestamp không phản ánh thay đổi segment, chiến lược timestamp không còn đủ tín hiệu để phát hiện đúng thay đổi đó.

**Bài 7.** Không thể khẳng định hiệu lực nghiệp vụ đầy đủ từ dữ kiện này. Lần thu đầu không tái tạo mọi trạng thái trước nó; lần chạy sau không thu hồi được trạng thái đã bị overwritten mà nguồn không còn giữ. Cần lịch sử/CDC hoặc dữ kiện hiệu lực có thẩm quyền và mô hình join temporal phù hợp, không tự gán ý nghĩa cho metadata snapshot.

**Bài 8.** Ref biểu diễn và giải quyết phụ thuộc, không tự xác nhận seed relation đã phản ánh CSV mới khi bước nạp chưa chạy đúng. Model ghi trực tiếp có thể đã được consumer đọc; test sau đó không tự tạo rollback toàn tuyến. Cần điều phối nạp/kiểm tra và candidate/cổng công bố theo khả năng nền tảng.

**Bài 9.** Thay key/schema có thể đổi danh tính và nơi giữ lịch sử, làm dữ liệu cũ không còn được nối vào lịch sử mới hoặc relation cũ bị bỏ lại. Cần đánh giá tương thích, di chuyển, consumer và kiểm chứng. Với mart, Git commit cố định code chứ chưa cố định source snapshot, mapping hiệu lực và cấu hình môi trường; cần giữ các phụ thuộc đủ để đọc lại đúng input.

## 16. Hồ sơ tổ chức dự án có thể review

Một hồ sơ ngắn cho dự án nên xác định:

```text
Tài nguyên và grain:
    source orders_current: một đơn hiện tại do ingestion cung cấp
    seed status_map: một mapping trong miền checkout cho mỗi code
    staging/intermediate: chuẩn hóa và làm giàu, giữ grain đơn
    fact: giao diện đơn hiện tại
    mart: một nhóm ngày tạo với metric đã định nghĩa
    snapshot khách hàng: lịch sử thay đổi được quan sát theo chiến lược đã chọn

Cấu hình:
    đường dẫn tài nguyên và namespace project
    mặc định theo thư mục, ngoại lệ có lý do
    profile/target, source schema và relation cuối được kiểm chứng
    bí mật/quyền thuộc cơ chế quản lý phù hợp của môi trường

Thực thi:
    phiên bản seed đã nạp, lịch snapshot và phạm vi model được chạy
    nguồn đầu vào và phiên bản logic/ref được chốt khi cần tái lập
    kiểm tra bắt buộc, cách xử lý lỗi và ranh giới công bố

Lineage:
    consumer, chủ sở hữu, run/input/snapshot references
    cách sửa mapping, đổi schema hoặc di chuyển lịch sử mà không mất bằng chứng
```

Trong ví dụ, tổ chức tài nguyên đúng giúp đọc được hai nhánh riêng: nhánh đơn hàng tạo metric 180 và 40 từ mapping được quản lý; nhánh snapshot giữ thay đổi C1 được quan sát mà không hứa có toàn bộ lịch sử nghiệp vụ. Cấu hình xác định nơi và cách thực thi, còn grain, kiểm tra và quyền nền tảng bảo vệ ý nghĩa kết quả.

Một cấu trúc dự án hữu ích không chỉ cho biết file nằm đâu. Nó cho biết dữ liệu do ai cung cấp, logic nào được dự án quản lý, tài nguyên nào phải được cập nhật riêng và bằng chứng nào cho phép phát hành kết quả cho người dùng.