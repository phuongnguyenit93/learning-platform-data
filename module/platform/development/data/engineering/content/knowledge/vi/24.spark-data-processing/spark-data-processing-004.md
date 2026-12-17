# Xử lý dữ liệu lồng nhau, array, map và struct

Một đơn hàng JSON có thể chứa địa chỉ khách hàng, danh sách dòng hàng và một map thuộc tính bổ sung. Giữ dữ liệu đó trong một DataFrame không làm nó trở thành bảng phẳng một dòng mỗi dòng hàng. Khi bung array, hạt dữ liệu đổi; khi bung hai array độc lập, số dòng có thể nhân lên; khi thay null bằng mảng rỗng, ứng dụng có thể biến “chưa biết” thành “biết chắc không có”.

Xử lý dữ liệu lồng nhau cần đi cùng hai quyết định: cấu trúc nào biểu diễn ý nghĩa nguồn và đầu ra cần có hạt nào. Các hàm truy cập, biến đổi và explode giúp thực hiện quyết định đó; chúng không tự chọn thay quy tắc chất lượng hoặc quan hệ giữa các phần tử.

Bài học thuộc chương **Xử lý bằng Spark** của module **DATA_ENGINEERING**. Nội dung hỗ trợ biến đổi dữ liệu nguồn bán cấu trúc thành lớp dữ liệu dùng cho warehouse/lakehouse, giữ lineage và kiểm tra chất lượng trước khi downstream như dbt hoặc báo cáo sử dụng. Các ví dụ tập trung vào batch DataFrame; không tự mở rộng thành bảo đảm giao dịch hoặc exactly-once của một sink khác.

Sau bài học, người học có thể:

- Khai báo và đọc schema chứa StructType, ArrayType và MapType.
- Phân biệt struct null, field null, array null, array rỗng và phần tử null.
- Chọn biến đổi trong array hoặc bung thành dòng theo mục tiêu đầu ra.
- Dùng vị trí/khóa dòng hàng để kiểm soát hạt, cardinality và thứ tự.
- Tra cứu map mà không nhầm thiếu khóa với khóa có value null.
- Tổng hợp lại ở cấp đơn và giữ trạng thái thiếu/lỗi thay vì biến mọi số đo thành 0.

> Toàn bộ code, JSON, sơ đồ, số liệu và kết quả trong bài là minh họa học tập, chưa được thực thi. Ví dụ API dùng PySpark và tài liệu Spark 3.5.6 để cố định ngữ cảnh, không phải khuyến nghị phiên bản mới nhất. Runtime khác, Spark Connect hoặc các phiên bản khác có thể có giới hạn và hành vi API khác cần đối chiếu. Không có tệp JSON nào được tạo, không có Spark job hay thao tác ghi bảng nào được chạy trong bài.

## 1. Ba kiểu lồng giải quyết ba loại cấu trúc

| Kiểu | Ý nghĩa thường dùng | Định danh phần tử | Điều không nên giả định |
|---|---|---|---|
| Struct | Một nhóm field có tên/kiểu được khai báo | Tên field | Struct null giống struct có mọi field null |
| Array | Một dãy phần tử cùng kiểu | Vị trí trong dãy; có thể có khóa bên trong phần tử | Phần tử luôn không null hoặc vị trí là khóa bền vững qua mọi snapshot |
| Map | Ánh xạ key sang value có kiểu được khai báo | Key | Có thứ tự ổn định như array hoặc một key có nhiều value độc lập |

Ví dụ `customer.address.country` phù hợp struct vì các field có hợp đồng rõ. `items` phù hợp array vì một đơn có nhiều phần tử, mỗi phần tử có cùng cấu trúc dòng hàng. `attributes` có thể phù hợp map nếu tập key mở nhưng mỗi value theo một kiểu thống nhất.

Map không thay thế một struct typed chỉ vì nguồn JSON cũng dùng dấu ngoặc nhọn. Nếu `qty` là số, `price` là decimal và `description` là string với hợp đồng cố định, một struct giữ kiểu riêng của từng field rõ hơn map<string,string> rồi cast lại tùy chỗ dùng.

### 1.1 Hạt nguồn và hạt đầu ra cần được viết trước

Một dòng nguồn có thể là một đơn chứa nhiều dòng hàng. Một bảng dòng hàng cần một dòng cho mỗi phần tử nghiệp vụ phù hợp, còn bảng đơn cần giữ một dòng mỗi đơn. Dữ liệu rộng với nhiều cột và dữ liệu nhiều dòng là hai lựa chọn khác nhau.

```mermaid
flowchart LR
    S["Một dòng nguồn / order"] --> H["Giữ hạt order: chọn struct, transform array, tra map"]
    S --> X["Bung items: một dòng / phần tử"]
    X --> V["Phân loại valid, invalid, placeholder"]
    V --> L["Bảng dòng hàng hợp lệ"]
    V --> Q["Bằng chứng lỗi / thiếu dữ liệu"]
    L --> A["Tổng hợp có kiểm tra về hạt order"]
    Q --> A
```

Một bước explode không tự là lỗi fanout nếu hạt chủ động đổi. Nhưng cộng lại các chỉ số cấp đơn trên bảng đã bung có thể nhân đôi chúng. Cần giữ rõ cột thuộc cấp nào và phép aggregate nào được phép ở mỗi cấp.

### 1.2 Kiểu đúng không thay quy tắc giá trị

ArrayType có kiểu phần tử, StructType có field và MapType có kiểu key/value. Những khai báo đó không tự xác nhận sku hợp lệ, qty dương, line_id duy nhất hay tiền theo cùng đơn vị.

Nullable của cột array khác containsNull của phần tử array; nullable của struct khác nullable của một field con; MapType có valueContainsNull riêng. Key của map Spark không được null, còn value có thể null theo kiểu/hợp đồng. Khi đọc file hoặc đi qua nguồn khác, không dùng một cờ nullability như constraint nghiệp vụ duy nhất.

## 2. Fixture S111: sáu đơn với những trạng thái collection khác nhau

Snapshot học tập **S111** có đúng sáu đơn, mỗi order_id xuất hiện một lần. `items` chứa các struct dòng hàng với line_id, sku, qty và unit_price. Dữ liệu chưa được chuẩn hóa chất lượng nên cố ý có phần tử null và giá trị không đạt.

Tất cả giá trị giá và tổng tiền dùng **training_amount_unit**, không phải một đồng tiền thực. Công thức của một dòng hợp lệ là `qty × unit_price`. Bài không có thuế, chiết khấu, vận chuyển, refund hoặc dữ liệu hạch toán; không đổi tổng dòng hàng thành doanh thu kế toán.

### 2.1 Dữ liệu JSON Lines đầy đủ của tình huống

Mỗi dòng dưới đây là một object độc lập. Decimal được biểu diễn bằng số JSON có hai chữ số thập phân; schema đích sẽ khai báo Decimal(12,2), không dựa vào inference.

```json
{"order_id":"O1501","customer":{"customer_id":"C1","address":{"city":"Ha Noi","country":"vn"}},"items":[{"line_id":"L1","sku":"A","qty":2,"unit_price":10.00},{"line_id":"L2","sku":"B","qty":1,"unit_price":30.00}],"attributes":{"channel":"web","coupon":"WELCOME","note":null},"tags":["new","gift"]}
{"order_id":"O1502","customer":{"customer_id":"C2","address":{"city":null,"country":"VN"}},"items":[{"line_id":"L1","sku":"C","qty":3,"unit_price":5.00},{"line_id":"L2","sku":"A","qty":1,"unit_price":10.00}],"attributes":{"channel":"store"},"tags":[]}
{"order_id":"O1503","customer":{"customer_id":"C3","address":null},"items":[],"attributes":{},"tags":["empty"]}
{"order_id":"O1504","customer":null,"items":null,"attributes":null,"tags":null}
{"order_id":"O1505","customer":{"customer_id":"C5","address":{"city":"Da Nang","country":"VN"}},"items":[null],"attributes":{"note":null},"tags":["review"]}
{"order_id":"O1506","customer":{"customer_id":"C6","address":{"city":"Hue","country":"VN"}},"items":[{"line_id":"L1","sku":"D","qty":0,"unit_price":8.00},{"line_id":"L2","sku":"E","qty":1,"unit_price":null}],"attributes":{"channel":"web"},"tags":["review","priority"]}
```

JSON Lines khác một tài liệu JSON nhiều dòng hoặc một array JSON bao toàn tệp. Reader phải dùng record boundary/options đúng. Tài liệu [JSON Files](https://spark.apache.org/docs/3.5.6/sql-data-sources-json.html) mô tả cách đọc theo dòng và tùy chọn multiLine cho dạng phù hợp. Bài không có malformed JSON; các lỗi trong S111 thuộc dữ liệu sau khi đọc được cấu trúc.

### 2.2 Chính sách chất lượng của riêng bài

- Order_id bắt buộc và duy nhất trong snapshot.
- Items=[] là xác nhận không có dòng hàng, cho phép một đơn rỗng với tổng 0.
- Items=null là chưa biết/không có dữ liệu collection, không được đổi thành tổng 0 đã xác nhận.
- Phần tử null trong items là lỗi dữ liệu, không phải một dòng hàng có giá 0.
- Dòng hàng hợp lệ có line_id/sku không null, không rỗng; qty là số nguyên dương; unit_price không null và ≥ 0.
- Cặp (order_id, line_id) phải duy nhất cho dòng hàng có ID; việc schema đọc được không tự kiểm tra invariant này.
- Chỉ công bố tổng đơn khi collection được biết và mọi phần tử thật đều đạt rule, kể cả không có xung đột line_id.
- Customer/address và attributes có thể null; chúng không quyết định tính hợp lệ dòng hàng trong bài.

Đây là hợp đồng học tập. Một sản phẩm thật có thể không cho phép đơn rỗng hoặc có quantity âm cho trả hàng, nhưng cần định nghĩa khác rõ ràng; không tự đổi chính sách giữa các bước để số liệu trông thuận tiện.

### 2.3 Kết quả đối chiếu trước khi viết biến đổi

| Order | Items nguồn | Phần tử thật | Valid item | Invalid item | Trạng thái tổng đơn |
|---|---|---:|---:|---:|---|
| O1501 | Hai struct hợp lệ | 2 | 2 | 0 | VALID, 50.00 |
| O1502 | Hai struct hợp lệ | 2 | 2 | 0 | VALID, 25.00 |
| O1503 | [] | 0 | 0 | 0 | EMPTY, 0.00 |
| O1504 | null | Chưa biết | Chưa biết | Chưa biết | UNKNOWN, null |
| O1505 | [null] | 1 | 0 | 1 | INVALID, null |
| O1506 | Qty 0; giá null | 2 | 0 | 2 | INVALID, null |

Có **7 phần tử array thật** trong các collection không null, gồm **4 hợp lệ + 3 không hợp lệ**. Items null của O1504 không được hiểu là biết chắc có 0 phần tử. Hai đơn valid có bốn dòng hợp lệ, tổng lượng qty 7, tổng tiền **75.00**. Thêm đơn EMPTY không đổi tổng 75.00 của những đơn đủ điều kiện công bố trong phạm vi bài.

Không có tổng tiền hoàn chỉnh đã biết cho cả sáu đơn. Số 75.00 phải được gắn nhãn tổng của tập đã xác nhận, không gọi là “tổng tất cả đơn” khi O1504/O1505/O1506 chưa đạt.

## 3. Khai báo schema lồng tường minh

Ví dụ PySpark, chưa thực thi. `spark` là session được ứng dụng cấp, path là địa chỉ học tập chưa được tạo:

```python
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType,
    DecimalType, ArrayType, MapType,
)

item_type = StructType([
    StructField("line_id", StringType(), True),
    StructField("sku", StringType(), True),
    StructField("qty", IntegerType(), True),
    StructField("unit_price", DecimalType(12, 2), True),
])

address_type = StructType([
    StructField("city", StringType(), True),
    StructField("country", StringType(), True),
])

customer_type = StructType([
    StructField("customer_id", StringType(), True),
    StructField("address", address_type, True),
])

orders_schema = StructType([
    StructField("order_id", StringType(), True),
    StructField("customer", customer_type, True),
    StructField("items", ArrayType(item_type, containsNull=True), True),
    StructField(
        "attributes",
        MapType(StringType(), StringType(), valueContainsNull=True),
        True,
    ),
    StructField("tags", ArrayType(StringType(), containsNull=True), True),
])

orders = (
    spark.read
    .schema(orders_schema)
    .option("mode", "FAILFAST")
    .option("multiLine", "false")
    .json("hdfs://training-namenode/input/orders/S111/orders.jsonl")
)
```

Cho phép null ở lớp đọc là để quan sát/phân loại những trạng thái nguồn của fixture. FAILFAST không làm qty 0 trở thành lỗi parser và không tự áp uniqueness. Khi nguồn có số tiền vượt precision hoặc kiểu sai, cần thêm chính sách parse/cách ly phù hợp; S111 không dùng những ca đó để suy hành vi reader chưa được kiểm chứng.

Không chọn MapType cho items chỉ để né schema phần tử: một đơn có thể có nhiều dòng cùng sku nhưng line_id khác, trong khi map theo sku sẽ ép quan hệ một key/value và làm mất thông tin nếu xử lý không đúng. Cần chọn cấu trúc theo quan hệ dữ liệu, không theo cách muốn code ngắn hơn.
## 4. Truy cập và cập nhật struct mà giữ đúng nghĩa null

### 4.1 Chọn field con với tên đầu ra rõ

```python
customer_projection = orders.select(
    "order_id",
    F.col("customer").isNull().alias("customer_is_null"),
    F.col("customer.address").isNull().alias("address_is_null"),
    F.col("customer.customer_id").alias("customer_id"),
    F.col("customer.address.city").alias("customer_city"),
    F.col("customer.address.country").alias("customer_country"),
)
```

Nếu chỉ giữ `customer_city`, O1502 có city null, O1503 có address null và O1504 có customer null đều cho city null. Cột kết quả đơn lẻ không còn đủ phân biệt ba tình huống. Các cờ ở cấp cha giúp giữ trạng thái cần thiết nếu hợp đồng downstream quan tâm.

Chọn field không có trong schema là một câu hỏi khác với field có giá trị null ở một dòng. Một schema projection không khai báo field mới có thể không cho người dùng thấy field đó; nếu cần phát hiện schema drift/unknown field, phải có bước kiểm tra nguồn/raw riêng.

Không dùng `customer.*` rồi `address.*` như thói quen cho mọi bảng: wildcard làm tập cột đầu ra thay theo schema và dễ trùng tên. Alias tường minh giúp một lớp dữ liệu chuẩn có hợp đồng ổn định hơn. Nếu tên field thật chứa dấu chấm, cần phân biệt identifier được quote với đường dẫn nested; `event.type` có thể được hiểu là field type trong struct event, không phải cột literal tên đó.

### 4.2 Dùng withField để sửa có chọn lọc

Ví dụ chuẩn hóa country sang chữ hoa, chưa thực thi:

```python
normalized_customer = orders.withColumn(
    "customer",
    F.col("customer").withField(
        "address",
        F.col("customer.address").withField(
            "country", F.upper(F.col("customer.address.country"))
        ),
    ),
)
```

Trong đường biểu thức struct đang xét, struct null vẫn được giữ null. O1501 country `vn` thành `VN`; O1503 address null vẫn là address null; O1504 customer null vẫn là customer null. `withField` thêm/thay field có tên theo API, giúp tránh phải dựng lại mọi field không liên quan. Xem [Column.withField](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.Column.withField.html).

Nếu dựng `F.struct(...)` từ các field con null, ứng dụng có thể tạo một struct tồn tại với các field null thay cho parent null. Hai cấu trúc không giống nhau trong phép kiểm tra `isNull()` ở cấp cha. Nếu chủ động materialize một struct rỗng như vậy, cần nêu đó là normalization được cho phép, không mô tả như giữ nguyên mọi trạng thái nguồn.

Khi dùng dropFields hoặc dựng projection để bỏ field nhạy cảm, kiểm tra cả cấu trúc nested và nơi còn giữ raw/cache/output. Bỏ một field khỏi một DataFrame không tự xóa field đó khỏi snapshot nguồn hoặc mọi bảng đã ghi trước đó.

### 4.3 Không flatten sâu hơn mục tiêu cần dùng

Một consumer chỉ cần customer_country không nhất thiết cần bung mọi field địa chỉ. Giữ struct có thể có lợi cho trao đổi dữ liệu hoặc giữ scope có tên. Flatten hợp lý khi tạo dimension/fact chuẩn có những cột ổn định, nhưng cần mapping để tái hiện nguồn và chính sách field mới.

Sau khi flatten, tên đơn giản như `id` hoặc `city` có thể trùng từ nhiều struct. Dùng namespace/alias rõ, ví dụ shipping_city và billing_city, thay vì để một lần select/join sau chọn nhầm field. Alias là một phần hợp đồng đầu ra, không chỉ mỹ thuật tên cột.

## 5. Array null, rỗng và chứa null phải được đo riêng

### 5.1 Bảng hành vi cần hiểu trước explode

| Giá trị array | Collection được biết? | Số phần tử thật | Có phần tử null? |
|---|---|---:|---|
| `null` | Chưa biết theo S111 | Chưa biết | Chưa biết |
| `[]` | Có | 0 | Không |
| `[null]` | Có | 1 | Có |
| `[{...}, {...}]` | Có | 2 | Theo từng phần tử |

Không dùng một phép coalesce array null thành [] rồi quên cờ nguồn. Nó có thể phù hợp một hợp đồng cho rằng thiếu collection đồng nghĩa không có phần tử, nhưng S111 cố ý không cho phép đồng nhất đó.

Hàm size/cardinality trên null có thể liên quan cấu hình legacy/ANSI của phiên bản. Nếu muốn một cột độ dài có nghĩa ổn định trong ứng dụng, xử lý null tường minh thay vì phụ thuộc một giá trị default chưa xác minh.

```python
with_array_state = (
    orders
    .withColumn("items_is_null", F.col("items").isNull())
    .withColumn(
        "item_count_known",
        F.when(F.col("items").isNull(), F.lit(None).cast("int"))
        .otherwise(F.size("items")),
    )
    .withColumn(
        "items_state",
        F.when(F.col("items").isNull(), F.lit("UNKNOWN"))
        .when(F.size("items") == 0, F.lit("EMPTY"))
        .otherwise(F.lit("PRESENT")),
    )
)
```

`item_count_known` của O1504 là null, O1503 là 0, O1505 là 1. Tổng đếm của các collection biết được là 7, nhưng một con số SUM bỏ qua null không biến nó thành số phần tử hoàn chỉnh của cả snapshot. Báo kèm số collection UNKNOWN giúp người đọc không suy quá mức.

### 5.2 Vị trí và truy cập phần tử có quy ước chỉ số

Các API lấy phần tử không phải luôn cùng cách đánh số. Truy cập kiểu array[index] thường dùng chỉ số từ 0; `element_at` trên array có quy ước từ 1, hỗ trợ chỉ số âm từ cuối và không chấp nhận 0. Hành vi out-of-bounds có thể phụ thuộc hàm/cấu hình, nên cần chọn đúng API và kiểm tra điều kiện. Với map, `element_at` nhận key, không phải vị trí. Xem [element_at](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.element_at.html).

Một phép lấy phần tử đầu không thay kiểm tra array có đủ phần tử hay không. Nếu dữ liệu có thứ tự ưu tiên, ghi rõ đó là hợp đồng nguồn; không coi mọi array là một set vô thứ tự. Nếu thứ tự không mang nghĩa nghiệp vụ, không dùng phần tử đầu để chọn bản hợp lệ trong các trường hợp trùng khóa mà chưa có quy tắc ưu tiên.

### 5.3 Position là lineage trong snapshot, không luôn là line ID

Trong S111, line_id thuộc từng order. Cặp (order_id, line_id) được kỳ vọng ổn định theo hợp đồng dòng hàng. Position hỗ trợ biết phần tử nằm ở đâu trong snapshot, kể cả phần tử null không có line_id.

Nếu producer chèn hoặc sắp lại array, cùng pos=0 có thể mô tả dòng hàng khác ở snapshot sau. Đừng dùng (order_id,pos) làm một khóa incremental bền vững nếu nguồn không bảo đảm vị trí ổn định. Nếu không có line ID, cần xác định hạt/version/snapshot thích hợp thay vì tự tạo một khóa có vẻ duy nhất nhưng đổi nghĩa qua lần chạy.

## 6. Biến đổi array tại chỗ bằng higher-order functions

### 6.1 Dùng transform khi vẫn cần một dòng mỗi order

`transform` biểu diễn phép tính cho từng phần tử và trả một array mới. `filter` giữ những phần tử đạt predicate. `aggregate` gộp array về một giá trị/struct accumulator. Những hàm này giúp nhiều bài toán không cần explode rồi group lại.

Lambda trong PySpark higher-order API tạo biểu thức Column cho Spark; nó không phải một vòng Python xử lý mọi dòng đã collect. Trong ngữ cảnh Spark 3.5.6 của bài, Python UDF không được dùng như một hàm tùy ý bên trong transform theo API này; cần các biểu thức/hàm được hỗ trợ. Tài liệu [transform](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.transform.html) nêu cả dạng lambda có chỉ số từ 0 và giới hạn đó.

### 6.2 Predicate hợp lệ có kết quả boolean rõ

```python
def valid_item(item):
    return F.coalesce(
        item.isNotNull()
        & item["line_id"].isNotNull()
        & (F.length(F.trim(item["line_id"])) > 0)
        & item["sku"].isNotNull()
        & (F.length(F.trim(item["sku"])) > 0)
        & item["qty"].isNotNull()
        & (item["qty"] > 0)
        & item["unit_price"].isNotNull()
        & (item["unit_price"] >= 0),
        F.lit(False),
    )
```

Hàm trả một biểu thức Column. Coalesce về False là quyết định của rule: điều kiện thiếu/null không được tính là hợp lệ. Nó không biến dữ liệu gốc thành số 0 hoặc làm mất trạng thái nguồn.

Các kiểm tra trim ở đây chỉ xác nhận không rỗng; chúng không tự đổi line_id hoặc sku. Nếu muốn chuẩn hóa giá trị, làm bước riêng và giữ policy về khóa/duplicate, vì trim/upper có thể làm hai khóa trước khác nhau trở thành giống nhau.

### 6.3 Giữ phần tử null khi bổ sung giá trị tính

```python
enriched = with_array_state.withColumn(
    "enriched_items",
    F.transform(
        "items",
        lambda item: F.when(item.isNull(), F.lit(None)).otherwise(
            item.withField(
                "line_amount",
                F.when(
                    valid_item(item),
                    (item["qty"].cast("decimal(10,0)") * item["unit_price"])
                    .cast("decimal(24,2)"),
                ).otherwise(F.lit(None).cast("decimal(24,2)")),
            )
        ),
    ),
)
```

O1501 nhận array có line_amount [20.00,30.00]; O1502 [15.00,10.00]. O1503 vẫn []; O1504 vẫn null; O1505 vẫn [null]. Hai struct O1506 được giữ lại nhưng line_amount null vì rule không đạt. Không tính qty 0 × giá thành 0 rồi gán nhãn đó là một dòng hàng hợp lệ.

Decimal(24,2) là kiểu output của line amount được chọn cho ví dụ, không phải kiểu bắt buộc cho mọi sản phẩm. Cần kiểm tra range, qty tối đa và precision/overflow khi nhân/tổng hợp trên dữ liệu thật. Một cast cuối không tự là policy chấp nhận làm tròn/mất độ chính xác.

### 6.4 Đếm lỗi và chỉ gộp tổng khi đủ điều kiện

```python
array_metrics = (
    enriched
    .withColumn(
        "invalid_item_count",
        F.when(F.col("items").isNull(), F.lit(None).cast("long"))
        .otherwise(
            F.aggregate(
                "items",
                F.lit(0).cast("long"),
                lambda n, item: n + F.when(valid_item(item), 0).otherwise(1),
            )
        ),
    )
    .withColumn(
        "_amount_fold",
        F.aggregate(
            "enriched_items",
            F.lit("0.00").cast("decimal(30,2)"),
            lambda amount, item: (
                amount + item["line_amount"].cast("decimal(30,2)")
            ).cast("decimal(30,2)"),
        ),
    )
    .withColumn(
        "subtotal_candidate",
        F.when(F.col("items").isNull(), F.lit(None).cast("decimal(30,2)"))
        .when(F.col("invalid_item_count") > 0, F.lit(None).cast("decimal(30,2)"))
        .otherwise(F.col("_amount_fold")),
    )
)
```

Empty array trả giá trị khởi tạo 0 của phép fold nên O1503 có subtotal_candidate 0.00. Null array không có một tổng đầy đủ; phần tử null hoặc amount null không được coalesce thành 0 để che lỗi. Dù cách fold có thể cho null khi gặp một amount null, policy vẫn cần invalid_item_count để giải thích lý do và tránh phụ thuộc vào một hiệu ứng aggregate vô tình.

Đây mới là subtotal_candidate sau các rule theo phần tử, **chưa phải tổng được phép công bố** nếu chưa kiểm tra duplicate line_id. Tất cả code vẫn chưa có action kiểm tra/gate; ứng dụng thật phải thực thi và xử lý kết quả của các invariant cấp tập trước phát hành.

### 6.5 Filter có thể hữu ích nhưng không làm lỗi biến mất

```python
valid_items_only = orders.withColumn(
    "valid_items",
    F.filter("items", lambda item: valid_item(item)),
)
```

Với S111, O1505 và O1506 có thể có valid_items=[] dù items gốc không phải []. Nếu chỉ giữ array đã lọc, chúng sẽ trông giống O1503 và có thể bị hiểu nhầm là đơn rỗng hợp lệ. Giữ collection state gốc, số invalid và dữ liệu/lý do bị loại theo policy.

Các hàm exists/forall hỗ trợ kiểm tra điều kiện trong collection nhưng chịu null semantics của predicate/input. Với forall, array rỗng có thể đạt mệnh đề “mọi phần tử đều hợp lệ” theo logic của hàm; nếu sản phẩm yêu cầu ít nhất một item, phải kiểm tra length riêng. Không coi forall là một hàm kiểm tra đơn đầy đủ mà không xem null, empty và khóa.
## 7. Bung array thành dòng với explode và posexplode

### 7.1 Chọn biến thể theo hạt và việc giữ parent

| Hàm trên array | Phần tử của array không rỗng | Array [] hoặc null | Có vị trí? |
|---|---|---|---|
| explode | Một dòng mỗi phần tử, kể cả phần tử null | Không tạo dòng | Không |
| explode_outer | Một dòng mỗi phần tử | Tạo một dòng giữ chỗ với phần tử null | Không |
| posexplode | Một dòng mỗi phần tử | Không tạo dòng | Có, bắt đầu 0 |
| posexplode_outer | Một dòng mỗi phần tử | Một dòng giữ chỗ, pos và phần tử đều null | Có |

Bảng mô tả array trong ngữ cảnh API đang dùng; map có tập cột sinh khác. Nguồn đối chiếu là [explode](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.explode.html) và [posexplode_outer](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.posexplode_outer.html).

Outer giữ sự hiện diện parent trong kết quả generator, không tạo một item nghiệp vụ mới. Nếu sau đó filter chỉ giữ `item.sku is not null`, các parent rỗng/thiếu vẫn bị loại. Chọn outer chưa đủ chứng minh bảng cuối còn đủ sáu order.

### 7.2 Tính số dòng theo S111

| Order | explode/posexplode | explode_outer/posexplode_outer | Giải thích |
|---|---:|---:|---|
| O1501 | 2 | 2 | Hai phần tử thật |
| O1502 | 2 | 2 | Hai phần tử thật |
| O1503 | 0 | 1 | Outer tạo giữ chỗ cho [] |
| O1504 | 0 | 1 | Outer tạo giữ chỗ cho null |
| O1505 | 1 | 1 | Phần tử null thật ở pos 0 |
| O1506 | 2 | 2 | Hai struct thật nhưng giá trị sai |
| Tổng | 7 | 9 | Không phải 9 dòng hàng nghiệp vụ |

Phần tử null thật của O1505 có vị trí 0 khi dùng posexplode_outer. Dòng giữ chỗ của O1503/O1504 có pos null. Giữ cờ items_is_null/items_state giúp phân biệt hai loại giữ chỗ mà chỉ nhìn item=null không thể biết.

### 7.3 Tạo bảng dòng chẩn đoán

```python
exploded = with_array_state.select(
    "order_id",
    "items_state",
    "items_is_null",
    "item_count_known",
    F.posexplode_outer("items").alias("item_pos", "item"),
)

line_diagnostics = (
    exploded
    .withColumn("is_placeholder", F.col("item_pos").isNull())
    .withColumn(
        "is_valid_item",
        (~F.col("is_placeholder")) & valid_item(F.col("item")),
    )
    .withColumn("line_id", F.col("item.line_id"))
    .withColumn("sku", F.col("item.sku"))
    .withColumn("qty", F.col("item.qty"))
    .withColumn("unit_price", F.col("item.unit_price"))
    .withColumn(
        "line_amount",
        F.when(
            F.col("is_valid_item"),
            (F.col("qty").cast("decimal(10,0)") * F.col("unit_price"))
            .cast("decimal(24,2)"),
        ).otherwise(F.lit(None).cast("decimal(24,2)")),
    )
)
```

Với đúng generator và array của bài, item_pos null là dòng giữ chỗ, không phải một phần tử có vị trí bị mất. Không mở rộng quy tắc này cho một cột pos tùy ý từ nguồn chưa kiểm tra.

Bảng này giữ 9 dòng chẩn đoán. Một bảng line fact hợp lệ sẽ chọn `is_valid_item=true` sau khi xử lý các invariant cấp tập, còn bằng chứng lỗi/placeholder được giữ theo mục tiêu riêng. Đừng đưa cả 9 dòng vào một fact hạt line rồi gán khóa giả cho hai placeholder để count trông đầy đủ.

### 7.4 Đếm đúng sau outer generator

Trên bảng 9 dòng S111:

- COUNT(*) đếm 9 dòng, gồm cả placeholder và phần tử null thật.
- COUNT(item_pos) đếm 7 phần tử array thật, gồm O1505 có item null nhưng pos 0.
- COUNT(item) chỉ đếm 6 struct không null: 4 hợp lệ và 2 struct O1506 không hợp lệ.
- COUNT(line_id) cũng là 6 trong fixture vì sáu struct đó đều có ID; nó không bằng số dòng hàng hợp lệ.
- Tổng is_valid_item là 4; số invalid thật là 3; placeholder là 2.

Các số 6 bằng nhau ở hai phép đếm giữa chỉ do fixture. Một struct tồn tại nhưng line_id null sẽ làm COUNT(item) và COUNT(line_id) khác nhau. Nếu toàn bộ tập không có dòng, các hàm aggregate cũng có null/empty semantics cần được xử lý theo hợp đồng.

Không dùng COUNT(*) của outer generator để tính số item của order rỗng. O1503 có một dòng giữ chỗ nhưng vẫn có item_count_known=0. Count số order cần lấy từ hạt parent hoặc distinct key phù hợp sau khi xác minh khóa, không sum một cờ parent lặp ở mọi item.

### 7.5 Gắn lý do lỗi mà không gán lỗi item cho placeholder

Có thể phân biệt các nhóm bằng mã:

```python
line_status = line_diagnostics.withColumn(
    "line_state",
    F.when(
        F.col("is_placeholder") & F.col("items_is_null"),
        F.lit("COLLECTION_UNKNOWN"),
    )
    .when(F.col("is_placeholder"), F.lit("NO_ITEMS"))
    .when(F.col("item").isNull(), F.lit("NULL_ELEMENT"))
    .when(F.col("is_valid_item"), F.lit("VALID_ITEM"))
    .otherwise(F.lit("INVALID_ITEM_FIELDS")),
)
```

Trong production, nhóm INVALID_ITEM_FIELDS có thể được tách thành nhiều mã như INVALID_QTY, MISSING_PRICE và MISSING_SKU. Mỗi dòng có thể có nhiều vi phạm, nên số lượt mã không luôn bằng số item invalid. Giữ order/snapshot/position/line_id và raw phù hợp để điều tra mà không làm lộ dữ liệu nhạy cảm ngoài phạm vi.

## 8. Kiểm tra khóa và đưa tổng về cấp đơn

### 8.1 Khóa dòng hàng không được suy chỉ từ sku

O1501 và O1502 đều có sku A, nhưng đó không phải duplicate line trên toàn dataset. Hợp đồng bài là (order_id,line_id), không phải sku và không phải line_id đơn lẻ.

Một order cũng có thể hợp lệ có hai dòng cùng sku nếu nghiệp vụ cho phép các mức giá/lô khác nhau. Không dùng dropDuplicates(order_id,sku) để “sửa” hiện tượng đó nếu chưa có hạt tương ứng.

Kiểm tra duplicate ID chưa được thực thi:

```python
duplicate_line_ids = (
    line_diagnostics
    .where((~F.col("is_placeholder")) & F.col("line_id").isNotNull())
    .groupBy("order_id", "line_id")
    .count()
    .where(F.col("count") > 1)
)

duplicate_orders = (
    duplicate_line_ids.select("order_id").distinct()
    .withColumn("has_duplicate_line_id", F.lit(True))
)
```

Đây là invariant cấp tập. Nếu có duplicate, ứng dụng cần một policy rõ: chặn batch, chặn tổng của các order liên quan hoặc cách ly toàn bộ phần tử cùng khóa. Chọn một dòng bất kỳ có thể làm tổng không xác định và che xung đột. S111 kỳ vọng không có duplicate, nhưng code chưa chạy nên không có trạng thái PASS đã quan sát.

### 8.2 Kết hợp chỉ số array với gate duplicate

```python
order_result = (
    array_metrics
    .join(duplicate_orders, on="order_id", how="left")
    .withColumn(
        "has_duplicate_line_id",
        F.coalesce(F.col("has_duplicate_line_id"), F.lit(False)),
    )
    .withColumn(
        "order_items_status",
        F.when(F.col("items_is_null"), F.lit("UNKNOWN"))
        .when(F.col("has_duplicate_line_id"), F.lit("INVALID"))
        .when(F.col("invalid_item_count") > 0, F.lit("INVALID"))
        .when(F.col("item_count_known") == 0, F.lit("EMPTY"))
        .otherwise(F.lit("VALID")),
    )
    .withColumn(
        "publishable_subtotal",
        F.when(
            F.col("order_items_status").isin("VALID", "EMPTY"),
            F.col("subtotal_candidate"),
        ).otherwise(F.lit(None).cast("decimal(30,2)")),
    )
)
```

Kết quả vẫn phải có sáu order nếu khóa parent và các join đã đạt invariant. Hai VALID có 50.00/25.00; EMPTY có 0.00; ba order UNKNOWN/INVALID có null subtotal theo policy. Nếu muốn chỉ công bố một bảng gồm order đạt, đó là một output khác cần ghi rõ ba order nào bị giữ ngoài và lý do.

Không gọi SUM(publishable_subtotal)=75.00 là tổng đủ của sáu đơn: SUM thường bỏ qua null, còn các nhãn trạng thái mới cho biết độ bao phủ. Báo số order theo trạng thái cùng số tiền đã xác nhận để không làm dữ liệu thiếu trông như số 0.

### 8.3 Một cách khác: aggregate các line hợp lệ rồi left join parent

Có thể tính tổng từ bảng valid line ở hạt child rồi left join vào parent một dòng/order. Cách này cần giữ riêng trạng thái collection, invalid count và duplicate flag; một aggregate không có dòng cho order không tự nói order rỗng hay toàn item bị loại.

Nếu lấy COALESCE(line_sum,0) ngay sau left join cho mọi order, O1504/O1505/O1506 sẽ có tổng giả 0. Chỉ điền 0 cho collection EMPTY theo hợp đồng hoặc một trạng thái đủ bằng chứng khác; để UNKNOWN/INVALID tiếp tục có nhãn và giá trị phù hợp.

Header measure như phí cố định cấp order không được cộng từ child lặp. Ví dụ một order có header_amount=50 và hai dòng hàng, SUM(header_amount) trên bảng explode cho 100. Muốn tính tổng header, dùng bảng đúng hạt hoặc một phép lấy duy nhất đã xác minh, không dùng SUM(DISTINCT amount) để vá vì hai order khác nhau có thể cùng amount.

## 9. Bung nhiều array: nhân chéo hay ghép theo vị trí?

### 9.1 Hai array độc lập thường tạo tích số phần tử

O1501 có hai items và hai tags `new`, `gift`. Nếu explode items rồi explode tags trong hai phép select nối tiếp, mỗi item sẽ xuất hiện với mỗi tag: **2×2=4 dòng**. Đây là một tích quan hệ giữa hai collection độc lập, không phải hai dòng hàng đã được gắn đúng một tag.

```python
item_rows = orders.select(
    "order_id", "tags", F.explode("items").alias("item")
)
item_tag_pairs = item_rows.select(
    "order_id", "item", F.explode("tags").alias("tag")
)
```

Ví dụ dùng mỗi generator trong một projection để phù hợp giới hạn API ở phiên bản đang xét. Việc code biên dịch không làm tích số trở thành ngữ nghĩa mong muốn. Riêng O1501, nếu cộng line amount trên bốn cặp item-tag, tổng 50.00 bị lặp theo hai tag thành **100.00**.

O1502 có hai item nhưng tags=[] nên explode tags thường loại hết các dòng của nó. Dùng outer ở các bước có thể giữ placeholder, nhưng vẫn cần tính cardinality và nghĩa từng cột; nó không tự ghép tag với item.

Nếu mục tiêu chỉ là kiểm tra order có tag gift, dùng hàm tra cứu/predicate trên tags ở hạt order thay vì bung tags cùng items. Nếu cần bảng item-tag bridge nhiều-nhiều có chủ đích, ghi rõ hạt và không cộng lại measure bị lặp như thể là bảng line.

### 9.2 Parallel arrays cần một hợp đồng căn theo chỉ số

Một nguồn khác, độc lập với S111, có:

```text
skus   = [A, B]
qtys   = [2, 1]
prices = [10.00, 30.00]
```

Nếu producer bảo đảm cùng vị trí là cùng item, có thể dùng arrays_zip để tạo array<struct> rồi bung một lần:

```python
zipped = parallel_source.withColumn(
    "items_zipped", F.arrays_zip("skus", "qtys", "prices")
)
paired = zipped.select(
    "order_id", F.posexplode("items_zipped").alias("item_pos", "item")
)
```

`parallel_source` là DataFrame giả định cho ca này, không được tạo từ S111. [arrays_zip](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.arrays_zip.html) ghép theo vị trí và có thể điền null khi array ngắn hơn phần còn lại. Nó không xác nhận producer thật sự giữ tương quan vị trí.

Nếu prices chỉ có [10.00], vị trí thứ hai của zip có sku B/qty 1/price null. Không bỏ dòng đó rồi coi order đã đủ item. Cần kiểm tra độ dài, null array, phần tử null và policy mismatch. Nếu một input array null, phải có đường xử lý collection unknown của hàm/runtime tương ứng, không tự coi là một array rỗng đã biết.

### 9.3 Khi nào không dùng zip?

Hai array có cùng chiều dài chưa chứng minh phần tử tương ứng. Items và tags của O1501 cùng có độ dài 2 nhưng không có hợp đồng tag thứ nhất thuộc item thứ nhất. Zip chúng chỉ vì số phần tử bằng nhau sẽ tạo một quan hệ giả khác với cả tích chéo lẫn hạt nguồn.

Ưu tiên array<struct> cho các field của cùng một phần tử khi có thể thiết kế producer, vì cấu trúc gắn các thuộc tính vào cùng object rõ hơn các dãy song song. Nếu nguồn có key riêng trong mỗi array, có thể cần join theo key thay vì theo pos; trước join kiểm tra uniqueness và cardinality phù hợp.

Không dùng pos của map để ghép với pos array. Map không cung cấp một thứ tự phần tử nghiệp vụ ổn định theo cách array được định nghĩa.

## 10. Map: tra key và phân biệt thiếu với null

### 10.1 Một lookup null có nhiều nguyên nhân

Trong attributes của S111:

- O1501 có key note với value null.
- O1505 cũng có note=null.
- O1502/O1503/O1506 không có key note.
- O1504 có toàn map null.

Chỉ lấy value của key note sẽ cho null ở cả sáu order. Cần kiểm tra sự hiện diện key và trạng thái map nếu chúng có ý nghĩa khác nhau.

```python
attribute_probe = orders.select(
    "order_id",
    F.col("attributes").isNull().alias("attributes_is_null"),
    F.array_contains(F.map_keys("attributes"), "note").alias("has_note_key"),
    F.element_at(F.col("attributes"), F.lit("note")).alias("note_value"),
)

attribute_probe = attribute_probe.withColumn(
    "note_state",
    F.when(F.col("attributes_is_null"), F.lit("MAP_UNKNOWN"))
    .when(~F.col("has_note_key"), F.lit("KEY_ABSENT"))
    .when(F.col("note_value").isNull(), F.lit("PRESENT_NULL"))
    .otherwise(F.lit("PRESENT_VALUE")),
)
```

Có thể dùng map_contains_key ở các API/phiên bản hỗ trợ với cách truyền đối số đúng. Dạng map_keys+array_contains ở đây thể hiện rõ ý kiểm tra presence. Không thay note null bằng chuỗi rỗng rồi tuyên bố đã giữ phân biệt thiếu/present-null.

### 10.2 Bung map ra key/value

```python
attribute_rows = orders.select(
    "order_id",
    F.col("attributes").isNull().alias("attributes_is_null"),
    F.explode_outer("attributes").alias("attribute_key", "attribute_value"),
)
```

S111 có 6 entry map thật: O1501 ba entry, O1502 một, O1505 một, O1506 một. Map [] không có trong kiểu này; O1503 là map rỗng `{}`. Outer tạo thêm một placeholder cho O1503 và một cho O1504 nên attribute_rows có **8 dòng** theo fixture.

Key note có value null vẫn là entry thật với key không null. Với map hợp lệ, key không được null, nên key null do outer hỗ trợ nhận diện placeholder ở đường này. Vẫn cần cờ map nguồn để phân biệt rỗng với chưa biết.

Nếu explode attributes sau items, một order có 2 items và 3 entries có thể thành 6 cặp. Metadata channel/coupon/note không tự là ba dòng tiền mới. Tách các bảng child hoặc giữ lookup ở hạt phù hợp để tránh nhân measure.

### 10.3 Map không là một dãy có thứ tự

`map_entries` cho array các struct key/value nhưng không cung cấp thứ tự nghiệp vụ mặc định. Tham khảo [map_entries](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.map_entries.html). Nếu cần hiển thị ổn định, sort entries theo key với kiểu/so sánh phù hợp; đó là thứ tự được thêm cho mục tiêu hiển thị, không phải thứ tự nguồn đã được bảo toàn.

Không tách map_keys và map_values trong các phép biến đổi độc lập, sort riêng rồi zip lại để suy cặp. Khi cần giữ liên hệ key/value, thao tác trên entries hoặc API map có hợp đồng tương ứng.

### 10.4 Biến đổi map có thể tạo key collision

MapType dùng một key cho một value theo cấu trúc của nó. Nếu nguồn là danh sách cặp có key trùng và cần giữ lịch sử/multiplicity, chuyển ngay thành map có thể làm mất thông tin hoặc gây lỗi tùy hàm/policy; cần kiểm tra trước khi dựng map.

Ví dụ một ca độc lập có hai key `Channel` và `channel`. Chuyển mọi key sang lower có thể tạo cùng key `channel`. Không coi normalize key luôn lossless. Cần từ chối collision hoặc có quy tắc resolve được xác định; đừng dựa vào một lựa chọn dedup mặc định không được ghi nhận.

Map có valueType StringType không có nghĩa mọi value là số/ngày hợp lệ để cast sau đó. Những key quan trọng như currency, channel hoặc source_version vẫn cần một hợp đồng riêng về value và null/absence.
## 11. Schema evolution cho dữ liệu lồng

### 11.1 Thêm field trong struct

Một producer có thể thêm `items[].warehouse` hoặc `customer.loyalty_tier`. Reader schema cũ có thể bỏ qua field đó nếu projection không khai báo; reader schema mới có thể trả null cho file/record cũ không có field. Cả hai khả năng không tự cho biết field mới có phải bắt buộc đối với downstream hay không.

Cần quyết định:

- Giữ raw để backfill/điều tra field mới.
- Thêm field nullable vào schema chuẩn với version rõ.
- Từ chối record/batch nếu field mới bắt buộc cho logic hiện hành.
- Cập nhật output/consumer và test theo hạt thích hợp.

Schema evolution không tự backfill giá trị cho record cũ và không sửa logic tổng. Nếu warehouse/lakehouse có table protocol riêng, khả năng merge/evolve còn phụ thuộc provider; không áp hành vi của một format cho mọi JSON/Parquet path.

### 11.2 Đổi item từ struct thành map hoặc ngược lại

Đây là thay đổi cấu trúc/hợp đồng, không chỉ thêm một cột. Consumer dùng `item.qty` không thể tiếp tục nếu item trở thành map, còn consumer mong map key động sẽ không tự hiểu một struct có field tĩnh.

Có thể giữ hai phiên bản output trong giai đoạn chuyển tiếp hoặc tạo lớp chuẩn hóa từ cả hai schema, nhưng cần hạt, null semantics, key collision và thứ tự được định nghĩa. Không dùng `from_json` với một schema “rộng hơn” rồi gọi mọi thay đổi structure tương thích mà chưa kiểm tra giá trị.

### 11.3 Array phần tử có thêm field và lineage

Thêm `line_amount` tính từ qty × unit_price có thể là derived field. Nếu producer bắt đầu gửi line_amount riêng, cần xác định field nào là authority và cách đối chiếu hai giá trị. Nếu chỉ dùng field mới và bỏ công thức cũ, dữ liệu lịch sử/nguồn cũ có thể có null.

Giữ order_id, line_id, item_pos, snapshot và source path khi flatten giúp truy vết từ dòng child về parent và input. Position hỗ trợ điều tra snapshot; line_id/hạt nghiệp vụ mới là khóa được đánh giá cho uniqueness. Không dùng một cột derived làm khóa chỉ vì nó luôn có số.

## 12. Bài kiểm tra dữ liệu sau biến đổi lồng

### 12.1 Đối chiếu hạt parent và child

Với S111, expected theo parent:

| Trạng thái đơn | Số order | Số item valid | Subtotal publishable |
|---|---:|---:|---:|
| VALID | 2 | 4 | 75.00 |
| EMPTY | 1 | 0 | 0.00 |
| UNKNOWN/INVALID | 3 | Không công bố | null |

Expected child valid có 4 dòng, tổng qty 7 và tổng line_amount 75.00. Đây là các số đo khác hạt: không cộng số order vào số item hoặc dùng count outer rows=9 làm số dòng hợp lệ.

Các câu kiểm tra thực tế cần chạy action và lấy kết quả theo đúng snapshot; code minh họa chưa thực thi. Chỉ khi duplicate line_id không có và các rule item đạt mới cho phép dùng tổng child cho parent VALID.

### 12.2 Kiểm tra tổng không bị nhân bởi thuộc tính map/tag

Nếu cần báo cáo item, dùng line_diagnostics/valid items một lần. Không join thêm attribute_rows hoặc tag explode trước khi sum line_amount trừ khi hạt đầu ra là line-attribute/tag bridge và measure được phân bổ/không cộng lại.

Một cách an toàn là tạo các output riêng:

- `order_curated`: một dòng mỗi order, trạng thái collection và subtotal nếu publishable.
- `order_item_curated`: một dòng mỗi valid item, khóa (order_id,line_id).
- `order_attribute`: một dòng mỗi key/value có presence state.
- `order_tag`: một dòng mỗi tag nếu tags là dữ liệu cần phân tích.

Mỗi output có schema/hạt/gate riêng. Gộp chúng thành một DataFrame wide trước khi aggregate cần proof rằng các child đều one-to-one ở cấp đang dùng; nếu không, fanout sẽ lặp measure parent.

### 12.3 Map lookup phải kiểm tra key và kiểu value

Nếu channel là value map string, việc `attributes['channel'] = 'web'` chỉ là quan sát chuỗi. Để dùng channel làm dimension, cần trim/normalize theo policy, kiểm tra domain và phân biệt map null/key absent/value null. Nếu value có JSON số trong string, parse theo schema riêng và gắn lỗi nếu không parse.

Không lấy `map_values` rồi count để kết luận có bao nhiêu key hợp lệ; duplicate/collision đã mất từ bước dựng map hoặc value null có thể làm count lệch. Nếu cần giữ mọi entry nguồn, dùng danh sách entry với key/value và source position/record lineage phù hợp.

## 13. Ghi và đọc lại dữ liệu nested

### 13.1 Parquet giữ cấu trúc nhưng downstream vẫn cần schema contract

```python
nested_candidate_path = (
    "hdfs://training-namenode/output/orders/S111/curated_nested"
)

# Chỉ minh họa, chưa ghi.
(
    order_result.write
    .format("parquet")
    .mode("errorifexists")
    .save(nested_candidate_path)
)

reloaded_nested = spark.read.parquet(nested_candidate_path)
```

Parquet có thể giữ struct/array/map schema, nhưng không tự bảo đảm nested invariants, line_id uniqueness hay absence/present-null policy. Đọc lại cần `printSchema()`/schema object và các kiểm tra theo hạt. Một schema nested hiển thị đúng chỉ chứng minh cấu trúc đã được đọc theo một mô tả, không chứng minh giá trị hợp lệ.

Nếu ghi array chứa struct null, readback phải giữ trạng thái đó theo hợp đồng; nếu writer/provider làm khác, đó là phát hiện round-trip cần xử lý. Không tự drop null phần tử lúc đọc lại để làm schema “đẹp”.

### 13.2 JSON output cần quyết định cách serialize null/empty

Khi ghi JSON, null field, array rỗng, map rỗng và field vắng có thể có cách biểu diễn khác nhau theo options/provider. Consumer có thể phân biệt hoặc không phân biệt những trạng thái đó. Cần kiểm tra output thực tế thay vì chỉ tin DataFrame schema.

Một output JSON Lines không đồng nghĩa một JSON array duy nhất; mỗi record có boundary riêng. Nếu consumer yêu cầu tài liệu multiLine hoặc schema registry riêng, cần tạo đúng format ở bước export, không đổi đuôi file để đáp ứng.

### 13.3 Đọc lại có thể cần projection đầy đủ

Nếu chỉ đọc `order_id` và `items.line_id`, có thể không phát hiện field nested khác bị drift hoặc array `attributes` không còn phù hợp. Validation toàn schema và validation projection là hai mục tiêu khác nhau.

Nên có một bước schema/metadata check trên đúng tập output và một bước data check theo các field business. Đừng dùng một projection nhẹ để tuyên bố đã kiểm tra toàn bộ cấu trúc lồng.

## 14. Bài kiểm tra round-trip cho S111

Một hồ sơ validation học tập có thể đặt:

```text
input_snapshot = S111
expected_parent_orders = 6
expected_valid_orders = 2
expected_empty_orders = 1
expected_unknown_or_invalid_orders = 3
expected_valid_items = 4
expected_valid_item_qty = 7
expected_valid_line_amount = 75.00
expected_attribute_entries = 6
expected_attribute_outer_rows = 8
```

Các con số attribute outer rows=8 chỉ thuộc cách posexplode_outer/map cụ thể của bài, không là một chỉ số business cần giữ nếu output attributes tách riêng. Cần tính lại theo API/đường biến đổi thực tế nếu code dùng explode thường hoặc filter placeholder.

Validation tối thiểu:

1. Parent order_id distinct = 6.
2. `items_state` phân bố UNKNOWN=1, EMPTY=1, PRESENT=4.
3. Valid parent count = 2; empty count = 1; unknown/invalid count = 3.
4. Valid child key (order_id,line_id) distinct = 4.
5. Valid child qty sum = 7; line_amount sum = 75.00.
6. Không có valid child với qty ≤ 0, unit_price null hoặc sku/line_id null.
7. Output attribute bridge nếu dùng outer có placeholder được phân biệt; key presence/value null không bị gộp sai.
8. Readback schema nested và dữ liệu giữ đúng policy ở trên.

Đây là điều kiện học tập. Ứng dụng thực cần thêm snapshot/version, schema/rule version, source lineage, duplicate checks, consumer expectations và các quy tắc về dữ liệu nhạy cảm.

## 15. Những lỗi thường gặp

| Cách làm | Hậu quả | Nguyên tắc sửa |
|---|---|---|
| `explode` rồi gọi count là số order | Hạt đổi sang child, order nhiều item bị lặp | Giữ order_id và xác định hạt của output |
| Dùng explode_outer rồi coi placeholder là item | Order null/empty tạo một dòng giả | Giữ item_pos/items_state/is_placeholder |
| Coalesce array null thành [] không ghi nhận | Chưa biết biến thành biết chắc không có | Giữ cờ collection_unknown hoặc policy rõ |
| Gộp hai array bằng explode nối tiếp | Tích chéo nhân dòng và measure | Dùng array struct/zip theo hợp đồng hoặc output bridge riêng |
| Zip arrays chỉ vì cùng độ dài | Ghép sai phần tử không có quan hệ vị trí | Chỉ zip khi producer bảo đảm alignment |
| Dùng pos làm khóa lâu dài | Producer chèn/sắp lại làm khóa đổi nghĩa | Dùng line_id/version phù hợp |
| `SUM(header_amount)` sau explode | Header measure lặp theo số child | Aggregate ở hạt parent hoặc phân bổ có chủ đích |
| Tra map key thiếu và value null như nhau | Mất thông tin absent/present-null | Kiểm tra presence và map null riêng |
| Dùng map cho field typed cố định | Mất kiểu con/collision key | StructType cho schema cố định |
| Filter invalid item rồi công bố tổng | Lỗi bị loại khỏi số đo mà không gắn trạng thái | Giữ invalid count/error và gate parent |
| Schema evolution tự backfill | Field mới null ở dữ liệu cũ hoặc khác nghĩa | Version contract và migration/backfill riêng |
| Chỉ kiểm tra printSchema | Không phát hiện duplicate/hạt/giá trị sai | Data invariant và readback theo hạt |

## 16. Bài tập tự thực hành

Các bài dùng S111 và policy đã nêu; ca parallel arrays, map collision là các tình huống độc lập. Không cần chạy Spark hoặc tạo JSON để trả lời.

### Bài 1: Trạng thái array

Phân loại items của O1503, O1504 và O1505. Với mỗi order, cho biết có bao nhiêu phần tử thật, có biết chắc collection không và có dòng placeholder khi dùng posexplode_outer không.

### Bài 2: Cardinality sau generator

Tính số dòng cho items của cả sáu order khi dùng explode và posexplode_outer. Tính COUNT(item_pos), COUNT(item), COUNT(*) ở bảng outer theo fixture. Vì sao các con số này không phải ba cách gọi cho “số item hợp lệ”?

### Bài 3: Tổng theo parent

Tính valid child count, qty và line_amount của O1501/O1502. Vì sao O1503 có subtotal 0.00 theo policy, còn O1504/O1505/O1506 không được công bố subtotal? Có thể SUM tất cả subtotal null thành tổng sáu đơn đã biết không?

### Bài 4: Hai array độc lập

O1501 có 2 item và 2 tag. Nếu explode tuần tự items rồi tags, có bao nhiêu dòng? Tổng line_amount 50.00 sẽ bị nhìn thành bao nhiêu nếu cộng trên bảng cặp? Vì sao đây không phải cách gắn tag vào item theo vị trí?

### Bài 5: Parallel arrays

Một nguồn có skus=[A,B], qtys=[2,1], prices=[10.00] và producer cam kết các array song song theo vị trí. arrays_zip tạo phần tử thứ hai như thế nào? Có nên công bố item B là hợp lệ không? Cần kiểm tra độ dài/null trước.

### Bài 6: Map presence

Theo S111, trạng thái note của O1501, O1502, O1504 và O1505 là gì? Vì sao `element_at(attributes,'note') is null` không đủ để phân biệt bốn trạng thái?

### Bài 7: Hạt và key

Một order có hai dòng cùng sku nhưng line_id khác. Có nên dropDuplicates(order_id, sku) không? Nếu producer thêm field warehouse vào item struct, có tự cần explode lại hoặc thay hạt không?

### Bài 8: Round-trip nested

Sau khi ghi Parquet, schema vẫn hiển thị struct/array/map nhưng một order có items null bị đọc lại như items=[] hoặc một phần tử null bị mất. Đây là loại phát hiện nào? Cần kiểm tra provider/reader/options hay chỉ sửa validation để chấp nhận?

### Bài 9: Map collision

Một nguồn có key `Channel` và `channel`; normalization lower-case trước khi tạo map làm hai key trùng. Nêu hai lựa chọn hợp lệ và vì sao không chọn một value tùy ý mà không ghi policy.

## 17. Gợi ý tự đối chiếu

### Đáp án 1

O1503 có items=[]: collection được biết, 0 phần tử, posexplode_outer tạo một placeholder. O1504 có items=null: collection chưa biết, không có số phần tử xác nhận, outer cũng tạo placeholder. O1505 có [null]: collection biết, 1 phần tử thật nhưng phần tử null, outer tạo một dòng với pos 0 và item null; đây không phải placeholder của array rỗng/null.

### Đáp án 2

Explode thường: O1501 2, O1502 2, O1503 0, O1504 0, O1505 1, O1506 2, tổng 7. Posexplode_outer: 2+2+1+1+1+2=9.

Ở outer table, COUNT(*)=9, COUNT(item_pos)=7, COUNT(item)=6 vì O1505 item null nhưng pos 0. Không số nào tự là valid item count; valid item cần rule field và loại placeholder.

### Đáp án 3

O1501 valid items L1 20.00 và L2 30.00, count 2/qty 3/net 50.00. O1502 15.00 và 10.00, count 2/qty 4/net 25.00. O1503 EMPTY có subtotal 0.00 theo policy, không có child. O1504 UNKNOWN, O1505 có null element, O1506 có qty 0/price null nên không công bố subtotal.

SUM bỏ qua null nên có thể trả 75.00, nhưng đó chỉ là tổng các parent được công bố, không phải tổng đầy đủ sáu đơn. Báo cùng trạng thái/coverage để không biến phần chưa biết thành bị bỏ qua.

### Đáp án 4

2×2=4 dòng cho O1501. Nếu cộng line_amount mỗi cặp, 50.00 bị lặp hai lần thành 100.00. Tags không có hợp đồng phần tử thứ nhất/ thứ hai tương ứng items; đây là tích chéo, không phải zip theo vị trí. Nếu cần bridge nhiều-nhiều, giữ hạt và không cộng measure line như một bảng line duy nhất.

### Đáp án 5

arrays_zip tạo hai struct: phần tử đầu A/2/10.00, phần tử thứ hai B/1/null (vì prices ngắn). B không hợp lệ theo rule unit_price bắt buộc. Cần kiểm tra độ dài, array null và giá trị trước khi công bố; không thay null bằng 0 nếu chưa có policy.

### Đáp án 6

O1501 note PRESENT_NULL; O1502 KEY_ABSENT; O1504 MAP_UNKNOWN; O1505 PRESENT_NULL. Lookup value null cho cả bốn nên phải kiểm tra map null và presence key riêng. Value null không phải key thiếu.

### Đáp án 7

Không. Nếu line_id khác, (order_id,line_id) có thể là hạt đúng và hai dòng cùng sku được phép. DropDuplicates theo order_id,sku sẽ làm mất dòng mà không có quy tắc. Field warehouse thêm vào struct không tự đổi hạt/explode; cần cập nhật schema contract và logic dùng field theo mục tiêu, giữ lineage/version.

### Đáp án 8

Đây là lỗi round-trip/schema-provider hoặc option/reader behavior cần điều tra, có thể làm mất trạng thái dữ liệu. Không chỉ nới validation để chấp nhận vì thay đổi null/empty/element ảnh hưởng nghĩa. Đọc đúng schema/provider/options, tạo ca kiểm thử và đối chiếu trạng thái; nếu format không giữ hợp đồng, chọn cách lưu/serialize khác hoặc ghi policy chuyển đổi rõ.

### Đáp án 9

Có thể từ chối batch/collision để giữ cả hai entry trong một cấu trúc list, hoặc áp policy ưu tiên/namespace key được review và ghi lại trước khi tạo map. Chọn tùy ý một value làm mất dữ liệu và khiến output không tái hiện được. Cần kiểm tra key normalization trên toàn nguồn và giữ bằng chứng xung đột.

## 18. Giữ hạt và trạng thái khi xử lý dữ liệu lồng

Dữ liệu lồng chỉ trở nên dễ vận hành khi schema, null semantics, hạt và mục tiêu output được ghi rõ. Struct giúp giữ nhóm field có tên; array giữ một dãy phần tử; map giữ ánh xạ key/value, nhưng mỗi thao tác flatten/transform đều cần xem cardinality và khả năng mất thông tin.

Explode, higher-order function và map lookup là công cụ thực thi. Chất lượng nằm ở việc biết dòng nào là thật, dòng nào là placeholder, phần nào chưa biết và phép tổng hợp nào không được nhân bởi child. Khi những trạng thái đó được giữ trong schema và validation, pipeline có thể chuyển JSON lồng thành các bảng chuẩn mà vẫn giải thích được dữ liệu đã đi qua các bước nào.