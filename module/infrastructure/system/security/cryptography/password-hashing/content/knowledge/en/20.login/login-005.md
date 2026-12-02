# Độ trễ phản hồi khi đăng nhập: cân bằng hiệu năng và an toàn xác minh mật khẩu

Khi người dùng nhấn **Đăng nhập**, họ quan tâm hệ thống phản hồi nhanh, ổn định và cho biết bước tiếp theo. Nhưng ở phía máy chủ, một yêu cầu có thể phải tra cứu tài khoản, tính toán password hash với **Argon2id**, bcrypt, scrypt hoặc PBKDF2, kiểm tra chính sách, chuyển sang MFA và tạo phiên. Những công việc này tiêu tốn tài nguyên có chủ đích: **password hashing phải đủ tốn kém để làm chậm thử đoán ngoại tuyến nếu hash bị lấy cắp**.

Vì vậy, tối ưu độ trễ không phải đơn giản là “làm hash nhanh hơn”. Nếu thay Argon2id bằng SHA-256 hoặc tự giảm tham số chi phí để đăng nhập nhanh, hệ thống có thể đánh đổi bảo mật lấy vài mili giây. Ở chiều ngược lại, đặt chi phí quá cao mà không giới hạn số phép xác minh đồng thời có thể khiến API chậm, hết RAM và dễ bị từ chối dịch vụ.

Độ trễ còn là một **kênh rò rỉ thông tin**. Chẳng hạn, nếu địa chỉ email không tồn tại được trả lời trong 5 ms nhưng email có thật phải chạy một phép hash trong 150 ms, kẻ tấn công có thể suy đoán danh sách tài khoản hợp lệ dù thông báo lỗi giống nhau.

Mục tiêu của bài học là **đo, phân tích và điều chỉnh độ trễ phản hồi đăng nhập** mà vẫn tôn trọng mô hình bảo vệ mật khẩu: salt riêng, password hashing chuyên dụng, chi phí phù hợp, chống liệt kê tài khoản, điều tiết lưu lượng, nâng cấp hash và bảo vệ phiên.

## 1. Hai câu hỏi phải giải quyết cùng lúc

Một hệ thống đăng nhập cần đáp ứng hai nhóm yêu cầu không hoàn toàn trùng nhau:

| Góc nhìn | Câu hỏi chính | Ví dụ tiêu chí |
| --- | --- | --- |
| **Trải nghiệm và vận hành** | Người dùng chờ bao lâu? Hệ thống có phục vụ được lúc cao điểm không? | p50/p95/p99, throughput, tỷ lệ timeout, CPU/RAM, hàng đợi |
| **An toàn khi hash bị lộ** | Một đối thủ có bản dump CSDL thử đoán ngoại tuyến tốn bao nhiêu tài nguyên? | Thuật toán password hashing, memory/time cost, salt riêng, độ khó đoán mật khẩu |
| **An toàn trước quan sát phản hồi** | Kẻ tấn công có thể suy ra tài khoản tồn tại hoặc trạng thái tài khoản từ timing hay không? | So sánh đường sai mật khẩu/tài khoản không tồn tại, metadata HTTP, thử nghiệm nhiều mẫu |
| **Chống lạm dụng trực tuyến** | Có thể ép máy chủ chạy vô hạn phép hash đắt đỏ không? | Rate limiting, giới hạn tác vụ đồng thời, hàng đợi hữu hạn, xử lý quá tải |

Tốc độ xử lý một mật khẩu ứng viên trên máy chủ **không trực tiếp bằng** tốc độ thử đoán của đối thủ có GPU hoặc phần cứng chuyên dụng. Benchmark máy chủ chủ yếu cho biết **ngân sách vận hành**, còn quyết định chi phí phải bổ sung đánh giá mô hình tấn công ngoại tuyến và yêu cầu bảo mật của tổ chức.

Đối với dịch vụ mới có thư viện phù hợp, **Argon2id thường là lựa chọn ưu tiên** vì cho phép điều chỉnh cả bộ nhớ và thời gian. scrypt cũng thuộc nhóm memory-hard; bcrypt và PBKDF2 được dùng trong nhiều hệ thống, đặc biệt khi có ràng buộc tương thích hoặc chuẩn triển khai. Không thay một thuật toán chuyên dụng bằng hash nhanh chỉ để giảm độ trễ.

## 2. Phân rã độ trễ end-to-end của một lượt đăng nhập

Từ thiết bị người dùng đến thông báo kết quả, độ trễ có thể gồm:

1. **Truyền yêu cầu:** kết nối, TLS, proxy, load balancer, mạng của người dùng.
2. **Kiểm tra đầu vào và điều tiết:** định dạng request, giới hạn byte, rate limiting và chống abuse.
3. **Chờ tài nguyên:** chờ worker, thread pool, slot chạy KDF hoặc hàng đợi ứng dụng.
4. **Tra cứu dữ liệu:** đọc tài khoản, metadata password verifier, trạng thái được phép đăng nhập.
5. **Xác minh mật khẩu:** chạy KDF theo thuật toán/salt/chi phí của bản ghi và so khớp.
6. **Bước sau mật khẩu:** đánh giá chính sách đăng nhập, MFA/risk engine, rehash khi cần.
7. **Tạo trạng thái xác thực:** nếu đủ điều kiện, tạo phiên hoặc thử thách MFA với quyền hạn phù hợp.
8. **Trả phản hồi:** serialization, proxy, mạng và render giao diện.

Có thể mô tả gần đúng cho từng yêu cầu:

\[
T_{\text{end-to-end}}
\approx T_{\text{network}}
+ T_{\text{queue}}
+ T_{\text{lookup}}
+ T_{\text{KDF}}
+ T_{\text{policy}}
+ T_{\text{session}}
+ T_{\text{response}}.
\]

Các giai đoạn thực tế có thể chồng lấp, và cách đo client/server không hoàn toàn giống nhau. Công thức nhằm **chỉ nơi cần gắn metric**, không phải một công thức dự đoán chính xác cho mọi kiến trúc.

### Ví dụ một yêu cầu giả định

| Thành phần | Thời gian minh họa |
| --- | ---: |
| Mạng vào/ra và proxy | 35 ms |
| Chờ slot xác minh | 40 ms |
| Tra cứu tài khoản | 12 ms |
| Argon2id verify | 145 ms |
| Chính sách sau xác minh | 6 ms |
| Tạo phiên/trạng thái MFA và trả kết quả | 12 ms |
| **Tổng của yêu cầu này** | **250 ms** |

**Các số trên là ví dụ giả định, không phải benchmark hay mức SLO được khuyến nghị.** Không lấy p95 của từng giai đoạn rồi cộng thành p95 của toàn API: percentile của tổng phân phối **không bằng** tổng percentile của từng thành phần. Hãy đo trực tiếp thời gian end-to-end và sử dụng trace để giải thích các phần cấu thành.

```mermaid
flowchart TD
    A[Client gửi thông tin đăng nhập] --> B[Proxy / TLS / rate limiting]
    B --> C[Hàng đợi có giới hạn]
    C --> D[Tra cứu tài khoản và password verifier]
    D --> E[Argon2id / scrypt / bcrypt / PBKDF2 verify]
    E --> F{Mật khẩu và chính sách hợp lệ?}
    F -->|Không| G[Phản hồi xác thực chung]
    F -->|Có| H{Cần MFA?}
    H -->|Có| I[Trả thử thách MFA quyền hạn hạn chế]
    H -->|Không| J[Tạo phiên hợp lệ]
    K[Metrics: queue, DB, KDF, policy, response] -. Quan sát .-> C
    K -. Quan sát .-> D
    K -. Quan sát .-> E
```

**Không gộp độ trễ nhập MFA của người dùng vào thời gian chạy KDF.** Có thể có chỉ số tổng cho toàn hành trình đăng nhập, nhưng để hiệu chỉnh password hashing cần đo riêng mỗi thao tác máy chủ.

## 3. Hiểu p50, p95, p99 và tỷ lệ lỗi

Thời gian trung bình không đủ để đánh giá trải nghiệm, vì vài yêu cầu rất chậm có thể bị che khuất:

- **p50 (median):** khoảng 50% mẫu có thời gian nhỏ hơn hoặc bằng giá trị này, theo phương pháp percentile đã chọn.
- **p95:** khoảng 95% mẫu có thời gian nhỏ hơn hoặc bằng giá trị này.
- **p99:** khoảng 99% mẫu có thời gian nhỏ hơn hoặc bằng giá trị này.
- **Throughput:** số lượt yêu cầu được xử lý theo thời gian; cần phân biệt tổng request với số phép KDF thực thi.
- **Tỷ lệ lỗi:** timeout, 429 do giới hạn lưu lượng, 503 do quá tải hoặc hạ tầng, lỗi thư viện/hệ thống.

Nếu một API có p50 tốt nhưng p99 tăng đột biến khi nhiều người đăng nhập cùng lúc, nguyên nhân có thể là **hàng đợi, CPU throttling, thiếu bộ nhớ, CSDL chậm, rehash hoặc MFA downstream**, chứ không chỉ bản thân thuật toán Argon2id.

### Cần chia metric theo đường xử lý nhưng không lộ dữ liệu

| Metric | Vì sao cần | Lưu ý |
| --- | --- | --- |
| `login_request_duration_ms` | Đo toàn API từ lúc nhận đến khi trả phản hồi | Quan sát p50/p95/p99 theo môi trường và phiên bản |
| `account_lookup_duration_ms` | Tìm chậm do CSDL/cache/index | Không đưa email hoặc username thành nhãn metric |
| `password_verify_duration_ms` | Đo chi phí KDF theo loại hash/nhóm cost | Nhóm nhãn có cardinality thấp, không chứa chuỗi hash |
| `password_rehash_duration_ms` | Đo phần chi phí tăng thêm khi nâng hash | Tách verify cũ và hash mới |
| `kdf_queue_wait_ms` | Tìm độ trễ do chờ slot chạy KDF | Tránh nhầm queue wait với compute time |
| `active_kdf_operations` | Tính nhu cầu RAM và CPU tức thời | Theo dõi theo worker/pod và toàn service |
| `login_429_rate` / `login_503_rate` | Phát hiện rate limiting hay quá tải | Không coi mọi 429 là sai mật khẩu |
| `password_hash_upgrade_count` | Theo dõi tốc độ migration | Ghi phiên bản thuật toán/cost, không ghi bí mật |

Các metric và log không được chứa mật khẩu bản rõ, mật khẩu đã chuẩn hóa, salt, pepper, toàn bộ verifier, token phiên hoặc request body. Nếu cần quan sát tài khoản riêng trong điều tra, dùng cơ chế audit được phân quyền và giới hạn lưu giữ; không biến email thành nhãn metric có cardinality rất cao.

## 4. Tại sao work factor có thể làm API đăng nhập chậm?

Với password hashing, **chi phí tính toán là tính năng bảo mật**, không phải bug cần loại bỏ. Ví dụ, Argon2id có các tham số:

| Tham số | Ý nghĩa | Ảnh hưởng vận hành |
| --- | --- | --- |
| `m` / `memory_cost` | Bộ nhớ theo **KiB** | RAM mỗi phép verify và cạnh tranh bộ nhớ khi tải tăng |
| `t` / `time_cost` | Số lượt xử lý | Tăng công việc cho mỗi phép hash/verify |
| `p` / `parallelism` | Số lane song song bên trong một phép hash | Tác động đến CPU và độ trễ tùy hạ tầng; **khác** số request đồng thời |

Ví dụ cấu hình `m=65536,t=3,p=1` dùng **64 MiB** bộ nhớ theo tham số Argon2 cho mỗi phép tính, không có nghĩa ba giây hay một request duy nhất. Độ trễ cần được đo trên CPU, RAM và quota thật; không coi các tham số trên là mức tối ưu cho mọi hệ thống.

**scrypt** điều chỉnh bằng `N/r/p` và vùng ROMix cốt lõi thường được ước lượng gần `128 × N × r` byte cho một nhánh. **bcrypt** chủ yếu tăng CPU theo cost và có giới hạn đầu vào thường gặp **72 byte**. **PBKDF2** tăng số vòng lặp HMAC, chủ yếu tăng chi phí CPU và không có nút điều chỉnh memory-hard tương đương. Vì vậy, không so sánh trực tiếp `t=3` của Argon2id với `cost=12` của bcrypt hay số vòng lặp PBKDF2.

### Khi nào tăng cost, khi nào tối ưu hạ tầng?

- Nếu hệ thống còn nhiều ngân sách CPU/RAM và p95/p99 ổn định, có thể **thử cấu hình bảo vệ mạnh hơn** rồi benchmark lại.
- Nếu p99 cao do **queue wait**, ưu tiên kiểm soát concurrency, tăng năng lực đã đo hoặc sửa nút nghẽn; không lập tức giảm tham số KDF.
- Nếu quá tải chủ yếu do rehash đồng loạt sau triển khai, điều chỉnh kế hoạch rollout và ngân sách migration.
- Nếu người dùng đặt mật khẩu rất phổ biến, tăng cost có lợi nhưng **không thay thế** kiểm tra mật khẩu bị lộ, mật khẩu mạnh hoặc MFA.

Một cấu hình phù hợp cần thỏa **mô hình đe dọa và giới hạn vận hành** cùng lúc. Không dùng SHA-256 một lần để lưu mật khẩu chỉ vì một phép SHA-256 có độ trễ rất thấp.

## 5. Benchmark riêng KDF trước khi đo cả API

Để hiểu tác động của work factor, hãy đo thao tác hash/verify trong môi trường thử nghiệm có tài nguyên tương đương production:

1. Ghi rõ CPU, số vCPU/CPU quota, memory limit, hệ điều hành, phiên bản thư viện và cấu hình chạy worker.
2. Dùng **mật khẩu giả lập**; tuyệt đối không lấy mật khẩu người dùng từ log hoặc bản dump.
3. Tạo verifier một lần, warm up, sau đó đo nhiều lần `verify` đúng và sai với cùng cấu hình.
4. Đo riêng `hash` khi đăng ký hoặc tạo lại verifier; nó có thể sinh salt mới và mất tài nguyên tương đương hoặc khác với verify tùy thư viện.
5. Thu nhiều mẫu để tính percentile, thử các cấu hình chi phí tăng dần, không chỉ đo một lần tại laptop.
6. Dùng công cụ hệ điều hành/container để đo **peak RSS, CPU throttling và memory pressure**; bộ nhớ native của Argon2id có thể không hiện đầy đủ trong công cụ theo dõi cấp Python.
7. Load test có giới hạn số yêu cầu đồng thời để thấy hiệu ứng cạnh tranh bộ nhớ/CPU và thời gian chờ.

### Ví dụ Python: đo thời gian verify bằng `argon2-cffi`

Đoạn mã dưới đây **chỉ đo KDF cô lập**, không đo HTTP, CSDL hoặc tải nhiều người. Các giá trị tham số là ví dụ để benchmark, **không phải một khuyến nghị triển khai chung**.

```python
import math
import secrets
import statistics
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


def percentile_nearest_rank(values: list[float], pct: int) -> float:
    if not values or not 0 < pct <= 100:
        raise ValueError("Invalid percentile")
    ordered = sorted(values)
    position = math.ceil(pct * len(ordered) / 100) - 1
    return ordered[position]


def benchmark_verify(
    memory_kib: int = 65536,
    passes: int = 3,
    parallelism: int = 1,
    samples: int = 30,
) -> dict:
    hasher = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_kib,
        time_cost=passes,
        parallelism=parallelism,
    )
    password = secrets.token_urlsafe(24)
    stored_hash = hasher.hash(password)

    for _ in range(3):
        assert hasher.verify(stored_hash, password)  # Warm-up

    times_ms = []
    for _ in range(samples):
        start = time.perf_counter_ns()
        assert hasher.verify(stored_hash, password)
        times_ms.append(
            (time.perf_counter_ns() - start) / 1_000_000
        )

    # Nhánh mật khẩu sai cần thử riêng, không tính như lỗi hạ tầng.
    try:
        hasher.verify(stored_hash, "wrong:" + password)
    except VerifyMismatchError:
        pass
    else:
        raise AssertionError("Wrong password unexpectedly matched")

    return {
        "m_kib": memory_kib,
        "t": passes,
        "p": parallelism,
        "samples": samples,
        "mean_ms": round(statistics.mean(times_ms), 2),
        "p50_ms": round(percentile_nearest_rank(times_ms, 50), 2),
        "p95_ms": round(percentile_nearest_rank(times_ms, 95), 2),
        "p99_ms": round(percentile_nearest_rank(times_ms, 99), 2),
    }


if __name__ == "__main__":
    print(benchmark_verify())
```

**Đọc đúng kết quả:** với 30 mẫu, p99 theo nearest-rank gần như là mẫu lớn nhất; không đủ để khẳng định p99 ở production. Kết quả trên máy nhàn rỗi không phản ánh tốc độ khi hàng trăm request cạnh tranh CPU/RAM. Nên đo cả **đường sai mật khẩu** nhiều mẫu nếu cần đánh giá timing, đồng thời kiểm thử toàn API với tài khoản vắng mặt và các định dạng hash cũ.

## 6. Độ trễ có thể tiết lộ sự tồn tại tài khoản

Giả sử dịch vụ có hai nhánh:

```text
Tài khoản không có:      DB lookup -> trả "Sai thông tin"      (~5 ms)
Tài khoản có, sai mật khẩu:
                        DB lookup -> Argon2id verify -> lỗi    (~150 ms)
```

Dù cả hai trường hợp đều hiển thị **“Thông tin đăng nhập không đúng”**, đối thủ có thể lặp lại yêu cầu và phân tích phân phối thời gian để suy đoán tài khoản có tồn tại.

Đây là **timing side channel**. Hậu quả là *account enumeration*, có thể được dùng tiếp cho credential stuffing hoặc lừa đảo nhắm mục tiêu.

### Bảo vệ không chỉ nằm ở câu chữ

Với tài khoản vắng mặt và mật khẩu sai, cần xem xét **tổng thể hành vi bên ngoài**:

- HTTP status và JSON body giống nhau nếu chính sách cần che giấu sự khác biệt.
- Không tạo cookie, header, challenge hoặc mã lỗi riêng chỉ cho tài khoản có thật.
- Không để một nhánh trả ngay còn nhánh kia luôn thực hiện KDF đắt đỏ.
- Không để rate limiting, CAPTCHA, quên mật khẩu hoặc email thông báo vô tình chỉ kích hoạt với tài khoản có thật theo cách bên ngoài quan sát được.
- Kiểm thử trên nhiều mẫu, nhiều mức tải, không kết luận từ một phép đo.

**Không thể cam kết thời gian mạng luôn bằng nhau tuyệt đối.** CSDL, cache, scheduler, phiên bản hash và hạ tầng phân tán đều gây dao động. Mục tiêu là giảm khác biệt có thể khai thác và có các lớp giảm thiểu bổ sung.

## 7. Dummy verifier: làm đường không có tài khoản tương đương hơn

Một kỹ thuật thường dùng là **dummy password verifier**: chuỗi hash hợp lệ của một mật khẩu ngẫu nhiên do dịch vụ chuẩn bị trước, dùng khi không tìm thấy tài khoản.

```mermaid
flowchart TD
    A[Nhận định danh và mật khẩu] --> B[Kiểm tra đầu vào và rate limit]
    B --> C[Tra cứu account]
    C --> D{Có account?}
    D -->|Có| E[Chọn verifier thực]
    D -->|Không| F[Chọn verifier giả đã chuẩn bị]
    E --> G[Chạy password KDF verify]
    F --> G
    G --> H{Có account được phép và mật khẩu đúng?}
    H -->|Không| I[Cùng lỗi đăng nhập chung]
    H -->|Có| J[Chuyển MFA hoặc tạo phiên]
```

Ở nhánh vắng mặt, ứng dụng **vẫn chạy một phép KDF**, nhưng **không bao giờ cho đăng nhập thành công** vì account không tồn tại. Như vậy có thể giảm khác biệt lớn giữa “trả ngay” và “hash rồi trả”.

Tuy nhiên:

- Dummy verifier nên được tạo **một lần khi khởi tạo hoặc nạp từ cấu hình thử nghiệm được quản lý**, không tạo hash mới cho mỗi tên người dùng không tồn tại.
- Chi phí của dummy verifier cần **đại diện** cho cấu hình hiện hành. Bản ghi legacy có cost thấp/higher có thể tạo ra các nhóm độ trễ khác nhau; cần đánh giá khi migration.
- Thực hiện dummy KDF cũng tiêu tốn RAM/CPU; nếu không giới hạn lưu lượng, bot có thể gửi tên ngẫu nhiên và gây DoS.
- Không dựa vào dummy hash để tuyên bố chống timing side channel tuyệt đối. Sự khác biệt DB lookup/cache, trạng thái tài khoản và chính sách sau xác minh vẫn cần kiểm thử.
- Hash giả không phải “mật khẩu hệ thống” dùng để cấp quyền. Dù ứng viên tình cờ khớp dummy, account vắng mặt vẫn **phải bị từ chối**.

**Không khuyến khích thêm `sleep()` cố định hoặc jitter ngẫu nhiên để che nhánh chưa được xử lý.** Các thủ thuật này có thể làm độ trễ tăng, giữ kết nối lâu và vẫn để lại tín hiệu thống kê sau nhiều mẫu. Đường xử lý tương đồng, kiểm soát công suất và đo đạc là nền tảng đáng tin cậy hơn.

## 8. Python: xác minh có đo thời gian, dummy verifier và phân loại lỗi

Ví dụ sau chỉ minh họa phần lõi **sau khi tầng dữ liệu đã tra cứu tài khoản**. Một framework HTTP thật phải đo cả thời gian lookup/queue và áp dụng rate limiting, phân quyền, MFA trước khi phát hành phiên.

```python
import secrets
import time
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class Outcome(Enum):
    AUTH_FAILED = "auth_failed"
    PASSWORD_OK = "password_ok"
    AUTH_UNAVAILABLE = "auth_unavailable"


@dataclass(frozen=True)
class Account:
    password_hash: str
    login_allowed: bool


hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB, ví dụ để benchmark
    parallelism=1,
)

# Chuẩn bị một lần; không tạo hash mới trên mỗi request vắng mặt.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
MAX_PASSWORD_BYTES = 1024


def verify_login_core(
    account: Account | None,
    candidate: str,
) -> tuple[Outcome, float]:
    # Input policy minh họa là UTF-8 nguyên bản; nếu dùng NFC
    # hoặc xử lý legacy, phải versioning nhất quán.
    if not isinstance(candidate, str):
        raise ValueError("Password must be a string")
    if len(candidate.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long")

    selected_hash = (
        account.password_hash
        if account is not None
        else DUMMY_HASH
    )

    started = time.perf_counter_ns()
    try:
        matched = hasher.verify(selected_hash, candidate)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError):
        # Không coi hash hỏng hay lỗi backend là sai mật khẩu.
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
        return Outcome.AUTH_UNAVAILABLE, elapsed_ms

    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000

    # Không được chấp nhận tài khoản vắng mặt hoặc bị chặn,
    # kể cả nếu dummy verifier hoặc mật khẩu thực có khớp.
    if account is None or not account.login_allowed or not matched:
        return Outcome.AUTH_FAILED, elapsed_ms

    # Chỉ xác minh mật khẩu, chưa cấp phiên nếu còn yêu cầu MFA.
    return Outcome.PASSWORD_OK, elapsed_ms


if __name__ == "__main__":
    stored = hasher.hash("Passphrase kiểm thử có dấu")
    account = Account(password_hash=stored, login_allowed=True)

    assert verify_login_core(
        account, "Passphrase kiểm thử có dấu"
    )[0] == Outcome.PASSWORD_OK
    assert verify_login_core(
        account, "Sai mật khẩu"
    )[0] == Outcome.AUTH_FAILED
    assert verify_login_core(
        None, "Sai mật khẩu"
    )[0] == Outcome.AUTH_FAILED
```

**Tính chất quan trọng:** ví dụ trả `elapsed_ms` chỉ để tầng quan sát tổng hợp thành metric; không gửi chỉ số này riêng theo account cho frontend, không log mật khẩu hoặc hash. Mã `AUTH_UNAVAILABLE` dành cho hash hỏng hoặc lỗi xác minh không thực hiện được, không biến thành “sai mật khẩu”. Nếu đọc CSDL hoặc secret manager thất bại, tầng tương ứng cũng phải xử lý như lỗi dịch vụ, **không fail-open**.

Đây là **mẫu giáo dục**, không phải triển khai endpoint production hoàn chỉnh. Để bảo vệ ứng dụng thật còn cần chống dò đoán trực tuyến, giới hạn số tác vụ KDF đồng thời, kiểm soát thông báo lỗi, session/MFA, input policy có phiên bản, phòng chống cache/cookie sai và xử lý việc tài khoản thay đổi trong lúc xác minh.

## 9. Chờ hàng đợi và tải đồng thời có thể quan trọng hơn một lần hash

Khi nhiều người đăng nhập cùng lúc, mỗi phép Argon2id hoặc scrypt giữ tài nguyên trong thời gian đáng kể. Ví dụ **theo cấu hình**, 16 phép Argon2id chạy đồng thời với `m=65536` có bộ nhớ KDF gần:

\[
16 \times 64\ \text{MiB} = 1024\ \text{MiB} = 1\ \text{GiB}.
\]

Đó chỉ là phần bộ nhớ chính theo cost của Argon2id, **chưa bao gồm** runtime, request, thread stack, buffer và các dịch vụ khác. Nếu container chỉ có 2 GiB RAM và đã dùng phần lớn cho ứng dụng, việc cho 16 phép verify chạy song song có thể vượt ngân sách.

### Ba loại đồng thời cần phân biệt

1. **`p` của Argon2id hoặc scrypt:** cách thuật toán tổ chức công việc **bên trong một phép KDF**.
2. **Số tác vụ KDF đồng thời:** nhiều phép xác minh/hashing được thực thi song song trong một hoặc nhiều worker.
3. **Số request HTTP đang chờ:** có thể nhiều hơn số tác vụ KDF đang chạy vì request đang xếp hàng.

Một thiết kế cần:

- **Giới hạn số phép KDF đang chạy** theo RAM/CPU đã đo, có thể bằng semaphore, bounded executor hoặc worker pool.
- **Hàng đợi hữu hạn** và timeout rõ ràng; không xếp vô hạn các yêu cầu đăng nhập.
- **Rate limiting/admission control** trước khi chạy KDF đắt đỏ, dựa trên tín hiệu có thể áp dụng nhất quán với tài khoản tồn tại hoặc vắng mặt.
- **Giám sát** số slot KDF bận, queue wait, CPU saturation, memory pressure, OOM-kill, p95/p99 và tỷ lệ 429/503.

Khi vượt khả năng xử lý, trả lỗi quá tải/rate limit theo giao thức đã thiết kế; **không giảm work factor theo từng request, không bỏ verify, không cho đăng nhập qua đường dự phòng yếu**.

### Mẫu giới hạn concurrency ở mức tiến trình

Đoạn code mô tả cách giới hạn số phép verify đang chạy trong một tiến trình. Không thể lấy con số cố định làm chuẩn: `MAX_ACTIVE_KDF` phải được tính từ ngân sách RAM/CPU và load test.

```python
import threading

MAX_ACTIVE_KDF = 4  # Ví dụ minh họa, không phải giá trị production
kdf_slots = threading.BoundedSemaphore(MAX_ACTIVE_KDF)


def verify_with_limit(account: Account | None, candidate: str):
    # Tầng HTTP nên áp dụng rate limit và input validation trước.
    if not kdf_slots.acquire(blocking=False):
        return "OVERLOADED", None

    try:
        return verify_login_core(account, candidate)
    finally:
        kdf_slots.release()
```

**Giới hạn của ví dụ:** semaphore chỉ giới hạn trong **một tiến trình**. Nếu hệ thống chạy 8 worker hoặc nhiều pod, số phép KDF tổng có thể lớn gấp nhiều lần; phải tính quota RAM/CPU và concurrency ở cấp deployment. Với framework bất đồng bộ, tránh chạy trực tiếp một phép KDF đồng bộ đắt đỏ trên event loop; sử dụng executor hoặc cơ chế thực thi phù hợp có giới hạn.

Nếu `verify_with_limit` trả `OVERLOADED`, đó là tình huống dịch vụ quá tải, **không phải mật khẩu sai**. Mapping ra 503 hay một phản hồi rate limit khác tùy hợp đồng API; 429 nên được dùng khi chính sách điều tiết client thực sự kích hoạt.

## 10. Dùng ước lượng công suất mà không nhầm với bảo đảm p99

Trong một hệ thống ổn định, định luật Little cho biết quan hệ giữa **tốc độ đến**, **số yêu cầu trung bình** trong hệ thống và **thời gian trung bình**:

\[
L = \lambda W.
\]

Giả sử một dịch vụ xử lý trung bình 40 lượt verify/giây, mỗi lượt KDF chạy trung bình 0,15 giây khi đã có slot. Khi ấy, số phép KDF **đang chạy trung bình** được ước lượng gần:

\[
L_{\text{KDF}} \approx 40 \times 0{,}15 = 6.
\]

Đây chỉ là phép ước lượng **trung bình trong điều kiện ổn định**, không cho biết đỉnh đồng thời, queue wait, bộ nhớ đỉnh hoặc p99. Nếu có burst, rehash, một nhóm hash legacy có cost khác nhau hoặc CPU throttling, hệ thống có thể phải chờ lâu hơn nhiều.

Vì vậy, **không thể chỉ lấy throughput nhân với thời gian trung bình để cấp đúng số slot rồi bỏ qua dự phòng**. Phải bổ sung load test, mô phỏng đỉnh, thử trạng thái lỗi và đo trên hạ tầng thật.

## 11. Rehash sau đăng nhập: lợi ích bảo mật và chi phí độ trễ

Một hệ thống có thể đang lưu nhiều bản ghi Argon2id với cost cũ, hoặc dùng bcrypt/PBKDF2/scrypt legacy. Khi người dùng đăng nhập:

1. **Đọc thuật toán và tham số lưu trong verifier**; xác minh bằng đúng công thức đã tạo hash cũ.
2. Nếu mật khẩu sai, từ chối như bình thường, **không rehash**.
3. Nếu đúng và bản ghi cần nâng cấp, tạo **hash mới từ mật khẩu vừa nhập** với thuật toán/cost hiện hành và salt mới.
4. Cập nhật CSDL có điều kiện để tránh ghi đè một lần đổi mật khẩu đồng thời.
5. Tiếp tục MFA hoặc cấp quyền sau khi hoàn tất chính sách đăng nhập.

```mermaid
flowchart TD
    A[Đăng nhập với hash legacy] --> B[Verify bằng cost và thuật toán cũ]
    B --> C{Mật khẩu đúng?}
    C -->|Không| D[Trả lỗi đăng nhập chung]
    C -->|Có| E{Hash cần nâng cấp?}
    E -->|Không| F[Tiếp tục MFA/phiên]
    E -->|Có| G[Hash mới từ mật khẩu vừa nhập và salt mới]
    G --> H[Cập nhật có điều kiện theo record version]
    H --> F
```

**Ảnh hưởng hiệu năng:** một lượt đăng nhập với bản ghi cũ có thể phải chạy **verify cũ + hash mới**, trong khi tài khoản đã nâng cấp chỉ verify. Nếu nhiều người dùng đăng nhập lần đầu ngay sau khi triển khai cấu hình mới, p95/p99, CPU và RAM có thể tăng đáng kể.

### Rehash không có nghĩa phải lưu mật khẩu tạm thời để chạy nền

Mật khẩu bản rõ chỉ nên tồn tại **trong phạm vi xử lý cần thiết**. Tránh đưa mật khẩu vào queue lưu bền, job message, log hoặc cơ chế retry bất đồng bộ để “đỡ tăng thời gian đăng nhập”: những nơi đó có thể tạo ra kho mật khẩu bản rõ ngoài ý muốn.

Nếu cần giới hạn chi phí nâng cấp, có thể thiết kế **ngân sách concurrency cho rehash**, làm trong luồng xác thực hợp lệ hoặc trì hoãn đến lần người dùng nhập mật khẩu tiếp theo mà không lưu bí mật lâu dài. Cần chấp nhận hash cũ vẫn tồn tại cho đến khi rehash thành công; không ghi `status=upgraded` chỉ vì đã đổi cấu hình trong code.

**Không thể nâng cấp mật khẩu đã lưu bằng cách hash lại chuỗi verifier cũ rồi coi như đã có mật khẩu mới.** Chuyển thuật toán phải xác minh mật khẩu gốc trước; tài khoản không đăng nhập có thể cần cơ chế đặt lại mật khẩu.

### Tham số legacy cũng ảnh hưởng timing

Hash bcrypt cost thấp có thể xác minh nhanh hơn Argon2id cost mới, hoặc ngược lại; các nhóm tài khoản có thể có phân phối thời gian khác nhau. Đây là yếu tố cần đưa vào **đánh giá timing enumeration** và kế hoạch migration. Dummy verifier chỉ đại diện cho một cấu hình sẽ không tự loại bỏ toàn bộ khác biệt của tất cả thuật toán legacy.

## 12. Xử lý lỗi và phản hồi nhất quán theo thiết kế bảo mật

Không phải mọi thất bại đều là “mật khẩu không đúng”. Nên phân loại nội bộ rồi map ra phản hồi có kiểm soát:

| Tình huống | Kết luận | Phản hồi thường phù hợp |
| --- | --- | --- |
| Tài khoản không tồn tại | Không có danh tính hợp lệ | **401** với thông điệp đăng nhập chung |
| Tài khoản tồn tại, mật khẩu sai | Xác minh không khớp | **Cùng 401**, mã lỗi và body như trên |
| Không được đăng nhập theo chính sách | Quyền chưa được chấp nhận | Thường giữ thông điệp chung khi trạng thái là bí mật |
| Vi phạm rate limit | Request chưa được nhận để xác minh | **429** khi phù hợp, không tiết lộ tài khoản tồn tại |
| Hết slot KDF/đứt kết nối CSDL | Chưa xác minh được | **503** hoặc lỗi dịch vụ tương ứng; không báo sai mật khẩu |
| Verifier hỏng/không hỗ trợ định dạng | Không thể xử lý an toàn | Lỗi dịch vụ chung, ghi reason nội bộ |
| Mật khẩu đúng nhưng còn MFA | Xác minh mật khẩu chưa đủ để cấp phiên | Chuyển sang thử thách MFA quyền hạn giới hạn |

Đây là **các lựa chọn thiết kế gợi ý**, không phải nghĩa vụ mọi API dùng một status cố định. Điều cốt lõi là **các nguyên nhân nhạy cảm có thể so sánh từ bên ngoài không được phân biệt bằng status, body, header, cookie hoặc timing một cách dễ khai thác**.

Nếu không lấy được **pepper** từ secret manager, không được tự chuyển sang verify không pepper. Nếu thư viện Argon2id báo lỗi, không tự coi đó là mismatch mà bỏ qua việc cảnh báo; bộ phận vận hành cần thấy lỗi hạ tầng thật. Mọi đường thất bại phải tránh trả về phiên hợp lệ.

### Mẫu phản hồi công khai

```json
{
  "code": "AUTH_FAILED",
  "message": "Thông tin đăng nhập không đúng.",
  "request_id": "req_72b9a"
}
```

`request_id` nên là định danh tương quan không chứa email, password, token hay hash; nó giúp đội hỗ trợ tra cứu log đã được phân quyền. Với lỗi dịch vụ, trả một mã như `AUTH_UNAVAILABLE` cùng thông báo “Tạm thời chưa thể đăng nhập”, thay vì lộ stack trace hoặc phiên bản Argon2id.

## 13. Quy trình đo và điều chỉnh độ trễ theo từng vòng

Một kế hoạch cải thiện độ trễ không nên bắt đầu bằng cách giảm cost KDF. Quy trình hợp lý:

**Vòng 1 — Thiết lập baseline.** Đo p50/p95/p99 toàn API, throughput, 401/429/503, mức CPU/RAM, queue wait, tỷ lệ hash legacy và độ trễ bước MFA/session.

**Vòng 2 — Phân rã theo tầng.** Gắn metric/trace cho tra cứu, KDF, rehash, chính sách, tạo phiên; không đưa bí mật hoặc định danh có cardinality cao vào trace.

**Vòng 3 — Kiểm tra sự khác biệt nhạy cảm.** Dùng tài khoản thử nghiệm có/không tồn tại, cùng mật khẩu sai, cùng điều kiện tải. So sánh phân phối độ trễ và toàn bộ HTTP response, tìm nhánh trả ngay hoặc cache/rate limit khác biệt.

**Vòng 4 — Kiểm soát công suất.** Giới hạn số phép KDF chạy đồng thời, hàng đợi hữu hạn, timeout và admission/rate limiting. Xác định ngân sách RAM thực tế thay vì chỉ dựa trên `memory_cost`.

**Vòng 5 — Đánh giá cost bảo mật.** Trên hạ tầng đại diện production, đo các cấu hình Argon2id/scrypt/bcrypt/PBKDF2 được phê duyệt. Không hạ chi phí dưới mức phù hợp chỉ để đạt p99 mong muốn; xem xét tăng tài nguyên, cải tiến kiến trúc và chính sách tải.

**Vòng 6 — Kiểm thử migration và rollout.** Mô phỏng phần trăm người dùng cần rehash; mở rộng theo giai đoạn, quan sát tác động, có ngưỡng dừng và phương án khôi phục.

**Vòng 7 — Rà soát định kỳ.** Hiệu năng, phần cứng của máy chủ và đối thủ đều thay đổi; các ngưỡng chi phí và SLO phải được đánh giá lại theo định kỳ hoặc khi có sự cố.

### Thiết lập SLO cho đúng mục tiêu

Ví dụ một tổ chức **tự lựa chọn** ngưỡng p95 của API đăng nhập cho người dùng ở một khu vực mạng nhất định. SLO phải mô tả:

- Điểm bắt đầu/kết thúc phép đo: server processing hay end-to-end từ client?
- Loại yêu cầu nào: đăng nhập sai, đúng, cần MFA, rehash, quá tải?
- Tải và môi trường nào; nhóm client/khu vực nào nếu đo phía client?
- Tỷ lệ lỗi cho phép, điều kiện hệ thống bão hòa và cửa sổ đánh giá?

Không dùng **một phép đo với tài khoản đã đăng nhập thành công** để kết luận mọi người dùng có cùng trải nghiệm. Mục tiêu đăng nhập còn cần tính đến bảo vệ trước bot và phục hồi an toàn khi phụ thuộc downstream lỗi.

## 14. Bảng kiểm thử hiệu năng và bảo mật

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Đăng nhập đúng với Argon2id cost hiện hành | Thành công hoặc chuyển MFA; thời gian KDF được đo |
| Tài khoản tồn tại nhưng mật khẩu sai | Trả thông báo chung, không cấp phiên |
| Định danh không tồn tại | Cùng mã lỗi/status/body phù hợp như mật khẩu sai, hạn chế khác biệt timing |
| Dummy verifier khớp ngẫu nhiên | Vẫn từ chối vì account không tồn tại |
| Account bị vô hiệu hóa | Không làm lộ trạng thái nhạy cảm cho người chưa xác thực |
| Hash bị hỏng hoặc thuật toán legacy không được hỗ trợ | Lỗi dịch vụ/khôi phục, không fail-open |
| Secret manager mất quyền đọc pepper | Không bỏ pepper; ghi lỗi vận hành an toàn |
| Mật khẩu Unicode có dấu hoặc emoji | Áp dụng đúng chính sách input của bản ghi, không cắt/trim ngầm |
| Password input quá lớn | Từ chối trước khi tiêu tốn KDF, quy tắc chung không phụ thuộc account |
| Nhiều định danh ngẫu nhiên gây burst | Rate limiting và concurrency cap giữ RAM/CPU trong giới hạn |
| 16 phép KDF có memory cost 64 MiB | Đo peak RSS thực, không chỉ ước lượng 1 GiB |
| Tài khoản legacy cần verify + rehash | Có metric riêng cho rehash và không ghi đè hash mới |
| P95 tốt nhưng p99 tăng | Tìm queue wait, CPU throttling, downstream thay vì giảm cost ngay |
| MFA có lỗi tạm thời | Không bỏ qua MFA hoặc cấp token đầy đủ |
| So sánh timing có/không tài khoản | Dùng nhiều mẫu, kiểm tra cả header/cookie/rate limit |
| Log và APM của request đăng nhập | Không chứa password, salt, pepper, verifier hay token |

### Không kiểm thử bằng mật khẩu thật

Dùng **tài khoản và mật khẩu tổng hợp** trong môi trường thử nghiệm, có thể tạo các nhóm cost legacy khác nhau để mô phỏng. Không lấy password từ production logs, request body hoặc bộ nhớ người dùng để benchmark.

Khi mô phỏng nhiều lượt đăng nhập, phải có **giới hạn tải, thời gian và ngưỡng dừng**; một thử nghiệm stress KDF không kiểm soát có thể làm cạn tài nguyên của hệ thống thật.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng SHA-256 trực tiếp để đạt login dưới vài ms | Hash bị lộ sẽ dễ bị thử đoán nhanh | Dùng password hashing chuyên dụng, đo và cấp tài nguyên hợp lý |
| Chỉ báo cáo độ trễ trung bình | Bỏ sót p95/p99 và queue wait | Đo percentile, throughput và tỷ lệ lỗi |
| Chỉ benchmark một phép verify trên laptop | Không thấy cạnh tranh RAM/CPU ở production | Load test trên môi trường và giới hạn tương đương |
| Cộng p95 từng tầng và coi là p95 API | Tính sai đặc tính phân phối | Đo trực tiếp end-to-end p95 |
| Tài khoản vắng mặt trả ngay, tài khoản thật chạy KDF | Rò rỉ account enumeration qua timing | Cân nhắc dummy verifier, bảo vệ response và đo nhiều mẫu |
| Thêm `sleep` cố định để “bằng thời gian” | Không triệt tiêu side channel, tăng thời gian giữ kết nối | Giảm khác biệt luồng xử lý, hạn chế tải và đánh giá thống kê |
| Tạo dummy hash mới trên mỗi request | Tốn thêm RAM/CPU và tăng DoS risk | Chuẩn bị dummy verifier một lần, tái dùng an toàn |
| Không giới hạn số KDF đang chạy | OOM, timeout và hàng đợi dài | Giới hạn concurrency, queue và rate limiting |
| Tăng số worker bằng mọi giá | Tổng RAM KDF có thể vượt memory limit | Tính tổng theo pod/process và đo RSS |
| Tăng cost rồi quên tải rehash | Đăng nhập với hash cũ chậm bất thường | Benchmark verify+rehash, triển khai theo giai đoạn |
| Đưa mật khẩu vào job queue để rehash nền | Tạo nơi lưu/chuyển mật khẩu bản rõ mới | Rehash trong phạm vi xử lý hợp lệ, không lưu password để chạy sau |
| Coi lỗi KDF/pepper là sai mật khẩu | Che sự cố dịch vụ và làm người dùng thử lại liên tục | Phân loại AUTH_UNAVAILABLE, fail-closed |
| Hạ work factor theo từng request khi cao điểm | Tạo verifier yếu hoặc không nhất quán | Admission control, capacity planning, thay đổi cost qua chính sách |
| Coi password verify thành công là đủ cấp phiên khi còn MFA | Bỏ qua yếu tố bắt buộc | Chỉ cấp quyền đầy đủ khi hoàn tất MFA |

## 16. Bài tập tình huống

### Tình huống A — p50 đẹp, p99 xấu

Ở tải thấp, mỗi phép Argon2id `verify` có p50 khoảng 120 ms. Trong giờ cao điểm, p99 API lên đến 4 giây dù metric KDF không tăng nhiều.

**Câu hỏi:** Nên kiểm tra gì trước khi giảm chi phí hash?

**Gợi ý trả lời:** Tách queue wait khỏi KDF compute time; kiểm tra CPU throttling, số slot KDF đang chạy, worker pool, kết nối CSDL, MFA downstream và tỷ lệ rehash. Nếu chậm chủ yếu do hàng đợi, giảm cost có thể làm giảm tải nhưng cũng làm giảm khả năng chống dò đoán; nên kiểm soát công suất và kiến trúc trước.

### Tình huống B — Timing lộ tài khoản

Email không tồn tại trả lỗi trong 8 ms, còn email có tài khoản nhưng sai mật khẩu trả lỗi trong 180 ms. Cả hai đều nhận `401 AUTH_FAILED`.

**Câu hỏi:** Có thể dò tài khoản không?

**Gợi ý trả lời:** Có thể. Sự khác biệt timing đáng kể là kênh phụ dù body giống nhau. Cân nhắc chạy dummy verifier khi không có tài khoản, kiểm soát rate limit và so sánh các phân phối qua nhiều mẫu. Không tuyên bố đã giải quyết hoàn toàn chỉ vì thêm một phép tính giả.

### Tình huống C — Bộ nhớ KDF khi đồng thời

Một container còn khoảng 512 MiB ngân sách RAM cho KDF, dùng Argon2id cấu hình 64 MiB. Nhóm muốn cho 20 phép KDF chạy song song.

**Câu hỏi:** Có hợp lý không?

**Gợi ý trả lời:** Chỉ bộ nhớ cấu hình đã khoảng `20 × 64 = 1280 MiB`, vượt 512 MiB. Cần giới hạn tác vụ thấp hơn cận lý thuyết `512/64 = 8`, tính overhead và đo peak RSS thực tế dưới tải.

### Tình huống D — Rehash làm đăng nhập chậm sau rollout

Hệ thống tăng work factor Argon2id. Ngày đầu phát hành, phần lớn tài khoản có hash cũ và phải vừa verify vừa hash lại, khiến p95 đăng nhập tăng đột biến.

**Câu hỏi:** Cần chuẩn bị gì?

**Gợi ý trả lời:** Thử tải với tỷ lệ tài khoản legacy thực tế, đo verify cũ + hash mới, giới hạn concurrency cho rehash, dùng cập nhật CSDL có điều kiện và rollout dần. Không lưu mật khẩu bản rõ trong queue để rehash chạy nền.

### Tình huống E — “Đồng đều thời gian” gây DoS

Nhóm thêm dummy Argon2id cho mọi email không tồn tại, rồi phát hiện bot gửi hàng chục nghìn tên ngẫu nhiên khiến CPU/RAM tăng cao.

**Câu hỏi:** Chỉ bỏ dummy verifier có đủ không?

**Gợi ý trả lời:** Chưa chắc. Bỏ dummy có thể tạo lại side channel timing. Cần thiết kế rate limiting trước KDF, hàng đợi hữu hạn, giới hạn số phép KDF đồng thời, giám sát bất thường và khả năng phục vụ; chọn phương án cân bằng sau thử tải và đánh giá threat model.

### Tình huống F — Lỗi hạ tầng bị báo là sai mật khẩu

Ứng dụng không lấy được pepper từ secret manager nhưng trả `AUTH_FAILED`, nên người dùng thử lại liên tục và đội vận hành không biết nguyên nhân.

**Câu hỏi:** Phản hồi đúng hơn là gì?

**Gợi ý trả lời:** Hệ thống chưa thể xác minh nên cần `AUTH_UNAVAILABLE` hoặc lỗi dịch vụ chung, không tiết lộ bí mật và không fail-open. Ghi reason nội bộ đã lọc, theo dõi tỷ lệ lỗi và phục hồi kết nối secret manager.

## 17. Checklist trước khi chốt độ trễ đăng nhập

1. **Xác định SLO rõ ràng:** p50/p95/p99, nguồn đo, loại request và tỷ lệ lỗi chấp nhận được.
2. **Giữ password hashing chuyên dụng:** Argon2id hoặc thuật toán phù hợp, salt riêng và chi phí đã được benchmark; không dùng SHA-256 trực tiếp để giảm latency.
3. **Phân rã thời gian:** network, request queue, DB lookup, KDF verify, policy, rehash, MFA và session.
4. **Đo trên hạ tầng đại diện:** CPU quota, RAM, thư viện, worker/pod, tải đỉnh và các nhóm hash legacy.
5. **Quan sát chi phí KDF:** thời gian, native RSS/peak memory, concurrency, CPU throttling, queue wait và OOM.
6. **Đánh giá timing enumeration:** tài khoản có/không tồn tại, mật khẩu sai, HTTP body/header/cookie, chính sách rate limit và dummy verifier.
7. **Kiểm soát lạm dụng trực tuyến:** rate limiting, queue hữu hạn, timeout, admission và số slot KDF được cấp.
8. **Phân loại lỗi:** sai thông tin đăng nhập khác với hash hỏng, lỗi DB, thiếu pepper và quá tải; không fail-open.
9. **Tôn trọng đầu vào:** byte limit, Unicode/UTF-8 chính sách nhất quán, không tự trim/casefold/cắt mật khẩu.
10. **Không bỏ MFA:** password verify chỉ là một giai đoạn; session hợp lệ cần các bước chính sách còn lại.
11. **Lập kế hoạch nâng cấp:** verify hash cũ rồi rehash khi mật khẩu đúng, cập nhật có điều kiện, tính thêm chi phí trong rollout.
12. **Bảo vệ metric và log:** không ghi password, pepper, token, hash đầy đủ hay request body; dùng nhãn metric không có định danh người dùng.
13. **Kiểm thử thất bại và burst:** đo khi rate limit, DB/KMS lỗi, dummy verifier bị spam và tỷ lệ migration cao.
14. **Đánh giá định kỳ:** thời gian đăng nhập, năng lực phần cứng, yêu cầu sản phẩm và khuyến nghị mật mã thay đổi theo thời gian.

**Độ trễ đăng nhập là kết quả của toàn bộ hệ thống, không chỉ thời gian tính password hash.** Một thiết kế tốt biết đo từng giai đoạn, dùng cost đủ mạnh để làm chậm dò đoán ngoại tuyến, tránh rò rỉ qua timing, giới hạn tải của các phép KDF đắt đỏ và xử lý rehash có kiểm soát. Chọn cấu hình từ benchmark, threat model và SLO thực tế sẽ giúp người dùng đăng nhập ổn định mà không đánh đổi các lớp bảo vệ mật khẩu căn bản.
