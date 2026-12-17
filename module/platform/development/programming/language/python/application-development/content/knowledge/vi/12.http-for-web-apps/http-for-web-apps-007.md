# Chuyển hướng, bộ nhớ đệm HTTP và yêu cầu có điều kiện

> **Trọng tâm bài học:** Chọn mã chuyển hướng và chính sách cache sao cho client giữ đúng ý định của thao tác, phạm vi chia sẻ và độ mới của dữ liệu. **Nguyên tắc cốt lõi:** TTL quyết định khi nào được dùng lại bản sao, còn validator xác định bản sao có còn phù hợp; chỉ trả `304` khi điều kiện xác nhận cho phép dùng nội dung đã lưu.

## Mục tiêu học tập

- Phân biệt tác động của `301`, `302`, `303`, `307`, `308` lên phương thức của yêu cầu tiếp theo.
- Thiết kế `Cache-Control` và `Vary` cho phản hồi công khai, riêng tư và có nhiều biểu diễn.
- Tính độ tươi còn lại từ TTL và tuổi phản hồi trong tình huống đơn giản hóa.
- Giải thích lựa chọn `200`, `304` hoặc `412` theo validator và phương thức yêu cầu.
- Xây dựng và kiểm thử endpoint Flask có ETag ổn định, nhánh nhãn khớp và nhãn không khớp.

Một ứng dụng Python có thể trả dữ liệu đúng nhưng vẫn tạo ra trải nghiệm không đúng: gửi lại biểu mẫu khi tải lại trang, tải xuống cùng một danh mục nhiều lần, hoặc hiển thị dữ liệu cũ quá lâu. Ba cơ chế HTTP giúp giải quyết các vấn đề này là **chuyển hướng**, **bộ nhớ đệm** và **yêu cầu có điều kiện**.

Bài học thuộc phần HTTP cho ứng dụng web của module phát triển ứng dụng Python. Các quy tắc ở đây áp dụng cả khi ứng dụng được phục vụ qua WSGI lẫn ASGI; framework giúp tạo phản hồi, còn trình duyệt, proxy và CDN cùng tham gia quyết định phản hồi được dùng thế nào.

Sau bài học, người học có thể chọn mã chuyển hướng phù hợp, đặt chính sách cache theo loại dữ liệu, giải thích luồng `200`/`304`, và đưa các quyết định này vào một endpoint Python có kiểm thử.

## 1. Chuyển hướng: yêu cầu tiếp theo sẽ đi đâu và dùng phương thức gì?

Chuyển hướng thường là phản hồi có mã `3xx` và header `Location`. Máy chủ không tự chuyển nội dung của URL đích vào phản hồi hiện tại. Client quyết định có gửi yêu cầu tiếp theo hay không.

Ví dụ rút gọn, chỉ giữ các header liên quan:

```http
GET /old-catalog HTTP/1.1
Host: example.test
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /catalog
Cache-Control: public, max-age=300
```

Nếu đi theo chuyển hướng, client gửi một yêu cầu khác tới `/catalog`. Phản hồi chuyển hướng và phản hồi danh mục là **hai phản hồi khác nhau**, có chính sách cache riêng.

### Chọn mã theo ngữ nghĩa

| Mã | Ý nghĩa chính | Phương thức ở yêu cầu tiếp theo | Tình huống phù hợp |
|---|---|---|---|
| `301 Moved Permanently` | URL mới thay thế lâu dài | Client có thể đổi `POST` thành `GET` | Chuyển URL trang đọc thông thường |
| `302 Found` | Đích tạm thời | Client có thể đổi `POST` thành `GET` | Điều hướng tạm cho trang đọc |
| `303 See Other` | Xem kết quả ở tài nguyên khác | Truy xuất đích bằng `GET` hoặc `HEAD` | Hiển thị kết quả sau khi xử lý biểu mẫu |
| `307 Temporary Redirect` | Đích tạm thời | Giữ phương thức và nội dung yêu cầu | Di chuyển tạm endpoint cần giữ `POST` |
| `308 Permanent Redirect` | Đích thay thế lâu dài | Giữ phương thức và nội dung yêu cầu | Di chuyển lâu dài endpoint cần giữ phương thức |

Với thao tác ghi, không dựa vào cách xử lý lịch sử của `301`/`302` để bảo đảm phương thức. Chọn rõ giữa “truy xuất trang kết quả” và “gửi lại cùng thao tác tới đích khác”. Quy tắc mã trạng thái được quy định trong [RFC 9110, mục 15.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4).

### Post/Redirect/Get

Sau khi lưu một biểu mẫu thành công, ứng dụng có thể dùng luồng sau:

```text
POST /orders
    -> xác thực, kiểm tra dữ liệu, lưu giao dịch
    <- 303 See Other, Location: /orders/42

GET /orders/42
    <- 200 OK, trang kết quả
```

Khi người dùng tải lại trang kết quả, trình duyệt đang tải lại `GET`, thay vì trực tiếp gửi lại `POST` trước đó. Tuy nhiên, mô hình này không tự chống được hai lần nhấn nút hay gửi lại yêu cầu do lỗi mạng. Các thao tác quan trọng vẫn cần cơ chế chống xử lý trùng ở tầng nghiệp vụ và cơ sở dữ liệu.

Không thay `303` bằng `307` trong luồng này: `307` yêu cầu giữ phương thức, nên client có thể gửi `POST` tới URL chi tiết đơn hàng, trái với ý định chỉ đọc kết quả.

### Thiết kế chuyển hướng có kiểm soát

- Nếu đích thuộc ứng dụng, ưu tiên tạo URL từ tên route hoặc từ tập đích cố định. Không đưa nguyên một giá trị do người dùng nhập vào `Location`.
- Chuyển hướng không thay cho kiểm tra quyền. URL đích vẫn phải thực hiện xác thực và phân quyền khi cần.
- Tránh vòng lặp và chuỗi nhiều bước. `/a -> /b -> /c` tạo thêm độ trễ so với `/a -> /c`.
- Chỉ công bố chuyển hướng lâu dài khi URL mới đã ổn định. `301` và `308` có thể được cache theo cơ chế suy đoán khi không có thời hạn rõ ràng; đổi lại cấu hình ở origin không nhất thiết làm client đã cache quên ngay.
- Với chuyển hướng tùy phiên đăng nhập hoặc tùy người dùng, đặt chính sách không lưu phù hợp, chẳng hạn `Cache-Control: no-store`. Không dùng chung chính sách của chuyển hướng công khai cho mọi route.

## 2. Bộ nhớ đệm: tách ba câu hỏi trước khi chọn header

Với một phản hồi, cần trả lời riêng:

1. **Được lưu ở đâu?** Trong trình duyệt của một người, hay cả cache dùng chung?
2. **Bao lâu được dùng lại mà không hỏi origin?** Đây là vấn đề độ tươi, hay *freshness*.
3. **Khi cần hỏi lại, làm sao tránh tải lại nội dung không đổi?** Đây là xác nhận lại, hay *revalidation*.

*Origin* là máy chủ chịu trách nhiệm về tài nguyên. Một **private cache** điển hình là cache của trình duyệt. Một **shared cache** điển hình là CDN hoặc proxy dùng chung cho nhiều client. “Private” mô tả phạm vi lưu trữ, không có nghĩa dữ liệu đã được mã hóa hay đã được phân quyền.

```mermaid
flowchart TD
    A["Client cần biểu diễn"] --> B{"Có bản được phép dùng lại và còn fresh?"}
    B -->|Có| C["Dùng bản cache, không hỏi origin"]
    B -->|Không| D{"Có bản đã lưu cùng validator?"}
    D -->|Không| E["GET lấy nội dung đầy đủ"]
    D -->|Có| F["GET có điều kiện tới origin"]
    F --> G{"Validator còn khớp?"}
    G -->|Có| H["304: cập nhật metadata và dùng nội dung đã lưu"]
    G -->|Không| I["200: nhận nội dung và validator mới"]
    E --> I
```

Sơ đồ trên là mô hình học tập cho chính sách thông thường; các chỉ thị trong yêu cầu, cấu hình cache và chính sách cho phép dùng dữ liệu cũ có thể ảnh hưởng kết quả.

### Các chỉ thị phản hồi cần phân biệt

| `Cache-Control` | Cách đọc |
|---|---|
| `max-age=60` | Thời gian tươi tối đa là 60 giây, tính theo tuổi của phản hồi |
| `s-maxage=300` | Thời gian tươi dành riêng cho shared cache; ở đó nó ưu tiên hơn `max-age` |
| `public` | Cho phép lưu ở shared cache nếu các điều kiện lưu khác được đáp ứng |
| `private` | Không cho shared cache lưu; private cache vẫn có thể lưu |
| `no-cache` | Có thể lưu nhưng phải xác nhận lại thành công trước khi tái sử dụng |
| `no-store` | Không được lưu phản hồi này vào cache |
| `must-revalidate` | Khi đã stale, không được tái sử dụng trước khi xác nhận lại thành công |

`no-cache` không đồng nghĩa với `no-store`. `must-revalidate` cũng không bắt liên hệ origin trong thời gian phản hồi vẫn fresh. Tham khảo định nghĩa trong [RFC 9111, mục 5.2.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

Có thể kết hợp các chỉ thị vì chúng trả lời những câu hỏi khác nhau:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Chính sách này phù hợp với một danh mục thật sự công khai nếu nghiệp vụ chấp nhận trình duyệt dùng dữ liệu trong 60 giây và shared cache dùng trong 300 giây mà chưa hỏi lại origin. Đây là một lựa chọn thiết kế, không phải cấu hình mặc định cho mọi API.

```http
Cache-Control: private, no-cache
```

Chính sách này cho phép trình duyệt giữ bản sao nhưng yêu cầu kiểm tra lại trước mỗi lần dùng lại. Nó có thể phù hợp với dữ liệu cá nhân mà sản phẩm cho phép lưu cục bộ. Nếu dữ liệu không nên được lưu, dùng `no-store` thay vì chỉ thêm `private`.

### Tuổi của phản hồi không bắt đầu lại ở mỗi chặng

Giả sử một phản hồi có `max-age=60`, đi qua cache và đến client với:

```http
Age: 45
Cache-Control: public, max-age=60
```

Trong ví dụ đơn giản hóa, bỏ qua độ trễ và sai lệch đồng hồ, nó chỉ còn khoảng 15 giây tươi, không phải thêm 60 giây. Việc tính tuổi thực tế còn xét `Date`, thời gian truyền và thời gian nằm trong cache. Không tự viết thuật toán tuổi bằng một phép trừ thời gian nhận ở client nếu thư viện cache đã hỗ trợ chuẩn.

`Expires` diễn tả mốc hết tươi bằng HTTP-date. Nếu có `max-age`, cache dùng chỉ thị đó thay cho `Expires`; shared cache có `s-maxage` thì áp dụng thời hạn dành cho nó. Không phát ra các giá trị mâu thuẫn và hy vọng tất cả trung gian sẽ hiểu theo ý ứng dụng.

Một phản hồi **stale** là đã vượt thời hạn tươi, không nhất thiết có nội dung sai. Ngược lại, phản hồi vẫn fresh có thể chưa phản ánh một thay đổi vừa xảy ra ở cơ sở dữ liệu. Chọn TTL tức là chấp nhận một khoảng dữ liệu chưa cập nhật.

## 3. Validator và luồng `200`/`304`

Validator là thông tin dùng để kiểm tra bản đã có còn phù hợp hay không. Nó khác TTL: TTL quyết định lúc nào cần hỏi lại; validator giúp trả lời lần hỏi đó.

### `ETag` và `Last-Modified`

```http
ETag: "catalog-v7"
Last-Modified: Wed, 15 Jan 2025 08:00:00 GMT
```

- **ETag** là một nhãn không cần client hiểu cấu trúc. Nó có thể được tạo từ phiên bản dữ liệu hoặc hàm băm của biểu diễn đã xuất ra. Client gửi lại nguyên giá trị, kể cả dấu ngoặc kép.
- **Strong ETag**, chẳng hạn `"catalog-v7"`, biểu thị mức tương đương theo byte của biểu diễn tương ứng.
- **Weak ETag**, chẳng hạn `W/"catalog-v7"`, cho phép biểu diễn tương đương về ngữ nghĩa nhưng không hứa giống từng byte. Không bỏ tiền tố `W/` để biến nó thành nhãn mạnh.
- **Last-Modified** là thời điểm biểu diễn được sửa, không phải thời điểm xử lý từng yêu cầu đọc. Độ phân giải theo giây có thể không phân biệt được nhiều lần sửa trong cùng một giây.

ETag không bắt buộc là hàm băm và không phải chữ ký xác thực. Nếu dùng phiên bản bản ghi để tạo nhãn mạnh cho JSON, phải bảo đảm mọi thay đổi làm đổi byte JSON đều được phản ánh trong nhãn đó, kể cả thay đổi cách tuần tự hóa.

### Lần đầu: lấy phản hồi đầy đủ

```http
GET /catalog HTTP/1.1
Host: example.test
```

```http
HTTP/1.1 200 OK
Date: Wed, 15 Jan 2025 08:00:10 GMT
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v7"

{"items":["Python CLI","Python Web"]}
```

Client có thể giữ nội dung cùng metadata. Trong thời gian được phép dùng lại mà không xác nhận, không cần gửi một yêu cầu có điều kiện chỉ để được nhận `304`.

### Khi cần xác nhận lại: gửi nhãn đang có

```http
GET /catalog HTTP/1.1
Host: example.test
If-None-Match: "catalog-v7"
```

Nếu biểu diễn hiện tại vẫn khớp nhãn đó:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 15 Jan 2025 08:01:20 GMT
Cache-Control: public, max-age=60
ETag: "catalog-v7"
```

`304` **không có nội dung phản hồi**. Cache cập nhật metadata thích hợp rồi dùng nội dung đã giữ. Không thêm JSON như `{"unchanged": true}` vào phản hồi này. Một client tự quản lý cache phải giữ được bản tương ứng; nếu không có bản sao để dùng, nó cần lấy lại nội dung đầy đủ.

Nếu dữ liệu đã đổi thành phiên bản 8, cùng yêu cầu trên nhận `200` cùng nội dung mới và ETag mới. Không trả `304` chỉ vì yêu cầu có header `If-None-Match`.

### Dùng thời gian và xử lý ưu tiên

Khi có `Last-Modified`, client có thể gửi:

```http
If-Modified-Since: Wed, 15 Jan 2025 08:00:00 GMT
```

Với `GET`/`HEAD`, nếu biểu diễn không được sửa sau mốc hợp lệ này, server có thể trả `304`. Nếu yêu cầu đồng thời có `If-None-Match`, server phải xét điều kiện ETag và bỏ qua `If-Modified-Since`. Không lấy kết quả của hai phép kiểm tra ghép bằng phép “hoặc”.

Ví dụ ETag hiện tại là `"catalog-v8"`, yêu cầu chứa nhãn cũ `"catalog-v7"` và thời gian vẫn khớp `Last-Modified`: kết quả không được là `304` dựa riêng vào thời gian. Quy tắc ưu tiên giúp nhãn phiên bản chính xác hơn không bị thông tin thời gian kém chi tiết che lấp. Xem [RFC 9110, mục 13.1.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.3).

Khi tạo `304`, duy trì các header kiểm soát cache và định danh liên quan như `Cache-Control`, `ETag`, `Date`, `Vary` nhất quán với phản hồi đầy đủ. Để framework xử lý phần thân và các header về độ dài theo mã trạng thái; không đặt `Content-Length: 0` một cách máy móc cho mọi `304`.

## 4. Cache theo biểu diễn, không chỉ theo tên endpoint

Một tài nguyên có thể có nhiều biểu diễn. `/guide` có thể trả tiếng Việt hoặc tiếng Anh theo `Accept-Language`; nội dung có thể được nén theo `Accept-Encoding`.

```http
Vary: Accept-Language, Accept-Encoding
```

Header này yêu cầu cache xét thêm các trường yêu cầu được liệt kê khi chọn bản đã lưu. Nếu `/guide` dùng `Accept-Language` nhưng không khai báo đúng sự khác biệt, cache có thể chọn sai ngôn ngữ cho yêu cầu sau. `Vary` cần có cả trên phản hồi đầy đủ và phản hồi xác nhận liên quan.

Những quyết định triển khai quan trọng:

- Đường dẫn và chuỗi truy vấn thường là một phần của khóa cache. `/catalog?page=1` và `/catalog?page=2` không nên bị cấu hình CDN gom thành một mục nếu nội dung khác nhau.
- Strong ETag phải tương ứng với đúng biểu diễn. Nếu lớp nén làm đổi byte, không giữ nguyên một nhãn mạnh cho cả bản nén và không nén một cách tùy tiện. Thống nhất bên nào quản lý nén, `Vary` và validator.
- Không dùng `Vary: Cookie` như một cách thay thế toàn bộ chính sách cho dữ liệu riêng tư. Ưu tiên tách endpoint công khai khỏi endpoint cá nhân hóa và cấu hình shared cache rõ ràng.
- Có cookie hoặc dùng HTTPS không tự chứng minh phản hồi không được shared cache lưu. Đặt chính sách chủ động cho dữ liệu theo tài khoản.
- Việc thay đổi cơ sở dữ liệu không tự thu hồi mọi bản HTTP cache đã phát ra. Cần TTL phù hợp, URL gắn phiên bản, hoặc cơ chế làm mất hiệu lực của hệ thống cache.

Ví dụ lựa chọn chính sách cho một ứng dụng quản lý khóa học:

| Loại phản hồi | Lựa chọn thiết kế minh họa | Lý do |
|---|---|---|
| Danh mục công khai, chấp nhận trễ 1 phút | `public, max-age=60` và ETag | Giảm số lần đọc và lượng dữ liệu truyền |
| Hồ sơ riêng, được phép giữ ở trình duyệt | `private, no-cache` và ETag | Không dùng shared cache; xác nhận mỗi lần dùng lại |
| Nội dung nhạy cảm không nên lưu | `no-store` | Không yêu cầu trình duyệt giữ bản sao để tái sử dụng |
| Tệp CSS có tên theo hash nội dung | `public, max-age=31536000` | Nội dung mới phải dùng URL mới; có thể chọn TTL dài |
| HTML trỏ tới các tệp tài nguyên mới | `no-cache` và validator | Có thể lưu HTML nhưng cần xác nhận để thấy tham chiếu mới |

Với tệp có TTL dài, quy trình build và phát hành phải thực sự tạo tên mới khi nội dung đổi. Không áp dụng hàng loạt chính sách này cho một URL cố định luôn bị ghi đè.

`no-store` không phải nút xóa mọi bản sao đã được lưu từ các phản hồi trước. Khi siết chính sách của một route từng được cache công khai, cần đánh giá các bản đang tồn tại và khả năng làm mất hiệu lực ở từng lớp.

## 5. Sản phẩm mẫu: endpoint đọc công khai với Flask

Ví dụ dùng Flask và API response của Werkzeug dòng 3.1. Dữ liệu là một danh mục giả lập **giống nhau cho mọi người**, không phụ thuộc cookie hay tài khoản. Ví dụ chưa bật nén hay thương lượng ngôn ngữ, nên chỉ có một biểu diễn JSON.

**Kịch bản đầu-cuối:** Ứng dụng có hai khóa học `cli` và `web`, chuyển URL cũ `/old-catalog` sang `/catalog`. Sản phẩm chấp nhận dữ liệu chậm cập nhật tối đa 60 giây tại trình duyệt và 300 giây tại shared cache trong luồng sử dụng bình thường. Client lần đầu nhận JSON và validator; khi cần xác nhận lại, cùng validator cho `304`, nhãn khác cho `200` cùng nội dung hiện hành. Trong ví dụ, thay snapshot cần khởi động lại ứng dụng để tính lại byte và ETag.

Lưu nội dung sau thành `app.py` trong dự án thực hành của người học:

```python
from datetime import datetime, timezone
from hashlib import sha256
import json

from flask import Flask, Response, redirect, request, url_for

app = Flask(__name__)

# Một snapshot dữ liệu học tập, không phải dữ liệu cá nhân.
CATALOG = {
    "items": [
        {"id": "cli", "title": "Python CLI"},
        {"id": "web", "title": "Python Web"},
    ]
}
CATALOG_BYTES = json.dumps(
    CATALOG,
    ensure_ascii=False,
    sort_keys=True,
    separators=(",", ":"),
).encode("utf-8")
CATALOG_TAG = sha256(CATALOG_BYTES).hexdigest()

# Thời điểm sửa của snapshot này, không phải datetime.now() mỗi lần GET.
CATALOG_MODIFIED = datetime(2025, 1, 15, 8, 0, 0, tzinfo=timezone.utc)


@app.get("/catalog")
def catalog():
    response = Response(
        CATALOG_BYTES,
        content_type="application/json; charset=utf-8",
    )
    response.headers["Cache-Control"] = (
        "public, max-age=60, s-maxage=300"
    )
    # Truyền giá trị chưa có ngoặc kép; set_etag sẽ định dạng header.
    response.set_etag(CATALOG_TAG, weak=False)
    response.last_modified = CATALOG_MODIFIED
    return response.make_conditional(request)


@app.get("/old-catalog")
def old_catalog():
    # Đích nội bộ cố định, không lấy nguyên URL từ tham số người dùng.
    response = redirect(url_for("catalog"), code=308)
    response.headers["Cache-Control"] = "public, max-age=300"
    return response
```

Trong môi trường ảo của dự án, có thể cài phụ thuộc và chạy máy chủ phát triển để quan sát:

```bash
python -m pip install 'Flask>=3.1,<3.2' 'Werkzeug>=3.1,<3.2'
python -m flask --app app run --host 127.0.0.1 --port 5000
```

Máy chủ phát triển chỉ dùng để học ở máy cá nhân. Khi phát hành, ứng dụng Flask được phục vụ bằng máy chủ WSGI và cấu hình proxy phù hợp; đổi máy chủ không thay thế việc thiết kế chính sách cache.

`make_conditional()` dùng thông tin yêu cầu và validator đã gắn vào response để xử lý điều kiện cho `GET`/`HEAD`. Khi gửi phản hồi qua WSGI, Werkzeug loại phần thân trong các trường hợp cần thiết. Vì vậy phải đặt ETag và metadata trước khi gọi helper, thay vì tự ghép chuỗi và so sánh header thủ công. Helper này không thay thế xử lý điều kiện ghi cho `PUT`/`PATCH`. Tham khảo [Werkzeug Response.make_conditional](https://werkzeug.palletsprojects.com/en/stable/wrappers/#werkzeug.wrappers.Response.make_conditional).

### Phân tích lựa chọn thiết kế

1. **Băm đúng byte JSON đã xuất:** cách tuần tự hóa cố định và hash của chính phần thân giúp strong ETag đổi khi byte đổi, thay vì gắn nhãn theo thời điểm mỗi lần đọc. Snapshot nhỏ được tính trước cũng tránh mã hóa và băm lại ở mỗi yêu cầu.
2. **Tách TTL theo lớp cache:** dữ liệu giống nhau cho mọi người nên cho phép `public`; `s-maxage=300` dành riêng cho shared cache, còn trình duyệt dùng `max-age=60`. Đây là mức trễ đã được chấp nhận trong kịch bản, không phải cam kết cập nhật tức thời.
3. **Giao phân tích điều kiện cho thư viện:** helper xử lý cú pháp validator như danh sách nhãn và so sánh yếu khi xác nhận đọc. Kiểm thử vẫn phải bảo vệ thứ tự ưu tiên giữa ETag và thời gian, vì chỉ kiểm tra đường đi nhãn khớp là chưa đủ.
4. **Đích chuyển hướng được tạo từ route:** `url_for("catalog")` tránh lệch URL khi sửa định tuyến; `308` diễn tả việc thay thế lâu dài URL đọc này. Nếu là kết quả sau thao tác ghi, thiết kế phải đổi sang `303`, không sao chép mã này máy móc.

### Các giới hạn được chủ động đặt ra

- Danh mục được mã hóa và băm một lần cho snapshot. Khi thay snapshot trong ví dụ, phải cập nhật cả thời điểm sửa; ETag được tính lại từ byte mới.
- Với dữ liệu từ cơ sở dữ liệu, không dùng một hằng số ETag cho tất cả các phiên bản. Một phiên bản snapshot có thể giúp kiểm tra sớm mà chưa cần tạo toàn bộ JSON, nhưng phải bao phủ mọi dữ liệu ảnh hưởng biểu diễn.
- Các worker WSGI phải nhìn thấy phiên bản dữ liệu nhất quán. Nếu mỗi worker tự tăng một bộ đếm riêng, client có thể nhận các nhãn khác nhau cho cùng trạng thái nghiệp vụ.
- Ví dụ chưa triển khai hồ sơ cá nhân, tác vụ ghi hoặc phân quyền. Không sao chép `public` sang các endpoint đó chỉ vì cùng nằm trong một ứng dụng.

### Kiểm tra trực tiếp các phản hồi

```bash
# Không tự đi theo chuyển hướng: xem Location và chính sách của URL cũ.
curl -i http://127.0.0.1:5000/old-catalog

# Đi theo chuyển hướng để quan sát thêm phản hồi của URL đích.
curl -i -L http://127.0.0.1:5000/old-catalog

# Lấy nội dung đầy đủ và ghi nhận ETag trong kết quả.
curl -i http://127.0.0.1:5000/catalog
```

Sau đó gửi lại ETag nhận được, thay toàn bộ giá trị minh họa bên dưới bằng giá trị thực, giữ dấu ngoặc kép:

```bash
curl -i \
  -H 'If-None-Match: "GIA_TRI_ETAG_NHAN_DUOC"' \
  http://127.0.0.1:5000/catalog
```

Nếu snapshot không đổi và nhãn được chép đúng, kết quả mong đợi là `304` không có nội dung. `curl` thông thường không tự giữ HTTP cache rồi tự xác nhận lại như trình duyệt; trong lệnh trên, chính người dùng cung cấp điều kiện. Không kết luận rằng cache hoạt động đầy đủ chỉ vì hai lệnh `curl` đều thành công.

### Kiểm thử ở tầng ứng dụng

Lưu đoạn kiểm tra sau vào `test_app.py` cạnh `app.py` trong dự án thực hành. Nó dùng test client, không cần máy chủ đang lắng nghe và không giả lập toàn bộ hành vi cache của trình duyệt hay CDN.

```python
from app import app, CATALOG_BYTES


def test_catalog_conditional_requests():
    with app.test_client() as client:
        first = client.get("/catalog")
        assert first.status_code == 200
        assert first.data == CATALOG_BYTES
        etag = first.headers["ETag"]

        unchanged = client.get(
            "/catalog", headers={"If-None-Match": etag}
        )
        assert unchanged.status_code == 304
        assert unchanged.data == b""
        assert unchanged.headers["ETag"] == etag
        assert unchanged.headers["Cache-Control"] == (
            first.headers["Cache-Control"]
        )

        # Với If-None-Match, việc xác nhận đọc dùng so sánh yếu.
        weak_match = client.get(
            "/catalog", headers={"If-None-Match": "W/" + etag}
        )
        assert weak_match.status_code == 304

        # Chỉ cần một nhãn trong danh sách khớp.
        list_match = client.get(
            "/catalog",
            headers={"If-None-Match": '"other-version", ' + etag},
        )
        assert list_match.status_code == 304

        # ETag không khớp: không để điều kiện thời gian lấn át.
        changed = client.get(
            "/catalog",
            headers={
                "If-None-Match": '"other-version"',
                "If-Modified-Since": first.headers["Last-Modified"],
            },
        )
        assert changed.status_code == 200
        assert changed.data == CATALOG_BYTES

        head = client.head("/catalog")
        assert head.status_code == 200
        assert head.data == b""
        assert int(head.headers["Content-Length"]) == len(CATALOG_BYTES)

        moved = client.get("/old-catalog", follow_redirects=False)
        assert moved.status_code == 308
        assert moved.headers["Location"] == "/catalog"
```

Kiểm tra `HEAD` và `304` đều không có phần thân nhưng vì **hai lý do khác nhau**. `HEAD` yêu cầu metadata của lần truy xuất, còn `304` báo điều kiện xác nhận cho thấy có thể dùng bản đã có. Không suy ra hai phản hồi tương đương chỉ vì `data == b""`.

Để chạy bộ kiểm thử trong môi trường ảo của người học:

```bash
python -m pip install pytest
python -m pytest -q test_app.py
```

**Nhánh biên cần quan sát:** `changed` gửi ETag không khớp nhưng ngày sửa vẫn khớp, nên phải nhận `200` cùng JSON. `weak_match` và `list_match` kiểm tra các cách biểu diễn điều kiện đọc hợp lệ, không chỉ trường hợp chuỗi header giống hệt nhau. Chạy đạt các assertion là tiêu chí ở tầng ứng dụng; vẫn cần kiểm tra header thực qua proxy trước khi đưa lên môi trường dùng chung. Cách dùng test client được trình bày trong [tài liệu kiểm thử Flask](https://flask.palletsprojects.com/en/stable/testing/).

## 6. Yêu cầu có điều kiện còn giúp tránh ghi đè dữ liệu

ETag có thể phục vụ kiểm soát cập nhật đồng thời, không chỉ tiết kiệm băng thông. Giả sử hai người đều đọc một tài liệu có strong ETag `"document-v12"`. Người thứ nhất lưu trước, tài liệu chuyển sang phiên bản 13. Người thứ hai không nên âm thầm ghi đè lên thay đổi đó.

```http
PUT /documents/7 HTTP/1.1
Host: example.test
If-Match: "document-v12"
Content-Type: application/json

{"title":"Tieu de da sua"}
```

Nếu phiên bản hiện tại không còn khớp, trả `412 Precondition Failed` và không áp dụng cập nhật này. Client có thể tải lại bản mới, cho người dùng hợp nhất thay đổi rồi gửi lại. `If-Match` dùng so sánh mạnh; weak ETag không đủ để bảo đảm điều kiện này.

Cần gắn kiểm tra với thao tác ghi **nguyên tử**. Mô hình “đọc phiên bản, so sánh trong Python, sau đó ghi không điều kiện” vẫn có khoảng trống để một giao dịch khác chen vào. Ví dụ ý tưởng ở tầng SQL:

```sql
UPDATE documents
SET title = :new_title, version = version + 1
WHERE id = :document_id AND version = :expected_version;
```

Lớp ứng dụng phải kiểm tra số hàng bị tác động, xử lý trường hợp tài liệu không tồn tại hoặc không đủ quyền, và ánh xạ lỗi điều kiện theo hợp đồng API. Các tham số là tham số ràng buộc, không ghép từ chuỗi nhập vào. Phiên bản dùng cho điều kiện phải được ánh xạ nhất quán với strong ETag của tài nguyên.

Phân biệt hai trường hợp dễ lẫn:

| Điều kiện | Khi điều kiện không cho phép tiếp tục | Phản hồi điển hình |
|---|---|---|
| `GET`/`HEAD` với `If-None-Match` khớp | Không cần truyền lại biểu diễn | `304` |
| Thao tác ghi với `If-Match` không khớp | Không được áp dụng thay đổi dựa trên bản cũ | `412` |
| Tạo mới với `If-None-Match: *`, nhưng tài nguyên đã tồn tại | Không được ghi đè tài nguyên hiện có | `412` |

Điều kiện luôn đi sau việc kiểm tra yêu cầu có hợp lệ và người gọi có quyền hay không. Không dùng ETag như một cách bỏ qua kiểm tra quyền, kể cả khi cuối cùng chỉ trả metadata và không có nội dung.

## 7. Vận hành và chẩn đoán theo từng lớp

Cache HTTP nằm trên đường đi của yêu cầu; cache trong Redis hoặc bộ nhớ tiến trình Python là cơ chế khác. Có thể giảm truy vấn cơ sở dữ liệu mà vẫn trả `200` đầy đủ, hoặc vẫn phải truy vấn cơ sở dữ liệu để quyết định `304`.

Khi kết quả không như mong đợi, lần theo luồng:

1. **Đọc phản hồi ở client.** Ghi nhận URL cuối, mã trạng thái, `Location`, `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Age` nếu có.
2. **Xác định yêu cầu có tới origin hay không.** Không có log ở origin chưa chắc là lỗi; cache còn fresh có thể trả lời trước đó.
3. **Đối chiếu các lớp.** So sánh cấu hình ứng dụng, proxy và CDN. Một lớp có thể ghi đè TTL, bỏ validator hoặc thay đổi khóa cache.
4. **Kiểm tra biểu diễn thực tế.** Có cá nhân hóa, đổi ngôn ngữ hoặc nén không? ETag có ổn định khi byte không đổi không?
5. **Phân biệt quan sát và kỳ vọng.** Tùy chọn tắt cache trong DevTools và thao tác tải lại đặc biệt có thể buộc xác nhận lại. Không dùng chế độ đó để suy ra hành vi tải trang bình thường.

Theo dõi riêng số yêu cầu không tới origin, tỷ lệ phản hồi có điều kiện nhận `304`, lượng byte truyền và độ trễ. Nhiều `304` không tự đồng nghĩa tối ưu: mỗi lần xác nhận vẫn có chi phí mạng và có thể vẫn có chi phí tính toán ở ứng dụng. Mục tiêu là đáp ứng yêu cầu độ mới với chi phí hợp lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Luôn `200` dù nội dung không đổi | Client không gửi điều kiện hoặc ETag được tạo ngẫu nhiên theo mỗi lần đọc, nên không xác nhận được bản cũ | Quan sát request; gửi lại ETag đã nhận và tạo nhãn ổn định từ byte hoặc phiên bản biểu diễn |
| Luôn `304` dù đã sửa nội dung | Dùng hằng số ETag hoặc snapshot worker chưa cập nhật, khiến client dùng nội dung cũ | Đổi nhãn theo biểu diễn, đồng bộ snapshot giữa worker và thêm kiểm thử đổi nội dung phải nhận `200` |
| Danh mục chậm cập nhật hơn mức sản phẩm cho phép | TTL ứng dụng và CDN không thống nhất; bản fresh cũ chưa cần hỏi origin | Đọc `Age` và TTL từng lớp; giảm TTL theo ngân sách độ trễ hoặc dùng cơ chế làm mất hiệu lực của hệ thống cache |
| Sai ngôn ngữ hoặc sai định dạng giữa các lần đọc | Thiếu trường thương lượng trong `Vary` hoặc cấu hình cache bỏ qua trường đó, nên chọn sai biến thể | Khai báo đúng `Vary`, kiểm tra cả `200`/`304`, cấu hình khóa cache và ETag tương ứng từng biểu diễn |
| Tải lại trang kết quả làm lặp thao tác ghi | Trả thẳng trang sau `POST`, hoặc dùng chuyển hướng giữ `POST`; PRG cũng không chặn mọi lần gửi trùng | Sau thành công trả `303` tới trang đọc kết quả; thêm cơ chế chống xử lý trùng và kiểm thử nghiệp vụ riêng |
| Đã đổi route nhưng client vẫn đến đích cũ | Chuyển hướng lâu dài đã được lưu; sửa origin không thu hồi ngay bản đã cache | Kiểm tra chuỗi `Location` với cache đang có; dùng chuyển hướng tạm khi đích chưa ổn định và TTL rõ ràng, làm mất hiệu lực ở lớp có hỗ trợ |
| Đặt `no-cache` rồi tưởng rằng dữ liệu không được lưu | Nhầm yêu cầu xác nhận lại với cấm lưu, nên dữ liệu vẫn có thể nằm trong cache | Dùng `no-store` nếu yêu cầu là không lưu; đánh giá riêng các bản đã phát ra trước khi siết chính sách |
| Trả JSON thông báo “không đổi” với mã `304` | Xem `304` như phản hồi JSON bình thường, trái hợp đồng không có phần thân | Bỏ phần thân, giữ metadata phù hợp và để framework hoàn tất phản hồi; assert `status_code == 304` và `data == b""` |

## Bài thực hành

Các tình huống sau độc lập, dùng dữ liệu giả lập và không cần tương tác với hệ thống bên ngoài.

### Đề bài

**A. Đọc tuổi cache.** Một phản hồi có `Cache-Control: public, max-age=60` đến trình duyệt với `Age: 20`. Bỏ qua độ trễ mạng và hiệu chỉnh đồng hồ; không có chỉ thị bổ sung trong yêu cầu hay phản hồi. Sau khi nằm thêm 15 giây trong cache, phản hồi còn fresh không? Sau đó nằm thêm 30 giây nữa thì sao? Nếu có ETag, client nên làm gì khi không còn được dùng trực tiếp?

**B. Chọn mã chuyển hướng.** Chọn mã và giải thích cho từng trường hợp: hiển thị trang kết quả sau khi lưu biểu mẫu; chuyển tạm một endpoint ghi mà phải giữ phương thức và nội dung; chuyển lâu dài URL của một API mà vẫn cần giữ phương thức.

**C. Phân biệt hai validator.** Biểu diễn hiện tại có ETag `"v9"` và thời điểm sửa `Wed, 15 Jan 2025 08:00:00 GMT`. Một `GET` chứa `If-None-Match: "v8"` và `If-Modified-Since: Wed, 15 Jan 2025 08:00:00 GMT`. Chọn `200` hoặc `304`, nêu điều kiện được ưu tiên.

**D. Mở rộng dự án Python.** Thiết kế endpoint `/me` trả JSON giả lập `{"name":"Hoc vien"}` cho người đã đăng nhập. Hai cấu hình sản phẩm độc lập là `allow_local_copy=True` (cho phép lưu ở trình duyệt nhưng phải kiểm tra lại mỗi lần dùng) và `False` (không cho lưu phản hồi). Giả định middleware xác thực đã đặt `g.user` thành hồ sơ giả lập khi thành công, hoặc `None` khi chưa đăng nhập; không tự tạo cơ chế đăng nhập trong bài này. Đầu ra cần có bảng chọn header cho hai cấu hình, hàm route hoặc pseudocode chi tiết, và kiểm thử cả nhánh `200` lẫn `401` để bảo đảm không mang `public` hoặc `s-maxage` do sao chép từ `/catalog`.

### Đáp án gợi ý

<details>
<summary>Mở đáp án bốn bài thực hành A–D</summary>

- **A:** Tuổi lần lượt khoảng 35 giây và 65 giây. Lần đầu còn tươi khoảng 25 giây; lần sau đã stale. Với chính sách thông thường của đề bài, client có thể xác nhận lại bằng `If-None-Match`. Server trả `304` nếu khớp, hoặc `200` kèm biểu diễn mới nếu không khớp.
- **B:** Lần lượt là `303`, `307`, `308`. Hai trường hợp cuối cần bảo toàn thao tác; trường hợp đầu chuyển sang truy xuất kết quả.
- **C:** `200`, giả sử yêu cầu hợp lệ và người gọi có quyền. ETag không khớp, còn `If-Modified-Since` phải được bỏ qua do có `If-None-Match`.
- **D:** Chọn chính sách theo bảng dưới. `private` ngăn shared cache lưu; `no-cache` buộc xác nhận trước mỗi lần dùng lại, còn `no-store` cấm lưu phản hồi. Cả hai vẫn cần xác thực và phân quyền trước khi đọc hồ sơ.

| Điều kiện | Kết quả | `Cache-Control` |
|---|---|---|
| Có `g.user`, cho phép lưu cục bộ | `200` với hồ sơ của người gọi | `private, no-cache` |
| Có `g.user`, không cho lưu | `200` với hồ sơ của người gọi | `no-store` |
| Chưa đăng nhập, ở cả hai cấu hình | `401` với thông báo chung, không trả hồ sơ | `no-store` |

Pseudocode route và kiểm thử dùng middleware giả lập chỉ trong test:

```text
route GET /me:
    nếu g.user là None:
        trả JSON {"error":"authentication_required"}, 401,
            Cache-Control = "no-store"
    nếu allow_local_copy là True:
        policy = "private, no-cache"
    ngược lại:
        policy = "no-store"
    trả JSON {"name": g.user.name}, 200, Cache-Control = policy

với mỗi allow_local_copy trong [True, False]:
    tạo ứng dụng test với cấu hình tương ứng
    middleware test gán g.user = hồ sơ {name: "Hoc vien"}
    gọi GET /me; kiểm tra status = 200 và JSON đúng hồ sơ giả lập
    kiểm tra Cache-Control bằng đúng policy trong bảng
    kiểm tra các directive không chứa public hoặc s-maxage
    middleware test gán g.user = None
    gọi GET /me; kiểm tra status = 401 và không có trường name
    kiểm tra Cache-Control = "no-store", không public hoặc s-maxage
```

Trong nhánh cho phép lưu, có thể bổ sung validator của đúng hồ sơ để tiết kiệm truyền lại dữ liệu; không có validator vẫn có thể xác nhận lại bằng cách nhận `200` mới. Không lấy nhãn của `/catalog` cho `/me`, và không bật middleware giả lập này ở môi trường thật.

</details>

## Câu hỏi tự kiểm tra

1. `private` có đồng nghĩa với dữ liệu đã được mã hóa và người gọi đã được phân quyền không? Vì sao?
2. Vì sao phản hồi vẫn fresh có thể chưa phản ánh lần sửa dữ liệu vừa diễn ra ở cơ sở dữ liệu?
3. `HEAD` nhận `200` và `GET` có điều kiện nhận `304` đều không có phần thân. Hai kết quả này khác nhau về ý nghĩa thế nào?
4. Khi client nhận `304` nhưng không còn bản nội dung tương ứng, nó có thể hiển thị JSON từ chính phản hồi đó không? Cần làm gì?
5. Vì sao weak ETag có thể dùng cho `If-None-Match` khi đọc nhưng không đủ cho `If-Match` để bảo vệ cập nhật?
6. Đổi chính sách một route từ `public, max-age=300` sang `no-store` có lập tức xóa được mọi bản đã lưu trước đó không? Tại sao?

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. Không. `private` chỉ hạn chế phạm vi lưu HTTP cache; mã hóa đường truyền và kiểm tra quyền là các trách nhiệm riêng của HTTPS và ứng dụng.
2. Cache được phép dùng bản còn fresh mà chưa hỏi origin. TTL là khoảng trễ được chấp nhận; cập nhật cơ sở dữ liệu không tự báo cho mọi cache đổi bản.
3. `HEAD 200` mô tả biểu diễn mà một lần đọc thành công sẽ trả, nhưng phương thức này không truyền nội dung. `304` là kết quả xác nhận lại để dùng nội dung đã có, không phải một biểu diễn mới rỗng.
4. Không, `304` không mang JSON thay thế. Client cần lấy lại phản hồi đầy đủ, chẳng hạn gửi `GET` không có validator của bản đã mất, vì không có nội dung để ghép với metadata xác nhận.
5. Xác nhận đọc bằng `If-None-Match` dùng so sánh yếu, chấp nhận mức tương đương phù hợp của biểu diễn. `If-Match` cần so sánh mạnh để điều kiện ghi dựa trên phiên bản đủ chính xác; cập nhật vẫn phải kiểm tra và ghi nguyên tử.
6. Không. Chỉ thị mới áp dụng cho phản hồi nhận được; cache còn bản fresh cũ có thể chưa hỏi origin để biết chính sách đã đổi. Cần xử lý các bản cũ bằng cơ chế làm mất hiệu lực có sẵn hoặc chờ thời hạn phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra mã chuyển hướng theo mục đích: `303` sau lưu biểu mẫu, `307`/`308` khi cần giữ phương thức.
- [ ] Kiểm tra đích `Location` do route hoặc tập đích được kiểm soát tạo ra, không có vòng lặp chuyển hướng.
- [ ] Phân loại phản hồi công khai, riêng tư và không được lưu; kiểm tra cả nhánh lỗi trước khi đặt `public`.
- [ ] Ghi rõ TTL cho trình duyệt và shared cache theo độ trễ dữ liệu được chấp nhận, không cộng lại `Age` như thời hạn mới.
- [ ] Xác nhận ETag ổn định khi byte không đổi và thay đổi khi biểu diễn thay đổi; kiểm tra nhất quán giữa worker.
- [ ] Kiểm thử nhãn khớp trả `304` không có phần thân và nhãn không khớp trả `200` với nội dung hiện hành.
- [ ] Kiểm thử `If-None-Match` được ưu tiên hơn `If-Modified-Since`, bao gồm danh sách nhãn và weak ETag khi đọc.
- [ ] Khai báo và kiểm tra `Vary` cùng khóa cache cho từng trường thương lượng đang sử dụng, kể cả lớp nén.
- [ ] Với thao tác ghi dùng `If-Match`, kiểm tra quyền và gắn so sánh phiên bản với cập nhật nguyên tử; nhãn lỗi thời không được ghi đè.
- [ ] Quan sát header qua proxy/CDN thật của môi trường triển khai và có phương án xử lý bản cache cũ khi đổi URL hoặc siết chính sách lưu.

## Tổng kết

Điểm cốt lõi là thiết kế đủ ba lớp: **chuyển hướng giữ đúng ý định của thao tác; chính sách cache giữ đúng mức độ mới và phạm vi chia sẻ; validator giúp xác nhận hoặc cập nhật dựa trên đúng phiên bản**. Các quyết định này nên được ghi vào kiểm thử và cấu hình triển khai, không chỉ tồn tại trong phần xử lý của một route.

## Tài liệu tham khảo

1. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): tra mục 8.8 về validator, mục 13 về yêu cầu có điều kiện và mục 15.4 về chuyển hướng, bao gồm phản hồi `304`.
2. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): tra mục 4 về chọn bản cache, tính độ tươi, xác nhận lại và mục 5.2 về chỉ thị `Cache-Control`.
3. [Werkzeug — Response.make_conditional](https://werkzeug.palletsprojects.com/en/stable/wrappers/#werkzeug.wrappers.Response.make_conditional): tra tham số, phạm vi `GET`/`HEAD` và cách helper phối hợp với ETag đã đặt trên response.
4. [Flask — Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/): tra cách gửi request, header và kiểm tra response bằng test client mà không chạy máy chủ thật.
