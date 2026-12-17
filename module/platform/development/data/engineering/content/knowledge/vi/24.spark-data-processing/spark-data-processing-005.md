# Phân tích null, timestamp và múi giờ trong Spark SQL

## 1. Sai một ngày có thể bắt đầu từ một giá trị thiếu

Một sự kiện xảy ra lúc 17:00 UTC có thể đã thuộc ngày tiếp theo tại múi giờ báo cáo. Nếu lấy ngày UTC làm ngày nghiệp vụ, báo cáo sẽ đặt sự kiện vào sai kỳ dù timestamp parse thành công.

Một vấn đề khác xuất hiện khi parse trả NULL: đó có thể là input thiếu, chuỗi sai định dạng hoặc ngày không hợp lệ. Nếu tiếp tục filter rồi thay NULL bằng thời gian hiện tại, pipeline có thể giấu lỗi nguồn và tạo ra một ngày nghiệp vụ sai.

Bài học kết hợp hai chủ đề:

- NULL có ngữ nghĩa riêng trong so sánh, lọc, join và tổng hợp.
- Timestamp cần hợp đồng về kiểu, offset, timezone, đơn vị và phạm vi thời gian.

Trong Data Engineering, những quyết định này ảnh hưởng tới ingest, biến đổi Spark SQL, partition của bảng lakehouse, đối soát và publication. Cần giữ raw và provenance để giải thích ngày nào đã được tính từ thời điểm nào.

Bài dùng fixture sự kiện thanh toán tự chứa, không phải dữ liệu giao dịch thực. Code dùng PySpark/Spark SQL với **Spark 3.5 trở lên**, do ví dụ sử dụng try_to_timestamp. Runtime/dịch vụ cụ thể vẫn phải được kiểm tra.

## 2. NULL là unknown, không phải số 0 hoặc chuỗi rỗng

### 2.1. Bốn biểu diễn khác nhau

```text
NULL       → không có giá trị theo kiểu dữ liệu
""         → chuỗi rỗng
"   "      → chuỗi chứa khoảng trắng
"NULL"     → một chuỗi có nội dung, trừ khi hợp đồng nguồn quy định khác
```

Một timestamp hợp lệ lúc epoch bắt đầu cũng không phải NULL. Số epoch 0 có nghĩa riêng; không dùng nó như nhãn missing nếu nguồn chưa quy định.

Chuẩn hóa chuỗi trắng thành NULL là một quy tắc ingest, không phải đặc tính tự động cho mọi cột string.

### 2.2. So sánh và logic ba giá trị

| Biểu thức | Kết quả |
|---|---|
| NULL = NULL | NULL |
| 5 = NULL | NULL |
| NULL IS NULL | TRUE |
| TRUE AND NULL | NULL |
| FALSE AND NULL | FALSE |
| TRUE OR NULL | TRUE |
| FALSE OR NULL | NULL |
| NOT NULL | NULL |

WHERE/HAVING/JOIN condition chỉ coi điều kiện TRUE là match/được giữ; unknown không tự trở thành FALSE theo nghĩa có thể phủ định để giữ lại. Spark có toán tử <=> để so sánh null-safe khi hợp đồng cần xem hai NULL là bằng nhau. [NULL semantics trong Spark SQL](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html).

Ví dụ:

```sql
SELECT *
FROM events
WHERE status <> 'cancelled';
```

Điều kiện này không giữ status NULL. Nếu chính sách cho phép giữ cả thiếu status, phải viết rõ OR status IS NULL; nếu status bắt buộc, phân tuyến lỗi riêng thay vì vô tình cho qua.

### 2.3. NULL sau parse không tự giải thích nguyên nhân

Một trường event_ts NULL có thể do:

- Nguồn thật sự không gửi thời gian.
- Nguồn gửi chuỗi trắng.
- Chuỗi không đúng hợp đồng format/offset.
- Format đúng hình dạng nhưng ngày/giờ không hợp lệ.
- Parser/configuration không đúng nguồn.
- Dữ liệu đã bị biến đổi sai trước bước parse.

Chỉ COUNT(event_ts) cho biết bao nhiêu giá trị không NULL; nó chưa giải thích số còn lại.

Giữ event_time_raw, giá trị chuẩn hóa, parse status và phiên bản parser/chính sách. Không biến mọi trường hợp thành “không phát sinh sự kiện”.

### 2.4. Điều kiện phủ định không bao phủ unknown

Với tập status gồm paid, cancelled và NULL:

```text
status = 'paid'       giữ paid
status <> 'paid'      giữ cancelled
NOT(status='paid')    giữ cancelled
```

Hai tập paid và “khác paid” ở trên không bao phủ dòng NULL.

Để phân loại bao phủ mọi dòng, dùng CASE có nhánh missing rõ:

```sql
CASE
  WHEN status IS NULL THEN 'missing'
  WHEN status = 'paid' THEN 'paid'
  ELSE 'other'
END
```

Mỗi nhánh cần nghĩa nghiệp vụ; tên nhãn không tự quyết định missing được chấp nhận hay phải quarantine.

## 3. Ba câu hỏi trước khi dùng một timestamp

### 3.1. Đây là thời điểm hay giờ trên đồng hồ địa phương?

So sánh:

```text
2026-12-14T08:30:00+07:00  → có offset, xác định một thời điểm
2026-12-14T01:30:00Z       → cùng thời điểm trên
2026-12-14 08:30:00        → giờ địa phương chưa có ngữ cảnh timezone
2026-12-14                → ngày theo lịch, chưa phải thời điểm
```

Đừng đọc chuỗi không có offset như UTC chỉ vì pipeline thích lưu UTC. Muốn làm vậy phải có hợp đồng nguồn xác nhận giờ đó là UTC.

Tương tự, một giờ địa phương tại nhiều địa điểm có thể chỉ các thời điểm khác nhau. Cần source_timezone hoặc thông tin tương đương trước khi chuẩn hóa thành instant.

### 3.2. Date, TIMESTAMP_LTZ và TIMESTAMP_NTZ

| Kiểu | Ý nghĩa chính | Ví dụ sử dụng có chủ đích |
|---|---|---|
| DATE | Ngày theo lịch, không có giờ/timezone | Ngày kế toán được nguồn xác định |
| TIMESTAMP_LTZ / TimestampType | Một thời điểm; biểu diễn/diễn giải chịu ảnh hưởng session timezone ở các thao tác phù hợp | Thời điểm event xảy ra |
| TIMESTAMP_NTZ | Các thành phần ngày giờ không gắn timezone | Giờ địa phương theo hợp đồng chưa phải instant |

TIMESTAMP trong Spark có thể là alias theo cấu hình spark.sql.timestampType. Không suy chỉ từ tên “timestamp” rằng mọi session có cùng kiểu/ngữ nghĩa. [Các kiểu ngày giờ trong Spark](https://spark.apache.org/docs/latest/sql-ref-datatypes.html).

TIMESTAMP_LTZ không giữ nguyên tên zone hoặc offset nguồn cho từng dòng. Nếu cần audit lại nguồn, lưu chúng riêng cùng raw.

NTZ không phải “UTC nhưng không hiển thị Z”. Nếu một cột NTZ mô tả 08:30 tại chi nhánh, phải biết zone và quy tắc chuyển trước khi so thời điểm toàn cầu.

### 3.3. Session timezone khác source timezone và business timezone

| Khái niệm | Vai trò |
|---|---|
| Source timezone/offset | Giải thích biểu diễn do nguồn gửi |
| Session timezone | Ngữ cảnh của một số phép parse, hiển thị, cast và lấy ngày |
| Business/reporting timezone | Xác định kỳ/ngày nghiệp vụ cần báo cáo |
| Storage/partition convention | Quy định bảng lưu/phân vùng theo ngày UTC, local hoặc một khóa khác |

Bốn giá trị có thể khác nhau. Không lấy timezone của máy notebook làm bằng chứng về source.

Đặt session rõ:

```sql
SET TIME ZONE 'UTC';
SET spark.sql.timestampType=TIMESTAMP_LTZ;
```

Hoặc qua SparkSession configuration theo API tương ứng. Dùng region ID như Asia/Ho_Chi_Minh hoặc UTC/offset rõ, tránh các viết tắt timezone mơ hồ. [SET TIME ZONE](https://spark.apache.org/docs/latest/sql-ref-syntax-aux-conf-mgmt-set-timezone.html).

Thiết kế ví dụ trong bài giữ session UTC trong toàn bộ luồng chính để các phép kiểm tra nhất quán. Không đổi session giữa các cell rồi mong mọi biểu thức lazy đã dựng có cùng ngữ cảnh.

### 3.4. Offset không phải một bộ quy tắc múi giờ

+07:00 mô tả độ lệch với UTC tại biểu diễn đó. Region ID có thể chứa các quy tắc lịch sử hoặc chuyển đổi theo thời gian.

Không lấy offset của hôm nay áp dụng cho toàn bộ lịch sử hoặc tương lai của một vùng. Runtime/JDK có timezone database; khi tái hiện kết quả cũ, phiên bản các quy tắc cũng có thể quan trọng.

Một event có offset đầy đủ giúp xác định instant, nhưng không tự cho biết zone nghiệp vụ cần dùng để phân ngày.

## 4. Parse có hợp đồng và giữ bằng chứng

### 4.1. Hình dạng chuỗi không đủ

Hợp đồng fixture nhận:

```text
yyyy-MM-dd'T'HH:mm:ssZ
hoặc
yyyy-MM-dd'T'HH:mm:ss±HH:mm
```

Trong mô tả trên, Z là ký hiệu UTC thực; không phải mọi ký tự Z trong pattern đều cùng nghĩa.

Một pattern Spark phù hợp với các ví dụ có offset là:

```python
timestamp_format = "yyyy-MM-dd'T'HH:mm:ssXXX"
```

XXX biểu diễn offset dạng có dấu hai chấm hoặc Z theo quy tắc pattern. MM là tháng, mm là phút; HH là giờ 24 giờ. [Datetime patterns](https://spark.apache.org/docs/latest/sql-ref-datetime-pattern.html).

Regex có thể kiểm tra hình dạng, nhưng vẫn cần parser xác minh ngày/giờ và offset hợp lệ. 2026-02-30 có hình dạng ngày rõ mà không tồn tại theo lịch.

### 4.2. Parse tolerant không đồng nghĩa tự chấp nhận

try_to_timestamp trả NULL cho input không hợp lệ theo hàm, kể cả khi ANSI bật; kiểu trả về phụ thuộc spark.sql.timestampType. [API try_to_timestamp](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.try_to_timestamp.html).

Vì vậy cần đặt timestampType rõ và giữ reason:

```text
Input NULL/trắng           → missing
Có chuỗi nhưng sai format  → format error
Format phù hợp, parse NULL → parse/value error
Parse được                → tiếp tục kiểm tra status, scope và nghiệp vụ
```

Sai tên cột, kiểu API không hỗ trợ hoặc cấu hình runtime lỗi không phải một dòng dữ liệu xấu để âm thầm thay NULL. Đó là lỗi code/schema/hạ tầng cần được phát hiện riêng.

### 4.3. Chuỗi đã có offset không cần “gắn UTC” lần nữa

Nếu parser đã đọc 2026-12-14T08:30:00+07:00 thành instant 01:30 UTC, không tiếp tục gọi to_utc_timestamp với Asia/Ho_Chi_Minh như thể 01:30 vẫn là giờ địa phương nguồn.

Các hàm from_utc_timestamp/to_utc_timestamp thực hiện phép dịch giá trị theo ngữ nghĩa hàm, không đơn thuần đính một nhãn timezone. Truyền trực tiếp chuỗi có offset còn có thể làm bước cast và bước hiển thị chồng ngữ cảnh gây nhầm. [from_utc_timestamp](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.from_utc_timestamp.html), [to_utc_timestamp](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.to_utc_timestamp.html).

Giữ event_ts canonical để so sánh instant. Các giá trị đã dịch để lấy ngày/hiển thị phải có tên và hợp đồng riêng, không ghi đè instant gốc.


## 5. Fixture: sự kiện quanh ranh giới ngày nghiệp vụ

### 5.1. Dữ kiện và chính sách

Snapshot bất biến payment-events-505 có 12 sự kiện, mỗi event_id duy nhất. Đây là dữ liệu học tập, không phải bảng thanh toán sản xuất.

Hợp đồng:

- event_time_raw là chuỗi thời điểm, bắt buộc có Z hoặc offset ±HH:mm.
- Chấp nhận đúng hình dạng giây như phần 4; fixture không có phần giây lẻ.
- Chuỗi trắng được trim thành missing; giữ raw để đối chiếu.
- status được trim/lower. Thiếu status là lỗi.
- Báo cáo chỉ lấy status=paid.
- Ngày nghiệp vụ là **14/12/2026** tại **Asia/Ho_Chi_Minh**.
- Event time là trục chọn kỳ, không dùng ingestion time.
- amount_minor là số nguyên theo đơn vị nhỏ giả lập; NULL nghĩa là chưa biết, không phải 0.
- Sự kiện thiếu amount vẫn có thể được đếm trong báo cáo số event, nhưng tổng amount phải được gắn incomplete. Bài không cho phép công bố tổng đó như số tiền đầy đủ.
- Lỗi thời gian/status đi vào quarantine; ngoài ngày và khác paid là các nhánh excluded riêng.
- Reason ưu tiên: missing time → format time → parse time → missing status.

### 5.2. Toàn bộ input

| event_id | event_time_raw | status_raw | amount_minor |
|---:|---|---|---:|
| 1 | 2026-12-13T16:59:59Z | paid | 100 |
| 2 | 2026-12-13T17:00:00Z | paid | 200 |
| 3 | 2026-12-14T08:30:00+07:00 | paid | 300 |
| 4 | 2026-12-14T16:59:59Z | cancelled | 400 |
| 5 | 2026-12-14T17:00:00Z | paid | 500 |
| 6 | NULL | paid | 600 |
| 7 | Chuỗi ba khoảng trắng | paid | 700 |
| 8 | 2026-02-30T01:00:00Z | paid | 800 |
| 9 | 2026-12-14 08:30:00 | paid | 900 |
| 10 | 2026-12-14T10:00:00Z | NULL | 1000 |
| 11 | 2026-12-14T12:00:00Z | paid | NULL |
| 12 | 2026-12-13T18:00:00+01:00 | paid | 1200 |

Dòng 9 không được tự đoán là UTC hoặc giờ Việt Nam; nó vi phạm hợp đồng offset của nguồn.

Dòng 2 và 12 biểu diễn cùng một instant bằng hai offset khác nhau, nhưng là hai event_id khác nhau trong fixture. Không dedup event chỉ vì timestamp bằng nhau.

### 5.3. Khởi tạo session có ngữ cảnh rõ

Các đoạn code luồng chính dùng chung biến và chạy theo thứ tự. Giữ cấu hình dưới đây đến khi hoàn tất; không áp dụng thay đổi session từ ví dụ độc lập vào giữa luồng.

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("NullTimestampTimezoneDemo")
    .getOrCreate()
)

spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.timestampType", "TIMESTAMP_LTZ")
spark.conf.set("spark.sql.legacy.timeParserPolicy", "CORRECTED")

rows = [
    (1, "2026-12-13T16:59:59Z", "paid", 100),
    (2, "2026-12-13T17:00:00Z", "paid", 200),
    (3, "2026-12-14T08:30:00+07:00", "paid", 300),
    (4, "2026-12-14T16:59:59Z", "cancelled", 400),
    (5, "2026-12-14T17:00:00Z", "paid", 500),
    (6, None, "paid", 600),
    (7, "   ", "paid", 700),
    (8, "2026-02-30T01:00:00Z", "paid", 800),
    (9, "2026-12-14 08:30:00", "paid", 900),
    (10, "2026-12-14T10:00:00Z", None, 1000),
    (11, "2026-12-14T12:00:00Z", "paid", None),
    (12, "2026-12-13T18:00:00+01:00", "paid", 1200),
]

raw = spark.createDataFrame(
    rows,
    "event_id long, event_time_raw string, "
    "status_raw string, amount_minor long",
)
```

Ví dụ đặt timeParserPolicy=CORRECTED để hành vi parser không bị chọn ngầm theo chế độ tương thích cũ. Đối chiếu chính sách parser khi chuyển runtime. [Lưu ý parser giữa các phiên bản Spark](https://spark.apache.org/docs/3.5.7/sql-error-conditions-inconsistent-behavior-cross-version-error-class.html).

Chỉ 12 dòng nên tạo danh sách Python thuận tiện để học. Nguồn lớn cần reader/connector thích hợp, không collect toàn bộ input vào driver.

### 5.4. Chuẩn hóa, parse và gắn reason

```python
def trimmed_or_null(column_name):
    text = F.trim(F.col(column_name))
    return (
        F.when(
            F.length(text) == 0,
            F.lit(None).cast("string"),
        )
        .otherwise(text)
    )

timestamp_format = "yyyy-MM-dd'T'HH:mm:ssXXX"

offset_shape = (
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(Z|[+-][0-9]{2}:[0-9]{2})$"
)

normalized = raw.select(
    "*",
    trimmed_or_null("event_time_raw").alias("event_time_text"),
    F.lower(trimmed_or_null("status_raw")).alias("status_norm"),
)

parsed = normalized.withColumn(
    "event_ts",
    F.try_to_timestamp(
        F.col("event_time_text"),
        F.lit(timestamp_format),
    ),
)

classified = parsed.withColumn(
    "quality_reason",
    F.when(
        F.col("event_time_text").isNull(),
        F.lit("TIME_MISSING"),
    )
    .when(
        ~F.col("event_time_text").rlike(offset_shape),
        F.lit("TIME_FORMAT"),
    )
    .when(F.col("event_ts").isNull(), F.lit("TIME_PARSE"))
    .when(F.col("status_norm").isNull(), F.lit("STATUS_MISSING"))
    .otherwise(F.lit("OK")),
)
```

trimmed_or_null dựng Column expressions, không phải một Python UDF đọc từng dòng.

Regex chỉ kiểm tra hình dạng theo hợp đồng. Parser mới quyết định giá trị như 30/02 hoặc offset/giờ có hợp lệ. try_to_timestamp không tự biến lỗi thành dữ liệu được chấp nhận; quality_reason giữ bằng chứng.

### 5.5. Suy ngày nghiệp vụ có điều kiện session rõ

Với session UTC của luồng chính:

```python
with_dates = classified.withColumn(
    "business_date",
    F.to_date(
        F.from_utc_timestamp(
            F.col("event_ts"),
            "Asia/Ho_Chi_Minh",
        )
    ),
)
```

Biểu thức dịch ở đây chỉ phục vụ lấy nhãn ngày địa phương trong session UTC. event_ts vẫn là canonical instant và không bị ghi đè.

Không lấy giá trị đã dịch từ from_utc_timestamp làm instant mới để tính duration, so với ingestion timestamp hoặc chuẩn hóa UTC lần nữa. Không sao chép công thức này vào một session đã đổi sang zone khác mà bỏ kiểm chứng.

Một thiết kế khác có thể dùng session nghiệp vụ và lấy DATE từ instant theo session đó, hoặc dùng API chuyển zone rõ hỗ trợ kiểu cần thiết. Chọn một hợp đồng nhất quán thay vì trộn nhiều cách dịch.

### 5.6. Ranh giới UTC của ngày báo cáo

Ngày 14/12/2026 tại Asia/Ho_Chi_Minh được định nghĩa trong fixture:

```text
Bắt đầu local: 2026-12-14 00:00:00+07:00
Kết thúc local: 2026-12-15 00:00:00+07:00

Khoảng instant tương ứng:
[2026-12-13T17:00:00Z, 2026-12-14T17:00:00Z)
```

Tạo hai bound từ chuỗi đã có offset:

```python
start_ts = F.try_to_timestamp(
    F.lit("2026-12-14T00:00:00+07:00"),
    F.lit(timestamp_format),
)
end_ts = F.try_to_timestamp(
    F.lit("2026-12-15T00:00:00+07:00"),
    F.lit(timestamp_format),
)

routed = with_dates.withColumn(
    "route",
    F.when(
        F.col("quality_reason") != "OK",
        F.lit("quarantine"),
    )
    .when(
        (F.col("event_ts") < start_ts)
        | (F.col("event_ts") >= end_ts),
        F.lit("excluded_date"),
    )
    .when(
        F.col("status_norm") != "paid",
        F.lit("excluded_status"),
    )
    .otherwise(F.lit("accepted")),
)
```

Các bound là tham số hằng của bài, hợp lệ và phải được kiểm chứng trong triển khai. Đừng để bound parse NULL rồi nhánh otherwise làm dữ liệu lọt vào ngày.

Những dòng đi tới điều kiện phạm vi đã qua kiểm tra event_ts/status. Vì vậy route không vô tình dựa vào phủ định một thời gian unknown.

Khoảng nửa mở giữ sự kiện đúng lúc bắt đầu và loại đúng lúc kết thúc. Hai ngày liền kề không cùng giữ mốc nửa đêm chung.

### 5.7. Kết quả từng dòng

| event_id | Instant UTC khi hợp lệ | Business date | Route / reason |
|---:|---|---|---|
| 1 | 13/12 16:59:59 | 2026-12-13 | excluded_date |
| 2 | 13/12 17:00:00 | 2026-12-14 | accepted |
| 3 | 14/12 01:30:00 | 2026-12-14 | accepted |
| 4 | 14/12 16:59:59 | 2026-12-14 | excluded_status |
| 5 | 14/12 17:00:00 | 2026-12-15 | excluded_date |
| 6 | NULL | NULL | quarantine / TIME_MISSING |
| 7 | NULL | NULL | quarantine / TIME_MISSING |
| 8 | NULL | NULL | quarantine / TIME_PARSE |
| 9 | Không thuộc hợp đồng | Không dùng | quarantine / TIME_FORMAT |
| 10 | 14/12 10:00:00 | 2026-12-14 | quarantine / STATUS_MISSING |
| 11 | 14/12 12:00:00 | 2026-12-14 | accepted, amount chưa biết |
| 12 | 13/12 17:00:00 | 2026-12-14 | accepted |

Không sử dụng ngày/giá trị parse của dòng format error làm dữ liệu chính thức, dù một parser khác có thể chấp nhận nó theo ngữ cảnh khác.

Đối soát:

```text
12 input = 5 quarantine + 2 excluded_date
         + 1 excluded_status + 4 accepted
```

Bốn nhóm bao phủ toàn snapshot và không giao nhau theo chính sách fixture.

## 6. Phân tích NULL bằng Spark SQL trên kết quả đã chuẩn hóa

### 6.1. Đăng ký view để truy vấn

```python
routed.createOrReplaceTempView("payment_events_505")
```

Đây là view tạm cho luồng ví dụ, không tự ghi bảng bền vững. SQL dưới đây được thực hiện trong cùng session UTC và trên cùng input.

### 6.2. Đếm sự kiện khác đếm số tiền có mặt

```sql
SELECT
    COUNT(*) AS accepted_events,
    COUNT(amount_minor) AS events_with_amount,
    SUM(CASE WHEN amount_minor IS NULL THEN 1 ELSE 0 END)
        AS missing_amount_events,
    SUM(amount_minor) AS known_amount_sum,
    CASE
      WHEN COUNT(*) = 0 THEN 'empty'
      WHEN COUNT(amount_minor) < COUNT(*) THEN 'incomplete'
      ELSE 'complete'
    END AS amount_coverage
FROM payment_events_505
WHERE route = 'accepted';
```

Fixture cho:

```text
accepted_events = 4
events_with_amount = 3
missing_amount_events = 1
known_amount_sum = 1700
amount_coverage = incomplete
```

1700 là tổng phần amount đã biết của event 2, 3 và 12. Nó không phải số tiền đầy đủ của cả bốn sự kiện. COUNT(*) vẫn đếm event 11 vì event tồn tại dù amount chưa biết.

### 6.3. COALESCE thay đổi ý nghĩa metric

SUM(COALESCE(amount_minor,0)) cũng cho 1700 trên fixture, nhưng việc kết quả số giống nhau không chứng minh NULL là 0.

Phải giữ coverage hoặc missing count; tên metric “total” mà không có trạng thái sẽ dễ làm người dùng hiểu sai.

Với một tập có dòng nhưng mọi amount đều NULL, SUM(amount_minor) là NULL theo ngữ nghĩa aggregate; với tập không có dòng, COUNT(*) là 0. Trình bày “không có sự kiện” khác “có sự kiện nhưng chưa biết số tiền”.

Khi cần hiển thị 0 cho một đồ thị, giữ giá trị gốc/coverage trong lớp dữ liệu và định nghĩa rõ lớp hiển thị, tránh làm mất khả năng đối soát.

### 6.4. Group ngày UTC khác group ngày nghiệp vụ

Trong session UTC:

```sql
SELECT
    CAST(event_ts AS DATE) AS utc_date,
    COUNT(*) AS paid_events
FROM payment_events_505
WHERE quality_reason = 'OK'
  AND status_norm = 'paid'
GROUP BY CAST(event_ts AS DATE)
ORDER BY utc_date;
```

Với những dòng OK/paid của fixture, UTC date có:

```text
2026-12-13: event 1,2,12 → 3
2026-12-14: event 3,5,11 → 3
```

Trong khi group business_date:

```text
2026-12-13: event 1 → 1
2026-12-14: event 2,3,11,12 → 4
2026-12-15: event 5 → 1
```

Tổng số sự kiện vẫn là 6; chỉ so tổng toàn bộ sẽ không phát hiện việc đặt sai ngày. Cần đối soát theo grain/ngày cần công bố.


## 7. NULL trong tập hợp, join và thứ tự

### 7.1. NOT IN có NULL trong danh sách loại trừ

Ví dụ độc lập:

```sql
SELECT event_id
FROM payment_events_505
WHERE status_norm NOT IN ('cancelled', NULL);
```

paid không bằng cancelled nhưng cũng không chứng minh “khác NULL”; kết quả điều kiện không là TRUE. cancelled bị loại, status NULL cũng không được giữ. Trên fixture, truy vấn này không trả các event paid như người viết có thể mong muốn.

Một danh sách loại trừ lấy từ bảng có NULL tạo cùng loại rủi ro. Không sửa bằng cách tự thay NULL thành một mã tùy ý nếu mã đó có thể va chạm với giá trị thật.

### 7.2. NOT EXISTS hoặc anti join vẫn cần chính sách missing

Nếu yêu cầu là giữ status không thuộc bảng blocked và status bắt buộc có mặt:

```sql
WITH blocked AS (
    SELECT 'cancelled' AS status
    UNION ALL
    SELECT CAST(NULL AS STRING) AS status
)
SELECT e.event_id
FROM payment_events_505 AS e
WHERE e.status_norm IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked AS b
      WHERE b.status = e.status_norm
  );
```

Điều kiện IS NOT NULL là chính sách missing, không phải một chi tiết thừa. Nếu bỏ nó, dòng status NULL không match phép = trong subquery và có thể được giữ bởi NOT EXISTS.

LEFT ANTI JOIN cũng có hợp đồng match riêng theo join condition. Chọn = hay <=> thay đổi cách NULL match; không dùng anti join như một cách loại bỏ nhu cầu hiểu NULL. [Các dạng join của Spark SQL](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-join.html).

Truy vấn minh họa này không thay thế route accepted: nó chưa lọc thời gian và chưa xử lý mọi reason của fixture.

### 7.3. Null-safe join có thể nhân nhiều dòng thiếu khóa

Xét hai bảng độc lập:

```text
L: (l1,'A'), (l2,NULL), (l3,NULL)
R: (r1,'A'), (r2,NULL), (r3,NULL)
```

Inner join theo L.key=R.key cho 1 cặp A. Join theo L.key<=>R.key cho:

```text
1 cặp A + 2×2 cặp NULL = 5 cặp
```

<=> giải quyết cách so sánh, không chứng minh hai đối tượng thiếu key là cùng một thực thể nghiệp vụ.

Nếu key là định danh bắt buộc, nên có kiểm tra missing/uniqueness và chính sách trước join. Không dùng coalesce(key,'unknown') để ép join mà quên khả năng many-to-many.

### 7.4. GROUP BY NULL không giống so sánh NULL=NULL

Khi group dữ liệu có cột key NULL, các dòng NULL có thể được gom vào một nhóm theo ngữ nghĩa grouping. Không dùng kết quả grouping để suy phép = cũng match NULL.

Nhãn missing có thể dùng để trình bày, nhưng giữ khả năng phân biệt “thiếu” với một giá trị thật mang tên unknown nếu nguồn có thể gửi chuỗi đó.

Với thời gian parse thất bại, gom mọi NULL business_date vào một nhóm “unknown day” có thể hữu ích để theo dõi lỗi. Không phân bổ nhóm đó vào một ngày báo cáo tùy ý.

### 7.5. Sắp xếp và window phải xét thiếu thời gian và tie

Nếu cần xếp các event theo thời điểm:

```sql
SELECT
    event_id,
    event_ts,
    ROW_NUMBER() OVER (
        ORDER BY event_ts ASC NULLS LAST, event_id ASC
    ) AS sequence_no
FROM payment_events_505;
```

Ví dụ chỉ tạo thứ tự xác định cho fixture có event_id duy nhất. Nó không khẳng định event_id luôn là thứ tự nghiệp vụ của sự kiện xảy ra cùng lúc.

Dòng 2 và 12 có cùng event_ts. Nếu dùng timestamp làm khóa duy nhất để dedup hoặc chọn “bản mới nhất”, một sự kiện hợp lệ có thể bị mất.

Trong luồng có thời gian thiếu, hãy quyết định quarantine hoặc nhóm xử lý riêng; NULLS LAST chỉ quyết định thứ tự, không sửa chất lượng.

## 8. Không có offset: khi nào dùng giờ địa phương?

### 8.1. Một nguồn có hợp đồng local time là trường hợp khác

Dòng 9 bị quarantine vì **nguồn fixture bắt buộc offset**. Một nguồn khác có thể quy định:

```text
local_clock = "2026-12-14 08:30:00"
source_zone = "Asia/Ho_Chi_Minh"
precision = giây
meaning = thời điểm giao dịch xảy ra
```

Khi đó có thể chuyển từ local clock cùng zone sang instant theo quy tắc đã xác nhận. Không cần bắt nguồn đó giả vờ có Z.

Cần tách quy trình này khỏi parser dành cho chuỗi đã chứa offset; nếu dùng cùng hàm cho mọi nguồn mà không nhận diện hợp đồng, rất dễ dịch hai lần.

### 8.2. Giữ NTZ để biểu diễn local clock khi phù hợp

Một local datetime chưa gắn zone có thể được lưu bằng TIMESTAMP_NTZ cùng source_zone riêng. Việc chuyển sang instant là một bước làm giàu ngữ nghĩa, không chỉ cast cho đẹp schema.

Ví dụ convert_timezone ở runtime hỗ trợ làm việc với biểu diễn timestamp không timezone và source/target zone. Giá trị trả về theo hợp đồng NTZ không tự trở thành canonical instant chỉ vì target zone ghi UTC. [API convert_timezone](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.convert_timezone.html).

Nếu pipeline cần instant, phải xác định bước chuyển kiểu/diễn giải cuối trong ngữ cảnh đúng. Không trộn NTZ và LTZ rồi dựa vào implicit cast mà không kiểm tra session.

Bài không dùng đoạn chuyển NTZ này trong fixture chính để giữ một hợp đồng parse có offset rõ ràng.

### 8.3. Chưa biết zone thì chưa biết instant

Một local clock không có zone có thể đủ cho một lịch “mở cửa lúc 09:00 ở chi nhánh”, nhưng chưa đủ để sắp xếp thời điểm toàn cầu.

Nếu không có thông tin nguồn để xác định zone:

- Giữ raw và trạng thái thiếu ngữ cảnh.
- Không gán zone của driver hoặc nơi người phân tích sống.
- Không lấy ingestion time thay event time mà không đổi nghĩa.
- Báo rõ giới hạn ở metric/report cần instant.

Sự cố hợp đồng nguồn không nên được giấu bằng một cast thành công trong session hiện tại.

## 9. DST: một ngày địa phương không luôn có 24 giờ

### 9.1. Gap và overlap

Với vùng đổi giờ mùa hè, ánh xạ local datetime→instant có thể:

- Có một offset hợp lệ ở thời gian bình thường.
- Không có offset hợp lệ ở khoảng đồng hồ nhảy qua, gọi là gap.
- Có hai offset hợp lệ khi một khoảng giờ lặp lại, gọi là overlap.

Ánh xạ instant→zone không có cùng sự mơ hồ: instant cụ thể xác định offset theo rules của zone. [Mô hình ZoneRules của Java](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/zone/ZoneRules.html).

Vì thế một parser local time có thể cần chính sách ngoài việc “parse được thành timestamp”.

### 9.2. Ví dụ năm 2026 tại America/New_York

Theo lịch DST 2026 được NIST công bố, bước chuyển ở Mỹ áp dụng DST diễn ra ngày 08/03 và 01/11. [Lịch và quy tắc DST 2026](https://www.nist.gov/pml/time-and-frequency-division/popular-links/daylight-saving-time-dst).

Trong zone America/New_York của ví dụ:

```text
2026-03-08 02:30 local:
  nằm trong khoảng đồng hồ nhảy từ 02:00 lên 03:00
  → local clock không tồn tại theo rules đó

2026-11-01 01:30 local:
  xuất hiện hai lần với hai offset khác nhau
  → cần offset hoặc chính sách phân giải
```

Đây là ví dụ lịch cụ thể, không phải quy tắc cho mọi quốc gia hoặc mọi năm. Luôn dùng region rules phù hợp thay vì viết tay “mùa hè cộng một giờ” cho mọi dữ liệu.

### 9.3. Hai event cùng giờ local nhưng khác instant

```text
2026-11-01T01:30:00-04:00 = 2026-11-01T05:30:00Z
2026-11-01T01:30:00-05:00 = 2026-11-01T06:30:00Z
```

Hai instant cách nhau 3600 giây. Nếu bỏ offset và chỉ giữ "2026-11-01 01:30:00", thông tin để phân biệt có thể đã mất.

Không dedup hai event này bằng chuỗi giờ local hoặc dùng local clock để tính latency 0. Giữ instant cho so sánh thời gian; dùng local clock cho nhãn hiển thị theo zone.

### 9.4. Ranh giới ngày cần được tạo theo lịch địa phương

Các bound UTC trong ví dụ DST:

| Ngày local tại New York | Start UTC | End UTC, không bao gồm | Độ dài |
|---|---|---|---:|
| 2026-03-08 | 08/03 05:00Z | 09/03 04:00Z | 23 giờ |
| 2026-11-01 | 01/11 04:00Z | 02/11 05:00Z | 25 giờ |

Không luôn lấy start instant rồi cộng 86400 giây để tìm đầu ngày địa phương kế tiếp. Điều cần là **ngày local kế tiếp lúc đầu ngày theo rules**, sau đó chuyển mỗi bound sang instant.

Trong ngày thông thường của fixture Asia/Ho_Chi_Minh, khoảng được cho là 24 giờ. Điều đó không cho phép biến 24 giờ thành giả định chung cho mọi zone.

Cũng không hard-code end=23:59:59 nếu nguồn có phần giây lẻ: sẽ bỏ các thời điểm sau đó nhưng trước nửa đêm. Dùng [start,end).

### 9.5. Chính sách phân giải phải được công bố

Với input local time trong gap/overlap, có thể có các chính sách:

- Yêu cầu nguồn gửi offset/instant để xác định.
- Quarantine các giá trị mơ hồ/không tồn tại.
- Chọn một nhánh theo quy tắc nghiệp vụ được phê duyệt, lưu quyết định và dữ kiện.
- Với lịch tương lai, giữ local schedule+zone và cách resolve tại thời điểm thực hiện.

Không để mặc định resolver của một runtime trở thành quy tắc nghiệp vụ vô danh. Một local time mơ hồ có thể được engine tự chọn offset thay vì trả NULL, nên “parse không NULL” chưa đủ xác minh không có ambiguity.

Ghi runtime/JDK/timezone database khi khả năng tái hiện rules là quan trọng. Quy tắc múi giờ có thể được cập nhật; tên zone ổn định không chứng minh mọi bản rules luôn giống nhau.

## 10. Event time, ingestion time và partition là các trục riêng

### 10.1. Một sự kiện có thể có nhiều timestamp

| Trường | Ý nghĩa điển hình |
|---|---|
| event_ts | Khi sự kiện thực sự xảy ra theo nguồn |
| source_updated_ts | Khi hệ thống nguồn cập nhật bản ghi |
| ingested_ts | Khi pipeline tiếp nhận theo định nghĩa |
| processed_ts | Khi bước xử lý thực hiện |
| business_date | Kỳ suy từ event_ts hoặc quy tắc nghiệp vụ |
| ingestion_date | Kỳ theo thời điểm nạp để vận hành lưu trữ |

Tên là minh họa; mỗi hệ thống phải định nghĩa ranh giới.

Một event muộn có event_ts ngày trước và ingested_ts ngày sau là tình huống có thể hợp lệ. Không đổi event_ts thành ingested_ts để mọi timestamp nằm cùng ngày.

Nếu cần fallback trong một sản phẩm cụ thể, dùng event_time_source hoặc quality flag để người dùng biết trục thời gian đã thay đổi.

### 10.2. Tính latency trên instant, cùng đơn vị

Ví dụ độc lập:

```text
event instant:    2026-12-14T01:30:00Z
ingest instant:   2026-12-14T01:35:00Z
latency:          300 giây
```

Dùng hai instant theo cùng đơn vị/precision để tính. Nếu một bên đã bị dịch thành giờ hiển thị local còn một bên giữ UTC, phép trừ có thể sai nhiều giờ.

Latency âm cần điều tra clock, hợp đồng timestamp và pipeline; không tự abs hoặc clamp về 0 rồi bỏ mất tín hiệu.

Date difference đếm ranh giới ngày không tương đương elapsed seconds. Hai thời điểm sát nửa đêm có thể khác date nhưng chỉ cách vài giây.

### 10.3. Epoch cần đơn vị rõ

Một số numeric timestamp dùng giây, millisecond hoặc microsecond từ epoch. Tên trường mơ hồ như timestamp_value chưa đủ.

Chọn hàm tương ứng, chẳng hạn timestamp_millis cho epoch millisecond khi runtime hỗ trợ. [API timestamp_millis](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.timestamp_millis.html).

Không dựa duy nhất vào số chữ số để đoán đơn vị. Giữ hợp đồng nguồn, miền thời gian kỳ vọng và kiểm tra giá trị parse.

Tránh đi qua float nếu cần giữ chính xác microsecond: số thực có thể làm mất phần nhỏ ở những miền giá trị nhất định. Precision của connector/đích lưu cũng cần đối chiếu.

### 10.4. Partition phục vụ đọc nhưng không thay điều kiện nghiệp vụ

Một bảng partition theo UTC date muốn phục vụ ngày 14/12 tại +07:00 cần xét các UTC date 13/12 và 14/12 theo khoảng fixture.

Chỉ đọc partition UTC date=14/12 sẽ bỏ event 2 và 12 ở đầu ngày local; có thể lấy thêm event 5 ở đầu ngày local kế tiếp nếu không filter instant.

Dùng partition pruning để giới hạn tập đọc an toàn rồi lọc interval canonical đúng scope. Nếu partition theo ingestion date, late event có thể nằm ở partition khác; cần chiến lược lookback/index phù hợp.

Không tuyên bố “đã lọc đúng ngày” chỉ vì đường dẫn thư mục có tên ngày giống ngày báo cáo.


## 11. Kiểm tra và vận hành một hợp đồng thời gian

### 11.1. Ghi đủ những quyết định làm thay đổi kết quả

Một định nghĩa cột event_ts nên nói rõ:

```text
Meaning: thời điểm sự kiện xảy ra
Input representation: ISO-like có offset theo hợp đồng fixture
Target type: TIMESTAMP_LTZ
Parsing timezone context: session UTC
Parser policy/version: được kiểm soát
Business timezone: Asia/Ho_Chi_Minh
Business date policy: ngày địa phương của event instant
Missing/invalid policy: quarantine với reason
Amount NULL policy: đếm event, metric tiền incomplete
Precision: giây của nguồn fixture, không bịa thêm độ chính xác
```

Bản ghi run cần revision, input snapshot/cutoff và cấu hình có hiệu lực. Nếu có source_zone/rules version hoặc connector đổi cách trả timestamp, phải biết bản nào đã tạo output.

Không chỉ lưu một cột string có tên event_time rồi để mọi consumer tự diễn giải khác nhau.

### 11.2. Những kiểm tra có giá trị cao

| Kiểm tra | Ví dụ mục đích |
|---|---|
| Missing/format/parse counts riêng | Phát hiện nguồn không gửi thời gian hay đổi format |
| Input = accepted + quarantine + excluded | Phát hiện mất dòng trong filter NULL |
| Instant ở start/end và sát hai phía | Kiểm chứng interval nửa mở |
| Chuỗi khác offset nhưng cùng instant | Phát hiện dịch timezone hai lần |
| Ngày UTC khác ngày nghiệp vụ | Kiểm chứng báo cáo theo đúng grain |
| NULL amount và tất cả amount NULL | Kiểm chứng coverage/aggregate |
| Join key NULL/trùng | Phát hiện match/multiplicity sai |
| Local clock trong DST gap/overlap | Kiểm chứng chính sách resolver |
| Precision/epoch units | Phát hiện nhân/chia sai 1000 hoặc mất phần lẻ |
| Round trip qua connector/output | Phát hiện kiểu/offset bị đổi tại ranh giới hệ thống |

Không cần chạy lại query production để kiểm tra một quy tắc nhỏ trên fixture. Tuy nhiên, một fixture nhỏ không chứng minh mọi connector/nguồn thật cùng hành vi; cần xác minh tích hợp trong môi trường phù hợp.

### 11.3. Readback phải kiểm tra ngữ nghĩa thời gian

Khi ghi rồi đọc qua Parquet/table/JDBC hoặc công cụ khác:

- Kiểm tra kiểu timestamp được lưu/đọc.
- Kiểm tra session/client timezone và cách hiển thị.
- So canonical instant bằng biểu diễn/đơn vị phù hợp.
- So ngày nghiệp vụ theo zone đã định nghĩa.
- Giữ raw/source zone nếu cần tái hiện nguồn.
- Kiểm tra NULL không bị đổi thành epoch 0 hoặc chuỗi literal.

Hai công cụ hiển thị giờ khác nhau chưa chắc dữ liệu instant khác. Hai công cụ hiển thị cùng "08:30" cũng chưa chứng minh cùng instant nếu mỗi bên dùng zone/kiểu khác.

Không dùng việc chuỗi nhìn giống nhau trên một screenshot làm bằng chứng round trip đầy đủ.

### 11.4. Khi metric đột ngột lệch ngày

Một trình tự điều tra:

1. Chốt run, snapshot và các event sát ranh giới có vấn đề.
2. Kiểm tra raw có offset hay local-only, format có đổi không.
3. Kiểm tra schema LTZ/NTZ và session timezone của producer/consumer.
4. Tìm các bước cast-to-string/date và from/to_utc_timestamp lặp.
5. So event instant gốc với các bound ngày nghiệp vụ.
6. Kiểm tra partition lọc có đủ các ngày UTC/ingestion cần thiết không.
7. Kiểm tra NULL bị loại bởi WHERE, NOT IN, join hoặc default.
8. Đối chiếu output theo ngày/khóa cùng coverage, không chỉ tổng toàn kỳ.

Nếu cùng một input nhưng ngày thay sau nâng runtime, xem cả timezone rules, parser policy, kiểu alias và connector. Không mặc định đó là dữ liệu nguồn xấu.

### 11.5. Đừng sửa bằng dịch cứng tất cả timestamp

Khi phát hiện một nguồn bị diễn giải sai +7 giờ, không cộng/trừ 7 giờ trên toàn bộ lịch sử ngay lập tức.

Cần xác định:

- Phạm vi batch/nguồn/revision chịu ảnh hưởng.
- Những dòng đã có offset và đã parse đúng.
- Những dòng local-only có zone thật.
- Những cột là instant, local clock hay chỉ label ngày.
- Các partition/output downstream bị tác động.
- Cách giữ raw, phiên bản sửa và đối soát.

Một nguồn có dữ liệu trộn hợp đồng có thể cần phân loại và điều tra, không có một phép dịch chung đúng cho mọi dòng.

Sửa lại dữ liệu hoặc replay tạo một phiên bản output/bằng chứng mới theo quy trình. Không âm thầm sửa raw rồi dùng nó làm lịch sử “nguồn đã gửi”.

### 11.6. Publication cần xét coverage của metric

Fixture cho phép đếm bốn paid event của ngày nghiệp vụ, nhưng amount_coverage=incomplete. Có thể có hai sản phẩm với tiêu chí khác nhau:

- Báo cáo số event đã có timestamp/status hợp lệ.
- Báo cáo số tiền đầy đủ cần amount của mọi event được chọn.

Bốn event accepted trong bài chỉ được chấp nhận theo scope **thời gian/status**. Nó không chứng minh mọi thuộc tính đã đủ cho sản phẩm tài chính hoặc hóa đơn.

Đặt tên route/metric và tiêu chí publication để consumer hiểu điều kiện. Không dùng một cờ success chung cho mọi loại completeness.

## 12. Bài tập thực hành

Dữ kiện của các ví dụ local-time, null-safe join và DST là các tình huống riêng. Không cộng chúng vào snapshot 12 dòng của fixture chính.

### Bài 1 — Lọc ba giá trị

Với status_norm gồm paid, cancelled và NULL:

1. Dòng nào được giữ bởi status_norm <> 'cancelled'?
2. Dòng nào được giữ bởi NOT(status_norm='paid')?
3. Viết SQL giữ status không cancelled, kể cả NULL.
4. Viết SQL kiểm tra status bắt buộc bị thiếu.
5. Vì sao NULL=NULL không phải cách kiểm tra missing?

Sau đó đánh giá NOT IN ('cancelled', NULL) trên các giá trị đó.

### Bài 2 — Đối chiếu instant và ngày

Với event 1–5, 11 và 12 trong fixture:

- Viết instant UTC và ngày tại Asia/Ho_Chi_Minh.
- Xác định event ở đúng start và đúng end của ngày 14/12.
- Nêu hai event cùng instant nhưng không được tự dedup.
- Nếu lọc ngày UTC=14/12 thay ngày nghiệp vụ, paid event nào bị bỏ và event nào bị lấy thêm?

Chỉ xét những dòng có quality_reason=OK và status paid khi trả lời câu cuối.

### Bài 3 — Parse và phân tuyến

Gán quality_reason/route cho mọi event 1–12 theo chính sách bài. Tính số input, quarantine, excluded_date, excluded_status và accepted.

Vì sao event 9 không nên tự được gán UTC? Vì sao không lấy current processing time thay thời gian thiếu ở event 6/7?

Nếu cả time và status của một dòng đều thiếu, code bài lưu bao nhiêu primary reason? Cần làm gì nếu muốn thống kê mọi vấn đề?

### Bài 4 — NULL amount và aggregate

Với tập accepted:

1. Tính COUNT(*), COUNT(amount_minor), SUM(amount_minor) và số amount thiếu.
2. Phân biệt “tổng phần đã biết” với “tổng đầy đủ”.
3. Nếu thay NULL bằng 0, kết quả số có đổi trong fixture không và vì sao vẫn có thể sai nghĩa?
4. Với tập có hai event nhưng cả hai amount NULL, COUNT(*)/COUNT(amount)/SUM(amount) là gì?
5. Với tập rỗng, COUNT(*)/SUM(amount) là gì?

Nêu điều kiện publication cần có nếu sản phẩm đòi tổng amount đầy đủ.

### Bài 5 — Join và loại trừ

Với L=(A,NULL,NULL), R=(A,NULL,NULL), tính số cặp inner join theo = và theo <=>.

Vì sao <=> không chứng minh các đối tượng thiếu key là cùng thực thể? Nếu dùng NOT EXISTS hoặc LEFT ANTI JOIN để loại bảng blocked, vì sao vẫn phải quyết định cách xử lý key/status NULL ở phía trái?

Viết một nguyên tắc kiểm tra trước khi dùng missing key làm điều kiện join.

### Bài 6 — Gap, overlap và độ dài ngày

Dùng ví dụ New York:

- Giải thích 2026-03-08 02:30 local và 2026-11-01 01:30 local.
- Chuyển 01:30-04:00 và 01:30-05:00 ngày 01/11 sang UTC, tính khoảng cách.
- Tính độ dài hai ngày từ bảng bound ở mục 9.4.
- Vì sao không luôn dùng start+86400 giây?
- “Parse được không NULL” có đủ để chứng minh local time không mơ hồ không?

Nêu thông tin/chính sách cần thêm cho nguồn chỉ gửi local datetime.

### Bài 7 — Dịch hai lần và thay session

Một chuỗi 2026-12-14T08:30:00+07:00 đã parse đúng thành 01:30 UTC. Một kỹ sư gọi thêm to_utc_timestamp với Asia/Ho_Chi_Minh vì nghĩ cột vẫn là giờ Việt Nam.

Giải thích vấn đề về ngữ nghĩa, dù một giao diện sau đó có thể hiển thị giờ khiến họ tưởng đúng.

Ở tình huống khác, một session dùng UTC lấy DATE(event_ts), một session dùng timezone nghiệp vụ làm tương tự. Vì sao ngày có thể khác mà instant không đổi? Cần ghi gì để hai báo cáo có thể đối soát?

### Bài 8 — Thiết kế và điều tra pipeline

Thiết kế ngắn một luồng nhận event time có offset và amount nullable, tạo báo cáo ngày nghiệp vụ và metric coverage. Nêu schema/metadata cần giữ, cách parse, quarantine, interval, aggregate và publication.

Một bảng nguồn partition theo UTC date. Để phục vụ ngày 14/12 của fixture, cần xét partition nào và filter chính xác nào sau pruning?

Cuối cùng, nêu ít nhất bốn bằng chứng cần thu khi output đột ngột lệch một ngày sau nâng runtime/connector.

## 13. Hướng dẫn tự đối chiếu

### Bài 1

status <> 'cancelled' giữ paid, không giữ cancelled hoặc NULL. NOT(status='paid') giữ cancelled, không giữ paid hoặc NULL.

```sql
-- Chính sách giữ cả missing:
WHERE status_norm <> 'cancelled'
   OR status_norm IS NULL

-- Kiểm tra trường bắt buộc thiếu:
WHERE status_norm IS NULL
```

NULL=NULL cho unknown; dùng IS NULL để kiểm tra missing.

Với NOT IN ('cancelled',NULL), cancelled không thỏa; paid không thể xác nhận khác mọi phần tử vì có NULL; NULL cũng không tạo TRUE. Không có dòng được giữ trong ba giá trị đã nêu.

### Bài 2

```text
1: 13/12 16:59:59Z → 13/12 23:59:59 local → ngày 13
2: 13/12 17:00:00Z → 14/12 00:00:00 local → ngày 14
3: 14/12 01:30:00Z → 14/12 08:30:00 local → ngày 14
4: 14/12 16:59:59Z → 14/12 23:59:59 local → ngày 14
5: 14/12 17:00:00Z → 15/12 00:00:00 local → ngày 15
11:14/12 12:00:00Z → 14/12 19:00:00 local → ngày 14
12:13/12 17:00:00Z → 14/12 00:00:00 local → ngày 14
```

Event 2 và 12 ở start và được giữ; event 5 ở end và bị loại. Event 2/12 cùng instant nhưng ID khác, nên không tự dedup.

Lọc UTC date=14/12 trong tập OK/paid giữ 3,5,11 thay vì 2,3,11,12 của ngày nghiệp vụ. Nó bỏ 2/12 và lấy thêm 5. Tổng toàn kỳ không đủ phát hiện sai ngày.

### Bài 3

```text
1  OK             excluded_date
2  OK             accepted
3  OK             accepted
4  OK             excluded_status
5  OK             excluded_date
6  TIME_MISSING   quarantine
7  TIME_MISSING   quarantine
8  TIME_PARSE     quarantine
9  TIME_FORMAT    quarantine
10 STATUS_MISSING quarantine
11 OK             accepted
12 OK             accepted

Input 12 = quarantine 5 + excluded_date 2
         + excluded_status 1 + accepted 4
```

Event 9 không có offset/zone theo hợp đồng, nên gán UTC là tự bịa ngữ cảnh. Dùng processing time cho event 6/7 đổi trục thời gian và có thể đưa event vào một kỳ sai, đồng thời giấu lỗi nguồn.

Code chỉ giữ một primary reason theo thứ tự ưu tiên. Một dòng thiếu cả hai trường sẽ có TIME_MISSING; muốn mọi vấn đề cần flags/reason list có định nghĩa và version. Tổng issue occurrences có thể lớn hơn số dòng lỗi.

### Bài 4

```text
Accepted IDs: 2,3,11,12
COUNT(*) = 4
COUNT(amount_minor) = 3
SUM(amount_minor) = 1700
Missing amount = 1
Coverage = incomplete
```

1700 là phần đã biết, không phải tổng đủ. Fill 0 vẫn cho 1700 vì SUM vốn bỏ qua NULL, nhưng làm mất nghĩa “chưa biết” nếu coverage không được giữ.

Hai event đều NULL: COUNT(*)=2, COUNT(amount)=0, SUM(amount)=NULL.

Tập rỗng: COUNT(*)=0, SUM(amount)=NULL trong phép global aggregate này. Không có dòng khác với có dòng nhưng không có amount.

Sản phẩm cần tổng đủ phải có coverage/validation đáp ứng, hoặc một chính sách rõ cho dữ liệu thiếu và trạng thái công bố. Không đánh dấu complete chỉ vì query success.

### Bài 5

```text
Join theo =:   1 cặp A
Join theo <=>: 1 + 2×2 = 5 cặp
```

Hai missing key không chứa bằng chứng cùng thực thể. Null-safe comparison chỉ đổi phép match và có thể tạo nhiều-nhiều.

NOT EXISTS/anti join dựa trên điều kiện match. Nếu NULL bên trái không match NULL bên phải theo =, nó có thể còn lại. Thêm kiểm tra missing riêng hoặc chọn null-safe condition chỉ khi nghiệp vụ thật sự yêu cầu.

Kiểm tra khóa bắt buộc, uniqueness, match rate và cardinality dự kiến trước join; giữ missing ở luồng xử lý có chủ đích.

### Bài 6

02:30 ngày 08/03 nằm trong gap nên không là local clock hợp lệ theo rules của ví dụ. 01:30 ngày 01/11 thuộc overlap nên có hai offset có thể dùng.

```text
01:30-04:00 → 05:30Z
01:30-05:00 → 06:30Z
Khoảng cách = 1 giờ = 3600 giây

08/03 05:00Z → 09/03 04:00Z = 23 giờ
01/11 04:00Z → 02/11 05:00Z = 25 giờ
```

start+86400 không luôn là đầu ngày local kế tiếp. Tạo hai ranh giới theo lịch/zone rồi chuyển từng bound sang instant.

Parse không NULL chưa xác nhận ambiguity đã được xử lý đúng; một resolver có thể tự chọn. Nguồn cần offset/instant hoặc zone cùng chính sách gap/overlap được ghi nhận và kiểm chứng.

### Bài 7

Chuỗi đã có offset đã được diễn giải thành instant đúng. Dùng thêm phép dịch như thể cột vẫn là local clock làm thay đổi giá trị theo một ngữ nghĩa thứ hai, không phải gắn nhãn UTC.

Giữ instant gốc và dùng một phép trình bày/suy ngày có hợp đồng. Khi kiểm tra, so instant/đơn vị chuẩn và raw/offset, không chỉ chuỗi hiển thị.

DATE của LTZ được suy theo ngữ cảnh session phù hợp, nên một instant sát nửa đêm có thể thuộc hai date ở hai zone. Ghi session zone, timestampType, business zone, ranh giới kỳ và snapshot/revision/config để đối soát.

Không thay đổi session giữa các bước lazy rồi coi mọi biểu thức trước đó chắc chắn dùng cùng ngữ cảnh.

### Bài 8

Một phương án:

1. Lưu event ID, raw time, offset/source zone khi có, amount và input provenance.
2. Đặt kiểu/session/parser policy rõ; normalize blank theo hợp đồng.
3. Parse tolerant có shape/format và reason missing/format/value.
4. Chọn event có time/status hợp lệ bằng interval instant [start,end) của ngày nghiệp vụ.
5. Giữ missing amount và tính count(*), count(amount), sum phần biết cùng coverage.
6. Đối soát toàn input với quarantine/excluded/accepted.
7. Ghi output/metric và chỉ công bố sản phẩm đáp ứng completeness riêng.
8. Lưu cấu hình runtime/connector/timezone rules liên quan và kiểm tra round trip.

Ngày local của fixture cần xét UTC partitions 13/12 và 14/12, rồi lọc từ 13/12 17:00Z bao gồm tới 14/12 17:00Z không bao gồm. Nếu partition theo ingestion date thì cần chiến lược riêng cho late event.

Bằng chứng điều tra gồm raw/offset của các ID biên, canonical instant, LTZ/NTZ schema, session zone, parser policy/runtime/connector, code dịch timezone, bound ngày, partition đã đọc, NULL/reason counts và output theo ngày. Không sửa bằng cộng/trừ cứng một ngày cho mọi bản ghi.

## 14. Phạm vi của ví dụ

Dữ liệu và code trong bài là fixture học tập tự chứa; chưa được thực thi trên cluster thật trong quá trình viết.

Khi áp dụng, kiểm tra Spark version, parser policy, timezone rules, connector và kiểu lưu trữ. Parse thành công chỉ xác minh một lớp biểu diễn; thời gian đúng ngữ nghĩa, metric đủ dữ liệu và publication vẫn cần các điều kiện riêng được định nghĩa rõ.
