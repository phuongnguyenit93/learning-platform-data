# So sánh chuỗi, mảng ký tự, mảng byte và dãy bit theo nhu cầu

Một đoạn văn bản, một gói tin mạng và một tập hợp cờ bật/tắt đều có thể được lưu dưới dạng **một dãy các đơn vị nhỏ**. Tuy nhiên, chọn sai đơn vị biểu diễn sẽ gây khó khăn khi lập chỉ mục, cắt ghép, so sánh, sửa dữ liệu hoặc truyền giữa các hệ thống. Ví dụ, ký tự tiếng Việt có thể cần nhiều byte trong UTF-8; một cờ đúng/sai về mặt thông tin chỉ cần một bit; còn một chuỗi hiển thị thành một ký tự có thể gồm nhiều mã Unicode.

Bài học thuộc chương **Chuỗi và dãy bit** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mục tiêu là chọn đúng giữa **chuỗi ký tự** (*string*), **mảng ký tự** (*character array*), **mảng byte** (*byte array*) và **dãy bit** (*bit sequence/bitset*) theo ngữ nghĩa dữ liệu, thao tác thường gặp, bất biến và chi phí thời gian/bộ nhớ. Các khái niệm này bổ sung cho nền tảng mảng, mảng động, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị: những cấu trúc đó có thể sử dụng chuỗi làm khóa, mảng byte làm vùng đệm hoặc dãy bit để đánh dấu trạng thái.

## 1. Đặt đúng câu hỏi: dữ liệu cần biểu diễn là gì?

| Lựa chọn | Đơn vị logic thường dùng | Mục tiêu chính | Ví dụ | Lưu ý thiết yếu |
| --- | --- | --- | --- | --- |
| **Chuỗi (string)** | Văn bản; API có thể lập chỉ mục theo code point hoặc code unit | Lưu, tìm, ghép, chuẩn hóa và hiển thị văn bản | Tên “Cà phê”, mã sản phẩm dạng chữ | “Ký tự” không nhất thiết tương đương một byte hay một ký tự hiển thị. |
| **Mảng ký tự (char array)** | Các đơn vị kiểu **char** theo ngôn ngữ | Cài đặt bộ đệm ký tự có thể sửa, xử lý theo vị trí | **char[]** trong Java, **char[]** trong C | **char** có thể là byte, đơn vị mã UTF-16 hoặc kiểu khác. |
| **Mảng byte (byte array)** | Byte 8 bit trong ngữ cảnh hệ thống hiện đại | Chứa dữ liệu nhị phân, byte mã hóa, gói tin, ảnh, tệp | **bytes**, **bytearray**, **Uint8Array** | Byte không tự mang ý nghĩa ký tự; muốn xem là văn bản phải biết encoding. |
| **Dãy bit/bitset** | Một bit 0/1 | Lưu nhiều cờ, tập membership có miền hữu hạn, thao tác bit | Trạng thái đã thăm, mặt nạ quyền, bitmap | Cần quy ước thứ tự bit, độ dài logic và cách đóng gói vào byte/word. |

Một cách lựa chọn sơ bộ:

- **Người dùng đọc và nhập văn bản?** Bắt đầu từ **string**.
- **Cần sửa một bộ đệm các đơn vị ký tự theo vị trí?** Cân nhắc **char array** hoặc một trình xây dựng chuỗi, nhưng phải xác định **đơn vị ký tự**.
- **Giao tiếp với tệp, socket, API nhị phân, mã hóa hoặc nén?** Dùng **byte array/buffer** ở ranh giới I/O.
- **Chỉ cần trạng thái 0/1 cho hàng triệu mục?** Cân nhắc **bitset**.

Không có kiểu nào “tốt nhất” trong mọi tình huống. Cần đo đúng loại kích thước, tần suất truy cập và yêu cầu sửa đổi trước khi so sánh.

## 2. Bốn lớp dễ bị nhầm: ký tự hiển thị, mã Unicode, đơn vị mã và byte

Văn bản Unicode có nhiều cấp độ biểu diễn:

1. **Grapheme cluster** (*cụm ký tự hiển thị*): đơn vị mà người dùng thường cảm nhận là một ký tự, có thể gồm nhiều code point.
2. **Unicode code point** (*điểm mã*): số định danh như U+0065 cho chữ **e** hoặc U+0301 cho dấu sắc kết hợp.
3. **Code unit** (*đơn vị mã*): đơn vị của một encoding, chẳng hạn 8 bit ở UTF-8 hoặc 16 bit ở UTF-16.
4. **Byte**: đơn vị dữ liệu được lưu/truyền; một code point có thể tương ứng nhiều byte.

Ví dụ hai chuỗi có thể hiển thị cùng chữ **é**:

~~~text
Biểu diễn A:       U+00E9                   (1 code point)
                   é
UTF-8:             C3 A9                    (2 byte)

Biểu diễn B:       U+0065 U+0301            (2 code point)
                   e + dấu sắc kết hợp
UTF-8:             65 CC 81                 (3 byte)

Khi hiển thị theo quy tắc Unicode phù hợp,
hai dãy có thể trông giống nhau dù số code point và byte khác nhau.
~~~

Tương tự, một số emoji gồm nhiều code point nối bằng ký tự đặc biệt, và một emoji lá cờ có thể gồm hai *regional indicator*. Bởi vậy:

\[
\text{số ký tự hiển thị}\ne\text{số code point}\ne\text{số code unit}\ne\text{số byte}
\]

trong nhiều tình huống. Sự khác biệt này ảnh hưởng trực tiếp tới **độ dài**, **cắt đoạn**, **đảo chuỗi**, **giới hạn số ký tự** và **tọa độ con trỏ của trình soạn thảo**.

### Ví dụ Python: code point và byte

~~~python
import unicodedata

composed = "é"           # U+00E9
decomposed = "e\u0301"   # U+0065, U+0301

assert len(composed) == 1
assert len(decomposed) == 2
assert len(composed.encode("utf-8")) == 2
assert len(decomposed.encode("utf-8")) == 3

assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
~~~

Trong Python, **len(str)** tính số code point theo biểu diễn chuỗi của ngôn ngữ; đây **không phải** số cụm ký tự hiển thị. Việc phân đoạn grapheme theo tiêu chuẩn Unicode cần thuật toán/thư viện thích hợp, nhất là với dấu kết hợp, emoji và các hệ chữ phức tạp.

## 3. Hình dạng lưu trữ của bốn loại dữ liệu

~~~text
1) STRING: "Aé"
   Ngữ nghĩa: văn bản
   UTF-8 khi mã hóa thành byte: [41][C3][A9]

2) MẢNG KÝ TỰ (đơn vị tùy ngôn ngữ)
   Ký tự/đơn vị mã:            ['A']['é']
   Có thể là char, code unit hoặc đối tượng ký tự.

3) MẢNG BYTE
   Giá trị byte:                [0x41][0xC3][0xA9]
   Chỉ trở thành văn bản sau khi được giải mã bằng UTF-8.

4) DÃY BIT của ba byte trên
   [01000001][11000011][10101001]
   Là 24 bit; bản thân các bit không tự nói chúng là văn bản.
~~~

Chuỗi **"Aé"** được biểu diễn trong bộ nhớ bằng cách nào phụ thuộc runtime và kiểu string; không phải mọi string lưu UTF-8, và có kiểu lưu thông tin bổ sung như độ dài/capacity. Hình chỉ minh họa **phép mã hóa UTF-8 ra byte**, không khẳng định sơ đồ bộ nhớ nội bộ của mọi string.

Mảng ký tự cũng không đồng nghĩa mảng byte:

- Trong **C**, **char** là một đơn vị byte của ngôn ngữ; C không mặc định biến **char[]** thành các Unicode code point.
- Trong **Java**, **char** là đơn vị **UTF-16 16 bit**; một code point ngoài BMP thường cần **hai char** (*surrogate pair*).
- Trong **Python**, không có kiểu **char** nguyên thủy tương đương C/Java; có thể dùng **str** độ dài 1, **list[str]**, hoặc một kiểu buffer phù hợp.
- Trong **JavaScript**, **String** được quan sát qua các đơn vị mã UTF-16 với một số API; không phải phần tử **s[i]** nào cũng là ký tự người dùng nhìn thấy.

## 4. Chuỗi: chọn khi ngữ nghĩa là văn bản

**String** thường là lựa chọn mặc định cho tên người dùng, thông điệp, nhãn hiển thị, đường dẫn văn bản, câu truy vấn và những giá trị cần quy tắc xử lý ngôn ngữ.

Các khả năng thường cần:

- **So sánh** hai chuỗi theo quy tắc xác định.
- **Tìm** ký tự hoặc chuỗi con.
- **Ghép** và xây dựng chuỗi.
- **Cắt** theo vị trí/ranh giới phù hợp.
- **Chuẩn hóa Unicode**, tìm kiếm không phân biệt hoa thường hoặc so sánh theo locale.

### Tính bất biến và cách xây chuỗi

Python **str**, Java **String** và JavaScript **String** đều là kiểu văn bản bất biến ở cấp chuỗi: không thể thay trực tiếp một vị trí trong đối tượng chuỗi có sẵn. Một thao tác “sửa” thường tạo giá trị chuỗi khác.

~~~python
name = "Data"
name = name + " Structures"
assert name == "Data Structures"

# name[0] = "d"  # TypeError: str không hỗ trợ gán từng vị trí.
~~~

Nếu phải ghép **rất nhiều đoạn**, việc liên tục tạo bản sao nội dung có thể gây chi phí lớn. Thường nên gom các phần rồi ghép một lần:

~~~python
pieces = ["Mảng", " · ", "Stack", " · ", "Queue"]
title = "".join(pieces)
assert title == "Mảng · Stack · Queue"
~~~

Với tổng độ dài kết quả **L**, một cách cài đặt nối mới bằng việc sao chép toàn bộ nội dung ở **mỗi lượt** có thể tốn **Θ(L²)** cho chuỗi gồm nhiều phần ngắn tăng dần. Dùng builder hoặc **join** thường cần thời gian **O(L)** để tạo kết quả cuối, ngoài chi phí tạo các phần tử ban đầu. Một số runtime có tối ưu nối chuỗi, nên khi dự đoán độ trễ cần kiểm tra đúng API/cách cài đặt.

### So sánh chuỗi cần đúng loại “bằng nhau”

| Mục tiêu | Cách so sánh phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Đúng cùng dãy code point/code unit theo quy tắc kiểu chuỗi | So sánh bằng nhau mặc định của kiểu | Có thể xem hai chuỗi Unicode tương đương về hiển thị là khác nhau. |
| Coi các dạng Unicode tương đương chuẩn hóa là cùng văn bản | Chuẩn hóa hai phía theo cùng một dạng như NFC rồi so sánh | Cần nhất quán khi lưu khóa và tra cứu. |
| Không phân biệt hoa thường | Áp dụng quy tắc so khớp phù hợp, ví dụ Unicode case folding | **lower()** chưa đủ cho mọi quy tắc ngôn ngữ. |
| Sắp xếp theo quy ước một ngôn ngữ | Bộ so sánh/collation theo locale | Thứ tự code point/byte không phải thứ tự từ điển của mọi ngôn ngữ. |
| So sánh bí mật hoặc mã xác thực | API so sánh byte có tính chất thời gian thích hợp | Đây là ngữ nghĩa dữ liệu nhị phân và bảo mật, không phải so sánh từ vựng. |

Khi dùng string làm **khóa bảng băm** hoặc **khóa của cây tìm kiếm**, quy tắc bằng nhau và so sánh phải nhất quán với chính sách chuẩn hóa. Chẳng hạn nếu hệ thống xem “é” dạng ghép và dạng tách là cùng một tên, cần chuẩn hóa **trước khi lưu và tra cứu** hoặc định nghĩa rõ lớp so khớp; nếu không, map có thể chứa hai khóa nhìn giống nhau.

## 5. Mảng ký tự: chọn khi cần quản lý từng đơn vị lưu trữ

**Mảng ký tự** hữu ích khi bài toán yêu cầu chỉnh sửa theo vị trí, dùng một buffer cố định, tương tác với API cấp thấp hoặc xử lý **đơn vị mã** cụ thể. Nó cũng được dùng làm bộ đệm xây chuỗi trong một số cài đặt.

~~~text
char array / buffer:
chỉ mục:     0      1      2      3       4
          ┌──────┬──────┬──────┬──────┬───────┐
          │ 'H'  │ 'o'  │ 'c'  │  ?   │   ?   │
          └──────┴──────┴──────┴──────┴───────┘
            ▲                  ▲
            └── length=3 ──────┘  capacity=5
~~~

Nếu dùng độ dài logic **length = 3**, các ô dự phòng không phải nội dung chuỗi. Nếu dùng quy ước **kết thúc bằng byte NUL** trong C, cần một ô chứa **'\0'** sau nội dung. Hai quy ước **độ dài tường minh** và **kết thúc bằng dấu** cần được phân biệt.

### C: mảng char và dấu kết thúc NUL

~~~c
#include <stdio.h>
#include <string.h>

int main(void) {
    char label[] = "Hoc";      /* {'H','o','c','\0'} */
    printf("%zu\n", strlen(label));  /* 3 byte trước NUL */

    char raw[3] = {'H', 'o', 'c'};
    /* raw không có NUL kết thúc: không truyền raw cho strlen
       hoặc printf("%s", raw) như một C string hợp lệ. */

    unsigned char packet[4] = {0x00, 0x41, 0xFF, 0x7F};
    printf("%zu\n", sizeof packet);  /* 4 đơn vị byte C */
    return 0;
}
~~~

Trong C, **strlen** đếm số **byte char trước byte 0**, không đếm số code point Unicode hay số ký tự hiển thị. Nếu chuỗi UTF-8 chứa tiếng Việt, một code point có thể chiếm nhiều byte. C string kết thúc ở NUL đầu tiên, nên dữ liệu nhị phân có byte 0 phải được xử lý bằng **độ dài tường minh** thay vì chỉ dựa vào **strlen**.

**Bất biến với buffer kiểu C string:** phải có đủ capacity cho **nội dung + ký tự NUL**, và mọi phép ghi/ghép phải bảo đảm không vượt phạm vi. Với char array không dùng NUL, bất biến có thể là **0 ≤ length ≤ capacity**, còn phần tử tại chỉ mục **length** không nhất thiết là NUL.

### Java: char[] là các đơn vị UTF-16

~~~java
String text = "A\uD83D\uDE0A";   // Chữ A và emoji 😊.
char[] units = text.toCharArray();

System.out.println(text.length());              // 3 UTF-16 code unit.
System.out.println(units.length);                // 3 char.
System.out.println(text.codePointCount(0, text.length())); // 2 code point.
~~~

Việc cắt một **surrogate pair** ở giữa có thể làm mất khả năng biểu diễn code point ban đầu khi xử lý văn bản. Từ “mảng char” không bảo đảm mỗi phần tử là một ký tự có thể hiển thị độc lập.

**Đổi lấy khả năng sửa:** mảng ký tự có thể cần tự quản lý kích thước, chỗ trống, dấu kết thúc, tính hợp lệ của encoding và vòng đời buffer. Nó phù hợp khi đó là những yêu cầu đã được định nghĩa; xử lý văn bản đa ngôn ngữ ở cấp ứng dụng thường nên bắt đầu bằng kiểu string và API Unicode.

## 6. Mảng byte: biểu diễn truyền tải, lưu trữ và dữ liệu nhị phân

**Byte array** là lựa chọn trực tiếp cho dữ liệu mà mỗi phần tử là một octet/byte: ảnh, âm thanh, gói tin, mã hóa, nén, hash digest, định dạng tệp và các bản tin cần kích thước chính xác theo byte.

Một dãy byte có thể là UTF-8, UTF-16, một phần của tệp PNG hoặc chỉ là các giá trị ngẫu nhiên. **Kiểu byte array không tự lưu thông tin đó**. Khi chuyển giữa văn bản và byte, phải xác định encoding:

~~~text
Văn bản Unicode    -- encode UTF-8 -->    byte array
     "é"                                [0xC3, 0xA9]

Văn bản Unicode    <-- decode UTF-8 --    byte array

Encoding và decoding là thao tác có ngữ nghĩa,
không phải chỉ đổi tên kiểu biến.
~~~

~~~python
text = "Cà phê"
payload = text.encode("utf-8")  # bytes: chuỗi byte bất biến.
assert isinstance(payload, bytes)
assert payload.decode("utf-8") == text

mutable = bytearray(payload)     # Bộ đệm byte có thể thay đổi.
mutable[0] = ord("c")
assert mutable.decode("utf-8") == "cà phê"

binary = bytes([0x00, 0xFF, 0x41])
assert len(binary) == 3
# binary.decode("utf-8")  -> UnicodeDecodeError vì 0xFF không hợp lệ.
~~~

**Không phải mọi byte array đều giải mã được bằng UTF-8.** Đối với đầu vào không hợp lệ, API decoding có thể ném lỗi, thay thế bằng ký tự U+FFFD hoặc bỏ qua byte tùy chính sách. Việc bỏ qua/thay thế có thể làm mất thông tin; với dữ liệu cần khôi phục chính xác, phải chọn chiến lược rõ ràng.

### Vì sao cắt byte có thể làm hỏng văn bản?

~~~python
encoded = "é".encode("utf-8")
assert encoded == bytes([0xC3, 0xA9])

first_byte = encoded[:1]
# first_byte.decode("utf-8") -> UnicodeDecodeError.
~~~

Byte **0xC3** là byte đầu của một mã UTF-8 nhiều byte; cắt sau byte đó tạo ra một dãy UTF-8 chưa hoàn chỉnh. Khi cần cắt **văn bản** theo ký tự, hãy thao tác ở cấp Unicode hoặc dùng bộ giải mã tăng dần và ranh giới code point hợp lệ, thay vì tùy ý cắt trên byte.

Ngược lại, khi giao thức yêu cầu **đúng 4 byte đầu** của header, cắt theo byte mới là chính xác. Mỗi giao thức cần định nghĩa độ dài và thứ tự byte (*endianness*) của các trường số nguyên nhiều byte, song đó là quy tắc của định dạng nhị phân chứ không phải của string.

## 7. Dãy bit: đóng gói nhiều cờ trong ít bộ nhớ

Một dãy bit là **một chuỗi có thứ tự các giá trị 0 hoặc 1**. Có thể cài đặt bằng:

- Một mảng các boolean hoặc byte: dễ truy cập, nhưng thường dùng ít nhất một byte hoặc nhiều hơn cho mỗi cờ.
- Một **bitset đóng gói**: gom nhiều bit vào mỗi byte/word.
- Một số nguyên dùng làm **bitmask**: tiện cho tập cờ nhỏ, khi giới hạn số bit phù hợp.
- Một định dạng nén/bitmap chuyên dụng khi tập rất lớn và phân bố thưa/đậm đặc thay đổi.

Ví dụ 10 cờ:

~~~text
Chỉ mục bit:       9 8 7 6 5 4 3 2 1 0
Giá trị:           0 0 1 0 0 1 0 0 1 1

Lưu dưới dạng bitset đóng gói cần ceil(10 / 8) = 2 byte,
chưa kể metadata của container.
~~~

Với **U** cờ, phần dữ liệu bit đóng gói cần:

\[
B_{\text{packed}}=\left\lceil\frac{U}{8}\right\rceil\ \text{byte}.
\]

Ví dụ, **1.000.000 cờ** cần tối thiểu **125.000 byte** dữ liệu bit (khoảng 122 KiB), so với khoảng **1.000.000 byte** nếu mỗi cờ chiếm đúng một byte. Đó là mức tiết kiệm **8 lần ở phần dữ liệu thô**; kích thước đối tượng, bộ đệm, căn chỉnh và metadata sẽ làm số liệu thực tế khác đi.

### Quy ước thứ tự bit

Nếu bit thứ **i** dùng byte thứ **i // 8** và vị trí **i % 8** tính từ bit thấp nhất (*least significant bit*, LSB), thì:

~~~text
bit index:          7 6 5 4 3 2 1 0
byte khi bit 0 và 3 bật:   0 0 0 0 1 0 0 1   = 0x09
~~~

Đây là **một quy ước cụ thể**. Một định dạng khác có thể đánh số từ bit cao nhất (*MSB-first*). Đừng nhầm **thứ tự bit bên trong byte** với **thứ tự byte của số nguyên nhiều byte** (*endianness*); hai quy ước có thể độc lập.

### Cài đặt bitset bằng bytearray

~~~python
class BitSet:
    def __init__(self, universe_size):
        if universe_size < 0:
            raise ValueError("universe_size phải không âm")
        self._size = universe_size
        self._bytes = bytearray((universe_size + 7) // 8)

    def _position(self, index):
        if not (0 <= index < self._size):
            raise IndexError("bit index ngoài miền")
        return divmod(index, 8)

    def set(self, index):
        byte_index, bit_index = self._position(index)
        self._bytes[byte_index] |= 1 << bit_index

    def clear(self, index):
        byte_index, bit_index = self._position(index)
        self._bytes[byte_index] &= ~(1 << bit_index)

    def contains(self, index):
        byte_index, bit_index = self._position(index)
        return bool(self._bytes[byte_index] & (1 << bit_index))


visited = BitSet(10)
visited.set(0)
visited.set(3)
visited.set(9)
assert visited.contains(3)
assert not visited.contains(2)
visited.clear(3)
assert not visited.contains(3)
~~~

Với word/byte truy cập trực tiếp, **set**, **clear**, **contains** đều O(1) trong mô hình RAM cho một chỉ mục hợp lệ. Tạo bitset toàn số 0 tốn **O(U/8)** byte lưu trữ và công việc khởi tạo theo số byte cấp phát, không phải O(1) cho toàn bộ mảng. Đếm mọi bit bật có thể dùng phép **popcount** trên từng word để tiết kiệm thời gian thực tế; chi phí quét các word vẫn tăng theo số word cần đọc.

### Vì sao không phải lúc nào bitset cũng tiết kiệm?

Nếu miền khóa **0 đến U - 1** rất lớn nhưng chỉ có **k** phần tử hoạt động với **k ≪ U**, bitset thường vẫn dùng **Θ(U) bit**. **Hash set** chỉ lưu khóa đang có có thể phù hợp hơn khi miền cực thưa, dù mỗi khóa có overhead lớn. Nếu cần duyệt các phần tử theo thứ tự, một danh sách/mảng đã sắp xếp hoặc cấu trúc bitmap nén có thể có lợi tùy tải.

## 8. Chi phí thao tác: so sánh trên đúng đơn vị kích thước

Đặt:

- **n**: số phần tử logic đang xét, tùy loại có thể là code unit, ký tự trong một kiểu mảng, byte hoặc bit.
- **L**: số byte của biểu diễn đã mã hóa.
- **k**: số đơn vị được sao chép hoặc xử lý.
- **w**: số bit trong một word máy khi triển khai bitset theo word.

| Tác vụ | String | Mảng ký tự | Mảng byte | Bitset đóng gói |
| --- | --- | --- | --- | --- |
| Đọc một **đơn vị lưu trữ** theo chỉ mục | Thường O(1) với API chỉ mục code unit/code point có hỗ trợ trực tiếp; tùy encoding/kiểu | O(1) cho phần tử mảng | O(1) cho byte | O(1) cho một bit với byte/word và mask |
| Quét toàn bộ nội dung | O(n) theo đơn vị nội bộ; xử lý Unicode phức tạp có thể cần hơn một bước cho mỗi cụm hiển thị | O(n) | O(L) | O(U/w) phép xử lý word nếu dùng thuật toán theo word; quét từng bit là O(U) |
| Tạo bản sao k đơn vị | Thường O(k), tùy API và kiểu | O(k) | O(k) | O(ceil(k/w)) word nếu sao chép theo word |
| Thay một đơn vị tại chỗ | Không có API ghi tại chỗ với string bất biến | O(1) khi ghi hợp lệ | O(1) nếu mutable | O(1) bằng phép mask |
| Chèn/xóa giữa dãy liên tục | Thường tạo chuỗi mới, có thể O(n) | O(n) nếu phải dời phần tử | O(L) nếu phải dời byte | O(U/w) hoặc O(U) tùy cài đặt và độ dịch bit |
| Bộ nhớ dữ liệu cơ bản | Phụ thuộc encoding và runtime | n × kích thước đơn vị char | L byte | ceil(U/8) byte |

Đây là **mức độ khái quát**, không phải cam kết cho mọi API. Ví dụ, string mã hóa UTF-8 có thể cần lần từ đầu để tìm *code point* thứ i nếu không có bảng chỉ mục; thao tác trên một *grapheme cluster* cần quy tắc Unicode bổ sung. Trong Python, **str indexing** trả code point và thường O(1) theo mô hình cài đặt thông dụng, nhưng không có nghĩa truy cập *ký tự hiển thị* thứ i cũng O(1).

Đối với **bitset**, thao tác AND/OR/XOR trên toàn bộ hai dãy cùng kích thước có thể thực hiện theo word, tốn O(U/w) phép toán word. Nếu chỉ bật một cờ đã biết vị trí, không cần duyệt cả dãy.

## 9. Bất biến và lỗi đặc trưng của từng biểu diễn

| Biểu diễn | Bất biến phải giữ | Lỗi điển hình |
| --- | --- | --- |
| **String Unicode** | Nội dung hợp lệ theo hợp đồng kiểu; so sánh/chuẩn hóa nhất quán nếu làm khóa | Cắt nhầm grapheme; dùng byte length làm số ký tự; so sánh theo byte khi cần collation. |
| **Char array + length** | **0 ≤ length ≤ capacity**, đơn vị ký tự đúng kiểu, các đoạn được chọn hợp lệ | Vượt biên; lẫn code unit với code point; quên cập nhật length. |
| **C string NUL-terminated** | Có NUL kết thúc trong vùng lưu trữ hợp lệ; không dùng NUL giữa nội dung nếu API cần đọc hết | Gọi strlen trên buffer không có NUL; quên dành một ô kết thúc. |
| **Byte array** | **0 ≤ length ≤ capacity**; byte trong miền; encoding/format được xác định bên ngoài | Giải mã sai encoding; cắt giữa mã UTF-8; nhầm thứ tự byte. |
| **Bitset** | **0 ≤ index < U**; thống nhất bit order; các bit đệm cuối được xử lý đúng | Sai shift/mask; nhầm MSB/LSB; đọc bit đệm như cờ hợp lệ. |

Với bitset có **U** không chia hết cho 8, byte cuối chứa những **bit đệm** không thuộc miền logic. Ví dụ U = 10 thì cần 2 byte, nhưng chỉ 10/16 bit hợp lệ. Khi đếm, so sánh hoặc ghi dữ liệu ra giao thức, cần bảo đảm **sáu bit đệm** còn lại không bị hiểu là cờ đã bật. Một quy ước thông dụng là giữ chúng bằng 0 hoặc mask chúng đi trong những thao tác cần thiết.

## 10. Bài toán thực tế 1: nhập tên và tìm kiếm tiếng Việt

Một ứng dụng nhận tên hiển thị, ví dụ **“Cà phê”**, cho phép nhập lại và so sánh tên. Dữ liệu này là **văn bản Unicode**, nên nên dùng **string**, không dùng byte array làm kiểu xử lý chính.

Quy trình hợp lý:

1. Nhận dữ liệu từ API; nếu dữ liệu truyền đến là byte, **decode** theo encoding đã thỏa thuận (thường UTF-8).
2. Xác định yêu cầu so sánh: phân biệt dấu/hoa thường hay không, có cần chuẩn hóa Unicode không.
3. Áp dụng quy tắc chuẩn hóa nhất quán khi **lưu** và **tra cứu**.
4. Chỉ **encode** trở lại byte khi xuất tệp hoặc gửi mạng.

~~~python
import unicodedata

def canonical_key(text):
    # Chuẩn hóa tương đương Unicode, không bỏ dấu.
    return unicodedata.normalize("NFC", text).casefold()

first = "Café"
second = "Cafe\u0301"

assert canonical_key(first) == canonical_key(second)
~~~

**Lưu ý:** đây là ví dụ về **so khớp không phân biệt kiểu chữ sau NFC**, chưa phải **collation theo tiếng Việt** và cũng không tự xử lý mọi quy tắc nghiệp vụ về tên. Nếu một hệ thống không muốn coi hoa/thường là như nhau, đừng tự ý áp dụng casefold.

Nếu cần cho con trỏ di chuyển theo **ký tự hiển thị** hoặc giới hạn “tối đa 20 ký tự người dùng thấy”, hãy dùng cơ chế xử lý grapheme. **len(text) ≤ 20** không đủ bảo đảm quy tắc này trong mọi trường hợp.

## 11. Bài toán thực tế 2: tệp/gói tin có phần đầu và payload

Giả sử một định dạng đơn giản có:

~~~text
Byte offset:
0        1        2        3       ...
┌────────┬────────┬────────┬─────────────────┐
│ magic  │ length │ flags  │ payload (UTF-8) │
└────────┴────────┴────────┴─────────────────┘

magic = 0xA5; length = số byte payload, 0..255.
flags: bit 0 = compressed, bit 1 = urgent.
~~~

Ở đây:

- **Toàn bộ gói tin** là **mảng byte**, vì giao thức quy định kích thước chính xác theo byte.
- **Payload** là **văn bản** sau khi giải mã UTF-8 (giả sử quy tắc giao thức như vậy).
- **flags** là một **bitmask** có hai bit mang ý nghĩa riêng.
- **length** là số byte payload, không phải số code point hay ký tự hiển thị.

~~~python
def parse_packet(packet):
    if len(packet) < 3:
        raise ValueError("Thiếu header")
    if packet[0] != 0xA5:
        raise ValueError("Magic không hợp lệ")

    length = packet[1]
    flags = packet[2]
    if len(packet) != 3 + length:
        raise ValueError("Sai độ dài payload")

    data = packet[3:]
    return {
        "compressed": bool(flags & 0b00000001),
        "urgent": bool(flags & 0b00000010),
        "payload": data,  # Giữ là bytes cho đến khi xử lý theo flags.
    }


message = "Hi!"
raw = message.encode("utf-8")
packet = bytes([0xA5, len(raw), 0b00000010]) + raw
parsed = parse_packet(packet)
assert parsed["urgent"] and not parsed["compressed"]
assert parsed["payload"].decode("utf-8") == "Hi!"
~~~

Khi **compressed = True**, payload có thể là dữ liệu nén nên **không được decode UTF-8 ngay**. Cần giải nén bằng thuật toán mà giao thức quy định, kiểm tra kết quả rồi mới giải mã thành văn bản nếu thực sự là văn bản. Ví dụ này nhấn mạnh **cùng một dãy byte có ý nghĩa phụ thuộc metadata và hợp đồng giao thức**.

## 12. Bài toán thực tế 3: đánh dấu đỉnh đã thăm trong đồ thị

Khi duyệt BFS/DFS một đồ thị có các đỉnh được đánh số **0 đến V-1**, ta cần đánh dấu mỗi đỉnh **đã thăm hay chưa**.

Ba lựa chọn:

- **list[bool]**: dễ đọc và thuận tiện khi **V** vừa phải; mỗi phần tử có overhead theo cách lưu của ngôn ngữ.
- **bytearray(V)**: một byte cho mỗi cờ, có thể cập nhật trực tiếp.
- **bitset(V)**: khoảng **ceil(V/8)** byte cho phần dữ liệu bit, phù hợp khi **V** lớn và ID đỉnh dày.

~~~python
from collections import deque

def reachable_count(adjacency, start):
    vertex_count = len(adjacency)
    if not (0 <= start < vertex_count):
        raise IndexError("Đỉnh bắt đầu không hợp lệ")

    visited = BitSet(vertex_count)  # Dùng lớp ở mục 7.
    waiting = deque([start])
    visited.set(start)
    count = 0

    while waiting:
        vertex = waiting.popleft()
        count += 1
        for neighbor in adjacency[vertex]:
            if not visited.contains(neighbor):
                visited.set(neighbor)
                waiting.append(neighbor)
    return count


graph = [[1, 2], [0, 3], [0], [1], []]
assert reachable_count(graph, 0) == 4
~~~

Với danh sách kề hợp lệ và mỗi đỉnh được đưa vào queue tối đa một lần, BFS vẫn có độ phức tạp **O(V + E)** thời gian. Thay **visited** từ mảng boolean sang bitset chủ yếu thay đổi **cách lưu trạng thái** và có thể giảm bộ nhớ; không làm BFS thành O(1). Các thao tác bit đòi hỏi phép mask/shift nên có thể có hằng số thời gian khác.

Nếu **ID đỉnh rất thưa** như 10, 1.000.000 và 1.000.000.000, cấp bitset đến ID lớn nhất có thể lãng phí. Khi đó nên **ánh xạ ID về chỉ mục liên tục**, hoặc dùng set/map tùy đặc tả.

## 13. Bài toán thực tế 4: kiểm tra cạnh bằng bitmap

Đồ thị có **V** đỉnh có thể lưu trạng thái tồn tại cạnh trong **ma trận kề**. Nếu mỗi ô là boolean một byte, phần dữ liệu cần khoảng **V² byte**; nếu đóng gói từng ô thành một bit, cần khoảng **ceil(V²/8) byte**. Điều này đặc biệt hữu ích khi đồ thị **dày** và thường xuyên kiểm tra cạnh **u → v**.

~~~text
V = 4, chỉ mục cặp đỉnh (u, v) = u*V + v.

        v=0 v=1 v=2 v=3
u=0      0   1   0   0
u=1      1   0   1   0
u=2      0   0   0   1
u=3      0   0   0   0

Biểu diễn logic có 16 cờ -> chỉ 2 byte dữ liệu bit.
~~~

Nhưng với đồ thị **thưa**, một ma trận bit vẫn tốn Θ(V²) bit, trong khi **danh sách kề** cần O(V + E) đơn vị lưu trữ phù hợp. Danh sách kề thường tiết kiệm hơn nếu E rất nhỏ so với V². Quyết định còn phụ thuộc tần suất **hỏi có cạnh hay không**, **liệt kê láng giềng**, **thêm/xóa cạnh**, và có cần tính giao của các tập láng giềng bằng phép AND trên word hay không.

**Điểm kết nối với cấu trúc dữ liệu:** bitset là một phương thức **biểu diễn tập/ma trận**, chứ không thay thế ý nghĩa đỉnh, cạnh, bất biến đồ thị hay thuật toán duyệt.

## 14. Mảng byte và bitmask trong API: thiết kế ranh giới rõ ràng

Một nguyên tắc quan trọng là **không dùng một kiểu duy nhất cho mọi tầng xử lý**. Ví dụ với hệ thống thông báo:

~~~text
Người dùng nhập        "Thông báo mới"       (string/Unicode)
        │
        ▼ encode UTF-8
Gửi qua socket         byte array             (đúng định dạng byte)
        │
        ▼ header: flags byte
Các tùy chọn           bitmask/bitset         (mỗi bit một điều kiện)
        │
        ▼ decode UTF-8 khi cần hiển thị
Ứng dụng nhận          string/Unicode
~~~

Tương tự, **mã khóa** của bảng băm có thể là string hay bytes tùy giao thức. Nếu hai khóa **"A"** và **b"A"** nhìn tương tự nhưng là hai kiểu/giá trị khác nhau trong ứng dụng, cần quy tắc chuyển đổi rõ ràng. Với lưu trữ lâu dài, nên quy định encoding, normalization và tính ổn định của khóa để tránh không tìm lại được dữ liệu.

Các cấu trúc **stack/queue** có thể vận chuyển cả string lẫn byte array; chúng quy định **thứ tự lấy phần tử**, không quyết định payload là văn bản hay nhị phân. **Heap** có thể dùng string làm nhãn nhưng so sánh ưu tiên theo số; **cây** có thể sắp xếp khóa string theo comparator đã chọn. Việc chọn **kiểu dữ liệu** và chọn **cấu trúc tổ chức** là hai quyết định phối hợp với nhau.

## 15. Các sai lầm thường gặp

| Nhận định sai | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Một ký tự luôn bằng một byte.” | Cắt sai UTF-8, kiểm tra độ dài sai | Một code point có thể cần nhiều byte; một ký tự hiển thị có thể có nhiều code point. |
| “**len(string)** luôn bằng số chữ người dùng thấy.” | Giới hạn ký tự và thao tác con trỏ sai | Đếm grapheme riêng khi nghiệp vụ cần. |
| “Mảng char trong Java chứa mỗi Unicode ký tự trên một ô.” | Tách surrogate pair | **char** là UTF-16 code unit. |
| “**char[]** trong C luôn là C string.” | Đọc vượt biên khi không có NUL | Char array có thể là buffer thô; C string cần dấu NUL kết thúc. |
| “Bytes là văn bản.” | Decode sai encoding, gặp lỗi dữ liệu nhị phân | Bytes là dãy octet; phải biết encoding/format. |
| “Cắt 10 byte đầu của UTF-8 luôn tạo 10 ký tự.” | Cắt giữa code point | Cắt văn bản tại ranh giới Unicode thích hợp. |
| “Bitset luôn nhỏ hơn mọi cấu trúc tập hợp.” | Lãng phí khi miền khóa lớn, thưa | So sánh chi phí **miền U** với **số mục đang có k**. |
| “Không cần biết thứ tự bit.” | Truyền dữ liệu sai vị trí cờ | Quy định MSB-first/LSB-first và độ dài logic. |
| “String bất biến nên mọi thao tác ghép đều O(1).” | Ghép vòng lặp nhiều lần gây bản sao lớn | Xem xét builder/join và tổng kích thước kết quả. |
| “So sánh theo byte là đủ cho thứ tự từ điển.” | Thứ tự sắp xếp gây ngạc nhiên | Chọn collation theo locale nếu nghiệp vụ cần. |
| “Bitset làm thuật toán đồ thị nhanh hơn về Big-O.” | Đánh giá sai độ phức tạp duyệt | Bitset chủ yếu đổi cách lưu và hằng số; phân tích thuật toán vẫn dựa trên V, E. |

## 16. Quy trình chọn kiểu dữ liệu theo nhu cầu

Hãy đi qua sáu câu hỏi sau trước khi triển khai:

1. **Ngữ nghĩa đầu vào:** đây là văn bản hiển thị, các đơn vị ký tự của một encoding, byte của một giao thức hay chỉ các cờ 0/1?
2. **Đơn vị đo kích thước:** cần biết code point, grapheme, code unit, byte hay bit? Định nghĩa rõ khi viết API và kiểm tra giới hạn.
3. **Thao tác trọng tâm:** tìm kiếm văn bản, sửa trong vùng nhớ cố định, chuyển file/mạng, bật/tắt bit, hay kiểm tra membership?
4. **Quyền sửa và chia sẻ bộ nhớ:** dữ liệu cần bất biến hay mutable? Slice là bản sao hay view? Có aliasing với vùng đệm khác không?
5. **Kích thước và phân bố:** độ dài byte trung bình, số cờ U, mật độ bit bật, số lần append/scan và tính cục bộ khi truy cập là bao nhiêu?
6. **Hợp đồng tương tác:** encoding, Unicode normalization, byte order, bit order, length/capacity và cách báo lỗi đã được xác định chưa?

Có thể dùng bảng quyết định ngắn:

| Nhu cầu chính | Lựa chọn ưu tiên | Điều cần xác minh thêm |
| --- | --- | --- |
| Tên, câu, văn bản tiếng Việt/Unicode | **String** | Chuẩn hóa, phân đoạn grapheme, so khớp và hiển thị. |
| Sửa một buffer các code unit đã xác định | **Mảng ký tự/builder** | Kiểu char, length/capacity, tính hợp lệ của encoding. |
| Gửi/nhận gói tin, lưu file nhị phân | **Mảng byte** | Định dạng, encoding khi có văn bản, byte order. |
| Lưu nhiều cờ với ID 0..U-1 dày | **Bitset** | Bit order, U, padding, độ chênh giữa dữ liệu và metadata. |
| Tập ID cực thưa | **Hash set / tập hợp phù hợp** | Chi phí mỗi khóa, phân bố và nhu cầu duyệt theo thứ tự. |
| Tìm kiếm và sắp xếp theo ngôn ngữ | **String + comparator/collator** | Quy tắc locale, Unicode, khóa chuẩn hóa. |
| Ma trận cạnh đồ thị dày, truy vấn cạnh thường xuyên | **Bitmap/ma trận bit** | O(V²) bit và cách đánh số đỉnh. |

## 17. Tự kiểm tra

1. Hai văn bản trông giống “é” có nhất thiết có cùng byte UTF-8 và cùng số code point không? Minh họa bằng NFC và dạng kết hợp.
2. Vì sao **strlen** trong C không thể dùng làm hàm đếm ký tự tiếng Việt và cũng không phù hợp để đo độ dài một payload nhị phân có byte 0?
3. Một chuỗi Java chứa chữ **A** và emoji **😊** có bao nhiêu UTF-16 code unit, bao nhiêu code point? Hai con số có cần bằng nhau không?
4. Nếu yêu cầu đọc **16 byte đầu của gói tin**, nên dùng string hay byte array? Nếu yêu cầu đọc **16 ký tự hiển thị đầu của thông điệp** thì sao?
5. Với **U = 1.000.000** cờ, phần dữ liệu bitset cần bao nhiêu byte? Vì sao kích thước đối tượng thực tế có thể lớn hơn?
6. Nếu đỉnh đồ thị được đánh số ngẫu nhiên đến hàng tỷ nhưng chỉ có vài nghìn đỉnh, dùng bitset trực tiếp theo ID có thể gặp vấn đề gì?
7. Khi nào phép **a[1:4]** trong một thư viện tạo bản sao, khi nào tạo view? Tại sao điều đó ảnh hưởng đến khả năng sửa nguồn?
8. Vì sao so sánh string bằng byte UTF-8 có thể không đáp ứng yêu cầu sắp xếp theo từ điển tiếng Việt?
9. Nếu một dãy bit có 10 cờ đóng gói trong hai byte, sáu bit còn lại trong byte cuối phải được xử lý thế nào?
10. Vì sao thay mảng boolean bằng bitset cho **visited** của BFS không tự làm toàn bộ thuật toán trở thành O(V/8)?

**Ghi nhớ:** **string** mô tả *văn bản*, **mảng ký tự** mô tả *các đơn vị char/code unit trong một buffer*, **mảng byte** mô tả *dữ liệu nhị phân theo byte*, còn **bitset** mô tả *các trạng thái 0/1 được đóng gói*. Chọn kiểu theo **ngữ nghĩa** trước, rồi phân tích **đơn vị truy cập, quyền sửa, bất biến, độ dài, bộ nhớ và độ phức tạp**. Các chuyển đổi giữa văn bản, byte và bit phải có quy ước tường minh; nếu không, một dữ liệu trông giống nhau có thể được chương trình hiểu theo những cách rất khác nhau.
