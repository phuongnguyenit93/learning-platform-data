# Đo benchmark Argon2: từ phép đo đơn lẻ tới cấu hình an toàn khi đăng nhập

Argon2 là họ thuật toán dẫn xuất khóa từ mật khẩu được thiết kế để làm cho mỗi phép thử mật khẩu tốn tài nguyên. Với ứng dụng đăng nhập mới, **Argon2id** thường là biến thể được ưu tiên bởi nó kết hợp đặc tính của Argon2i và Argon2d để cân bằng khả năng chống tấn công trên phần cứng chuyên dụng và một số dạng rò rỉ qua kênh kề. Tuy nhiên, chỉ chọn tên `Argon2id` chưa đủ: tham số bộ nhớ, số lượt xử lý và mức song song phải được **đo đạc trên hạ tầng chạy xác thực thật**.

Với một cấu hình quá nhẹ, kẻ tấn công lấy được cơ sở dữ liệu hash có thể thử nhiều mật khẩu ứng viên **ngoại tuyến**. Với cấu hình quá nặng, máy chủ phải dùng quá nhiều CPU/RAM cho từng yêu cầu, làm tăng thời gian đăng nhập hoặc tạo cơ hội gây quá tải. Benchmark giúp chuyển quyết định “đặt chi phí bao nhiêu?” thành kết luận dựa trên số liệu, kèm phạm vi đúng của kết luận ấy.

Bài học tập trung vào quy trình thực hành: xây dựng tập cấu hình Argon2id, đo `hash` và `verify`, đánh giá p50/p95/p99 và tài nguyên, kiểm thử khi nhiều người đăng nhập đồng thời, sau đó lập kế hoạch triển khai và nâng cấp hash cũ.

## 1. Benchmark đang đo cái gì?

Trong một hệ thống password hashing, hai thao tác chính là:

- **`hash(password)`:** chạy khi đăng ký, đặt lại/đổi mật khẩu hoặc nâng cấp hash; thư viện sinh salt mới và trả chuỗi hash chứa thuật toán cùng tham số.
- **`verify(stored_hash, candidate)`:** chạy khi đăng nhập; thư viện sử dụng salt và tham số ghi trong hash cũ để kiểm tra mật khẩu ứng viên.

Những phép đo này được thực hiện ở **phía máy chủ**. Kết quả không tự chứng minh tốc độ dò đoán của kẻ tấn công có GPU, ASIC hoặc cụm thiết bị khác. Chúng cho thấy **chi phí mà hệ thống của bạn phải chịu**, từ đó xác định mức cấu hình có thể vận hành ổn định và thảo luận mức chống tấn công ngoại tuyến phù hợp.

| Câu hỏi | Phép đo phù hợp | Điều không thể suy ra chỉ từ phép đo đó |
| --- | --- | --- |
| Một lượt tạo hash mất bao lâu? | Thời gian `hash` trên mật khẩu giả lập | Tốc độ đăng nhập toàn hệ thống |
| Một lần xác minh thành công tốn bao nhiêu? | Thời gian `verify` với mật khẩu đúng | Hiệu năng khi nhiều yêu cầu chờ cùng lúc |
| Mật khẩu sai có đường xử lý khác biệt không? | Thời gian `verify` với mật khẩu sai và loại lỗi | Khả năng chống liệt kê tài khoản của toàn API |
| Một cấu hình cần bao nhiêu RAM? | RSS/peak memory của process hoặc container | Tổng RAM chính xác chỉ từ tham số `m` |
| API có chịu được giờ cao điểm không? | Load test có kiểm soát, p95/p99, throughput, lỗi, queue | Độ khó tấn công trên phần cứng của đối thủ |
| Khi tăng cost, hash cũ có được nâng cấp không? | Kiểm tra `check_needs_rehash` và logic cập nhật CSDL | Việc hash cũ tự đổi sau khi thay config |

**Điểm thiết kế:** phải có ngân sách đo **độ trễ**, **bộ nhớ**, **CPU**, **số lượt xác minh đồng thời** và **khả năng sẵn sàng**. Mục tiêu không phải làm hash chậm nhất có thể mà là tăng chi phí thử đoán trong giới hạn hệ thống phục vụ được.

## 2. Hiểu đúng các biến thể và tham số Argon2

Ba tên thường gặp:

- **Argon2d:** cách truy cập bộ nhớ phụ thuộc dữ liệu đầu vào, hướng đến khả năng chống tăng tốc tính toán nhất định; cần thận trọng trong bối cảnh kênh kề.
- **Argon2i:** cách truy cập bộ nhớ không phụ thuộc bí mật theo thiết kế, chú trọng một nhóm rủi ro kênh kề.
- **Argon2id:** kết hợp cách tiếp cận, thường là lựa chọn mặc định hợp lý cho **password hashing trong ứng dụng đăng nhập**, khi thư viện đáng tin cậy hỗ trợ.

Không suy ra Argon2id “tự mạnh” nếu thông số cấu hình rất thấp. Các tham số chính của Argon2id gồm:

| Tham số | Ý nghĩa | Tác động khi tăng |
| --- | --- | --- |
| `memory_cost` hoặc `m` | Lượng bộ nhớ cấu hình theo **KiB** | Tăng bộ nhớ mỗi phép tính và có thể tăng chi phí cho đối thủ chạy nhiều phép đoán đồng thời |
| `time_cost` hoặc `t` | Số lượt xử lý dữ liệu nhớ (passes) | Tăng công việc cho mỗi lần hash/verify; không phải số giây |
| `parallelism` hoặc `p` | Số lane song song nội tại của thuật toán | Tác động tới cách phân công công việc, tiêu thụ CPU và độ trễ tùy phần cứng/thư viện; không tương đương số request đồng thời |
| `hash_len` | Độ dài đầu ra dẫn xuất | Liên quan định dạng và yêu cầu ứng dụng, không phải nút chính để làm chậm thử đoán |
| `salt_len` | Độ dài salt ngẫu nhiên | Giúp salt độc lập cho từng hash; không thay thế m/t/p |

Một chuỗi Argon2id có thể được mã hóa theo định dạng PHC như ví dụ **chỉ minh họa cấu trúc**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

`m=65536` là **65.536 KiB = 64 MiB**. `t=3` biểu thị ba lượt xử lý; thời gian thực tế có thể khác nhau giữa các máy. `p=1` nghĩa là cấu hình một lane bên trong phép tính, không giới hạn ứng dụng ở một yêu cầu đăng nhập duy nhất. Tên thuật toán, phiên bản, tham số và salt thường được lưu cùng kết quả hash; chúng không cần giữ bí mật.

**Salt và password entropy vẫn độc lập với benchmark.** Salt phải ngẫu nhiên riêng cho từng bản ghi và được thư viện tạo bằng nguồn ngẫu nhiên an toàn. Một mật khẩu phổ biến vẫn có thể bị đoán từ vài ứng viên đầu tiên dù chạy Argon2id; benchmark tốt không thay thế chính sách mật khẩu, MFA hay mã hóa backup.

## 3. Thiết kế phép thử có thể tái lập

Trước khi bắt đầu, mô tả rõ bối cảnh và giữ cố định các yếu tố không chủ đích thay đổi:

1. **Môi trường:** loại CPU/kiến trúc, số vCPU và CPU quota, RAM/giới hạn cgroup hoặc container, hệ điều hành, loại máy ảo, mức tài nguyên dùng chung.
2. **Phần mềm:** phiên bản Python, `argon2-cffi` và thư viện native, cách khởi chạy worker/server, cấu hình thread pool.
3. **Dữ liệu đầu vào:** dùng mật khẩu thử nghiệm tổng hợp, độ dài và quy tắc Unicode/UTF-8 nhất quán. Không dùng mật khẩu thật hay export CSDL sản xuất.
4. **Thông số thuật toán:** ghi rõ Argon2id, `m`, `t`, `p`, độ dài salt/hash và định dạng verifier.
5. **Điều kiện đo:** máy ở trạng thái idle hay đang có tải, số request đồng thời, số lần warm-up, số mẫu, cách xác định percentile.
6. **Mục tiêu:** một mức trễ `p95`/`p99` cho API đăng nhập, giới hạn RAM/CPU, lưu lượng đỉnh và thời gian phục hồi khi quá tải.

Không trộn kết quả chạy trong môi trường container có CPU throttling với kết quả từ một máy không giới hạn rồi gán mọi khác biệt cho Argon2id. CPU frequency, nguồn điện, noisy neighbors và autoscaling cũng gây sai khác; phải ghi nhận điều kiện của mỗi lượt chạy.

### Xây dựng ma trận ứng viên

Bắt đầu bằng một vài cấu hình **minh họa để đo**, rồi thay bằng tập được tổ chức cho phép:

| Mã thử | `m` (KiB) | `t` | `p` | Mục đích quan sát |
| --- | ---: | ---: | ---: | --- |
| A | 19.456 (19 MiB) | 2 | 1 | Mốc bộ nhớ/thời gian thấp hơn để so sánh |
| B | 65.536 (64 MiB) | 2 | 1 | Quan sát ảnh hưởng của tăng `m` |
| C | 65.536 (64 MiB) | 3 | 1 | Quan sát ảnh hưởng của tăng `t` khi giữ `m` |
| D | 65.536 (64 MiB) | 3 | 2 | Quan sát ảnh hưởng của `p` trên máy và quota đang dùng |

Đây **không phải thứ hạng hoặc bộ khuyến nghị production**. Mỗi môi trường có ngân sách bộ nhớ, CPU và mô hình đe dọa riêng. Với ma trận này, so sánh A→B, B→C và C→D để biết tham số nào gây thay đổi. Không tăng đồng thời mọi tham số trong lần đo đầu vì khó xác định nguyên nhân.

## 4. Benchmark đơn luồng bằng Python

Ví dụ dùng `argon2-cffi`, `time.perf_counter_ns()` và dữ liệu bí mật sinh bằng `secrets`. Nó đo **thời gian hash**, **xác minh đúng** và **xác minh sai**, bao gồm warm-up và nhiều mẫu. Đầu ra chỉ chứa cấu hình và số liệu; không in mật khẩu, hash hay salt.

```python
import math
import secrets
import statistics
import time
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


@dataclass(frozen=True)
class Config:
    m_kib: int
    t: int
    p: int


def percentile_nearest_rank(values: list[float], pct: int) -> float:
    if not values or not 0 < pct <= 100:
        raise ValueError("Invalid percentile input")
    ordered = sorted(values)
    position = math.ceil(pct / 100 * len(ordered)) - 1
    return ordered[position]


def summary_ms(values: list[float]) -> dict[str, float]:
    return {
        "mean_ms": round(statistics.mean(values), 2),
        "p50_ms": round(percentile_nearest_rank(values, 50), 2),
        "p95_ms": round(percentile_nearest_rank(values, 95), 2),
        "p99_ms": round(percentile_nearest_rank(values, 99), 2),
    }


def elapsed_ms(operation) -> float:
    started = time.perf_counter_ns()
    operation()
    return (time.perf_counter_ns() - started) / 1_000_000


def benchmark(config: Config, samples: int = 40) -> dict:
    hasher = PasswordHasher(
        type=Type.ID,  # Tường minh Argon2id
        memory_cost=config.m_kib,
        time_cost=config.t,
        parallelism=config.p,
    )
    password = secrets.token_urlsafe(32)
    wrong_password = "wrong:" + password

    # Sinh verifier đúng một lần để đo verify trên cùng một hash.
    verifier = hasher.hash(password)

    # Warm-up riêng các thao tác, không tính vào số liệu.
    for _ in range(3):
        hasher.hash(password)
        assert hasher.verify(verifier, password)
        try:
            hasher.verify(verifier, wrong_password)
        except VerifyMismatchError:
            pass
        else:
            raise AssertionError("Wrong password unexpectedly matched")

    hash_ms = []
    verify_ok_ms = []
    verify_bad_ms = []
    for _ in range(samples):
        # Mỗi lần hash dùng salt mới do thư viện sinh.
        hash_ms.append(elapsed_ms(lambda: hasher.hash(password)))
        verify_ok_ms.append(
            elapsed_ms(lambda: hasher.verify(verifier, password))
        )

        started = time.perf_counter_ns()
        try:
            hasher.verify(verifier, wrong_password)
        except VerifyMismatchError:
            pass
        else:
            raise AssertionError("Wrong password unexpectedly matched")
        verify_bad_ms.append(
            (time.perf_counter_ns() - started) / 1_000_000
        )

    return {
        "m_kib": config.m_kib,
        "t": config.t,
        "p": config.p,
        "samples": samples,
        "hash": summary_ms(hash_ms),
        "verify_ok": summary_ms(verify_ok_ms),
        "verify_bad": summary_ms(verify_bad_ms),
    }


if __name__ == "__main__":
    # Chạy trên môi trường thử nghiệm; tăng mẫu khi cần độ tin cậy cao.
    configs = [
        Config(m_kib=19456, t=2, p=1),
        Config(m_kib=65536, t=2, p=1),
        Config(m_kib=65536, t=3, p=1),
    ]
    for config in configs:
        print(benchmark(config, samples=40))
```

**Cách dùng:** chạy trên máy thử nghiệm có tài nguyên giới hạn được biết rõ, ghi log kết quả và metadata môi trường. Nếu thử nhiều cấu hình liên tục, kiểm tra ảnh hưởng của nhiệt độ/CPU throttling; có thể lặp lại theo thứ tự khác nhau để giảm sai lệch do cấu hình chạy trước hay sau. Không thực thi mã benchmark trong một request production.

**Đọc đúng kết quả:** `hash` gồm việc thư viện tạo salt mới và tính hash; `verify_ok` và `verify_bad` sử dụng salt/chi phí nằm trong `verifier` đã tạo. Hai đường đúng/sai có thể có độ trễ gần nhau ở phần KDF, nhưng **điều đó không chứng minh toàn API không lộ sự tồn tại của tài khoản**. Những nhánh như tra cứu CSDL và xử lý tài khoản không tồn tại cũng cần kiểm thử.

**Giới hạn thống kê:** với 40 mẫu, p99 theo nearest-rank gần như là mẫu lớn nhất; không đủ để khẳng định p99 ở giờ cao điểm. Nếu cần đánh giá p99 chính xác, thu nhiều mẫu hơn qua load test, ghi cách tính percentile và báo cáo cả khoảng điều kiện đo.

Mã ví dụ không bắt `VerificationError` hoặc `HashingError` để làm ngơ lỗi hạ tầng/thư viện: những lỗi bất thường phải được báo rõ trong benchmark, không tính như “mật khẩu sai hợp lệ”.

## 5. Đo bộ nhớ thực tế: đừng chỉ nhìn `m`

Argon2id có tham số `memory_cost`, nhưng **bộ nhớ container/process thực tế** bao gồm cả thư viện native, runtime, thread stack, bộ đệm, kết nối CSDL và nhiều phần khác. Giá trị cấu hình không phải số đo RSS.

Các số liệu cần ghi:

- **RSS (resident set size)** hoặc peak RSS của process xác thực trên hệ điều hành.
- **Bộ nhớ container và memory pressure**, đặc biệt khi dùng cgroup/cấp quota.
- **CPU utilization và throttling**; một worker có nhiều lõi nhìn thấy vẫn có thể bị giới hạn CPU quota.
- **Số phép Argon2id đang chạy đồng thời**, không chỉ tổng số request HTTP.
- **OOM kill**, timeout, thời gian chờ hàng đợi và thời gian thực hiện KDF.

Không dùng riêng `tracemalloc` của Python để khẳng định đã đo tổng RAM Argon2id: phần cấp phát của thư viện native có thể không nằm trong phạm vi theo dõi đầy đủ của Python. Công cụ hệ điều hành, container metrics hoặc APM có đo bộ nhớ native phù hợp hơn.

### Ví dụ ước lượng năng lực theo RAM

Giả sử một lượt Argon2id dùng `m=65536` (64 MiB). Nếu 20 lượt chạy cùng lúc thì **chỉ riêng bộ nhớ cấu hình của phép tính** đã xấp xỉ:

```text
20 × 64 MiB = 1.280 MiB ≈ 1,25 GiB
```

Con số này chưa bao gồm overhead hoặc các thành phần khác. Nếu một container chỉ còn 512 MiB **ngân sách thực tế dành cho KDF**, giới hạn toán học theo cấu hình là `512 / 64 = 8` phép chạy đồng thời; trong sản phẩm cần chừa thêm dự phòng nên giới hạn có thể thấp hơn.

Với Argon2id, **tăng `p` không đồng nghĩa miễn phí tăng throughput**. `p` là cách chia lane bên trong mỗi phép hash; nó có thể ảnh hưởng đến nhu cầu CPU và thời gian, đặc biệt với máy có ít lõi hoặc có quota. Số request mà worker xử lý song song phải được giới hạn riêng.

## 6. Benchmark dưới tải: độ trễ, throughput và hàng đợi

Kết quả ở một tiến trình nhàn rỗi chỉ là **baseline**. Trong hệ thống thật, các yêu cầu đăng nhập, đăng ký và rehash có thể cùng dùng CPU/RAM. Khi áp lực tăng, KDF có thể chậm hơn và request phải chờ worker rảnh.

```mermaid
flowchart TD
    A[Luồng đăng nhập đến API] --> B[Rate limiting và kiểm tra đầu vào]
    B --> C[Hàng đợi có giới hạn]
    C --> D[Worker xác minh mật khẩu]
    D --> E[Argon2id verify]
    E --> F{Mật khẩu đúng?}
    F -->|Có| G[Kiểm tra MFA và tạo phiên]
    F -->|Không| H[Trả lỗi xác thực chung]
    I[CPU và RAM] -. Giới hạn công suất .-> D
    J[Metrics: KDF p95, API p99, hàng đợi, OOM] -. Quan sát .-> D
```

Thực hiện **load test được kiểm soát** với số tài khoản, tỉ lệ đăng nhập đúng/sai và lưu lượng đỉnh đại diện. Phải có giới hạn tổng request, thời gian, số client phát tải và ngưỡng dừng khi hệ thống có dấu hiệu mất ổn định. Dùng tài khoản giả trong môi trường thử nghiệm, không dùng mật khẩu của khách hàng.

| Phép thử | Điều cần ghi nhận |
| --- | --- |
| Một request tuần tự | Thời gian KDF cơ sở, RAM/CPU khi ít cạnh tranh |
| Tải đều gần lưu lượng thường | p50/p95/p99 của KDF và API; CPU/RAM, throughput |
| Tải đỉnh trong giới hạn dự kiến | Queue wait, số tác vụ đang chạy, tỉ lệ timeout/503, memory pressure |
| Burst ngắn được giới hạn | Khả năng điều tiết đầu vào và phục hồi độ trễ khi burst kết thúc |
| Nhiều lần nhập sai | Chi phí xác minh và hiệu quả rate limiting, không tạo lưu lượng KDF vô hạn |
| Sau nâng cấu hình, nhiều hash cũ | Chi phí kép khi xác minh hash cũ rồi rehash hash mới |

### Công thức ước lượng cạnh tranh

Với lưu lượng ổn định, định luật Little cho một phép ước lượng:

```text
Số phép KDF trung bình đang thực thi ≈
    lưu lượng yêu cầu cần KDF mỗi giây × thời gian KDF trung bình (giây)

Ví dụ giả định: 50 phép verify/giây × 0,15 giây ≈ 7,5 phép đồng thời
```

Đây là **ước lượng trung bình trong điều kiện ổn định**, không phải công thức bảo đảm peak hoặc p99. Burst, hàng đợi, tỉ lệ rehash, CPU throttling và tài nguyên chia sẻ có thể khiến số yêu cầu chờ hoặc thời gian hoàn thành tăng đáng kể.

### Vì sao cần cả p95/p99 và throughput?

Trong benchmark cô lập, một cấu hình cho `verify` 120 ms có vẻ đáp ứng được mục tiêu. Dưới tải, nếu tất cả CPU đã bão hòa, hàng đợi kéo dài, p99 của API có thể tăng lên vài giây dù thời gian tính KDF khi có slot vẫn gần mức cũ. Tăng số worker không giải quyết được tình trạng RAM không đủ.

Để phân tích, tách ít nhất:

- **Thời gian chờ trước khi được chạy KDF**.
- **Thời gian thực thi KDF**.
- **Thời gian còn lại** cho tra cứu tài khoản, kiểm tra MFA, quản lý phiên và mạng.

Từ đó quyết định phải chỉnh tham số KDF, tăng tài nguyên, giới hạn số tác vụ, xử lý hàng đợi hoặc sửa nút nghẽn khác. Không mặc định mọi độ trễ login đều do thuật toán hash.

## 7. Đọc kết quả và chọn tham số

Giả sử một nhóm có ngân sách định trước: p95 của API đăng nhập cần dưới **một ngưỡng nội bộ được phê duyệt**, container phải luôn giữ bộ nhớ dự phòng và không được tăng mạnh lỗi ở giờ cao điểm. Sau load test, họ có kết quả **giả định**:

| Cấu hình | Verify p50 khi tải nhẹ | API p95 ở tải cao | Peak RSS/container | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| A: 19 MiB, t=2, p=1 | 35 ms | 220 ms | 0,9 GiB | Nhẹ hơn, còn ngân sách |
| B: 64 MiB, t=2, p=1 | 95 ms | 340 ms | 1,6 GiB | Tăng chi phí và vẫn còn dự phòng |
| C: 64 MiB, t=3, p=1 | 145 ms | 710 ms | 1,8 GiB | Cần kiểm tra ngưỡng API và tải đỉnh |
| D: 64 MiB, t=3, p=2 | 125 ms | 860 ms | 1,9 GiB | Đơn lẻ nhanh hơn C nhưng đuôi API tệ hơn do cạnh tranh CPU |

**Tất cả số trong bảng chỉ là tình huống minh họa để học cách đọc kết quả**, không phải dữ liệu thực đo hay khuyến nghị cấu hình. Trường hợp D cho thấy tăng song song nội bộ có thể giúp một phép tính riêng lẻ nhưng lại không giúp throughput khi có nhiều phép tính dùng chung CPU.

Quyết định cuối cùng nên có biên bản ngắn gồm:

1. Thuật toán/phiên bản thư viện và tập cấu hình đã thử.
2. Môi trường thử: CPU, RAM, quota, concurrency, lưu lượng và tỉ lệ đăng nhập đúng/sai.
3. Kết quả p50/p95/p99, throughput, RAM/CPU peak, mức lỗi và thời gian chờ.
4. Cấu hình được chọn, nguyên nhân, giới hạn và mức bảo vệ so với threat model.
5. Ngưỡng theo dõi, điều kiện dừng rollout và kế hoạch xem xét lại khi phần cứng/tải thay đổi.

Không lựa chọn chỉ vì cấu hình có benchmark “nhanh nhất”; cũng không tăng thời gian hash vô hạn để bù cho mật khẩu yếu. **Một cấu hình khả thi là cấu hình được hệ thống chịu tải đúng mức trong khi áp đặt chi phí phù hợp lên đối thủ thử đoán ngoại tuyến**.

## 8. Benchmark giai đoạn chuyển đổi hash

Khi đổi tham số Argon2id, các hash cũ **vẫn lưu m/t/p trước đây**. Hàm verify phải dùng thông tin trong chuỗi hash để xác minh, còn hash mới dùng tham số đã hiệu chỉnh. Trong thời gian chuyển đổi, một lượt đăng nhập thành công với hash cũ có thể tốn **hai phép tính**: verify cũ, sau đó hash mới.

```mermaid
flowchart TD
    A[Người dùng gửi mật khẩu] --> B[Đọc hash và metadata]
    B --> C[Verify bằng tham số lưu trong hash cũ]
    A --> C
    C --> D{Khớp?}
    D -->|Không| E[Trả lỗi xác thực]
    D -->|Có| F{Cần rehash?}
    F -->|Không| G[Tiếp tục xác thực/MFA]
    F -->|Có| H[Hash lại từ mật khẩu vừa nhập]
    H --> I[Cập nhật có điều kiện theo hash cũ]
    I --> G
```

Ví dụ Python dùng `argon2-cffi`:

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError


current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,
    time_cost=3,
    parallelism=1,
)


def verify_and_rehash_if_needed(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        current_hasher.verify(stored_hash, candidate)
    except (VerificationError, InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        # Chỉ rehash sau khi mật khẩu được xác minh đúng.
        return True, current_hasher.hash(candidate)
    return True, None
```

Nếu trả về hash mới, lưu bằng thao tác **cập nhật có điều kiện** để không ghi đè một lần đổi mật khẩu diễn ra đồng thời:

```sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :old_hash;
```

Các placeholder là tham số truy vấn, cần truyền qua API CSDL hỗ trợ bind parameter. Nếu số dòng cập nhật bằng 0, có thể bản ghi đã thay đổi; không ghi đè.

**Lưu ý về chuyển thuật toán:** `check_needs_rehash` không tự xác minh các định dạng bcrypt, scrypt hoặc PBKDF2 tùy biến. Khi chuyển thuật toán, cần logic phân loại bản ghi và verifier đúng cho thuật toán cũ; chỉ tạo Argon2id sau khi xác minh thành công. Nếu không thể xác minh an toàn, dùng quy trình đặt lại mật khẩu. Không coi việc chạy Argon2id trên chuỗi hash cũ như một sự thay thế tương đương cho hash mật khẩu ban đầu.

### Đo chi phí chuyển đổi ngay trong load test

Giả sử 30% lượt đăng nhập thành công trong tuần đầu thuộc tài khoản còn hash cũ. Các lượt đó có thể làm thêm một phép hash mới, khiến CPU/RAM và độ trễ tăng. Phải mô phỏng tỷ lệ này khi benchmark rollout, không chỉ thử trên tài khoản đã cập nhật.

Với triển khai nhiều node, mọi node cần đọc được cả hash phiên bản cũ và mới. Nếu có thay đổi **pepper** hoặc chuẩn hóa Unicode cùng thời điểm, mỗi bản ghi phải xác minh theo phiên bản tiền xử lý và bí mật tương ứng; đó là những migration riêng, không tự động được giải quyết khi nâng m/t/p.

## 9. Các lớp bảo vệ ngoài benchmark

Một cấu hình Argon2id đã đo tốt vẫn chỉ bảo vệ một phần của hệ thống xác thực:

- **Bảo vệ trước dò đoán ngoại tuyến:** salt ngẫu nhiên riêng, thuật toán chuyên dụng, chi phí phù hợp; mã hóa và phân quyền CSDL/backup để giảm khả năng đối thủ lấy hash.
- **Bảo vệ đăng nhập trực tuyến:** rate limiting theo nhiều tín hiệu, xử lý hàng đợi có giới hạn, không để đầu vào tùy ý kích hoạt vô hạn các tác vụ KDF, MFA và giám sát bất thường.
- **Bảo vệ dữ liệu mật khẩu:** HTTPS/TLS, không log mật khẩu, không cắt ngầm chuỗi Unicode, không lưu bản rõ; định dạng hash đủ metadata để xác minh đúng.
- **Bảo vệ phiên và khôi phục:** token phiên có vòng đời phù hợp, luồng đặt lại mật khẩu một lần dùng và có thời hạn, phát hiện tài khoản bất thường.
- **Bảo vệ hoạt động vận hành:** theo dõi p95/p99, CPU/RAM, OOM, timeout, thay đổi cấu hình, hành vi tấn công, tỷ lệ tài khoản còn hash cũ.

Trong lúc quá tải, không nên tự động giảm cost riêng cho từng yêu cầu để “cứu” API, vì nó tạo ra những hash yếu hoặc chính sách không nhất quán. Thay vào đó, áp dụng admission control, giới hạn concurrency, trả lỗi có kiểm soát khi quá khả năng xử lý và tăng năng lực theo kế hoạch đã đo.

## 10. Các sai lầm benchmark thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đo một lần trên laptop rồi chọn cost production | Không đại diện cho CPU quota, RAM, tải và thư viện của production | Dùng hạ tầng thử nghiệm tương đương, nhiều lượt chạy |
| Chỉ đo trung bình, bỏ qua p95/p99 | Che khuất thời gian chờ khi hàng đợi hoặc CPU bão hòa | Thu nhiều mẫu, đo đuôi độ trễ dưới tải |
| Dùng 30 mẫu và kết luận chính xác p99 | p99 gần như mẫu lớn nhất, nhiễu cao | Dùng số lượng mẫu đủ lớn và khai báo phương pháp percentile |
| Nhầm `m=65536` là 64 KB hoặc 65.536 byte | Đánh giá sai nhu cầu RAM | Đọc đúng KiB: 65.536 KiB = 64 MiB |
| Tăng `p` và nghĩ luôn tăng throughput | Nhiều lane bên trong một hash có thể tranh CPU với các request khác | Đo tải đồng thời và quota thật |
| Đo RSS bằng riêng `tracemalloc` | Có thể bỏ sót bộ nhớ do Argon2 native cấp phát | Dùng RSS/peak/container metrics |
| In mật khẩu/encoded hash vào log để kiểm tra | Tạo thêm dữ liệu nhạy cảm dễ bị rò rỉ | In cấu hình, thời gian và metric đã lọc |
| Đo sai mật khẩu nhưng xem mọi exception là bình thường | Che giấu lỗi thư viện, hash hỏng hoặc thiếu bộ nhớ | Chỉ coi mismatch dự kiến là trường hợp đúng của phép thử |
| Đổi config rồi nói mọi hash đã mạnh lên | Hash cũ vẫn chứa chi phí cũ | Rehash sau verify hợp lệ, có kế hoạch migration |
| Tăng cost tối đa mà không hạn chế concurrency | Có thể gây OOM hoặc làm API từ chối dịch vụ | Đo nguồn lực, giới hạn tác vụ và hàng đợi |
| Chọn hash mạnh rồi cho phép mật khẩu rất phổ biến | Đối thủ vẫn có thể trúng trong ít phép thử | Chặn mật khẩu phổ biến, hỗ trợ password manager và MFA |

## 11. Bài tập tự đánh giá

### Tình huống A — Đọc đơn vị sai

Một developer nhìn thấy `m=65536,t=3,p=1` và cho rằng Argon2id chỉ cần 64 KB RAM. Họ cho phép 100 tác vụ KDF chạy cùng lúc trên container 2 GiB.

**Gợi ý trả lời:** `m` tính theo KiB. Mỗi phép tính cấu hình 64 MiB, nên chỉ phần KDF cho 100 phép đã xấp xỉ **6,25 GiB**, chưa tính overhead. Cần thiết kế lại concurrency, đo peak memory và ngân sách container trước khi load test.

### Tình huống B — Benchmark nhanh nhưng p99 đăng nhập cao

Thời gian verify cô lập là 100 ms, nhưng p99 của API là 3 giây trong giờ cao điểm. Nhóm định tăng `p` để mỗi hash nhanh hơn.

**Gợi ý trả lời:** Phải xác định thời gian nào thuộc KDF và thời gian nào là chờ hàng đợi, DB, CPU throttling hoặc MFA. Tăng `p` có thể khiến nhiều request cạnh tranh CPU mạnh hơn. Hãy đo throughput, hàng đợi và RAM thực dưới tải trước khi quyết định.

### Tình huống C — Đổi cost nhưng không đổi hash cũ

Ứng dụng tăng `time_cost` từ 2 lên 3. Khi kiểm tra CSDL, phần lớn chuỗi hash vẫn ghi `t=2`.

**Gợi ý trả lời:** Điều đó bình thường: tăng cấu hình chỉ áp dụng khi tạo hash mới. Dùng `verify` theo tham số trong bản ghi cũ, rồi `check_needs_rehash` và hash lại sau khi mật khẩu được xác minh thành công. Với tài khoản không đăng nhập, cần chính sách xử lý hoặc đặt lại mật khẩu.

### Tình huống D — Mức tải đo chưa phản ánh migration

Nhóm benchmark chỉ các tài khoản đã có Argon2id cấu hình mới, nhưng sau phát hành hệ thống sẽ có 70% tài khoản dùng hash cũ.

**Gợi ý trả lời:** Lượt đăng nhập đúng của tài khoản cũ có thể phải verify rồi tạo một hash mới, nên tải thực tế cao hơn benchmark. Hãy mô phỏng tỷ lệ nâng cấp và đo lại CPU/RAM, p95/p99, lỗi, giới hạn cạnh tranh trong giai đoạn migration.

### Tình huống E — Phép đo dùng dữ liệu khách hàng

Một người đề xuất lấy 1.000 mật khẩu từ log đăng nhập production để benchmark “đúng độ dài thực tế”.

**Gợi ý trả lời:** Không chấp nhận. Mật khẩu không được xuất hiện trong log và việc dùng dữ liệu bí mật thật làm tăng rủi ro rò rỉ. Tạo mật khẩu tổng hợp với nhiều độ dài/đặc tính Unicode theo chính sách, kiểm thử hành vi mã hóa đầu vào và chỉ lưu metric không chứa bí mật.

## 12. Checklist thực hành trước khi chốt tham số

1. **Ghi rõ mô hình đe dọa:** giả định hash và salt có thể lộ, đánh giá mật khẩu người dùng và các biện pháp bổ sung.
2. **Chọn Argon2id và thư viện phù hợp:** không tự cài đặt thuật toán; xác định m/t/p, phiên bản, salt/hash length và xử lý UTF-8.
3. **Thiết kế ma trận thử:** thay từng tham số có chủ đích và ghi môi trường phần cứng/phần mềm.
4. **Benchmark hash/verify riêng:** dữ liệu giả lập, warm-up, nhiều mẫu, thời gian đo chuẩn và percentile có phương pháp rõ ràng.
5. **Đo RAM/CPU thực:** RSS/peak/container metrics; không nhầm memory_cost với tổng RSS hoặc parallelism với số request.
6. **Kiểm thử tải đại diện:** p50/p95/p99 toàn API, hàng đợi, timeout/503, throughput, CPU throttling và OOM.
7. **Tính chi phí của rehash:** mô phỏng phần trăm hash cũ và lần đăng nhập cần verify + hash mới.
8. **Chọn cấu hình có dự phòng:** đặt ngưỡng dừng và giới hạn concurrency để hệ thống còn phục vụ được khi burst.
9. **Triển khai có kiểm soát:** theo dõi thay đổi ở từng giai đoạn, lưu version/hash metadata, cập nhật CSDL có điều kiện và chuẩn bị phương án rollback.
10. **Đo lại định kỳ:** khi thay đổi hạ tầng, lượng người dùng, thuật toán/thư viện hoặc khi có khuyến nghị bảo mật mới.

Benchmark Argon2id đáng tin cậy phải trả lời được **“một phép hash hoặc verify tốn bao nhiêu?”** và **“dịch vụ xác thực còn ổn định khi nhiều phép tính xảy ra cùng lúc không?”**. Đánh giá cả độ trễ, tài nguyên và kế hoạch nâng cấp hash giúp chọn work factor có ý nghĩa trước nguy cơ dò đoán ngoại tuyến mà vẫn giữ an toàn, khả dụng cho người đăng nhập hợp lệ.
