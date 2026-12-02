# Mã hóa ký tự, percent-encoding và quy tắc xử lý ký tự đặc biệt

Trong một API tích hợp, dữ liệu thực tế hiếm khi chỉ có chữ cái tiếng Anh và chữ số. Tên khách hàng có dấu tiếng Việt, tên sản phẩm có ký tự `&` hoặc `+`, mã tài liệu có dấu `/`, tham số tìm kiếm chứa dấu cách, dấu hỏi hoặc ký tự `#`. Nếu đưa những giá trị ấy trực tiếp vào URI hoặc xử lý sai lúc giải mã, hai hệ thống có thể **hiểu khác nhau về cùng một request**.

Ví dụ, người dùng muốn tìm sản phẩm có tên **“Cà phê & trà”**. Nếu một ứng dụng ghép chuỗi thủ công:

~~~text
GET /v1/products?name=Cà phê & trà
~~~

phần tên chưa được mã hóa thành dạng URI phù hợp; dấu cách và ký tự Unicode không thuộc cú pháp URI ASCII thuần, còn `&` có thể bị hiểu thành dấu phân cách giữa các query parameter. Một lời gọi có thể tìm sai sản phẩm, bị gateway từ chối hoặc cho kết quả khác nhau giữa client và server.

Vì API là **hợp đồng giao tiếp giữa các hệ thống**, bên cung cấp và bên tiêu thụ cần thống nhất các lớp xử lý:

1. **Ký tự và cách mã hóa thành byte:** thường dùng Unicode và UTF-8.
2. **Cú pháp URI và percent-encoding:** biến byte thành chuỗi `%HH` khi cần để dữ liệu không bị hiểu là dấu phân cách.
3. **Quy tắc riêng theo vị trí:** path segment, query parameter, fragment và form body được xử lý khác nhau.
4. **Giải mã, chuẩn hóa và xác thực:** tránh giải mã lặp, sai charset, nhập nhằng đường dẫn và lỗi bảo mật.
5. **Khả năng tương thích:** tài nguyên và request phải được hiểu nhất quán qua trình duyệt, thư viện HTTP, proxy và ứng dụng.

## 1. Phân biệt ký tự Unicode, byte UTF-8 và chuỗi URI

**Unicode** xác định các ký tự bằng mã điểm (code point), ví dụ ký tự `é` có mã điểm `U+00E9`. **UTF-8** là cách mã hóa các mã điểm thành chuỗi **byte**. HTTP truyền byte qua mạng; percent-encoding dùng biểu diễn bằng ký tự ASCII để đặt các byte vào vị trí phù hợp trong URI.

Quá trình minh họa với từ `café`:

~~~text
Chuỗi Unicode:  c   a   f   é
Mã điểm:        U+0063 U+0061 U+0066 U+00E9
Byte UTF-8:     63    61    66    C3 A9
Giá trị URI:     c     a     f     %C3%A9
Kết quả:        caf%C3%A9
~~~

Ký tự `é` được UTF-8 mã hóa thành **hai byte `C3 A9`**, rồi từng byte cần thoát trong URI được biểu diễn thành `%C3` và `%A9`. **`%C3%A9` là biểu diễn của hai byte**, không phải phép đổi trực tiếp mã điểm `U+00E9` thành một bộ `%HH`.

Một ví dụ tiếng Việt:

~~~text
Hà Nội
↓ UTF-8 rồi percent-encoding ở vị trí cần thiết
H%C3%A0%20N%E1%BB%99i
~~~

Trong đó `à` có hai byte UTF-8 `C3 A0`, `ộ` có ba byte `E1 BB 99`, còn khoảng trắng là byte `20`, thường thành `%20`.

### URI và IRI

URI theo cú pháp truyền thống sử dụng các ký tự ASCII được quy định trong RFC 3986. **IRI** mở rộng cách biểu diễn để có thể hiển thị trực tiếp ký tự Unicode. Trình duyệt có thể cho người dùng nhìn thấy địa chỉ dạng `/search?q=Hà Nội`, rồi chuyển thành dạng thích hợp trước khi gửi request.

Trong hợp đồng API, nên dùng cách biểu diễn có thể trao đổi nhất quán trên HTTP, chẳng hạn `/search?q=H%C3%A0%20N%E1%BB%99i`. Không dựa vào việc mọi công cụ đều tự chuyển ký tự Unicode trong địa chỉ theo cùng một quy tắc.

**Tên miền quốc tế hóa** là chủ đề riêng: phần host có thể cần xử lý IDNA/Punycode theo quy tắc DNS. Không áp dụng tùy tiện percent-encoding cho toàn bộ tên miền như cách xử lý path/query.

## 2. Percent-encoding hoạt động như thế nào?

Percent-encoding biểu diễn một byte bằng dấu phần trăm `%` cộng **hai chữ số thập lục phân**. Ví dụ:

| Byte hex | Biểu diễn | Ý nghĩa khi giải mã theo ngữ cảnh |
| --- | --- | --- |
| `20` | `%20` | Khoảng trắng |
| `2F` | `%2F` | Dấu gạch chéo `/` |
| `3F` | `%3F` | Dấu hỏi `?` |
| `23` | `%23` | Dấu thăng `#` |
| `26` | `%26` | Dấu và `&` |
| `3D` | `%3D` | Dấu bằng `=` |
| `2B` | `%2B` | Dấu cộng `+` |
| `25` | `%25` | Chính dấu phần trăm `%` |
| `C3 A9` | `%C3%A9` | Ký tự `é` nếu giải mã các byte bằng UTF-8 |

`%2f` và `%2F` biểu diễn cùng byte, vì chữ số hex không phân biệt hoa/thường. Nhiều hệ thống **tạo** percent-encoding với chữ hex viết hoa để dễ nhất quán, nhưng không nên xem chữ thường là một byte khác.

Định dạng `%HH` luôn tương ứng **một byte**; ký tự có UTF-8 dài hai, ba hoặc bốn byte cần nhiều nhóm percent-encoding tương ứng.

### Ký tự “không dành riêng” và ký tự “dành riêng”

Theo cú pháp URI, nhóm **unreserved** là:

~~~text
A–Z  a–z  0–9  -  .  _  ~
~~~

Những ký tự này thường được giữ nguyên, và biểu diễn percent-encoded của chúng có thể được chuẩn hóa về ký tự gốc ở nơi phù hợp. Tuy vậy, không được tùy tiện chuẩn hóa chuỗi có ý nghĩa bảo mật trước khi xác định ranh giới path và chính sách của toàn hệ thống.

Nhóm **reserved** gồm những ký tự có vai trò cú pháp tùy vị trí:

~~~text
: / ? # [ ] @ ! $ & ' ( ) * + , ; =
~~~

Không phải ký tự reserved nào cũng bị cấm xuất hiện nguyên dạng. Ví dụ, `/` phân chia các đoạn path, `?` bắt đầu query, `&` thường phân chia parameter trong cú pháp query dạng biểu mẫu. **Cần giữ nguyên dấu phân cách khi nó mang chức năng cấu trúc, và mã hóa khi nó là dữ liệu bên trong một thành phần.**

### Mã hóa đúng thành phần, không mã hóa cả URI một lần

Ví dụ có ba giá trị nghiệp vụ:

~~~text
customerId = "cus/19"
keyword    = "áo + ấm"
page       = "2"
~~~

Không nên chèn `cus/19` trực tiếp thành `/customers/cus/19` nếu dấu `/` là một phần của ID, vì server có thể hiểu thành **hai path segment**. Nếu có thể, ưu tiên cấp ID an toàn và ổn định như `cus_19`. Nếu contract thực sự cho phép dấu `/` trong một giá trị path segment, client phải mã hóa thành `%2F` và kiểm tra khả năng hỗ trợ xuyên suốt các tầng gateway/router; nhiều tầng có thể từ chối hoặc giải mã slash trước khi ứng dụng nhận request.

Quy trình đúng là:

~~~text
Cấu trúc:  /v1/customers/{customerId}/orders?keyword={keyword}&page={page}
Dữ liệu:   customerId = cus_19, keyword = áo + ấm, page = 2
Kết quả:   /v1/customers/cus_19/orders?keyword=%C3%A1o%20%2B%20%E1%BA%A5m&page=2
~~~

Dấu `/`, `?`, `&` và `=` vốn là **cấu trúc URI** phải được giữ lại; chỉ các **giá trị riêng lẻ** được encode theo đúng quy tắc của vị trí đó.

## 3. Cấu trúc URI quyết định ý nghĩa của ký tự đặc biệt

Một URI HTTPS có thể có dạng:

~~~text
https://api.example.com/v1/files/report%2Bfinal?q=milk%20%26%20tea#section-2
| scheme |     host     |         path          |       query       | fragment
~~~

Các phần có vai trò khác nhau:

| Thành phần | Vai trò | Quy tắc cần nhớ |
| --- | --- | --- |
| Scheme | `https` cho biết cách truy cập | Không percent-encode cả scheme |
| Authority/host | Tên máy chủ hoặc địa chỉ dịch vụ | Xử lý host theo quy tắc DNS/IDNA và URL parser |
| Path | Định tuyến và định danh tài nguyên | `/` ngăn cách path segment; dữ liệu trong mỗi segment phải được mã hóa riêng |
| Query | Tham số lọc, tìm kiếm, phân trang | `?` bắt đầu query; `&` và `=` thường phân tách tên/giá trị khi parser dùng quy ước đó |
| Fragment | Vị trí trong tài liệu ở phía client | Phần sau dấu `#` **không được gửi trong HTTP request target** |

Trong ví dụ, `report%2Bfinal` là tên có dấu cộng, `q=milk%20%26%20tea` là giá trị tìm kiếm `milk & tea`, còn fragment `section-2` phục vụ phía client. Nếu muốn dấu `#` trở thành dữ liệu query, dùng `%23`:

~~~text
/search?q=C%23
→ query q có giá trị "C#"
~~~

Ngược lại:

~~~text
/search?q=C#notes
→ query q là "C", phần fragment là "notes"
→ server không nhận "#notes" trong request target thông thường
~~~

### Dấu hỏi và dấu và trong query

Nếu người dùng tìm chính chuỗi `a?b&c=d`, toàn bộ chuỗi này phải được mã hóa **như một giá trị**:

~~~text
Giá trị cần tìm: a?b&c=d
Query được mã hóa: q=a%3Fb%26c%3Dd
URI: /v1/search?q=a%3Fb%26c%3Dd
~~~

Nếu gửi `/v1/search?q=a?b&c=d`, một parser query theo quy ước phổ biến có thể hiểu thành hai tham số: `q=a?b` và `c=d`. Dấu `?` thứ hai nằm trong query không nhất thiết tách một query mới theo cú pháp URI, nhưng vẫn dễ tạo bất nhất nếu mã hóa dữ liệu không đúng.

### Dấu chấm, dấu chấm kép và slash trong path

Path có các đoạn đặc biệt `.` và `..` dùng trong xử lý đường dẫn tương đối. Sử dụng các giá trị chứa `.`, `..` hoặc cách mã hóa của chúng làm ID cần cẩn trọng vì URL parser, proxy và router có thể chuẩn hóa trước khi route.

Nếu ID có ký tự `/`, **không mặc định rằng `%2F` luôn an toàn qua mọi gateway**: một tầng có thể giải mã thành slash và thay đổi số path segment. Với dữ liệu tự do như đường dẫn tệp, hãy cân nhắc **opaque ID** như `file_83`, query parameter hoặc body JSON cùng hợp đồng rõ ràng, thay vì cố chèn toàn bộ đường dẫn tệp thành một path segment.

## 4. Khoảng trắng và dấu cộng: bẫy phổ biến nhất ở query/form

Trong cách mã hóa URI thông thường, khoảng trắng thường thành `%20`. Tuy nhiên, định dạng **`application/x-www-form-urlencoded`** có quy tắc **mã hóa khoảng trắng thành dấu `+`** trong các giá trị biểu mẫu; dấu cộng thật trong dữ liệu phải thành `%2B`.

| Giá trị thực | Percent-encoding theo URI component thông thường | Form encoding |
| --- | --- | --- |
| `hello world` | `hello%20world` | `hello+world` |
| `a+b` | `a%2Bb` | `a%2Bb` |
| `a + b` | `a%20%2B%20b` | `a+%2B+b` |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | `c%C3%A0+ph%C3%AA` |

Chính vì các thư viện query phổ biến dùng quy tắc form, chuỗi query `q=a+b` thường được giải mã thành giá trị **`a b`** trong những parser đó. Để truyền **dấu cộng thật** một cách nhất quán, gửi `q=a%2Bb`.

**Không coi `+` là khoảng trắng ở mọi nơi.** Trong URI path, dấu cộng không có ngữ nghĩa “space” chung như quy tắc form. Nếu server tự áp dụng form-decoding cho path segment, có thể làm sai ID. Hợp đồng phải quy định bộ giải mã theo từng thành phần.

### Ví dụ với form body

~~~http
POST /v1/contact-forms HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

fullName=H%C3%A0+Nguy%E1%BB%85n&message=C%2B%2B+%26+API
~~~

Trong ví dụ, `fullName` có giá trị `Hà Nguyễn` và `message` có giá trị `C++ & API`. Body dùng **form encoding vì Content-Type đã khai báo**, không vì mọi HTTP body phải percent-encode.

Nếu chuyển sang JSON, dữ liệu sẽ khác:

~~~http
POST /v1/contact-forms HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "fullName": "Hà Nguyễn",
  "message": "C++ & API"
}
~~~

JSON truyền các ký tự Unicode dưới dạng UTF-8. Không cần thay `&` thành `%26` hoặc dấu cộng thành `%2B` trong JSON string. Việc tự percent-encode `message` trong JSON sẽ **thay đổi dữ liệu nghiệp vụ** nếu server không quy định cách giải mã thêm một lớp.

## 5. Mã hóa URI là theo vị trí: path segment, query key và query value

Một lỗi lập trình thường gặp là lấy toàn bộ URL rồi gọi một hàm “encode” duy nhất. Hành vi đúng tùy vào **đây là cả URL, một path segment hay một query parameter value**.

### Path segment

Với định danh `sku/red+xl`:

~~~text
Giá trị gốc: sku/red+xl
Một segment đã mã hóa: sku%2Fred%2Bxl
Ví dụ URI mong muốn: /v1/products/sku%2Fred%2Bxl
~~~

Nhưng như đã nêu, `%2F` trong segment có thể không được hỗ trợ nhất quán bởi router/gateway. Thiết kế API nên ưu tiên một **ID opaque không chứa slash** hoặc dùng cách truyền khác nếu cần ID dạng đường dẫn. Không dựng URI bằng cách đặt dữ liệu không tin cậy vào path chưa encode.

### Query key và value

Khi tạo query, **tên tham số** cũng có thể cần mã hóa nếu tên được tạo động, dù API tốt thường có tập tên cố định. Từng giá trị được encode trước khi ghép bằng `=` và `&`:

~~~text
name = "Cà phê & trà"
sort = "price+desc"
→ /v1/products?name=C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0&sort=price%2Bdesc
~~~

Nếu dùng bộ serializer theo `application/x-www-form-urlencoded`, khoảng trắng có thể thành `+`, vẫn có thể giải mã đúng theo cùng quy tắc. Quan trọng là **bên gửi và bên nhận thống nhất serializer/parser**.

### Tham số lặp, thứ tự và giá trị rỗng

Ví dụ:

~~~text
/v1/products?tag=coffee&tag=organic
/v1/products?tag=coffee%2Corganic
~~~

Hai URI trên **không mặc nhiên tương đương**. URI đầu có hai tham số `tag`; URI sau có một giá trị chứa dấu phẩy. Hợp đồng phải nêu hỗ trợ tham số lặp, danh sách phân tách bằng dấu phẩy, hay định dạng khác.

Tương tự, cần phân biệt:

~~~text
?filter=    → có tham số filter với giá trị rỗng theo parser phổ biến
             (văn bản ví dụ: "?filter=")
(no filter) → hoàn toàn không gửi tham số filter
~~~

Trường hợp `?filter` không có `=` có thể được parser ứng dụng xử lý khác nhau; tránh phụ thuộc vào ngữ nghĩa chưa công bố.

Thứ tự các query parameter thường **không nên ảnh hưởng ý nghĩa nghiệp vụ** trừ khi hợp đồng chỉ rõ. Tuy nhiên, byte của URI có thể ảnh hưởng đến **chữ ký request, cache key và canonicalization**; các hệ thống ký hoặc cache cần thống nhất cách sắp xếp, escape và chuẩn hóa chính xác.

## 6. Ví dụ tạo URL an toàn bằng thư viện

Thư viện chuẩn thường biết xử lý percent-encoding theo từng thành phần, giúp tránh thiếu hoặc thừa một lớp escape.

### Python: `urllib.parse.quote` và `urlencode`

~~~python
from urllib.parse import quote, urlencode, urlsplit, parse_qs

# Chỉ quote một path segment, không quote cả đường dẫn.
item_id = "sku/red+xl"
path = "/v1/products/" + quote(item_id, safe="")
# path = "/v1/products/sku%2Fred%2Bxl"

params = {
    "name": "Cà phê & trà",
    "sort": "price+desc",
}
query = urlencode(params)  # quy tắc form: khoảng trắng -> +
url = "https://api.example.com" + path + "?" + query

print(url)
# https://api.example.com/v1/products/sku%2Fred%2Bxl?name=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&sort=price%2Bdesc

parsed = urlsplit(url)
print(parse_qs(parsed.query)["name"][0])  # Cà phê & trà
~~~

Chú ý:

- `quote(value, safe="")` encode slash bên trong **giá trị segment**. Mặc định của `quote` có thể giữ nguyên slash; vì vậy cần truyền `safe=""` nếu muốn bảo vệ ranh giới segment.
- `urlencode` mã hóa query theo quy tắc form nên **space thành `+`**, khác với `quote` mặc định cho space là `%20`.
- Khi một tham số có nhiều giá trị, có thể sử dụng `urlencode(..., doseq=True)` với dữ liệu thích hợp; hợp đồng server phải cho phép nhiều tham số trùng tên.
- Tránh dựng URL từ phần path do người dùng nhập mà không kiểm tra và không làm rõ phạm vi. Percent-encoding giúp tránh nhập nhằng cú pháp, nhưng **không thay thế kiểm tra quyền hoặc giới hạn tài nguyên được phép truy cập**.

### JavaScript: `encodeURIComponent` và `URLSearchParams`

~~~javascript
const itemId = "sku+red";
const path = "/v1/products/" + encodeURIComponent(itemId);
// "/v1/products/sku%2Bred"

const params = new URLSearchParams({
  name: "Cà phê & trà",
  sort: "price+desc",
});
// params.toString() dùng form semantics cho query values:
// "name=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&sort=price%2Bdesc"

const url = new URL(path + "?" + params.toString(), "https://api.example.com");
console.log(url.toString());
~~~

`encodeURIComponent` phù hợp với **một thành phần dữ liệu** của URI, còn `URLSearchParams` phù hợp với query parameter. Không dùng `encodeURIComponent` trên cả chuỗi `https://api.example.com/v1/products?id=...`, vì nó sẽ mã hóa cả `:`, `/`, `?` và `=` vốn là cấu trúc.

Lưu ý thêm: hàm `encodeURIComponent` giữ nguyên một số ký tự mà RFC 3986 xếp vào nhóm reserved, chẳng hạn `!` hoặc dấu nháy đơn. Điều này không nhất thiết làm URL sai; nếu một hệ thống đòi hỏi **một dạng canonical encoding cụ thể** (đặc biệt khi ký request), phải sử dụng đúng thuật toán canonicalization của hợp đồng thay vì giả định mọi thư viện tạo chuỗi byte giống hệt nhau.

### Tránh double encoding

Giả sử dữ liệu đã encode là:

~~~text
caf%C3%A9
~~~

Nếu encode lần nữa như thể đó là văn bản chưa encode, dấu `%` bị encode thành `%25`:

~~~text
caf%25C3%25A9
~~~

Server giải mã một lần sẽ thấy chuỗi văn bản **`caf%C3%A9`**, không phải `café`. Muốn tránh lỗi, cần phân định rõ biến nào lưu **dữ liệu thô** và biến nào lưu **URI đã serialize**; tốt nhất chỉ encode ở một ranh giới tạo request.

Đồng thời, không giải mã dữ liệu nhiều lần một cách tự động để “sửa lỗi” của client. Việc giải mã lần hai có thể thay đổi ý nghĩa, mở đường cho bypass bộ lọc bảo mật.

## 7. Quy tắc xử lý ký tự đặc biệt trong HTTP request target và body

HTTP có các lớp dữ liệu khác nhau. Việc thấy dấu `%` trong URL không có nghĩa phải áp dụng cùng cơ chế cho body hoặc header.

### HTTP request target

Một request HTTP/1.1 kiểu thông thường dùng path và query trong request target:

~~~http
GET /v1/products?name=caf%C3%A9&tag=a%2Bb HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Ở đây:

- `/v1/products` là đường dẫn đến tài nguyên tập hợp.
- `name=caf%C3%A9` mã hóa tên `café`.
- `tag=a%2Bb` bảo đảm dấu `+` là dữ liệu trong query value, không bị parser form hiểu là space.

Trong HTTP/2, đường dẫn và query thường được chuyển bằng pseudo-header `:path`; ý nghĩa của việc encode các thành phần URI vẫn cần nhất quán.

### JSON body không dùng percent-encoding theo mặc định

~~~http
POST /v1/products HTTP/1.1
Content-Type: application/json

{
  "name": "Cà phê & trà",
  "description": "Đóng gói 1kg / túi"
}
~~~

JSON trong giao tiếp giữa các hệ thống mở dùng UTF-8. Ký tự đặc biệt trong **JSON string** phải được escape theo **cú pháp JSON**, chẳng hạn dấu nháy kép `\"`, dấu gạch chéo ngược `\\` và ký tự điều khiển dưới dạng escape tương ứng. Dấu `/`, `&` và chữ tiếng Việt trong JSON không cần percent-encode.

Ví dụ cùng một giá trị có thể viết:

~~~json
{ "name": "café", "quote": "Anh ấy nói: \"OK\"" }
~~~

hoặc một số ký tự Unicode được diễn đạt bằng escape `\uXXXX` tương đương trong JSON. Đừng nhầm escape của JSON với percent-encoding của URI.

### Form body dùng quy tắc riêng

Khi `Content-Type: application/x-www-form-urlencoded`, body thường có dạng:

~~~text
name=C%C3%A0+ph%C3%AA&note=C%2B%2B+%26+API
~~~

Đây là **cú pháp biểu mẫu**: `&` và `=` phân tách cặp key/value theo quy ước, `+` đại diện space trong form, `%2B` đại diện dấu cộng thật.

### Header và tên tệp tải xuống

HTTP header cũng có cú pháp và giới hạn riêng. Không mặc định rằng có thể gắn bất kỳ chuỗi Unicode nào vào một header value rồi trông chờ mọi proxy hiểu đúng. Với một số tham số header cần hỗ trợ tên tệp Unicode, có chuẩn mã hóa mở rộng, ví dụ:

~~~http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

`filename*` minh họa cách dùng RFC 8187 cho tham số mở rộng với charset và percent-encoding; `filename` ở đây là giá trị thay thế ASCII. Đây là **quy tắc của tham số header cụ thể**, không phải lời mời tự percent-encode toàn bộ header.

### Độ dài byte khác độ dài ký tự

`Content-Length`, khi được dùng, là **số byte của message content**, không phải số ký tự Unicode trong văn bản. Ví dụ chuỗi `é` là một ký tự nhưng gồm hai byte UTF-8; `Hà` có hai ký tự nhưng ba byte UTF-8.

Khi tạo HTTP request/response, nên để thư viện tính độ dài từ byte thực tế thay vì lấy số ký tự rồi gán `Content-Length` thủ công.

## 8. Unicode normalization và tính nhất quán của danh tính

Hai chuỗi trông giống nhau không nhất thiết có cùng các mã điểm Unicode. Ví dụ chữ `é` có thể biểu diễn bằng:

~~~text
Dạng dựng sẵn (precomposed):
"é" = U+00E9
UTF-8 bytes: C3 A9
URI representation: %C3%A9

Dạng ký tự cơ sở + dấu kết hợp (decomposed):
"e" + U+0301
UTF-8 bytes: 65 CC 81
URI representation: e%CC%81
~~~

Hai chuỗi có thể **hiển thị giống nhau**, nhưng byte khác nhau và percent-encoding khác nhau. Nếu backend dùng tên người, tên tệp hoặc từ khóa để đối chiếu, cần định nghĩa rõ:

- Có chuẩn hóa Unicode về một dạng như **NFC** trước khi lưu/so sánh không?
- So sánh có phân biệt hoa thường và dấu tiếng Việt không?
- Có cắt khoảng trắng đầu/cuối hoặc gộp các khoảng trắng không?
- Quy tắc này áp dụng trước hay sau bước kiểm tra tính duy nhất?
- Việc chuẩn hóa có làm đổi dữ liệu gốc mà người dùng mong muốn giữ lại không?

**Percent-encoding không giải quyết vấn đề tương đương Unicode.** Nó chỉ biểu diễn byte ở vị trí URI cần thiết.

Đối với ID tài nguyên, nên ưu tiên **opaque identifier** được cấp bởi server, ổn định theo thời gian và tránh thông tin cá nhân. Nếu hợp đồng cho phép ID dựa trên chuỗi Unicode, cần quy định rõ chuẩn hóa để client, gateway và server không nhìn cùng một đối tượng thành hai danh tính.

### Không nhầm chuẩn hóa URL với chuẩn hóa dữ liệu nghiệp vụ

Việc biến chữ hex trong `%2f` thành `%2F`, chuẩn hóa một số ký tự unreserved, chuẩn hóa Unicode về NFC và chuyển email sang chữ thường là **những phép biến đổi khác nhau**. Chúng không thể tùy tiện hoán đổi thứ tự hoặc áp dụng cho mọi trường. Đặc biệt, không được thay đổi tính phân biệt của các ID được bên cung cấp định nghĩa là case-sensitive.

## 9. Giải mã ở ranh giới tin cậy: đúng một lớp và đúng ngữ cảnh

Quy trình lý tưởng từ request tới giá trị nghiệp vụ:

~~~mermaid
flowchart LR
    A["Dữ liệu Unicode của client"] --> B["Encode UTF-8"]
    B --> C["Percent-encode một URI component"]
    C --> D["Thư viện HTTP gửi request target"]
    D --> E["Gateway / router xác định cấu trúc URI"]
    E --> F["Decode component theo parser thống nhất"]
    F --> G["Kiểm tra hợp lệ / phân quyền / nghiệp vụ"]
~~~

Điểm cốt lõi là **cấu trúc URI phải được xác định bằng quy tắc thống nhất trước khi biến dữ liệu thành đường dẫn mới**. Nếu gateway decode theo một cách và ứng dụng decode theo cách khác, cùng một request có thể được định tuyến/phân quyền dưới một đường dẫn nhưng thực thi dưới đường dẫn khác.

### Double decoding và path traversal

Một chuỗi có thể bị encode hai lần:

~~~text
Raw request segment: %252e%252e%252f
Decode một lần:     %2e%2e%2f
Decode hai lần:     ../
~~~

Nếu gateway cho rằng segment là dữ liệu thông thường sau một lần decode, nhưng ứng dụng tiếp tục decode rồi xử lý như đường dẫn tệp, input có thể biến thành **`../`** và vượt ngoài thư mục được phép. Đây là một lớp nguy cơ **path traversal/route confusion**.

Bảo vệ cần nhiều lớp:

1. Xác định rõ ở đâu việc percent-decoding được thực hiện và tránh giải mã lặp ngoài hợp đồng.
2. Xác thực path segment theo schema/allowlist phù hợp trước khi dùng làm tên tệp, route, truy vấn cơ sở dữ liệu hay khóa tài nguyên.
3. Nếu làm việc với tệp, dùng ID đại diện hoặc API lưu trữ an toàn; chuẩn hóa và kiểm tra đường dẫn nằm trong thư mục cho phép sau khi resolve bằng cơ chế của hệ điều hành.
4. Phân quyền theo **tài nguyên đã được xác định chuẩn**, không theo chuỗi URL chưa qua cùng quy tắc canonicalization.
5. Kiểm thử cách proxy, gateway, router và framework xử lý `%2F`, `%2E`, dấu gạch chéo ngược, dấu chấm và chuỗi encode lồng nhau.

### Ký tự điều khiển, NUL và CRLF

Các byte `00`, `0D` và `0A` tương ứng với NUL, carriage return và line feed. Dưới dạng percent encoding, chúng là `%00`, `%0D`, `%0A`. Chúng **không nên được coi là dữ liệu vô hại trong mọi ngữ cảnh**. Khi decode và đưa vào log, HTTP header, đường dẫn tệp hoặc truy vấn nội bộ mà không kiểm tra, có thể gây lỗi parsing hoặc chèn dữ liệu vào ranh giới dòng.

Hợp đồng cần xác định ký tự nào được phép trong từng trường, giới hạn độ dài và ứng xử khi phát hiện ký tự điều khiển. Percent-encoding không thay thế validation, escaping theo đầu ra hoặc parameterized query.

### Đầu vào percent-encoding không hợp lệ

Ví dụ:

~~~text
%       (thiếu hai chữ số hex)
%G1     (chữ số hex không hợp lệ)
%C3%28  (byte sequence không tạo UTF-8 hợp lệ)
~~~

Parser nên từ chối hoặc xử lý theo **chính sách được định nghĩa rõ**, thay vì âm thầm biến dữ liệu thành ký tự thay thế rồi dùng như ID. Với API yêu cầu dữ liệu UTF-8 hợp lệ, phản hồi `400 Bad Request` kèm mã lỗi có cấu trúc thường hợp lý khi nhận percent-encoding sai hoặc byte UTF-8 không hợp lệ.

Những quy tắc như “tự sửa chuỗi bị encode sai” dễ tạo sự khác biệt giữa client, gateway và ứng dụng, đặc biệt trong kiểm tra chữ ký và phân quyền.

## 10. Liên quan đến cache, chữ ký request và khả năng tương thích

Các URI khác nhau về byte nhưng tương đương theo một số quy tắc chuẩn hóa có thể làm phát sinh nhiều cache key hoặc khác kết quả xác thực chữ ký.

Ví dụ các biểu diễn dưới đây có thể được hiểu giống nhau **ở mức giá trị một query parameter** khi cùng bộ parser được dùng:

~~~text
?q=hello%20world
?q=hello+world       (theo parser form query)
~~~

Nhưng **chuỗi request target trên dây không giống nhau**. Nếu hệ thống ký request dựa trên byte thô, chữ ký sẽ khác. Nếu hệ thống cache theo chuỗi URL thô, chúng có thể tạo hai entry. Nếu proxy chuẩn hóa một kiểu nhưng server ký theo kiểu khác, yêu cầu có thể bị từ chối hoặc bị diễn giải lệch.

Vì vậy, khi cần canonical request/signature, hợp đồng phải quy định rõ:

- Dùng byte UTF-8 của những thành phần nào.
- Khi nào percent-encode; những byte nào được escape; viết hoa chữ hex hay không.
- Có sắp xếp query parameter không, sắp xếp theo tên hay tên và giá trị.
- Xử lý tham số trùng tên, tham số rỗng và dấu `+` thế nào.
- Dùng path raw hay normalized; quy tắc đối với `%2F`, `.` và `..`.
- Body được băm/ký ở dạng byte nào, trước hay sau nén/biến đổi.
- Những header nào được đưa vào chuỗi canonical.

**Không phát minh thuật toán canonicalization riêng khi tích hợp với một nhà cung cấp có chuẩn ký đã công bố.** Mỗi phía cần làm đúng đặc tả đó, vì việc “hợp lý hóa” encoding theo trực giác có thể làm lệch byte và phá chữ ký.

### Tính ổn định của URI tài nguyên

Khi chuyển từ hệ thống cũ sang hệ thống mới, việc thay charset hoặc cách xử lý path không nên âm thầm thay ID/URI mà đối tác đã lưu. Nếu cần thay quy tắc, nên có phiên bản, tài liệu chuyển đổi, phương án hỗ trợ URI cũ và cơ chế đối chiếu tài nguyên.

Ví dụ, nếu trước đây ID chứa ký tự slash được chấp nhận theo một router đặc thù, chuyển sang gateway mới có thể chặn `%2F`. Cách khắc phục lâu dài thường là **định nghĩa ID chuẩn không phụ thuộc dấu phân cách** và công bố đường chuyển đổi, thay vì cố dùng thêm một lần encode để “qua mặt” gateway.

## 11. Thiết kế hợp đồng API với các trường có ký tự đặc biệt

Khi thiết kế một endpoint, cần quyết định **dữ liệu đi ở đâu** và quy tắc encode tương ứng:

| Dữ liệu | Vị trí thường phù hợp | Lưu ý |
| --- | --- | --- |
| ID ổn định `ord_517` | Path segment `/orders/ord_517` | Encode riêng segment; không ghép dữ liệu thô |
| Từ khóa tìm kiếm `Cà phê & trà` | Query value `?q=...` | Serializer chuẩn, phân biệt `&` cấu trúc và dữ liệu |
| Danh sách nhãn `coffee`, `organic` | Query trùng tham số hoặc body có mảng | Hợp đồng nêu rõ cú pháp; không suy diễn dấu phẩy |
| Mô tả sản phẩm nhiều câu, Unicode | JSON body | UTF-8, escape theo JSON, không percent-encode dữ liệu văn bản |
| Token bảo mật | Header phù hợp theo cơ chế auth | Tránh query/path và log; không dùng encoding thay bảo mật |
| Tên tệp để tải xuống | Tham số header như `filename*` nếu phù hợp | Theo quy tắc header cụ thể; có fallback |
| Đường dẫn lưu trữ do người dùng nhập | Body JSON hoặc mapping qua opaque ID | Không dùng thẳng làm path server/file system |
| Chuỗi sự kiện cần ký | Canonical representation theo đặc tả | Byte của URL/headers/body phải được thống nhất |

### Ví dụ một API tìm kiếm sản phẩm

Yêu cầu người dùng: tìm các sản phẩm có tên gần `“sữa & bánh”`, sắp xếp theo `name+asc`.

~~~http
GET /v1/products?q=s%E1%BB%AFa%20%26%20b%C3%A1nh&sort=name%2Basc HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Server giải mã **giá trị**:

~~~json
{
  "filters": {
    "q": "sữa & bánh",
    "sort": "name+asc"
  }
}
~~~

JSON này chỉ minh họa kết quả parsing, không phải một response bắt buộc của endpoint. Server phải xác thực `sort` có thuộc danh sách được phép hay không; không được coi một chuỗi đã percent-encode/decoded là giá trị đáng tin để chèn trực tiếp vào `ORDER BY` SQL. Khi lọc dữ liệu thực tế, cần dùng parameterization hoặc mapping trường sắp xếp theo allowlist.

### Một mô tả hợp đồng ngắn, dễ kiểm thử

~~~yaml
endpoint: GET /v1/products
queryParameters:
  q:
    type: string
    required: false
    description: Từ khóa Unicode; gửi qua query serializer dùng UTF-8.
  sort:
    type: string
    required: false
    allowedValues:
      - name_asc
      - name_desc
    description: Không dùng dấu + như ký hiệu sắp xếp mơ hồ.
errors:
  - httpStatus: 400
    code: INVALID_QUERY_ENCODING
  - httpStatus: 400
    code: INVALID_SORT
~~~

Đây là ví dụ mô tả hợp đồng **có tính minh họa**, không phải cú pháp OpenAPI hoàn chỉnh. Nó làm rõ quy tắc mà client cần biết: chuỗi UTF-8, encoder đúng thành phần, tập giá trị `sort` và lỗi có mã ổn định. Trong một API thực, nên thể hiện bằng OpenAPI và ví dụ request/response tương ứng.

## 12. Kiểm thử khả năng tương tác giữa các hệ thống

Cần kiểm tra nhiều hơn việc request ASCII cơ bản chạy thành công. Một bộ test hữu ích:

| Giá trị đầu vào | Vị trí thử | Kỳ vọng/điểm cần xác minh |
| --- | --- | --- |
| `café` | Query | Byte UTF-8 và giá trị nhận sau decode khớp |
| `Hà Nội` | Query | Khoảng trắng và chữ Unicode được giữ đúng |
| `a+b` | Query | Dấu cộng thật còn nguyên sau parse (phải encode `%2B` theo form parser) |
| `milk & tea` | Query | `&` không tạo thêm tham số ngoài ý muốn |
| `C#` | Query | `#` trở thành dữ liệu khi gửi `%23` |
| `a/b` | Path segment | Router/gateway có chính sách rõ với encoded slash |
| `100%` | Query/body | Dấu phần trăm trong URI là `%25`; trong JSON được giữ nguyên |
| `é` và `e` + dấu kết hợp | Trường tên/slug | Quy tắc NFC và so sánh có nhất quán không |
| `%252e%252e%252f` | Path segment | Không double-decode thành traversal |
| `%G1`, `%C3%28` | Request target | Phản hồi lỗi theo chính sách, không diễn giải nhập nhằng |
| Hai query param cùng tên | Query | Có nhận danh sách, nhận giá trị cuối, hay từ chối? |
| Query rỗng và query vắng mặt | Query | Hợp đồng phân biệt rõ và test được |
| JSON chứa `\"`, `\\`, chữ có dấu | Body | JSON parser giữ đúng dữ liệu theo escaping của JSON |

### Tự kiểm tra 1

Muốn tìm chuỗi **`C++ & API`**, query nào phù hợp nếu server dùng parser form?

A. `?q=C++ & API`  
B. `?q=C%2B%2B+%26+API`  
C. `?q=C%20%20%20%26%20API`

**Đáp án: B.** Hai dấu cộng thật phải thành `%2B%2B`, khoảng trắng thành `+` trong form encoding, dấu `&` thành `%26`. A dễ bị hiểu nhầm về khoảng trắng và ranh giới tham số; C đã làm mất dấu cộng thật.

### Tự kiểm tra 2

Chuỗi gốc `caf%C3%A9` là **dữ liệu cần lưu nguyên văn** trong một query parameter, client cần gửi gì?

**Đáp án:** `caf%25C3%25A9` (nếu dùng serializer percent-encode giá trị). Đây không phải lỗi double encoding nếu dấu `%` thật sự thuộc **dữ liệu gốc**. Điều quan trọng là phân biệt giá trị raw `café` với raw `caf%C3%A9`.

### Tự kiểm tra 3

Server nhận request target `/v1/files/%252e%252e%252fsecret.txt`. Gateway decode một lần, ứng dụng decode thêm lần nữa rồi ghép với thư mục lưu trữ. Rủi ro gì?

**Gợi ý:** Giải mã lần hai tạo `../secret.txt`; nếu không kiểm tra đường dẫn sau resolve, có nguy cơ path traversal. Cần thống nhất bước decode, kiểm tra path segment và chỉ truy cập tài nguyên trong phạm vi cho phép.

### Tự kiểm tra 4

Một JSON body có trường `{"name":"Hà Nội"}`. Có phải viết `{"name":"H%C3%A0%20N%E1%BB%99i"}` mới đúng không?

**Đáp án:** Không. JSON dùng encoding của JSON trên byte UTF-8 và escape các ký tự theo cú pháp JSON. Percent-encoding dành cho thành phần URI hoặc các định dạng cụ thể như form encoding; chuyển dữ liệu JSON như vậy sẽ đổi giá trị string nếu server không có quy tắc decode riêng.

## 13. Checklist trước khi công bố API

- [ ] Đã xác định Unicode/UTF-8 làm quy tắc trao đổi cho dữ liệu văn bản và nêu ngoại lệ nếu có.
- [ ] Client mã hóa **từng URI component**, không encode toàn bộ URL như một giá trị.
- [ ] Path segment không dùng trực tiếp giá trị chứa slash, `.`/`..` hoặc dữ liệu không tin cậy mà thiếu kiểm tra; có phương án opaque ID.
- [ ] Query được serialize/parse nhất quán; nêu quy tắc dấu `+`, space, dấu `&`, tham số trùng và giá trị rỗng.
- [ ] JSON body, form body và header được xử lý theo **Content-Type/cú pháp riêng**, không dùng percent-encoding vô điều kiện.
- [ ] Có chính sách Unicode normalization, so sánh chuỗi và danh tính tài nguyên nếu dữ liệu Unicode ảnh hưởng đến đối chiếu.
- [ ] Không tự decode lặp; gateway, router và ứng dụng cùng hiểu encoded slash/dot/percent.
- [ ] Request URI percent-encoding hoặc UTF-8 sai được xử lý nhất quán bằng lỗi rõ ràng.
- [ ] Có xác thực ký tự điều khiển, giới hạn độ dài, phân quyền và cách ghi log an toàn.
- [ ] Nếu ký request hoặc dùng cache, có canonicalization byte-level chính xác và test xuyên suốt.
- [ ] Đã kiểm thử ký tự tiếng Việt, khoảng trắng, cộng, phần trăm, dấu thăng, slash và chuỗi encode lồng nhau trên toàn bộ chuỗi client–gateway–server.

## Ghi nhớ

**Unicode định nghĩa ký tự, UTF-8 định nghĩa byte, percent-encoding biểu diễn byte trong URI khi cần.** Ký tự như `/`, `?`, `#`, `&` và `=` có thể điều khiển cấu trúc URI nên phải được mã hóa khi là **dữ liệu**; dấu `+` có ý nghĩa space trong **form encoding**, không phải ở mọi thành phần URL. Thiết kế API tin cậy yêu cầu **encode đúng thành phần, decode nhất quán đúng một lớp, kiểm tra dữ liệu và phân quyền sau khi xác định tài nguyên**, đồng thời thống nhất quy tắc chuẩn hóa cho cache, chữ ký và các hệ thống tích hợp.
