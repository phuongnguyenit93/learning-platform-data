# Benchmark PBKDF2

Khi một ứng dụng lưu mật khẩu bằng **PBKDF2-HMAC-SHA-256**, câu hỏi “nên dùng bao nhiêu vòng lặp?” không thể trả lời chính xác chỉ từ một con số được sao chép trong ví dụ trên mạng. Vòng lặp quá ít làm người có bản sao password verifier có thể thử nhiều ứng viên mật khẩu hơn; quá nhiều vòng lặp làm đăng nhập chậm và tiêu thụ CPU, có thể bị lợi dụng để gây quá tải. **Benchmark PBKDF2** là quá trình đo có kiểm soát nhằm hiểu chi phí thực tế của các cấu hình, rồi lựa chọn chúng cùng với khuyến nghị an ninh và ràng buộc vận hành.

Bài học thuộc chương **PBKDF2**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa hai chiều, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đường đăng nhập. Trọng tâm ở đây là **cách thiết kế benchmark PBKDF2 đáng tin cậy, đọc số liệu, đánh giá tải đồng thời và chuyển cấu hình mà không làm hỏng hash cũ**.

## 1. PBKDF2 làm gì và phép benchmark đo cái gì?

**PBKDF2** (*Password-Based Key Derivation Function 2*) nhận mật khẩu, salt, số vòng lặp, hàm giả ngẫu nhiên (*PRF*) và độ dài đầu ra để tạo ra một chuỗi byte có tính xác định. Một cấu hình phổ biến sử dụng **HMAC-SHA-256** làm PRF.

```text
DK = PBKDF2(
    PRF = HMAC-SHA-256,
    password_bytes,
    salt_bytes,
    iterations,
    dk_len
)
```

Nếu mọi đầu vào và tham số giống nhau, đầu ra giống nhau. Điều này cho phép máy chủ xác minh mật khẩu nhập vào bằng cách dẫn xuất lại kết quả và so sánh với giá trị đã lưu, thay vì lưu mật khẩu dạng rõ.

Một benchmark hợp lệ cần nói rõ **đang đo bước nào**:

| Phép đo | Đang đo gì? | Câu hỏi sử dụng kết quả |
| --- | --- | --- |
| **Đơn lẻ — derive** | Thời gian một lần tính PBKDF2 với cấu hình cố định | Thời gian xử lý trên máy/thư viện đang kiểm thử |
| **Đơn lẻ — verify** | Thời gian dẫn xuất lại và so sánh kết quả | Chi phí gần với đường đăng nhập thực tế |
| **Tải đồng thời** | Độ trễ và số request xử lý được khi nhiều lượt verify diễn ra | Máy chủ có đủ CPU, worker và thời gian đáp ứng không? |
| **End-to-end login** | Tổng thời gian API, gồm DB, xử lý ứng dụng, KDF và các bước khác | Người dùng thật có gặp độ trễ vượt SLO không? |
| **Đánh giá nguy cơ offline** | Chi phí thử đoán trên phần cứng đối tượng tấn công có thể dùng | Tham số giúp giảm tốc độ dò đoán đến mức nào trong threat model? |

**Benchmark trên CPU máy chủ không tự động đo được tốc độ crack trên GPU/ASIC của kẻ tấn công.** Kết quả latency máy chủ chủ yếu mô tả khả năng chịu tải của chính hệ thống. Muốn đánh giá rủi ro dò đoán ngoại tuyến, phải kết hợp hiểu biết về thuật toán, phần cứng chuyên dụng, phân phối mật khẩu và khuyến nghị được cập nhật.

## 2. Các tham số phải ghi lại khi benchmark

PBKDF2 không chỉ có mỗi số vòng lặp:

| Tham số | Ví dụ minh họa | Ảnh hưởng |
| --- | --- | --- |
| **PRF** | HMAC-SHA-256 | Xác định cách tính mỗi vòng và độ dài đầu ra một khối |
| **iterations** | 100.000, 200.000, 400.000 | Tăng lượng công việc PRF; thường gần tuyến tính khi các điều kiện khác giữ nguyên |
| **salt** | 16 byte ngẫu nhiên | Làm các bản ghi khác nhau có kết quả riêng; cần giữ ổn định **trong một phép so sánh benchmark** |
| **password bytes** | Một chuỗi UTF-8 mẫu đã định trước | Đầu vào của phép dẫn xuất; phải ghi rõ cách mã hóa |
| **dkLen** | 32 byte | Số byte khóa dẫn xuất; có thể ảnh hưởng số khối cần tính |
| **thư viện/phiên bản** | Python và OpenSSL của môi trường chạy | Quyết định đường thực thi và hiệu năng |
| **phần cứng/tài nguyên** | Loại CPU, số vCPU, giới hạn container, tải nền | Quyết định độ trễ và thông lượng |

### Số vòng lặp tăng thì thời gian thay đổi thế nào?

Với cùng PRF, độ dài đầu ra nằm trong cùng số khối, mật khẩu/salt và phần cứng tương tự, chi phí tính toán cốt lõi thường **xấp xỉ tỷ lệ thuận với `iterations`**:

```text
work(C) ≈ C × work_một_lượt_PRF

work(C2) / work(C1) ≈ C2 / C1
```

| Cấu hình LAB (không phải khuyến nghị production) | Công việc tương đối so với 100.000 vòng |
| ---: | ---: |
| 100.000 iterations | khoảng `1×` |
| 200.000 iterations | khoảng `2×` |
| 400.000 iterations | khoảng `4×` |
| 800.000 iterations | khoảng `8×` |

Đó là **mô hình công việc**, không phải thời gian chắc chắn tính bằng mili giây. Thư viện, phần cứng, tranh chấp CPU và chi phí bổ sung có thể khiến tỷ lệ đo được khác đôi chút. Những con số vòng lặp trong bảng chỉ để so sánh; khi chọn production phải kiểm tra hướng dẫn hiện hành và các yêu cầu tuân thủ áp dụng.

### `dkLen` cũng có thể làm thay đổi chi phí

PBKDF2 dẫn xuất đầu ra theo từng khối. Nếu dùng HMAC-SHA-256, một khối đầu ra dài **32 byte**. Với `dkLen=32` chỉ cần một khối; `dkLen=64` cần hai khối và khoảng gấp đôi công việc cốt lõi cho cùng số vòng lặp.

```text
hLen = 32 byte khi PRF là HMAC-SHA-256
số khối đầu ra = ceil(dkLen / hLen)

dkLen = 16 hoặc 32 byte  ->  1 khối
dkLen = 33 hoặc 64 byte  ->  2 khối
```

Do đó, **không so sánh “100.000 vòng, 64 byte” với “200.000 vòng, 32 byte” rồi quy toàn bộ chênh lệch cho iterations**. Để khảo sát tác động của iterations, giữ nguyên `dkLen` và PRF. Lựa chọn độ dài đầu ra phải theo nhu cầu của cơ chế xác minh hoặc thuật toán nhận khóa, không chỉ vì số byte trông “mạnh hơn”.

## 3. Chuẩn bị một phép benchmark công bằng

Trước khi chạy, hãy cố định phạm vi đo và ghi lại môi trường:

1. **Chọn PRF và đường thực thi:** chẳng hạn `hashlib.pbkdf2_hmac("sha256", ...)` trong Python có hỗ trợ OpenSSL. Không trộn thư viện/PRF trong cùng một biểu đồ so iterations.
2. **Dùng mật khẩu thử nghiệm và một salt đã tạo cho bài đo:** không dùng mật khẩu người dùng thật. Salt được cố định *chỉ để so sánh công bằng* các iterations trong một lần benchmark; ứng dụng production vẫn phải sinh salt ngẫu nhiên riêng cho mỗi verifier mới.
3. **Giữ nguyên `dkLen`:** ví dụ 32 byte cho cả ba cấu hình.
4. **Làm nóng quá trình:** chạy một ít phép tính trước khi bấm giờ để giảm ảnh hưởng của khởi tạo thư viện và hệ thống.
5. **Lặp phép đo:** đo nhiều lần bằng đồng hồ đơn điệu độ phân giải cao như `time.perf_counter_ns()`, báo cáo trung vị và phân bố độ trễ. Không dựa trên một số đo đơn lẻ.
6. **Ghi điều kiện máy:** loại CPU, vCPU thực cấp, RAM, hệ điều hành, phiên bản Python/OpenSSL, giới hạn container, tải nền và số tiến trình đang chạy.
7. **Tách test đơn lẻ và test đồng thời:** latency một request chưa cho biết thông lượng khi nhiều người đăng nhập.

**Không benchmark bằng cách gửi hàng nghìn lần đăng nhập vào production hoặc tài khoản thật.** Môi trường kiểm thử phải được phép sử dụng, có giới hạn tài nguyên và không đưa bí mật của người dùng vào dữ liệu đo.

## 4. Thực hành Python: benchmark số vòng lặp PBKDF2-HMAC-SHA-256

Đoạn mã sau chạy bằng thư viện chuẩn Python, minh họa cách giữ nguyên các tham số ngoài `iterations`. Các giá trị trong `TEST_ITERATIONS` là **cấu hình phòng thí nghiệm**, không phải lời khuyên dùng trực tiếp trong hệ thống thật.

```python
import hashlib
import math
import secrets
from statistics import median
from time import perf_counter_ns

# Dữ liệu thử nghiệm; tuyệt đối không lấy mật khẩu người dùng từ DB/log.
PASSWORD_BYTES = b"lab-only-sample-password"
SALT = secrets.token_bytes(16)
PRF = "sha256"
DK_LEN = 32
TEST_ITERATIONS = (100_000, 200_000, 400_000)
SAMPLES = 11


def derive(iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        PRF,
        PASSWORD_BYTES,
        SALT,
        iterations,
        dklen=DK_LEN,
    )


def nearest_rank_p95(values_ms: list[float]) -> float:
    ordered = sorted(values_ms)
    rank = math.ceil(0.95 * len(ordered))
    return ordered[rank - 1]


for iterations in TEST_ITERATIONS:
    # Warm-up nằm ngoài phần đo.
    for _ in range(2):
        derive(iterations)

    samples_ms = []
    for _ in range(SAMPLES):
        start = perf_counter_ns()
        dk = derive(iterations)
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        assert len(dk) == DK_LEN
        samples_ms.append(elapsed_ms)

    middle = median(samples_ms)
    print(
        "iterations=", iterations,
        "median_ms=", round(middle, 2),
        "p95_demo_ms=", round(nearest_rank_p95(samples_ms), 2),
        "max_ms=", round(max(samples_ms), 2),
    )

# Không in PASSWORD_BYTES, SALT hay các byte khóa dẫn xuất.
```

Trong mỗi lần chạy, chương trình:

- Sinh một salt 16 byte bằng `secrets.token_bytes` rồi giữ nguyên salt đó **chỉ trong phép benchmark**.
- Cố định `PASSWORD_BYTES`, HMAC-SHA-256 và `DK_LEN=32`.
- Thực hiện hai lượt warm-up, sau đó đo 11 lượt riêng cho từng cấu hình.
- In trung vị, p95 minh họa và thời gian lớn nhất; không in mật khẩu hay byte khóa dẫn xuất.

**11 mẫu quá ít để công bố p95 chính thức của dịch vụ.** Với phép nearest-rank, p95 của 11 mẫu là giá trị lớn nhất. Muốn đánh giá SLO p95/p99 đáng tin cậy, cần số lượng mẫu đủ lớn, đa dạng điều kiện tải, và quan sát end-to-end. Mã ví dụ chỉ cho thấy cách tổ chức thí nghiệm có thể lặp lại, không phải một bộ kiểm thử hiệu năng hoàn chỉnh.

### Diễn giải kết quả

Giả sử **chỉ để minh họa** rằng một lần derive 100.000 vòng mất 40 ms trên máy A, cùng môi trường và `dkLen`, dự đoán sơ bộ có thể là khoảng 80 ms cho 200.000 vòng và 160 ms cho 400.000 vòng. Đây là **ví dụ số học**, không phải số đo có sẵn của Python/PBKDF2 và không nên dùng làm benchmark cho production.

Nếu số đo không tăng gần tuyến tính, cần kiểm tra nhiễu do tải nền, CPU throttling, thư viện khác nhau, thao tác khởi tạo được tính vào khoảng đo, hoặc sự thay đổi `dkLen`/PRF. Một chênh lệch quá nhỏ trên các lần đo ngắn cũng có thể chỉ là nhiễu.

## 5. Benchmark verify đúng và sai mật khẩu

Trong ứng dụng xác thực, thao tác có ý nghĩa không chỉ là tạo khóa mà còn là **đọc verifier đã lưu, tính PBKDF2 với các tham số cũ và so sánh kết quả**.

Một verifier PBKDF2 cần mang đủ:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `algorithm` | `pbkdf2` | Xác định thuật toán dẫn xuất |
| `prf` | `hmac-sha256` | Xác định hàm PRF |
| `iterations` | Số nguyên được chọn theo chính sách | Cost đã dùng khi tạo |
| `salt` | 16 byte ngẫu nhiên, mã hóa để lưu | Phải được đọc lại y nguyên khi verify |
| `hash` | Byte kết quả, mã hóa để lưu | Dữ liệu so sánh mà không cần mật khẩu gốc |
| `format_version` | Ví dụ 1 | Hỗ trợ diễn giải và migration an toàn |

Một đoạn Python minh họa phép verify ở cấp thấp:

```python
import hashlib
import hmac


def verify_pbkdf2(
    password_bytes: bytes,
    salt: bytes,
    expected: bytes,
    iterations: int,
) -> bool:
    # Caller phải xác thực nguồn, format và giới hạn tham số trước khi gọi.
    if not (100_000 <= iterations <= 10_000_000):
        raise ValueError("Unsupported PBKDF2 iteration count")
    if len(salt) != 16 or len(expected) != 32:
        raise ValueError("Invalid verifier fields")

    actual = hashlib.pbkdf2_hmac(
        "sha256", password_bytes, salt, iterations, dklen=32
    )
    return hmac.compare_digest(actual, expected)
```

Các ngưỡng `100_000` và `10_000_000` trong ví dụ chỉ minh họa việc **giới hạn đầu vào để tránh tiêu thụ tài nguyên vô hạn**, không tuyên bố khoảng này là chính sách bảo mật sản xuất. Việc verify đúng bản ghi cũ cần danh sách các cấu hình cũ thực sự được hỗ trợ; không tự áp một giới hạn khiến dữ liệu hợp lệ bị khóa đăng nhập. Trong ứng dụng thật, ưu tiên thư viện password hashing cấp cao quản lý verifier và phát hiện nhu cầu rehash thay vì tự xây toàn bộ tầng lưu trữ.

Mỗi lần verify đúng hoặc sai thường phải chạy cùng phép PBKDF2, nên thời gian dẫn xuất gần nhau nếu định dạng, tham số và mật khẩu đầu vào tương tự. Tuy nhiên, **toàn bộ API** còn có thể tiết lộ trạng thái tài khoản qua xử lý khác nhau, thông báo hoặc thời gian cho tài khoản không tồn tại. Cần kiểm thử đường đăng nhập end-to-end và áp dụng thông báo lỗi chung thích hợp.

```mermaid
flowchart TD
    A[Đăng nhập: mật khẩu vừa nhập] --> B[Đọc verifier theo tài khoản]
    B --> C[Kiểm tra format, PRF, iterations, salt]
    C --> D[PBKDF2 với tham số đã lưu]
    D --> E[So sánh kết quả theo cách an toàn]
    E --> F{Khớp?}
    F -->|Không| G[Từ chối với lỗi chung]
    F -->|Có| H[Kiểm tra rehash và tiếp tục xác thực]
```

### Vì sao phải dùng tham số đã lưu?

Nếu tài khoản A lưu verifier `200.000` vòng và chính sách hiện tại là `400.000` vòng, thì để kiểm tra mật khẩu của A, ứng dụng **phải dùng 200.000 vòng trước**. Thay số vòng trong metadata mà không biết mật khẩu gốc sẽ tạo ra giá trị hash không phù hợp, dẫn đến xác minh thất bại. Chỉ sau khi mật khẩu được xác minh đúng, ứng dụng mới có thể rehash với số vòng mới và salt mới.

## 6. Benchmark tải đồng thời và thông lượng đăng nhập

Độ trễ của **một lần derive** chưa đủ để quyết định cấu hình triển khai. PBKDF2 sử dụng chủ yếu tài nguyên tính toán; khi có nhiều login đồng thời, các phép KDF tranh chấp CPU, có thể làm hàng đợi dài và p95/p99 tăng.

Hãy xét ví dụ **giả định**, không phải số đo:

```text
Độ trễ một lần verify khi không tranh chấp CPU: 250 ms
Số phép verify được giả định có thể thực thi độc lập: 8

Giới hạn lý tưởng nếu mỗi worker đạt 4 phép/s:
8 × (1 / 0,25 s) = 32 phép/s
```

Con số 32 phép/giây chỉ là **trần số học trong giả định tám worker không tranh chấp**. Nếu server chỉ có hai lõi CPU, tám worker không thể được coi như tám bộ xử lý độc lập; throughput và latency thực tế có thể tệ hơn đáng kể. Ngược lại, nhiều máy độc lập hoặc cách triển khai khác có thể làm kết quả thay đổi.

Các phép đo cần thu thập ở những mức tải khác nhau:

| Chỉ số | Mục đích |
| --- | --- |
| `p50`, `p95`, `p99` của **KDF verify** | Phân bố độ trễ xử lý mật khẩu |
| `p50`, `p95`, `p99` của **API login** | Trải nghiệm người dùng và SLO end-to-end |
| Login attempts/s và successful logins/s | Thông lượng và diễn biến lưu lượng |
| CPU utilization, CPU throttling, run queue | Xác định nghẽn tính toán |
| Hàng đợi, số worker KDF, thời gian chờ | Kiểm soát concurrency và backpressure |
| Timeout, lỗi 429/503, tỉ lệ thất bại | Xác định hành vi khi đạt giới hạn |
| Mức sử dụng RAM, GC, tác vụ DB | Kiểm tra yếu tố ngoài PBKDF2 và hoạt động ứng dụng |

Không ghi mật khẩu, verifier hoặc byte khóa vào metrics/traces. Để kiểm tra tải, dùng dữ liệu giả lập và hạ tầng được phép; mô phỏng cả tải cao bình thường và lượng đăng nhập sai bất thường.

### Rate limiting giúp gì và không giúp gì?

Rate limiting, hàng đợi có giới hạn, backpressure, giám sát bất thường và MFA bảo vệ **đường đăng nhập online**. Chúng cũng giúp ngăn yêu cầu online khiến máy chủ phải chạy vô hạn KDF tốn CPU.

Tuy nhiên, nếu hash/salt bị sao chép, đối tượng tấn công có thể tính PBKDF2 **offline** trên máy của họ. Rate limiting của API không làm chậm được quá trình này. Chính vì vậy ứng dụng cần **cả cost phù hợp lẫn kiểm soát online**, không coi một lớp thay thế lớp kia.

## 7. PBKDF2 trước GPU: không dùng CPU benchmark để dự báo thời gian crack

PBKDF2-HMAC làm nhiều phép tính PRF. Khi một bản sao verifier bị lộ, các lần kiểm tra **mật khẩu ứng viên khác nhau có thể chạy độc lập**, phù hợp với việc phân tán lên nhiều nhân CPU hoặc thiết bị tính toán song song. PBKDF2 không có tham số bộ nhớ lớn linh hoạt tương tự Argon2id hoặc scrypt.

| Cách tiếp cận | Phòng vệ chính khi verifier bị lộ | Giới hạn khi phân tích |
| --- | --- | --- |
| **PBKDF2** | Nhiều vòng PRF nâng chi phí tính toán mỗi ứng viên | Phần cứng song song có thể đạt throughput khác xa CPU server |
| **bcrypt** | Cost theo lũy thừa hai nâng lượng công việc mỗi ứng viên | Cost không cùng đơn vị với iterations; lưu ý đầu vào thường 72 byte |
| **scrypt** | Dùng bộ nhớ và tính toán theo `N,r,p` | Phải xem memory peak, băng thông, cấu hình và phần cứng |
| **Argon2id** | Điều chỉnh memory, time và parallelism | Thường ưu tiên cho thiết kế mới khi hạ tầng và thư viện hỗ trợ |
| **SHA-256(password)** | Không có work factor dành cho mật khẩu | Không phù hợp để lưu mật khẩu dù SHA-256 an toàn cho nhiều mục đích khác |

Không thể kết luận “PBKDF2-HMAC-SHA-256 600.000 iterations bằng Argon2id `m=...`” từ hai con số. Khả năng chống dò đoán còn phụ thuộc phần cứng, chi phí mỗi phép thử, bộ nhớ, độ mạnh của mật khẩu, số tài khoản và chiến lược ưu tiên ứng viên.

**Mật khẩu yếu vẫn có thể bị đoán sớm dù cost cao.** Password manager, mật khẩu riêng cho từng dịch vụ, kiểm tra mật khẩu phổ biến/bị lộ và MFA vẫn quan trọng. Salt phải sinh ngẫu nhiên riêng cho mỗi verifier; nó không bí mật và không tạo thêm entropy cho mật khẩu gốc.

```mermaid
flowchart LR
    A[Người dùng chọn mật khẩu] --> B[Độ khó đoán / entropy]
    C[PBKDF2: PRF và iterations] --> D[Chi phí mỗi lần thử ngoại tuyến]
    B --> E[Nguy cơ bị đoán]
    D --> E
    F[Rate limiting và MFA] --> G[Giảm rủi ro lạm dụng đăng nhập online]
```

## 8. Chọn iterations: kết hợp khuyến nghị, benchmark và SLO

Một quy trình có thể kiểm chứng:

1. **Xác định ràng buộc chuẩn và threat model.** Kiểm tra hướng dẫn an ninh hiện hành (như OWASP, NIST), quy định áp dụng cho tổ chức và mối lo khi DB/backup chứa verifier bị lộ. Không mặc định phiên bản của tài liệu hoặc bài blog cũ vẫn là mức khuyến nghị hôm nay.
2. **Chọn PRF và các cấu hình ứng viên có cơ sở.** Ví dụ PBKDF2-HMAC-SHA-256 nếu phù hợp hệ thống. Không chọn số vòng chỉ bằng cảm tính, và đừng coi bộ LAB trong ví dụ là ngưỡng chuẩn.
3. **Đo từng cấu hình trên phần cứng tương đương production.** Giữ `PRF`, `dkLen`, mẫu mật khẩu và salt cố định để cô lập tác động iterations; đo cả hash và verify.
4. **Đo concurrency và end-to-end.** Theo dõi CPU, worker, hàng đợi, p95/p99, timeout, lỗi xác thực khi tải lớn và nguy cơ denial-of-service từ login/reset.
5. **Chọn cấu hình thỏa bảo mật và ngân sách tài nguyên.** Một SLO đăng nhập phải dành thời gian cho DB, network, phiên, MFA và các thành phần khác, không chỉ PBKDF2.
6. **Lưu metadata và chuẩn bị nâng cấp.** Cho phép verify hash đời cũ, tạo hash mới từ mật khẩu đã được xác minh, theo dõi tỷ lệ chuyển đổi.
7. **Đánh giá lại định kỳ khi có thay đổi quan trọng.** Phần cứng, lưu lượng, khuyến nghị và thuật toán có thể tiến triển; số vòng lặp không phải thiết lập vĩnh viễn.

```mermaid
flowchart TD
    A[Threat model và khuyến nghị hiện hành] --> B[Chọn PRF, dkLen và tập iterations]
    B --> C[Benchmark một phép derive/verify]
    C --> D[Benchmark tải đồng thời và API login]
    D --> E{Đạt yêu cầu bảo mật và SLO/tài nguyên?}
    E -->|Chưa| F[Điều chỉnh cost hoặc năng lực hạ tầng]
    F --> B
    E -->|Đạt| G[Triển khai, giám sát, lên lịch đánh giá lại]
```

### Yêu cầu tuân thủ không tự động đồng nghĩa cấu hình an toàn

PBKDF2 có thể phù hợp các môi trường có yêu cầu tiêu chuẩn hóa hoặc triển khai đã được kiểm định. Nhưng việc lựa chọn HMAC-SHA-256 hoặc một thư viện có hỗ trợ thuật toán này **không tự động chứng minh hệ thống tuân thủ FIPS**. Nếu tổ chức có yêu cầu tương tự, phải xác định phiên bản module mật mã được phê duyệt, cấu hình, môi trường triển khai và quy trình kiểm định áp dụng.

## 9. Lưu verifier để benchmark và nâng cấp về sau

Một bản ghi PBKDF2 có thể lưu theo cấu trúc:

```json
{
  "format_version": 1,
  "algorithm": "pbkdf2",
  "prf": "hmac-sha256",
  "iterations": 400000,
  "dklen": 32,
  "salt": "<encoded-salt>",
  "hash": "<encoded-hash>"
}
```

Đây là **ví dụ mô hình dữ liệu**, không phải verifier hợp lệ: các chuỗi giữa `<...>` chỉ là chỗ giữ chỗ. `iterations=400000` là giá trị minh họa, **không phải mức khuyến nghị production**. Cấu trúc thật cần quy tắc mã hóa dữ liệu nhất quán, giới hạn kích thước/trường dữ liệu, và không nhận PRF hoặc số vòng tùy tiện từ nguồn không tin cậy.

Khi chính sách nâng từ C_old lên C_new:

```text
saved = database.get_verifier(user_id)
params = validate_supported_verifier(saved)

# PHẢI xác minh bằng PRF, salt, iterations, dkLen đã lưu.
if not verify_password(password_input, params, saved.hash):
    return generic_login_failure()

if policy.needs_rehash(params):
    fresh = create_verifier(
        password_input, random_salt(), current_prf, current_iterations
    )
    database.update_if_unchanged(user_id, old=saved, new=fresh)

continue_mfa_and_establish_session()
```

Đây là **mã giả**. Chỉ sau khi mật khẩu đúng mới có thể tính lại verifier với salt và iterations mới; không đổi mỗi trường `iterations` trong database. Thao tác cập nhật có điều kiện tránh ghi đè một lần đổi mật khẩu từ phiên khác. Khi nhiều node đang hoạt động, nên triển khai **khả năng đọc và verify định dạng mới trên mọi node trước**, sau đó mới bật tạo verifier theo cấu hình mới.

Việc tăng iterations **không thể sửa trực tiếp kết quả đã băm** mà không có đầu vào mật khẩu thực. Với tài khoản lâu không đăng nhập, cần chính sách giữ định dạng cũ có kiểm soát hoặc yêu cầu đặt lại mật khẩu qua luồng phục hồi hợp lệ.

## 10. Các sai lầm thường gặp khi benchmark PBKDF2

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Chạy một phép đo rồi lấy số ms làm chuẩn | Kết quả dễ bị nhiễu khởi tạo, CPU, OS và tải nền | Warm-up, đo nhiều mẫu, báo cáo phân bố |
| Thay cùng lúc iterations, PRF và `dkLen` | Không phân biệt được nguyên nhân tăng thời gian | Giữ cố định mọi tham số trừ tham số cần khảo sát |
| Cho rằng 400.000 iterations là “mạnh gấp đôi” 200.000 theo mọi nghĩa | Lượng công việc PRF gần gấp đôi, nhưng không có nghĩa entropy hoặc độ an toàn tổng thể gấp đôi | Tách chi phí per-guess, độ mạnh mật khẩu và threat model |
| Dùng `time.time()` cho benchmark ngắn | Đồng hồ thời gian thực có thể bị điều chỉnh | Dùng `perf_counter_ns()` hoặc đồng hồ đơn điệu tương đương |
| Đo latency một luồng rồi suy ra throughput server | Bỏ qua số lõi CPU, tranh chấp, queue và concurrency | Đo tải đồng thời/end-to-end trên hạ tầng thực tế |
| Suy từ 200 ms CPU ra kẻ tấn công chỉ thử được năm mật khẩu/giây | Kẻ tấn công có thể dùng GPU, nhiều CPU và nhiều thiết bị | Xem CPU benchmark là thông tin vận hành, không phải thông lượng attacker |
| Benchmark với mật khẩu thật, ghi cả output KDF vào log | Tạo nguy cơ lộ dữ liệu xác thực | Dùng dữ liệu giả, không ghi input/output nhạy cảm |
| Nhận iterations cực lớn từ verifier mà không kiểm tra | Có thể gây CPU exhaustion khi verify dữ liệu bị sửa | Chỉ chấp nhận cấu hình/giới hạn đã đánh giá và quản lý phiên bản |
| Thay số iterations trong hash đã lưu để nâng cấp | Không còn xác minh được mật khẩu cũ | Verify theo cost cũ rồi rehash sau khi đúng |
| Cho rằng salt làm tăng công việc PBKDF2 bằng cách làm mật khẩu mạnh hơn | Salt chống tái sử dụng bảng tính trước, không tăng entropy mật khẩu | Sinh salt riêng, chọn cost phù hợp và khuyến khích mật khẩu khó đoán |
| Dùng một vòng SHA-256 thay PBKDF2 vì benchmark nhanh | Mất lớp chi phí kiểm tra mật khẩu | Dùng password hasher phù hợp, tối ưu tài nguyên đúng cách |
| Dùng số liệu p95 của 5–11 mẫu để ký SLO | Mẫu quá ít, không đại diện tải thực | Đo đủ mẫu theo các kịch bản tải được kiểm soát |

## 11. Tình huống áp dụng

**Tình huống A — So sánh 200.000 và 400.000 iterations.** Hai cấu hình cùng HMAC-SHA-256, `dkLen=32`, cùng password/salt và môi trường. Kỳ vọng lượng công việc cốt lõi của cấu hình sau gần **2×**. Vẫn phải đo latency; **không suy ra** sức chống đoán tăng gấp đôi trong mọi mô hình phần cứng.

**Tình huống B — Hai đội đo kết quả khác nhau.** Đội A dùng HMAC-SHA-256, `dkLen=32`; đội B dùng HMAC-SHA-512, `dkLen=64` và máy khác. Không nên so sánh thẳng số ms vì đã thay nhiều yếu tố. Cần thống nhất PRF, độ dài kết quả, phần cứng và cách benchmark trước khi kết luận.

**Tình huống C — Môi trường staging cho kết quả 150 ms nhưng production login chậm.** PBKDF2 ở staging chạy khi CPU rảnh; production có nhiều request và CPU bị throttling. Hướng giải quyết là đo p95/p99 end-to-end, CPU, worker, queue và tải đồng thời, không chỉ tối ưu giá trị median của KDF.

**Tình huống D — Muốn đổi iterations trực tiếp trong DB.** Điều này làm verifier không khớp với mật khẩu gốc. Cần xác minh bằng tham số cũ, rồi rehash bằng salt và cost mới khi mật khẩu đúng.

**Tình huống E — Đã có CAPTCHA nên chọn iterations rất thấp.** CAPTCHA/rate limiting chỉ giảm một phần tấn công online; với DB bị sao chép, đối tượng vẫn thử đoán ngoại tuyến. Cần giữ PBKDF2 hoặc password hasher chuyên dụng với cost phù hợp.

**Tình huống F — Tổ chức muốn chuyển sang Argon2id.** Đầu tiên triển khai khả năng verify cả PBKDF2 cũ lẫn Argon2id mới trên mọi node. Khi người dùng đăng nhập đúng bằng PBKDF2, tạo verifier Argon2id theo policy mới; không coi các tham số time/memory của Argon2id tương đương trực tiếp với PBKDF2 iterations.

## 12. Bảng kiểm trước khi chốt benchmark

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| PRF có được cố định và ghi rõ không? | Có tên HMAC cụ thể và phiên bản thư viện |
| `dkLen` có giống nhau giữa các cấu hình đang so sánh không? | Có; hiểu số khối đầu ra nếu thay đổi độ dài |
| Salt, mật khẩu mẫu có được giữ nhất quán khi so iterations không? | Có, chỉ trong lab; production vẫn sinh salt mới mỗi verifier |
| Có sử dụng đồng hồ đơn điệu và warm-up không? | Có, nhiều mẫu và thống kê rõ ràng |
| Có phân biệt latency derive, verify và API login không? | Báo cáo từng mức, không trộn thời gian |
| Có ghi môi trường thực thi và tải nền không? | CPU/vCPU, OS, Python/OpenSSL, giới hạn container |
| Có đo throughput và tải đồng thời không? | p95/p99, CPU, queue, timeout, giới hạn worker |
| Có đánh giá tấn công offline riêng không? | Không dùng ms CPU làm tốc độ crack GPU |
| Có giới hạn các tham số từ verifier không? | Validate PRF, iterations, salt/hash length và phiên bản |
| Có lưu salt, PRF, iterations và hash để rehash an toàn không? | Metadata đầy đủ theo từng tài khoản |
| Có áp dụng rate limiting, MFA và kiểm tra mật khẩu dễ đoán không? | Bảo vệ online và giảm khả năng chiếm tài khoản |
| Có ghi rõ tham số nào là LAB, tham số nào là policy chính thức không? | Tránh đưa ví dụ học tập vào production mà không đánh giá |

## 13. Ghi nhớ

- **Benchmark PBKDF2 phải cố định PRF, salt, mật khẩu mẫu và `dkLen` khi khảo sát iterations.** Số vòng tăng thường làm lượng công việc cốt lõi tăng gần tuyến tính, không làm tăng entropy của mật khẩu.
- **Đo nhiều lần và báo cáo phân bố**, không chỉ một số ms. Phải phân biệt derive, verify, tải đồng thời và latency của toàn bộ API đăng nhập.
- **PBKDF2 chủ yếu tăng chi phí tính toán**, khác Argon2id/scrypt có cấu hình bộ nhớ lớn. Không quy đổi iterations sang cost bcrypt hay tham số memory-hard bằng một hằng số cố định.
- **Benchmark máy chủ không dự đoán trực tiếp tốc độ dò trên GPU/ASIC.** Xét threat model offline, phần cứng, mật khẩu do người dùng lựa chọn và ngân sách của đối tượng tấn công.
- **Salt và metadata phải được lưu cùng verifier.** Khi nâng cost, verify theo tham số cũ trước rồi rehash từ mật khẩu đã được xác minh bằng salt mới.
- **Vận hành an toàn cần giới hạn và quan sát tài nguyên.** Rate limiting, worker/queue limit, MFA, phân quyền dữ liệu và giám sát tải là lớp bổ sung quan trọng.

### Tài liệu tham khảo

- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018): cấu trúc PBKDF2, PRF, salt, số vòng lặp và độ dài khóa dẫn xuất.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn PBKDF2/Argon2id/scrypt/bcrypt, work factor, salt và nâng cấp hash.
- [Python — hashlib.pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac): API PBKDF2-HMAC và các tham số `hash_name, password, salt, iterations, dklen`.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): yêu cầu lưu password verifier và bảo vệ xác thực.
