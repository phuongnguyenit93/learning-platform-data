# Đo lường và điều chỉnh work factor cho password hashing

Khi lưu mật khẩu, chọn đúng thuật toán mới là một nửa công việc. **Work factor** (chi phí tính toán) quyết định mỗi lần tạo hoặc kiểm tra password hash cần bao nhiêu thời gian và tài nguyên. Nếu chi phí quá thấp, kẻ tấn công lấy được cơ sở dữ liệu hash có thể thử nhiều mật khẩu ứng viên ngoại tuyến. Nếu chi phí quá cao, mỗi lượt đăng nhập hợp lệ tiêu thụ quá nhiều CPU/RAM, làm chậm dịch vụ và có thể khiến hệ thống dễ bị từ chối dịch vụ.

Vì vậy, không nên hỏi đơn giản “Argon2id nên đặt bao nhiêu vòng lặp?” mà cần hỏi: **“Với phần cứng, lượng truy cập, mục tiêu độ trễ và mô hình đe dọa của hệ thống này, cấu hình nào tăng chi phí tấn công trong giới hạn tài nguyên có thể vận hành ổn định?”** Bài học này trình bày cách đo đạc, chọn tham số, kiểm tra dưới tải, triển khai thay đổi và nâng cấp những hash đã lưu.

## 1. Work factor bảo vệ trước kiểu tấn công nào?

Giả sử kẻ tấn công lấy được một bản backup chứa tên tài khoản, salt, thuật toán, tham số và password hash. Họ có thể chạy một chương trình thử đoán **ngoại tuyến**, hoàn toàn không gửi yêu cầu đến máy chủ đăng nhập. Giới hạn tốc độ đăng nhập của ứng dụng không kiểm soát được số phép thử trên thiết bị của họ.

Password hashing chuyên dụng làm cho việc kiểm tra mỗi mật khẩu ứng viên trở nên tốn tài nguyên:

- **Argon2id:** điều chỉnh bộ nhớ, số lượt xử lý và mức song song; thiết kế tiêu tốn bộ nhớ, giúp hạn chế lợi thế thử đoán quy mô lớn trên phần cứng chuyên dụng.
- **scrypt:** cũng thuộc nhóm tiêu tốn bộ nhớ, có bộ tham số riêng liên quan đến chi phí CPU/RAM và song song.
- **bcrypt:** có tham số cost làm tăng chi phí xử lý; nhiều triển khai còn có giới hạn đầu vào **72 byte** cần quản lý minh bạch.
- **PBKDF2:** lặp phép tính dựa trên HMAC; số vòng lặp càng cao, chi phí CPU càng lớn. Nó thường được dùng khi có yêu cầu tương thích hoặc tiêu chuẩn triển khai.

**Không có work factor nào biến mật khẩu yếu thành mật khẩu mạnh.** Nếu người dùng chọn một mật khẩu xuất hiện ngay trong vài lần thử đầu tiên, đối thủ vẫn có thể tìm ra nó. Salt ngẫu nhiên riêng cho từng bản ghi và chi phí tính toán đủ cao là cần thiết nhưng vẫn phải kết hợp với mật khẩu khó đoán, MFA và bảo vệ backup.

### Phân biệt work factor với entropy

| Thành phần | Câu hỏi được giải quyết | Giới hạn |
| --- | --- | --- |
| **Entropy hoặc khả năng đoán của mật khẩu** | Có bao nhiêu ứng viên và thứ tự nào đối thủ có khả năng thử? | Mật khẩu phổ biến vẫn có thể trúng ngay |
| **Salt riêng** | Có thể tái sử dụng phép tính/bảng hash giữa nhiều bản ghi không? | Salt không cần bí mật và không làm chậm đáng kể một lần tính |
| **Work factor** | Mỗi lần thử tốn bao nhiêu CPU, bộ nhớ và thời gian? | Không ngăn được mọi phép thử và tiêu tốn tài nguyên ở cả phía máy chủ |
| **Pepper được giữ độc lập (nếu dùng)** | Đối thủ chỉ có CSDL hash có đủ bí mật để kiểm tra ứng viên không? | Lợi ích giảm mạnh nếu pepper hoặc máy chủ ứng dụng bị chiếm |
| **Rate limiting/MFA** | Đối thủ có thể đăng nhập trực tuyến hoặc sử dụng mật khẩu vừa đoán được dễ dàng không? | Không làm chậm trực tiếp việc thử hash ngoại tuyến |

## 2. Work factor không phải một con số dùng chung cho mọi thuật toán

Các thuật toán dùng tên tham số và cơ chế chi phí khác nhau. Không thể suy ra “Argon2id time cost = 3” tương đương “bcrypt cost = 12” hoặc “PBKDF2 300.000 vòng” bằng cách so sánh các số.

| Thuật toán | Các tham số thường gặp | Điều cần hiểu khi điều chỉnh |
| --- | --- | --- |
| **Argon2id** | `memory_cost` (`m`, KiB), `time_cost` (`t`), `parallelism` (`p`) | Tăng `m` làm yêu cầu bộ nhớ lớn hơn; tăng `t` làm thêm lượt xử lý; `p` điều khiển số lane song song và tùy thư viện/phần cứng ảnh hưởng cách chạy |
| **scrypt** | `N` (CPU/memory cost), `r` (block size), `p` (parallelization) | Với cấu hình phổ biến, RAM cần thiết xấp xỉ `128 × N × r` byte cho phần tính toán chính; thời gian phụ thuộc cả ba tham số và thư viện |
| **bcrypt** | `cost` (logarithmic rounds) | Tăng `cost` thêm một đơn vị thường làm lượng công việc cốt lõi xấp xỉ gấp đôi; phải đo thời gian thực tế |
| **PBKDF2-HMAC** | Thuật toán HMAC, số vòng lặp, chiều dài đầu ra | Khi các yếu tố khác giữ nguyên, tăng số vòng lặp thường tăng gần tuyến tính lượng công việc |

### Đọc đúng đơn vị của Argon2id

Ví dụ chuỗi định dạng Argon2id có thể mang tham số:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

- `m=65536` biểu thị **65.536 KiB = 64 MiB** bộ nhớ theo cấu hình Argon2, không phải 65.536 byte.
- `t=3` là số lượt xử lý theo thuật toán, **không** có nghĩa đúng 3 giây.
- `p=1` là tham số song song của Argon2, **không** đồng nghĩa hệ thống chỉ có thể xử lý một đăng nhập tại một thời điểm.

Đây là một **cấu hình minh họa để benchmark**, không phải giá trị tối ưu hay yêu cầu cứng áp dụng cho mọi máy chủ. Chọn tham số cuối cùng phải dựa trên đo đạc, giới hạn tài nguyên và yêu cầu bảo mật hiện hành của tổ chức.

### Khi nào tăng bộ nhớ, khi nào tăng thời gian?

Tăng bộ nhớ của Argon2id/scrypt có thể làm tăng chi phí đối với những đối thủ muốn xử lý nhiều ứng viên song song bằng phần cứng có bộ nhớ hạn chế. Tăng số lượt tính toán cũng tăng thời gian cho mỗi phép thử. Nhưng hai thay đổi có tác động khác nhau lên RAM/CPU máy chủ. Không suy ra mức tăng khả năng phòng thủ chỉ từ thời gian chạy ở laptop; cần hiểu loại phần cứng mà kẻ tấn công có thể dùng.

Với bcrypt hoặc PBKDF2, không có cùng một nút điều chỉnh memory-hard như Argon2id/scrypt. Khi nền tảng và yêu cầu cho phép, việc lựa chọn đúng họ thuật toán có thể có ý nghĩa hơn chỉ tăng số vòng xử lý vô hạn.

## 3. Định nghĩa mục tiêu đo trước khi benchmark

Độ trễ đo được cần gắn với một **ngân sách phục vụ** rõ ràng. Không thể có một ngưỡng thời gian phù hợp với mọi ứng dụng, vì tải đăng nhập, hạ tầng và mức bảo vệ mong muốn khác nhau.

Trước khi đo, ghi lại:

1. **Luồng cần bảo vệ:** đăng ký, đăng nhập, đổi mật khẩu, đặt lại mật khẩu và rehash sau đăng nhập thành công. Những luồng này tạo số phép tính hash/verify khác nhau.
2. **Tài nguyên thực tế:** CPU, RAM có thể sử dụng của container/VM, số worker xử lý yêu cầu, mức song song, chính sách autoscale và giới hạn bộ nhớ.
3. **Đặc tính tải:** lượt đăng nhập/giây ở mức trung bình và đỉnh, lưu lượng burst, số đăng ký/đổi mật khẩu, tỉ lệ mật khẩu sai và khả năng bị spam endpoint xác thực.
4. **Chỉ tiêu trải nghiệm:** mục tiêu `p50`, `p95`, `p99` của toàn bộ API đăng nhập; bao nhiêu phần trong đó có thể dùng cho riêng thao tác KDF.
5. **Mục tiêu chống tấn công:** giả định hash bị lộ, thuật toán đang dùng, mức độ mạnh của mật khẩu, nguy cơ đối thủ có phần cứng chạy nhiều phép thử.
6. **Giới hạn vận hành:** mức RAM/CPU dự phòng, hàng đợi hợp lệ, độ trễ khi hệ thống chịu tải, nguy cơ timeout và mức tài nguyên có thể chấp nhận cho một yêu cầu.

**p50** là giá trị trung vị, **p95** là ngưỡng mà khoảng 95% mẫu không vượt quá, **p99** là ngưỡng tương tự cho khoảng 99% mẫu (với cách tính percentile được công bố). Chỉ báo cáo **trung bình** có thể che giấu đuôi độ trễ khi CPU/RAM bị cạnh tranh.

### Cần đo riêng những gì?

| Chỉ số | Đo ở đâu? | Dùng để quyết định điều gì? |
| --- | --- | --- |
| Thời gian `hash()` | Trong xử lý đăng ký, đổi/đặt lại mật khẩu, rehash | Chi phí tạo verifier mới |
| Thời gian `verify()` đúng mật khẩu | Trong hàm thư viện, đã có hash được tạo trước | Chi phí kiểm tra mật khẩu hợp lệ |
| Thời gian `verify()` sai mật khẩu | Trong hàm thư viện với đầu vào mẫu | Phát hiện khác biệt về thời gian/cách xử lý và tải khi bị thử sai |
| `p50/p95/p99` toàn API đăng nhập | Trên tầng HTTP và phần logic nghiệp vụ | Trải nghiệm người dùng và mục tiêu SLO |
| RSS / peak resident memory / bộ nhớ container | Ở hệ điều hành, container runtime hoặc APM | Số xác minh đồng thời có thể chịu được |
| CPU utilization, run queue và thời gian chờ | Ở máy chủ/container | Mức bão hòa và khả năng mở rộng |
| Độ dài hàng đợi, số worker bận, 429/503/timeout | Tầng API, queue, load balancer | Phát hiện tắc nghẽn hoặc từ chối dịch vụ |
| Tỉ lệ hash cần nâng cấp | Theo metadata hash, không từ mật khẩu gốc | Lập kế hoạch tài nguyên cho rehash |

**Đừng trộn thời gian KDF với thời gian chờ CSDL, mạng, MFA hoặc tạo phiên** khi đánh giá riêng work factor. Tuy vậy, khi chọn cấu hình cuối cùng phải đo lại **toàn bộ luồng đăng nhập**, vì tổng trải nghiệm là điều người dùng nhìn thấy.

## 4. Quy trình benchmark đáng tin cậy

Một phép đo đơn lẻ trên máy phát triển chỉ giúp phát hiện lỗi rõ ràng. Để hiệu chỉnh tham số, nên thực hiện một chuỗi thử nghiệm có thể lặp lại:

1. **Dùng môi trường đại diện production:** cùng kiến trúc CPU, cấu hình cgroup/container, giới hạn RAM, phiên bản thư viện và cách khởi chạy dịch vụ. Ghi rõ thông tin này cùng kết quả.
2. **Tạo mật khẩu thử nghiệm tổng hợp:** không sử dụng mật khẩu thật từ CSDL, log hoặc dữ liệu của người dùng. Tạo hash một lần theo cấu hình định đo rồi kiểm tra lại nhiều lần.
3. **Warm up:** chạy một số lượt trước khi thu mẫu để giảm ảnh hưởng khởi tạo tiến trình, bộ nhớ, JIT/runtime hoặc thư viện.
4. **Đo riêng hash và verify**, cả mật khẩu đúng và sai; ghi số lần đo, điều kiện tải, thời gian chạy và phương pháp tính percentile.
5. **Đo nhiều cấu hình** theo từng mức thay đổi có kiểm soát. Với Argon2id, thay bộ nhớ, thời gian hoặc song song có chủ đích để biết yếu tố nào gây thay đổi.
6. **Kiểm tra dưới tải đồng thời** theo lưu lượng điển hình, lưu lượng đỉnh và các đợt burst; quan sát bộ nhớ thực, hàng đợi, CPU, độ trễ p95/p99 và tỉ lệ lỗi.
7. **Lặp lại trên nhiều lần chạy** để loại bỏ nhiễu do máy chia sẻ tài nguyên, autoscaling, sự kiện GC hoặc tác vụ nền. So sánh kết quả trên cùng cơ sở phần cứng/giới hạn.
8. **Dự phòng năng lực** cho các đợt truy cập bất thường, lỗi downstream và những dịch vụ khác dùng chung máy; không chọn cấu hình chỉ vừa đủ trong điều kiện lý tưởng.

Không chạy thử các cấu hình memory-hard quá lớn trên production hoặc trong một job sinh hàng trăm tác vụ đồng thời khi chưa đặt giới hạn RAM. Một load test không giới hạn bản thân có thể làm cạn tài nguyên giống một cuộc tấn công.

### Bộ dữ liệu kết quả minh họa

Bảng sau là **số liệu giả định** để minh họa cách phân tích. Chúng **không phải benchmark thực đo**, không phải khuyến nghị tham số mặc định.

| Cấu hình Argon2id giả định | `verify` p50 ở mức tải thấp | `verify` p95 khi có tải | Bộ nhớ lý thuyết cho 40 phép tính đồng thời |
| --- | ---: | ---: | ---: |
| `m=19456 KiB, t=2, p=1` | 35 ms | 65 ms | ~760 MiB |
| `m=65536 KiB, t=2, p=1` | 95 ms | 190 ms | ~2,5 GiB |
| `m=65536 KiB, t=3, p=1` | 145 ms | 310 ms | ~2,5 GiB |

Không được chọn hàng “nhanh nhất” hoặc “chậm nhất” chỉ dựa trên bảng. Cần xác định liệu cấu hình có đáp ứng **ngân sách độ trễ toàn API và lượng RAM dự phòng** hay không; sau đó cân nhắc mức chống dò đoán phù hợp. Số liệu phải được thay bằng kết quả của chính hệ thống trước khi đưa ra quyết định.

## 5. Ví dụ Python: đo Argon2id bằng dữ liệu giả lập

Ví dụ dùng thư viện `argon2-cffi`, `time.perf_counter()` và mật khẩu tổng hợp được sinh bằng `secrets`. Mục tiêu là tạo phép đo **lặp lại và dễ đối chiếu**, không phải một công cụ benchmark production hoàn chỉnh.

```python
import math
import secrets
import statistics
import time

from argon2 import PasswordHasher


def nearest_rank_percentile(samples_ms: list[float], percentile: int) -> float:
    if not samples_ms:
        raise ValueError("Need at least one sample")
    ordered = sorted(samples_ms)
    rank = math.ceil(len(ordered) * percentile / 100)
    return ordered[max(0, rank - 1)]


def benchmark_argon2id(
    memory_cost_kib: int,
    time_cost: int,
    parallelism: int,
    samples: int = 30,
) -> dict[str, float | int]:
    hasher = PasswordHasher(
        memory_cost=memory_cost_kib,
        time_cost=time_cost,
        parallelism=parallelism,
    )

    # Chỉ dùng dữ liệu thử nghiệm, không log mật khẩu hoặc hash.
    password = secrets.token_urlsafe(24)
    encoded_hash = hasher.hash(password)

    # Warm-up; chỉ đo verify sau khi đã có hash.
    for _ in range(3):
        assert hasher.verify(encoded_hash, password)

    durations_ms: list[float] = []
    for _ in range(samples):
        started = time.perf_counter()
        assert hasher.verify(encoded_hash, password)
        durations_ms.append((time.perf_counter() - started) * 1000)

    return {
        "m_kib": memory_cost_kib,
        "t": time_cost,
        "p": parallelism,
        "samples": samples,
        "mean_ms": round(statistics.mean(durations_ms), 2),
        "p50_ms": round(nearest_rank_percentile(durations_ms, 50), 2),
        "p95_ms": round(nearest_rank_percentile(durations_ms, 95), 2),
        "p99_ms": round(nearest_rank_percentile(durations_ms, 99), 2),
    }


if __name__ == "__main__":
    # Hai cấu hình minh họa để so sánh trên máy thử nghiệm.
    configs = [
        (19456, 2, 1),
        (65536, 3, 1),
    ]
    for memory_kib, passes, lanes in configs:
        result = benchmark_argon2id(
            memory_cost_kib=memory_kib,
            time_cost=passes,
            parallelism=lanes,
        )
        print(result)  # Chỉ in metadata và chỉ số, không in bí mật.
```

**Cách đọc kết quả:** cấu hình được in ra cùng trung bình và các percentile của `verify` trên một tiến trình trong điều kiện chạy hiện tại. Với chỉ 30 mẫu, `p99` theo nearest-rank gần như lấy mẫu lớn nhất và **chưa đủ tin cậy** để kết luận về đuôi độ trễ của API ở production. Muốn đánh giá p99 cần nhiều mẫu hơn, đồng thời đo **dưới tải thực**.

Đoạn code trên **chưa đo thời gian `hash()`**, chưa tính lượng RAM thực, chưa mô phỏng nhiều request cùng lúc, chưa kiểm tra kết nối mạng/CSDL và cũng chưa cho biết chi phí trên GPU của đối thủ. Cần bổ sung công cụ quan sát process/container và load test có giới hạn tài nguyên để hoàn chỉnh quy trình chọn tham số.

Tránh dùng `tracemalloc` của Python làm bằng chứng rằng đã đo được toàn bộ bộ nhớ Argon2id: phần lớn dữ liệu xử lý nằm trong thư viện native, có thể không được thống kê đầy đủ bằng công cụ theo dõi cấp Python. Hãy dùng thông số RSS, peak memory hoặc container metrics từ hệ điều hành.

## 6. Tính toán dung lượng khi xác minh đồng thời

Đối với password hashing tiêu tốn bộ nhớ, chỉ đo độ trễ của một request là chưa đủ. Nếu ứng dụng cho phép nhiều phép tính KDF chạy đồng thời, mức sử dụng bộ nhớ và CPU có thể tăng rất nhanh.

Một ước lượng sơ bộ cho Argon2id:

```text
RAM cho KDF đồng thời (ước lượng) ≈ số phép tính đang chạy × memory_cost

Ví dụ: 100 verify đồng thời × 64 MiB ≈ 6.400 MiB ≈ 6,25 GiB
```

Đây là **ước lượng cho phần bộ nhớ KDF**, không phải dự đoán chính xác tổng RSS. Tiến trình còn cần bộ nhớ cho runtime, request, connection pool, TLS, bộ đệm, thread stack và các dịch vụ khác. Thư viện có thể có phần overhead riêng; phải đo peak memory thật. Không được lấy RAM vật lý rồi chia cho `memory_cost` mà coi toàn bộ các slot đều khả dụng.

### Ví dụ giới hạn concurrency

Giả sử một worker được cấp **2 GiB RAM**, nhưng sau khi trừ runtime, CSDL client, các bộ đệm và khoảng dự phòng, nhóm vận hành chỉ dành **512 MiB** cho các phép Argon2id đồng thời. Nếu mỗi phép tính cấu hình 64 MiB, giới hạn lý thuyết theo ngân sách bộ nhớ là:

```text
512 MiB / 64 MiB = 8 phép tính KDF đồng thời
```

Con số **8 chỉ là cận trên lý thuyết**, chưa tính overhead và CPU; cấu hình sản phẩm có thể phải chọn ít hơn. Khi lưu lượng vượt năng lực:

- Đặt **giới hạn số tác vụ KDF đồng thời** tại tầng ứng dụng/worker pool hoặc một cơ chế kiểm soát cạnh tranh tương đương.
- Dùng **hàng đợi có kích thước và thời gian chờ hữu hạn**, tránh giữ vô hạn kết nối hoặc yêu cầu đang chờ.
- Kết hợp **rate limiting** theo địa chỉ/IP, tài khoản hoặc tín hiệu rủi ro phù hợp; cẩn thận với việc dùng một ngưỡng duy nhất khiến nhiều người dùng hợp lệ chung IP bị ảnh hưởng.
- Phân biệt lỗi overload với sai mật khẩu, tránh tự động hạ work factor để vượt tải hoặc trả xác thực thành công khi KDF lỗi.
- Theo dõi áp lực CPU, memory pressure, OOM-kill, p95/p99, timeout và hiệu quả autoscale.

Không thể thay hoàn toàn bài toán này bằng việc tăng `parallelism` của Argon2id. Tham số song song bên trong một phép tính khác với **số lượt đăng nhập đồng thời** toàn hệ thống.

## 7. Chọn cấu hình qua nhiều vòng đo có kiểm soát

Một quy trình quyết định thực tế có thể theo các bước:

**Bước 1 — Chọn ứng viên.** Bắt đầu từ thuật toán được hỗ trợ và khuyến nghị trong bối cảnh triển khai, thường là Argon2id cho hệ thống mới. Chuẩn bị một vài cấu hình chi phí tăng dần, ghi rõ phiên bản thư viện, cách biểu diễn mật khẩu và giới hạn RAM.

**Bước 2 — Đo riêng KDF.** Trên máy tương đương production, đo `hash`, `verify` và mức bộ nhớ sử dụng. Nếu một ứng viên ngay lập tức vượt ngân sách, loại bỏ trước khi load test.

**Bước 3 — Chạy load test đại diện.** Tạo lưu lượng với tỉ lệ đăng nhập đúng/sai, thay đổi mật khẩu và rehash gần với thực tế, thêm burst được kiểm soát. Xác định số tác vụ KDF đồng thời mà dịch vụ có thể chịu.

**Bước 4 — Đánh giá bảo mật và vận hành cùng nhau.** So sánh các ứng viên theo chi phí cần để thử một mật khẩu và khả năng phục vụ lưu lượng hợp lệ. Ưu tiên cấu hình có mức chống dò đoán phù hợp **trong** giới hạn p95/p99 và tài nguyên đã đặt.

**Bước 5 — Triển khai theo giai đoạn.** Bật cấu hình cho một phần lưu lượng hoặc nhóm máy, quan sát CPU/RAM, lỗi, login latency và số lượt rehash trước khi mở rộng. Có ngưỡng dừng/rollback về phiên bản cấu hình được phê duyệt nếu hệ thống không ổn định.

**Bước 6 — Rà soát định kỳ.** Định kỳ đánh giá phần cứng, tải, khuyến nghị bảo mật và tỉ lệ hash cũ. Work factor phù hợp hôm nay có thể trở nên quá thấp trong tương lai.

### Ra quyết định khi các ứng viên đều có đánh đổi

| Tình huống quan sát | Hướng điều chỉnh cần cân nhắc |
| --- | --- |
| Thời gian KDF thấp, RAM/CPU dư đáng kể, tải ổn định | Có thể thử tăng bộ nhớ hoặc số lượt xử lý rồi đo lại |
| RAM đỉnh sát giới hạn, nhưng CPU còn dư | Xem lại bộ nhớ mỗi lần verify, concurrency và kiến trúc worker; không chỉ tăng `m` |
| CPU luôn bão hòa, hàng đợi tăng, p99 cao | Giảm cạnh tranh, tối ưu khả năng phục vụ, scale phù hợp; đánh giá lại chi phí theo chính sách |
| `p50` tốt nhưng `p99` cao khi burst | Đo hàng đợi, CPU steal/throttling, bộ nhớ và phần downstream; kiểm tra giới hạn đồng thời |
| Nhiều bản ghi cũ cần rehash ngay sau triển khai | Phân bổ ngân sách rehash, triển khai dần, hạn chế số thao tác đồng thời |
| Tham số mới chỉ đạt SLO trên laptop | Không kết luận; chạy lại trên tài nguyên và tải tương đương production |

Nếu cần thay đổi cấu hình sau khi phát hành, nên ghi nhận **vì sao** thay đổi: SLO, bằng chứng về nguồn lực, rủi ro tấn công và phương án nâng cấp hash. Điều này giúp quyết định có thể kiểm tra lại trong review bảo mật.

## 8. Nâng work factor cho hash đã lưu

Mỗi password hash nên lưu đủ thông tin về thuật toán, salt và tham số chi phí để phiên bản thư viện tương ứng có thể xác minh lại. Khi cấu hình mặc định tăng, các hash cũ **không tự thay đổi**. Chỉ có thể tạo lại hash thực sự từ **mật khẩu do người dùng vừa nhập và đã được xác minh thành công**, hoặc khi người dùng đặt lại mật khẩu.

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu] --> B[Đọc hash hiện có]
    B --> C[verify theo thuật toán và tham số lưu trong hash]
    A --> C
    C --> D{Xác minh hợp lệ?}
    D -->|Không| E[Từ chối đăng nhập]
    D -->|Có| F{Cần nâng chi phí hoặc đổi thuật toán?}
    F -->|Không| G[Tiếp tục đăng nhập]
    F -->|Có| H[Tạo hash mới từ mật khẩu vừa nhập, salt mới]
    H --> I[Cập nhật CSDL có điều kiện theo hash cũ]
    I --> G
```

### Ví dụ xác minh và rehash an toàn

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Đã đo và phê duyệt trên hạ tầng thực tế (giá trị dưới đây minh họa).
current_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
)


def verify_and_propose_rehash(
    candidate: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    try:
        current_hasher.verify(stored_hash, candidate)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        # Mật khẩu đã được xác minh; tạo hash mới với salt mới.
        return True, current_hasher.hash(candidate)

    return True, None
```

Trong ứng dụng thật, nếu `new_hash` khác `None`, chỉ cập nhật khi bản ghi vẫn giữ hash cũ đã xác minh:

```sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :old_hash;
```

Thực hiện thao tác qua tham số truy vấn của thư viện CSDL và xử lý kết quả số dòng cập nhật. Nếu không có dòng nào thay đổi, có thể tài khoản đã được đổi mật khẩu ở luồng khác; **không ghi đè bản ghi mới**. Đối với hệ thống có cơ chế khóa lạc quan/version, có thể dùng phiên bản bản ghi thay cho so sánh hash.

**Giới hạn quan trọng:** `check_needs_rehash` của một thư viện Argon2id xử lý trạng thái chi phí/định dạng mà thư viện nhận diện được. Nó không tự giải quyết migration từ một định dạng bcrypt/PBKDF2 tùy biến sang Argon2id. Khi hỗ trợ thuật toán cũ, cần một **bộ phân loại verifier phiên bản hóa**, xác minh đúng thuật toán cũ và chỉ tạo Argon2id mới sau khi mật khẩu được xác thực. Bản ghi không thể xác minh an toàn cần đi qua quy trình đặt lại mật khẩu, không cố biến `Argon2id(old_hash)` thành “đã nâng cấp”.

### Rehash cũng tiêu tốn tài nguyên

Đăng nhập với hash cũ có thể phải thực hiện **một lần verify cũ và một lần hash mới**. Trong giai đoạn nâng cấp, chi phí CPU/RAM và độ trễ có thể cao hơn bình thường. Vì vậy cần thống kê tỉ lệ hash cũ, giới hạn số tác vụ rehash đồng thời và kiểm tra tác động lên SLO trước khi áp dụng rộng rãi.

Nếu chính sách Unicode, salt format, pepper hoặc API thư viện thay đổi cùng lúc với work factor, mỗi thay đổi cần có phương án tương thích riêng; không giả định chỉ cần đổi một tham số là mọi bản ghi cũ đều xác minh được.

## 9. Work factor và luồng đăng nhập thực tế

Độ mạnh của password hashing chỉ là một phần trong khả năng chống tấn công. Một endpoint xác thực sử dụng Argon2id vẫn có thể bị khai thác để gây tải cao bằng cách gửi rất nhiều yêu cầu. Vì thế:

- **Giới hạn tốc độ và chống thử đoán trực tuyến:** theo dõi nhiều tín hiệu thay vì chỉ địa chỉ IP; xử lý tình huống mật khẩu sai hàng loạt và hành vi liệt kê tài khoản.
- **Đảm bảo đường xác minh cho tài khoản không tồn tại không rò rỉ thông tin:** thiết kế phản hồi và đường xử lý có tính nhất quán hợp lý mà không mở ra khả năng ép máy chủ chạy KDF tùy ý không giới hạn.
- **Kiểm soát đầu vào:** cho phép mật khẩu Unicode/passphrase theo chính sách nhưng giới hạn kích thước byte đầu vào hợp lý, từ chối rõ ràng nếu vượt; không cắt chuỗi âm thầm.
- **Bảo vệ dữ liệu lưu:** mã hóa backup, cấp quyền tối thiểu để đọc hash, tách pepper trong secret manager khi có dùng; khi chỉ backup bị lộ, đối thủ không nên lấy được toàn bộ các bí mật bảo vệ bổ sung.
- **Bảo vệ phiên và MFA:** một mật khẩu đoán được không nên tự động đồng nghĩa có thể chiếm toàn bộ tài khoản, đặc biệt với người dùng đặc quyền.
- **Giữ bí mật trong telemetry:** không log mật khẩu bản rõ, pepper, HMAC trung gian hay dữ liệu đủ để tạo verifier trái phép.

Không tự ý điều chỉnh work factor giảm xuống **theo từng request** khi bị quá tải: việc đó có thể tạo các hash yếu, thiếu nhất quán và khiến kẻ tấn công tìm được đường có chi phí thấp. Thay vào đó, dùng giới hạn cạnh tranh, kiểm soát lưu lượng, năng lực xử lý được đo và quy trình thay đổi cấu hình đã phê duyệt.

## 10. Các sai lầm khi đo và điều chỉnh

| Sai lầm | Vì sao kết quả sai hoặc gây rủi ro? | Cách làm phù hợp |
| --- | --- | --- |
| Chọn tham số theo cấu hình blog mà không benchmark | Phần cứng, tải và ngân sách RAM khác nhau | Đo trên môi trường đại diện, lưu thông số phép thử |
| Chỉ đo thời gian trung bình của một lần verify | Không thấy p95/p99 hoặc nghẽn khi burst | Lấy nhiều mẫu và load test đồng thời |
| Nhầm `memory_cost=65536` thành 65 KiB | Hiểu sai ngân sách bộ nhớ và giới hạn tải | Dùng đúng đơn vị KiB: 65.536 KiB = 64 MiB |
| Tăng số worker mà không tính RAM mỗi phép KDF | Có thể gây OOM và tăng lỗi đăng nhập | Đặt giới hạn đồng thời dựa trên peak RSS và dự phòng |
| Đo với một cấu hình rồi dùng số liệu cho mọi thuật toán | Cost của bcrypt, PBKDF2, scrypt, Argon2id không tương đương | So sánh theo kết quả đo và mục tiêu bảo mật |
| Dùng `tracemalloc` và kết luận đã đo đầy đủ RAM Argon2id | Thư viện native có thể nằm ngoài vùng theo dõi của Python | Đo RSS/peak memory hoặc container metrics |
| Đổi work factor rồi tuyên bố mọi hash đã lưu đều mạnh hơn | Bản ghi cũ vẫn dùng tham số cũ | Rehash sau xác minh hợp lệ hoặc đặt lại mật khẩu |
| Rehash ngay khi đăng nhập sai | Tạo hash từ mật khẩu sai, tốn tài nguyên và có thể gây lỗi dữ liệu | Chỉ rehash sau `verify` thành công |
| Hạ cost tự động khi tải tăng | Tạo chính sách bảo mật không ổn định và hash yếu | Kiểm soát tải và thay đổi cấu hình có phê duyệt |
| Chọn chi phí cực cao để bù cho mật khẩu phổ biến | Vẫn có thể trúng ngay; gây rủi ro DoS cho hệ thống | Kết hợp mật khẩu mạnh, salt, KDF phù hợp, rate limiting và MFA |
| Đo trên tài khoản thật hoặc log mật khẩu dùng benchmark | Gây rò rỉ bí mật ngoài mục đích thử nghiệm | Dùng mật khẩu tổng hợp và chỉ ghi metric |

## 11. Bài tập phân tích

### Tình huống A — RAM đủ cho một phép tính nhưng không đủ cho burst

Dịch vụ xác thực cấu hình Argon2id dùng khoảng 64 MiB cho mỗi lượt tính. Một container còn 256 MiB RAM dành cho KDF sau khi trừ bộ nhớ của ứng dụng và dự phòng. Nhóm phát triển muốn cho 20 phép verify chạy song song.

**Câu hỏi:** Có phù hợp không?

**Gợi ý:** Chỉ riêng bộ nhớ cấu hình của 20 phép tính đã xấp xỉ `20 × 64 = 1.280 MiB`, lớn hơn 256 MiB. Phải giảm số phép tính đồng thời hoặc thay đổi ngân sách/kiến trúc, rồi đo peak memory; 256/64 = 4 chỉ là cận trên lý thuyết, chưa tính overhead.

### Tình huống B — p50 đẹp, p99 quá cao

Ở tải nhẹ, `verify` có p50 khoảng 80 ms. Khi có nhiều đăng nhập đồng thời, p99 toàn API tăng đến vài giây, xuất hiện timeout và hàng đợi request.

**Câu hỏi:** Có nên kết luận ngay “Argon2id quá chậm”?

**Gợi ý:** Chưa. Cần phân rã thời gian KDF và thời gian chờ hàng đợi, kiểm tra CPU throttling, bộ nhớ, worker pool, kết nối CSDL và MFA. Chỉ điều chỉnh work factor sau khi xác định nguyên nhân và thử lại dưới tải đại diện.

### Tình huống C — Tăng chi phí nhưng quên rehash

Hệ thống nâng cấu hình Argon2id từ `t=2` lên `t=3`, vẫn dùng cùng `memory_cost`. Nhóm vận hành thông báo mọi mật khẩu đã được bảo vệ theo mức mới.

**Câu hỏi:** Điều gì chưa đúng?

**Gợi ý:** Bản ghi cũ vẫn giữ `t=2` trong chuỗi hash. Cần phát hiện hash cần nâng cấp và rehash sau khi người dùng đăng nhập thành công hoặc đặt lại mật khẩu; backup cũ cũng không tự cập nhật.

### Tình huống D — Một tập số liệu được gọi là “chuẩn”

Một developer chạy 10 lần `verify` trên laptop và thấy trung bình 120 ms. Họ dùng kết quả này để thiết lập mức chi phí cho một hệ thống có hàng trăm đăng nhập đồng thời trên container RAM giới hạn.

**Câu hỏi:** Bước nào còn thiếu?

**Gợi ý:** Cần môi trường đại diện production, số mẫu và cách tính p95/p99 đủ tin cậy, đo peak memory/native RSS, tải đồng thời, request queue, giới hạn CPU và bài kiểm tra toàn API. Trung bình 10 mẫu không đủ để quyết định công suất.

### Tình huống E — Password hash an toàn nhưng người dùng yếu

Một ứng dụng đã hiệu chỉnh Argon2id có chi phí cao, salt riêng. Sau khi backup bị lộ, một vài tài khoản dùng mật khẩu rất phổ biến bị chiếm.

**Câu hỏi:** Có nên chỉ tăng `time_cost` để giải quyết?

**Gợi ý:** Không. Tăng chi phí có thể làm thử đoán đắt đỏ hơn, nhưng mật khẩu phổ biến vẫn có thể nằm ngay đầu danh sách. Cần hạn chế mật khẩu dễ đoán/đã lộ, hỗ trợ password manager hoặc passphrase ngẫu nhiên, MFA và bảo vệ dữ liệu backup.

## 12. Checklist hiệu chỉnh trước khi triển khai

1. **Thu thập bối cảnh:** thuật toán hiện tại, số lượng/tỉ lệ hash cũ, số yêu cầu đăng nhập, ngân sách độ trễ và giới hạn CPU/RAM của hạ tầng.
2. **Chọn tập cấu hình ứng viên:** khai báo rõ Argon2id `m/t/p`, scrypt `N/r/p`, bcrypt `cost` hoặc PBKDF2 số vòng lặp; không so sánh số tham số trực tiếp giữa thuật toán.
3. **Benchmark bằng dữ liệu giả:** warm-up, lấy nhiều mẫu `hash()` và `verify()`, báo cáo p50/p95/p99 kèm môi trường và cỡ mẫu.
4. **Kiểm tra đồng thời:** đo peak RSS, CPU saturation, p95/p99 toàn API, hàng đợi, lỗi và khả năng tiếp tục phục vụ khi có burst.
5. **Đối chiếu threat model:** giả định CSDL hoặc backup bị lộ, đánh giá chi phí đoán mật khẩu và khả năng người dùng chọn mật khẩu yếu.
6. **Quyết định cấu hình có dự phòng:** tránh chiếm hết RAM/CPU trong điều kiện tốt nhất; giới hạn tác vụ KDF và tải xác thực.
7. **Phiên bản hóa và nâng cấp:** lưu hash kèm thuật toán/salt/chi phí, verify đúng bản ghi cũ, rehash sau khi xác thực thành công, cập nhật có điều kiện.
8. **Theo dõi sau phát hành:** quan sát login latency, tải RAM/CPU, lỗi, tỉ lệ rehash, hành vi tấn công và khả năng rollback khi vi phạm SLO.
9. **Rà soát lại định kỳ:** cập nhật khuyến nghị bảo mật, kiểm tra phần cứng mới, chính sách mật khẩu và khả năng nâng chi phí trong tương lai.

**Work factor là một quyết định bảo mật đồng thời là quyết định vận hành.** Chỉ số cần tối ưu không phải riêng “thời gian hash càng lâu càng tốt”, mà là **chi phí thử đoán ngoại tuyến đủ cao trong một dịch vụ xác minh vẫn đáp ứng độ trễ, tài nguyên và khả năng sẵn sàng**. Đo đạc trên hạ tầng thực, cấu hình theo ngân sách, giới hạn tải đồng thời và nâng cấp hash có kiểm soát là những bước giúp đạt được cả hai mục tiêu đó.
