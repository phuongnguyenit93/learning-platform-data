# Xác định điểm gây lỗi cùng thời lượng, cường độ và điều kiện kích hoạt

## Mục tiêu bài học

Một kịch bản fault injection chỉ có thể lặp lại và đánh giá được khi nhóm mô tả rõ lỗi được đưa vào đâu, kéo dài bao lâu, mạnh đến mức nào và bắt đầu trong điều kiện nào. Cùng một loại lỗi mạng hoặc lỗi phụ thuộc có thể tạo ra kết quả rất khác nhau tùy điểm tác động, cường độ, thời điểm và tải nền.

Trong kiểm thử độ tin cậy, các tham số này giúp biến câu hỏi chung như “hệ thống có chịu được lỗi dependency không?” thành một thí nghiệm có thể kiểm chứng. Bài học tập trung vào cách xác định và ghi lại bốn chiều của kịch bản:

- **Điểm gây lỗi (failure point):** thành phần, ranh giới hoặc luồng nào sẽ chịu tác động.
- **Thời lượng (duration):** lỗi bắt đầu và kết thúc khi nào, kéo dài bao lâu, có lặp lại hay không.
- **Cường độ (intensity):** mức độ suy giảm được áp dụng, chẳng hạn tỷ lệ request lỗi, độ trễ tăng thêm hoặc số replica bị dừng.
- **Điều kiện kích hoạt (trigger condition):** sự kiện hoặc điều kiện nào khiến lỗi bắt đầu.

Sau bài học, bạn có thể thiết kế ma trận fault injection, tăng mức tác động có kiểm soát, xác định tiêu chí dừng và thu thập bằng chứng liên quan đến SLI/SLO, failover, RTO/RPO và tính nhất quán dữ liệu.

## 1. Vì sao phải mô tả đủ bốn chiều?

Nếu chỉ ghi “mô phỏng mất mạng”, người thực hiện khác không biết nên chặn kết nối giữa hai dịch vụ, giữa hai vùng hay giữa client và API; chặn trong 2 giây hay 20 phút; làm mất 1% hay 100% gói tin; và bắt đầu ngay khi chạy test hay khi hệ thống đạt tải cao.

Thiếu một trong các chiều này sẽ gây ra những vấn đề:

- **Không tái lập được:** hai lần chạy thực chất tạo ra hai sự cố khác nhau.
- **Không so sánh được:** kết quả giữa phiên bản hoặc môi trường không cùng điều kiện.
- **Không tìm được ngưỡng chịu lỗi:** chỉ biết một bài test pass/fail mà không biết mức nào khiến hệ thống suy giảm.
- **Không xác định được nguyên nhân:** nhiều thành phần hoặc nhiều loại lỗi thay đổi cùng lúc.
- **Không chứng minh được phục hồi:** chỉ quan sát lúc đang gây lỗi mà không đo thời gian và trạng thái sau khi gỡ lỗi.

Một kịch bản tốt phải liên kết tham số gây lỗi với giả thuyết, chỉ số quan sát và tiêu chí đạt. Ví dụ: “Khi dịch vụ tồn kho tăng thêm 800 ms độ trễ trong 5 phút ở mức tải 70% dự kiến, API đặt hàng vẫn phải giữ p95 trong SLO hoặc từ chối có kiểm soát, không tạo đơn trùng và phục hồi backlog trong giới hạn đã định.”

## 2. Xác định điểm gây lỗi (failure point)

Điểm gây lỗi là vị trí mà tại đó nhóm đưa vào một điều kiện bất thường. Điểm này cần cụ thể đủ để biết tác động lan truyền qua những thành phần nào.

### 2.1. Các lớp có thể đưa lỗi vào

| Lớp | Ví dụ điểm gây lỗi | Tác động cần quan sát |
|---|---|---|
| Client hoặc caller | Timeout ngắn, ngắt kết nối, gửi lại request | Kết quả caller nhìn thấy, retry, thao tác hoàn tất muộn |
| API/gateway | Từ chối một tỷ lệ request, tăng độ trễ, giới hạn kết nối | Availability theo request, 429/5xx, latency và routing |
| Service instance | Dừng một replica, giới hạn CPU/bộ nhớ, làm worker ngừng nhận việc | Failover, tải chuyển sang instance khác, pool và backlog |
| Dependency | Làm cơ sở dữ liệu, dịch vụ xác thực hoặc dịch vụ tồn kho phản hồi chậm/lỗi | Timeout, circuit breaker, fallback và lỗi dây chuyền |
| Network | Tăng latency, jitter, packet loss hoặc cô lập một đường kết nối | Lỗi một phần, timeout, partition và đồng bộ lại |
| Message broker/consumer | Tạm dừng consumer, làm chậm ack hoặc gián đoạn kết nối broker | Số message chưa xử lý, tuổi backlog, message bị lặp hoặc thiếu |
| Storage/data path | Làm chậm I/O hoặc làm một replica không nhận cập nhật | Commit, replication lag, tính nhất quán và khả năng phục hồi |
| Scheduler/background worker | Tạm dừng tác vụ định kỳ hoặc giảm số worker | Công việc trễ, backlog, tác vụ chồng lấn và thời gian hội tụ |

### 2.2. Chọn điểm gây lỗi theo giả thuyết

Không nên chọn điểm gây lỗi chỉ vì công cụ hỗ trợ sẵn. Hãy bắt đầu từ một rủi ro trong luồng nghiệp vụ:

1. Xác định chức năng và các bước phụ thuộc của nó.
2. Chọn thành phần có thể gây ra lỗi hoặc làm giảm chất lượng chức năng.
3. Xác định ranh giới nơi lỗi được đưa vào và nơi kết quả sẽ được quan sát.
4. Liệt kê thành phần downstream có thể chịu ảnh hưởng.
5. Chọn telemetry để phân biệt lỗi tại điểm gây ra với hậu quả lan truyền.

Ví dụ, khi kiểm tra luồng đặt hàng, điểm gây lỗi có thể là kết nối giữa Order API và Inventory Service. Kết quả quan sát không chỉ là response của Inventory Service mà còn gồm thời gian xử lý Order API, tỷ lệ request thất bại, số worker đang chờ, số đơn được tạo và trạng thái đồng bộ kho.

### 2.3. Phạm vi tác động (blast radius)

Điểm gây lỗi và phạm vi tác động là hai khái niệm khác nhau. Điểm gây lỗi cho biết ta can thiệp ở đâu; blast radius cho biết bao nhiêu thành phần, người dùng hoặc dữ liệu có thể bị ảnh hưởng.

Trước khi chạy, ghi rõ:

- Một instance, một replica, một vùng hay toàn bộ dịch vụ.
- Một endpoint, một tenant, một loại request hay mọi luồng.
- Một dependency riêng lẻ hay toàn bộ đường mạng.
- Dữ liệu thử nghiệm nào có thể bị thay đổi.
- Những thành phần nào phải tiếp tục hoạt động trong khi thử nghiệm.

Nên bắt đầu với phạm vi nhỏ nhất đủ kiểm chứng giả thuyết. Nếu mục tiêu là chứng minh bulkhead cô lập dependency tồn kho, hãy tác động đúng pool hoặc kết nối của dependency đó và quan sát một luồng độc lập vẫn hoạt động. Làm lỗi toàn bộ mạng sẽ không giúp phân biệt hiệu quả của bulkhead.

## 3. Xác định thời lượng (duration)

Thời lượng mô tả khoảng thời gian fault được duy trì. Cần phân biệt thời gian cấu hình fault, thời gian hệ thống thực sự chịu tác động và thời gian phục hồi sau khi gỡ fault.

### 3.1. Các mốc thời gian cần ghi

| Mốc | Ý nghĩa |
|---|---|
| `t_prepare` | Hệ thống đã đạt trạng thái baseline và sẵn sàng thử nghiệm |
| `t_trigger` | Điều kiện kích hoạt được thỏa mãn và lệnh đưa fault bắt đầu |
| `t_effective` | Telemetry xác nhận fault đã thực sự ảnh hưởng điểm đích |
| `t_release` | Fault được gỡ bỏ hoặc điều kiện bất thường kết thúc |
| `t_recovered` | Chức năng đầu-cuối trở lại tiêu chí ổn định đã định nghĩa |

Thời gian fault được cấu hình có thể khác thời gian ảnh hưởng thực tế. Ví dụ, công cụ chặn kết nối trong 60 giây nhưng dịch vụ chỉ bắt đầu lỗi sau khi pool kết nối cạn ở giây thứ 20. Ghi cả thời điểm áp dụng lẫn thời điểm có tác động giúp giải thích kết quả chính xác hơn.

### 3.2. Các kiểu thời lượng

- **Xung ngắn (pulse):** gây lỗi trong một khoảng ngắn để kiểm tra timeout, retry, reconnect hoặc phát hiện gián đoạn.
- **Duy trì liên tục (sustained):** giữ lỗi đủ lâu để kiểm tra khả năng cô lập, tích lũy backlog, cạn tài nguyên hoặc failover.
- **Lặp theo chu kỳ (intermittent):** bật/tắt lỗi theo chu kỳ để kiểm tra khả năng chịu chập chờn, ổn định kết nối và hành vi retry.
- **Tăng dần theo giai đoạn:** tăng thời lượng qua từng lần chạy để tìm ngưỡng mà hệ thống bắt đầu suy giảm.
- **Gắn với một sự kiện:** duy trì fault đến khi một điều kiện quan sát được xảy ra, chẳng hạn circuit breaker mở hoặc failover hoàn tất; vẫn cần thời lượng tối đa để tránh chạy vô hạn.

### 3.3. Chọn thời lượng phù hợp

Thời lượng cần dựa trên cơ chế đang kiểm tra:

- Kiểm tra timeout có thể chỉ cần vài lần timeout liên tiếp.
- Kiểm tra circuit breaker cần đủ thời gian để vượt ngưỡng mở mạch và quan sát trạng thái half-open.
- Kiểm tra failover cần bao gồm phát hiện lỗi, chuyển tải và xác nhận giao dịch đầu-cuối.
- Kiểm tra backlog cần đủ thời gian để hàng đợi tích lũy và sau đó theo dõi tốc độ drain.
- Soak test cần kéo dài đủ để quan sát xu hướng tài nguyên, tác vụ định kỳ và lỗi tích lũy.

Không có một thời lượng mặc định phù hợp cho mọi loại fault. Hãy ghi rõ lý do chọn thời lượng và điều kiện kết thúc. Khi đo RTO, cần đo đến khi chức năng hoạt động ổn định, không dừng đồng hồ ngay khi tiến trình khởi động.

## 4. Xác định cường độ (intensity)

Cường độ mô tả mức độ mạnh/yếu của điều kiện bất thường. Cần biểu diễn bằng đơn vị có thể đo hoặc cấu hình, thay vì dùng các từ mơ hồ như “một ít lỗi” hay “tải cao”.

### 4.1. Cường độ theo loại fault

| Loại fault | Tham số cường độ có thể dùng | Ví dụ minh họa |
|---|---|---|
| Request failure | Tỷ lệ request bị từ chối hoặc lỗi | 1%, 5%, 20% request đến dependency thất bại |
| Latency injection | Độ trễ tăng thêm, phân bố và jitter | Thêm 200 ms cố định hoặc 100–800 ms ngẫu nhiên |
| Network loss | Tỷ lệ packet loss, jitter, băng thông giới hạn | Mất 0,5% gói tin hoặc giới hạn băng thông của link thử nghiệm |
| Instance failure | Số replica/worker bị dừng | Dừng 1 trong 4 replica |
| Resource pressure | CPU quota, memory limit, I/O throughput | Giảm CPU quota của worker thử nghiệm |
| Queue/consumer | Số worker, tốc độ ack, thời gian pause | Giảm consumer từ 8 xuống 2 worker |
| Data fault | Tỷ lệ bản ghi thử nghiệm bị sai hoặc thiếu trường | Một tập nhỏ payload thử nghiệm không hợp lệ |

Các giá trị trong bảng chỉ là ví dụ để minh họa cách biểu diễn. Cần chọn ngưỡng theo kiến trúc, tải nền, giới hạn môi trường và yêu cầu nghiệp vụ.

### 4.2. Tăng cường độ theo từng bước

Một cách tiếp cận hữu ích là bắt đầu ở mức thấp, quan sát phản ứng rồi tăng dần. Ví dụ với dependency chậm:

1. Baseline: độ trễ bình thường, không đưa fault.
2. Mức nhẹ: tăng thêm 100 ms.
3. Mức vừa: tăng thêm 500 ms.
4. Mức cao: tăng thêm 1.500 ms hoặc đến gần timeout của caller.
5. Mức giới hạn: chỉ thực hiện nếu môi trường và tiêu chí an toàn cho phép.

Ở mỗi mức, ghi lại p95/p99, timeout rate, throughput, queue depth, số retry và trạng thái circuit breaker. Không tăng mức tiếp theo nếu mức hiện tại đã vượt ngưỡng dừng hoặc dữ liệu chưa được đối soát.

### 4.3. Cường độ không chỉ là tỷ lệ lỗi

Với network latency, cùng độ trễ trung bình có thể tạo tác động khác nhau nếu một trường hợp ổn định còn trường hợp kia có jitter lớn. Với replica failure, dừng một replica trong cụm 3 replica khác với dừng một replica trong cụm 20 replica. Vì vậy, cần ghi thêm mẫu số và phân bố:

- “Dừng 1 replica” phải kèm tổng số replica và vai trò replica đó.
- “Lỗi 5% request” phải nêu 5% được chọn ngẫu nhiên, theo tenant, theo vùng hay theo loại request.
- “Tăng 500 ms” phải nêu độ trễ cố định hay phân bố ngẫu nhiên, có giới hạn tối đa hay không.
- “Giảm CPU” phải nêu quota ban đầu, quota sau thay đổi và thời điểm có hiệu lực.

### 4.4. Tránh thay đổi nhiều biến cùng lúc

Nếu cùng lúc tăng latency, packet loss và dừng replica, kết quả không cho biết yếu tố nào gây lỗi. Trong giai đoạn tìm nguyên nhân, nên thay đổi một biến chính mỗi lần và giữ các điều kiện còn lại ổn định. Khi đã hiểu tác động riêng lẻ, có thể thiết kế bài thử kết hợp để kiểm tra tương tác giữa các fault.

## 5. Xác định điều kiện kích hoạt (trigger condition)

Trigger condition quy định khi nào fault bắt đầu. Trigger cần xác định được bằng sự kiện hoặc phép đo rõ ràng, có thể tái lập và có timeout dự phòng.

### 5.1. Kích hoạt theo thời gian

Fault bắt đầu sau một khoảng chờ cố định kể từ khi test bắt đầu hoặc sau khi baseline ổn định trong một khoảng xác định.

Ví dụ: sau khi tải đạt ổn định 5 phút, dừng một worker trong 60 giây. Cách này đơn giản và dễ tái lập, nhưng nếu tải không đạt điều kiện dự kiến thì fault có thể bắt đầu ở trạng thái không phù hợp.

### 5.2. Kích hoạt theo ngưỡng đo

Fault chỉ bắt đầu khi một metric đạt ngưỡng:

- CPU sử dụng vượt 70% trong 2 phút.
- Queue depth vượt 1.000 message.
- Request rate ổn định trên 500 request/giây.
- p95 latency của baseline nằm trong khoảng đã định trước.

Nên dùng cửa sổ quan sát và thời gian duy trì ngưỡng (*for duration*) để tránh kích hoạt do một spike ngắn. Cần xác định nguồn metric, chu kỳ cập nhật và cách xử lý khi metric mất dữ liệu.

### 5.3. Kích hoạt theo sự kiện nghiệp vụ

Fault có thể bắt đầu sau một sự kiện trong test flow, chẳng hạn:

- Khi giao dịch kiểm thử đầu tiên được commit.
- Khi consumer nhận được message có operation ID xác định.
- Khi failover bắt đầu hoặc khi một replica được đánh dấu unhealthy.
- Khi một lô dữ liệu thử nghiệm đi qua một bước xử lý cụ thể.

Cách này giúp đặt fault đúng giai đoạn nghiệp vụ cần kiểm tra. Cần dùng correlation ID hoặc event marker để xác định chính xác sự kiện kích hoạt.

### 5.4. Kích hoạt thủ công hoặc qua bộ điều phối test

Người vận hành hoặc test harness có thể bắt đầu fault sau khi xác nhận các điều kiện sẵn sàng. Cách này phù hợp với bài thử nhiều bước, nhưng phải ghi lại người/tiến trình kích hoạt, timestamp và kết quả xác nhận. Tránh thao tác thủ công không có log vì khó tái lập.

### 5.5. Trigger phải có timeout và điều kiện hủy

Nếu điều kiện kích hoạt không bao giờ xảy ra, bài test không được chờ vô hạn. Định nghĩa:

- Thời gian tối đa chờ trigger.
- Hành động khi trigger timeout: đánh dấu test không hợp lệ, hủy hoặc chạy lại.
- Điều kiện hủy nếu baseline không ổn định hoặc telemetry không đủ.
- Cách xác nhận fault thực sự được áp dụng.

Không được coi “đã gửi lệnh fault” là bằng chứng fault đã có hiệu lực. Hãy kiểm tra metric, log hoặc trạng thái tại đúng điểm gây lỗi.

## 6. Kết hợp bốn chiều thành một kịch bản tái lập

Một mô tả đầy đủ nên có ít nhất các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mục tiêu | Rủi ro hoặc giả thuyết cần kiểm chứng |
| Điểm gây lỗi | Thành phần, kết nối, vùng hoặc luồng chịu tác động |
| Phạm vi | Replica, endpoint, tenant, request hoặc dữ liệu thử nghiệm |
| Cường độ | Giá trị, đơn vị, phân bố và mẫu số |
| Thời lượng | Thời điểm bắt đầu, thời gian duy trì, kiểu lặp và thời gian phục hồi quan sát |
| Trigger | Sự kiện/ngưỡng, cửa sổ đánh giá, timeout chờ trigger |
| Tải nền | Request rate, concurrency, loại giao dịch và trạng thái hệ thống |
| Chỉ số | SLI availability, latency, throughput, queue, correctness/consistency |
| Tiêu chí đạt | Ngưỡng chấp nhận và hành vi mong đợi |
| Điều kiện dừng | Ngưỡng an toàn, lỗi dữ liệu, vượt phạm vi hoặc mất telemetry |
| Phục hồi | Cách gỡ fault, xác minh chức năng và đối soát dữ liệu |

Ví dụ cấu hình có thể biểu diễn bằng YAML:

```yaml
scenario: inventory_dependency_slowdown
objective: verify_order_service_isolation
target:
  component: inventory-service
  boundary: order-api-to-inventory
  scope: test-tenant-only
fault:
  type: added_latency
  intensity:
    distribution: fixed
    value: 800ms
  duration: 5m
trigger:
  type: metric_threshold
  metric: test_request_rate
  condition: above
  threshold: 200rps
  for: 2m
  timeout: 10m
load:
  concurrency: 100
  request_mix: representative
observe:
  - availability
  - latency_p95
  - latency_p99
  - timeout_rate
  - retry_rate
  - queue_depth
  - duplicate_operations
recovery:
  verify_end_to_end: true
  reconcile_operations: true
  max_recovery_time: 10m
```

Đây là cấu hình minh họa để cho thấy cách ghi các chiều. Tên metric, đơn vị, định dạng duration và cú pháp điều kiện cần điều chỉnh theo test harness thực tế. Không dùng trực tiếp các ngưỡng ví dụ nếu chưa xác định SLO, tải đại diện và giới hạn môi trường.

## 7. Ví dụ thực tế: kiểm tra dịch vụ phụ thuộc chậm

Giả sử Order API gọi Inventory Service trước khi xác nhận đơn hàng. Nhóm muốn kiểm tra liệu Order API có cô lập được lỗi khi Inventory Service chậm.

**Giả thuyết:** Khi Inventory Service tăng thêm độ trễ 800 ms trong 5 phút ở tải nền 200 request/giây, Order API không được làm cạn toàn bộ worker pool; các luồng không phụ thuộc tồn kho vẫn phải hoạt động; không có đơn trùng hoặc xác nhận tồn kho sai.

**Thiết kế:**

1. Chọn đúng ranh giới Order API → Inventory Service làm điểm gây lỗi.
2. Chỉ áp dụng fault cho tenant và dữ liệu kiểm thử.
3. Đợi request rate duy trì trên 200 request/giây trong 2 phút mới kích hoạt.
4. Thêm 800 ms latency cố định trong 5 phút.
5. Duy trì tải đại diện và ghi baseline trước khi fault bắt đầu.
6. Theo dõi p95/p99, timeout, retry, circuit breaker, pool utilization, queue depth và tỷ lệ request thành công.
7. Gỡ fault, theo dõi backlog và chờ giao dịch đầu-cuối ổn định.
8. Đối soát operation ID để xác định thao tác đã commit, chưa commit hoặc bị xử lý lặp.

**Tiêu chí đạt minh họa:** circuit breaker mở theo ngưỡng cấu hình; worker pool không cạn; luồng độc lập vẫn đạt SLO; request bị ảnh hưởng không vượt error budget của bài test; sau khi gỡ fault, chức năng trở lại ổn định trong 10 phút; không có giao dịch bị mất hoặc trùng.

Nếu hệ thống không đạt, hãy phân tích xem nguyên nhân đến từ timeout không truyền xuống dependency, retry không giới hạn, bulkhead không tách pool, hay trigger xảy ra trước khi baseline ổn định. Bằng chứng cần gắn cùng timestamp và operation ID để kết nối nguyên nhân với kết quả.

## 8. Thiết kế ma trận thử nghiệm

Ma trận giúp khảo sát tác động theo từng chiều mà vẫn giữ được khả năng giải thích kết quả. Không cần chạy mọi tổ hợp ngay từ đầu. Bắt đầu với baseline, thay đổi một tham số chính, rồi mở rộng sang tương tác khi đã hiểu từng tác động riêng.

### 8.1. Ma trận cường độ và thời lượng

Ví dụ với fault tăng latency:

| Cường độ | 30 giây | 2 phút | 10 phút |
|---|---|---|---|
| +100 ms | Đo phản ứng ngắn | Kiểm tra retry/reconnect | Quan sát tích lũy tài nguyên |
| +500 ms | Đo tail latency | Kiểm tra timeout và circuit breaker | Kiểm tra backlog và khả năng phục hồi |
| +1.500 ms | Gần timeout của caller | Kiểm tra cô lập lỗi | Chỉ chạy nếu điều kiện an toàn cho phép |

Ở mỗi ô, ghi cùng bộ chỉ số và điều kiện tải. Nếu một mức đã vượt ngưỡng dừng, không tiếp tục các ô mạnh hơn chỉ để hoàn thành ma trận.

### 8.2. Ma trận trigger

| Trigger | Câu hỏi kiểm thử | Rủi ro cần kiểm soát |
|---|---|---|
| Sau 5 phút baseline | Hệ thống phản ứng ra sao ở tải ổn định? | Baseline có thể chưa đạt nếu tải thay đổi |
| Khi request rate vượt ngưỡng | Có chịu được lỗi khi tải cao không? | Spike ngắn có thể kích hoạt nhầm |
| Khi queue depth vượt ngưỡng | Lỗi có làm backlog tăng nhanh hơn năng lực xử lý không? | Metric cập nhật trễ hoặc mất dữ liệu |
| Sau một operation ID cụ thể | Lỗi có ảnh hưởng đúng giao dịch cần kiểm tra không? | Event marker không được ghi nhận |
| Khi failover bắt đầu | Hệ thống xử lý lỗi trong chuyển vùng thế nào? | Trigger lặp hoặc chạy sai pha |

### 8.3. Thử nghiệm kết hợp

Sau khi hiểu từng fault riêng lẻ, có thể kiểm tra tương tác như dependency chậm trong lúc tải cao, hoặc một replica dừng khi một vùng đang có network jitter. Khi làm vậy:

- Ghi rõ thứ tự kích hoạt và khoảng chồng lấn giữa các fault.
- Đảm bảo mỗi fault có thể nhận diện và gỡ bỏ độc lập.
- Đo tác động cộng dồn lên availability, latency, tài nguyên và dữ liệu.
- So sánh với kết quả của từng fault đơn lẻ để xác định tương tác.
- Giới hạn blast radius và có điều kiện dừng tổng thể.

## 9. Điều kiện dừng và khôi phục an toàn

Fault injection phải có điểm dừng rõ ràng. Một bài test cần tự dừng hoặc được dừng khi:

- Tỷ lệ lỗi, latency hoặc queue depth vượt ngưỡng an toàn đã phê duyệt.
- Có dấu hiệu mất dữ liệu, ghi trùng ngoài khả năng đối soát hoặc split brain.
- Fault vượt phạm vi tenant, instance, vùng hoặc dependency đã chọn.
- Telemetry quan trọng bị mất khiến không thể xác định tác động.
- Hệ thống không thể phục hồi trong thời lượng tối đa.
- Môi trường thử nghiệm ảnh hưởng đến người dùng hoặc workload ngoài phạm vi.

Quy trình khôi phục nên bao gồm:

1. Gỡ fault và xác minh cấu hình ban đầu đã được phục hồi.
2. Kiểm tra tiến trình, kết nối, replica và worker trở lại trạng thái mong đợi.
3. Theo dõi queue drain, replication lag và các tác vụ đang xử lý.
4. Đối soát dữ liệu theo operation ID, sequence, số lượng bản ghi và khóa duy nhất.
5. Chạy giao dịch đầu-cuối để xác nhận chức năng thực sự hoạt động.
6. Đo thời gian từ lúc bắt đầu sự cố đến lúc phục hồi ổn định; đối chiếu RTO/RPO.
7. Lưu lại cấu hình fault, log, metric, trace và kết quả test để tái lập.

Không đánh dấu phục hồi thành công chỉ vì lệnh gỡ fault trả về thành công hoặc health check xanh. Cần có bằng chứng ở cấp chức năng và dữ liệu.

## 10. Liên hệ với SLI/SLO, RTO và RPO

Các tham số fault chỉ có ý nghĩa khi kết quả được so sánh với mục tiêu dịch vụ:

- **Availability SLI:** tỷ lệ probe hoặc request hợp lệ thành công trong thời gian fault và sau khi gỡ fault.
- **Latency SLI:** p95/p99 và thời gian hoàn tất đầu-cuối khi dependency chậm hoặc tải tăng.
- **Throughput:** năng lực hoàn tất công việc và tốc độ drain backlog.
- **Correctness/consistency:** số thao tác thiếu, trùng, sai thứ tự hoặc chưa hội tụ.
- **RTO:** thời gian đến khi chức năng đầu-cuối phục hồi ổn định.
- **RPO:** độ lùi của điểm dữ liệu khôi phục so với mốc tham chiếu.

Ví dụ, fault kéo dài 5 phút không có nghĩa RTO là 5 phút. Nếu fault được gỡ ở phút thứ 5 nhưng backlog cần thêm 4 phút để xử lý và giao dịch đầu-cuối ổn định, thời gian phục hồi phải tính đến mốc ổn định theo định nghĩa đã thống nhất. Tương tự, không thể suy ra RPO từ thời lượng fault; phải kiểm tra timestamp/sequence dữ liệu thực sự khôi phục.

## 11. Mẫu ghi nhận kết quả

```text
Tên kịch bản:
Giả thuyết:
Môi trường và phiên bản:
Tải nền và baseline:
Điểm gây lỗi:
Blast radius:
Cường độ và đơn vị:
Thời lượng cấu hình:
Thời điểm trigger:
Loại trigger và điều kiện timeout:
Thời điểm fault có hiệu lực:
Thời điểm gỡ fault:
Availability SLI:
Latency/throughput/queue:
Tác động dữ liệu:
Điều kiện dừng có xảy ra không:
Thời điểm phục hồi ổn định:
RTO/RPO đo được:
Kết quả đạt/không đạt:
Log, metric, trace và operation ID:
Sai khác so với giả thuyết:
Hành động tiếp theo:
```

## 12. Những sai lầm thường gặp

- **Chỉ ghi tên fault:** không ghi điểm tác động, cường độ và phạm vi nên không tái lập được.
- **Không ghi mẫu số:** “dừng một replica” nhưng không nói cụm có bao nhiêu replica.
- **Dùng thời lượng cấu hình làm thời gian gián đoạn:** bỏ qua độ trễ phát hiện và thời gian phục hồi.
- **Kích hoạt ngay khi test bắt đầu:** baseline chưa ổn định nên không thể tách tác động của fault.
- **Dùng trigger không có timeout:** test có thể chờ vô hạn khi điều kiện không xảy ra.
- **Thay đổi nhiều biến cùng lúc:** không xác định được yếu tố gây ra kết quả.
- **Tăng cường độ liên tục sau khi đã vượt ngưỡng dừng:** tạo rủi ro ngoài phạm vi thử nghiệm.
- **Chỉ quan sát trong thời gian fault:** bỏ sót backlog, dữ liệu lệch và phục hồi chậm.
- **Coi lệnh gỡ fault thành công là phục hồi:** chưa chứng minh giao dịch đầu-cuối và dữ liệu đúng.

## 13. Checklist hoàn thành

- [ ] Điểm gây lỗi được xác định đến thành phần/ranh giới cụ thể.
- [ ] Blast radius và dữ liệu thử nghiệm được giới hạn.
- [ ] Cường độ có đơn vị, mẫu số, phân bố và giá trị rõ ràng.
- [ ] Thời lượng có mốc bắt đầu, kết thúc và khoảng quan sát phục hồi.
- [ ] Trigger có điều kiện, cửa sổ đánh giá và timeout chờ.
- [ ] Baseline ổn định trước khi fault được kích hoạt.
- [ ] Mỗi lần chạy có giả thuyết, chỉ số và tiêu chí đạt có thể kiểm chứng.
- [ ] Có ngưỡng dừng, cách gỡ fault và quy trình khôi phục.
- [ ] Đã đối soát dữ liệu, backlog và giao dịch sau phục hồi.
- [ ] Đã lưu đủ cấu hình, timestamp, log, metric, trace và kết quả RTO/RPO.

Một kịch bản fault injection có thể tái lập khi người khác biết chính xác tác động ở đâu, kéo dài bao lâu, mạnh đến mức nào và bắt đầu trong điều kiện gì. Gắn bốn chiều này với tải nền, SLI/SLO, điều kiện dừng và bằng chứng phục hồi giúp kết quả kiểm thử độ tin cậy có thể so sánh, giải thích và sử dụng để cải thiện hệ thống.
