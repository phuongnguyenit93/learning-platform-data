# Đọc ghi dữ liệu bằng DataFrame và schema tường minh

Một tệp đọc thành công chưa chắc đã trở thành dữ liệu đúng. Cột mã đơn có thể bị suy thành số và mất số 0 đầu; một giá trị tiền sai có thể thành null; một thư mục đầu ra tồn tại có thể chỉ chứa kết quả của lần chạy cũ. Schema tường minh giúp ứng dụng chủ động quyết định tên cột, kiểu dữ liệu và cấu trúc cần đọc, nhưng vẫn phải đi cùng kiểm tra giá trị, phạm vi nguồn và cách ghi.

Luồng đọc/ghi có thể xem là một chuỗi hợp đồng: tệp có cấu trúc nào, giá trị được diễn giải thế nào, dòng nào đủ điều kiện vào lớp dữ liệu chuẩn và dữ liệu được công bố với ngữ nghĩa gì. DataFrameReader và DataFrameWriter là công cụ thực hiện các bước đó; chúng không tự định nghĩa thay nghiệp vụ hoặc cung cấp mọi bảo đảm giao dịch.

Bài học thuộc chương **Xử lý bằng Spark** của module **DATA_ENGINEERING**. Nội dung gắn với nạp và biến đổi theo lô trong kho dữ liệu/lakehouse, kiểm soát chất lượng, nguồn gốc và vận hành DataOps. Một bảng đầu ra để dbt hoặc hệ thống downstream sử dụng cần hợp đồng rõ về hạt, kiểu, null và lần chạy, không chỉ một đường dẫn có đuôi Parquet.

Sau bài học, người học có thể:

- Dùng DataFrameReader với format, schema và options được chỉ định rõ.
- Phân biệt schema truyền tải, schema chuẩn hóa và quy tắc chất lượng dữ liệu.
- Xử lý CSV/JSON có lỗi mà giữ được bằng chứng cần điều tra.
- Ghi dữ liệu với mode phù hợp và hiểu giới hạn của append/overwrite/error/ignore.
- Đọc lại đầu ra, đối chiếu schema và dữ liệu, rồi mới quyết định công bố.

> Mọi code, lệnh, đường dẫn, tệp mẫu và kết quả trong bài là minh họa học tập, chưa được thực thi. Ví dụ sử dụng PySpark và tài liệu Spark 3.5.6 để cố định ngữ cảnh, không phải khuyến nghị phiên bản mới nhất. Bài không tạo tệp dữ liệu, không kết nối storage và không ghi bảng thật. Connector, catalog, Spark Connect, runtime được quản lý hoặc table format khác cần được đối chiếu theo khả năng/phiên bản thực tế.

## 1. DataFrame là dữ liệu có schema và kế hoạch xử lý

DataFrame có các cột với tên, kiểu và cấu trúc. Nó cũng gắn với một kế hoạch đọc/biến đổi; đối tượng Python được tạo không có nghĩa mọi dòng đã được đọc và kiểm tra đầy đủ.

Ví dụ hình thức reader:

```python
# Minh họa API, chưa thực thi.
df = (
    spark.read
    .format("csv")
    .schema(input_schema)
    .option("header", "true")
    .load(input_path)
)
```

`input_schema` và `input_path` phải được ứng dụng xác định. Đoạn này xây một DataFrame theo nguồn/cấu hình; các action hoặc thao tác cần dữ liệu sẽ buộc Spark thực hiện những phần kế hoạch tương ứng. Một số bước lấy metadata/schema có thể xảy ra sớm tùy nguồn, nên lazy evaluation cũng không có nghĩa mọi lời gọi đọc đều hoàn toàn không I/O.

Có thể dùng API tiện ích như `.csv(path)`, `.json(path)` hoặc `.parquet(path)`. Chỉ định format rõ giúp mã không phụ thuộc một default nguồn bị đổi ở runtime. Hướng dẫn [Generic Load/Save Functions](https://spark.apache.org/docs/3.5.6/sql-data-sources-load-save-functions.html) mô tả các cách đọc/ghi tương ứng.

### 1.1 Schema tường minh giải quyết điều gì?

| Quyết định | Ví dụ | Lợi ích |
|---|---|---|
| Tên cột | `order_id`, `order_date` | Có hợp đồng gọi cột rõ ràng |
| Kiểu | String, Date, Decimal | Tránh để một mẫu dữ liệu tự quyết định nghĩa kiểu |
| Cấu trúc lồng | Struct/array có kiểu con | Đọc JSON hoặc nguồn nested có cấu trúc dự kiến |
| Nullability/metadata mô tả | Cột có thể thiếu theo hợp đồng nào | Hỗ trợ biểu đạt và review schema |
| Phạm vi projection | Những field được ứng dụng đọc | Giảm phụ thuộc vào field ngoài hợp đồng khi phù hợp |

Schema không tự chứng minh khóa duy nhất, số tiền không âm, ngày hợp lệ theo nghiệp vụ, dữ liệu đủ từ nguồn hoặc không có dòng thừa. Những quy tắc này cần bước kiểm tra riêng. Cũng không coi `nullable=False` trên một schema dùng cho file reader là một constraint NOT NULL bền vững được mọi source/sink thực thi giống nhau.

### 1.2 Vì sao không phụ thuộc inference cho mọi lần chạy?

Schema inference có thể thuận tiện lúc khám phá, nhưng kết quả phụ thuộc dữ liệu mà nguồn/thuật toán thực sự quan sát, định dạng và phiên bản/cấu hình. Một cột ngày hôm nay toàn chữ số có thể được suy kiểu khác khi ngày mai xuất hiện mã alphanumeric.

Mã như `00127` thường nên giữ String nếu số 0 đầu có nghĩa. Tiền theo đơn vị cố định có thể cần Decimal thay vì floating point. Một cột chứa toàn null trong một mẫu không cung cấp đủ bằng chứng về kiểu dự kiến dài hạn.

Không cần cấm inference trong mọi hoạt động khám phá. Cần phân biệt một schema quan sát từ mẫu với hợp đồng chính thức đã được dự án chấp nhận. Khi đưa vào pipeline định kỳ, hãy chọn kiểu dựa trên nguồn/nghiệp vụ và kiểm thử các trường hợp biên.

## 2. Tách ba lớp hợp đồng

```mermaid
flowchart LR
    A["Nguồn / tệp và snapshot"] --> B["Schema truyền tải: đọc field/raw value"]
    B --> C["Chuẩn hóa và parse kiểu"]
    C --> D{"Quy tắc chất lượng"}
    D -- "Đạt" --> E["DataFrame chuẩn hóa"]
    D -- "Không đạt" --> Q["Vùng cách ly có lý do"]
    E --> W["Ghi candidate"]
    W --> R["Đọc lại và đối chiếu"]
    R --> P["Công bố theo protocol của hệ thống"]
```

### 2.1 Schema truyền tải

Lớp này mô tả cách lấy các field từ CSV, JSON hoặc nguồn khác: delimiter, header, quote, encoding, record boundary và tên/kiểu field tại bước đọc. Có thể chủ động đọc một số giá trị nhạy cảm về chất lượng dưới dạng String để giữ biểu diễn gốc trước khi parse.

Đọc raw string cũng là một schema tường minh, không phải bỏ schema. Nó có mục tiêu khác với đọc thẳng Date/Decimal. Cần giữ nguồn raw hoặc snapshot gốc nếu việc điều tra cần byte/record nguyên vẹn, vì sau CSV parsing/normalization không phải mọi chi tiết biểu diễn còn giữ được.

### 2.2 Schema chuẩn hóa

Lớp chuẩn hóa quy định các kiểu dùng cho tính toán và downstream: order_date là Date, gross/discount/net là Decimal, trạng thái được chuẩn hóa theo miền đã định. Nó cần chính sách về null, dấu thập phân, precision/scale, timezone và lỗi parse.

Một số nguồn có hợp đồng rất chặt có thể được đọc thẳng bằng schema typed. Nguồn cần cách ly lỗi theo field thường hưởng lợi từ việc giữ raw và tạo thêm cột typed. Không có một cách đọc duy nhất tốt cho mọi trường hợp.

### 2.3 Quy tắc chất lượng

Một giá trị `-2.00` parse thành Decimal thành công nhưng có thể vi phạm quy tắc discount không âm. `30.00` cũng hợp kiểu nhưng không hợp lệ nếu discount phải nhỏ hơn hoặc bằng gross 25.00. Schema đủ kiểu không tự bắt hai lỗi đó.

Ngược lại, customer_id null có thể được phép theo nghiệp vụ. Không xóa mọi dòng có null bằng `.dropna()` rồi coi dữ liệu đã sạch; cần chính sách riêng cho từng cột và giải thích số dòng bị loại.

## 3. Fixture S101: tám dòng CSV và hợp đồng rõ ràng

### 3.1 Dữ liệu nguồn

Snapshot **S101** là một CSV UTF-8 cố định, có đúng header và tám data record dưới đây. Không có dòng chứa quote, delimiter lồng hoặc multiline trong fixture; mọi dòng có sáu field đúng thứ tự. Các ca CSV cấu trúc phức tạp sẽ được bàn riêng, không âm thầm thêm vào tổng tám dòng.

```csv
order_id,customer_id,order_date,status,gross_amount,discount_amount
O1401,C01,2026-10-01,completed,120.00,20.00
O1402,C02,2026-10-01,CANCELLED,80.00,0.00
O1403,,2026-10-02,COMPLETED,60.00,5.00
O1404,C04,2026-10-02,OPEN,40.00,0.00
O1405,C05,2026-10-02,COMPLETED,abc,0.00
O1406,C06,2026-02-30,COMPLETED,50.00,0.00
O1407,C07,2026-10-03,COMPLETED,30.00,-2.00
O1408,C08,2026-10-03,COMPLETED,25.00,30.00
```

Đường dẫn ví dụ dùng ở code sau là `hdfs://training-namenode/input/orders/S101/orders.csv`; đây là địa chỉ giả định chưa tồn tại trong bài. Nó đại diện đúng snapshot S101 được cấp, không phải một thư mục mở có thể được thêm file trong lúc job chạy.

### 3.2 Hợp đồng dữ liệu học tập

- Hạt nguồn và đầu ra hợp lệ: một dòng mỗi order_id trong nguồn đơn học tập này.
- order_id bắt buộc, phải có dạng chữ O rồi các chữ số; uniqueness cần được kiểm tra riêng.
- customer_id có thể null; ô rỗng của O1403 được chuẩn hóa thành null có chủ đích.
- order_date bắt buộc, là ngày hợp lệ dạng ISO `yyyy-MM-dd`, theo quy ước ngày UTC của bài.
- status sau trim/upper phải thuộc COMPLETED, CANCELLED hoặc OPEN.
- gross_amount và discount_amount bắt buộc, dùng đơn vị **training_amount_unit**, không phải tiền tệ thực.
- Cú pháp số được chấp nhận: dấu cộng/trừ tùy chọn, phần nguyên có ít nhất một chữ số, tối đa hai chữ số sau dấu chấm; không có dấu phân cách hàng nghìn hoặc dạng số mũ.
- Hai số tiền phải biểu diễn được bằng Decimal(18,2); gross ≥ 0, discount ≥ 0 và discount ≤ gross.
- net_amount = gross_amount − discount_amount cho dòng hợp lệ; đầu ra chọn Decimal(18,2).

Fixture không có dữ liệu thuế, shipping, thanh toán hoặc hoàn tiền. Net không được tự gọi là doanh thu kế toán. CANCELLED không làm gross hoặc net tự đổi về 0: fact giữ số liệu nguồn đã hợp lệ; mart COMPLETED mới áp bộ lọc trạng thái.

### 3.3 Kết quả mong đợi trước khi viết code

| Order | Quyết định | Giải thích |
|---|---|---|
| O1401 | Hợp lệ | Chuẩn hóa `completed` thành COMPLETED; net 100.00 |
| O1402 | Hợp lệ | CANCELLED vẫn được giữ; net 80.00 |
| O1403 | Hợp lệ | customer null được cho phép; net 55.00 |
| O1404 | Hợp lệ | OPEN được cho phép; net 40.00 |
| O1405 | Cách ly | Gross không parse theo hợp đồng số |
| O1406 | Cách ly | Ngày 2026-02-30 không tồn tại |
| O1407 | Cách ly | Discount âm dù parse được thành số |
| O1408 | Cách ly | Discount lớn hơn gross |

Kỳ vọng: **8 raw record = 4 hợp lệ + 4 cách ly**. Bốn dòng hợp lệ có gross **300.00**, discount **25.00**, net **275.00**. Có hai đơn COMPLETED hợp lệ, tổng net **155.00**.

Mart COMPLETED theo ngày có hai dòng: 2026-10-01 count 1/net 100.00 và 2026-10-02 count 1/net 55.00. Không có dòng ngày 2026-10-03 từ dữ liệu hợp lệ; bài không tự tạo date spine hoặc các dòng count 0.

Không tính một tổng gross/net cho toàn raw như thể `abc` hoặc ngày sai đã có nghĩa số/ngày hợp lệ. Các tổng đối chiếu ở trên chỉ thuộc tập đạt hợp đồng.

## 4. Khai báo schema truyền tải bằng StructType

Ví dụ PySpark chưa thực thi, giả định `spark` là session do ứng dụng được quản lý cấp và có quyền chỉ trong môi trường học tập:

```python
from pyspark.sql.types import StructType, StructField, StringType

transport_schema = StructType([
    StructField("order_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("order_date", StringType(), True),
    StructField("status", StringType(), True),
    StructField("gross_amount", StringType(), True),
    StructField("discount_amount", StringType(), True),
])
```

Sáu field được đọc dưới dạng String vì mục tiêu giữ giá trị trước parse và gắn lỗi theo field. Nullable ở lớp này là lựa chọn để nhận/kiểm tra null thay vì giả vờ nguồn chắc chắn đã tuân thủ. `StructType`/`StructField` cũng hỗ trợ các kiểu con/nested khi cần; tham khảo [StructType API](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.types.StructType.html).

Một schema typed có thể được biểu diễn bằng DDL như:

```text
order_id STRING,
customer_id STRING,
order_date DATE,
status STRING,
gross_amount DECIMAL(18,2),
discount_amount DECIMAL(18,2)
```

Đây là một hợp đồng khác ở bước reader: parser sẽ phải xử lý kiểu sớm hơn. Không đặt DDL này vào code đọc string rồi mô tả như hai cách đang có cùng hành vi lỗi. Cần chọn dựa trên mục tiêu fail-fast hay giữ/cách ly dữ liệu sai và khả năng nguồn.
## 5. Đọc CSV với options thuộc hợp đồng nguồn

### 5.1 Một reader rõ định dạng và header

Ví dụ sau dùng schema string đã khai báo, chưa thực thi. Các SQLConf chỉ được đặt trên session mà ứng dụng có quyền cấu hình; không tùy tiện thay trạng thái session dùng chung của request khác.

```python
from pyspark.sql import functions as F

spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.caseSensitive", "true")
spark.conf.set("spark.sql.ansi.enabled", "true")
spark.conf.set("spark.sql.legacy.timeParserPolicy", "CORRECTED")

input_path = "hdfs://training-namenode/input/orders/S101/orders.csv"

raw = (
    spark.read
    .format("csv")
    .schema(transport_schema)
    .option("header", "true")
    .option("enforceSchema", "false")
    .option("sep", ",")
    .option("encoding", "UTF-8")
    .option("nullValue", "")
    .option("mode", "FAILFAST")
    .load(input_path)
    .withColumn("source_file", F.input_file_name())
)
```

S101 có cấu trúc CSV đúng sáu field nên reader string không gặp lỗi kiểu từ `abc`, ngày sai hoặc discount âm. FAILFAST ở đây áp dụng lỗi mà parser nhận diện trong bước đọc, không thay các quy tắc parse/quality phía sau.

Với header=true và enforceSchema=false, reader kiểm tra tên header theo vị trí và cấu hình case sensitivity của phiên bản đang xét. Nó không tự đảo lại hai cột bị hoán đổi để khớp theo tên. Trường hợp producer đổi thứ tự/header phải được phát hiện và xử lý có chủ đích. Tài liệu [CSV Files](https://spark.apache.org/docs/3.5.6/sql-data-sources-csv.html) mô tả các options này.

`input_file_name()` là metadata hỗ trợ truy vết ở đường file source tương ứng. Nó không là record ID hay một số dòng ổn định. Nếu cần vị trí record chính xác, bản raw nguyên vẹn hoặc manifest nguồn, cần thiết kế thêm bằng chứng phù hợp với nguồn/parser, không tự suy từ path.

### 5.2 Header, delimiter, quote và multiline phải đi cùng nhau

Một giá trị có dấu phẩy nằm trong quote không thể được đọc đúng bằng `split(',')` đơn giản. Một record có newline trong một field quoted cũng không tự tương đương một dòng vật lý. Cần parser CSV cùng những options producer đã thống nhất.

Khi đổi delimiter, quote, escape, encoding hoặc multiline, hãy dùng ca kiểm thử có các ký tự tương ứng. Không bật multiline chỉ như một cách chữa mọi malformed record: nó đổi cách parser xác định record và có thể ảnh hưởng khả năng chia đọc/hiệu năng.

Một thư mục input cần chứa đúng tập tệp thuộc dataset hoặc một danh sách/manifest được kiểm soát. Không đọc toàn root có cả CSV, JSON, file tạm và bản xuất cũ rồi hy vọng schema sẽ tự phân biệt. Đuôi tên tệp hỗ trợ chọn tập, nhưng không tự xác nhận nội dung hoặc snapshot đầy đủ.

### 5.3 Null và chuỗi rỗng là một quyết định dữ liệu

Trong fixture, ô customer rỗng được chuẩn hóa thành null theo hợp đồng. Nếu một nguồn khác phân biệt quoted empty string, thiếu field và một token như `NULL`, reader/normalization phải giữ và kiểm thử sự phân biệt đó khi nó có ý nghĩa.

Một cấu hình nullValue có thể làm nhiều biểu diễn gốc quy về null. Sau đó không thể suy chắc bản gốc là gì chỉ từ giá trị null trong DataFrame. Giữ snapshot nguồn/raw khi cần điều tra chi tiết hoặc thay policy parse về sau.

Không thay mọi null bằng 0 hay chuỗi `UNKNOWN` ở bước đọc nếu chưa có nghĩa nghiệp vụ. Discount null và discount 0 là hai trạng thái khác nhau trong hợp đồng S101: null không đạt, còn 0 hợp lệ.

## 6. Lỗi parser, lỗi chuyển kiểu và lỗi nghiệp vụ

### 6.1 Các chế độ parser không là data test tổng quát

| Chế độ/khái niệm | Mục tiêu | Giới hạn cần nhớ |
|---|---|---|
| FAILFAST | Dừng khi parser gặp lỗi thuộc phạm vi chế độ đó | Không bắt mọi giá trị hợp kiểu nhưng sai nghiệp vụ |
| PERMISSIVE | Cho phép giữ/cách biểu diễn lỗi theo source/schema/options | Phải thiết kế trường lỗi và đối chiếu dữ liệu còn giữ được |
| DROPMALFORMED khi source/API hỗ trợ | Bỏ record parser xem là malformed | Có thể làm mất bằng chứng nếu không có đối soát riêng |
| Rule nghiệp vụ | Giá trị, miền, khóa và quan hệ cần đạt | Cần được ứng dụng/test định nghĩa rõ |

Với CSV, ít hoặc nhiều token hơn số field schema không nhất thiết bị xem là corrupt theo cách người học đoán; có thể có field được điền null hoặc token thừa bị bỏ trong hành vi tương ứng. Vì vậy FAILFAST không là một bảo đảm đếm đủ sáu token cho mọi nguồn. Nếu hợp đồng yêu cầu kiểm tra record width chính xác, cần một bước xác minh parser/ingestion phù hợp, không dùng split đơn giản làm thay parser quote-aware.

S101 đã quy định mọi record đúng width để bài tập tập trung vào chuyển kiểu/quality. Không suy rằng reader minh họa đã bao phủ một nguồn tùy ý có quote sai hoặc field thừa.

### 6.2 Giữ record lỗi cấu trúc khi cần

Một thiết kế PERMISSIVE có thể khai báo một String field mang tên đã cấu hình ở `columnNameOfCorruptRecord` để giữ chuỗi parser đánh dấu corrupt. Cần kiểm tra hành vi của đúng CSV/JSON reader/schema đang dùng và giữ nguồn raw; không mặc định mọi record sai của mọi loại sẽ tự xuất hiện đầy đủ trong trường đó.

Nếu chỉ đọc các cột được projection yêu cầu, parser có thể không đánh giá cùng tập field như một lần đọc/validation đầy đủ. Một count hoặc query chỉ trên cột lỗi cũng có những giới hạn/tối ưu theo source. Cần materialize/validation theo đường được hỗ trợ và kiểm tra thật những cột hợp đồng yêu cầu.

Không ghi một đoạn code PERMISSIVE rồi báo số raw=accepted+rejected nếu chưa biết record đã bị bỏ ở bước parser nào. Sổ đối soát cần tách lỗi file, lỗi record, lỗi field và lỗi nghiệp vụ khi các tầng này có thể làm thay đổi tập dữ liệu.

### 6.3 Bỏ file hỏng khác bỏ dòng malformed

Các option như ignoreCorruptFiles hoặc ignoreMissingFiles có thể làm job tiếp tục trên tập tệp còn đọc được theo nguồn/cơ chế hỗ trợ. Chúng không sửa file và không chứng minh batch đầy đủ. Hướng dẫn [Generic File Source Options](https://spark.apache.org/docs/3.5.6/sql-data-sources-generic-options.html) phân biệt các lựa chọn ở mức file.

Nếu mục tiêu cần snapshot đầy đủ, việc bỏ một file có thể làm tổng/khóa thiếu mà job vẫn hoàn tất phần còn lại. Hãy kiểm tra manifest nguồn, số file/record dự kiến hoặc đối soát phù hợp; đừng dùng các option ignore như một cách chung để luôn có exit code thành công.

## 7. Chuẩn hóa raw và parse kiểu có giữ bằng chứng

### 7.1 Giữ cột raw trước khi chuyển kiểu

Đoạn tiếp theo dùng DataFrame raw của S101, chưa thực thi. Các cột raw được trim theo policy của fixture và giữ tên riêng; source snapshot gốc vẫn là nơi giữ biểu diễn trước CSV parsing/trim.

```python
field_names = [field.name for field in transport_schema.fields]

normalized = raw.select(
    *[
        F.when(F.trim(F.col(name)) == F.lit(""), F.lit(None).cast("string"))
        .otherwise(F.trim(F.col(name)))
        .alias(name + "_raw")
        for name in field_names
    ],
    F.col("source_file"),
)

parsed = (
    normalized
    .withColumn("order_id", F.col("order_id_raw"))
    .withColumn("customer_id", F.col("customer_id_raw"))
    .withColumn("status", F.upper(F.col("status_raw")))
    .withColumn("order_date", F.expr("try_cast(order_date_raw as date)"))
    .withColumn("gross_amount", F.expr("try_cast(gross_amount_raw as decimal(18,2))"))
    .withColumn(
        "discount_amount",
        F.expr("try_cast(discount_amount_raw as decimal(18,2))"),
    )
)
```

`try_cast` trong SQL của phiên bản đang xét được dùng có chủ đích để các lỗi giá trị parse có thể thành null rồi được gắn mã lỗi, dù ANSI được bật cho các phép toán khác. Nó không biến null thành dữ liệu đúng và không được hỗ trợ đồng nhất ở mọi engine/phiên bản; phải đối chiếu runtime trước khi sao chép. Các cấu hình cast/ANSI và những đường tolerant tương ứng được mô tả trong [ANSI Compliance](https://spark.apache.org/docs/3.5.6/sql-ref-ansi-compliance.html).

Không dùng `try_cast` cho một kiểu cast không được engine hỗ trợ rồi mong mọi lỗi đều được nuốt. Lỗi syntax/type không hợp lệ ở cấp kế hoạch vẫn cần xử lý đúng như lỗi ứng dụng.

### 7.2 Chấp nhận biểu diễn số và ngày theo hợp đồng

Cast Decimal có thể làm tròn một biểu diễn nhiều chữ số thập phân theo semantics tương ứng. S101 chỉ cho tối đa hai chữ số sau dấu chấm, nên cần kiểm tra lexical rule trước khi chấp nhận, không chỉ typed value khác null.

```python
money_pattern = r"^[+-]?[0-9]+(?:\.[0-9]{1,2})?$"
date_pattern = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"

checked_parse = (
    parsed
    .withColumn(
        "_order_id_ok",
        F.coalesce(F.col("order_id_raw").rlike(r"^O[0-9]+$"), F.lit(False)),
    )
    .withColumn(
        "_date_ok",
        F.coalesce(
            F.col("order_date_raw").rlike(date_pattern)
            & F.col("order_date").isNotNull()
            & (F.date_format("order_date", "yyyy-MM-dd") == F.col("order_date_raw")),
            F.lit(False),
        ),
    )
    .withColumn(
        "_gross_ok",
        F.coalesce(
            F.col("gross_amount_raw").rlike(money_pattern)
            & F.col("gross_amount").isNotNull(),
            F.lit(False),
        ),
    )
    .withColumn(
        "_discount_ok",
        F.coalesce(
            F.col("discount_amount_raw").rlike(money_pattern)
            & F.col("discount_amount").isNotNull(),
            F.lit(False),
        ),
    )
)
```

Regex ngày chỉ kiểm tra hình thức, không chứng minh ngày tồn tại; typed parse và round-trip bổ sung phần đó theo cấu hình đã nêu. Regex số cũng không tự kiểm tra precision/range Decimal; typed null giúp phát hiện những giá trị không thể biểu diễn trong kiểu đích.

Dấu âm được grammar cho phép parse để có thể phân biệt lỗi biểu diễn với lỗi discount âm. Các quy tắc thương mại về gross/discount được áp tiếp. Không đổi `abc` thành 0 hoặc `2026-02-30` thành một ngày tùy ý chỉ để giữ đủ tám dòng ở lớp chuẩn.

### 7.3 Gắn nhiều mã lỗi khi nhiều điều kiện vi phạm

```python
rules = [
    F.when(~F.col("_order_id_ok"), F.lit("INVALID_ORDER_ID")),
    F.when(~F.col("_date_ok"), F.lit("INVALID_ORDER_DATE")),
    F.when(
        F.col("status").isNull()
        | ~F.col("status").isin("COMPLETED", "CANCELLED", "OPEN"),
        F.lit("INVALID_STATUS"),
    ),
    F.when(~F.col("_gross_ok"), F.lit("INVALID_GROSS_AMOUNT")),
    F.when(~F.col("_discount_ok"), F.lit("INVALID_DISCOUNT_AMOUNT")),
    F.when(F.col("gross_amount") < F.lit(0), F.lit("NEGATIVE_GROSS")),
    F.when(F.col("discount_amount") < F.lit(0), F.lit("NEGATIVE_DISCOUNT")),
    F.when(
        F.col("discount_amount") > F.col("gross_amount"),
        F.lit("DISCOUNT_EXCEEDS_GROSS"),
    ),
]

classified = checked_parse.withColumn(
    "error_codes",
    F.filter(F.array(*rules), lambda code: code.isNotNull()),
)

accepted_rows = classified.where(F.size("error_codes") == F.lit(0))
rejected_rows = classified.where(F.size("error_codes") > F.lit(0))
```

Trong fixture, bốn dòng cách ly mỗi dòng có một mã chính tương ứng với bảng kỳ vọng: INVALID_GROSS_AMOUNT, INVALID_ORDER_DATE, NEGATIVE_DISCOUNT, DISCOUNT_EXCEEDS_GROSS. Trong dữ liệu khác, một dòng có thể vi phạm nhiều rule, nên tổng lượt mã lỗi không nhất thiết bằng số dòng rejected.

Không có rule cấm customer_id null vì hợp đồng cho phép. Đó là một quyết định có kiểm tra, không phải một lỗ hổng được vá bằng cách dropna toàn bảng. Các null trong điều kiện so tiền không tự là true; các rule parse đã tạo đường lỗi cho giá trị thiếu/không parse được.

### 7.4 Uniqueness là kiểm tra cấp tập dữ liệu

Các rule trên là kiểm tra theo dòng, chưa chứng minh order_id duy nhất. Trước khi công bố lớp chuẩn, cần đối chiếu duplicate trên tập hợp lệ và phạm vi nguồn mà hạt dữ liệu yêu cầu.

```python
# Kế hoạch kiểm tra duplicate, chưa thực thi.
duplicate_ids = (
    accepted_rows
    .groupBy("order_id")
    .count()
    .where(F.col("count") > F.lit(1))
)
```

Nếu kiểm tra thực tế phát hiện duplicate, cần policy dừng batch, cách ly mọi dòng của khóa xung đột hoặc chọn phiên bản theo một quy tắc hợp lệ đã định. Không tự dùng dropDuplicates(order_id) để chọn một dòng bất kỳ rồi ghi nhận đã đạt hạt.

S101 không có duplicate nên kỳ vọng 4 accepted/4 rejected vẫn đúng. Pipeline production cần thực thi và kiểm tra kết quả của kế hoạch duplicate; chỉ định nghĩa biến `duplicate_ids` chưa làm gate tự chặn.

## 8. Tạo DataFrame chuẩn và mart từ tập đã đạt

```python
curated = (
    accepted_rows
    .withColumn(
        "net_amount",
        (F.col("gross_amount") - F.col("discount_amount")).cast("decimal(18,2)"),
    )
    .withColumn("input_snapshot_id", F.lit("S101"))
    .select(
        "order_id",
        "customer_id",
        "order_date",
        "status",
        "gross_amount",
        "discount_amount",
        "net_amount",
        "input_snapshot_id",
        "source_file",
    )
)

mart = (
    curated.where(F.col("status") == F.lit("COMPLETED"))
    .groupBy("order_date")
    .agg(
        F.count(F.lit(1)).alias("completed_order_count"),
        F.sum("net_amount").alias("completed_net_amount"),
    )
)
```

Net được cast tường minh về kiểu đích đã chọn. Trong hợp đồng accepted, 0 ≤ discount ≤ gross và gross đã nằm trong Decimal(18,2), nên net không cần lớn hơn gross; điều đó hỗ trợ tính hợp lệ của kiểu đích ở fixture. Không suy cùng kết luận cho một phép nhân/tổng hợp khác có thể tăng precision hoặc overflow.

Các cột metadata S101/source_file giúp truy vết nhưng không là bảo đảm idempotence. Cùng snapshot_id xuất hiện hai lần trong một append vẫn có thể tạo duplicate. Trường source_file cũng không thay order_id hay thứ tự phiên bản nghiệp vụ.
## 9. JSON và dữ liệu lồng nhau

### 9.1 JSON Lines khác một tài liệu nhiều dòng

Một nguồn JSON Lines thường có mỗi record là một object JSON tự chứa trên một dòng. Một tài liệu JSON được format nhiều dòng hoặc một mảng object có record boundary khác, cần options phù hợp. Không bật/tắt multiLine chỉ từ đuôi `.json`.

Ví dụ độc lập với S101:

```json
{"order_id":"J1","shipping":{"country":"VN"},"items":[{"sku":"A","qty":2}]}
{"order_id":"J2","shipping":null,"items":[]}
```

Đây là hai record JSON Lines, không phải một tài liệu JSON duy nhất hợp lệ nếu ghép nguyên hai dòng như một object. Hướng dẫn [JSON Files](https://spark.apache.org/docs/3.5.6/sql-data-sources-json.html) mô tả mặc định record theo dòng và option multiLine cho dạng tài liệu phù hợp.

Hai record này là tình huống riêng; không cộng vào tám dòng nguồn S101 hoặc tính net từ chúng. Bài chỉ dùng chúng để mô tả schema lồng.

### 9.2 Khai báo Struct và Array rõ kiểu con

```python
from pyspark.sql.types import ArrayType, IntegerType

nested_schema = StructType([
    StructField("order_id", StringType(), True),
    StructField(
        "shipping",
        StructType([
            StructField("country", StringType(), True),
        ]),
        True,
    ),
    StructField(
        "items",
        ArrayType(
            StructType([
                StructField("sku", StringType(), True),
                StructField("qty", IntegerType(), True),
            ]),
            containsNull=True,
        ),
        True,
    ),
])

# Đường dẫn minh họa, chưa đọc.
nested = (
    spark.read
    .schema(nested_schema)
    .option("mode", "FAILFAST")
    .option("multiLine", "false")
    .json("hdfs://training-namenode/input/json-lines/example.json")
)
```

`shipping` null khác với một struct có country null ở mức ngữ nghĩa, còn array rỗng khác array null. Thiếu field và field có JSON null có thể cùng được biểu diễn thành null sau bước đọc theo schema; nếu hợp đồng cần phân biệt sự hiện diện key, phải giữ/kiểm tra biểu diễn raw hoặc metadata phù hợp trước khi sự phân biệt đó mất.

Schema chỉ đọc các field đã khai báo không tự báo mọi field mới ngoài hợp đồng. Đó có thể là projection có chủ đích, nhưng không là một cơ chế drift detector đầy đủ. Nếu muốn từ chối unknown field hoặc phát hiện field bắt buộc vắng, cần bước kiểm tra nguồn/schema riêng.

Nullability của struct, array và phần tử array là những thuộc tính khác nhau. Khi ghi hoặc đọc nguồn khác, phải kiểm tra khả năng thực thi hợp đồng, không tự coi tất cả nullable=False/containsNull=False đều là constraint lưu trữ được mọi reader/writer bảo toàn.

### 9.3 Đọc nested không tự quyết định cách bung dòng

Một order có nhiều item vẫn có thể là một dòng DataFrame chứa array. Dùng explode hoặc các phép join/flatten sau đó có thể đổi hạt và số dòng; đó là biến đổi cần được mô tả riêng.

Không so count trước/sau explode rồi gọi số dòng tăng là duplicate nếu hạt đã chủ động chuyển từ order sang item. Ngược lại, nếu đầu ra vẫn yêu cầu một dòng/order, phải có quy tắc gộp/giữ cấu trúc phù hợp chứ không bỏ qua fanout.

## 10. Parquet giữ kiểu nhưng không thay data contract

### 10.1 Lợi ích của định dạng có schema

Parquet lưu schema với dữ liệu theo định dạng cột, hỗ trợ các đường đọc/ghi phân tích phù hợp. Đầu ra Decimal/Date không cần bị xuất thành text rồi để consumer đoán lại như một CSV không có hợp đồng kèm theo. Hướng dẫn [Parquet Files](https://spark.apache.org/docs/3.5.6/sql-data-sources-parquet.html) mô tả khả năng lưu schema và hành vi reader.

Định dạng có schema không tự bảo đảm dữ liệu đúng nghiệp vụ. Parquet có thể chứa order_id trùng, discount âm hoặc số tiền sai mà vẫn là file hợp lệ. Một thư mục cũng có thể bị trộn file có schema không tương thích nếu các writer không được quản lý.

### 10.2 Schema do reader chỉ định không là phép cast vạn năng

Một field vật lý được ghi theo một kiểu không nhất thiết đọc được bằng mọi kiểu được ép trong schema reader. Có khác biệt giữa yêu cầu reader projection, khả năng chuyển kiểu của format và một biểu thức cast sau khi đã đọc dữ liệu theo kiểu phù hợp.

Nếu file cũ có money là string còn hợp đồng mới là decimal, cần một migration/parse có kiểm tra; không chỉ thêm `.schema(decimal_schema)` rồi coi mọi nội dung vật lý đã được đổi. Cần đọc/đối chiếu schema thật và dữ liệu, nêu rõ cách xử lý giá trị không chuyển được.

Cùng là Decimal nhưng precision/scale khác có thể có ảnh hưởng đến range, làm tròn và downstream. Cùng là timestamp nhưng instant/local-time semantics khác cũng cần được xem xét; không chỉ so tên cột.

### 10.3 Schema merging là hợp nhất mô tả, không hoàn tất migration

Khi nhiều file Parquet có schema khác nhau, các options/đường đọc có thể hợp nhất schema theo khả năng và cấu hình. Cột mới ở một nhóm file có thể dẫn tới null ở file cũ; kiểu xung đột có thể không hợp nhất như người viết kỳ vọng.

Bật mergeSchema không tính lại giá trị lịch sử, không giải thích một cột bị đổi nghĩa và không tự bảo vệ contract của consumer. Nó cũng có chi phí metadata cần xét. Dự án nên có version hợp đồng, quy tắc field thêm/bỏ/đổi kiểu và kiểm tra khả năng đọc qua giai đoạn chuyển đổi.

Nếu consumer chỉ đọc schema projection đã pin, field mới có thể không hiện trong DataFrame, nhưng điều đó không chứng minh nguồn vật lý không drift. Cần phân biệt chế độ “đọc các field cần dùng” với “kiểm tra toàn bộ schema nguồn”.

## 11. Chọn save mode theo ý nghĩa lần chạy

| Mode | Ý nghĩa thông thường ở lớp writer đang xét | Điều không tự bảo đảm |
|---|---|---|
| `error` / `errorifexists` | Báo lỗi nếu đích đã có theo cách source/sink kiểm tra | Không là distributed mutex chống mọi writer đua nhau |
| `append` | Thêm dữ liệu theo khả năng sink | Không tự deduplicate, upsert hoặc exactly-once |
| `overwrite` | Thay nội dung/phạm vi theo API và cấu hình áp dụng | Không tự rollback, không luôn chỉ sửa đúng ngày dữ liệu đang có |
| `ignore` | Có thể không ghi gì nếu đích đã tồn tại | Không chứng minh dữ liệu cũ bằng dữ liệu mới |

Với save mode file thông thường, không giả định chúng có khóa/giao dịch nguyên tử chung; tài liệu [Generic Load/Save Functions](https://spark.apache.org/docs/3.5.6/sql-data-sources-load-save-functions.html) nêu rõ các giới hạn đó. Table format hoặc catalog có cơ chế transaction riêng cần đọc theo giao thức thực tế, không áp kết luận về một path Parquet thường cho mọi bảng giao dịch và ngược lại.

### 11.1 Append cùng batch hai lần sẽ nhân dữ liệu nếu không có chống trùng

Nếu ghi bốn dòng curated S101 vào một đích trống bằng append, rồi append lại cùng bốn dòng không có protocol chống trùng, kết quả có thể là tám dòng/net 550. Các order_id hợp lệ xuất hiện hai lần. Nếu mart cộng mọi COMPLETED trong đích đó, net sẽ thành 310 thay vì 155.

Cùng input_snapshot_id không tự khiến writer bỏ qua batch đã thấy. Cần cơ chế idempotence ở lớp điều phối/sink: định danh batch đã commit, upsert theo khóa với hợp đồng phiên bản, ghi candidate bất biến rồi publish hoặc cách phù hợp với nền tảng.

Không dùng dropDuplicates cuối pipeline như một bảo đảm exactly-once chung: nếu hai phiên bản cùng order_id khác số tiền, cần quy tắc phiên bản/ưu tiên, không chọn một bản tùy ý.

### 11.2 Overwrite có thể tác động rộng hơn dự kiến

Với một root path, overwrite có thể thay toàn bộ vùng mà writer/API đó quản lý. Với bảng/partition overwrite, phạm vi còn phụ thuộc API, cấu hình static/dynamic và tính năng table format. Không suy rằng DataFrame chỉ chứa ngày 2/10 thì writer chắc chắn chỉ thay ngày 2/10.

Không đọc lazy từ một path rồi overwrite chính path đó mà chưa có một kế hoạch an toàn phù hợp. Lúc action ghi thực hiện, đầu vào có thể vẫn cần được đọc; cache không tự là một snapshot bền vững cho mọi trường hợp mất block hoặc thay đổi file.

Để sửa dữ liệu production, cần scope, writer control, bản trước/phương án phục hồi và bằng chứng sau ghi. Một ví dụ học tập nên dùng candidate path mới để có thể xem xét trước khi quyết định công bố.

### 11.3 Ignore có thể che lần chạy chưa cập nhật

Nếu đích tồn tại từ lần trước, mode ignore có thể kết thúc mà dữ liệu S101 mới không được lưu. Không ghi log “đã tải xong S101” chỉ vì không có exception. Cần biết writer đã làm gì, đích hiện chứa snapshot nào và có đạt hợp đồng lần chạy không.

Mode errorifexists hữu ích để từ chối tái sử dụng nhầm một đường output của attempt, nhưng không tự xử lý recovery khi attempt trước ghi một phần hoặc query remote còn hoạt động. Cần registry/commit state và kiểm tra đường đích tương ứng.

## 12. Ghi candidate và vùng cách ly theo lần chạy

### 12.1 Chọn output có phạm vi rõ

Ví dụ sau tiếp tục dùng curated/rejected_rows của S101; chưa có action nào được thực thi. Hai path là vùng mới theo run/attempt giả định, không được dùng như root production:

```python
candidate_path = (
    "hdfs://training-namenode/output/orders/run-S101-attempt-1/curated"
)
quarantine_path = (
    "hdfs://training-namenode/output/orders/run-S101-attempt-1/quarantine"
)

# Chỉ chạy sau khi các gate cấu trúc, đối soát và uniqueness đã đạt.
(
    curated.write
    .format("parquet")
    .mode("errorifexists")
    .option("compression", "snappy")
    .save(candidate_path)
)

quarantine = (
    rejected_rows
    .withColumn("input_snapshot_id", F.lit("S101"))
    .select(
        *[name + "_raw" for name in field_names],
        "error_codes",
        "input_snapshot_id",
        "source_file",
    )
)

(
    quarantine.write
    .format("parquet")
    .mode("errorifexists")
    .save(quarantine_path)
)
```

Hai lần save không tự là một transaction chung. Nếu curated ghi xong còn quarantine lỗi, run cần ghi rõ trạng thái chưa hoàn tất và chưa được publish theo policy yêu cầu cả hai. Không tự coi chỉ một path xuất hiện là cả batch đã commit đúng.

Quarantine giữ giá trị raw đã normalize và mã lỗi. Nếu cần byte/quote/record gốc, giữ nguồn S101 hoặc lớp raw nguyên vẹn; các cột `_raw` ở đây đã qua parser/trim nên không có mục tiêu tái tạo từng byte CSV ban đầu.

Quarantine cũng chứa dữ liệu nguồn có thể nhạy cảm. Quyền, retention và đường xử lý sửa/tái nạp cần được quản lý; không xuất toàn bộ dòng sai vào log công khai chỉ vì nó là dữ liệu “lỗi”.

### 12.2 Chuẩn hóa schema output ở mức cột và kiểu

Một schema reader dự kiến cho candidate:

```python
from pyspark.sql.types import DateType, DecimalType

curated_schema = StructType([
    StructField("order_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("order_date", DateType(), True),
    StructField("status", StringType(), True),
    StructField("gross_amount", DecimalType(18, 2), True),
    StructField("discount_amount", DecimalType(18, 2), True),
    StructField("net_amount", DecimalType(18, 2), True),
    StructField("input_snapshot_id", StringType(), True),
    StructField("source_file", StringType(), True),
])
```

Nullable=True ở schema đọc không có nghĩa order_id/date được phép null trong sản phẩm. Các invariant đó thuộc gate kiểm tra dữ liệu. Một số reader/format có thể mở rộng nullability vì lý do tương thích; so schema cần định nghĩa những thuộc tính nào phải bằng và những khác biệt nào được chấp nhận.

Nên so schema vật lý quan sát được với hợp đồng trước hoặc cùng lúc đọc có projection tường minh. Nếu chỉ chỉ định một schema gồm các field cần đọc, có thể không thấy cột ngoài hợp đồng; không gọi phép projection đó là kiểm tra drift toàn bộ nguồn.

### 12.3 Đọc lại bằng đúng format và hợp đồng

```python
# Minh họa, chưa thực thi.
observed_output = spark.read.format("parquet").load(candidate_path)

# Ứng dụng so tên/kiểu/cấu trúc của observed_output với curated_schema
# theo chính sách schema đã định, trước khi coi output hợp lệ.

reloaded = (
    spark.read
    .format("parquet")
    .schema(curated_schema)
    .load(candidate_path)
)
```

Không đọc Parquet bằng CSV reader hoặc thêm `header=true` rồi mong nó đổi format. Compression/encoding/format cần được bên đọc hỗ trợ theo đúng dữ liệu được ghi, không suy từ tên thư mục.

Một `_SUCCESS` hoặc file part tồn tại hỗ trợ thông tin về đường ghi theo committer tương ứng, không tự chứng minh dữ liệu đủ khóa, đúng snapshot hoặc đã được consumer chấp nhận. Cần các đối chiếu dữ liệu/metadata sau đọc.

## 13. Đối chiếu dữ liệu trước và sau ghi

### 13.1 Số liệu đối soát của S101

| Chỉ số | Kỳ vọng |
|---|---:|
| Data record raw, không tính header | 8 |
| Accepted | 4 |
| Rejected | 4 |
| Order_id distinct trong curated | 4 |
| Null order_id/date/amount bắt buộc trong curated | 0 |
| Null customer_id trong curated | 1 |
| Tổng gross/discount/net curated | 300.00 / 25.00 / 275.00 |
| COMPLETED hợp lệ | 2 |
| Net COMPLETED hợp lệ | 155.00 |
| Dòng mart COMPLETED theo ngày | 2 |

Phương trình 8=4+4 cần được kiểm tra trên cùng tập raw đã đọc và policy không làm rơi dòng âm thầm. Nếu parser đã bỏ record hoặc nguồn thay đổi giữa hai action, phép cộng từ hai tập khác nhau không chứng minh đầy đủ.

Một action count chưa đánh giá mọi biểu thức không được downstream dùng. Với các cột parse/amount cần kiểm tra, thiết kế validation thật sự dùng các cột đó, đọc error_codes và số liệu tương ứng. Định nghĩa biến thống kê không tự làm gate chạy.

### 13.2 Đối chiếu multiset theo cùng thứ tự cột

Nếu mục tiêu là dữ liệu sau ghi giữ nguyên curated, có thể so hai chiều bằng phép giữ multiplicity như exceptAll, với cùng cột/thứ tự/kiểu đã xác minh:

```python
# Các DataFrame và path chỉ là ví dụ, chưa thực thi.
compare_columns = [field.name for field in curated_schema.fields]

before_write = curated.select(*compare_columns)
after_read = reloaded.select(*compare_columns)

missing_after_write = before_write.exceptAll(after_read)
unexpected_after_write = after_read.exceptAll(before_write)
```

Gate thực tế cần kiểm tra hai tập khác biệt rỗng, đồng thời chạy các invariant/hạt đã yêu cầu. Không chỉ khai báo hai biến rồi báo PASS. Thứ tự cột quan trọng với phép so theo vị trí; kiểu đã khác cần được xử lý như một phát hiện schema, không cast tùy ý để ép diff biến mất.

Không yêu cầu cùng thứ tự dòng sau round-trip nếu hợp đồng không có sort/order. File phân tán không tự bảo toàn một thứ tự toàn cục chỉ vì lúc show trước ghi nhìn có vẻ sắp xếp.

### 13.3 Phân biệt schema đúng với dữ liệu đúng

Một schema hoàn toàn khớp vẫn có thể chứa tám dòng do append lặp. Một count đúng bốn vẫn có thể mất O1403 và trùng O1401 trong một tập dữ liệu khác. Một tổng net đúng có thể do sai lệch bù trừ.

Với S101, cần kiểm tra cả bốn order_id và net tương ứng, trạng thái đã chuẩn hóa, customer null được giữ ở O1403 và ngày đúng. Sau đó kiểm tra mart hai ngày theo oracle. Metadata snapshot/path phải gắn đúng attempt được đọc lại, không lấy output cũ làm bằng chứng cho lần mới.

### 13.4 Giữ nguồn ổn định khi nhiều action dùng lại kế hoạch

DataFrame lazy có thể được tính qua nhiều action kiểm tra và ghi. Nếu input path thay nội dung trong lúc chạy, các action không mặc nhiên có cùng snapshot. Cần nguồn bất biến/manifest/table snapshot hoặc một cách materialize có hợp đồng phù hợp.

Cache/persist có thể giảm tính lại nếu dữ liệu được dùng nhiều lần, nhưng block có thể chưa được tạo hoặc bị mất/tính lại. Nó không tự là một snapshot lưu trữ bền vững cho mọi tình huống thay đổi file. Chọn chiến lược theo yêu cầu tính nhất quán, không chỉ để các count trong ví dụ tình cờ bằng nhau.
## 14. Một gate kiểm tra phải thực sự được thực hiện

### 14.1 Tính một bản thống kê nhỏ từ classified

Các biến accepted_rows, rejected_rows và duplicate_ids ở phần trước mới mô tả kế hoạch. Một ứng dụng cần action để lấy bằng chứng, kiểm tra điều kiện và chỉ cho writer tiếp tục khi đạt policy.

Ví dụ sau chỉ áp cho **fixture S101**, chưa thực thi. Nó thu một dòng thống kê về driver, không collect toàn bộ nguồn:

```python
fixture_stats = (
    classified.agg(
        F.count(F.lit(1)).alias("raw_rows"),
        F.coalesce(
            F.sum(F.when(F.size("error_codes") == 0, 1).otherwise(0)),
            F.lit(0),
        ).alias("accepted_rows"),
        F.coalesce(
            F.sum(F.when(F.size("error_codes") > 0, 1).otherwise(0)),
            F.lit(0),
        ).alias("rejected_rows"),
    )
    .first()
)

if (
    fixture_stats["raw_rows"] != 8
    or fixture_stats["accepted_rows"] != 4
    or fixture_stats["rejected_rows"] != 4
):
    raise ValueError("S101 không đạt đối soát dòng theo fixture")

if duplicate_ids.limit(1).count() != 0:
    raise ValueError("Không được ghi curated khi order_id hợp lệ bị trùng")
```

Lệnh thực tế phải được đặt trước phần save cần bảo vệ trong entrypoint. Code học tập trong bài được trình bày theo từng ý, không phải một script đã được sắp và chạy trọn vẹn. Việc có một đoạn gate trong tài liệu không tự chặn một writer khác hoặc một nhánh code bỏ qua nó.

Các ngưỡng 8/4/4 không là ngưỡng chất lượng dùng chung cho production. Một batch sản xuất cần số lượng/đối soát dự kiến từ nguồn hoặc hợp đồng phù hợp. Policy có thể chấp nhận một tỷ lệ cách ly hoặc yêu cầu không có dòng lỗi, nhưng phải xác định trước, có chủ sở hữu và không âm thầm đổi sau khi xem kết quả.

### 14.2 Đếm dòng cách ly khác đếm số lỗi

Với S101, bốn rejected có bốn lượt mã lỗi vì mỗi dòng có đúng một vi phạm được mô tả. Nguồn khác có thể có một dòng vừa sai ngày vừa sai tiền. Khi explode error_codes để báo cáo, mẫu số là lượt vi phạm chứ không còn là số record cách ly duy nhất.

Nên giữ cả hai chỉ số: số dòng bị cách ly và phân bố mã lỗi. Một bản ghi chất lượng cần snapshot/run/attempt, rule version và phạm vi mà số đo thuộc về. Cần phân biệt dữ liệu chưa đọc được ở mức file với dòng đã đọc và bị rule từ chối.

Nếu muốn lưu output hợp lệ trước rồi mới thông báo một lỗi chất lượng, phải có cơ chế không công bố candidate chưa được chấp nhận. Không để consumer đọc trực tiếp một path đang ghi mà policy vẫn gọi là “đã chặn publish”.

### 14.3 Khi gate không đủ bằng chứng

Nếu nguồn thiếu file, reader bị hủy, schema không xác minh được hoặc readback lỗi, không có cơ sở ghi batch là đạt. Tách “phát hiện dữ liệu không đạt” khỏi “chưa thu được bằng chứng kiểm tra”: cả hai có thể chặn công bố nhưng cần cách xử lý vận hành khác nhau.

Một exception lúc client mất kết nối không luôn cho biết server đã ghi đến đâu. Cần query/application status, log và trạng thái output theo giao thức sink. Không tự append lại một batch chưa rõ commit rồi gọi retry là an toàn.

## 15. Ghi theo path và ghi thành bảng catalog

### 15.1 Path xác định vị trí dữ liệu; bảng thêm một lớp metadata

Ghi Parquet vào path tạo dataset ở storage theo cơ chế writer. Consumer cần biết format, location, schema và snapshot nào được chấp nhận. Một bảng catalog còn gắn tên logical, metadata, quyền và các khả năng quản lý tương ứng với catalog/provider.

Ví dụ minh họa cho một catalog thử nghiệm đã được cấp, chưa thực thi:

```python
# Provider và namespace chỉ là ví dụ; cần catalog tương ứng hỗ trợ.
(
    curated.write
    .format("parquet")
    .mode("errorifexists")
    .saveAsTable("training_qa.orders_s101_attempt1")
)

read_from_catalog = spark.table("training_qa.orders_s101_attempt1")
```

Đây không phải bằng chứng một catalog `training_qa` đã tồn tại hay caller có quyền tạo bảng. Cần xác minh namespace, location, principal, provider và ownership theo runtime. Một tên hai phần ở ví dụ không đại diện đầy đủ mọi catalog ba cấp hoặc mọi dịch vụ.

Ghi bảng có thể dùng managed/external location hoặc protocol của table format theo cách nền tảng hỗ trợ. Hành vi drop bảng, giữ file, overwrite và commit không được suy chung từ một ví dụ path Parquet. Khi xử lý dữ liệu thật, cần biết lớp nào là authority của metadata và cách consumer tìm phiên bản hiện tại.

### 15.2 Không coi mọi API ghi là ghép cột theo tên

Một số API có ngữ nghĩa theo vị trí. Đặc biệt, tài liệu [DataFrameWriter.insertInto](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.insertInto.html) nêu việc resolve cột theo vị trí thay vì tên.

Nếu bảng có thứ tự `(gross_amount, discount_amount)` còn DataFrame đi theo `(discount_amount, gross_amount)`, hai cột cùng kiểu decimal có thể bị ghi nhầm vị trí mà kiểu không giúp phát hiện. Cần chọn cột theo đúng schema đích và kiểm tra tên/kiểu/thứ tự trước API đó.

Không áp ngữ nghĩa insertInto cho mọi API khác, và không mặc định saveAsTable, SQL INSERT, DataFrameWriterV2 hoặc connector bên ngoài có cùng cách ghép. Đọc hợp đồng của đúng API/provider rồi kiểm tra bằng ca có giá trị phân biệt; hai cột đều 0 sẽ không giúp lộ việc hoán đổi.

### 15.3 Tên bảng không thay bằng chứng đã công bố

Một bảng được tạo thành công có thể chưa qua kiểm tra hoặc chứa snapshot cũ. Cần một đường công bố rõ nếu consumer yêu cầu chỉ thấy dữ liệu đạt quality gate. Đó có thể là một pointer/view hoặc cơ chế transaction/versioning của nền tảng; phải được thiết kế và kiểm chứng, không chỉ đặt tên bảng là `curated`.

Không mặc định cập nhật catalog, curated path và quarantine path là một transaction chung. Một hồ sơ run nên giữ trạng thái từng phần và điểm nào được xem là hoàn tất. Nếu publish lỗi sau khi candidate đã ghi, thường cần phục hồi/tiếp tục ở đúng bước, không lặp toàn bộ append thiếu chống trùng.

## 16. Bố cục đầu ra: partition, file và khả năng đọc

### 16.1 Số task không là số file cố định

DataFrame ghi phân tán có thể tạo nhiều file part và metadata/marker theo sink. Một thư mục đầu ra không phải một CSV/Parquet file duy nhất. Không đưa cả thư mục cho một consumer chỉ nhận một file mà chưa có bước xuất phù hợp.

Số file chịu ảnh hưởng số partition thực thi, dữ liệu rỗng, writer behavior, giới hạn record/file, partition lưu trữ và các tối ưu runtime. `repartition(n)` hoặc `coalesce(n)` chỉ là một phần kế hoạch; không tự cam kết có đúng n file dữ liệu trong mọi tình huống.

Nếu output nhỏ cần một tệp trao đổi, có thể có bước export riêng với quy mô và format được kiểm soát. Không ép một dataset lớn qua coalesce(1) chỉ để tên file dễ nhìn; nó có thể làm giảm parallelism và tạo task nặng.

### 16.2 `partitionBy` tổ chức lớp lưu

Một biến thể output có thể partition theo order_date, nếu workload downstream và nền tảng phù hợp:

```python
# Biến thể minh họa riêng; không ghi nối tiếp vào candidate_path ở ví dụ trước.
(
    curated.write
    .format("parquet")
    .mode("errorifexists")
    .partitionBy("order_date")
    .save("hdfs://training-namenode/output/orders/date-layout-demo/run-S101")
)
```

Partition lưu trữ theo ngày khác partition tính toán của DataFrame. Một ngày có thể có nhiều file; một task có thể ghi nhiều ngày tùy kế hoạch. S101 nhỏ chỉ có hai ngày hợp lệ; việc chọn ngày làm partition ở đây không là lời khuyên tạo nhiều directory cho mọi bảng nhỏ.

Khi đọc một thư mục con, partition discovery/base path và schema suy ra từ đường dẫn cần được kiểm tra. Nếu chỉ định recursive lookup hoặc những options thay cách discovery, phải hiểu ảnh hưởng tới cột partition. Không dùng một tùy chọn để tìm được file rồi bỏ qua việc order_date đã được khôi phục đúng kiểu hay chưa.

### 16.3 Output CSV có hợp đồng trao đổi riêng

CSV đầu ra không mang đầy đủ schema typed như Parquet. Nếu downstream cần đọc lại Decimal/Date chính xác, cần schema và options kèm theo: header, delimiter, null/empty, quote/escape, encoding, format ngày/số.

Một giá trị có dấu phẩy hoặc newline cần được writer encode đúng và reader giải thích cùng quy ước. Một ô null và một chuỗi rỗng có thể khó phân biệt nếu hợp đồng xuất không giữ sự khác biệt. Không gọi round-trip CSV là lossless chỉ vì hai lần show trông gần giống.

Nếu người dùng cuối mở CSV bằng spreadsheet, còn cần xét cách công cụ đó suy kiểu mã, ngày và công thức theo hợp đồng xuất. Đó là một lớp consumer khác với DataFrame reader, không được mặc định sẽ giữ các mã có số 0 đầu hoặc Decimal như Spark.

## 17. Thay đổi schema cần được quản lý có chủ đích

### 17.1 Thêm cột không đồng nghĩa consumer đã sẵn sàng

Một producer thêm `tax_amount` vào CSV có thể làm header/width thay đổi. Một reader theo vị trí không có kiểm tra phù hợp có thể bỏ token hoặc gán sai. Với JSON, field mới có thể không xuất hiện trong schema projection đã khai báo, nên việc reader tiếp tục chạy không chứng minh không có drift.

Dự án cần chính sách cho field thêm: chấp nhận và bỏ qua, lưu ở raw, nâng schema chuẩn hoặc từ chối batch. Quyết định nên ghi trong version contract, không phụ thuộc ngẫu nhiên parser có ném lỗi hay không.

### 17.2 Đổi tên hoặc đổi kiểu có thể làm dữ liệu cũ khác nghĩa

Đổi `gross_amount` từ đơn vị nhỏ nhất sang đơn vị chính mà vẫn giữ tên/Decimal là một thay đổi ngữ nghĩa dù schema vật lý không đổi. Đổi String sang Decimal còn yêu cầu policy cho ký tự, precision/scale và các giá trị lịch sử không parse được.

Cần migration/backfill khi dữ liệu đã ghi cần theo hợp đồng mới. Bật schema merging/evolution không tự đổi đơn vị, tính lại net hoặc sửa dữ liệu cũ. Những consumer đọc kiểu/field cũ cần được đánh giá qua giai đoạn chuyển đổi.

### 17.3 Không lấy nullability làm constraint duy nhất

Một reader có thể trả field nullable dù hợp đồng sản phẩm bắt buộc không null; một writer/file có thể không giữ invariant như một constraint database. Hãy duy trì rule chất lượng và quyền/cơ chế constraint mà sink thực sự hỗ trợ khi cần.

So schema nên bao quát tên, kiểu, precision/scale và cấu trúc nested ở đúng mức. Các thuộc tính nullable/metadata/thứ tự cần chính sách riêng theo API dùng. Không chỉ so simpleString rồi kết luận đã kiểm tra mọi thuộc tính mà ứng dụng quan tâm.

### 17.4 Gắn schema version với run và input

Một hồ sơ ingestion nên biết schema truyền tải, schema chuẩn, rule version, snapshot, runtime và output candidate tương ứng. Nếu chỉ ghi `status=success`, sau này khó phân biệt một null do parser, do nguồn thiếu hay do policy chuyển kiểu ở một bản mã khác.

Không ghi đè định nghĩa schema cũ mà không giữ lịch sử khi còn cần tái hiện. Schema là một phần của đầu vào ứng dụng, cùng với code, configuration và dữ liệu nguồn.

## 18. Quy trình đọc/ghi có thể chuyển giao

### Bước 1: Chọn nguồn và hợp đồng

Xác định snapshot/tập file, format, encoding, record boundary, schema và hạt. Biết đường đọc được cấp quyền và phạm vi dữ liệu mong đợi. Một path thư mục không tự là một snapshot ổn định.

### Bước 2: Chọn cách đọc typed hoặc raw-string

Với nguồn chặt và mục tiêu fail-fast, có thể đọc typed cùng parser options phù hợp. Với mục tiêu giữ lỗi theo field, dùng schema raw rõ ràng rồi parse có kiểm tra. Nêu những biểu diễn bị chuẩn hóa/mất và nơi giữ bản gốc.

### Bước 3: Chuẩn hóa và phân loại lỗi

Tách lỗi parser, parse kiểu và nghiệp vụ. Gắn mã lỗi, giữ raw/lineage cần thiết và xử lý null theo từng field. Kiểm tra uniqueness/hạt ở cấp dataset, không chỉ rule theo dòng.

### Bước 4: Thực thi gate và đối soát

Chạy các phép đo cần thiết trên cùng nguồn ổn định, kiểm tra accepted/rejected và những điều kiện công bố. Không gọi output đạt nếu kế hoạch validation chưa có action hoặc thiếu bằng chứng bắt buộc.

### Bước 5: Ghi vào vùng có ownership rõ

Chọn path/table, mode và format phù hợp. Dùng run/attempt để phân biệt candidate; kiểm soát writer đồng thời và cách xử lý retry. Append, overwrite, error và ignore không thay một protocol idempotence/publish.

### Bước 6: Đọc lại và kiểm tra

Xác minh schema vật lý, projection chuẩn, khóa/giá trị và các chỉ số mong đợi. Đối chiếu hai chiều nếu mục tiêu giữ nguyên dữ liệu qua round-trip. Biết thứ tự cột cần cho API so/ghi và không yêu cầu order dòng ngoài hợp đồng.

### Bước 7: Công bố và giữ hồ sơ

Công bố theo cơ chế nền tảng đã thiết kế sau khi các điều kiện đạt. Lưu input/schema/rule/runtime/output và bằng chứng của đúng attempt. Quarantine và output thử có quyền/retention riêng; dọn đúng phạm vi mà không xóa bằng chứng cần phục hồi.

## 19. Những lỗi thường gặp

| Cách làm | Hậu quả | Cách sửa ở mức nguyên tắc |
|---|---|---|
| Infer mọi cột mỗi ngày | Kiểu có thể thay theo dữ liệu quan sát | Schema có version và ca kiểm thử biên |
| Đọc mã có số 0 đầu bằng số | Mất biểu diễn có ý nghĩa | Giữ String theo hợp đồng mã |
| Dùng Double cho mọi tiền | Có thể gặp sai khác biểu diễn/làm tròn ngoài hợp đồng | Chọn Decimal/đơn vị và scale rõ |
| FAILFAST nghĩa mọi dữ liệu hợp lệ | Bỏ lọt rule nghiệp vụ và một số width mismatch | Phân tầng parser, parse và quality |
| Cast null rồi fill 0 để giữ dòng | Che dữ liệu sai thành giá trị hợp lệ | Giữ raw, mã lỗi và policy cách ly |
| Drop mọi null | Loại customer null được phép như O1403 | Null policy theo từng field |
| DropDuplicates theo ID không có quy tắc | Chọn bản tùy ý, che xung đột | Kiểm tra hạt và version/ưu tiên được định nghĩa |
| Ignore file hỏng rồi báo snapshot đủ | Dữ liệu thiếu nhưng job không dừng | Đối chiếu manifest/phạm vi nguồn |
| Append lại batch khi client lỗi | Có thể nhân đôi sau một commit chưa được xác minh | Trạng thái commit và idempotence rõ |
| Overwrite root vì chỉ DataFrame có một ngày | Có thể thay phạm vi rộng hơn cần | Xác minh API/sink và kế hoạch tác động |
| Có file marker nên dữ liệu đã đúng | Không kiểm tra khóa, kiểu, giá trị hoặc snapshot | Readback và gate chất lượng |
| Schema merge tự backfill dữ liệu cũ | Cột mới có thể vẫn null hoặc khác nghĩa | Migration và kiểm thử dữ liệu lịch sử |

## 20. Bài tập tự thực hành

Các bài dùng S101 và hợp đồng đã nêu, trừ những tình huống độc lập được chỉ rõ. Không cần chạy Spark, tạo CSV hay ghi storage để trả lời. Các code và path trong bài chưa được thực thi.

### Bài 1: Chọn schema đọc

Vì sao schema truyền tải S101 dùng String cho ngày và số tiền dù schema chuẩn cần Date/Decimal? Đây có phải là không dùng schema tường minh không? Nêu lợi ích và điều mà cách đọc string chưa kiểm tra.

Nếu nguồn đáng tin và mục tiêu là dừng ngay ở lỗi kiểu, có thể chọn hướng đọc nào khác? Có được coi cả hai hướng có cùng hành vi cách ly record không?

### Bài 2: Phân loại tám dòng

Ghi accepted/rejected của từng order_id trong S101, mã lỗi tương ứng và lý do O1403 vẫn hợp lệ. Tính gross, discount, net của tập accepted và hai dòng mart COMPLETED.

Vì sao không lấy một tổng gross typed cho cả raw rồi bỏ qua O1405? Lỗi O1407 khác lỗi O1405 ở lớp nào?

### Bài 3: Header hoán đổi

Producer đổi thứ tự hai cột gross_amount và discount_amount trong header và data CSV, nhưng reader vẫn có schema cũ theo vị trí. Hai cột đều có thể parse thành Decimal.

Vì sao tên/kiểu hợp lệ chưa đủ nếu header bị bỏ qua? Với cấu hình header=true/enforceSchema=false trong ví dụ, mục tiêu kiểm tra là gì? Có tự sắp lại cột nguồn theo tên không?

### Bài 4: Null, lỗi và số 0

Một nhóm muốn thay mọi null sau parse bằng 0 hoặc UNKNOWN, rồi drop mọi dòng còn null. Hãy dùng O1403 và O1405 để giải thích vì sao đó không giữ đúng hợp đồng S101.

Một dòng có hai mã lỗi thì khi explode error_codes sẽ tạo bao nhiêu lượt lỗi? Có thể lấy tổng lượt mã thay trực tiếp số rejected record không?

### Bài 5: Append trùng

Đích trống nhận bốn dòng curated S101 bằng append, rồi nhận lại chính bốn dòng một lần nữa. Không có upsert/chống trùng và mọi dòng được giữ.

Tính số dòng, net toàn fact và net COMPLETED nếu mart được tính từ đích đó. Có cùng input_snapshot_id tự giúp writer bỏ lần thứ hai không? Cần một loại hợp đồng nào để retry không nhân tác động?

### Bài 6: Round-trip Parquet

Một candidate Parquet đọc lại có schema đúng và count 4. Chưa so order_id/giá trị, chưa chạy uniqueness và chưa kiểm tra mart.

Đã đủ kết luận dữ liệu giữ nguyên S101 chưa? Nêu các kiểm tra còn cần. Nếu không yêu cầu thứ tự dòng, có nên báo lỗi chỉ vì thứ tự show sau đọc khác trước ghi không?

### Bài 7: JSON field mới và array

Nguồn JSON có thêm field `promotion`, trong khi schema projection không khai báo field đó. Reader vẫn thành công. Một order khác có items=[] còn order kế có items=null.

Reader thành công có chứng minh nguồn không drift không? Array rỗng và null có cùng nghĩa bắt buộc không? Nếu explode items, hạt đầu ra cần được mô tả lại thế nào?

### Bài 8: API ghi theo vị trí

Một bảng có thứ tự `(gross_amount, discount_amount)`, DataFrame có thứ tự ngược lại nhưng hai field cùng Decimal(18,2). Một lệnh insertInto được dùng mà không select lại cột theo schema đích.

Vì sao type check có thể chưa phát hiện ghi nhầm? Cần kiểm tra/chuẩn bị gì trước API này? Có nên áp kết luận mọi API ghi Spark đều theo vị trí giống nhau không?

### Bài 9: Một path tồn tại sau lỗi

Curated save đã hoàn tất, quarantine save lỗi. Chưa có publish và readback đầy đủ. Job retry thấy curated path tồn tại, chuyển sang ignore để không báo lỗi rồi ghi status success.

Đã có đủ bằng chứng batch hoàn tất chưa? Những trạng thái nào phải được đối chiếu? Vì sao cần phân biệt vùng candidate với đầu ra đã công bố?

## 21. Gợi ý tự đối chiếu

### Đáp án 1

Đó vẫn là schema tường minh: tên/thứ tự/kiểu String được lựa chọn để giữ biểu diễn trước parse. Nó giúp gắn lỗi theo field và phân biệt giá trị raw với typed. Nó chưa xác nhận ngày tồn tại, số biểu diễn được, discount không âm hay khóa duy nhất.

Có thể đọc thẳng schema Date/Decimal cùng parser options và policy fail-fast nếu phù hợp nguồn. Hành vi record lỗi/cột lỗi và khả năng giữ bằng chứng khác với đường raw-string, nên phải kiểm tra và mô tả riêng, không xem hai đoạn code là tương đương về cách ly.

### Đáp án 2

Accepted là O1401–O1404. O1401 chuẩn hóa status và net 100.00; O1402 net 80.00; O1403 customer null được phép và net 55.00; O1404 net 40.00. Gross 300.00, discount 25.00, net 275.00.

Rejected: O1405 INVALID_GROSS_AMOUNT vì abc; O1406 INVALID_ORDER_DATE vì ngày không tồn tại; O1407 NEGATIVE_DISCOUNT; O1408 DISCOUNT_EXCEEDS_GROSS. Mart có 2026-10-01 count 1/net 100.00 và 2026-10-02 count 1/net 55.00, tổng 155.00.

Nếu tổng typed tự bỏ null do abc, một kết quả số vẫn có thể che việc dữ liệu nguồn không parse đủ. Cần report lỗi và phạm vi tổng rõ. O1405 sai biểu diễn/parse số; O1407 parse số thành công nhưng vi phạm rule không âm.

### Đáp án 3

Khi gán theo vị trí mà header không được kiểm tra, hai cột cùng kiểu có thể bị trao nghĩa. Parse thành Decimal không biết giá trị đó đáng lẽ là gross hay discount.

Cấu hình ví dụ nhằm kiểm tra header theo vị trí và case sensitivity đã chọn, giúp phát hiện mismatch thay vì âm thầm cưỡng schema. Nó không tự sắp lại data theo tên header. Cần xử lý thay đổi producer qua hợp đồng/schema version hoặc mapping được xác minh.

### Đáp án 4

O1403 có customer null hợp lệ, nên dropna toàn dòng sẽ làm mất một đơn accepted net 55.00. O1405 có gross không parse; fill null thành 0 có thể biến lỗi giá trị thành một số giả, che nguyên nhân nguồn.

Một dòng có hai mã tạo hai lượt sau explode, nhưng vẫn là một rejected record. Tổng lượt mã chỉ bằng số rejected nếu mỗi dòng có đúng một mã trong dữ liệu đó, như fixture; không là đẳng thức chung.

### Đáp án 5

Đích có 8 dòng, net 550.00; các order_id accepted xuất hiện hai lần. Mart COMPLETED có net 310.00 và count tổng 4 thay vì net 155.00/count 2. Snapshot ID chỉ là một giá trị metadata, không tự làm append có chống trùng.

Cần protocol idempotence/commit theo batch hoặc version, upsert có khóa và quy tắc cập nhật phù hợp, hoặc candidate bất biến với publish được kiểm soát. Cách chọn phụ thuộc sink và hợp đồng dữ liệu; không có một cờ append làm exactly-once chung.

### Đáp án 6

Chưa đủ. Cần uniqueness/null bắt buộc, đúng bốn khóa/giá trị/status/customer null được phép, tổng tương ứng và oracle mart. Có thể dùng diff multiset hai chiều theo cột/kiểu đã xác minh để kiểm tra round-trip, cùng schema/metadata của đúng run.

Nếu không có hợp đồng sort toàn cục, thứ tự show khác không là lỗi dữ liệu. Cần so nội dung theo hạt/multiset, không so vị trí dòng trong một màn hình hiển thị phân tán.

### Đáp án 7

Không. Schema projection có thể bỏ qua field ngoài khai báo, nên thành công chỉ chứng minh phần đường đọc đó đáp ứng điều kiện xử lý, không chứng minh không có field mới. Cần drift policy và cơ chế quan sát schema/raw phù hợp.

Array rỗng và null có thể có nghĩa khác; phải theo hợp đồng. Explode có thể chuyển hạt từ order sang item và ảnh hưởng số dòng/đơn không có item theo API được chọn. Cần quy tắc hạt, khóa và đối chiếu sau biến đổi, không tự gọi mọi tăng/giảm count là duplicate/mất dữ liệu.

### Đáp án 8

Hai cột cùng kiểu nên việc hoán đổi có thể vẫn hợp kiểu nhưng sai nghĩa. Cần đối chiếu schema đích, chọn lại đầy đủ cột đúng thứ tự cho API positional và kiểm tra ca có gross/discount khác nhau rõ ràng.

Không áp kết luận đó cho mọi API. saveAsTable, SQL INSERT, WriterV2 và connector khác có hợp đồng riêng cần được đọc/kiểm thử trong đúng provider/runtime.

### Đáp án 9

Chưa đủ. Cần biết curated có đúng snapshot/attempt và đã commit/đọc lại đạt chưa, quarantine đã có đủ bốn record với lý do chưa, validation/gate nào đạt và publish đã thực hiện hay chưa. Ignore có thể không ghi gì, nên không biến một phần run thành toàn bộ run hoàn tất.

Candidate là đầu ra chờ chấp nhận; output đã công bố cần protocol và bằng chứng consumer tương ứng. Hai path và publish không mặc nhiên có transaction chung. Retry nên tiếp tục/khôi phục theo trạng thái đã xác minh, không chỉ đổi mode để tránh exception.

## 22. Giữ hợp đồng đọc/ghi gắn với dữ liệu thực tế

Một pipeline dễ kiểm tra khi biết chính xác nguồn nào được đọc, schema/options nào diễn giải nó, dòng nào đạt hợp đồng và dữ liệu nào đã được ghi rồi đối chiếu. Những giá trị không parse hoặc vi phạm nghiệp vụ cần có đường xử lý rõ, thay vì biến mất giữa các bước.

Schema tường minh, parse có kiểm tra, save mode đúng mục tiêu và readback tạo thành một chuỗi bằng chứng. Chuỗi đó cần gắn với runtime, snapshot, rule version và đích công bố của đúng lần chạy để downstream dùng dữ liệu với nghĩa đã được xác nhận.