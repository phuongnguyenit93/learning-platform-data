# Khi nào dùng scrypt để lưu và xác minh mật khẩu?

## 1. Trả lời ngắn: scrypt phù hợp trong trường hợp nào?

**scrypt** là một hàm dẫn xuất khóa dựa trên mật khẩu (*password-based key derivation function*, KDF) có đặc tính **tiêu thụ bộ nhớ** (*memory-hard*). Khi dùng để lưu mật khẩu, scrypt kết hợp mật khẩu, salt ngẫu nhiên và các tham số chi phí để tạo dữ liệu xác minh; máy chủ không cần lưu mật khẩu gốc.

**Nên cân nhắc scrypt** khi ứng dụng cần bảo vệ password hash trước nguy cơ **dò mật khẩu ngoại tuyến**, có đủ RAM/CPU để vận hành KDF tốn bộ nhớ, và:

- Môi trường có thư viện scrypt được duy trì và kiểm thử tốt, nhưng **không hỗ trợ Argon2id** phù hợp.
- Hệ thống **đã dùng scrypt** đúng cách và cần tiếp tục xác minh các bản ghi hiện có, đồng thời nâng cấp tham số theo thời gian.
- Kiến trúc có thể quản lý ngân sách bộ nhớ, giới hạn số phép KDF chạy đồng thời và benchmark dưới tải thực.
- Yêu cầu ứng dụng phù hợp với đặc tính scrypt, kể cả trường hợp dẫn xuất khóa từ một passphrase để bảo vệ dữ liệu — đây là mục đích liên quan nhưng **khác** với lưu verifier đăng nhập.

Với một ứng dụng **mới**, khi có thư viện tin cậy và không có ràng buộc đặc biệt, **Argon2id thường là lựa chọn ưu tiên** cho password hashing. Không cần chuyển một hệ thống scrypt an toàn sang Argon2id chỉ vì tên thuật toán mới hơn; quyết định phải xét tham số, thư viện, rủi ro, tải, khả năng di chuyển và tiêu chuẩn áp dụng.

> **Quy tắc quyết định:** Dùng scrypt khi bạn thực sự cần một password KDF dùng nhiều bộ nhớ, có khả năng triển khai và vận hành nó đúng cách, và Argon2id không phải lựa chọn phù hợp hoặc hiện có. Salt, mật khẩu khó đoán và bảo vệ luồng đăng nhập vẫn bắt buộc; scrypt không phải phép mã hóa có thể giải ngược.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là biết chọn và dùng cơ chế lưu/xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; và hiểu vị trí của **scrypt so với Argon2id, bcrypt, PBKDF2**.

## 2. scrypt hoạt động theo ý tưởng gì?

Một hàm băm nhanh như SHA-256 rất hữu ích để tạo digest, nhưng nếu lưu trực tiếp `SHA256(password)`, kẻ tấn công có bản sao database có thể thử rất nhiều mật khẩu đoán trước trên phần cứng riêng.

scrypt được thiết kế để mỗi phép thử đòi hỏi cả **khối lượng tính toán** và **vùng nhớ làm việc đáng kể**. Ý tưởng quan trọng là việc bỏ bớt bộ nhớ có thể buộc kẻ tấn công tính toán lại nhiều hơn; việc triển khai hàng loạt phép thử đồng thời không chỉ là vấn đề tăng số lõi tính toán.

Theo mô hình của **RFC 7914**, scrypt sử dụng các thành phần như PBKDF2-HMAC-SHA-256 để khởi tạo/kết thúc và cơ chế trộn dữ liệu **ROMix/BlockMix** để thực hiện công việc tốn bộ nhớ. Người phát triển ứng dụng **không nên tự viết lại** những bước mật mã này; hãy dùng thư viện có triển khai đã được thẩm định.

~~~mermaid
flowchart TD
    A["Mật khẩu người dùng"] --> C["scrypt KDF"]
    B["Salt ngẫu nhiên + N, r, p"] --> C
    C --> D["Tính toán và trộn vùng nhớ"]
    D --> E["Đầu ra dẫn xuất"]
    E --> F["Lưu verifier cùng salt và tham số"]
~~~

**Điều scrypt không làm:** nó không tăng độ khó đoán nội tại của mật khẩu yếu như `123456`; chỉ làm **mỗi lần đoán** tốn kém hơn. Nó cũng không ngăn đoán **trực tuyến** qua API đăng nhập nếu hệ thống không có giới hạn tốc độ, giám sát và MFA phù hợp.

## 3. Các tình huống nên và không nên chọn scrypt

| Bối cảnh | scrypt có phù hợp? | Lý do và điều kiện |
| --- | --- | --- |
| Dự án mới, Argon2id có thư viện đáng tin cậy | **Thường không phải ưu tiên đầu tiên** | Argon2id thường được khuyến nghị cho password hashing mới; chỉ chọn scrypt nếu có ràng buộc cụ thể |
| Nền tảng đã lưu password hash bằng scrypt | **Có** | Tiếp tục xác minh bản ghi cũ đúng tham số; đánh giá tăng cost hoặc di chuyển dần nếu cần |
| Ngôn ngữ/runtime hỗ trợ scrypt tốt nhưng chưa có Argon2id phù hợp | **Có thể** | Kiểm tra phiên bản, thư viện, định dạng lưu, tiêu thụ bộ nhớ và độ trễ |
| Ứng dụng có RAM dự phòng, giới hạn đồng thời và hệ thống giám sát | **Có thể** | Có khả năng vận hành một KDF tiêu thụ bộ nhớ tương đối lớn |
| Máy chủ bị giới hạn RAM rất chặt, không kiểm soát được số login đồng thời | **Cần thận trọng** | Có nguy cơ hết bộ nhớ, hàng đợi kéo dài hoặc bị lạm dụng để gây quá tải |
| Hệ thống chỉ cần chạy trong môi trường yêu cầu KDF được phê duyệt theo quy định cụ thể | **Phải kiểm tra điều kiện tuân thủ** | Một số chương trình yêu cầu PBKDF2 hoặc cơ chế được phê duyệt; scrypt không mặc nhiên đáp ứng mọi yêu cầu |
| Dự án muốn tăng tốc bằng cách thay KDF thành SHA-256 trực tiếp | **Không nên** | Hash nhanh không đáp ứng mục tiêu tăng chi phí dò mật khẩu ngoại tuyến |
| Cần dùng passphrase để dẫn xuất khóa mã hóa tập tin | **Có thể**, nhưng khác bài toán | Phải có salt, tham số, dẫn xuất khóa rồi dùng **mã hóa xác thực** thích hợp; không coi hash KDF là ciphertext |

### Quy trình chọn thuật toán ngắn gọn

~~~mermaid
flowchart TD
    A["Cần lưu password verifier?"] -->|"Có"| B{"Argon2id được hỗ trợ, vận hành tốt?"}
    B -->|"Có"| C["Ưu tiên đánh giá Argon2id"]
    B -->|"Không"| D{"Có scrypt uy tín và ngân sách RAM?"}
    D -->|"Có"| E["Đánh giá scrypt, benchmark N/r/p"]
    D -->|"Không"| F["Xem xét bcrypt/PBKDF2 theo ràng buộc thực tế"]
    C --> G["Salt riêng + policy mật khẩu + rate limit/MFA"]
    E --> G
    F --> G
~~~

Đây là sơ đồ hỗ trợ ra quyết định chứ không phải bảng xếp hạng tuyệt đối. Một giải pháp **bcrypt hoặc PBKDF2 có tham số đúng và vận hành tốt** vẫn có thể phù hợp với hệ thống cụ thể; còn scrypt dùng tham số quá yếu hoặc không có giới hạn tải cũng có thể không đạt yêu cầu.

## 4. N, r, p: ba tham số cần hiểu trước khi dùng

scrypt thường nhận:

\[
\operatorname{scrypt}(\text{password},\text{salt},N,r,p,\text{dkLen})
\]

| Tham số | Ý nghĩa chính | Lưu ý triển khai |
| --- | --- | --- |
| **N** | Tham số chi phí CPU/bộ nhớ (*CPU/memory cost parameter*) | Thường phải là **lũy thừa của 2 lớn hơn 1**; tăng N khiến công việc và vùng nhớ tăng đáng kể |
| **r** | Tham số kích thước khối (*block size parameter*) | Tăng r thường tăng mức bộ nhớ và công việc cho mỗi bước trộn |
| **p** | Tham số song song (*parallelization parameter*) | Tăng p tăng khối lượng công việc; mức bộ nhớ đỉnh còn tùy cách thực thi các khối song song |
| **dkLen** | Độ dài đầu ra dẫn xuất tính bằng byte | Thường 32 byte là đủ cho verifier trong ví dụ; **không quyết định trực tiếp độ khó đoán mật khẩu** |
| **salt** | Giá trị ngẫu nhiên riêng từng bản ghi | Không cần giữ bí mật; phải lưu để xác minh lần sau |

Một công thức ước lượng hữu ích cho vùng nhớ lõi của scrypt là:

\[
M_{\text{core}} \approx 128 \times N \times r\ \text{byte}.
\]

Ví dụ khi `r = 8`:

| N | Bộ nhớ lõi ước lượng | Ghi chú |
| --- | ---: | --- |
| `2^14 = 16.384` | **16 MiB** | Mức tính toán minh họa |
| `2^15 = 32.768` | **32 MiB** | Mức dùng trong ví dụ Python của bài |
| `2^16 = 65.536` | **64 MiB** | Bộ nhớ gấp đôi hàng trên |
| `2^17 = 131.072` | **128 MiB** | Yêu cầu bộ nhớ lớn hơn đáng kể khi đồng thời |

**Đây không phải danh sách tham số an toàn mặc định.** Mức scrypt tối thiểu nên căn cứ hướng dẫn bảo mật **hiện hành**, môi trường và khả năng chống dò ngoại tuyến mục tiêu. Các giá trị trong bảng chỉ giúp tính tài nguyên và so sánh.

Không suy đơn giản rằng tổng bộ nhớ thực bằng `128 × N × r × p` trong **mọi** thư viện: `p` tạo nhiều công việc tương đối độc lập, có thể chạy tuần tự hoặc song song tùy triển khai; lượng RAM đỉnh phụ thuộc cách bố trí đó. Dù vậy, khi nhiều yêu cầu đăng nhập diễn ra đồng thời, **RAM tổng vẫn tăng mạnh** theo số lượt KDF đang hoạt động.

### Tham số N, r, p không giống cost của bcrypt

bcrypt dùng một giá trị cost dạng logarit; Argon2id dùng thời gian, bộ nhớ và lane; PBKDF2 dùng số vòng lặp. Không được nói `scrypt N=32768` “bằng” `bcrypt cost=12` chỉ vì một phép đo đơn lẻ có thời gian tương tự. Thuật toán và đặc điểm tài nguyên khác nhau.

## 5. Khi nào scrypt có lợi hơn bcrypt hoặc PBKDF2?

**scrypt so với bcrypt:** cả hai đều được thiết kế cho mật khẩu, nhưng scrypt tập trung hơn vào việc tạo **chi phí bộ nhớ** cho một phép thử. bcrypt có tham số cost chủ yếu tác động thời gian và nhiều triển khai có giới hạn khoảng **72 byte** mật khẩu đầu vào; scrypt không có giới hạn bcrypt 72 byte đó, dù ứng dụng vẫn cần giới hạn kích thước đầu vào để tránh lạm dụng.

**scrypt so với PBKDF2:** PBKDF2 tăng công việc bằng số vòng HMAC/PRF, thường thiên về CPU và có khả năng tương thích rộng. scrypt có ưu thế thiết kế dùng bộ nhớ trong những môi trường muốn làm khó tăng tốc dò mật khẩu hàng loạt. Tuy nhiên, nếu hệ thống chịu **ràng buộc chuẩn hóa/tuân thủ** yêu cầu PBKDF2 thì scrypt không thể tự thay thế.

**scrypt so với Argon2id:** cả hai có khả năng sử dụng đáng kể bộ nhớ. Argon2id hỗ trợ điều chỉnh bộ nhớ, số lượt và mức song song, kết hợp chiến lược truy cập bộ nhớ để cân bằng một số đe dọa kênh kề và tấn công ngoại tuyến. Với ứng dụng mới không bị ràng buộc, **Argon2id thường được ưu tiên**; scrypt vẫn có thể hợp lý vì thư viện ổn định, tương thích dữ liệu cũ hoặc yêu cầu nền tảng.

| Yếu tố cân nhắc | Argon2id | scrypt | bcrypt | PBKDF2 |
| --- | --- | --- | --- | --- |
| Chi phí bộ nhớ có thể điều chỉnh | **Có** | **Có** | Không theo cách tương đương | Không theo cách tương đương |
| Tham số điều chỉnh chính | Bộ nhớ, số lượt, song song | `N, r, p` | Cost/log-rounds | Số vòng lặp, PRF |
| Hợp với hệ thống mới | Thường **ưu tiên** | Lựa chọn thay thế mạnh khi phù hợp | Có thể dùng nếu ràng buộc | Có thể dùng khi yêu cầu tương thích/tuân thủ |
| Vấn đề đầu vào thường gặp | Unicode/cấu hình thư viện phải nhất quán | Giới hạn tài nguyên/đầu vào phải do hệ thống quản lý | Nhiều triển khai giới hạn 72 **byte** | Cần chính sách vòng lặp và bảo vệ tải |
| Khi nâng cấp thuật toán | Xác minh hash cũ rồi tạo hash mới | Tương tự | Tương tự | Tương tự |

## 6. Điều kiện vận hành trước khi quyết định sử dụng scrypt

Đặc tính memory-hard có lợi cho bảo mật nhưng cũng là **chi phí mà máy chủ phải trả** khi xác minh sai hoặc đúng mật khẩu. Cần chuẩn bị:

1. **Ngân sách RAM:** scrypt yêu cầu vùng nhớ làm việc cho mỗi phép tính; tính mức đồng thời cực đại thay vì chỉ mức trung bình.
2. **Giới hạn tốc độ trước KDF:** kiểm tra kích thước đầu vào, giới hạn request và phát hiện bot **trước khi** dùng nhiều CPU/RAM.
3. **Hàng đợi hữu hạn và backpressure:** không để số phép scrypt chạy đồng thời không giới hạn; có cách từ chối/hoãn xử lý an toàn khi vượt khả năng.
4. **Đường dữ liệu nhất quán:** hash cùng salt và tham số được đọc từ bản ghi đã lưu; không tự tạo salt khi verify.
5. **Chính sách mật khẩu:** hỗ trợ passphrase dài, từ chối mật khẩu phổ biến/bị lộ, xử lý Unicode nhất quán.
6. **Quan sát:** theo dõi p50/p95/p99, thời gian KDF, số phép đang chạy, peak RSS/RAM, CPU, queue wait, lỗi do giới hạn bộ nhớ.
7. **Vòng đời credential:** có thể nâng cấp tham số và định dạng, đổi mật khẩu, khôi phục tài khoản, thu hồi phiên khi cần.

### Tính thử một ngân sách RAM

Giả sử triển khai dùng `N=2^15, r=8, p=1`, tương ứng vùng nhớ lõi khoảng **32 MiB**. Với **32 phép xác minh đang chạy đồng thời**, chỉ phần này đã vào khoảng:

\[
32 \times 32\text{ MiB}=1024\text{ MiB}=1\text{ GiB}.
\]

Đây là **ước lượng theo công thức**, chưa tính overhead thư viện, thời gian cấp phát, bộ nhớ runtime hay các tiến trình khác. Một container giới hạn 1,5 GiB không nên tự cho phép 32 KDF đồng thời chỉ vì “con số lõi” nhỏ hơn RAM còn lại.

Trên nền tảng dùng OpenSSL hoặc thư viện bao ngoài, có thể có **giới hạn bộ nhớ mỗi phép gọi**. Khi tăng N/r, một yêu cầu có thể bị từ chối dù ứng dụng còn RAM; cần cấu hình giới hạn hợp lý, hiểu hành vi thư viện và theo dõi lỗi riêng.

## 7. Thực hành Python: lưu và kiểm tra mật khẩu bằng scrypt

Python cung cấp `hashlib.scrypt()` trên các bản phân phối có hỗ trợ OpenSSL phù hợp. Không cần tự triển khai ROMix hay PBKDF2 nội bộ. Khác với nhiều thư viện Argon2/bcrypt, API `hashlib.scrypt()` **chỉ trả về bytes**, không tự đóng gói một chuỗi password-hash đầy đủ có version, salt và tham số; ứng dụng phải chọn **định dạng lưu trữ có phiên bản, được kiểm soát** hoặc sử dụng thư viện password hashing cấp cao hỗ trợ scrypt.

Ví dụ dưới đây xây một bản ghi tối giản cho mục đích **giảng dạy**. Nó không phải định dạng tiêu chuẩn để tự đưa ngay vào production, nhưng minh họa đúng các bước chính: sinh salt, tính KDF, lưu metadata, đọc lại và so sánh bằng hàm thời gian ổn định. Giá trị `N=2^15` là **cấu hình thử nghiệm**, không phải khuyến nghị bảo mật tối thiểu.

~~~python
import base64
import binascii
import hashlib
import hmac
import secrets

# Cấu hình minh họa; cần đối chiếu hướng dẫn hiện hành và benchmark.
N = 2 ** 15
R = 8
P = 1
SALT_LEN = 16
DK_LEN = 32
MAXMEM_BYTES = 64 * 1024 * 1024


def derive_scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=N,
        r=R,
        p=P,
        dklen=DK_LEN,
        maxmem=MAXMEM_BYTES,  # OpenSSL có thể áp giới hạn bộ nhớ.
    )


def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = derive_scrypt(password, salt)
    return {
        "scheme": "scrypt-v1",
        "n": N,
        "r": R,
        "p": P,
        "dklen": DK_LEN,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "hash_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_record(password: str, record: dict) -> bool:
    # Không lấy tham số chưa kiểm tra từ DB để cấp phát RAM tùy ý.
    if record.get("scheme") != "scrypt-v1":
        return False
    approved = (N, R, P, DK_LEN)
    if (record.get("n"), record.get("r"), record.get("p"),
            record.get("dklen")) != approved:
        return False

    try:
        salt = base64.b64decode(record["salt_b64"], validate=True)
        stored = base64.b64decode(record["hash_b64"], validate=True)
    except (KeyError, TypeError, ValueError, binascii.Error):
        return False

    if len(salt) != SALT_LEN or len(stored) != DK_LEN:
        return False
    calculated = derive_scrypt(password, salt)
    return hmac.compare_digest(calculated, stored)


demo_record = create_record("vi-du-mat-khau-khong-dung-that")
assert verify_record("vi-du-mat-khau-khong-dung-that", demo_record)
assert not verify_record("mat-khau-sai", demo_record)
~~~

### Những điều ví dụ đã làm đúng

- **Không lưu mật khẩu gốc**: chỉ lưu salt, hash đã dẫn xuất và metadata.
- **Salt ngẫu nhiên riêng cho hash**: `secrets.token_bytes(16)`, tương ứng 128 bit.
- **Không lưu trữ salt bí mật**: salt có thể công khai; vai trò là chống sử dụng bảng tính trước trên nhiều bản ghi.
- **So sánh xác minh bằng `hmac.compare_digest()`**: tránh dùng phép so sánh chuỗi tự viết có thể rò thông tin theo thời gian.
- **Kiểm soát tham số trước khi gọi KDF**: không để một bản ghi giả mạo buộc máy chủ cấp phát hàng GiB RAM.
- **Giữ đầu ra byte dưới một định dạng có version**: có thể phân biệt `scrypt-v1` với cơ chế khác khi cần di chuyển.

### Những gì sản phẩm thực tế còn phải bổ sung

Định dạng trong ví dụ chỉ chấp nhận **một bộ tham số cố định**. Khi nâng cost, một hệ thống phải xác minh được các bản ghi cũ bằng **danh sách phiên bản/thuật toán và bộ tham số được cho phép**, rồi rehash sau khi người dùng xác minh thành công; không chỉ thay N và khiến tất cả tài khoản cũ bị từ chối.

Ngoài ra cần một chính sách chuẩn hóa mật khẩu nhất quán (nếu chọn xử lý Unicode), giới hạn đầu vào đủ rộng cho passphrase nhưng không cho dữ liệu khổng lồ, bảo vệ TLS, kiểm soát đồng thời, phân biệt lỗi hạ tầng với mật khẩu sai trong giám sát, và cập nhật DB nguyên tử. **Không giữ hash hoặc mật khẩu thật trong log**, kể cả log benchmark.

`maxmem` có ý nghĩa **giới hạn tài nguyên của một phép tính**, không thay việc kiểm soát tổng số phép scrypt chạy đồng thời. Một cấu hình lớn hơn có thể cần giới hạn cao hơn; không gỡ bỏ giới hạn chỉ để thử cho đến khi hết lỗi.

## 8. Benchmark scrypt trước khi đưa vào đường đăng nhập

Không chọn N/r/p chỉ bằng cách chạy một lượt thử trên laptop. Cần đo **chi phí KDF** và **độ trễ toàn tuyến** ở tải đại diện.

| Thước đo | Vì sao quan trọng? |
| --- | --- |
| **KDF duration** | Chi phí trực tiếp của một phép hash hoặc verify ở cấu hình đã chọn |
| **p50/p95/p99 login** | Trải nghiệm và độ trễ đuôi khi có nhiều request |
| **CPU + bộ nhớ đỉnh** | Xác định ngân sách mỗi container/worker, đặc biệt khi scrypt chiếm RAM |
| **Số KDF đồng thời** | Tính bộ nhớ tổng và rủi ro bị vượt giới hạn |
| **Throughput hoàn tất** | Dự báo số đăng nhập/giây phục vụ ổn định |
| **Queue wait và timeout** | Đo nghẽn khi có burst hoặc bot |
| **Tỷ lệ rehash** | Dự báo thêm chi phí trong giai đoạn nâng tham số |

Ví dụ đo đơn lẻ để so **tính lặp lại**:

~~~python
import math
import statistics
import time

# Dùng demo_record và verify_record() của ví dụ ở phần 7.
for _ in range(3):
    assert verify_record("vi-du-mat-khau-khong-dung-that", demo_record)

samples_ms = []
for _ in range(30):
    begin = time.perf_counter()
    assert verify_record("vi-du-mat-khau-khong-dung-that", demo_record)
    samples_ms.append((time.perf_counter() - begin) * 1000)

sorted_samples = sorted(samples_ms)
p95_index = math.ceil(0.95 * len(sorted_samples)) - 1
print("p50_ms", round(statistics.median(sorted_samples), 1))
print("p95_ms", round(sorted_samples[p95_index], 1))
~~~

Đây chỉ là **microbenchmark 30 lượt**, không đủ để kết luận p99 hoặc khả năng chịu tải. Khi vận hành, cần thử trong môi trường tương đương sản xuất, tăng tải đồng thời, phối hợp kiểm soát rate limit, đo cả trường hợp sai mật khẩu và đăng nhập cần rehash. Các số đo phải gắn với **CPU, RAM, phiên bản thư viện, container quota, số worker và điều kiện tải**; không có một con số mili giây chung cho scrypt trên mọi máy.

## 9. Xác minh và nâng cấp hash scrypt trong vòng đời mật khẩu

Mỗi bản ghi nên chứa đủ thông tin để ứng dụng biết **thuật toán, phiên bản, N, r, p, salt và hash**. Khi người dùng đăng nhập:

1. Kiểm tra kích thước đầu vào và giới hạn tốc độ **trước** khi chạy KDF.
2. Lấy bản ghi hiện hành, kiểm tra trạng thái credential đang cho phép mật khẩu.
3. Phân loại định dạng hash và xác minh bằng tham số **được lưu trong bản ghi**, sau khi kiểm tra chúng thuộc chính sách cho phép.
4. Nếu mật khẩu khớp, tiếp tục MFA, trạng thái tài khoản và kiểm tra phiên bản credential trước khi cấp phiên.
5. Nếu hash đã cũ, tạo bản ghi mới từ **mật khẩu người dùng vừa nhập**, với salt ngẫu nhiên mới và bộ tham số/thuật toán mục tiêu.
6. Cập nhật bằng thao tác có điều kiện để không ghi đè một lần đổi mật khẩu khác vừa diễn ra.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as API đăng nhập
    participant D as Database
    participant K as scrypt verifier
    U->>A: Gửi mật khẩu qua TLS
    A->>A: Rate limit và kiểm tra đầu vào
    A->>D: Lấy credential + metadata
    D-->>A: Hash scrypt, salt, N/r/p, phiên bản
    A->>K: Xác minh với tham số đã được phê duyệt
    K-->>A: Đúng hoặc sai
    alt Sai
        A-->>U: Lỗi xác thực chung
    else Đúng
        A->>A: Kiểm tra MFA/trạng thái
        A->>D: Rehash có điều kiện nếu cần
        A-->>U: Cấp phiên khi đủ điều kiện
    end
~~~

**Không thể tạo hash mới của cùng mật khẩu chỉ từ hash scrypt cũ**. Phải có mật khẩu người dùng vừa nhập hoặc dùng quy trình đặt lại mật khẩu. **Rehash cùng mật khẩu không làm bí mật cũ mất hiệu lực**; nếu nghi ngờ mật khẩu bị lộ, phải yêu cầu đặt mật khẩu mới hoặc vô hiệu hóa nó, đồng thời xem xét thu hồi phiên.

Khi **di chuyển scrypt sang Argon2id**, giữ mã thuật toán/phiên bản trong record và xác minh scrypt cũ trước; sau thành công, tạo hash Argon2id bằng password đã nhập. Không làm kiểu `Argon2id(scrypt_hash)` rồi xem đó là hash của mật khẩu.

## 10. Mô hình đe dọa và các lớp bảo vệ bổ sung

| Tình huống | scrypt hỗ trợ gì? | Cần biện pháp khác |
| --- | --- | --- |
| Lộ database chứa hash + salt | Tăng CPU/bộ nhớ mỗi lần thử đoán ngoại tuyến | Password/passphrase mạnh, salt riêng, chi phí hợp lý, xử lý sự cố |
| Rainbow table dùng chung trên nhiều tài khoản | Salt riêng làm kết quả tính trước khó tái sử dụng | Sinh salt bằng nguồn ngẫu nhiên mật mã và không dùng chung salt |
| Dò mật khẩu trực tuyến qua form đăng nhập | Thuật toán không tự giới hạn số yêu cầu | Rate limit, MFA, TLS, giám sát, thông báo lỗi chung |
| Bot cố làm cạn RAM/CPU đăng nhập | scrypt **không tự giải quyết**, có thể làm tăng rủi ro tài nguyên | Giới hạn đồng thời, hàng đợi hữu hạn, timeout, kiểm soát tải trước KDF |
| Lộ mật khẩu đã dùng trên dịch vụ khác | Mật khẩu vẫn có thể bị thử chính xác ngay lần đầu | Chặn mật khẩu phổ biến/bị lộ, không tái sử dụng, MFA |
| Hash cũ chi phí quá thấp | Có thể xác minh để di chuyển | Rehash sau đăng nhập thành công hoặc đặt lại an toàn |

### Pepper có cần thiết không?

**Pepper** là bí mật bổ sung của hệ thống được bảo vệ tách khỏi database, có thể được tích hợp vào password hashing để giảm khả năng dò độc lập khi chỉ DB bị lộ. Pepper là **tùy chọn** và không thay salt hay tham số scrypt; nó yêu cầu quản lý khóa và quy trình xoay vòng phức tạp hơn.

Không tự nối `pepper + password` và cho rằng đó là thiết kế đạt chuẩn. Nếu áp dụng pepper, chọn mô hình dùng khóa bí mật đã được đánh giá, bảo vệ nguồn khóa và cân nhắc mất khóa, rò khóa, cũng như quyền của ứng dụng đối với secret manager.

## 11. Các lỗi hay gặp khi chọn và dùng scrypt

**“scrypt luôn tốt hơn Argon2id vì cũng memory-hard.”** Không. Argon2id thường được ưu tiên cho dự án mới; scrypt là lựa chọn đáng cân nhắc khi phù hợp môi trường hoặc dữ liệu cũ.

**“Chỉ cần scrypt, không cần salt.”** Sai. Không có salt riêng, những tài khoản dùng chung mật khẩu có thể có hash trùng, và bảng tính trước được tái sử dụng thuận lợi hơn.

**“N càng lớn càng tốt, không cần quan tâm RAM.”** Sai. Bộ nhớ tiêu thụ và độ trễ tăng có thể làm ứng dụng ngừng phục vụ hoặc dễ bị DoS. Chọn cấu hình sau benchmark tải.

**“Tăng p nghĩa là RAM chắc chắn tăng đúng p lần.”** Không đúng cho mọi cách thực hiện. p mô tả lượng công việc song song; RAM đỉnh tùy implementation và cách thực thi.

**“Python hashlib.scrypt tự trả về hash có tham số và salt.”** Sai. API này trả bytes; cần lưu metadata/định dạng có version hoặc dùng thư viện cấp cao.

**“Nâng tham số N tại config sẽ làm mọi hash cũ mạnh lên ngay.”** Sai. Phải xác minh theo bộ tham số cũ rồi tạo hash mới từ mật khẩu hợp lệ.

**“Có scrypt thì có thể bỏ rate limit.”** Sai. Dò trực tuyến cần kiểm soát riêng; scrypt còn tạo áp lực CPU/RAM nếu bot gửi nhiều request.

**“Chỉ cần tăng N để khắc phục mật khẩu đã bị lộ.”** Không. Nếu attacker đã biết mật khẩu, họ có thể gửi đúng bí mật đó; phải thay hoặc thu hồi mật khẩu và xử lý các phiên.

**“So sánh hai bản hash scrypt được tạo với salt mới để xác minh.”** Sai. Phải dùng lại salt và tham số của record cũ, rồi so sánh đầu ra dẫn xuất tương ứng.

**“Dẫn xuất khóa từ passphrase bằng scrypt cũng chính là lưu password hash.”** Không hoàn toàn. Dẫn xuất khóa để mã hóa yêu cầu thêm cơ chế mã hóa xác thực (AEAD), nonce và quản lý ciphertext; lưu verifier đăng nhập có mục đích xác minh bí mật mà không giải mã dữ liệu.

## 12. Checklist quyết định dùng scrypt

- [ ] Kiểm tra Argon2id có khả dụng và phù hợp không; nếu không, xác định rõ lý do chọn scrypt.
- [ ] Dùng thư viện scrypt được duy trì, không tự triển khai các thành phần mật mã.
- [ ] Chọn N, r, p sau khi đối chiếu hướng dẫn hiện hành và benchmark trên hạ tầng thật.
- [ ] Ước lượng RAM từ `128 × N × r` và kiểm tra bộ nhớ đỉnh khi nhiều phép KDF cùng chạy.
- [ ] Sinh salt ngẫu nhiên, riêng từng hash, và lưu cả thuật toán, phiên bản, N/r/p, salt cùng verifier.
- [ ] Giới hạn cost hợp lệ khi đọc metadata; không cho giá trị ngoài chính sách làm cạn RAM.
- [ ] Dùng so sánh an toàn thời gian, xử lý lỗi định dạng riêng với lỗi mật khẩu trong giám sát.
- [ ] Đặt rate limit, giới hạn đồng thời và backpressure trước đường xác minh tốn tài nguyên.
- [ ] Hỗ trợ passphrase dài nhưng có giới hạn tài nguyên; xử lý Unicode nhất quán.
- [ ] Có kế hoạch xác minh bản ghi scrypt cũ và nâng cấp có điều kiện khi người dùng đăng nhập.
- [ ] Đánh giá yêu cầu tuân thủ trước khi thay PBKDF2 bằng scrypt.
- [ ] Bảo vệ luồng đăng nhập bằng TLS, MFA khi phù hợp, quản lý phiên và giám sát bất thường.

## 13. Câu hỏi tự kiểm tra

1. **Khi nào nên cân nhắc scrypt thay vì Argon2id?** Khi Argon2id không phù hợp/không sẵn có hoặc hệ thống đã dùng scrypt, với điều kiện có thư viện đáng tin và ngân sách tài nguyên đủ.
2. **Vì sao scrypt được gọi là memory-hard?** Vì việc tính toán yêu cầu vùng nhớ làm việc đáng kể; giảm bộ nhớ có thể buộc trả giá bằng thêm phép tính.
3. **N, r, p có ý nghĩa gì?** N điều chỉnh chi phí CPU/bộ nhớ, r điều chỉnh kích thước khối, p điều chỉnh công việc song song.
4. **N = 2^15, r = 8 dùng khoảng bao nhiêu bộ nhớ lõi?** Khoảng 32 MiB cho một phép tính, chưa tính overhead.
5. **Tại sao không được tạo salt mới khi verify?** Vì verifier cũ được tính với salt đã lưu; salt mới thường cho kết quả khác.
6. **Vì sao `hashlib.scrypt()` cần định dạng record bổ sung?** Vì nó trả bytes, không tự đóng gói salt, N/r/p và phiên bản.
7. **Chỉ nâng N có làm mật khẩu đã lộ an toàn trở lại không?** Không. Cần đổi hoặc vô hiệu hóa mật khẩu và đánh giá các phiên có nguy cơ.
8. **Có thể dùng scrypt để dẫn xuất khóa mã hóa không?** Có, nhưng còn phải sử dụng thuật toán mã hóa xác thực và quản lý nonce/metadata đúng cách; đây không phải phép lưu verifier đăng nhập.

**Ghi nhớ:** Chọn **scrypt** khi cần KDF tốn bộ nhớ để giảm hiệu quả dò mật khẩu ngoại tuyến và có lý do thực tế về hỗ trợ, tương thích hoặc vận hành. Hãy đánh giá **Argon2id trước cho hệ thống mới**, cấu hình N/r/p dựa trên benchmark và RAM đồng thời, lưu salt/metadata đúng cách, đồng thời duy trì giới hạn đăng nhập, MFA và quy trình nâng cấp hash an toàn.
