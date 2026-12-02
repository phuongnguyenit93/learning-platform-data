# Thứ tự byte: little-endian, big-endian và trao đổi dữ liệu

## 1. Thứ tự byte là gì?

Máy tính biểu diễn một giá trị bằng các bit. Khi giá trị cần nhiều hơn một byte, hệ thống phải có quy tắc xác định byte nào được đặt ở địa chỉ thấp hơn trước. Quy tắc đó gọi là **thứ tự byte (byte order hoặc endianness)**.

Hai quy ước phổ biến:

- **Little-endian:** byte có trọng số thấp nhất (least significant byte, LSB) nằm ở địa chỉ thấp nhất.
- **Big-endian:** byte có trọng số cao nhất (most significant byte, MSB) nằm ở địa chỉ thấp nhất.

Endianness ảnh hưởng tới cách diễn giải các byte của một giá trị nhiều byte trong bộ nhớ hoặc trong một định dạng dữ liệu. Nó không thay đổi giá trị toán học khi chương trình đọc đúng theo quy ước tương ứng.

Ví dụ, số nguyên 32 bit **0x12345678** có bốn byte: **12**, **34**, **56**, **78**. Little-endian và big-endian đặt bốn byte này theo thứ tự khác nhau trong bộ nhớ.

## 2. Byte, địa chỉ và giá trị nhiều byte

### 2.1. Mỗi địa chỉ trỏ tới một byte

Trong hệ thống byte-addressable phổ biến, mỗi địa chỉ bộ nhớ xác định một byte. Một giá trị 16, 32 hoặc 64 bit chiếm nhiều byte liên tiếp. CPU và compiler phải thống nhất cách diễn giải các byte đó theo kiến trúc và ABI.

Ví dụ một số nguyên 32 bit có thể được xem là bốn byte:

| Byte có trọng số | Giá trị hex | Vai trò |
|---|---|---|
| Byte 3 | 0x12 | Most significant byte |
| Byte 2 | 0x34 | |
| Byte 1 | 0x56 | |
| Byte 0 | 0x78 | Least significant byte |

Byte có trọng số thấp nhất chứa các bit thấp của số nguyên; byte có trọng số cao nhất chứa các bit cao.

### 2.2. Địa chỉ bộ nhớ và thứ tự byte

Giả sử giá trị **0x12345678** bắt đầu tại địa chỉ **0x1000**:

| Địa chỉ | Little-endian | Big-endian |
|---|---|---|
| 0x1000 | 0x78 | 0x12 |
| 0x1001 | 0x56 | 0x34 |
| 0x1002 | 0x34 | 0x56 |
| 0x1003 | 0x12 | 0x78 |

Nếu CPU little-endian đọc bốn byte đầu tiên như một số nguyên 32 bit theo native representation, nó nhận 0x12345678. CPU big-endian cũng nhận đúng giá trị đó khi các byte được đặt theo big-endian.

Khác biệt nằm ở thứ tự byte trong bộ nhớ, không nằm ở phép tính số học của giá trị sau khi đã được nạp đúng kiểu.

### 2.3. Minh họa trực quan

    Giá trị logic: 0x12345678

    Little-endian                 Big-endian
    Địa chỉ thấp -> cao            Địa chỉ thấp -> cao

    +------+------+------+------+  +------+------+------+------+
    |  78  |  56  |  34  |  12  |  |  12  |  34  |  56  |  78  |
    +------+------+------+------+  +------+------+------+------+
       LSB                MSB         MSB                LSB

Sơ đồ chỉ mô tả byte order của một scalar 32 bit trong bộ nhớ. Một mảng byte đã được định nghĩa sẵn theo thứ tự phần tử thì không tự có endian; endian xuất hiện khi các byte được diễn giải thành một giá trị nhiều byte.

## 3. Little-endian

### 3.1. Cách hoạt động

Little-endian đặt byte có trọng số thấp nhất tại địa chỉ thấp nhất. Với số **0x12345678**, thứ tự byte trong bộ nhớ là:

    Địa chỉ tăng dần:
    78 56 34 12

Khi CPU little-endian nạp bốn byte này thành một số nguyên 32 bit, byte đầu tiên được hiểu là byte thấp nhất.

Little-endian thường gặp trên các bộ xử lý x86/x86-64 và nhiều cấu hình ARM hiện đại. Tuy nhiên, chế độ endian phụ thuộc kiến trúc và cấu hình; không nên suy luận chỉ từ tên họ CPU.

### 3.2. Ví dụ với số 16 bit và 64 bit

Với số 16 bit **0x1234**:

    Little-endian: 34 12
    Big-endian:    12 34

Với số 64 bit **0x0123456789ABCDEF**:

    Little-endian: EF CD AB 89 67 45 23 01
    Big-endian:    01 23 45 67 89 AB CD EF

Quy tắc áp dụng cho toàn bộ các byte của giá trị. Không phải đảo bit bên trong từng byte.

### 3.3. Một số đặc điểm thực tế

Little-endian đặt byte thấp nằm ở địa chỉ đầu. Trong một số kiến trúc, cách bố trí này thuận tiện cho thao tác trên phần thấp của giá trị và việc mở rộng một số phép toán. Tuy nhiên, không nên kết luận little-endian luôn nhanh hơn big-endian; hiệu năng phụ thuộc CPU, lệnh, alignment, compiler và workload.

## 4. Big-endian

### 4.1. Cách hoạt động

Big-endian đặt byte có trọng số cao nhất tại địa chỉ thấp nhất. Với số **0x12345678**, thứ tự byte là:

    Địa chỉ tăng dần:
    12 34 56 78

Cách bố trí này trùng với cách con người thường viết số theo thứ tự từ chữ số có trọng số cao tới thấp. Điều đó có thể giúp đọc một số dạng dump nhị phân dễ hơn, nhưng không làm cho big-endian tự động dễ xử lý hơn trong mọi tình huống.

### 4.2. Network byte order

Trong nhiều giao thức Internet, các trường số nguyên nhiều byte trong header sử dụng **network byte order**, tức big-endian. Ví dụ phổ biến là các trường port TCP/UDP và một số trường trong header IP.

Quy ước này giúp hai máy có native endianness khác nhau vẫn diễn giải cùng một trường theo cùng cách. Tuy nhiên, không phải mọi payload ứng dụng đều tự động là big-endian. Mỗi protocol hoặc file format phải quy định byte order của từng trường.

### 4.3. Big-endian không phải thứ tự bit

Big-endian nói về thứ tự các byte trong một giá trị nhiều byte. Nó không xác định bit nào được truyền trước trên dây trong mọi giao thức. Thứ tự bit trong một byte, thứ tự byte của một trường và framing của tín hiệu là những quy tắc riêng; protocol phải định nghĩa khi cần.

## 5. Endianness của CPU và endianness của dữ liệu

### 5.1. Native byte order

**Native byte order** là quy tắc byte order mà CPU/ABI đang dùng khi biểu diễn một scalar nhiều byte trong bộ nhớ. Chương trình biên dịch cho nền tảng đó thường thao tác trực tiếp theo native representation.

CPU có thể hỗ trợ một hoặc nhiều chế độ endian tùy kiến trúc. Nhiều nền tảng phổ biến dùng little-endian, nhưng một số kiến trúc và môi trường nhúng có thể hỗ trợ big-endian hoặc cấu hình khác.

### 5.2. Byte order của file hoặc protocol

Định dạng file và giao thức mạng cần định nghĩa byte order độc lập với máy tạo hoặc đọc dữ liệu. Ví dụ:

- Một file format có thể quy định tất cả số nguyên nhiều byte là little-endian.
- Một protocol có thể quy định các trường header là big-endian.
- Một định dạng khác có thể có byte order marker hoặc metadata chỉ rõ cách diễn giải.

Khi đọc dữ liệu, chương trình phải theo byte order của định dạng, sau đó chuyển sang kiểu native nếu cần tính toán. Khi ghi, chương trình chuyển từ native value sang byte order được định nghĩa.

### 5.3. Không đảo byte toàn bộ thông điệp

Một thông điệp có thể chứa:

- Trường số nguyên 16 bit.
- Trường số nguyên 32 bit.
- Chuỗi UTF-8.
- Mảng byte nhị phân.
- Một trường độ dài.
- Một checksum.

Chỉ những trường số có quy ước byte order mới cần chuyển đổi. Không được đảo ngược toàn bộ thông điệp vì chuỗi, byte array, chữ ký hoặc payload có thể đã có thứ tự riêng.

## 6. Phát hiện native endianness

Có thể quan sát thứ tự byte của một giá trị trong bộ nhớ bằng cách xem từng byte qua con trỏ kiểu ký tự. Trong C, truy cập object representation qua **unsigned char** là cách hợp lệ để kiểm tra byte của một đối tượng.

Ví dụ:

~~~c
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

int main(void) {
    uint32_t value = 0x12345678;
    const unsigned char *bytes = (const unsigned char *)&value;

    for (size_t i = 0; i < sizeof value; ++i) {
        printf("%02X ", (unsigned int)bytes[i]);
    }
    printf("\n");

    return 0;
}
~~~

Trên máy little-endian phổ biến, kết quả là **78 56 34 12**; trên máy big-endian, kết quả là **12 34 56 78**.

Cách này chỉ quan sát representation của kiểu trên chương trình đang chạy. Không nên dùng kết quả phát hiện native endian để thay thế quy tắc định dạng file/protocol. Code portable phải encode/decode theo byte order đã được định nghĩa, bất kể host là little-endian hay big-endian.

## 7. Chuyển đổi giữa host byte order và network byte order

### 7.1. Các hàm trong socket API

Trên hệ thống POSIX, thư viện socket thường cung cấp:

- **htons():** host to network short, chuyển giá trị 16 bit sang network byte order.
- **htonl():** host to network long, chuyển giá trị 32 bit sang network byte order.
- **ntohs():** network to host short.
- **ntohl():** network to host long.

Tên short và long trong các hàm này là quy ước lịch sử của API; ý nghĩa quan trọng là độ rộng 16 bit và 32 bit theo giao diện tương ứng.

Ví dụ:

~~~c
#include <arpa/inet.h>
#include <stdint.h>

uint16_t host_port = 8080;
uint16_t network_port = htons(host_port);
uint16_t port_again = ntohs(network_port);

uint32_t host_value = 0x12345678;
uint32_t network_value = htonl(host_value);
uint32_t value_again = ntohl(network_value);
~~~

Sau **htons()** hoặc **htonl()**, giá trị đã được chuyển sang representation phù hợp để gửi hoặc lưu theo network byte order. Không gọi chuyển đổi hai lần trên cùng một giá trị.

### 7.2. Không có hàm 64 bit portable trong mọi socket API

Các hàm **htons()**/**htonl()** chỉ xử lý 16 và 32 bit. Không có một hàm **htonll()** chuẩn POSIX phổ quát cho số nguyên 64 bit. Một số nền tảng cung cấp hàm mở rộng riêng, nhưng code portable nên encode từng byte hoặc dùng thư viện serialization có quy ước rõ ràng.

### 7.3. Chỉ chuyển đổi một lần tại ranh giới

Một cách tổ chức tốt là giữ giá trị trong native representation khi tính toán nội bộ và chuyển đổi ở ranh giới:

- Trước khi ghi ra network/file: encode sang byte order của định dạng.
- Sau khi đọc từ network/file: decode sang native value.
- Không trộn lẫn biến đã encode và biến native mà không thể hiện rõ tên hoặc kiểu.

Điều này giúp tránh lỗi chuyển đổi lặp, đặc biệt khi nhiều hàm cùng xử lý một packet.

## 8. Serialization tường minh trong C

### 8.1. Encode và decode số nguyên 32 bit big-endian

Khi định dạng yêu cầu big-endian, có thể tạo byte array theo từng byte:

~~~c
#include <stdint.h>

void encode_u32_be(uint32_t value, uint8_t out[4]) {
    out[0] = (uint8_t)(value >> 24);
    out[1] = (uint8_t)(value >> 16);
    out[2] = (uint8_t)(value >> 8);
    out[3] = (uint8_t)value;
}

uint32_t decode_u32_be(const uint8_t in[4]) {
    return ((uint32_t)in[0] << 24) |
           ((uint32_t)in[1] << 16) |
           ((uint32_t)in[2] << 8) |
           (uint32_t)in[3];
}
~~~

Ví dụ:

~~~c
uint8_t bytes[4];
encode_u32_be(0x12345678, bytes);

/* bytes = 12 34 56 78 */

uint32_t value = decode_u32_be(bytes);
/* value = 0x12345678 trên cả host little-endian và big-endian */
~~~

Các phép ép sang **uint32_t** trước khi dịch giúp phép toán được thực hiện trên kiểu unsigned có độ rộng phù hợp. Hàm giả định **in** có ít nhất 4 byte và **out** có ít nhất 4 byte; parser thực tế phải kiểm tra độ dài trước khi gọi.

### 8.2. Encode và decode số nguyên 64 bit

Có thể dùng vòng lặp để tránh phụ thuộc vào hàm mở rộng của nền tảng:

~~~c
#include <stddef.h>
#include <stdint.h>

void encode_u64_be(uint64_t value, uint8_t out[8]) {
    for (size_t i = 0; i < 8; ++i) {
        unsigned int shift = (unsigned int)(56 - 8 * i);
        out[i] = (uint8_t)(value >> shift);
    }
}

uint64_t decode_u64_be(const uint8_t in[8]) {
    uint64_t value = 0;

    for (size_t i = 0; i < 8; ++i) {
        value = (value << 8) | (uint64_t)in[i];
    }

    return value;
}
~~~

Vòng lặp encode ghi byte có trọng số cao trước. Vòng lặp decode dịch giá trị đã tích lũy sang trái 8 bit rồi thêm byte kế tiếp. Vì **value** là unsigned 64 bit và đầu vào có đúng 8 byte, kết quả biểu diễn được toàn bộ mẫu bit.

### 8.3. Tránh ép con trỏ trực tiếp từ buffer

Không nên viết:

~~~c
uint32_t value = *(const uint32_t *)buffer;
~~~

Cách này có thể gặp nhiều vấn đề:

- Buffer không được căn chỉnh theo yêu cầu của **uint32_t**.
- Truy cập có thể vi phạm quy tắc aliasing của C.
- Kết quả phụ thuộc native endianness.
- Một số kiến trúc không hỗ trợ load không căn chỉnh theo cách mong đợi.

Nếu cần dùng socket API, có thể copy byte vào một biến đúng kiểu bằng **memcpy()** rồi chuyển đổi:

~~~c
#include <arpa/inet.h>
#include <stdint.h>
#include <string.h>

uint32_t decode_network_u32(const uint8_t buffer[4]) {
    uint32_t network_value;
    memcpy(&network_value, buffer, sizeof network_value);
    return ntohl(network_value);
}
~~~

**memcpy()** tránh giả định alignment và strict aliasing. **ntohl()** chuyển từ network byte order sang host byte order. Hàm vẫn giả định buffer có đủ 4 byte; cần kiểm tra kích thước packet ở lớp gọi.

## 9. Serialization trong Python

Python cung cấp module **struct** để đóng gói và giải mã dữ liệu nhị phân với byte order và kích thước trường được chỉ định.

Các prefix thường dùng:

| Prefix | Byte order | Kích thước và alignment |
|---|---|---|
| **>** | Big-endian | Kích thước chuẩn, không padding theo alignment native |
| **<** | Little-endian | Kích thước chuẩn, không padding theo alignment native |
| **!** | Network byte order (big-endian) | Kích thước chuẩn, không padding theo alignment native |
| **@** | Native | Kích thước và alignment native |
| **=** | Native byte order | Kích thước chuẩn, không padding theo alignment native |

Với file format hoặc network protocol portable, nên dùng **<**, **>** hoặc **!** thay vì **@**, vì **@** phụ thuộc nền tảng đang chạy.

Ví dụ:

~~~python
import struct

value = 0x12345678

big_endian = struct.pack("!I", value)
little_endian = struct.pack("<I", value)

print(big_endian.hex())     # 12345678
print(little_endian.hex())  # 78563412

decoded = struct.unpack("!I", big_endian)[0]
assert decoded == value
~~~

**I** biểu diễn số nguyên unsigned 32 bit trong định dạng **struct**. **pack()** tạo byte sequence theo prefix; **unpack()** đọc byte sequence theo cùng quy tắc. Với dữ liệu không tin cậy, phải kiểm tra độ dài và xử lý **struct.error** khi buffer không đủ hoặc format không hợp lệ.

## 10. Số thực dấu phẩy động và byte order

### 10.1. Endian của số thực

Một số thực nhiều byte cũng có object representation. Nếu định dạng sử dụng IEEE 754 binary32 hoặc binary64, các bit biểu diễn sign, exponent và fraction được mã hóa thành một mẫu bit; các byte của mẫu bit đó vẫn phải được sắp xếp theo byte order mà định dạng quy định.

Ví dụ, số **1.0** trong IEEE 754 binary32 có bit pattern **0x3F800000**. Trên hệ thống little-endian, byte representation phổ biến là:

    00 00 80 3F

Trên big-endian:

    3F 80 00 00

### 10.2. Không giả định mọi kiểu float của mọi ngôn ngữ giống nhau

C không yêu cầu mọi implementation phải dùng cùng một representation cho **float** và **double**. Nhiều nền tảng hiện đại dùng IEEE 754 binary32 cho **float** và binary64 cho **double**, nhưng định dạng trao đổi phải nói rõ điều đó.

Nếu protocol yêu cầu IEEE 754, hãy dùng thư viện serialization có bảo đảm tương ứng hoặc kiểm tra các đặc tính của nền tảng trước khi chuyển raw bit pattern. Với Python, **struct** định nghĩa **f** và **d** theo IEEE 754 binary32 và binary64 trong standard format.

~~~python
import struct

wire_float = struct.pack("!f", 1.5)
wire_double = struct.pack("!d", 1.5)

assert struct.unpack("!f", wire_float)[0] == 1.5
assert struct.unpack("!d", wire_double)[0] == 1.5
~~~

### 10.3. NaN, infinity và giá trị đặc biệt

IEEE 754 có các giá trị infinity, NaN, signed zero và nhiều dạng NaN payload. Hai hệ thống có thể xử lý hoặc chuẩn hóa NaN khác nhau trong quá trình tính toán hay serialization.

Nếu dữ liệu cần so sánh chính xác qua nhiều implementation, định dạng phải quy định cách xử lý NaN, infinity, signed zero và rounding. Không nên giả định mọi NaN có cùng bit pattern hoặc phép so sánh số thực thông thường sẽ xác định hai NaN bằng nhau.

## 11. Unicode và byte order

### 11.1. UTF-8 không phụ thuộc endian

UTF-8 mã hóa Unicode thành chuỗi byte theo một quy tắc cố định. Một code point có thể dùng từ một tới bốn byte; thứ tự các byte trong chuỗi UTF-8 được định nghĩa bởi encoding, không thay đổi theo endian của CPU.

Do đó, khi gửi văn bản UTF-8 qua mạng, không cần đổi byte order theo host. Cần bảo đảm dữ liệu thật sự là UTF-8 và xử lý độ dài theo byte.

### 11.2. UTF-16 và UTF-32 có byte order

UTF-16 biểu diễn code unit 16 bit; UTF-32 biểu diễn code unit 32 bit. Khi lưu hoặc trao đổi các code unit này dưới dạng byte, cần xác định little-endian hay big-endian.

Một số encoding có biến thể như UTF-16LE, UTF-16BE, UTF-32LE và UTF-32BE. Định dạng có thể dùng **Byte Order Mark (BOM)** ở đầu để chỉ ra encoding/byte order trong một số ngữ cảnh.

BOM không phải trường endian chung cho mọi file nhị phân. Chỉ diễn giải BOM khi định dạng văn bản quy định nó.

### 11.3. Không áp dụng ntohl() lên chuỗi

Chuỗi UTF-8, tên file hoặc JSON text là chuỗi byte theo encoding. Không được gom từng nhóm bốn byte rồi gọi **ntohl()** chỉ vì chương trình chạy trên little-endian. Việc đó sẽ làm hỏng văn bản.

Endian chỉ áp dụng cho trường có kiểu và quy ước byte order rõ ràng, không phải cho mọi dãy byte.

## 12. Struct, bit field và dữ liệu nhị phân portable

### 12.1. Không ghi raw struct trực tiếp

Một struct trong C có thể chứa padding giữa các trường, padding cuối cấu trúc, pointer, **size_t**, enum hoặc kiểu có kích thước phụ thuộc ABI. Layout còn phụ thuộc compiler, target, alignment và tùy chọn build.

Ghi trực tiếp toàn bộ struct xuống file hoặc gửi qua mạng có thể tạo định dạng không portable và thậm chí làm lộ byte padding chưa được khởi tạo.

Thay vào đó, serialize từng trường theo schema đã định nghĩa: độ rộng, byte order, signedness, encoding và vị trí.

### 12.2. Bit field không phải định dạng wire

C bit-field có quy tắc allocation unit, thứ tự bit và padding phụ thuộc implementation. Không nên dùng bit-field struct làm định dạng packet/file portable nếu không có đặc tả compiler/ABI rất cụ thể.

Nếu protocol định nghĩa các cờ trong một byte, hãy tạo byte bằng mask và shift rõ ràng:

~~~c
#include <stdint.h>

uint8_t flags = 0;
flags |= (uint8_t)(1u << 0); /* bit 0: enabled */
flags |= (uint8_t)(1u << 3); /* bit 3: compressed */

int enabled = (flags & (uint8_t)(1u << 0)) != 0;
int compressed = (flags & (uint8_t)(1u << 3)) != 0;
~~~

Protocol cần định nghĩa bit 0 là bit thấp nhất hay vị trí nào trong octet. Quy tắc này độc lập với byte order của một trường nhiều byte.

### 12.3. Packed struct không tự giải quyết endian

Compiler extension như **packed** hoặc pragma pack có thể giảm padding, nhưng không tự chuyển đổi byte order. Nó còn có thể tạo trường không căn chỉnh, làm truy cập chậm hoặc không hợp lệ trên một số kiến trúc.

Packed layout chỉ nên dùng khi có đặc tả ABI cụ thể và kiểm soát được compiler/target. Serialization từng trường vẫn là cách rõ ràng và portable hơn.

## 13. Byte order trong file format và storage

### 13.1. Định dạng file phải tự mô tả

Một file nhị phân portable nên định nghĩa:

- Magic number để nhận diện định dạng.
- Version của schema.
- Byte order của từng trường số.
- Kích thước và signedness của trường.
- Cách encode chuỗi và dữ liệu nhị phân.
- Quy tắc alignment/padding nếu có.
- Cách kiểm tra độ dài và tính hợp lệ.

Một số ví dụ định dạng thực tế:

- PNG quy định các số nguyên nhiều byte trong chunk theo big-endian.
- BMP truyền thống dùng little-endian cho nhiều trường số.
- ELF có trường **EI_DATA** để chỉ cách mã hóa dữ liệu little-endian hoặc big-endian.

Không nên suy ra endian của file chỉ từ máy đã tạo file. Hãy đọc đặc tả hoặc metadata của định dạng.

### 13.2. Storage engine và định dạng nội bộ

Database, filesystem hoặc runtime có thể dùng native representation hoặc một định dạng nội bộ riêng. Dữ liệu trên disk có thể phụ thuộc phiên bản engine, kiến trúc hoặc cơ chế upgrade.

Không nên sao chép raw page từ một database sang một kiến trúc khác nếu engine không bảo đảm tương thích. Logical export/import thường an toàn hơn khi cần trao đổi giữa hệ thống khác nền tảng.

### 13.3. Checksum và hash trên byte sequence

Checksum, CRC hoặc cryptographic hash được tính trên một chuỗi byte cụ thể. Nếu hai máy serialize cùng giá trị thành byte sequence khác nhau, kết quả checksum/hash trên raw bytes cũng khác.

Vì vậy, trước khi tính checksum hoặc ký dữ liệu, các bên phải thống nhất serialization, byte order, field order và canonicalization. Không tính hash trên raw struct có padding hoặc pointer.

## 14. Trao đổi dữ liệu qua TCP/UDP

### 14.1. Header và payload

Một packet hoặc message có thể chứa header gồm length, message type, sequence number và flags, tiếp theo là payload. Protocol cần định nghĩa byte order cho từng trường số.

Ví dụ một header khái niệm:

| Offset | Kích thước | Trường | Encoding |
|---:|---:|---|---|
| 0 | 2 byte | Message type | Unsigned 16-bit, big-endian |
| 2 | 2 byte | Flags | Byte sequence theo bit definition |
| 4 | 4 byte | Payload length | Unsigned 32-bit, big-endian |
| 8 | N byte | Payload | Theo encoding của message type |

Trường flags là hai byte được định nghĩa theo bit; không cần coi nó là một số nguyên 16 bit nếu protocol không yêu cầu.

### 14.2. TCP là byte stream

TCP không bảo toàn ranh giới message của ứng dụng. Một lần send có thể được nhận qua nhiều lần recv, và một lần recv có thể trả về dữ liệu của nhiều lần gửi.

Vì vậy, parser cần framing, ví dụ:

- Header có trường payload length.
- Delimiter có escaping phù hợp.
- Frame cố định kích thước.
- Một protocol framing đã được chuẩn hóa.

Sau khi nhận đủ frame, parser mới decode các trường số theo byte order. Không được giả định một lần recv đã trả về toàn bộ header hoặc payload.

### 14.3. UDP và datagram

UDP giữ ranh giới datagram ở tầng transport, nhưng ứng dụng vẫn cần kiểm tra datagram có đủ kích thước, đúng định dạng và không vượt giới hạn. Một datagram có thể bị mất, lặp hoặc đến sai thứ tự; byte order không giải quyết các vấn đề truyền tải đó.

### 14.4. Kiểm tra độ dài và chống lỗi parser

Trước khi đọc một trường:

1. Kiểm tra buffer còn đủ số byte cần thiết.
2. Kiểm tra length không vượt giới hạn protocol và giới hạn tài nguyên.
3. Kiểm tra phép cộng offset + length không overflow.
4. Decode theo byte order đã định nghĩa.
5. Kiểm tra giá trị nằm trong miền hợp lệ của nghiệp vụ.
6. Chỉ sau đó mới cấp phát hoặc truy cập vùng payload.

Endianness sai có thể biến length nhỏ thành length rất lớn hoặc ngược lại. Parser phải có bounds check độc lập, không tin dữ liệu chỉ vì nó đã được decode thành số nguyên.

## 15. Ví dụ thiết kế một message portable

Giả sử một message có header 8 byte:

- **version:** 1 byte.
- **type:** 1 byte.
- **sequence:** 2 byte big-endian.
- **payload_length:** 4 byte big-endian.
- Payload: đúng số byte được khai báo.

Ví dụ các byte header:

    01 02 12 34 00 00 00 05

Diễn giải:

| Trường | Byte | Giá trị |
|---|---|---|
| version | 01 | 1 |
| type | 02 | 2 |
| sequence | 12 34 | 0x1234 = 4660 |
| payload_length | 00 00 00 05 | 5 byte |

Nếu host là little-endian, parser vẫn phải đọc sequence thành 4660 và payload_length thành 5 bằng big-endian decode. Không được memcpy nguyên header vào một struct native rồi đọc các trường trực tiếp.

Một parser an toàn cần kiểm tra tối thiểu 8 byte header trước, decode length, kiểm tra giới hạn payload, rồi chờ đủ 8 + payload_length byte trước khi xử lý message hoàn chỉnh. Với stream, phải duy trì buffer giữa các lần recv.

## 16. Kiểm thử chương trình có trao đổi dữ liệu nhị phân

### 16.1. Golden test vectors

Tạo bộ byte mẫu đã biết trước cho từng trường:

- 0x1234 big-endian phải là 12 34.
- 0x12345678 big-endian phải là 12 34 56 78.
- 0x12345678 little-endian phải là 78 56 34 12.
- Kiểm tra giá trị 0, giá trị lớn nhất và các mẫu có byte 0 ở đầu/cuối.

Golden vector giúp phát hiện lỗi mà round-trip test có thể bỏ qua.

### 16.2. Round-trip test

Kiểm tra:

\[
decode(encode(x)) = x
\]

Thử với giá trị biên, giá trị ngẫu nhiên và nhiều kích thước. Tuy nhiên, chỉ round-trip trên cùng một implementation chưa đủ: encode và decode có thể cùng sai theo một cách giống nhau. Cần đối chiếu với byte vector độc lập hoặc implementation khác.

### 16.3. Cross-endian testing

Nếu có thể, chạy test trên target big-endian và little-endian, hoặc dùng emulator/cross-platform CI. Nếu không có phần cứng big-endian, golden vectors vẫn giúp xác minh serialization không phụ thuộc native endian.

Kiểm tra thêm:

- Buffer ngắn và length sai.
- Offset vượt giới hạn.
- Giá trị unsigned lớn nhất.
- Dữ liệu bị truncate giữa frame.
- Nhiều frame trong một lần nhận.
- Một frame bị chia qua nhiều lần nhận.
- Input có byte pattern bất thường hoặc cố ý gây overflow.

### 16.4. Fuzzing parser

Fuzzing có thể đưa các byte sequence ngẫu nhiên hoặc có cấu trúc tới parser để tìm lỗi như out-of-bounds, integer overflow, crash hoặc tiêu thụ tài nguyên quá mức.

Parser nên kiểm tra độ dài trước khi decode, giới hạn số lượng phần tử và từ chối version/field không hỗ trợ theo quy tắc rõ ràng. Fuzzing bổ sung cho test vector, không thay thế đặc tả protocol.

## 17. Những lỗi thường gặp

**“Little-endian đảo thứ tự bit.”** Không. Nó đảo thứ tự byte của scalar nhiều byte; bit bên trong mỗi byte vẫn được định nghĩa riêng.

**“Mọi máy đều dùng little-endian.”** Không. Nhiều CPU hỗ trợ hoặc từng hỗ trợ nhiều chế độ endian; file/protocol còn có byte order độc lập.

**“Network byte order là native endian của máy chủ.”** Không. Network byte order truyền thống là big-endian, được protocol quy định.

**“Chỉ cần đảo toàn bộ packet.”** Không. Chỉ chuyển các trường số có quy tắc endian; chuỗi và payload có encoding riêng.

**“Dùng memcpy() là tự động portable.”** Không. memcpy() giải quyết vấn đề copy/alignment/aliasing; byte order của giá trị vẫn cần được xử lý.

**“Packed struct giải quyết endian.”** Không. Packed chủ yếu ảnh hưởng layout/padding và alignment; nó không tự chuyển byte order.

**“TCP trả về một message trong một lần recv().”** Không. TCP là byte stream; ứng dụng phải tự framing và xử lý partial read.

**“Hai phía encode rồi decode được nhau là đủ.”** Không. Cả hai phía có thể mắc cùng lỗi. Cần golden vector và kiểm thử độc lập.

**“UTF-8 cần đổi endian theo CPU.”** Không. UTF-8 có thứ tự byte được quy định cố định; UTF-16/UTF-32 mới có biến thể byte order.

**“Hash raw struct sẽ cho cùng kết quả trên mọi máy.”** Không. Padding, pointer, field layout và endian có thể khác. Hãy hash canonical byte sequence.

## 18. Nguyên tắc thiết kế trao đổi dữ liệu portable

Khi thiết kế file format hoặc protocol:

1. Định nghĩa byte order cho từng trường số nhiều byte.
2. Dùng kiểu có độ rộng cố định như unsigned 16/32/64 bit khi schema yêu cầu.
3. Định nghĩa signedness, encoding, field order và version.
4. Serialize từng trường; không gửi raw struct chứa padding hoặc pointer.
5. Chuyển đổi ở ranh giới I/O, giữ native value nhất quán trong logic nội bộ.
6. Dùng thư viện serialization hoặc helper encode/decode đã kiểm thử.
7. Kiểm tra buffer length, offset, overflow và giới hạn tài nguyên.
8. Tách byte order khỏi framing, bit numbering và text encoding.
9. Dùng golden vectors và cross-endian tests.
10. Version hóa schema và duy trì khả năng tương thích có chủ đích.

## 19. Kết nối với nền tảng hệ thống máy tính

Thứ tự byte kết nối các lớp của hệ thống:

- **Biểu diễn dữ liệu:** byte order quyết định cách ghép các byte thành số nguyên hoặc mẫu bit của số thực.
- **CPU và ISA:** native endian, load/store instruction và alignment ảnh hưởng cách CPU truy cập dữ liệu.
- **Bộ nhớ:** địa chỉ thấp/cao và object representation quyết định thứ tự byte trong RAM.
- **Compiler và ABI:** layout struct, padding, alignment và kiểu dữ liệu ảnh hưởng binary compatibility.
- **Hệ điều hành và mạng:** socket API cung cấp chuyển đổi host/network order; TCP/UDP vận chuyển byte sequence.
- **Lưu trữ:** file format phải định nghĩa byte order để dữ liệu tồn tại qua nhiều kiến trúc.
- **Hệ phân tán:** các node khác endian vẫn trao đổi được khi protocol serialization thống nhất.
- **Bảo mật và độ tin cậy:** parser bounds check, canonical encoding và test vector giúp tránh diễn giải sai dữ liệu hoặc lỗi xử lý đầu vào.

Khi một giá trị rời khỏi bộ nhớ nội bộ của chương trình, hãy xác định định dạng đích quy định byte order nào, encode từng trường theo quy tắc đó và kiểm tra lại bằng byte vector độc lập. Cách làm này giúp dữ liệu được diễn giải nhất quán trên các máy có kiến trúc khác nhau.

