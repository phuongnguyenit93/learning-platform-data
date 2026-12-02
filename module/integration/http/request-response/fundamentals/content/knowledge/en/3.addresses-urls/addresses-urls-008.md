# Mã hóa phần trăm (percent-encoding) và ký tự dành riêng

Giả sử API tìm kiếm nhận từ khóa **C# & HTTP**. Nếu client nối thẳng giá trị này vào URL:

~~~text
https://api.example.com/search?q=C# & HTTP
~~~

thì dấu **#** có thể mở đầu fragment, dấu **&** có thể bị parser query coi là dấu ngăn tham số, còn khoảng trắng thô không thuộc cú pháp URI chuẩn. Request HTTP đến server vì thế có thể không chứa từ khóa người dùng mong muốn.

Để truyền **dữ liệu** mà không phá vỡ **cú pháp URL**, ta cần hiểu **percent-encoding**: biểu diễn byte dưới dạng **%HH**, trong đó **HH** là hai chữ số hệ thập lục phân. Cách làm đúng không phải “mã hóa tất cả mọi thứ”, mà là **xác định thành phần URL, chọn quy tắc encoding tương ứng, rồi parse/decode nhất quán ở phía nhận**.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Những quy tắc này xuất hiện trực tiếp khi đọc HTTP request target, tạo path và query, phân tích redirect, sử dụng cache, gọi API Java và xử lý các lỗi truyền tải hoặc ứng dụng.

**Mục tiêu học tập**

- Phân biệt ký tự **unreserved**, **reserved**, ký tự phân cách URL và dấu **%** của percent-encoding theo RFC 3986.
- Hiểu quá trình chuyển ký tự Unicode thành byte UTF-8 rồi biểu diễn bằng **%HH**.
- Biết khi nào phải encode **/**, **?**, **#**, **&**, **=**, **+**, dấu cách và **%**, tùy ngữ cảnh.
- Phân biệt percent-encoding của URI với quy ước **application/x-www-form-urlencoded**.
- Đọc **raw path**, **decoded path**, **raw query** và giá trị query trong Java mà không làm hỏng ranh giới dữ liệu.
- Nhận ra ảnh hưởng của encoding đối với HTTP routing, cache, chữ ký request, redirect và bảo mật.

## 1. Hai lớp cần tách bạch: cú pháp URL và dữ liệu trong URL

Một URL HTTP(S) điển hình:

~~~text
scheme://authority/path?query#fragment
~~~

Xét ví dụ:

~~~text
https://api.example.com/v1/files/a%2Fb?name=C%23%20Guide&view=full#details

scheme    = https
authority = api.example.com
path      = /v1/files/a%2Fb
query     = name=C%23%20Guide&view=full
fragment  = details
~~~

**%2F** biểu diễn một byte của ký tự **/** nằm trong phần path đã mã hóa; **%23** biểu diễn ký tự **#** như dữ liệu query; **%20** biểu diễn dấu cách. Chúng khác với các dấu **/** và **#** xuất hiện như ký tự phân cách thô của URL.

| Vị trí | Cú pháp thô | Dữ liệu đã mã hóa | Khác biệt |
|---|---|---|---|
| Path | **/files/a/b** | **/files/a%2Fb** | Slash thô phân tách segment; slash encoded có thể là dữ liệu segment |
| Query | **?q=a&b** | **?q=a%26b** | **&** thường phân tách tham số; **%26** là dữ liệu dấu **&** |
| Query | **?q=C#** | **?q=C%23** | **#** thô bắt đầu fragment; **%23** biểu diễn dấu **#** của từ khóa |
| Query | **?q=a%2Bb** | **?q=a+b** | Dấu **+** có thể được parser dạng form hiểu là dấu cách |

Điểm cốt lõi: **cùng một ký tự có thể có ý nghĩa cú pháp ở vị trí này, nhưng là dữ liệu ở vị trí khác**. Muốn encode chính xác, phải biết bạn đang xây một *path segment*, *query value* hay một thành phần URI khác.

Không nên coi percent-encoding là mã hóa bí mật. Nó chỉ là **cách biểu diễn dữ liệu trong URI**, không cung cấp tính bí mật, tính toàn vẹn hay xác thực.

## 2. Ba nhóm ký tự theo RFC 3986

RFC 3986 định nghĩa các nhóm ký tự quan trọng để phân biệt ký tự an toàn dùng trực tiếp với những ký tự có thể mang ý nghĩa phân cách.

### 2.1. Unreserved: có thể xuất hiện trực tiếp như dữ liệu URI

Các ký tự **unreserved**:

~~~text
A-Z  a-z  0-9  -  .  _  ~
~~~

Ví dụ:

~~~text
/users/alice_2026
/docs/http-basics
?category=web_api
~~~

Theo quy tắc chuẩn hóa URI, dạng percent-encoded của một **unreserved** character thường có thể được chuẩn hóa về ký tự trực tiếp:

~~~text
~    và %7E
A    và %41
~~~

Chúng có ý nghĩa ký tự URI tương đương ở lớp cú pháp tổng quát; tuy nhiên, khi xử lý chữ ký, cache hay các server có quy tắc riêng, không tự thay đổi biểu diễn byte của URL nếu chưa biết chính sách phía nhận.

### 2.2. Reserved: có thể mang ý nghĩa đặc biệt

Nhóm **reserved** gồm hai nhóm con:

| Nhóm | Danh sách | Ví dụ chức năng |
|---|---|---|
| **gen-delims** | **: / ? # [ ] @** | Phân cách scheme, path, query, fragment, authority |
| **sub-delims** | **! $ & ' ( ) * + , ; =** | Có thể dùng làm phân cách do cú pháp của thành phần hoặc ứng dụng quy định |

Chẳng hạn:

- **:** phân tách scheme và cũng có thể phân tách host với port.
- **/** phân tách các path segment.
- **?** bắt đầu thành phần query.
- **#** bắt đầu thành phần fragment.
- **[ ]** bao địa chỉ IPv6 trong authority.
- **@** có thể phân tách userinfo với host trong authority.
- **&** và **=** thường được ứng dụng dùng để tách các query parameters theo dạng key=value.

**Reserved không có nghĩa là phải encode ở mọi nơi.** Dấu **/** có thể hợp lệ và hữu ích trong query theo cú pháp URI tổng quát; dấu **?** cũng có thể xuất hiện bên trong query. Trong khi đó, **#** thô ở URL luôn đánh dấu bắt đầu fragment. Phải xét **vị trí** và **hợp đồng ứng dụng** trước khi quyết định có encode hay không.

### 2.3. Dấu % là ký tự mở đầu percent-encoding

Dấu **%** không thuộc hai nhóm unreserved/reserved bên trên; nó là ký tự mở đầu dạng percent-encoding:

~~~text
%HH
~~~

**HH** là hai chữ số hexadecimal, mỗi chữ số thuộc **0–9**, **A–F** hoặc **a–f**. Ví dụ:

~~~text
%20   -> byte 0x20 -> dấu cách trong UTF-8/ASCII
%23   -> byte 0x23 -> #
%2F   -> byte 0x2F -> /
%26   -> byte 0x26 -> &
%25   -> byte 0x25 -> %
~~~

Hai chuỗi **%2F** và **%2f** biểu diễn cùng byte. Viết chữ số hexadecimal **hoa** khi tạo URL thường giúp đầu ra nhất quán, nhưng chữ thường cũng hợp lệ trong cú pháp percent-encoding.

Muốn đưa **dấu phần trăm thật** vào dữ liệu URI, dùng **%25**:

~~~text
Từ khóa: 50%
Query:    q=50%25
~~~

**%2**, **%GG** hoặc dấu **%** đứng lẻ không phải dạng percent-encoding hợp lệ theo cú pháp URI chuẩn. Parser hoặc thư viện có thể từ chối thay vì cố đoán ý định.

## 3. Percent-encoding mã hóa byte, không trực tiếp mã hóa ký tự Unicode

Đây là điểm quan trọng nhất khi xử lý tiếng Việt. Một ký tự Unicode có thể chiếm **nhiều byte** trong UTF-8; phải biểu diễn từng byte cần encode thành **%HH**.

Ví dụ từ khóa:

~~~text
cà phê
~~~

Ở dạng Unicode được minh họa, byte UTF-8 là:

| Ký tự | Byte UTF-8 (hex) | Dạng biểu diễn URI |
|---|---|---|
| **c** | **63** | **c** — unreserved nên giữ nguyên |
| **à** | **C3 A0** | **%C3%A0** |
| **(dấu cách)** | **20** | **%20** |
| **p** | **70** | **p** |
| **h** | **68** | **h** |
| **ê** | **C3 AA** | **%C3%AA** |

Kết quả:

~~~text
Giá trị: cà phê
Encoded: c%C3%A0%20ph%C3%AA
URL:     https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Quy trình khái niệm:

~~~text
Chuỗi Unicode
   |
   v
Chuyển sang dãy byte UTF-8
   |
   v
Giữ ký tự unreserved; biểu diễn byte cần encode bằng %HH
   |
   v
Đưa chuỗi đã mã hóa vào đúng thành phần URI
~~~

**Không encode từng mã Unicode theo kiểu %XXXX.** Dạng percent-encoding theo URI là **%HH cho byte**, không phải một dạng thay thế trực tiếp cho code point Unicode.

### Unicode normalization có thể tạo byte khác nhau

Một chữ hiển thị giống nhau đôi khi có nhiều cách biểu diễn Unicode, chẳng hạn ký tự dựng sẵn hoặc ký tự cơ sở kèm dấu kết hợp. Chúng có thể tạo các byte UTF-8 khác nhau và do đó tạo percent-encoded URI khác nhau.

Khi API có chữ ký request, so sánh khóa hay định danh tài nguyên theo Unicode, cần có chính sách chuẩn hóa nhất quán. **Percent-encoding tự nó không giải quyết việc chuẩn hóa Unicode**.

### Hostname quốc tế hóa không chỉ là percent-encode

Với **hostname** chứa ký tự quốc tế hóa, việc biểu diễn tên miền trên DNS sử dụng các quy tắc như **IDNA**. Đừng áp dụng bộ percent-encoder cho query value lên toàn bộ hostname rồi giả định kết quả trở thành tên DNS hợp lệ.

Địa chỉ IPv6 có dấu **:** trong literal host cũng cần đặt trong **[ ]** theo cú pháp URI, chứ không mã hóa dấu hai chấm thành dữ liệu path.

## 4. Encode theo thành phần: phân cách hay dữ liệu?

Đây là bảng tra cứu thực tế:

| Ký tự dữ liệu | Trong path segment | Trong query value kiểu key=value | Ghi chú |
|---|---|---|---|
| **(dấu cách)** | **%20** | **%20**, hoặc **+** với form encoding | Không viết dấu cách thô trong URI chuẩn |
| **/** | **%2F** nếu thật sự là dữ liệu của *một* segment | Có thể giữ theo RFC, nhưng encode **%2F** nếu API yêu cầu | Router có thể xử lý encoded slash khác nhau |
| **?** | **%3F** khi là dữ liệu path | Có thể giữ theo RFC, hoặc encode **%3F** | Dấu **?** đầu phân tách query |
| **#** | **%23** | **%23** | Dấu **#** thô bắt đầu fragment |
| **&** | Có thể hợp lệ trong path | Thường **%26** nếu là dữ liệu trong query value | Nhiều parser tách parameters bằng **&** |
| **=** | Có thể hợp lệ trong path | Thường **%3D** nếu cần mã hóa dữ liệu rõ ràng | Nhiều parser tách key/value bằng **=** |
| **+** | Có thể xuất hiện trong path | **%2B** nếu là dấu cộng thật khi dùng form decoding | Dấu **+** có thể được hiểu là dấu cách |
| **%** | **%25** | **%25** | Tránh tạo chuỗi mã hóa không hợp lệ |

**Bảng này là định hướng theo mục đích truyền dữ liệu**, không có nghĩa tất cả các ký tự reserved đều bị cấm ở mọi thành phần.

### 4.1. Scheme, host và port không phải query value

Không làm:

~~~text
Toàn bộ URL:
https://api.example.com:8443/v1/books?q=java

Sai tư duy:
Encode nguyên cả chuỗi thành một query value, kể cả "https://", ":" và "/".
~~~

Khi client cần gọi HTTP, hãy **giữ ranh giới scheme, authority, path, query**, rồi encode **dữ liệu** bên trong từng thành phần. Nếu toàn bộ URL là dữ liệu của một tham số query trong *một URL khác*, lúc ấy nó mới cần được mã hóa theo quy ước của tham số bao ngoài.

### 4.2. Path: dấu / có thể là phân cách segment

Ví dụ:

~~~text
/users/42/orders/987
~~~

Các dấu **/** thô chia path thành nhiều segment. Nhưng nếu định danh tài nguyên có chứa dấu slash, một URL có thể biểu diễn:

~~~text
/files/a%2Fb
~~~

**Raw path** khác với:

~~~text
/files/a/b
~~~

Nhiều tầng như reverse proxy, router và framework có thể từ chối, giải mã hoặc chuẩn hóa **%2F** theo cách khác nhau. **Không có bảo đảm chung rằng mọi API có thể truyền slash như dữ liệu trong một path segment chỉ bằng %2F**. Khi cần ID có dấu slash, hãy làm rõ hợp đồng URL và thử nghiệm từng tầng xử lý.

### 4.3. Query: cú pháp URI không bắt buộc key=value

Trong RFC 3986, query là một thành phần URI và **không bắt buộc** phải có dạng cặp key-value. Những cách đọc dưới đây do ứng dụng quy định:

~~~text
/search?q=http
/search?debug
/search?q=
/search?tag=java&tag=network
~~~

Các parser dạng form thường dùng **&** để ngăn cặp và **=** để phân cách key/value. Vì vậy, khi giá trị thực có **&** hay **=**, cần encode tương ứng để parser không làm mất ranh giới.

Ví dụ tìm đúng chuỗi **a&b=c**:

~~~text
Sai theo quy ước key=value:
/search?q=a&b=c

Đúng khi encode giá trị q:
/search?q=a%26b%3Dc
~~~

Nếu API dùng quy ước query khác, cần mã hóa/giải mã phù hợp với quy ước đó.

### 4.4. Fragment: dấu # phân cách nhưng dữ liệu fragment không gửi tự động

~~~text
https://docs.example.com/guide#section-2
~~~

Fragment là **section-2**. Nếu *nội dung fragment* cần chứa dấu **#**, có thể dùng percent-encoding trong fragment:

~~~text
https://docs.example.com/guide#part%231
~~~

Đây là fragment chứa dữ liệu **part#1** khi được decode phù hợp; nó vẫn không được gửi tự động trong HTTP request target.

## 5. Percent-encoding khác application/x-www-form-urlencoded

Trong form HTML và nhiều thư viện xử lý query parameters, có một quy ước mã hóa riêng gọi là **application/x-www-form-urlencoded**.

Đặc điểm quan trọng:

- Dấu cách được biểu diễn bằng **+** khi serialize theo quy ước này.
- Dấu **+** thật trong dữ liệu được encode thành **%2B**.
- Các ký tự reserved khác được biểu diễn theo quy tắc của form encoder để không làm hỏng cấu trúc.
- Phía nhận **phải giải mã theo cùng quy ước** nếu muốn nhận lại dữ liệu ban đầu.

So sánh:

| Giá trị ban đầu | Percent-encoded trong URL thông thường | Form-encoded |
|---|---|---|
| **java http** | **java%20http** | **java+http** |
| **C++** | **C%2B%2B** nếu cần mã hóa dấu cộng | **C%2B%2B** |
| **a+b** | **a%2Bb** khi cần bảo toàn dấu cộng | **a%2Bb** |
| **a & b** | **a%20%26%20b** | **a+%26+b** |

**Dấu + không mặc định là dấu cách trong mọi URI.** Khi sử dụng một URI parser tổng quát, chuỗi **q=a+b** có thể vẫn chứa ký tự **+**. Khi dùng **form decoder**, cùng chuỗi đó thường thành **a b**.

Ví dụ:

~~~text
Raw query: q=C%2B%2B+and+Java
Form decoding:
q = "C++ and Java"
~~~

Muốn gửi đúng văn bản **C++ and Java**, không được để dấu **+** của **C++** xuất hiện thô nếu phía nhận dùng form decoding.

### URLDecoder trong Java là form decoder

Trong Java, **java.net.URLEncoder** và **java.net.URLDecoder** tuân theo quy ước **application/x-www-form-urlencoded**. Chúng **không phải** bộ encode/decode tổng quát cho mọi thành phần của URI.

Ví dụ:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormEncodingDemo {
    public static void main(String[] args) {
        String keyword = "C++ & Java";
        String encoded = URLEncoder.encode(
            keyword, StandardCharsets.UTF_8
        );
        String decoded = URLDecoder.decode(
            encoded, StandardCharsets.UTF_8
        );

        System.out.println(encoded);
        // C%2B%2B+%26+Java

        System.out.println(decoded);
        // C++ & Java
    }
}
~~~

Không gọi **URLEncoder.encode()** lên nguyên chuỗi **https://api.example.com/...**, vì khi đó ký tự phân cách URL sẽ bị xử lý như một phần của giá trị form.

## 6. Sai lầm thường gặp: decode trước khi tách tham số

Giả sử server nhận query thô:

~~~text
q=a%26b&lang=vi
~~~

Ý nghĩa theo query dạng key=value là:

~~~text
q    = "a&b"
lang = "vi"
~~~

Nếu **decode cả raw query trước**, chuỗi có thể biến thành:

~~~text
q=a&b&lang=vi
~~~

Rồi mới tách theo dấu **&**, một parser tự viết sẽ tạo ra ba phần thay vì hai: nó đã không phân biệt được **%26** (dữ liệu) với **&** (ký tự phân cách thật).

### Thứ tự xử lý an toàn cho một quy ước query cụ thể

Khi API quy định query theo dạng key=value và phân cách bởi **&**:

1. Lấy **raw query** chưa decode toàn phần.
2. Tách các cặp theo dấu **&** thô.
3. Với mỗi cặp, xác định dấu **=** phân cách key và value theo quy tắc API.
4. Giải mã **từng key và từng value** bằng đúng quy ước (ví dụ form decoder UTF-8).
5. Giữ lại quy tắc về **tham số trùng, thiếu dấu =, giá trị rỗng và thứ tự**.

Các framework có query parser tiêu chuẩn thường đã làm việc này; ưu tiên dùng chúng thay vì tự tách chuỗi bằng vài lệnh replace.

### Tham số trùng cũng là một quyết định của API

~~~text
tag=java&tag=http
~~~

Một parser có thể giữ hai giá trị cho key **tag**, lấy giá trị đầu, lấy giá trị cuối hoặc từ chối request. Percent-encoding không quy định cách xử lý duplicate keys. Nếu cache, gateway và ứng dụng chọn những cách khác nhau, kết quả có thể bất ngờ.

## 7. Dot segments, encoded slash và chuẩn hóa URI

### 7.1. Dot segments trong path

Theo thuật toán giải URI reference, **.** và **..** là những path segment đặc biệt:

~~~text
Base:      https://example.com/docs/v1/intro.html
Reference: ../urls.html
Result:    https://example.com/docs/urls.html
~~~

Chúng không nên bị nhầm với ký tự dấu chấm bình thường nằm trong tên như **readme.md**.

Ký tự dấu chấm là unreserved, nên có thể có các dạng percent-encoded như **%2E**. Một số quá trình chuẩn hóa percent-encoding/dot-segments có thể dẫn đến việc xử lý các biểu diễn tương đương của dấu chấm. Nhưng **không được suy rằng mọi proxy, URI parser, router và filesystem đều chuẩn hóa theo cùng một thứ tự**.

### 7.2. Encoded slash thay đổi ranh giới khi bị decode

~~~text
Raw path A: /files/a%2Fb
Raw path B: /files/a/b
~~~

Nếu tầng mạng/router decode **%2F** trước khi chọn route, hai chuỗi có thể dẫn đến cách định tuyến gần giống nhau. Nếu nó giữ encoded slash trong segment hoặc từ chối encoded slash, kết quả lại khác. Chính sách phụ thuộc stack.

Ứng dụng nên thiết kế URL ổn định và kiểm tra chính sách decode/normalize tại **từng tầng**: client, proxy, web server, framework và filesystem (nếu có).

### 7.3. Normalize không đồng nghĩa “tự do thay đổi chuỗi URL”

Có thể cân nhắc chuẩn hóa:

- Chữ số hex trong percent encoding về cùng kiểu hoa/thường, ví dụ **%2f → %2F**.
- Percent-encoded **unreserved** characters về dạng trực tiếp khi phù hợp.
- Loại bỏ dot segments theo thuật toán chuẩn trong ngữ cảnh được phép.

Nhưng **không được tùy tiện decode reserved characters**:

~~~text
%2F  -> /    (có thể đổi segment)
%3F  -> ?    (có thể tạo query)
%23  -> #    (có thể tạo fragment)
%26  -> &    (có thể tạo query parameter mới)
~~~

Tương tự, không được tự sort query hoặc gộp tham số trùng nếu API, chữ ký hay cache key không định nghĩa phép biến đổi đó là tương đương.

### 7.4. Double encoding và double decoding

Khi **%** là dữ liệu cần mã hóa, ta dùng **%25**. Vì vậy:

~~~text
Giá trị dữ liệu: #
Một lần encode: %23
Encode dấu % của "%23" lần nữa: %2523
~~~

Nếu một hệ thống decode **%2523** một lần, nó nhận **%23**, chưa phải dấu **#**. Decode thêm lần nữa mới có **#**. Một chuỗi được giải mã nhiều lần ngoài dự kiến có thể làm thay đổi ý nghĩa cú pháp, tạo lỗi hoặc lỗ hổng bảo mật.

**Quy tắc vận hành:** encode dữ liệu đúng ngữ cảnh tại nơi tạo URL và decode ở đúng lớp nhận dữ liệu; tránh các chuỗi xử lý không nhất quán như “proxy decode, framework decode lại, ứng dụng decode lần ba”.

## 8. Java: đọc raw path/query và decoded path/query

**java.net.URI** giúp phân biệt raw component với decoded component. Ví dụ:

~~~java
import java.net.URI;

public class RawUriDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/files/a%2Fb"
            + "?q=C%23%20HTTP#top"
        );

        System.out.println(uri.getRawPath());
        // /files/a%2Fb

        System.out.println(uri.getPath());
        // /files/a/b

        System.out.println(uri.getRawQuery());
        // q=C%23%20HTTP

        System.out.println(uri.getQuery());
        // q=C# HTTP

        System.out.println(uri.getRawFragment());
        // top
    }
}
~~~

Phân tích kết quả:

- **getRawPath()** và **getRawQuery()** giữ percent-encoding trong URI.
- **getPath()** và **getQuery()** trả chuỗi đã giải mã theo API URI.
- **getQuery()** không tự tạo map các tham số và không phải form decoder; dấu **+** có thể được giữ nguyên.
- **getPath()** cho thấy **%2F** đã được giải mã thành **/** trong chuỗi trả về, nhưng raw path có thông tin ranh giới ban đầu khác.

Khi kiểm tra routing, chữ ký URL hoặc dữ liệu bên ngoài, đừng chuyển raw path thành decoded path rồi quên rằng ký tự **/** mới có thể xuất hiện trong kết quả.

### 8.1. Phân tích cặp key-value từ raw query trong Java

Đoạn code sau minh họa cách xử lý *một quy ước form-style đơn giản*, không phải parser hỗ trợ mọi cú pháp query:

~~~java
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class QueryPairsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://example.com/search?q=a%26b&tag=C%2B%2B&tag=java"
        );

        String rawQuery = uri.getRawQuery();
        for (String pair : rawQuery.split("&", -1)) {
            int separator = pair.indexOf('=');
            boolean hasEquals = separator >= 0;
            String rawKey = hasEquals ? pair.substring(0, separator) : pair;
            String rawValue = hasEquals ? pair.substring(separator + 1) : "";

            String key = URLDecoder.decode(
                rawKey, StandardCharsets.UTF_8
            );
            String value = URLDecoder.decode(
                rawValue, StandardCharsets.UTF_8
            );

            System.out.println(key + " = " + value);
        }
    }
}
~~~

Kết quả:

~~~text
q = a&b
tag = C++
tag = java
~~~

Tại sao ví dụ đúng với dữ liệu này?

- Tách theo **& thô** trước khi giải mã **%26**.
- Chỉ dùng dấu **= thô đầu tiên** để phân cách key/value.
- Decode từng phần bằng **URLDecoder** của quy ước form.
- Giữ cả hai phần tử **tag**, không tự gộp hoặc bỏ tham số trùng.

Trong sản phẩm thực tế, hãy dùng query parser của thư viện/web framework và kiểm soát kích thước, số lượng tham số, charset, encoding lỗi và quy tắc duplicate keys.

### 8.2. Xây URI bằng component constructor

Java có constructor nhận các thành phần riêng để thực hiện việc quoting phù hợp:

~~~java
import java.net.URI;
import java.net.URISyntaxException;

public class BuildUriDemo {
    public static void main(String[] args) throws URISyntaxException {
        URI uri = new URI(
            "https",
            "api.example.com",
            "/search",
            "q=C# HTTP",
            null
        );

        System.out.println(uri.toASCIIString());
        // https://api.example.com/search?q=C%23%20HTTP
    }
}
~~~

Constructor này nhận **thành phần query như chuỗi**, không tự hiểu rằng **q** và **C# HTTP** là hai đối tượng key/value độc lập. Nó cũng không thay thế bộ form encoder nếu server yêu cầu quy ước **+** cho dấu cách. **Đừng đưa thành phần đã percent-encode sẵn vào constructor được thiết kế để quote thành phần chưa mã hóa**, vì dấu **%** có thể bị quote thành **%25**, tạo double encoding.

Khi URI đã là một chuỗi raw hợp lệ, **URI.create()** có thể parse trực tiếp; khi xây mới, nên chọn builder có API riêng cho path segment, query parameter và charset nếu thư viện đang sử dụng cung cấp.

### 8.3. URI.create không gửi HTTP request

Ví dụ:

~~~java
URI uri = URI.create(
    "https://example.com/search?q=C%23%20HTTP"
);
System.out.println(uri.getRawQuery()); // q=C%23%20HTTP
~~~

Chỉ thao tác với chuỗi URI không tạo kết nối mạng. Khi gọi **java.net.http.HttpClient**, thư viện sẽ xây request từ URI và method/headers/body; những thông tin này vẫn là các thành phần khác nhau của trao đổi HTTP.

## 9. Percent-encoding trên đường truyền HTTP/1.1, HTTP/2 và HTTP/3

Lấy URL:

~~~text
https://api.example.com:8443/v1/search?q=C%23%20HTTP#examples
~~~

Trong HTTP/1.1 gửi trực tiếp tới origin server, một request ví dụ là:

~~~http
GET /v1/search?q=C%23%20HTTP HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Ở đây:

1. **Path** là **/v1/search**.
2. **Raw query** là **q=C%23%20HTTP**.
3. Fragment **#examples** không được đưa vào HTTP request target.
4. Method **GET** và header **Accept** là ngữ nghĩa HTTP khác với percent-encoding của URL.

Với HTTP/2, thông tin tương đương thường ở pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/search?q=C%23%20HTTP
accept: application/json
~~~

HTTP/3 có ngữ nghĩa pseudo-header tương tự dù giao thức vận chuyển khác. Đổi phiên bản HTTP **không khiến giá trị dữ liệu dấu # tự biến thành fragment hay ngược lại**.

### Percent-encoding không phải Content-Encoding

Đừng nhầm ba khái niệm:

| Cơ chế | Dùng cho | Ví dụ |
|---|---|---|
| **Percent-encoding** | Biểu diễn byte dữ liệu bên trong URI | **%23**, **%20**, **%C3%A0** |
| **Content-Type** và charset | Mô tả kiểu và cách diễn giải representation/body | **application/json**, **text/plain; charset=utf-8** |
| **Content-Encoding** | Mã hóa nội dung representation theo HTTP, thường phục vụ nén | **gzip**, **br** khi được hỗ trợ |

Một request có query **q=C%23** vẫn có thể gửi body JSON hay nhận response nén gzip. Các cơ chế này phục vụ những mục đích khác nhau.

## 10. Tác động tới cache, chữ ký request, redirect và content negotiation

### 10.1. HTTP cache phân biệt target URI

Trong HTTP caching, khóa tra cứu thường dựa trên method và target URI, cộng các điều kiện biến thể liên quan như **Vary**.

~~~text
GET /search?q=a%26b
GET /search?q=a&b
~~~

Hai target URI chứa chuỗi khác nhau. Một ứng dụng dùng query dạng key=value có thể diễn giải chúng khác nhau: dòng đầu có **q = "a&b"**; dòng sau có thể là **q = "a"** và một tham số khác tên **b**.

Không nên để cache tự gộp những URI khác nhau chỉ vì một bộ chuẩn hóa tự viết decode toàn bộ reserved characters. Việc dùng **%7E** và **~** có thể tương đương ở cú pháp URI không đồng nghĩa mọi tầng cache, chữ ký hay routing đều tự áp dụng cùng phép chuẩn hóa.

### 10.2. Query order và chữ ký request

Trong các API có ký request, chuỗi **canonical request** có thể yêu cầu một thứ tự tham số và một quy tắc encode riêng do dịch vụ quy định. Ví dụ:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

RFC 3986 **không khẳng định** hai chuỗi trên luôn có cùng nghĩa ứng dụng. Nếu client tự sort query, đổi chữ hoa/nhỏ percent escapes, decode rồi encode lại, chữ ký có thể không khớp.

Hãy tuân theo **quy tắc canonicalization được mô tả trong tài liệu của API đích**, không suy từ quy tắc chung rằng mọi biến đổi cú pháp đều an toàn.

### 10.3. Redirect Location cũng là một URI reference

Server có thể trả:

~~~http
HTTP/1.1 302 Found
Location: /search?q=C%23%20HTTP
Content-Length: 0
~~~

Client theo redirect sẽ resolve URI reference từ **Location** theo target URI của request và có thể gửi request mới đến kết quả đó. **%23** vẫn là dữ liệu trong query, không biến thành fragment.

Nếu server gửi **Location: /search?q=C# HTTP** thì dấu **#** thô có thể bắt đầu fragment, làm thay đổi URL đích; dấu cách thô cũng không phù hợp cú pháp URI chuẩn.

### 10.4. Content negotiation không thay thế URL encoding

Một request có thể đồng thời có query đã encode và header chọn biểu diễn:

~~~http
GET /books?q=c%C3%A0%20ph%C3%AA HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

Raw query giúp truyền từ khóa, còn **Accept** và **Accept-Language** mô tả sở thích biểu diễn của client. Server có thể xét cả URL và headers để trả representation phù hợp. Encoding **không tự đảm bảo** server trả ngôn ngữ hay định dạng mong muốn.

## 11. Những rủi ro bảo mật khi encode/decode không nhất quán

Percent-encoding chỉ là cách biểu diễn dữ liệu; nó **không phải phép kiểm tra an toàn**. Một ứng dụng xử lý URL từ nguồn ngoài cần giải thích thống nhất giữa client, reverse proxy, router, framework và code nghiệp vụ.

### 11.1. Kiểm tra URL sau khi parse và resolve

Nếu backend nhận URL do người dùng cung cấp để tải dữ liệu, kiểm tra “chuỗi URL có chứa tên miền đáng tin không” là không đủ.

~~~text
https://trusted.example@other.example/path
~~~

Ở đây host thực sự là **other.example**; phần trước dấu **@** có thể là userinfo. Tương tự, percent-encoding và relative URL có thể khiến cách diễn giải host/path không giống một phép kiểm tra chuỗi đơn giản.

Để phòng tránh **SSRF** hoặc redirect ngoài chính sách, cần parse URI đúng cách, resolve reference nếu cần, kiểm tra scheme/host/port và cả địa chỉ kết nối theo chính sách mạng. Với redirect, hãy xác thực **từng URL đích sau chuyển hướng**.

### 11.2. Canonicalization và đường dẫn nhạy cảm

Một số đường dẫn có thể có các biểu diễn chứa **.**, **..**, **%2E**, **%2F** hoặc mã hóa nhiều lần. Nếu proxy xác thực trên raw URL nhưng backend decode rồi áp dụng filesystem path, hai tầng có thể hiểu đích khác nhau.

Đối với file-serving hoặc router có phân quyền:

1. Xác định chính sách canonicalization và decode rõ ràng.
2. Kiểm tra đích thực sự **sau khi chuẩn hóa đúng ngữ cảnh**.
3. Không tự nối đường dẫn từ người dùng vào một filesystem root rồi chỉ kiểm tra chuỗi ký tự.
4. Thống nhất cách các lớp xử lý encoded slash, dot segments và giá trị không hợp lệ.

**URI.normalize()** hoặc **URLDecoder.decode()** đơn lẻ không phải “bộ lọc bảo mật” chống path traversal; chúng không biết ranh giới quyền truy cập của filesystem hay ứng dụng.

### 11.3. Query chứa dữ liệu nhạy cảm

Password, access token và dữ liệu bí mật có thể xuất hiện trong log, lịch sử browser, monitoring hoặc được truyền tiếp nếu đặt trong query. **Đổi chúng thành percent-encoded không che giấu nội dung**: người có URL vẫn có thể decode.

Path cũng thường được ghi log; chuyển bí mật từ query sang path không giải quyết vấn đề. Cần dùng HTTPS, cơ chế authentication/authorization đúng, header phù hợp và chính sách quản lý log.

### 11.4. Log raw và decoded không nên bị trộn lẫn

Khi debug, có thể cần so sánh:

~~~text
Raw path:      /files/a%2Fb
Decoded path:  /files/a/b
Raw query:     q=a%26b
Parsed q:      a&b
~~~

Đây là **bốn góc nhìn khác nhau**. Nếu ghi đè mọi thứ bằng chuỗi decoded rồi dùng lại để ký request, làm cache key hoặc định tuyến, có thể làm mất dấu vết ranh giới ban đầu. Khi log URL, hãy che hoặc loại bỏ thông tin nhạy cảm theo chính sách.

## 12. Quy trình debug một lỗi percent-encoding

Nếu API trả **400**, **404** hoặc kết quả lọc bất thường, hãy kiểm tra theo trình tự:

1. **Xác định URL cuối cùng** mà client định dùng, gồm scheme, authority, raw path và raw query. Lưu ý base URL và redirect có thể thay đổi đích.
2. **Xác định dữ liệu gốc của người dùng** (trong môi trường được phép) và thành phần muốn đưa nó vào: một path segment, query key, query value hay URI riêng nằm bên trong tham số.
3. **Kiểm tra encoder đang dùng:** URI percent-encoder, form encoder, hoặc URI builder; có encode cả URL hay encode dữ liệu nhiều lần không?
4. **Kiểm tra raw request target** ở client/proxy và cách framework parse thành path variable/query parameters.
5. **Kiểm tra charset và form rules:** UTF-8, **%20** hay **+**, dấu cộng literal **%2B**, ký tự Unicode và percent escape không hợp lệ.
6. **Kiểm tra thứ tự decode và normalize** trong gateway/router/ứng dụng nếu lỗi liên quan encoded slash, dot segments hoặc dấu phân cách.
7. **Đọc HTTP response đúng ngữ cảnh:** status code, response headers, body, redirect Location và chính sách cache; không suy ra lỗi encoding từ một mã status duy nhất.

### Ví dụ so sánh khi gọi bằng curl

Các lệnh minh họa; URL đích là tên miền dành cho tài liệu:

~~~bash
curl -v 'https://example.com/search?q=C%23%20HTTP'
curl -v 'https://example.com/search?q=a%26b'
~~~

Trên Windows PowerShell, hãy dùng **curl.exe** nếu **curl** đang là alias của lệnh khác. Công cụ và server có thể hiển thị raw request target trong output debug; chú ý không chia sẻ cookie, token hay dữ liệu riêng tư khi gửi log.

### Lỗi thuộc tầng nào?

| Hiện tượng | Giải thích có thể |
|---|---|
| Không phân giải được hostname | DNS/host, không phải do query value mã hóa |
| Connection refused hoặc TLS handshake lỗi | Scheme, port, kết nối hoặc TLS |
| HTTP **400 Bad Request** | Request hoặc tham số bị từ chối; có thể do encoding, validation hoặc lý do khác |
| HTTP **404 Not Found** | Path/route/tài nguyên khác dự kiến hoặc logic server; kiểm tra encoded slash |
| Kết quả search thiếu chữ sau **#** | Dấu **#** chưa được encode trong giá trị query |
| Search có dấu **+** biến thành dấu cách | Server đang dùng form decoding |
| Kết quả cache không nhất quán | Có thể do raw URI/canonicalization/query/các điều kiện cache |

Nhận được HTTP status hợp lệ thường cho thấy request đã được xử lý tới một thành phần HTTP. Lỗi DNS, TCP/QUIC hoặc TLS xảy ra trước đó có thể khiến không có HTTP response từ origin.

## 13. Bài tập có đáp án

### Bài 1 — Nhóm ký tự

Hãy phân loại **A**, **~**, **/**, **#**, **&**, **%** thành unreserved, reserved hoặc ký tự mở percent-encoding.

**Đáp án:** **A** và **~** thuộc unreserved; **/** và **#** thuộc gen-delims; **&** thuộc sub-delims; **%** mở cú pháp percent-encoding.

### Bài 2 — Dấu # trong query

Muốn gửi query parameter **q** có giá trị **C#**, URL nào đúng theo kiểu key=value?

~~~text
A. /search?q=C#
B. /search?q=C%23
~~~

**Đáp án:** **B**. Trong A, dấu **#** mở fragment; trong B, **%23** biểu diễn dấu thăng là dữ liệu query.

### Bài 3 — Dấu & là dữ liệu

Giá trị tìm kiếm đúng là **a&b**. Hãy viết raw query ở dạng **q=value**.

**Đáp án:** **q=a%26b**. Dấu **&** thô thường ngăn cách cặp tham số; encoded **%26** thuộc value.

### Bài 4 — UTF-8 và tiếng Việt

Giá trị **cà phê** được đưa vào query và dùng **%20** cho dấu cách. Biểu diễn raw value là gì?

**Đáp án:** **c%C3%A0%20ph%C3%AA**. **à** tương ứng byte UTF-8 **C3 A0**, **ê** là **C3 AA**.

### Bài 5 — Dấu cộng trong form encoding

Một API dùng form decoder. Nếu muốn biểu diễn giá trị **C++**, nên dùng **q=C++** hay **q=C%2B%2B**?

**Đáp án:** **q=C%2B%2B**. Dấu **+** thô sẽ được form decoder hiểu là dấu cách; **%2B** là dấu cộng literal.

### Bài 6 — Encoded slash trong path

So sánh raw path **/files/a%2Fb** và **/files/a/b**. Có được khẳng định mọi server định tuyến giống nhau không?

**Đáp án:** **Không.** Raw path khác nhau. Một server có thể decode encoded slash trước router, một server khác giữ nguyên hoặc từ chối. Cần kiểm tra chính sách thực tế của gateway/framework.

### Bài 7 — Decode trước hay sau khi tách tham số?

Raw query là **q=a%26b&lang=vi**. Nếu dùng quy ước **&** ngăn cặp và **=** tách key/value, hãy giải thích thứ tự xử lý.

**Đáp án:** Tách raw query theo **&** trước: **q=a%26b** và **lang=vi**; sau đó decode value để được **q="a&b"**, **lang="vi"**. Decode cả query trước sẽ nhầm **%26** thành dấu phân cách.

### Bài 8 — Double encoding

Vì sao **%2523** chưa phải dấu **#** sau một lần percent-decode?

**Đáp án:** **%25** giải thành dấu **%**, nên **%2523** sau một lần decode thành **%23**. Lần decode thứ hai mới biến **%23** thành **#**. Không nên giải mã nhiều lần ngoài dự kiến.

### Bài 9 — Java URI raw/decoded

Với URI **https://example.com/search?q=C%23%20HTTP**, **getRawQuery()** và **getQuery()** trả gì?

**Đáp án:** **getRawQuery()** trả **q=C%23%20HTTP**; **getQuery()** trả **q=C# HTTP**. Không dùng chuỗi đã decode để tự tách lại theo các dấu reserved một cách tùy tiện.

### Bài 10 — %20 và + có luôn giống nhau?

So sánh **q=a%20b** và **q=a+b**. Có thể kết luận hai raw URI tương đương trong mọi bộ phân tích không?

**Đáp án:** **Không.** Với form decoding, cả hai có thể cho **a b**; với URI decoding tổng quát, **+** có thể được giữ nguyên như dấu cộng.

### Bài 11 — HTTP request target

Cho URL:

~~~text
https://api.example.com:8443/books?q=C%23#summary
~~~

Hãy viết request line và Host header của HTTP/1.1 GET trực tiếp origin.

**Đáp án:**

~~~http
GET /books?q=C%23 HTTP/1.1
Host: api.example.com:8443
~~~

Fragment **#summary** không xuất hiện trong request target.

### Bài 12 — Query order và chữ ký

Một API có cơ chế ký canonical request. Có thể tự đổi **?tag=java&tag=http** thành **?tag=http&tag=java** và chắc chắn chữ ký vẫn hợp lệ không?

**Đáp án:** **Không.** Cần làm theo hợp đồng canonicalization của API. RFC 3986 không đảm bảo việc đổi thứ tự tham số giữ nguyên ngữ nghĩa hoặc chữ ký.

### Bài 13 — Percent-encoding có che giấu bí mật?

Một ứng dụng đặt token vào query dưới dạng percent-encoded. Có thể xem token đã được bảo mật khỏi những ai đọc URL không?

**Đáp án:** **Không.** Percent-encoding có thể được đảo ngược rất dễ dàng. URL có thể xuất hiện trong log hoặc lịch sử; cần chính sách truyền và lưu thông tin xác thực phù hợp, kèm HTTPS.

### Bài 14 — Reserved character trong query

Cú pháp RFC 3986 có cấm mọi dấu **/** và **?** bên trong query không?

**Đáp án:** **Không.** Query theo RFC có thể chứa các ký tự đó. Tuy nhiên, ứng dụng có thể có quy tắc query parameter riêng, nên phải encode đúng khi chúng là dữ liệu cần tránh gây nhầm lẫn hoặc khi hợp đồng API yêu cầu.

### Bài 15 — Dấu phần trăm literal

Người dùng tìm kiếm **50%**. Raw query dạng **q=value** nên biểu diễn dấu **%** như thế nào?

**Đáp án:** **q=50%25**. Percent-encoding của byte dấu **%** là **%25**.

## 14. Tổng kết

~~~text
Ký tự reserved   -> có thể là cú pháp URL hoặc dữ liệu
Ký tự unreserved -> thường có thể giữ nguyên trong URI
Ký tự %          -> bắt đầu percent-encoding %HH
Unicode          -> chuyển sang byte UTF-8 trước khi %HH

Xây URL:
  Xác định thành phần -> Encode dữ liệu đúng ngữ cảnh -> Ghép thành URI hợp lệ

Đọc URL:
  Parse URI -> Lấy raw component -> Tách theo cấu trúc phù hợp
            -> Decode từng phần theo đúng quy ước
~~~

**Percent-encoding bảo vệ ranh giới cú pháp của URL, không bảo vệ bí mật dữ liệu.** Dấu **/** có thể phân tách path segment, **?** mở query, **#** mở fragment, **&** và **=** thường được ứng dụng dùng cho cặp query parameters. Khi chúng là **dữ liệu**, phải biểu diễn theo ngữ cảnh để không làm client/server hiểu sai mục tiêu yêu cầu.

Trong hệ thống HTTP thực tế, hãy phân biệt **raw URI** với **giá trị đã decode**, **URI percent-encoding** với **form encoding**, và **URL encoding** với **Content-Encoding** của HTTP body. Khi gặp 400, 404, kết quả cache sai hoặc chữ ký request không khớp, kiểm tra URI cuối cùng, thứ tự encode/decode và các quy tắc của proxy/router trước khi kết luận lỗi nằm ở method, status hay business logic.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): mục 2 về ký tự và percent-encoding, mục 3 về cấu trúc URI, mục 6 về normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, response và redirection.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header **:path**.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, Vary và các quy tắc HTTP cache.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing và form-urlencoded serialization trong môi trường web.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): raw và decoded components, constructors.
- [Java SE API — URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html) và [URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html): bộ mã hóa/giải mã dạng HTML form.
