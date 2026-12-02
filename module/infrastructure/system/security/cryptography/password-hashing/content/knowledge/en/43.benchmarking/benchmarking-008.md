# Quyết định tham số: chọn work factor cho password KDF bằng benchmark có kiểm soát

## 1. Vì sao phải benchmark trước khi chốt tham số?

Một nền tảng học tập đang chuyển các tài khoản mới sang Argon2id. Nhóm bảo mật muốn tăng memory cost để chống dò đoán ngoại tuyến; nhóm vận hành lo login chậm và container hết RAM khi hàng nghìn học viên đăng nhập đầu giờ. Nếu chọn tham số chỉ dựa trên một máy developer hoặc sao chép cấu hình của một công ty khác, kết quả có thể không phù hợp với phần cứng, runtime và lưu lượng thật.

Password KDF được thiết kế để mỗi lần thử password tốn tài nguyên. Vì vậy, tham số ảnh hưởng đồng thời tới:

- Chi phí attacker phải trả khi lấy được database và dò password ngoại tuyến.
- Thời gian xác minh password hợp lệ và không hợp lệ.
- CPU, RAM, thread scheduling và throughput của login service.
- Khả năng chịu login burst, autoscaling và sự cố dependency.
- Chi phí nâng cấp hash lịch sử trong nhiều năm vận hành.

Bài **“Quyết định tham số”** thuộc chương **Benchmark** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mô-đun tập trung vào lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, đồng thời giúp phân biệt password hashing với mã hóa thông thường.

Sau bài này, bạn có thể:

1. Phân biệt các tham số của Argon2id, bcrypt, scrypt và PBKDF2.
2. Thiết lập mục tiêu bảo mật và ngân sách latency/CPU/RAM trước khi benchmark.
3. Đo thời gian hash/verify ở tải đơn và tải đồng thời trên phần cứng mục tiêu.
4. Chọn profile có headroom cho peak traffic thay vì tối ưu một phép đo đơn lẻ.
5. Quản lý profile, phiên bản thư viện và input policy để các node xác minh nhất quán.
6. Lập kế hoạch rollout, rehash và rollback khi thay đổi tham số.

**Nguyên tắc:** chọn tham số từ yêu cầu bảo mật và benchmark trên môi trường gần production; ghi lại bằng chứng và giới hạn an toàn. Không hạ work factor tùy tiện khi hệ thống chậm.

## 2. Trước hết, xác định điều cần tối ưu

Không có một con số cost duy nhất phù hợp với mọi ứng dụng. Quyết định tham số là bài toán có ràng buộc:

| Mục tiêu | Câu hỏi cần trả lời |
| --- | --- |
| Chống dò đoán ngoại tuyến | Attacker có thể thử bao nhiêu candidate trong ngân sách phần cứng và thời gian giả định? |
| UX đăng nhập | p95/p99 của verify có nằm trong SLO không? |
| Availability | CPU/RAM còn đủ headroom khi login burst không? |
| Fairness | Một nguồn request có thể chiếm hết KDF slots không? |
| Portability | Mọi node, region và phiên bản app có verify được profile đang ghi không? |
| Migration | Hash cũ có được verify trong thời gian chuyển đổi không? |
| Compliance | Có yêu cầu thuật toán/crypto module đã được phê duyệt hoặc FIPS không? |
| Vận hành | Có thể đo, cảnh báo, rollback và nâng cấp profile an toàn không? |

### 2.1. Tách security floor và performance budget

**Security floor** là mức tham số tối thiểu được policy chấp nhận dựa trên threat model, tiêu chuẩn và thuật toán. **Performance budget** là mức tài nguyên/latency mà dịch vụ có thể dành cho xác minh trong điều kiện tải dự kiến.

Nếu profile đạt UX nhưng thấp hơn security floor, không được coi đó là lựa chọn hợp lệ. Cần thay đổi hạ tầng, kiến trúc admission control hoặc quy trình xác thực. Nếu profile đạt security floor nhưng làm p99 vượt SLO, cần tối ưu capacity hoặc điều tiết tải; không tự động giảm cost.

### 2.2. Xác định threat model

Trước benchmark, ghi rõ:

- Dữ liệu cần bảo vệ: password verifier, salt, metadata và backup.
- Attacker có thể lấy database dump hay cả application secrets?
- Pepper có được dùng và lưu ở đâu?
- Mật khẩu có thể yếu, phổ biến hoặc bị tái sử dụng đến mức nào?
- Kịch bản dò ngoại tuyến cần chống là gì?
- Hệ thống có nhiều region, thiết bị yếu, serverless hoặc container memory limit thấp không?
- Có requirement về FIPS/validated cryptographic module hay không?

KDF làm tăng chi phí đoán password, nhưng không biến password yếu thành bí mật mạnh. MFA, password policy hợp lý, rate limiting, breach response và bảo vệ database vẫn cần thiết.

## 3. Bốn họ thuật toán và tham số chi phối chi phí

| Thuật toán | Tham số chính | Tài nguyên nổi bật | Cách tăng chi phí |
| --- | --- | --- | --- |
| **Argon2id** | memory `m`, time `t`, parallelism `p` | RAM và CPU | Tăng memory/time theo profile |
| **bcrypt** | cost/work factor | CPU | Mỗi bước cost tăng gần gấp đôi công việc |
| **scrypt** | `N`, `r`, `p` | RAM và CPU | Tăng memory/work qua `N`, `r`, `p` |
| **PBKDF2** | PRF, iterations, output length | CPU | Tăng iterations |

Không so sánh trực tiếp `cost=12` của bcrypt với `iterations=600000` của PBKDF2 hoặc `m=65536` của Argon2id. Mỗi thuật toán có cấu trúc tính toán và hành vi phần cứng khác nhau.

### 3.1. Argon2id

Argon2id là lựa chọn ưu tiên phổ biến cho password hashing mới khi thư viện triển khai an toàn và môi trường hỗ trợ. Nó kết hợp cách truy cập bộ nhớ của Argon2i và Argon2d, nhằm cân bằng khả năng chống side-channel và chống tấn công song song.

Các tham số:

- `m`: lượng bộ nhớ tính bằng KiB trong định dạng API/PHC thường gặp.
- `t`: số passes/time cost.
- `p`: số lanes/parallelism.
- `salt`: salt riêng cho từng password.
- `hash_len`: độ dài output.

Ví dụ một profile:

~~~text
algorithm = Argon2id
version = 19
m = 65536 KiB
t = 3
p = 1
salt_length = 16 bytes
output_length = 32 bytes
~~~

Đây là profile minh họa để benchmark, **không phải cấu hình mặc định cho mọi server**. `m=65536 KiB` tương đương 64 MiB bộ nhớ danh nghĩa cho một phép tính; peak RSS thực tế còn phụ thuộc implementation, allocator và concurrency.

#### Cách quyết định `m`, `t`, `p`

1. Bắt đầu từ security floor theo tiêu chuẩn/policy đang áp dụng.
2. Benchmark memory cost ở các mức tăng dần trong giới hạn RAM thực tế.
3. Với mỗi memory level, đo thời gian ở các time cost khác nhau.
4. Thử parallelism trên đúng CPU quota và số core được cấp; không giả định tăng `p` luôn làm verify nhanh hơn.
5. Chọn profile đáp ứng security floor, latency SLO và concurrency headroom.

Tăng `m` làm tăng memory demand của mỗi operation; tăng `t` làm tăng công việc tính toán; `p` ảnh hưởng lanes/parallelism và có thể thay đổi CPU scheduling. Cần đo peak memory và latency dưới concurrency, không chỉ đo thời gian một phép verify.

### 3.2. bcrypt

bcrypt là thuật toán lâu đời, được hỗ trợ rộng và thường gặp trong hệ thống legacy. Tham số cost là số mũ; tăng cost thêm 1 thường làm công việc tăng xấp xỉ gấp đôi.

~~~text
bcrypt cost 10 -> đơn vị công việc tương đối 2^10
bcrypt cost 11 -> khoảng gấp 2 cost 10
bcrypt cost 12 -> khoảng gấp 4 cost 10
~~~

Các con số trên biểu diễn quan hệ tương đối, không phải thời gian mili giây. Thời gian thực tế phụ thuộc implementation, CPU và runtime.

Điểm cần kiểm tra:

- Prefix/variant có được thư viện hỗ trợ không.
- Cost có nằm trong allowlist và resource bounds không.
- Input limit thường được nhắc đến là **72 byte**, không phải 72 ký tự; hành vi khi vượt giới hạn có thể khác giữa các thư viện/phiên bản (từ chối hoặc cắt).
- Unicode, encoding và input policy cũ có được giữ đúng khi verify không.
- bcrypt có memory hardness thấp hơn Argon2id/scrypt; không nên chọn chỉ vì benchmark CPU dễ đạt SLO.

Với hệ thống mới, ưu tiên đánh giá Argon2id. bcrypt thường được giữ để tương thích dữ liệu lịch sử hoặc khi có lý do nền tảng cụ thể.

### 3.3. scrypt

scrypt được thiết kế để tăng chi phí bộ nhớ và CPU. Các tham số:

- `N`: cost parameter, thường là lũy thừa của 2.
- `r`: block size parameter.
- `p`: parallelization parameter.
- `salt`: salt riêng cho mỗi password.
- `dkLen`: độ dài output.

Ước lượng bộ nhớ cho ROMix thường được biểu diễn gần đúng:

~~~text
memory_bytes ≈ 128 * N * r
~~~

Đây là ước lượng cho phần bộ nhớ chính của một phép tính; implementation, `p`, workspace và allocator có thể làm peak RSS khác đi. Không dùng công thức này thay số đo trên thư viện thật.

Ví dụ:

~~~text
N = 2^17
r = 8
p = 1
salt_length = 16 bytes
dkLen = 32 bytes
~~~

Profile này chỉ là một ứng viên benchmark. Tăng `N` thường làm memory/work tăng mạnh; `r` ảnh hưởng block size và memory; `p` ảnh hưởng parallel work. Kiểm tra overflow, parameter validation và memory bounds trước khi gọi KDF.

### 3.4. PBKDF2

PBKDF2 dùng pseudorandom function (PRF), salt và số iterations. Một cấu hình thường gặp là PBKDF2-HMAC-SHA-256.

~~~text
algorithm = PBKDF2-HMAC-SHA-256
iterations = 600000
salt_length = 16 bytes
dkLen = 32 bytes
~~~

Đây là một mốc tham khảo minh họa từng được OWASP công bố, không phải tuyên bố rằng con số này luôn là mức hiện hành hoặc phù hợp cho mọi môi trường. Kiểm tra guidance hiện tại, yêu cầu compliance và benchmark trên phần cứng đích trước khi phê duyệt.

Chi phí PBKDF2 tăng gần tuyến tính theo iterations. Nó chủ yếu dùng CPU và không có memory hardness tương đương Argon2id/scrypt. PBKDF2 có thể phù hợp khi cần một PRF/cryptographic module được phê duyệt hoặc vì yêu cầu nền tảng, nhưng phải xác định đúng PRF và iterations.

## 4. Salt, pepper và output length có phải tham số benchmark?

Không phải mọi field trong verifier đều là nút điều chỉnh work factor. Một số field là yêu cầu về bảo mật và tính tương thích.

### 4.1. Salt

- Salt phải ngẫu nhiên, riêng cho từng password hash.
- Dùng salt API do thư viện KDF cung cấp; không tự tái sử dụng một salt toàn hệ thống.
- Salt được lưu cùng verifier/metadata; nó không phải secret.
- Khi rehash, tạo salt mới.
- Độ dài salt phải đáp ứng khuyến nghị của thuật toán/thư viện và policy; 16 byte là mốc phổ biến cho profile hiện đại.

Salt không làm một phép KDF đắt hơn đáng kể theo cách work factor làm; nó ngăn precomputation và đảm bảo cùng password không tạo cùng verifier khi salt khác nhau.

### 4.2. Pepper

Pepper là secret bổ sung được giữ ngoài database, thường qua KMS/HSM/secret manager. Pepper không thay salt và không nên được đưa vào benchmark như một phần cost của KDF mà không phân biệt hai phép đo:

- **KDF-only benchmark:** đo hàm hash/verify.
- **End-to-end auth benchmark:** tính cả KMS/secret lookup/cache, network và policy.

Không in pepper hoặc key material trong benchmark output. Nếu benchmark end-to-end, dùng key test riêng và quyền truy cập giới hạn.

### 4.3. Output length

Output length cần theo khuyến nghị của KDF và thư viện. Tăng digest length không phải cách thay thế cho memory/time cost. Đừng kéo dài output một cách tùy tiện để làm benchmark chậm hơn; có thể tạo chi phí mà không đem lại lợi ích tương ứng.

## 5. Baseline tiêu chuẩn là điểm bắt đầu, không phải kết quả benchmark

Các hướng dẫn công khai cung cấp floor hoặc profile tham khảo. Chúng giúp loại bỏ cấu hình quá yếu, nhưng không đo được phần cứng và SLO của hệ thống cụ thể.

| Thuật toán | Mốc tham khảo thường gặp | Cách sử dụng trong quyết định |
| --- | --- | --- |
| Argon2id | OWASP từng nêu tối thiểu 19 MiB, `t=2`, `p=1`; RFC 9106 đưa ra profile khuyến nghị 2 GiB/`t=1`/`p=4` và profile giới hạn bộ nhớ 64 MiB/`t=3`/`p=4` | Dùng làm điểm tham chiếu, đối chiếu guidance hiện hành và khả năng server |
| scrypt | OWASP từng nêu `N=2^17`, `r=8`, `p=1` như cấu hình tham khảo | Đo memory và latency theo implementation |
| bcrypt | Cost tối thiểu/tham khảo thường bắt đầu từ 10 trong guidance cũ; thực tế cần đo và xem policy hiện hành | Thường phục vụ compatibility; cost tăng gần gấp đôi mỗi bước |
| PBKDF2-HMAC-SHA-256 | OWASP từng nêu 600.000 iterations trong guidance tham khảo | Xác nhận requirement compliance và benchmark CPU |

**Các con số trên không thay thế việc kiểm tra tài liệu mới nhất.** Guidance có thể thay đổi theo tiến bộ phần cứng và khuyến nghị bảo mật. Trước khi đưa vào production, ghi rõ tài liệu/phiên bản policy đã dùng, ngày phê duyệt và người chịu trách nhiệm.

## 6. Đặt ngân sách latency và capacity trước khi chạy benchmark

Đừng bắt đầu bằng câu hỏi “hash nhanh nhất là bao nhiêu?”. Hãy đặt giới hạn dịch vụ:

- Login p95/p99 cho phép bao nhiêu?
- Một instance có bao nhiêu vCPU và memory limit?
- Baseline RSS của ứng dụng là bao nhiêu?
- Bao nhiêu request đăng nhập có thể đồng thời?
- Tỷ lệ tài khoản legacy cần verify/rehash là bao nhiêu?
- KMS, database, MFA provider và session store có quota nào?
- Hệ thống cần chịu burst trong bao lâu?

### 6.1. Ngân sách RAM

Ước lượng ban đầu:

~~~text
RAM_for_KDF = memory_limit - baseline_RSS - safety_reserve
C_RAM = floor(RAM_for_KDF / measured_peak_KDF_memory)
~~~

`measured_peak_KDF_memory` phải được đo bằng process/container riêng với đúng thư viện. Không chỉ dùng `memory_cost` danh nghĩa của Argon2id hoặc công thức lý thuyết của scrypt.

Ví dụ giả định:

| Đại lượng | Giá trị |
| --- | ---: |
| Container memory limit | 4 GiB |
| Baseline RSS | 1,5 GiB |
| Safety reserve | 0,5 GiB |
| Peak RSS tăng thêm mỗi KDF | 80 MiB |
| RAM còn dành cho KDF | 2 GiB |

Ước lượng thô là 2.048 / 80 = 25 phép tính đồng thời. Không nên đặt semaphore bằng đúng 25 ngay; cần headroom cho allocator, burst, runtime, native thread và các tác vụ khác. Thử một giới hạn thấp hơn trong staging, đo lại peak RSS/p99 rồi mới tăng dần.

### 6.2. Ngân sách CPU

Đo CPU time và wall-clock time riêng nếu công cụ cho phép:

- Wall-clock time phản ánh trải nghiệm request.
- CPU time cho biết lượng compute thực tế.
- CPU throttling phản ánh container đã vượt quota.
- Thread contention/parallelism có thể làm nhiều phép tính cùng lúc chậm hơn dự kiến.

Nếu CPU quota thấp, Argon2id `p` cao hoặc nhiều bcrypt/PBKDF2 tasks có thể làm tail latency tăng. Tăng parallelism không đồng nghĩa tăng throughput khi CPU đã bão hòa.

### 6.3. Little's Law và throughput

Quan hệ gần đúng trong hệ thống ổn định:

~~~text
L = lambda * W

L      = số request trung bình đang xử lý
lambda = throughput (request/giây)
W      = thời gian xử lý trung bình (giây)
~~~

Nếu một service chạy 8 KDF slots và thời gian verify trung bình 0,25 giây, throughput KDF lý thuyết là 8 / 0,25 = 32 phép/giây. Đây chưa phải capacity production: DB, KMS, queue, rehash, MFA, session, GC và tail latency đều làm thay đổi kết quả.

### 6.4. Capacity của toàn cụm

Nếu có 10 instances, mỗi instance chạy tối đa 8 KDF, tổng số phép tính lý thuyết có thể lên 80. Autoscaler tăng replicas sẽ tự tăng tổng concurrency nếu không có global admission budget. Vì thế cần cả:

- Per-instance cap để không OOM từng node.
- Global cap để giữ tổng tải trong năng lực DB/KMS và service.
- Rate limit theo nguồn/định danh/tenant.
- Bounded queue và load shedding.

Không lấy tổng semaphore của mọi pod làm capacity mặc định nếu database hoặc KMS không thể theo kịp.

## 7. Thiết kế benchmark có thể lặp lại

Benchmark chỉ có ý nghĩa khi điều kiện đo được ghi lại và so sánh công bằng.

### 7.1. Ghi lại môi trường

Mỗi lần benchmark nên lưu:

| Nhóm | Metadata |
| --- | --- |
| Hardware | CPU model/generation, core count, RAM, NUMA topology nếu có |
| Runtime | OS/kernel, container runtime, language/runtime version |
| Limits | CPU quota, memory limit, cgroup settings, process limits |
| Library | Tên thư viện, version, build flags, native provider |
| KDF | Algorithm, variant, toàn bộ cost parameters |
| Input policy | Encoding, normalization version, byte length bucket |
| Workload | Hash/verify, correct/wrong candidate, concurrency, arrival pattern |
| Measurement | Warm-up count, sample count, duration, benchmark tool version |
| Dependencies | DB/KMS/secret cache/MFA có nằm trong phép đo hay không |
| Result | p50/p95/p99, throughput, CPU, RSS, throttling, errors |

Nếu đổi CPU generation, container quota, native library hoặc runtime, kết quả cũ có thể không còn đại diện.

### 7.2. Hash và verify là hai phép đo riêng

- **Hash benchmark:** tạo verifier mới, bao gồm random salt generation theo API.
- **Verify benchmark:** kiểm tra password ứng viên với verifier đã tạo trước.
- **Negative verify:** kiểm tra password sai và xác nhận thư viện trả mismatch đúng cách.
- **End-to-end login:** bao gồm account lookup, KMS/pepper, KDF, state check, MFA và session theo kịch bản.

Không tạo verifier trong mỗi lần verify benchmark vì sẽ đo nhầm hai phép tính. Không chỉ benchmark hash creation rồi suy ra verify latency.

### 7.3. Dùng input tổng hợp

- Tạo password synthetic đủ đại diện cho ASCII và Unicode theo input policy.
- Có các độ dài byte ngắn, trung bình và biên được hỗ trợ.
- Không dùng password production hoặc dữ liệu lấy từ người dùng.
- Không ghi password/verifier vào stdout, report, APM hoặc artifact CI.
- Dùng cùng một tập fixture synthetic khi so sánh các profile.

Nếu hệ thống chuẩn hóa Unicode, benchmark và test phải dùng đúng version input policy. Không thay đổi normalization giữa lúc tạo và verify.

### 7.4. Warm-up và lặp mẫu

1. Chạy warm-up để thư viện, allocator và runtime ổn định.
2. Thu nhiều samples thay vì một lần đo.
3. Tách lần chạy cold start khỏi steady state.
4. Đo ở tải đơn và concurrency dự kiến.
5. Chạy đủ lâu để thấy thermal throttling, GC, queue và memory pressure.
6. Lặp benchmark trên nhiều instance hoặc nhiều lần deploy.
7. Báo cáo median và tail percentiles; đừng chỉ lấy average.

### 7.5. p50, p95 và p99

| Metric | Diễn giải |
| --- | --- |
| p50 | Người dùng điển hình ở giữa phân phối |
| p95 | 5% request chậm hơn mức này |
| p99 | 1% request chậm hơn mức này; nhạy với queueing/contention |
| Throughput | Số phép verify hoàn thành mỗi giây |
| Peak RSS | Bộ nhớ resident cao nhất trong kịch bản |
| CPU throttling | Mức bị giới hạn bởi quota CPU |
| Queue wait | Thời gian chờ slot KDF |
| Rejection/error rate | Request bị từ chối hoặc lỗi do capacity |

Profile có p50 tốt nhưng p99 tăng mạnh khi concurrency thường không phù hợp cho login burst.

## 8. Benchmark ở nhiều mức concurrency

Một phép KDF nhanh trên một request có thể rất chậm khi chạy đồng thời. Cần đo ma trận:

| Mức tải | Mục tiêu |
| --- | --- |
| 1 in-flight | Baseline latency |
| 2–4 in-flight | Tác động contention ban đầu |
| 50% KDF cap | Hoạt động ở tải vừa |
| 100% KDF cap | Đạt giới hạn vận hành đã định |
| Trên KDF cap | Kiểm tra admission/queue/load shedding |
| Burst ngắn | Kiểm tra spike và peak memory |
| Sustained peak | Kiểm tra thermal/GC/memory pressure |

Không chạy benchmark quá tải vô hạn trên hệ thống shared hoặc production. Dùng environment cô lập, đặt giới hạn tài nguyên và dừng khi OOM/throttling vượt guardrail.

### 8.1. Ma trận profile

Với mỗi thuật toán, thử nhiều profile được phép:

- Argon2id: tăng `m`, sau đó điều chỉnh `t`; đo `p` trên CPU quota thật.
- scrypt: thử các bộ `N/r/p` hợp lệ; kiểm tra peak memory và allocation.
- bcrypt: tăng cost từng bước; xác nhận thời gian tăng gần gấp đôi và input behavior.
- PBKDF2: thử iterations theo security floor và CPU budget; xác nhận PRF.

Không cần thử mọi tổ hợp tham số. Chọn ma trận nhỏ dựa trên policy và giới hạn tài nguyên; dừng sớm nếu profile đã vượt memory cap hoặc latency SLO.

### 8.2. Benchmark mixed workload

Production thường có nhiều loại verifier lịch sử. Một test chỉ có Argon2id mới có thể đánh giá thấp tải thật. Tạo workload tổng hợp phản ánh tỷ lệ:

- Profile hiện hành.
- bcrypt/scrypt/PBKDF2 legacy.
- Hash cần rehash.
- Login password sai.
- Account không tồn tại và dummy verify nếu kiến trúc sử dụng.

Tỷ lệ là dữ liệu vận hành tổng hợp, không xuất danh sách account/hash. Đo từng bucket và tổng thể để biết profile nào chiếm capacity.

## 9. Ví dụ Python: đo hash và verify Argon2id

Ví dụ dùng `argon2-cffi`. Đây là harness minh họa cho một profile trên một process; không phải load generator phân tán. Password là fixture tổng hợp, không phải secret thật.

~~~python
from math import ceil
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


def percentile(samples, p):
    ordered = sorted(samples)
    index = max(0, ceil(p * len(ordered)) - 1)
    return ordered[index]


def measure(operation, *, warmups=5, samples=100):
    for _ in range(warmups):
        operation()

    durations_ms = []
    for _ in range(samples):
        started = perf_counter()
        operation()
        durations_ms.append((perf_counter() - started) * 1000)

    return {
        "p50_ms": median(durations_ms),
        "p95_ms": percentile(durations_ms, 0.95),
        "p99_ms": percentile(durations_ms, 0.99),
        "samples": len(durations_ms),
    }


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

synthetic_password = "synthetic-benchmark-only-Password-2026"
fixture_verifier = hasher.hash(synthetic_password)

hash_result = measure(lambda: hasher.hash(synthetic_password))
verify_result = measure(
    lambda: hasher.verify(fixture_verifier, synthetic_password)
)

try:
    hasher.verify(fixture_verifier, "synthetic-wrong-password")
except VerifyMismatchError:
    negative_verify_result = "MISMATCH_EXPECTED"
else:
    raise AssertionError("Negative verification unexpectedly succeeded")

# Chỉ in số đo; không in password hoặc verifier.
print({"hash": hash_result, "verify": verify_result})
print({"negative_verify": negative_verify_result})
~~~

Lưu ý:

- `memory_cost` trong API này tính bằng KiB.
- Mỗi lần `hash()` sinh salt mới qua thư viện.
- `verify()` dùng verifier đã tạo trước.
- Đo hash và verify riêng.
- Ví dụ đo tuần tự một process; concurrency phải được kiểm tra bằng harness riêng.
- Không dùng `tracemalloc` để kết luận peak RAM của native KDF; công cụ này không theo dõi đầy đủ native allocation.
- Đo RSS/container memory bằng OS/container metrics trong process cô lập.
- Khi benchmark nhiều profile, ghi profile ID và library version, không ghi verifier.

## 10. Quyết định profile Argon2id theo từng bước

Một quy trình thực tế:

### Bước 1 — Xác định floor

Đọc policy/standard đang áp dụng, xác định Argon2id variant, version và mức `m/t/p` tối thiểu. Nếu compliance yêu cầu thuật toán khác, ghi rõ constraint.

### Bước 2 — Chọn memory candidates

Thử các memory levels trong phạm vi RAM có thể cấp cho KDF. Đừng bắt đầu bằng giá trị lớn nhất mà server có thể chạy một lần; phải dành memory cho concurrency và baseline app.

### Bước 3 — Đo time cost

Ở mỗi memory level, đo các `t` candidates. Chọn mức chống đoán phù hợp trong latency budget, kiểm tra p95/p99 dưới tải.

### Bước 4 — Đánh giá parallelism

Thử `p` trên đúng CPU quota. Quan sát CPU throttling, throughput và peak memory. Không dùng `p` để che việc cấp thiếu CPU.

### Bước 5 — Chạy concurrency test

Đo ở 1, 2, 4 và KDF cap dự kiến; sau đó thử quá cap để xác nhận bounded queue/admission.

### Bước 6 — Chọn profile và ghi bằng chứng

Lưu tham số, thư viện, runtime, hardware, benchmark report, SLO và người phê duyệt. Profile mới phải được mọi node hỗ trợ trước khi ứng dụng bắt đầu ghi hash mới.

### Bước 7 — Theo dõi sau rollout

Theo dõi KDF latency, memory, CPU, queue wait, login p99, error rate và rehash rate. Có ngưỡng dừng rollout nếu vượt SLO hoặc resource guardrail.

## 11. Quyết định giữa Argon2id, bcrypt, scrypt và PBKDF2

| Tình huống | Hướng đánh giá |
| --- | --- |
| Hệ thống mới, không có ràng buộc đặc biệt | Ưu tiên benchmark Argon2id |
| Cần memory-hard KDF nhưng Argon2id không khả dụng | Đánh giá scrypt và implementation đã được duyệt |
| Cần tương thích hệ thống bcrypt hiện hữu | Giữ verify bcrypt legacy, có lộ trình rehash |
| Môi trường có yêu cầu FIPS/validated module | Đánh giá PBKDF2-HMAC-SHA-256 trong crypto module được phê duyệt |
| Thiết bị/server có RAM hạn chế | Đo profile memory-hard thấp nhất được policy chấp nhận và cân nhắc kiến trúc |
| Workload có login burst lớn | Benchmark concurrency, queue và admission; không chọn cost chỉ theo latency đơn |

Không chọn thuật toán chỉ dựa trên một bảng benchmark tổng quát trên Internet. Benchmark phải dùng cùng điều kiện phần cứng, library/provider và workload gần production.

## 12. Quản lý profile và metadata trong ứng dụng

Profile phải do server kiểm soát. Client không được gửi `m`, `t`, `p`, bcrypt cost, scrypt `N/r/p` hoặc PBKDF2 iterations để yêu cầu server chạy KDF tùy ý.

### 12.1. Profile registry

Một registry nội bộ có thể mô tả:

~~~yaml
profile_id: password-argon2id-2026-01
algorithm: argon2id
version: 19
parameters:
  memory_kib: 65536
  time_cost: 3
  parallelism: 1
salt_length_bytes: 16
output_length_bytes: 32
input_policy_version: password-input-v2
library:
  name: argon2-cffi
  version: "pinned-and-reviewed"
status: active
approved_at: "2026-01-15"
~~~

Đây là ví dụ cấu trúc, không phải file cấu hình để copy thẳng vào production. Không lưu pepper key material trong registry; chỉ lưu key ID/version nếu scheme cần tham chiếu.

### 12.2. Hash self-describing

Format PHC của Argon2id có thể mang variant/version/parameters/salt/digest; bcrypt có prefix/cost; các format scrypt/PBKDF2 phụ thuộc serialization của thư viện hoặc ứng dụng. Dù verifier tự mô tả, server vẫn cần:

- Allowlist thuật toán/variant/version.
- Bounds cho cost trước khi gọi KDF.
- Parser/library được duyệt.
- Input policy version rõ ràng.
- Migration path cho format lịch sử.

Không tin mọi cost được đọc từ database một cách vô điều kiện. Nếu record bị sửa hoặc malformed, tham số cực lớn có thể gây DoS khi login.

### 12.3. Không suy ra profile chỉ từ tên field

Một cột `iterations` không cho biết PRF là HMAC-SHA-256 hay HMAC-SHA-1. Một cột `cost` không cho biết bcrypt variant. Scheme/version phải rõ và được validate.

## 13. Input policy là một phần của profile

Hai hệ thống có cùng Argon2id parameters vẫn có thể không verify cùng password nếu cách chuyển password thành bytes khác nhau.

Ghi rõ:

- Encoding (thường UTF-8).
- Unicode normalization có áp dụng không và version nào.
- Byte-length limit trước KDF.
- Bcrypt 72-byte compatibility behavior nếu có legacy.
- Xử lý ký tự NUL/control characters theo thư viện và API.
- Có pre-hash/pepper transform không; nếu có phải version hóa.

Không tự thêm `trim()`, lowercase hoặc Unicode normalization chỉ để benchmark dễ hơn. Những biến đổi này thay đổi secret người dùng đã chọn.

### 13.1. Đo độ dài theo byte

Giới hạn password phải được áp dụng nhất quán và theo byte length nếu thuật toán có byte limit. Ví dụ một ký tự Unicode có thể chiếm nhiều byte UTF-8; số ký tự không đồng nghĩa số byte.

### 13.2. Không để input dài tạo DoS trước KDF

Đặt request body/password byte-length limit hợp lý trước khi cấp KDF slot. Không cần lưu hoặc log password để đo độ dài; chỉ giữ metadata như length bucket nếu thật sự cần và không thể liên kết nhạy cảm.

## 14. Benchmark không được bỏ qua account enumeration và overload

Nếu account không tồn tại, hệ thống có thể chạy dummy verify để giảm timing difference. Dummy verify cũng tiêu thụ KDF capacity. Khi benchmark:

- Đo account tồn tại/password sai.
- Đo account không tồn tại/dummy verifier.
- Đo response body/status và timing distribution.
- Rate limit và admission control trước dummy KDF.
- Không tạo dummy hash mới cho mỗi request.
- Đảm bảo dummy verifier không thể tạo successful authentication.

Không tuyên bố constant-time cho toàn endpoint chỉ vì hai nhánh có cùng một KDF. Database lookup, cache, legacy profile, queue và network vẫn có thể tạo timing differences.

## 15. Profile rollout và compatibility giữa các node

Một thay đổi tham số thường kéo dài qua nhiều phiên bản application:

1. Triển khai code có khả năng verify profile cũ và mới.
2. Xác minh tất cả node/region có thư viện hỗ trợ format mới.
3. Cập nhật active write profile ở server-side registry.
4. Hash mới sử dụng profile mới.
5. Login thành công có thể rehash verifier cũ theo policy và budget.
6. Theo dõi tỷ lệ legacy còn lại.
7. Chỉ ngừng verify profile cũ sau khi có migration/recovery plan và bằng chứng dữ liệu không còn phụ thuộc.

Không deploy node chỉ verify được profile mới trong khi một số node cũ vẫn nhận traffic có thể đọc hash mới. Trước khi ghi hash mới, toàn fleet phải có reader tương thích.

### 15.1. Rehash-on-login

Khi password đúng được verify bằng profile cũ:

- Tạo verifier mới bằng active profile, salt mới và input policy hiện hành theo migration design.
- Dùng CAS theo verifier/hash revision/secret version.
- Không ghi đè password reset/change đồng thời.
- Nếu CAS conflict, đọc lại state; không dùng kết quả cũ để ghi tiếp.
- Rehash chỉ chạy khi có KDF budget; có thể bỏ qua lần này nếu policy cho phép.
- Không lưu password rõ vào background queue.

Không thể rehash hash cũ trực tiếp thành hash mới vì không có password gốc. Cần password ứng viên vừa được người dùng cung cấp và verify thành công.

### 15.2. Rollback ứng dụng

Rollback binary không có nghĩa được phép rollback write profile nếu phiên bản cũ không đọc được hash mới. Cần kiểm tra compatibility matrix trước rollout; nếu cần rollback, phiên bản cũ phải có reader cho mọi format đã ghi hoặc traffic phải được điều hướng sang build tương thích.

## 16. Guardrails trước khi gọi KDF

Một verifier record có thể chứa metadata bị hỏng hoặc bị attacker sửa. Trước khi chạy KDF:

1. Parse scheme/version bằng parser được duyệt.
2. Xác nhận algorithm thuộc allowlist.
3. Xác nhận cost nằm trong bounds đã cấu hình.
4. Xác nhận salt/output length hợp lệ.
5. Xác nhận input policy version được hỗ trợ.
6. Kiểm tra KDF admission slot và deadline.
7. Nếu cần pepper, xác minh key ID hợp lệ và dependency sẵn sàng.

Không để record tự chỉ định memory/iterations vô hạn. Không fallback sang MD5/SHA-1 khi parser lỗi. Không gọi nhiều KDF thử lần lượt để “đoán” format.

## 17. Metrics và báo cáo benchmark an toàn

Metrics nên giúp so sánh profile mà không tạo kho chứa secret.

### 17.1. Metrics phù hợp

- Algorithm family và profile ID có cardinality thấp.
- Hash/verify duration p50/p95/p99.
- Throughput và in-flight count.
- KDF queue depth/wait/rejection.
- CPU utilization/throttling.
- Container RSS/peak memory/OOM.
- DB pool wait và query latency.
- KMS latency/throttle nếu pepper được dùng.
- Rehash attempted/succeeded/skipped/CAS conflict.
- Error class và application/library version.

### 17.2. Không đưa vào report

- Password ứng viên hoặc password mới.
- Full verifier PHC/MCF, salt/digest bundle.
- Pepper, KMS secret hoặc reset token.
- Email/username/account ID dạng raw làm label.
- Request body hoặc SQL bind values.
- Dữ liệu production có thể dùng để dò đoán ngoại tuyến.

Benchmark report nên chỉ có profile metadata, môi trường, aggregate metrics, số sample, thời điểm, commit/build ID và người phê duyệt.

## 18. Ma trận quyết định profile

Một bảng quyết định nên thể hiện cả bảo mật, hiệu năng và khả năng vận hành:

| Tiêu chí | Argon2id | bcrypt | scrypt | PBKDF2 |
| --- | --- | --- | --- | --- |
| Memory hardness | Có | Thấp | Có | Không đáng kể |
| CPU cost control | `t`, `p` | Cost | `N/r/p` | Iterations |
| RAM per operation | Đáng kể, cấu hình được | Thấp | Đáng kể, cấu hình được | Thấp |
| Input compatibility concern | Input bytes/policy | Giới hạn 72 byte phổ biến | Input bytes/policy | Input bytes/policy |
| Common use | Password hashing mới | Legacy/interoperability | Alternative memory-hard KDF | Compliance/platform constraint |
| Benchmark focus | RAM + CPU + concurrency | CPU + cost scaling | RAM + CPU + memory cap | CPU + iterations |
| Migration | Verify old profiles, rehash on login | Giữ legacy, nâng cấp dần | Verify đúng parameters | Verify đúng PRF/iterations |

Không có hàng nào thay thế threat model và benchmark thực tế. Chọn profile cuối cùng phải có security review và owner chấp thuận.

## 19. Case study: chọn profile cho nền tảng học tập

Một nền tảng có 3 loại node:

- Node API thông thường: 4 vCPU, 4 GiB RAM.
- Node API lớn: 8 vCPU, 16 GiB RAM.
- Worker batch: dùng chung cluster nhưng không nhận login traffic.

Đội ngũ muốn dùng một active profile cho mọi tài khoản mới để giảm độ phức tạp. Benchmark ban đầu chỉ chạy trên node lớn, với một phép Argon2id 64 MiB, `t=3`, `p=1`. p50 tốt, nên nhóm đề xuất rollout.

### 19.1. Vấn đề phát hiện

Khi thử trên node nhỏ và concurrency thực tế:

1. Peak RSS của 8 phép KDF cùng lúc vượt headroom.
2. Container bị CPU throttling và p99 tăng mạnh.
3. Autoscaler tạo thêm pod, làm DB pool tổng tăng.
4. Tỷ lệ legacy bcrypt khiến một số login có thêm rehash work.
5. KMS latency tăng vì pepper lookup chưa được đo trong benchmark end-to-end.

### 19.2. Quyết định

Nhóm không hạ cost ngay. Họ:

- Benchmark lại trên loại node nhỏ nhất được phép nhận login.
- Đặt KDF concurrency cap và global admission budget.
- Tách KDF-only benchmark khỏi end-to-end benchmark có KMS/DB.
- Thử các profile Argon2id trong security floor và memory budget.
- Kiểm tra `p` theo CPU quota thực.
- Giới hạn rehash work trong burst.
- Đảm bảo mọi node verify được profile trước khi bật write profile mới.

Kết quả cuối cùng phải được ghi vào profile registry kèm benchmark evidence; không suy ra từ số liệu giả định trong case study này.

### 19.3. Câu hỏi phân tích

1. Vì sao p50 trên node lớn không đủ để phê duyệt profile cho toàn fleet?
2. Vì sao peak RSS phải được đo dưới concurrency?
3. Khi nào tăng Argon2id `p` có thể làm p99 tệ hơn?
4. Tại sao cần đo riêng KDF-only và end-to-end login?
5. bcrypt cost tăng 1 đơn vị ảnh hưởng công việc gần đúng thế nào?
6. Vì sao scrypt `N/r/p` cần bounds trước khi chạy?
7. Tại sao PBKDF2 iterations không thể so trực tiếp với Argon2id `t`?
8. Tại sao không được đổi work factor bằng cách sửa metadata trong verifier?
9. Vì sao cần triển khai reader tương thích trước khi bắt đầu ghi profile mới?
10. Khi nào có thể bỏ qua rehash-on-login để bảo vệ capacity?

## 20. Bộ kiểm thử quyết định tham số

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| BP-01 | Argon2id baseline profile | Hash/verify đúng, metadata parse hợp lệ |
| BP-02 | Argon2id memory candidates | Peak RSS được đo và nằm trong budget |
| BP-03 | Argon2id time candidates | Latency/CPU được ghi theo từng profile |
| BP-04 | Argon2id parallelism candidates | p95/p99 và CPU throttling được so sánh |
| BP-05 | Argon2id profile ở concurrency cap | Không OOM, queue/rejection đúng policy |
| BP-06 | Argon2id cost vượt allowlist | Bị từ chối trước KDF |
| BP-07 | bcrypt cost tăng từng bước | Work/latency tăng gần theo cấp số nhân |
| BP-08 | bcrypt input 72 byte | Hành vi đúng input policy và library version |
| BP-09 | bcrypt input Unicode dài | Không cắt/truncate ngoài ý muốn |
| BP-10 | scrypt N/r/p hợp lệ | Verify đúng và memory nằm trong bounds |
| BP-11 | scrypt parameter ngoài bounds | Bị chặn trước allocation lớn |
| BP-12 | PBKDF2 PRF đúng | Verify đúng PRF/iterations |
| BP-13 | PBKDF2 iterations thấp hơn policy | Không được dùng cho hash mới |
| BP-14 | Hash benchmark riêng | Chỉ đo tạo verifier và salt |
| BP-15 | Verify benchmark riêng | Dùng verifier fixture tạo trước |
| BP-16 | Negative verify | Password sai bị từ chối |
| BP-17 | Unicode input policy | Hash/verify dùng cùng encoding/normalization version |
| BP-18 | Salt generation | Salt khác nhau giữa các hash của cùng password |
| BP-19 | Benchmark warm-up | Cold start được tách khỏi steady state |
| BP-20 | p50/p95/p99 reporting | Percentile được tính trên đủ samples |
| BP-21 | Single concurrency | Có baseline latency |
| BP-22 | Mixed concurrency | Peak RSS/CPU/queue được đo |
| BP-23 | Burst trên cap | Load shedding, không queue vô hạn |
| BP-24 | Sustained peak | Không memory leak/OOM/throttling vượt guardrail |
| BP-25 | Native memory measurement | Dùng RSS/container metrics, không chỉ tracemalloc |
| BP-26 | Library version thay đổi | Benchmark và compatibility được chạy lại |
| BP-27 | CPU generation/quota thay đổi | Profile được benchmark lại trên node mục tiêu |
| BP-28 | KMS/pepper latency | End-to-end benchmark tách riêng dependency time |
| BP-29 | DB query latency | KDF-only và full login metrics không bị trộn |
| BP-30 | Legacy bcrypt/scrypt/PBKDF2 mix | Workload hỗn hợp phản ánh migration state |
| BP-31 | Rehash wave | Rehash quota không làm verify vượt SLO |
| BP-32 | Profile rollout | Tất cả node verify được profile mới trước khi ghi |
| BP-33 | Rollback app build | Build rollback đọc được mọi verifier đã ghi |
| BP-34 | Malformed PHC/MCF | Fail closed, không fallback thuật toán |
| BP-35 | Metrics/report inspection | Không có password, verifier, salt, pepper hoặc token |
| BP-36 | Repeated benchmark runs | Kết quả và metadata đủ để tái lập, sai lệch được giải thích |

Chạy kiểm thử bằng synthetic accounts/passwords trên môi trường benchmark cô lập. Dừng khi vượt memory/CPU guardrail; không dùng dữ liệu production và không chạy brute-force.

## 21. Checklist phê duyệt tham số

- [ ] Threat model và security floor đã được ghi rõ.
- [ ] Đã kiểm tra guidance/standard hiện hành và yêu cầu compliance.
- [ ] Thuật toán, variant, version và toàn bộ cost parameters được ghi thành profile.
- [ ] Salt được tạo ngẫu nhiên riêng cho mỗi hash bởi thư viện đã duyệt.
- [ ] Pepper, nếu có, được quản lý ngoài database và key ID được version hóa.
- [ ] Input encoding, Unicode normalization, byte limits và legacy behavior được version hóa.
- [ ] Hash và verify được benchmark riêng.
- [ ] Có negative verify và test input boundary.
- [ ] Benchmark trên đúng CPU, RAM, runtime, library và container limits.
- [ ] Có warm-up, đủ samples, p50/p95/p99 và repeat runs.
- [ ] Peak RSS/native memory được đo dưới concurrency.
- [ ] CPU throttling, throughput, queue wait và rejection được đo.
- [ ] KDF-only benchmark tách khỏi end-to-end login có DB/KMS/MFA.
- [ ] Có mixed legacy profile và rehash workload.
- [ ] Per-instance cap, global admission và bounded queue đã được kiểm tra.
- [ ] Profile đạt security floor và UX SLO đồng thời có headroom.
- [ ] Mọi node hỗ trợ verify profile mới trước khi bắt đầu ghi hash mới.
- [ ] Có compatibility matrix, rollback plan và rehash policy.
- [ ] Profile registry không chứa secret material; cost bounds được enforce.
- [ ] Benchmark report không có password, verifier, salt, pepper hoặc account identifier.
- [ ] Có security/platform owner phê duyệt và ngày đánh giá lại.

**Điểm cần nhớ:** quyết định tham số password KDF là cân bằng có bằng chứng giữa **chi phí dò đoán ngoại tuyến, latency và capacity**. Argon2id/scrypt cần đo RAM và CPU dưới concurrency; bcrypt tăng cost gần gấp đôi mỗi bước; PBKDF2 tăng công việc theo iterations. Dùng guidance làm security floor, benchmark hash/verify riêng trên phần cứng thật, đo p95/p99 và peak RSS, đặt bounds/admission control, quản lý profile version và rollout tương thích. Không hạ work factor tùy tiện, không sửa metadata để “nâng cấp” hash và không đánh đổi tính đúng của xác thực để đạt throughput.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, tham số tham khảo, salt, pepper và bcrypt input limit.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id, memory/time/parallelism và profile khuyến nghị.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt parameters và memory requirements.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 và PRF.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — password verifier và xác thực.
- NIST, [SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — quản lý pepper/key material và vòng đời khóa.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — Argon2id API và tham số.
- Python, [time.perf_counter](https://docs.python.org/3/library/time.html#time.perf_counter) — đồng hồ monotonic cho benchmark duration.
- Google SRE, [Handling Overload](https://sre.google/sre-book/handling-overload/) — capacity, admission control và load shedding.
- Google SRE, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — queueing, retries và cascading failures.
