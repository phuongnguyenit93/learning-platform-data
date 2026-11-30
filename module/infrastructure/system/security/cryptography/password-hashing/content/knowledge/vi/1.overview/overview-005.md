# Password hashing trong authentication

> **Chương:** Bức tranh tổng thể
>
> **Phạm vi học phần:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

## 1. Password hashing nằm ở đâu trong authentication?

Trong hệ thống dùng mật khẩu, **authentication (xác thực)** là quá trình kiểm tra người đăng nhập có chứng minh được quyền kiểm soát tài khoản hay không. Password hashing giải quyết một phần rất cụ thể của quá trình đó: **lưu dữ liệu để xác minh mật khẩu về sau mà không cần lưu mật khẩu gốc**.

Khi tạo tài khoản hoặc đổi mật khẩu, máy chủ chạy một hàm *password hashing* chuyên dụng trên mật khẩu và lưu kết quả. Khi đăng nhập, máy chủ dùng hàm **verify** của cùng thư viện để kiểm tra mật khẩu người dùng vừa nhập với giá trị đã lưu. Nếu xác minh thành công, hệ thống mới tiếp tục các bước như kiểm tra MFA, thiết lập phiên đăng nhập và áp dụng chính sách truy cập.

Ví dụ, An chọn mật khẩu `VungSang#2048`. Cơ sở dữ liệu không nên chứa chuỗi đó mà chứa một bản ghi dạng sau (chỉ là minh họa cấu trúc, không phải hash thực có thể xác minh):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-đã-mã-hóa>$<kết-quả-hash-đã-mã-hóa>
```

Bản ghi này thường chứa **tên thuật toán, phiên bản, tham số chi phí, salt và kết quả hash**. Salt và tham số không cần giữ bí mật. Chính việc kẻ tấn công phải thử đoán mật khẩu qua một phép tính tốn tài nguyên mới làm cho password hashing hữu ích.

### Luồng tổng thể

```mermaid
flowchart TD
    A["Đăng ký hoặc đổi mật khẩu"] --> B["Thư viện tạo salt ngẫu nhiên và hash mật khẩu"]
    B --> C["Lưu hash kèm thuật toán và tham số vào CSDL"]
    D["Đăng nhập qua HTTPS"] --> E["Kiểm tra giới hạn yêu cầu và tìm tài khoản"]
    E --> F["Đọc hash đã lưu hoặc hash giả lập cho tài khoản không tồn tại"]
    F --> G{"Verify mật khẩu hợp lệ và tài khoản tồn tại?"}
    G -- "Không" --> H["Thông báo xác thực thất bại chung"]
    G -- "Có" --> I{"Thông số hash đã cũ?"}
    I -- "Có" --> J["Tạo hash mới và cập nhật an toàn"]
    I -- "Không" --> K["Kiểm tra MFA/chính sách rồi cấp phiên"]
    J --> K
```

| Thời điểm | Dữ liệu server xử lý | Việc cần làm |
| --- | --- | --- |
| Đăng ký/đổi mật khẩu | Mật khẩu vừa nhận qua kênh TLS | Tạo salt riêng và hash bằng thuật toán chuyên dụng; chỉ lưu hash. |
| Đăng nhập | Mật khẩu vừa nhập và chuỗi hash đã lưu | Gọi `verify(password, stored_hash)`; thư viện đọc salt và tham số từ hash để kiểm tra. |
| Xác minh thành công | Kết quả xác minh và cấu hình hash hiện tại | Có thể nâng cấp hash; sau đó kiểm tra các lớp bảo vệ khác và cấp phiên. |
| Xác minh thất bại | Kết quả sai hoặc tài khoản không hợp lệ | Trả thông báo chung, áp dụng giới hạn tốc độ, không tiết lộ tài khoản có tồn tại hay không. |

**Điểm mấu chốt:** Không cần và cũng không nên “giải mã hash” khi đăng nhập. Hệ thống phải xác minh mật khẩu ứng viên bằng API phù hợp với thuật toán đã dùng.

## 2. Password hashing bảo vệ trước mối đe dọa nào?

Giả sử kẻ tấn công lấy được bảng `users` chứa email và hash mật khẩu. Tình huống này cho phép chúng tiến hành **dò đoán ngoại tuyến (offline password guessing)**: thử hàng triệu hoặc hàng tỷ mật khẩu ứng viên trên hạ tầng của chính chúng, không phải gửi yêu cầu đến API đăng nhập. Rate limiting ở website không chặn được các phép thử ngoại tuyến ấy.

Một hash thông thường như `SHA-256(password)` được thiết kế để tính **rất nhanh**. Tính nhanh là ưu điểm khi kiểm tra tính toàn vẹn tệp, nhưng lại là nhược điểm nghiêm trọng khi lưu mật khẩu: kẻ tấn công có thể thử nhiều ứng viên trong thời gian ngắn, đặc biệt bằng GPU hoặc phần cứng chuyên dụng.

Password hashing chuyên dụng kết hợp những cơ chế sau:

1. **Salt ngẫu nhiên, riêng cho từng bản ghi:** khiến hai tài khoản dùng cùng mật khẩu vẫn có chuỗi hash khác nhau; hạn chế dùng bảng hash tính sẵn và dùng lại kết quả tính toán giữa các tài khoản.
2. **Chi phí có thể cấu hình (work factor):** khiến mỗi lần thử mật khẩu tốn CPU và/hoặc bộ nhớ; các thuật toán như Argon2id, scrypt còn cố tình sử dụng nhiều RAM để hạn chế lợi thế của phần cứng song song.
3. **Định dạng lưu giữ thông số:** cho phép verifier tiếp tục kiểm tra các hash cũ sau khi hệ thống thay đổi cấu hình, rồi nâng cấp chúng khi có mật khẩu hợp lệ.

Salt **không phải khóa bí mật** và không thay thế mật khẩu mạnh. Nếu tài khoản đặt mật khẩu quá phổ biến, kẻ tấn công vẫn có thể đoán đúng. Hashing làm tăng chi phí mỗi phép đoán, chứ không biến mật khẩu yếu thành mật khẩu mạnh.

### Phân biệt với các kỹ thuật khác

| Kỹ thuật | Mục đích chính | Phù hợp để lưu mật khẩu đăng nhập? |
| --- | --- | --- |
| **Password hashing** (Argon2id, scrypt, bcrypt, PBKDF2) | Tạo giá trị một chiều, có salt và chi phí tính toán cao để xác minh mật khẩu. | **Có.** Đây là lựa chọn đúng. |
| **Hash thông thường** (SHA-256, SHA-512, MD5) | Băm nhanh dữ liệu, kiểm tra toàn vẹn hoặc làm thành phần của giao thức khác. | **Không**, kể cả khi chỉ băm nhiều lần một cách tự chế. |
| **Mã hóa đối xứng** (ví dụ AES) | Mã hóa và giải mã dữ liệu khi có khóa. | **Không nên dùng** thay cho password hashing: nếu khóa lộ, mật khẩu có thể bị giải mã hàng loạt. |
| **HMAC** | Xác thực tính toàn vẹn/thông điệp bằng khóa bí mật. | **Không dùng riêng lẻ** làm cơ chế lưu mật khẩu; có thể là thành phần của PBKDF2 hay thiết kế pepper được kiểm soát. |

## 3. Bốn thuật toán cần phân biệt

| Thuật toán | Đặc điểm | Khi nào chọn | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, kết hợp các đặc điểm của Argon2i và Argon2d để cân bằng khả năng chống dò đoán và chống một số kiểu tấn công kênh kề. | **Ưu tiên cho hệ thống mới** khi môi trường và thư viện hỗ trợ. | Cấu hình bộ nhớ `m`, số lượt `t`, mức song song `p`; dự trù RAM theo số lượt xác minh đồng thời. |
| **scrypt** | Memory-hard, dùng CPU và RAM theo tham số `N`, `r`, `p`. | Lựa chọn tốt khi Argon2id chưa sẵn có. | Chọn tham số theo thư viện, cân nhắc bộ nhớ và tải đồng thời. |
| **bcrypt** | Thuật toán lâu đời, được hỗ trợ rộng rãi; điều chỉnh chi phí bằng cost factor. | Duy trì hệ thống hiện hữu hoặc khi các lựa chọn mới chưa phù hợp. | Nhiều triển khai có giới hạn **72 byte** đầu vào; ký tự Unicode có thể chiếm nhiều byte. Cần hiểu rõ hành vi từ chối/cắt ngắn của thư viện, tránh tự chế tiền xử lý. |
| **PBKDF2-HMAC** | Dùng PRF (thường HMAC-SHA-256) lặp nhiều lần; chủ yếu tạo chi phí CPU, không memory-hard như Argon2id/scrypt. | Khi có yêu cầu tương thích nền tảng hoặc tuân thủ FIPS với triển khai đã được thẩm định. | Dùng số vòng lặp đủ cao theo hướng dẫn hiện hành; đánh giá lại định kỳ. |

Không có một bộ thông số tối ưu cho mọi hệ thống. Ví dụ, một triển khai Argon2id có thể bắt đầu đánh giá từ `m=19456 KiB` (19 MiB), `t=2`, `p=1` theo mức tham khảo trong OWASP Password Storage Cheat Sheet; hệ thống có nguồn lực phù hợp có thể chọn mức cao hơn sau khi đo đạc. Ví dụ lập trình ở phần sau dùng `m=65536 KiB` (64 MiB), `t=3`, `p=1` để minh họa rõ các tham số, **không phải cấu hình bắt buộc**.

Khi cân nhắc thuật toán, hãy ưu tiên thư viện mật mã được duy trì tốt và API `hash`/`verify` chính thức. Không tự ghép một hàm băm, salt và vòng lặp thành “thuật toán mật khẩu” riêng.

## 4. Salt, pepper và cách lưu trữ

### Salt

**Salt** là chuỗi byte ngẫu nhiên, được sinh bằng bộ tạo số ngẫu nhiên an toàn, riêng cho mỗi lần tạo hash. Với cùng mật khẩu, hai lần gọi `hash()` cần trả về hai chuỗi hash khác nhau. Thư viện password hashing hiện đại thường **tự tạo và nhúng salt vào chuỗi kết quả**; ứng dụng không cần tạo thủ công hay lưu salt trong cột riêng.

```text
Tài khoản A: password = p; salt = salt_A  => hash_A
Tài khoản B: password = p; salt = salt_B  => hash_B
                                  hash_A != hash_B
```

Không dùng một salt cố định cho tất cả người dùng, không suy salt từ email hoặc user ID, và không lấy một salt mới mỗi lần `verify` vì điều đó khiến giá trị cần so sánh thay đổi. Khi xác minh, thư viện đọc **salt gốc nằm trong chuỗi hash đã lưu**.

### Pepper (tùy chọn)

**Pepper** là bí mật dùng chung được quản lý **bên ngoài cơ sở dữ liệu** (chẳng hạn qua secret manager/HSM). Nếu được thiết kế đúng, pepper có thể bổ sung một lớp bảo vệ khi riêng bảng dữ liệu bị lộ. Tuy nhiên, pepper làm phức tạp việc phân phối bí mật, xoay vòng khóa và khôi phục tài khoản; không thể thay thế salt hay thuật toán hashing có chi phí cao. Chỉ triển khai khi đã thiết kế rõ việc xoay vòng, quyền truy cập, sao lưu và tình huống bí mật bị lộ.

### Lưu gì trong cơ sở dữ liệu?

Thông thường một cột `password_hash` kiểu chuỗi đủ dài có thể lưu toàn bộ định dạng PHC, ví dụ:

```text
users(id, email, password_hash, password_changed_at, ...)
```

Các giá trị cần bảo vệ là **mật khẩu gốc và các bí mật bổ sung**. Hash cũng là dữ liệu nhạy cảm: chỉ dịch vụ xác thực được truy cập, giới hạn quyền đọc bảng, mã hóa bản sao lưu thích hợp và không đưa hash vào log/API. Không gửi hash về trình duyệt để trình duyệt tự xác minh.

## 5. Thực hành Python với Argon2id

Ví dụ dùng Python 3.10+ và thư viện `argon2-cffi`:

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# memory_cost tính bằng KiB: 65536 KiB = 64 MiB cho mỗi phép hash.
# Cần benchmark và điều chỉnh theo tài nguyên của dịch vụ thực tế.
password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_for_storage(password: str) -> str:
    """Gọi khi tạo tài khoản hoặc đổi mật khẩu; thư viện tự sinh salt."""
    return password_hasher.hash(password)


def verify_and_maybe_rehash(password: str, stored_hash: str) -> tuple[bool, str | None]:
    """Trả (xác minh thành công, hash mới nếu cần nâng cấp)."""
    try:
        password_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if password_hasher.check_needs_rehash(stored_hash):
        return True, password_hasher.hash(password)

    return True, None
```

Ứng dụng chỉ lưu chuỗi từ `hash_for_storage`; **không lưu `password`**. Hàm `verify` dùng thuật toán, salt và tham số đã mã hóa bên trong `stored_hash`. `check_needs_rehash` kiểm tra hash có khác cấu hình hiện tại hay không; nếu cần, mật khẩu vừa xác minh được dùng để tạo hash mới với salt mới.

Phần ghép với cơ sở dữ liệu có thể diễn giải bằng pseudocode:

```text
ĐĂNG KÝ:
    kiểm tra chính sách mật khẩu và giới hạn kích thước input
    encoded_hash = hash_for_storage(password)
    INSERT user(password_hash = encoded_hash)

ĐĂNG NHẬP:
    áp dụng giới hạn tốc độ và tải đồng thời trước phép hash tốn tài nguyên
    user = tìm tài khoản theo định danh đã chuẩn hóa
    encoded_hash = user.password_hash nếu user tồn tại,
                   ngược lại dùng một dummy hash hợp lệ đã chuẩn bị sẵn
    ok, upgraded_hash = verify_and_maybe_rehash(password, encoded_hash)
    nếu user không tồn tại hoặc ok == false:
        ghi nhận thất bại, trả lỗi chung "Thông tin đăng nhập không hợp lệ"
    nếu upgraded_hash khác null:
        UPDATE users SET password_hash = upgraded_hash
        WHERE id = user.id AND password_hash = encoded_hash
    hoàn tất bước xác thực bổ sung (MFA, kiểm tra trạng thái tài khoản)
    tạo/luân chuyển session ID an toàn, trả session cookie
```

Điều kiện `AND password_hash = encoded_hash` giúp việc ghi hash mới hoạt động an toàn khi nhiều yêu cầu đăng nhập hoặc đổi mật khẩu diễn ra đồng thời: cập nhật chỉ thành công nếu hash trong DB vẫn là bản vừa xác minh. Nếu cập nhật không ảnh hưởng bản ghi nào, ứng dụng không nên ghi đè giá trị mới hơn. Dummy hash hỗ trợ giảm khác biệt xử lý giữa tài khoản tồn tại và không tồn tại; vẫn cần giới hạn tốc độ và tránh trả thông tin nhận diện tài khoản qua thời gian phản hồi hay nội dung thông báo.

### Kiểm chứng nhanh hành vi đúng

```python
first = hash_for_storage("MotMatKhauDuDai#2026")
second = hash_for_storage("MotMatKhauDuDai#2026")

assert first != second  # Salt khác nhau.
assert verify_and_maybe_rehash("MotMatKhauDuDai#2026", first)[0]
assert not verify_and_maybe_rehash("SaiMatKhau", first)[0]
```

Trong ứng dụng thật, mật khẩu không được ghi ra console, telemetry, log, hoặc exception. Đoạn code kiểm chứng chỉ dùng chuỗi thử nghiệm tự đặt, không dùng mật khẩu người dùng thật.

## 6. Chọn work factor để vừa an toàn vừa vận hành được

Tăng chi phí hashing gây tác động **cả cho kẻ tấn công lẫn server hợp lệ**. Argon2id dùng ba tham số quan trọng:

| Tham số | Ý nghĩa | Tác động vận hành |
| --- | --- | --- |
| `memory_cost` (`m`) | Bộ nhớ sử dụng cho một phép hash, tính theo KiB trong ví dụ `argon2-cffi`. | Tăng chi phí phần cứng của attacker nhưng tiêu thụ RAM dịch vụ. |
| `time_cost` (`t`) | Số lượt xử lý trên vùng nhớ. | Tăng thời gian xử lý/CPU cho mỗi phép hash. |
| `parallelism` (`p`) | Số lane xử lý song song. | Ảnh hưởng mức tận dụng CPU và thời gian chạy; phải cân đối với tổng tải đồng thời. |

Để cấu hình có cơ sở:

1. **Đặt mức an toàn khởi điểm** theo hướng dẫn đáng tin cậy và thư viện được duy trì; đừng mặc định dùng thông số quá thấp chỉ vì thử nghiệm chạy nhanh.
2. **Benchmark trên cấu hình triển khai thật**: đo độ trễ xác minh ở tải bình thường và tải cao, CPU, RAM, số phép hash chạy song song và mức tải tối đa chấp nhận được.
3. **Giới hạn tài nguyên trước khi verify**: rate limit theo IP/tài khoản/tín hiệu rủi ro, hàng đợi hoặc semaphore cho phép hash, giới hạn kích thước request và độ dài mật khẩu đầu vào để tránh làm cạn tài nguyên.
4. **Ghi lại chính sách và lịch rà soát**: tăng chi phí khi phần cứng/cường độ tấn công thay đổi; theo dõi latency và lỗi tài nguyên sau nâng cấp.

Ví dụ: ở cấu hình 64 MiB cho mỗi phép Argon2id, **40 phép chạy đồng thời có thể yêu cầu khoảng 2,5 GiB RAM chỉ cho bộ nhớ hashing**, chưa tính bộ nhớ của ứng dụng, cơ sở dữ liệu hay overhead. Nâng mức bảo vệ mà bỏ qua concurrency có thể khiến endpoint đăng nhập trở thành mục tiêu từ chối dịch vụ.

Đừng xử lý vấn đề tải bằng cách chuyển về `SHA-256(password)`; hãy điều chỉnh concurrency, hạn mức yêu cầu và cấu hình thuật toán trên số liệu đo được.

## 7. Nâng cấp hash khi hệ thống phát triển

Sau vài năm, hash lưu trữ có thể dùng cost factor thấp hơn chính sách hiện tại hoặc thuật toán cần loại bỏ. Vì mật khẩu gốc không được lưu, dịch vụ **không thể tự tính lại hash mới cho mọi tài khoản** chỉ từ hash cũ. Cách triển khai phổ biến là **rehash khi đăng nhập thành công**:

1. Đọc hash đang lưu, xác định thuật toán và tham số từ định dạng của nó.
2. Verify mật khẩu nhập vào **theo thuật toán/chi phí cũ của bản ghi**. Nếu thất bại, không có cơ sở để nâng cấp.
3. Nếu thành công và hash không còn phù hợp, tính hash mới từ **mật khẩu vừa nhập**, bằng thuật toán/chính sách mới và salt mới.
4. Lưu hash mới bằng cập nhật có điều kiện để tránh ghi đè thao tác đổi mật khẩu đồng thời; sau đó thực hiện phần còn lại của luồng đăng nhập.

Khi chuyển từ bcrypt hoặc PBKDF2 sang Argon2id, verifier phải có khả năng đọc các định dạng cũ trong giai đoạn chuyển tiếp. Các tài khoản lâu không đăng nhập có thể phải nâng cấp lúc đăng nhập tiếp theo hoặc thông qua quy trình đặt lại mật khẩu. **Không hash trực tiếp chuỗi hash cũ rồi xem nó như hash của mật khẩu gốc**: đó là dữ liệu khác và không giải quyết việc xác minh mật khẩu người dùng.

Nếu cơ sở dữ liệu đã bị lộ, việc rehash đơn thuần chưa đủ để xử lý rủi ro mật khẩu đã bị đoán. Phản ứng sự cố có thể cần thu hồi phiên, buộc đổi mật khẩu, rà soát tài khoản bị ảnh hưởng và củng cố các lớp phòng vệ khác tùy mức độ lộ lọt.

## 8. Bảo vệ toàn bộ luồng đăng nhập

Password hashing bảo vệ dữ liệu mật khẩu **khi lưu trữ** và giảm tác hại khi hash bị đánh cắp. Hệ thống vẫn phải bảo vệ các tình huống tấn công **trực tuyến** và phiên đăng nhập sau xác thực:

- **Bảo vệ dữ liệu trên đường truyền:** chỉ nhận mật khẩu qua HTTPS/TLS; không đưa mật khẩu vào URL, log, phân tích sự kiện hoặc thông báo lỗi.
- **Chặn dò đoán trực tuyến:** giới hạn tốc độ theo nhiều tín hiệu, phát hiện credential stuffing, thực thi backoff/challenge theo rủi ro và tránh khóa tài khoản vô hạn để kẻ xấu gây từ chối dịch vụ.
- **Giảm account enumeration:** dùng thông báo thất bại thống nhất; tránh lộ tài khoản tồn tại qua response body, status code hoặc chênh lệch thời gian rõ rệt. Dummy hash có thể hỗ trợ, nhưng không thay thế rate limiting.
- **Giữ nguyên mật khẩu người dùng nhập:** không âm thầm `trim`, cắt chuỗi ở 72 byte, chuyển lowercase hay biến đổi Unicode thiếu nhất quán giữa đăng ký và đăng nhập. Đặt giới hạn input đủ rộng theo byte và nêu rõ chính sách khi từ chối; nếu phải chuẩn hóa, hai luồng phải áp dụng cùng một quy tắc đã công bố.
- **Giữ an toàn phiên:** tạo session ID khó đoán, luân chuyển sau đăng nhập, cấu hình cookie `Secure`, `HttpOnly`, `SameSite` phù hợp, bảo vệ CSRF và thiết lập thời hạn/thu hồi phiên.
- **Thêm lớp xác thực:** MFA/passkeys khi phù hợp; password hashing không ngăn việc dùng lại mật khẩu đã lộ từ dịch vụ khác.
- **Kiểm soát vùng dữ liệu nhạy cảm:** chỉ lưu hash ở server; áp dụng quyền tối thiểu, giám sát truy cập DB và bảo vệ secret/pepper riêng nếu có.

## 9. Tình huống áp dụng và những sai lầm thường gặp

**Tình huống:** Một ứng dụng đang lưu `SHA-256(password + salt)` cho 200.000 tài khoản. Nhóm muốn đổi sang Argon2id và vẫn cho phép người dùng đăng nhập bình thường. Hướng xử lý hợp lý là giữ verifier cũ **chỉ cho các bản ghi cũ**, nhận diện định dạng hash theo từng tài khoản, xác minh mật khẩu cũ khi người dùng đăng nhập, rồi tạo **Argon2id hash trực tiếp từ mật khẩu vừa nhập** và cập nhật có điều kiện. Tài khoản không quay lại cần quy trình đặt lại mật khẩu. Từ thời điểm chuyển đổi, tài khoản mới không dùng SHA-256 đơn thuần nữa.

Các câu khẳng định dưới đây đều **sai**:

| Nhận định sai | Sự thật cần áp dụng |
| --- | --- |
| “Đã có salt thì SHA-256 đủ an toàn cho password.” | Salt chống nhiều dạng tính trước/dùng lại kết quả nhưng SHA-256 vẫn quá nhanh để chống dò đoán ngoại tuyến. |
| “Mỗi lần login tạo salt mới để bảo mật hơn.” | Verify phải sử dụng salt gắn với hash đang lưu; chỉ tạo salt mới khi tạo hash mới. |
| “Hash là mã hóa nên có thể giải mã để kiểm tra.” | Password hash là giá trị một chiều; phải gọi `verify`. |
| “Chỉ cần tăng cost tối đa là tốt.” | Cost quá cao có thể làm dịch vụ cạn RAM/CPU khi nhiều yêu cầu đồng thời; phải benchmark và kiểm soát tải. |
| “Rate limiting giải quyết được mọi brute force.” | Rate limiting chỉ hạn chế nỗ lực qua endpoint; không cản được kẻ có bản sao cơ sở dữ liệu đang dò đoán ngoại tuyến. |
| “Đổi thuật toán bằng cách hash lại hash cũ.” | Phải verify mật khẩu gốc người dùng vừa nhập rồi mới rehash từ mật khẩu đó. |

### Tiêu chí tự rà soát một triển khai

Một thiết kế password hashing trong authentication được coi là đi đúng hướng khi: cơ sở dữ liệu chỉ có hash theo định dạng chuẩn; mỗi lần tạo hash có salt riêng; thuật toán và chi phí được chọn dựa trên mô hình đe dọa và tải thực tế; mã đăng nhập gọi `verify` của thư viện; thông báo lỗi không tiết lộ tài khoản; có giới hạn tốc độ và tài nguyên; có cơ chế nâng cấp hash khi đăng nhập thành công; và phiên/MFA được xử lý sau khi xác minh mật khẩu.

**Đọc thêm:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) và [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) để đối chiếu các khuyến nghị và yêu cầu hiện hành khi đưa hệ thống vào vận hành.
