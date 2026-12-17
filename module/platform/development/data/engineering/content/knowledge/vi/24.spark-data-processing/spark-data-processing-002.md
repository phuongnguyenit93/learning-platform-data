# Sử dụng biểu thức cột, phép lọc và biến đổi kiểu

## 1. Từ chuỗi thô tới dữ liệu có nghĩa

Một nguồn đơn hàng có thể gửi số lượng, đơn giá và ngày dưới dạng chuỗi. Các giá trị như "10", "x", chuỗi trắng và NULL không có cùng nghĩa. Nếu chỉ cast rồi lọc những dòng còn số, pipeline có thể làm mất dữ liệu lỗi mà không để lại lý do.

Trong xử lý kho dữ liệu/lakehouse, cần làm rõ ba lớp:

1. **Biểu thức cột:** mô tả giá trị mới hoặc điều kiện trên từng dòng.
2. **Phép lọc:** chọn dòng theo một điều kiện có ngữ nghĩa TRUE/FALSE/NULL.
3. **Chuyển kiểu:** đưa giá trị sang kiểu cần dùng, có chính sách cho lỗi, miền giá trị và độ chính xác.

Bài dùng một snapshot đơn hàng nhỏ, tự chứa; không cần dữ liệu bài trước. Code minh họa dùng **PySpark 4.0 trở lên** vì sử dụng Column.try_cast. Trên runtime cũ hơn, phải chọn API tương đương được hỗ trợ và kiểm chứng hành vi, không chỉ chép nguyên code.

Mục tiêu là biến đổi có thể giải thích và đối soát, không phải làm mọi dòng trông như hợp lệ bằng cách thay lỗi thành số 0.

## 2. Column là biểu thức, không phải một giá trị Python

### 2.1. Tham chiếu cột và literal

```python
from pyspark.sql import functions as F

quantity_expr = F.col("quantity")
status_expr = F.col("status_norm")
paid_literal = F.lit("paid")

condition = status_expr == paid_literal
```

condition là một biểu thức Column boolean theo từng dòng, chưa phải True/False của Python. Các API Spark dùng biểu thức đó để dựng kế hoạch và thực thi phân tán khi cần kết quả. [API Column](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.Column.html).

Phân biệt:

```python
F.col("status_norm")   # Tham chiếu cột có tên status_norm
F.lit("status_norm")   # Chuỗi hằng "status_norm" cho từng dòng
```

Một chuỗi truyền vào API có thể được hiểu là tên cột hoặc literal tùy tham số. Ví dụ select("status_norm") chọn cột; F.lit làm ý định literal rõ ràng.

Không dùng if condition như một boolean Python để chọn từng dòng. Cần dùng filter hoặc when theo mục tiêu.

### 2.2. Chọn cột, đặt tên và tạo giá trị mới

```python
selected = typed.select(
    "row_id",
    F.col("quantity"),
    F.col("unit_price"),
    (F.col("quantity") * F.col("unit_price"))
        .alias("line_amount"),
)
```

typed là một DataFrame giả định đã có các cột phù hợp. alias đặt tên cho biểu thức output; nó không tự đổi tên cột nguồn trong mọi DataFrame khác.

select có thể chọn nhiều biểu thức trong một lần. withColumn thêm hoặc thay một cột trong DataFrame mới:

```python
normalized = raw.withColumn(
    "status_norm",
    F.lower(F.trim(F.col("status_raw"))),
)
```

normalized không tự ghi cập nhật vào raw table. Nó là một kế hoạch DataFrame mới; cần dùng giá trị trả về.

### 2.3. Không lặp withColumn quá mức khi không cần

Một chuỗi vài bước có dependency rõ thường dễ đọc. Tuy nhiên, lặp hàng trăm/lần lượt thêm cột bằng vòng lặp có thể làm kế hoạch phình lớn. Với nhiều cột độc lập, dùng select chứa nhiều biểu thức là cách đáng cân nhắc. [Lưu ý của withColumn](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withColumn.html).

Nếu cột mới phụ thuộc cột vừa tạo, chia thành các projection có tên rõ. Không mặc định mọi alias mới trong cùng một select đều có thể được tham chiếu theo cách giống nhau ở mọi phiên bản.

### 2.4. Tên cột có dấu chấm hoặc trùng tên cần được xử lý

F.col("customer.id") có thể được hiểu là trường id bên trong cấu trúc customer. Nếu tên cột thực sự chứa dấu chấm, phải quote identifier phù hợp, chẳng hạn F.col("`customer.id`").

Sau join, hai cột cùng tên cần alias/qualify rõ. Tránh dựa vào attribute như df.count khi count cũng là method; F.col hoặc df["..."] thường làm ý định đọc cột rõ hơn.

Quy ước tên cột đơn giản ở lớp chuẩn hóa giúp giảm nhầm identifier, nhưng không được tự đổi tên mà bỏ mapping với dữ liệu nguồn.

## 3. Lọc dữ liệu với ngữ nghĩa boolean của Spark

### 3.1. filter/where nhận điều kiện

```python
eligible = typed.filter(
    (F.col("quantity") >= 1)
    & (F.col("quantity") <= 10000)
)
```

filter và where dùng để chọn dòng theo điều kiện Column boolean hoặc biểu thức SQL được hỗ trợ. [API filter](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.filter.html).

Trong PySpark Column expressions:

| Ý định | Cú pháp |
|---|---|
| Và | & |
| Hoặc | \| |
| Phủ định | ~ |
| So sánh bằng | == |
| So sánh khác | != |
| Giá trị thiếu | isNull() |
| Giá trị có mặt | isNotNull() |
| Trong tập | isin(...) |

### 3.2. Đặt ngoặc cho từng điều kiện

Đúng:

```python
condition = (
    (F.col("quantity") >= 1)
    & (F.col("status_norm") == "paid")
)
```

Không dùng:

```python
# Sai cách ghép Column:
# (F.col("quantity") >= 1) and (F.col("status_norm") == "paid")

# Không viết điều kiện ghép mà bỏ ngoặc:
# F.col("quantity") >= 1 & F.col("status_norm") == "paid"
```

Python and/or/not cố gắng làm việc theo boolean của ngôn ngữ, không phải biểu thức phân tán theo dòng. Độ ưu tiên toán tử cũng có thể làm câu thiếu ngoặc được hiểu khác ý định.

Không viết 1 <= F.col("quantity") <= 10000 như một chained comparison Python. Dùng hai điều kiện có ngoặc hoặc between khi muốn bao gồm cả hai đầu.

### 3.3. TRUE, FALSE và NULL

Trong filter, chỉ điều kiện TRUE giữ dòng; FALSE và NULL không được giữ.

Với cột status_norm:

| Giá trị | status_norm == "paid" | ~(status_norm == "paid") |
|---|---|---|
| paid | TRUE | FALSE |
| cancelled | FALSE | TRUE |
| NULL | NULL | NULL |

Phủ định không biến unknown thành TRUE. Muốn giữ các dòng không paid **kể cả thiếu status**, phải viết chính sách đó rõ:

```python
not_paid_or_missing = typed.filter(
    (F.col("status_norm") != "paid")
    | F.col("status_norm").isNull()
)
```

So NULL thông thường và các điều kiện logic có ngữ nghĩa ba giá trị; Spark có so sánh null-safe khi cần đúng hợp đồng. [Ngữ nghĩa NULL](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html).

### 3.4. NULL, chuỗi rỗng và chuỗi trắng không tự giống nhau

```text
NULL    → không có giá trị
""      → chuỗi có độ dài 0
"   "   → chuỗi chứa khoảng trắng
"null"  → một chuỗi bốn ký tự, trừ khi nguồn/quy tắc quy định khác
```

Dùng isNull chỉ bắt NULL. Muốn xem chuỗi trắng như thiếu, cần trim rồi kiểm tra độ dài theo chính sách nguồn.

Đừng tự đổi literal "null", "N/A", "0" hoặc mã đặc thù thành missing nếu chưa có hợp đồng. Trong một nguồn, chúng có thể là giá trị có nghĩa.

### 3.5. isin và phủ định cũng phải xét missing

```python
selected_region = normalized.filter(
    F.col("region_norm").isin("north", "south")
)
```

Nếu region_norm NULL, điều kiện không giữ dòng đó. ~isin không tự đưa dòng thiếu trở lại.

Một danh sách lựa chọn chứa NULL cũng có thể tạo kết quả unknown theo ngữ nghĩa SQL. Tách chính sách missing thành isNull/isNotNull, đừng dùng một danh sách lẫn NULL như cách chữa chung.

### 3.6. SQL expression và Column DSL

Hai cách có thể diễn đạt cùng ý định:

```python
a = typed.filter(
    (F.col("quantity") >= 1)
    & (F.col("quantity") <= 10000)
)

b = typed.filter("quantity BETWEEN 1 AND 10000")
```

Khi có tham số ngoài, tránh ghép chuỗi SQL không kiểm soát. Column cùng F.lit giúp thể hiện giá trị rõ; cơ chế tham số SQL phải theo đúng API/runtime nếu dùng.

SQL dùng = và AND/OR/NOT trong biểu thức; PySpark DSL dùng == và &/|/~. Không trộn hai cú pháp trong cùng một ngữ cảnh.

## 4. Chuyển kiểu có kiểm soát

### 4.1. cast khác với xác minh nghiệp vụ

```python
quantity = F.col("quantity_text").cast("int")
price = F.col("unit_price_text").cast("decimal(12,2)")
```

cast yêu cầu chuyển kiểu; nó không chứng minh quantity>0 hoặc price đúng đơn vị.

Cần quyết định:

- Kiểu đích và miền giá trị cho phép.
- Chuỗi nào có định dạng hợp lệ.
- Có chấp nhận dấu, khoảng trắng hay phần thập phân không.
- Làm gì khi input thiếu, sai format hoặc overflow.
- Làm tròn hay từ chối khi dư scale.
- Có lưu giá trị gốc và lý do lỗi không.

### 4.2. Không phụ thuộc vào mặc định ANSI

Một phép cast hoặc số học không hợp lệ có thể báo lỗi hoặc có hành vi khác theo runtime/cấu hình. Cấu hình ANSI và quy tắc ép kiểu cần được ghi nhận. [ANSI, cast và lỗi số học](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html).

Không tắt ANSI trên cả session chỉ để một dòng lỗi không làm job fail, rồi coi dữ liệu đã được sửa.

Nếu chọn chế độ fail-fast, giữ lỗi và phạm vi để xử lý. Nếu chọn tiếp nhận có phân loại, dùng chuyển đổi tolerant phù hợp và gắn cờ lỗi rõ ràng.

### 4.3. try_cast trả NULL không phải “đã sửa xong”

Trong PySpark 4.0+, Column.try_cast cho phép các lỗi chuyển đổi giá trị được hỗ trợ trả NULL thay vì làm lỗi cast phát nổ; cần kiểm tra kiểu nguồn–đích/API được hỗ trợ. [API try_cast](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.Column.try_cast.html).

Ví dụ:

```python
quantity = F.col("quantity_text").try_cast("int")
```

Sau đó phải phân biệt:

```text
quantity_text NULL → input thiếu
quantity_text có nội dung nhưng không đúng format → lỗi format
format đúng nhưng quantity NULL → cast/range biểu diễn thất bại
quantity có số nhưng ngoài miền nghiệp vụ → lỗi business range
```

Nếu chỉ fillna(0) sau try_cast, bốn trạng thái có thể bị trộn thành một số 0 trông hợp lệ.

### 4.4. Kiểu số cần phù hợp phép tính

Chuỗi "10" và "2" phải được chuyển sang số trước khi so sánh số học; so chuỗi không phải so trị số.

Không ép một số thập phân sang integer để kiểm tra “đã là số nguyên”: việc chuyển có thể cắt phần lẻ hoặc có hành vi không đáp ứng chính sách. Nếu hợp đồng chỉ cho chuỗi số nguyên, kiểm tra định dạng riêng.

Với giá trị cần giữ thập phân chính xác theo hợp đồng, DecimalType phù hợp hơn việc tự dùng binary float rồi so từng chữ số thập phân. Precision/scale và miền kết quả vẫn cần được thiết kế, không chọn decimal tùy ý chỉ vì tên “chính xác”.


## 5. Fixture: chuẩn hóa dòng đơn hàng thô

### 5.1. Hợp đồng dữ liệu của bài

Snapshot bất biến order-lines-214 có một dòng cho mỗi row_id. Đây là dữ liệu học tập, không phải dữ liệu giao dịch thật.

Quy tắc:

- item_raw được trim và chuyển uppercase; thiếu mã hàng là lỗi.
- Số lượng là chuỗi số nguyên có thể có dấu +/-, sau trim. Sau parse phải nằm trong **1–10000**.
- Đơn giá dùng dấu chấm thập phân, tối đa hai chữ số sau dấu chấm. Không có dấu phân tách hàng nghìn. Kiểu đích là **DECIMAL(12,2)**.
- Đơn giá hợp lệ theo nghiệp vụ nằm trong **0.00–1000000.00**, cùng đơn vị tiền giả lập của nguồn.
- Ngày phải có dạng **YYYY-MM-DD** và là ngày hợp lệ theo lịch.
- status được trim/lower; thiếu status là lỗi. Báo cáo chỉ lấy paid.
- region được trim/lower. Thiếu region được gắn nhãn **unknown** để tổng hợp; không loại dòng chỉ vì thiếu region.
- Chuỗi rỗng/trắng sau trim được xem như thiếu trong các trường chuỗi của fixture.
- Kiểm tra chất lượng trên toàn snapshot trước khi phân tuyến theo ngày/status.
- Ngày báo cáo là **14/12/2026**.
- Lưu một primary reason theo thứ tự ưu tiên đã nêu trong code; có thể mở rộng nhiều lý do trong hệ thống thật.

Cách chuẩn hóa là chính sách của fixture. Không tự áp dụng nó cho mọi mã hàng, ngày hoặc số có locale khác.

### 5.2. Dữ liệu đầy đủ

Trong bảng, NULL nghĩa là không có giá trị; "  " là chuỗi chỉ có khoảng trắng.

| row_id | item_raw | quantity_raw | unit_price_raw | order_date_raw | status_raw | region_raw |
|---:|---|---|---|---|---|---|
| 1 | " sku-01 " | "2" | "12.50" | "2026-12-14" | " Paid " | "NORTH" |
| 2 | "sku-02" | "10" | "3.20" | "2026-12-14" | "paid" | "south" |
| 3 | "sku-03" | "x" | "9.00" | "2026-12-14" | "paid" | "north" |
| 4 | "sku-04" | NULL | "5.00" | "2026-12-14" | "paid" | "north" |
| 5 | "sku-05" | "0" | "4.00" | "2026-12-14" | "paid" | "south" |
| 6 | "sku-06" | "3" | "bad" | "2026-12-14" | "paid" | "north" |
| 7 | "sku-07" | "1" | "2.50" | "2026-02-30" | "paid" | "south" |
| 8 | "sku-08" | "4" | "1.25" | "2026-12-14" | "cancelled" | "north" |
| 9 | "sku-09" | "1" | "10.00" | "2026-12-13" | "paid" | "north" |
| 10 | "sku-10" | "2" | "7.50" | "2026-12-14" | NULL | NULL |
| 11 | "sku-11" | "  " | "8.00" | "2026-12-14" | "paid" | "north" |
| 12 | "sku-12" | "2" | "0.10" | "2026-12-14" | "paid" | NULL |
| 13 | "sku-13" | "1.5" | "6.00" | "2026-12-14" | "paid" | "north" |
| 14 | "sku-14" | "1000000" | "1.00" | "2026-12-14" | "paid" | "north" |
| 15 | "sku-15" | "1" | "-1.00" | "2026-12-14" | "paid" | "south" |

### 5.3. Tạo raw DataFrame có schema chuỗi rõ ràng

Các đoạn code tiếp theo dùng chung biến từ đoạn này và chạy theo thứ tự trong một session tương thích.

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("ColumnFilterCastDemo")
    .getOrCreate()
)

rows = [
    (1, " sku-01 ", "2", "12.50", "2026-12-14", " Paid ", "NORTH"),
    (2, "sku-02", "10", "3.20", "2026-12-14", "paid", "south"),
    (3, "sku-03", "x", "9.00", "2026-12-14", "paid", "north"),
    (4, "sku-04", None, "5.00", "2026-12-14", "paid", "north"),
    (5, "sku-05", "0", "4.00", "2026-12-14", "paid", "south"),
    (6, "sku-06", "3", "bad", "2026-12-14", "paid", "north"),
    (7, "sku-07", "1", "2.50", "2026-02-30", "paid", "south"),
    (8, "sku-08", "4", "1.25", "2026-12-14", "cancelled", "north"),
    (9, "sku-09", "1", "10.00", "2026-12-13", "paid", "north"),
    (10, "sku-10", "2", "7.50", "2026-12-14", None, None),
    (11, "sku-11", "  ", "8.00", "2026-12-14", "paid", "north"),
    (12, "sku-12", "2", "0.10", "2026-12-14", "paid", None),
    (13, "sku-13", "1.5", "6.00", "2026-12-14", "paid", "north"),
    (14, "sku-14", "1000000", "1.00", "2026-12-14", "paid", "north"),
    (15, "sku-15", "1", "-1.00", "2026-12-14", "paid", "south"),
]

raw = spark.createDataFrame(
    rows,
    "row_id long, item_raw string, quantity_raw string, "
    "unit_price_raw string, order_date_raw string, "
    "status_raw string, region_raw string",
)
```

Chỉ có 15 dòng nên tạo danh sách Python là phù hợp để học. Nguồn lớn cần reader/schema/connector phù hợp, không đọc toàn bộ vào danh sách trên driver.

Giữ trường raw giúp giải thích input trước chuẩn hóa. Nếu chỉ giữ giá trị đã cast, "x" và NULL có thể cùng trở thành NULL mà không còn dữ kiện để phân biệt.

## 6. Chuẩn hóa chuỗi và chuyển kiểu

### 6.1. Hàm tạo biểu thức, không lặp dữ liệu cục bộ

```python
def blank_to_null(column_name):
    value = F.trim(F.col(column_name))
    return (
        F.when(
            F.length(value) == 0,
            F.lit(None).cast("string"),
        )
        .otherwise(value)
    )

normalized = raw.select(
    "*",
    F.upper(blank_to_null("item_raw")).alias("item_code"),
    blank_to_null("quantity_raw").alias("quantity_text"),
    blank_to_null("unit_price_raw").alias("unit_price_text"),
    blank_to_null("order_date_raw").alias("order_date_text"),
    F.lower(blank_to_null("status_raw")).alias("status_norm"),
    F.coalesce(
        F.lower(blank_to_null("region_raw")),
        F.lit("unknown"),
    ).alias("region_norm"),
)
```

blank_to_null là hàm Python **dựng biểu thức Column**. Nó không phải Python UDF được gọi trên từng dòng và không collect dữ liệu.

Với input NULL, trim/length không tạo chuỗi mới có nội dung; biểu thức vẫn giữ missing. Với chuỗi trắng, length sau trim bằng 0 nên gán NULL.

coalesce ở đây chọn giá trị đầu không NULL cho region. Nó khác DataFrame.coalesce dùng để điều chỉnh partition. Việc thay region missing bằng unknown là chính sách đã được nêu, không áp dụng cho quantity/price.

### 6.2. Kiểm tra định dạng và parse là hai việc

Các pattern fixture:

```python
integer_pattern = r"^[+-]?[0-9]+$"
price_pattern = r"^[+-]?[0-9]+([.][0-9]{1,2})?$"
date_pattern = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
```

Pattern số nguyên từ chối "1.5" và "x". Pattern price cho phép "12", "12.5", "12.50" nhưng từ chối "12,50", "1,000.00" và "12.501".

Pattern ngày chỉ kiểm tra cấu trúc. "2026-02-30" đúng hình dạng nhưng không là ngày hợp lệ, vì vậy vẫn cần parse.

Regex là chính sách định dạng, không phải một bộ parser số/ngày hoàn chỉnh. Chọn pattern theo hợp đồng, không gắn một regex chung cho mọi locale.

### 6.3. Dùng try_cast để còn cơ hội phân loại lỗi

```python
typed = normalized.select(
    "*",
    F.col("quantity_text").try_cast("int").alias("quantity"),
    F.col("unit_price_text")
        .try_cast("decimal(12,2)")
        .alias("unit_price"),
    F.col("order_date_text").try_cast("date").alias("order_date"),
)
```

try_cast có thể chấp nhận một số hình thức mà hợp đồng muốn từ chối; vì thế bước format không được bỏ chỉ vì parse cho ra một giá trị.

Ví dụ chuỗi có quá hai chữ số thập phân có thể được làm tròn khi chuyển sang scale 2 theo cơ chế được hỗ trợ. Nếu chính sách yêu cầu từ chối dư scale, phải giữ kiểm tra price_pattern trước quyết định chấp nhận.

Một chuỗi toàn chữ số quá lớn có thể qua regex nhưng không vừa INT hoặc DECIMAL(12,2). Giá trị parse NULL cùng input có mặt là lỗi chuyển đổi/miền biểu diễn, không phải missing ở nguồn.

### 6.4. Không dựa vào filter để bảo vệ một cast nguy hiểm

Một cách viết dễ sai kỳ vọng:

```python
# Không dùng như một bảo đảm thứ tự thực thi:
# raw.filter("quantity_raw RLIKE '^[0-9]+$'") #    .withColumn("quantity", F.col("quantity_raw").cast("int"))
```

Ngay cả chuỗi chỉ có chữ số vẫn có thể vượt miền INT. Ngoài ra, optimizer có thể tổ chức lại biểu thức hợp lệ về ngữ nghĩa; thứ tự viết DataFrame API không phải cơ chế try/except theo từng dòng.

Dùng chuyển đổi có chính sách rõ, giữ flags/giá trị raw và xác minh kết quả. Không hứa Python and hoặc SQL AND luôn short-circuit để một nhánh lỗi không được đánh giá.

## 7. Gắn primary reason và phân tuyến

### 7.1. Thứ tự khi có nhiều vấn đề

Code dưới chọn lý do đầu tiên theo thứ tự. Đây là chính sách để fixture có một primary reason cho mỗi dòng, không khẳng định dòng chỉ có duy nhất một lỗi.

```python
quality_reason = (
    F.when(F.col("item_code").isNull(), F.lit("ITEM_MISSING"))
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
    .when(F.col("unit_price_text").isNull(), F.lit("PRICE_MISSING"))
    .when(
        ~F.col("unit_price_text").rlike(price_pattern),
        F.lit("PRICE_FORMAT"),
    )
    .when(F.col("unit_price").isNull(), F.lit("PRICE_CAST"))
    .when(
        (F.col("unit_price") < F.lit("0.00").cast("decimal(12,2)"))
        | (
            F.col("unit_price")
            > F.lit("1000000.00").cast("decimal(12,2)")
        ),
        F.lit("PRICE_RANGE"),
    )
    .when(F.col("order_date_text").isNull(), F.lit("DATE_MISSING"))
    .when(
        ~F.col("order_date_text").rlike(date_pattern),
        F.lit("DATE_FORMAT"),
    )
    .when(F.col("order_date").isNull(), F.lit("DATE_PARSE"))
    .when(F.col("status_norm").isNull(), F.lit("STATUS_MISSING"))
    .otherwise(F.lit("OK"))
)

classified = typed.withColumn("quality_reason", quality_reason)
```

when/otherwise xây biểu thức điều kiện. Nếu không có otherwise, các trường hợp không match có thể cho NULL; cần một nhánh mặc định phù hợp để không làm mất dòng khi lọc tiếp. [API when](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.when.html).

Một dòng vừa thiếu quantity vừa sai ngày được gắn QTY_MISSING trong thiết kế này. Muốn thống kê mọi lỗi, giữ thêm từng flag hoặc mảng reason; không cộng số flag rồi gọi là số dòng lỗi duy nhất.

### 7.2. Phân biệt lỗi dữ liệu và ngoài phạm vi báo cáo

```python
target_date = F.lit("2026-12-14").cast("date")

routed = classified.withColumn(
    "route",
    F.when(
        F.col("quality_reason") != "OK",
        F.lit("quarantine"),
    )
    .when(
        F.col("order_date") != target_date,
        F.lit("excluded_date"),
    )
    .when(
        F.col("status_norm") != "paid",
        F.lit("excluded_status"),
    )
    .otherwise(F.lit("accepted")),
)
```

Code ưu tiên lỗi chất lượng trước, ngày trước status. Các trường cần cho hai điều kiện phạm vi đã được kiểm tra missing/parse nên nhánh accepted không phụ thuộc vào việc phủ định NULL.

cancelled hợp lệ về chất lượng nhưng không thuộc báo cáo paid. Ngày khác cũng không tự là lỗi parse.

Nếu hệ thống chỉ kiểm tra chất lượng trong một phạm vi đã chọn, chính sách khác là có thể hợp lý; phải ghi rõ. Không trình bày hai thiết kế như cùng một mẫu số của metric lỗi.

### 7.3. Tách nhánh nhưng không xóa bằng chứng

```python
accepted_base = routed.filter(F.col("route") == "accepted")
quarantine = routed.filter(F.col("route") == "quarantine")
excluded = routed.filter(
    F.col("route").isin("excluded_date", "excluded_status")
)
```

Đây là các DataFrame nhánh. Chưa có thao tác ghi tệp/bảng ngoài trong ví dụ.

Nếu ghi quarantine trong production, cần raw value, reason, row/source identity và run/input provenance theo quyền phù hợp. Không chỉ giữ một count lỗi rồi xóa toàn bộ bản ghi để không thể điều tra.


## 8. Tính giá trị đầu ra và đối soát fixture

### 8.1. Nhân số lượng với decimal có miền kết quả rõ

Với các dòng accepted, quantity≤10000 và unit_price≤1000000.00 nên line_amount tối đa là 10000000000.00.

Chọn DECIMAL(17,2) cho output trong bài có đủ 15 chữ số phần nguyên. Phép nhân trung gian được tính bằng decimal; try_cast ở ranh giới output giúp ghi nhận trường hợp không biểu diễn được thay vì tự làm giá trị trông hợp lệ.

```python
accepted = accepted_base.select(
    "row_id",
    "item_code",
    "quantity",
    "unit_price",
    "order_date",
    "status_norm",
    "region_norm",
    (
        F.col("quantity").cast("decimal(10,0)")
        * F.col("unit_price")
    )
    .try_cast("decimal(17,2)")
    .alias("line_amount"),
)
```

DECIMAL(10,0) chứa được quantity kiểu INT đã parse. Không dùng double cho phép nhân chỉ để code ngắn hơn, rồi cast ngược về decimal và mặc định đã khôi phục chính xác giá trị ban đầu.

Với phạm vi accepted đã định nghĩa, line_amount phải có giá trị. Trong production, thêm kiểm tra output type/range/NULL theo phép tính thực tế; giới hạn input hoặc biểu thức thay đổi phải làm xem lại precision/scale.

### 8.2. Kết quả accepted

| row_id | item_code | quantity | unit_price | order_date | region_norm | line_amount |
|---:|---|---:|---:|---|---|---:|
| 1 | SKU-01 | 2 | 12.50 | 2026-12-14 | north | 25.00 |
| 2 | SKU-02 | 10 | 3.20 | 2026-12-14 | south | 32.00 |
| 12 | SKU-12 | 2 | 0.10 | 2026-12-14 | unknown | 0.20 |

```text
Dòng accepted: 3
Tổng quantity accepted: 2 + 10 + 2 = 14
Tổng line_amount: 25.00 + 32.00 + 0.20 = 57.20
```

row_id=12 được giữ vì chỉ thiếu region, và chính sách đã cho phép unknown. Nó không được tự gán north/south hoặc loại khỏi tổng mà không có quy tắc.

### 8.3. Các dòng quarantine

| row_id | Primary reason | Giải thích |
|---:|---|---|
| 3 | QTY_FORMAT | "x" không phải chuỗi số nguyên |
| 4 | QTY_MISSING | Input NULL |
| 5 | QTY_RANGE | Parse được 0 nhưng ngoài miền 1–10000 |
| 6 | PRICE_FORMAT | "bad" sai định dạng đơn giá |
| 7 | DATE_PARSE | Hình dạng đúng, ngày không hợp lệ |
| 10 | STATUS_MISSING | Thiếu trạng thái; region missing được phép |
| 11 | QTY_MISSING | Chuỗi trắng được chuẩn hóa thành NULL |
| 13 | QTY_FORMAT | "1.5" không được phép là số lượng nguyên theo hợp đồng |
| 14 | QTY_RANGE | Parse được INT nhưng vượt trần nghiệp vụ |
| 15 | PRICE_RANGE | Parse được -1.00 nhưng đơn giá âm |

QTY_CAST, PRICE_CAST và các reason khác vẫn cần cho dữ liệu ngoài fixture. Không có dòng thuộc một reason không có nghĩa reason đó vô ích.

### 8.4. Hợp lệ nhưng ngoài phạm vi

| row_id | Route | Giải thích |
|---:|---|---|
| 8 | excluded_status | Dữ liệu hợp lệ, status=cancelled |
| 9 | excluded_date | Dữ liệu hợp lệ, ngày 13/12/2026 |

Đối soát:

```text
Input 15
  = quarantine 10
  + excluded_status 1
  + excluded_date 1
  + accepted 3
```

Bốn route không giao nhau và bao phủ mọi dòng theo code của bài. Một thiết kế để route NULL có thể làm mất tính bao phủ khi filter; cần kiểm tra điều kiện đó.

### 8.5. Lấy metric bằng action có mục đích

```python
route_counts = (
    routed
    .groupBy("route")
    .count()
    .orderBy("route")
)

route_counts.show()

accepted_metrics = (
    accepted
    .agg(
        F.count("*").alias("accepted_rows"),
        F.sum("quantity").alias("total_quantity"),
        F.sum("line_amount").alias("total_amount"),
        F.count(
            F.when(F.col("line_amount").isNull(), F.lit(1))
        ).alias("amount_null_rows"),
    )
    .collect()[0]
)
```

Kỳ vọng fixture: accepted_rows=3, total_quantity=14, total_amount=57.20, amount_null_rows=0.

show và collect là action. Việc dựng các DataFrame trước đó chưa chứng minh đã tính mọi biểu thức. Một count chỉ cần số dòng có thể không đánh giá một cột tính toán không ảnh hưởng count; metric sum/NULL ở đây tạo nhu cầu kiểm tra line_amount.

Không collect toàn bộ quarantine production chỉ để debug. Dùng metric, mẫu có kiểm soát và đích lưu truy nguyên phù hợp.

### 8.6. Một kiểm tra phạm vi output riêng

Có thể định nghĩa điều kiện cần đúng cho mọi accepted row:

```python
invalid_output = accepted.filter(
    F.col("item_code").isNull()
    | F.col("quantity").isNull()
    | ~F.col("quantity").between(1, 10000)
    | F.col("unit_price").isNull()
    | F.col("order_date").isNull()
    | F.col("line_amount").isNull()
    | (F.col("status_norm") != "paid")
    | (F.col("order_date") != target_date)
)

invalid_output_rows = invalid_output.count()
```

Kỳ vọng là 0 theo fixture. Đây là kiểm tra minh họa có scope cụ thể, không phải chứng nhận mọi thuộc tính chất lượng.

Các isNull được viết rõ để kiểm tra missing, thay vì chỉ phủ định một predicate rồi mong unknown thành vi phạm. Với những điều kiện khác trong pipeline, cần cùng nguyên tắc bảo đảm biểu thức kiểm tra bao phủ NULL theo chính sách.

## 9. Các phép biến đổi cột thường dùng

### 9.1. Điều kiện khi tạo cột

Ví dụ gắn nhãn lượng đặt:

```python
labeled = accepted.withColumn(
    "quantity_band",
    F.when(F.col("quantity") >= 10, F.lit("bulk"))
    .when(F.col("quantity") >= 1, F.lit("standard"))
    .otherwise(F.lit("invalid")),
)
```

Các nhánh được viết theo thứ tự ưu tiên. quantity=10 match nhánh bulk trước.

Dùng giá trị các nhánh có kiểu nhất quán; đừng để một nhánh số, một nhánh chuỗi rồi phụ thuộc implicit cast. Với NULL cần một quyết định rõ thay vì vô tình rơi vào nhánh mặc định không đúng nghĩa.

### 9.2. Hàm chuỗi và hợp đồng mã

trim/lower/upper/regexp_replace có thể hữu ích, nhưng mỗi phép đổi làm mất hoặc thay đổi một phần biểu diễn ban đầu.

Ví dụ xóa mọi ký tự không phải chữ số trong quantity_raw có thể biến:

```text
"1.5" → "15"
"-2"  → "2"
"x10" → "10"
```

Đó là sửa nghĩa dữ liệu, không phải chỉ “làm sạch”. Nếu hợp đồng không cho phép, nên quarantine/ghi lý do thay vì tạo một số mới có vẻ hợp lệ.

Với mã định danh, chữ hoa/thường hoặc khoảng trắng có thể có ý nghĩa ở nguồn. Chuẩn hóa item_code ở bài là quy tắc đã được nêu; production cần xác nhận trước khi upper/trim.

### 9.3. Chọn cột có tên rõ ở ranh giới

Sau khi hoàn tất kiểm tra, chọn schema output rõ:

```python
published_shape = accepted.select(
    "row_id",
    "item_code",
    "quantity",
    "unit_price",
    "line_amount",
    "order_date",
    "region_norm",
)
```

Chưa có thao tác publication thật trong đoạn này. Tên biến không biến một DataFrame thành bảng đã được công bố.

Giữ raw/provenance trong lớp truy nguyên hoặc nhánh quarantine theo thiết kế, và output nghiệp vụ có schema ổn định. Không dùng select("*") ở mọi ranh giới nếu nguồn có thể thêm cột nhạy cảm hoặc cột không mong muốn.

### 9.4. Làm tròn là quy tắc nghiệp vụ

Giảm scale có thể làm tròn. Nếu nghiệp vụ cần chủ động chọn quy tắc, dùng hàm thích hợp và kiểm tra kiểu đầu vào:

- round dùng cách HALF_UP theo API.
- bround dùng HALF_EVEN theo API.

Với decimal 2.345 ở scale 2, hai quy tắc có thể cho 2.35 và 2.34 tương ứng. Không dùng số float trong một ví dụ tie decimal rồi kết luận khác biệt do engine. [API round](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.round.html), [API bround](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.bround.html).

Fixture giá từ chối hơn hai chữ số lẻ trước khi chấp nhận, nên không tự dùng round để hợp thức hóa input dư scale.

Làm tròn từng dòng rồi cộng và cộng rồi làm tròn có thể cho kết quả khác. Chọn ranh giới làm tròn theo hợp đồng, không theo nơi dễ thêm một cast nhất.

### 9.5. NULL khác NaN và vô cực

Trong dữ liệu float/double, NaN là một loại giá trị khác SQL NULL. isNull không phải bộ kiểm tra mọi giá trị số bất thường. [Hàm kiểm tra NaN](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.isnan.html).

Nếu dùng float, thiết kế kiểm tra isnan/miền hữu hạn theo API phù hợp. Với price decimal của fixture, không mở rộng chính sách để chấp nhận literal NaN/Infinity; chúng không match price_pattern.

Đừng dùng một quy tắc “không NULL là hợp lệ” cho mọi kiểu số.

## 10. Ngày và timestamp: đừng cast mà bỏ ngữ cảnh

### 10.1. Date không phải một thời điểm trong ngày

DateType biểu diễn ngày theo lịch, không tự có giờ hoặc timezone. Timestamp có biến thể và ngữ nghĩa cần xác định theo runtime/cấu hình. [Kiểu dữ liệu Spark SQL](https://spark.apache.org/docs/latest/sql-ref-datatypes.html).

Fixture dùng date thuần để tránh suy thời điểm từ chuỗi ngày. Đừng mặc định order_date=2026-12-14 nghĩa là một timestamp UTC lúc 00:00 cho mọi nguồn.

Nếu đầu vào là timestamp, chuyển sang ngày nghiệp vụ cần biết timezone của sự kiện và timezone báo cáo. Session timezone có thể ảnh hưởng các thao tác timestamp; phải ghi rõ thay vì phụ thuộc máy chạy.

### 10.2. Định dạng phải theo nguồn

Một chuỗi 04/05/2026 mơ hồ nếu chưa biết dd/MM hay MM/dd. Không thử cả hai rồi chọn kết quả đầu parse được mà không ghi hợp đồng.

Khi dùng hàm parse với pattern, phân biệt:

```text
MM: tháng
mm: phút
dd: ngày trong tháng
HH: giờ 24 giờ
```

Định dạng/parsing ngày giờ có quy tắc riêng, không phải regex tùy ý. [Datetime patterns](https://spark.apache.org/docs/latest/sql-ref-datetime-pattern.html).

try_cast date ở fixture đi cùng hình dạng YYYY-MM-DD đã kiểm tra. Với nguồn có format khác, chọn parser/format đúng và giữ lý do parse thất bại.

### 10.3. Parse tolerant vẫn cần cờ lỗi

Với timestamp ở runtime hỗ trợ, try_to_timestamp có thể trả NULL khi input không parse được theo hợp đồng hàm. Khi dùng format, kiểm tra cách truyền literal format và loại timestamp trả về. [API try_to_timestamp](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.try_to_timestamp.html).

Quy trình vẫn như số:

```text
Raw có mặt?
   ↓
Định dạng được cho phép?
   ↓
Parse thành công?
   ↓
Giá trị thuộc phạm vi/ngữ nghĩa nghiệp vụ?
```

Một timestamp parse thành công nhưng năm quá xa hoặc thuộc ngày báo cáo khác không phải lỗi cú pháp; cần phân loại riêng.

### 10.4. Khoảng thời gian thường nên viết nửa mở

Nếu lọc timestamp theo một ngày, xác định start và end trong đúng ngữ nghĩa timezone rồi dùng:

```python
# start_ts/end_ts phải được định nghĩa đúng theo hợp đồng nguồn.
# events.filter(
#     (F.col("event_ts") >= start_ts)
#     & (F.col("event_ts") < end_ts)
# )
```

Khoảng [start,end) tránh chọn mốc 00:00 của ngày kế tiếp như between có bao gồm hai đầu. Ngày nghiệp vụ có timezone cần được đổi ranh giới đúng; không mặc định mọi ngày luôn có cùng số giờ ở mọi timezone.

Với order_date đã là DateType, so sánh bằng target_date của fixture là đủ cho nhu cầu bài; không cần chuyển qua timestamp rồi trở lại date.


## 11. Viết pipeline biểu thức có thể kiểm tra

### 11.1. Tách ba lớp projection có mục đích

Trong fixture:

```text
raw
  ↓ normalize text, giữ raw
normalized
  ↓ parse sang kiểu có định nghĩa
typed
  ↓ quality reason + route
routed
  ├─ quarantine
  ├─ excluded
  └─ accepted + phép tính output
```

Cách tách này giúp thấy một cột đang ở lớp nào. quantity_raw, quantity_text và quantity không bị dùng lẫn nhau.

Đây là ranh giới code/kế hoạch, chưa phải ba hoặc bốn bảng đã được materialize. Tên biến không tự tạo checkpoint hoặc bảo đảm lần đọc nguồn nào.

Nếu dữ liệu thật lớn và nhiều nhánh cần dùng chung, có thể cân nhắc persist theo chi phí; không cache mọi lớp chỉ vì đã đặt tên. Input snapshot và chính sách đọc nhất quán vẫn cần riêng.

### 11.2. Hợp đồng hàm nên nói rõ kiểu vào/ra

Có thể đóng gói hàm dựng expression hoặc hàm DataFrame:

```python
def paid_on_date(df, date_text):
    required_day = F.lit(date_text).cast("date")
    return df.filter(
        (F.col("route") == "accepted")
        & (F.col("order_date") == required_day)
        & (F.col("status_norm") == F.lit("paid"))
    )
```

Hàm minh họa nhận DataFrame đã có route và các cột typed. Nó không tự parse raw hoặc kiểm tra mọi cột nguồn.

date_text là tham số do chương trình kiểm soát theo định dạng hợp đồng; trong thư viện thật phải xác minh tham số đầu vào và hành vi lỗi. Đừng dùng một cast fail-fast cho tham số ngoài chưa được xác thực rồi đổ lỗi cho dữ liệu nguồn.

Trả DataFrame cho phép nơi gọi quyết định action/ghi dữ liệu. Nếu hàm thực hiện action hoặc side effect, nên nêu rõ trong tên/hợp đồng để không tạo các lần quét ngầm khó theo dõi.

### 11.3. Lưu cả schema và chính sách chuyển đổi

Một run nên truy được:

- Snapshot/cutoff và định danh nguồn.
- Revision logic và phiên bản chính sách chuẩn hóa.
- Spark version/cấu hình liên quan như ANSI và timezone.
- Schema raw/typed/output.
- Route/reason counts và các kiểm tra tính đúng.
- Vị trí raw/quarantine/output theo quyền truy cập.
- Kết quả ghi/commit và publication nếu có.

Nếu đổi quy tắc quantity cho phép phần lẻ hoặc đổi format ngày, đó là thay đổi ngữ nghĩa. Không so count trước/sau rồi giải thích hoàn toàn bằng “dữ liệu hôm nay khác”.

### 11.4. Reason đầu tiên khác danh sách mọi vấn đề

Với primary reason, một dòng được đếm vào đúng một nhóm. Nếu thêm các flag độc lập như qty_missing và date_invalid, một dòng có thể có nhiều flag.

Có thể báo cả:

```text
Rejected rows: số dòng bị loại duy nhất
Issue occurrences: tổng số lần xuất hiện các flag
Primary reason distribution: phân bố lý do ưu tiên
```

Không cộng tổng từng flag rồi gọi đó là số rejected rows nếu các lỗi có thể chồng nhau.

Việc chọn reason ưu tiên phải ổn định hoặc có version để lịch sử còn so được. Một thay đổi thứ tự when có thể thay phân bố reason dù dữ liệu và số dòng lỗi không đổi.

### 11.5. Coalesce là quyết định về nghĩa, không chỉ cú pháp

F.coalesce không NULL thành giá trị mặc định chỉ khi hợp đồng cho phép. Trong fixture, region missing thành unknown là có chủ đích.

Nếu unit_price NULL và coalesce thành 0, line_amount có thể thành 0 khiến tổng giảm âm thầm. Nếu date NULL thành ngày hiện tại, input lỗi có thể lọt vào báo cáo của ngày chạy.

Giá trị mặc định cần có lý do, cờ provenance khi phù hợp và tiêu chí đối soát. Đừng áp dụng fillna cho toàn bộ DataFrame với một chính sách chung thiếu phân biệt.

### 11.6. So sánh null-safe khi mục tiêu thật sự cần

Nếu cần so hai giá trị và muốn “cả hai missing” được xem như bằng nhau, dùng eqNullSafe theo hợp đồng:

```python
same_status = F.col("status_a").eqNullSafe(F.col("status_b"))
```

Hai cột trong đoạn này là ví dụ độc lập, chưa được định nghĩa trong fixture.

eqNullSafe không đồng nghĩa “missing là giá trị hợp lệ nghiệp vụ”; nó chỉ định nghĩa phép so sánh. [API eqNullSafe](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.Column.eqNullSafe.html).

Để kiểm tra một trường bắt buộc, isNull vẫn là điều kiện rõ hơn so với nghĩ rằng null-safe equality tự sửa chất lượng.

## 12. Hiệu năng và thời điểm phát hiện lỗi

### 12.1. Built-in expressions giúp kế hoạch rõ

filter, select, arithmetic, when, trim và các phép cast theo cột cho engine thấy phép toán cần thực hiện. Không cần chuyển sang RDD hoặc Python UDF chỉ để so sánh số lượng, chuẩn hóa status hay nhân hai cột.

Điều đó không bảo đảm mọi biểu thức rẻ. Regex phức tạp, parse nhiều cột hoặc kế hoạch quá lớn vẫn cần đo. Chỉ tối ưu sau khi hiểu ngữ nghĩa và metric cần giữ.

Cùng logic có thể được viết bằng SQL expressions hoặc Column DSL. Chọn cách đội đọc/review tốt, tránh chuyển qua lại nhiều lớp không cần thiết.

### 12.2. Predicate pushdown không chỉ phụ thuộc việc có filter

Nếu nguồn lưu quantity là chuỗi, filter sau cast có thể không được áp dụng ở cùng tầng như filter trên cột số đã được lưu chuẩn. Một hàm bọc quanh cột partition cũng có thể ảnh hưởng khả năng pruning/pushdown theo nguồn.

Cách làm có căn cứ:

1. Giữ điều kiện phạm vi nguồn theo kiểu/partition được hỗ trợ.
2. Xây biểu thức chuẩn hóa theo hợp đồng.
3. Xem plan và metric scan thực tế.
4. Xác minh output/quality scope không bị thay đổi để đổi lấy tốc độ.

Không đẩy một filter ngày lên trước quality chỉ để quét ít hơn nếu metric lỗi được định nghĩa trên toàn snapshot, trừ khi chủ động thay scope và ghi nhận.

### 12.3. Xem kế hoạch nhưng vẫn phải tạo nhu cầu kiểm tra dữ liệu

```python
accepted.explain(mode="formatted")
```

explain giúp xem scan/filter/project và các biểu thức liên quan; nó không chứng minh mọi giá trị đã được chuyển kiểu thành công hoặc output đã ghi. [API explain](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

Các transformation thường dựng kế hoạch; runtime có thể chỉ đánh giá những biểu thức cần cho action. Do đó, kiểm tra một cột tính phải có action thực sự dùng giá trị đó.

Không thêm collect toàn bộ dữ liệu để ép đánh giá. Dùng aggregate/violation query phù hợp với phạm vi kiểm tra.

### 12.4. Không biến lỗi kiểu thành lỗi dữ liệu vô danh

Nếu source–target cast không được hỗ trợ hoặc tên cột sai, đó có thể là lỗi code/schema cần sửa, không phải một dòng dữ liệu xấu để đưa NULL rồi tiếp tục.

Nếu một giá trị có format sai trong một nguồn được phép có lỗi, đó có thể là lỗi dữ liệu có thể phân tuyến theo chính sách.

Phân biệt:

```text
Lỗi hợp đồng code/schema:
  Dừng hoặc xử lý theo quy trình thay schema/code

Lỗi giá trị đã nằm trong chính sách tiếp nhận:
  Giữ raw + reason, quarantine/đếm theo tiêu chí

Lỗi hạ tầng/runtime:
  Giữ exception + context, không giả làm missing field
```

Một try_cast không phải try/except cho mọi vấn đề của pipeline.

## 13. Bài tập thực hành

Dùng dữ kiện trong bài. Các trường hợp bổ sung ở bài 5 là độc lập; không cộng thêm chúng vào 15 dòng gốc trừ khi đề yêu cầu.

### Bài 1 — Sửa biểu thức Column

Chỉ ra lỗi và viết lại ý định sau bằng Column DSL:

```python
# quantity nằm trong 1..10000 và status paid
# bad = typed.filter(
#     F.col("quantity") >= 1 and F.col("quantity") <= 10000
#     and F.col("status_norm") == "paid"
# )

# Tạo literal có nội dung "paid"
# value = F.col("paid")
```

Giải thích F.col("status_norm") khác F.lit("status_norm"). Nếu muốn gán nhãn bulk cho quantity≥10 và standard cho phần còn lại hợp lệ, dùng cấu trúc nào?

### Bài 2 — NULL và phủ định

Với bốn giá trị status_norm: paid, cancelled, NULL và chuỗi rỗng chưa chuẩn hóa:

1. Giá trị nào được giữ bởi status_norm != "paid"?
2. Giá trị nào được giữ bởi ~(status_norm == "paid")?
3. Viết điều kiện giữ mọi dòng không paid, kể cả NULL.
4. Sau blank_to_null, chuỗi rỗng thay đổi kết quả lọc ra sao?

Nêu vì sao dùng == None không thay thế isNull một cách đúng nghĩa trong Column expression.

### Bài 3 — Theo dõi chuẩn hóa và reason

Với 15 dòng gốc, xác định item_code/status_norm/region_norm của dòng 1, 10, 11 và 12. Gán route và primary reason cho mọi dòng.

Vì sao row_id=13 không nên được tự đổi quantity thành 1 hoặc 15? Vì sao row_id=14 là lỗi range chứ không phải format?

### Bài 4 — Đối soát kết quả

Tính số accepted, quarantine, excluded_date và excluded_status. Chứng minh tổng bằng input.

Tính tổng quantity và line_amount accepted, cùng số tiền theo region_norm. Nếu lọc bỏ region NULL trước khi gắn unknown, dòng nào mất và tổng sẽ thay đổi thế nào?

### Bài 5 — Parse được chưa chắc hợp lệ

Xét riêng từng input quantity hoặc price mới:

- quantity_text="2147483648".
- quantity_text="-2".
- quantity_text="1.5".
- unit_price_text="12.345".
- unit_price_text="1000000.01".
- unit_price_text="10000000000.00".

Theo thứ tự quy tắc bài, input thuộc nhóm format, cast/miền biểu diễn hay business range? Vì sao regex đúng không đủ bảo đảm INT/DECIMAL chứa được giá trị?

Không cần chạy cast trực tiếp gây lỗi; giải bằng miền kiểu và hợp đồng.

### Bài 6 — Ngày và thời gian

Vì sao "2026-02-30" qua date_pattern nhưng vẫn bị DATE_PARSE? "04/05/2026" cần thông tin gì trước khi chuyển kiểu?

Nếu nguồn chuyển từ date sang timestamp UTC, cần thêm những quyết định nào để lọc ngày nghiệp vụ? Viết hình dạng điều kiện khoảng [start,end) và giải thích vì sao không dùng between với end là đầu ngày kế tiếp.

### Bài 7 — Lý do lỗi và hành vi runtime

Một người đề nghị:

1. try_cast tất cả số.
2. fill NULL bằng 0.
3. filter status paid.
4. Ghi bảng và báo không còn lỗi cast.

Đánh giá thiết kế này so với mục tiêu giữ bằng chứng lỗi. Nêu cách phân biệt missing/format/cast/range, và vì sao count thành công chưa chứng minh cột tính line_amount đã được đánh giá.

Một dòng vừa missing quantity vừa sai date có bao nhiêu primary reason theo code bài? Điều đó có chứng minh dòng chỉ có một vấn đề không?

### Bài 8 — Thiết kế hàm và kiểm tra đầu ra

Mô tả cách đóng gói pipeline raw→normalized→typed→classified→routed→accepted để:

- Giữ raw/provenance.
- Công bố schema kiểu số/ngày rõ.
- Có reason/route bao phủ mọi dòng.
- Tính số tiền bằng decimal theo miền quy định.
- Thu metric chất lượng và đối soát.
- Chỉ publication sau điều kiện phù hợp.

Nêu chỗ nào là transformation, chỗ nào cần action, và bằng chứng cần có trước khi nói một thay đổi biểu thức đã tối ưu thành công.

## 14. Hướng dẫn tự đối chiếu

### Bài 1

Dùng toán tử Column và ngoặc từng điều kiện:

```python
good = typed.filter(
    (F.col("quantity") >= 1)
    & (F.col("quantity") <= 10000)
    & (F.col("status_norm") == F.lit("paid"))
)

value = F.lit("paid")

band = (
    F.when(F.col("quantity") >= 10, F.lit("bulk"))
    .otherwise(F.lit("standard"))
)
```

band chỉ phù hợp trên tập quantity đã được xác nhận hợp lệ; nếu dùng trên mọi typed row, cần nhánh xử lý invalid/NULL riêng.

F.col tham chiếu tên cột; F.lit tạo giá trị hằng. Python and cố chuyển Column thành boolean cục bộ nên không là cách ghép điều kiện theo dòng.

### Bài 2

Trước chuẩn hóa, cả != "paid" và phủ định == "paid" giữ cancelled và chuỗi rỗng, không giữ paid hoặc NULL.

Điều kiện giữ cả NULL:

```python
condition = (
    (F.col("status_norm") != "paid")
    | F.col("status_norm").isNull()
)
```

Sau chuẩn hóa chuỗi rỗng thành NULL, nó cũng không được giữ bởi hai phép so/phủ định đơn thuần; điều kiện có isNull sẽ giữ nó nếu đó là chính sách mong muốn.

== None mang ngữ nghĩa so với NULL theo biểu thức, không kiểm tra missing như isNull. Phủ định unknown vẫn là unknown.

### Bài 3

Các giá trị chuẩn hóa tiêu biểu:

| row_id | item_code | status_norm | region_norm | quantity_text |
|---:|---|---|---|---|
| 1 | SKU-01 | paid | north | 2 |
| 10 | SKU-10 | NULL | unknown | 2 |
| 11 | SKU-11 | paid | north | NULL |
| 12 | SKU-12 | paid | unknown | 2 |

Phân tuyến đầy đủ:

```text
accepted:        1, 2, 12  (quality_reason=OK)
excluded_status: 8         (OK)
excluded_date:   9         (OK)

quarantine:
3  QTY_FORMAT
4  QTY_MISSING
5  QTY_RANGE
6  PRICE_FORMAT
7  DATE_PARSE
10 STATUS_MISSING
11 QTY_MISSING
13 QTY_FORMAT
14 QTY_RANGE
15 PRICE_RANGE
```

"1.5" bị hợp đồng số lượng nguyên từ chối. Chuyển thành 1 là cắt nghĩa; xóa dấu chấm thành 15 là đổi giá trị khác. Không có quy tắc cho phép.

"1000000" là chuỗi số nguyên và vừa INT, nhưng vượt 10000 nên QTY_RANGE.

### Bài 4

```text
accepted = 3
quarantine = 10
excluded_date = 1
excluded_status = 1
Tổng = 3 + 10 + 1 + 1 = 15

Quantity accepted = 14
Amount accepted = 57.20

north   = 25.00
south   = 32.00
unknown =  0.20
```

Nếu loại region NULL trước unknown, row_id=12 bị mất khỏi accepted; row_id=10 cũng có region NULL nhưng vốn là quarantine do status thiếu. Việc lọc sớm có thể làm mất cả bằng chứng lỗi của dòng 10 tùy vị trí đặt filter.

Riêng tổng accepted sẽ còn 57.00, hai dòng thay vì ba. Đó là thay đổi hợp đồng, không phải chỉ làm sạch chuỗi.

### Bài 5

| Input độc lập | Kết quả theo chính sách |
|---|---|
| quantity="2147483648" | Format số nguyên đúng, vượt INT; QTY_CAST khi try_cast ra NULL |
| quantity="-2" | Parse được, QTY_RANGE |
| quantity="1.5" | QTY_FORMAT |
| price="12.345" | PRICE_FORMAT vì quá hai chữ số lẻ |
| price="1000000.01" | Vừa DECIMAL(12,2), nhưng PRICE_RANGE |
| price="10000000000.00" | Format đúng, cần 11 chữ số phần nguyên, không vừa DECIMAL(12,2); PRICE_CAST |

INT có miền biểu diễn cố định. DECIMAL(12,2) có tổng precision 12 với scale 2, còn 10 chữ số phần nguyên. Regex chỉ xét hình dạng, không bảo đảm miền kiểu hoặc miền nghiệp vụ.

Không chấp nhận 12.345 chỉ vì cast scale 2 có thể tạo một số đã làm tròn; chính sách yêu cầu từ chối dư scale.

### Bài 6

date_pattern chỉ kiểm tra bốn–hai–hai chữ số và dấu gạch nối. Tháng 2 không có ngày 30 nên cần parser theo lịch.

04/05/2026 cần hợp đồng dd/MM hay MM/dd và các quy tắc nguồn liên quan. Không chọn tùy tiện cách parse đầu tiên thành công.

Với timestamp UTC cần xác định kiểu timestamp, cách parse offset/timezone, timezone ngày nghiệp vụ và ranh giới đầu/cuối ngày đúng ngữ nghĩa. Hình dạng điều kiện:

```python
condition = (
    (F.col("event_ts") >= start_ts)
    & (F.col("event_ts") < end_ts)
)
```

start_ts/end_ts phải được xây đúng, chưa được định nghĩa trong snippet. between bao gồm end, nên nếu end là đầu ngày sau sẽ đưa mốc đó vào cả ngày hiện tại và có thể gây chồng phạm vi.

### Bài 7

Thiết kế fill 0 trộn input thiếu với format/cast thất bại; sau đó có thể tạo số tiền 0 trông hợp lệ và làm mất khả năng giải thích. Lọc status sớm còn đổi phạm vi metric chất lượng so với hợp đồng kiểm tra toàn snapshot.

Giữ raw/text, kiểm tra missing, format, parse output và business range riêng; dùng primary reason hoặc flags với version chính sách. Giá trị NULL sau try_cast chưa chứng minh nguồn thiếu.

count có thể chỉ cần số dòng và không đánh giá cột tính không ảnh hưởng count. Cần metric/action tham chiếu line_amount hoặc kiểm tra giá trị phù hợp; không dùng collect toàn bộ để ép đánh giá.

Một dòng có hai vấn đề vẫn có một primary reason theo nhánh đầu tiên match trong code. Muốn biết mọi vấn đề phải giữ flags/reason list bổ sung; một reason không chứng minh chỉ có một lỗi.

### Bài 8

Một thiết kế phù hợp:

1. Đọc raw theo schema và snapshot có thể truy nguyên.
2. Chuẩn hóa chuỗi theo chính sách đã xác nhận, giữ raw.
3. Parse bằng API hỗ trợ, giữ text/raw và flags.
4. Gắn reason theo thứ tự có version; route rõ giữa quarantine/excluded/accepted.
5. Tính decimal với miền đầu vào/đầu ra đã xác định.
6. Dùng action aggregate/violation query để lấy metric theo scope.
7. Đối soát input=quarantine+excluded+accepted, kiểm tra output key/type/range.
8. Ghi dữ liệu bằng cơ chế storage/commit phù hợp rồi quyết định publication theo tiêu chí.
9. Lưu metric, revision/config/input references và bằng chứng lỗi theo quyền.

select/withColumn/filter dựng transformation/kế hoạch. show/collect/count hoặc thao tác ghi là các điểm action cần được nhận diện. explain xem kế hoạch, không thay kiểm tra dữ liệu.

Một tối ưu cần input/action tương đương, metric thời gian/tài nguyên có phạm vi rõ và kết quả/quality scope giữ đúng. Giảm count vì đã lọc mất dòng lỗi hoặc region missing không phải tối ưu hợp lệ.

## 15. Phạm vi của ví dụ

Các số liệu, quy tắc và code là fixture học tập tự chứa. Code chưa được thực thi trên cluster thật trong quá trình viết.

Khi triển khai, kiểm tra phiên bản API, cấu hình ANSI/timezone, schema nguồn và hợp đồng dữ liệu. Kết quả cast thành công chỉ xác minh một lớp biểu diễn; giá trị đúng nghiệp vụ, output đầy đủ và publication vẫn cần các điều kiện được định nghĩa riêng.
