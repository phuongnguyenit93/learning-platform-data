# Cost của bcrypt

Khi sử dụng bcrypt để lưu mật khẩu, tăng tham số **cost** từ 11 lên 12 thường làm lượng công việc cốt lõi của một phép hash **gần gấp đôi**. Tăng từ 10 lên 14 thường làm công việc đó tăng khoảng **16 lần**, chứ không phải tăng 40%. Đây là đặc tính nổi bật nhất của bcrypt: **cost là tham số điều chỉnh theo lũy thừa hai**. Chọn cost quá thấp khiến người có bản sao password hash thử được nhiều ứng viên hơn; chọn cost quá cao có thể làm nghẽn CPU của hệ thống đăng nhập.

Bài học **“Cost của bcrypt”** nằm trong chương **bcrypt** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng đến lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể đảo ngược, so sánh Argon2id, bcrypt, scrypt và PBKDF2, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Trong bài này, chúng ta tập trung vào **cơ chế cost của bcrypt, cách đọc nó từ hash đã lưu, phương pháp benchmark và lộ trình tăng cost an toàn**.

## 1. Cost là gì và vì sao bcrypt cần nó?

**bcrypt** là thuật toán chuyên dụng để tạo *password verifier*, dựa trên cơ chế thiết lập khóa tốn công việc của Blowfish (*EksBlowfish*). Không giống các hàm băm mật mã nhanh như SHA-256, bcrypt cố ý khiến mỗi lần tính và kiểm tra một mật khẩu cần thêm tài nguyên.

Tham số **cost**, cũng được một số thư viện gọi là `rounds` hoặc `log_rounds`, quy định mức công việc theo quan hệ gần với:

```text
work_factor(c) ∝ 2^c

c: bcrypt cost, số nguyên nằm trong miền được thư viện hỗ trợ

Từ cost c1 sang c2:
work_factor(c2) / work_factor(c1) ≈ 2^(c2 - c1)
```

Điểm then chốt là **`c` không phải số vòng lặp tuyến tính**. Với bcrypt, `rounds=12` trong một số API thường có nghĩa **cost = 12**, tương ứng với khối lượng công việc cốt lõi tỉ lệ `2^12`, không phải chỉ thực hiện 12 vòng hash.

Những hằng số và thao tác bổ sung của thuật toán, cùng cách hiện thực thư viện, khiến **thời gian đo thực tế không nhất thiết tăng chính xác hai lần** mỗi khi cost tăng một đơn vị. Công thức trên là mô hình để hiểu và so sánh chi phí tương đối, không phải công thức dự đoán mili giây hoặc tốc độ đoán mật khẩu trên mọi thiết bị.

### Hai phía đều trả chi phí

- **Người dùng và ứng dụng hợp lệ:** khi đăng ký, đổi mật khẩu hoặc đăng nhập, máy chủ cần chạy bcrypt để tạo hoặc kiểm tra verifier.
- **Đối tượng tấn công có bản sao verifier:** mỗi ứng viên mật khẩu thử đoán ngoại tuyến cũng phải trả chi phí tương ứng với cost ghi trong bản lưu.

Một cấu hình hợp lý cố gắng nâng chi phí thử đoán hàng loạt mà vẫn giữ được tốc độ và tính sẵn sàng của luồng đăng nhập hợp lệ. Không thể giải quyết bài toán này chỉ bằng cách chọn con số cost lớn nhất mà một máy phát triển chạy được.

## 2. Đọc cost từ chuỗi bcrypt đã lưu

Một password verifier bcrypt thông dụng gồm **60 ký tự ASCII** trong một định dạng thường gọi là *modular crypt*. Ví dụ hình dạng:

```text
$2b$12$<22-ký-tự-salt><31-ký-tự-hash>
 │  │   └────────────────────────────────┘
 │  │        Salt và hash đã được mã hóa theo định dạng bcrypt
 │  └─ cost = 12
 └─ ký hiệu phiên bản/biến thể bcrypt: 2b
```

Đây chỉ là **sơ đồ định dạng**, không phải chuỗi bcrypt hợp lệ; phần giữ chỗ không được đưa vào thư viện để verify. Một chuỗi thực tế chứa salt, hash và cost trong cùng một giá trị. Với ví dụ `$2b$12$...`, tiền tố `2b` là biến thể, còn `12` là cost. Salt thông thường bắt nguồn từ **16 byte ngẫu nhiên** do thư viện sinh.

Các tiền tố lịch sử như `$2a$`, `$2b$`, `$2y$` có thể xuất hiện trong hệ thống cũ. Chúng liên quan đến phiên bản hoặc những khác biệt tương thích và không nên bị đổi bằng cách sửa chuỗi. **Hãy để thư viện được duy trì nhận diện và xác minh định dạng mà nó hỗ trợ**; nếu một hash cũ không tương thích, thiết kế chiến lược chuyển đổi hoặc đặt lại mật khẩu thay vì tự điều chỉnh tiền tố.

| Thành phần verifier | Có bí mật không? | Vai trò |
| --- | --- | --- |
| Phiên bản, ví dụ `2b` | Không | Chỉ rõ biến thể/cách diễn giải verifier |
| Cost, ví dụ `12` | Không | Cho phép verifier được kiểm tra bằng đúng chi phí đã tạo ra nó |
| Salt | Không | Ngăn hash trùng nhau giữa những lần tạo verifier có cùng mật khẩu và hạn chế bảng tính sẵn dùng chung |
| Hash | Không thể coi là mật khẩu gốc, nhưng **cần hạn chế truy cập** | Dữ liệu để kiểm tra mật khẩu; nếu lộ sẽ mở đường dò đoán ngoại tuyến |
| Mật khẩu gốc | **Không được lưu lâu dài** | Chỉ xử lý tạm thời trong lúc xác thực |

**Cost được lưu ngay trong verifier, không phải một biến cấu hình bí mật riêng.** Điều đó cho phép hai tài khoản đồng thời có cost khác nhau: verifier cũ ở cost 11 vẫn được kiểm tra đúng, trong khi verifier mới ở cost 12 hoặc 13.

### Cột cơ sở dữ liệu nên chứa gì?

Ví dụ PostgreSQL:

```sql
CREATE TABLE account_credentials (
    user_id            BIGINT PRIMARY KEY,
    password_verifier  VARCHAR(255) NOT NULL
);
```

Đây là schema minh họa. Một cột 60 ký tự có thể đủ cho định dạng bcrypt hiện hành, nhưng sẽ gây khó khăn khi chuyển sang một thuật toán có verifier dài hơn, chẳng hạn Argon2id. Dùng cột có dung lượng phù hợp cho **nhiều định dạng được hỗ trợ**, lưu chuỗi chính xác, và tránh biến đổi hoa/thường, khoảng trắng hoặc nội dung verifier.

Không phải tạo cột `salt` thứ hai khi thư viện bcrypt đã nhúng salt vào chuỗi. Nếu cần tách các thành phần vì hệ thống tích hợp đặc thù, phải bảo đảm mọi thành phần luôn được đọc và cập nhật nhất quán như một bộ verifier.

## 3. Cost tăng bao nhiêu lần khi thay đổi?

Giả sử dùng cost 12 làm mốc. Bảng dưới mô tả **lượng công việc cốt lõi theo mô hình `2^cost`**, không phải kết quả benchmark:

| Cost bcrypt | Mức tương đối so với cost 12 | Ý nghĩa |
| ---: | ---: | --- |
| 10 | `1/4×` | Khoảng một phần tư mức công việc của cost 12 |
| 11 | `1/2×` | Khoảng một nửa |
| 12 | `1×` | Mốc so sánh |
| 13 | `2×` | Gần gấp đôi |
| 14 | `4×` | Gần gấp bốn |
| 15 | `8×` | Gần gấp tám |
| 16 | `16×` | Gần gấp mười sáu |

Ba cách tính nên nhớ:

```text
cost 11 -> 12: 2^(12-11) = 2 lần
cost 10 -> 14: 2^(14-10) = 16 lần
cost 12 -> 15: 2^(15-12) = 8 lần
```

Nếu tăng cost từng đơn vị, lượng công việc thường tăng rất nhanh. Vì vậy, **đừng tăng nhiều bậc chỉ vì con số đó trông “mạnh hơn”**. Cần benchmark tải thực tế trước khi triển khai.

### Ví dụ thời gian giả định

Một thiết bị giả định chạy cost 12 mất khoảng 100 ms cho một phép verify. Nếu lấy công thức tăng gấp đôi **chỉ để minh họa**, ta có thể dự kiến gần:

| Cost | Thời gian ước lượng theo tỷ lệ giả định |
| ---: | ---: |
| 11 | 50 ms |
| 12 | 100 ms |
| 13 | 200 ms |
| 14 | 400 ms |

**Đây không phải số đo trên phần cứng thực tế hay tốc độ cố định của bcrypt.** Kết quả đo phụ thuộc CPU, thư viện, tải nền, cấu hình máy chủ, cách gọi API và cách triển khai. Không thể lấy 100 ms ở máy chủ rồi khẳng định rằng người tấn công chỉ có thể thử đúng 10 mật khẩu/giây: họ có thể dùng nhiều nhân CPU, nhiều thiết bị hoặc phần cứng khác.

## 4. Cost của bcrypt trong tấn công đoán mật khẩu ngoại tuyến

Giả sử bản sao bảng tài khoản bị lộ, bao gồm `password_verifier`. Kẻ tấn công có thể thử một mật khẩu dự đoán, dùng salt và cost đã lưu để tính bcrypt trên phần cứng riêng rồi kiểm tra kết quả. Đây là **dò đoán ngoại tuyến**, không cần gửi request đến API đăng nhập.

```mermaid
flowchart TD
    A[DB bị lộ: verifier gồm cost, salt, hash] --> B[Chọn ứng viên mật khẩu]
    B --> C[bcrypt với cost và salt của verifier]
    C --> D{Verifier khớp?}
    D -->|Không| B
    D -->|Có| E[Đã đoán đúng mật khẩu]
    F[Cost cao hơn] --> G[Thường tốn nhiều công việc hơn mỗi ứng viên]
    G --> C
```

Trong kịch bản này, việc tăng cost giúp làm phép thử đắt hơn, nhưng **không đảm bảo ngăn được mọi mật khẩu yếu**. Một mật khẩu phổ biến hoặc đã lộ ở dịch vụ khác có thể bị đoán ngay từ đầu; dù mỗi phép thử đắt, số lần thử cần thiết vẫn nhỏ.

Các lớp bảo vệ có tác dụng khác nhau:

| Biện pháp | Giúp gì khi xảy ra dò đoán ngoại tuyến? | Giới hạn |
| --- | --- | --- |
| **Bcrypt cost phù hợp** | Tăng lượng công việc cho mỗi ứng viên | Không bổ sung entropy cho mật khẩu yếu |
| **Salt ngẫu nhiên riêng** | Giảm lợi ích của bảng hash tính sẵn/dùng chung giữa nhiều tài khoản | Salt công khai, không chặn thử từng ứng viên |
| **Pepper** được giữ ở kho bí mật riêng, nếu dùng | Có thể tạo rào cản nếu chỉ DB bị lộ | Yêu cầu quản lý khóa; lộ cùng DB làm mất lợi ích |
| **Mật khẩu dài, độc nhất, khó đoán** | Tăng số ứng viên cần thử trong mô hình thích hợp | Người dùng vẫn có thể chọn mật khẩu theo mẫu dễ đoán |
| **MFA và rate limiting** | Bảo vệ truy cập và thử đăng nhập **online** | Không làm chậm phép bcrypt tính trực tiếp trên máy của người có hash |
| **Phân quyền và kiểm soát backup/log** | Giảm khả năng lấy được verifier hoặc mật khẩu gốc | Không thể thu hồi chắc chắn một bản sao đã bị lấy đi |

Không nhầm **hashing** với **mã hóa hai chiều**. Bcrypt không phải công cụ để giải mã lấy lại mật khẩu, và người vận hành không cần biết mật khẩu cũ để xác minh lần đăng nhập mới.

## 5. Bcrypt khác Argon2id, scrypt và PBKDF2 ở tham số chi phí thế nào?

Tham số của các thuật toán không có cùng đơn vị. So sánh chúng bằng con số `12`, `3` hay `600000` là sai.

| Thuật toán | Tham số chính | Bản chất chi phí | Cần chú ý |
| --- | --- | --- | --- |
| **bcrypt** | `cost`, thường là số nguyên | Lượng công việc tăng xấp xỉ `2^cost`; không có tham số RAM lớn linh hoạt | Giới hạn đầu vào thường **72 byte**, cấu trúc verifier riêng |
| **Argon2id** | `m` (bộ nhớ), `t` (lượt xử lý), `p` (song song) | Dùng bộ nhớ và thời gian có điều chỉnh | Thường được ưu tiên cho hệ thống mới nếu có thư viện/hạ tầng phù hợp |
| **scrypt** | `N`, `r`, `p` | Chi phí tính toán và bộ nhớ | Phải tính nhu cầu bộ nhớ và giới hạn đồng thời |
| **PBKDF2** | `iterations` và PRF | Nhiều vòng tính toán, thường với HMAC | Có thể phù hợp các môi trường yêu cầu tương thích/tuân thủ |

Trong kịch bản tấn công bằng GPU hoặc phần cứng song song, bcrypt vẫn có thể được triển khai để thử nhiều mật khẩu. Tuy nhiên, bcrypt **không cung cấp chi phí bộ nhớ lớn điều chỉnh được** như Argon2id và scrypt, nên việc tăng cost của bcrypt không tương đương với tăng memory cost của một thuật toán memory-hard.

Bcrypt vẫn có thể là phương án thực tế khi đang bảo trì hệ thống hiện hữu và đã cấu hình đúng. Với **thiết kế mới**, nên đánh giá Argon2id trước theo khuyến nghị hiện hành, rồi cân nhắc scrypt, bcrypt hoặc PBKDF2 khi điều kiện triển khai, tương thích hoặc tuân thủ yêu cầu.

## 6. Chọn cost bcrypt dựa trên phép đo thay vì phỏng đoán

Không có một giá trị cost tốt nhất cho **mọi** ứng dụng và mọi thời điểm. Khuyến nghị bảo mật có thể thay đổi khi phần cứng phát triển. Cách chọn cost nên dựa trên hai nhóm bằng chứng: **khuyến nghị an ninh hiện hành** và **hiệu năng đo trên môi trường gần production**.

### Bước 1 — Ghi rõ môi trường chạy

Xác định phiên bản thư viện bcrypt, loại CPU, số nhân CPU được cấp, giới hạn container, độ trễ đăng nhập mục tiêu, lưu lượng đỉnh, số instance và số lượt hash/verify có thể chạy đồng thời. Cần tính cả endpoint đăng ký, đổi/đặt lại mật khẩu, không chỉ API login.

### Bước 2 — Chọn vài giá trị ứng viên phù hợp

Tham khảo tài liệu chuyên môn được cập nhật để biết mức tối thiểu và lộ trình nâng cấp. Ví dụ, khi hệ thống đang dùng cost 11, nhóm có thể thử cost 11, 12 và 13 trong môi trường kiểm thử, nhưng **đó là tập giá trị để đo, không phải khuyến nghị production mặc định của bài này**.

### Bước 3 — Benchmark cả tạo hash và verify

Đo nhiều lần cho từng cost, dùng mật khẩu thử nghiệm không nhạy cảm, ghi thời gian bằng đồng hồ monotonic như `time.perf_counter()`. Thống kê độ trễ trung vị và các phân vị đủ mẫu. Thử tình huống mật khẩu đúng và mật khẩu sai, quan sát CPU và biến động do tải nền.

### Bước 4 — Đo tải đồng thời và độ trễ tổng thể

Một lần verify trên máy trống không thể đại diện cho hàng trăm request cùng lúc. Bcrypt chủ yếu tiêu tốn CPU; nếu quá nhiều phép verify đồng thời, hàng đợi dài sẽ làm p95/p99 của API login tăng và có thể gây timeout. Dùng giới hạn concurrency, rate limiting, backpressure và theo dõi tài nguyên.

### Bước 5 — Triển khai cùng giám sát và kế hoạch nâng cấp

Theo dõi độ trễ bcrypt, thông lượng, tỷ lệ lỗi login, CPU throttling, timeout và số verifier cần rehash. Khi đổi cost, các verifier cũ vẫn được xác minh theo **cost lưu trong chúng**. Thông số mới chỉ áp dụng khi tạo hash mới hoặc rehash sau khi xác minh thành công.

```mermaid
flowchart TD
    A[Khuyến nghị hiện hành + mô hình đe dọa] --> B[Chọn cost ứng viên]
    B --> C[Benchmark hash và verify một request]
    C --> D[Kiểm thử tải đăng nhập đồng thời]
    D --> E{Đủ bảo mật và đáp ứng tài nguyên, độ trễ?}
    E -->|Không| F[Điều chỉnh cost hoặc hạ tầng]
    F --> B
    E -->|Có| G[Triển khai, quan sát, nâng cấp verifier dần]
```

## 7. Thực hành Python: đo tác động khi tăng cost

Đoạn mã sử dụng thư viện `bcrypt` của Python (package `bcrypt`, thuộc hệ sinh thái pyca) và không cần biết trước thời gian hash. Nó tạo salt mới cho mỗi phép đo, tạo verifier bằng `hashpw`, rồi xác minh bằng `checkpw`. Mã **chỉ đo hiệu năng một luồng**, không đo khả năng dò đoán trên GPU.

```python
from statistics import median
from time import perf_counter
import bcrypt

PASSWORD = b"example-password-for-a-local-benchmark"
TEST_COSTS = [10, 11, 12]  # Chỉ để học/benchmark; không phải policy production.
SAMPLES_PER_COST = 5


def measure_ms(action):
    start = perf_counter()
    result = action()
    return (perf_counter() - start) * 1000, result


for cost in TEST_COSTS:
    hash_ms = []
    verify_ms = []

    for _ in range(SAMPLES_PER_COST):
        salt = bcrypt.gensalt(rounds=cost, prefix=b"2b")
        duration_ms, verifier = measure_ms(
            lambda: bcrypt.hashpw(PASSWORD, salt)
        )
        hash_ms.append(duration_ms)

        duration_ms, valid = measure_ms(
            lambda: bcrypt.checkpw(PASSWORD, verifier)
        )
        verify_ms.append(duration_ms)
        assert valid is True

    print(
        "cost=", cost,
        "median_hash_ms=", round(median(hash_ms), 1),
        "median_verify_ms=", round(median(verify_ms), 1),
    )

# Không in hoặc lưu mật khẩu thực, salt hay nguyên verifier vào telemetry.
```

Trong quá trình chạy:

- `gensalt(rounds=cost)` tạo salt ngẫu nhiên và nhúng cost dự kiến vào định dạng bcrypt; thư viện xử lý phần còn lại.
- `hashpw(password, salt)` tạo verifier mới; trong thực tế chỉ lưu kết quả verifier, không lưu password.
- `checkpw(password, verifier)` đọc đúng salt và cost từ verifier để kiểm tra; không cần một giá trị cost riêng trong mã đăng nhập.
- Dữ liệu in ra chỉ là **thời gian đo trên máy đang chạy**. Kết quả không chứng minh một cấu hình an toàn trước GPU/ASIC cụ thể.

Để đánh giá production, cần nhiều mẫu hơn, chạy trên máy chủ và giới hạn CPU giống thực tế, đo thêm tải đồng thời và độ trễ đầu-cuối. Không benchmark bằng mật khẩu hay tài khoản thật, không đưa dữ liệu nhạy cảm vào log.

## 8. Giới hạn 72 byte: điều bắt buộc hiểu trước khi tăng cost

Một chi tiết có ảnh hưởng lớn đến bcrypt là **giới hạn đầu vào thường là 72 byte**, không phải 72 ký tự Unicode. Cách thư viện xử lý chuỗi dài quá giới hạn thay đổi giữa phiên bản: có thư viện/phiên bản âm thầm bỏ qua các byte ở cuối, có thư viện/phiên bản trả lỗi. **Tăng cost không giải quyết được vấn đề này.**

Ví dụ:

- Chuỗi 70 ký tự ASCII cơ bản thường dài 70 byte UTF-8.
- Chuỗi 40 ký tự có dấu hoặc ký tự đa byte có thể vượt 72 byte, tùy ký tự.
- Nếu một triển khai **cắt đầu vào im lặng**, hai mật khẩu có cùng 72 byte đầu nhưng khác phần sau có nguy cơ được coi là tương đương.

```python
def password_to_bcrypt_bytes(password: str) -> bytes:
    data = password.encode("utf-8")
    if len(data) > 72:
        raise ValueError(
            "Mật khẩu vượt giới hạn byte của luồng bcrypt này; "
            "cần dùng cơ chế hỗ trợ mật khẩu dài phù hợp."
        )
    return data
```

Đây là ví dụ **phát hiện giới hạn** để tránh cắt âm thầm khi đang làm việc với một giao diện bcrypt kiểu truyền thống. Nó **không phải gợi ý đặt giới hạn mật khẩu 72 byte cho mọi sản phẩm mới**. Chính sách mật khẩu hiện đại nên cho phép mật khẩu dài; nếu cần hỗ trợ dài hơn, lựa chọn thường hợp lý là chuyển sang password hasher như Argon2id, thay vì buộc người dùng rút ngắn mật khẩu.

Có một số kỹ thuật *pre-hashing* trước bcrypt để xử lý đầu vào dài, nhưng không được tự viết `bcrypt(SHA-256(password))` bằng cách chuyển các byte thô hoặc ghép chuỗi tùy tiện. Những cách tự chế có thể tạo lỗi tương thích, mã hóa byte, ký tự NUL, cách xác minh và cách chuyển đổi. Nếu một hệ thống hiện hữu bắt buộc áp dụng phương pháp đó, cần dùng thiết kế được đánh giá, domain separation/định dạng rõ ràng khi thích hợp và chính sách migration kiểm thử kỹ; ưu tiên API thư viện phù hợp.

Đồng thời, ứng dụng phải nhất quán cách chuyển mật khẩu sang byte, xử lý Unicode và chính sách chuẩn hóa (nếu có). Thay đổi quy tắc chuyển byte sau khi đã lưu hash có thể khiến mật khẩu đúng không còn xác minh được.

## 9. Nâng cost cho các tài khoản đang có: verify trước, rehash sau

Khi hệ thống chuyển từ cost 11 sang cost 12, **không được sửa tiền tố `$2b$11$` thành `$2b$12$` trong chuỗi đã lưu**. Giá trị hash cũ được tính với cost 11; sửa mỗi metadata làm verifier không hợp lệ cho mật khẩu gốc.

Phương án thông dụng là **lazy rehash** sau khi người dùng đăng nhập thành công:

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu] --> B[Đọc verifier bcrypt đã lưu]
    B --> C[bcrypt.checkpw dùng cost và salt cũ]
    C --> D{Mật khẩu đúng?}
    D -->|Không| E[Thông báo lỗi chung + kiểm soát online]
    D -->|Có| F{Verifier có cần nâng cost?}
    F -->|Không| H[Tiếp tục MFA và thiết lập phiên]
    F -->|Có| G[Hash mới với salt mới và cost hiện tại]
    G --> I[Cập nhật có điều kiện, tránh ghi đè mật khẩu vừa đổi]
    I --> H
```

Mã giả, độc lập với API cụ thể:

```text
saved = database.get_password_verifier(user_id)
if not bcrypt_verify(password_input, saved):
    return generic_login_failure()

if verifier_cost(saved) < TARGET_BCRYPT_COST:
    replacement = bcrypt_hash(password_input, cost=TARGET_BCRYPT_COST)
    database.compare_and_swap(user_id, old=saved, new=replacement)

continue_mfa_and_create_session()
```

Những điểm quan trọng:

1. **Verifier cũ ghi cost bao nhiêu thì phải verify bằng cost đó.** Thư viện đọc dữ liệu ngay từ verifier; không lấy cấu hình cost mới ghi đè vào phép kiểm tra.
2. **Chỉ rehash sau khi mật khẩu đã xác minh đúng.** Không thể tạo một bcrypt hash mạnh hơn từ mỗi hash cũ mà không có mật khẩu gốc trong một quy trình tiêu chuẩn.
3. **Sinh salt ngẫu nhiên mới** khi tạo verifier thay thế; không cần tự lưu salt bên ngoài nếu API đã nhúng vào chuỗi.
4. **Cập nhật có điều kiện hoặc trong giao dịch** để tránh một lần rehash ghi đè mật khẩu mới vừa được đổi ở request song song.
5. **Không buộc mọi tài khoản đăng nhập cùng lúc**. Những tài khoản lâu không đăng nhập có thể cần chính sách đặt lại mật khẩu và loại bỏ verifier cũ theo kế hoạch.

### Nếu muốn chuyển hẳn từ bcrypt sang Argon2id

Thay vì chỉ tăng cost, tổ chức có thể chọn Argon2id cho verifier mới. Trong giai đoạn migration, cần hỗ trợ **định dạng hash cũ và mới** theo chính sách rõ ràng:

- Nhận diện verifier bằng định dạng được cho phép; không để client tự chỉ định thuật toán tùy ý.
- Verify bcrypt cũ bằng thư viện hỗ trợ bcrypt, rồi **nếu đúng** mới tạo verifier Argon2id với salt và tham số hiện hành.
- Lưu nguyên verifier mới và cập nhật an toàn. Triển khai khả năng verify cả hai loại trên mọi node **trước khi** tạo hash theo loại mới.
- Theo dõi tài khoản chưa chuyển và kế hoạch hỗ trợ đặt lại mật khẩu nếu muốn loại bỏ bcrypt về sau.

Việc đổi thuật toán **không phải chuyển đổi salt hoặc sửa chuỗi hash**. Đây là phép tính lại verifier từ một mật khẩu thực đã được xác nhận.

## 10. Cost cao và nguy cơ quá tải đăng nhập

Bcrypt cố tình tiêu tốn CPU, nên kẻ tấn công online cũng có thể lợi dụng chi phí này để tạo quá nhiều yêu cầu xác minh. Độ an toàn offline và tính sẵn sàng của hệ thống là hai phần phải cân bằng đồng thời.

Giả sử một lần verify cần **150 ms CPU** trên một môi trường giả định. Nếu có 100 yêu cầu phải xác minh trong một khoảng ngắn, tổng lượng công việc lý tưởng tương đương khoảng **15 giây-CPU**. Phép cộng này **không cho biết độ trễ người dùng sẽ là 15 giây**, vì máy chủ có thể có nhiều nhân CPU, hàng đợi, context switching và các công việc khác; đây chỉ là cách ước lượng nhu cầu CPU tổng thể khi tăng tải.

| Câu hỏi vận hành | Vì sao cần kiểm tra |
| --- | --- |
| Có bao nhiêu verify đồng thời? | Tránh tạo hàng đợi quá dài và vượt ngân sách CPU |
| Độ trễ p50, p95, p99 có đạt SLO? | Không chỉ tối ưu một lần hash trên máy trống |
| Có giới hạn tốc độ trên login, signup, reset? | Mọi endpoint gọi bcrypt đều có thể tiêu thụ tài nguyên |
| Có MFA và theo dõi đăng nhập bất thường? | Giảm khả năng dùng được mật khẩu bị đoán và phát hiện lạm dụng |
| Có xử lý tài khoản không tồn tại an toàn? | Hạn chế rò rỉ thông tin về tài khoản và khác biệt thời gian dễ quan sát |
| Có policy nâng cost và rollback có kiểm soát? | Tránh tạo verifier mới với cost giảm đột ngột do lỗi vận hành |

Hạ cost tùy tiện khi giờ cao điểm không phải là giải pháp tốt: điều đó làm các verifier mới chịu chi phí dò đoán thấp hơn. Thay vào đó, đo và quản trị worker, queue, rate limiting, quy mô CPU và triển khai chính sách cost được đánh giá rõ ràng.

## 11. Tình huống kiểm tra kiến thức

**Tình huống A — So sánh cost 12 và 14.** Đội phát triển cho rằng 14 chỉ chậm hơn 12 khoảng 17%. **Đáp án:** không đúng. Theo mô hình `2^cost`, lượng công việc cốt lõi tăng `2^(14-12)=4` lần; độ trễ đo thực tế cần benchmark.

**Tình huống B — Cost mới được lưu trong cấu hình toàn cục.** Tất cả hash cũ ở cost 10, hệ thống nâng policy lên 12 và cố verify bằng cost 12. **Đáp án:** dùng cost ghi trong chính verifier cho bước verify. Chỉ tạo hash mới theo policy 12 sau khi mật khẩu đã được kiểm tra đúng.

**Tình huống C — Một người dùng nhập chuỗi 80 ký tự Unicode.** Nhóm cho rằng bcrypt luôn kiểm tra đủ cả 80 ký tự. **Đáp án:** chưa chắc. Phải xét số **byte UTF-8**, giới hạn thư viện và cách xử lý đầu vào. Không được âm thầm cắt và nên dùng password hasher hỗ trợ mật khẩu dài phù hợp.

**Tình huống D — Máy phát triển hash cost 14 mất 250 ms.** Đội an ninh suy ra kẻ tấn công GPU chỉ đoán được bốn mật khẩu mỗi giây. **Đáp án:** sai vì hiệu năng trên một CPU không dự đoán trực tiếp thông lượng của nhiều GPU/CPU, cách xử lý song song và phần mềm khác.

**Tình huống E — Ứng dụng dùng MFA nên muốn chuyển xuống SHA-256 một vòng.** **Đáp án:** không phù hợp. MFA bảo vệ luồng xác thực online, nhưng không làm chậm việc đoán mật khẩu từ verifier bị đánh cắp. Cần giữ password hasher chuyên dụng và các lớp bảo vệ riêng.

**Tình huống F — Chuyển dần từ bcrypt sang Argon2id.** Hai loại verifier cùng tồn tại trong DB. **Đáp án:** có thể chấp nhận nếu dispatch thuật toán theo định dạng được hỗ trợ một cách an toàn, đọc được trên mọi node, verify loại cũ rồi rehash loại mới khi người dùng đăng nhập đúng.

## 12. Lỗi phổ biến và cách phòng tránh

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Hiểu `rounds=12` là đúng 12 vòng | Đánh giá sai chi phí và mức tăng cost | Hiểu cost logarit; công việc cốt lõi gần `2^cost` |
| Tăng cost nhiều bậc mà không đo | Login chậm, CPU quá tải, tăng timeout | Benchmark cả hash/verify, kiểm thử đồng thời |
| Tăng cost bằng cách sửa chuỗi hash | Verifier không xác minh đúng | Rehash từ mật khẩu đã được kiểm tra hợp lệ |
| Chỉ lưu digest, bỏ salt và cost | Không còn đủ metadata để verify | Lưu nguyên verifier do thư viện tạo |
| So sánh hai hash bcrypt mới tạo để xác minh | Salt ngẫu nhiên làm chuỗi khác nhau | Dùng API `checkpw` / `verify` |
| Tự cắt mật khẩu ở 72 byte mà không báo | Hai mật khẩu khác nhau có thể bị xem là giống nhau | Xử lý rõ giới hạn, ưu tiên thuật toán hỗ trợ dài |
| Dùng một vòng SHA-256 thay bcrypt để giảm CPU | Tạo hash dễ bị thử ngoại tuyến | Giữ password hashing phù hợp, tối ưu tải đúng cách |
| Coi cost bcrypt tương đương memory cost Argon2id | So sánh sai các cơ chế bảo vệ | Đánh giá chi phí thời gian và bộ nhớ theo từng thuật toán |
| Cho phép đọc hash rộng rãi vì salt công khai | Tăng khả năng bị lấy verifier để đoán offline | Phân quyền DB, backup, log và bản xuất |
| Không chuẩn bị cho hash cũ/đa node | Đăng nhập lỗi khi rollout hoặc nâng cấp | Verify mọi định dạng hỗ trợ trước khi bật cấu hình ghi mới |

## 13. Bảng kiểm trước khi chốt bcrypt cost

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Cost có được chọn theo hướng dẫn an ninh hiện hành? | Có căn cứ và thời điểm đánh giá rõ ràng |
| Thư viện bcrypt có được bảo trì và hỗ trợ phiên bản verifier không? | Đã xác minh tương thích với dữ liệu cũ |
| Đã đo thời gian hash và verify trên hạ tầng gần production? | Có kết quả theo cost, nhiều mẫu và phiên bản môi trường |
| Đã kiểm tra p95/p99 và tải đồng thời? | Không vượt ngân sách CPU và SLO đăng nhập |
| Có kiểm soát abuse với login, signup, reset? | Rate limiting, hàng đợi/worker limit, giám sát bất thường |
| Cost, salt và phiên bản có được lưu cùng verifier? | Có; verifier đủ dữ liệu để xác minh chính xác |
| Có xử lý đầu vào UTF-8 và giới hạn 72 byte rõ ràng? | Không cắt im lặng, có chiến lược hỗ trợ mật khẩu dài |
| Có quy trình nâng cost / đổi thuật toán an toàn? | Verify bằng cấu hình cũ rồi rehash sau khi đúng |
| Có tránh ghi mật khẩu rõ hoặc verifier vào log không? | Có kiểm soát dữ liệu nhạy cảm và quyền đọc backup |
| Có bổ sung MFA và phát hiện đăng nhập bất thường? | Có lớp bảo vệ riêng cho tấn công online và chiếm tài khoản |

## 14. Ghi nhớ

- **Cost của bcrypt tăng theo cấp số nhân:** tăng một bậc thường làm lượng công việc cốt lõi gần gấp đôi; tăng từ 10 lên 14 là khoảng 16 lần.
- **Đọc cost từ verifier đã lưu:** dạng `$2b$12$...` mang phiên bản, cost, salt và hash; không được thay mỗi metadata để “nâng cấp” hash cũ.
- **Benchmark trước khi chọn:** thời gian hash trên một máy chỉ là một phần; cần xét CPU, concurrency, p95/p99 và lượng đăng nhập hợp lệ.
- **Cost không tăng entropy của mật khẩu:** cần salt riêng, mật khẩu khó đoán và các lớp bảo vệ dữ liệu/xác thực.
- **Giới hạn 72 byte là đặc tính phải xử lý rõ ràng:** không âm thầm cắt chuỗi; cân nhắc Argon2id khi xây dựng hệ thống mới hoặc cần hỗ trợ mật khẩu dài.
- **Rehash sau verify thành công:** thay verifier cũ bằng verifier mới có salt và cost hiện hành bằng cập nhật an toàn; giữ khả năng xác minh hash cũ trong thời kỳ chuyển đổi.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): bcrypt, work factor, giới hạn đầu vào, salt và nâng cấp password hash.
- [A Future-Adaptable Password Scheme — Niels Provos và David Mazières](https://www.usenix.org/legacy/event/usenix99/provos/provos.pdf): nghiên cứu gốc về cơ chế bcrypt và điều chỉnh chi phí theo thời gian.
- [pyca/bcrypt — Python bcrypt library](https://github.com/pyca/bcrypt): API `gensalt`, `hashpw`, `checkpw` và lưu ý phiên bản/giới hạn đầu vào.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): yêu cầu liên quan đến password verifier, chống dò đoán ngoại tuyến và bảo vệ đăng nhập.
