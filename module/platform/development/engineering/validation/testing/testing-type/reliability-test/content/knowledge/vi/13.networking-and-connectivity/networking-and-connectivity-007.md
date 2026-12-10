# Kiểm tra hành vi khi mạng chập chờn rồi ổn định trở lại

Một dịch vụ có thể hoạt động bình thường khi mạng ổn định nhưng gặp nhiều vấn đề khi kết nối lúc có lúc mất: request timeout, kết nối bị reset, độ trễ dao động, message được gửi lại hoặc phiên làm việc bị đứt. Khi mạng trở lại bình thường, hệ thống cũng chưa chắc phục hồi ngay. Connection pool có thể còn giữ socket hỏng, retry tiếp tục dồn tải, queue còn backlog và một số thao tác chưa rõ kết quả.

Kiểm thử độ tin cậy cần quan sát toàn bộ diễn biến: mạng bắt đầu suy giảm, chập chờn trong một khoảng thời gian, ổn định trở lại và ứng dụng phục hồi. Bài học này tập trung vào cách kiểm tra hành vi đó trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, kết nối fault injection với SLI/SLO, workload liên tục, tính đúng đắn dữ liệu và bằng chứng phục hồi theo RTO/RPO.

## 1. Mạng chập chờn là một failure pattern

Mạng chập chờn (intermittent network degradation) là tình trạng chất lượng kết nối thay đổi không ổn định trong một khoảng thời gian. Request có thể thành công ở lần này, timeout ở lần kế tiếp, rồi thành công trở lại dù ứng dụng không thay đổi.

Các biểu hiện thường gặp:

- **Packet loss:** một phần gói tin bị mất, khiến truyền lại hoặc request timeout.
- **Latency tăng và jitter:** thời gian truyền tăng hoặc dao động mạnh; request cùng loại có thời gian hoàn tất rất khác nhau.
- **Connection reset/refused:** kết nối hiện tại bị đóng hoặc kết nối mới bị từ chối.
- **Bandwidth bị giới hạn:** dữ liệu truyền chậm, đặc biệt với payload lớn hoặc nhiều kết nối đồng thời.
- **Network partition ngắn:** hai thành phần tạm thời không thể liên lạc, dù mỗi bên vẫn hoạt động.
- **DNS lookup chậm hoặc lỗi:** client không phân giải được endpoint hoặc nhận kết quả không dùng được.
- **Kết nối một chiều hoặc không đối xứng:** một chiều truyền hoạt động nhưng phản hồi không quay lại đúng cách.
- **Chuyển tuyến hoặc thay đổi đường mạng:** route thay đổi làm một số kết nối cũ không còn hợp lệ.

Các kiểu lỗi có thể xuất hiện riêng lẻ hoặc kết hợp. Ví dụ, packet loss làm latency tăng; client timeout rồi retry; retry làm số kết nối tăng và tạo áp lực lên service vốn vẫn đang hoạt động. Vì vậy, bài test cần xác định chính xác fault nào được tiêm và kiểm tra cả tác động trực tiếp lẫn hiệu ứng dây chuyền.

## 2. Phân biệt mạng đã ổn định với ứng dụng đã phục hồi

Khi network fault injector dừng, điều đó chỉ cho biết điều kiện gây lỗi đã được loại bỏ. Ứng dụng có thể vẫn ở trạng thái suy giảm:

- Socket trong connection pool đã stale hoặc bị peer đóng nhưng client chưa nhận biết.
- Request đang chờ vẫn giữ worker hoặc connection đến khi hết deadline.
- Retry queue hoặc message broker còn backlog.
- Circuit breaker vẫn Open hoặc đang Half-open thăm dò.
- DNS cache hoặc service discovery chưa cập nhật endpoint mới.
- Client reconnect đồng loạt tạo connection storm.
- Replica hoặc consumer chưa bắt kịp dữ liệu đã phát sinh trong thời gian gián đoạn.
- Request bị timeout ở client nhưng thao tác phía server đã commit, khiến kết quả nghiệp vụ chưa rõ.

Do đó, cần tách ba mốc:

1. **Network restored:** độ trễ, packet loss, route hoặc khả năng kết nối trở lại trong giới hạn đã định.
2. **Service restored:** các hành trình người dùng và SLI/SLO trở lại ngưỡng; connection pool, breaker và dependency hoạt động bình thường.
3. **Data recovered:** message tồn được xử lý, replica hội tụ, các thao tác đã xác nhận được đối soát và invariant dữ liệu được giữ.

Không kết luận phục hồi chỉ dựa vào ping thành công hoặc health check của một node. Phải xác minh request đầu-cuối và dữ liệu sau khi mạng ổn định.

## 3. Mô hình một thí nghiệm mạng chập chờn

Một kịch bản đại diện nên có các pha rõ ràng, đồng thời giữ workload theo mô hình đã chọn để quan sát ảnh hưởng và khả năng phục hồi dưới tải.

```mermaid
flowchart LR
    A[Baseline\nMạng ổn định] --> B[Degradation\nTạo latency/loss/reset]
    B --> C[Intermittent\nFault bật tắt theo nhịp]
    C --> D[Network restored\nLoại bỏ fault]
    D --> E[Application recovery\nReconnect, drain queue]
    E --> F[Verify\nSLI/SLO và dữ liệu đạt]
```

| Pha | Điều kiện mạng | Workload | Bằng chứng cần thu |
|---|---|---|---|
| Baseline | Bình thường, không có fault chủ động | Tải đại diện chạy ổn định | Latency, error rate, throughput, connection, queue và dữ liệu nền |
| Degradation | Tạo latency, jitter, loss hoặc reset theo kế hoạch | Tiếp tục cùng mô hình tải | Fault thực tế, timeout, retry, trace và phạm vi ảnh hưởng |
| Intermittent | Fault được bật/tắt hoặc thay đổi cường độ theo chu kỳ đã định | Tiếp tục cùng tải | Số lần mất kết nối, thời gian mỗi đợt, trạng thái reconnect và dao động SLI |
| Network restored | Loại bỏ fault, đường mạng trở lại giới hạn bình thường | Tiếp tục cùng tải | Network metrics và kết quả kết nối mới |
| Application recovery | Ứng dụng làm mới kết nối, xử lý request tồn và backlog | Tiếp tục cùng tải | Connection pool, breaker, queue drain, throughput và SLI |
| Verify | Không còn fault; trạng thái cần ổn định | Giữ tải trong cửa sổ xác nhận | SLI/SLO duy trì, dữ liệu đối soát, RTO/RPO và không tái phát |

Với lỗi chập chờn, pha Intermittent đặc biệt quan trọng. Một lần ngắt kết nối duy nhất không mô phỏng được tình trạng kết nối liên tục mất rồi có lại, vốn có thể kích hoạt nhiều chu kỳ reconnect và retry.

## 4. Xác định biến mạng cần tiêm

Fault injection cần nêu tham số cụ thể thay vì chỉ ghi “mạng không ổn định”. Các biến thường dùng:

| Biến | Cách mô tả | Ảnh hưởng cần quan sát |
|---|---|---|
| Latency | Độ trễ bổ sung theo chiều request, response hoặc cả hai | End-to-end latency, timeout và deadline |
| Jitter | Mức dao động quanh độ trễ mục tiêu | p95/p99, timeout ngẫu nhiên và retry |
| Packet loss | Tỷ lệ gói bị mất trong cửa sổ | Retransmission, throughput và connection reset |
| Bandwidth limit | Giới hạn tốc độ truyền | Thời gian truyền payload, queue và saturation |
| Connection reset | Đóng một tỷ lệ kết nối hoặc reset tại điểm được chọn | Reconnect, stale pool, lỗi lần đầu và kết quả retry |
| Interruption window | Mất kết nối trong một khoảng thời gian, sau đó khôi phục | Timeout, pending request, failover và recovery |
| Fault cadence | Chu kỳ bật/tắt, thời gian bật và thời gian nghỉ | Reconnect storm, breaker oscillation và trạng thái client |
| Direction/scope | Chiều truyền, subnet, node, service hoặc luồng được tác động | Blast radius và tính không đối xứng của lỗi |

Ví dụ một fault model có thể là: “Thêm 250 ms latency và 2% packet loss theo chiều từ checkout đến inventory trong các đợt 20 giây, nghỉ 40 giây, lặp lại 5 lần; các luồng checkout khác tiếp tục chạy”. Các con số chỉ minh họa cấu trúc mô tả; ngưỡng thực tế phải dựa trên network profile và SLO của hệ thống.

Nên thay đổi từng biến trong lượt đầu để hiểu tác động. Sau đó mới kết hợp latency, loss và reset nếu cần kiểm tra tương tác. Ghi rõ công cụ, vị trí tiêm lỗi, interface/route, hướng traffic, thời điểm bắt đầu/kết thúc và kết quả xác minh từ phía hệ thống.

## 5. Timeout, deadline và retry khi kết nối chập chờn

Timeout giới hạn thời gian một thao tác chờ phản hồi. Deadline là thời điểm cuối cùng mà toàn bộ hành trình còn được phép hoàn tất. Nếu mỗi service tự đặt timeout độc lập mà không truyền deadline, các hop phía sau có thể tiếp tục xử lý dù client đã bỏ cuộc.

Trong điều kiện mạng chập chờn, cần kiểm tra:

- Timeout kết nối (connect timeout) và timeout đọc/ghi có phù hợp với loại thao tác không?
- Deadline có được truyền qua các service và giảm theo thời gian đã tiêu thụ không?
- Retry có giới hạn số lần và tổng thời gian, dùng backoff cùng jitter không?
- Retry chỉ áp dụng cho lỗi có thể thử lại và thao tác an toàn không?
- Khi kết quả request không rõ ràng, client có truy vấn trạng thái hoặc dùng idempotency key trước khi gửi lại không?
- Nhiều client có đồng loạt reconnect/retry khi mạng phục hồi không?

Retry có thể giúp vượt qua lỗi ngắn, nhưng retry không giới hạn làm tăng tải trong thời điểm mạng hoặc service đang suy giảm. Với thao tác ghi, timeout không chứng minh server chưa commit. Nếu client gửi lại một thao tác tạo đơn sau khi response bị mất, hệ thống cần idempotency hoặc cơ chế xác minh để tránh tạo đơn trùng.

Nên đo cả lần thử đầu và kết quả cuối. Chỉ ghi nhận lần retry cuối thành công sẽ che đi số lần lỗi, độ trễ người dùng thực sự chờ và lượng tải bổ sung do retry tạo ra.

## 6. Connection lifecycle và reconnect

Mạng chập chờn thường làm lộ lỗi trong quản lý vòng đời kết nối. Một socket có thể bị đóng ở phía server hoặc thiết bị mạng nhưng client chưa phát hiện ngay. Connection pool vẫn cấp socket đó cho request tiếp theo; request chỉ thất bại khi gửi hoặc đọc dữ liệu.

Các hành vi cần kiểm tra:

- Client phát hiện kết nối hỏng và loại bỏ socket stale khỏi pool.
- Kết nối mới được tạo theo giới hạn concurrency, không reconnect đồng loạt không kiểm soát.
- Keepalive, health check hoặc validation-on-borrow phù hợp với môi trường mạng.
- DNS/service discovery refresh khi endpoint thay đổi, nhưng không tạo lookup storm.
- TLS handshake và xác thực được thực hiện lại đúng khi tạo kết nối mới.
- Connection pool có giới hạn và phục hồi về kích thước bình thường sau fault.
- Client đóng tài nguyên cũ, không rò rỉ socket, thread hoặc file descriptor qua nhiều chu kỳ.

Không nên giả định một kết nối TCP đang tồn tại đồng nghĩa ứng dụng có thể trao đổi dữ liệu. Health check cần kiểm tra đúng cấp độ cần thiết; một TCP connect thành công chưa chắc chứng minh database query hoặc request nghiệp vụ hoàn tất.

## 7. Circuit breaker và trạng thái khi mạng dao động

Circuit breaker giúp ngăn request tiếp tục gọi một dependency đang lỗi. Tuy nhiên, khi mạng chập chờn, breaker có thể chuyển qua lại giữa Closed, Open và Half-open nếu ngưỡng hoặc thời gian thăm dò không phù hợp.

- **Closed:** request được phép đi qua; breaker theo dõi lỗi và latency.
- **Open:** lời gọi bị chặn hoặc chuyển sang fallback trong một khoảng thời gian.
- **Half-open:** một số request thăm dò được cho phép để xác định dependency đã ổn định chưa.

Trong test, quan sát số lần đổi trạng thái, số probe, tỷ lệ probe thành công, thời gian từ network restored đến breaker Closed và tác động lên người dùng. Nếu breaker đóng ngay sau một response thành công rồi mở lại ở đợt loss tiếp theo, hệ thống có thể dao động và tạo tải thất thường.

Ngưỡng cần cân bằng giữa phát hiện nhanh và tránh false positive. Cửa sổ đánh giá, số request tối thiểu, thời gian Open và số probe Half-open cần phù hợp với lưu lượng. Fallback cũng phải giữ invariant; không được trả thành công giả cho một thao tác ghi chưa rõ kết quả.

## 8. Giữ workload liên tục và đo tải thực tế

Trong bài test này, workload nên tiếp tục qua baseline, các đợt mạng chập chờn và recovery nếu mục tiêu là đánh giá hành vi dưới tải. Nếu dừng tải khi mạng lỗi rồi bật lại sau khi mạng ổn định, nhóm sẽ bỏ lỡ reconnect storm, backlog và khả năng phục vụ request mới trong khi xử lý request tồn.

Ghi ít nhất:

- Offered arrival rate hoặc concurrency mục tiêu.
- Số request thực sự được gửi và độ trễ tại load generator.
- Achieved throughput và tỷ lệ thao tác hoàn tất đúng.
- Workload mix, payload, tenant distribution và dữ liệu dùng trong từng pha.
- Retry traffic, connection attempts và số request đang chờ.
- Queue depth và tốc độ drain sau khi mạng phục hồi.

Với open-loop, arrival rate được giữ độc lập với response time nếu generator đủ năng lực. Với closed-loop, throughput có thể tự giảm khi response chậm vì virtual user đang chờ. Cần chọn mô hình theo hành vi cần mô phỏng và ghi rõ cách diễn giải. Nếu generator không đạt lịch gửi, kết quả về khả năng chịu tải có thể không đủ bằng chứng.

Không chỉ nhìn throughput. Nếu request đến nhanh hơn khả năng hoàn tất, backlog sẽ tăng. Sau khi mạng ổn định, hệ thống phải có capacity đủ lớn để xử lý backlog và request mới. Nếu completion rate chỉ bằng arrival rate, backlog cũ không tự giảm.

## 9. SLI/SLO và tín hiệu cần theo dõi

Chọn chỉ số theo hành trình và failure mode, phân biệt chất lượng mạng với chất lượng dịch vụ.

| Nhóm | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Network | RTT, packet loss, retransmission, jitter, connection reset, DNS latency | Fault có thực sự xảy ra và đã kết thúc chưa? |
| Service | Request rate, error rate, timeout, p95/p99, success rate theo journey | Người dùng chịu ảnh hưởng đến mức nào? |
| Client | Connect/read timeout, retry count, reconnect rate, pool size, stale connection | Client phản ứng đúng và có giới hạn không? |
| Dependency | Latency, availability, breaker state, connection count | Lỗi có lan sang dependency hoặc bị cô lập không? |
| Capacity | CPU, memory, worker, connection pool, queue depth, achieved throughput | Hệ thống có bị cạn tài nguyên hoặc backlog không? |
| Data | Duplicate, missing write, event lag, freshness, reconciliation mismatch | Request timeout có làm trạng thái nghiệp vụ không rõ hoặc sai không? |
| Recovery | Network restore, service restore, queue drain, data recovery time | Các lớp đã phục hồi trong mục tiêu nào? |

SLI cần định nghĩa tử số/mẫu số, timeout được tính thế nào, cửa sổ đo và phạm vi phân nhóm. Nên xem riêng tenant, region, endpoint và dependency quan trọng để lỗi ở một nhóm nhỏ không bị số liệu tổng che lấp.

Một request có thể thất bại ở tầng network nhưng được retry thành công ở tầng nghiệp vụ. Cần báo cáo cả lỗi lần đầu, kết quả cuối và end-to-end latency; SLO người dùng thường phản ánh kết quả cuối cùng, còn số lần retry giúp giải thích chi phí và rủi ro nội bộ.

## 10. Kiểm tra tính đúng đắn dữ liệu khi response bị mất

Một tình huống nguy hiểm xảy ra khi server đã xử lý request nhưng response bị mất trên đường mạng. Client thấy timeout và không biết thao tác đã commit hay chưa. Nếu gửi lại mà không có cơ chế idempotency, thao tác có thể được thực hiện hai lần.

Kịch bản cần xác minh:

- Mỗi thao tác ghi có khóa idempotency hoặc định danh nghiệp vụ ổn định.
- Retry cùng một khóa không tạo thêm đơn, thanh toán, reservation hoặc event có tác dụng lặp.
- Client có thể truy vấn trạng thái giao dịch khi kết quả lần đầu không rõ.
- Ghi đã ACK còn tồn tại sau khi mạng hoặc node phục hồi.
- Event được publish/consume theo semantics đã thiết kế; message redelivery không gây tác dụng phụ trùng.
- Read-after-write và freshness tuân thủ hợp đồng sau khi kết nối trở lại.

Đối soát nên dùng nguồn dữ liệu chuẩn và khóa như `request_id`, `transaction_id`, `idempotency_key` hoặc `event_id`. Chỉ đếm tổng số bản ghi có thể bỏ sót trường hợp một bản ghi mất và một bản ghi trùng bù cho nhau.

## 11. Xác định thời điểm phục hồi và RTO/RPO

Trong kịch bản mạng chập chờn, nên ghi riêng các mốc:

1. `fault_started`: bắt đầu áp dụng latency/loss/reset.
2. `first_impact`: request hoặc SLI đầu tiên bị ảnh hưởng.
3. `intermittent_window_ended`: kết thúc đợt fault cuối cùng.
4. `network_restored`: network metrics trở lại giới hạn.
5. `service_restored`: hành trình và SLI/SLO đạt ngưỡng ổn định.
6. `backlog_drained`: queue và công việc tồn được xử lý theo chính sách.
7. `data_reconciled`: đối soát dữ liệu hoàn tất, invariant được xác nhận.

**RTO (Recovery Time Objective)** cần gắn với mốc dịch vụ được xem là phục hồi theo hợp đồng, không chỉ với `network_restored`. Nếu SLI chỉ trở lại sau khi reconnect và queue drain, các bước đó phải nằm trong phép đo RTO theo định nghĩa đã thống nhất.

**RPO (Recovery Point Objective)** được xác minh bằng dữ liệu đã xác nhận trước sự cố so với điểm dữ liệu nhất quán sau phục hồi. Với mạng gián đoạn, rủi ro thường nằm ở thao tác chưa rõ kết quả, event chưa được xác nhận hoặc dữ liệu ghi ở một phía nhưng chưa đồng bộ sang phía khác.

Nếu dịch vụ hoạt động lại nhưng còn message tồn, báo cáo riêng service restoration và data recovery. Không gộp hai mốc nếu hợp đồng yêu cầu chứng minh cả hai.

## 12. Thiết kế tiêu chí PASS, FAIL và INCONCLUSIVE

- **PASS:** fault được xác minh; workload đạt mục tiêu; các SLI/SLO và invariant bắt buộc được giữ; sau khi mạng ổn định, ứng dụng phục hồi trong mục tiêu; queue và dữ liệu được đối soát.
- **FAIL:** fault được tiêm đúng và có vi phạm đã xác minh, ví dụ blast radius vượt giới hạn, retry storm, giao dịch trùng/mất, p99 không trở lại SLO hoặc RTO/RPO không đạt.
- **INCONCLUSIVE:** injector không tạo được profile mạng đã định, load generator không đạt tải, telemetry quan trọng bị thiếu hoặc không có nguồn chuẩn để đối soát; không có vi phạm bắt buộc khác đã được xác minh.

Nếu một giao dịch đã ACK bị mất và có bằng chứng độc lập, kết quả là FAIL ngay cả khi network metrics hoặc một phần trace bị thiếu. Nếu không thể xác định fault đã xảy ra vì injector và telemetry đều không cung cấp bằng chứng, không được kết luận PASS chỉ vì người dùng không báo lỗi.

## 13. Điều kiện dừng và giới hạn blast radius

Trước khi chạy, giới hạn fault ở môi trường, node, route, tenant hoặc luồng đã chọn. Xác định kill switch và điều kiện dừng, chẳng hạn:

- Lỗi lan ra ngoài phạm vi test hoặc ảnh hưởng traffic không thuộc thử nghiệm.
- Error rate, latency, queue, CPU, memory hoặc connection vượt ngưỡng an toàn.
- Phát hiện mất dữ liệu, giao dịch trùng, split-brain hoặc vi phạm cách ly tenant.
- Fault injector tác động sai interface, route hoặc dependency.
- Load generator hoặc telemetry pipeline không còn đáng tin cậy.
- Network không phục hồi theo giới hạn thử nghiệm hoặc có nguy cơ ảnh hưởng hệ thống dùng chung.

Khi dừng, loại bỏ fault theo quy trình, xác nhận network trở lại bình thường, rồi kiểm tra service và dữ liệu trước khi giải phóng môi trường. Lưu lại thời điểm dừng và lý do. Một lượt dừng vì an toàn không tự động chứng minh recovery đã đạt.

## 14. Ví dụ thực hành: checkout qua nhiều đợt packet loss

Giả sử checkout gọi inventory và payment qua mạng nội bộ. Nhóm muốn xác minh rằng một số đợt packet loss ngắn không làm retry vượt giới hạn, không tạo giao dịch trùng và hệ thống trở lại bình thường khi mạng ổn định.

**Chuẩn bị:** tạo dữ liệu test riêng, chọn một nhóm request checkout và một nhóm request đọc không phụ thuộc payment. Đặt arrival rate và workload mix cố định. Lưu danh sách transaction ID cùng idempotency key để đối soát.

**Baseline:** chạy workload khi mạng ổn định; ghi p50/p95/p99, error rate, connection pool, retry, throughput và trạng thái dữ liệu.

**Intermittent fault:** áp dụng packet loss và latency theo các đợt bật/tắt đã định. Tiếp tục workload xuyên suốt. Xác minh từ network metric và trace rằng fault thực sự tác động; theo dõi reconnect, retry, timeout, breaker và các hành trình độc lập.

**Network recovery:** loại bỏ fault nhưng tiếp tục cùng workload. Quan sát client loại bỏ socket stale, connection pool tạo kết nối mới có giới hạn, breaker chuyển trạng thái hợp lý và request mới hoàn tất trong ngưỡng.

**Data verification:** đối chiếu transaction ID và idempotency key. Xác minh không có payment/checkout trùng, các ghi đã ACK tồn tại, event được xử lý hết và queue trở về giới hạn.

**Kết luận:** PASS khi fault được xác minh, SLI/SLO và invariant đạt, service/data phục hồi theo mục tiêu. FAIL nếu retry storm, blast radius quá lớn, dữ liệu sai hoặc recovery vượt ngưỡng. INCONCLUSIVE nếu profile fault hoặc workload không đạt và không có bằng chứng đủ để kết luận.

## 15. Mẫu kịch bản kiểm thử mạng chập chờn

Mẫu dưới đây giúp mô tả fault, workload, pha phục hồi và bằng chứng. Thay placeholder bằng giá trị được chủ dịch vụ phê duyệt.

```yaml
network_reliability_experiment:
  experiment_id: checkout-intermittent-network-01
  journey: checkout
  scope:
    environment: isolated-reliability-test
    source: checkout-service
    destination: inventory-service
  workload:
    model: open_loop
    arrival_rate: approved_rate
    mix: approved_workload_mix
    continue_during_fault: true
    continue_during_recovery: true
  network_fault:
    type:
      - latency
      - packet_loss
      - connection_reset
    profile: approved_intermittent_schedule
    direction: request_and_response_as_defined
    duration: approved_window
    fault_id: network-fault-01
  expected_behavior:
    - bounded_retry_and_reconnect
    - deadline_is_respected
    - no_duplicate_business_operation
    - unrelated_journeys_remain_within_slo
  measurements:
    - network_rtt_and_packet_loss
    - connection_reset_and_reconnect_rate
    - first_attempt_and_final_error_rate
    - end_to_end_p99
    - connection_pool_and_queue_depth
    - transaction_reconciliation
  recovery:
    network_restore_target: approved_target
    service_rto: approved_rto
    data_rpo: approved_rpo
    verify_stability_window: approved_window
  stop_conditions:
    - out_of_scope_impact
    - data_integrity_violation
    - safety_threshold_exceeded
```

## 16. Những sai lầm thường gặp

- **Chỉ kiểm tra một lần mất mạng.** Bỏ sót lỗi do nhiều chu kỳ mất/kết nối lại và trạng thái client dao động.
- **Coi ping thành công là phục hồi.** Cần kiểm tra request đầu-cuối, dependency, queue và dữ liệu.
- **Dừng workload trong pha fault hoặc recovery.** Không thấy được retry storm, backlog và capacity phục hồi dưới tải.
- **Retry mọi lỗi không giới hạn.** Có thể khuếch đại tải và tạo reconnect storm.
- **Không phân biệt lỗi lần đầu và kết quả cuối.** Retry thành công che latency và số lần thất bại.
- **Không kiểm tra stale connection.** Network đã ổn định nhưng pool vẫn cấp socket hỏng.
- **Không dùng idempotency cho thao tác ghi.** Response mất có thể dẫn đến thao tác trùng khi client gửi lại.
- **Chỉ đo network metrics.** Mạng tốt trở lại không chứng minh SLI/SLO dịch vụ đã phục hồi.
- **Không đối soát dữ liệu và backlog.** Có thể còn event tồn, ghi mất hoặc replica chưa hội tụ.
- **Không có điều kiện dừng.** Fault có thể lan ngoài phạm vi thử nghiệm.

Kiểm tra hành vi khi mạng chập chờn rồi ổn định trở lại cần bao phủ cả đường đi từ fault đến recovery. Khi fault được mô tả định lượng, workload được duy trì, retry và reconnect có giới hạn, SLI/SLO được đo xuyên suốt và dữ liệu được đối soát, nhóm có thể chứng minh hệ thống chịu được kết nối không ổn định, phục hồi đúng sau khi mạng tốt lên và giữ được trạng thái nghiệp vụ theo mục tiêu RTO/RPO.
