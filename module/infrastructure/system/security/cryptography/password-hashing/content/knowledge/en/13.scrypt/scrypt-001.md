# scrypt là gì? Password KDF có yêu cầu bộ nhớ lớn

## 1. Tổng quan: scrypt được dùng để làm gì?

**scrypt** là một hàm dẫn xuất khóa từ mật khẩu (*password-based key derivation function*, hay **password KDF**) được thiết kế để làm cho việc thử đoán hàng loạt mật khẩu trở nên tốn kém không chỉ về thời gian tính toán mà còn về **bộ nhớ**. Nó thường được dùng để tạo giá trị xác minh mật khẩu trong cơ sở dữ liệu; cũng có thể dẫn xuất khóa mật mã từ passphrase trong những hệ thống có thiết kế và quản lý khóa phù hợp.

Bài **“scrypt là gì”** thuộc chương **scrypt**, nằm trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng tới lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, hiệu chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. scrypt là một lựa chọn password KDF có tính *memory-hard* đáng chú ý khi thiết kế hoặc bảo trì hệ thống xác thực.

Sau bài này, bạn có thể:

- Giải thích **memory hardness** của scrypt và lý do chỉ dùng SHA-256 thông thường không đủ để lưu mật khẩu.
- Mô tả ở mức khái niệm các giai đoạn PBKDF2, ROMix, BlockMix trong scrypt.
- Đọc và hiểu các tham số `N`, `r`, `p`, salt và độ dài khóa dẫn xuất.
- Tính ước lượng bộ nhớ làm việc, đánh giá độ trễ và số phép xác minh đồng thời.
- Viết ví dụ tạo và xác minh password hash bằng `hashlib.scrypt`, lưu metadata và hạn chế đầu vào không tin cậy.
- So sánh scrypt với Argon2id, bcrypt, PBKDF2 và xác định cách nâng cấp hash trong vòng đời mật khẩu.

## 2. Vì sao scrypt ra đời: dò đoán mật khẩu ngoại tuyến

Giả sử ứng dụng lưu `SHA256(password)`. Nếu bảng hash bị lộ, đối thủ có thể chạy SHA-256 trên nhiều ứng viên và đối chiếu với hash đã đánh cắp, không phải gửi yêu cầu vào endpoint đăng nhập. Một hàm băm nhanh là ưu điểm khi kiểm tra toàn vẹn tệp, nhưng lại là bất lợi khi dữ liệu đầu vào là **mật khẩu con người có thể đoán được**.

Thêm salt ngẫu nhiên cho từng bản ghi giúp hai tài khoản dùng cùng mật khẩu không có hash giống nhau và làm giảm lợi thế của kết quả tính sẵn dùng chung. Tuy nhiên, phép `SHA256(salt || password)` vẫn rẻ cho mỗi ứng viên. Vì vậy password hashing cần KDF chuyên dụng có **work factor**.

scrypt do Colin Percival thiết kế, được mô tả chuẩn trong **RFC 7914**. Ý tưởng quan trọng là buộc phép dẫn xuất duy trì và truy cập một lượng dữ liệu bộ nhớ đáng kể. Khi đối thủ muốn chạy nhiều phép thử cùng lúc trên CPU, GPU hoặc phần cứng chuyên dụng, họ phải trả giá cho dung lượng và băng thông bộ nhớ, hoặc chấp nhận đánh đổi thêm công việc tính toán.

```mermaid
flowchart TD
    A["Bản hash và salt bị lộ"] --> B["Đối thủ thử mật khẩu ứng viên"]
    B --> C["scrypt với N, r, p của từng bản ghi"]
    C --> D["Tính toán và sử dụng vùng bộ nhớ làm việc"]
    D --> E{"Kết quả khớp hash?"}
    E -- "Không" --> B
    E -- "Có" --> F["Tìm được mật khẩu ứng viên"]
```

**Không có nghĩa GPU không thể tính scrypt.** GPU có bộ nhớ riêng và đối thủ có thể dùng nhiều thiết bị hoặc những cách đánh đổi thời gian–bộ nhớ. Mục tiêu là tăng **chi phí kinh tế và tài nguyên** của việc thử đoán, không phải chứng minh tuyệt đối không ai đoán được mật khẩu. Một mật khẩu phổ biến có thể bị thử trúng ngay lần đầu dù scrypt đã cấu hình tốt.

## 3. Cấu trúc thuật toán scrypt ở mức khái niệm

scrypt không chỉ đơn giản lặp SHA-256 một số lần. Theo thiết kế chuẩn, scrypt sử dụng các thành phần gồm **PBKDF2-HMAC-SHA-256**, **ROMix** và **BlockMix** (với lõi **Salsa20/8** trong cấu hình chuẩn).

Luồng khái quát:

```text
                 Mật khẩu + salt
                       |
                       v
        PBKDF2-HMAC-SHA-256 (khởi tạo)
                       |
                       v
              Các khối dữ liệu B
                       |
             p nhánh xử lý ROMix
          (có sử dụng BlockMix)
                       |
                       v
                 Dữ liệu B mới
                       |
                       v
          PBKDF2-HMAC-SHA-256 (cuối)
                       |
                       v
            Derived key / hash bytes
```

Sơ đồ trên là mô tả để học ý tưởng, **không phải đặc tả đủ để tự viết scrypt**. Trong scrypt chuẩn, PBKDF2 được gọi với số vòng phù hợp với cấu trúc scrypt; chính các lần xử lý ROMix/BlockMix mới tạo ra phần yêu cầu bộ nhớ đáng kể. Vì thế không được suy luận rằng scrypt “chỉ là PBKDF2 với rất nhiều vòng”.

### ROMix và đặc tính memory-hard

ROMix tạo và sử dụng một vùng lưu trữ các trạng thái trung gian. Các bước truy cập về sau phụ thuộc vào dữ liệu đã được tính, làm cho việc bỏ bớt bộ nhớ không trở thành một tối ưu miễn phí. Đối thủ có thể cố tính lại trạng thái thay vì lưu chúng, nhưng sẽ phải trả thêm công việc tính toán — một dạng **time–memory trade-off**.

**BlockMix** là thành phần biến đổi các khối dữ liệu trong ROMix; việc dùng **Salsa20/8** ở đây không đồng nghĩa scrypt đang mã hóa mật khẩu bằng một thuật toán encryption. Kết quả scrypt là **dữ liệu dẫn xuất một chiều**, không có thao tác “giải mã hash để lấy mật khẩu gốc”.

Các thư viện được bảo trì đã xử lý cấu trúc chi tiết, kiểm tra tham số và định dạng byte. Ứng dụng nên dùng API scrypt có sẵn thay vì triển khai ROMix, BlockMix hoặc phép so sánh mật mã từ đầu.

## 4. Các tham số của scrypt: N, r và p

scrypt có ba tham số chi phí quan trọng:

| Tham số | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| **N** | *CPU/memory cost parameter*; điều khiển mức công việc và vùng nhớ chính của ROMix. | Trong scrypt chuẩn, `N` là lũy thừa của 2 lớn hơn 1. Tăng `N` thường tăng cả thời gian lẫn bộ nhớ. |
| **r** | *Block size parameter*; ảnh hưởng kích thước khối, công việc và vùng nhớ. | Tăng `r` làm vùng nhớ làm việc chính tăng gần tuyến tính khi giữ `N` cố định. |
| **p** | *Parallelization parameter*; điều khiển lượng công việc ROMix theo số nhánh. | Tăng `p` thường tăng tổng công việc; không thể luôn coi peak RAM của một lời gọi sẽ nhân đúng `p`. |

Ngoài ra:

- **Salt**: byte ngẫu nhiên riêng cho từng lần tạo hash; được lưu kèm kết quả và dùng lại khi xác minh.
- **Mật khẩu**: đầu vào cần xử lý nhất quán, thường được chuyển thành byte UTF-8 ở tầng ứng dụng.
- **`dkLen`**: độ dài khóa/giá trị dẫn xuất đầu ra; trong các API Python thường là `dklen`. Đây **không phải** work factor.

Khác với `p` của Argon2id (tham số số làn song song), `p` của scrypt tham gia cấu trúc scrypt theo cách riêng. Không quy đổi trực tiếp các tham số giữa hai thuật toán chỉ vì cùng tên.

### Ước lượng bộ nhớ chính

Với scrypt chuẩn, một xấp xỉ thường dùng cho vùng nhớ lớn chủ đạo của ROMix là:

\[
M_{\text{core}}\approx128\times N\times r\quad\text{byte}.
\]

Ví dụ lấy `N = 2^{15} = 32768`, `r = 8`:

\[
128\times32768\times8=33\,554\,432\ \text{byte}
=32\ \text{MiB}.
\]

Đây là **bộ nhớ chủ đạo**, không phải lượng RAM chính xác được cấp phát. Còn overhead, buffer, thư viện và cách tổ chức các nhánh `p`; tổng RAM cần đo trên hệ thống thực tế.

| Cấu hình minh họa | Vùng nhớ ROMix chính ước tính | Nhận xét |
| --- | ---: | --- |
| `N=2^14, r=8` | 16 MiB | Mốc minh họa để đo, không mặc nhiên là cấu hình khuyến nghị. |
| `N=2^15, r=8` | 32 MiB | Cần tính thêm RAM cho request song song. |
| `N=2^16, r=8` | 64 MiB | Thường tăng yêu cầu RAM và thời gian so với cấu hình trước. |
| `N=2^15, r=16` | 64 MiB | Tăng `r` có thể làm yêu cầu bộ nhớ chính tăng. |

Các con số là phép tính ước lượng theo công thức, **không phải kết quả benchmark và không có ý nghĩa là “cấu hình nào mạnh bao nhiêu bit”**.

### Hiểu đúng khi thay đổi p

Ở mức mô hình, scrypt tổ chức `p` khối công việc ROMix. Nếu triển khai xử lý tuần tự các khối, một vùng RAM lớn có thể được sử dụng lại, trong khi tổng số phép tính tăng. Nếu triển khai thực thi nhiều nhánh song song, peak RAM và throughput có thể khác. Vì thế cần đo **thời gian, RAM cực đại và số phép thử đồng thời** trên chính thư viện/hạ tầng sử dụng.

Không chọn `p` thật lớn để “tăng bảo mật miễn phí” và không cho dữ liệu hash tùy ý yêu cầu những giá trị `N,r,p` ngoài chính sách máy chủ.

## 5. Salt và định dạng lưu trữ của scrypt

**Salt phải ngẫu nhiên, đủ dài và riêng cho mỗi bản hash.** Ví dụ 16 byte (128 bit) sinh bằng CSPRNG là một lựa chọn phổ biến khi triển khai password KDF. Salt **không cần bí mật**, nhưng phải được lưu đúng cùng với tham số và kết quả dẫn xuất.

Một record minh họa:

```text
algorithm: scrypt-v1
N:         32768
r:         8
p:         1
dklen:     32
salt:      <base64-encoded-16-random-bytes>
digest:    <base64-encoded-32-derived-bytes>
```

`scrypt-v1` trong ví dụ là **nhãn định dạng nội bộ tự đặt**, không phải tên định dạng PHC chuẩn được bảo đảm tương thích giữa thư viện. Các đoạn `<...>` là chỗ giữ chỗ. Trong môi trường thực tế, có thể dùng định dạng của thư viện được bảo trì thay vì xây dựng format riêng; nếu phải lưu trường riêng, cần có **phiên bản schema và danh sách tham số được phép**.

Khi tạo mật khẩu mới:

1. Sinh salt ngẫu nhiên từ CSPRNG.
2. Chọn cấu hình scrypt đã được benchmark và phê duyệt.
3. Dẫn xuất hash với mật khẩu và salt.
4. Lưu **thuật toán/phiên bản, N, r, p, salt, dklen, digest** trong bản ghi.

Khi đăng nhập:

1. Tra cứu bản ghi theo định danh, trong phạm vi được phép.
2. Kiểm tra định dạng và giới hạn tham số của hash cũ.
3. Sử dụng **salt và tham số đã lưu** để tính lại giá trị dẫn xuất từ mật khẩu vừa nhập.
4. So sánh kết quả bằng phương thức chống rò rỉ thời gian như `hmac.compare_digest`, hoặc API `verify` của thư viện cao cấp.
5. Chỉ tiếp tục xác thực khi khớp, còn kiểm tra trạng thái tài khoản/MFA/phiên là các bước độc lập.

**Không tạo salt mới lúc xác minh.** Với cùng mật khẩu, một salt mới sẽ tạo giá trị dẫn xuất khác, khiến phép so sánh thất bại.

## 6. Thực hành Python bằng hashlib.scrypt

Thư viện chuẩn Python cung cấp `hashlib.scrypt` (dựa trên khả năng hỗ trợ của bản Python/OpenSSL đang dùng). Ví dụ sau minh họa cách sinh salt, lưu tham số và xác minh với giá trị đã lưu. **Đây là code giáo dục, không phải dịch vụ xác thực hoàn chỉnh**; cần được rà soát thư viện, giới hạn tài nguyên và xử lý lỗi trước khi triển khai.

Các giá trị `N=2^15, r=8, p=1` chỉ dùng để minh họa. Chúng cần được so sánh với hướng dẫn và đo tải thực tế, không được coi là tham số bắt buộc cho mọi dịch vụ.

```python
import base64
import hashlib
import hmac
import secrets

PROFILE = {"n": 2**15, "r": 8, "p": 1}
SALT_LEN = 16
DK_LEN = 32
MAXMEM = 64 * 1024 * 1024  # Giới hạn hỗ trợ của API, không thay giới hạn RAM hệ thống.


def encode_bytes(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def decode_bytes(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def hash_password(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=PROFILE["n"],
        r=PROFILE["r"],
        p=PROFILE["p"],
        dklen=DK_LEN,
        maxmem=MAXMEM,
    )
    return {
        "algorithm": "scrypt-v1",
        "n": PROFILE["n"],
        "r": PROFILE["r"],
        "p": PROFILE["p"],
        "dklen": DK_LEN,
        "salt_b64": encode_bytes(salt),
        "digest_b64": encode_bytes(derived),
    }


def verify_password(password: str, record: dict) -> bool:
    # Ví dụ này chỉ chấp nhận đúng một profile đã phê duyệt.
    # Hệ thống có hash cũ cần danh sách profile cũ được kiểm soát.
    if not isinstance(record, dict) or record.get("algorithm") != "scrypt-v1":
        return False
    for field in ("n", "r", "p", "dklen"):
        if type(record.get(field)) is not int:
            return False
    if (
        record["n"] != PROFILE["n"]
        or record["r"] != PROFILE["r"]
        or record["p"] != PROFILE["p"]
        or record["dklen"] != DK_LEN
    ):
        return False

    try:
        salt = decode_bytes(record["salt_b64"])
        expected = decode_bytes(record["digest_b64"])
        if len(salt) != SALT_LEN or len(expected) != DK_LEN:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,  # Salt cũ từ bản ghi, KHÔNG sinh mới.
            n=record["n"],
            r=record["r"],
            p=record["p"],
            dklen=record["dklen"],
            maxmem=MAXMEM,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, MemoryError):
        # Trong hệ thống thực tế, phân biệt lỗi dữ liệu và lỗi tài nguyên
        # trong log nội bộ, không ghi password hoặc digest vào log.
        return False


demo_record = hash_password("example-only-do-not-use")
assert verify_password("example-only-do-not-use", demo_record)
assert not verify_password("wrong-password", demo_record)
```

Các điểm quan trọng:

- `secrets.token_bytes(16)` dùng CSPRNG; không lấy timestamp, username hay `random.random()` làm salt.
- `hashlib.scrypt` tính đầu ra byte, không tạo chuỗi record tự mô tả; **ứng dụng phải lưu metadata** nếu sử dụng API này.
- `maxmem` là giới hạn hỗ trợ trong API để tránh yêu cầu tài nguyên vượt mức, **không thay thế** giám sát RSS, giới hạn tiến trình, số worker hoặc rate limit.
- So sánh bằng `hmac.compare_digest` đối với hai dãy byte đã được kiểm tra độ dài.
- Ví dụ chỉ hỗ trợ **một** cấu hình có sẵn, tránh nhận `N,r,p` tùy ý. Hệ thống thực tế có thể dùng danh sách profile cũ đã phê duyệt và một cấu hình hiện hành cho hash mới.
- Trong hệ thống đăng nhập thực, lỗi bản ghi hoặc hết tài nguyên đều phải **không cấp quyền**, nhưng cần được phân loại riêng trong quan sát nội bộ thay vì luôn ghi thành “người dùng nhập sai”.

Trong môi trường thực tế, việc chấp nhận hash cũ thường cần cơ chế kiểm tra version và danh sách tham số hợp lệ, không nên khóa cứng mọi bản ghi cũ theo cấu hình hiện tại như hàm ví dụ. Có thể dùng thư viện cấp cao cung cấp định dạng và API `verify` nếu nền tảng hỗ trợ.

### Vì sao phải xác minh với salt cũ?

```text
ĐÚNG:
  stored_record -> lấy salt cũ, N/r/p cũ
  candidate     -> scrypt(candidate, salt cũ, N/r/p cũ)
  so sánh an toàn với digest đã lưu

SAI:
  candidate     -> sinh salt ngẫu nhiên mới
  tạo record mới rồi so cả chuỗi với record cũ
```

Hai record của **cùng một mật khẩu** được tạo độc lập với salt mới thường khác nhau; đó là hành vi bình thường, không phải lỗi thuật toán.

## 7. Chọn tham số: bảo mật ngoại tuyến và tải đăng nhập

Chi phí scrypt phải đủ lớn để khiến đối thủ trả thêm giá khi thử đoán ngoại tuyến, nhưng vẫn chấp nhận được đối với lượt xác minh hợp lệ. Không thể suy ra ngưỡng tối ưu chỉ từ một con số trên laptop.

Một quy trình thực tế:

1. **Chọn thư viện và profile khởi đầu** dựa trên tài liệu hiện hành, yêu cầu tương thích và ngân sách tài nguyên. Ghi rõ phiên bản thư viện, hệ điều hành và phần cứng.
2. **Benchmark nhiều mức `N,r,p`** trên hệ thống giống production, trước hết theo từng request rồi theo tải đồng thời.
3. Đo thời gian trung vị và p95/p99, số phép xác minh/giây, CPU, **RAM cực đại**, băng thông bộ nhớ và độ sâu hàng đợi.
4. **Giới hạn tài nguyên**: số phép KDF đang chạy cùng lúc, timeout, hàng đợi và áp dụng rate limit; không cho hash lỗi kích hoạt cấu hình quá nặng.
5. Chọn cấu hình thỏa mục tiêu vận hành mà vẫn tăng giá của mỗi phép thử ngoại tuyến; ghi nhận ngày đánh giá lại và chiến lược nâng cấp hash.

Ví dụ, nếu vùng nhớ ROMix chính ở một profile là **32 MiB**, khi có 64 phép scrypt đang chạy đồng thời, phép nhân đơn giản cho ra:

\[
64\times32\text{ MiB}=2048\text{ MiB}=2\text{ GiB}.
\]

Con số này **chưa tính overhead**. Nếu instance chỉ có 2 GiB RAM, không thể dành toàn bộ RAM cho scrypt mà bỏ qua ứng dụng, DB client, bộ đệm và hệ điều hành. Có thể cần giới hạn phép xác minh đồng thời xuống mức thấp hơn, dùng hàng đợi có giới hạn hoặc tăng tài nguyên.

### Benchmark minh họa, không phải kết quả đo

```python
from statistics import median
from time import perf_counter
import hashlib
import secrets

password = secrets.token_bytes(24)
salt = secrets.token_bytes(16)

for n in (2**14, 2**15):
    durations_ms = []
    for _ in range(8):
        t0 = perf_counter()
        hashlib.scrypt(
            password, salt=salt, n=n, r=8, p=1,
            dklen=32, maxmem=64 * 1024 * 1024,
        )
        durations_ms.append(1000 * (perf_counter() - t0))
    print(n, "median_verify_cost_ms:", round(median(durations_ms), 1))
```

Đoạn mã chỉ minh họa cách thu mẫu **độ trễ tính scrypt đơn lẻ** trên dữ liệu giả; nó không đo bộ nhớ thực tế, tải đồng thời hoặc giới hạn tốc độ của đối thủ. Để benchmark production, cần phép đo thêm RAM resident/native của tiến trình, số worker, giới hạn OpenSSL, khởi động/warm-up, tình huống request xấu và các percentile theo tải thực tế. Không chạy bài thử tải cao trên hệ thống đang phục vụ người dùng.

## 8. scrypt so với Argon2id, bcrypt và PBKDF2

| Thuật toán | Điểm mạnh liên quan password hashing | Tham số chi phí chính | Giới hạn cần chú ý |
| --- | --- | --- | --- |
| **scrypt** | Memory-hard; có thể tăng yêu cầu bộ nhớ và công việc của mỗi phép thử. | `N,r,p` | Cần quản lý bộ nhớ và giới hạn tài nguyên; API thấp thường cần tự lưu metadata. |
| **Argon2id** | Memory-hard, có các tham số bộ nhớ, thời gian và mức song song; thường được ưu tiên cho hệ thống mới. | `m,t,p` | Cần benchmark trên môi trường thật và dùng đúng verifier/định dạng. |
| **bcrypt** | Được triển khai rộng, có work factor tăng chi phí tính toán. | `cost` | Nhiều triển khai có giới hạn 72 byte đầu vào; không có memory cost lớn như scrypt. |
| **PBKDF2-HMAC** | Chuẩn hóa và phổ biến trong nhiều môi trường tương thích/tuân thủ. | `iterations` và PRF | Chủ yếu tăng chi phí tính toán, không memory-hard như scrypt/Argon2id. |
| **SHA-256 đơn lẻ** | Nhanh và phù hợp cho kiểm tra toàn vẹn dữ liệu. | Không có work factor dành cho mật khẩu | **Không thích hợp** để lưu mật khẩu, kể cả chỉ thêm salt. |

Một lời gọi PBKDF2 có hàng trăm nghìn vòng và một lời gọi scrypt với `N=32768` là hai phép tính khác cấu trúc; không thể so mức chống đoán bằng cách so các con số thô. Tương tự, `p` của scrypt và `p` của Argon2id có ý nghĩa triển khai khác nhau.

scrypt vẫn là một KDF được dùng trong các hệ thống hiện có; lựa chọn chuyển sang Argon2id hay tiếp tục dùng scrypt cần cân nhắc triển khai, mức độ được duy trì của thư viện, kiểm thử tương thích và cách nâng cấp bản hash của người dùng.

## 9. scrypt không thay thế các lớp bảo vệ khác

### Salt, pepper và KDF

- **Salt** ngẫu nhiên, riêng cho từng bản hash và được lưu cùng hash, làm giảm khả năng tận dụng chung phép tính giữa nhiều tài khoản.
- **scrypt** làm các phép thử với từng salt trở nên tốn thời gian và bộ nhớ hơn.
- **Pepper** nếu có là bí mật bổ sung được quản lý **tách khỏi** cơ sở dữ liệu hash, theo một thiết kế mật mã đã được đánh giá; không thể thay thế salt hay scrypt.

Không tự trộn pepper vào salt theo cách không có đặc tả hoặc khả năng xoay vòng. Một thiết kế pepper thiếu kế hoạch quản lý khóa có thể khiến toàn bộ tài khoản không còn xác minh được khi khóa bị mất.

### Bảo vệ đường đăng nhập trực tuyến

scrypt được tính ngay cả khi mật khẩu sai. Vì thế một lượng lớn yêu cầu đăng nhập có thể tiêu tốn CPU/RAM của máy chủ:

- Bật **rate limit đa tín hiệu** và kiểm soát tốc độ theo tài khoản/nguồn yêu cầu, không chỉ IP.
- Giới hạn **số phép KDF đồng thời**, kích thước hàng đợi và cấu hình tối đa được phép đọc từ hash.
- Xử lý tài khoản không tồn tại bằng thông báo chung; nếu dùng dummy KDF để giảm khác biệt thời gian, phải tính cả chi phí tài nguyên của bước đó.
- Bảo vệ mọi request bằng TLS, không đưa mật khẩu vào URL, log, analytics, trace hoặc lỗi trả cho người dùng.
- Dùng **MFA**, quản lý phiên và kiểm soát bất thường khi phù hợp; mật khẩu đúng chưa nhất thiết đủ để cấp quyền truy cập.

**Rate limit không ngăn dò đoán ngoại tuyến** trên hash bị đánh cắp; ngược lại, work factor không thay thế các lớp chống bot và bảo vệ phiên của endpoint đăng nhập.

## 10. Nâng cấp tham số hoặc di chuyển thuật toán

Khả năng chỉnh `N,r,p` tạo ra yêu cầu quan trọng: **mỗi bản ghi phải biết cấu hình đã dùng khi tạo nó**. Khi tăng cost cho hash mới, không được giả định tất cả hash cũ tự nhiên có cost mới.

```mermaid
flowchart TD
    A["Người dùng gửi mật khẩu qua TLS"] --> B["Lấy record gồm salt và tham số scrypt cũ"]
    B --> C["Kiểm tra schema và profile cũ được phép"]
    C --> D["Dẫn xuất scrypt với salt, N/r/p cũ"]
    D --> E{"Digest khớp?"}
    E -- "Không" --> F["Từ chối xác thực, lỗi chung và ghi nhận nội bộ"]
    E -- "Có" --> G{"Cần nâng cấp profile hoặc thuật toán?"}
    G -- "Không" --> J["Kiểm tra trạng thái tài khoản, MFA"]
    G -- "Có" --> H["Tạo hash mới với salt mới và cấu hình hiện hành"]
    H --> I["Cập nhật có điều kiện theo bản ghi cũ"]
    I --> J
    J --> K["Cấp phiên chỉ sau khi đủ điều kiện"]
```

Sau khi xác minh thành công bằng scrypt với profile cũ, ứng dụng có thể tạo hash mới bằng scrypt với profile mới hoặc bằng Argon2id. **Không thể trực tiếp chuyển đổi một hash scrypt thành Argon2id hash của mật khẩu gốc nếu không biết mật khẩu**. Nếu tài khoản không đăng nhập trong thời gian dài hoặc hash cũ không thể xác minh an toàn, cần có quy trình đặt lại mật khẩu.

Để tránh ghi đè mật khẩu mới khi hai request cùng cập nhật, dùng phương thức cập nhật **có điều kiện** trên phiên bản record hoặc hash cũ. Quy tắc cập nhật phải xét cả thay đổi mật khẩu đồng thời và trạng thái tài khoản; chỉ rehash thành công không có nghĩa đã vượt qua yêu cầu MFA.

## 11. Các lỗi thường gặp khi triển khai scrypt

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Dùng scrypt nhưng mọi tài khoản có cùng salt. | Có thể nhận ra các hash giống nhau và tận dụng phép tính giữa các record. | Sinh salt riêng từ CSPRNG mỗi lần tạo hash. |
| Tạo salt mới khi verify. | Mật khẩu đúng không tạo digest khớp với bản ghi cũ. | Dùng salt đã lưu trong record. |
| Chỉ lưu digest, không lưu `N,r,p` và salt. | Không thể xác minh chính xác sau thay đổi cấu hình. | Lưu đủ metadata, định dạng có phiên bản. |
| Cho record tùy ý chỉ định `N` cực lớn. | Có thể làm hết RAM/CPU hoặc gây DoS. | Kiểm tra profile được phê duyệt, giới hạn bộ nhớ và số verify đồng thời. |
| Nghĩ `p=4` luôn làm RAM gấp bốn. | Hiểu nhầm giữa số nhánh công việc và bộ nhớ của từng triển khai. | Tính vùng nhớ chính, rồi đo peak RAM thực tế. |
| Nghĩ `N=2^15` mạnh hơn Argon2id `t=3` vì số lớn hơn. | So sánh tham số khác đơn vị/cơ chế. | Dựa vào mô hình đe dọa và đo thực tế cho từng KDF. |
| Coi salt 128 bit là cộng 128 bit cho entropy mật khẩu. | Mật khẩu yếu vẫn có thể bị thử trúng sớm. | Đánh giá mật khẩu khó đoán và chi phí phép thử riêng biệt. |
| Tự viết ROMix/BlockMix để tối ưu. | Tăng nguy cơ sai thuật toán, lỗi bảo mật và không tương thích. | Dùng triển khai được duy trì, có kiểm thử/đánh giá. |
| Tăng `N` không kiểm tra tải đồng thời. | Xác minh chậm, OOM hoặc mất khả năng phục vụ. | Benchmark latency, throughput và RAM theo nhiều mức đồng thời. |
| Chỉ dựa vào scrypt để chống chiếm tài khoản. | Không ngăn credential stuffing và lộ phiên. | Kết hợp MFA, rate limit, giám sát và quản lý phiên. |

## 12. Tình huống thực hành

**Tình huống A — Hai bản hash khác nhau dù mật khẩu giống nhau.** Một người đổi mật khẩu thành đúng chuỗi đang dùng, ứng dụng tạo record scrypt mới và nhận digest khác record cũ.

*Giải thích:* Mỗi lần hash có salt mới. Hai digest khác nhau là điều mong đợi; hệ thống xác minh bằng salt đúng của từng record, không dựa vào việc so sánh hai chuỗi hash.

**Tình huống B — RAM tăng đột biến khi đăng nhập cao điểm.** Một instance chạy 80 lần scrypt đồng thời ở cấu hình có vùng nhớ ROMix chính khoảng 32 MiB mỗi phép.

*Giải thích:* Riêng vùng nhớ chủ đạo ước tính `80 × 32 MiB = 2.560 MiB = 2,5 GiB`, chưa tính overhead. Cần giảm số phép KDF thực sự chạy đồng thời, đo peak RAM và thiết lập hàng đợi/backpressure, rate limit, scale theo tải.

**Tình huống C — Định tăng N cho mọi tài khoản bằng cách thay cấu hình ứng dụng.** Sau khi thay `N`, code mới tính lại scrypt bằng tham số mới rồi so với digest lưu cũ.

*Giải thích:* Hash cũ phải được xác minh bằng `N,r,p` đã dùng khi tạo. Sau khi mật khẩu đúng, mới tạo hash mới với salt và profile hiện hành, cập nhật có điều kiện.

**Tình huống D — Đối thủ có bảng hash và danh sách mật khẩu phổ biến.** Hệ thống dùng scrypt có salt riêng và cost phù hợp, nhưng người dùng đặt mật khẩu `123456`.

*Giải thích:* Salt buộc đối thủ tính cho từng bản ghi và scrypt làm mỗi phép thử tốn tài nguyên. Nhưng mật khẩu rất phổ biến vẫn có thể nằm ngay trong những ứng viên đầu tiên. Cần chính sách mật khẩu mạnh, phát hiện mật khẩu đã lộ, MFA và kế hoạch ứng phó rò rỉ.

### Checklist trước khi đưa scrypt vào production

- [ ] Hiểu vì sao password KDF memory-hard khác SHA-256 thông thường và khác mã hóa hai chiều.
- [ ] Dùng thư viện scrypt được bảo trì; không tự triển khai ROMix, BlockMix.
- [ ] Tạo salt riêng bằng CSPRNG cho từng bản hash, thường chọn 16 byte hoặc theo yêu cầu thư viện.
- [ ] Lưu thuật toán/phiên bản, `N,r,p`, salt, `dklen` và digest trong record được định nghĩa rõ.
- [ ] Xác minh bằng tham số và salt đã lưu, so sánh digest bằng API an toàn.
- [ ] Dùng whitelist profile được phê duyệt, giới hạn cost, bộ nhớ, kích thước đầu vào, số phép KDF đồng thời.
- [ ] Benchmark độ trễ, peak RAM, thông lượng và tải đồng thời trên hạ tầng đại diện.
- [ ] Có quy trình nâng cấp hash sau đăng nhập thành công và cập nhật record có điều kiện.
- [ ] Bảo vệ bảng hash, backup và secrets; không log mật khẩu, pepper hoặc digest đầy đủ.
- [ ] Kết hợp rate limit, MFA, giám sát bất thường và chính sách phiên an toàn.

## 13. Ghi nhớ

**scrypt là password KDF memory-hard**, được thiết kế để tăng chi phí thử đoán mật khẩu bằng cả công việc tính toán lẫn yêu cầu bộ nhớ. Các tham số `N,r,p` phải được chọn theo mô hình tấn công, khả năng vận hành và benchmark thực tế. Salt ngẫu nhiên riêng làm các bản hash độc lập; scrypt khiến mỗi phép thử theo salt ấy tốn kém hơn.

Khi triển khai, hãy **lưu đầy đủ metadata**, xác minh bằng salt/cost cũ và chỉ rehash với salt mới sau khi mật khẩu được xác minh đúng. Bảo vệ đăng nhập bằng rate limit, MFA, quản lý phiên và kiểm soát tài nguyên vì cùng chi phí KDF tác động tới cả đối thủ lẫn máy chủ hợp lệ.

### Tài liệu tham khảo

- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — định nghĩa chuẩn, PBKDF2, ROMix, BlockMix và tham số `N,r,p`.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — thực hành chọn Argon2id, scrypt, bcrypt, PBKDF2, salt và hiệu chỉnh work factor.
- Python, [`hashlib.scrypt` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt) — API và tham số của thư viện chuẩn.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — các nguyên tắc lưu và xác minh bí mật xác thực.
