# Trường lặp, danh sách giá trị và giới hạn khi gộp trường

Khi đọc HTTP request–response, chúng ta thường thấy một trường xuất hiện một lần, ví dụ `Accept: application/json`. Tuy nhiên, cùng **tên trường (field name)** có thể xuất hiện trên nhiều dòng, đôi khi với các giá trị khác nhau. Một số trường được thiết kế để biểu diễn **danh sách giá trị**, nên nhiều dòng có thể được kết hợp; một số khác phải giữ từng dòng riêng; và với vài trường, lặp giá trị sai có thể khiến client, proxy và server hiểu thông điệp không nhất quán.

Đây là bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình từ URL, method, header và body của request đến status code, header và body của response, việc hiểu đúng trường lặp giúp phân tích **content negotiation**, **cache**, **redirect**, **xác thực**, **phiên bản giao thức** và **lỗi truyền tải**. Bài học tập trung vào câu hỏi: *Khi nào nhiều dòng cùng tên được xem là một danh sách, khi nào phải giữ riêng, và giới hạn nào ngăn việc gộp tùy tiện?*

Sau bài học, bạn có thể:

- Phân biệt **field name**, **field line**, **field value** và **combined field value**.
- Giải thích quy tắc và điều kiện gộp nhiều dòng cùng tên của HTTP Semantics.
- Nhận ra dấu phẩy đóng vai trò phân tách danh sách hay chỉ là ký tự dữ liệu trong giá trị.
- Xử lý đúng các trường như `Accept`, `Cache-Control`, `Vary`, `Set-Cookie`, `Host` và `Content-Length`.
- Tránh làm sai dữ liệu, bỏ sót credentials hoặc tạo lỗi phân định request khi xây client, server hoặc gateway.

## 1. Ví dụ khởi đầu: cùng tên trường, hai cách xử lý khác nhau

Xét một request HTTP/1.1 với hai dòng `Accept`:

~~~http
GET /reports/7 HTTP/1.1
Host: api.example
Accept: application/json
accept: text/plain;q=0.5

~~~

`Accept` và `accept` là **cùng một tên trường**: HTTP so sánh tên trường không phân biệt chữ hoa–chữ thường. Vì định nghĩa của `Accept` cho phép **danh sách media range** phân tách bằng dấu phẩy, hai dòng có thể được xử lý tương đương với:

~~~http
Accept: application/json, text/plain;q=0.5
~~~

Thứ tự `application/json` trước `text/plain;q=0.5` phải được giữ nguyên khi kết hợp. Trọng số `q=0.5` làm cho `text/plain` ít được ưu tiên hơn `application/json` (mặc định có chất lượng 1).

Nhưng trong một response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Set-Cookie: session=abc; Secure; HttpOnly; Path=/
set-cookie: theme=dark; Path=/
Content-Length: 2

OK
~~~

Hai dòng `Set-Cookie` vẫn là **cùng tên trường**, song mỗi dòng có ngữ nghĩa thiết lập cookie riêng. Không được đổi chúng thành:

~~~http
Set-Cookie: session=abc; Secure; HttpOnly; Path=/, theme=dark; Path=/
~~~

Việc gộp bằng dấu phẩy ở đây có thể làm client xử lý sai cookie. Tương tự, các dòng `Content-Length` trùng tên không được xem như một danh sách tùy ý: đó là dữ liệu xác định ranh giới thông điệp và phải được kiểm tra đặc biệt.

> **Quy tắc cốt lõi:** Trùng tên không có nghĩa là *luôn được gộp*. Muốn gộp đúng phải xét **định nghĩa trường**, **thứ tự các dòng**, **ngữ pháp giá trị**, và **quy tắc riêng cho các ngoại lệ**.

## 2. Các khái niệm phải phân biệt

Trong HTTP, một thông điệp có vùng **header section** ở đầu, và ở một số kiểu truyền còn có **trailer section** ở cuối. Mỗi vùng chứa các **field line**. Với HTTP/1.1, một field line được thể hiện dưới dạng dòng văn bản `tên: giá trị`.

Ví dụ ba dòng sau thuộc một header section:

~~~http
Accept: application/json
Accept: text/csv
X-Request-ID: req-123
~~~

| Thuật ngữ | Ý nghĩa trong ví dụ |
|---|---|
| **Field name** | `Accept` hoặc `X-Request-ID`; tên trường không phân biệt chữ hoa–thường |
| **Field line** | Một lần xuất hiện cụ thể, chẳng hạn dòng `Accept: text/csv` |
| **Field value** | Giá trị của dòng, chẳng hạn `text/csv` |
| **Combined field value** | Giá trị logic khi được phép kết hợp nhiều dòng cùng tên: `application/json, text/csv` |
| **Field section** | Tập các field line ở vùng header hoặc trailer tương ứng |

**Số dòng không nhất thiết bằng số tên trường khác nhau.** Đoạn trên có ba field line, nhưng chỉ có hai field name phân biệt.

HTTP/2 và HTTP/3 truyền các trường trong **field block** thay cho biểu diễn dòng chữ HTTP/1.1, nhưng sự khác biệt giữa tên trường, nhiều giá trị và ngữ nghĩa kết hợp vẫn tồn tại. Không dùng việc nhìn thấy nhiều dòng trong một công cụ debug để suy đoán trực tiếp cách mã hóa trên đường truyền.

### 2.1. Vì sao cùng tên có thể xuất hiện nhiều lần?

Một hệ thống có thể sinh nhiều field line vì mỗi thành phần bổ sung một giá trị, vì client thêm khả năng chấp nhận mới, hoặc vì nhiều cookie được thiết lập. Proxy cũng có thể tiếp nhận nhiều dòng từ một nguồn rồi chuyển tiếp sang nguồn khác. Tuy nhiên, **bên gửi chỉ được tạo nhiều dòng cùng tên khi cú pháp trường đó cho phép giá trị dạng danh sách hoặc trường thuộc một ngoại lệ đã được công nhận**.

Điều này khác hẳn việc trình đọc thông điệp *nhận được* nhiều dòng bất kỳ. Một parser thực tế vẫn cần đối phó với thông điệp không hợp lệ hoặc không rõ ràng; việc nhận được các dòng lặp không có nghĩa là mọi dạng lặp đều hợp lệ để phát ra hoặc chuyển tiếp.

### 2.2. Tên trường viết khác hoa–thường vẫn là trùng tên

~~~http
Vary: Accept-Language
vary: Accept-Encoding
VARY: Origin
~~~

Về mặt tên, cả ba là `Vary`. Khi thuật toán gộp được áp dụng cho một trường có cú pháp danh sách như `Vary`, phải xử lý **cả ba dòng theo thứ tự xuất hiện**, bất kể cách viết hoa tên trường.

Đừng xây logic chỉ nhận ra `Vary` mà bỏ qua `vary`; cũng đừng đổi chữ hoa–thường của *mọi giá trị* vì bạn đang chuẩn hóa tên trường.

## 3. “Danh sách” trong HTTP không phải chỉ là chuỗi có dấu phẩy

Nhiều trường dùng ngữ pháp dạng danh sách của HTTP. Cách biểu diễn dễ gặp là:

~~~text
item-1, item-2, item-3
~~~

Trong đặc tả, cách ghi `#element` thường biểu thị một danh sách phần tử phân cách bằng dấu phẩy theo quy tắc cú pháp HTTP. Từng trường xác định **element** của nó là gì và có chấp nhận danh sách hay không. Đây không phải lời mời gọi tách *mọi* field value bằng dấu phẩy.

Ví dụ hợp lệ với một trường có danh sách:

~~~http
Accept-Encoding: gzip, br;q=0.8, identity;q=0.1
~~~

Giá trị chứa ba phần tử: `gzip`, `br;q=0.8` và `identity;q=0.1`. Sau khi tách đúng cấp danh sách, parser tiếp tục diễn giải mã hóa và trọng số của từng phần tử.

### 3.1. Dấu phẩy có thể là dấu phân cách hoặc dữ liệu

So sánh các giá trị sau:

~~~http
Accept: application/json, text/plain
Date: Tue, 15 Nov 1994 08:12:31 GMT
Content-Disposition: attachment; filename="report,a.csv"
If-None-Match: "release,1", "release,2"
~~~

| Trường | Ý nghĩa dấu phẩy |
|---|---|
| `Accept` | Phân cách hai media range ở cấp danh sách |
| `Date` | Một phần của cú pháp ngày HTTP; **không** tạo danh sách |
| `Content-Disposition` | Dấu phẩy nằm **bên trong giá trị tên tệp được đặt trong ngoặc kép** |
| `If-None-Match` | Dấu phẩy giữa hai entity tag là phân cách danh sách; dấu phẩy trong `"release,1"` là dữ liệu của tag |

Vì thế, mã kiểu `value.split(",")` có thể làm hỏng dữ liệu: nó không phân biệt dấu phân cách ở cấp cao với dấu phẩy nằm trong dấu ngoặc kép, escape, hoặc một cú pháp không phải danh sách. Đặc biệt, giá trị có dấu phẩy **không tự chứng minh** rằng field đó là list-valued.

### 3.2. Khoảng trắng và giá trị rỗng

Trong cú pháp HTTP/1.1, OWS (*optional whitespace*, thường là SP hoặc HTAB) có thể xuất hiện quanh giá trị hoặc quanh dấu phân tách ở những vị trí ngữ pháp cho phép. Dù vậy, không được tự loại bỏ khoảng trắng **bên trong** một chuỗi được trích dẫn hoặc chuỗi opaque.

Một số ngữ pháp danh sách HTTP cho phép bên nhận bỏ qua phần tử rỗng trong các tình huống được quy định. Ví dụ `Accept: text/plain, , application/json` không phải lý do để mọi parser tự chấp nhận mọi hình thức danh sách rỗng: **định nghĩa cụ thể của trường và ngữ pháp phần tử** vẫn quyết định tính hợp lệ.

### 3.3. Dấu chấm phẩy không thay thế dấu phẩy

~~~http
Accept: text/html;q=0.8, application/json;q=1
Cache-Control: private, max-age=60
Cookie: session=abc; theme=dark
~~~

- Ở `Accept`, dấu phẩy tách media range; dấu chấm phẩy giới thiệu tham số như `q`.
- Ở `Cache-Control`, dấu phẩy phân cách chỉ thị.
- Ở `Cookie`, dấu chấm phẩy phân cách cookie-pair theo cú pháp cookie; **không** đổi tùy tiện thành dấu phẩy.

Không thiết kế bộ gộp trường bằng cách “chọn một dấu phân cách thống nhất cho HTTP”.

## 4. Khi nào có thể gộp nhiều dòng cùng tên?

HTTP Semantics nêu cơ chế **combined field value**: khi có thể áp dụng, các giá trị thuộc nhiều field line cùng tên được kết hợp **theo thứ tự đã nhận**, ngăn cách bằng dấu phẩy. Nhưng điều kiện tiên quyết là **định nghĩa trường cho phép cú pháp danh sách** hoặc có quy tắc ngoại lệ tương ứng.

### 4.1. Những điều kiện cần thỏa

1. **Cùng tên trường:** việc so sánh tên không phân biệt hoa–thường, ví dụ `ACCEPT` và `Accept`.
2. **Trường có cú pháp kết hợp hợp lệ:** chẳng hạn `Accept` hoặc `Vary` cho phép danh sách phân cách bằng dấu phẩy. Không lấy tính chất của trường này áp vào trường khác.
3. **Giữ nguyên thứ tự giá trị:** khi nối, phải bảo toàn thứ tự của các dòng cùng tên đã nhận. Thứ tự có thể ảnh hưởng đến cách hiểu hoặc ưu tiên.
4. **Giữ nguyên nội dung từng giá trị:** không tự đổi chữ hoa, thêm/bớt dấu ngoặc kép, giải mã phần trăm của URI hoặc thay đổi escape.
5. **Áp dụng quy tắc đặc biệt của trường:** một trường có danh sách vẫn có thể quy định phần tử hợp lệ, cách xử lý lặp, giá trị đặc biệt hoặc điều kiện của từng chỉ thị.

Ví dụ:

~~~http
Accept-Language: vi
accept-language: en;q=0.7
Accept-Language: fr;q=0.3
~~~

Khi gộp theo cú pháp danh sách và giữ thứ tự:

~~~http
Accept-Language: vi, en;q=0.7, fr;q=0.3
~~~

`vi` được ưu tiên hơn `en` và `fr` theo trọng số ở đây. Việc gộp thay đổi **hình thức trình bày**, không được thay đổi **ý nghĩa thương lượng nội dung**.

### 4.2. Thứ tự nào cần được bảo toàn?

Thứ tự **giữa các field line có cùng tên** có thể rất quan trọng và phải được giữ khi kết hợp. Thứ tự của các field line có tên **khác nhau** trong header section thường không làm thay đổi ngữ nghĩa chung của HTTP, dù từng đặc tả hoặc giao thức có thể thêm yêu cầu cụ thể; ví dụ pseudo-header của HTTP/2 phải xuất hiện trước các field thường.

Một trung gian không được biến:

~~~http
Accept: text/html
Accept: application/json;q=0.5
~~~

thành:

~~~http
Accept: application/json;q=0.5, text/html
~~~

chỉ vì bộ lưu trữ nội bộ sắp xếp lại danh sách theo alphabet. Tên trường không phân biệt hoa–thường **không** có nghĩa là các giá trị được phép đảo thứ tự.

### 4.3. Gộp được không đồng nghĩa parse bằng một quy tắc chung

Ngay cả những trường có cú pháp danh sách vẫn có quy tắc riêng:

- `Accept`: mỗi mục là media range, có thể mang tham số và trọng số `q`.
- `Accept-Encoding`: danh sách content coding và mức ưu tiên.
- `Vary`: danh sách **tên field của request**, có giá trị đặc biệt `*`.
- `Cache-Control`: danh sách chỉ thị; từng chỉ thị có ý nghĩa và cách diễn giải tham số riêng.
- `If-None-Match`: tập entity tag hoặc dấu `*` theo ngữ pháp riêng; dấu phẩy có thể nằm trong opaque tag được trích dẫn.
- `WWW-Authenticate`: có thể biểu diễn nhiều challenge, với quy tắc phân tích scheme và tham số xác thực; không thể tách mù quáng chỉ bằng dấu phẩy.

Kết hợp chuỗi chỉ là một bước trong quá trình xử lý; sau đó cần parser hiểu **đúng kiểu giá trị**.

## 5. Các ví dụ gộp hợp lệ thường gặp

### 5.1. `Accept`: nhiều cách client chấp nhận phản hồi

~~~http
GET /data HTTP/1.1
Host: api.example
Accept: application/json
Accept: text/csv;q=0.6
Accept: application/xml;q=0.2

~~~

Giá trị kết hợp:

~~~http
Accept: application/json, text/csv;q=0.6, application/xml;q=0.2
~~~

Client ưu tiên JSON, sau đó là CSV, rồi XML theo trọng số đã nêu. Trường này ảnh hưởng lựa chọn **biểu diễn response**; không cho biết định dạng request body. Định dạng content gửi đi được mô tả bởi `Content-Type`.

### 5.2. `Cache-Control`: danh sách chỉ thị cache

~~~http
HTTP/1.1 200 OK
Cache-Control: private
Cache-Control: max-age=60
Content-Length: 0

~~~

Giá trị kết hợp có thể biểu diễn là:

~~~http
Cache-Control: private, max-age=60
~~~

`private` và `max-age=60` là hai chỉ thị có ý nghĩa riêng: ví dụ trên hướng tới việc không cho shared cache lưu response theo điều kiện `private`, đồng thời đặt thời gian tươi tối đa 60 giây cho cache được phép lưu. Không đọc `max-age=60` như số giây giữ kết nối TCP.

Khi có **chỉ thị lặp hoặc xung đột**, không có quy tắc chung “dòng cuối thắng” hoặc “dòng đầu thắng”. Ví dụ hai `max-age` khác nhau cần được xử lý theo yêu cầu xác thực của HTTP caching; không chọn một giá trị tùy tiện rồi coi là hợp lệ.

### 5.3. `Vary`: một danh sách mà phần tử lại là tên trường

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept-Language
Vary: Accept-Encoding
Content-Length: 0

~~~

Khi gộp:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

Cache phải xem xét giá trị của **các request field** được liệt kê để xác định response đã lưu có phù hợp request sau hay không. Vì các phần tử của `Vary` là **field name**, `Accept-Language` tương đương `accept-language`. Nhưng điều đó không cho phép cache tự viết thường mọi field value; giá trị của từng trường request vẫn có quy tắc riêng.

`Vary: *` mang ý nghĩa đặc biệt, không phải tên trường thực sự có tên `*`. Không tự gộp hoặc diễn giải nó như một phần tử thông thường nếu không hiểu quy tắc của `Vary`.

### 5.4. `If-None-Match`: nhiều validator trong request có điều kiện

~~~http
GET /articles/7 HTTP/1.1
Host: api.example
If-None-Match: "revision-a"
If-None-Match: W/"revision-b"

~~~

Khi kết hợp theo định nghĩa trường:

~~~http
If-None-Match: "revision-a", W/"revision-b"
~~~

Trong `If-None-Match`, các giá trị entity tag **phân biệt hoa–thường** ở phần opaque tag. Mặc dù dấu phẩy dùng để tách danh sách, một entity tag như `"rev,7"` vẫn có thể chứa dấu phẩy bên trong dấu ngoặc kép. `If-None-Match` dùng quy tắc so sánh yếu cho validator; với `GET`, khi điều kiện thích hợp được thỏa mãn, response có thể là `304 Not Modified` và không chứa response body.

## 6. Ngoại lệ quan trọng: `Set-Cookie` không phải danh sách dấu phẩy

`Set-Cookie` là ngoại lệ đã được biết đến trong cách biểu diễn nhiều field line. Server có thể gửi **nhiều dòng `Set-Cookie`** để thiết lập nhiều cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=AbC123; Secure; HttpOnly; Path=/
Set-Cookie: theme=dark; SameSite=Lax; Path=/
Content-Length: 0

~~~

**Phải giữ riêng từng dòng `Set-Cookie`.** Không tạo một giá trị `Set-Cookie` duy nhất bằng cách chèn dấu phẩy vào giữa chúng. Trong một số cookie, thuộc tính `Expires` có ngày chứa dấu phẩy:

~~~http
Set-Cookie: sid=AbC123; Expires=Tue, 15 Nov 1994 08:12:31 GMT; Path=/
~~~

Dấu phẩy trong ngày càng cho thấy vì sao việc trộn hoặc tách `Set-Cookie` bằng dấu phẩy có thể khiến parser hiểu sai ranh giới các cookie.

### 6.1. Vì sao `Cookie` và `Set-Cookie` không thể xử lý giống nhau?

`Cookie` trong request liệt kê cookie-pair mà client gửi lại, thường phân cách bằng dấu **chấm phẩy và khoảng trắng**:

~~~http
Cookie: sid=AbC123; theme=dark
~~~

`Set-Cookie` trong response mang từng chỉ dẫn tạo/sửa cookie. Hai trường có vai trò và ngữ pháp khác nhau, mặc dù cùng liên quan đến cookie.

Trong **HTTP/2**, có quy tắc đặc biệt cho phép chia giá trị `cookie` thành nhiều field line để phục vụ nén field; trước khi chuyển sang ngữ cảnh không phải HTTP/2 (như HTTP/1.1), các giá trị `cookie` phải được nối bằng chuỗi `; ` theo quy tắc của giao thức. Đây là **ngoại lệ riêng cho `Cookie`**, tuyệt đối không phải quy tắc gộp mặc định cho `Set-Cookie` hay tất cả field.

### 6.2. Thực tế với client và framework

Khi một thư viện trả:

~~~text
set-cookie → [
  "sid=AbC123; Secure; HttpOnly; Path=/",
  "theme=dark; SameSite=Lax; Path=/"
]
~~~

hãy giữ danh sách này cho cookie handler. Nếu framework tự đưa nhiều dòng thành một chuỗi dấu phẩy, cần kiểm tra API và giới hạn của framework đó trước khi dùng để xử lý cookie. Với các response có thông tin phiên, sai sót có thể khiến client mất cookie hoặc hiểu sai thuộc tính bảo mật.

## 7. Trường lặp nguy hiểm: `Content-Length` và `Host`

Không phải vấn đề lặp nào cũng chỉ làm sai một danh sách. Một số trường ảnh hưởng đến **ranh giới thông điệp** hoặc **đích xử lý**.

### 7.1. `Content-Length` không phải danh sách chung

Trong HTTP/1.1, `Content-Length` liên quan đến cách xác định độ dài content theo số byte và ngữ nghĩa method/status. Xét:

~~~http
POST /upload HTTP/1.1
Host: api.example
Content-Length: 5
content-length: 9

hello
~~~

Hai tên `Content-Length` và `content-length` là **một tên trường**. Hai giá trị `5` và `9` mâu thuẫn: một thành phần có thể nghĩ body có 5 byte, thành phần khác nghĩ có 9 byte. Không lấy dòng đầu, dòng cuối hoặc cộng hai số lại. Thông điệp có giá trị độ dài xung đột phải bị xử lý theo quy tắc lỗi đóng khung.

Một trường hợp khác là **các giá trị độ dài trùng nhau hoàn toàn**:

~~~http
Content-Length: 5
Content-Length: 5
~~~

HTTP quy định ngoại lệ hẹp cho một số trường hợp giá trị `Content-Length` trùng chính xác: bên nhận có thể từ chối hoặc chuẩn hóa thành **một giá trị hợp lệ** trước khi xác định độ dài/chuyển tiếp, theo các điều kiện của đặc tả. Điều này **không biến** `Content-Length` thành một trường danh sách để ứng dụng tùy ý ghép và xử lý.

Giá trị như `Content-Length: five` không hợp lệ vì đây phải là số thập phân không âm. Với response `HEAD`, `204`, `304`, cách hiểu `Content-Length` còn tùy ngữ cảnh; không dùng riêng con số để khẳng định luôn có body.

### 7.2. `Transfer-Encoding` và `Content-Length` cần được xử lý nhất quán

Nếu một request HTTP/1.1 mang đồng thời `Transfer-Encoding` và `Content-Length`, đây là tình huống nhạy cảm về **message framing**. `Transfer-Encoding` có quy tắc đóng khung riêng; việc các tầng xử lý bất đồng về cách xác định ranh giới có thể bị lợi dụng trong **HTTP request smuggling**.

Đừng gộp hay “sửa” theo thuật toán chuỗi chung. Dùng parser giao thức tuân thủ chuẩn và xử lý lỗi/chuẩn hóa theo quy tắc của HTTP/1.1. Proxy trước khi chuyển tiếp phải tuân theo chính xác yêu cầu đối với thông điệp có các trường này; không để backend nhận một tổ hợp ambiguous.

### 7.3. `Host` lặp không phải danh sách các tên miền

~~~http
GET /orders HTTP/1.1
Host: shop.example
host: admin.example

~~~

Đây không phải hai tên header khác nhau; cả hai đều là `Host`. Trong HTTP/1.1, request chứa **hơn một dòng `Host`** phải bị server từ chối bằng lỗi `400 Bad Request`. Không kết hợp thành `Host: shop.example, admin.example`, không chọn một host theo thói quen “first wins/last wins”.

Lý do quan trọng: `Host` ảnh hưởng tới authority của request và lựa chọn virtual host. Nếu proxy và origin quyết định khác nhau, request có thể bị định tuyến sai hoặc vượt qua các chính sách dựa trên host.

### 7.4. Các trường một giá trị khác

`Content-Type` và `ETag` không có ngữ pháp danh sách tổng quát kiểu `Accept`. Hai dòng `Content-Type` khác nhau không tự tạo thành một danh sách media type hợp lệ. Hai dòng `Authorization` cũng không nên được coi là một danh sách credentials rồi nối bằng dấu phẩy.

Các hệ thống cần có chính sách xử lý theo chuẩn của từng trường hoặc từ chối đầu vào mơ hồ. Một số framework vẫn cung cấp “giá trị đầu tiên” cho các trường như vậy; hành vi của API **không tự chứng minh** rằng request/response gốc là hợp lệ.

## 8. Bảng phân loại nhanh các trường lặp

| Tên trường | Có thể có nhiều dòng hợp lệ? | Có thể gộp bằng dấu phẩy như list? | Lưu ý |
|---|---|---|---|
| `Accept` | Có | **Có**, theo cú pháp danh sách | Giữ thứ tự media range và tham số `q` |
| `Accept-Language` | Có | **Có** | Giữ các language range và trọng số |
| `Accept-Encoding` | Có | **Có** | Phân tích content coding, trọng số |
| `Cache-Control` | Có | **Có**, theo quy tắc trường | Các chỉ thị lặp/xung đột có quy tắc riêng |
| `Vary` | Có | **Có** | Phần tử là request field name; `*` đặc biệt |
| `If-None-Match` | Có khi đúng cú pháp danh sách | **Có**, với entity-tag list | Phải hiểu dấu ngoặc kép và so sánh validator |
| `Set-Cookie` | **Có, nhiều dòng rất phổ biến** | **Không** | Giữ từng cookie riêng biệt |
| `Cookie` | Theo giao thức/ngữ cảnh cụ thể | **Không theo quy tắc dấu phẩy chung** | Trong HTTP/2 có cách tách/nối bằng `; ` riêng |
| `Content-Length` | Có thể gặp, cần xác thực nghiêm | **Không như list tổng quát** | Trùng khác nhau là lỗi; trùng giống nhau có ngoại lệ hẹp |
| `Host` (HTTP/1.1) | **Không**, request có hơn một dòng là lỗi | **Không** | Server phải từ chối HTTP/1.1 request có nhiều Host |
| `Content-Type` | Không phải trường danh sách | **Không** | Một media type cho content của thông điệp tương ứng |
| `Authorization` | Không phải danh sách credentials | **Không** | Tránh chọn tùy tiện credentials xung đột |
| `Date` | Không phải trường danh sách | **Không** | Dấu phẩy là phần của cú pháp ngày |

Bảng này hướng dẫn việc **gộp**; không thay thế đặc tả khi xác thực một thông điệp. Đối với trường tùy biến của ứng dụng, cần xem hợp đồng do ứng dụng định nghĩa: chỉ khi ngữ pháp nói rõ đây là list thì mới gộp theo list.

## 9. Phiên bản HTTP và proxy ảnh hưởng thế nào?

### 9.1. HTTP/1.1: field line là các dòng văn bản

Trong HTTP/1.1, vùng header gồm các dòng `Tên: giá trị`, kết thúc bằng một dòng trống (trên wire là CRLF trống). Proxy có thể đọc rồi tái tạo header section khi chuyển tiếp.

Khi đọc nhiều dòng, một bên nhận có thể lưu dưới dạng cấu trúc nhiều giá trị hoặc dạng kết hợp nếu được phép. **Không thể suy ra** rằng tất cả giá trị đã kết hợp đều có thể tái tạo chính xác thành các dòng gốc; thông tin về ranh giới giữa những dòng có thể bị mất. Vì thế, các thư viện cần bảo toàn ý nghĩa của từng trường và tránh làm mất dữ liệu quan trọng như `Set-Cookie`.

### 9.2. HTTP/2 và HTTP/3: field block và pseudo-header

Hai giao thức này truyền field block bằng các frame và cơ chế nén riêng; tên field thông thường trên wire phải ở dạng chữ thường. Một request HTTP/2 có thể được hiển thị logic là:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
accept: application/json
accept: text/plain;q=0.5
~~~

`:method`, `:scheme`, `:authority` và `:path` là **pseudo-header** của giao thức; chúng không phải trường thông thường có thể tự gộp bằng dấu phẩy. Pseudo-header phải được đặt trước các field thông thường và tuân theo quy tắc riêng của HTTP/2/HTTP/3. Việc có hai `accept` vẫn phải được hiểu theo ngữ nghĩa của `Accept`, không phải bằng cách áp dụng một quy tắc nén chung.

Các trường HTTP/1.1 gắn với kết nối như `Connection` và `Transfer-Encoding` không được chuyển nguyên dạng vào field block HTTP/2/HTTP/3. Bộ chuyển đổi phiên bản phải xử lý lại cách đóng khung, ranh giới message và các quy tắc field.

### 9.3. Proxy cần làm gì trước khi forward?

Giả sử client → reverse proxy → origin server:

~~~mermaid
flowchart LR
    A[Client] --> B[Reverse proxy]
    B --> C[Origin server]
~~~

Một proxy phải quyết định dựa trên **tên trường chuẩn hóa và cú pháp của từng field**. Ví dụ:

- Nếu nhận hai `Accept`, có thể giữ hai giá trị riêng hoặc kết hợp thành danh sách hợp lệ.
- Nếu nhận hai `Set-Cookie` từ response, cần giữ tách biệt khi chuyển cho client.
- Nếu nhận hai `Content-Length` mâu thuẫn hoặc nhiều `Host` trong request HTTP/1.1, phải xử lý theo quy tắc lỗi; không hợp thức hóa dữ liệu bằng cách chọn đại một dòng.
- Nếu chuyển HTTP/1.1 sang HTTP/2 hoặc ngược lại, phải dùng biểu diễn/đóng khung của giao thức đích và tuân thủ các ngoại lệ như `Cookie` khi áp dụng.

### 9.4. Ranh giới header và trailer

HTTP hỗ trợ **trailer fields** trong các hình thức truyền phù hợp. Trailer xuất hiện **sau** content, ở một field section khác header section ban đầu. Việc cùng tên xuất hiện ở header và trailer **không** cho phép tự động dời mọi giá trị trailer lên header hoặc gộp chúng nếu trường đó không được phép dùng trong trailer. Các trường cần biết sớm để định tuyến, xác thực hoặc xác định cách xử lý request không thể tùy tiện chuyển xuống trailer.

Khi debug, hãy xác định rõ: giá trị bạn đang thấy thuộc header section nào, trailer section nào, và tầng nào đã biến đổi nó.

## 10. Triển khai đọc nhiều giá trị trong Java

Với Java 11 trở lên, `java.net.http.HttpHeaders` cho phép truy cập một tên field qua `firstValue(name)` và `allValues(name)`. Ví dụ dưới đây chỉ tạo header trong bộ nhớ, không phát sinh request mạng:

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Map;

public class RepeatedHeaderDemo {
    public static void main(String[] args) {
        HttpHeaders headers = HttpHeaders.of(
            Map.of(
                "Accept", List.of("application/json", "text/plain;q=0.5"),
                "Set-Cookie", List.of(
                    "sid=abc; Secure; HttpOnly; Path=/",
                    "theme=dark; Path=/")
            ),
            (name, value) -> true
        );

        // Tên tra cứu không phân biệt chữ hoa–chữ thường.
        List<String> accepts = headers.allValues("aCcEpT");
        List<String> cookies = headers.allValues("set-cookie");

        // Chỉ ghép vì Accept được định nghĩa theo cú pháp list.
        String combinedAccept = String.join(", ", accepts);
        System.out.println(combinedAccept);
        // application/json, text/plain;q=0.5

        // Set-Cookie là ngoại lệ: giữ nhiều giá trị riêng.
        for (String cookie : cookies) {
            System.out.println("Set-Cookie: " + cookie);
        }
    }
}
~~~

**Hai lưu ý khi đưa vào ứng dụng:**

1. `allValues` giúp lấy nhiều giá trị mà không mất thông tin. `firstValue` chỉ trả một giá trị, nên không phù hợp nếu nghiệp vụ cần mọi `Set-Cookie` hay mọi lựa chọn `Accept`.
2. `String.join(", ", ...)` trong ví dụ được dùng **có chủ đích cho `Accept`** vì đây là trường có cú pháp danh sách. Không sao chép dòng đó cho mọi header như `Set-Cookie`, `Authorization` hoặc `Content-Length`.

Java HTTP API thực tế có thể cung cấp map, list hoặc parser typed tùy framework. Hãy kiểm tra hợp đồng API: tên trường có được so sánh không phân biệt hoa–thường không, có bảo toàn mọi lần xuất hiện không, và có tự ghép giá trị trước khi đưa đến ứng dụng không.

## 11. Các lỗi triển khai thường gặp

| Lỗi | Hệ quả có thể xảy ra | Cách xử lý phù hợp |
|---|---|---|
| Luôn ghép mọi dòng cùng tên bằng `, ` | Làm sai `Set-Cookie` hoặc trường đơn trị | Chỉ ghép khi định nghĩa field cho phép |
| Luôn giữ dòng cuối hoặc dòng đầu | Mất lựa chọn `Accept`, bỏ sót cookie, che giấu lỗi | Giữ nhiều giá trị và phân tích theo field |
| Tách mọi value bằng `split(",")` | Vỡ `Date`, tên tệp có dấu phẩy, entity tag có dấu phẩy | Dùng parser theo cú pháp của field |
| Sắp xếp lại nhiều dòng cùng tên | Thay đổi ý nghĩa thứ tự giá trị trong một số trường | Giữ thứ tự xuất hiện khi kết hợp |
| Xem `Accept` và `accept` như hai tên khác nhau | Bỏ sót một phần danh sách hoặc kiểm tra thiếu | Chuẩn hóa tên trường theo ASCII case-insensitive |
| Nhận hai `Host` trong request HTTP/1.1 và tự chọn một | Sai đích request, rủi ro sai định tuyến | Tuân thủ quy tắc `400 Bad Request` |
| Chọn một trong các `Content-Length` xung đột | Các tầng đọc khác ranh giới thông điệp | Parser phải xác thực framing và báo lỗi |
| Coi `no-cache`/`no-store` là từ khóa độc lập không cần parser | Caching khác mong đợi | Phân tích đúng tập chỉ thị `Cache-Control` |
| Chuyển tiếp `Connection` từ HTTP/1.1 sang HTTP/2 | Vi phạm giao thức, lỗi giao tiếp | Xử lý connection-specific fields theo phiên bản |
| Ghép input thô chứa CR/LF vào header | Nguy cơ header injection hoặc response splitting | Sử dụng API kiểm tra field value; từ chối ký tự điều khiển không hợp lệ |

Về bảo mật, hai phía xử lý request mà **không thống nhất cách diễn giải trường lặp** là một nguồn gây lỗi nghiêm trọng. Đặc biệt, các bất đồng về `Content-Length` hoặc `Transfer-Encoding` có thể tạo tình huống request smuggling. Việc xác thực cú pháp phải diễn ra ở tầng nhận thông điệp, trước khi ứng dụng xử lý nghiệp vụ.

## 12. Tình huống thực hành và lời giải

### Bài A — Gộp để phục vụ content negotiation

~~~http
Accept: application/json
ACCEPT: text/plain;q=0.4
~~~

**Hỏi:** Hai dòng có thể trở thành một giá trị duy nhất không? Có được đảo thứ tự?

**Lời giải:** Có thể gộp vì `Accept` có cú pháp danh sách: `application/json, text/plain;q=0.4`. Phải giữ thứ tự giá trị ban đầu; đảo thứ tự tùy tiện là không đúng quy tắc kết hợp.

### Bài B — Gộp response cookie

~~~http
Set-Cookie: sid=A1; HttpOnly; Path=/
set-cookie: ui=compact; Path=/
~~~

**Hỏi:** Có thể tạo một dòng duy nhất bằng dấu phẩy không?

**Lời giải:** Không. `Set-Cookie` là ngoại lệ cần giữ hai field line riêng để trình xử lý cookie nhận được cả hai chỉ dẫn.

### Bài C — Độ dài body

~~~http
POST /events HTTP/1.1
Host: api.example
Content-Length: 4
content-length: 7

DATA
~~~

**Hỏi:** Body trong ví dụ dài 4 byte ASCII, vậy có thể tự xóa dòng ghi 7 rồi xử lý?

**Lời giải:** Không nên tự sửa mâu thuẫn bằng cách đo body nhìn thấy ở ví dụ. Hai độ dài khác nhau làm framing không hợp lệ; một parser HTTP phải xử lý theo quy tắc lỗi. Trong luồng thực, không thể quyết định ranh giới bằng việc “nhìn thấy” một phần byte sau header mà bỏ qua kiểm tra header.

### Bài D — Tên trường trong giá trị của `Vary`

~~~http
Vary: Accept-Language
VARY: accept-encoding
~~~

**Hỏi:** Cache có đang nhận hai field khác nhau không? Cách kết hợp là gì?

**Lời giải:** Đây là cùng tên `Vary` xuất hiện hai lần. Giá trị kết hợp là `Accept-Language, accept-encoding`; các phần tử biểu thị tên field request nên được so sánh không phân biệt hoa–thường theo ngữ nghĩa của tên trường.

### Bài E — Dấu phẩy trong giá trị có dấu ngoặc kép

~~~http
If-None-Match: "rev,1", "rev,2"
~~~

**Hỏi:** Có bốn phần tử nếu áp dụng `split(",")` không?

**Lời giải:** Không. Có **hai entity tag**: `"rev,1"` và `"rev,2"`. Dấu phẩy trong dấu ngoặc kép là một phần của opaque tag; chỉ dấu phẩy nằm ở cấp danh sách tách hai phần tử.

### Bài F — Hai `Host` và một header name viết khác hoa–thường

~~~http
GET /account HTTP/1.1
Host: users.example
HOST: admin.example

~~~

**Hỏi:** Có thể dùng host đầu tiên để chọn route?

**Lời giải:** Không. HTTP/1.1 server phải từ chối request có nhiều dòng `Host`. Hai cách viết hoa không tạo ra hai trường khác nhau, và gộp thành một danh sách sẽ tạo giá trị `Host` không hợp lệ.

### Bài G — Ngày HTTP có dấu phẩy

~~~http
Date: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Hỏi:** Có hai phần tử trong trường `Date` không?

**Lời giải:** Không. Đây là **một** giá trị ngày HTTP. Dấu phẩy thuộc cú pháp ngày, không biểu thị danh sách.

## 13. Ghi nhớ và tài liệu tham chiếu

Khi gặp nhiều dòng cùng tên, hãy tự hỏi theo trình tự:

1. **Tên có thực sự trùng nhau không?** So sánh không phân biệt chữ hoa–chữ thường.
2. **Định nghĩa trường có cho phép cú pháp danh sách không?** Nếu không, đừng mặc định gộp.
3. **Có ngoại lệ chuyên biệt không?** Đặc biệt `Set-Cookie`, `Cookie` trong ngữ cảnh HTTP/2, và quy tắc riêng cho `Host`, `Content-Length`.
4. **Nếu gộp, có giữ đúng thứ tự và nội dung không?** Chèn dấu phẩy ở cấp field line được cho phép, không “dọn dẹp” dữ liệu của phần tử.
5. **Đã parse giá trị theo trường chưa?** Ngữ pháp `Accept` khác `Cache-Control`, `Date`, `If-None-Match` và `WWW-Authenticate`.
6. **Ngữ cảnh message có quan trọng không?** Đọc cùng URL, method, status, body, cache, proxy và phiên bản HTTP; xử lý ngay các lỗi ảnh hưởng framing.

**Tư duy đúng:** “Nhiều dòng cùng tên” là hiện tượng của cách biểu diễn; “giá trị dạng danh sách” là thuộc tính **do định nghĩa của từng trường quyết định**. Hai điều này liên quan nhưng không đồng nhất.

Các tiêu chuẩn để tra cứu khi triển khai:

- [RFC 9110 — HTTP Semantics, mục 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): field lines, combined field value và cú pháp danh sách.
- [RFC 9110 — mục 5.3: Field Order](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.3): giới hạn khi tạo nhiều dòng cùng tên và yêu cầu giữ thứ tự.
- [RFC 9110 — mục 8.6: Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6): độ dài content và các giá trị lặp.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): biểu diễn trường, `Host`, xác định message body length và lỗi đóng khung.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field blocks, pseudo-header, chuyển tiếp giữa các phiên bản.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary` và sử dụng response từ cache.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cú pháp `Cookie` và `Set-Cookie`; đối chiếu các bản cập nhật mới nếu triển khai cookie hiện đại.
