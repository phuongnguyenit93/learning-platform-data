# Tạo tải, tìm nút thắt và giải thích thay đổi p50, p95, p99

Trong mô-đun **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối kiến thức về CPU, bộ nhớ, hệ điều hành, mạng, lưu trữ và hệ phân tán để giải thích hiệu năng và độ tin cậy của một hệ thống hoàn chỉnh. Trong chương **Thực hành tích hợp**, bài này hướng dẫn cách tạo tải có kiểm soát, đo độ trễ, tìm nút thắt cổ chai và diễn giải thay đổi của các phân vị p50, p95, p99.

Một con số thời gian phản hồi trung bình không đủ để mô tả trải nghiệm của mọi người dùng. Một dịch vụ có thể trả lời nhanh với phần lớn yêu cầu nhưng rất chậm với một nhóm nhỏ. Ngược lại, độ trễ trung vị có thể tăng nhẹ trong khi throughput tăng mạnh và tỷ lệ lỗi vẫn thấp. Muốn đánh giá một thay đổi hiệu năng, cần đọc các phân vị cùng throughput, lỗi, mức sử dụng tài nguyên và thời gian chờ ở từng tầng.

Bài thực hành sử dụng ví dụ API tìm kiếm và một công cụ tạo tải như k6. Các số liệu minh họa trong bài là dữ liệu giả định để giải thích cách phân tích, không phải kết quả đo của một hệ thống cụ thể.

## 1. Đặt câu hỏi và giả thuyết trước khi tạo tải

Một phép đo hiệu năng hữu ích phải trả lời một câu hỏi cụ thể. Ví dụ:

- Khi số yêu cầu tăng từ 100 lên 500 request/giây, throughput còn tăng hay đã bão hòa?
- Sau khi thêm chỉ mục cơ sở dữ liệu, p50, p95 và p99 thay đổi ra sao?
- Khi tăng số worker, độ trễ giảm hay chỉ làm CPU và kết nối cơ sở dữ liệu quá tải?
- Một cache mới cải thiện phần lớn request hay chỉ những request có cache hit?
- Khi một dịch vụ phụ thuộc chậm, hàng đợi và p99 của API tăng như thế nào?

Trước khi chạy, hãy ghi lại giả thuyết có thể kiểm chứng. Ví dụ:

> Giả thuyết: thêm chỉ mục cho điều kiện lọc phổ biến sẽ giảm thời gian truy vấn cơ sở dữ liệu. Nếu cơ sở dữ liệu là nút thắt chính, p95 và p99 của API tìm kiếm sẽ giảm ở cùng mức tải, throughput có thể tăng, còn CPU ứng dụng và tỷ lệ lỗi không tăng đáng kể.

Một giả thuyết tốt chỉ rõ:

1. Thay đổi hoặc yếu tố đang được kiểm tra.
2. Thành phần được cho là nút thắt.
3. Chỉ số dự kiến thay đổi.
4. Điều kiện so sánh cần giữ nguyên.
5. Kết quả nào sẽ bác bỏ giả thuyết.

Không nên bắt đầu bằng việc tăng tải và thay nhiều cấu hình cùng lúc. Nếu thay đổi nhiều yếu tố trong một lượt, sẽ khó biết yếu tố nào tạo ra kết quả.

## 2. Các chỉ số cần đo

### Latency và throughput

**Latency (độ trễ)** là thời gian một yêu cầu đi từ điểm bắt đầu đo tới khi có kết quả ở điểm kết thúc đo. Cần xác định rõ điểm đo. Độ trễ client nhìn thấy có thể gồm thời gian chờ kết nối, truyền qua mạng, xử lý ở gateway, chờ hàng đợi, truy vấn cơ sở dữ liệu và truyền phản hồi.

**Throughput (thông lượng)** là số đơn vị công việc hoàn tất trong một đơn vị thời gian, thường là request/giây đối với API. Cần phân biệt:

- **Offered load:** tốc độ mà bộ tạo tải cố gắng gửi yêu cầu.
- **Accepted rate:** tốc độ dịch vụ chấp nhận yêu cầu.
- **Completed throughput:** tốc độ yêu cầu có phản hồi hoàn tất trong khoảng đo, bao gồm cả phản hồi lỗi. Nên báo thêm **successful throughput** để biết tốc độ hoàn tất thành công.

Ba con số này có thể khác nhau. Nếu bộ tạo tải nhắm tới 500 request/giây nhưng dịch vụ chỉ hoàn tất 350 request/giây, 150 request/giây còn lại có thể bị xếp hàng, từ chối, timeout hoặc chưa được gửi do giới hạn của bộ tạo tải.

### p50, p95 và p99 là gì?

Giả sử thu thập độ trễ của tất cả yêu cầu trong một khoảng đo rồi sắp xếp từ thấp đến cao:

- **p50 (50th percentile, trung vị):** khoảng 50% số yêu cầu có độ trễ bằng hoặc thấp hơn giá trị này.
- **p95 (95th percentile):** khoảng 95% số yêu cầu có độ trễ bằng hoặc thấp hơn giá trị này; 5% còn lại chậm hơn.
- **p99 (99th percentile):** khoảng 99% số yêu cầu có độ trễ bằng hoặc thấp hơn giá trị này; 1% còn lại chậm hơn.

Ví dụ, nếu p95 là 300 ms, điều đó có nghĩa khoảng 95% mẫu đo hoàn tất trong 300 ms hoặc ít hơn. Không có nghĩa mọi yêu cầu đều hoàn tất trong 300 ms.

Với \(n\) mẫu độ trễ đã sắp xếp \(x_1 \le x_2 \le \ldots \le x_n\), một cách tính phân vị đơn giản theo nearest-rank là:

\[
k = \lceil p \times n \rceil,\qquad P_p = x_k
\]

Trong đó \(p\) là tỷ lệ phân vị, ví dụ 0,95 cho p95. Các thư viện thống kê có thể dùng phương pháp nội suy khác nhau, vì vậy hai công cụ có thể cho kết quả hơi khác trên cùng tập mẫu nhỏ. Khi so sánh, hãy dùng cùng công cụ và cùng quy tắc tính.

### Vì sao phải xem nhiều phân vị?

| Chỉ số | Câu hỏi nó giúp trả lời |
|---|---|
| p50 | Một yêu cầu điển hình thường phản hồi nhanh đến đâu? |
| p95 | Nhóm yêu cầu chậm hơn mức thông thường có trải nghiệm ra sao? |
| p99 | Đuôi phân phối có xuất hiện các trường hợp rất chậm không? |
| Throughput | Hệ thống hoàn tất được bao nhiêu công việc mỗi giây? |
| Error rate | Bao nhiêu yêu cầu thất bại hoặc bị từ chối? |
| Queue depth / queue age | Công việc có đang tích tụ và phải chờ lâu không? |
| CPU, memory, I/O, network | Tài nguyên nào đang gần giới hạn? |

p50 một mình có thể che giấu vấn đề ở đuôi phân phối. Nếu 99 yêu cầu nhanh nhưng một yêu cầu rất chậm, trung vị vẫn có thể đẹp. Ngược lại, p99 một mình cũng không đủ: nếu hệ thống chỉ nhận được rất ít yêu cầu hoặc từ chối phần lớn tải, p99 của số yêu cầu hoàn tất có thể trông tốt dù dịch vụ đang thất bại.

### Đọc độ rộng của đuôi phân phối

Có thể so sánh khoảng cách:

\[
\text{Tail gap}_{95} = p95 - p50
\]

\[
\text{Tail gap}_{99} = p99 - p50
\]

Khoảng cách lớn cho thấy trải nghiệm giữa yêu cầu điển hình và yêu cầu chậm khác nhau nhiều. Có thể xem thêm tỷ lệ \(p99/p50\), nhưng phải nhìn cả giá trị tuyệt đối. Ví dụ p99/p50 bằng 5 có thể tương ứng 50 ms và 250 ms, hoặc 500 ms và 2.500 ms; tác động vận hành rất khác nhau.

Phân vị mô tả vị trí trong phân phối, không cho biết nguyên nhân. Muốn tìm nguyên nhân, cần liên hệ thời điểm độ trễ tăng với metrics và trace ở từng tầng.

## 3. Chuẩn bị một phép thử tải có thể lặp lại

Một phép thử tốt giữ cố định các điều kiện không thuộc giả thuyết đang kiểm tra:

- Phiên bản ứng dụng, cấu hình, số instance và tài nguyên máy.
- Dữ liệu thử, kích thước request, tỷ lệ đọc/ghi và phân bố tham số.
- Vị trí mạng của bộ tạo tải và điểm kết thúc đo.
- Cấu hình cache, connection pool, timeout và retry.
- Thời gian warm-up và thời gian đo chính thức.
- Cách tính phân vị, throughput và tỷ lệ lỗi.

Ghi lại thời điểm chạy, commit hoặc phiên bản triển khai, cấu hình tải, số lượng mẫu và trạng thái các dịch vụ phụ thuộc. Nếu hai lần đo chạy trên cấu hình khác nhau, kết quả không thể được so sánh trực tiếp mà không giải thích khác biệt đó.

### Closed-loop và open-loop load

Có hai cách phổ biến để tạo tải:

**Closed-loop (mô hình khép kín):** mỗi virtual user gửi một yêu cầu, chờ phản hồi rồi mới gửi yêu cầu tiếp theo. Khi hệ thống chậm, tốc độ phát sinh yêu cầu tự giảm. Mô hình này phù hợp khi người dùng thực sự chờ kết quả trước khi thao tác tiếp, nhưng có thể che giấu độ trễ dưới tải vì bộ tạo tải gửi ít request hơn đúng lúc hệ thống chậm.

**Open-loop (mô hình mở):** bộ tạo tải lên lịch gửi yêu cầu theo tốc độ đến đã định, độc lập tương đối với thời gian phản hồi trước đó. Mô hình này phù hợp để kiểm tra một hệ thống phải tiếp nhận tốc độ sự kiện hoặc request xác định. Khi dịch vụ chậm, bộ tạo tải vẫn cố duy trì tốc độ đến, làm lộ hàng đợi và hiện tượng bão hòa.

Hiện tượng bộ tạo tải tự giảm số request khi hệ thống chậm có thể gây **coordinated omission**: các khoảng thời gian đáng lẽ phải có request nhưng không được tạo ra sẽ không xuất hiện trong mẫu đo, khiến độ trễ đuôi bị đánh giá thấp. Open-loop giúp giảm vấn đề này khi cần mô phỏng tốc độ đến cố định. Tuy nhiên, cần theo dõi xem chính bộ tạo tải có đủ năng lực duy trì lịch gửi hay không.

### Các kiểu kịch bản tải

| Kịch bản | Mục đích | Ví dụ |
|---|---|---|
| Smoke test | Xác nhận luồng cơ bản hoạt động | Vài virtual user trong thời gian ngắn |
| Ramp-up | Tăng tải dần để tìm điểm bắt đầu bão hòa | 50, 100, 200, 400 request/giây |
| Steady-state | Đo khi tải giữ ổn định | Giữ 200 request/giây trong 5 phút |
| Spike test | Kiểm tra phản ứng với tải tăng đột ngột | Từ 100 lên 800 request/giây trong thời gian ngắn |
| Stress test | Tìm giới hạn và cách hệ thống suy giảm | Tăng tải cho tới khi throughput bão hòa hoặc lỗi tăng |
| Soak test | Phát hiện vấn đề tích lũy theo thời gian | Giữ tải ổn định trong 1–4 giờ |

Không phải lúc nào cũng cần chạy tất cả kịch bản. Hãy chọn kịch bản phù hợp với câu hỏi, giới hạn môi trường và tác động có thể chấp nhận.

## 4. Ví dụ tạo tải bằng k6

k6 là công cụ tạo tải có thể mô tả kịch bản bằng JavaScript. Ví dụ sau tạo tải mở với tốc độ mục tiêu 100 lần lặp mỗi giây trong 5 phút. Mỗi lần lặp gửi một request tìm kiếm.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;

export const options = {
  scenarios: {
    steady_search: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const response = http.get(baseUrl + '/api/search?q=systems');

  check(response, {
    'HTTP status is 200': (r) => r.status === 200,
  });
}
~~~

Trong ví dụ:

- **constant-arrival-rate** đặt tốc độ bắt đầu iteration theo thời gian, thay vì đợi một iteration kết thúc mới bắt đầu iteration kế tiếp.
- **rate: 100** cùng **timeUnit: '1s'** đặt mục tiêu 100 iteration mỗi giây. Vì mỗi iteration gửi một request, tốc độ request mục tiêu cũng là 100/giây.
- **preAllocatedVUs** là số virtual user chuẩn bị trước; **maxVUs** giới hạn số virtual user tối đa mà k6 có thể sử dụng để duy trì tốc độ.
- **http_req_duration** đo thời gian gửi, chờ phản hồi và nhận dữ liệu ở phía client theo định nghĩa metric của k6.
- **http_req_failed** theo dõi tỷ lệ request thất bại theo quy tắc của k6.
- **dropped_iterations** cho biết iteration theo lịch không thể bắt đầu. Nếu metric này tăng, bộ tạo tải có thể không duy trì được tốc độ yêu cầu; không được diễn giải kết quả như thể dịch vụ đã nhận đủ tải mục tiêu.
- **thresholds** là ngưỡng đánh giá tự động. Giá trị 300 ms và 800 ms chỉ là ví dụ; cần thay bằng SLO hoặc mục tiêu thực tế của dịch vụ.

Có thể chạy kịch bản trong môi trường thử nghiệm được phép bằng cách đặt biến môi trường **BASE_URL** trỏ tới dịch vụ thử nghiệm rồi gọi k6 với file script. Không dùng tải stress hoặc spike lên dịch vụ dùng chung hay production nếu chưa có kế hoạch, giới hạn và sự chấp thuận vận hành phù hợp.

Một kịch bản thực tế nên có nhiều loại request và phân bố dữ liệu gần với hành vi sử dụng. Nếu chỉ gửi cùng một URL với cùng một tham số, cache có thể luôn hit và kết quả không đại diện cho truy vấn thực tế. Hãy kiểm tra cả cache hit/miss, kích thước payload và tỷ lệ thao tác đọc/ghi.

## 5. Quy trình thực hiện một thí nghiệm

Một lượt đo có thể tổ chức theo các bước:

1. **Xác định mục tiêu và SLO.** Chọn endpoint, mức tải, p95/p99 mục tiêu, throughput và tỷ lệ lỗi cho phép.
2. **Kiểm tra môi trường.** Xác nhận phiên bản, số instance, tài nguyên, dữ liệu, kết nối và bộ tạo tải.
3. **Chạy smoke test.** Kiểm tra request hợp lệ, xác thực, phản hồi và dữ liệu đầu ra.
4. **Warm-up.** Cho ứng dụng, JIT, cache, connection pool và các tầng phụ thuộc vào trạng thái ổn định. Không trộn giai đoạn warm-up với cửa sổ đo chính thức.
5. **Đo baseline.** Chạy tải đã định và ghi lại latency, throughput, lỗi, queue cùng tài nguyên.
6. **Tăng tải có kiểm soát.** Tăng từng bậc, giữ mỗi bậc đủ lâu để quan sát trạng thái ổn định hoặc điểm bắt đầu suy giảm.
7. **Ghi nhận nút thắt.** Đối chiếu thời điểm p95/p99 tăng với CPU, bộ nhớ, I/O, network, database, pool và queue.
8. **Thay đổi một yếu tố.** Áp dụng một tối ưu hoặc cấu hình mới, giữ các yếu tố khác như baseline.
9. **Chạy lại cùng kịch bản.** So sánh trước và sau ở cùng mức tải, cùng dữ liệu và cùng thời gian đo.
10. **Lặp lại.** Thực hiện nhiều lượt để tránh kết luận từ một lần chạy ngẫu nhiên; ghi lại cả độ phân tán giữa các lần chạy.

Nếu có thể, hãy chạy baseline và phiên bản thay đổi xen kẽ trong cùng điều kiện, thay vì đo baseline hôm nay rồi đo phiên bản mới vào một thời điểm có tải nền khác hẳn.

## 6. Tìm nút thắt cổ chai bằng metrics

**Nút thắt cổ chai (bottleneck)** là tài nguyên hoặc thành phần đang giới hạn throughput hoặc làm độ trễ tăng. CPU ở mức cao có thể là dấu hiệu, nhưng không phải nút thắt duy nhất. Một dịch vụ có CPU thấp vẫn có thể chậm vì chờ cơ sở dữ liệu, khóa, kết nối hoặc mạng.

| Khu vực | Metrics cần quan sát | Dấu hiệu có thể chỉ ra nút thắt |
|---|---|---|
| CPU | CPU utilization, run queue, throttling, context switch | CPU gần bão hòa, run queue tăng, container bị throttling |
| Bộ nhớ | RSS, heap, allocation rate, GC pause, page fault | GC pause kéo dài, cấp phát nhiều, swap hoặc memory pressure |
| Đĩa và lưu trữ | IOPS, throughput, latency, queue depth | I/O latency tăng, hàng đợi thiết bị dài, đọc/ghi ngẫu nhiên bão hòa |
| Mạng | Throughput, RTT, retransmission, packet loss, connection count | RTT hoặc retransmission tăng, băng thông hoặc số kết nối đạt giới hạn |
| Cơ sở dữ liệu | Query latency, active sessions, lock wait, pool wait, slow query | Truy vấn chậm, chờ khóa, pool cạn hoặc DB CPU cao |
| Hàng đợi ứng dụng | Queue depth, queue age, enqueue/dequeue rate | Tốc độ enqueue cao hơn dequeue, tuổi công việc tăng |
| Runtime/worker | Số worker bận, event-loop lag, thread pool wait | Worker hết slot, event loop bị chặn, tác vụ chờ thread |
| Dịch vụ phụ thuộc | Latency và error rate theo dependency | Một dependency có p95/p99 tăng trước API gọi nó |

### Phân biệt utilization và saturation

- **Utilization (mức sử dụng):** tài nguyên được dùng bao nhiêu phần trăm trong một khoảng thời gian.
- **Saturation (mức bão hòa):** có bao nhiêu công việc phải chờ vì tài nguyên không đáp ứng kịp nhu cầu.
- **Errors (lỗi):** công việc thất bại hoặc bị từ chối.

Ví dụ, CPU ở mức 70% chưa chắc là vấn đề. Nhưng nếu run queue tăng liên tục, p99 tăng và throughput không tăng khi thêm request, CPU có thể đang là nút thắt. Tương tự, connection pool có thể chỉ sử dụng 100% trong một phần ngắn, nhưng thời gian chờ lấy connection tăng mạnh, khiến latency API tăng dù CPU thấp.

Không nên chỉ nhìn một biểu đồ trung bình. Cần xem phân bố theo instance, theo endpoint và theo thời gian để tìm nơi bắt đầu suy giảm.

### Công cụ quan sát theo từng lớp

Trên Linux, một số công cụ thường dùng trong môi trường phù hợp:

- **top** hoặc **htop:** xem tiến trình, CPU và bộ nhớ tổng quan.
- **pidstat:** quan sát CPU, I/O và hoạt động theo tiến trình.
- **vmstat:** xem run queue, bộ nhớ, swap và hoạt động hệ thống.
- **iostat:** xem tải và độ trễ thiết bị lưu trữ.
- **ss:** xem socket và trạng thái kết nối.
- **sar:** xem chuỗi số liệu tài nguyên theo thời gian nếu đã được cấu hình.
- **perf:** phân tích nơi CPU tiêu tốn thời gian trong chương trình.
- Công cụ của cơ sở dữ liệu: xem truy vấn chậm, kế hoạch thực thi, khóa và kết nối.
- Distributed tracing: phân rã thời gian request qua gateway, service, database và dependency.

Các công cụ chỉ cung cấp bằng chứng ở một lớp. Ví dụ, top cho biết CPU cao nhưng không trực tiếp cho biết câu SQL nào gây ra thời gian chờ. Cần kết hợp metrics, logs và trace có cùng khoảng thời gian hoặc correlation ID.

## 7. Diễn giải thay đổi p50, p95 và p99

Hãy xem một bộ số liệu giả định ở cùng mức tải:

| Chỉ số | Baseline | Sau thay đổi |
|---|---:|---:|
| Throughput hoàn tất | 480 req/s | 650 req/s |
| p50 | 72 ms | 68 ms |
| p95 | 210 ms | 340 ms |
| p99 | 520 ms | 1.100 ms |
| Error rate | 0,2% | 1,8% |
| Dropped iterations | 0 | 0 |

Trong ví dụ này, throughput tăng và p50 giảm nhẹ, nhưng p95, p99 và tỷ lệ lỗi xấu đi rõ rệt. Không thể kết luận thay đổi là thành công chỉ vì hệ thống xử lý nhiều request hơn. Phần lớn request có thể nhanh hơn, trong khi nhóm request ở đuôi phân phối phải chờ lâu hoặc thất bại.

Cần kiểm tra thêm:

- Queue age và queue depth có tăng ở một tầng cụ thể không?
- CPU có bão hòa hoặc bị throttling không?
- Connection pool hoặc thread pool có cạn không?
- Một nhóm truy vấn hiếm có scan dữ liệu lớn không?
- Có lock contention, GC pause hoặc retry tới dependency không?
- Phân bố request có thay đổi giữa hai lượt đo không?

Nếu queue wait tăng cùng p95/p99, có thể hệ thống đang nhận công việc nhanh hơn khả năng xử lý. Nếu thời gian truy vấn database tăng cùng p99 và lock wait, nút thắt có thể nằm ở database. Nếu CPU đạt bão hòa, run queue tăng và throughput đứng yên, cần xem thuật toán, số worker và chi phí xử lý mỗi request.

### Một số mẫu hình thường gặp

| Mẫu hình | Diễn giải ban đầu | Bằng chứng cần kiểm tra |
|---|---|---|
| p50, p95, p99 cùng tăng | Phần lớn request đều chậm hơn; có thể là nút thắt chung hoặc công việc mỗi request tăng | CPU, dependency latency, network RTT, query time, queue |
| p50 gần như ổn định, p95 và p99 tăng | Vấn đề tập trung ở nhóm request chậm hoặc ở đuôi phân phối | Lock wait, cache miss, GC pause, hot key, request lớn, queue age |
| p50 giảm nhưng p95/p99 tăng | Một nhóm request được cải thiện, nhóm khác xấu đi; phân phối có thể phân hóa | Cache hit/miss, truy vấn hiếm, request mix, pool contention |
| p50 tăng, p95/p99 tăng ít hơn | Các request điển hình chậm hơn nhưng đuôi không xấu tương ứng | Chi phí cố định mới, middleware, serialization, mạng |
| p99 giảm mạnh nhưng throughput cũng giảm | Có thể hệ thống chỉ nhận hoặc hoàn tất ít request khó hơn | Rejection, timeout, dropped iterations, thay đổi request mix |
| Throughput tăng, p50/p95/p99 ổn định hoặc giảm, lỗi không tăng | Có thể đã cải thiện năng lực xử lý trong phạm vi tải thử | Xác nhận ở nhiều lượt, tài nguyên còn dự phòng và SLO |

Các mẫu hình là hướng điều tra, không phải bằng chứng kết luận. Một p99 tăng có thể đến từ nhiều nguyên nhân khác nhau; cần đối chiếu trace và metrics tại cùng thời điểm.

### Ví dụ: p50 giảm nhưng p99 tăng

Giả sử một nhóm phát triển thêm cache cho API tìm kiếm. Request có cache hit phản hồi nhanh hơn, khiến p50 giảm. Nhưng cache miss phải truy vấn cơ sở dữ liệu; khi tải tăng, các truy vấn này cạnh tranh connection pool và lock. Vì vậy p95 và p99 có thể tăng dù p50 tốt hơn.

Cách kiểm chứng:

1. Chia metric theo cache hit và cache miss.
2. Đo thời gian chờ lấy connection và thời gian thực thi query.
3. Xem p95/p99 của dependency database.
4. Kiểm tra tỷ lệ request miss có thay đổi giữa hai lượt.
5. Thử lại ở cùng tỷ lệ dữ liệu và cùng mức tải.

Nếu chỉ nhìn p50, nhóm có thể kết luận cache đã cải thiện toàn bộ dịch vụ dù phần request miss đang gây trải nghiệm rất xấu.

### Không cộng hoặc lấy trung bình các phân vị của từng tầng

Giả sử một request đi qua gateway, service và database. Không thể lấy p95 gateway cộng p95 service cộng p95 database rồi gọi kết quả đó là p95 end-to-end. Các phân vị của từng tầng có thể đến từ những request khác nhau và không cùng vị trí trong phân phối.

Tương tự, không nên lấy trung bình p95 của nhiều instance để ra p95 toàn cụm. Cần tổng hợp histogram hoặc dữ liệu mẫu theo phương pháp giữ được phân phối. Nếu cần biết request nào tạo ra đuôi chậm, dùng distributed tracing để xem các span của chính request đó.

## 8. Đọc trace để xác định tầng gây chậm

Một trace phân rã một request thành các span theo thời gian. Ví dụ:

~~~text
API request                         900 ms
|-- Gateway                         15 ms
|-- Application service            760 ms
|   |-- Validate request             5 ms
|   |-- Wait for DB connection      310 ms
|   |-- SQL query                   420 ms
|   |-- Serialize response           8 ms
|-- Network / response              125 ms
~~~

Các số trong ví dụ chỉ mang tính minh họa. Chúng cho thấy thời gian chờ lấy connection và thời gian truy vấn chiếm phần lớn thời gian ở service. Nếu CPU ứng dụng thấp nhưng thời gian chờ connection cao, tăng số worker có thể làm tình trạng nặng hơn vì nhiều worker cùng chờ một pool hữu hạn.

Một cách đọc trace có hệ thống:

1. Chọn một request ở vùng p95 hoặc p99, cùng endpoint và cùng cửa sổ đo.
2. Xác định span chiếm thời gian lớn nhất.
3. Phân biệt thời gian thực thi với thời gian chờ.
4. Theo dõi span đó tới dependency hoặc tài nguyên bên dưới.
5. So sánh với một request gần p50 để tìm điểm khác biệt.
6. Đối chiếu với metrics tổng thể trước khi đưa ra giả thuyết.

Trace lấy mẫu có thể không chứa mọi request, đặc biệt khi hệ thống đang quá tải. Cần cấu hình sampling phù hợp hoặc dùng tail-based sampling nếu nền tảng hỗ trợ và có giới hạn tài nguyên.

## 9. Những sai lầm thường gặp khi đo hiệu năng

- **Không warm-up:** lần chạy đầu có thể bao gồm khởi tạo runtime, JIT, cache lạnh hoặc mở connection. Kết quả không đại diện cho trạng thái ổn định.
- **Bộ tạo tải trở thành nút thắt:** CPU hoặc mạng của máy tạo tải bão hòa, iteration bị bỏ lỡ, nhưng người phân tích lại quy lỗi cho server.
- **Chỉ đo request thành công:** timeout và lỗi bị loại khỏi phân phối latency, làm p95/p99 của phần thành công trông tốt hơn thực tế. Luôn báo error rate và timeout riêng.
- **Dùng quá ít mẫu:** với 100 request, p99 gần như là một mẫu lớn nhất. Cần đủ mẫu và nhiều lượt để ước lượng tail có ý nghĩa.
- **Trộn request khác loại:** một lượt có nhiều cache hit, lượt khác nhiều truy vấn nặng. Phân phối tổng thay đổi vì request mix, không nhất thiết vì code.
- **Đổi nhiều yếu tố cùng lúc:** không biết tối ưu nào tạo ra kết quả.
- **So sánh các cửa sổ đo khác nhau:** một lượt chạy có tải nền, GC hoặc tác vụ backup trong khi lượt kia không có.
- **Lấy trung bình các p95:** phân vị không phải số có thể gộp bằng phép trung bình đơn giản.
- **Bỏ qua queue wait:** chỉ đo thời gian xử lý bên trong handler có thể bỏ qua phần lớn thời gian người dùng thực sự chờ.
- **Không kiểm tra timeout và dropped requests:** hệ thống có thể từ chối hoặc bỏ request, làm latency của phần còn lại có vẻ tốt.
- **Không ghi lại cấu hình:** thiếu phiên bản, số instance, tài nguyên và dữ liệu khiến phép thử không thể lặp lại.

### Cỡ mẫu và độ tin cậy của p99

p99 mô tả 1% request chậm nhất. Nếu chỉ có 1.000 mẫu, vùng 1% tương ứng khoảng 10 request. Một vài request bất thường có thể làm giá trị thay đổi đáng kể. Với 10.000 mẫu, vùng 1% có khoảng 100 request, nhưng độ tin cậy vẫn phụ thuộc phân phối và tính ổn định của tải.

Để đánh giá tail latency:

- Thu thập đủ số mẫu trong cửa sổ đo.
- Lặp lại phép thử.
- Xem histogram hoặc phân phối, không chỉ một số p99.
- Báo số mẫu, thời gian đo và request mix.
- Dùng cùng phương pháp tính phân vị khi so sánh.

## 10. Quy trình tìm nút thắt từ đầu đến cuối

Có thể dùng quy trình sau khi một API bắt đầu chậm dưới tải:

~~~mermaid
flowchart TD
    A["Xác định endpoint, SLO và mức tải"] --> B["Smoke test và warm-up"]
    B --> C["Đo baseline: p50 p95 p99, throughput, errors"]
    C --> D["Tăng tải từng bậc"]
    D --> E{"Latency tail hoặc errors tăng?"}
    E -->|Không| F["Tiếp tục tới mức tải mục tiêu"]
    F --> D
    E -->|Có| G["Đối chiếu CPU, memory, I/O, network, queue, DB"]
    G --> H["Dùng trace tìm span chậm"]
    H --> I["Đặt giả thuyết về bottleneck"]
    I --> J["Thay đổi một yếu tố"]
    J --> K["Chạy lại cùng tải và dữ liệu"]
    K --> L{"SLO, throughput và errors cải thiện?"}
    L -->|Có| M["Ghi nhận kết quả và giới hạn"]
    L -->|Không| N["Bác bỏ hoặc điều chỉnh giả thuyết"]
    N --> G
~~~

Khi tìm được một nút thắt, hãy phân biệt nguyên nhân trực tiếp và nguyên nhân gốc. Ví dụ:

- Nguyên nhân trực tiếp: request chờ 300 ms để lấy database connection.
- Nguyên nhân sâu hơn: mỗi request giữ connection lâu vì truy vấn thiếu chỉ mục.
- Thay đổi thử nghiệm: thêm chỉ mục phù hợp và đo lại.
- Bằng chứng mong đợi: query latency và pool wait giảm, p95/p99 của API giảm ở cùng tải.

Không nên tăng pool size ngay khi thấy pool wait cao mà chưa kiểm tra database. Nếu database đã bão hòa, pool lớn hơn có thể làm nhiều truy vấn chạy đồng thời và tăng tranh chấp.

## 11. Bài thực hành tổng hợp

### Bối cảnh

Một API tìm kiếm sản phẩm có p50 khoảng 80 ms, p95 khoảng 250 ms và p99 khoảng 700 ms ở tải bình thường. Khi tăng tốc độ yêu cầu, p50 chỉ tăng nhẹ nhưng p99 tăng lên hơn 2 giây. Nhóm phát triển muốn tìm nguyên nhân và đánh giá một thay đổi tối ưu.

Các giá trị này là dữ liệu giả định để thực hành phân tích.

### Nhiệm vụ

1. Tạo kịch bản tải với một mức thấp để xác nhận API hoạt động và bộ tạo tải không bị giới hạn.
2. Tăng tải theo từng bậc, ghi lại offered rate, completed throughput, p50, p95, p99, error rate và dropped iterations.
3. Khi p99 bắt đầu tăng nhanh, ghi lại CPU, run queue, memory/GC, database query latency, pool wait và queue age.
4. Dùng trace chọn request gần p50 và request gần p99 để so sánh các span.
5. Đưa ra ít nhất hai giả thuyết khác nhau, ví dụ lock contention và database connection pool wait.
6. Chỉ thay đổi một yếu tố trong mỗi lượt, rồi chạy lại cùng kịch bản.
7. Viết kết luận cho biết chỉ số nào cải thiện, chỉ số nào xấu đi, bằng chứng nào ủng hộ giả thuyết và giới hạn của phép đo.

### Mẫu bảng ghi kết quả

| Phiên bản / tải | Offered rate | Completed throughput | p50 | p95 | p99 | Error rate | Queue age |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline / thấp | 100 req/s | 100 req/s | ... | ... | ... | ... | ... |
| Baseline / vừa | 250 req/s | ... | ... | ... | ... | ... | ... |
| Baseline / cao | 400 req/s | ... | ... | ... | ... | ... | ... |
| Sau tối ưu / cùng tải | 400 req/s | ... | ... | ... | ... | ... | ... |

Có thể thêm các cột CPU, database pool wait, query latency, cache hit ratio hoặc số request đang xử lý. Không điền số liệu ước đoán; dùng kết quả thật từ môi trường thử nghiệm.

### Câu hỏi phân tích

- Mức tải nào throughput bắt đầu không tăng tương ứng với offered rate?
- p50, p95 và p99 bắt đầu tách xa nhau ở mức tải nào?
- Thành phần nào có dấu hiệu bão hòa trước khi API chậm?
- Request gần p99 có span nào dài hơn request gần p50?
- Sau tối ưu, p99 giảm vì thời gian xử lý giảm hay vì hệ thống nhận ít request hơn?
- Error rate, dropped iterations và throughput có xác nhận rằng thay đổi thực sự cải thiện hệ thống không?
- Kết quả có lặp lại ở các lượt chạy khác không?
- Hệ thống còn bao nhiêu năng lực dự phòng trước khi vi phạm SLO?

## 12. Cách viết kết luận hiệu năng có căn cứ

Một báo cáo ngắn nhưng có thể kiểm chứng nên có:

- **Câu hỏi:** vấn đề hoặc giả thuyết được kiểm tra.
- **Điều kiện thử:** phiên bản, tài nguyên, dữ liệu, request mix, mức tải và thời gian đo.
- **Kết quả:** p50, p95, p99, throughput, error rate, dropped requests và số mẫu.
- **Nút thắt:** thành phần được xác định cùng metrics hoặc trace hỗ trợ.
- **Thay đổi:** chỉ rõ một yếu tố đã thay đổi.
- **So sánh:** mức cải thiện hoặc suy giảm tuyệt đối và tương đối.
- **Giới hạn:** điều kiện chưa được thử, độ biến động và giả định còn lại.

Ví dụ kết luận:

> Ở mức tải mục tiêu 300 request/giây, phiên bản mới giảm p95 từ 420 ms xuống 260 ms và p99 từ 1.200 ms xuống 640 ms. Throughput hoàn tất giữ quanh 300 request/giây, error rate không tăng và không có dropped iteration. Trace cho thấy thời gian truy vấn database giảm sau khi thêm chỉ mục cho bộ lọc chính; pool wait cũng giảm. Kết quả được lặp lại trong ba lượt chạy cùng dữ liệu. Thử nghiệm chưa bao phủ tải spike hoặc dữ liệu lớn hơn, vì vậy chưa thể kết luận về giới hạn tối đa của hệ thống.

Một kết luận tốt liên kết thay đổi với bằng chứng và điều kiện thử. Nếu p50 giảm nhưng p99 tăng, hãy mô tả cả hai và chỉ ra nhóm request hoặc tài nguyên cần điều tra tiếp. Không dùng một phân vị riêng lẻ để tuyên bố hệ thống đã nhanh hơn.

## 13. Nguyên tắc thực hành

- Xác định câu hỏi, giả thuyết và SLO trước khi chạy tải.
- Giữ nguyên môi trường, dữ liệu và request mix khi so sánh.
- Theo dõi offered load, completed throughput, lỗi và dropped requests cùng latency.
- Đọc p50, p95, p99 như ba phần của cùng một phân phối.
- Dùng histogram và trace để tìm nguyên nhân của tail latency.
- Kiểm tra CPU, bộ nhớ, I/O, mạng, pool và hàng đợi thay vì chỉ nhìn CPU.
- Thay đổi từng yếu tố và lặp lại phép đo.
- Kiểm tra năng lực của chính bộ tạo tải.
- Báo số mẫu, cửa sổ đo và giới hạn của kết luận.

Tạo tải cho biết hệ thống phản ứng thế nào khi nhu cầu tăng. p50 mô tả trải nghiệm điển hình, p95 và p99 cho thấy phần đuôi chậm, còn throughput và tỷ lệ lỗi cho biết hệ thống thực sự hoàn tất bao nhiêu công việc. Kết hợp các chỉ số này với metrics tài nguyên và trace theo từng request giúp xác định nút thắt, kiểm chứng tối ưu và giải thích thay đổi hiệu năng bằng bằng chứng có thể lặp lại.
