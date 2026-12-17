# Lựa chọn hàm tích hợp, UDF và vectorized UDF

Một phép chuẩn hóa chuỗi có thể viết bằng hàm Spark có sẵn, một Python function được bọc thành UDF hoặc một Pandas UDF nhận cả Series. Ba cách có thể cho cùng kết quả trên vài dòng nhưng khác đáng kể về đường thực thi, khả năng tối ưu, phụ thuộc và cách xử lý null. Bọc một hàm bằng decorator không tự biến thuật toán thành phù hợp với dữ liệu phân tán.

Lựa chọn nên bắt đầu từ hợp đồng đầu vào/đầu ra và khả năng biểu đạt của engine. Nếu hàm tích hợp diễn đạt rõ nghiệp vụ, đó thường là điểm khởi đầu thuận lợi. Khi thật sự cần thư viện hoặc thuật toán ngoài, chọn dạng UDF theo hình dạng dữ liệu, kiểm chứng tính đúng rồi đo chi phí trong pipeline thực tế.

Bài học thuộc chương **Xử lý bằng Spark** của module **DATA_ENGINEERING**. Nội dung phục vụ thiết kế luồng biến đổi theo lô trong warehouse/lakehouse, kiểm soát chất lượng và vận hành DataOps. Một hàm được gọi trong model hoặc ứng dụng có thể ảnh hưởng nhiều partition, Python worker và bước downstream; cần giữ phiên bản, cấu hình và phạm vi kiểm tra của đúng lần chạy.

Sau bài học, người học có thể:

- Phân biệt biểu thức tích hợp, scalar Python UDF, Arrow-optimized Python UDF và Pandas UDF.
- Chọn API theo quan hệ đầu vào/đầu ra, không chỉ theo từ “vectorized”.
- Viết cùng một quy tắc với null, kiểu và biên chuỗi được xác định rõ.
- Nhận diện lỗi do batch boundary, return type, predicate guard và tác dụng phụ.
- Thiết kế phép so đúng dữ liệu và benchmark buộc hàm cần đo thực sự được thực thi.

> Tất cả code, dữ liệu, kế hoạch, lệnh và kết quả trong bài là minh họa học tập, chưa được thực thi. Ví dụ dùng PySpark cổ điển và tài liệu Spark 3.5.6 để cố định ngữ cảnh, không phải khuyến nghị phiên bản mới nhất. Bài không cài Python/Pandas/PyArrow, không chạy Spark và không đo hiệu năng thực tế. Các API/kiểu Arrow được hỗ trợ cần được đối chiếu với đúng runtime, phiên bản thư viện và dịch vụ triển khai.

## 1. Các lựa chọn không nằm trên một thang “chậm đến nhanh” cố định

| Lựa chọn | Hàm nhận gì về mặt lập trình? | Đường tính toán chính trong ví dụ | Khi đáng xem xét |
|---|---|---|---|
| Hàm tích hợp / biểu thức Column | Cột và biểu thức Spark | Engine thực thi biểu thức Spark | Logic có thể diễn đạt rõ bằng các operator/hàm sẵn có |
| Scalar Python UDF thông thường | Giá trị Python của một dòng ở mỗi lần gọi hàm | Python worker, cùng chuyển đổi dữ liệu giữa runtime | Logic Python không tiện biểu đạt native, khối lượng/chi phí phù hợp |
| Arrow-optimized scalar Python UDF | Vẫn là các giá trị scalar cho hàm Python | Truyền dữ liệu qua Arrow, hàm vẫn có giao diện theo dòng | Cần giữ logic scalar Python và kiểm tra lợi ích đường truyền Arrow |
| Scalar Pandas UDF | Pandas Series theo batch | Python/Pandas với chuyển dữ liệu Arrow | Thuật toán/thư viện xử lý batch có lợi và giữ mapping dòng đúng |
| Scalar iterator Pandas UDF | Iterator các Series/batch | Python, có phạm vi khởi tạo dùng lại qua iterator | Cần xử lý nhiều batch với một trạng thái khởi tạo phù hợp |
| API grouped/map Pandas | Nhóm hoặc iterator DataFrame theo API cụ thể | Python/Pandas, có thể đổi số dòng | Bài toán thực sự cần hình dạng nhóm hoặc biến đổi bảng |

“UDF” là tên chung cho hàm do người dùng định nghĩa, có thể có nhiều ngôn ngữ và kiểu thực thi. Trong bài, “Python UDF thông thường” chỉ scalar Python UDF ở ví dụ, không đại diện mọi JVM UDF, UDTF hay UDAF. Một UDF Scala/Java có đường biên runtime khác Python, nhưng nội dung tùy chỉnh của nó vẫn không mặc nhiên được optimizer hiểu như một biểu thức SQL tích hợp.

Arrow là một cách biểu diễn/truyền dữ liệu dạng cột. Nó không tự biến mọi vòng lặp Python thành một kernel vector hóa, không đổi hạt dữ liệu theo ý nghiệp vụ và không cung cấp một lời hứa tốc độ chung cho mọi hàm.

## 2. Bắt đầu bằng hàm tích hợp khi hợp đồng có thể diễn đạt rõ

### 2.1 Viết bằng Python không đồng nghĩa chạy Python cho từng dòng

Đoạn sau là mã PySpark nhưng xây biểu thức Spark, chưa thực thi:

```python
from pyspark.sql import functions as F

native_result = df.select(
    "order_id",
    F.upper(F.trim(F.col("raw_code"))).alias("normalized_code"),
)
```

F.upper và F.trim tạo những operator mà engine biết. Hàm Python của API được gọi tại phía xây kế hoạch để mô tả công việc; không phải một callback Python tùy ý nhận từng giá trị dữ liệu của toàn bộ cột. SQL tương đương có thể là một cách diễn đạt khác của cùng loại biểu thức.

Catalog hàm [Built-in Functions](https://spark.apache.org/docs/3.5.6/sql-ref-functions-builtin.html) là nơi đối chiếu semantics của các hàm chuỗi, số, ngày, array/map, điều kiện và aggregate. “Có hàm tương tự” chưa đủ: cần kiểm tra null, regex, kiểu, timezone và rounding phù hợp hợp đồng.

### 2.2 Engine thấy cấu trúc biểu thức

Khi logic được biểu diễn qua các operator được hỗ trợ, optimizer có nhiều thông tin hơn về cấu trúc, phụ thuộc cột và một số phép biến đổi kế hoạch hợp lệ. Một chuỗi when/trim/upper vẫn có thể được review như những biểu thức riêng, thay vì chỉ thấy một tên hàm Python và return type.

Điều đó không có nghĩa mọi built-in đều rẻ, luôn có codegen hoặc luôn đẩy xuống nguồn. Một regex quá phức tạp, một sort lớn hay một aggregate có shuffle vẫn có thể là nút thắt. Cần đo kế hoạch và lượng dữ liệu thật, không lấy chữ “native” làm thay benchmark.

Ngược lại, có UDF không đồng nghĩa toàn bộ query mất mọi tối ưu. Engine vẫn có thể tối ưu những phần khác của kế hoạch khi hợp lệ, nhưng không tự suy đầy đủ phép toán bên trong một hàm Python tùy ý để biến nó thành operator tương đương.

### 2.3 Hình dạng bài toán có thể cần đổi trước khi chọn UDF

Một bảng mã ánh xạ hàng nghìn key thường là dữ liệu có thể join, không nhất thiết cần nhét vào dictionary trong UDF. Một phép tính theo nhóm có thể là aggregate/window native. Một thao tác trên array có thể dùng higher-order functions mà vẫn giữ hạt parent.

Lambda viết trong transform/filter của DataFrame array API tạo biểu thức Column theo khả năng API; nó không tự là một scalar Python UDF chạy từng phần tử trong Python worker. Tuy nhiên, không được gọi một thư viện Python bất kỳ bên trong lambda đó rồi mong engine hỗ trợ nó như native.

Ưu tiên một biểu diễn phù hợp hạt và dữ liệu. Nếu native expression trở nên khó hiểu, có thể đóng gói nó trong một hàm Python trả Column để dùng lại; đó vẫn khác với bọc logic scalar bằng F.udf.

## 3. Fixture S121: chuẩn hóa mã theo một hợp đồng duy nhất

### 3.1 Dữ kiện đầu vào

Snapshot học tập **S121** có tám đơn, mỗi order_id là duy nhất và không null. Raw_code có kiểu String nullable; net_amount là Long không null, không âm theo đơn vị **training_amount_unit**, không phải tiền tệ thực. Không có thuế, hoàn tiền hay dữ liệu hạch toán trong bài.

| Order | `raw_code` biểu diễn bằng dấu nháy/escape | Net |
|---|---|---:|
| O1601 | `" vn-01 "` | 100 |
| O1602 | `"US-02"` | 60 |
| O1603 | `null` | 40 |
| O1604 | `"  "` | 20 |
| O1605 | `"vn_03"` | 30 |
| O1606 | `"vn-01"` | 50 |
| O1607 | `"VN-01\n"` | 10 |
| O1608 | `"de-04"` | 90 |

Ở O1607, `\n` trong bảng biểu thị một ký tự newline thực ở cuối giá trị, không phải hai ký tự backslash và n. Khi tạo rows Python ở phần code, chuỗi `"VN-01\n"` có chính ký tự newline đó. Tập đầu vào luôn giữ tám dòng và tổng net **400** khi chỉ thêm cột chuẩn hóa.

### 3.2 Hợp đồng hàm phiên bản N121

1. Input là String hoặc null theo schema nguồn; không tự chuyển int/object tùy ý thành String.
2. Chỉ bỏ ký tự space ASCII U+0020 ở hai đầu. Không bỏ tab, newline, non-breaking space hoặc whitespace khác.
3. Sau bước đó, chuỗi phải khớp **toàn bộ** mẫu hai chữ cái ASCII, dấu gạch ngang và hai chữ số ASCII: `[A-Za-z]{2}-[0-9]{2}`.
4. Nếu khớp, đổi hai chữ cái thành uppercase và trả mã chuẩn.
5. Nếu input null, sau trim rỗng hoặc không đạt mẫu, trả null; nguyên nhân cần được giữ ở cột chất lượng riêng.
6. Hàm không lọc, nhân dòng, gọi network hoặc thay đổi giá trị net_amount.

Chính sách ASCII được chọn để ba implementation có ngữ nghĩa dễ kiểm tra qua runtime regex khác nhau. Đây không phải quy tắc chuẩn hóa mã cho mọi ngôn ngữ. Một hệ thống cần Unicode/case folding rộng hơn phải định nghĩa và kiểm thử riêng.

### 3.3 Oracle theo từng order

| Order | Normalized code | Chất lượng mã |
|---|---|---|
| O1601 | VN-01 | VALID |
| O1602 | US-02 | VALID |
| O1603 | null | MISSING |
| O1604 | null | BLANK |
| O1605 | null | MALFORMED |
| O1606 | VN-01 | VALID |
| O1607 | null | MALFORMED |
| O1608 | DE-04 | VALID |

Có bốn mã hợp lệ, ba mã chuẩn distinct, một MISSING, một BLANK và hai MALFORMED. Tập valid có net **300**; tập mã không đạt có net **100**. Nếu chỉ giữ valid để làm một output khác, cần ghi rõ phạm vi đó; bản thêm cột chuẩn hóa vẫn giữ tám đơn/net 400.

Tổng hợp trên tập valid:

| Mã chuẩn | Count order | Net |
|---|---:|---:|
| VN-01 | 2 | 150 |
| US-02 | 1 | 60 |
| DE-04 | 1 | 90 |

Code hợp lệ không đồng nghĩa order_id đã được kiểm tra duy nhất, hay bản ghi đạt mọi quy tắc nghiệp vụ khác. Trong S121 uniqueness order_id là dữ kiện; ứng dụng thật vẫn cần kiểm tra invariant riêng nếu hợp đồng đòi hỏi.

### 3.4 Tạo DataFrame có schema rõ

```python
# Minh họa, chưa thực thi.
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType,
)

schema = StructType([
    StructField("order_id", StringType(), False),
    StructField("raw_code", StringType(), True),
    StructField("net_amount", LongType(), False),
])

rows_s121 = [
    ("O1601", " vn-01 ", 100),
    ("O1602", "US-02", 60),
    ("O1603", None, 40),
    ("O1604", "  ", 20),
    ("O1605", "vn_03", 30),
    ("O1606", "vn-01", 50),
    ("O1607", "VN-01\n", 10),
    ("O1608", "de-04", 90),
]

source = spark.createDataFrame(rows_s121, schema=schema)
```

`spark` là session được runtime thử nghiệm cấp. Không có action hay output nào đã được chạy. False nullability của một fixture được tạo có schema không thay thế kiểm tra chất lượng hoặc constraint của một file/bảng đọc từ nguồn khác.
## 4. Implementation bằng biểu thức tích hợp

### 4.1 Đóng gói một hàm trả Column

```python
from pyspark.sql import functions as F


def normalized_code_expr(raw_column):
    trimmed = F.trim(raw_column)
    matches_contract = trimmed.rlike(r"\A[A-Za-z]{2}-[0-9]{2}\z")
    return (
        F.when(matches_contract, F.upper(trimmed))
        .otherwise(F.lit(None).cast("string"))
    )


native_candidate = source.withColumn(
    "normalized_code", normalized_code_expr(F.col("raw_code"))
)
```

Hàm normalized_code_expr là một hàm Python tổ chức code xây biểu thức. Nó không được bọc bằng udf và không nhận giá trị raw_code của từng order ở Python worker. Cách đóng gói này giúp tái sử dụng logic native mà vẫn giữ những operator trong kế hoạch.

Regex dùng cặp neo tuyệt đối của engine regex JVM trong ngữ cảnh Spark này: `\A` là đầu input, `\z` là cuối input. Không thay bằng một mẫu dùng `$` rồi giả định mọi regex engine đều xử lý newline cuối giống nhau. O1607 là ca được thêm để kiểm tra đúng yêu cầu khớp toàn chuỗi.

F.trim ở ngữ cảnh này được chọn cho space hai đầu theo hợp đồng N121. Nếu muốn bỏ các loại whitespace khác, đó là một hợp đồng rộng hơn; cần thay cả oracle lẫn mọi implementation. Dùng Python strip mặc định ở một bên và Spark trim ở bên kia có thể làm khác ngữ nghĩa mà một fixture đơn giản không thấy.

### 4.2 Giữ nguyên nhân chất lượng ngoài giá trị normalized

Giá trị null duy nhất không nói raw bị thiếu, rỗng hay sai mẫu. Có thể tạo một cột chất lượng bằng logic native dùng cùng quy tắc:

```python
trimmed_raw = F.trim(F.col("raw_code"))

native_candidate = native_candidate.withColumn(
    "code_quality",
    F.when(F.col("raw_code").isNull(), F.lit("MISSING"))
    .when(trimmed_raw == F.lit(""), F.lit("BLANK"))
    .when(F.col("normalized_code").isNull(), F.lit("MALFORMED"))
    .otherwise(F.lit("VALID")),
)
```

Giữ raw_code, order_id và snapshot/rule version ở lớp dữ liệu phù hợp giúp điều tra/reprocess. Không ghi raw không cần thiết vào log công khai; mã thật có thể có dữ liệu nhạy cảm cần quyền/retention tương ứng.

Implementation này là lựa chọn phù hợp để bắt đầu cho N121 vì công thức rõ và đã có những hàm cần dùng. Mục tiêu học ba cách không có nghĩa production cần chạy cả ba rồi chọn kết quả theo đa số. Khi đã xác minh một cách đáp ứng hợp đồng và mục tiêu vận hành, giữ một đường chính có chủ sở hữu và version rõ.

## 5. Scalar Python UDF: chọn khi cần logic Python riêng

### 5.1 Hàm Python thuần và khai báo return type

```python
import re
from pyspark.sql.types import StringType

CODE_PATTERN = re.compile(r"[A-Za-z]{2}-[0-9]{2}")


def normalize_ascii_code(value):
    if value is None:
        return None

    candidate = value.strip(" ")
    if CODE_PATTERN.fullmatch(candidate) is None:
        return None
    return candidate.upper()


normalize_code_scalar = F.udf(
    normalize_ascii_code,
    returnType=StringType(),
    useArrow=False,
)

scalar_candidate = source.withColumn(
    "normalized_code", normalize_code_scalar(F.col("raw_code"))
)
```

Hàm Python kiểm tra null ở bên trong và dùng fullmatch của regex Python, thay vì sao chép nguyên neo JVM vào một engine khác. `strip(" ")` chỉ bỏ ASCII space đã định. Không gọi `str(value)` cho mọi input vì việc đó có thể biến null hoặc một đối tượng sai kiểu thành một chuỗi có nghĩa không đúng nguồn.

`useArrow=False` được ghi tường minh để ví dụ này có mục tiêu so với đường scalar truyền thống của phiên bản đang xét. Nó không là khuyến nghị tắt Arrow cho mọi ứng dụng. ReturnType=StringType là hợp đồng mà dữ liệu trả về phải đáp ứng, không một lời hứa engine sẽ sửa mọi kiểu Python không khớp thành đúng.

API [udf](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.udf.html) mô tả khai báo và các giới hạn thực thi. Giữ phần test của hàm Python thuần và phần test qua Spark riêng: hàm thuần có thể trả đúng trong process driver nhưng serialize/type conversion/worker dependency vẫn cần được kiểm tra.

### 5.2 Chi phí không chỉ là dòng code trong hàm

Scalar Python UDF nhận các giá trị Python ở giao diện hàm theo dòng. Runtime còn phải xử lý truyền dữ liệu, biểu diễn giá trị, gọi hàm và đưa kết quả về engine. Hệ thống có thể batch hóa một số bước serialization, nên không nên nói chắc mỗi record tạo đúng một network message hoặc một tiến trình Python mới.

Với một phép trim/uppercase đơn giản, chi phí gọi/đổi runtime có thể chiếm tỷ trọng đáng kể. Với một thuật toán Python rất nặng, phần thuật toán có thể chi phối hơn. Cần xác định payload, kiểu dữ liệu, số cột và cách hàm được dùng trong query trước khi ước lượng.

Nếu UDF gọi một thư viện độc quyền hoặc một thuật toán phức tạp chưa có native equivalent dễ kiểm tra, nó có thể là lựa chọn hợp lý dù có chi phí. Ghi rõ lý do chọn và cách kiểm tra, thay vì cấm mọi UDF hoặc dùng UDF cho mọi biểu thức quen thuộc.

### 5.3 Không dựa vào WHEN hoặc filter làm guard duy nhất

Giả sử một hàm Python gọi len(value) và lỗi trên None. Bọc lời gọi bằng `when(raw_code.isNotNull(), unsafe_udf(raw_code))` không phải một bảo đảm tổng quát rằng UDF không bao giờ nhận null. Tối ưu và cách đánh giá UDF có những giới hạn short-circuit được API nêu.

Hàm cần chịu được mọi giá trị thuộc miền input đã khai báo, hoặc có đường lỗi rõ ở bên trong cho ca không hợp lệ. Cùng nguyên tắc với chia cho 0, parse chuỗi sai hoặc index mảng: đừng dựa vào một predicate ngoài hàm để bảo đảm Python callback không thấy ca nguy hiểm.

Điều đó không có nghĩa bỏ mọi native filter trước UDF. Một filter theo partition/date nghiệp vụ có thể giảm dữ liệu phải đọc/xử lý nếu kế hoạch hợp lệ; nhưng nó không thay hợp đồng null/type của chính hàm và phải được xem qua physical plan.

## 6. Arrow-optimized Python UDF không phải Pandas UDF

### 6.1 Giữ cùng hàm scalar, đổi đường truyền

```python
normalize_code_arrow_scalar = F.udf(
    normalize_ascii_code,
    returnType=StringType(),
    useArrow=True,
)

arrow_scalar_candidate = source.withColumn(
    "normalized_code",
    normalize_code_arrow_scalar(F.col("raw_code")),
)
```

Hàm normalize_ascii_code vẫn nhận một value, không tự nhận pd.Series. Arrow hỗ trợ biểu diễn/truyền dữ liệu theo batch ở đường tương ứng. Để dùng được, runtime phải có dependency và kiểu được hỗ trợ; kiểm tra warning và plan thực tế, không chỉ nhìn tham số useArrow=True.

Một config của session có thể ảnh hưởng khi UDF không chỉ định useArrow theo cơ chế phiên bản, nhưng hai ví dụ bài đặt cờ trực tiếp để ý đồ rõ. Không mặc định config tối ưu toPandas cũng là config bật mọi Arrow scalar UDF hoặc ngược lại.

Hướng dẫn [Apache Arrow in PySpark](https://spark.apache.org/docs/3.5.6/api/python/user_guide/sql/arrow_pandas.html) phân biệt Arrow Python UDF với Pandas UDF. Đường chuyển đổi kiểu có thể khác scalar truyền thống; vì vậy bật Arrow là một thay đổi cần đối chiếu giá trị/kiểu/null, không chỉ một công tắc performance được miễn kiểm thử.

### 6.2 Tên “batch” không nói thuật toán vector hóa

Nếu hàm scalar vẫn gọi một thư viện Python cho từng value, Arrow không tự gom những lời gọi đó thành một phép NumPy/Pandas xử lý cả vector. Nó có thể cải thiện một phần overhead, nhưng phần logic Python vẫn theo giao diện scalar.

Ngược lại, một Pandas UDF nhận Series nhưng bên trong chỉ gọi `Series.apply` với một callback Python tốn kém mỗi phần tử cũng chưa chắc tận dụng một kernel vector hóa nhanh. `numpy.vectorize` cũng không là một cam kết phép tính đã thoát vòng Python. Cần xem implementation/thư viện thực, đo cùng hợp đồng và tránh suy tốc độ từ tên API.

Không chọn đường Arrow chỉ để ép một return type sai thành một kiểu nhìn có vẻ hợp lệ. Nếu hàm khai báo String nhưng đôi lúc trả dict/int, sửa hợp đồng hoặc implementation; đừng dựa vào type coercion khác nhau giữa runtime để giữ lỗi ẩn.

## 7. Scalar Pandas UDF: hợp đồng Series vào, Series ra

### 7.1 Viết phép chuẩn hóa theo batch

Ví dụ cần Pandas/PyArrow tương thích ở những runtime liên quan; chưa import/cài/chạy thực tế:

```python
import pandas as pd


@F.pandas_udf(returnType=StringType())
def normalize_code_pandas(values: pd.Series) -> pd.Series:
    cleaned = values.astype("string").str.strip(" ")
    valid = cleaned.str.fullmatch(r"[A-Za-z]{2}-[0-9]{2}", na=False)
    upper = cleaned.str.upper()
    return upper.astype(object).where(valid, other=None)


pandas_candidate = source.withColumn(
    "normalized_code", normalize_code_pandas(F.col("raw_code"))
)
```

Input Series gồm nhiều giá trị của các batch trong partition được runtime chia, không phải mặc định toàn cột của application. Dạng Series-to-Series này phải trả kết quả tương ứng một-một với input của nó. Không tự drop những dòng invalid ra khỏi Series trả về: N121 yêu cầu giữ order và biểu diễn normalized null cho dòng không đạt.

Lựa chọn dtype string của Pandas giúp xử lý null trong các phép `.str`; mask cuối đưa các vị trí không hợp lệ về missing value thích hợp cho output String. Dtype/Arrow conversion vẫn cần kiểm thử trên bộ Pandas/PyArrow/Spark đã chọn. Không chuyển cả Series sang kiểu str thường một cách tùy ý rồi làm None thành chuỗi literal `"None"`/`"nan"`.

API [pandas_udf](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.pandas_udf.html) mô tả các dạng hàm, type hint và hợp đồng kiểu/chiều dài. Decorator chỉ khai báo giao thức; hàm vẫn phải trả đúng kiểu, thứ tự tương ứng và số lượng giá trị mà dạng UDF yêu cầu.

### 7.2 Không tự sắp xếp hoặc reset quan hệ dòng

Nếu một scalar Pandas UDF sort Series input theo value rồi trả Series đã sort, số dòng có thể vẫn bằng nhưng kết quả được ghép về các order sai vị trí. Nó không có quyền thay thứ tự logic của mapping scalar một-một chỉ vì một batch là một Series.

Tránh dựa vào index pandas như một khóa nghiệp vụ tự có từ Spark. Nếu cần sắp/gộp theo order_id, dùng một API và schema/hạt thích hợp hoặc phép tính Spark tương ứng. Một normalized column không được tự dịch vị trí so với các cột còn lại của DataFrame.

Trong S121, O1601 và O1606 cùng VN-01 không cho phép collapse hai hàng thành một. Muốn mart theo normalized_code là một bước aggregate riêng, giữ cả count 2 và net 150 của VN-01.

### 7.3 Hiệu quả batch cần thuật toán phù hợp

Pandas/NumPy hoặc một thư viện có API batch có thể giảm số callback và xử lý mảng hiệu quả trong một số workload. Tuy vậy, tạo mảng tạm, copy, chuyển dtype, encode chuỗi và quay lại Arrow cũng có chi phí.

Một UDF vài phép toán nhỏ trên số ít dòng có thể không đáng đường boundary thêm. Một model suy luận batch hoặc xử lý numeric được thư viện tối ưu có thể có lý do khác. Tính đúng và số đo của toàn pipeline mới quyết định, không phải một quy tắc “Pandas UDF luôn nhanh hơn scalar” hay “native luôn nhanh hơn mọi thuật toán ngoài”.
## 8. Batch không phải nhóm nghiệp vụ hay partition mới

### 8.1 Một partition có thể được chuyển thành nhiều batch

Một partition dữ liệu đi qua đường Arrow có thể được chia thành nhiều record batch. Batch size là một tham số truyền/xử lý dữ liệu, không phải số executor, số partition của cả query hoặc hạt nghiệp vụ.

Nếu có 25,000 dòng trong một partition và giới hạn minh họa 10,000 dòng/batch, có thể cần nhiều batch để xử lý phần dữ liệu đó. Không được suy mọi runtime luôn tạo đúng các batch 10,000/10,000/5,000 hoặc batch có cùng byte. Kiểu cột, đường API và cấu hình thực tế cần được xem khi quan sát.

Một batch với vài nghìn chuỗi lớn có thể tốn nhiều bộ nhớ hơn nhiều batch numeric nhỏ. Giới hạn số record không phải một quota byte hoặc bộ nhớ cứng cho Python worker/JVM. Output, mảng tạm và bản copy lúc chuyển đổi có thể tồn tại đồng thời với input.

Nếu giảm batch size, một phần áp lực bộ nhớ có thể giảm nhưng số lần chuyển/callback và overhead có thể tăng. Nếu tăng, lợi ích amortize overhead có thể đi kèm peak memory lớn hơn. Chọn theo kiểu dữ liệu và số đo, không lấy một con số chung áp cho mọi UDF.

### 8.2 Scalar function phải giữ kết quả khi ranh giới batch đổi

N121 được định nghĩa từng raw_code độc lập. Chia tám dòng thành một batch hay nhiều batch không được làm O1601 đổi kết quả hoặc O1607 trở thành hợp lệ. Batch chỉ là đơn vị vận chuyển/thực thi của dạng hàm, không là một phần input nghiệp vụ đã được quy tắc dùng.

Một lỗi phổ biến là tính `values - values.mean()` trong một scalar Series-to-Series UDF rồi gọi đó là chuẩn hóa theo mean toàn dataset hoặc theo customer. Nó chỉ dùng mean của batch nhận được, trừ khi API/hợp đồng khác đã cung cấp đúng nhóm cần thiết.

Xét ca numeric **M121** độc lập với S121:

```text
Giá trị theo thứ tự minh họa: 10, 20, 30, 40
Mean toàn tập: 25
Kết quả trừ mean toàn tập: -15, -5, 5, 15
```

Nếu runtime đưa thành hai batch [10,20] và [30,40], trừ mean từng batch cho [-5,5] và [-5,5]. Số dòng giữ nguyên nhưng nghĩa đã sai. Đổi batch boundary có thể đổi kết quả, nên đây không là một implementation hợp lệ cho yêu cầu trừ mean toàn tập.

Nếu cần mean toàn tập, dùng aggregate/window hoặc một kế hoạch giữ đúng quan hệ dữ liệu. Nếu cần theo customer, xác định group và API/khả năng bộ nhớ tương ứng. Đừng dùng một batch Arrow ngẫu nhiên làm thay customer group.

### 8.3 Iterator Pandas UDF hỗ trợ khởi tạo theo phạm vi iterator

Một dạng scalar iterator minh họa có thể dùng cho N121 như sau, chưa thực thi:

```python
from typing import Iterator


@F.pandas_udf(returnType=StringType())
def normalize_code_iterator(
    batches: Iterator[pd.Series],
) -> Iterator[pd.Series]:
    # Các bước khởi tạo dùng lại trong invocation của hàm đặt ở đây.
    for values in batches:
        cleaned = values.astype("string").str.strip(" ")
        valid = cleaned.str.fullmatch(r"[A-Za-z]{2}-[0-9]{2}", na=False)
        yield cleaned.str.upper().astype(object).where(valid, other=None)
```

Ví dụ này chưa có khởi tạo đắt tiền nên không có lý do sẵn để chọn iterator thay Series-to-Series. Mục tiêu là thấy giao diện: có thể tạo model/parser/resource phù hợp một lần cho invocation iterator rồi xử lý các batch tiếp theo. Nó không bảo đảm khởi tạo đúng một lần cho toàn application, mọi executor hay mọi record qua retry.

Khi dùng model thật, cần định danh artifact, giữ model immutable trong phạm vi phù hợp, kiểm tra thread/process và dọn resource do hàm sở hữu khi cần. Không tạo SparkSession trong hàm task, cũng không đưa một connection driver đang mở vào closure rồi coi nó là resource dùng lại trên worker.

Dạng iterator có hợp đồng tổng chiều dài và thứ tự tương ứng của output với input cho loại scalar đó. Ví dụ yield từng batch cùng chiều dài là cách rõ để giữ quan hệ, không phải giấy phép tự gộp hai order thành một hoặc giữ state phụ thuộc thứ tự partition mà nghiệp vụ không định nghĩa.

## 9. Không dùng cùng tên “Pandas UDF” cho mọi hình dạng dữ liệu

### 9.1 Series-to-Series khác grouped apply

Một scalar Pandas UDF thêm normalized_code giữ hạt một dòng/order. Một grouped API có thể nhận toàn bộ DataFrame của một nhóm và trả một DataFrame theo schema; hạt và số dòng output cần được định nghĩa riêng.

`groupBy(...).applyInPandas(...)` trong ngữ cảnh Spark 3.5.6 yêu cầu đưa các nhóm về nơi xử lý và có thể cần giữ toàn nhóm trong bộ nhớ Python. Giới hạn batch record thông thường không tự chia một group nóng thành các nhóm nghiệp vụ độc lập. Tài liệu [GroupedData.applyInPandas](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.GroupedData.applyInPandas.html) mô tả chi phí shuffle và rủi ro bộ nhớ khi nhóm lệch.

Không dùng applyInPandas để viết lại một phép sum/count đơn giản đã có native aggregate chỉ vì quen Pandas. Nếu thuật toán nhóm thực sự cần thư viện Pandas, phải kiểm tra kích thước nhóm, thứ tự được yêu cầu, output schema và cardinality. DataFrame đầu vào của nhóm không tự có thứ tự nghiệp vụ ổn định để lấy “dòng đầu tiên” nếu chưa có quy tắc sắp xác định.

### 9.2 Grouped aggregate cần đúng quy tắc gộp

Một UDF aggregate theo nhóm có hợp đồng trả giá trị tổng hợp khác với scalar Series-to-Series. Cần khai báo và gọi dạng hàm đúng; đừng trả một scalar từ hàm được khai báo là trả một Series cùng chiều dài rồi kỳ vọng Spark tự hiểu ý.

Ngay cả khi chia nhóm được phép, kết quả từng phần cần khả năng gộp đúng. Ví dụ average nhóm 1 có sum 90/count 9, nhóm 2 có sum 30/count 1. Trung bình hai average là (10+30)/2=20, còn average đúng của toàn tập là 120/10=12. Giữ sum/count và gộp theo trọng số giải quyết câu hỏi khác với lấy mean của các batch.

Một số thuật toán không có cách chia/gộp đơn giản giữ nguyên nghĩa. Cần xem tính chất thuật toán thay vì ép mọi hàm về các batch độc lập rồi hy vọng kết quả tương đương.

### 9.3 `mapInPandas` có thể đổi số dòng

`DataFrame.mapInPandas` nhận iterator các Pandas DataFrame và trả iterator DataFrame theo output schema. Dạng này có thể lọc hoặc tạo số dòng khác, khác với hợp đồng một-một của scalar UDF. Xem [DataFrame.mapInPandas](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.mapInPandas.html).

Nếu chọn nó để loại mã sai, output có thể chỉ còn bốn order valid của S121. Đó là một output khác với bản thêm normalized_code vẫn giữ tám order. Cần giữ lý do cách ly và đối soát 8=4+4 theo policy, không gọi việc giảm hàng là “chỉ thêm một cột”.

Dạng bảng cần kiểm tra tên/thứ tự/kiểu cột theo hợp đồng API, các khóa và những mối quan hệ cần giữ. Số hàng tùy ý được API cho phép không có nghĩa nghiệp vụ cũng cho phép nhân hoặc bỏ bất kỳ hàng nào.

### 9.4 `toPandas()` không là một Pandas UDF phân tán

`toPandas()` thu kết quả DataFrame về driver. Arrow có thể tối ưu đường chuyển ở các cấu hình hỗ trợ, nhưng toàn bộ kết quả vẫn cần nằm ở driver theo nghĩa API đó. Nó không biến một đoạn Pandas local sau collect thành một UDF chạy song song trên cluster.

Dùng nó cho một tập nhỏ đã biết có thể phù hợp khi đối chiếu fixture hoặc xuất kết quả. Không dùng nó như cách thay mọi phép biến đổi lớn bằng Pandas rồi cho rằng có Arrow nên không còn giới hạn bộ nhớ driver.

## 10. Kiểu dữ liệu và null phải là một phần hợp đồng hàm

### 10.1 Return type không tự chuyển mọi object đúng ý

Khai báo StringType, LongType hay DecimalType cho UDF là lời hứa về output. Nếu implementation trả object Python không phù hợp, đường conversion có thể lỗi hoặc có hành vi coercion theo API/runtime; không tự coi việc job chưa ném exception là bằng chứng giá trị đúng.

Với Long, cần xem range và integer/null representation của Pandas. Một Series bị chuyển sang float để giữ NaN có thể mất độ chính xác của số nguyên lớn. Với Decimal, không đổi sang float rồi cast lại mà gọi đó là phép tính tiền chính xác; định nghĩa precision/scale, rounding, overflow và giá trị Python/Arrow tương ứng.

Với struct hoặc nested output, tên, kiểu và hình dạng của các cột/Series phải theo dạng UDF được hỗ trợ. Một schema string nhìn hợp lệ không chứng minh runtime Arrow của bộ thư viện đang dùng hỗ trợ mọi kiểu nested đó.

### 10.2 None, NaN và pandas.NA không được thay thế tùy tiện

SQL null là một trạng thái của dữ liệu. NaN là một giá trị đặc biệt của kiểu floating point; pandas.NA còn có semantics riêng theo dtype. Chuyển giữa chúng có thể xảy ra ở boundary theo kiểu và API, nên cần kiểm tra những trường hợp nguồn/đích thật sự dùng.

Một dòng raw_code null của S121 cần normalized null và quality MISSING. Nó không được trở thành chuỗi `"None"`, `"nan"` hay một mã hợp lệ. Một input số NaN trong bài toán numeric khác không tự được xử lý giống null nếu hợp đồng không nói vậy.

Không dùng blanket fillna cho mọi output UDF để tránh lỗi kiểu. Nó có thể che kết quả chưa biết bằng số 0 hoặc chuỗi rỗng, làm downstream aggregate thành một con số có vẻ đầy đủ. Giữ null policy và số liệu chất lượng riêng khi đó là yêu cầu sản phẩm.

### 10.3 Timestamp, timezone và độ chính xác cần kiểm tra qua boundary

Spark và Pandas có representation/độ chính xác timestamp cùng cơ chế timezone khác nhau theo kiểu/runtime. Một UDF cần ngày UTC không thể mặc định Pandas Series nhận về đã mang timezone nghiệp vụ đúng nếu session/timezone contract chưa được xác định.

Khi so implementation, tạo các ca gần nửa đêm, offset tường minh, null và giới hạn độ chính xác nếu liên quan. Ghi kiểu timestamp và session timezone của phép thử. Không chỉ so chuỗi hiển thị trong notebook hoặc strip timezone để ép hai kết quả bằng nhau.

S121 không dùng timestamp để tránh trộn bài toán này vào oracle chuẩn hóa mã. Các ca thời gian là nhóm kiểm thử cần thêm nếu hàm thật xử lý thời gian, không phải một thay đổi ngầm vào dữ liệu tám order.

### 10.4 Regex và Unicode khác nhau theo engine

Native regex ở đường Spark/JVM, re.fullmatch của Python và các phương thức string Pandas có thể dùng những engine/kiểu backend khác nhau theo runtime. Neo, character class, case folding và cách xử lý newline/Unicode cần được kiểm tra.

N121 dùng [A-Za-z] và [0-9], trim space tường minh, rồi uppercase chỉ sau khi đã khớp ASCII. Nhờ đó không để một ký tự như ß được uppercase thành SS trước validation rồi vô tình trở thành một mã mới. Đây là một quyết định giữ nghĩa, không một tối ưu performance.

Nếu cần Unicode identifier thật, chọn normalization form, case policy và đặc tả key có chủ đích. Không lặng lẽ thay bằng regex rộng `\w` hoặc Python strip mặc định chỉ để code ngắn hơn, vì chúng có thể chấp nhận hoặc bỏ những ký tự hợp đồng N121 đã cấm.

## 11. Determinism và tác dụng phụ trong hàm

### 11.1 Một hàm có thể được đánh giá lại hoặc không được gọi

Một UDF được khai báo deterministic mặc định theo API đang xét. Optimizer và scheduler có thể loại biểu thức không cần, dùng lại một phần hoặc chạy lại attempt. Không suy số callback Python bằng số lần hàm xuất hiện trong mã nguồn hoặc số order input.

Nếu hàm thật sự phụ thuộc random, thời gian hiện tại hoặc trạng thái biến đổi, cần khai báo/tổ chức nondeterministic theo API phù hợp. Tuy vậy, đánh dấu nondeterministic không cung cấp bảo đảm “mỗi dòng gọi đúng một lần”, không biến side effect thành transaction và không sửa một thuật toán phụ thuộc lịch task.

Với N121, cùng một String/null và cùng rule version phải cho cùng output, không đọc trạng thái ngoài. Điều đó giúp test, retry và tái hiện; hiệu lực cuối vẫn cần metadata mã/dependency đúng để biết hàm nào đã được dùng.

### 11.2 Không đặt tác động ngoài vào UDF như một lời hứa exactly-once

Gửi email, gọi API ghi, cập nhật một bảng qua connection ngoài hoặc tăng counter từ trong UDF có thể lặp khi task retry/speculation hoặc khi query được gọi lại. Một biểu thức không cần dùng còn có thể không được đánh giá. Không có một số lần callback nghiệp vụ đúng cố định mà optimizer phải giữ.

Nếu pipeline cần gọi dịch vụ ngoài, thiết kế riêng với batching, rate limit, timeout, retry và idempotency key phù hợp; có thể tách thành một bước xử lý ngoài phép biến đổi scalar. Một Pandas UDF làm nhiều HTTP request theo batch vẫn có các câu hỏi về độ tin cậy đó, không được giải quyết chỉ nhờ Arrow.

Bài chỉ xây các hàm thuần cho cột dữ liệu. Không có hành động gửi tin, gọi API ngoài hoặc ghi side effect nào được thực hiện.

### 11.3 Thư viện, model và trạng thái worker

Một model load trong iterator có thể được dùng qua nhiều batch của invocation đó, nhưng worker process có thể được tái dùng hoặc bị thay; closure có thể được serialize lại. Đừng dùng biến global đếm lần xử lý làm checkpoint nghiệp vụ.

Bộ model/dependency cần immutable hoặc có version/digest rõ. Nếu model được cập nhật tại một URL trong lúc tasks khởi tạo, các task có thể dùng các bản khác nhau. Không gọi một job là “cùng model version” chỉ vì nó đọc cùng một URL mutable.

## 12. Đóng gói phụ thuộc và kiểm tra ở executor

### 12.1 Driver có thư viện chưa đủ cho Python worker

Pandas UDF cần bộ Pandas/PyArrow/Python tương thích với Spark và artifact ứng dụng ở nơi chúng thực sự chạy. Nếu driver import được mà executor thiếu module, query vẫn có thể lỗi khi action tới phần UDF. Hướng dẫn [Python Package Management](https://spark.apache.org/docs/3.5.6/api/python/user_guide/python_packaging.html) mô tả vấn đề phân phối dependency này.

Có thể dùng image/môi trường do nền tảng quản lý, artifact Python thuần hoặc environment archive theo cơ chế hỗ trợ. Không pip install trong từng callback hoặc từng partition như một cách deployment chung: nó thêm tác dụng phụ, network và khả năng các task có bộ phiên bản khác nhau.

Mã native expression thường tránh một dependency Python riêng cho phép tính, nhưng ứng dụng vẫn có dependency/runtime của Spark và connector. Lựa chọn native không đồng nghĩa không cần quản lý phiên bản hoặc không bao giờ có thay đổi semantics khi nâng runtime.

### 12.2 Smoke test phải gọi đúng đường UDF

Một `spark.range(1).count()` chỉ chứng minh đường đó hoạt động, không kiểm tra hàm chưa được query dùng. Một import driver cũng chưa đi qua serialization/Arrow conversion/output type của UDF.

Một smoke test nhỏ cần tạo input có ca hợp lệ/null/biên và có action thật sự tiêu thụ cột output. Kiểm tra schema và từng kết quả theo oracle, rồi xem physical plan nếu cần xác nhận đường scalar/Arrow/Pandas được chọn.

Không có một probe vài task nào tự chứng minh mọi executor/node đã chạy cùng mã; scheduler có thể đặt nhiều task trên cùng một executor. Kết hợp release inventory với bằng chứng đường thực thi cần thiết, ghi rõ phạm vi đã quan sát.

### 12.3 Khi đổi dependency cần kiểm tra lại hàm

Bật Arrow, nâng Pandas/PyArrow hoặc đổi thư viện model có thể ảnh hưởng dtype, null, timestamp và coercion. Giữ baseline/candidate, snapshot và code contract để đối chiếu; không dùng một kết quả của bộ cũ làm bằng chứng cho bộ mới.

Nếu thay return type hoặc hạt output, downstream có thể cần migration chứ không chỉ thay decorator. Một phép “tối ưu UDF” không được âm thầm đổi schema tiền, key hoặc null policy của bảng mà consumer đang dùng.
## 13. Chứng minh cùng nghĩa trước khi so tốc độ

### 13.1 Oracle cần độc lập với implementation đang được chấm

Oracle S121 đã được tính theo hợp đồng N121 trước các implementation. Khi đối chiếu, dùng từng order_id, kiểu output và những cột nguồn phải được giữ nguyên. Không để candidate tự sinh expected bằng chính hàm candidate rồi báo mọi dòng đều khớp.

Một expected DataFrame nhỏ có thể được khai báo như sau, chưa thực thi:

```python
expected_codes = spark.createDataFrame(
    [
        ("O1601", "VN-01"),
        ("O1602", "US-02"),
        ("O1603", None),
        ("O1604", None),
        ("O1605", None),
        ("O1606", "VN-01"),
        ("O1607", None),
        ("O1608", "DE-04"),
    ],
    "order_id string, expected_code string",
)
```

Mọi candidate của dạng thêm cột phải giữ tám order và tổng net 400, không có order mới, thiếu hoặc duplicate. Bốn normalized_code null không được nhầm là thiếu hàng. Kiểm tra order_id uniqueness riêng trước khi dùng nó làm khóa diff, hoặc dùng phép multiset giữ multiplicity theo mục tiêu.

### 13.2 Diff null-safe và giữ khóa thiếu/thừa

Ví dụ với `candidate` là một trong những DataFrame đang được chấm, chưa thực thi:

```python
e = expected_codes.withColumn("_expected_present", F.lit(True)).alias("e")
c = (
    candidate
    .select("order_id", "normalized_code")
    .withColumn("_candidate_present", F.lit(True))
    .alias("c")
)

mismatches = (
    e.join(c, F.col("e.order_id") == F.col("c.order_id"), "full")
    .where(
        F.col("e._expected_present").isNull()
        | F.col("c._candidate_present").isNull()
        | ~F.col("e.expected_code").eqNullSafe(F.col("c.normalized_code"))
    )
)

# Khi thực hành, gate phải có action và xử lý kết quả.
if mismatches.limit(1).count() != 0:
    raise ValueError("Candidate không đáp ứng oracle mã N121")
```

Cờ presence giúp phân biệt expected_code null hợp lệ với một order biến mất. EqNullSafe cho null bằng null theo phép đối chiếu, tránh bỏ sót khác biệt vì phép `!=` có thể trả null. Full join giữ khóa không nối được ở cả hai phía, không làm mất chúng như inner join.

Đoạn này chưa kiểm tra đầy đủ duplicate: nếu candidate có hai hàng giống nhau cho một order, có thể cả hai khớp expected. Vì thế hạt/uniqueness và số dòng là gate riêng. Những cột raw_code/net_amount cũng cần đối chiếu giữ nguyên; chỉ diff normalized_code không chứng minh candidate không sửa net.

Một phép `exceptAll` hai chiều theo cùng thứ tự/kiểu cột có thể hỗ trợ kiểm tra multiset đầy đủ. Khi schema khác, đánh giá đó là phát hiện tương thích trước, không cast tùy ý để ép diff về rỗng. Không yêu cầu cùng thứ tự dòng sau xử lý phân tán nếu hợp đồng chỉ yêu cầu ánh xạ order/output đúng.

### 13.3 Kiểm tra cả nhóm lỗi

Từ N121, quality counts phải là VALID=4, MISSING=1, BLANK=1, MALFORMED=2. Normalized distinct ở tập valid là 3; valid net=300, invalid-code net=100. Bốn normalized null vẫn giữ thông tin nguyên nhân từ raw/rule riêng, không có nghĩa tất cả là dữ liệu bị thiếu từ nguồn.

Một implementation quá rộng dùng `strip()` mặc định có thể biến O1607 thành VN-01. Khi đó valid tăng thành 5, valid net thành 310, còn VN-01 count/net thành 3/160. Grand total cả tám order vẫn 400, nên chỉ so tổng net toàn dataset sẽ không phát hiện vi phạm quy tắc trim.

Một implementation filter invalid thay vì trả null sẽ còn bốn hàng/net 300. Output đó có thể có ích như một bảng cách ly/curated theo policy khác, nhưng không tương đương scalar thêm cột của N121. Dạng API phải gắn với contract output, không được đổi mục tiêu giữa lúc so sánh.

### 13.4 Ca biên ngoài fixture chính

Những ca sau là các test input độc lập, không cộng thêm vào tám dòng hoặc tổng tiền S121:

| Input | Kỳ vọng N121 | Mục tiêu kiểm tra |
|---|---|---|
| `"\tvn-01"` với tab đầu | null | Không trim mọi whitespace |
| `"VN-01\n"` với newline cuối | null | Khớp toàn chuỗi, không chỉ một phần trước newline |
| `"ß-01"` | null | Validate ASCII trước uppercase |
| `"VN-０１"` với chữ số full-width | null | Chỉ chấp nhận [0-9] ASCII |
| `"VN-1"` | null | Đúng hai chữ số |
| `" +VN-01 "` | null | Không bỏ ký tự ngoài space hai đầu |
| `" de-04 "` | DE-04 | Trim ASCII space và uppercase |

Cần biết ký tự thật trong dữ liệu test, không chỉ một ảnh hiển thị có thể che tab/newline. Giữ dạng escaped hoặc code point khi điều tra theo quyền phù hợp. Unicode normalization/case folding nếu được bổ sung sau sẽ là rule version khác cần oracle mới.

## 14. Đọc physical plan để xác nhận đường cần đo

### 14.1 Explain hỗ trợ đặt giả thuyết thực thi

```python
# Minh họa, chưa thực thi.
native_candidate.explain(mode="formatted")
scalar_candidate.explain(mode="formatted")
arrow_scalar_candidate.explain(mode="formatted")
pandas_candidate.explain(mode="formatted")
```

[DataFrame.explain](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html) hỗ trợ các dạng kế hoạch. Với runtime cụ thể, có thể thấy những node đánh giá Python như BatchEvalPython hoặc ArrowEvalPython ở đường tương ứng, trong khi native expression nằm trong các operator engine phù hợp. Tên/chi tiết plan phụ thuộc phiên bản; không coi ví dụ tên node là output đã quan sát ở bài.

Cần kiểm tra input projection, filter, Exchange và cột output nào thật sự còn trong action. Một UDF không dùng tới có thể bị loại khỏi kế hoạch. Nếu viết hai UDF nối nhau, runtime có thể tổ chức chúng theo cách khác với suy luận “hai decorator chắc chắn hai lần chuyển network”. Đọc plan rồi đo thực tế thay vì tự gán số boundary từ số dòng code.

Explain không thay validation dữ liệu và không cung cấp mọi số đo runtime. Spark UI/event log và kế hoạch cuối khi có AQE giúp xác nhận công việc đã diễn ra, partition/task/attempt và tài nguyên. Phải nối đúng query/application, không lấy metric của action khác trong notebook làm bằng chứng.

### 14.2 Đừng đo bằng một action không dùng output UDF

Ví dụ sau có thể không đo công việc mà người viết tưởng:

```python
# Không phải benchmark đáng tin cậy cho riêng cột normalized_code.
count_only = scalar_candidate.count()
```

Action chỉ cần số dòng có thể cho optimizer loại biểu thức normalized_code nếu nó không cần để trả kết quả. Một thời gian nhỏ của count không chứng minh UDF đã chạy nhanh, cũng không kiểm tra mọi ca null/regex của hàm.

Một probe minh họa buộc dùng giá trị output có thể là:

```python
probe_stats = (
    candidate.agg(
        F.count(F.lit(1)).alias("rows"),
        F.sum(
            F.coalesce(F.length("normalized_code"), F.lit(-1))
        ).alias("output_length_checksum"),
    )
    .first()
)
```

Với S121, bốn mã valid đều dài 5 và bốn null được biểu diễn bằng -1 trong phép tổng, nên checksum học tập là 4×5−4=16, row count=8. Đây là **probe tiêu thụ output**, không phải một checksum đủ mạnh để chứng minh chuẩn hóa đúng: bốn mã sai khác nhưng cùng chiều dài vẫn có thể ra 16. Oracle từng order và các gate khác vẫn cần chạy riêng.

Probe còn đo scan, projection và phép aggregate/trao đổi cần thiết theo kế hoạch, không phải một đồng hồ chỉ đo phần thân hàm. Một benchmark đầu-cuối bằng cách ghi output vào vùng thử riêng có thể gần workload hơn, nhưng bao gồm chi phí writer/sink và cần scope/cleanup thích hợp. Không dùng output production làm nơi benchmark chưa được kiểm soát.

## 15. Benchmark có dữ liệu, phạm vi và giới hạn rõ

### 15.1 Giữ các điều kiện có thể so được

Một phép so native/scalar/Pandas nên định danh ít nhất:

| Nhóm | Điều cần cố định hoặc ghi nhận |
|---|---|
| Hợp đồng | Cùng rule N121, schema, null và miền ký tự |
| Dữ liệu | Cùng snapshot, kích thước, độ dài chuỗi, phân bố null/invalid |
| Runtime | Spark/Python/Pandas/PyArrow, artifact mã và thư viện |
| Tài nguyên | Executor/core/memory, dynamic allocation, concurrency/tải nền |
| Kế hoạch | Partition, filter/projection, AQE và action tiêu thụ output |
| Trạng thái | Cache warm/cold, Python worker/model đã khởi tạo hay chưa |
| Phạm vi đo | Từ đâu đến đâu, gồm scan/serialize/compute/aggregate/write hay không |
| Tính đúng | Oracle, hạt, kiểu output và lỗi đã xác minh |

S121 tám dòng đủ để luyện logic, không đủ làm kết luận performance cho dữ liệu lớn. Nếu tạo một tập lặp để đo, cần hiểu nó có giữ phân phối độ dài/kiểu/null của production không. Lặp một chuỗi rất ngắn hàng triệu lần không mô phỏng một UDF xử lý văn bản dài hoặc model với payload phức tạp.

Không chạy ba candidate cạnh tranh cùng compute rồi quy mọi khác biệt runtime cho implementation. Có thể cần lịch thử và số lần đo phù hợp để quan sát biến động. Không lặp cho tới khi một candidate có một lần thắng rồi chỉ giữ số đẹp đó.

### 15.2 Tách cold start với steady work khi cần

Python worker, import thư viện hoặc model load có thể gây cold-start overhead. Một iterator UDF có model load đắt có thể amortize qua nhiều batch trong một invocation, nhưng khởi tạo lại khi retry hoặc thay worker vẫn là chi phí vận hành thật.

Nếu workload là batch ngắn chạy một lần, loại cold start khỏi mọi báo cáo có thể làm sai quyết định. Nếu workload sống lâu và tái dùng, đo cả giai đoạn khởi tạo lẫn mức xử lý ổn định theo mục tiêu rõ. Không dùng một câu “warm rồi nhanh” mà không nói production có cơ hội warm tương tự hay không.

Metric hữu ích có thể gồm thời gian đầu-cuối, distribution task duration, Python/native CPU khi công cụ có, JVM/Python memory, GC, chuyển dữ liệu, spill và số lần khởi tạo mô hình. Một số công cụ không tách đủ từng thành phần; ghi giới hạn quan sát thay vì suy ra số liệu không được đo.

### 15.3 Batch size không chữa được một nhóm quá lớn

Với scalar Pandas UDF, batch size có thể ảnh hưởng peak memory/overhead. Với applyInPandas theo nhóm, toàn group trong hợp đồng API đang xét có thể phải vào bộ nhớ; chỉnh maxRecordsPerBatch không tự cắt một customer group nóng thành nhiều nhóm độc lập.

Cần xem kích thước hàng, số cột, temporary arrays và copy trong cả JVM/Python. Tăng memory driver không tự cấp thêm bộ nhớ cho Python worker trên executor. Một OOM của một task cần được nối với process và dữ liệu đúng cấp trước khi thay cấu hình.

Không gọi Arrow là zero-copy tuyệt đối cho mọi đường Spark↔Python↔Pandas. Representation/type conversion hoặc thao tác Pandas có thể tạo copy và mảng tạm. Cần đo bộ nhớ của toàn đường xử lý nếu đó là giới hạn chính.

### 15.4 Không đưa số đo giả vào quyết định

Bài này không có thời gian measured của ba implementation. Vì vậy không có kết luận kiểu “Pandas nhanh gấp X lần” cho N121. Kết luận có thể đưa ra từ cấu trúc là native diễn đạt đủ quy tắc và tránh nhu cầu callback Python tùy ý cho logic này; còn mức chênh runtime cần một phép đo thực tế đúng điều kiện.

Nếu workload khác cần một thư viện vectorized chuyên biệt, lý do chọn Pandas UDF có thể rất rõ nhưng vẫn phải có validation và số đo tương ứng. Không lấy kết quả benchmark của một thuật toán numeric làm lời hứa cho mọi regex, chuỗi hoặc model.

## 16. Một quy trình lựa chọn có thể chuyển giao

### Bước 1: Viết hợp đồng trước implementation

Xác định hạt, kiểu, null, ký tự/locale, timezone/rounding nếu liên quan, thứ tự và số dòng được phép đổi. Xác định lỗi cần fail, trả null hay cách ly với lý do. Với N121, output là thêm một cột, giữ tám order, có một mapping theo dòng.

Nếu yêu cầu chỉ nói “chuẩn hóa cho sạch”, hãy làm rõ bằng ca biên có thể kiểm tra. Một câu “trim whitespace” cần biết là ASCII space hay Unicode whitespace; lựa chọn này quyết định oracle và API tương đương.

### Bước 2: Tìm biểu thức native hoặc thay hình dạng dữ liệu phù hợp

Xem hàm built-in, join lookup, window/aggregate hoặc higher-order expression. Đóng gói hàm trả Column nếu cần dùng lại. Kiểm tra semantics của API, không tự coi tên hàm giống nhau giữa SQL/Python/Pandas là bằng nhau.

Nếu native diễn đạt quá khó bảo trì hoặc không có thuật toán/thư viện cần thiết, ghi lý do chuyển sang UDF. Đó là một quyết định có cơ sở, không là mặc định vì người viết đã có một hàm Python local.

### Bước 3: Chọn dạng UDF theo input/output

Chọn scalar Python cho logic theo dòng khi phù hợp; Arrow scalar nếu cần kiểm tra thay đường truyền; Series/iterator Pandas nếu thuật toán batch có lợi; grouped/table APIs khi thực sự cần nhóm hoặc đổi số dòng.

Không dùng grouped apply để tính theo batch ngẫu nhiên hoặc dùng scalar Series UDF để lọc/chuyển hạt. Return schema và cardinality thuộc interface, không là chi tiết có thể thay sau khi decorator đã viết.

### Bước 4: Làm hàm thuần trong phạm vi có thể

Xử lý null và input không hợp lệ ở trong hàm khi cần, tránh side effect, state/order ngầm và dependency mutable. Định danh model/mã, khai báo nondeterminism nếu thật sự có và hiểu rằng nó không cung cấp exactly-once.

Không giữ session/connection driver trong closure. Không dùng worker global counter làm watermark hoặc gắn thông tin runtime vào output như một key nghiệp vụ.

### Bước 5: Đối chiếu correctness qua boundary Spark

Dùng oracle theo khóa, kiểu và ca biên; kiểm tra hạt, order mapping, không mất/nhân dòng và các cột phải giữ. Test một hàm Python thuần giúp phát hiện lỗi logic, nhưng chưa bao quát serialize/Arrow/worker/return type của Spark.

Nếu một optimization thay null/type/rounding, coi đó là một phát hiện cần giải thích. Không nới oracle sau khi thấy candidate khác mà chưa có quyết định thay hợp đồng.

### Bước 6: Đọc kế hoạch rồi đo workload đại diện

Xác minh UDF/native output thật sự được action tiêu thụ. Đo phạm vi đầu-cuối cùng tài nguyên phù hợp, tách cold/warm nếu có lý do. Giữ số liệu và giới hạn quan sát, không suy tốc độ từ chỉ số dòng code hoặc một action count bị prune.

### Bước 7: Phát hành đúng bộ và theo dõi

Pin/định danh runtime, thư viện, model và rule; đảm bảo worker có đủ môi trường. Nếu chuyển implementation của một cột đang phục vụ, chọn canary/output thử và kiểm tra downstream phù hợp mức tác động.

Giữ hồ sơ vì sao chọn native/UDF/Pandas, những ca đã kiểm tra, số đo và các rủi ro còn lại. Khi đổi dependency hoặc data distribution, có cơ sở đánh giá lại thay vì dựa vào một nhãn “vectorized” được gắn từ lâu.

## 17. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu cần sửa |
|---|---|
| Viết bằng PySpark là Python chạy từng dòng | Nhiều API Python chỉ xây biểu thức native cho engine |
| Bọc helper bằng udf để dùng lại tốt hơn | Helper trả Column có thể dùng lại mà không tạo callback Python |
| Bật Arrow là thuật toán đã vectorized | Arrow scalar vẫn có giao diện xử lý từng value |
| Pandas Series.apply luôn là kernel vector hóa | Callback có thể vẫn là vòng Python; cần xem thuật toán/thư viện |
| Scalar Pandas UDF được tự drop dòng lỗi | Dạng đó phải giữ mapping/chiều dài; đổi số dòng cần API/hợp đồng khác |
| Batch là nhóm customer | Batch boundary do runtime, không tự là group nghiệp vụ |
| WHEN đã bảo vệ UDF khỏi null | Không dựa vào short-circuit ngoài hàm; xử lý input hợp lệ/null bên trong |
| Return type khai báo sẽ tự sửa output sai | Phải trả giá trị phù hợp và kiểm tra conversion |
| useArrow và Arrow toPandas là cùng một cờ | Các đường API/config có phạm vi khác nhau |
| count thành công nghĩa UDF đã được đo | Optimizer có thể không cần cột UDF để đếm dòng |
| Giảm Arrow batch size chữa mọi group OOM | Grouped API có hợp đồng giữ toàn group cần xét riêng |
| asNondeterministic bảo đảm gọi đúng một lần | Không tạo exactly-once hay chống retry/side effect |
| Import driver đạt nghĩa worker đủ môi trường | Worker cần artifact và dependency đúng ở đường thực thi |

## 18. Bài tập tự thực hành

Các bài dùng S121/N121 và ca M121 đã nêu. Không cần chạy Python, Spark hoặc cài Pandas/PyArrow. Không tự gán benchmark hay trạng thái PASS thực nghiệm cho những ví dụ chưa thực thi.

### Bài 1: Chọn hình dạng API

Ba yêu cầu độc lập:

1. Trim ASCII space, kiểm tra mã và uppercase như N121, giữ mỗi order một dòng.
2. Gọi một thư viện model chỉ có API batch nhận ma trận numeric, trả một score mỗi input row.
3. Một thuật toán theo customer cần nhìn toàn nhóm và có thể trả nhiều dòng sự kiện mới.

Hãy chọn điểm bắt đầu phù hợp cho mỗi yêu cầu, nêu điều cần kiểm tra trước phát hành. Vì sao không thể chọn cùng scalar Pandas UDF rồi tùy ý đổi chiều dài output cho cả ba?

### Bài 2: Tính oracle S121

Ghi normalized_code của tám order và số VALID/MISSING/BLANK/MALFORMED. Tính net tập valid, invalid-code và count/net theo VN-01, US-02, DE-04.

Nếu một implementation strip newline và chấp nhận O1607, các số VN-01 và valid thay đổi thế nào? Grand total toàn tám order có phát hiện được lỗi đó không?

### Bài 3: Arrow scalar hay Pandas vectorized?

Một hàm `f(value)` vẫn nhận từng scalar và được bọc bằng `udf(..., useArrow=True)`. Một hàm khác nhận pd.Series nhưng dùng Series.apply gọi một callback Python từng phần tử.

Cả hai có tự được chứng minh là thuật toán vector hóa hiệu quả không? Cần phân biệt đường truyền, giao diện và implementation thế nào? Việc chọn Arrow có được miễn kiểm thử kiểu/null không?

### Bài 4: Lỗi trừ mean theo batch

Với M121 [10,20,30,40], runtime chia thành [10,20] và [30,40]. Scalar Pandas UDF trừ mean của Series nhận được.

Tính output của cách đó và output đúng nếu mục tiêu là trừ mean toàn tập. Vì sao tăng/giảm batch size có thể làm kết quả sai thay đổi? Một aggregate/window hay grouped API cần gắn với nhóm nào?

### Bài 5: Không được tự sắp lại mapping

Một scalar Pandas UDF sort Series code rồi trả Series đã sort, vẫn đủ tám phần tử. Có thể kết luận đúng vì chiều dài giữ nguyên không? Cần kiểm tra những gì ở relation order_id/output? Nếu muốn một bảng đã sort/lọc, cần thiết kế bước/API như thế nào?

### Bài 6: Null guard và side effect

Một Python UDF gọi len(value), được bọc ngoài bằng WHEN value IS NOT NULL. Người viết còn gửi một HTTP request trong UDF và cho rằng mỗi record chỉ gọi một lần vì hàm deterministic.

Hãy chỉ ra hai bảo đảm không có trong lập luận này. Null handling và tác dụng phụ cần được tổ chức lại theo nguyên tắc nào? Đánh dấu nondeterministic có tự sửa được exactly-once không?

### Bài 7: Benchmark count

Native, scalar và Pandas candidate đều chỉ được đo bằng candidate.count(). Kết quả thời gian gần bằng nhau. Chưa có action đọc normalized_code và chưa có diff oracle.

Đã đủ kết luận các implementation đúng và nhanh ngang nhau chưa? Nêu một probe tiêu thụ output cùng hạn chế của nó, và các điều kiện cần ghi trong benchmark thật.

### Bài 8: Grouped OOM

applyInPandas theo customer gặp OOM ở một customer có nhiều dữ liệu. Nhóm giảm maxRecordsPerBatch rồi khẳng định mỗi group sẽ tự chia nhỏ không ảnh hưởng nghĩa.

Nhận định thiếu gì trong phạm vi Spark 3.5.6 của bài? Cần xem kích thước nhóm, thuật toán, API và bộ nhớ ở process nào? Có thể tự chia một nhóm rồi lấy trung bình các average không trọng số không?

### Bài 9: Candidate đúng tổng nhưng sai dòng

Hai candidate cùng giữ tám order/net 400 và probe length checksum=16. Chưa đối chiếu từng normalized_code theo order_id. Có đủ chứng minh N121 không? Tại sao full join/null-safe diff cần thêm uniqueness hoặc multiset check?

## 19. Gợi ý tự đối chiếu

### Đáp án 1

N121 có thể diễn đạt rõ bằng native expression, nên đó là điểm khởi đầu. Vẫn kiểm tra semantics trim/regex/null cùng oracle. Model batch có thể phù hợp scalar Pandas/iterator UDF nếu trả đúng một score mỗi hàng, giữ thứ tự và có dependency/memory/model version phù hợp; đo chi phí thật trước chốt.

Thuật toán cần toàn customer và thay hạt cần grouped/table API hoặc một kế hoạch khác có hợp đồng nhóm/output rõ, cùng kiểm tra shuffle, group skew, schema và cardinality. Scalar Series-to-Series không có quyền tự đổi chiều dài hay ghép các hàng lại chỉ vì Python có thể trả một Series khác.

### Đáp án 2

O1601 VN-01, O1602 US-02, O1603 null, O1604 null, O1605 null, O1606 VN-01, O1607 null, O1608 DE-04. Counts là VALID 4, MISSING 1, BLANK 1, MALFORMED 2. Valid net 300; invalid-code net 100. VN-01 count 2/net 150, US-02 1/60, DE-04 1/90.

Nếu O1607 được chấp nhận, valid thành 5/net 310, malformed còn 1; VN-01 thành 3/net 160. Tổng tám order vẫn 400 vì chưa lọc/sửa net, nên chỉ grand total không bắt lỗi ngữ nghĩa whitespace.

### Đáp án 3

Không. useArrow=True tối ưu một đường truyền/conversion nhưng hàm vẫn scalar. Series.apply với callback có thể vẫn lặp Python; Series input không tự chứng minh mọi thao tác dùng kernel hiệu quả.

Cần xem giao diện đầu vào/đầu ra, kiểu conversion và phần thân thuật toán, rồi kiểm tra đúng dữ liệu/đo runtime. Arrow có thể thay type coercion hoặc yêu cầu dependency/kiểu hỗ trợ, nên không được miễn kiểm thử null/type/schema chỉ vì mục tiêu là tối ưu.

### Đáp án 4

Hai batch có mean 15 và 35 nên output [-5,5,-5,5]. Mean toàn tập là 25, output đúng [-15,-5,5,15]. Batch boundary không thuộc input nghiệp vụ nên phụ thuộc vào nó là sai với mục tiêu toàn tập.

Cần aggregate/window theo toàn tập nếu đó là yêu cầu, hoặc theo customer khi định nghĩa thật là nhóm customer. Nếu dùng grouped API, group key phải là nhóm nghiệp vụ đó và có kế hoạch bộ nhớ phù hợp; một batch ngẫu nhiên không thay group.

### Đáp án 5

Không. Chiều dài bằng chỉ là một điều kiện; các giá trị có thể bị ghép sai order_id vì UDF scalar cần giữ tương ứng vị trí. Oracle theo khóa/nhãn output sẽ phát hiện ngay cả khi count/tổng không đổi.

Nếu muốn sort hoặc filter một bảng, dùng các phép DataFrame hoặc API bảng phù hợp với schema/hạt và số dòng được phép đổi. Không lén thực hiện thay đổi quan hệ trong một hàm khai báo mapping scalar.

### Đáp án 6

WHEN/predicate ngoài UDF không cung cấp một bảo đảm short-circuit tổng quát để Python không gặp null. UDF cần tự xử lý miền input, gồm null hoặc dữ liệu sai theo hợp đồng.

Deterministic không nghĩa mỗi dòng đúng một callback: optimizer và retry có thể loại/tính lại theo cơ chế. Tác dụng phụ HTTP cần một đường xử lý có batching/rate limit/timeout/idempotency/commit phù hợp, có thể tách khỏi phép biến đổi scalar. Nondeterministic chỉ khai báo một thuộc tính hàm, không tạo exactly-once.

### Đáp án 7

Chưa đủ. Count có thể không cần normalized_code nên chưa đo hoặc kiểm tra đúng đường hàm. Probe sum length với null→−1 buộc dùng output trong kế hoạch tương ứng, nhưng checksum=16 không xác nhận mã đúng từng order và còn gồm công việc scan/aggregate.

Cần oracle/null/type/hạt trước, rồi action tiêu thụ output, cùng snapshot, runtime/dependency, partition, tài nguyên, cold/warm/cache, tải nền và phạm vi thời gian rõ. Không có số đo thật trong bài để kết luận tốc độ ngang hay hơn nhau.

### Đáp án 8

Trong API grouped của ngữ cảnh bài, cả group có thể phải vào bộ nhớ và maxRecordsPerBatch không tự chia nó thành những group nhỏ có nghĩa tương đương. Cần đo group size/payload, xem khả năng chia-gộp thuật toán, native alternative hoặc API khác, và bộ nhớ Python worker/executor cùng đường chuyển chứ không chỉ driver.

Không lấy trung bình không trọng số của các average trừ khi các nhóm có trọng số phù hợp đã được chứng minh. Ví dụ 90/9 và 30/1 cho average nhóm 10/30, mean của mean là 20 nhưng average đúng toàn tập 12; cần sum/count hoặc cách gộp đúng.

### Đáp án 9

Chưa đủ. Nhiều mã sai có cùng chiều dài nên count/net/checksum có thể trùng. Cần diff normalized theo order và các ca biên/quality của N121.

Full join/null-safe diff giữ thiếu/thừa và null có nghĩa, nhưng candidate duplicate giống hệt có thể vẫn khớp expected ở từng dòng join. Cần uniqueness/count hoặc multiset diff hai chiều theo cột/kiểu phù hợp để phát hiện multiplicity. Không inner join rồi bỏ unmatched và gọi phần còn lại là toàn bộ kết quả đạt.

## 20. Chọn cách biểu đạt gắn với hợp đồng và bằng chứng

Lựa chọn hàm nên cho biết logic nằm ở đâu, qua boundary nào, giữ hay đổi hạt và cần thư viện/tài nguyên gì. Native expression phù hợp khi engine đã có ngữ nghĩa rõ; UDF và Pandas API phù hợp khi hình dạng công việc và thuật toán cần chúng, với những điều kiện kiểu/null/batch được kiểm tra.

Một quyết định có thể xem lại cần oracle, bộ runtime/dependency, kế hoạch thực thi và phép đo đúng output của cùng workload. Nhờ đó, việc thay scalar bằng Arrow hoặc Pandas là một thay đổi có thể đánh giá về tính đúng lẫn chi phí, thay vì chỉ một lần đổi decorator theo tên gọi.