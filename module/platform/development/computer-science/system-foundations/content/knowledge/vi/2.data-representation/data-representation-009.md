# Ký tự và văn bản: ASCII, Unicode, điểm mã và UTF-8, UTF-16

## 1. Vì sao máy tính cần quy ước biểu diễn văn bản?

CPU và bộ nhớ làm việc với bit và byte. Trong khi đó, con người đọc chữ cái, chữ số, dấu câu, ký hiệu toán học, chữ viết của nhiều ngôn ngữ và emoji. Muốn lưu hoặc truyền văn bản, hệ thống cần một quy ước ánh xạ giữa ký tự và dãy bit.

Quy ước đó có hai lớp cần phân biệt:

- **Character repertoire** xác định những ký tự hoặc giá trị ký tự mà một hệ thống có thể biểu diễn.
- **Character encoding** quy định cách biểu diễn các giá trị đó thành byte để lưu trữ hoặc truyền qua mạng.

ASCII là một bộ ký tự và cách mã hóa đơn giản cho tiếng Anh cơ bản. Unicode mở rộng phạm vi để biểu diễn văn bản của nhiều hệ chữ viết. UTF-8 và UTF-16 là các cách mã hóa những giá trị Unicode thành chuỗi code unit và byte.

Chủ đề thuộc chương Biểu diễn dữ liệu của Computer Science System Foundations. Nó kết nối biểu diễn nhị phân, bộ nhớ, file, giao thức mạng, compiler và runtime để giải thích vì sao cùng một văn bản có thể có nhiều dạng byte, vì sao độ dài chuỗi không đồng nghĩa số ký tự người dùng nhìn thấy, và cách tránh lỗi khi chuyển đổi dữ liệu.

## 2. Ký tự, glyph và byte không phải một khái niệm

Trong giao tiếp thông thường, ta thường gọi mọi đơn vị chữ hiển thị là “ký tự”. Trong xử lý dữ liệu, cần phân biệt:

- **Byte**: đơn vị dữ liệu 8 bit trong các hệ thống thông dụng, dùng để lưu hoặc truyền dữ liệu.
- **Code unit**: đơn vị có độ rộng cố định của một encoding. UTF-8 dùng code unit 8 bit; UTF-16 dùng code unit 16 bit.
- **Code point (điểm mã)**: giá trị số xác định một vị trí trong không gian mã Unicode, viết như `U+0041`.
- **Grapheme cluster**: một hoặc nhiều code point kết hợp thành đơn vị mà người dùng thường cảm nhận như một ký tự.
- **Glyph**: hình dạng đồ họa mà font và bộ máy dựng chữ hiển thị trên màn hình hoặc bản in.

Ví dụ, chữ `é` có thể được biểu diễn bằng một code point U+00E9 hoặc bằng hai code point U+0065 và U+0301 (chữ `e` cộng dấu sắc kết hợp). Hai cách có thể hiển thị giống nhau nhưng số code point và byte khác nhau.

Một emoji gia đình có thể gồm nhiều code point nối với nhau bằng ký tự điều khiển zero-width joiner (ZWJ), nhưng người dùng nhìn thấy một hình tượng duy nhất. Do đó, không thể dùng số byte hoặc số code point làm số ký tự hiển thị trong mọi tình huống.

### 2.1. Encoding không phải font

Encoding quyết định dãy byte tương ứng với văn bản. Font và shaping engine quyết định cách vẽ các ký tự, dấu kết hợp, chữ ghép và chữ viết theo ngữ cảnh.

Một tệp UTF-8 hợp lệ vẫn có thể hiển thị ô vuông nếu máy không có font hỗ trợ glyph tương ứng. Ngược lại, cài font không thể sửa một tệp bị giải mã sai encoding.

## 3. ASCII

**ASCII (American Standard Code for Information Interchange)** là bộ mã ký tự 7 bit, có 128 giá trị từ 0 đến 127.

- `0x00` đến `0x1F`: các ký tự điều khiển như NUL, TAB, LF, CR.
- `0x20` đến `0x7E`: ký tự in được, gồm chữ cái tiếng Anh, chữ số, dấu câu và khoảng trắng.
- `0x7F`: DEL.

Một số ví dụ:

| Ký tự | Giá trị thập phân | Mã hex | Nhị phân 8 bit thường lưu |
|---|---:|---:|---|
| `A` | 65 | `0x41` | `01000001` |
| `a` | 97 | `0x61` | `01100001` |
| `0` | 48 | `0x30` | `00110000` |
| khoảng trắng | 32 | `0x20` | `00100000` |
| LF | 10 | `0x0A` | `00001010` |
| CR | 13 | `0x0D` | `00001101` |

ASCII dùng 7 bit nhưng thường được lưu trong một byte, với bit cao nhất bằng 0. Điều này giúp ASCII tương thích trực tiếp với phần đầu của UTF-8.

### 3.1. ASCII phù hợp với phạm vi nào?

ASCII đủ dùng cho văn bản tiếng Anh cơ bản, một số giao thức cũ, lệnh điều khiển và định dạng dữ liệu đơn giản. Nó không có các chữ cái có dấu tiếng Việt, phần lớn chữ viết ngoài Latin cơ bản, nhiều ký hiệu toán học hoặc emoji.

Ví dụ, `A` có trong ASCII, nhưng `ă`, `ế`, `đ` và `😀` không thuộc ASCII.

### 3.2. “Extended ASCII” không phải một bảng mã duy nhất

Các hệ thống cũ từng dùng byte có bit cao bằng 1 để mở rộng ASCII. Có nhiều code page khác nhau như Windows-1252, ISO-8859-1 và các bảng mã dành cho ngôn ngữ cụ thể.

Một byte như `0xE9` có thể đại diện cho `é` trong một số code page, nhưng có ý nghĩa khác trong code page khác. Vì vậy, nói “extended ASCII” mà không nêu bảng mã cụ thể là mơ hồ.

## 4. Code page và lỗi không tương thích

Trước khi Unicode được sử dụng rộng rãi, hệ thống thường chọn code page theo ngôn ngữ hoặc nền tảng. Cùng một dãy byte có thể được giải mã thành các ký tự khác nhau nếu dùng sai code page.

Ví dụ, một byte ngoài phạm vi ASCII có thể được diễn giải là chữ có dấu trong Windows-1252 nhưng lại có ý nghĩa khác trong ISO-8859-1 hoặc một bảng mã khác.

Khi một ứng dụng ghi dữ liệu bằng encoding A nhưng ứng dụng khác đọc bằng encoding B, kết quả có thể là:

- Ký tự hiển thị sai (mojibake).
- Ký tự bị thay bằng dấu `�` (replacement character).
- Quá trình giải mã thất bại.
- Dữ liệu bị mất khi chuyển đổi sang bảng mã không thể biểu diễn ký tự gốc.

Ví dụ, byte UTF-8 `C3 A9` biểu diễn `é`. Nếu hai byte đó bị giải mã như Windows-1252, kết quả thường thành `Ã©`. Byte gốc vẫn còn nhưng người đọc thấy văn bản sai vì hai phía dùng encoding khác nhau.

Giải pháp là khai báo encoding rõ ràng tại ranh giới file, mạng, database và API, thay vì đoán từ nội dung.

## 5. Unicode là gì?

**Unicode** là tiêu chuẩn gán mã cho các ký tự của nhiều hệ chữ viết, ký hiệu, dấu kết hợp, ký tự điều khiển và nhiều loại ký tự khác. Unicode xác định code point và các quy tắc liên quan; UTF-8 và UTF-16 là những encoding dùng để biểu diễn các code point đó.

Không nên đồng nhất Unicode với UTF-8:

- Unicode xác định không gian mã và ý nghĩa của code point.
- UTF-8 mã hóa code point thành các byte có độ dài biến đổi.
- UTF-16 mã hóa code point thành một hoặc hai code unit 16 bit.
- UTF-32 dùng một code unit 32 bit cho mỗi Unicode scalar value.

Unicode được chia thành các vùng (plane). Basic Multilingual Plane (BMP) bao gồm code point từ U+0000 đến U+FFFF. Các plane bổ sung chứa những code point lớn hơn, bao gồm nhiều ký hiệu lịch sử và emoji.

## 6. Code point và Unicode scalar value

Một **code point** là giá trị trong khoảng U+0000 đến U+10FFFF. Tuy nhiên, không phải mọi giá trị trong khoảng đó đều là Unicode scalar value.

Khoảng U+D800 đến U+DFFF được dành riêng cho surrogate code point của UTF-16. Các giá trị này không đại diện cho ký tự Unicode độc lập và không được mã hóa trực tiếp thành UTF-8 hợp lệ.

**Unicode scalar value** là code point nằm ngoài vùng surrogate. UTF-8 và UTF-16 mã hóa các scalar value theo quy tắc của từng encoding.

Một số ví dụ:

| Ký hiệu | Code point | Ghi chú |
|---|---|---|
| `A` | U+0041 | Chữ Latin A |
| `é` | U+00E9 | Chữ e có dấu sắc dạng dựng sẵn |
| `ă` | U+0103 | Chữ a có dấu breve |
| `đ` | U+0111 | Chữ d gạch ngang |
| dấu sắc kết hợp | U+0301 | Combining acute accent |
| `€` | U+20AC | Euro sign |
| `😀` | U+1F600 | Grinning face |

Code point không đồng nghĩa với glyph hoặc ký tự người dùng nhìn thấy. Một code point có thể không có glyph riêng, có thể là dấu kết hợp, hoặc có thể tham gia một grapheme cluster với các code point khác.

## 7. Grapheme cluster và ký tự người dùng nhìn thấy

Unicode text segmentation định nghĩa cách chia văn bản thành grapheme cluster, word và sentence boundary. Grapheme cluster gần với khái niệm “ký tự mà người dùng cảm nhận”, nhưng cách hiển thị cuối cùng vẫn phụ thuộc font, shaping và ứng dụng.

Ví dụ:

- `e` + U+0301 có hai code point nhưng thường hiển thị thành một grapheme `é`.
- Một emoji có thể được theo sau bởi skin-tone modifier.
- Cờ quốc gia có thể được biểu diễn bằng hai regional indicator code point.
- Emoji gia đình có thể dùng nhiều emoji cùng ZWJ.

~~~text
"A"                  -> 1 code point, 1 grapheme
"é" (U+00E9)         -> 1 code point, 1 grapheme
"e" + U+0301         -> 2 code point, thường 1 grapheme
"😀"                 -> 1 code point, 1 grapheme
"👨‍👩‍👧‍👦"            -> nhiều code point, thường 1 grapheme
~~~

Nếu giao diện giới hạn người dùng nhập tối đa 20 ký tự, đếm byte hoặc code point có thể không phù hợp. Cần xác định giới hạn áp dụng cho byte lưu trữ, code point, grapheme cluster hay đơn vị nghiệp vụ.

## 8. UTF-8

**UTF-8** là encoding có độ dài biến đổi, dùng từ 1 đến 4 byte cho mỗi Unicode scalar value.

UTF-8 được thiết kế để:

- Tương thích ASCII: code point U+0000 đến U+007F có cùng byte như ASCII.
- Không phụ thuộc byte order của CPU.
- Không dùng byte continuation như byte mở đầu của một ký tự.
- Mã hóa Unicode scalar value thành chuỗi byte có thể kiểm tra tính hợp lệ.
- Tiết kiệm byte cho văn bản chủ yếu dùng ký tự ASCII.

### 8.1. Cấu trúc byte UTF-8

Các mẫu bit tổng quát:

| Số byte | Mẫu bit |
|---:|---|
| 1 | `0xxxxxxx` |
| 2 | `110xxxxx 10xxxxxx` |
| 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| 4 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

Byte bắt đầu cho biết số byte của chuỗi mã hóa. Các byte tiếp theo trong chuỗi nhiều byte có dạng `10xxxxxx`, gọi là continuation byte.

### 8.2. Ví dụ UTF-8

| Ký tự | Code point | Byte UTF-8 | Số byte |
|---|---|---|---:|
| `A` | U+0041 | `41` | 1 |
| `é` | U+00E9 | `C3 A9` | 2 |
| `€` | U+20AC | `E2 82 AC` | 3 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |

Ví dụ, `A` có code point U+0041, tức số hex `0x41`. Vì nó nằm trong ASCII, UTF-8 biểu diễn bằng byte `0x41`.

Với U+1F600, UTF-8 cần bốn byte `F0 9F 98 80`. Một byte không đủ chứa toàn bộ giá trị code point này.

### 8.3. UTF-8 không phụ thuộc endianness

UTF-8 là chuỗi byte được xác định theo thứ tự của encoding. Không có khái niệm UTF-8 little-endian hoặc big-endian. Endianness chỉ là vấn đề khi một code unit nhiều byte được lưu thành các byte trong bộ nhớ hoặc tệp, như UTF-16 và UTF-32.

## 9. Kiểm tra chuỗi UTF-8 hợp lệ

Không phải dãy byte bất kỳ nào cũng là UTF-8 hợp lệ. Decoder phải kiểm tra:

- Byte mở đầu có mẫu hợp lệ.
- Số continuation byte đúng với độ dài chuỗi.
- Continuation byte có mẫu `10xxxxxx`.
- Giá trị được mã hóa không phải dạng overlong.
- Code point không nằm trong vùng surrogate U+D800–U+DFFF.
- Code point không vượt U+10FFFF.

Một số ràng buộc byte đầu:

| Byte đầu | Byte thứ hai có ràng buộc | Mục đích |
|---|---|---|
| `C2`–`DF` | `80`–`BF` | Tránh mã hóa overlong của ASCII |
| `E0` | `A0`–`BF` | Tránh dạng 3 byte overlong |
| `ED` | `80`–`9F` | Loại vùng surrogate |
| `F0` | `90`–`BF` | Tránh dạng 4 byte overlong |
| `F4` | `80`–`8F` | Không vượt U+10FFFF |

Các byte đầu `C0`, `C1`, `F5`–`FF` không hợp lệ trong UTF-8 hiện đại.

### 9.1. Overlong encoding

Một code point phải có biểu diễn UTF-8 ngắn nhất theo quy tắc. Ví dụ, ký tự ASCII `/` chỉ được mã hóa bằng byte `2F`; một chuỗi nhiều byte cố biểu diễn cùng giá trị là overlong và không hợp lệ.

Decoder hiện đại phải từ chối dạng overlong. Nếu proxy, ứng dụng và filesystem xử lý chuỗi byte không hợp lệ khác nhau, kẻ tấn công có thể lợi dụng sự khác biệt để vượt qua bộ lọc đường dẫn hoặc kiểm tra bảo mật.

### 9.2. Chính sách khi gặp byte không hợp lệ

Thư viện có thể:

- Báo lỗi và dừng giải mã.
- Thay chuỗi byte lỗi bằng U+FFFD (replacement character).
- Dùng một chính sách phục hồi riêng.

Với dữ liệu giao thức, tên định danh hoặc dữ liệu cần kiểm tra bảo mật, thường nên dùng chế độ strict và từ chối đầu vào không hợp lệ. Thay thế âm thầm có thể làm hai thành phần hiểu cùng dữ liệu theo cách khác nhau.

## 10. UTF-16

**UTF-16** dùng code unit 16 bit. Một Unicode scalar value được biểu diễn:

- Bằng một code unit nếu nằm trong BMP và không thuộc vùng surrogate.
- Bằng một cặp surrogate nếu nằm ngoài BMP.

Vì vậy, UTF-16 không phải encoding có độ dài cố định một code unit cho mọi ký tự.

### 10.1. BMP và supplementary plane

Ví dụ:

| Ký tự | Code point | Code unit UTF-16 |
|---|---|---|
| `A` | U+0041 | `0041` |
| `é` | U+00E9 | `00E9` |
| `€` | U+20AC | `20AC` |
| `😀` | U+1F600 | `D83D DE00` |

`😀` có code point U+1F600 nằm ngoài BMP nên cần hai code unit: high surrogate `D83D` và low surrogate `DE00`.

Hai code unit này khi lưu thành byte có thứ tự khác nhau tùy encoding:

| Encoding | Byte cho U+1F600 |
|---|---|
| UTF-16BE | `D8 3D DE 00` |
| UTF-16LE | `3D D8 00 DE` |

### 10.2. Tính surrogate pair

Với code point \(U\) trong khoảng U+10000 đến U+10FFFF:

1. Tính \(U' = U - 0x10000\).
2. High surrogate:

\[
H = 0xD800 + (U' \gg 10)
\]

3. Low surrogate:

\[
L = 0xDC00 + (U' \mathbin{\&} 0x3FF)
\]

Với U+1F600:

- \(U' = 0xF600\).
- \(H = 0xD83D\).
- \(L = 0xDE00\).

Khi giải mã, một high surrogate phải đi cùng low surrogate hợp lệ. Surrogate đứng riêng không tạo thành một cặp UTF-16 hợp lệ.

### 10.3. UTF-16 code unit không phải code point

Một chuỗi UTF-16 chứa emoji ngoài BMP có hai code unit nhưng chỉ một code point. Nếu chương trình lặp từng code unit như thể mỗi phần tử là một ký tự hoàn chỉnh, nó có thể tách đôi surrogate pair và tạo chuỗi không hợp lệ.

## 11. UTF-8 và UTF-16 khác nhau như thế nào?

| Tiêu chí | UTF-8 | UTF-16 |
|---|---|---|
| Đơn vị code unit | 8 bit | 16 bit |
| Độ dài cho một scalar value | 1–4 byte | 1 hoặc 2 code unit |
| ASCII | 1 byte, tương thích trực tiếp | 1 code unit 16 bit |
| Ký tự BMP phổ biến ngoài ASCII | Thường 2 hoặc 3 byte | Thường 1 code unit |
| Ký tự ngoài BMP | 4 byte | 2 code unit |
| Endianness | Không áp dụng | Cần quy định byte order khi lưu byte |
| Phổ biến | Web, file, giao thức và Unix-like systems | Một số API/runtime, gồm JavaScript và Java string representation |

Không có encoding nào luôn chiếm ít byte hơn cho mọi ngôn ngữ. Văn bản chủ yếu ASCII thường gọn hơn với UTF-8; một số văn bản dùng nhiều ký tự BMP có thể có kích thước khác khi lưu UTF-16.

Trong thực tế, UTF-8 là lựa chọn mặc định tốt cho nhiều định dạng file và giao thức mới vì tương thích rộng và không phụ thuộc endianness. UTF-16 vẫn xuất hiện trong một số API và runtime; cần chuyển đổi rõ ràng tại ranh giới.

## 12. Endianness và BOM

UTF-16 code unit có 16 bit. Khi lưu thành byte, cần xác định thứ tự byte:

- **UTF-16BE**: byte có trọng số cao đứng trước.
- **UTF-16LE**: byte có trọng số thấp đứng trước.

Ví dụ code unit U+0041 có giá trị `0x0041`:

| Encoding | Byte |
|---|---|
| UTF-16BE | `00 41` |
| UTF-16LE | `41 00` |

### 12.1. Byte Order Mark

Byte Order Mark (BOM) là dấu hiệu ở đầu luồng có thể giúp nhận diện encoding hoặc byte order:

| Encoding | Byte signature thường gặp |
|---|---|
| UTF-8 BOM | `EF BB BF` |
| UTF-16BE BOM | `FE FF` |
| UTF-16LE BOM | `FF FE` |

Trong UTF-16, BOM có thể cho biết byte order nếu định dạng cho phép. Một số giao thức hoặc định dạng quy định byte order sẵn nên không cần BOM.

UTF-8 không có vấn đề endianness và không cần BOM. Một số công cụ vẫn ghi UTF-8 BOM để hỗ trợ nhận diện, nhưng một số parser hoặc chương trình cũ có thể coi ba byte đó là nội dung đầu tệp. Vì vậy, chỉ thêm BOM khi định dạng hoặc môi trường đích yêu cầu.

## 13. Unicode normalization

Cùng một văn bản có thể có nhiều chuỗi code point tương đương về mặt văn bản. Ví dụ chữ `é`:

- Dạng dựng sẵn: U+00E9.
- Dạng phân rã: U+0065 U+0301.

Hai dạng thường hiển thị giống nhau nhưng có byte và độ dài khác nhau. **Unicode normalization** chuẩn hóa các chuỗi tương đương theo quy tắc Unicode.

### 13.1. Bốn dạng normalization

| Dạng | Ý nghĩa |
|---|---|
| NFC | Canonical decomposition rồi canonical composition |
| NFD | Canonical decomposition |
| NFKC | Compatibility decomposition rồi canonical composition |
| NFKD | Compatibility decomposition |

NFC thường được dùng khi muốn biểu diễn văn bản theo dạng chuẩn có composition. NFD dùng dạng phân rã. NFKC/NFKD còn áp dụng tương đương compatibility, có thể làm mất một số khác biệt định dạng hoặc ý nghĩa trình bày.

Các thuộc tính ký tự, quy tắc phân đoạn và dữ liệu normalization được định nghĩa theo phiên bản Unicode. Khi nhiều dịch vụ cùng xử lý định danh hoặc dữ liệu cần so sánh nhất quán, nên kiểm soát phiên bản thư viện Unicode và chính sách nâng cấp để tránh kết quả khác nhau giữa các thành phần.

### 13.2. Khi nào cần normalization?

Normalization hữu ích khi:

- So sánh chuỗi có thể được nhập theo nhiều dạng Unicode tương đương.
- Tạo khóa tra cứu hoặc định danh cần biểu diễn nhất quán.
- Tránh lưu cùng một nội dung ở nhiều dạng code point không cần thiết.
- Chuẩn hóa dữ liệu trước khi lập chỉ mục tìm kiếm, theo chính sách ứng dụng.

Normalization không phải transliteration. Nó không tự chuyển chữ Việt thành không dấu, không dịch ngôn ngữ và không giải quyết mọi ký tự nhìn giống nhau.

### 13.3. NFKC có thể làm mất khác biệt

Một số ký tự có dạng compatibility như ký tự full-width hoặc ligature có thể được biến đổi về dạng tương thích thông thường. Điều này hữu ích cho một số tác vụ tìm kiếm hoặc định danh, nhưng không nên áp dụng tùy tiện lên văn bản gốc nếu cần bảo toàn cách viết chính xác.

### 13.4. Normalization không giải quyết confusable

Hai ký tự từ các hệ chữ viết khác nhau có thể trông gần giống nhau nhưng có code point khác nhau. Ví dụ chữ Latin `a` và chữ Cyrillic `а` có hình dạng tương tự trong nhiều font nhưng là hai ký tự khác nhau.

Normalization không nhất thiết biến chúng thành một. Hệ thống xử lý username, domain hoặc mã định danh cần chính sách phát hiện confusable và script mixing riêng nếu threat model yêu cầu.

## 14. Case conversion và case folding

Chuyển chữ hoa/chữ thường không phải chỉ là cộng hoặc trừ một hằng số trong mã ký tự. Quy tắc phụ thuộc ngôn ngữ và Unicode properties.

- **Lowercase/uppercase conversion** chuyển dạng chữ theo quy tắc Unicode và locale phù hợp.
- **Case folding** tạo dạng phục vụ so sánh không phân biệt hoa thường, thường dùng trong tìm kiếm hoặc matching.

Một số ngôn ngữ có quy tắc đặc biệt. Ví dụ chữ `I` trong tiếng Thổ Nhĩ Kỳ có các dạng hoa/thường khác với quy tắc đơn giản của tiếng Anh.

Không nên tự chuyển toàn bộ văn bản sang lowercase để làm khóa định danh nếu chưa xác định chính sách locale, normalization và case folding. Đối với mật khẩu, không tự ý lowercase hoặc case-fold vì việc đó thay đổi bí mật mà người dùng nhập.

## 15. Độ dài chuỗi: byte, code unit, code point và grapheme

Một chuỗi có thể có nhiều độ dài khác nhau tùy đơn vị đo.

| Văn bản | UTF-8 bytes | UTF-16 code units | Code points | Grapheme clusters thường gặp |
|---|---:|---:|---:|---:|
| `A` | 1 | 1 | 1 | 1 |
| `é` (U+00E9) | 2 | 1 | 1 | 1 |
| `e` + U+0301 | 3 | 2 | 2 | 1 |
| `😀` | 4 | 2 | 1 | 1 |
| `👨‍👩‍👧‍👦` | Nhiều byte | Nhiều code unit | Nhiều code point | Thường 1 |

Do đó:

- Độ dài byte dùng để tính kích thước lưu trữ hoặc giới hạn gói tin.
- Độ dài code unit phản ánh đơn vị nội bộ của một số runtime.
- Độ dài code point đếm các giá trị Unicode trong chuỗi hợp lệ.
- Độ dài grapheme cluster gần với số ký tự người dùng nhìn thấy.

Trước khi viết hàm `length`, `truncate` hoặc validation, cần xác định yêu cầu đang nói đến đơn vị nào.

## 16. Chỉ số chuỗi trong các ngôn ngữ lập trình

Các runtime có mô hình chuỗi khác nhau:

| Môi trường | Cách hiểu thường gặp |
|---|---|
| C với `char *` | Dãy byte kết thúc bằng NUL; UTF-8 cần xử lý nhiều byte cho một scalar value |
| Python `str` | Chuỗi Unicode; `len()` đếm code point, không đếm grapheme cluster |
| Java `String` | UTF-16 code unit; `length()` đếm code unit |
| JavaScript `String` | UTF-16 code unit; `length` đếm code unit |
| Rust `str` | UTF-8 hợp lệ; `len()` trả số byte, không phải số code point |

### 16.1. Ví dụ JavaScript

~~~javascript
const s = "😀";

console.log(s.length);        // 2 UTF-16 code units
console.log([...s].length);   // 1 code point

const parts = [...new Intl.Segmenter("vi", {
  granularity: "grapheme"
}).segment("e\u0301")];

console.log(parts.length);    // 1 grapheme cluster
~~~

`[...s]` lặp theo code point đối với chuỗi hợp lệ, nhưng không tự phân đoạn grapheme cluster. `Intl.Segmenter` hỗ trợ phân đoạn theo quy tắc Unicode trong runtime có triển khai API này.

### 16.2. Ví dụ Python

~~~python
import unicodedata

s1 = "\u00e9"       # é: một code point
s2 = "e\u0301"      # e + combining acute: hai code point

print(len(s1))      # 1
print(len(s2))      # 2
print(s1 == s2)     # False trước normalization

n1 = unicodedata.normalize("NFC", s1)
n2 = unicodedata.normalize("NFC", s2)
print(n1 == n2)     # True
~~~

`len()` của Python không phải số grapheme cluster. Nếu giao diện cần giới hạn theo ký tự người dùng cảm nhận, cần dùng thư viện phân đoạn Unicode phù hợp.

### 16.3. Ví dụ C với UTF-8

~~~c
#include <stdio.h>
#include <string.h>

int main(void) {
    const char text[] = "\xF0\x9F\x98\x80"; /* U+1F600 */
    printf("bytes = %zu\n", sizeof(text) - 1);
    printf("strlen = %zu\n", strlen(text));
    return 0;
}
~~~

Trên hệ thống dùng byte 8 bit, chuỗi UTF-8 của emoji này có bốn byte. `strlen()` đếm byte đến byte NUL kết thúc chuỗi, không đếm code point hoặc grapheme cluster. Trong C, `char` không mặc nhiên là một Unicode character.

## 17. Mã hóa và giải mã dữ liệu

**Encoding** chuyển chuỗi Unicode thành byte theo một quy tắc. **Decoding** chuyển byte thành chuỗi Unicode theo encoding được chỉ định.

~~~mermaid
flowchart LR
    A["Unicode string trong ứng dụng"] --> B["Encoder: UTF-8 hoặc UTF-16"]
    B --> C["Byte sequence"]
    C --> D["File / network / database"]
    D --> E["Byte sequence nhận được"]
    E --> F["Decoder đúng encoding"]
    F --> G["Unicode string"]
~~~

Ví dụ Python:

~~~python
text = "Xin chào 😀"

data = text.encode("utf-8")
restored = data.decode("utf-8")

assert restored == text
print(data.hex())
~~~

Nếu dùng sai encoding khi decode, chương trình có thể tạo ra chuỗi sai hoặc báo lỗi. Không nên đoán encoding chỉ dựa trên một vài byte nếu định dạng đã có metadata hoặc quy tắc khai báo.

### 17.1. Strict và replacement

Python cho phép chọn chính sách lỗi:

~~~python
raw = b"\xff"

raw.decode("utf-8", errors="strict")      # UnicodeDecodeError
raw.decode("utf-8", errors="replace")     # chứa U+FFFD
~~~

`strict` giúp phát hiện dữ liệu không hợp lệ. `replace` hữu ích khi hiển thị nội dung không tin cậy hoặc phục hồi log, nhưng có thể làm mất thông tin byte gốc. Nếu cần forensic hoặc round-trip chính xác, phải lưu lại byte gốc.

### 17.2. Round-trip

Một chuỗi có thể encode rồi decode trở lại giống ban đầu khi dùng đúng encoding, cùng chính sách và dữ liệu đầu vào hợp lệ:

\[
\operatorname{decode}(\operatorname{encode}(s)) = s
\]

Với các code page giới hạn, một số ký tự không biểu diễn được. Quá trình chuyển sang code page đó có thể báo lỗi, thay bằng `?` hoặc làm mất dữ liệu tùy chính sách.

## 18. Văn bản trong file, mạng và database

### 18.1. File

Định dạng file nên xác định encoding bằng quy ước hoặc metadata rõ ràng. UTF-8 thường là lựa chọn thuận tiện cho văn bản đa ngôn ngữ. Nếu file dùng UTF-16, cần biết byte order và cách xử lý BOM.

Tên file trên filesystem có thể được xử lý theo quy tắc riêng của hệ điều hành và filesystem. Không nên giả định mọi filesystem chuẩn hóa tên theo cùng một dạng Unicode.

### 18.2. Giao thức mạng

Giao thức nên chỉ rõ encoding của trường văn bản. Với dữ liệu JSON trao đổi qua mạng, UTF-8 là cách mã hóa phổ biến và được các hệ thống hiện đại hỗ trợ rộng.

Không nên để client gửi UTF-8 còn server tự đoán Windows-1252 hoặc encoding theo locale. Cùng một byte phải được diễn giải nhất quán ở các thành phần trung gian và backend.

### 18.3. Database

Database cần cấu hình character set và collation phù hợp. Character set quyết định cách lưu và biểu diễn ký tự; collation quyết định quy tắc so sánh, sắp xếp và đôi khi matching.

Hai chuỗi có thể có byte khác nhau nhưng được collation xem là tương đương; ngược lại, cùng cách hiển thị không bảo đảm có cùng byte hoặc code point. Unique index cần dùng đúng quy tắc nghiệp vụ để tránh trùng hoặc phân biệt sai dữ liệu.

### 18.4. Line ending

Các hệ thống có thể biểu diễn kết thúc dòng bằng:

- LF (`0x0A`), phổ biến trên Unix-like systems.
- CRLF (`0x0D 0x0A`), phổ biến trong định dạng văn bản Windows.
- CR (`0x0D`), dùng trong một số định dạng cũ.

Line ending không phải khác biệt giữa UTF-8 và UTF-16. Đây là quy ước nội dung văn bản ở cấp cao hơn encoding.

## 19. Sorting, searching và collation

So sánh byte không tương đương sắp xếp theo ngôn ngữ tự nhiên.

- Thứ tự code point không luôn trùng thứ tự từ điển của một ngôn ngữ.
- Hai chuỗi tương đương sau normalization có thể có byte khác nhau.
- Quy tắc sắp xếp tiếng Việt có thể khác tiếng Anh hoặc tiếng Thổ Nhĩ Kỳ.
- Case-insensitive search cần quy tắc case folding và locale phù hợp.

Nếu cần sắp xếp tên người, địa danh hoặc nội dung ngôn ngữ tự nhiên, dùng collation/locale-aware library thay vì so sánh byte UTF-8 đơn thuần.

Tìm kiếm không dấu hoặc tìm kiếm gần đúng là một chính sách riêng. Có thể cần tách dấu, case folding hoặc transliteration, nhưng phải giữ nguyên văn bản gốc để hiển thị và tránh làm mất ý nghĩa.

## 20. Lỗi bảo mật và tính nhất quán Unicode

Unicode hỗ trợ nhiều hệ chữ viết nhưng cũng tạo ra các trường hợp cần xử lý cẩn thận.

### 20.1. Truncation giữa chuỗi mã hóa

Nếu cắt UTF-8 theo số byte tùy ý, điểm cắt có thể nằm giữa một chuỗi nhiều byte. Kết quả là byte sequence không còn hợp lệ.

Ngay cả khi cắt đúng ranh giới code point, vẫn có thể tách grapheme cluster, ví dụ để lại chữ cái nhưng mất dấu kết hợp hoặc tách emoji ZWJ.

Giải pháp:

- Nếu giới hạn storage/protocol theo byte, cắt tại ranh giới UTF-8 hợp lệ.
- Nếu giới hạn nội dung hiển thị, cắt theo grapheme cluster.
- Không cắt UTF-16 giữa surrogate pair.

### 20.2. Unicode confusables

Một số ký tự từ hệ chữ khác nhau có thể trông gần giống nhau. Kẻ tấn công có thể tạo username, domain hoặc tên file trông giống định danh đáng tin cậy.

Với định danh nhạy cảm, cân nhắc:

- Chính sách script được phép.
- Phát hiện trộn nhiều hệ chữ bất thường.
- Unicode confusable detection theo dữ liệu chuẩn phù hợp.
- Hiển thị dạng escaped hoặc thông tin bổ sung khi cần.
- Chuẩn hóa nhất quán trước khi so sánh.

### 20.3. Bidi control và ký tự vô hình

Các ký tự điều khiển hướng chữ (bidirectional controls), zero-width characters và combining marks có thể làm nội dung hiển thị khác thứ tự hoặc khác cách người đọc kỳ vọng.

Trong mã nguồn, log, tên tệp và định danh, nên cân nhắc hiển thị hoặc từ chối các ký tự điều khiển không cần thiết. Không xóa mọi ký tự vô hình một cách mù quáng vì một số ký tự là thành phần hợp lệ của văn bản và emoji.

### 20.4. Decoder khác nhau giữa các tầng

Nếu reverse proxy, application server và backend giải mã byte sequence không hợp lệ theo các quy tắc khác nhau, cùng một request có thể được hiểu thành hai chuỗi khác nhau.

Hãy thống nhất:

- Encoding được chấp nhận.
- Chế độ lỗi strict hoặc replacement.
- Quy tắc normalization.
- Quy tắc canonicalization trước authorization và path validation.
- Giới hạn byte/code point/grapheme ở cùng một tầng logic.

Không xác thực một dạng chuỗi rồi dùng một dạng đã được decode/normalize khác để truy cập tài nguyên.

### 20.5. Mật khẩu và normalization

Không tự ý trim, lowercase, case-fold hoặc normalize mật khẩu nếu chính sách xác thực không quy định. Việc thay đổi chuỗi có thể làm mật khẩu người dùng nhập khác với bí mật ban đầu.

Nếu hệ thống có chính sách Unicode normalization cho mật khẩu, cần áp dụng thống nhất ở cả lúc tạo và lúc xác thực, công bố rõ hành vi và không thay đổi âm thầm đối với dữ liệu cũ.

## 21. Quy trình xử lý văn bản an toàn

Một pipeline đáng tin cậy:

1. Nhận byte từ file, socket hoặc database.
2. Xác định encoding theo hợp đồng của nguồn dữ liệu.
3. Decode bằng decoder strict nếu dữ liệu cần hợp lệ.
4. Áp dụng normalization theo mục đích và chính sách của ứng dụng.
5. Kiểm tra ký tự điều khiển, script, độ dài và quy tắc nghiệp vụ.
6. So sánh hoặc tra cứu bằng collation/case folding phù hợp.
7. Lưu nội bộ dưới dạng chuỗi Unicode của runtime hoặc encoding chuẩn của database.
8. Encode rõ ràng khi xuất ra file, mạng hoặc API.

Không chuyển đổi qua nhiều code page không cần thiết. Mỗi lần chuyển đổi có thể làm mất dữ liệu nếu đích không biểu diễn được ký tự nguồn.

### 21.1. Ví dụ: nhận tên người dùng

Giả sử API nhận username:

- Quy định dữ liệu đầu vào là UTF-8.
- Từ chối byte sequence UTF-8 không hợp lệ.
- Áp dụng NFC nếu chính sách định danh yêu cầu.
- Áp dụng case folding theo quy tắc được chọn nếu username không phân biệt hoa thường.
- Kiểm tra số grapheme hoặc code point theo yêu cầu sản phẩm.
- Kiểm tra ký tự điều khiển, script và confusable theo threat model.
- Lưu giá trị chuẩn hóa cùng giá trị hiển thị gốc nếu nghiệp vụ cần bảo toàn cách người dùng nhập.

Chính sách này cần được áp dụng nhất quán khi đăng ký, đăng nhập, tìm kiếm và kiểm tra trùng username.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
|---|---|---|
| Coi ASCII mở rộng là một bảng mã duy nhất | Byte được diễn giải khác giữa hệ thống | Ghi rõ code page hoặc dùng Unicode |
| Coi Unicode và UTF-8 là một | Nhầm không gian mã với encoding | Phân biệt code point và cách mã hóa |
| Coi một code point là một ký tự hiển thị | Đếm sai dấu kết hợp và emoji | Dùng grapheme segmentation khi cần |
| Coi UTF-16 luôn một code unit cho mỗi ký tự | Tách đôi surrogate pair | Xử lý supplementary code point |
| Cắt UTF-8 ở vị trí byte bất kỳ | Tạo chuỗi byte không hợp lệ | Cắt tại ranh giới encoding |
| Đo `length` mà không xác định đơn vị | Giới hạn dữ liệu sai | Chọn byte, code unit, code point hoặc grapheme |
| Dùng sai encoding khi decode | Mojibake hoặc mất dữ liệu | Khai báo encoding rõ ràng |
| Tự bỏ BOM ở mọi định dạng | Có thể làm sai byte order UTF-16 | Tuân thủ định dạng và API |
| Dùng NFKC cho mọi văn bản | Mất khác biệt compatibility | Chọn normalization theo mục đích |
| So sánh byte để sắp xếp ngôn ngữ tự nhiên | Thứ tự không đúng locale | Dùng collation phù hợp |
| Chỉ kiểm tra hình thức hiển thị | Bỏ sót confusable hoặc ký tự điều khiển | Kiểm tra code point và chính sách Unicode |
| Normalize mật khẩu tùy tiện | Thay đổi bí mật người dùng nhập | Định nghĩa chính sách xác thực rõ ràng |

## 23. Checklist khi thiết kế hệ thống văn bản

Trước khi lưu hoặc truyền văn bản, hãy xác định:

1. Encoding đầu vào là gì?
2. Dữ liệu có được kiểm tra UTF-8/UTF-16 hợp lệ không?
3. Hệ thống đo giới hạn theo byte, code unit, code point hay grapheme cluster?
4. Có cần normalization không? Dùng NFC, NFD, NFKC hay NFKD?
5. Có cần case folding hoặc collation theo locale không?
6. Byte Order Mark có được định dạng cho phép hoặc yêu cầu không?
7. Các thành phần proxy, server, database và client có cùng quy tắc decode không?
8. Có cần phát hiện ký tự vô hình, bidi control hoặc confusable không?
9. Dữ liệu có được cắt ở ranh giới hợp lệ không?
10. Có bảo toàn byte gốc khi cần điều tra hoặc round-trip không?

## 24. Tự kiểm tra

1. ASCII biểu diễn được bao nhiêu giá trị và dùng bao nhiêu bit?
2. Vì sao “extended ASCII” là cách gọi mơ hồ?
3. Unicode và UTF-8 khác nhau như thế nào?
4. Code point khác Unicode scalar value ra sao?
5. Grapheme cluster khác code point như thế nào?
6. Vì sao chữ `é` có thể có hai biểu diễn Unicode?
7. UTF-8 dùng bao nhiêu byte cho một scalar value?
8. Vì sao UTF-8 không có little-endian hoặc big-endian?
9. Byte nào là continuation byte trong UTF-8?
10. Overlong encoding là gì và vì sao decoder phải từ chối?
11. UTF-16 biểu diễn code point ngoài BMP như thế nào?
12. U+1F600 được biểu diễn bằng surrogate pair nào?
13. UTF-16BE và UTF-16LE khác nhau ra sao?
14. BOM có vai trò gì và UTF-8 có bắt buộc BOM không?
15. NFC khác NFKC như thế nào?
16. Vì sao `length` trong JavaScript có thể khác số code point?
17. Vì sao `strlen()` không đếm ký tự UTF-8?
18. Vì sao cần strict decoding ở ranh giới giao thức?
19. Unicode normalization có loại bỏ mọi confusable không?
20. Khi cắt chuỗi cho giao diện, nên cân nhắc đơn vị nào?

**Gợi ý trả lời:** ASCII có 128 giá trị 7 bit; extended ASCII gồm nhiều code page; Unicode xác định code point còn UTF-8 mã hóa chúng thành byte; scalar value loại trừ surrogate range; grapheme cluster gom một hoặc nhiều code point thành đơn vị người dùng cảm nhận; `é` có thể là U+00E9 hoặc U+0065 U+0301; UTF-8 dùng 1–4 byte; UTF-8 là chuỗi byte không phụ thuộc endianness; continuation byte có mẫu `10xxxxxx`; overlong là cách mã hóa dài hơn mức cần thiết và có thể gây khác biệt khi kiểm tra; UTF-16 dùng cặp high/low surrogate ngoài BMP; U+1F600 là D83D DE00; BE ghi byte cao trước còn LE ghi byte thấp trước; BOM có thể báo byte order/encoding nhưng UTF-8 không cần; NFKC còn áp dụng compatibility mapping; JavaScript length đếm UTF-16 code unit; strlen đếm byte đến NUL; strict decoding tránh các tầng diễn giải khác nhau; normalization không xử lý hết confusable; giao diện thường cần grapheme cluster.

## 25. Kết luận

Văn bản trong máy tính cần một quy ước biến giá trị ký tự thành byte. ASCII chỉ bao phủ 128 giá trị cơ bản; Unicode cung cấp không gian mã rộng hơn, còn UTF-8 và UTF-16 quy định cách mã hóa Unicode scalar value. UTF-8 dùng từ một đến bốn byte và tương thích ASCII; UTF-16 dùng một hoặc hai code unit 16 bit, với surrogate pair cho code point ngoài BMP. Byte, code unit, code point và grapheme cluster là các đơn vị khác nhau nên không thể dùng thay thế khi đếm, cắt hoặc xác thực chuỗi. Hệ thống xử lý văn bản đáng tin cậy cần khai báo encoding rõ ràng, decode nghiêm ngặt, normalization và collation theo mục đích, đồng thời kiểm tra các trường hợp Unicode đặc biệt ở ranh giới file, mạng, database và giao diện.
