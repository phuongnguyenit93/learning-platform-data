# Benchmark concurrency

Password hashing cần chủ đích tiêu tốn CPU và, với Argon2id hoặc scrypt, cả bộ nhớ. Một phép đo chạy tuần tự chỉ cho biết một request đơn lẻ mất bao lâu; nó không cho biết dịch vụ xác thực sẽ hoạt động thế nào khi hàng chục hoặc hàng trăm request cùng xác minh mật khẩu. **Benchmark concurrency** đo hiệu năng và mức sử dụng tài nguyên khi nhiều phép hash/verify chạy đồng thời, từ đó tìm ra vùng tải mà hệ thống vẫn giữ được throughput, tail latency và độ ổn định.

Bài **“Benchmark concurrency”** thuộc chương **Benchmark** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Nội dung hướng dẫn phân biệt concurrency của request với parallelism nội bộ của KDF, thiết kế benchmark lặp lại được, chọn mức đồng thời, đo CPU/RAM/memory bandwidth, đọc p50/p95/p99, phát hiện saturation và áp dụng kết quả vào cấu hình worker pool/admission control cho Argon2id, bcrypt, scrypt và PBKDF2.

> **Nguyên tắc:** Benchmark phải dùng đúng thuật toán, tham số, thư viện, runtime và giới hạn tài nguyên dự kiến triển khai. Tăng concurrency cho đến khi throughput tăng chậm hoặc latency/tài nguyên vượt ngưỡng; vùng vận hành an toàn thường nằm dưới điểm saturation và phải được xác nhận bằng tải đại diện.

## 1. Benchmark concurrency đo điều gì?

Benchmark concurrency trả lời:

- Một instance xử lý được bao nhiêu phép KDF đồng thời?
- Throughput tăng thế nào khi tăng số request chạy cùng lúc?
- RAM tăng theo concurrency ra sao với Argon2id và scrypt?
- CPU có bão hòa, bị throttling hoặc tranh chấp giữa các worker không?
- p95/p99 latency tăng ở mức tải nào?
- Worker pool hoặc semaphore nên giới hạn bao nhiêu phép KDF?
- Một profile KDF có còn đáp ứng SLO khi chạy cùng các profile legacy không?

### 1.1. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Request concurrency | Số request đang được xử lý đồng thời | 40 HTTP login requests in-flight |
| KDF concurrency | Số phép hash/verify password thực sự đang chạy | 24 Argon2id verify operations |
| KDF parallelism | Số lane/worker nội bộ một phép KDF có thể sử dụng | Argon2id parameter `p=2` |

Một request có thể đang chờ DB hoặc rate limiter mà chưa chạy KDF. Ngược lại, một request đăng nhập thành công cần rehash có thể chạy verify rồi hash mới trong cùng luồng. Vì vậy, request concurrency và KDF concurrency không luôn bằng nhau.

### 1.2. Parallelism nội bộ không phải số request

Argon2id có tham số parallelism `p` mô tả mức song song nội bộ của một phép tính. Nếu một server chạy `C` phép Argon2id độc lập, mỗi phép dùng `p` lane, tổng số lane/worker có thể được thư viện lập lịch có thể xấp xỉ `C × p`, nhưng số thread thực tế còn phụ thuộc implementation và runtime.

Không nhầm:

- Tăng `p` thay đổi cách một phép KDF sử dụng CPU.
- Tăng concurrency `C` chạy nhiều phép KDF độc lập cùng lúc.
- Tăng cả hai có thể làm oversubscription, memory pressure và tail latency tăng.

Với bcrypt và PBKDF2, thường không có tham số parallelism nội bộ tương đương Argon2id; concurrency chủ yếu đến từ nhiều phép hash/verify độc lập và thread/worker pool của ứng dụng.

## 2. Vì sao benchmark tuần tự không đủ?

Giả sử một phép Argon2id verify mất 180 ms khi chạy một mình. Không thể kết luận 8 phép đồng thời sẽ hoàn tất trong 180 ms hoặc throughput sẽ là 8/0,18 = 44,4 phép/giây. Khi chạy cùng lúc:

- CPU scheduler chia thời gian giữa các worker.
- Các phép KDF tranh chấp cache và memory bandwidth.
- RAM working set tăng gần theo số phép memory-hard đang chạy.
- Runtime/native library có thể tạo thêm thread.
- Container có thể bị CPU throttling hoặc memory pressure.
- Database, limiter và logging cùng cạnh tranh tài nguyên.

Vì thế, throughput có thể tăng ít hơn tuyến tính, còn p95/p99 latency có thể tăng nhanh khi hệ thống gần saturation.

### 2.1. Một phép chạy lâu hơn không nhất thiết throughput thấp hơn

Concurrency cao có thể làm latency của từng phép tăng, nhưng vẫn tăng tổng số phép hoàn tất mỗi giây cho tới khi tài nguyên bão hòa. Mục tiêu không phải làm từng phép nhanh nhất trong mọi điều kiện; mục tiêu là chọn vùng concurrency cân bằng **throughput, tail latency, RAM và CPU**.

### 2.2. Ví dụ trực quan

Giả sử một benchmark thu được số liệu giả định sau:

| KDF concurrency | Throughput | p50 latency | p99 latency |
| ---: | ---: | ---: | ---: |
| 1 | 5 ops/s | 190 ms | 205 ms |
| 2 | 9 ops/s | 210 ms | 245 ms |
| 4 | 16 ops/s | 240 ms | 330 ms |
| 8 | 25 ops/s | 310 ms | 560 ms |
| 12 | 27 ops/s | 445 ms | 920 ms |
| 16 | 27,5 ops/s | 590 ms | 1.400 ms |

Đây chỉ là dữ liệu minh họa. Từ concurrency 8 lên 16, throughput gần như không tăng nhưng latency xấu đi rõ rệt. Điểm 8 hoặc thấp hơn có thể là vùng vận hành đáng xem xét nếu SLO yêu cầu p99 thấp; quyết định cuối cùng phải dựa trên tải và giới hạn production.

## 3. Workload nào cần benchmark?

Không chỉ benchmark một password cố định và một loại KDF. Dịch vụ thật có thể xác minh nhiều thế hệ hash, thực hiện rehash hoặc xử lý account không tồn tại.

### 3.1. Các loại operation

| Operation | Công việc KDF | Ghi chú |
| --- | --- | --- |
| Hash password mới | Hash | Signup, password change, reset |
| Verify password đúng | Verify | Login thành công |
| Verify password sai | Verify | Vẫn phải chạy KDF trước khi kết luận mismatch |
| Rehash-on-login | Verify + hash mới | Chỉ sau khi password cũ MATCH |
| Dummy verify | Verify một hash giả đã chuẩn bị | Có thể dùng trong chính sách chống timing enumeration |
| Legacy verify | Verify hash bcrypt/scrypt/PBKDF2 hoặc profile cũ | Cần benchmark riêng |

### 3.2. Workload mix thực tế

Ví dụ workload test:

- 75% login verify bằng Argon2id profile hiện tại.
- 15% verify bcrypt/PBKDF2 legacy.
- 5% login thành công cần rehash.
- 3% signup hoặc reset tạo hash mới.
- 2% password mismatch.

Các tỷ lệ này chỉ minh họa. Hãy lấy aggregate từ telemetry an toàn, loại bỏ dữ liệu định danh và không ghi password/hash vào benchmark input hoặc report.

### 3.3. Hash và verify phải đo riêng

Không mặc định hash và verify có cùng performance. Một số thư viện dùng cùng KDF core, nhưng API, encoding, allocation, salt generation hoặc cách parse encoded hash có thể khác.

Đo riêng:

- Hash mới theo profile mục tiêu.
- Verify hash được tạo từ chính thư viện/format dự kiến.
- Verify từng profile legacy.
- Rehash path bao gồm verify, hash mới và cập nhật DB/CAS.
- End-to-end login nếu cần đánh giá trải nghiệm.

### 3.4. Password input trong benchmark

Dùng password giả được tạo cho test. Độ dài input nên bao phủ các nhóm phù hợp với policy: ngắn hợp lệ, passphrase dài, Unicode và trường hợp gần giới hạn kỹ thuật. Không dùng password người dùng thật.

Với bcrypt, cần đưa behavior giới hạn input dài vào test; nhiều implementation chỉ xử lý tối đa 72 byte theo semantics riêng. Không để benchmark vô tình đo một wrapper pre-hash khác production.

## 4. Các chỉ số phải thu thập

### 4.1. Throughput

Throughput là số KDF operation hoàn tất trong một đơn vị thời gian:

\[
X=\frac{\text{completed KDF operations}}{\text{measurement duration}}.
\]

Đếm operation hoàn tất, không chỉ request đã nhận hoặc worker đã bắt đầu. Tách success, mismatch, error và rejection.

### 4.2. Latency percentiles

Đo phân bố latency thay vì chỉ đo mean:

- **p50:** một nửa operation hoàn tất không chậm hơn giá trị này.
- **p95:** 95% operation hoàn tất không chậm hơn giá trị này.
- **p99:** 99% operation hoàn tất không chậm hơn giá trị này.
- **Max:** giá trị lớn nhất trong mẫu, nhạy với outlier và sample size.

Với login, p95/p99 thường quan trọng vì một số request chậm có thể làm người dùng retry, gây thêm tải và tạo vòng lặp quá tải.

### 4.3. CPU

Thu thập:

- CPU utilization tổng và theo process/container.
- CPU time cho KDF worker.
- CPU throttling và quota.
- Run queue/context switching nếu có thể.
- CPU frequency/thermal throttling trên môi trường benchmark.

CPU 100% không luôn có nghĩa throughput tốt; có thể là oversubscription, spin, contention hoặc worker làm việc không hiệu quả.

### 4.4. Memory

Thu thập:

- RSS/working set của process.
- Container/cgroup memory usage và limit.
- Peak memory trong suốt bài test.
- Swap/page faults nếu môi trường cho phép.
- OOM kill và allocation failure.

Argon2id/scrypt có thể làm RAM tăng đáng kể khi concurrency tăng. Không chỉ đo memory sau khi test kết thúc vì peak có thể đã xảy ra giữa bài test.

### 4.5. Queue và admission

Nếu ứng dụng có semaphore/worker pool, đo:

- Số phép KDF in-flight.
- Queue depth.
- Queue wait p50/p95/p99.
- Timeout, reject và admission failure.
- Thời gian từ HTTP request đến lúc bắt đầu KDF.

Tách queue wait khỏi KDF execution latency để biết bottleneck nằm ở admission hay ở thuật toán.

## 5. Đo concurrency theo từng bước

Không nhảy ngay từ concurrency 1 lên một giá trị lớn. Tăng theo các nấc có kiểm soát, quan sát throughput, latency và memory.

### 5.1. Ma trận mức đồng thời

Một ma trận khởi đầu có thể là:

| Run | KDF concurrency mục tiêu |
| --- | ---: |
| Baseline | 1 |
| Low | 2 |
| Moderate | 4 |
| Medium | 8 |
| High | 12 |
| Stress | 16 hoặc theo giới hạn môi trường test |

Các giá trị này không phải khuyến nghị production. Nếu mỗi phép Argon2id dùng nhiều RAM, có thể phải bắt đầu thấp hơn; nếu bcrypt/PBKDF2 CPU-bound, số concurrency cần dựa trên CPU cores và benchmark.

### 5.2. Tăng concurrency có kiểm soát

Ở mỗi mức:

1. Khởi động hệ thống và warm-up.
2. Chạy một workload cố định trong khoảng đo đủ dài.
3. Thu throughput, p50/p95/p99, CPU, peak RSS, queue và lỗi.
4. Lặp lại để đánh giá độ biến thiên.
5. Chỉ tăng mức tiếp theo khi không vi phạm memory safety hoặc giới hạn vận hành.
6. Dừng khi throughput gần như không tăng, tail latency vượt SLO hoặc tài nguyên tiến sát limit.

Không tiếp tục tăng concurrency sau OOM chỉ để tìm “đỉnh” cao hơn. Đặt giới hạn test và dừng an toàn trước ngưỡng có thể làm hỏng máy/cluster.

### 5.3. Chạy warm-up và measurement phase riêng

Tách:

- **Startup:** nạp runtime/native library, tạo pool và kết nối.
- **Warm-up:** làm nóng code path/cache/JIT nếu runtime có.
- **Measurement:** thu mẫu ổn định.
- **Cool-down:** đợi backlog hoàn tất và ghi nhận lỗi còn lại.

Không gộp startup latency vào KDF latency nếu mục tiêu là đo phép KDF. Nhưng với benchmark end-to-end cold start hoặc autoscaling, startup cần được đo thành một kịch bản riêng.

### 5.4. Lặp lại và báo độ biến thiên

Chạy nhiều lần trong điều kiện tương đương. Nếu throughput hoặc p99 dao động mạnh, tìm nguyên nhân như noisy neighbor, CPU frequency, GC, memory pressure hoặc load generator. Báo median và khoảng biến thiên giữa các run, không chỉ chọn lần đẹp nhất.

## 6. Concurrency và RAM của Argon2id

Argon2id là KDF memory-hard. Khi mỗi phép verify yêu cầu một vùng nhớ lớn, số phép chạy đồng thời quyết định working set tổng.

### 6.1. Ước lượng bộ nhớ

Nếu profile dùng `m` KiB, working memory theo tham số cho một phép xấp xỉ:

\[
M_{\mathrm{one}}\approx\frac{m}{1024}\ \text{MiB}.
\]

Với `C` phép độc lập chạy đồng thời:

\[
M_{\mathrm{KDF}}\approx C\times M_{\mathrm{one}}.
\]

Ví dụ profile dùng `m=65536 KiB` tương đương khoảng 64 MiB cho mỗi phép. Nếu concurrency là 12, working memory theo tham số xấp xỉ 768 MiB. RSS tiến trình thực tế còn có allocator, runtime, worker stack, buffers và các dịch vụ khác.

### 6.2. Ma trận memory

| Argon2id concurrency | Working memory nếu mỗi phép ~64 MiB |
| ---: | ---: |
| 1 | 64 MiB |
| 2 | 128 MiB |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 12 | 768 MiB |
| 16 | 1.024 MiB |
| 24 | 1.536 MiB |
| 32 | 2.048 MiB |

Đây là phép nhân working memory danh nghĩa. Không đặt semaphore bằng RAM tổng chia cho 64 MiB vì sẽ không còn chỗ cho OS/runtime và các workload khác.

### 6.3. Phân biệt concurrency và Argon2 parallelism

Hai biến cần điều chỉnh độc lập trong benchmark:

- `C`: số phép Argon2id độc lập đang chạy.
- `p`: số lane/parallelism nội bộ của mỗi phép.

Ví dụ so sánh:

| Kịch bản | Phép KDF đồng thời | `p` mỗi phép | Ý nghĩa |
| --- | ---: | ---: | --- |
| A | 8 | 1 | Nhiều phép, mỗi phép ít lane |
| B | 8 | 2 | Cùng số phép, tăng lane nội bộ |
| C | 4 | 2 | Ít phép hơn nhưng mỗi phép nhiều lane |
| D | 16 | 1 | Nhiều phép độc lập, cần RAM cao hơn |

Các kịch bản này có thể có throughput, latency và CPU scheduling rất khác. Không suy ra kịch bản B có số thread chính xác gấp đôi A; thư viện có thể dùng pool nội bộ hoặc cách lập lịch khác.

### 6.4. Kiểm tra memory pressure

Khi concurrency tăng, quan sát:

- Peak RSS và container working set.
- Page fault, swap và memory reclaim.
- Allocation latency hoặc lỗi cấp phát.
- OOM kill/restart.
- p99 KDF latency khi memory bandwidth bị tranh chấp.

Nếu RAM gần limit, throughput có thể giảm trước khi tiến trình bị OOM do memory reclaim và paging. Benchmark phải dừng ở giới hạn an toàn đã đặt.

## 7. Concurrency cho scrypt, bcrypt và PBKDF2

### 7.1. Scrypt

Scrypt cũng memory-hard. Working memory chính cho một ROMix instance thường tỷ lệ với:

\[
M\approx128Nr\ \text{bytes}.
\]

Trong đó `N`, `r` và `p` là tham số cost/parallelization. Tổng memory và mức song song thực tế phụ thuộc implementation; `p` có thể làm nhiều ROMix work chạy đồng thời hoặc tuần tự. Đo peak RSS ở từng mức concurrency thay vì giả định một hệ số cố định.

Benchmark nên bao gồm:

- Một profile scrypt cố định và hợp lệ.
- Nhiều giá trị concurrency độc lập.
- Mức `p` dự kiến dùng trong production.
- Peak RSS, CPU, throughput và p99.
- Trường hợp nhiều profile legacy cùng tồn tại.

### 7.2. Bcrypt

Bcrypt chủ yếu tạo tải CPU. Cost tăng một đơn vị thường làm công việc tăng gần gấp đôi theo định nghĩa bcrypt. Khi tăng concurrency:

- CPU utilization có thể tăng đến giới hạn core/quota.
- Worker oversubscription làm context switch và p99 tăng.
- Throughput có thể đạt plateau khi CPU đã bão hòa.
- Các tác vụ ứng dụng khác có thể bị đói CPU.

Benchmark từng cost profile legacy và profile mới. Không chỉ benchmark cost mục tiêu nếu database còn nhiều record cost khác.

### 7.3. PBKDF2-HMAC

PBKDF2 chủ yếu tiêu thụ CPU theo số iterations và PRF. Khi tăng concurrency, đo:

- CPU time/operation.
- Throughput theo iterations.
- CPU throttling và run queue.
- Tail latency khi các worker cạnh tranh.
- Ảnh hưởng của hardware acceleration nếu môi trường có hỗ trợ.

### 7.4. So sánh resource profile

| KDF | Tài nguyên thường chi phối | Chỉ số quan trọng khi tăng concurrency |
| --- | --- | --- |
| Argon2id | RAM, CPU, memory bandwidth | Peak RSS, p95/p99, throughput, OOM |
| scrypt | RAM, CPU | Peak RSS, p95/p99, throughput |
| bcrypt | CPU | CPU saturation, context switch, throughput |
| PBKDF2-HMAC | CPU | CPU time, throughput, throttling |

Đây là đặc tính tổng quát, không phải quy tắc tuyệt đối. Implementation, tham số, phần cứng và runtime có thể làm bottleneck khác đi.

## 8. CPU, memory bandwidth, cache và NUMA

### 8.1. CPU utilization không kể hết câu chuyện

CPU-bound KDF như bcrypt/PBKDF2 có thể làm core bận liên tục. Nhưng một benchmark CPU 100% có thể phản ánh:

- Throughput hữu ích cao.
- Quá nhiều worker tranh chấp CPU.
- Context switching lớn.
- Thread nội bộ bị oversubscribe.
- CPU quota/throttling của container.

Đọc CPU utilization cùng throughput, p99, run queue và throttling.

### 8.2. Memory bandwidth

Argon2id và scrypt truy cập vùng nhớ lớn. Nhiều phép chạy cùng lúc có thể tranh chấp memory bandwidth và cache. Dù còn RAM, throughput vẫn có thể không tăng tuyến tính vì memory controller đã gần bão hòa.

Quan sát:

- Throughput khi concurrency tăng.
- p95/p99 khi memory working set vượt cache.
- Memory bandwidth counters nếu phần cứng/công cụ hỗ trợ.
- NUMA locality và remote memory access.

Không lấy CPU core count làm dự báo duy nhất cho KDF memory-hard.

### 8.3. Cache effects

Một benchmark lặp đi lặp lại trên cùng một input có thể tạo điều kiện cache khác workload thật. KDF có working set lớn, nhưng allocator, salt generation, encoded hash parsing và code path vẫn có thể chịu ảnh hưởng cache.

Dùng test fixtures đa dạng và không giả định cùng một password/salt sẽ đại diện cho mọi người dùng. Tuy nhiên, không cần tạo password thật hay ghi credential vào log.

### 8.4. NUMA

Trên máy nhiều socket/NUMA node, memory được gắn với các node phần cứng. Worker chạy trên CPU ở node này nhưng cấp phát hoặc truy cập memory ở node khác có thể có latency/bandwidth khác.

Benchmark nên ghi:

- CPU affinity và NUMA topology.
- Container CPU/memory placement nếu được cấu hình.
- First-touch/allocation behavior.
- Kết quả khi worker được pin và không pin (nếu môi trường production tương ứng).

Không pin thread một cách tùy tiện rồi coi kết quả là đại diện production. Chỉ thay affinity khi hiểu rõ scheduler và deployment topology.

## 9. Fixed concurrency và fixed arrival rate

Hai cách tạo tải trả lời hai câu hỏi khác nhau.

### 9.1. Fixed concurrency (closed-loop)

Load generator giữ một số worker cố định. Khi một operation hoàn tất, worker đó gửi operation tiếp theo. Đây là cách dễ kiểm soát số operation đồng thời và hữu ích để tìm throughput tại từng concurrency.

Ví dụ:

```text
workers = 8
repeat until duration elapsed:
    submit one KDF operation
    wait for completion
    submit next operation
```

Ưu điểm:

- Dễ đặt giới hạn concurrency.
- Phù hợp khảo sát throughput theo nấc.
- Dễ xác định vùng plateau.

Hạn chế:

- Khi server chậm, load generator tự giảm tốc.
- Có thể che backlog/latency mà một hệ thống nhận arrival rate cố định sẽ gặp.
- Nếu không ghi latency đúng cách, có nguy cơ coordinated omission.

### 9.2. Fixed arrival rate (open-loop)

Load generator phát request theo lịch đến định trước, bất kể request trước đã hoàn tất hay chưa. Cách này gần với câu hỏi “nếu hệ thống nhận 100 KDF/s, điều gì xảy ra?”.

```text
target_arrival_rate = 100 operations/second
for each scheduled arrival:
    submit operation at scheduled time
record:
    completed, rejected, timed_out, dropped
    queue_wait and end_to_end_latency
```

Ưu điểm:

- Mô phỏng arrival rate mục tiêu.
- Phát hiện queue growth và overload.
- Giúp đo SLO dưới tải ổn định hoặc burst.

Hạn chế:

- Phải giới hạn backlog của load generator.
- Cần ghi rõ request bị drop/reject/timeout.
- Cần bảo đảm load generator đủ mạnh để phát tải.

### 9.3. Dùng cả hai

Một quy trình tốt:

1. Fixed concurrency để dựng đường cong throughput/latency.
2. Chọn vùng concurrency ứng viên dưới saturation.
3. Fixed arrival rate để xác minh ở tải dự kiến và burst.
4. Failure test để xem hệ thống còn giữ SLO khi mất node hoặc dependency.

Không dùng kết quả closed-loop duy nhất để khẳng định hệ thống chịu được một arrival rate production cố định.

## 10. Coordinated omission và cách tránh

Coordinated omission xảy ra khi load generator ngừng gửi request trong lúc hệ thống chậm, khiến các khoảng thời gian lẽ ra phải có request đến không được tính vào histogram. Kết quả có thể làm latency trông tốt hơn thực tế.

Ví dụ, nếu client chỉ gửi request mới sau khi request cũ hoàn tất, khi server chậm từ 200 ms lên 2 giây, số request phát ra giảm. Histogram chỉ chứa các request đã được gửi, không phản ánh toàn bộ độ trễ mà một lịch arrival cố định sẽ tạo ra.

### 10.1. Biện pháp

- Dùng open-loop/arrival-rate generator cho kiểm tra SLO.
- Ghi scheduled arrival time và actual completion time.
- Đếm dropped, rejected, timed-out và not-sent requests.
- Dùng histogram có correction phù hợp nếu công cụ hỗ trợ.
- Theo dõi queue depth và queue wait.
- Không loại bỏ outlier mà không ghi rõ quy tắc.

### 10.2. Không để load generator thành bottleneck

Một load generator duy nhất có thể cạn CPU/network trước auth service. Khi đó throughput đo được là giới hạn của generator.

Kiểm tra:

- CPU/RAM/network của generator.
- Số connection và file descriptors.
- Client-side queue và scheduler delay.
- Có cần nhiều generator hoặc phân phối tải không.
- Đồng bộ thời gian giữa generator và server.

## 11. Thiết kế benchmark có thể tái lập

Mỗi benchmark phải ghi đủ bối cảnh để người khác lặp lại và so sánh được.

### 11.1. Cố định môi trường

Ghi lại:

- CPU model, số core/vCPU và memory.
- OS/kernel, container runtime và cgroup limits.
- Runtime/language version.
- KDF library/version và native backend.
- Hash scheme/profile/parameters.
- Worker pool, semaphore và thread settings.
- CPU quota/affinity, NUMA placement nếu liên quan.
- Database/Redis/KMS dependencies nếu benchmark end-to-end.

### 11.2. Cố định workload

Ghi:

- Hash hay verify.
- Password input length/character classes (dùng dữ liệu giả).
- Hash profile và tỷ lệ scheme legacy.
- Operation mix.
- Concurrency hoặc arrival rate.
- Warm-up, measurement duration và số lần lặp.
- Timeout/retry/reject policy.

### 11.3. Cố định điều kiện đo

- Chạy trong môi trường không có workload cạnh tranh không kiểm soát.
- Theo dõi nhiệt độ/frequency scaling nếu phần cứng bị ảnh hưởng.
- Không chạy nhiều benchmark KDF chồng lấn trên cùng node.
- Ghi nhận các lần chạy bị nhiễu và lý do loại khỏi so sánh.
- Dùng cùng cách tính latency/throughput giữa các phiên bản.

### 11.4. Báo cáo phải tách kết quả và giả định

Không trộn số đo thực với số ước lượng. Mỗi bảng cần chỉ rõ:

- Giá trị đo trực tiếp.
- Công thức suy ra.
- Giả định và giới hạn.
- Phiên bản môi trường.
- Thời điểm chạy và người chịu trách nhiệm.

## 12. Benchmark worker pool và semaphore của ứng dụng

Benchmark KDF library trực tiếp cho biết giới hạn thuật toán trên máy. Nhưng ứng dụng thật còn có worker pool, semaphore, queue, request timeout và dependency. Cần đo cả hai lớp.

### 12.1. Library microbenchmark

Mục đích:

- Đo hash/verify thuần với input và profile cố định.
- So sánh các mức concurrency độc lập.
- Đo RAM/CPU của KDF.
- Tìm saturation của thư viện/phần cứng.

Không bao gồm DB, HTTP, rate limiter hoặc session store.

### 12.2. Application benchmark

Mục đích:

- Đo thời gian từ khi request vào tới khi trả response.
- Đo queue wait và semaphore admission.
- Xác minh timeout, retry, reject và cancellation.
- Đo tương tác DB/Redis/KMS và worker pool.
- Kiểm tra request không giữ DB connection trong suốt KDF nếu thiết kế không cần.

Kết quả application benchmark thường thấp hơn microbenchmark vì có thêm overhead. Sự khác biệt này là thông tin hữu ích, không phải sai số cần xóa bỏ.

### 12.3. Pseudocode semaphore

Ví dụ minh họa logic admission, không gắn với một thư viện cụ thể:

```text
async function verifyWithAdmission(encodedHash, password):
    permit = await kdfSemaphore.acquire(timeout = maxQueueWait)
    if permit unavailable:
        return OVERLOADED

    try:
        return passwordKdf.verify(encodedHash, password)
    finally:
        kdfSemaphore.release(permit)
```

Trong ứng dụng thực:

- Semaphore phải giới hạn đúng resource profile, không chỉ số HTTP handler.
- Timeout admission và timeout request cần phối hợp.
- Permit phải được release cả khi exception/cancellation.
- Không giữ permit trong lúc chờ DB/MFA nếu KDF chưa chạy.
- Không để cancellation bỏ dở native KDF rồi giải phóng permit quá sớm khi phép tính vẫn đang chạy.

### 12.4. Queue wait và KDF duration phải tách biệt

Ví dụ:

\[
T_{\mathrm{total}}=
T_{\mathrm{validation}}+
T_{\mathrm{queue}}+
T_{\mathrm{KDF}}+
T_{\mathrm{DB}}+
T_{\mathrm{response}}.
\]

Nếu login latency tăng nhưng `T_KDF` ổn định và `T_queue` tăng, vấn đề là admission/concurrency. Nếu cả KDF duration tăng khi concurrency tăng, có thể đã tới contention/saturation của CPU/RAM. Nếu DB time tăng, cần xem connection pool/lock/replica.

## 13. Xác định saturation knee

**Saturation knee** là vùng mà tăng thêm concurrency chỉ mang lại rất ít throughput nhưng làm latency hoặc tài nguyên tăng nhanh.

### 13.1. Đường cong throughput

Một dạng hành vi thường gặp:

1. **Low concurrency:** thêm worker làm throughput tăng gần tuyến tính.
2. **Approaching saturation:** throughput vẫn tăng nhưng ít hơn mức tăng concurrency.
3. **Saturation:** throughput gần plateau; p95/p99 tăng nhanh.
4. **Overload:** queue, timeout, memory pressure hoặc throttling tăng; throughput có thể giảm.

Không có một con số concurrency cố định cho mọi máy. Điểm knee phụ thuộc KDF profile, hardware, runtime và workload mix.

### 13.2. Dấu hiệu nhận biết

- Throughput tăng rất ít khi concurrency tăng một nấc.
- p95/p99 tăng nhanh hơn p50.
- CPU throttling hoặc run queue tăng.
- RAM/working set tiến sát limit.
- Memory bandwidth/cache contention rõ hơn.
- Queue wait tăng trong khi KDF service time cũng tăng.
- Error, timeout, rejection hoặc OOM xuất hiện.

### 13.3. Chọn concurrency vận hành

Không nhất thiết chọn đúng điểm knee. Thường chọn một mức thấp hơn để có headroom cho burst và dependency. Mức cuối cùng phải đáp ứng:

- SLO latency ở arrival rate mục tiêu.
- RAM/CPU budget trong cả failure scenario.
- Không có OOM, swap storm hoặc sustained throttling.
- Queue wait và reject nằm trong policy.
- Throughput còn dư cho migration/recovery workload đã dự báo.

### 13.4. Ví dụ đọc kết quả

Giả sử:

| Concurrency | Throughput | p99 | Peak RSS |
| ---: | ---: | ---: | ---: |
| 4 | 18 ops/s | 310 ms | 420 MiB |
| 8 | 31 ops/s | 520 ms | 760 MiB |
| 12 | 35 ops/s | 940 ms | 1.100 MiB |
| 16 | 36 ops/s | 1.650 ms | 1.470 MiB |

Từ 12 lên 16, throughput chỉ tăng 1 ops/s trong khi p99 tăng mạnh và RAM gần giới hạn. Nếu SLO p99 là 1 giây, concurrency 12 đã sát ngưỡng; concurrency 8 có thể là lựa chọn ban đầu an toàn hơn. Các số này chỉ là ví dụ, không phải benchmark của một phần cứng cụ thể.

## 14. Benchmark hỗn hợp và legacy profile

Trong quá trình migration, hệ thống thường verify nhiều scheme và cost profile. Benchmark chỉ Argon2id mới có thể bỏ sót tải legacy.

### 14.1. Tách theo scheme và profile

Ghi kết quả theo:

- Scheme: Argon2id, bcrypt, scrypt, PBKDF2.
- Profile ID/version hữu hạn.
- Operation: hash, verify, rehash.
- Outcome: success, mismatch, error.
- Concurrency/arrival-rate level.

Không dùng hash string hoặc account ID làm dimension. Profile ID là metadata do ứng dụng kiểm soát, không phải giá trị tùy ý từ người dùng.

### 14.2. Legacy profile có thể làm latency không đồng nhất

Ví dụ một cluster có:

- Argon2id profile hiện tại.
- Argon2id profile cũ với memory thấp hơn.
- bcrypt cost cũ.
- PBKDF2 iterations cao.

Các profile này có thể có service time và RAM khác nhau. Nếu dùng một semaphore chung, một nhóm operation có thể chiếm permit quá lâu hoặc một profile memory-heavy làm giảm concurrency của profile khác.

Có thể cân nhắc:

- Một semaphore chung với giới hạn tổng tài nguyên.
- Pool riêng cho profile memory-heavy và CPU-heavy.
- Weighted admission theo resource cost.
- Giới hạn riêng cho rehash/bulk operations.

Không tạo pool riêng đến mức tổng concurrency vượt RAM/CPU node. Tổng budget vẫn phải được quản lý ở cấp instance/cluster.

### 14.3. Benchmark rehash path

Rehash-on-login bao gồm verify hash cũ và hash theo profile mới. Cần đo:

- Thời gian verify legacy.
- Thời gian hash mới.
- Tổng latency của login rehash.
- Peak RAM khi verify và hash chạy tuần tự hay song song.
- CAS/database update và conflict.
- Tỷ lệ record cần nâng trong workload.

Nếu verify và hash mới chạy tuần tự, working memory peak có thể gần mức lớn hơn của hai operation cộng overhead; nếu ứng dụng vô tình chạy song song, peak có thể gần tổng hai working set. Benchmark code path thực tế để xác định.

### 14.4. Không chạy rehash song song một cách vô ý

Một request rehash có thể giữ hai KDF permit nếu implementation chạy verify và hash đồng thời. Điều này có thể làm tăng peak memory. Thông thường chỉ cần hash mới **sau khi verify thành công**, và có thể chạy tuần tự để giảm peak. Nếu có lý do tối ưu song song, phải đo và giới hạn riêng.

## 15. Lập lịch benchmark an toàn

Benchmark concurrency có thể làm cạn tài nguyên. Chạy có kiểm soát để tránh ảnh hưởng hệ thống khác.

### 15.1. Môi trường

- Ưu tiên môi trường benchmark/staging cô lập có cấu hình tương đương production.
- Không chạy stress test trên production nếu chưa có kế hoạch được phê duyệt.
- Dùng dữ liệu giả, account test và hash test.
- Đặt memory/CPU quota và giới hạn concurrency của load generator.
- Có người theo dõi OOM, queue, latency và dependency.

### 15.2. Giới hạn dừng

Trước khi chạy, đặt điều kiện dừng:

- RAM chạm ngưỡng an toàn đã định.
- OOM kill hoặc allocation failure.
- p99 vượt ngưỡng test.
- CPU throttling kéo dài.
- Queue vượt giới hạn hoặc request timeout tăng nhanh.
- Load generator hoặc dependency bị bão hòa.

Dừng bài test không đồng nghĩa test thất bại; đó là một điểm dữ liệu về giới hạn an toàn.

### 15.3. Dọn dẹp sau test

- Chờ các phép KDF đang chạy kết thúc hoặc xác nhận worker đã dừng.
- Xóa test account/data theo lifecycle.
- Không để benchmark artifact chứa password hoặc encoded hash thật.
- Lưu report, cấu hình và phiên bản môi trường.
- Khôi phục quota/feature flags nếu test dùng cấu hình tạm.

## 16. Phân tích kết quả và đưa ra quyết định

### 16.1. Đọc theo thứ tự

1. **Tính hợp lệ của test:** load generator có phát đúng arrival rate không? Có request bị bỏ không?
2. **Throughput:** số KDF hoàn tất/s có tăng theo concurrency không?
3. **Latency:** p50/p95/p99 có còn trong SLO không?
4. **Memory:** peak RSS và working set còn headroom không?
5. **CPU:** saturation/throttling/context switching có xảy ra không?
6. **Queue:** queue wait có tăng nhanh hoặc vượt deadline không?
7. **Dependencies:** DB/Redis/KMS/session có trở thành bottleneck không?
8. **Correctness:** verify success/mismatch, rehash và error path vẫn đúng không?

### 16.2. Quyết định sau benchmark

| Quan sát | Hướng xử lý |
| --- | --- |
| Throughput tăng, p99 ổn định, RAM còn dư | Có thể thử nấc concurrency tiếp theo |
| Throughput plateau, p99 tăng | Chọn vùng dưới saturation knee |
| RAM tăng tuyến tính và gần limit | Giảm concurrency hoặc tăng memory capacity; không tự hạ KDF cost |
| CPU throttling cao | Kiểm tra CPU quota, worker count và instance size |
| Queue wait cao, KDF duration ổn định | Tăng admission capacity có kiểm chứng hoặc scale-out |
| KDF duration tăng mạnh theo concurrency | CPU/memory contention; giới hạn concurrency |
| DB time cao, KDF time ổn định | Tối ưu pool/transaction/dependency |
| Legacy profile chiếm tải lớn | Lập kế hoạch migration có giới hạn và đo riêng |
| OOM hoặc allocation failure | Dừng test, giảm concurrency và điều tra memory budget |

### 16.3. Không so hai benchmark khác điều kiện

Không so throughput giữa hai phiên bản nếu khác:

- CPU model hoặc vCPU quota.
- Memory limit.
- Runtime/library version.
- KDF parameters.
- Concurrency/arrival rate.
- Warm-up/sample duration.
- Workload mix.

Nếu buộc phải so, ghi rõ khác biệt và không kết luận rằng thuật toán/library mới tốt hơn chỉ từ một con số.

## 17. Mẫu báo cáo benchmark concurrency

Một báo cáo ngắn nhưng đủ tái lập có thể dùng cấu trúc:

```yaml
benchmark:
  name: auth-kdf-concurrency
  date: "YYYY-MM-DD"
  environment: isolated-staging
  runtime: "language-runtime-version"
  kdf_library: "library-version"
  hardware:
    cpu: "cpu-model"
    vcpu: 8
    memory_limit_mib: 8192
  profile:
    scheme: argon2id
    profile_id: approved-profile-v2
    memory_cost_kib: 65536
    time_cost: 2
    parallelism: 1
  workload:
    operation: verify
    input_set: synthetic
    load_model: fixed_concurrency
    warmup_seconds: 30
    measurement_seconds: 120
    repetitions: 3
  results:
    concurrency: 8
    throughput_ops_per_second: measured-value
    latency_p50_ms: measured-value
    latency_p95_ms: measured-value
    latency_p99_ms: measured-value
    peak_rss_mib: measured-value
    cpu_utilization_percent: measured-value
    rejected: measured-value
    errors: measured-value
  conclusion:
    saturation_observed: false
    candidate_safe_concurrency: pending-review
```

Các giá trị `measured-value`, `pending-review` và thông tin phần cứng phải được thay bằng dữ liệu thực. Không đưa password, encoded hash, salt, token hoặc account identifier vào báo cáo.

## 18. Ma trận benchmark khuyến nghị

Một chương trình benchmark có thể chia thành các nhóm sau:

| Nhóm | Biến thay đổi | Giữ cố định | Mục đích |
| --- | --- | --- | --- |
| Baseline | Concurrency = 1 | KDF profile, runtime, input | Đo cost đơn lẻ |
| Concurrency sweep | 1, 2, 4, 8, ... | Profile, workload, hardware | Dựng throughput/latency curve |
| Memory profile | Argon2id `m` hoặc scrypt `N/r` theo policy | Concurrency có kiểm soát | Đánh giá RAM và memory pressure |
| Parallelism sweep | Argon2id `p` | Số KDF độc lập | Tách ảnh hưởng lane nội bộ |
| CPU profile | bcrypt cost/PBKDF2 iterations | Worker pool và hardware | Đánh giá CPU saturation |
| Mixed legacy | Tỷ lệ scheme/profile | Tổng arrival rate | Đánh giá migration mix |
| Rehash path | Tỷ lệ account cần rehash | Traffic mix | Đo verify + hash + CAS |
| Open-loop | Arrival rate và burst | Profile, environment | Xác minh SLO và queue |
| Failure | Mất worker/node/dependency | Workload đại diện | Xác minh headroom và graceful degradation |

### 18.1. Cấu trúc một run

Mỗi run cần có:

1. ID duy nhất và cấu hình đã version hóa.
2. Kiểm tra môi trường và resource limit.
3. Warm-up.
4. Measurement phase.
5. Cool-down và chờ queue drain có giới hạn.
6. Thu metrics và lỗi.
7. Kiểm tra correctness bằng test account.
8. Lưu report và kết luận.

### 18.2. Thay một biến mỗi lần

Khi tìm nguyên nhân, thay một biến chính mỗi run. Ví dụ nếu cùng lúc đổi `m`, `t`, `p` và concurrency, sẽ khó biết yếu tố nào làm p99 tăng hoặc RAM vượt ngưỡng. Sau khi hiểu từng biến, chạy workload tổng hợp để xác minh tương tác.

### 18.3. Không trộn cold start và steady state

Benchmark steady state và benchmark cold start trả lời hai câu hỏi khác nhau:

- Steady state: throughput/latency khi worker pool đã sẵn sàng.
- Cold start: thời gian instance mới phục vụ request đầu tiên, gồm startup, KMS/client init và warm-up.

Ghi hai kết quả riêng. Autoscaling có thể phụ thuộc cold-start delay ngay cả khi steady-state KDF capacity rất tốt.

## 19. Ví dụ phân tích benchmark

Giả sử một đội đo profile Argon2id cố định trên staging. Kết quả giả định:

| Concurrency | Throughput ops/s | p50 ms | p95 ms | p99 ms | Peak RSS MiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5,0 | 190 | 198 | 205 | 120 |
| 2 | 9,4 | 205 | 225 | 245 | 190 |
| 4 | 16,2 | 235 | 290 | 330 | 330 |
| 8 | 25,1 | 305 | 470 | 560 | 610 |
| 12 | 27,0 | 430 | 780 | 920 | 890 |
| 16 | 27,4 | 570 | 1.180 | 1.400 | 1.170 |

Các số liệu là ví dụ để thực hành phân tích, không phải kết quả benchmark thật hoặc profile khuyến nghị.

### 19.1. Nhận xét

- Throughput tăng từ concurrency 1 đến 8 khá rõ.
- Từ 8 lên 12, throughput tăng ít hơn trong khi p99 tăng đáng kể.
- Từ 12 lên 16, throughput gần plateau, p99 vượt 1 giây.
- Peak RSS tăng theo concurrency và cần đối chiếu memory limit/headroom.

### 19.2. Đề xuất có điều kiện

Nếu SLO p99 là 700 ms và memory budget cho phép 610 MiB cộng overhead, concurrency 8 là ứng viên cần kiểm tra bằng fixed-arrival-rate test. Không chốt production chỉ từ bảng closed-loop này. Tiếp tục kiểm tra:

- Arrival rate peak và burst.
- Rehash/legacy workload.
- N-1 capacity.
- DB/Redis/KMS latency.
- CPU throttling và queue wait.

### 19.3. Khi kết quả không như dự đoán

Nếu throughput giảm khi concurrency tăng:

1. Kiểm tra load generator có đủ capacity.
2. Kiểm tra CPU quota/throttling.
3. Kiểm tra memory reclaim, swap và OOM.
4. Kiểm tra worker pool có tạo thread quá nhiều.
5. Kiểm tra lock contention, allocator và native library.
6. Kiểm tra benchmark có chạy đồng thời với workload khác không.

Không kết luận thuật toán kém chỉ từ một lần chạy bị nhiễu.

## 20. Những lỗi thường gặp khi benchmark concurrency

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ benchmark concurrency 1 | Không biết saturation khi có tải | Sweep nhiều mức đồng thời |
| Nhầm Argon2id `p` với request concurrency | Dự báo sai worker/CPU | Đo độc lập `C` và `p` |
| Chỉ đo throughput | Bỏ qua p99 và trải nghiệm login | Đo histogram latency |
| Chỉ đo CPU | Bỏ qua RAM/memory bandwidth | Đo RSS, working set và memory pressure |
| Dùng fixed concurrency duy nhất | Có thể che coordinated omission | Bổ sung fixed arrival rate |
| Load generator yếu | Kết quả phản ánh generator | Đo tài nguyên generator hoặc phân tán tải |
| Dùng cùng một password thật | Lộ credential và workload thiếu đại diện | Dùng fixture tổng hợp |
| Chỉ benchmark Argon2id mới | Bỏ qua legacy profile | Test mixed workload |
| Không đo rehash path | Đánh giá thấp KDF work/login | Đo verify + hash + CAS |
| Chạy benchmark chồng lấn | Nhiễu kết quả | Cô lập node/run |
| Tăng concurrency tới OOM | Có thể làm hỏng môi trường | Đặt stop conditions |
| So sánh khác phần cứng/runtime | Kết luận sai | Chuẩn hóa môi trường |
| Chỉ chọn lần chạy tốt nhất | Che độ biến thiên | Lặp lại và báo khoảng dao động |
| Bỏ request timeout/drop | Latency trông tốt giả tạo | Đếm toàn bộ scheduled arrivals |
| Queue vô hạn trong harness | Load generator tự hết RAM | Bounded queue và deadline |
| Rehash chạy song song không giới hạn | Peak memory tăng bất ngờ | Tuần tự hóa hoặc admission weighted |
| Không lưu cấu hình run | Không thể tái lập | Version hóa benchmark manifest |

## 21. Bài tập tình huống

### Tình huống A: Argon2id p=1 nhanh hơn p=4 ở concurrency cao

Benchmark thấy p=4 có latency đơn lẻ thấp hơn nhưng throughput cluster giảm khi 16 phép cùng chạy.

**Phân tích:** Parallelism nội bộ có thể tăng cạnh tranh CPU và oversubscription khi nhiều phép KDF độc lập cùng chạy. Đo các cặp `C`/`p`, xem thread count, CPU quota và p99; chọn cấu hình dựa trên workload concurrency thực tế.

### Tình huống B: Throughput tăng nhưng p99 vượt SLO

Tăng concurrency từ 8 lên 12 làm throughput tăng 10%, nhưng p99 tăng gấp đôi.

**Phân tích:** Throughput không phải chỉ số duy nhất. Nếu SLO p99 bị vi phạm, vùng 12 không phù hợp dù tổng ops/s cao hơn. Chọn concurrency thấp hơn hoặc scale-out sau khi kiểm tra dependencies.

### Tình huống C: Peak RSS cao hơn phép tính m × C

Ước lượng Argon2id là 8 × 64 MiB, nhưng RSS đo được cao hơn đáng kể.

**Phân tích:** Công thức chỉ ước lượng working memory KDF. RSS còn runtime, allocator, worker stack, buffers, library overhead và dịch vụ khác. Đo peak RSS/cgroup và cộng headroom; không dùng phép nhân lý thuyết làm limit cuối.

### Tình huống D: Closed-loop báo latency tốt nhưng production timeout

Benchmark dùng 20 worker cố định. Production có arrival rate cố định và burst nên queue tăng.

**Phân tích:** Closed-loop tự giảm tốc khi server chậm. Bổ sung open-loop arrival-rate test, đo queue, dropped/rejected và coordinated omission.

### Tình huống E: Legacy PBKDF2 làm CPU tăng

Argon2id benchmark đạt SLO nhưng sau rollout, một nhóm account PBKDF2 iterations cao khiến CPU tăng.

**Phân tích:** Mixed workload chưa được đo. Tách scheme/profile, benchmark verify legacy và tính tỷ lệ record; migration có admission riêng.

### Tình huống F: Rehash làm peak memory tăng gấp đôi

Code gọi verify và hash mới trong hai task song song sau khi login.

**Phân tích:** Hai KDF có thể giữ working set cùng lúc. Chạy tuần tự sau MATCH nếu phù hợp, hoặc giữ hai permit/weighted budget và benchmark peak memory.

### Tình huống G: Benchmark generator là bottleneck

Server CPU còn 40%, nhưng throughput không tăng dù concurrency load generator đã đạt giới hạn.

**Phân tích:** Kiểm tra CPU/network/connection pool phía generator, phân phối load qua nhiều generator và xác nhận arrival timestamps. Không tăng capacity server dựa trên số liệu generator-bounded.

### Tình huống H: Một benchmark run bị nhiễu

Một run có p99 cao bất thường trong lúc node khác đang chạy compaction.

**Phân tích:** Ghi nhận co-tenancy và loại run khỏi so sánh chỉ khi có tiêu chí loại được định trước. Chạy lại trong môi trường cô lập; không xóa kết quả nhiễu khỏi lịch sử báo cáo.

### Tình huống I: Queue wait cao nhưng KDF duration ổn định

KDF mất 200 ms như cũ nhưng login p99 tăng lên 2 giây.

**Phân tích:** Bottleneck là admission/queue hoặc worker pool. Đo queue wait riêng, xem semaphore limit và arrival rate; điều chỉnh concurrency/scale sau khi xác nhận memory/CPU headroom.

### Tình huống J: Memory-hard KDF làm swap tăng

RAM còn trên dashboard nhưng swap/page fault tăng và p99 kéo dài.

**Phân tích:** Memory pressure có thể xuất hiện trước OOM. Kiểm tra cgroup working set, reclaim, page faults và memory bandwidth; giảm in-flight concurrency hoặc cấp memory phù hợp.

## 22. Ma trận kiểm thử và tiêu chí hoàn tất

| Kịch bản | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| KDF concurrency 1 | Baseline hash/verify | Có p50/p95/p99, throughput và RSS |
| Concurrency sweep | 2, 4, 8, ... | Xác định plateau/knee an toàn |
| Argon2id `p` sweep | Nhiều lane nội bộ | Phân biệt ảnh hưởng p và C |
| Scrypt concurrency | N/r/p profile | RAM/CPU và p99 được đo |
| bcrypt/PBKDF2 concurrency | Cost/iterations legacy | CPU saturation được nhận diện |
| Fixed arrival rate | Tải ổn định và burst | Queue/drop/reject được ghi đầy đủ |
| Rehash mixed workload | Verify legacy + hash mới | Peak RAM và p99 trong budget |
| Memory pressure | Tiến gần ngưỡng dừng | Test dừng an toàn, không OOM ngoài dự kiến |
| CPU quota | Throttling | Kết quả ghi nhận quota thực |
| Generator saturation | Generator CPU/network | Không nhầm giới hạn generator với server |
| Application path | Semaphore/DB/session | Queue wait và dependency time tách biệt |
| Correctness | Password đúng/sai | Outcome xác minh chính xác |
| Privacy | Logs/APM/report | Không có password/hash/salt/token |
| Repeatability | Chạy lặp lại | Có manifest và độ biến thiên |

### 22.1. Acceptance checklist cho một benchmark run

- [ ] Đúng thư viện, runtime, KDF scheme và profile.
- [ ] Đã ghi CPU, RAM, container quota và phiên bản môi trường.
- [ ] Dùng dữ liệu giả, không có credential production.
- [ ] Đã phân biệt request concurrency, KDF concurrency và KDF parallelism.
- [ ] Có warm-up, measurement và repetitions.
- [ ] Đo throughput, p50/p95/p99, CPU, peak RSS, queue và errors.
- [ ] Có fixed-concurrency sweep.
- [ ] Có fixed-arrival-rate test ở mức tải dự kiến.
- [ ] Ghi scheduled, completed, rejected, timeout và dropped requests.
- [ ] Đã test mixed legacy profile và rehash path nếu hệ thống có.
- [ ] Có stop conditions và không vượt giới hạn an toàn.
- [ ] Load generator không phải bottleneck.
- [ ] Báo cáo tách số đo thực với số ước lượng.
- [ ] Có kết luận saturation knee và concurrency ứng viên kèm giới hạn.
- [ ] Không chứa password, encoded hash, salt, token hoặc account ID.

## 23. Checklist triển khai Benchmark concurrency

- [ ] Xác định mục tiêu benchmark: KDF library, application path hay end-to-end login.
- [ ] Chọn operation: hash, verify, mismatch, rehash hoặc workload mix.
- [ ] Ghi rõ Argon2id m/t/p, scrypt N/r/p, bcrypt cost hoặc PBKDF2 PRF/iterations.
- [ ] Phân biệt concurrency của request, KDF operation và parallelism nội bộ.
- [ ] Bắt đầu ở mức đồng thời thấp và tăng theo nấc có kiểm soát.
- [ ] Đo throughput, p50/p95/p99, CPU, RAM/peak RSS, queue wait và errors.
- [ ] Kiểm tra memory bandwidth, cache/NUMA và CPU throttling nếu có liên quan.
- [ ] Dùng fixed concurrency để tìm saturation knee.
- [ ] Dùng fixed arrival rate để xác minh SLO và tránh coordinated omission.
- [ ] Benchmark từng scheme/profile legacy và workload rehash.
- [ ] Tách queue wait, KDF execution, DB time và end-to-end latency.
- [ ] Đặt semaphore/bounded queue theo resource budget, không chỉ số thread.
- [ ] Đặt điều kiện dừng trước OOM, sustained throttling hoặc p99 quá ngưỡng.
- [ ] Cô lập benchmark khỏi production và workload không kiểm soát.
- [ ] Dùng test data tổng hợp; không ghi password/hash/token.
- [ ] Lưu manifest, phiên bản runtime/library, hardware và kết quả lặp.
- [ ] Chọn concurrency vận hành dưới saturation knee và xác minh bằng load test.
- [ ] Re-run sau thay đổi KDF parameters, library, runtime hoặc instance class.

**Kết luận:** **Benchmark concurrency** phải đo cả số phép KDF độc lập và mức song song nội bộ của thuật toán. Với Argon2id/scrypt, RAM và memory bandwidth có thể giới hạn concurrency trước CPU; với bcrypt/PBKDF2, CPU contention và throttling thường cần được chú ý. Dùng **concurrency sweep** để tìm saturation knee, **arrival-rate test** để xác minh SLO, và đo p50/p95/p99 cùng throughput, peak RSS, queue wait và lỗi. Kết quả chỉ có giá trị khi workload, môi trường và điều kiện đo được ghi lại đầy đủ; từ đó mới chọn được worker pool và admission limit giữ hiệu năng ổn định mà không làm suy yếu work factor bảo vệ mật khẩu.
