# Cấp URL ký có thời hạn cho thao tác được phép và bảo vệ log

> **Trọng tâm bài học:** Cấp URL ký cho đúng tài liệu, đúng thao tác và đúng thời hạn sau khi kiểm tra quyền hiện tại của người gọi. **Nguyên tắc cốt lõi:** Xem URL ký như một phương tiện truy cập tạm thời cần giữ bí mật, còn log chỉ được chứa những trường vận hành đã cho phép, không chứa chữ ký, token hay dữ liệu nhạy cảm.

## Mục tiêu học tập

- Phân biệt quyền theo phiên đăng nhập với quyền của người giữ URL ký và giải thích giới hạn thu hồi.
- Thiết kế luồng kiểm tra tổ chức, chủ sở hữu và trạng thái tài liệu trước khi gọi bộ ký chỉ đọc.
- Xác định thời hạn yêu cầu và những điều kiện có thể làm thời gian sử dụng thực tế ngắn hơn.
- Xây dựng bản ghi audit theo danh sách trường cho phép và chỉ ra các tầng log cần rà soát.
- Kiểm chứng nhánh được phép, nhánh từ chối và lỗi bộ ký bằng fixture vô hiệu, không dùng tài nguyên thật.

Trong ứng dụng Python, tệp thường nằm trong object storage còn thông tin về người sở hữu, tổ chức và quyền đọc nằm trong cơ sở dữ liệu của ứng dụng. URL ký có thời hạn giúp trình duyệt hoặc tác vụ nền trao đổi dữ liệu trực tiếp với kho đối tượng, thay vì bắt tiến trình web truyền toàn bộ nội dung tệp.

Sự tiện lợi này tạo ra hai trách nhiệm riêng: ứng dụng phải quyết định **ai được nhận quyền gì**, và hệ thống quan sát phải tránh lưu lại phương tiện truy cập vừa cấp. Bài học tập trung vào việc cấp quyền hợp lệ, giới hạn phạm vi quyền và giữ chữ ký, token cùng dữ liệu nhạy cảm ngoài log. Toàn bộ ví dụ dùng dữ liệu giả và bộ ký mô phỏng, không tạo liên kết có thể truy cập một dịch vụ thật.

## 1. URL ký thực sự trao quyền gì?

URL ký, thường gọi là *presigned URL* hoặc *signed URL*, chứa thông tin để kho đối tượng kiểm tra một yêu cầu đã được một danh tính có thẩm quyền cho phép. Tùy dịch vụ và cơ chế ký, phạm vi kiểm tra thường liên quan đến:

- Đối tượng hoặc phiên bản đối tượng cụ thể.
- Thao tác và phương thức HTTP cụ thể.
- Thời điểm bắt đầu, thời hạn hoặc thời điểm hết hạn.
- Một số header hoặc điều kiện mà cơ chế ký hỗ trợ.
- Quyền của danh tính ký và chính sách hiện hành tại kho lưu trữ.

Chữ ký giúp phát hiện việc thay đổi các thành phần được ký; chữ ký không mã hóa tên đối tượng, query string hay nội dung tệp. HTTPS vẫn cần thiết để bảo vệ đường truyền.

Một URL đọc không tự động cấp quyền ghi hoặc liệt kê kho. Ngược lại, không nên coi việc đã giới hạn tên tệp là đủ nếu URL được ký cho sai thao tác. Ví dụ, liên kết đọc bằng `GET` và yêu cầu lấy metadata bằng `HEAD` có thể cần các chữ ký khác nhau. Phải tuân theo hợp đồng của nhà cung cấp, không tự đổi phương thức hoặc header sau khi ký.

### Quyền theo người dùng và quyền theo người giữ liên kết

Ứng dụng nhận diện người dùng bằng phiên đăng nhập hoặc cơ chế xác thực riêng. Kho đối tượng thường kiểm tra URL ký mà không hỏi lại phiên đăng nhập đó. Vì vậy, URL ký hoạt động như một **quyền truy cập do người giữ liên kết nắm giữ**: ai nhận được liên kết có thể sử dụng nó trong phạm vi còn hiệu lực.

Hệ quả thực tế:

- Kiểm tra quyền trước khi cấp URL, không chỉ kiểm tra rằng người gọi đã đăng nhập.
- Không gửi URL cho kênh trò chuyện, công cụ phân tích hoặc hệ thống log không cần nó.
- Đăng xuất khỏi ứng dụng không nhất thiết làm URL đã cấp hết hiệu lực.
- Thay đổi quyền trong cơ sở dữ liệu không nhất thiết thu hồi ngay URL đã cấp.
- URL ký thông thường không có tính chất dùng một lần. Một URL có thể được sử dụng nhiều lần trong thời gian hợp lệ.

Nếu nghiệp vụ yêu cầu kiểm tra quyền ở **mỗi lần đọc**, hoặc thu hồi ngay khi quyền thay đổi, cần cân nhắc một cổng tải xuống có kiểm tra quyền ở mỗi yêu cầu. Không nên hứa tính chất đó chỉ bằng một URL ký ngắn hạn.

## 2. Luồng cấp liên kết an toàn

Giả sử ứng dụng quản lý tài liệu theo tổ chức. Người dùng chọn tài liệu thông qua mã nội bộ, còn kho và object key do máy chủ quản lý.

```mermaid
flowchart TD
    A["Người dùng đã xác thực gửi document_id"] --> B["Tra cứu tài liệu trong tổ chức tin cậy"]
    B --> C{"Có quyền đọc và tài liệu ready?"}
    C -->|Không| D["Ghi kết quả denied và trả lỗi cố định"]
    C -->|Có| E["Lấy key bất biến và chọn GET cùng thời hạn"]
    E --> F["Adapter tạo liên kết chỉ đọc"]
    F -->|Thất bại| G["Ghi signing_failed không kèm lỗi gốc"]
    F -->|Thành công| H["Ghi issued theo danh sách trường cho phép"]
    H --> I["Trả liên kết qua HTTPS với no-store"]
    I --> J["Máy khách dùng đúng phương thức và header"]
    J --> K["Kho kiểm tra chữ ký, thời hạn và chính sách"]
```

### Không nhận toàn bộ phạm vi ký từ máy khách

Một API phù hợp có thể là `POST /documents/{document_id}/download-link`. Đây là đường dẫn minh họa trong ứng dụng, không phải URL tới kho lưu trữ. Yêu cầu chỉ cần định danh tài liệu. Những thông tin sau phải do máy chủ quyết định:

| Thông tin | Nguồn tin cậy | Lý do |
| --- | --- | --- |
| Danh tính, tổ chức | Kết quả xác thực đã được kiểm chứng | Không lấy quyền hạn từ trường tùy ý trong JSON |
| Quyền đọc tài liệu | Chính sách nghiệp vụ và dữ liệu hiện hành | Đăng nhập không đồng nghĩa được đọc mọi tài liệu |
| Kho, object key, phiên bản | Cấu hình máy chủ và bản ghi đã được cấp quyền | Không cho người gọi chỉ định vị trí bất kỳ để ký |
| Thao tác | Endpoint và danh sách thao tác cho phép | API tải xuống chỉ cấp quyền đọc |
| Thời hạn | Chính sách phía máy chủ | Không chấp nhận thời hạn tùy ý kéo dài quyền |
| Header phản hồi hoặc tên tải xuống | Giá trị cố định hoặc dữ liệu đã chuẩn hóa | Tránh đưa dữ liệu không tin cậy vào header và chữ ký |

Nếu API hỗ trợ lựa chọn thời hạn, phải giới hạn lựa chọn đó trong chính sách đã định nghĩa. Đổi một giá trị do máy khách đưa lên thành số nguyên không khiến nó trở thành một thời hạn được phép.

Trong hệ thống nhiều tổ chức, điều kiện tra cứu nên bao gồm phạm vi tổ chức đã xác thực. Sau đó vẫn áp dụng chính sách nghiệp vụ, chẳng hạn vai trò, chủ sở hữu hoặc quyền chia sẻ. Không lấy một object key từ máy khách rồi suy ra quyền từ tiền tố của chuỗi đó.

### Cấp quyền cho đúng nội dung

Quyền gắn với một tài liệu nghiệp vụ nhưng URL thường trỏ đến một key vật lý. Nếu nội dung tại key có thể bị thay thế, người dùng có thể tải một nội dung khác với nội dung đã được kiểm tra khi cấp quyền.

Khi cần tính ổn định, dùng key bất biến cho mỗi lần xuất bản hoặc gắn rõ phiên bản đối tượng nếu dịch vụ hỗ trợ. Bản ghi tài liệu, trạng thái xử lý và tham chiếu lưu trữ phải thống nhất. Không cấp liên kết đọc cho tệp còn đang tải lên, chưa qua kiểm tra hoặc đã bị đánh dấu xóa.

Danh tính mà ứng dụng dùng để ký cũng phải có quyền tối thiểu. Tách quyền đọc khỏi quyền ghi khi có thể, giới hạn kho hoặc phạm vi đối tượng cần dùng và không dùng một danh tính quản trị toàn hệ thống chỉ để phát liên kết tải xuống. URL ký không thể được coi là cách thay thế việc thiết kế quyền cho danh tính ký.

## 3. Chọn thời hạn và hiểu giới hạn thu hồi

Thời hạn là một phần của quyết định phân quyền, không phải chi tiết trang trí của URL. Hãy chọn đủ cho luồng sử dụng hợp lệ nhưng không dài hơn cần thiết.

Ví dụ học tập có thể dùng thời hạn yêu cầu là 120 giây cho một liên kết tải xuống. Đây không phải giá trị chuẩn cho mọi hệ thống. Tệp lớn, mạng di động, người dùng cần thao tác thủ công và tác vụ nền có thời gian xếp hàng khác nhau.

Đối với tác vụ nền, nên tạo URL gần lúc tác vụ thực sự cần truyền dữ liệu. Không tạo sẵn một URL ngắn hạn rồi đặt nó trong hàng đợi phải chờ lâu. Nếu worker đã có cơ chế truy cập kho bằng danh tính dịch vụ phù hợp, có thể không cần truyền URL ký trong thông điệp công việc.

Thời gian sử dụng thực tế còn phụ thuộc vào:

- Giới hạn thời hạn của loại URL và nhà cung cấp.
- Thời điểm hết hiệu lực của thông tin xác thực dùng để ký.
- Chính sách kho, quyền của danh tính ký và tình trạng tồn tại của đối tượng.
- Độ chính xác đồng hồ khi cơ chế ký phụ thuộc thời gian.
- Quy tắc kiểm tra hết hạn khi bắt đầu, tiếp tục hoặc thử lại một lần truyền.

Không suy diễn rằng việc truyền đang diễn ra sẽ bị dừng chính xác ở giây hết hạn. Cũng không suy diễn rằng một yêu cầu tải lại hoặc tải tiếp sau thời điểm đó vẫn được chấp nhận. Phải xác minh hành vi này trên hợp đồng và môi trường kiểm thử được phép của dịch vụ sử dụng.

Khi URL hết hạn, ứng dụng có thể yêu cầu một liên kết mới, nhưng phải kiểm tra lại quyền hiện tại. Không lưu URL đã ký vào bản ghi tài liệu như một địa chỉ tải xuống vĩnh viễn. Thứ nên lưu lâu dài là tham chiếu kho, key và phiên bản phù hợp, không phải phương tiện truy cập tạm thời.

### Nếu cần thu hồi sớm

Không có một cơ chế thu hồi từng URL thống nhất cho mọi kho đối tượng. Tùy dịch vụ, thay đổi chính sách, vô hiệu hóa thông tin xác thực liên quan hoặc làm đối tượng không còn truy cập được có thể ảnh hưởng tới URL đã cấp. Những biện pháp này có thể tác động đến nhiều liên kết và tác vụ khác, không chỉ một URL.

Với dữ liệu cần thu hồi nhanh, hãy quyết định kiến trúc trước: thời hạn ngắn, kiểm tra quyền qua ứng dụng hoặc một cơ chế phân phối có khả năng thu hồi phù hợp. Không ghi cam kết “thu hồi tức thì từng liên kết” nếu hạ tầng chưa thực sự hỗ trợ.

## 4. Ví dụ hoàn chỉnh: cấp liên kết đọc bằng bộ ký mô phỏng

**Bối cảnh và đầu vào:** Ứng dụng có tài liệu `document-demo` thuộc `tenant-demo-a`, chủ sở hữu `user-demo-a`, trạng thái `ready`, key bất biến `fixtures/immutable-document-demo.bin`. Endpoint tải xuống chỉ cấp thao tác đọc với thời hạn yêu cầu 120 giây; người khác không có quyền chia sẻ. Sản phẩm dưới đây là một chương trình Python tự chứa với bộ ký và audit stream trong bộ nhớ, không phải một dịch vụ kết nối kho thật.

Ví dụ dưới đây minh họa ranh giới giữa tra cứu tài liệu, kiểm tra quyền, ký và ghi log. Bộ ký chỉ trả về một chuỗi đánh dấu vô hiệu, không tạo chữ ký, không có khóa truy cập và không thực hiện yêu cầu mạng. Nó không dùng để thay thế SDK trong sản phẩm.

Quy tắc của tình huống giả lập: chỉ chủ sở hữu thuộc cùng tổ chức được lấy liên kết đọc cho tài liệu có trạng thái `ready`.

```python
from dataclasses import dataclass, field
from typing import Mapping, Protocol, TextIO
from uuid import uuid4
import io
import json


@dataclass(frozen=True)
class Actor:
    user_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class Document:
    document_ref: str
    tenant_ref: str
    owner_ref: str
    object_key: str = field(repr=False)
    state: str


@dataclass(frozen=True)
class IssuedLink:
    url: str = field(repr=False)
    requested_ttl_seconds: int
    grant_ref: str


class ReadSigner(Protocol):
    # Adapter thật phải cố định kho từ cấu hình tin cậy và chỉ ký GET.
    def sign_get(self, *, object_key: str, ttl_seconds: int) -> str:
        raise NotImplementedError


@dataclass
class InertSigner:
    # Chỉ là fixture kiểm tra lời gọi, không phải kho lưu trữ thật.
    calls: list[tuple[str, int]] = field(default_factory=list)

    def sign_get(self, *, object_key: str, ttl_seconds: int) -> str:
        self.calls.append((object_key, ttl_seconds))
        return "INERT_SIGNED_URL_FIXTURE_NOT_FOR_HTTP"


class LinkUnavailable(Exception):
    pass


def write_audit(
    stream: TextIO,
    *,
    grant_ref: str,
    result: str,
    ttl_seconds: int = 0,
) -> None:
    # Danh sách trường cho phép, không nhận **request_data hay **extra.
    record = {
        "event": "object_download_link",
        "operation": "read",
        "grant_ref": grant_ref,
        "result": result,
        "requested_ttl_seconds": ttl_seconds,
    }
    stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def issue_download_link(
    actor: Actor,
    document_ref: str,
    documents: Mapping[str, Document],
    signer: ReadSigner,
    audit_stream: TextIO,
) -> IssuedLink:
    grant_ref = uuid4().hex
    document = documents.get(document_ref)

    allowed = (
        document is not None
        and document.tenant_ref == actor.tenant_ref
        and document.owner_ref == actor.user_ref
        and document.state == "ready"
    )
    if not allowed:
        write_audit(audit_stream, grant_ref=grant_ref, result="denied")
        raise LinkUnavailable("Không thể cấp liên kết cho tài liệu này")

    # Chính sách máy chủ, không lấy từ request.
    ttl_seconds = 120
    try:
        url = signer.sign_get(
            object_key=document.object_key,
            ttl_seconds=ttl_seconds,
        )
    except Exception:
        # Biên adapter: không đưa exception của SDK vào log/response.
        write_audit(audit_stream, grant_ref=grant_ref, result="signing_failed")
        raise LinkUnavailable("Chưa thể cấp liên kết, hãy thử lại sau") from None

    write_audit(
        audit_stream,
        grant_ref=grant_ref,
        result="issued",
        ttl_seconds=ttl_seconds,
    )
    return IssuedLink(
        url=url,
        requested_ttl_seconds=ttl_seconds,
        grant_ref=grant_ref,
    )


# Mọi giá trị sau đây đều là dữ liệu học tập, không chỉ tới tài nguyên thật.
fixtures = {
    "document-demo": Document(
        document_ref="document-demo",
        tenant_ref="tenant-demo-a",
        owner_ref="user-demo-a",
        object_key="fixtures/immutable-document-demo.bin",
        state="ready",
    )
}
audit_stream = io.StringIO()
signer = InertSigner()
actor = Actor(user_ref="user-demo-a", tenant_ref="tenant-demo-a")

link = issue_download_link(
    actor, "document-demo", fixtures, signer, audit_stream
)
assert signer.calls == [("fixtures/immutable-document-demo.bin", 120)]
assert link.requested_ttl_seconds == 120
assert link.url not in audit_stream.getvalue()
assert fixtures["document-demo"].object_key not in audit_stream.getvalue()
assert "INERT_SIGNED_URL_FIXTURE_NOT_FOR_HTTP" not in repr(link)

# Yêu cầu không có quyền phải bị dừng trước khi tới bộ ký.
other_actor = Actor(user_ref="user-demo-b", tenant_ref="tenant-demo-b")
try:
    issue_download_link(
        other_actor, "document-demo", fixtures, signer, audit_stream
    )
except LinkUnavailable:
    pass
else:
    raise AssertionError("Phải từ chối yêu cầu ngoài quyền được cấp")
assert len(signer.calls) == 1
```

**Đầu ra và nhánh biên cần nghiệm thu:** Với chủ sở hữu hợp lệ, `IssuedLink` chứa chuỗi vô hiệu `INERT_SIGNED_URL_FIXTURE_NOT_FOR_HTTP`, thời hạn yêu cầu 120 giây và một `grant_ref` ngẫu nhiên. Bộ ký nhận đúng một cặp `(object_key, 120)` từ bản ghi tin cậy. Với `other_actor`, hàm ném `LinkUnavailable`, không gọi bộ ký thêm; audit có lần lượt hai kết quả `issued` và `denied`, không chứa liên kết hay key. Chương trình không in URL ra màn hình; khi các điều kiện trên đúng, toàn bộ `assert` đi qua mà không phát sinh lỗi.

Nhánh ngoại lệ tại adapter chuyển lỗi ký thành `LinkUnavailable` với thông báo cố định và kết quả audit `signing_failed`. Nhánh này không trả liên kết cho máy khách; việc phân loại lỗi nội bộ phải dùng mã đã cho phép thay vì sao chép thông điệp của SDK.

Những điểm quan trọng của ví dụ:

1. `Actor` được giả định là kết quả xác thực tin cậy. Trong web app thật, không dựng nó trực tiếp từ tổ chức hay mã người dùng tùy ý do máy khách gửi lên.
2. Quy tắc “chủ sở hữu” chỉ là chính sách của bài tập. Hệ thống có quyền chia sẻ cần kiểm tra chính sách thực tế thay vì chép nguyên điều kiện này.
3. Tra cứu bằng `Mapping` giúp giữ ví dụ tự chứa. Truy vấn cơ sở dữ liệu thật nên giới hạn tổ chức ngay trong truy vấn và vẫn kiểm tra các điều kiện nghiệp vụ cần thiết.
4. Giao diện `sign_get` chỉ cho phép yêu cầu đọc. Kho lưu trữ thuộc cấu hình của adapter, còn key đến từ tài liệu đã được cho phép.
5. `requested_ttl_seconds` là thời hạn **yêu cầu**, không bảo đảm URL dùng được đủ từng ấy giây. Thông tin xác thực hoặc chính sách có thể hết hiệu lực sớm hơn.
6. `grant_ref` là mã sự kiện ngẫu nhiên để đối chiếu hỗ trợ. Nó không phải chữ ký, token truy cập hay bằng chứng người dùng đã tải tệp.
7. `repr=False` giảm nguy cơ lộ trường nhạy cảm khi biểu diễn dataclass. Nó không bảo vệ dữ liệu khi dùng bộ tuần tự hóa lấy tất cả các trường; vì vậy vẫn không được log toàn bộ `link`.

`write_audit` chỉ nhận các giá trị được tạo bởi luồng nội bộ. Trong sản phẩm, nên dùng kiểu dữ liệu hoặc bộ kiểm tra để giữ danh sách giá trị `result` hữu hạn; không đưa thông báo lỗi SDK vào trường này.

Bắt `Exception` tại ranh giới ký ở đây nhằm minh họa việc chuyển lỗi thành một lỗi công khai cố định. Adapter thật nên phân loại các lỗi dự kiến để vận hành và cảnh báo chính xác. Nếu cần theo dõi lỗi lập trình bất ngờ, hệ thống thu thập lỗi cũng phải loại dữ liệu nhạy cảm, bao gồm biến cục bộ, request và exception lồng nhau. `raise LinkUnavailable("Chưa thể cấp liên kết, hãy thử lại sau") from None` không thể thay thế cấu hình bảo vệ toàn bộ công cụ quan sát.

## 5. Trả liên kết cho máy khách mà không làm lan truyền bí mật

Sau khi kiểm tra quyền, endpoint có thể trả một phản hồi JSON chứa liên kết và thông tin thời hạn. Phản hồi này chứa phương tiện truy cập tạm thời và cần được đối xử như dữ liệu nhạy cảm.

- Chỉ trả qua kênh HTTPS cho người gọi đã được xác thực và cấp quyền.
- Không log response body của endpoint cấp liên kết.
- Dùng chính sách phản hồi như `Cache-Control: no-store` để hạn chế việc lưu phản hồi chứa URL tại cache tuân thủ header.
- Nếu dùng phiên đăng nhập qua cookie, áp dụng bảo vệ CSRF phù hợp cho endpoint thay đổi hoặc cấp quyền; CORS không thay thế CSRF và cũng không phải cơ chế phân quyền đối tượng.
- Giới hạn tốc độ, số lượng cấp liên kết theo nhu cầu để giảm tải và phát hiện hành vi bất thường trong phạm vi vận hành được phép.
- Trên giao diện, không gửi URL ký vào sự kiện phân tích, công cụ ghi lại phiên hoặc thông báo lỗi phía trình duyệt.
- Kiểm soát `Referer` theo luồng điều hướng, chẳng hạn dùng `Referrer-Policy: no-referrer` trên trang phù hợp. Không giả định trình duyệt nào cũng tự loại mọi phần nhạy cảm trong mọi trường hợp.

Nếu chọn trả chuyển hướng thay vì JSON, header `Location` có thể chứa toàn bộ URL ký. Phải loại header đó khỏi log phản hồi, trace và công cụ ghi lại giao dịch. Chuyển hướng không tự làm liên kết an toàn hơn.

`no-store` trên phản hồi cấp liên kết không ngăn người nhận sao chép liên kết, lưu tệp hay chụp màn hình. Nó cũng không tự điều khiển cache của nội dung tệp ở kho hoặc CDN. Chính sách cache của đối tượng và tầng phân phối cần được thiết kế riêng, nhất là khi dùng một tầng có thể trả nội dung từ cache mà không kiểm tra lại quyền ở kho.

Không chỉnh sửa, sắp xếp lại hoặc ghép thêm tham số vào URL sau khi SDK đã ký. Nếu phải thay đổi hành vi tải xuống, hãy thiết lập các giá trị được hỗ trợ trước khi ký. Chỉ URL đầy đủ mới được đưa đến bên cần sử dụng nó; bản đã lược bỏ để quan sát không phải một liên kết thay thế cho máy khách.

## 6. Loại bỏ dữ liệu nhạy cảm khỏi log từ gốc

Sai lầm thường gặp là ký đúng quyền nhưng ghi lại URL để “dễ hỗ trợ”. Một dòng log như vậy có thể trao quyền đọc cho bất kỳ hệ thống hoặc người nào có quyền xem log trong thời gian liên kết còn hiệu lực.

Ngay cả khi chữ ký đã hết hạn, đường dẫn, tên tài liệu, mã khách hàng hoặc token khác trong cùng dòng vẫn có thể tiết lộ thông tin. Không coi hết hạn là lý do để giữ bản URL nguyên vẹn trong kho log lâu dài.

### Ưu tiên danh sách trường được phép

Thiết kế log nghiệp vụ theo hướng chỉ ghi những trường đã biết cần thiết. Một sự kiện cấp liên kết có thể gồm:

```json
{
  "event": "object_download_link",
  "operation": "read",
  "grant_ref": "FIXTURE_EVENT_REFERENCE_ONLY",
  "result": "issued",
  "requested_ttl_seconds": 120
}
```

Nếu cần liên kết sự kiện với một lần gọi API, có thể thêm mã tương quan được tạo hoặc kiểm tra tại middleware tin cậy. Không lấy nguyên một header do máy khách gửi vào để làm trường log không giới hạn. Tên tài liệu, email, đường dẫn máy người dùng và mã tổ chức có thể là dữ liệu nhạy cảm, không phải trường mặc định cần có để đo thành công hay độ trễ.

| Không ghi mặc định | Thay bằng gì khi có nhu cầu vận hành |
| --- | --- |
| URL ký đầy đủ hoặc query string | Tên sự kiện, thao tác và kết quả |
| Chữ ký, token tạm thời, khóa truy cập | Không ghi giá trị; dùng mã lỗi ổn định đã cho phép |
| Header `Authorization`, cookie hoặc `Set-Cookie` | Kết quả xác thực, không kèm phương tiện xác thực |
| Object key hoặc tên tệp chứa thông tin nghiệp vụ | Mã tham chiếu đối chiếu không mang quyền truy cập, nếu thật sự cần |
| Request/response body cấp URL | Trạng thái xử lý và thời hạn yêu cầu |
| Nội dung tệp hoặc dữ liệu cá nhân | Số liệu tổng hợp cần thiết và đã được phê duyệt |
| Toàn bộ exception, SDK request hoặc response | Loại lỗi đã chuẩn hóa và mã sự kiện |

Khi hỗ trợ cần đối chiếu một tài liệu cụ thể, có thể lưu quan hệ giữa mã sự kiện và bản ghi nghiệp vụ trong kho audit riêng có quyền truy cập, thời hạn lưu và mục đích rõ ràng. Không đẩy toàn bộ dữ liệu nhạy cảm sang log ứng dụng chung chỉ vì log dễ tìm hơn.

Không thay chữ ký bằng một giá trị băm rồi coi như đã ẩn danh toàn bộ sự kiện. Object key hoặc các trường còn lại vẫn có thể nhận diện tài liệu. Đặc biệt, băm tên tài liệu dễ đoán không tạo ra một định danh riêng tư đáng tin cậy.

### Vì sao chỉ thay một tham số bằng dấu sao là chưa đủ?

Mỗi cơ chế ký có thể dùng nhiều thành phần, bao gồm chữ ký, định danh thông tin xác thực, token phiên và thời gian. Chỉ xử lý một tên tham số có thể bỏ sót những thành phần khác, phiên bản SDK khác hoặc dữ liệu đã được mã hóa theo một cách khác.

Ngoài ra, bí mật có thể nằm trong header, response body, thông báo lỗi hoặc URL lồng trong một chuỗi lớn hơn. Một biểu thức chính quy áp dụng cuối đường ống không đảm bảo đã loại bỏ mọi bản sao.

Hướng xử lý ưu tiên:

1. Không đưa URL và dữ liệu nhạy cảm vào lời gọi log ngay từ đầu.
2. Chỉ tạo bản ghi mới từ danh sách trường cho phép, không sao chép toàn bộ request rồi xóa vài trường.
3. Nếu một tầng bắt buộc phải xử lý địa chỉ truy cập để quan sát, chỉ xuất thành phần đã được cho phép. Với liên kết ký, thường không cần query, fragment hoặc object path; tên dịch vụ và thao tác đã đủ.
4. Khi không phân tích được dữ liệu để lược bỏ an toàn, bỏ trường đó hoặc ghi một nhãn cố định. Không quay lại ghi chuỗi gốc để “giúp debug”.
5. Dùng bộ lọc tập trung như lớp phòng vệ bổ sung và kiểm tra đầu ra cuối cùng. Không dùng nó để biện minh cho việc log tùy ý.

## 7. Kiểm tra toàn bộ đường đi của log

Ứng dụng không phải nơi duy nhất có thể lưu URL. Dữ liệu có thể được ghi trước khi hàm cấp liên kết chạy hoặc sau khi nó trả về.

| Tầng | Nội dung dễ bị lưu nhầm | Cấu hình hoặc nguyên tắc cần kiểm tra |
| --- | --- | --- |
| Reverse proxy, ingress, gateway | Request target gồm query, đường dẫn nhạy cảm, header phản hồi | Chọn định dạng log không có query và không có header nhạy cảm; dùng định danh tuyến phù hợp |
| Web server WSGI/ASGI và framework | Access log, request body, lỗi kiểm tra dữ liệu | Không dump request/response; ưu tiên mẫu route thay vì đường dẫn chứa định danh |
| SDK và HTTP client | Log mức debug, URL đích, header, exception | Tắt ghi nội dung giao dịch nhạy cảm; chuẩn hóa lỗi tại adapter |
| Trace và APM | URL đầy đủ, thuộc tính HTTP, body, biến cục bộ | Lọc ở điểm thu thập, trước khi gửi đến hệ thống bên ngoài |
| Frontend và công cụ phân tích | URL từ API, lỗi tải xuống, dữ liệu ghi lại phiên | Không thu thập liên kết; che vùng và loại sự kiện nhạy cảm phù hợp |
| Hàng đợi, tác vụ nền | Payload công việc, bản ghi thử lại, hàng đợi lỗi | Truyền tham chiếu nghiệp vụ thay vì URL khi có thể; không dump payload |
| Kho lưu trữ và tầng phân phối | Access log, trace yêu cầu, cache và bản xuất log | Xác minh trường thực tế, quyền xem log và thời hạn lưu theo dịch vụ |
| Nền tảng hỗ trợ, CI | Ảnh chụp màn hình, tệp đính kèm log, báo cáo kiểm thử | Chỉ dùng fixture vô hiệu, không dán liên kết hoạt động |

Đừng giả định một tùy chọn “ẩn thông tin xác thực” của thư viện sẽ xử lý cả URL ký của mọi nhà cung cấp. Hãy xem những gì tầng đó thực sự xuất ra và giữ mức log thấp nhất đủ cho vận hành. Tên trường, cách lọc và mặc định thay đổi theo công cụ; cần đối chiếu tài liệu chính thức của phiên bản triển khai khi tích hợp.

Bảo vệ nơi nhận log cũng quan trọng: phân quyền tối thiểu, giới hạn thời hạn lưu, quản lý bản xuất và bản sao. Tuy nhiên, quyền xem log chặt không thay thế việc loại bỏ bí mật trước khi gửi vào log.

## 8. Nếu cần cấp quyền tải lên

Nguyên tắc cấp quyền vẫn giữ nguyên, nhưng thao tác ghi có tác động khác với đọc. Không tái sử dụng endpoint tải xuống rồi cho máy khách đổi phương thức thành `PUT`.

Một luồng tải lên được phép thường cần:

- Kiểm tra quyền tạo tệp trong đúng tổ chức và giới hạn dung lượng nghiệp vụ.
- Sinh key mới phía máy chủ, tránh ghi đè đối tượng hiện có ngoài chủ đích.
- Giới hạn URL cho đúng thao tác ghi và thời gian cần thiết.
- Nếu nhà cung cấp hỗ trợ, dùng điều kiện hoặc chính sách tải lên phù hợp để ràng buộc kích thước, header hoặc các đặc tính cần thiết. Không giả định mọi URL `PUT` đều biểu đạt được mọi giới hạn này.
- Đưa tệp vào trạng thái chờ xử lý; xác minh đối tượng đã nhận trước khi công bố cho người đọc.
- Kiểm tra kích thước thực, loại nội dung phù hợp, checksum khi cần và quy trình quét an toàn theo loại tệp. Không coi header `Content-Type` do bên tải lên khai báo là bằng chứng nội dung thực.
- Không log body tải lên, URL, token hoặc các trường biểu mẫu có chức năng cấp quyền.

Ngay cả khi `Content-Type` được ràng buộc trong chữ ký, điều đó chỉ giúp ràng buộc giá trị header theo cơ chế ký; nó không phân tích hay đảm bảo an toàn cho byte của tệp. Cũng không mặc định coi `ETag` là checksum MD5 của mọi đối tượng.

Nếu tải lên cần dùng một lần hoặc cấm ghi đè, phải có thiết kế nghiệp vụ và cơ chế kho hỗ trợ tương ứng. URL ký đơn thuần không đảm bảo hai tính chất này.

## 9. Xử lý lỗi và vận hành

Khi người dùng không có quyền hoặc tài liệu không tồn tại trong phạm vi được phép, phản hồi không nên tiết lộ vị trí lưu trữ hay tên đối tượng. Tùy chính sách API, có thể thống nhất thông báo công khai cho hai trường hợp để tránh tiết lộ sự tồn tại của tài liệu. Trạng thái HTTP phải nhất quán với hợp đồng đã chọn.

Khi ký thất bại, phân biệt các nhóm phục vụ vận hành, chẳng hạn cấu hình, quyền danh tính dịch vụ, lỗi tạm thời và lỗi nội bộ. Chỉ ghi mã phân loại đã cho phép, không ghi nguyên văn phản hồi của SDK. Có thể đo tỷ lệ cấp liên kết thành công, số lần bị từ chối và độ trễ mà không cần biết URL nào được tạo.

Việc tạo chữ ký thành công cũng không bảo đảm rằng kho sẽ chấp nhận một lần sử dụng sau đó. Đối tượng có thể không còn tồn tại hoặc chính sách có thể thay đổi. Với một số SDK, tạo URL có thể là thao tác cục bộ, không hề xác minh ngay nội dung trong kho.

Nếu máy khách báo liên kết hết hạn, cấp lại qua endpoint được xác thực sau khi kiểm tra quyền mới nhất. Chỉ thử lại trong giới hạn và theo loại lỗi phù hợp; không tự động coi mọi lỗi truy cập là hết hạn. Không yêu cầu người dùng dán nguyên URL vào phiếu hỗ trợ. Mã sự kiện và thời điểm gặp lỗi thường là điểm bắt đầu tốt hơn.

### Khi phát hiện đã ghi nhầm URL vào log

1. Ngăn phát sinh bản ghi mới ở tầng gây lộ và hạn chế truy cập các bản ghi liên quan.
2. Đánh giá phạm vi theo thời hạn còn lại, dữ liệu liên quan và những nơi log đã được chuyển tới. Không sao chép URL sang một phiếu xử lý khác.
3. Áp dụng biện pháp hạn chế quyền hoặc thu hồi mà hạ tầng thực sự hỗ trợ, có cân nhắc ảnh hưởng đến các tác vụ hợp lệ.
4. Xử lý bản sao, bản xuất và thời hạn lưu theo quy trình bảo mật, pháp lý và lưu giữ chứng cứ của tổ chức.
5. Bổ sung kiểm tra hồi quy bằng dữ liệu giả để xác minh không tái diễn.

Thời hạn ngắn giúp thu hẹp cửa sổ sử dụng liên kết bị lộ; nó không xử lý toàn bộ dữ liệu nhạy cảm đã đi vào log.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ kiểm tra đã đăng nhập rồi cấp liên kết cho mọi mã tài liệu | Xác thực không chứng minh quyền đối với từng tài liệu; ứng dụng cấp quyền ngoài chính sách | Tra cứu trong tổ chức tin cậy, kiểm tra chủ sở hữu hoặc quyền chia sẻ và trạng thái trước khi gọi bộ ký; trường hợp bị từ chối phải có số lời gọi ký bằng 0 |
| Cho máy khách gửi kho, key và phương thức để ký | Máy khách đang quyết định phạm vi quyền thay cho máy chủ; endpoint tải xuống có thể cấp sai thao tác hoặc sai nội dung | Chỉ nhận `document_id`; lấy kho và key từ cấu hình, bản ghi đã cho phép; adapter tải xuống chỉ cung cấp `sign_get` |
| Hứa liên kết luôn dùng đủ 120 giây hoặc coi đăng xuất là đã thu hồi | Thời hạn của thông tin xác thực, chính sách kho và phiên đăng nhập là các ranh giới khác nhau | Gọi trường phản hồi là thời hạn yêu cầu, kiểm tra lại quyền khi cấp mới và chọn cổng kiểm tra từng yêu cầu nếu nghiệp vụ cần thu hồi nhanh |
| Ghi URL, response body hoặc exception SDK vào log để hỗ trợ | Log trở thành nơi lưu phương tiện truy cập và dữ liệu riêng tư, kể cả khi chữ ký đã hết hạn | Chỉ ghi `event`, `operation`, `grant_ref`, `result`, `requested_ttl_seconds` có kiểm soát; dùng mã sự kiện để hỗ trợ, không yêu cầu người dùng dán URL |
| Chỉ che một tham số chữ ký nhưng giữ query, đường dẫn hoặc header còn lại | Token phiên, định danh thông tin xác thực và tên tài liệu vẫn có thể bị lưu ở lớp khác | Không đưa URL vào log ngay từ nguồn; loại body/header nhạy cảm tại proxy, trace và SDK; nếu không lược bỏ chắc chắn thì bỏ cả trường |
| Cấp liên kết cho key có thể thay đổi hoặc tài liệu chưa `ready` | Nội dung được tải có thể không phải phiên bản đã được duyệt; tệp chưa kiểm tra có thể bị công bố sớm | Dùng key bất biến hoặc phiên bản cụ thể, đồng bộ tham chiếu với bản ghi và chỉ cấp quyền đọc sau khi trạng thái đã sẵn sàng |

## Bài thực hành

Các bài sau chỉ dùng đối tượng mô phỏng trong tiến trình. Không cần tạo tài khoản kho, tạo khóa truy cập, gửi yêu cầu mạng hoặc thử truy cập tài nguyên thật. Mỗi bài có thể giải riêng bằng dữ kiện được nêu.

**Bài 1 — Quyền trước khi ký.** Tài liệu `document-demo` thuộc `tenant-demo-a`, chủ sở hữu `user-demo-a`, trạng thái `ready`. Xét riêng ba người gọi: `(user-demo-a, tenant-demo-a)`, `(user-demo-b, tenant-demo-a)` và `(user-demo-c, tenant-demo-b)`. Chính sách không có quyền chia sẻ. Lập bảng ba dòng gồm quyết định, kết quả công khai và số lời gọi bộ ký cho từng trường hợp với bộ ký ban đầu chưa có lời gọi nào.

**Bài 2 — Thời hạn hiệu lực.** Chính sách yêu cầu URL tồn tại tối đa 120 giây. Tại thời điểm ký, thông tin xác thực tạm thời chỉ còn hiệu lực 90 giây; các điều kiện khác giả định vẫn cho phép. Ghi cận trên thời gian bắt đầu yêu cầu mới theo hai giới hạn này, soạn một câu mô tả thời hạn không hứa quá mức và nêu điều kiện cần kiểm tra khi cấp lại liên kết.

**Bài 3 — Nội dung log.** Một đề xuất log gồm `event`, `grant_ref`, `result`, `url`, `object_key`, `request_headers` và `response_body`. Các giá trị `event`, `grant_ref`, `result` đã được kiểm soát như trong ví dụ. Chia chúng thành hai nhóm giữ mặc định và không giữ mặc định cho sự kiện cấp liên kết; với mỗi nhóm, giải thích lý do. Nêu thêm hai tầng ngoài hàm Python cần kiểm tra và trường dữ liệu cần loại bỏ ở từng tầng.

**Bài 4 — Kiểm tra tổng hợp bằng fixture.** Thiết kế bảng nghiệm thu cho ba ca độc lập: tài liệu thuộc chủ sở hữu nhưng ở trạng thái `processing`; tài liệu `ready` và bộ ký mô phỏng ném `RuntimeError("INERT_ERROR_DETAIL")`; tài liệu `ready` và bộ ký trả `INERT_SIGNED_URL_FIXTURE_NOT_FOR_HTTP`. Endpoint minh họa chuyển `LinkUnavailable` thành lỗi công khai cố định, phản hồi thành công có trường liên kết và `Cache-Control: no-store`. Mỗi ca bắt đầu với audit stream và bộ ký sạch. Nêu số lần gọi ký, kết quả công khai, kết quả audit, các giá trị không được có trong log/trace và kiểm tra header liên quan. Dùng thêm nhãn vô hiệu `INERT_AUTH_MARKER` và `INERT_PERSONAL_MARKER` để đại diện cho dữ liệu request cần loại khỏi log.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

| Người gọi | Quyết định | Kết quả công khai | Số lần gọi ký |
| --- | --- | --- | --- |
| `user-demo-a`, `tenant-demo-a` | Cho phép | Nhận `IssuedLink` chứa fixture vô hiệu | 1 |
| `user-demo-b`, `tenant-demo-a` | Từ chối | `LinkUnavailable` với thông báo cố định | 0 |
| `user-demo-c`, `tenant-demo-b` | Từ chối | `LinkUnavailable` với thông báo cố định | 0 |

Chỉ chủ sở hữu đúng tổ chức được cấp quyền theo chính sách bài tập. Cùng tổ chức chưa đủ để được đọc vì tình huống không có quyền chia sẻ; cả hai nhánh từ chối phải dừng trước bộ ký.

**Bài 2.** Cận trên theo hai giới hạn là `min(120, 90) = 90` giây tính từ thời điểm ký, không phải cam kết thực tế luôn đủ 90 giây. Có thể mô tả: “Thời hạn yêu cầu là 120 giây; liên kết có thể hết hiệu lực sớm hơn theo thông tin xác thực và chính sách kho.” Thời hạn yêu cầu không kéo dài hiệu lực thông tin xác thực tạm thời. Khi cấp lại phải xác thực người gọi và kiểm tra lại tổ chức, quyền cùng trạng thái tài liệu hiện tại; không tái cấp chỉ vì người gọi giữ mã liên kết cũ.

**Bài 3.** Giữ `event`, `grant_ref`, `result` vì đây là dữ liệu vận hành hữu hạn hoặc mã đối chiếu không mang quyền truy cập. Không giữ mặc định `url`, `object_key`, `request_headers`, `response_body` vì chúng có thể chứa phương tiện truy cập hoặc dữ liệu nghiệp vụ riêng tư. Ví dụ, tại reverse proxy phải bỏ query và header phản hồi `Location` nhạy cảm; tại trace/APM phải loại URL đầy đủ, body cấp liên kết và biến cục bộ nhạy cảm. Cả hai tầng có thể ghi dữ liệu dù hàm nghiệp vụ không ghi.

**Bài 4.**

| Ca | Số lần gọi ký | Kết quả công khai | Kết quả audit |
| --- | --- | --- | --- |
| Tài liệu `processing` | 0 | Lỗi cố định, không có liên kết | `denied`, thời hạn mặc định 0 |
| Tài liệu `ready`, bộ ký báo lỗi | 1 lần thử | Lỗi cố định, không lộ `INERT_ERROR_DETAIL` | `signing_failed`, thời hạn mặc định 0 |
| Tài liệu `ready`, bộ ký thành công | 1 | Phản hồi có fixture liên kết và thời hạn yêu cầu 120 | `issued`, thời hạn yêu cầu 120 |

Tài liệu chưa `ready` phải dừng trước bộ ký. Lỗi bộ ký phải được chuyển thành lỗi công khai cố định vì thông báo gốc có thể chứa dữ liệu giao dịch. Chỉ phản hồi thành công được chứa fixture liên kết; cả ba ca đều không được để fixture liên kết, key, `INERT_ERROR_DETAIL`, `INERT_AUTH_MARKER` hoặc `INERT_PERSONAL_MARKER` xuất hiện trong log, trace hay bản ghi lỗi. Đọc đầu ra đã tuần tự hóa cuối cùng thay vì chỉ kiểm tra hàm `write_audit`. Với ca thành công, kiểm tra `Cache-Control: no-store` và xác nhận response body không được ghi lại; không suy từ header này rằng cache nội dung tại kho/CDN đã an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Chữ ký trong URL bảo đảm điều gì đối với thành phần đã ký? Nó có mã hóa tên đối tượng không?
2. Tại sao đăng xuất hoặc xóa quyền trong cơ sở dữ liệu không nhất thiết làm URL đã cấp mất hiệu lực ngay?
3. URL ký thông thường có phải dùng một lần không? Sự kiện `issued` và `grant_ref` chứng minh được điều gì về việc tải tệp?
4. `Cache-Control: no-store` trên phản hồi cấp liên kết khác gì với chính sách cache của nội dung tệp tại kho hoặc CDN?
5. Điều gì xảy ra nếu SDK tạo URL thành công nhưng đối tượng không còn tồn tại khi người dùng sử dụng? Có nên coi mọi lỗi truy cập là hết hạn không?
6. Tại sao `repr=False` và bộ lọc che chữ ký cuối đường ống không thay thế danh sách trường log cho phép?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Chữ ký cho phép kho kiểm tra tính toàn vẹn và thẩm quyền của yêu cầu theo các thành phần được ký, chính sách và thời hạn. Nó không mã hóa tên đối tượng hoặc query, nên vẫn cần HTTPS và kiểm soát việc chia sẻ URL.
2. Kho thường kiểm tra URL ký độc lập với phiên đăng nhập và dữ liệu phân quyền ứng dụng. Thay đổi ở ứng dụng chỉ chặn lần cấp tiếp theo nếu không có cơ chế thu hồi tương ứng tại đường phục vụ nội dung.
3. Không; có thể sử dụng nhiều lần trong thời gian còn hợp lệ theo cơ chế của kho. `issued` và `grant_ref` chỉ ghi nhận lần ứng dụng cấp liên kết, không chứng minh đã có lần tải thành công hay xác định người thực sự sử dụng.
4. `no-store` chỉ hướng dẫn cache tuân thủ header không lưu phản hồi chứa liên kết. Nội dung tệp được phục vụ theo chính sách riêng của kho/CDN; vì vậy phải kiểm tra cấu hình cache và kiểm tra quyền của tầng phân phối riêng biệt.
5. Việc tạo URL thành công không bảo đảm nội dung còn tồn tại hoặc yêu cầu sau đó được chấp nhận. Cần phân loại lỗi theo hợp đồng dịch vụ và cấp mới sau khi kiểm tra quyền nếu phù hợp; coi mọi lỗi là hết hạn có thể che giấu lỗi chính sách hoặc nội dung không còn sẵn sàng.
6. `repr=False` chỉ ảnh hưởng biểu diễn dataclass, không chặn bộ tuần tự hóa đọc mọi trường. Bộ lọc cuối đường ống có thể không nhận diện URL lồng nhau, header hoặc dữ liệu đã được ghi ở tầng trước; danh sách trường cho phép ngăn chúng đi vào bản ghi từ đầu.

</details>

## Checklist trước khi xuất bản

- [ ] Endpoint nhận định danh tài liệu, không để máy khách tự chọn kho, key hoặc phương thức ký.
- [ ] Tổ chức đến từ kết quả xác thực tin cậy; chính sách chủ sở hữu hoặc chia sẻ được kiểm tra trước khi ký.
- [ ] Chỉ tài liệu `ready` có key bất biến hoặc phiên bản đã duyệt được cấp quyền đọc.
- [ ] Adapter tải xuống cố định thao tác được phép; danh tính ký chỉ có quyền cần thiết trong phạm vi lưu trữ đã định.
- [ ] Thời hạn yêu cầu do máy chủ giới hạn; phản hồi không hứa vượt hiệu lực thông tin xác thực hoặc hứa thu hồi tức thì khi chưa hỗ trợ.
- [ ] Phản hồi chứa liên kết đi qua HTTPS, có chính sách `no-store`, không bị log body; nếu chuyển hướng thì loại `Location` nhạy cảm khỏi log.
- [ ] Audit chỉ giữ trường cho phép với giá trị kiểm soát; không chứa URL, chữ ký, token, key, header xác thực hoặc dữ liệu cá nhân.
- [ ] Đầu ra cuối cùng của proxy, WSGI/ASGI, SDK, APM, frontend và hàng đợi đã được rà soát để không lưu lại dữ liệu nhạy cảm.
- [ ] Lỗi ký được chuyển thành thông báo công khai cố định và mã kết quả cho phép; công cụ thu thập lỗi không ghi request, biến cục bộ hoặc exception nhạy cảm.
- [ ] Bộ kiểm tra dùng fixture vô hiệu bao phủ ca được phép, từ chối, tài liệu chưa sẵn sàng và lỗi bộ ký; xác nhận số lần gọi ký cùng dữ liệu không được có trong log.

## Tổng kết

Kết quả cần đạt là một luồng có ba ranh giới rõ ràng: **ứng dụng quyết định quyền**, **kho kiểm tra yêu cầu đã được ký trong thời hạn**, và **log chỉ giữ dữ liệu vận hành cần thiết, không giữ phương tiện truy cập**. Bộ ký mô phỏng giúp kiểm chứng ranh giới trong chương trình nhưng không chứng minh mọi hành vi của một nhà cung cấp thật; đối chiếu hợp đồng dịch vụ khi triển khai adapter.

## Tài liệu tham khảo

- [Amazon S3 User Guide — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html): Tra cứu quyền của người giữ liên kết, phạm vi thao tác, thời hạn và ảnh hưởng của thông tin xác thực tạm thời trong S3; không mặc định áp dụng mọi chi tiết cho kho khác.
- [Boto3 — S3 Client.generate_presigned_url](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/generate_presigned_url.html): Tra cứu hợp đồng tham số `ClientMethod`, `Params`, `ExpiresIn`, `HttpMethod` khi xây dựng adapter Python; ví dụ trong bài vẫn chỉ dùng bộ ký mô phỏng.
- [OWASP Cheat Sheet Series — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): Tra cứu dữ liệu cần loại khỏi log, cách bảo vệ bản ghi và kiểm tra đường đi của dữ liệu quan sát.
