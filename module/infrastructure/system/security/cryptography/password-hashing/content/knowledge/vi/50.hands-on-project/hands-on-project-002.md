# Project thực hành: Chọn KDF và tham số

Trong project này, bạn sẽ chọn thuật toán băm mật khẩu và hiệu chỉnh tham số cho một dịch vụ đăng nhập giả lập. Bạn sẽ benchmark Argon2id, bcrypt, scrypt và PBKDF2 trên cùng môi trường, đo cả thời gian xác minh lẫn mức tiêu thụ tài nguyên, sau đó đưa ra quyết định dựa trên yêu cầu bảo mật và năng lực phục vụ.

Mục tiêu không phải tìm một bộ tham số tốt nhất cho mọi hệ thống. Một cấu hình phù hợp phải làm cho việc đoán mật khẩu ngoại tuyến tốn kém, đồng thời giữ độ trễ đăng nhập và mức sử dụng CPU/bộ nhớ trong giới hạn vận hành của chính dịch vụ đó.

## 1. Kịch bản và yêu cầu đầu ra

Bạn là kỹ sư phụ trách dịch vụ xác thực có khoảng 50.000 tài khoản. Dịch vụ chạy trong container, có giới hạn CPU và bộ nhớ, và phải phục vụ các đợt đăng nhập tập trung vào đầu giờ làm việc. Hiện tại nhóm muốn chuẩn hóa cấu hình cho mật khẩu mới và lập kế hoạch nâng cấp các hash cũ.

Các yêu cầu của project:

- So sánh bốn lựa chọn Argon2id, bcrypt, scrypt và PBKDF2.
- Dùng salt ngẫu nhiên riêng cho mỗi lần tạo hash.
- Ghi lại thuật toán và đầy đủ tham số cần thiết để xác minh lại hash.
- Đo thời gian tạo hash và verify bằng cùng một máy, runtime và bộ dữ liệu thử nghiệm.
- Đo p50/p95, CPU, bộ nhớ và khả năng xử lý nhiều lần verify đồng thời.
- Chọn một cấu hình mục tiêu và giải thích lý do, giới hạn cũng như phương án tương thích.
- Chứng minh hash cũ có thể được nâng cấp sau khi xác minh mật khẩu thành công.
- Xác nhận rate limit và giới hạn concurrency bảo vệ endpoint khỏi quá tải KDF.

Tất cả phép thử dùng tài khoản và mật khẩu giả lập trong môi trường lab hoặc staging. Không đưa hash production, mật khẩu người dùng thật hay secret vào script, báo cáo hoặc kho mã nguồn.

## 2. Chuẩn bị môi trường lab

Chọn một máy hoặc container đại diện cho môi trường triển khai. Ghi lại hệ điều hành, kiến trúc CPU, số vCPU, giới hạn bộ nhớ, phiên bản Python, phiên bản thư viện và giới hạn container. Nếu benchmark trên laptop nhưng production chạy trên máy khác, kết quả chỉ có giá trị tham khảo và cần chạy lại trên phần cứng đại diện trước khi phê duyệt.

Ví dụ cài thư viện cho Python:

```bash
python -m venv .venv
```

Kích hoạt virtual environment theo hệ điều hành, sau đó cài các dependency:

```bash
python -m pip install argon2-cffi bcrypt
```

`hashlib.scrypt` và `hashlib.pbkdf2_hmac` có sẵn trong Python chuẩn. Ghi phiên bản dependency đã cài vào file lock hoặc báo cáo lab để người khác có thể lặp lại phép đo.

Tạo một mật khẩu thử nghiệm có độ dài vừa phải, không chứa dữ liệu cá nhân và không dùng lại mật khẩu thật. Ví dụ trong script là chuỗi cố định chỉ dành cho lab. Trong hệ thống thật, mật khẩu đến từ người dùng và không được hard-code.

## 3. Xác định tiêu chí trước khi benchmark

Trước khi chạy thử, viết ra các giới hạn để tránh chọn thuật toán chỉ vì một lần đo có vẻ nhanh.

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Bảo mật | Thuật toán có phù hợp cho password hashing và còn được duy trì không? |
| Chi phí đoán ngoại tuyến | Tham số có làm tăng đáng kể chi phí CPU/bộ nhớ cho mỗi lần thử không? |
| Độ trễ | p95/p99 verify có nằm trong mục tiêu trải nghiệm đăng nhập không? |
| Bộ nhớ | Bao nhiêu phép verify có thể chạy đồng thời trước khi chạm giới hạn RAM? |
| Thông lượng | Dịch vụ có xử lý được tải bình thường và burst dự kiến không? |
| Tương thích | Có hỗ trợ runtime, thư viện, định dạng lưu và yêu cầu triển khai hiện tại không? |
| Vận hành | Có thể benchmark, giám sát, nâng cấp tham số và xử lý hash legacy không? |

Đặt SLO cho endpoint đăng nhập và ngân sách tài nguyên dành riêng cho KDF. Ví dụ, nhóm có thể đặt mục tiêu p95 verify dưới một ngưỡng nội bộ và dành một phần bộ nhớ container cho worker KDF; con số cụ thể phải lấy từ yêu cầu dịch vụ, không sao chép từ project này.

## 4. Chọn bộ tham số khởi đầu cho lab

Để bắt đầu so sánh, có thể dùng các cấu hình thử nghiệm sau. Đây là baseline lab để thu thập dữ liệu, không phải cấu hình production áp dụng cho mọi máy.

| Thuật toán | Cấu hình lab ban đầu | Ý nghĩa |
|---|---|---|
| Argon2id | memory cost 19 MiB, time cost 2, parallelism 1 | KDF memory-hard; memory cost được truyền cho thư viện theo KiB |
| bcrypt | cost factor 12 | Chi phí tăng theo cấp số nhân khi tăng cost; cần kiểm tra giới hạn đầu vào của thư viện |
| scrypt | `N=2^14`, `r=8`, `p=1` | Memory-hard; mức bộ nhớ xấp xỉ phụ thuộc `128 × N × r` byte, cộng overhead |
| PBKDF2 | HMAC-SHA-256, 600.000 iterations | Tương thích rộng; chi phí chủ yếu theo CPU và số vòng lặp |

Các giá trị này chỉ là điểm bắt đầu. Kiểm tra hướng dẫn bảo mật hiện hành, yêu cầu của môi trường và phiên bản thư viện trước khi chọn tham số thực tế. Không giảm tham số dưới mức chính sách chỉ để làm benchmark chạy nhanh hơn.

## 5. Viết benchmark tạo hash và verify

Script sau đo riêng thời gian tạo hash và xác minh. Mỗi lần tạo hash sinh salt mới. Mỗi lần verify sử dụng đúng bản ghi vừa tạo. Script dùng cùng mật khẩu lab cho các thuật toán để so sánh trên cùng điều kiện đầu vào.

Lưu thành `benchmark_kdf.py`:

```python
import hashlib
import hmac
import os
import statistics
import time

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


PASSWORD = b"Lab-only password with enough length 2026!"
WRONG_PASSWORD = b"This is a different lab password."
REPEATS = 20

argon = PasswordHasher(
    time_cost=2,
    memory_cost=19 * 1024,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def argon_hash(password):
    return argon.hash(password.decode("utf-8"))


def argon_verify(encoded, password):
    try:
        return argon.verify(encoded, password.decode("utf-8"))
    except VerifyMismatchError:
        return False


def bcrypt_hash(password):
    return bcrypt.hashpw(password, bcrypt.gensalt(rounds=12))


def bcrypt_verify(encoded, password):
    return bcrypt.checkpw(password, encoded)


def scrypt_hash(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return salt, digest


def scrypt_verify(record, password):
    salt, expected = record
    actual = hashlib.scrypt(
        password,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected)


def pbkdf2_hash(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password, salt, 600_000, dklen=32
    )
    return salt, digest


def pbkdf2_verify(record, password):
    salt, expected = record
    actual = hashlib.pbkdf2_hmac(
        "sha256", password, salt, 600_000, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def timed_call(function, *args):
    started = time.perf_counter()
    result = function(*args)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return result, elapsed_ms


def percentile95(values):
    return statistics.quantiles(values, n=20, method="inclusive")[18]


def benchmark(name, make_hash, verify_hash):
    hash_times = []
    verify_times = []

    for _ in range(REPEATS):
        record, hash_ms = timed_call(make_hash, PASSWORD)
        valid, verify_ms = timed_call(verify_hash, record, PASSWORD)
        assert valid, f"{name}: correct password did not verify"
        assert not verify_hash(record, WRONG_PASSWORD), (
            f"{name}: wrong password was accepted"
        )
        hash_times.append(hash_ms)
        verify_times.append(verify_ms)

    return {
        "algorithm": name,
        "hash_median_ms": statistics.median(hash_times),
        "verify_median_ms": statistics.median(verify_times),
        "verify_p95_ms": percentile95(verify_times),
    }


if __name__ == "__main__":
    cases = [
        ("Argon2id", argon_hash, argon_verify),
        ("bcrypt", bcrypt_hash, bcrypt_verify),
        ("scrypt", scrypt_hash, scrypt_verify),
        ("PBKDF2-SHA256", pbkdf2_hash, pbkdf2_verify),
    ]

    for case in cases:
        print(benchmark(*case))
```

Chạy script:

```bash
python benchmark_kdf.py
```

Script là công cụ học tập đơn giản. Nó chưa đo mức sử dụng bộ nhớ, CPU theo tiến trình hoặc thông lượng đồng thời. Với Argon2id và scrypt, cần bổ sung đo tài nguyên ở cấp process/container bằng công cụ phù hợp của hệ điều hành hoặc nền tảng. Khi đưa vào ứng dụng thật, lưu metadata tham số cùng salt và digest; hai hàm scrypt/PBKDF2 trong script chỉ trả tuple để minh họa phép tính, chưa phải serializer định dạng lưu hoàn chỉnh.

## 6. Đọc kết quả benchmark

Chạy mỗi cấu hình nhiều lần, loại lần chạy khởi động nếu runtime có chi phí warm-up, và ghi median cùng p95. Không so sánh kết quả đo trên các máy khác nhau như thể điều kiện tương đương.

Tạo bảng kết quả có ít nhất các cột:

| Thuật toán | Tham số | Hash median | Verify median | Verify p95 | Peak memory | CPU | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| Argon2id | m/t/p | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Memory-hard |
| bcrypt | cost | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Kiểm tra giới hạn đầu vào |
| scrypt | N/r/p | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Memory-hard |
| PBKDF2 | PRF/iterations | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | CPU-bound |

Không điền số liệu ước đoán. Ghi cả phiên bản thư viện, CPU, RAM, giới hạn container và số lần lặp. Nếu một thuật toán nhanh hơn, hỏi xem nó có đang dùng chi phí bảo vệ thấp hơn hay không. So sánh có ý nghĩa khi từng cấu hình đã đạt mức bảo vệ tối thiểu mà tổ chức chấp nhận.

## 7. Hiệu chỉnh tham số theo mục tiêu

Sau baseline, điều chỉnh từng tham số một để quan sát tác động. Không đổi nhiều biến cùng lúc vì sẽ khó biết yếu tố nào gây ra thay đổi.

### Argon2id

- Tăng `memory_cost` để tăng lượng bộ nhớ cho mỗi lần verify; kiểm tra tổng RAM khi có nhiều request đồng thời.
- Tăng `time_cost` để tăng số vòng xử lý; đo tác động tới latency.
- Điều chỉnh `parallelism` theo số lõi CPU và cách thư viện triển khai; không giả định tăng parallelism luôn làm một request nhanh hơn khi nhiều request cùng chạy.

### bcrypt

- Tăng cost factor từng bước và đo thời gian verify; chi phí tăng theo cấp số nhân.
- Xác minh prefix và hành vi tương thích của phiên bản thư viện.
- Kiểm thử mật khẩu dài theo giới hạn byte của thư viện, bảo đảm ứng dụng không âm thầm cắt đầu vào.

### scrypt

- Tăng `N` để tăng chi phí tính toán và bộ nhớ theo đặc tính thuật toán.
- Đánh giá `r` và `p` cùng giới hạn bộ nhớ, thời gian và khả năng song song.
- Kiểm tra `maxmem`/giới hạn bộ nhớ của runtime nếu API cung cấp; cấu hình giới hạn phải đủ cho tham số đã chọn và không mở đường tiêu thụ tài nguyên vô hạn.

### PBKDF2

- Chọn PRF được thư viện và chính sách hỗ trợ.
- Tăng iteration count theo hướng dẫn hiện hành và benchmark thực tế.
- Ghi rõ độ dài digest, salt và phiên bản định dạng; không chỉ lưu số vòng lặp trong tài liệu rời.

Sau mỗi thay đổi, chạy lại benchmark đơn lẻ và kiểm tra verify với mật khẩu đúng/sai. Ghi cấu hình cũ, cấu hình mới, kết quả, lý do và người phê duyệt.

## 8. Tính concurrency và ngân sách bộ nhớ

Độ trễ của một phép verify chưa đủ để đánh giá năng lực dịch vụ. Một cấu hình memory-hard có thể chạy tốt ở một request nhưng gây OOM khi nhiều request cùng lúc.

Ước lượng ban đầu cho Argon2id:

\[
M_{KDF} \approx m \times C
\]

Trong đó `m` là memory cost cho một phép verify và `C` là số phép verify đồng thời. Với ví dụ 19 MiB và 20 phép verify cùng lúc, phần bộ nhớ dành cho KDF đã xấp xỉ 380 MiB, chưa tính runtime, ứng dụng, allocator và overhead.

Với scrypt, thành phần bộ nhớ chính có thể ước lượng gần đúng bằng:

\[
M_{scrypt} \approx 128 \times N \times r
\]

Đây là ước lượng cho một phép tính, chưa bao gồm overhead của thư viện và hệ điều hành. Đo peak memory thực tế để xác định concurrency an toàn.

Tính giới hạn worker từ ngân sách tài nguyên:

\[
C_{max} \leq \left\lfloor
\frac{M_{budget}-M_{overhead}}{M_{per\ verify}}
\right\rfloor
\]

Giới hạn thực tế còn phải xét CPU, latency, số request ngoài KDF và headroom cho burst. Không đặt concurrency bằng toàn bộ RAM chia cho memory cost vì ứng dụng còn cần bộ nhớ cho các thành phần khác.

Trong thử nghiệm tải, tăng số request đồng thời theo từng nấc. Theo dõi p95/p99, throughput, queue depth, CPU, RAM, swap, timeout và OOM. Khi hàng đợi tăng liên tục, hệ thống cần backpressure hoặc từ chối có kiểm soát thay vì tiếp tục nhận request vô hạn.

## 9. Thiết kế giới hạn xác thực quanh KDF

Đặt rate limit trước bước verify để request vượt ngưỡng không tiêu tốn chi phí KDF. Kết hợp giới hạn theo tài khoản, nguồn gửi và toàn dịch vụ. Bổ sung semaphore hoặc worker pool để giới hạn số phép KDF đang chạy cùng lúc.

Luồng xử lý đề xuất:

```text
Nhận request đăng nhập
        |
        v
Chuẩn hóa định danh và xác định nguồn gửi đáng tin cậy
        |
        v
Kiểm tra rate limit theo tài khoản/IP/toàn dịch vụ
        |
        +---- Vượt ngưỡng ----> Trả phản hồi giới hạn phù hợp
        |
        v
Kiểm tra slot worker KDF và hàng đợi có giới hạn
        |
        +---- Hết năng lực ----> Backpressure hoặc từ chối có kiểm soát
        |
        v
Đọc hash và kiểm tra định dạng/tham số trong allowlist
        |
        v
Verify bằng KDF
        |
        v
Nếu thành công: kiểm tra needs_rehash và cập nhật có điều kiện
```

Không chỉ giới hạn theo IP vì nhiều người có thể dùng chung NAT và tấn công có thể phân tán. Không chỉ khóa tài khoản theo số lần sai vì kẻ tấn công có thể gây từ chối dịch vụ cho người dùng hợp lệ. Ghi metric tổng hợp cho quyết định rate limit, số phép verify đồng thời và hàng đợi.

## 10. Chọn thuật toán và tham số mục tiêu

Sau khi đo, lập decision record có lý do rõ ràng. Bảng dưới đây là hướng tham khảo khi cân nhắc:

| Lựa chọn | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Argon2id | Mặc định ưu tiên cho hệ thống mới khi thư viện và môi trường hỗ trợ tốt | Cần quản lý memory cost, concurrency và benchmark theo container limit |
| scrypt | Khi cần KDF memory-hard và có thư viện được duy trì, tương thích | Phải kiểm soát `N`, `r`, `p` và giới hạn bộ nhớ |
| bcrypt | Khi duy trì hệ thống cũ hoặc cần tương thích định dạng hiện hữu | Có giới hạn đầu vào theo byte và cost chủ yếu tăng thời gian CPU |
| PBKDF2 | Khi yêu cầu tương thích hoặc môi trường mật mã được phê duyệt cần PBKDF2 | Chọn PRF/iteration phù hợp; không xem số vòng lặp cũ là đủ cho hiện tại |

Argon2id thường là lựa chọn tốt để bắt đầu cho hệ thống mới. Tuy nhiên, quyết định cuối phải tính tới yêu cầu triển khai, thư viện được hỗ trợ, chính sách của tổ chức, benchmark và năng lực vận hành. Nếu có yêu cầu tuân thủ hoặc module mật mã được xác thực, xác minh thuật toán và cách triển khai được phép trước khi phê duyệt.

Decision record cần nêu:

- Thuật toán, phiên bản và thư viện.
- Tham số chính xác và định dạng lưu.
- Kết quả benchmark trên phần cứng đại diện.
- SLO latency, memory budget và concurrency tối đa.
- Lý do chọn, phương án bị loại và các rủi ro còn lại.
- Cách rehash hash cũ, thời hạn tương thích và xử lý tài khoản không hoạt động.
- Người phê duyệt, ngày hiệu lực và điều kiện cần benchmark lại.

## 11. Thực hành verify và nâng cấp hash

Một ứng dụng cần lưu metadata cùng hash để verify đúng tham số đã dùng lúc tạo. Argon2id và bcrypt thường cung cấp chuỗi tự mô tả qua thư viện. Với scrypt/PBKDF2, nếu thư viện không trả định dạng tự mô tả, ứng dụng phải lưu algorithm ID, version, tham số, salt và digest theo schema đã được kiểm thử.

Pseudo-code cho luồng nâng cấp:

```python
def authenticate(user, password):
    record = credential_store.load(user.id)
    verify_result = verify_with_allowed_format(record, password)

    if not verify_result:
        return authentication_failed()

    if needs_rehash(record, current_policy):
        replacement = hash_password(password, current_policy)
        credential_store.compare_and_swap(
            user.id,
            expected_record_version=record.version,
            new_hash=replacement,
        )

    return authentication_succeeded()
```

Đây là pseudo-code; tên hàm và cách cập nhật phải được thay bằng API thực tế. `compare_and_swap` hoặc cập nhật có điều kiện ngăn một request đăng nhập ghi đè hash mới được tạo bởi thao tác đổi mật khẩu đồng thời. Không ghi password hoặc giá trị hash đầy đủ vào log.

Thực hành các trường hợp:

1. Tạo hash mới theo chính sách mục tiêu và xác minh mật khẩu đúng.
2. Xác minh mật khẩu sai phải trả thất bại.
3. Tạo hai hash cho cùng một mật khẩu; salt khác nhau phải làm hai chuỗi hash khác nhau, nhưng cả hai đều verify được.
4. Tạo một bản ghi legacy bằng cấu hình lab cũ; xác minh thành công rồi kiểm tra `needs_rehash`.
5. Rehash bằng cấu hình mục tiêu và xác minh lại mật khẩu.
6. Mô phỏng hai request cùng cập nhật; thao tác cũ không được ghi đè bản ghi mới hơn.
7. Thử bản ghi có algorithm ID không hỗ trợ hoặc tham số vượt giới hạn; hệ thống phải từ chối an toàn trước khi chạy KDF tốn tài nguyên.

## 12. Kiểm thử và tiêu chí đạt

Hoàn thành ma trận kiểm thử sau trong môi trường lab:

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Hash cùng mật khẩu hai lần | Salt khác nhau và hai hash khác nhau |
| Verify mật khẩu đúng | Thành công cho mọi định dạng được hỗ trợ |
| Verify mật khẩu sai | Thất bại; không tiết lộ chi tiết tài khoản |
| Định dạng bị cắt cụt hoặc sai phiên bản | Bị từ chối an toàn và có mã lỗi nội bộ |
| Tham số KDF ngoài allowlist | Không thực thi phép tính với chi phí bất thường |
| Rehash sau verify thành công | Hash mới dùng chính sách hiện hành và verify được |
| Cập nhật đồng thời | Không ghi đè thay đổi mật khẩu mới hơn |
| Rate limit vượt ngưỡng | Request bị từ chối trước bước KDF |
| Đạt concurrency mục tiêu | p95/p99 và tài nguyên nằm trong ngân sách |
| Vượt concurrency mục tiêu | Queue/backpressure hoạt động; không có OOM hoặc hàng đợi vô hạn |
| Log/telemetry | Không chứa mật khẩu, hash, salt, pepper hoặc token |

Project đạt khi có thể chứng minh cấu hình đã chọn thỏa yêu cầu bảo mật nội bộ, SLO đăng nhập và giới hạn tài nguyên trên phần cứng đại diện; có kế hoạch rehash cho dữ liệu cũ; và có bằng chứng kiểm thử cho các trường hợp đúng, sai, lỗi định dạng và tải đồng thời.

## 13. Hồ sơ bàn giao

Tạo một thư mục kết quả gồm các mục sau:

```text
kdf-selection-project/
  environment.md
  benchmark_kdf.py
  benchmark-results.csv
  resource-test-results.csv
  kdf-decision-record.md
  target-configuration.yml
  migration-plan.md
  test-report.md
  monitoring-and-runbook.md
```

Nội dung tối thiểu:

- `environment.md`: CPU, RAM, container limit, hệ điều hành, runtime và phiên bản thư viện.
- `benchmark-results.csv`: hash/verify median và p95, số lần đo và tham số chính xác.
- `resource-test-results.csv`: peak memory, CPU, throughput, concurrency, queue và timeout.
- `kdf-decision-record.md`: lựa chọn thuật toán, tham số, lý do và phê duyệt.
- `target-configuration.yml`: cấu hình mục tiêu không chứa secret.
- `migration-plan.md`: định dạng legacy, cách verify-then-rehash, thời hạn hỗ trợ và xử lý tài khoản không hoạt động.
- `test-report.md`: kết quả ma trận kiểm thử và lỗi đã xử lý.
- `monitoring-and-runbook.md`: metric, ngưỡng cảnh báo, giới hạn concurrency và bước điều tra.

Không đưa mật khẩu thử nghiệm nhạy cảm, hash production, pepper hoặc token vào các tệp bàn giao. Dùng dữ liệu giả và kiểm tra nội dung trước khi chia sẻ.

## 14. Câu hỏi tự đánh giá

1. Vì sao không thể chọn KDF chỉ dựa trên thời gian hash nhanh nhất?
2. Salt giải quyết vấn đề gì và vì sao không cần giữ bí mật?
3. Pepper bổ sung lớp bảo vệ nào, và vì sao việc xoay pepper không tự bảo vệ bản hash cũ đã bị lấy cùng pepper cũ?
4. Vì sao Argon2id cần đo bộ nhớ khi tăng concurrency?
5. Khi nào PBKDF2 hoặc bcrypt có thể được giữ lại vì tương thích hoặc yêu cầu môi trường?
6. Vì sao không thể chuyển hash cũ sang thuật toán mới nếu không có mật khẩu gốc?
7. `needs_rehash` nên chạy ở thời điểm nào và vì sao cần cập nhật có điều kiện?
8. Vì sao rate limit phải chạy trước KDF và cần thêm giới hạn tổng số verify đồng thời?
9. Những metric nào giúp nhận biết KDF đang gây quá tải?
10. Khi nào phải benchmark lại cấu hình đã chọn?

## 15. Thang đánh giá project

| Hạng mục | Điểm |
|---|---:|
| Chuẩn bị môi trường và ghi nhận phiên bản | 10 |
| Benchmark đủ bốn thuật toán, có median/p95 và tham số rõ | 20 |
| Đo CPU, bộ nhớ và concurrency | 20 |
| Quyết định KDF/tham số có căn cứ và phù hợp SLO | 15 |
| Verify, salt, định dạng và rehash hoạt động đúng | 15 |
| Rate limit, giới hạn worker và xử lý lỗi an toàn | 10 |
| Hồ sơ bàn giao, giám sát và runbook đầy đủ | 10 |
| **Tổng** | **100** |

Điểm đạt đề xuất là 80/100, đồng thời không có lỗi nghiêm trọng như lưu mật khẩu rõ, dùng hash nhanh tổng quát thay cho password KDF, dùng salt cố định, ghi secret vào log hoặc cho phép tham số hash không giới hạn. Các tiêu chí này phải được đáp ứng dù tổng điểm đạt.

Kết quả project là một quyết định có thể giải thích và tái lập: thuật toán cùng tham số được chọn dựa trên benchmark, giới hạn tài nguyên và yêu cầu bảo mật; hash cũ có lộ trình chuyển đổi; và luồng đăng nhập có cơ chế bảo vệ để KDF duy trì được chi phí phù hợp trong điều kiện vận hành thực tế.
