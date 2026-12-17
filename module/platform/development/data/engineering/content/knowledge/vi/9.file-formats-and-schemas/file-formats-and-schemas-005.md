# Định nghĩa schema rõ ràng thay vì phụ thuộc suy luận tự động

Một mẫu tệp có mã đơn `17` và `18` có thể khiến công cụ suy ra kiểu số. Khi tệp tiếp theo chứa `0019` hoặc `A20`, pipeline có thể mất thông tin hoặc lỗi. Một cột chỉ có null trong mẫu cũng chưa cho biết kiểu thật, còn một amount có phần lẻ xuất hiện muộn có thể bị đọc khác những lần trước.

Schema tường minh giúp nền tảng giữ một giao diện có nghĩa ổn định khi dữ liệu phát triển. Trong Data Engineering, nó cần đi cùng kiểm tra cấu trúc, miền giá trị, grain, đơn vị và thời gian. Spark, các engine được dbt sử dụng, kho dữ liệu hoặc lakehouse, luồng theo lô và thời gian thực đều cần được kiểm chứng tại các ranh giới đọc/ghi. Khai báo kiểu là bước đầu, không phải toàn bộ hợp đồng dữ liệu.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Giải thích vì sao suy luận schema phụ thuộc mẫu và môi trường.
- Tách schema trao đổi, schema chuẩn hóa và quy tắc nghiệp vụ.
- Khai báo kiểu có chủ đích cho mã, decimal, thời gian và dữ liệu lồng.
- Phân biệt parser đọc được với dữ liệu đạt hợp đồng.
- Xử lý trường thiếu, null, trường lạ và cast thất bại có dấu vết.
- Quản lý schema có phiên bản và kiểm thử qua các reader/writer liên quan.

## 2. Suy luận tự động hữu ích ở đâu và có giới hạn gì?

### 2.1. Vai trò phù hợp

Suy luận có thể hỗ trợ khám phá nguồn mới, xem mẫu nhanh hoặc đề xuất một schema ban đầu. Nó giúp người khảo sát nhìn loại dữ liệu đang quan sát được.

Kết quả đó là bằng chứng về tập dữ liệu đã xem theo cấu hình của công cụ, không tự là hợp đồng cho toàn nguồn trong tương lai. Cần đối chiếu với chủ sở hữu, dữ liệu biên và nhu cầu sử dụng trước khi cố định schema.

### 2.2. Những trường hợp dễ suy sai

| Dữ liệu mẫu | Điều suy luận có thể bỏ sót |
|---|---|
| Mã toàn chữ số | Mã có số 0 đầu, chữ hoặc miền dài hơn trong tương lai |
| Amount trong mẫu đều nguyên | Phần lẻ, đơn vị hoặc miền lớn chưa xuất hiện |
| Cột toàn null | Kiểu thật không được quan sát |
| Mảng mẫu chỉ có một dạng | Mảng rỗng, null, phần tử lỗi hoặc kiểu khác |
| Timestamp không có offset | Múi giờ không thể suy chắc từ hình thức |
| Tệp đầu chỉ có vài trường | Trường chỉ xuất hiện ở loại sự kiện khác |
| Một nhóm khách hàng phổ biến | Ngoại lệ theo nguồn, tenant hoặc kỳ cao điểm |
| Chuỗi ngày dạng `05/06/2026` | Thứ tự ngày/tháng chưa được xác nhận |

Ngay cả khi đọc toàn bộ một tệp, kết quả vẫn chỉ nói về tệp đó. Ngày mai nguồn có thể đổi cấu trúc hoặc đưa ra giá trị thuộc miền hợp lệ nhưng chưa từng xuất hiện.

### 2.3. Không ép đầu ra theo schema đã suy chỉ để che khác biệt

Nếu nguồn mới có một giá trị không phù hợp, cần phân biệt thay đổi hợp lệ của hợp đồng với dữ liệu lỗi. Tự chuyển mọi thứ thành chuỗi hoặc null có thể làm pipeline chạy nhưng giảm ý nghĩa và chất lượng đầu ra.

Mục tiêu là một schema có chủ sở hữu và quy tắc thay đổi, không phải một lần suy được lưu lại rồi không bao giờ đánh giá nữa.

## 3. Ba lớp schema và kiểm tra

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Schema trao đổi/wire | Nguồn gửi cấu trúc và biểu diễn gì? | `order_id` là chuỗi; amount gửi dưới dạng chuỗi decimal |
| Schema chuẩn hóa | Nền tảng lưu kiểu nào để tính toán đúng? | Amount thành decimal; thời gian thành instant |
| Hợp đồng nghiệp vụ | Các giá trị và quan hệ nào được sử dụng? | Khóa không rỗng, phiên bản đúng, amount không âm theo phạm vi, trạng thái hợp lệ |

Một parser có thể đọc chuỗi số vào decimal, nhưng điều đó không chứng minh kiểu JSON nguồn đúng theo hợp đồng. Một cột integer cũng không chứng minh số lượng dương. Một schema tệp không tự bảo đảm khóa duy nhất hoặc tham chiếu tồn tại.

Nên xác định từng điều kiện được kiểm tra ở đâu và hành vi khi không đạt. Không yêu cầu một công cụ schema đơn lẻ làm mọi trách nhiệm mà nó không hỗ trợ.

## 4. Thiết kế schema từ nghĩa của trường

### 4.1. Mã và khóa

Giữ mã như chuỗi khi nó là định danh, kể cả toàn chữ số. Nêu namespace, độ dài và quy tắc chuẩn hóa. Không bỏ số 0 đầu hoặc chuyển hoa/thường ngoài hợp đồng.

Khóa thay thế ở lớp mô hình không thay việc giữ khóa nguồn đủ để đối soát. Một khóa sinh mới cho mỗi dòng không phát hiện nguồn bị nạp trùng.

### 4.2. Decimal và độ chính xác

Nêu precision, scale, đơn vị và cách xử lý giá trị vượt miền. Nếu không cho phép hơn hai chữ số phần lẻ, cần phát hiện trước khi cast có thể làm tròn.

Đọc qua float rồi đổi decimal có thể đã mất chính xác. Parse trực tiếp biểu diễn nguồn vào kiểu đích phù hợp hoặc giữ chuỗi để kiểm tra trước khi chuyển.

### 4.3. Thời gian

Chỉ định ngày lịch hay instant, định dạng, offset/múi giờ và độ chính xác. Nếu là epoch, ghi đơn vị và mốc tham chiếu.

Không để múi giờ phiên hoặc locale máy chạy tự quyết nghĩa timestamp. Nạp bù trên môi trường khác không nên làm ngày nghiệp vụ đổi ngoài chủ đích.

### 4.4. Dữ liệu lồng và mảng

Cần xác định các trường con, kiểu phần tử, null, mảng rỗng và tính tùy chọn. Nếu một mảng có quan hệ nhiều giá trị, việc mở mảng sẽ đổi grain; schema đúng kiểu chưa chứng minh phép tổng hợp đúng sau khi mở.

Trường có thể vắng khác trường có mặt nhưng null, đặc biệt với thông điệp cập nhật từng phần. Nếu cần phân biệt, phải giữ cờ hiện diện hoặc biểu diễn nguồn đủ thông tin.

## 5. Ví dụ hợp đồng đầu vào tường minh

### 5.1. Phạm vi học tập

Một nguồn JSON Lines gửi đơn hàng. Các quy tắc dưới đây là hợp đồng **của ví dụ**, không phải chuẩn bắt buộc cho mọi nguồn:

| Trường | Biểu diễn wire | Quy tắc |
|---|---|---|
| `schema_version` | Chuỗi | Bằng `orders.v1` trong nhánh xử lý này |
| `order_id` | Chuỗi | Bắt buộc, không rỗng; giữ nguyên mã |
| `amount_text` | Chuỗi | Không âm, 1–16 chữ số phần nguyên, tối đa 2 chữ số phần lẻ |
| `event_time_text` | Chuỗi | Thời điểm theo định dạng có offset hoặc `Z` được thống nhất |
| `status` | Chuỗi | Chỉ `paid` hoặc `canceled` trong fixture |

Các trường trên bắt buộc có mặt và không null. Trường không được công bố trong schema hiện tại được cách ly để đánh giá thay đổi theo chính sách của bài. Có thể chọn chính sách khác trong dự án, nhưng phải mô tả và theo dõi rõ.

Amount dùng đơn vị giả định đã được hợp đồng nguồn xác nhận; bài không gán loại tiền. Schema chuẩn hóa dùng `DECIMAL(18,2)` cho amount và kiểu instant phù hợp engine cho thời gian.

### 5.2. Năm bản ghi để thử

```json
{"schema_version":"orders.v1","order_id":"0017","amount_text":"100.00","event_time_text":"2026-05-01T08:00:00+07:00","status":"paid"}
{"schema_version":"orders.v1","order_id":"0018","amount_text":"10.005","event_time_text":"2026-05-01T08:01:00+07:00","status":"paid"}
{"schema_version":"orders.v1","order_id":"0019","amount_text":null,"event_time_text":"2026-05-01T08:02:00+07:00","status":"paid"}
{"schema_version":"orders.v1","order_id":"0020","amount_text":"200.00","event_time_text":"2026-05-01T08:03:00+07:00","status":"paid","promo_debug":"x"}
{"schema_version":"orders.v1","order_id":21,"amount_text":"50.00","event_time_text":"2026-05-01T08:04:00+07:00","status":"paid"}
```

Dữ kiện có chủ đích kiểm tra phần lẻ, null, trường lạ và kiểu định danh. Không tự sửa `10.005` thành `10.01` hay mã số 21 thành chuỗi rồi coi là đã đạt hợp đồng wire.

## 6. Khai báo schema đọc: minh họa bằng PySpark

### 6.1. Schema parser rõ ràng

Ví dụ sau minh họa một schema đọc được khai báo trong mã. Biến `source_path` là vị trí fixture được người thực hành cung cấp. Cấu hình và hành vi parse cần được kiểm chứng với môi trường Spark thực tế.

```python
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DecimalType
)

wire_schema = StructType([
    StructField("schema_version", StringType(), True),
    StructField("order_id", StringType(), True),
    StructField("amount_text", StringType(), True),
    StructField("event_time_text", StringType(), True),
    StructField("status", StringType(), True),
    StructField("_corrupt_record", StringType(), True),
])

parsed = (
    spark.read
    .schema(wire_schema)
    .option("mode", "PERMISSIVE")
    .option("columnNameOfCorruptRecord", "_corrupt_record")
    .json(source_path)
)
```

Các cột parser được cho phép null để quan sát lỗi và dữ liệu thiếu ở giai đoạn tiếp nhận. **Hợp đồng bắt buộc không null phải được kiểm tra riêng.** Không giả định một khai báo nullable trong schema đọc tệp được mọi reader cưỡng chế như ràng buộc của cơ sở dữ liệu.

`_corrupt_record` là tên metadata được dành riêng trong ví dụ; nguồn không được tự sử dụng nó như một trường nghiệp vụ. Cần quản lý xung đột tên và quyền vì nội dung lỗi có thể chứa payload.

### 6.2. Schema parser không phải validator wire đầy đủ

Một reader có thể ép kiểu số thành chuỗi, bỏ trường không được chọn hoặc trả null cho một trường không parse được theo mode. Vì vậy đoạn mã trên **không tự chứng minh**:

- `order_id` trong JSON thực sự là chuỗi.
- Không có trường `promo_debug` ngoài hợp đồng.
- Mọi trường bắt buộc đã có mặt và không null.
- Timestamp có đúng ngày và offset hợp lệ.

Muốn kiểm tra các điều kiện đó, cần bước kiểm tra cấu trúc JSON theo hợp đồng hoặc parser/validator giữ được loại gốc và danh sách trường. Có thể thực hiện trước hoặc cùng bước đọc, theo năng lực công cụ, nhưng phải giữ liên hệ tới bản ghi/capture nguồn.

Năm bản ghi trong fixture chỉ có bản đầu đạt toàn bộ hợp đồng đã chọn. Nếu parser âm thầm chuyển số 21 thành chuỗi, validator wire vẫn phải phát hiện bản thứ năm.

## 7. Kiểm tra trước cast để không làm tròn ngoài chủ đích

### 7.1. Kiểm tra biểu diễn amount

Với quy tắc minh họa 1–16 chữ số phần nguyên và tối đa 2 chữ số phần lẻ:

```python
amount_pattern = r"^[0-9]{1,16}(\.[0-9]{1,2})?$"

checked = (
    parsed
    .withColumn(
        "amount_shape_valid",
        F.coalesce(
            F.col("amount_text").rlike(amount_pattern),
            F.lit(False)
        )
    )
    .withColumn(
        "amount",
        F.when(
            F.col("amount_shape_valid"),
            F.col("amount_text").cast(DecimalType(18, 2))
        )
    )
)
```

Biểu thức chỉ là phần kiểm tra amount của ví dụ. Nó chưa xác nhận kiểu JSON nguồn, schema version, status, timestamp, khóa hay trường lạ. Không được dùng `amount IS NOT NULL` làm cờ toàn bộ bản ghi đạt.

`10.005` không qua biểu thức nên chưa được cast thành một giá trị đã làm tròn. Null được đánh dấu không hợp lệ theo hợp đồng này. Các dấu cộng, ký hiệu phân tách nghìn hoặc dạng số mũ cũng không nằm trong biểu diễn mà bài cho phép; nếu nguồn muốn hỗ trợ, cần sửa hợp đồng có chủ đích.

### 7.2. Không biến lỗi thành 0

Một amount không parse được có thể cần cách ly hoặc chặn công bố. Gán 0 sẽ khiến người dùng khó phân biệt “đơn có giá trị 0” với “chưa biết giá trị do lỗi”.

Nếu dùng hàm chuyển kiểu an toàn của engine, vẫn cần kiểm tra null đầu ra và lý do. Nếu cast có thể lỗi trong một chế độ khác, phải thử hành vi thay vì chỉ dựa vào tên hàm.

### 7.3. Timestamp cần kiểm tra định dạng và giá trị

Một regex có thể giúp kiểm tra hình thức nhưng không đủ xác nhận ngày lịch tồn tại, offset hợp lệ hoặc semantics instant. Cần parser có quy ước rõ và cách xử lý thất bại của engine đang dùng.

Ví dụ ngày `2026-02-30` có thể khớp một biểu thức hình thức đơn giản nhưng không phải ngày hợp lệ. Cần kiểm tra cả giá trị và round-trip khi phù hợp, không chỉ độ dài chuỗi.

## 8. Phân tách dữ liệu đạt, cách ly và dữ liệu gốc

```mermaid
flowchart LR
    A[Payload và metadata tiếp nhận] --> B[Kiểm tra cấu trúc/wire]
    B --> C[Parse và kiểm tra kiểu/miền]
    C --> D[Kiểm tra khóa và quy tắc nghiệp vụ]
    D --> E[Dữ liệu chuẩn hóa đạt hợp đồng]
    B --> Q[Cách ly có lý do]
    C --> Q
    D --> Q
    Q --> R[Điều tra và tái xử lý có phạm vi]
```

### 8.1. Lý do lỗi nên có cấu trúc

Có thể dùng các mã như:

```text
unsupported_schema_version
missing_required_field
unexpected_field
wire_type_mismatch
invalid_decimal_shape
invalid_timestamp
invalid_status
business_key_violation
```

Một bản ghi có thể có nhiều lỗi. Nếu chỉ lưu lỗi đầu tiên, cần biết đó là cách ưu tiên, không có nghĩa các điều kiện còn lại đã đạt.

Cần metadata capture, vị trí hoặc định danh nguồn để tìm lại. Không sao chép payload nhạy cảm đầy đủ vào mọi log; vùng cách ly và log có quyền, retention riêng theo chính sách.

### 8.2. Cách ly không đồng nghĩa đã xử lý xong

Cần chủ sở hữu, số lượng, tuổi bản ghi và phạm vi sản phẩm bị ảnh hưởng. Nếu báo cáo chỉ dùng phần đạt, phải biết nó có được coi là tạm thời hoặc đã thiếu theo điều kiện công bố.

Không tính tỷ lệ hợp lệ chỉ trên phần đã qua kiểm tra rồi quên những dòng bị loại. Mẫu số cần phản ánh phạm vi thực sự đã nhận hoặc kỳ vọng theo chỉ số.

### 8.3. Sửa và tái xử lý

Khi nguồn sửa hoặc schema mới được chấp nhận, replay phải nhận diện đúng bản ghi và đầu ra bị ảnh hưởng. Cần chống trùng để bản đã đạt không được tính lại như sự kiện mới.

Giữ dữ liệu gốc trong phạm vi quyền/thời hạn cần thiết giúp phân biệt lỗi nguồn, lỗi parser và lỗi quy tắc. Không có khả năng truy vết nếu đã làm mất biểu diễn gốc và không còn một tham chiếu hợp lệ khác.

## 9. Quản lý trường lạ và thay đổi schema

### 9.1. Ba hướng thường gặp

| Chính sách | Hành vi | Phù hợp khi |
|---|---|---|
| Chặn/cách ly trường ngoài hợp đồng | Không đưa tự động vào đầu ra chuẩn | Cần phát hiện drift và giao diện chặt |
| Chấp nhận nhưng ghi nhận | Giữ/quan sát phần mới theo thiết kế, không tự coi có nghĩa chuẩn | Cần nguồn linh hoạt nhưng vẫn kiểm soát |
| Nhánh theo phiên bản | Định tuyến schema mới tới parser/quy tắc tương ứng | Nguồn công bố phiên bản rõ |

Không có chính sách chung cho mọi dữ liệu. Cần quyết định trường lạ có bị mất, có được lưu trong raw và ai xem xét. Một reader bỏ qua trường lạ có thể là hành vi hợp lệ của parser nhưng không đáp ứng chính sách phát hiện thay đổi của sản phẩm.

### 9.2. Phiên bản schema và ý nghĩa

Thêm trường, đổi kiểu hoặc đổi cấu trúc cần được đánh giá về reader cũ, writer cũ và dữ liệu lịch sử. Giữ tên/kiểu nhưng đổi đơn vị hoặc trạng thái cũng cần thay đổi hợp đồng, dù validator cấu trúc không phát hiện.

Không tự gộp mọi phiên bản vào schema rộng nhất nếu những trường trùng tên đã khác nghĩa. Có thể cần các nhánh chuẩn hóa riêng rồi đưa về một giao diện đã được xác nhận tương đương.

### 9.3. Thêm default có thể che mất dữ kiện

Default chỉ hợp lý khi có nghĩa đã thống nhất. Trường không có trong dữ liệu cũ không tự đồng nghĩa giá trị mặc định của nguồn mới áp dụng cho quá khứ.

Cần phân biệt default khi ghi mới, cách đọc trường vắng trong tệp cũ và backfill thật từ một nguồn có bằng chứng. Ba việc đó không luôn cho cùng kết quả.

## 10. Schema tường minh qua nhiều định dạng

### 10.1. CSV

Cần delimiter, quote, escape, encoding, header, thứ tự/tên cột, cách biểu diễn null và xuống dòng trong trường. Một tệp có ít cột hoặc lệch quote có thể làm phần dữ liệu bị dịch sai.

Đừng suy số lượng cột chỉ bằng đếm dấu phân cách trên dòng vật lý nếu hợp đồng cho phép quote chứa delimiter hoặc xuống dòng. Dùng parser phù hợp rồi kiểm tra cấu trúc và miền giá trị.

### 10.2. JSON

Cần chính sách với trường vắng, null, loại số, kiểu lồng, mảng và trường ngoài hợp đồng. Một object hợp lệ về cú pháp chưa tự là bản ghi nghiệp vụ hợp lệ.

Nếu số lớn hoặc decimal cần chính xác, parser phải giữ được chúng. Chuyển qua một runtime mặc định float có thể làm mất giá trị trước khi schema chuẩn hóa được áp.

### 10.3. Định dạng có schema

Avro, Parquet hoặc các định dạng khác có thể mang schema và thông tin kiểu theo cách riêng. Điều đó hỗ trợ đọc/ghi nhưng vẫn cần kiểm tra đơn vị, grain, null và khả năng tương thích của mọi reader/writer.

Một tệp khai báo kiểu số hợp lệ vẫn có thể chứa giá trị ngoài miền nghiệp vụ. Một thư mục nhiều tệp có schema khác cũng cần giao thức hoặc quy trình quản lý, không chỉ dựa vào một tệp mẫu.

## 11. Kiểm thử schema có ý nghĩa

### 11.1. Bộ dữ liệu phân biệt lỗi

| Trường hợp | Điều cần kiểm chứng |
|---|---|
| Mã có số 0 đầu | Không bị đổi thành số rồi mất nghĩa |
| Số vượt mẫu và sát giới hạn | Không tràn hoặc bị làm tròn âm thầm |
| Decimal nhiều phần lẻ | Áp đúng quy tắc chấp nhận/làm tròn đã chọn |
| Null và trường vắng | Được phân biệt khi cần, không tự default sai |
| Trường lạ | Chính sách drift được thực thi |
| Timestamp có offset/phần giây | Giữ đúng instant và độ chính xác |
| Ngày không tồn tại | Parse lỗi có dấu vết, không đổi thành ngày khác ngoài chính sách |
| Unicode và ký tự phân cách | Encoding/CSV/chuỗi giữ giá trị |
| Mảng rỗng, null, phần tử lỗi | Kiểu lồng và grain sau mở mảng đúng |
| Phiên bản schema cũ/mới | Nhánh và tương thích đã được xác định |

Không chỉ thử những dòng đẹp. Một schema “ổn định” trên dữ liệu không có trường biên chưa được chứng minh chịu được nguồn thực tế.

### 11.2. Round-trip

Ghi rồi đọc lại qua đúng định dạng, connector và engine tiêu thụ. So khóa và giá trị cần chính xác, không chỉ số dòng. Với các phép chuẩn hóa có chủ đích, so theo quy tắc được công bố.

Một bộ giá trị giống nhau trong bộ nhớ không chứng minh file hoặc API vẫn giữ nguyên. Tên kiểu giống nhau ở hai engine cũng không đủ nếu timestamp hoặc decimal có semantics khác.

### 11.3. Kiểm tra parser thực tế

Thử mode lỗi, nullable, ép kiểu, trường lạ và trường corrupt để biết hành vi thật. Đặt kỳ vọng rõ: phần nào parser phát hiện, phần nào validator hoặc kiểm tra nghiệp vụ phát hiện.

Không báo một điều kiện đã được kiểm soát chỉ vì có từ khóa schema trong mã. Phải có bằng chứng lỗi tương ứng bị phát hiện và xử lý đúng.

## 12. Vận hành schema với dbt, Spark và DataOps

Schema nên có người sở hữu, phiên bản và quy trình thay đổi. Phân biệt hợp đồng nguồn, kiểu chuẩn hóa và giao diện sản phẩm để biết bên nào chịu trách nhiệm khi có drift.

Spark có thể áp schema đọc và phép biến đổi; cần giữ cấu hình parse, timestamp, decimal và mode lỗi trong mã/cấu hình được quản lý. dbt có thể kiểm soát mô hình, tài liệu và những kiểm tra được nền tảng hỗ trợ, nhưng không tự xác minh loại JSON gốc nếu thông tin đó đã bị reader ép kiểu hoặc bỏ mất.

Bộ điều phối cần quyết định khi nào một phạm vi đủ điều kiện công bố, thay vì chỉ kiểm tra job đã kết thúc. Theo dõi số lỗi theo loại, nguồn và schema version, cùng phần dữ liệu bị ảnh hưởng. Lineage nối phiên bản đầu vào với mô hình và báo cáo để khi sửa có thể tái xử lý đúng phạm vi.

Khi đổi schema, đánh giá những consumer ít chạy, job nạp bù, export và hệ thống BI. Một lần triển khai tốt cần cả parser mới và kế hoạch cho dữ liệu cũ, không chỉ ghi được những bản mới.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng năm bản ghi JSON ở phần 5 và đúng hợp đồng đã cho. Không tự nới quy tắc để bản ghi đi qua.

Hãy:

1. Xác định dòng nào đạt toàn bộ hợp đồng và lý do lỗi của từng dòng còn lại.
2. Tính tổng amount của phần đạt theo fixture; nêu vì sao tổng đó chưa đồng nghĩa báo cáo đầy đủ.
3. Giải thích vì sao schema `StringType` cho `order_id` không tự chứng minh nguồn gửi chuỗi.
4. Nêu vấn đề nếu cast `10.005` thành decimal 2 chữ số trước khi kiểm tra.
5. Đề xuất metadata và mã lỗi cho vùng cách ly.
6. Nếu nguồn muốn thêm `promo_debug` hợp lệ, cần những bước nào trước khi đưa nó vào giao diện chuẩn?
7. Nêu hai phép thử round-trip và hai kiểm tra nghiệp vụ không được giải quyết chỉ bằng schema kiểu.

### 13.2. Phần tự đối chiếu

**Câu 1:** Dòng đầu đạt, giữ mã `0017` và amount 100,00. Dòng hai vi phạm số chữ số phần lẻ; dòng ba có amount null dù bắt buộc; dòng bốn có trường ngoài hợp đồng; dòng năm có mã JSON dạng số thay vì chuỗi. Có thể có parser không báo những lỗi như trường lạ hoặc số sang chuỗi, nên validator theo hợp đồng vẫn cần.

**Câu 2:** Tổng phần đạt là **100,00** đơn vị amount của bài. Bốn dòng khác bị cách ly, nên không thể coi đây là tổng đầy đủ mọi đơn nguồn nếu sản phẩm yêu cầu bao phủ chúng. Cần trạng thái công bố và số liệu ảnh hưởng theo chính sách.

**Câu 3:** Reader có thể thực hiện ép kiểu hoặc chỉ trả biểu diễn chuỗi. Để kiểm chứng loại gốc cần bước giữ/kiểm tra cấu trúc JSON hoặc công cụ hỗ trợ điều kiện đó trước khi thông tin bị mất.

**Câu 4:** Cast có thể làm tròn hoặc xử lý theo cấu hình engine, khiến dữ liệu vượt hợp đồng trở thành một số nhìn hợp lệ. Khi đó không còn thấy biểu diễn ba chữ số phần lẻ nếu đã bỏ chuỗi nguồn. Cần kiểm tra trước hoặc lưu dấu đủ để phát hiện.

**Câu 5:** Capture, vị trí/định danh nguồn, schema version, phiên bản validator, thời điểm nhận, mã lỗi và tham chiếu payload được bảo vệ phù hợp. Một bản có thể nhiều lỗi. Không ghi bí mật hoặc payload nhạy cảm rộng vào log thường.

**Câu 6:** Xác nhận nghĩa, kiểu, quyền và nhu cầu; chọn phiên bản hoặc chính sách mở rộng; cập nhật schema/validator, parser và tài liệu; thử reader/writer và dữ liệu cũ; triển khai cùng điều kiện theo dõi. Không chỉ thêm một cột từ việc thấy nó xuất hiện.

**Câu 7:** Round-trip có thể kiểm tra mã số 0 đầu và decimal chính xác, timestamp offset/phần giây, Unicode hoặc dữ liệu lồng. Kiểm tra nghiệp vụ có thể là khóa đơn duy nhất, tham chiếu khách tồn tại, phiên bản nguồn đúng hoặc đối soát tổng cùng phạm vi. Schema cột không tự bảo đảm những điều đó.

## 14. Câu hỏi tự kiểm tra

- Một lần suy schema trên toàn tệp đã đủ làm hợp đồng tương lai chưa?
- Null do nguồn khác null do parse thất bại như thế nào trong vận hành?
- Khi nào chính sách trường lạ nên chặn, khi nào có thể ghi nhận nhưng chấp nhận?
- Tại sao validator cấu trúc không tự phát hiện đổi đơn vị của một số?
- Cần giữ thông tin gì để sửa parser rồi tái xử lý đúng những bản đã cách ly?
- Khi một engine đổi mode cast, những phép thử nào cần chạy lại để biết hợp đồng còn được giữ?

Schema tường minh giúp giữ ổn định điều nền tảng mong đợi, nhưng phải đi cùng kiểm tra những gì nguồn thực sự gửi và những gì nghiệp vụ cho phép. Khi các ranh giới này được tách rõ, nhóm có thể phát hiện drift, xử lý lỗi có dấu vết và thay đổi schema mà không làm mất nghĩa dữ liệu âm thầm.