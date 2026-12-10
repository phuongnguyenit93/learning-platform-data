# Giới hạn thời lượng, cường độ và số mục tiêu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định ba giới hạn chính của một thử nghiệm fault injection: thời lượng, cường độ lỗi và số mục tiêu chịu tác động.
- Chuyển giả thuyết reliability thành cấu hình thử nghiệm có phạm vi và điều kiện dừng rõ ràng.
- Tăng mức độ lỗi theo từng bước để quan sát ngưỡng suy giảm mà vẫn kiểm soát được ảnh hưởng.
- Phân biệt cấu hình lỗi dự kiến với tác động lỗi thực tế đã được xác minh.
- Thiết kế cơ chế tự hết hạn, rollback và xác nhận phục hồi sau khi kết thúc thử nghiệm.
- Lưu bằng chứng đủ để giải thích thử nghiệm đã tác động đến thành phần nào, trong bao lâu và ở mức nào.

## 1. Vì sao phải giới hạn fault injection

Fault injection tạo ra một điều kiện bất thường có chủ đích để kiểm tra cách hệ thống phản ứng. Có thể làm một phụ thuộc chậm, tăng tỷ lệ lỗi mạng, giới hạn CPU, dừng một instance hoặc làm gián đoạn một phần luồng xử lý. Mục tiêu là quan sát khả năng chịu lỗi, suy giảm có kiểm soát và phục hồi theo SLI/SLO, RTO/RPO đã xác định.

Một thử nghiệm chỉ có giá trị khi ta biết rõ phạm vi tác động. Nếu lỗi được áp dụng quá lâu, quá mạnh hoặc lên quá nhiều mục tiêu, nó có thể biến một phép kiểm tra có kiểm soát thành sự cố diện rộng. Ngược lại, tác động quá nhẹ hoặc quá ngắn có thể không đủ để kích hoạt cơ chế cần kiểm tra.

Ba giới hạn cần xác định trước khi chạy là:

1. **Thời lượng (duration):** lỗi bắt đầu khi nào, được duy trì bao lâu, có tăng dần hay không và khi nào phải được gỡ.
2. **Cường độ (intensity):** lỗi tác động mạnh đến mức nào, chẳng hạn độ trễ được thêm vào, tỷ lệ packet loss, phần trăm request lỗi, mức CPU bị giới hạn hoặc tỷ lệ instance bị dừng.
3. **Số mục tiêu (targets):** bao nhiêu instance, node, zone, dependency, request hoặc nhóm người dùng nằm trong phạm vi thử nghiệm.

Ba giới hạn này liên quan với nhau. Cùng một cường độ có thể an toàn khi chỉ áp dụng lên một instance trong vài chục giây, nhưng gây mất khả năng phục vụ khi áp dụng lên phần lớn replica trong nhiều phút. Vì vậy, không nên mô tả một thử nghiệm chỉ bằng tên lỗi như “network latency” hoặc “kill pod”; cần nêu cả thời lượng, cường độ và mục tiêu.

## 2. Bắt đầu từ giả thuyết và giới hạn chấp nhận

Trước khi chọn tham số, hãy viết giả thuyết có thể kiểm chứng. Ví dụ:

> Khi API tồn kho phản hồi chậm, checkout phải kết thúc request trong timeout đã định, không giữ thread vô hạn, không tạo đơn trùng và vẫn phục hồi backlog sau khi phụ thuộc hoạt động lại.

Giả thuyết cần gắn với:

- **Luồng nghiệp vụ:** checkout, thanh toán, đọc hồ sơ, tiêu thụ message hoặc một luồng cụ thể khác.
- **Bất biến:** điều kiện dữ liệu phải luôn đúng, ví dụ một khóa idempotency chỉ tạo một đơn.
- **SLI/SLO:** tỷ lệ yêu cầu thành công đúng, p95/p99, tỷ lệ lỗi, queue age hoặc chỉ số khác đã được thống nhất.
- **RTO/RPO nếu liên quan:** thời gian khôi phục và mức mất dữ liệu tối đa được phép.
- **Phạm vi môi trường:** staging, pre-production, một cell thử nghiệm hoặc production có kiểm soát theo quy trình đã phê duyệt.
- **Điều kiện dừng:** ngưỡng nào buộc phải dừng tiêm lỗi và bắt đầu rollback.

Không tự đặt một ngưỡng chung cho mọi hệ thống. Ví dụ, tỷ lệ lỗi 2% có thể đã vượt SLO của một dịch vụ thanh toán, nhưng có thể là mức chấp nhận được trong một bài thử nghiệm nội bộ trên endpoint không quan trọng. Dùng mục tiêu và giới hạn đã được chủ dịch vụ xác nhận.

## 3. Giới hạn thời lượng (duration)

### 3.1 Chọn thời gian theo cơ chế cần kiểm tra

Thời lượng phải đủ để cơ chế cần kiểm tra biểu hiện, nhưng không dài hơn mức cần thiết. Một lỗi mạng thoáng qua có thể kiểm tra retry và timeout trong thời gian ngắn. Một bài thử nghiệm circuit breaker cần đủ thời gian để breaker mở, giữ trạng thái và thử phục hồi. Một bài kiểm tra backlog cần duy trì lỗi đủ lâu để hàng đợi thay đổi rõ ràng, sau đó theo dõi đến khi backlog được xử lý.

| Giai đoạn | Mục đích | Điều cần ghi nhận |
| --- | --- | --- |
| Baseline | Xác nhận hệ thống ổn định trước khi tiêm lỗi. | SLI/SLO, tải, queue depth, tài nguyên và trạng thái dữ liệu ban đầu. |
| Apply/ramp | Bắt đầu tác động và tăng đến cường độ đã chọn. | Thời điểm yêu cầu áp dụng, thời điểm tác động thực sự xuất hiện và độ trễ kích hoạt. |
| Hold | Duy trì lỗi trong khoảng đã định. | SLI, lỗi, queue, hành vi fallback/retry và bất biến nghiệp vụ. |
| Remove | Gỡ lỗi hoặc để cơ chế tự hết hạn. | Thời điểm bắt đầu gỡ, thời điểm xác nhận tác động đã hết. |
| Recovery | Quan sát hệ thống trở về trạng thái ổn định. | Backlog, latency, lỗi còn sót, dữ liệu cần đối soát và thời gian phục hồi. |

Thời lượng tổng của thử nghiệm không chỉ là thời gian giữ lỗi. Nó còn gồm baseline, thời gian áp dụng, giai đoạn gỡ và phục hồi. Cần lưu riêng các mốc này để không nhầm thời điểm gửi lệnh với thời điểm lỗi thực sự bắt đầu hoặc kết thúc.

### 3.2 Thời lượng ngắn, kéo dài và theo chu kỳ

- **Ngắn:** phù hợp với timeout, lỗi kết nối thoáng qua, mất một request hoặc một lần restart có phạm vi nhỏ.
- **Kéo dài:** phù hợp với việc đánh giá circuit breaker, retry, queue growth, backpressure hoặc khả năng duy trì chế độ suy giảm.
- **Theo chu kỳ:** phù hợp khi cần kiểm tra nhiều lần lỗi xuất hiện rồi biến mất, chẳng hạn dependency chập chờn hoặc instance được restart luân phiên.

Một lỗi quá ngắn có thể kết thúc trước khi hệ thống ghi nhận đủ tín hiệu hoặc kích hoạt cơ chế bảo vệ. Một lỗi quá dài có thể làm cạn queue, connection hoặc tài nguyên ngoài phạm vi cần thiết. Hãy bắt đầu từ thời lượng nhỏ, quan sát kết quả, sau đó tăng thời gian nếu giả thuyết yêu cầu.

### 3.3 Dùng TTL và thời hạn tự động gỡ

Mọi fault injection có trạng thái kéo dài nên có thời hạn tự hết hiệu lực (TTL) hoặc một cơ chế cleanup tương đương. Điều này giúp tránh để lỗi tồn tại khi bộ điều khiển thử nghiệm bị ngắt, phiên làm việc mất kết nối hoặc người vận hành quên gỡ.

Một cấu hình minh họa:

```yaml
experiment:
  id: REL-FAULT-021
  fault:
    type: dependency-latency
    target: inventory-api
    duration_seconds: 90
    ttl_seconds: 120
```

Trong ví dụ, TTL dài hơn thời lượng giữ lỗi để có một khoảng đệm cho thao tác gỡ. Hệ thống thực tế cần định nghĩa rõ TTL được tính từ lúc tạo cấu hình hay lúc tác động bắt đầu, và cơ chế nào chịu trách nhiệm xóa cấu hình khi hết hạn.

Không nên chỉ dựa vào một lệnh cleanup thủ công ở cuối script. Cần có đường gỡ độc lập với luồng điều khiển chính, chẳng hạn lease có thời hạn, controller tự thu hồi hoặc cleanup hook có thể chạy lại an toàn.

## 4. Giới hạn cường độ (intensity)

### 4.1 Cường độ phải có đơn vị đo

Cường độ mô tả mức lỗi được đưa vào. Mỗi loại fault có cách đo riêng:

| Loại fault | Tham số cường độ | Ví dụ cách biểu diễn |
| --- | --- | --- |
| Network latency | Độ trễ bổ sung và độ biến thiên (jitter) | Thêm 150 ms vào một chiều hoặc round-trip theo định nghĩa công cụ. |
| Packet loss | Tỷ lệ gói tin bị loại bỏ | 1% hoặc 3% trên luồng mạng đã chọn. |
| Dependency error | Tỷ lệ request nhận lỗi hoặc timeout | 5% request đến một dependency trả lỗi mô phỏng. |
| CPU stress/throttle | Số CPU được cấp hoặc tỷ lệ thời gian bị throttle | Giới hạn một container ở một mức CPU đã định. |
| Memory pressure | Giới hạn memory hoặc mức áp lực được tạo | Mô phỏng giới hạn thấp hơn trong môi trường kiểm thử riêng. |
| Instance failure | Tỷ lệ hoặc số instance bị dừng | Dừng một trong bốn replica thuộc cell thử nghiệm. |
| Slow response | Phân bố độ trễ phản hồi | 20% request bị thêm 500 ms, phần còn lại không đổi. |

Phải ghi rõ tham số áp dụng ở đâu và theo chiều nào. Ví dụ, “150 ms latency” chưa đủ rõ nếu không nói độ trễ một chiều hay round-trip, áp dụng giữa hai service nào và có bao gồm jitter hay không.

### 4.2 Tăng cường độ theo từng nấc

Không nên bắt đầu bằng mức lỗi cực đại. Một cách tiếp cận an toàn hơn là tăng theo từng nấc có thể quan sát:

1. **Mức thấp:** xác nhận công cụ tiêm lỗi hoạt động và hệ thống phản ứng đúng với một tác động nhỏ.
2. **Mức trung bình:** kiểm tra timeout, retry, fallback, circuit breaker hoặc chuyển lưu lượng.
3. **Mức cao đã phê duyệt:** kiểm tra giới hạn bảo vệ và hành vi suy giảm trong phạm vi mục tiêu.
4. **Gỡ lỗi và phục hồi:** xác minh SLI, queue và dữ liệu trở lại trạng thái chấp nhận được.

Mỗi nấc cần có tiêu chí pass/stop riêng. Chỉ tăng cường độ khi hệ thống vẫn nằm trong giới hạn chấp nhận và bằng chứng ở nấc trước đã được ghi lại. Nếu một nấc làm vi phạm ngưỡng dừng, không tiếp tục tăng chỉ để hoàn thành ma trận thử nghiệm.

### 4.3 Cường độ danh nghĩa và cường độ thực tế

Giá trị cấu hình không đảm bảo tác động tương ứng đã xảy ra. Ví dụ, đặt 3% packet loss không có nghĩa 3% gói tin thực tế bị mất nếu bộ lọc gắn sai interface, traffic không đi qua đường đó hoặc công cụ không có quyền áp dụng. Đặt 200 ms latency cũng không đảm bảo request quan sát được tăng đúng 200 ms nếu có retry, cache hoặc timeout xảy ra trước.

Do đó, cần thu thập hai nhóm bằng chứng:

- **Injection evidence:** cấu hình được chấp nhận, target selector khớp mục tiêu, controller báo trạng thái active và timestamp bắt đầu.
- **Effect evidence:** metric hoặc quan sát tại đường dữ liệu cho thấy latency/loss/error/CPU/instance state thay đổi đúng phạm vi dự kiến.

Nếu chỉ có injection evidence mà không có effect evidence, kết quả không chứng minh được fault đã tác động. Nếu effect evidence vượt xa cấu hình, phải dừng và điều tra vì phạm vi hoặc cường độ có thể không được giới hạn như dự kiến.

## 5. Giới hạn số mục tiêu (targets)

### 5.1 Xác định mục tiêu cụ thể

Mục tiêu có thể là một instance, pod, node, availability zone, dependency, một phần request hoặc một nhóm người dùng thử nghiệm. Chọn mục tiêu theo giả thuyết:

- Muốn kiểm tra khả năng loại một instance lỗi khỏi load balancer: chỉ định một instance hoặc một tỷ lệ replica nhỏ.
- Muốn kiểm tra mất một zone: chọn một zone trong môi trường được thiết kế cho thử nghiệm đó và xác minh capacity còn lại.
- Muốn kiểm tra lỗi dependency theo request: chỉ tác động traffic từ service gọi đến dependency cụ thể.
- Muốn kiểm tra hành vi theo tenant: dùng tenant thử nghiệm hoặc traffic được gắn nhãn rõ ràng.

Selector nên dựa trên định danh ổn định và có thể kiểm tra, ví dụ namespace, label, service name, zone hoặc test tenant. Tránh selector quá rộng như “mọi pod có tên chứa api” nếu không thể chứng minh nó chỉ chọn đúng mục tiêu.

### 5.2 Số lượng tuyệt đối và tỷ lệ

Ghi cả số lượng và tỷ lệ khi có thể. “Tác động 25% replica” có thể tương ứng một instance ở hệ thống có bốn replica, nhưng là 25 instance ở hệ thống có một trăm replica. Hai trường hợp có blast radius và khả năng dự phòng rất khác nhau.

Ví dụ ma trận mục tiêu:

| Tổng replica trong cell thử nghiệm | Mục tiêu bị tác động | Tỷ lệ | Câu hỏi cần kiểm tra |
| ---: | ---: | ---: | --- |
| 4 | 1 | 25% | Hệ thống có chịu được một instance lỗi không? |
| 4 | 2 | 50% | Capacity còn lại có đủ và có vi phạm SLO không? Chỉ thực hiện nếu đã phê duyệt rõ. |
| 8 | 1 | 12,5% | Tác động đơn lẻ có được cô lập đúng không? |
| 8 | 2 | 25% | Cơ chế phân phối tải và dự phòng hoạt động ra sao? |

Tỷ lệ không thay thế việc kiểm tra vị trí mục tiêu. Hai replica cùng nằm trong một zone có thể làm mất toàn bộ zone nếu chọn nhầm. Khi kiểm tra failover, cần biết topology và failure domain, không chỉ đếm instance.

### 5.3 Blast radius và giới hạn đồng thời

Blast radius là phạm vi người dùng, dữ liệu hoặc thành phần có thể bị ảnh hưởng bởi thử nghiệm. Giới hạn số mục tiêu phải xét đến:

- Số replica khỏe còn lại và capacity dự phòng.
- Sự phân bố replica giữa zone/node và dependency dùng chung.
- Tỷ lệ traffic được định tuyến tới mục tiêu.
- Khả năng cách ly tenant, namespace hoặc cell thử nghiệm.
- Số lỗi đồng thời có thể xảy ra nếu một target không phục hồi.

Với thử nghiệm có nhiều target, nên giới hạn số mục tiêu bị tác động đồng thời (concurrency) và dùng batch nhỏ. Có thể chỉ chuyển sang batch tiếp theo sau khi batch trước đã được gỡ lỗi và hệ thống phục hồi. Không áp dụng fault lên toàn bộ target cùng lúc nếu giả thuyết chỉ yêu cầu kiểm tra một phần failure domain.

## 6. Ma trận kết hợp thời lượng, cường độ và số mục tiêu

Ba tham số phải được xem cùng nhau. Ví dụ sau minh họa cách mô tả một kế hoạch, không phải ngưỡng mặc định:

| Giai đoạn | Thời lượng giữ lỗi | Cường độ | Số mục tiêu | Mục đích |
| --- | ---: | --- | ---: | --- |
| A | 30 giây | Thêm 50 ms latency | 1 pod trong 6 replica | Xác minh selector và metric effect. |
| B | 60 giây | Thêm 150 ms latency | 1 pod trong 6 replica | Kiểm tra timeout budget và retry. |
| C | 90 giây | 2% request lỗi | 1 dependency route trong cell test | Kiểm tra fallback và circuit breaker. |
| D | 60 giây | Dừng một replica | 1 trong 6 replica | Kiểm tra failover và khả năng phân phối tải. |
| Recovery | Không còn fault | 0% fault | 0 mục tiêu | Đối chiếu backlog, dữ liệu và SLI sau gỡ lỗi. |

Không kết hợp nhiều loại fault ngay từ đầu nếu chưa hiểu tác động riêng của từng loại. Ví dụ, đồng thời tăng latency, packet loss và dừng replica có thể làm lỗi tăng mạnh nhưng khó xác định cơ chế nào gây ra kết quả. Sau khi kiểm tra riêng từng fault, mới xây dựng kịch bản kết hợp nếu đó là tình huống thực tế cần xác minh.

## 7. Quy trình thực hiện có kiểm soát

### 7.1 Trước khi áp dụng fault

1. Xác nhận giả thuyết, luồng nghiệp vụ, bất biến và SLI/SLO liên quan.
2. Xác nhận môi trường, target selector, số target và failure domain.
3. Kiểm tra baseline: health, latency, error rate, traffic, queue, tài nguyên và trạng thái dữ liệu.
4. Xác định duration, intensity, ramp, concurrency và TTL.
5. Xác nhận ngưỡng dừng, người chịu trách nhiệm và cách rollback.
6. Kiểm tra cơ chế cleanup có thể chạy độc lập và lặp lại an toàn.

### 7.2 Trong khi áp dụng fault

- Ghi thời điểm gửi lệnh, thời điểm controller xác nhận và thời điểm effect được quan sát.
- Kiểm tra selector thực tế chỉ khớp số target đã dự kiến.
- Theo dõi cường độ thực tế bằng metric hoặc probe độc lập.
- Giữ fault trong đúng cửa sổ đã định; không tự kéo dài khi chưa đánh giá lại.
- Theo dõi SLI, queue, retry, resource, trạng thái instance và bất biến nghiệp vụ.
- Dừng ngay khi chạm điều kiện stop hoặc phạm vi thực tế vượt kế hoạch.

### 7.3 Gỡ fault và xác minh phục hồi

1. Gửi lệnh remove hoặc để TTL thu hồi theo thiết kế.
2. Xác nhận controller không còn trạng thái active và target không còn chịu cấu hình lỗi.
3. Kiểm tra effect metric trở về baseline hoặc trạng thái bình thường theo thời gian dự kiến.
4. Xác minh request mới không còn chịu fault; kiểm tra cả đường dữ liệu thay vì chỉ dựa vào trạng thái controller.
5. Theo dõi backlog, retry và giao dịch chưa hoàn tất cho đến khi được xử lý hoặc đối soát.
6. Kiểm tra dữ liệu thiếu/trùng và các bất biến nghiệp vụ.
7. Ghi thời gian phục hồi thực tế và so sánh với RTO/SLO liên quan.

Trạng thái controller báo “removed” chưa đủ chứng minh lỗi đã được gỡ. Có thể còn rule ở node khác, traffic cũ đang tồn tại hoặc connection đã bị làm chậm vẫn chưa kết thúc. Cần xác minh ở cả control plane và data plane.

## 8. Điều kiện dừng và cơ chế an toàn

Điều kiện dừng phải được định nghĩa trước khi bắt đầu. Một số nhóm ngưỡng thường dùng:

| Nhóm | Ví dụ điều kiện dừng |
| --- | --- |
| SLI/SLO | Error rate, p99 hoặc tỷ lệ giao dịch đúng vượt giới hạn đã phê duyệt. |
| Capacity | CPU, memory, connection pool hoặc disk tiến sát ngưỡng an toàn. |
| Queue | Queue depth, oldest message age hoặc consumer lag tăng vượt giới hạn. |
| Phạm vi | Số target thực tế vượt selector hoặc blast radius dự kiến. |
| Dữ liệu | Phát hiện bản ghi mất, trùng, trạng thái thanh toán sai hoặc bất biến bị phá vỡ. |
| Điều khiển | Controller mất heartbeat, không xác nhận trạng thái hoặc cleanup không hoạt động. |

Một kế hoạch tốt có cả điều kiện tự động và người chịu trách nhiệm. Nếu controller không thể xác minh trạng thái fault, nên dừng thử nghiệm và gỡ cấu hình theo quy trình dự phòng. Không tiếp tục tăng cường độ khi mất khả năng quan sát.

Các biện pháp an toàn nên có:

- **TTL bắt buộc:** mọi fault có thời hạn tự hết hiệu lực.
- **Target allowlist:** chỉ chọn mục tiêu thuộc môi trường hoặc cell đã cho phép.
- **Giới hạn concurrency:** hạn chế số fault hoặc target bị tác động đồng thời.
- **Kill switch:** có đường dừng thử nghiệm và remove fault rõ ràng.
- **Cleanup idempotent:** gọi remove nhiều lần vẫn đưa hệ thống về trạng thái không có fault.
- **Controller độc lập:** việc gỡ fault không phụ thuộc hoàn toàn vào tiến trình hoặc dependency đang bị thử nghiệm làm lỗi.
- **Audit trail:** ghi người khởi tạo, cấu hình, thời điểm, target và thao tác thay đổi trạng thái.

## 9. Ví dụ: kiểm tra timeout của dependency tồn kho

Giả sử checkout gọi `inventory-api` để giữ hàng. Giả thuyết là khi dependency chậm, checkout phải trả kết quả trong timeout budget, không giữ worker vô hạn và không tạo đơn trùng khi client retry.

Một kế hoạch thử nghiệm trong cell staging có thể như sau:

```yaml
experiment:
  id: REL-FAULT-021
  hypothesis: "Checkout handles slow inventory responses without duplicate orders"
  environment: staging
  target:
    service: inventory-api
    selector:
      namespace: reliability-test
      label: "experiment=REL-FAULT-021"
    max_targets: 1
  fault:
    type: latency
    added_latency_ms: 150
    jitter_ms: 20
    duration_seconds: 90
    ttl_seconds: 120
  stop_conditions:
    business_error_rate: "approved SLO threshold"
    queue_age: "approved service limit"
    target_count_exceeded: true
```

Các giá trị chỉ là ví dụ minh họa. Trước khi chạy thực tế, phải xác định timeout budget, SLO và ngưỡng queue của dịch vụ; không sao chép các giá trị này thành mặc định cho môi trường khác.

**Bằng chứng cần thu thập:**

- Controller xác nhận đúng một target được chọn và fault active.
- Metric tại đường gọi cho thấy độ trễ inventory tăng gần với mức đã cấu hình; ghi nhận sai khác và phân bố thực tế.
- Checkout không vượt timeout budget, worker pool không cạn và retry bị giới hạn.
- Gửi lại cùng idempotency key không tạo đơn hoặc giữ hàng trùng.
- Sau 90 giây hoặc khi TTL hết hạn, fault không còn active và latency dependency trở lại mức bình thường.
- Backlog hoặc request đang chờ được xử lý; đơn hàng, tồn kho và sự kiện được đối soát.

Nếu controller xác nhận đã gỡ nhưng metric vẫn cho thấy latency cao, không đánh dấu thử nghiệm thành công. Cần kiểm tra rule còn sót, dependency thật sự đang chậm, network path và các request đã phát sinh trước khi gỡ.

## 10. Ghi nhận kết quả và phân loại pass/fail

Một báo cáo fault injection nên ghi tối thiểu:

| Trường | Nội dung |
| --- | --- |
| Experiment ID | Mã định danh duy nhất của lần chạy. |
| Hypothesis | Hành vi reliability cần xác minh. |
| Target plan/actual | Selector, số target dự kiến và số target thực tế. |
| Duration plan/actual | Thời gian dự kiến và mốc bắt đầu/kết thúc effect thực tế. |
| Intensity plan/actual | Tham số cấu hình và mức tác động quan sát được. |
| Stop condition | Điều kiện dừng đã cấu hình và có được kích hoạt hay không. |
| Recovery | Thời điểm remove, xác nhận effect hết và thời gian phục hồi. |
| Evidence | Metric, log, trace, event, controller record và kết quả đối soát. |
| Result | Pass, fail hoặc inconclusive, kèm lý do và giới hạn của phép đo. |

Phân loại kết quả:

- **Pass:** fault được áp dụng đúng phạm vi, duy trì đúng kế hoạch, hệ thống giữ hành vi đã cam kết và phục hồi đúng giới hạn.
- **Fail:** fault được áp dụng đúng nhưng hệ thống vi phạm SLO, bất biến hoặc thời gian phục hồi đã cam kết.
- **Inconclusive:** không chứng minh được fault thực sự tác động, selector sai, generator/controller mất khả năng quan sát hoặc dữ liệu không đủ để xác định kết quả.

Không được gọi một thử nghiệm là pass chỉ vì lệnh tiêm lỗi trả về thành công. Cần có bằng chứng về effect, hành vi hệ thống và trạng thái sau cleanup.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi tên fault mà không ghi duration/intensity/targets | Không thể tái hiện hoặc so sánh kết quả. | Ghi đủ ba giới hạn cùng đơn vị và selector. |
| Giữ lỗi quá lâu | Có thể làm cạn tài nguyên và tạo sự cố ngoài giả thuyết. | Dùng timebox, TTL và điều kiện dừng. |
| Cường độ cấu hình không được xác minh | Có thể kết luận sai rằng hệ thống đã chịu được fault. | Đo effect độc lập tại data plane. |
| Selector khớp quá nhiều mục tiêu | Blast radius lớn hơn dự kiến. | Allowlist, giới hạn max targets và kiểm tra số lượng trước apply. |
| Tăng nhiều tham số cùng lúc | Không xác định được nguyên nhân của kết quả. | Tăng từng nấc, cô lập từng loại fault trước khi kết hợp. |
| Không kiểm tra cleanup | Fault có thể tồn tại sau khi bài test kết thúc. | TTL, cleanup idempotent và xác minh effect đã hết. |
| Chỉ nhìn trạng thái controller | Control plane có thể báo remove trong khi data plane vẫn bị ảnh hưởng. | Kiểm tra metric, probe và request thực tế sau gỡ. |
| Bỏ qua giai đoạn recovery | Không phát hiện backlog, retry hoặc sai lệch dữ liệu còn tồn tại. | Theo dõi đến khi SLI và bất biến trở lại trạng thái hợp lệ. |

## 12. Checklist trước khi chạy

- [ ] Giả thuyết, luồng nghiệp vụ, bất biến và SLI/SLO đã được xác định.
- [ ] Duration có baseline, apply/ramp, hold, remove và recovery rõ ràng.
- [ ] Intensity có đơn vị, chiều tác động và mức tăng theo nấc.
- [ ] Số target, selector, failure domain và giới hạn đồng thời được xác minh.
- [ ] Có TTL hoặc cơ chế tự gỡ khi controller/người vận hành mất kết nối.
- [ ] Có kill switch, stop conditions và cleanup idempotent.
- [ ] Baseline và bằng chứng injection/effect được thu thập riêng.
- [ ] Trong khi chạy, phạm vi và cường độ thực tế không vượt kế hoạch.
- [ ] Sau khi gỡ, data plane được xác minh hết fault và hệ thống đã phục hồi.
- [ ] Backlog, dữ liệu, sự kiện và các bất biến nghiệp vụ đã được đối soát.
- [ ] Báo cáo phân loại pass/fail/inconclusive và lưu đầy đủ tham số thực tế.

## Kết luận

Fault injection cần được giới hạn bằng thời lượng, cường độ và số mục tiêu để thử nghiệm tạo ra bằng chứng có thể kiểm chứng mà vẫn giữ blast radius trong phạm vi đã định. Hãy bắt đầu từ giả thuyết và SLO, tăng tác động theo từng nấc, đo effect thực tế, đặt TTL và điều kiện dừng, rồi xác minh cleanup cùng phục hồi dữ liệu. Một lần chạy chỉ có giá trị khi biết chính xác lỗi đã tác động ở đâu, mạnh đến mức nào, trong bao lâu và hệ thống đã trở lại trạng thái hợp lệ ra sao.
