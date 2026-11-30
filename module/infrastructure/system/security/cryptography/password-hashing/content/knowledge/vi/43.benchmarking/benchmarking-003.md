# Benchmark theo tham số: chọn work factor cho password KDF bằng số liệu thực tế

**Benchmark theo tham số** là quá trình đo thời gian, bộ nhớ và khả năng xử lý của từng cấu hình password KDF trên môi trường triển khai mục tiêu. Mục tiêu là tìm một cấu hình đủ tốn kém đối với kẻ đoán mật khẩu ngoại tuyến, nhưng vẫn đáp ứng latency đăng nhập, giới hạn RAM/CPU và tải đồng thời của dịch vụ.

Không thể chọn work factor chỉ bằng cách nhìn một con số trên blog hoặc chạy một phép đo trên laptop. Cùng một cấu hình Argon2id có thể có latency rất khác giữa máy developer, container bị giới hạn CPU, node production và kiến trúc ARM/x86. Một cấu hình chạy nhanh ở concurrency thấp cũng có thể làm node hết RAM khi nhiều người đăng nhập cùng lúc.

Bài thuộc chương **Benchmark** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **cách thiết kế thí nghiệm, quét tham số, đọc số liệu và chọn cấu hình KDF**.

**Nguyên tắc:** benchmark phải đo cả hash và verify, cả một request đơn lẻ lẫn tải đồng thời; ghi lại phần cứng/runtime và giới hạn container; so sánh các cấu hình trong cùng điều kiện; và chọn theo ngân sách latency/CPU/RAM đã xác định. Giá trị trong ví dụ chỉ là điểm bắt đầu để thử nghiệm, **không phải cấu hình production áp dụng cho mọi hệ thống**.

## 1. Vì sao phải benchmark work factor?

Password KDF cố ý làm mỗi lần tạo hoặc xác minh hash tốn tài nguyên. Khi cost tăng:

- Attacker cần nhiều thời gian hoặc bộ nhớ hơn cho mỗi candidate khi thử đoán offline.
- Server cũng cần nhiều tài nguyên hơn cho mỗi lần đăng ký, đăng nhập, đổi hoặc reset mật khẩu.
- Throughput có thể giảm khi CPU/RAM trở thành nút thắt.
- Tail latency có thể tăng mạnh khi nhiều phép KDF tranh chấp tài nguyên.

Vì vậy, chọn tham số là một bài toán cân bằng:

~~~text
Security objective:
  maximize the cost of each offline password guess

Service constraints:
  login latency <= product SLO
  per-node memory <= safe memory budget
  CPU utilization <= sustainable capacity
  concurrent KDF operations <= admission-control limit
  throughput >= expected peak demand
~~~

Một cấu hình có latency 100 ms trong một request đơn lẻ không có nghĩa nó phù hợp khi 100 request đến cùng lúc. Benchmark cần trả lời cả **chi phí của một phép KDF** và **khả năng phục vụ tải thực tế**.

### Benchmark trả lời những câu hỏi nào?

1. Với từng thuật toán, tham số nào đáp ứng ngân sách latency?
2. Khi tăng memory/time/iterations/cost, latency và RAM thay đổi thế nào?
3. Một node có thể chạy bao nhiêu phép KDF đồng thời mà không OOM?
4. p95/p99 có tăng đột biến khi concurrency hoặc CPU throttling tăng không?
5. Node nhỏ nhất trong fleet có chạy được cấu hình được chọn không?
6. Rehash migration có làm login traffic vượt capacity không?
7. Có cần giới hạn concurrency, queue hoặc tách worker pool không?

## 2. Những tham số cần benchmark

Mỗi KDF có các nút điều chỉnh khác nhau. Không so sánh trực tiếp số 3 của Argon2id với 12 của bcrypt hoặc 600000 của PBKDF2; đơn vị và cấu trúc công việc khác nhau.

| KDF | Tham số chính | Tác động chính | Điều cần quan sát |
|---|---|---|---|
| **Argon2id** | Memory m, time t, parallelism p | m điều khiển bộ nhớ; t tăng số lượt xử lý; p điều khiển lane song song | RAM mỗi phép, latency, throughput, contention |
| **bcrypt** | Cost factor | Công việc tăng theo hàm mũ, xấp xỉ 2^cost | Latency theo cost, CPU, giới hạn đầu vào 72 byte |
| **scrypt** | N, r, p | N là cost CPU/memory; r ảnh hưởng block size/bộ nhớ; p tăng công việc song song | RAM, CPU, concurrency và giới hạn maxmem |
| **PBKDF2-HMAC** | PRF, iterations, derived-key length | Số vòng HMAC chi phối công việc CPU | Latency theo iterations, throughput, PRF/runtime |

### 2.1. Argon2id: memory, time và parallelism

Encoded Argon2id thường chứa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

- m: memory cost, thường biểu diễn bằng KiB trong PHC string.
- t: time cost, số lượt xử lý.
- p: parallelism, số lane.
- salt: salt riêng cho credential.
- digest: đầu ra KDF.

Khi benchmark:

- Tăng m để xem mức tăng chống tấn công tối ưu hóa phần cứng có thể đạt được trong ngân sách RAM.
- Sau đó thử t để tăng chi phí tính toán trên cấu hình memory đã chọn.
- Thử p trong điều kiện CPU quota và concurrency thật; tăng parallelism không mặc nhiên làm latency tốt hơn.
- Ghi memory peak của cả tiến trình, không chỉ nhìn thông số m.

Ước lượng sơ bộ:

\[
M_{\mathrm{KDF,total,KiB}} \approx m_{\mathrm{KiB}} \times C
\]

Trong đó m được tính bằng KiB và C là số phép chạy đồng thời; kết quả cũng là KiB. Đây chỉ là ước lượng phần memory workspace được cấu hình; cần cộng overhead của thư viện, runtime, request, database client và hệ điều hành.

Ví dụ minh họa: nếu một phép Argon2id dùng 64 MiB và node cho phép 8 phép chạy đồng thời, vùng workspace có thể xấp xỉ 512 MiB. Nếu container chỉ có 1 GiB RAM, mức này có thể quá cao sau khi tính cả phần còn lại của ứng dụng.

### 2.2. bcrypt: cost factor

bcrypt nhận cost factor thường gọi là rounds trong API thư viện. Công việc tăng theo hàm mũ:

\[
W_{\mathrm{bcrypt}} \propto 2^{cost}
\]

Tăng cost thêm 1 làm công việc xấp xỉ gấp đôi trong cùng implementation/hardware. Vì vậy, benchmark nên quét cost từng bước và đo lại trên phần cứng thật.

Lưu ý:

- Không so cost bcrypt với iterations PBKDF2 như cùng một đơn vị.
- Giữ nguyên version/prefix và hành vi của thư viện trong kết quả benchmark.
- bcrypt truyền thống chỉ sử dụng tối đa 72 byte đầu vào; test benchmark phải dùng password tổng hợp có độ dài phù hợp với policy và đo riêng trường hợp biên.
- Không chọn cost thấp hơn chỉ để đạt throughput khi tải tăng; hãy kiểm soát concurrency hoặc mở rộng capacity.

### 2.3. scrypt: N, r, p

N thường là lũy thừa của 2 và chi phối memory/CPU; r ảnh hưởng kích thước block; p là mức parallelization của công việc.

Ước lượng bộ nhớ ROMix cho một phép:

\[
M_{\mathrm{scrypt}} \approx 128 \times N \times r\ \text{bytes}
\]

Đây là ước lượng cơ bản, không bao gồm mọi overhead và có thể khác theo implementation. p có thể làm tăng tài nguyên tổng khi implementation xử lý nhiều nhánh song song; hãy đo RSS thực tế thay vì suy ra chính xác từ công thức.

Khi benchmark:

- Thay N theo bậc lũy thừa của 2 trong giới hạn an toàn.
- Giữ r cố định để thấy tác động của N, sau đó thử các giá trị r được thư viện hỗ trợ.
- Tăng p có kiểm soát; đo cả memory peak và latency dưới concurrency.
- Cấu hình maxmem/resource cap để record hoặc request không ép cấp phát bộ nhớ không giới hạn.

### 2.4. PBKDF2-HMAC: PRF và iterations

PBKDF2 thường điều chỉnh bằng:

- PRF, ví dụ HMAC-SHA-256.
- Số iterations.
- Độ dài derived key.
- Salt riêng cho mỗi credential.

Tăng iterations làm tăng công việc CPU gần tuyến tính trong cùng PRF/implementation. Khi benchmark, đo nhiều mức iterations và kiểm tra tác động của thư viện crypto, runtime, CPU architecture. Độ dài derived key lớn hơn có thể yêu cầu thêm block computation; hãy giữ nó theo định dạng được ứng dụng sử dụng thay vì tùy ý tăng.

PBKDF2 có thể phù hợp khi yêu cầu môi trường hoặc tiêu chuẩn chấp thuận giới hạn lựa chọn thuật toán. Trong các môi trường không bị ràng buộc như vậy, hãy đánh giá Argon2id và các lựa chọn memory-hard theo threat model. Benchmark tốc độ đơn thuần không quyết định thuật toán nào chống cracking tốt hơn.

## 3. Xác định ngân sách trước khi chạy benchmark

Không bắt đầu bằng câu hỏi “máy này chạy nhanh nhất được bao nhiêu?”. Trước hết cần xác định giới hạn dịch vụ.

| Ngân sách | Câu hỏi cần trả lời |
|---|---|
| **Latency** | Login được phép dành bao nhiêu thời gian cho KDF ở p50/p95/p99? |
| **Memory** | Mỗi node dành tối đa bao nhiêu RAM cho các phép KDF đồng thời? |
| **CPU** | KDF được dùng bao nhiêu core hoặc CPU quota mà không ảnh hưởng API khác? |
| **Concurrency** | Bao nhiêu hash/verify được chạy cùng lúc trên một node? |
| **Throughput** | Peak login/register/reset requests mỗi giây là bao nhiêu? |
| **Availability** | Điều gì xảy ra khi KDF worker pool đầy hoặc node bị throttle? |
| **Fleet compatibility** | Cấu hình có chạy được trên node/container nhỏ nhất không? |

### Chia ngân sách latency

Login end-to-end còn có network, database, rate limiter, MFA và session issuance. KDF chỉ nên dùng một phần của tổng SLO:

~~~text
Login latency budget
  = edge/network
  + account lookup
  + rate-limit checks
  + password KDF verify
  + MFA / policy checks
  + session issuance
~~~

Nếu tổng login SLO là 800 ms, không nên tự động dành toàn bộ 800 ms cho KDF. Cần dành phần cho dependency và tail latency. Con số này chỉ là ví dụ minh họa cách chia ngân sách, không phải SLO chung.

### Phân biệt latency đơn lẻ và latency dưới tải

- **Single-operation latency:** thời gian một phép hash/verify khi hệ thống gần rảnh.
- **Concurrent latency:** thời gian khi nhiều phép KDF cùng chạy.
- **End-to-end latency:** thời gian từ API request tới response.
- **Queueing latency:** thời gian request chờ suất KDF.

Một cấu hình có KDF 150 ms nhưng phải chờ queue 1 giây vẫn có thể làm login chậm. Benchmark cần đo riêng các thành phần hoặc dùng tracing trong môi trường test.

## 4. Chuẩn bị môi trường benchmark có thể lặp lại

Kết quả benchmark chỉ có ý nghĩa khi biết nó được đo ở đâu và trong điều kiện nào.

### Ghi lại cấu hình môi trường

- CPU model, architecture, số core/vCPU và CPU quota.
- RAM vật lý, container memory limit và memory pressure.
- OS/kernel, runtime/interpreter và version.
- Version của thư viện Argon2/bcrypt/OpenSSL/crypto provider.
- Container image, cgroup limit, VM type hoặc instance class.
- Storage/network nếu đo end-to-end.
- Node đang chạy ứng dụng nền nào và tải nền ra sao.
- Commit/build identifier và policy code version.

### Điều kiện chạy

1. Dùng cùng môi trường cho các cấu hình cần so sánh.
2. Warm-up trước khi lấy mẫu để tránh đo startup/JIT/cache lần đầu.
3. Chạy các cấu hình theo nhiều lượt, không chỉ một lần.
4. Không để tác vụ build, antivirus scan hoặc job nền thay đổi ngẫu nhiên tải CPU.
5. Không đo khi máy đang thermal throttling mà không ghi nhận.
6. Chạy trên từng class node có thể phục vụ login.
7. Lưu raw samples và metadata, không chỉ lưu một con số trung bình.

**Laptop developer là nơi thử code harness, không phải bằng chứng cuối cùng cho production capacity.**

## 5. Thiết kế ma trận tham số

Không nên quét mọi tổ hợp tham số ngay từ đầu. Với Argon2id, một grid lớn giữa memory/time/parallelism có thể tạo nhiều phép thử tốn RAM và làm benchmark tự gây DoS.

### Chiến lược từng bước

1. **Baseline:** đo cấu hình đang dùng hoặc cấu hình tham chiếu đã được phê duyệt.
2. **Memory sweep:** giữ t và p cố định, tăng m theo các mức hợp lệ.
3. **Time sweep:** chọn một vài mức m khả thi, thay t.
4. **Parallelism sweep:** thử p khác nhau trên CPU quota thực tế.
5. **Concurrency sweep:** lặp lại các ứng viên tốt ở 1, 2, 4, 8... phép đồng thời theo capacity.
6. **End-to-end validation:** chạy login flow đầy đủ, gồm database và limiter.
7. **Repeatability:** chạy lại trên node class khác hoặc thời điểm khác để xác nhận.

### Ma trận minh họa

| KDF | Candidate A | Candidate B | Candidate C |
|---|---|---|---|
| Argon2id | m=64 MiB, t=2, p=1 | m=64 MiB, t=3, p=1 | m=96 MiB, t=2, p=1 |
| bcrypt | cost=11 | cost=12 | cost=13 |
| scrypt | N=2^14, r=8, p=1 | N=2^15, r=8, p=1 | N=2^14, r=8, p=2 |
| PBKDF2-HMAC-SHA-256 | 300k iterations | 600k iterations | 900k iterations |

Đây là **ma trận minh họa cho cách tổ chức thí nghiệm**, không phải khuyến nghị cost hiện hành hoặc cấu hình production. Trước khi chạy phải xác nhận các giá trị nằm trong allowlist, giới hạn RAM/CPU và phiên bản thư viện hỗ trợ.

### Khi nào dùng one-factor-at-a-time và khi nào dùng grid?

- **One-factor-at-a-time:** thay một tham số trong khi giữ các tham số khác cố định. Dễ giải thích tác động của từng biến, phù hợp vòng đầu.
- **Grid search nhỏ:** thử các tổ hợp đã thu hẹp. Có thể phát hiện tương tác giữa memory, time, parallelism và concurrency.
- **Randomized order:** xáo thứ tự cấu hình để giảm thiên lệch do nhiệt độ/CPU load thay đổi theo thời gian.
- **Pareto analysis:** giữ các cấu hình không bị cấu hình khác vượt trội đồng thời về bảo mật, latency và RAM.

Không dùng grid khổng lồ nếu chưa có guardrail. Một cấu hình memory quá cao có thể khiến máy swap/OOM và làm hỏng cả kết quả lẫn môi trường test.

## 6. Đo hash và verify riêng

Hai đường đi có thể có chi phí khác nhau do thư viện parse encoded hash, tạo salt, serialize hoặc xử lý metadata.

### Hash benchmark

Đo:

- Tạo salt mới theo cách production thực hiện.
- Chạy KDF với candidate password.
- Serialize encoded record nếu serialization là một phần critical path.

Không tính các công việc ngoài phạm vi nếu mục tiêu là đo thuần KDF; nếu mục tiêu là đo API registration, hãy đo thêm end-to-end riêng.

### Verify benchmark

Đo:

- Parse record đã lưu.
- Chuẩn bị candidate password theo encoding policy.
- Thực hiện KDF verify/derive.
- So sánh kết quả theo API an toàn của thư viện.

Với benchmark thuần verify, tạo record trước và tái sử dụng nó cho các mẫu verify. Không tạo salt/hash mới bên trong mỗi lần verify nếu production verify không làm như vậy.

### Vì sao cần cả hai?

- Registration/reset/change thường tạo hash.
- Login thường verify.
- Rehash sau login có thể thực hiện cả verify và hash trong cùng request.
- Bulk migration có thể tạo hash hàng loạt và tranh chấp tài nguyên với login.

Nếu chỉ benchmark verify, bạn có thể bỏ sót chi phí registration/rehash. Nếu chỉ benchmark hash, bạn có thể không đo đúng đường login.

## 7. Chọn số mẫu và thống kê

Một lần chạy không đủ. Hãy thu thập nhiều mẫu và báo cáo phân phối:

| Thống kê | Ý nghĩa |
|---|---|
| **p50 / median** | Mẫu ở giữa, thể hiện latency điển hình |
| **p95** | 95% mẫu nhanh hơn hoặc bằng giá trị này |
| **p99** | Tail latency rất chậm; hữu ích khi có đủ mẫu |
| **min/max** | Giúp nhận ra outlier hoặc bất thường |
| **mean** | Có thể hữu ích nhưng dễ bị outlier kéo lệch |
| **standard deviation** | Độ phân tán; không thay thế percentile |

### Percentile cần đủ dữ liệu

Với 20 mẫu, p99 gần như chỉ phản ánh mẫu lớn nhất; không nên gọi đó là ước lượng p99 đáng tin cậy. Để đánh giá tail latency, cần nhiều mẫu hơn, nhiều batch độc lập và môi trường ổn định. Có thể dùng hàng trăm/hàng nghìn phép đo trong benchmark chuyên biệt, tùy chi phí mỗi KDF.

Lưu raw sample để tính lại percentile theo một phương pháp nhất quán, ví dụ nearest-rank hoặc một estimator đã chọn. Không so p95 từ một tool với p95 từ tool khác nếu định nghĩa percentile khác nhau.

### Đừng chỉ báo cáo trung bình

Ví dụ minh họa:

| Cấu hình | p50 | p95 | p99 |
|---|---:|---:|---:|
| A | 110 ms | 150 ms | 210 ms |
| B | 125 ms | 420 ms | 900 ms |

Cấu hình B có median chỉ chậm hơn một ít nhưng tail latency tăng mạnh. Khi có concurrency, CPU contention hoặc memory pressure, tail latency thường quan trọng với trải nghiệm đăng nhập và SLO.

## 8. Đo concurrency và throughput

Sau khi có kết quả đơn lẻ, thử nhiều phép KDF đồng thời. Không nên chỉ tăng request rate mà không giới hạn tài nguyên; benchmark phải có ngưỡng dừng.

### Ma trận concurrency

Ví dụ các mức cần thử tùy năng lực node:

| Mức | Mục tiêu |
|---|---|
| 1 worker | Baseline single operation |
| 2 workers | Xem contention nhẹ |
| 4 workers | Kiểm tra tăng throughput |
| 8 workers | Đánh giá vùng tải cao |
| Peak dự kiến | Mô phỏng giờ cao điểm |
| Peak + headroom | Kiểm tra capacity margin |

Không mặc định các mức này phù hợp với mọi máy. Với KDF memory-hard, giới hạn concurrency có thể bị RAM chi phối trước CPU.

### Throughput

\[
\text{throughput} = \frac{\text{completed operations}}{\text{elapsed seconds}}
\]

Nhưng cần đọc cùng latency và lỗi. Throughput cao do queue vô hạn hoặc timeout bị tính sai không phải kết quả tốt.

### Theo dõi mỗi node

- KDF operations đang chạy.
- KDF queue depth và queue wait.
- CPU usage/throttling.
- RSS/working set và memory pressure.
- OOM/restart/swap.
- Request timeout/rejection.
- p50/p95/p99 của KDF và login end-to-end.

Trong cụm nhiều node, capacity tổng không cứu được node nhỏ nhất nếu load balancer vẫn route request tới node đó. Mỗi node phải có local admission control.

## 9. Tính ngân sách RAM cho memory-hard KDF

Với Argon2id, memory cost gần với workspace của một phép chạy. Ước lượng:

\[
M_{\mathrm{node}} \approx M_{\mathrm{app}} + C \times M_{\mathrm{KDF}} + M_{\mathrm{overhead}}
\]

Trong đó:

- M_app: memory baseline của ứng dụng.
- C: concurrency KDF tối đa.
- M_KDF: memory cost cho một phép.
- M_overhead: runtime, native allocations, request buffers và safety margin.

Ví dụ minh họa:

~~~text
Container limit:            2 GiB
Application baseline:       700 MiB
Safety reserve:             300 MiB
Available KDF workspace:    1024 MiB
Per-operation memory:       64 MiB
Theoretical upper bound:    16 concurrent operations
Operational limit:          lower than 16 after measuring overhead
~~~

Không dùng upper bound lý thuyết làm concurrency production. Chừa headroom cho spike, garbage collection, database client và các native allocations.

Với scrypt, ước lượng 128 × N × r bytes cho phần ROMix giúp loại sớm cấu hình quá lớn, nhưng kết quả cuối vẫn phải đo bằng RSS/working set trên implementation thật.

## 10. Đo CPU và ảnh hưởng của container

Container có thể thấy nhiều CPU logic hơn lượng CPU thực tế được cấp qua quota. KDF benchmark trong container cần ghi:

- CPU limit/request hoặc quota thực tế.
- Thời gian throttled nếu nền tảng cung cấp.
- Số vCPU được nhìn thấy và số CPU được phép chạy.
- Memory limit và OOM events.
- CPU architecture của node.

Một container có 8 vCPU hiển thị nhưng quota tương đương 2 core sẽ có kết quả khác máy 8 core thật. Khi parallelism tăng, thread có thể tranh quota và làm tail latency xấu hơn.

Không benchmark trên máy đang chạy tải không kiểm soát rồi lấy số đó làm baseline. Nếu production node bị CPU throttling thường xuyên, cần hiểu đây là đặc tính vận hành cần tính vào capacity, không chỉ là nhiễu cần bỏ qua.

## 11. Python benchmark harness

Ví dụ dưới đây đo riêng hash và verify cho Argon2id, bcrypt, scrypt và PBKDF2-HMAC-SHA-256. Nó dùng **password tổng hợp**, salt ngẫu nhiên cho mỗi lần tạo hash và record được chuẩn bị trước cho verify. Các cấu hình chỉ để minh họa; hãy thay bằng các ứng viên được phê duyệt và chạy trên môi trường test có giới hạn.

Cài các package cần thiết trong virtual environment:

~~~bash
python -m pip install argon2-cffi bcrypt
~~~

Mã benchmark:

~~~python
import hashlib
import hmac
import math
import os
import platform
import statistics
import time

from argon2 import PasswordHasher, Type
import bcrypt


PASSWORD = b"Synthetic-Benchmark-Password-42!"
SALT_LENGTH = 16
SAMPLES = 40
WARMUPS = 3


def percentile(values, percent):
    ordered = sorted(values)
    rank = max(1, math.ceil((percent / 100) * len(ordered)))
    return ordered[rank - 1]


def measure_ms(function):
    started = time.perf_counter_ns()
    result = function()
    elapsed = (time.perf_counter_ns() - started) / 1_000_000
    return elapsed, result


def summarize(name, operation, samples):
    for _ in range(WARMUPS):
        operation()

    timings = [measure_ms(operation)[0] for _ in range(samples)]
    return {
        "name": name,
        "p50_ms": round(statistics.median(timings), 2),
        "p95_ms": round(percentile(timings, 95), 2),
        "p99_ms": round(percentile(timings, 99), 2),
        "min_ms": round(min(timings), 2),
        "max_ms": round(max(timings), 2),
        "samples": samples,
    }


def benchmark_argon2id():
    hasher = PasswordHasher(
        type=Type.ID,
        time_cost=3,
        memory_cost=65536,  # KiB; example only
        parallelism=1,
        hash_len=32,
        salt_len=SALT_LENGTH,
    )

    def make_hash():
        return hasher.hash(PASSWORD.decode("utf-8"))

    stored = make_hash()

    def verify():
        return hasher.verify(stored, PASSWORD.decode("utf-8"))

    assert verify() is True
    return [
        summarize("argon2id.hash", make_hash, SAMPLES),
        summarize("argon2id.verify", verify, SAMPLES),
    ]


def benchmark_bcrypt():
    cost = 12

    def make_hash():
        salt = bcrypt.gensalt(rounds=cost)
        return bcrypt.hashpw(PASSWORD, salt)

    stored = make_hash()

    def verify():
        return bcrypt.checkpw(PASSWORD, stored)

    assert verify() is True
    return [
        summarize("bcrypt.hash", make_hash, SAMPLES),
        summarize("bcrypt.verify", verify, SAMPLES),
    ]


def benchmark_scrypt():
    n, r, p = 2**14, 8, 1
    derived_length = 32
    max_memory = 128 * 1024 * 1024

    def make_hash():
        salt = os.urandom(SALT_LENGTH)
        digest = hashlib.scrypt(
            PASSWORD, salt=salt, n=n, r=r, p=p,
            dklen=derived_length, maxmem=max_memory,
        )
        return salt, digest

    stored_salt, stored_digest = make_hash()

    def verify():
        candidate = hashlib.scrypt(
            PASSWORD, salt=stored_salt, n=n, r=r, p=p,
            dklen=derived_length, maxmem=max_memory,
        )
        return hmac.compare_digest(candidate, stored_digest)

    assert verify() is True
    return [
        summarize("scrypt.hash", make_hash, SAMPLES),
        summarize("scrypt.verify", verify, SAMPLES),
    ]


def benchmark_pbkdf2():
    iterations = 600_000
    derived_length = 32

    def make_hash():
        salt = os.urandom(SALT_LENGTH)
        digest = hashlib.pbkdf2_hmac(
            "sha256", PASSWORD, salt, iterations, dklen=derived_length,
        )
        return salt, digest

    stored_salt, stored_digest = make_hash()

    def verify():
        candidate = hashlib.pbkdf2_hmac(
            "sha256", PASSWORD, stored_salt, iterations,
            dklen=derived_length,
        )
        return hmac.compare_digest(candidate, stored_digest)

    assert verify() is True
    return [
        summarize("pbkdf2.hash", make_hash, SAMPLES),
        summarize("pbkdf2.verify", verify, SAMPLES),
    ]


if __name__ == "__main__":
    print("platform =", platform.platform())
    print("processor =", platform.processor())
    print("python =", platform.python_version())

    results = []
    results.extend(benchmark_argon2id())
    results.extend(benchmark_bcrypt())
    results.extend(benchmark_scrypt())
    results.extend(benchmark_pbkdf2())

    for result in results:
        print(result)
~~~

### Giới hạn của harness

- Harness đo latency tuần tự, chưa mô phỏng concurrency hoặc HTTP request.
- SAMPLES=40 chỉ đủ minh họa; p99 từ số mẫu nhỏ không phải ước lượng tail đáng tin cậy.
- Không đo RSS/CPU peak; thu thập các metric ấy bằng công cụ của OS/container/runtime.
- Các hàm scrypt/PBKDF2 trong ví dụ minh họa derive và compare; ứng dụng thật cần một encoded record có version/algorithm/parameters/salt/digest rõ ràng.
- Benchmark không kiểm tra toàn bộ luồng login, MFA, rate limiter hoặc database.
- Không chạy cấu hình memory cao nếu chưa kiểm tra memory limit và concurrency.

## 12. Benchmark concurrency có admission control

Sau khi đo tuần tự, cần đo nhiều phép verify đồng thời. Không dùng thread/process pool không giới hạn.

Mã giả:

~~~text
for concurrency in approved_levels:
    create bounded worker pool(concurrency)
    prepare valid synthetic credential records
    warm up workers
    start synchronized measurement window
    submit a fixed number of verify operations
    record:
        operation latency
        queue wait
        completed operations
        failures/timeouts
        CPU utilization
        process/container memory
    stop if:
        memory safety threshold is crossed
        OOM/restart occurs
        error rate exceeds abort threshold
    report p50/p95/p99 and throughput
~~~

### Không để benchmark tự gây OOM

- Đặt concurrency cap trước khi chạy.
- Đặt memory limit và theo dõi OOM/working set.
- Có ngưỡng abort và người theo dõi.
- Tăng concurrency từng bước.
- Không đồng thời chạy mọi candidate memory-hard ở mức tối đa.
- Không để queue vô hạn tích lũy password test trong RAM.

Đo queue wait riêng với KDF execution time. Nếu thời gian tổng tăng do chờ suất, tăng concurrency có thể làm tình hình tệ hơn thay vì tăng throughput.

## 13. So sánh thuật toán một cách công bằng

Một bảng benchmark không thể biến mọi KDF thành cùng một loại công việc. Cần hiểu mục tiêu và đặc tính:

| KDF | Đặc tính | Điểm cần cân nhắc khi benchmark |
|---|---|---|
| **Argon2id** | Memory-hard, kết hợp cách tiếp cận chống side-channel và GPU trade-off | Quét memory/time/parallelism; theo dõi RAM/concurrency |
| **scrypt** | Memory-hard | Theo dõi N/r/p, RAM peak và maxmem |
| **bcrypt** | KDF password lâu đời, work factor dễ hiểu | Cost tăng theo hàm mũ; giới hạn input 72 byte |
| **PBKDF2-HMAC** | Lặp PRF, chủ yếu tăng CPU work | Quét iterations/PRF; không có memory hardness tương đương Argon2id/scrypt |

Không kết luận “thuật toán X an toàn hơn vì chậm hơn 20% trên máy này”. Khả năng chống cracking còn phụ thuộc memory hardness, thiết kế thuật toán, phần cứng attacker, cấu hình và cách triển khai. Benchmark là một phần của quyết định, kết hợp với tiêu chuẩn và hướng dẫn mật mã hiện hành.

### So sánh trong cùng ngân sách dịch vụ

Một cách trình bày hữu ích là lọc các cấu hình theo cùng ràng buộc:

- Login p95 không vượt ngân sách.
- p99 không vượt ngưỡng đã thống nhất.
- Peak memory dưới mức cho phép tại concurrency mục tiêu.
- CPU không bị throttle liên tục.
- Throughput đạt peak demand và headroom.

Sau đó đánh giá đặc tính bảo mật của từng KDF trong nhóm cấu hình đạt yêu cầu. Không ép các thuật toán có cost khác nhau thành một con số “work factor chung”.

## 14. Đọc kết quả bằng Pareto frontier

Một cấu hình có thể nhanh hơn nhưng dùng nhiều RAM hơn; cấu hình khác dùng ít RAM nhưng latency cao hơn. Không có một cấu hình tốt nhất trên mọi trục.

Các chiều cần xem:

1. **Security parameters:** memory/time/iterations/cost.
2. **Latency:** p50/p95/p99.
3. **Memory:** peak per operation và peak node.
4. **CPU:** utilization và throttling.
5. **Capacity:** throughput tại concurrency mục tiêu.
6. **Operational risk:** OOM margin, tail latency, compatibility.

Một cấu hình bị cấu hình khác vượt trội hoàn toàn về latency, RAM và bảo đảm bảo mật trong cùng threat model có thể bị loại. Các cấu hình còn lại tạo thành **Pareto frontier**: muốn cải thiện một chiều thường phải đánh đổi chiều khác.

~~~mermaid
flowchart TD
    A["Candidate parameter sets"] --> B["Reject invalid / unsafe bounds"]
    B --> C["Sequential hash + verify benchmark"]
    C --> D["Concurrent load benchmark"]
    D --> E["Filter by p95/p99, RAM, CPU and throughput"]
    E --> F["Compare security properties"]
    F --> G["Pareto shortlist"]
    G --> H["Validate on smallest production node class"]
    H --> I["Approve policy + version parameters"]
~~~

Không chọn candidate chỉ vì nó đứng đầu một bảng latency. Một cấu hình nằm sát giới hạn RAM hoặc có p99 không ổn định sẽ ít headroom cho giờ cao điểm và sự cố.

## 15. Ví dụ đọc một bảng benchmark

Giả sử môi trường test thu được kết quả minh họa:

| Candidate | Verify p50 | Verify p95 | Peak memory/node | Throughput tại concurrency 4 |
|---|---:|---:|---:|---:|
| Argon2id A | 90 ms | 120 ms | 420 MiB | 28 ops/s |
| Argon2id B | 140 ms | 190 ms | 700 MiB | 18 ops/s |
| Argon2id C | 170 ms | 430 ms | 1.4 GiB | 9 ops/s |

Các số trên hoàn toàn giả định, chỉ để minh họa cách đọc:

- A nhanh nhất và dùng ít RAM hơn, nhưng phải đánh giá memory cost có đáp ứng mục tiêu bảo vệ offline hay không.
- B chậm hơn và tốn RAM hơn, nhưng có thể là ứng viên nếu vẫn đáp ứng SLO/capacity và mang lại lợi ích bảo mật phù hợp.
- C có p95 tăng mạnh và peak memory cao; cần xem contention, memory pressure và headroom trước khi cân nhắc.

Không thể chọn B chỉ vì “chậm hơn thì an toàn hơn”. Phải biết chính xác tham số của từng candidate và đánh giá threat model. Nếu A dùng memory cost thấp hơn nhiều, tốc độ không phải bằng chứng rằng nó tương đương B về chống cracking.

## 16. Chọn cấu hình cuối cùng

Một quy trình ra quyết định có thể gồm:

1. Loại các cấu hình không được thư viện/chuẩn nội bộ hỗ trợ.
2. Loại các cấu hình vượt memory/CPU cap hoặc cost bounds.
3. Loại các cấu hình không đáp ứng login p95/p99 tại peak concurrency.
4. Xác nhận node/container nhỏ nhất trong fleet vẫn đáp ứng.
5. So sánh đặc tính chống cracking và yêu cầu compliance của thuật toán.
6. Chừa headroom cho traffic spike, rehash và dependency overhead.
7. Ghi lại policy version và thông số được duyệt.
8. Triển khai canary, quan sát metric và có rollback plan về policy đã phê duyệt.

**Không tự động giảm cost khi server bận.** Nếu tải vượt capacity, hệ thống nên dùng bounded KDF pool, queue giới hạn, rate limiting, scale-out hoặc từ chối có kiểm soát. Tạo hash yếu hơn để đạt throughput sẽ khiến bảo vệ credential không nhất quán.

## 17. Rehash và benchmark migration

Khi nâng policy, login thành công có thể tạo thêm một phép KDF để rehash:

~~~text
login request:
  verify old hash
  if needs_rehash:
      hash candidate password with current parameters
      compare-and-swap credential record
~~~

Do đó, request login trong giai đoạn migration có thể chạy **verify + hash**, làm cost gần gấp đôi hoặc hơn tùy thuật toán/runtime. Benchmark cần mô phỏng:

- Tỷ lệ account cần rehash.
- Login traffic đồng thời.
- Batch/background migration nếu có.
- CAS conflicts do password change/reset.
- Tác động đến KDF queue và memory peak.

Không benchmark migration bằng cách tạo hash từ encoded hash cũ. Rehash chuẩn cần plaintext password vừa được xác minh thành công hoặc password mới qua recovery hợp lệ.

### Rollout theo policy version

Lưu policy version hoặc encoded parameters cùng credential. Điều này giúp:

- Verify record cũ bằng đúng tham số.
- Tạo record mới theo policy mới.
- Đo tỷ lệ account còn dùng format/cost cũ.
- Lập kế hoạch deprecate legacy verifier.

Benchmark lại khi đổi CPU architecture, runtime, thư viện KDF, container limit hoặc traffic pattern; các yếu tố này có thể làm cost vận hành thay đổi.

## 18. Sai lầm thường gặp khi benchmark

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ đo một lần | Kết quả dễ bị nhiễu | Thu nhiều mẫu, nhiều batch |
| Chỉ báo cáo mean | Che tail latency | Báo p50/p95/p99 và raw samples |
| Chỉ benchmark laptop | Không đại diện production | Dùng production-like node/container |
| Không ghi CPU quota | Hiểu sai tác động parallelism | Ghi vCPU và quota thực |
| Bỏ qua RAM | Có thể OOM khi concurrency tăng | Đo peak RSS/working set |
| Chỉ đo hash | Bỏ sót login verify | Đo hash và verify riêng |
| Chỉ đo tuần tự | Không thấy contention/queue | Chạy concurrency có giới hạn |
| Quét grid quá lớn | Benchmark tự gây DoS | Sweep từng bước và guardrail |
| So cost giữa KDF như cùng đơn vị | Kết luận sai | Hiểu từng tham số và đặc tính |
| Chọn cấu hình nhanh nhất | Có thể yếu hơn threat model | Lọc theo security objective và SLO |
| Tăng concurrency không giới hạn | OOM/CPU starvation | Bounded worker pool, abort threshold |
| Đo p99 bằng quá ít mẫu | Tail estimate không đáng tin | Thu đủ mẫu và nhiều batch |
| Không warm-up | Đo startup/JIT | Warm-up trước measurement |
| Không ghi version thư viện | Không tái lập kết quả | Ghi build/runtime/library versions |
| Benchmark lúc máy throttling nhưng không ghi | So sánh sai | Ghi CPU/memory pressure |
| Để rehash chạy ngoài phép đo | Không đo migration load | Benchmark riêng verify+rehash |
| Giảm cost khi quá tải | Hash mới yếu hơn | Admission control/scale capacity |
| Chạy benchmark trên production không kiểm soát | Ảnh hưởng login thật | Dùng staging hoặc kế hoạch tải được phê duyệt |

## 19. An toàn khi chạy benchmark

Benchmark KDF có thể tiêu thụ nhiều CPU và RAM. Một script nhỏ có thể gây OOM nếu memory cost cao và chạy song song.

Trước khi chạy:

- Chọn môi trường test/staging có giới hạn tài nguyên.
- Dùng password giả, account giả và dữ liệu không nhạy cảm.
- Xác định concurrency tối đa, sample count và memory cap.
- Có người theo dõi CPU/RAM và ngưỡng dừng.
- Không đưa benchmark vào endpoint public để người dùng tùy chọn tham số.
- Không nhận cost parameters từ request ngoài.
- Không dùng benchmark để kiểm tra password/hash production.

Trong khi chạy:

- Tăng concurrency từng bước.
- Dừng nếu memory pressure, throttling hoặc error rate vượt giới hạn.
- Lưu cấu hình và raw results.
- Không ghi candidate password, salt/digest thật hoặc pepper vào report.

Sau khi chạy:

- Dọn fixture/artifact tạm theo policy.
- Ghi rõ phần cứng, runtime, library version và giới hạn container.
- Phê duyệt policy parameters và cập nhật policy version.
- Thiết lập dashboard theo dõi latency/queue/CPU/RAM sau rollout.

## 20. Kết quả benchmark cần lưu trong report

Một report đủ để người khác lặp lại thí nghiệm nên có:

~~~yaml
benchmark_id: password-kdf-2026-01
run_date: "2026-11-29"
environment:
  cpu_model: "<cpu model>"
  architecture: "<x86_64 or arm64>"
  cpu_quota: "<effective quota>"
  memory_limit: "<container limit>"
  runtime: "<runtime and version>"
  library_versions:
    argon2: "<version>"
    bcrypt: "<version>"
    crypto_provider: "<version>"
method:
  warmup_runs: 3
  measured_samples: 100
  concurrency_levels: [1, 2, 4]
  operations: ["hash", "verify"]
candidate:
  algorithm: "argon2id"
  parameters:
    memory_kib: 65536
    time_cost: 3
    parallelism: 1
results:
  verify_p50_ms: "<measured>"
  verify_p95_ms: "<measured>"
  verify_p99_ms: "<measured>"
  peak_memory_mib: "<measured>"
  throughput_ops_per_second: "<measured>"
decision:
  outcome: "pending-review"
  policy_version: "<approved version>"
~~~

Các giá trị trong YAML là placeholder cho report, không phải kết quả đã đo. Không điền số ước lượng hoặc sao chép kết quả từ một máy khác. Report không chứa password, encoded hash, pepper hoặc key.

## 21. Checklist benchmark theo tham số

- [ ] Xác định SLO login và phần ngân sách dành cho KDF.
- [ ] Xác định peak request rate, concurrency và headroom.
- [ ] Ghi CPU model/architecture, CPU quota và RAM limit.
- [ ] Ghi OS, runtime, container và phiên bản thư viện.
- [ ] Dùng password/account tổng hợp.
- [ ] Đo hash và verify riêng.
- [ ] Tạo record trước khi đo verify.
- [ ] Warm-up trước khi thu mẫu.
- [ ] Thu nhiều mẫu và nhiều batch.
- [ ] Báo p50/p95/p99, min/max và raw samples.
- [ ] Không diễn giải p99 từ số mẫu quá nhỏ như kết quả đáng tin cậy.
- [ ] Quét Argon2id memory/time/parallelism có guardrail.
- [ ] Quét bcrypt cost từng bước.
- [ ] Quét scrypt N/r/p và đặt max memory.
- [ ] Quét PBKDF2 PRF/iterations theo policy.
- [ ] Kiểm tra cost bounds trước khi benchmark candidate.
- [ ] Chạy concurrency sweep với worker pool hữu hạn.
- [ ] Đo CPU, RSS/working set, queue wait, throughput và error rate.
- [ ] Chạy trên node/container nhỏ nhất có thể phục vụ production.
- [ ] Benchmark riêng login có rehash và migration load.
- [ ] Không giảm work factor để đạt throughput.
- [ ] Có ngưỡng abort khi gần OOM hoặc CPU throttling quá mức.
- [ ] Lưu benchmark report đủ metadata để lặp lại.
- [ ] Review đặc tính bảo mật, compliance và SLO trước khi duyệt policy.
- [ ] Version hóa tham số và theo dõi sau rollout.

## 22. Kết luận

Benchmark theo tham số giúp chọn password KDF dựa trên **bằng chứng của môi trường triển khai**, thay vì một con số được sao chép. Argon2id cần khảo sát memory/time/parallelism; bcrypt cần khảo sát cost factor; scrypt cần khảo sát N/r/p và memory; PBKDF2 cần khảo sát PRF/iterations. Mỗi tham số có đơn vị và đặc tính khác nhau nên không thể so sánh trực tiếp bằng một con số duy nhất.

Một benchmark có giá trị phải đo **hash và verify, latency phân vị, throughput, CPU/RAM và concurrency**, trong môi trường có cùng giới hạn với production. Cần warm-up, nhiều mẫu, ghi phiên bản phần cứng/thư viện, kiểm tra node nhỏ nhất và mô phỏng giai đoạn rehash. Median tốt nhưng p99 xấu, hoặc throughput cao nhưng memory sát giới hạn, đều là dấu hiệu cần điều tra.

**Kết luận:** Hãy chọn cấu hình KDF bằng cách kết hợp **mục tiêu chống dò đoán offline, ngân sách latency, RAM/CPU, tải đồng thời và khả năng vận hành**. Benchmark cung cấp số liệu; threat model, tiêu chuẩn mật mã và review bảo mật quyết định cấu hình nào đủ mạnh. Version hóa policy, rollout có giám sát và benchmark lại khi phần cứng/runtime thay đổi để bảo đảm lựa chọn vẫn phù hợp theo thời gian.
