# Thứ tự byte và chuyển đổi khi trao đổi dữ liệu

Một giá trị số có thể được hiểu giống nhau ở hai chương trình nhưng được lưu thành các byte theo thứ tự khác nhau. Nếu một chương trình gửi trực tiếp vùng nhớ của mình cho chương trình khác mà không thống nhất cách biểu diễn, bên nhận có thể đọc sai giá trị dù từng byte đều được truyền nguyên vẹn.

Khái niệm **thứ tự byte (byte order/endianness)** mô tả thứ tự các byte của một giá trị nhiều byte. Khi trao đổi dữ liệu, hai bên cần thống nhất **biểu diễn trên đường truyền hoặc trong tệp**, rồi chuyển đổi giữa biểu diễn đó với cách lưu trữ nội bộ của mỗi bên. Công việc này là một phần của runtime và môi trường thực thi nói chung, không gắn riêng với một ngôn ngữ lập trình.

Bài học thuộc chương **Biểu diễn dữ liệu** của **RUNTIME_FUNDAMENTALS**. Trọng tâm là cách phần mềm biểu diễn, chuyển đổi và trao đổi dữ liệu giữa các tiến trình, thiết bị hoặc máy khác nhau.

## 1. Một giá trị và chuỗi byte của nó

Máy tính lưu dữ liệu dưới dạng bit. Tám bit thường tạo thành một **byte**. Một giá trị số rộng hơn một byte cần nhiều byte để biểu diễn.

Ví dụ, xét số nguyên không dấu 32 bit:

```text
Giá trị: 0x12345678

Byte có trọng số cao nhất -> thấp nhất:
  0x12  0x34  0x56  0x78

Byte có trọng số thấp nhất -> cao nhất:
  0x78  0x56  0x34  0x12
```

Hai dãy byte trên biểu diễn **cùng một giá trị số** nếu bên đọc biết thứ tự byte được dùng. Nếu bên nhận giả định sai thứ tự, giá trị thu được sẽ khác.

Đối với dữ liệu chỉ dài một byte, không có sự khác biệt endianness vì chỉ có một byte. Thứ tự byte chỉ trở thành vấn đề khi một giá trị hoặc trường dữ liệu gồm nhiều byte.

## 2. Big-endian và little-endian

Hai quy ước byte order phổ biến:

- **Big-endian:** byte có trọng số cao nhất (most significant byte, MSB) được đặt ở địa chỉ thấp nhất hoặc truyền trước trong biểu diễn byte tuần tự.
- **Little-endian:** byte có trọng số thấp nhất (least significant byte, LSB) được đặt ở địa chỉ thấp nhất hoặc xuất hiện trước trong biểu diễn byte tuần tự.

Với giá trị `0x12345678` gồm bốn byte:

| Offset | Big-endian | Little-endian |
| --- | --- | --- |
| +0 | `0x12` | `0x78` |
| +1 | `0x34` | `0x56` |
| +2 | `0x56` | `0x34` |
| +3 | `0x78` | `0x12` |

Sơ đồ:

```mermaid
flowchart LR
    V["Giá trị 32 bit: 0x12345678"]
    V --> B["Big-endian"]
    V --> L["Little-endian"]
    B --> B1["12 34 56 78"]
    L --> L1["78 56 34 12"]
```

### 2.1. Big-endian

Byte quan trọng nhất đứng trước. Khi nhìn dãy byte theo thứ tự tăng dần của địa chỉ hoặc theo thứ tự truyền, ta thường đọc được các chữ số từ phần cao xuống phần thấp.

### 2.2. Little-endian

Byte ít quan trọng nhất đứng trước. Cách này phổ biến trên nhiều kiến trúc CPU hiện đại, nhưng không thể giả định mọi thiết bị đều dùng nó.

### 2.3. Byte order không phải thứ tự bit

Endianness nói về **thứ tự các byte**, không phải thứ tự bit bên trong từng byte. Ví dụ byte `0x12` vẫn có mẫu bit `00010010` theo cách viết thông thường; big-endian/little-endian không tự đảo các bit đó.

## 3. Vì sao endianness quan trọng khi trao đổi dữ liệu?

Trong cùng một tiến trình, phần lớn thao tác số học sử dụng quy ước dữ liệu mà CPU và môi trường thực thi hỗ trợ. Nhưng khi dữ liệu rời khỏi ngữ cảnh nội bộ, bên nhận có thể có cách lưu trữ khác.

Các tình huống thường gặp:

- Hai máy có kiến trúc CPU khác nhau gửi dữ liệu qua mạng.
- Hai tiến trình trao đổi vùng nhớ hoặc tệp nhị phân.
- Thiết bị ngoại vi và CPU dùng quy ước byte order khác nhau.
- Một chương trình đọc tệp được tạo trên nền tảng khác.
- Một hệ thống lưu dữ liệu để nhiều phiên bản phần mềm có thể đọc lại.

Nếu bên gửi lấy bốn byte từ vùng nhớ little-endian rồi gửi nguyên trạng, còn bên nhận diễn giải chúng theo big-endian, giá trị sẽ bị đảo cách hiểu.

Ví dụ:

```text
Giá trị cần trao đổi: 0x12345678

Bên gửi little-endian lưu trong bộ nhớ:
  78 56 34 12

Gửi nguyên bốn byte:
  78 56 34 12

Bên nhận đọc như big-endian:
  0x78563412   <- sai với giá trị ban đầu
```

Đường truyền đã chuyển đủ byte; lỗi nằm ở **quy ước diễn giải**.

## 4. Host byte order và wire byte order

Để tránh phụ thuộc kiến trúc máy gửi, giao thức trao đổi thường định nghĩa một thứ tự byte cố định, gọi là **wire byte order** hoặc **network byte order** trong ngữ cảnh mạng.

- **Host byte order:** thứ tự byte mà nền tảng/CPU dùng khi lưu giá trị nhiều byte trong bộ nhớ.
- **Wire byte order:** thứ tự byte được quy định cho trường dữ liệu khi truyền qua kênh.
- **File byte order:** thứ tự byte được quy định trong định dạng tệp nhị phân.

Trong nhiều giao thức mạng truyền thống, **network byte order là big-endian**. Đây là quy ước phổ biến, không có nghĩa mọi định dạng dữ liệu mạng hiện đại đều bắt buộc dùng big-endian. Giao thức cụ thể phải nói rõ thứ tự byte của từng trường.

Luồng chuyển đổi khái quát:

```mermaid
flowchart LR
    A["Giá trị nội bộ<br/>host representation"] --> B["Chuyển sang wire format"]
    B --> C["Byte sequence theo giao thức"]
    C --> D["Nhận và kiểm tra byte sequence"]
    D --> E["Giải mã theo wire format"]
    E --> F["Giá trị nội bộ của bên nhận"]
```

Điểm quan trọng: **chuyển đổi phải dựa trên đặc tả giao thức**, không dựa vào suy đoán rằng máy kia cùng kiến trúc hoặc cùng cách lưu trữ.

## 5. Chuyển đổi byte order

Giả sử giao thức quy định số nguyên 32 bit theo big-endian. Trên một máy little-endian, chương trình cần chuyển giá trị nội bộ sang chuỗi byte big-endian trước khi gửi.

### 5.1. Chuyển từ giá trị sang byte

Với giá trị 32 bit `0x12345678`, có thể lấy từng byte theo vị trí bit:

```text
byte[0] = (value >> 24) & 0xFF  -> 0x12
byte[1] = (value >> 16) & 0xFF  -> 0x34
byte[2] = (value >>  8) & 0xFF  -> 0x56
byte[3] =  value        & 0xFF  -> 0x78
```

Đây là phép mô tả khái niệm. Khi triển khai, cần bảo đảm phép dịch bit và kiểu số được định nghĩa phù hợp, đặc biệt với kiểu có dấu hoặc độ rộng khác nhau.

### 5.2. Chuyển từ byte sang giá trị

Nếu nhận bốn byte big-endian `12 34 56 78`, có thể ghép lại:

```text
value = (byte[0] << 24)
      | (byte[1] << 16)
      | (byte[2] <<  8)
      |  byte[3]

Kết quả: 0x12345678
```

Trong hệ thống thật, nên dùng API chuyển đổi byte order hoặc bộ giải mã theo định dạng đã được kiểm chứng nếu nền tảng cung cấp. Tự ghép byte có thể hữu ích khi cần hiểu nguyên tắc, nhưng phải kiểm tra kích thước buffer, độ rộng số, dấu và tràn số.

### 5.3. Hoán đổi byte (byte swap)

**Byte swap** đảo thứ tự các byte trong một giá trị nhiều byte. Với ví dụ 32 bit:

```text
0x12345678  ->  0x78563412
```

Byte swap là một thao tác có ích khi chuyển đổi giữa hai byte order đối nghịch. Tuy nhiên, **không phải lúc nào cũng cần swap**: nếu host và wire order đã giống nhau, việc chuyển đổi có thể chỉ là sao chép hoặc không cần thao tác bổ sung. Cũng không nên swap toàn bộ buffer nếu buffer chứa nhiều loại trường hoặc trường có độ dài khác nhau.

## 6. Ví dụ số cổng mạng

Giả sử một giao thức quy định trường cổng là số nguyên không dấu 16 bit theo network byte order (big-endian). Cổng có giá trị thập phân 4660, tức `0x1234`.

| Byte | Giá trị |
| --- | --- |
| Byte đầu tiên | `0x12` |
| Byte thứ hai | `0x34` |

Trên máy little-endian, biểu diễn nội bộ 16 bit có thể nằm trong bộ nhớ là `34 12`. Trước khi ghi ra giao thức, chương trình phải tạo dãy byte `12 34`. Bên nhận đọc theo big-endian sẽ khôi phục được giá trị 4660.

Các API hệ thống có thể cung cấp hàm chuyển đổi host/network cho số 16 bit và 32 bit. Tên hàm cụ thể phụ thuộc nền tảng, nhưng nguyên tắc không đổi: **chuyển đúng trường số theo quy ước giao thức**.

## 7. Endianness không phải toàn bộ định dạng dữ liệu

Đổi thứ tự byte chỉ giải quyết một phần vấn đề. Để trao đổi dữ liệu đúng, hai bên còn phải thống nhất những thuộc tính khác.

| Thuộc tính | Câu hỏi cần thống nhất | Ví dụ |
| --- | --- | --- |
| Độ rộng trường | Bao nhiêu bit/byte? | Số nguyên 16, 32 hay 64 bit |
| Signedness | Có dấu hay không dấu? | `-1` khác với số không dấu lớn nhất |
| Byte order | Byte nào đứng trước? | Big-endian hay little-endian |
| Biểu diễn số thực | Dùng chuẩn nào? | IEEE 754 binary32 hoặc binary64 |
| Encoding văn bản | Byte được giải mã thành ký tự theo bảng nào? | UTF-8 |
| Độ dài và framing | Làm sao biết trường kết thúc? | Length prefix hoặc delimiter |
| Alignment/padding | Có byte đệm giữa các trường không? | Struct trong bộ nhớ |
| Version/schema | Cách hiểu trường thay đổi theo phiên bản nào? | Version 1 và version 2 |
| Đơn vị và miền giá trị | Con số biểu diễn đại lượng gì? | Millisecond hay second |

Một buffer có byte order đúng vẫn có thể bị hiểu sai nếu bên nhận nhầm trường 32 bit thành 64 bit, hiểu số có dấu thành không dấu hoặc diễn giải timestamp theo đơn vị khác.

## 8. Số nguyên có dấu và số thực

### 8.1. Số nguyên có dấu

Nhiều hệ thống hiện đại dùng biểu diễn **two's complement** cho số nguyên có dấu. Trong cách biểu diễn đó, cùng một chuỗi bit có thể được diễn giải thành số âm hoặc số dương tùy kiểu và độ rộng.

Khi thiết kế giao thức, phải quy định:

- Trường có dấu hay không dấu.
- Độ rộng chính xác.
- Cách biểu diễn số âm nếu không dùng quy ước phổ biến.
- Byte order của toàn bộ trường.

Ví dụ, giá trị `-2` ở dạng two's complement 16 bit là `0xFFFE`. Theo big-endian, hai byte là `FF FE`; theo little-endian, hai byte là `FE FF`. Nếu bên nhận dùng kiểu không dấu 16 bit, cùng bit pattern có thể được diễn giải thành 65534 thay vì -2.

### 8.2. Số thực dấu phẩy động

Nếu giao thức trao đổi số thực, cần quy định định dạng, chẳng hạn **IEEE 754 binary32** hoặc **binary64**, cùng byte order của trường. Không nên giả định mọi nền tảng có cùng biểu diễn số thực, quy tắc NaN, infinity hoặc cách xử lý giá trị đặc biệt.

Đổi byte order không biến một định dạng số thực thành định dạng khác. Nếu một hệ thống dùng định dạng số thực không tương thích, cần chuyển đổi giá trị theo quy tắc số học, không chỉ đảo byte.

### 8.3. Không nhầm số với chuỗi ký tự của số

Số nguyên 4660 có thể được gửi dưới dạng:

- Hai byte nhị phân: `12 34` theo big-endian 16 bit.
- Chuỗi ký tự UTF-8 `"4660"`: bốn byte ASCII tương ứng.

Đây là hai định dạng hoàn toàn khác. Chuỗi ký tự không có endianness của số nguyên 16 bit; nó có encoding văn bản.

## 9. Chuỗi văn bản và encoding

Văn bản cũng được trao đổi dưới dạng byte. Bên gửi và bên nhận phải thống nhất **character encoding**.

Ví dụ, UTF-8 biểu diễn ký tự bằng một đến bốn byte. Một chuỗi UTF-8 là một dãy byte theo quy tắc encoding, không phải một mảng số nguyên 16 bit cần đảo endian như thể mỗi hai byte là một ký tự.

Khi xử lý chuỗi, cần xác định:

- Encoding nào được dùng (ví dụ UTF-8).
- Độ dài tính theo byte hay số ký tự.
- Có byte kết thúc null hay dùng length prefix.
- Cách xử lý chuỗi không hợp lệ.
- Quy tắc chuẩn hóa Unicode nếu dữ liệu cần so sánh theo dạng văn bản tương đương.

**Không đảo byte tùy tiện trong chuỗi UTF-8.** Việc đảo thứ tự byte có thể phá vỡ mã hóa và làm dữ liệu không còn giải mã được.

## 10. Struct, alignment và padding

Một cấu trúc dữ liệu trong bộ nhớ có thể chứa nhiều trường:

```text
struct OrderHeader:
    version:  8 bit
    flags:    8 bit
    length:  32 bit
    order_id: 64 bit
```

Trên một nền tảng, compiler hoặc cơ chế bố trí dữ liệu có thể chèn **padding bytes** để căn chỉnh trường theo yêu cầu kiến trúc. Kích thước và offset trường có thể khác giữa compiler, ABI hoặc cấu hình đóng gói.

Vì vậy, gửi nguyên vùng nhớ của struct qua mạng hoặc ghi trực tiếp ra tệp có thể không portable:

- Padding có thể khác hoặc chứa byte chưa khởi tạo.
- Kích thước kiểu có thể khác.
- Byte order của trường số có thể khác.
- Con trỏ và handle chỉ có ý nghĩa trong tiến trình tạo ra chúng.
- Bit-field có thể có quy tắc bố trí phụ thuộc compiler/ABI.

**Cách an toàn hơn:** định nghĩa wire format riêng với offset, độ rộng, byte order và encoding rõ ràng; serialize từng trường theo đặc tả thay vì gửi nguyên cấu trúc nội bộ.

## 11. Serialization và deserialization

**Serialization** là chuyển dữ liệu nội bộ thành một biểu diễn có thể lưu trữ hoặc truyền đi. **Deserialization** là phân tích biểu diễn đó và dựng lại dữ liệu trong môi trường nhận.

Quy trình tổng quát:

```mermaid
flowchart TD
    A["Đối tượng / trạng thái nội bộ"] --> B["Kiểm tra schema và giá trị"]
    B --> C["Serialize từng trường"]
    C --> D["Wire/file representation"]
    D --> E["Nhận byte và kiểm tra giới hạn"]
    E --> F["Parse header / framing"]
    F --> G["Decode theo kiểu, byte order, encoding"]
    G --> H["Validate dữ liệu"]
    H --> I["Dữ liệu nội bộ bên nhận"]
```

Một định dạng trao đổi nên mô tả tối thiểu:

1. **Cấu trúc:** trường nào xuất hiện và theo thứ tự nào.
2. **Kiểu và độ rộng:** mỗi trường là số nguyên, số thực, chuỗi hay byte array; có bao nhiêu byte.
3. **Byte order:** áp dụng cho trường nào và dùng quy ước gì.
4. **Framing:** độ dài thông điệp, delimiter hoặc cơ chế phân tách.
5. **Encoding:** cách giải mã văn bản hoặc dữ liệu có cấu trúc.
6. **Versioning:** cách thêm, bỏ hoặc đổi nghĩa trường.
7. **Validation:** miền giá trị, giới hạn kích thước và điều kiện hợp lệ.

### 11.1. Ví dụ wire format

Giả sử một thông điệp tạo đơn có cấu trúc:

| Offset | Kích thước | Trường | Quy ước |
| --- | --- | --- | --- |
| 0 | 1 byte | Version | Số không dấu |
| 1 | 1 byte | Message type | Số không dấu |
| 2 | 2 byte | Payload length | Unsigned 16-bit, big-endian |
| 4 | 4 byte | Order ID | Unsigned 32-bit, big-endian |
| 8 | N byte | Payload | UTF-8 theo schema đã định nghĩa |

Ví dụ, version = 1, message type = 2, payload length = 5 và order ID = 4660:

```text
01 02 00 05 00 00 12 34 [5 byte payload]
```

Các trường số nhiều byte đều theo big-endian. Payload là UTF-8 nên không áp dụng byte swap như trường số nguyên.

## 12. Kiểm tra dữ liệu không tin cậy

Bên nhận không nên coi mọi byte nhận được là hợp lệ. Dữ liệu có thể bị cắt cụt, sai phiên bản, lỗi encoding hoặc được tạo có chủ ý để làm tiêu tốn tài nguyên.

Các kiểm tra quan trọng:

- Buffer có đủ byte cho header và trường bắt buộc không?
- Độ dài payload có vượt giới hạn cho phép không?
- Phép cộng offset + length có tràn số không?
- Kiểu trường và byte order có đúng theo version không?
- Giá trị có nằm trong miền hợp lệ không?
- Chuỗi có encoding hợp lệ và có giới hạn độ dài không?
- Có trường bắt buộc bị thiếu hoặc trường không được hỗ trợ không?
- Có thể phát hiện dữ liệu thừa, dữ liệu bị lặp hoặc thông điệp sai thứ tự không?

Không cấp phát một buffer lớn chỉ vì header khai báo một độ dài rất lớn. Hãy kiểm tra giới hạn và phép tính trước khi cấp phát hoặc truy cập.

### 12.1. Versioning và tương thích

Khi định dạng thay đổi, bên nhận cần biết cách diễn giải:

- **Backward compatibility:** phiên bản mới có thể đọc dữ liệu cũ theo quy tắc đã định.
- **Forward compatibility:** phiên bản cũ có thể bỏ qua trường mới nếu định dạng và chính sách cho phép.
- **Breaking change:** thay đổi kiểu, byte order hoặc ý nghĩa trường có thể khiến dữ liệu cũ không còn đọc đúng.

Một trường version trong header giúp chọn đúng parser/schema. Không nên tái sử dụng một mã trường với ý nghĩa khác mà không có cơ chế phân biệt phiên bản.

## 13. Shared memory và dữ liệu nhị phân giữa tiến trình

Endianness cũng quan trọng khi nhiều tiến trình cùng truy cập một vùng nhớ chia sẻ. Nếu các tiến trình chạy trên cùng một máy và cùng kiến trúc, host byte order thường giống nhau; nhưng vẫn phải thống nhất layout, alignment, kích thước kiểu và quy tắc đồng bộ.

Nếu shared memory được dùng như định dạng bền vững hoặc có thể được mở bởi tiến trình trên kiến trúc khác, nên định nghĩa representation rõ ràng giống wire format:

- Lưu số theo byte order cố định.
- Dùng offset tương đối thay vì con trỏ ảo của một tiến trình.
- Định nghĩa version và kích thước cấu trúc.
- Đồng bộ việc ghi/đọc để không thấy dữ liệu đang cập nhật.
- Kiểm tra dữ liệu sau khi tiến trình khác khởi tạo hoặc phục hồi vùng nhớ.

**Shared memory không tự biến dữ liệu thành portable.** Nó chỉ cung cấp một vùng truy cập chung; các bên vẫn cần thống nhất cách diễn giải byte.

## 14. Các nhầm lẫn thường gặp

**“Big-endian là thứ tự bit đảo ngược.”** Không đúng. Endianness nói về thứ tự byte của giá trị nhiều byte, không phải đảo bit trong từng byte.

**“Máy little-endian gửi dữ liệu thì phải đảo toàn bộ gói.”** Không đúng. Chỉ chuyển đổi các trường có quy định byte order khác host order; chuỗi, byte array và trường một byte không được đảo tùy tiện.

**“Network byte order luôn là big-endian cho mọi giao thức.”** Không đúng. Big-endian là quy ước phổ biến trong nhiều giao thức truyền thống; phải đọc đặc tả của giao thức cụ thể.

**“Hai máy đều little-endian thì có thể gửi nguyên struct.”** Chưa chắc. Alignment, padding, kích thước kiểu, ABI, con trỏ và version có thể khác.

**“UTF-8 cũng cần byte swap theo endian.”** Không đúng. UTF-8 là encoding theo chuỗi byte; không đảo byte của chuỗi như số nguyên nhiều byte.

**“Đổi byte order là đủ để chuyển mọi định dạng.”** Không đúng. Còn cần kiểu, signedness, độ rộng, encoding, framing, alignment và schema.

## 15. Tự kiểm tra

**Câu 1.** Giá trị 32 bit `0x12345678` được biểu diễn thành byte nào theo big-endian?

**Trả lời:** `12 34 56 78`, từ byte có trọng số cao nhất tới thấp nhất.

**Câu 2.** Cùng giá trị trên được lưu theo little-endian như thế nào?

**Trả lời:** `78 56 34 12`, byte có trọng số thấp nhất đứng trước.

**Câu 3.** Một chương trình little-endian gửi trường số nguyên 16 bit theo network byte order. Nó cần làm gì?

**Trả lời:** Serialize trường thành hai byte theo quy ước network byte order (thường là big-endian trong giao thức mạng truyền thống), không gửi nguyên byte order nội bộ.

**Câu 4.** Có nên đảo thứ tự byte của chuỗi UTF-8 trước khi gửi sang máy khác không?

**Trả lời:** Không. Giữ nguyên chuỗi byte UTF-8 và giải mã theo encoding đã thống nhất.

**Câu 5.** Vì sao gửi nguyên vùng nhớ của struct có thể gây lỗi dù hai máy cùng endianness?

**Trả lời:** Vì padding, alignment, kích thước kiểu, ABI, con trỏ và version cấu trúc có thể khác.

**Câu 6.** Một header khai báo payload dài 4 GB nhưng buffer thực nhận chỉ có 20 byte. Bên nhận nên làm gì?

**Trả lời:** Từ chối hoặc chờ nhận đủ theo giới hạn và timeout đã định; không cấp phát hoặc đọc vượt giới hạn chỉ dựa trên length chưa được kiểm tra.

**Ghi nhớ:** **Endianness** quy định thứ tự byte của giá trị nhiều byte. Khi trao đổi dữ liệu, hãy xác định rõ **wire/file format**, rồi serialize và deserialize từng trường theo đúng độ rộng, signedness, byte order, encoding, framing và version. Đừng gửi nguyên cấu trúc bộ nhớ nội bộ nếu chưa có hợp đồng layout chung; dữ liệu chỉ đúng khi cả bên gửi và bên nhận cùng hiểu nó theo một quy ước.
