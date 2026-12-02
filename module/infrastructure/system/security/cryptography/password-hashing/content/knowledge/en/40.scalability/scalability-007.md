# Capacity planning

Password hashing là một công việc được thiết kế để **tốn tài nguyên có chủ đích**. Mỗi lần xác minh mật khẩu bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 cần CPU và thời gian; Argon2id/scrypt còn dùng lượng RAM đáng kể. Khi lưu lượng tăng, một dịch vụ xác thực có thể hết RAM, bão hòa CPU hoặc hình thành hàng đợi dài dù database vẫn khỏe. Vì vậy, chọn work factor an toàn cần đi cùng **capacity planning**: dự báo tải, đo hiệu năng thực, giới hạn concurrency, dự phòng tăng trưởng và kiểm tra hành vi khi quá tải.

Bài **“Capacity planning”** thuộc chương **Khả năng mở rộng** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là xây dựng mô hình tài nguyên cho các luồng đăng ký, đăng nhập, đổi/reset mật khẩu và rehash-on-login; ước tính nhu cầu KDF theo workload mix; tính giới hạn RAM/CPU và throughput; thiết kế admission control, autoscaling và multi-region; sau đó xác minh bằng benchmark và load test.

> **Nguyên tắc:** Chọn thuật toán và work factor theo yêu cầu bảo mật, rồi thiết kế hạ tầng để phục vụ tải đó. Không hạ Argon2id memory/time cost hoặc chuyển sang SHA-256 thuần chỉ để làm biểu đồ latency đẹp hơn. Khi capacity không đủ, cần kiểm soát lưu lượng, giới hạn concurrency, mở rộng tài nguyên hoặc điều chỉnh kiến trúc trong phạm vi policy đã được phê duyệt.

## 1. Capacity planning giải quyết bài toán gì?

Capacity planning trả lời bốn câu hỏi:

1. **Nhu cầu:** Có bao nhiêu phép hash/verify mỗi giây trong giờ cao điểm?
2. **Tài nguyên:** Mỗi phép cần bao nhiêu RAM, CPU và thời gian trên phần cứng thực?
3. **Giới hạn:** Một instance và toàn cluster có thể xử lý bao nhiêu phép đồng thời mà vẫn đạt SLO?
4. **Dự phòng:** Nếu traffic tăng đột biến, một vùng mất khả năng phục vụ hoặc có đợt migration hash, hệ thống phản ứng thế nào?

Không thể suy ra capacity chỉ từ số user đã đăng ký. Một triệu tài khoản nhưng mỗi phút chỉ có vài login khác hoàn toàn với mười nghìn tài khoản đăng nhập đồng thời vào đầu giờ làm việc.

### 1.1. Các tài nguyên cần tính

| Tài nguyên | Vì sao password hashing sử dụng? | Dấu hiệu thiếu capacity |
| --- | --- | --- |
| **RAM** | Argon2id/scrypt cần memory working set theo tham số | OOM, swap, container bị kill, queue wait tăng |
| **CPU** | Tất cả KDF đều cần tính toán; bcrypt/PBKDF2 thường thiên về CPU | CPU saturation, thời gian xử lý tăng |
| **Worker/thread slots** | Mỗi phép KDF cần một execution slot hoặc tài nguyên tương đương | Request chờ semaphore/thread pool |
| **Network** | Auth service gọi DB, limiter, MFA, session store | RTT/timeout và pool saturation |
| **Database connections** | Lookup credential, CAS rehash, cập nhật token/session | Connection pool wait, lock contention |
| **Storage** | Credential records, audit và session metadata | IOPS/latency tăng |
| **Queue capacity** | Hấp thụ burst ngắn trong giới hạn | Backlog, timeout, memory tăng |

Đối với KDF memory-hard, **RAM thường là giới hạn concurrency quan trọng**. Chỉ nhìn CPU utilization có thể bỏ lỡ việc Argon2id đã chiếm gần hết memory budget.

### 1.2. Không đồng nhất user, request và KDF operation

Một login request thường tạo một lần verify, nhưng các luồng khác có thể tạo nhiều phép KDF:

- Đăng ký: một lần hash password mới.
- Login: một lần verify; nếu account cần nâng cấp thì thêm một lần hash.
- Đổi mật khẩu: verify mật khẩu hiện tại và hash mật khẩu mới.
- Reset: verify reset token theo cơ chế riêng, sau đó hash password mới; không nhất thiết chạy password verify cũ.
- Account không tồn tại: một số thiết kế chạy dummy verify để giảm timing enumeration.
- Retry hoặc request song song: có thể làm phát sinh nhiều phép tính hơn dự kiến.

Do đó phải dự báo **KDF operations/second**, không chỉ HTTP requests/second.

## 2. Mô hình workload: chuyển request thành KDF operations

Ký hiệu:

- `λ_j`: tốc độ đến của loại request `j`, đơn vị request/giây.
- `k_j`: số phép KDF trung bình do một request loại `j` tạo ra.
- `λ_KDF`: tổng tốc độ đến của các phép KDF.

Ước lượng cơ bản:

\[
\lambda_{\mathrm{KDF}}=\sum_j \lambda_j k_j.
\]

Đây là mô hình trung bình. Khi capacity planning thực tế, cần tính thêm burst, phân bố thời gian xử lý, retries, account-not-found policy và tỷ lệ rehash.

### 2.1. Bảng workload

| Loại request | KDF operations thường gặp | Điều cần ghi nhận |
| --- | --- | --- |
| Login, account tồn tại | 1 verify | Hash scheme/cost của account |
| Login thành công cần rehash | 1 verify + 1 hash mới | Tỷ lệ record legacy cần nâng |
| Login mismatch | 1 verify | Không được bỏ qua vì vẫn tốn KDF |
| Account không tồn tại | 0 hoặc 1 dummy verify tùy thiết kế | Dummy KDF có chi phí thật |
| Đăng ký | 1 hash | Traffic burst khi onboarding |
| Đổi mật khẩu | Thường 1 verify + 1 hash | Re-auth và transaction |
| Reset mật khẩu | 1 hash mới; token verification riêng | Burst khi có campaign/sự cố |
| Admin reset/bulk onboarding | Có thể nhiều hash | Cần quota và admission riêng |

`k_j` phải dựa trên code path thật. Không cộng mọi bước xác thực thành một KDF nếu chúng không chạy; cũng không bỏ qua rehash chỉ vì nó xảy ra sau khi login thành công.

### 2.2. Ví dụ workload mix

Giả sử hệ thống trong giờ cao điểm có lưu lượng giả định:

| Loại request | Request/s | KDF/request | KDF/s |
| --- | ---: | ---: | ---: |
| Login thường | 80 | 1 | 80 |
| Trong số login trên, 10% cần rehash | — | +0,1 trung bình | 8 |
| Đăng ký | 5 | 1 | 5 |
| Reset password | 2 | 1 | 2 |
| Đổi password | 1 | 2 | 2 |
| **Tổng** | | | **97 KDF/s** |

Ví dụ này giả định 80 login/s đã bao gồm cả các login cần rehash; 8 KDF/s là phép hash thêm sau verify. Tổng nhu cầu trung bình là **97 KDF operations/second**. Đây chưa phải capacity cần cấp: còn phải đo service time, memory, concurrency và peak/burst.

### 2.3. Tính riêng từng scheme

Một database có thể chứa nhiều thế hệ credential:

```text
KDF demand:
  Argon2id current profile:  λ_A operations/s
  Argon2id legacy profile:   λ_L operations/s
  bcrypt legacy:             λ_B operations/s
  scrypt legacy:             λ_S operations/s
  PBKDF2 legacy:             λ_P operations/s

Total demand = λ_A + λ_L + λ_B + λ_S + λ_P
```

Không dùng một con số “average KDF duration” nếu các scheme có profile chi phí khác nhau đáng kể. Nên đo và dự báo **theo scheme/profile** bằng nhãn hữu hạn, sau đó tổng hợp nhu cầu tài nguyên.

## 3. Tính memory budget cho Argon2id

Argon2id có tham số bộ nhớ `m`, thời gian `t` và song song `p`. Trong nhiều API, `memory_cost` được truyền theo KiB. Khi capacity planning, cần hiểu đúng đơn vị và semantics của thư viện đang dùng.

### 3.1. Công thức working memory gần đúng

Nếu mỗi phép KDF được cấu hình với `m` KiB, bộ nhớ working set theo tham số cho một phép là xấp xỉ:

\[
M_{\mathrm{one}}\approx\frac{m}{1024}\ \text{MiB}.
\]

Với `C` phép chạy đồng thời:

\[
M_{\mathrm{KDF}}\approx C\times M_{\mathrm{one}}.
\]

Đây là ước lượng ban đầu, không phải RSS chính xác của tiến trình. Cần cộng overhead thư viện, runtime, worker stacks, request buffers, database clients, allocator và phần mềm khác.

### 3.2. Ví dụ 64 MiB

Giả sử một profile Argon2id dùng `memory_cost=65536 KiB`:

\[
65536/1024=64\ \text{MiB mỗi phép}.
\]

| KDF concurrency | Working memory theo tham số |
| ---: | ---: |
| 1 | 64 MiB |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1.000 MiB (xấp xỉ 1 GiB) |
| 20 | 1.280 MiB (xấp xỉ 1,25 GiB) |
| 32 | 2.048 MiB (xấp xỉ 2 GiB) |

Nếu cho phép 32 phép KDF đồng thời chỉ vì CPU còn trống, container có thể hết RAM. **Giới hạn concurrency phải tính từ memory budget thực tế**, không lấy số thread CPU làm giới hạn duy nhất.

### 3.3. Tính KDF concurrency tối đa theo RAM

Ký hiệu:

- `B_KDF`: RAM được phép dành cho các KDF đang chạy.
- `M_one`: working memory dự kiến cho một phép KDF.
- `C_mem`: concurrency tối đa theo giới hạn RAM.

\[
C_{\mathrm{mem}}=
\left\lfloor\frac{B_{\mathrm{KDF}}}{M_{\mathrm{one}}}\right\rfloor.
\]

Ví dụ minh họa: nếu ngân sách KDF là 1.024 MiB và mỗi phép dùng khoảng 64 MiB:

\[
C_{\mathrm{mem}}=\lfloor1024/64\rfloor=16.
\]

Con số 16 là **trần lý thuyết theo ngân sách đã giả định**. Production cần chừa headroom, đo peak RSS và kiểm tra allocator/runtime. Không cấp toàn bộ RAM của node cho KDF.

### 3.4. Dự trù RAM toàn instance

Một mô hình đơn giản:

\[
B_{\mathrm{KDF}} =
M_{\mathrm{limit}}
-M_{\mathrm{OS}}
-M_{\mathrm{runtime}}
-M_{\mathrm{other\ services}}
-M_{\mathrm{headroom}}.
\]

Trong container, cần xét memory limit/cgroup và mức RSS thực. Nếu database, cache hoặc sidecar chạy cùng node, phần RAM đó phải được trừ trước. Đừng tính theo RAM vật lý của host rồi bỏ qua container limit.

### 3.5. Tham số song song `p` không phải hệ số nhân RAM đơn giản

Không nên lấy `m × p` như một công thức mặc định để ước lượng bộ nhớ Argon2id. `m` và `p` có semantics riêng; thư viện có thể triển khai worker/lane khác nhau. Đọc tài liệu của API cụ thể và **đo RSS khi chạy nhiều phép đồng thời**. `p` có thể ảnh hưởng CPU scheduling và throughput, nên vẫn cần benchmark.

## 4. Memory planning cho scrypt và CPU planning cho bcrypt/PBKDF2

### 4.1. Scrypt

Scrypt có tham số `N`, `r`, `p`. Một ước lượng phổ biến cho memory working set chính của scrypt là tỷ lệ với:

\[
M_{\mathrm{scrypt}}\approx128\times N\times r\ \text{bytes}
\]

cho một phép tính, với các giới hạn và overhead phụ thuộc implementation. `p` ảnh hưởng lượng công việc/song song và cũng cần tính vào capacity thực tế. Không dùng công thức gần đúng này thay cho benchmark hoặc tài liệu thư viện.

Nếu `N` tăng gấp đôi và các tham số khác giữ nguyên, phần memory chính có xu hướng tăng theo; do đó một thay đổi policy có thể giảm concurrency an toàn đáng kể.

### 4.2. Bcrypt

Bcrypt thường thiên về CPU. Cost tăng làm lượng công việc tăng theo cấp số nhân theo định nghĩa cost của bcrypt. Một cost tăng một đơn vị thường làm công việc xấp xỉ gấp đôi trong cùng implementation, nhưng **throughput thực tế** vẫn phải benchmark theo CPU, thư viện, runtime và concurrency.

Ngoài cost, capacity planning phải kiểm tra:

- Prefix/version của hash legacy.
- Hành vi input dài, đặc biệt giới hạn khoảng 72 byte ở nhiều implementation.
- Có pre-hash wrapper hoặc biến đổi password lịch sử hay không.
- Tỷ lệ account còn dùng bcrypt và số request cần verify mỗi giây.

### 4.3. PBKDF2-HMAC

PBKDF2 chủ yếu tăng CPU work theo số vòng lặp `iterations` và PRF. Nếu iterations tăng, thời gian mỗi phép thường tăng gần tuyến tính trong cùng môi trường, nhưng phải benchmark vì implementation, hardware acceleration và runtime có thể làm khác biệt.

Theo dõi:

- PRF (ví dụ HMAC-SHA-256).
- Iterations trong từng record.
- Salt và output length.
- Throughput verify/hash dưới tải.
- Tỷ lệ record legacy cần nâng.

### 4.4. Không so thuật toán bằng một phép đo duy nhất

| Scheme | Resource chính cần quan sát | Capacity guardrail |
| --- | --- | --- |
| Argon2id | RAM + CPU + worker concurrency | Memory budget và KDF semaphore |
| scrypt | RAM + CPU | Giới hạn `N/r/p`, RAM và concurrency |
| bcrypt | CPU | CPU budget, worker slots và cost profile |
| PBKDF2-HMAC | CPU | Iterations/PRF, CPU budget và worker slots |

Không kết luận một thuật toán “nhanh hơn và tốt hơn” chỉ vì một benchmark trên laptop. Cần cân nhắc threat model, yêu cầu tuân thủ, library maturity, cost profile và môi trường production.

## 5. Throughput, service time và concurrency

Khi benchmark, cần biết một worker hoặc một execution slot xử lý một KDF mất bao lâu.

Ký hiệu:

- `S`: service time trung bình của một phép KDF, tính bằng giây.
- `μ=1/S`: throughput lý thuyết của một slot, KDF/s.
- `C`: số slot KDF đồng thời.
- `X_max`: throughput lý thuyết khi có `C` slot.

\[
\mu=\frac{1}{S},\qquad
X_{\max}\approx\frac{C}{S}.
\]

Ví dụ giả định một phép KDF mất trung bình `0,2 giây`:

\[
\mu=1/0.2=5\ \text{KDF/s mỗi slot}.
\]

Với 8 slot độc lập:

\[
X_{\max}\approx8\times5=40\ \text{KDF/s}.
\]

Đây là ước lượng lý tưởng. Trên thực tế, contention CPU/RAM, garbage collection, scheduler, native library và các request khác làm throughput không tuyến tính theo concurrency.

### 5.1. Utilization và headroom

Với `C` slot và service time trung bình `S`, utilization gần đúng:

\[
\rho=\frac{\lambda S}{C}.
\]

Trong đó `λ` là tốc độ KDF đến. Khi `ρ` tiến gần 1, hàng đợi và tail latency thường tăng mạnh. Không nên thiết kế hệ thống chạy liên tục ở mức gần 100% utilization chỉ vì phép tính capacity lý thuyết cho phép.

Một hệ thống cần **headroom** cho:

- Traffic burst và biến động theo giờ/ngày.
- Một phần node/zone mất khả năng phục vụ.
- Rehash migration và password reset campaign.
- Latency variance của các scheme/profile.
- Maintenance, deployment, autoscaling delay.
- Các tác vụ khác cùng chia sẻ CPU/RAM.

Mục tiêu utilization cụ thể phải dựa trên load test và SLO; không có một tỷ lệ cố định đúng cho mọi hệ thống.

### 5.2. Little's law

Ở trạng thái ổn định:

\[
L=\lambda W.
\]

`L` là số công việc trung bình trong hệ, `λ` là throughput/arrival rate trung bình và `W` là thời gian trung bình trong hệ. Ví dụ 40 KDF/s với thời gian trung bình 0,2 giây tương ứng khoảng:

\[
L=40\times0.2=8
\]

phép KDF trung bình đang nằm trong phân đoạn đó. Đây không phải peak concurrency hoặc giới hạn an toàn; burst và tail có thể cao hơn đáng kể.

## 6. Từ capacity lý thuyết tới ngân sách thực tế

Capacity planning cần kết hợp ít nhất ba giới hạn:

1. **Memory concurrency:** không vượt RAM dành cho KDF.
2. **CPU throughput:** không làm CPU bão hòa đến mức phá SLO của các service khác.
3. **Execution capacity:** không vượt worker/semaphore/native thread và giới hạn vận hành.

Một mô hình khái quát:

\[
C_{\mathrm{safe}}\leq
\min(C_{\mathrm{memory}},C_{\mathrm{CPU}},C_{\mathrm{workers}}).
\]

Các giới hạn này phải được benchmark và kiểm chứng; không lấy con số từ một node rồi nhân số replica mà không tính overhead và phân bố traffic.

### 6.1. Ví dụ tính giới hạn một node

Giả sử một node có memory limit 8 GiB. Sau khi trừ OS/runtime, sidecar, buffers và headroom, nhóm quyết định ngân sách KDF là 1,5 GiB. Mỗi phép Argon2id theo profile minh họa cần khoảng 64 MiB:

\[
C_{\mathrm{memory}}=
\lfloor1536/64\rfloor=24.
\]

Nếu CPU benchmark chỉ đạt SLO khi tối đa 12 phép chạy đồng thời và worker pool chỉ cấp 16 slot, thì:

\[
C_{\mathrm{safe}}\leq\min(24,12,16)=12.
\]

**12 là trần ban đầu theo các giả định**, không phải cấu hình khuyến nghị phổ quát. Cần thử ở tải thực và có thể chọn concurrency thấp hơn để giữ headroom.

### 6.2. Ví dụ throughput ước lượng

Nếu benchmark dưới tải thực cho thấy mỗi phép verify có service time trung bình 180 ms và concurrency an toàn 12:

\[
X_{\mathrm{ideal}}\approx\frac{12}{0.18}
\approx66.7\ \text{KDF/s}.
\]

Không dùng 66,7 KDF/s làm SLO capacity trực tiếp. Đo thực tế có thể thấp hơn vì contention và các request không đồng nhất. Chọn mức vận hành dưới vùng saturation bằng load test và tail latency.

### 6.3. Tính theo nhiều node

Với `N` node giống nhau, capacity lý thuyết tổng có thể xấp xỉ `N × X_node` nếu traffic phân phối đều và không có shared bottleneck. Nhưng thực tế còn phụ thuộc:

- Load balancer có phân phối đều không?
- Một region/AZ có thể mất node mà phần còn lại vẫn đáp ứng tải không?
- DB/Redis/KMS có chịu được số request tăng tương ứng không?
- Có session affinity hoặc tenant hotspot không?
- Autoscaling có kịp trước khi queue tăng không?

Không coi tổng capacity danh nghĩa của cluster là capacity khi xảy ra failure. Phải tính **N-1 hoặc failure scenario** phù hợp với yêu cầu availability.

## 7. Tính tải rehash-on-login và migration

Rehash-on-login có thể làm tăng gấp đôi KDF work cho một nhóm login thành công:

```text
Login không cần nâng:
  1 × verify(old hash)

Login cần nâng:
  1 × verify(old hash)
  1 × hash(new policy)
  1 × CAS(database)
```

### 7.1. Tỷ lệ legacy ảnh hưởng tới tổng tải

Ký hiệu:

- `λ_login`: login requests/second.
- `q`: tỷ lệ login thành công cần rehash.
- `S_v`: service time verify.
- `S_h`: service time hash mới.

Tổng KDF operations/s gần đúng:

\[
\lambda_{\mathrm{KDF}}=
\lambda_{\mathrm{login}}(1+q)
\]

nếu mỗi login chỉ cần tối đa một verify và một tỷ lệ `q` cần thêm một hash. Công thức chưa tính signup/reset/change, dummy verify, retry hoặc khác biệt scheme.

### 7.2. Ví dụ migration

Giả sử 80 login/s và 10% account cần rehash:

- Verify: 80 KDF/s.
- Hash bổ sung: `80 × 0,10 = 8` KDF/s.
- Tổng: **88 KDF/s** từ login.

Nếu có thêm 5 signup/s, 2 reset/s và 1 password change/s (hai KDF), tổng ước lượng thành:

\[
88+5+2+2=97\ \text{KDF/s}.
\]

Nếu rehash mới đắt hơn verify cũ, phép cộng số lượng chưa đủ: cần tính **resource-weighted demand** theo từng profile/service time/memory.

### 7.3. Không đẩy plaintext password vào background queue

Một cách “giải quyết” rehash load là đưa password vừa nhập vào message queue để hash sau. Điều này tạo bản sao plaintext trong broker, disk, retry/dead-letter queue và tooling.

Các lựa chọn an toàn hơn:

- Rehash trong request sau MATCH nếu còn ngân sách.
- Giới hạn số rehash đồng thời bằng admission riêng.
- Hoãn nâng một credential còn được phép verify theo policy, thử lại ở lần đăng nhập hợp lệ sau.
- Yêu cầu reset/password change được xác minh nếu hash cũ không còn được chấp nhận.

Không lưu plaintext password vào queue, log hoặc event để xử lý capacity.

## 8. Admission control và thiết kế hàng đợi KDF

KDF là tài nguyên đắt; không nên để mọi HTTP request tự tạo phép tính không giới hạn.

### 8.1. Semaphore / bounded worker pool

Một thiết kế thường có:

```text
HTTP request
    |
    v
Request validation + rate limit
    |
    v
KDF admission controller
    |-- permit available --> run KDF
    |
    `-- no permit --> bounded wait or reject
                          |
                          v
                 429 / 503 / retry guidance
```

Admission controller cần giới hạn:

- Số phép KDF đang chạy.
- Số request đang chờ.
- Thời gian chờ tối đa.
- Tổng memory budget.
- Hạn mức theo tenant/operation nếu có nhiều nhóm dùng chung.

### 8.2. Queue không được vô hạn

Queue vô hạn chỉ chuyển quá tải từ KDF sang RAM của hàng đợi. Khi request đến nhanh hơn khả năng xử lý, backlog tăng liên tục, timeout và retry làm tải còn cao hơn.

Nên:

- Dùng bounded queue hoặc không queue nếu có thể.
- Đặt deadline cho admission wait.
- Reject sớm với status/response phù hợp.
- Ghi metric queue wait, depth, timeout và rejection.
- Không giữ HTTP worker bằng `sleep()` để backoff.

### 8.3. Tách ngân sách theo loại thao tác

Có thể dành quota riêng cho:

| Workload | Lý do |
| --- | --- |
| Login verify | Đường đi tương tác quan trọng |
| Registration | Có thể bị spam tạo account |
| Password reset/change | Nhạy cảm và có thể bị abuse |
| Rehash-on-login | Migration không nên làm nghẽn verify |
| Admin/bulk onboarding | Có thể tạo burst lớn |
| Dummy verify | Tốn tài nguyên dù account không tồn tại |

Phân bổ quota không được tạo đường ưu tiên để bỏ qua security controls. Ví dụ admin bulk import cần hạn mức rõ ràng, audit và phê duyệt; không dùng chung hàng đợi login tương tác mà không có giới hạn.

### 8.4. Rate limit trước KDF

Đặt rate limiting/admission trước phép KDF giúp hạn chế việc attacker buộc server thực hiện hàng nghìn phép Argon2id. Cần phối hợp:

- Per-account hoặc account-key limit.
- Per-source/network/device signal.
- Tenant/global limit.
- Phát hiện spraying/credential stuffing.
- Backoff có trần để tránh attacker khóa account nạn nhân.

Rate limit không thay thế password KDF; KDF không thay thế rate limit. Một bên bảo vệ chi phí tấn công online và capacity, bên kia tăng chi phí đoán offline.

## 9. Benchmark đúng cách

Một benchmark hữu ích phải đo trên **cùng runtime, thư viện, phần cứng, memory limit và mức concurrency** với production hoặc môi trường tương đương.

### 9.1. Benchmark từng scheme/profile

Đo tối thiểu:

- Hash mới và verify existing.
- Argon2id từng profile `m/t/p`.
- bcrypt từng cost/prefix được hỗ trợ.
- scrypt từng profile `N/r/p`.
- PBKDF2 theo PRF/iterations.
- Legacy mix và tỷ lệ rehash thực tế.
- Thời gian queue wait tách khỏi KDF execution.
- Peak RSS, CPU time, throughput và error rate.

Không chỉ đo một phép tuần tự. Khi chạy concurrency, contention có thể làm service time tăng và RAM thực tế khác phép tính lý thuyết.

### 9.2. Benchmark với input an toàn

Dùng password giả, cố định theo test fixture và không dùng credential production. Không ghi plaintext hoặc encoded hash vào benchmark report. Báo cáo nên chứa:

```text
scheme=argon2id
profile=approved-v2
operation=verify
concurrency=8
samples=10000
p50=...
p95=...
p99=...
throughput_per_second=...
peak_rss=...
cpu_utilization=...
errors=...
```

Các giá trị dấu ba chấm là chỗ điền kết quả thực đo, không phải số liệu mặc định.

### 9.3. Warm-up và sample size

Benchmark cần có warm-up và đủ số mẫu để tail percentile có ý nghĩa. Chạy nhiều lần và ghi nhận:

- CPU frequency scaling và thermal throttling.
- Container cold start/JIT/native library initialization.
- Garbage collection và allocator behavior.
- Co-tenancy/noisy neighbors.
- Memory pressure/swap.
- TLS/DB/Redis dependencies nếu đo end-to-end.

Một phép đo 20 lần trên laptop không đủ để quyết định production capacity.

### 9.4. Closed-loop và coordinated omission

Load generator chỉ gửi request mới khi request trước hoàn tất sẽ tự giảm tốc khi hệ thống chậm. Điều này có thể che backlog và tail latency (coordinated omission).

Hãy test theo **arrival rate mục tiêu**, ghi nhận request timeout/dropped/rejected và quan sát queue. Đảm bảo load generator không trở thành bottleneck của chính bài test.

### 9.5. Không benchmark bằng cách tắt bảo mật

Không tạm thời đổi Argon2id thành SHA-256 hoặc bỏ rate limit trên môi trường có dữ liệu/người dùng thật để “đo baseline”. Dùng test environment và profile được phê duyệt; mọi thay đổi bảo mật cần có kiểm soát.

## 10. Capacity model cho nhiều loại KDF

### 10.1. Resource-weighted demand

Khi workload có nhiều scheme, mỗi operation có thể tiêu thụ lượng tài nguyên khác nhau. Một mô hình khái quát cho tài nguyên `r`:

\[
D_r=\sum_i \lambda_i \times E[R_{i,r}]
\]

Trong đó:

- `λ_i`: số operation loại `i` mỗi giây.
- `E[R_{i,r}]`: mức sử dụng trung bình tài nguyên `r` cho operation đó (ví dụ CPU-seconds hoặc MiB-seconds).
- `D_r`: nhu cầu tài nguyên trung bình theo giây.

Ví dụ, một verify Argon2id có memory working set cao và CPU duration khác một PBKDF2 record. Không thể cộng hai loại thành “một KDF giống nhau” rồi dùng cùng hệ số capacity.

### 10.2. Tách profile cũ và mới

Trong migration, một phần account dùng Argon2id profile mới, một phần dùng bcrypt/scrypt/PBKDF2 legacy. Dashboard nên có:

- Request rate theo scheme/profile (label hữu hạn).
- Verify duration p50/p95/p99 theo scheme.
- Hash/rehash duration riêng.
- Memory/CPU/in-flight theo worker pool.
- Tỷ lệ record legacy còn lại (aggregate).

Không gắn username, email, account ID hoặc encoded hash làm label. Cần quan sát aggregate để dự báo migration, không cần tạo một chuỗi thời gian cho từng người dùng.

### 10.3. Không suy capacity từ mean duy nhất

Hai profile có cùng service time trung bình nhưng phân bố khác nhau có thể tạo p99 rất khác. Một số account legacy có cost cao, request bị queue hoặc rehash thêm có thể tạo tail. Dùng histogram và workload mix thực tế.

## 11. Autoscaling và kiến trúc multi-instance

### 11.1. Scale theo bottleneck thật

Autoscaling chỉ theo CPU có thể không phát hiện memory saturation của Argon2id. Cần xem:

- RAM working set/RSS và memory limit.
- KDF in-flight và queue wait.
- CPU saturation và throttling.
- Throughput hoàn tất và error/rejection rate.
- DB connection pool, Redis latency và session store.
- Per-node distribution, không chỉ aggregate cluster.

### 11.2. Scale-out có giới hạn

Thêm instance có thể tăng capacity KDF, nhưng chỉ khi:

- Database và limiter chịu được thêm connection/request.
- Autoscaler không khởi tạo quá chậm so với burst.
- Load balancer phân phối đều.
- Mỗi instance có memory limit và KDF semaphore đúng.
- Không vượt quota KMS/secret manager hoặc dependency khác.

Không để autoscaling tạo ra hàng trăm instance cùng lúc gọi database và KMS khiến bottleneck chuyển sang dependency.

### 11.3. N-1 capacity

Nếu cluster có `N` instance, hãy tính xem `N-1` instance còn lại có phục vụ được tải thiết yếu khi một node/zone lỗi không. Nếu không, cần:

- Capacity headroom hoặc autoscaling nhanh hơn.
- Admission control và graceful degradation theo policy.
- Ưu tiên luồng xác thực quan trọng mà không bỏ kiểm soát bảo mật.
- Kế hoạch failover region và load shedding.

### 11.4. Multi-region

Mỗi region cần có memory/CPU budget độc lập và rate limiter phù hợp. Không chỉ dựa vào capacity tổng toàn cầu nếu traffic không thể chuyển ngay giữa region hoặc database credential có primary region.

Khi failover:

- Đảm bảo credential version/revocation state đủ mới.
- Không verify bằng replica quá stale nếu có nguy cơ password đã bị reset/revoke.
- Đo cross-region DB/KMS/session latency.
- Không tăng KDF concurrency vô hạn khi traffic dồn về một region.

## 12. Capacity planning và SLO

Capacity không chỉ là số request tối đa. Cần đảm bảo hệ thống đạt latency/availability mục tiêu trong tải dự kiến.

### 12.1. Các SLI nên theo dõi

| SLI | Mục tiêu quan sát |
| --- | --- |
| End-to-end login latency | Người dùng chờ bao lâu |
| KDF execution latency | Thời gian chạy verify/hash |
| KDF queue wait | Thời gian chờ permit |
| KDF throughput | Số phép hoàn tất mỗi giây |
| KDF in-flight | Số phép đang chạy |
| Memory/CPU saturation | Mức sử dụng tài nguyên |
| Admission rejection | Số request bị từ chối vì quá tải |
| Auth infrastructure error | DB/KDF/limiter/session lỗi |
| Rehash success/conflict | Tác động migration |

### 12.2. p95/p99 và saturation

Khi utilization tiến gần saturation, queue wait và p99 thường tăng trước khi throughput giảm rõ rệt. Đừng đợi tới khi OOM mới scale. Cảnh báo nên xem kết hợp:

- p95/p99 KDF queue wait.
- RAM còn lại và OOM/eviction.
- KDF concurrency so với limit.
- Throughput và error rate.
- Login success rate và rate-limit reject.

### 12.3. Không tối ưu latency bằng downgrade

Nếu p99 tăng, kiểm tra:

1. Queue wait có tăng không?
2. Memory pressure/CPU throttling có xảy ra không?
3. Rehash rate có tăng sau migration không?
4. DB/Redis/session store có trở thành bottleneck không?
5. Traffic mix hoặc attack traffic có thay đổi không?

Chỉ thay cost khi có **security review và benchmark**. Không dùng hash nhanh hơn nhưng không phù hợp cho password storage để che capacity problem.

## 13. Bảo vệ capacity trước tấn công DoS

Attacker có thể dùng endpoint login/signup/reset để buộc server chạy KDF tốn tài nguyên. Đây là một bề mặt DoS đặc thù của password hashing.

### 13.1. Các đường lạm dụng

- Gửi nhiều login mismatch để buộc verify KDF.
- Dùng nhiều username để né limiter theo account.
- Spam registration/reset để tạo hash mới.
- Gửi request account không tồn tại nếu hệ thống chạy dummy verify.
- Khai thác record hash có metadata cost bất thường để làm verifier cấp phát quá nhiều RAM.
- Tạo burst từ nhiều IP/region để vượt local limiter.

### 13.2. Phòng vệ theo lớp

1. Kiểm tra method, content type, body size và schema trước KDF.
2. Rate limit theo account/source/tenant và global budget.
3. Admission control giới hạn KDF in-flight.
4. Validate scheme và cost metadata bằng allowlist trước verify.
5. Bounded queue và deadline.
6. Theo dõi resource metrics và tự động cảnh báo.
7. Không fallback sang thuật toán yếu khi quá tải.

### 13.3. Dummy verify có chi phí

Dummy KDF cho account không tồn tại có thể giảm chênh lệch timing enumeration, nhưng mỗi request giả vẫn tiêu thụ CPU/RAM. Cần đánh giá threat model, rate limiting và admission. Không chạy dummy Argon2id vô hạn trước mọi limiter hoặc tạo đường DoS.

### 13.4. Load shedding

Khi quá tải, hệ thống có thể từ chối request mới sớm với phản hồi retry phù hợp thay vì xếp hàng vô hạn. Nhưng:

- Không cấp session khi không verify được.
- Không chấp nhận password mà bỏ KDF.
- Không bỏ limiter một cách âm thầm.
- Không ưu tiên request bằng cách bỏ MFA hoặc account checks.
- Không log password/body khi báo lỗi.

Load shedding bảo vệ tính sẵn sàng và tính đúng đắn; nó không phải lý do để hạ tiêu chuẩn xác thực.

## 14. Capacity planning cho database và phụ thuộc khác

Password KDF có thể là bottleneck chính, nhưng auth service còn có các dependency.

| Dependency | Tải do auth tạo ra | Rủi ro capacity |
| --- | --- | --- |
| Credential DB | Lookup, update hash, CAS, account state | Connection pool/lock/replica lag |
| Redis/rate limiter | Counter, backoff, device/source state | Hot key, network, cluster saturation |
| KMS/secret manager | Lấy pepper/key material theo kiến trúc | Quota, latency, outage |
| MFA/IdP | Challenge và verification | Rate/quota, cross-region latency |
| Session store | Create/revoke/lookup | Write throughput, consistency |
| Audit/event pipeline | Security events | Backpressure và retention |

Không gọi KMS cho mỗi password candidate nếu kiến trúc có thể dùng key handle/secure client phù hợp và policy cho phép; nhưng cũng không cache pepper plaintext tùy tiện. Thiết kế key access cần cân bằng security, latency và khả năng rotation.

### 14.1. DB connection pool

Nếu mỗi request giữ một DB connection trong khi chờ KDF, số connection có thể bị chiếm lâu hơn cần thiết. Cân nhắc:

- Đọc credential và giải phóng connection trước khi chạy KDF nếu transaction semantics cho phép.
- Chỉ mở transaction cập nhật CAS sau khi verify/rehash cần thiết.
- Không giữ lock trong suốt phép KDF memory-hard.
- Benchmark race và consistency khi credential đổi đồng thời.

Không tối ưu bằng cách dùng stale cache khiến password vừa bị reset vẫn được chấp nhận.

### 14.2. KMS và pepper

Nếu pepper được dùng, có thể kiến trúc dùng một client/secure key operation được quản lý thay vì đọc secret nhiều lần. Phải xem xét:

- KMS request quotas và latency.
- Key rotation/version.
- Cache/handle lifetime và quyền của process.
- Fail behavior khi KMS unavailable.
- Không ghi pepper hoặc key response vào log/core dump.

Capacity planning không được làm mất ranh giới bí mật: không đưa pepper vào queue hoặc file cấu hình plaintext để tăng tốc.

## 15. Rollout thay đổi work factor

Thay đổi cost profile có thể ảnh hưởng lớn tới RAM/CPU và thời gian đăng nhập. Rollout theo giai đoạn giúp quan sát tác động.

### 15.1. Quy trình

1. Chọn target KDF profile theo policy bảo mật và threat model.
2. Benchmark hash/verify trên hạ tầng gần production.
3. Tính memory budget và concurrency an toàn.
4. Deploy khả năng verify format mới tới tất cả instance trước.
5. Bật writer mới ở canary hoặc tỷ lệ nhỏ.
6. Theo dõi latency, RAM, queue, error và rehash rate.
7. Tăng dần tỷ lệ nếu SLO và security checks đạt.
8. Giữ verifier legacy trong thời gian migration được duyệt.
9. Có rollback tương thích với các hash đã tạo.
10. Đánh giá khi nào loại bỏ legacy verifier và xử lý account chưa đăng nhập.

### 15.2. Không dùng một đợt batch rehash không có password

Database chỉ lưu hash một chiều. Không thể lấy Argon2id hash mới từ bcrypt/PBKDF2 hash cũ mà vẫn giữ đúng password gốc nếu không có plaintext. Rehash-on-login sau MATCH hoặc password reset là cách thường dùng.

Không lưu password bản rõ trong queue để migration nền. Không rehash hash cũ bằng cách hash chuỗi encoded hash.

### 15.3. Rollback

Nếu bản code cũ không hiểu format Argon2id mới, rollback có thể làm những account vừa được rehash không đăng nhập được. Dùng chiến lược **expand-then-migrate**:

- Mở rộng khả năng đọc/verify format mới trước.
- Sau đó bật đường ghi hash mới.
- Chỉ rollback khi code quay lại vẫn đọc được các record đã tạo hoặc có kế hoạch recovery được phê duyệt.

## 16. Ví dụ capacity worksheet

Bảng sau minh họa cách ghi giả định và kết quả. Mọi số liệu đều là **dữ liệu giả để học**, cần thay bằng benchmark thực tế.

### 16.1. Đầu vào

| Biến | Giá trị giả định |
| --- | ---: |
| Peak login requests | 80/s |
| Tỷ lệ login cần rehash | 10% |
| Signup | 5/s |
| Password reset | 2/s |
| Password change | 1/s |
| KDF per login verify | 1 |
| KDF per rehash-needed login | +1 |
| KDF per signup | 1 |
| KDF per reset | 1 |
| KDF per password change | 2 |

### 16.2. Tính operations

\[
\lambda_{\mathrm{KDF}}=
80+(80\times0.10)+5+2+(1\times2)=97\ \text{KDF/s}.
\]

### 16.3. RAM ví dụ

Giả sử Argon2id profile cần khoảng 64 MiB mỗi phép; một node có 1,5 GiB budget dành riêng cho KDF:

\[
C_{\mathrm{mem}}=\lfloor1536/64\rfloor=24.
\]

Benchmark CPU và worker pool lần lượt giới hạn 12 và 16 slot:

\[
C_{\mathrm{safe}}=\min(24,12,16)=12.
\]

Giả sử service time thực đo dưới concurrency mục tiêu là 180 ms:

\[
X_{\mathrm{node,ideal}}\approx12/0.18=66.7\ \text{KDF/s}.
\]

Nếu workload yêu cầu 97 KDF/s, một node không đủ theo giả định. Cần tính số node, headroom, N-1 capacity và dependency. Không kết luận chỉ bằng phép chia này; load test phải xác nhận throughput và p99.

### 16.4. Những điều worksheet chưa tính

- Các profile bcrypt/scrypt/PBKDF2 legacy có resource khác.
- Burst và peak ngắn vượt trung bình.
- Dummy verify cho account không tồn tại.
- Retry do client/gateway.
- Autoscaling delay và node failure.
- DB/Redis/KMS/session store bottleneck.
- Rehash tỷ lệ cao ngay sau migration.
- CPU throttling, GC, noisy neighbor và memory fragmentation.

Một worksheet tốt ghi rõ **assumption, measurement date, runtime, hardware, policy ID và owner** để có thể cập nhật khi hệ thống thay đổi.

## 17. Monitoring và capacity alerts

### 17.1. Metrics nên có

| Metric | Dùng để |
| --- | --- |
| `auth_kdf_operations_total` | Tổng số KDF operation theo loại/scheme |
| `auth_kdf_duration_seconds` | Histogram execution time |
| `auth_kdf_queue_wait_seconds` | Histogram thời gian chờ permit |
| `auth_kdf_inflight` | Gauge số phép đang chạy |
| `auth_kdf_queue_depth` | Gauge số request chờ |
| `auth_kdf_admission_rejected_total` | Request bị từ chối vì capacity |
| `auth_kdf_resource_errors_total` | OOM/runtime/cost errors |
| `process_resident_memory_bytes` | RSS thực tế |
| `container_memory_working_set_bytes` | Memory working set trong container |
| `process_cpu_seconds_total` | CPU time |
| `auth_rehash_total` | Rehash attempts/outcomes |
| `auth_login_duration_seconds` | End-to-end login latency |

Labels cần hữu hạn: `scheme`, `profile_id`, `operation`, `outcome`, `region`. Không gắn account ID, email, password, hash, salt hoặc token.

### 17.2. Cảnh báo

- RAM tiến gần memory limit hoặc có OOM kill.
- KDF in-flight thường xuyên chạm admission limit.
- Queue wait p95/p99 vượt ngân sách.
- Rejection/timeout tăng đột biến.
- CPU throttling kéo dài.
- Throughput giảm trong khi arrival rate giữ nguyên.
- Rehash rate tăng bất thường.
- Một scheme/profile legacy chiếm tỷ trọng lớn hơn dự báo.
- DB/Redis/KMS/session dependency bão hòa.

Không cảnh báo chỉ dựa vào CPU. Memory-hard KDF có thể làm RAM trở thành bottleneck trước CPU.

### 17.3. Dashboard nên có các panel

1. KDF operations/s theo scheme và operation.
2. KDF duration p50/p95/p99 theo profile.
3. Queue wait và queue depth.
4. In-flight KDF so với admission limit.
5. RSS/container memory và OOM events.
6. CPU utilization/throttling.
7. Login end-to-end latency và availability.
8. Rehash rate/success/conflict.
9. Admission reject/429/503.
10. Dependency latency DB/Redis/KMS/session.

## 18. Những lỗi capacity planning thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dự báo từ số user thay vì request/KDF rate | Ước lượng sai peak load | Dùng workload mix và arrival rate |
| Chỉ đếm login request | Bỏ qua rehash/signup/change/reset/dummy KDF | Tính KDF operations/request |
| Chỉ đo CPU | Không thấy RAM exhaustion của Argon2id/scrypt | Đo RAM, in-flight và queue |
| Nhân memory cost với `p` một cách máy móc | Ước lượng sai | Theo semantics thư viện và đo RSS |
| Queue không giới hạn | Backlog và memory tăng vô hạn | Bounded queue, deadline, reject |
| Dùng hash nhanh để xử lý quá tải | Làm yếu password storage | Scale/admission/load shedding |
| Rehash tất cả account đồng thời | KDF burst và outage | Rehash-on-login có admission |
| Gửi plaintext password vào queue | Tạo bản sao bí mật | Không queue password; xử lý trong request hoặc reset |
| Autoscale theo CPU duy nhất | RAM có thể cạn trước | Memory/queue/KDF metrics |
| Benchmark một request đơn lẻ | Bỏ qua contention và tail | Concurrency và arrival-rate tests |
| Chỉ đo mean | Che p99 | Histogram và percentile |
| Cộng mọi request thành một loại KDF | Sai resource model | Tách scheme/profile/operation |
| Không tính N-1 | Mất node làm quá tải phần còn lại | Failure scenario capacity |
| Đọc credential từ stale replica để nhanh | Có thể chấp nhận password đã reset | Freshness/version consistency |
| Không tính dummy verify | Ước lượng thấp hơn thực tế | Đưa account-not-found path vào workload |
| Rollback không hiểu hash mới | Account vừa rehash bị khóa | Expand-then-migrate |

## 19. Bài tập tình huống

### Tình huống A: CPU chỉ 50% nhưng container OOM

Auth service dùng Argon2id. CPU không bão hòa nhưng nhiều request chạy đồng thời, container bị OOM kill.

**Phân tích:** Memory working set × concurrency đã vượt budget. Tính `C_mem`, giới hạn KDF in-flight, đo RSS và queue wait. Không tăng concurrency chỉ vì CPU còn rảnh.

### Tình huống B: login tăng gấp đôi sau rehash rollout

Sau khi bật rehash-on-login, một phần lớn account legacy cần cả verify và hash mới.

**Phân tích:** KDF operations/s tăng theo tỷ lệ legacy. Ước tính `λ_login(1+q)`, tách verify/rehash, giới hạn rehash concurrency và rollout theo giai đoạn.

### Tình huống C: autoscaling không cứu được queue

CPU-based autoscaler không tăng replica dù KDF queue wait cao và memory gần giới hạn.

**Phân tích:** Thêm metric RAM, KDF in-flight, queue wait và admission rejection. Kiểm tra autoscaler delay, node memory size và DB/Redis capacity trước khi scale-out.

### Tình huống D: queue dài làm latency tăng theo cấp số

Hệ thống có queue không giới hạn. Traffic vượt throughput trong vài phút, request chờ lâu và client retry.

**Phân tích:** Queue backlog tiếp tục tăng, retry amplification làm tình hình xấu hơn. Dùng bounded queue, deadline, load shedding, retry guidance và rate limiting.

### Tình huống E: PBKDF2 legacy bị đánh giá thấp

Dashboard chỉ đo Argon2id mới, trong khi nhiều account vẫn dùng PBKDF2 iterations cao, khiến CPU tăng.

**Phân tích:** Đo workload theo scheme/profile. Không gộp mọi KDF vào một average; benchmark PBKDF2 riêng và lập kế hoạch migration theo policy.

### Tình huống F: một region bị mất

Cluster còn lại nhận toàn bộ traffic login. Tổng capacity toàn cầu ban đầu có vẻ dư, nhưng region sống bị OOM.

**Phân tích:** Capacity cần tính N-1/failover, không chỉ tổng node. Có headroom vùng, admission control và load shedding; kiểm tra DB/limiter/session consistency.

### Tình huống G: dummy verify gây DoS

Để tránh account enumeration, service chạy Argon2id dummy verify cho mọi username không tồn tại. Bot gửi hàng loạt username ngẫu nhiên.

**Phân tích:** Dummy verify tiêu thụ tài nguyên thật. Đặt limiter/admission trước KDF, đánh giá threat model và không để account-not-found path trở thành KDF oracle gây DoS.

### Tình huống H: nâng memory cost làm giảm concurrency

Nhóm tăng memory cost để tăng sức chống cracking, nhưng giữ nguyên semaphore cũ.

**Phân tích:** Cùng số slot × memory mỗi phép tạo working set lớn hơn. Tính lại `C_mem`, benchmark, điều chỉnh semaphore/instance size và rollout canary. Không sửa cost ngược lại chỉ để giữ nguyên slot mà chưa security review.

### Tình huống I: DB connection bị giữ trong lúc KDF

Request mở transaction, đọc credential rồi giữ connection trong 200 ms verify Argon2id.

**Phân tích:** Connection pool có thể trở thành bottleneck dù DB query nhanh. Xem xét đọc credential, đóng connection, chạy KDF rồi mở transaction ngắn cho CAS; phải giữ consistency/version semantics.

### Tình huống J: bulk import password làm nghẽn login

Admin import hàng nghìn account, mỗi account cần hash mới bằng Argon2id. Bulk job dùng chung worker pool với login.

**Phân tích:** Tách quota/queue, giới hạn tốc độ bulk, audit và ưu tiên tương tác theo policy. Không cho bulk job chiếm hết RAM; không hạ KDF cost của import.

## 20. Ma trận kiểm thử capacity

| Test | Mục tiêu | Tiêu chí đạt |
| --- | --- | --- |
| KDF đơn lẻ | Baseline service time | Ghi profile, p50/p95/p99 và RSS |
| Concurrency tăng dần | Xác định saturation | Không vượt RAM limit; queue được đo |
| Arrival-rate load test | Xác định throughput bền vững | Không có coordinated omission; ghi timeout/reject |
| Argon2id profile mới | Đánh giá memory/time cost | SLO và budget đạt |
| Scrypt legacy | Đánh giá N/r/p mix | Resource cap và throughput đạt |
| bcrypt/PBKDF2 legacy | Đo CPU workload | Không làm nghẽn worker pool |
| Rehash migration | Tác động hai KDF trên login | Rehash rate và queue trong budget |
| Signup/reset burst | Đo hash mới | Không chiếm hết login capacity |
| Account-not-found dummy verify | Đánh giá enumeration/DoS tradeoff | Limiter/admission hoạt động |
| PHC cost bất thường | Chặn metadata nguy hiểm | Reject trước KDF |
| DB/Redis/KMS chậm | Dependency capacity | Timeout/fail closed, không fallback yếu |
| Một node mất | N-1 capacity | Node còn lại phục vụ tải thiết yếu |
| Một region mất | Failover capacity | Không vượt RAM/CPU và consistency policy |
| Autoscaling delay | Burst handling | Queue/reject nằm trong ngân sách |
| Rollback hash format | Backward compatibility | Instance cũ đọc được record mới hoặc rollback bị chặn |
| OOM/native error | Error handling | Không cấp session, không log secrets |
| Metrics/logging | Observability privacy | Không có password/hash/salt/pepper/token |

### 20.1. Acceptance test dạng pseudocode

```text
GIVEN peak workload mix đã được xác định
AND KDF profile/cost được phê duyệt
WHEN chạy arrival-rate test ở tải mục tiêu và failure scenario N-1
THEN KDF in-flight không vượt safe concurrency
AND RAM/CPU giữ trong budget có headroom
AND queue wait, p95/p99 và error rate đạt SLO
AND request bị reject/timeout được tính vào kết quả
AND không có password/hash/token trong telemetry
AND không có fallback sang hash nhanh hoặc bỏ MFA
```

## 21. Checklist Capacity planning

- [ ] Định nghĩa peak/average/burst arrival rate theo login, signup, reset, change và admin operations.
- [ ] Chuyển request thành **KDF operations/s**, bao gồm rehash và dummy verify nếu dùng.
- [ ] Tách workload theo Argon2id/bcrypt/scrypt/PBKDF2 và cost profile.
- [ ] Benchmark hash và verify trên runtime, thư viện, phần cứng và memory limit gần production.
- [ ] Tính working memory Argon2id/scrypt và cộng overhead/headroom.
- [ ] Tính concurrency theo **RAM, CPU và worker slots**, lấy giới hạn thấp nhất đã kiểm chứng.
- [ ] Đo throughput thực tế dưới concurrency; không dùng throughput lý thuyết làm capacity cam kết.
- [ ] Theo dõi utilization, queue wait, queue depth, p95/p99 và error/rejection.
- [ ] Dùng bounded queue, deadline, admission control và load shedding.
- [ ] Rate limit trước KDF; phối hợp account/source/tenant/global controls.
- [ ] Không lưu plaintext password trong queue hoặc log để xử lý rehash sau.
- [ ] Dành ngân sách riêng/giới hạn cho rehash, bulk import, signup và reset.
- [ ] Tính capacity N-1 và failover region, bao gồm DB/Redis/KMS/session dependencies.
- [ ] Kiểm tra autoscaling theo RAM/queue/KDF in-flight, không chỉ CPU.
- [ ] Validate scheme/cost metadata trước verify để tránh resource-exhaustion attack.
- [ ] Không hạ work factor hoặc fallback SHA-256 thuần để giải quyết quá tải.
- [ ] Có SLO end-to-end cùng KDF latency, availability và admission rejection.
- [ ] Load test theo arrival rate, bao gồm burst, timeout, drop và coordinated omission.
- [ ] Rollout policy mới theo canary/expand-then-migrate và có rollback tương thích.
- [ ] Theo dõi tỷ lệ legacy và dự báo tác động rehash-on-login.
- [ ] Không dùng password/hash/account ID làm metric labels; bảo vệ telemetry.

**Kết luận:** **Capacity planning** cho password hashing phải bắt đầu từ **workload thực tế và số phép KDF**, sau đó tính RAM, CPU, concurrency, throughput, queue và headroom. Argon2id/scrypt cần chú ý memory budget; bcrypt/PBKDF2 cần đo CPU cost; mọi scheme đều phải benchmark theo profile và tải đồng thời. Kết hợp **rate limiting, admission control, bounded queue, autoscaling có hiểu biết về RAM, capacity N-1 và rollout rehash có kiểm soát** giúp hệ thống duy trì SLO mà vẫn giữ work factor đủ mạnh trước dò đoán mật khẩu ngoại tuyến.
