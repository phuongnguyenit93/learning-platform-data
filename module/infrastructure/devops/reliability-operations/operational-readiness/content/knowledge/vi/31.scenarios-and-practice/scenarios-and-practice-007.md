# Thực hành kiểm thử tải và xác định giới hạn phục vụ an toàn

Một dịch vụ có thể vượt qua functional test và chạy ổn định với vài người dùng thử nhưng vẫn thất bại khi traffic tăng. Request có thể chậm dần, connection pool cạn, queue backlog tăng, retry tạo thêm tải, database lock kéo dài hoặc một dependency bên ngoài áp rate limit. Nếu đội ngũ chỉ đo số request tối đa trước khi hệ thống sập, họ chưa có giới hạn phục vụ an toàn để dùng trong production.

Kiểm thử tải giúp xác định dịch vụ phản ứng thế nào dưới workload đại diện, tìm điểm bão hòa, kiểm tra khả năng mở rộng và xác minh các cơ chế bảo vệ như rate limit, backpressure, load shedding và graceful degradation. Kết quả cần trả lời được: dịch vụ phục vụ được workload nào, trong điều kiện nào, với chất lượng nào, còn bao nhiêu headroom và phải giảm tải hoặc từ chối request khi nào.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, năng lực phục vụ an toàn là một phần của readiness trước production. Module học đánh giá ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Vì vậy, bài kiểm thử phải kết nối hiệu năng kỹ thuật với hành trình nghiệp vụ, capacity của dependency, khả năng trực vận hành và điều kiện dừng. Operational Readiness Review (ORR) cần có workload model, test result, giới hạn đã xác nhận, dashboard, alert, runbook và người chịu trách nhiệm khi tải vượt envelope.

## 1. Mục tiêu: tìm workload envelope thay vì chỉ tìm RPS tối đa

### 1.1. Workload envelope là gì?

Workload envelope là phạm vi tải mà dịch vụ đã được kiểm chứng có thể phục vụ với các điều kiện đã xác định. Envelope có thể gồm:

- Request rate và concurrency.
- Phân bố loại request, read/write ratio và độ phức tạp query.
- Kích thước payload và số bản ghi trả về.
- Burst size, burst duration và thời gian duy trì tải.
- Số tenant, phân bố traffic theo tenant và mức độ skew.
- Tốc độ phát sinh event, queue depth và batch workload.
- Capacity của database, cache, broker, network và external provider.
- SLI/SLO mục tiêu, error budget và điều kiện degraded mode.

Chỉ ghi “chịu được 5.000 RPS” là chưa đủ. 5.000 request đọc cache có thể khác rất xa 5.000 request tạo đơn có transaction, ghi database, publish event và gọi payment provider. Mỗi con số tải phải gắn với workload mix và điều kiện thử.

### 1.2. Phân biệt ba mức tải

- **Expected load:** tải dự kiến trong hoạt động bình thường, bao gồm peak theo ngày/tuần/mùa vụ.
- **Safe operating limit:** giới hạn mà dịch vụ có thể duy trì trong các điều kiện đã xác định mà vẫn đáp ứng tiêu chí chất lượng và an toàn.
- **Breaking/saturation point:** vùng tải mà latency, error, queue hoặc resource pressure bắt đầu mất kiểm soát hay hệ thống không còn đáp ứng tiêu chí.

Safe operating limit phải thấp hơn điểm bão hòa đủ để còn headroom cho biến động và lỗi thành phần. Không vận hành production liên tục ngay tại breaking point.

### 1.3. Mục tiêu kiểm thử cần đo được

Trước khi chạy, xác định:

1. Hành trình hoặc API nào cần được kiểm chứng.
2. Workload profile đại diện và các biến thể cần thử.
3. SLI/SLO hoặc service-level target cho latency, errors và completion.
4. Mức tải, thời gian ramp, thời gian giữ tải và điều kiện cooldown.
5. Giới hạn tài nguyên, quota và dependency không được vượt.
6. Điều kiện dừng, người có quyền dừng và cách phục hồi môi trường.
7. Evidence cần thu thập và người xác nhận kết quả.

### 1.4. Kết quả dùng để quyết định vận hành

Một bài load test có ích khi tạo ra quyết định cụ thể, ví dụ: giới hạn concurrency của endpoint, số worker tối đa, queue admission rate, autoscaling threshold, quota cần nâng, traffic ceiling khi failover hoặc điều kiện bật load shedding. Nếu báo cáo chỉ có biểu đồ RPS mà không có giới hạn, owner và hành động vận hành, bài kiểm thử chưa hoàn tất.

## 2. Xác định SLI/SLO và tiêu chí an toàn

### 2.1. Đo chất lượng ở cấp người dùng

Chọn SLI phản ánh hành trình thực tế thay vì chỉ đo CPU hoặc số request thành công ở một component. Ví dụ với Order API:

- Tỷ lệ journey tạo đơn hoàn tất hợp lệ.
- p95/p99 latency từ lúc client gửi request đến khi nhận trạng thái có ý nghĩa.
- Tỷ lệ request bị lỗi hoặc timeout.
- Tỷ lệ giao dịch có trạng thái unknown cần reconciliation.
- Thời gian từ lúc nhận request đến khi order/payment/inventory state nhất quán.
- Tuổi message cũ nhất trong queue và thời gian drain backlog.

Một API có thể trả `202 Accepted` nhưng đơn vẫn nằm trong queue quá lâu. Khi đó chỉ đo HTTP success sẽ đánh giá quá lạc quan.

### 2.2. Đặt ngưỡng theo service objective

Ví dụ về các tiêu chí có thể dùng trong test plan:

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Latency | p50, p95, p99 | Phần lớn request và tail latency có nằm trong mục tiêu không? |
| Errors | 4xx/5xx, timeout, retry, failed journey | Lỗi tăng ở tải nào và loại lỗi nào? |
| Throughput | completed requests/transactions per second | Tốc độ hoàn tất có theo kịp tốc độ nhận tải không? |
| Saturation | CPU, memory, thread/connection pool, IOPS | Thành phần nào tiến gần giới hạn trước? |
| Queue | depth, oldest age, consumer lag, DLQ | Backlog có tăng không giới hạn không? |
| Dependency | latency, error, quota, throttling | Dependency nào giới hạn throughput đầu-cuối? |
| Business correctness | duplicate, lost, invalid state, reconciliation mismatch | Tăng tải có làm sai kết quả nghiệp vụ không? |

Ngưỡng cụ thể phải do service owner và business owner xác nhận dựa trên SLO, criticality và trải nghiệm người dùng. Các giá trị ví dụ trong bài không phải mặc định áp dụng cho mọi dịch vụ.

### 2.3. Xác định denominator và cửa sổ đo

Mỗi SLI cần định nghĩa rõ numerator, denominator, filtering, aggregation window và cohort. Ví dụ, “99,9% request thành công” phải xác định có tính timeout phía client, request bị rate limit, health check và retry hay không. Nếu mẫu số thay đổi giữa các lần chạy, so sánh kết quả sẽ sai.

Ghi rõ percentile được tính trên request nào, trong khoảng thời gian nào và có loại bỏ warm-up hay không. Tail latency thường quan trọng hơn average latency khi đánh giá giới hạn phục vụ.

### 2.4. Business invariants là điều kiện bắt buộc

Kiểm thử tải không chỉ tìm hiệu năng. Với giao dịch quan trọng, xác minh:

- Không tạo duplicate order/payment do retry.
- Inventory không âm hoặc bị giữ trùng.
- Một event không làm trạng thái nghiệp vụ lùi về phiên bản cũ.
- Mọi giao dịch unknown outcome được đối soát.
- Tổng số giao dịch được nhận, hoàn tất, từ chối và còn pending khớp nhau.
- Queue không âm thầm bỏ message khi hệ thống quá tải.

Nếu throughput tăng nhưng business invariant bị vi phạm, mức tải đó không an toàn.

## 3. Xây dựng workload model thực tế

### 3.1. Lấy dữ liệu từ nguồn đáng tin cậy

Workload model có thể dựa trên:

- Metrics production đã được aggregate và xử lý dữ liệu nhạy cảm.
- Access log hoặc API analytics theo route/status/time window.
- Số lượng user/tenant và phân bố traffic.
- Lịch batch, scheduled job và event volume.
- Business forecast, campaign và seasonality.
- Provider quota và rate limit.
- Kết quả load test trước và incident do saturation.

Không export raw production payload nếu chỉ cần distribution. Dùng số liệu tổng hợp hoặc synthetic data; bảo vệ dữ liệu khách hàng và secret theo quy trình evidence handling.

### 3.2. Mô tả request mix

Ví dụ một workload cho dịch vụ commerce có thể gồm:

| Loại thao tác | Tỷ trọng giả định | Đặc điểm tài nguyên |
|---|---:|---|
| Xem trạng thái đơn | 45% | Read-heavy, cache có thể giảm database load |
| Tìm kiếm/catalog | 25% | Query/filter, phụ thuộc search index |
| Tạo đơn | 15% | Transaction, ghi database và publish event |
| Cập nhật đơn | 10% | Read-modify-write, concurrency và idempotency |
| Tra cứu payment | 5% | External provider hoặc payment ledger |

Tỷ trọng chỉ minh họa. Hãy dùng request mix thực tế hoặc forecast đã được business owner xác nhận. Nếu chỉ test endpoint đọc nhẹ, không thể suy ra capacity của toàn bộ hành trình tạo đơn.

### 3.3. Mô hình concurrency và arrival rate

Hai cách sinh tải phổ biến:

- **Closed model:** mỗi virtual user gửi request, chờ response rồi mới gửi request tiếp. Khi hệ thống chậm, tốc độ gửi tải tự giảm. Phù hợp mô phỏng số user đồng thời nhưng có thể che giấu quá tải.
- **Open model:** request đến theo arrival rate định trước, độc lập tương đối với thời gian response. Phù hợp mô phỏng traffic tới liên tục và phát hiện queueing khi latency tăng.

Chọn mô hình theo hành vi thật. Một test chỉ dùng closed model có thể làm throughput giảm cùng latency và không thể hiện được backlog do arrival rate không giảm. Một test open model cần giới hạn generator để load generator không trở thành bottleneck.

### 3.4. Mô hình burst và seasonality

Thêm các tình huống:

- Traffic tăng nhanh sau notification/campaign.
- Nhiều tenant chạy batch cùng thời điểm.
- Retry storm sau một đợt provider timeout.
- Traffic quay lại sau khi dịch vụ phục hồi.
- Một region mất và traffic dồn sang region còn lại.
- Scheduled job chạy trùng với peak user traffic.

Không chỉ test tải phẳng. Hệ thống có thể chịu được average load nhưng thất bại khi burst hoặc khi nhiều loại workload cạnh tranh tài nguyên.

### 3.5. Chuẩn hóa dữ liệu thử

Dataset cần đủ đại diện về kích thước bảng, index selectivity, tenant skew, trạng thái nghiệp vụ và quan hệ dữ liệu. Dataset quá nhỏ có thể khiến cache hit rate cao bất thường; dataset quá sạch có thể bỏ qua hot key hoặc record có nhiều quan hệ.

Ưu tiên synthetic dataset. Nếu dùng bản sao dữ liệu, cần phê duyệt, masking và giới hạn môi trường. Không để test vô tình gọi payment thật, gửi email/SMS thật hoặc tạo callback ra hệ thống production.

## 4. Chuẩn bị môi trường và guardrail an toàn

### 4.1. Chọn môi trường kiểm thử

Ưu tiên môi trường staging/performance có topology, cấu hình và quota gần production. Ghi rõ khác biệt về:

- CPU/memory/storage và instance type.
- Replica count, autoscaling và network path.
- Database size, index, connection limit và replication.
- Cache size, hit ratio và warm-up.
- Broker partition, retention và consumer count.
- Provider sandbox/quota và latency.
- Observability sampling và alert routing.

Nếu môi trường nhỏ hơn hoặc dùng dependency giả lập, ghi rõ giới hạn khi suy rộng kết quả. Một test trên staging không chứng minh production capacity nếu cấu hình khác biệt đáng kể.

### 4.2. Kiểm soát load generator

Load generator cần đủ CPU, memory, network và connection để tạo tải mục tiêu. Theo dõi generator utilization, dropped iterations, scheduling lag và network saturation. Nếu generator bão hòa, số liệu throughput/latency của service không còn đáng tin.

Với tải lớn, phân tán generator theo vùng hoặc máy và đồng bộ clock. Ghi tổng arrival rate thực tế, không chỉ cấu hình dự định.

### 4.3. Ngăn ảnh hưởng ngoài phạm vi

Trước khi chạy:

- Xác nhận đúng environment, account, cluster, namespace và endpoint.
- Dùng test tenant, test credential và provider sandbox.
- Chặn egress tới hệ thống production không liên quan.
- Đặt giới hạn request rate, concurrency, data volume và thời gian.
- Xác nhận không chạy chung với batch/release có thể làm sai kết quả.
- Có người trực theo dõi dashboard và có quyền dừng test.
- Chuẩn bị cleanup cho dữ liệu, queue và resource test.

Không chạy load test vào production hoặc endpoint công cộng nếu chưa có approval, scope, notice, rate ceiling, stop condition và phối hợp với owner. Không kiểm thử bằng cách tạo tải không giới hạn.

### 4.4. Stop conditions

Đặt ngưỡng dừng trước khi chạy. Ví dụ:

- Error rate hoặc critical journey failure vượt mức cho phép.
- p95/p99 latency vượt giới hạn trong cửa sổ xác định.
- CPU/memory/disk/connection pool tiến vào vùng nguy hiểm.
- Database lock, replication lag hoặc queue age tăng không kiểm soát.
- Provider throttling hoặc quota breach vượt giới hạn test.
- Có dấu hiệu data corruption, duplicate side effect hoặc message loss.
- Load generator không còn tạo tải theo profile dự kiến.
- Test gây ảnh hưởng tới môi trường hoặc nhóm khác.

Ngưỡng phải cụ thể, có duration/window và người có quyền dừng. Khi stop, ghi trạng thái hiện tại, giữ evidence và thực hiện cleanup an toàn.

### 4.5. Baseline trước khi tăng tải

Chạy smoke test ở tải thấp và ghi baseline cho latency, errors, throughput, resource utilization, queue, dependency và business correctness. Xác nhận telemetry mới và đúng scope. Nếu baseline không ổn định, chưa nên tiến hành bài load test dài.

## 5. Chọn loại kiểm thử phù hợp

| Loại test | Mục tiêu | Câu hỏi cần trả lời |
|---|---|---|
| Smoke | Xác minh script, endpoint và telemetry | Test có chạy đúng và không gây side effect ngoài ý muốn? |
| Load | Kiểm tra tải dự kiến | Ở workload bình thường/peak, SLI có đạt không? |
| Stress | Tăng vượt tải dự kiến có kiểm soát | Điểm bão hòa ở đâu và hệ thống suy giảm thế nào? |
| Spike | Tăng tải đột ngột | Autoscaling, queue và admission control phản ứng ra sao? |
| Soak | Duy trì tải lâu | Có leak, storage growth, queue drift hoặc degradation không? |
| Scalability | Tăng tài nguyên hoặc replica | Throughput tăng tương xứng hay có bottleneck cố định? |
| Failover-under-load | Mất một failure domain khi đang tải | Capacity còn lại có đáp ứng được tải ưu tiên không? |
| Recovery/drain | Giảm tải rồi xử lý backlog | Hệ thống phục hồi và drain queue trong thời gian nào? |

Không cần chạy mọi loại test trong một buổi. Chọn theo thay đổi, criticality, failure mode và câu hỏi cần trả lời.

## 6. Thiết kế một bài test có thể lặp lại

### 6.1. Các pha cơ bản

Một bài test có thể chia thành:

1. **Preflight:** xác nhận môi trường, dữ liệu, quyền, guardrail và telemetry.
2. **Warm-up:** khởi động cache, connection pool và autoscaling nếu mục tiêu yêu cầu.
3. **Ramp-up:** tăng arrival rate/concurrency theo từng bậc.
4. **Steady state:** giữ từng mức đủ lâu để quan sát queue và tail latency.
5. **Peak/burst:** mô phỏng đỉnh hoặc spike theo workload model.
6. **Ramp-down:** giảm tải có kiểm soát.
7. **Drain/cooldown:** chờ queue và background work trở về trạng thái ổn định.
8. **Validation:** đối chiếu business invariant, metrics và cleanup.

### 6.2. Tăng tải theo bậc

Không nhảy thẳng tới tải cực đại. Tăng theo bậc để quan sát điểm bắt đầu thay đổi. Ví dụ một test plan có thể đi từ 10%, 25%, 50%, 75%, 100% workload dự kiến rồi tăng thêm các bậc có kiểm soát. Các tỷ lệ phải điều chỉnh theo service và guardrail.

Giữ mỗi bậc đủ lâu để queue, autoscaling, cache và connection pool phản ánh trạng thái ổn định. Một phép đo ngắn có thể chỉ phản ánh burst buffer chứ không phải capacity bền vững.

### 6.3. Lặp lại để kiểm tra độ ổn định

Chạy lại profile quan trọng để xác định variance. So sánh cùng version, dataset, configuration, warm-up và environment. Nếu kết quả chênh lệch lớn, tìm nguyên nhân như noisy neighbor, cache state, GC, autoscaling delay hoặc dependency variability.

### 6.4. Kiểm tra tải cạnh tranh

Chạy kết hợp user traffic với batch, scheduled job hoặc consumer backlog nếu đây là hoạt động thực tế. Tài nguyên dùng chung có thể làm một workload ảnh hưởng critical journey khác. Xác định priority và resource isolation giữa các workload.

### 6.5. Ghi nhận cấu hình đầy đủ

Mỗi lần chạy cần lưu source revision, artifact version, config, replica count, resource limits, autoscaling policy, dataset version, test script version, generator count, arrival profile và timestamp. Không thể so sánh hai kết quả nếu không biết cấu hình đã thay đổi.

## 7. Thực hành với ví dụ Order API

Giả sử một dịch vụ Order API có các thành phần: API gateway, order service, relational database, message broker và payment sandbox. Mục tiêu là xác định giới hạn phục vụ an toàn cho critical journey tạo đơn và khả năng duy trì trạng thái đơn khi payment provider chậm.

### 7.1. Xác định câu hỏi

- Tải tạo đơn nào vẫn giữ latency trong SLO?
- Khi nào database connection pool hoặc CPU bão hòa?
- Queue có tăng liên tục khi provider chậm không?
- Retry có làm tăng tải hoặc tạo duplicate order không?
- Admission control có từ chối sớm và trả thông tin retry phù hợp không?
- Sau khi giảm tải, queue drain trong bao lâu?

### 7.2. Đặt workload giả định

| Tham số | Giá trị minh họa |
|---|---:|
| Baseline arrival rate | 100 request/second |
| Peak target | 500 request/second |
| Burst | 800 request/second trong 2 phút |
| Request mix | 70% read, 20% create, 10% update |
| Steady-state duration | 15 phút mỗi bậc |
| Test data | Synthetic tenant và order records |
| External dependency | Payment sandbox có rate limit đã biết |

Các giá trị trên chỉ phục vụ minh họa cách lập test plan. Thay bằng forecast và workload thực tế đã được owner xác nhận trước khi chạy.

### 7.3. Kiểm tra trước khi chạy

1. Xác nhận endpoint trỏ tới performance environment.
2. Dùng test tenant và payment sandbox.
3. Kiểm tra dashboard cho API, database, broker và provider.
4. Đặt maximum arrival rate, duration và stop conditions.
5. Xác nhận test script không gửi email/SMS hoặc callback production.
6. Chụp baseline và xác minh business data có thể cleanup.

### 7.4. Chạy ramp test

Chạy smoke ở 10 request/second, sau đó tăng từng bậc theo plan. Ở mỗi bậc, theo dõi completed RPS, p95/p99, error rate, DB connection utilization, lock wait, queue oldest age và payment throttling. Không chuyển bậc nếu metric chưa ổn định hoặc stop condition xuất hiện.

### 7.5. Mô phỏng dependency chậm

Trong môi trường thử nghiệm, cấu hình payment sandbox hoặc fault proxy tạo latency/throttle có kiểm soát. Quan sát timeout, retry, circuit breaker, queue growth và trạng thái unknown. Xác minh request không bị retry vô hạn và idempotency bảo vệ khỏi duplicate charge/order.

### 7.6. Kiểm tra phục hồi

Giảm arrival rate về mức thấp, khôi phục dependency và theo dõi queue drain. Kiểm tra consumer có tăng concurrency hợp lý không, database có bị quá tải do replay không và business state có được reconciliation. Ghi thời gian từ khi giảm tải tới khi queue age trở lại mục tiêu.

## 8. Ví dụ script kiểm thử với k6

Script dưới đây minh họa một open workload với endpoint thử nghiệm. Chỉ chạy sau khi thay URL bằng performance endpoint được phê duyệt, cấu hình test data và kiểm tra guardrail. Không dùng trực tiếp cho production.

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const baseUrl = __ENV.BASE_URL;
const token = __ENV.TEST_TOKEN;

export const options = {
  scenarios: {
    create_order_load: {
      executor: 'ramping-arrival-rate',
      startRate: 10,
      timeUnit: '1s',
      preAllocatedVUs: 50,
      maxVUs: 200,
      stages: [
        { target: 50, duration: '2m' },
        { target: 100, duration: '5m' },
        { target: 200, duration: '5m' },
        { target: 0, duration: '2m' },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const payload = JSON.stringify({
    customer_ref: `load-test-${__VU}`,
    items: [{ sku: 'SYNTHETIC-SKU-01', quantity: 1 }],
    idempotency_key: `run-${__VU}-${__ITER}`,
  });

  const response = http.post(`${baseUrl}/test/orders`, payload, {
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    tags: { journey: 'create-order' },
    timeout: '3s',
  });

  check(response, {
    'accepted or created': (r) => r.status === 201 || r.status === 202,
    'has correlation reference': (r) => Boolean(r.headers['X-Correlation-Id']),
  });

  sleep(0.1);
}
```

Các threshold trong script là ví dụ, không phải SLO mặc định. Cần xác nhận đơn vị, route test, response semantics và dữ liệu tổng hợp. `TEST_TOKEN` phải là credential thử nghiệm được quản lý an toàn; không ghi giá trị token vào script hoặc repository. Kiểm tra load generator có đủ VU để duy trì arrival rate; nếu k6 báo dropped iterations hoặc không đạt target rate, kết quả không chứng minh service đã đạt tải cấu hình.

## 9. Đọc kết quả và tìm điểm bão hòa

### 9.1. Xem throughput hoàn tất, không chỉ request được gửi

Phân biệt:

- Offered load: tốc độ load generator cố gắng gửi.
- Accepted/admitted rate: tốc độ dịch vụ chấp nhận request.
- Completed throughput: tốc độ hoàn tất xử lý hợp lệ.
- Rejected rate: request bị từ chối có chủ đích bởi admission control/rate limit.
- Failed rate: request lỗi ngoài hành vi từ chối đã thiết kế.

Nếu offered load tăng nhưng completed throughput đứng yên, queue hoặc latency tăng, hệ thống có thể đã chạm bottleneck. Nếu test generator không gửi đủ tải, không kết luận service đã đạt giới hạn.

### 9.2. Đọc latency distribution

Average latency có thể che tail latency. Theo dõi p50, p95 và p99 theo route/cohort và từng dependency. Khi p99 tăng nhanh hơn p50, có thể một phần request đang chờ lock, queue, connection pool hoặc provider. Kiểm tra histogram và trace thay vì chỉ nhìn một số tổng.

### 9.3. Tìm tín hiệu saturation

Các dấu hiệu thường gặp:

- CPU utilization cao kéo dài, run queue tăng hoặc throttling.
- Memory pressure, GC pause, allocation rate hoặc OOM.
- Thread pool, worker pool hoặc connection pool cạn.
- Database lock wait, slow query, IOPS hoặc replication lag tăng.
- Network retransmission, bandwidth hoặc socket exhaustion.
- Queue depth/oldest age tăng nhanh hơn tốc độ drain.
- Provider trả 429/throttle hoặc latency tăng.
- Autoscaling không kịp, đạt quota hoặc tạo thêm replica nhưng bottleneck vẫn nằm ở shared dependency.

Không kết luận bottleneck chỉ từ một metric. Kết hợp timeline, traces, resource metrics và throughput để xác định thành phần giới hạn.

### 9.4. Xác định saturation point

Saturation point là vùng mà tăng offered load không còn tạo thêm completed throughput tương ứng, trong khi latency, errors hoặc backlog tăng rõ rệt. Xác định điểm này theo nhiều lần chạy và nhiều workload mix. Một lần spike ngắn không đủ để xác nhận sustainable capacity.

### 9.5. Ví dụ đọc kết quả giả định

| Offered RPS | Completed RPS | p95 latency | Error/reject | Queue oldest age | Nhận xét |
|---:|---:|---:|---:|---:|---|
| 100 | 99 | 180 ms | 0,2% | 1 s | Ổn định |
| 200 | 198 | 230 ms | 0,3% | 2 s | Ổn định |
| 300 | 296 | 310 ms | 0,5% | 4 s | Trong mục tiêu giả định |
| 400 | 360 | 720 ms | 2,5% | 35 s | Tail latency và queue tăng |
| 500 | 365 | 1.800 ms | 8% | 180 s | Throughput gần như không tăng; đã bão hòa |

Các số liệu hoàn toàn minh họa. Với dữ liệu giả định này, không nên đặt safe limit ở 365 completed RPS chỉ vì đó là throughput cao nhất. Nếu mục tiêu latency/error bị vi phạm từ 400 RPS và queue tăng, giới hạn phải thấp hơn vùng chuyển tiếp, có headroom cho peak và failure condition. Cần lặp lại test để xác nhận và đánh giá các workload mix khác.

## 10. Xác định giới hạn phục vụ an toàn

### 10.1. Giới hạn phải gắn với điều kiện

Không có một con số safe limit độc lập với cấu hình. Ghi rõ:

- Version và configuration.
- Số replica, resource request/limit và autoscaling bounds.
- Database/queue/cache topology và quota.
- Workload mix, tenant distribution và dataset.
- Region/failure mode đang xét.
- SLI/SLO và thời gian duy trì tải.
- Các điều kiện dependency và mức headroom.

Nếu tăng replica, đổi instance type hoặc thêm region, giới hạn cũ cần được đánh giá lại.

### 10.2. Đặt headroom

Headroom là phần capacity dự phòng cho burst, variance, autoscaling delay, background work và lỗi thành phần. Có thể định nghĩa theo từng resource hoặc theo throughput envelope. Ví dụ, nếu test chứng minh 300 RPS là mức bền vững trong workload mix đã chọn, tổ chức có thể đặt operating target thấp hơn để dành phần còn lại cho burst và degradation. Tỷ lệ headroom cần dựa trên criticality, biến động và khả năng scale; không áp dụng một phần trăm chung.

### 10.3. Kiểm tra N-1 hoặc failure-under-load

Đánh giá tải khi mất một node, zone hoặc region theo kiến trúc. Nếu production cần tiếp tục phục vụ khi mất một failure domain, safe limit phải tính theo capacity còn lại sau khi mất domain đó, không chỉ theo tổng capacity khỏe mạnh.

Kiểm tra cả thời gian chuyển traffic, cache warm-up, connection re-establishment, replication lag và provider quota. Có thể cần traffic ceiling thấp hơn trong degraded mode.

### 10.4. Tách giới hạn theo loại request và tenant

Một endpoint nặng có thể tiêu thụ nhiều tài nguyên hơn endpoint nhẹ. Xem xét giới hạn riêng cho route, tenant, API key, priority class hoặc operation. Tránh để một tenant hoặc batch chiếm hết pool dùng chung và làm critical journey của người khác thất bại.

### 10.5. Đặt giới hạn ở nhiều tầng

Giới hạn có thể cần ở:

- Edge/API gateway: request rate, burst, body size và connection limit.
- Application: concurrency, worker pool và timeout budget.
- Queue: admission rate, maximum depth/age và consumer concurrency.
- Database: connection pool, query timeout và transaction limit.
- Provider client: quota, rate limit và retry budget.
- Tenant/priority: quota riêng và fairness.

Một giới hạn ở gateway không đủ nếu internal batch hoặc message consumer vẫn có thể làm database quá tải.

### 10.6. Viết safe operating envelope

Một tuyên bố giới hạn tốt có cấu trúc như sau:

> Với version/configuration X, workload mix Y và topology Z, dịch vụ đã được kiểm chứng duy trì tối đa A arrival rate trong B phút, với p95/p99, error rate, business completion và queue age nằm trong ngưỡng đã duyệt. Khi mất một zone, traffic ceiling giảm còn C. Nếu metric D vượt threshold trong cửa sổ E, admission control giảm tải hoặc load shedding được kích hoạt; owner F nhận alert và runbook G được sử dụng.

Đây là ví dụ về cách diễn đạt. Thay A–G bằng số đo, ngưỡng, owner và runbook thực tế đã được phê duyệt.

## 11. Bảo vệ dịch vụ khi vượt giới hạn

### 11.1. Admission control

Admission control quyết định có nhận thêm công việc hay không dựa trên capacity, queue, concurrency hoặc priority. Khi hệ thống gần giới hạn, từ chối sớm request không thể phục vụ an toàn giúp tránh giữ tài nguyên quá lâu và làm hỏng các request đang xử lý.

Thiết kế cần xác định:

- Điều kiện chấp nhận/từ chối.
- Scope theo route, tenant hoặc priority.
- Response/status code và retry guidance.
- Metric cho admitted/rejected rate.
- Cách tránh retry storm từ client.
- Owner và runbook khi threshold kích hoạt.

Từ chối có kiểm soát thường an toàn hơn nhận mọi request rồi để chúng timeout sau thời gian dài.

### 11.2. Rate limiting và quota

Rate limit kiểm soát tốc độ request theo client, tenant, route hoặc resource. Chọn thuật toán phù hợp như token bucket hoặc leaky bucket, xác định burst allowance và cách phân phối quota. Kiểm tra clock, distributed counter và behavior khi rate-limit store lỗi.

Response cần cung cấp thông tin retry phù hợp khi có thể. Không khuyến khích client retry ngay lập tức; dùng backoff và jitter. Rate limit nên bảo vệ cả provider quota và fairness giữa các tenant.

### 11.3. Backpressure

Backpressure truyền tín hiệu ngược khi downstream không theo kịp. Producer có thể giảm tốc độ, queue có thể giới hạn admission hoặc consumer có thể điều chỉnh concurrency. Nếu không có backpressure, queue tăng không giới hạn và biến overload ngắn thành outage kéo dài.

Xác định queue max depth/age, producer response, consumer scaling và behavior khi broker unavailable. Không chỉ theo dõi queue count; oldest message age thường phản ánh tác động nghiệp vụ tốt hơn.

### 11.4. Load shedding

Load shedding chủ động bỏ hoặc từ chối công việc ít ưu tiên để bảo vệ critical path. Ví dụ, tạm dừng báo cáo nặng, trì hoãn tác vụ không khẩn cấp hoặc từ chối request tenant vượt quota trong khi vẫn giữ capacity cho thanh toán/đăng nhập.

Load shedding phải dựa trên priority đã được business owner xác nhận. Không tự ý loại bỏ giao dịch có giá trị hoặc bỏ message mà không có audit/reconciliation.

### 11.5. Graceful degradation

Degraded mode giữ các chức năng cốt lõi và giảm phần không thiết yếu. Ví dụ:

- Tắt recommendation hoặc báo cáo phụ.
- Chuyển một số truy vấn sang stale cache có nhãn thời gian.
- Tạm dừng batch không khẩn cấp.
- Giới hạn tính năng cho tenant theo priority.
- Chuyển write sang trạng thái pending có khả năng đối soát nếu nghiệp vụ cho phép.

Mỗi degraded mode cần owner, trigger, giới hạn, thông báo, invariant và điều kiện thoát. Không hiển thị dữ liệu stale như dữ liệu hiện tại nếu điều đó có thể dẫn tới quyết định sai.

### 11.6. Bulkhead và resource isolation

Bulkhead tách tài nguyên giữa các nhóm request/tenant/dependency để một workload không chiếm toàn bộ capacity. Có thể dùng thread pool, connection pool, queue hoặc quota riêng. Kiểm thử xem isolation có hiệu quả khi một nhóm bị quá tải hay không.

### 11.7. Retry budget và timeout

Retry có thể khuếch đại tải khi hệ thống đang lỗi. Đặt timeout theo end-to-end budget, exponential backoff, jitter, giới hạn số lần retry và retry budget. Phân loại lỗi retryable/non-retryable. Với kết quả không xác định, dùng idempotency và reconciliation thay vì retry mù quáng.

## 12. Autoscaling không thay thế giới hạn phục vụ

### 12.1. Đo scale-up delay

Autoscaling cần thời gian phát hiện, provision, pull image, warm-up và nhận traffic. Một spike ngắn có thể kết thúc trước khi replica mới sẵn sàng. Test ramp và spike để đo thời gian thực tế.

### 12.2. Xác định bottleneck dùng chung

Tăng API replica không giúp nếu database connection, broker partition hoặc provider quota là bottleneck. Kiểm tra downstream capacity trước khi nâng max replica. Scaling application có thể làm tăng số connection và khiến database quá tải nhanh hơn.

### 12.3. Kiểm tra quota và giới hạn nền tảng

Xác minh cloud quota, IP/port, load balancer capacity, storage IOPS, broker partition và provider limits. Autoscaler có thể yêu cầu nhiều resource hơn quota hiện có và âm thầm không đạt desired replica.

### 12.4. Scale-in và oscillation

Scale-in quá nhanh có thể làm giảm capacity khi traffic còn cao; scale-up/down liên tục gây churn và cache warm-up. Đặt stabilization window, cooldown và minimum replica phù hợp. Kiểm thử khi traffic giảm rồi tăng lại.

## 13. Phân tích bottleneck và chọn hành động

### 13.1. Dùng timeline liên kết

Đặt offered load, completed throughput, latency, errors, resource saturation, queue và dependency metrics trên cùng timeline. Tìm thời điểm metric bắt đầu lệch và đối chiếu với trace hoặc log. Kiểm tra thay đổi cấu hình/autoscaling cùng thời điểm.

### 13.2. Phân biệt triệu chứng và nguyên nhân

CPU cao có thể là nguyên nhân hoặc hệ quả của retry storm. Queue tăng có thể do consumer chậm, provider throttle hoặc database lock. Latency API tăng có thể bắt nguồn từ connection pool chứ không phải code route. Dùng trace và profiling trong môi trường thử nghiệm để xác định bottleneck.

### 13.3. Kiểm tra theo tầng

1. Client/load generator: offered rate, dropped iterations và network.
2. Gateway/network: connection, TLS, routing, rate limit và queue.
3. Application: CPU, memory, GC, thread pool, lock và request time.
4. Data layer: query, index, lock, IOPS, connection và replication.
5. Messaging: partition, consumer lag, retry, DLQ và oldest age.
6. External dependency: latency, error, quota và throttling.
7. Business layer: completion, duplicate, pending, unknown và reconciliation.

### 13.4. Đề xuất cải thiện có thể kiểm chứng

Mỗi action cần nêu giả thuyết, thay đổi, metric dự kiến cải thiện, rủi ro và cách test lại. Ví dụ, thêm index có thể giảm query latency nhưng tăng write cost; tăng consumer concurrency có thể drain queue nhanh hơn nhưng tăng database pressure. Kiểm tra trade-off thay vì chỉ đo metric mục tiêu.

## 14. Kịch bản thực hành và bài tập

### Kịch bản A – tìm giới hạn ở tải bình thường

**Tình huống:** dịch vụ có traffic tăng đều theo tenant mới.

**Thực hành:** dựng workload mix đại diện, chạy load test theo bậc, đo completed throughput, p95/p99, error rate, saturation và business completion.

**Câu hỏi:** metric nào thay đổi đầu tiên? Mức tải nào vẫn đạt SLO? Kết quả có ổn định qua nhiều lần chạy không?

**Evidence:** test plan, workload profile, run ID, dashboard, result summary và safe envelope.

### Kịch bản B – spike sau chiến dịch

**Tình huống:** traffic tăng gấp nhiều lần trong thời gian ngắn rồi giảm.

**Thực hành:** chạy spike test, quan sát autoscaling delay, queue, rate limit và recovery. Xác minh hệ thống không giữ backlog quá lâu sau spike.

**Câu hỏi:** có cần pre-scale không? Admission control bắt đầu ở đâu? Queue drain mất bao lâu?

### Kịch bản C – provider chậm và retry storm

**Tình huống:** payment provider tăng latency và trả throttling.

**Thực hành:** fault injection có kiểm soát trong sandbox, tăng traffic, quan sát timeout, retry budget, circuit breaker, unknown outcome và queue growth.

**Câu hỏi:** retry có khuếch đại tải không? Khi nào circuit breaker mở? Giao dịch nào cần reconciliation?

### Kịch bản D – mất một zone khi tải cao

**Tình huống:** một zone không phục vụ được traffic.

**Thực hành:** failover-under-load trong môi trường được phê duyệt, đo capacity còn lại, traffic shift, latency và error rate. Xác minh workload priority và N-1 limit.

**Câu hỏi:** safe limit có giảm không? Có cần hạ traffic ceiling hoặc load shedding không?

### Kịch bản E – queue backlog sau khi phục hồi

**Tình huống:** dependency trở lại bình thường nhưng queue còn lớn.

**Thực hành:** giảm incoming load, tăng consumer concurrency theo từng bước, đo drain rate và downstream saturation; xác minh idempotency và business reconciliation.

**Câu hỏi:** mức concurrency nào drain nhanh mà không làm database quá tải? Khi nào backlog trở lại mức bình thường?

## 15. Ghi nhận kết quả và cập nhật giới hạn vận hành

### 15.1. Test report tối thiểu

Báo cáo cần có:

- Mục tiêu và câu hỏi kiểm thử.
- Service/version/configuration/environment.
- Workload model, dataset và test generator.
- Test type, stages, duration và run ID.
- Offered/admitted/completed/rejected/failed rate.
- Latency distribution, errors, saturation và queue.
- Dependency/provider behavior.
- Business invariant và reconciliation result.
- Stop condition đã xảy ra hoặc không xảy ra.
- Bottleneck, assumptions và giới hạn suy rộng.
- Safe operating envelope, headroom và degraded-mode limit.
- Owner, reviewer, action item và ngày đánh giá lại.

### 15.2. Mẫu test plan

```yaml
load_test_plan:
  id: <test-id>
  service: <service-name>
  environment: <approved-performance-environment>
  version: <artifact-version>
  owner: <service-or-performance-owner>
  approver: <authorized-approver>
  objective: <question-to-answer>
  workload:
    model: <open-or-closed>
    request_mix: <mix-reference>
    arrival_rate: <rate-profile>
    concurrency_limit: <maximum>
    burst_profile: <profile-or-none>
    dataset: <synthetic-dataset-reference>
  acceptance:
    latency: <p95-p99-target>
    error_rate: <target>
    business_completion: <target>
    queue_age: <target>
    invariants: <validation-reference>
  guardrails:
    max_duration: <duration>
    max_rate: <rate>
    stop_conditions:
      - <measurable-condition>
  telemetry:
    dashboards: <references>
    alerts: <references>
  cleanup: <procedure-reference>
```

### 15.3. Mẫu safe operating envelope

```yaml
safe_operating_envelope:
  service: <service-name>
  version: <validated-version>
  configuration: <config-reference>
  topology: <replica-zone-region-reference>
  workload_profile: <mix-and-dataset-reference>
  validated_conditions:
    sustainable_arrival_rate: <rate>
    max_concurrency: <count>
    sustained_duration: <duration>
    p95_latency: <measured-value>
    p99_latency: <measured-value>
    error_rate: <measured-value>
    business_completion: <measured-value>
  degraded_mode:
    failure_condition: <n-1-or-dependency-degraded>
    safe_traffic_ceiling: <rate>
    disabled_features: <feature-list>
  protection:
    admission_control: <threshold-and-owner>
    rate_limit: <policy-reference>
    backpressure: <queue-policy>
    load_shedding: <priority-policy>
  stop_conditions: <dashboard-or-runbook-reference>
  evidence: <test-report-and-run-id>
  reviewed_by: <service-platform-business-owners>
  review_trigger: <date-or-change-event>
```

### 15.4. Theo dõi sau khi áp dụng giới hạn

Sau khi cập nhật rate limit, autoscaling, queue policy hoặc traffic ceiling, quan sát production theo change plan. So sánh offered/admitted/completed rate, latency, rejected rate, customer impact và error budget. Một giới hạn quá thấp có thể gây từ chối hợp lệ; giới hạn quá cao có thể không bảo vệ được service. Điều chỉnh cần có evidence và approval.

## 16. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Workload model | Request mix, arrival/concurrency, burst, tenant skew và dataset | Service/business owner xác nhận tính đại diện |
| Test environment | Topology, resource, quota và khác biệt với production | Review environment parity và giới hạn suy rộng |
| SLI/SLO | Metric definition, thresholds và business invariants | Kiểm tra query, denominator và synthetic journey |
| Test execution | Script/version, run ID, stages và generator metrics | Tái hiện một lần chạy đại diện |
| Performance result | Offered/completed throughput, latency, error và saturation | Phân tích timeline và bottleneck |
| Safe envelope | Sustainable limit, headroom, N-1/degraded ceiling | Đối chiếu với workload forecast và failure mode |
| Protection controls | Admission control, rate limit, backpressure, load shedding | Test vượt ngưỡng có kiểm soát và xác minh hành vi |
| Observability | Dashboard, alert, runbook và paging | Synthetic threshold breach tới đúng người nhận |
| Recovery | Queue drain, dependency recovery và data reconciliation | Diễn tập sau spike/provider failure |
| Governance | Owner, approval, stop conditions và review trigger | Kiểm tra change record và authority |

### 16.1. Tiêu chí sẵn sàng

Khả năng phục vụ an toàn có thể được xem là sẵn sàng khi:

- Workload model đại diện cho request mix, peak, burst và dependency thực tế.
- SLI/SLO, business completion và invariant được định nghĩa rõ.
- Test environment và khác biệt với production được ghi nhận.
- Load test đo được offered, admitted và completed throughput.
- Bottleneck và saturation point được xác định qua evidence lặp lại.
- Safe operating envelope có điều kiện, headroom và degraded-mode limit.
- Admission control/rate limit/backpressure/load shedding được kiểm chứng khi vượt ngưỡng.
- Autoscaling, quota và dependency capacity được đánh giá.
- Stop condition, owner, dashboard, alert và runbook sẵn sàng.
- Kết quả có thể truy vết tới version, config, dataset và test run.
- Có trigger đánh giá lại khi traffic, topology, owner hoặc dependency thay đổi.

Nếu chỉ biết điểm sập mà chưa xác định mức phục vụ bền vững, headroom và cách bảo vệ critical journey, chưa đủ cơ sở để đặt giới hạn production.

## 17. Checklist thực hành

### Trước khi test

- [ ] Mục tiêu, scope và câu hỏi cần trả lời được ghi.
- [ ] Workload mix và peak profile được owner xác nhận.
- [ ] SLI/SLO, business invariant và acceptance threshold rõ.
- [ ] Đúng environment, version, config và synthetic dataset.
- [ ] Load generator có đủ capacity.
- [ ] Provider sandbox và egress guardrail đã xác nhận.
- [ ] Max rate, duration, concurrency và stop condition đã đặt.
- [ ] Người trực, dashboard, alert và cleanup owner sẵn sàng.

### Trong khi test

- [ ] Offered/admitted/completed rate được theo dõi.
- [ ] p95/p99, errors và business completion nằm trong dashboard.
- [ ] CPU/memory/GC/pool/database/queue/dependency được quan sát.
- [ ] Ramp-up và steady-state theo plan.
- [ ] Không có dropped iteration hoặc generator bottleneck chưa xử lý.
- [ ] Stop condition được kích hoạt khi cần.
- [ ] Không phát sinh side effect ngoài scope.

### Sau khi test

- [ ] Queue drain và cooldown hoàn tất.
- [ ] Business invariant, duplicate và reconciliation được kiểm tra.
- [ ] Bottleneck và saturation point có evidence.
- [ ] Safe envelope/headroom/degraded limit được ghi.
- [ ] Test artifacts, run ID, config và report được lưu.
- [ ] Action item có owner, deadline và acceptance criteria.
- [ ] Dashboard, alert, rate limit và runbook được cập nhật nếu cần.
- [ ] Có trigger chạy lại khi workload hoặc dependency thay đổi.

## 18. Những sai lầm thường gặp

**Chỉ báo cáo RPS tối đa.** RPS không nói rõ request mix, latency, lỗi hoặc tính đúng đắn nghiệp vụ. Báo cáo workload envelope và completed throughput cùng SLI.

**Dùng average latency.** Tail latency có thể tăng mạnh trong khi average còn thấp. Theo dõi p95/p99 theo route và dependency.

**Không mô hình hóa burst và tenant skew.** Traffic trung bình che giấu peak và hot tenant. Dùng workload profile đại diện.

**Chỉ dùng closed workload.** Khi service chậm, tốc độ gửi tự giảm và che giấu backlog. Chọn open/closed model theo hành vi thực tế.

**Load generator trở thành bottleneck.** Offered load không đạt nhưng kết luận service đã tới giới hạn. Theo dõi generator utilization và dropped iterations.

**Test trên dataset quá nhỏ.** Cache hit và query plan không giống production. Dùng dataset synthetic đủ đại diện và ghi khác biệt.

**Chạy tới khi hệ thống sập.** Có thể làm hỏng môi trường hoặc dependency dùng chung. Đặt max rate, stop condition và quyền dừng trước khi test.

**Tăng replica mà không kiểm tra downstream.** Database/provider vẫn giới hạn và có thể bị quá tải nhanh hơn. Đánh giá capacity đầu-cuối.

**Không test failure-under-load.** Tổng capacity khỏe mạnh không phản ánh capacity khi mất zone. Xác định N-1/degraded limit.

**Retry vô hạn khi dependency chậm.** Retry storm làm tăng tải. Đặt timeout, backoff, jitter, retry budget và idempotency.

**Queue count ổn nhưng oldest age tăng.** Consumer có thể không theo kịp deadline nghiệp vụ. Theo dõi queue age và completion.

**Không kiểm tra business invariant.** Throughput cao nhưng tạo duplicate hoặc mất giao dịch. Đối soát trạng thái và side effect.

**Không cập nhật runbook sau khi đặt limit.** On-call không biết threshold và hành động. Liên kết giới hạn với alert, owner và procedure.

## 19. Duy trì giới hạn phục vụ trong vòng đời dịch vụ

Safe operating envelope phải được xem xét lại khi traffic forecast, request mix, tenant count, data volume, topology, instance type, autoscaling, SLO hoặc dependency thay đổi. Sau một incident do saturation, so sánh tải thực tế với envelope để xác định giả định nào sai. Sau khi tối ưu code hoặc tăng capacity, chạy lại profile tương đương để xác nhận giới hạn mới.

Service owner chịu trách nhiệm chấp thuận workload envelope và business impact; SRE/performance owner thiết kế test và phân tích kết quả; platform/database/broker owners xác nhận capacity của từng tầng; dependency/vendor owner xác nhận quota và behavior; operations/on-call owner duy trì dashboard, alert, runbook và stop action; business owner xác nhận priority và degraded mode. Người có quyền phê duyệt phải được ghi trong test/change record.

Theo dõi production metrics để phát hiện drift: offered/completed throughput, p95/p99, error budget burn, saturation, queue age, throttling và rejection rate. Thiết lập cảnh báo trước khi chạm safe limit, không chỉ khi đã xảy ra outage. Khi metric vượt watch threshold, review forecast và chuẩn bị scale/limit; khi stop threshold bị vi phạm, áp dụng admission control, load shedding hoặc incident process theo runbook.

Giới hạn cần được truyền đạt tới release team và on-call: workload nào đã được kiểm chứng, traffic ceiling ở normal/degraded mode, trigger nào phải giảm tải, ai được phép thay đổi quota và bằng chứng nào cần có trước khi nâng giới hạn. Cập nhật service catalog, capacity plan và ORR evidence để đội khác không dùng một con số cũ ngoài điều kiện đã kiểm tra.

Kiểm thử tải có giá trị khi biến quan sát thành hành động vận hành cụ thể. Khi workload model đại diện, SLI/SLO rõ, test có guardrail, saturation được xác định và cơ chế bảo vệ được diễn tập, đội ngũ có thể đặt giới hạn phục vụ an toàn, duy trì headroom và bảo vệ các hành trình nghiệp vụ quan trọng khi nhu cầu tăng hoặc dependency suy giảm.
