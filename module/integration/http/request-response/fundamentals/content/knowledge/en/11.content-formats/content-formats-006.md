# Biểu mẫu multipart/form-data và dữ liệu gồm nhiều phần

Khi một biểu mẫu chỉ chứa tên và giá trị văn bản, client thường có thể gửi `application/x-www-form-urlencoded`. Nhưng nếu người dùng chọn tệp ảnh, tài liệu PDF hoặc gửi nhiều phần dữ liệu với các định dạng khác nhau trong **một HTTP request**, biểu mẫu thường dùng **`multipart/form-data`**. Định dạng này chia body thành nhiều **part**, mỗi part có header riêng và phần nội dung riêng, được phân tách bằng một chuỗi **boundary**.

Bài này thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là đọc đúng một thông điệp multipart trong hành trình HTTP request–response, nhận biết vai trò của URL, method, status code, header và body; thực hành gửi form/file bằng HTML, JavaScript, `curl` và Java; đồng thời chẩn đoán lỗi boundary, mã ký tự, kích thước, kết nối và bảo mật khi truyền dữ liệu nhiều phần.

## 1. Vì sao cần `multipart/form-data`?

Hãy tưởng tượng endpoint `POST /uploads` cần đồng thời nhận:

- Trường `description` chứa văn bản tiếng Việt: `Ảnh đại diện`.
- Hai giá trị `tag`: `profile` và `work`.
- Tệp `avatar.png` gồm các byte của ảnh PNG.

Nếu dùng `application/x-www-form-urlencoded`, dữ liệu được biểu diễn thành các cặp `name=value`, phù hợp nhất cho giá trị văn bản. Muốn nhét byte ảnh vào đó phải chuyển đổi sang một biểu diễn dạng text, vừa tốn công vừa không còn là luồng byte file nguyên gốc.

`multipart/form-data` cho phép mỗi trường trở thành **một part riêng**, với các header để giải thích part đó. Part văn bản có thể dùng `text/plain`; part ảnh có thể dùng `image/png`; các byte ảnh được chuyển đi ở dạng byte, không phải JSON string hoặc chuỗi percent-encoding.

| Yêu cầu | `application/x-www-form-urlencoded` | `multipart/form-data` |
|---|---|---|
| Một vài trường text | Thích hợp | Hỗ trợ |
| Các trường trùng tên | Có thể biểu diễn | Có thể biểu diễn bằng nhiều part |
| File giữ byte gốc | Không phải lựa chọn form thông thường | Thiết kế phù hợp |
| Từng trường có media type riêng | Không có part riêng | Mỗi part có thể có `Content-Type` |
| Overhead | Thường ít hơn | Có thêm delimiter và header của mỗi part |
| Header body tổng thể | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=...` |

**Multipart không có nghĩa là gửi nhiều HTTP request.** Vẫn là một request duy nhất với một body, nhưng body được chia thành nhiều phần ở tầng **định dạng nội dung**.

## 2. Bức tranh tổng thể: từ HTTP request đến từng part

Một request có thể trông như sau (được trình bày thành chữ để học; body file nhị phân sẽ có byte không in được):

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=DemoB7
Accept: application/json

--DemoB7
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Ảnh đại diện
--DemoB7
Content-Disposition: form-data; name="tag"

profile
--DemoB7
Content-Disposition: form-data; name="tag"

work
--DemoB7
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

[byte PNG gốc, không phải văn bản trong ngoặc vuông]
--DemoB7--
```

**Chú thích cách đọc:** các dòng được hiển thị bằng xuống dòng cho dễ nhìn. Dữ liệu multipart thực dùng **CRLF** (byte `0D 0A`) ở các vị trí phân cách theo cú pháp MIME. Phần `[byte PNG gốc, ...]` chỉ là placeholder; một request thật phải chứa byte tệp, không phải câu mô tả đó.

Một cách hình dung cấu trúc:

```text
HTTP request
├── Request line: POST /uploads HTTP/1.1
├── Header của toàn request
│   ├── Content-Type: multipart/form-data; boundary=DemoB7
│   └── Accept: application/json
└── Body multipart
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="description"
    │   ├── Content-Type: text/plain; charset=UTF-8
    │   └── Body: "Ảnh đại diện"
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="tag"
    │   └── Body: "profile"
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="tag"
    │   └── Body: "work"
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="file"; filename="avatar.png"
    │   ├── Content-Type: image/png
    │   └── Body: byte ảnh gốc
    └── --DemoB7-- (đóng multipart)
```

`Content-Type` ở **toàn request** cho biết body là multipart. `Content-Type` **bên trong từng part** chỉ mô tả dữ liệu của part đó. Đừng đọc `image/png` của part file như media type của toàn request.

## 3. Boundary là gì và được dùng như thế nào?

**Boundary** là chuỗi phân cách các part. Trong header tổng thể:

```http
Content-Type: multipart/form-data; boundary=DemoB7
```

`DemoB7` là giá trị tham số boundary. Trong body, mỗi delimiter bắt đầu bằng **hai dấu gạch ngang** rồi đến chính giá trị đó:

```text
--DemoB7           mở part
...headers...
...nội dung...
--DemoB7           mở part kế tiếp
...headers...
...nội dung...
--DemoB7--         đóng toàn bộ multipart
```

Quy tắc cần nhớ:

1. `boundary` là **tham số bắt buộc** của `multipart/form-data` và phải khớp với delimiter trong body, có phân biệt chữ hoa/thường.
2. Hai dấu `--` ở đầu **dòng delimiter** là thành phần của cú pháp body; thông thường **không thêm chúng vào đầu giá trị boundary trong header** chỉ vì delimiter bắt đầu như vậy. Nếu bản thân boundary được tạo có dấu `-` ở đầu, các dấu đó vẫn là một phần giá trị boundary.
3. Dòng đóng `--DemoB7--` có thêm `--` **ở cuối** để báo hết các part.
4. Trước delimiter phân tách các part có CRLF theo quy tắc multipart; sau header của mỗi part là dòng trống CRLF để bắt đầu nội dung.
5. Boundary cần đủ riêng biệt để chuỗi delimiter không xuất hiện như một ranh giới bên trong nội dung. Thư viện thường sinh boundary khó trùng và ghép chính xác với body.
6. Boundary có giới hạn và cú pháp tham số theo MIME; các ký tự đặc biệt có thể đòi hỏi **quoted-string**. Đừng tự đặt boundary quá dài hoặc chứa ký tự không hợp lệ.

Ví dụ header có giá trị đặt trong dấu nháy kép cũng hợp lệ:

```http
Content-Type: multipart/form-data; boundary="DemoB7"
```

Trong body, delimiter vẫn là `--DemoB7`: dấu nháy kép ở header **không** thuộc giá trị dùng để đối sánh.

### Minh họa chính xác các CRLF

Ví dụ một part văn bản và dấu đóng; ký hiệu `\r\n` dưới đây đại diện cho hai byte CRLF:

```text
--DemoB7\r\n
Content-Disposition: form-data; name="description"\r\n
Content-Type: text/plain; charset=UTF-8\r\n
\r\n
Hello\r\n
--DemoB7--\r\n
```

Đây là cách **minh họa byte/escape**; không đưa sáu ký tự `\`, `r`, `\`, `n` vào body thực tế. Khi một thư viện HTTP ghi multipart, nó phát ra byte CRLF thật.

Một parser đúng nhận diện delimiter theo **cú pháp ranh giới**, không thể chỉ `split("--DemoB7")` trên một chuỗi đã giải mã. File có thể chứa byte tùy ý, kể cả `00`, ký tự không hợp lệ UTF-8 và chuỗi trông giống delimiter. Nếu tự viết parser theo kiểu tách chuỗi, rất dễ làm hỏng dữ liệu hoặc tách nhầm.

## 4. Header của từng part: `Content-Disposition`, `name` và `filename`

Trong `multipart/form-data`, mỗi part phải có header `Content-Disposition` dạng `form-data` với tham số `name` xác định tên trường:

```http
Content-Disposition: form-data; name="description"
```

Với part tệp, thường có thêm `filename`:

```http
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png
```

Phân biệt:

| Thuộc tính | Ý nghĩa |
|---|---|
| `form-data` | Cho biết part là một mục của biểu mẫu |
| `name="file"` | Tên trường để server gắn dữ liệu vào đúng input |
| `filename="avatar.png"` | Tên tệp do bên gửi đề xuất; **không đáng tin cậy** |
| `Content-Type: image/png` | Media type được khai báo cho **part này** |
| Nội dung part | Byte thực tế của giá trị/tệp; không phải chuỗi tên file |

`filename` là metadata, không thay thế body file. Server nhận `filename="avatar.png"` nhưng body rỗng vẫn là một part không có dữ liệu file, bất kể tên gọi.

**`Content-Disposition: attachment` trong response HTTP** (gợi ý tải file) khác với **`Content-Disposition: form-data` của một part upload**. Chúng có cùng tên header nhưng thuộc ngữ cảnh và vai trò khác nhau.

### Tên tệp có dấu tiếng Việt

Tên như `báo-cáo.pdf` cần được xử lý theo quy tắc multipart/form-data và khả năng tương thích của client/server. RFC 7578 mô tả cách biểu diễn các byte tên file ngoài ASCII, bao gồm percent-encoding, nhưng triển khai thực tế có khác biệt. Với multipart/form-data, **không sử dụng tham số `filename*` theo cú pháp RFC 5987**, vì RFC 7578 quy định cách đó không được dùng trong định dạng này.

Đừng lấy quy tắc `filename*` của **`Content-Disposition` response HTTP** rồi áp dụng trực tiếp cho part upload. Khi tích hợp giữa các hệ thống có tên file Unicode, hãy kiểm tra byte và quy tắc giải mã tên file ở cả hai phía; với ví dụ giao thức tối giản, tên file ASCII giúp giảm sai lệch.

Bên nhận luôn phải **loại bỏ phần đường dẫn** và kiểm tra tên nếu có dùng. Những chuỗi do client cung cấp như `../important.txt`, tên thiết bị đặc biệt hoặc tên chứa dấu phân cách thư mục không được dùng trực tiếp làm đường dẫn lưu file.

## 5. `Content-Type` của part và cách đọc dữ liệu

Ví dụ hai part:

```http
--DemoB7
Content-Disposition: form-data; name="comment"
Content-Type: text/plain; charset=UTF-8

Xin chào
--DemoB7
Content-Disposition: form-data; name="document"; filename="manual.pdf"
Content-Type: application/pdf

[byte PDF gốc]
--DemoB7--
```

Server nên đọc:

- `comment` là **văn bản thuần** với byte UTF-8 nếu bên gửi thực sự dùng UTF-8.
- `document` là **dữ liệu PDF**; nên nhận dưới dạng byte hoặc stream để xử lý bằng thư viện PDF thích hợp.
- `multipart/form-data` vẫn là **media type của body request**, không biến thành `text/plain` hay `application/pdf`.

`Content-Type` của part có thể bị bỏ trống. Theo RFC 7578, mặc định của part là `text/plain` nếu không được chỉ rõ; tuy nhiên **không được vì thế mà tùy tiện giải mã byte tệp bằng UTF-8**. Cách hiểu part thực tế còn liên quan tới việc part có `filename`, hợp đồng endpoint và metadata đã thỏa thuận.

Với tệp nhị phân không biết loại, client có thể dùng `application/octet-stream` ở part file:

```http
Content-Disposition: form-data; name="file"; filename="backup.bin"
Content-Type: application/octet-stream
```

Nếu biết rõ file là PNG hoặc PDF, khai báo `image/png` hoặc `application/pdf` sẽ có ý nghĩa hơn. Dù vậy, **server không được tin tuyệt đối media type do client upload khai báo**.

### Có phải base64 hóa file không?

**Không.** Với HTTP multipart/form-data, part file có thể chứa byte nhị phân trực tiếp. Header `Content-Transfer-Encoding` là di sản MIME dùng cho một số môi trường truyền tải bị giới hạn ký tự; RFC 7578 coi nó **không còn cần thiết và đã lỗi thời** đối với multipart/form-data gửi qua HTTP. Đừng tự thêm `Content-Transfer-Encoding: base64` cho một form upload thông thường.

Nếu một API yêu cầu Base64, đó là **hợp đồng riêng** phải được ghi rõ, không phải quy tắc chuẩn của multipart/form-data.

## 6. Mã hóa ký tự của những part văn bản

Part văn bản có thể khai báo charset riêng:

```http
--DemoB7
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Đây là ảnh đại diện
```

`charset=UTF-8` cho biết cách giải mã byte của **part này** thành ký tự. Nó không nói rằng các byte của những part file cũng là UTF-8.

Một số HTML form tạo part text không kèm tham số `charset`. Với môi trường đó, quy tắc xác định bộ mã có thể đến từ form submission, encoding trang, tham số mặc định được thỏa thuận, hoặc cơ chế `_charset_` mà RFC 7578 mô tả. Chẳng hạn một form có trường ẩn:

```html
<input type="hidden" name="_charset_">
```

Trong ngữ cảnh HTML form thích hợp, trình duyệt có thể điền tên encoding được dùng vào trường đó. **Không phải request multipart nào cũng có `_charset_`**, và `_charset_` chỉ là một field theo cơ chế biểu mẫu, không phải header thay thế cho `Content-Type` của từng part.

Để tránh lỗi tiếng Việt:

1. Thống nhất UTF-8 khi thiết kế API mới.
2. Dùng thư viện form phù hợp với môi trường gửi.
3. Kiểm tra charset của part text nếu có và quy tắc mặc định trong hợp đồng.
4. Không decode part file như text khi byte không phải văn bản.
5. Nếu nhận byte không hợp lệ theo encoding dự kiến, xử lý lỗi rõ ràng thay vì âm thầm ghi dữ liệu đã bị thay thế ký tự.

## 7. Một tên trường có thể có nhiều part

Ví dụ người dùng chọn hai file trong input `photos`:

```http
--DemoB7
Content-Disposition: form-data; name="photos"; filename="a.png"
Content-Type: image/png

[byte của a.png]
--DemoB7
Content-Disposition: form-data; name="photos"; filename="b.png"
Content-Type: image/png

[byte của b.png]
--DemoB7--
```

Hai part có cùng `name="photos"` là hợp lệ. Với multipart/form-data hiện đại, các file của **cùng một trường** được gửi bằng **những part cùng tên**, thay vì lồng `multipart/mixed` bên trong; cách lồng `multipart/mixed` cũ không còn là cách được khuyến nghị theo RFC 7578.

Điều này cũng áp dụng cho những ô checkbox cùng tên:

```text
tag = http
tag = java
```

Có thể trở thành hai part `name="tag"` chứa hai giá trị văn bản. Một số framework chỉ trả về **một giá trị** khi gọi API đọc đơn, vì vậy backend phải dùng API tương ứng để lấy **toàn bộ danh sách** nếu hợp đồng cho phép trùng tên.

**Thứ tự part có thể quan trọng.** Định dạng giữ trình tự các part trong body; đừng làm mất thứ tự hoặc gộp trường trùng tên tùy tiện nếu ứng dụng dựa vào thứ tự đó.

## 8. HTML form tạo multipart/form-data như thế nào?

Ví dụ trang HTML có input file:

```html
<form action="/uploads"
      method="post"
      enctype="multipart/form-data"
      accept-charset="UTF-8">
  <label>
    Mô tả
    <input type="text" name="description" value="Ảnh đại diện">
  </label>
  <label>
    Ảnh
    <input type="file" name="photos" accept="image/png,image/jpeg" multiple>
  </label>
  <label>
    <input type="checkbox" name="tag" value="profile" checked>
    Profile
  </label>
  <label>
    <input type="checkbox" name="tag" value="work" checked>
    Work
  </label>
  <button type="submit">Tải lên</button>
</form>
```

Phân tích:

- `method="post"` khiến trình duyệt gửi biểu mẫu bằng POST theo cách thông thường.
- `enctype="multipart/form-data"` chọn định dạng body có nhiều part.
- `name` tạo tên trường; `id` không thể thay cho `name`.
- `type="file"` cho phép chọn file; `multiple` cho phép một input tạo nhiều file cùng tên field.
- `accept="image/png,image/jpeg"` chỉ hướng dẫn lựa chọn file trong giao diện; **không phải cơ chế xác thực bảo mật ở server**.
- Checkbox không được chọn thường không xuất hiện trong dữ liệu form; ở ví dụ, cả hai checkbox đều được chọn nên có hai giá trị `tag`.
- Trình duyệt tự tạo boundary và header `Content-Type` của request phù hợp.

Nếu biểu mẫu dùng `method="get"`, trình duyệt không gửi file nhị phân như body multipart của POST; dữ liệu được xử lý theo quy tắc form GET/query. Upload file thực tế nên dùng method và endpoint mà server hỗ trợ, thường là POST.

**Không gắn `multipart/form-data` vào response HTML chỉ vì trang chứa form.** Response chứa trang vẫn thường là `Content-Type: text/html; charset=utf-8`; request submit mới có `Content-Type: multipart/form-data; boundary=...`.

## 9. JavaScript: sử dụng `FormData` và `fetch`

Trình duyệt cung cấp `FormData` để tạo multipart body mà không phải tự ghép CRLF và boundary.

### Lấy dữ liệu từ form

Giả sử có element form với `id="upload-form"`:

```javascript
const form = document.querySelector("#upload-form");
const data = new FormData(form);

// Thêm một trường text:
data.append("source", "web");

// Gửi đúng body multipart được trình duyệt tạo:
const response = await fetch(form.action, {
  method: "POST",
  headers: {
    Accept: "application/json"
  },
  body: data
});

console.log("HTTP status:", response.status);
console.log("Response type:", response.headers.get("Content-Type"));
```

**Không tự đặt**:

```javascript
// SAI khi dùng FormData: thiếu boundary do trình duyệt sinh.
headers: {
  "Content-Type": "multipart/form-data"
}
```

Nếu bạn ghi đè `Content-Type` thành chuỗi trên, trình duyệt vẫn serialize body với boundary của nó nhưng header không chứa tham số `boundary` cần thiết. Server có thể báo `400 Bad Request` hoặc lỗi parse multipart.

Lựa chọn đúng là **để Fetch tự thiết lập `Content-Type`** khi `body` là `FormData`, trừ khi bạn thật sự chủ động tạo cả header và byte body theo một giao thức cụ thể.

### Thêm file từ input

```javascript
const fileInput = document.querySelector("#avatar-input");
const file = fileInput.files?.[0];

if (!file) {
  throw new Error("Chưa chọn file");
}

const data = new FormData();
data.append("description", "Ảnh đại diện");
data.append("tag", "profile");
data.append("tag", "work");
data.append("file", file, file.name);

const response = await fetch("/uploads", {
  method: "POST",
  body: data
});

if (!response.ok) {
  throw new Error("Upload không thành công: HTTP " + response.status);
}
```

`append("tag", ...)` hai lần giữ **hai giá trị cùng tên**. Nếu dùng `set("tag", ...)` nhiều lần, những giá trị trước có thể bị thay thế. Để kiểm tra dữ liệu hiện có trước khi gửi, có thể dùng:

```javascript
console.log(data.getAll("tag")); // ["profile", "work"]

for (const [name, value] of data.entries()) {
  console.log(name, value);
}
```

`FormData` có thể chứa string và `Blob`/`File`. Khi gọi `append` với `Blob` không phải `File`, có thể cung cấp tham số tên file thứ ba để server nhận tên như mong muốn.

**Lưu ý:** `console.log(data)` không phải lúc nào cũng hiển thị byte multipart thực tế; dùng tab **Network → Payload** trong Developer Tools để xem cấu trúc, hoặc kiểm tra request ở phía server. Trình duyệt có thể hiển thị form đã giải mã thay vì raw bytes.

## 10. Thực hành bằng `curl`

Giả sử thư mục làm việc có file `avatar.png`. Lệnh ví dụ:

```bash
curl -i 'https://api.example.test/uploads' \
  -H 'Accept: application/json' \
  -F 'description=Ảnh đại diện' \
  -F 'tag=profile' \
  -F 'tag=work' \
  -F 'file=@avatar.png;type=image/png'
```

Ý nghĩa:

- `-F`/`--form` tạo request body `multipart/form-data`.
- `-F 'description=Ảnh đại diện'` tạo một part văn bản.
- Hai `-F 'tag=...'` tạo hai part cùng tên.
- Dấu `@` trong cú pháp `-F` yêu cầu curl đọc file từ đường dẫn cục bộ.
- `;type=image/png` gợi ý media type của part file.
- curl tự sinh `boundary` và `Content-Type: multipart/form-data; boundary=...` ở request.
- `-i` hiển thị response header cùng body; các URL `example.test` trong bài chỉ là ví dụ minh họa.

Khi giá trị text bắt đầu bằng `@` hoặc chứa những ký tự mà cú pháp `-F` có thể diễn giải đặc biệt, nên dùng `--form-string`:

```bash
curl -i 'https://api.example.test/uploads' \
  --form-string 'note=@khong-phai-ten-file' \
  -F 'file=@avatar.png;type=image/png'
```

`--form-string` gửi giá trị như chuỗi, tránh diễn giải `@...` thành chỉ thị đọc file. Cũng nên kiểm tra encoding của terminal: ký tự tiếng Việt cần được truyền dưới dạng byte mà server giải mã đúng.

### Kiểm tra header và body trong thực tế

Để quan sát request gửi đi trong môi trường test, có thể sử dụng `curl --verbose`:

```bash
curl --verbose 'https://api.example.test/uploads' \
  -F 'description=Hello' \
  -F 'file=@avatar.png'
```

Verbose hiển thị thông tin request/response headers; không nên kỳ vọng toàn bộ body nhị phân luôn được in theo dạng dễ đọc. Tránh lưu hoặc chia sẻ trace có token, cookie và dữ liệu cá nhân. Chọn tệp mẫu không nhạy cảm khi học.

### `-F` khác `--data-binary`

```bash
# Một file làm toàn bộ request body; endpoint phải hỗ trợ raw binary.
curl -i 'https://api.example.test/raw-files/123' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @avatar.png
```

Với lệnh trên, body **chỉ là byte file**: không có delimiter, `name` hay `filename` của multipart. Nếu server đang mong `multipart/form-data`, request raw binary này không tương đương và có thể bị từ chối, chẳng hạn `415 Unsupported Media Type`.

## 11. Java 11: tự lắp multipart cho tệp nhỏ để hiểu byte

Java `HttpClient` trong JDK 11 không có một bộ dựng `multipart/form-data` cấp cao chuyên dụng giống `FormData` của trình duyệt. Ví dụ sau cố ý **tự tạo multipart body cho một tệp PNG nhỏ** để quan sát chính xác CRLF, boundary và byte file. Trong ứng dụng production, nên chọn thư viện multipart đáng tin cậy, hỗ trợ streaming và giới hạn tài nguyên.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

public class MultipartUploadExample {
    static void writeAscii(ByteArrayOutputStream out, String value)
            throws IOException {
        out.write(value.getBytes(StandardCharsets.US_ASCII));
    }

    public static void main(String[] args) throws Exception {
        String boundary = "JavaDemo" + UUID.randomUUID()
            .toString().replace("-", "");

        ByteArrayOutputStream out = new ByteArrayOutputStream();

        // Part văn bản.
        writeAscii(out, "--" + boundary + "\r\n");
        writeAscii(out,
            "Content-Disposition: form-data; name=\"description\"\r\n");
        writeAscii(out, "Content-Type: text/plain; charset=UTF-8\r\n");
        writeAscii(out, "\r\n");
        out.write("Ảnh đại diện".getBytes(StandardCharsets.UTF_8));
        writeAscii(out, "\r\n");

        // Part file, ghi byte nguyên vẹn.
        writeAscii(out, "--" + boundary + "\r\n");
        writeAscii(out,
            "Content-Disposition: form-data; name=\"file\"; "
            + "filename=\"avatar.png\"\r\n");
        writeAscii(out, "Content-Type: image/png\r\n");
        writeAscii(out, "\r\n");
        out.write(Files.readAllBytes(Path.of("avatar.png")));
        writeAscii(out, "\r\n");

        // Delimiter đóng multipart.
        writeAscii(out, "--" + boundary + "--\r\n");

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/uploads"))
            .header("Content-Type",
                "multipart/form-data; boundary=" + boundary)
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(out.toByteArray()))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response Content-Type: " + response.headers()
            .firstValue("Content-Type").orElse("(không có)"));
        System.out.println(response.body());
    }
}
```

Những điểm quan trọng trong ví dụ:

- Boundary được tạo một lần và dùng **giống nhau** trong header lẫn body.
- Header part viết bằng ASCII; nội dung văn bản được encode thành byte UTF-8.
- File được ghi bằng `Files.readAllBytes` **chỉ để minh họa với file nhỏ**; không đưa qua `String`.
- `BodyPublishers.ofByteArray` gửi các byte body đã tạo; thư viện xử lý framing/độ dài thông điệp.
- Đoạn code yêu cầu tồn tại `avatar.png` và một endpoint hợp lệ khi chạy. Tên `api.example.test` là giả định, không có service thật tại đó.
- Trong ứng dụng cần xử lý response bằng JSON parser, trước tiên phải kiểm tra status và `Content-Type` response; `ofString(UTF_8)` ở đây chỉ in thông tin minh họa.

Với file lớn, `Files.readAllBytes` và `ByteArrayOutputStream` có thể chiếm nhiều RAM. Hãy sử dụng thư viện hỗ trợ **streaming multipart** hoặc một body publisher nối các luồng byte mà không gom toàn bộ file vào bộ nhớ.

## 12. Server nên parse multipart theo nguyên tắc nào?

Một HTTP server nhận multipart cần thực hiện nhiều lớp xử lý, không chỉ đọc từng dòng text:

```text
HTTP request đến
    │
    ├─ Kiểm tra method, route, xác thực, giới hạn request
    │
    ├─ Đọc Content-Type toàn request
    │    └─ multipart/form-data; boundary=...
    │
    ├─ HTTP layer nhận body theo framing HTTP/1.1, HTTP/2, HTTP/3
    │
    ├─ Multipart parser đọc delimiter, header và byte từng part
    │    ├─ name="description" → giải mã text phù hợp
    │    ├─ name="tag"         → giá trị thứ nhất
    │    ├─ name="tag"         → giá trị thứ hai
    │    └─ name="file"        → stream byte file
    │
    ├─ Kiểm tra dữ liệu và áp dụng nghiệp vụ
    │
    └─ Trả status + Content-Type response đúng hợp đồng
```

Đừng tự parse byte file bằng `String.split(...)` hoặc áp dụng regex trên toàn bộ body đã giải mã. Nếu part file chứa byte không phải UTF-8 hợp lệ, việc biến chúng thành string có thể làm thay đổi byte và khiến file hỏng.

Các server/framework thường hỗ trợ:

- Đọc **giá trị text** theo tên trường;
- Lấy **tất cả giá trị** của một tên xuất hiện nhiều lần;
- Nhận **file dưới dạng stream/temporary file** thay vì giữ toàn bộ file trong RAM;
- Truy cập `filename` và media type khai báo của part;
- Giới hạn kích thước request/part và dọn file tạm.

### Ví dụ xử lý phản hồi HTTP

Một upload tạo tài nguyên mới có thể trả:

```http
HTTP/1.1 201 Created
Location: /files/abc123
Content-Type: application/json

{"id":"abc123","filename":"avatar.png"}
```

Đây là **response JSON**, dù request gửi multipart. `Content-Type` của request và response độc lập nhau: server parse multipart rồi có thể trả JSON, HTML, text hoặc không trả body tùy hợp đồng.

Một luồng form web có thể dùng `303 See Other` với `Location` để chuyển người dùng sang trang kết quả sau POST (**Post/Redirect/Get**). Status `303` ảnh hưởng cách client đi theo redirect; nó không thay đổi cú pháp multipart đã gửi.

## 13. Content-Length, streaming và kết nối khi upload

Với multipart, **`Content-Length` nếu được gửi mô tả độ dài của toàn request body**, gồm mọi delimiter, header của part, CRLF và byte nội dung. Nó **không** chỉ bằng tổng kích thước các file tải lên.

Ví dụ file `avatar.png` dài 10.000 byte. Body multipart chắc chắn **lớn hơn 10.000 byte** do còn header, part text và delimiter.

Một HTTP client có thể biết trước tổng byte body và gửi `Content-Length`; hoặc có thể stream dữ liệu mà chưa biết độ dài theo cách được giao thức hỗ trợ:

- HTTP/1.1 có thể dùng `Transfer-Encoding: chunked`; chunk truyền tải và **multipart part** thuộc hai tầng khác nhau.
- HTTP/2 và HTTP/3 dùng DATA frame và cơ chế framing riêng, không dùng `Transfer-Encoding: chunked` như HTTP/1.1.
- `Content-Encoding: gzip`, nếu được sử dụng ở cấp representation, là **content coding**, không phải boundary hoặc charset. Parser phải nhận byte đúng sau các bước xử lý content coding phù hợp.
- Việc đã nhận được header/status trung gian chưa có nghĩa toàn bộ upload đã tới server: kết nối có thể đứt khi đang truyền part file.

Đối với upload lớn, client đôi khi dùng `Expect: 100-continue` trong HTTP/1.1: server có thể trả `100 Continue` như phản hồi tạm thời trước khi client gửi body. `100` **không phải xác nhận upload thành công**; client vẫn phải đợi response cuối cùng (ví dụ `201`, `400`, `413`).

Khi lỗi truyền tải làm body thiếu delimiter đóng, server cần xử lý multipart không hoàn chỉnh, dọn file tạm và trả lỗi theo khả năng còn có thể phản hồi. Phía client không được giả định rằng server đã lưu file chỉ vì đã gửi một phần body.

## 14. Phân biệt với những media type multipart khác

`multipart` là một họ media type; phần **subtype** xác định ngữ nghĩa cụ thể:

| Media type | Mục đích điển hình | Có giống form upload không? |
|---|---|---|
| `multipart/form-data` | Form với nhiều trường và file | Có |
| `multipart/byteranges` | Response nhiều byte range, thường kết hợp `206 Partial Content` | Không |
| `multipart/mixed` | Nhiều phần nội dung không mang ngữ nghĩa form-data | Không hoàn toàn |
| `application/octet-stream` | Một body hoặc part chứa byte tổng quát | Không tự có cấu trúc nhiều part |
| `application/x-www-form-urlencoded` | Danh sách tên–giá trị theo mã hóa form | Không có part tệp riêng |

Ví dụ một response `206 Partial Content` cho nhiều range có thể dùng `Content-Type: multipart/byteranges; boundary=...`. Mặc dù cũng có delimiter, mỗi phần mang thông tin `Content-Range`; **không nên parse nó như `multipart/form-data` với `name` và `filename`**.

Cũng không nên suy luận rằng cứ header bắt đầu `multipart/` là upload file. Cần đọc **đầy đủ `type/subtype`**, các tham số và ngữ cảnh HTTP.

## 15. Các lỗi thường gặp khi tích hợp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Server báo thiếu boundary | Client tự đặt `Content-Type: multipart/form-data` nhưng không có tham số `boundary` | Để thư viện FormData/curl tạo header, hoặc ghép đúng header và byte body |
| Parse lỗi ngay part đầu | Boundary trong body khác header, hoặc sai CRLF/delimiter | Xem raw request, dấu `--` ở đầu delimiter và dấu đóng `--` cuối |
| `400 Bad Request` | Multipart không đúng cú pháp, part bắt buộc vắng mặt, body bị cắt | Kiểm tra request thô, log parser và validation |
| `413 Content Too Large` | Tổng body hoặc file vượt hạn mức server/proxy | Kiểm tra giới hạn request, part, reverse proxy và cách streaming |
| `415 Unsupported Media Type` | Endpoint chỉ nhận JSON/raw binary nhưng client gửi multipart, hoặc ngược lại | Xem media type endpoint hỗ trợ và body gửi thực tế |
| `401 Unauthorized`/`403 Forbidden` | Thiếu xác thực, thiếu quyền hoặc chính sách CSRF | Kiểm tra luồng xác thực, session, CSRF, quyền upload |
| File lưu được nhưng không mở được | File bị chuyển qua decoder text, bị cắt hoặc parse sai delimiter | Giữ byte nguyên vẹn, kiểm tra size/checksum nếu có nguồn tin cậy |
| Một trong nhiều file biến mất | Server lấy một part đầu tiên hoặc ghi đè cùng tên | Nhận danh sách parts, tạo tên lưu riêng |
| Tên file tiếng Việt bị lỗi | Hai phía diễn giải byte filename khác nhau | Kiểm tra encoding thực tế và quy tắc phần header multipart |
| Response là HTML thay vì JSON | Proxy trả lỗi hoặc redirect tới trang đăng nhập | Xem status, URL cuối, `Content-Type` response trước khi JSON.parse |
| Upload giữa chừng bị ngắt | Mạng đứt, timeout hoặc body vượt giới hạn | Dọn dữ liệu tạm, retry theo thiết kế và xác minh kết quả |
| Tệp rỗng nhưng có tên | Input file không có nội dung hoặc file 0 byte | Phân biệt không có part, part rỗng và file 0 byte theo hợp đồng |

**`406 Not Acceptable` và `415 Unsupported Media Type` không có cùng nghĩa.** `415` liên quan tới media type/content coding của **request** mà server không hỗ trợ; `406` liên quan tới representation **response** được yêu cầu qua `Accept` nếu server chọn từ chối vì không thỏa điều kiện.

### Quy trình debug từng bước

1. Kiểm tra **URL, method và status** request–response.
2. Xem header `Content-Type` của **request** có đúng `multipart/form-data; boundary=...` không.
3. Kiểm tra boundary trong header và delimiter body **khớp chính xác**.
4. Kiểm tra từng part có `Content-Disposition: form-data; name="..."`; part file có `filename` và media type phù hợp nếu biết.
5. Xác minh file được gửi/lưu dưới dạng **byte**, không qua charset decoder.
6. Kiểm tra part trùng tên, trường rỗng, size limit, reverse proxy và multipart parser.
7. Kiểm tra **`Content-Type` response** và redirect trước khi giải response như JSON/HTML.
8. Với lỗi mạng, xác minh server đã hoàn tất upload hay mới chỉ tạo file tạm; tránh gửi lại thao tác tạo tài nguyên một cách vô ý.

## 16. An toàn khi nhận multipart upload

Upload multipart có thể chứa dữ liệu do người dùng hoàn toàn kiểm soát: tên file, media type khai báo, text field và byte file. Server nên áp dụng các nguyên tắc sau:

1. **Giới hạn quy mô:** tổng số byte request, kích thước mỗi file/part, số lượng part, độ dài tên trường, timeout và dung lượng file tạm. Có thể cần áp dụng hạn mức ở cả proxy và ứng dụng.
2. **Không tin `filename`:** loại bỏ dấu phân cách đường dẫn, kiểm tra tên đặc biệt, và ưu tiên tạo tên lưu phía server. Không ghép tên client trực tiếp vào đường dẫn nằm ngoài thư mục được phép.
3. **Không tin `Content-Type` do client gửi:** nếu chỉ cho phép PNG/JPEG, hãy kiểm tra cả định dạng byte và khả năng parse thực tế bằng thư viện phù hợp; `accept` trong HTML chỉ là gợi ý giao diện.
4. **Không tự động thực thi file:** xử lý nội dung không tin cậy bằng công cụ phù hợp; cân nhắc quét nội dung, lưu ngoài thư mục web có thể thực thi và thiết lập response download an toàn.
5. **Kiểm tra tên trùng và quyền:** hai part `role=user`/`role=admin` hoặc hai file cùng tên có thể gây mâu thuẫn khi framework và nghiệp vụ lấy giá trị khác nhau. Quy định một hoặc nhiều giá trị cho mỗi tên field.
6. **Bảo vệ xác thực và CSRF** theo ngữ cảnh: form multipart được trình duyệt gửi với cookie có thể thuộc luồng yêu cầu CSRF protection nếu làm thay đổi trạng thái.
7. **Dọn tài nguyên khi thất bại:** xóa file tạm/luồng dở, tránh tồn tại bản ghi cơ sở dữ liệu báo upload thành công khi file chưa ghi đủ.
8. **Bảo vệ dữ liệu nhạy cảm:** dùng HTTPS; không ghi toàn bộ nội dung form, token, ảnh riêng tư vào log/trace không cần thiết.

Một multipart parser chuẩn giúp xử lý boundary; **nó không thay thế validation nghiệp vụ hoặc kiểm soát bảo mật**.

## 17. Tự kiểm tra cách đọc multipart

**Tình huống A.** Header request là:

```http
Content-Type: multipart/form-data; boundary=abc123
```

Delimiter mở part và delimiter đóng đúng là gì?

**Đáp án:** Delimiter mở là `--abc123`; delimiter cuối là `--abc123--` (có thêm `--` ở cuối). Giá trị header vẫn là `abc123`.

**Tình huống B.** JavaScript dùng `fetch` với body `new FormData(form)` nhưng tự thêm `Content-Type: multipart/form-data`. Tại sao server có thể báo lỗi?

**Đáp án:** Header thiếu boundary thực tế do trình duyệt sinh; server không biết cách xác định các part. Hãy bỏ header tự đặt và để Fetch tạo nó.

**Tình huống C.** Hai part có cùng `Content-Disposition: form-data; name="photos"` với hai filename khác nhau. Request có sai không?

**Đáp án:** Không. Nhiều file của cùng trường có thể được biểu diễn bằng các part cùng tên; server cần nhận danh sách thay vì chỉ nhận một file.

**Tình huống D.** Toàn request là `multipart/form-data`, part file có `Content-Type: application/pdf`. `Content-Type` của **response** có bắt buộc là PDF không?

**Đáp án:** Không. Server có thể trả `application/json` với metadata hoặc một status không có body, tùy API contract.

**Tình huống E.** Tệp tải lên dài 10.000 byte. Có thể đặt `Content-Length: 10000` cho request multipart gồm thêm một part mô tả không?

**Đáp án:** Không. `Content-Length` phải tính toàn bộ byte body multipart, bao gồm header part, delimiter, CRLF và nội dung mọi part. Nên để HTTP library tính hoặc dùng streaming phù hợp.

**Tình huống F.** Một part có `filename="report.pdf"` và `Content-Type: application/pdf`. Server có thể coi đó là PDF an toàn mà không kiểm tra không?

**Đáp án:** Không. Cả tên file và Content-Type của upload đều do client khai báo; server cần xác minh định dạng, giới hạn kích thước và thực hiện kiểm tra an toàn theo nghiệp vụ.

**Tình huống G.** Vì sao không chuyển toàn bộ multipart body sang UTF-8 `String` rồi tìm delimiter bằng `split`?

**Đáp án:** Body có thể chứa byte nhị phân không hợp lệ theo UTF-8; chuyển thành String có thể phá hủy byte. Ngoài ra parser phải tuân theo delimiter/CRLF và giới hạn tài nguyên, không chỉ tìm chuỗi con.

## Ghi nhớ

- **`multipart/form-data`** là media type cho **một body gồm nhiều part**, thường dùng để gửi text field và file trong cùng HTTP request.
- **Boundary là bắt buộc**: giá trị trong header phải khớp với delimiter `--boundary` trong body; delimiter cuối có thêm `--`.
- Mỗi part có **`Content-Disposition: form-data; name="..."`**; part file thường có `filename` và `Content-Type` riêng.
- **`Content-Type` của request** là `multipart/form-data`, nhưng media type của **từng part** và của **response** có thể khác. `Accept` chỉ nói định dạng response mong muốn.
- Trình duyệt `FormData`, `fetch` và `curl -F` nên **tự sinh boundary/header**, tránh tự lắp thủ công trừ khi cần hiểu giao thức hoặc có thư viện phù hợp.
- Giữ **byte file nguyên vẹn**, hỗ trợ streaming, giới hạn kích thước và kiểm tra tên file, media type, xác thực cùng các lỗi có thể xảy ra khi truyền tải.

### Tài liệu tham khảo

- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [RFC 2046 — MIME Part Two: Media Types, phần multipart](https://www.rfc-editor.org/rfc/rfc2046.html)
- [RFC 9110 — HTTP Semantics: Content-Type, Content-Length và response statuses](https://www.rfc-editor.org/rfc/rfc9110.html)
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [MDN — Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [Oracle Java HTTP Client](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
