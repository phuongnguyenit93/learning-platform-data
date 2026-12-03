# Căn chỉnh, phần đệm và bố trí cấu trúc dữ liệu

## 1. Vì sao cùng một dữ liệu lại chiếm nhiều byte hơn dự kiến?

Khi một chương trình lưu nhiều trường dữ liệu cạnh nhau, ta thường hình dung các trường được đặt sát nhau trong bộ nhớ. Trên thực tế, hệ thống có thể chèn những byte không mang giá trị nghiệp vụ vào giữa các trường hoặc ở cuối cấu trúc. Những byte đó gọi là **padding (phần đệm)**. Chúng thường xuất hiện để bảo đảm **alignment (căn chỉnh)**, giúp CPU và runtime truy cập dữ liệu theo những ràng buộc của kiến trúc và ABI.

Ví dụ, một cấu trúc có một trường 1 byte, tiếp theo là trường số nguyên 4 byte và trường số thực 8 byte. Nếu các trường cần được căn chỉnh lần lượt theo 1, 4 và 8 byte, bố trí bộ nhớ có thể cần các khoảng trống giữa chúng. Tổng kích thước cấu trúc vì thế có thể lớn hơn tổng kích thước các trường.

Bài học thuộc chương **Biểu diễn dữ liệu** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Ta tập trung vào cách dữ liệu được bố trí trong bộ nhớ, vì sao alignment và padding xuất hiện, ảnh hưởng tới hiệu năng và khả năng tương thích, cũng như cách kiểm tra và thiết kế cấu trúc phù hợp.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Alignment** | Yêu cầu hoặc thuộc tính về địa chỉ bắt đầu của dữ liệu; ví dụ căn chỉnh 8 byte thường nghĩa là địa chỉ chia hết cho 8 |
| **Padding** | Byte đệm được chèn vào để đáp ứng alignment hoặc quy tắc bố trí |
| **Member offset** | Độ lệch tính từ đầu cấu trúc tới vị trí một trường |
| **Structure layout** | Cách các trường và phần đệm được sắp xếp trong vùng nhớ |
| **Alignment requirement** | Mức căn chỉnh cần đáp ứng cho kiểu hoặc đối tượng |
| **Array stride** | Khoảng cách byte từ phần tử này tới phần tử kế tiếp trong mảng |
| **ABI** | Quy ước nhị phân quy định cách dữ liệu, lời gọi hàm và các thành phần phần mềm tương tác |

**Kích thước trường cộng lại không nhất thiết bằng kích thước cấu trúc.** Kích thước và alignment thực tế phụ thuộc kiến trúc, ABI, compiler, tùy chọn build và các thuộc tính của kiểu dữ liệu.

## 2. Alignment là gì?

### 2.1. Địa chỉ được căn chỉnh

Một vùng dữ liệu được căn chỉnh theo `A` byte khi địa chỉ bắt đầu của nó là bội số của `A`. Ví dụ, nếu một đối tượng cần alignment 8 byte, các địa chỉ như `0x1000`, `0x1008`, `0x1010` đáp ứng yêu cầu đó; `0x1004` thì không.

Có thể biểu diễn điều kiện:

\[
address \bmod A = 0
\]

Trong đó `A` thường là số dương theo quy ước của nền tảng. Alignment không nói dữ liệu có giá trị gì hoặc có bao nhiêu byte; nó nói **địa chỉ mà dữ liệu bắt đầu phải đáp ứng điều kiện nào**.

### 2.2. Vì sao phần cứng quan tâm alignment?

CPU và hệ thống bộ nhớ xử lý dữ liệu theo những đơn vị và đường truyền nhất định. Truy cập đã căn chỉnh có thể giúp:

- Đơn giản hóa việc giải mã và thực hiện load/store.
- Tránh một số lần truy cập phải chạm qua hai đơn vị dữ liệu hoặc hai cache line.
- Đáp ứng yêu cầu của một số lệnh hoặc kiến trúc.
- Hỗ trợ thao tác nguyên tử theo giới hạn alignment được quy định.
- Tăng hiệu quả truy cập dữ liệu vector/SIMD trên những nền tảng có yêu cầu tương ứng.

Không phải mọi CPU đều xử lý truy cập không căn chỉnh giống nhau. Một số kiến trúc hỗ trợ unaligned load/store trong nhiều trường hợp; một số lệnh hoặc kiến trúc có thể yêu cầu alignment cụ thể và phát sinh lỗi nếu vi phạm. Ngay cả khi CPU hỗ trợ, truy cập không căn chỉnh có thể chậm hơn, đặc biệt khi dữ liệu vượt qua ranh giới word, cache line hoặc trang nhớ.

### 2.3. Alignment của kiểu và alignment của đối tượng

Một kiểu dữ liệu có thể có alignment mặc định do ABI quy định. Khi tạo một đối tượng thuộc kiểu đó, compiler/runtime phải đặt nó ở vị trí đáp ứng alignment cần thiết. Nếu đối tượng là thành viên của cấu trúc, bố trí cấu trúc phải bảo đảm vị trí của thành viên cũng đáp ứng yêu cầu tương ứng.

Ví dụ thường gặp trên một số ABI 64-bit:

| Kiểu minh họa | Kích thước thường gặp | Alignment thường gặp |
|---|---:|---:|
| Byte/character | 1 byte | 1 byte |
| Số nguyên 32-bit | 4 byte | 4 byte |
| Số nguyên 64-bit | 8 byte | 8 byte |
| Số thực 64-bit | 8 byte | 8 byte |

Đây chỉ là ví dụ phổ biến, **không phải bảng kích thước/alignment bắt buộc trên mọi hệ thống**. Một số ABI căn chỉnh kiểu 64-bit khác nhau, và vector type có thể cần alignment lớn hơn nhiều.

## 3. Padding xuất hiện ở đâu?

Padding thường có hai dạng trong cấu trúc:

1. **Internal padding:** byte đệm giữa hai thành viên để thành viên kế tiếp bắt đầu tại địa chỉ căn chỉnh phù hợp.
2. **Tail padding:** byte đệm ở cuối cấu trúc để kích thước toàn cấu trúc đáp ứng alignment của chính cấu trúc, đặc biệt quan trọng khi tạo mảng các cấu trúc.

### 3.1. Ví dụ có internal padding

Giả sử một ABI minh họa quy định:

- `byte`: kích thước 1, alignment 1.
- `int32`: kích thước 4, alignment 4.
- `float64`: kích thước 8, alignment 8.

Với cấu trúc:

~~~text
Record:
    byte    flag
    int32   count
    float64 value
~~~

Bố trí có thể là:

~~~text
Offset  Kích thước  Nội dung
0       1           flag
1..3    3           internal padding
4..7    4           count
8..15   8           value
-------------------------------
Tổng                 16 byte
~~~

Trường `count` bắt đầu ở offset 4 và `value` ở offset 8, đều đáp ứng alignment giả định. Nếu không có 3 byte đệm sau `flag`, `count` sẽ bắt đầu ở offset 1 và không được căn chỉnh 4 byte.

### 3.2. Ví dụ có tail padding

~~~text
SmallRecord:
    float64 value
    byte    flag
~~~

Với giả định `float64` có alignment 8 và `byte` có alignment 1, bố trí có thể là:

~~~text
Offset  Nội dung
0..7    value
8       flag
9..15   tail padding
--------------------
sizeof(SmallRecord) = 16
alignment           = 8
~~~

Hai trường chỉ chiếm 9 byte, nhưng cấu trúc có thể chiếm 16 byte. Tail padding bảo đảm khi đặt phần tử tiếp theo trong mảng ở offset 16, trường `value` của phần tử tiếp theo vẫn được căn chỉnh 8 byte.

### 3.3. Quy tắc tính layout khái quát

Một thuật toán bố trí đơn giản có thể được hình dung:

1. Bắt đầu tại offset 0.
2. Với mỗi trường theo thứ tự khai báo, làm tròn offset hiện tại lên bội số alignment của trường.
3. Đặt trường tại offset đó.
4. Tăng offset theo kích thước trường.
5. Sau trường cuối, làm tròn tổng kích thước lên alignment của cấu trúc.

Hàm làm tròn lên:

\[
align\_up(x, A) = \left\lceil \frac{x}{A} \right\rceil \times A
\]

Đối với cấu trúc thông thường, alignment của cấu trúc thường ít nhất bằng alignment lớn nhất trong các thành viên, nhưng packing attribute, ABI và kiểu đặc biệt có thể thay đổi quy tắc.

**Đây là mô hình để hiểu padding, không phải thuật toán chuẩn cho mọi ABI.** Compiler còn phải xét base type, bit-field, nested aggregate, explicit alignment, packing và những quy tắc đặc thù.

## 4. Thứ tự thành viên ảnh hưởng tới kích thước cấu trúc

Nếu các trường có alignment khác nhau, thứ tự khai báo có thể làm thay đổi số byte padding. Hãy xét hai thiết kế có cùng trường:

~~~text
Layout A:
    byte    flag
    float64 value
    int32   count

Layout B:
    float64 value
    int32   count
    byte    flag
~~~

Với giả định alignment lần lượt là 1, 8 và 4:

| Trường | Layout A: offset | Layout B: offset |
|---|---:|---:|
| `flag` | 0 | 12 |
| `value` | 8 | 0 |
| `count` | 16 | 8 |
| Kích thước cấu trúc giả định | 24 byte | 16 byte |

Minh họa layout:

~~~text
Layout A (24 byte):
0       flag
1..7    padding
8..15   value
16..19  count
20..23  tail padding

Layout B (16 byte):
0..7    value
8..11   count
12      flag
13..15  tail padding
~~~

Với cùng các trường và cùng ABI giả định, đặt các trường có alignment lớn trước có thể giảm padding. Tuy nhiên, **không được tùy tiện đổi thứ tự trường của một cấu trúc đã là ABI công khai hoặc định dạng dữ liệu tương thích**: thứ tự trường có thể là một phần hợp đồng nhị phân hoặc định dạng lưu trữ.

### 4.1. Khi nào nên sắp xếp lại trường?

Có thể cân nhắc sắp xếp lại khi:

- Cấu trúc là nội bộ của một module và không có bên ngoài phụ thuộc layout.
- Có số lượng đối tượng lớn, khiến vài byte tiết kiệm trên mỗi đối tượng tạo khác biệt đáng kể.
- Các trường có alignment/kích thước khác nhau và việc đổi thứ tự không làm thay đổi ngữ nghĩa.
- Có kiểm tra kích thước và hiệu năng trên các nền tảng đích.

Không nên tự ý đổi thứ tự khi:

- Cấu trúc được trao đổi qua ABI/FFI với thành phần đã build độc lập.
- Cấu trúc được ghi/đọc trực tiếp từ file hoặc gửi qua mạng.
- Có code khác dựa vào offset, binary layout hoặc serialization hiện tại.
- Layout được quy định bởi chuẩn giao thức hoặc thiết bị phần cứng.

## 5. Array stride và tail padding

Một mảng các phần tử cùng kiểu thường đặt các phần tử liên tiếp theo **stride**, tức khoảng cách giữa hai phần tử liền kề:

\[
address(element_i) = base + i \times stride
\]

Với mảng cấu trúc thông thường:

\[
stride = sizeof(element)
\]

Do đó tail padding của một cấu trúc không phải byte thừa vô ích. Nó có thể bảo đảm alignment của phần tử kế tiếp trong mảng.

Ví dụ, nếu `SmallRecord` có kích thước 8 byte:

~~~text
records[0] bắt đầu tại base + 0
records[1] bắt đầu tại base + 8
records[2] bắt đầu tại base + 16
~~~

Nếu cấu trúc chỉ chiếm 5 byte mà không có tail padding, phần tử thứ hai có thể bắt đầu tại base + 5, làm `int32 count` bên trong không còn căn chỉnh theo 4 byte. Quy tắc layout thường tránh điều đó bằng cách làm tròn kích thước cấu trúc.

### 5.1. Ảnh hưởng đến dung lượng mảng

Giả sử một cấu trúc có 24 byte thay vì 16 byte. Với một triệu phần tử, chênh lệch dung lượng là:

\[
(24 - 16) \times 1{,}000{,}000 = 8{,}000{,}000 \text{ byte}
\]

Đó là khoảng 8 MB theo cách tính thập phân. Với hệ thống lưu hàng chục triệu đối tượng, padding có thể ảnh hưởng đáng kể tới RAM, cache footprint và băng thông bộ nhớ.

Tuy vậy, giảm `sizeof` không phải lúc nào cũng tăng tốc. Một layout nhỏ hơn có thể khiến trường thường dùng khó căn chỉnh hoặc làm tăng số lần truy cập. Cần đánh giá **cả dung lượng lẫn mẫu truy cập**.

## 6. Cấu trúc lồng nhau và union

### 6.1. Nested structure

Khi một cấu trúc chứa cấu trúc khác, alignment của thành viên lồng nhau cũng phải được đáp ứng:

~~~text
Header:
    int32  type
    int32  length

Packet:
    byte   version
    Header header
    byte   flags
~~~

Nếu `Header` có alignment 4 và kích thước 8, `header` trong `Packet` cần được đặt ở offset phù hợp. Sau đó trường `flags` nằm sau toàn bộ vùng của `Header`; kích thước tổng có thể còn cần tail padding để đáp ứng alignment của `Packet`.

Một cấu trúc lồng nhau thường được bố trí như một đơn vị có kích thước và alignment riêng. Không thể chỉ cộng kích thước các trường sâu bên trong rồi bỏ qua padding đã có trong cấu trúc con.

### 6.2. Union

**Union** là vùng lưu trữ mà nhiều thành viên dùng chung một vùng nhớ. Kích thước union thường đủ chứa thành viên lớn nhất; alignment của union thường đáp ứng alignment lớn nhất trong các thành viên theo ABI.

~~~text
Value:
    int32 integer_value
    float64 real_value
    byte[16] raw_bytes
~~~

Nếu kích thước thành viên lớn nhất là 16 byte và alignment lớn nhất là 8 theo ABI giả định, union có thể có kích thước 16 và alignment 8. Nếu cần, kích thước cũng có thể được làm tròn theo alignment của union.

Union không tự ghi nhớ thành viên nào hiện đang hợp lệ. Chương trình cần một tag/variant hoặc hợp đồng khác để biết cách diễn giải byte trong vùng nhớ. Đọc một thành viên không phù hợp với trạng thái hiện tại có thể vi phạm quy tắc ngôn ngữ hoặc ABI.

## 7. Packed structure: giảm padding nhưng phải trả giá

### 7.1. Packed layout là gì?

Một số compiler/toolchain cung cấp thuộc tính hoặc chỉ thị để **giảm hoặc loại bỏ padding** giữa các trường. Cách này thường được gọi là packed structure hoặc packed layout.

Ví dụ:

~~~text
PackedRecord:
    byte    flag
    int32   count
    float64 value
~~~

Với packing rất chặt, layout có thể gần như:

~~~text
0       flag
1..4    count
5..12   value
----------------
Tổng 13 byte
~~~

Các trường số nguyên và số thực ở đây có thể không được căn chỉnh theo yêu cầu tự nhiên. Cú pháp và mức hỗ trợ packing phụ thuộc compiler/ABI; đây không phải khả năng giống nhau trên mọi ngôn ngữ hoặc nền tảng.

### 7.2. Rủi ro của truy cập không căn chỉnh

Packed layout có thể gây:

- **Hiệu năng giảm:** CPU có thể phải chia truy cập thành nhiều thao tác hoặc xử lý qua nhiều cache line.
- **Lỗi truy cập:** một số kiến trúc/lệnh yêu cầu alignment cụ thể và có thể fault khi truy cập không căn chỉnh.
- **Hạn chế atomic:** thao tác nguyên tử có thể yêu cầu alignment tự nhiên; trường packed không đảm bảo đáp ứng.
- **Code generation phức tạp:** compiler cần sinh lệnh hoặc chuỗi thao tác phù hợp để đọc/ghi an toàn trên đích.
- **Khó tương tác qua pointer:** địa chỉ trường packed có thể không đáp ứng alignment của kiểu mà code khác kỳ vọng.

Vì vậy, packed structure thường hữu ích ở ranh giới **định dạng byte có quy định chặt**, như header giao thức hoặc cấu trúc file, nhưng cần xử lý cẩn thận. Một cách an toàn hơn có thể là đọc byte vào buffer rồi giải mã từng trường sang biến đã căn chỉnh thay vì ép CPU truy cập trực tiếp một con trỏ không căn chỉnh.

### 7.3. Packed không phải serialization hoàn chỉnh

Packing chỉ điều chỉnh bố trí trường; nó không tự giải quyết:

- Endianness (thứ tự byte).
- Độ rộng kiểu trên mọi nền tảng.
- Cách biểu diễn số thực.
- Bit-field layout.
- Versioning và backward compatibility.
- Con trỏ, handle hoặc giá trị phụ thuộc process.
- Quy tắc kiểm tra dữ liệu không tin cậy.

Một cấu trúc packed trong bộ nhớ không mặc nhiên là định dạng trao đổi portable.

## 8. Cache line, locality và false sharing

Alignment không chỉ quan trọng ở mức word hoặc kiểu dữ liệu. Nó còn có thể ảnh hưởng tới cách dữ liệu tương tác với **cache line**.

### 8.1. Cache line và dữ liệu liền kề

CPU cache thường di chuyển dữ liệu theo các khối gọi là cache line. Kích thước thường gặp trên nhiều CPU hiện đại là 64 byte, nhưng không phải chuẩn bắt buộc cho mọi kiến trúc.

Nếu một cấu trúc nhỏ hơn hoặc bằng cache line, nhiều trường của nó có thể được nạp cùng lúc khi một trường được truy cập. Điều đó có thể cải thiện spatial locality. Ngược lại, nếu các trường thường được dùng cùng nhau bị đặt cách xa, chương trình có thể cần thêm cache line.

### 8.2. False sharing

Hai thread có thể cập nhật hai biến khác nhau nhưng những biến đó nằm trên **cùng một cache line**. Do cơ chế cache coherence, việc ghi từ các core khác nhau có thể khiến dòng cache phải chuyển quyền sở hữu qua lại. Đây gọi là **false sharing**.

~~~text
Một cache line (minh họa):
+-----------------------------------------------+
| counter_A (core 0) | counter_B (core 1)       |
+-----------------------------------------------+
          ghi liên tục       ghi liên tục
~~~

Hai counter không chia sẻ cùng một biến logic, nhưng vẫn tranh chấp ở mức cache line. Có thể cân nhắc padding hoặc căn chỉnh để đặt chúng ở các cache line khác nhau:

~~~text
Cache line A: counter_A + padding
Cache line B: counter_B + padding
~~~

Không nên thêm padding theo phỏng đoán. Việc tăng kích thước có thể làm tăng bộ nhớ và cache footprint; hãy đo contention và xác nhận kích thước cache line/kiến trúc mục tiêu trước.

### 8.3. Alignment và false sharing không phải cùng một vấn đề

- **Alignment của kiểu** bảo đảm địa chỉ đáp ứng yêu cầu truy cập của kiểu/ABI.
- **Cache-line alignment** đặt dữ liệu tại ranh giới cache line để kiểm soát locality hoặc tránh false sharing.
- Một biến có thể được căn chỉnh tự nhiên nhưng vẫn chia sẻ cache line với biến của thread khác.
- Padding có thể giải quyết false sharing nhưng không thay thế đồng bộ dữ liệu hoặc atomic operation.

## 9. AoS và SoA: bố trí dữ liệu theo cách truy cập

Khi xử lý nhiều bản ghi, có hai kiểu tổ chức thường gặp:

- **Array of Structures (AoS):** mảng các cấu trúc, mỗi phần tử chứa nhiều trường.
- **Structure of Arrays (SoA):** một mảng riêng cho mỗi trường.

Ví dụ:

~~~text
AoS:
    records = [
        {x, y, velocity},
        {x, y, velocity},
        ...
    ]

SoA:
    x_values = [...]
    y_values = [...]
    velocities = [...]
~~~

| Đặc điểm | AoS | SoA |
|---|---|---|
| Truy cập mọi trường của một bản ghi | Thường thuận tiện vì các trường nằm gần nhau | Cần truy cập nhiều mảng |
| Chỉ xử lý một trường trên nhiều bản ghi | Có thể tải cả những trường không cần | Dữ liệu cần dùng nằm liên tiếp trong một mảng |
| Vectorization/SIMD | Có thể cần gather hoặc xử lý layout | Thường thuận lợi hơn cho thao tác trên một trường liên tục |
| Cấp phát và quản lý | Một vùng/mảng bản ghi | Nhiều vùng/mảng theo trường |
| Phù hợp | Xử lý từng đối tượng với nhiều thuộc tính | Xử lý hàng loạt theo từng thuộc tính |

AoS/SoA là lựa chọn **data layout**, không phải quy tắc về padding. Cả hai vẫn phải đáp ứng alignment cho kiểu và nền tảng; SoA có thể giúp giảm tải dữ liệu không cần thiết, còn AoS có thể tăng locality khi các trường của cùng một bản ghi luôn được sử dụng cùng nhau.

## 10. Padding và ABI: vì sao layout có thể ảnh hưởng tương thích nhị phân?

### 10.1. Struct layout là một phần của ABI

Khi hai module được biên dịch độc lập cùng trao đổi một cấu trúc qua hàm hoặc vùng nhớ dùng chung, chúng phải thống nhất:

- Kích thước của từng trường.
- Alignment của kiểu và cấu trúc.
- Offset của từng trường.
- Padding và quy tắc packing.
- Cách biểu diễn enum, bit-field, con trỏ và các kiểu đặc biệt.
- Quy ước truyền/nhận cấu trúc qua ABI.

Nếu hai bên hiểu layout khác nhau, một module có thể đọc nhầm trường hoặc ghi đè dữ liệu khác. Ví dụ, module A nghĩ `value` nằm ở offset 8 nhưng module B đặt nó ở offset 4; giao tiếp nhị phân sẽ sai dù cả hai cùng hiểu tên trường.

### 10.2. Thay đổi cấu trúc có thể phá ABI

Thêm trường, đổi kiểu, đổi thứ tự, thay packing hoặc đổi alignment có thể làm thay đổi:

- `sizeof` của cấu trúc.
- Offset các trường.
- Alignment của cấu trúc.
- Cách tham số/giá trị trả về được truyền.
- Kích thước phần tử và stride trong mảng.

Nếu cấu trúc là API nhị phân công khai, thay đổi đó có thể yêu cầu **tăng phiên bản ABI**, cung cấp API mới hoặc dùng cấu trúc mở rộng có quy tắc tương thích.

### 10.3. Struct versioning

Một cách thiết kế API có thể là đưa trường kích thước hoặc version vào đầu cấu trúc:

~~~text
PublicRequest:
    uint32 size
    uint32 version
    ...
~~~

Bên nhận có thể kiểm tra kích thước mà bên gọi cung cấp trước khi truy cập trường mới. Cách này chỉ hữu ích khi **quy ước ABI định nghĩa rõ cách xử lý cấu trúc ngắn/dài, trường mặc định và alignment**; chỉ thêm một trường `size` mà không có hợp đồng versioning thì chưa đủ.

## 11. Bố trí trong bộ nhớ không đồng nghĩa định dạng lưu trữ/trao đổi

Một lỗi thiết kế phổ biến là ghi nguyên byte của struct trong bộ nhớ ra file hoặc gửi qua mạng rồi coi đó là định dạng dữ liệu ổn định.

Điều này rủi ro vì:

- Padding có thể chứa byte không xác định hoặc dữ liệu cũ trong vùng nhớ.
- Endianness khác nhau giữa nền tảng.
- Kích thước và alignment của kiểu có thể khác.
- Con trỏ và handle chỉ có ý nghĩa trong một môi trường/process.
- Compiler hoặc ABI có thể thay đổi layout khi build.
- Phiên bản cấu trúc có thể không tương thích với dữ liệu cũ.

### 11.1. Padding bytes và rò rỉ thông tin

Padding thường không mang giá trị nghiệp vụ. Nếu chương trình sao chép toàn bộ object representation ra ngoài, các byte đệm có thể chứa giá trị không được khởi tạo theo cách mà ứng dụng mong đợi. Trong một số trường hợp, chúng có thể để lộ dữ liệu cũ trong bộ nhớ hoặc khiến so sánh byte không ổn định.

Vì vậy, khi serialize, nên ghi **từng trường theo định dạng đã định nghĩa**, không gửi nguyên vùng nhớ của cấu trúc nếu định dạng không quy định rõ từng byte. Không nên giả định padding luôn bằng 0 chỉ vì các trường đã được khởi tạo.

### 11.2. Serialization tường minh

Một định dạng trao đổi nên xác định:

- Thứ tự trường và kiểu/độ rộng của từng trường.
- Endianness cho số nhiều byte.
- Cách mã hóa chuỗi và độ dài.
- Quy tắc versioning và trường tùy chọn.
- Giới hạn kích thước, kiểm tra đầu vào và hành vi với dữ liệu không hợp lệ.

Ví dụ:

~~~text
Packet format version 1:
    byte[4] magic
    uint16  version (big-endian)
    uint32  payload_length (big-endian)
    byte[]  payload
~~~

Đây là định dạng minh họa. Các trường được ghi theo thứ tự và quy tắc byte đã định nghĩa; không phụ thuộc `sizeof` hay padding của một struct trong bộ nhớ.

## 12. Bit-field và những chi tiết layout phụ thuộc implementation

Một số mô hình dữ liệu cho phép nhiều cờ nhỏ cùng nằm trong một đơn vị lưu trữ:

~~~text
Flags:
    enabled: 1 bit
    visible: 1 bit
    mode:    3 bit
~~~

Bit-field có thể tiết kiệm bộ nhớ, nhưng **thứ tự bit, đơn vị cấp phát, alignment và việc một trường có vượt ranh giới đơn vị hay không** thường phụ thuộc ABI/compiler. Cách truy cập cũng có thể cần read-modify-write, ảnh hưởng tới đồng bộ nếu nhiều thread cùng cập nhật các bit khác nhau trong cùng đơn vị.

Nếu layout bit là hợp đồng giao thức/phần cứng, nên dùng phép mask/shift trên kiểu số có độ rộng xác định và quy định rõ endianness/thứ tự bit thay vì dựa vào bit-field có implementation-defined layout.

Tương tự, `enum`, `bool`, kiểu số nguyên dài và kiểu vector có thể có quy tắc kích thước/alignment khác nhau tùy ABI hoặc tùy chọn compiler. **Tên kiểu ở mã nguồn không đủ để suy ra layout nhị phân trên mọi nền tảng.**

## 13. Kiểm tra alignment, offset và kích thước

Khi layout có ý nghĩa đối với hiệu năng hoặc ABI, cần kiểm tra kết quả build thực tế.

### 13.1. Các đại lượng cần xem

| Đại lượng | Câu hỏi |
|---|---|
| **Size** | Toàn bộ đối tượng chiếm bao nhiêu byte? |
| **Alignment** | Địa chỉ bắt đầu phải đáp ứng bội số nào? |
| **Offset** | Trường cụ thể nằm ở vị trí nào tính từ đầu struct? |
| **Stride** | Các phần tử mảng cách nhau bao nhiêu byte? |
| **Padding** | Có khoảng trống ở giữa hoặc cuối không? |
| **Cache-line placement** | Những trường nào cùng nằm trên cache line? |

### 13.2. Ví dụ kiểm tra bằng công cụ kiểu C

Trong môi trường hỗ trợ các toán tử tương ứng, có thể kiểm tra:

~~~c
printf("size=%zu\n", sizeof(Record));
printf("align=%zu\n", _Alignof(Record));
printf("flag offset=%zu\n", offsetof(Record, flag));
printf("count offset=%zu\n", offsetof(Record, count));
printf("value offset=%zu\n", offsetof(Record, value));
~~~

Đây là ví dụ **C**, chỉ nhằm minh họa cách kiểm tra layout mà compiler thực sự tạo. Các ngôn ngữ/runtime khác có reflection, metadata, debugger hoặc công cụ riêng. Không nên dùng các giá trị đo trên một máy để giả định chúng giống hệt mọi target.

### 13.3. Kiểm tra hợp đồng ABI

Nếu cấu trúc là API nhị phân, có thể thêm compile-time assertion hoặc kiểm thử build để xác nhận kích thước/offset dự kiến trên từng target. Điều này giúp phát hiện khi thay đổi compiler, ABI hoặc cờ packing làm layout khác đi.

Tuy nhiên, assertion chỉ kiểm tra **một cấu hình build**. Để hỗ trợ nhiều nền tảng, cần có bộ kiểm tra cho từng target và một đặc tả ABI rõ ràng.

## 14. Cách tối ưu bố trí cấu trúc dữ liệu

### 14.1. Bắt đầu từ mẫu truy cập

Trước khi đổi layout, hãy xác định:

- Chương trình thường đọc tất cả trường của một đối tượng hay chỉ một vài trường?
- Đối tượng có được lưu thành mảng lớn không?
- Có nhiều thread cập nhật các trường lân cận không?
- Dữ liệu có đi qua ranh giới ABI, FFI hoặc serialization không?
- Bottleneck hiện tại là bộ nhớ, cache, CPU hay I/O?

Layout tốt là layout phù hợp với **cách chương trình dùng dữ liệu**, không chỉ là layout có `sizeof` nhỏ nhất.

### 14.2. Một số hướng cải thiện

- **Sắp xếp lại trường nội bộ:** nhóm trường có alignment lớn và trường thường dùng gần nhau, nếu không phá ABI.
- **Tách hot/cold data:** đưa trường thường truy cập vào vùng nhỏ, trường ít dùng sang phần phụ trợ để giảm cache footprint.
- **AoS/SoA:** chọn theo mẫu truy cập theo bản ghi hay theo trường.
- **Giảm false sharing:** căn chỉnh hoặc padding những biến được cập nhật độc lập bởi các thread khác nhau khi đo đạc xác nhận.
- **Dùng kiểu có độ rộng phù hợp:** tránh mang dữ liệu lớn hơn cần thiết, nhưng vẫn giữ yêu cầu miền giá trị và ABI.
- **Tránh packed không cần thiết:** chỉ dùng khi định dạng byte yêu cầu và có chiến lược đọc/ghi an toàn.

### 14.3. Ví dụ tách hot/cold data

Giả sử mỗi đối tượng có `id`, `status`, `last_access`, `large_description` và `debug_metadata`. Nếu vòng lặp xử lý hàng triệu đối tượng chỉ đọc `id` và `status`, việc đặt các trường ít dùng cạnh chúng có thể làm tăng lượng cache line cần nạp.

Một thiết kế có thể tách:

~~~text
HotRecord:
    id
    status

ColdRecord:
    large_description
    debug_metadata
    last_access
~~~

Đổi lại, khi cần toàn bộ thông tin, chương trình phải truy cập thêm vùng dữ liệu hoặc theo con trỏ. Tách hot/cold có thể tăng số lần dereference và làm quản lý phức tạp hơn. Cần đo với workload thực tế.

## 15. Ví dụ tổng hợp: một mảng bản ghi lớn

Giả sử ứng dụng lưu 10 triệu bản ghi, mỗi bản ghi có:

~~~text
Record:
    byte    state
    int32   owner_id
    float64 amount
    byte    category
~~~

Với ABI giả định `byte` alignment 1, `int32` alignment 4, `float64` alignment 8:

~~~text
Offset  Nội dung
0       state
1..3    padding
4..7    owner_id
8..15   amount
16      category
17..23  tail padding
----------------------
sizeof = 24 byte
~~~

Nếu thay đổi thứ tự nội bộ (và cấu trúc không phải ABI công khai):

~~~text
CompactRecord:
    float64 amount
    int32   owner_id
    byte    state
    byte    category
~~~

Layout có thể là:

~~~text
Offset  Nội dung
0..7    amount
8..11   owner_id
12      state
13      category
14..15  tail padding
----------------------
sizeof = 16 byte
~~~

Chênh lệch giả định là 8 byte mỗi bản ghi; với 10 triệu bản ghi, tiết kiệm khoảng 80 MB theo đơn vị thập phân. Nhưng cần cân nhắc:

- Có thể thay đổi ABI nếu cấu trúc được dùng bên ngoài.
- Nếu ứng dụng chỉ xử lý `state` trên toàn bộ mảng, AoS vẫn phải bước qua stride của từng bản ghi; SoA có thể hiệu quả hơn.
- Nếu thread khác nhau cập nhật các bản ghi lân cận, cần kiểm tra false sharing.
- Nếu serialize trực tiếp, phải định nghĩa định dạng byte độc lập với layout trong bộ nhớ.

Ví dụ cho thấy **tối ưu padding có thể có lợi đáng kể ở quy mô lớn**, nhưng cần xem cả mẫu truy cập, đồng bộ và hợp đồng tương thích.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Alignment 8 nghĩa là dữ liệu có kích thước 8 byte.” | Alignment là điều kiện địa chỉ; kích thước có thể khác. |
| “Tổng kích thước các trường bằng sizeof struct.” | Internal và tail padding có thể làm cấu trúc lớn hơn. |
| “Padding luôn nằm cuối struct.” | Có thể có padding giữa các thành viên và ở cuối. |
| “Tail padding là byte lãng phí không có mục đích.” | Nó giúp kích thước/stride đáp ứng alignment của phần tử kế tiếp. |
| “Đổi thứ tự trường lúc nào cũng an toàn.” | Có thể phá ABI hoặc định dạng dữ liệu công khai. |
| “Packed struct luôn nhanh hơn vì nhỏ hơn.” | Truy cập không căn chỉnh có thể chậm, fault hoặc không hỗ trợ atomic. |
| “CPU nào cũng xử lý unaligned access giống nhau.” | Hành vi phụ thuộc ISA, loại lệnh và điều kiện truy cập. |
| “Cấu trúc packed là định dạng file portable.” | Vẫn còn endianness, kiểu dữ liệu, versioning, padding và quy tắc mã hóa. |
| “Hai biến khác nhau không thể tranh chấp cache.” | False sharing xảy ra khi chúng nằm trên cùng cache line. |
| “Padding giải quyết race condition.” | Padding có thể giảm false sharing, nhưng không thay thế đồng bộ dữ liệu. |
| “Mọi bit-field có layout giống nhau.” | Layout bit-field thường phụ thuộc implementation/ABI. |
| “Một lần đo sizeof đủ chứng minh tương thích mọi nền tảng.” | Cần xác minh từng target và hợp đồng ABI. |

## 17. Cách tư duy về alignment và data layout

~~~text
        KIỂU DỮ LIỆU / ABI
                |
       Alignment của từng trường
                |
       Đặt member theo offset hợp lệ
                |
     Internal padding nếu cần
                |
        Kết thúc các trường
                |
       Tail padding của struct
                |
     sizeof và array stride
                |
   Cache locality / ABI / hiệu năng
~~~

**Alignment** quyết định địa chỉ bắt đầu cần đáp ứng điều kiện nào; **padding** lấp những khoảng trống cần thiết để các trường và cấu trúc đáp ứng điều kiện đó. Bố trí trường ảnh hưởng kích thước, stride, cache locality và hợp đồng ABI. Packed layout có thể giảm kích thước nhưng làm truy cập khó hơn; AoS/SoA và hot/cold separation cần được chọn theo mẫu sử dụng dữ liệu.

Khi tối ưu hoặc thiết kế một cấu trúc, hãy xác định **dữ liệu sống ở đâu, được truy cập theo cách nào, ai cần tương thích với layout đó và định dạng trao đổi có độc lập với bộ nhớ hay không**. Đo kích thước/offset trên từng target, kiểm thử hiệu năng và giữ serialization tường minh sẽ giúp tránh lỗi tương thích, lỗi căn chỉnh và chi phí bộ nhớ không cần thiết trong runtime phần mềm nói chung.
