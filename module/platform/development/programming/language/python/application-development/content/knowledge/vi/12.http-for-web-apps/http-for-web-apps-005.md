# Cookie, session và tính không trạng thái của HTTP

> **Trọng tâm bài học:** Phân biệt tính không trạng thái của HTTP, quy tắc trình duyệt gửi cookie và nơi ứng dụng Python giữ dữ liệu session. **Nguyên tắc cốt lõi:** Mỗi request phải cung cấp ngữ cảnh có thể kiểm chứng; cookie còn tồn tại không đủ chứng minh phiên còn hợp lệ hay người dùng có quyền thực hiện hành động.

## Mục tiêu học tập

- Phân biệt cookie trình duyệt, session ứng dụng và kết nối HTTP bằng một luồng nhiều request.
- Giải thích phạm vi gửi cookie và tác dụng riêng của `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` cùng thời hạn lưu.
- So sánh session phía máy chủ với session trong cookie đã ký theo tính bí mật, thu hồi và chia sẻ giữa worker.
- Xây dựng luồng lưu tùy chọn Flask có CSRF, kiểm tra đầu vào và kiểm thử cookie jar độc lập.
- Kiểm chứng chính sách hết hạn, đăng xuất và hành vi nhiều worker mà không ghi cookie hoặc khóa ký vào log.

Một ứng dụng Python có thể phục vụ liên tiếp ba request từ cùng một trình duyệt: mở trang chủ, lưu tùy chọn ngôn ngữ rồi xem trang cá nhân. Người dùng thấy một quá trình liên tục, nhưng HTTP không tự gắn ba request đó thành một phiên đăng nhập. Ứng dụng phải thiết kế cách nhận diện ngữ cảnh giữa các request.

Bài học này phân biệt ba lớp thường bị trộn lẫn: **HTTP truyền thông điệp**, **cookie là một cơ chế lưu và gửi lại dữ liệu của trình duyệt**, còn **session là cách ứng dụng tổ chức trạng thái qua nhiều request**. Những phân biệt này quyết định cách xây dựng đăng nhập, lưu tùy chọn, chạy nhiều worker và phát hành ứng dụng an toàn.

## 1. “Không trạng thái” không có nghĩa là máy chủ không được lưu dữ liệu

HTTP là giao thức không trạng thái: mỗi request có thể được hiểu độc lập theo ngữ nghĩa của nó; giao thức không yêu cầu máy chủ nhớ một chuỗi request trước đó để hiểu request hiện tại. Khi cần ngữ cảnh, request phải mang thông tin đủ để ứng dụng tìm hoặc xác định ngữ cảnh ấy.

Ví dụ, hai thông điệp sau không tự chứng minh rằng chúng thuộc cùng một người:

```http
GET /profile HTTP/1.1
Host: app.example.test
```

```http
GET /settings HTTP/1.1
Host: app.example.test
```

Ứng dụng có thể nhận một định danh phiên qua cookie, tra dữ liệu phiên và từ đó xác định tài khoản. Tính không trạng thái của HTTP vẫn giữ nguyên: thông tin để tra phiên được gửi lại trong từng request liên quan.

Cần tách những khái niệm sau:

| Khái niệm | Nó duy trì điều gì? | Có tự tạo phiên ứng dụng không? |
| --- | --- | --- |
| Kết nối TCP/TLS được tái sử dụng | Kênh truyền giữa các bên | Không |
| Nhiều luồng HTTP/2 trên một kết nối | Việc truyền nhiều request đồng thời | Không |
| Cookie | Dữ liệu trình duyệt lưu và gửi theo phạm vi | Không; ứng dụng quyết định ý nghĩa dữ liệu |
| Session ứng dụng | Ngữ cảnh như người dùng, giỏ hàng hoặc tùy chọn | Có, theo thiết kế của ứng dụng |
| Bản ghi trong cơ sở dữ liệu | Dữ liệu bền vững của nghiệp vụ | Không nhất thiết liên quan đến session |

Không dùng địa chỉ IP, một kết nối mở hay số thứ tự worker làm định danh đăng nhập. Một IP có thể đại diện nhiều người; một người có thể đổi mạng; các request của họ có thể đến nhiều worker khác nhau. Ứng dụng ASGI cũng không làm session tự xuất hiện: bất đồng bộ thay đổi cách xử lý tác vụ, không thay thế cơ chế nhận diện phiên.

## 2. Cookie: trình duyệt lưu gì và gửi lại khi nào?

### Hai chiều trao đổi

Máy chủ yêu cầu trình duyệt lưu cookie bằng trường phản hồi `Set-Cookie`. Ở request tiếp theo nằm trong phạm vi phù hợp, trình duyệt gửi lại cặp tên–giá trị bằng trường `Cookie`.

Ví dụ một phản hồi minh họa, trong đó giá trị định danh là dữ liệu giả dùng để giải thích:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-store
Set-Cookie: __Host-app_session=opaque-example-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: language=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
```

Request tiếp theo có thể chứa:

```http
GET /settings HTTP/1.1
Host: app.example.test
Cookie: __Host-app_session=opaque-example-id; language=vi
```

Các thuộc tính `Secure`, `HttpOnly`, `SameSite` và `Path` không được gửi lại trong trường `Cookie`. Chúng là quy tắc trình duyệt áp dụng khi lưu, cung cấp và gửi cookie. Máy chủ cũng không nhận được thời điểm hết hạn chỉ từ trường `Cookie`.

Khi đặt nhiều cookie, tạo **nhiều trường `Set-Cookie` riêng biệt**. Không nối chúng thành một chuỗi phân tách bằng dấu phẩy; đặc biệt, định dạng ngày trong `Expires` vốn có thể chứa dấu phẩy. Trong Python, nên dùng API cookie của framework thay vì tự ghép và phân tích header.

### Những thuộc tính cần hiểu trước khi cấu hình

| Thuộc tính | Ý nghĩa thực tế | Điều nó không bảo đảm |
| --- | --- | --- |
| `Secure` | Chỉ gửi cookie qua kênh HTTPS theo quy tắc của trình duyệt | Không mã hóa dữ liệu cookie tại nơi lưu và không thay cho cấu hình HTTPS đúng |
| `HttpOnly` | Không cung cấp cookie cho JavaScript qua các API đọc cookie thông thường | Không ngăn trình duyệt gửi cookie trong request do JavaScript tạo và không xử lý mọi rủi ro từ mã chạy trong trang |
| `SameSite=Lax` | Hạn chế gửi cookie trong nhiều ngữ cảnh khác site, nhưng vẫn cho phép một số điều hướng cấp cao nhất với phương thức an toàn | Không thay thế cơ chế chống CSRF của ứng dụng |
| `SameSite=Strict` | Hạn chế chặt hơn việc gửi cookie từ ngữ cảnh khác site | Có thể khiến trải nghiệm đi từ liên kết bên ngoài khác mong muốn |
| `SameSite=None` | Cho phép cookie tham gia ngữ cảnh khác site, với điều kiện `Secure` trên các trình duyệt hiện đại | Không vượt qua được mọi chính sách chặn cookie bên thứ ba |
| `Path` | Giới hạn các đường dẫn request phù hợp để trình duyệt gửi cookie | Không phải ranh giới phân quyền giữa các phần của ứng dụng |
| `Domain` | Mở phạm vi đến domain và các subdomain phù hợp | Không nên đặt rộng chỉ để “cho chắc” |
| `Max-Age` | Thời gian sống tính bằng giây kể từ khi nhận cookie; giá trị không dương dùng để hết hạn ngay | Không tự làm mất hiệu lực bản ghi session phía máy chủ |
| `Expires` | Thời điểm hết hạn tuyệt đối | Không thay cho kiểm tra hạn phiên tại máy chủ |

Nếu không đặt `Domain`, cookie là **host-only**: phạm vi host hẹp hơn cookie đặt `Domain` để dùng chung nhiều subdomain. Nếu cả `Max-Age` và `Expires` đều có hiệu lực trong một cookie, `Max-Age` được ưu tiên. Không nên dựa vào các giá trị mặc định khi chính sách phiên là quan trọng; hãy cấu hình rõ ràng.

Tiền tố `__Host-` bổ sung ràng buộc cho các trình duyệt hỗ trợ: cookie phải có `Secure`, có `Path=/` và không có `Domain`. Nó phù hợp cho cookie phiên của một host. Tiền tố này không làm giá trị cookie trở thành bí mật và không thay cho việc kiểm tra phiên.

### Cookie phiên và cookie lâu dài

- **Session cookie của trình duyệt** không có `Max-Age` hoặc `Expires`. Nó thường gắn với phiên duyệt web, nhưng cơ chế khôi phục phiên của trình duyệt có thể giữ lại cookie qua lần đóng/mở ứng dụng.
- **Persistent cookie** có thời hạn lưu rõ ràng. Trình duyệt có thể xóa nó sớm hơn do người dùng hoặc chính sách riêng tư.
- **Session ứng dụng** là khái niệm khác. Nó có thể hết hạn tại máy chủ trong khi cookie vẫn còn; ngược lại, cookie có thể đã mất trong khi bản ghi phiên chưa được dọn khỏi kho lưu.

Vì vậy, “đóng trình duyệt là đăng xuất chắc chắn” không phải một chính sách bảo mật đủ tin cậy. Ứng dụng phải tự kiểm tra thời hạn và điều kiện hợp lệ của phiên.

### Site không đồng nghĩa với origin

Origin bao gồm scheme, host và cổng. Phạm vi site dùng trong chính sách `SameSite` dựa trên scheme và domain có thể đăng ký, không giống phép so sánh origin. Hai subdomain có thể khác origin nhưng cùng site.

Hệ quả khi tích hợp frontend và API: CORS, phạm vi cookie và `SameSite` giải quyết các vấn đề khác nhau. Cho phép CORS không tự khiến trình duyệt gửi cookie; cấu hình gửi credentials cũng không khiến một cookie sai phạm vi trở nên hợp lệ. Đặc biệt, không dùng cấu hình CORS làm cơ chế xác thực hoặc chống CSRF.

## 3. Session là một thiết kế của ứng dụng

Một session thường biểu diễn những dữ liệu như:

- Định danh tài khoản đã xác thực.
- Thời điểm tạo và thời điểm hoạt động gần nhất.
- Tùy chọn giao diện hoặc bước đang làm trong một quy trình.
- Dữ liệu phục vụ kiểm tra yêu cầu của ứng dụng, chẳng hạn thông tin chống CSRF.

Có hai mô hình phổ biến.

### Mô hình A: cookie chứa định danh, dữ liệu phiên ở máy chủ

```mermaid
flowchart LR
    A["Trình duyệt gửi cookie định danh"] --> B["Ứng dụng Python nhận request"]
    B --> C["Tra dữ liệu và hạn phiên trong kho chung"]
    C --> D{"Phiên còn hợp lệ?"}
    D -->|Có| E["Kiểm tra quyền trên endpoint và tài nguyên"]
    E -->|Đủ quyền| F["Xử lý nghiệp vụ và phản hồi"]
    E -->|Thiếu quyền| H["Từ chối hành động"]
    D -->|Không| G["Yêu cầu xác thực lại nếu cần"]
    F --> A
    G --> A
    H --> A
```

Giá trị cookie là một định danh ngẫu nhiên, khó đoán, không chứa ý nghĩa nghiệp vụ. Ứng dụng tra nó trong Redis, cơ sở dữ liệu hoặc kho phiên phù hợp. Định danh phiên cần được đối xử như một thông tin đăng nhập: bên có nó có thể được hệ thống nhận diện là cùng phiên nếu những điều kiện khác đều hợp lệ.

Ưu điểm quan trọng là máy chủ có thể thu hồi một phiên bằng cách vô hiệu hóa bản ghi tương ứng. Đổi lại, mỗi request liên quan cần khả năng truy cập kho phiên; hệ thống phải quản lý thời hạn, tính sẵn sàng và cập nhật đồng thời.

### Mô hình B: cookie chứa dữ liệu phiên đã được ký

Dữ liệu phiên được tuần tự hóa, ký bằng khóa bí mật của ứng dụng và gửi cho trình duyệt. Khi cookie quay lại, máy chủ kiểm tra chữ ký và các điều kiện hợp lệ trước khi sử dụng dữ liệu. Session mặc định của Flask là một ví dụ của mô hình này.

**Chữ ký bảo vệ tính toàn vẹn, không mặc nhiên bảo vệ tính bí mật.** Người cầm cookie có thể đọc nội dung của định dạng không mã hóa, dù không được phép tự sửa để tạo một cookie được ứng dụng chấp nhận. Không lưu mật khẩu, khóa API, thông tin thanh toán hoặc dữ liệu riêng tư vào session chỉ vì framework gọi đó là “secure cookie”.

| Tiêu chí | Session phía máy chủ | Session trong cookie đã ký |
| --- | --- | --- |
| Nội dung trình duyệt giữ | Thường chỉ là định danh mờ | Dữ liệu phiên cùng thông tin xác thực tính toàn vẹn |
| Dung lượng phù hợp | Cookie nhỏ; dữ liệu nằm trong kho phiên | Rất nhỏ; bị giới hạn bởi cookie và header |
| Thu hồi một phiên | Có thể vô hiệu hóa bản ghi | Cần thiết kế bổ sung nếu muốn thu hồi trước khi hết hạn |
| Chia sẻ giữa worker | Dùng chung kho phiên | Dùng chung cấu hình và khóa ký phù hợp |
| Tính bí mật của dữ liệu | Nội dung phiên không cần gửi cho trình duyệt | Ký đơn thuần không che nội dung |
| Rủi ro cập nhật đồng thời | Cần cơ chế cập nhật nhất quán tại kho | Các phản hồi có thể ghi đè trạng thái cookie của nhau |

Không có kết luận “cookie luôn an toàn hơn session” hoặc ngược lại: một mô hình session thường **dùng cookie làm phương tiện vận chuyển**. Điều cần so sánh là dữ liệu ở đâu, được xác minh thế nào và có thể thu hồi ra sao.

Cookie có giới hạn kích thước ở mức vài kilobyte trong các triển khai phổ biến; còn có chi phí tên, thuộc tính, mã hóa và chữ ký. Header cũng có giới hạn tại máy chủ hoặc proxy. Không dùng cookie làm kho giỏ hàng đầy đủ hay nơi lưu kết quả truy vấn lớn. Cookie phù hợp được gửi lại theo request, nên dung lượng của nó còn tạo chi phí đường truyền lặp lại.

## 4. Vòng đời phiên phải có quy tắc rõ ràng

### Tạo và nâng cấp phiên sau xác thực

Một luồng đăng nhập dùng session phía máy chủ thường gồm:

1. Người dùng gửi thông tin đăng nhập qua HTTPS đến endpoint có cơ chế chống CSRF phù hợp.
2. Ứng dụng kiểm tra thông tin bằng hệ thống xác thực của mình.
3. Sau khi xác thực thành công, ứng dụng cấp định danh phiên mới, gắn với tài khoản và thời hạn. Không chỉ gắn quyền đăng nhập vào một định danh cũ mà bỏ qua chính sách thay mới.
4. Ứng dụng gửi cookie với phạm vi và thuộc tính phù hợp.
5. Request sau mang cookie; ứng dụng kiểm tra bản ghi phiên còn hợp lệ trước khi dùng định danh người dùng.

Không tạo định danh phiên từ số thứ tự tài khoản, email hay timestamp. Dùng cơ chế sinh ngẫu nhiên an toàn và API quản lý phiên đã được framework hoặc thư viện thiết kế cho mục đích đó. Khi tăng mức đặc quyền hoặc thay đổi trạng thái xác thực quan trọng, xem xét thay mới phiên theo cùng nguyên tắc.

Có session hợp lệ không đồng nghĩa với được phép làm mọi việc. Từng endpoint vẫn phải kiểm tra quyền trên tài nguyên và hành động cụ thể. Với quyền thường xuyên thay đổi, đừng để một bản sao quyền cũ trong session được tin dùng vô hạn.

### Hết hạn do không hoạt động và hết hạn tuyệt đối

Hai mốc thời gian thường cần tách biệt:

- **Idle timeout:** hết hạn khi không có hoạt động phù hợp trong một khoảng thời gian.
- **Absolute timeout:** hết hạn sau một khoảng thời gian kể từ khi tạo, dù người dùng vẫn hoạt động.

Ví dụ một chính sách minh họa: phiên hết hạn sau 30 phút không hoạt động hoặc sau 8 giờ kể từ khi tạo, tùy mốc nào đến trước. Đây không phải con số mặc định áp dụng cho mọi sản phẩm. Một ứng dụng có thao tác nhạy cảm có thể yêu cầu xác thực lại ở thời điểm cụ thể.

Kho phiên có TTL giúp dọn dữ liệu, nhưng logic xác thực vẫn phải từ chối phiên đã hết hạn. Đừng coi việc một bản ghi chưa được tác vụ dọn rác xóa là bằng chứng nó còn hợp lệ. Dùng thời gian phía máy chủ theo quy ước nhất quán, không tin mốc do trình duyệt tự khai báo.

### Đăng xuất không chỉ là xóa giao diện

Với session phía máy chủ, đăng xuất cần vô hiệu hóa phiên trong kho và yêu cầu trình duyệt hết hạn cookie. Khi xóa cookie, phải nhắm đúng tên và phạm vi `Path`/`Domain` đã dùng lúc đặt; giữ các thuộc tính bảo mật phù hợp, đặc biệt với cookie có tiền tố ràng buộc như `__Host-`.

Với session chỉ lưu trong cookie đã ký, xóa cookie làm trình duyệt hiện tại ngừng gửi nó, nhưng không tự tạo một cơ chế thu hồi tại máy chủ đối với một bản sao cookie còn hạn. Nếu sản phẩm cần đăng xuất tất cả thiết bị, thu hồi ngay khi đổi mật khẩu hoặc khóa tài khoản, phải thiết kế thêm việc kiểm tra phiên bản xác thực, danh sách phiên hay một hình thức trạng thái phía máy chủ thích hợp.

Đổi khóa ký có thể ảnh hưởng tới nhiều phiên cùng lúc. Không coi đó là thao tác thay thế thông thường cho việc thu hồi một phiên cụ thể.

## 5. Sản phẩm mẫu: lưu tùy chọn bằng session mặc định của Flask

Ví dụ sau không phải hệ thống đăng nhập. Nó lưu một tùy chọn không nhạy cảm là ngôn ngữ, để quan sát vòng request–cookie–request. Vì dùng session mặc định của Flask, dữ liệu nằm trong cookie đã ký, **không phải một bản ghi Redis ẩn phía sau**.

**Kịch bản đầu-cuối:** Một client mới mở trang tùy chọn và thấy `vi`, gửi biểu mẫu chọn `en`, nhận chuyển hướng `303` rồi tải trang `200` hiển thị `en`. Client độc lập vẫn thấy `vi`. Sản phẩm gồm `app.py` hoàn chỉnh bên dưới và `test_preferences.py` kiểm tra kết quả; không cần cơ sở dữ liệu vì chỉ lưu lựa chọn giao diện nhỏ, không nhạy cảm.

Phần chống CSRF dùng `Flask-WTF` thay vì tự xây cơ chế kiểm tra token. Cookie được cấu hình cho HTTPS; ví dụ kiểm tra bằng test client bên dưới không cần mở một máy chủ HTTPS thực.

### Chuẩn bị môi trường học tập

Trong môi trường ảo của dự án, cài phụ thuộc:

```bash
python -m pip install Flask Flask-WTF pytest
```

Tạo một khóa có độ ngẫu nhiên cao, chẳng hạn bằng:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Đặt giá trị vừa tạo vào biến môi trường `APP_SECRET_KEY` bằng cơ chế cấu hình của môi trường chạy. Không chép khóa vào mã nguồn, không đưa vào log và không tạo một khóa khác nhau cho từng worker. Khi phát hành, lưu cấu hình này ổn định trong nơi quản lý bí mật; khóa thay đổi sau mỗi lần khởi động sẽ làm các phiên cũ không còn được xác minh theo khóa trước nếu không có chính sách chuyển tiếp tương ứng. Dự án thực tế cũng cần ghi nhận và cố định các phiên bản phụ thuộc đã kiểm thử.

### Mã ứng dụng minh họa trong `app.py`

```python
import os
from datetime import timedelta

from flask import (
    Flask,
    abort,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFProtect

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ["APP_SECRET_KEY"],
    SESSION_COOKIE_NAME="__Host-python_app_session",
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_PATH="/",
    SESSION_COOKIE_DOMAIN=None,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    SESSION_REFRESH_EACH_REQUEST=False,
)

CSRFProtect(app)

PAGE = """
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tùy chọn ngôn ngữ</title>
  </head>
  <body>
    <p>Ngôn ngữ hiện tại: {{ language }}</p>
    <form method="post" action="{{ url_for('save_preferences') }}">
      <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
      <label for="language">Ngôn ngữ</label>
      <select id="language" name="language">
        <option value="vi" {% if language == 'vi' %}selected{% endif %}>
          Tiếng Việt
        </option>
        <option value="en" {% if language == 'en' %}selected{% endif %}>
          English
        </option>
      </select>
      <button type="submit">Lưu</button>
    </form>
  </body>
</html>
"""


@app.before_request
def configure_session_lifetime():
    # Chỉ thay đổi cờ khi cần, tránh đánh dấu phiên đã sửa ở mọi lần đọc.
    if not session.permanent:
        session.permanent = True


@app.after_request
def prevent_caching_personalized_page(response):
    # Trang chứa trạng thái phiên và token của biểu mẫu.
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return render_template_string(
        PAGE,
        language=session.get("language", "vi"),
    )


@app.post("/preferences")
def save_preferences():
    language = request.form.get("language")
    if language not in {"vi", "en"}:
        abort(400)

    session["language"] = language
    return redirect(url_for("index"), code=303)
```

Không dùng máy chủ phát triển làm máy chủ sản xuất. Khi đưa ví dụ lên trình duyệt, triển khai qua WSGI và HTTPS đúng cấu hình để cookie `Secure` hoạt động như dự kiến. Nếu TLS kết thúc ở reverse proxy, chỉ tin các header chuyển tiếp từ proxy đã được cấu hình tin cậy; việc nhận biết scheme còn ảnh hưởng tới những thành phần khác của ứng dụng.

### Theo dõi luồng chạy

1. `GET /` đọc ngôn ngữ từ session, mặc định là `vi`. Việc tạo token CSRF và cấu hình phiên có thể làm phản hồi đầu tiên đặt cookie.
2. Người dùng chọn `en` và gửi biểu mẫu. Trình duyệt gửi cookie hiện có cùng dữ liệu biểu mẫu chứa token CSRF.
3. `Flask-WTF` kiểm tra yêu cầu POST. Route chỉ chấp nhận các giá trị ngôn ngữ nằm trong tập đã định nghĩa.
4. Lệnh `session["language"] = language` thay đổi nội dung phiên. Flask tạo giá trị cookie đã ký mới khi hoàn tất phản hồi.
5. Mã `303` yêu cầu client chuyển sang một request GET. Trang sau đọc lại ngôn ngữ `en` từ session.

`HttpOnly` không cản trở luồng này: trình duyệt tự gửi cookie; JavaScript không cần đọc giá trị cookie. Token trong biểu mẫu và cookie phiên có chức năng khác nhau, không được đánh đồng thành một thứ.

Trong cấu hình trên, phiên được đặt là permanent và có thời hạn 30 phút khi cookie được phát hành. `SESSION_REFRESH_EACH_REQUEST=False` không tự gia hạn chỉ vì một request đọc phiên, nhưng một lần sửa và lưu phiên có thể phát hành cookie với thời hạn mới. Vì thế, cấu hình này **không tương đương** với chính sách “tuyệt đối 30 phút tính từ lần tạo đầu tiên” hay một cơ chế idle timeout riêng có lưu vết ở máy chủ. Nếu cần các chính sách đó, phải triển khai và kiểm tra chúng rõ ràng.

### Kiểm tra luồng bình thường bằng test client

Lưu đoạn kiểm tra sau thành `test_preferences.py` cạnh `app.py` trong dự án của người học. `APP_SECRET_KEY` phải có trong môi trường trước khi nhập `app`. Test client giữ cookie giữa các request như một client có cookie jar; không cần tự chép cookie hoặc tự tính chữ ký.

```python
import re

from app import app


def test_language_preference_round_trip():
    client = app.test_client()
    base_url = "https://localhost"

    first = client.get("/", base_url=base_url)
    first_html = first.get_data(as_text=True)
    assert first.status_code == 200
    assert "Ngôn ngữ hiện tại: vi" in first_html
    assert first.headers["Cache-Control"] == "no-store"

    session_cookie = next(
        value
        for value in first.headers.getlist("Set-Cookie")
        if value.startswith("__Host-python_app_session=")
    )
    assert "Secure" in session_cookie
    assert "HttpOnly" in session_cookie
    assert "SameSite=Lax" in session_cookie
    assert "Path=/" in session_cookie
    assert "Domain=" not in session_cookie

    match = re.search(
        r'name="csrf_token" value="([^"]+)"',
        first_html,
    )
    assert match is not None
    token = match.group(1)

    saved = client.post(
        "/preferences",
        base_url=base_url,
        data={"language": "en", "csrf_token": token},
        headers={"Referer": f"{base_url}/"},
    )
    assert saved.status_code == 303

    next_page = client.get("/", base_url=base_url)
    assert "Ngôn ngữ hiện tại: en" in next_page.get_data(as_text=True)

    independent_client = app.test_client()
    independent_page = independent_client.get("/", base_url=base_url)
    assert "Ngôn ngữ hiện tại: vi" in independent_page.get_data(as_text=True)

    # Dữ liệu biểu mẫu ngoài tập cho phép phải bị từ chối, không đổi tùy chọn.
    invalid_language = client.post(
        "/preferences",
        base_url=base_url,
        data={"language": "fr", "csrf_token": token},
        headers={"Referer": f"{base_url}/"},
    )
    assert invalid_language.status_code == 400

    # CSRF vẫn được bật trong kiểm thử nhánh từ chối.
    missing_token = client.post(
        "/preferences",
        base_url=base_url,
        data={"language": "vi"},
        headers={"Referer": f"{base_url}/"},
    )
    assert missing_token.status_code == 400
    unchanged_page = client.get("/", base_url=base_url)
    assert "Ngôn ngữ hiện tại: en" in unchanged_page.get_data(as_text=True)
```

Với khóa môi trường đã đặt, chạy `python -m pytest -q` trong dự án của người học. Kết quả mong đợi là hàm kiểm thử đi qua mọi assertion, bao gồm hai phản hồi `400` mà không làm mất lựa chọn `en`. Đây là kỳ vọng để người học kiểm chứng, không phải cam kết đã chạy trên mọi tổ hợp phiên bản.

Trường `Referer` trong request POST mô phỏng một lần gửi biểu mẫu cùng origin qua HTTPS, phù hợp với phép kiểm tra HTTPS mặc định của `Flask-WTF`. Phần kiểm tra hai client cho thấy phiên không phải một biến toàn cục dùng chung cho mọi khách truy cập. Hai test client độc lập có cookie jar độc lập. Kiểm tra bằng test client không thay thế kiểm tra trên trình duyệt thật: chính sách cookie, HTTPS, điều hướng từ site khác và proxy vẫn cần được xác nhận trong môi trường phát hành.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Lưu tối thiểu trong cookie đã ký:** Chỉ `language` cùng dữ liệu điều khiển phiên/CSRF của thư viện cần đi qua client; không đưa hồ sơ riêng tư vào cookie. Lựa chọn này đơn giản cho tùy chọn giao diện nhưng không phải cơ chế thu hồi phiên đăng nhập phía máy chủ.
2. **Tách thay đổi trạng thái khỏi đọc trang:** `GET /` hiển thị, `POST /preferences` kiểm tra CSRF và tập giá trị hợp lệ rồi chuyển hướng `303`. Nhờ vậy tải lại trang đích không gửi lại thao tác lưu biểu mẫu.
3. **Cấu hình cookie và cache rõ ràng:** `__Host-`, `Secure`, `Path=/`, không `Domain`, `HttpOnly` và `SameSite=Lax` giảm phạm vi sử dụng không cần thiết; `no-store` tránh lưu trang chứa token. Những lớp này không thay thế kiểm tra CSRF và kiểm tra đầu vào.
4. **Từ chối mà không ghi sai trạng thái:** Ngôn ngữ `fr` với token hợp lệ nhận `400` tại route; biểu mẫu thiếu token nhận `400` tại lớp CSRF trước khi lưu. Trong cả hai trường hợp, tùy chọn trước đó vẫn là `en`. Nếu thiếu `APP_SECRET_KEY`, ứng dụng dừng ở lúc khởi tạo thay vì âm thầm dùng khóa dự phòng cố định.

Tra cứu cơ chế cookie đã ký trong [Flask Sessions](https://flask.palletsprojects.com/en/stable/quickstart/#sessions) và phản hồi CSRF mặc định trong [Flask-WTF CSRF Protection](https://flask-wtf.readthedocs.io/en/1.2.x/csrf/).

## 6. Khi ứng dụng có nhiều worker hoặc nhiều máy chủ

### Không đặt kho phiên sản xuất trong một biến `dict`

Giả sử một WSGI server có bốn worker. Nếu mỗi worker giữ một `dict` phiên riêng, request tạo phiên có thể đến worker A, còn request đọc phiên lại đến worker B và không tìm thấy dữ liệu. Khởi động lại worker cũng làm mất các phiên đang giữ trong bộ nhớ đó.

Với session phía máy chủ, dùng một kho chung đáp ứng yêu cầu về độ bền và tính sẵn sàng. Ví dụ, Redis có thể lưu dữ liệu phiên ngắn hạn với TTL, nhưng vẫn phải quyết định cấu hình dự phòng, xử lý mất kết nối và hành vi khi dữ liệu biến mất. Không mặc định rằng cài Redis là đã có một hệ thống phiên hoàn chỉnh.

“Sticky session” có thể cố đưa một client về cùng worker hoặc máy chủ, nhưng không tự giải quyết khởi động lại, thay máy hay tính nhất quán. Nó không phải cách thay thế đầy đủ cho thiết kế kho phiên phù hợp.

Với session trong cookie đã ký, các worker cần dùng chung khóa ký và cấu hình tương thích. Nếu mỗi process tự sinh khóa lúc khởi động, một cookie có thể được worker này chấp nhận nhưng worker khác từ chối. Khi thay khóa, cần kế hoạch chuyển tiếp hoặc chấp nhận rõ tác động đăng xuất, thay vì vô tình làm gián đoạn người dùng.

### Xử lý request đồng thời và tác vụ nền

Hai request cùng một phiên có thể chạy đồng thời. Nếu cả hai đọc giá trị cũ rồi lưu toàn bộ phiên, thay đổi sau có thể làm mất thay đổi trước. Với cookie chứa dữ liệu, hai phản hồi còn có thể phát hành hai phiên bản cookie; không nên dựa vào thứ tự request để suy ra cookie nào cuối cùng còn trong trình duyệt.

Không để những bất biến nghiệp vụ như tồn kho, số dư hoặc số lần sử dụng quyền lợi chỉ nằm trong session. Chúng cần nguồn dữ liệu có kiểm soát giao dịch hoặc cập nhật nguyên tử phù hợp. Session nên giữ tham chiếu như `cart_id` thay vì toàn bộ dữ liệu giỏ hàng đang được nhiều tác vụ sửa.

Đối với tác vụ nền, gửi định danh công việc và dữ liệu tối thiểu cần thiết qua hàng đợi. Không truyền nguyên cookie phiên vào job hay log. Worker nền không có cùng vòng đời request để lưu cookie về trình duyệt; nó cũng cần quyền truy cập rõ ràng và kiểm tra trạng thái nghiệp vụ tại thời điểm thực hiện.

## 7. Những ranh giới cần giữ khi phát hành

### Xác thực, phân quyền và chống CSRF là ba việc khác nhau

- Cookie phiên giúp ứng dụng nhận diện ngữ cảnh đã được kiểm tra.
- Phân quyền quyết định ngữ cảnh đó có được phép thực hiện hành động cụ thể không.
- Chống CSRF giúp ứng dụng xác định yêu cầu thay đổi trạng thái có nguồn gốc hợp lệ theo cơ chế đã thiết kế, thay vì chỉ dựa vào việc trình duyệt tự mang theo cookie.

Dùng cơ chế CSRF của framework cho biểu mẫu và endpoint dùng xác thực qua cookie. `SameSite` là một lớp hỗ trợ, không phải lý do để bỏ việc kiểm tra cần thiết. Không đặt hành động thay đổi dữ liệu nghiệp vụ vào `GET`. Nếu dùng JSON API với cookie, kiểm tra riêng thiết kế CSRF, kiểu nội dung, quy tắc origin và cách client gửi credentials theo framework đang dùng.

### Cache cần hiểu rằng phản hồi là riêng tư

Một phản hồi có `Set-Cookie` không tự động được mọi tầng cache coi là không thể lưu. Trang cá nhân hoặc trang chứa token của phiên cần chính sách cache rõ ràng.

- `Cache-Control: no-store` phù hợp khi không muốn các cache lưu phản hồi.
- `Cache-Control: private` cho phép cache riêng của người dùng lưu nhưng không cho shared cache lưu; nó không tương đương với `no-store`.
- `Vary: Cookie` ảnh hưởng tới cách chọn biến thể trong cache, không phải cơ chế kiểm soát quyền truy cập và không tự thay thế chính sách cho dữ liệu nhạy cảm.

Kiểm tra cả CDN và reverse proxy. Không chỉ xem header tại ứng dụng rồi giả định mọi tầng triển khai đều đang tuân thủ cấu hình mong muốn.

### Quan sát mà không làm lộ phiên

Không ghi nguyên trường `Cookie`, `Set-Cookie`, mật khẩu hoặc khóa ký vào log. Thay vào đó, ghi sự kiện như tạo phiên, hết hạn, đăng xuất và lỗi kho phiên với mã tương quan phục vụ điều tra vận hành. Nếu cần liên kết sự kiện phiên, dùng cơ chế định danh log đã được thiết kế riêng, không biến log thành nơi tập hợp thông tin có thể dùng để đăng nhập.

Các chỉ số hữu ích gồm tỷ lệ không tìm thấy phiên, tỷ lệ phiên hết hạn, độ trễ kho phiên và tần suất người dùng bị yêu cầu xác thực lại. Chúng giúp phân biệt lỗi hạ tầng với một chính sách thời hạn đang hoạt động đúng.

## 8. Chẩn đoán bằng một luồng truy cập bình thường

Khi người dùng báo “lưu rồi mà trang sau vẫn như cũ”, kiểm tra theo thứ tự, không vội kết luận là lỗi session:

| Điểm kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| Phản hồi lưu | Có thực sự phát hành `Set-Cookie` hoặc cập nhật kho phiên không? |
| Trình duyệt lưu | Cookie có được chấp nhận, có lý do bị chặn trong công cụ trình duyệt không? |
| Request tiếp theo | Có gửi cookie đúng tên, đúng host/path và qua HTTPS không? |
| Chính sách trình duyệt | `SameSite`, ngữ cảnh site và chính sách riêng tư có phù hợp không? |
| Xác minh tại ứng dụng | Khóa ký có đồng nhất, phiên có hết hạn hoặc đã bị thu hồi không? |
| Kho phiên | Các worker có cùng kho; kết nối và TTL có đúng không? |
| Cache | Trang đang hiển thị có phải bản phản hồi mới cho đúng phiên không? |
| Cập nhật dữ liệu | Đối tượng lồng nhau trong session có được framework nhận biết là đã thay đổi không? |

Ở điểm cuối, nhiều cơ chế session tự phát hiện việc gán khóa cấp ngoài nhưng không tự phát hiện mọi thay đổi sâu trong một đối tượng lồng nhau. Cách dễ kiểm soát là gán lại dữ liệu đã cập nhật vào khóa session, hoặc dùng cơ chế đánh dấu thay đổi được framework tài liệu hóa. Không áp dụng một mẹo của framework này cho mọi thư viện khác.

Khi dùng công cụ mạng hoặc ảnh chụp để nhờ hỗ trợ, che giá trị cookie và token. Chỉ cần tên cookie, thuộc tính, mã trạng thái và thông tin phạm vi phù hợp để giải thích phần lớn lỗi cấu hình.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Lưu dữ liệu thanh toán trong session mặc định Flask vì đã có chữ ký | Ký không đồng nghĩa mã hóa; dữ liệu đi tới client có thể bị đọc | Giữ dữ liệu nhạy cảm trong kho nghiệp vụ có phân quyền; session chỉ giữ tham chiếu tối thiểu, kiểm tra quyền khi truy cập |
| Người dùng lúc đăng nhập, lúc bị yêu cầu đăng nhập khi tăng số worker | Mỗi worker có `dict` riêng, không thấy phiên của worker khác; restart còn làm mất dữ liệu | Chuyển session phía máy chủ sang kho chung có thời hạn và chính sách lỗi; không coi sticky session là phương án dự phòng đầy đủ |
| Cookie đã ký chỉ được một số worker chấp nhận | Mỗi worker tự sinh khóa hoặc nạp cấu hình không đồng nhất | Nạp cùng khóa ổn định từ nơi quản lý bí mật, đồng bộ cấu hình và lập kế hoạch thay khóa có kiểm soát |
| Cookie `Secure` không xuất hiện trong request khi thử bằng HTTP thông thường | Trình duyệt áp dụng chính sách kênh truyền; tắt `Secure` ở production chỉ che lỗi HTTPS | Dùng HTTPS cho kiểm tra trình duyệt và triển khai; kiểm tra proxy đáng tin cậy, không hạ mức bảo vệ của cookie sản xuất |
| Bỏ CSRF sau khi đặt `SameSite=Lax`, hoặc dùng `GET` để lưu dữ liệu | `SameSite` không thay thế xác minh yêu cầu; phương thức đọc bị trộn với thay đổi trạng thái | Giữ cơ chế CSRF framework, dùng `POST` cho thao tác lưu và kiểm tra cả nhánh thiếu token trong môi trường kiểm thử |
| Coi `Max-Age` hoặc việc xóa cookie là toàn bộ quy trình hết hạn/đăng xuất | Thời hạn lưu tại client khác hiệu lực phía máy chủ; một phiên hoặc bản sao còn hạn có thể chưa bị thu hồi | Kiểm tra hạn phiên khi nhận request; thu hồi bản ghi/phiên bản xác thực khi thiết kế yêu cầu, rồi hết hạn cookie đúng phạm vi |
| Sửa `session["preferences"]["language"]` nhưng trang sau vẫn dùng giá trị cũ | Thay đổi lồng nhau có thể không đánh dấu session đã sửa, nên phản hồi không lưu phiên mới | Với Flask, gán lại khóa cấp ngoài, ví dụ `session["preferences"] = {"language": "en"}`, hoặc dùng `session.modified = True` sau cập nhật hợp lệ |

## Bài thực hành

Các bài dùng dữ liệu giả, test client cục bộ hoặc quyết định thiết kế; không dùng cookie của tài khoản thật. Mỗi bài có thể giải độc lập theo dữ kiện được cho.

### Bài 1. Xác định phạm vi gửi cookie

Một phản hồi từ `https://app.example.test/settings` đặt cookie duy nhất sau:

```http
Set-Cookie: language=vi; Path=/settings; Secure; HttpOnly; SameSite=Lax; Max-Age=600
```

Giả sử trình duyệt đã chấp nhận cookie, chưa hết hạn và các lần truy cập sau là điều hướng `GET` cấp cao nhất do người dùng thực hiện, không bị chính sách riêng tư bổ sung chặn. Xét bốn URL: `https://app.example.test/settings/view`, `https://app.example.test/settings2`, `http://app.example.test/settings/view` và `https://other.example.test/settings/view`.

**Đầu ra:** Bảng bốn dòng cho biết request nào gửi cookie này, lý do và nội dung trường `Cookie` nếu có. Nêu vì sao request không mang lại thuộc tính `HttpOnly`.

### Bài 2. Kiểm thử dữ liệu tùy chọn bị thiếu hoặc không được hỗ trợ

Cho `app.py` ở mục Sản phẩm mẫu, CSRF vẫn bật và một test client mới đang có tùy chọn mặc định `vi`. Mỗi lần gửi biểu mẫu đều lấy token hợp lệ từ trang của chính client đó và gửi `Referer` HTTPS cùng origin. Ba đầu vào độc lập là **không có trường `language`**, `language=""` và `language="pt"`.

**Đầu ra:** Một hàm pytest kiểm tra cả ba đầu vào trả `400`, sau từng lần trang vẫn hiển thị `vi`. Không sửa route để tự chấp nhận giá trị mới và không tắt CSRF để làm test dễ qua.

### Bài 3. Phân loại hạn phiên tại máy chủ

Giờ máy chủ hiện tại là phút `540` tính từ một mốc chung. Chính sách: hết hạn nếu `now - created_at >= 480` hoặc `now - last_seen >= 30`. Mọi bản ghi sau đều chưa bị thu hồi; việc dọn TTL có thể chưa chạy.

| Phiên | `created_at` | `last_seen` |
| --- | ---: | ---: |
| A | 0 | 535 |
| B | 200 | 500 |
| C | 200 | 515 |
| D | 200 | 510 |

**Đầu ra:** Bảng tuổi phiên, thời gian không hoạt động, hợp lệ/hết hạn và lý do cho từng dòng. Nêu phiên nào được cập nhật `last_seen=540` nếu request được xác thực, đủ quyền và tính là hoạt động theo chính sách.

### Bài 4. Thiết kế phiên cho ba worker

Một ứng dụng có ba worker WSGI, cho phép mỗi tài khoản có nhiều phiên. Yêu cầu: hết hạn tuyệt đối 8 giờ, idle timeout 30 phút, đăng xuất một thiết bị hoặc tất cả thiết bị; hiệu lực thu hồi phải được kiểm tra từ request xác thực mới sau khi thao tác thu hồi hoàn tất. Kho phiên dùng chung có thể mất kết nối; endpoint riêng tư phải trả lỗi dịch vụ thay vì bỏ qua bước xác thực.

**Đầu ra:** Chọn mô hình session, liệt kê các trường tối thiểu trong bản ghi phiên và trạng thái tài khoản phục vụ thu hồi; mô tả thứ tự kiểm tra request, đăng xuất một/tất cả thiết bị, xử lý kho lỗi và một quy tắc chống ghi đè đồng thời. Không cần viết hệ thống đăng nhập hay dùng thông tin xác thực thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| URL | Gửi cookie? | Lý do / trường request |
| --- | --- | --- |
| `https://app.example.test/settings/view` | Có | Host phù hợp, HTTPS và đường dẫn con hợp lệ; `Cookie: language=vi` |
| `https://app.example.test/settings2` | Không | Không phải path khớp `/settings` hoặc đường dẫn con có ranh giới `/` |
| `http://app.example.test/settings/view` | Không | Không đáp ứng `Secure` trên host minh họa này |
| `https://other.example.test/settings/view` | Không | Không có `Domain`, nên cookie chỉ dành cho host đã đặt |

`HttpOnly` là chỉ dẫn cho trình duyệt, không phải dữ liệu mà client gửi lại trong trường `Cookie`; các thuộc tính khác cũng không được sao chép vào đó.

**Bài 2.** Có thể thêm hàm sau vào `test_preferences.py` đã nhập `re` và `app`. Tạo client mới ở mỗi vòng giúp ba ca độc lập, không phụ thuộc trạng thái do ca trước để lại.

```python
def test_invalid_language_keeps_default():
    base_url = "https://localhost"
    for language in (None, "", "pt"):
        client = app.test_client()
        page = client.get("/", base_url=base_url)
        match = re.search(
            r'name="csrf_token" value="([^"]+)"',
            page.get_data(as_text=True),
        )
        assert match is not None
        data = {"csrf_token": match.group(1)}
        if language is not None:
            data["language"] = language

        result = client.post(
            "/preferences",
            base_url=base_url,
            data=data,
            headers={"Referer": f"{base_url}/"},
        )
        assert result.status_code == 400
        after = client.get("/", base_url=base_url)
        assert "Ngôn ngữ hiện tại: vi" in after.get_data(as_text=True)
```

Thiếu trường khiến `request.form.get` trả `None`; cả `None`, chuỗi rỗng và `pt` đều nằm ngoài tập `{"vi", "en"}`. Route từ chối trước phép gán session, còn token hợp lệ giúp test thực sự đi đến nhánh kiểm tra ngôn ngữ.

**Bài 3.**

| Phiên | Tuổi phiên, phút | Không hoạt động, phút | Quyết định |
| --- | ---: | ---: | --- |
| A | 540 | 5 | Hết hạn tuyệt đối, dù vừa hoạt động gần đây |
| B | 340 | 40 | Hết hạn do không hoạt động |
| C | 340 | 25 | Hợp lệ theo cả hai giới hạn |
| D | 340 | 30 | Hết hạn ngay tại biên idle vì điều kiện là `>=` |

Chỉ C được cập nhật `last_seen=540` sau khi các bước xác thực và phân quyền đều đạt. Không cập nhật thời điểm trước khi kiểm tra, vì như vậy một phiên đã hết hạn có thể bị gia hạn sai. Bản ghi còn trong kho không thay đổi kết quả tính hạn.

**Bài 4.** Chọn cookie định danh mờ ngẫu nhiên và kho session dùng chung. Bản ghi phiên cần `user_id`, `created_at`, `last_seen`, `auth_version` cùng dấu hiệu thu hồi nếu dùng xóa mềm; định danh phiên là khóa tra cứu. Tài khoản giữ `auth_version` hiện hành và trạng thái còn được phép đăng nhập. Cả ba worker dùng cùng kho và chính sách.

Request tra phiên, kiểm tra tồn tại/thu hồi, trạng thái tài khoản và phiên bản xác thực, rồi kiểm tra hai hạn bằng thời gian máy chủ. Sau đó mới kiểm tra quyền endpoint/tài nguyên, cập nhật hoạt động hợp lệ và xử lý nghiệp vụ. TTL hỗ trợ dọn kho, không thay logic từ chối.

Đăng xuất một thiết bị vô hiệu hóa bản ghi tương ứng rồi hết hạn cookie đúng phạm vi. Đăng xuất tất cả tăng `auth_version` của tài khoản bằng cập nhật nguyên tử; các phiên mang phiên bản cũ bị từ chối ở lần kiểm tra tiếp theo. Không dùng bản sao trạng thái thu hồi cũ ở worker nếu yêu cầu hiệu lực ngay sau khi thao tác hoàn tất. Khi kho cần thiết không đọc được, trả `503` cho endpoint riêng tư và không biến lỗi hạ tầng thành phiên hợp lệ. Cập nhật `last_seen` bằng thao tác nguyên tử có điều kiện và chỉ tăng mốc thời gian; không ghi lại toàn bộ bản ghi từ bản đọc cũ hoặc tạo lại định danh đã thu hồi. Thiết kế này tránh mất dữ liệu do hai request đồng thời và tránh làm sống lại phiên đã đăng xuất.

</details>

## Câu hỏi tự kiểm tra

1. Một ứng dụng có ba worker. Mỗi worker có kho session trong bộ nhớ riêng. Người dùng đăng nhập thành công nhưng đôi lúc trang tiếp theo lại yêu cầu đăng nhập. Nêu nguyên nhân có thể giải thích trực tiếp hiện tượng và một thay đổi kiến trúc phù hợp.
2. Nhóm phát triển muốn đưa toàn bộ thông tin thanh toán vào session mặc định của Flask vì “cookie đã ký rồi”. Giải thích điểm sai trong lập luận và nên lưu gì trong session thay thế.
3. Một phiên phía máy chủ bị thu hồi nhưng trình duyệt vẫn giữ cookie chưa hết hạn. Khi request kế tiếp đến, ứng dụng nên xử lý theo nguồn thông tin nào?
4. Với ví dụ tùy chọn ngôn ngữ, mở hai client độc lập, lưu `en` ở client thứ nhất rồi đọc trang ở cả hai. Kết quả mong đợi là gì? Điều gì thay đổi nếu hai tab cùng dùng một hồ sơ trình duyệt và cùng phạm vi cookie?
5. Một sản phẩm yêu cầu hết hạn tuyệt đối sau 8 giờ và cho phép đăng xuất tất cả thiết bị ngay lập tức. Chỉ đặt `Max-Age=28800` có đáp ứng đầy đủ không? Nêu những trạng thái phía máy chủ cần cân nhắc.
6. Vì sao request có cookie và việc tái sử dụng kết nối TLS không biến HTTP thành giao thức có trạng thái? Máy chủ dựa vào đâu để lấy ngữ cảnh ứng dụng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Request có thể chuyển sang worker không có dữ liệu phiên. Dùng một kho phiên chung phù hợp, quản lý thời hạn và xử lý lỗi kho; không chỉ tăng số worker hoặc trông chờ vào biến toàn cục.
2. Chữ ký không mặc nhiên mã hóa nội dung. Giữ dữ liệu nhạy cảm trong hệ thống có kiểm soát truy cập; session chỉ giữ một tham chiếu tối thiểu khi cần và vẫn kiểm tra quyền khi đọc bản ghi.
3. Trạng thái thu hồi tại máy chủ có tính quyết định. Từ chối dùng phiên đó để xác thực; có thể đồng thời xóa cookie cũ để client bắt đầu lại luồng phù hợp. Cookie còn tồn tại không làm bản ghi phiên hợp lệ trở lại.
4. Hai client độc lập lần lượt thấy `en` và `vi`. Hai tab cùng hồ sơ thường chia sẻ cookie phù hợp nên không phải hai phiên độc lập; tab còn lại có thể thấy ngôn ngữ mới khi tải lại. HTML đang mở không tự đổi chỉ vì cookie đổi.
5. Không. Thời hạn cookie không phải sổ quản lý phiên hay cơ chế thu hồi. Cần kiểm tra mốc tạo/hạn tuyệt đối và trạng thái thu hồi hoặc phiên bản xác thực phù hợp, cùng thiết kế nhận diện các phiên của tài khoản.
6. Ngữ nghĩa request vẫn có thể được hiểu độc lập; kết nối chỉ là kênh truyền, không phải bản ghi đăng nhập. Cookie được gửi lại trong từng request phù hợp để ứng dụng kiểm tra dữ liệu đã ký hoặc tra kho phiên; chính ứng dụng cung cấp trạng thái, không phải giao thức tự nhớ chuỗi thao tác.

</details>

## Checklist trước khi xuất bản

- [ ] Cookie phiên có tên và phạm vi đã thống nhất; nếu dùng `__Host-` thì có `Secure`, `Path=/` và không `Domain`.
- [ ] Luồng bình thường trên trình duyệt HTTPS gửi/nhận cookie đúng host; không dùng riêng kết quả test client để kết luận chính sách trình duyệt đã đạt.
- [ ] Cookie đăng nhập bật `HttpOnly` và chính sách `SameSite` đã được chọn theo luồng thực tế, không coi chúng là cơ chế phân quyền.
- [ ] Từng thao tác thay đổi trạng thái dùng phương thức phù hợp và cơ chế CSRF của framework; nhánh thiếu token bị từ chối trước khi lưu dữ liệu.
- [ ] Test client độc lập không chia sẻ tùy chọn; đầu vào thiếu/rỗng/ngoài tập cho phép không ghi đè giá trị hợp lệ.
- [ ] Mô hình lưu phiên được ghi rõ; không có dữ liệu nhạy cảm trong cookie chỉ được ký, không có kho `dict` riêng cho phiên sản xuất nhiều worker.
- [ ] Các worker có cấu hình và khóa phù hợp; khóa không nằm trong mã nguồn/log, thay khóa có chính sách chuyển tiếp hoặc tác động được chấp nhận rõ ràng.
- [ ] Hạn tuyệt đối, idle timeout và thu hồi được kiểm tra tại máy chủ nếu sản phẩm yêu cầu; có ca kiểm tra đúng mốc biên, không trông chờ TTL dọn rác.
- [ ] Đăng xuất vô hiệu hóa trạng thái tương ứng và hết hạn cookie đúng phạm vi; cập nhật đồng thời không tái tạo phiên đã thu hồi hoặc làm mất dữ liệu nghiệp vụ.
- [ ] Trang riêng tư/token có chính sách cache được kiểm tra qua proxy/CDN; log không chứa nguyên `Cookie`, `Set-Cookie`, token hay khóa ký, và lỗi kho không cho qua xác thực.

## Kết luận

HTTP không tự nhớ người dùng, nhưng ứng dụng Python có thể xây dựng trải nghiệm liên tục bằng cách mang ngữ cảnh trong từng request và kiểm tra nó. Cookie là phương tiện trình duyệt lưu và gửi dữ liệu; session là chính sách trạng thái do ứng dụng thiết kế. Khi quyết định dùng cơ chế nào, hãy trả lời được bốn câu hỏi: **dữ liệu ở đâu, ai có thể đọc nó, lúc nào nó hết hiệu lực và làm sao thu hồi nó trên mọi worker**.

## Tài liệu tham khảo

1. [RFC 9110, mục 3.3: Connections, Clients, and Servers](https://www.rfc-editor.org/rfc/rfc9110.html#section-3.3)
   Tra định nghĩa tính không trạng thái và vì sao không đồng nhất kết nối với ngữ cảnh người dùng.
2. [MDN: Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
   Tra thuộc tính cookie, phạm vi host/path, thời hạn và các ràng buộc tiền tố `__Host-`.
3. [Flask Quickstart: Sessions](https://flask.palletsprojects.com/en/stable/quickstart/#sessions)
   Tra mô hình session mặc định trong cookie đã ký, khóa bí mật và giới hạn dung lượng.
4. [Flask: Configuration Handling](https://flask.palletsprojects.com/en/stable/config/#builtin-configuration-values)
   Tra các cấu hình `SESSION_COOKIE_*`, `PERMANENT_SESSION_LIFETIME` và `SESSION_REFRESH_EACH_REQUEST`.
5. [Flask-WTF: CSRF Protection](https://flask-wtf.readthedocs.io/en/1.2.x/csrf/)
   Tra cách bật `CSRFProtect`, đưa token vào biểu mẫu và xử lý lỗi kiểm tra yêu cầu.
