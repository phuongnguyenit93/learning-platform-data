# Đo timing trong kiểm thử

**Chương:** Timing và constant-time  
**Chủ đề:** Đo timing trong kiểm thử  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing và mã hóa; chọn Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao **thời gian xử lý phụ thuộc dữ liệu bí mật** có thể trở thành kênh rò rỉ và vì sao **đo thời gian không phải bằng chứng tuyệt đối về constant-time**.
2. Thiết kế phép đo riêng cho **so sánh byte/digest**, **xác minh password KDF**, **trường hợp tài khoản không tồn tại**, **token khôi phục** và các nhánh lỗi.
3. Dùng đồng hồ đo phù hợp, dữ liệu tổng hợp và cách lấy mẫu có kiểm soát để so sánh **phân phối thời gian**, thay vì kết luận từ một lần chạy.
4. Thực hành Python với `time.perf_counter_ns()`, `hmac.compare_digest()` và một phép so sánh cố tình sai để hiểu các giới hạn của benchmark.
5. Xây dựng quy trình kiểm thử và báo cáo gồm mô hình đe dọa, giả thuyết, mẫu đối chứng, nhiễu, giới hạn số liệu và kế hoạch khắc phục.
6. Bảo vệ luồng đăng nhập mà không biến nỗ lực giảm rò rỉ timing thành **từ chối dịch vụ** do KDF tiêu tốn CPU/RAM.

## 1. Timing side channel là gì?

Một **timing side channel** xuất hiện khi sự khác biệt về thời gian xử lý tiết lộ thông tin mà hệ thống không định công bố. Ví dụ, một phép so sánh chuỗi có thể dừng ngay ở byte đầu tiên không khớp. Nếu thời gian tăng khi nhiều byte đầu khớp hơn, thời gian trở thành dấu hiệu về dữ liệu bên trong phép so sánh.

```text
Bí mật mong đợi:          A B C D E F
Ứng viên 1:               X B C D E F   -> sai ngay byte đầu
Ứng viên 2:               A B C D E X   -> sai gần cuối

So sánh thoát sớm:        có thể làm việc ít hơn với ứng viên 1
So sánh timing-safe:      cố tránh phụ thuộc thời gian vào byte khác nhau
```

Đây là mô tả **cơ chế rủi ro**, không phải dự đoán rằng hai request HTTP luôn có thể phân biệt được từ xa. Để khai thác, đối phương còn cần đủ quyền quan sát, số mẫu và điều kiện nhiễu phù hợp.

Trong hệ thống xác thực, hai nguồn timing cần phân biệt:

- **Timing ở phép toán mật mã:** so sánh MAC, token, derived key; vị trí sai trong byte string; một số thao tác nội bộ phụ thuộc bí mật.
- **Timing ở logic ứng dụng:** tài khoản có tồn tại hay không, truy vấn DB có trả về dữ liệu, có chạy Argon2id hay không, token còn hạn, có kiểm tra MFA, có ghi log/audit hoặc gửi thông báo khác nhau.

Dùng một hàm so sánh timing-safe **không tự làm toàn bộ endpoint constant-time**. Ngược lại, thời gian khác nhau giữa đường thành công và thất bại cũng **không tự chứng minh đang rò rỉ từng byte mật khẩu**. Cần xác định bí mật nào có thể bị suy ra và từ nhánh nào.

## 2. Phân biệt constant-time, timing-safe và thời gian cố định

**Constant-time** trong ngữ cảnh mật mã có nghĩa quan trọng là số lượng/cấu trúc thao tác nhạy cảm không phụ thuộc vào **giá trị bí mật** trong những giả định đã định; không có nghĩa một lời gọi phải mất chính xác cùng số nanosecond trong mọi lần chạy.

| Khái niệm | Diễn giải thực dụng | Giới hạn |
| --- | --- | --- |
| *Early-exit comparison* | Dừng ở byte đầu tiên không khớp | Thời gian có thể phụ thuộc vào số byte đầu đúng |
| *Timing-safe comparison* | Cơ chế được thiết kế để tránh rò rỉ **nội dung** qua thời gian so sánh | Có thể vẫn để lộ độ dài/kiểu dữ liệu; phụ thuộc triển khai |
| *Constant-time code* | Các quyết định/mẫu thực thi nhạy cảm không phụ thuộc bí mật theo mô hình đã chọn | Compiler, runtime, CPU/cache và môi trường có thể làm vấn đề phức tạp |
| *Fixed-latency response* | Cố trả phản hồi ở một mức thời gian cố định hoặc có đệm | Không bảo đảm constant-time; thường khó thực hiện đúng trên hệ thống phân tán |
| *Uniform error response* | Trả thông điệp/mã lỗi giống nhau cho các nhánh nhạy cảm | Không đồng nghĩa độ trễ, kích thước phản hồi hoặc tác dụng phụ giống nhau |

Trong Python, `hmac.compare_digest(a, b)` là API phù hợp để **so sánh digest/MAC hoặc token có định dạng đồng nhất**. Theo tài liệu Python, độ dài hoặc kiểu dữ liệu khác nhau vẫn có thể dẫn đến thông tin về độ dài/kiểu được suy ra qua thời gian, dù nội dung giá trị không nên bị tiết lộ theo cách so sánh thông thường. Vì vậy, để đo rò rỉ theo **vị trí byte sai**, hãy sử dụng các buffer **cùng kiểu và cùng độ dài**.

Không cố viết vòng lặp “constant-time” thủ công bằng Python rồi suy rằng nó đã an toàn trên mọi interpreter. Với password KDF, hãy dùng **API verify do thư viện uy tín cung cấp**; với digest/tag, dùng API so sánh timing-safe phù hợp loại dữ liệu.

## 3. Xác định mô hình đe dọa trước khi đo

Một phép đo không có câu hỏi bảo mật rõ ràng sẽ dễ dẫn đến kết luận sai. Hãy nêu cụ thể:

| Bối cảnh | Đối phương có thể quan sát | Dữ liệu cần bảo vệ | Phép đo nên tập trung |
| --- | --- | --- | --- |
| Cùng tiến trình hoặc cùng máy trong phòng thí nghiệm | Thời gian một phép so sánh hoặc dấu vết thực thi | HMAC tag/token/derived key | Microbenchmark cùng độ dài, thay vị trí byte sai |
| Client gọi API đăng nhập | Thời gian round-trip, HTTP status/body | Sự tồn tại tài khoản, trạng thái tài khoản | Endpoint end-to-end với cùng đường mạng và điều kiện tải |
| Client gửi reset token | Thời gian và thông báo của token hợp lệ/sai/hết hạn | Trạng thái token, đôi khi cả tính tồn tại tài khoản | Kiểm thử các lớp validate trước/sau truy vấn |
| Bản sao DB hash bị lộ | Tự tính hash trên thiết bị của đối phương | Mật khẩu người dùng | Đánh giá KDF, salt, work factor — **không** chủ yếu đo timing HTTP |
| Đối phương chiếm một phần máy chủ/tenant | Dấu vết CPU/cache hoặc quyền quan sát đặc biệt | Bí mật trong bộ nhớ khi thực thi | Phân tích chuyên biệt theo môi trường, không chỉ stopwatch từ xa |

**Timing của phép so sánh không phải biện pháp chính chống dò đoán offline.** Nếu đối phương đã có Argon2id hash và salt, họ tự chạy KDF với các ứng viên. Chi phí Argon2id/scrypt/bcrypt/PBKDF2 và chất lượng mật khẩu là trọng tâm; timing-safe comparison chỉ giải quyết một nhóm rò rỉ ở đường xác minh trực tiếp.

### Câu hỏi kiểm thử mẫu

- Với **hai digest sai có cùng độ dài**, một digest sai ngay byte đầu và một digest sai byte cuối, phép so sánh có thay đổi thời gian đo được không?
- Với **tài khoản tồn tại nhưng mật khẩu sai** và **tài khoản không tồn tại**, endpoint có khác biệt đo được về latency/status/body không?
- Với record **Argon2id hợp lệ** và record **hỏng hoặc có metadata cost bất thường**, hệ thống có kiểm tra giới hạn trước KDF và fail closed không?
- Với token reset **sai, hết hạn, đã tiêu thụ**, có rò trạng thái qua mã lỗi, thông điệp, kích thước hoặc timing không?
- Khi nâng work factor, p95/p99 của đăng nhập có vượt ngân sách, làm phát sinh timeouts hoặc hàng đợi gây rủi ro DoS không?

Không nhất thiết mọi trường hợp phải có cùng thời gian. Mục tiêu là **không tiết lộ bí mật không được phép** đồng thời vẫn giữ dịch vụ an toàn và khả dụng.

## 4. Ba cấp độ đo: vi mô, tích hợp và end-to-end

```mermaid
flowchart TD
    A["Xác định giả thuyết và bí mật cần bảo vệ"] --> B["Microbenchmark phép toán so sánh"]
    B --> C["Integration test: KDF + lookup + nhánh lỗi"]
    C --> D["End-to-end: HTTP/API, network và hệ thống vận hành"]
    D --> E["Phân tích phân phối, nhiễu và khả năng khai thác"]
    E --> F{"Có tín hiệu rò rỉ hoặc sai chính sách?"}
    F -->|Có| G["Sửa code / thiết kế / giới hạn tải"]
    F -->|Không hoặc chưa đủ dữ liệu| H["Ghi giới hạn bằng chứng; bổ sung phương pháp"]
    G --> I["Đo lại với cùng mẫu và điều kiện"]
    H --> I
```

### Cấp 1 — Microbenchmark

Đo riêng một hàm như `hmac.compare_digest()` hoặc một phép so sánh **cố tình không an toàn** để chứng minh vì sao early-exit là vấn đề. Cố loại bỏ DB, mạng, email, log, KDF và các nhánh nghiệp vụ.

**Ưu điểm:** dễ xác định nguyên nhân. **Hạn chế:** Python/interpreter, chi phí gọi hàm và độ phân giải đồng hồ có thể che lấp tín hiệu; kết quả không đại diện trực tiếp cho HTTP API.

### Cấp 2 — Integration test

Đo tại service hoặc một môi trường test có DB/secret store giả lập phù hợp. So sánh các nhánh: account tồn tại/không tồn tại, hash chuẩn/hỏng, password verify đúng/sai và token đúng/sai.

**Ưu điểm:** thấy được query, nhánh nghiệp vụ và KDF. **Hạn chế:** dữ liệu test, cache, số kết nối và tài nguyên hệ thống ảnh hưởng mạnh đến kết quả.

### Cấp 3 — End-to-end

Đo từ một client được kiểm soát qua HTTP/TLS tới môi trường staging hoặc hệ thống test được phê duyệt. Ghi nhận request, response và thời gian round-trip dưới nhiều điều kiện tải.

**Ưu điểm:** phát hiện rò rỉ có thể quan sát từ client. **Hạn chế:** mạng, load balancer, GC, thread pool, autoscaling, rate limit và thời gian gửi email có thể át hoặc giả tạo khác biệt. Chỉ đo chênh lệch từ xa khi có môi trường và quyền thử nghiệm phù hợp; tránh phát sinh tải lớn lên sản xuất.

## 5. Thiết kế hai nhóm dữ liệu đối chứng

Để biết phép đo có ý nghĩa, phải có **đối chứng dương** và **đối chứng âm**.

### 5.1. Đối chứng dương: phép so sánh cố tình thoát sớm

Một hàm so sánh duyệt byte rồi trả về `False` ngay khi gặp byte sai thường có đường thực thi phụ thuộc vị trí byte sai. Nếu công cụ đo không thấy gì ngay cả trong ví dụ có chủ đích, có thể thiết kế đo còn quá nhiễu hoặc mẫu quá ít.

**Chỉ dùng ví dụ này trong kiểm thử**, không dùng để verify mật khẩu, MAC, API token hoặc session token ở production.

### 5.2. Đối chứng âm: `compare_digest`

So sánh **hai byte string cùng độ dài** qua `hmac.compare_digest()`. Với một môi trường thử nghiệm hợp lý, thay byte sai đầu/cuối **không nên** tạo đường thoát sớm theo vị trí như vòng lặp thủ công.

Tuy nhiên, không tìm thấy chênh lệch có ý nghĩa **không chứng minh tuyệt đối** là mọi cách chạy trên mọi nền tảng đều constant-time. Đây chỉ là một bằng chứng trong phạm vi mẫu đã đo.

### 5.3. Nhóm trường hợp phải phân biệt

| Nhóm | Dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `wrong_first` | Cùng độ dài, khác byte đầu tiên | Phát hiện nhánh thoát sớm |
| `wrong_last` | Cùng độ dài, khác byte cuối | Đối chiếu với `wrong_first` |
| `wrong_middle` | Cùng độ dài, khác byte ở giữa | Kiểm tra xu hướng theo vị trí |
| `equal` | Hai dữ liệu bằng nhau | Kiểm tra đường thành công, nhưng có thể khác về logic tổng thể |
| `shorter` | Khác độ dài | Kiểm tra hành vi xử lý độ dài; **không** gộp vào kết luận che giấu byte |
| `wrong_type` | Khác kiểu dữ liệu | Kiểm tra validation/exception, không phải timing của dữ liệu cùng định dạng |

So sánh `equal` và `wrong` ở endpoint đăng nhập cần chú ý: đăng nhập thành công thường làm nhiều việc hơn, như MFA, cấp token hoặc ghi audit. Chênh lệch end-to-end giữa hai kết quả **không có nghĩa** API comparison đã rò từng byte password hash.

## 6. Ví dụ Python: đo so sánh digest trong môi trường kiểm thử

Đoạn mã chạy cục bộ dùng các byte string giả, **không dùng khóa hoặc token thật**. Nó đo hai hàm: một hàm **cố ý sai** vì thoát sớm, và `hmac.compare_digest`. Các nhóm sai ở đầu/giữa/cuối có **cùng 32 byte**, để không nhầm vấn đề độ dài với vị trí sai.

```python
import hmac
import random
import secrets
import statistics
import time

def insecure_early_exit(a: bytes, b: bytes) -> bool:
    # CHỈ PHỤC VỤ KIỂM THỬ: không sử dụng hàm này trong ứng dụng thật.
    if len(a) != len(b):
        return False
    for left, right in zip(a, b):
        if left != right:
            return False
    return True

def change_one_byte(data: bytes, index: int) -> bytes:
    mutable = bytearray(data)
    mutable[index] ^= 1  # Luôn thay đổi byte tại index.
    return bytes(mutable)

def per_call_ns(compare, expected: bytes, candidate: bytes,
                repetitions: int = 2_000) -> float:
    # Gộp nhiều lời gọi để giảm sai số vì mỗi lần gọi quá ngắn.
    start = time.perf_counter_ns()
    for _ in range(repetitions):
        compare(expected, candidate)
    elapsed = time.perf_counter_ns() - start
    return elapsed / repetitions

def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = int((len(ordered) - 1) * fraction)
    return ordered[index]

expected = secrets.token_bytes(32)  # Test fixture ngẫu nhiên, không phải secret thật.
variants = {
    "wrong_first": change_one_byte(expected, 0),
    "wrong_middle": change_one_byte(expected, 16),
    "wrong_last": change_one_byte(expected, 31),
}

# Chỉ dùng random để xáo trộn lịch thí nghiệm; không tạo khóa mật mã.
rng = random.Random(12345)

for name, compare in (
    ("INSECURE early exit", insecure_early_exit),
    ("hmac.compare_digest", hmac.compare_digest),
):
    # Warm-up: giảm ảnh hưởng của lần gọi đầu, không bảo đảm hết nhiễu.
    for _ in range(100):
        compare(expected, variants["wrong_first"])

    samples = {label: [] for label in variants}
    for _ in range(300):
        order = list(variants)
        rng.shuffle(order)
        for label in order:
            value = per_call_ns(compare, expected, variants[label])
            samples[label].append(value)

    print(name)
    for label, values in samples.items():
        print(
            label,
            "median_ns=", round(statistics.median(values), 1),
            "p95_ns=", round(percentile(values, 0.95), 1),
        )

    medians = {
        label: statistics.median(values)
        for label, values in samples.items()
    }
    print(
        "last_minus_first_median_ns=",
        round(medians["wrong_last"] - medians["wrong_first"], 1),
    )
```

### Đọc kết quả thế nào?

- Hàm `insecure_early_exit` có thể có thời gian tăng theo vị trí byte sai vì nó thực hiện nhiều vòng lặp hơn. Nó là **đối chứng dương**, không phải cách triển khai được chấp nhận.
- `hmac.compare_digest` được dùng để **tránh việc so sánh nội dung phụ thuộc vị trí byte sai**. Các số nanosecond thực đo vẫn có thể chênh vì scheduler, CPU frequency, cache, interpreter, chi phí đo và sai số lấy mẫu.
- `last_minus_first_median_ns` là **chỉ số mô tả**, không phải chứng minh tấn công hoặc chứng chỉ constant-time.
- Chạy lại nhiều phiên thử trên các máy khác nhau có thể cho kết quả khác nhau. Không hardcode một bảng số đo “chuẩn” cho tất cả máy.

**Giới hạn quan trọng:** phép đo chia tổng thời gian một batch cho số lần lặp, nên mỗi số là **thời gian trung bình trong batch**, không phải một lần gọi đơn lẻ. Nó giúp khảo sát xu hướng nhưng có thể che đỉnh thời gian hoặc khuếch đại hiệu ứng do cache/warm-up. Với đánh giá nghiêm túc cần phối hợp nhiều phương pháp, kể cả công cụ phân tích constant-time chuyên dụng và review mã.

### Vì sao không viết `assert timing_first == timing_last`?

Vì scheduler, timer và môi trường thực thi tạo dao động ngay cả khi các phép toán có đường xử lý tương tự. Một phép assert độ trễ bằng nhau hoặc chênh lệch nhỏ tùy tiện sẽ rất dễ **flaky**; ngược lại, một ngưỡng quá rộng làm test luôn pass. Timing test nên được thiết kế như **thí nghiệm có phân tích số liệu**, không phải so sánh tuyệt đối của hai số đo nanosecond.

## 7. Lấy mẫu và kiểm soát nhiễu

Thời gian của cùng một lời gọi có thể biến động do nhiều yếu tố:

- Scheduler chuyển luồng/process sang CPU khác.
- Turbo boost, scaling xung nhịp và nhiệt độ CPU.
- Cache nóng/lạnh, page fault, memory allocator và garbage collection.
- Runtime interpreter/JIT, tối ưu compiler hoặc bản thư viện mật mã khác nhau.
- Tải của tiến trình nền, container CPU quota, hypervisor và hệ điều hành.
- Network jitter, TLS handshake, DNS, connection reuse, load balancer và DB connection pool.
- Logging, telemetry, retry, email queue, cache hit/miss và rate-limit state.

### Thực hành giảm nhiễu

1. **Ghi lại môi trường đo**: OS, CPU, phiên bản runtime, thư viện, build/release, cấu hình KDF, resource limits và chế độ chạy.
2. **Warm-up có kiểm soát** nhưng không làm giả kết quả; nêu rõ đã chạy bao nhiêu lần để tạo cache và ổn định phiên.
3. **Xáo trộn hoặc xen kẽ các nhóm** thay vì đo 10.000 mẫu nhóm A rồi mới 10.000 mẫu nhóm B; giảm sai lệch do nhiệt độ hoặc tải tăng theo thời gian.
4. **Dùng dữ liệu tổng hợp cùng độ dài** cho phép so sánh nội dung; giữ thuật toán và metadata cố định khi đang đo riêng một yếu tố.
5. **Thực hiện nhiều đợt độc lập**, không chỉ một lần lấy mẫu kéo dài; lưu p50, p95/p99 và thông tin về độ biến động.
6. **Không cắt bỏ outlier tùy tiện** chỉ để làm đẹp kết quả; nếu loại bỏ mẫu do lỗi hệ thống, phải ghi tiêu chí trước và lý do.
7. **Giữ tải ổn định** hoặc nêu rõ load profile. Nếu đo endpoint, xác định có dùng cùng TCP/TLS session, cache và điểm quan sát hay không.
8. **Giới hạn tải** và dùng staging/test được phép. Đừng tạo hàng chục nghìn lần Argon2id verify trên production rồi gọi đó là “kiểm thử timing”.

**Cần nhớ:** giảm nhiễu làm phép đo dễ diễn giải hơn, nhưng không biến ngôn ngữ như Python, JVM hoặc hệ thống phân tán thành môi trường thời gian hoàn toàn xác định.

## 8. Phân tích số liệu: nhìn vào phân phối, không một giá trị

Một báo cáo timing tối thiểu nên phân tách từng nhóm dữ liệu:

| Nhóm | Số mẫu | Median | p95 | p99 | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| Digest sai byte đầu | *Đo thực tế* | *Đo* | *Đo* | *Đo* | Cùng 32 byte |
| Digest sai byte giữa | *Đo thực tế* | *Đo* | *Đo* | *Đo* | Cùng 32 byte |
| Digest sai byte cuối | *Đo thực tế* | *Đo* | *Đo* | *Đo* | Cùng 32 byte |
| Digest đúng | *Đo thực tế* | *Đo* | *Đo* | *Đo* | Đường thành công |
| Token sai độ dài | *Đo thực tế* | *Đo* | *Đo* | *Đo* | Nhóm riêng, không so cùng loại |

Median cho thấy trung tâm của dữ liệu; p95/p99 cho thấy đuôi phân phối và những thay đổi lúc tải cao. Đối với phân tích rò rỉ kênh kề, có thể dùng thêm **confidence interval**, phân tích bootstrap, kiểm tra khác biệt giữa hai nhóm hoặc các phương pháp chuyên sâu như **dudect**. Nhưng cần xem kết quả thống kê trong bối cảnh:

- **Không có khác biệt có ý nghĩa thống kê** không chứng minh đã constant-time. Có thể mẫu thiếu, nhiễu lớn, thực thi khác môi trường hoặc loại dữ liệu không kích hoạt nhánh lỗi.
- **Có khác biệt có ý nghĩa thống kê** không tự chứng minh có thể khai thác từ xa hoặc là rò rỉ nội dung bí mật. Khác biệt có thể đến từ độ dài khác nhau, cache, xử lý trạng thái hoặc business logic.
- Nếu thử hàng chục giả thuyết rồi chỉ báo cáo giả thuyết có p-value nhỏ, nguy cơ kết luận nhầm tăng. Cần xác định trước giả thuyết chính và kiểm soát nhiều phép thử.
- **Số mẫu lớn** có thể phát hiện những khác biệt cực nhỏ nhưng không có ý nghĩa an ninh trong mô hình đã chọn; đồng thời tín hiệu nhỏ vẫn có thể đáng lo với đối phương thu thập rất nhiều mẫu. Không dùng một ngưỡng duy nhất thay thế đánh giá threat model.

**Thực hành tốt:** ghi giả thuyết, chênh lệch được đo, độ tin cậy/biến động, khả năng quan sát của đối phương và mức ảnh hưởng trước khi quyết định mức ưu tiên sửa.

## 9. Đo timing của password KDF

Với password hashing, có hai nhóm câu hỏi rất khác:

1. **Hiệu năng công việc hợp lệ:** mỗi lần Argon2id/bcrypt/scrypt/PBKDF2 hash hoặc verify mất bao lâu, tiêu thụ CPU/RAM thế nào ở tải thực?
2. **Rò rỉ bảo mật:** có nhánh nào tiết lộ trạng thái tài khoản hoặc thông tin bí mật thông qua thời gian hay không?

Đừng đánh đồng chúng. Nếu Argon2id được cấu hình dùng 64 MiB và thời gian verify nhiều trăm mili giây, đó là **work factor có chủ đích**, không phải dấu hiệu timing side channel.

### 9.1. So sánh đúng các điều kiện

| Cặp thử nghiệm | Cần giữ cố định | Điều cần quan sát |
| --- | --- | --- |
| Cùng hash, mật khẩu đúng vs sai | Thuật toán, salt, tham số, độ dài input tương đương | Độ trễ của verify library; không suy diễn từ nhánh cấp phiên |
| Hai sai mật khẩu khác vị trí ký tự | Cùng hash, cùng độ dài encoding, cùng request path | Kiểm tra có nhánh so sánh theo prefix do ứng dụng tự thêm không |
| Argon2id hash `m/t/p` cũ vs mới | Hardware, tải, nguồn dữ liệu giả | **Chi phí hiệu năng** theo cấu hình, không phải timing leak |
| PBKDF2 iterations thấp vs cao | PRF, salt length, dkLen, môi trường | Chi phí CPU của work factor |
| User tồn tại/sai mật khẩu vs user không tồn tại | HTTP path, trạng thái rate limit, cơ chế DB/telemetry | Khả năng enumeration bằng timing |
| Hash hợp lệ vs record hỏng | Quy tắc phân loại lỗi, policy | Từ chối an toàn trước KDF; không cho metadata gây DoS |

### 9.2. Ví dụ Python đo thời gian verify Argon2id

Thư viện `argon2-cffi` tạo salt riêng khi hash và cung cấp API verify. Dữ liệu dưới đây chỉ dùng để đo **độ trễ trên fixture**; số mẫu ít cố tình để không tạo tải quá lớn trong bài học.

```python
import random
import statistics
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # 64 MiB, cấu hình minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

stored = hasher.hash("passphrase-for-test-only")
candidates = {
    "correct": "passphrase-for-test-only",
    "wrong": "passphrase-for-test-onlx",
}
measurements = {key: [] for key in candidates}
rng = random.Random(7)

# Một ít warm-up trên dữ liệu giả; đừng đưa hash production vào test.
for _ in range(2):
    try:
        hasher.verify(stored, candidates["wrong"])
    except VerificationError:
        pass

for _ in range(15):  # 30 lần KDF; chỉ demo, chưa đủ để khẳng định timing-safe.
    labels = list(candidates)
    rng.shuffle(labels)
    for label in labels:
        start = time.perf_counter_ns()
        try:
            matched = hasher.verify(stored, candidates[label])
        except (InvalidHashError, VerificationError):
            matched = False
        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        measurements[label].append(elapsed_ms)
        assert matched == (label == "correct")

for label, timings in measurements.items():
    print(label, "median_verify_ms=", statistics.median(timings))
```

**Giải thích:** đoạn mã đo thời gian của thư viện verify, không đo việc tạo session, gửi MFA, ghi DB hay đi qua mạng. Dữ liệu correct/wrong có cùng độ dài ký tự và byte trong ví dụ. Nó **không chứng minh** mọi password verify branch constant-time; phải kết hợp phân tích implementation, threat model và thử nghiệm chuyên sâu.

Nếu muốn so **mức cost**, tạo fixture hash ở mỗi cấu hình được phê duyệt và đo trên cùng máy, không thay đổi work factor ngay trong dữ liệu sản xuất. Cần tính **độ trễ lẫn RAM**: ví dụ 40 phép Argon2id dùng 64 MiB đồng thời có thể cần khoảng 2,5 GiB chỉ cho vùng nhớ KDF, trước overhead. Không chạy benchmark tải đồng thời vượt capacity.

## 10. Đo timing của tài khoản tồn tại và không tồn tại

Một nguồn rò rỉ phổ biến hơn việc đo byte prefix của HMAC là **user enumeration**: endpoint xử lý khác nhau tùy tài khoản có tồn tại.

```text
Đường A — tài khoản tồn tại, mật khẩu sai:
  lookup DB -> đọc hash -> verify Argon2id -> báo lỗi

Đường B — tài khoản không tồn tại:
  lookup DB -> không có hash -> trả lỗi ngay
```

Ngay cả khi thông báo HTTP giống nhau, đường B không chạy KDF nên thường có đặc tính thời gian khác rõ hơn một vài nanosecond ở phép so sánh digest.

### Thiết kế phép đo integration/end-to-end

1. Tạo **tài khoản thử nghiệm** có hash Argon2id hợp lệ; chọn một username chắc chắn không tồn tại trong môi trường test.
2. Dùng cùng endpoint, giao thức, độ dài request gần tương đương và trạng thái rate-limit đã được khởi tạo.
3. Gửi mẫu của hai nhóm **xen kẽ ngẫu nhiên**, ghi HTTP status, body class, response size, thời gian và mã sự kiện nội bộ của từng request.
4. Đo ở nhiều mức tải đã cho phép. Đặc biệt quan sát có KDF được chạy bao nhiêu lần, số request bị queue và số request bị giới hạn.
5. Phân tích xem khác biệt có giúp nhận diện tài khoản không; không chỉ hỏi có p-value nhỏ hay không.
6. Kiểm tra cả đường **forgot-password**, **registration** và **password reset** vì phản hồi/side effect có thể tiết lộ trạng thái qua email hoặc giới hạn tần suất, không chỉ latency.

Một biện pháp kỹ thuật được dùng trong vài thiết kế là **chạy verify với một dummy hash hợp lệ** khi tài khoản không tồn tại, sao cho hai đường cùng có công việc KDF tương tự. Tuy nhiên phải đáp ứng:

- Dummy hash dùng **cùng thuật toán và mức work factor tương đương** đường cần che giấu; không dùng SHA-256 một vòng trong khi tài khoản thật dùng Argon2id.
- Bảo vệ **rate limit và concurrency trước KDF**; nếu không, các username giả có thể trở thành công cụ tạo tải CPU/RAM vô hạn.
- Xem xét DB lookup, cache, queue, log, kích thước phản hồi và các tác dụng phụ khác — dummy hash không xóa mọi tín hiệu.
- Nếu người dùng có nhiều phiên bản hash cũ (bcrypt, PBKDF2, Argon2id), một dummy duy nhất khó làm tất cả nhóm có cùng phân phối. Ưu tiên **migration**, quản lý rủi ro enumeration và kiểm thử thay vì tuyên bố toàn hệ thống constant-time.

**Không tạo độ trễ cố định quá dài bằng `sleep()` rồi coi đó là biện pháp mật mã.** Sleep có thể dễ bị đo lặp, gây nghẽn tài nguyên và không xử lý rò rỉ ở trạng thái/log/response. Nếu có cơ chế làm đều phản hồi, phải thiết kế cùng giới hạn tải và theo threat model.

## 11. Đo timing của reset token, MAC và các nhánh lỗi

### So sánh reset token hoặc MAC

Đối với **digest/tag cố định độ dài**, dùng hàm so sánh timing-safe và chỉ cho vào hai operand cùng loại. Nếu token raw có độ dài thay đổi hoặc không hợp lệ, trước tiên kiểm tra **định dạng và trần độ dài**; không cần giữ bí mật về độ dài do giao thức công khai quy định.

Một ví dụ dùng HMAC cho token đã được thiết kế đúng:

```python
import hmac

def same_tag(given_tag: bytes, expected_tag: bytes) -> bool:
    # Trong giao thức này tag hợp lệ có đúng 32 byte.
    # Các phép kiểm tra độ dài là validation, không bảo vệ độ dài.
    if not isinstance(given_tag, bytes):
        return False
    if len(given_tag) != 32 or len(expected_tag) != 32:
        return False
    return hmac.compare_digest(given_tag, expected_tag)
```

Đây là helper minh họa việc so sánh; hệ thống còn phải tính HMAC đúng với khóa được quản lý an toàn và xác minh mục đích, trạng thái token, hạn, khả năng dùng một lần. Một reset token 32 byte ngẫu nhiên có thể được lưu bằng SHA-256 digest, nhưng **mã OTP ngắn** không có cùng entropy và đòi hỏi cơ chế bảo vệ thử đoán riêng.

### Thông báo lỗi và trạng thái

Các nhánh sau thường khác thời gian **vì thiết kế**:

- Token không tồn tại: tra cứu không ra dữ liệu.
- Token hết hạn: tra cứu ra, kiểm tra timestamp.
- Token hợp lệ: còn phải kiểm tra tài khoản, chính sách mật khẩu mới và chạy Argon2id khi commit reset.
- Token đã dùng: phát hiện trạng thái một lần sử dụng và từ chối.
- Record hash hỏng: parser phải từ chối **trước** khi chạy KDF có tham số nguy hiểm.

**Đừng ép toàn bộ các nhánh chạy KDF nặng chỉ để có cùng latency.** Đặc biệt, token giả ngẫu nhiên không được phép kích hoạt Argon2id hàng loạt trước khi được xác minh. Hãy kiểm thử **khả năng lộ trạng thái thực sự** trong mô hình tấn công, giới hạn thử, thông điệp chung và lựa chọn thiết kế ít phát sinh DoS.

## 12. Những phép đo nào nên nằm trong CI?

Một bài kiểm thử tích hợp CI thông thường không có môi trường ổn định tới mức có thể khẳng định hai nhóm mất cùng số nanosecond. Cần phân chia:

| Loại kiểm tra | CI thông thường | Môi trường chuyên dụng |
| --- | --- | --- |
| Dùng `hmac.compare_digest` thay so sánh secret tự viết | **Có**, qua code review/static rule/unit test | Có |
| Không chấp nhận hash sai format/cost gây DoS | **Có**, unit/integration | Có |
| Không fallback sang hash yếu khi verify thất bại | **Có**, test chức năng | Có |
| Cùng thông báo lỗi cho tài khoản tồn tại/không tồn tại | **Có**, API test | Có |
| Rate limit, giới hạn concurrency và reset-token single-use | **Có**, theo profile tải phù hợp | Có, thêm stress/load |
| Độ trễ p95/p99 KDF dưới tải đại diện | Có thể dùng benchmark định kỳ; tránh hard assert quá sát | **Có**, đo kiểm soát |
| Phân tích khác biệt timing từng byte, dấu vết cache | Không nên dựa vào một assert mỏng | **Có**, phương pháp chuyên biệt |
| Thống kê timing từ xa với nhiều mẫu | Không phù hợp trong CI thiếu ổn định | Có thể dùng staging/test được cấp phép |

Với CI thông thường, phần **dễ duy trì và đáng tin** nhất là ngăn lỗi thiết kế: kiểm tra kiểu, độ dài, API so sánh, thứ tự validate, không có fallback, hành vi mã lỗi và không log bí mật. Dùng benchmark độ trễ như **tín hiệu hồi quy**, nhưng xây tiêu chí thống kê riêng trước khi biến nó thành điều kiện chặn release.

Một bài test có thể kiểm tra `hmac.compare_digest(expected, candidate)` trả `True` cho đúng và `False` cho sai ở nhiều vị trí. **Đó là kiểm thử chức năng**, không phải phép chứng minh constant-time. Không báo cáo nó là “đã kiểm chứng chống side channel” nếu chưa đo/đánh giá đường thực thi.

## 13. Phân tích bằng công cụ chuyên biệt

Ngoài đo stopwatch, có thể cân nhắc:

- **Review đường mã và API**: xác định phép so sánh bí mật, nhánh rẽ theo byte, truy cập bộ nhớ phụ thuộc dữ liệu, timeout và đường lỗi.
- **dudect**: phương pháp đo và kiểm tra thống kê các phân phối thời gian của code mật mã trong môi trường kiểm soát. Nó hỗ trợ phát hiện tín hiệu, không chứng minh tuyệt đối an toàn hoặc tính khai thác thực tế.
- **Các công cụ phân tích constant-time hoặc instrumentation** phù hợp ngôn ngữ/kiến trúc: giúp xem nhánh và truy cập bộ nhớ phụ thuộc bí mật, với giới hạn theo compiler và runtime.
- **Profiling và tracing nội bộ**: tách thời gian DB, KDF, I/O, cache và logging để tránh quy chênh lệch endpoint cho phép so sánh.
- **Load test**: xác nhận chính sách KDF và dummy verify (nếu có) không làm cạn CPU/RAM trong những tình huống lạm dụng dự đoán được.

Các công cụ cần chạy với **fixture giả**, môi trường được phê duyệt và quyền thích hợp. Không coi kết quả của một công cụ là bằng chứng cuối cùng; cần đánh giá cùng threat model và review triển khai.

## 14. Báo cáo một đợt kiểm thử timing

Một báo cáo có thể dùng cấu trúc sau:

```text
Test ID:
  TIMING-LOGIN-ENUMERATION-001

Mục tiêu:
  Đánh giá khả năng phân biệt account tồn tại/sai mật khẩu
  và account không tồn tại qua latency/HTTP response.

Phạm vi:
  Auth API trong staging; tài khoản và mật khẩu giả lập;
  không thử tải production.

Môi trường:
  Runtime, thư viện KDF, OS, CPU, container limits, DB,
  số replica, tải nền và cấu hình rate limit.

Hai nhóm:
  A = account tồn tại + mật khẩu sai
  B = account không tồn tại + đầu vào cùng đặc điểm.

Thiết kế:
  Nhóm xen kẽ ngẫu nhiên, warm-up, n mẫu mỗi nhóm,
  giới hạn lưu lượng; cùng đường HTTP/TLS nếu có thể.

Số liệu:
  p50/p95/p99, phân phối, số mẫu lỗi/timeouts,
  confidence interval hoặc phân tích thống kê phù hợp;
  trạng thái/độ dài response; số lượt gọi KDF.

Kết luận:
  Có/không thấy bằng chứng khác biệt trong điều kiện đo;
  chưa thể suy rộng sang mọi môi trường hoặc chứng minh constant-time.

Hành động:
  Chặn enumeration, điều tiết tải, sửa nhánh lỗi,
  bổ sung kiểm thử/giám sát và lên lịch đo lại.
```

Không công bố raw secret, mật khẩu, pepper hoặc token trong báo cáo. Nếu cần tái hiện, cung cấp **fixture giả**, commit/version của code và thiết lập benchmark đã được làm sạch.

## 15. Các lỗi thường gặp khi đo timing

| Lỗi | Vì sao sai hoặc nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Đo một lần rồi kết luận `A` chậm hơn `B` | Scheduler/cache tạo dao động lớn | Đo phân phối, lặp nhiều đợt |
| Đo `wrong_first` dài 32 byte với `wrong_last` dài 31 byte | Vừa đổi vị trí sai vừa đổi độ dài | Giữ cùng độ dài/kiểu, chỉ thay một yếu tố |
| Đo toàn bộ login rồi quy chênh lệch cho `==` | DB, KDF, MFA, network và cấp token đều ảnh hưởng | Đo từng lớp và kết hợp |
| Dùng Python `==` hoặc vòng for để so secret | Có thể rò đường thoát sớm | Dùng API timing-safe của nền tảng |
| Tự viết hàm “constant-time” rồi tin vào số đo nhỏ | Bytecode/compiler/CPU khác có thể tạo rò rỉ | Dùng thư viện uy tín và đánh giá chuyên biệt |
| Cho rằng `compare_digest` che cả độ dài | Theo tài liệu, độ dài/kiểu vẫn có thể lộ | Chuẩn hóa và validate format, dùng operand cùng kiểu/độ dài |
| Cho rằng p-value nhỏ tự chứng minh tấn công | Khác biệt có thể do nhiễu hoặc business logic | Đánh giá kích thước hiệu ứng, nguồn rò và khả năng quan sát |
| Cho rằng p-value lớn là đã constant-time | Thiếu mẫu hoặc nhiễu có thể che rò rỉ | Ghi giới hạn bằng chứng, bổ sung review/công cụ |
| Gộp kết quả từ CPU/runtime khác nhau | Môi trường không đồng nhất | Phân tầng kết quả theo build và môi trường |
| Bỏ hết outlier để đồ thị trông đẹp | Che lỗi tải thực hoặc thiên lệch mẫu | Ghi quy tắc xử lý dữ liệu trước khi đo |
| Thêm `sleep()` vào mọi lỗi rồi báo “đã sửa” | Không bảo đảm che rò; có thể gây DoS | Xử lý nguyên nhân, thiết kế cùng giới hạn tải |
| Chạy dummy Argon2id không rate limit cho username giả | Biến enumeration fix thành điểm cạn RAM | Chống lạm dụng và giới hạn KDF concurrency |
| Benchmark bằng mật khẩu/token thật | Tăng nguy cơ lộ bí mật | Chỉ dùng test fixture và dữ liệu tổng hợp |
| Chạy hàng nghìn verify đồng thời trên production | Có thể ảnh hưởng người dùng và gây sự cố | Môi trường được cấp phép, giới hạn tài nguyên |

## 16. Kịch bản thực hành

Một dịch vụ dùng Argon2id cho mật khẩu và so HMAC tag của một token nội bộ. Kỹ sư đề xuất ba thử nghiệm:

- **A:** So sánh hai HMAC tag **cùng 32 byte**, khác nhau ở byte đầu/giữa/cuối bằng `hmac.compare_digest`.
- **B:** Gọi API login với account tồn tại/mật khẩu sai và account không tồn tại, so response và latency.
- **C:** Chuyển toàn bộ nhánh lỗi sang chạy Argon2id 10 lần rồi sleep 1 giây để “bảo đảm constant-time”.

### Câu hỏi 1. Thử nghiệm A đo được điều gì?

**Gợi ý:** Nó khảo sát timing của phép so sánh digest dưới điều kiện cùng kiểu, cùng độ dài. Nó không chứng minh toàn bộ hệ thống constant-time và không đánh giá user enumeration.

### Câu hỏi 2. Vì sao cần xen kẽ ngẫu nhiên mẫu A/B khi đo login?

**Gợi ý:** Nếu đo hết account tồn tại trước rồi mới đo account không tồn tại, thay đổi tải, CPU frequency hoặc cache theo thời gian có thể bị nhầm là khác biệt do trạng thái tài khoản.

### Câu hỏi 3. Thử nghiệm B thấy account không tồn tại phản hồi nhanh hơn rõ rệt. Có thể kết luận lỗi nằm ở `hmac.compare_digest`?

**Gợi ý:** Không. Có khả năng đường account không tồn tại không chạy Argon2id hoặc DB/logic khác nhau. Cần tracing để tìm nguồn chênh lệch.

### Câu hỏi 4. Đề xuất C có vấn đề gì?

**Gợi ý:** Chạy KDF tốn tài nguyên nhiều lần cho mọi request có thể gây cạn CPU/RAM, sleep cũng không bảo đảm không rò các tín hiệu khác. Phải xác định nguồn rò, kiểm soát request, cân nhắc thiết kế phản hồi và giới hạn KDF đồng thời.

### Câu hỏi 5. Nếu test không tìm thấy khác biệt timing ở A, có thể viết “chứng minh không có timing side channel” không?

**Gợi ý:** Không. Chỉ có thể nói **chưa quan sát thấy khác biệt trong điều kiện đo đã ghi nhận**, và cần phối hợp review mã/công cụ khác.

### Câu hỏi 6. Nếu tăng Argon2id `m` từ 64 MiB lên 128 MiB, điều gì cần đo ngoài latency trung bình?

**Gợi ý:** Peak RSS/bộ nhớ, số verify đồng thời, p95/p99, hàng đợi, timeout, memory pressure và khả năng phục vụ khi có request sai hàng loạt. Đây là **bài toán work factor và khả năng chịu tải**, không đơn thuần là timing leak.

## 17. Câu hỏi tự kiểm tra

**1. Timing-safe comparison giải quyết vấn đề nào?**  
Giảm nguy cơ thời gian so sánh tiết lộ nội dung bí mật qua byte sai ở vị trí nào, trong các giả định và giới hạn của API được dùng.

**2. `hmac.compare_digest` có che được việc hai operand khác độ dài không?**  
Không bảo đảm. Độ dài hoặc kiểu có thể suy ra; hãy dùng dữ liệu cùng kiểu và độ dài phù hợp khi cần che nội dung.

**3. Vì sao không đánh giá constant-time bằng một giá trị trung bình?**  
Thời gian có nhiễu và phân phối; cần đo nhiều mẫu, điều kiện ổn định, nhóm đối chứng, phương pháp thống kê và review triển khai.

**4. Có thể dùng `sleep(1)` để chứng minh endpoint login constant-time không?**  
Không. Sleep không sửa nguyên nhân, có thể tạo tác dụng phụ mới và không che tất cả kênh quan sát.

**5. Đo correct vs incorrect password ở HTTP có thay thế đo local digest comparison không?**  
Không. HTTP gồm DB, KDF, MFA, network và cấp phiên; hai phép đo trả lời các câu hỏi khác nhau.

**6. Vì sao không chạy Argon2id cho mọi reset token sai để làm đều timing?**  
Token sai do đối phương tạo có thể được gửi hàng loạt. Việc chạy KDF đắt trước khi xác minh token biến endpoint thành điểm DoS; cần xác thực token và giới hạn thử trước.

**7. Argon2id có làm mọi phép so sánh MAC trong ứng dụng constant-time không?**  
Không. Argon2id là password KDF; so MAC/token phải dùng API so sánh phù hợp độc lập với KDF.

**8. Nếu hai nhóm có chênh lệch timing có ý nghĩa thống kê, có phải chắc chắn khai thác được không?**  
Không. Cần xác định chênh lệch bắt nguồn từ dữ liệu bí mật, có thể quan sát bởi đối phương và đủ độ ổn định theo mô hình đe dọa.

**9. Nếu không tìm thấy chênh lệch, có thể khẳng định không có kênh kề không?**  
Không. Kết quả âm chỉ giới hạn trong số mẫu, môi trường, loại dữ liệu và phương pháp thử.

**10. CI nên ưu tiên kiểm tra điều gì trước khi thêm timing benchmark khó ổn định?**  
Dùng API timing-safe thay cho so sánh tự viết, parse/validate record có resource bounds, không fallback yếu, phản hồi chung, rate limit, concurrency limit, và bảo vệ phiên.

## Ghi nhớ cốt lõi

**Đo timing trong kiểm thử là một quá trình thu thập bằng chứng có kiểm soát, không phải phép chứng minh tuyệt đối bằng stopwatch.** Bắt đầu từ **mô hình đe dọa**, so sánh các nhóm dữ liệu cùng kiểu/độ dài, có đối chứng, warm-up, xen kẽ mẫu, đo phân phối và ghi rõ nhiễu. Đo riêng phép so sánh digest và luồng đăng nhập end-to-end; dùng `hmac.compare_digest` cho các tag/digest phù hợp thay vì so sánh bí mật thủ công. Đối với password hashing, bảo vệ trước **dò đoán ngoại tuyến** vẫn phụ thuộc Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor và chất lượng mật khẩu. Đối với đăng nhập, cần song song chống **enumeration, brute force online và DoS**, không chạy KDF vô hạn chỉ để làm đều thời gian.

## Tài liệu tham khảo

- [Python hmac — `compare_digest`](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — API so sánh phù hợp và giới hạn đối với kiểu/độ dài.
- [Python time — `perf_counter_ns`](https://docs.python.org/3/library/time.html#time.perf_counter_ns) — đồng hồ độ phân giải cao cho benchmark.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — phản hồi lỗi, chống enumeration, giới hạn thử và bảo vệ đăng nhập.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, cost, salt, pepper và nâng cấp hash.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử an toàn cho luồng xác thực và lỗ hổng thông tin.
- [dudect — `dudect` project](https://github.com/oreparaz/dudect) — phương pháp phát hiện tín hiệu timing trong triển khai mật mã.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thuật toán Argon2, tham số chi phí và đặc điểm memory-hard.
