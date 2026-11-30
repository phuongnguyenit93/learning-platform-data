# Benchmark login peak: đo năng lực xác thực khi lưu lượng đạt đỉnh

> **Chương:** Benchmark
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Lập và thực hiện benchmark cho **đỉnh tải đăng nhập** theo workload thực tế; đo throughput, latency p50/p95/p99, CPU/RAM, KDF concurrency, queue và lỗi; đánh giá Argon2id/bcrypt/scrypt/PBKDF2 theo đúng profile đang dùng; xác định capacity an toàn khi autoscaling hoặc mất node/region; tạo báo cáo có thể lặp lại mà không dùng credential production hay làm suy yếu policy password hashing.

## 1. Benchmark login peak trả lời câu hỏi gì?

Một hệ thống có thể xác minh một mật khẩu trong 300 ms khi chỉ có một request, nhưng không có nghĩa nó xử lý được hàng trăm lượt đăng nhập mỗi giây. Khi nhiều phép KDF chạy đồng thời, CPU, RAM, worker pool, database, Redis, session store và KMS có thể trở thành bottleneck.

**Benchmark login peak** đo khả năng phục vụ đăng nhập khi lưu lượng đạt mức cao nhất dự kiến, bao gồm cả thời điểm burst, traffic phân bố không đều và tình huống một phần hạ tầng bị mất.

Benchmark cần trả lời:

- Hệ thống duy trì được bao nhiêu **login attempts/second** và bao nhiêu **KDF operations/second**?
- Ở mức tải mục tiêu, p95/p99 của toàn bộ login flow và riêng password verify là bao nhiêu?
- CPU, RAM, RSS, KDF in-flight và queue wait tăng như thế nào?
- Bao nhiêu request thành công, mismatch, throttled, capacity-rejected hoặc gặp dependency error?
- Login hợp lệ còn đạt SLO khi nhiều password verify chạy cùng lúc không?
- Argon2id memory cost có làm cạn RAM khi burst hoặc failover không?
- Tỷ lệ credential legacy bcrypt/scrypt/PBKDF2 và rehash-on-login làm tăng tổng KDF work bao nhiêu?
- Khi mất một node hoặc một region, cụm còn lại chịu được peak load không?
- Có thể tăng capacity bằng cách thêm node mà vẫn giữ global KDF budget và rate-limit policy không?

**Mục tiêu không phải tìm cấu hình KDF nhanh nhất bằng mọi giá.** Benchmark phải xác nhận hệ thống chịu được workload dự kiến trong khi giữ nguyên mức bảo vệ password hash đã được phê duyệt.

## 2. Phân biệt KDF benchmark và end-to-end login benchmark

Cần đo hai tầng riêng vì chúng trả lời hai câu hỏi khác nhau.

| Phạm vi | Bao gồm | Dùng để |
| --- | --- | --- |
| **KDF microbenchmark** | Gọi hash/verify trực tiếp với salt, cost và input profile cụ thể. | Đo chi phí thuật toán, CPU/RAM và concurrency. |
| **Login component benchmark** | Rate limit, credential lookup, KDF queue, verify, account state, MFA decision và session store theo phạm vi được chọn. | Tìm bottleneck trong auth service. |
| **End-to-end login benchmark** | Gateway, network, auth service, database, KDF, Redis, MFA/session và các dependency liên quan. | Đánh giá trải nghiệm đăng nhập thực tế và SLO. |
| **Peak/failover benchmark** | Workload peak khi autoscaling, node loss hoặc region loss. | Xác định capacity dự phòng và giới hạn N-1. |

Một KDF microbenchmark có thể đạt throughput tốt nhưng end-to-end login vẫn chậm do database connection pool hoặc session store. Ngược lại, login endpoint có thể trả nhanh vì rate limiter từ chối hầu hết request; throughput HTTP cao không có nghĩa hệ thống xác minh mật khẩu tốt.

**Luôn báo cáo riêng request throughput, KDF throughput và terminal login success.** Không gộp chúng thành một con số “logins per second”.

## 3. Xây dựng workload model trước khi chạy

Benchmark đáng tin phải mô phỏng đúng phân bố công việc. Nếu chỉ bắn một request với một account lặp lại, kết quả có thể bỏ sót lookup, cache, limiter, legacy hashes, MFA và session issuance.

### Thu thập dữ liệu workload

Dùng số liệu tổng hợp đã được phê duyệt từ telemetry, chẳng hạn:

- Peak login attempts theo phút/giây và theo giờ/ngày.
- Tỷ lệ login hợp lệ so với password mismatch.
- Tỷ lệ account có MFA và số request cần step-up.
- Phân bố scheme/hash profile hiện có: Argon2id current, Argon2id legacy, bcrypt, scrypt, PBKDF2.
- Tỷ lệ rehash-on-login và số credential cần migration.
- Phân bố tenant, region, client type và network path.
- Tỷ lệ retry, timeout, rate-limit và login bị chặn trước KDF.
- Tải đồng thời từ signup, password change, reset và recovery.
- Các đợt peak theo chiến dịch, giờ làm việc, sự kiện hoặc batch công việc.

Không lấy password, email, username, PHC string hoặc user-level trace từ production để làm dataset. Dùng **thống kê tổng hợp** để dựng workload và synthetic accounts để chạy test.

### Ví dụ workload profile

Bảng dưới là ví dụ minh họa, không phải tỷ lệ mặc định:

| Nhóm request | Tỷ lệ | KDF work | Mục đích |
| --- | ---: | --- | --- |
| Password đúng, account current | 65% | Một verify | Đường đăng nhập thành công thông thường. |
| Password sai, account current | 20% | Một verify | Chi phí mismatch và tải chống abuse. |
| Account không tồn tại | 5% | Dummy verify nếu policy dùng | Đo chi phí anti-enumeration. |
| Account có MFA | 7% | Một verify + MFA/session steps | Đo phần sau KDF. |
| Legacy hash cần rehash | 3% | Verify legacy + hash mới | Đo migration overhead. |

Các nhóm có thể chồng lấp trong hệ thống thật; bảng trên dùng để mô tả một workload mẫu đã được phân loại sao cho tổng bằng 100%. Khi xây dựng dataset, phải định nghĩa rõ mỗi request thuộc nhóm nào để không đếm hai lần.

### Phân bố credential

Không benchmark mọi tài khoản bằng một hash có cùng cost nếu production còn legacy profiles. Hãy tạo cohort synthetic:

- Argon2id current policy.
- Argon2id legacy policy được hỗ trợ.
- bcrypt cost/version được hỗ trợ.
- scrypt N/r/p profile được hỗ trợ.
- PBKDF2 PRF/iterations profile được hỗ trợ.
- Record có pepper version nếu hệ thống dùng pepper.
- Record có input profile/Unicode version khác nhau nếu đang duy trì tương thích.

Tỷ lệ cohort phải gần với inventory đã tổng hợp, nhưng **không đưa record hay identifier thật vào test**.

## 4. Arrival rate, concurrency và coordinated omission

Có hai cách phổ biến để tạo tải:

### Closed-loop / fixed virtual users

Một virtual user gửi request, chờ response, rồi mới gửi request tiếp theo. Khi server chậm, chính load generator tự giảm tốc độ gửi.

**Ưu điểm:** dễ mô phỏng một nhóm client đang chờ response.

**Hạn chế:** khi server quá tải, generator phát ít request hơn. Nó có thể che giấu latency mà client sẽ gặp nếu request vẫn tiếp tục đến theo nhịp độc lập. Đây là một dạng **coordinated omission** trong đo tải.

### Open-loop / arrival-rate

Generator cố gắng phát một số request mỗi giây bất kể response trước đã hoàn thành hay chưa, trong giới hạn VU/connection đã cấp.

**Ưu điểm:** mô phỏng traffic arrival độc lập, phù hợp để tìm điểm saturation và backlog.

**Hạn chế:** nếu generator không đủ VU hoặc CPU/network, nó có thể không đạt arrival rate đã cấu hình; phải theo dõi dropped iterations và năng lực load generator.

### Khi nào dùng cách nào?

- Dùng **open-loop arrival-rate** để tìm khả năng chịu peak và phản ứng khi request đến nhanh hơn tốc độ phục vụ.
- Dùng **closed-loop concurrency** để đánh giá trải nghiệm của một số lượng client đồng thời đang chờ.
- Có thể chạy cả hai trong các thí nghiệm riêng, nhưng không so sánh kết quả như thể cùng một workload.
- Luôn ghi lại target arrival rate và **actual achieved rate**.
- Nếu generator bỏ iteration hoặc thiếu VU, test không đạt mục tiêu; không diễn giải throughput thấp là giới hạn của auth service khi generator mới là bottleneck.

## 5. Tính concurrency và ngân sách KDF

Little’s Law cho một hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request/KDF operation trung bình đang in-flight.
- \(\lambda\): arrival/completion rate mỗi giây.
- \(W\): thời gian xử lý trung bình tính bằng giây.

Ví dụ, nếu có 100 login attempts/giây và mỗi login tạo đúng một verify có thời gian trung bình 0,25 giây:

\[
L \approx 100 \times 0.25 = 25
\]

Trung bình có khoảng 25 phép verify đang chạy. Đây là ước lượng workload; khi queue tăng hoặc hệ thống không ổn định, phải tách queue wait khỏi service time.

### Tính riêng theo cohort

Nếu các profile có latency khác nhau:

\[
L_{\text{KDF}} \approx \sum_i \lambda_i W_i
\]

Trong đó \(\lambda_i\) là số operation/giây của cohort i và \(W_i\) là service time tương ứng.

Ví dụ minh họa:

- 90 Argon2id verifies/giây, trung bình 0,25 giây: 22,5 operation in-flight.
- 10 bcrypt verifies/giây, trung bình 0,08 giây: 0,8 operation in-flight.
- Tổng ước lượng: 23,3 KDF operations in-flight.

Nếu Argon2id memory cost là 64 MiB, phần memory cost tương ứng với 22,5 operation đồng thời xấp xỉ:

\[
22.5 \times 64 = 1440 \text{ MiB}
\]

Đây chưa phải RSS thực tế. Cần cộng overhead của runtime, native allocator, worker stacks, database, Redis, web server và OS. Đo RSS/peak memory trong test thay vì dựa duy nhất vào phép nhân.

### Rehash làm tăng số KDF operation

Nếu một phần login thành công chạy verify legacy rồi hash mới, một login request có thể tạo **hai KDF operations**. Vì vậy:

\[
\text{KDF ops/s} \ne \text{login requests/s}
\]

Ví dụ 100 login attempts/giây, 10% cần rehash-on-login:

- 100 verify operations/giây.
- 10 hash-new operations/giây.
- Tổng 110 KDF operations/giây, chưa tính retry hay các endpoint khác.

Hãy đo theo operation=verify/hash_new/rehash và theo scheme. Đừng ước lượng capacity bằng HTTP RPS đơn thuần.

## 6. Ngân sách RAM cho Argon2id và scrypt

Với Argon2id memory_cost 65536 KiB, một phép verify có vùng nhớ theo tham số khoảng 64 MiB.

| Argon2id verify đồng thời | Vùng nhớ KDF ước lượng |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 24 | 1,5 GiB |
| 32 | 2 GiB |
| 48 | 3 GiB |

Với scrypt, vùng nhớ lõi thường được ước lượng:

\[
M \approx 128 \times N \times r \text{ byte}
\]

Ví dụ N=32768, r=8 cho vùng nhớ lõi xấp xỉ 32 MiB, chưa tính overhead/provider constraints.

### Chọn KDF concurrency ceiling

Không đặt semaphore bằng phép chia toàn bộ RAM container cho memory_cost. Cần:

1. Đo baseline RSS khi chưa chạy KDF.
2. Đo peak RSS với một phép KDF trên runtime production-like.
3. Tăng concurrency theo bước và đo peak RSS/CPU.
4. Trừ memory budget dành cho heap, DB pools, web server, native allocator và OS.
5. Giữ safety margin cho burst, GC, allocator fragmentation và các workload đồng thời.
6. Xác minh node không swap/OOM trong soak và failover test.
7. Chọn local semaphore thấp hơn giới hạn thực nghiệm, sau đó kiểm tra global cluster budget.

**Một phép verify có thể dùng nhiều memory hơn con số m do tham số thể hiện.** Runtime, implementation, allocator và concurrency đều ảnh hưởng.

## 7. Benchmark Argon2id, bcrypt, scrypt và PBKDF2 đúng cách

So sánh thuật toán phải giữ rõ mục tiêu: đánh giá **profile đã được phê duyệt** trên hạ tầng cụ thể, không chọn profile yếu hơn chỉ vì nó nhanh.

| KDF | Tham số cần ghi | Tài nguyên cần theo dõi |
| --- | --- | --- |
| **Argon2id** | m (KiB), t, p, salt length, digest length, version. | RSS/peak RAM, CPU, verify latency, in-flight. |
| **bcrypt** | Prefix/version, cost, input byte behavior. | CPU, verify latency, saturation; kiểm tra giới hạn input theo thư viện. |
| **scrypt** | N, r, p, dkLen, maxmem/provider. | RAM, CPU, allocation errors, verify latency. |
| **PBKDF2-HMAC** | PRF, iterations, salt length, dkLen. | CPU, verify latency, throughput. |

### Nguyên tắc so sánh

- Dùng đúng parameters đang chạy hoặc policy mục tiêu đã được security review.
- Ghi library/runtime version, compiler/native backend, OS, CPU model, RAM và container limits.
- Đo hash-new và verify riêng; chúng có thể có latency/behavior khác nhau.
- Đo single-operation latency và concurrency throughput.
- Không so sánh Argon2id với 64 MiB với bcrypt cost tùy tiện rồi tuyên bố thuật toán nào “an toàn hơn” chỉ dựa trên thời gian.
- Đo cả current và legacy cohorts nếu chúng còn được xác minh.
- Không đưa parameters từ client vào benchmark service; dataset được provision bởi test harness.
- Ghi rõ bcrypt input byte behavior, đặc biệt với input dài và Unicode.
- Với pepper, đo cả key retrieval/cache path theo kiến trúc thật; không bỏ pepper để benchmark nhanh hơn.

### Benchmark tách biệt

Nên có ít nhất các lượt:

1. Argon2id verify current profile.
2. Argon2id hash-new current profile.
3. Legacy bcrypt/scrypt/PBKDF2 verify theo inventory.
4. Rehash flow: verify legacy + hash Argon2id mới.
5. Full login flow có DB, limiter, MFA decision và session.
6. Full peak workload với phân bố cohort tổng hợp.

## 8. Chuẩn bị môi trường benchmark có thể lặp lại

Trước khi chạy cần cố định và ghi lại:

- Commit/build/container image của auth service.
- Runtime, library KDF và native provider versions.
- CPU model, core count, memory, NUMA topology nếu liên quan.
- Container CPU quota, memory limit, worker count và thread settings.
- Số instance, region, autoscaling min/max và global KDF budget.
- Database version, schema, connection pool, indexes và cache state.
- Redis/rate limiter configuration, TTL, cluster topology.
- KMS/pepper provider, cache TTL và network path nếu sử dụng.
- TLS/gateway/load balancer settings.
- KDF profiles, input profiles, salt/digest lengths và policy version.
- Dataset synthetic và tỷ lệ request theo cohort.
- Load generator host capacity, network và script version.

Không thay đổi đồng thời nhiều yếu tố giữa hai lần benchmark. Nếu đổi KDF parameters, worker count và instance type cùng lúc, khó xác định yếu tố nào tạo ra khác biệt.

### Dữ liệu thử nghiệm

- Tạo synthetic users trong tenant/test environment riêng.
- Dùng mật khẩu giả, ngẫu nhiên và không tái sử dụng từ production.
- Tạo encoded hashes bằng đúng policy cần benchmark.
- Tạo đủ account để tránh mọi request dồn vào một limiter key.
- Chuẩn bị nhóm password đúng, password sai, account có MFA và legacy credentials.
- Có cleanup/reset strategy cho session, audit event, lockout counters và test accounts.
- Không ghi password, PHC string, pepper hoặc token vào report.

## 9. Các giai đoạn của một bài benchmark peak

Một lượt benchmark nên được chia rõ các giai đoạn:

| Giai đoạn | Mục đích | Điều quan sát |
| --- | --- | --- |
| **Preflight** | Xác nhận health, config, dataset và telemetry. | Không có lỗi cấu hình, limiter hoạt động. |
| **Smoke** | Gửi ít request để xác nhận luồng. | Response, KDF invocation và session đúng. |
| **Warm-up** | Làm nóng runtime, connection pool và cache theo kịch bản. | JIT/GC, cache warm-up, TLS setup. |
| **Baseline** | Đo tải thấp, xác định latency/resource bình thường. | p50/p95/p99, RSS, CPU, KDF duration. |
| **Ramp-up** | Tăng arrival rate theo bước. | Điểm bắt đầu queue/latency tăng. |
| **Peak steady-state** | Giữ tải đỉnh dự kiến đủ lâu. | SLO, throughput, error/rejection, resource headroom. |
| **Burst** | Mô phỏng đợt đăng nhập dồn trong thời gian ngắn. | Queue, admission, recovery sau burst. |
| **Soak** | Giữ tải vừa/đỉnh trong thời gian dài. | Memory leak, queue drift, GC, pool exhaustion. |
| **N-1/failover** | Mất node/region trong lúc có tải. | Capacity còn lại, p99, OOM, rate-limit consistency. |
| **Recovery** | Giảm tải và quan sát phục hồi. | Queue drain, latency, autoscaling scale-in. |

Thời lượng từng giai đoạn tùy môi trường và SLO. Không có một con số phút universal. Peak steady-state cần đủ lâu để vượt qua dao động ngắn hạn; soak cần đủ lâu để phát hiện vấn đề tích lũy.

## 10. Ví dụ k6: tạo tải theo arrival rate

Ví dụ dưới dùng k6 với executor ramping-arrival-rate. Dataset là synthetic accounts được tạo riêng trong staging; biến môi trường trỏ tới endpoint và dataset thử nghiệm.

~~~javascript
import http from "k6/http";
import { check } from "k6";
import { SharedArray } from "k6/data";

// Scenario này chỉ dùng synthetic accounts có credential hợp lệ.
// 401/429/5xx phải được tính là lỗi trong bài capacity login-success.
http.setResponseCallback(http.expectedStatuses(200, 202));

const users = new SharedArray("synthetic-login-users", function () {
  return JSON.parse(open("./synthetic-users.json"));
});

export const options = {
  scenarios: {
    login_peak: {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 500,
      stages: [
        { target: 20, duration: "2m" },
        { target: 50, duration: "3m" },
        { target: 100, duration: "5m" },
        { target: 100, duration: "5m" },
        { target: 0, duration: "2m" }
      ],
      gracefulStop: "30s"
    }
  },
  thresholds: {
    // Thay bằng SLO đã thống nhất cho môi trường benchmark.
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<1500", "p(99)<3000"]
  }
};

export default function () {
  const user = users[(__VU + __ITER) % users.length];

  const response = http.post(
    __ENV.BASE_URL + "/login",
    JSON.stringify({
      email: user.email,
      password: user.password
    }),
    {
      headers: { "Content-Type": "application/json" },
      tags: { scenario: "login_peak" }
    }
  );

  check(response, {
    "login flow reached an expected success step":
      (r) => r.status === 200 || r.status === 202
  });
}
~~~

**Lưu ý khi dùng ví dụ:**

- Các rate, VU và thresholds chỉ là giá trị minh họa; thay theo peak forecast, SLO và capacity của staging.
- synthetic-users.json chỉ chứa test credentials; không commit secret hoặc dữ liệu người dùng thật.
- Dataset phải đủ lớn để tránh một account duy nhất bị limiter/lockout làm sai kết quả.
- Nếu test MFA, cần mô hình hóa challenge và session continuation; không coi response “MFA pending” là login hoàn tất.
- Trong scenario login-success này, chỉ 200/202 là response được kỳ vọng. Với scenario mismatch có chủ đích, cấu hình expected status/metric riêng (ví dụ 401) để không làm sai http_req_failed; không đánh dấu 429/503 là thành công của capacity test.
- Kiểm tra dropped iterations, VU saturation, CPU và network của generator; generator thiếu capacity làm kết quả vô nghĩa.
- Không tag email/username vào metric k6; tags chỉ dùng cohort/scenario có cardinality thấp.
- Script kiểm tra status class minh họa việc ghi nhận response; cần assertion riêng cho outcome mong đợi của từng scenario để không biến 503 thành pass.
- Chạy trên staging hoặc môi trường được phê duyệt; không dùng script để flood production.

## 11. Tách scenario để biết bottleneck nằm ở đâu

Một lượt mixed workload phản ánh gần production nhưng khó chẩn đoán. Hãy chạy thêm các scenario riêng:

| Scenario | Nội dung | Mục tiêu |
| --- | --- | --- |
| **Verify-only current** | Account synthetic, hash current, password sai/đúng luân phiên. | Đo KDF capacity không bị session/MFA chi phối. |
| **Login success** | Password đúng, account active, session issuance. | Đo full success path. |
| **Login mismatch** | Password sai, credential hợp lệ. | Đo verify mismatch path. |
| **Unknown identifier** | Account không tồn tại, dummy KDF nếu policy dùng. | Đo anti-enumeration cost và global budget. |
| **MFA step-up** | Password match, MFA challenge/verify. | Đo dependency và session path sau KDF. |
| **Legacy verify** | bcrypt/scrypt/PBKDF2/Argon2id legacy. | Đo profile distribution và compatibility. |
| **Rehash-on-login** | Verify legacy rồi hash mới. | Đo hai KDF operations và CAS/storage overhead. |
| **Signup/reset/change** | Hash mới hoặc verify cũ + hash mới. | Đo tổng KDF workload của endpoint khác. |
| **Limiter pressure** | IP/identifier/global buckets đạt ngưỡng. | Đo request bị chặn trước KDF. |
| **Dependency degradation** | Redis/KMS/DB/session store chậm hoặc unavailable. | Xác minh fail-closed/degraded behavior. |

Không nên chạy tất cả scenario cùng lúc ngay từ đầu. Đầu tiên cô lập từng path để hiểu baseline; sau đó mới chạy mixed workload theo tỷ lệ đã mô hình hóa.

## 12. Metrics phải thu thập

### Request và authentication

- Offered arrival rate và actual achieved request rate.
- Request throughput theo route/scenario.
- Terminal login outcomes: session issued, invalid credentials, MFA pending, rate limited, capacity rejected, dependency error.
- HTTP 429/503 và timeout rate.
- KDF invocation count theo operation/scheme/result.
- Rehash attempt/commit/conflict/failure.

### Latency

- End-to-end login p50/p95/p99.
- KDF verify duration p50/p95/p99.
- KDF hash-new/rehash duration.
- KDF queue wait p50/p95/p99.
- DB lookup/query latency.
- Redis limiter latency.
- KMS/pepper provider latency nếu có.
- MFA/session store latency.

### Tài nguyên

- CPU utilization/throttling.
- RSS/working set/peak memory.
- Container memory limit và headroom.
- KDF in-flight theo process/cluster.
- Worker pool utilization.
- Queue depth và oldest queued age.
- Thread count, file descriptors và connection pools.
- GC pause/heap nếu runtime có GC.
- OOM kills/restarts và node pressure.

### Cardinality và quyền riêng tư

Metric labels chỉ dùng enum/allowlist như scheme, operation, result, region/service đã giới hạn. Không dùng email, username, IP đầy đủ, password, PHC string, salt, pepper, session ID hay request ID làm label.

**Không ghi password hoặc encoded hash trong benchmark output.** Load generator chỉ cần synthetic credential để gửi request; report nên giữ scenario name, policy version và thống kê tổng hợp.

## 13. PromQL minh họa cho dashboard benchmark

Các query sau chỉ minh họa theo tên metric; điều chỉnh theo instrumentation thực tế.

### KDF operations mỗi giây

~~~promql
sum by (scheme, operation) (
  rate(auth_kdf_operations_total[5m])
)
~~~

### p95 verify duration theo scheme

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

### Tổng KDF in-flight

~~~promql
sum(auth_kdf_inflight)
~~~

### Tỷ lệ capacity rejection

~~~promql
sum(rate(auth_kdf_capacity_rejected_total[5m]))
/
clamp_min(
  sum(rate(auth_kdf_operations_total[5m]))
  + sum(rate(auth_kdf_capacity_rejected_total[5m])),
  1
)
~~~

### Login terminal success rate

~~~promql
sum(rate(auth_login_terminal_total{result="session_issued"}[5m]))
/
clamp_min(
  sum(rate(auth_login_terminal_total[5m])),
  1
)
~~~

Query success rate chỉ đúng nếu auth_login_terminal_total đếm **mỗi logical flow kết thúc đúng một lần** và các result bao phủ đầy đủ terminal outcomes. Không lấy verify match chia verify_total để gọi là login success rate.

Với histogram classic, percentile được nội suy theo bucket; p95/p99 là ước lượng. Thiết kế bucket theo latency thực tế và SLO. Nếu không có traffic hoặc scrape mất, dashboard phải hiển thị no data/N/A thay vì báo 0% lỗi.

## 14. Đọc kết quả: throughput, latency và saturation

Ba đại lượng phải được đọc cùng nhau:

- **Throughput:** số request/KDF operation thực tế hoàn tất mỗi giây.
- **Latency:** thời gian người dùng chờ, gồm queue và xử lý.
- **Saturation:** mức sử dụng tài nguyên/queue so với giới hạn.

Một hệ thống có thể có throughput tăng trong lúc latency vẫn trong SLO; sau một điểm, queue bắt đầu tăng, p99 tăng nhanh và throughput hoàn tất không tăng thêm. Đó thường là vùng saturation.

### Cách nhận diện

| Quan sát | Diễn giải có thể có | Điều tra tiếp |
| --- | --- | --- |
| Throughput tăng, p99 ổn định, RSS/CPU còn headroom | Còn capacity. | Tăng tải theo bước. |
| Throughput đứng yên, p99 và queue wait tăng | Worker/KDF capacity bão hòa. | KDF slots, CPU/RAM, queue, throttling. |
| CPU cao, RAM còn headroom | CPU-bound KDF hoặc thread contention. | KDF duration, CPU quota, parallelism. |
| RAM cao/OOM, CPU không quá cao | Memory-hard concurrency quá lớn hoặc overhead. | Argon2id/scrypt in-flight, RSS, allocator. |
| Login endpoint chậm nhưng KDF duration ổn | Bottleneck ngoài KDF. | DB, Redis, MFA, session, network. |
| 429/503 tăng, KDF in-flight thấp | Admission/rate limiter hoặc dependency từ chối sớm. | Limiter backend, global budget, circuit breaker. |
| Verify match ổn nhưng session issued giảm | Lỗi sau password verify. | MFA, account policy, revision guard, session store. |
| Generator achieved rate thấp hơn target | Load generator hoặc network bị bão hòa. | VU allocation, CPU, NIC, dropped iterations. |

### Điểm capacity an toàn

Không chọn capacity chỉ ở nơi throughput cao nhất. Chọn mức mà:

- p95/p99 còn trong SLO.
- Error và capacity rejection nằm trong ngân sách.
- Queue không tăng liên tục.
- RSS/CPU còn safety headroom.
- Không có OOM/restart loop.
- Login hợp lệ không bị rate limit quá mức.
- Các dependency không bị đẩy tới saturation.
- Hệ thống vẫn đạt mục tiêu khi mất node/region theo yêu cầu resilience.

**Sustainable capacity** là mức tải có thể duy trì trong thời gian đo với SLO và safety margin; **maximum observed throughput** có thể chỉ là một điểm ngắn trước khi hệ thống sụp.

## 15. Peak burst, soak và N-1 capacity

### Burst test

Một peak thực tế có thể không đến đều. Ví dụ sau khi hệ thống phục hồi từ outage, nhiều client retry cùng lúc; đầu giờ làm việc, nhân viên đăng nhập đồng loạt; hoặc ứng dụng refresh session sau deploy.

Test burst phải xác định:

- Arrival rate tăng nhanh tới mức nào.
- Bucket limiter cho burst bao nhiêu.
- Queue có giới hạn không.
- KDF in-flight có vượt memory budget không.
- Request hợp lệ được phục vụ hay bị reject.
- Sau burst, queue drain mất bao lâu.
- Client retry có làm burst kéo dài không.

### Soak test

Giữ tải trong thời gian đủ dài để phát hiện:

- Memory leak hoặc native allocator không trả memory.
- Queue depth tăng dần.
- Connection pool cạn.
- Rate-limit key cardinality tăng bất thường.
- GC pause/heap growth.
- KMS/Redis connection churn.
- Session store hoặc audit/outbox backlog.

### N-1/failover benchmark

Nếu cụm có N node, phải đo khi chỉ còn N-1 node hoặc khi một region mất, theo mục tiêu availability đã chọn.

- Giữ nguyên workload peak forecast hoặc workload failover được xác định.
- Đo lại KDF concurrency trên mỗi node còn sống.
- Kiểm tra global KDF budget có được phân bổ lại an toàn.
- Kiểm tra Redis limiter state, rate-limit consistency và local semaphore.
- Theo dõi autoscaling delay/cold start.
- Kiểm tra KMS/pepper và session store ở region dự phòng.
- Đảm bảo không cấp session từ credential revision stale.
- Đo p95/p99, errors, queue và OOM trong cả failover lẫn recovery.

Không dùng tổng capacity của toàn cụm healthy để tuyên bố hệ thống đạt peak nếu yêu cầu vận hành còn bao gồm node/region loss.

## 16. Kiểm tra rate limiter và overload trong benchmark

Peak benchmark phải xác minh rate limiter đang bảo vệ dịch vụ, nhưng cũng phải đảm bảo load test không bị limiter làm sai câu hỏi đo.

Nên có hai loại test riêng:

1. **Capacity benchmark theo workload được phép:** cấu hình test quota/allowlist phù hợp để đo khả năng phục vụ request hợp lệ trong phạm vi đã duyệt.
2. **Abuse/overload benchmark:** xác minh IP, identifier, tenant và global limiter chặn đúng; request bị deny không gọi KDF.

Không tắt toàn bộ rate limiter trong bài end-to-end rồi kết luận production capacity. Cũng không đặt quota quá thấp khiến gần như mọi request bị 429 rồi tuyên bố auth service đạt peak.

### Các bất biến

- Request bị limiter deny không tăng KDF invocation.
- Request được allow nhưng không lấy được KDF semaphore không tăng verify count.
- Dummy verification, nếu có, đi qua cùng KDF budget.
- Successful login và mismatch đều tiêu thụ KDF resource.
- Rehash/hash-new được tính thêm operation cost.
- Limiter backend degraded không tự chuyển thành allow-all.
- 429/503 không tiết lộ account existence.
- Không có automatic retry làm nhân số KDF operations.

## 17. Thiết kế test data và kiểm soát ảnh hưởng

Dùng synthetic users và tenant riêng. Dataset cần đủ lớn để phân phối request, tránh một account bị lockout/rate limit làm sai kết quả. Mật khẩu thử nên là chuỗi giả, không giống hoặc tái sử dụng mật khẩu thật.

### An toàn dữ liệu

- Không export database production để tạo benchmark dataset.
- Không lưu credential production trong file k6, notebook hoặc CI artifact.
- Không ghi request body login.
- Không ghi encoded hash, salt, digest, pepper hoặc reset/session token.
- Không đưa email/username/IP vào metrics labels.
- Không để synthetic accounts có quyền truy cập dữ liệu thật hoặc tenant production.
- Tạo cleanup cho sessions, tokens, audit events và rate-limit counters sau test.
- Bảo vệ endpoint benchmark bằng network access policy và test credentials scope hẹp.

### Cô lập tài nguyên

- Dùng staging hoặc performance environment có cấu hình gần production.
- Có quota và stop condition cho load generator.
- Đặt giới hạn CPU/RAM và số request tối đa.
- Có người theo dõi dashboard/alert trong lúc test.
- Có kill switch để dừng traffic generator.
- Không chạy benchmark đồng thời với deployment hoặc migration khác nếu không phải scenario được định nghĩa.
- Không chạy flood test production nếu chưa có authorization và blast-radius plan.

## 18. Tình huống thực hành: peak RPS đạt nhưng p99 vượt SLO

Một auth service đạt 120 login requests/giây trong benchmark. Tuy nhiên p99 tăng lên nhiều giây, queue wait tăng, một số pod chạm memory limit và tỷ lệ 503 tăng.

### Phân tích

1. Xác nhận load generator thực sự đạt 120 arrival/s; kiểm tra dropped iterations và VU saturation.
2. Tách request throughput khỏi KDF operations/s; login rehash có thể tạo thêm hash-new.
3. Xem KDF p95/p99 và queue wait p95/p99 để biết chậm trong KDF hay trước KDF.
4. Xem Argon2id in-flight × memory_cost và RSS thực tế.
5. Kiểm tra CPU throttling và native allocator overhead.
6. Kiểm tra tỷ lệ legacy bcrypt/PBKDF2/scrypt và cost profile.
7. Kiểm tra DB, Redis limiter, KMS/pepper, MFA và session store.
8. Xem rate-limit decisions và capacity rejections; 503 có thể xảy ra trước KDF.
9. Chạy lại từng scenario riêng để cô lập bottleneck.
10. Đánh giá N-1 capacity; pod count healthy có thể che việc failover sẽ quá tải.

### Hướng xử lý

- Giới hạn KDF in-flight theo RAM/CPU budget.
- Tách queue wait khỏi KDF duration và đặt bounded queue.
- Tạm pause background rehash khi interactive login đạt peak.
- Tăng compute/memory hoặc tối ưu connection pool theo benchmark.
- Điều chỉnh global admission và autoscaling có giới hạn.
- Sửa bottleneck ở DB/Redis/MFA/session nếu KDF không phải nguyên nhân.
- Giữ nguyên KDF cost đã duyệt; mọi thay đổi policy phải review và benchmark lại.

**120 RPS không phải capacity hữu ích nếu p99 vượt SLO và hệ thống liên tục từ chối request hợp lệ.**

## 19. Mẫu báo cáo benchmark

Mỗi lần chạy cần tạo báo cáo có thể so sánh:

| Trường | Giá trị cần ghi |
| --- | --- |
| Test ID / thời gian | ID duy nhất, thời điểm và môi trường. |
| Build/image | Commit, image digest, release. |
| Hạ tầng | CPU, RAM, container limits, node/region count. |
| KDF policy | Scheme/profile/version; không ghi password/hash. |
| Workload | Mix valid/mismatch/MFA/legacy/rehash, arrival pattern. |
| Target vs actual rate | Arrival rate cấu hình và đạt thực tế. |
| Throughput | Requests/s, KDF operations/s, terminal sessions/s. |
| Latency | p50/p95/p99 end-to-end, verify và queue wait. |
| Errors | 401/429/503, timeout, provider error, capacity rejection. |
| Resources | CPU, RSS/peak RAM, in-flight, queue, OOM. |
| Limiter | Normal/degraded, quota behavior, backend latency. |
| Resilience | Healthy, N-1, region failover, recovery. |
| SLO result | Pass/fail và khoảng thời gian đánh giá. |
| Bottleneck | KDF, CPU, RAM, DB, Redis, KMS, MFA, session hoặc generator. |
| Decision | Capacity an toàn, headroom và việc cần làm tiếp. |

### So sánh hai lần chạy

Khi so sánh build A và B:

- Giữ cùng hardware, dataset size, workload mix và arrival schedule nếu mục tiêu là so code/library.
- Ghi rõ mọi khác biệt về KDF parameters, runtime, worker count và container limits.
- So percentile và error rate, không chỉ average.
- Xác minh load generator không phải bottleneck.
- Chạy lặp lại đủ số lần để nhận biết variance.
- Không tuyên bố cải thiện nếu throughput tăng nhưng p99, error hoặc resource headroom xấu đi.

## 20. Checklist production và nghiệm thu peak benchmark

1. **Có workload model** từ peak telemetry tổng hợp và forecast, không dùng danh sách credential production.
2. **Có phân bố KDF schemes/cost profiles** tương ứng inventory current/legacy.
3. **Tách KDF microbenchmark, component benchmark và end-to-end login benchmark.**
4. **Định nghĩa open-loop arrival rate và closed-loop concurrency**; ghi actual achieved rate và dropped iterations.
5. **Tính KDF operations/s riêng với login requests/s**, gồm rehash và hash-new.
6. **Ước lượng concurrency bằng Little’s Law**, kiểm chứng bằng in-flight metric.
7. **Tính memory budget** cho Argon2id/scrypt, đo RSS thực tế và safety headroom.
8. **Đo p50/p95/p99** cho login, verify, queue, DB, Redis, KMS và session.
9. **Theo dõi CPU/RAM/queue/worker/connection pools/OOM**, không chỉ throughput.
10. **Chạy warm-up, baseline, ramp, peak steady-state, burst, soak và recovery.**
11. **Chạy N-1/failover** theo mục tiêu resilience.
12. **Kiểm tra rate limiter/admission**: deny trước KDF, global budget, local semaphore và bounded queue.
13. **Dùng synthetic accounts/credentials**, không lưu password/hash/token trong log hoặc artifact.
14. **Tách scenario valid, mismatch, unknown/dummy, MFA, legacy và rehash.**
15. **Đo dependency errors và terminal session issuance**, không gọi password match là login success.
16. **Xác minh load generator đủ capacity** và không tạo coordinated omission không được nhận diện.
17. **Đặt stop condition/kill switch** và giới hạn blast radius.
18. **Chọn sustainable capacity theo SLO và headroom**, không dùng maximum short-lived throughput.
19. **Không tự giảm Argon2id/bcrypt/scrypt/PBKDF2 cost** để đạt con số throughput.
20. **Lưu report, config và test script version** để benchmark có thể lặp lại sau deploy.

**Ghi nhớ:** Benchmark login peak phải mô phỏng đúng số request đến, phân bố credential, KDF work, MFA và session path. Dùng open-loop để đo capacity dưới arrival rate mục tiêu, closed-loop để đánh giá client concurrency; tách request throughput khỏi KDF operations/s và terminal login success. Với Argon2id/scrypt, concurrency trực tiếp ảnh hưởng RAM; dùng Little’s Law để ước lượng rồi xác minh bằng RSS, queue và in-flight metrics. Nghiệm thu theo p95/p99, error budget, safety headroom và N-1 capacity. Khi hệ thống chạm giới hạn, quản lý admission và capacity; không hạ cấp password hashing để làm đẹp benchmark.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [k6 arrival-rate executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/), [k6 Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Các rate, latency threshold và capacity numbers trong ví dụ chỉ để minh họa; phải benchmark theo phần cứng, runtime, KDF policy, workload và SLO của hệ thống thực tế.
