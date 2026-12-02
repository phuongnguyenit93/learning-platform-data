# Benchmark scrypt: đo chi phí CPU, bộ nhớ và độ trễ xác minh mật khẩu

> **Chương:** scrypt
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu bài học:** Biết thiết kế benchmark scrypt với các tham số **N, r, p**, đọc số đo thời gian và RAM, nhận ra ảnh hưởng của tải đồng thời, rồi chọn cấu hình phù hợp cho hệ thống xác thực. Bài cung cấp mã Python tự chạy thử; mọi con số về độ trễ cụ thể phải được đo trên môi trường triển khai thực tế.

## 1. Vì sao phải benchmark scrypt?

**scrypt** là hàm dẫn xuất khóa được thiết kế để tốn cả thời gian tính toán lẫn bộ nhớ (*memory-hard*). Trong password hashing, scrypt khiến mỗi lần thử đoán mật khẩu phải sử dụng một vùng RAM đáng kể, hạn chế phần nào lợi thế của phần cứng thực hiện nhiều phép thử song song. Tính chất này có ý nghĩa khi kẻ tấn công đã lấy được bản sao cơ sở dữ liệu chứa password hash và tiến hành **dò đoán ngoại tuyến**.

Tuy nhiên, dịch vụ xác thực hợp lệ cũng phải chạy scrypt mỗi khi người dùng đăng ký, đăng nhập, đổi hoặc đặt lại mật khẩu. Cấu hình quá nhẹ khiến việc dò đoán rẻ; cấu hình quá nặng có thể làm đăng nhập chậm, tiêu thụ quá nhiều RAM hoặc trở thành mục tiêu gây từ chối dịch vụ.

**Benchmark scrypt** là quá trình đo các tác động đó để trả lời những câu hỏi cụ thể:

1. Một lần tạo hash và một lần xác minh mất bao lâu ở cấu hình N, r, p đã chọn?
2. Một tác vụ cần bao nhiêu RAM và CPU? Số liệu đo thực tế có lệch nhiều so với ước lượng không?
3. Khi có 10, 20 hoặc 40 yêu cầu cùng đến, độ trễ p95/p99, hàng đợi và số lỗi thay đổi thế nào?
4. Bộ tham số nào đáp ứng mức an toàn được khuyến nghị mà vẫn chịu được lưu lượng đỉnh?
5. Nếu tăng cost trong tương lai, làm sao xác minh hash cũ và nâng cấp dần mà không cần lưu mật khẩu gốc?

Đo một lần trên laptop rồi ghi “scrypt chạy trong 100 ms” không phải kết quả có thể áp dụng chung. Phần cứng, cài đặt OpenSSL/thư viện, giới hạn container, mức cạnh tranh CPU/RAM và tải thực đều ảnh hưởng tới con số đó.

## 2. Đọc đúng ba tham số N, r và p

Trong scrypt, các tham số chính là:

| Tham số | Ý nghĩa | Tác động chính khi tăng |
| --- | --- | --- |
| **N** | Hệ số chi phí CPU/bộ nhớ (*cost parameter*), phải là lũy thừa của 2 lớn hơn 1. | Tăng lượng công việc và lượng bộ nhớ cần cho bước ROMix, thường là tham số tác động lớn nhất. |
| **r** | Kích thước khối (*block size parameter*). | Tăng kích thước vùng nhớ cùng lượng công việc; cần chọn hợp lệ theo ràng buộc thuật toán/thư viện. |
| **p** | Hệ số song song (*parallelization parameter*). | Tăng số công việc độc lập; tác động tới thời gian, thông lượng và khả năng chạy song song tùy triển khai. |

Ước lượng quan trọng thường dùng cho **vùng nhớ chính** của scrypt:

\[
M_{\mathrm{ROMix}} \approx 128 \times N \times r\ \text{byte}.
\]

Công thức này cho hình dung nhanh về bộ nhớ của bước memory-hard; **không phải cam kết về RSS đỉnh của tiến trình**. Thư viện còn có bộ nhớ phụ, buffer, stack, allocator và dữ liệu của ứng dụng. Tham số **p** có thể ảnh hưởng cách các tác vụ được tổ chức và vùng nhớ tạm; không được giả định RAM thực tế luôn đúng bằng công thức trên, cũng không được mặc định nhân toàn bộ bộ nhớ với p cho mọi triển khai.

Với **r = 8**, có bảng ước lượng:

| N | Vùng ROMix ước lượng | Nhận xét |
| ---: | ---: | --- |
| 2^14 = 16.384 | 16 MiB | Cấu hình nhỏ, hữu ích để khảo sát ban đầu; chưa chắc đủ bảo mật. |
| 2^15 = 32.768 | 32 MiB | Chi phí lớn hơn, cần xét giới hạn bộ nhớ của thư viện. |
| 2^16 = 65.536 | 64 MiB | Một phép hash đã cần vùng nhớ đáng kể. |
| 2^17 = 131.072 | 128 MiB | Cần dự trù RAM và độ trễ dưới tải đồng thời. |

Các hàng là **mức thử nghiệm minh họa**, không phải khẳng định tất cả đều đạt ngưỡng an toàn cho production. Cần đối chiếu khuyến nghị cập nhật của OWASP hoặc hồ sơ bảo mật tổ chức. **N, r, p là tham số của scrypt; không so trực tiếp N với time cost t của Argon2id, cost của bcrypt hay iterations của PBKDF2.**

### Ví dụ về công việc và bộ nhớ

Giữ r = 8, p = 1 rồi tăng N từ 2^14 lên 2^15: vùng ROMix ước lượng tăng từ 16 lên 32 MiB, đồng thời lượng tính toán thường tăng đáng kể. Nếu chỉ tăng p từ 1 lên 2 với N, r cố định, tổng công việc có thể tăng rõ nhưng **độ trễ không nhất thiết tăng đúng 2 lần**, bởi cách triển khai và số lõi CPU có thể khác nhau.

Nếu server chạy **20 phép scrypt đồng thời** tại N = 2^16, r = 8, riêng vùng ROMix ước lượng đã là:

~~~text
20 x 64 MiB = 1.280 MiB = 1,25 GiB.
~~~

Đây là mức tính cho vùng ROMix. Cần đo RSS thực tế và cộng ngân sách RAM cho runtime, cache, request và các dịch vụ cùng máy. Với p khác 1 hoặc thư viện khác, ngân sách thực phải được kiểm tra lại.

## 3. Phân biệt ba nhóm phép đo

Benchmark hữu ích cần đo cả **một yêu cầu** lẫn **nhiều yêu cầu đồng thời**:

| Nhóm | Cách đo | Kết quả cần ghi |
| --- | --- | --- |
| **Microbenchmark** | Chạy hàm scrypt nhiều lần với N, r, p cố định trong môi trường kiểm soát. | Thời gian mỗi lần dẫn xuất, median, min/max; số lần đo và phiên bản thư viện. |
| **Benchmark API thực tế** | Tạo tài khoản/đăng nhập qua endpoint với xác minh password hash. | Độ trễ end-to-end, độ trễ verify riêng, tỉ lệ lỗi, chờ kết nối DB, kiểm tra MFA và session. |
| **Load/concurrency benchmark** | Nhiều client gửi yêu cầu qua các mức RPS và độ đồng thời khác nhau. | p50/p95/p99, thông lượng, CPU, RSS/peak memory, độ dài hàng đợi, timeout và số yêu cầu từ chối. |

**Median** giúp xem thời gian điển hình, còn **p95/p99** phát hiện các lần chậm khi hệ thống bị tranh chấp tài nguyên. Chỉ vài lần đo không tạo được ước lượng p99 đáng tin. Đừng lấy số đo microbenchmark để suy trực tiếp độ trễ API vì trong API còn có xác thực bổ sung, truy vấn database, mã hóa truyền tải và thời gian xếp hàng.

### Kiểm soát điều kiện thử nghiệm

- Ghi rõ CPU và số lõi được cấp, dung lượng RAM, giới hạn container, hệ điều hành, thư viện scrypt/OpenSSL, phiên bản runtime và môi trường triển khai.
- Đo khi máy ít bị tác vụ khác chiếm tài nguyên, rồi lặp lại trong tải mục tiêu; thử cả trường hợp cạnh tranh CPU/RAM tương ứng production.
- Có bước khởi động thử để giảm nhiễu từ lần gọi đầu tiên; lặp đủ số vòng, giữ N, r, p ổn định trong một nhóm thử.
- Dùng mật khẩu **giả lập đủ dài**, salt ngẫu nhiên cho từng lần tạo hash; tuyệt đối không đo bằng mật khẩu của người dùng thật.
- Đặt giới hạn memory và concurrency có chủ đích trước khi tăng N, r, p, tránh làm cạn RAM trên môi trường thử nghiệm.
- Ghi lại **kết quả thực nghiệm kèm đơn vị**, không lấy giá trị benchmark của dịch vụ này làm tiêu chuẩn bắt buộc cho dịch vụ khác.

## 4. Thực hành: benchmark scrypt bằng Python chuẩn

Python cung cấp hàm **hashlib.scrypt**, thường dựa vào OpenSSL của môi trường cài đặt. Các tham số N, r, p tương ứng với n, r, p trong API. Tham số **maxmem** giới hạn bộ nhớ mà thư viện cho phép dùng; mặc định của môi trường/OpenSSL có thể không đáp ứng cấu hình N lớn, vì vậy ví dụ **chỉ định rõ maxmem**.

Đoạn mã sau chạy với Python có hỗ trợ hashlib.scrypt. Đây là **bài thực hành để người học tự chạy**, không phải các con số đo sẵn. Nó chỉ in tham số và thống kê thời gian.

~~~python
import hashlib
import hmac
import secrets
import statistics
import time

# Chỉ dùng dữ liệu giả lập, tuyệt đối không dùng mật khẩu thật.
TEST_PASSWORD = "MotPassphraseThuNghiemDuDai2026!".encode("utf-8")
REPEATS = 5
MAXMEM_BYTES = 256 * 1024 * 1024  # 256 MiB, giới hạn của lần thử.

# Tối đa khoảng 64 MiB vùng ROMix cho mỗi phép hash trong danh sách.
# Có thể bổ sung (2**17, 8, 1) sau khi kiểm tra ngân sách RAM.
CANDIDATES = [
    (2**14, 8, 1),
    (2**15, 8, 1),
    (2**15, 8, 2),
    (2**16, 8, 1),
]


def derive(password: bytes, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
        maxmem=MAXMEM_BYTES,
    )


def benchmark_one(n: int, r: int, p: int) -> None:
    estimated_romix_mib = (128 * n * r) / (1024 * 1024)
    # Khởi động thử một lần trước khi lấy số đo.
    derive(TEST_PASSWORD, secrets.token_bytes(16), n, r, p)

    create_ms = []
    verify_ms = []
    for _ in range(REPEATS):
        salt = secrets.token_bytes(16)

        start = time.perf_counter()
        stored_hash = derive(TEST_PASSWORD, salt, n, r, p)
        create_ms.append((time.perf_counter() - start) * 1000)

        start = time.perf_counter()
        candidate_hash = derive(TEST_PASSWORD, salt, n, r, p)
        verified = hmac.compare_digest(stored_hash, candidate_hash)
        verify_ms.append((time.perf_counter() - start) * 1000)
        assert verified

    print(
        f"N={n}, r={r}, p={p}, "
        f"ROMix≈{estimated_romix_mib:.0f} MiB, "
        f"create median={statistics.median(create_ms):.1f} ms, "
        f"verify median={statistics.median(verify_ms):.1f} ms, "
        f"verify max={max(verify_ms):.1f} ms"
    )


if __name__ == "__main__":
    for params in CANDIDATES:
        try:
            benchmark_one(*params)
        except (ValueError, MemoryError) as exc:
            # Cấu hình không được môi trường cho phép hoặc vượt tài nguyên.
            # Đây là dữ liệu quan trọng của bài benchmark.
            print(f"Skipped N/r/p={params}: {type(exc).__name__}")
~~~

### Đọc kết quả như thế nào?

Mỗi dòng in một bộ **N, r, p**, vùng ROMix ước lượng và median thời gian **tạo hash**/**verify** tính theo mili giây. Không có số đo mẫu cố định: hãy chạy trên máy thật và giữ nguyên cấu hình, môi trường khi so sánh.

Nếu tăng N lên gấp đôi và quan sát median tăng nhiều trong khi vùng ROMix tăng gấp đôi, đó là tác động hợp lý cần tiếp tục kiểm tra dưới tải đồng thời. Nếu tăng p mà median giảm hoặc thay đổi ít, có thể thư viện/phần cứng đang khai thác song song khác nhau; không suy ra rằng tăng p làm phép dò đoán rẻ hơn trong mọi trường hợp.

Khi xuất hiện **ValueError** về bộ nhớ hoặc tham số, đây không nhất thiết là lỗi của thuật toán: thư viện có thể đặt giới hạn maxmem, cấu hình không hợp lệ, hoặc môi trường không đủ tài nguyên. **Không xử lý lỗi bằng cách tắt mọi giới hạn và tăng N tùy ý**. Hãy xem lại ngân sách bộ nhớ và thư viện trước khi đo tiếp.

**Giới hạn của mã thực hành:** Chương trình đo wall-clock bằng perf_counter và không xuất ra peak RSS. Muốn đo bộ nhớ thực, dùng công cụ giám sát phù hợp của môi trường (chẳng hạn chỉ số peak memory của container/process hoặc profiler đã kiểm chứng). Chỉ số RSS ở mức tiến trình có thể không trả về ngay sau mỗi lượt vì allocator giữ lại vùng nhớ, nên cần diễn giải đúng cách.

## 5. Thiết kế benchmark có số đo đáng tin cậy

Các vòng chạy độc lập có thể bị nhiễu bởi cơ chế tăng/giảm xung CPU, scheduler, nền ảo hóa, garbage collector của ứng dụng khác hoặc quá trình cấp phát RAM. Một kế hoạch thực nghiệm tốt cần ghi **bộ tham số, môi trường, cách đo và mức tải** cùng lúc:

~~~text
Run ID:            thử nghiệm giả lập, không chứa bí mật
Algorithm:         scrypt
N, r, p:           32768, 8, 1
Derived-key size:  32 byte
Salt size:         16 byte ngẫu nhiên
Hash library:      Python hashlib.scrypt / phiên bản OpenSSL thực tế
CPU / RAM limit:   ghi đúng quota và bộ nhớ của máy/container thử
Warm-up:           1 lần hoặc nhiều hơn theo kế hoạch
Samples:           số lượng lần gọi đo được
Latency metrics:   median, p95, p99 nếu đủ mẫu
Concurrency:       1, 5, 10, 20... theo ngân sách tài nguyên
Resources:         peak RSS, CPU, queue depth, timeout
Observations:      tham số nào bị từ chối, lý do, giới hạn maxmem
~~~

Ví dụ để so sánh tác động **N**: cố định r = 8, p = 1 và chỉ đổi N. Để so sánh **p**: cố định N, r rồi đổi p. Tránh thay cả N, r và p cùng lúc khi đang muốn phân tích nguyên nhân của một thay đổi. Sau đó mới so các **bộ cấu hình** thực tế được cân nhắc triển khai.

Tại cấp API, một số thử nghiệm có ích là: người dùng tồn tại nhập đúng, nhập sai; tài khoản không tồn tại; nhiều lần đăng nhập cùng lúc; hệ thống đang rehash; lưu lượng tăng nhanh; mất kết nối database; và tình trạng hệ thống phải xử lý cả MFA hoặc logic tạo session. Các đường nhập sai và tài khoản không tồn tại phải có biện pháp chống lộ sự tồn tại tài khoản, nhưng benchmark không được gây quá tải ngoài môi trường được phép.

### Ước lượng ngân sách RAM theo concurrency

Gọi **C** là số phép scrypt thực sự chạy đồng thời và **M** là vùng ROMix ước lượng mỗi phép. Khi đó:

\[
M_{\text{ROMix, đồng thời}} \approx C \times 128 \times N \times r.
\]

Ví dụ với N = 2^16 và r = 8:

| Số phép chạy đồng thời C | Vùng ROMix tổng ước lượng |
| ---: | ---: |
| 1 | 64 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |

Đây là **ước lượng thành phần bộ nhớ của thuật toán**, không phải peak RSS tổng. Cùng cấu hình đó trên tiến trình web 2 GiB RAM có thể không chịu nổi 32 phép chạy song song, dù microbenchmark một phép vẫn thành công. Bộ giới hạn concurrency thường cần thấp hơn ngân sách tính sơ bộ để chừa dung lượng cho hệ điều hành và ứng dụng.

## 6. So sánh benchmark scrypt với Argon2id, bcrypt và PBKDF2

Điểm chung: mọi lựa chọn được dùng đúng cách đều cần **salt riêng**, tham số chi phí và API verify tương thích với bản ghi đã lưu. Điểm khác: mỗi thuật toán tiêu thụ tài nguyên theo cách riêng.

| Thuật toán | Tham số chi phí quan trọng | Đặc điểm tài nguyên | Lưu ý khi benchmark |
| --- | --- | --- | --- |
| **scrypt** | N, r, p | Memory-hard; RAM ROMix chính xấp xỉ 128 × N × r byte. | Đo cả wall-clock, bộ nhớ đỉnh và ảnh hưởng p/concurrency. |
| **Argon2id** | m, t, p | Memory-hard; m quy định bộ nhớ, t là số lượt xử lý. | So bằng độ trễ và RAM trên cùng hạ tầng, không so số t với N của scrypt. |
| **bcrypt** | cost/log rounds | Chủ yếu tăng công việc CPU theo thang gần lũy thừa; không memory-hard như scrypt. | Đo hiệu năng và chú ý giới hạn 72 byte ở nhiều triển khai. |
| **PBKDF2-HMAC** | Iteration count, PRF | Chủ yếu dựa vào CPU, thường không memory-hard. | Số vòng lặp lớn không tự chứng minh chống dò đoán trên GPU tốt hơn scrypt. |

**Không kết luận thuật toán A an toàn hơn B chỉ vì cần nhiều mili giây hơn trên một máy.** Mối đe dọa là tấn công ngoại tuyến, nơi kẻ xấu có thể dùng phần cứng và tối ưu khác hẳn máy chủ ứng dụng. Phải đặt kết quả benchmark trong bối cảnh hướng dẫn mật mã hiện hành, chi phí phần cứng tấn công, giới hạn tài nguyên và khả năng vận hành.

Đối với hệ thống mới, Argon2id thường là ưu tiên nếu được hỗ trợ tốt; scrypt là lựa chọn memory-hard có giá trị khi Argon2id chưa sẵn có. PBKDF2 có thể phù hợp khi cần triển khai theo yêu cầu tuân thủ nhất định. Việc chọn thuật toán phải phản ánh yêu cầu cụ thể của hệ thống và tiêu chuẩn áp dụng, không dựa vào một bộ tham số sao chép máy móc.

## 7. Từ benchmark đến cấu hình production

Sau khi có dữ liệu thử nghiệm, quy trình chọn cấu hình cần xem **độ an toàn trước rồi đến khả năng vận hành**, với các tiêu chí đã được xác định trước:

1. **Xác lập mức khởi điểm an toàn:** tham chiếu khuyến nghị scrypt hiện hành của OWASP, RFC 7914 và tài liệu thư viện. Những bộ N nhỏ trong ví dụ học tập có thể **thấp hơn chính sách production**.
2. **Chọn một số bộ N, r, p hợp lệ:** bắt đầu từ mức khuyến nghị; benchmark ở môi trường thực tế, không chỉ trên máy cá nhân.
3. **Ghi độ trễ API và tài nguyên:** đánh giá khi chỉ có một request và khi có tải đỉnh; đặt ngân sách RAM cho mỗi tác vụ scrypt.
4. **Thiết lập giới hạn vận hành:** rate limit, giới hạn số phép hash đồng thời, số yêu cầu chờ và hạn mức kích thước input; giám sát khi quá tải.
5. **Chọn cấu hình đạt yêu cầu:** nếu bộ tham số an toàn vượt tài nguyên hiện tại, cần điều chỉnh năng lực triển khai hoặc kiến trúc hàng đợi và giới hạn tải thay vì tự ý chọn cấu hình yếu.
6. **Lập kế hoạch nâng tham số:** theo dõi thay đổi phần cứng/tấn công, version/hash metadata và cơ chế rehash sau đăng nhập thành công.

Không có **một mục tiêu độ trễ** phù hợp cho mọi tổ chức. Chẳng hạn yêu cầu phản hồi của hệ thống hướng người dùng có thể khác cổng quản trị ít lưu lượng, và tài nguyên của một instance với 2 GiB RAM khác rất xa cụm máy có khả năng mở rộng. Hãy chọn mục tiêu latency/throughput cụ thể trong kế hoạch vận hành rồi đo mức đáp ứng.

### Phòng chống quá tải từ yêu cầu đăng nhập

Hash chậm là chủ đích để chống dò đoán ngoại tuyến, nhưng endpoint đăng nhập cũng có thể bị dùng để **đốt CPU/RAM**. Cần kiểm soát cả lưu lượng đầu vào và số tác vụ được chạy:

~~~mermaid
flowchart TD
    A["Yêu cầu login qua HTTPS"] --> B["Kiểm tra kích thước input và rate limit"]
    B --> C{"Có ngân sách cho một tác vụ scrypt?"}
    C -- "Không" --> D["Xếp hàng có giới hạn hoặc từ chối có kiểm soát"]
    C -- "Có" --> E["Lấy bản ghi hash, salt và tham số đã lưu"]
    E --> F["Verify mật khẩu bằng scrypt"]
    F --> G{"Xác minh thành công?"}
    G -- "Không" --> H["Thông báo lỗi chung; ghi metric an toàn"]
    G -- "Có" --> I["Kiểm tra MFA, chính sách và phiên"]
    I --> J["Nâng hash khi cần và đủ điều kiện"]
~~~

Rate limiting giúp hạn chế dò đoán **trực tuyến** qua API, nhưng không tác động tới kẻ đang kiểm tra hash **ngoại tuyến** từ bản sao database. Salt, tham số scrypt và chất lượng mật khẩu vẫn cần được bảo vệ bằng chính sách phù hợp.

## 8. Lưu cấu hình cùng hash và nâng cấp sau benchmark

Một lỗi thường gặp là chạy benchmark để chọn N, r, p mới, rồi **đổi giá trị cấu hình toàn cục và kỳ vọng mọi hash cũ vẫn xác minh bằng giá trị mới**. Mỗi bản ghi phải được xác minh theo **đúng tham số và salt dùng để tạo bản ghi đó**.

Ví dụ định dạng minh họa do ứng dụng tự thiết kế, không phải chuẩn mặc định của hashlib.scrypt:

~~~text
algorithm = scrypt
version   = 1
N         = 32768
r         = 8
p         = 1
salt      = <16 byte ngẫu nhiên, mã hóa lưu trữ>
digest    = <32 byte kết quả, mã hóa lưu trữ>
~~~

Lưu metadata và kết quả cùng nhau, xác định định dạng có phiên bản và giới hạn các giá trị được phép nạp. **Không** lấy N/r/p tùy ý do client gửi hoặc từ bản ghi không tin cậy để khiến server cấp phát bộ nhớ khổng lồ. Khi verify, cần kiểm tra thuật toán, phiên bản và hạn mức tài nguyên cho các hash cũ được phép hỗ trợ.

Ví dụ cách kiểm tra mật khẩu ứng viên từ dữ liệu đã lưu:

~~~python
import hashlib
import hmac


def verify_scrypt(
    candidate_password: str,
    stored_salt: bytes,
    stored_digest: bytes,
    stored_n: int,
    stored_r: int,
    stored_p: int,
) -> bool:
    # Các tham số phải do server xác nhận là hợp lệ, trong giới hạn
    # tài nguyên cho phép, trước khi gọi hàm này.
    calculated = hashlib.scrypt(
        candidate_password.encode("utf-8"),
        salt=stored_salt,
        n=stored_n,
        r=stored_r,
        p=stored_p,
        dklen=len(stored_digest),
        maxmem=256 * 1024 * 1024,
    )
    return hmac.compare_digest(calculated, stored_digest)
~~~

Đây là **ví dụ riêng bước verify**; mã production cần giới hạn độ dài digest, salt, tham số, kiểm tra lỗi thư viện và nhất quán quy tắc Unicode/encoding trước khi gọi. Có thể dùng một thư viện password hashing cấp cao với định dạng lưu trữ chuẩn để giảm lỗi tự đóng gói.

Khi tăng N/r/p:

- **Đăng ký hoặc đặt lại mật khẩu:** dùng bộ tham số hiện hành và salt ngẫu nhiên mới.
- **Đăng nhập với hash cũ:** verify theo thông số trong bản ghi; nếu thành công, tùy chính sách có thể hash lại **mật khẩu người dùng vừa nhập** theo tham số mới, salt mới.
- **Cập nhật database:** dùng cập nhật có điều kiện so với hash/phiên bản cũ để tránh ghi đè thao tác đổi mật khẩu đồng thời.
- **Tài khoản lâu không đăng nhập:** giữ verifier cũ có thời hạn hoặc chuyển sang luồng đặt lại mật khẩu; không thể chuyển hash cũ sang tham số mới nếu thiếu mật khẩu gốc.

Khi chuyển từ bcrypt/PBKDF2 sang scrypt hoặc từ scrypt sang Argon2id, nguyên tắc vẫn vậy: chỉ rehash từ mật khẩu **đã xác minh hợp lệ**; không hash lại chuỗi hash cũ rồi xem đó là mật khẩu gốc.

## 9. Các sai lầm phổ biến khi benchmark scrypt

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ đo một lượt hash trên laptop. | Không đại diện cho độ trễ và khả năng chịu tải production. | Chạy nhiều lần trên môi trường mục tiêu, xem median và phân phối độ trễ. |
| Coi N là số lần lặp như PBKDF2. | N còn quyết định vùng nhớ ROMix; cách vận hành khác iteration count. | Đọc N cùng r/p và ước lượng 128 × N × r byte. |
| Cứ nhân p với toàn bộ RAM ước lượng hoặc bỏ qua p hoàn toàn. | Tùy triển khai, p ảnh hưởng tổ chức công việc và vùng nhớ tạm. | Đo peak memory và CPU thực tế cho từng tổ hợp. |
| Chọn cấu hình nhanh nhất là cấu hình tốt nhất. | Scrypt cần đủ tốn tài nguyên để cản dò đoán ngoại tuyến. | Chọn từ hướng dẫn an toàn, benchmark để kiểm tra khả năng vận hành. |
| Bỏ qua maxmem và lỗi cấp phát. | Cấu hình có thể bị OpenSSL từ chối hoặc làm cạn RAM. | Đặt giới hạn rõ, đo nguồn lực thực, xử lý lỗi có kiểm soát. |
| Xem median như p99. | Số đo điển hình không phản ánh đỉnh tải và queueing. | Thu thập đủ mẫu, thử concurrency và theo dõi p95/p99. |
| Dùng cùng salt cố định trong hệ thống vì benchmark cho kết quả ổn định. | Salt phải ngẫu nhiên, riêng cho mỗi lần tạo hash. | Dùng salt mới và giữ nguyên salt đã lưu khi verify. |
| Chỉ tăng cost rồi không có cơ chế rehash. | Hash cũ không tự nâng tham số. | Lưu metadata, verify theo cost cũ và nâng hash khi có mật khẩu hợp lệ. |
| Dùng SHA-256 cho login vì scrypt quá chậm. | SHA-256 đơn thuần rất nhanh cho tấn công ngoại tuyến. | Kiểm soát tải, chọn nguồn lực đủ và duy trì password hashing chuyên dụng. |
| Ghi password, salt bí mật giả định hoặc hash vào log benchmark. | Có nguy cơ lộ dữ liệu xác thực và tạo đường tấn công mới. | Chỉ log tham số, thống kê và mã lỗi; không log password/hash/pepper. |

## 10. Bài tập tình huống: chọn N/r/p cho API đăng nhập

Một dịch vụ thử bốn cấu hình: (2^14, 8, 1), (2^15, 8, 1), (2^15, 8, 2), (2^16, 8, 1). Dịch vụ có một giới hạn RAM cố định cho tiến trình đăng nhập và có thể nhận nhiều request login cùng lúc.

**Cách tiếp cận:** Đầu tiên, xác định bộ tham số nào phù hợp với khuyến nghị bảo mật hiện hành; nếu cả bốn đều thấp hơn yêu cầu thì **mở rộng dải thử**, không chọn một cấu hình yếu chỉ vì nó nhanh. Sau đó đo median, p95/p99, peak RSS, throughput và lỗi khi tải tăng. Tính ngân sách gần đúng từ 128 × N × r rồi giới hạn số phép hash chạy song song dưới mức thực tế mà tiến trình chịu được.

Giả sử trong bài toán minh họa N = 2^16, r = 8: vùng ROMix một phép khoảng 64 MiB. Nếu ngân sách thực tế dành riêng cho hashing chỉ là 512 MiB, **8 phép đồng thời đã chiếm toàn bộ ngân sách ROMix ước tính**, chưa tính overhead; vì vậy không thể đặt giới hạn concurrency là 8 chỉ dựa trên phép chia đơn giản. Cần chọn giới hạn nhỏ hơn, đo bộ nhớ đỉnh, đồng thời cân nhắc scale out hoặc hàng đợi có hạn.

Tăng p có thể tăng tổng công việc mà không tăng N; vậy phải thử cùng tải thực tế để biết có lợi hay gây giảm thông lượng. Giá trị “ms tốt nhất” của một tác vụ chưa đủ để quyết định.

### Checklist trước khi chốt benchmark

1. Đã dùng **scrypt được triển khai bởi thư viện đáng tin cậy**, không tự viết ROMix hoặc dùng SHA-256 đơn thuần thay thế.
2. Đã nêu rõ N, r, p, kích thước salt/digest, maxmem, CPU, RAM và phiên bản runtime.
3. Đã phân biệt **ước lượng ROMix 128 × N × r** với RAM thực tế của process.
4. Đã đo nhiều mẫu, warm-up và kiểm tra API dưới tải đồng thời; không suy p99 từ 5 mẫu.
5. Đã đối chiếu cấu hình đích với tiêu chuẩn bảo mật hiện hành và phân tích rủi ro dò đoán ngoại tuyến.
6. Đã có rate limiting, giới hạn hash concurrency, kích thước đầu vào và cơ chế xử lý quá tải.
7. Đã lưu salt/thuật toán/tham số cùng hash và chuẩn bị nâng cấp hash theo lần đăng nhập hợp lệ.
8. Đã loại mật khẩu thực, pepper, hash và dữ liệu cá nhân khỏi log, báo cáo benchmark.

**Ghi nhớ:** Benchmark scrypt phải chứng minh được hai điều cùng lúc: cấu hình có **chi phí CPU/bộ nhớ đủ lớn** để làm khó dò đoán mật khẩu ngoại tuyến, và dịch vụ có **ngân sách tài nguyên cùng giới hạn tải** để xác minh đăng nhập hợp lệ. N, r, p chỉ có ý nghĩa khi đi cùng phép đo trên hạ tầng thật, salt riêng, cơ chế nâng cấp hash và bảo vệ toàn bộ luồng đăng nhập.

**Tài liệu tham khảo:** [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Python hashlib.scrypt](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Tham khảo tài liệu đúng phiên bản runtime và thư viện trước khi quyết định tham số production.
