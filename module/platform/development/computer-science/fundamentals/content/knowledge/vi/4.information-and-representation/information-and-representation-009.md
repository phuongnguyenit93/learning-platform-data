# Mã hóa biểu diễn, nén, mã hóa bảo mật và băm phục vụ những mục đích gì

> **Chương:** Thông tin và biểu diễn  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một tập tin văn bản tiếng Việt có thể đi qua nhiều phép biến đổi trước khi đến người nhận: ký tự được **mã hóa biểu diễn** thành byte, byte có thể được **nén** để giảm lưu lượng, gói dữ liệu được **mã hóa bảo mật** để người ngoài không đọc được, và một **giá trị băm** có thể được dùng để nhận biết dữ liệu đã thay đổi hay chưa. Bốn thao tác ấy có điểm chung là xử lý thông tin, nhưng giải quyết **bốn vấn đề khác nhau**.

Trong tiếng Việt, từ “mã hóa” thường được dùng cho cả **encoding** lẫn **encryption**. Đây là nguồn nhầm lẫn rất phổ biến: chuyển văn bản sang Base64 không làm văn bản bí mật; nén ZIP không mặc nhiên bảo vệ dữ liệu; tính SHA-256 không thể thay thế mã hóa bảo mật; còn AES không phải thuật toán nén. Muốn thiết kế chương trình đúng, ta phải nói rõ mục tiêu của mỗi phép biến đổi và cách đảo ngược hoặc kiểm chứng nó.

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Phân biệt **encoding**, **compression**, **encryption** và **hashing** về mục tiêu, đầu vào, đầu ra, khả năng đảo ngược và yêu cầu về khóa.
2. Giải thích vì sao cùng dãy byte có thể được hiểu thành văn bản, số, ảnh hoặc dữ liệu nhị phân theo quy ước.
3. Chọn được UTF-8, Base64, định dạng tuần tự hóa hoặc quy tắc biểu diễn phù hợp khi trao đổi dữ liệu.
4. Phân biệt nén **không mất dữ liệu** với nén **có mất dữ liệu**, hiểu đánh đổi giữa kích thước, chất lượng, CPU và bộ nhớ.
5. Nhận diện mục tiêu bảo mật của mã hóa có xác thực, vai trò của khóa, nonce, xác thực và quản lý khóa.
6. Giải thích hàm băm thông thường, hàm băm mật mã, HMAC, chữ ký số và băm mật khẩu khác nhau ra sao.
7. Mô tả được một đường đi dữ liệu qua các lớp từ chương trình, lưu trữ đến mạng và kiểm tra được kết quả bằng ví dụ Python.

## 2. Bản đồ tổng thể: một thông điệp đi qua những lớp nào?

Giả sử một ứng dụng gửi nội dung **“Đã nhận đơn hàng”** từ máy A sang máy B. Các lớp biến đổi có thể là:

~~~mermaid
flowchart TD
    A["Ký tự và cấu trúc thông tin"] --> B["Encoding: thành byte theo quy ước"]
    B --> C["Compression: biểu diễn gọn hơn nếu hữu ích"]
    C --> D["Authenticated encryption: bảo vệ nội dung và phát hiện sửa đổi"]
    D --> E["Truyền qua mạng / lưu trữ"]
    E --> F["Kiểm tra xác thực và giải mã"]
    F --> G["Giải nén bằng thuật toán phù hợp"]
    G --> H["Decode byte thành thông tin"]
~~~

Đây là sơ đồ **một quy trình ứng dụng có thể áp dụng**, không phải mọi hệ thống đều cần đủ các lớp. Chẳng hạn HTTPS thường bảo vệ dữ liệu khi truyền, còn một tệp lưu trên đĩa có thể không cần mã hóa nếu không có yêu cầu bí mật. Thứ tự cũng chịu ràng buộc của giao thức; khi tự xây định dạng dữ liệu, thường **nén trước, mã hóa sau** vì bản mã tốt trông gần như ngẫu nhiên và không còn dễ nén.

| Phép biến đổi | Mục tiêu chính | Có thể khôi phục dữ liệu gốc? | Có cần khóa bí mật? | Ví dụ |
| --- | --- | --- | --- | --- |
| **Mã hóa biểu diễn (encoding)** | Cùng hiểu một thông tin theo quy ước byte/ký hiệu | Có nếu quy ước đảo được và dữ liệu hợp lệ | Không | UTF-8, Base64 |
| **Nén (compression)** | Giảm lượng dữ liệu hoặc phục vụ tốc độ truyền/lưu | Nén không mất dữ liệu: có; có mất dữ liệu: không hoàn toàn | Không, về bản chất | gzip, PNG, JPEG |
| **Mã hóa bảo mật (encryption)** | Giấu nội dung khỏi bên không có quyền/khóa | Có với đúng khóa và tham số, nếu dữ liệu còn hợp lệ | Có khóa bảo mật | AES-GCM, ChaCha20-Poly1305 |
| **Băm (hashing)** | Tạo dấu tóm lược kích thước cố định hoặc giá trị tra cứu | Không thể khôi phục duy nhất đầu vào nói chung | Hàm băm thông thường không; HMAC có khóa | SHA-256, hash table |

**Ba điều cần nhớ:** “giải mã” trong encoding là **decoding**, trong encryption là **decryption**; trong compression là **decompression**. Đối với một hàm băm mật mã, thông thường **không có thao tác giải băm** để lấy lại đầu vào. Giá trị băm có thể giúp **so sánh/kiểm tra** dữ liệu, nhưng tự nó không cất giữ toàn bộ dữ liệu.

### 2.1. Đầu vào byte không mang nghĩa độc lập

Để biết dãy bit 01000001 có nghĩa là gì, phải biết **kiểu và quy ước**. Nếu hiểu như số nguyên không dấu 8 bit, đó là 65; nếu hiểu theo ASCII, đó là chữ A; nếu là một kênh màu, đó là cường độ 65; nếu là byte trong tệp nén, cần giải nén đúng định dạng mới biết thông tin ban đầu.

Trong thuật toán và cơ sở dữ liệu, sự phân biệt giữa **giá trị** với **biểu diễn** rất quan trọng. Hai đối tượng có cùng ý nghĩa có thể được tuần tự hóa khác nhau; ngược lại, cùng byte nhưng được diễn giải theo hai định dạng sẽ tạo ra thông tin khác nhau.

## 3. Mã hóa biểu diễn (encoding): làm cho dữ liệu được hiểu thống nhất

### 3.1. Encoding là thỏa thuận về ý nghĩa

Một **encoding** quy định cách biểu diễn một tập thông tin bằng ký hiệu hoặc byte. Nó được thiết kế cho tính **tương thích, trao đổi, lưu trữ hoặc truyền tải**, không phải để giấu nội dung khỏi người không có quyền. Bất cứ ai biết quy ước và có dữ liệu hợp lệ đều có thể giải mã biểu diễn.

Các mức biểu diễn thường gặp:

- **Số:** số 13 có dạng nhị phân 1101; có thể lưu trong 1, 2, 4 hoặc 8 byte tùy kiểu và giao thức.
- **Văn bản:** Unicode xác định điểm mã; UTF-8 biến những điểm mã đó thành byte.
- **Dữ liệu có cấu trúc:** JSON, Protocol Buffers, CBOR hoặc một định dạng tùy chỉnh biến đối tượng thành dạng trao đổi có quy tắc.
- **Dữ liệu nhị phân trong kênh văn bản:** Base64 biến byte bất kỳ thành ký tự từ bảng chữ cái giới hạn.
- **Địa chỉ URL:** percent-encoding biểu diễn các byte cần thoát trong một thành phần URL theo quy tắc cú pháp.

Các lớp này có thể lồng nhau. Ví dụ, một ảnh JPEG có thể được Base64 để đưa vào một chuỗi JSON; bản thân JPEG là định dạng ảnh có nén, còn Base64 chỉ biến byte của JPEG thành chữ thích hợp với kênh văn bản.

### 3.2. Unicode và UTF-8: chữ không đồng nhất với byte

**Unicode** gán định danh điểm mã cho ký tự; **UTF-8** là cách biểu diễn các điểm mã bằng chuỗi từ 1 đến 4 byte. Với văn bản tiếng Việt, một ký tự có dấu có thể dùng nhiều byte. Hơn nữa, một chữ người dùng nhìn thấy có thể gồm nhiều điểm mã Unicode, chẳng hạn một ký tự cơ sở cùng dấu kết hợp.

Ví dụ Python:

~~~python
message = "Chào"
raw = message.encode("utf-8")

print(raw)              # Các byte UTF-8
print(len(message))     # Số điểm mã trong chuỗi Python
print(len(raw))         # Số byte: có thể lớn hơn len(message)
assert raw.decode("utf-8") == message
~~~

Nếu một bên gửi UTF-8 nhưng bên nhận giải mã theo bảng mã khác, văn bản có thể bị lỗi hiển thị. Nếu cắt dữ liệu ở giữa một chuỗi nhiều byte, phép giải mã UTF-8 nghiêm ngặt có thể báo lỗi. Giải pháp không phải “thử mò từng bảng mã” mà là **thống nhất giao thức và khai báo mã hóa khi cần**.

Unicode còn có các **dạng chuẩn hóa** như NFC và NFD. Chữ nhìn giống nhau đôi khi có chuỗi điểm mã khác nhau; vì vậy so sánh tên người dùng, tìm kiếm hoặc tạo khóa định danh có thể cần một quy tắc chuẩn hóa. Chọn cách chuẩn hóa phải phù hợp nghiệp vụ: chuẩn hóa mã hóa biểu diễn không đồng nghĩa với bỏ dấu hay so sánh ngôn ngữ tự nhiên.

### 3.3. Base64 dùng cho byte đi qua kênh văn bản

**Base64** nhóm 3 byte thành 4 ký tự từ một bảng chữ cái quy ước, có thể thêm dấu đệm **=**. Vì vậy kích thước phần dữ liệu Base64 chuẩn thường lớn hơn byte gốc khoảng **4/3**, chưa kể đệm; với n byte, phần chuỗi có độ dài 4 × ceil(n/3) ký tự ASCII.

~~~python
import base64

raw = "Chào".encode("utf-8")
encoded = base64.b64encode(raw).decode("ascii")
decoded = base64.b64decode(encoded).decode("utf-8")

assert decoded == "Chào"
print(encoded)
~~~

**Base64 không phải encryption**: ai cũng có thể giải mã vì không có khóa bí mật. Nó phù hợp khi một kênh yêu cầu nội dung dạng ký tự, như một số giao thức và định dạng chứa dữ liệu nhị phân. Với phần lớn API JSON, nên cân nhắc gửi tệp riêng khi ảnh/video lớn vì Base64 làm tăng dung lượng và bộ nhớ xử lý.

**Base64URL** là biến thể dùng bảng chữ cái thuận tiện hơn cho URL và token. Việc thấy một token có các đoạn Base64URL không chứng minh token được mã hóa; một số token chỉ có chữ ký, còn phần nội dung vẫn đọc được sau khi giải mã.

### 3.4. Biểu diễn số: độ rộng byte và endianness

Số nguyên 0x1234 trong hai byte có thể được lưu theo **big-endian** là 12 34 hoặc **little-endian** là 34 12. Hai bên phải thống nhất quy ước thứ tự byte khi đọc/ghi giao thức nhị phân. “Network byte order” truyền thống của nhiều giao thức là big-endian, nhưng từng định dạng có thể quy định khác.

~~~python
value = 0x1234
assert value.to_bytes(2, "big") == bytes([0x12, 0x34])
assert value.to_bytes(2, "little") == bytes([0x34, 0x12])

raw = bytes([0x12, 0x34])
assert int.from_bytes(raw, "big") == 0x1234
assert int.from_bytes(raw, "little") == 0x3412
~~~

**Endianness là quy tắc biểu diễn**, không bảo vệ bí mật và không nén dữ liệu. Ngoài thứ tự byte, hệ thống cần thống nhất số có dấu, độ rộng, biểu diễn dấu phẩy động, độ dài chuỗi và giới hạn kích thước.

### 3.5. Serialization và ranh giới dữ liệu

Một đối tượng thư viện như:

~~~json
{
  "bookId": "CS-009",
  "title": "Nhập môn khoa học máy tính",
  "available": true
}
~~~

có thể được **tuần tự hóa (serialization)** thành JSON, sau đó văn bản JSON được mã hóa UTF-8. Khi nhận, chương trình phải giải mã byte theo UTF-8, phân tích JSON, kiểm tra kiểu và áp dụng ràng buộc nghiệp vụ. Đừng nhầm “JSON parse thành công” với “dữ liệu đúng”: trường bị thiếu, ID không tồn tại hoặc giá trị vượt giới hạn vẫn có thể cần từ chối.

Định dạng nhị phân có thể nhỏ hơn hoặc nhanh hơn tùy cấu trúc nhưng đòi hỏi hai bên thống nhất schema, kiểu trường, phiên bản và cách tương thích khi thay đổi. Đối với ứng dụng có tính bảo mật, thao tác phân tích dữ liệu cần giới hạn độ dài, mức lồng nhau và tài nguyên xử lý để tránh dữ liệu cố tình gây quá tải.

## 4. Nén dữ liệu (compression): giảm chi phí lưu trữ và truyền tải

### 4.1. Nén không mất dữ liệu: đảo ngược chính xác

**Nén không mất dữ liệu (lossless compression)** tạo một biểu diễn thường ngắn hơn đối với dữ liệu có quy luật lặp lại, và **giải nén khôi phục nguyên vẹn byte gốc**. Điều này phù hợp cho tài liệu, chương trình, cơ sở dữ liệu, dữ liệu số cần toàn vẹn và những tệp phải khôi phục chính xác.

Ví dụ chuỗi:

> AAAAAAAAAABBBBBCCCC

Trong biểu diễn minh họa kiểu **run-length encoding (RLE)**, có thể lưu “10 lần A, 5 lần B, 4 lần C” thay vì 19 ký tự gốc. Tuy nhiên, với chuỗi không có lượt lặp như “ABCDEFG”, RLE còn có thể **làm tệp lớn hơn** vì phải thêm thông tin số lần lặp.

Thuật toán nén thực tế như **DEFLATE** (thường dùng trong gzip, ZIP) phối hợp khai thác các đoạn lặp và cách mã hóa ký hiệu. LZ77/LZ78, Huffman và mã hóa số học là những ý tưởng quan trọng khác; chúng dựa vào các dạng **dư thừa và phân bố xác suất** trong dữ liệu.

### 4.2. Nén có mất dữ liệu: bỏ thông tin theo mục tiêu chất lượng

**Nén có mất dữ liệu (lossy compression)** chấp nhận không khôi phục từng byte/giá trị gốc, đổi lại giảm mạnh dung lượng khi mô hình chất lượng cho phép. Ví dụ:

- **Ảnh JPEG:** thường bỏ bớt chi tiết theo đặc điểm thị giác và mức chất lượng lựa chọn.
- **Âm thanh AAC, Opus:** tận dụng mô hình cảm nhận âm thanh; thông tin đầu ra không đồng nhất với dạng sóng đầu vào.
- **Video H.264/AVC, H.265/HEVC, AV1:** phối hợp dự đoán giữa khung hình, biến đổi và lượng tử hóa để giảm bit.

Định dạng **PNG** thông thường nén ảnh **không mất dữ liệu so với các giá trị pixel đầu vào của bộ mã hóa**, còn JPEG phổ biến là có mất dữ liệu. Tuy nhiên, một ảnh đã bị chuyển đổi màu hoặc thay đổi thông số trước khi lưu PNG không thể lấy lại thông tin đã mất ở bước chuyển đổi trước đó.

Khi chọn nén có mất dữ liệu, phải xác định **chất lượng cần giữ**: độ sắc nét của ảnh, khả năng nghe, độ chính xác thời gian hoặc tính phù hợp cho thuật toán phân tích tiếp theo. Tỷ lệ nén cao không phải lúc nào cũng tốt nếu xóa mất đặc điểm quan trọng cho nghiệp vụ, chẳng hạn ký tự nhỏ trong ảnh tài liệu hoặc chi tiết của một phép đo.

### 4.3. Mức nén, dữ liệu và chi phí tính toán

Một thước đo là **tỷ lệ nén**:

\[
R = \frac{\text{dung lượng đầu vào}}{\text{dung lượng sau nén}}.
\]

Ví dụ 10 MB thành 2 MB thì R = 5, nghĩa là kích thước chỉ còn một phần năm. Có nơi dùng chiều ngược lại hoặc phần trăm tiết kiệm; khi so sánh phải ghi **định nghĩa** và đơn vị. Một dữ liệu đã nén tốt có thể khó nén tiếp hoặc nén lần hai còn phình ra do header và metadata.

| Tiêu chí | Nén nhanh, mức vừa | Nén mạnh, tốn công hơn |
| --- | --- | --- |
| Thời gian nén | Thường ngắn hơn | Có thể dài hơn |
| Kích thước đầu ra | Có thể lớn hơn | Có thể nhỏ hơn |
| CPU và bộ nhớ | Thường ít hơn, tùy thuật toán | Có thể cao hơn |
| Giải nén | Thường nhanh | Tùy định dạng, không nhất thiết chậm tương ứng |
| Ứng dụng | Dữ liệu mạng hoặc nhật ký thời gian thực | Lưu trữ lâu dài và phân phối gói lớn |

Đây là xu hướng tổng quát, không phải quy luật mọi thuật toán đều tuân theo. Cần đo với **dữ liệu đại diện**, vì văn bản lặp, ảnh, tệp thực thi, dữ liệu đã mã hóa và chuỗi ngẫu nhiên có khả năng nén rất khác nhau.

### 4.4. Vì sao không thể nén mọi dữ liệu nhỏ đi?

Nếu một phép nén không mất dữ liệu phải khôi phục được mọi dãy n bit, nó phải là ánh xạ một-một từ dữ liệu đầu vào sang biểu diễn nén. Nhưng số dãy bit có độ dài **nhỏ hơn n** là:

\[
1+2+\dots+2^{n-1}=2^n-1,
\]

ít hơn \(2^n\) dãy đầu vào n bit. Theo nguyên lý chuồng bồ câu, **không thể ánh xạ mọi dãy n bit vào các dãy ngắn hơn n bit mà vẫn đảo ngược duy nhất**. Vì vậy, có dữ liệu không thể nén nhỏ đi bằng một thuật toán nén không mất dữ liệu cố định; với overhead, một số dữ liệu còn lớn hơn.

**Entropy thông tin** trong mô hình nguồn xác suất mô tả giới hạn trung bình của số bit cần thiết để mã hóa dữ liệu không mất thông tin, dưới các giả định phù hợp. Nó không đồng nghĩa với “mỗi tệp cụ thể có thể nén đúng tới H bit”, và phân tích entropy phụ thuộc mô hình nguồn.

### 4.5. Ví dụ Python: nén văn bản có lặp

~~~python
import gzip

text = ("Khoa học máy tính giúp ta hiểu dữ liệu. " * 200)
source = text.encode("utf-8")
compressed = gzip.compress(source, mtime=0)
restored = gzip.decompress(compressed)

assert restored == source
print("Gốc:", len(source), "byte")
print("Gzip:", len(compressed), "byte")
~~~

Tính đúng của nén **không mất dữ liệu** ở ví dụ này là kiểm tra byte sau giải nén bằng byte gốc. Không nên chỉ so độ dài hai chuỗi hoặc nhìn thấy văn bản tương tự. Với dữ liệu không đáng tin, cần giới hạn dung lượng **sau giải nén**: một tệp nén rất nhỏ đôi khi có thể nở thành lượng dữ liệu cực lớn (*decompression bomb*) và gây cạn bộ nhớ/đĩa.

### 4.6. Nén và dữ liệu nhạy cảm

Nén trước khi mã hóa thường hợp lý về hiệu quả vì **bản mã có độ ngẫu nhiên biểu kiến cao nên khó nén**. Tuy vậy, nén dữ liệu chứa **bí mật cùng với nội dung do kẻ tấn công kiểm soát**, rồi để đối phương quan sát độ dài bản mã, có thể làm lộ thông tin thông qua chênh lệch độ dài (một lớp tấn công kênh kề, từng xuất hiện trong các bối cảnh như CRIME/BREACH).

Do đó thứ tự “nén → mã hóa” là quy tắc hiệu năng có **điều kiện bảo mật**. Với nội dung hỗn hợp nhạy cảm, cần xem xét tắt nén, tách bí mật khỏi đầu vào do đối phương điều khiển, tránh rò rỉ độ dài hoặc dùng biện pháp bảo vệ phù hợp với mô hình đe dọa.

## 5. Mã hóa bảo mật (encryption): bảo vệ nội dung khỏi người không có khóa

### 5.1. Bí mật dữ liệu và mô hình đe dọa

**Encryption** biến **bản rõ (plaintext)** thành **bản mã (ciphertext)** bằng thuật toán và khóa. Người có khóa phù hợp có thể giải mã để khôi phục bản rõ; người không được cấp quyền không nên suy ra nội dung hữu ích từ bản mã, với điều kiện thuật toán, cách triển khai và quản lý khóa đáp ứng giả định bảo mật.

Sơ đồ đối xứng khái quát:

~~~mermaid
flowchart LR
    P["Bản rõ P"] --> E["Encrypt với khóa K và nonce N"]
    K["Khóa bí mật K"] --> E
    N["Nonce N"] --> E
    E --> C["Bản mã C và thẻ xác thực T"]
    C --> D["Decrypt/verify với K và N"]
    K --> D
    N --> D
    D --> P2["Bản rõ P hoặc lỗi xác thực"]
~~~

Một thiết kế bảo mật cần trả lời **ai là đối phương, họ quan sát và sửa được những gì, ai sở hữu khóa và hậu quả khi khóa lộ là gì**. Mã hóa có thể bảo vệ nội dung nhưng không tự che giấu mọi metadata: kích thước dữ liệu, thời điểm gửi, địa chỉ IP, tần suất truy cập hoặc danh tính đầu cuối vẫn có thể bị quan sát tùy giao thức và mô hình.

**Mã hóa bảo mật không phải xóa dữ liệu, nén hoặc xác nhận nội dung đúng về mặt nghiệp vụ.** Một thông điệp đã được mã hóa có xác thực vẫn có thể chứa thông tin sai do chính người gửi hợp lệ nhập.

### 5.2. Mã hóa đối xứng

Trong **mã hóa đối xứng**, hai phía dùng cùng một khóa bí mật hoặc vật liệu khóa có liên hệ chặt chẽ để mã hóa/giải mã. Đây là lựa chọn hiệu quả cho lượng dữ liệu lớn. Các sơ đồ hiện đại thường dùng **mã hóa có xác thực (AEAD — authenticated encryption with associated data)**, ví dụ **AES-GCM** hoặc **ChaCha20-Poly1305**.

AEAD kết hợp các mục tiêu:

- **Bí mật (confidentiality):** người không có khóa không đọc được nội dung.
- **Toàn vẹn và xác thực bản mã (ciphertext integrity/authenticity):** thay đổi trái phép bản mã hoặc dữ liệu được xác thực kèm theo sẽ bị phát hiện với xác suất thành công giả mạo bị giới hạn theo sơ đồ và giả định.
- **Dữ liệu xác thực bổ sung (AAD):** có thể ràng buộc header, định danh hoặc phiên bản giao thức với bản mã mà không mã hóa các byte AAD.

AEAD **không tự xác minh người dùng là ai**, không tự phân quyền và không tự ngăn **phát lại nguyên gói tin hợp lệ**. Để chống replay, ứng dụng hoặc giao thức phải theo dõi số thứ tự, thời điểm, nonce, phiên hoặc các định danh phù hợp.

### 5.3. Khóa, nonce và tag

Ba đối tượng dễ bị nhầm:

| Thành phần | Vai trò | Có cần giữ bí mật? |
| --- | --- | --- |
| **Khóa (key)** | Vật liệu bí mật quyết định khả năng mã hóa/giải mã | **Có** |
| **Nonce/IV** | Giá trị cho mỗi lần mã hóa giúp bảo đảm tính duy nhất/phân biệt khi dùng cùng khóa | Thường **không**, nhưng phải tuân thủ quy tắc sử dụng |
| **Authentication tag** | Giá trị giúp phát hiện sửa đổi không hợp lệ khi giải mã | Không nhất thiết bí mật; phải được kiểm tra |

**Nonce không phải mật khẩu.** Với AES-GCM, **tuyệt đối tránh tái sử dụng cùng nonce với cùng khóa**; việc tái sử dụng có thể phá nghiêm trọng tính bí mật và tính toàn vẹn. Thông lệ phổ biến dùng nonce 96 bit, sinh hoặc quản lý theo quy tắc của thư viện/giao thức. Khi dùng nonce ngẫu nhiên, số lần mã hóa dưới một khóa vẫn bị giới hạn để kiểm soát xác suất trùng nonce.

Không tự ghép một thuật toán mã hóa đơn thuần với một thuật toán băm rồi suy ra đã có AEAD. Thứ tự xác thực và chi tiết định dạng có ảnh hưởng bảo mật lớn; nên dùng **thư viện và giao thức đã được đánh giá**, với API cấp cao.

### 5.4. Ví dụ AEAD bằng thư viện chuyên dụng

Ví dụ Python dưới đây cần cài thêm thư viện **cryptography**; mã minh họa thao tác dùng API AEAD, không phải một chương trình quản lý khóa hoàn chỉnh:

~~~python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = AESGCM.generate_key(bit_length=256)
aes = AESGCM(key)

nonce = os.urandom(12)  # 96 bit; không được lặp với cùng key.
plaintext = "Dữ liệu cần bảo vệ".encode("utf-8")
aad = b"format=v1"

ciphertext_and_tag = aes.encrypt(nonce, plaintext, aad)
restored = aes.decrypt(nonce, ciphertext_and_tag, aad)
assert restored == plaintext
~~~

Nếu sửa bản mã, nonce hoặc AAD và kết quả không còn hợp lệ, phép **decrypt** sẽ không trả bản rõ; thư viện thường báo lỗi xác thực. Trong một hệ thống thật, phải lưu/chuyển nonce và AAD đúng định dạng, bảo vệ và luân chuyển khóa, kiểm soát quyền truy cập, quản lý giới hạn số thông điệp mỗi khóa, và không ghi khóa vào log, URL hay mã nguồn.

**Không dùng khóa cố định trong mã ứng dụng** chỉ vì muốn giải mã được sau khi khởi động lại. Cần cơ chế lưu trữ/quản lý khóa độc lập, như dịch vụ quản lý khóa, kho bí mật của môi trường hoặc hệ thống chuyên dụng phù hợp quy mô và mô hình đe dọa.

### 5.5. Mã hóa bất đối xứng và phân phối khóa

Trong hệ mật mã khóa công khai, có **khóa công khai (public key)** và **khóa riêng (private key)** với chức năng được xác định theo thuật toán. Các cơ chế khóa công khai có thể phục vụ **trao đổi/thiết lập bí mật**, **mã hóa khóa phiên** hoặc **chữ ký số**, nhưng không phải thuật toán khóa công khai nào cũng hỗ trợ cả ba chức năng.

Trong thực tế, người ta thường dùng **mô hình lai (hybrid)**:

1. Hai phía sử dụng một cơ chế thiết lập khóa an toàn để có được khóa phiên hoặc bí mật chung.
2. Dữ liệu có dung lượng lớn được bảo vệ bằng AEAD đối xứng sử dụng khóa phiên.
3. Giao thức kiểm soát định danh, số thứ tự bản ghi, thời hạn khóa và rủi ro phát lại.

**TLS** được dùng phổ biến trong HTTPS để bảo vệ dữ liệu **trên đường truyền** và xác thực đầu cuối theo chứng chỉ, cấu hình và cơ chế bắt tay được chọn. TLS không tự bảo đảm dữ liệu còn được mã hóa sau khi máy chủ nhận và lưu trên đĩa. **Mã hóa tại nơi lưu trữ (at rest)** và **mã hóa đầu cuối (end-to-end)** là hai mục tiêu bảo vệ khác với chỉ dùng HTTPS.

### 5.6. Chữ ký số không phải mã hóa bảo mật

**Chữ ký số** cho phép người có **khóa riêng ký** vào một thông điệp; người có **khóa công khai xác minh** chữ ký và nội dung theo thuật toán. Nó giúp kiểm tra nội dung chưa bị đổi và chữ ký được tạo bằng khóa riêng tương ứng, nhưng **không che nội dung thông điệp**. Muốn gắn chữ ký với một danh tính cụ thể, vẫn cần cách đáng tin để xác nhận khóa công khai thuộc về chủ thể đó (ví dụ hạ tầng chứng chỉ hoặc kênh phân phối khóa đã xác thực).

Như vậy, **bí mật**, **toàn vẹn**, **xác thực nguồn gốc** và **chống phát lại** là các yêu cầu có liên quan nhưng không tự thay thế nhau. Mỗi ứng dụng cần chọn cơ chế đúng mục tiêu.

## 6. Băm (hashing): tạo dấu tóm lược phục vụ tra cứu và kiểm chứng

### 6.1. Hàm băm là gì?

Hàm băm ánh xạ một đầu vào có thể có độ dài bất kỳ sang một đầu ra trong một miền giá trị cố định. Với **hàm băm mật mã (cryptographic hash function)** như SHA-256, đầu ra thường gọi là **digest**; SHA-256 cho ra 256 bit = 32 byte, bất kể đầu vào dài một ký tự hay nhiều gigabyte.

~~~python
import hashlib

data = "Khoa học máy tính".encode("utf-8")
digest = hashlib.sha256(data).hexdigest()
print(digest)  # 64 chữ số hex biểu diễn 32 byte digest.

assert hashlib.sha256(data).digest() == hashlib.sha256(data).digest()
assert hashlib.sha256(data).digest() != hashlib.sha256(
    "Khoa học máy tính!".encode("utf-8")
).digest()
~~~

Hàm băm là **xác định**: cùng một dãy byte cho cùng digest, nếu cùng thuật toán. Đổi một byte có thể tạo digest rất khác, nhưng không nên định nghĩa tính an toàn chỉ bằng việc “nhìn thấy digest thay đổi mạnh”. Muốn băm cùng một ý nghĩa dữ liệu một cách nhất quán, phải chuẩn hóa và tuần tự hóa đầu vào theo cùng quy tắc; JSON có thứ tự trường hoặc khoảng trắng khác nhau có thể tạo digest khác dù dữ liệu ứng dụng tương đương.

### 6.2. Băm dùng trong bảng tra cứu khác băm mật mã

**Hash table** dùng hàm băm để đưa khóa vào vị trí lưu trữ, nhờ đó tra cứu/chèn/xóa có thể nhanh trung bình. Điều quan trọng là phân bố khóa, xử lý va chạm và hiệu suất. Hàm băm tra cứu không bắt buộc phải có các tính chất bảo mật mạnh.

**Hàm băm mật mã** được thiết kế để khó tìm đầu vào tương ứng digest đã biết hoặc khó tìm hai đầu vào tạo cùng digest, theo mức độ an toàn và giả định cụ thể:

- **Kháng tiền ảnh (preimage resistance):** khó tìm x khi chỉ biết h(x) = y.
- **Kháng tiền ảnh thứ hai (second-preimage resistance):** khi đã biết x, khó tìm x′ khác x nhưng có cùng digest.
- **Kháng va chạm (collision resistance):** khó tìm bất kỳ hai đầu vào khác nhau x và x′ có cùng digest.

Không có hàm băm đầu ra cố định nào bảo đảm **không bao giờ va chạm** khi miền đầu vào lớn hơn miền digest: theo nguyên lý chuồng bồ câu, va chạm **phải tồn tại**. Bảo mật dựa trên việc **khó tìm** va chạm, không dựa vào sự bất khả thi toán học của va chạm.

Với digest n bit được mô hình hóa như các giá trị phân bố ngẫu nhiên, tìm một đầu vào có digest cụ thể thường có chi phí cỡ **2^n** thử; tìm **bất kỳ cặp va chạm** thường có quy mô cỡ **2^(n/2)** theo hiệu ứng ngày sinh. Đây là trực giác lý tưởng, không phải bảo đảm thời gian chạy chính xác hay thay thế phân tích mật mã cho từng thuật toán.

### 6.3. Những ứng dụng phổ biến của hash

| Mục đích | Hash hỗ trợ ra sao? | Giới hạn cần nhớ |
| --- | --- | --- |
| Tra cứu nhanh | Xác định vị trí trong bảng băm | Va chạm phải được xử lý; không phải bằng chứng bảo mật |
| Phát hiện tệp đổi | So digest trước/sau | Cần tin vào digest tham chiếu và thuật toán |
| Định danh theo nội dung | Dùng digest làm mã nhận diện nội dung | Cùng byte cho cùng mã, khác byte không được bảo đảm tuyệt đối khác mã |
| Loại trùng dữ liệu | So sánh digest để tìm ứng viên trùng | Nếu đòi chắc chắn, có thể cần so byte gốc hoặc quy tắc tin cậy phù hợp |
| Cây Merkle | Băm các mảnh và băm lên theo cấu trúc cây | Cần gốc Merkle đáng tin; chỉ băm không chứng minh ai tạo dữ liệu |
| Chữ ký số | Thường ký giá trị dẫn xuất từ thông điệp theo sơ đồ ký | Bản thân SHA-256 không phải chữ ký |
| HMAC | Dùng hash kết hợp khóa bí mật để xác thực thông điệp | Khóa và giao thức phải được quản lý đúng |
| Mật khẩu | Dùng hàm băm mật khẩu chuyên dụng, có salt và chi phí tính toán cao | SHA-256 trực tiếp không phải cách lưu mật khẩu phù hợp |

### 6.4. Hash không tự bảo đảm nguồn gốc dữ liệu

Giả sử nhà cung cấp công bố digest SHA-256 của một tệp cài đặt. Sau khi tải tệp, người dùng tự tính SHA-256 và so với digest tham chiếu. Nếu trùng và thuật toán còn đủ an toàn trong mô hình đó, phép so sánh cho bằng chứng rất mạnh rằng dữ liệu cùng nội dung byte với bản tham chiếu.

Nhưng nếu kẻ tấn công có thể **thay cả tệp lẫn digest công bố**, việc so sánh vẫn cho kết quả trùng mà không phát hiện giả mạo. Muốn **xác thực nguồn**, cần kênh phát hành digest đáng tin, chữ ký số hoặc cơ chế có khóa. Hash bảo vệ **nhận biết nội dung**, còn niềm tin vào **ai công bố nội dung** phải đến từ một cơ chế khác.

### 6.5. Hash, checksum và CRC

**Checksum** đơn giản và **CRC** thường dùng để phát hiện thay đổi ngoài ý muốn khi truyền/lưu dữ liệu; chúng nhanh và rất hữu ích với lỗi ngẫu nhiên theo mô hình. Tuy nhiên, chúng **không được thiết kế để chống đối phương cố ý sửa dữ liệu**, vì người sửa có thể tính lại checksum/CRC.

Hàm băm mật mã như SHA-256 có tính kháng va chạm và tiền ảnh mạnh hơn, nhưng **hash không có khóa vẫn không tự xác thực người gửi**. Khi cần chống giả mạo có chủ đích, hãy dùng HMAC, AEAD hoặc chữ ký số theo đúng yêu cầu.

## 7. HMAC, chữ ký số và băm mật khẩu: cùng liên quan đến hash nhưng khác nhiệm vụ

### 7.1. HMAC xác thực thông điệp giữa các bên chia sẻ khóa

**HMAC (hash-based message authentication code)** kết hợp hàm băm mật mã với **khóa bí mật dùng chung** để tạo mã xác thực. Hai bên cùng giữ khóa có thể tạo và kiểm tra mã; người không giữ khóa không thể giả mạo mã hợp lệ một cách khả thi nếu hệ thống dùng thuật toán và khóa đúng.

~~~python
import hashlib
import hmac
import secrets

shared_key = secrets.token_bytes(32)
message = b"order=123&status=paid"

tag = hmac.new(shared_key, message, hashlib.sha256).digest()
valid = hmac.compare_digest(
    tag,
    hmac.new(shared_key, message, hashlib.sha256).digest()
)
assert valid
~~~

Hàm **compare_digest** dùng để tránh kiểu so sánh làm rò rỉ thông tin qua thời gian trong một số bối cảnh. HMAC bảo vệ **toàn vẹn và xác thực giữa bên biết cùng khóa**, nhưng **không mã hóa nội dung** và không giải quyết phân quyền, thứ tự, thời gian hoặc replay một cách tự động. Nếu cả hai phía giữ cùng khóa, bản thân mã HMAC cũng không cho phép một bên thứ ba xác định bên nào trong hai phía đã tạo mã.

**HMAC khác chữ ký số:** với chữ ký số, khóa ký riêng được giữ bí mật và khóa xác minh có thể công khai; người xác minh không cần giữ bí mật cho việc xác minh. Với HMAC, ai muốn xác minh thường phải có cùng bí mật, vì vậy mô hình phân phối và quy trách nhiệm khác nhau.

### 7.2. Vì sao không băm mật khẩu chỉ bằng SHA-256?

Một mật khẩu do người dùng chọn thường có **entropy thấp** so với khóa ngẫu nhiên 256 bit: đối phương có thể thử các chuỗi phổ biến và biến thể theo danh sách. SHA-256 được thiết kế chạy nhanh; vì thế tính SHA-256 trực tiếp cho mật khẩu khiến đối phương thử rất nhiều mật khẩu đoán trước với chi phí thấp, đặc biệt nếu cơ sở dữ liệu digest bị lộ.

Giải pháp là **password hashing / password-based key derivation** với các đặc điểm:

1. **Salt ngẫu nhiên riêng cho từng mật khẩu:** làm cho hai người có cùng mật khẩu không mặc nhiên có cùng bản ghi băm và cản việc tái sử dụng bảng tính sẵn.
2. **Chi phí tính toán có kiểm soát:** khiến mỗi lần đoán mật khẩu tốn tài nguyên hơn, không chỉ một lần chạy SHA-256 rất nhanh.
3. **Memory-hard khi có thể:** khiến việc thử lượng lớn mật khẩu trên phần cứng chuyên dụng tốn bộ nhớ/chi phí; ví dụ **Argon2id**.
4. **Tham số và định dạng bản ghi rõ ràng:** lưu salt, tham số phiên bản/chi phí và kết quả theo định dạng được thư viện hỗ trợ để có thể nâng cấp sau này.

Ví dụ sử dụng thư viện triển khai Argon2id ở cấp ứng dụng (API và cách cài đặt phụ thuộc thư viện):

~~~python
# Ví dụ với gói argon2-cffi (thư viện ngoài).
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

hasher = PasswordHasher()
stored = hasher.hash("a user-supplied password")

assert hasher.verify(stored, "a user-supplied password")
try:
    hasher.verify(stored, "wrong password")
except VerifyMismatchError:
    print("Mật khẩu không khớp")
~~~

Đây là ví dụ về **API so khớp**, không phải lời khuyên nhúng mật khẩu thật vào mã nguồn. Trong hệ thống thực, mật khẩu đến từ luồng đầu vào an toàn; cần áp dụng thư viện được duy trì, lựa chọn tham số phù hợp với thiết bị và tải đăng nhập, giới hạn tần suất thử, hỗ trợ đổi/khôi phục quyền truy cập, và tránh ghi mật khẩu ra log.

**Salt không phải khóa bí mật.** Nó thường được lưu công khai cùng bản ghi mật khẩu. Nó không tự làm một mật khẩu yếu trở thành mạnh; chức năng chính là phá sự giống nhau và giảm hiệu quả của việc tính trước các bảng dò. **Pepper**, nếu được dùng, là một bí mật bổ sung được quản lý riêng, khác salt; thiết kế dùng pepper cần tính đến quản lý và luân chuyển bí mật.

### 7.3. Băm mật khẩu không đồng nghĩa với mã hóa mật khẩu

Hệ thống đăng nhập thường cần **xác minh người dùng biết mật khẩu**, không cần đọc lại mật khẩu gốc. Do đó lưu giá trị password hash rồi chạy hàm verify là cách tiếp cận phù hợp. Nếu mã hóa mật khẩu để có thể giải mã hàng loạt, việc lộ khóa có thể làm lộ toàn bộ mật khẩu, tạo thêm rủi ro không cần thiết.

Có những bài toán cần lấy lại một bí mật để sử dụng (chẳng hạn thông tin kết nối dịch vụ do người dùng cung cấp). Khi đó hệ thống cần **mã hóa bí mật bằng khóa được bảo vệ**, kiểm soát truy cập và vòng đời khóa; không thể thay bằng hash vì hash không cho khôi phục đầu vào. Đây là khác biệt xuất phát từ **yêu cầu nghiệp vụ**.

## 8. Một luồng dữ liệu thực tế: từ đối tượng đến byte có bảo vệ

Xét hệ thống nhận một **phiếu yêu cầu hỗ trợ** gồm mã phiếu, tiêu đề và nội dung tiếng Việt. Máy chủ cần gửi bản ghi qua kênh truyền bảo mật, lưu dữ liệu và về sau kiểm tra nó không bị đổi ngoài ý muốn.

### 8.1. Các lớp có thể tổ chức như thế nào?

~~~mermaid
flowchart TD
    A["Đối tượng phiếu hỗ trợ"] --> B["Serialize JSON với schema đã định"]
    B --> C["Encode UTF-8"]
    C --> D["Tùy chọn: nén lossless khi an toàn và có ích"]
    D --> E["Mã hóa có xác thực AEAD"]
    E --> F["Lưu hoặc truyền bản mã + nonce + metadata"]
    F --> G["Verify tag, rồi decrypt"]
    G --> H["Tùy chọn: giải nén có giới hạn"]
    H --> I["Decode UTF-8, parse JSON, kiểm tra schema"]
~~~

Một quy trình như vậy cần **thiết kế định dạng gói**. Bên nhận phải biết phiên bản, thuật toán đã chọn, có nén hay không, cách xác định nonce và AAD, độ dài tối đa, nơi tìm khóa phù hợp, và cách từ chối dữ liệu không hợp lệ. Metadata nhạy cảm cần được mã hóa nếu không muốn bị quan sát; metadata để công khai mà ảnh hưởng ngữ nghĩa thì nên **xác thực bằng AAD hoặc cơ chế giao thức**.

Một nguyên tắc quan trọng: **không xử lý nội dung đã giải mã trước khi xác thực bản mã hoàn chỉnh** khi dùng AEAD. Phải kiểm tra thẻ xác thực và xử lý lỗi trả về của thư viện; mọi dữ liệu sinh ra từ nguồn bên ngoài vẫn cần kiểm tra theo schema và quy tắc nghiệp vụ sau khi giải mã.

### 8.2. Ví dụ minh họa encoding → compression → hash

Ví dụ dùng toàn thư viện chuẩn của Python. Đây là luồng **không có encryption**; hàm băm chỉ dùng kiểm tra byte đã lưu/nhận có giống nội dung tham chiếu đáng tin không:

~~~python
import base64
import gzip
import hashlib
import json

record = {"id": "T-100", "title": "Yêu cầu hỗ trợ", "closed": False}

# 1. Biến đối tượng thành văn bản JSON rồi mã hóa UTF-8.
json_text = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
plain_bytes = json_text.encode("utf-8")

# 2. Nén lossless.
packed = gzip.compress(plain_bytes, mtime=0)

# 3. Băm byte đã nén để nhận diện nội dung chính xác.
digest = hashlib.sha256(packed).hexdigest()

# 4. Chuyển byte nén thành Base64 để demo đi qua kênh văn bản.
transport_text = base64.b64encode(packed).decode("ascii")

# 5. Đảo ngược tại nơi nhận.
received_packed = base64.b64decode(transport_text)
assert hashlib.sha256(received_packed).hexdigest() == digest
received_bytes = gzip.decompress(received_packed)
restored = json.loads(received_bytes.decode("utf-8"))
assert restored == record
~~~

Nhìn vào các biến để phân biệt lớp: **record** là đối tượng có nghĩa, **plain_bytes** là biểu diễn UTF-8, **packed** là biểu diễn nén, **digest** là dấu tóm lược 256 bit được hiển thị dạng hex, còn **transport_text** là bản Base64. Mỗi phép biến đổi có vai trò riêng.

Ví dụ này có giới hạn có chủ đích:

- Digest được tính từ byte đã nén, nên dùng để so **chính xác biểu diễn nén**. Hai cách nén khác nhau có thể khôi phục cùng văn bản nhưng sinh digest khác nhau.
- SHA-256 không có khóa nên chỉ so với digest **đến từ nguồn đáng tin**. Kẻ tấn công thay cả payload lẫn digest sẽ qua được kiểm tra này.
- Base64 không che nội dung; đối phương có thể decode và giải nén.
- Trong ứng dụng thật, nhận dữ liệu cần có giới hạn kích thước trước và sau giải nén để chống cạn tài nguyên.

### 8.3. Khi cần encryption, đặt nó ở đâu?

Nếu yêu cầu là bảo vệ phiếu hỗ trợ trong lúc lưu hoặc truyền, có thể thêm **AEAD sau bước nén (nếu đã kiểm tra nguy cơ kênh kề)** và trước bước đưa qua kênh truyền. Khi nhận, **xác thực và giải mã trước**, sau đó mới giải nén/parse.

Nếu dùng HTTPS từ trình duyệt tới máy chủ, TLS đã bảo vệ kênh đó với điều kiện chứng chỉ và cấu hình đúng; ứng dụng không nhất thiết phải tự triển khai AES trên nội dung HTTP. Ngược lại, khi yêu cầu **mã hóa tại nơi lưu trữ** hoặc **mã hóa đầu cuối** mà máy chủ trung gian không thể đọc bản rõ, cần xác định thêm ranh giới khóa và người có quyền giải mã. Không nên tự thiết kế giao thức mật mã khi một giao thức hoặc dịch vụ chuẩn đáp ứng yêu cầu.

## 9. Các tiêu chí lựa chọn theo bài toán và chi phí

### 9.1. Bắt đầu từ điều cần bảo đảm

| Nhu cầu | Cách tiếp cận phù hợp | Điều chưa được giải quyết chỉ bằng cách đó |
| --- | --- | --- |
| Gửi tiếng Việt đúng giữa hai hệ thống | Chuẩn hóa hợp lý, UTF-8, schema | Không bí mật, không chống giả mạo |
| Đưa byte vào trường chỉ chấp nhận chữ | Base64/Base64URL theo quy ước kênh | Không giảm kích thước, không mã hóa bảo mật |
| Tiết kiệm dung lượng bản sao hoặc truyền tải | Nén lossless phù hợp dữ liệu | Không bảo vệ bí mật hay xác thực nguồn |
| Giảm kích thước ảnh/video với chất lượng chấp nhận được | Nén lossy, kiểm tra chất lượng | Không thể phục hồi toàn bộ thông tin đã bỏ |
| Giữ nội dung bí mật và phát hiện sửa bản mã | AEAD với khóa/nonce đúng | Không tự xác thực nghiệp vụ hoặc ngăn replay |
| Xác định tệp có cùng byte với bản tham chiếu | SHA-256 với digest tham chiếu đáng tin | Không chứng minh nguồn gốc nếu digest bị thay |
| Xác thực thông điệp giữa hai bên chia sẻ bí mật | HMAC | Không che nội dung, không cho bên thứ ba quy người ký |
| Chứng minh thông điệp được ký bằng khóa riêng tương ứng | Chữ ký số và khóa công khai được xác thực | Không giấu thông điệp |
| Kiểm tra mật khẩu người dùng mà không cần khôi phục | Argon2id hoặc cơ chế băm mật khẩu chuyên dụng | Không thay thế chính sách đăng nhập và giới hạn thử |
| Tra cứu khóa nhanh trong bộ nhớ | Hash table | Không có bảo đảm mật mã chỉ vì dùng hàm băm |

### 9.2. Mã hóa biểu diễn không phải “bảo mật bằng khó đọc”

Có những cách biến đổi khiến dữ liệu trông khó đọc: Base64, hex, escape Unicode, đổi thứ tự byte, thay tên trường hoặc nén rồi đổi phần mở rộng. Chúng **không cung cấp bí mật theo mô hình mật mã**, vì quy tắc giải ngược được công khai và không có khóa bảo vệ. “Bảo mật nhờ người khác không biết cách mình biến đổi dữ liệu” dễ thất bại khi phần mềm, định dạng hoặc lưu lượng bị quan sát.

Để có bí mật thực sự, cần cơ chế encryption hiện đại, thuật toán và giao thức được phân tích công khai, cùng **khóa được bảo vệ**. Việc công khai cách thuật toán hoạt động là bình thường trong thiết kế mật mã tốt; điều cần giữ bí mật là khóa và những thông tin mà mô hình yêu cầu.

### 9.3. Ước lượng chi phí xử lý

Đối với một thông điệp n byte, các thao tác **đọc/ghi tuần tự, băm hoặc biến đổi toàn bộ dữ liệu** thường cần thời gian ít nhất tỷ lệ với n để xử lý hết byte; thuật toán cụ thể có chi phí phụ thuộc định dạng và cài đặt. Tính SHA-256 trên tệp lớn có thể xử lý theo các khối, chỉ cần bộ nhớ đệm tương đối nhỏ thay vì tải toàn tệp.

Nén thường đòi nhiều CPU hơn việc chỉ truyền byte đã có, nhưng có thể giảm thời gian tổng thể trên kết nối chậm. Với đường truyền nhanh và CPU bận, nén mức cao có thể làm chậm toàn hệ thống. Một lựa chọn hợp lý cần đo cả **tổng thời gian xử lý, thời gian truyền, dung lượng, mức tiêu thụ bộ nhớ và độ trễ**; chỉ đo kích thước file sau nén là chưa đủ.

Với encryption, điều quan trọng không chỉ là tốc độ AES/ChaCha mà còn là **nonce, khóa, định dạng gói, xử lý lỗi, xác thực và việc mất khóa**. Một triển khai rất nhanh nhưng tái sử dụng nonce hoặc ghi khóa ra log không phải một triển khai tốt.

## 10. Ứng dụng vào hệ điều hành, mạng và cơ sở dữ liệu

### 10.1. Khi truy cập một trang web

Giả sử trình duyệt gửi một yêu cầu HTTPS tới máy chủ và nhận về JSON:

1. **Ứng dụng:** máy chủ xây đối tượng, tuần tự hóa thành văn bản JSON theo schema.
2. **Biểu diễn:** byte của JSON thường được gửi với mã hóa UTF-8 theo quy ước định dạng/giao thức.
3. **Nén (nếu áp dụng):** máy chủ có thể gửi nội dung được nén, ví dụ qua cơ chế **Content-Encoding** khi hai phía hỗ trợ và việc nén phù hợp.
4. **Bảo vệ truyền tải:** TLS bảo vệ dữ liệu ứng dụng qua kết nối HTTPS. Trong đường đi đó, các thiết bị trung gian không có quyền giải mã không đọc được nội dung ứng dụng, nhưng một số thông tin về kết nối có thể vẫn quan sát được.
5. **Đầu nhận:** trình duyệt/giao thức giải mã bảo mật, xử lý nội dung nén theo quy định, sau đó phân tích JSON và kiểm tra dữ liệu ứng dụng.

**Content-Type** cho biết loại nội dung, còn **Content-Encoding** cho biết mã hóa nội dung ở tầng HTTP như gzip hoặc br; hai khái niệm khác nhau. Không nên suy ra loại tệp từ phần mở rộng hoặc nhãn do người gửi cung cấp mà bỏ qua kiểm tra dữ liệu thật.

### 10.2. Khi lưu dữ liệu vào cơ sở dữ liệu

Một chuỗi có dấu có thể được biểu diễn bằng Unicode ở ngôn ngữ lập trình và được cơ sở dữ liệu lưu theo encoding/collation do hệ thống định nghĩa. **Collation** ảnh hưởng cách so sánh và sắp xếp chuỗi; nó khác với quy tắc chuyển ký tự thành byte.

Nếu băm nội dung để nhận biết dữ liệu trùng, cần quyết định **băm byte gốc**, **băm chuỗi đã chuẩn hóa** hay **băm biểu diễn chuẩn của đối tượng**. Ba lựa chọn trả lời ba câu hỏi khác nhau:

- Băm byte gốc: hai tệp giống hệt ở mức byte?
- Băm văn bản chuẩn hóa: hai chuỗi tương đương theo một quy tắc Unicode cụ thể?
- Băm đối tượng đã tuần tự hóa theo một quy tắc xác định: hai giá trị có cùng biểu diễn chuẩn?

Nếu muốn dùng digest làm khóa xác thực hoặc chữ ký, không thể tùy tiện thay đổi quy tắc chuẩn hóa giữa phía gửi và phía nhận. Khi hai bên tính hash trên byte khác nhau, xác thực sẽ thất bại dù đối tượng hiển thị giống nhau.

### 10.3. Khi tải tệp và kiểm tra nguồn phát hành

Một hệ thống phân phối tệp có thể công bố **tệp**, **digest SHA-256**, **chữ ký số** và **khóa công khai/cơ chế xác thực khóa**. Quy trình phía nhận có thể là:

~~~mermaid
flowchart TD
    A["Tải tệp và thông tin đi kèm"] --> B["Tính SHA-256 từ byte tệp"]
    B --> C{"Trùng digest tham chiếu?"}
    C -->|"Không"| D["Dữ liệu không trùng: từ chối"]
    C -->|"Có"| E["Xác minh chữ ký hoặc nguồn digest đáng tin"]
    E --> F{"Xác minh hợp lệ?"}
    F -->|"Không"| G["Không tin cậy nguồn"]
    F -->|"Có"| H["Có cơ sở tin vào nội dung đã công bố"]
~~~

Nếu chữ ký số được ký trên một **manifest** chứa tên tệp, kích thước và digest thì cần kiểm tra đúng manifest và ràng buộc tên/tệp tương ứng. Nếu chỉ có digest trên chính trang tải xuống không được xác thực, kẻ tấn công điều khiển trang có thể sửa cả digest lẫn tệp. Cũng phải nhớ: một tệp có nguồn gốc xác thực không tự bảo đảm tệp đó **an toàn về chức năng**; đó là vấn đề kiểm định phần mềm khác.

### 10.4. Khi sao lưu và khôi phục

Sao lưu có thể kết hợp:

- **Nén lossless** để giảm không gian lưu.
- **Mã hóa có xác thực** để giữ dữ liệu riêng tư và phát hiện thay đổi trái phép.
- **Digest hoặc cây Merkle** để phát hiện các khối khác bản tham chiếu đáng tin và hỗ trợ xác định dữ liệu.
- **Phiên bản định dạng và kiểm tra khôi phục** để bảo đảm công cụ giải nén/giải mã còn hiểu tệp.

Tính toàn vẹn của một bản sao lưu chỉ có ý nghĩa nếu **khôi phục được dữ liệu đúng và đầy đủ**. Một file nén có kích thước nhỏ, một digest khớp hay bản mã được lưu thành công đều chưa thay thế việc thử khôi phục có kiểm soát. Lưu khóa giải mã ở nơi duy nhất bị mất cùng dữ liệu có thể khiến mọi bản sao lưu trở nên vô dụng.

## 11. Một quy trình chọn phương pháp và ghi đặc tả

Đối với dữ liệu cần lưu/truyền, có thể viết đặc tả ngắn theo mẫu:

| Câu hỏi | Nội dung cần quyết định |
| --- | --- |
| Thông tin gốc là gì? | Chuỗi, số, bản ghi, ảnh, âm thanh, khóa, mật khẩu... |
| Cần khôi phục đến mức nào? | Từng byte gốc, cùng giá trị ngữ nghĩa, hay cho phép suy hao |
| Hai bên hiểu nhau bằng gì? | Encoding, schema, phiên bản và quy tắc tuần tự hóa |
| Chi phí tài nguyên có giới hạn nào? | Kích thước, độ trễ, CPU, RAM, số lần truy cập đĩa/mạng |
| Ai có thể đọc/sửa dữ liệu? | Mô hình đe dọa, quyền truy cập và yêu cầu bí mật |
| Bảo vệ những thuộc tính nào? | Bí mật, toàn vẹn, xác thực nguồn, chống phát lại |
| Khóa được cấp và luân chuyển thế nào? | Kho bí mật, vòng đời khóa, thu hồi và khôi phục |
| Phát hiện dữ liệu đổi bằng gì? | Digest tham chiếu, HMAC, AEAD, chữ ký số |
| Lỗi được xử lý ra sao? | Decode sai, giải nén quá lớn, tag không hợp lệ, phiên bản không hỗ trợ |

Ví dụ đặc tả cho một **tệp nhật ký nội bộ**:

> Tệp nhật ký được tạo bằng UTF-8, gồm những dòng JSON có schema phiên bản 1. Dữ liệu phải được khôi phục nguyên byte, không được dùng nén có mất dữ liệu. Bản lưu trữ được nén lossless khi có lợi, sau đó bảo vệ bằng cơ chế mã hóa có xác thực do hệ thống quản lý khóa cung cấp. Khối khôi phục phải được kiểm tra xác thực, giới hạn kích thước giải nén, sau đó kiểm tra UTF-8 và schema. Khóa truy cập chỉ cấp cho dịch vụ có quyền; mọi lỗi giải mã hoặc schema đều được ghi nhận theo chính sách, không để lộ bí mật vào log.

Đặc tả kiểu này không cần tự mô tả từng phép toán mật mã nội bộ của thư viện. Nó cần nêu **đầu vào/đầu ra, điều kiện đúng, ranh giới tin cậy, khả năng khôi phục và hành vi khi lỗi**. Đây là cách nối bài học “Thông tin và biểu diễn” với tư duy tính toán và thiết kế chương trình.

## 12. Bài thực hành: tự quan sát bốn phép biến đổi

### Bài 1 — Encoding và kích thước

Viết chương trình nhận ba chuỗi “ABC”, “Chào” và một chuỗi có ký tự kết hợp dấu. Với mỗi chuỗi, in:

1. Số phần tử trong chuỗi Python.
2. Số byte UTF-8.
3. Biểu diễn byte dạng hex.
4. Chuỗi Base64.
5. Kết quả decode và phép kiểm tra bằng chuỗi gốc.

**Câu hỏi:** tại sao số byte UTF-8 và số phần tử trong chuỗi có thể khác nhau? Tại sao Base64 dài hơn dữ liệu byte gốc? Hai chuỗi nhìn giống nhau có chắc cho cùng digest không?

### Bài 2 — Lossless, lossy và dữ liệu khó nén

Tạo ba bộ dữ liệu: một đoạn văn lặp lại nhiều lần, một chuỗi byte sinh ngẫu nhiên, và một tệp ảnh JPEG đã có sẵn. Dùng công cụ nén lossless phù hợp để đo kích thước trước/sau; với văn bản, kiểm tra byte sau giải nén bằng byte trước nén.

**Câu hỏi:** dữ liệu nào nén tốt hơn và vì sao? Với byte ngẫu nhiên, vì sao kích thước có thể tăng? Nếu chuyển ảnh JPEG sang một định dạng không mất dữ liệu, điều đó có khôi phục chi tiết từng bị JPEG loại bỏ không?

**Tiêu chí hoàn thành:** có bảng số đo, nhận xét về mức nén và xác nhận tính toàn vẹn sau giải nén. Không kết luận bằng một tệp đại diện cho mọi loại dữ liệu.

### Bài 3 — Hash của cùng nội dung và biểu diễn khác nhau

Tạo hai đối tượng JSON có cùng trường và giá trị nhưng thứ tự trường khác nhau. Dùng cách tuần tự hóa mặc định để tính SHA-256 trên byte UTF-8 của mỗi bản; sau đó áp dụng **một quy tắc tuần tự hóa chuẩn thống nhất** (chẳng hạn sắp khóa và quy tắc dấu phân cách xác định trong phạm vi bài thực hành).

**Câu hỏi:** khi nào digest trùng? Vì sao không thể lấy một digest của bất kỳ chuỗi JSON nào làm “định danh nội dung ngữ nghĩa” nếu chưa thống nhất quy tắc chuẩn hóa? Một quy tắc sắp khóa đơn giản đã đủ là chuẩn canonical JSON cho mọi kiểu số và Unicode chưa?

**Gợi ý:** sắp khóa và bỏ khoảng trắng có thể giải quyết **một số** khác biệt ở phạm vi bài tập, nhưng việc tạo biểu diễn JSON chuẩn trong hệ thống đa ngôn ngữ có nhiều chi tiết về kiểu số, Unicode và quy tắc chuẩn hóa hơn; phải chọn tiêu chuẩn phù hợp nếu dùng cho chữ ký.

### Bài 4 — Hash và tính tin cậy của nguồn tham chiếu

Giả lập việc tải xuống tệp cùng digest tham chiếu.

1. Tính SHA-256 trước khi sửa dữ liệu.
2. Thay một byte và kiểm tra digest mới.
3. Giả sử người tấn công được sửa cả tệp lẫn digest tham chiếu: phép so có phát hiện được không?
4. Đề xuất một kênh đáng tin hoặc chữ ký số để bảo vệ digest tham chiếu.

**Tiêu chí hoàn thành:** phân biệt được **kiểm tra cùng byte** với **xác minh ai công bố tệp**. Không được kết luận “có hash là an toàn tuyệt đối”.

### Bài 5 — Mục tiêu bí mật, toàn vẹn và chống replay

Giả sử hệ thống nhận yêu cầu thanh toán từ máy khách. Đề xuất cơ chế cho các yêu cầu:

- Không để người trung gian đọc nội dung trên đường truyền.
- Phát hiện bản tin bị sửa trái phép.
- Biết người gửi đã được xác thực và có quyền thực hiện nghiệp vụ.
- Không ghi nhận hai giao dịch nếu cùng yêu cầu được gửi lại do mất phản hồi.

**Gợi ý:** HTTPS/TLS hỗ trợ bảo vệ kênh; xác thực người dùng và phân quyền là lớp ứng dụng; idempotency key, giao dịch và ràng buộc dữ liệu bảo vệ khỏi tạo bản ghi trùng. Chỉ dùng AES, Base64 hay SHA-256 không đủ đáp ứng tất cả.

## 13. Câu hỏi tự kiểm tra và đáp án giải thích

**1. Một chuỗi được Base64 rồi gửi qua email. Nó đã được bảo mật chưa?**  
Chưa. Base64 là encoding có thể giải ngược công khai. Nếu nội dung cần bí mật, dùng encryption đúng yêu cầu và quản lý khóa.

**2. Tại sao gzip không thể luôn làm mọi tệp ngắn đi?**  
Vì với ánh xạ giải nén không mất dữ liệu, số biểu diễn ngắn hơn n bit không đủ chứa mọi dãy n bit. Thêm metadata còn có thể khiến một số dữ liệu dài hơn.

**3. ZIP có nhất thiết là mã hóa bảo mật không?**  
Không. ZIP là một định dạng chứa/lưu trữ có thể dùng nén; một số cách tạo ZIP có hỗ trợ encryption tùy định dạng và tùy chọn. Phải biết **cơ chế mã hóa nào thực sự được bật** và độ an toàn của cơ chế đó.

**4. JPEG và PNG có thể khôi phục đúng ảnh đầu vào ở mức nào?**  
JPEG phổ biến là nén có mất dữ liệu, nên thường không khôi phục chính xác pixel trước nén. PNG thông thường lưu pixel không mất dữ liệu so với dữ liệu pixel được đưa vào bộ mã hóa; nhưng không khôi phục các bước chỉnh sửa/chuyển đổi màu đã mất trước đó.

**5. Tại sao không nên nén bản mã sau AES-GCM?**  
Bản mã mật mã tốt không có quy luật lặp hữu ích cho bộ nén thông thường; nén thêm khó tiết kiệm dung lượng và có thể phát sinh overhead. Việc nén trước encryption phải xem xét rò rỉ độ dài đối với dữ liệu nhạy cảm.

**6. Một giá trị SHA-256 có cho biết tệp đến từ nhà phát hành nào không?**  
Không tự nó. Nó tóm lược nội dung byte; muốn tin nguồn phải có digest tham chiếu qua kênh đáng tin hoặc chữ ký số/khóa công khai được xác thực.

**7. Hash có thể giải ngược như Base64 không?**  
Không có phép giải hash tổng quát để khôi phục duy nhất dữ liệu, vì nhiều đầu vào phải chia sẻ cùng digest có độ dài cố định. Với dữ liệu yếu như mật khẩu phổ biến, đối phương vẫn có thể **đoán và băm thử**, nên cần thuật toán băm mật khẩu chuyên dụng.

**8. Vì sao SHA-256 trực tiếp chưa đủ cho lưu mật khẩu?**  
Nó chạy nhanh, thuận tiện cho tấn công đoán mật khẩu hàng loạt. Cần salt riêng và thuật toán chi phí cao/memory-hard như Argon2id theo cấu hình phù hợp.

**9. HMAC và chữ ký số khác gì nhau?**  
HMAC yêu cầu bí mật chia sẻ để tạo và kiểm tra mã; chữ ký số dùng khóa riêng để ký và khóa công khai để xác minh. Cả hai không giấu nội dung như encryption.

**10. Có thể dùng nonce AES-GCM giống nhau khi mã hóa hai bản tin dưới cùng khóa không?**  
Không. Việc tái sử dụng nonce với cùng khóa có thể phá bảo mật nghiêm trọng. Nonce thường công khai nhưng phải tuân thủ yêu cầu về tính duy nhất/quy tắc sinh.

**11. Cùng một bản ghi JSON, vì sao hai digest có thể khác?**  
Vì hash xử lý byte. Thứ tự trường, khoảng trắng, dạng biểu diễn số, Unicode và encoding có thể làm byte khác nhau; muốn so ở mức giá trị cần một quy tắc tuần tự hóa chuẩn chung.

**12. Một yêu cầu HTTP đã được bảo vệ bằng TLS thì máy chủ có tự động biết người dùng được phép chuyển tiền không?**  
Không. TLS có thể xác thực máy chủ và bảo vệ kênh theo cấu hình; xác thực người dùng, kiểm tra quyền và điều kiện nghiệp vụ vẫn phải thực hiện ở tầng ứng dụng.

## 14. Những lỗi thiết kế thường gặp và cách sửa

| Lỗi | Vì sao sai? | Cách xử lý phù hợp |
| --- | --- | --- |
| Base64 thông tin nhạy cảm rồi coi là bí mật | Không có khóa; ai cũng decode được | Encryption hiện đại và quản lý khóa |
| Hash dữ liệu rồi cho rằng không ai sửa được | Đối phương có thể thay cả dữ liệu lẫn hash | HMAC/AEAD/chữ ký hoặc nguồn digest đáng tin |
| Tự dùng XOR với khóa lặp để “mã hóa” | Có thể lộ cấu trúc và không có bảo đảm mật mã hiện đại | Dùng AEAD từ thư viện được kiểm định |
| Dùng AES-GCM với nonce tái sử dụng dưới một khóa | Có thể phá bí mật và toàn vẹn | Thiết kế nonce duy nhất và giới hạn khóa |
| SHA-256 mật khẩu không salt | Dễ đối chiếu tài khoản cùng mật khẩu và thử từ điển | Argon2id/scrypt/PBKDF2 phù hợp, salt riêng |
| Tin checksum/CRC chống sửa có chủ đích | CRC không có khóa và dễ tính lại | MAC, AEAD hoặc chữ ký số |
| Nén trước encryption mà bỏ qua rò rỉ độ dài | Có thể tạo kênh kề cho bí mật | Xem lại mô hình đe dọa, tắt/tách nén khi cần |
| Giải nén đầu vào không giới hạn | Dữ liệu nhỏ có thể nở rất lớn | Giới hạn đầu ra, độ sâu, CPU, thời gian |
| Giải mã dữ liệu rồi dùng ngay không kiểm tra | Encoding hợp lệ không bảo đảm nghiệp vụ hợp lệ | Parse và validate schema, phân quyền |
| Mất khóa mã hóa sao lưu | Có dữ liệu nhưng không thể khôi phục | Quy trình dự phòng, luân chuyển và phục hồi khóa |
| Dùng MD5/SHA-1 để chống đối phương tạo va chạm | Các thuật toán này không còn phù hợp với mục tiêu kháng va chạm hiện đại | Chọn hàm băm mật mã còn được chấp nhận như SHA-256 |

## 15. Kết luận: bốn câu hỏi giúp chọn đúng công cụ

Khi thiết kế xử lý thông tin, hãy tự hỏi:

1. **Hai hệ thống cần hiểu dữ liệu giống nhau như thế nào?** → Chọn biểu diễn, encoding, schema và quy tắc decode.
2. **Có thể giảm dung lượng mà vẫn giữ chất lượng cần thiết không?** → Chọn nén lossless hoặc lossy, đo tỷ lệ nén và chi phí; kiểm soát trường hợp giải nén nguy hiểm.
3. **Ai được phép xem hoặc sửa thông tin?** → Chọn encryption có xác thực, quản lý khóa và mô hình xác thực/phân quyền phù hợp.
4. **Làm sao nhận biết nội dung và kiểm tra sự thay đổi hoặc nguồn gốc?** → Dùng hash, HMAC, chữ ký số hoặc cơ chế xác thực khác tùy yêu cầu; không đồng nhất các mục tiêu.

Bốn nhóm kỹ thuật này cùng xuất hiện trong dữ liệu trên đĩa, API, trình duyệt, cơ sở dữ liệu, ứng dụng phân tán và hệ thống an toàn thông tin. Hiểu rõ **mỗi phép biến đổi giữ lại điều gì, bỏ đi điều gì, đòi hỏi giả định nào và kiểm tra đúng sai bằng cách nào** giúp người học xây dựng chương trình có dữ liệu chính xác, truyền tải hiệu quả và bảo vệ thông tin phù hợp với bài toán thực tế.
