# Quản lý dữ liệu lỗi và bản ghi không phân tích được

## 1. Job chạy xong chưa có nghĩa dữ liệu đã được xử lý đầy đủ

Một file JSON có thể đọc được phần lớn bản ghi, nhưng vài dòng bị cắt, thiếu trường hoặc chứa số không hợp lệ. Nếu pipeline chỉ giữ các dòng parse thành công, báo cáo cuối có thể thiếu dữ liệu mà vẫn có trạng thái success.

Ngược lại, một lần đọc thất bại có thể do mất quyền truy cập hoặc file không còn tồn tại, chứ không phải một bản ghi nghiệp vụ xấu. Retry dữ liệu không sửa được credential; bỏ qua file lỗi cũng không tự tạo bằng chứng rằng input đã đầy đủ.

Một cách quản lý lỗi có thể vận hành cần trả lời:

- Đã nhận bao nhiêu đơn vị input và từ đâu?
- Phần nào không đọc/không parse được, phần nào parse được nhưng sai giá trị?
- Dòng nào được chấp nhận, loại theo phạm vi hoặc nhận trùng?
- Lỗi được lưu và truy nguyên ra sao?
- Khi sửa code/nguồn, replay có làm nhân đôi đầu ra không?
- Điều kiện nào cho phép công bố dữ liệu và ai chịu trách nhiệm xử lý phần còn thiếu?

Bài tập trung vào batch Spark với payload JSON và lưu ý cho CSV/file sources. Ví dụ dùng PySpark **4.0 trở lên** để sử dụng Column.try_cast; đây là yêu cầu API của ví dụ, không phải khuyến nghị phiên bản triển khai. Code chưa được thực thi trên cluster thật trong quá trình viết.

## 2. Phân loại lỗi theo tầng để xử lý đúng

### 2.1. Một mô hình lỗi thực hành

| Tầng | Ví dụ | Hướng xử lý điển hình |
|---|---|---|
| Tiếp cận nguồn/file | Không có quyền, object mất, file nén hỏng | Sửa truy cập/nguồn, xác định input thiếu; có thể dừng run |
| Framing/encoding | Một message bị tách sai, byte không decode được | Giữ bằng chứng nguồn, sửa reader/hợp đồng framing |
| Cú pháp/parser/schema | JSON bị cắt, cấu trúc không đúng schema | Giữ raw, parser status và schema/options |
| Chuyển giá trị | quantity="two", ngày không hợp lệ, số vượt kiểu | Giữ raw/text, reason format/cast/range |
| Nghiệp vụ | Quantity=0, mã bắt buộc thiếu, khóa trùng | Rule và decision theo hợp đồng |
| Phạm vi xử lý | cancelled, kỳ khác | Excluded có lý do, không tự là dữ liệu hỏng |
| Tác động/đầu ra | Ghi sink lỗi, commit chưa xác định | Điều tra trạng thái đích, retry/idempotency |
| Thu thập bằng chứng | Không lưu được quarantine/metric | Báo lỗi vận hành; không âm thầm coi đã xử lý đủ |

Các lớp có thể liên quan nhau, nhưng không thay thế nhau. Một trường quantity NULL sau parse chưa nói được nguồn gửi NULL hay parser không chuyển được chuỗi.

### 2.2. Lỗi bản ghi khác lỗi file và lỗi hạ tầng

Tùy định dạng, một file lỗi có thể khiến không đọc được nhiều bản ghi bên trong. Không có cách luôn biết “có đúng một dòng lỗi” từ một exception cấp file.

Thiếu quyền storage, hết tài nguyên executor hoặc lỗi code không phải một row có thể được chuyển thành quarantine rồi bỏ qua như lỗi giá trị.

Một tiêu chí hữu ích:

```text
Có thể quy lỗi tới một đơn vị input đã nhận, giữ được raw/provenance,
và chính sách đã cho phép tiếp tục?
  → Có thể phân tuyến bản ghi theo hợp đồng.

Không đọc được phạm vi nguồn, lỗi code/schema hoặc trạng thái đích chưa rõ?
  → Cần xử lý sự cố ở tầng tương ứng, không giả làm một row lỗi.
```

Quyết định tiếp tục phải xét tính đầy đủ của sản phẩm. Nếu input chưa biết đủ, một bảng accepted trông sạch vẫn có thể chưa được phép công bố.

### 2.3. Quarantine là luồng công việc, không phải thùng rác

Quarantine cần có:

- Bản ghi/bằng chứng đủ để tái hiện theo quyền truy cập.
- Định danh nguồn và phiên bản.
- Lý do có cấu trúc, parser/rule version.
- Trạng thái xử lý, owner và quyết định tiếp theo.
- Liên kết tới replay/sửa nguồn nếu có.
- Retention và quyền đọc phù hợp.

Không cần lúc nào cũng copy toàn bộ payload nhạy cảm vào mọi hệ thống log. Có thể giữ raw ở vùng bảo vệ và lưu tham chiếu/digest trong index lỗi, với cách truy xuất phục vụ điều tra.

## 3. Chọn chế độ parser theo mục tiêu

### 3.1. PERMISSIVE, FAILFAST và DROPMALFORMED

| Chế độ | Mục tiêu sử dụng | Điều cần lưu ý |
|---|---|---|
| PERMISSIVE | Tiếp nhận để phân loại và giữ bằng chứng malformed theo khả năng parser | Không đồng nghĩa mọi dữ liệu được chấp nhận nghiệp vụ |
| FAILFAST | Dừng khi parser gặp bản ghi không phù hợp | Cần giữ input và log để điều tra; không tự sinh quarantine đầy đủ |
| DROPMALFORMED | Bỏ các bản ghi reader xác định malformed khi API hỗ trợ | Có thể mất khả năng đối soát nếu chưa lưu raw/count/reference |

Các reader và built-in functions không hỗ trợ hoàn toàn giống nhau. Ví dụ JSON built-in functions như from_json không hỗ trợ DROPMALFORMED. Hợp đồng mode/options cần đọc cho đúng API và phiên bản. [Chế độ parser JSON](https://spark.apache.org/docs/latest/sql-data-sources-json.html).

Không truyền DROPMALFORMED cho mọi hàm parse rồi mong nó tạo một nhánh rejected.

### 3.2. Cột corrupt record phải được khai báo có chủ đích

Với schema tường minh và PERMISSIVE, có thể khai báo một trường STRING dành cho bản ghi corrupt và đặt columnNameOfCorruptRecord trùng tên đó.

Nó giúp giữ dấu vết parser, nhưng:

- Không phải mọi lỗi nghiệp vụ được đánh dấu corrupt.
- Một record có thể có một số field được parse và một số field không hợp lệ.
- Struct trả về không NULL không chứng minh tất cả field hợp lệ.
- Dữ liệu raw bên ngoài vẫn hữu ích, nhất là khi parser không trả đủ chi tiết lỗi.
- Tên trường phải được dành riêng, không va chạm với field nghiệp vụ của nguồn.

Không đặt tên _corrupt_record cho một cột tùy ý rồi cho rằng Spark tự có đầy đủ lịch sử lỗi.

### 3.3. Framing và format phải đúng trước khi chọn mode

JSON Lines thường có một object hoàn chỉnh trên mỗi dòng; một tài liệu JSON nhiều dòng cần reader/multiLine thích hợp. Với from_json, mỗi input string là đơn vị đang được parse; option multiLine không có cùng vai trò như reader file. [Đọc JSON và framing](https://spark.apache.org/docs/latest/sql-data-sources-json.html).

CSV còn cần delimiter, quote, escape, header, encoding và multiLine phù hợp. Một newline trong trường quoted có thể bị hiểu sai nếu framing không đúng.

Không dùng line split rồi đếm mỗi dòng vật lý như một bản ghi CSV nghiệp vụ khi hợp đồng cho phép field nhiều dòng. Nếu đơn vị record bị tách sai từ đầu, mode không tự lắp lại thông điệp theo ý định nguồn.

### 3.4. Parser không phải bộ kiểm tra chất lượng hoàn chỉnh

Một JSON {"quantity":"two"} có cú pháp hợp lệ. Nếu schema landing giữ quantity STRING, parser thành công; bước kiểm tra số nguyên mới phát hiện lỗi.

Nếu schema đọc ngay quantity INT, lỗi có thể xuất hiện ở tầng parser/cast và cách biểu diễn phụ thuộc API/runtime. Chọn thiết kế có chủ đích:

- **Landing linh hoạt:** giữ giá trị nguồn trong schema được kiểm soát, parse cấu trúc trước rồi validate field.
- **Schema typed sớm:** kiểm tra kiểu ở reader và giữ bằng chứng giá trị không parse được theo khả năng nguồn.

Không suy landing STRING cho phép phát hiện mọi vi phạm kiểu JSON gốc. Parser có thể có coercion/partial parsing; nếu hợp đồng yêu cầu phân biệt JSON number với JSON string, cần validator giữ và kiểm tra được thông tin kiểu nguồn.

### 3.5. Không lấy count() làm chứng nhận parser đã kiểm tra mọi field

Spark có thể chỉ đọc/parse những cột cần cho action. CSV column pruning có thể làm việc phát hiện malformed khác theo tập field được yêu cầu. Những khác biệt về thiếu/thừa token cũng cần kiểm tra đúng reader/version. [CSV modes và column pruning](https://spark.apache.org/docs/latest/sql-data-sources-csv.html).

Vì vậy:

```text
read(...).count() thành công
≠ đã parse và validate mọi giá trị của mọi cột
```

Một query chỉ chọn corrupt-record column trực tiếp từ raw JSON/CSV reader còn có thể gặp giới hạn theo runtime. Cần thiết kế một tầng parse/materialize đã kiểm chứng khi phù hợp, thay vì coi một filter đơn lẻ là phương thức kiểm kê đầy đủ mọi lỗi.

### 3.6. Bỏ qua file không phải phân tuyến lỗi row

ignoreCorruptFiles/ignoreMissingFiles là tùy chọn file-source theo phạm vi hỗ trợ. Chúng có thể cho phép tiếp tục khi bỏ qua một phần input; không tạo một bản ghi quarantine đầy đủ cho từng row trong file bị bỏ. [Generic file source options](https://spark.apache.org/docs/latest/sql-data-sources-generic-options.html).

Nếu sử dụng:

- Có inventory file/object dự kiến và phần thực đọc.
- Ghi phạm vi bị bỏ, lý do và tính đầy đủ còn lại.
- Quy định sản phẩm nào được phép dùng partial input.
- Theo dõi cảnh báo/khôi phục, không chỉ process exit code.

Không bật ignoreCorruptFiles như một cách chung để che lỗi storage, quyền hoặc dữ liệu.


## 4. Fixture: một batch có lỗi parser, lỗi giá trị và bản ghi lặp

### 4.1. Hợp đồng input

Snapshot ingress-batch-808 có **14 thông điệp đã được tiếp nhận**, mỗi thông điệp có source_record_id riêng do nguồn landing cung cấp.

Trong bài:

- source_system="shop_demo".
- source_seq từ 1 tới 14 là thứ tự ổn định của fixture; source_record_id tương ứng message-001 tới message-014.
- Mỗi payload là một JSON object; các field nghiệp vụ được gửi dưới dạng string.
- _corrupt_record là tên dành riêng cho parser, nguồn không được sử dụng.
- schema_version chỉ hỗ trợ "1"; version khác được giữ để xử lý, không đoán.
- event_id bắt buộc, là khóa nghiệp vụ trong phạm vi source_system.
- quantity là chuỗi số nguyên, parse INT, miền nghiệp vụ 1–10000.
- unit_price là chuỗi dùng dấu chấm, tối đa hai chữ số lẻ, parse DECIMAL(12,2), miền 0.00–1000000.00.
- event_time bắt buộc có dạng yyyy-MM-dd'T'HH:mm:ssZ hoặc offset ±HH:mm, parse thành TIMESTAMP_LTZ.
- status sau trim/lower phải là paid hoặc cancelled; chỉ paid thuộc đầu ra được chấp nhận của fixture.
- Giá trị missing, sai format/parse/range phải có reason.
- Cùng event_id và cùng payload byte-for-byte trong batch: giữ source_seq nhỏ nhất, dòng còn lại là duplicate.
- Cùng event_id nhưng nhiều payload khác nhau: giữ riêng để review theo reason KEY_MULTIPLE_PAYLOADS; không tự chọn bản đến cuối.
- Kiểm tra chất lượng trước dedup và trước việc loại status cancelled.

Nhận diện duplicate bằng exact payload chỉ là chính sách hạn chế cho fixture. Production có thể cần canonical content hash, event version hoặc quy tắc cập nhật rõ hơn.

### 4.2. Toàn bộ dữ liệu

| Seq | Nội dung tóm tắt / vấn đề dự kiến |
|---:|---|
| 1 | E01, quantity 2, price 12.50, thời gian hợp lệ, paid |
| 2 | E02, quantity 3, price 4.00, thời gian hợp lệ, paid |
| 3 | JSON bị cắt trước khi hoàn tất |
| 4 | Payload chỉ có khoảng trắng |
| 5 | E05, quantity="two" |
| 6 | E06, không có unit_price |
| 7 | E07, event_time là ngày 30/02 |
| 8 | E08, quantity="0" |
| 9 | Payload giống hệt seq 1, nhưng là thông điệp nguồn khác |
| 10 | E10, giá trị hợp lệ, status cancelled |
| 11 | E11, schema_version="2" chưa hỗ trợ |
| 12 | E12, price="1.234", vượt scale cho phép |
| 13 | Thiếu event_id |
| 14 | E14, quantity 1, price 0.10, thời gian hợp lệ, paid |

Đoạn code sau cung cấp nguyên payload cho mọi dòng; các số amount chỉ là đơn vị tiền giả lập, không phải tính giá/chi phí thật.

### 4.3. Raw envelope tự chứa

Các đoạn code của luồng chính dùng chung biến và chạy theo thứ tự.

```python
from pyspark.sql import SparkSession, functions as F
from pyspark.sql import types as T
from pyspark.sql.window import Window

spark = (
    SparkSession.builder
    .appName("RejectedRecordsDemo")
    .getOrCreate()
)

spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.timestampType", "TIMESTAMP_LTZ")
spark.conf.set("spark.sql.legacy.timeParserPolicy", "CORRECTED")

payloads = [
    '{"schema_version":"1","event_id":"E01","quantity":"2","unit_price":"12.50","event_time":"2026-12-14T01:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E02","quantity":"3","unit_price":"4.00","event_time":"2026-12-14T02:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E03","quantity":"1"',
    '   ',
    '{"schema_version":"1","event_id":"E05","quantity":"two","unit_price":"5.00","event_time":"2026-12-14T03:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E06","quantity":"1","event_time":"2026-12-14T04:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E07","quantity":"1","unit_price":"6.00","event_time":"2026-02-30T01:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E08","quantity":"0","unit_price":"7.00","event_time":"2026-12-14T05:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E01","quantity":"2","unit_price":"12.50","event_time":"2026-12-14T01:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E10","quantity":"2","unit_price":"3.00","event_time":"2026-12-14T06:00:00Z","status":"cancelled"}',
    '{"schema_version":"2","event_id":"E11","quantity":"1","unit_price":"8.00","event_time":"2026-12-14T07:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E12","quantity":"1","unit_price":"1.234","event_time":"2026-12-14T08:00:00Z","status":"paid"}',
    '{"schema_version":"1","quantity":"1","unit_price":"9.00","event_time":"2026-12-14T09:00:00Z","status":"paid"}',
    '{"schema_version":"1","event_id":"E14","quantity":"1","unit_price":"0.10","event_time":"2026-12-14T10:00:00Z","status":"paid"}',
]

envelope_rows = [
    ("shop_demo", f"message-{i:03d}", i, payload)
    for i, payload in enumerate(payloads, start=1)
]

raw = spark.createDataFrame(
    envelope_rows,
    "source_system string, source_record_id string, "
    "source_seq long, raw_payload string",
).withColumn("input_snapshot", F.lit("ingress-batch-808"))
```

Danh sách nhỏ được tạo để học. Nó không hướng dẫn đọc toàn bộ nguồn lớn vào driver.

Định danh input được cung cấp bên ngoài payload, vì payload hỏng có thể không chứa event_id dùng được. Không dùng event_id đã parse làm khóa duy nhất để theo dõi mọi input.

### 4.4. Schema landing và parser options

```python
landing_schema = T.StructType([
    T.StructField("schema_version", T.StringType(), True),
    T.StructField("event_id", T.StringType(), True),
    T.StructField("quantity", T.StringType(), True),
    T.StructField("unit_price", T.StringType(), True),
    T.StructField("event_time", T.StringType(), True),
    T.StructField("status", T.StringType(), True),
    T.StructField("_corrupt_record", T.StringType(), True),
])

json_options = {
    "mode": "PERMISSIVE",
    "columnNameOfCorruptRecord": "_corrupt_record",
    "allowSingleQuotes": "false",
    "allowComments": "false",
    "allowUnquotedFieldNames": "false",
}

parsed = (
    raw
    .withColumn(
        "payload_hash",
        F.sha2(F.col("raw_payload"), 256),
    )
    .withColumn(
        "payload",
        F.from_json("raw_payload", landing_schema, json_options),
    )
)
```

Schema STRING giữ việc parse cấu trúc tách khỏi kiểm tra số/thời gian. from_json dùng schema/options để trả struct; kết quả hỏng có thể là NULL hoặc mang thông tin corrupt theo cấu hình/loại lỗi, nên kiểm tra cả hai. [API from_json](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.from_json.html).

Các options được chọn không phải một bộ validator chuẩn JSON hoàn chỉnh. Nếu hợp đồng đòi cấm mọi coercion, duplicate field name hoặc kiểm tra unknown field nghiêm ngặt, phải bổ sung kiểm chứng phù hợp.

payload_hash là hash của chuỗi UTF-8 ở tầng ví dụ. Nó không là định danh vị trí nguồn, không chứng minh nguồn xác thực và không phân biệt hai thông điệp có payload giống hệt nhau. Bảo toàn byte gốc/encoding khi cần phải có cơ chế landing tương ứng.

## 5. Parse field và gắn lý do có cấu trúc

### 5.1. Giữ parser state, raw và trường chuẩn hóa

```python
def text_or_null(column_name):
    text = F.trim(F.col(column_name))
    return (
        F.when(F.length(text) == 0, F.lit(None).cast("string"))
        .otherwise(text)
    )

fields = parsed.select(
    "*",
    F.col("payload._corrupt_record").alias("parser_record"),
    text_or_null("payload.schema_version").alias("version_text"),
    text_or_null("payload.event_id").alias("event_id"),
    text_or_null("payload.quantity").alias("quantity_text"),
    text_or_null("payload.unit_price").alias("price_text"),
    text_or_null("payload.event_time").alias("time_text"),
    F.lower(text_or_null("payload.status")).alias("status_norm"),
)

typed = fields.select(
    "*",
    F.col("quantity_text").try_cast("int").alias("quantity"),
    F.col("price_text").try_cast("decimal(12,2)").alias("unit_price"),
    F.try_to_timestamp(
        "time_text",
        F.lit("yyyy-MM-dd'T'HH:mm:ssXXX"),
    ).alias("event_ts"),
)
```

text_or_null dựng biểu thức cột; không phải Python UDF chạy trên từng dòng.

try_cast/try_to_timestamp trả giá trị parse hoặc NULL trong các trường hợp giá trị không hợp lệ được API hỗ trợ. Không đổi mọi NULL thành 0 hoặc current_timestamp: sẽ mất phân biệt input thiếu và input lỗi.

### 5.2. Reason ưu tiên và kiểm tra toàn payload

```python
integer_pattern = r"^[+-]?[0-9]+$"
price_pattern = r"^[+-]?[0-9]+([.][0-9]{1,2})?$"
time_pattern = (
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(Z|[+-][0-9]{2}:[0-9]{2})$"
)

quality_reason = (
    F.when(
        F.col("raw_payload").isNull()
        | (F.length(F.trim(F.col("raw_payload"))) == 0),
        F.lit("PAYLOAD_MISSING"),
    )
    .when(
        F.col("payload").isNull()
        | F.col("parser_record").isNotNull(),
        F.lit("JSON_PARSE"),
    )
    .when(F.col("version_text").isNull(), F.lit("VERSION_MISSING"))
    .when(F.col("version_text") != "1", F.lit("VERSION_UNSUPPORTED"))
    .when(F.col("event_id").isNull(), F.lit("EVENT_ID_MISSING"))
    .when(F.col("quantity_text").isNull(), F.lit("QTY_MISSING"))
    .when(
        ~F.col("quantity_text").rlike(integer_pattern),
        F.lit("QTY_FORMAT"),
    )
    .when(F.col("quantity").isNull(), F.lit("QTY_CAST"))
    .when(
        ~F.col("quantity").between(1, 10000),
        F.lit("QTY_RANGE"),
    )
    .when(F.col("price_text").isNull(), F.lit("PRICE_MISSING"))
    .when(
        ~F.col("price_text").rlike(price_pattern),
        F.lit("PRICE_FORMAT"),
    )
    .when(F.col("unit_price").isNull(), F.lit("PRICE_CAST"))
    .when(
        ~F.col("unit_price").between(
            F.lit("0.00").cast("decimal(12,2)"),
            F.lit("1000000.00").cast("decimal(12,2)"),
        ),
        F.lit("PRICE_RANGE"),
    )
    .when(F.col("time_text").isNull(), F.lit("TIME_MISSING"))
    .when(
        ~F.col("time_text").rlike(time_pattern),
        F.lit("TIME_FORMAT"),
    )
    .when(F.col("event_ts").isNull(), F.lit("TIME_PARSE"))
    .when(F.col("status_norm").isNull(), F.lit("STATUS_MISSING"))
    .when(
        ~F.col("status_norm").isin("paid", "cancelled"),
        F.lit("STATUS_DOMAIN"),
    )
    .otherwise(F.lit("OK"))
)

classified = typed.withColumn("quality_reason", quality_reason)
```

Dòng JSON hỏng phải được phân loại trước khi dùng field parse một phần như dữ liệu đã chấp nhận.

Format và parse tách nhau: "two" sai mẫu số; chuỗi toàn chữ số quá lớn có thể đúng mẫu nhưng không vừa INT. quantity=0 parse được nhưng vi phạm nghiệp vụ.

Primary reason là lỗi ưu tiên đầu tiên. Nó không chứng minh một record chỉ có một vấn đề. Nếu cần mọi lỗi, giữ thêm flags/reason list và phân biệt số dòng lỗi với số issue occurrences.

### 5.3. Quarantine, duplicate và excluded không cùng nghĩa

```python
quality_rejected = classified.filter(
    F.col("quality_reason") != "OK"
)

candidates = classified.filter(F.col("quality_reason") == "OK")
```

Hai nhánh bao phủ input vì quality_reason luôn có một nhãn. Không dùng phủ định predicate có NULL rồi mong tự giữ đủ phần còn lại.

Các candidate chưa phải toàn bộ accepted: còn dedup, phát hiện nhiều payload cho cùng khóa và quy tắc paid/cancelled.

Không dropDuplicates("event_id") ngay trên raw hoặc trước kiểm tra để “làm sạch”: có thể giữ tùy ý một payload lỗi hoặc bỏ mất một phiên bản cần điều tra.


## 6. Dedup có quyết định rõ và đối soát mọi thông điệp

### 6.1. Một khóa có nhiều payload cần review

```python
key_stats = (
    candidates
    .groupBy("source_system", "event_id")
    .agg(F.countDistinct("payload_hash").alias("payload_versions"))
)

keyed = candidates.join(
    key_stats,
    on=["source_system", "event_id"],
    how="left",
)

key_conflicts = keyed.filter(F.col("payload_versions") > 1)

same_payload_candidates = keyed.filter(
    F.col("payload_versions") == 1
)
```

Trong fixture, không có key_conflicts. Nếu một key có nhiều raw hash, toàn group cần xử lý theo chính sách, không tự gọi đó là “bản mới hơn” rồi dùng last-write-wins.

Nhiều raw hash có thể chỉ do thứ tự key JSON hoặc khoảng trắng khác; nó chưa tự chứng minh khác nội dung nghiệp vụ. Reason KEY_MULTIPLE_PAYLOADS là tín hiệu cần phân giải theo hợp đồng. Production có thể dùng event version/canonical hash khi có định nghĩa đáng tin.

key_stats được tổng hợp trước khi join nên có một dòng mỗi source_system/event_id. Không join candidate với mọi bản ghi lịch sử cùng key rồi làm nhân số lượng.

### 6.2. Giữ bản đầu theo thứ tự nguồn ổn định của fixture

```python
dedup_window = (
    Window
    .partitionBy("source_system", "event_id")
    .orderBy("source_seq", "source_record_id")
)

ranked = same_payload_candidates.withColumn(
    "source_rank",
    F.row_number().over(dedup_window),
)

duplicates = ranked.filter(F.col("source_rank") > 1)
unique_candidates = ranked.filter(F.col("source_rank") == 1)

accepted_base = unique_candidates.filter(
    F.col("status_norm") == "paid"
)

excluded = unique_candidates.filter(
    F.col("status_norm") == "cancelled"
)
```

Source ordering trong bài được cung cấp và ổn định. Không dùng partition ID, task order hoặc một ID sinh mới mỗi lần chạy để giả làm thứ tự nguồn.

Seq 9 là thông điệp khác với seq 1 nhưng cùng exact payload E01; nó đi vào duplicate. Giữ quan hệ duplicate_of với bản được chọn khi triển khai để giải thích vì sao không cộng nó lần nữa.

Code này chỉ dedup trong batch đang có. Nó không tự chống duplicate giữa batch sau, giữa hai writer hoặc một lần replay khác; cần cơ chế đích/ledger idempotent.

### 6.3. Tính amount cho các dòng đã đủ điều kiện

```python
accepted = accepted_base.select(
    "source_system",
    "source_record_id",
    "source_seq",
    "input_snapshot",
    "event_id",
    "event_ts",
    "quantity",
    "unit_price",
    "payload_hash",
    (
        F.col("quantity").cast("decimal(10,0)")
        * F.col("unit_price")
    )
    .try_cast("decimal(17,2)")
    .alias("line_amount"),
)
```

Miền input fixture cho amount tối đa 10000000000.00, phù hợp DECIMAL(17,2). Vẫn cần kiểm tra NULL/range của output, nhất là khi rule/kiểu số thay đổi.

Cast thành công không xác minh đúng đơn vị hoặc đúng quy tắc nghiệp vụ. Các API tolerant và timestamp cần đúng phiên bản/cấu hình. [Column.try_cast](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.Column.try_cast.html), [try_to_timestamp](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.try_to_timestamp.html).

### 6.4. Kết quả phân tuyến toàn bộ fixture

| Seq | Nhánh cuối | Primary reason/quyết định |
|---:|---|---|
| 1 | accepted | E01, 2×12.50=25.00 |
| 2 | accepted | E02, 3×4.00=12.00 |
| 3 | quarantine | JSON_PARSE |
| 4 | quarantine | PAYLOAD_MISSING |
| 5 | quarantine | QTY_FORMAT |
| 6 | quarantine | PRICE_MISSING |
| 7 | quarantine | TIME_PARSE |
| 8 | quarantine | QTY_RANGE |
| 9 | duplicate | Payload E01 trùng seq 1 |
| 10 | excluded | Hợp lệ, cancelled |
| 11 | quarantine | VERSION_UNSUPPORTED |
| 12 | quarantine | PRICE_FORMAT |
| 13 | quarantine | EVENT_ID_MISSING |
| 14 | accepted | E14, 1×0.10=0.10 |

```text
Input messages: 14
Quarantine:      9
Duplicate:       1
Excluded:        1
Accepted:        3

14 = 9 + 1 + 1 + 3
Accepted quantity = 2 + 3 + 1 = 6
Accepted amount = 25.00 + 12.00 + 0.10 = 37.10
```

Tổng 37.10 chỉ thuộc output được chọn theo hợp đồng. Không cộng amount từ cancelled hoặc duplicate; không tự ước lượng amount của quarantine để gọi báo cáo đầy đủ.

Tỷ lệ quarantine theo thông điệp nhận là 9/14≈64.29%. Đây là fixture nhiều lỗi để học, không phải ngưỡng chấp nhận hay tỷ lệ bình thường.

### 6.5. Một bảng quyết định gọn để kiểm kê

```python
quality_decisions = quality_rejected.select(
    "source_system", "source_record_id", "source_seq",
    F.lit("quarantine").alias("route"),
    F.col("quality_reason").alias("reason"),
)

conflict_decisions = key_conflicts.select(
    "source_system", "source_record_id", "source_seq",
    F.lit("quarantine").alias("route"),
    F.lit("KEY_MULTIPLE_PAYLOADS").alias("reason"),
)

duplicate_decisions = duplicates.select(
    "source_system", "source_record_id", "source_seq",
    F.lit("duplicate").alias("route"),
    F.lit("EXACT_PAYLOAD_DUPLICATE").alias("reason"),
)

unique_decisions = unique_candidates.select(
    "source_system", "source_record_id", "source_seq",
    F.when(F.col("status_norm") == "paid", F.lit("accepted"))
        .otherwise(F.lit("excluded"))
        .alias("route"),
    F.when(F.col("status_norm") == "paid", F.lit("OK"))
        .otherwise(F.lit("STATUS_CANCELLED"))
        .alias("reason"),
)

decisions = (
    quality_decisions
    .unionByName(conflict_decisions)
    .unionByName(duplicate_decisions)
    .unionByName(unique_decisions)
)

decisions.groupBy("route", "reason").count().show()
```

Quarantine đầy đủ được xây bằng cách nối decision với raw/provenance và các field chẩn đoán theo khóa source_system/source_record_id. Kiểm tra raw key unique trước khi nối để không nhân dòng.

Bảng decisions phục vụ kiểm kê, không chứa mọi bằng chứng. Không dùng nó thay kho raw nếu cần replay chính xác.

### 6.6. Kiểm tra bao phủ và output có mục đích

Các metric cần xác minh:

- Raw source identity unique.
- Mọi raw identity có đúng một decision.
- Không có decision ngoài input snapshot.
- Tổng route bằng tổng thông điệp **đã nhận**.
- accepted event key unique theo chính sách.
- line_amount của accepted không NULL và trong miền hợp lệ.
- Output quantity/amount khớp fixture.

Một global count có thể không yêu cầu mọi biểu thức được đánh giá. Dùng action tham chiếu route/reason và output giá trị cần kiểm tra:

```python
accepted_metrics = (
    accepted
    .agg(
        F.count("*").alias("accepted_rows"),
        F.sum("quantity").alias("total_quantity"),
        F.sum("line_amount").alias("total_amount"),
        F.count(
            F.when(F.col("line_amount").isNull(), F.lit(1))
        ).alias("missing_amount_rows"),
    )
    .collect()[0]
)
```

Kỳ vọng 3, 6, 37.10 và 0. collect chỉ lấy một dòng aggregate nhỏ, không lấy toàn bộ payload production về driver.

14 thông điệp đã nhận không chứng minh nguồn dự kiến chỉ có 14. Đối soát với manifest/offset range/file inventory dự kiến là lớp completeness riêng.

## 7. Thiết kế quarantine có thể xử lý và replay

### 7.1. Schema lỗi do tổ chức thiết kế

Một bảng reject/decision có thể có:

| Nhóm | Trường minh họa | Mục đích |
|---|---|---|
| Định danh input | source_system, source_record_id, source_version, snapshot | Truy đúng đơn vị nguồn |
| Nội dung | raw_payload hoặc raw_reference, encoding, raw_digest | Tái hiện/bảo toàn bằng chứng |
| Ngữ cảnh parse | schema_version, parser_version, parser_options_ref | Biết cách đọc đã dùng |
| Lý do | error_layer, primary_reason, issue_codes | Phân loại và thống kê |
| Run | run_id, attempt_id, code_revision, observed_at | Nối lịch sử thực thi |
| Lifecycle | open/reviewed/replay_pending/resolved/... | Theo dõi xử lý |
| Replay | replay_id, replay_of, correction_reference | Giữ liên kết sửa/chạy lại |
| Bảo vệ dữ liệu | sensitivity, access_scope, retention_class | Kiểm soát truy cập/lưu giữ |

Tên và trạng thái là thiết kế nội bộ, không phải schema bắt buộc có sẵn của Spark.

Không lưu mọi stack trace trên từng dòng nếu cùng một lỗi hạ tầng làm hỏng cả run. Giữ lỗi run riêng, rồi liên kết phạm vi ảnh hưởng.

### 7.2. Định danh nguồn phải bền vững

Ví dụ theo nguồn:

- Message log: topic/stream, partition, offset hoặc source message ID theo hợp đồng.
- Object/file: URI cùng object version/digest và vị trí record do nguồn/landing cung cấp.
- API: request/page cursor, source entity/version và payload capture identity.

Một đường dẫn file có thể bị ghi đè. Một hash payload không phân biệt hai message giống nhau nhưng đều hợp lệ. Một monotonic ID mới được Spark tạo trong lần chạy không tự là source identity bền qua replay.

Với CSV nhiều dòng hoặc payload nhiều phần, vị trí record phải theo framing thật. Không tự bịa line number bằng row_number sau đọc phân tán rồi gọi đó là vị trí byte gốc.

### 7.3. Không sửa raw để “giải quyết” quarantine

Có hai loại khắc phục khác nhau:

**Sửa logic/parser:** Raw vẫn như cũ, dùng parser/rule version mới, tạo kết quả đánh giá mới liên kết tới bản cũ.

**Sửa dữ liệu nguồn:** Nguồn hoặc quy trình sửa có thẩm quyền cung cấp một payload/correction mới, giữ liên kết tới message gốc và lý do.

Trong cả hai, không ghi đè raw gốc rồi nói đó là dữ liệu ban đầu. Khi thay đổi có thể ảnh hưởng output cũ, cần đối soát và chính sách cập nhật/rollback phù hợp.

### 7.4. Replay phải có ledger và tính idempotent

Một replay flow:

```text
Chọn tập reject bằng identity + reason + parser/rule version
          ↓
Tạo replay batch có ID và phạm vi bất biến
          ↓
Đọc raw hoặc correction đã được kiểm chứng
          ↓
Parse + validate bằng version mới, giữ kết quả/decision mới
          ↓
Ghi accepted qua hợp đồng idempotent của sink
          ↓
Đối soát số input/decision/output
          ↓
Đánh dấu resolution gắn với bằng chứng commit
```

Không replay toàn raw rồi append vào bảng cuối nếu không có cơ chế ngăn nhân đôi các event đã accepted.

Một khóa merge/upsert chỉ là một phần giải pháp. Cần định nghĩa khi cùng event key có cùng content thì no-op, content khác thì là update hợp lệ hay conflict, và hai writer đồng thời được xử lý ra sao.

Spark/task retry không tự bảo đảm mọi side effect ở sink hoặc bảng quarantine là đúng một lần.

### 7.5. Ví dụ sửa một payload bị cắt

Sau điều tra, nguồn cung cấp correction cho message-003:

```json
{
  "schema_version": "1",
  "event_id": "E03",
  "quantity": "1",
  "unit_price": "8.00",
  "event_time": "2026-12-14T03:30:00Z",
  "status": "paid"
}
```

Correction có identity/version mới và replay_of=message-003; đây không phải sửa byte gốc tại message-003. Trong log nguồn bất biến như Kafka, không giả định có thể sửa payload ở offset cũ.

Nếu correction được xác minh, accepted thêm E03 với amount=8.00:

```text
Accepted business events sau correction = 4
Tổng amount sau correction = 37.10 + 8.00 = 45.10
```

Chạy lại cùng replay lần nữa phải không cộng thêm 8.00 nếu sink/ledger idempotent đúng. Lịch sử lần ingest ban đầu vẫn là 14 message với 9 quarantine; không sửa metric lịch sử thành 8 rồi làm mất dấu sự cố.

Có thể báo thêm current unresolved rejects=8 nếu chỉ message-003 đã resolved theo định nghĩa. Đó là metric trạng thái hiện tại khác với historical rejection count.

### 7.6. Khi nào được đánh dấu resolved?

Không đánh dấu resolved chỉ vì parser mới cho ra một DataFrame.

Cần biết:

- Correction/parser/rule được phép sử dụng.
- Bản ghi qua các kiểm tra đúng phiên bản.
- Output đã commit hoặc đã được xử lý theo quyết định chấp thuận.
- Không tạo duplicate/conflict ngoài chính sách.
- Đối soát và trace link hoàn tất.
- Phần downstream cần cập nhật đã được xử lý theo quy trình.

Nếu replay tiếp tục fail, giữ một evaluation/attempt mới và reason mới; không xóa lỗi trước.


## 8. Vận hành luồng lỗi như một phần của sản phẩm dữ liệu

### 8.1. Có ngưỡng không có nghĩa mọi lỗi nhỏ đều được bỏ qua

Chính sách có thể xét đồng thời:

- Mức nghiêm trọng của rule.
- Số lượng tuyệt đối và tỷ lệ theo đúng mẫu số.
- Source/entity/partition bị ảnh hưởng.
- Tính đầy đủ cần cho consumer.
- Khả năng lưu raw/quarantine và replay.
- Deadline/SLO của sản phẩm.
- Xu hướng và thay đổi so baseline tương thích.

Một batch rất lớn có tỷ lệ reject thấp nhưng vẫn làm mất một khách hàng/partition quan trọng. Một batch nhỏ có một lỗi cũng có thể cần dừng nếu thiếu trường khóa bắt buộc cho sản phẩm.

Fixture 9/14 là cố ý có nhiều lỗi để luyện phân loại. Nó không đưa ra một ngưỡng production để chấp nhận 64.29% bị quarantine.

### 8.2. Tách process success, data acceptance và publication

Có thể có trạng thái:

```text
Spark processing: hoàn tất theo cơ chế thực thi
Decision coverage: đủ 14 thông điệp đã nhận
Quarantine: 9, đang chờ xử lý
Source completeness: đã/chưa đối soát inventory dự kiến
Product publication: theo tiêu chí của từng sản phẩm
```

Một pipeline tiếp nhận có thể thành công vì đã lưu đầy đủ raw và decision, nhưng báo cáo kinh doanh vẫn bị chặn do input thiếu hoặc reject nghiêm trọng.

Nếu quarantine write thất bại, “accepted đã ghi xong” chưa đủ để gọi toàn bộ run vận hành hoàn tất. Phải biết phần đầu ra nào commit và làm gì khi retry.

Không gộp trạng thái uploader/validator vào exit code Spark rồi mất nguyên nhân. Giữ outcome từng bước và một kết luận run có chính sách rõ.

### 8.3. Ghi nhiều nhánh không tự là một giao dịch chung

accepted, quarantine, duplicate và metrics có thể được ghi tới các đích khác nhau. Hai thao tác write liên tiếp không tự được Spark biến thành một transaction xuyên mọi sink.

Một mẫu thiết kế:

1. Lưu raw input bền vững và run manifest.
2. Tạo decision/evaluation có version và source identity.
3. Ghi output/luồng lỗi theo đích staging hoặc commit protocol phù hợp.
4. Ghi ledger/trạng thái từng đích đã commit.
5. Kiểm tra count/identity/coverage.
6. Công bố con trỏ/phiên bản output theo cơ chế nền tảng hỗ trợ.
7. Khi lỗi giữa chừng, retry dựa trên ledger/idempotency, không append mù.

Table format/connector có thể hỗ trợ transaction ở phạm vi riêng. Không suy một tính năng atomic của một table đồng nghĩa mọi table/sink trong pipeline commit cùng lúc.

Bài không thực hiện thao tác ghi ngoài; đây là hướng thiết kế cần cụ thể hóa theo nền tảng thật.

### 8.4. Lỗi lưu trữ không phải dữ liệu nghiệp vụ xấu

Nếu sink/quarantine hết quota, mất quyền hoặc commit không rõ, cần xử lý sự cố vận hành.

Không dùng một try/except bao cả run rồi trả “0 rejected” để job tiếp tục. Không giả định exception ở driver bắt được ngay mọi lỗi xảy ra muộn trong executor; action mới có thể làm công việc thực thi và lỗi xuất hiện.

Retry cần phân biệt:

- Lỗi tạm thời có thể thử lại theo chính sách.
- Lỗi code/schema cần sửa trước.
- Dữ liệu giá trị sai cần nguồn/correction hoặc quyết định nghiệp vụ.
- Sink có thể đã ghi một phần, cần kiểm tra trước khi thực thi lại.

Tăng số lần retry không sửa JSON bị cắt nếu raw vẫn không đổi.

### 8.5. Metric cần có scope và coverage

Một dashboard nên hiển thị:

| Chỉ số | Grain/ý nghĩa |
|---|---|
| Input expected/received/read | Source snapshot hoặc offset/file range, với bằng chứng kỳ vọng |
| Parser failures | Đơn vị input parser không xử lý đúng theo hợp đồng |
| Value/business rejects | Dòng có reason sau parse |
| Unique accepted events | Event key/output version được chấp nhận |
| Duplicate deliveries | Thông điệp nhận lặp theo chính sách đã định nghĩa |
| Excluded scope/status | Dòng hợp lệ nhưng không thuộc sản phẩm |
| Open/unresolved rejects | Trạng thái hiện tại, khác lịch sử lần nhận đầu |
| Replay attempted/resolved/failed | Lần đánh giá/sửa và kết quả commit |
| Reject age và collector lag | Tuổi backlog và độ trễ hệ thống quan sát |
| Quarantine write health | Luồng lỗi có lưu được bằng chứng hay không |

Không lấy số issue flags làm số rejected rows khi một row có nhiều lỗi. Không gọi received count là expected count nếu chưa có nguồn xác nhận.

Không có bản ghi reject có thể do không có lỗi, nhưng cũng có thể do parser/collector không chạy hoặc quarantine write thất bại. Cần heartbeat/coverage.

### 8.6. Cảnh báo nên dẫn tới hành động

Một cảnh báo có thể chứa:

```text
Run/source/snapshot và parser/rule version
Triệu chứng: reason nào tăng, số dòng/tỷ lệ và mẫu số
Phạm vi ảnh hưởng: file/partition/entity khi biết
Trạng thái raw/quarantine/output commit và publication
Owner + runbook
Liên kết tới mẫu đã che hoặc raw reference có quyền truy cập
Tình trạng input completeness và metric coverage
```

Nhóm nhiều lỗi cùng nguồn/reason thành incident khi phù hợp; đừng gửi một thông báo cho từng row trong một batch lớn.

Không đưa nguyên payload nhạy cảm vào tên metric, label cardinality cao hoặc thông báo công khai.

### 8.7. Retention và dữ liệu nhạy cảm

Raw/quarantine có thể chứa PII, token hoặc dữ liệu bị lỗi ở chỗ nhạy cảm. Thiết kế quyền/retention theo nội dung và nhu cầu replay:

- Hạn chế quyền đọc raw; cấp phạm vi cần thiết cho người xử lý.
- Dùng raw reference thay copy payload vào mọi bảng/log nếu hợp lý.
- Có bản che để review, giữ digest/lineage riêng cho bản dẫn xuất.
- Pin dữ liệu của incident/replay đang cần trước khi dọn tự động.
- Theo dõi khả năng truy xuất archive trong thời gian đáp ứng.
- Xóa theo chính sách đã xác nhận, không giữ vô thời hạn chỉ vì “để debug”.

Nếu raw đã bị xóa, phải nói rõ giới hạn replay. Một hash còn lại không tạo lại được payload.

## 9. Các bẫy parser và schema cần kiểm chứng

### 9.1. PERMISSIVE không đồng nghĩa strict JSON validation

Spark parser có options cho single quotes, comments, unquoted field names và các đặc điểm khác. Mặc định có thể không giống kỳ vọng “chỉ JSON nghiêm ngặt”.

Cần ghi parser options/version cùng schema; không để một lần nâng runtime lặng lẽ thay tập dữ liệu được nhận.

Unknown field, duplicate JSON key, object/array shape hoặc primitive coercion cần chính sách riêng nếu hợp đồng coi đó là lỗi. Một StructType chỉ liệt kê các field cần dùng không tự bảo đảm mọi field ngoài schema đã bị phát hiện.

Trong fixture, schema_version="2" bị chặn ngay cả khi những field đang biết vẫn parse được. Đó là quyết định tương thích có kiểm soát.

### 9.2. Reader CSV khác from_csv và reader JSON khác from_json

Không sao chép toàn bộ file options vào built-in function rồi mong mọi tùy chọn được áp dụng. multiLine/encoding/lineSep và các giới hạn có phạm vi theo API.

Với CSV, kiểm tra cả header theo vị trí/tên, delimiter/quote/escape và nullValue/emptyValue. Thiếu/thừa token hoặc field quoted nhiều dòng phải có fixture kiểm chứng trên phiên bản đang dùng.

Số corrupt record có thể đổi khi reader chỉ cần một tập cột. Cần action/projection tạo nhu cầu kiểm tra các field thuộc hợp đồng; bare count không thay thế điều đó.

Không coi một ảnh chụp 0 corrupt của một phép đọc chọn ít cột là bằng chứng mọi cột nguồn hợp lệ.

### 9.3. Không phụ thuộc một thư mục lỗi “tự có”

Một số dịch vụ cung cấp đường dẫn bad records/rescued data hoặc cơ chế quarantine riêng. Chỉ sử dụng khi tài liệu của runtime đó xác nhận behavior và khả năng lưu/đọc lại.

Không giả định một option badRecordsPath hoặc một cột có tên đặc biệt là tính năng chuẩn và đầy đủ ở mọi Spark open-source reader.

Ngay khi nền tảng cung cấp tính năng này, vẫn cần source identity, parser/rule version, completeness, quyền, retention và replay semantics. Không đánh đồng “đã có file lỗi” với “đã có workflow xử lý”.

### 9.4. Định danh và nội dung có hai loại trùng

Phân biệt:

```text
Source delivery duplicate:
  cùng delivery/message được đọc lại do retry/polling

Business duplicate:
  hai delivery có thể mang cùng event/entity/version

Same content:
  payload byte-for-byte hoặc canonical content giống nhau

Conflict/update:
  cùng business key nhưng content/version khác
```

Một digest payload có ích nhưng không giải quyết cả bốn. Hai event hợp lệ khác ID có thể cùng nội dung; hai JSON có field order khác có thể cùng nghĩa; một event được cập nhật hợp lệ có thể cần version thay vì quarantine vĩnh viễn.

Bắt đầu từ hợp đồng event/entity, không từ hàm dropDuplicates dễ gọi nhất.

### 9.5. Cải thiện parser phải giữ tính đúng

Khi sửa parser/schema:

1. Chọn tập raw đại diện gồm malformed, missing, type mismatch, unknown version và các trường hợp hợp lệ.
2. So decision trước/sau với lý do.
3. Xác minh không tăng accepted chỉ vì bỏ kiểm tra hoặc default lỗi thành giá trị.
4. Kiểm tra output key/type/range và đối soát nghiệp vụ.
5. Replay phạm vi đã chọn với sink idempotent.
6. Theo dõi run tiếp theo và giữ phiên bản/bằng chứng.

Bài không thực hiện vòng QA học thuật hay chạy parser thật. Các bước này là hướng dẫn kiểm chứng khi người học triển khai trong môi trường của họ.

## 10. Bài tập thực hành

Dùng duy nhất fixture trong bài, trừ khi đề ghi tình huống độc lập. Không cần tạo cluster hoặc ghi dữ liệu vào hệ thống ngoài.

### Bài 1 — Phân loại lỗi

Phân loại các tình huống và nêu hướng xử lý:

1. Một JSON thiếu dấu đóng.
2. quantity là "two" nhưng JSON đúng cú pháp.
3. Không có quyền đọc object.
4. File nguồn dự kiến bị thiếu.
5. quantity=0 parse được.
6. status=cancelled đúng schema.
7. Quarantine write hết quota.
8. Parser cũ chưa hỗ trợ schema_version mới.

Tình huống nào không nên bị biến thành một row “dữ liệu xấu” rồi bỏ qua?

### Bài 2 — Chọn chế độ và giữ raw

So sánh PERMISSIVE, FAILFAST và DROPMALFORMED cho mục tiêu cần giữ bằng chứng và replay.

Một người dùng from_json với DROPMALFORMED và chỉ kiểm tra payload IS NOT NULL. Nêu hai vấn đề trong thiết kế.

Vì sao cần source_record_id ngoài payload và cột corrupt STRING đúng schema/options? Cột corrupt có thay kiểm tra business rules được không?

### Bài 3 — Tính luồng fixture

Gán nhánh cuối/reason cho 14 seq và tính:

- Quarantine, duplicate, excluded, accepted.
- Tổng quantity và amount accepted.
- Tỷ lệ quarantine trên message đã nhận.
- Số candidate quality OK trước dedup/status filter.

Vì sao seq 9 không được cộng thêm 25.00? Vì sao seq 10 không phải malformed?

### Bài 4 — Định danh, hash và xung đột

Một tình huống độc lập có hai message cùng event_id nhưng JSON chỉ khác thứ tự field/khoảng trắng. Raw hash khác nhau.

Theo chính sách bảo thủ của fixture, điều gì xảy ra? Có đủ căn cứ nói nội dung nghiệp vụ xung đột không? Nếu cần tự phân giải, cần thêm hợp đồng gì?

Một trường hợp khác có hai event_id khác nhau nhưng timestamp và amount giống nhau. Có được dedup bằng timestamp+amount không?

### Bài 5 — Completeness của nguồn

Inventory dự kiến 20 object, reader chỉ đọc được 18 vì hai object không truy cập được. Trong 18 object, pipeline đối soát đủ accepted+quarantine+excluded+duplicate bằng số message đã nhận.

Có thể kết luận toàn run đủ dữ liệu không? Có tính được tỷ lệ row thiếu chỉ từ 18/20 không?

Nếu bật ignoreCorruptFiles để run tiếp tục, cần lưu/hiển thị gì và điều kiện publication cần được quyết định ra sao?

### Bài 6 — Replay một correction

Nguồn cung cấp correction message-003 như mục 7.5 và các điều kiện chấp nhận đều đạt. Tính số accepted business event và amount sau correction.

Replay cùng correction thêm hai lần. Kết quả mong muốn nếu ledger/sink idempotent đúng là gì? Lịch sử input 14 message và 9 quarantine ban đầu có nên sửa lại không?

Nêu điều kiện cần trước khi đánh dấu message-003 resolved.

### Bài 7 — Ghi nhiều nhánh và lỗi giữa chừng

Accepted write commit thành công, quarantine write thất bại, job bị retry. Một người định append cả hai nhánh từ đầu và đánh dấu success khi accepted count đúng.

Chỉ ra rủi ro. Mô tả các record trạng thái/khóa cần giữ và cách retry theo trạng thái commit.

Vì sao một Spark application success hoặc một bảng accepted sạch chưa đủ để chấp thuận publication của mọi sản phẩm?

### Bài 8 — Thiết kế luồng xử lý lỗi

Thiết kế ngắn một pipeline nhận JSON/CSV từ nguồn không hoàn toàn sạch, gồm:

- Framing/schema/options và raw/provenance.
- Phân loại parser/value/business/scope.
- Dedup/conflict policy.
- Decision coverage và output checks.
- Quarantine lifecycle, owner, retention và replay.
- Metric/cảnh báo có thể hành động.
- Publication theo completeness.

Nêu ít nhất ba điều cần kiểm chứng trên runtime thật trước khi tin các số “malformed count=0”.

## 11. Hướng dẫn tự đối chiếu

### Bài 1

1. Parser/cú pháp: giữ raw và reason, phân tuyến hoặc fail theo policy.
2. Giá trị: giữ text, QTY_FORMAT; parser JSON thành công không làm số hợp lệ.
3. Truy cập/hạ tầng: sửa quyền và kiểm kê input, không giả làm một row xấu.
4. Source/file completeness: xác định phạm vi thiếu và quyết định run, không có đủ row để tự quarantine mọi bản ghi bên trong.
5. Nghiệp vụ: QTY_RANGE.
6. Phạm vi hợp lệ: excluded theo sản phẩm, không tự là lỗi parse.
7. Hạ tầng/đích lưu: giữ outcome commit từng bước, khôi phục luồng lỗi; không báo 0 reject.
8. Tương thích schema/parser: giữ raw và trạng thái unsupported, xử lý version trước khi promote.

Các trường hợp 3, 4 và 7 cần xử lý ở tầng hệ thống/phạm vi nguồn; không che bằng filter bỏ dữ liệu. Lỗi code/schema cũng cần phân biệt với lỗi giá trị.

### Bài 2

PERMISSIVE phù hợp để tiếp nhận và phân loại khi giữ được bằng chứng; FAILFAST phù hợp khi policy yêu cầu dừng nhưng không tự sinh reject dataset đầy đủ; DROPMALFORMED có thể bỏ input mà cần đối soát/bằng chứng trước và phải được API hỗ trợ.

from_json không hỗ trợ DROPMALFORMED như reader mode đó. Chỉ kiểm tra struct không NULL còn có thể bỏ sót corrupt/partial fields và mọi lỗi nghiệp vụ.

Source identity ngoài payload vẫn tồn tại khi payload hỏng hoặc thiếu event_id. Trường corrupt STRING và option trùng tên giữ tín hiệu parser theo hợp đồng. Nó không tự bắt quantity=0, unknown version hoặc missing field bắt buộc ở business layer.

### Bài 3

```text
Accepted:   seq 1,2,14
Duplicate:  seq 9
Excluded:   seq 10
Quarantine: seq 3,4,5,6,7,8,11,12,13

14 = 3 + 1 + 1 + 9
Quantity accepted = 6
Amount accepted = 37.10
Quarantine rate = 9/14 ≈ 64.29%
Quality OK candidates = 5: seq 1,2,9,10,14
```

Reason quarantine:

```text
3 JSON_PARSE
4 PAYLOAD_MISSING
5 QTY_FORMAT
6 PRICE_MISSING
7 TIME_PARSE
8 QTY_RANGE
11 VERSION_UNSUPPORTED
12 PRICE_FORMAT
13 EVENT_ID_MISSING
```

Seq 9 lặp exact payload E01 và không là một event mới theo fixture. Seq 10 parse/validate được, chỉ status cancelled không thuộc đầu ra paid.

### Bài 4

Chính sách fixture đưa group nhiều raw payload vào KEY_MULTIPLE_PAYLOADS để review. Raw hash khác chưa đủ chứng minh khác nghĩa; field order/whitespace có thể không đổi nội dung.

Muốn tự phân giải cần canonicalization được định nghĩa, event version/update semantics, các field thuộc identity/content và quy tắc chọn/merge/conflict. Không dùng last-write-wins chỉ vì message tới muộn.

Hai event_id khác nhau có timestamp/amount giống nhau không tự là duplicate. Cần khóa nghiệp vụ và hợp đồng nguồn, không xóa event bằng một tổ hợp tiện đoán.

### Bài 5

Đối soát 18 object chỉ chứng minh coverage của phần đã nhận/đọc theo định nghĩa, không đủ cho 20 object dự kiến.

18/20 là tỷ lệ object đọc được, không phải tỷ lệ row. Hai object thiếu có thể chứa số row rất khác các object còn lại; chưa có dữ kiện để tính row thiếu.

Nếu tiếp tục bằng option bỏ file, giữ inventory/version, danh sách/phạm vi bị bỏ và lý do, input completeness=partial, trạng thái metric/luồng lỗi và owner/runbook. Publication phải theo yêu cầu của sản phẩm; không coi process success là đủ khi nguồn chưa đầy đủ.

### Bài 6

```text
Sau correction E03:
Accepted business events = 4
Amount = 37.10 + 8.00 = 45.10
```

Replay thêm hai lần vẫn phải giữ 4 event và 45.10 nếu cùng correction không tạo output mới theo hợp đồng idempotency.

Giữ lịch sử lần nhận đầu 14 message/9 quarantine. Có thể báo unresolved hiện tại còn 8 nếu chỉ message-003 đã resolved; đó là metric khác.

Chỉ resolved khi correction/parser/rule hợp lệ, record qua validation, output commit/decision được xác nhận, không duplicate/conflict, có đối soát và trace link. Parse được thành DataFrame chưa đủ.

### Bài 7

Append lại có thể nhân accepted đã commit và vẫn không giữ được quarantine đầy đủ. Count đúng ở một lần quan sát không chứng minh mọi key/content/commit đúng.

Cần run/attempt/evaluation IDs, raw snapshot, source identity, parser/rule version, accepted business key/content version, ledger trạng thái từng sink và commit reference. Retry phần thiếu hoặc thực hiện idempotent upsert theo hợp đồng, đồng thời phát hiện content conflict và writer đồng thời.

Không hứa transaction xuyên các sink chỉ vì cùng application. Accepted sạch không chứng minh input expected đã đủ, quarantine đã lưu, mọi lỗi được xử lý hoặc tiêu chí sản phẩm đáp ứng.

### Bài 8

Một thiết kế phù hợp bắt đầu bằng framing/schema/options đã kiểm chứng và raw landing có identity/version. Parser state được giữ riêng với kiểm tra giá trị/business; status ngoài scope không trộn vào malformed.

Dedup phải theo delivery/business key và content/version policy rõ. Decision ledger bao phủ mỗi source identity, output được kiểm tra khóa/type/range/đối soát và nguồn được đối chiếu inventory dự kiến.

Quarantine có owner, lifecycle và retention/quyền; replay dùng ID/phạm vi bất biến, giữ raw/correction/version và sink idempotent. Metric tách input expected/received, rejects, duplicates, excluded, accepted, unresolved, replay và collection health.

Trước khi tin malformed=0, ít nhất kiểm chứng:

- Reader/built-in hỗ trợ mode/options đang dùng.
- Framing, quote/escape/multiLine/encoding phù hợp.
- Schema và corrupt-record column/config đúng.
- Action/projection đã yêu cầu các field cần kiểm tra, không chỉ bare count.
- Runtime behavior với malformed/type mismatch/unknown field.
- Collector/quarantine có đủ coverage và không bỏ file/input im lặng.

Publication gắn với completeness/quality của sản phẩm, không chỉ một con số corrupt count hoặc application success.

## 12. Phạm vi của ví dụ

Payload, identity, rule và các phép tính trong bài là fixture học tập tự chứa. Code chưa được thực thi trên cluster thật trong quá trình viết.

Khi triển khai, xác minh phiên bản Spark, API parser, định dạng nguồn và cơ chế commit của sink. Giữ raw/provenance và quyết định có version để lỗi có thể được giải thích, xử lý lại và đối soát mà không làm mất lịch sử.
