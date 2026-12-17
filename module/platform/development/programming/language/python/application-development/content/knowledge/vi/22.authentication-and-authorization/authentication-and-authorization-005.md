# Xác minh token, thời hạn hiệu lực và quản lý khóa

> **Trọng tâm bài học:** Xác minh token bằng khóa, issuer, audience và chính sách thời gian đã được cấu hình tin cậy trước khi tạo danh tính nội bộ. **Nguyên tắc cốt lõi:** Chữ ký đúng không thay thế kiểm tra mục đích, thời hạn hay phân quyền; xoay vòng khóa định kỳ phải giữ cửa sổ chuyển tiếp đã được tính toán và xác nhận trên mọi worker.

## Mục tiêu học tập

- Phân biệt đọc claims với xác minh token, xác thực danh tính với phân quyền tài nguyên.
- Thiết lập hợp đồng kiểm tra `iss`, `aud`, thuật toán, khóa, mục đích và cấu trúc claims của access token.
- Tính tuổi thọ phát hành, khoảng chấp nhận thời gian và mốc gỡ khóa cũ theo các giả định cho trước.
- Tích hợp bộ xác minh dùng thư viện vào ứng dụng Python mà không tự viết thuật toán chữ ký hoặc tải khóa theo dữ liệu token.
- Thiết kế kiểm thử cục bộ cho token hợp lệ, hết hạn, chưa đến hạn và hai snapshot xoay vòng khóa.
- Chẩn đoán lỗi đồng hồ, phân phối khóa và trạng thái tài khoản mà không ghi token hoặc vật liệu bí mật vào log.

Một dịch vụ Python nhận được chuỗi token chưa thể coi người gửi là người dùng đã xác thực. Ứng dụng cần xác định token do bên nào phát hành, dành cho dịch vụ nào, được xác minh bằng khóa nào và còn được sử dụng tại thời điểm hiện tại hay không. Sau đó, ứng dụng mới quyết định danh tính đó có quyền thực hiện thao tác cụ thể trên dữ liệu hay không.

Bài học thuộc chương **Xác thực và phân quyền**, tập trung vào phần tiếp nhận token của ứng dụng Python: thiết lập hợp đồng xác minh, dùng thư viện chuẩn, kiểm soát thời gian và thay khóa mà không làm gián đoạn các token còn hiệu lực. Các nguyên tắc áp dụng cho API chạy trên WSGI hoặc ASGI, công cụ dòng lệnh gọi API và các tác vụ nền có sử dụng danh tính dịch vụ.

Ví dụ xuyên suốt là một dịch vụ báo cáo giả định. Toàn bộ mã kiểm thử chỉ tạo khóa tạm và token hợp lệ theo quy trình phát hành của bộ kiểm thử trong cùng tiến trình. Không có địa chỉ dịch vụ thật, tài khoản thật hoặc vật liệu khóa được nhúng sẵn.

## 1. Xác định hợp đồng tin cậy trước khi viết mã

### Token có chữ ký và token tham chiếu

Với token tham chiếu, còn gọi là opaque token, ứng dụng tra cứu trạng thái trong kho phiên hoặc thông qua cơ chế xác minh chính thức của bên phát hành. Với JWT có chữ ký, ứng dụng có thể xác minh cục bộ bằng khóa đã được cấu hình tin cậy. JWT có chữ ký không mặc nhiên giữ bí mật nội dung; vì thế không đặt mật khẩu, khóa riêng hoặc dữ liệu nhạy cảm không cần thiết trong claims. Các khái niệm JWT, claims và biểu diễn thời gian được định nghĩa trong [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html).

Lựa chọn nào cũng cần quy tắc về hết hạn và thu hồi. Token tự chứa giảm số lần tra cứu nhưng trạng thái tài khoản hoặc quyền có thể thay đổi sau lúc phát hành. Token tham chiếu cần kho trạng thái sẵn sàng. Không nên đổi định dạng token chỉ để tránh xác định các quy tắc này.

### Một cấu hình cụ thể cho dịch vụ báo cáo

Trong bài học, nhóm phát hành và nhóm vận hành dịch vụ thống nhất cấu hình sau. Đây là chính sách minh họa, không phải thời lượng bắt buộc cho mọi hệ thống.

| Thành phần | Giá trị hoặc yêu cầu trong ví dụ | Nơi quyết định |
| --- | --- | --- |
| Bên phát hành `iss` | `training-issuer` | Cấu hình ứng dụng |
| Bên nhận `aud` | `training-report-api` | Cấu hình ứng dụng |
| Thuật toán | Chỉ `RS256` | Cấu hình ứng dụng |
| Khóa xác minh | Khóa công khai đã được nạp từ nguồn tin cậy | Quy trình triển khai |
| `kid` | Mã nhận diện một khóa trong tập khóa tin cậy | Hợp đồng phát hành và phân phối khóa |
| `sub` | Chuỗi định danh chủ thể không rỗng | Bên phát hành, ứng dụng kiểm tra cấu trúc |
| `iat`, `nbf`, `exp` | Bắt buộc; số nguyên giây UTC theo chính sách của ví dụ | Hợp đồng token |
| Tuổi thọ phát hành tối đa | `exp - iat <= 900` giây | Chính sách dịch vụ |
| Sai lệch thời gian cho phép | 10 giây | Cấu hình vận hành có theo dõi |
| Loại token | Claim riêng `token_use` bằng `access` | Hợp đồng của ví dụ |
| Phạm vi quyền | Claim riêng `scope`, chuỗi phân tách bằng dấu cách | Hợp đồng của ví dụ |

`token_use` là quy ước riêng trong bài, không phải claim mà mọi nhà cung cấp đều phát hành. Khi tích hợp nhà cung cấp danh tính, dùng đúng profile access token và bộ xác minh do nhà cung cấp hoặc framework hỗ trợ; không áp thêm claim tự nghĩ ra rồi kỳ vọng nhà cung cấp đáp ứng.

Tập thuật toán, bên phát hành, bên nhận và nguồn khóa phải được quyết định ngoài token. Khóa phải gắn với đúng bên phát hành; các loại token khác nhau cần quy tắc tiếp nhận phân biệt rõ ràng. Đây là các yêu cầu cốt lõi của [RFC 8725, mục 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Không dùng ID token thay cho access token của API. Nếu cùng một hệ thống có token đặt lại mật khẩu, xác minh email và truy cập API, mỗi loại cần bộ kiểm tra mục đích riêng. Một chữ ký đúng chỉ là một phần của điều kiện chấp nhận.

## 2. Đường đi của một lần xác minh

Có thể tổ chức trách nhiệm thành chuỗi sau:

```mermaid
flowchart TD
    A["Chuỗi token nhận vào"] --> B["Giới hạn kích thước và định dạng"]
    B --> C["Tra kid trong snapshot khóa tin cậy"]
    C --> D["Thư viện xác minh chữ ký, issuer, audience và thời gian"]
    D --> E["Kiểm tra hợp đồng claims của ứng dụng"]
    E --> F["Tạo Principal"]
    F --> G["Kiểm tra tài khoản, tenant, scope và tài nguyên"]
    G -->|"Đủ quyền"| H["Thực hiện nghiệp vụ"]
    G -->|"Không đủ quyền"| I["Từ chối theo chính sách phân quyền"]
    B -->|"Đầu vào không đạt"| J["Không tạo danh tính xác thực"]
    C -->|"Không có khóa phù hợp"| J
    D -->|"Xác minh không đạt"| J
    E -->|"Hợp đồng không đạt"| J
```

### Chọn khóa không đồng nghĩa với tin cậy header

Ứng dụng có thể cần đọc `kid` trước khi xác minh để biết dùng khóa nào. Tại thời điểm đó, header vẫn là dữ liệu chưa xác thực. `kid` chỉ được dùng làm khóa tra cứu trong một bảng đã cấu hình, không phải đường dẫn file, địa chỉ tải khóa hoặc chỉ thị thực thi.

Trong một hệ thống nhiều issuer, mỗi issuer có tập khóa và chính sách riêng. Có thể dùng thông tin chưa xác minh để định tuyến vào một tập cấu hình cho phép sẵn, nhưng bộ xác minh cuối cùng vẫn phải kiểm tra issuer chính xác với tập khóa tương ứng. Không tự bổ sung một issuer mới từ nội dung token. [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.8) yêu cầu xác nhận mối liên hệ giữa issuer và khóa dùng để xác minh.

### Tách xác thực khỏi phân quyền

Kết quả của bước xác minh nên là một đối tượng nhỏ như `Principal(subject, scopes)`, không phải một từ điển claims được truyền tùy ý khắp hệ thống. Tầng nghiệp vụ dùng `subject` để tra cứu tài khoản bằng truy vấn có tham số hoặc ORM, kiểm tra tài khoản còn hoạt động và đối chiếu quyền trên báo cáo đang yêu cầu.

Ví dụ, `reports:read` cho biết một phạm vi truy cập được cấp trong hợp đồng của dịch vụ. Nó không tự chứng minh người dùng được xem báo cáo của mọi tổ chức. Kiểm tra tenant và quyền sở hữu tài nguyên vẫn diễn ra ở tầng phân quyền. Một tài khoản vừa bị khóa có thể cần bị từ chối dù token vẫn còn thời hạn.

Với API Bearer thông thường, thiếu hoặc không xác minh được thông tin xác thực dẫn đến phản hồi 401; danh tính hợp lệ nhưng thiếu quyền dẫn đến 403 theo hợp đồng HTTP của API. Công cụ dòng lệnh nên phân biệt thông báo cần đăng nhập lại với thông báo thiếu quyền, nhưng không in token hoặc khóa ra terminal.

## 3. Hiểu thời gian trước khi chọn thời hạn

### Ba mốc có ý nghĩa khác nhau

- `iat`: thời điểm phát hành. Đây không phải thời điểm hết hạn và không tự thay thế `nbf`.
- `nbf`: thời điểm sớm nhất token được tiếp nhận.
- `exp`: từ thời điểm này token không còn được tiếp nhận nếu không xét dung sai.

Các mốc dùng NumericDate, tính theo giây từ Unix epoch, không phải mili giây. Khi không có dung sai, điều kiện thời gian là `nbf <= now < exp`. RFC cho phép NumericDate không nguyên; ví dụ trong bài chủ động dùng số nguyên để hợp đồng đơn giản và nhất quán. Xem [RFC 7519, mục 2 và 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Giả sử token có `iat = nbf = 1000`, `exp = 1600` và bỏ qua các điều kiện khác:

| `now` | Kết quả khi dung sai bằng 0 | Lý do |
| --- | --- | --- |
| 999 | Từ chối | Chưa đến `nbf` |
| 1000 | Chấp nhận về mặt thời gian | Đã đến `nbf` |
| 1599 | Chấp nhận về mặt thời gian | Chưa đến `exp` |
| 1600 | Từ chối | Đã đến `exp` |

Đây là bảng giải thích ngữ nghĩa, không phải đề nghị tự viết lại bộ kiểm tra thời gian của thư viện.

### Dung sai là ngân sách vận hành

Máy phát hành và máy xác minh có thể chênh lệch đồng hồ nhỏ. Tham số `leeway` của PyJWT hỗ trợ dung sai khi kiểm tra thời gian. Nếu đặt 10 giây, cần tính phần dung sai đó vào khoảng chấp nhận thực tế thay vì chỉ nhìn `exp - iat`. Thư viện cũng có các lỗi chuyên biệt cho token hết hạn hoặc chưa đến hạn; xem [hướng dẫn thời gian của PyJWT](https://pyjwt.readthedocs.io/en/stable/usage.html#expiration-time-claim-exp).

Không tăng dung sai chỉ vì xuất hiện nhiều lỗi hết hạn. Trước hết kiểm tra đồng bộ giờ, đơn vị timestamp, độ trễ hàng đợi và cách client làm mới thông tin xác thực. Chọn UTC có timezone khi tạo thời gian bằng Python, chẳng hạn `datetime.now(timezone.utc)`, rồi chuyển sang timestamp khi phát hành.

`exp - iat` là tuổi thọ đã phát hành. `exp - now` là thời gian còn lại. Hai đại lượng phục vụ quyết định khác nhau: giới hạn tuổi thọ ngăn bên phát hành vô tình cấp token quá dài; thời gian còn lại giúp client quyết định có cần làm mới trước một thao tác dài hay không. Client chỉ dùng giá trị này để cải thiện trải nghiệm; máy chủ vẫn xác minh độc lập.

## 4. Sản phẩm mẫu: xác minh token cho dịch vụ báo cáo

### Kịch bản và đầu ra hoàn chỉnh

Dịch vụ báo cáo giả định tiếp nhận access token của `training-issuer`, dành riêng cho `training-report-api`. Bộ phát hành cục bộ dùng hai khóa tạm `local-old` và `local-new`; subject là `training-user`, scope là `reports:read`, tuổi thọ mẫu là 600 giây, nằm trong giới hạn 900 giây của hợp đồng. Không có giao tiếp mạng hoặc dữ liệu tài khoản thật trong sản phẩm mẫu.

Sản phẩm gồm hai file mã hoàn chỉnh: `token_validation.py` ở mục này và `test_token_validation.py` ở mục 7. Luồng đầu-cuối là fixture phát hành token hợp lệ, ứng dụng chọn public key từ cấu hình, thư viện xác minh, rồi ứng dụng trả `Principal(subject="training-user", scopes=frozenset({"reports:read"}))`. Bộ kiểm thử tiếp tục kiểm tra thời hạn và chuyển snapshot khóa; đầu ra cần đạt là bốn ca kiểm thử thành công, không in chuỗi token. Đây là tiêu chí kỳ vọng khi người học chạy trong môi trường phụ thuộc phù hợp, không phải báo cáo đã thực thi kiểm thử.

### Bộ xác minh

Ví dụ dưới đây dành cho Python có hỗ trợ chú thích kiểu `frozenset[str]`, sử dụng gói **PyJWT** với phụ thuộc mật mã và `cryptography`. Tên gói là PyJWT, tên import là `jwt`. Dự án cần khai báo các phụ thuộc trong cấu hình đóng gói và khóa phiên bản đã được kiểm thử, không cài một gói khác chỉ vì có tên import tương tự.

Trong bài, có thể đặt phần minh họa này trong `token_validation.py`. Nó không có mã gọi mạng, không tự phát hiện issuer và không chứa khóa riêng.

```python
from collections.abc import Mapping
from dataclasses import dataclass

import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey


ISSUER = "training-issuer"
AUDIENCE = "training-report-api"
MAX_LIFETIME_SECONDS = 900
MAX_TOKEN_CHARS = 16_384


class AuthenticationRejected(Exception):
    """Thông tin xác thực không được tiếp nhận."""


@dataclass(frozen=True)
class Principal:
    subject: str
    scopes: frozenset[str]


def verify_access_token(
    raw_token: str,
    trusted_keys: Mapping[str, RSAPublicKey],
    *,
    leeway_seconds: int = 10,
) -> Principal:
    # trusted_keys và leeway_seconds là cấu hình của ứng dụng,
    # không phải tham số do người gọi API lựa chọn.
    if type(leeway_seconds) is not int or not 0 <= leeway_seconds <= 60:
        raise ValueError("invalid_time_policy")

    if not isinstance(raw_token, str) or not raw_token:
        raise AuthenticationRejected("token_required")
    if len(raw_token) > MAX_TOKEN_CHARS:
        raise AuthenticationRejected("token_too_large")

    try:
        # Chỉ dùng header để tra cứu khóa cấu hình sẵn.
        header = jwt.get_unverified_header(raw_token)
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid or len(kid) > 128:
            raise AuthenticationRejected("key_id_required")
        public_key = trusted_keys.get(kid)
        if public_key is None:
            raise AuthenticationRejected("key_not_available")

        claims = jwt.decode(
            raw_token,
            key=public_key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            leeway=leeway_seconds,
            options={
                "require": ["iss", "aud", "sub", "iat", "nbf", "exp"],
            },
        )
    except jwt.InvalidTokenError as exc:
        raise AuthenticationRejected("token_invalid") from exc

    # Hợp đồng ứng dụng bổ sung sau xác minh bằng thư viện.
    # type(...) is int cố ý không nhận bool hoặc chuỗi số.
    if any(type(claims[name]) is not int for name in ("iat", "nbf", "exp")):
        raise AuthenticationRejected("invalid_time_claims")

    issued_at = claims["iat"]
    not_before = claims["nbf"]
    expires_at = claims["exp"]
    if not issued_at <= not_before < expires_at:
        raise AuthenticationRejected("invalid_time_order")
    if not 0 < expires_at - issued_at <= MAX_LIFETIME_SECONDS:
        raise AuthenticationRejected("invalid_lifetime")

    subject = claims["sub"]
    if not isinstance(subject, str) or not subject.strip():
        raise AuthenticationRejected("invalid_subject")
    if claims.get("token_use") != "access":
        raise AuthenticationRejected("invalid_token_purpose")

    scope_text = claims.get("scope")
    if not isinstance(scope_text, str):
        raise AuthenticationRejected("invalid_scope_format")

    return Principal(
        subject=subject,
        scopes=frozenset(scope_text.split()),
    )
```

`jwt.decode` xác minh bằng khóa và các giá trị kỳ vọng được truyền vào. `options.require` yêu cầu sự hiện diện của claims; nó không thay thế việc kiểm tra giá trị hoặc hợp đồng riêng. Danh sách thuật toán phải cố định hoặc gắn với cấu hình khóa, không tính từ header token. Các tham số và nhóm ngoại lệ được mô tả trong [PyJWT API Reference](https://pyjwt.readthedocs.io/en/stable/api.html).

### Phân tích thiết kế và nhánh ngoại lệ

Ba quyết định thiết kế chính giải thích cách ghép bộ phát hành fixture với bộ xác minh:

1. **Khóa và chính sách đến từ cấu hình bên ngoài token.** `trusted_keys`, `ISSUER`, `AUDIENCE` và danh sách `RS256` cố định tạo ranh giới tin cậy rõ ràng; đọc `kid` chỉ chọn một phần tử đã có, không tạo thêm quan hệ tin cậy.
2. **Thư viện kiểm tra chữ ký và thời gian, ứng dụng kiểm tra hợp đồng riêng.** Việc yêu cầu claims hiện diện chưa bảo đảm tuổi thọ tối đa, thứ tự thời gian hay `token_use`; các điều kiện này được kiểm tra rõ ràng trước khi trả danh tính.
3. **Đầu ra là `Principal` bất biến, không phải toàn bộ claims.** Tầng nghiệp vụ nhận đúng subject và tập scope cần dùng, rồi vẫn kiểm tra trạng thái tài khoản và quyền tài nguyên. Cách này hạn chế việc các route tự diễn giải claims theo những quy tắc khác nhau.

Nhánh biên được kiểm chứng ở mục 7: token do fixture phát hành đúng quy trình nhưng đã hết hạn hoặc chưa đến `nbf` phải gây `AuthenticationRejected`, không tạo `Principal`. Trong cửa sổ chuyển tiếp, cả hai khóa còn tin cậy đều xác minh được; sau khi snapshot chỉ giữ khóa mới, token gắn mã khóa cũ không được tiếp nhận. Đây là thay đổi chính sách tin cậy của fixture, không phải thay đổi nội dung hay chữ ký token.

Những điểm cần giữ khi đưa mẫu vào ứng dụng:

- **Cấu hình được kiểm tra lúc khởi động.** Tập khóa không rỗng, mỗi mã khóa là duy nhất trong issuer tương ứng, đúng loại khóa công khai RSA cho chính sách của ví dụ. Lỗi nạp khóa là lỗi cấu hình, không phải cứ trả 401 cho mọi người dùng rồi coi dịch vụ là khỏe mạnh.
- **Không lộ thông tin xác thực.** Mã lỗi nội bộ có thể giúp thống kê nhưng phản hồi bên ngoài chỉ cần thông báo xác thực thất bại theo hợp đồng API. Không ghi `raw_token`, header Authorization, toàn bộ claims hoặc chuỗi ngoại lệ vào log. Ví dụ dùng chuỗi ngoại lệ để giữ ngữ cảnh lập trình, nên tầng log phải chủ động che dữ liệu nhạy cảm.
- **Chỉ một điểm xác minh.** Với ứng dụng web, gọi bộ xác minh qua middleware, dependency hoặc authentication backend của framework. Không chép cấu hình khác nhau vào từng route. Không tự viết phép kiểm tra chữ ký.
- **Giới hạn ở nhiều lớp.** Giới hạn chuỗi trong hàm chỉ là một hàng rào ứng dụng. Reverse proxy và máy chủ WSGI/ASGI cũng cần giới hạn request/header phù hợp với hợp đồng thực tế; không coi 16.384 ký tự trong mẫu là chuẩn chung.
- **Khóa dùng chung theo snapshot.** Nạp một phiên bản cấu hình hoàn chỉnh rồi thay snapshot, tránh để các request nhìn thấy bảng khóa đang cập nhật dở. Trong ASGI, không tải khóa bằng thao tác mạng đồng bộ ở mỗi request.

Mẫu chỉ trích xuất danh tính. Việc truy vấn cơ sở dữ liệu, xét quyền tài nguyên và đánh giá trạng thái phiên thuộc lớp tiếp theo, không được bỏ qua chỉ vì hàm đã trả về `Principal`.

## 5. Tuổi thọ token gắn với vòng đời ứng dụng

### Access token và làm mới phiên

Access token của ví dụ có tuổi thọ tối đa 15 phút. Con số này phải được cân nhắc cùng mức độ nhạy cảm, trải nghiệm người dùng, khả năng thu hồi và tính sẵn sàng của dịch vụ xác thực. Một token đọc dữ liệu thông thường và một phiên cho thao tác quản trị có thể cần chính sách khác nhau.

Nếu sản phẩm cần phiên dài, nên có cơ chế làm mới riêng theo framework hoặc nhà cung cấp danh tính. Refresh token chỉ được dùng tại thành phần làm mới được chỉ định, không được gửi thay access token tới dịch vụ báo cáo. Hệ thống cần quản lý thời hạn tuyệt đối, thời hạn không hoạt động nếu có và trạng thái thu hồi của phiên. Khi lưu token làm mới dạng tham chiếu, cân nhắc lưu giá trị băm thay vì bản rõ để giảm dữ liệu nhạy cảm trong kho.

Thay khóa ký và làm mới token phục vụ hai mục tiêu khác nhau. Làm mới token thay đổi thông tin xác thực của một phiên; thay khóa thay đổi vật liệu mật mã của một nhóm token. Không thay toàn bộ khóa ký mỗi lần một người dùng đăng xuất.

### Trạng thái có thể thay đổi trước `exp`

Tùy yêu cầu sản phẩm, quyền đã ghi trong access token có thể chậm cập nhật cho tới khi token hết hạn. Nếu không chấp nhận độ trễ đó, cần cơ chế trạng thái bổ sung như tra cứu phiên, phiên bản quyền của tài khoản hoặc danh sách thu hồi có thời gian lưu giới hạn. Thiết kế phải quy định rõ dịch vụ phản ứng thế nào khi kho trạng thái không truy cập được. Không tự động bỏ bước kiểm tra bắt buộc để giữ mọi request thành công.

Việc đánh dấu thu hồi cũng cần lan tới mọi replica và cache. Một bản ghi đã cập nhật trong cơ sở dữ liệu chưa chứng minh toàn bộ worker đã áp dụng. Với API nhạy cảm, thời gian lan truyền trạng thái là một chỉ số vận hành cần đo.

### Công cụ dòng lệnh và tác vụ nền

Công cụ dòng lệnh nên dùng cơ chế lưu phiên an toàn của nền tảng và cơ chế đăng nhập được hỗ trợ; tránh truyền token bằng đối số dễ xuất hiện trong lịch sử lệnh hoặc danh sách tiến trình. Khi token hết hạn, hiển thị hướng dẫn làm mới hoặc đăng nhập lại thay vì thử vô hạn.

Với công việc nền, không lưu access token người dùng có tuổi thọ ngắn trong hàng đợi rồi kỳ vọng nó còn hiệu lực nhiều giờ sau. Thường nên lưu định danh công việc và ngữ cảnh tối thiểu, sau đó dùng danh tính workload đã được cấp quyền để thực thi. Nếu công việc cần quyền người dùng tại thời điểm chạy, phải thiết kế cách kiểm tra trạng thái và quyền lúc thực thi. Không bỏ xác minh thời gian để xử lý công việc chờ lâu.

## 6. Quản lý khóa và xoay vòng có kiểm soát

### Vai trò của từng loại vật liệu

Với cấu hình bất đối xứng trong bài:

| Vật liệu | Thành phần cần dùng | Yêu cầu vận hành |
| --- | --- | --- |
| Khóa riêng ký token | Thành phần phát hành | Bảo vệ bí mật, quyền tối thiểu, hạn chế xuất khóa |
| Khóa công khai xác minh | Dịch vụ tiếp nhận token | Bảo vệ tính toàn vẹn và nguồn gốc cấu hình |
| Mã khóa `kid` | Cả hai bên | Duy nhất trong phạm vi đã quy định, không tái dùng cho vật liệu khác |
| Metadata vòng đời | Hệ thống quản lý khóa và triển khai | Theo dõi khóa đang ký, chỉ xác minh, đã vô hiệu hóa |

Trong môi trường thực, cân nhắc kho bí mật hoặc KMS/HSM theo yêu cầu tổ chức. Không để khóa riêng trong mã nguồn, image container, log, gói phát hành hoặc cấu hình có thể đọc rộng rãi. Dịch vụ chỉ xác minh không cần nhận khóa riêng. Tách khóa giữa phát triển, kiểm thử và sản xuất.

Một public key không phải bí mật, nhưng thay nhầm public key có thể thay đổi đối tượng mà dịch vụ tin cậy. Vì vậy quy trình phân phối public key vẫn cần kiểm soát truy cập, nguồn tin cậy và lịch sử thay đổi.

### Xoay vòng định kỳ theo hai bước triển khai

Giả sử đang dùng khóa `K1`, chuẩn bị chuyển sang `K2`:

1. Tạo `K2` theo quy trình quản lý khóa. Gán mã mới, không ghi đè vật liệu của `K1` dưới cùng một mã.
2. Phân phối public key `K2` tới tất cả bên xác minh trong khi vẫn giữ public key `K1`.
3. Kiểm tra mọi replica và worker đã nhận được tập khóa mới. Dịch vụ phát hành vẫn dùng `K1` trong giai đoạn chuẩn bị.
4. Chuyển bên phát hành sang ký bằng `K2`. Ghi nhận thời điểm tất cả replica phát hành đã ngừng dùng `K1`.
5. Giữ `K1` ở trạng thái chỉ xác minh trong khoảng chuyển tiếp. Token đã phát hành bằng `K1` tiếp tục được kiểm tra đầy đủ, gồm cả thời hạn.
6. Khi toàn bộ token `K1` đã qua cửa sổ chấp nhận theo chính sách, loại `K1` khỏi tập xác minh và hoàn tất xử lý khóa riêng cũ theo quy trình lưu giữ của tổ chức.

```text
Giai đoạn                 Bên phát hành       Bên xác minh
Trước chuẩn bị            ký K1               nhận K1
Đã phân phối K2           ký K1               nhận K1 và K2
Đã chuyển phát hành       ký K2               nhận K1 và K2
Hết cửa sổ K1             ký K2               nhận K2
```

Không nhầm việc phân phối khóa mới với việc bắt đầu dùng nó. Nếu đổi bên phát hành trước khi các bên xác minh biết `K2`, những token được cấp đúng quy trình vẫn có thể bị từ chối. Với máy chủ nhiều process, mỗi process có thể có cache riêng; kiểm tra một process thành công là chưa đủ.

### Tính thời điểm gỡ khóa cũ

Một cách lập kế hoạch là xác định `E_old`, cận trên của claim `exp` trong mọi token đã phát hành bằng khóa cũ. Cận trên này chỉ đáng tin khi đã xác nhận không còn replica nào tiếp tục phát hành bằng khóa đó. Nếu không có thống kê trực tiếp, có thể suy ra cận bảo thủ từ thời điểm ngừng phát hành, tuổi thọ tối đa và giới hạn lệch đồng hồ của bên phát hành.

Giả sử `E_old` đã được xác định theo timestamp UTC, bên xác minh cho dung sai `S`, đồng hồ bên xác minh có thể chậm tối đa `C` so với đồng hồ tham chiếu. Trong mô hình lập kế hoạch này, một mốc gỡ khóa bảo thủ theo đồng hồ tham chiếu là:

```text
mốc_gỡ_khóa > E_old + S + C + khoảng_đệm_vận_hành
```

Đây là phép tính cho các giả định đã nêu, không phải công thức bắt buộc của JWT. Độ trễ cache, cửa sổ triển khai và cách xác nhận các replica phải được đưa vào kế hoạch cụ thể; không giả định chúng tự biến mất khi đến mốc tính toán.

Ví dụ `E_old = 10:15:00 UTC`, `S = 10` giây, `C = 5` giây và đệm vận hành 60 giây thì chọn một mốc **sau 10:16:15 UTC**. Nếu phát hiện một replica vẫn ký bằng khóa cũ, cận `E_old` trước đó không còn đủ cơ sở và cần tính lại.

### Tập khóa được tải từ cấu hình bên ngoài

Nếu dùng JWKS, địa chỉ và issuer phải được cấu hình hoặc được lấy qua quy trình metadata đáng tin cậy đã xác định trước. Dùng thư viện hoặc tích hợp framework phù hợp, có timeout, giới hạn kích thước, cache và nhịp làm mới được kiểm soát. Không để giá trị trong một token quyết định địa chỉ tải khóa tùy ý.

Khi gặp `kid` chưa có trong cache, hệ thống có thể làm mới có giới hạn từ đúng nguồn đã cấu hình để tiếp nhận khóa mới triển khai. Không làm mới không giới hạn theo từng request. Nếu vẫn không tìm thấy khóa phù hợp, không chấp nhận token. Khi nguồn khóa tạm thời lỗi, có thể tiếp tục dùng snapshot đã được tin cậy trong giới hạn tuổi cache đã phê duyệt; hết giới hạn đó thì xử lý như thiếu điều kiện xác minh, không tắt kiểm tra.

### Khóa cần ngừng tin cậy khẩn cấp

Thay định kỳ ưu tiên duy trì token còn hiệu lực. Khi khóa cần bị vô hiệu hóa vì sự cố an toàn thông tin, ưu tiên có thể là ngừng tin cậy ngay cả khi một số token chưa hết hạn. Cần ngừng ký bằng khóa đó, phát hành khóa thay thế qua quy trình tin cậy, gỡ hoặc vô hiệu hóa khóa cũ trên mọi bên xác minh, xử lý cache và yêu cầu xác thực lại khi cần.

Tình huống này khác xoay vòng bình thường: không giữ cửa sổ chấp nhận khóa đã bị quyết định ngừng tin cậy chỉ để tránh người dùng đăng nhập lại. Hành động cụ thể thuộc quy trình ứng phó của tổ chức, có người chịu trách nhiệm và theo dõi hoàn tất trên toàn bộ dịch vụ.

## 7. Kiểm thử hiệu lực và chuyển khóa bằng fixture cục bộ

Phần kiểm thử sau minh họa hợp đồng của `token_validation.py`. Chỉ có hai khóa tạm do chính fixture tạo trong RAM; các token do bộ phát hành cục bộ ký và không được gửi ra ngoài tiến trình. Không in hay lưu chuỗi token.

Thư viện `cryptography` cung cấp hàm sinh khóa và đối tượng public key; ví dụ dùng các đối tượng đó thay vì nhúng PEM trong tài liệu. Tham khảo [tài liệu tạo khóa RSA của cryptography](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/#generation). Phần ký và xác minh JWT vẫn do PyJWT đảm nhiệm theo [ví dụ RS256 của PyJWT](https://pyjwt.readthedocs.io/en/stable/usage.html#encoding-decoding-tokens-with-rs256-rsa).

Có thể đặt phần minh họa trong `test_token_validation.py` của dự án học tập đã khai báo PyJWT, `cryptography` và `pytest`:

```python
from datetime import datetime, timezone

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from token_validation import (
    AUDIENCE,
    ISSUER,
    AuthenticationRejected,
    verify_access_token,
)


@pytest.fixture(scope="module")
def local_keys():
    # Chỉ tồn tại trong bộ kiểm thử, không ghi ra đĩa.
    return {
        name: rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        for name in ("local-old", "local-new")
    }


def issue_fixture(private_key, kid, *, issued_at, not_before, expires_at):
    # Bộ phát hành của fixture chỉ dùng danh tính và phạm vi giả định.
    return jwt.encode(
        {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "training-user",
            "iat": issued_at,
            "nbf": not_before,
            "exp": expires_at,
            "token_use": "access",
            "scope": "reports:read",
        },
        private_key,
        algorithm="RS256",
        headers={"kid": kid},
    )


def utc_seconds():
    return int(datetime.now(timezone.utc).timestamp())


def test_valid_local_token(local_keys):
    now = utc_seconds()
    token = issue_fixture(
        local_keys["local-old"], "local-old",
        issued_at=now - 30,
        not_before=now - 30,
        expires_at=now + 570,
    )
    keys = {"local-old": local_keys["local-old"].public_key()}

    principal = verify_access_token(token, keys, leeway_seconds=0)

    assert principal.subject == "training-user"
    assert principal.scopes == frozenset({"reports:read"})


def test_expired_local_token(local_keys):
    now = utc_seconds()
    token = issue_fixture(
        local_keys["local-old"], "local-old",
        issued_at=now - 900,
        not_before=now - 900,
        expires_at=now - 300,
    )
    keys = {"local-old": local_keys["local-old"].public_key()}

    with pytest.raises(AuthenticationRejected):
        verify_access_token(token, keys, leeway_seconds=0)


def test_scheduled_local_token_not_active_yet(local_keys):
    now = utc_seconds()
    token = issue_fixture(
        local_keys["local-old"], "local-old",
        issued_at=now - 30,
        not_before=now + 300,
        expires_at=now + 570,
    )
    keys = {"local-old": local_keys["local-old"].public_key()}

    with pytest.raises(AuthenticationRejected):
        verify_access_token(token, keys, leeway_seconds=0)


def test_rotation_overlap_and_retirement(local_keys):
    now = utc_seconds()
    old_token = issue_fixture(
        local_keys["local-old"], "local-old",
        issued_at=now - 30,
        not_before=now - 30,
        expires_at=now + 570,
    )
    new_token = issue_fixture(
        local_keys["local-new"], "local-new",
        issued_at=now - 30,
        not_before=now - 30,
        expires_at=now + 570,
    )
    overlap = {
        kid: private.public_key()
        for kid, private in local_keys.items()
    }

    assert verify_access_token(old_token, overlap).subject == "training-user"
    assert verify_access_token(new_token, overlap).subject == "training-user"

    # Kiểm tra chính sách tập khóa sau khi loại mã khóa cũ.
    # Trong vận hành định kỳ, chỉ chuyển trạng thái này sau cửa sổ K1.
    after_retirement = {"local-new": local_keys["local-new"].public_key()}
    assert verify_access_token(new_token, after_retirement).subject == "training-user"
    with pytest.raises(AuthenticationRejected, match="key_not_available"):
        verify_access_token(old_token, after_retirement)
```

Ca cuối kiểm tra hai snapshot cấu hình, không mô phỏng thời gian chờ hết hạn của toàn bộ quá trình triển khai. Nó chủ động giữ token cũ còn hạn để cho thấy sau khi một khóa không còn trong tập tin cậy, điều kiện thời gian đúng cũng không đủ để được chấp nhận. Kiểm thử token hết hạn được tách thành ca riêng.

Các ca dùng khoảng cách thời gian nhiều phút, tránh phụ thuộc vào việc chạy đúng một giây cụ thể. Nếu môi trường kiểm thử có thể bị treo lâu, dùng cơ chế đóng băng đồng hồ được bộ công cụ kiểm thử của dự án hỗ trợ và bảo đảm cả mã phát hành lẫn bộ xác minh nhìn thấy cùng đồng hồ. Không dùng `sleep` kéo dài và không sửa các hàm nội bộ của thư viện JWT để tạo cảm giác kiểm thử ổn định.

Với ranh giới chính xác `now == exp` hoặc `now == nbf`, dùng bảng ở phần thời gian làm tiêu chí, rồi xác minh hành vi bằng cơ chế điều khiển đồng hồ đã được dự án chuẩn hóa. Không chép lại logic mật mã hoặc tắt kiểm tra thời gian trong kiểm thử tích hợp. Tài liệu này trình bày mã minh họa; việc đưa vào dự án cần chạy bộ kiểm thử trong môi trường phụ thuộc đã khóa và không được coi các đoạn mã là bằng chứng đã kiểm thử một hệ thống triển khai thật.

## 8. Quan sát vận hành và chẩn đoán cấu hình

Theo dõi số lần thành công, hết hạn, chưa đến hạn, không tìm thấy khóa, lỗi cấu hình và lỗi nguồn phân phối khóa. Nhãn metric cần có tập giá trị hữu hạn; không đưa mã token, subject hoặc `kid` tùy ý từ request trực tiếp làm nhãn. Có thể thống kê theo phiên bản cấu hình và mã khóa đã được biết trong hệ thống sau khi áp dụng quy tắc chuẩn hóa.

| Hiện tượng | Việc cần kiểm tra trong phạm vi vận hành hợp lệ |
| --- | --- |
| Nhiều token hết hạn | Giờ UTC, đơn vị giây, độ trễ client, thời điểm làm mới phiên |
| Token chưa đến hạn trên một số máy | Đồng bộ đồng hồ và cấu hình dung sai giữa các máy |
| Token khóa mới chỉ chạy được trên một số worker | Phiên bản snapshot, cache riêng từng process, tiến độ phân phối public key |
| Tất cả request bắt đầu lỗi sau triển khai | Khóa có nạp được không, issuer/audience có đúng cấu hình môi trường không |
| Vẫn tiếp nhận token khóa cũ sau quyết định vô hiệu hóa | Cache ở mọi replica, danh sách khóa hiệu lực, tiến độ rollout chính sách |
| Quyền cũ còn hiệu lực lâu hơn mong đợi | Tuổi thọ access token và cơ chế cập nhật trạng thái tài khoản hoặc phiên |

Trong điều tra lỗi, ưu tiên mã nguyên nhân nội bộ, dấu vết request đã khử dữ liệu nhạy cảm, phiên bản cấu hình và trạng thái đồng bộ đồng hồ. Không yêu cầu người dùng dán token vào công cụ công khai. Nếu thiếu khóa hoặc không xác định được điều kiện tin cậy bắt buộc, dịch vụ không được tiếp nhận danh tính đó như một tài khoản đã xác thực.

Một triển khai tốt giữ được ba ranh giới rõ ràng: **khóa và chính sách đến từ cấu hình tin cậy; tính hợp lệ của token do thư viện xác minh cùng hợp đồng ứng dụng quyết định; quyền thao tác trên dữ liệu do tầng phân quyền quyết định**. Thời hạn ngắn, cơ chế trạng thái phù hợp và kế hoạch thay khóa có kiểm chứng giúp những ranh giới này tiếp tục đúng khi ứng dụng được đóng gói, triển khai nhiều worker và vận hành lâu dài.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ đọc claims rồi tạo danh tính | Đọc dữ liệu không chứng minh chữ ký, issuer, audience hoặc thời hạn; ứng dụng chưa có cơ sở xác thực người gửi | Chỉ tạo `Principal` sau `jwt.decode` với public key tin cậy, `algorithms=["RS256"]`, issuer, audience và các kiểm tra hợp đồng bắt buộc |
| Chỉ yêu cầu có `exp` rồi coi mọi giá trị thời gian là đạt | Sự hiện diện không kiểm tra đủ kiểu dữ liệu, thứ tự các mốc hoặc tuổi thọ phát hành; chính sách 900 giây có thể không được thực thi | Để thư viện xác minh thời gian, sau đó kiểm tra số nguyên theo hợp đồng, `iat <= nbf < exp` và `0 < exp - iat <= 900` |
| Dùng mili giây hoặc tăng dung sai khi nhiều token báo hết hạn | Sai đơn vị hoặc đồng hồ lệch làm kết quả sai; dung sai quá lớn kéo dài cửa sổ tiếp nhận ngoài dự kiến | Tạo thời gian UTC theo giây, đối chiếu đồng bộ giờ và độ trễ, giữ `leeway` trong mức cấu hình đã phê duyệt |
| Chuyển phát hành sang `K2` khi mới một worker nhận được public key | Các process có snapshot hoặc cache khác nhau; token phát hành hợp lệ bị từ chối không đồng đều | Phân phối `K2` cùng `K1`, xác nhận phiên bản trên mọi worker rồi mới đổi khóa ký; chỉ gỡ `K1` sau cửa sổ đã tính |
| Thay vật liệu khóa nhưng giữ nguyên `kid`, hoặc sửa từng phần bảng khóa dùng chung | Mã khóa không còn định danh duy nhất; request đồng thời có thể nhìn thấy cấu hình không nhất quán | Gán mã mới cho vật liệu mới, kiểm tra cấu hình trọn vẹn và thay snapshot nguyên khối; theo dõi phiên bản ở từng process |
| Dùng scope `reports:read` để bỏ qua trạng thái tài khoản và tenant | Scope không chứng minh quyền trên mọi tài nguyên; quyết định quyền có thể vẫn dựa vào trạng thái đã cũ | Sau xác thực, tra cứu tài khoản còn hoạt động và đối chiếu tenant, quyền sở hữu hoặc chính sách truy cập trước khi trả dữ liệu |
| Biến mọi lỗi nạp khóa thành 401, hoặc ghi token vào log để tìm lỗi | Lỗi cấu hình bị che thành lỗi người dùng và thông tin xác thực bị lộ qua log | Kiểm tra khóa ngay khi khởi động, báo lỗi cấu hình qua cơ chế sức khỏe dịch vụ; log mã nguyên nhân, phiên bản snapshot và request ID đã khử dữ liệu nhạy cảm, không log token |

## Bài thực hành

Các bài độc lập dưới đây chỉ dùng dữ kiện giả định và fixture cục bộ. Không cần kết nối máy chủ, lấy token bên ngoài hay thay đổi kiểm tra chữ ký của thư viện.

### Bài 1. Đối chiếu tuổi thọ và ranh giới thời gian

**Đầu vào:** Một token do bộ phát hành fixture cấp đúng quy trình có `iat = nbf = 1800`, `exp = 2400`; các điều kiện chữ ký, issuer, audience và mục đích đều đạt. Dung sai bằng 0, giới hạn tuổi thọ là 900 giây.

**Yêu cầu đầu ra:** Tính tuổi thọ phát hành; lập bảng chấp nhận hoặc từ chối về thời gian ở `now = 1799, 1800, 2399, 2400`, kèm lý do một dòng cho từng mốc. Không cần tạo token hoặc tự viết hàm xác minh.

### Bài 2. Dự kiến kết quả fixture có lịch hiệu lực khác nhau

**Đầu vào:** Cùng một public key đã được cấu hình tin cậy; hai token được fixture phát hành và ký hợp lệ. Token A có `(iat, nbf, exp) = (now - 900, now - 900, now - 300)`. Token B có `(iat, nbf, exp) = (now - 30, now + 300, now + 570)`. Các claims khác đáp ứng hợp đồng, dung sai bằng 0 và đồng hồ không thay đổi đáng kể trong ca kiểm thử.

**Yêu cầu đầu ra:** Viết bảng kết quả của `verify_access_token` cho A và B, nêu điều kiện thời gian quyết định mỗi kết quả. Đề xuất assertion phù hợp với bộ xác minh và một cách tránh kiểm thử phụ thuộc vào `sleep` hoặc ranh giới một giây.

### Bài 3. Lập kế hoạch chuyển khóa định kỳ

**Đầu vào:** Tuổi thọ tối đa 900 giây, dung sai 10 giây, cận trên `exp` của mọi token `K1` đã được xác nhận là 10:15:00 UTC, đồng hồ xác minh chậm tối đa 5 giây, đệm vận hành 60 giây. Public key `K2` đã có trên mọi bên xác minh. Mọi bên phát hành đã chuyển sang `K2` và được xác nhận không còn ký bằng `K1`.

**Yêu cầu đầu ra:** Giải thích vì sao chưa gỡ `K1` ngay khi đổi khóa ký; tính mốc gỡ bảo thủ theo mô hình của bài và nêu điều kiện phải kiểm tra trước khi gỡ. Nêu cách xử lý nếu phát hiện một replica vẫn ký `K1`. Cuối cùng, mô tả đầu vào và kết quả kỳ vọng của một ca kiểm thử giai đoạn chuẩn bị, chỉ dùng hai khóa do fixture tạo và không cần dịch vụ mạng.

### Bài 4. Ghép xác thực với phân quyền bằng dữ liệu bất hoạt

**Đầu vào:** Báo cáo giả định `R1` thuộc tenant `T1`. Trong fixture phân quyền của bài, tài khoản hoạt động, cùng tenant và scope `reports:read` là đủ quyền đọc `R1`; tài khoản bị khóa bị từ chối bằng 403. Có bốn tình huống độc lập:

| Tình huống | Token do fixture phát hành | Tài khoản và quyền hiện tại |
| --- | --- | --- |
| A | Đã hết hạn, không có dung sai | Tài khoản hoạt động, tenant `T1`, có scope đọc |
| B | Còn hạn, xác minh đầy đủ thành công | Tài khoản đã bị khóa, tenant `T1`, có scope đọc |
| C | Còn hạn, xác minh đầy đủ thành công | Tài khoản hoạt động, chỉ thuộc tenant `T2`, có scope đọc |
| D | Còn hạn, xác minh đầy đủ thành công | Tài khoản hoạt động, tenant `T1`, có scope đọc |

**Yêu cầu đầu ra:** Lập bảng mã HTTP kỳ vọng cho A–D theo hợp đồng trên; với mỗi dòng chỉ rõ tầng quyết định và lý do. Nêu thêm các trường log đủ để chẩn đoán các kết quả mà không lưu token hoặc toàn bộ claims. Chỉ đánh giá bảng dữ liệu, không gửi request tới hệ thống nào.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Tuổi thọ là `2400 - 1800 = 600` giây, nằm trong giới hạn 900 giây. Tại 1799 từ chối vì chưa đến `nbf`; tại 1800 chấp nhận về thời gian vì đạt cận dưới; tại 2399 chấp nhận vì còn trước `exp`; tại 2400 từ chối vì cận trên là loại trừ. Các kết quả dựa trên `nbf <= now < exp` khi dung sai bằng 0, không khẳng định riêng thời gian là đủ để cấp quyền.

**Bài 2.** A bị từ chối vì `now >= exp`; B bị từ chối vì `now < nbf`, dù tuổi thọ phát hành của cả hai đều là 600 giây và chữ ký đúng. Có thể dùng `with pytest.raises(AuthenticationRejected): verify_access_token(token, keys, leeway_seconds=0)` cho từng token. Bộ xác minh cố ý quy lỗi thư viện thành lỗi xác thực chung nên không cần buộc assertion khớp tên lỗi nội bộ của PyJWT. Dùng các khoảng cách nhiều phút như đầu vào, hoặc cơ chế đóng băng đồng hồ đã chuẩn hóa cho cả bên phát hành và xác minh; không dùng `sleep` hay tắt kiểm tra thời gian.

**Bài 3.** Token `K1` đã cấp có thể còn trong cửa sổ tiếp nhận nên cần giai đoạn cả hai public key cùng xác minh, chỉ khóa mới dùng để ký. Phần cộng thêm là `10 + 5 + 60 = 75` giây; chọn mốc **sau 10:16:15 UTC** theo mô hình bảo thủ đã nêu. Trước khi gỡ cần xác nhận không còn phát hành bằng `K1`, cận `exp` vẫn đúng và mọi worker/cache đã sẵn sàng chuyển snapshot. Nếu một replica vẫn ký `K1`, ngừng việc phát hành cũ, xác định lại cận trên `exp`, rồi tính lại kế hoạch thay vì giữ mốc cũ. Ca kiểm thử chuẩn bị dùng snapshot có cả hai public key, fixture còn ký bằng khóa cũ và xác nhận token đó được tiếp nhận; tiếp đó fixture ký bằng khóa mới và token mới cũng được tiếp nhận mà không đổi snapshot. Cả hai token phải đáp ứng đầy đủ hợp đồng, không dùng vật liệu của hệ thống bên ngoài.

**Bài 4.** A trả 401 ở tầng xác thực vì token đã hết hạn; không tạo danh tính để đi tiếp. B trả 403 ở tầng trạng thái tài khoản theo chính sách đã cho, dù token hợp lệ. C trả 403 ở tầng quyền tài nguyên vì tài khoản không thuộc tenant `T1`. D trả 200 vì cả xác thực lẫn điều kiện phân quyền của fixture đều đạt. Có thể log request ID, tên thao tác cố định, mã kết quả nội bộ hữu hạn và phiên bản cấu hình xác minh; không log Authorization, chuỗi token, claims, subject hoặc tenant nếu không cần cho mục tiêu chẩn đoán này. Như vậy chữ ký và thời hạn đúng không ghi đè quyết định khóa tài khoản hoặc quyền dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đọc được JSON claims chưa đủ để tạo danh tính đã xác thực?
2. Khi đọc `kid` trước xác minh, ứng dụng được phép dùng nó vào việc gì và ranh giới tin cậy nằm ở đâu?
3. `options.require` có thay thế được kiểm tra `token_use` và tuổi thọ tối đa không? Vì sao?
4. Vì sao tăng `leeway` không phải cách sửa mặc định khi nhiều token báo hết hạn?
5. Làm mới token, xoay vòng khóa định kỳ và ngừng tin cậy khóa khẩn cấp khác nhau ở mục đích nào?
6. Vì sao kiểm thử chuyển khóa thành công trên một worker chưa đủ để kết luận toàn bộ dịch vụ sẵn sàng?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. JSON chỉ là dữ liệu đọc được; chưa chứng minh nguồn phát hành, đối tượng nhận, chữ ký hay hiệu lực thời gian. Chỉ tạo danh tính sau khi thư viện và hợp đồng ứng dụng xác minh đầy đủ các điều kiện đó.
2. `kid` chỉ dùng để tra một mã trong tập khóa đã được cấu hình tin cậy. Header lúc đó chưa được xác thực nên không được dùng làm địa chỉ tải khóa hoặc tự thêm issuer; nguồn gốc khóa và chính sách vẫn do cấu hình ứng dụng quyết định.
3. Không. `require` kiểm tra claims có mặt; ứng dụng vẫn cần kiểm tra giá trị mục đích, kiểu dữ liệu, thứ tự các mốc và giới hạn `exp - iat` theo hợp đồng riêng.
4. Dung sai mở rộng cửa sổ thời gian thực tế. Tăng nó có thể che sai đơn vị, đồng hồ lệch hoặc việc làm mới trễ; cần chẩn đoán các nguyên nhân đó và chỉ dùng ngân sách dung sai được phê duyệt.
5. Làm mới cấp thông tin xác thực tiếp theo cho một phiên; xoay vòng định kỳ thay vật liệu ký với cửa sổ chuyển tiếp cho token còn hiệu lực. Ngừng tin cậy khẩn cấp ưu tiên loại khóa theo quyết định ứng phó, có thể làm token chưa hết hạn không còn được chấp nhận, nên không mặc nhiên giữ cửa sổ chuyển tiếp cũ.
6. Mỗi worker, process hoặc replica có thể giữ snapshot/cache riêng. Một lần thành công chỉ chứng minh trạng thái ở điểm đã kiểm tra; cần xác nhận phiên bản cấu hình trên mọi bên xác minh trước khi chuyển khóa ký và trước khi hoàn tất gỡ khóa cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Cấu hình cố định issuer, audience, thuật toán và nguồn public key; token không tự quyết định các giá trị tin cậy này.
- [ ] Kiểm tra cấu hình lúc khởi động: tập khóa không rỗng, đúng loại khóa, `kid` duy nhất và lỗi nạp khóa được phân biệt với lỗi người dùng.
- [ ] Bộ xác minh yêu cầu claims bắt buộc, xác minh chữ ký/thời gian bằng thư viện và kiểm tra `token_use`, `sub`, scope theo hợp đồng.
- [ ] Chính sách NumericDate dùng giây UTC; có kiểm tra `iat <= nbf < exp`, tuổi thọ tối đa và mức dung sai đã phê duyệt.
- [ ] Giới hạn đầu vào được áp dụng ở ứng dụng và cấu hình request/header của proxy, WSGI hoặc ASGI phù hợp.
- [ ] Tầng phân quyền kiểm tra tài khoản hoạt động, tenant và tài nguyên sau xác thực; kết quả 401 và 403 được ánh xạ theo hợp đồng API.
- [ ] Fixture chỉ dùng khóa tạm và token được phát hành cục bộ; bao phủ hợp lệ, hết hạn, chưa đến hạn và chuyển snapshot khóa.
- [ ] Mọi bên xác minh nhận `K2` trước khi bên phát hành dùng `K2`; có bằng chứng phiên bản cấu hình ở từng worker/replica.
- [ ] Mốc gỡ `K1` dựa trên cận `exp`, dung sai, lệch đồng hồ và đệm vận hành; có xác nhận mọi bên phát hành đã ngừng dùng `K1`.
- [ ] Việc cập nhật khóa thay snapshot nguyên khối; cache có tuổi tối đa và lỗi nguồn khóa không dẫn đến bỏ xác minh.
- [ ] Log/metric không chứa token, Authorization, khóa riêng hoặc nhãn tùy ý từ request; có mã nguyên nhân và phiên bản cấu hình để chẩn đoán.
- [ ] Có quy trình riêng cho quyết định ngừng tin cậy khóa khẩn cấp, bao gồm cache, mọi replica và xác thực lại khi cần.

## Tài liệu tham khảo

- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): Tra định nghĩa JWT, NumericDate và ý nghĩa của `iss`, `aud`, `exp`, `nbf`, `iat`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): Tra yêu cầu xác minh thuật toán, mối liên hệ issuer–key và quy tắc tiếp nhận phân biệt các loại token.
- [PyJWT — API Reference](https://pyjwt.readthedocs.io/en/stable/api.html): Tra `jwt.decode`, `algorithms`, `issuer`, `audience`, `leeway`, `options.require` và các nhóm ngoại lệ.
- [PyJWT — Usage Examples](https://pyjwt.readthedocs.io/en/stable/usage.html): Tra ví dụ dùng RS256, claims thời gian và hành vi xác minh với dung sai.
- [cryptography — RSA](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/): Tra đối tượng RSA, sinh khóa cho fixture và lấy public key; không dùng tài liệu này để tự thay thế bộ xác minh JWT của thư viện.
