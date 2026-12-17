# Tích hợp OAuth 2.0 hoặc OpenID Connect theo vai trò của ứng dụng

> **Trọng tâm bài học:** Chọn OAuth 2.0 hoặc OpenID Connect dựa trên vai trò web client, CLI, worker hay resource server, không dựa riêng vào framework Python. **Nguyên tắc cốt lõi:** Giao phần xác minh giao thức cho thư viện được cấu hình đúng, rồi kiểm tra liên kết tài khoản và quyền trên từng tài nguyên trước khi cho phép hành động.

## Mục tiêu học tập

- Phân biệt OAuth 2.0, OIDC, phiên ứng dụng và quyền nghiệp vụ bằng mục đích cùng bên nhận của từng loại dữ liệu.
- Chọn mô hình tích hợp cho web backend, CLI, API và worker theo loại client và chủ thể được đại diện.
- Mô tả luồng Authorization Code với PKCE, điểm ghi nhận chấp thuận và trách nhiệm xác minh của thư viện.
- Áp dụng liên kết `(issuer, subject)`, trạng thái tài khoản và quyền tài liệu trong một mô hình Python không dùng mạng.
- Rà soát kho giao dịch, phiên, bí mật và xử lý lỗi trước khi phát hành ứng dụng nhiều worker WSGI hoặc ASGI.

Một hệ thống Python có thể đồng thời phục vụ trang web, cung cấp API và chạy tác vụ nền. Ba thành phần này không nhất thiết dùng cùng một kiểu đăng nhập. Trước khi chọn thư viện, cần trả lời: thành phần đang xác định người dùng, gọi API được người dùng cho phép, hay bảo vệ tài nguyên của chính mình?

Bài học đặt việc tích hợp trong một ứng dụng quản lý tài liệu giả định. Người học tên **An mô phỏng** đăng nhập để xem tài liệu được giao; một worker tổng hợp số liệu được cấp quyền riêng. Mọi định danh và dữ liệu trong ví dụ đều là dữ liệu tổng hợp. Phần thực hành chỉ có nhà cung cấp mô phỏng trong cùng tiến trình, không mở cổng, không gọi mạng, không tạo token hay khóa ký và không sử dụng thông tin đăng nhập thật.

## 1. Phân biệt ủy quyền, danh tính và quyền nghiệp vụ

OAuth 2.0 tổ chức việc cấp quyền truy cập tài nguyên. Các vai trò cơ bản gồm chủ tài nguyên, client, authorization server và resource server. Một chương trình có thể đóng nhiều vai trò, nhưng từng tương tác phải xác định rõ vai trò đang dùng. Client có thể hành động thay người dùng hoặc nhân danh chính nó, tùy grant được cấp. [RFC 6749, mục 1](https://www.rfc-editor.org/rfc/rfc6749.html#section-1)

OpenID Connect (OIDC) bổ sung lớp danh tính trên OAuth 2.0. Yêu cầu OIDC có scope `openid`; ID token phục vụ client xác nhận kết quả xác thực. Định danh liên kết tài khoản là cặp `(iss, sub)`, không phải email. Email có thể thay đổi và không phải khóa duy nhất toàn cục. [OpenID Connect Core, mục 1 và 5.7](https://openid.net/specs/openid-connect-core-1_0.html)

Trong ví dụ quản lý tài liệu, tách ba câu hỏi:

| Câu hỏi | Thành phần chịu trách nhiệm | Kết quả ứng dụng sử dụng |
|---|---|---|
| Người đang đăng nhập là ai? | Tích hợp OIDC tại web backend | Danh tính ngoài đã được thư viện xác minh |
| Client có được gọi API đọc tài liệu không? | Cơ chế cấp access token và bộ xác minh tại API | Chủ thể, tài nguyên đích, phạm vi được cấp |
| Người đó có được xem tài liệu số 17 không? | Chính sách nghiệp vụ và cơ sở dữ liệu của ứng dụng | Quyết định cho phép hoặc từ chối |

Ứng dụng không nên suy ra quyền sửa mọi tài liệu chỉ vì đăng nhập thành công. Tương tự, tên hiển thị “quản trị viên” không phải một vai trò quản trị. Quyền nghiệp vụ phải đến từ nguồn chính sách đã được thống nhất và được kiểm tra tại nơi thực hiện hành động.

### Bốn loại giá trị không thể dùng thay nhau

| Giá trị | Bên nhận đúng | Cách sử dụng trong kiến trúc bài học |
|---|---|---|
| ID token | Client OIDC | Thư viện xác minh kết quả đăng nhập, rồi ứng dụng ánh xạ tài khoản |
| Access token | API tương ứng | Client chuyển cho đúng tài nguyên được cấp quyền |
| Refresh token | Authorization server | Client xin access token mới theo chính sách đã cấp |
| Mã phiên của ứng dụng | Web backend của ứng dụng | Tra cứu phiên đăng nhập nội bộ |

ID token không thay access token cho API. API cũng không nên coi mã phiên của một website khác là bằng chứng hợp lệ. Việc cùng có dạng chuỗi hoặc cùng được biểu diễn bằng JWT không làm các loại giá trị này tương đương.

## 2. Chọn cách tích hợp theo loại chương trình Python

Không chọn grant chỉ theo tên framework. Flask, Django hay FastAPI đều có thể làm web client hoặc resource server. Khả năng giữ bí mật và bên đang được đại diện mới là yếu tố quyết định.

| Thành phần | Vai trò và hướng lựa chọn | Điểm cần thiết kế |
|---|---|---|
| Web backend render HTML | Client OIDC phía máy chủ; Authorization Code với PKCE | Backend quản lý giao dịch đăng nhập, token và phiên |
| Frontend trình duyệt có backend Python | Có thể dùng mô hình backend-for-frontend (BFF) | Trình duyệt nhận cookie phiên; backend gọi API |
| Frontend tự gọi API | Public client, thư viện OIDC phía trình duyệt phù hợp | Không đặt client secret vào mã tải về; Python API là resource server |
| CLI có người dùng | Native/public client; code flow với PKCE và trình duyệt hệ thống | Không thu mật khẩu của nhà cung cấp vào CLI |
| Worker không có người dùng tương tác | Confidential client, có thể dùng Client Credentials nếu phù hợp | Định danh và quyền riêng cho dịch vụ, không mượn phiên người dùng |
| API Python | Resource server | Xác minh access token rồi kiểm tra chính sách tài nguyên |
| Hệ thống muốn tự cấp danh tính | Authorization server/OpenID Provider | Đây là phạm vi khác, nên dùng sản phẩm chuyên dụng thay vì tự dựng trong route đăng nhập |

**Confidential client** có môi trường phía máy chủ để bảo vệ thông tin xác thực client; **public client** không có khả năng đó. `client_id` là định danh đăng ký, không phải bí mật. Client Credentials dành cho confidential client và không tạo ra một phiên đăng nhập của người dùng. [RFC 6749, mục 2.1 và 4.4](https://www.rfc-editor.org/rfc/rfc6749.html)

Với CLI/native app, ưu tiên trình duyệt bên ngoài ứng dụng cùng PKCE. Cách nhận phản hồi phải phù hợp nền tảng và cấu hình đăng ký. Không nhúng một client secret dùng chung vào gói cài đặt rồi coi đó là bí mật riêng của từng bản cài. [RFC 8252](https://www.rfc-editor.org/rfc/rfc8252.html)

Trong tình huống tài liệu, lựa chọn hợp lý là web backend làm client OIDC, API kiểm tra access token dành cho mình, còn worker dùng tài khoản dịch vụ riêng. Nếu backend truy cập trực tiếp cơ sở dữ liệu của cùng ứng dụng, không cần tạo một lượt trao đổi token chỉ để gọi một hàm nội bộ.

## 3. Luồng đăng nhập của web backend và ranh giới thư viện

Một cấu hình mới nên dùng Authorization Code với PKCE, URI chuyển hướng đăng ký chính xác và quyền tối thiểu. Không chọn Implicit cho thiết kế mới; không dùng grant nhận mật khẩu người dùng tại client. Các khuyến nghị bảo vệ redirect và refresh token được cập nhật trong [OAuth 2.0 Security BCP, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html#section-2).

Luồng khái niệm cho web backend:

```mermaid
flowchart TD
    A["Người dùng chọn đăng nhập"] --> B["Thư viện lập giao dịch có thời hạn"]
    B --> C["Trình duyệt tới nhà cung cấp tin cậy"]
    C --> D{"Xác thực và chấp thuận thành công?"}
    D -->|Có| E["Callback trở về backend"]
    E --> F["Thư viện kiểm tra giao dịch, đổi code và xác minh OIDC"]
    F --> G{"Tài khoản liên kết còn hoạt động?"}
    G -->|Có| H["Tạo phiên mới và chuyển tới trang nội bộ cho phép"]
    D -->|Không| I["Kết thúc giao dịch, không tạo phiên mới"]
    F -->|Lỗi hoặc hết hạn| I
    G -->|Không| I
```

PKCE gắn yêu cầu cấp code với bước đổi code thông qua một verifier riêng của giao dịch và challenge dẫn xuất từ verifier. Dùng phương thức `S256` qua thư viện hỗ trợ; không ghi verifier vào log. PKCE không thay thế xác minh danh tính nhà cung cấp hay quy tắc phân quyền của ứng dụng. [RFC 7636, mục 4](https://www.rfc-editor.org/rfc/rfc7636.html#section-4)

Các thành phần giao dịch có nhiệm vụ khác nhau:

- `state` liên hệ phản hồi với lần đăng nhập đã khởi tạo trong ngữ cảnh trình duyệt đó.
- `nonce` liên hệ kết quả OIDC với yêu cầu tương ứng.
- PKCE bảo vệ quan hệ giữa yêu cầu code và lần đổi code.

Để thư viện quản lý các giá trị này và kiểm tra chúng theo cấu hình. Không tự ghép callback thành một đường xử lý “đăng nhập thành công” chỉ vì có tham số `code`. Sau lỗi hoặc hết hạn, kết thúc giao dịch và để người dùng chủ động bắt đầu lại; không tiếp tục với dữ liệu còn sót từ lượt trước.

### Cấu hình cần chốt trước khi viết route

Đây là bảng thiết kế, không phải tập cấu hình kết nối có thể chạy:

| Hạng mục | Quyết định cần ghi nhận |
|---|---|
| Nhà cung cấp | Issuer đã được tổ chức phê duyệt, không lấy từ một trường nhập tự do |
| Client | Đăng ký riêng cho từng môi trường và loại client |
| Redirect URI | Danh sách chính xác; backend biết địa chỉ công khai hợp lệ của mình |
| Scope | Chỉ yêu cầu thông tin và API cần cho tính năng hiện tại |
| Thông tin xác thực client | Kho bí mật phía máy chủ; không đưa vào repository, ảnh container hay trình duyệt |
| Giao dịch đang chờ | Lưu ngắn hạn, gắn với phiên trình duyệt, có thời hạn và kết thúc sau callback |
| Chính sách tài khoản | Tài khoản nào được tham gia; ai phê duyệt liên kết và gán vai trò |
| Phiên web | Kho phiên, thời gian rỗi, thời hạn tuyệt đối và cách hủy phiên |

Trong hệ nhiều process WSGI hoặc ASGI, không lưu giao dịch đăng nhập chỉ vào một dictionary của worker. Callback có thể được xử lý bởi process khác. Dùng kho phù hợp với cơ chế session của thư viện, thao tác tiêu thụ giao dịch nhất quán và dữ liệu được bảo vệ. Cookie có chữ ký chỉ chống sửa đổi, không mặc nhiên giữ kín nội dung; không nhét token hoặc client secret vào cookie đọc được ở phía người dùng.

### Thư viện thực hiện gì, ứng dụng vẫn phải thực hiện gì?

Chọn tích hợp OIDC được duy trì cho framework, chẳng hạn lớp client phù hợp trong Authlib hoặc SDK chính thức của nhà cung cấp. Một công cụ chỉ trích xuất bearer string từ header không phải bộ xác minh OIDC hoàn chỉnh. Đọc tài liệu của đúng phiên bản đã khóa, đặc biệt với middleware phiên, PKCE và lưu giao dịch.

| Ranh giới | Trách nhiệm |
|---|---|
| Tích hợp thư viện | Discovery từ issuer tin cậy, trao đổi code, xác minh giao dịch và ID token theo cấu hình |
| Lớp tài khoản | Ghép `(issuer, subject)` với khóa tài khoản nội bộ, kiểm tra tài khoản còn hoạt động |
| Lớp phiên | Tạo lại mã phiên sau đăng nhập, đặt cookie phù hợp, hủy phiên khi cần |
| Lớp nghiệp vụ | Quyết định người dùng được đọc/sửa đối tượng nào |

Với ID token, thư viện phải áp dụng quy tắc OIDC về chữ ký, issuer, audience, thời gian hiệu lực và nonce đã gửi; xử lý `azp` theo trường hợp áp dụng. Nếu dùng UserInfo, subject phải phù hợp với ID token. Dữ liệu chỉ được giải mã để xem nội dung chưa phải dữ liệu được xác minh. [OpenID Connect Core, mục 3.1.3.7 và 5.3.4](https://openid.net/specs/openid-connect-core-1_0.html)

Các bước tạo phiên và phân quyền ở phía ứng dụng không được bỏ qua chỉ vì thư viện đã hoàn thành phần giao thức. Nếu tính năng không cần gọi API ngoài, ứng dụng có thể chỉ giữ kết quả liên kết tài khoản và phiên nội bộ, thay vì giữ token lâu hơn nhu cầu.

## 4. API là resource server, không phải trang đăng nhập

API nhận yêu cầu máy-máy cần trả lỗi HTTP có cấu trúc thay vì chuyển hướng tới một trang HTML đăng nhập. Hai công việc phải tách biệt:

1. Xác minh bằng chứng truy cập bằng middleware hoặc thư viện được cấu hình cho API.
2. Kiểm tra quyền hành động trên tài nguyên cụ thể trong lớp nghiệp vụ.

Access token có thể không phải JWT. Nếu hợp đồng dùng introspection, resource server hỏi authorization server về trạng thái token qua kết nối được bảo vệ và được phép. Chỉ `active=true` chưa đủ cho mọi hành động: còn cần đối chiếu phạm vi và tài nguyên theo hợp đồng. Cache kết quả phải cân nhắc độ trễ khi thu hồi quyền. [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html)

Nếu dùng JWT access token, bộ xác minh cần cấu hình issuer, audience của API, thuật toán được phép, nguồn khóa tin cậy và kiểm tra thời gian. Quy tắc loại token phải phù hợp profile được nhà cung cấp công bố; không mặc định mọi JWT đều là access token theo cùng một profile. [RFC 9068, mục 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4)

Sau xác minh, ví dụ một principal ứng dụng có thể chứa:

```text
loại chủ thể: người dùng
khóa tài khoản nội bộ: user-demo-007
phạm vi được cấp: documents:read
```

API lấy tài liệu từ kho dữ liệu rồi kiểm tra thêm quan hệ được giao, tổ chức và trạng thái tài khoản. `documents:read` không tự động mang nghĩa “đọc mọi tài liệu của mọi tổ chức”. Với worker, principal là dịch vụ; chính sách không nên giả định luôn có một người dùng đứng sau mọi token.

Bearer token cần được bảo vệ khi lưu và truyền. Gửi nó qua cơ chế Authorization header tới API đích qua TLS; không đưa vào URL, thông báo lỗi hay log. Với API bearer, thiếu hoặc không hợp lệ thường dẫn tới `401`; thiếu scope phù hợp dẫn tới `403`, kèm phản hồi `WWW-Authenticate` theo tình huống và hợp đồng. [RFC 6750, mục 2 và 3](https://www.rfc-editor.org/rfc/rfc6750.html)

## 5. Sản phẩm mẫu: danh tính ngoài không quyết định quyền nội bộ

Mục tiêu của thực hành là quan sát ranh giới sau khi thư viện đã xác minh giao thức. Không tự viết bộ xử lý OAuth, không tạo JWT mẫu và không đưa dữ liệu đầu vào tùy ý vào một bộ xác minh. Nhà cung cấp mô phỏng bên dưới chỉ trả về một đối tượng Python cố định khi người dùng tổng hợp đồng ý.

Đoạn mã dùng thư viện chuẩn Python 3.10 trở lên. Có thể chép nguyên khối vào một tệp để học riêng. Nó không mở web server, không có HTTP callback và không có credential, token hay khóa mật mã. Hai chuỗi `issuer-fixture` và `subject-demo-007` chỉ là khóa dữ liệu của bài tập, không phải địa chỉ issuer OIDC hợp lệ để triển khai.

Đầu vào cụ thể gồm một liên kết đã phê duyệt tới `user-demo-007`, quyền `documents:read`, tài liệu 17 được giao cho người này và tài liệu 18 được giao cho `user-demo-008`. Kịch bản đi từ lựa chọn chấp thuận, nhận danh tính mô phỏng, tra tài khoản nội bộ đến hai quyết định đọc tài liệu; một lượt từ chối chấp thuận kết thúc mà không trả tài khoản. Đầu ra hoàn chỉnh là bốn dòng được nêu sau mã, không phải bằng chứng đăng nhập OIDC thật.

```python
from dataclasses import dataclass
from typing import Protocol


class ConsentDeclined(Exception):
    pass


class AccountUnavailable(Exception):
    pass


@dataclass(frozen=True)
class ExternalIdentity:
    issuer: str
    subject: str
    display_name: str


class IdentityProviderPort(Protocol):
    def authenticate(self, *, consent: bool) -> ExternalIdentity:
        raise NotImplementedError


class InProcessProviderDouble:
    """Chi dung cho bai hoc; khong phai bo xac minh OIDC."""

    def authenticate(self, *, consent: bool) -> ExternalIdentity:
        if not consent:
            raise ConsentDeclined("Nguoi dung khong chap thuan")
        return ExternalIdentity(
            issuer="issuer-fixture",
            subject="subject-demo-007",
            display_name="An mo phong",
        )


@dataclass(frozen=True)
class LocalAccount:
    user_id: str
    active: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class Document:
    document_id: int
    assigned_user_id: str


class LoginService:
    def __init__(
        self,
        provider: IdentityProviderPort,
        accounts: dict[tuple[str, str], LocalAccount],
    ) -> None:
        self.provider = provider
        self.accounts = accounts

    def sign_in(self, *, consent: bool) -> LocalAccount:
        identity = self.provider.authenticate(consent=consent)
        account = self.accounts.get((identity.issuer, identity.subject))
        if account is None or not account.active:
            raise AccountUnavailable("Tai khoan chua duoc phep su dung")
        return account


def can_read(account: LocalAccount, document: Document) -> bool:
    return (
        account.active
        and "documents:read" in account.permissions
        and document.assigned_user_id == account.user_id
    )


accounts = {
    ("issuer-fixture", "subject-demo-007"): LocalAccount(
        user_id="user-demo-007",
        active=True,
        permissions=frozenset({"documents:read"}),
    )
}
service = LoginService(InProcessProviderDouble(), accounts)

account = service.sign_in(consent=True)
print(account.user_id)
print(can_read(account, Document(17, "user-demo-007")))
print(can_read(account, Document(18, "user-demo-008")))

try:
    service.sign_in(consent=False)
except ConsentDeclined:
    print("Khong tao phien")
```

Kết quả dự kiến:

```text
user-demo-007
True
False
Khong tao phien
```

### Phân tích lựa chọn thiết kế

1. **Tách adapter bằng `IdentityProviderPort`:** `LoginService` chỉ cần kết quả danh tính tại ranh giới đã xác định. Nhờ đó bài tập dùng đối tượng cố định trong tiến trình mà không trộn một nhà cung cấp tự viết vào logic tài khoản.
2. **Tra cặp `(issuer, subject)`:** cùng tên hiển thị không dẫn đến cùng tài khoản. Bảng liên kết nội bộ quyết định quyền tham gia, còn `display_name` chỉ phục vụ trình bày.
3. **Tách `sign_in` khỏi `can_read`:** đăng nhập trả tài khoản đang hoạt động; đọc tài liệu còn cần quyền đọc và quan hệ được giao. Hai dòng `True` và `False` minh họa cùng một tài khoản nhưng hai quyết định tài nguyên khác nhau.
4. **Dừng rõ ở ngoại lệ:** từ chối chấp thuận làm `ConsentDeclined` kết thúc lượt mô phỏng; tài khoản chưa liên kết hoặc bị vô hiệu hóa làm `AccountUnavailable` dừng đăng nhập. Không có nhánh tự tạo tài khoản, tự gán quyền hoặc tiếp tục bằng dữ liệu cũ.

Trong ứng dụng thật, không đưa `InProcessProviderDouble` vào đường xử lý đăng nhập. Adapter production phải nhận kết quả thành công từ tích hợp OIDC đã hoàn tất toàn bộ kiểm tra của thư viện, rồi mới tạo `ExternalIdentity`. Không tạo đối tượng này từ JSON callback hoặc tham số do trình duyệt cung cấp. Cờ `consent` của bài tập chỉ mô hình hóa lựa chọn hợp lệ trong dữ liệu học tập; nó không phải tham số dùng để tự xác nhận sự chấp thuận với nhà cung cấp thật.

`LocalAccount.permissions` trong ví dụ đến từ cơ sở dữ liệu ứng dụng, không phải scope trong ID token. `can_read` là quy tắc nghiệp vụ đơn giản cho tài liệu được giao; đây không phải bộ kiểm tra access token. Ví dụ cũng chưa tạo phiên web. Lớp phiên chỉ được gọi sau khi `sign_in` thành công trong thiết kế ứng dụng tương ứng.

### Điều có thể và không thể kết luận từ bài tập

Có thể kiểm tra bằng những trường hợp dữ liệu bình thường sau:

| Trường hợp học tập | Kết quả mong đợi |
|---|---|
| An đồng ý, tài khoản đã liên kết và còn hoạt động | Trả tài khoản nội bộ đã biết |
| An từ chối | Không trả tài khoản, không tạo phiên |
| Quản trị viên chưa phê duyệt liên kết tài khoản | Báo tài khoản chưa được phép |
| Tài khoản bị vô hiệu hóa trong dữ liệu nội bộ | Không hoàn thành đăng nhập |
| Tài liệu được giao cho tài khoản khác | Không có quyền đọc |

Các trường hợp này không chứng minh thư viện xác minh chữ ký, PKCE hay callback đúng. Chúng chỉ kiểm tra phần quyết định của ứng dụng trên dữ liệu tổng hợp. Kiểm tra giao thức cần một kế hoạch tích hợp riêng, môi trường được phép và thư viện chuẩn; không biến ví dụ thành nhà cung cấp danh tính tự viết.

## 6. Liên kết tài khoản, phiên và tác vụ nền

### Liên kết tài khoản phải là quyết định rõ ràng

Ứng dụng quản lý tài liệu có thể áp dụng quy trình phê duyệt trước: người quản trị nội bộ tạo liên kết `(issuer, subject)` với một tài khoản ứng dụng. Khi có danh tính chưa được liên kết, hệ thống chỉ báo chưa được phép, không tự cấp vai trò dựa trên tên hoặc email.

Nếu sản phẩm cần người dùng tự liên kết thêm nhà cung cấp, thiết kế thành thao tác riêng với phiên hiện có và xác nhận phù hợp. Không tự gộp hai tài khoản chỉ vì trùng email. Trong cơ sở dữ liệu, đặt ràng buộc duy nhất cho cặp định danh ngoài và kiểm tra xung đột trong transaction để hai callback đồng thời không tạo hai liên kết khác nhau.

### Phiên web khác vòng đời token

Sau đăng nhập hợp lệ, xoay mã phiên và chỉ lưu khóa tài khoản nội bộ cùng dữ liệu tối thiểu. Cookie phiên cần các thuộc tính bảo vệ phù hợp, trong đó có `Secure`, `HttpOnly` và chính sách `SameSite` tương thích cách callback hoạt động. Endpoint thay đổi dữ liệu bằng cookie vẫn cần bảo vệ CSRF; CORS không thay thế cơ chế đó.

Đăng xuất ứng dụng trước hết phải hủy phiên nội bộ. Kết thúc phiên ở nhà cung cấp và thu hồi quyền truy cập API là các thao tác riêng, tùy tính năng hỗ trợ. Không thông báo “đã đăng xuất ở mọi nơi” nếu chỉ xóa một cookie.

### Worker không nên nhận cả phiên của trình duyệt

Với tác vụ tổng hợp không đại diện người dùng, dùng danh tính dịch vụ và cấp đúng quyền cho worker. Payload hàng đợi chỉ cần ID công việc, dữ liệu tham chiếu và ngữ cảnh nghiệp vụ cần thiết, không cần kèm cookie hoặc toàn bộ token response.

Nếu tác vụ thật sự phải hành động thay người dùng sau khi họ rời web, đó là một thiết kế ủy quyền dài hạn riêng. Cần nêu rõ mục đích, quyền được đồng ý, nơi lưu token và cách người dùng ngừng quyền. Không mặc định mọi lần đăng nhập đều xin quyền hoạt động ngoại tuyến.

Với refresh token, áp dụng cơ chế bảo vệ được nhà cung cấp hỗ trợ như rotation hoặc ràng buộc với bên gửi theo chính sách. Việc đổi token đồng thời cần được điều phối theo từng authorization grant và cập nhật lưu trữ nhất quán. Khi quyền đã hết hiệu lực, dừng tác vụ cần quyền đó, không lặp xin token vô hạn. [RFC 9700, mục 4.14](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14)

## 7. Từ mã ứng dụng đến bản phát hành WSGI hoặc ASGI

Một tích hợp đúng trên máy phát triển vẫn có thể thất bại khi triển khai nhiều worker. Trước phát hành, kiểm tra các ranh giới vận hành sau:

| Ranh giới | Câu hỏi cần trả lời |
|---|---|
| Reverse proxy | Ứng dụng có biết đúng scheme và host công khai từ proxy được tin cậy không? |
| Kho phiên | Callback ở worker khác có tìm thấy giao dịch đang chờ không? |
| Khóa và bí mật | Cấu hình có tách môi trường, có xoay vòng và giới hạn người được đọc không? |
| Phụ thuộc | Phiên bản thư viện và phụ thuộc được khóa, có quy trình cập nhật không? |
| ASGI | I/O mạng của adapter có phù hợp mô hình async, có timeout và giới hạn kết nối không? |
| Dữ liệu tài khoản | Khóa duy nhất, transaction và trạng thái vô hiệu hóa có được áp dụng nhất quán không? |
| Khả năng quan sát | Có đo được tỷ lệ thành công và nhóm lỗi mà không thu thập token không? |

Log nên chứa mã tương quan của ứng dụng, giai đoạn thất bại và tên nhóm lỗi đã làm sạch. Không log toàn bộ callback query, header Authorization, cookie, code, verifier hoặc token response. Với lỗi gửi tới người dùng, nêu cách tiếp tục như “Bắt đầu đăng nhập lại” thay vì hiển thị chi tiết cấu hình hoặc dữ liệu từ nhà cung cấp.

Khi lỗi xảy ra, chẩn đoán theo giai đoạn:

- Không bắt đầu được đăng nhập: kiểm tra cấu hình client và kho phiên.
- Người dùng đã hoàn tất nhưng callback không tìm thấy giao dịch: kiểm tra cookie, thời hạn, cơ chế chia sẻ kho và tuyến proxy.
- Thư viện không xác minh được kết quả: kiểm tra issuer, audience, cấu hình metadata và đồng hồ hệ thống theo tài liệu thư viện; không tắt xác minh để tiếp tục.
- Đã đăng nhập nhưng thao tác bị từ chối: kiểm tra tài khoản nội bộ và quy tắc tài nguyên, không tự tăng scope hoặc vai trò.

Khi nhà cung cấp không sẵn sàng, không tạo phiên mới dựa trên một phản hồi chưa được xác minh. Phiên nội bộ đang tồn tại có được tiếp tục hay không phải theo chính sách thời hạn và mức rủi ro đã thiết kế, không theo một đường xử lý lỗi ngầm cấp quyền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Web gửi ID token để gọi API tài liệu. | Nhầm kết quả đăng nhập với quyền truy cập; API nhận loại bằng chứng không đúng hợp đồng. | Client dùng access token dành cho API; cấu hình bộ xác minh API theo hợp đồng riêng. ID token chỉ được tích hợp OIDC của client xử lý cho đăng nhập. |
| Hai lần đăng nhập cùng email được tự gộp thành một tài khoản. | Email không phải khóa danh tính toàn cục và có thể đổi; liên kết có thể trỏ nhầm người. | Đặt khóa duy nhất trên `(issuer, subject)`; liên kết bổ sung đi qua quy trình xác nhận đã duyệt, không qua phép so sánh email. |
| Người đã đăng nhập xem được mọi tài liệu chỉ vì có `documents:read`. | Scope bị coi như quyền trên mọi đối tượng; bỏ sót tổ chức và quan hệ được giao. | Sau xác minh token, tra tài nguyên và kiểm tra chủ thể, trạng thái tài khoản, tổ chức cùng quyền hành động tại lớp nghiệp vụ. |
| Callback lúc thành công, lúc báo không có giao dịch khi tăng số worker. | Giao dịch chỉ ở dictionary của một process; worker khác không tìm thấy trạng thái. | Dùng kho chia sẻ phù hợp thư viện, thời hạn rõ ràng và thao tác tiêu thụ nhất quán; rà soát cookie cùng tuyến proxy. |
| Đóng gói CLI kèm một secret dùng chung rồi coi đó là bí mật riêng. | Native/public client không bảo vệ được bí mật nằm trong bản phân phối. | Đăng ký đúng loại public client, dùng Authorization Code với PKCE và trình duyệt hệ thống; không yêu cầu người dùng nhập mật khẩu nhà cung cấp vào CLI. |
| Nhánh lỗi vẫn tạo phiên, hoặc ghi toàn bộ callback để chẩn đoán. | Xử lý lỗi không dừng ở ranh giới xác minh; log có thể lưu dữ liệu nhạy cảm. | Chỉ tạo phiên sau xác minh và tra tài khoản thành công; kết thúc giao dịch lỗi, log mã tương quan và nhóm lỗi đã làm sạch, không log code, verifier, cookie hay token. |

## Bài thực hành

Các bài độc lập, chỉ dùng thiết kế hoặc dữ liệu tổng hợp trong tiến trình. Không kết nối nhà cung cấp, tạo token, khóa ký hoặc nhập thông tin đăng nhập.

### Bài 1. Ghép giá trị với bên nhận

Một web backend có bốn nhu cầu: nhận kết quả danh tính sau xác minh OIDC, gọi API tài liệu đã được cấp quyền, xin access token mới khi được phép và duy trì đăng nhập của trình duyệt tại ứng dụng. Đầu vào là bốn loại giá trị: ID token, access token, refresh token và mã phiên nội bộ.

Lập bảng bốn dòng, mỗi dòng có nhu cầu, loại giá trị và bên nhận. Nêu một lý do không thể thay tất cả bằng một chuỗi duy nhất. Chỉ phân loại khái niệm, không tạo giá trị mẫu.

### Bài 2. Xử lý ba kết quả đăng nhập bình thường

Xét ba ca độc lập với `LoginService` của sản phẩm mẫu, mỗi ca bắt đầu lại từ bảng liên kết gốc:

| Ca | Lựa chọn của An | Trạng thái tài khoản đã liên kết |
|---|---|---|
| A | `consent=True` | `active=True` |
| B | `consent=False` | `active=True` |
| C | `consent=True` | Quản trị viên đặt `active=False` |

Viết bảng đầu ra gồm đối tượng trả về hoặc ngoại lệ, và có được chuyển sang bước tạo phiên mới hay không. Giải thích lớp nào ra quyết định trong từng ca. Không bổ sung callback hay xử lý giao thức vào mô hình.

### Bài 3. Thêm ranh giới tổ chức cho quyền đọc

Cho tài khoản nội bộ có các thuộc tính `user_id`, `tenant_id`, `active`, `permissions`; tài liệu có `assigned_user_id`, `tenant_id`. Chính sách yêu cầu đồng thời tài khoản hoạt động, có `documents:read`, cùng tổ chức và đúng người được giao. Mọi dữ liệu dưới đây là dữ liệu nghiệp vụ tổng hợp, không phải claims đưa vào bộ xác minh token.

Tài khoản `user-demo-007` thuộc `tenant-demo-A`, đang hoạt động và chỉ có quyền đọc. Có ba tài liệu độc lập: D1 cùng tổ chức và cùng người được giao; D2 thuộc `tenant-demo-B` nhưng có cùng chuỗi người được giao; D3 cùng tổ chức nhưng giao cho `user-demo-008`.

Viết biểu thức hoặc hàm quyết định quyền đọc; lập bảng kết quả cho D1, D2, D3 và trường hợp tài khoản bị vô hiệu hóa khi đọc D1. Nêu nguồn dữ liệu tin cậy để kiểm tra tổ chức.

### Bài 4. Thiết kế tích hợp cho bốn thành phần

Cho hệ thống giả định ở đầu bài, với các điều kiện sau:

- An chỉ được đọc tài liệu được giao; không có quyền chỉnh sửa.
- Web backend giữ phiên trình duyệt và có thể gọi API tài liệu.
- Một CLI dành cho người dùng cần đăng nhập tương tác.
- Worker chỉ tạo thống kê tổng hợp theo quyền dịch vụ được phê duyệt.
- Một người dùng mới có cùng tên hiển thị với An nhưng chưa có liên kết tài khoản nội bộ.

Lập bảng vai trò cho bốn thành phần web, API, CLI và worker; chỉ ra loại chủ thể chúng đại diện và mô hình tích hợp phù hợp. Mô tả nơi lưu phiên, nơi kiểm tra access token và nơi kiểm tra tài liệu được giao. Sau đó giải thích ứng dụng phải làm gì khi người dùng mới chưa được liên kết và khi An từ chối chấp thuận. Đầu ra là bảng kiến trúc cùng hai quyết định xử lý ngoại lệ, không phải một kết nối đến hệ thống thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Nhu cầu | Giá trị | Bên nhận đúng |
|---|---|---|
| Nhận kết quả danh tính | ID token | Tích hợp OIDC của client xác minh theo cấu hình |
| Gọi API tài liệu | Access token | Resource server của API tài liệu |
| Xin access token mới | Refresh token | Authorization server đã cấp quyền |
| Duy trì phiên trình duyệt | Mã phiên nội bộ | Web backend tra kho phiên của ứng dụng |

Mỗi giá trị có mục đích, đối tượng nhận và vòng đời khác nhau. Hình thức đều là chuỗi không tạo ra quyền dùng thay nhau.

**Bài 2.**

| Ca | Kết quả | Chuyển sang tạo phiên mới? | Lý do |
|---|---|---|---|
| A | `LocalAccount` của `user-demo-007` | Có thể, ở lớp phiên bên ngoài ví dụ | Provider mô phỏng trả danh tính và lớp tài khoản chấp nhận liên kết đang hoạt động. |
| B | `ConsentDeclined` | Không | Provider mô phỏng dừng khi An từ chối; `LoginService` không đi tiếp tới kết quả tài khoản. |
| C | `AccountUnavailable` | Không | Danh tính mô phỏng vẫn trả về nhưng lớp tài khoản từ chối tài khoản bị vô hiệu hóa. |

Mã mẫu không có lớp tạo phiên. “Có thể” ở A là điều kiện để lớp phiên của thiết kế ứng dụng tiếp tục, không phải tuyên bố mã mẫu đã phát cookie.

**Bài 3.** Biểu thức chính sách có thể viết thành hàm sau, với `account` và `document` là các bản ghi nghiệp vụ có đúng thuộc tính đề bài:

```python
def can_read_in_tenant(account, document) -> bool:
    return (
        account.active
        and "documents:read" in account.permissions
        and account.tenant_id == document.tenant_id
        and account.user_id == document.assigned_user_id
    )
```

| Trường hợp | Kết quả | Lý do |
|---|---|---|
| D1, tài khoản hoạt động | `True` | Đủ bốn điều kiện. |
| D2 | `False` | Khác tổ chức dù cùng chuỗi người được giao. |
| D3 | `False` | Cùng tổ chức nhưng không được giao. |
| D1, tài khoản bị vô hiệu hóa | `False` | Điều kiện hoạt động không đạt. |

Tổ chức và quan hệ được giao phải được đọc từ kho nghiệp vụ đã được ứng dụng kiểm soát, không lấy quyết định quyền từ tên hiển thị hay một trường tùy ý trong yêu cầu. Kiểm tra này bổ sung cho, không thay thế, xác minh access token tại API.

**Bài 4.**

| Thành phần | Vai trò, chủ thể và mô hình |
|---|---|
| Web | Client OIDC phía máy chủ, đăng nhập người dùng bằng code flow với PKCE; giữ phiên nội bộ phía backend. |
| API | Resource server, nhận principal người dùng hoặc dịch vụ theo hợp đồng đã cấu hình; xác minh access token rồi áp dụng chính sách tài nguyên. |
| CLI | Public/native client đại diện người dùng, dùng luồng tương tác phù hợp với PKCE và trình duyệt hệ thống. |
| Worker | Confidential client đại diện dịch vụ; Client Credentials nếu authorization server và chính sách hỗ trợ. |

- Web chỉ tạo phiên nội bộ sau xác minh và tra tài khoản. Token gọi API, nếu cần, ở phía backend theo thiết kế BFF; kho phiên/giao dịch phải dùng được giữa các process triển khai.
- API xác minh access token trước, kiểm tra tài liệu được giao sau. Đăng nhập không biến quyền đọc thành quyền sửa.
- CLI không giữ secret dùng chung như bí mật riêng. Worker không tự nhận danh tính An và quyền dịch vụ không phụ thuộc phiên trình duyệt của An.
- Cùng tên hiển thị không tạo liên kết tài khoản. Tài khoản chưa liên kết đi vào quy trình phê duyệt đã định, chưa được tạo phiên sử dụng ứng dụng.
- Từ chối chấp thuận kết thúc lần đăng nhập đang chờ, không tạo phiên mới và không tự lặp để ép người dùng tiếp tục.

</details>

## Câu hỏi tự kiểm tra

1. OAuth 2.0 và OIDC trả lời hai câu hỏi khác nhau nào trong ứng dụng tài liệu?
2. Vì sao việc giải mã được một JWT chưa đủ để ứng dụng chấp nhận kết quả đăng nhập hoặc quyền gọi API?
3. Vì sao cặp `(issuer, subject)` phù hợp để liên kết tài khoản hơn email hoặc tên hiển thị?
4. `state`, `nonce` và PKCE liên hệ những phần nào của một giao dịch? Chúng có thay thế kiểm tra quyền tài liệu không?
5. Vì sao một dictionary lưu giao dịch đăng nhập có thể chạy ổn ở một process nhưng không phù hợp với bản phát hành nhiều worker?
6. Xóa phiên nội bộ có đồng nghĩa đã thu hồi quyền API và đăng xuất khỏi nhà cung cấp không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **OAuth 2.0 tổ chức cấp quyền truy cập; OIDC bổ sung kết quả xác thực danh tính cho client.** Ứng dụng vẫn phải quyết định tài khoản nội bộ nào được dùng và người đó được xem tài liệu nào.
2. **Giải mã chỉ đọc nội dung, không xác nhận giá trị đáng tin cậy hoặc đúng mục đích.** Thư viện còn phải xác minh theo loại token và hợp đồng, gồm chữ ký, issuer, audience, thời gian cùng các yêu cầu giao dịch áp dụng; ID token không vì là JWT mà trở thành access token.
3. **Subject có ý nghĩa trong phạm vi issuer nên cần cả cặp để định danh.** Email có thể thay đổi hoặc trùng giữa các hệ; tên hiển thị không có cam kết duy nhất. Bảng liên kết đã phê duyệt mới nối danh tính ngoài với tài khoản nội bộ.
4. **`state` gắn phản hồi với lượt đăng nhập trong ngữ cảnh trình duyệt, `nonce` gắn kết quả OIDC với yêu cầu, PKCE gắn yêu cầu code với bước đổi code.** Chúng bảo vệ các quan hệ giao thức, không xác định ai được đọc tài liệu số 17; quyền đó thuộc lớp nghiệp vụ.
5. **Bộ nhớ dictionary chỉ thuộc một process.** Callback có thể đến worker khác hoặc dữ liệu mất khi process khởi động lại; cần kho giao dịch phù hợp thư viện, thời hạn và cơ chế tiêu thụ nhất quán giữa các worker.
6. **Không.** Hủy phiên ứng dụng, kết thúc phiên nhà cung cấp và thu hồi quyền/token là những thao tác riêng. Giao diện chỉ nên thông báo phạm vi đăng xuất đã thực sự hoàn tất.

</details>

## Checklist trước khi xuất bản

- [ ] Đã ghi rõ vai trò web, API, CLI và worker, cùng chủ thể người dùng hoặc dịch vụ của từng tương tác.
- [ ] Đã chọn loại client theo khả năng bảo vệ bí mật; không có secret dùng chung trong CLI hoặc mã trình duyệt.
- [ ] Tích hợp mới dùng thư viện được duy trì, phiên bản đã khóa, code flow với PKCE phù hợp và redirect URI đăng ký chính xác.
- [ ] Issuer, audience, nguồn khóa và quy tắc loại token được cấu hình theo hợp đồng; không có nhánh tắt xác minh khi xảy ra lỗi.
- [ ] Lượt đăng nhập bị từ chối, hết hạn hoặc lỗi đều kết thúc mà không tạo phiên mới hay dùng lại dữ liệu cũ.
- [ ] Liên kết `(issuer, subject)` có ràng buộc duy nhất; tài khoản chưa liên kết hoặc bị vô hiệu hóa không được đăng nhập vào ứng dụng.
- [ ] Sau xác minh, API vẫn kiểm tra quyền hành động, tổ chức và quan hệ tài nguyên; đã có ca cho phép và từ chối bằng dữ liệu tổng hợp.
- [ ] Kho giao dịch và kho phiên hoạt động giữa các worker; mã phiên được xoay sau đăng nhập và cookie có chính sách bảo vệ phù hợp.
- [ ] Token và bí mật không nằm trong URL, cookie đọc được, log hoặc payload hàng đợi; log chỉ giữ mã tương quan và nhóm lỗi đã làm sạch.
- [ ] Worker có quyền dịch vụ tối thiểu; tác vụ cần ủy quyền người dùng dài hạn có mục đích, chấp thuận và cách ngừng quyền riêng.
- [ ] Giao diện đăng xuất chỉ tuyên bố những phiên hoặc quyền đã thực sự được kết thúc; không hứa thu hồi ở mọi nơi chỉ vì xóa cookie.
- [ ] Provider mô phỏng chỉ có trong bài học hoặc kiểm thử logic nội bộ, không được dùng thay adapter OIDC production; ví dụ không tạo chứng cứ xác thực thật.

## Tổng kết

Điểm cốt lõi của tích hợp không phải “nhận được một chuỗi token”. Đó là chọn đúng vai trò, nhờ thư viện thực hiện đúng giao thức, rồi áp dụng chính sách tài khoản và tài nguyên của ứng dụng ở đúng ranh giới.

## Tài liệu tham khảo

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): Tra vai trò ID token, quy tắc xác minh tại mục 3.1.3.7 và định danh ổn định bằng issuer cùng subject tại mục 5.7.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): Tra các vai trò giao thức, phân loại public/confidential client và phạm vi áp dụng Client Credentials; đọc cùng các cập nhật bảo mật của RFC 9700.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): Tra lựa chọn luồng cho thiết kế mới, bảo vệ redirect URI và chính sách bảo vệ refresh token.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636.html): Tra quan hệ verifier/challenge và các bước PKCE, đặc biệt phương thức `S256`.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html): Tra mô hình public client, trình duyệt ngoài ứng dụng và lựa chọn nhận phản hồi cho CLI/native app.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Tra truyền bearer token tới resource server bằng Authorization header và quy tắc phản hồi lỗi API.
