# Ký tự, Unicode, điểm mã và mã hóa UTF-8, UTF-16

Chữ “Đ”, dấu sắc, biểu tượng “😀” và cả dấu cách đều có thể xuất hiện trong chương trình. Nhưng máy tính lưu trữ và truyền dữ liệu dưới dạng **bit và byte**, không lưu trực tiếp hình dáng chữ mà ta nhìn thấy. Làm thế nào để hai chương trình ở hai hệ điều hành khác nhau cùng hiểu một chuỗi tiếng Việt? Vì sao một emoji có thể chiếm bốn byte ở UTF-8 nhưng hai đơn vị mã ở UTF-16? Tại sao hai từ trông giống nhau đôi khi so sánh bằng nhau lại cho kết quả sai?

Để trả lời, cần phân biệt **ký tự**, **điểm mã Unicode**, **đơn vị mã** và **byte**. Đây là nền tảng của biểu diễn thông tin trong khoa học máy tính, gắn trực tiếp với chuỗi trong ngôn ngữ lập trình, dữ liệu trong cơ sở dữ liệu, giao tiếp qua mạng, việc đọc/ghi tệp và các bài toán xử lý văn bản thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt ký tự trừu tượng, hình dạng hiển thị (*glyph*), điểm mã (*code point*), đơn vị mã (*code unit*) và byte.
2. Đọc ký hiệu Unicode như `U+0041`, `U+00E9`, `U+1F600`; biết phạm vi điểm mã và quy tắc điểm mã vô hướng.
3. Giải thích cách UTF-8 và UTF-16 mã hóa điểm mã; đọc các ví dụ cụ thể dưới dạng thập lục phân.
4. Phân biệt độ dài theo byte, theo đơn vị mã, theo điểm mã và theo cụm ký tự mà người dùng cảm nhận.
5. Nhận diện vấn đề chuẩn hóa Unicode, thứ tự byte (*endianness*), BOM, giải mã sai và chuỗi mã hóa không hợp lệ.
6. Ứng dụng kiến thức khi thiết kế chương trình xử lý chuỗi, lưu trữ, trao đổi dữ liệu và kiểm thử tiếng Việt.

## 1. Từ văn bản người nhìn thấy đến dữ liệu máy xử lý

Hãy xem chuỗi hiển thị **“Hà 😀”**. Con người nhìn thấy các chữ, khoảng trắng và biểu tượng. Máy tính cần một quy trình nhiều lớp:

~~~mermaid
flowchart TD
    A["Văn bản người dùng nhập"] --> B["Các ký tự trừu tượng và cụm hiển thị"]
    B --> C["Dãy điểm mã Unicode"]
    C --> D["Quy tắc mã hóa: UTF-8 hoặc UTF-16"]
    D --> E["Các đơn vị mã"]
    E --> F["Các byte lưu trên đĩa hoặc truyền qua mạng"]
    F --> G["Giải mã theo cùng chuẩn"]
    G --> H["Dãy điểm mã và chuỗi trong chương trình"]
    H --> I["Phông chữ + bộ dựng chữ → hình hiển thị"]
~~~

Đây là sơ đồ khái niệm. Trong triển khai, chương trình có thể thao tác trực tiếp trên chuỗi đã giải mã, còn quá trình biến ký tự thành hình hiển thị phụ thuộc bộ máy dựng chữ (*text shaping*), phông chữ và môi trường hiển thị.

| Khái niệm | Câu hỏi mà nó trả lời | Ví dụ |
| --- | --- | --- |
| Ký tự (*character*) | Đây là đơn vị văn bản mang ý nghĩa gì? | Chữ A, chữ đ, dấu sắc |
| Hình chữ (*glyph*) | Nó được vẽ trên màn hình theo hình dáng nào? | Cùng chữ A nhưng có thể khác phông, kiểu chữ |
| Điểm mã (*code point*) | Unicode gán số nào cho đơn vị được mã hóa? | A = U+0041 |
| Đơn vị mã (*code unit*) | Một bước mã hóa dùng các đơn vị bao nhiêu bit? | UTF-8: 8 bit; UTF-16: 16 bit |
| Byte | Dãy bit thực tế được lưu hoặc truyền ra sao? | U+0041 ở UTF-8 = byte `41` |
| Cụm ký tự mở rộng (*extended grapheme cluster*) | Người dùng thường cảm nhận một đơn vị văn bản ở đâu? | `e` + dấu sắc kết hợp có thể trông như một chữ é |

**Không nên đồng nhất** “một ký tự nhìn thấy” với “một điểm mã”, “một byte” hoặc “một đơn vị mã”. Sự khác nhau này là nguồn gốc của nhiều lỗi xử lý văn bản.

## 2. Unicode giải quyết vấn đề gì?

Trước khi có cách biểu diễn văn bản thống nhất trên nhiều hệ thống, các **bảng mã ký tự** có thể gán cùng một giá trị byte cho những ký tự khác nhau. Nếu bên gửi và bên nhận hiểu byte theo hai bảng mã khác nhau, chữ bị biến dạng.

**ASCII** là một bảng mã 7 bit, có 128 giá trị từ 0 đến 127, gồm chữ Latin cơ bản, chữ số, dấu câu và ký tự điều khiển. Chẳng hạn chữ `A` tương ứng số thập phân 65, hay thập lục phân `41`. ASCII không chứa đủ các chữ và dấu trong tiếng Việt, các hệ chữ khác hoặc emoji.

**Unicode** là tiêu chuẩn chung gán **điểm mã** cho nhiều ký tự và ký hiệu trong các ngôn ngữ, đồng thời quy định các thuộc tính và thuật toán xử lý văn bản liên quan. Unicode **không phải chỉ là một bảng byte** hay một dạng lưu tệp cụ thể. Để biến các điểm mã thành byte, chương trình chọn một **dạng mã hóa Unicode** như UTF-8 hoặc UTF-16.

Hai chương trình có thể dùng hai cách mã hóa khác nhau nhưng sau khi giải mã đúng vẫn thu được cùng dãy điểm mã Unicode.

### 2.1. Ký hiệu U+ và hệ thập lục phân

Điểm mã thường được viết ở dạng `U+` theo sau là số **thập lục phân** (hexadecimal):

| Ký hiệu | Giá trị thập phân | Ý nghĩa |
| --- | ---: | --- |
| `U+0041` | 65 | Chữ A Latin viết hoa |
| `U+0061` | 97 | Chữ a Latin viết thường |
| `U+00E9` | 233 | Chữ é được dựng sẵn (*precomposed*) |
| `U+0110` | 272 | Chữ Đ Latin viết hoa có gạch ngang |
| `U+0301` | 769 | Dấu sắc kết hợp (*combining acute accent*) |
| `U+20AC` | 8364 | Ký hiệu euro € |
| `U+1F600` | 128512 | Emoji 😀 |

Hệ 16 dùng các chữ số `0`–`9` và `A`–`F`. Trong ngữ cảnh này, `U+0041` **là cách ghi số của điểm mã**, còn `41` đứng trong một bảng byte là **giá trị byte thập lục phân**. Cùng hai chữ số không có nghĩa chúng luôn là cùng loại dữ liệu.

### 2.2. Điểm mã và giá trị vô hướng Unicode

Không gian điểm mã Unicode trải từ **U+0000 đến U+10FFFF**, tổng cộng 1.114.112 vị trí số khả dĩ. Tuy nhiên:

- Không phải mọi vị trí đều được gán cho một ký tự.
- Dải **U+D800 đến U+DFFF** được dành riêng cho **đơn vị đại diện UTF-16 (surrogates)**; đây không phải các **giá trị vô hướng Unicode (*Unicode scalar values*)** hợp lệ để mã hóa riêng.
- Các giá trị vô hướng hợp lệ là các điểm mã từ U+0000 đến U+10FFFF, **trừ** dải surrogate trên.

Một điểm mã nằm trong phạm vi hợp lệ không nhất thiết đã được gán ký tự. Hai khái niệm “hợp lệ để mã hóa” và “đang được Unicode gán cho ký tự nào đó” là khác nhau.

Trong nhiều ngôn ngữ lập trình, thao tác giải mã chuỗi UTF-8 hoặc UTF-16 hợp lệ về mặt chuẩn sẽ tạo ra dãy giá trị vô hướng; một số kiểu chuỗi hoặc API vẫn có thể chứa **surrogate đứng riêng** vì lý do tương thích. Khi gặp trường hợp đó, cần xác định rõ chính sách xử lý lỗi thay vì giả định mọi dữ liệu trong bộ nhớ đều hợp lệ.

## 3. Ba đại lượng dễ nhầm: điểm mã, đơn vị mã và byte

**Đơn vị mã** là đơn vị số học của một cách mã hóa, không nhất thiết ứng với một ký tự.

- UTF-8 sử dụng các đơn vị mã **8 bit**: một điểm mã vô hướng được biểu diễn bằng **1–4 byte**.
- UTF-16 sử dụng các đơn vị mã **16 bit**: một điểm mã vô hướng được biểu diễn bằng **1 hoặc 2 đơn vị 16 bit**, tức 2 hoặc 4 byte khi đưa thành byte thông thường.
- Một ký tự người dùng cảm nhận có thể gồm **nhiều điểm mã**; các dấu thanh kết hợp và chuỗi emoji là ví dụ quen thuộc.

### Bảng ví dụ so sánh

| Ký tự hoặc ký hiệu | Điểm mã | UTF-8 (hex bytes) | UTF-16 (hex code units) | UTF-16LE (hex bytes) |
| --- | --- | --- | --- | --- |
| `A` | U+0041 | `41` | `0041` | `41 00` |
| `é` | U+00E9 | `C3 A9` | `00E9` | `E9 00` |
| `Đ` | U+0110 | `C4 90` | `0110` | `10 01` |
| `€` | U+20AC | `E2 82 AC` | `20AC` | `AC 20` |
| `😀` | U+1F600 | `F0 9F 98 80` | `D83D DE00` | `3D D8 00 DE` |

Các dãy byte trong bảng giả định **không có BOM** ở đầu dữ liệu. Chú ý cột UTF-16 liệt kê **giá trị đơn vị mã 16 bit**, còn cột UTF-16LE liệt kê **các byte thực tế theo thứ tự little-endian**.

Ví dụ, cùng chữ `A` có thể là **một byte** ở UTF-8 và **hai byte** ở UTF-16LE. Điều này **không** làm thay đổi điểm mã U+0041 của nó.

## 4. UTF-8: mã hóa có độ dài biến thiên từ 1 đến 4 byte

**UTF-8** là một dạng mã hóa Unicode dùng byte làm đơn vị mã. Dạng này rất phổ biến trong tệp nguồn, trang web, API và giao thức trao đổi văn bản vì tương thích với ASCII ở 128 giá trị đầu.

| Khoảng giá trị vô hướng | Số byte UTF-8 | Khuôn bit của các byte |
| --- | ---: | --- |
| U+0000–U+007F | 1 | `0xxxxxxx` |
| U+0080–U+07FF | 2 | `110xxxxx 10xxxxxx` |
| U+0800–U+FFFF, trừ surrogate | 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| U+10000–U+10FFFF | 4 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

Các bit `x` chứa những bit của điểm mã. Byte đầu tiên xác định độ dài chuỗi; các byte tiếp theo (nếu có) bắt đầu bằng `10`. Nhờ cấu trúc này, bộ giải mã có thể phân biệt một byte khởi đầu hợp lệ với byte tiếp diễn.

### 4.1. Mã hóa chữ A

Điểm mã U+0041 = 65 = `1000001` trong hệ nhị phân, nằm trong khoảng 7 bit.

~~~text
Unicode scalar: U+0041
Khuôn UTF-8 : 0xxxxxxx
Byte nhị phân: 01000001
Byte hex     : 41
~~~

Vì các điểm mã U+0000–U+007F trùng giá trị byte ASCII tương ứng, văn bản ASCII thuần là văn bản UTF-8 hợp lệ với **đúng cùng dãy byte**.

### 4.2. Mã hóa chữ é

U+00E9 = 233, lớn hơn 127 nên cần **hai byte**. Khuôn UTF-8: `110xxxxx 10xxxxxx`. Viết số 233 thành 11 bit:

~~~text
Điểm mã     : U+00E9
Giá trị nhị phân 11 bit: 00011101001
Tách bit theo khuôn    : 00011 | 101001
Gắn tiền tố byte      : 11000011 | 10101001
UTF-8 hex             : C3 A9
~~~

Một người đọc byte `C3 A9` với đúng chuẩn UTF-8 sẽ thấy chữ `é`. Nếu dùng cách giải mã khác, có thể thấy hai ký tự không mong muốn.

### 4.3. Ký hiệu euro và emoji

Các ví dụ có độ dài lớn hơn:

~~~text
€   U+20AC   → UTF-8: E2 82 AC
😀  U+1F600  → UTF-8: F0 9F 98 80
~~~

Emoji 😀 cần **bốn byte**, không phải vì hình emoji lớn hơn về kích thước hiển thị, mà vì **giá trị điểm mã của nó** nằm trong dải U+10000–U+10FFFF.

### 4.4. Điều kiện hợp lệ của UTF-8

Không phải mọi dãy byte đều là UTF-8 hợp lệ. Bộ giải mã cần kiểm tra:

1. Byte đầu và số byte tiếp diễn có đúng khuôn không.
2. Các byte tiếp diễn có bắt đầu bằng `10` không.
3. Dãy mã hóa có dùng **dạng ngắn nhất hợp lệ** (*shortest form*) không; không chấp nhận *overlong encoding*.
4. Kết quả có thuộc phạm vi giá trị vô hướng Unicode không; không được mã hóa surrogate đứng riêng hoặc giá trị lớn hơn U+10FFFF.

Ví dụ, **`C0 AF` không phải cách mã hóa UTF-8 hợp lệ của dấu `/`**. Dấu `/` (U+002F) phải được mã hóa ở dạng một byte `2F`; cách biểu diễn quá dài là không hợp lệ. Bộ giải mã nghiêm ngặt phải từ chối chuỗi sai như vậy.

Điều này liên quan cả tính đúng và an toàn: nếu hai bộ phận của hệ thống hiểu một dãy byte theo hai cách, việc kiểm tra đường dẫn, khóa dữ liệu hoặc tên tài khoản có thể trở nên không nhất quán.

## 5. UTF-16: một hoặc hai đơn vị mã 16 bit

**UTF-16** mã hóa một giá trị vô hướng Unicode bằng **một đơn vị 16 bit** hoặc một **cặp hai đơn vị 16 bit**, gọi là **cặp surrogate** (*surrogate pair*).

- U+0000–U+FFFF **trừ dải surrogate**: một đơn vị mã 16 bit mang đúng giá trị điểm mã.
- U+10000–U+10FFFF: hai đơn vị mã, gồm một **high surrogate** trong U+D800–U+DBFF và một **low surrogate** trong U+DC00–U+DFFF.
- Một high surrogate hoặc low surrogate đứng riêng **không phải chuỗi UTF-16 hợp lệ**.

### 5.1. Cách tính cặp surrogate

Giả sử điểm mã P nằm trong U+10000–U+10FFFF:

1. Trừ `0x10000` khỏi P, được số U trong khoảng `0x00000`–`0xFFFFF` (20 bit).
2. Lấy 10 bit cao: `H = 0xD800 + (U >> 10)`.
3. Lấy 10 bit thấp: `L = 0xDC00 + (U & 0x3FF)`.
4. UTF-16 là **hai đơn vị mã** H rồi L.

Với 😀, P = `0x1F600`:

~~~text
P - 0x10000 = 0x0F600
10 bit cao  = 0x03D
10 bit thấp = 0x200

H = 0xD800 + 0x03D = 0xD83D
L = 0xDC00 + 0x200 = 0xDE00

UTF-16 code units: D83D DE00
~~~

Muốn chuyển ngược từ cặp hợp lệ H, L thành điểm mã:

~~~text
P = 0x10000 + ((H - 0xD800) << 10) + (L - 0xDC00)
~~~

Ví dụ trên giải thích vì sao “độ dài chuỗi” trong một môi trường dùng **đơn vị mã UTF-16** có thể là 2 cho riêng emoji 😀, mặc dù nó chỉ là một điểm mã và thường hiển thị như một biểu tượng.

### 5.2. UTF-16LE, UTF-16BE và thứ tự byte

Một **đơn vị mã 16 bit** gồm hai byte. Khi ghi xuống tệp hoặc truyền qua mạng, hệ thống cần thống nhất byte cao và byte thấp xuất hiện theo thứ tự nào:

| Biến thể | Quy ước | U+0041 | U+1F600 (hai đơn vị D83D DE00) |
| --- | --- | --- | --- |
| UTF-16BE (*big-endian*) | Byte cao trước | `00 41` | `D8 3D DE 00` |
| UTF-16LE (*little-endian*) | Byte thấp trước | `41 00` | `3D D8 00 DE` |

**Điểm mã Unicode không đổi** khi đổi từ UTF-16LE sang UTF-16BE. Khác biệt chỉ nằm ở thứ tự byte dùng để biểu diễn **mỗi đơn vị 16 bit**. Đọc byte UTF-16LE dưới giả định UTF-16BE có thể biến chữ A thành một điểm mã khác hoặc làm chuỗi không giải mã được.

### 5.3. BOM (Byte Order Mark)

**BOM** là dấu nhận biết dùng ở đầu một số luồng văn bản. Nó liên quan đến điểm mã U+FEFF:

- UTF-16BE có BOM: `FE FF`.
- UTF-16LE có BOM: `FF FE`.
- UTF-8 có thể có BOM: `EF BB BF`; UTF-8 không cần BOM để xác định thứ tự byte.

BOM **không bắt buộc cho mọi luồng UTF-16** khi cách mã hóa đã được thỏa thuận rõ ràng, ví dụ một giao diện quy định sẵn UTF-16LE. Khi một định dạng hoặc giao thức dựa vào BOM để xác định byte order, việc thiếu BOM và thiếu thông tin mã hóa có thể gây hiểu sai.

Ở UTF-8, BOM đầu tệp thường là không cần thiết và đôi khi làm khó những công cụ không mong đợi nó. Khi làm việc với tệp UTF-8, cần biết công cụ có tự bỏ BOM hay coi đó là ký tự U+FEFF ở đầu nội dung.

## 6. Độ dài chuỗi: “một ký tự” có thể được đếm theo nhiều cách

Để thiết kế quy tắc cắt chuỗi, giới hạn độ dài biểu mẫu hoặc định kích thước bộ nhớ, câu hỏi **“chuỗi dài bao nhiêu?”** là chưa đủ. Cần hỏi **dài theo đơn vị nào**.

| Dữ liệu | Điểm mã | Số điểm mã | Số byte UTF-8 | Số đơn vị UTF-16 | Cụm ký tự người dùng thường thấy |
| --- | --- | ---: | ---: | ---: | ---: |
| `A` | U+0041 | 1 | 1 | 1 | 1 |
| `é` (dựng sẵn) | U+00E9 | 1 | 2 | 1 | 1 |
| `e` + dấu sắc kết hợp | U+0065 U+0301 | 2 | 3 | 2 | 1 |
| `😀` | U+1F600 | 1 | 4 | 2 | 1 |
| `🇻🇳` (cờ Việt Nam) | U+1F1FB U+1F1F3 | 2 | 8 | 4 | Thường 1 |

Một **cụm ký tự mở rộng** (*extended grapheme cluster*) gần với điều người dùng hiểu là “một ký tự” khi chỉnh sửa văn bản, nhưng cách hiển thị cụ thể còn phụ thuộc phông chữ và phần mềm. Chẳng hạn một lá cờ được xây dựng từ **hai ký tự chỉ vùng** (*regional indicator symbols*), và không phải môi trường nào cũng hiển thị chúng thành hình lá cờ.

Một chuỗi emoji còn có thể chứa **variation selector**, **dấu điều chỉnh màu da** hoặc **zero-width joiner (ZWJ)** để kết hợp nhiều điểm mã thành một biểu tượng phức tạp. Vì thế phép đếm điểm mã cũng **không phải** phép đếm cụm ký tự hiển thị.

### Hệ quả cho thuật toán xử lý chuỗi

- **Cắt theo byte** có thể cắt giữa một chuỗi mã UTF-8, tạo dữ liệu không hợp lệ.
- **Cắt theo đơn vị UTF-16** có thể chia đôi một cặp surrogate.
- **Cắt theo điểm mã** vẫn có thể tách chữ cái khỏi dấu kết hợp hoặc cắt giữa các điểm mã tạo nên emoji.
- Đối với giao diện nhập liệu, dịch chuyển con trỏ và giới hạn số “ký tự nhìn thấy”, nên cân nhắc thao tác theo **grapheme cluster**, không chỉ theo byte hay điểm mã.

Không tồn tại một phép đếm duy nhất đúng cho mọi mục đích. Hạn mức gói tin cần byte; thuật toán mã hóa cần đơn vị mã; xử lý Unicode cần điểm mã; giao diện người dùng thường cần cụm ký tự.

## 7. Tiếng Việt và Unicode normalization: giống hình chưa chắc giống dữ liệu

Tiếng Việt có dấu thanh và nhiều ký tự mang dấu phụ. Unicode cho phép một số văn bản có **nhiều dãy điểm mã khác nhau nhưng tương đương về mặt chuẩn tắc** (*canonically equivalent*).

Ví dụ, chữ **é** có thể được biểu diễn theo hai cách:

~~~text
Dựng sẵn (precomposed):
é      → U+00E9          → UTF-8: C3 A9

Kết hợp (decomposed):
e + ◌́  → U+0065 U+0301   → UTF-8: 65 CC 81
~~~

Hai cách có thể hiển thị giống hệt nhau, nhưng dãy điểm mã và dãy byte **khác nhau**. Một phép so sánh chuỗi theo đúng từng điểm mã hoặc từng byte có thể kết luận hai giá trị không bằng nhau, dù người dùng nhìn chúng như cùng một chữ.

### 7.1. Bốn dạng chuẩn hóa phổ biến

| Dạng | Mục tiêu | Ghi chú |
| --- | --- | --- |
| **NFC** | Phân rã chuẩn tắc rồi ghép lại khi có thể | Thường hữu ích để đưa văn bản về một cách biểu diễn ổn định |
| **NFD** | Phân rã theo tương đương chuẩn tắc | Có thể tạo chuỗi chữ cơ sở và dấu kết hợp |
| **NFKC** | Chuẩn hóa tương thích rồi ghép lại | Có thể làm thay đổi phân biệt hình thức/ý nghĩa của một số ký tự |
| **NFKD** | Phân rã theo tương đương tương thích | Có thể làm mất những khác biệt cần giữ trong dữ liệu gốc |

**NFC/NFD** giữ quan hệ tương đương chuẩn tắc; **NFKC/NFKD** còn xử lý các dạng tương đương tương thích, nên không thể coi chúng là biến đổi “không làm thay đổi ý nghĩa” trong mọi ứng dụng.

Khi so sánh tên, tìm kiếm hoặc tạo khóa, hệ thống phải quy định rõ có chuẩn hóa hay không và chuẩn hóa ở thời điểm nào. Không được mặc định rằng **xóa dấu tiếng Việt** hoặc **chuyển toàn bộ về chữ thường** là tương đương Unicode: các phép biến đổi đó có thể làm mất phân biệt quan trọng trong dữ liệu người dùng.

### 7.2. Ví dụ Python: so sánh trước và sau chuẩn hóa

~~~python
import unicodedata

precomposed = "\u00E9"   # é: một điểm mã
decomposed = "e\u0301"    # e + dấu sắc kết hợp: hai điểm mã

assert precomposed != decomposed
assert len(precomposed) == 1
assert len(decomposed) == 2

assert unicodedata.normalize("NFC", decomposed) == precomposed
assert unicodedata.normalize("NFD", precomposed) == decomposed

assert precomposed.encode("utf-8").hex(" ") == "c3 a9"
assert decomposed.encode("utf-8").hex(" ") == "65 cc 81"
~~~

Các chuỗi `"\u00E9"` và `"e\u0301"` dùng **escape Unicode trong mã nguồn Python** để chủ động chỉ rõ dãy điểm mã. Chúng không phải cú pháp để chỉ thị tệp bên ngoài dùng UTF-8 hay UTF-16.

**Lưu ý:** Chuẩn hóa không tự giải quyết mọi vấn đề so sánh văn bản. So sánh không phân biệt chữ hoa, tra cứu theo ngôn ngữ, sắp xếp từ vựng và phát hiện ký tự nhìn giống nhau (*confusables*) là các bài toán khác, cần quy tắc riêng.

## 8. Thao tác mã hóa và giải mã trong chương trình

**Mã hóa (encoding)** biến một chuỗi điểm mã thành dãy byte theo chuẩn được chọn. **Giải mã (decoding)** dùng chuẩn tương ứng để biến byte trở lại thành chuỗi.

~~~mermaid
flowchart LR
    A["Chuỗi Unicode<br/>Aé😀"] -->|"encode UTF-8"| B["Byte<br/>41 C3 A9 F0 9F 98 80"]
    B -->|"decode UTF-8"| C["Chuỗi Unicode<br/>Aé😀"]
    A -->|"encode UTF-16LE"| D["Byte<br/>41 00 E9 00 3D D8 00 DE"]
    D -->|"decode UTF-16LE"| E["Chuỗi Unicode<br/>Aé😀"]
~~~

Trong Python 3, `str` biểu diễn chuỗi văn bản, còn `bytes` là dữ liệu byte. Đây là sự phân biệt có ích khi đọc tệp nhị phân, gửi yêu cầu HTTP hoặc thao tác với giao thức mạng.

~~~python
text = "Aé😀"

utf8_data = text.encode("utf-8")
utf16le_data = text.encode("utf-16-le")
utf16be_data = text.encode("utf-16-be")

print(utf8_data.hex(" "))     # 41 c3 a9 f0 9f 98 80
print(utf16le_data.hex(" "))  # 41 00 e9 00 3d d8 00 de
print(utf16be_data.hex(" "))  # 00 41 00 e9 d8 3d de 00

assert utf8_data.decode("utf-8") == text
assert utf16le_data.decode("utf-16-le") == text
assert utf16be_data.decode("utf-16-be") == text

assert len(text) == 3          # 3 điểm mã trong ví dụ này
assert len(utf8_data) == 7     # 7 byte
assert len(utf16le_data) == 8  # 8 byte = 4 đơn vị 16 bit
~~~

Trong đoạn mã trên, `utf-16-le` và `utf-16-be` chỉ rõ thứ tự byte nên không thêm BOM tự động. Một thao tác dùng tên `utf-16` trong môi trường Python có thể thêm hoặc dựa vào BOM; vì vậy khi cần định dạng byte chính xác, nên nói rõ biến thể và hợp đồng dữ liệu.

### 8.1. Chuỗi không hợp lệ và chính sách xử lý lỗi

Nếu dãy byte không hợp lệ theo mã hóa đã chọn, có thể có ba hướng xử lý thường gặp:

| Chính sách | Ý nghĩa | Rủi ro hoặc lợi ích |
| --- | --- | --- |
| **Strict** | Báo lỗi khi gặp dữ liệu không hợp lệ | Bảo vệ tính toàn vẹn, dễ phát hiện nguồn lỗi |
| **Replace** | Thay phần sai bằng ký tự thay thế, thường U+FFFD | Có thể tiếp tục hiển thị nhưng mất thông tin gốc |
| **Ignore** | Bỏ phần sai | Có thể lặng lẽ mất dữ liệu, không nên dùng cho định danh hoặc xử lý quan trọng |

Ví dụ:

~~~python
invalid_utf8 = b"\xff"

try:
    invalid_utf8.decode("utf-8")  # strict là mặc định
except UnicodeDecodeError:
    print("Dữ liệu không phải UTF-8 hợp lệ")

print(invalid_utf8.decode("utf-8", errors="replace"))  # �
~~~

**Ký tự thay thế U+FFFD** giúp biểu thị nội dung bị lỗi; không bảo đảm có thể khôi phục byte hoặc ký tự ban đầu từ văn bản đã thay thế. Nếu dữ liệu là định danh, cấu hình, mã nguồn hoặc dữ liệu tài chính, việc báo lỗi rõ ràng thường an toàn hơn lặng lẽ sửa đổi.

### 8.2. Lỗi giải mã sai (*mojibake*)

Giả sử một chương trình mã hóa chữ `é` ở UTF-8 thành hai byte `C3 A9`, nhưng chương trình nhận lại dùng một bảng mã 8 bit khác, chẳng hạn Windows-1252. Hai byte ấy có thể bị hiểu thành `Ã©`.

Vấn đề không nằm ở phông chữ; nguyên nhân là **bộ mã hóa ở phía gửi và bộ giải mã ở phía nhận không thống nhất**. Thay phông chữ thường không khắc phục được lỗi dữ liệu đã bị giải mã sai.

Khi gặp văn bản lỗi, hãy kiểm tra:

1. Byte gốc có còn được lưu đúng không?
2. Dữ liệu được mã hóa theo chuẩn nào?
3. Phần mềm nhận đã dùng chuẩn nào để giải mã?
4. Có bước trung gian nào giải mã rồi mã hóa lại theo chuẩn khác không?
5. Tệp có BOM hoặc metadata khai báo charset không?

## 9. Cách ngôn ngữ lập trình đếm và duyệt chuỗi

Cùng một dãy điểm mã có thể được một ngôn ngữ biểu diễn trong bộ nhớ theo cách riêng. Điều này ảnh hưởng trực tiếp đến API `length`, phép lấy phần tử theo chỉ số và cách duyệt chuỗi.

### 9.1. Python: độ dài chuỗi thường tính theo điểm mã

Với chuỗi Unicode bình thường, `len(str)` của Python 3 đếm các phần tử chuỗi tương ứng **điểm mã**, không phải byte hay grapheme cluster.

~~~python
text = "😀"
assert len(text) == 1
assert len(text.encode("utf-8")) == 4
assert len(text.encode("utf-16-le")) // 2 == 2

print(hex(ord(text)))  # 0x1f600
print(chr(0x1F600))    # 😀
~~~

`ord` cho giá trị số của một phần tử chuỗi độ dài 1; `chr` tạo phần tử từ giá trị số được hỗ trợ. Điều này không biến `len` thành phép đếm ký tự người dùng nhìn thấy: `len("e\u0301")` vẫn là 2.

### 9.2. JavaScript: độ dài chuỗi theo đơn vị mã UTF-16

Trong JavaScript, `String.length` và thao tác chỉ số truyền thống làm việc theo **đơn vị mã UTF-16**:

~~~javascript
const text = "😀";
console.log(text.length);          // 2 đơn vị mã UTF-16
console.log(text.codePointAt(0));  // 128512 = U+1F600
console.log([...text].length);     // 1 điểm mã khi duyệt theo code point

const combined = "e\u0301";
console.log(combined.length);      // 2 đơn vị mã UTF-16
console.log([...combined].length); // 2 điểm mã, dù thường hiển thị thành 1 chữ
~~~

Phép `[...text]` dựa trên iterator của chuỗi JavaScript và xử lý cặp surrogate hợp lệ thành một phần tử theo điểm mã. Nó **không** phân đoạn theo grapheme cluster. Muốn xử lý cụm ký tự người dùng cảm nhận, có thể dùng API phân đoạn Unicode phù hợp, ví dụ `Intl.Segmenter` với `granularity: "grapheme"` trong môi trường hỗ trợ.

Đây là bài học quan trọng khi chuyển thuật toán giữa các ngôn ngữ: **cùng hàm tên “length” có thể đếm theo đơn vị khác nhau**.

## 10. Hệ điều hành, tệp, mạng và cơ sở dữ liệu liên quan thế nào?

Unicode không chỉ là kiến thức về ký tự; nó quyết định cách ứng dụng xử lý dữ liệu ở những ranh giới giữa các thành phần.

### 10.1. Đọc và ghi tệp

Một tệp văn bản chứa **byte**. Khi mở tệp ở chế độ văn bản, ứng dụng cần biết cách giải mã. Nếu dựa vào mã hóa mặc định của hệ điều hành hay môi trường chạy, hai máy có thể cho kết quả khác nhau.

~~~python
# Ví dụ ghi và đọc tệp văn bản; đường dẫn chỉ là tên minh họa.
sample = "Tiếng Việt: Đà Nẵng 😀"

with open("example.txt", "w", encoding="utf-8") as file:
    file.write(sample)

with open("example.txt", "r", encoding="utf-8") as file:
    restored = file.read()

assert restored == sample
~~~

Mã nguồn trên được đưa ra để minh họa cách chỉ rõ encoding; nó không yêu cầu tạo tệp trong lúc đọc bài. Tệp chỉ là lớp lưu byte; tên tệp, hệ thống tệp và API có thể có những quy tắc Unicode khác nhau về chuẩn hóa hoặc so sánh tên.

### 10.2. Trao đổi dữ liệu qua mạng

Với dữ liệu văn bản trên mạng, hai phía cần thỏa thuận mã hóa. Một HTTP response dạng văn bản có thể khai báo:

~~~http
Content-Type: text/plain; charset=utf-8
~~~

Với tài liệu HTML, có thể khai báo mã hóa bằng phần tử `meta`:

~~~html
<meta charset="utf-8">
~~~

Tùy định dạng, giao thức có thể tự quy định một dạng Unicode nhất định hoặc mang thông tin mã hóa theo cách khác. Ví dụ, một tài liệu JSON trao đổi qua giao thức mạng hiện đại thường dùng UTF-8 theo đặc tả liên quan; ký hiệu escape như `"\u00E9"` thuộc **cú pháp biểu diễn chuỗi JSON**, không tự nó xác định mã hóa byte của thông điệp.

Khi gửi dữ liệu từ trình duyệt đến dịch vụ rồi lưu vào cơ sở dữ liệu, việc mã hóa và giải mã đúng ở từng bước là điều kiện để giữ nguyên chữ và dấu.

### 10.3. Cơ sở dữ liệu, khóa, tìm kiếm và sắp xếp

Cơ sở dữ liệu có thể lưu văn bản theo cơ chế hỗ trợ Unicode, nhưng cần phân biệt:

- **Encoding / character set:** cách biểu diễn dữ liệu văn bản.
- **Collation:** quy tắc so sánh và sắp xếp chuỗi, thường liên quan ngôn ngữ, chữ hoa/chữ thường hoặc dấu.
- **Normalization:** đưa những dãy Unicode tương đương về cách biểu diễn ổn định.
- **Uniqueness / identity:** hệ thống coi hai chuỗi là cùng một định danh theo quy tắc nào.

Ví dụ, hai tên đăng ký có thể **hiển thị giống nhau** nhưng dùng NFC và NFD khác nhau. Nếu một lớp ứng dụng kiểm tra trùng bằng so sánh byte, còn cơ sở dữ liệu dùng một quy tắc so sánh khác, có thể xuất hiện tình huống ứng dụng cho phép nhưng cơ sở dữ liệu từ chối, hoặc ngược lại.

Đối với khóa duy nhất, tài khoản và tên tập tin, hãy thiết kế **một quy tắc chuẩn hóa/so sánh thống nhất**, kiểm thử đầu vào tiếng Việt có dấu và xác định rõ phần nào cần giữ nguyên dữ liệu gốc. Đừng tự ý xóa dấu hoặc chuyển tất cả chữ thành một dạng làm mất ý nghĩa.

### 10.4. Sử dụng bộ nhớ và hiệu năng

Với một lượng lớn văn bản ASCII, UTF-8 thường tiết kiệm byte hơn UTF-16 vì mỗi ký tự ASCII tốn 1 byte thay vì 2 byte nếu lưu UTF-16LE/BE. Với nhiều ký tự trong dải U+0800–U+FFFF, UTF-8 thường cần 3 byte còn UTF-16 cần 2 byte. Với điểm mã trên U+FFFF, UTF-8 và UTF-16 đều cần 4 byte.

Đó là **chi phí biểu diễn thô**, chưa tính cấu trúc chuỗi trong bộ nhớ, siêu dữ liệu, bộ nhớ đệm, nén, chỉ mục hay chi phí thuật toán. Không nên kết luận một ứng dụng luôn nhanh hơn chỉ vì UTF-8 hay UTF-16 “ít byte hơn” trên một mẫu văn bản.

## 11. Bảng tổng hợp UTF-8 và UTF-16

| Tiêu chí | UTF-8 | UTF-16 |
| --- | --- | --- |
| Đơn vị mã | 8 bit | 16 bit |
| Một giá trị vô hướng Unicode | 1–4 byte | 1–2 đơn vị 16 bit |
| Tương thích byte với ASCII | Có đối với U+0000–U+007F | Không: mỗi đơn vị 16 bit chiếm 2 byte |
| Thứ tự byte cho đơn vị mã | Không có vấn đề endian cho từng đơn vị 8 bit | Cần xác định BE hoặc LE khi lưu thành byte |
| Surrogate | Không được mã hóa riêng | Dùng cặp surrogate cho U+10000–U+10FFFF |
| BOM | Có thể xuất hiện nhưng không cần để nhận biết byte order | Có thể giúp nhận biết byte order khi chưa được quy định |
| Lưu text tiếng Việt | Hoàn toàn hỗ trợ | Hoàn toàn hỗ trợ |
| Đếm phần tử của chuỗi | Cần phân biệt byte với điểm mã/grapheme | Cần phân biệt code unit với điểm mã/grapheme |

**Không có dạng nào “Unicode hơn” dạng nào**: UTF-8 và UTF-16 đều có thể biểu diễn tất cả giá trị vô hướng Unicode hợp lệ. Lựa chọn nên dựa trên giao thức, môi trường chạy, yêu cầu tương thích và đặc điểm dữ liệu.

## 12. Các lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Cách chẩn đoán/khắc phục |
| --- | --- | --- |
| Chữ tiếng Việt thành “Ã…” hoặc ký tự lạ | Giải mã byte theo bảng mã sai | Kiểm tra byte gốc và charset ở từng bước |
| Một emoji được báo độ dài 2 | API đếm đơn vị UTF-16 | Xác định đơn vị đếm; dùng API duyệt điểm mã/grapheme phù hợp |
| Cắt chuỗi xong xuất hiện ký tự � | Cắt giữa chuỗi byte UTF-8 rồi giải mã với thay thế lỗi | Cắt theo ranh giới hợp lệ hoặc thao tác trên văn bản đã giải mã |
| So sánh hai chữ có dấu giống nhau trả “khác” | NFC/NFD khác nhau | Kiểm tra dãy điểm mã và chuẩn hóa theo chính sách |
| Mở tệp thấy ký tự lạ đầu tiên | BOM chưa được xử lý đúng | Kiểm tra các byte đầu và quy tắc đọc BOM |
| Lỗi giải mã UTF-16 | Nhầm endian hoặc surrogate không ghép đôi | Kiểm tra định dạng byte và tính hợp lệ của từng cặp |
| Tên đăng nhập trùng trong giao diện nhưng khác ở hệ thống | Chính sách chuẩn hóa/collation không thống nhất | Quy định quy tắc chuẩn hóa và so sánh định danh nhất quán |
| Dữ liệu không hợp lệ bị mất âm thầm | Giải mã bằng chế độ ignore | Dùng strict khi cần giữ toàn vẹn và ghi nhận lỗi rõ ràng |

Một quy trình gỡ lỗi ngắn:

1. **Giữ lại byte gốc** nếu có thể; tránh nhiều lần giải mã và mã hóa sai làm mất chứng cứ.
2. **Xác định chuẩn được khai báo** hoặc hợp đồng giữa hai hệ thống.
3. **In byte dạng hex** và **in điểm mã** sau giải mã để thấy chỗ khác nhau.
4. **Kiểm tra độ dài theo đơn vị** cần dùng; đừng lấy byte length so với grapheme count.
5. **Thử với ca biên**: `A`, `Đ`, `é` dạng dựng sẵn/kết hợp, `😀`, chuỗi có dấu và chuỗi rỗng.
6. **Kiểm thử từ đầu đến cuối** qua tệp, API và cơ sở dữ liệu; chỉ thành công ở một hàm mã hóa chưa chứng minh toàn hệ thống đúng.

## 13. Bài tập vận dụng

### Bài 1 — Nhận diện lớp dữ liệu

Với chữ `A`, hãy phân biệt: (a) ký tự chữ A, (b) điểm mã U+0041, (c) byte UTF-8 `41`, (d) byte UTF-16LE `41 00`. Tại sao bốn cách diễn đạt này không đồng nghĩa?

### Bài 2 — Tự tính UTF-8

Từ điểm mã U+00E9, dùng khuôn `110xxxxx 10xxxxxx` để chứng minh dãy byte UTF-8 là `C3 A9`. Sau đó giải thích vì sao byte ASCII `65` ghép với `CC 81` cũng có thể biểu diễn một chữ é nhìn thấy được.

### Bài 3 — Tự tính cặp surrogate

Dùng công thức ở phần 5 để tính UTF-16 của U+1F600. Sau đó viết dãy byte UTF-16LE và UTF-16BE. Nêu điều gì xảy ra nếu truyền dãy byte LE mà bên nhận đọc dưới giả định BE.

### Bài 4 — Đếm độ dài đúng mục đích

Với chuỗi `Aé😀`, hãy xác định:

- Số điểm mã.
- Số byte UTF-8.
- Số đơn vị mã UTF-16.
- Số byte UTF-16LE, nếu không có BOM.

*Đáp án đối chiếu:* lần lượt là **3 điểm mã, 7 byte UTF-8, 4 đơn vị UTF-16 và 8 byte UTF-16LE**.

### Bài 5 — Phân tích lỗi thực tế

Một người dùng nhập chữ `é` và một người khác nhập `e` + dấu sắc kết hợp. Hai chuỗi trông giống nhau nhưng không bằng nhau khi so sánh từng điểm mã. Hãy đề xuất quy trình lưu và so sánh tên sao cho chính sách nhất quán, đồng thời giải thích tại sao không nên tùy tiện loại bỏ mọi dấu tiếng Việt.

### Bài 6 — Chọn cách xử lý lỗi

Một file tải lên chứa byte `FF` tại vị trí nơi hệ thống mong đợi UTF-8. Nếu chọn `strict`, `replace` hoặc `ignore`, kết quả khác nhau thế nào? Chính sách nào phù hợp khi byte là một phần của mã định danh cần giữ nguyên tính toàn vẹn?

### Bài 7 — Thiết kế kiểm thử qua hệ thống

Một dịch vụ nhận tên tiếng Việt qua HTTP, lưu vào cơ sở dữ liệu và trả lại qua API. Hãy đưa ra ít nhất năm trường hợp kiểm thử về mã hóa, dấu kết hợp, emoji, chuỗi rỗng và giới hạn độ dài. Nêu rõ với mỗi kiểm thử bạn đang kiểm **byte**, **điểm mã**, **grapheme** hay **quy tắc nghiệp vụ**.

## 14. Ghi nhớ

- **Unicode** xác định các điểm mã và quy tắc liên quan đến văn bản; **UTF-8** và **UTF-16** là hai cách mã hóa những điểm mã thành đơn vị mã và byte.
- **UTF-8** dùng 1–4 byte cho một giá trị vô hướng; **UTF-16** dùng 1 hoặc 2 đơn vị mã 16 bit. Emoji ngoài BMP thường cần 4 byte UTF-8 hoặc một cặp surrogate UTF-16.
- **Điểm mã ≠ byte ≠ đơn vị mã ≠ cụm ký tự người dùng cảm nhận.** Phải chọn đúng đơn vị cho nhiệm vụ đếm, cắt, hiển thị hay giới hạn độ dài.
- Ký tự có dấu trong tiếng Việt có thể mang **dãy điểm mã khác nhau nhưng tương đương chuẩn tắc**. NFC/NFD giúp chuẩn hóa; so sánh theo ngôn ngữ và quy tắc định danh cần được thiết kế riêng.
- Khi lưu/trao đổi dữ liệu, bên gửi và nhận phải thống nhất mã hóa, quy tắc byte order nếu dùng UTF-16, chính sách xử lý dữ liệu lỗi và cách kiểm chứng tính toàn vẹn.
- Hiểu byte, điểm mã và Unicode giúp ngăn lỗi thực tế trên hệ điều hành, tệp, mạng, cơ sở dữ liệu và chương trình xử lý chuỗi.

**Câu hỏi tự kiểm tra:** Nếu một hệ thống giới hạn “tối đa 20 ký tự” cho tên người dùng, bạn cần hỏi thêm những gì về **đơn vị đếm**, **chuẩn hóa**, **ngôn ngữ**, **cách hiển thị** và **điều kiện lưu dữ liệu** trước khi viết hàm kiểm tra độ dài?
