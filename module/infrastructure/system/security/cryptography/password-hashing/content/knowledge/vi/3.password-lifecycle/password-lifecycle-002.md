# Lưu mật khẩu an toàn

## 1. Mục tiêu của bước lưu mật khẩu

Trong **vòng đời mật khẩu**, bước lưu trữ bắt đầu khi người dùng đăng ký, đặt lại hoặc thay đổi mật khẩu. Hệ thống cần giữ lại đủ thông tin để **xác minh một mật khẩu được nhập ở lần đăng nhập sau**, nhưng không tạo ra một kho bí mật có thể dễ dàng bị đọc và dùng trực tiếp nếu cơ sở dữ liệu bị đánh cắp.

Với module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, nguyên tắc cốt lõi là:

> **Không lưu mật khẩu ở dạng rõ và không lưu bản mã có thể giải mã.** Lưu một giá trị được tạo bằng **password hashing / password-based key derivation function (KDF)** chuyên dụng, kèm các thông số cần thiết để xác minh về sau.

Điều này khác biệt với cả mã hóa thông thường lẫn hàm băm nhanh. Mã hóa đối xứng cho phép giải mã khi có khóa; việc hệ thống luôn giữ khóa giải mã của mọi mật khẩu tạo ra một điểm thất bại nguy hiểm. Trong khi đó, các hàm băm nhanh như SHA-256 hoặc SHA-512, dù có thêm salt, thường cho phép thử số lượng phỏng đoán rất lớn mỗi giây trên phần cứng của kẻ tấn công. Thuật toán password hashing như **Argon2id, scrypt, bcrypt hoặc PBKDF2** chủ động làm cho mỗi lần thử mật khẩu tốn thời gian và, với các thuật toán memory-hard, tốn bộ nhớ.

Sau bài này, người học cần có khả năng thiết kế định dạng lưu trữ mật khẩu, chọn thuật toán và tham số chi phí, xử lý salt, đánh giá khi nào nên dùng pepper, tích hợp thư viện xác minh, và lập kế hoạch nâng cấp hash mà không yêu cầu hệ thống biết mật khẩu cũ ở dạng rõ.

## 2. Mô hình đe dọa: hệ thống đang bảo vệ điều gì?

Xét một ứng dụng có bảng người dùng và trường `password_hash`. Khi kẻ tấn công lấy được bản sao bảng này qua lỗ hổng ứng dụng, lỗi cấu hình, bản sao lưu bị rò rỉ hoặc quyền truy cập nội bộ bị lạm dụng, họ có thể thử đoán mật khẩu **ngoại tuyến** bằng phần cứng của mình. Không cần gửi yêu cầu tới endpoint đăng nhập, vì vậy rate limiting, CAPTCHA và khóa tạm thời tài khoản **không giới hạn** số lần họ thử trên dữ liệu đã lấy cắp.

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu khi đăng ký / đổi mật khẩu"]
    B["Thư viện password hashing tạo salt ngẫu nhiên"]
    C["KDF tạo digest với thuật toán và cost"]
    D["Lưu hash được mã hóa cùng version / cost / salt"]
    E["Kẻ tấn công lấy bản sao cơ sở dữ liệu"]
    F["Thử danh sách mật khẩu ngoại tuyến"]
    G["Mỗi lần đoán phải tính KDF với salt và cost tương ứng"]
    H["Mật khẩu yếu / tái sử dụng vẫn có nguy cơ bị đoán"]

    A --> B --> C --> D
    D --> E --> F --> G --> H
```

**Tài sản cần bảo vệ** gồm mật khẩu thật của từng người dùng, khả năng tài khoản bị chiếm tại ứng dụng hiện tại, và các tài khoản ở dịch vụ khác nếu mật khẩu bị tái sử dụng. Tài sản vận hành liên quan là cơ sở dữ liệu người dùng, bản sao lưu, kho bí mật và tài nguyên CPU/RAM của dịch vụ xác thực.

**Giới hạn bảo vệ:** password hashing làm tăng chi phí dò đoán trên dữ liệu hash đã lộ; nó không tự ngăn credential stuffing khi kẻ tấn công đã có đúng mật khẩu, không sửa được mật khẩu yếu, không bảo vệ được mật khẩu bị lấy qua phishing hoặc thiết bị nhiễm mã độc. Những rủi ro đó cần các lớp khác như passkey, MFA, bảo vệ endpoint và phát hiện bất thường.

## 3. Các thành phần của một bản ghi mật khẩu an toàn

Một bản ghi phải giữ được **thuật toán, phiên bản định dạng, tham số chi phí, salt và digest** để xác minh sau này.

| Thành phần | Chức năng | Cần bí mật? |
|---|---|---|
| Thuật toán, ví dụ Argon2id | Quy định hàm biến mật khẩu thành giá trị kiểm chứng | Không |
| Phiên bản và tham số chi phí | Quy định lượng thời gian, bộ nhớ, độ song song hoặc số vòng lặp cần dùng | Không |
| Salt ngẫu nhiên riêng cho mỗi lần tạo hash | Ngăn hai mật khẩu giống nhau tạo cùng kết quả theo cùng cấu hình; vô hiệu hóa bảng tính sẵn dùng chung | Không |
| Digest / kết quả KDF | Giá trị dùng để so với kết quả tính từ mật khẩu được nhập | Phải bảo vệ nhưng không phải bí mật có thể giải mã về mật khẩu |
| Pepper (tùy chọn) | Bí mật phía máy chủ, bổ sung lớp phòng vệ nếu chỉ dữ liệu DB bị lộ | **Có**, lưu riêng khỏi DB |
| Metadata vận hành | Phiên bản chính sách, thời điểm đổi mật khẩu, trạng thái cần nâng cấp | Kiểm soát truy cập và quyền riêng tư theo mục đích |

### Salt là gì và làm gì?

Salt là chuỗi byte **được sinh bằng bộ tạo số ngẫu nhiên mật mã (CSPRNG)**, **mới và độc lập cho mỗi lần tạo hash**. Salt thường được lưu bên cạnh digest, không phải cất trong kho khóa. Các thư viện password hashing uy tín có chức năng tạo salt và đóng gói kết quả sẵn; **ưu tiên cơ chế của thư viện**.

Ví dụ, hai người cùng đặt mật khẩu `Correct-Horse-Example` sẽ nhận hai salt khác nhau, vì vậy hai chuỗi hash lưu trữ khác nhau. Nếu người dùng thay mật khẩu — kể cả trở lại cùng chuỗi ký tự trong môi trường cho phép — hệ thống nên tạo một salt mới. Không dùng email, tên tài khoản, thời gian hệ thống hoặc chuỗi cố định làm salt; chúng có thể dự đoán hoặc lặp lại. Một lựa chọn phổ biến là salt ngẫu nhiên **ít nhất 128 bit** khi thư viện hỗ trợ, nhưng phải tuân theo định dạng của thuật toán/thư viện.

Salt **không biến mật khẩu yếu thành mật khẩu mạnh**. Nếu mật khẩu nằm trong tập phỏng đoán phổ biến, kẻ tấn công vẫn có thể tìm ra; họ chỉ phải thử cho từng salt thay vì áp dụng một bảng kết quả chung.

### Định dạng lưu: nên tự đóng gói không?

Tránh tự ghép các cột/chuỗi tùy ý nếu thư viện cung cấp định dạng chuẩn, tự mô tả. Một ví dụ **minh họa hình thức** của Argon2id theo kiểu PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Trong chuỗi minh họa, `m=65536` biểu thị 65.536 KiB bộ nhớ (64 MiB), `t=3` là số lượt, `p=1` là mức song song. Phần trong `<...>` chỉ là ký hiệu, **không phải giá trị hash chạy được**. Salt và digest được mã hóa để lưu dưới dạng văn bản; ứng dụng không cần giải mã digest thành mật khẩu vì không tồn tại phép giải mã như vậy.

Một schema dữ liệu đơn giản có thể là:

```sql
CREATE TABLE user_credentials (
    user_id          BIGINT PRIMARY KEY,
    password_hash    TEXT NOT NULL,
    password_set_at  TIMESTAMP NOT NULL
);
```

`password_hash` chứa **chuỗi do thư viện tạo ra**, kèm thuật toán và tham số. Không thêm `password`, `password_plaintext` hay `password_encrypted` vào bảng. Dùng kiểu lưu trữ cho phép thay đổi độ dài do thuật toán, encoding hoặc phiên bản; không vô tình cắt bớt hash bằng giới hạn độ dài tùy ý. Với cơ sở dữ liệu phân tán hoặc hệ thống nhiều phương thức xác thực, cần bổ sung quan hệ tài khoản–credential và chính sách cập nhật phù hợp, nhưng nguyên tắc lưu hash không thay đổi.

## 4. Chọn thuật toán: Argon2id, scrypt, bcrypt, PBKDF2

Không dùng `MD5(password)`, `SHA256(password)`, `SHA256(salt || password)` hoặc nhiều lượt SHA thủ công để thay password hashing chuyên dụng. Bản chất của các hàm băm mục đích chung là chạy nhanh; đây là ưu điểm khi kiểm tra toàn vẹn dữ liệu nhưng là nhược điểm khi chống thử mật khẩu ngoại tuyến.

| Thuật toán | Đặc tính chính | Nên chọn khi nào | Lưu ý triển khai |
|---|---|---|---|
| **Argon2id** | KDF memory-hard; kết hợp các ưu điểm phòng vệ trước nhiều kiểu tấn công của họ Argon2 | Thường là lựa chọn mặc định cho hệ thống mới nếu có thư viện phù hợp | Điều chỉnh **memory cost**, **time cost**, **parallelism**; theo dõi CPU/RAM và số verify đồng thời |
| **scrypt** | KDF memory-hard với chi phí bộ nhớ đáng kể | Khi cần phương án memory-hard nhưng môi trường chưa hỗ trợ Argon2id | Chọn và lưu đúng các tham số `N`, `r`, `p` hoặc định dạng tương ứng của thư viện |
| **bcrypt** | Dùng bộ đếm `cost/work factor`, được triển khai rộng | Nâng cấp và duy trì hệ thống hiện hữu tương thích bcrypt | Lưu ý giới hạn đầu vào thường **72 byte**, không nhầm với 72 ký tự; tránh lỗi cắt ngầm hoặc tiền xử lý không an toàn |
| **PBKDF2** | KDF dựa trên PRF/HMAC, tăng chi phí bằng nhiều vòng lặp | Khi yêu cầu tương thích hoặc yêu cầu chuẩn/kiểm định thúc đẩy sử dụng PBKDF2 | Chọn biến thể HMAC và số vòng lặp phù hợp, nhận thức PBKDF2 không memory-hard như Argon2id/scrypt |

**Thứ tự ưu tiên có điều kiện:** ưu tiên Argon2id trong hệ thống mới nếu đáp ứng môi trường, vận hành và yêu cầu tổ chức; scrypt là một phương án thay thế memory-hard. Không cần thay bcrypt/PBKDF2 đang được vận hành tốt một cách vội vàng gây gián đoạn, nhưng cần đánh giá độ mạnh tham số và lộ trình chuyển dần.

Một số yêu cầu tuân thủ có thể cần PBKDF2 trong thư viện/module mật mã đã được thẩm định. **Không mặc định rằng gọi PBKDF2 bằng bất kỳ thư viện nào cũng tự động đáp ứng một chuẩn tuân thủ**: còn phụ thuộc thuật toán HMAC, cấu hình, môi trường chạy và phạm vi đánh giá/kiểm định.

**Đầu vào bcrypt:** một số triển khai chỉ sử dụng tối đa 72 byte mật khẩu. Hai chuỗi khác nhau sau byte thứ 72 có thể bị xem là tương đương nếu phần đuôi bị bỏ qua. Cần kiểm tra rõ cách thư viện xử lý mật khẩu quá dài; từ chối đầu vào không được hỗ trợ bằng thông báo phù hợp hoặc có chiến lược tương thích được thiết kế cẩn thận. Không tự ghép thêm bước SHA-256 trước bcrypt nếu chưa có thiết kế và kiểm thử phù hợp về encoding, binary bytes và backward compatibility.

## 5. Quy trình từ mật khẩu người dùng tới bản ghi lưu trữ

### Khi đăng ký hoặc đổi mật khẩu

1. Nhận mật khẩu qua kết nối được bảo vệ, trên một luồng xử lý có kiểm tra dữ liệu đầu vào. Cho phép người dùng dùng passphrase dài; tránh quy tắc độ phức tạp gây bất lợi nhưng không cải thiện an toàn thực tế.
2. Kiểm tra chính sách mật khẩu hiện hành, ví dụ mật khẩu quá phổ biến hoặc đã biết bị lộ; đảm bảo kiểm tra này không ghi mật khẩu thô vào log hoặc gửi cho bên không được tin cậy.
3. Áp dụng chính sách xử lý Unicode nhất quán nếu có; **không tự động `trim()`, chuyển chữ thường, cắt chuỗi hoặc đổi ký tự** trong một phía của luồng mà phía còn lại không làm. Hạn chế chiều dài theo byte và khả năng chống DoS một cách minh bạch.
4. Gọi thư viện password hashing đã chọn. Thư viện tạo salt ngẫu nhiên mới, tính digest và đóng gói thuật toán, cost, salt, digest vào một chuỗi hash.
5. Lưu chuỗi hash vào đúng bản ghi người dùng trong một giao dịch an toàn; không lưu bản sao mật khẩu rõ vào cơ sở dữ liệu, cache, queue, log, analytics hoặc sự kiện.
6. Chỉ sau khi hoàn tất các kiểm tra bắt buộc khác của quy trình đăng ký/đổi mật khẩu mới tạo hoặc thay đổi trạng thái xác thực tương ứng.

### Khi người dùng đăng nhập

Hệ thống lấy `password_hash` đã lưu, để **chính thư viện** đọc salt/tham số từ chuỗi đó và xác minh mật khẩu được nhập. Nếu đúng, tiếp tục chính sách MFA/rủi ro của luồng đăng nhập. **Không băm mật khẩu lần hai bằng salt mới rồi so chuỗi**: salt mới sẽ tạo kết quả khác. **Không so sánh hash bằng phép so sánh chuỗi tự viết**, vì thư viện xác minh đã xử lý định dạng và phép so sánh theo cách phù hợp.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Authentication service
    participant KDF as Password hashing library
    participant DB as Credential store
    U->>API: Nhập mật khẩu
    API->>DB: Lấy password_hash theo user_id
    DB-->>API: Hash + phiên bản + salt + tham số
    API->>KDF: verify(inputPassword, storedHash)
    KDF-->>API: Khớp / không khớp / hash lỗi
    alt Mật khẩu khớp
        API->>API: Kiểm tra MFA, rủi ro, trạng thái tài khoản
        API-->>U: Cấp phiên sau khi xác thực hoàn tất
    else Không khớp
        API-->>U: Thông báo thất bại chung
    end
```

Nếu tài khoản không tồn tại, một hệ thống có thể xác minh trên dummy hash cấu hình sẵn để giảm khác biệt thời gian, nhưng vẫn phải giới hạn tốc độ và lượng công việc đắt đỏ. Không để thông báo lỗi, response code hoặc thời gian xử lý trở thành cách liệt kê tài khoản.

## 6. Thực hành với Python và Argon2id

Ví dụ sau sử dụng thư viện `argon2-cffi` và **chỉ lưu chuỗi hash trả về**. Đây là đoạn mã xử lý credential, chưa bao gồm API, giao dịch cơ sở dữ liệu, chống tự động hóa hoặc MFA. Mức chi phí được chọn **để minh họa**, phải benchmark và hiệu chỉnh trước khi triển khai.

Cài thư viện qua công cụ quản lý dependency của dự án (package `argon2-cffi`), rồi dùng:

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Chỉ là điểm bắt đầu để benchmark; memory_cost tính bằng KiB.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # 64 MiB cho một tác vụ hash
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_record(new_password: str) -> str:
    # Salt mới do thư viện tự sinh; kết quả chứa cost, salt, digest.
    return hasher.hash(new_password)

def verify_password(
    candidate_password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    """Trả về (đúng mật khẩu, hash nâng cấp nếu cần)."""
    try:
        hasher.verify(stored_hash, candidate_password)
    except VerifyMismatchError:
        return False, None
    except (InvalidHashError, VerificationError):
        # Báo lỗi kỹ thuật theo cách không làm lộ credential trong log.
        # Không mặc định coi bản ghi lỗi là đăng nhập thành công.
        return False, None

    # Chỉ rehash sau khi mật khẩu đã được xác minh thành công.
    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(candidate_password)
    return True, None

# Minh họa giá trị lưu vào DB.
stored = create_password_record("Passphrase-chi-la-vi-du")
ok, upgraded_hash = verify_password("Passphrase-chi-la-vi-du", stored)
assert ok is True
```

Trong ứng dụng thật:

- **Hash khi tạo tài khoản/đổi mật khẩu:** gọi `create_password_record` ở tầng xác thực, sau đó lưu `stored` vào trường `password_hash`.
- **Verify khi đăng nhập:** lấy hash theo tài khoản, gọi `verify_password`; nếu `ok=False`, không cấp phiên. Nếu đúng, vẫn phải hoàn tất các bước MFA/kiểm tra rủi ro cần thiết.
- **Nâng cấp sau xác minh:** nếu `upgraded_hash` khác `None`, cập nhật có điều kiện để không ghi đè một thay đổi mật khẩu đồng thời, ví dụ `UPDATE ... SET password_hash=:new WHERE user_id=:id AND password_hash=:old`. Giá trị hash cũ chỉ làm điều kiện so khớp, không đưa ra giao diện công khai.
- **Xử lý sự cố:** phân biệt mismatch dự kiến và hash lỗi/cấu hình thư viện ở telemetry nội bộ mà không lộ chi tiết cho client; hash bị lỗi cần được điều tra hoặc dẫn người dùng tới đường khôi phục an toàn.
- **Bảo vệ mật khẩu trong bộ nhớ:** Python string không bảo đảm xóa sạch byte ngay lập tức; tối thiểu hạn chế sao chép, tránh giữ trong các object sống lâu và không ghi ra log. Mã production nên tuân thủ khả năng bảo vệ bí mật của runtime và framework.

Điểm cần nhớ là **không có chỗ nào lưu hoặc giải mã mật khẩu rõ**. Việc thay đổi thông số `PasswordHasher` trong tương lai không nhất thiết phá các hash cũ vì thông số cần thiết đã nằm trong chuỗi lưu trữ. Lời gọi `check_needs_rehash` giúp xác định khi nào nên tạo hash mới theo chính sách hiện hành.

## 7. Điều chỉnh cost dựa trên hạ tầng và tải thật

Chi phí hash là một bài toán **cân bằng phòng vệ ngoại tuyến và khả năng phục vụ đăng nhập trực tuyến**.

- **Argon2id:** `memory_cost` quyết định dung lượng nhớ cho mỗi phép tính, `time_cost` quyết định số lượt, `parallelism` ảnh hưởng cách khai thác nhân xử lý. Chúng không chỉ tác động độ trễ mà còn tác động khả năng xử lý đồng thời.
- **scrypt:** tham số CPU/bộ nhớ cùng yếu tố song song phải được hiệu chỉnh như một tập hợp; không đơn giản tăng một tham số mà bỏ qua tổng bộ nhớ tiêu thụ.
- **bcrypt:** work factor tăng thường khiến thời gian tính tăng mạnh; tham số cao quá mức có thể làm cạn CPU khi nhiều người đăng nhập cùng lúc.
- **PBKDF2:** số vòng lặp tăng chi phí CPU; cần chọn số vòng lặp theo hướng dẫn hiện hành và khả năng hệ thống, không dựa vào một con số cố định áp dụng mãi mãi.

### Phương pháp benchmark tối thiểu

1. Đo thời gian hash và verify trên **cùng loại CPU/RAM/container** sẽ dùng trong sản xuất, gồm mức phân vị thường gặp và tải cao.
2. Mô phỏng số lần verify đồng thời hợp lý trong giờ cao điểm, cả trường hợp người dùng gõ sai mật khẩu và có lưu lượng độc hại.
3. Đo **RAM đỉnh, CPU, độ trễ API, số yêu cầu bị xếp hàng/từ chối**. Ví dụ nếu mỗi lần Argon2id dùng 64 MiB thì 200 tác vụ đồng thời riêng phần bộ nhớ KDF có thể cần khoảng **12,5 GiB**, chưa tính ứng dụng và hệ điều hành.
4. Chọn thông số đạt mức bảo vệ phù hợp trong giới hạn vận hành, thêm giới hạn số phép verify đồng thời và chống lạm dụng **trước** khi chạy KDF tốn tài nguyên.
5. Lưu chính sách/phiên bản cấu hình; đo lại định kỳ khi nâng cấp phần cứng, thư viện, hoặc thay đổi yêu cầu an toàn. Có kế hoạch nâng cấp hash theo vòng đời người dùng.

**Không dùng thông số của ví dụ như tiêu chuẩn bất biến.** Tham số an toàn tối thiểu có thể thay đổi theo tốc độ phần cứng và hướng dẫn hiện hành. Hãy đối chiếu tài liệu chuyên môn cập nhật (ví dụ OWASP Password Storage Cheat Sheet và tài liệu thư viện đang dùng) trong giai đoạn QA/triển khai.

**Mẫu chống DoS:** không cho một request chưa được kiểm soát tiêu thụ vô hạn số tác vụ Argon2id. Rate limiting theo nguồn, tài khoản, toàn hệ thống và ngân sách verify giúp bảo vệ dịch vụ trước tấn công quá tải mà không làm KDF yếu đi.

## 8. Pepper: khi nào cần thêm một bí mật phía máy chủ?

**Pepper** là bí mật bổ sung **không được lưu trong cùng cơ sở dữ liệu chứa hash**. Nếu kẻ tấn công chỉ lấy được bản sao DB, việc thiếu pepper có thể khiến họ chưa đủ dữ liệu để tự xác minh mọi phỏng đoán. Pepper là **lớp tùy chọn theo threat model**, không thay salt, không thay KDF đủ mạnh, và không có tác dụng khi kẻ tấn công cũng chiếm được kho bí mật và luồng thực thi liên quan.

| Câu hỏi | Nguyên tắc |
|---|---|
| Pepper nằm ở đâu? | Kho bí mật/KMS/HSM hoặc cơ chế quản lý khóa phù hợp, có phân quyền và theo dõi truy cập riêng |
| Pepper có gắn với một tài khoản? | Thường là bí mật phía hệ thống; phạm vi chia sẻ là quyết định kiến trúc, phải hạn chế vùng ảnh hưởng |
| Dùng pepper bằng cách nào? | Theo mẫu được thư viện/kiến trúc mật mã hỗ trợ; ví dụ dùng HMAC với khóa bí mật ở một bước được thiết kế, tránh tự chế phép nối chuỗi |
| Nếu pepper lộ? | Đánh giá tác động, xoay khóa và lên kế hoạch thay đổi các bản ghi liên quan |
| Nếu mất pepper? | Có thể không xác minh được mật khẩu hiện hữu; yêu cầu thiết kế backup, recovery và rotation an toàn |

**Xoay pepper khó hơn đổi salt hoặc tăng cost.** Vì hệ thống không có mật khẩu rõ của người dùng, không thể tùy tiện tính lại mọi hash với pepper mới. Một số thiết kế cần chấp nhận nhiều phiên bản pepper trong giai đoạn chuyển đổi rồi rehash sau đăng nhập hợp lệ; trường hợp mất/lộ nghiêm trọng có thể phải yêu cầu đặt lại mật khẩu. Trước khi thêm pepper, phải xây dựng quy trình phục hồi và tránh tạo một điểm hỏng duy nhất.

Nếu dùng bcrypt cùng phương án tiền xử lý có pepper, hãy đặc biệt kiểm tra giới hạn độ dài và cách biểu diễn dữ liệu nhị phân của thư viện. Mọi kết hợp giữa HMAC, KDF và khóa bí mật phải dựa trên thiết kế đã được đánh giá, không tự sáng tạo định dạng hoặc thứ tự xử lý trong code ứng dụng.

## 9. Vòng đời của bản ghi hash

Lưu mật khẩu an toàn là một chuỗi trạng thái có thay đổi theo thời gian, không chỉ là thao tác `INSERT`.

| Sự kiện | Hành động với `password_hash` | Điều cần tránh |
|---|---|---|
| Đăng ký tài khoản | Sinh hash từ mật khẩu mới với salt mới và chính sách hiện hành | Ghi nhận mật khẩu rõ trong audit/event |
| Đổi mật khẩu | Xác minh yêu cầu đổi theo chính sách, hash mật khẩu mới với salt mới, lưu thay thế trong giao dịch | Chỉ thay salt mà giữ nguyên digest; gửi mật khẩu qua log hoặc email |
| Quên mật khẩu | Dùng token khôi phục ngẫu nhiên, một lần, hết hạn; sau khi kiểm chứng, tạo hash mới | Gửi lại mật khẩu cũ — hệ thống không được biết mật khẩu cũ |
| Đăng nhập bằng hash cũ | Verify theo thuật toán/chi phí được ghi trong hash, rồi rehash khi cần | Giả định mọi hash cũ đều có cùng tham số với cấu hình mới |
| Di trú từ thuật toán yếu | Nâng cấp dần trên đăng nhập hợp lệ; tài khoản không hoạt động cần đường reset an toàn | “Chuyển đổi” digest cũ sang Argon2id bằng cách hash lại digest, coi đó như hash mật khẩu thật |
| Nghi ngờ mật khẩu đã lộ | Yêu cầu đặt mật khẩu mới hoặc áp dụng xác thực mạnh hơn; đánh giá thu hồi phiên | Tin rằng tăng cost cho cùng mật khẩu đã lộ là đủ |
| Xóa tài khoản theo chính sách | Xóa credential, bản sao và dữ liệu liên quan trong phạm vi chính sách lưu giữ | Để bản rõ mật khẩu trong backup hay nhật ký lâu dài |

### Nâng cấp hash đúng cách

Có hai con đường khác nhau:

1. **Nâng cấp cost/thuật toán sau đăng nhập thành công:** có mật khẩu vừa được người dùng nhập, nên thư viện có thể xác minh hash cũ, rồi tạo hash mới. Dùng cập nhật có điều kiện để xử lý cạnh tranh với đổi mật khẩu ở thiết bị khác.
2. **Buộc đặt lại mật khẩu:** dùng khi hash quá yếu không muốn tiếp tục chấp nhận, khi nghi mật khẩu bị lộ, hoặc khi đã mất điều kiện xác minh bản ghi cũ (ví dụ pepper mất). Không có cách chung để biến hash cũ thành hash mới có cùng sức mạnh bảo vệ mà không cần biết mật khẩu đầu vào.

Khi đổi hoặc đặt lại mật khẩu thành công, xem xét **thu hồi các phiên/token cũ** tùy mô hình rủi ro và chính sách sản phẩm. Không cho thay đổi email, MFA, thiết bị tin cậy hoặc quy trình khôi phục thành đường tắt vượt qua kiểm chứng danh tính.

### Khác biệt giữa lưu mật khẩu và quản lý phiên

Mật khẩu là bằng chứng ban đầu; phiên đăng nhập là quyền truy cập được cấp sau xác thực. Do đó, bảo vệ hash tốt không tự đảm bảo cookie/session an toàn. Hệ thống vẫn cần TLS, cookie bảo mật, thời hạn phiên, bảo vệ token, MFA/passkey khi phù hợp và theo dõi hoạt động đăng nhập bất thường. Khi người dùng đổi mật khẩu, phải định nghĩa rõ chính sách về những phiên đã phát hành.

## 10. Vận hành kho hash và sao lưu an toàn

Password hashing giúp hạn chế hậu quả rò rỉ cơ sở dữ liệu nhưng không thay các kiểm soát dữ liệu cơ bản:

- **Quyền truy cập tối thiểu:** chỉ dịch vụ xác thực và các vai trò vận hành được cấp phép mới có quyền đọc/ghi trường credential. Tách quyền đọc profile công khai khỏi quyền truy xuất hash; chặn hash khỏi API trả về, export người dùng và truy vấn phân tích.
- **Bảo vệ dữ liệu khi lưu và truyền:** TLS giữa các dịch vụ, mã hóa ổ đĩa/backup và quản lý khóa làm giảm nguy cơ lộ kho hash; chúng là biện pháp **bổ sung** cho password hashing.
- **Backup và restore:** backup cũng chứa hash, cần bảo vệ, đặt thời gian lưu giữ và kiểm soát truy cập; kiểm thử khôi phục không làm lộ password hash sang môi trường thử nghiệm không được bảo vệ.
- **Nhật ký và telemetry:** không ghi mật khẩu rõ, chuỗi header chứa credential, OTP, reset token, session token hoặc hash nguyên văn vào log thông thường. Chỉ ghi sự kiện/metadata đã được phân loại và kiểm soát phù hợp.
- **Secret/pepper:** nếu có, vận hành theo nguyên tắc truy cập tối thiểu, vòng đời khóa, theo dõi truy xuất và kế hoạch khôi phục; không nhúng bí mật vào source code hoặc image triển khai.
- **Thư viện:** dùng bản được bảo trì, khóa dependency phù hợp và kiểm thử tính tương thích khi nâng cấp để đảm bảo hash cũ vẫn verify được.

Đội ngũ nên theo dõi: số lượng hash còn thuật toán yếu, tỷ lệ nâng cấp sau đăng nhập, độ trễ verify, số verify đồng thời, RAM/CPU KDF, tỷ lệ lỗi/hash hỏng, và các sự kiện truy cập bất thường vào kho credential. Không cần đo bằng cách thu thập mẫu mật khẩu thật.

## 11. Những lỗi triển khai thường gặp

| Lỗi | Tại sao nguy hiểm | Cách xử lý |
|---|---|---|
| Lưu `password` hoặc mật khẩu có thể giải mã | Chiếm DB hoặc khóa giải mã có thể lộ toàn bộ mật khẩu | Chỉ lưu hash chuyên dụng; không giữ bản rõ |
| Dùng SHA-256/MD5 dù đã thêm salt | Chi phí thử ngoại tuyến quá thấp | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với cost phù hợp |
| Salt cố định hoặc dùng chung | Hai mật khẩu giống nhau cho ra hash giống nhau; dễ dùng kết quả thử chung | Salt ngẫu nhiên mới cho từng hash |
| Tự làm format hoặc thiếu metadata cost | Khó kiểm chứng, di trú và phát hiện hash cũ | Dùng định dạng tiêu chuẩn, lưu phiên bản và tham số |
| Không kiểm tra giới hạn byte của bcrypt | Mật khẩu dài có thể bị cắt, dẫn tới nhập hai chuỗi khác nhau vẫn khớp | Làm rõ chính sách độ dài/encoding và thư viện |
| Chi phí quá thấp | Làm rẻ việc dò đoán trên bản dump | Benchmark và nâng dần theo thiết bị, threat model |
| Chi phí quá cao nhưng không hạn chế đồng thời | Login bị quá tải CPU/RAM khi gặp bot hoặc giờ cao điểm | Điều chỉnh budget KDF, rate limiting, backpressure |
| Rehash với salt mới rồi so hai chuỗi | Xác minh sai do salt khác nhau | Dùng hàm `verify` của thư viện |
| Rehash tất cả hash cũ từ digest đã có | Không tạo được bảo vệ tương đương từ mật khẩu thật | Rehash sau đăng nhập đúng hoặc đặt lại mật khẩu |
| Ghi hash/credential vào log và bản sao dữ liệu rộng rãi | Tăng số nơi có thể bị rò rỉ | Kiểm soát dữ liệu theo quyền và vòng đời |

## 12. Tình huống thực hành

**Đề bài:** hệ thống A dùng bảng `users(id, email, password_hash)`, lưu `SHA256(salt + password)` với salt chung trong biến cấu hình. Đăng nhập trung bình nhanh nhưng đã có một bản sao cơ sở dữ liệu bị sao chép trái phép; nhóm phát triển đề nghị “mã hóa thêm trường password_hash trong DB là đủ”. Hệ thống có lưu lượng cao và không thể buộc tất cả người dùng đổi mật khẩu ngay trong một ngày.

**Phân tích:**

1. Cần điều tra và xử lý rủi ro lộ mật khẩu vì hash hiện tại dùng hàm nhanh và salt chung. Việc mã hóa thêm trường DB có thể bảo vệ một số kiểu rò rỉ về sau nếu khóa an toàn, nhưng **không làm tăng đáng kể chi phí đoán mật khẩu trên bản sao đã bị lộ**.
2. Chuyển chính sách hash cho mật khẩu **mới/được đổi** sang Argon2id với salt riêng và cost đã benchmark. Hệ thống phải biết phân biệt định dạng cũ/mới để xác minh khi chuyển tiếp.
3. Khi một người dùng đăng nhập hợp lệ bằng cơ chế cũ, hệ thống có mật khẩu nhập vào để tạo hash mới với Argon2id, cập nhật có điều kiện. Với người dùng không hoạt động hoặc có nguy cơ cao, có thể yêu cầu đổi mật khẩu qua quy trình an toàn.
4. Kết hợp MFA/passkey, phòng vệ đăng nhập và giám sát dấu hiệu credential stuffing trong thời gian chuyển đổi, vì dữ liệu bị lộ có thể được đem đi thử trực tuyến.
5. Đo độ trễ, CPU/RAM ở giờ cao điểm và kiểm soát đồng thời trước khi áp dụng cấu hình Argon2id cho toàn bộ lưu lượng. Đánh giá cách lưu, xóa và bảo vệ các bản sao lưu chứa hash cũ.

**Câu hỏi tự kiểm tra:**

- Tại sao hai người có cùng mật khẩu vẫn nên có hash lưu khác nhau?
- Vì sao salt có thể nằm cùng cột `password_hash` mà pepper thì không?
- Tại sao việc mã hóa cơ sở dữ liệu không thay thế một KDF đủ mạnh?
- Khi nâng chi phí từ `t=2` lên `t=3`, làm sao xác minh hash cũ?
- Khi nào có thể nâng cấp hash mà không yêu cầu người dùng đặt lại mật khẩu?
- Nếu mỗi verify dùng 64 MiB và hàng trăm phép verify chạy đồng thời, nguy cơ vận hành là gì?

## 13. Checklist áp dụng

Một hệ thống có thể coi là đã xử lý tương đối đầy đủ bước **lưu mật khẩu** khi:

- [ ] Không có mật khẩu rõ hoặc mật khẩu có thể giải mã trong DB, backup, log, queue hay analytics.
- [ ] Password hashing dùng thư viện chuyên dụng, thuật toán phù hợp (ưu tiên Argon2id khi khả thi), tham số đã benchmark.
- [ ] Mỗi lần tạo hash có salt riêng ngẫu nhiên; chuỗi lưu kèm version, thuật toán, tham số và digest ở định dạng do thư viện quản lý.
- [ ] Chính sách độ dài/Unicode, đặc biệt với bcrypt, nhất quán và không cắt ngầm.
- [ ] Có giới hạn số phép verify đồng thời, rate limiting và theo dõi độ trễ/tài nguyên của tầng xác thực.
- [ ] Có kế hoạch nâng cấp hash cũ và đổi mật khẩu khi nghi bị lộ; xử lý cập nhật đồng thời an toàn.
- [ ] Trường hash được bảo vệ bằng quyền truy cập tối thiểu, TLS, backup an toàn và quy định lưu giữ.
- [ ] Nếu dùng pepper, khóa lưu ngoài DB và đã có phương án rotation/recovery.
- [ ] Luồng đăng nhập, đổi mật khẩu và khôi phục tài khoản được kết nối với MFA/risk control/quản lý phiên phù hợp.

**Ghi nhớ:** lưu mật khẩu an toàn có nghĩa là **chỉ lưu bằng chứng có thể kiểm chứng qua một KDF chậm và được cấu hình phù hợp**, cùng salt và metadata cần thiết. Các thông tin này đủ để đăng nhập nhưng làm cho việc dò đoán trên bản sao dữ liệu trở nên đắt đỏ. Bảo vệ tốt còn phụ thuộc chính sách mật khẩu, quản lý bí mật, an toàn cơ sở dữ liệu và phòng vệ luồng xác thực trong suốt vòng đời mật khẩu.
