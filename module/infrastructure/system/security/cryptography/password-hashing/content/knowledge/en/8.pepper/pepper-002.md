# Pepper khác salt thế nào?

## 1. Đặt vấn đề: nếu cơ sở dữ liệu password hash bị lộ

Ứng dụng đăng nhập cần xác minh mật khẩu mà không lưu mật khẩu gốc (*plaintext*). Cách làm chuẩn là dùng thuật toán **password hashing** chuyên dụng như Argon2id, scrypt, bcrypt hoặc PBKDF2, kèm salt ngẫu nhiên và tham số chi phí. Nhưng nếu kẻ tấn công lấy được cơ sở dữ liệu, họ cũng thường lấy được salt và hash để thử đoán mật khẩu **ngoại tuyến** (*offline cracking*).

**Pepper** là một bí mật bổ sung do hệ thống quản lý, có thể được dùng cùng password hashing để giảm khả năng thử đoán ngoại tuyến khi **chỉ cơ sở dữ liệu** bị lộ. Trong khi đó, **salt** là giá trị ngẫu nhiên riêng cho mỗi password hash và **được phép công khai**.

Chính sự khác nhau giữa **công khai** và **bí mật**, cùng cách tạo và quản lý hai giá trị, quyết định chúng chống được loại tấn công nào.

> **Thông điệp chính:** Salt ngăn tái sử dụng công sức đoán giữa nhiều bản ghi; pepper buộc kẻ tấn công chỉ có database phải có thêm một bí mật ngoài database mới kiểm tra được ứng viên, nếu được tích hợp đúng. Cả hai **không thay thế** Argon2id hoặc KDF chuyên dụng, mật khẩu khó đoán và bảo vệ luồng đăng nhập.

## 2. Salt là gì?

**Salt** là chuỗi byte ngẫu nhiên được tạo **độc lập cho mỗi lần tạo password hash**. Thuật toán băm mật khẩu xử lý mật khẩu, salt và tham số chi phí để tạo dữ liệu xác minh.

\[
\text{verifier} = \operatorname{PasswordKDF}(\text{password},\text{salt},\text{cost})
\]

Ví dụ, An và Bình vô tình đặt cùng mật khẩu nhưng hệ thống tạo hai salt khác nhau:

~~~text
An:   KDF("cung-mat-khau", salt_A, cost) => hash_A
Bình: KDF("cung-mat-khau", salt_B, cost) => hash_B

salt_A != salt_B   =>   hash_A thường != hash_B
~~~

Salt có hai tác dụng nổi bật:

1. **Giảm khả năng nhận ra mật khẩu trùng nhau** thông qua việc so sánh các giá trị hash giữa tài khoản.
2. **Chống bảng tính trước dùng chung**, gồm rainbow table: một bảng tính hash cho salt của An không dùng trực tiếp cho salt khác của Bình.

Salt **không phải bí mật**. Một bản ghi dạng Argon2id thường chứa luôn tên thuật toán, phiên bản, cost, salt và hash. Kẻ tấn công lấy được cơ sở dữ liệu có thể biết salt nhưng vẫn phải thử từng ứng viên với salt tương ứng. Đó là thiết kế bình thường.

Nên để thư viện password hashing sinh salt bằng bộ sinh ngẫu nhiên mật mã, thường ít nhất **128 bit** theo thiết kế thư viện. Khi người dùng đổi hay đặt lại mật khẩu, tạo salt mới. Khi **xác minh**, dùng lại salt của bản ghi; sinh salt mới ở bước xác minh sẽ tạo hash không khớp.

## 3. Pepper là gì?

**Pepper** là một giá trị **bí mật ở phía hệ thống**, được đưa vào quy trình tính dữ liệu xác minh mật khẩu. Pepper có thể dùng chung cho nhiều người dùng, cho từng nhóm/tenant hoặc theo phiên bản khóa, tùy thiết kế; nó **không cần độc lập ngẫu nhiên cho mỗi bản ghi như salt**.

Pepper phải được tạo từ nguồn ngẫu nhiên mật mã và lưu ở **ranh giới bảo vệ khác với cơ sở dữ liệu chứa password hash**, ví dụ một secret manager, HSM hoặc hệ thống quản lý khóa có kiểm soát truy cập. Không lưu pepper trong cùng bảng password hash, cùng bản sao lưu không mã hóa, trong mã nguồn, ảnh container hoặc file cấu hình được phân phối rộng rãi.

Trong một thiết kế dùng khóa bí mật, có thể hình dung:

~~~text
Mật khẩu + salt riêng + cost
             |
             v
         Argon2id
             |
             v
        KDF output  ----> HMAC với pepper bí mật ----> verifier lưu DB

Pepper bí mật được lấy từ secret manager.
DB chỉ lưu salt, tham số, key ID và verifier đã bảo vệ.
~~~

**HMAC** (*hash-based message authentication code*) là cơ chế xác thực thông điệp dựa trên một khóa bí mật và hàm băm. Trong ví dụ này, pepper đóng vai trò **khóa HMAC**. Điều quan trọng là ứng dụng không lưu thêm một giá trị hash **chưa được bảo vệ bằng pepper**, nếu giá trị đó đủ để kẻ tấn công xác minh mật khẩu độc lập.

Pepper không phải “salt thứ hai” theo nghĩa thay thế salt, và cũng không phải khóa dùng để **giải mã** mật khẩu. Password hashing vẫn là quá trình tạo dữ liệu xác minh một chiều; mật khẩu gốc không được lưu trong cơ sở dữ liệu.

## 4. So sánh salt và pepper

| Tiêu chí | Salt | Pepper |
| --- | --- | --- |
| **Bí mật?** | **Không**; được phép lưu công khai cạnh hash | **Có**; phải được bảo vệ như khóa bí mật |
| **Phạm vi sử dụng** | Riêng cho **mỗi lần tạo hash** | Thường dùng chung theo hệ thống, nhóm hoặc phiên bản khóa |
| **Nguồn tạo** | Bộ sinh ngẫu nhiên mật mã | Bộ sinh ngẫu nhiên mật mã, với đủ entropy để làm bí mật dài hạn |
| **Nơi lưu** | Trong bản ghi hash hoặc metadata cùng DB | Tách khỏi DB, ví dụ secret manager/HSM |
| **Chức năng chính** | Ngăn trùng hash và tái sử dụng bảng tính trước giữa nhiều bản ghi | Tăng bảo vệ khi attacker chỉ đánh cắp DB, chưa có bí mật hệ thống |
| **Attacker biết giá trị?** | Vẫn có thể dùng salt đã biết để thử đoán một bản ghi | Nếu biết cả pepper và hash, lợi thế bảo vệ bổ sung có thể mất |
| **Luân chuyển** | Tạo mới khi đặt/đổi mật khẩu hoặc tái tạo hash | Xoay vòng theo chính sách khóa hoặc khi nghi ngờ lộ |
| **Khi mất giá trị** | Có trong bản ghi nên thông thường vẫn xác minh được | Nếu không còn pepper cần thiết, có thể **không xác minh được** hash cũ |
| **Có thay KDF?** | Không | Không |

Ví dụ: hệ thống lưu 100.000 tài khoản với salt khác nhau và **một pepper phiên bản P1**. Một cuộc tấn công chỉ lấy được DB sẽ gặp các salt công khai nhưng thiếu P1. Tuy nhiên, nếu attacker chiếm được ứng dụng có quyền đọc P1 hoặc có thể dùng một dịch vụ HMAC không giới hạn, mức bảo vệ bổ sung có thể suy giảm đáng kể.

## 5. Mô hình đe dọa: salt và pepper chống được gì?

Một giải pháp phải được đánh giá theo **điều mà kẻ tấn công thực sự sở hữu**.

| Kịch bản | Salt hỗ trợ thế nào? | Pepper hỗ trợ thế nào? | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Chỉ lộ bản sao DB** gồm hash và salt | Hạn chế bảng tính trước chung giữa các bản ghi | Nếu pepper vẫn bí mật và bản ghi được thiết kế đúng, attacker không thể tự kiểm tra ứng viên như thông thường | Dữ liệu khác trong DB vẫn lộ; cần đánh giá mật khẩu yếu và khả năng tồn tại bản sao cũ |
| **Lộ DB và pepper tương ứng** | Vẫn giảm tái sử dụng kết quả giữa các tài khoản | Bảo vệ bổ sung từ pepper đã mất | Dò ngoại tuyến vẫn được; cost Argon2id/scrypt/... và mật khẩu mạnh rất quan trọng |
| **Chỉ lộ pepper** | Không thay đổi | Chưa đủ để tính ra mật khẩu nếu không có verifier/salt của tài khoản | Phải xử lý rò rỉ khóa vì DB có thể bị lộ ở thời điểm khác |
| **Chiếm ứng dụng có quyền dùng pepper** | Salt không ngăn kẻ chiếm quyền thực thi ứng dụng | Secret manager/HSM có thể giới hạn xuất khóa nhưng chưa chắc chặn được lạm dụng quyền gọi | Có thể bị tấn công qua API/HMAC oracle hoặc trộm thông tin đăng nhập lúc xử lý |
| **Đoán trực tuyến qua biểu mẫu** | Không ngăn gửi yêu cầu đoán trực tiếp | Không thay thế giới hạn số lần thử | Cần rate limit, MFA, TLS, phát hiện bất thường |

**Điểm dễ nhầm:** Một HSM có thể giúp khóa khó bị **xuất ra**, nhưng nếu ứng dụng bị chiếm quyền vẫn gọi được HSM để tính HMAC không giới hạn, kẻ tấn công có thể tìm cách dùng nó làm “dịch vụ thử mật khẩu”. Vì vậy cần quản lý quyền gọi, giới hạn tốc độ, kiểm toán và thiết kế giao diện khóa phù hợp.

Khi chỉ lộ DB, pepper được thiết kế đúng có thể làm tấn công đoán ngoại tuyến **không thể thực hiện độc lập bằng dữ liệu DB đó**. Điều này không có nghĩa mọi mật khẩu đã an toàn tuyệt đối hoặc không còn phải yêu cầu đặt lại trong một sự cố.

## 6. Kết hợp pepper với password hashing thế nào?

Có nhiều cách kết hợp pepper, và chúng có **đặc tính bảo mật, tương thích, vận hành khác nhau**. Tránh tự sáng tạo công thức từ các phép nối chuỗi tùy ý.

### 6.1. Bảo vệ đầu ra của KDF bằng HMAC có khóa

Một thiết kế có thể thực hiện:

\[
\begin{aligned}
z &= \operatorname{Argon2id}(\text{password},\text{salt},\text{cost}),\\
t &= \operatorname{HMAC}_{\text{SHA-256}}(\text{pepper},z).
\end{aligned}
\]

Ở đây:

- \(z\) là đầu ra trung gian của password KDF.
- \(t\) là tag HMAC được lưu làm dữ liệu xác minh.
- **Chỉ lưu \(t\), salt, tham số KDF và mã phiên bản pepper**, không lưu \(z\) hoặc chuỗi Argon2id đầy đủ có chứa hash chưa bảo vệ.
- Khi đăng nhập, lấy pepper đúng phiên bản từ kho bí mật, tính lại \(z'\) từ mật khẩu người dùng nhập, rồi so sánh HMAC bằng phép so sánh thời gian ổn định.

~~~mermaid
flowchart TD
    A["Mật khẩu người dùng"] --> B["Argon2id: salt riêng + cost"]
    S["Salt và tham số từ DB"] --> B
    B --> C["Đầu ra KDF trung gian z"]
    P["Pepper bí mật từ secret manager"] --> D["HMAC-SHA-256 với khóa pepper"]
    C --> D
    D --> E["Tag HMAC lưu ở DB"]
    E --> F["Xác minh bằng tính lại + so sánh an toàn"]
~~~

**Lỗi nguy hiểm:** Nếu DB lưu **cả** \(z\) hoặc chuỗi hash Argon2id nguyên bản **và** HMAC bảo vệ \(z\), attacker chỉ cần dùng \(z\) để đoán mật khẩu bằng Argon2id mà không cần pepper. Khi đó, lớp pepper **không còn phát huy đúng mục đích** trong kịch bản chỉ lộ DB.

### 6.2. Pepper ở đầu vào KDF

Một thiết kế khác dùng HMAC có khóa trên mật khẩu làm bước tiền xử lý, sau đó đưa kết quả vào Argon2id:

\[
u=\operatorname{HMAC}_{\text{SHA-256}}(\text{pepper},\operatorname{UTF8}(\text{password})),
\qquad
\text{verifier}=\operatorname{Argon2id}(u,\text{salt},\text{cost}).
\]

Cách này cũng có thể ngăn attacker chỉ có DB tự xác minh ứng viên nếu pepper vẫn bí mật. Tuy nhiên, nó đặt ra các câu hỏi về định dạng byte, chuẩn hóa Unicode, cách di chuyển thuật toán, sự tương thích với thư viện và quản lý khóa. Không tự nối chuỗi kiểu `pepper + password` rồi mặc định là an toàn như HMAC có khóa.

Một số triển khai Argon2 cấp thấp hỗ trợ đầu vào bí mật chuyên biệt, nhưng các API thông dụng không nhất thiết bộc lộ tham số đó. **Không tự đoán** rằng API password hashing đang sử dụng hỗ trợ pepper nếu tài liệu thư viện không xác nhận.

### 6.3. Khi nào nên dùng pepper?

Pepper là lớp **tùy chọn**. Nó hữu ích khi ứng dụng có thể quản lý bí mật ngoài DB một cách đáng tin cậy, vận hành được quy trình xoay vòng, backup/khôi phục và đáp ứng sự cố. Nếu không có khả năng quản trị bí mật và quyền gọi, thêm pepper có thể tạo rủi ro **không xác minh được mật khẩu** hoặc có thêm điểm phụ thuộc trong đăng nhập.

Ưu tiên trước tiên luôn là salt đúng cách và password KDF chuyên dụng với tham số cost phù hợp. Pepper chỉ tăng cường bảo vệ, không “sửa” một hệ thống đang lưu MD5/SHA-256 trực tiếp hoặc cho phép mật khẩu quá phổ biến.

## 7. Ví dụ Python: Argon2id kết hợp pepper đúng nguyên tắc

Ví dụ dưới đây trình bày cách **lưu tag HMAC thay vì lưu đầu ra KDF chưa có pepper**. Thư viện `argon2-cffi` cung cấp API cấp thấp `hash_secret_raw()` cho đầu ra byte; `hmac` trong Python dùng khóa bí mật và `compare_digest()` để so sánh tag.

Code nhận pepper qua tham số từ thành phần quản lý bí mật ở máy chủ. **Không hardcode pepper thật**, không trả pepper cho client và không đưa nó vào DB. Cấu hình cost trong ví dụ chỉ nhằm minh họa: cần benchmark trên hạ tầng thật.

~~~python
# Cài đặt: pip install argon2-cffi
import base64
import binascii
import hashlib
import hmac
import secrets
from argon2.low_level import Type, hash_secret_raw

# Chỉ là cấu hình ví dụ, không áp dụng máy móc cho mọi hệ thống.
MEMORY_KIB = 65536   # 64 MiB
TIME_COST = 3
PARALLELISM = 1
SALT_BYTES = 16
RAW_HASH_BYTES = 32


def derive_raw(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=TIME_COST,
        memory_cost=MEMORY_KIB,
        parallelism=PARALLELISM,
        hash_len=RAW_HASH_BYTES,
        type=Type.ID,
    )


def create_record(password: str, pepper: bytes, pepper_id: str) -> dict:
    salt = secrets.token_bytes(SALT_BYTES)
    raw = derive_raw(password, salt)
    tag = hmac.new(pepper, raw, hashlib.sha256).digest()

    # Không lưu raw: kẻ tấn công có DB sẽ dùng được raw để dò ngoại tuyến.
    return {
        "scheme": "argon2id-hmac-sha256-v1",
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "tag_b64": base64.b64encode(tag).decode("ascii"),
        "pepper_id": pepper_id,  # Chỉ là định danh, không phải bí mật.
        "m_kib": MEMORY_KIB,
        "t": TIME_COST,
        "p": PARALLELISM,
    }


def verify_record(password: str, record: dict, get_pepper) -> bool:
    # Chỉ chấp nhận format/cost do ứng dụng hỗ trợ để tránh đầu vào
    # tùy ý buộc server dùng quá nhiều tài nguyên.
    if record.get("scheme") != "argon2id-hmac-sha256-v1":
        return False
    if (record.get("m_kib"), record.get("t"), record.get("p")) != (
        MEMORY_KIB, TIME_COST, PARALLELISM
    ):
        return False
    try:
        salt = base64.b64decode(record["salt_b64"], validate=True)
        stored_tag = base64.b64decode(record["tag_b64"], validate=True)
        if len(salt) != SALT_BYTES or len(stored_tag) != 32:
            return False
        pepper = get_pepper(record["pepper_id"])  # Secret manager / HSM.
    except (KeyError, ValueError, TypeError, binascii.Error):
        return False
    if pepper is None:
        return False  # Lỗi hạ tầng bí mật cần báo và giám sát riêng.

    raw = derive_raw(password, salt)
    expected_tag = hmac.new(pepper, raw, hashlib.sha256).digest()
    return hmac.compare_digest(expected_tag, stored_tag)
~~~

**Cách dùng trong ứng dụng:** lúc tạo mật khẩu, lấy `pepper_id` đang hoạt động và `pepper` tương ứng từ bộ quản lý khóa, rồi gọi `create_record()`. Khi đăng nhập, đọc bản ghi từ DB, gọi `verify_record()` với callback chỉ chạy ở server để lấy pepper đúng phiên bản, sau đó mới xét MFA và cấp phiên.

**Giới hạn của ví dụ:** Mã cố định một cấu hình Argon2id và không triển khai chính sách nâng cấp cost, chuẩn hóa Unicode, quản lý nhiều phiên bản, xử lý lỗi hạ tầng đầy đủ, timeout, chống lạm dụng hay giao dịch cập nhật DB. Ứng dụng thực tế cần định dạng record có version được kiểm soát, hỗ trợ các cấu hình cũ trong danh sách cho phép và xử lý quyền/khả dụng của secret manager. Không xem lỗi không lấy được pepper là “sai mật khẩu” ở lớp giám sát vận hành; phía người dùng có thể nhận thông báo chung nhưng hệ thống cần ghi nhận lỗi dịch vụ riêng mà không lộ bí mật.

### Vì sao phải kiểm tra cả cấu hình chi phí và phiên bản?

Record có metadata để xác minh trong tương lai, nhưng không được tin vô điều kiện những giá trị như `m_kib` hoặc `t` lấy từ dữ liệu không đáng tin cậy. Kẻ tấn công có quyền sửa DB có thể cố đặt cost cực lớn để gây cạn bộ nhớ/CPU. Ở hệ thống thực, bộ xác minh chỉ nhận **cấu hình cho phép** theo phiên bản/thuật toán và từ chối mọi tham số ngoài giới hạn.

## 8. Vòng đời pepper: lưu giữ, phân quyền và xoay vòng

Salt có thể được tạo lại khi rehash. **Pepper thì khác**: nếu mất bí mật cần để xác minh bản ghi cũ, hệ thống có thể không kiểm tra được mật khẩu đó nữa, dù người dùng vẫn nhớ đúng mật khẩu.

Một kế hoạch quản lý pepper tối thiểu gồm:

1. **Sinh khóa:** tạo pepper từ nguồn ngẫu nhiên mật mã (ví dụ ít nhất 256 bit cho khóa HMAC-SHA-256), không dùng câu tự đặt, tên dịch vụ hay biến môi trường chứa giá trị mẫu.
2. **Lưu trữ tách biệt:** dùng secret manager, HSM hoặc kho khóa với phân quyền chặt, mã hóa khi lưu và khi truyền, giám sát truy cập; không đặt cùng ranh giới truy cập và bản sao lưu với DB.
3. **Quyền tối thiểu:** chỉ tiến trình xác thực cần được dùng đúng phiên bản pepper; giới hạn quyền đọc/xuất và quyền sử dụng khóa theo chức năng, môi trường, tenant khi phù hợp.
4. **Định danh phiên bản:** lưu `pepper_id` trong DB để xác định khóa cần dùng. Mã này không phải bí mật và không được dùng thay khóa.
5. **Xoay vòng có kế hoạch:** tạo pepper mới, dùng cho mọi bản ghi mới; duy trì khả năng xác minh phiên bản cũ trong giai đoạn chuyển đổi được kiểm soát.
6. **Kiểm toán và giám sát:** theo dõi truy cập khóa, số lần gọi HMAC/xác minh, lỗi không tìm thấy khóa, và bất thường; không ghi pepper, mật khẩu hay dữ liệu trung gian vào log.
7. **Backup/khôi phục:** bảo đảm có quy trình khôi phục khóa phù hợp, được thử nghiệm và phân quyền; mất hoàn toàn pepper cũ có thể buộc người dùng đặt lại mật khẩu.

### Xoay vòng có thể diễn ra mà không biết mật khẩu cũ không?

Với thiết kế **chỉ lưu HMAC tag của đầu ra KDF**, việc đổi pepper **không thể thực hiện đúng cho một tài khoản chỉ từ tag cũ** nếu không có mật khẩu (hoặc đầu ra KDF trung gian vốn không nên được lưu). Đặc tính này là một phần của mục tiêu bảo vệ.

Phương án phổ biến:

- Tạo khóa phiên bản **P2** làm khóa hiện hành; từ đó mọi mật khẩu mới được bảo vệ bằng P2.
- Với tài khoản còn dùng **P1**, xác minh bằng P1 khi người dùng đăng nhập hợp lệ.
- Ngay sau khi xác minh thành công, tạo record mới bằng **mật khẩu người dùng vừa nhập**, salt mới, cost hiện hành và P2; cập nhật có điều kiện để tránh ghi đè một lần đổi mật khẩu khác.
- Giữ P1 trong kho khóa trong thời gian chuyển đổi có kiểm soát, rồi hết hạn; tài khoản không đăng nhập trong thời gian đó cần luồng **đặt lại mật khẩu**.

~~~mermaid
flowchart TD
    A["Tài khoản còn pepper_id = P1"] --> B["Nhập mật khẩu khi đăng nhập"]
    B --> C["Xác minh bằng P1 từ kho bí mật"]
    C --> D{"Xác minh thành công?"}
    D -->|"Không"| E["Từ chối / xử lý giới hạn đăng nhập"]
    D -->|"Có"| F["Tạo salt mới, Argon2id + HMAC với P2"]
    F --> G["Cập nhật record có kiểm tra phiên bản"]
    G --> H["Từ lần sau xác minh bằng P2"]
~~~

Nếu pepper P1 **đã bị lộ cùng với bản sao cơ sở dữ liệu**, việc chỉ xoay sang P2 **không xóa được khả năng dò dữ liệu cũ** mà attacker đã giữ. Cần xử lý sự cố, cân nhắc buộc đặt lại mật khẩu, thu hồi phiên có nguy cơ, sửa nguyên nhân rò rỉ và thông báo theo chính sách.

Nếu pepper P1 **bị mất** nhưng vẫn còn dữ liệu DB bảo vệ bằng P1, không thể lấy lại mật khẩu từ HMAC tag. Không nên tạo đường “bỏ qua pepper” để người dùng đăng nhập. Thay vào đó, dùng quy trình khôi phục/đặt lại mật khẩu an toàn qua phương thức xác minh độc lập.

## 9. Salt, pepper và chi phí tính toán phối hợp ra sao?

Trong hệ thống password hashing an toàn, các yếu tố giải quyết những bài toán khác nhau:

| Yếu tố | Câu hỏi nó giải quyết |
| --- | --- |
| **Mật khẩu/passphrase khó đoán** | “Một ứng viên của attacker có dễ trùng với bí mật thật không?” |
| **Salt ngẫu nhiên, riêng cho mỗi hash** | “Có thể dùng chung bảng hash đã tính trước cho nhiều bản ghi không?” |
| **Argon2id/scrypt/bcrypt/PBKDF2 và cost phù hợp** | “Mỗi lần thử ứng viên tiêu tốn bao nhiêu tài nguyên?” |
| **Pepper bí mật, lưu tách khỏi DB** | “Khi chỉ lộ DB, attacker có đủ dữ liệu để tự kiểm tra ứng viên không?” |
| **Rate limit, MFA và giám sát** | “Làm sao hạn chế attacker thử trực tiếp ở cổng đăng nhập?” |
| **Nâng cấp hash, đặt lại và thu hồi phiên** | “Khi tham số đã yếu hoặc bí mật đã lộ, làm sao loại bỏ quyền xác thực cũ?” |

Pepper **không tăng entropy của mật khẩu do người dùng chọn**. Nếu có cả DB và pepper, attacker vẫn có thể thử các mật khẩu phổ biến; khi đó chi phí của Argon2id/scrypt/bcrypt/PBKDF2 và độ khó đoán thực tế của mật khẩu là rào cản chính.

Ngược lại, một mật khẩu rất dài không phải lý do để lưu trực tiếp `SHA256(password)` hoặc dùng mã hóa đối xứng có thể giải mã mật khẩu. Password hashing, salt và quản lý vòng đời vẫn cần thiết.

## 10. Sai lầm triển khai thường gặp

**“Pepper là salt bí mật của từng user.”** Không chính xác. Salt cần riêng và được lưu công khai; pepper là bí mật ở một ranh giới bảo vệ khác, thường có phạm vi rộng hơn. Có thể thiết kế khóa riêng từng nhóm/tài khoản, nhưng điều đó kéo theo chi phí quản lý khóa, không phải định nghĩa thông thường của salt.

**“Chỉ cần thêm pepper rồi bỏ salt.”** Sai. Nếu không có salt riêng, các bản ghi có cùng mật khẩu vẫn có thể trùng dữ liệu xác minh; việc dùng chung kết quả tính trước có thể trở nên thuận lợi khi pepper bị lộ.

**“Có thể lưu cả Argon2 hash gốc và HMAC của hash đó để tiện tra cứu.”** Nguy hiểm. Argon2 hash gốc có thể cho phép đoán mật khẩu mà **không cần biết pepper**, khiến lớp bảo vệ bí mật bị bỏ qua.

**“Đặt pepper ngay trong cùng bảng users và gọi là secret.”** Sai. Kẻ đánh cắp DB lấy cả pepper, và ranh giới bảo vệ tách biệt không còn.

**“Pepper làm hash chậm nên không cần tăng cost.”** Sai. Pepper thường chỉ thêm một phép xử lý có khóa tương đối rẻ, không thay thế cơ chế dùng thời gian/bộ nhớ của password KDF.

**“Có thể xoay pepper bằng cách tính HMAC trên tag cũ.”** Không đạt tính chất xác minh mật khẩu gốc theo thiết kế trên. Cần tái xử lý mật khẩu sau khi xác minh hợp lệ hoặc yêu cầu đặt lại.

**“HSM giữ khóa thì máy chủ bị chiếm vẫn an toàn tuyệt đối.”** Sai. Kẻ chiếm quyền ứng dụng vẫn có thể gọi dịch vụ sử dụng khóa nếu quyền không được giới hạn và giám sát thích hợp.

**“Chỉ cần đổi pepper sau sự cố là mật khẩu đã lộ an toàn trở lại.”** Sai. Nếu attacker có bản sao hash **và** khóa cũ, họ vẫn có thể dò dữ liệu đã lấy. Cần chính sách xử lý sự cố và có thể buộc đặt lại mật khẩu.

## 11. Checklist thiết kế trước khi triển khai

- [ ] Tạo salt ngẫu nhiên độc lập cho **mỗi** password hash bằng thư viện đáng tin cậy.
- [ ] Dùng password KDF phù hợp; ưu tiên Argon2id khi điều kiện cho phép, hoặc scrypt/bcrypt/PBKDF2 theo yêu cầu hệ thống.
- [ ] Benchmark tham số cost trên hạ tầng thật, tính cả nhiều đăng nhập đồng thời và nguy cơ làm cạn CPU/RAM.
- [ ] Chỉ thêm pepper khi có kho bí mật và quy trình vận hành đáp ứng được yêu cầu.
- [ ] Pepper được sinh ngẫu nhiên với entropy cao, bảo vệ theo quyền tối thiểu và **tách khỏi DB/bản sao lưu của DB**.
- [ ] Không lưu một hash không có pepper có thể dùng làm verifier độc lập nếu mục tiêu là chống dò đoán chỉ từ DB.
- [ ] Định danh rõ phiên bản pepper; giới hạn thuật toán và cost được chấp nhận từ metadata bản ghi.
- [ ] Xác minh bằng API mật mã thích hợp, dùng so sánh tag thời gian ổn định, không ghi password/pepper/dữ liệu trung gian vào log.
- [ ] Có quy trình đổi, mất và lộ pepper, bao gồm bản ghi chưa chuyển đổi, tài khoản không hoạt động và reset password.
- [ ] Bảo vệ luồng đăng nhập trực tuyến bằng TLS, rate limit, MFA và phát hiện bất thường.
- [ ] Nếu có sự cố DB+pepper cùng bị lộ, coi các bản hash cũ là còn có thể bị dò và kích hoạt quy trình ứng phó phù hợp.

## 12. Câu hỏi tự kiểm tra

1. **Salt và pepper khác nhau cơ bản ở điểm nào?** Salt là giá trị công khai, ngẫu nhiên và riêng cho mỗi hash; pepper là bí mật hệ thống cần quản lý tách khỏi DB.
2. **Vì sao salt không cần bí mật?** Chức năng của nó là làm mỗi bản ghi có phép tính riêng, ngăn tái sử dụng kết quả tính trước; attacker biết salt vẫn phải thử từng ứng viên.
3. **Tại sao lưu cả Argon2 raw hash và HMAC tag khiến pepper mất tác dụng trước rò rỉ DB?** Vì attacker có thể dùng raw hash để xác minh mật khẩu đoán thử mà không cần HMAC key.
4. **Nếu attacker có cả database và pepper thì có còn cần Argon2id không?** Có. Chi phí KDF và độ khó đoán của mật khẩu trở thành lớp phòng vệ rất quan trọng.
5. **Xoay pepper với những tài khoản chưa đăng nhập lại ra sao?** Giữ phiên bản cũ trong giai đoạn chuyển đổi có kiểm soát hoặc yêu cầu đặt lại mật khẩu; không thể tái tạo tag mới từ tag cũ nếu không có dữ liệu đầu vào cần thiết.
6. **Pepper bị mất hoàn toàn, có nên bỏ qua lớp pepper để xác minh không?** Không. Phải dùng quy trình khôi phục an toàn; bỏ qua sẽ phá mô hình bảo vệ.
7. **Vì sao có pepper vẫn cần MFA và rate limit?** Vì pepper chủ yếu giảm thiệt hại trong kịch bản lộ DB, không ngăn việc thử trực tiếp qua endpoint đăng nhập.

**Ghi nhớ:** **Salt** là yếu tố **ngẫu nhiên, riêng từng hash và không cần giấu**; **pepper** là **bí mật bổ sung do hệ thống quản lý và lưu tách khỏi cơ sở dữ liệu**. Kết hợp đúng hai yếu tố với password KDF, cost phù hợp và quy trình quản lý khóa có thể giảm thiệt hại do lộ password hash, nhưng không loại bỏ nhu cầu mật khẩu mạnh, bảo vệ đăng nhập và xử lý sự cố.
