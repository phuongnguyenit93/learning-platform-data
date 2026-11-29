# Kiểm thử sức tải, tăng dung lượng và hồi quy hiệu năng

## Mục tiêu và phạm vi

Trong chương **Kiểm thử**, bài này trình bày cách đánh giá một hệ thống Java dùng Redis khi lượng request, lượng dữ liệu và cấu hình thay đổi. Kết quả cần trả lời được hệ thống đáp ứng hợp đồng đến mức nào, chứ không chỉ tạo ra một con số operations/second cao.

Sau bài học, bạn có thể:

- Phân biệt benchmark lệnh Redis với kiểm thử tải ứng dụng.
- Thiết kế workload có command mix, dataset, TTL và phân bố key đại diện.
- Đánh giá latency đuôi, lỗi, công việc bị bỏ và giới hạn tài nguyên cùng lúc.
- Tăng cardinality/payload để đo dung lượng và phát hiện điểm chuyển hành vi.
- So sánh baseline với thay đổi mới trong điều kiện có thể đối chiếu.
- Đặt tiêu chí hồi quy và giữ lại bằng chứng để điều tra.

Các số trong bài là **giả định minh họa**, không phải kết quả đo Redis hoặc khuyến nghị cấu hình chung. Ví dụ công cụ phải được chạy trong môi trường thử nghiệm được phép, có giới hạn tải và phạm vi dữ liệu riêng.

## 1. Bốn câu hỏi khác nhau cần bốn loại phép thử

| Loại phép thử | Câu hỏi chính | Kết luận không nên suy thêm |
|---|---|---|
| Benchmark Redis/client | Cấu hình này xử lý command workload đã chốt như thế nào? | Không tự đại diện latency toàn API nghiệp vụ |
| Load test ứng dụng | Ở tốc độ request mục tiêu, hệ thống có đạt SLO không? | Không chứng minh chịu mọi mức tải cao hơn |
| Capacity/growth test | Dataset và backlog tăng thì tài nguyên/độ trễ thay đổi ra sao? | Không chỉ nhìn payload byte để suy RAM chính xác |
| Performance regression test | Thay đổi mới có làm xấu đi kết quả so với baseline phù hợp không? | Không quy mọi khác biệt do mã nếu môi trường đã đổi |

Có thể thêm stress test để tìm giới hạn, spike test cho tải tăng đột ngột, soak test cho hành vi kéo dài và recovery test khi trở lại tải bình thường. Mỗi loại cần mục tiêu và điều kiện dừng rõ.

Một test chỉ gửi SET vào một key nhỏ sẽ không đại diện một ứng dụng có JSON lớn, Hash nhiều field, Sorted Set lớn, Stream pending, TLS, serializer, database fallback và retry.

## 2. Chốt hợp đồng và tiêu chí trước khi chạy

### 2.1. Hồ sơ workload

```text
Mục tiêu nghiệp vụ:
Tốc độ request duy trì và đỉnh:
Tỷ lệ đọc/ghi/cache miss:
Số command Redis trung bình và phân bố trên mỗi request:
Kiểu dữ liệu, payload và số phần tử mỗi object:
Số key sống và số key mới theo thời gian:
TTL, refresh, delete và retention:
Phân bố truy cập, key nóng, tenant nóng:
Topology, persistence, replication và mức an toàn dữ liệu:
Client Java, pool, pipeline, timeout, retry và concurrency:
Thời gian warm-up, đo, tăng tải và recovery:
SLO và điều kiện dừng:
```

Cùng 1.000 request/giây có thể tạo tải Redis rất khác nếu một request gọi 1 GET còn request khác gọi 20 lệnh. Cần đếm ở cả tầng logical request và command.

### 2.2. Một ví dụ tiêu chí có thể kiểm tra

Giả định một API đọc profile cần hỗ trợ 1.000 request/giây với dataset đã chốt:

| Tiêu chí | Ví dụ mục tiêu giả định |
|---|---|
| Latency đầu cuối | p99 dưới 100 ms trong cửa sổ đo ổn định |
| Lỗi API | Dưới 0,5%, có phân loại timeout/rejection/HTTP |
| Công việc đầu vào bị bỏ | Không có dropped iteration trong phép thử mục tiêu |
| Tính đúng | Profile trả về phải khớp ID yêu cầu |
| Queue/in-flight | Không tăng không giới hạn trong giai đoạn ổn định |
| Dung lượng | Còn dự phòng theo policy được chốt, không vượt giới hạn hệ điều hành |
| Phục hồi | Sau spike, trở lại trạng thái bình thường trong thời hạn đã công bố |

Nếu p99 tốt nhưng một phần lớn request bị từ chối rất nhanh, hệ thống chưa đạt hợp đồng. Nếu tool không phát đủ tải, kết quả “đạt 1.000 request/giây” cũng chưa có bằng chứng.

### 2.3. Thông lượng hữu ích

Phân biệt:

```text
offered load: công việc dự định đưa vào
started load: công việc thực sự được phát
completed work: công việc đã hoàn tất
successful correct work: công việc hoàn tất, đúng dữ liệu và đúng deadline
```

Một hệ thống có thể tăng operations/second do retry, trong khi số request nghiệp vụ hoàn tất đúng giảm. Chỉ đếm command sẽ che sự suy giảm đó.

## 3. Dựng dataset và đường đi đại diện

### 3.1. Các chiều phải giữ rõ

| Chiều workload | Ví dụ cần chọn |
|---|---|
| Payload | Một giá trị cố định, phân bố kích thước, Unicode, JSON/schema thật |
| Cardinality | Số key khác nhau; không nhầm số lần SET với số key sống |
| Độ lớn collection | Field Hash, member Set/ZSet, chiều dài Stream/List |
| Hotness | Đều, một tập key nóng, tenant lớn hoặc một key tranh chấp |
| TTL | Dải TTL, đồng loạt hết hạn hay phân tán, refresh theo đọc/ghi |
| Hit/miss | Key tồn tại thật và miss có chủ đích |
| Routing | Primary, replica, Cluster slot và cross-slot theo thao tác |
| State | Cache lạnh, cache ấm, index/PEL/backlog ở mức cần thử |

Nếu ghi một triệu lần vào một nghìn key, dataset không trở thành một triệu key. Nếu muốn kiểm tra tăng dung lượng, key generator phải tạo cardinality đúng.

### 3.2. Tỷ lệ GET/SET không tự bằng cache hit rate

Một command mix 90% GET và 10% SET chưa chứng minh 90% cache hit. GET có thể trỏ tới key chưa được seed, đã hết hạn hoặc chưa được replica nhận.

Đo hit/miss theo semantics ứng dụng. Các counter `keyspace_hits`/`keyspace_misses` của Redis là số lookup theo cơ chế server, không mặc định trùng số request cache hit ở một service có nhiều lệnh. Tham chiếu [INFO](https://redis.io/docs/latest/commands/info/).

Khi cache miss làm gọi database, phải đo tải database và số request fan-out. Một benchmark Redis riêng không bao gồm chi phí đó.

### 3.3. Warm-up khác giai đoạn đo

Ứng dụng Java có thể cần thời gian cho JIT, connection, TLS, pool, serializer và cache. Dataset cũng có thể cần được seed và làm ấm theo hợp đồng.

Tách các giai đoạn:

```mermaid
flowchart LR
    A[Kiểm tra môi trường] --> B[Seed dataset]
    B --> C[Warm-up]
    C --> D[Đo ở tải mục tiêu]
    D --> E[Tăng tải hoặc tăng dữ liệu]
    E --> F[Đưa tải về bình thường]
    F --> G[Đo phục hồi và đối soát]
    G --> H[Dừng nguồn tải và cleanup]
```

Không trộn số liệu warm-up vào baseline ổn định nếu mục tiêu so steady state. Nếu mục tiêu là cold start, giữ nó thành một phép thử riêng với điều kiện khởi đầu có thể tái hiện.

### 3.4. Cách ly dữ liệu và phạm vi ảnh hưởng

Dùng Redis thử nghiệm riêng, namespace theo run và key strategy đi xuyên suốt client/service. Tuy nhiên, namespace không cách ly CPU, RAM, disk hay replication; load test có thể làm chậm workload khác trên cùng server.

Không chạy stress trên Redis dùng chung chỉ vì key có prefix `test:`. Nếu phải dùng hạ tầng chia sẻ, cần có giới hạn và điều phối tương ứng với quyền sử dụng môi trường.

## 4. Mô hình phát tải: closed và open

### 4.1. Closed model

Một nhóm người dùng/worker cố định gửi request mới sau khi request trước hoàn tất. Khi hệ thống chậm, mỗi worker gửi ít request hơn nên tốc độ đầu vào giảm.

Mô hình này phù hợp với một số hành vi người dùng có vòng lặp chờ. Nhưng nó không tự kiểm tra được hệ thống khi request tiếp tục tới với tốc độ độc lập trong lúc service đang chậm.

### 4.2. Open model

Request hoặc iteration được bắt đầu theo một arrival rate, độc lập hơn với thời gian hoàn tất của lần trước. Khi service chậm, cần nhiều worker/in-flight hơn để giữ tốc độ phát.

Nếu tool không có đủ worker hoặc generator cạn tài nguyên, một phần iteration có thể không được bắt đầu. Phải báo phần bị bỏ, không coi chúng như request đã thành công với latency bằng zero.

Các mô hình và executor tương ứng được mô tả tại [k6 open/closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/) và [constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/).

### 4.3. Công việc không được quan sát có thể làm latency trông đẹp

Nếu chỉ tạo request mới sau khi request cũ xong, các request vốn sẽ tới trong khoảng hệ thống bị tắc không có mẫu đo tương ứng. Đây là một nguồn sai lệch thường liên quan tới coordinated omission.

Open model không tự sửa mọi vấn đề đo. Vẫn phải ghi scheduled/start/completion, dropped work, queue của generator và cách histogram xử lý timeout. Một chart latency đẹp không đủ nếu lượng công việc dự định phát đã bị giảm đáng kể.

## 5. Dùng công cụ đúng lớp

### 5.1. redis-benchmark cho phép đo nền

Ví dụ một lệnh minh họa dành cho endpoint thử nghiệm chuyên dụng:

```text
redis-benchmark -h redis-bench.test -p 6379 -t set,get -n 200000 -c 32 -P 1 -d 256 -r 100000 --csv
```

Ý nghĩa trong phạm vi cơ bản:

- Chỉ chạy nhóm test SET và GET được chọn.
- Dùng số request, connection và payload đã chốt.
- `-P 1` không tăng pipeline depth ngoài một request theo cấu hình này.
- Random keyspace có phạm vi được chọn bằng `-r`.
- Xuất kết quả CSV để lưu cùng cấu hình.

Tên host là ví dụ; cần cấu hình đúng endpoint, ACL/TLS và phiên bản tool trước khi chạy. Công cụ có thể tạo/ghi dữ liệu theo key generator riêng, nên không dùng vào một database có dữ liệu cần giữ.

Các test SET và GET được chọn không nên bị diễn giải thành một workload nghiệp vụ hỗn hợp theo tỷ lệ mong muốn. Keyspace range cũng không chứng minh mọi key đã tồn tại cho GET. Xem [Redis benchmark guide](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/).

### 5.2. Pipeline phải giống điều muốn đo

Tăng `-P` có thể tăng throughput do nhiều command cùng đang bay. Nhưng số connection, cách batch và thời gian chờ của từng request đã đổi.

Không so baseline `P=1` với candidate `P=32` rồi quy toàn bộ thay đổi cho phiên bản Redis. Không lấy throughput pipeline rất sâu để hứa latency của request ứng dụng đồng bộ một lệnh/lần.

### 5.3. memtier_benchmark cho workload linh hoạt

memtier có các lựa chọn về read/write mix, key pattern, expiration, nhiều client/thread và Cluster theo phiên bản. Nó hữu ích khi cần mô tả workload Redis phong phú hơn benchmark đơn giản. Xem [memtier_benchmark](https://github.com/redis/memtier_benchmark).

Cần ghi đầy đủ tham số và hiểu phạm vi từng tham số. Ví dụ một rate limit tính theo client khác với tổng rate toàn bộ process. Connection trong Cluster cũng có thể nhân theo node; không coi số client là tổng socket của mọi cấu hình.

### 5.4. Kịch bản ứng dụng Java

Để đo API thật, đưa tải qua đường HTTP/RPC/service tương ứng, giữ serializer, cache policy, pool, TLS và các phụ thuộc. Nếu mục tiêu là riêng đoạn CPU serialize trong Java, có thể dùng một microbenchmark phù hợp rồi xem kết quả như một phép đo thành phần.

Một vòng lặp Java tự viết GET đồng bộ có thể hữu ích để thử nhanh, nhưng không tự có mô hình arrival rate, histogram, warm-up, timeout accounting hoặc bảo vệ khỏi generator bottleneck. Không xem một vòng lặp `currentTimeMillis` là bộ kiểm thử hiệu năng hoàn chỉnh.

## 6. Ví dụ k6 kiểm tra API có dùng Redis

Giả định môi trường đã seed 10.000 profile với ID dạng `<RUN_TOKEN>-user-<0..9999>` và có endpoint đọc `/api/profiles/{id}`. Đây là hợp đồng API giả định để minh họa; phải đổi theo ứng dụng thật. Redis vẫn được truy cập qua chính Java service.

```javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;
const runToken = __ENV.RUN_TOKEN;

if (!baseUrl || !runToken) {
  throw new Error('BASE_URL and RUN_TOKEN are required for the test environment');
}

export const options = {
  scenarios: {
    profile_reads: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.005'],
    http_req_duration: ['p(99)<100'],
    checks: ['rate>0.999'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const index = (__VU * 997 + __ITER) % 10000;
  const profileId = `${runToken}-user-${index}`;
  const response = http.get(
    `${baseUrl}/api/profiles/${encodeURIComponent(profileId)}`,
    { timeout: '2s', tags: { name: 'profile-read' } }
  );

  let body = null;
  try {
    body = response.json();
  } catch (_) {
    // Assertion bên dưới ghi nhận payload không hợp lệ.
  }

  check(response, {
    'status is 200': (r) => r.status === 200,
    'profile matches request': () => body !== null && body.id === profileId,
  });
}
```

Những lựa chọn cần hiểu:

- Một iteration gửi một request trong ví dụ này, nên arrival rate 100 iteration/giây tương ứng mục tiêu request tương ứng khi tool phát đủ.
- Công thức chọn ID chỉ là phân bố đơn giản có thể tái hiện, không phải một bộ sinh uniform hoặc phân bố key nóng đã được chứng minh.
- `name` cố định giúp nhóm request; vẫn cần kiểm soát cardinality của các tag/URL trong hệ quan sát được dùng.
- Kiểm tra cả status và ID để response nhanh nhưng sai dữ liệu không được coi là thành công.
- Ngưỡng 100 ms, 0,5%, số VU và thời gian 2 phút chỉ minh họa cơ chế; không thay cho SLO/phép đo đã thiết kế.

`checks` và HTTP error là các metric khác nhau; check sai không mặc định khiến mọi tool kết thúc với failed status nếu không có threshold phù hợp. Xem [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

Nếu có `dropped_iterations`, cần xem VU, generator và độ chậm của hệ thống trước khi tuyên bố đã chịu đủ offered load. Xem [k6 dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

## 7. Các chỉ số phải được xem cùng nhau

### 7.1. Latency có nhiều phạm vi

```text
chờ tại generator
+ network tới ứng dụng
+ chờ executor/pool
+ logic Java/serialize
+ chờ client Redis
+ network và thực thi Redis
+ decode/callback
+ tạo response
```

Latency server của một GET khác latency caller của Lettuce và khác latency HTTP đầu cuối. Đừng trừ hai percentile độc lập rồi coi hiệu là thời gian một thành phần.

### 7.2. Nhìn phân bố, không chỉ trung bình

| Chỉ số | Điều giúp nhận ra |
|---|---|
| p50 | Hành vi điển hình trong mẫu đo |
| p95/p99/p99.9 | Đuôi trễ theo mức đủ mẫu và độ chính xác histogram |
| Error/timeout/rejection | Công việc không hoàn tất theo hợp đồng |
| In-flight/queue depth | Tải đang tích lũy chờ xử lý |
| Arrival/completion rate | Có giữ được tốc độ mục tiêu và bắt kịp không |
| Goodput | Công việc đúng và kịp hạn thực sự có ích |

Không tính p99 tổng bằng trung bình p99 của các instance hoặc các phút. Cần dữ liệu/histogram có thể gộp theo cách đúng, hoặc báo từng phạm vi rõ ràng. Cũng cần đủ mẫu cho percentile đuôi: với một tập rất nhỏ, p99.9 dễ phản ánh một quan sát đơn lẻ.

Nếu chỉ tính latency của request thành công, phải báo riêng request timeout/lỗi và hạn chờ của chúng. Không để chúng biến mất khỏi kết luận về chất lượng dịch vụ.

### 7.3. Cả Redis và JVM

Thu theo thời gian, với chu kỳ quan sát hợp lý:

```text
Redis:
  CPU, memory, RSS, keyspace, eviction/expiration
  clients, commandstats, replication, persistence
  latency theo lệnh khi được hỗ trợ/cấu hình

Java:
  request latency/errors, command latency
  heap, GC pause, executor/pool wait, event-loop delay
  connection/reconnect, in-flight, queue rejection, retry

Hạ tầng/generator:
  CPU, network, disk, giới hạn container, throttling
  scheduled/started/dropped work và tài nguyên phát tải
```

Có thể bắt đầu bằng các lệnh đọc trạng thái trên endpoint được phép:

```text
INFO memory
INFO clients
INFO stats
INFO commandstats
INFO replication
INFO persistence
```

Các field phụ thuộc phiên bản; counter tổng cần lấy chênh lệch trong khoảng đo, chú ý reset/restart. Tham chiếu [INFO](https://redis.io/docs/latest/commands/info/).

### 7.4. Slow log không thay latency đầu cuối

`SLOWLOG GET` giúp điều tra command thực thi chậm theo cơ chế server. Nó không bao phủ toàn thời gian network, chờ pool hoặc callback Java. Slow log rỗng không chứng minh caller không bị chậm.

Cần cấu hình threshold/retention theo mục tiêu và bảo vệ nội dung có thể xuất hiện trong log. Xem [SLOWLOG GET](https://redis.io/docs/latest/commands/slowlog-get/).

## 8. Tăng dung lượng: đo nhiều điểm thay vì đoán từ payload

### 8.1. Hai hướng tăng khác nhau

- Tăng **số key/đối tượng**: nhiều profile, session, marker hoặc Stream partition hơn.
- Tăng **độ lớn một đối tượng**: một Hash nhiều field, ZSet nhiều member, List/Stream dài hoặc payload lớn hơn.

Hai hướng có thể gây nút thắt khác nhau. Một key rất lớn có thể làm lệnh đọc/xóa tốn thời gian dù tổng số key còn nhỏ. Nhiều key nhỏ có thể tạo overhead và áp lực expiration khác một vài key lớn.

### 8.2. Ước lượng độ dốc từ số liệu

Giả định cùng workload và cùng loại dữ liệu:

```text
M0 = memory trước seed
M1 = memory sau N1 đối tượng
M2 = memory sau N2 đối tượng

bước tăng trung bình gần khoảng đo:
bytes_per_object ≈ (M2 - M1) / (N2 - N1)
```

Đây là suy luận cục bộ, không phải công thức chính xác cho mọi cardinality. Object encoding, allocator, fragmentation, metadata, TTL và cấu trúc phụ có thể làm độ dốc đổi.

Dùng nhiều mức và lấy mẫu `MEMORY USAGE` của các dạng key đại diện. Lệnh này ước lượng bộ nhớ key theo cơ chế lấy mẫu tương ứng, không phải toàn RAM server. Xem [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/).

### 8.3. Ví dụ tính giữ dữ liệu

Giả định hệ thống tạo mới 1.000 marker/giây, mỗi marker sống một giờ, không gia hạn và tốc độ ổn định:

```text
số marker sống gần trạng thái ổn định ≈ 1.000 × 3.600
                                         = 3.600.000 marker
```

Nếu dùng phép đo cục bộ giả định 300 byte/marker gồm phần chi phí đang đo:

```text
3.600.000 × 300 = 1.080.000.000 byte
```

Đó chưa là ngân sách RAM cuối cùng. Cần cộng/đo các phần ngoài phạm vi, dự phòng khi tải đỉnh, replica, buffer và hoạt động persistence. Nếu retry gia hạn TTL hoặc marker không được xóa như dự kiến, công thức số sống thay đổi.

### 8.4. used_memory, RSS và maxmemory không đồng nhất

Bộ nhớ mà Redis báo cho dữ liệu/allocator, resident memory của tiến trình và ngưỡng maxmemory là các đại lượng khác nhau. Cần xem giới hạn container/hệ điều hành, replication/AOF buffers và chi phí đỉnh phù hợp.

Không đặt maxmemory bằng toàn bộ RAM khả dụng rồi coi dataset chưa vượt maxmemory là đủ. Không assert RSS giảm ngay khi xóa hàng loạt key hoặc dùng UNLINK; thu hồi và trả bộ nhớ có semantics riêng.

Tối ưu encoding và dung lượng cần được đánh giá theo loại dữ liệu/phiên bản; xem [Redis memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/).

## 9. Chạm giới hạn bộ nhớ làm thay đổi workload

Với chính sách eviction, khi dung lượng tăng, key có thể bị loại. Cache hit giảm làm database fallback tăng; workload không còn giống giai đoạn trước dù offered HTTP rate giữ nguyên.

Với `noeviction`, lệnh cần thêm bộ nhớ có thể lỗi thay vì âm thầm giữ throughput ghi. Cần đếm lỗi và tác động nghiệp vụ. Xem [Redis eviction policies](https://redis.io/docs/latest/develop/reference/eviction/).

Các phép thử nên phân biệt:

```text
trước khi có eviction
trong chế độ eviction ổn định theo policy
lúc bị từ chối ghi
sau khi giảm tải hoặc dọn dữ liệu
```

Một kết quả chỉ ghi operations/second có thể không nhận ra tỷ lệ hit, thành công ghi hoặc tải database đã thay đổi mạnh.

Nếu mục tiêu là queue/Stream không được phép mất công việc, việc key bị eviction không chỉ là một thay đổi hit rate. Cần tiêu chí tính đúng riêng cho backlog và retention.

## 10. Persistence, replication và topology phải giống điều muốn cam kết

### 10.1. Đừng so mức an toàn dữ liệu khác nhau

Một cấu hình tắt persistence, không replica và plaintext có thể nhanh hơn một cấu hình có AOF, replica và TLS, nhưng đó không phải cùng một hợp đồng hạ tầng.

Ghi lại chính sách RDB/AOF, replication, lưu trữ và các hoạt động nền. Phép thử dài hơn có thể cần bao phủ snapshot/rewrite hoặc các hoạt động thật sự xuất hiện trong vận hành. Xem [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

### 10.2. Tăng shard không tự chia một key nóng

Một key nằm trên một shard theo mô hình Cluster. Tăng consumer, connection hoặc shard không tự chia nội dung một Hash/ZSet/Stream rất nóng thành nhiều phần.

Đo phân bố theo shard và key/tenant phù hợp. Một giá trị trung bình CPU toàn cụm có thể thấp trong khi một shard đã bão hòa. Cần giữ đúng cách hash tag của key sản xuất khi thử.

### 10.3. Replica read có semantics riêng

Đọc replica có thể đổi latency và throughput nhưng cũng đổi freshness. Không chỉ đo nhanh hơn mà bỏ kiểm tra version/read-your-writes nếu ứng dụng có yêu cầu đó.

Trong tải cao, replication lag hoặc đường fallback sang primary còn có thể làm kết quả khác. Capacity test phải giữ cả hợp đồng dữ liệu lẫn chỉ số tốc độ.

## 11. Tăng tải có kiểm soát và xác định khả năng phục hồi

Một kịch bản giả định:

| Pha | Tải | Mục tiêu |
|---|---|---|
| Baseline thấp | 100 request/giây | Xác minh đường đo và tính đúng |
| Mục tiêu | 1.000 request/giây | Đánh giá SLO đã chốt |
| Các bậc tăng | 1.250, 1.500, 2.000... | Tìm vùng latency/queue bắt đầu xấu |
| Giữ tải | Một mức đủ lâu theo mục tiêu | Xem ổn định hay queue/heap tiếp tục tăng |
| Trở lại bình thường | 1.000 rồi 100 | Đo thời gian xả backlog/phục hồi |

Số và thời lượng cần dựa trên mục tiêu, không sao chép thành công thức chung. Mỗi bậc nên có thời gian quan sát đủ cho các chỉ số liên quan; một bậc rất ngắn có thể chỉ đo khả năng buffer tạm.

Điều kiện dừng có thể gồm tỷ lệ lỗi vượt policy, queue vượt giới hạn, mất dữ liệu, dung lượng đỉnh không còn an toàn hoặc hạ tầng bị ảnh hưởng ngoài phạm vi. Stop phát tải khác với kill Redis: cần kế hoạch kết thúc và đối soát sau dừng.

### Backlog và thời gian bắt kịp

Giả định backlog 1.800.000 công việc, producer tiếp tục 500/giây, worker xử lý bền vững 1.500/giây:

```text
thời gian bắt kịp ≈ backlog / (tốc độ xử lý - tốc độ vào)
                = 1.800.000 / 1.000
                = 1.800 giây
```

Đây là phép tính dưới giả định tốc độ ổn định. Nếu tốc độ xử lý không lớn hơn tốc độ vào, backlog không giảm. Throughput đỉnh ngắn trong benchmark không đủ làm bằng chứng tốc độ bền vững đó.

## 12. Hồi quy hiệu năng phải so cùng điều kiện

### 12.1. Baseline cần có danh tính

Lưu cùng kết quả:

```text
commit ứng dụng và cấu hình
Redis/client/JDK/framework/tool versions
image/digest và cấu hình CPU/RAM/disk/network
persistence, replica, TLS, topology
workload, key distribution, seed, payload và TTL
warm-up, thời gian đo, arrival model và giới hạn generator
histogram/metric raw hoặc export phù hợp
số liệu lỗi, correctness, queue và memory
```

Không so candidate dataset 10 triệu key với baseline 1 triệu key rồi gọi chênh lệch là hồi quy do một dòng code. Có thể cần test growth riêng, còn regression suite giữ dataset cố định.

### 12.2. Kết hợp ngưỡng tuyệt đối và tương đối

Ví dụ giả định, không phải kết quả đo:

| Chỉ số ở cùng tải | Baseline | Candidate | Chênh lệch |
|---|---:|---:|---:|
| API p99 | 28 ms | 42 ms | Tăng 50% |
| Tỷ lệ lỗi | 0,05% | 0,06% | Tăng 0,01 điểm phần trăm |
| Memory tại cùng dataset | 1,00 GB | 1,18 GB | Tăng 18% |

Candidate có thể vẫn dưới SLO p99 100 ms nhưng tăng 50% là tín hiệu cần xem lại nếu ngân sách hồi quy nhỏ hơn. Ngược lại, một cải thiện tương đối từ 200 xuống 150 ms vẫn không đạt SLO 100 ms.

Công thức so một chỉ số mà giá trị lớn hơn là xấu:

```text
relative_change = (candidate - baseline) / baseline
```

Với tỷ lệ lỗi rất gần zero, báo cả chênh lệch điểm phần trăm và số request lỗi; chỉ dùng phần trăm tương đối có thể gây hiểu nhầm.

### 12.3. Nhiễu và độ tin cậy

Chạy các lần lặp đủ cho quyết định và xem độ biến thiên. Khi nghi môi trường thay đổi, có thể chạy baseline/candidate xen kẽ hoặc có control phù hợp thay vì chỉ đo baseline buổi sáng và candidate lúc CI bận.

Không chỉ lấy lần tốt nhất của candidate so với lần xấu nhất baseline. Cũng không kết luận thống kê quá mạnh từ một p99 của một lần chạy ngắn. Cần lưu dữ liệu và mô tả giới hạn bằng chứng.

CI dùng chung có thể phù hợp smoke performance hoặc phát hiện suy giảm lớn; quyết định capacity nghiêm ngặt thường cần môi trường ổn định hơn. Mục tiêu của gate phải tương xứng chất lượng phép đo.

### 12.4. Đừng chữa gate bằng cách nới ngưỡng trước khi hiểu nguyên nhân

Khi thất bại, kiểm tra lần lượt workload có đổi, generator có đủ sức, latency ở lớp nào tăng, command mix có đổi, GC/pool có xấu, và dữ liệu/TTL/eviction có tương đương không.

Nếu thay đổi có chủ đích đổi mức lưu bền hoặc tính đúng, có thể chấp nhận một đánh đổi hiệu năng, nhưng quyết định phải được ghi lại cùng baseline mới. Không cập nhật baseline chỉ để biểu đồ trở lại màu xanh.

## 13. Trình tự điều tra khi thấy chậm

| Quan sát | Hướng kiểm tra |
|---|---|
| HTTP p99 tăng, Redis command execution thấp | Pool/executor/network/serialize, queue client và phụ thuộc khác |
| Redis CPU/shard cao, một command tăng nhiều | Complexity, key lớn, script, command amplification |
| Latency tăng khi payload lớn | Network, encode/decode, buffer và GC |
| Memory tăng cùng TTL refresh | Cardinality thực, lifetime, index/marker và retention |
| Hit rate giảm gần maxmemory | Eviction, key distribution, TTL và database fallback |
| Chỉ xấu khi persistence chạy | Disk, fork/COW, workload ghi và giới hạn RAM |
| Tool phát không đủ request | Generator CPU, VU/client, dropped work và network |
| Hồi phục chậm sau spike | Queue, retry storm, backlog và năng lực downstream |

Tài liệu [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) cung cấp các nhóm nguyên nhân ở server và hạ tầng. Dùng nó cùng metric Java và generator, không quy mọi chậm trễ cho một thành phần chỉ từ một dashboard.

Mỗi lần điều tra nên thay một nhóm biến có ý nghĩa, giữ các yếu tố còn lại ổn định hoặc ghi rõ nếu không thể. Một lần cùng đổi pool, pipeline, payload và AOF sẽ khó biết thay đổi nào tạo kết quả.

## 14. Báo cáo và bài thực hành

Một báo cáo có thể giữ ngắn nhưng phải đủ để kiểm tra kết luận:

```text
Câu hỏi và hợp đồng:
Môi trường/phiên bản/cấu hình:
Dataset và workload:
Mô hình phát tải và tải thực sự phát/hoàn tất:
Latency, lỗi, tính đúng và dropped work:
Queue, CPU, memory, persistence/replication:
Điểm giới hạn và hành vi sau giảm tải:
So baseline, độ biến thiên và giới hạn phép đo:
Kết luận cùng điều kiện áp dụng:
Artifact kết quả và thông tin tái hiện:
```

Bài thực hành trên môi trường riêng:

1. Chọn một API Java có dùng Redis, công bố command mix và SLO giả định.
2. Seed dataset nhỏ có số key/payload/TTL rõ ràng, kiểm tra tính đúng trước khi tăng tải.
3. So một benchmark Redis thành phần với latency API; giải thích các phần không được benchmark bao phủ.
4. Chạy cùng workload ở nhiều bậc tải, ghi offered/started/completed/correct work.
5. Tăng riêng số đối tượng, sau đó tăng riêng kích thước đối tượng; đo nhiều điểm memory và latency.
6. Thử phân bố key đều và một tập key nóng; xem metric theo shard nếu có Cluster.
7. Đưa tải về mức bình thường, đo thời gian phục hồi và đối soát dữ liệu.
8. Tạo một thay đổi có kiểm soát, so với baseline cùng điều kiện và dùng cả ngưỡng tuyệt đối/tương đối.
9. Dừng nguồn tải, dọn đúng namespace hoặc hủy môi trường do fixture sở hữu, giữ artifact kết quả theo policy.

Kết quả cần chỉ ra mức tải và dung lượng đã được chứng minh, kèm điều kiện và giới hạn. Một con số throughput đơn lẻ không thay thế bằng chứng rằng dữ liệu đúng, deadline được giữ và hệ thống có thể phục hồi khi tải thay đổi.