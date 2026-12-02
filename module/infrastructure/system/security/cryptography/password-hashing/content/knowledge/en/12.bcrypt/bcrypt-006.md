# Benchmark bcrypt: đo chi phí xác minh mật khẩu trong hệ thống đăng nhập

## 1. Vì sao phải benchmark bcrypt?

**bcrypt** là thuật toán băm mật khẩu chuyên dụng (*password hashing*) có **work factor** — thường gọi là `cost` hoặc `rounds` — để tăng công sức cần thiết cho một lần tạo hoặc xác minh hash. Khi cơ sở dữ liệu mật khẩu bị đánh cắp, kẻ tấn công có thể thử đoán **ngoại tuyến** trên bản hash. Việc tăng cost khiến mỗi phép thử đắt hơn.

Đổi lại, ứng dụng cũng phải trả chi phí đó mỗi lần người dùng đăng nhập. Nếu cost thấp, khả năng chống dò ngoại tuyến yếu hơn; nếu cost quá cao, đăng nhập chậm, CPU quá tải và kẻ tấn công có thể lợi dụng nhiều yêu cầu sai để gây gián đoạn dịch vụ.

**Benchmark bcrypt** là quá trình đo một cách lặp lại, có kiểm soát để trả lời:

1. Một lần tạo hash hoặc xác minh mật khẩu mất bao lâu ở từng cost?
2. Độ trễ thay đổi thế nào khi nhiều người đăng nhập cùng lúc?
3. Với số CPU và ngân sách tài nguyên hiện có, hệ thống xử lý được bao nhiêu lượt xác minh mỗi giây?
4. Cost nào đáp ứng cả mục tiêu chống dò ngoại tuyến lẫn mục tiêu độ trễ và khả năng phục vụ?
5. Khi tăng cost, làm thế nào xác minh được các hash cũ và nâng cấp dần?

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, benchmark là một phần của việc **lưu và xác minh mật khẩu an toàn**. Phải kết hợp kết quả đo với salt, chất lượng mật khẩu, bảo vệ đăng nhập và phương án nâng cấp hash; **không thể suy tính an toàn chỉ từ một số mili giây**.

> **Mục tiêu bài học:** Thiết kế, thực hiện và diễn giải một benchmark bcrypt có thể lặp lại, đồng thời tránh những lỗi về đầu vào 72 byte, cách đọc cost, môi trường đo và tải đồng thời.

## 2. Hiểu cost trước khi đo

bcrypt dựa trên cơ chế xử lý khóa tốn công và có tham số cost dạng số nguyên. Về nguyên tắc, khối lượng tính toán chính tăng xấp xỉ theo **lũy thừa của 2** khi tăng cost.

\[
\text{Work}(c)\propto 2^c
\]

Do đó, tăng từ cost 11 lên 12 thường khiến thời gian tính bcrypt **xấp xỉ gấp đôi** nếu đo trên cùng phần cứng và điều kiện; tăng thêm hai mức có thể làm công việc tăng khoảng bốn lần. Đây là **xu hướng thuật toán**, không phải hằng số thời gian bảo đảm cho mọi thư viện hoặc mọi mức tải.

| Cost minh họa | Khối lượng tương đối so với cost 10 | Điều cần hiểu |
| --- | ---: | --- |
| 10 | 1× | Mốc để so sánh trong thí nghiệm |
| 11 | ~2× | Thường gần gấp đôi công việc chính |
| 12 | ~4× | Thường gần bốn lần cost 10 |
| 13 | ~8× | Có thể ảnh hưởng rõ đến thông lượng đăng nhập |

**Các cost trên chỉ là tập thử nghiệm, không phải mức khuyến nghị áp dụng mặc định.** Cần xem hướng dẫn bảo mật hiện hành và chính sách nội bộ để chọn dải cost ban đầu, sau đó đo trên hệ thống thực.

bcrypt chủ yếu làm phép thử tốn **thời gian CPU**, không phải thuật toán *memory-hard* như Argon2id hay scrypt. Vì vậy, không thể so cost của bcrypt với số lượt, dung lượng bộ nhớ hoặc tham số song song của Argon2id bằng cách so các giá trị số.

## 3. Bản ghi bcrypt lưu gì?

Thư viện bcrypt tạo salt ngẫu nhiên riêng cho từng password hash. Một bản ghi thường có cấu trúc như sau:

~~~text
$2b$12$<22-ky-tu-salt><31-ky-tu-hash>
~~~

Đây là **chuỗi cấu trúc minh họa**, chưa phải hash dùng được. Với định dạng bcrypt thông dụng, tổng độ dài biểu diễn là **60 ký tự ASCII**. Phần tiền tố chứa biến thể và cost; salt 128 bit được mã hóa theo bảng ký tự riêng của bcrypt và lưu chung với kết quả.

| Thành phần | Ý nghĩa |
| --- | --- |
| `$2b$` | Biến thể/định dạng bcrypt thông dụng |
| `12` | Cost được mã hóa trong bản ghi |
| Salt | Giá trị ngẫu nhiên để cùng mật khẩu vẫn tạo ra các hash khác nhau |
| Hash | Dữ liệu dùng để xác minh mật khẩu, không phải ciphertext có thể giải mã |

Khi đăng nhập, `bcrypt.checkpw(password_bytes, stored_hash)` lấy **cost và salt từ bản ghi đã lưu**. Không tự tạo salt mới để kiểm tra một hash cũ; cũng không dùng cost hiện hành để tạo hash mới rồi so sánh nguyên chuỗi với hash cũ.

Salt **không bí mật**; nó giúp chống tái sử dụng bảng tính trước như rainbow table. Work factor làm việc kiểm tra **mỗi ứng viên** tốn công hơn. Cả hai quan trọng nếu hash bị lộ.

## 4. Xác định mục tiêu và môi trường benchmark

Trước khi chạy, thống nhất ngân sách độ trễ và tài nguyên của luồng xác thực. Ví dụ, một mục tiêu có thể là giữ p95 đăng nhập trong mức SLO của ứng dụng **khi tải cao điểm**, nhưng không có một con số p95 chung phù hợp mọi hệ thống.

| Thành phần cần ghi | Nội dung nên lưu trong báo cáo |
| --- | --- |
| Phần cứng | Loại CPU, số lõi/vCPU, tần số, RAM; có giới hạn CPU của container/VM hay không |
| Phần mềm | Hệ điều hành, phiên bản Python/runtime, phiên bản thư viện `bcrypt` |
| Kiểu triển khai | Số worker, process/thread, tài nguyên dùng chung với dịch vụ khác |
| Tập cost | Dải giá trị sẽ đo, vì sao chọn dải này |
| Tải | Một lượt tuần tự, mức đồng thời đại diện, giờ cao điểm và tải tăng đột biến |
| Chỉ số | p50/p95/p99, throughput, CPU, RSS/RAM, queue wait, timeout, lỗi |
| Chính sách bảo mật | Chặn mật khẩu yếu, giới hạn tốc độ, MFA, yêu cầu nâng cấp hash cũ |

Nên đo **hai lớp**:

- **Microbenchmark KDF:** đo riêng `hashpw()` và `checkpw()` để thấy sự khác biệt giữa các cost.
- **Benchmark luồng đăng nhập:** đo từ khi API nhận yêu cầu đến lúc phản hồi, gồm tra cứu tài khoản, kiểm tra trạng thái, KDF, MFA, phiên và hàng đợi.

Một microbenchmark nhanh **không chứng minh** dịch vụ có thể xử lý hàng nghìn đăng nhập đồng thời. Ngược lại, nếu chỉ đo API mà không đo riêng KDF, có thể khó biết độ trễ tăng do bcrypt hay do database/mạng.

## 5. Thực hành Python: benchmark bcrypt theo cost

Ví dụ sau dùng thư viện `bcrypt` của Python, mật khẩu thử **không có thật** và các cost 10, 11, 12 để học cách đo. Các cost được chọn để thử quan hệ tăng thời gian; **không phải ngưỡng bảo mật phổ quát**.

Cài thư viện:

~~~bash
python -m pip install bcrypt
~~~

Tạo script trong môi trường thử nghiệm của người học:

~~~python
import math
import statistics
import time

import bcrypt


# Dữ liệu giả để đo; không lấy mật khẩu người dùng từ production.
PASSWORD = b"benchmark-only-do-not-use-as-real-password"
WRONG_PASSWORD = b"another-benchmark-password"
COSTS = (10, 11, 12)
REPETITIONS = 20
WARMUPS = 2

assert len(PASSWORD) <= 72
assert len(WRONG_PASSWORD) <= 72


def time_ms(work):
    start = time.perf_counter()
    result = work()
    return (time.perf_counter() - start) * 1000.0, result


def summarize(samples):
    ordered = sorted(samples)
    index_p95 = math.ceil(0.95 * len(ordered)) - 1
    return {
        "p50_ms": round(statistics.median(ordered), 1),
        "p95_ms": round(ordered[index_p95], 1),
        "min_ms": round(ordered[0], 1),
        "max_ms": round(ordered[-1], 1),
    }


for cost in COSTS:
    # Một bản ghi có cost này dùng cho các phép verify lặp lại.
    stored_hash = bcrypt.hashpw(
        PASSWORD, bcrypt.gensalt(rounds=cost)
    )

    for _ in range(WARMUPS):
        assert bcrypt.checkpw(PASSWORD, stored_hash)

    measurements = {"hash": [], "verify_ok": [], "verify_bad": []}

    for _ in range(REPETITIONS):
        elapsed, _ = time_ms(
            lambda: bcrypt.hashpw(
                PASSWORD, bcrypt.gensalt(rounds=cost)
            )
        )
        measurements["hash"].append(elapsed)

        elapsed, valid = time_ms(
            lambda: bcrypt.checkpw(PASSWORD, stored_hash)
        )
        assert valid
        measurements["verify_ok"].append(elapsed)

        elapsed, valid = time_ms(
            lambda: bcrypt.checkpw(WRONG_PASSWORD, stored_hash)
        )
        assert not valid
        measurements["verify_bad"].append(elapsed)

    print(f"cost={cost}")
    for operation, samples in measurements.items():
        print(f"  {operation}: {summarize(samples)}")
~~~

Script có các điểm quan trọng:

1. **Tạo hash theo từng cost:** dùng `gensalt(rounds=cost)` rồi `hashpw()`; mỗi lần tạo hash trong vòng đo có salt mới.
2. **Verify đúng và sai:** dùng cùng hash để kiểm tra cả mật khẩu đúng lẫn mật khẩu sai; hai loại yêu cầu đều phải thực hiện công việc xác minh.
3. **Warm-up:** chạy vài lần trước đo để giảm ảnh hưởng khởi tạo ban đầu. Warm-up không thay cho kiểm soát môi trường.
4. **Đồng hồ đo:** `time.perf_counter()` đo thời gian trôi qua, không phải CPU time.
5. **Thống kê:** báo p50/p95, min/max thay vì chỉ một số trung bình.
6. **Không log bí mật:** script chỉ in số đo; trên hệ thống thật không in mật khẩu hay giá trị hash của người dùng.

Với **20 lượt đo**, p95 chỉ là một ước lượng thô; mẫu quá ít để tuyên bố p99 đáng tin. Hãy tăng số lượt trong môi trường đo nghiêm túc, chạy lại nhiều đợt và xem độ biến thiên. Không chạy phép thử nặng kéo dài trực tiếp trên máy chủ đang phục vụ người dùng khi chưa kiểm soát tải.

### Kết quả mong đợi là gì?

Các giá trị dưới đây **hoàn toàn giả định**, chỉ minh họa cách đọc dữ liệu, **không phải benchmark đã thực hiện**:

| Cost | `hashpw` p50 giả định | `checkpw` p50 giả định | Xu hướng |
| --- | ---: | ---: | --- |
| 10 | 65 ms | 64 ms | Mức gốc |
| 11 | 129 ms | 128 ms | Khoảng gấp đôi |
| 12 | 258 ms | 257 ms | Khoảng gấp bốn lần cost 10 |

Hash và verify thường có chi phí bcrypt gần nhau vì cùng thực hiện khối công việc mật mã. Nhưng việc tạo salt, CPU scheduler, thư viện, tải và hệ điều hành có thể khiến số đo không trùng nhau. Thời gian **xác minh sai mật khẩu không thể coi là gần 0 ms**: bcrypt vẫn cần tính toán để quyết định không khớp.

## 6. Giới hạn 72 byte: điều bắt buộc kiểm soát trước benchmark

bcrypt có giới hạn lịch sử quan trọng: trong nhiều định dạng/triển khai, mật khẩu đầu vào **chỉ được xử lý tối đa 72 byte**. Một số phiên bản thư viện cũ **âm thầm cắt phần vượt 72 byte**; các phiên bản mới của thư viện Python `bcrypt` có thể **từ chối** đầu vào dài hơn bằng lỗi. Vì vậy phải xác nhận hành vi của **phiên bản thực sự đang dùng**, nhất là khi nâng cấp thư viện.

**72 byte không phải 72 ký tự.** Tiếng Việt và emoji thường chiếm nhiều byte khi mã hóa UTF-8:

~~~python
plain = "a" * 72
accented = "á" * 40

assert len(plain) == 72
assert len(plain.encode("utf-8")) == 72

assert len(accented) == 40
assert len(accented.encode("utf-8")) > 72
~~~

Nếu benchmark bằng một chuỗi dài rồi thư viện **âm thầm cắt nó**, kết quả đo vẫn có thể trông hợp lý nhưng không phản ánh đúng đường xử lý mà ứng dụng muốn chấp nhận.

Đối với hệ thống mới cần hỗ trợ mật khẩu/passphrase Unicode dài, thường thuận lợi hơn khi chọn **Argon2id**; có thể cân nhắc scrypt hay PBKDF2 tùy yêu cầu. Nếu phải giữ bcrypt, cần công bố rõ chính sách, xử lý byte nhất quán, **không tự cắt mật khẩu** và có kế hoạch chuyển đổi khỏi giới hạn bất tiện này. Không tự tiền xử lý bằng các công thức băm/ghép đơn giản rồi cho rằng đã giải quyết an toàn vấn đề.

Đặc biệt khi di chuyển hệ thống bcrypt cũ có hành vi cắt 72 byte, hãy bảo toàn khả năng xác minh thông tin xác thực hiện hành trong giai đoạn chuyển đổi. **Thay đổi đột ngột quy tắc xử lý byte có thể khóa tài khoản hoặc thay đổi những mật khẩu được chấp nhận**.

## 7. Benchmark tải đồng thời và giới hạn CPU

Microbenchmark thường đo một KDF chạy một lúc. Trong ứng dụng thực, nhiều người đăng nhập hoặc nhiều bot thử mật khẩu có thể kích hoạt các phép bcrypt cùng lúc.

~~~mermaid
flowchart TD
    A["Nhiều yêu cầu đăng nhập đến API"] --> B["Kiểm tra kích thước + rate limit"]
    B --> E["Tra cứu/kiểm tra trạng thái credential"]
    E --> C["Hàng đợi có giới hạn / cấp quyền chạy KDF"]
    C --> D["Nhóm worker xác minh bcrypt"]
    D --> F{"Đủ điều kiện xác thực?"}
    F -->|"Có"| G["Kiểm tra MFA và cấp phiên"]
    F -->|"Không"| H["Phản hồi lỗi chung"]
~~~

Sơ đồ là mô hình xử lý khái niệm: ứng dụng cần đọc hash và trạng thái trước khi xác minh; với tài khoản không tồn tại, có thể chọn đường dummy hash phù hợp. Mục tiêu là kiểm soát tốc độ và số phép tính đồng thời trước khi chạy KDF tốn công.

Các phép tính cần quan sát:

| Chỉ số | Cách hiểu |
| --- | --- |
| **Login requests/second** | Số yêu cầu tới hệ thống, gồm thành công và thất bại |
| **Successful verifications/second** | Số phép xác minh hoàn tất trong một giây |
| **Số KDF chạy đồng thời** | Số worker/process/thread đang thực hiện bcrypt |
| **CPU utilization** | CPU thực sự bị tiêu thụ so với ngân sách vCPU/core |
| **Queue wait time** | Yêu cầu chờ trước khi được chạy bcrypt |
| **End-to-end p50/p95/p99** | Độ trễ người dùng, gồm cả DB, chờ, bcrypt, MFA và phản hồi |
| **Timeout, rejected, throttled** | Tỷ lệ bị giới hạn hoặc từ chối khi quá tải |

Nếu một verify tốn **0,2 giây wall-clock khi chạy đơn lẻ**, không thể suy ngay rằng hệ thống chỉ xử lý 5 login/giây. Nhiều lõi có thể chạy nhiều KDF cùng lúc; ngược lại, tài nguyên tranh chấp, số worker và hàng đợi có thể khiến throughput thấp hơn kỳ vọng.

Với mô hình ổn định, **định luật Little** giúp liên hệ thông lượng, thời gian và số việc trung bình trong hệ thống:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình trong phạm vi đo, `λ` là thông lượng mỗi giây và `W` là thời gian trung bình mỗi công việc ở phạm vi đó. Đây là công cụ **ước lượng capacity**, không phải công thức cho ra số core cần thiết nếu chưa biết chi phí CPU và hành vi hàng đợi.

### Cách thử tải tổng thể

1. Chuẩn bị tài khoản thử và dữ liệu hash an toàn, có các cost mục tiêu.
2. Đặt số worker, CPU limit và rate limit giống môi trường triển khai.
3. Tăng tải theo các mức: tải thường, cao điểm, burst và vượt năng lực.
4. Đo p95/p99, thông lượng **hoàn tất**, CPU, queue wait, timeout và số request bị giới hạn.
5. Thử riêng tỷ lệ đăng nhập sai cao và các lần đăng nhập có **rehash** để biết giới hạn trong tình huống bất lợi.
6. Giữ phần công việc không liên quan (DB, mạng, MFA giả lập) nhất quán giữa các lượt thử; tránh quy kết mọi độ trễ cho bcrypt.

Không chỉ tăng số thread rồi xem kết quả. Với runtime và thư viện cụ thể, cần xác minh mức song song thật; nhiều thread không đảm bảo nhiều phép tính CPU được xử lý hiệu quả trên nhiều lõi.

## 8. Chọn cost dựa trên kết quả benchmark

Nên lựa chọn cost theo quy trình:

1. **Xác định mức bảo mật tối thiểu:** dựa trên hướng dẫn hiện hành, chính sách tổ chức và mức rủi ro; tuyệt đối không dùng cost chỉ vì một ví dụ có vẻ nhanh.
2. **Đo các cost ứng viên:** giữ cố định dữ liệu, môi trường và phương pháp đo; ghi kết quả để so sánh.
3. **Loại cấu hình không đáp ứng tải:** nếu p95/p99, CPU, hàng đợi hoặc lỗi vượt giới hạn, điều chỉnh năng lực hệ thống, số worker và cost.
4. **Chọn cấu hình được phép:** cân bằng khả năng chống dò ngoại tuyến với ngân sách độ trễ, CPU và khả năng chống lạm dụng.
5. **Lập kế hoạch nâng cấp:** lưu cost trong hash, kiểm tra khả năng xác minh hash cũ và theo dõi hiệu năng sau triển khai.

Mục tiêu nên nêu cụ thể như “ở tải cao điểm đại diện, độ trễ toàn tuyến phải nằm trong SLO và CPU còn biên an toàn”, thay vì “bcrypt chạy dưới 100 ms trên laptop”.

### Ví dụ bảng tổng hợp quyết định

| Cost | KDF p95 đo được | Login p95 dưới tải | CPU đỉnh | Quyết định |
| --- | --- | --- | --- | --- |
| A | Điền kết quả | Điền kết quả | Điền kết quả | Đối chiếu yêu cầu bảo mật |
| B | Điền kết quả | Điền kết quả | Điền kết quả | Đối chiếu SLO |
| C | Điền kết quả | Điền kết quả | Điền kết quả | Đối chiếu capacity |

Bảng là mẫu điền kết quả, **không có số đo tự nhận là thực tế**. Sau khi xác định cost, phải giữ nhật ký quyết định: ngày đo, hạ tầng, phiên bản thư viện, số worker, cấu hình CPU/RAM, mức tải và nguyên nhân chọn.

## 9. Khi tăng cost: nâng cấp hash như thế nào?

Một hash bcrypt đã lưu có cost riêng trong tiền tố. Nếu hệ thống đổi **cost chính sách** từ 11 lên 12, hash cũ vẫn xác minh theo cost 11 cho đến khi được **tạo lại từ mật khẩu người dùng**.

Luồng nâng cấp an toàn:

1. Nhận mật khẩu người dùng qua TLS, giới hạn tốc độ và kiểm tra trạng thái tài khoản.
2. Gọi `bcrypt.checkpw(submitted_bytes, stored_hash)` với hash đang lưu.
3. Chỉ khi xác minh **thành công**, kiểm tra cost/biến thể của hash so với chính sách được phê duyệt.
4. Nếu cần nâng cấp và mật khẩu đáp ứng quy tắc xử lý hiện hành, tạo hash mới bằng `bcrypt.hashpw(submitted_bytes, bcrypt.gensalt(rounds=new_cost))`. Salt mới được sinh tự động.
5. Ghi hash mới bằng cập nhật có điều kiện (kiểm tra phiên bản/hash cũ) để không ghi đè một lần đổi mật khẩu đồng thời.
6. Giám sát tỷ lệ nâng cấp và độ trễ; đăng nhập có rehash có thể phải trả **cả chi phí verify cũ và hash mới**.

**Không thể tính hash mới của cùng mật khẩu chỉ bằng cách thay số cost trong chuỗi cũ.** Không lưu mật khẩu plaintext để rehash hàng loạt. Với tài khoản lâu không đăng nhập, có thể yêu cầu đặt lại mật khẩu theo quy trình khôi phục an toàn.

Nếu hệ thống cần di chuyển từ bcrypt sang Argon2id, có thể xác minh bcrypt cũ thành công rồi tạo hash Argon2id bằng **mật khẩu người dùng vừa nhập**, sau đó thay bản ghi và đánh dấu thuật toán. Với mật khẩu đã bị lộ, **rehash không vô hiệu hóa bí mật cũ**: cần yêu cầu đổi hoặc đặt lại mật khẩu và xử lý phiên có nguy cơ.

### Kiểm soát việc hạ cost ngoài ý muốn

Đừng tự động rehash mọi hash có cost **khác** cost hiện tại nếu điều đó có thể dẫn tới **hạ** cost. Thư viện hoặc cấu hình được triển khai mới có thể thay default; cần quản lý giá trị mục tiêu, biến thể và chính sách nâng cấp rõ ràng.

## 10. Benchmark bcrypt khác gì benchmark Argon2id, scrypt và PBKDF2?

| Thuật toán | Chi phí cốt lõi | Điều cần benchmark | Hạn chế/chú ý |
| --- | --- | --- | --- |
| **bcrypt** | CPU, tham số `cost` tăng theo cấp số mũ | Thời gian hash/verify, CPU, throughput và độ trễ khi chạy đồng thời | Giới hạn đầu vào khoảng **72 byte**, tùy thư viện có thể cắt hoặc từ chối |
| **Argon2id** | **Bộ nhớ**, số lượt và độ song song | p95/p99, RSS/RAM và áp lực bộ nhớ khi nhiều KDF cùng chạy | Thường ưu tiên cho hệ thống mới khi môi trường phù hợp |
| **scrypt** | CPU và bộ nhớ, tham số `N, r, p` | RAM đỉnh, CPU, hàng đợi và thông lượng | Phải quản lý chặt ngân sách bộ nhớ |
| **PBKDF2** | Nhiều vòng PRF/HMAC, chủ yếu CPU | Số vòng lặp, CPU và thời gian xác minh | Phù hợp các môi trường có ràng buộc tương thích/tiêu chuẩn |

Không so sánh `bcrypt cost=12` với `Argon2id t=3` theo trị số. Khi đánh giá thay thế thuật toán, so sánh **bộ cấu hình hợp lệ về bảo mật**, sau đó đo chi phí CPU, RAM, độ trễ và hiệu năng **trên cùng hệ thống mục tiêu**.

bcrypt không nhất thiết “không an toàn” chỉ vì đã tồn tại lâu: với salt và cost phù hợp, nó vẫn có thể bảo vệ mật khẩu tốt hơn rất nhiều so với SHA-256 trực tiếp. Tuy vậy, với dự án mới cần hỗ trợ mật khẩu/passphrase dài và khả năng chống dò đoán tận dụng bộ nhớ, **Argon2id thường đáng ưu tiên** khi có thư viện và hạ tầng hỗ trợ.

## 11. Bảo vệ luồng đăng nhập trước chi phí KDF

Việc cố tình làm bcrypt tốn CPU tạo ra rủi ro ngược lại: bot có thể gửi nhiều yêu cầu sai, buộc server tính bcrypt rồi gây quá tải. Vì vậy, **benchmark không kết thúc ở việc chọn cost**.

- **Kiểm soát trước KDF:** giới hạn kích thước request và mật khẩu, kiểm tra rate limit, phát hiện traffic bất thường.
- **Giới hạn đồng thời:** dùng worker pool hoặc semaphore có giới hạn; tránh hàng đợi vô hạn và bảo vệ CPU cho các dịch vụ khác.
- **Phản hồi thống nhất:** tránh để khác biệt mã lỗi hoặc thời gian phản hồi tiết lộ tài khoản có tồn tại; có thể dùng dummy hash với kiểm soát tải thích hợp.
- **MFA và chống credential stuffing:** ngăn chiếm tài khoản bằng mật khẩu đã lộ; không thay cho bcrypt hay rate limit.
- **Quản lý phiên:** thu hồi phiên/token khi đổi mật khẩu hoặc nghi ngờ xâm nhập; bcrypt không tự đăng xuất các phiên đã cấp.
- **Quan sát vận hành:** theo dõi p95/p99, tỷ lệ đăng nhập lỗi, tần suất bị throttle, CPU, queue wait và tỷ lệ rehash.

**Dummy hash** cho tài khoản không tồn tại có thể làm các đường lỗi gần nhau hơn về thời gian, nhưng **cũng tốn CPU** và có thể trở thành điểm bị lạm dụng. Không để bot gửi username ngẫu nhiên làm máy chủ thực hiện bcrypt không giới hạn.

## 12. Sai lầm thường gặp khi benchmark bcrypt

**“Cost 12 nghĩa là bcrypt mất 12 mili giây.”** Sai. Cost quyết định khối lượng công việc theo cấp số mũ; thời gian thực tế phải đo trên phần cứng.

**“Một lần verify mất 100 ms thì cứ 10 login/giây là tối đa.”** Không thể kết luận chỉ từ một phép đo. Số lõi, mức song song, CPU quota và hàng đợi đều ảnh hưởng thông lượng.

**“Chỉ đo hash khi đăng ký là đủ.”** Chưa đủ. Đăng nhập gọi verify nhiều hơn, cần đo cả đúng/sai mật khẩu và trường hợp rehash.

**“Verify sai sẽ nhanh hơn rất nhiều vì không tạo session.”** Sai với phần KDF: thư viện vẫn thực hiện công việc xác minh. Chi phí các bước khác có thể khác, cần đo riêng.

**“Thay salt hoặc tăng cost đã lưu làm mật khẩu yếu thành mạnh.”** Không. Salt chống dùng chung bảng tính trước và cost tăng giá một lần thử; mật khẩu quá phổ biến vẫn dễ được đoán đầu tiên.

**“72 ký tự là giới hạn bcrypt.”** Không chính xác. Đó là **72 byte** ở nhiều triển khai; UTF-8 có thể dùng nhiều byte cho một ký tự.

**“Thư viện mới chắc chắn tiếp tục cắt mật khẩu dài như thư viện cũ.”** Sai. Hành vi có thể chuyển sang từ chối; cần thử đường xử lý tương thích trước khi nâng cấp.

**“Đo p99 từ 10 lượt là đủ tin cậy.”** Sai. Phân vị đuôi cần mẫu lớn hơn và tải đại diện; một microbenchmark ngắn chỉ cho dấu hiệu ban đầu.

**“Tăng cấu hình là mọi hash cũ lập tức mạnh hơn.”** Sai. Cost nằm trong từng bản ghi, cần chiến lược rehash an toàn.

## 13. Checklist benchmark đưa vào thực tế

- [ ] Xác định mục tiêu bảo mật, SLO đăng nhập, lưu lượng cao điểm và ngân sách CPU/RAM trước khi đo.
- [ ] Ghi rõ phần cứng, container quota, runtime và phiên bản thư viện bcrypt.
- [ ] Chọn một dải cost thử hợp lý, không coi giá trị mẫu là tiêu chuẩn bắt buộc.
- [ ] Dùng mật khẩu thử không nhạy cảm, có độ dài UTF-8 hợp lệ cho thư viện.
- [ ] Đo `hashpw()`, `checkpw()` đúng, `checkpw()` sai và tình huống cần rehash.
- [ ] Warm-up, lặp nhiều lượt, báo p50/p95 cùng độ biến thiên; đo p99 từ tập dữ liệu đủ lớn.
- [ ] Thử toàn tuyến đăng nhập ở tải thường, burst và tải gần giới hạn, theo dõi queue/CPU.
- [ ] Kiểm tra giới hạn **72 byte** và hành vi cắt/từ chối trên đúng phiên bản bcrypt đang dùng.
- [ ] Áp dụng rate limit, giới hạn đồng thời và backpressure **trước** khi bcrypt tiêu tốn CPU lớn.
- [ ] Xác minh bằng hash đã lưu, không sinh salt mới khi kiểm tra mật khẩu cũ.
- [ ] Thiết kế rehash khi đăng nhập thành công, cập nhật có điều kiện và tránh hạ cost.
- [ ] Có quy trình chuyển bcrypt sang Argon2id nếu cần hỗ trợ passphrase dài và cải thiện khả năng chống dò ngoại tuyến.
- [ ] Không ghi mật khẩu thật, hash thật hoặc dữ liệu đăng nhập nhạy cảm vào báo cáo benchmark.

## 14. Câu hỏi tự kiểm tra

1. **Tăng bcrypt cost từ 11 lên 12 thường có xu hướng gì?** Khối lượng tính toán chính gần gấp đôi khi môi trường không đổi; thời gian thực tế phải đo.
2. **Vì sao phải đo cả xác minh mật khẩu sai?** Vì mọi phép verify vẫn tiêu tốn công KDF và có thể bị lợi dụng để gây quá tải.
3. **Tại sao số đo trên laptop chưa đủ chọn cost production?** Vì CPU quota, mức đồng thời, tải, runtime và hàng đợi khác nhau.
4. **bcrypt xử lý tối đa 72 ký tự hay 72 byte ở nhiều triển khai?** 72 **byte**; Unicode có thể chiếm nhiều byte mỗi ký tự.
5. **Khi xác minh hash cost 10 trong khi cấu hình mới là cost 12, dùng cost nào?** Thư viện lấy cost 10 từ hash cũ; sau xác minh thành công có thể tạo hash mới cost 12.
6. **Có thể nâng cost bằng cách sửa hai chữ số trong chuỗi hash không?** Không. Phải tính lại từ mật khẩu gốc đã được người dùng nhập và salt mới.
7. **Vì sao cần giới hạn tốc độ trước bcrypt?** Để tránh tiêu tốn CPU lớn cho hàng loạt yêu cầu vượt hạn mức.
8. **Một lần rehash có khiến mật khẩu từng bị lộ trở nên bí mật lại không?** Không. Nếu vẫn là cùng mật khẩu, phải thay hoặc thu hồi nó để vô hiệu hóa bí mật đã lộ.

**Ghi nhớ:** Benchmark bcrypt là đo **chi phí KDF và toàn bộ đăng nhập trong điều kiện thực**, không chỉ chọn một con số cost. Cần hiểu tăng cost gần theo lũy thừa 2, đo phân vị độ trễ và tải đồng thời, kiểm tra giới hạn 72 byte, bảo vệ tài nguyên trước request xấu và nâng cấp hash có kiểm soát.
