# Tham số lặp, tham số rỗng và quy ước diễn giải của ứng dụng

Hãy so sánh bốn URL:

~~~text
https://api.example.com/books
https://api.example.com/books?tag=java
https://api.example.com/books?tag=java&tag=http
https://api.example.com/books?tag=
~~~

Chúng có cùng **path** là **/books**, nhưng phần **query** khác nhau. URL thứ ba chứa **hai lần cùng một tên tham số**; URL cuối có tham số **tag với giá trị rỗng**. Liệu backend phải lấy tag đầu tiên, tag cuối cùng, cả hai, hay báo lỗi? **HTTP và cú pháp URI không quyết định thay ứng dụng**. Muốn client và server hiểu giống nhau, API cần quy định rõ cách diễn giải.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Ta sẽ theo dõi query từ URL qua HTTP request target, parser, router, business logic và HTTP response, đồng thời xem xét cache, redirect, content negotiation, lỗi xác thực và bảo mật.

Sau bài học, bạn có thể:

- Phân biệt **tham số không xuất hiện**, **tham số xuất hiện không có dấu =**, **tham số có giá trị rỗng** và **tham số xuất hiện nhiều lần**.
- Giải thích tại sao **key=value** và dấu **&** là quy ước phổ biến của ứng dụng, không phải cấu trúc tham số bắt buộc của RFC 3986.
- Hiểu sự khác nhau giữa **first value**, **last value**, **all values**, **từ chối trùng**, quy ước danh sách cách nhau bởi dấu phẩy và cú pháp có dấu ngoặc.
- Biết tách raw query trước khi decode để giữ nguyên dữ liệu chứa **&**, **=**, **+**, Unicode.
- Dùng Java, Spring Web và URLSearchParams đúng phạm vi khi xử lý query.
- Xử lý sự không nhất quán giữa client, gateway, cache và backend, đặc biệt với **HTTP Parameter Pollution (HPP)**.

## 1. Phân biệt path, query và tham số query

Một URL HTTP(S) có cấu trúc cơ bản:

~~~text
scheme://authority/path?query#fragment
~~~

Ví dụ:

~~~text
https://api.example.com:8443/search?q=http&tag=java&tag=network#results

scheme    = https
authority = api.example.com:8443
path      = /search
query     = q=http&tag=java&tag=network
fragment  = results
~~~

| Thành phần | Giá trị ví dụ | Vai trò |
|---|---|---|
| **Path** | **/search** | Định danh mục tiêu trong không gian route |
| **Query** | **q=http&tag=java&tag=network** | Chuỗi thông tin bổ sung của target URI |
| **Fragment** | **results** | Tham chiếu ở client, không gửi trong HTTP request target |

Ở nhiều API, query được parse thành các cặp:

~~~text
q   = http
tag = java
tag = network
~~~

Tuy nhiên, **cú pháp URI chỉ định nghĩa thành phần query là chuỗi ký tự**, không định nghĩa một map tham số duy nhất cho mọi ứng dụng. Một API có thể dùng cấu trúc khác với key=value; dấu **&**, **=**, dấu **;**, dấu **,**, cặp **[]** hoặc cách hiểu thứ tự đều cần được quy định bởi từng hệ thống.

### Tham số query không phải path variable

~~~text
GET /books/42?lang=vi&include=author HTTP/1.1
~~~

Một router có thể trích **42** từ route template **/books/{bookId}**; đó là **path variable**. **lang=vi** và **include=author** thường được diễn giải là các **query parameters**.

Đưa **bookId=42** vào query không tự động thay thế **/books/42** nếu server chỉ định nghĩa route theo path. **Đọc URL phải phân biệt phần nào là cú pháp của target, phần nào do ứng dụng tự định nghĩa**.

## 2. Bốn trạng thái: vắng mặt, không có dấu =, rỗng, có giá trị

Đây là nguồn lỗi rất thường gặp khi tích hợp API.

| Raw query hoặc URL | Hình thức | Điều có thể quan sát ở mức cú pháp |
|---|---|---|
| **/search** | Tham số q không xuất hiện | Không có thành phần query |
| **/search?** | Query xuất hiện nhưng rỗng | Có query rỗng; không có cặp key=value |
| **/search?q** | Có tên q nhưng không có dấu **=** | Cờ/bare key theo quy ước ứng dụng |
| **/search?q=** | Có q với chuỗi rỗng sau dấu **=** | Key có value rỗng |
| **/search?q=java** | Có q với giá trị | Value là java |
| **/search?q=java&q=** | q lặp và một value rỗng | Hai lần xuất hiện q |

**Vắng mặt** nghĩa là không có biểu diễn của tham số theo quy ước parser đang dùng. **Giá trị rỗng** là một giá trị có độ dài 0. **Bare key** là một cấu trúc trong raw query không có dấu **=**; nhiều form-style parser chuyển cả **q** và **q=** thành giá trị rỗng, nên có thể làm mất khác biệt này.

### 2.1. Không có query và query rỗng

~~~text
https://example.com/search
https://example.com/search?
~~~

Theo mô hình URI, hai chuỗi khác nhau: URL thứ nhất **không có** thành phần query, URL thứ hai có query **rỗng**. Ứng dụng thường xử lý giống nhau nhưng không thể mặc định điều đó cho **cache key, ký request, chuẩn hóa URL hay so sánh raw URI**.

### 2.2. Bare key và dấu = tường minh

~~~text
?debug
?debug=
~~~

Một API có thể chọn:

- **debug** biểu thị cờ được bật, còn **debug=** biểu thị giá trị rỗng;
- cả hai đều có nghĩa **debug=true**;
- cả hai đều có nghĩa chuỗi rỗng;
- chỉ nhận **debug=true|false**, từ chối hai cách viết trên.

Không có lựa chọn nào là cách hiểu duy nhất do HTTP bắt buộc. Nếu API cần phân biệt **bare** và **empty**, cần giữ cấu trúc raw query hoặc sử dụng parser bảo toàn trạng thái **có/không có dấu =**.

### 2.3. Thiếu, rỗng và chuỗi "null" khác nhau

~~~text
/search
/search?q=
/search?q=null
~~~

**q=null** chứa bốn ký tự **n**, **u**, **l**, **l** — không tự động là null của Java, JSON hoặc cơ sở dữ liệu. Tùy hợp đồng API, server có thể map các trạng thái thành **null**, giá trị mặc định, chuỗi rỗng hoặc lỗi validation. Không để tính năng chuyển đổi kiểu của framework âm thầm quyết định hợp đồng nghiệp vụ.

### 2.4. Tên tham số rỗng và các cặp rỗng

Các chuỗi như:

~~~text
?=value
?a=1&&b=2
?a=1&
?&
~~~

có thể hợp lệ ở lớp cú pháp URI nhưng **cách parse các cặp rỗng phụ thuộc ứng dụng**. Parser có thể giữ tên rỗng, bỏ các phần trống hoặc từ chối. Không nên mặc định rằng mọi backend đều chuẩn hóa chúng như nhau.

## 3. Một tên tham số có thể xuất hiện nhiều lần

Ví dụ:

~~~text
/books?tag=java&tag=http&tag=network
~~~

Một parser hỗ trợ multivalue có thể trả:

~~~text
tag -> ["java", "http", "network"]
~~~

Nhưng không phải API nào cũng chọn cách này. Có bốn chính sách phổ biến:

| Chính sách | Query **?tag=java&tag=http** | Trường hợp sử dụng |
|---|---|---|
| **First wins** | **tag=java** | Một số parser/handler chỉ lấy giá trị đầu |
| **Last wins** | **tag=http** | Một số cách chuyển sang map một giá trị |
| **Collect all** | **["java","http"]** | Bộ lọc có nhiều lựa chọn |
| **Reject duplicates** | Request không hợp lệ | Tham số phải xuất hiện tối đa một lần |

Không có quy tắc HTTP thống nhất yêu cầu mọi parser phải chọn **first**, **last** hay **all**. Việc một thư viện cụ thể lấy giá trị đầu cũng không có nghĩa gateway, framework khác hoặc cache sẽ làm tương tự.

### 3.1. Có phải thứ tự tham số lặp là quan trọng?

Hai query:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

là hai chuỗi query khác nhau. Với bộ lọc tập hợp **OR** không xét thứ tự, server có thể cho cùng kết quả. Với thao tác áp dụng bộ lọc theo thứ tự, ưu tiên giá trị đầu/cuối hoặc quy tắc chữ ký, chúng có thể khác nhau.

**Không tự ý sort hoặc loại bỏ tham số trùng** khi ký request, tính cache key hoặc chuyển tiếp qua proxy, trừ khi hợp đồng API xác định phép chuẩn hóa đó an toàn.

### 3.2. Giá trị trùng có cần khử trùng lặp?

~~~text
?tag=java&tag=java
~~~

Đây là hai lần xuất hiện tên **tag** dù value giống nhau. Server có thể khử trùng lặp trong logic lọc, giữ hai phần tử khi xử lý danh sách hoặc từ chối duplicate keys. Cần quy định rõ **thứ tự**, **trùng tên** và **trùng giá trị** là ba vấn đề riêng.

### 3.3. Một lần xuất hiện không giống hai lần xuất hiện

~~~text
?sort=price
?sort=price&sort=createdAt
~~~

API có thể cho phép danh sách nhiều khóa sắp xếp theo thứ tự. Khi đó chuỗi thứ hai có ý nghĩa “sắp theo price rồi createdAt”, khác hoàn toàn với cách dùng **last wins**. Thiết kế client và server phải bảo toàn đúng danh sách.

## 4. Nhiều cách biểu diễn danh sách, không có phép đồng nhất mặc định

Một danh sách hai tag có thể được biểu diễn theo nhiều quy ước:

~~~text
A. ?tag=java&tag=http
B. ?tag=java,http
C. ?tag[]=java&tag[]=http
D. ?tag[0]=java&tag[1]=http
E. ?tags=%5B%22java%22%2C%22http%22%5D
~~~

| Cách viết | Quy ước có thể dùng | Điều phải làm rõ |
|---|---|---|
| **A** | Cùng key xuất hiện nhiều lần | Giữ tất cả giá trị, thứ tự, duplicates |
| **B** | Danh sách cách nhau bằng dấu phẩy | Giá trị thật chứa dấu phẩy sẽ escape thế nào |
| **C** | Tên key có dấu ngoặc vuông | Parser/framework có hiểu **[]** đặc biệt không |
| **D** | Chỉ số trong tên key | Kiểu chỉ số, chỉ số thiếu, trùng index |
| **E** | JSON string được encode thành query value | Ai parse JSON, giới hạn kích thước, schema |

Các dấu ngoặc trong **tag[]** hoặc **tag[0]** không tự có ngữ nghĩa mảng theo RFC 3986. Với parser không hỗ trợ quy ước đó, tên key đơn giản là **tag[]** hoặc **tag[0]**; dấu ngoặc có thể được percent-encode trên đường truyền mà không đổi tên key sau decode phù hợp.

**Hãy ghi rõ một cách biểu diễn chuẩn trong API contract**, thay vì viết backend “hỗ trợ mọi kiểu” một cách tùy tiện. Hỗ trợ đồng thời nhiều định dạng có thể tạo ambiguity, đặc biệt khi kết hợp cache hoặc chữ ký request.

### Có cần dùng query để truyền mọi danh sách lớn?

Không. URL có giới hạn thực tế phụ thuộc client, server, proxy và hạ tầng, dù HTTP không đưa ra một giới hạn độ dài URL phổ quát cho mọi hệ thống. Nếu biểu thức lọc quá lớn hoặc phức tạp, API có thể thiết kế một request body với method phù hợp. Tuy nhiên, **POST có body không làm query biến mất**: một POST vẫn có thể có query trong target URI.

## 5. Chuẩn hóa hợp đồng API: ví dụ danh sách sách

Giả sử ta thiết kế endpoint:

~~~text
GET /v1/books
~~~

Một hợp đồng ví dụ có thể là:

| Tham số | Số lần xuất hiện | Khi thiếu | Khi rỗng | Ngữ nghĩa |
|---|---|---|---|---|
| **tag** | 0..n | Không lọc theo tag | **400** nếu bất kỳ tag nào rỗng | OR giữa các tag; khử trùng lặp trong ứng dụng |
| **q** | 0..1 | Không lọc theo từ khóa | **400** nếu q rỗng | Tìm kiếm theo từ khóa UTF-8 |
| **page** | 0..1 | Mặc định **1** | **400** | Số nguyên dương, bắt đầu từ 1 |
| **size** | 0..1 | Mặc định **20** | **400** | Số nguyên từ 1 đến 100 |
| **sort** | 0..n | Mặc định theo ID | **400** | Áp dụng các khóa theo thứ tự xuất hiện |
| **includeOutOfStock** | 0..1 | **false** | **400** | Chỉ nhận **true** hoặc **false** |

**Đây là hợp đồng minh họa của ứng dụng, không phải quy tắc HTTP bắt buộc.** Ta cố tình chọn chính sách cụ thể để hai phía không phải đoán.

### Request hợp lệ

~~~http
GET /v1/books?tag=java&tag=http&page=2&size=10 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Theo hợp đồng trên, server lọc tag **java OR http**, phân trang 2 với kích thước 10. Một response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"page":2,"size":10,"items":[{"id":42,"title":"HTTP"}]}
~~~

Response chỉ là ví dụ, không nói HTTP tự quy định nội dung **items**. Header Cache-Control được chọn theo chính sách của ứng dụng; dữ liệu cá nhân/quyền truy cập có thể cần chế độ cache khác.

### Request không hợp lệ theo hợp đồng ví dụ

~~~http
GET /v1/books?page=&tag=java&tag= HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Ứng dụng có thể trả:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"INVALID_QUERY","fields":["page","tag"]}
~~~

Mã **400** là lựa chọn minh họa cho validation ở đây. Một API khác có thể sử dụng các status code khác phù hợp với hợp đồng và ngữ nghĩa HTTP, ví dụ **422 Unprocessable Content** cho một số lỗi nội dung; không có status “tham số rỗng” được RFC tự động gán.

### Checklist để mô tả tham số

Với mỗi query parameter, nên có:

1. Tên phân biệt chữ hoa/thường thế nào?
2. Có được lặp không? Nếu lặp thì giữ **first**, **last**, **all** hay từ chối?
3. Thứ tự và giá trị trùng có mang ý nghĩa không?
4. Thiếu tham số được xử lý khác **param=** thế nào?
5. **param** không có dấu **=** có được nhận không?
6. Kiểu dữ liệu, giới hạn độ dài, giới hạn số giá trị, giá trị hợp lệ là gì?
7. Dùng UTF-8, percent-encoding và form encoding theo quy tắc nào?
8. Tham số có ảnh hưởng đến cache, chữ ký, redirect và quyền truy cập không?

**Văn bản hợp đồng API chính là nơi quyết định ngữ nghĩa**, thay vì để một thư viện parser ngầm quyết định.

## 6. Trước khi decode: giữ raw query và ranh giới tham số

Ví dụ raw query:

~~~text
q=a%26b&tag=C%2B%2B&tag=java&empty=&debug
~~~

Theo quy ước **&** ngăn cặp và **=** phân tách key/value, kết quả mong muốn:

~~~text
q     = "a&b"
tag   = "C++"
tag   = "java"
empty = ""       (có dấu =)
debug           (không có dấu =)
~~~

### 6.1. Không decode toàn raw query trước khi tách

Nếu giải mã thẳng:

~~~text
q=a&b&tag=C++&tag=java&empty=&debug
~~~

rồi tách theo dấu **&**, parser có thể nhầm **&** vốn là dữ liệu của q thành dấu phân cách một cặp khác.

Trình tự phù hợp cho một parser form-style có chủ đích:

1. Lấy **raw query** từ URI đã parse.
2. Tách các phần bằng dấu **& thô**.
3. Trong từng phần, tìm dấu **= thô đầu tiên**, ghi nhận có hay không có dấu này.
4. Decode **từng key và value** theo quy ước cụ thể.
5. Giữ một **danh sách cặp có thứ tự**, không lập tức biến thành map một giá trị.
6. Áp dụng chính sách riêng cho duplicate keys, bare keys, chuỗi rỗng, Unicode và validation.

### 6.2. Dấu + trong form encoding

Trong **application/x-www-form-urlencoded**, dấu **+** thô thường biểu diễn dấu cách. Dữ liệu dấu cộng thật cần dùng **%2B**.

~~~text
q=C%2B%2B+and+Java  ->  "C++ and Java"
~~~

Trong cú pháp URI chung, dấu **+** không tự động có nghĩa là dấu cách. Phải dùng decoder theo đúng hợp đồng ứng dụng, không trộn form decoder với URI decoder tùy ý.

### 6.3. Dấu = trong value

~~~text
q=a%3Db
~~~

Sau decode, value có thể là **a=b**. Nếu quy ước cho phép dấu **=** thô xuất hiện trong value, một parser thường tách tại **dấu = đầu tiên**; các dấu còn lại thuộc value. Nhưng API có thể chọn chính sách khác. Không tách bằng một phép split làm mất số lượng cặp hoặc cắt value thành nhiều mảnh không chủ đích.

### 6.4. Những chuỗi trống giữa dấu &

~~~text
?x=1&&y=2&
~~~

Một parser bảo toàn raw structure có thể lưu cả các phần tử rỗng. Parser khác có thể bỏ qua chúng. Hợp đồng API cần xác định có chấp nhận những dạng này không; nếu dùng chúng trong chữ ký hoặc kiểm tra an ninh, phải thống nhất cách canonicalize giữa gateway và backend.

## 7. Java: parse query thành danh sách, không làm mất tham số lặp

**java.net.URI** phân biệt query thô và query đã decode:

~~~java
import java.net.URI;

public class RawQueryDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/books?tag=java&tag=http&empty=&debug"
        );

        System.out.println(uri.getRawPath());
        // /books

        System.out.println(uri.getRawQuery());
        // tag=java&tag=http&empty=&debug

        System.out.println(uri.getQuery());
        // tag=java&tag=http&empty=&debug
    }
}
~~~

Ở ví dụ không có percent escapes, raw query và decoded query trông giống nhau. Nhưng với **q=a%26b**, **getQuery()** có thể trả **q=a&b**; nếu split chuỗi đó bằng **&** để tạo parameter map, ta sẽ làm sai dữ liệu. **getQuery() không có nghĩa là “đã parse thành cặp tham số”.**

### 7.1. Một parser nhỏ để minh họa hợp đồng form-style

Ví dụ sau viết cho **Java 11+**, giữ **thứ tự**, **duplicate keys** và thông tin **có/không có dấu =**. Đây là ví dụ minh họa parser đơn giản cho query theo quy ước được mô tả, không phải thư viện bảo mật đầy đủ cho mọi URI.

~~~java
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class RepeatedQueryDemo {
    static final class Pair {
        final String key;
        final String value;
        final boolean hasEquals;

        Pair(String key, String value, boolean hasEquals) {
            this.key = key;
            this.value = value;
            this.hasEquals = hasEquals;
        }
    }

    static List<Pair> parseFormStyle(String rawQuery) {
        List<Pair> result = new ArrayList<>();
        if (rawQuery == null || rawQuery.isEmpty()) {
            return result;
        }

        for (String part : rawQuery.split("&", -1)) {
            int equalsAt = part.indexOf('=');
            boolean hasEquals = equalsAt >= 0;

            String rawKey = hasEquals
                ? part.substring(0, equalsAt) : part;
            String rawValue = hasEquals
                ? part.substring(equalsAt + 1) : "";

            String key = URLDecoder.decode(
                rawKey, StandardCharsets.UTF_8
            );
            String value = URLDecoder.decode(
                rawValue, StandardCharsets.UTF_8
            );
            result.add(new Pair(key, value, hasEquals));
        }

        return result;
    }

    public static void main(String[] args) {
        URI uri = URI.create(
            "https://example.com/search"
            + "?tag=java&tag=http&empty=&debug&q=a%26b"
        );

        for (Pair p : parseFormStyle(uri.getRawQuery())) {
            System.out.println(
                p.key + " = " + p.value
                + " (hasEquals=" + p.hasEquals + ")"
            );
        }
    }
}
~~~

Đầu ra:

~~~text
tag = java (hasEquals=true)
tag = http (hasEquals=true)
empty =  (hasEquals=true)
debug =  (hasEquals=false)
q = a&b (hasEquals=true)
~~~

**Điểm quan trọng:**

- **split("&", -1)** tách theo ký tự ampersand thô, giữ cả phần rỗng nếu xuất hiện.
- **indexOf('=')** ghi nhận dấu bằng đầu tiên để phân biệt **debug** và **debug=**.
- **URLDecoder** giải mã từng key/value theo form encoding UTF-8, không giải mã cả URI trước.
- **List<Pair>** giữ hai lần xuất hiện **tag**; nếu chuyển ngay sang **Map<String,String>**, ít nhất một giá trị có thể bị mất.
- Query không có và query rỗng đều tạo danh sách rỗng trong parser này, nhưng **URI.getRawQuery()** cho phép phân biệt giá trị **null** và chuỗi **""** trước khi parse.

Trong sản phẩm thực tế, ưu tiên parser của HTTP framework có hỗ trợ giới hạn kích thước, xử lý lỗi percent-encoding/UTF-8, số lượng tham số và chính sách trùng. Với API yêu cầu phân biệt chính xác **bare** và **empty**, cần đảm bảo parser đang dùng giữ thông tin này.

### 7.2. Không encode cả URL bằng URLEncoder

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class QueryBuildDemo {
    public static void main(String[] args) {
        String tag1 = "C++";
        String tag2 = "java & http";

        String query = "tag="
            + URLEncoder.encode(tag1, StandardCharsets.UTF_8)
            + "&tag="
            + URLEncoder.encode(tag2, StandardCharsets.UTF_8);

        URI target = URI.create(
            "https://api.example.com/books?" + query
        );

        System.out.println(target.getRawQuery());
        // tag=C%2B%2B&tag=java+%26+http
    }
}
~~~

Chỉ **giá trị** được encode theo form-style trong ví dụ. Các ký tự **?**, **&**, **=** dùng làm cú pháp được giữ đúng chỗ. Nếu truyền một query value đã percent-encode vào một URI component builder định quote lại dữ liệu raw, dấu **%** có thể thành **%25**, gây double-encoding.

### 7.3. getParameter và getParameterValues trong Servlet

Với ứng dụng dựa trên Servlet API, cách đọc raw query và query parameters có thể khác:

~~~java
import jakarta.servlet.http.HttpServletRequest;

public class ServletQueryExample {
    void inspect(HttpServletRequest request) {
        String rawQuery = request.getQueryString();
        String[] tags = request.getParameterValues("tag");
        String oneTag = request.getParameter("tag");

        // rawQuery: dữ liệu query chưa được parser tham số
        // tags: có thể chứa nhiều giá trị của cùng key
        // oneTag: chỉ cung cấp một giá trị
    }
}
~~~

**getParameterValues("tag")** là cách phù hợp hơn nếu hợp đồng cho phép tag lặp. Khi cần phân biệt **bare key** với **key=** hoặc kiểm tra raw query phục vụ chữ ký, chỉ xem parameter map có thể không đủ.

Một số Servlet/framework có thể kết hợp **query parameters** với **form parameters trong request body** trong API parameter chung, tùy loại request và cấu hình. Nếu cần phân biệt nguồn dữ liệu, phải xác định rõ ranh giới **URI query** và **body** thay vì dựa vào tên phương thức getParameter.

## 8. Spring Web: nhận một giá trị và nhiều giá trị

Trong Spring MVC, **@RequestParam** thường được dùng để bind request parameters. Với một request GET, chúng thường đến từ query string.

Ví dụ:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookQueryController {
    @GetMapping("/books")
    public Map<String, Object> listBooks(
        @RequestParam(name = "tag", required = false)
        List<String> tags,
        @RequestParam(name = "page", defaultValue = "1")
        int page
    ) {
        return Map.of(
            "tags", tags == null ? List.of() : tags,
            "page", page
        );
    }
}
~~~

Với request:

~~~http
GET /books?tag=java&tag=http&page=2 HTTP/1.1
Host: localhost:8080
Accept: application/json
~~~

Spring có thể bind nhiều giá trị **tag** vào một **List<String>** theo các cơ chế binding của framework. Khả năng chuyển một chuỗi phân cách bằng dấu phẩy thành danh sách có thể còn phụ thuộc conversion service và phiên bản/cấu hình; muốn hợp đồng **chỉ chấp nhận repeated keys**, hãy kiểm tra và ràng buộc rõ hành vi ở API.

### 8.1. MultiValueMap cho cấu trúc nhiều giá trị

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookFilterController {
    @GetMapping("/book-filters")
    public Map<String, Object> filters(
        @RequestParam MultiValueMap<String, String> parameters
    ) {
        List<String> tags = parameters.getOrDefault(
            "tag", List.of()
        );
        return Map.of(
            "tagValues", tags,
            "tagPresent", parameters.containsKey("tag")
        );
    }
}
~~~

**MultiValueMap** thể hiện rõ một key có thể đi với nhiều values, tránh làm mất dữ liệu khi chuyển thẳng sang **Map<String,String>**. Nhưng ngay cả MultiValueMap cũng có thể **không bảo toàn** ranh giới raw **?debug** so với **?debug=**, tùy parser.

### 8.2. Required, defaultValue và chuỗi rỗng

Các thuộc tính của **@RequestParam** như **required**, **defaultValue** và các bộ chuyển đổi kiểu có thể ảnh hưởng cách framework xử lý tham số thiếu hoặc rỗng. Ví dụ **defaultValue** của Spring có thể được áp dụng khi tham số **không xuất hiện hoặc có giá trị rỗng**, chứ không nhất thiết chỉ khi thiếu.

Nếu nghiệp vụ cần phân biệt:

~~~text
?search     -> cờ không có dấu bằng
?search=    -> giá trị rỗng có dấu bằng
không có search -> không được yêu cầu tìm kiếm
~~~

thì annotation/parameter binding thông thường có thể không đủ. Cần đọc raw query hoặc xây bộ phân tích thích hợp, rồi xác thực các trạng thái theo contract.

**Không nên dùng defaultValue để vô tình hợp nhất mọi trạng thái** nếu API đã cam kết chúng khác nhau.

## 9. Browser: URLSearchParams và những giới hạn của nó

Trên web, **URLSearchParams** hỗ trợ repeated parameters:

~~~javascript
const url = new URL(
  "https://example.com/books?tag=java&tag=http&empty=&debug"
);

console.log(url.searchParams.getAll("tag"));
// ["java", "http"]

console.log(url.searchParams.get("tag"));
// "java" (giá trị đầu tiên)

console.log(url.searchParams.has("empty"));
// true

console.log(url.searchParams.get("empty"));
// ""

console.log(url.searchParams.has("missing"));
// false
~~~

### append và set không giống nhau

~~~javascript
const params = new URLSearchParams();

params.append("tag", "java");
params.append("tag", "http");
console.log(params.getAll("tag"));
// ["java", "http"]

params.set("tag", "network");
console.log(params.getAll("tag"));
// ["network"]
~~~

**append** thêm một lần xuất hiện mới; **set** đặt giá trị của key và loại bỏ các lần xuất hiện trùng theo hành vi của API. Nếu một bộ lọc yêu cầu giữ tất cả tags, dùng **set** trong vòng lặp là một lỗi thường gặp.

### Bare key và empty value có thể bị hợp nhất

~~~javascript
const params = new URLSearchParams("debug&empty=&tag=java");

console.log(params.get("debug")); // ""
console.log(params.get("empty")); // ""
console.log(params.toString());
// debug=&empty=&tag=java
~~~

**URLSearchParams** parse **debug** và **debug=** thành value rỗng như nhau trong ví dụ, nên khi serialize lại nó có thể viết **debug=**. Nếu chữ ký request hoặc hợp đồng API cần giữ chính xác dấu **=** ban đầu, không nên cho URL đi qua một bộ serialize có thể mất thông tin đó.

### UTF-8 và encoding

~~~javascript
const params = new URLSearchParams();
params.append("tag", "C++");
params.append("q", "cà phê");
console.log(params.toString());
// tag=C%2B%2B&q=c%C3%A0+ph%C3%AA
~~~

Dấu cách thành **+** theo quy ước form-urlencoded của URLSearchParams. Không suy ra mọi API luôn chấp nhận **+** tương đương **%20**; hợp đồng encoding có thể quy định khác.

## 10. Query trong HTTP/1.1, HTTP/2 và HTTP/3

Với:

~~~text
https://api.example.com:8443/books?tag=java&tag=http&debug#results
~~~

một HTTP/1.1 GET trực tiếp origin có thể là:

~~~http
GET /books?tag=java&tag=http&debug HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Trong **origin-form**, request target chứa **path và nguyên thành phần query**; fragment **#results** không được gửi. Header **Host** mang authority tương ứng. **GET** là method, **Accept** là header, không phải query parameter.

HTTP/2 dùng pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /books?tag=java&tag=http&debug
accept: application/json
~~~

HTTP/3 sử dụng ngữ nghĩa pseudo-header tương tự. **Đổi phiên bản HTTP không đưa ra một quy tắc mới rằng tag lặp phải lấy đầu/cuối**; quyết định này vẫn thuộc parser/hợp đồng ứng dụng.

### Query có thể có ở POST hoặc các method khác

~~~http
POST /books/search?view=compact HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

tag=java&tag=http&q=C%2B%2B
~~~

Trong ví dụ, **view=compact** thuộc query của **target URI**, còn **tag=...&q=...** xuất hiện trong **request body** dạng form-urlencoded. Framework có thể cung cấp các API truy cập parameter được gộp từ các nguồn này; ứng dụng phải xác định rõ nơi nào được quyền cung cấp **tag** và xử lý thế nào nếu cùng tên xuất hiện ở cả query và body.

**Không có quy tắc GET = query và POST = body.** Query và body là hai bộ phận độc lập của request, và method quy định ngữ nghĩa thao tác.

## 11. Query, cache và sự khác biệt giữa các cách serialize

HTTP cache có thể lưu hoặc tái sử dụng response theo quy tắc HTTP caching. Khóa cache chính thường gắn với **method** và **target URI**; một số request header có thể tham gia chọn biến thể theo **Vary**.

Hai target:

~~~text
GET /books?tag=java&tag=http
GET /books?tag=http&tag=java
~~~

có raw query khác nhau. Dù API lọc theo tập hợp tag và có thể cho cùng body, cache **không được tự suy rằng hai chuỗi này tương đương theo nghiệp vụ**. Một phép chuẩn hóa tùy tiện ở CDN/gateway có thể làm sai cache key hoặc làm mất thứ tự tham số quan trọng.

### Các cặp cần thận trọng

| URL hoặc query 1 | URL hoặc query 2 | Có thể khác nhau ở đâu |
|---|---|---|
| **/books** | **/books?** | Không có query và query rỗng |
| **?debug** | **?debug=** | Bare key và key có giá trị rỗng |
| **?tag=java** | **?tag=java&tag=java** | Số lần xuất hiện |
| **?tag=java&tag=http** | **?tag=http&tag=java** | Thứ tự |
| **?q=C%2B%2B** | **?q=C++** | Dấu cộng literal so với form decoding |
| **?q=a%26b** | **?q=a&b** | Dữ liệu ampersand so với dấu phân cách |

**Một ứng dụng có thể chủ động chuẩn hóa** các dạng này nếu đã thiết kế ngữ nghĩa tương ứng, nhưng cần thực hiện nhất quán giữa client, application, cache, ký request và các tầng proxy. Không dùng quy tắc “chỉ path mới quan trọng cho cache”.

### Query không mặc nhiên làm response không cache được

URL có query vẫn có thể có response được cache theo quy định và header phù hợp:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[]}
~~~

Ví dụ chỉ minh họa cú pháp; trong hệ thống có quyền truy cập cá nhân, việc dùng **public** có thể không phù hợp. Khả năng cache phụ thuộc method, status, cache directives, Authorization, Vary và ngữ cảnh. **Không đánh đồng query lặp với chỉ thị cấm cache**.

### Origin và CORS không xét query

Trong mô hình same-origin của trình duyệt, origin dựa trên **scheme, hostname và effective port**. Hai URL khác query vẫn có thể cùng origin:

~~~text
https://api.example.com/books?tag=java
https://api.example.com/books?tag=http
~~~

Nhưng **cùng origin không có nghĩa cùng target URI**. CORS và cache là hai cơ chế khác nhau: một cơ chế xem quyền truy cập liên origin, cơ chế kia xử lý tái sử dụng HTTP response.

## 12. Redirect và reference chỉ thay query

Trong HTTP redirect, header **Location** có thể chứa URI reference tương đối. Ví dụ client đang gọi:

~~~text
https://api.example.com/books?tag=java&tag=http
~~~

và nhận:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: ?page=2
Content-Length: 0
~~~

Khi resolve **?page=2** theo request URI, URL đích sẽ là:

~~~text
https://api.example.com/books?page=2
~~~

**Query mới thay thế query cũ** trong phép resolve này; không có thao tác tự gộp thêm **tag=java&tag=http**. Nếu muốn giữ tag, server cần chỉ định Location thể hiện chúng, ví dụ:

~~~http
Location: ?tag=java&tag=http&page=2
~~~

Trong ví dụ này, các tham số lặp thuộc query của **URL mới**. Client theo redirect sẽ gửi một HTTP request tiếp theo nếu chính sách của nó cho phép. **307/308** giữ nguyên method khi redirect; **301/302/303** có các ngữ nghĩa khác về cách xử lý method.

### Không tự merge query vào Location bằng phép nối chuỗi

Những hành vi tưởng tiện lợi như nối **"&" + oldQuery** vào Location có thể:

- tạo duplicate keys không mong muốn;
- vô tình giữ lại token hoặc bộ lọc không được phép;
- phá hỏng dấu **?**, **#** hoặc encoding;
- khiến redirect sang origin khác nhận dữ liệu cũ;
- tạo chữ ký/canonical URI khác.

Hãy **resolve Location**, parse URL cuối cùng rồi áp dụng chính sách redirect, thay vì kết hợp các chuỗi query bằng một quy tắc không thuộc hợp đồng.

## 13. Query và lựa chọn representation của response

Query thường tác động đến kết quả truy vấn hoặc cách trình bày dữ liệu, nhưng **không thay thế HTTP headers** như **Accept**, **Accept-Language**, **If-None-Match**.

~~~http
GET /books?tag=java&tag=http&include=author HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

Trong ví dụ:

- **tag** xuất hiện hai lần, có thể được API diễn giải thành nhiều bộ lọc.
- **include=author** có thể điều khiển phần dữ liệu mở rộng.
- **Accept: application/json** là mong muốn về định dạng representation.
- **Accept-Language: vi** đề xuất ngôn ngữ ưu tiên.

Server có thể xét cả URL, method, headers và trạng thái dữ liệu để quyết định status/representation. Không có quy tắc “query lặp → Content-Type dạng array” hoặc “query rỗng → luôn trả 404”.

### Giá trị query ảnh hưởng ETag và conditional request thế nào?

Nếu hai query trả hai representation khác nhau, các validator như **ETag** cần tuân theo ngữ nghĩa tài nguyên/representation tương ứng. Một client có thể gửi:

~~~http
GET /books?tag=java HTTP/1.1
Host: api.example.com
If-None-Match: "books-java-v3"
~~~

Server có thể trả **304 Not Modified** nếu điều kiện hợp lệ theo representation hiện tại. Nếu đổi query thành **tag=http**, client không nên mặc định dùng validator hoặc cache entry của query cũ như thể cùng target URI.

## 14. Bảo mật: HTTP Parameter Pollution (HPP)

**HTTP Parameter Pollution** là tên gọi cho những rủi ro khi request chứa tham số trùng hoặc biểu diễn không rõ ràng mà các thành phần hệ thống **diễn giải khác nhau**.

Ví dụ:

~~~text
GET /action?mode=read&mode=write
~~~

Giả sử một gateway chỉ kiểm tra giá trị **đầu tiên** (**mode=read**), còn backend lại dùng **giá trị cuối cùng** (**mode=write**). Hai tầng đã không thống nhất ý nghĩa request. Đây là lỗi thiết kế và xác thực, không phải “HTTP cho phép mode=write” hay một quy tắc chuẩn nào.

### Những kiểu không nhất quán cần kiểm tra

1. **First vs last:** một tầng lấy giá trị đầu, tầng khác lấy cuối.
2. **Single vs multi:** gateway chỉ nhìn một giá trị, backend dùng toàn bộ danh sách.
3. **Bare vs empty:** một tầng xem **flag** là true, tầng khác xem giá trị rỗng là false.
4. **Tên tham số viết hoa:** một tầng so **Role** và **role** như nhau, tầng khác phân biệt.
5. **Dấu phân cách:** một tầng chỉ hiểu **&**, tầng khác còn hiểu một cú pháp phân cách khác.
6. **Percent decoding:** một tầng giải mã **%26** trước khi parse, tầng khác parse trước khi decode.
7. **Query vs form body:** middleware kiểm tra query nhưng framework bind giá trị từ form body có cùng key.
8. **Chuẩn hóa proxy/cache:** CDN loại bỏ hoặc sắp xếp duplicate keys, còn backend cần thứ tự.

Các tình huống này có thể làm sai validation, authorization, caching, routing hoặc tính chữ ký. Không nên khắc phục bằng cách chỉ “xóa duplicate keys ở một lớp” mà không xác định hành vi của toàn chuỗi xử lý.

### Chính sách an toàn cho tham số nhạy cảm

Với tham số **id**, **role**, **redirectUrl**, **amount** hoặc giá trị điều khiển nghiệp vụ:

- Nếu API chỉ cho phép một giá trị, **từ chối mọi lần lặp** thay vì tùy tiện lấy first/last.
- Parse query theo **một quy ước rõ ràng** trước khi thực hiện validation.
- Kiểm tra **đích đã parse** tại điểm sẽ thực sự được backend dùng.
- Đảm bảo gateway, application, cache và thành phần ký request có cùng quy tắc canonicalization.
- Đặt giới hạn số tham số, số lần lặp một key và tổng chiều dài query.
- Không dùng dữ liệu đã decode nhiều lần để vượt qua bước kiểm tra trước.

Nếu cần một danh sách thật, hãy **công khai danh sách được cho phép** và cách xử lý duplicates; không chuyển một giá trị đáng lẽ đơn thành list chỉ vì parser hỗ trợ.

### Query rỗng vẫn có thể nguy hiểm nếu chuyển kiểu không rõ ràng

~~~text
?limit=
?limit=0
?limit
~~~

Ba hình thức này không tương đương một cách tự động. Một codebase có thể chuyển chuỗi rỗng thành 0; một codebase khác dùng default 100; một chỗ có thể bỏ qua. Với những tham số hạn mức, phân quyền hoặc số lượng hàng trả về, sự khác biệt có thể ảnh hưởng đáng kể đến ứng dụng.

**Hãy validate trạng thái trước khi convert kiểu**, hoặc dùng một parser đã có hợp đồng chuyển đổi đúng như dự kiến.

## 15. Phân biệt lỗi URL, lỗi HTTP và lỗi ứng dụng

Nếu API trả kết quả sai, không nên đổ lỗi cho DNS hoặc TLS trước khi kiểm tra request target. Hãy phân biệt:

| Triệu chứng | Tầng có thể liên quan | Cần kiểm tra |
|---|---|---|
| Không phân giải hostname | DNS | Tên host, resolver, môi trường mạng |
| Connection refused/timeout | TCP/QUIC và port | Endpoint có lắng nghe đúng cổng không |
| TLS handshake thất bại | HTTPS/TLS | Chứng chỉ, scheme/port, cấu hình bảo mật |
| HTTP **404** | HTTP routing/ứng dụng | Path, route và logic tài nguyên |
| HTTP **400** | HTTP request/validation | Raw query, duplicate keys, rỗng, kiểu dữ liệu |
| HTTP **422** | Validation theo hợp đồng ứng dụng | Dữ liệu đã parse nhưng không xử lý được theo quy tắc |
| HTTP **414 URI Too Long** | Giới hạn request target | Query quá dài hoặc quá nhiều dữ liệu |
| Trả bộ lọc sai | Query parser/business logic | First/last/all, tham số lặp và encoding |
| Redirect mất bộ lọc | URI reference resolution | Location query có thay query cũ không |
| Cache trả sai dữ liệu | Cache canonicalization | Query order, duplicates, Vary, cache directives |

**Không có một mã HTTP riêng cho “tag lặp không hợp lệ”**. API chọn mã phù hợp với ngữ nghĩa và contract, rồi cung cấp response body hữu ích để client sửa request.

### Cách quan sát bằng curl

Các lệnh minh họa có thể chạy trên môi trường phù hợp:

~~~bash
curl -v 'https://example.com/books?tag=java&tag=http'
curl -v 'https://example.com/books?tag='
curl -v 'https://example.com/books?tag'
curl -v 'https://example.com/books?q=a%26b'
~~~

Kết quả HTTP thực tế phụ thuộc server và không được dùng để suy ra quy tắc của API khác. Tham số **-v** hỗ trợ kiểm tra request/response và thông tin kết nối; không chia sẻ output chứa token, cookie hoặc dữ liệu nhạy cảm. Trên PowerShell có thể gọi **curl.exe** để tránh nhầm với alias của shell.

### Quy trình debug query một cách nhất quán

1. **Lấy URL thực sự được gửi**, không chỉ URL mà code “dự định” tạo.
2. Parse URI để kiểm tra path, **raw query** và fragment.
3. Ghi lại số lần xuất hiện từng key, **thứ tự**, trạng thái bare/empty/missing.
4. So sánh quy ước encode/decode: UTF-8, **%26**, **%3D**, **%2B**, **+**, duplicate values.
5. So với **API contract**: required, default, value type, multiplicity, error policy.
6. Kiểm tra proxy/gateway và framework có diễn giải khác nhau không.
7. Nếu có HTTP response, đọc status, headers, body và log phù hợp.
8. Nếu có redirect/cache/chữ ký, xác minh target URI cuối cùng và canonicalization.

### Bảo vệ thông tin nhạy cảm

**Tham số query không phải nơi lý tưởng để đặt mật khẩu hoặc access token**; URL có thể xuất hiện trong access log, lịch sử trình duyệt, giám sát hoặc được chia sẻ. Encode giá trị không làm nó bí mật. **Path cũng có thể bị log**, nên chuyển bí mật từ query sang path không phải giải pháp. Dùng HTTPS cùng cơ chế xác thực, header và chính sách lưu log phù hợp.

## 16. Bài tập thực hành có đáp án

### Bài 1 — Nhận diện trạng thái tham số

Phân loại bốn raw URL:

~~~text
A. /search
B. /search?q
C. /search?q=
D. /search?q=java
~~~

**Đáp án:** A: q không xuất hiện; B: q xuất hiện nhưng không có dấu **=**; C: q có giá trị rỗng tường minh; D: q có giá trị **java**. Nhiều parser hợp nhất B và C, nhưng chuỗi raw không giống nhau.

### Bài 2 — Có query hay không?

**/books** và **/books?** có phải cùng một chuỗi target URI không?

**Đáp án:** **Không.** URL đầu không có thành phần query; URL sau có query rỗng. Ứng dụng có thể xử lý giống nhau, nhưng không được suy ra raw URL tương đương trong mọi hợp đồng và chữ ký.

### Bài 3 — Query lặp

Nếu một parser dùng chính sách **collect all**, **?tag=java&tag=http** cho kết quả gì?

**Đáp án:** Danh sách **["java","http"]** cho key **tag**, không phải một chuỗi duy nhất hoặc hai key khác tên.

### Bài 4 — First wins, last wins

Với **?mode=read&mode=write**, first-wins và last-wins khác nhau ra sao?

**Đáp án:** First-wins chọn **read**; last-wins chọn **write**. Không có quy tắc chung của HTTP bắt buộc chọn một trong hai. Tham số nghiệp vụ phải định nghĩa rõ, tốt nhất từ chối duplicate nếu chỉ chấp nhận một giá trị.

### Bài 5 — Thứ tự tham số

Hai query **?sort=price&sort=date** và **?sort=date&sort=price** có bắt buộc tương đương không?

**Đáp án:** **Không.** Nếu API áp dụng nhiều khóa sắp xếp theo thứ tự, chúng có thể khác nhau. Không tự sort query trước khi hiểu hợp đồng.

### Bài 6 — Các biểu diễn danh sách

Có thể chắc chắn **?tag=java&tag=http** giống **?tag=java,http** không?

**Đáp án:** **Không.** Một dạng dùng key lặp, dạng kia dùng value chứa dấu phẩy. Server chỉ xem tương đương nếu API contract định nghĩa vậy.

### Bài 7 — Dấu ngoặc vuông

**?tag[]=java&tag[]=http** có bắt buộc được hiểu là mảng bởi mọi HTTP server không?

**Đáp án:** **Không.** Theo URI chung, dấu ngoặc trong tên key không tự làm nó thành mảng; đây là quy ước của một số framework/ứng dụng.

### Bài 8 — Encode ký tự ampersand

Muốn một tham số **q** có value **a&b**, raw query nên là **q=a&b** hay **q=a%26b** nếu parser dùng **&** để tách cặp?

**Đáp án:** **q=a%26b**. **%26** là dấu ampersand thuộc dữ liệu value. Cần tách query raw trước khi decode.

### Bài 9 — Dấu cộng trong form

Muốn truyền đúng value **C++** bằng form encoding, dùng **tag=C++** hay **tag=C%2B%2B**?

**Đáp án:** **tag=C%2B%2B** vì dấu **+** thô thường được form decoder hiểu là dấu cách.

### Bài 10 — Bare và empty trong URLSearchParams

Với **new URLSearchParams("debug&empty=")**, các giá trị **get("debug")** và **get("empty")** thường là gì?

**Đáp án:** Cả hai thường là chuỗi rỗng **""**. Parser này không giữ khác biệt có/không có dấu **=** trong cách truy cập giá trị thông thường.

### Bài 11 — append và set

Trên URLSearchParams, gọi **append("tag","java")** rồi **append("tag","http")** có giống gọi **set("tag","java")** rồi **set("tag","http")** không?

**Đáp án:** **Không.** append giữ hai lần xuất hiện; set lần sau thay giá trị key và loại bỏ các bản trùng, kết quả chỉ còn **http**.

### Bài 12 — Java getRawQuery

Với URI **https://example.com/search?q=a%26b**, vì sao không lấy **getQuery()** rồi split theo **&**?

**Đáp án:** getQuery trả chuỗi decoded **q=a&b**; dấu **&** lúc này vốn là dữ liệu q. Cần split raw query rồi decode từng value.

### Bài 13 — POST và query

Trong request **POST /search?view=compact** có body **tag=java&tag=http**, **view** thuộc query hay body?

**Đáp án:** **view=compact** thuộc target URI query; **tag=...** trong ví dụ thuộc request body form-urlencoded. Framework có thể gộp khi đọc parameters, nhưng hai nguồn dữ liệu vốn khác nhau.

### Bài 14 — Cache key

Một cache được phép gộp mọi **/books?tag=X** thành một entry chỉ vì path giống nhau không?

**Đáp án:** **Không nên.** Target URI có cả query; dữ liệu có thể khác nhau theo tag. Phải tuân thủ cache semantics và mọi phép canonicalization hợp lệ.

### Bài 15 — Redirect chỉ có query

Client gọi **https://example.com/books?tag=java&tag=http**, server trả **Location: ?page=2**. URL đích sau resolve là gì?

**Đáp án:** **https://example.com/books?page=2**. Query mới thay query cũ, không tự giữ hai tag.

### Bài 16 — Duplicate key và authorization

Gateway dùng giá trị **đầu tiên** của **mode**, backend dùng giá trị **cuối cùng**. Vì sao đây là thiết kế có rủi ro?

**Đáp án:** Hai tầng kiểm tra và thực thi các ý nghĩa khác nhau của cùng request, có thể dẫn tới bypass validation/authorization. Cần thống nhất parser hoặc từ chối duplicate cho key chỉ cho phép một giá trị.

### Bài 17 — Missing và default

API định nghĩa **page** mặc định là 1 khi thiếu, nhưng **page=** là lỗi 400. Framework tự gán default cho cả hai trường hợp có đáp ứng hợp đồng không?

**Đáp án:** **Không.** Nếu framework hợp nhất missing và empty thành cùng default, ứng dụng cần bổ sung validation hoặc parse dữ liệu raw để tuân thủ hợp đồng đã công bố.

### Bài 18 — Tên tham số phân biệt chữ hoa

**?Tag=java&tag=http** có mặc nhiên là hai lần xuất hiện của một key không?

**Đáp án:** **Không.** Raw names khác nhau. Hợp đồng API quyết định có chuẩn hóa chữ hoa/thường không; không nên để gateway và backend dùng hai quy tắc khác nhau.

### Bài 19 — Giá trị rỗng trong danh sách

Hợp đồng minh họa yêu cầu mọi **tag** không rỗng. **?tag=java&tag=** hợp lệ không?

**Đáp án:** **Không**, theo hợp đồng minh họa, vì một phần tử tag có giá trị rỗng; server nên trả lỗi validation như 400 thay vì âm thầm bỏ qua phần tử sai.

### Bài 20 — Viết HTTP request target

URL người dùng mở:

~~~text
https://api.example.com:8443/books?tag=java&tag=http&empty=#intro
~~~

Hãy viết GET request line và Host header của HTTP/1.1 khi gọi origin server.

**Đáp án:**

~~~http
GET /books?tag=java&tag=http&empty= HTTP/1.1
Host: api.example.com:8443
~~~

Fragment **#intro** không xuất hiện trong request target; query chứa hai lần **tag** và một **empty=**.

## 17. Tổng kết và quy tắc thực hành

~~~text
Raw URL: /books?tag=java&tag=http&empty=&debug
              |        |         |       |
              +--------+         |       +-- Bare key, không có dấu =
                  tag lặp         +---------- Value rỗng, có dấu =

HTTP target URI -> Raw query -> Tách cặp theo cú pháp đã thống nhất
                                    |
                                    v
                              Decode từng key/value
                                    |
                                    v
                        Giữ danh sách + thứ tự + trạng thái
                                    |
                                    v
                      Áp dụng contract và validation
~~~

**Tham số lặp, tham số rỗng và bare parameter không có ngữ nghĩa đồng nhất ở mọi ứng dụng.** RFC định nghĩa cú pháp query trong URI; cách tách thành key/value, chọn first/last/all, xử lý dấu **=**, dấu **+**, duplicate keys và defaults phụ thuộc API contract và các thư viện liên quan.

Ba việc quan trọng nhất khi xây HTTP client-server:

1. **Định nghĩa hợp đồng rõ ràng:** multiplicity, required/optional, empty/missing, duplicate policy, order, validation, kiểu dữ liệu và encoding.
2. **Giữ thông tin trước khi diễn giải:** parse raw URI, tách query đúng quy ước, decode từng key/value, và chỉ sau đó mới tạo cấu trúc dữ liệu nghiệp vụ.
3. **Đảm bảo các tầng đồng thuận:** client, gateway, framework, cache, redirect và chữ ký request phải cùng hiểu một target URI. Nếu có tham số điều khiển nghiệp vụ chỉ được phép xuất hiện một lần, từ chối duplicate thường an toàn và rõ ràng hơn việc tùy tiện chọn first/last.

Khi chẩn đoán lỗi HTTP, hãy kiểm tra **raw request target** trước rồi mới phân tích status, headers, body, redirect hoặc cache. Điều này giúp phân biệt lỗi parsing và URL với lỗi DNS/TLS, method hay business logic.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): thành phần query, percent-encoding và sự khác biệt giữa cấu trúc URI với quy ước ứng dụng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, status, redirection và Location.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header **:path**.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): primary cache key, Vary và cache semantics.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URLSearchParams, application/x-www-form-urlencoded và URL serialization.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html), [URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html) và [URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html): các thao tác phân tích URI và form values.
- [Jakarta Servlet API — HttpServletRequest](https://jakarta.ee/specifications/servlet/): raw query và getParameterValues.
- [Spring Framework — @RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html): request parameter binding trong Spring MVC.


