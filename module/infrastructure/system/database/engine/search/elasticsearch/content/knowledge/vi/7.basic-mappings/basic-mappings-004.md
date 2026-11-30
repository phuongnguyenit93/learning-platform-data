# Kiểu số, `scaled_float` và lựa chọn độ chính xác trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Bài học thuộc chương **Mapping cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Khi lập chỉ mục document để tìm kiếm toàn văn, dùng Query DSL, relevance scoring, aggregation, vector search và tích hợp Java/Spring Data Elasticsearch, chúng ta thường tập trung vào kiểu `text` và `keyword`. Tuy nhiên, một mapping số không phù hợp có thể tạo ra lỗi âm thầm: kết quả lọc giá không như mong đợi, số đo bị làm tròn, dữ liệu vượt phạm vi, hoặc thống kê không còn chính xác theo nghiệp vụ.

Bài này đi sâu vào **kiểu số, `scaled_float` và cách chọn độ chính xác**. Sau khi học, bạn có thể:

- Phân biệt `byte`, `short`, `integer`, `long`, `unsigned_long`, `half_float`, `float`, `double` và `scaled_float`.
- Chọn kiểu dữ liệu theo **phạm vi giá trị**, **đơn vị đo**, **bước phân giải** và **mức sai số chấp nhận được**.
- Hiểu cách `scaled_float` nhân với `scaling_factor`, làm tròn và lưu giá trị số nguyên.
- Biết khi nào nên lưu **tiền bằng đơn vị nhỏ nhất dưới dạng `long`**, thay vì dùng số thực.
- Tạo mapping rõ ràng, gửi document, truy vấn `term`/`range`, sắp xếp và thực hiện aggregation.
- Phát hiện sai số, dữ liệu sai kiểu, giới hạn số nguyên, lỗi `coerce`/`ignore_malformed` và tác động tới Java/Spring Boot.

> **Nguyên tắc:** Quyết định kiểu số dựa trên *ngữ nghĩa của dữ liệu* trước khi tối ưu dung lượng. Những giá trị đòi hỏi đúng từng đơn vị phải dùng biểu diễn và phép tính đảm bảo độ chính xác phù hợp; `scaled_float` cung cấp **độ phân giải cố định**, không phải số thập phân chính xác vô hạn.

## 2. Bảng tổng quan các kiểu số

Elasticsearch có nhiều kiểu số, với hai nhóm chính là **số nguyên** và **số thực**. Giới hạn dưới đây mô tả bản chất kiểu dữ liệu; việc ánh xạ JSON, client và quyền hỗ trợ truy vấn có thể khác nhau theo phiên bản, nên luôn kiểm tra phiên bản Elasticsearch đang sử dụng.

| Kiểu mapping | Biểu diễn / phạm vi điển hình | Khi nào nên dùng | Cần lưu ý |
|---|---|---|---|
| `byte` | Số nguyên có dấu 8 bit: -128 đến 127 | Mã mức nhỏ, chỉ số rời rạc có miền đã kiểm soát | Dữ liệu vượt giới hạn có thể làm lập chỉ mục thất bại |
| `short` | Số nguyên có dấu 16 bit: -32.768 đến 32.767 | Số lượng, trạng thái số nhỏ | Không nên dùng khi có khả năng tăng quá phạm vi |
| `integer` | Số nguyên có dấu 32 bit: -2³¹ đến 2³¹−1 | Tồn kho, lượt đếm vừa phải, số thứ tự | Có thể tràn khi đếm lớn hoặc dùng không đúng đơn vị |
| `long` | Số nguyên có dấu 64 bit: -2⁶³ đến 2⁶³−1 | Số lượng lớn, timestamp số, số tiền theo đơn vị nhỏ nhất | Client JavaScript có giới hạn độ chính xác đối với số nguyên lớn |
| `unsigned_long` | Số nguyên không dấu 64 bit: 0 đến 2⁶⁴−1 | ID/counter không âm cần toàn bộ miền 64 bit không dấu | Kiểm tra khả năng xử lý số lớn ở client, serialization và aggregation |
| `half_float` | Số thực nhị phân 16 bit | Giá trị đo có thể chấp nhận độ chính xác thấp | Mất chi tiết đáng kể, phạm vi nhỏ, dễ bị làm tròn |
| `float` | Số thực nhị phân 32 bit | Điểm đo, giá trị xấp xỉ khi không cần độ chính xác cao | Không biểu diễn chính xác hầu hết số thập phân thông dụng |
| `double` | Số thực nhị phân 64 bit | Giá trị đo và tính toán cần độ chính xác tương đối cao | Vẫn là số thực nhị phân, **không phải decimal chính xác** |
| `scaled_float` | Giá trị số thực được nhân hệ số rồi làm tròn để lưu dưới dạng `long` | Điểm, tỷ lệ, kích thước, giá trị đo có **bước phân giải biết trước** | Lượng tử hóa dữ liệu theo `scaling_factor`; có thể thay đổi kết quả lọc/tổng hợp |

Ngoài ra, Elasticsearch có kiểu số chuyên biệt như `integer_range`, `long_range`, `float_range` và `double_range` để mô hình hóa **khoảng giá trị**. Các kiểu này giải quyết bài toán khác với một số đo đơn lẻ, không phải lựa chọn đầu tiên cho trường giá, tồn kho hay điểm rating.

### 2.1. Kiểu nhỏ nhất có luôn tiết kiệm nhất?

Không nên quyết định chỉ dựa trên số bit lý thuyết. Elasticsearch/Lucene dùng cấu trúc chỉ mục và `doc_values` có cơ chế nén riêng, nên dung lượng trên đĩa chịu tác động của **phân bố giá trị, số document, tính năng index/doc_values và cách mã hóa**. Việc đổi `integer` thành `byte` không mặc nhiên làm index nhỏ đi chính xác bốn lần.

Hãy ưu tiên:

1. Phạm vi hiện tại và giới hạn tăng trưởng hợp lý.
2. Dấu âm/dương và đơn vị đo.
3. Phép toán cần thực hiện: `term`, `range`, sort, histogram, `sum`, `avg`, percentiles.
4. Mức sai số cho phép và định dạng truyền dữ liệu giữa các client.
5. Benchmark trên dữ liệu, mapping và truy vấn thực tế.

### 2.2. Kiểu số và chuỗi mã định danh

Không phải mọi chuỗi toàn chữ số đều nên là numeric field. Ví dụ `product_id = "000123"` là **mã định danh**, không phải đại lượng dùng để cộng, trừ hoặc so sánh khoảng. Chuyển sang `integer` sẽ làm mất các số 0 ở đầu và có thể phá ngữ nghĩa ID.

**Quy tắc:** Dùng `keyword` cho mã hàng, số điện thoại, mã bưu chính, mã tài khoản hoặc mã nhân viên nếu mục tiêu là so khớp chính xác, ngay cả khi mọi ký tự đều là chữ số.

## 3. Độ chính xác số nguyên

### 3.1. Phạm vi giá trị và overflow

Giả sử hệ thống lưu `view_count` là `integer`. Giới hạn lớn nhất của số nguyên 32 bit là:

```text
2_147_483_647
```

Nếu giá trị vượt giới hạn khi gửi vào field `integer`, Elasticsearch thường trả lỗi parse/mapping thay vì tự chuyển field đã khai báo thành `long`. Đối với chỉ số có thể tăng lên hàng tỷ, `long` là lựa chọn phù hợp hơn.

Ví dụ tạo index:

```http
PUT /numeric-ranges-lab
{
  "mappings": {
    "properties": {
      "stock": { "type": "integer" },
      "view_count": { "type": "long" },
      "small_level": { "type": "byte" },
      "external_counter": { "type": "unsigned_long" }
    }
  }
}
```

Document hợp lệ:

```http
PUT /numeric-ranges-lab/_doc/1
{
  "stock": 125,
  "view_count": 3500000000,
  "small_level": 5,
  "external_counter": "18446744073709551615"
}
```

Giá trị `unsigned_long` ở đây được gửi dưới dạng **chuỗi chữ số** để tránh client JavaScript âm thầm làm tròn số nguyên lớn trước khi gửi request. Elasticsearch có cơ chế chấp nhận những biểu diễn số hợp lệ tùy kiểu và cấu hình; ứng dụng cần kiểm tra yêu cầu của client/phiên bản thay vì mặc định mọi thư viện gửi số lớn chính xác.

Dữ liệu thử vượt giới hạn:

```http
POST /numeric-ranges-lab/_doc
{
  "stock": 3000000000
}
```

Nếu mapping `stock: integer` giữ nguyên, request này không thể được lập chỉ mục như giá trị `integer` hợp lệ. Khi gặp lỗi, đọc `error.type`, `error.reason` và `caused_by` (nếu có); không tự động bật cơ chế bỏ qua lỗi để che giấu trường tồn kho sai.

### 3.2. Độ chính xác ở tầng client

Với `long`, Elasticsearch có khả năng lưu số nguyên có dấu 64 bit. Tuy vậy, JavaScript `Number` chỉ biểu diễn **mọi số nguyên** chính xác tới `2^53 - 1`. Lấy ví dụ:

```text
Giá trị nguyên:            9_007_199_254_740_993
Ngưỡng an toàn JS Number:  9_007_199_254_740_991
```

Khi đọc và ghi giá trị lớn thông qua trình duyệt hoặc Node.js, cần giải pháp phù hợp như **chuỗi số / BigInt trong lớp ứng dụng**, JSON parser có khả năng bảo toàn số lớn, hoặc chuyển đổi theo schema API. Không trộn nhầm số lớn từ Elasticsearch với `double` rồi kỳ vọng giữ chính xác từng đơn vị.

Java `long` có phạm vi signed 64-bit tương ứng `long` trong Elasticsearch. Riêng miền `unsigned_long` trên 2⁶³−1 cần dùng kiểu/thư viện xử lý được số không dấu hoặc `BigInteger`/chuỗi khi truyền dữ liệu.

## 4. Số thực: `half_float`, `float` và `double`

Các kiểu số thực nhị phân biểu diễn giá trị theo **sign, significand và exponent**. Phần lớn số thập phân như 0,1 hoặc 19,99 **không có biểu diễn nhị phân hữu hạn chính xác**.

Ví dụ về ý tưởng:

```text
Giá trị toán học: 0.1
Biểu diễn float/double: giá trị gần đúng với 0.1
```

Vì vậy phép tính tuần tự trên số thực có thể cho kết quả hơi khác giá trị thập phân mà người dùng tưởng tượng. Đây là đặc điểm của floating point chứ không riêng Elasticsearch.

| Kiểu | Mức chính xác tương đối | Hướng sử dụng |
|---|---|---|
| `half_float` | Khoảng 3–4 chữ số thập phân có nghĩa | Thông số đo thô khi dung sai khá lớn |
| `float` | Khoảng 6–7 chữ số thập phân có nghĩa | Tín hiệu, nhiệt độ, chỉ số đo phổ thông |
| `double` | Khoảng 15–16 chữ số thập phân có nghĩa | Đại lượng cần sai số tương đối nhỏ trong phạm vi phù hợp |

**Chữ số có nghĩa khác số chữ số sau dấu phẩy.** `float` không bảo đảm 6 số lẻ sau dấu thập phân cho mọi giá trị. Khi số đo càng lớn, bước giữa các giá trị có thể biểu diễn liên tiếp cũng lớn hơn.

### 4.1. Ví dụ chọn kiểu cho số đo

Giả sử document quan trắc chứa:

```json
{
  "temperature_c": 36.75,
  "humidity_percent": 58.4,
  "scientific_measurement": 0.000000123456789
}
```

Nếu chỉ cần nhiệt độ tới 0,1°C, `float` có thể đủ; nếu cần lưu các phép đo với độ chính xác tương đối cao hơn, `double` thường phù hợp hơn. Nếu ứng dụng yêu cầu đúng từng 0,01°C theo chuẩn đo lường, lựa chọn **giá trị nguyên theo đơn vị 0,01°C** cũng đáng cân nhắc.

**Đừng dùng `double` chỉ vì nhìn thấy nhiều chữ số trong JSON.** Độ chính xác của cảm biến, độ dài các chữ số có nghĩa và yêu cầu nghiệp vụ mới quyết định kiểu dữ liệu. `double` không tự cải thiện chất lượng dữ liệu đầu vào vốn chỉ có độ chính xác hai chữ số.

### 4.2. Số không hữu hạn và dữ liệu sai kiểu

Đầu vào JSON thông thường không biểu diễn hợp lệ `NaN`, `Infinity` hoặc `-Infinity` như một JSON number. Với dữ liệu phát sinh từ tính toán Java/Python, hãy kiểm soát giá trị không hữu hạn, null và trường bị thiếu trước khi gửi Elasticsearch.

Một field mapping số cũng có thể gặp chuỗi như `"khong-co-du-lieu"`. Hãy thống nhất quy ước dữ liệu thiếu, ví dụ bỏ trường, dùng `null` hoặc một field chất lượng dữ liệu riêng; **không tự gán mọi giá trị không hợp lệ thành 0**, vì số 0 thường có ý nghĩa đo đạc thực.

## 5. `scaled_float` hoạt động như thế nào?

`scaled_float` là kiểu số thực Elasticsearch lưu giá trị dưới dạng **số nguyên `long` sau khi nhân với một hệ số scaling cố định và làm tròn**. Đây là lựa chọn quan trọng khi cần nhiều giá trị thập phân có **độ phân giải định trước** nhưng muốn tận dụng việc lưu/đọc số nguyên đã lượng tử hóa.

Với giá trị đầu vào `x` và `scaling_factor = S` (một số dương), ý tưởng như sau:

```text
Giá trị đầu vào           x
Nhân hệ số                x × S
Làm tròn để lưu           n = round(x × S)    (n thuộc miền long)
Giá trị số dùng để tìm kiếm ≈ n / S

Bước phân giải (quantization step) = 1 / S
```

Đây là mô hình trực giác cho dữ liệu trong phạm vi có thể biểu diễn; các chi tiết làm tròn, giới hạn và binary floating point cần xem xét trong trường hợp biên.

### 5.1. Ví dụ `scaling_factor = 100`

| `x` đầu vào | `x × 100` | Số nguyên được lưu (minh họa) | Giá trị sau lượng tử hóa |
|---:|---:|---:|---:|
| 19,99 | 1.999 | 1.999 | 19,99 |
| 19,994 | 1.999,4 | 1.999 | 19,99 |
| 19,996 | 1.999,6 | 2.000 | 20,00 |
| 0,001 | 0,1 | 0 | 0,00 |
| 1,234 | 123,4 | 123 | 1,23 |

Với `S = 100`, khoảng cách giữa hai giá trị có thể biểu diễn bằng integer code là **0,01**. Trong miền hoạt động thông thường và không xét các trường hợp biên, sai số lượng tử hóa do làm tròn gần nhất khoảng **không quá 0,005 đơn vị**. Tuy nhiên, số thực nhị phân dùng trong quá trình tính và cách Elasticsearch triển khai có thể làm kết quả tại điểm nửa bước trở nên khó dự đoán nếu mong tính toán tài chính chính xác từng chữ số.

**Quan trọng:** Hai đầu vào khác nhau có thể trở thành **cùng một giá trị được lập chỉ mục**. Elasticsearch vẫn có thể trả `_source` gốc chứa `19.994`, trong khi sort, range filter và aggregation dùng biểu diễn đã được lượng tử hóa. Không nên so sánh `_source` với giá trị sort/aggregation mà mặc định chúng phải giống tuyệt đối.

### 5.2. Chọn `scaling_factor`

| Nhu cầu | `scaling_factor` gợi ý để thử | Độ phân giải |
|---|---:|---:|
| Điểm đánh giá tới 1 chữ số lẻ | `10` | 0,1 |
| Nhiệt độ tới 2 chữ số lẻ | `100` | 0,01 |
| Tỷ lệ dưới dạng 0–1 tới 4 chữ số lẻ | `10000` | 0,0001 |
| Đại lượng cần 6 chữ số lẻ | `1000000` | 0,000001 |

Chọn `S` để **mức phân giải ≤ sai số làm tròn cho phép** và **giá trị lớn nhất × S vẫn nằm trong miền signed `long`**. Không đặt `S` lớn theo cảm tính: một hệ số quá lớn có thể giảm hoặc xóa lợi ích nén, tăng nguy cơ vượt miền và tạo kỳ vọng sai về độ chính xác.

Hệ số phải dương và được xác định tại mapping. Nếu thay đổi độ phân giải sau này, thường cần **tạo index mới rồi reindex**, tương tự thay kiểu field.

### 5.3. Ví dụ mapping và document

```http
PUT /measurements-scaled-v1
{
  "mappings": {
    "properties": {
      "sensor_id": { "type": "keyword" },
      "temperature_c": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "humidity_ratio": {
        "type": "scaled_float",
        "scaling_factor": 10000
      },
      "quality_score": {
        "type": "scaled_float",
        "scaling_factor": 10
      },
      "captured_at": { "type": "date" }
    }
  }
}
```

```http
PUT /measurements-scaled-v1/_doc/m-001?refresh=wait_for
{
  "sensor_id": "sensor-a",
  "temperature_c": 24.376,
  "humidity_ratio": 0.58427,
  "quality_score": 8.46,
  "captured_at": "2026-11-29T09:00:00Z"
}
```

Theo mô hình lượng tử hóa:

- `temperature_c` được lập chỉ mục với độ phân giải khoảng 0,01°C, nên `24.376` gần `24.38`.
- `humidity_ratio` có bước 0,0001 nên `0.58427` gần `0.5843`.
- `quality_score` có bước 0,1 nên `8.46` gần `8.5`.

Đọc mapping:

```http
GET /measurements-scaled-v1/_mapping
```

Đọc `_source`:

```http
GET /measurements-scaled-v1/_doc/m-001
```

**Cẩn thận khi kiểm tra:** `_source` thường giữ dữ liệu đầu vào được lưu (ví dụ `24.376`), còn giá trị xử lý từ `doc_values` đã bị lượng tử hóa. Trong các cấu hình lưu `_source` khác nhau, hoặc khi field được tái tạo từ doc values, giá trị trả về có thể khác. Vì vậy, để đo hiệu ứng scaling cần kiểm tra **sort values, field values hoặc aggregation** theo mapping, không chỉ đọc `_source`.

### 5.4. Giới hạn phạm vi và hiện tượng bão hòa

Về trực giác, với hệ số `S`:

```text
Giới hạn dương xấp xỉ ≈ Long.MAX_VALUE / S
Giới hạn âm xấp xỉ ≈ Long.MIN_VALUE / S
```

Nếu dữ liệu × `scaling_factor` vượt miền mà số nguyên `long` có thể biểu diễn, `scaled_float` có thể **bão hòa (saturate/clamp)** thành giá trị cực biên theo cơ chế của Elasticsearch thay vì lưu được độ lớn ban đầu. Không được dùng cơ chế này như một hình thức kiểm tra biên an toàn.

Ví dụ số đo năng lượng cực lớn với `S=1_000_000_000` có thể đẩy giá trị đã nhân vượt khả năng lưu trữ. Để tránh mất thông tin:

1. Xác định **min/max đầu vào** có thể xuất hiện theo nghiệp vụ.
2. Nhân khoảng giá trị với `S` và kiểm tra còn nằm trong miền signed 64-bit với dư địa an toàn.
3. Kiểm thử giá trị sát biên, giá trị âm và điểm nửa bước.
4. Với dữ liệu không thể chấp nhận lượng tử hóa, cân nhắc `double`, số nguyên theo đơn vị thích hợp, hoặc giữ dữ liệu chính xác ở kho giao dịch chuyên dụng.

## 6. Tiền, thuế và các giá trị phải đúng từng đơn vị

**Tiền là trường hợp dễ chọn sai nhất.** Không nên dùng `float`, `double` hoặc `scaled_float` làm biểu diễn **chuẩn duy nhất** cho số tiền mà nghiệp vụ cần tính chính xác khi thanh toán, đối soát hoặc kiểm toán.

### 6.1. Lưu đơn vị tiền nhỏ nhất bằng số nguyên

Giả sử ứng dụng định giá bằng VND **theo đồng nguyên**:

```json
{
  "product_id": "P001",
  "price_vnd": 1590000
}
```

Mapping:

```json
{
  "price_vnd": {
    "type": "long"
  }
}
```

Với USD hoặc ngoại tệ có đơn vị nhỏ nhất thông dụng 0,01 đơn vị, có thể lưu bằng cents:

```json
{
  "currency": "USD",
  "price_minor": 1999
}
```

Giá trị `price_minor = 1999` tương ứng **19,99 USD** theo quy ước `minor unit = cents`. Tuy nhiên, số chữ số thập phân phụ thuộc **loại tiền và quy định nghiệp vụ**, không mặc định mọi tiền tệ đều có hai chữ số lẻ. Việc đổi tiền cũng cần xử lý riêng về tỷ giá và quy tắc làm tròn.

Lợi ích:

- Có thể so sánh, lọc khoảng và lưu **chính xác từng đơn vị nhỏ nhất**, khi không vượt miền integer.
- Tránh việc số tiền `19.99` bị biểu diễn nhị phân gần đúng trong thành phần lưu và truyền.
- Dễ diễn đạt ràng buộc nghiệp vụ bằng số nguyên, ví dụ `price_minor >= 0`.

Giới hạn:

- Phải ghi rõ **đơn vị của field** trong schema và API.
- Phải ngăn tràn số khi nhân/chuyển đơn vị hoặc cộng tổng.
- Dữ liệu tổng tiền trong nghiệp vụ vẫn nên được tính và kiểm soát bằng cơ chế giao dịch phù hợp, không chỉ dựa vào kết quả aggregation của search engine.

### 6.2. Tại sao `scaled_float` không đồng nghĩa decimal chính xác?

Với `scaled_float` và `scaling_factor = 100`, giá trị 19,994 sẽ thành khoảng 19,99; giá trị 19,996 thành khoảng 20,00. Đây là **lựa chọn chủ động làm tròn** khi indexing. Dù hệ số 100 gợi liên tưởng đến “hai chữ số thập phân”, phép nhân và làm tròn có thể thực hiện trên số thực nhị phân, nên không cung cấp chính sách decimal rounding nghiệp vụ như `BigDecimal` với `RoundingMode`.

Một số ứng dụng cho phép sai số ở **displayed score**, **tỷ lệ**, **chỉ số thống kê**; `scaled_float` khi đó hợp lý. Nhưng nếu cần tiền thuế, tỷ giá, lãi suất phức tạp hoặc đối soát đúng số tiền, nên:

1. Dùng `BigDecimal`/decimal trong tầng nghiệp vụ hoặc RDBMS phù hợp.
2. Áp dụng quy tắc làm tròn nghiệp vụ **trước khi đưa sang search index**.
3. Lưu kết quả cuối ở đơn vị nhỏ nhất dưới dạng `long` khi phạm vi cho phép.
4. Chỉ dùng `scaled_float` cho trường biểu diễn/phân tích gần đúng nếu cần.

### 6.3. Có thể dùng `sum` aggregation cho giá nguyên không?

Có thể sử dụng aggregation trên `long` để thống kê lượng dữ liệu trong index, nhưng nhiều aggregation số của Elasticsearch trả kết quả **số thực**; nếu số lượng/độ lớn vượt giới hạn chính xác của biểu diễn số thực, kết quả có thể không còn đúng từng đơn vị. Ngoài ra, kết quả dựa trên **dữ liệu đã được refresh**, có thể trễ so với giao dịch.

Vì vậy, **thanh toán và sổ cái** cần tính trong hệ thống giao dịch có các ràng buộc phù hợp. Elasticsearch thích hợp cho lọc, xếp hạng, dashboard/analytics với mô hình sai số và độ tươi dữ liệu được chấp nhận.

## 7. Thiết kế một mapping numeric cho tìm kiếm sản phẩm

Ví dụ một index tìm kiếm sản phẩm có cả tiền, số lượng, điểm đánh giá và chỉ số xấp xỉ:

```http
PUT /products-numeric-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "stock_quantity": { "type": "integer" },
      "view_count": { "type": "long" },
      "rating": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "discount_ratio": {
        "type": "scaled_float",
        "scaling_factor": 10000
      },
      "weight_kg": { "type": "double" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Giải thích quyết định:

| Field | Kiểu | Lý do |
|---|---|---|
| `product_id` | `keyword` | ID, không phải số đo; bảo toàn định dạng |
| `name` | `text` | Tìm kiếm toàn văn và relevance |
| `category` | `keyword` | Lọc chính xác, làm terms aggregation |
| `price_minor` | `long` | Lưu số tiền theo đơn vị nhỏ nhất |
| `stock_quantity` | `integer` | Số lượng nguyên trong phạm vi đã kiểm soát |
| `view_count` | `long` | Bộ đếm có thể vượt signed 32-bit |
| `rating` | `scaled_float, S=100` | Điểm 0–5, chấp nhận bước 0,01 |
| `discount_ratio` | `scaled_float, S=10000` | Tỷ lệ 0–1, chấp nhận bước 0,0001 |
| `weight_kg` | `double` | Số đo vật lý cần độ chính xác tương đối cao theo yêu cầu mẫu |
| `updated_at` | `date` | Mốc thời gian; khác với một trường numeric tuỳ ý |

**`dynamic: "strict"`** khiến request chứa field chưa được khai báo bị từ chối, giúp phát hiện sai chính tả trong field hoặc dữ liệu ngoài schema. Đây là lựa chọn tốt khi muốn một read model ổn định; nó cũng đòi hỏi cập nhật mapping có kiểm soát khi mở rộng dữ liệu.

Nạp document:

```http
PUT /products-numeric-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth",
  "category": "audio",
  "price_minor": 1590000,
  "stock_quantity": 35,
  "view_count": 3500000000,
  "rating": 4.876,
  "discount_ratio": 0.07535,
  "weight_kg": 0.2386,
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Điểm `rating` và `discount_ratio` đã có độ chính xác cao hơn mức mapping lưu theo `scaled_float`, vì vậy các thao tác trên **indexed numeric value** sẽ sử dụng dữ liệu đã lượng tử hóa, chứ không cần khớp chính xác giá trị trong `_source`.

### 7.1. Lọc giá, lọc hàng còn, sắp xếp theo giá

```http
GET /products-numeric-v1/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "range": { "price_minor": { "lte": 2000000 } } },
        { "range": { "stock_quantity": { "gt": 0 } } },
        { "term": { "category": "audio" } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price_minor": "asc" }
  ],
  "size": 10
}
```

Điều kiện giá so sánh trực tiếp trên **đồng nguyên** theo schema ví dụ. Nếu client gửi ngưỡng tính bằng nghìn đồng thay vì đồng, query vẫn hợp lệ nhưng sai nghiệp vụ. Cần quản lý **đơn vị và scale** ở hợp đồng API, tài liệu và lớp chuyển đổi.

### 7.2. Aggregation cho giá, điểm và tồn kho

```http
GET /products-numeric-v1/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "prices": {
      "stats": { "field": "price_minor" }
    },
    "rating_avg": {
      "avg": { "field": "rating" }
    },
    "stock_total": {
      "sum": { "field": "stock_quantity" }
    }
  }
}
```

Lưu ý:

- `stats` trả kết quả thống kê trên các document khớp query, không chỉ một trang hit.
- `avg` của `rating` phản ánh giá trị **đã lượng tử hóa** theo hệ số 100.
- `sum` và các aggregation số có thể trả **double**; không nên dùng kết quả này để khẳng định đã tính chính xác tiền/giao dịch hoặc số rất lớn.
- Elasticsearch là hệ thống tìm kiếm near real-time; dữ liệu aggregation có thể chưa chứa những document chưa refresh.
- Các phép aggregation phân tán có thể có những cân nhắc về độ chính xác/tính đầy đủ tùy loại aggregation, số shard, phân bố dữ liệu và lỗi shard. Đọc `timed_out` và `_shards.failed` trong response.

### 7.3. Kiểm tra giá trị lượng tử hóa qua `sort` và `fields`

Để thấy trường số được lập chỉ mục, có thể sort theo một field scaled_float:

```http
GET /products-numeric-v1/_search
{
  "_source": ["product_id", "rating", "discount_ratio"],
  "fields": ["rating", "discount_ratio"],
  "query": {
    "term": {
      "product_id": "P001"
    }
  },
  "sort": [
    { "rating": "asc" }
  ]
}
```

Quan sát `_source`, `fields` và `sort` trong response rồi so sánh. Cách hiển thị `fields` có thể phụ thuộc loại field, mapping và cấu hình; `sort` trên một field số dựa trên giá trị được lập chỉ mục/doc values. Ví dụ `rating` gốc `4.876` có thể được biểu diễn tương ứng với bước `0.01` là khoảng `4.88` trong sort. Đây là phép kiểm tra thực tế tốt hơn việc chỉ nhìn JSON vừa gửi.

## 8. `coerce`, `ignore_malformed` và dữ liệu đầu vào

Elasticsearch có các tham số mapping liên quan đến cách xử lý field numeric không đúng kiểu. Chúng hữu ích, nhưng nếu dùng thiếu kiểm soát có thể che mất lỗi dữ liệu nguồn.

### 8.1. `coerce`: có cho phép chuyển kiểu?

Nếu hệ thống nhận:

```json
{
  "stock_quantity": "15"
}
```

Chuỗi số có thể được chuyển sang số nếu field hỗ trợ coercion và cấu hình cho phép. Với dữ liệu từ JSON API nghiêm ngặt, nên cân nhắc `"coerce": false` để phát hiện tình huống client gửi sai kiểu.

Ví dụ:

```http
PUT /strict-numeric-lab
{
  "mappings": {
    "properties": {
      "stock_quantity": {
        "type": "integer",
        "coerce": false
      },
      "price_minor": {
        "type": "long",
        "coerce": false
      }
    }
  }
}
```

Khi `coerce=false`, việc gửi số nguyên dưới dạng chuỗi có thể bị từ chối. Đây là chủ đích hợp đồng dữ liệu: phát hiện lỗi sớm. Khi `coerce=true`, các chuyển đổi hợp lệ có thể được thực hiện, nhưng không nên suy ra mọi chuỗi hoặc số thực bất kỳ đều được xử lý theo cách mình mong muốn.

### 8.2. `ignore_malformed`: bỏ qua field sai kiểu

Với `ignore_malformed=true` ở những kiểu field hỗ trợ, Elasticsearch có thể **bỏ qua riêng field không hợp lệ** và vẫn lập chỉ mục các field khác. Khi đó document có thể xuất hiện trong kết quả tìm kiếm nhưng **field số bị thiếu trong index**, khiến lọc khoảng và thống kê không còn phản ánh đầy đủ nguồn.

Ví dụ:

```http
PUT /quality-numeric-lab
{
  "mappings": {
    "properties": {
      "sensor_id": { "type": "keyword" },
      "temperature_c": {
        "type": "float",
        "ignore_malformed": true
      }
    }
  }
}
```

Gửi dữ liệu:

```http
PUT /quality-numeric-lab/_doc/m001?refresh=wait_for
{
  "sensor_id": "sensor-a",
  "temperature_c": "not-a-number"
}
```

Ứng dụng vẫn phải kiểm tra trường bị bỏ qua, ví dụ metadata liên quan `_ignored` trong những response/search phù hợp, và có cơ chế cảnh báo dữ liệu đầu vào. Đừng sử dụng `ignore_malformed` cho giá sản phẩm hoặc số tiền giao dịch nếu việc bỏ field có thể gây sai lệch nghiệp vụ nghiêm trọng.

### 8.3. `null`, field không tồn tại và số 0

Ba trường hợp sau khác nhau:

```json
{ "stock_quantity": 0 }
```

```json
{ "stock_quantity": null }
```

```json
{ "product_id": "P001" }
```

- Số **0** là một số thực sự được cung cấp.
- `null` thường không được lập chỉ mục như số 0.
- Field vắng mặt cũng thường không có indexed value.
- Có thể sử dụng `null_value` ở những kiểu field hỗ trợ, nhưng phải đặt giá trị thay thế có nghĩa nghiệp vụ rõ ràng; nó không tự sửa dữ liệu gốc trong `_source`.

Khi làm thống kê, phân biệt “không có dữ liệu” với “giá trị bằng 0” là điều kiện để tính đúng.

## 9. Dynamic mapping và thay đổi kiểu số

Nếu cho phép Elasticsearch tự suy luận mapping khi gặp dữ liệu lần đầu, hệ thống có thể tạo numeric mapping dựa trên kiểu giá trị JSON và những **dynamic template** đang áp dụng. Chẳng hạn, một field nhận số nguyên trong document đầu tiên có thể được gán kiểu `long`; field nhận số thực sẽ có kiểu suy luận theo quy tắc mapping của môi trường đó. Kiểu được tạo không nhất thiết trùng kiểu tối ưu về phạm vi hoặc sai số cho nghiệp vụ. **Không nên dựa vào suy đoán kiểu tự động** khi yêu cầu độ chính xác là quan trọng.

Để xác minh thực tế, luôn đọc:

```http
GET /products-numeric-v1/_mapping
```

Nếu chưa có index và muốn dùng schema rõ ràng, hãy **tạo mapping trước khi ingest**. Với field quan trọng, mapping tường minh là lựa chọn dễ kiểm soát hơn dynamic mapping.

### 9.1. Tại sao không thể đổi `float` thành `scaled_float` tùy ý?

Kiểu field đã được dùng để xây dựng cấu trúc index. Vì vậy, bạn **không thể đổi trực tiếp kiểu của field hiện có** bằng `PUT /_mapping` nếu làm thay đổi cách dữ liệu đã lập chỉ mục được biểu diễn. Trường mới có thể được thêm trong một số trường hợp, nhưng thay cách biểu diễn cho một field cũ thường phải:

1. Tạo index `products-numeric-v2` với mapping mới.
2. Reindex dữ liệu gốc vào index mới; kiểm soát việc chuyển đơn vị và làm tròn ở nguồn/pipeline khi cần.
3. Đồng bộ những cập nhật/xóa phát sinh trong lúc reindex bằng CDC/outbox hoặc chiến lược catch-up.
4. Kiểm thử giá trị sát biên, truy vấn lọc, sort và aggregation ở v2.
5. Chuyển alias đọc/ghi sau khi dữ liệu v2 sẵn sàng; theo dõi và có phương án rollback.

Alias giúp ứng dụng không cần phụ thuộc tên index vật lý, nhưng **chuyển alias không tự sao chép dữ liệu**.

### 9.2. Sự cố kiểu không tương thích giữa nhiều index

Nếu alias tìm kiếm trỏ tới hai index:

```text
catalog-read -> products-v1 (price: float)
catalog-read -> products-v2 (price: long)
```

Thì các truy vấn sort, aggregation hoặc field metadata xuyên index có thể gặp xung đột kiểu hoặc trả kết quả khó thống nhất. Trước khi dùng một alias trên nhiều index, kiểm tra khả năng tương thích qua `_field_caps`:

```http
GET /products-v*/_field_caps?fields=price_minor,rating,stock_quantity
```

Hãy ưu tiên thống nhất đơn vị và kiểu field cho những index được truy vấn cùng nhau. Nếu cần di chuyển từ field cũ sang field mới, quản lý riêng phiên bản schema và xác định thời gian chuyển đổi, thay vì để client tự đoán.

## 10. Java / Spring Boot: tính đúng trước khi lập chỉ mục

Một REST API Java có thể nhận giá ở dạng thập phân để hiển thị, nhưng khi lập chỉ mục nên biến đổi thành **đơn vị nhỏ nhất** theo quy tắc minh bạch.

### 10.1. Dùng `BigDecimal` để chuyển tiền sang `long`

Ví dụ giá USD có đúng **2 chữ số thập phân** theo hợp đồng dữ liệu:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneyConverter {
    private MoneyConverter() {}

    public static long usdToCents(String decimalAmount) {
        BigDecimal amount = new BigDecimal(decimalAmount);

        // Từ chối dữ liệu có hơn 2 chữ số lẻ có nghĩa,
        // tránh âm thầm làm tròn giá trị giao dịch.
        BigDecimal normalized = amount.setScale(2, RoundingMode.UNNECESSARY);
        return normalized.movePointRight(2).longValueExact();
    }

    public static BigDecimal centsToUsd(long cents) {
        return BigDecimal.valueOf(cents, 2);
    }

    public static void main(String[] args) {
        long cents = usdToCents("19.99");
        System.out.println(cents);            // 1999
        System.out.println(centsToUsd(cents));  // 19.99
    }
}
```

Vì sao cách làm này phù hợp?

- `new BigDecimal(String)` đọc giá trị thập phân từ chuỗi, không thông qua một giá trị `double` đã có sai số.
- `setScale(2, UNNECESSARY)` từ chối trường hợp cần làm tròn, để nghiệp vụ xử lý rõ ràng.
- `movePointRight(2)` đổi đơn vị tiền.
- `longValueExact()` phát hiện số có phần lẻ không mong muốn hoặc nằm ngoài miền `long`.
- Quy tắc xử lý giá âm, tiền tệ và thuế cần được kiểm tra riêng trong tầng domain.

Nếu hợp đồng nghiệp vụ **cho phép làm tròn**, phải chỉ định `RoundingMode` tương ứng (ví dụ `HALF_UP` hoặc `HALF_EVEN`), ghi lại quy tắc và dùng nhất quán tại điểm xác định giá. Không để việc lập chỉ mục `scaled_float` ngầm quyết định chính sách thu tiền.

### 10.2. Cách model Java nên tương ứng mapping

Ví dụ search document:

```java
public record ProductSearchDocument(
    String productId,
    String name,
    long priceMinor,
    int stockQuantity,
    long viewCount,
    double rating,
    double discountRatio
) {}
```

Đối với `rating` và `discountRatio`, `double` trong Java cho phép truyền giá trị xấp xỉ; **Elasticsearch `scaled_float` tiếp tục lượng tử hóa** theo mapping. Nếu muốn lớp Java cũng diễn đạt chính xác bước, có thể đưa quy tắc làm tròn/xác thực vào DTO hoặc domain trước khi gửi, nhưng không nhầm `double` với `BigDecimal`.

Với **Spring Data Elasticsearch**, có thể khai báo mapping qua annotation/định nghĩa entity hoặc chủ động tạo index bằng REST API/Java API Client. Tên annotation, thuộc tính mapping và cách khởi tạo index thay đổi theo phiên bản Spring Data/Elasticsearch, vì vậy cần đối chiếu khả năng tương thích của phiên bản dự án. Không tạo lại mapping theo mỗi request.

### 10.3. Lưu ý đồng bộ từ RDBMS

Nếu PostgreSQL là nguồn dữ liệu có thẩm quyền:

```mermaid
flowchart LR
    API["Spring Boot API"] --> DB[("PostgreSQL: numeric/decimal")]
    DB --> E["Outbox / CDC"]
    E --> T["Indexer: validate, convert unit"]
    T --> ES[("Elasticsearch: long / scaled_float")]
    API -->|Search, range, sort| ES
```

- Giá giao dịch và các số tiền cần tính chính xác nên được bảo vệ trong transaction database theo schema/ràng buộc thích hợp.
- Indexer chuyển đơn vị, kiểm tra overflow và tạo document theo schema version.
- Lỗi mapping phải được đưa vào luồng retry/điều tra phù hợp; lỗi dữ liệu cố định không giải quyết được bằng retry vô hạn.
- Elasticsearch là read model phục vụ tìm kiếm: kết quả lọc và aggregation có thể trễ so với RDBMS bởi độ trễ đồng bộ và refresh.
- Các field số gắn với quyền hoặc tính đúng của giao dịch cần được xác nhận tại nguồn có thẩm quyền khi thực hiện thao tác quan trọng.

## 11. Hiệu năng và dung lượng: đo trên workload thật

Lựa chọn numeric mapping ảnh hưởng:

- **Dung lượng index:** khả năng nén và cấu trúc doc values; nhiều field số và nhiều document có thể làm tăng footprint.
- **Range filter và sort:** trường numeric phù hợp được tối ưu cho truy vấn theo khoảng, nhưng hiệu năng còn tùy dữ liệu, shard count và cấu trúc index.
- **Aggregation:** `sum`, `avg`, histogram, percentiles trên số thực/`scaled_float` có đặc tính sai số và chi phí khác nhau.
- **Ingest:** chuyển đổi kiểu, kiểm tra mapping và index structures; field lỗi có thể tạo rejection khiến pipeline phải xử lý.
- **Hiển thị:** dữ liệu từ `_source`, `fields`, `sort` và aggregation có thể khác do rounding hoặc kiểu số.

Một bài benchmark thực tế nên tạo 3 index với cùng dữ liệu và cùng number of shards/replicas:

| Phương án | Kiểu numeric | Định hướng kiểm chứng |
|---|---|---|
| A | `float` | Dung lượng và sai số đối với số đo gần đúng |
| B | `double` | Khả năng giữ thêm chữ số có nghĩa, chi phí tương ứng |
| C | `scaled_float` với `S` phù hợp | Bước lượng tử hóa, dung lượng, tốc độ lọc và aggregation |

Đo:

1. Kích thước `pri.store.size`, tốc độ indexing, chi phí merge và memory.
2. P50/P95/P99 cho `range`, sort, `stats` và truy vấn kết hợp text + filter.
3. Sai số tuyệt đối/tương đối trên các giá trị tiêu biểu, giá trị rất nhỏ, giá trị âm và gần ranh giới lọc.
4. Tính tương thích của JSON serialization, Java DTO và công cụ báo cáo.
5. Khả năng thay mapping khi dữ liệu tăng phạm vi hoặc đòi hỏi độ phân giải cao hơn.

Đừng kết luận “`scaled_float` luôn nén tốt hơn `double`” hay “`double` luôn chính xác đủ cho tiền”. Mức độ phù hợp phụ thuộc giá trị thực, yêu cầu nghiệp vụ và phép đo.

## 12. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng xử lý |
|---|---|---|
| Lưu giá tiền bằng `float` vì dễ thao tác | Rounding ở binary floating point, sai đơn vị khi tính tiền | Lưu đơn vị nhỏ nhất bằng `long`, dùng `BigDecimal` ở nghiệp vụ |
| Nghĩ `scaled_float` giữ nguyên mọi chữ số đầu vào | Range/sort/aggregation sử dụng giá trị đã lượng tử hóa | Chọn `scaling_factor` từ dung sai và kiểm tra giá trị sau indexing |
| Chọn `scaling_factor` quá nhỏ | Nhiều giá trị khác nhau bị gom thành cùng code | Tăng độ phân giải có kế hoạch và reindex |
| Chọn `scaling_factor` quá lớn | Nguy cơ vượt miền `long`, mất lợi ích nén | Tính `max(|x|) × S`, kiểm thử biên, giảm hệ số nếu cần |
| Dùng `integer` cho bộ đếm không giới hạn | Dữ liệu vượt signed 32-bit | Chọn `long` khi phạm vi tăng trưởng đòi hỏi |
| Dùng numeric cho ID có số 0 ở đầu | Mất định dạng ID | Dùng `keyword` |
| Parse `long` qua JavaScript Number | Có thể làm tròn nguyên lớn | Dùng cơ chế bảo toàn số lớn trong client/API |
| Tin rằng `_source` đã phản ánh rounding `scaled_float` | Kiểm tra sai giá trị dùng để sort/filter | So sánh `_source` với `sort`/`fields`/aggregation |
| Bật `ignore_malformed` cho field bắt buộc | Document vẫn được index nhưng field số bị thiếu | Validate ở ingestion, báo lỗi và có luồng quarantine |
| Tự động dựa vào dynamic mapping | Kiểu số không đúng yêu cầu độ chính xác | Tạo mapping tường minh trước ingest |
| Đổi mapping numeric trực tiếp sau khi đã có dữ liệu | API từ chối thay kiểu hoặc dữ liệu không tương thích | Index mới, reindex, catch-up, chuyển alias |
| Dùng `sum` aggregation làm sổ cái | Độ tươi và số thực có thể sai chuẩn giao dịch | Tính tổng tiền trong DB/ứng dụng giao dịch |
| Không lưu đơn vị và schema version | Client hiểu nhầm đồng/cents, kg/g hoặc tỷ lệ/phần trăm | Đặt tên field có đơn vị, kiểm tra contract và metadata |

## 13. Bài tập thực hành

### Bài 1 — Chọn kiểu numeric

Cho dữ liệu:

- `stock_quantity`: 0–50.000.
- `view_count`: có thể vượt 5 tỷ.
- `product_code`: chuỗi "000245".
- `rating`: 0–5, hiển thị 2 chữ số lẻ.
- `temperature_c`: từ -40 đến 125, cảm biến có sai số ±0,1°C.
- `price_minor`: số tiền nguyên theo đơn vị nhỏ nhất.

Chọn kiểu mapping cho từng field, nêu phạm vi, đơn vị và lý do. Với `rating`, so sánh `float`, `double` và `scaled_float` với `S=100`.

### Bài 2 — Tính lượng tử hóa

Một field `ratio` được khai báo:

```json
{
  "type": "scaled_float",
  "scaling_factor": 1000
}
```

Với các giá trị đầu vào `0.1231`, `0.1239`, `-0.1231` và `-0.1239`:

1. Tính giá trị nhân `S`.
2. Dự đoán kết quả lượng tử hóa ở các giá trị không nằm đúng điểm nửa bước.
3. Tính bước phân giải và sai số lượng tử hóa tối đa theo mô hình làm tròn gần nhất.
4. Nêu cách kiểm tra qua Elasticsearch mà không chỉ đọc `_source`.

**Gợi ý:** bước phân giải là `0.001`; ở miền thông thường, sai số do lượng tử hóa gần nhất xấp xỉ không quá `0.0005`.

### Bài 3 — Phân biệt kiểu tiền

Một API nhận giá "19.995" USD. Nghiệp vụ yêu cầu giá chỉ có 2 chữ số lẻ và **từ chối** giá cần làm tròn.

1. Vì sao không nên chỉ lưu thẳng `19.995` vào `scaled_float(S=100)`?
2. Viết Java `BigDecimal` validation trả lỗi cho dữ liệu này.
3. Khi nhận "19.99", lưu trong Elasticsearch bằng kiểu nào và giá trị nào?
4. Lưu ý gì khi tổng giá trị trong giỏ hàng có thể lớn hơn 2⁵³?

### Bài 4 — Thử nghiệm mapping và lỗi

Tạo index `numeric-lab` có:

- `stock: integer` với `coerce=false`.
- `price_minor: long`.
- `score: scaled_float` với `scaling_factor=100`.

Thử lần lượt gửi `stock: "10"`, `stock: 10`, `price_minor: 3000000000` và `score: 4.876`. Xác định request nào lỗi, vì sao, và cách kiểm tra giá trị số được dùng cho sort.

### Bài 5 — Search và aggregation

Thiết kế Query DSL tìm sản phẩm có tên liên quan “tai nghe”, giá không quá 2 triệu đồng và còn tồn kho; sắp xếp theo `_score` rồi `price_minor`. Thêm aggregation `avg` trên `rating` và `stats` trên `price_minor`.

Giải thích vì sao `avg` của rating có thể khác phép trung bình tính trên raw `_source` và vì sao không dùng kết quả `sum` làm cơ sở quyết toán.

### Bài 6 — Chuyển kiểu field khi sản phẩm mở rộng

Index `products-v1` có `rating: float`. Sau khi đánh giá, nhóm muốn dùng `scaled_float(S=100)` và lưu giá bằng `price_minor: long` thay cho `price: double`.

Mô tả các bước: index v2, mapping, chuyển giá, reindex, kiểm tra dữ liệu, đồng bộ các thay đổi trong lúc chuyển, chuyển read/write alias và rollback. Nêu các phép thử cần thiết với giá trị sát ranh giới, âm, vượt miền và field null.

### Bài 7 — Tư duy hệ thống

Một dashboard có số lần đo nhiệt độ triệu bản ghi/ngày và API thanh toán có số tiền thuế. Hai hệ thống đều dùng số thập phân.

- Giải thích vì sao “cả hai đều là số có phần lẻ” **không đủ** để chọn cùng một mapping.
- Khi nào dữ liệu cảm biến có thể dùng `scaled_float`?
- Khi nào API thanh toán cần `BigDecimal` + `long` và tính tổng trong RDBMS?
- Đề xuất metrics để chứng minh thiết kế vừa đúng vừa đủ hiệu năng.

## 14. Kiến thức cần ghi nhớ

- **Số nguyên** (`integer`/`long`/`unsigned_long`...) phù hợp với số đếm, đơn vị nhỏ nhất và giá trị cần giữ chính xác theo đơn vị, miễn nằm trong phạm vi kiểu và client bảo toàn khi truyền dữ liệu.
- **Số thực nhị phân** (`half_float`/`float`/`double`) phù hợp với đại lượng gần đúng; không đồng nghĩa phép tính thập phân chính xác tuyệt đối.
- **`scaled_float`** mã hóa giá trị theo `round(x × scaling_factor)`, vì vậy **độ phân giải và giới hạn miền** phải được thiết kế, đo và kiểm chứng.
- **Mapping là hợp đồng dữ liệu**: xác định kiểu, đơn vị, độ chính xác, xử lý input sai, và kiểm thử cả indexing lẫn query/aggregation.
- **Tiền và giao dịch** cần quy tắc làm tròn minh bạch, biểu diễn chuẩn phù hợp và nguồn dữ liệu có thẩm quyền; Elasticsearch chủ yếu phục vụ truy hồi/analytics với độ tươi và tính toán tương ứng.

Khi lựa chọn kiểu số trong Elasticsearch, hãy bắt đầu bằng câu hỏi: **Giá trị này đo lường điều gì, độ chính xác nào là bắt buộc, và điều gì xảy ra khi mất một đơn vị nhỏ nhất?** Từ đó mới lựa chọn `long`, `double` hay `scaled_float`, kiểm thử trên dữ liệu thực và tích hợp an toàn với Java/Spring Data Elasticsearch.
