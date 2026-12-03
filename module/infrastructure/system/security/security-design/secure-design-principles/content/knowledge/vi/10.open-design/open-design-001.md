# Open design là gì?

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **open design** trong thiết kế hệ thống an toàn và mối liên hệ với nguyên lý Kerckhoffs.
2. Phân biệt **công khai cơ chế bảo vệ** với **tiết lộ khóa bí mật, dữ liệu nhạy cảm hoặc thông tin có thể giúp tấn công trực tiếp**.
3. Nhận diện những thiết kế đang dựa vào việc kẻ tấn công không biết URL, định dạng token, mã nguồn hoặc thuật toán tự tạo.
4. Áp dụng open design cùng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn** khi đánh giá ranh giới tin cậy.
5. Xây dựng tiêu chí review và thử nghiệm giả định “người tấn công biết thiết kế” đối với API, cơ chế xác thực và tích hợp giữa dịch vụ.

## 1. Ý nghĩa cốt lõi của open design

**Open design** là nguyên tắc thiết kế bảo mật cho rằng **sự an toàn của một cơ chế không được phụ thuộc vào việc che giấu cách cơ chế đó hoạt động**. Một người có thể biết mô hình xác thực, luồng dữ liệu, giao thức, thuật toán, vị trí kiểm tra quyền và cách hệ thống xử lý lỗi nhưng vẫn **không thể** thực hiện thao tác trái phép nếu không có danh tính, quyền hạn hoặc vật liệu mật mã thích hợp.

Điều này không có nghĩa mọi bản triển khai phải công khai mã nguồn. Open design là yêu cầu về **giả định an ninh** của hệ thống: nếu một ngày tài liệu kiến trúc, mã ứng dụng hay định dạng thông điệp bị biết đến, các kiểm soát bảo mật chính yếu vẫn phải có hiệu lực.

Ví dụ:

- Một API quản trị an toàn vì nó **xác thực người gọi và kiểm tra quyền quản trị trên mỗi thao tác**, không phải vì route có tên khó đoán.
- Một chữ ký webhook an toàn vì dùng **thuật toán mật mã đã được phân tích và khóa bí mật được quản lý đúng**, không phải vì hai bên tự nghĩ ra cách đảo thứ tự ký tự mà đối tác khác không biết.
- Một chức năng xuất báo cáo an toàn vì xác minh **người dùng, tenant và quyền trên dữ liệu**, không phải vì URL tải tệp chưa được đưa lên menu.
- Một cơ sở dữ liệu được bảo vệ bằng **mạng, danh tính, quyền và chính sách truy cập**, không phải chỉ vì người ngoài không biết địa chỉ máy chủ.

Một bài kiểm tra tư duy hữu ích:

> **Nếu kẻ tấn công đọc được tài liệu mô tả đầy đủ cơ chế bảo vệ nhưng không có khóa bí mật, quyền hoặc phiên hợp lệ, họ có thể vượt qua kiểm soát không?**

Nếu câu trả lời là “có, chỉ cần biết cách hoạt động”, thiết kế nhiều khả năng đang phụ thuộc vào **security through obscurity** (bảo mật nhờ che giấu).

## 2. Open design không đồng nghĩa với công khai mọi thứ

Một hiểu lầm phổ biến là để làm open design, tổ chức phải đưa mã nguồn, sơ đồ mạng nội bộ, mật khẩu hoặc khóa riêng lên Internet. Điều đó **không đúng**.

Cần phân biệt:

| Nhóm thông tin | Có thể được công khai hoặc review rộng? | Điều cần giữ kín/kiểm soát |
|---|---|---|
| **Thuật toán và giao thức** | Có thể công bố phương pháp, thuật toán, định dạng và quy tắc xác minh để chuyên gia review. | Không dùng tính bí mật của thuật toán làm lớp bảo vệ chính. |
| **Mô hình phân quyền** | Có thể mô tả vai trò, điều kiện cho phép/từ chối và nguyên tắc kiểm tra. | Danh sách đặc quyền thực tế, thông tin cá nhân hoặc cấu hình nhạy cảm chỉ cung cấp theo nhu cầu. |
| **Mã nguồn** | Có thể mở nguồn, review nội bộ hoặc kiểm toán độc lập; không bắt buộc phải public. | Secret, credential, khóa ký, dữ liệu người dùng và thông tin vận hành nhạy cảm không được nhúng vào mã. |
| **Tài liệu API** | Có thể mô tả contract, lỗi, cách xác thực và giới hạn cho đối tác. | Dữ liệu thật, token, khóa, quyền truy cập và chi tiết nội bộ không phục vụ tích hợp. |
| **Sơ đồ kiến trúc** | Nên đủ rõ cho review ranh giới tin cậy và luồng quyền. | IP riêng, thông tin điều khiển hạ tầng và chi tiết có thể làm tăng rủi ro cần phân phối theo quyền. |
| **Khóa mật mã** | Có thể công bố thuật toán, độ dài khóa, quy trình quản lý khóa và public key phù hợp. | Private key, shared secret, seed bí mật, recovery key và credential. |
| **Phát hiện lỗ hổng** | Có chính sách báo cáo, sửa lỗi, xác nhận ảnh hưởng và công bố có trách nhiệm. | Không công khai chi tiết khai thác chưa khắc phục theo cách gây nguy hiểm không cần thiết. |

**Công khai cách xây một ổ khóa khác với trao chìa khóa.** Open design yêu cầu thiết kế không yếu chỉ vì người khác hiểu cơ chế khóa; nó không yêu cầu tiết lộ chìa khóa.

### Phân biệt bí mật chính đáng và bí mật nguy hiểm

- **Bí mật chính đáng:** mật khẩu, private key, token phiên, seed ngẫu nhiên, dữ liệu cá nhân và một số chi tiết cấu hình vận hành. Chúng cần có cơ chế cấp phát, giới hạn quyền, xoay vòng, thu hồi và bảo vệ riêng.
- **Bí mật nguy hiểm nếu trở thành điều kiện duy nhất:** tên URL quản trị, định dạng token tự nghĩ ra, quy tắc “nếu biết tên header đặc biệt thì là admin”, chuỗi ký tự ẩn trong ứng dụng client, thứ tự trường khi tính chữ ký.

Giữ kín một endpoint có thể giúp giảm lượt quét tình cờ, nhưng **không được tính nó là cơ chế xác thực hoặc phân quyền**.

## 3. Mối liên hệ với nguyên lý Kerckhoffs

Trong mật mã học, **nguyên lý Kerckhoffs** nhấn mạnh rằng hệ thống mật mã nên vẫn an toàn ngay cả khi mọi chi tiết của hệ thống, ngoại trừ khóa bí mật, đều được biết tới. Open design mở rộng tư duy này cho **cơ chế bảo vệ hệ thống**: xác thực, phân quyền, kiểm soát truy cập, luồng quản trị và cách hạn chế bề mặt tấn công không được chỉ dựa vào việc che giấu cách vận hành.

Chẳng hạn, khi dùng HMAC-SHA-256 để xác thực thông điệp:

- Cách tính HMAC và thuật toán SHA-256 **không cần bí mật**.
- Bên gửi và bên nhận phải bảo vệ **khóa HMAC** và xác định rõ thông điệp được ký.
- Bên nhận cần kiểm tra chữ ký, đối tượng gửi, thời gian hiệu lực, quyền thực hiện hành động và nguy cơ phát lại.
- Khi khóa bị lộ, **không thể trông chờ thuật toán vẫn bí mật**; phải thu hồi và thay khóa, đồng thời điều tra ảnh hưởng.

Mấu chốt là **tách phần được phép công khai để review khỏi yếu tố cần giữ bí mật theo thiết kế**. Một thuật toán tự tạo có thể trông khó đoán, nhưng nếu bị lộ quy tắc và lập tức không còn an toàn, nó không đáp ứng mục tiêu này.

## 4. Nhận diện security through obscurity

Không phải mọi biện pháp hạn chế thông tin đều vô ích. Rủi ro phát sinh khi nhóm thiết kế xem việc che giấu đó là **bảo vệ đủ dùng**.

| Thiết kế hoặc phát biểu | Vấn đề | Hướng sửa theo open design |
|---|---|---|
| “Đường `/private-admin-9f8c` không ai biết.” | Người ngoài có thể dò hoặc tìm thấy qua log, JavaScript, lịch sử, tài liệu, referrer. | Xác thực mạnh, phân quyền admin, giới hạn mạng và audit; tắt route nếu không cần. |
| “API chỉ được dùng từ ứng dụng di động nên không cần kiểm tra quyền.” | Client có thể bị phân tích, sửa hoặc gửi HTTP trực tiếp. | API xác minh danh tính và quyền trên từng tài nguyên ở server. |
| “JWT được Base64 nên người dùng không đọc được.” | Base64 là mã hóa biểu diễn, không phải mã hóa bảo mật; JWT thường có phần payload có thể đọc được. | Không để secret trong payload; xác minh chữ ký/thuật toán, issuer, audience, expiry và quyền. |
| “Thuật toán mã hóa của chúng tôi không được công bố.” | Độ mạnh chưa được chứng minh; một lỗi thiết kế có thể tồn tại lâu. | Dùng cơ chế mật mã chuẩn, được đánh giá và thư viện duy trì phù hợp. |
| “Chỉ cần ẩn nút Export trong UI.” | Route phía sau vẫn gọi trực tiếp được. | Kiểm tra quyền và phạm vi dữ liệu ở API/worker/storage; không đăng ký tính năng khi tắt. |
| “Cổng DB không có trong tài liệu nên an toàn.” | Dịch vụ vẫn có thể bị phát hiện hoặc tiếp cận từ mạng bị xâm nhập. | Không public cổng không cần, dùng quyền DB tối thiểu và giới hạn kết nối. |
| “Chỉ ai biết tên header đặc biệt mới được duyệt.” | Header có thể sao chép, lộ hoặc suy đoán; không phải danh tính đáng tin. | Gắn quyền duyệt với phiên/danh tính được xác minh và chính sách có thẩm quyền. |

**Đổi tên route hoặc giấu thông tin vẫn có thể là biện pháp phụ trợ** để giảm nhiễu hoặc cung cấp trải nghiệm gọn hơn. Nhưng trong đánh giá rủi ro, hãy thử loại bỏ giả định “không ai biết đường đi” và quan sát liệu kiểm soát thiết yếu có còn tồn tại.

## 5. Open design áp dụng thế nào vào kiến trúc?

Một thiết kế có thể mô tả công khai cơ chế mà vẫn bảo vệ đúng ranh giới:

```mermaid
flowchart LR
    U["Client không tin cậy"] -->|"Request có token"| G["Gateway: lọc lưu lượng"]
    G --> A["API: xác minh danh tính và quyền trên tài nguyên"]
    A -->|"Query theo quyền/tenant"| D[("DB: vai trò giới hạn và chính sách dữ liệu")]
    A -->|"Job có ngữ cảnh đã xác minh"| Q[("Queue")]
    Q --> W["Worker: danh tính riêng và kiểm tra phạm vi"]
    W --> S[("Object storage private")]
    K["Secret manager / identity provider"] -. "Cấp credential theo quyền" .-> A
    K -. "Cấp credential theo quyền" .-> W
```

Những ranh giới quan trọng:

1. **Client → Gateway:** client không đáng tin; biết đường dẫn, schema và thuật toán không cho phép giả danh người khác.
2. **Gateway → API:** API không được mặc định tin một header user/tenant do client tự đặt; phải có cơ chế chứng thực nguồn danh tính và kiểm tra quyền tại điểm tạo tác động.
3. **API → DB:** người dùng cuối và tài khoản DB của ứng dụng có quyền khác nhau; quyền truy cập dữ liệu cần được ràng buộc ở API và có thể bổ sung bằng chính sách DB.
4. **API → Queue → Worker:** message có thể bị lặp hoặc đến từ một nguồn chưa được tin cậy; worker cần kiểm tra phạm vi job và bảo đảm không đọc dữ liệu tenant khác.
5. **Workload → Secret manager:** hiểu cách cấp credential không đồng nghĩa được phép đọc credential; hệ thống phải phân quyền theo danh tính và mục đích.

Thiết kế đạt open design khi **ngay cả người biết sơ đồ trên cũng không thể truy cập trái phép** nếu thiếu danh tính, quyền hoặc bí mật tương ứng. Sơ đồ không thay thế kiểm thử; nó là công cụ giúp xác định nơi cần kiểm tra.

### Không nhầm open design với một cơ chế đơn lẻ

Open design không tự:

- Chống được lỗi triển khai, cấu hình nhầm hoặc lỗ hổng zero-day.
- Chứng minh thư viện mật mã được sử dụng đúng cách.
- Thay thế phân quyền, xác thực, mã hóa, rate limiting, audit và kiểm soát nguồn cấp dữ liệu.
- Bảo đảm mã nguồn mở luôn an toàn hoặc mã nguồn đóng luôn không an toàn.

Open design là **cách đặt giả định** để những lỗi như “kẻ khác biết thuật toán” hoặc “URL đã bị lộ” không trở thành nguyên nhân đủ để vượt toàn bộ phòng vệ.

## 6. Ví dụ xuyên suốt: xác thực webhook theo cơ chế công khai

Một nền tảng thương mại nhận webhook từ đối tác khi trạng thái thanh toán thay đổi. Yêu cầu thiết kế:

- Đối tác có thể biết **chính xác đặc tả** cách ký và kiểm tra thông điệp.
- Kẻ tấn công biết đặc tả đó vẫn không thể tạo thông điệp được chấp nhận nếu không có khóa.
- Việc biết secret của đối tác A không được cấp quyền giả mạo đối tác B.
- Thông điệp đã ký bị chỉnh sửa phải bị từ chối.
- Thông điệp cũ bị gửi lại phải được phát hiện/kiểm soát.
- Dịch vụ nhận phải kiểm tra **quyền đối với giao dịch, tenant và trạng thái nghiệp vụ** trước khi cập nhật dữ liệu.

### Cơ chế yếu: “chữ ký bí mật” tự nghĩ ra

Một phương án thiếu an toàn:

```python
# PHẢN VÍ DỤ: không dùng trong sản phẩm thật.
def weak_signature(body: str) -> str:
    return str(sum(ord(ch) for ch in body) % 10000)
```

Giá trị trên không dùng secret, dễ va chạm và có thể được tính bởi bất kỳ ai. Dù nhà phát triển giấu thuật toán, chỉ cần thuật toán bị biết là đối tượng bất kỳ có thể tạo “chữ ký”. Ngay cả khi thêm một chuỗi bí mật vào phép cộng, cấu trúc tự tạo đó cũng không tự trở thành cơ chế xác thực an toàn.

### Thiết kế theo open design

Giả sử hai bên thống nhất đặc tả công khai:

| Thành phần | Quy tắc |
|---|---|
| Thuật toán | HMAC-SHA-256, đã được sử dụng và phân tích rộng rãi |
| Khóa | Shared secret đủ mạnh, cấp riêng cho từng đối tác qua kênh tin cậy, lưu trong secret manager |
| Dữ liệu được ký | Chuỗi domain separator, timestamp, event ID và **chính xác byte của body** |
| Phản hồi khi chữ ký sai | Từ chối trước khi tạo tác động nghiệp vụ |
| Cửa sổ thời gian | Ví dụ 5 phút, theo chính sách và độ lệch đồng hồ chấp nhận được |
| Chống replay | Lưu event ID hoặc nonce đã xác minh bằng cơ chế lưu có tính nguyên tử và thời hạn phù hợp |
| Quyền nghiệp vụ | Đối tác chỉ được tác động lên tenant, giao dịch và loại sự kiện đã được ủy quyền |
| Thay khóa | Có quy trình rotation/thu hồi và ánh xạ khóa theo danh tính đối tác |

**Đặc tả công khai không tiết lộ khóa.** Thông tin về algorithm, định dạng chữ ký, cửa sổ thời gian và kiểm tra quyền có thể được đối tác kiểm thử, xem xét và phản biện mà không làm mất bảo đảm xác thực.

## 7. Minh họa kỹ thuật: HMAC với cơ chế được mô tả rõ

Ví dụ dùng thư viện chuẩn của Python để minh họa phương pháp ký/xác minh. Bộ mã này **chỉ là lõi xác minh mật mã**, chưa bao gồm HTTP server, lookup secret, kiểm tra quyền đối tác hoặc kho lưu chống replay.

```python
import hashlib
import hmac
import re


def signed_bytes(timestamp: str, event_id: str, raw_body: bytes) -> bytes:
    # Protocol này quy định rõ thứ tự byte, domain separator và encoding.
    return (
        b"webhook-v1\n"
        + timestamp.encode("ascii")
        + b"\n"
        + event_id.encode("ascii")
        + b"\n"
        + raw_body
    )


def sign_webhook(
    key: bytes,
    timestamp: str,
    event_id: str,
    raw_body: bytes,
) -> str:
    return hmac.new(
        key, signed_bytes(timestamp, event_id, raw_body), hashlib.sha256
    ).hexdigest()


def verify_webhook(
    *,
    key: bytes,
    timestamp: str,
    event_id: str,
    raw_body: bytes,
    signature_hex: str,
    current_unix_time: int,
) -> bool:
    # Chỉ nhận định dạng timestamp/ID đã công bố.
    if re.fullmatch(r"[0-9]{1,12}", timestamp) is None:
        return False
    if re.fullmatch(r"[A-Za-z0-9._-]{1,128}", event_id) is None:
        return False
    if re.fullmatch(r"[0-9A-Fa-f]{64}", signature_hex) is None:
        return False

    issued_at = int(timestamp)
    if abs(current_unix_time - issued_at) > 300:
        return False

    expected = sign_webhook(key, timestamp, event_id, raw_body)
    return hmac.compare_digest(expected, signature_hex.lower())
```

Ví dụ kiểm tra hành vi không phụ thuộc vào việc thuật toán bị giấu:

```python
# Dữ liệu và khóa thử nghiệm; KHÔNG dùng khóa ví dụ trong production.
test_key = bytes(range(32))
timestamp = "1800000000"
event_id = "evt-100"
body = b'{"order_id":"o-42","status":"paid"}'
now = 1800000020

signature = sign_webhook(test_key, timestamp, event_id, body)

assert verify_webhook(
    key=test_key,
    timestamp=timestamp,
    event_id=event_id,
    raw_body=body,
    signature_hex=signature,
    current_unix_time=now,
)

# Thay đổi nội dung nhưng giữ chữ ký cũ => phải từ chối.
assert not verify_webhook(
    key=test_key,
    timestamp=timestamp,
    event_id=event_id,
    raw_body=b'{"order_id":"o-42","status":"refunded"}',
    signature_hex=signature,
    current_unix_time=now,
)

# Dùng đúng chữ ký nhưng quá thời hạn => phải từ chối.
assert not verify_webhook(
    key=test_key,
    timestamp=timestamp,
    event_id=event_id,
    raw_body=body,
    signature_hex=signature,
    current_unix_time=1800000500,
)
```

Trong hệ thống thực:

1. Đọc **raw request body** đúng byte như bên gửi đã ký; không parse JSON rồi serialize lại theo thứ tự khác để tính HMAC.
2. Lấy secret theo danh tính đối tác được chỉ định để chọn khóa; **header partner ID dùng để chọn khóa không tự chứng minh danh tính**. Chỉ chấp nhận đối tác đó sau khi chữ ký hợp lệ.
3. Không nhận thuật toán ký từ header do client tự chọn theo cách dẫn tới **algorithm downgrade**; thuật toán hợp lệ được cố định bởi phiên bản giao thức.
4. Sau khi xác minh chữ ký và thời gian, **kiểm tra replay** qua event ID/nonce bằng thao tác lưu có tính nguyên tử. Nếu kho chống replay không khả dụng và bảo vệ đó là điều kiện bắt buộc, xử lý theo chế độ từ chối an toàn.
5. Dù chữ ký hợp lệ, vẫn kiểm tra quyền đối tác đối với **tenant, order ID, loại sự kiện và chuyển trạng thái hợp lệ**. HMAC xác minh thông điệp đến từ bên biết khóa; nó không tự cấp mọi quyền nghiệp vụ.
6. Giới hạn kích thước body, tốc độ yêu cầu và thời gian xử lý; ghi audit phù hợp nhưng **không log shared secret hoặc raw credential**.
7. Có quy trình thay khóa, hỗ trợ chuyển tiếp có kiểm soát và thu hồi khóa cũ; khi khóa bị lộ phải giả định kẻ khác có thể tạo thông điệp hợp lệ.

Đây là sự kết hợp giữa **open design**, **đặc quyền tối thiểu** và **phòng vệ chiều sâu**: mô tả rõ cơ chế không làm mất tính bảo mật vì quyền được ràng buộc bằng khóa, danh tính và phạm vi dữ liệu, với kiểm tra ở nhiều bước.

## 8. Phân tích đe dọa khi giả định thiết kế đã bị biết

Khi review, hãy giả định người kiểm thử có đầy đủ tài liệu về URL, định dạng message, cấu trúc header, luồng xử lý và chính sách. Họ **không có** khóa thật hoặc quyền hợp lệ; mục tiêu là xem cơ chế có cần bí mật nào khác không được quản lý.

| Kịch bản | Giả định của kẻ tấn công | Bất biến cần giữ |
|---|---|---|
| Biết endpoint admin | Biết đầy đủ URL/method/schema của route | Không thể thao tác quản trị nếu không có danh tính và quyền. |
| Biết định dạng token | Đọc được các claim hoặc cấu trúc token | Không thể tự sửa role/tenant và có token được chấp nhận nếu không có chữ ký hợp lệ. |
| Biết thuật toán ký webhook | Tự triển khai HMAC theo đặc tả | Không thể tạo chữ ký hợp lệ nếu không có khóa đối tác tương ứng. |
| Sao chép webhook hợp lệ | Có được một request đã ký trong điều kiện kiểm thử | Không thể phát lại vượt quy tắc thời gian/event ID và gây tác động trùng. |
| Biết tên bucket/object key | Có URL hoặc tên tệp được đoán/quan sát | Không đọc được dữ liệu nếu thiếu quyền hoặc URL ký còn hiệu lực phù hợp. |
| Biết sơ đồ mạng | Biết cổng dịch vụ CSDL và cấu hình phân vùng tổng quát | Không kết nối ngoài mạng cho phép, không truy cập dữ liệu khi thiếu danh tính/quyền DB. |
| Đọc được mã ứng dụng client | Thấy route, thuật toán và giá trị được đóng gói | Không có private key/shared secret máy chủ trong client; backend vẫn kiểm tra quyền. |
| Có một tài khoản ít quyền | Biết chính sách phân quyền và endpoint | Không đọc tenant khác, không tự cấp role hoặc tạo side effect trái phép. |

**Nguyên tắc thử:** không dùng câu “họ sẽ không nghĩ ra cách gọi đường này” làm điều kiện PASS. Nếu ranh giới bị vượt chỉ bằng việc biết thông tin về cơ chế, cần thay đổi thiết kế.

## 9. Open design kết hợp với các nguyên tắc thiết kế an toàn khác

| Nguyên tắc | Cách phối hợp |
|---|---|
| **Mặc định an toàn (secure defaults)** | Endpoint/tính năng nhạy cảm tắt khi không được cấp phép rõ ràng; thiếu cấu hình không chuyển thành “cho phép”. |
| **Đặc quyền tối thiểu (least privilege)** | Người biết giao thức chỉ thực hiện được hành động thuộc quyền đã cấp; service account chỉ truy cập tài nguyên cần thiết. |
| **Phòng vệ chiều sâu (defense in depth)** | Dù gateway hoặc WAF bị lỗi, API/DB vẫn thực thi xác thực, phân quyền và cô lập dữ liệu. |
| **Xử lý lỗi an toàn (fail secure)** | Không xác minh được chữ ký, token, policy hoặc khóa thì từ chối thao tác nhạy cảm, không dùng một “chế độ dự phòng” bí mật dễ đoán. |
| **Phân tách nhiệm vụ (separation of duties)** | Có thể công bố quy trình phê duyệt, nhưng người đề xuất không thể tự duyệt vì kiểm soát gắn với danh tính thật và trạng thái giao dịch. |
| **Giảm bề mặt tấn công** | Không tạo thêm route, listener, tài khoản hoặc quyền chỉ để hỗ trợ cơ chế ẩn; loại bỏ thành phần không cần và kiểm tra sau thay đổi. |

Với open design, biết quy tắc kiểm soát không tự cấp cho ai **khả năng thay đổi quy tắc**. Quyền chỉnh IAM, policy engine, cấu hình gateway, khóa và hệ thống audit cần được bảo vệ, bởi một người có thể vượt cơ chế bằng cách thay đổi chính cơ chế.

## 10. Code review và kiểm thử theo giả định “thiết kế công khai”

### 10.1. Những câu hỏi bắt buộc trong review

Với mỗi cơ chế kiểm soát truy cập hoặc mật mã:

1. **Cơ chế bảo vệ dựa vào điều gì?** Khóa, token, danh tính, quyền trên tài nguyên, chính sách hay chỉ tên đường dẫn/thuật toán kín?
2. **Thông tin nào phải giữ bí mật?** Ai cấp, ai đọc được, lưu ở đâu, luân chuyển và thu hồi ra sao?
3. **Điều gì xảy ra nếu toàn bộ định dạng, schema, mã client và sơ đồ bị lộ?** Kiểm soát nào vẫn có hiệu lực?
4. **Đường đi vòng nào tồn tại?** API nội bộ, worker, queue, cổng quản trị, object storage hoặc backup có cùng mức bảo vệ không?
5. **Lỗi phụ thuộc sẽ ra sao?** Nếu key store, policy engine hoặc nguồn danh tính lỗi, hệ thống có tự cho phép hoặc dùng secret mẫu không?
6. **Đã chọn chuẩn/thư viện phù hợp chưa?** Thuật toán tự tạo có lợi ích thực tế nào so với chuẩn được phân tích, duy trì và kiểm thử?
7. **Ai có quyền sửa chính sách?** Một tài khoản có thể vừa chỉnh policy, vừa tạo credential và tự bỏ qua audit không?

### 10.2. Ma trận kiểm thử minh họa

| ID | Thao tác thử trong môi trường được ủy quyền | Kỳ vọng |
|---|---|---|
| O01 | Gọi endpoint admin khi biết chính xác URL nhưng không có phiên hợp lệ | Từ chối; không tạo side effect. |
| O02 | Sửa claim `role` hoặc `tenant` của token không có quyền ký | Token bị từ chối; không tự nâng quyền. |
| O03 | Tạo chữ ký webhook bằng khóa khác dù biết thuật toán | Bị từ chối. |
| O04 | Sửa một byte body sau khi ký | Chữ ký không hợp lệ; không cập nhật giao dịch. |
| O05 | Gửi lại webhook hợp lệ đã được xử lý | Không tạo tác động lặp trái chính sách; có bằng chứng replay kiểm soát. |
| O06 | Gửi webhook hợp lệ của đối tác A cho giao dịch tenant B ngoài quyền | Bị từ chối dù HMAC hợp lệ. |
| O07 | Không thể đọc khóa từ secret manager hoặc thiếu cấu hình | Không dùng khóa chung/mẫu làm fallback; lỗi được quan sát an toàn. |
| O08 | Gọi trực tiếp backend bỏ qua gateway | Backend vẫn kiểm tra danh tính và quyền, hoặc đường mạng bị chặn. |
| O09 | Thử đọc object bằng key đã biết nhưng không có quyền | Bị từ chối; không dùng tên object làm bí mật duy nhất. |
| O10 | Thu hồi secret/role rồi thử lại theo thời điểm chính sách quy định | Quyền/khóa cũ không còn được chấp nhận. |
| O11 | Đưa tài khoản ít quyền tới endpoint hoặc message của vai trò khác | Không thực hiện chức năng ngoài phạm vi. |
| O12 | Công cụ kiểm tra policy trả dữ liệu lạ/timeout | Không tự diễn giải thành `allow`. |

Với ca O01, một phản hồi `403` là bằng chứng request bị từ chối, nhưng còn cần kiểm tra **DB, queue và log** để chứng minh không có thao tác được khởi tạo trước đó. Với O05, chữ ký HMAC vẫn hợp lệ khi phát lại cùng payload; test chỉ PASS khi cơ chế chống phát lại được triển khai và có bằng chứng phù hợp.

### 10.3. Kiểm thử khả năng thay thế chi tiết triển khai

Một câu hỏi hay trong kiến trúc: “Nếu thay thư viện nhưng vẫn thực hiện đúng giao thức đã công bố, hai bên có tương tác được không?”. Nếu có, cơ chế thường ít phụ thuộc vào mẹo giấu kín trong một bản triển khai cụ thể.

Ví dụ, hai bên có thể tạo **test vector** cho HMAC trên khóa và dữ liệu giả. Điều này giúp phát hiện lỗi encoding, canonicalization hoặc khác biệt giữa các ngôn ngữ mà không cần tiết lộ khóa thật. Dù vậy, tương thích về giao thức **không** tự chứng minh an toàn tổng thể; vẫn phải đánh giá key management, authorization, replay và log.

## 11. Lợi ích, giới hạn và đánh đổi

| Tác động | Lợi ích khi áp dụng đúng | Đánh đổi cần xử lý |
|---|---|---|
| **Review bảo mật** | Người khác có thể đánh giá mô hình, tìm giả định thiếu và đề xuất cải thiện. | Cần tài liệu đủ chính xác, cập nhật; review không thay thế test. |
| **Khả năng tương tác** | Đối tác có thể triển khai giao thức theo đặc tả rõ ràng. | Cần quản lý phiên bản, encoding, thuật toán và sự tương thích. |
| **Bảo trì và đổi công nghệ** | Ít phụ thuộc vào “mẹo” bí mật của một cá nhân hoặc sản phẩm. | Phải kiểm thử thư viện, cấu hình và quy trình thay khóa khi nâng cấp. |
| **Ứng phó sự cố** | Biết rõ cơ chế giúp điều tra đường vượt quyền và phạm vi ảnh hưởng. | Tài liệu vận hành và thông tin nhạy cảm vẫn phải có quyền truy cập phù hợp. |
| **Kiểm soát rủi ro** | Buộc kiểm tra bảo mật dưới giả định đối phương hiểu cách hệ thống hoạt động. | Không loại bỏ mọi lỗ hổng, thông đồng hoặc đánh cắp khóa. |

**Open source và open design không đồng nghĩa.** Dự án mã nguồn mở có thể thực thi kiểm soát sai; sản phẩm mã nguồn đóng vẫn có thể dùng giao thức và cơ chế bảo mật được đánh giá độc lập. Điều quyết định là **thiết kế có phụ thuộc vào bí mật của cơ chế hay không, cách quản lý secret và bằng chứng bảo vệ ranh giới**.

## 12. Tình huống thực hành: API tải báo cáo có đường dẫn “bí mật”

Một SaaS cung cấp báo cáo doanh thu cho nhiều tenant. Bản thiết kế ban đầu:

- API tạo báo cáo ở `POST /api/reports` có xác thực.
- Sau khi xuất xong, hệ thống trả một đường tải `/downloads/private-<random>`.
- Để “giảm truy cập trái phép”, endpoint tải **không kiểm tra phiên**, chỉ kiểm tra đường dẫn khó đoán.
- Worker lưu file trong bucket công khai nhưng tên object dài và ngẫu nhiên.
- Một số log chứa đầy đủ URL tải, được chuyển đến nhiều hệ thống giám sát.
- Quy trình thu hồi quyền người dùng không tác động tới URL đã phát.

**Câu hỏi:** Các lớp bảo vệ nào đang dựa vào việc giữ bí mật URL? Điều gì xảy ra nếu đường dẫn xuất hiện trong log, trình duyệt, thông báo hoặc bị gửi nhầm?

### Phân tích

Một URL có đủ entropy và thời hạn ngắn có thể được thiết kế như **bearer capability** (ai sở hữu URL là có quyền theo phạm vi của URL). Nhưng khi chọn mô hình đó, **URL chính là credential**: phải bảo vệ như secret, giới hạn phạm vi, thời hạn, khả năng thu hồi và đường xuất hiện trong log/referrer. Không được coi đường dẫn bất kỳ, không hết hạn, nằm trên bucket công khai là cơ chế phân quyền an toàn chỉ vì khó đoán.

Nếu sản phẩm yêu cầu người dùng hiện tại có quyền mới được tải báo cáo, cách phù hợp hơn là **kiểm tra danh tính và quyền tại thời điểm tải**, hoặc dùng cơ chế URL ký ngắn hạn có phạm vi rõ ràng, được cấp sau khi xác minh quyền và có chiến lược thu hồi. Cần chọn dựa trên yêu cầu nghiệp vụ, khả năng kiểm tra quyền lại và mức nhạy cảm của dữ liệu.

| Điểm yếu | Thay đổi kiến trúc | Kiểm chứng |
|---|---|---|
| Endpoint tải không kiểm tra quyền | Xác thực và phân quyền theo report/tenant ở điểm cấp quyền tải; cân nhắc kiểm tra lại khi truy cập. | Người không có quyền biết URL vẫn không tải được nếu chính sách đòi xác thực. |
| Bucket public | Chuyển sang storage private; chỉ dịch vụ/tài khoản được ủy quyền truy cập. | Truy cập trực tiếp object không có credential bị từ chối. |
| URL tồn tại vô hạn | Nếu dùng URL ký, giới hạn thời gian và tài nguyên, theo chính sách thu hồi. | URL quá hạn/không đúng phạm vi không hợp lệ. |
| URL lộ qua log | Không log token/signature hoặc URL đầy đủ có credential; kiểm soát log và quan sát. | Log/trace không chứa bí mật trong các ca thành công/thất bại. |
| Quyền bị thu hồi sau khi cấp URL | Xác định rõ mô hình quyền khi tải và khả năng hủy liên kết đã phát. | Test thay đổi quyền trước/sau cấp URL và quan sát hành vi đúng chính sách. |
| Tệp đã tạo trước khi kiểm tra quyền | Kiểm tra trước khi tạo side effect; worker chỉ thực thi job được ủy quyền. | Request sai quyền không tạo báo cáo, message hoặc URL mới. |

**Điểm quan trọng:** nếu hệ thống chủ đích sử dụng URL mang quyền, bí mật là **token có độ ngẫu nhiên, phạm vi và thời hạn được quản lý**, không phải việc giữ kín thuật toán tạo URL hay cấu trúc đường dẫn. Kiểm thử phải giả định người khác biết định dạng URL và đánh giá điều gì xảy ra nếu credential bị lộ.

## 13. Mẫu quyết định kiến trúc (ADR)

> **ADR-SEC-OPEN-01 — Cơ chế xác thực và quyền không phụ thuộc vào bí mật của định dạng**
>
> **Bối cảnh:** Hệ thống tích hợp webhook và tạo link tải báo cáo cho đối tác. Có đề xuất sử dụng thuật toán ký tự tạo và route khó đoán thay cho cơ chế xác thực chuẩn.
>
> **Mục tiêu:** Cơ chế vẫn đáp ứng bất biến bảo mật khi người khác biết giao thức, URL, cách ký và sơ đồ tổng quát; chỉ khóa và credential hợp lệ là vật liệu cần giữ bí mật.
>
> **Phương án:** (A) Giữ thuật toán nội bộ, đường dẫn ẩn; (B) Dùng giao thức đã phân tích, credential riêng và kiểm soát quyền theo đối tượng; (C) Kết hợp đường dẫn khó đoán với cơ chế tiêu chuẩn.
>
> **Quyết định:** Chọn B làm cơ chế chính; nếu dùng đường dẫn khó đoán thì chỉ là lớp phụ hoặc bearer capability có phạm vi, thời hạn và khả năng thu hồi rõ ràng. Mọi thao tác nhạy cảm đều kiểm tra danh tính, hành động và tài nguyên tại điểm thực thi phù hợp.
>
> **Lý do:** Hạn chế phụ thuộc vào bí mật dễ rò rỉ, dễ review, dễ kiểm thử và có quy trình thay khóa/thu hồi.
>
> **Đánh đổi:** Cần secret manager, versioning giao thức, kiểm soát replay và kiểm tra quyền ở nhiều ranh giới; tăng chi phí thiết kế ban đầu nhưng rõ ràng về bảo đảm.
>
> **Rủi ro còn lại:** Khóa bị lộ, cấu hình sai, policy không đầy đủ, lỗi triển khai chữ ký, đường nội bộ đi vòng hoặc token bị phát lại. Cần phòng vệ chiều sâu và test định kỳ.
>
> **Tiêu chí chấp nhận:** Các ca O01–O12 liên quan đạt với bằng chứng; thiếu khóa/policy phải từ chối an toàn; không có secret thực trong code, client hoặc log; quyền trên tệp và dữ liệu được kiểm tra đúng phạm vi.

## 14. Checklist áp dụng open design

Trước khi phê duyệt thiết kế hoặc phát hành:

- [ ] Có mô tả rõ cơ chế xác thực, phân quyền, bảo vệ dữ liệu và giả định tin cậy; không dựa vào tên URL, header hoặc thuật toán kín.
- [ ] Đã hỏi “nếu tài liệu thiết kế, mã client và sơ đồ bị biết thì điều gì ngăn truy cập trái phép?”.
- [ ] Thuật toán/giao thức bảo vệ được chọn theo tiêu chuẩn và khả năng đánh giá phù hợp; tránh tự chế mật mã.
- [ ] Xác định rõ **secret nào thực sự phải giữ kín**, chủ sở hữu, nguồn cấp, thời hạn, quyền đọc và quy trình thu hồi.
- [ ] Không nhúng private key, shared secret hoặc credential máy chủ vào mã public, client, image hay log.
- [ ] Các endpoint và thao tác còn tồn tại đều có xác thực, phân quyền theo hành động/tài nguyên và xử lý lỗi an toàn.
- [ ] Không xem việc ẩn menu, chặn gateway hoặc IP khó đoán là đủ để bảo vệ backend và đường nội bộ.
- [ ] Có kiểm tra chính sách ở worker, queue, database, object storage hoặc nơi tạo side effect khi cần.
- [ ] Nếu dùng URL/token mang quyền (*bearer capability*), phạm vi, entropy, thời hạn, nơi xuất hiện và cơ chế thu hồi được thiết kế cụ thể.
- [ ] Các thông điệp có chữ ký được kiểm tra đúng byte, nguồn khóa, thuật toán, thời gian, chống replay và quyền nghiệp vụ.
- [ ] Có test theo giả định người kiểm thử biết đường dẫn, schema, định dạng token, thuật toán và sơ đồ.
- [ ] Đã thử thiếu credential, chính sách lỗi/timeout, token giả, replay, chéo tenant và quyền bị thu hồi.
- [ ] Có review độc lập, bằng chứng test runtime và ADR về đánh đổi, rủi ro còn lại, người chịu trách nhiệm.
- [ ] Sau thay đổi thuật toán, route, policy hoặc phụ thuộc, cập nhật tài liệu, bài test và cách phát hiện cấu hình sai.

**Kết luận:** Open design không yêu cầu phơi bày mọi thông tin của hệ thống. Nó yêu cầu **không dùng sự bí mật của thiết kế làm nền tảng an toàn**. Hãy xây cơ chế mà người khác có thể hiểu và đánh giá, trong khi chỉ chủ thể có credential và quyền hợp lệ mới thực hiện được hành động. Kết hợp nguyên tắc này với mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu và fail secure sẽ giúp kiến trúc ít phụ thuộc vào những giả định mong manh như “chắc không ai biết đường này”.
