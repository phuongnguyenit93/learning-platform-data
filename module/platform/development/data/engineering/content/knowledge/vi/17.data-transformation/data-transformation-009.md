# Quản lý logic dùng chung và tránh lặp định nghĩa chỉ số

Hai dashboard cùng ghi “giá trị đơn xác nhận” nhưng một nơi loại đơn test, một nơi còn lấy cả đơn pending. Cả hai query đều chạy và tổng đều có vẻ hợp lý. Khi từng nhóm tự sao chép điều kiện, logic dần khác nhau mà tên chỉ số vẫn giữ nguyên.

Dùng chung logic cần nhiều hơn một thư mục helper hoặc một macro. Phải xác định nghĩa chỉ số, grain, bộ lọc, trục thời gian, đơn vị, quy tắc join và version đầu ra; sau đó chọn cách thực thi có thể tái sử dụng, kiểm chứng và quản lý thay đổi. Bài này xây dựng cách làm cho warehouse/lakehouse, với SQL, dbt, Spark và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện sự lặp code và sự lặp/khác nghĩa trong định nghĩa chỉ số.
- Viết hợp đồng metric đủ rõ để nhiều consumer tính cùng kết quả.
- Tách canonical data, eligibility, aggregate và lớp phục vụ.
- Chọn model/view, hàm/macro hoặc semantic layer theo loại logic.
- Quản lý parameter, join, denominator, version và correction để tránh drift.
- Dùng fixture cùng lineage/dependency để thay đổi định nghĩa có kiểm chứng.

Ví dụ trong bài là dữ liệu giả định tự chứa. Các mô hình/code mô tả logic, không báo kết quả đã chạy trên một nền tảng hay phiên bản cụ thể.

## 2. Hai kiểu lặp cần giải quyết khác nhau

### 2.1. Lặp kỹ thuật

Một phép parse timestamp, chuẩn hóa mã theo hợp đồng hoặc áp một pattern ghi có thể xuất hiện ở nhiều job. Có thể dùng hàm/thư viện hoặc model chung nếu semantics phù hợp.

Mục tiêu là một quy tắc kỹ thuật được sửa, kiểm tra và dùng lại có kiểm soát. Nhưng gộp code không tự giải quyết việc hai sản phẩm thật sự cần hai nghĩa dữ liệu khác nhau.

### 2.2. Lặp định nghĩa nghiệp vụ

Các nhóm cùng tính một metric nhưng mỗi nơi tự viết lại status filter, test flag, time dimension hoặc denominator. Ngay cả khi dùng cùng SQL template, parameter tùy ý vẫn có thể tạo drift.

Một tên metric cần một hợp đồng có thể phân biệt với metric khác. “Revenue”, “active”, “valid” hoặc “latest” không đủ rõ nếu mỗi nơi hiểu một kiểu.

### 2.3. Khác nghĩa có chủ đích cần tên/phiên bản riêng

Giá trị đơn đang xác nhận khác giá trị gồm cả pending. Giá trị theo current status tại cutoff khác giá trị lịch sử as-of một ngày. Tổng theo ngày tạo đơn khác tổng theo ngày thanh toán.

Không cố ép các câu hỏi khác nhau vào một metric với hàng chục flag. Có thể dùng chung các thành phần dữ liệu/kỹ thuật nhưng công bố các định nghĩa riêng và owner rõ.

### 2.4. Một nguồn định nghĩa không tự là một bảng vật lý duy nhất

Có thể có nhiều representation hoặc materialization để phục vụ latency/tải khác nhau. Điều cần giữ chung là hợp đồng và cách chứng minh chúng tương đương trong phạm vi, không buộc mọi truy vấn phải đọc cùng một file/bảng dù mục tiêu khác.

Ngược lại, một bảng dùng chung nhưng consumer tự cộng/lọc/join khác nghĩa vẫn có thể tạo metric drift.

## 3. Hợp đồng của một metric

### 3.1. Những câu hỏi phải trả lời

| Thành phần | Nội dung cần xác định |
|---|---|
| ID/tên | Chỉ số này nhận diện điều gì, khác metric gần giống nào? |
| Grain đầu vào | Một row là order, line, event hay snapshot state? |
| Entity key | Duy nhất trong source/tenant/scope nào? |
| Eligibility | Status, test flag, loại operation và phần dữ liệu được tính |
| Measure/formula | SUM, COUNT, ratio hoặc phép khác; numerator/denominator |
| Unit/currency | Đơn vị và cách xử lý nhiều currency/precision |
| Time dimension | Ngày/kỳ nào, timezone và current/as-of semantics |
| Dimensions/joins | Được cắt theo field nào và quan hệ join ra sao? |
| Null/zero/pending | Giá trị 0, thiếu, lỗi và phần chưa đầy đủ có nghĩa gì? |
| Correction/replay | Dữ liệu cũ được sửa, delete hoặc phát lại tác động thế nào? |
| Version/owner | Ai quyết định nghĩa, ai triển khai và thay đổi theo quy trình nào? |
| Publication scope | Cutoff/revision nào được người dùng thấy và điều kiện đủ là gì? |

Một công thức ngắn như `SUM(amount)` chưa chứa đủ định nghĩa. Hai metric dùng cùng công thức nhưng khác grain hoặc time dimension vẫn có thể khác nhau.

### 3.2. Time semantics cần được ghi rõ

Với current order state, cancellation về sau có thể làm một cohort ngày cũ giảm giá trị nếu metric đọc current status. Một báo cáo lịch sử đóng kỳ có thể cần snapshot/as-of hoặc rule correction khác.

Không dùng cùng tên mà một nơi restate quá khứ còn nơi khác giữ ảnh đã chốt. Cần công bố chính sách và version/cutoff tương ứng.

### 3.3. Validity không là một filter tùy ý

Nếu amount bắt buộc bị thiếu, loại record đó rồi gọi phần còn lại là toàn nguồn sẽ che completeness. Phạm vi loại có thẩm quyền, dữ liệu lỗi và pending cần được phân biệt.

Một zero amount có thể hợp lệ và vẫn đóng góp vào count. Không gộp unknown thành 0 hoặc loại `amount <= 0` chỉ vì muốn average trông hợp lý.

## 4. Bộ dữ liệu đơn hàng giả định

### 4.1. Canonical input tại cutoff C

Có nguồn SHOP_A, tenant T01. `orders_current` đã có một row đúng theo key order trong scope và phản ánh current status tại cutoff giả định C. Không có duplicate/version conflict hoặc required field lỗi trong bộ chuẩn.

`order_business_date` là ngày ghi nhận đơn đã được chuẩn hóa theo hợp đồng nguồn. Các metric ví dụ nhóm cohort theo field này, đọc current state tại C. Region là thuộc tính đã được cung cấp theo cùng scope của bộ, không có join tham chiếu động cần suy thêm.

Amount là giá trị đơn theo currency ghi kèm. Các amount VND là số nguyên; USD 10 thuộc đơn vị USD của dòng đó và không được cộng như VND. Không làm FX, thanh toán, hoàn tiền hoặc kế toán doanh thu trong bài.

| Order | Business date | Status | Is test | Currency | Amount | Region |
|---|---|---|---|---|---:|---|
| O101 | 2026-06-15 | CONFIRMED | false | VND | 100000 | NORTH |
| O102 | 2026-06-15 | CANCELLED | false | VND | 200000 | NORTH |
| O103 | 2026-06-15 | CONFIRMED | true | VND | 300000 | SOUTH |
| O104 | 2026-06-15 | CONFIRMED | false | VND | 150000 | SOUTH |
| O105 | 2026-06-15 | PENDING | false | VND | 80000 | SOUTH |
| O106 | 2026-06-16 | CONFIRMED | false | VND | 120000 | NORTH |
| O107 | 2026-06-15 | CONFIRMED | false | USD | 10 | SOUTH |
| O108 | 2026-06-15 | CONFIRMED | false | VND | 0 | SOUTH |

O108 là đơn giá trị 0 hợp lệ theo hợp đồng giả định. Nó vẫn là một đơn xác nhận, không phải dữ liệu thiếu.

### 4.2. Định nghĩa dùng chung của bài

Metric ID `confirmed_order_amount_vnd`, definition version 1:

```text
Input: canonical orders_current tại cutoff đã xác nhận
Grain: một order trong source/tenant
Eligible: status = CONFIRMED, is_test = false, currency = VND
Measure: SUM amount của eligible orders
Time dimension: order_business_date
Current/as-of: current status tại cutoff, không phải lịch sử đóng kỳ độc lập
Zero: amount 0 hợp lệ, có tính vào order count
```

Metric `confirmed_order_count_vnd` dùng chính tập eligible đó và đếm order theo grain đã bảo đảm. Metric average là amount metric chia cho count metric cùng scope, không là một filter mới.

### 4.3. Các order được tính

Eligible là O101, O104, O106, O108. O102 bị loại do CANCELLED; O103 do test; O105 do PENDING; O107 ngoài currency scope VND.

Kết quả toàn scope C: amount 370000 VND, count 4, average amount 92500 VND/order. Đây là giá trị đơn CONFIRMED theo hợp đồng của bài, không tự là doanh thu kế toán hay dòng tiền đã nhận.

## 5. Đặt logic eligibility ở một nơi có hợp đồng

### 5.1. Canonical data trước metric

`orders_current` phải giữ đúng một row/key theo hợp đồng nguồn/version. Nếu đầu vào là event history nhiều ảnh order, metric không được SUM mọi ảnh rồi gọi là current amount.

Lớp canonical giải quyết identity/state/schema theo phạm vi; lớp metric quyết định eligibility và phép tính. Tách hai trách nhiệm giúp nhiều metric dùng cùng dữ liệu đáng tin cậy mà không phải lặp logic CDC/dedup ở từng dashboard.

### 5.2. Relation eligible minh họa

```sql
CREATE VIEW eligible_confirmed_vnd_orders AS
SELECT
    source_system,
    tenant_id,
    order_id,
    order_business_date,
    region,
    amount AS amount_vnd
FROM orders_current
WHERE status = 'CONFIRMED'
  AND is_test = false
  AND currency = 'VND';
```

Đây là SQL logic cho input đã đạt hợp đồng của bộ chuẩn. Nếu required fields có NULL/lỗi trong nguồn thực, cần quality/pending/completeness policy trước khi metric được công bố; không để SQL filter tự biến unknown thành “đúng là ngoài phạm vi”.

View này là một hình thức hiện thực. Có thể dùng model/materialized relation hoặc layer phù hợp khác, miễn consumer dùng cùng hợp đồng và không tự đổi nghĩa.

### 5.3. Không copy predicate ra mọi nơi

Nếu báo cáo A/B cùng dùng metric này, chúng nên dùng relation/definition chung và áp dimension scope được phép. Khi rule đổi, có một nơi được review và một dependency graph để biết consumer nào ảnh hưởng.

Nếu consumer vẫn đọc source rồi tự viết status/test/currency filter, việc có một view ở repo không tự ngăn drift. Cần cách truy cập, tài liệu và kiểm chứng adoption tương ứng.

### 5.4. Chọn field rõ thay SELECT *

Field list và unit rõ giúp schema evolution có thể review. Một cột mới ở source không tự nên trở thành dimension được phép cho mọi metric.

Giữ source/tenant scope trong key khi mã order chỉ duy nhất trong phạm vi đó. Cùng tên order_id ở nhiều hệ thống không tự là một đơn chung.

## 6. Aggregate dùng chung và kết quả tham chiếu

### 6.1. Query theo ngày

```sql
SELECT
    order_business_date,
    SUM(amount_vnd) AS confirmed_amount_vnd,
    COUNT(*) AS confirmed_order_count
FROM eligible_confirmed_vnd_orders
GROUP BY order_business_date;
```

COUNT(*) đúng ở đây vì relation có grain một eligible order. Nếu bị join nhân row, điều kiện đó không còn tự đúng.

### 6.2. Bảng kết quả

| Business date | Eligible orders | Amount, VND | Count | Average, VND/order |
|---|---|---:|---:|---:|
| 2026-06-15 | O101, O104, O108 | 250000 | 3 | khoảng 83333,33 |
| 2026-06-16 | O106 | 120000 | 1 | 120000 |
| Toàn scope | Bốn order eligible | 370000 | 4 | 92500 |

Theo region: NORTH có O101/O106, amount 220000/count 2; SOUTH có O104/O108, amount 150000/count 2.

### 6.3. Những bản sao định nghĩa dễ lệch

| Logic ở consumer | Hệ quả trên bộ dữ liệu |
|---|---|
| Lấy cả PENDING, chỉ loại CANCELLED/test/ngoại tệ | Thêm O105 80000, thành amount 450000/count 5 |
| Thêm điều kiện amount > 0 | Amount vẫn 370000 nhưng count còn 3, average bị đổi |
| Chỉ lọc CONFIRMED, quên test/currency | Lẫn O103 test và O107 USD, không còn metric VND đã định nghĩa |
| Chọn current/as-of khác nhau mà giữ cùng tên | Có thể khác history/correction khi trạng thái nguồn đổi |

Một định nghĩa gồm pending có thể là một sản phẩm có ích, nhưng phải được đặt tên/hợp đồng riêng. Không gọi nó cùng metric ID rồi coi chênh lệch là lỗi số học.
## 7. Chỉ số dẫn xuất phải dùng cùng các thành phần

### 7.1. Average không cần một bộ lọc mới

Giữ amount numerator và order-count denominator từ cùng relation/cutoff/dimension scope:

```sql
WITH components AS (
    SELECT
        order_business_date,
        SUM(amount_vnd) AS amount_numerator,
        COUNT(*) AS order_denominator
    FROM eligible_confirmed_vnd_orders
    GROUP BY order_business_date
)
SELECT
    order_business_date,
    amount_numerator,
    order_denominator,
    CAST(amount_numerator AS DECIMAL(20, 4))
        / NULLIF(order_denominator, 0) AS average_amount_vnd
FROM components;
```

Precision/rounding đầu ra cần chọn theo dialect và hợp đồng thực tế. NULLIF diễn tả average không xác định khi không có order; không tự đổi thành 0 rồi gọi là một giá trị đã quan sát.

### 7.2. Không average các average không trọng số

Hai ngày có daily average khoảng 83333,33 và 120000, nhưng số order lần lượt ba và một. Trung bình hai average khoảng 101666,67, không phải average toàn scope 92500.

Tính toàn scope bằng `SUM(amount_numerator) / SUM(order_denominator)` trên các phần không chồng phù hợp. Giữ components giúp nhiều consumer roll up đúng mà không tự phát minh công thức khác.

### 7.3. Zero amount tác động denominator

O108 đóng góp 0 vào amount nhưng 1 vào count. Nếu một consumer dùng `amount > 0`, amount vẫn 370000, count còn ba và average thành khoảng 123333,33.

Một kiểm tra chỉ SUM sẽ không phát hiện drift này. Fixture cần expected eligible IDs, count và derived metric, không chỉ một tổng.

### 7.4. Dimension filter phải có semantics nhất quán

NORTH có amount 220000 và count hai, average 110000. Nếu numerator được lọc NORTH nhưng denominator vẫn dùng bốn order toàn scope, kết quả 55000 không phải average NORTH.

Một ratio chủ ý dùng denominator toàn scope có thể hợp lệ cho câu hỏi khác, nhưng phải có metric definition riêng. Helper chung không được âm thầm áp một filter cho tử mà không cho mẫu, hoặc ngược lại.

## 8. Chọn hình thức tái sử dụng theo loại logic

| Hình thức | Phù hợp để xem xét | Giới hạn cần hiểu |
|---|---|---|
| Canonical model/relation | Chuẩn hóa grain, state, key, schema đáng tin cậy | Không tự định nghĩa mọi metric downstream |
| Eligibility model/view | Một tập dữ liệu thỏa cùng business predicate | Consumer có thể làm sai nếu join/lọc thêm ngoài hợp đồng |
| Aggregate model | Components theo grain phục vụ ổn định | Roll-up cần đúng tính cộng và scope |
| Macro/template | Sinh SQL/kết cấu lặp từ một nguồn code | Text được sinh ở nhiều nơi vẫn có parameter/semantics drift |
| Hàm/UDF/thư viện | Logic giá trị có hợp đồng rõ, parse/normalize/derive phù hợp | Có thể che lineage/optimizer và không tự kiểm soát grain join |
| Semantic/metric layer khi có | Quản lý formula, dimensions, joins và query theo catalog | Phạm vi/năng lực phải được xác minh và consumer phải sử dụng đúng |

Không nhất thiết chọn tất cả. Một vài relation rõ với metric catalog có thể đủ cho một phạm vi nhỏ; một tổ chức nhiều engine/consumer có thể cần cơ chế quản trị/thực thi rộng hơn.

### 8.1. Tách logic theo trách nhiệm

Một module parse timestamp không nên đồng thời quyết định đơn hàng nào thuộc một metric. Một model current orders không nên ép mọi consumer vào một nghĩa “doanh thu” duy nhất nếu domain có nhiều câu hỏi khác nhau.

Tách thành phần theo hợp đồng giúp reuse đúng cấp và giảm helper có quá nhiều flag. Nhưng không tạo hàng chục lớp mỏng không có ý nghĩa chỉ để tránh một dòng SQL lặp.

### 8.2. Macro là một nguồn code, không tự là một nguồn nghĩa

Một macro có `include_test`, `include_pending`, `currency`, `time_field` tùy ý có thể tạo ra nhiều metric khác nhau dưới cùng alias. Việc predicate chỉ nằm trong một file chưa ngăn consumer gọi với giá trị đổi nghĩa.

Catalog/metric ID cần cố định hoặc kiểm soát các lựa chọn ảnh hưởng definition. Code generation phải giữ metadata tham số thực đã dùng và dependency tương ứng.

### 8.3. UDF cần interface rõ

Nếu dùng hàm, xác định kiểu/unit/null policy, nguồn reference và tính xác định. Một hàm lấy current time hoặc current lookup có thể cho output khác khi replay.

Business aggregate không chỉ là phép biến đổi một value. Grain, join và filter của query vẫn có thể làm kết quả khác dù mọi row đều gọi cùng UDF.

### 8.4. Materialization là quyết định thực thi

View, bảng materialized hoặc aggregate được cache có thể phục vụ cùng definition. Cần kiểm chứng data cutoff, freshness và correction propagation; một bản cache cũ không tự tương đương view ở cutoff mới.

Không đánh đồng thay cách lưu/chạy với thay nghĩa metric. Ghi code/materialization version và definition version theo vai trò của chúng.

## 9. Parameter và phạm vi được phép

### 9.1. Scope parameter không nhất thiết đổi definition

Một yêu cầu theo region NORTH hoặc business date 15/06 có thể là dimension scope của metric đã công bố. Predicate eligibility và formula vẫn giữ nguyên.

Kết quả cần ghi scope để không so tổng NORTH với tổng toàn nguồn như cùng một câu hỏi. Parameter hợp lệ vẫn phải được validate theo dimension/type được phép.

### 9.2. Tham số ảnh hưởng nghĩa cần được quản lý

Thêm PENDING, bật test, đổi currency hoặc dùng ngày khác có thể đổi metric semantics. Có thể cần metric ID/definition version khác, hoặc một hợp đồng parameterized thật rõ mà mọi kết quả đều nhận diện đủ parameter.

Không để giá trị mặc định của helper trở thành một quyết định nghiệp vụ ẩn. Khi default thay, nhiều consumer có thể đổi kết quả mà không thấy query của họ thay.

### 9.3. Đừng biến toàn bộ định nghĩa thành cờ bật/tắt

Một số scope là hợp lệ cho nhiều metric, nhưng không phải mọi biến thể phải được mở trong một interface. Các tổ hợp không có nghĩa có thể tạo số liệu khó giải thích và không có owner.

Tạo một số sản phẩm có tên/hợp đồng rõ khi cần. Dùng chung parser/canonical components, không bắt buộc dùng chung một metric ID cho mọi ý định.

### 9.4. Null và unknown parameters

Một region không tồn tại hoặc date thiếu không tự có nghĩa “toàn bộ”. Một currency unknown không tự là VND. Cần policy lỗi/empty scope/unknown rõ.

Giữ trace parameter và version cấu hình để tái lập. Một request UI/ad hoc phải biết nó gọi definition nào, không chỉ tên cột hiển thị gần giống.

## 10. Dùng chung metric nhưng join vẫn có thể nhân số

### 10.1. Bridge tags giả định

Xét thêm bảng tags cho các order eligible, cùng scope nguồn/tenant:

| Order | Tag |
|---|---|
| O101 | mobile |
| O101 | new_customer |
| O104 | mobile |
| O106 | mobile |
| O106 | returning |
| O108 | promo |

Một order có thể nhiều tag. Đây là quan hệ nhiều membership, không phải dimension một row/order.

### 10.2. Join trực tiếp làm metric đổi grain

Join eligible orders với tags tạo sáu row. O101 amount 100000 và O106 120000 mỗi order lặp hai lần; SUM amount sau join là 590000, thay vì 370000.

COUNT DISTINCT order có thể vẫn là bốn, nên kiểm tra distinct count riêng không đủ bảo vệ SUM. Nếu lấy 590000 chia count distinct bốn, average cũng sai.

Đặt logic eligibility ở một view không tự ngăn consumer join sai cardinality sau đó. Allowed joins và grain phải thuộc contract metric/query layer.

### 10.3. Lọc membership mà không nhân fact

Nếu câu hỏi là metric cho các order có tag mobile, có thể dùng semijoin/EXISTS theo key đầy đủ thay vì đưa mọi tag row vào fact aggregation:

```sql
SELECT
    SUM(o.amount_vnd) AS confirmed_amount_vnd,
    COUNT(*) AS confirmed_order_count
FROM eligible_confirmed_vnd_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_tags AS t
    WHERE t.source_system = o.source_system
      AND t.tenant_id = o.tenant_id
      AND t.order_id = o.order_id
      AND t.tag = 'mobile'
);
```

Trong bộ này, scope mobile có O101/O104/O106, amount 370000/count 3. Amount tình cờ bằng toàn scope vì O108 ngoài tag mobile có amount 0; count vẫn khác đúng nghĩa scope.

### 10.4. Nhóm theo tag có membership chồng

Nếu mỗi tag nhận toàn bộ amount của order thuộc tag, tổng các tag có thể là 590000. Đó là kết quả membership chồng, không phải grand total unique orders.

Nếu sản phẩm muốn số liệu phân bổ cộng được qua tag, phải có rule allocation và metric name/unit semantics riêng. Không tự chia đều hoặc dùng SUM DISTINCT amount để chữa mọi duplication; hai order thật có thể cùng amount và vẫn phải được cộng cả hai.

### 10.5. Dimension history cũng cần hợp đồng

Một customer/region dimension có nhiều version có thể nhân fact nếu không join đúng hiệu lực. Current dimension và as-of dimension còn trả lời hai câu hỏi khác nhau.

Metric catalog cần allowed join, cardinality, temporal policy và phạm vi identity. Một query đúng formula nhưng dùng sai version tham chiếu vẫn là kết quả sai.

## 11. Version định nghĩa và correction dữ liệu

### 11.1. Code release khác definition version

Tối ưu SQL mà giữ cùng eligibility/formula/scope có thể là code release mới của cùng definition, sau khi đã kiểm chứng tương đương. Đổi status, unit, grain hoặc time policy có thể là thay đổi definition.

Không có một quy tắc số version chung buộc mọi tổ chức dùng cùng dạng. Điều quan trọng là lịch sử quyết định, compatibility và output metadata đủ để người dùng biết nghĩa nào đang được tính.

### 11.2. Dữ liệu đổi không tự là định nghĩa đổi

Xét nhánh input mới tại cutoff D: O104 chuyển từ CONFIRMED sang CANCELLED, các order khác giữ như C. Theo definition version 1 đọc current status, total mới là 220000/count 3.

Cohort ngày 15 đổi từ 250000/count 3 thành 100000/count 2; O106 ngày 16 vẫn 120000/count 1. Đây là restatement theo chính sách current-at-cutoff của definition, không phải predicate bị sửa.

Nếu một sản phẩm muốn giữ ảnh as-of C, nó cần snapshot/history contract phù hợp. Không so ảnh C và current D rồi gọi đó là metric drift mà bỏ qua input cutoff.

### 11.3. Definition đổi tại cùng input cutoff

Một definition mới cho phép cả PENDING tại C sẽ có 450000/count 5 theo dữ kiện. Đó là đổi nghĩa phạm vi, không phải correction nguồn hoặc tối ưu code.

Giữ metric/version riêng và quyết định backfill/công bố lịch sử. Không gộp output của definition cũ/mới vào cùng bảng append mà consumer SUM cả hai.

### 11.4. Compatibility của consumer

Đổi grain, column type, denominator, zero/null behavior hoặc date attribution có thể ảnh hưởng downstream dù tên cột không đổi. Cần đánh giá dependency và cách consumer roll up/filter/join.

Một alias mới không tự làm mọi report/cache/model đã chuyển. Publication/freshness và metadata version cần được xác minh ở phạm vi sản phẩm.

## 12. Chuyển các bản sao về định nghĩa dùng chung

### 12.1. Kiểm kê và phân loại trước khi thay

Tìm các query/model/report có tên hoặc predicate gần metric mục tiêu, rồi review nghĩa thực. Có thể có bản sao sai, bản cũ cần retire hoặc một metric khác đúng mục đích nhưng đang trùng tên.

Không thay mọi biểu thức `SUM(amount)` bằng một helper mà chưa xem grain, time/currency và consumer intent. Giảm số đoạn code không tự là giảm số định nghĩa mâu thuẫn.

### 12.2. Xây dựng một contract và reference implementation

Chọn owner, canonical input, eligibility/components và metric IDs. Tạo implementation tham chiếu cùng fixture/oracle, allowed dimensions/joins, null/zero và correction policy.

Trong bộ này, expected IDs là O101/O104/O106/O108; amount 370000/count 4/average 92500 tại C. Những facts này giúp kiểm tra nhiều cách thực thi có cùng nghĩa.

### 12.3. Đối chiếu consumer ở cùng scope

So cùng input cutoff, definition version, dimensions và reference semantics. Nếu một report đang tính cả PENDING, cần quyết định nó chuyển về definition chính hay được đặt metric khác, không chỉ sửa expected cho khớp.

Đối chiếu key membership, numerator, denominator, daily/region slices và zero case. Một total amount khớp có thể che count/average hoặc join khác nghĩa.

### 12.4. Cutover có dependency và output version

Chuyển từng dependency qua relation/metric definition chính, xử lý materialization/schema/backfill theo kế hoạch. Giữ lineage và evidence để biết output nào đã chuyển.

Nếu definition có nghĩa mới, thông tin thay đổi cần nêu điều kiện và ảnh hưởng dữ liệu theo hợp đồng sản phẩm. Retire local definition khi không còn consumer phụ thuộc; không để hai nguồn cùng được coi là canonical vô thời hạn mà không có mapping.

### 12.5. Không làm regression bằng một default mới

Sau khi centralize, thay default helper hoặc field mapping vẫn có thể ảnh hưởng nhiều nơi. Change review cần danh sách downstream, fixture, oracle và phạm vi rebuild/publication.

Theo dõi phiên bản artifact thực dùng của các consumer. Một thư viện trung tâm đã được sửa không chứng minh mọi job chạy bản mới hoặc cùng definition.
## 13. Kiểm chứng định nghĩa bằng fixture và oracle độc lập

### 13.1. Fixture phải kiểm tra nghĩa, không chỉ syntax

Bộ dữ liệu của bài có các ranh giới cần thiết: CONFIRMED/CANCELLED/PENDING, test, ngoại tệ, zero amount, nhiều ngày và tag một–nhiều. Chúng giúp phát hiện predicate/denominator/join drift mà một tập chỉ gồm các đơn dương đã xác nhận không phát hiện được.

Expected membership nên được nêu độc lập: `{O101, O104, O106, O108}` tại C. Một kiểm tra viết lại nguyên predicate của implementation có thể lặp cùng lỗi mà không phát hiện.

### 13.2. Kiểm tra components cùng derived outputs

Đối chiếu ít nhất:

```text
Eligible order keys: đúng bốn key trong scope C
Amount numerator: 370000 VND
Order denominator: 4
Average: 92500 VND/order

Ngày 15: 250000 / 3
Ngày 16: 120000 / 1
NORTH: 220000 / 2
SOUTH: 150000 / 2
```

Kiểm tra cả count zero case và các lát cắt giúp tránh total khớp do bù trừ. Nếu dùng approximation cho một metric khác, cần hợp đồng sai số/phương pháp riêng, không tự thay metric exact bằng approximate mà giữ cùng lời hứa.

### 13.3. Empty scope, NULL và coverage

Cần đặt policy cho scope không có eligible order sau khi nguồn đã được xác nhận đầy đủ. Một hợp đồng có thể chọn amount total = 0, count = 0 và average = NULL vì không có mẫu số.

SQL scalar có thể cần COALESCE ở SUM để diễn tả total của tập rỗng theo policy này; GROUP BY không tự tạo row cho mọi ngày/region không có record. Nếu cần calendar grid, nó là một projection có điều kiện completeness riêng.

Nguồn chưa đủ hoặc required amount chưa biết không phải empty set đã xác nhận. Không dùng COALESCE như cách biến unknown/pending thành tổng đủ bằng 0.

### 13.4. So sánh nhiều implementation cùng definition

Nếu cùng metric có implementation ở SQL warehouse và Spark, dùng cùng input snapshot/cutoff, contract và oracle. Kiểm tra precision, null, date attribution, bool/enum, dedup/grain và join semantics tương ứng.

Không chỉ so một total trên dữ liệu production rồi coi mọi trường hợp tương đương. Cũng không yêu cầu cách triển khai vật lý giống nhau khi cả hai đáp ứng cùng hợp đồng đã kiểm chứng.

### 13.5. Current correction và definition change là hai ca riêng

Nhánh O104 CANCELLED tại D cần cho 220000/count 3 dưới cùng definition V1. Nhánh cho phép PENDING tại C cần 450000/count 5 dưới definition khác.

Không trộn hai nhánh vào một expected hoặc thay input mà không ghi cutoff. Một chênh lệch cần được phân loại do dữ liệu, scope, reference, materialization freshness hay semantics.

## 14. Catalog, owner và một nguồn logic thực thi

### 14.1. Metadata minh họa

YAML sau là một catalog logic của bài, không phải cấu hình có thể gửi nguyên xi vào mọi semantic tool:

```yaml
metric_id: confirmed_order_amount_vnd
definition_version: 1
owner: orders_domain
eligibility_relation: eligible_confirmed_vnd_orders
entity_grain:
  - source_system
  - tenant_id
  - order_id
measure: amount_vnd
aggregation: SUM
unit: VND
time_dimension: order_business_date
source_state_policy: CURRENT_AT_DECLARED_CUTOFF
allowed_dimensions:
  - order_business_date
  - region
zero_amount_policy: INCLUDED
required_unknown_policy: BLOCK_COMPLETENESS
```

Runtime result còn cần input cutoff, dimension scope, artifact/config version và output revision. Không đưa một cutoff C cố định vào definition rồi quên nó thay đổi khi dữ liệu tiến.

### 14.2. Catalog tham chiếu, không tạo một predicate độc lập khác

Trong cách hiện thực của ví dụ, predicate thực thi nằm ở relation eligibility; catalog tham chiếu relation đó và mô tả hợp đồng. Nếu một semantic compiler là nguồn predicate có thẩm quyền, SQL có thể được sinh từ đó theo thiết kế khác.

Chọn rõ nguồn logic thực thi cho từng thành phần. Hai bản SQL/YAML được sửa tay riêng không tự đồng bộ chỉ vì cùng nằm trong repo; documentation và generated artifacts cần có quy trình giữ tương ứng.

### 14.3. Owner quyết định nghĩa, implementation owner giữ kỹ thuật

Domain owner cần xác nhận status, zero/test, time và correction semantics. Data/analytics engineer có thể sở hữu model/query/runtime. Consumer owner cần biết cách dùng đúng grain/scope.

Không để mọi thay đổi business rule thành một quyết định riêng của người sửa SQL cuối cùng. Cũng không giao một catalog không có người xử lý khi consumer thấy chênh dữ liệu.

### 14.4. Lineage và dependency là công cụ thay đổi

Giữ quan hệ metric → components/eligibility → canonical source, cùng allowed dimensions/joins và downstream models/reports. Khi đổi rule, có thể liệt kê scope đầu ra cần đối chiếu hoặc rebuild.

Lineage không tự chứng minh công thức đúng, nhưng giúp điều tra một consumer còn dùng local copy hoặc artifact cũ. Kết quả nên mang metric/definition/scope metadata thay vì chỉ một nhãn hiển thị mơ hồ.

### 14.5. Deprecation có đường chuyển

Khi metric cũ được thay, nêu bản thay thế, khác nghĩa và scope/history ảnh hưởng. Consumer có thể cần backfill, schema thay đổi hoặc query khác.

Không giữ hai alias “canonical” mâu thuẫn không thời hạn. Nếu hai metric khác mục đích vẫn cần tồn tại, đặt tên/contract để người dùng hiểu sự khác nhau.

## 15. Reuse logic khác reuse compute

### 15.1. Một view không tự tính một lần cho mọi consumer

Nhiều query có thể dùng cùng view và vẫn chạy compute riêng theo engine/caching. Việc centralize định nghĩa giải quyết consistency trước; tối ưu materialization là quyết định thực thi khác.

Nếu cần aggregate materialized, xác định grain, freshness, correction propagation và source cutoff. Cache không có metadata đủ có thể làm cùng definition cho hai kết quả vì đang ở hai mốc dữ liệu khác nhau.

### 15.2. Aggregate dùng chung phải đủ cho cách roll up

Giữ numerator/denominator cho average. Distinct hoặc metric không cộng được cần raw/state/thuật toán phù hợp. Một bảng daily average-only không tự đủ để tính average tháng chính xác.

Không build một bảng rộng chứa mọi dimension chỉ để tránh mọi query khác; cardinality, joins và update cost có thể tăng mạnh. Chọn grain từ nhu cầu được hỗ trợ và giữ lineage tới phần detail cần thiết.

### 15.3. Macro/UDF có thể ảnh hưởng query plan

Cách inline, pushdown, tối ưu hoặc materialize tùy engine và loại logic. Đo trên workload thật thay vì mặc định abstraction nào cũng miễn phí hoặc luôn chậm.

Một tối ưu phải giữ cùng semantics ở null, precision, timezone, filter và join. Nếu thay nghĩa để giảm chi phí, đó là thay definition/service contract cần được quản lý.

### 15.4. Đừng làm shared component thành điểm thay đổi không kiểm soát

Một helper dùng bởi nhiều job có blast radius rộng. Pin artifact/version hoặc dùng cơ chế phát hành tương thích để biết consumer nào đã đổi.

Thay một default âm thầm có thể tạo drift đồng loạt. Giữ changelog/evidence và dependency scope để roll-forward/rollback có căn cứ, không chỉ dựa vào việc package import thành công.

## 16. SQL, dbt, Spark, lakehouse và DataOps

### 16.1. dbt và model dependencies

Có thể đặt canonical state, eligibility và aggregate components trong các model có dependency rõ; dùng macro cho những mẫu code phù hợp. Chọn materialization từ freshness/cost/replay theo nền tảng dùng thực tế.

Một macro chung không thay business contract hoặc allowed joins. Model tests/checks cần grain, fixture, zero/null và category membership phù hợp, không chỉ not-null mọi cột.

Nếu current order O104 bị hủy tại kỳ cũ, incremental logic phải xử lý affected cohort hoặc revision cần thiết. Chỉ chọn business dates mới sẽ bỏ restatement mà definition hiện tại yêu cầu.

### 16.2. Spark và đường streaming

Nếu canonical state được dựng bằng Spark/engine streaming, giữ source version/delete-state và checkpoint/sink semantics phù hợp. Filter CONFIRMED trước khi áp cancellation có thể để một ảnh confirmed cũ sống mãi trong canonical input.

Shared metric relation không sửa được upstream state sai. Capture progress, applied scope và publication phải có evidence; RUNNING hoặc offset cao không tự chứng minh canonical table đã đủ.

Nếu cùng definition thực thi ở nhiều engine, dùng conformance fixtures và type/time semantics được quản lý. Tên hàm hoặc alias giống nhau không tự đảm bảo kết quả giống nhau.

### 16.3. Lakehouse và output representations

Giữ metric definition/output revision/source cutoff trong metadata phù hợp. Long aggregate, wide report và cached representation có thể cùng biểu diễn một metric, không được cộng chúng như các nguồn giao dịch độc lập.

Ghi qua engine/giao thức bảng/catalog tương thích. Live/backfill/rebuild cần ownership và retry semantics để không append nhiều ảnh aggregate cùng key rồi consumer SUM lặp.

Nếu nhiều bảng/components phải cùng cutoff, cần commit/publication mechanism tương ứng. Numerator mới và denominator cũ có thể tạo ratio sai dù từng bảng riêng đều đúng.

### 16.4. DataOps quản lý nghĩa và vận hành cùng nhau

Lưu artifact/config, metric/definition, input/reference scope, dependency, owner và publication state. Khi kết quả đổi, có thể phân loại do source correction, scope, code hoặc definition change.

Theo dõi mismatches giữa implementation, stale materialization, unknown/pending, schema/metric usage và consumer còn dùng definition đã deprecate. Missing metric evidence phải là không biết, không phải zero mismatch.

Automation có thể dựng metadata, chạy kiểm tra được yêu cầu và hỗ trợ migration trong phạm vi được phép. Không tự sửa status/test/currency filter để làm hai dashboard bằng nhau mà chưa xác nhận chúng có cùng ý nghĩa cần tính.

## 17. Tình huống nghiệm thu logic dùng chung

Các ca dưới là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả đã chạy. Mỗi ca cần metric/version, input/cutoff, scope, expected output và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Bộ chuẩn tại C | Membership bốn order, amount 370000/count 4/average 92500 |
| CANCELLED và PENDING | Không vào V1, không bị local filter khác nghĩa đưa vào |
| Test order | Không vào product production của metric |
| Ngoại tệ | Không trộn USD 10 như VND hoặc tự FX |
| Zero order O108 | Vẫn đếm; kiểm tra count/average phát hiện filter amount > 0 |
| Daily roll-up average | Dùng tổng numerator/denominator, không AVG daily AVG |
| Scope NORTH | Numerator 220000, denominator 2 và scope metadata cùng nghĩa |
| Tag bridge nhiều membership | SUM không bị nhân ở metric unique orders; overlap được diễn giải đúng |
| Empty scope đã đủ nguồn | Total/count/average theo contract, không lẫn unknown/pending |
| Required field unknown | Completeness không bị che bởi SQL filter hoặc COALESCE |
| O104 cancellation tại D | Current metric restate đúng 220000/count 3 theo V1 |
| Definition cho phép pending tại C | Có identity/version khác, expected 450000/count 5 |
| Nhiều implementation | Cùng contract/input/scope cho cùng results trong precision đã hứa |
| Consumer artifact cũ/local copy | Dependency/evidence phát hiện chưa dùng định nghĩa mới |
| Cache/model khác cutoff | Không kết luận drift formula trước khi kiểm tra freshness/scope |
| Correction hoặc retry output | Key/revision giữ một ảnh current đúng, không nhân aggregate |

Kiểm tra key membership và thành phần, không chỉ một total cuối. Hai lỗi có thể bù nhau hoặc amount không đổi trong khi zero-order count đã sai.

Các nhánh C, D và definition khác là những ca riêng; không cộng totals của chúng. Kiểm thử hữu hạn không thay bảo đảm của engine/sink hoặc chứng minh mọi lịch thay đổi và đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Viết định nghĩa

Hãy nêu grain, key scope, eligibility, unit, time dimension, current/as-of policy và zero policy của `confirmed_order_amount_vnd` V1.

Vì sao chỉ một dòng `SUM(amount)` hoặc một helper chung chưa đủ để xác định metric?

### Bài 2: Bộ dữ liệu tại C

Order nào eligible, order nào bị loại và vì sao? Tính amount, count và average toàn scope, theo hai ngày và theo NORTH/SOUTH.

Một report thêm PENDING hoặc loại amount 0 sẽ đổi kết quả nào?

### Bài 3: Chỉ số dẫn xuất

Vì sao average toàn scope là 92500 mà không là trung bình hai daily average? NORTH cần denominator nào?

Nếu numerator NORTH là 220000 nhưng dùng denominator toàn scope 4, con số nào xuất hiện và nó có phải average NORTH không?

### Bài 4: Macro và parameter

Một macro có các flag include_test/include_pending/time_field/currency tùy ý nhưng luôn xuất alias `confirmed_order_amount`. Rủi ro về định nghĩa là gì?

Region/date scope có thể được phép mà không đổi formula ra sao? Parameter nào/giá trị nào cần được nhận diện như đổi nghĩa hoặc định nghĩa parameterized có quản trị?

### Bài 5: Join và tag

Eligible orders join toàn bộ bảng tag tạo bao nhiêu row và SUM amount bao nhiêu? COUNT DISTINCT order còn bốn có đủ chứng minh SUM đúng không?

Nếu muốn metric cho tag mobile mà không nhân fact, có thể dùng logic nào? Vì sao tổng các tag overlap không phải grand total unique orders?

### Bài 6: Dữ liệu đổi và định nghĩa đổi

Tại D, chỉ O104 chuyển CANCELLED, V1 có amount/count bao nhiêu và ngày 15 thay đổi thế nào? Đây có tự là definition drift không?

Nếu giữ input C nhưng cho phép PENDING, kết quả nào cần metric/version riêng? Code release tối ưu giữ nguyên nghĩa có nhất thiết cùng loại thay đổi với hai ca đó không?

### Bài 7: Governance và triển khai

Nêu những gì cần giữ trong catalog/dependency/result metadata để chuyển các local copies sang một định nghĩa chung. Vì sao hai bản YAML/SQL sửa tay độc lập chưa tự là một nguồn định nghĩa?

Một view trung tâm có tự đảm bảo chỉ compute một lần, mọi cache cùng cutoff hoặc mọi consumer đã dùng artifact mới không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Input một current order trong source/tenant; eligible CONFIRMED, is_test false, currency VND; SUM amount VND; time dimension order_business_date, current status tại cutoff; amount 0 hợp lệ và được count. Grain/schema/quality/upstream cùng allowed joins/dimensions còn cần contract. Một SUM hoặc helper không nói đủ các ranh giới, unit, thời gian và completeness.

**Bài 2:** Eligible O101/O104/O106/O108. O102 cancelled, O103 test, O105 pending, O107 USD ngoài scope. Toàn C 370000/count 4/average 92500. Ngày 15 là 250000/count 3/average khoảng 83333,33; ngày 16 là 120000/count 1/average 120000. NORTH 220000/count 2/average 110000; SOUTH 150000/count 2/average 75000. Thêm pending thành 450000/count 5; loại zero vẫn 370000 nhưng count 3 và average khoảng 123333,33.

**Bài 3:** Hai ngày có count ba và một, nên dùng 370000/4 thay vì trung bình không trọng số hai average khoảng 101666,67. NORTH denominator là hai order cùng scope. Dùng bốn cho 220000 ra 55000, không là average NORTH; nếu muốn một ratio với denominator toàn scope phải định nghĩa câu hỏi khác rõ.

**Bài 4:** Cùng alias có thể đại diện nhiều eligibility/unit/time semantics, nên tập trung source code vẫn có drift nghĩa. Region/date có thể là dimension scope đã được hợp đồng hỗ trợ, áp nhất quán numerator/denominator và ghi metadata. Những thay đổi status/test/currency/time policy cần metric/version hoặc parameter contract đủ rõ, không dùng default ẩn làm quyết định nghiệp vụ.

**Bài 5:** Join tạo sáu row và SUM 590000 vì O101/O106 lặp hai lần. Distinct count bốn không sửa SUM. Có thể dùng EXISTS/semijoin theo key để lấy mobile: O101/O104/O106, amount 370000/count 3. Một order ở nhiều tag đóng góp vào nhiều nhóm, nên cộng tags có membership chồng; cần allocation metric riêng nếu muốn cộng được qua các tag.

**Bài 6:** D theo V1 là 220000/count 3, ngày 15 thành 100000/count 2 do O104 không eligible. Đó là dữ liệu/current cutoff đổi theo policy, không tự là predicate drift. Cho pending tại C là đổi definition, expected 450000/count 5. Tối ưu code giữ nghĩa là thay implementation cần kiểm chứng tương đương, khác với source correction hoặc định nghĩa mới.

**Bài 7:** Giữ metric/definition/owner, eligibility/components, grain/key, unit/time/null/zero, allowed joins/dimensions, input/reference cutoff, artifact/config, output revision/publication và consumer dependencies. Chọn nguồn logic thực thi rõ và giữ documentation/generated artifacts tương ứng; hai bản sửa tay có thể lệch. View không tự bảo đảm compute sharing, freshness/cache hay adoption của mọi consumer; cần metadata, dependency và kiểm chứng deployment/scope.

## 20. Ghi nhớ

Dùng chung logic cần giữ chung nghĩa chỉ số: grain, membership, numerator/denominator, unit, thời gian và join. Một macro hoặc một bảng trung tâm không tự ngăn consumer đổi nghĩa sau đó.

Quản lý contract/version/owner cùng implementation và evidence. Fixture có các biên test, pending, ngoại tệ, zero và join một–nhiều giúp phát hiện những chênh lệch mà một total duy nhất dễ bỏ qua.