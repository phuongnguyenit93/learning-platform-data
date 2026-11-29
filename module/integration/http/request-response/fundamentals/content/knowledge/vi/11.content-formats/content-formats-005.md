# Mã hóa biểu mẫu application/x-www-form-urlencoded

Khi người dùng nhấn **Gửi** trên một biểu mẫu HTML, hoặc khi một HTTP client gửi các cặp tên–giá trị tới server, dữ liệu có thể được biểu diễn bằng định dạng `application/x-www-form-urlencoded`. Đây là kiểu mã hóa quen thuộc của các form đơn giản và của nhiều chuỗi tham số truy vấn (query string), nhưng nó có những quy tắc riêng về dấu cách, dấu `+`, ký tự `&`, dấu `=` và ký tự Unicode.

Bài học thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response, URL và method xác định nơi gửi và thao tác; `Content-Type` mô tả request body; status code và response headers cho biết kết quả. Bài này giải thích cách **serialize và parse dữ liệu form**, lựa chọn giữa GET và POST, xử lý UTF-8, kiểm tra với Java, JavaScript và `curl`, cũng như phân tích lỗi và rủi ro thường gặp.

## 1. application/x-www-form-urlencoded là gì?

Định dạng `application/x-www-form-urlencoded` chuyển một tập hợp cặp **tên = giá trị** thành chuỗi các byte, theo quy tắc:

- Một cặp có dạng `name=value`.
- Các cặp nối với nhau bằng dấu `&`.
- Tên và giá trị được mã hóa riêng: ký tự không nằm trong tập được giữ nguyên sẽ chuyển thành dạng percent-encoding `%HH` theo byte; dấu cách thành `+`.
- Các giá trị có thể trùng tên và xuất hiện nhiều lần; thứ tự các cặp vẫn tồn tại trên đường truyền.

Ví dụ dữ liệu ban đầu:

| Tên trường | Giá trị |
|---|---|
| `name` | `Nguyễn An` |
| `city` | `Hà Nội` |
| `note` | `a+b & c=d` |

Biểu diễn `application/x-www-form-urlencoded` tương ứng khi dùng UTF-8 là:

```text
name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i&note=a%2Bb+%26+c%3Dd
```

Đây là **nội dung đã mã hóa**, không phải một câu chữ thông thường. Client và server cần thống nhất cách hiểu để khôi phục các tên/giá trị ban đầu.

Ví dụ một HTTP request POST (bỏ qua các header về độ dài do thư viện HTTP thường tự tính):

```http
POST /contacts HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i&note=a%2Bb+%26+c%3Dd
```

Ở đây `Content-Type` chỉ **định dạng request body**; `Accept: application/json` cho biết client muốn nhận response JSON. Hai header này có mục đích khác nhau.

## 2. Dấu phân cách và quy tắc mã hóa ký tự

Cú pháp khái quát:

```text
name1=value1&name2=value2&name3=value3
  │      │   │
  │      │   └─ Bắt đầu cặp tiếp theo
  │      └─ Giá trị của cặp hiện tại
  └─ Tên trường
```

Cần phân biệt **ký tự điều khiển cú pháp** với những ký tự là **dữ liệu bên trong giá trị**:

| Ký tự gốc trong tên/giá trị | Biểu diễn khi form-encode (UTF-8) | Giải thích |
|---|---|---|
| `A`, `z`, `7` | `A`, `z`, `7` | Chữ số và chữ cái ASCII thường được giữ nguyên |
| Dấu cách | `+` | Quy tắc riêng của form-url-encoding |
| Dấu `+` | `%2B` | Tránh bị hiểu nhầm thành dấu cách |
| Dấu `&` | `%26` | Tránh bị hiểu là ngăn cách các trường |
| Dấu `=` | `%3D` | Tránh bị hiểu là ranh giới tên–giá trị |
| Dấu `%` | `%25` | Tránh bị hiểu là mở đầu chuỗi `%HH` |
| Dấu `/` | `%2F` | Không giữ nguyên như khi dùng trong một số thành phần URL |
| Dấu `~` | `%7E` | Form encoding có tập ký tự giữ nguyên riêng |
| Dấu `*` | `*` | Có thể được giữ nguyên theo thuật toán form-url-encoding |
| `à` | `%C3%A0` | Ký tự Unicode được mã hóa UTF-8 thành hai byte `C3 A0` |
| `🍵` | `%F0%9F%8D%B5` | Một Unicode code point có thể thành bốn byte UTF-8 |

Trong quy tắc form-url-encoding dựa trên UTF-8, tập ký tự ASCII thường được giữ nguyên gồm chữ cái, chữ số, `*`, `-`, `.` và `_`. Các byte khác được percent-encode thành `%HH` với hai chữ số hex.

**Không phải cứ nhìn thấy `%20` hoặc `+` là mọi nơi trong URL đều diễn giải giống nhau.** Dấu `+` có ý nghĩa đặc biệt là *khoảng trắng* khi dùng parser của `application/x-www-form-urlencoded`, còn trong **đường dẫn URL (path)**, dấu `+` thông thường là ký tự dấu cộng. `%20` cũng biểu diễn khoảng trắng theo percent-encoding, nhưng bộ serialize form chuẩn dùng `+`.

### Trình tự mã hóa đúng

Giả sử giá trị là `Cà phê & trà`. Với UTF-8:

1. Lấy chuỗi Unicode `Cà phê & trà`.
2. Encode thành byte UTF-8. Chẳng hạn `à` → `C3 A0` và `ê` → `C3 AA`.
3. Giữ các byte thuộc nhóm ký tự được phép giữ nguyên.
4. Chuyển byte của dấu cách thành `+`; byte còn lại cần escape thành `%HH`.
5. Ghép tên và giá trị bằng `=`, rồi ghép các cặp bằng `&`.

Kết quả:

```text
q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

**Percent-encoding diễn ra trên byte, không phải bằng cách thay trực tiếp một ký tự Unicode bằng `%` và mã code point của nó.** Một ký tự có thể tạo ra nhiều bộ ba `%HH`.

## 3. Giải mã: làm ngược lại, đúng thứ tự

Khi server nhận:

```text
note=a%2Bb+%26+c%3Dd
```

Nó cần khôi phục tên `note` và giá trị `a+b & c=d`.

Quy trình giải mã về mặt logic:

1. Chia chuỗi thành các **cặp** tại dấu `&` chưa được mã hóa.
2. Với mỗi cặp, tách **tại dấu `=` đầu tiên** để lấy tên và giá trị.
3. Với từng tên và giá trị, diễn giải dấu `+` thành dấu cách.
4. Diễn giải từng `%HH` thành byte tương ứng.
5. Giải mã các byte bằng bộ mã ký tự đã được thỏa thuận, thường là UTF-8.
6. Chuyển các cặp vào cấu trúc dữ liệu ứng dụng, **giữ được những tên xuất hiện nhiều lần**.

Không nên percent-decode **toàn bộ chuỗi trước khi tách cặp**. Nếu làm vậy, `%26` trong giá trị sẽ biến thành `&` và bị chia nhầm thành tham số mới; `%3D` cũng có thể bị hiểu nhầm là dấu phân cách tên–giá trị.

### Ba bẫy kinh điển

| Dữ liệu muốn truyền | Chuỗi đã form-encode | Nếu giải mã sai |
|---|---|---|
| `a b` | `a+b` | Có thể bỏ sót dấu cách |
| `a+b` | `a%2Bb` | Có thể đánh mất dấu cộng |
| `a&b=c` | `a%26b%3Dc` | Có thể xuất hiện trường giả nếu tách sau khi decode |

Một parser theo chuẩn có thể xử lý cả cặp không có dấu `=` như một tên với giá trị rỗng; nhiều thư viện cũng xử lý `flag` và `flag=` khá giống nhau. Tuy nhiên **trường vắng mặt**, **trường có giá trị rỗng**, và **trường có chuỗi `"null"`** vẫn là những trường hợp nghiệp vụ khác nhau.

Các chuỗi percent-escape không hợp lệ hoặc byte không hợp lệ theo encoding có thể bị **thay thế ký tự** hoặc bị **từ chối**, tùy parser và hợp đồng API. Không nên giả định mọi thư viện đều báo cùng một lỗi.

## 4. Biểu mẫu HTML sử dụng định dạng này thế nào?

HTML form đơn giản:

```html
<form action="/search" method="get" accept-charset="UTF-8">
  <label>
    Từ khóa
    <input type="text" name="q" value="Cà phê & trà">
  </label>
  <input type="hidden" name="page" value="1">
  <button type="submit">Tìm kiếm</button>
</form>
```

Với method GET, trình duyệt có thể điều hướng tới URL chứa query:

```text
/search?q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&page=1
```

Các cặp form được đưa vào **query của URL** thay vì gửi thành body của một request POST. Phần query vẫn dùng quy tắc form-url-encoding khi được tạo từ biểu mẫu này.

Nếu đổi thành POST:

```html
<form action="/contacts" method="post"
      enctype="application/x-www-form-urlencoded"
      accept-charset="UTF-8">
  <input name="name" value="Nguyễn An">
  <input name="city" value="Hà Nội">
  <button type="submit">Gửi</button>
</form>
```

Trình duyệt thường tạo request có dạng:

```http
POST /contacts HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i
```

Trong ví dụ, `api.example.test` và đường dẫn là địa chỉ giả định. Việc `method="post"` hoặc `method="get"` quyết định vị trí dữ liệu trong HTTP; `enctype` quyết định **kiểu biểu diễn body khi form được gửi dưới dạng request có body**.

### Trường nào được gửi?

Không phải mọi element nằm trong `<form>` đều thành cặp tên–giá trị. Theo quy tắc HTML form submission, chỉ những điều khiển đủ điều kiện đóng góp dữ liệu:

- Element cần có tên `name` phù hợp; `id` riêng lẻ không tự trở thành tên tham số.
- Phần tử bị `disabled` thông thường không được gửi.
- Checkbox/radio **không được chọn** thường không tạo cặp dữ liệu.
- Một nhóm checkbox cùng tên có thể tạo **nhiều cặp trùng tên**.
- Giá trị rỗng có thể vẫn được gửi dưới dạng `name=`.
- Nút submit có tên thường chỉ đóng góp dữ liệu khi chính nút đó được dùng để gửi biểu mẫu.

Ví dụ hai ô checkbox cùng tên `tag` được chọn:

```text
tag=http&tag=java
```

Đây là hai giá trị `tag`, không phải lỗi giao thức. Một số framework map thành list/array, nhưng một số lại lấy giá trị đầu, cuối hoặc xử lý theo chính sách khác. Vì thế API cần quy định **có cho phép tên trùng lặp hay không**.

### GET và POST khác nhau ở đâu?

| Thuộc tính | Form GET | Form POST dùng urlencoded |
|---|---|---|
| Vị trí dữ liệu form | Query string trong URL đích | Body của request |
| `Content-Type` mô tả body form | Thường không có body form để khai báo | `application/x-www-form-urlencoded` |
| URL chứa tham số | Có | Không bắt buộc; URL vẫn có thể có query riêng |
| Truy cập bằng bookmark/link | Phù hợp với tìm kiếm, lọc, phân trang | Không biểu diễn thao tác chỉ bằng bookmark |
| Ý nghĩa HTTP | GET là phương thức an toàn theo ngữ nghĩa, dùng để truy xuất | POST thường dùng khi gửi dữ liệu để được xử lý |
| Vấn đề nhạy cảm | Query dễ xuất hiện trong lịch sử, log, liên kết chia sẻ | Body cũng cần HTTPS và chính sách bảo vệ/log phù hợp |

**Không nên dùng GET để thực hiện thao tác thay đổi trạng thái** như chuyển tiền, đổi mật khẩu hay xóa dữ liệu. Điều này xuất phát từ ngữ nghĩa **method GET là safe**, không phải vì percent-encoding có đặc tính bảo vệ dữ liệu.

## 5. Không đánh đồng form-urlencoded với query string nói chung

Một URL có thể chứa:

```text
https://example.test/search?q=a+b&tag=http
```

Khi query này được xử lý bằng parser `application/x-www-form-urlencoded`, `q` có giá trị `a b`. Nhưng `query` theo cú pháp URI nói chung **không tự áp đặt** rằng tất cả chương trình phải diễn giải `+` thành dấu cách. Đây là quy ước gắn với cách tạo và parse form data, `URLSearchParams` và nhiều thư viện web.

Ví dụ:

| Ngữ cảnh | Cách đọc ký tự `+` |
|---|---|
| Giá trị form-urlencoded `q=a+b` | `q` = `a b` |
| Giá trị form-urlencoded `q=a%2Bb` | `q` = `a+b` |
| URL path `/files/a+b.txt` | `+` là dấu cộng trong path |
| Chuỗi URL thô được xử lý bằng parser riêng | Phụ thuộc quy tắc parser/hợp đồng |

Đừng lấy hàm form-decoder để giải mã **toàn bộ URL**, đặc biệt là path. Java `URLDecoder` mang ngữ nghĩa `application/x-www-form-urlencoded`, không phải bộ giải mã URL tổng quát cho mọi thành phần URI.

Tương tự, `URLEncoder` của Java không phải hàm “mã hóa toàn bộ URL”: nếu gọi nó trên `https://example.test/a/b`, các dấu `:` và `/` sẽ bị escape và làm thay đổi cấu trúc URL. Chỉ nên dùng trên **từng tên/giá trị form**, rồi ghép vào đúng thành phần URL cần dùng.

## 6. UTF-8, charset và ký tự tiếng Việt

Khi form chứa Unicode, cần đồng ý **bộ mã ký tự dùng để biến chuỗi thành byte trước khi percent-encode**. Với dữ liệu mới, **UTF-8** là lựa chọn phù hợp và là cách `URLSearchParams` hoạt động theo chuẩn URL hiện đại.

Ví dụ với `Hà Nội`:

```text
H         à           (space)   N   ộ           i
48        C3 A0       20        4E  E1 BB 99    69    (byte UTF-8, hex)
H         %C3%A0      +         N   %E1%BB%99    i    (form-encoded)
```

Kết quả: `H%C3%A0+N%E1%BB%99i`.

### Có cần thêm `charset=UTF-8` vào Content-Type?

Trong thực tế, một số HTTP client gửi:

```http
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
```

nhằm công bố ý định dùng UTF-8. Nhiều framework hiểu tham số này; một số quy trình form HTML lại gửi `application/x-www-form-urlencoded` mà không kèm tham số charset, trong khi encoding được xác định theo thuật toán submission của HTML. **Đừng giả định mọi server tuân theo cùng một cách xác định charset chỉ từ header này**.

Điều chắc chắn cần làm ở cả hai phía là **thống nhất encoding trong hợp đồng API**. Với hệ thống mới, nên dùng UTF-8 cho dữ liệu form; khi nhận dữ liệu cũ, kiểm tra quy tắc form, cấu hình ứng dụng, khai báo charset và byte thực tế.

Trong môi trường HTML, `accept-charset="UTF-8"` chỉ định encoding biểu mẫu và nên thống nhất với encoding trang; trình duyệt hiện đại ưu tiên UTF-8. Trường ẩn `_charset_` có thể được HTML form submission sử dụng để truyền tên encoding được chọn trong một số ngữ cảnh; đây không phải cơ chế thay thế cho việc hai bên cấu hình encoding đúng.

**Mã hóa form khác mã hóa bảo mật.** Percent-encoding không mã hóa bí mật, không che giấu password hay token, không nén dữ liệu và không chứng minh tính toàn vẹn. Muốn bảo vệ thông tin trên đường truyền, dùng **HTTPS**, xác thực và chính sách log phù hợp.

## 7. Mã hóa và giải mã với Java

Java có hai lớp trong `java.net` dành cho dữ liệu form:

- `URLEncoder`: mã hóa một **tên hoặc giá trị** theo quy tắc `application/x-www-form-urlencoded`.
- `URLDecoder`: giải mã một tên hoặc giá trị đã form-encode.

Ví dụ Java 11+:

```java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormEncodingExample {
    public static void main(String[] args) {
        String value = "a+b & Cà phê";

        String encoded = URLEncoder.encode(
            value, StandardCharsets.UTF_8
        );
        String decoded = URLDecoder.decode(
            encoded, StandardCharsets.UTF_8
        );

        System.out.println(encoded);
        // a%2Bb+%26+C%C3%A0+ph%C3%AA
        System.out.println(decoded);
        // a+b & Cà phê
    }
}
```

Đoạn code phân biệt rõ `+` gốc (thành `%2B`) với dấu cách gốc (thành `+`). `URLDecoder` sẽ giải mã `%2B` về dấu cộng và `+` về khoảng trắng.

### Tạo body form với nhiều cặp

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class FormBodyExample {
    static String formPart(String text) {
        return URLEncoder.encode(text, StandardCharsets.UTF_8);
    }

    static String pair(String name, String value) {
        return formPart(name) + "=" + formPart(value);
    }

    public static void main(String[] args) {
        String body =
            pair("name", "Nguyễn An") + "&" +
            pair("city", "Hà Nội") + "&" +
            pair("note", "a+b & c=d");

        System.out.println(body);
        // name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i&note=a%2Bb+%26+c%3Dd
    }
}
```

Trong ví dụ, **mã hóa từng tên và từng giá trị trước khi ghép**; không đưa nguyên cả body đã ghép vào `URLEncoder.encode` lần nữa, vì khi đó `&` và `=` giữa các trường sẽ bị mã hóa và server có thể chỉ thấy một giá trị.

### Gửi body form qua Java HttpClient

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class FormPostExample {
    static String enc(String s) {
        return URLEncoder.encode(s, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        String form =
            "name=" + enc("Nguyễn An") +
            "&city=" + enc("Hà Nội");

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/contacts"))
            .header(
                "Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8"
            )
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                form, StandardCharsets.US_ASCII
            ))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println(response.statusCode());
        System.out.println(response.headers()
            .firstValue("Content-Type").orElse("(không có)"));
        System.out.println(response.body());
    }
}
```

Chuỗi `form` sau khi được `URLEncoder` mã hóa đúng UTF-8 chỉ còn các ký tự ASCII, nên `BodyPublishers.ofString(form, US_ASCII)` giữ đúng byte của chuỗi đã mã hóa. Có thể dùng UTF-8 cho chuỗi ASCII đó với kết quả byte tương đương. Lựa chọn `BodyHandlers.ofString(UTF_8)` trong ví dụ phù hợp nếu **response là JSON UTF-8** theo RFC 8259; ứng dụng thực tế cần xem status và `Content-Type` trước khi xử lý response như JSON.

Các host `example.test` trong bài chỉ minh họa và không phải API sẵn có.

## 8. JavaScript: URLSearchParams và fetch

Trong trình duyệt và môi trường JavaScript hiện đại, `URLSearchParams` là công cụ tiện để tạo và đọc dữ liệu form:

```javascript
const params = new URLSearchParams();
params.append("name", "Nguyễn An");
params.append("note", "a+b & c=d");
params.append("tag", "http");
params.append("tag", "java");

console.log(params.toString());
// name=Nguy%E1%BB%85n+An&note=a%2Bb+%26+c%3Dd&tag=http&tag=java

console.log(params.get("note"));
// a+b & c=d

console.log(params.getAll("tag"));
// ["http", "java"]
```

`append()` giữ được **cặp trùng tên**, còn `get()` lấy giá trị đầu tiên theo API này. Nếu hợp đồng cho phép nhiều giá trị, dùng `getAll()` hoặc duyệt từng cặp; đừng chuyển ngay vào một object chỉ có một giá trị cho mỗi key nếu cần giữ trùng lặp.

### Gửi form bằng fetch

```javascript
const form = new URLSearchParams({
  name: "Nguyễn An",
  city: "Hà Nội"
});

const response = await fetch("/api/contacts", {
  method: "POST",
  headers: {
    Accept: "application/json"
  },
  body: form
});

console.log(response.status, response.headers.get("content-type"));
```

Khi truyền một đối tượng `URLSearchParams` làm `body`, Fetch sẽ serialize theo `application/x-www-form-urlencoded` và tự đặt `Content-Type` thích hợp nếu người gọi chưa đặt. Không cần tự nối chuỗi `&` và `=`, cũng không cần tự percent-encode từng giá trị đã đưa vào `URLSearchParams`.

Nếu dữ liệu đến từ một HTML form:

```javascript
const formElement = document.querySelector("#contact-form");
const params = new URLSearchParams(new FormData(formElement));

await fetch(formElement.action, {
  method: "POST",
  body: params
});
```

Cách trên phù hợp cho các form **chỉ có giá trị văn bản**. Nếu form chứa file cần tải lên dưới dạng byte, hãy dùng `FormData` trực tiếp với `multipart/form-data` và để trình duyệt đặt boundary.

### Bẫy double encoding

```javascript
const params = new URLSearchParams();

// ĐÚNG: đưa giá trị gốc cho thư viện:
params.append("q", "Cà phê");

// SAI: tự percent-encode rồi tiếp tục nhờ URLSearchParams encode:
params.append("wrong", "C%C3%A0+ph%C3%AA");

console.log(params.toString());
// q=C%C3%A0+ph%C3%AA&wrong=C%25C3%25A0%2Bph%25C3%25AA
```

Tình trạng `%` bị biến thành `%25` cho thấy dữ liệu có thể đã bị encode **hai lần**. Một ứng dụng chỉ nên có **một tầng chịu trách nhiệm mã hóa đúng từng thành phần**.

## 9. Thực hành với curl

### Gửi một form POST

```bash
curl -i 'https://api.example.test/contacts' \
  -H 'Accept: application/json' \
  --data-urlencode 'name=Nguyễn An' \
  --data-urlencode 'city=Hà Nội' \
  --data-urlencode 'note=a+b & c=d'
```

Với `--data-urlencode`, curl mã hóa phần giá trị tương ứng theo cú pháp của tùy chọn rồi gửi request POST; dữ liệu có dấu cách, dấu cộng, dấu `&` và ký tự tiếng Việt được xử lý theo byte của đầu vào. Hãy đảm bảo shell/terminal chuyển cho curl đúng byte UTF-8.

`curl --data-urlencode` không phải công cụ tự chuyển đổi mọi encoding cũ thành UTF-8; nó mã hóa **byte đầu vào**. Muốn gửi tiếng Việt đúng, dữ liệu nguồn phải thực sự ở encoding mà server mong đợi.

### Gửi form GET

```bash
curl -i -G 'https://api.example.test/search' \
  --data-urlencode 'q=Cà phê & trà' \
  --data-urlencode 'page=1'
```

Tùy chọn `-G`/`--get` đưa các cặp được chỉ định vào **query URL** thay vì body POST. `--data-urlencode` tiếp tục đảm nhiệm percent-encoding tên/giá trị theo cách sử dụng của curl.

### Gửi body đã encode sẵn

```bash
curl -i 'https://api.example.test/contacts' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-binary 'name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i'
```

`--data-binary` gửi nội dung đối số như byte đã cung cấp; **nó không tự form-encode dữ liệu cho bạn**. Khi tự dựng body, trách nhiệm encode đúng từng tên/giá trị thuộc về ứng dụng. Đừng nhập `name=Nguyễn An` vào `--data-binary` rồi giả định curl tự chuyển `Nguyễn An` sang form-urlencoded.

### Quan sát bằng trình duyệt

Mở **Developer Tools → Network**, chọn request và kiểm tra:

- **Request Method**, **Request URL**: form có đi bằng GET hay POST?
- **Request Headers → Content-Type**: request body có đúng `application/x-www-form-urlencoded`?
- **Query String Parameters** hoặc **Form Data/Payload**: thư viện có hiển thị dữ liệu đã decode không? Nếu nghi ngờ, xem bản raw hoặc byte gốc.
- **Response Status**, **Response Content-Type**, **Response Body**: server đã trả JSON, HTML hay thông báo lỗi?

Công cụ phát triển thường hiển thị **giá trị đã giải mã**, vì vậy cần phân biệt phần giao diện đang thấy với chuỗi `%HH` thực tế được truyền.

## 10. Dữ liệu urlencoded, JSON và multipart khác nhau ra sao?

Ba định dạng rất hay xuất hiện ở phía client:

| Tiêu chí | `application/x-www-form-urlencoded` | `application/json` | `multipart/form-data` |
|---|---|---|---|
| Cấu trúc trực tiếp | Danh sách cặp tên–giá trị | Object, array và giá trị JSON | Nhiều part, mỗi part có header/body riêng |
| Loại giá trị | Chủ yếu là chuỗi văn bản | Number, boolean, null, string, object, array | Có thể gồm trường văn bản và dữ liệu file |
| Cặp trùng tên | Có thể xuất hiện tự nhiên | Tên property trùng không nên được dùng để biểu diễn multi-value | Có thể có nhiều part cùng `name` |
| Mã hóa ký tự | Form encoding và percent-encoding | JSON UTF-8 theo RFC 8259 | Quy tắc encoding tùy part/biểu mẫu |
| File nhị phân lớn | Không thuận tiện | Cần cách biểu diễn khác, ví dụ base64 (tăng kích thước) | Phù hợp hơn |
| `Content-Type` mẫu | `application/x-www-form-urlencoded` | `application/json` | `multipart/form-data; boundary=...` |

Ví dụ cùng một thông tin:

```text
name=Nguy%E1%BB%85n+An&active=true
```

và:

```json
{"name":"Nguyễn An","active":true}
```

Trong form-urlencoded, `active=true` là **chuỗi ký tự `"true"`** sau khi decode; ứng dụng cần chuyển đổi thành boolean nếu hợp đồng yêu cầu. Trong JSON, `true` không có dấu nháy kép là kiểu boolean của JSON. Đây là khác biệt quan trọng khi validate và xử lý nghiệp vụ.

### Tên dạng `items[]` có đặc biệt không?

`tags[]=http&tags[]=java` và `tags[0]=http&tags[1]=java` là **quy ước** mà một số backend/framework dùng để biểu diễn array hay object lồng nhau. Bản thân `application/x-www-form-urlencoded` chỉ mô tả cặp tên–giá trị; nó không định nghĩa chuẩn chung rằng dấu `[]` sẽ biến thành array, hoặc `user.name` sẽ biến thành object lồng nhau.

Nếu cần dữ liệu có cấu trúc sâu, hãy cân nhắc JSON hoặc định nghĩa chính xác quy ước đặt tên và cách parse ở cả hai phía.

## 11. Các lỗi HTTP thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `415 Unsupported Media Type` | Endpoint chỉ nhận JSON nhưng client gửi form-urlencoded, hoặc ngược lại | Kiểm tra hợp đồng API, `Content-Type` và body thật |
| `400 Bad Request` | Form thiếu trường bắt buộc, percent-escape lỗi hoặc server không parse được request | Kiểm tra giá trị raw, log parse và validation phía server |
| `413 Content Too Large` | Body form vượt giới hạn nhận | Giảm dữ liệu, tăng giới hạn hợp lý hoặc chọn cơ chế truyền phù hợp |
| `414 URI Too Long` | GET form đưa quá nhiều dữ liệu vào URL | Rút gọn query hoặc chuyển sang POST nếu ngữ nghĩa/hợp đồng cho phép |
| Chữ tiếng Việt bị lỗi | Byte/charset không thống nhất | Kiểm tra encoding lúc tạo form và lúc server decode |
| Dấu `+` biến thành dấu cách | Gửi dấu cộng nguyên dạng trong dữ liệu form | Encode dấu cộng thành `%2B` bằng thư viện |
| Kết quả chỉ còn một giá trị `tag` | Backend đã làm mất cặp trùng tên | Dùng API nhận nhiều giá trị hoặc quy định một giá trị duy nhất |
| `%25`, `%2520` xuất hiện trong dữ liệu | Encode nhiều lần hoặc decode thiếu lần | Xác định tầng duy nhất chịu trách nhiệm encode/decode |
| API trả HTML thay vì JSON | Redirect đến trang đăng nhập, lỗi proxy, hoặc server không hỗ trợ response JSON | Kiểm tra status, redirect, `Accept` và `Content-Type` response |
| Trường form biến mất | Input bị disabled, thiếu `name` hoặc checkbox chưa chọn | Kiểm tra quy tắc HTML successful controls và payload thực tế |

**`Content-Type` chỉ định định dạng; nó không tự encode dữ liệu.** Nếu body là JSON nhưng header lại khai báo form-urlencoded, server có quyền từ chối hoặc parser có thể hiểu sai. Khi sửa, phải điều chỉnh **cả header, byte body và hợp đồng endpoint**.

### Redirect sau khi submit form

Một luồng phổ biến:

```http
POST /orders HTTP/1.1
Content-Type: application/x-www-form-urlencoded

product=42&quantity=2
```

Sau khi xử lý, server có thể trả:

```http
HTTP/1.1 303 See Other
Location: /orders/123
```

Client sau đó thực hiện GET tới `/orders/123`. Đây là mẫu **Post/Redirect/Get** giúp tránh việc người dùng refresh trang và gửi lại thao tác POST một cách vô tình.

Đừng nhầm điều này với `307 Temporary Redirect` hoặc `308 Permanent Redirect`, những mã redirect được định nghĩa để giữ nguyên method khi client tự chuyển hướng. Việc gửi lại request body phải theo đúng ngữ nghĩa redirect và chính sách HTTP client.

## 12. Bảo mật và xác thực dữ liệu form

Percent-encoding chỉ giúp biểu diễn ký tự trong một cú pháp có dấu phân cách. Nó **không** bảo vệ tính bí mật hoặc tính toàn vẹn. Các biện pháp quan trọng:

1. **Dùng HTTPS.** GET query vẫn có thể xuất hiện trong URL, lịch sử trình duyệt, log máy chủ và nơi sao chép liên kết; POST body cũng có thể bị ghi log ở client/server/proxy. Tránh đặt token/password trong query.
2. **Giới hạn kích thước và số lượng cặp.** Một request có hàng nghìn key hoặc các giá trị cực lớn có thể gây tốn CPU/RAM khi parse.
3. **Kiểm tra tên trùng lặp.** Nếu chỉ cho phép một `role` hoặc `amount`, hãy quy định xử lý khi client gửi `role=user&role=admin`. Các tầng proxy, framework và code ứng dụng có thể chọn giá trị khác nhau, dẫn đến **HTTP parameter pollution**.
4. **Validate kiểu và nghiệp vụ.** Sau giải mã, các giá trị form vẫn là string; `price=-1`, `quantity=abc` hoặc giá trị quá dài cần được từ chối theo hợp đồng.
5. **Escape khi hiển thị.** Dữ liệu giải mã có thể chứa thẻ HTML hoặc ký tự đặc biệt; không đưa trực tiếp vào HTML không an toàn.
6. **Bảo vệ CSRF khi cần.** Nếu ứng dụng dùng cookie đăng nhập và form có thao tác thay đổi trạng thái, áp dụng token CSRF hoặc cơ chế bảo vệ tương ứng, kết hợp kiểm tra Origin/Referer và chính sách cookie thích hợp.
7. **Không decode tùy tiện nhiều lần.** Nếu tầng proxy và ứng dụng giải mã khác số lần, có thể xuất hiện sai lệch khi kiểm tra dữ liệu hoặc thực thi thao tác.

Phân tích form phải được thực hiện bởi parser tin cậy và hợp đồng thống nhất; không tự viết parser bằng chuỗi `split("&")`/`split("=")` rồi bỏ qua edge case hoặc giới hạn đầu vào.

## 13. Thực hành đọc request–response

Giả sử client muốn tìm sách với từ khóa `HTTP & Java`:

```http
GET /books?q=HTTP+%26+Java&page=2 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Nếu endpoint dùng query parser theo form encoding, server đọc được:

```text
q    = HTTP & Java
page = 2
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"query":"HTTP & Java","page":2,"items":[]}
```

Điều cần nhìn thấy:

- Query nằm trong **request target**, vì vậy không có form body phải được parse ở ví dụ GET.
- `Accept: application/json` nêu mong muốn về response; `Content-Type: application/json` ở response nói dữ liệu thực tế là JSON.
- `page=2` ban đầu chỉ là chuỗi; server chuyển thành số theo contract rồi kiểm tra phạm vi hợp lệ.
- Cache cho request GET còn phụ thuộc URI đầy đủ (bao gồm query), response headers và chính sách cache; hai giá trị `q` khác nhau thường tương ứng các kết quả khác nhau.
- Nếu server trả `302` đến trang đăng nhập hoặc `400` với body HTML, client cần xem status và `Content-Type` trước khi gọi JSON parser.

Với request POST gửi form, các quy tắc decode cặp tên–giá trị **giữ nguyên**, nhưng chúng áp dụng lên **body**, và `Content-Type` của request phải đúng với body thực tế.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Muốn truyền giá trị `C++` trong tham số form `lang`, body phải viết thế nào?

**Đáp án:** `lang=C%2B%2B`. Nếu viết `lang=C++`, parser form sẽ giải hai dấu `+` thành hai khoảng trắng.

**Câu 2.** Body `name=An+Nguy%E1%BB%85n` sau giải mã UTF-8 có giá trị `name` là gì?

**Đáp án:** `An Nguyễn`. Dấu `+` trở thành khoảng trắng; `%E1%BB%85` là các byte UTF-8 của `ễ`.

**Câu 3.** Vì sao cần chia chuỗi thành cặp trước khi percent-decode dữ liệu?

**Đáp án:** Vì `%26` bên trong giá trị là dữ liệu dấu `&`. Decode toàn chuỗi rồi mới chia theo `&` sẽ tạo trường giả.

**Câu 4.** Gửi `tag=http&tag=java` có phải form-urlencoded không hợp lệ?

**Đáp án:** Không. Định dạng cho phép tên lặp lại. Backend phải quy định nhận một hay nhiều giá trị.

**Câu 5.** Có nên dùng `URLEncoder.encode("https://example.test/a/b", UTF_8)` để tạo URL?

**Đáp án:** Không. `URLEncoder` encode **thành phần tên/giá trị form**, không phải toàn bộ URL; nó sẽ escape cả các ký tự có ý nghĩa cấu trúc như `:` và `/`.

**Câu 6.** Request gửi `Content-Type: application/x-www-form-urlencoded` nhưng body là `{"name":"An"}`. Vì sao server có thể trả `400` hoặc `415`?

**Đáp án:** Header và body không khớp hợp đồng: body là cú pháp JSON, còn header nói form-urlencoded. Server có thể không hỗ trợ loại body được khai báo hoặc không đọc được dữ liệu yêu cầu. Cần thống nhất định dạng gửi.

**Câu 7.** Form có file nhị phân cần upload. Nên dùng urlencoded hay multipart?

**Đáp án:** Thông thường dùng `multipart/form-data` và để thư viện HTTP thiết lập `boundary`. Urlencoded phù hợp dữ liệu cặp tên–giá trị dạng văn bản; không phù hợp truyền byte file trực tiếp theo mẫu form thông thường.

**Câu 8.** Dùng POST urlencoded có tự bảo vệ password khỏi bị đọc trộm không?

**Đáp án:** Không. Percent-encoding không phải mã hóa bảo mật. Cần HTTPS và chính sách xử lý dữ liệu nhạy cảm; POST body cũng có thể bị ghi log trong một số hệ thống.

## Ghi nhớ

- **`application/x-www-form-urlencoded`** biểu diễn danh sách cặp tên–giá trị với `=` và `&`; dấu cách trong tên/giá trị thành **`+`**, dấu cộng thật thành **`%2B`**.
- Percent-encoding áp dụng trên **byte của encoding**, phổ biến là UTF-8. Dữ liệu Unicode cần được encode và decode bằng quy tắc thống nhất.
- Với **GET form**, dữ liệu thường nằm trong **query URL**; với **POST form**, dữ liệu thường nằm trong **request body**, cùng header `Content-Type: application/x-www-form-urlencoded`.
- **Mã hóa từng tên và giá trị trước khi ghép**; khi giải mã, phải tách cặp/trường đúng cách rồi mới decode. Tránh double encoding và không dùng form decoder cho toàn bộ URL.
- `URLEncoder`/`URLDecoder` của Java, `URLSearchParams` của JavaScript và `curl --data-urlencode` hỗ trợ thao tác đúng quy tắc.
- Sau khi parse, dữ liệu vẫn cần **validation, kiểm tra tên trùng lặp, bảo vệ CSRF/HTTPS** nếu phù hợp; percent-encoding không cung cấp bảo mật.

### Tài liệu tham khảo

- [WHATWG URL Standard — application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded)
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [RFC 9110 — HTTP Semantics: request methods, Content-Type, status và redirect](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html)
- [MDN — Sending form data](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Sending_and_retrieving_form_data)
- [Java SE — URLEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html)
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams)
