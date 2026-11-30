# Memory cost của scrypt: hiểu N/r/p, ước lượng RAM và kiểm thử tải

Khi một cơ sở dữ liệu chứa password hash bị lộ, kẻ tấn công có thể thử đoán mật khẩu **ngoại tuyến** trên phần cứng do họ kiểm soát. Các hàm hash nhanh như SHA-256 cho phép kiểm tra ứng viên với tốc độ rất cao. **scrypt** là một hàm dẫn xuất khóa dựa trên mật khẩu (*password-based key derivation function*, KDF) được thiết kế để mỗi phép tính cần **nhiều công việc và một lượng bộ nhớ đáng kể**, khiến việc thử đoán hàng loạt trở nên đắt đỏ hơn.

Điểm khác biệt quan trọng của scrypt là **memory cost**: số byte bộ nhớ thuật toán cần sử dụng phụ thuộc mạnh vào tham số cấu hình. Nếu chọn quá ít, chi phí với kẻ tấn công có thể không đủ. Nếu chọn quá nhiều, hệ thống đăng nhập có thể cạn RAM khi nhiều người dùng cùng xác minh mật khẩu. Vì thế, việc hiểu và đo memory cost có ý nghĩa đồng thời đối với **bảo mật mật khẩu**, **hiệu năng dịch vụ** và **khả năng chống từ chối dịch vụ**.

Bài học này tập trung vào công thức ước lượng bộ nhớ của scrypt, ba tham số `N/r/p`, cách đo trên hạ tầng thật, ví dụ dùng `hashlib.scrypt` trong Python và quy trình cập nhật hash khi thay đổi tham số.

## 1. scrypt làm gì khi tạo và xác minh mật khẩu?

scrypt nhận mật khẩu, salt cùng các tham số chi phí và tạo một chuỗi byte dẫn xuất. Nó có thể được sử dụng để **dẫn xuất khóa từ passphrase** hoặc làm thành phần trong **hệ thống lưu và xác minh mật khẩu**.

Trong luồng xác thực:

1. Khi **đăng ký hoặc đổi mật khẩu**, máy chủ sinh một salt ngẫu nhiên độc lập cho bản ghi, chạy scrypt với cấu hình đã chọn rồi lưu **thuật toán, N/r/p, salt và kết quả dẫn xuất**. Không lưu mật khẩu bản rõ.
2. Khi **đăng nhập**, máy chủ đọc đúng tham số và salt của bản ghi cũ, dẫn xuất lại từ mật khẩu vừa nhập rồi so sánh kết quả một cách an toàn.
3. Khi chính sách chi phí thay đổi, hệ thống xác minh theo cấu hình cũ và **chỉ sau khi mật khẩu đúng** mới tạo hash với cấu hình mới cùng salt mới.

### Vì sao scrypt cần bộ nhớ?

Ở mức khái niệm, scrypt kết hợp các phép dẫn xuất ban đầu/cuối cùng dựa trên PBKDF2-HMAC-SHA-256 với một phần xử lý trung tâm gọi là **ROMix**. ROMix tạo và sử dụng một vùng dữ liệu lớn gồm nhiều khối trung gian. Công việc tính toán về sau phụ thuộc vào dữ liệu đã tạo, khiến đối thủ không thể tùy tiện loại bỏ vùng nhớ này mà vẫn giữ nguyên chi phí tính toán.

Trong phép triển khai thông thường, một lượt ROMix cần vùng lưu các trạng thái trung gian, ký hiệu là `V`, có **N** khối, mỗi khối **128 × r byte**. Đây là cơ sở của công thức ước lượng memory cost.

```mermaid
flowchart TD
    A[Mật khẩu và salt] --> B[PBKDF2 khởi tạo]
    B --> C[Chia thành p khối xử lý]
    C --> D[ROMix với N khối nhớ, mỗi khối 128r byte]
    D --> E[Ghép kết quả]
    E --> F[PBKDF2 cuối để dẫn xuất byte]
    F --> G[Lưu salt, N/r/p và kết quả để xác minh]
    H[Bản ghi bị đánh cắp] -. Đối thủ phải tính lại theo tham số .-> D
```

**Memory-hard** không có nghĩa scrypt bất khả phá. Kẻ tấn công có thể sử dụng phần cứng mạnh hoặc lựa chọn những đánh đổi giữa bộ nhớ và thời gian trong một số chiến lược tính toán. Mục tiêu thiết kế là **làm tăng chi phí thực tế cho mỗi ứng viên**, đặc biệt khi muốn kiểm tra nhiều ứng viên song song.

## 2. Công thức memory cost: 128 × N × r byte

Vùng nhớ lớn trong một phép ROMix có kích thước xấp xỉ:

\[
M_{\text{ROMix}} \approx 128 \times N \times r\;\text{byte}
\]

Trong đó:

- **`N`** là tham số chi phí CPU/bộ nhớ, phải là lũy thừa của 2 lớn hơn 1 trong những API scrypt thông dụng.
- **`r`** là tham số kích thước khối (*block size*), số nguyên dương.
- **`p`** là tham số song song hóa, số nguyên dương. Nó ảnh hưởng số nhánh ROMix và tổng công việc; **không xuất hiện trong kích thước của một vùng `V`** ở công thức trên.

Mỗi khối trung gian dài `128r` byte. Có `N` khối nên vùng dữ liệu cốt lõi dài `128Nr` byte. Đây là **ước lượng cho phần bộ nhớ trọng tâm**, không phải tổng RSS của tiến trình và cũng không phải bảo đảm rằng mọi thư viện dùng chính xác lượng RAM đó.

### Chuyển đơn vị cho đúng

Một **KiB = 1.024 byte**, một **MiB = 1.048.576 byte**, một **GiB = 1.073.741.824 byte**. Đừng trộn đơn vị nhị phân MiB với MB thập phân khi dự toán bộ nhớ container.

| N | r | Bộ nhớ lõi `128Nr` | Quy đổi gần đúng |
| ---: | ---: | ---: | ---: |
| 8.192 (`2^13`) | 8 | 8.388.608 byte | 8 MiB |
| 16.384 (`2^14`) | 8 | 16.777.216 byte | 16 MiB |
| 32.768 (`2^15`) | 8 | 33.554.432 byte | 32 MiB |
| 65.536 (`2^16`) | 8 | 67.108.864 byte | 64 MiB |
| 32.768 (`2^15`) | 16 | 67.108.864 byte | 64 MiB |
| 131.072 (`2^17`) | 8 | 134.217.728 byte | 128 MiB |

Các số liệu chỉ thể hiện **mức bộ nhớ lý thuyết của vùng ROMix**; lựa chọn cấu hình thực tế cần dựa vào yêu cầu bảo mật hiện hành, phần cứng và kết quả đo. Đặc biệt, bộ nhớ ứng dụng thực tế còn có buffer đầu vào/đầu ra, cấp phát của thư viện mật mã, thread stack, runtime, bộ nhớ dành cho API và cơ sở dữ liệu.

### Ví dụ tính từng bước

Với `N = 2^15 = 32768` và `r = 8`:

\[
128 \times 32768 \times 8
= 33\,554\,432\ \text{byte}
= 32\ \text{MiB}
\]

Nếu tăng `N` gấp đôi lên `2^16`, bộ nhớ cốt lõi tăng lên **64 MiB**. Nếu giữ `N=2^15` nhưng tăng `r` từ 8 lên 16, bộ nhớ cũng tăng lên **64 MiB**. Tuy nhiên, hai cấu hình không mặc nhiên có cùng đặc tính chi phí tính toán và bảo mật: cần xem xét đầy đủ `N/r/p` và benchmark thực tế.

## 3. Vai trò riêng của N, r và p

Không nên coi cả ba tham số là ba cách diễn đạt cùng một “cost”.

| Tham số | Cơ chế chính | Khi tăng tham số | Điều dễ hiểu sai |
| --- | --- | --- | --- |
| **N** | Số trạng thái lưu trong vùng ROMix và công việc liên quan | Thường làm tăng cả bộ nhớ cốt lõi và lượng tính toán gần tương ứng trong cùng điều kiện | `N=32768` **không** có nghĩa 32.768 vòng PBKDF2 |
| **r** | Kích thước khối ROMix | Làm tăng bộ nhớ và công việc trên mỗi bước | Không chỉ là “hệ số RAM” không ảnh hưởng thời gian |
| **p** | Số nhánh xử lý ROMix độc lập | Tăng tổng công việc; ảnh hưởng cách thực thi song song | Không luôn có nghĩa tổng RAM của **một lần gọi** bằng `p × 128Nr` |

### N và r: tăng memory cost trực tiếp

Khi giữ các yếu tố khác ổn định, tăng `N` hoặc `r` làm vùng `V` lớn hơn. Độ trễ thường tăng nhưng không phải lúc nào cũng tăng đúng theo một tỉ lệ tuyến tính trong đo đạc thực tế, vì CPU cache, băng thông RAM, tối ưu thư viện và phần cứng có thể tạo khác biệt.

`N` phải thỏa điều kiện hợp lệ của API; ví dụ các giá trị `2^14`, `2^15` và `2^16`. Không đặt `N=30000` rồi kỳ vọng thư viện tự làm tròn. Sự hợp lệ của tổ hợp `N/r/p` và giới hạn số nguyên còn phụ thuộc vào triển khai.

### p: công việc tăng, bộ nhớ phụ thuộc cách triển khai

scrypt xử lý `p` nhánh ROMix. Nếu một thư viện thực thi các nhánh **tuần tự** và tái sử dụng vùng nhớ, lượng bộ nhớ lõi lớn nhất có thể vẫn xấp xỉ `128Nr`, còn thời gian tăng theo `p`. Nếu thư viện chạy nhiều nhánh **đồng thời** với các vùng nhớ riêng, mức bộ nhớ đỉnh có thể tiến gần `p × 128Nr` cho riêng phép gọi đó, cộng overhead.

Vì vậy, **không suy ra peak RAM chỉ từ `p` nếu chưa hiểu và đo cách triển khai của thư viện**. Trong mọi trường hợp, `p` không thay thế điều khiển số **request đăng nhập đồng thời** ở tầng ứng dụng.

### Ước lượng công việc không phải kết quả benchmark

Với cùng cách cài đặt, lượng công việc của scrypt có thể được xem xét sơ bộ theo tích `N × r × p`, nhưng thời gian thực còn phụ thuộc vào băng thông RAM, cache, cấu hình CPU, cách song song hóa, quota của container và nhiều yếu tố khác. Không dùng tích này làm số giây chính xác hoặc làm cơ sở khẳng định một cấu hình an toàn tuyệt đối.

## 4. `maxmem` là giới hạn tài nguyên, không phải tham số làm mạnh scrypt

Một số API, chẳng hạn `hashlib.scrypt` của Python hoặc `crypto.scrypt` của Node.js, cho phép đặt giới hạn bộ nhớ bằng tham số có tên gần như `maxmem`. Đây là **mức trần mà thư viện dùng để kiểm soát cấp phát**, khác với `N/r/p` là các tham số xác định công việc của thuật toán.

Ví dụ:

- `N=2^15, r=8, p=1` xác định vùng ROMix cốt lõi khoảng **32 MiB**.
- `maxmem=128 MiB` cho phép thư viện dùng tới giới hạn đó, nếu cấu hình và overhead phù hợp. Nó **không bắt scrypt dùng đủ 128 MiB**.
- `maxmem=16 MiB` có thể khiến cùng một cấu hình **bị thư viện từ chối** vì vượt trần; không nên cho rằng thư viện sẽ “chạy tiết kiệm RAM nhưng vẫn tạo cùng kết quả”.

Giới hạn kiểm tra và thông báo lỗi cụ thể phụ thuộc vào thư viện, phiên bản và backend mật mã. Đặc biệt, một `maxmem` bằng đúng `128Nr` có thể **vẫn chưa đủ** cho overhead của thuật toán. Vì vậy cần để ngân sách phù hợp, đo bộ nhớ đỉnh và xử lý lỗi cấp phát hoặc giới hạn tài nguyên một cách rõ ràng.

**Không sử dụng `maxmem` để tự động hạ chi phí bảo mật khi tải cao.** Khi một lần hash vượt giới hạn, cần xử lý như lỗi cấu hình hoặc tài nguyên và điều chỉnh bằng quy trình triển khai có kiểm soát.

## 5. Memory cost dưới tải đồng thời

Một phép tính cần 32 MiB không có nghĩa dịch vụ có thể xử lý không giới hạn lượt đăng nhập song song. Giả sử có **50 phép scrypt hoạt động đồng thời**, mỗi phép có `N=2^15, r=8` và thư viện giữ một vùng ROMix:

\[
50 \times 32\ \text{MiB}
= 1600\ \text{MiB}
\approx 1{,}56\ \text{GiB}
\]

Đây mới là **phần bộ nhớ cốt lõi của scrypt**, chưa tính tiến trình web, bộ đệm, thư viện native, runtime, kết nối CSDL, log, TLS và các dịch vụ khác trong container.

### Tính ngân sách an toàn hơn

Giả sử container được cấp 2 GiB RAM và nhóm vận hành dành tối đa **512 MiB** cho các phép scrypt đang thực thi, sau khi trừ runtime cùng mức dự phòng. Với mỗi phép yêu cầu khoảng 32 MiB ở phần ROMix:

```text
Ngân sách riêng dành cho KDF:       512 MiB
Bộ nhớ lõi mỗi phép scrypt:          32 MiB
Cận trên lý thuyết:                  512 / 32 = 16 phép
Giới hạn vận hành thực tế:           phải thấp hơn hoặc được đo xác nhận
```

Số **16** không phải một lời khuyên cấu hình sẵn: nó chưa tính overhead và CPU. Nếu `p` được chạy song song nội bộ hoặc nhiều worker chia sẻ cùng cgroup, peak RSS có thể khác đáng kể. Giới hạn cuối cùng phải dựa trên kết quả đo dưới tải.

### Tách ba tầng đồng thời

```mermaid
flowchart TD
    A[Lượt đăng nhập tới API] --> B[Rate limiting, kiểm tra đầu vào]
    B --> C[Hàng đợi có giới hạn]
    C --> D[Nhóm tác vụ KDF có giới hạn concurrency]
    D --> E[scrypt với N, r, p theo bản ghi]
    E --> F{Xác minh đúng?}
    F -->|Có| G[MFA và thiết lập phiên]
    F -->|Không| H[Phản hồi xác thực chung]
    I[Giới hạn CPU RAM container] -. Kiểm soát tải .-> D
    J[Metrics: RSS, CPU, p95, p99, OOM] -. Giám sát .-> D
```

Đừng nhầm:

1. **`p` của scrypt:** số nhánh trong **một phép dẫn xuất**.
2. **Số phép KDF đang chạy đồng thời:** nhiều người dùng đăng nhập/đổi mật khẩu cùng lúc.
3. **Số HTTP request đang kết nối:** có thể cao hơn số phép KDF đang chạy vì nhiều request chờ trong hàng đợi.

Nếu hàng đợi không giới hạn, thời gian chờ và số kết nối chiếm tài nguyên có thể tăng vô hạn ngay cả khi số phép KDF đang chạy được giới hạn. Cần phối hợp **concurrency limit**, queue size, timeout và rate limiting để tránh việc endpoint đăng nhập trở thành điểm gây cạn RAM/CPU.

## 6. Ví dụ Python: tạo và xác minh password verifier với scrypt

Python cung cấp `hashlib.scrypt`, nhận mật khẩu dưới dạng **bytes**, salt, `n`, `r`, `p`, độ dài đầu ra và `maxmem`. Ví dụ dưới đây minh họa quy trình tối thiểu với **salt riêng**, **metadata tham số**, **giới hạn cấu hình hợp lệ** và so sánh bằng `hmac.compare_digest`.

Đoạn mã dành cho mục đích học tập và kiểm thử: nó dùng giao diện KDF cấp thấp nên ứng dụng production nên cân nhắc thư viện password hashing được duy trì, có định dạng lưu và hàm `verify` phù hợp. Nếu dùng `hashlib.scrypt` trực tiếp, toàn bộ quy tắc serialization, validation, versioning và kiểm soát lỗi là trách nhiệm của ứng dụng.

```python
from dataclasses import dataclass
import hashlib
import hmac
import secrets

# Các cấu hình ví dụ được ứng dụng chấp nhận khi xác minh hash cũ/mới.
SUPPORTED = {
    (2**14, 8, 1),
    (2**15, 8, 1),
}
CURRENT = (2**15, 8, 1)
MAXMEM_BYTES = 128 * 1024 * 1024  # Trần cấp phát thư viện
SALT_BYTES = 16
KEY_BYTES = 32
MAX_PASSWORD_BYTES = 1024


@dataclass(frozen=True)
class ScryptRecord:
    n: int
    r: int
    p: int
    salt: bytes
    derived_key: bytes


def password_bytes(password: str) -> bytes:
    # Ví dụ dùng UTF-8 đúng chuỗi nhập; không tự trim hoặc cắt.
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds configured byte limit")
    return raw


def derive(raw: bytes, salt: bytes, params: tuple[int, int, int]) -> bytes:
    n, r, p = params
    return hashlib.scrypt(
        raw,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=KEY_BYTES,
        maxmem=MAXMEM_BYTES,
    )


def create_verifier(password: str) -> ScryptRecord:
    raw = password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    digest = derive(raw, salt, CURRENT)
    n, r, p = CURRENT
    return ScryptRecord(n, r, p, salt, digest)


def verify_and_maybe_upgrade(
    candidate: str, record: ScryptRecord
) -> tuple[bool, ScryptRecord | None]:
    params = (record.n, record.r, record.p)

    # Cảnh giác dữ liệu lỗi/bị sửa: không chạy scrypt với
    # tham số tuỳ ý lấy trực tiếp từ bản ghi chưa kiểm tra.
    if params not in SUPPORTED:
        return False, None
    if len(record.salt) != SALT_BYTES:
        return False, None
    if len(record.derived_key) != KEY_BYTES:
        return False, None

    raw = password_bytes(candidate)
    actual = derive(raw, record.salt, params)
    if not hmac.compare_digest(actual, record.derived_key):
        return False, None

    if params != CURRENT:
        # Chỉ sinh verifier mới sau khi xác minh thành công.
        return True, create_verifier(candidate)
    return True, None


if __name__ == "__main__":
    saved = create_verifier("Passphrase ví dụ có dấu")
    valid, replacement = verify_and_maybe_upgrade(
        "Passphrase ví dụ có dấu", saved
    )
    assert valid
    assert replacement is None  # Đang dùng CURRENT
    assert not verify_and_maybe_upgrade("sai mật khẩu", saved)[0]
```

**Giải thích các lựa chọn:**

- `secrets.token_bytes(16)` sinh salt ngẫu nhiên cho **mỗi lần tạo verifier**, nên hai tài khoản dùng cùng mật khẩu không có cùng bản ghi kết quả.
- `SUPPORTED` giới hạn các cấu hình **đã được phê duyệt** khi xác minh. Bản ghi hash lấy từ CSDL không được phép tự quyết định `N=2^30` để ép máy chủ cấp phát lượng RAM khổng lồ.
- `MAXMEM_BYTES` là hàng rào cấp phát của thư viện; không thay đổi ý nghĩa tham số `n/r/p`.
- `hmac.compare_digest` tránh so sánh byte bằng toán tử thông thường; đây chỉ là thành phần trong việc xác minh, không thay thế rate limiting và các cơ chế bảo vệ đăng nhập.
- Đầu vào được mã hóa UTF-8 nhất quán và từ chối khi vượt giới hạn byte; không cắt ngầm. Nếu ứng dụng chọn NFC hoặc cách chuẩn hóa Unicode khác, phải áp dụng **cùng phiên bản chính sách** ở đăng ký và đăng nhập.
- Bản ghi `ScryptRecord` chỉ là cấu trúc trong bộ nhớ. Khi lưu vào CSDL, cần biểu diễn byte theo định dạng rõ ràng (chẳng hạn Base64) và lưu **thuật toán/phiên bản, n/r/p, salt, derived key**, có parser và validation an toàn.

Trong ví dụ, lỗi thư viện như không đủ bộ nhớ, cấu hình không được backend hỗ trợ hoặc lỗi hệ thống **không được coi là “mật khẩu sai” rồi lặng lẽ bỏ qua**. Khi tích hợp, hãy ghi nhận lỗi vận hành một cách an toàn, không log mật khẩu hoặc khóa dẫn xuất, và trả phản hồi phù hợp. Với bản ghi cũ, chỉ khi xác minh hợp lệ mới cập nhật có điều kiện theo bản ghi trước đó để tránh ghi đè một lần đổi mật khẩu đồng thời.

## 7. Benchmark `N/r/p` bằng dữ liệu tổng hợp

Thời gian và bộ nhớ thực tế phụ thuộc CPU, bandwidth RAM, phiên bản Python/OpenSSL, số worker, mức quota và việc nhiều phép tính cạnh tranh tài nguyên. **Không quyết định cấu hình từ một phép chạy trên laptop rồi áp dụng thẳng vào production.**

Quy trình benchmark thực tế:

1. Chọn môi trường thử nghiệm **tương đương production**: CPU, quota, memory limit, hệ điều hành, phiên bản runtime và thư viện.
2. Dùng mật khẩu/salt tổng hợp, **không** lấy mật khẩu thật trong log, CSDL hoặc bản sao lưu.
3. Chạy warm-up và nhiều mẫu riêng cho tạo hash, xác minh đúng, xác minh sai; ghi môi trường, kích thước mẫu và thứ tự cấu hình.
4. Thay đổi có kiểm soát `N` hoặc `r` rồi đo lại; thử `p` riêng để xác định cách thư viện phân bổ công việc và bộ nhớ.
5. Đo **peak RSS/bộ nhớ container và CPU** bằng công cụ cấp hệ điều hành/container, vì bộ nhớ native của OpenSSL có thể không được theo dõi đầy đủ bởi công cụ bộ nhớ thuần Python.
6. Chạy load test với số phép KDF đồng thời được giới hạn; đo queue wait, throughput, p50/p95/p99 toàn API, timeout, OOM và khả năng phục hồi khi burst kết thúc.
7. Chọn cấu hình đáp ứng **mục tiêu bảo mật và ngân sách hệ thống** đã thống nhất, sau đó đo lại khi triển khai thử trên một phần lưu lượng.

### Đo thời gian bằng Python

Đoạn mã minh họa dưới đây chỉ đo **thời gian tạo đầu ra scrypt** của mỗi cấu hình, không đo peak memory hoặc load test. `p50`/`p95` được tính theo nearest-rank; với cỡ mẫu nhỏ, `p99` gần như mẫu lớn nhất nên chưa đáng tin để kết luận về đuôi độ trễ production.

```python
import hashlib
import math
import secrets
import statistics
import time


def percentile(values: list[float], percent: int) -> float:
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * percent / 100) - 1)]


def benchmark_scrypt(
    n: int, r: int, p: int, samples: int = 30
) -> dict[str, float | int]:
    password = secrets.token_bytes(24)
    salt = secrets.token_bytes(16)

    def run_once() -> None:
        hashlib.scrypt(
            password, salt=salt, n=n, r=r, p=p,
            dklen=32, maxmem=128 * 1024 * 1024
        )

    for _ in range(3):
        run_once()  # Warm-up, không tính vào mẫu

    measured = []
    for _ in range(samples):
        start = time.perf_counter()
        run_once()
        measured.append((time.perf_counter() - start) * 1000)

    return {
        "n": n,
        "r": r,
        "p": p,
        "romix_mib": round(128 * n * r / (1024 * 1024), 2),
        "mean_ms": round(statistics.mean(measured), 2),
        "p50_ms": round(percentile(measured, 50), 2),
        "p95_ms": round(percentile(measured, 95), 2),
        "samples": samples,
    }


if __name__ == "__main__":
    for n, r, p in [
        (2**14, 8, 1),
        (2**15, 8, 1),
        (2**16, 8, 1),
    ]:
        print(benchmark_scrypt(n, r, p))
```

**Đọc kết quả đúng cách:** trường `romix_mib` là **ước lượng từ công thức**, không phải RAM đo được. Các trường thời gian phản ánh môi trường và cách đo hiện tại. Nếu `hashlib.scrypt` báo cấu hình không được hỗ trợ hoặc vượt `maxmem`, đó là một kết quả thử nghiệm cần ghi nhận, không được âm thầm giảm `N` rồi tiếp tục như thể cùng cấu hình.

### Ví dụ kết quả giả định

| Cấu hình | Bộ nhớ ROMix ước tính | Thời gian một phép tính (giả định) | Điều cần khảo sát tiếp |
| --- | ---: | ---: | --- |
| `N=2^14,r=8,p=1` | 16 MiB | 45 ms | Ngân sách RAM còn đủ để tăng chi phí không? |
| `N=2^15,r=8,p=1` | 32 MiB | 100 ms | Khi có 20–40 phép đồng thời, p95/p99 biến động thế nào? |
| `N=2^16,r=8,p=1` | 64 MiB | 210 ms | Có rủi ro OOM, timeout hoặc queue wait quá cao không? |

**Các thời gian trong bảng là ví dụ giả định, không phải kết quả đo thực và không phải khuyến nghị tối thiểu.** Chúng chỉ minh họa xu hướng tăng chi phí khi tăng `N`. Trên phần cứng khác, giá trị tuyệt đối có thể thay đổi mạnh. Cần đối chiếu với hướng dẫn bảo mật cập nhật và yêu cầu của tổ chức thay vì lấy số trong bảng áp dụng làm cấu hình mặc định.

## 8. Chọn memory cost theo mô hình đe dọa và năng lực hệ thống

Một cách ra quyết định có thể kiểm toán được là:

**Bước 1 — Xác định đối thủ và dữ liệu có nguy cơ lộ.** Nếu CSDL hoặc backup bị đánh cắp, đối thủ có hash, salt và tham số; có thể kiểm tra ứng viên ngoại tuyến. Các biện pháp trực tuyến như CAPTCHA hay khóa tài khoản không giảm trực tiếp công việc của đối thủ trong tình huống này.

**Bước 2 — Đặt ngân sách cho một lần xác minh.** Xác định mục tiêu p95/p99 toàn API, phần thời gian có thể dành cho KDF, RAM/CPU có thể tiêu thụ và giới hạn độ trễ khi peak.

**Bước 3 — Chọn tập cấu hình có khả năng thử.** Bắt đầu từ mức hỗ trợ của nền tảng và khuyến nghị hiện hành, thử tăng `N` hoặc `r` theo từng mức. Không chọn giá trị vượt tài nguyên phần cứng chỉ vì “càng nhiều RAM càng tốt”.

**Bước 4 — Đo tải đồng thời.** Dùng giới hạn KDF worker, hàng đợi có giới hạn và rate limiting; đo peak RSS, CPU, throughput và timeout. Cân nhắc số lần hash mới khi nhiều người đổi mật khẩu hoặc được rehash.

**Bước 5 — Đối chiếu lựa chọn thuật toán.** scrypt là phương án memory-hard có giá trị, nhưng **Argon2id thường là lựa chọn ưu tiên cho hệ thống mới** nếu thư viện và nền tảng hỗ trợ. Bcrypt có giới hạn đầu vào thường gặp 72 byte và chủ yếu tăng chi phí CPU; PBKDF2 phổ biến trong các môi trường có yêu cầu tương thích/chuẩn nhưng không tạo cùng cơ chế memory-hard của scrypt.

**Bước 6 — Triển khai và nâng cấp có kiểm soát.** Ghi phiên bản thuật toán/chi phí trong bản ghi, rehash sau xác minh đúng và theo dõi tỉ lệ bản ghi cũ. Đánh giá lại khi hạ tầng, tải hoặc khuyến nghị bảo mật thay đổi.

## 9. Những sai lầm thường gặp với memory cost

| Sai lầm | Vấn đề | Cách xử lý |
| --- | --- | --- |
| “scrypt dùng 32 MB RAM” | Memory cost phụ thuộc `N/r`; đơn vị MB/MiB và overhead khác nhau | Tính `128Nr`, ghi rõ byte/MiB rồi đo RSS |
| “`p=4` chắc chắn làm RAM gấp 4” | Cách chạy các nhánh có thể tuần tự hoặc song song theo triển khai | Benchmark peak memory thực tế, không suy từ `p` một cách máy móc |
| “`maxmem=128MB` nghĩa là độ mạnh của hash là 128MB” | `maxmem` là giới hạn cấp phát, không điều khiển chi phí KDF | Cấu hình đúng `N/r/p` và dùng `maxmem` làm hàng rào an toàn |
| “Tăng `N` từ 32768 lên 33000 một chút” | API thường yêu cầu `N` là lũy thừa của 2 | Chọn giá trị hợp lệ và kiểm tra lỗi trước rollout |
| Chạy mỗi scrypt 64 MiB với hàng trăm request đồng thời | Tăng nguy cơ cạn RAM, CPU và hàng đợi | Giới hạn KDF concurrency, queue và đo peak RSS |
| Chỉ đo một lượt trên laptop | Không phản ánh CPU quota, tải, bộ nhớ, thư viện production | Benchmark và load test trên môi trường đại diện |
| Tin rằng salt cần được giấu | Salt thường lưu cùng hash và có thể lộ khi CSDL rò rỉ | Salt riêng bằng CSPRNG, ưu tiên KDF chậm và mật khẩu khó đoán |
| Lưu mật khẩu bằng SHA-256 có salt để tiết kiệm RAM | Hàm hash nhanh cho phép thử đoán quy mô lớn | Dùng password hashing chuyên dụng với chi phí được hiệu chỉnh |
| Cho bản ghi CSDL tự chỉ định `N` bất kỳ khi verify | Hash hỏng hoặc bị sửa có thể ép cấp phát cực lớn | Giới hạn danh sách cấu hình được phép, kích thước đầu vào và `maxmem` |
| Giảm cost âm thầm khi máy quá tải | Tạo bản ghi mới yếu, hành vi xác minh không nhất quán | Điều tiết yêu cầu hoặc điều chỉnh cấu hình qua quy trình phê duyệt |
| Đổi `N/r/p` rồi nói toàn bộ hash cũ mạnh lên | Hash cũ giữ tham số cũ | Rehash sau xác minh đúng hoặc yêu cầu đặt lại mật khẩu |
| Nhầm lỗi thiếu RAM với “sai mật khẩu” | Che giấu sự cố hạ tầng và gây đăng nhập thất bại hàng loạt | Phân biệt lỗi vận hành với mismatch, quan sát và khắc phục |

## 10. Nâng cấp tham số và quản lý hash lịch sử

Khi tăng memory cost từ `N=2^14,r=8,p=1` lên `N=2^15,r=8,p=1`, các bản ghi đã lưu **không tự thay đổi**. Hash cũ vẫn cần được xác minh bằng tham số cũ; sau khi xác minh hợp lệ, ứng dụng có thể tạo bản ghi với tham số mới, salt mới và cập nhật CSDL.

```mermaid
flowchart TD
    A[Đăng nhập với mật khẩu ứng viên] --> B[Đọc scrypt metadata, salt và digest]
    B --> C[Kiểm tra N/r/p thuộc chính sách cho phép]
    C --> D[Chạy scrypt theo tham số bản ghi cũ]
    A --> D
    D --> E{So khớp an toàn?}
    E -->|Không| F[Từ chối xác thực]
    E -->|Có| G{Tham số cũ cần nâng cấp?}
    G -->|Không| H[Tiếp tục xác thực và MFA]
    G -->|Có| I[Tạo hash mới với salt và tham số hiện hành]
    I --> J[Cập nhật có điều kiện để tránh ghi đè đổi mật khẩu]
    J --> H
```

Ví dụ truy vấn cập nhật có điều kiện:

```sql
UPDATE users
SET password_hash = :new_verifier
WHERE id = :user_id
  AND password_hash = :previous_verifier;
```

Giá trị `:new_verifier` và `:previous_verifier` phải được truyền bằng bind parameter của thư viện CSDL. Nếu không có dòng được cập nhật, có thể đã có một thao tác đổi mật khẩu đồng thời; **không ghi đè bản ghi mới**.

Nếu hệ thống chuyển từ **scrypt sang Argon2id**, bộ phận xác minh phải nhận diện thuật toán trong bản ghi, dùng scrypt với tham số cũ đã kiểm soát để xác minh rồi tạo hash Argon2id mới sau khi mật khẩu hợp lệ. Không “nâng cấp” bằng cách hash trực tiếp chuỗi digest cũ mà không có thiết kế xác minh phù hợp. Các tài khoản chưa đăng nhập hoặc dùng định dạng không còn xác minh an toàn có thể cần quy trình đặt lại mật khẩu.

Trong giai đoạn chuyển đổi, mỗi lượt đăng nhập hợp lệ của một tài khoản cũ có thể tốn **một lần scrypt verify và thêm một lần hash mới**. Phải mô phỏng tỉ lệ tài khoản cần rehash trong load test, quản lý ngân sách tài nguyên và cập nhật theo từng đợt.

Thay đổi cách xử lý Unicode, pepper hoặc chính sách mật khẩu cùng lúc với tăng memory cost có thể làm phát sinh lỗi tương thích. Cần lưu phiên bản chính sách nhập liệu khi cần và luôn xác minh bằng đường tương ứng với bản ghi đã lưu trước khi chuyển sang cấu hình mới.

## 11. Tình huống tự đánh giá

### Tình huống A — Tính đúng bộ nhớ

Một dịch vụ dùng `N=2^16`, `r=8` và `p=1`. Nhóm vận hành cho rằng “N lớn 65.536 nên scrypt cần khoảng 64 KB”.

**Câu hỏi:** Bộ nhớ lõi gần đúng của một ROMix là bao nhiêu?

**Gợi ý trả lời:** `128 × 65536 × 8 = 67.108.864 byte = 64 MiB`. Đó là vùng ROMix cốt lõi, chưa tính overhead của thư viện và tiến trình.

### Tình huống B — Tăng p có tăng RAM?

Một cấu hình `N=2^15,r=8,p=1` được đổi thành `p=4`. Developer tuyên bố memory cost chắc chắn tăng từ 32 MiB lên 128 MiB trên mọi thư viện.

**Câu hỏi:** Có cơ sở để kết luận như vậy không?

**Gợi ý trả lời:** Không. Một vùng ROMix vẫn có kích thước khoảng 32 MiB. Bốn nhánh có thể được chạy tuần tự hoặc song song theo triển khai; khi song song, peak RAM có thể tăng. Cần đo thư viện và môi trường cụ thể, đồng thời tính tổng công việc tăng.

### Tình huống C — `maxmem` không đủ

Ứng dụng đặt `N=2^15,r=8,p=1` nhưng `maxmem=16 MiB`. Hàm `hashlib.scrypt` báo lỗi giới hạn bộ nhớ.

**Câu hỏi:** Có nên bắt lỗi rồi lặng lẽ chạy lại với `N=2^14`?

**Gợi ý trả lời:** Không. Việc tự hạ chi phí tạo verifier yếu hơn kỳ vọng và có thể phá tính nhất quán. Cần xử lý như lỗi cấu hình/tài nguyên, đánh giá ngân sách RAM, tăng trần phù hợp hoặc điều chỉnh chính sách đã được phê duyệt.

### Tình huống D — Đồng thời quá mức

Container dành 768 MiB RAM cho KDF nhưng hệ thống cho phép 40 phép scrypt `N=2^15,r=8` chạy đồng thời. Bỏ qua overhead, bộ nhớ lõi cần khoảng `40 × 32 = 1280 MiB`.

**Câu hỏi:** Phải thay đổi điều gì?

**Gợi ý trả lời:** Nhu cầu bộ nhớ cốt lõi đã vượt ngân sách. Cần giới hạn số phép tính chạy đồng thời, dùng hàng đợi có giới hạn, đo peak RSS/CPU và có thể điều chỉnh năng lực xử lý hoặc tham số qua quy trình hiệu chỉnh. Không chỉ tăng số worker.

### Tình huống E — Hash tốt nhưng mật khẩu phổ biến

Một bản backup chứa hash scrypt có salt ngẫu nhiên và memory cost được đo phù hợp, nhưng nhiều người dùng đặt mật khẩu rất phổ biến.

**Câu hỏi:** Vì sao một số tài khoản vẫn có thể bị đoán?

**Gợi ý trả lời:** scrypt tăng chi phí mỗi phép thử nhưng ứng viên phổ biến có thể trúng ngay ở đầu danh sách. Cần kết hợp chặn mật khẩu dễ đoán/đã lộ, hỗ trợ password manager và passphrase ngẫu nhiên, MFA, bảo vệ backup và giám sát tấn công đăng nhập.

## 12. Checklist triển khai memory cost của scrypt

1. **Xác định mục tiêu:** bảo vệ hash mật khẩu khỏi thử đoán ngoại tuyến và giữ API đăng nhập đáp ứng độ trễ, tải và khả năng sẵn sàng.
2. **Ghi rõ bộ tham số:** `N` hợp lệ (lũy thừa của 2 theo API), `r`, `p`, độ dài salt/digest, phiên bản thuật toán và chuẩn hóa Unicode.
3. **Tính bộ nhớ cơ sở:** `128Nr` byte cho mỗi vùng ROMix; quy đổi MiB, phân biệt với RSS thực và ảnh hưởng cách chạy `p`.
4. **Phân biệt trần cấp phát:** `maxmem` là hàng rào tài nguyên của API, không phải mức work factor và không tự hạ tham số.
5. **Dùng salt riêng:** CSPRNG sinh salt cho mỗi bản ghi; lưu tham số/salt cùng verifier, không lưu mật khẩu bản rõ.
6. **Giới hạn tham số khi verify:** kiểm tra phiên bản và allowlist/giới hạn tài nguyên trước khi chạy KDF trên metadata từ CSDL.
7. **Benchmark trên hạ tầng đại diện:** đo thời gian, p50/p95/p99 với đủ mẫu và độ tin cậy, peak RSS/container RAM, CPU và throughput.
8. **Load test có giới hạn:** mô phỏng đăng nhập đúng/sai, burst và rehash; đặt giới hạn KDF concurrency, queue size và timeout.
9. **Kết hợp lớp bảo vệ:** TLS, giới hạn thử đăng nhập trực tuyến, MFA, bảo vệ phiên, phân quyền/mã hóa backup và giám sát bất thường.
10. **Nâng cấp dần:** xác minh theo tham số cũ rồi rehash đúng mật khẩu sang cấu hình mới, cập nhật có điều kiện và xử lý tài khoản không đăng nhập.
11. **Rà soát định kỳ:** đánh giá thuật toán, phần cứng, tải thực tế, mật khẩu yếu và khuyến nghị bảo mật hiện hành; xem xét Argon2id nếu phù hợp với hệ sinh thái.

**Memory cost của scrypt là công cụ làm tăng chi phí tấn công, đồng thời là một cam kết sử dụng RAM của dịch vụ xác thực.** Công thức `128 × N × r` giúp ước lượng vùng ROMix, nhưng chỉ benchmark và đo peak memory dưới tải mới cho biết hệ thống có chịu được cấu hình đó hay không. Lựa chọn đúng cần kết hợp salt độc lập, tham số hợp lệ, giới hạn cấp phát, kiểm soát tải đồng thời và kế hoạch nâng cấp hash lâu dài.
