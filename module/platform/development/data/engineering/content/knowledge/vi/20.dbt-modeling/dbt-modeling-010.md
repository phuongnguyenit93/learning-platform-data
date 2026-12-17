# Thiết kế model dùng chung, phiên bản model và hợp đồng đầu ra

Một model được nhiều mart dùng chung có thể giảm việc viết lặp SQL, nhưng cũng trở thành nơi một thay đổi nhỏ ảnh hưởng nhiều người tiêu thụ. Nếu nhóm đổi ý nghĩa amount, thu hẹp tập đơn hàng hoặc đổi grain mà vẫn giữ nguyên tên model, các truy vấn phía sau có thể tiếp tục chạy và trả một metric khác trước mà không có lỗi cú pháp.

Thiết kế model dùng chung cần xác định giao diện dữ liệu, phạm vi tái sử dụng và cách thay giao diện đó. Model versioning giúp các phiên bản có thể tồn tại đồng thời để consumer chuyển đổi có chủ đích. Model contract kiểm soát một phần cấu trúc đầu ra; định nghĩa nghiệp vụ, grain và mức đầy đủ vẫn cần tài liệu cùng các phép kiểm chứng khác.

Bài học sử dụng một fact tài chính đơn hàng có hai phiên bản để nối các quyết định thiết kế với `ref()`, version properties và contract. SQL, YAML và kết quả số học là ví dụ học tập, chưa được thực thi trên dbt hoặc một nền tảng dữ liệu thật. Cần xác nhận hỗ trợ của runtime, adapter và materialization đang dùng trước khi áp dụng cấu hình.

## 1. Một model dùng chung phải sở hữu một khái niệm rõ

### 1.1. Dùng chung theo ý nghĩa, không chỉ theo đoạn SQL giống nhau

Hai báo cáo cùng cần giá trị đơn hàng có thể đang hỏi hai điều khác nhau: tổng giá hàng trước giảm giá hoặc giá trị sau giảm giá. Gom cả hai vào một cột `amount` dùng chung mà không nói rõ định nghĩa sẽ tạo một giao diện mơ hồ.

Một model dùng chung có giá trị khi consumer thống nhất được:

```text
Một hàng đại diện cho gì?
Khóa nào xác định hàng và có phạm vi duy nhất nào?
Model giữ những thực thể/trạng thái nào?
Các measure có đơn vị và công thức nào?
Thời gian nào quyết định nhóm ngày hoặc hiệu lực?
Những điều kiện nào được kiểm chứng trước khi công bố?
```

Nếu các nhu cầu chưa thống nhất, có thể dùng một khối dữ liệu nền có grain rõ rồi tạo các mart riêng, thay vì buộc một bảng public tự đổi nghĩa theo một loạt cờ cấu hình.

### 1.2. Chia ranh giới nội bộ và giao diện cho consumer

Một intermediate có thể dùng để tính helper, giữ các cột kỹ thuật hoặc chuẩn bị join. Nó không tự nên trở thành API dữ liệu công khai chỉ vì một dashboard có thể truy cập relation đó.

Model public cần một hợp đồng ổn định hơn: các cột được đặt tên rõ, grain được xác nhận và quy trình thay đổi mà người dùng biết. Có thể tạo một projection ngắn trên intermediate để giữ giao diện này; số dòng SQL ít không làm nó mất giá trị thiết kế.

Ngược lại, không cần tạo hàng loạt projection giống hệt chỉ để có thêm tầng. Mỗi ranh giới nên có người sở hữu, consumer hoặc mục đích kiểm soát thay đổi cụ thể.

### 1.3. Model rộng không tự có nghĩa dùng chung tốt

Một bảng trộn order, order line và payment record có thể cung cấp nhiều cột nhưng làm order-level amount lặp theo dòng. Consumer không biết grain sẽ cộng thừa dù tên model có chữ shared.

Một model thay đổi grain theo var cũng khó tạo hợp đồng chung: cùng `ref()` nhưng mỗi job có thể nhận số hàng và ý nghĩa khóa khác nhau. Nếu cần những sản phẩm khác grain, nên cung cấp các tài nguyên có tên và hợp đồng riêng hoặc một giao diện tham số được thiết kế rất rõ.

Trong bài, cả hai phiên bản fact giữ grain một đơn hàng hiện tại. Chúng khác tập cột và cách biểu diễn giá trị trước/sau giảm giá, không đổi ngầm thành dòng hàng hoặc giao dịch thanh toán.

## 2. Hợp đồng đầu ra gồm nhiều lớp

### 2.1. Cấu trúc chỉ là một phần của contract

| Lớp hợp đồng | Câu hỏi | Ví dụ |
|---|---|---|
| Schema | Có những cột nào, kiểu nào? | `order_id` là chuỗi, amount là số thập phân |
| Grain và key | Một hàng là gì và duy nhất theo gì? | Một hàng cho mỗi `(source_system, order_id)` |
| Tập thực thể | Model giữ hoặc loại trạng thái nào? | Giữ cả CONFIRMED và CANCELLED |
| Ngữ nghĩa measure | Công thức, đơn vị và dấu có ý nghĩa gì? | Gross trừ discount thành net trong fixture |
| Thời gian | Ngày tạo, ngày thu tiền hay ngày tải? | Nhóm theo ngày tạo UTC |
| Chất lượng | Null, trùng, quan hệ và miền giá trị được xử lý thế nào? | Không có key thiếu/trùng, phép tính nhất quán |
| Vận hành | Phạm vi nguồn, độ mới, khả năng sửa và công bố ra sao? | Snapshot S77 đã kiểm trước khi phát hành |

Model contract được dbt hỗ trợ tập trung vào cấu trúc như tên/kiểu cột và các constraint được khai báo trong phạm vi nền tảng cho phép. Nó không tự hiểu hoặc cưỡng chế mọi hàng trong bảng trên.

Một query vẫn có thể trả `order_amount DECIMAL` nhưng đổi công thức từ gross sang net mà schema contract không phát hiện. Grain có thể bị nhân trong join dù tên và kiểu cột đều giữ nguyên.

### 2.2. Tách tài liệu, data test và constraint

Description giải thích ý định; data test đánh giá điều kiện trên dữ liệu được chọn; constraint/model contract được nền tảng và dbt thực thi trong phạm vi hỗ trợ. Không dùng một loại bằng chứng để thay tất cả các loại còn lại.

Một property ghi “order_id duy nhất” không tự tạo kiểm tra hoặc primary key. Một data test uniqueness đạt không chứng minh các key cần có đều hiện diện. Một constraint có tên `unique` cũng cần xem engine thật sự cưỡng chế hay chỉ lưu metadata theo khả năng của nó.

Khi yêu cầu chỉ phục vụ dữ liệu đã kiểm chứng, cần thêm ranh giới candidate/công bố. Test phát hiện lỗi sau khi model đã ghi không tự thu hồi mọi lần đọc hoặc rollback toàn DAG.

### 2.3. Đánh giá tương thích theo consumer thực sự dùng

| Thay đổi | Vì sao cần xem xét |
|---|---|
| Đổi tên hoặc bỏ cột | Consumer tham chiếu tên cũ có thể lỗi |
| Đổi kiểu hoặc precision | Join, biểu thức số hoặc công cụ đọc có thể thay hành vi |
| Đổi công thức, đơn vị hoặc timezone | Query vẫn chạy nhưng metric đổi nghĩa |
| Đổi key hoặc grain | Count/sum và quan hệ join có thể bị sai |
| Lọc bớt trạng thái | Consumer mất thực thể mà schema vẫn giống |
| Thêm cột | Có thể ảnh hưởng SELECT *, positional export hoặc schema contract downstream |
| Đổi policy null/unknown | Consumer có thể diễn giải thiếu dữ liệu thành một giá trị khác |

Không có một quy tắc tuyệt đối rằng mọi thêm cột đều vô hại hoặc mọi sửa description đều cần version mới. Xem hợp đồng đã công bố, cách consumer kết nối và khả năng chuyển đổi để quyết định.

Một lỗi tính toán được sửa về đúng định nghĩa hiện tại có thể vẫn thuộc version đang có, với backfill/thông báo thích hợp. Nếu chủ đích thay định nghĩa đầu ra hoặc consumer cần giữ hành vi cũ trong giai đoạn chuyển tiếp, version song song thường giúp chuyển đổi rõ hơn.

## 3. Phân biệt các loại phiên bản

Trong một dự án có thể đồng thời có:

```text
Git revision:
    một trạng thái mã nguồn của cả dự án.

Runtime/adapter/package versions:
    bộ phần mềm và phụ thuộc được dùng để xử lý dự án.

Model version:
    một giao diện dữ liệu có tên/version cho consumer tham chiếu.

Source snapshot hoặc input coverage:
    tập dữ liệu nào đã được đưa vào phép tính.

Result/publication version:
    một bản kết quả cụ thể đã được công bố ở một mốc.
```

`fct_order_financials` v1 có thể được chạy lại nhiều lần trên các input snapshot mới mà không đổi version giao diện. Một commit mới có thể sửa hiệu năng nhưng giữ contract v1. Một model v2 được công bố không tự nâng runtime hoặc version package.

### 3.1. Model version không phải lịch sử từng hàng

Một dimension có nhiều phiên bản khách hàng theo thời gian hiệu lực vẫn có thể được cung cấp qua model v1. Các version hàng mô tả lịch sử thực thể; model version mô tả giao diện và semantics mà consumer dùng.

Một snapshot của dbt giữ các thay đổi được quan sát theo cấu hình, không tự thay model versioning. Ngược lại, giữ file v1/v2 không tự lưu mọi kết quả lịch sử đã từng được query.

Muốn tái hiện số liệu đã công bố, cần input/reference version và publication history phù hợp, không chỉ một version model.

### 3.2. Cùng version phải tiếp tục giữ contract đã công bố

Có thể thay implementation bên trong v1 để tối ưu hoặc sửa lỗi, nhưng cần chứng minh đầu ra vẫn đáp ứng hợp đồng. Nếu công thức đổi có chủ đích từ gross sang net, đó không phải một tối ưu không ảnh hưởng kết quả.

Không tạo một model version mới cho mỗi ngày hoặc mỗi attempt. Việc này làm version giao diện bị dùng thay partition/run identity và khiến consumer khó biết version nào thực sự tương thích về semantics.

## 4. Bộ dữ liệu thực hành

Nguồn checkout cung cấp snapshot S77 đã xác nhận đầy đủ và nhất quán cho bốn đơn hiện tại. Dữ liệu đã được chuẩn hóa về một hàng mỗi order, không có bản giao lặp hoặc nhiều version hàng trong fixture.

Mọi ngày là UTC năm 2026. Gross, discount và captured dùng cùng đơn vị số tiền học tập; không chỉ định loại tiền. Gross là giá trị hàng trước giảm giá; discount là phần giảm được nguồn xác nhận; net bằng gross trừ discount. Fixture không có thuế, vận chuyển, hoàn tiền hoặc nhiều đơn vị tiền.

| Order | Ngày tạo UTC | Trạng thái | Gross amount | Discount amount | Captured amount |
|---|---|---|---:|---:|---:|
| O1 | 2026-05-01 | CONFIRMED | 120 | 20 | 100 |
| O2 | 2026-05-01 | CANCELLED | 80 | 0 | 80 |
| O3 | 2026-05-02 | CONFIRMED | 50 | 5 | 30 |
| O4 | 2026-05-02 | CONFIRMED | 40 | 0 | 0 |

Source system của cả bốn là checkout. Key nghiệp vụ là `(source_system, order_id)`. Các trường số không null, discount nằm từ 0 tới gross theo hợp đồng của bài.

### 4.1. Giao diện v1 đang được dùng

Model v1 giữ mọi order trong snapshot, gồm cả CANCELLED:

```text
source_system, order_id, order_created_date, order_status
order_amount: gross amount trước giảm giá
captured_amount: số được nguồn ghi nhận đã capture trong snapshot
```

Tên `order_amount` trong giao diện cũ đã được tài liệu hóa là gross. Không được âm thầm đổi cột này thành net trong v1, kể cả khi kiểu dữ liệu không thay đổi.

### 4.2. Giao diện v2 được đề xuất

Model v2 cũng giữ đủ các order và cùng key, nhưng đặt tên measure tường minh:

```text
source_system, order_id, order_created_date, order_status
gross_order_amount, discount_amount, net_order_amount
captured_amount, unpaid_net_amount
```

`unpaid_net_amount` là phần dương của net trừ captured. Đó là đại lượng số học theo dữ kiện của bài, không tự thay mô hình công nợ/kế toán khi còn các khoản khác chưa có trong nguồn.

V2 không giữ tên mơ hồ `order_amount`, nên consumer v1 không thể chỉ đổi ref rồi giữ nguyên query mà không đánh giá cột cần dùng. Cách đặt tên mới buộc lựa chọn gross hay net rõ hơn.

### 4.3. Đề tự thực hành

Trước khi xem kết quả đối chiếu, hãy tính output v1 và v2, total gross/net/captured và metric của các order CONFIRMED theo ngày tạo UTC.

Sau đó thiết kế hai consumer: một mart cũ cần giữ gross semantics và một mart mới cần net semantics. Xác định consumer nào pin version, khi nào đổi latest_version và bằng chứng nào cho phép dừng v1.

Không cộng các bảng v1/v2 như hai tập order độc lập. Chúng là hai giao diện của cùng bốn order và cùng input S77.
## 5. Dùng chung một nền có grain rõ, giữ hai giao diện riêng

### 5.1. Đồ thị model minh họa

```mermaid
flowchart LR
    A[source checkout.orders_current] --> B[stg_checkout__orders_current]
    B --> C[int_orders__financial_base]
    C --> D[fct_order_financials v1]
    C --> E[fct_order_financials v2]
    D --> F[mart_confirmed_orders_gross]
    E --> G[mart_confirmed_orders_net]
```

`int_orders__financial_base` sở hữu các measure đã chuẩn hóa tại grain order. Hai model version sở hữu giao diện mà consumer được cam kết. Bộ lọc CONFIRMED vẫn nằm trong mart tương ứng, vì fact dùng chung giữ mọi trạng thái.

Không để v1 đọc v2 rồi đổi tên net thành `order_amount`. Nếu dùng chung implementation, nó phải còn đủ dữ kiện để giữ semantics gross của v1. Một implementation mới thiếu gross sẽ không còn đáp ứng cả hai giao diện.

### 5.2. Model nền và kiểm tra trước khi công bố

Giả sử staging cung cấp đủ các cột gross/discount/captured theo S77. Model nền có thể là:

```sql
WITH typed_orders AS (
    SELECT
        source_system,
        order_id,
        order_created_date,
        order_status,
        CAST(gross_order_amount AS DECIMAL(18, 2)) AS gross_order_amount,
        CAST(discount_amount AS DECIMAL(18, 2)) AS discount_amount,
        CAST(captured_amount AS DECIMAL(18, 2)) AS captured_amount
    FROM {{ ref('stg_checkout__orders_current') }}
), calculated AS (
    SELECT
        *,
        CAST(
            gross_order_amount - discount_amount
            AS DECIMAL(18, 2)
        ) AS net_order_amount
    FROM typed_orders
)
SELECT
    source_system,
    order_id,
    order_created_date,
    order_status,
    gross_order_amount,
    discount_amount,
    net_order_amount,
    captured_amount,
    CAST(
        CASE
            WHEN net_order_amount > captured_amount
            THEN net_order_amount - captured_amount
            ELSE 0
        END
        AS DECIMAL(18, 2)
    ) AS unpaid_net_amount
FROM calculated
```

Các kiểu số là lựa chọn minh họa phù hợp số nhỏ của fixture, không là giới hạn được khuyến nghị cho mọi hệ thống. Cần kiểm vùng giá trị, overflow, precision và syntax theo engine thực.

Precondition của bài là các trường bắt buộc không null và discount hợp lệ. CASE không tự thay kiểm tra null: nếu đầu vào thiếu, một biểu thức ELSE 0 có thể tạo giá trị gây hiểu nhầm. Staging/quality gate cần phát hiện vấn đề trước khi coi đầu ra là hoàn chỉnh.

Model nền phải duy nhất theo source/order. Mọi join thêm vào sau này cần kiểm cardinality, và mọi thay đổi key/phạm vi state phải được đánh giá với các version public đang phụ thuộc nó.

### 5.3. File SQL cho v1

Ví dụ `models/marts/orders/fct_order_financials_v1.sql`:

```sql
SELECT
    CAST(source_system AS VARCHAR(100)) AS source_system,
    CAST(order_id AS VARCHAR(100)) AS order_id,
    CAST(order_created_date AS DATE) AS order_created_date,
    CAST(order_status AS VARCHAR(20)) AS order_status,
    CAST(gross_order_amount AS DECIMAL(18, 2)) AS order_amount,
    CAST(captured_amount AS DECIMAL(18, 2)) AS captured_amount
FROM {{ ref('int_orders__financial_base') }}
```

V1 giữ tên cột cũ nhưng ý nghĩa được ghi rõ: order_amount bằng gross. Explicit SELECT tránh việc một cột helper mới thêm trong intermediate tự chảy vào giao diện v1 qua SELECT *.

Các phép CAST làm ý định kiểu đầu ra dễ review trong ví dụ. Chúng không cho phép cắt ngắn ID hoặc làm tròn số ngoài contract. Kiểm dữ liệu trước/sau cast và chọn kiểu đủ chứa dữ liệu thật.

### 5.4. File SQL cho v2

Ví dụ `models/marts/orders/fct_order_financials_v2.sql`:

```sql
SELECT
    CAST(source_system AS VARCHAR(100)) AS source_system,
    CAST(order_id AS VARCHAR(100)) AS order_id,
    CAST(order_created_date AS DATE) AS order_created_date,
    CAST(order_status AS VARCHAR(20)) AS order_status,
    CAST(gross_order_amount AS DECIMAL(18, 2)) AS gross_order_amount,
    CAST(discount_amount AS DECIMAL(18, 2)) AS discount_amount,
    CAST(net_order_amount AS DECIMAL(18, 2)) AS net_order_amount,
    CAST(captured_amount AS DECIMAL(18, 2)) AS captured_amount,
    CAST(unpaid_net_amount AS DECIMAL(18, 2)) AS unpaid_net_amount
FROM {{ ref('int_orders__financial_base') }}
```

V2 giữ grain và tập order của v1. Nó không lọc CANCELLED chỉ vì mart mới chỉ phân tích CONFIRMED. Như vậy, consumer có thể đổi lựa chọn measure mà không bị một bộ lọc ẩn đổi danh sách thực thể cùng lúc.

Một phiên bản khác có thể chủ đích đổi tập hoặc grain, nhưng khi đó phải ghi rõ đó là thay đổi giao diện và kiểm consumer tương ứng. Không cho rằng cùng tên model logic bảo đảm mọi version có cùng grain.

## 6. Khai báo model version và schema contract

### 6.1. YAML minh họa cho hai version

Ví dụ property file cho môi trường hỗ trợ model versions và enforced contract theo cấu hình dưới đây:

```yaml
version: 2

models:
  - name: fct_order_financials
    description: Giao diện state tài chính đơn hàng hiện tại của checkout.
    latest_version: 1
    access: public
    config:
      materialized: table
      contract:
        enforced: true

    versions:
      - v: 1
        defined_in: fct_order_financials_v1
        description: Giữ giao diện cũ với order_amount mang nghĩa gross.
        columns:
          - name: source_system
            data_type: varchar(100)
          - name: order_id
            data_type: varchar(100)
          - name: order_created_date
            data_type: date
          - name: order_status
            data_type: varchar(20)
          - name: order_amount
            data_type: decimal(18, 2)
            description: Giá trị hàng trước giảm giá trong đơn vị chung của fixture.
          - name: captured_amount
            data_type: decimal(18, 2)

      - v: 2
        defined_in: fct_order_financials_v2
        description: Giao diện tường minh gross, discount, net và phần net chưa được thanh toán.
        columns:
          - name: source_system
            data_type: varchar(100)
          - name: order_id
            data_type: varchar(100)
          - name: order_created_date
            data_type: date
          - name: order_status
            data_type: varchar(20)
          - name: gross_order_amount
            data_type: decimal(18, 2)
          - name: discount_amount
            data_type: decimal(18, 2)
          - name: net_order_amount
            data_type: decimal(18, 2)
          - name: captured_amount
            data_type: decimal(18, 2)
          - name: unpaid_net_amount
            data_type: decimal(18, 2)
```

`defined_in` chỉ tên file model không có phần mở rộng trong cấu trúc ví dụ. Tên model logic mà consumer gọi vẫn là `fct_order_financials`, với version được chọn; không cần tạo thêm file SQL cùng tên logic chỉ để ref không version có chỗ trỏ.

Mỗi version khai báo đầy đủ tập cột của nó để dễ review sự khác nhau. Dự án có thể dùng cơ chế kế thừa/ghi đè property được môi trường hỗ trợ khi muốn giảm lặp, nhưng phải xác nhận schema hiệu lực từng version sau khi resolve.

`version: 2` ở đầu property YAML mô tả định dạng khai báo trong ví dụ, không phải nó tự chọn model v2. `latest_version: 1` mới xác định version mặc định cho ref không pin trong giai đoạn giới thiệu v2 này.

### 6.2. Contract có phạm vi và preflight riêng

Khi contract được enforce trong phạm vi adapter/materialization hỗ trợ, tên/kiểu các cột đầu ra phải đáp ứng khai báo. Một model trả nhầm tên hoặc kiểu có thể bị từ chối trước/khi tạo đầu ra theo giao thức của cơ chế đó.

Cách nhận diện kiểu tương đương, precision/scale và khả năng enforce constraint phụ thuộc nền tảng. Không tự suy `VARCHAR`, `STRING` hoặc `NUMBER` đều sẽ được kiểm giống nhau trên mọi adapter. Ví dụ cần được điều chỉnh và kiểm chứng bằng schema thực.

Không phải mọi materialization đều hỗ trợ enforced contract như một table trong môi trường ví dụ. Nếu đổi sang ephemeral, incremental strategy khác hoặc một loại model khác, kiểm khả năng tương ứng thay vì giữ config rồi mặc định có cùng bảo đảm.

Contract không tự tạo Event ID, chọn version mới nhất, giữ marker delete hay phát hiện nguồn chưa đầy đủ. Cả hai phiên bản vẫn cần key/data/semantic checks ngoài phần khai báo tên và kiểu.

### 6.3. Contract có thể đạt trong khi công thức sai

Nếu v1 dùng `net_order_amount AS order_amount`, tên và kiểu của sáu cột vẫn có thể khớp contract v1. Nhưng consumer cũ đang dựa vào nghĩa gross sẽ nhận 185 thay vì 210 cho các đơn CONFIRMED.

Một kiểm tra schema không phát hiện sự thay nghĩa đó. Cần expected độc lập, mô tả measure và kiểm chứng v1 vẫn giữ gross trong giai đoạn phát triển v2.

Tương tự, lọc CANCELLED khỏi fact không đổi tập tên/kiểu cột nhưng vi phạm contract về tập order. Kiểm key missing/extra và count theo phạm vi nguồn giúp phát hiện.

## 7. Consumer chọn version như thế nào?

### 7.1. Pin version để giữ giao diện cần dùng

Một mart cũ cần gross có thể gọi:

```sql
SELECT
    order_created_date,
    COUNT(*) AS confirmed_order_count,
    SUM(order_amount) AS confirmed_gross_amount,
    SUM(captured_amount) AS confirmed_captured_amount
FROM {{ ref('fct_order_financials', v=1) }}
WHERE order_status = 'CONFIRMED'
GROUP BY order_created_date
```

Một mart mới cần net gọi:

```sql
SELECT
    order_created_date,
    COUNT(*) AS confirmed_order_count,
    SUM(net_order_amount) AS confirmed_net_amount,
    SUM(captured_amount) AS confirmed_captured_amount,
    SUM(unpaid_net_amount) AS confirmed_unpaid_net_amount
FROM {{ ref('fct_order_financials', v=2) }}
WHERE order_status = 'CONFIRMED'
GROUP BY order_created_date
```

Cách pin nói rõ consumer cần giao diện nào. Nó không cố định input S77 mãi mãi: lần chạy tương lai của v1 có thể đọc snapshot mới theo contract cập nhật của model.

Không sửa mart mới bằng cách đổi ref sang v2 rồi tiếp tục SUM(order_amount). Cột đó không thuộc giao diện v2; consumer cần chọn net hay gross theo mục đích được xác nhận.

### 7.2. Ref không version theo latest_version

Lời gọi:

```sql
{{ ref('fct_order_financials') }}
```

được giải quyết tới latest version được khai báo theo ngữ cảnh dự án. Trong cấu hình ban đầu của bài, nó là v1 dù v2 đã tồn tại để consumer thử có chủ đích.

Khi đổi latest_version thành 2, ref không pin có thể chuyển sang giao diện v2 mà consumer không sửa file SQL của mình. Consumer còn dùng order_amount có thể lỗi; consumer dùng SELECT * có thể tiếp tục chạy nhưng nhận tập cột khác.

Pin giúp bảo vệ giai đoạn chuyển đổi, nhưng không thay kiểm tra dữ liệu của version đó. Ref không pin có thể là lựa chọn chủ đích cho consumer muốn theo latest, với trách nhiệm kiểm/release tương ứng.

Không dựa vào thứ tự file hay version số lớn nhất được nhìn thấy trong thư mục để đoán target. Ghi latest_version rõ và kiểm resolution của từng consumer.

### 7.3. Relation vật lý không phải giao diện độc lập tự có

Versioned model được materialize thành các relation được dbt giải quyết theo tên/version, schema, alias và quy tắc adapter/dự án. Không gõ cứng một tên bảng suy đoán ở mọi consumer rồi bỏ mất ref dependency.

Một BI tool hoặc query ngoài dbt không xử lý ref. Nếu cần một relation public ổn định hoặc một view trỏ bản được chọn, phải tạo/quản lý giao diện đó có chủ đích và kiểm quyền/công bố tương ứng. Latest_version không tự đổi SQL hard-code ở các hệ thống ngoài dự án.

Nếu chuyển một view ổn định từ v1 sang v2, consumer qua view vẫn phải được đánh giá schema/semantics. Một tên endpoint không đổi không làm thay đổi phía sau trở nên tương thích.

## 8. Tự đối chiếu output hai version

### 8.1. Các measure theo order

| Order | Status | V1 order_amount, gross | V2 discount | V2 net | Captured, cả hai | V2 unpaid net |
|---|---|---:|---:|---:|---:|---:|
| O1 | CONFIRMED | 120 | 20 | 100 | 100 | 0 |
| O2 | CANCELLED | 80 | 0 | 80 | 80 | 0 |
| O3 | CONFIRMED | 50 | 5 | 45 | 30 | 15 |
| O4 | CONFIRMED | 40 | 0 | 40 | 0 | 40 |

Cả hai đều có bốn order với cùng key/date/status/captured. V1 gross tổng 290; v2 discount tổng 25 và net tổng 265; captured toàn fact là 210. Unpaid net toàn fact bằng 55.

O2 CANCELLED vẫn giữ captured 80. Bài không có dữ liệu hoàn tiền hoặc quyết định kế toán để đổi số này thành 0; fact dùng chung giữ dữ kiện, còn từng metric quyết định điều kiện chọn.

### 8.2. Metric CONFIRMED của hai consumer

| Ngày tạo UTC | Count, cả hai | Gross qua v1 | Net qua v2 | Captured, cả hai | Unpaid net qua v2 |
|---|---:|---:|---:|---:|---:|
| 2026-05-01 | 1 | 120 | 100 | 100 | 0 |
| 2026-05-02 | 2 | 90 | 85 | 30 | 55 |
| Tổng | 3 | 210 | 185 | 130 | 55 |

Chênh lệch gross/net của các order CONFIRMED là 25, đúng phần discount của O1 và O3. Đây là sự khác nhau có chủ đích giữa hai metric, không phải một diff cần ép về 0.

Nếu consumer cũ tính `max(order_amount - captured, 0)` theo từng order trên nghĩa gross, tổng của nó là 80. Consumer mới dùng unpaid net có 55. Không đổi một metric đang được gọi là gross outstanding thành net outstanding mà giữ tên/description cũ chỉ vì số nhỏ hơn có vẻ hợp lý hơn.

Hai version không cần có toàn bộ payload bằng nhau. Chúng cần giữ những bất biến chung đã cam kết và khác nhau chính xác theo những thay đổi được định nghĩa.
## 9. Kiểm chứng model dùng chung theo từng lớp hợp đồng

### 9.1. Schema contract trước, key và tập thực thể tiếp theo

Kiểm tên/kiểu đầu ra của từng version theo property file. Sau đó kiểm key bắt buộc, tính duy nhất và tập order được giữ. Cả hai version cần chứa chính xác O1–O4 trong input S77.

Một SQL data test cho grain v2 có thể là:

```sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS row_count
FROM {{ ref('fct_order_financials', v=2) }}
GROUP BY source_system, order_id
HAVING COUNT(*) > 1
```

Kiểm key null riêng và áp kiểm tương ứng cho v1. Query trả rỗng là expected của điều kiện uniqueness này, chưa chứng minh đủ key hay gross/net đúng.

Để kiểm completeness, so tập key mỗi version với tập order của snapshot nguồn đã chốt, theo cả chiều thiếu và thừa. Không lấy một model đã lọc CONFIRMED làm expected cho fact vốn cam kết giữ cả CANCELLED.

Với hệ lớn, một tập key tham chiếu cần có nguồn gốc và mốc chốt có thẩm quyền. Không dùng cùng snapshot đang bị nghi ngờ sai làm cả actual lẫn expected rồi chỉ so nó với chính nó.

### 9.2. So các bất biến chung và thay đổi có chủ đích

Sau khi key đã được kiểm duy nhất, có thể so các trường phải giữ nguyên qua version:

```sql
WITH v1 AS (
    SELECT * FROM {{ ref('fct_order_financials', v=1) }}
), v2 AS (
    SELECT * FROM {{ ref('fct_order_financials', v=2) }}
)
SELECT
    COALESCE(a.source_system, b.source_system) AS source_system,
    COALESCE(a.order_id, b.order_id) AS order_id
FROM v1 a
FULL OUTER JOIN v2 b
    ON a.source_system = b.source_system
   AND a.order_id = b.order_id
WHERE a.order_id IS NULL
   OR b.order_id IS NULL
   OR a.order_created_date IS DISTINCT FROM b.order_created_date
   OR a.order_status IS DISTINCT FROM b.order_status
   OR a.captured_amount IS DISTINCT FROM b.captured_amount
   OR a.order_amount IS DISTINCT FROM b.gross_order_amount
```

`IS DISTINCT FROM` là cách so null an toàn trong các engine hỗ trợ cú pháp này. Nếu nền tảng khác, viết biểu thức tương đương theo contract, không chỉ thay bằng `<>` rồi bỏ sót mọi trường hợp có null.

Với fixture, query cần không có hàng vi phạm. Nó không so order_amount v1 bằng net v2 vì hai trường đó được định nghĩa khác. Thay vào đó, v1 order_amount phải bằng v2 gross.

Kiểm quan hệ measure trong v2:

```sql
SELECT
    source_system,
    order_id,
    gross_order_amount,
    discount_amount,
    net_order_amount,
    captured_amount,
    unpaid_net_amount
FROM {{ ref('fct_order_financials', v=2) }}
WHERE net_order_amount IS DISTINCT FROM
          (gross_order_amount - discount_amount)
   OR unpaid_net_amount IS DISTINCT FROM
          CASE
              WHEN net_order_amount > captured_amount
              THEN net_order_amount - captured_amount
              ELSE 0
          END
```

Các phép tính cần dùng kiểu/precision đã chốt để tránh khác biệt do ép kiểu ngoài ý muốn. Kiểm non-null/miền discount theo precondition riêng, vì công thức có thể không phát hiện tất cả đầu vào thiếu.

Không đặt một kiểm tra chung bắt captured luôn bằng net nếu nghiệp vụ cho phép đơn thanh toán một phần hoặc số đã capture vượt giá trị hiện tại. Fixture có O3/O4 chưa được thu đủ. Một mô hình có khoản vượt cần trường/kiểm tra riêng theo hợp đồng, không sửa captured để ép một bất biến không đúng.

### 9.3. Expected độc lập bảo vệ cả implementation chung

V1 và v2 cùng đọc financial_base, nên chúng có thể cùng kế thừa một lỗi ở đó. Test so chéo version khớp không tự chứng minh gross đúng với nguồn.

Dùng expected theo O1–O4 để xác nhận các giá trị độc lập: gross 120/80/50/40, discount 20/0/5/0, net 100/80/45/40, captured 100/80/30/0 và unpaid net 0/0/15/40.

Các kiểm tra tổng 290, 265, 210 và 55 giúp đối soát thêm, nhưng không thay so từng key. Hai lỗi amount có thể bù nhau; một order bị thiếu và một order thừa có thể giữ nguyên count.

Không tạo expected bằng cách gọi cùng một macro công thức mới đang được kiểm rồi kết luận hai output cùng số là đủ. Expected nhỏ được suy trực tiếp từ dữ kiện giúp phát hiện lỗi tương quan giữa các model.

### 9.4. Consumer cũng cần được kiểm chứng

Một version model có contract hợp lệ nhưng một mart vẫn có thể dùng sai measure hoặc nhóm sai ngày. Kiểm cả mart v1 gross 210 và mart v2 net 185, với count 3 và captured 130 trong cùng scope CONFIRMED.

Nếu consumer đổi từ một metric gross sang net có chủ đích, báo sự khác nhau và lý do, không đặt test bắt hai sum phải bằng nhau. Những trường giữ nguyên, như tập key và captured trong ví dụ, vẫn nên được đối chiếu.

Một consumer ngoài dbt có thể export theo vị trí cột hoặc dùng SELECT *. Kiểm câu query/semantic layer/report thực sự dùng, không chỉ những model ref đã xuất hiện trong DAG của dự án.

### 9.5. Chất lượng và độ mới có phạm vi version

Giữ cả v1/v2 trong giai đoạn chuyển tiếp nghĩa là phải có lịch làm mới, kiểm tra và quyền phục vụ phù hợp cho cả hai. V1 còn được sử dụng không nên âm thầm ngừng cập nhật trong khi tên relation và ref vẫn tồn tại.

Có thể hai version có mức phục vụ khác nhau theo thỏa thuận, nhưng phải ghi rõ. Một ref pin không tự bảo đảm relation đã mới hoặc test của version đó đã chạy trong invocation hiện tại.

## 10. Access của model và quyền dữ liệu là hai lớp khác nhau

### 10.1. Ranh giới phụ thuộc trong dự án

Khi môi trường hỗ trợ model access/group theo cấu hình tương ứng, các mức private, protected và public quản lý phạm vi model được ref theo ranh giới nhóm/dự án được định nghĩa bởi dbt.

Ở mức khái niệm:

```text
Private:
    giới hạn dùng trong cùng group theo cơ chế được cấu hình.

Protected:
    dùng trong cùng project theo phạm vi mà cơ chế access quy định.

Public:
    giao diện có thể được dùng qua các ranh giới project được hỗ trợ.
```

Một model không có group hợp lệ hoặc một môi trường chưa thiết lập phụ thuộc liên dự án không tự có toàn bộ các hành vi đó chỉ vì thêm một dòng YAML. Cần xác nhận cấu hình, metadata và khả năng runtime thực tế khi triển khai.

Ví dụ property đặt fact public để thể hiện ý định giao diện cho consumer. Intermediate vẫn là chi tiết triển khai theo chính sách dự án; không cần công khai mọi helper chỉ để một consumer tiện ref xuống sâu.

### 10.2. Access không thay GRANT/ACL tại database

Người dùng có quyền SQL trực tiếp vào relation có thể đọc mà không đi qua cơ chế ref của dbt. Model private không tự tạo một hàng rào database ngăn mọi người query bảng vật lý.

Ngược lại, model public trong dự án không tự cấp quyền đọc cho một tài khoản BI, không mở network và không phân quyền storage/catalog. Các quyền thực tế phải được thiết kế ở nền tảng và môi trường triển khai.

Nếu fact chứa trường nhạy cảm, chỉ công bố cột cần dùng và cấp quyền phù hợp ở version/interface tương ứng. Version mới thêm một thuộc tính không tự có cùng quyền sử dụng như các cột cũ.

### 10.3. Tên relation cũ và quyền còn tồn tại

Ngừng tạo model v1 trong code không tự dọn mọi relation, grant, cache hoặc bản export cũ. Một bên đọc hard-code relation v1 có thể tiếp tục thấy dữ liệu cũ mà không biết nó đã ngừng phục vụ.

Kế hoạch dừng version cần gồm cả tài nguyên vật lý và quyền/consumer ngoài đồ thị. Dọn tài nguyên có thể ảnh hưởng người dùng, nên chỉ thực hiện khi đã có bằng chứng và phạm vi được đồng ý trong quy trình triển khai.

Bài mô tả cách thiết kế vòng đời, không thực hiện thao tác drop hoặc thu hồi quyền trên hệ thống thật.

## 11. Chuyển consumer theo từng giai đoạn

### 11.1. Giai đoạn 1: ghi baseline và consumer inventory

Xác định v1 đang cam kết gì, consumer nào dùng nó và output nào cần giữ. Giữ code, input/reference snapshot và các expected quan trọng để kiểm chứng v1 không bị thay nghĩa trong khi phát triển v2.

Phân loại consumer:

- Pin v1 qua ref.
- Ref không version và đang theo latest.
- Query/BI ngoài dbt tham chiếu relation hoặc view public.
- Job extract/export, API hoặc mô hình khác dùng các cột theo cách không hiện trong DAG.

Inventory có thể kết hợp metadata dự án, khai báo consumer và lịch sử truy cập khi môi trường cung cấp. Một danh sách exposure/lineage đã khai báo hữu ích nhưng không tự chứng minh không còn một consumer không được ghi nhận.

### 11.2. Giai đoạn 2: thêm v2, chưa đổi mặc định

Giữ latest_version là 1 như YAML của bài. Tạo và kiểm chứng v2 trong target/candidate phù hợp, với các consumer thử pin v2.

V1 vẫn giữ semantics gross, schema và độ mới đã cam kết. V2 phải có tài liệu khác biệt, key/schema tests và expected của net/unpaid. Cả hai cùng đọc S77 để phân biệt sự khác nhau do định nghĩa với sự khác nhau do input.

Nếu v2 cần dữ liệu nguồn mới mà v1 không có, kiểm độ đầy đủ và lịch sử của các cột đó trước. Thêm một cột kiểu đúng không tự chứng minh mọi order quá khứ đã có giá trị đáng tin cậy.

### 11.3. Giai đoạn 3: chuyển từng consumer có mục đích

Một báo cáo cũ cần gross có thể tiếp tục pin v1, hoặc chuyển sang v2 rồi dùng gross_order_amount nếu đã kiểm các phụ thuộc khác. Báo cáo cần net chọn net_order_amount và cập nhật định nghĩa metric/tên/mô tả.

Xem lại điều kiện lọc trạng thái, trục ngày, unit, unknown/null và các export downstream. Không chỉ thay một tham số `v=1` thành `v=2` rồi xem query không lỗi là hoàn tất.

Ghi consumer nào đã chuyển, commit hoặc cấu hình nào thể hiện thay đổi và expected đã kiểm. Consumer còn dùng gross không tự là lỗi nếu đó vẫn là câu hỏi nghiệp vụ cần trả lời.

### 11.4. Giai đoạn 4: đổi latest có kiểm chứng

Chỉ đổi latest_version thành 2 khi đã đánh giá các ref không pin và ý định cho consumer mới. Kiểm đồ thị/compiled references và các relation cuối trên target triển khai.

Đổi latest không sửa source code của consumer pin v1. Nó cũng không tự di chuyển một dashboard hard-code bảng v1, hoặc cập nhật một view trung gian không có quy trình chuyển riêng.

Một build chọn một mart cũ pin v1 có thể không tạo/cập nhật mọi tài nguyên v2 và consumer mới nếu chúng không thuộc selection. Trong release, review tập node version và test thực sự được chọn; đừng suy mọi version trong project đã được chạy chỉ từ một job success.

### 11.5. Giai đoạn 5: thông báo và dừng v1

Có thể khai báo thông tin deprecation theo cơ chế phiên bản dbt được dự án hỗ trợ, gắn với kế hoạch chuyển consumer và mốc dừng cụ thể. Mốc deprecation là một phần giao tiếp/quản lý vòng đời; không tự bảo đảm không còn query và không tự drop mọi relation lịch sử.

Trước khi loại v1 khỏi tài nguyên được hỗ trợ, xác nhận ref pin, query trực tiếp, BI, export và lịch chạy liên quan đã chuyển hoặc kết thúc theo hợp đồng. Giữ bằng chứng mapping cũ/mới và khả năng tái tạo dữ liệu nếu cần audit.

Việc xóa version declaration, ngừng lịch làm mới và dọn relation vật lý là các bước khác nhau. Phối hợp chúng để tránh một bảng cũ vẫn tồn tại nhưng stale bị hiểu là đang được duy trì.

Không xóa marker/lineage hoặc snapshot cần phục hồi chỉ vì version giao diện đã dừng. Thời hạn lịch sử dữ liệu có thể khác vòng đời hỗ trợ một API model.

## 12. Cập nhật lịch sử và phục hồi khi chuyển version

### 12.1. Tạo version mới không tự backfill đúng mọi dữ liệu

Nếu v2 chỉ chạy incremental trên những order mới từ hôm nay, các order cũ có thể thiếu cột hoặc vẫn chưa được tính net theo logic mới. Cần một phạm vi dựng lại/backfill được định nghĩa và input đủ để tạo kết quả đó.

Nếu dữ liệu discount lịch sử không được giữ, full refresh không tự tạo ra nó. Có thể cần giới hạn coverage hoặc đánh dấu chưa biết, chứ không điền discount 0 để bảng trông đầy đủ.

Fixture S77 cung cấp discount cho cả bốn order nên có thể tính v2 đầy đủ trong phạm vi đó. Không suy sang nguồn thật có lịch sử dài hơn từ một mẫu nhỏ.

### 12.2. Tránh hai version tạo hai lần tác động nghiệp vụ

V1/v2 là hai giao diện đọc của cùng state; không cộng chúng để tạo tổng hoặc phát hai lần cùng một thao tác bên ngoài.

Nếu một workflow cũ vừa đọc v1 vừa gửi thông báo, còn workflow mới đọc v2 cũng gửi thông báo, model versioning không tự chống tác động lặp. Cần một danh tính thao tác và quy tắc chuyển trách nhiệm của bên nhận/điều phối tương ứng.

Đối với bảng aggregate, snapshot là giá trị thay thế theo khóa; delta là phần điều chỉnh có định danh. Chuyển version của fact không tự chọn một giao thức ghi an toàn cho mọi downstream.

### 12.3. Quay lại latest cũ không tự hoàn tác mọi thay đổi

Nếu v2 có vấn đề, có thể cần giữ consumer hoặc chuyển lại theo một giao diện còn được hỗ trợ. Nhưng đổi latest về 1 không tự khôi phục các mart đã ghi net, schema đã đổi, cache đã refresh hoặc export đã được gửi.

Cần biết writer, input coverage và publication nào có thẩm quyền, rồi chọn khôi phục snapshot cũ, tính lại phạm vi hay sửa tiến theo nền tảng. Consumer pin v2 cũng không tự đổi về v1 khi latest thay.

Một job cũ có thể hoàn tất muộn và ghi lại số gross/net theo scope cũ nếu không được điều phối. Dùng ranh giới quyền ghi hoặc conditional publication phù hợp khi các candidate cạnh tranh; run timestamp mới hơn không tự có nghĩa input mới hơn.

### 12.4. Lưu bằng chứng của release

Một bản phát hành nên liên kết được:

```text
Model versions được tạo và latest_version hiệu lực.
Code, package/runtime/adapter và target/configuration.
Input/reference snapshot hoặc source coverage.
Schema contract, data tests, expected và diff theo consumer.
Candidate/commit/publication references.
Consumer đã pin/chuyển, plan deprecation và trạng thái phục hồi.
```

Các artifact như manifest và run results hỗ trợ xác nhận resource/dependency/configuration/status của invocation. Chúng không tự chứa toàn bộ source snapshot hoặc mọi query BI bên ngoài.

Giữ thông tin đủ để phân biệt một lỗi model, một source mới chưa đủ, một consumer chọn sai cột và một publication trỏ bản cũ. Đó là cơ sở điều tra có ích hơn một nhãn “v2 đã deploy” không có phạm vi.
## 13. Các tình huống cần kiểm chứng trong môi trường phát triển

Một bộ kiểm chứng có giá trị nên bảo vệ cả cấu trúc lẫn hành vi chuyển version:

| Tình huống | Điều cần xác nhận |
|---|---|
| V2 mới tồn tại, latest vẫn là 1 | Ref không pin tiếp tục resolve theo giao diện v1 đã khai báo |
| Consumer pin v1 và pin v2 | Mỗi bên đọc đúng cột/semantics và version relation mong muốn |
| Đổi latest thành 2 trong candidate | Phát hiện consumer không pin còn cần order_amount hoặc schema cũ |
| Giữ tên/kiểu v1 nhưng đổi gross thành net | Semantic expected phát hiện dù schema contract có thể vẫn đạt |
| Thêm join làm nhân order | Key/grain tests phát hiện trước công bố |
| Lọc CANCELLED khỏi fact | Completeness/key-scope test phát hiện, không chỉ so metric CONFIRMED |
| Một field đổi kiểu hoặc bị thiếu | Contract/schema check hành xử đúng khả năng adapter/materialization |
| Source thiếu discount lịch sử | Không giả định cột mới là 0 hợp lệ; coverage/backfill được báo rõ |
| Hai version cùng chạy trên snapshot đã chốt | Bất biến chung và khác biệt được định nghĩa đều đúng |
| Candidate cũ hoàn tất sau bản mới | Không ghi lùi output hoặc đưa consumer sang bản chưa có thẩm quyền |
| Loại declaration v1 nhưng relation cũ còn | Phát hiện consumer trực tiếp/độ mới và có kế hoạch dọn rõ |

Đây là các tình huống đề xuất, không phải báo cáo test/dbt đã chạy. Khi thực hành, ghi actual, target/selection, resource version và input snapshot của từng phép kiểm.

Không cần bắt mọi output v1 và v2 bằng nhau để coi migration đạt. V1 gross và v2 net phải khác đúng 25 trên các đơn CONFIRMED của fixture. Những thứ phải giữ, như count/key/status/captured, vẫn cần được so rõ ràng.

Một cổng chất lượng nên phân biệt lỗi bắt buộc, cảnh báo được chấp nhận và node chưa chạy. Một version chưa được build/test trong invocation hiện tại không được coi là đã đạt chỉ vì version khác thành công.

## 14. Bài tập củng cố

Dùng đúng snapshot S77, hai giao diện v1/v2 và metric theo ngày tạo UTC. Các tình huống bổ sung là độc lập; không cộng output hai version như hai tập đơn mới.

### Bài 1: Ranh giới dùng chung

Vì sao model nền có thể dùng chung cho v1/v2 trong ví dụ? Một bảng join cả order, line và payment nhưng không giữ grain rõ có tự là model dùng chung tốt không? Nêu contract mà một consumer cần trước khi SUM một measure.

### Bài 2: Phân biệt các loại version

So model version với Git commit, version adapter, version hàng trong dimension và publication snapshot. Ref pin v1 có nghĩa source data của nó bị cố định mãi ở S77 không? Nó có tự lưu mọi output từng được đọc không?

### Bài 3: Schema contract và semantics

Nếu v1 đổi thành `net_order_amount AS order_amount`, tên/kiểu cột vẫn giữ nguyên. Contract schema có nhất thiết phát hiện không? Với các đơn CONFIRMED, số nào sẽ đổi từ 210 xuống 185, và cần lớp kiểm chứng nào để bảo vệ giao diện cũ?

### Bài 4: Chọn version qua ref

Khi latest_version là 1 nhưng v2 đã khai báo, ref không version trỏ tới đâu theo cấu hình bài? Ref pin `v=2` đọc gì? Khi đổi latest thành 2, consumer pin v1 và query BI hard-code relation v1 có tự chuyển hết không?

### Bài 5: Tính hai giao diện

Tính gross/net/captured/unpaid net cho O1–O4. Tính hai dòng metric CONFIRMED qua v1/v2, gồm count và captured chung. Vì sao không gọi gross 210 hoặc net 185 là doanh thu thực thu chỉ từ dữ kiện hiện có?

### Bài 6: Tập order và bộ lọc

Nếu v2 chỉ giữ CONFIRMED để thuận tiện cho mart mới, nó còn giữ contract tập thực thể của ví dụ không? Metric CONFIRMED có thể vẫn đúng trong khi consumer khác mất dữ liệu nào? Cần kiểm tra gì ngoài schema và sum của mart?

### Bài 7: Kiểm chung hai version

V1/v2 cùng đọc financial_base có một lỗi tính gross. Test so v1 order_amount bằng v2 gross có thể vẫn đạt không? Expected độc lập nào giúp phát hiện? Nếu amount của hai order sai nhưng bù nhau, chỉ so tổng có đủ không?

### Bài 8: Model access và quyền dữ liệu

Đặt access private cho intermediate có tự cấm một người có quyền SQL trực tiếp đọc relation vật lý không? Đặt public cho fact có tự cấp quyền BI/catalog/storage không? Các ranh giới này cần được thiết kế ở những đâu?

### Bài 9: Chuyển và dừng version

Nêu bằng chứng cần có trước khi đổi latest và trước khi dừng v1. Một dòng deprecation có tự chứng minh không còn consumer hoặc tự xóa relation vật lý không? Nếu v1 bị ngừng lịch làm mới nhưng bảng còn tồn tại, rủi ro gì xảy ra?

### Bài 10: Backfill và phục hồi

V2 cần discount lịch sử nhưng nguồn thật không giữ trường đó cho các order cũ. Full refresh có tự tạo dữ kiện đúng không? Nếu sau công bố v2 phải quay lại latest 1, những đầu ra/schema/consumer nào có thể cần xử lý thêm thay vì coi mọi thứ đã rollback?

## 15. Tự đối chiếu

**Bài 1.** Nền có cùng grain một source/order và đủ gross/discount/captured để tạo hai giao diện mà không đổi nghĩa v1. Một bảng trộn nhiều grain có thể nhân measure nên không tự có giá trị dùng chung. Consumer cần grain/key, tập thực thể, đơn vị, công thức, mốc dữ liệu và quy tắc join/lọc; tên shared hoặc cột amount không cung cấp đủ các điều kiện đó.

**Bài 2.** Model version là giao diện, Git commit là trạng thái code, adapter version là thành phần phần mềm, version dimension là lịch sử thực thể và publication snapshot là một bản dữ liệu cụ thể. Pin v1 không đóng băng source hoặc giữ mọi kết quả lịch sử. Cần input/reference coverage và lịch sử công bố phù hợp nếu muốn tái lập một báo cáo đã qua.

**Bài 3.** Không nhất thiết, vì tên/kiểu vẫn có thể đáp ứng YAML. Tổng order_amount của các order CONFIRMED sẽ đổi nghĩa từ gross 210 thành net 185. Description, expected theo key và kiểm tra công thức/metric bảo vệ semantics; model contract không tự đọc được ý nghĩa tên measure.

**Bài 4.** Ref không pin theo latest đã khai báo là v1; ref pin v2 chọn giao diện v2. Đổi latest không sửa consumer đã pin v1 và không tự thay SQL BI gõ cứng tên relation. Cần inventory, kiểm consumer và giao thức đổi view/relation bên ngoài nếu muốn chuyển chúng.

**Bài 5.** O1 gross120/discount20/net100/captured100/unpaid0; O2 80/0/80/80/0; O3 50/5/45/30/15; O4 40/0/40/0/40. Ngày 01-05 có một order CONFIRMED: gross120, net100, captured100, unpaid net0. Ngày 02-05 có hai order: gross90, net85, captured30, unpaid net55. Tổng count3, gross210, net185, captured130, unpaid net55. Đây là các measure snapshot theo contract, chưa có đủ giao dịch/hoàn/thuế và định nghĩa kế toán để gọi là doanh thu thực thu.

**Bài 6.** Không giữ contract fact của bài, vì fact đã cam kết cả CONFIRMED và CANCELLED. Mart CONFIRMED có thể không đổi nhưng consumer rà soát đơn hủy có captured sẽ mất O2/80. Cần so tập key, trạng thái, completeness theo snapshot và contract consumer, ngoài tên/kiểu cột và metric một tập con.

**Bài 7.** Có thể đạt vì hai version cùng mang lỗi nền. Expected nguồn S77 theo từng key với gross120/80/50/40 và các measure liên quan tạo một tham chiếu độc lập. Tổng chỉ là bổ trợ; cần so key/version giao diện phù hợp và payload để không bỏ lỗi bù trừ hoặc key thiếu/thừa.

**Bài 8.** Không ở cả hai câu. Model access kiểm quan hệ ref theo group/project trong phạm vi cơ chế dbt hỗ trợ, không tự thay quyền SQL/catalog/storage/network. Cần GRANT/ACL và identity nền tảng đúng phạm vi, cùng quyền cột/tài nguyên nếu dữ liệu nhạy cảm. Public là một ý định giao diện, không tự là quyền đọc cho mọi tài khoản.

**Bài 9.** Cần danh sách consumer pin/không pin/ngoài dbt, expected và kết quả kiểm của nhánh mới, resolution/candidate cùng kế hoạch bàn giao. Trước dừng v1 cần xác nhận các consumer đã chuyển hoặc kết thúc và xử lý relation/lịch chạy/quyền liên quan. Deprecation không tự kiểm mọi truy cập hay xóa bảng. Bảng v1 còn mà stale có thể tiếp tục được đọc như dữ liệu đang được hỗ trợ nếu không có thông báo/độ mới rõ.

**Bài 10.** Không; dựng lại không tạo được discount nguồn chưa từng giữ. Cần nguồn bổ sung hoặc coverage/chưa biết được công bố đúng, không giả 0. Đổi latest về 1 không tự hoàn tác mart net đã ghi, schema/view/cache/export hoặc consumer pin v2. Cần xác định publication, writer, snapshot/input có thể phục hồi và phạm vi tính lại/sửa tiến theo nền tảng thực tế.

## 16. Hồ sơ phát hành model dùng chung

Một hồ sơ có thể review nên ghi được:

```text
Giao diện và người dùng:
    model logic, owner và tập consumer được biết
    grain/key, tập trạng thái và phạm vi thời gian/đơn vị

Các version:
    contract v1 và v2, khác biệt schema/ngữ nghĩa có chủ đích
    latest_version hiệu lực, ref pin và consumer theo latest
    relation/view public ngoài dbt được quản lý riêng

Implementation:
    model nền và phụ thuộc source/reference
    runtime/adapter/materialization hỗ trợ contract
    input snapshot hoặc coverage của các candidate được so

Bằng chứng:
    schema check, key/null/duplicate/completeness
    expected theo order, bất biến chung và metric consumer
    actual diff, quality status và publication/commit reference

Chuyển đổi:
    consumer nào giữ gross, consumer nào chọn net
    tài liệu/tên metric và backfill cần thực hiện
    kế hoạch đổi latest, deprecation và dừng relation/lịch cũ

Phục hồi:
    quyền writer, snapshot có thẩm quyền và giới hạn rollback
    output/schema/consumer nào cần xử lý nếu candidate không đạt
```

Một báo cáo đạt cần nói rõ version nào đã được tạo/kiểm, bằng input nào, consumer nào đã chuyển và bản nào được phục vụ. Nếu một bước chưa thực hiện, ghi đúng trạng thái thay vì sao chép expected vào phần actual.

Trong fixture, giá trị dùng chung đến từ grain một order và các measure nền rõ nghĩa. V1 giữ gross semantics; v2 mở giao diện tường minh gross/discount/net; ref pin/latest điều khiển consumer chọn giao diện; contract schema và các kiểm chứng nghiệp vụ cùng bảo vệ đầu ra. Không có một thành phần đơn lẻ thay thế được những trách nhiệm còn lại.

Thiết kế version và hợp đồng giúp model dùng chung thay đổi mà không buộc mọi người chuyển cùng một lúc. Khi grain, semantics, phạm vi phục vụ và bằng chứng chuyển đổi được giữ rõ, tái sử dụng trở thành một cách duy trì định nghĩa dữ liệu ổn định qua nhiều consumer và nhiều lần phát hành.