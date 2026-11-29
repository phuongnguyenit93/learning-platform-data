# Unicode trong URL và tránh mã hóa hai lần

Một người dùng tìm kiếm cụm từ **cà phê & C#**. Nếu client nối trực tiếp chuỗi này vào URL:

~~~text
https://api.example.com/search?q=cà phê & C#
~~~

địa chỉ trông dễ đọc nhưng chưa được biểu diễn đúng theo cú pháp URI ASCII: ký tự Unicode và khoảng trắng cần được xử lý; dấu **&** có thể bị parser query coi là dấu phân cách tham số, còn dấu **#** mở fragment. Server có thể nhận từ khóa bị cắt. Ngược lại, nếu client **mã hóa hai lần (double-encoding)**, server có thể nhận chuỗi chứa **%C3%A0** như văn bản, thay vì nhận chữ **à**.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, liên hệ trực tiếp đến hành trình HTTP request-response, route, header, cache, redirect và các lỗi khi giao tiếp client-server. Trọng tâm là hiểu **Unicode, UTF-8, percent-encoding, Unicode normalization và quy tắc đúng một lớp mã hóa cho từng thành phần URL**.

Sau bài học, bạn có thể:

- Mô tả luồng **ký tự Unicode → byte UTF-8 → percent-encoding**.
- Phân biệt văn bản Unicode, **IRI**, URI và URL đã serialize trong request HTTP.
- Hiểu vì sao **Unicode normalization NFC/NFD** khác percent-encoding.
- Tách xử lý **hostname quốc tế hóa (IDNA)** khỏi Unicode ở path/query.
- Phát hiện double-encoding, double-decoding và nhận diện trường hợp mã hóa URI lồng nhau có chủ đích.
- Dùng Java **URI**, **URLEncoder**, **URLDecoder**, **Normalizer**, **IDN** để xử lý đúng lớp.
- Chẩn đoán lỗi URL Unicode ảnh hưởng routing, redirect, cache, chữ ký và response HTTP.

## 1. Unicode được hiển thị trong URL như thế nào?

Trình duyệt hiện đại có thể cho phép người dùng nhập và nhìn thấy địa chỉ chứa ký tự quốc tế hóa:

~~~text
https://example.com/tìm-kiếm?q=cà phê
~~~

Tuy nhiên, chuỗi hiển thị trên thanh địa chỉ, đối tượng URL trong bộ nhớ, raw HTTP request target và giá trị đã decode ở backend **không nhất thiết giống nhau từng ký tự**.

| Khái niệm | Vai trò |
|---|---|
| **Unicode** | Hệ thống ký tự và mã điểm dùng biểu diễn văn bản nhiều ngôn ngữ |
| **UTF-8** | Cách mã hóa ký tự Unicode thành dãy byte |
| **Percent-encoding** | Viết byte cần escape dưới dạng **%HH**, HH là hai chữ số hexadecimal |
| **IRI** | Internationalized Resource Identifier, cho phép biểu diễn nhiều ký tự Unicode |
| **URI** | Cú pháp định danh theo RFC 3986, dựa trên các ký tự ASCII hợp lệ |
| **URL của trình duyệt** | Được parse/serialize theo quy tắc web tương ứng, có thể hiển thị Unicode nhưng gửi dạng encoded |

Ví dụ:

~~~text
Dữ liệu người dùng:           cà phê
Byte UTF-8 được mã hóa:       c%C3%A0%20ph%C3%AA
Raw query của một URI HTTP:   q=c%C3%A0%20ph%C3%AA
URL đầy đủ:                  https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Nếu API dùng **application/x-www-form-urlencoded**, dấu cách cũng có thể được serialize dưới dạng **+**:

~~~text
q=c%C3%A0+ph%C3%AA
~~~

Nhưng dấu **+ không mặc nhiên là dấu cách** trong mọi URI; đó là quy ước của một loại form encoding.

## 2. Từ Unicode đến byte UTF-8 và percent escapes

Percent-encoding làm việc ở cấp **byte**, không phải cấp mã điểm Unicode. Ví dụ **cà phê**, giả sử ký tự **à** và **ê** được biểu diễn dưới dạng ký tự dựng sẵn:

| Ký tự | Byte UTF-8 (hex) | Biểu diễn trong URI |
|---|---|---|
| **c** | 63 | c |
| **à** | C3 A0 | **%C3%A0** |
| Dấu cách | 20 | **%20** |
| **p** | 70 | p |
| **h** | 68 | h |
| **ê** | C3 AA | **%C3%AA** |

Các chữ ASCII như c, p, h thuộc nhóm **unreserved**, nên có thể giữ nguyên. Mỗi byte cần percent-encode được viết bằng một escape **%HH**. Do đó **à** sử dụng **%C3%A0**, chứ không phải một escape mang bốn chữ số.

~~~text
Unicode            UTF-8 bytes           URI representation
à                  C3 A0                 %C3%A0
ê                  C3 AA                 %C3%AA
~~~

Một số ký tự thuộc hệ chữ khác:

| Văn bản | Byte UTF-8 | Percent-encoded |
|---|---|---|
| **é** (U+00E9) | C3 A9 | **%C3%A9** |
| **你** (U+4F60) | E4 BD A0 | **%E4%BD%A0** |
| **好** (U+597D) | E5 A5 BD | **%E5%A5%BD** |
| **😀** (U+1F600) | F0 9F 98 80 | **%F0%9F%98%80** |

Nếu từ khóa là **你好**, một raw query phù hợp là:

~~~text
q=%E4%BD%A0%E5%A5%BD
~~~

**Không encode Unicode code point theo kiểu %XXXX**. Cú pháp percent-encoding biểu diễn **byte** bằng **%HH**; Unicode trước hết phải được chuyển thành byte bằng charset đã thỏa thuận, thường là UTF-8 trong HTTP API hiện đại.

### Dấu % mở đầu một escape

~~~text
%20  -> byte 0x20, dấu cách
%23  -> byte 0x23, dấu #
%26  -> byte 0x26, dấu &
%2F  -> byte 0x2F, dấu /
%25  -> byte 0x25, dấu %
~~~

**%2f** và **%2F** biểu diễn cùng byte. Dùng hex viết hoa giúp nhất quán, nhưng dạng thường cũng hợp lệ. Các dạng **%ZZ**, **%G1**, **%2** hoặc dấu **%** lẻ không tạo thành percent escape hợp lệ.

Nếu dữ liệu cần truyền là **50%**, raw query value nên dùng **50%25**. Đây là cách biểu diễn, **không** phải mã hóa bảo mật.

## 3. Encode ký tự theo đúng thành phần của URL

Cú pháp URI phổ biến:

~~~text
scheme://authority/path?query#fragment
~~~

Nhóm **unreserved** theo RFC 3986:

~~~text
A-Z  a-z  0-9  -  .  _  ~
~~~

Nhóm **reserved** gồm:

~~~text
gen-delims: : / ? # [ ] @
sub-delims: ! $ & ' ( ) * + , ; =
~~~

**Reserved không có nghĩa mọi nơi đều phải encode.** Dấu **/** phân cách path segment nhưng có thể xuất hiện trong query theo cú pháp URI tổng quát. Dấu **?** mở query khi ở vị trí phân cách nhưng cũng có thể nằm trong query đã bắt đầu. Dấu **#** thô mở fragment.

| Dữ liệu cần truyền | Trong path segment | Trong query value dạng key=value | Cần chú ý |
|---|---|---|---|
| Dấu cách | **%20** | **%20** hoặc **+** trong form encoding | Không để dấu cách thô trong URI chuẩn |
| **#** | **%23** | **%23** | **#** thô mở fragment |
| **&** | Có thể xuất hiện trong path | Thường **%26** | Nhiều parser tách cặp bằng **&** |
| **=** | Có thể xuất hiện trong path | Thường **%3D** nếu là dữ liệu | Nhiều parser tách key/value bằng **=** |
| **/** | **%2F** khi muốn một segment và server hỗ trợ | Có thể giữ hoặc encode theo hợp đồng API | Slash thô tách path segments |
| **+** | Có thể xuất hiện trong path | **%2B** nếu form decoder cần dấu cộng thật | Dấu **+** thường thành dấu cách khi form decode |
| **%** | **%25** | **%25** | Tránh nhầm với mở đầu percent escape |

Ví dụ:

~~~text
/search?q=C#        -> Query q=C, dấu # bắt đầu fragment rỗng
/search?q=C%23      -> Query value chứa "C#"

/search?q=a&b       -> Có thể bị parser hiểu thành hai tham số
/search?q=a%26b     -> Query value "a&b" theo quy ước thích hợp
~~~

Việc **parse ranh giới URI** phải diễn ra trước khi decode dữ liệu. Không decode **%23** thành **#** rồi tìm fragment bằng cách tách chuỗi đã decode.

### Query không bắt buộc có dạng key=value

RFC 3986 chỉ định cú pháp URI; một query có thể là chuỗi không tuân theo quy ước key=value. Quy ước **&** ngăn cặp và **=** phân cách key/value là lựa chọn của nhiều API/framework.

~~~text
/search?debug
/search?q=
/search?tag=java&tag=http
~~~

Định dạng, ý nghĩa tham số trùng và giá trị rỗng do hợp đồng API quyết định, không phải percent-encoding.

## 4. IRI, URI và URL quốc tế hóa

Một địa chỉ dễ đọc có thể được hiển thị dưới dạng:

~~~text
https://example.com/bài-viết/cà-phê
~~~

Dạng ASCII percent-encoded của path có thể là:

~~~text
https://example.com/b%C3%A0i-vi%E1%BA%BFt/c%C3%A0-ph%C3%AA
~~~

Các dấu **/** phân cách path segment được giữ nguyên; dữ liệu Unicode trong mỗi segment được chuyển thành UTF-8 và percent-encode.

RFC 3987 mô tả **IRI** và cách ánh xạ IRI sang URI. Trình duyệt thường tuân theo **WHATWG URL Standard** với các quy tắc parsing/serialization dành cho web. Một URI parser tổng quát của Java và browser có thể khác nhau ở một số trường hợp biên như hostname IDN, dấu cách, ký tự không hợp lệ hoặc raw percent escapes.

### Unicode ở hostname khác Unicode ở path

~~~text
https://bücher.example/catalog
        ^^^^^^^^^^^^^^ hostname quốc tế hóa

https://example.com/sách
                    ^^^^ dữ liệu Unicode của path
~~~

Hostname quốc tế hóa thường cần **IDNA/Punycode** để có dạng nhãn ASCII cho DNS. Unicode trong path/query được chuyển thành byte UTF-8 rồi percent-encode. Dùng **URLEncoder** trên toàn bộ URI hoặc hostname không giải quyết đúng hai vấn đề này.

## 5. Unicode normalization: nhìn giống nhau nhưng byte khác

Unicode cho phép một số chuỗi có hình thức hiển thị tương đương nhưng gồm các code point khác nhau. Ví dụ chữ **é**:

~~~text
Dạng dựng sẵn:  U+00E9                 "é"
Dạng kết hợp:  U+0065 + U+0301        "e" + dấu sắc kết hợp
~~~

| Dạng Unicode | Byte UTF-8 | Percent-encoding |
|---|---|---|
| **é** dựng sẵn | C3 A9 | **%C3%A9** |
| **e** + dấu sắc kết hợp | 65 CC 81 | **e%CC%81** |

Hai cách có thể cùng hiển thị như **é**, nhưng nếu ứng dụng so sánh raw bytes để tra cứu tài nguyên, tạo chữ ký hoặc cache key, kết quả có thể khác.

**NFC** và **NFD** là các dạng **Unicode normalization**:

- **NFC:** chuẩn hóa theo dạng tổ hợp (composition) được Unicode quy định.
- **NFD:** chuẩn hóa theo dạng phân rã (decomposition) được Unicode quy định.

Unicode normalization **không phải percent-encoding**. Một luồng có chủ đích khi hệ thống lưu định danh dạng văn bản có thể là:

~~~text
Unicode text -> (Nếu hợp đồng yêu cầu) chuẩn hóa NFC
             -> UTF-8 bytes
             -> Percent-encode đúng thành phần URI
~~~

Không tự ý NFC mọi target URI trước khi xác minh chữ ký: một hệ thống có thể cố ý phân biệt các biểu diễn hoặc yêu cầu quy tắc canonicalization riêng.

### Java minh họa NFC/NFD

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String composed = "café";
        String decomposed = "cafe" + "\u0301";

        System.out.println(composed.equals(decomposed));
        // false

        String nfc = Normalizer.normalize(
            decomposed, Normalizer.Form.NFC
        );
        System.out.println(composed.equals(nfc));
        // true

        System.out.println(
            URLEncoder.encode(composed, StandardCharsets.UTF_8)
        );
        // caf%C3%A9

        System.out.println(
            URLEncoder.encode(decomposed, StandardCharsets.UTF_8)
        );
        // cafe%CC%81
    }
}
~~~

Ví dụ cho thấy **cùng nội dung hiển thị có thể tạo raw URI khác nhau** nếu chưa thống nhất normalization. Không suy ra mọi URL bắt buộc phải dùng NFC.

## 6. Double-encoding: nhận ra dấu %25

**Double-encoding** là việc mã hóa lại một chuỗi đã được percent-encode **như thể nó là dữ liệu chưa encode**, trong khi mục đích chỉ cần một lớp encoding.

~~~text
Dữ liệu gốc:            /
Encode lần thứ nhất:    %2F
Encode lần thứ hai:     %252F

Decode %252F một lần:   %2F
Decode %2F thêm lần:   /
~~~

Ở lần thứ hai, dấu **%** trong **%2F** được biểu diễn thành **%25**; chữ **2F** chỉ là các ký tự ASCII bình thường còn lại.

| Dữ liệu | Encode một lớp | Encode thêm một lớp | Decode dạng hai lớp một lần |
|---|---|---|---|
| Dấu cách | **%20** | **%2520** | **%20** |
| **#** | **%23** | **%2523** | **%23** |
| **/** | **%2F** | **%252F** | **%2F** |
| **&** | **%26** | **%2526** | **%26** |
| **à** | **%C3%A0** | **%25C3%25A0** | **%C3%A0** |

Nếu người dùng gửi **cà phê** nhưng server nhận chuỗi chữ **c%C3%A0+ph%C3%AA**, hãy kiểm tra cả client có encode thừa và server có giải mã value theo đúng quy ước hay không.

**Không kết luận “cứ thấy %25 là lỗi”**. Dữ liệu có thể thực sự chứa dấu phần trăm, hoặc một URI đã encode có thể được đặt làm **giá trị bên trong URI khác**. Khi đó nhiều lớp encoding là có chủ đích.

## 7. Double-encoding và double-decoding khác nhau

**Double-encoding** là mã hóa lặp khi xây đầu ra; **double-decoding** là giải mã lặp khi nhận đầu vào.

~~~text
Raw value:           %2523
Decode lần thứ nhất: %23
Decode lần thứ hai:  #
~~~

Nếu hợp đồng chỉ có **một lớp query value đã percent-encode**, decode thêm lần nữa có thể biến dữ liệu thành ký tự dành riêng mà các tầng khác diễn giải khác đi.

### Lỗi decode toàn query trước khi tách

Raw query:

~~~text
q=a%26b&lang=vi
~~~

Ý nghĩa theo query key=value là:

~~~text
q    = "a&b"
lang = "vi"
~~~

Nếu decode **cả raw query** trước:

~~~text
q=a&b&lang=vi
~~~

rồi mới tách theo dấu **&**, parser tự viết có thể hiểu sai dữ liệu của q thành dấu ngăn tham số.

**Trình tự xử lý hợp lý cho query dạng key=value:**

1. Parse URI để lấy **raw query**.
2. Tách theo ký tự **& thô** để lấy từng cặp.
3. Tách key/value theo dấu **= thô** theo hợp đồng.
4. Giải mã **từng key/value**, đúng charset và quy ước (ví dụ form decoding).
5. Giữ chính sách cho tham số lặp, rỗng hoặc thiếu dấu **=**.

Ưu tiên parser của framework có quy tắc rõ ràng thay vì tự decode và chia chuỗi nhiều lần.

### Mỗi lớp có ranh giới giải mã riêng

Không thể nói “mọi chuỗi trên thế giới phải decode đúng một lần”. URL lồng nhau hợp lệ có thể có nhiều lớp. Quy tắc đúng là:

> **Mỗi lớp biểu diễn được giải mã đúng một lần ở ranh giới đã được định nghĩa cho lớp đó; không decode liên tiếp chỉ vì đầu ra vẫn còn dấu phần trăm.**

## 8. Khi nào nhiều lớp mã hóa là hợp lệ?

Một ứng dụng cần tạo link đăng nhập với tham số **next**, trong đó next chứa nguyên một URL đích:

~~~text
URL đích:
https://example.com/books?q=C%23
~~~

Khi URL đích trở thành **một query value** của URL bên ngoài, cần escape các ký tự cấu trúc của URL bên trong để chúng không trở thành dấu phân cách của URL ngoài:

~~~text
URL đăng nhập:
https://app.example.com/login?next=https%3A%2F%2Fexample.com%2Fbooks%3Fq%3DC%2523
~~~

Ở đây **%2523** là có chủ đích:

~~~text
Trong URL đích:    q=C%23         (dữ liệu query là "C#")
Trong URL ngoài:   q%3DC%2523     (dấu % của URL trong được escape)
~~~

Giải mã **một lần giá trị next thuộc URL ngoài** sẽ cho:

~~~text
https://example.com/books?q=C%23
~~~

Sau đó, ứng dụng mới parse URL trong và xử lý query **q** của nó theo một lớp riêng. Điều này khác với vô tình encode một giá trị query hai lần bằng cùng encoder.

**Cảnh báo thiết kế:** URL đích trong tham số **next** có thể đến từ người dùng. Cần kiểm tra scheme, host, port, redirect và địa chỉ kết nối theo chính sách để tránh open redirect hoặc SSRF. Việc decode đúng không tự làm URL đích an toàn.

## 9. Unicode trong hostname: IDNA/Punycode

Tên miền quốc tế hóa có thể trông như:

~~~text
https://bücher.example/catalog
~~~

Để tra DNS, hostname thường cần chuyển sang nhãn ASCII theo quy tắc **IDNA**. Quy trình này khác với cách encode giá trị path/query bằng UTF-8 percent-encoding.

Java:

~~~java
import java.net.IDN;
import java.net.URI;

public class InternationalHostDemo {
    public static void main(String[] args) {
        String unicodeHost = "bücher.example";
        String asciiHost = IDN.toASCII(unicodeHost);
        URI uri = URI.create(
            "https://" + asciiHost + "/catalog"
        );

        System.out.println(asciiHost);
        System.out.println(uri.getHost());
    }
}
~~~

**URLEncoder không thay thế IDN.toASCII.** Mặt khác, thuật toán và chính sách IDN của một thư viện Java có thể không trùng hoàn toàn với trình duyệt hiện đại; hãy kiểm tra stack thực tế.

Unicode có những ký tự thuộc các bảng chữ khác nhau nhưng nhìn rất giống nhau. Không đánh giá hostname đáng tin chỉ bằng mắt nhìn; cần parse host, áp dụng chính sách IDNA, so sánh hostname chuẩn và kiểm tra chứng chỉ TLS theo host yêu cầu.

## 10. Java: raw URI, form encoding và nguyên nhân mã hóa lặp

Java cung cấp nhiều API, nhưng chúng không cùng chức năng:

| API | Nhiệm vụ | Không nên dùng như |
|---|---|---|
| **java.net.URI** | Parse/resolve URI, lấy raw và decoded components | Parser query tự động trả Map key/value |
| **java.net.URLEncoder** | Serialize dữ liệu theo **application/x-www-form-urlencoded** | Encoder của toàn URL hoặc mọi path segment |
| **java.net.URLDecoder** | Decode một form-encoded value | Decoder cho nguyên URL trước khi parse |
| **java.text.Normalizer** | Chuẩn hóa chuỗi Unicode (NFC/NFD...) | Bộ mã hóa URL |
| **java.net.IDN** | Chuyển đổi hostname quốc tế hóa | Bộ mã hóa path/query |
| **java.net.http.HttpClient** | Gửi HTTP request với URI, method, headers, body | Công cụ tự nhận ra dữ liệu query đã bị encode hai lần |

### 10.1. Phân biệt getRawQuery và getQuery

~~~java
import java.net.URI;

public class RawAndDecodedDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/search?q=c%C3%A0%20ph%C3%AA"
        );

        System.out.println(uri.getRawPath());
        // /search

        System.out.println(uri.getRawQuery());
        // q=c%C3%A0%20ph%C3%AA

        System.out.println(uri.getQuery());
        // q=cà phê
    }
}
~~~

**getRawQuery()** giữ percent escapes. **getQuery()** trả query đã giải mã theo quy tắc của Java URI, nhưng vẫn là **một chuỗi query**, không phải map tham số. Nếu raw query là **q=a%26b**, kết quả decoded query có thể là **q=a&b**; tách kết quả decoded theo dấu **&** sẽ nhầm dữ liệu thành dấu ngăn tham số.

Tương tự, **getRawPath()** giữ raw escapes trong path. **getPath()** có thể giải mã **%2F** thành **/**, khiến cấu trúc segment nhìn khác raw path. Với router hoặc chữ ký request, cần phân biệt hai lớp này.

### 10.2. URLEncoder dành cho dữ liệu form value

Ví dụ từ khóa người dùng:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class SingleEncodingDemo {
    public static void main(String[] args) {
        String keyword = "cà phê & C#";

        String encoded = URLEncoder.encode(
            keyword, StandardCharsets.UTF_8
        );
        URI target = URI.create(
            "https://api.example.com/search?q=" + encoded
        );

        System.out.println(encoded);
        // c%C3%A0+ph%C3%AA+%26+C%23

        System.out.println(target.getRawQuery());
        // q=c%C3%A0+ph%C3%AA+%26+C%23
    }
}
~~~

Trong form encoding, dấu cách thành **+**, **&** thành **%26**, **#** thành **%23**. Phương thức trên phù hợp khi query nhận form-style values; nếu API yêu cầu dấu cách dưới dạng **%20**, phải dùng builder/encoder đúng hợp đồng đó.

### 10.3. Lỗi khi encode giá trị đã encode

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class DoubleEncodingDemo {
    public static void main(String[] args) {
        String raw = "C#";

        String once = URLEncoder.encode(
            raw, StandardCharsets.UTF_8
        );
        String twice = URLEncoder.encode(
            once, StandardCharsets.UTF_8
        );

        System.out.println(once);  // C%23
        System.out.println(twice); // C%2523
    }
}
~~~

Nếu server kỳ vọng **C#** sau một lần form decoding, gửi **C%2523** khiến nó nhận **C%23**, tức ký tự phần trăm và các chữ số còn nguyên. Cách sửa là xác định đúng nơi tạo URI và bỏ thao tác encode thừa, không phải bật chế độ decode hai lần một cách tùy tiện ở backend.

### 10.4. Trộn encoded component với constructor nhận dữ liệu chưa encode

~~~java
import java.net.URI;

public class UriConstructionDemo {
    public static void main(String[] args) throws Exception {
        URI rawUri = URI.create(
            "https://example.com/files/a%2Fb"
        );

        URI constructed = new URI(
            "https",
            "example.com",
            "/files/a%2Fb",
            null,
            null
        );

        System.out.println(rawUri.getRawPath());
        // /files/a%2Fb

        System.out.println(constructed.getRawPath());
        // /files/a%252Fb
    }
}
~~~

Constructor thứ hai nhận path component để **quote** ký tự dành riêng khi cần; dấu **%** trong dữ liệu component bị quote thành **%25**. Khi đó **%2F đã có sẵn** bị biểu diễn thành **%252F**. Không đưa chuỗi đã percent-encode vào API vốn mong nhận dữ liệu raw.

Một quy ước đặt tên biến hữu ích:

~~~text
userInput       -> chuỗi Unicode ban đầu
normalizedInput -> dữ liệu sau Unicode normalization (nếu có)
encodedValue    -> dữ liệu được encode để đặt vào URI component
rawQuery        -> phần query trong URI chưa decode
decodedValue    -> giá trị ứng dụng sau decode đúng quy ước
~~~

Không dùng tất cả chúng với một tên biến chung **value** rồi encode lại không biết trạng thái.

### 10.5. URLDecoder dùng form decoding

~~~java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormDecodeDemo {
    public static void main(String[] args) {
        String encodedValue = "C%2B%2B+%26+Java";
        String value = URLDecoder.decode(
            encodedValue, StandardCharsets.UTF_8
        );

        System.out.println(value);
        // C++ & Java
    }
}
~~~

**URLDecoder** hiểu dấu **+** như dấu cách theo quy ước form. Nó không phải “decode toàn URL” tổng quát. Phải parse URI và xác định ranh giới raw key/value trước.

### 10.6. HTTP client không tự sửa URL đã encode sai

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

URI target = URI.create(
    "https://api.example.com/search?q=c%C3%A0%20ph%C3%AA"
);

HttpRequest request = HttpRequest.newBuilder(target)
    .header("Accept", "application/json")
    .GET()
    .build();

System.out.println(request.uri());
~~~

Đoạn code chỉ **tạo request object**, chưa gửi request. Khi gọi **HttpClient.send()**, thư viện gửi request theo URI và cấu hình client. Nó không thể suy ra từ **%25C3%25A0** rằng lập trình viên thực chất muốn **%C3%A0**.

## 11. JavaScript trên browser: URLSearchParams và encodeURIComponent

Trong ứng dụng web, hãy để API URL xử lý query value thay vì ghép chuỗi thô:

~~~javascript
const url = new URL("https://api.example.com/search");
url.searchParams.set("q", "cà phê & C#");
url.searchParams.set("lang", "vi");

console.log(url.toString());
// https://api.example.com/search?q=c%C3%A0+ph%C3%AA+%26+C%23&lang=vi
~~~

**URLSearchParams** thường serialize dấu cách thành **+** theo quy ước form encoding. Điều đó khác với:

~~~javascript
console.log(encodeURIComponent("C# & Java"));
// C%23%20%26%20Java
~~~

**encodeURIComponent()** thường dùng cho một đoạn dữ liệu cần encode, không phải toàn URL:

~~~text
Không nên:
encodeURIComponent("https://api.example.com/search?q=C#")

Vì nó còn encode các dấu phân cách : / ? = của URL.
~~~

Nếu URL đang mang chữ ký, thao tác chỉnh sửa bằng **URLSearchParams** có thể serialize lại query theo quy tắc khác với lúc ký. Hãy tuân theo định dạng canonical URL của API, không tự thay công cụ giữa lúc ký và lúc gửi.

## 12. Unicode và HTTP request-response

Xét URL:

~~~text
https://api.example.com:8443/search?q=c%C3%A0%20ph%C3%AA#results
~~~

Một HTTP/1.1 request trực tiếp origin server minh họa:

~~~http
GET /search?q=c%C3%A0%20ph%C3%AA HTTP/1.1
Host: api.example.com:8443
Accept: application/json
Accept-Language: vi
~~~

Quan sát:

- **Raw request target** chứa percent-encoded UTF-8 cho query value.
- Fragment **#results** không được đưa vào request target.
- **Accept** và **Accept-Language** liên quan lựa chọn representation, khác với encoding của URL.
- Dù là HTTPS, **percent-encoding vẫn cần đúng**; TLS bảo vệ đường truyền chứ không sửa ranh giới URI.

Với HTTP/2, thông tin đích tương ứng có thể nằm ở pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /search?q=c%C3%A0%20ph%C3%AA
accept: application/json
accept-language: vi
~~~

HTTP/3 giữ ngữ nghĩa target URI tương tự, dù truyền trên QUIC. Nếu raw query bị encode thừa thành **q=c%25C3%25A0**, việc đổi HTTP/1.1 sang HTTP/2 hoặc HTTP/3 không làm nó tự trở về **cà**.

### Percent-encoding, charset và Content-Encoding khác nhau

| Cơ chế | Tác dụng | Ví dụ |
|---|---|---|
| **Percent-encoding** | Biểu diễn byte trong URI | **%C3%A0**, **%23** |
| **Content-Type / charset** | Cho biết loại và cách hiểu representation/body | **application/json**, **text/plain; charset=utf-8** |
| **Content-Encoding** | Biến đổi representation, thường nén dữ liệu | **gzip**, **br** |
| **TLS (HTTPS)** | Bảo vệ dữ liệu truyền giữa các điểm kết thúc TLS | Kênh kết nối bảo mật |

Một URI percent-encoded Unicode vẫn có thể đi kèm request JSON body và response nén. Các cơ chế nằm ở những lớp khác nhau.

## 13. Unicode normalization, cache, redirect và chữ ký request

### 13.1. Cache key có thể phân biệt hai raw target URI

HTTP cache thông thường dựa vào **method và target URI** trong khóa chính; các header như **Vary** có thể phân biệt các biến thể.

~~~text
GET /search?q=caf%C3%A9
GET /search?q=cafe%CC%81
~~~

Hai chuỗi chứa cùng một chữ **é** về cách hiển thị thông thường nhưng raw target URI khác nhau do NFC/NFD. Ứng dụng có thể chuẩn hóa để hiểu như cùng từ khóa, nhưng không thể khẳng định mọi cache/proxy sẽ tự gộp các URI đó.

Nếu cache chuẩn hóa nhiều hơn backend, response có thể bị gộp không đúng. Nếu cache chuẩn hóa ít hơn backend, có thể tạo các entry trùng công dụng. Cần chính sách canonicalization phù hợp toàn hệ thống.

### 13.2. Redirect Location đã encode có thể bị encode lại

Ví dụ server trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /docs/c%C3%A0-ph%C3%AA
Content-Length: 0
~~~

Client nên parse/resolve Location như URI reference theo ngữ nghĩa HTTP. Nếu middleware nhầm nó là chuỗi path chưa encode rồi encode tiếp, **%C3%A0** có thể trở thành **%25C3%25A0** và request sau redirect đi tới một path khác.

### 13.3. Canonicalization trong API có ký request

Một API ký request có thể yêu cầu quy tắc byte/canonical URI cụ thể. Những cặp sau không nhất thiết cho cùng chữ ký:

~~~text
q=caf%C3%A9        so với q=cafe%CC%81
q=C%23             so với q=C%2523
q=java%20http      so với q=java+http
~~~

Khi ký request, hãy làm đúng tài liệu của API về normalization, charset, percent escapes, thứ tự query parameter và duplicate keys. **Không sort/re-encode query theo cảm tính sau khi đã ký**.

### 13.4. Content negotiation không xử lý thay Unicode encoding

~~~http
GET /articles?q=ti%E1%BA%BFng%20Vi%E1%BB%87t HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

Raw query truyền từ khóa. **Accept** và **Accept-Language** đề xuất định dạng/ngôn ngữ response. Server có thể xét cả URL và headers, nhưng Accept-Language không giúp khôi phục query đã double-encode.

## 14. Bảo mật: không dùng double-decoding như cách sửa tạm

Trong thực tế URL có thể đi qua:

~~~text
HTTP client -> CDN/reverse proxy -> API gateway -> framework -> ứng dụng
~~~

Nếu các tầng decode path/query không nhất quán, cùng một raw URI có thể bị diễn giải khác nhau.

~~~text
Raw path:      /files/a%2Fb
Decoded path:  /files/a/b
~~~

Một router coi **%2F** là dữ liệu của một segment có thể chọn route khác với router decode thành **/** trước khi định tuyến. Với **%252F**, decode lặp có thể tạo thêm biến đổi.

Những rủi ro cần tính đến:

- **Path traversal:** xử lý dot segments, encoded slash hoặc dữ liệu có nhiều lớp encoding không nhất quán với chính sách filesystem.
- **Authorization bypass:** gateway kiểm tra một raw path còn backend xử lý path sau decode khác.
- **Request signing mismatch:** client và server canonicalize Unicode hoặc percent-encoding theo cách khác nhau.
- **Open redirect / SSRF:** một URL ngoài được giải mã/resolve thành host, port hoặc IP không thuộc vùng được phép.
- **Logging confusion:** raw URI và decoded value bị ghi log như thể là một chuỗi, khiến khó kiểm tra và có thể làm lộ bí mật.

Các biện pháp thực hành:

1. Parse URL thành **scheme, authority, raw path, raw query** trước khi xử lý dữ liệu.
2. Thống nhất chính sách **normalize/decode** tại ranh giới rõ ràng; không decode lại tùy tiện.
3. Kiểm tra quyền đối với **đích thực sự được router/file server xử lý**.
4. Với URL do người dùng cung cấp, kiểm tra scheme/host/port, địa chỉ kết nối và từng redirect theo chính sách.
5. Dùng UTF-8 và Unicode normalization nhất quán khi đặc tả API yêu cầu.
6. Không để password hoặc access token trong URL chỉ vì nó đã được percent-encode.

**Percent-encoding không che giấu dữ liệu.** URL vẫn có thể bị ghi vào history, access log hoặc telemetry; chuyển bí mật từ query sang path không tự bảo vệ chúng.

## 15. Chẩn đoán lỗi Unicode và encode hai lần

Khi một endpoint trả **400 Bad Request**, **404 Not Found**, kết quả tìm kiếm sai dấu hoặc chữ ký không hợp lệ, hãy làm lần lượt:

1. Ghi lại **dữ liệu Unicode đầu vào** trong môi trường được phép, tránh ghi bí mật.
2. Parse **URL cuối cùng client tạo**: scheme, host, raw path, raw query, fragment.
3. Kiểm tra có chính sách **NFC/NFD** hay không, và client/server có làm nhất quán không.
4. So sánh **byte UTF-8** dự kiến với **percent escapes** thực tế.
5. Xác định encoder đang dùng: form encoder, URI constructor, URLSearchParams, encodeURIComponent hay builder của framework.
6. Kiểm tra **%25** có phải do encode lặp hay do URL lồng nhau có chủ đích.
7. Theo dõi **decode/normalize ở từng tầng** proxy, gateway, web server và application.
8. Nếu có redirect, kiểm tra từng **Location** đã resolve và raw URI của request tiếp theo.
9. Nếu có cache hoặc chữ ký, so sánh canonical target theo tài liệu dịch vụ.
10. Đọc status, headers và body để xác định lỗi ứng dụng; lỗi DNS, TCP/QUIC hoặc TLS có thể xảy ra trước khi có HTTP response.

### Bảng triệu chứng

| Triệu chứng | Giả thuyết đáng kiểm tra |
|---|---|
| Server nhận **caf%C3%A9** thay vì **café** | Encode hai lần hoặc decode chưa đúng value |
| Server nhận ký tự thay thế **�** | Byte/charset không tương thích hoặc UTF-8 không hợp lệ |
| **C++** bị biến thành chữ C kèm dấu cách | Dấu **+** thô bị form decoder hiểu là khoảng trắng |
| Query **q=a&b** tách thành nhiều tham số | Không encode **&** dữ liệu hoặc decode toàn query trước |
| URL file chứa slash sai route | Encoded slash **%2F** bị xử lý không thống nhất |
| 404 khi path có chữ tiếng Việt | URI khác dự kiến do normalization, encoding hoặc router |
| Redirect sinh nhiều **%25** | Location đã encoded bị quote lại |
| API báo chữ ký sai | Canonical query/URI, Unicode normalization hoặc encoding khác |
| Host Unicode không phân giải được | IDNA/DNS hoặc hostname, khác lỗi query encoding |
| HTTPS báo mismatch chứng chỉ | Tên host và cấu hình TLS, không thể sửa bằng URLEncoder |

### Minh họa curl

~~~bash
curl -v 'https://example.com/search?q=c%C3%A0%20ph%C3%AA'
curl -v 'https://example.com/search?q=c%25C3%25A0%2520ph%25C3%25AA'
~~~

Dòng đầu minh họa một lớp percent-encoding; dòng sau mô phỏng escape **%** của chuỗi đã encoded. Kết quả thực tế do server quyết định. Với PowerShell, có thể gọi **curl.exe** để tránh alias của môi trường; không chia sẻ output chứa token/cookie.

## 16. Bài tập có đáp án

### Bài 1 — Byte UTF-8

Chữ **à** có byte UTF-8 **C3 A0**. Hãy viết percent-encoding tương ứng.

**Đáp án:** **%C3%A0** — một **%HH** cho mỗi byte.

### Bài 2 — Tiếng Việt và khoảng trắng

Mã hóa cụm **cà phê** theo UTF-8, dùng **%20** cho dấu cách.

**Đáp án:** **c%C3%A0%20ph%C3%AA**.

### Bài 3 — Dấu cách trong form encoding

Cụm **cà phê** có thể được biểu diễn thế nào khi dùng form encoding cho query value?

**Đáp án:** **c%C3%A0+ph%C3%AA**; dấu **+** biểu diễn dấu cách trong quy ước này.

### Bài 4 — Dấu # là dữ liệu

Muốn tham số **q** có giá trị **C#**, nên chọn **q=C#** hay **q=C%23**?

**Đáp án:** **q=C%23**. Dấu **#** thô mở fragment.

### Bài 5 — Nhận diện encode lần hai

Ký tự **/** được encode một lần thành **%2F**. Nếu encode chuỗi đó thêm lần nữa như dữ liệu, kết quả là gì?

**Đáp án:** **%252F**, vì dấu **%** được encode thành **%25**.

### Bài 6 — Decode hai lần

**%2523** trở thành gì sau một và sau hai lần percent-decode?

**Đáp án:** Sau một lần là **%23**; sau lần hai là **#**. Không tự decode thêm nếu hợp đồng chỉ có một lớp.

### Bài 7 — Ranh giới query

Với raw query **q=a%26b&lang=vi**, các giá trị ứng dụng là gì theo form-style query?

**Đáp án:** **q="a&b"** và **lang="vi"**. Tách theo **&** thô trước khi decode từng value.

### Bài 8 — NFC/NFD

**é** dựng sẵn và **e** cộng dấu sắc kết hợp có byte UTF-8 giống nhau không?

**Đáp án:** **Không.** Dựng sẵn là **C3 A9**, phân rã là **65 CC 81**. Hệ thống có thể chuẩn hóa theo NFC nếu hợp đồng dữ liệu yêu cầu.

### Bài 9 — Hostname Unicode

Vì sao không dùng **URLEncoder.encode("bücher.example")** để chuẩn hóa tên host?

**Đáp án:** URLEncoder dùng quy ước form encoding cho dữ liệu, không phải quy trình **IDNA** dành cho tên miền quốc tế hóa.

### Bài 10 — URI lồng nhau

Vì sao **%2523** có thể là hợp lý khi URL đích **https://example.com/?q=C%23** được đưa vào query parameter **next** của URL khác?

**Đáp án:** Dấu phần trăm trong URL đích cần được escaped khi toàn bộ URL đích trở thành query value của lớp URL ngoài. Decode đúng lớp ngoài sẽ khôi phục **q=C%23** ở URL trong.

### Bài 11 — Java URI

Với **https://example.com/search?q=c%C3%A0**, Java **getRawQuery()** và **getQuery()** trả gì?

**Đáp án:** **q=c%C3%A0** và **q=cà** tương ứng. Hàm thứ hai không tự biến query thành map tham số.

### Bài 12 — URI constructor

Vì sao truyền **/files/a%2Fb** vào constructor của **URI** nhận một path component chưa quote có thể tạo **/files/a%252Fb**?

**Đáp án:** Vì constructor quote dấu **%** trong dữ liệu component thành **%25**. Đây có thể là encode thừa khi code đã tạo raw path trước đó.

### Bài 13 — Form decoding dấu cộng

Giá trị **C++** phải được biểu diễn thế nào nếu server dùng form decoder?

**Đáp án:** **C%2B%2B**. Dấu **+** thô trong form decoding thường thành dấu cách.

### Bài 14 — HTTP cache

**/search?q=caf%C3%A9** và **/search?q=cafe%CC%81** có chắc được mọi HTTP cache xem là cùng target không?

**Đáp án:** **Không.** Raw target URI khác nhau; cache và ứng dụng có thể có quy tắc canonicalization khác nhau.

### Bài 15 — HTTP request line

Cho **https://api.example.com/search?q=C%23%20HTTP#results**. Viết GET request line HTTP/1.1 khi gọi trực tiếp origin.

**Đáp án:**

~~~http
GET /search?q=C%23%20HTTP HTTP/1.1
Host: api.example.com
~~~

Fragment **#results** không nằm trong request target.

### Bài 16 — Mã hóa có bảo mật không?

Một access token được percent-encode rồi đặt trong query. Nó đã được che giấu an toàn với người xem URL chưa?

**Đáp án:** **Chưa.** Percent-encoding dễ đảo ngược; URL vẫn có thể xuất hiện trong history/log. Cần cơ chế xác thực, quản lý bí mật và HTTPS phù hợp.

### Bài 17 — Sai chữ ký sau serialize

Client ký raw query **q=java%20http** nhưng middleware gửi lại thành **q=java+http**. Vì sao chữ ký có thể không hợp lệ?

**Đáp án:** Hai raw chuỗi khác nhau; canonicalization của thuật toán ký có thể phân biệt chúng. Không tự thay encoder sau bước ký.

### Bài 18 — Path hay query?

Trong **https://example.com/s%C3%A1ch?q=%C4%91%E1%BB%8Dc**, các dữ liệu Unicode nằm ở phần nào?

**Đáp án:** Raw path **/s%C3%A1ch** và raw query **q=%C4%91%E1%BB%8Dc**. Có thể parse ranh giới các thành phần từ URL trước khi decode dữ liệu.

## 17. Tổng kết

~~~text
Văn bản Unicode
   |
   +--> (Nếu hợp đồng yêu cầu) normalize NFC/NFD
   |
   v
UTF-8 bytes
   |
   v
Encode dữ liệu đúng thành phần URI
   |
   v
Raw URI -> HTTP request target -> Server parse/route
                                       |
                                       v
                            Decode đúng lớp và charset
~~~

Ba nguyên tắc cần nhớ:

1. **Unicode có nhiều lớp biểu diễn:** chuỗi ký tự, dạng normalization, byte UTF-8, raw percent-encoded URI, decoded application value. Đừng dùng chúng thay thế nhau khi so sánh hoặc ký request.
2. **Encode đúng thành phần và lớp:** hostname quốc tế hóa dùng IDNA, path/query dùng percent-encoding theo ngữ cảnh; không đưa giá trị đã encoded vào encoder nhận giá trị raw. **%25** có thể là lỗi double-encoding nhưng cũng có thể là dữ liệu hoặc URI lồng nhau có chủ đích.
3. **Parse trước, decode đúng ranh giới:** không decode toàn URL rồi mới phân tách **/**, **&**, **#**. Khi debug HTTP, đối chiếu **input Unicode → raw URI → decoded value → response** để tìm tầng gây sai.

Hiểu các quy tắc trên giúp HTTP client gửi đúng request target, gateway và ứng dụng định tuyến nhất quán, cache/redirect không vô ý đổi tài nguyên và chữ ký request được tính theo biểu diễn đã thống nhất.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): reserved/unreserved, percent-encoding, path/query và normalization.
- [RFC 3987 — Internationalized Resource Identifiers](https://www.rfc-editor.org/rfc/rfc3987): IRI và cách ánh xạ sang URI.
- [RFC 3629 — UTF-8](https://www.rfc-editor.org/rfc/rfc3629): Unicode và byte UTF-8.
- [Unicode Standard Annex #15 — Normalization Forms](https://unicode.org/reports/tr15/): NFC/NFD và normalization.
- [RFC 5890 — Internationalized Domain Names for Applications](https://www.rfc-editor.org/rfc/rfc5890): thuật ngữ IDNA.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing và serialization trong trình duyệt.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, redirection và HTTP semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key và lựa chọn response.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html), [URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html), [URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html), [Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html), [IDN](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/IDN.html): các API Java tương ứng.
