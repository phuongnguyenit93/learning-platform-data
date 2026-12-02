# Khi nào dùng PBKDF2 để lưu mật khẩu và dẫn xuất khóa?

**PBKDF2** (*Password-Based Key Derivation Function 2*) là một hàm dẫn xuất khóa từ mật khẩu, sử dụng một hàm giả ngẫu nhiên có khóa (*pseudorandom function*, PRF), thường là **HMAC**, lặp đi lặp lại nhiều lần. Trong hệ thống đăng nhập, PBKDF2 có thể dùng để tạo **password verifier**: máy chủ lưu salt, tham số và kết quả dẫn xuất, rồi tính lại để xác minh mật khẩu người dùng nhập. Nó cũng có thể dẫn xuất khóa từ passphrase để bảo vệ dữ liệu cần giải mã.

PBKDF2 là một thiết kế đã được tiêu chuẩn hóa và được hỗ trợ trong nhiều thư viện, nền tảng và hệ thống lâu đời. Tuy nhiên, nó chủ yếu tăng **chi phí tính toán CPU**, không phải một thuật toán *memory-hard* có mức tiêu thụ RAM điều chỉnh được như **Argon2id** hoặc **scrypt**. Vì vậy, câu hỏi đúng không phải “PBKDF2 có an toàn hay không?” theo nghĩa tuyệt đối, mà là **“Với yêu cầu tương thích, tuân thủ, thư viện sẵn có và mô hình đe dọa của hệ thống, PBKDF2 có phải lựa chọn thích hợp không?”**

Bài học này làm rõ các trường hợp nên dùng PBKDF2, những giới hạn cần chấp nhận, cách chọn tham số, lưu bản ghi có thể nâng cấp và thực hành xác minh mật khẩu an toàn bằng Python. Trọng tâm vẫn là **giảm thiệt hại khi password hash hoặc bản backup bị lấy cắp**, không nhầm password hashing với mã hóa dữ liệu thông thường.

## 1. PBKDF2 giải quyết bài toán gì?

PBKDF2 nhận các đầu vào cơ bản:

- **Mật khẩu hoặc passphrase:** bí mật có thể có entropy thấp vì do con người chọn.
- **Salt:** byte ngẫu nhiên nên được tạo riêng cho mỗi mật khẩu hoặc lần dẫn xuất theo mục đích.
- **PRF:** hàm dùng trong quá trình lặp; lựa chọn thông dụng là **HMAC-SHA-256** hoặc HMAC-SHA-512.
- **Số vòng lặp** (*iteration count*): tăng chi phí tính toán của mỗi phép dẫn xuất.
- **Độ dài đầu ra** (*derived key length*): số byte kết quả mà ứng dụng cần.

Kết quả là một chuỗi byte. PBKDF2 **không mã hóa mật khẩu** và không cung cấp phép giải mã để khôi phục mật khẩu gốc. Trong mô hình lưu mật khẩu, ứng dụng tính và so sánh kết quả dẫn xuất; trong mô hình dẫn xuất khóa, byte kết quả được dùng làm vật liệu khóa cho một thuật toán khác.

| Bài toán | PBKDF2 có thể làm gì? | Điều PBKDF2 không làm |
| --- | --- | --- |
| Lưu và xác minh mật khẩu đăng nhập | Dẫn xuất verifier từ mật khẩu, salt và số vòng lặp | Không tự kiểm soát số lần đăng nhập sai hay quản lý phiên |
| Dẫn xuất khóa từ passphrase | Tạo byte khóa từ passphrase để dùng với AEAD thích hợp | Không tự mã hóa dữ liệu, quản lý nonce hay xác thực bản mã |
| Làm chậm thử đoán ngoại tuyến | Khi hash bị lộ, mỗi ứng viên cần chạy đủ số vòng lặp | Không bảo đảm mật khẩu phổ biến không bị đoán ra |
| Tương thích với hệ thống cũ | Kiểm tra các bản ghi PBKDF2 đã lưu nếu còn đúng tham số | Không tự biến bản ghi cũ thành hash có tham số mới |
| Phân tách khóa từ bí mật nguồn mạnh | Có thể dẫn xuất, nhưng thường không phải công cụ phù hợp nhất cho mục đích này | Không thay thế thiết kế tách ngữ cảnh như HKDF khi nguồn là khóa entropy cao |

## 2. Khi nào nên chọn PBKDF2?

### Trường hợp A — Có yêu cầu tương thích hoặc tiêu chuẩn triển khai

PBKDF2 có thể là lựa chọn hợp lý khi hệ thống bị giới hạn bởi **thư viện, môi trường vận hành, giao thức hoặc hồ sơ tuân thủ** chỉ cho phép một nhóm thuật toán nhất định. Ví dụ, một dịch vụ phải chạy trong môi trường yêu cầu sử dụng các thành phần mật mã được kiểm chứng theo quy trình cụ thể và chưa có triển khai Argon2id được chấp nhận.

Điểm cần phân biệt: **“PBKDF2 là thuật toán được tiêu chuẩn hóa” không đồng nghĩa “mọi đoạn mã PBKDF2 đều đã đạt FIPS hoặc chứng nhận tuân thủ.”** Muốn đưa ra tuyên bố tuân thủ, phải kiểm tra đúng phiên bản module mật mã, cấu hình, môi trường hoạt động, cách sử dụng và phạm vi xác nhận theo yêu cầu áp dụng. Một lời gọi PBKDF2 trong thư viện bất kỳ không đủ làm bằng chứng.

Trong trường hợp bị ràng buộc, dùng **PBKDF2-HMAC từ thư viện được duy trì**, với salt riêng, tham số được đo đạc và quy trình nâng cấp. Không tự viết vòng lặp HMAC hoặc tự xây một biến thể PBKDF2 “gần giống” để đáp ứng yêu cầu.

### Trường hợp B — Phải duy trì bản ghi PBKDF2 đã tồn tại

Một hệ thống có thể đang lưu hàng triệu bản ghi dùng PBKDF2. Thay toàn bộ thuật toán trong một lần phát hành có thể khiến người dùng không đăng nhập được, vì máy chủ không biết mật khẩu gốc để tạo hash mới. Khi đó:

1. Tiếp tục **xác minh bản ghi cũ bằng đúng PRF, salt, số vòng lặp và cách mã hóa đầu vào đã lưu**.
2. Khi mật khẩu được xác minh thành công, có thể tạo hash mới với tham số PBKDF2 cao hơn hoặc chuyển sang Argon2id theo chính sách đã phê duyệt.
3. Cập nhật bản ghi có điều kiện, không ghi đè một lần đổi mật khẩu vừa xảy ra ở luồng khác.
4. Với tài khoản lâu không đăng nhập hoặc không còn xác minh an toàn, dùng quy trình đặt lại mật khẩu phù hợp.

**Duy trì khả năng xác minh PBKDF2 cũ không có nghĩa hệ thống phải tiếp tục dùng cấu hình cũ để tạo tài khoản mới.**

### Trường hợp C — Hạ tầng không có lựa chọn memory-hard phù hợp

Trong một số runtime, thiết bị hoặc hệ thống tích hợp lâu đời, Argon2id/scrypt không được hỗ trợ ổn định, không có thư viện đã được đánh giá hoặc không đáp ứng được các yêu cầu vận hành. PBKDF2 với số vòng lặp được hiệu chỉnh hợp lý thường vẫn tốt hơn rất nhiều so với **SHA-256 trực tiếp trên mật khẩu** hay một công thức hash nhanh tự nghĩ ra.

Tuy nhiên, việc lựa chọn PBKDF2 vì hạn chế RAM phải đi kèm nhận thức rằng **kẻ tấn công cũng không phải trả một chi phí bộ nhớ lớn theo tham số mỗi lần thử**. Hãy đưa hạn chế này vào đánh giá rủi ro, tăng cường bảo vệ CSDL/backup, chính sách mật khẩu và MFA.

### Trường hợp D — Dẫn xuất khóa từ passphrase trong một định dạng cần tương thích

Một ứng dụng có thể phải mở các file đã mã hóa bằng passphrase và dùng PBKDF2 từ trước. Khi đó, PBKDF2 có thể dùng để tạo **khóa mã hóa** theo định dạng file, với salt và số vòng lặp được lưu cùng metadata. Sau khi có khóa, hệ thống dùng thuật toán **mã hóa có xác thực (AEAD)** như AES-GCM theo quy trình quản lý nonce và tag đúng cách.

Khả năng tương thích rất quan trọng: đổi salt, số vòng lặp, PRF hoặc cách mã hóa passphrase sẽ dẫn xuất ra khóa khác và khiến file cũ không giải mã được. Nếu muốn đổi thuật toán hoặc tăng số vòng lặp, cần quy trình **giải mã bằng khóa cũ rồi mã hóa lại bằng khóa mới** khi đã xác minh người dùng hợp lệ.

### Khi nào PBKDF2 không phải lựa chọn đầu tiên?

Nếu hệ thống đăng nhập mới có thư viện đáng tin cậy và đủ tài nguyên để sử dụng **Argon2id**, thường nên ưu tiên Argon2id cho password hashing vì có thể điều chỉnh cả **bộ nhớ** và **thời gian**. **scrypt** cũng là lựa chọn memory-hard phù hợp trong môi trường hỗ trợ tốt. PBKDF2 thích hợp khi những ràng buộc thực tế giải thích vì sao một thiết kế chủ yếu tăng chi phí CPU được chấp nhận.

## 3. So sánh PBKDF2 với Argon2id, scrypt và bcrypt

| Tiêu chí | PBKDF2-HMAC | Argon2id | scrypt | bcrypt |
| --- | --- | --- | --- | --- |
| Chi phí chính | Lặp nhiều phép HMAC; chủ yếu CPU | Bộ nhớ, thời gian, song song | Bộ nhớ và tính toán | CPU theo tham số cost |
| Có tham số memory-hard rõ ràng? | **Không** | **Có** | **Có** | Không theo kiểu Argon2id/scrypt |
| Tham số điều chỉnh thường gặp | PRF, iterations, dkLen | m, t, p | N, r, p | cost |
| Lợi thế thực tế | Tương thích rộng, có trong nhiều môi trường tiêu chuẩn hóa | Thường được ưu tiên cho thiết kế mới | Memory-hard, hỗ trợ ở một số nền tảng | Hệ sinh thái lớn, nhiều verifier legacy |
| Điểm cần lưu ý | Dễ thử song song hơn trên phần cứng chuyên dụng so với thiết kế memory-hard | Cần đo RAM và giới hạn concurrency | Cần tính RAM, maxmem và cách triển khai p | Giới hạn đầu vào thường gặp 72 **byte** |
| Khi chuyển đổi | Verify theo tham số cũ, rồi rehash | Cần kiểm soát bản ghi mới/cũ | Kiểm tra memory cost khi rollout | Kiểm tra hành vi xử lý mật khẩu dài và mã hóa đầu vào |

Tên thuật toán **không đủ để đánh giá sức chống dò đoán**. Một hệ thống PBKDF2-HMAC với salt riêng, số vòng lặp có kiểm soát, bảo vệ backup và chính sách mật khẩu tốt có thể phù hợp trong hoàn cảnh bị ràng buộc. Ngược lại, Argon2id đặt tham số quá thấp cũng không tạo ra sức mạnh “mặc định” chỉ nhờ tên thuật toán.

Không thể quy đổi số vòng lặp PBKDF2 sang số lượt xử lý Argon2id bằng một phép nhân đơn giản. Cần benchmark trên hạ tầng thực tế và đánh giá mô hình tấn công ngoại tuyến, trong đó đối thủ có thể sử dụng phần cứng khác với máy chủ.

## 4. PBKDF2 hoạt động như thế nào ở mức khái niệm?

PBKDF2 dựa trên một PRF, thường là HMAC. Với mỗi khối đầu ra, thuật toán tính một chuỗi kết quả HMAC lặp:

\[
U_1 = \operatorname{PRF}(P,\ S\parallel \operatorname{INT}_{32}(i))
\]

\[
U_j = \operatorname{PRF}(P,\ U_{j-1}) \qquad (j=2,\ldots,c)
\]

\[
T_i = U_1 \oplus U_2 \oplus \cdots \oplus U_c
\]

Trong đó **P** là mật khẩu đã được biểu diễn thành byte, **S** là salt, **i** là chỉ số khối, **c** là số vòng lặp và **⊕** là XOR. Các khối `T_i` được ghép rồi cắt đến độ dài đầu ra cần thiết. Công thức giúp hiểu mục tiêu điều chỉnh: tăng **c** làm tăng số phép PRF phải thực hiện.

Không cần và **không nên tự triển khai** công thức này trong ứng dụng. Hãy dùng thư viện có kiểm thử, xử lý giới hạn đầu vào, độ dài đầu ra và định dạng dữ liệu theo API được hỗ trợ.

### Tại sao PBKDF2 không được xem là memory-hard?

Trong PBKDF2, một chuỗi các phép PRF tạo ra giá trị trung gian tương đối nhỏ; thuật toán không yêu cầu một vùng nhớ lớn tăng theo tham số như Argon2id/scrypt. Đối thủ có phần cứng chạy nhiều HMAC song song có thể khai thác ưu thế này.

Điều đó **không có nghĩa PBKDF2 tương đương SHA-256 một lần**. Khi cấu hình số vòng lặp đủ cao, PBKDF2 buộc mỗi lần thử mật khẩu tốn nhiều tính toán hơn. Tuy nhiên, chi phí này vẫn phải đối chiếu với độ khó đoán của mật khẩu và năng lực phần cứng của đối thủ.

### Những tham số không nên nhầm lẫn

| Tham số | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| **PRF**, ví dụ HMAC-SHA-256 | Xác định hàm lặp và chiều dài khối PRF | Đổi SHA-1 → SHA-256 mà không lưu phiên bản làm bản ghi cũ không còn khớp |
| **Iterations** | Quyết định số lượt tính PRF trên mỗi khối đầu ra | Nhầm là thời gian tính theo millisecond; đặt một giá trị mà không đo |
| **Salt** | Giá trị ngẫu nhiên, riêng cho bản ghi | Dùng cùng salt cho mọi tài khoản hoặc dùng email làm salt |
| **Derived key length (dkLen)** | Độ dài byte đầu ra cần sử dụng | Tưởng tăng dkLen luôn tăng khả năng chống đoán, dù mật khẩu vẫn yếu |
| **Encoding/Unicode policy** | Cách biến mật khẩu thành byte | Đăng ký dùng UTF-8, đăng nhập tự trim/NFKC khác phiên bản |

Ví dụ, với HMAC-SHA-256, đầu ra PRF dài 32 byte. Đặt `dklen=32` thường đủ cho một verifier mẫu; yêu cầu đầu ra dài hơn một khối PRF khiến PBKDF2 tính thêm các khối, nhưng **không phải cách chính để thay cho việc hiệu chỉnh số vòng lặp**.

## 5. Salt riêng và tính an toàn khi bản backup bị lộ

Trong mô hình đe dọa quan trọng nhất của password hashing, đối thủ đã lấy được CSDL hoặc bản backup chứa:

- Tên tài khoản, email hoặc định danh người dùng.
- Tên thuật toán và PRF.
- Salt.
- Số vòng lặp và chiều dài kết quả.
- Digest hoặc chuỗi password verifier.

Salt **không phải bí mật**. Kẻ tấn công có thể đọc salt rồi thử lần lượt các mật khẩu ứng viên bằng cùng thuật toán và tham số. Salt ngẫu nhiên riêng làm giảm khả năng tái sử dụng phép tính giữa những tài khoản có cùng mật khẩu và ngăn sử dụng trực tiếp một bảng hash tính sẵn cho mọi người.

Nên để thư viện hoặc ứng dụng dùng **CSPRNG** tạo salt mới cho mỗi lần tạo verifier; một salt **16 byte ngẫu nhiên** là lựa chọn thông dụng. Không dùng giá trị cố định, timestamp, username hay dữ liệu dễ đoán rồi xem đó là salt ngẫu nhiên đủ mạnh.

**Ví dụ tình huống:** 100 người dùng cùng chọn một mật khẩu phổ biến. Với salt độc lập, đối thủ cần tính PBKDF2 theo từng salt thay vì sử dụng một kết quả duy nhất cho cả 100 bản ghi. Nhưng nếu mật khẩu nằm trong vài ứng viên đầu tiên, nhiều tài khoản vẫn có thể bị đoán. Work factor và salt phải được kết hợp với chính sách mật khẩu và bảo vệ dữ liệu.

### Pepper có giúp PBKDF2 mạnh hơn không?

**Pepper** là một bí mật bổ sung do dịch vụ quản lý, có thể tăng phòng vệ nếu chỉ bảng hash bị lộ nhưng pepper vẫn nằm trong secret manager/KMS/HSM độc lập. Nếu dùng pepper, phải có sơ đồ xác minh đã được thiết kế và kiểm chứng, chẳng hạn HMAC với khóa pepper ở bước tiền xử lý trước PBKDF2, và **không lưu kèm một verifier có thể bị thử đoán mà không cần pepper**.

Pepper không thay thế salt riêng, số vòng lặp phù hợp hay mật khẩu khó đoán; nó cũng đặt ra bài toán xoay vòng và khôi phục tài khoản khi bí mật thay đổi hoặc mất.

## 6. Chọn số vòng lặp: đo trước khi cố định

**Không có một số vòng lặp đúng cho mọi hệ thống và mọi thời điểm.** Khuyến nghị bảo mật và phần cứng thay đổi theo thời gian, trong khi tài nguyên của một thiết bị nhúng, container nhỏ và cụm máy chủ xác thực có thể rất khác nhau. Không nên lấy một con số trong ví dụ lập trình làm mốc tuân thủ hay bảo đảm an toàn.

Quy trình lựa chọn:

1. **Xác định ràng buộc:** thuật toán PBKDF2-HMAC nào được phép dùng, phiên bản thư viện, nghĩa vụ tuân thủ, CPU/RAM, số request đồng thời và giới hạn độ trễ.
2. **Đặt ngân sách xác minh:** xác định p95/p99 của API đăng nhập và phần thời gian có thể dành cho password KDF mà không làm ảnh hưởng trải nghiệm.
3. **Chuẩn bị các cấu hình ứng viên:** chọn một số vòng lặp tăng dần dựa trên hướng dẫn bảo mật còn hiệu lực và yêu cầu tổ chức; giữ nguyên PRF, salt length và dkLen khi so sánh.
4. **Benchmark với dữ liệu giả:** đo thời gian tính, p50/p95/p99 và CPU trên môi trường đại diện; đo cả mật khẩu đúng/sai nếu kiểm thử luồng đầy đủ.
5. **Đo dưới tải đồng thời:** nhiều lượt đăng nhập có thể chạy PBKDF2 cùng lúc; đo CPU saturation, thời gian chờ hàng đợi, timeout, năng lực autoscale và hiệu quả rate limiting.
6. **Đánh giá lại threat model:** đối thủ có thể có GPU/thiết bị chuyên dụng nên thời gian máy chủ không phải tốc độ tối đa của đối thủ; không bỏ qua chính sách mật khẩu mạnh và chống dò đoán trực tuyến.
7. **Triển khai theo giai đoạn và rà soát lại:** lưu tham số trong bản ghi; theo dõi tỷ lệ hash cũ, độ trễ, lỗi và tài nguyên sau khi tăng chi phí.

| Trường hợp quan sát | Hành động cần cân nhắc |
| --- | --- |
| KDF rất nhanh và CPU còn nhiều dự phòng | Thử tăng số vòng lặp, đo lại dưới tải |
| CPU bão hòa, p99 và hàng đợi tăng đột biến | Giới hạn concurrency, điều tiết lưu lượng và xem xét năng lực hạ tầng |
| Một hash cũ có ít vòng lặp | Xác minh theo chi phí cũ, sau đăng nhập đúng thì rehash |
| Tham số mới chỉ được đo trên laptop | Không dùng làm bằng chứng production; thử trên CPU/quota thật |
| Tuân thủ yêu cầu số vòng lặp hoặc module cụ thể | Kiểm tra văn bản và module thực tế, lưu minh chứng triển khai |
| Thay PRF và iterations cùng lúc | Cần lưu đủ metadata để verify bản ghi từng phiên bản |

### Không nhầm thời gian của một lần tính với thông lượng

Một phép PBKDF2 đơn lẻ có thể hoàn thành trong thời gian chấp nhận được, nhưng 100 yêu cầu đồng thời đều cần nhiều vòng HMAC. Khi CPU chạm ngưỡng, request phải chờ và p99 toàn API tăng cao. Vì vậy, cần đo **số tác vụ PBKDF2 đang chạy đồng thời**, CPU quota/throttling và queue wait, không chỉ thời gian của một phép thử tại máy nhàn rỗi.

## 7. Ví dụ Python: lưu verifier PBKDF2 có phiên bản

Ví dụ dưới đây sử dụng **thư viện chuẩn**: `hashlib.pbkdf2_hmac`, `secrets` và `hmac.compare_digest`. Chúng ta chọn **PBKDF2-HMAC-SHA-256**; dùng hai phiên bản số vòng lặp chỉ để minh họa chuyển đổi bản ghi cũ.

**Lưu ý:** các giá trị `120_000` và `300_000` trong ví dụ là **dữ liệu minh họa cho logic migration, không phải khuyến nghị cấu hình hiện hành, ngưỡng tối thiểu an toàn hay chứng nhận tuân thủ**. Số vòng lặp triển khai phải được lựa chọn theo chính sách và benchmark riêng.

```python
from dataclasses import dataclass
import hashlib
import hmac
import secrets


HASH_NAME = "sha256"
SALT_BYTES = 16
DERIVED_BYTES = 32
MAX_PASSWORD_BYTES = 1024

# Policy IDs không phải bí mật; chỉ cho phép những cấu hình đã duyệt.
POLICIES = {
    "pbkdf2-sha256-v1": 120_000,  # Ví dụ bản ghi legacy
    "pbkdf2-sha256-v2": 300_000,  # Ví dụ bản ghi hiện hành
}
CURRENT_POLICY = "pbkdf2-sha256-v2"


@dataclass(frozen=True)
class PasswordRecord:
    policy_id: str
    salt: bytes
    derived_key: bytes


def password_to_bytes(password: str) -> bytes:
    # Chính sách minh họa: giữ nguyên chuỗi Unicode rồi mã hóa UTF-8.
    # Không trim, casefold hoặc cắt dữ liệu âm thầm.
    if not isinstance(password, str):
        raise TypeError("Expected a Unicode string")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds application byte limit")
    return raw


def derive(password: bytes, salt: bytes, policy_id: str) -> bytes:
    # Không nhận iteration count tùy ý từ một bản ghi chưa kiểm tra.
    iterations = POLICIES[policy_id]
    return hashlib.pbkdf2_hmac(
        HASH_NAME,
        password,
        salt,
        iterations,
        dklen=DERIVED_BYTES,
    )


def create_record(password: str) -> PasswordRecord:
    raw = password_to_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    key = derive(raw, salt, CURRENT_POLICY)
    return PasswordRecord(CURRENT_POLICY, salt, key)


def verify_and_propose_upgrade(
    candidate: str,
    record: PasswordRecord,
) -> tuple[bool, PasswordRecord | None]:
    # Metadata hỏng phải được xử lý như lỗi bản ghi/hệ thống.
    # Không cho bản ghi tự yêu cầu hàng tỷ vòng lặp để gây DoS.
    if record.policy_id not in POLICIES:
        raise ValueError("Unrecognized verifier policy")
    if len(record.salt) != SALT_BYTES:
        raise ValueError("Invalid salt length")
    if len(record.derived_key) != DERIVED_BYTES:
        raise ValueError("Invalid derived key length")

    actual = derive(
        password_to_bytes(candidate),
        record.salt,
        record.policy_id,
    )
    if not hmac.compare_digest(actual, record.derived_key):
        return False, None

    if record.policy_id != CURRENT_POLICY:
        # Chỉ khi đã xác minh đúng mới tạo verifier mới với salt mới.
        return True, create_record(candidate)
    return True, None


if __name__ == "__main__":
    record = create_record("Passphrase ví dụ có dấu")
    ok, updated = verify_and_propose_upgrade(
        "Passphrase ví dụ có dấu", record
    )
    assert ok and updated is None
    assert not verify_and_propose_upgrade("Sai mật khẩu", record)[0]
```

### Bản ghi CSDL nên lưu gì?

Một biểu diễn logic có thể gồm:

```yaml
password_verifier:
  algorithm: pbkdf2-hmac
  prf: sha256
  policy_id: pbkdf2-sha256-v2
  iterations: 300000   # Ví dụ, không phải ngưỡng khuyến nghị
  salt_b64: "<Base64 của 16 byte salt>"
  derived_key_b64: "<Base64 của 32 byte kết quả>"
  input_policy: utf8-exact-v1
```

**Không có mật khẩu bản rõ** trong bản ghi. Khi lưu thực tế, dùng Base64 hoặc định dạng có cấu trúc khác để lưu bytes, đồng thời kiểm tra kích thước, thuật toán, PRF và tham số trước khi tính. Nếu lưu cả `policy_id` và `iterations`, chúng **phải khớp với policy được phê duyệt**; không tin giá trị iterations tùy ý khi xác minh.

Một bản ghi hash không nhất thiết phải mã hóa đúng như YAML này: có thể dùng format verifier riêng của thư viện nếu thư viện hỗ trợ versioning và parser được kiểm thử. Điều quan trọng là **tái tạo chính xác công thức PBKDF2** từ metadata, không cần biết lại mật khẩu gốc.

**Giới hạn ví dụ:** đoạn mã chưa có kiểm tra mật khẩu phổ biến/đã lộ, quy tắc độ dài tối thiểu, truy vấn CSDL, TLS, MFA, rate limiting, giới hạn tác vụ đồng thời hoặc log an toàn. Các lỗi metadata hoặc hạ tầng phải được xử lý riêng với trường hợp mật khẩu sai; không hiển thị chi tiết nội bộ cho người đăng nhập và không ghi mật khẩu hay derived key vào log.

## 8. Benchmark PBKDF2 đúng cách

Đoạn mã dưới đây minh họa benchmark **thời gian một phép dẫn xuất**, bằng đầu vào tổng hợp và các vòng lặp ứng viên. Không dùng mật khẩu thật của người dùng để benchmark.

```python
import hashlib
import math
import secrets
import statistics
import time


def nearest_rank(values: list[float], percentile: int) -> float:
    if not values or not 0 < percentile <= 100:
        raise ValueError("Invalid percentile")
    ordered = sorted(values)
    idx = math.ceil(len(ordered) * percentile / 100) - 1
    return ordered[idx]


def benchmark_pbkdf2(iterations: int, samples: int = 30) -> dict:
    password = secrets.token_bytes(24)
    salt = secrets.token_bytes(16)

    def derive_once():
        return hashlib.pbkdf2_hmac(
            "sha256", password, salt, iterations, dklen=32
        )

    for _ in range(3):
        derive_once()  # Warm-up, không tính vào số liệu

    times_ms = []
    for _ in range(samples):
        t0 = time.perf_counter()
        derive_once()
        times_ms.append((time.perf_counter() - t0) * 1000)

    return {
        "iterations": iterations,
        "samples": samples,
        "mean_ms": round(statistics.mean(times_ms), 2),
        "p50_ms": round(nearest_rank(times_ms, 50), 2),
        "p95_ms": round(nearest_rank(times_ms, 95), 2),
    }


if __name__ == "__main__":
    # Giá trị để THỬ, chưa phải cấu hình production.
    for rounds in (120_000, 300_000, 600_000):
        print(benchmark_pbkdf2(rounds))
```

Trong cùng một cấu hình PRF và chiều dài đầu ra, số vòng lặp lớn hơn thường tăng thời gian chạy gần tương ứng. Tuy vậy, kết quả thực tế phụ thuộc CPU, phiên bản thư viện, hệ điều hành, tần số CPU và những tác vụ chạy đồng thời.

**Không kết luận về p99 từ 30 mẫu**: giá trị p99 gần như mẫu lớn nhất, nên chưa phản ánh độ trễ đuôi khi API chịu tải. Để chọn cấu hình, bổ sung load test có kiểm soát trên môi trường tương đương production, đo **CPU/worker utilization, throughput, p95/p99 toàn API, queue wait, timeout và giới hạn tốc độ đăng nhập**.

Vì PBKDF2 chủ yếu tốn CPU, việc tăng số lượt xác minh đồng thời mà không giới hạn có thể làm bão hòa lõi xử lý và khiến nhiều request chờ; không thể giải quyết chỉ bằng cách nâng số HTTP worker. Hệ thống cần kiểm soát admission/concurrency, queue size và rate limiting, không tự động giảm iterations để tạo hash yếu hơn khi bị quá tải.

## 9. Nâng cấp PBKDF2: tăng iterations hoặc chuyển sang Argon2id

Khi thay đổi chính sách, bản ghi đang lưu **không tự được nâng cấp**. Nếu tài khoản còn verifier PBKDF2-HMAC-SHA-256 với số vòng lặp cũ, máy chủ phải sử dụng chính giá trị cũ khi kiểm tra mật khẩu nhập vào. Sau khi xác minh thành công, có thể tạo verifier với số vòng lặp mới hoặc chuyển thuật toán.

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu] --> B[Đọc metadata verifier]
    B --> C{Thuật toán và policy?}
    C -->|PBKDF2 cũ| D[Verify bằng PRF, iterations và salt cũ]
    C -->|Argon2id hiện hành| E[Verify bằng tham số Argon2id lưu trong hash]
    A --> D
    A --> E
    D --> F{Xác minh đúng?}
    E --> F
    F -->|Không| G[Từ chối xác thực]
    F -->|Có| H{Cần rehash?}
    H -->|Không| I[Tiếp tục xác thực và MFA]
    H -->|Có| J[Tạo hash mới từ mật khẩu vừa nhập, salt mới]
    J --> K[Cập nhật CSDL có điều kiện]
    K --> I
```

### Cập nhật không ghi đè mật khẩu mới

Nếu mã ví dụ trả về một bản ghi thay thế, hãy cập nhật bằng **so sánh phiên bản hoặc giá trị verifier hiện có**:

```sql
UPDATE users
SET password_verifier = :new_verifier,
    verifier_version = verifier_version + 1
WHERE id = :user_id
  AND verifier_version = :expected_version;
```

Đây là cú pháp mô tả ý tưởng optimistic concurrency; tích hợp bằng bind parameters và schema phù hợp của ứng dụng. Nếu số dòng cập nhật bằng 0, bản ghi có thể đã đổi trong một luồng khác, vì thế **không ghi đè**.

Để chuyển từ PBKDF2 sang Argon2id, phải có mã xác minh hai loại bản ghi trong giai đoạn migration. Chỉ sau khi mật khẩu được xác minh bằng **PBKDF2 cũ**, tạo **Argon2id mới từ chính mật khẩu ứng viên**. Không coi việc chạy `Argon2id(old_pbkdf2_digest)` là tương đương với việc tạo Argon2id trên mật khẩu gốc; lớp PBKDF2 cũ vẫn có thể giới hạn sức mạnh của cách chuyển đổi như vậy.

Một lượt đăng nhập trong giai đoạn migration có thể phải thực hiện **verify cũ + hash mới**, vì vậy cần benchmark cả đường xác minh và chuyển đổi, không chỉ đo tài khoản đã nâng cấp. Với tài khoản không đăng nhập hoặc hash không còn xác minh được, cần một luồng đặt lại mật khẩu an toàn.

## 10. PBKDF2 và dẫn xuất khóa cho dữ liệu cần giải mã

Cần phân biệt hai vai trò:

| Vai trò | Đầu ra PBKDF2 được sử dụng như thế nào? | Điều phải lưu |
| --- | --- | --- |
| **Password verification** | So sánh byte kết quả với verifier đã lưu | PRF, iterations, salt, digest, phiên bản chính sách đầu vào |
| **Encryption key derivation** | Dùng byte kết quả làm khóa cho AEAD để mã hóa/giải mã dữ liệu | PRF, iterations, salt, thuật toán AEAD, nonce, tag và ciphertext |

Nếu passphrase dùng để mở một file mã hóa, đối thủ có file đó thường cũng có đủ metadata để **thử đoán passphrase ngoại tuyến** bằng cách dẫn xuất khóa ứng viên và kiểm tra kết quả xác thực của bản mã. Do đó phải dùng passphrase khó đoán, KDF có chi phí thích hợp và AEAD được triển khai đúng.

**Không lấy chuỗi verifier PBKDF2 lưu trong CSDL đăng nhập làm khóa AES cho dữ liệu người dùng.** Bản ghi verifier có thể bị lộ và không được thiết kế làm khóa bí mật độc lập; hãy tách thiết kế dẫn xuất khóa cho mã hóa với thiết kế xác minh đăng nhập, sử dụng khóa/quản lý khóa phù hợp.

Nếu nguồn đầu vào đã là một **khóa ngẫu nhiên đủ entropy**, bài toán tạo nhiều khóa theo ngữ cảnh thường phù hợp hơn với **HKDF** hoặc cơ chế phân tách khóa tương đương. PBKDF2 không phải công cụ cần thiết để “làm mạnh” một khóa ngẫu nhiên vốn đã tốt.

## 11. PBKDF2 không thay thế các lớp bảo vệ đăng nhập

Ngay cả với cấu hình đã benchmark nghiêm túc, hệ thống vẫn phải xử lý:

- **Mật khẩu người dùng yếu hoặc đã lộ:** chặn các lựa chọn phổ biến, khuyến khích mật khẩu riêng bằng password manager hoặc passphrase được chọn ngẫu nhiên.
- **Thử đăng nhập trực tuyến:** giới hạn tốc độ hợp lý, phát hiện hành vi bất thường, cân nhắc MFA và tránh thông báo giúp liệt kê tài khoản.
- **Thử đoán ngoại tuyến:** kiểm soát quyền truy cập CSDL, mã hóa backup, bảo vệ bản dump, dùng salt riêng và chi phí KDF đủ cao.
- **Dữ liệu nhạy cảm trong log:** không ghi password, digest trung gian hoặc pepper; không nhúng mật khẩu vào URL hay các sự kiện telemetry.
- **Đầu vào Unicode:** định nghĩa nhất quán cách chuẩn hóa nếu có, mã hóa UTF-8 và giới hạn byte; không âm thầm trim hoặc cắt mật khẩu.
- **Rủi ro DoS:** giới hạn đầu vào, giới hạn concurrency và các tham số KDF có thể được thực thi; không chấp nhận số vòng lặp tùy ý từ bản ghi chưa kiểm tra.
- **Vòng đời bản ghi:** lưu metadata đủ để verify bản ghi cũ, theo dõi tỷ lệ rehash và có quy trình đặt lại mật khẩu an toàn.

Đặc biệt, một bản backup cũ có thể chứa verifier với ít vòng lặp hơn, ngay cả khi CSDL hiện tại đã nâng cấp. Chính sách bảo vệ và lưu giữ backup phải được xem xét riêng; cập nhật iterations hôm nay không làm các file đã rò rỉ trong quá khứ biến mất.

## 12. Những ngộ nhận thường gặp khi chọn PBKDF2

| Ngộ nhận | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “PBKDF2 là chuẩn nên luôn mạnh hơn Argon2id.” | Tiêu chuẩn hóa và đặc tính memory-hard là hai vấn đề khác nhau | Chọn theo môi trường, threat model, thư viện và ràng buộc thực tế |
| “Dùng PBKDF2 là tự động đạt FIPS.” | Còn phụ thuộc module được xác thực, phiên bản, cấu hình và phạm vi sử dụng | Kiểm tra yêu cầu tuân thủ và minh chứng cụ thể |
| “Cứ tăng iterations vô hạn là an toàn.” | Mật khẩu phổ biến vẫn có thể đoán sớm; CPU dịch vụ có thể bão hòa | Hiệu chỉnh theo rủi ro, tải và chính sách mật khẩu |
| “PBKDF2 dùng nhiều vòng lặp nên memory-hard.” | Tăng công việc HMAC chứ không yêu cầu RAM lớn theo tham số | Phân biệt PBKDF2 với Argon2id/scrypt |
| “Salt phải bí mật; lộ salt là mất an toàn.” | Salt được phép lưu cùng hash | Dùng salt ngẫu nhiên riêng; không xem salt là pepper |
| “Đổi PRF sang SHA-256 là hash cũ tự đổi theo.” | Bản ghi cũ cần PRF gốc để verify | Phiên bản hóa và rehash sau xác minh |
| “Có thể đặt iterations từ dữ liệu CSDL mà không kiểm tra.” | Metadata lỗi hoặc bị sửa có thể gây tải CPU rất lớn | Xác minh policy/giới hạn tham số trước khi chạy |
| “Tăng dkLen làm mật khẩu khó đoán hơn.” | Khả năng đoán phụ thuộc entropy, PRF và work factor, không chỉ chiều dài digest | Chọn dkLen theo đầu ra cần dùng, hiệu chỉnh iterations đúng cách |
| “Dùng SHA-256 trực tiếp trên mật khẩu cũng giống PBKDF2-HMAC-SHA-256.” | Hash nhanh một lần khác cơ bản với KDF nhiều vòng và salt | Sử dụng API PBKDF2 chuẩn hoặc thuật toán password hashing phù hợp |
| “Đổi cost xong thì có thể xóa mọi verifier cũ.” | Người dùng chưa đăng nhập không thể tự rehash nếu chưa biết mật khẩu | Duy trì xác minh cũ trong giai đoạn chuyển đổi hoặc buộc reset có kiểm soát |
| “MFA làm hash bị lộ không còn quan trọng.” | MFA giảm nguy cơ đăng nhập trái phép, nhưng mật khẩu đoán được có thể bị tái sử dụng | Bảo vệ hash/backup và xử lý mật khẩu yếu song song |

## 13. Bài tập ra quyết định

### Tình huống A — Hệ thống mới, không có ràng buộc đặc biệt

Một ứng dụng web mới có thư viện Argon2id được duy trì tốt, đủ RAM và khả năng benchmark. Một developer muốn dùng PBKDF2 chỉ vì “đã quen tên”.

**Câu hỏi:** Nên chọn thế nào?

**Gợi ý trả lời:** Thường ưu tiên **Argon2id** khi khả thi vì có chi phí bộ nhớ điều chỉnh được, phù hợp với mô hình dò đoán ngoại tuyến. PBKDF2 vẫn là một lựa chọn được tiêu chuẩn hóa nhưng nên có lý do cụ thể về tích hợp, tuân thủ hoặc khả năng hỗ trợ, thay vì chỉ dựa vào thói quen.

### Tình huống B — Tương thích legacy

Một hệ thống đang có bản ghi PBKDF2-HMAC-SHA-256 với số vòng lặp thấp hơn chính sách mới. Nhóm phát triển tăng iterations trong code rồi kỳ vọng mọi tài khoản lập tức được bảo vệ ở mức mới.

**Câu hỏi:** Điều gì thực sự xảy ra?

**Gợi ý trả lời:** Hash lưu cũ vẫn sử dụng tham số cũ. Hệ thống phải verify bằng tham số đi cùng bản ghi, rồi rehash từ mật khẩu vừa nhập sau khi xác minh thành công, cập nhật có điều kiện. Backup cũ vẫn giữ dữ liệu lịch sử.

### Tình huống C — Compliance

Một dự án yêu cầu dùng module mật mã thỏa một chương trình xác nhận cụ thể. Nhóm kỹ thuật chọn một thư viện PBKDF2 bất kỳ và ghi trong tài liệu “đã đạt tuân thủ”.

**Câu hỏi:** Có đủ căn cứ không?

**Gợi ý trả lời:** Không. Phải xác minh **module, phiên bản, cấu hình, phạm vi hoạt động và quy trình triển khai** phù hợp với yêu cầu áp dụng. Thuật toán PBKDF2 được tiêu chuẩn hóa không tự tạo ra chứng nhận cho mọi thư viện.

### Tình huống D — Tham số không tin cậy

Một bản ghi trong CSDL bị sửa thành `iterations = 2_000_000_000`. Dịch vụ đăng nhập lấy số đó và chạy PBKDF2 trực tiếp.

**Câu hỏi:** Nguy cơ gì xuất hiện?

**Gợi ý trả lời:** Một bản ghi bị sửa có thể buộc dịch vụ tiêu tốn CPU bất thường, gây DoS hoặc lỗi. Cần kiểm tra metadata, chỉ cho phép các policy đã phê duyệt và đặt giới hạn tài nguyên trước khi chạy KDF.

### Tình huống E — Dẫn xuất khóa mã hóa

Ứng dụng cho phép người dùng dùng passphrase để mở file mã hóa. Nhóm phát triển lưu digest PBKDF2 của passphrase rồi dùng **digest lưu công khai** làm khóa AES.

**Câu hỏi:** Sai ở đâu?

**Gợi ý trả lời:** Nếu digest được lưu cạnh file hoặc lộ ra, nó có thể trở thành chính khóa mã hóa, làm mất tính bí mật của nội dung. Phải thiết kế đường **dẫn xuất khóa từ passphrase do người dùng nhập**, lưu salt/tham số và dùng AEAD đúng cách; không dùng verifier công khai của hệ thống đăng nhập làm khóa.

## 14. Checklist trước khi quyết định dùng PBKDF2

1. **Xác định mục tiêu:** lưu password verifier, dẫn xuất khóa từ passphrase hay phân tách khóa từ bí mật nguồn mạnh?
2. **Ghi rõ lý do chọn PBKDF2:** tương thích legacy, yêu cầu tiêu chuẩn/tuân thủ, giới hạn thư viện hoặc năng lực hạ tầng.
3. **So sánh với Argon2id/scrypt:** đánh giá rủi ro dò đoán ngoại tuyến và khả năng dùng memory-hard trên hạ tầng thực.
4. **Chọn PRF và thư viện:** ưu tiên giao diện chuẩn được duy trì, ví dụ PBKDF2-HMAC-SHA-256 khi phù hợp; không tự cài đặt vòng lặp.
5. **Sinh salt độc lập:** CSPRNG, lưu salt cùng verifier và không tái sử dụng salt cố định.
6. **Hiệu chỉnh iterations:** dựa vào hướng dẫn bảo mật hiện hành, yêu cầu tuân thủ và benchmark p95/p99, CPU, throughput, tải đồng thời.
7. **Lưu metadata đủ:** thuật toán, PRF, số vòng lặp, salt, digest length và phiên bản quy tắc mã hóa mật khẩu.
8. **Validate trước khi verify:** giới hạn các policy/iterations cho phép, chiều dài trường và kích thước mật khẩu UTF-8; không nhận thông số KDF tùy ý.
9. **So sánh an toàn:** dùng hàm so sánh digest phù hợp từ thư viện; phân biệt lỗi bản ghi/lỗi hạ tầng với mật khẩu không khớp.
10. **Thiết kế migration:** xác minh theo định dạng cũ, rehash từ mật khẩu hợp lệ, cập nhật có điều kiện; không tự xoá bản ghi khi đổi cost.
11. **Bổ sung phòng vệ hệ thống:** MFA, rate limiting, TLS, kiểm soát quyền, mã hóa backup, quản lý phiên và log an toàn.
12. **Định kỳ đánh giá lại:** phần cứng thay đổi, tải tăng hoặc chính sách bảo mật mới có thể khiến số vòng lặp hiện tại không còn phù hợp.

**PBKDF2 đáng dùng khi yêu cầu tương thích, triển khai hoặc tuân thủ làm nó trở thành lựa chọn phù hợp và có thể kiểm chứng; không nên dùng chỉ vì nó quen thuộc.** Với hệ thống đăng nhập mới có đủ điều kiện, Argon2id thường là lựa chọn đầu tiên để chống dò đoán ngoại tuyến nhờ khả năng điều chỉnh chi phí bộ nhớ. Khi chọn PBKDF2, hãy dùng HMAC từ thư viện đáng tin cậy, salt ngẫu nhiên riêng, số vòng lặp đo đạc trên hạ tầng thực, bản ghi có phiên bản và quy trình rehash để mật khẩu tiếp tục được bảo vệ khi hệ thống phát triển.
