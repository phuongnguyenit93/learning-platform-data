# PBKDF2 là gì?

**Chương:** PBKDF2  
**Chủ đề:** PBKDF2 là gì  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Trình bày **PBKDF2 (Password-Based Key Derivation Function 2)** hoạt động như thế nào và vì sao nó khác với một lần tính SHA-256.
2. Phân biệt **mật khẩu, salt, hàm giả ngẫu nhiên HMAC, số vòng lặp, độ dài khóa dẫn xuất** và chuỗi bộ xác minh dùng để lưu trữ.
3. Phân tích giới hạn của PBKDF2 trước **dò đoán ngoại tuyến**, nhất là sự khác biệt với các KDF **memory-hard** như Argon2id và scrypt.
4. Dùng thư viện chuẩn để tạo và xác minh mật khẩu PBKDF2-HMAC-SHA256 với salt ngẫu nhiên riêng, kiểm tra kết quả an toàn và giới hạn dữ liệu đầu vào.
5. Xây dựng kế hoạch đo hiệu năng, điều chỉnh `iterations`, nâng cấp bộ xác minh cũ và bảo vệ endpoint đăng nhập khỏi lạm dụng.

## 1. Định nghĩa PBKDF2

**PBKDF2** là thuật toán dẫn xuất khóa dựa trên mật khẩu, được mô tả trong **PKCS #5 / RFC 8018**. Thuật toán nhận một mật khẩu, một salt, số vòng lặp và độ dài đầu ra mong muốn, rồi tạo ra một dãy byte dẫn xuất có thể dùng làm khóa hoặc thành phần của **password verifier**.

Khi dùng để **lưu mật khẩu**, ứng dụng không lưu mật khẩu gốc. Ứng dụng lưu một định dạng có thông tin về thuật toán, salt, số vòng lặp và kết quả dẫn xuất. Khi người dùng đăng nhập, máy chủ chạy lại PBKDF2 với mật khẩu ứng viên và thông số đã lưu, sau đó so sánh kết quả một cách an toàn.

```text
Khi đăng ký:
  mật khẩu + salt ngẫu nhiên + iterations + HMAC-SHA256
              |
              v
      PBKDF2-HMAC-SHA256
              |
              v
  lưu {algorithm, iterations, salt, derived_key}

Khi đăng nhập:
  mật khẩu ứng viên + salt/iterations đã lưu
              |
              v
      PBKDF2-HMAC-SHA256
              |
              v
   so với derived_key đã lưu -> đúng / sai
```

**Điểm mấu chốt:** PBKDF2 không tạo mật khẩu “không thể đoán được”. Nó **làm tăng chi phí kiểm tra từng mật khẩu ứng viên**. Một mật khẩu phổ biến như `12345678` vẫn có thể nằm trong những ứng viên kẻ tấn công thử đầu tiên, dù KDF sử dụng nhiều vòng lặp.

### PBKDF2 không phải mã hóa mật khẩu

Mã hóa thông thường cho phép **khôi phục bản rõ khi có khóa giải mã**. PBKDF2 là hàm dẫn xuất một chiều cho mục đích này; từ bộ xác minh không có thao tác giải mã lấy lại mật khẩu gốc. Khi người dùng quên mật khẩu, hệ thống cần **luồng đặt lại mật khẩu** chứ không phải “giải mã hash”.

PBKDF2 cũng **không phải bản thân một thuật toán mã hóa**. Khi dùng PBKDF2 để dẫn xuất khóa mã hóa, một thuật toán mã hóa khác (ví dụ một chế độ mã hóa xác thực được chọn đúng) mới thực hiện việc mã hóa/giải mã dữ liệu.

## 2. Vì sao không chỉ dùng SHA-256?

SHA-256 được thiết kế để tính hash nhanh; điều đó rất tốt khi kiểm tra tính toàn vẹn tệp hoặc làm thành phần của giao thức mật mã. Nhưng tốc độ cao trở thành nhược điểm khi đối phương lấy được bản sao bảng mật khẩu.

Giả sử database chứa:

```text
user_id: 42
password_hash: SHA256(password)
```

Kẻ tấn công có thể chuẩn bị danh sách mật khẩu phổ biến, tính SHA-256 hàng loạt trên hạ tầng riêng và so với hash bị lộ. **Rate limit tại API đăng nhập không có tác dụng** với phép thử offline này.

Thay vì hash nhanh một lần, PBKDF2 lặp lại một **hàm giả ngẫu nhiên (PRF)** như HMAC-SHA256 nhiều lần cho mỗi khối đầu ra. Tăng số vòng lặp làm cả máy chủ và kẻ đoán phải trả thêm chi phí tính toán cho từng ứng viên.

| Giải pháp | Có salt/work factor chuyên dụng? | Ý nghĩa trước offline guessing |
| --- | --- | --- |
| `SHA256(password)` | Không | Quá nhanh để dùng riêng làm password verifier |
| `SHA256(salt || password)` | Có thể có salt, **không** có work factor thích hợp | Salt giảm tính toán trước, nhưng mỗi lần thử vẫn rất nhanh |
| `PBKDF2-HMAC-SHA256(password, salt, iterations)` | Có | Tăng chi phí CPU theo số vòng lặp |
| Argon2id/scrypt | Có, thêm tham số bộ nhớ | Tăng chi phí CPU và bộ nhớ, hạn chế lợi thế của phần cứng chạy song song trong nhiều tình huống |

**Salt và số vòng lặp là hai lớp bảo vệ khác nhau.** Salt ngẫu nhiên riêng cho từng bản ghi hạn chế tái sử dụng kết quả và việc nhận diện mật khẩu trùng nhau. Số vòng lặp làm việc thử một ứng viên trở nên đắt hơn. Thiếu salt hoặc dùng số vòng quá thấp đều làm giảm khả năng chống chịu của cơ chế lưu mật khẩu.

## 3. Các thành phần và tham số của PBKDF2

PBKDF2 thường được ký hiệu:

```text
DK = PBKDF2(PRF, P, S, c, dkLen)
```

Trong đó:

| Tham số | Ý nghĩa | Thực hành phù hợp |
| --- | --- | --- |
| `PRF` | Hàm giả ngẫu nhiên, thường là HMAC với SHA-256 hoặc SHA-512 | Chọn rõ tên thuật toán, không dựa vào mặc định mơ hồ |
| `P` | Mật khẩu đầu vào ở dạng byte | Xác định chính sách UTF-8/Unicode, không tự cắt hoặc trim |
| `S` | Salt của lần dẫn xuất | Sinh bằng CSPRNG, **riêng cho mỗi mật khẩu**, thường ít nhất 16 byte |
| `c` | Số vòng lặp, số nguyên dương | Chọn từ hướng dẫn hiện hành và benchmark, lưu cùng kết quả |
| `dkLen` | Số byte đầu ra cần dẫn xuất | Dùng độ dài phù hợp mục đích; với ví dụ verifier SHA-256 chọn 32 byte |

Một số hệ thống gọi `c` là `iterations` hoặc `iteration_count`. Nó là **work factor** của PBKDF2. Khác với Argon2id, PBKDF2 không có tham số ngân sách bộ nhớ làm việc kiểu `memory_cost` để tạo hiệu ứng memory-hard.

### Salt phải là ngẫu nhiên và duy nhất theo lần hash

Trong quy trình tạo password verifier, mỗi lần đặt mật khẩu nên tạo salt bằng **bộ sinh số ngẫu nhiên an toàn** (CSPRNG). Không dùng username, email, timestamp, một chuỗi cố định hoặc `Math.random()` để làm salt. Salt thường **không cần giữ bí mật**; có thể lưu ngay cạnh output PBKDF2.

Nếu cùng một mật khẩu được tạo hash hai lần với salt khác nhau, hai kết quả dẫn xuất dự kiến sẽ khác nhau. Điều này không chứng minh mật khẩu đã mạnh, nhưng làm giảm lợi ích của việc tính trước hoặc so sánh trực tiếp các hash giữa người dùng.

### Iterations không phải độ dài mật khẩu

Tăng `iterations` **không** kéo dài mật khẩu và cũng không tạo thêm entropy cho mật khẩu người dùng đã chọn. Nó chỉ làm công việc cần thực hiện cho một ứng viên tăng lên. Không nên nói “mật khẩu 8 ký tự trở thành mật khẩu 16 ký tự” sau khi tăng số vòng PBKDF2.

### dkLen khác với số vòng lặp

`dkLen` là độ dài đầu ra. Nếu PBKDF2-HMAC-SHA256 xuất 32 byte, chuỗi hex có thể chứa 64 ký tự, nhưng đó không phải 64 ký tự mật khẩu. Tăng `dkLen` không tự nhiên tạo hiệu ứng phòng brute force tương đương tăng số vòng hay thay sang memory-hard KDF.

## 4. PBKDF2 hoạt động bên trong như thế nào?

PBKDF2 chia kết quả dẫn xuất thành một hoặc nhiều **khối đầu ra**, mỗi khối được tính bằng một chuỗi PRF lặp lại rồi XOR các giá trị trung gian. Đây là công thức rút gọn để hiểu ý tưởng, không phải hướng dẫn tự triển khai:

```text
Với khối thứ i:
  U_1 = PRF(P, S || INT_32_BE(i))
  U_2 = PRF(P, U_1)
  U_3 = PRF(P, U_2)
  ...
  U_c = PRF(P, U_(c-1))

  T_i = U_1 XOR U_2 XOR ... XOR U_c

Đầu ra:
  DK = các khối T_1 || T_2 || ... ghép lại,
       sau đó lấy đúng dkLen byte.
```

Ở đây `INT_32_BE(i)` là chỉ số khối mã hóa thành **4 byte theo thứ tự big-endian**; `||` là phép nối byte; `XOR` là phép XOR theo bit.

Nếu PRF là HMAC-SHA256, mỗi giá trị `U_j` là kết quả HMAC dựa trên mật khẩu làm khóa PRF. Để tạo một khối đầu ra, PBKDF2 phải thực hiện `c` lần PRF liên tiếp. Số khối cần tính tùy thuộc `dkLen` và độ dài đầu ra của PRF.

```mermaid
flowchart TD
    A["Mật khẩu P + salt S + c vòng + PRF"] --> B["Tính U1 = PRF(P, S || block_index)"]
    B --> C["Lặp U2 ... Uc, mỗi lần dùng kết quả trước"]
    C --> D["XOR U1 ... Uc tạo khối đầu ra Ti"]
    D --> E{"Đủ dkLen byte?"}
    E -->|Chưa| F["Tăng block_index và tính khối tiếp"]
    F --> B
    E -->|Rồi| G["Ghép/truncate đầu ra đúng dkLen byte"]
```

Lưu ý trong công thức: với mỗi khối, chuỗi PRF phụ thuộc kết quả bước trước, nên không thể đơn giản thực hiện **mọi vòng của cùng một khối** độc lập hoàn toàn. Tuy nhiên, các **ứng viên mật khẩu khác nhau** vẫn có thể được thử song song trên GPU/ASIC. Đây là một lý do PBKDF2 không có cùng lợi thế memory-hard như Argon2id và scrypt.

**Không tự viết PBKDF2 bằng vòng lặp HMAC trong ứng dụng production.** Thư viện chuẩn giúp xử lý độ dài đầu ra, biểu diễn byte, số vòng và các chi tiết giao thức một cách đáng tin cậy hơn.

## 5. Cần lưu những gì trong database?

Một bản ghi PBKDF2 cho mục đích xác minh mật khẩu cần lưu **đủ thông số để verify lại về sau**:

```text
account_id          = 42
password_scheme     = pbkdf2_hmac_sha256
scheme_version      = 1
iterations          = <giá trị đã dùng>
salt                = <byte ngẫu nhiên, mã hóa an toàn>
derived_key         = <byte kết quả PBKDF2, mã hóa an toàn>
```

Ví dụ một định dạng minh họa:

```text
pbkdf2_sha256$600000$<salt-base64url>$<derived-key-base64url>
```

Con số `600000` ở đây **chỉ là ví dụ về cách biểu diễn work factor**, không phải tuyên bố đây là mức bắt buộc hoặc phù hợp cho mọi phần cứng ở mọi thời điểm. `<salt-base64url>` và `<derived-key-base64url>` là placeholder, không phải dữ liệu xác thực thực.

**Không lưu** mật khẩu gốc, bản ghi “mật khẩu đã mã hóa để giải mã khi quên”, hay các kết quả trung gian `U_1`...`U_c`. Nếu dùng pepper, phải giữ bí mật đó **ngoài database**, có thiết kế riêng và phân quyền.

### Hash format nên có phiên bản

Một hệ thống sẽ thay đổi cấu hình theo thời gian. Nếu chỉ lưu chuỗi kết quả 32 byte mà không lưu salt, PRF và iterations, hệ thống sẽ khó hoặc không thể verify đúng khi tham số mặc định được nâng cấp.

Metadata là **thông tin công khai về thuật toán**, không phải bí mật cần giấu. Bảo mật đến từ mật khẩu khó đoán, salt riêng, KDF đủ chi phí và kiểm soát truy cập vào dữ liệu.

## 6. Mô hình đe dọa: PBKDF2 bảo vệ điều gì?

### 6.1. Khi database hash bị rò rỉ

Giả sử đối phương có toàn bộ `salt`, `derived_key`, PRF và số vòng lặp. Họ vẫn phải thử mật khẩu ứng viên, tính lại PBKDF2 và đối chiếu. Không cần truy cập API đăng nhập nữa.

Lúc này, chi phí mỗi ứng viên phụ thuộc vào PRF và số vòng lặp, cùng phần cứng tối ưu của kẻ tấn công. PBKDF2 có thể làm chậm đáng kể so với SHA-256 một vòng, nhưng **không ngăn** ứng viên quá phổ biến được thử thành công.

### 6.2. Khi kẻ tấn công thử trực tuyến

Đối phương gửi yêu cầu login, có thể cố thực hiện rất nhiều phép PBKDF2 trên hạ tầng máy chủ. Cần **rate limit**, giám sát tự động hóa, MFA/passkey, giới hạn số KDF đồng thời và bảo vệ session. Work factor quá cao mà không giới hạn tải có thể trở thành cơ hội gây **từ chối dịch vụ**.

### 6.3. Khi mật khẩu gốc đã bị lộ

Nếu mật khẩu chính xác đã bị lấy từ dịch vụ khác và người dùng tái sử dụng, PBKDF2 không chặn đăng nhập bằng mật khẩu đúng. MFA/passkey, phát hiện credential stuffing và buộc đổi mật khẩu trong tình huống phù hợp sẽ là lớp phòng vệ quan trọng.

| Kiểu tấn công | Vai trò của PBKDF2 | Lớp bảo vệ bổ sung |
| --- | --- | --- |
| Offline guessing sau lộ hash | Làm tốn CPU cho mỗi ứng viên | Salt riêng, mật khẩu mạnh, bảo vệ DB, pepper nếu thiết kế đúng |
| Online brute force | Làm mỗi verify tốn thời gian, **không đủ** để chống tự động hóa | Rate limit, MFA, giám sát, kiểm soát concurrent KDF |
| Credential stuffing | Không ngăn mật khẩu đúng đã bị lộ | MFA/passkey, mật khẩu riêng cho mỗi dịch vụ |
| Lộ source code | Thuật toán không dựa vào việc giấu công thức | Secret management, cập nhật thư viện, kiểm soát quyền |
| Đánh cắp session token | Không xử lý vấn đề phiên | Session management, rotation/revocation, TLS |

## 7. PBKDF2 so với Argon2id, bcrypt và scrypt

PBKDF2 là lựa chọn lâu đời, được chuẩn hóa và có hỗ trợ rộng ở nhiều nền tảng. Tuy nhiên, với password hashing mới, các hướng dẫn bảo mật thường ưu tiên **Argon2id** nếu thư viện và môi trường hỗ trợ.

| Thuật toán | Cách tạo chi phí | Ưu điểm nổi bật | Hạn chế cần xem xét |
| --- | --- | --- | --- |
| **Argon2id** | CPU + bộ nhớ, tham số `m/t/p` | Memory-hard, có cơ chế cân bằng các kiểu truy cập bộ nhớ | Cần benchmark RAM khi nhiều request cùng chạy |
| **scrypt** | CPU + bộ nhớ, tham số `N/r/p` | Memory-hard, thư viện được hỗ trợ trên nhiều nền tảng | Tham số và mức tiêu thụ tài nguyên phải cấu hình cẩn thận |
| **bcrypt** | CPU, cost thường theo thang gần `2^cost` | Hệ sinh thái lâu đời, phù hợp hỗ trợ hash legacy | Nhiều triển khai giới hạn 72 byte; không memory-hard như Argon2id |
| **PBKDF2-HMAC** | CPU, `iterations` vòng PRF | Chuẩn hóa lâu đời, dễ tương thích, phù hợp một số ràng buộc nền tảng/tuân thủ | Không memory-hard; có thể tối ưu mạnh trên GPU/ASIC |
| **SHA-256 trực tiếp** | Tính nhanh | Phù hợp các mục đích hash chung | Không phù hợp để lưu mật khẩu riêng lẻ |

**Không so sánh trực tiếp các con số tham số:** `iterations=600000` của PBKDF2 không có nghĩa “mạnh hơn” Argon2id với `time_cost=3`. Các thuật toán có cơ chế và đơn vị khác nhau.

### Khi nào PBKDF2 vẫn có vai trò?

PBKDF2 có thể được cân nhắc khi:

- Một hệ thống **đang lưu PBKDF2 hash**, cần tiếp tục xác minh và nâng cấp số vòng/thuật toán mà không khóa tài khoản.
- Nền tảng hỗ trợ tốt PBKDF2 trong thư viện chuẩn nhưng chưa có triển khai Argon2id/scrypt đáng tin cậy.
- Môi trường có **yêu cầu tương thích hoặc đánh giá tuân thủ** gắn với một thuật toán và mô-đun mật mã cụ thể. Cần xác nhận **chính xác** yêu cầu và tính hợp lệ của bản triển khai, không mặc định mọi lời gọi PBKDF2 đều được chứng nhận.
- Hệ thống cần **dẫn xuất khóa từ mật khẩu** cho một trường hợp sử dụng được thiết kế riêng, ví dụ dẫn xuất khóa bảo vệ dữ liệu, với mô hình đe dọa và tham số được đánh giá.

Không nên chọn PBKDF2 **chỉ vì** “HMAC-SHA256 phổ biến nên đủ nhanh” khi threat model đặt trọng tâm vào lộ DB và đối phương có phần cứng song song mạnh.

## 8. Work factor: chọn số vòng lặp thế nào?

Không có một giá trị `iterations` duy nhất phù hợp mọi máy chủ, thời điểm và chuẩn tuân thủ. Chọn tham số cần dựa trên **hướng dẫn hiện hành**, yêu cầu tổ chức và **benchmark trên phần cứng đại diện production**.

### Quy trình lựa chọn

1. **Chốt PRF và định dạng** — ví dụ `PBKDF2-HMAC-SHA256`; không dùng mặc định mơ hồ như “PBKDF2” mà không ghi hàm HMAC.
2. **Chọn số vòng khởi điểm** từ hướng dẫn được duy trì/đòi hỏi tuân thủ, sau đó đo chứ không dùng ví dụ trong bài như cấu hình bắt buộc.
3. Đo hash và verify **riêng**, lấy mẫu p50, p95, p99 trên máy/container thật.
4. Kiểm thử khi nhiều request đăng nhập, đăng ký, đổi mật khẩu và reset dùng chung năng lực CPU.
5. **Giới hạn số KDF đồng thời** và độ dài hàng đợi. Không dùng số vòng cực lớn thay thế rate limit.
6. Lưu `iterations` trong từng bản ghi để có thể tăng cấu hình cho tài khoản mới và rehash hash cũ sau xác minh thành công.
7. Theo dõi tỷ lệ hash cũ, thời gian verify, lỗi timeout và số request bị điều tiết theo thời gian.

### Ví dụ sức chứa dưới tải

Giả sử benchmark trên máy chủ cho thấy trung bình **một lần verify mất 0,15 giây** với cấu hình cụ thể. Nếu trung bình có **20 verify/giây**, định luật Little cho một hệ thống ổn định cho ước lượng:

```text
Số phép verify đồng thời trung bình ≈ tốc độ × thời gian
                                   ≈ 20/giây × 0,15 giây
                                   ≈ 3 phép
```

Đây chỉ là minh họa **trung bình**, không chứng minh peak concurrency là 3 hoặc CPU luôn có khả năng duy trì 20 verify/giây. Thời gian verify còn tăng khi hệ thống bị tranh chấp tài nguyên. Phải thử tải ở đỉnh, không chỉ tính từ số trung bình.

**Lưu ý:** PBKDF2 thường tiêu tốn CPU nhưng không buộc mỗi phép sử dụng nhiều RAM như Argon2id/scrypt. Kẻ tấn công với GPU/ASIC có thể chạy nhiều ứng viên song song trên hạ tầng riêng, nên số mili giây đo trên máy chủ không phải phép quy đổi trực tiếp sang khả năng tấn công.

## 9. Ví dụ Python: lưu và xác minh PBKDF2-HMAC-SHA256

Python cung cấp `hashlib.pbkdf2_hmac`, `secrets.token_bytes` và `hmac.compare_digest`. Ví dụ sau triển khai một định dạng **minh họa có version** cho bản ghi password verifier, dùng salt ngẫu nhiên, từ chối đầu vào quá lớn và giới hạn số vòng đọc từ bản ghi.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2_sha256_v1"
ITERATIONS = 600_000       # Minh họa; xác định bằng khuyến nghị + benchmark
MIN_ACCEPTED_ITERATIONS = 100_000   # Chỉ là chính sách ví dụ cho dữ liệu legacy
MAX_ACCEPTED_ITERATIONS = 2_000_000 # Chặn metadata gây tải vượt ngân sách
SALT_BYTES = 16
DERIVED_BYTES = 32
MAX_PASSWORD_BYTES = 1_024

def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Mật khẩu không hợp lệ")
    # Ví dụ chọn giữ nguyên Unicode đầu vào, không trim/đổi chữ.
    # Nếu sản phẩm sử dụng NFC, phải áp dụng cùng quy tắc lúc verify.
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Mật khẩu vượt giới hạn kích thước")
    return raw

def _encode_b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")

def _decode_b64(text: str) -> bytes:
    # Hàm này chỉ dùng với chuỗi do hệ thống quản lý;
    # kiểm tra định dạng/độ dài vẫn cần bên ngoài.
    return base64.urlsafe_b64decode(text.encode("ascii"))

def create_password_verifier(password: str) -> str:
    raw = _password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.pbkdf2_hmac(
        "sha256", raw, salt, ITERATIONS, dklen=DERIVED_BYTES
    )
    return "$".join([
        SCHEME,
        str(ITERATIONS),
        _encode_b64(salt),
        _encode_b64(derived),
    ])

def verify_password(password: str, stored: str) -> bool:
    try:
        if not isinstance(stored, str) or len(stored) > 512:
            return False

        scheme, iterations_text, salt_text, digest_text = stored.split("$")
        if scheme != SCHEME or not iterations_text.isdecimal():
            return False

        iterations = int(iterations_text)
        if not (MIN_ACCEPTED_ITERATIONS <= iterations <= MAX_ACCEPTED_ITERATIONS):
            return False

        salt = _decode_b64(salt_text)
        expected = _decode_b64(digest_text)
        if len(salt) != SALT_BYTES or len(expected) != DERIVED_BYTES:
            return False

        raw = _password_bytes(password)
        actual = hashlib.pbkdf2_hmac(
            "sha256", raw, salt, iterations, dklen=DERIVED_BYTES
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeError, binascii.Error):
        return False

def needs_rehash(stored: str) -> bool:
    # Chỉ gọi sau khi verify thành công.
    scheme, iterations_text, _, _ = stored.split("$")
    return scheme != SCHEME or int(iterations_text) != ITERATIONS
```

**Giới hạn của ví dụ:** đây là mẫu học thuật, không phải một thư viện sản xuất hoàn chỉnh. Hệ thống thật phải áp dụng password policy, danh sách mật khẩu bị lộ, Unicode normalization/versioning phù hợp, rate limit, MFA, quyền truy cập, error handling và giám sát. Các hash được tạo bởi framework khác có thể dùng định dạng, thuật toán hoặc quy tắc mã hóa khác và cần bộ xác minh tương ứng.

### Thử với mật khẩu giả lập

```python
test_password = "passphrase-gia-lap-khong-dung-that"
stored = create_password_verifier(test_password)

assert verify_password(test_password, stored)
assert not verify_password("mat-khau-sai", stored)
assert not needs_rehash(stored)

# Salt riêng cho từng lần hash:
stored_again = create_password_verifier(test_password)
assert stored != stored_again
assert verify_password(test_password, stored_again)
```

Không đưa mật khẩu thật hoặc bộ xác minh của người dùng vào tài liệu, log, test report hoặc hệ thống kiểm thử chia sẻ.

### Tại sao dùng `compare_digest`?

`hmac.compare_digest` được thiết kế cho so sánh dữ liệu bí mật với hành vi thời gian nhất quán hơn so với so sánh chuỗi bằng tay. Điều này là **một biện pháp bảo vệ cục bộ**, không đảm bảo toàn bộ endpoint không có chênh lệch thời gian (DB lookup, người dùng không tồn tại, kích thước đầu vào và lỗi network vẫn có thể khác).

### Tại sao giới hạn `iterations` khi đọc từ DB?

Nếu dữ liệu hoặc metadata trong bản ghi bị sửa thành con số khổng lồ, một lời gọi verify có thể tiêu thụ CPU quá lâu. Dùng **giới hạn theo chính sách và phân loại dữ liệu legacy** để tránh chi phí không kiểm soát, nhưng cũng không từ chối các tài khoản cũ hợp lệ chỉ vì đã đổi mặc định. Các ngưỡng min/max trong code **chỉ minh họa** và cần được thiết kế theo dữ liệu thật.

**Lưu ý tương thích:** nếu nâng PRF từ SHA-1 sang SHA-256, đổi độ dài salt, chuẩn hóa Unicode hoặc thay format, cần version hóa scheme để verify chính xác hash cũ. Không âm thầm “đọc” mọi bản ghi bằng chính sách mới.

## 10. Làm thế nào để nâng cấp số vòng lặp hoặc thuật toán?

Giả sử ứng dụng trước đây dùng `PBKDF2-HMAC-SHA256` với số vòng thấp. Nhóm kỹ thuật quyết định nâng số vòng hoặc chuyển sang Argon2id.

**Không thể “tăng số vòng” trên hash cũ bằng cách thay một trường số trong DB.** Hash là kết quả dẫn xuất bằng **tham số cũ**. Đổi `iterations` mà không tính lại từ mật khẩu gốc khiến kết quả xác minh không khớp.

Quy trình an toàn:

1. Đọc format hash cũ: scheme, PRF, iterations, salt, derived key và quy tắc tiền xử lý trước đây.
2. Xác minh ứng viên mật khẩu bằng **đúng tham số và thuật toán đã lưu**.
3. Chỉ khi xác minh thành công, đánh giá hash có cần nâng cấp hay không.
4. Tạo hash mới từ **mật khẩu vừa xác minh**, dùng salt mới, tham số/thuật toán hiện hành.
5. Cập nhật bản ghi bằng cơ chế **compare-and-swap** hoặc transaction kiểm tra hash vẫn là giá trị cũ, không ghi đè yêu cầu đổi/reset mật khẩu chạy song song.
6. Theo dõi tỷ lệ bản ghi legacy và có luồng đặt lại mật khẩu an toàn cho tài khoản lâu không đăng nhập.

```mermaid
flowchart TD
    A["Người dùng đăng nhập"] --> B["Nhận diện hash format và chính sách cũ"]
    B --> C["Verify mật khẩu ứng viên với salt/PRF/iterations cũ"]
    C --> D{"Verify thành công?"}
    D -->|Không| E["Từ chối chung và điều tiết thử sai"]
    D -->|Có| F{"Cần nâng cấp?"}
    F -->|Không| G["MFA / kiểm tra rủi ro và cấp phiên"]
    F -->|Có| H["Tạo hash với salt mới, work factor/Argon2id hiện hành"]
    H --> I["Compare-and-swap; tránh ghi đè thay đổi đồng thời"]
    I --> G
```

Khi **reset mật khẩu hợp lệ**, có thể trực tiếp tạo hash mới từ **mật khẩu mới** bằng cấu hình hiện hành; không cần giải mã hash cũ. Khi chuyển từ PBKDF2 sang Argon2id, các tài khoản còn hash PBKDF2 phải tiếp tục được verify bởi nhánh legacy có kiểm soát cho đến khi chuyển đổi hoặc buộc reset theo quy trình.

## 11. PBKDF2 dùng để dẫn xuất khóa mã hóa khác gì lưu password hash?

PBKDF2 ban đầu là một **KDF từ mật khẩu**, nên có thể dẫn xuất khóa sử dụng bởi một hệ mã hóa khác. Hai mục đích có những yêu cầu khác nhau:

| Dùng làm password verifier | Dùng để dẫn xuất khóa bảo vệ dữ liệu |
| --- | --- |
| Lưu salt, tham số và kết quả dẫn xuất để so sánh khi đăng nhập | Lưu salt, tham số và metadata mã hóa; khóa dẫn xuất dùng với thuật toán mã hóa đúng |
| Không có thao tác giải mã mật khẩu | Dữ liệu được mã hóa có thể giải mã nếu có đúng mật khẩu và metadata cần thiết |
| Tài khoản có thể đặt lại mật khẩu bằng thay verifier | Đổi mật khẩu mã hóa dữ liệu có thể cần giải mã/mã hóa lại khóa dữ liệu hoặc cơ chế bao khóa |
| Nếu hash bị lộ, đối phương thử mật khẩu offline | Nếu ciphertext và metadata bị lộ, đối phương cũng có thể thử mật khẩu offline để kiểm tra khả năng giải mã |

Dùng PBKDF2 để tạo khóa mã hóa phải quan tâm thêm đến **quản lý khóa, authentication tag, IV/nonce, kết cấu dữ liệu và khôi phục**. Không thể kết luận “đã dùng PBKDF2 nên dữ liệu được mã hóa an toàn” nếu thuật toán mã hóa hoặc cách xử lý nonce có lỗi.

Trong hệ thống lưu mật khẩu, thông thường **không lưu mật khẩu dạng có thể giải mã**. Có yêu cầu reset thì dùng luồng đặt lại thông tin xác thực, không giữ khóa mã hóa để “xem lại mật khẩu” cho người dùng.

## 12. PBKDF2, pepper và tuân thủ

### Pepper không phải salt

**Pepper** là bí mật hệ thống được quản lý ngoài DB, có thể dùng chung cho nhiều tài khoản. Nếu tổ chức bổ sung pepper, phải thiết kế cách kết hợp và xác minh rõ ràng, quản lý trong secret manager/KMS/HSM, version hóa và có kế hoạch xoay vòng. Không đơn giản lưu pepper cạnh PBKDF2 salt rồi gọi đó là lớp bảo vệ mới.

Nếu chọn HMAC có khóa ngoài DB cho một sơ đồ tiền/hậu xử lý, cần **không lưu một bộ xác minh không pepper** mà kẻ tấn công có thể dùng để bỏ qua lớp bí mật khi DB bị lộ. Phương án pepper có thể làm thay đổi quy trình migration và khả năng khôi phục khi khóa bị mất.

### Về tiêu chuẩn và FIPS

PBKDF2 được mô tả trong PKCS #5/RFC 8018 và có hướng dẫn ứng dụng của NIST. Một số môi trường có yêu cầu dùng thuật toán và **mô-đun mật mã đã được đánh giá** thích hợp, khi đó PBKDF2-HMAC có thể phù hợp với ràng buộc cụ thể.

Tuy nhiên, **một lời gọi PBKDF2-HMAC-SHA256 không tự động biến toàn bộ ứng dụng thành FIPS validated/compliant**. Cần xem đúng quy định, module, phiên bản thư viện, chế độ vận hành và phạm vi chứng nhận trong môi trường triển khai. Trong mọi trường hợp, việc đáp ứng một yêu cầu tuân thủ không thay thế benchmark, phòng brute force, quản lý mật khẩu và xử lý sự cố.

## 13. Triển khai PBKDF2 mà vẫn bảo vệ luồng đăng nhập

Work factor là cơ chế phòng dò đoán **offline** quan trọng, nhưng endpoint đăng nhập vẫn cần bảo vệ **online**. Nếu mọi request thử sai đều chạy hàng trăm nghìn vòng HMAC, kẻ tấn công có thể biến chính CPU của máy chủ thành mục tiêu DoS.

Nên kết hợp:

- **Rate limit nhiều chiều:** theo tài khoản, nguồn, thiết bị và dấu hiệu tự động hóa; tránh khóa tài khoản vĩnh viễn vì một số lần thử sai.
- **Giới hạn input:** chấp nhận passphrase đủ dài nhưng có giới hạn hợp lý theo byte/ký tự, kích thước HTTP body, thời gian parse/chuẩn hóa trước KDF.
- **Concurrency limit:** đặt trần tổng số phép password KDF đang chạy ở đăng nhập, đăng ký, đổi và reset mật khẩu; dùng hàng đợi hữu hạn.
- **Thông báo lỗi chung:** tránh lộ email/tài khoản tồn tại; các giải pháp giảm sai khác thời gian phải xét cùng ngân sách tải và nguy cơ DoS.
- **MFA/passkey:** giảm khả năng chiếm tài khoản khi mật khẩu bị đoán, lộ hoặc tái sử dụng.
- **TLS, session/token security:** bảo vệ dữ liệu truyền, phiên đăng nhập, refresh token và luồng thu hồi sau đổi/reset mật khẩu.
- **Theo dõi vận hành:** p95/p99 verify, CPU, lỗi timeout, queue depth, số lần rate limit, tỷ lệ đăng nhập thất bại và sự kiện bất thường.
- **Không log bí mật:** cấm mật khẩu gốc, pepper, token reset, mật khẩu sau tiền xử lý và output nhạy cảm trong trace/debug log.

Đối với tài khoản không tồn tại, có thể áp dụng chính sách hạn chế enumeration và chênh lệch thời gian, nhưng **không** chạy PBKDF2 nặng cho mọi đầu vào vô hạn chỉ để “đều thời gian”. Cần thiết kế phòng lạm dụng trước và kiểm chứng hiệu năng.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm hoặc sai | Cách khắc phục |
| --- | --- | --- |
| Hash mật khẩu bằng SHA-256 một lần | Thử đoán offline rất nhanh | Dùng password KDF có work factor |
| Dùng cùng một salt cho mọi tài khoản | Làm giảm khả năng chống tính toán trước và lộ mật khẩu trùng | Tạo salt ngẫu nhiên riêng cho mỗi verifier |
| Chỉ lưu derived key, bỏ salt/iterations/PRF | Không thể verify/migrate nhất quán | Lưu metadata đầy đủ có version |
| Dùng PRF mặc định không rõ là SHA-1 hay SHA-256 | Thư viện khác có thể tạo output khác nhau | Chỉ định `PBKDF2-HMAC-SHA256` hoặc scheme cụ thể |
| Cho rằng SHA-1 trong HMAC đồng nghĩa dùng SHA-1 hash trực tiếp | Nhầm vai trò PRF với hàm hash riêng lẻ | Phân biệt HMAC trong PBKDF2, ưu tiên PRF hiện hành và có kế hoạch nâng cấp |
| Chọn iterations thấp để login nhanh | Tăng tốc offline guessing | Benchmark và dùng hướng dẫn work factor phù hợp |
| Chọn iterations cực cao không giới hạn đồng thời | Tăng rủi ro quá tải CPU/DoS | Giới hạn queue, KDF concurrency và request |
| So sánh digest bằng code tự viết hoặc `==` | Tăng rủi ro rò rỉ thời gian nếu so sánh sai | Dùng API verify hoặc `hmac.compare_digest` |
| Tăng iterations trong DB mà không rehash | Password cũ không thể verify | Rehash sau xác minh thành công |
| Tự `trim()` hoặc đổi hoa/thường mật khẩu | Biến đổi bí mật mà người dùng không biết | Giữ nguyên hoặc áp dụng chính sách chuẩn hóa đã version hóa |
| Cho rằng PBKDF2 có memory-hardness như Argon2id | Sai mô hình tài nguyên và chi phí tấn công | Đánh giá thuật toán theo đúng kiến trúc |
| Lưu mật khẩu có thể giải mã vì “cần hỗ trợ reset” | Tạo kho chứa bản rõ tiềm ẩn | Lưu verifier một chiều, reset bằng token an toàn |

## 15. Checklist kiểm thử PBKDF2

| Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- |
| Tạo verifier hai lần cho cùng mật khẩu | Salt khác nhau, output khác nhau, cả hai verify đúng |
| Mật khẩu đúng/sai | Chỉ mật khẩu đúng được xác minh |
| Thay một byte của salt hoặc derived key | Verify sai |
| Đổi `iterations` trong metadata mà không rehash | Verify sai |
| Bản ghi format không hợp lệ | Từ chối an toàn, không cấp phiên |
| Số vòng âm, bằng 0 hoặc quá cao | Không thực thi chi phí vô hạn; xử lý theo chính sách |
| Độ dài derived key bất thường | Từ chối định dạng hoặc xử lý theo scheme có phiên bản |
| Mật khẩu Unicode/chuỗi có dấu cách | Xử lý nhất quán giữa tạo và verify, không tự cắt |
| Mật khẩu vượt giới hạn byte đã công bố | Từ chối rõ ràng trước KDF |
| Nâng `iterations` của hệ thống | Hash cũ vẫn verify theo metadata cũ; rehash sau verify thành công |
| Chuyển PBKDF2 sang Argon2id | Tài khoản cũ không bị khóa; mật khẩu đúng có thể được chuyển đổi an toàn |
| Hai lần đăng nhập/đổi mật khẩu song song | Rehash không ghi đè mật khẩu mới |
| Nhiều request giả cùng lúc | CPU/concurrency, hàng đợi và rate limit trong ngân sách |
| Tài khoản không tồn tại và tồn tại | Phản hồi không dễ tiết lộ enumeration |
| Log và báo cáo lỗi | Không chứa mật khẩu, salt+hash tùy tiện, pepper hoặc token khôi phục |

Các test nên dùng dữ liệu giả. Không dùng mật khẩu thật để đo thời gian hoặc đưa hash sản xuất vào bộ fixture có quyền truy cập rộng.

## 16. Bài tập tình huống

Một ứng dụng hiện lưu các bản ghi:

```text
scheme      = pbkdf2_hmac_sha256
iterations  = 120000       # Cấu hình legacy minh họa
salt        = mỗi tài khoản khác nhau
derived_key = 32 byte
```

Nhóm kỹ thuật muốn tăng work factor, đồng thời cân nhắc chuyển sang Argon2id. Dịch vụ đăng nhập cũng đang gặp đợt thử đoán tự động khiến CPU tăng cao.

**Câu hỏi 1.** Có thể cập nhật toàn bộ `iterations = 600000` trong DB mà không biết mật khẩu gốc không?

**Gợi ý trả lời:** Không. PBKDF2 output cũ được tính với 120.000 vòng; đổi trường số sẽ khiến verify không khớp. Hãy xác minh hash cũ rồi rehash từ mật khẩu đúng hoặc từ mật khẩu mới khi reset hợp lệ.

**Câu hỏi 2.** Vì sao nhóm kỹ thuật nên cân nhắc Argon2id thay cho việc cứ tăng số vòng PBKDF2?

**Gợi ý trả lời:** PBKDF2 chủ yếu tăng chi phí CPU và không memory-hard; Argon2id dùng cả thời gian và bộ nhớ để làm việc chạy nhiều ứng viên song song tốn nguồn lực hơn trong nhiều mô hình. Vẫn phải benchmark và xác minh tương thích.

**Câu hỏi 3.** Người dùng A và B có cùng mật khẩu nhưng salt khác nhau. Hash của hai người có giống nhau không?

**Gợi ý trả lời:** Thông thường không. Salt khác nhau dẫn đến đầu ra PBKDF2 khác nhau, giảm khả năng đối chiếu trực tiếp hoặc tái sử dụng bảng tính trước.

**Câu hỏi 4.** Nếu đối phương đã sao chép DB, tại sao CAPTCHA trên trang login không ngăn họ thử ứng viên?

**Gợi ý trả lời:** Vì họ tính PBKDF2 trên máy riêng và không cần gọi API. CAPTCHA/rate limit chỉ tác động luồng online; password KDF cùng mật khẩu mạnh bảo vệ trường hợp offline.

**Câu hỏi 5.** Vì sao 20 request login/giây không đủ để kết luận server chỉ cần đúng 20 luồng xử lý?

**Gợi ý trả lời:** Số tác vụ đang chạy phụ thuộc thời gian xử lý và độ đỉnh tải. Phải đo latency, concurrency và hiệu năng thực; hàng đợi/concurrency limit bảo vệ khi tốc độ yêu cầu tăng đột biến.

**Câu hỏi 6.** Có nên dùng `PBKDF2-HMAC-SHA256` để lưu token reset 32 byte do CSPRNG tạo ra như một mật khẩu người dùng?

**Gợi ý trả lời:** Không bắt buộc. Token có entropy rất cao có thể lưu bằng digest nhanh thích hợp kèm TTL và cơ chế một lần dùng; mật khẩu con người cần password KDF vì không gian ứng viên dễ đoán hơn. Không áp dụng kết luận này cho OTP ngắn có entropy thấp.

## 17. Câu hỏi tự kiểm tra

**1. PBKDF2 viết tắt của gì?**  
*Password-Based Key Derivation Function 2*, một thuật toán dẫn xuất khóa từ mật khẩu với salt, PRF và số vòng lặp.

**2. PRF thường dùng với PBKDF2 là gì?**  
HMAC, chẳng hạn HMAC-SHA256. Cần lưu hoặc xác định rõ loại PRF trong định dạng bộ xác minh.

**3. Vì sao salt cần riêng cho mỗi mật khẩu?**  
Để tránh hai mật khẩu giống nhau cho bộ xác minh giống nhau và làm giảm lợi thế của tính toán trước trên nhiều tài khoản.

**4. Tăng số vòng PBKDF2 có làm mật khẩu yếu trở thành bí mật ngẫu nhiên mạnh không?**  
Không. Nó chỉ tăng chi phí thử từng ứng viên; chất lượng bí mật do cách tạo mật khẩu quyết định.

**5. PBKDF2 có memory-hard như Argon2id/scrypt không?**  
Không. PBKDF2 chủ yếu tiêu tốn CPU qua các vòng PRF, không có tham số dùng bộ nhớ lớn tương đương.

**6. Khi nào nên rehash PBKDF2 hash cũ?**  
Sau khi mật khẩu được xác minh thành công và chính sách mới yêu cầu work factor/thuật toán khác; hoặc khi người dùng đặt mật khẩu mới qua luồng reset hợp lệ.

**7. Có thể giải mã PBKDF2 hash để lấy lại mật khẩu gốc không?**  
Không. Password verifier là kết quả dẫn xuất một chiều, không phải dữ liệu được mã hóa hai chiều.

**8. Nếu chọn PBKDF2 đúng cách thì có thể bỏ rate limit và MFA không?**  
Không. PBKDF2 bảo vệ chủ yếu chi phí đoán ứng viên, còn luồng online vẫn cần phòng brute force, stuffing và chiếm phiên.

## Ghi nhớ cốt lõi

**PBKDF2 là password-based KDF dùng một PRF như HMAC-SHA256 lặp nhiều vòng với salt riêng để tạo bộ xác minh hoặc dẫn xuất khóa.** Nó tốt hơn nhiều so với một lần hash nhanh để lưu mật khẩu, nhưng không memory-hard như Argon2id/scrypt, và không thể tự thay thế mật khẩu khó đoán, rate limit, MFA hay quản lý phiên. Hãy dùng thư viện chuẩn, lưu đầy đủ scheme/salt/iterations, đo CPU dưới tải, hạn chế KDF đồng thời và nâng cấp hash khi người dùng xác minh thành công. Với hệ thống mới không có ràng buộc đặc biệt, Argon2id thường là lựa chọn ưu tiên cần đánh giá trước.

## Tài liệu tham khảo

- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — định nghĩa chính thức PBKDF2, PRF, salt, iteration count và derived key.
- [NIST SP 800-132 — Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final) — hướng dẫn về dẫn xuất khóa từ mật khẩu và các yêu cầu liên quan.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn và cấu hình password hashing, Argon2id, scrypt, bcrypt, PBKDF2, salt/pepper và nâng cấp.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — phòng đoán mật khẩu online và bảo vệ luồng đăng nhập.
- [Python hashlib — pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac) — API thư viện chuẩn để sử dụng PBKDF2-HMAC.
