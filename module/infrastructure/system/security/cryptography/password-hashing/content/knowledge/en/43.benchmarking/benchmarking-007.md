# Đọc kết quả benchmark: diễn giải hiệu năng password KDF

Một nhóm kỹ thuật thử Argon2id, bcrypt, scrypt và PBKDF2 trên cùng máy chủ. Bảng kết quả có p50, p95, p99, throughput và mức dùng RAM. Một profile có p50 thấp nhất, nhưng khi tăng concurrency thì p99 tăng vọt và pod gần chạm memory limit. Nếu chỉ chọn thuật toán dựa trên một con số latency trung bình, nhóm có thể triển khai cấu hình không đáp ứng tải thật hoặc làm yếu khả năng chống dò đoán ngoại tuyến.

**Đọc kết quả benchmark** là khả năng hiểu các số đo về thời gian, throughput, tài nguyên và lỗi trong bối cảnh phần cứng, thư viện, tham số KDF và workload cụ thể. Mục tiêu là xác định cấu hình password hashing có thể vận hành ổn định trong ngân sách CPU/RAM, đồng thời vẫn đạt baseline bảo mật đã được phê duyệt.

Module **Security Cryptography Password Hashing** hướng dẫn lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường. Bài **“Đọc kết quả benchmark”** thuộc chương **Benchmark**, tập trung vào cách đọc và diễn giải số liệu benchmark để lựa chọn profile Argon2id, bcrypt, scrypt hoặc PBKDF2 phù hợp.

Nguyên tắc trung tâm: **benchmark cho biết một cấu hình chạy như thế nào trong điều kiện đã đo; nó không tự chứng minh cấu hình đó an toàn về mật mã**. Trước tiên xác định security baseline và threat model, sau đó đo latency distribution, throughput, CPU, memory, concurrency và hành vi khi quá tải. Không chọn KDF chỉ vì nó nhanh nhất trong một bài test.

## 1. Benchmark trả lời câu hỏi gì?

Một benchmark password KDF nên giúp trả lời:

- Một lần **hash password mới** mất bao lâu?
- Một lần **verify password đã lưu** mất bao lâu?
- Password đúng và sai có thời gian tương đương trong cùng profile không?
- Khi tăng số request đồng thời, throughput tăng tới đâu?
- Ở mức tải nào p95/p99 bắt đầu tăng nhanh?
- RAM peak của mỗi worker và tổng RSS của service là bao nhiêu?
- CPU có bị throttling, queue wait hoặc context switching không?
- Tỷ lệ lỗi, timeout, admission reject và OOM là bao nhiêu?
- Profile nào đáp ứng latency SLO mà vẫn giữ work factor đã phê duyệt?
- Hệ thống có còn ổn định khi login, signup, reset và rehash cùng tranh tài nguyên không?

Benchmark có ích khi nó gắn với **quyết định cụ thể**. Ví dụ: “Với profile Argon2id đã duyệt, một pod 2 GiB RAM có thể duy trì bao nhiêu phép verify đồng thời mà p99 vẫn dưới ngân sách?” Câu hỏi này hữu ích hơn “Argon2id có nhanh hơn bcrypt không?”.

## 2. Phân biệt hash, verify và toàn bộ login

Ba phép đo có ý nghĩa khác nhau:

| Phép đo | Công việc | Khi nào dùng |
| --- | --- | --- |
| **Hash** | Tạo verifier mới, sinh salt và chạy KDF | Signup, password change/reset, rehash |
| **Verify** | Đọc tham số/salt trong verifier, chạy KDF và so sánh | Login, step-up authentication |
| **End-to-end login** | Lookup account, rate limit, verify, MFA, session và response | Đánh giá trải nghiệm thật và capacity service |

Không trộn các phép đo này vào cùng một số trung bình. Hash và verify có thể có đường code khác nhau; end-to-end login còn chịu ảnh hưởng database, network, KMS, MFA, session store và queue.

Một login thành công có thể chạy:

1. Database lookup.
2. Password verify.
3. Rehash nếu verifier cần nâng cấp.
4. MFA hoặc risk check.
5. Session creation.

Nếu đo cả login rồi gọi kết quả đó là “Argon2id latency”, bạn đã gộp nhiều công đoạn. Hãy có span/metric riêng cho KDF và một phép đo end-to-end khác.

## 3. Các chỉ số latency cần đọc

Latency là thời gian một thao tác hoàn tất. Một benchmark tốt không chỉ ghi mean.

| Chỉ số | Ý nghĩa | Câu hỏi giúp trả lời |
| --- | --- | --- |
| **p50 / median** | 50% request hoàn tất nhanh hơn hoặc bằng giá trị này | Trải nghiệm điển hình là bao nhiêu? |
| **p90** | 90% request hoàn tất trong thời gian này | Phần lớn request chậm hơn median bao nhiêu? |
| **p95** | 95% request hoàn tất trong thời gian này | Đuôi latency có phù hợp SLO không? |
| **p99** | 99% request hoàn tất trong thời gian này | Một nhóm request chậm có đang bị queue/GC/throttling không? |
| **p99.9** | 99,9% request hoàn tất trong thời gian này | Có tail spike nghiêm trọng không? |
| **Mean** | Tổng thời gian chia số mẫu | Có thể dùng tổng hợp, nhưng nhạy với outlier |
| **Min / max** | Giá trị thấp nhất/cao nhất | Dùng để phát hiện outlier, không đại diện trải nghiệm |

Ví dụ:

| Profile | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Profile A | 120 ms | 145 ms | 170 ms |
| Profile B | 118 ms | 220 ms | 410 ms |

Hai profile có median gần nhau, nhưng Profile B có tail latency lớn. Cần điều tra queueing, CPU throttling, memory pressure, GC, scheduler hoặc biến động môi trường trước khi kết luận nguyên nhân.

### Đọc chênh lệch percentile

- **p50 thấp, p95/p99 cao:** có thể có contention, queue, GC, noisy neighbor hoặc một nhóm profile khác.
- **p50 và p99 cùng cao:** KDF/profile có thể quá đắt so với latency budget, hoặc máy thiếu tài nguyên ổn định.
- **p50 ổn định nhưng p99 tăng theo concurrency:** dấu hiệu bão hòa hoặc queueing.
- **p99 dao động mạnh giữa các lần chạy:** môi trường benchmark chưa ổn định hoặc số mẫu chưa đủ.

Không có ngưỡng p99 phổ quát cho mọi ứng dụng. SLO cần được chọn theo sản phẩm, threat model và năng lực hạ tầng.

## 4. Throughput: xử lý được bao nhiêu phép KDF?

Throughput là số thao tác hoàn tất trong một đơn vị thời gian, thường là operations per second (ops/s).

\[
\mathrm{Throughput}=
\frac{\mathrm{Completed\ operations}}{\mathrm{Elapsed\ seconds}}
\]

Ví dụ một worker hoàn tất 300 phép verify trong 60 giây:

\[
300/60=5\ \mathrm{ops/s}.
\]

Throughput cao không tự động tốt hơn. Cần biết:

- Có bao nhiêu worker hoặc phép KDF đang chạy song song?
- Latency p95/p99 tại throughput đó là bao nhiêu?
- CPU/RAM đã chạm giới hạn chưa?
- Tỷ lệ timeout/reject/error là bao nhiêu?
- Work factor có đúng profile bảo mật được duyệt không?

Một cấu hình có thể tăng throughput bằng cách giảm cost, nhưng điều đó không phải tối ưu hợp lệ nếu làm yếu verifier. So sánh throughput chỉ có ý nghĩa khi **profile bảo mật và workload được xác định rõ**.

## 5. Concurrency, queue và điểm bão hòa

Concurrency là số thao tác đang chạy đồng thời. Với Argon2id và scrypt, concurrency có tác động lớn đến RAM; với bcrypt và PBKDF2, CPU contention thường thể hiện rõ.

Khi tăng concurrency, thường có ba vùng:

1. **Under-utilized:** CPU/RAM còn dư; tăng concurrency có thể tăng throughput.
2. **Efficient operating range:** tài nguyên được dùng tốt, latency còn trong SLO.
3. **Saturation/overload:** queue wait và p95/p99 tăng nhanh; throughput có thể không tăng thêm, thậm chí giảm do contention.

```mermaid
flowchart LR
    A[Low concurrency] --> B[Efficient range]
    B --> C[Saturation]
    C --> D[Overload]
    A1[Low throughput, low latency] --- A
    B1[Throughput rises, p99 controlled] --- B
    C1[Queue and tail latency rise] --- C
    D1[Timeouts, rejects, resource pressure] --- D
```

### Không chỉ nhìn throughput cực đại

Điểm vận hành tốt thường nằm **trước vùng bão hòa**, nơi throughput gần mức cao nhưng p95/p99 và error rate vẫn trong SLO. Nếu chỉ chọn điểm throughput tối đa, dịch vụ có thể không còn headroom để hấp thụ traffic spike.

### Little’s Law

Trong một hệ thống ổn định:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình (request/giây).
- \(W\): thời gian trung bình một request ở trong hệ thống (giây).

Nếu throughput là 20 request/s và thời gian trung bình trong hệ thống là 0,25 giây, số request trung bình đang xử lý/chờ là khoảng 5. Đây là quan hệ tổng thể, không cho biết riêng số KDF đang chạy hay thời gian queue; cần đo thêm từng thành phần.

## 6. Đọc CPU và RAM

### CPU

Theo dõi:

- CPU utilization tổng và theo container/process.
- CPU throttling do cgroup quota.
- Run queue và context switching.
- CPU time trên mỗi verify/hash.
- Worker utilization và queue wait.

Bcrypt và PBKDF2 thường phụ thuộc CPU nhiều. Khi CPU quota bị giới hạn, thời gian KDF có thể tăng dù cấu hình thuật toán không thay đổi. Vì vậy phải benchmark trên đúng loại CPU, số core và quota dự kiến ở production.

### RAM

Theo dõi:

- RSS/working set của process và container.
- Peak memory trong lúc một KDF chạy.
- Memory pressure, page fault và swap.
- OOM kill/restart.
- Số KDF memory-hard đang chạy đồng thời.
- Bộ nhớ còn lại cho runtime, DB pool, TLS, cache và telemetry.

Argon2id và scrypt có thiết kế memory-hard. Không lấy memory cost cấu hình làm tổng RSS chính xác; allocator, implementation, parallelism và các vùng nhớ phụ đều tạo overhead.

### Ước lượng sơ bộ cho Argon2id

Giả sử profile minh họa có memory cost 64 MiB cho mỗi phép KDF. Với 8 phép chạy đồng thời:

\[
8\times64\ \mathrm{MiB}=512\ \mathrm{MiB}.
\]

Đây chỉ là phần memory cost xấp xỉ của KDF. Pod vẫn cần RAM cho runtime, stack, request, DB connection, telemetry và headroom. Dùng load test để đo peak RSS thực tế.

### Ước lượng sơ bộ cho scrypt

Vùng nhớ ROMix thường được ước lượng:

\[
M\approx128Nr\ \mathrm{bytes}
\]

cho một phép tính, chưa tính overhead của implementation. Cần kiểm tra giới hạn max memory và profile thư viện; tham số p cũng ảnh hưởng tổng công việc/parallelism.

## 7. Không so sánh trực tiếp tham số giữa các thuật toán

Argon2id, bcrypt, scrypt và PBKDF2 dùng các tham số khác nhau:

| KDF | Tham số thường gặp | Tài nguyên nổi bật |
| --- | --- | --- |
| **Argon2id** | memory cost m, time cost t, parallelism p | RAM và CPU |
| **bcrypt** | cost/work factor | CPU |
| **scrypt** | N, r, p | RAM và CPU |
| **PBKDF2** | iteration count, PRF/hash, output length | CPU |

Không thể nói “Argon2id cost 3 tương đương bcrypt cost 12” hoặc “600.000 PBKDF2 vòng tương đương scrypt N=2^15”. Các con số không có cùng đơn vị và không đại diện cùng mức chống tấn công.

Để so sánh, cần:

1. Xác định profile bảo mật được phê duyệt cho từng thuật toán.
2. Benchmark trên cùng phần cứng/runtime và cùng workload.
3. Đo hash và verify riêng.
4. Đo latency distribution, throughput, CPU, peak RSS và concurrency.
5. Xác định profile có thể vận hành trong SLO và resource budget.
6. Đánh giá security baseline độc lập với tốc độ.

Nếu một profile không đáp ứng SLO, trước tiên xem xét capacity, concurrency, hardware và implementation. Không tự hạ cost chỉ để làm đẹp bảng benchmark.

## 8. Đọc kết quả Argon2id

Argon2id thường được ưu tiên cho password hashing mới khi thư viện và môi trường hỗ trợ. Nó kết hợp đặc tính chống GPU/ASIC của memory-hard hashing với thiết kế hybrid của Argon2id.

Các tham số chính:

- **m (memory cost):** bộ nhớ dùng cho một phép tính, thường biểu diễn bằng KiB.
- **t (time cost):** số passes/chi phí thời gian.
- **p (parallelism):** số lanes xử lý song song.
- **Salt:** ngẫu nhiên riêng cho mỗi verifier.
- **Output length:** độ dài kết quả KDF.

Khi đọc benchmark:

- Memory cost tăng thường làm tăng RAM cần thiết và có thể tăng latency.
- Time cost tăng thường tăng thời gian tính toán.
- Parallelism thay đổi cách dùng CPU/lane và có thể ảnh hưởng latency/RSS theo implementation.
- Tăng concurrency của request khác với tăng p trong một phép KDF.
- Cùng m/t/p nhưng thư viện, version, CPU và memory bandwidth khác nhau vẫn có thể cho kết quả khác.

Một benchmark Argon2id nên ghi rõ profile đầy đủ, library version, build/native backend, CPU, RAM, container quota, concurrency và peak RSS. Không ghi riêng “Argon2id: 100 ms” mà thiếu tham số.

## 9. Đọc kết quả bcrypt

Bcrypt có cost theo thang lũy thừa; tăng cost thêm 1 thường làm số vòng công việc tăng khoảng gấp đôi. Vì vậy latency có thể tăng nhanh khi cost tăng.

Khi đọc kết quả:

- Ghi rõ cost và implementation/version.
- Đo CPU time và wall-clock latency.
- Theo dõi CPU throttling khi chạy nhiều worker.
- Kiểm tra giới hạn input 72 byte của các implementation bcrypt truyền thống.
- Giữ đúng semantics của legacy password input khi migration.

Bcrypt không phải memory-hard KDF như Argon2id/scrypt. Throughput cao hơn trên một máy không có nghĩa khả năng chống GPU/ASIC tương đương.

## 10. Đọc kết quả scrypt

Scrypt dùng ROMix để tăng chi phí bộ nhớ, với các tham số chính:

- **N:** cost parameter, thường là lũy thừa của 2.
- **r:** block size parameter.
- **p:** parallelization parameter.
- **dkLen:** độ dài output.

Khi đọc benchmark:

- Ghi N/r/p/dkLen và giới hạn bộ nhớ tối đa.
- Theo dõi peak RSS khi tăng concurrency.
- Xem CPU và memory bandwidth.
- Kiểm tra thư viện có từ chối profile vượt resource cap hay không.
- Không chỉ benchmark một lần chạy đơn lẻ; test nhiều request song song.

Một profile scrypt có latency đơn request thấp nhưng memory peak cao có thể không phù hợp với pod nhiều worker. Xem tổng RAM và p99 dưới concurrency.

## 11. Đọc kết quả PBKDF2

PBKDF2 lặp PRF nhiều vòng. Các yếu tố cần ghi:

- PRF/hash function, ví dụ HMAC-SHA-256.
- Iteration count.
- Salt length.
- Output length.
- Implementation/library version.
- CPU model/quota và concurrency.

PBKDF2 thường CPU-bound hơn memory-hard. Vì thế p95/p99 có thể tăng mạnh khi worker tranh CPU hoặc container bị throttling. Khi benchmark PBKDF2, cần đo CPU time, wall-clock latency và throughput tại concurrency thực tế.

PBKDF2 có thể cần thiết khi tiêu chuẩn hoặc nền tảng yêu cầu. Benchmark nhanh không phải lý do tự chọn PBKDF2 thay cho Argon2id nếu threat model và policy đã chọn memory-hard KDF.

## 12. Ví dụ bảng kết quả giả lập

Bảng dưới đây là **số liệu giả lập để minh họa cách đọc**, không phải kết quả đo thực tế, không phải khuyến nghị tham số và không chứng minh các profile có mức bảo mật tương đương.

Giả sử cùng một máy staging, một worker, verify một verifier đã chuẩn bị sẵn:

| Profile minh họa | p50 | p95 | p99 | Throughput xấp xỉ | Peak RSS mỗi process |
| --- | ---: | ---: | ---: | ---: | ---: |
| Argon2id m=64 MiB, t=3, p=1 | 145 ms | 172 ms | 195 ms | 6,8 ops/s | 78 MiB |
| bcrypt cost=12 | 210 ms | 235 ms | 260 ms | 4,7 ops/s | 9 MiB |
| scrypt N=2^15, r=8, p=1 | 125 ms | 158 ms | 184 ms | 8,0 ops/s | 46 MiB |
| PBKDF2-HMAC-SHA-256, 600.000 vòng | 82 ms | 96 ms | 110 ms | 12,0 ops/s | 4 MiB |

### Cách diễn giải đúng

1. Trong profile giả lập này, PBKDF2 có latency thấp nhất và throughput đơn worker cao nhất.
2. Argon2id có memory footprint lớn hơn PBKDF2/bcrypt; concurrency sẽ bị giới hạn bởi RAM.
3. Scrypt cũng có memory footprint đáng kể.
4. Bcrypt có latency cao trong profile cost minh họa nhưng RAM thấp.
5. **Không thể kết luận PBKDF2 an toàn hơn hoặc phù hợp hơn chỉ vì nhanh hơn.** Profile có thể khác security baseline và chống tấn công song song khác nhau.
6. Cần benchmark tại concurrency, load mix và phần cứng production-like trước khi chọn.

### Đọc thêm một bảng tải đồng thời

Giả sử cùng các profile được đo ở concurrency 8. Nếu p99 của Argon2id tăng từ 195 ms lên 900 ms và RSS chạm memory limit, vấn đề có thể là memory contention/queueing. Nếu PBKDF2 p99 tăng mạnh cùng CPU throttling, bottleneck có thể là CPU. Nếu throughput không tăng dù concurrency tăng, hệ thống đã gần bão hòa.

Các giả thuyết này phải được xác nhận bằng metric CPU/RSS/queue, không suy ra chỉ từ latency.

## 13. Thiết kế benchmark công bằng

Một benchmark đáng tin cần giữ các điều kiện so sánh nhất quán:

1. **Cùng phần cứng:** CPU model, core count, RAM speed, architecture.
2. **Cùng môi trường:** OS, kernel, container runtime, cgroup CPU/memory quota.
3. **Ghi version thư viện:** package, native backend, compiler/build options.
4. **Tách hash và verify:** không gộp hai operation.
5. **Chuẩn bị fixture:** verifier/salt tạo trước nếu đo verify.
6. **Warm-up:** chạy trước để runtime, cache và native code ổn định.
7. **Lặp nhiều batch:** không dựa vào một lượt chạy.
8. **Ngẫu nhiên thứ tự:** tránh thuật toán luôn được chạy đầu tiên hoặc cuối cùng.
9. **Đo cùng concurrency:** từ 1 worker tới vùng dự kiến production.
10. **Ghi lỗi và reject:** không bỏ request timeout khỏi báo cáo.
11. **Theo dõi resource:** CPU, throttling, RSS, memory pressure và queue.
12. **Lưu cấu hình:** profile, input encoding, output length và policy version.

Không so sánh kết quả từ laptop với kết quả trên production server rồi kết luận thuật toán nào nhanh hơn. CPU frequency, memory bandwidth và quota có thể làm thay đổi thứ tự tương đối.

## 14. Warm-up, randomization và số lần lặp

### Warm-up

Warm-up giúp giảm ảnh hưởng của:

- Cold start và module loading.
- JIT/runtime initialization nếu có.
- Database connection pool và cache.
- Page fault ban đầu hoặc memory allocation lần đầu.
- CPU frequency scaling.

Không tính warm-up vào dataset chính, nhưng vẫn ghi số lần warm-up và cách thực hiện.

### Randomization

Nếu chạy tất cả Argon2id trước, rồi bcrypt, rồi scrypt, rồi PBKDF2, kết quả có thể bị ảnh hưởng bởi nhiệt độ CPU, cache, background process hoặc throttling. Randomize thứ tự hoặc chạy từng profile trong các batch độc lập có kiểm soát.

### Lặp lại

Thực hiện nhiều batch độc lập, ghi median và spread giữa các batch. Nếu kết quả giữa các batch khác nhau đáng kể, điều tra môi trường trước khi lấy trung bình để che đi vấn đề.

### Confidence interval và độ tin cậy của percentile

Một percentile được tính từ mẫu vẫn có sai số. Với 200 mẫu, p99 gần như phụ thuộc vào một vài quan sát chậm nhất; nó không phải ước lượng ổn định cho tail của production. Muốn đánh giá p99/p99.9, cần số mẫu đủ lớn, nhiều batch và cách lấy mẫu phù hợp với offered load.

- Báo cáo số mẫu và số batch bên cạnh từng percentile.
- Dùng bootstrap confidence interval hoặc phương pháp thống kê phù hợp để thể hiện độ bất định.
- Chọn trước quantile method; các công cụ có thể nội suy percentile khác nhau.
- Không diễn giải “không thấy khác biệt có ý nghĩa” thành “hai profile bằng nhau”. Mẫu ít hoặc noise cao có thể làm phép đo thiếu power.
- Nếu confidence interval rộng hoặc các batch lệch nhau, kết luận nên là chưa đủ dữ liệu và cần đo lại.

## 15. Open-loop và closed-loop load test

Hai mô hình load test có thể tạo kết quả rất khác:

| Mô hình | Cách tạo tải | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Closed-loop** | Client gửi request mới sau khi request trước hoàn tất | Dễ tạo tải theo số client đồng thời | Khi server chậm, client tự giảm tốc độ gửi; có thể che overload |
| **Open-loop** | Client phát request theo tốc độ định trước, không chờ request trước | Phản ánh offered load và queue growth | Có thể tạo tải vượt khả năng; cần giới hạn an toàn |

Closed-loop thường phù hợp kiểm tra một số lượng user đồng thời. Open-loop hữu ích để kiểm tra service có chịu được arrival rate dự kiến hay không.

### Coordinated omission

Một load generator chỉ gửi request mới sau khi request trước hoàn tất có thể không ghi nhận đầy đủ thời gian mà request đáng lẽ đã phải chờ khi server bão hòa. Hiện tượng này thường được gọi là coordinated omission.

Khi đánh giá p99, cần biết load generator có đo cả thời gian chờ theo lịch gửi hay chỉ thời gian từ lúc thực sự gửi request. Dùng công cụ có khả năng ghi nhận latency theo offered load và đọc tài liệu của nó.

Không chạy open-loop load test trên production nếu chưa có phê duyệt, giới hạn tải và kế hoạch dừng.

## 16. Python: benchmark verify cho bốn KDF

Ví dụ dưới đây minh họa cách đo **verify latency** bằng fixture synthetic đã chuẩn bị trước. Các tham số chỉ là profile thử nghiệm để minh họa cách ghi cấu hình; không phải baseline bảo mật hoặc khuyến nghị triển khai.

Ví dụ cần cài các thư viện tương ứng trong môi trường benchmark: argon2-cffi và bcrypt; scrypt/PBKDF2 dùng hashlib của Python.

```python
import hashlib
import hmac
import random
import secrets
import statistics
import time

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


PASSWORD = "synthetic-benchmark-password"
WRONG_PASSWORD = "synthetic-wrong-password"
SAMPLES_PER_CASE = 200
WARMUP_PER_CASE = 10

# Profile chỉ phục vụ ví dụ đo. Hãy thay bằng profile đã được
# security review và benchmark trên phần cứng mục tiêu.
argon = PasswordHasher(
    memory_cost=65536,  # KiB
    time_cost=3,
    parallelism=1,
)
argon_verifier = argon.hash(PASSWORD)

bcrypt_salt = bcrypt.gensalt(rounds=12)
bcrypt_verifier = bcrypt.hashpw(
    PASSWORD.encode("utf-8"),
    bcrypt_salt,
)

scrypt_salt = secrets.token_bytes(16)
scrypt_params = {
    "n": 2**15,
    "r": 8,
    "p": 1,
    "dklen": 32,
    "maxmem": 128 * 1024 * 1024,
}
scrypt_verifier = hashlib.scrypt(
    PASSWORD.encode("utf-8"),
    salt=scrypt_salt,
    **scrypt_params,
)

pbkdf2_salt = secrets.token_bytes(16)
pbkdf2_iterations = 600_000
pbkdf2_verifier = hashlib.pbkdf2_hmac(
    "sha256",
    PASSWORD.encode("utf-8"),
    pbkdf2_salt,
    pbkdf2_iterations,
    dklen=32,
)


def verify_argon(candidate):
    try:
        return argon.verify(argon_verifier, candidate)
    except VerifyMismatchError:
        return False


def verify_bcrypt(candidate):
    return bcrypt.checkpw(
        candidate.encode("utf-8"),
        bcrypt_verifier,
    )


def verify_scrypt(candidate):
    derived = hashlib.scrypt(
        candidate.encode("utf-8"),
        salt=scrypt_salt,
        **scrypt_params,
    )
    return hmac.compare_digest(derived, scrypt_verifier)


def verify_pbkdf2(candidate):
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8"),
        pbkdf2_salt,
        pbkdf2_iterations,
        dklen=32,
    )
    return hmac.compare_digest(derived, pbkdf2_verifier)


verifiers = {
    "argon2id": verify_argon,
    "bcrypt": verify_bcrypt,
    "scrypt": verify_scrypt,
    "pbkdf2": verify_pbkdf2,
}


def percentile(values, q):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1,
                       round((len(ordered) - 1) * q)))
    return ordered[index]


def summarize_ms(values):
    total_seconds = sum(values) / 1000
    return {
        "samples": len(values),
        "p50_ms": round(statistics.median(values), 3),
        "p95_ms": round(percentile(values, 0.95), 3),
        "p99_ms": round(percentile(values, 0.99), 3),
        "sequential_ops_per_second": round(
            len(values) / total_seconds, 2
        ),
    }


cases = {}
for name, verify in verifiers.items():
    cases[name + "_match"] = (verify, PASSWORD)
    cases[name + "_mismatch"] = (verify, WRONG_PASSWORD)

# Warm-up riêng từng trường hợp.
for verify, candidate in cases.values():
    for _ in range(WARMUP_PER_CASE):
        verify(candidate)

measurements = {name: [] for name in cases}
schedule = [
    name
    for name in cases
    for _ in range(SAMPLES_PER_CASE)
]
random.shuffle(schedule)

for name in schedule:
    verify, candidate = cases[name]
    started = time.perf_counter_ns()
    verify(candidate)
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    measurements[name].append(elapsed_ms)

for name, values in measurements.items():
    print(name, summarize_ms(values))
```

### Giới hạn của ví dụ

- Đo tuần tự trong một process; chưa đo concurrency, queue hoặc end-to-end login.
- 200 mẫu mỗi trường hợp chỉ minh họa cách chạy harness; p99 từ số mẫu này không đủ ổn định để làm tiêu chí phê duyệt production.
- Không đo peak RSS; cần công cụ hệ điều hành/container để đo memory thực tế.
- Không đo CPU throttling hoặc native worker utilization.
- Các profile không tương đương về mức bảo mật; không dùng throughput để xếp hạng sức mạnh mật mã.
- Mỗi lần verify dùng cùng verifier fixture; benchmark hash creation cần một bài riêng.
- Dùng synthetic password; không dùng credential thật.
- Trong production, cần validate format/cost allowlist trước KDF và áp dụng admission control.

Kết quả password đúng và sai được ghi riêng để xem API có nhánh timing khác nhau. Nếu một thư viện ném exception khi mismatch, benchmark phải giữ chi phí xử lý exception trong phép đo vì đó là đường thực tế của ứng dụng.

## 17. Đo hash creation riêng

Hash creation thường sinh salt mới mỗi lần. Không nên benchmark bằng cách tạo một verifier duy nhất rồi lặp lại một phép đo không phản ánh thao tác thực tế.

Khi đo hash:

- Tạo password synthetic trong RAM.
- Dùng API sinh salt ngẫu nhiên của thư viện.
- Không tự tái sử dụng một salt cố định cho mọi fixture.
- Đo riêng thời gian tạo verifier.
- Theo dõi peak RSS và allocation.
- Đảm bảo output được tiêu thụ để compiler/runtime không loại bỏ công việc (nếu benchmark low-level).
- Không in verifier đầy đủ ra log hoặc report.

Hash creation thường được dùng trong signup, password change/reset và rehash. Trong một login có rehash, hệ thống có thể chạy verify rồi hash mới; đo hai operation riêng để xác định phần nào làm tăng latency.

## 18. Benchmark ở mức service

Một microbenchmark của thư viện không phản ánh đầy đủ service. Benchmark end-to-end cần có:

- API gateway/TLS path gần production.
- Database lookup và pool.
- Credential format thực tế theo cohort.
- Rate limiter/admission controller.
- KDF worker pool.
- Pepper/KMS nếu có.
- MFA và session store theo flow.
- Telemetry/audit pipeline.

Đo từng span để tách:

| Span | Chỉ số |
| --- | --- |
| auth.rate_limit | Decision latency, reject count |
| auth.credential.lookup | DB latency, pool wait |
| auth.password.verify | KDF wall time, scheme/profile |
| auth.password.rehash | Hash creation time, CAS result |
| auth.mfa | Provider latency, timeout |
| auth.session.issue | Session store latency |
| http.server | End-to-end latency, status |

Không ghi password, verifier, pepper, token hoặc PII vào span attributes. Metric label chỉ dùng enum/profile bucket có cardinality thấp.

## 19. Đọc kết quả dưới concurrency

Một bảng kết quả nên ghi ít nhất:

| Concurrency | Throughput | p50 | p95 | p99 | CPU | Peak RSS | Errors/rejects |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | ... | ... | ... | ... | ... | ... | ... |
| 2 | ... | ... | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... | ... | ... |
| 8 | ... | ... | ... | ... | ... | ... | ... |
| 16 | ... | ... | ... | ... | ... | ... | ... |

Đọc bảng theo thứ tự:

1. Throughput có tăng khi concurrency tăng không?
2. Tại mức nào throughput bắt đầu plateau?
3. p95/p99 tăng nhanh từ mức concurrency nào?
4. CPU hay RAM là tài nguyên đầu tiên chạm ngưỡng?
5. Có admission rejects, queue wait, timeout hoặc OOM không?
6. Mức concurrency an toàn nằm ở đâu trước saturation?
7. Có đủ headroom cho traffic spike và các tác vụ khác không?

Nếu throughput tăng 2 lần nhưng p99 tăng 10 lần, điểm đó có thể không phù hợp SLO. Nếu CPU thấp nhưng RAM gần cạn, KDF memory-hard có thể đang bị giới hạn bởi concurrency chứ không phải CPU.

## 20. Tách service time và queue time

End-to-end latency có thể phân rã:

\[
T_{\mathrm{total}}=
T_{\mathrm{queue}}+
T_{\mathrm{KDF}}+
T_{\mathrm{other}}.
\]

Trong đó:

- \(T_{\mathrm{queue}}\): chờ slot/worker/connection.
- \(T_{\mathrm{KDF}}\): thời gian thực thi KDF.
- \(T_{\mathrm{other}}\): lookup, serialization, network và các bước khác.

Một KDF có thể mất 150 ms khi chạy đơn lẻ, nhưng request mất 900 ms khi pool đã đầy. Nếu chỉ đo end-to-end, bạn có thể kết luận nhầm rằng KDF tự nhiên chậm hơn. Hãy đo queue wait và service time riêng.

Tương tự, nếu database connection pool cạn, request có thể chờ trước khi vào KDF. Đặt span rõ ràng để phân biệt.

## 21. Đánh giá profile theo SLO và security baseline

Quy trình chọn profile nên theo hai ràng buộc:

1. **Security baseline:** thuật toán và work factor đáp ứng chính sách bảo mật đã được phê duyệt.
2. **Operational envelope:** latency, throughput, CPU, RAM và concurrency phù hợp hạ tầng/SLO.

Nếu một profile đạt SLO nhưng thấp hơn security baseline, không được chọn nó chỉ vì nhanh. Nếu profile đạt security baseline nhưng không đáp ứng SLO, có thể:

- Tăng CPU/RAM hoặc memory bandwidth.
- Tối ưu native library/runtime và deployment.
- Điều chỉnh concurrency và admission control.
- Tách pool login, signup/reset và rehash.
- Scale-out có kiểm soát nếu global capacity cho phép.
- Giảm overhead telemetry không thiết yếu.
- Đặt SLO/UX phù hợp hơn sau khi review sản phẩm.

Mọi thay đổi work factor cần security review và version hóa. Không điều chỉnh tham số theo tải request trong runtime.

## 22. Đọc benchmark khi có nhiều loại password verifier

Trong migration, database có thể chứa:

- Argon2id profile hiện hành.
- bcrypt cost cũ.
- scrypt profile cũ.
- PBKDF2 iteration count legacy.

End-to-end login latency sẽ là hỗn hợp của các cohort. Nếu chỉ nhìn latency tổng, một nhóm legacy có thể bị che bởi số lượng account mới.

Nên phân tích theo:

- Scheme bucket.
- Policy/profile version.
- Hash verify latency.
- Rehash attempted/succeeded/skipped.
- CAS conflict.
- Error/unavailable.

Không gắn account ID, email hoặc full verifier vào metric label. Để giảm số profile, dùng rehash-on-login sau verify đúng và đặt deadline cho legacy. Account dormant có thể cần recovery/reset; không thể tạo verifier chuẩn mới từ hash cũ nếu không có password candidate.

## 23. Sai lầm thường gặp khi đọc benchmark

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| Chọn KDF có mean thấp nhất | Mean che tail latency và không đo security | Đọc p50/p95/p99 và baseline |
| So tham số trực tiếp giữa thuật toán | Cost parameter khác đơn vị/semantics | So profile đã được review trên cùng workload |
| Chỉ đo một request | Không thấy biến động và contention | Warm-up, nhiều batch, randomized order |
| Chỉ đo hash creation | Login chủ yếu cần verify | Đo hash, verify và end-to-end riêng |
| Chỉ đo verify đơn lẻ | Không thấy saturation | Tăng concurrency theo từng mức |
| Bỏ timeout/reject khỏi kết quả | Làm đẹp throughput giả tạo | Ghi tất cả lỗi, reject và timeout |
| Không ghi CPU quota | Kết quả không thể tái lập | Ghi hardware/cgroup/runtime |
| Chỉ ghi memory cost cấu hình | Không biết peak RSS thật | Đo RSS và memory pressure |
| Dùng laptop để dự đoán production | Hardware và quota khác | Benchmark trên hạ tầng mục tiêu |
| Dùng closed-loop duy nhất | Có thể che offered load và coordinated omission | Bổ sung open-loop test có giới hạn |
| Không tách queue time | Quy nguyên nhân latency sai | Đo queue và KDF service time riêng |
| Coi throughput cao là an toàn | Có thể do work factor yếu hơn | Giữ security baseline cố định |
| Bỏ qua password đúng/sai | Có thể che timing branch | Đo cả match và mismatch |
| Trộn legacy cohort | Kết quả không đại diện profile nào | Phân tầng theo scheme/version |
| Bỏ qua rehash | Login thành công có thể chạy KDF thứ hai | Đo rehash riêng và end-to-end |
| Chạy benchmark khi service còn noisy | Kết quả dao động khó giải thích | Isolate, warm-up, lặp lại |
| Chỉ nhìn CPU | Argon2id/scrypt có thể bị giới hạn RAM | Đo CPU và memory cùng lúc |
| Tối ưu bằng cách giảm cost runtime | Làm yếu verifier và tạo profile không nhất quán | Policy change có phê duyệt, không adaptive downgrade |

## 24. Mẫu báo cáo benchmark

Một báo cáo có thể dùng cấu trúc:

| Trường | Nội dung cần ghi |
| --- | --- |
| Mục tiêu | Quyết định cần hỗ trợ: chọn profile, capacity hoặc regression |
| Environment | CPU, core, RAM, OS/kernel, container quota, region |
| Runtime | Ngôn ngữ, version, native backend và thư viện |
| KDF profile | Algorithm, tham số đầy đủ, salt/output format |
| Operation | Hash, verify match, verify mismatch hoặc end-to-end |
| Workload | Input synthetic, request mix, account cohort |
| Load model | Closed/open-loop, arrival rate, concurrency |
| Method | Warm-up, sample count, batch count, randomization, quantile method |
| Latency | p50, p90, p95, p99, p99.9, mean |
| Statistical confidence | Confidence interval, spread giữa các batch và giới hạn mẫu |
| Throughput | Completed ops/s và offered load |
| Resources | CPU, throttling, peak RSS, memory pressure |
| Stability | Errors, rejects, timeouts, OOM, retry |
| Interpretation | Bottleneck, saturation point, trade-off |
| Decision | Pass/fail theo SLO và security baseline |
| Limitations | Khác biệt môi trường, profile không tương đương, mẫu chưa đủ |

Không đưa password, verifier đầy đủ, salt, pepper, session token hoặc account PII vào báo cáo. Dùng fixture synthetic và profile identifier.

## 25. Ma trận kiểm thử benchmark

| Ca kiểm thử | Chỉ số cần đọc | Kỳ vọng |
| --- | --- | --- |
| Hash Argon2id | Latency, RSS, CPU | Tạo verifier trong resource budget |
| Verify Argon2id match/mismatch | p50/p95/p99 | Không có nhánh compare bất thường |
| Hash/verify bcrypt | Latency, CPU, cost | Ghi đúng cost và semantics input |
| Hash/verify scrypt | RSS, CPU, N/r/p | Không vượt memory cap |
| Hash/verify PBKDF2 | CPU, iterations, latency | Ghi đúng PRF và iteration count |
| Concurrency 1 | Service time, throughput | Baseline đơn worker |
| Concurrency tăng dần | Throughput, p99, RSS | Xác định saturation point |
| Queue đầy | Queue wait, reject rate | Bounded queue/admission hoạt động |
| CPU throttling | CPU time, p95/p99 | Phát hiện quota bottleneck |
| Memory pressure | RSS, OOM, swap | Không vượt resource limit |
| Hash vs verify | Hai latency distribution riêng | Không trộn operation |
| End-to-end login | Span durations, p95/p99 | Tách DB/KDF/MFA/session |
| Rehash-on-login | Verify + hash + CAS | Xác định chi phí KDF thứ hai |
| Legacy cohorts | Scheme/profile buckets | Không che nhóm chậm hoặc lỗi |
| Open-loop load | Offered/completed rate, queue | Phát hiện overload và coordinated omission |
| Closed-loop load | Concurrent clients, latency | Đánh giá user concurrency |
| Timeout/error | Error rate và latency | Không bỏ mẫu thất bại |
| Nhiều batch | Spread/CI | Kết quả có thể tái lập |
| Release regression | So baseline | Phát hiện thay đổi bất thường |
| Failover/scale-out | Capacity, downstream latency | Không vượt global budget |

## 26. Tình huống tự đánh giá

### Tình huống A — p50 tốt, p99 xấu

Profile A có p50 100 ms và p99 900 ms. Profile B có p50 125 ms và p99 180 ms.

**Câu hỏi:** Profile nào nên được điều tra trước?

**Gợi ý trả lời:** Profile A có tail latency lớn dù median tốt. Kiểm tra queue, CPU throttling, memory pressure và outlier. Nếu SLO đặt p99, Profile B có thể phù hợp hơn dù p50 chậm hơn.

### Tình huống B — PBKDF2 throughput cao nhất

PBKDF2 đạt 12 ops/s, Argon2id đạt 6 ops/s trong benchmark đơn worker.

**Câu hỏi:** Có thể kết luận PBKDF2 tốt hơn không?

**Gợi ý trả lời:** Không. Profile không chứng minh mức chống tấn công tương đương; cần security baseline, hardware, concurrency, memory/CPU và workload. Throughput là một chỉ số vận hành.

### Tình huống C — Argon2id OOM khi tăng concurrency

Latency đơn worker tốt, nhưng 16 worker làm pod OOM.

**Câu hỏi:** Nên giảm memory cost ngay?

**Gợi ý trả lời:** Không. Đo peak RSS, tính RAM budget/headroom, giới hạn concurrency, admission control và scale capacity. Chỉ thay work factor qua policy review.

### Tình huống D — Verify nhanh nhưng login chậm

KDF verify p50 140 ms, end-to-end login p50 600 ms.

**Câu hỏi:** Bottleneck ở đâu?

**Gợi ý trả lời:** Không thể suy ra chỉ từ hai số. Đo DB lookup, queue wait, KMS, MFA, session store và network riêng; phân rã tổng latency.

### Tình huống E — Bỏ timeout khỏi bảng

Một benchmark có 1.000 request, 100 timeout nhưng report chỉ tính 900 request thành công.

**Câu hỏi:** Báo cáo có đáng tin?

**Gợi ý trả lời:** Không. Đã che mất 10% lỗi và làm throughput/latency nhìn tốt hơn. Phải ghi offered load, completed, reject, timeout và error rate.

### Tình huống F — So laptop với production

Laptop chạy PBKDF2 nhanh hơn Argon2id, production server lại có memory bandwidth khác và CPU quota thấp.

**Câu hỏi:** Có thể chọn thuật toán từ kết quả laptop?

**Gợi ý trả lời:** Không. Benchmark trên phần cứng/runtime và quota gần production; ghi rõ môi trường và lặp lại.

### Tình huống G — Rehash bị bỏ quên

Login legacy verify mất 100 ms, nhưng khi rehash thì thêm 150 ms. Nhóm chỉ báo cáo verify latency.

**Câu hỏi:** Báo cáo thiếu gì?

**Gợi ý trả lời:** Chi phí rehash và end-to-end login. Cần đo verify, hash creation, CAS update và tần suất rehash riêng.

### Tình huống H — Closed-loop che overload

Load generator chỉ gửi request tiếp theo sau khi response hoàn tất. Khi server chậm, offered load tự giảm.

**Câu hỏi:** Cần bổ sung gì?

**Gợi ý trả lời:** Open-loop test có giới hạn để kiểm tra arrival rate dự kiến, ghi offered/completed rate và tránh coordinated omission.

## 27. Checklist đọc và phê duyệt benchmark

1. **Mục tiêu rõ:** benchmark hỗ trợ chọn profile, capacity hay regression?
2. **Security baseline cố định:** profile nào đã được phê duyệt trước khi đo?
3. **Đúng operation:** hash, verify match, verify mismatch và end-to-end tách riêng.
4. **Profile đầy đủ:** algorithm, cost, salt/output, version thư viện.
5. **Environment đầy đủ:** CPU, core, RAM, OS, container quota và region.
6. **Latency distribution:** p50, p90, p95, p99 và p99.9 khi cần.
7. **Throughput:** completed ops/s và offered load.
8. **Concurrency:** đo từ thấp tới saturation, không chỉ một điểm.
9. **Queue/service time:** tách thời gian chờ và thời gian KDF.
10. **CPU:** utilization, throttling và worker utilization.
11. **Memory:** peak RSS, memory pressure, swap và OOM.
12. **Error accounting:** ghi timeout, reject, mismatch và unavailable riêng.
13. **Methodology:** warm-up, randomization, nhiều batch và clock monotonic.
14. **Load model:** hiểu open-loop/closed-loop và coordinated omission.
15. **Workload thật:** tỷ lệ login, reset, signup, rehash và legacy cohort.
16. **So sánh đúng:** không so trực tiếp cost parameter khác thuật toán.
17. **Không downgrade:** không chọn profile yếu hơn chỉ để đạt latency.
18. **Tính tái lập:** report có version/config và giới hạn kết luận.
19. **Bảo vệ dữ liệu:** chỉ dùng password synthetic, không xuất verifier/secret.
20. **Quyết định có căn cứ:** đạt cả security baseline, SLO và resource budget.

**Đọc kết quả benchmark là đọc cả phân bố latency, throughput, concurrency, CPU, RAM và lỗi trong đúng bối cảnh workload.** Hãy đo hash, verify và end-to-end login riêng; xem p95/p99 cùng saturation point; phân biệt queue wait với KDF service time; và so sánh Argon2id, bcrypt, scrypt, PBKDF2 theo profile đã được security review. Một profile chỉ phù hợp khi vừa đạt security baseline vừa nằm trong operational envelope. Benchmark giúp chọn cách triển khai và capacity; nó không phải lý do để giảm work factor hoặc thay thế đánh giá mật mã.
