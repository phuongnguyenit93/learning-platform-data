# Triển khai giao diện dữ liệu với secret, giới hạn tài nguyên và kiểm thử cách ly nhiều phiên qua client hoặc trình duyệt

> **Trọng tâm bài học:** triển khai giao diện dữ liệu Python với secret được cấp phát khi chạy, ngân sách tài nguyên nhiều lớp và kết quả riêng cho từng miền cấp quyền. **Nguyên tắc cốt lõi:** máy chủ phải xác minh phiên và quyền hiện hành trước mọi đường đọc; các client độc lập cùng fixture vô hại dùng để kiểm chứng thiết kế đúng, không dùng để tái tạo khai thác hoặc làm cạn tài nguyên.

## Mục tiêu học tập

- Phân biệt danh tính, tenant, phiên đăng nhập và trạng thái giao diện để đặt đúng ranh giới dữ liệu.
- Thiết kế vòng đời cấp phát, xoay và thu hồi secret mà không đưa giá trị bí mật vào artifact hoặc log.
- Tính ngân sách RAM minh họa và phân biệt quota container, deadline truy vấn với hạn mức mỗi tenant.
- Kiểm chứng kết quả HTML/API của các phiên độc lập bằng fixture có tập hàng kỳ vọng cụ thể.
- Lập tiêu chí nghiệm thu cho adapter dữ liệu, cache, tác vụ nền và kiểm thử trình duyệt ở staging.

Một giao diện dữ liệu chạy đúng trên máy cá nhân chưa chắc sẵn sàng phục vụ nhiều người. Khi đưa lên máy chủ, các phiên có thể dùng chung tiến trình Python, connection pool, bộ nhớ đệm và thư mục tạm. Đồng thời, ứng dụng cần thông tin kết nối cơ sở dữ liệu và có thể thực hiện những phép tính tốn nhiều RAM hơn dự kiến.

Trong phạm vi xây dựng và phát hành ứng dụng Python, bài này nối giao diện dữ liệu với ba yêu cầu vận hành: **secret không đi ra khỏi ranh giới cần thiết, công việc có ngân sách tài nguyên, và mỗi phiên chỉ nhận đúng dữ liệu được cấp quyền**. Ví dụ dùng Flask làm một giao diện bảng nhỏ qua WSGI để dễ kiểm thử bằng HTTP client. Các nguyên tắc cũng áp dụng khi lớp giao diện là Dash, Streamlit hoặc một frontend gọi API Python; phải đối chiếu cơ chế phiên và cache cụ thể của framework đã chọn.

## 1. Xác định điều cần bảo vệ trước khi triển khai

Giả sử một giao diện hiển thị chỉ số nội bộ cho nhiều nhóm làm việc. Một người có thể mở nhiều tab; nhiều người có thể cùng gửi yêu cầu vào một worker. Ta cần phân biệt:

- **Danh tính**: người đã được xác thực, thường được biểu diễn bằng mã `subject` từ hệ thống đăng nhập.
- **Tenant**: tổ chức hoặc không gian dữ liệu mà danh tính thuộc về.
- **Phiên đăng nhập**: trạng thái liên kết trình duyệt với lần đăng nhập đã xác minh.
- **Trạng thái giao diện**: bộ lọc, trang hiện tại, lựa chọn biểu đồ. Đây không phải nguồn cấp quyền.
- **Tài nguyên dùng chung**: mã chương trình, cấu hình bất biến, pool kết nối và có thể cả cache. “Dùng chung” không đồng nghĩa với “được phép chứa kết quả riêng của người dùng mà không phân vùng”.

Với mỗi yêu cầu đọc dữ liệu, mong muốn là:

```text
kết quả = truy vấn(phạm_vi_được_máy_chủ_xác_định, bộ_lọc_hợp_lệ, giới_hạn)

phạm_vi = (tenant, subject, phiên_bản_quyền)
```

Trong ví dụ, mỗi người chỉ xem hàng do chính họ sở hữu trong tenant của mình. Một sản phẩm cho phép chia sẻ theo nhóm sẽ cần chính sách khác, nhưng vẫn phải xác định chính sách ở máy chủ.

Ba bất biến cần giữ khi phát hành:

1. Không có danh tính hợp lệ thì không đọc được dữ liệu riêng.
2. Mọi đường đọc dữ liệu, kể cả xuất file và tác vụ nền nếu được bổ sung, đều áp dụng cùng phạm vi cấp quyền.
3. Một yêu cầu được chấp nhận không được phép tiêu thụ tài nguyên không giới hạn hoặc để lại dữ liệu riêng vô thời hạn.

Việc ẩn nút trên giao diện không thay thế kiểm tra quyền. Tương tự, cookie của hai người khác nhau không tự làm cho biến toàn cục hoặc cache phía máy chủ trở thành riêng biệt.

## 2. Thiết kế đường đi của yêu cầu

```mermaid
flowchart TD
    A["Client A: cookie riêng"] --> P["TLS và proxy: giới hạn đầu vào"]
    B["Client B: cookie riêng"] --> P
    P --> S["Ứng dụng WSGI: xác minh phiên"]
    K["Secret manager: khóa ký khi khởi động"] --> S
    S --> R["Kho quyền: nạp tài khoản hiện hành"]
    R --> V{"Phiên và quyền còn hợp lệ?"}
    V -->|Không| E["Từ chối đọc dữ liệu riêng"]
    V -->|Có| F["Kiểm tra bộ lọc và giới hạn hàng"]
    F --> D["Repository: lọc tenant và chủ sở hữu"]
    D --> Q["Cơ sở dữ liệu: truy vấn có deadline"]
    Q --> O["HTML hoặc JSON đúng phạm vi; no-store"]
```

Hệ thống đăng nhập và secret manager là các thành phần hỗ trợ, không phải dữ liệu trả về cho trình duyệt. Nếu có hàng đợi, thông điệp công việc phải gắn chủ sở hữu do máy chủ xác định. Worker và đường tải kết quả tiếp tục kiểm tra quyền, chứ không chỉ dựa vào việc người dùng biết mã công việc.

### Nơi đặt trạng thái

| Loại trạng thái | Nơi phù hợp | Điều cần tránh |
|---|---|---|
| Bộ lọc không nhạy cảm | Tham số yêu cầu hoặc trạng thái riêng của giao diện | Dùng bộ lọc làm tenant hoặc vai trò đáng tin cậy |
| Danh tính đã xác minh | Phiên được bảo vệ; có thể tham chiếu session store | Nhận danh tính từ trường tùy ý do client gửi |
| Quyền hiện hành | Kho quyền phía máy chủ | Giữ quyền cũ mãi trong cookie hoặc cache |
| Kết quả truy vấn riêng | Bộ nhớ trong phạm vi yêu cầu hoặc kho được phân vùng | Biến toàn cục kiểu `current_dataframe` |
| File xuất | Kho riêng tư, có chủ sở hữu và thời hạn | Một tên file chung cho mọi phiên |
| Pool kết nối | Dùng chung theo quy tắc của driver | Giữ transaction hoặc trạng thái tenant của yêu cầu trước |

Nếu dùng trạng thái gắn với kết nối cơ sở dữ liệu, phải thiết lập và dọn lại đúng vòng đời transaction trước khi trả kết nối vào pool. Điều kiện lọc trong SQL hoặc chính sách hàng ở cơ sở dữ liệu cần được áp dụng nhất quán, không phụ thuộc vào việc yêu cầu trước chạy trên worker nào.

## 3. Quản lý secret theo vòng đời

Secret gồm khóa ký phiên, mật khẩu cơ sở dữ liệu, token gọi dịch vụ và khóa mã hóa. Tên tenant hoặc địa chỉ máy chủ không nhất thiết là secret, nhưng một chuỗi kết nối đầy đủ thường chứa credential và phải được xử lý như secret.

### 3.1. Cấp phát khi chạy, không đóng vào bản phát hành

Một quy trình phù hợp:

1. Lưu secret trong dịch vụ quản lý secret hoặc cơ chế secret của nền tảng triển khai.
2. Cấp cho đúng danh tính chạy ứng dụng, theo môi trường và theo quyền tối thiểu.
3. Đưa vào tiến trình khi khởi động, qua file chỉ đọc hoặc cơ chế cấp phát được nền tảng hỗ trợ.
4. Kiểm tra cấu hình bắt buộc; thiếu thì dừng khởi động với thông báo không chứa giá trị bí mật.
5. Thu hồi và xoay vòng theo kế hoạch; kiểm tra tất cả replica đã nhận cấu hình mới.

Không ghi secret vào mã nguồn, notebook, ảnh container, tham số URL hoặc dữ liệu mẫu. `.gitignore` chỉ giúp tránh đưa thêm file vào Git; nó không thu hồi giá trị từng bị commit. Biến môi trường là một cách truyền cấu hình, không phải một kho bí mật tự thân: tránh in toàn bộ môi trường, cấu hình hoặc traceback vào log.

Đối với khóa ký phiên, dùng nguồn ngẫu nhiên mật mã và độ dài đủ theo yêu cầu thư viện. Kiểm tra độ dài chỉ phát hiện cấu hình thiếu rõ ràng, không chứng minh khóa có entropy tốt. Khóa dùng trong fixture phải độc lập với mọi môi trường thật.

### 3.2. Cookie ký không phải kho chứa secret

Phiên cookie mặc định của Flask được ký để phát hiện thay đổi, không được mã hóa để che nội dung. Chỉ nên đặt tham chiếu danh tính và dữ liệu phiên tối thiểu trong đó; không đặt mật khẩu, token dịch vụ hay bảng dữ liệu. Các cấu hình cookie như `Secure`, `HttpOnly` và `SameSite` bổ sung bảo vệ cho đường truyền và cách trình duyệt sử dụng cookie. [Tài liệu cấu hình Flask](https://flask.palletsprojects.com/en/stable/config/)

Cần phân biệt hai trường hợp xoay khóa:

- **Xoay định kỳ**: có thể cần một giai đoạn chuyển tiếp có kiểm soát để tránh đăng xuất đồng loạt, nếu phiên bản thư viện và các extension đều hỗ trợ.
- **Nghi ngờ lộ khóa**: ưu tiên thu hồi khóa cũ và vô hiệu phiên liên quan; giữ khóa cũ để tiếp tục chấp nhận phiên có thể đi ngược mục tiêu khắc phục.

Khi đăng nhập thành công, xóa trạng thái phiên cũ rồi tạo trạng thái mới. Khi đăng xuất, phải xét cơ chế thu hồi ở máy chủ nếu yêu cầu sản phẩm là vô hiệu hóa ngay phiên đã phát hành. Xóa cookie ở một trình duyệt không tương đương với thu hồi mọi bản sao của một phiên.

### 3.3. Giảm phạm vi ảnh hưởng

Tài khoản cơ sở dữ liệu cho dashboard chỉ đọc không cần quyền quản trị hoặc sửa lược đồ. Tách credential của web, worker và tác vụ migration. Giới hạn mạng để tiến trình chỉ gọi những dịch vụ cần thiết. Các biện pháp này không thay thế phân quyền từng người dùng, nhưng giảm hậu quả khi một thành phần gặp sự cố.

## 4. Ngân sách tài nguyên phải có nhiều lớp

Không nên chỉ đặt “timeout 30 giây” rồi coi như đã kiểm soát xong. Cần định nghĩa tài nguyên nào bị giới hạn, ở lớp nào, và điều gì thực sự chấm dứt công việc.

Bảng sau là **ngân sách khởi đầu cho một hệ thống giả định**, phải đo lại với dữ liệu và hạ tầng thực tế, không phải giá trị mặc định an toàn cho mọi ứng dụng:

| Tài nguyên | Ngân sách minh họa | Lớp thực thi |
|---|---:|---|
| Kết quả tương tác | Tối đa 50 hàng/yêu cầu | API và truy vấn dữ liệu |
| Request body nếu bổ sung nhập dữ liệu | 1 MiB | Proxy và handler đọc body |
| Truy vấn tương tác | Deadline 3 giây | Driver / cơ sở dữ liệu có hỗ trợ hủy |
| Chờ request ở biên | 5 giây | Proxy, cùng quy tắc hủy phía sau |
| Công việc nặng mỗi tenant | 1 đang chạy, 2 đang chờ | Bộ lập lịch dùng chung giữa replica |
| Một container web | 1 CPU, 512 MiB RAM | Runtime container |
| File tạm | 32 MiB/container, có thời hạn dọn | Filesystem và bộ dọn |

Những điểm quan trọng:

- `LIMIT 50` chặn số hàng trả về, không đảm bảo cơ sở dữ liệu chỉ quét 50 hàng hoặc dùng ít RAM. Cần index, kế hoạch truy vấn và deadline thích hợp.
- Client ngừng chờ không chứng minh truy vấn hay worker đã dừng. Thiết kế truyền hủy hoặc cách thu hồi công việc và kiểm tra công việc thực sự kết thúc.
- Timeout của worker web không phải lúc nào cũng là deadline cho từng request. Đặc biệt, cách Gunicorn diễn giải worker “im lặng” phụ thuộc loại worker. [Tài liệu thiết lập Gunicorn](https://gunicorn.org/reference/settings/)
- Semaphore trong một tiến trình chỉ giới hạn tiến trình đó. Hai replica mỗi bên cho một công việc vẫn có thể chạy hai công việc cho cùng tenant. Hạn mức toàn hệ thống cần bộ đếm hoặc hàng đợi dùng chung có thao tác nguyên tử, thời hạn thuê và dọn công việc thất bại.
- Chuyển công việc sang hàng đợi không tự tạo giới hạn RAM. Worker nặng nên có giới hạn riêng; hạn mức hàng đợi ngăn dồn backlog vô hạn.
- RAM của một DataFrame sau giải nén hoặc chuyển kiểu có thể lớn hơn nhiều kích thước file. Chỉ chặn dung lượng upload là chưa đủ; cần chặn số dòng, số cột, kiểu dữ liệu và tài nguyên của tiến trình xử lý.

Nếu không còn suất xử lý, trả lỗi có kiểm soát hoặc đặt vào hàng đợi hữu hạn. Đừng tiếp tục nhận mọi công việc rồi hy vọng hệ điều hành sẽ chọn đúng tiến trình để dừng.

### Ước lượng dung lượng trước khi chọn số worker

Ví dụ một worker có mức nền 90 MiB, mỗi công việc tương tác tăng thêm khoảng 60 MiB ở dữ liệu đo được. Hai worker đồng thời có thể cần khoảng `2 × (90 + 60) = 300 MiB`, chưa tính master, thư viện, buffer và phần dự phòng. Với giới hạn container 512 MiB, cần đo đỉnh tải và để khoảng trống cho các thành phần còn lại. Không suy ra rằng tăng gấp đôi số worker luôn tăng gấp đôi thông lượng.

## 5. Sản phẩm mẫu: lõi giao diện dữ liệu có ranh giới rõ ràng

Ví dụ dưới đây là **lõi đọc dữ liệu để kiểm thử**, không phải hệ thống đăng nhập hoàn chỉnh. Nó có hai adapter cần cung cấp khi triển khai thật:

- Repository truy cập dữ liệu và kho quyền hiện hành.
- Callback đăng nhập đã được một thư viện xác thực đáng tin cậy xác minh.

Trong bài thực hành, repository chỉ chứa fixture nhỏ, vô hại. Không có credential thật, upload, thực thi mã do người dùng cung cấp hoặc endpoint cấp phiên thử nghiệm.

**Kịch bản đầu-cuối:** nhóm phát triển cần nghiệm thu bảng chỉ số chỉ đọc trước khi ghép adapter production. Đầu vào là ba tài khoản tổng hợp A/B/C và năm hàng ở mục 6: A/B cùng `tenant-one`, C thuộc `tenant-two`; mỗi hàng có chủ sở hữu và nhóm `alpha` hoặc `beta`. Sản phẩm gồm hai file đầy đủ `data_ui.py` và `test_isolation.py`: tạo ứng dụng bằng khóa ngẫu nhiên riêng cho test, chuẩn bị ba phiên độc lập trong harness, đọc bộ lọc hợp lệ, rồi đối chiếu HTML/JSON và điều kiện thu hồi. Không cần dịch vụ bên ngoài hay credential thật để chạy bộ test này.

Chạy với Python 3.10 trở lên vì mã dùng cú pháp kiểu `Account | None`. Đây là sản phẩm hoàn chỉnh ở **phạm vi lõi và test harness**; luồng đăng nhập và hạ tầng production được liệt kê riêng ở mục 9, không giả vờ đã được triển khai trong mẫu.

### 5.1. Hợp đồng giữa xác thực và ứng dụng

Sau khi thư viện đăng nhập đã xác minh đầy đủ phản hồi theo giao thức sử dụng, callback mới được thiết lập phiên:

```python
# Đặt trong callback tin cậy của ứng dụng, không công khai thành route thử nghiệm.
from flask import session


def establish_verified_session(account):
    session.clear()
    session.permanent = True
    session["sub"] = account.subject
    session["auth_version"] = account.auth_version
```

`account` phải được nạp từ hệ thống danh tính/quyền sau xác thực, không dựng trực tiếp từ tham số form. Với OIDC, việc kiểm tra chữ ký, issuer, audience, thời hạn và các giá trị liên kết luồng như state/nonce phải do tích hợp phù hợp thực hiện. Không tự viết một bộ xác thực token rút gọn chỉ để hoàn thành dashboard.

Mỗi request nạp lại quyền hiện hành. Nếu tài khoản bị khóa hoặc phiên bản quyền thay đổi, phiên cũ không tiếp tục đọc dữ liệu. Cơ chế phiên bản này minh họa việc thu hồi đồng loạt theo tài khoản; nếu cần thu hồi từng thiết bị, bổ sung session store có mã phiên và trạng thái thu hồi riêng.

### 5.2. Lõi trong `data_ui.py`

```python
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol

from flask import (
    Flask, abort, g, jsonify, render_template_string, request, session,
)


@dataclass(frozen=True)
class Account:
    subject: str
    tenant: str
    auth_version: int
    active: bool = True


@dataclass(frozen=True)
class Scope:
    tenant: str
    subject: str


@dataclass(frozen=True)
class Row:
    marker: str
    tenant: str
    owner: str
    group: str
    value: int


class Repository(Protocol):
    def account_for(self, subject: str) -> Account | None:
        raise NotImplementedError

    def list_rows(self, scope: Scope, group: str, limit: int) -> list[Row]:
        raise NotImplementedError


PAGE = """
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Bảng chỉ số</title>
<h1>Bảng chỉ số</h1>
<form method="get" action="/dashboard">
  <label>Nhóm
    <select name="group">
      {% for name in groups %}
      <option value="{{ name }}" {% if name == selected %}selected{% endif %}>
        {{ name }}
      </option>
      {% endfor %}
    </select>
  </label>
  <button type="submit">Xem</button>
</form>
<table>
  <thead><tr><th>Mã mẫu</th><th>Giá trị</th></tr></thead>
  <tbody>
    {% for row in rows %}
    <tr><td>{{ row.marker }}</td><td>{{ row.value }}</td></tr>
    {% else %}
    <tr><td colspan="2">Không có dữ liệu</td></tr>
    {% endfor %}
  </tbody>
</table>
</html>
"""


def create_app(repository: Repository, signing_key: str, *, testing=False):
    if not signing_key or len(signing_key) < 32:
        raise RuntimeError("Chưa có khóa ký phiên hợp lệ")

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=signing_key,
        TESTING=testing,
        DEBUG=False,
        SESSION_COOKIE_NAME="data_ui_session",
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=20),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=1024 * 1024,
    )

    protected = {"/dashboard", "/api/rows"}
    groups = ("alpha", "beta")

    @app.before_request
    def load_scope():
        if request.path not in protected:
            return None
        subject = session.get("sub")
        if not isinstance(subject, str):
            abort(401)
        account = repository.account_for(subject)
        if (
            account is None
            or not account.active
            or session.get("auth_version") != account.auth_version
        ):
            session.clear()
            abort(401)
        g.scope = Scope(tenant=account.tenant, subject=account.subject)

    def read_rows():
        # API không nhận tenant hoặc owner từ client.
        if set(request.args) - {"group", "limit"}:
            abort(400)
        if any(len(request.args.getlist(k)) != 1 for k in request.args):
            abort(400)
        group = request.args.get("group", "alpha")
        if group not in groups:
            abort(400)
        raw_limit = request.args.get("limit", "50")
        if not raw_limit.isascii() or not raw_limit.isdecimal():
            abort(400)
        if len(raw_limit) > 2:
            abort(400)
        limit = int(raw_limit)
        if not 1 <= limit <= 50:
            abort(400)
        rows = repository.list_rows(g.scope, group, limit)
        return group, rows

    @app.get("/dashboard")
    def dashboard():
        group, rows = read_rows()
        return render_template_string(
            PAGE, groups=groups, selected=group, rows=rows,
        )

    @app.get("/api/rows")
    def api_rows():
        _, rows = read_rows()
        return jsonify(rows=[
            {"marker": row.marker, "value": row.value} for row in rows
        ])

    @app.get("/healthz")
    def healthz():
        # Chỉ là liveness, không kết luận kho quyền hay DB sẵn sàng.
        return {"status": "ok"}

    @app.after_request
    def response_headers(response):
        if request.path in protected:
            response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    return app
```

Những giới hạn cố ý của ví dụ:

- `g.scope` chỉ sống trong request, không phải biến “người hiện tại” dùng chung. Repository phải thực thi đầy đủ hợp đồng lọc; kiểu `Protocol` không tự chứng minh adapter an toàn.
- Các endpoint này chỉ đọc. Khi thêm thao tác thay đổi trạng thái qua cookie, phải bổ sung bảo vệ CSRF thích hợp; `SameSite` không thay thế toàn bộ cơ chế đó. [Hướng dẫn bảo mật Flask](https://flask.palletsprojects.com/en/stable/web-security/)
- HTML dùng cơ chế escape mặc định của template, không đánh dấu dữ liệu hàng là HTML đáng tin cậy.
- `MAX_CONTENT_LENGTH` liên quan body được đọc, không giới hạn thời gian truy vấn, kích thước response hay độ dài URL. Ví dụ chưa cung cấp upload nên không có kiểm thử upload để suy diễn rằng đường upload đã an toàn.
- Khóa ký được tiêm từ bên ngoài. Không có khóa mặc định dùng chung, không đọc hay in secret trong handler.
- Bộ nhớ đệm chủ động bị bỏ khỏi ví dụ. Một truy vấn nhỏ đúng quyền dễ kiểm chứng hơn một cache chưa có hợp đồng phân vùng.
- Danh sách đường bảo vệ là cách giữ ví dụ ngắn. Khi mở rộng ứng dụng, nên gom route dữ liệu vào blueprint với kiểm tra quyền chung để route mới không vô tình thiếu bảo vệ.

### 5.3. Adapter dữ liệu thật phải lọc trước khi tải

Ví dụ hợp đồng SQL tương đương cho driver dùng placeholder `%s`:

```sql
SELECT marker, value
FROM metric_row
WHERE tenant_id = %s
  AND owner_subject = %s
  AND group_name = %s
ORDER BY marker
LIMIT %s;
```

Tham số được truyền riêng dưới dạng `(scope.tenant, scope.subject, group, limit)`, không ghép bằng f-string. Cú pháp placeholder phụ thuộc driver. Nếu dùng SQLite, chẳng hạn, cần dạng tham số mà driver SQLite hỗ trợ.

Không tải toàn bộ bảng nhạy cảm rồi mới lọc trong trình duyệt. Với bảng lớn, cũng tránh tải toàn bộ vào DataFrame trong web worker rồi mới lọc. Adapter thực tế còn phải thiết lập deadline truy vấn, đóng cursor/transaction đúng lúc, giới hạn pool và chuyển lỗi nội bộ thành lỗi dịch vụ không chứa chuỗi kết nối.

## 6. Kiểm thử nhiều phiên bằng client độc lập

Mục tiêu là kiểm chứng thiết kế đúng bằng các hoạt động thông thường của những người dùng hợp lệ, trên dữ liệu giả. Không cần tái tạo sự cố rò rỉ, sửa cookie bằng tay, dùng dữ liệu thật hoặc thử làm cạn tài nguyên hệ thống.

Mỗi `app.test_client()` có cookie jar riêng. Flask cung cấp `session_transaction()` để thiết lập trạng thái phiên cho kiểm thử; đây là thao tác trong test harness, không phải một API đăng nhập của sản phẩm. [Tài liệu kiểm thử Flask](https://flask.palletsprojects.com/en/stable/testing/)

### 6.1. Fixture tối thiểu trong `test_isolation.py`

```python
from dataclasses import replace
import secrets

import pytest

from data_ui import Account, Row, create_app

ORIGIN = "https://data-ui.test"


class FixtureRepository:
    def __init__(self):
        # Tất cả tên, mã và số liệu đều là dữ liệu tổng hợp.
        self.accounts = {
            "user-a": Account("user-a", "tenant-one", 1),
            "user-b": Account("user-b", "tenant-one", 1),
            "user-c": Account("user-c", "tenant-two", 1),
        }
        self.rows = (
            Row("A_ALPHA", "tenant-one", "user-a", "alpha", 11),
            Row("A_BETA", "tenant-one", "user-a", "beta", 12),
            Row("B_ALPHA", "tenant-one", "user-b", "alpha", 21),
            Row("B_BETA", "tenant-one", "user-b", "beta", 22),
            Row("C_ALPHA", "tenant-two", "user-c", "alpha", 31),
        )

    def account_for(self, subject):
        return self.accounts.get(subject)

    def list_rows(self, scope, group, limit):
        # Chỉ dùng cho fixture nhỏ; adapter thật phải lọc ở DB.
        selected = [
            row for row in self.rows
            if row.tenant == scope.tenant
            and row.owner == scope.subject
            and row.group == group
        ]
        return sorted(selected, key=lambda row: row.marker)[:limit]


@pytest.fixture
def system():
    repository = FixtureRepository()
    app = create_app(
        repository, secrets.token_hex(32), testing=True,
    )
    return app, repository


def signed_in_client(app, subject):
    client = app.test_client()
    with client.session_transaction(base_url=ORIGIN) as state:
        state.clear()
        state.permanent = True
        state["sub"] = subject
        state["auth_version"] = 1
    return client


def get_rows(client, query=""):
    return client.get("/api/rows" + query, base_url=ORIGIN)


def test_independent_sessions_and_filters(system):
    app, _ = system
    a = signed_in_client(app, "user-a")
    b = signed_in_client(app, "user-b")
    c = signed_in_client(app, "user-c")

    # Cùng tenant nhưng khác chủ sở hữu vẫn phải tách dữ liệu.
    assert get_rows(a).get_json() == {
        "rows": [{"marker": "A_ALPHA", "value": 11}]
    }
    assert get_rows(b, "?group=beta").get_json() == {
        "rows": [{"marker": "B_BETA", "value": 22}]
    }
    # Khác tenant cũng không chia sẻ kết quả.
    assert get_rows(c).get_json() == {
        "rows": [{"marker": "C_ALPHA", "value": 31}]
    }
    # Xen kẽ yêu cầu và quay lại A, không dùng kết quả của B/C.
    assert get_rows(a, "?group=beta").get_json() == {
        "rows": [{"marker": "A_BETA", "value": 12}]
    }
    assert get_rows(a).get_json() == {
        "rows": [{"marker": "A_ALPHA", "value": 11}]
    }


def test_rendered_page_and_cache_policy(system):
    app, _ = system
    client = signed_in_client(app, "user-b")
    response = client.get("/dashboard", base_url=ORIGIN)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "B_ALPHA" in html
    assert "A_ALPHA" not in html
    assert "C_ALPHA" not in html
    assert response.headers["Cache-Control"] == "private, no-store"
    assert get_rows(client).headers["Cache-Control"] == "private, no-store"


def test_no_session_and_changed_authorization(system):
    app, repository = system
    assert get_rows(app.test_client()).status_code == 401

    a = signed_in_client(app, "user-a")
    b = signed_in_client(app, "user-b")
    repository.accounts["user-a"] = replace(
        repository.accounts["user-a"], auth_version=2,
    )
    assert get_rows(a).status_code == 401
    assert get_rows(b).status_code == 200

    repository.accounts["user-b"] = replace(
        repository.accounts["user-b"], active=False,
    )
    assert get_rows(b).status_code == 401


def test_small_input_bounds_and_startup_requirement(system):
    app, repository = system
    client = signed_in_client(app, "user-a")
    assert get_rows(client, "?group=alpha&limit=1").get_json() == {
        "rows": [{"marker": "A_ALPHA", "value": 11}]
    }
    assert get_rows(client, "?limit=51").status_code == 400
    assert get_rows(client, "?group=other").status_code == 400
    with pytest.raises(RuntimeError, match="khóa ký phiên"):
        create_app(repository, "", testing=True)
```

Lưu ý khi tự chạy hai file ví dụ trong môi trường học tập riêng:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install "Flask>=3.1,<4" "pytest>=8,<9"
python -m pytest -q
```

Đây là phạm vi phụ thuộc cho bài học, không phải lockfile phát hành. Dự án thật cần khóa phiên bản đã kiểm thử cùng phụ thuộc bắc cầu và dùng lại artifact đã tạo trong CI. Tên miền `.test` trong client không cần DNS thật; HTTPS ở đây giúp cookie `Secure` được sử dụng nhất quán trong mô phỏng.

**Đầu ra để đối chiếu:** A đọc mặc định nhận `{"rows": [{"marker": "A_ALPHA", "value": 11}]}`, B đọc `beta` nhận `{"rows": [{"marker": "B_BETA", "value": 22}]}`, C đọc mặc định nhận `{"rows": [{"marker": "C_ALPHA", "value": 31}]}`. Trang HTML của B có `B_ALPHA`, không có `A_ALPHA` hay `C_ALPHA`. Bộ mã có bốn hàm test; khi tự chạy, tiêu chí đạt là cả bốn đều qua, không phải chỉ khởi động ứng dụng được. Đây là kết quả kỳ vọng của bài học, không phải báo cáo đã chạy CI.

**Phân tích thiết kế và trường hợp biên:**

1. Tiêm repository và khóa ký qua app factory giúp mỗi lần test có dữ liệu/khóa riêng, đồng thời không đặt credential mặc định trong mã. Khi chuyển sang DB thật, giữ nguyên hợp đồng `Scope` và bộ kỳ vọng thay vì thay đổi chính sách để vừa adapter.
2. `before_request` nạp quyền hiện hành rồi tạo `g.scope`; cả HTML và JSON dùng cùng `read_rows()`. Như vậy thêm giao diện hiển thị không tạo thêm một chính sách đọc khác, còn `no-store` ngăn lưu phản hồi riêng trong cache HTTP tuân thủ chỉ thị.
3. Hai người cùng tenant được kiểm tra riêng vì lọc tenant đơn độc chưa đáp ứng chính sách mỗi người chỉ xem hàng của mình. C ở tenant khác bổ sung một ranh giới độc lập; đối chiếu đầy đủ tập hàng hữu ích hơn chỉ kiểm tra mã 200.
4. Nhánh biên không có phiên hoặc `auth_version` đã đổi trả 401 trước khi đọc hàng; tài khoản khác vẫn hoạt động. Bộ lọc ngoài tập cho phép hoặc `limit=51` trả 400, còn thiếu khóa ký làm app factory dừng với thông báo không lộ secret. Đây đều là fixture nhỏ cho hành vi dự kiến, không cần dựng ứng dụng lỗi hay tái hiện khai thác.

### 6.2. Đọc đúng ý nghĩa kết quả kiểm thử

Bộ test trên kiểm tra phân quyền đọc, tính độc lập của các client, giới hạn đầu vào nhỏ và một số điều kiện phiên. Nó **không** chứng minh:

- Luồng đăng nhập OIDC thực tế đã cấu hình đúng, vì phiên được chuẩn bị bởi fixture.
- Adapter SQL thật áp dụng cùng điều kiện, vì repository đang là bản trong bộ nhớ.
- Không có lỗi tranh chấp ở tải đồng thời, vì các request ở đây được gửi xen kẽ tuần tự.
- Proxy/CDN thật đã bỏ qua cache cho dữ liệu riêng, vì client không đi qua hạ tầng đó.
- Container đã có quota hữu hiệu, vì test không khởi chạy container.

Do đó, giữ bộ test nhỏ này ở lớp ứng dụng, rồi bổ sung integration test cho repository thật với database tạm và E2E qua đường triển khai staging. Không thay đổi test để chấp nhận một kết quả trộn dữ liệu; tiêu chí là mỗi người luôn nhận đúng tập hàng kỳ vọng.

## 7. Kiểm thử trình duyệt và đồng thời ở staging

Client cấp ứng dụng cho phản hồi nhanh. Trình duyệt thật bổ sung kiểm tra cookie, điều hướng, template, proxy và việc nhiều người tương tác trong cùng một bản triển khai.

### Hai tab chưa chắc là hai phiên độc lập

Hai tab trong cùng một browser profile thường dùng chung cookie đăng nhập. Để giả lập hai người, dùng hai profile hoặc hai browser context độc lập. Một tab ẩn danh cùng một tab thường có thể giúp kiểm tra thủ công; trong tự động hóa, context tách biệt làm ranh giới rõ hơn. Không sao chép cookie giữa các context để tạo cảm giác có hai phiên.

### Kịch bản chấp nhận với dữ liệu tổng hợp

1. Chuẩn bị ba tài khoản staging tương ứng A, B cùng tenant và C khác tenant, cùng các hàng có marker như fixture. Tạo dữ liệu bằng quy trình quản trị test đã được cho phép.
2. Đăng nhập A và B trong hai context riêng qua luồng đăng nhập thực tế.
3. A xem `alpha`, B xem `beta`, sau đó đổi thứ tự thao tác và tải lại trang. Đối chiếu toàn bộ hàng với tập kỳ vọng, không chỉ nhìn mã HTTP 200.
4. Mở context thứ ba cho C; xác nhận chỉ thấy tập dữ liệu của C.
5. Gửi một số ít thao tác đọc đồng thời từ A và B bằng công cụ kiểm thử. Chỉ dùng fixture hữu hạn và mức đồng thời đã định trước trong ngân sách staging. Đợi từng thao tác hoàn tất và so khớp cả HTML/API nếu giao diện có gọi API.
6. Thu hồi quyền một tài khoản staging qua cơ chế quản trị hợp lệ; phiên đó phải bị từ chối ở lần đọc tiếp theo theo hợp đồng thu hồi, những tài khoản còn lại vẫn hoạt động.
7. Nếu bổ sung xuất file, mỗi người tạo một file của chính mình, tải qua đường ứng dụng rồi kiểm tra marker và TTL. Kho lưu phải riêng tư; đường tải phải xác thực và cấp quyền trước khi trả nội dung.
8. Ghi lại phiên bản ứng dụng, số replica, cấu hình cache/proxy và tập kỳ vọng. Dọn tài khoản, file và dữ liệu thử sau khi kết thúc.

Có thể dùng framework trình duyệt để triển khai kịch bản, nhưng không đưa mật khẩu test vào repository hoặc video ghi lại. Lấy credential staging từ kho secret của CI, che thông tin đăng nhập trong artifact và đặt thời hạn lưu trace. Không dùng tài khoản thật hoặc dữ liệu khách hàng cho bài kiểm thử này.

Khi kiểm thử quota, dùng job giả lập nhẹ hoặc adapter có thể điều khiển thời gian hoàn tất. Ví dụ cho một slot bận có kiểm soát rồi xác nhận yêu cầu tiếp theo nhận phản hồi “đang bận”, sau đó giải phóng slot. Không cố tình làm đầy RAM, đĩa hoặc hàng đợi của môi trường dùng chung để chứng minh giới hạn.

## 8. Cache, tác vụ nền và file xuất khi mở rộng

Ba thành phần này thường làm ranh giới phiên khó nhìn thấy hơn.

### Cache phải gắn với miền cấp quyền

Nếu cần cache, hãy thiết kế khóa từ đầu, chẳng hạn:

```text
(tenant, subject, auth_version, data_version, bộ_lọc_chuẩn_hóa, trang)
```

Đây là cấu trúc minh họa, không phải chuỗi chứa secret. Nếu quyền chia sẻ theo nhóm, khóa phải đại diện đầy đủ cho miền dữ liệu được phép chia sẻ. TTL chỉ giới hạn độ cũ; nó không tự bảo đảm cách ly. Kiểm tra quyền trước khi lấy cache và không cho phép cache hit bỏ qua trạng thái khóa tài khoản.

Đặt giới hạn số entry và số byte, không chỉ TTL. Giá trị cache dùng chung nên được coi là bất biến hoặc được sao chép có kiểm soát trước khi biến đổi. Không chỉnh một DataFrame cache tại chỗ theo bộ lọc của từng phiên.

Trong framework có decorator cache hoặc session state, phải đọc rõ vòng đời: dữ liệu đó riêng theo request, theo phiên, theo tiến trình hay được dùng chung giữa người dùng. Không mặc định một decorator “tăng tốc dữ liệu” cũng là cơ chế phân quyền.

### Tác vụ nền giữ nguyên chủ sở hữu

Bản ghi công việc nên có mã ngẫu nhiên, tenant, subject, loại tác vụ đã cho phép, tham số được chuẩn hóa, trạng thái và thời hạn lưu. Worker dùng danh tính dịch vụ có quyền tối thiểu; kiểm tra chính sách thực thi theo yêu cầu sản phẩm, nhất là khi quyền có thể thay đổi giữa lúc xếp hàng và lúc chạy.

Khi trả trạng thái hoặc kết quả, máy chủ xác nhận người yêu cầu được phép truy cập công việc. Chính sách thu hồi cần nói rõ: hủy ngay công việc đang chờ, ngăn tải kết quả, hay cả hai. Không suy ra quyền từ việc một người đang giữ URL.

### File tạm không dùng tên chung

Tạo thư mục hoặc đối tượng riêng cho mỗi công việc, gắn metadata chủ sở hữu ở máy chủ, giới hạn kích thước và thời gian tồn tại. Bộ dọn phải xử lý cả thành công, lỗi, hủy và worker bị dừng. Nếu dùng URL tải có chữ ký, xem nó là credential có thời hạn, không ghi nguyên URL vào log hoặc gửi sang công cụ phân tích công khai.

## 9. Đóng gói và vận hành bản triển khai

### 9.1. Điều kiện trước khi tạo điểm vào production

Lõi ví dụ chỉ đủ để chạy test. Trước khi tạo `wsgi:app` cho production, dự án phải có:

- Adapter dữ liệu thật, lọc theo `Scope`, với integration test và timeout phù hợp.
- Tích hợp đăng nhập đã xác minh; không có route cấp phiên thử nghiệm.
- Bộ nạp khóa ký từ secret manager/file secret và cơ chế xử lý lỗi không lộ giá trị.
- Khóa phụ thuộc, image bất biến, người dùng hệ điều hành không có quyền root và thư mục ghi được chỉ ở nơi cần thiết.
- Reverse proxy phục vụ HTTPS; cấu hình forwarded headers chỉ tin proxy đã xác định, không tin tùy ý mọi header từ Internet.

Các replica của cùng một ứng dụng cần cấu hình ký phiên tương thích để người dùng không bị đăng xuất ngẫu nhiên khi đổi worker. Không giải quyết bằng sticky session như một biện pháp thay thế cho phân quyền và session store đúng thiết kế.

### 9.2. Hình dạng lệnh chạy có hạn mức

Ví dụ dưới đây chỉ minh họa runtime cho image đã đáp ứng các điều kiện trên. Image phải cung cấp `wsgi:app` và biết đọc khóa ký từ file được cấp phát ở `/run/secrets/session_key`:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --cpus 1 \
  --memory 512m \
  --memory-swap 512m \
  --pids-limit 64 \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  --mount type=bind,src=/srv/data-ui-secrets,dst=/run/secrets,readonly \
  -p 127.0.0.1:8000:8000 \
  data-ui:release \
  gunicorn --bind 0.0.0.0:8000 --workers 2 \
    --worker-tmp-dir /tmp --timeout 15 --graceful-timeout 20 wsgi:app
```

Đường dẫn nguồn secret là ví dụ trên máy chủ triển khai; chỉ mount những secret ứng dụng cần, với quyền đọc phù hợp UID của container. Không đưa nội dung secret vào lệnh. Cổng chỉ được bind lên loopback của host trong hình minh họa có proxy cùng host; kiến trúc mạng khác phải cấu hình đường vào tương ứng.

Giới hạn CPU/RAM áp dụng cho container, không chia đều hay bảo đảm công bằng giữa các phiên bên trong. Nếu không đặt hạn mức, Docker không tự áp một ngân sách CPU/RAM hữu hạn như bảng ví dụ. Khả năng thực thi còn phụ thuộc cấu hình runtime/cgroups; phải xác nhận tại môi trường triển khai. [Tài liệu giới hạn tài nguyên Docker](https://docs.docker.com/engine/containers/resource_constraints/)

Hai worker và các giá trị timeout chỉ là điểm xuất phát. Deadline truy vấn nên kết thúc công việc trước khi proxy hoặc worker buộc phải bỏ request. Khi worker bị tái khởi động, request đang chạy có thể thất bại; ứng dụng phải trả lỗi có kiểm soát và tác vụ nền cần quy tắc retry/idempotency phù hợp.

### 9.3. Quan sát đủ để vận hành, không ghi lại dữ liệu riêng

Ghi các thông tin như request ID ngẫu nhiên, route, mã trạng thái, thời lượng, số hàng, thời gian chờ pool, độ dài hàng đợi và số lần bị từ chối do hạn mức. Dùng chỉ số tổng hợp để quan sát tỷ lệ lỗi và tài nguyên theo worker.

Không ghi `Authorization`, cookie, khóa ký, toàn bộ cấu hình, dữ liệu hàng hoặc URL tải có credential. Nếu cần liên kết sự kiện theo tenant/người dùng để điều tra, dùng định danh nội bộ tối thiểu được kiểm soát truy cập và thời hạn lưu phù hợp; tránh đưa định danh có độ phân tán lớn vào nhãn metric.

Tách liveness khỏi readiness: tiến trình còn sống chưa có nghĩa là đọc được kho quyền hoặc cơ sở dữ liệu. Khi kho quyền lỗi, không tự chuyển sang chế độ “cho phép tất cả” hoặc dùng kết quả cũ không có chính sách; từ chối phục vụ dữ liệu riêng bằng lỗi dịch vụ phù hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đưa khóa ký hoặc chuỗi kết nối vào image rồi chỉ thêm `.gitignore` | Secret đã nằm trong lịch sử/artifact vẫn tồn tại; phát hành lại không đồng nghĩa thu hồi | Cấp phát lúc chạy từ kho secret, giới hạn quyền đọc; nếu đã lộ thì thu hồi/xoay và xử lý artifact theo quy trình, không chỉ xóa dòng mã |
| Lưu token dịch vụ trong cookie Flask vì cookie đã ký | Chữ ký bảo vệ tính toàn vẹn, không che nội dung; trình duyệt nhận dữ liệu không cần thiết | Cookie chỉ giữ tham chiếu phiên tối thiểu; token dịch vụ ở máy chủ, không xuất qua HTML, JSON hoặc log |
| Lưu `current_dataframe` toàn cục hoặc dùng cache key chỉ có bộ lọc | Các request dùng chung tiến trình/cache nhưng không cùng miền cấp quyền | Dùng dữ liệu trong request; nếu cache thì khóa gồm tenant, subject, phiên bản quyền/dữ liệu và bộ lọc chuẩn hóa, kiểm tra quyền trước cache hit |
| Chỉ thêm `LIMIT 50` rồi coi như đã hạn chế CPU/RAM | Số hàng trả về không chặn số hàng quét, số byte xử lý hoặc thời gian truy vấn | Lọc ở DB, dùng index phù hợp, deadline có cơ chế hủy; đặt quota runtime và đo đỉnh RAM trên dữ liệu tổng hợp đại diện |
| Dùng ba semaphore cục bộ để hứa chỉ một job/tenant trên ba replica | Mỗi tiến trình có bộ đếm riêng nên tổng mức đồng thời vượt hạn mức sản phẩm | Dùng bộ lập lịch dùng chung với thao tác nguyên tử, lease và thu hồi slot; vẫn giữ quota riêng cho từng worker |
| Mở hai tab cùng profile và kết luận đã kiểm tra hai người | Cookie thường được chia sẻ giữa các tab; cả hai có thể là cùng phiên | Tạo hai browser context hoặc profile độc lập; đăng nhập bình thường từng tài khoản fixture và so toàn bộ marker kỳ vọng |
| Test chỉ kiểm tra HTTP 200 hoặc coi client test chứng minh được toàn bộ production | Phản hồi thành công có thể chưa đúng tập hàng; client không đi qua DB/proxy/quota thật | So JSON/HTML theo kỳ vọng A/B/C, rồi chạy integration/E2E riêng; dùng job giả nhẹ khi kiểm tra slot, không làm đầy RAM/đĩa staging |

## Bài thực hành

Mỗi bài độc lập, khởi đầu từ năm hàng và ba tài khoản ở mục 6 trừ khi đề nói rõ. Chỉ dùng fixture tổng hợp trong môi trường test riêng, không có credential hoặc dữ liệu production. Thứ tự đi từ kiểm tra kết quả nhỏ đến thiết kế và nghiệm thu nhiều lớp.

1. **Giới hạn hàng có thứ tự ổn định.** Thêm riêng cho bài này `Row("B_BETA_2", "tenant-one", "user-b", "beta", 23)`. Viết test cho B đọc `beta` với `limit=1` và `limit=2`, sau đó A đọc `beta`. Đầu ra gồm ba assertion so JSON đầy đủ; thứ tự theo `marker` tăng dần và kết quả A phải giữ nguyên.
2. **Adapter và tập rỗng.** Dùng SQLite tạm riêng cho test, tạo bảng `metric_row` từ năm hàng gốc và giữ kho tài khoản fixture. Viết `list_rows()` dùng tham số riêng theo driver, lọc tenant/chủ sở hữu/nhóm, sắp xếp trước giới hạn và đóng kết nối sau test. Đầu ra là adapter cùng bảng kỳ vọng cho cả A/B/C ở `alpha`, `beta`; chạy cùng hợp đồng client của bài, kể cả C đọc `beta` không có hàng. Không kết nối database production.
3. **Khóa cache khi thêm khoảng ngày.** Giao diện dự kiến nhận khoảng ngày UTC nửa mở từ `2026-01-01` đến trước `2026-01-03`, sắp xếp `marker` tăng dần, trang 1, cỡ trang 20 và `data_version="v7"`. Với A có `auth_version=1`, đề xuất tuple khóa đầy đủ và quy tắc chuẩn hóa tham số. Đầu ra gồm tuple cụ thể, cách xử lý khoảng ngày không hợp lệ và hành vi khi phiên bản quyền tăng lên 2. Đây là bài thiết kế khóa, chưa yêu cầu thêm ngày vào fixture hiện tại.
4. **Ngân sách nhiều replica.** Có ba container web, mỗi container hai worker; mỗi worker có nền 90 MiB và tăng 60 MiB khi xử lý một request. Dành thêm 80 MiB/container cho phần khác và dự phòng. Một container background có một worker nền 120 MiB, mỗi job tăng 200 MiB và phần khác/dự phòng 80 MiB. Mỗi container bị chặn ở 512 MiB. Sản phẩm chỉ cho một job nặng đang chạy và hai job đang chờ cho mỗi tenant trên toàn hệ thống. Đầu ra gồm phép tính web/background, phần trống dưới quota, và thiết kế nhận/trả slot dùng chung với cách dọn khi worker lỗi. Không thử làm đầy tài nguyên để kiểm tra.
5. **Nghiệm thu trình duyệt.** Staging có fixture A/B cùng tenant và luồng đăng nhập thật đã tích hợp. Lập kịch bản Given–When–Then cho hai context riêng: A xem `alpha`, B xem `beta`, đổi nhóm, tải lại và quản trị viên test thu hồi quyền A bằng cơ chế hợp lệ. Chỉ tối đa hai thao tác đọc đồng thời với fixture nhỏ. Đầu ra là bảng bước/tập marker kỳ vọng, cách dọn context/dữ liệu và danh sách ranh giới còn cần integration test hoặc phép đo riêng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Giới hạn hàng:** ba kết quả lần lượt là `{"rows": [{"marker": "B_BETA", "value": 22}]}`, `{"rows": [{"marker": "B_BETA", "value": 22}, {"marker": "B_BETA_2", "value": 23}]}` và `{"rows": [{"marker": "A_BETA", "value": 12}]}`. Dùng ba assertion riêng cho các client B, B và A. Phải sắp xếp trước khi cắt danh sách vì số lượng đúng nhưng chọn hàng tùy ý vẫn sai hợp đồng; việc đọc của B không được thay đổi dữ liệu A.
2. **Adapter:** với SQLite, phần truy vấn chính là `SELECT marker, tenant_id, owner_subject, group_name, value FROM metric_row WHERE tenant_id = ? AND owner_subject = ? AND group_name = ? ORDER BY marker LIMIT ?`, truyền tuple `(scope.tenant, scope.subject, group, limit)` riêng và ánh xạ hàng thành `Row`. Quản lý kết nối trong fixture có `yield`/`finally` để đóng cả khi assertion lỗi; nếu dùng SQLite trong bộ nhớ phải giữ đúng kết nối chứa dữ liệu suốt test. Bảng kỳ vọng dưới đây ngăn việc nhầm “cùng tenant” thành “được xem tất cả”:

   | Người | `alpha` | `beta` |
   |---|---|---|
   | A | `A_ALPHA: 11` | `A_BETA: 12` |
   | B | `B_ALPHA: 21` | `B_BETA: 22` |
   | C | `C_ALPHA: 31` | Không có hàng |

   C đọc `beta` phải nhận 200 với `{"rows": []}`; tập rỗng hợp lệ khác với không có quyền đăng nhập. Adapter không truy vấn cả bảng rồi lọc phía client vì như vậy dữ liệu đã vượt ranh giới cần thiết.
3. **Cache:** một khóa phù hợp là `("tenant-one", "user-a", 1, "v7", "alpha", "2026-01-01T00:00:00Z", "2026-01-03T00:00:00Z", "marker:asc", 1, 20)`. Chọn `alpha` làm nhóm trong ví dụ này. Phân tích ngày theo quy tắc UTC rõ ràng, chuẩn hóa định dạng, dùng khoảng nửa mở, chuyển trang/cỡ trang thành số nguyên hợp lệ và đưa mọi bộ lọc ảnh hưởng kết quả vào khóa. Ngày bắt đầu không trước ngày kết thúc thì từ chối với lỗi đầu vào trước khi đọc cache. Khi `auth_version` tăng lên 2, phiên cũ bị từ chối trước cache; phiên mới đã xác minh dùng khóa phiên bản 2, không dùng entry phiên bản 1. TTL, giới hạn byte/entry và dọn khóa cũ vẫn cần vì phiên bản hóa không tự giải phóng RAM.
4. **Ngân sách:** mỗi container web ước tính `2 × (90 + 60) + 80 = 380 MiB`, còn `512 − 380 = 132 MiB`; tổng ba web là `1.140 MiB` theo mô hình này, không phải một quota RAM dùng chung. Background ước tính `120 + 200 + 80 = 400 MiB`, còn 112 MiB. Các con số chỉ là ước lượng theo giả định, cần đo đỉnh thực tế. Bộ lập lịch chung kiểm tra nguyên tử một slot chạy và hai chỗ chờ/tenant; đầy thì từ chối có kiểm soát. Worker nhận lease, gia hạn khi còn chạy và trả slot khi hoàn tất/lỗi/hủy; khi lease hết phải đối soát trạng thái và dừng hoặc xác nhận job cũ kết thúc trước khi cấp lại để tránh hai job cùng chạy. Ba semaphore cục bộ không đáp ứng lời hứa một job/tenant toàn hệ thống.
5. **Trình duyệt:** một bảng nghiệm thu có thể dùng các bước sau; mỗi ô marker là toàn bộ tập kỳ vọng, không chỉ là một chuỗi cần tìm thấy.

   | Given–When | Then |
   |---|---|
   | A và B đã đăng nhập trong hai context riêng; A xem `alpha`, B xem `beta` | A chỉ có `A_ALPHA`, B chỉ có `B_BETA` |
   | A đổi sang `beta`, B đổi sang `alpha`, rồi cả hai tải lại | A chỉ có `A_BETA`, B chỉ có `B_ALPHA` |
   | Thực hiện tối đa hai lượt đọc cùng lúc, chờ cả hai kết thúc | Từng context giữ đúng tập của mình, không phụ thuộc thứ tự hoàn tất |
   | Thu hồi A qua quản trị test; cả hai đọc tiếp | A không nhận dữ liệu riêng, B vẫn có `B_ALPHA`; UI có thể chuyển về đăng nhập còn API lõi trả 401 |

   Đóng context trong bước dọn luôn chạy, xóa tài khoản/file fixture theo quy trình staging và hạn chế lưu trace chứa thông tin đăng nhập. Cần integration test cho SQL/pool/quyền hiện hành và cache dùng chung, cùng phép đo quota/deadline ở runtime; quan sát đúng trên trình duyệt không chứng minh các lớp đó đã giới hạn tài nguyên. Luồng xác thực còn cần kiểm thử giao thức riêng, không chỉ thao tác đăng nhập thành công.

</details>

## Câu hỏi tự kiểm tra

1. Cookie được ký khác cookie được mã hóa ở điểm nào? Có nên đặt token dịch vụ trong cookie mặc định của Flask không?
2. Vì sao tenant và bộ lọc giao diện không thể tự thay thế danh tính cùng chính sách cấp quyền ở máy chủ?
3. Điều gì xảy ra nếu proxy đã hết thời gian chờ nhưng truy vấn DB vẫn chạy? Lớp nào cần xác nhận hủy công việc?
4. `g.scope`, session cookie và cache theo tiến trình có vòng đời khác nhau như thế nào?
5. Vì sao test qua ba client xen kẽ chưa đủ để kết luận không có lỗi đồng thời hoặc quota container đã hoạt động?
6. Khi kho quyền hiện hành không truy cập được, vì sao không nên dùng kết quả cache cũ để tiếp tục trả dữ liệu riêng một cách mặc định?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chữ ký cho phép xác minh dữ liệu không bị thay đổi mà không bảo đảm che nội dung; mã hóa nhằm giữ bí mật nội dung cho bên không có khóa giải mã. Cookie session mặc định của Flask không phải nơi chứa token dịch vụ, vì trình duyệt không cần nhận credential đó dù cookie có chữ ký.
2. Tenant chỉ là một chiều phạm vi; A và B cùng tenant vẫn có chủ sở hữu khác nhau. Bộ lọc là dữ liệu đầu vào để chọn trong tập đã được cấp quyền, không phải bằng chứng quyền; máy chủ phải nạp tài khoản, xác định phạm vi và áp chính sách trước truy vấn.
3. Client có thể đã nhận lỗi nhưng DB vẫn tiêu thụ CPU, RAM và giữ kết nối. Deadline/cơ chế hủy phải tới driver/DB hoặc worker thực thi, rồi được kiểm chứng đã kết thúc; đóng kết nối ở biên không tự chứng minh phần việc phía sau đã dừng.
4. `g.scope` gắn với ngữ cảnh request; cookie tồn tại qua nhiều request theo chính sách phiên; cache tiến trình có thể sống lâu và phục vụ nhiều người. Vì vòng đời và phạm vi khác nhau, không chuyển kết quả riêng vào cache dùng chung mà thiếu phân vùng và kiểm tra quyền.
5. Xen kẽ tuần tự chỉ kiểm tra không có phụ thuộc sai giữa các lượt đọc thông thường, không ép các đoạn mã chạy chồng nhau. Client test cũng không tạo container thật, nên cần kiểm thử đồng thời hữu hạn và xác minh cấu hình/đo quota riêng, không suy diễn từ các assertion HTML/JSON.
6. Máy chủ chưa xác nhận được quyền còn hiệu lực, trong khi cache có thể phản ánh quyền cũ. Mặc định từ chối trả dữ liệu riêng bằng lỗi dịch vụ phù hợp và quan sát sự cố; nếu sản phẩm có chính sách ngoại tuyến đặc biệt thì phải thiết kế, phê duyệt và kiểm thử chính sách đó rõ ràng, không tự cho phép tất cả khi kho quyền lỗi.

</details>

## Checklist trước khi xuất bản

- [ ] Khóa ký và credential được cấp phát ngoài source/image; thiếu khóa bắt buộc làm khởi động thất bại mà không lộ giá trị.
- [ ] Đã có quy trình xoay/thu hồi khóa, xác nhận các replica dùng cấu hình tương thích và phiên bị thu hồi không tiếp tục đọc dữ liệu.
- [ ] Mọi đường HTML/API/xuất file/tải kết quả hiện có đều xác thực và áp quyền hiện hành ở máy chủ; route mới có cơ chế bảo vệ mặc định.
- [ ] Adapter DB lọc tenant, chủ sở hữu và bộ lọc hợp lệ trước khi tải; integration test đạt cả cùng tenant/khác người, khác tenant và tập rỗng.
- [ ] Test client đối chiếu toàn bộ JSON/marker HTML, điều kiện 400/401 và header `private, no-store` trên phản hồi dữ liệu riêng.
- [ ] Đã kiểm tra proxy/CDN không cache phản hồi riêng; cache ứng dụng nếu có chứa đủ miền cấp quyền, phiên bản, TTL và giới hạn dung lượng.
- [ ] Đã xác minh quota CPU/RAM/đĩa tạm ở runtime và đo đỉnh tải hữu hạn; deadline truy vấn có bằng chứng công việc thực sự kết thúc.
- [ ] Hạn mức job/tenant dùng cơ chế chung giữa replica, có hàng chờ hữu hạn, lease và đối soát/dọn slot khi worker lỗi.
- [ ] E2E staging dùng context riêng, fixture tổng hợp, mức đồng thời định trước và dọn dữ liệu/context/trace theo thời hạn.
- [ ] Log không chứa secret, cookie, credential URL hay dữ liệu hàng; readiness báo đúng khi kho quyền/DB lỗi và không chuyển sang cho phép đọc tự do.

## Kết luận

Đưa giao diện dữ liệu lên máy chủ là đưa một ranh giới dữ liệu vào môi trường dùng chung. Khóa bí mật phải được cấp phát ngoài bản build; danh tính và quyền được xác định ở máy chủ; truy vấn, cache, job và file xuất đều mang cùng phạm vi cấp quyền. Hạn mức phải chặn đúng tài nguyên ở đúng lớp. Cuối cùng, dùng client hoặc browser context độc lập với fixture nhỏ để xác nhận từng phiên luôn nhận đúng kết quả, rồi kiểm tra riêng các ranh giới mà test cấp ứng dụng chưa bao phủ.

## Tài liệu tham khảo

- [Flask: Configuration Handling](https://flask.palletsprojects.com/en/stable/config/): tra cứu khóa ký, thuộc tính cookie, thời hạn phiên và các giới hạn cấu hình liên quan.
- [Flask: Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/): tra cứu test client, session transaction và cách tổ chức fixture kiểm thử ứng dụng.
- [Flask: Security Considerations](https://flask.palletsprojects.com/en/stable/web-security/): đối chiếu ranh giới template, cookie, CSRF và giới hạn tài nguyên ở lớp ứng dụng web.
- [Docker Engine: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): tra cứu ý nghĩa quota CPU, memory, swap và các điều kiện thực thi giới hạn container.
- [Gunicorn: tài liệu chính thức](https://gunicorn.org/): tra mục cấu hình worker, `timeout` và `graceful_timeout` để phân biệt quản lý worker với deadline công việc.
- [Playwright for Python: Browser contexts](https://playwright.dev/python/docs/browser-contexts): tra cách tạo các context cô lập để kiểm thử nhiều phiên trình duyệt độc lập.
