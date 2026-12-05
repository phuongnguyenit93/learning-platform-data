# Phân biệt mô hình tải mở và mô hình tải đóng

## 1. Hai cách tạo tải mô phỏng hai loại hệ thống khác nhau

Khi kiểm thử tải, mô hình tải quyết định thời điểm phát sinh công việc mới. Hai mô hình phổ biến là **mô hình tải đóng (closed workload model)** và **mô hình tải mở (open workload model)**.

- Mô hình đóng giữ một số lượng client/virtual user cố định. Một user thường đợi operation hiện tại hoàn tất, nghỉ theo think time rồi mới bắt đầu operation tiếp theo. Tốc độ tạo request vì vậy phụ thuộc vào response time của hệ thống.
- Mô hình mở lên lịch arrival độc lập với thời điểm operation trước hoàn tất. Request mới vẫn đến theo arrival rate đã định ngay cả khi request cũ đang chậm. Số operation in-flight có thể tăng khi latency tăng.

Điểm khác biệt quan trọng nhất là **tải mới có tiếp tục đến khi hệ thống chậm đi hay không**. Chọn sai mô hình có thể làm kết quả throughput, latency, queue và resource utilization khác xa production.

## 2. Mô hình tải đóng (closed model)

Mô hình đóng mô phỏng một population client hữu hạn. Mỗi virtual user có một vòng lặp:

1. Gửi một transaction hoặc request.
2. Chờ response hoàn tất.
3. Nghỉ một khoảng think time.
4. Bắt đầu transaction tiếp theo.

Nếu có `N` user, mỗi user chỉ có tối đa một transaction đang thực thi tại một thời điểm. Khi server phản hồi chậm, các user đang chờ không tạo thêm request mới. Offered load tự giảm theo response time.

```mermaid
sequenceDiagram
    participant U1 as Virtual user 1
    participant U2 as Virtual user 2
    participant S as Service
    U1->>S: Request A
    U2->>S: Request B
    Note over U1,U2: Hai user chờ response
    S-->>U1: Response A
    U1->>U1: Think time
    S-->>U2: Response B
    U2->>U2: Think time
    U1->>S: Request C
    U2->>S: Request D
```

Mô hình này phù hợp với workload mà client thật sự chờ response trước khi phát operation tiếp theo, ví dụ người dùng tương tác trên website, ứng dụng desktop hoặc một nhóm client hữu hạn có nhịp thao tác tuần tự.

### 2.1. Công thức throughput của closed model

Với một population gồm `N` user, response/cycle time trung bình `R` và think time trung bình `Z`, throughput transaction xấp xỉ:

\[
X = \frac{N}{R + Z}
\]

Trong đó:

- `X`: số transaction hoàn tất mỗi giây.
- `N`: số user đồng thời trong population.
- `R`: thời gian một transaction, từ lúc bắt đầu đến khi hoàn tất theo boundary đã chọn.
- `Z`: think time giữa hai transaction.

Ví dụ có 100 user, mỗi transaction mất trung bình 0,4 giây và think time là 1,6 giây:

\[
X = \frac{100}{0.4 + 1.6} = 50\ transactions/s
\]

Nếu response time tăng lên 1,4 giây và think time vẫn là 1,6 giây:

\[
X = \frac{100}{1.4 + 1.6} \approx 33.3\ transactions/s
\]

Throughput giảm vì mỗi user dành nhiều thời gian chờ hơn. Đây là hành vi đúng nếu production thực sự có 100 user tuần tự chờ response rồi mới thao tác tiếp.

Nếu một transaction gồm nhiều HTTP request, `X` là transaction/second. Request/second còn phụ thuộc số request trung bình trong mỗi transaction và nhánh nghiệp vụ được thực hiện. Luôn ghi rõ đơn vị đo.

### 2.2. Think time phải phản ánh hành vi client

Think time là khoảng thời gian user suy nghĩ hoặc thực hiện hành động ngoài hệ thống giữa hai transaction. Nó có thể là hằng số, phân phối ngẫu nhiên hoặc phụ thuộc loại thao tác.

- Think time bằng 0 tạo workload user gửi transaction liên tục ngay sau response; đây vẫn là closed model.
- Think time quá dài làm offered load thấp hơn thực tế.
- Không có think time trong khi production user đọc trang, nhập liệu hoặc chuyển màn hình có thể làm test quá tải service.
- Think time cố định có thể tạo nhịp đồng bộ giả tạo nếu tất cả user cùng bắt đầu một lúc. Có thể dùng jitter hoặc phân phối phù hợp với dữ liệu thực tế.

Đặt think time theo hành vi quan sát được hoặc workload specification. Không chọn tùy ý chỉ để đạt một con số RPS mong muốn.

## 3. Mô hình tải mở (open model)

Mô hình mở xác định lịch arrival độc lập với response time của operation trước. Ví dụ test tạo 100 request mới mỗi giây trong 5 phút. Nếu service đang xử lý chậm, generator vẫn tiếp tục lên lịch arrival theo rate đã chọn.

```mermaid
sequenceDiagram
    participant G as Arrival scheduler
    participant S as Service
    G->>S: Arrival 1
    G->>S: Arrival 2
    G->>S: Arrival 3
    Note over S: Các request còn in-flight
    G->>S: Arrival 4 (đúng lịch)
    S-->>G: Response 1
    G->>S: Arrival 5 (đúng lịch)
    S-->>G: Response 2
```

Mô hình mở phù hợp với traffic đến từ population bên ngoài không chờ response của service để quyết định arrival tiếp theo, ví dụ API ingress nhận traffic từ nhiều client độc lập, webhook, event ingestion, message producer hoặc lịch job phát sinh theo thời gian.

Trong mô hình mở, concurrency không cố định. Nếu arrival rate giữ nguyên nhưng response time tăng, số operation đang chờ hoặc đang xử lý sẽ tăng. Đây là tín hiệu quan trọng để đánh giá queue, thread, connection pool, memory và khả năng chịu tải.

### 3.1. Arrival rate và throughput là hai đại lượng khác nhau

- **Offered arrival rate:** số operation được lên lịch hoặc phát sinh tại điểm tạo tải mỗi giây.
- **Admitted/accepted rate:** số operation được hệ thống nhận vào qua admission control.
- **Completion throughput:** số operation hoàn tất mỗi giây.
- **Dropped/rejected rate:** số operation bị bỏ, từ chối hoặc không thể khởi chạy đúng lịch.

Khi hệ thống ổn định và không drop/reject, arrival rate, accepted rate và completion throughput có thể gần nhau trong cửa sổ đo đủ dài. Khi quá tải, chúng có thể tách xa nhau. Ví dụ generator lên lịch 200 request/s nhưng service chỉ hoàn tất 120 request/s; phần chênh lệch có thể đang nằm trong queue, bị reject, timeout hoặc bị generator bỏ lỡ.

Không báo cáo throughput 120 request/s như thể test đã phát 120 request/s nếu offered load thực tế là 200 request/s. Cần ghi cả offered, accepted, completed và dropped để giải thích hệ thống đã xử lý tải ra sao.

## 4. Little’s Law: liên hệ giữa arrival, latency và concurrency

Little’s Law mô tả một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- `L`: số operation trung bình đang ở trong hệ thống (in-flight/WIP).
- `λ`: throughput trung bình qua cùng boundary, tính bằng operation/second.
- `W`: thời gian trung bình một operation ở trong boundary đó.

Ví dụ nếu hệ thống nhận và hoàn tất ổn định 80 request/s, latency trung bình là 0,25 giây:

\[
L = 80 \times 0.25 = 20\ requests
\]

Trung bình có khoảng 20 request in-flight trong boundary được đo. Nếu latency trung bình tăng lên 2 giây trong khi throughput vẫn 80 request/s:

\[
L = 80 \times 2 = 160\ requests
\]

Số request đồng thời tăng lên khoảng 160. Điều này có thể làm tăng request context, queue entries, thread/virtual thread, buffer và connection lease.

Little’s Law áp dụng cho số liệu trung bình trên cùng một boundary và trong trạng thái ổn định đủ phù hợp. Không lấy p95 latency thay cho `W` trung bình, không ghép arrival rate ở ingress với latency chỉ đo ở một downstream stage rồi diễn giải như cùng hệ thống. Trong giai đoạn queue đang tăng hoặc giảm mạnh, hệ thống chưa ở steady state; dùng công thức như một kiểm tra xu hướng, không coi đó là dự báo chính xác tức thời.

## 5. So sánh trực tiếp

| Đặc điểm | Closed model | Open model |
|---|---|---|
| Cách tạo tải | Population user cố định lặp transaction | Arrival được lên lịch độc lập với completion |
| Điều kiện tạo operation mới | Operation trước hoàn tất, thường cộng think time | Theo arrival schedule/rate |
| Concurrency | Thường bị giới hạn bởi số user và số request mỗi user | Biến động theo arrival rate và thời gian xử lý |
| Khi latency tăng | Offered load giảm tự nhiên | Offered load vẫn tiếp tục theo lịch; in-flight có thể tăng |
| Think time | Thường là thành phần của user cycle | Không dùng để điều khiển arrival rate; có thể mô hình hóa trong logic nghiệp vụ nhưng arrival scheduler vẫn độc lập |
| Dễ quan sát saturation | Có thể làm throughput giảm mà không tạo backlog tương đương traffic ngoài đời | Thể hiện rõ queue growth, overload, rejection và latency tail khi rate vượt capacity |
| Workload phù hợp | Người dùng/client hữu hạn chờ response | Traffic/event arrival độc lập với response của service |
| Rủi ro mô hình | Underload khi production arrival không phụ thuộc response | Generator có thể không đủ VU/CPU/network để duy trì lịch arrival |

Không có mô hình nào luôn tốt hơn. Mô hình đúng là mô hình phản ánh cách workload thật đến hệ thống cần kiểm thử.

## 6. Khi service chậm: hai mô hình cho kết quả khác nhau

Giả sử service ban đầu xử lý request trong 100 ms.

- Với 100 VU closed model và think time 900 ms, mỗi VU tạo khoảng một transaction mỗi giây. Tổng offered load xấp xỉ 100 transaction/s.
- Khi response time tăng lên 1 giây, mỗi VU chỉ bắt đầu transaction mới sau khoảng 1 giây response cộng 0,9 giây think time. Offered load giảm còn khoảng 52,6 transaction/s.
- Với open model đặt 100 arrival/s, arrival vẫn tiếp tục ở 100/s khi response time tăng lên 1 giây. Số request in-flight trung bình có thể tăng lên khoảng 100 nếu hệ thống vẫn hoàn tất 100/s ổn định; nếu service không thể duy trì throughput đó, backlog hoặc rejection sẽ xuất hiện.

Closed model tự giảm tải khi service chậm. Open model tiếp tục đưa áp lực vào hệ thống, gần hơn với một ingress có arrival độc lập. Vì vậy, closed model có thể cho thấy latency và throughput khá ổn định trong khi một workload open tương ứng đã bắt đầu tích lũy queue hoặc timeout.

## 7. Queue growth và điểm mất ổn định

Gọi `λ` là arrival rate được nhận vào queue và `μ` là tốc độ service có thể hoàn tất. Khi:

- `λ < μ`: queue có cơ hội ổn định nếu workload và service time không biến động quá mức.
- `λ ≈ μ`: hệ thống ít headroom; burst nhỏ hoặc service time tăng có thể làm queue/latency tăng mạnh.
- `λ > μ` kéo dài: backlog tăng cho tới khi queue đầy, request timeout, load shedding hoặc tài nguyên bị cạn.

Một queue vô hạn biến chênh lệch arrival/service thành memory retention. Một queue hữu hạn bảo vệ memory nhưng cần policy rõ khi đầy: reject, drop, pause producer hoặc backpressure. Trong load test, hãy đo queue depth/bytes, enqueue wait, rejection và time-in-queue, không chỉ CPU utilization.

Open model rất hữu ích để tìm sustainable arrival rate và kiểm tra hành vi khi vượt ngưỡng. Không nên chỉ chạy ở mức thấp hơn capacity vì test đó không xác minh được overload behavior.

## 8. Coordinated omission và latency bị đánh giá thấp

Coordinated omission xảy ra khi load generator chỉ phát operation tiếp theo sau khi operation trước hoàn tất, trong khi production có thể tiếp tục tạo arrival trong khoảng thời gian service bị chậm.

Ví dụ một VU closed model gửi request, chờ 2 giây vì server stall rồi mới gửi request kế tiếp. Trong 2 giây đó, VU không tạo các arrival mà một open source có thể đã phát. Latency report chỉ chứa request thực sự được gửi nên có thể bỏ qua trải nghiệm của những arrival lẽ ra xảy ra trong thời gian stall.

Để giảm sai lệch:

- Chọn open model nếu production arrival độc lập với completion.
- Ghi scheduled arrival time và actual start time của operation.
- Theo dõi generator delay, missed/dropped iterations và queue tại generator.
- Phân biệt latency từ lúc scheduled, từ lúc thực sự gửi và từ lúc service nhận request.
- Dùng histogram/correction phù hợp khi công cụ hỗ trợ, nhưng không dùng post-processing để thay thế mô hình arrival đúng.

Closed model không sai khi mô phỏng user tương tác tuần tự. Sai lệch xuất hiện khi dùng nó để đại diện cho nguồn arrival độc lập mà không nhận ra offered load tự giảm theo latency.

## 9. Chọn mô hình theo workload thực tế

### 9.1. Closed model phù hợp khi

- Có số client/user đồng thời hữu hạn và tương đối ổn định.
- Client chờ response trước khi gửi transaction tiếp theo.
- Think time là một phần thực của hành vi người dùng.
- Mục tiêu là đo trải nghiệm của population user nhất định.
- Ví dụ: người dùng đăng nhập, mở trang, đọc nội dung, nhập form rồi gửi.

### 9.2. Open model phù hợp khi

- Arrival rate được quyết định bên ngoài service đang đo.
- Nhiều client độc lập tiếp tục gửi request dù một số request trước đang chậm.
- Có event stream, webhook, scheduled batch hoặc producer phát message theo rate.
- Mục tiêu là kiểm tra capacity tại offered rate xác định và hành vi overload.
- Ví dụ: API gateway nhận traffic từ hàng nghìn client, telemetry ingestion, webhook burst hoặc event consumer nhận message từ broker.

### 9.3. Hybrid workload

Production thường có nhiều lớp workload. Ví dụ một hệ thống có user tương tác tuần tự, webhook độc lập và batch job chạy theo lịch. Có thể kết hợp:

- Closed scenario để mô phỏng population người dùng và think time.
- Open scenario để phát webhook/event theo arrival profile.
- Các workload class có quota, priority và resource budget riêng.

Khi kết hợp, ghi rõ rate và concurrency của từng class. Tránh cộng số VU của closed scenario với arrival rate của open scenario rồi gọi chung là một concurrency target.

## 10. Ví dụ với k6: closed model bằng constant-vus

Trong k6, `constant-vus` là executor dạng closed: giữ số VU cố định chạy iteration liên tục. Mỗi VU chỉ bắt đầu iteration tiếp theo sau khi iteration hiện tại hoàn tất.

```javascript
import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  scenarios: {
    interactive_users: {
      executor: 'constant-vus',
      vus: 50,
      duration: '5m',
    },
  },
};

export default function () {
  http.get('https://service.example.test/catalog');
  sleep(1.5); // Think time sau khi response hoàn tất.
}
```

Ở ví dụ này, có 50 VU; mỗi VU chờ request hoàn tất rồi nghỉ 1,5 giây trước iteration tiếp theo. Nếu endpoint chậm, số iteration/second giảm tự nhiên.

`constant-vus` giới hạn VU, không đặt một RPS cố định. RPS đo được phụ thuộc response time, think time và số request trong mỗi iteration.

## 11. Ví dụ với k6: open model bằng constant-arrival-rate

`constant-arrival-rate` lên lịch bắt đầu iteration theo rate và time unit, độc lập với thời điểm iteration trước hoàn tất. k6 dùng VU khả dụng để thực thi các iteration đó.

```javascript
import http from 'k6/http';

export const options = {
  scenarios: {
    api_arrivals: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
};

export default function () {
  http.get('https://service.example.test/catalog');
}
```

Ví dụ đặt lịch 100 iteration mỗi giây trong 5 phút. Vì mỗi iteration chỉ có một HTTP request, offered request rate dự kiến là 100 request/s khi generator đủ capacity. Nếu iteration có ba request, iteration rate 100/s không đồng nghĩa 100 request/s; số request phát ra có thể xấp xỉ 300/s nếu cả ba luôn được thực hiện.

`preAllocatedVUs` là số VU cấp trước; `maxVUs` giới hạn số VU tối đa mà executor có thể dùng. Nếu iteration chậm và không còn VU khả dụng, k6 có thể ghi nhận `dropped_iterations`. Khi thấy metric này, test không duy trì được toàn bộ arrival schedule; phải tăng capacity generator hoặc giảm target rate sau khi xác minh nguyên nhân, rồi chạy lại. Không báo cáo kết quả như thể service đã nhận đủ offered load.

## 12. Không nhầm iteration rate với request rate

Load tool có thể định nghĩa arrival theo iteration, transaction, message hoặc HTTP request. Ví dụ một iteration có thể:

1. Gọi endpoint lấy token.
2. Đọc catalog.
3. Gửi cart update.
4. Checkout.

Nếu arrival rate là 20 iteration/s và mỗi iteration phát 4 request, tổng request rate có thể gần 80 request/s, tùy nhánh, retry và request bị bỏ qua. Với transaction nhiều bước, cần đo cả:

- Iterations/transactions scheduled, started và completed.
- Request count theo endpoint.
- Arrival rate tại ingress.
- Retry và redirect count.
- Dropped iteration và client-side error.

Ghi đơn vị rõ trong test plan và dashboard. Không so sánh `transactions/s` của một tool với `requests/s` của tool khác.

## 13. Generator cũng có giới hạn tài nguyên

Một open model cần generator đủ sức duy trì lịch arrival ngay cả khi target chậm. Nếu generator thiếu CPU, memory, socket, ephemeral port hoặc VU, kết quả sẽ phản ánh giới hạn generator thay vì service.

Theo dõi phía generator:

- CPU utilization và throttling.
- Memory/RSS, GC và allocation rate nếu generator chạy trên JVM.
- VU/worker đang dùng và giới hạn tối đa.
- Socket/FD count, ephemeral ports và connection reuse.
- Network bandwidth, packet loss và DNS/connect latency.
- Scheduled vs actual iteration start, dropped iteration và local queue.

Nếu generator đạt max VU hoặc CPU 100%, không thể kết luận service có capacity tương ứng với offered rate cấu hình. Có thể cần phân tán generator trên nhiều host, giảm chi phí script hoặc dùng network topology gần production hơn.

## 14. Thiết kế arrival profile cho open model

Không phải mọi open workload đều là một hằng số phẳng. Arrival profile có thể là:

| Profile | Đặc điểm | Dùng để |
|---|---|---|
| Constant rate | Arrival đều theo thời gian | Xác định sustainable rate và steady-state resource budget |
| Ramp-up | Rate tăng dần theo lịch | Tìm điểm bắt đầu saturation và headroom |
| Step load | Rate tăng theo từng bậc rồi giữ ổn định | So sánh latency/queue/resource tại từng mức |
| Spike/burst | Tăng mạnh trong thời gian ngắn | Kiểm tra queue capacity, backpressure và recovery |
| Periodic wave | Rate lên xuống theo chu kỳ | Mô phỏng traffic theo giờ/ngày hoặc batch schedule |
| Randomized arrival | Arrival có biến động ngẫu nhiên | Mô phỏng traffic phân tán, tránh nhịp đều giả tạo |

Constant arrival dễ phân tích nhưng có thể bỏ qua burst và correlation của production. Dùng trace/histogram arrival thực tế nếu có, sau khi loại bỏ thông tin nhạy cảm và chuẩn hóa dữ liệu.

## 15. So sánh hai mô hình trong một thử nghiệm

Khi muốn so sánh, giữ cố định các yếu tố cần thiết:

- Cùng endpoint/request mix và payload distribution.
- Cùng dataset, cache state, database và dependency capacity.
- Cùng thời gian warm-up và steady-state window.
- Cùng SLO và boundary đo latency.
- Cùng phiên bản service, JVM flags, container CPU/memory limits.
- Ghi rõ think time/closed population hoặc arrival schedule/open rate.

Không so sánh hai test chỉ vì chúng cùng có “100 user”. 100 VU closed không tương đương 100 arrival/s open. Một bên tạo tải theo vòng lặp user; bên kia tạo arrival theo lịch. Hãy so sánh theo workload semantics và offered rate/throughput thực tế.

## 16. Dùng closed model để kiểm tra resource budget

Closed model giúp đo resource cost của một population user nhất định:

- CPU per transaction và tổng CPU khi số user tăng.
- Heap allocation rate và live set theo số transaction in-flight.
- Thread/virtual thread, worker pool và queue.
- Connection pool active/idle/pending.
- File descriptor/socket count và connection reuse.
- GC pause và response time theo population.

Tăng dần số VU để quan sát điểm throughput không tăng tương ứng, latency bắt đầu vượt SLO hoặc pool/queue chạm giới hạn. Vì user chờ response, closed model có thể không tạo backlog giống traffic open; dùng nó cho câu hỏi “bao nhiêu user tuần tự có trải nghiệm đạt SLO?”

## 17. Dùng open model để xác minh capacity và overload budget

Open model giúp kiểm tra service ở offered arrival rate xác định:

- CPU utilization/throttling tại mỗi rate.
- Heap/direct memory và allocation khi in-flight tăng.
- Queue depth/bytes, pending task và backpressure.
- Worker/platform thread và virtual thread đang hoạt động.
- Connection pool pending/acquire timeout.
- FD/socket count, TCP state và connection churn.
- Throughput hoàn tất so với offered/accepted rate.
- p50/p95/p99 latency, timeout, reject và error rate.

Tăng rate theo bậc, giữ đủ lâu để queue/resource ổn định, rồi thử một bước vượt capacity có kiểm soát để xác minh admission control, load shedding và recovery. Không tiếp tục tăng vô hạn khi queue/memory đã vượt safety threshold.

## 18. Các pha load test cần có

Một test plan có thể gồm:

1. **Warm-up:** khởi động JIT, connection pool, cache và runtime; không dùng giai đoạn này làm steady-state result.
2. **Baseline:** tải thấp để xác nhận chức năng và mức resource nền.
3. **Ramp/step:** tăng VU hoặc arrival rate theo mô hình đã chọn.
4. **Steady state:** giữ một mức tải đủ lâu để đo latency, throughput và resource plateau.
5. **Peak/burst:** mô phỏng traffic spike hoặc arrival profile cao hơn bình thường.
6. **Overload:** kiểm tra reject/backpressure/timeout khi vượt sustainable capacity.
7. **Recovery:** giảm hoặc dừng arrival và đo thời gian queue, memory, pool, thread trở về baseline.
8. **Soak:** duy trì tải dài để phát hiện leak, resource accumulation và degradation theo thời gian.

Không dùng một bài test ngắn để kết luận không có leak. Leak thường thể hiện qua trend tăng dần sau nhiều chu kỳ hoặc thời gian dài.

## 19. Phân tích kết quả theo mô hình

Dashboard nên tách các đại lượng:

| Nhóm | Closed model | Open model |
|---|---|---|
| Load driver | VU count, think time, transaction cycle | Scheduled arrival rate, actual start rate, dropped iterations |
| Service input | Request rate phát sinh từ VU | Offered/admitted arrival rate |
| Completion | Transaction/request throughput | Completion throughput và tỷ lệ so với offered rate |
| Concurrency | VU active và request in-flight | In-flight operation, queue và worker active |
| Latency | Response/cycle latency của request thực sự gửi | Scheduled-to-start, client latency và server latency |
| Saturation | VU cycle chậm, throughput giảm, pool/CPU/GC | Queue growth, in-flight tăng, timeout/reject và resource saturation |

Đối với cả hai mô hình, đo p50/p95/p99, error rate, timeout, CPU, heap, GC, thread, FD, socket, pool và queue. Với open model, ghi thêm offered rate và dropped arrivals; với closed model, ghi population và think time.

## 20. Ví dụ xác định capacity bằng open model

Giả sử test theo arrival rate tăng dần:

| Offered rate | Completed rate | Latency p95 | Queue depth | CPU |
|---:|---:|---:|---:|---:|
| 50 req/s | 50 req/s | 120 ms | 0–2 | 35% |
| 100 req/s | 99 req/s | 180 ms | 1–5 | 58% |
| 150 req/s | 145 req/s | 420 ms | 5–20 | 78% |
| 200 req/s | 160 req/s | 1,8 s | Tăng liên tục | 95% |

Các số liệu chỉ minh họa. Ở 200 req/s, completion throughput không theo kịp offered rate và queue tăng liên tục. Đây là dấu hiệu tải đã vượt sustainable capacity trong điều kiện test. Không nên tuyên bố capacity là 200 req/s chỉ vì generator đã cấu hình rate đó. Có thể chọn mức vận hành thấp hơn, có headroom, rồi kiểm tra lại SLO và resource budget.

Ở production, sustainable capacity còn phụ thuộc request mix, payload, dependency, replica count, cache hit ratio và traffic burst. Một con số RPS không có workload definition sẽ không đủ ý nghĩa.

## 21. Ví dụ phân tích closed model

Giả sử số VU tăng theo từng mức và think time giữ 1 giây:

| VU | Transaction throughput | Latency trung bình | CPU |
|---:|---:|---:|---:|
| 20 | 18 txn/s | 100 ms | 20% |
| 50 | 42 txn/s | 180 ms | 45% |
| 100 | 65 txn/s | 540 ms | 82% |
| 150 | 68 txn/s | 1,2 s | 96% |

Các số liệu chỉ minh họa. Khi tăng từ 100 lên 150 VU, throughput gần như không tăng nhưng latency tăng mạnh. Hệ thống có thể đã chạm saturation; thêm user chỉ làm thời gian chờ dài hơn. Closed model trả lời được trải nghiệm của population user tăng dần, nhưng không trực tiếp cho biết service sẽ xử lý ra sao nếu arrival tiếp tục ở 150 transaction/s bất kể response time.

## 22. Kết hợp với resource budget của JVM/container

Khi kiểm thử module quản lý tài nguyên runtime, hãy xác định giới hạn và metric trước khi chạy:

- **CPU:** quota/core, throttling, process CPU và CPU per operation.
- **Heap:** `Xmx`, live set, allocation rate, GC pause và old-gen occupancy.
- **Off-heap/native:** direct buffer, NMT, RSS/PSS và container memory.
- **Thread:** platform/virtual thread count, executor worker, queue và PID limit.
- **File/socket:** open FD, TCP state, connection churn và ephemeral port.
- **Connection pool:** max, active, idle, pending, acquire latency và timeout.
- **Queue/buffer:** item count, retained bytes, wait time, rejection/drop và backpressure.
- **Deadline:** request timeout, queue wait, downstream timeout và cleanup reserve.

Closed model giúp xem resource per-user/per-transaction và scaling theo population. Open model giúp xem aggregate resource khi arrival tiếp tục trong lúc service chậm. Hai góc nhìn bổ sung nhau khi xác minh resource budget.

## 23. Những sai lầm thường gặp

- **Coi 100 VU là 100 request/s:** closed VU còn phụ thuộc response time và think time. Đo throughput thực tế.
- **Dùng closed model cho arrival độc lập:** service chậm làm offered load tự giảm. Dùng open model nếu production arrival vẫn tiếp tục.
- **Dùng open model cho user tuần tự:** có thể tạo request chồng lấn không giống client thật. Mô phỏng think time và concurrency theo hành vi user.
- **Nhầm offered rate với completed throughput:** khi quá tải hai số khác nhau. Báo cả scheduled, accepted, completed và dropped.
- **Bỏ qua dropped iteration:** generator không phát đủ arrival nhưng dashboard vẫn hiển thị target rate. Theo dõi generator metrics.
- **Không đo think time:** closed model có thể tạo workload quá nặng hoặc quá nhẹ.
- **So sánh hai model bằng cùng số VU:** hai model có semantics khác nhau. So sánh theo workload definition và rate thực tế.
- **Chỉ xem average latency:** tail latency có thể vượt SLO. Theo dõi p95/p99 và histogram.
- **Dùng Little’s Law ngoài steady state hoặc sai boundary:** kết quả concurrency suy ra không có ý nghĩa. Dùng cùng boundary và số trung bình.
- **Không kiểm tra generator:** CPU/network/VU limit có thể làm arrival schedule bị trễ.
- **Không kiểm tra queue:** CPU chưa 100% nhưng queue có thể đã tăng do downstream bottleneck hoặc thread/connection limit.
- **Dùng test ngắn để kết luận không leak:** cần soak và recovery test.
- **Không mô phỏng burst:** constant rate có thể bỏ qua peak traffic và queue pressure.

## 24. Checklist chọn mô hình và chạy test

- Arrival trong production có phụ thuộc response của client không?
- Client có chờ response và think time trước transaction tiếp theo không?
- Target là user population, request arrival, transaction arrival hay message arrival?
- Đã chọn closed, open hay hybrid theo semantics thực tế chưa?
- Think time và request mix có dữ liệu hỗ trợ không?
- Open arrival rate có được duy trì độc lập với completion không?
- Generator có đủ CPU, memory, network, VU và socket capacity không?
- Có đo scheduled/actual start, offered/accepted/completed/dropped không?
- Có đo in-flight, queue count/bytes, worker, connection pool và latency tail không?
- Đã định nghĩa warm-up, steady state, peak, overload, recovery và soak chưa?
- Đã xác định resource limits của JVM/container và SLO trước khi test chưa?
- Kết quả có ghi rõ đơn vị iteration/transaction/request/message không?
- Đã kiểm tra coordinated omission và generator delay chưa?
- Có xác định sustainable rate với headroom thay vì chỉ nhìn peak throughput không?

## 25. Kết luận

Closed model giữ population client cố định và chỉ tạo transaction tiếp theo sau khi transaction trước hoàn tất, thường cộng think time. Khi service chậm, offered load tự giảm. Open model lên lịch arrival độc lập với completion; khi service chậm, operation in-flight và queue có thể tăng, làm lộ saturation, backpressure và overload behavior.

Chọn mô hình dựa trên cách workload thật đến hệ thống. Dùng closed model để mô phỏng user/client hữu hạn chờ response; dùng open model để xác minh capacity dưới arrival rate độc lập; kết hợp hybrid khi production có nhiều loại traffic. Luôn phân biệt offered arrival rate với accepted/completed throughput, đo latency theo boundary rõ ràng, theo dõi dropped iteration và capacity của generator. Kết hợp kết quả với CPU, heap/off-heap, thread, FD/socket, connection pool và queue metrics để xác định sustainable load cùng headroom cho service.
