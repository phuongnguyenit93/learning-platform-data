# Đánh đổi khi dùng pepper để bảo vệ password hash

## 1. Vì sao pepper hấp dẫn nhưng không miễn phí?

Giả sử dịch vụ lưu tài khoản bằng Argon2id, mỗi mật khẩu có salt ngẫu nhiên và tham số chi phí được chọn phù hợp. Một ngày, bản sao bảng `users` bị tải ra ngoài. Kẻ tấn công đọc được salt, tham số và password hash; từ đó họ có thể thử các mật khẩu ứng viên **ngoại tuyến**, không bị giới hạn bởi API đăng nhập.

Một đề xuất phòng thủ là dùng thêm **pepper**: một **khóa bí mật** được giữ **ngoài cơ sở dữ liệu chứa hash**, tham gia vào quy trình tạo và xác minh password hash. Nếu kẻ tấn công **chỉ lấy được database** mà không lấy được pepper, họ có thể bị ngăn kiểm tra trực tiếp mật khẩu ứng viên bằng bản dump.

Tuy nhiên, lợi ích đó đi kèm chi phí thật: phải giữ pepper trong hệ thống bí mật có kiểm soát; ứng dụng cần truy cập khóa để đăng nhập; sự cố mất khóa có thể làm **toàn bộ mật khẩu liên quan không còn xác minh được**; khi cần thay khóa, không thể đơn giản tạo hash mật khẩu mới từ hash cũ mà không biết mật khẩu gốc.

Trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, pepper là **lớp bảo vệ tùy chọn** của quá trình lưu và xác minh mật khẩu. Phải kết hợp với **Argon2id, scrypt, bcrypt hoặc PBKDF2 có salt và work factor phù hợp**, không dùng pepper thay cho một trong các yếu tố đó.

**Câu hỏi trung tâm của bài:** trước những tình huống đe dọa nào pepper tạo lợi ích đáng kể, và khi nào chi phí vận hành, độ phức tạp hoặc khả năng mất khóa làm phương án này không còn phù hợp?

## 2. Phân biệt salt, work factor và pepper

| Thành phần | Có cần bí mật? | Được lưu ở đâu? | Chức năng chính |
| --- | --- | --- | --- |
| **Salt** | Không | Trong chuỗi hash hoặc bản ghi cùng hash | Tạo khác biệt giữa các hash dù người dùng chọn cùng mật khẩu, giảm khả năng tái sử dụng bảng tính sẵn |
| **Work factor** | Không | Tham số thuật toán được lưu cùng hash | Làm **mỗi phép đoán** tốn CPU/bộ nhớ/thời gian |
| **Pepper** | **Có** | Secret manager, KMS/HSM hoặc kho bí mật có ranh giới truy cập tách biệt database | Làm dữ liệu hash **không đủ** để tự xác minh các mật khẩu đoán được nếu chỉ database bị lộ |

Salt thường được sinh độc lập cho **từng password hash** bằng bộ sinh ngẫu nhiên mật mã (CSPRNG). Work factor cần benchmark để cân bằng rủi ro dò đoán ngoại tuyến với khả năng chịu tải. Pepper thường là một khóa bí mật được **chia sẻ giữa nhiều bản ghi**, hoặc chia theo một phạm vi như tenant/nhóm tài khoản theo thiết kế; key ID có thể được lưu công khai, còn **giá trị khóa phải giữ bí mật**.

Ví dụ mô hình khái niệm:

```text
password + pepper bí mật ──> biến đổi có khóa ──> Argon2id(password_input, salt, cost)
                                               └──> password_hash lưu trong database

database: user_id, algorithm, salt, cost, password_hash, pepper_key_id
secret manager/KMS/HSM: pepper key material hoặc thao tác MAC có khóa
```

**Không đồng nhất pepper với salt:** lấy `user_id`, `email`, một salt khác hoặc một biến đặt tên `PEPPER` nhưng lưu ngay trong database không tạo ra lớp bí mật độc lập. **Không đồng nhất pepper với mã hóa mật khẩu:** ứng dụng vẫn chỉ cần kiểm tra mật khẩu; không có yêu cầu giải mã để khôi phục mật khẩu cũ.

## 3. Mô hình đe dọa quyết định giá trị của pepper

Pepper phát huy giá trị rõ nhất khi hệ thống **phân tách quyền đọc database và quyền dùng secret**. Nếu hai quyền luôn đi cùng nhau, lợi ích suy giảm.

| Năng lực kẻ tấn công | Có gì trong tay? | Pepper giúp đến đâu? |
| --- | --- | --- |
| **Lộ bản dump database hoặc backup** | Hash, salt, cost, metadata và các dữ liệu khác, **không có pepper** | Có thể ngăn kiểm chứng mật khẩu ứng viên chỉ từ bản dump, nếu pepper được đưa vào đúng cách |
| **Đọc được database và cấu hình chứa pepper** | Cả hash lẫn khóa | Lớp bảo vệ bổ sung mất tác dụng đáng kể; Argon2id/scrypt với chi phí phù hợp vẫn cần thiết |
| **Chiếm quyền máy ứng dụng hoặc thực thi mã** | Có thể gọi chức năng MAC/KMS, quan sát đầu vào, truy cập phiên hoặc bộ nhớ tùy quyền | Pepper khó tạo ranh giới độc lập nếu ứng dụng bị kiểm soát; phải đánh giá đặc quyền và đường gọi secret thực tế |
| **Đoán mật khẩu qua API đăng nhập** | Chỉ có endpoint công khai | Rate limit, MFA, giám sát là quan trọng; pepper không tự chặn số lần gọi API |
| **Chiếm email khôi phục hoặc token phiên** | Có quyền khôi phục/phiên mà không cần phá hash | Pepper không giải quyết trực tiếp việc chiếm phiên, phishing hay lách MFA |
| **Lộ pepper nhưng chưa lộ database** | Có khóa, không có hash/salt mục tiêu | Chưa đủ để tự dò password hash của tài khoản; nhưng cần điều tra và bảo vệ hash trong tương lai |

Hình dung hai ranh giới truy cập:

```mermaid
flowchart LR
    U["Mật khẩu người dùng nhập"] --> A["Ứng dụng xác thực"]
    A --> K["Dịch vụ dùng pepper: KMS/HSM hoặc secret manager"]
    K --> A
    A --> P["Argon2id / scrypt / bcrypt / PBKDF2"]
    P --> D[("Database: salt, cost, hash, key ID")]
    D --> P
    X["Kẻ tấn công lấy bản dump"] -.-> D
    X -. "Không mặc nhiên có khóa" .-> K
```

Sơ đồ chỉ mô tả **phân tách quyền**. Hệ thống phải kiểm tra thực tế: token quản trị, backup, secret trong biến môi trường, tài khoản CI/CD và quyền của ứng dụng có làm kẻ tấn công từ database dễ dàng lấy luôn pepper hay không.

## 4. Hai họ thiết kế tích hợp pepper và những điều dễ sai

Có nhiều thiết kế peppering; cần lựa chọn cơ chế đã được đánh giá, giữ nguyên công thức trong suốt vòng đời và có kế hoạch nâng cấp. Hai cách thường được thảo luận là **biến đổi có khóa trước password KDF** và **MAC có khóa sau khi tính KDF**.

### 4.1. Pepper trước password hashing (pre-hash pepper)

Một ví dụ khái niệm:

```text
intermediate = HMAC-SHA256(key=pepper, message=domain || password_bytes)
password_hash = Argon2id(intermediate, random_salt, work_factor)
```

Ở đây:

1. `HMAC` dùng **pepper làm khóa**, tạo đầu vào trung gian từ mật khẩu.
2. Argon2id dùng **salt riêng và work factor** để tạo hash cuối cùng.
3. Database chỉ có hash Argon2id, salt, tham số và **ID khóa**. Không lưu pepper hoặc giá trị HMAC trung gian.
4. Khi đăng nhập, hệ thống phải tìm đúng pepper theo ID, biến đổi mật khẩu người dùng vừa nhập bằng HMAC, rồi xác minh với hash đã lưu.

Việc mã hóa đầu vào cần nhất quán: dùng UTF-8, có quy tắc Unicode normalization ổn định nếu sản phẩm áp dụng, tách miền (domain separation) để khóa không bị lạm dụng cho mục đích khác. Không dùng thao tác `SHA256(pepper || password)` tùy tiện thay cho HMAC. Nếu dùng bcrypt, phải kiểm tra kỹ cách tiền xử lý và giới hạn 72 **byte** của nhiều triển khai.

### 4.2. Pepper sau password KDF (post-hash pepper)

Một thiết kế khác tính kết quả KDF rồi dùng HMAC có khóa:

```text
raw_hash = Argon2id(password, random_salt, work_factor)
stored_verifier = HMAC-SHA256(pepper, domain || raw_hash)
```

Để có hiệu quả bảo vệ bản dump, database **chỉ được lưu phần xác minh đã bảo vệ bằng HMAC**, cùng salt/thuật toán/tham số cần tính lại KDF. **Không lưu đồng thời `raw_hash` có thể dùng để thử mật khẩu ngoại tuyến**: nếu lưu như vậy, kẻ tấn công có thể bỏ qua HMAC và so ứng viên với raw hash.

Điều này đòi hỏi cách đóng gói metadata và verify riêng được thiết kế, kiểm tra an toàn; API `PasswordHasher.verify()` vốn mong đợi một chuỗi hash đầy đủ có thể không áp dụng nguyên xi. Ưu tiên thư viện hoặc kiến trúc đã được kiểm chứng. Đừng tự ghép thuật toán rồi tin rằng «có hai lớp hash» luôn tốt hơn.

### Các lỗi thiết kế phổ biến

| Lỗi | Hệ quả |
| --- | --- |
| Để pepper trong cột database, file backup database hoặc source code | Kẻ tấn công lấy dump/ứng dụng có thể có luôn secret |
| Dùng pepper như salt cố định rồi bỏ salt ngẫu nhiên từng hash | Các bản ghi có cùng mật khẩu có thể lộ dấu hiệu trùng và cho phép chia sẻ tính toán |
| Lưu raw KDF output đồng thời với HMAC post-hash | Có thể kiểm tra mật khẩu ngoại tuyến từ raw output, bỏ qua pepper |
| Dùng `SHA256(password || pepper)` không có thiết kế được kiểm chứng | Tăng rủi ro triển khai sai, nhập nhằng định dạng và mục đích |
| Đặt `cost` rất thấp vì «đã có pepper» | Khi pepper bị lộ, password hash yếu bị dò đoán nhanh |
| Hardcode pepper hoặc ghi secret vào log/debug/telemetry | Ranh giới tách biệt không còn giá trị |
| Không lưu key ID/phiên bản khi có nhiều pepper | Khó xác minh mật khẩu cũ và chuyển đổi an toàn |

## 5. Đánh đổi số một: an toàn khi chỉ database bị lộ, nhưng phụ thuộc vào bí mật chung

**Lợi ích:** một database đã lộ không đủ để tự thử các mật khẩu ứng viên khi pepper được giữ ngoài phạm vi truy cập của kẻ tấn công. Đây là lớp giảm thiệt hại đáng giá khi database/backup có nguy cơ bị đọc riêng biệt.

**Chi phí:** pepper trở thành phụ thuộc quan trọng trong đường xác thực. Nếu pepper không còn khả dụng, hash đã lưu không thể được xác minh bình thường. Nếu cùng một pepper phục vụ hàng triệu tài khoản, rủi ro mất hoặc lộ khóa có phạm vi rộng.

| Sự kiện | Chỉ dùng salt + KDF | Có thêm pepper |
| --- | --- | --- |
| Database bị lộ, secret manager an toàn | Có thể thử ứng viên ngoại tuyến, với tốc độ bị hạn chế bởi KDF/cost | Thêm rào cản do thiếu secret nếu triển khai đúng |
| KMS/secret manager tạm thời không khả dụng | Xác minh bằng hash có thể tiếp tục nếu database và dịch vụ sống | Đăng nhập có thể thất bại hoặc trì hoãn; cần fail-closed và xử lý lỗi phù hợp |
| Pepper bị lộ cùng database | Phòng vệ còn lại là KDF/cost và mật khẩu khó đoán | Giá trị bổ sung của pepper đã mất, cần ứng phó sự cố |
| Pepper bị mất vĩnh viễn | Không ảnh hưởng nếu không dùng pepper | Các hash phụ thuộc khóa mất khả năng xác minh; có thể phải yêu cầu người dùng đặt lại mật khẩu |
| Nâng work factor | Cần người dùng đăng nhập hoặc đặt lại để tạo hash mới | Tương tự, đồng thời phải giữ/đổi đúng pepper |

**Pepper là một secret có giá trị cao.** Một secret dùng chung tăng hiệu quả vận hành nhưng tạo điểm tập trung rủi ro. Phân chia pepper theo môi trường hoặc tenant có thể giảm phạm vi tác động, đổi lại tăng số khóa, công việc luân chuyển, phụ thuộc khi xác minh và nguy cơ cấu hình sai.

## 6. Đánh đổi số hai: nơi lưu khóa, độ trễ và khả năng sẵn sàng

Không thể đạt lợi ích «pepper được giữ ngoài database» chỉ bằng cách thêm biến `PEPPER` vào một tệp cấu hình nằm trên cùng máy với database và backup. Phải xác định **ai được đọc hoặc dùng khóa**.

### 6.1. Lựa chọn lưu trữ

| Cách triển khai | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| **Secret manager** với IAM giới hạn | Quản trị secret, truy cập có kiểm soát, giám sát và luân chuyển | Ứng dụng vẫn có thể phải nhận secret vào bộ nhớ; phụ thuộc hạ tầng và backup |
| **KMS/HSM thực hiện HMAC bằng khóa không xuất được** | Hạn chế lộ raw key, hỗ trợ phân quyền và audit thao tác dùng khóa | Mỗi lần verify có thể phát sinh API call, độ trễ, phí, quota; quyền `MAC` bị lạm dụng nếu app bị chiếm |
| **Secret tải về và cache trong bộ nhớ ứng dụng** | Giảm độ trễ và phụ thuộc mạng mỗi lần đăng nhập | Khóa hiện diện trong bộ nhớ tiến trình, core dump và có thể bị trích xuất khi ứng dụng bị chiếm |
| **Biến môi trường/tệp bí mật được quản lý tốt** | Dễ tích hợp một số hạ tầng | Cần xem xét quyền đọc, logging, snapshot, CI/CD và khả năng bị sao chép cùng database |

**Không có lựa chọn nào miễn phí.** KMS/HSM không biến pepper thành bất khả xâm phạm: quyền gọi HMAC có thể trở thành một *oracle* đối với ứng dụng đã bị chiếm, nên vẫn cần IAM, giám sát, giới hạn tốc độ và phân tách mạng. Việc cache khóa trong tiến trình giảm chi phí mạng nhưng làm giảm ranh giới bảo vệ trước lộ bộ nhớ.

### 6.2. Độ trễ và từ chối dịch vụ

Mỗi phép xác minh password hash vốn đã tốn tài nguyên vì Argon2id, scrypt, bcrypt hoặc PBKDF2 có work factor. Nếu thêm một thao tác KMS/HSM từ xa, độ trễ, số yêu cầu, quota và chi phí có thể tăng.

Hãy đo trên đường đăng nhập thật:

1. Thời gian lấy secret hoặc thực hiện MAC, kể cả phân vị độ trễ cao.
2. Thời gian chạy password KDF với cấu hình dự kiến và RAM khi có nhiều verify đồng thời.
3. Số lượt xác minh/giây khi login thất bại tăng đột biến; giới hạn công việc và rate limit để tránh DoS.
4. Trường hợp KMS mất kết nối, khóa bị vô hiệu hóa, quota vượt ngưỡng hoặc phiên bản khóa không tồn tại.
5. Khả năng quan sát sự cố mà **không ghi pepper, mật khẩu hoặc đầu vào trung gian** vào log.

Nếu hạ tầng pepper không sẵn sàng, **không được bỏ qua HMAC hoặc tự động fallback sang nhánh không pepper** để người dùng vẫn đăng nhập. Hệ thống cần báo lỗi dịch vụ tạm thời phù hợp và bảo đảm không phát hành session dựa trên xác minh chưa hoàn tất.

## 7. Đánh đổi số ba: xoay vòng pepper khó hơn xoay vòng nhiều khóa khác

Khi mã hóa dữ liệu có thể giải mã, một số kiến trúc cho phép giải mã và mã hóa lại bằng khóa mới. Nhưng password hashing được thiết kế để **không lấy lại mật khẩu gốc từ hash**. Với cơ chế pepper tham gia tạo password hash, ứng dụng thường **không thể thay pepper và tạo verifier mới của cùng mật khẩu chỉ bằng dữ liệu database**.

### 7.1. Xoay vòng định kỳ

Giả sử hệ thống đang dùng `pepper-v1` và muốn chuyển sang `pepper-v2`:

```mermaid
flowchart TD
    A["Tài khoản có key_id = v1"] --> B["Người dùng đăng nhập"]
    B --> C["Lấy pepper-v1, xác minh hash cũ"]
    C --> D{"Mật khẩu chính xác?"}
    D -->|Không| E["Từ chối, ghi nhận sự kiện phù hợp"]
    D -->|Có| F["Tính verifier mới với pepper-v2, salt mới, cost hiện tại"]
    F --> G["Cập nhật hash và key_id một cách an toàn"]
    G --> H["Đăng nhập theo chính sách MFA/session"]
```

Quy trình:

1. Tạo `pepper-v2` bằng nguồn khóa an toàn trong kho bí mật; chỉ cấp quyền sử dụng cần thiết.
2. Chuyển các lần **đăng ký, đổi và reset mật khẩu mới** sang `pepper-v2`.
3. Với tài khoản cũ, dùng `pepper-v1` để xác minh đúng mật khẩu đã nhập, sau đó **tạo lại hash từ chính mật khẩu vừa xác minh** bằng `pepper-v2` và salt mới.
4. Lưu `key_id` hoặc phiên bản pepper trong metadata; update hash và key ID cùng một transaction hoặc bằng điều kiện tránh ghi đè lần đổi mật khẩu đồng thời.
5. Theo dõi tài khoản còn dùng `v1`; xử lý tài khoản không đăng nhập trong thời gian dài bằng lộ trình đặt lại mật khẩu có xác thực.
6. Chỉ vô hiệu hóa/tiêu hủy khóa cũ sau khi đã giải quyết khả năng xác minh các tài khoản còn phụ thuộc vào nó.

Nếu **mất pepper-v1 trước khi chuyển hết**, những tài khoản còn dùng nó có thể phải đi qua luồng reset. Không được giữ khóa cũ vô thời hạn mà thiếu kế hoạch giảm rủi ro; mỗi phiên bản tồn tại kéo dài thời gian phải bảo vệ.

### 7.2. Khi pepper bị nghi lộ

Đây là tình huống nghiêm trọng hơn xoay vòng định kỳ. Nếu kẻ tấn công có cả pepper cũ và bản dump cũ, họ có thể tiếp tục **dò mật khẩu ngoại tuyến** trên dữ liệu đã lấy, kể cả khi server ngừng dùng khóa đó.

Do đó, thay `pepper-v1` bằng `pepper-v2` **không làm mật khẩu cũ đã lộ trở nên bí mật lại**. Đội ứng phó cần:

- Điều tra phạm vi secret bị lộ, database/hash đi kèm và thời gian kẻ tấn công có khả năng truy cập.
- Thu hồi quyền sử dụng/luân chuyển secret, kiểm tra log truy cập KMS/HSM và đường dẫn ứng dụng/CI/CD.
- Đánh giá bắt buộc **reset mật khẩu** cho tài khoản rủi ro hoặc toàn bộ phạm vi ảnh hưởng; bảo vệ reset bằng token ngẫu nhiên, một lần, thời hạn ngắn.
- Đánh giá nguy cơ mật khẩu bị tái sử dụng ở dịch vụ khác, tăng giám sát đăng nhập, yêu cầu MFA và xử lý phiên/token khi cần.

Nếu khóa bị mất mà **không có dấu hiệu lộ**, đó là bài toán tính sẵn sàng/phục hồi; nếu **khóa bị lộ**, đó còn là sự cố bảo mật. Hai tình huống cần quy trình khác nhau.

## 8. Ví dụ Python: pre-hash HMAC có pepper và Argon2id

Ví dụ sau minh họa một **cấu trúc tích hợp**, không phải ứng dụng production hoàn chỉnh. Mật khẩu được chuyển thành HMAC bằng khóa pepper, sau đó Argon2id dùng **salt ngẫu nhiên riêng cho mỗi hash**. Tham số cost chỉ là giá trị tham khảo, cần benchmark trên môi trường thật.

```python
import hashlib
import hmac
from collections.abc import Callable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; cần benchmark
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

KeyLoader = Callable[[str], bytes]  # Do tầng secret management cung cấp


def to_peppered_input(password: str, pepper_key: bytes) -> str:
    # Domain separation: không tái sử dụng cùng thông điệp cho mục đích khác.
    # Quy tắc mã hóa/normalization phải nhất quán ở create và verify.
    message = b"password-prehash:v1\x00" + password.encode("utf-8")
    return hmac.new(pepper_key, message, hashlib.sha256).hexdigest()


def create_hash(
    password: str, active_key_id: str, load_key: KeyLoader
) -> dict[str, str]:
    pepper_key = load_key(active_key_id)
    intermediate = to_peppered_input(password, pepper_key)
    return {
        "pepper_key_id": active_key_id,
        "password_hash": hasher.hash(intermediate),
    }


def verify_and_maybe_upgrade(
    password: str,
    record: dict[str, str],
    active_key_id: str,
    load_key: KeyLoader,
) -> tuple[bool, dict[str, str] | None]:
    # Server lấy key ID từ metadata đã lưu, không nhận từ client.
    # Lỗi kho khóa phải nổi lên để xử lý "dịch vụ tạm không khả dụng";
    # tuyệt đối không fallback sang kiểm tra KHÔNG pepper.
    pepper_key = load_key(record["pepper_key_id"])
    intermediate = to_peppered_input(password, pepper_key)

    try:
        hasher.verify(record["password_hash"], intermediate)
    except (InvalidHashError, VerificationError):
        return False, None

    needs_upgrade = (
        record["pepper_key_id"] != active_key_id
        or hasher.check_needs_rehash(record["password_hash"])
    )
    if not needs_upgrade:
        return True, None

    # Chỉ thực hiện sau khi mật khẩu đã được xác minh thành công.
    # Lưu password_hash và pepper_key_id mới trong cùng một cập nhật
    # có điều kiện/transaction để không ghi đè thay đổi đồng thời.
    return True, create_hash(password, active_key_id, load_key)
```

**Đọc ví dụ đúng cách:**

- `load_key` tượng trưng cho thành phần được phân quyền dùng secret; **không** truyền pepper qua browser, URL, database hay file cấu hình công khai. Với HSM/KMS khóa không xuất được, có thể thay `load_key` bằng API MAC của kho khóa theo thiết kế tương ứng.
- `pepper_key_id` chỉ là định danh phiên bản, có thể lưu cùng password hash. Pepper thật **không** xuất hiện trong bản ghi.
- `hmac.new(...).hexdigest()` tạo chuỗi 64 ký tự ASCII có độ dài cố định cho đầu vào Argon2id. Nó không cho phép bỏ Argon2id, bỏ salt riêng hoặc giảm chi phí hashing.
- Nếu khóa không tồn tại hoặc kho secret ngừng hoạt động, việc xác minh **không hoàn tất**. Không đánh đồng lỗi hạ tầng với mật khẩu sai trong log vận hành và không cấp session.
- Nếu người dùng cũ từng dùng cách tiền xử lý khác (không pepper, encoding khác, key cũ), phải nhận diện **phiên bản định dạng** để dùng bộ xác minh tương thích rồi nâng cấp sau khi mật khẩu đúng.

**Lưu ý giới hạn:** ví dụ không bao gồm database, giới hạn tốc độ, MFA, CSRF, kiểm soát concurrency, kiểm tra password policy, quản lý vòng đời khóa hoặc xóa dữ liệu nhạy cảm khỏi bộ nhớ. Trong Python, secret đã nạp vào bộ nhớ không thể bảo đảm xóa sạch ngay khi hết tham chiếu; khi cần ranh giới mạnh hơn, cân nhắc MAC qua HSM/KMS. Hãy kiểm tra lựa chọn triển khai với thư viện và đội bảo mật trước khi sử dụng sản xuất.

## 9. Tiêu chí quyết định có triển khai pepper hay không

Để quyết định thực tế, đánh giá **lợi ích giảm thiệt hại khi lộ database** so với **độ phức tạp và phụ thuộc vận hành**.

| Câu hỏi | Dấu hiệu nghiêng về sử dụng pepper | Dấu hiệu cần cân nhắc lại |
| --- | --- | --- |
| Ranh giới truy cập dữ liệu và secret | Có hệ thống KMS/HSM riêng, IAM rõ ràng, backup tách biệt | Database và secret thường bị lấy cùng một quyền/tệp cấu hình |
| Rủi ro tài khoản | Tài khoản giá trị cao, ảnh hưởng lớn khi hash bị lộ | Rủi ro chấp nhận được, đã có lớp kiểm soát mạnh và thiếu hạ tầng secret đáng tin |
| Khả năng sẵn sàng | Có giám sát secret, dự phòng, quota, cơ chế xử lý lỗi an toàn | Kho secret không ổn định, không có phương án khôi phục |
| Rotation | Có thể theo dõi key ID, hỗ trợ nhiều phiên bản, rehash và reset | Không thể chuyển tài khoản lâu không đăng nhập, không có quy trình reset |
| Đội vận hành | Có người sở hữu rõ việc quản lý khóa, audit và sự cố | Secret dễ bị hardcode, log, commit hoặc quên luân chuyển |
| Hiệu năng | Đã benchmark KDF + truy cập pepper ở tải cao | Latency/KMS quota không đáp ứng đăng nhập giờ cao điểm |

Một quyết định «có pepper» **không tự động tốt hơn** nếu khóa bị đặt sai chỗ hoặc không thể phục hồi tài khoản khi mất secret. Một thiết kế không dùng pepper nhưng có Argon2id, salt riêng, chi phí được benchmark, blocklist, MFA và quy trình khôi phục an toàn có thể vận hành đáng tin hơn một thiết kế pepper bị quản lý yếu.

### Ví dụ lựa chọn cho hai hệ thống

**Hệ thống A — cổng quản trị dữ liệu nhạy cảm:** dịch vụ có secret manager độc lập, phân quyền hạn chế, HSM/KMS giám sát được, MFA bắt buộc, yêu cầu khôi phục đã định nghĩa và đội vận hành có quy trình luân chuyển. Pepper có thể bổ sung giá trị đáng kể nếu database hoặc backup bị lộ riêng. Cần benchmark chi phí của MAC và Argon2id, thiết kế keyring và diễn tập mất khóa trước triển khai.

**Hệ thống B — ứng dụng nội bộ nhỏ:** database và ứng dụng chạy chung một máy, cùng tài khoản backup sao chép cả biến môi trường. Pepper được hardcode trong cấu hình. Trong kiến trúc này, «lộ database» có thể thường đi kèm lộ pepper; lợi ích bảo vệ mới rất nhỏ, còn nguy cơ quên key và khóa người dùng tăng. Trước khi thêm pepper, nên cải thiện phân tách quyền, Argon2id/salt/cost, backup, MFA và vận hành secret.

## 10. Checklist vận hành và bài tập

### Checklist triển khai

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| **Bí mật** | Pepper có nằm ngoài database, source, backup database và log không? Ai có quyền đọc/dùng? |
| **Thiết kế mật mã** | Có HMAC/KDF phù hợp, tách miền, encoding ổn định và không lưu verifier không pepper có thể dùng để đoán offline? |
| **Salt/work factor** | Mỗi hash có salt CSPRNG riêng? Argon2id/scrypt/bcrypt/PBKDF2 được benchmark và cấu hình đủ mạnh? |
| **Phiên bản khóa** | Có key ID, metadata định dạng và khả năng verify phiên bản cũ không? |
| **Nâng cấp** | Rehash sau đăng nhập thành công, cập nhật đồng thời hash/key ID và xử lý tài khoản lâu không đăng nhập? |
| **Tính sẵn sàng** | Có dự phòng secret, kiểm tra quota/timeout, giám sát và fail-closed khi key không sẵn sàng? |
| **Sự cố** | Có quy trình xử lý pepper bị lộ, pepper bị mất, database bị lộ và khả năng phải reset mật khẩu? |
| **Luồng đăng nhập** | Rate limit, MFA, quản lý session, thông báo lỗi chung và không log mật khẩu/pepper? |

### Bài tập tình huống

Một dịch vụ có 100.000 tài khoản dùng Argon2id và salt riêng. Đội phát triển muốn thêm một pepper chung. Họ lưu pepper trong biến môi trường trên máy ứng dụng và cấu hình pipeline sao lưu cả database lẫn tệp chứa biến đó. Sau sáu tháng, secret bị lộ, còn 60% tài khoản chưa đăng nhập để nâng cấp hash sang pepper mới.

Hãy trả lời:

1. Khi kẻ tấn công có bản backup, pepper thực sự tạo thêm rào cản nào không? Vì sao?
2. Nếu đội vận hành chỉ thay biến môi trường thành pepper mới ngay lập tức, chuyện gì xảy ra với tài khoản còn dùng key cũ?
3. Vì sao dùng key ID và giữ key cũ tạm thời hỗ trợ nâng cấp, nhưng đồng thời kéo dài rủi ro nếu key cũ đã bị lộ?
4. Thay pepper mà **không đổi mật khẩu** có thể ngăn kẻ tấn công đã giữ pepper cũ và hash cũ tiếp tục đoán offline không?
5. Cần thay đổi kiến trúc sao lưu, phân quyền, rotation và ứng phó sự cố như thế nào để pepper thực sự có ích?

**Gợi ý:** bản backup chứa cả pepper làm mất phần lớn lợi ích trước kiểu tấn công đó. Không thể tự tạo verifier tương đương dưới pepper mới từ hash cũ khi chưa biết mật khẩu. Phải hỗ trợ key cũ khi chuyển đổi có kiểm soát, hoặc yêu cầu reset nếu nghi lộ/mất khóa, đồng thời bảo vệ hạ tầng secret tách biệt và giữ Argon2id đủ mạnh.

### Câu hỏi tự kiểm tra

- Tại sao salt được phép công khai nhưng pepper phải được giữ bí mật?
- Vì sao không nên lưu kết quả Argon2id **không pepper** kèm HMAC của kết quả đó khi dùng thiết kế post-hash?
- Khi KMS tạm ngừng hoạt động, hệ thống có nên bỏ qua pepper để tiếp tục đăng nhập không?
- Cần điều kiện gì để xoay vòng pepper mà không bắt buộc mọi người dùng reset ngay?
- Pepper có làm Argon2id chạy chậm hơn một cách đáng kể không, hay lợi ích của nó đến từ **khóa bí mật không có trong bản dump**?
- Nếu pepper bị lộ cùng hash, những lớp bảo vệ nào vẫn còn tác dụng?

**Điểm cần ghi nhớ:** pepper tăng rào cản trước **lộ password hash mà chưa lộ secret**, nhưng tạo thêm phụ thuộc vào khóa, kho bí mật, khả năng sẵn sàng và cơ chế xoay vòng. Thiết kế tốt cần **salt ngẫu nhiên riêng, password hashing có work factor đủ mạnh, pepper bảo vệ đúng ranh giới, quy trình khôi phục khi mất/lộ khóa, cùng MFA và bảo vệ đăng nhập**. Chỉ thêm một «chuỗi bí mật» vào công thức mà không quản trị được vòng đời của nó sẽ làm tăng rủi ro vận hành.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — peppering, salt, work factor, thuật toán lưu mật khẩu và luân chuyển pepper.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — đặc điểm Argon2id và cấu hình chi phí.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn lưu trữ mật khẩu, secret bổ sung và quy trình xác minh.
