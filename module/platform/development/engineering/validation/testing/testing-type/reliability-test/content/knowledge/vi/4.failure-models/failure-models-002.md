# Lỗi tạm thời, kéo dài, gián đoạn và lặp theo chu kỳ

Khi kiểm thử độ tin cậy, không chỉ cần biết thành phần nào bị lỗi mà còn phải hiểu lỗi tồn tại trong bao lâu và xuất hiện theo nhịp nào. Một dependency có thể mất kết nối trong vài giây rồi tự phục hồi, ngừng hoạt động liên tục cho đến khi được sửa, lúc khỏe lúc lỗi không theo quy luật, hoặc chỉ suy giảm vào một thời điểm lặp lại mỗi giờ. Bốn kiểu diễn biến này đòi hỏi cách phát hiện, xử lý và kiểm thử khác nhau.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, mô hình lỗi giúp thiết kế thử nghiệm cho dependency, quá tải, chạy dài hạn, fault injection, failover và phục hồi. Mục tiêu là dự đoán hành vi của hệ thống khi gặp từng kiểu lỗi, giới hạn ảnh hưởng lên người dùng, bảo vệ tính nhất quán dữ liệu và thu thập bằng chứng phục hồi theo RTO/RPO.

## 1. Mô hình lỗi mô tả điều gì?

Một **failure model (mô hình lỗi)** mô tả cách một thành phần hoặc đường phụ thuộc có thể ngừng đáp ứng hợp đồng của nó. Mô hình hữu ích cần nêu ít nhất:

- **Thành phần và ranh giới:** lỗi ở client, service, database, mạng, vùng triển khai hay hệ thống bên ngoài?
- **Biểu hiện:** timeout, từ chối kết nối, phản hồi lỗi, dữ liệu sai, phản hồi chậm hay không có phản hồi?
- **Thời gian:** lỗi kéo dài bao lâu, bắt đầu và kết thúc khi nào?
- **Tần suất và nhịp:** xảy ra một lần, thỉnh thoảng hay lặp lại theo chu kỳ?
- **Phạm vi:** một request, một node, một tenant, một vùng hay toàn hệ thống?
- **Tương quan:** các lỗi có độc lập hay thường xuất hiện cùng nhau do dùng chung mạng, vùng hoặc nhà cung cấp?
- **Khả năng phục hồi:** tự hết, cần retry, cần chuyển dự phòng, cần can thiệp hay cần khôi phục dữ liệu?

Phân loại theo thời gian giúp nhóm chọn cách thử nghiệm. Tuy nhiên, các loại không loại trừ nhau: một lỗi kéo dài có thể kèm những đợt gián đoạn ngắn, còn lỗi định kỳ có thể tạo ra một giai đoạn suy giảm kéo dài nếu mỗi lần chạy tác vụ làm hệ thống quá tải.

## 2. Lỗi tạm thời (transient failure)

Lỗi tạm thời xuất hiện trong khoảng ngắn rồi tự biến mất hoặc được khắc phục mà không cần thay đổi cấu hình hay sửa chữa thủ công. Ví dụ:

- Một kết nối mạng bị mất gói hoặc reset trong thời gian ngắn.
- Một node vừa khởi động lại và chưa sẵn sàng nhận request.
- Database từ chối một số kết nối khi đang chuyển primary.
- Dịch vụ bên ngoài có một đợt tăng latency ngắn.
- Một request gặp contention hoặc lock timeout nhưng các request sau hoạt động bình thường.

Lỗi tạm thời thường phù hợp với retry có giới hạn nếu thao tác an toàn để thử lại và deadline của request còn đủ. Retry nên dùng exponential backoff và jitter để các client không đồng loạt thử lại cùng lúc. Phải giới hạn số lần thử, tổng thời gian retry và ngân sách retry ở cả client lẫn service; retry không có giới hạn có thể biến lỗi ngắn thành quá tải kéo dài.

Không phải mọi thao tác đều có thể retry mù quáng. Với thao tác ghi, client có thể không biết server đã thực hiện xong trước khi kết nối bị đứt hay chưa. Cần idempotency key, transaction semantics hoặc cơ chế truy vấn trạng thái trước khi thử lại để tránh tạo bản ghi hoặc giao dịch trùng.

**Ví dụ:** một request đọc hồ sơ thất bại do connection reset. Client thử lại sau một khoảng chờ ngắn và nhận kết quả đúng. Kiểm thử cần xác minh request hoàn tất trong deadline, số lần retry không vượt ngân sách, không tạo retry storm và các request khác vẫn đạt SLO.

## 3. Lỗi kéo dài (persistent failure)

Lỗi kéo dài tiếp tục tồn tại cho đến khi có hành động khắc phục hoặc một điều kiện bên ngoài thay đổi. Ví dụ:

- Database mất kết nối do cấu hình sai hoặc hết dung lượng.
- Chứng thư TLS hết hạn khiến mọi kết nối mới bị từ chối.
- Một dependency ngừng hoạt động trong thời gian dài.
- Queue không được tiêu thụ vì worker bị dừng.
- Credential bị thu hồi hoặc quyền truy cập bị cấu hình sai.

Retry liên tục thường không giải quyết được loại lỗi này. Nó chỉ tiêu tốn tài nguyên, làm tăng log và có thể khuếch đại tải lên thành phần đang hỏng. Hệ thống cần nhận diện lỗi kéo dài, dừng hoặc giảm retry, mở circuit breaker, cô lập tài nguyên bị ảnh hưởng và đưa ra hành vi fallback phù hợp.

Circuit breaker thường có ba trạng thái:

- **Closed:** cho phép request đi qua và theo dõi lỗi.
- **Open:** chặn lời gọi trong một khoảng thời gian hoặc cho đến khi điều kiện phục hồi được đánh giá lại.
- **Half-open:** cho một số request thăm dò đi qua để kiểm tra dependency đã hồi phục chưa.

Nếu dependency vẫn lỗi, breaker trở lại Open; nếu ổn định, breaker chuyển về Closed. Cần kiểm soát số request half-open để không tạo đợt tải lớn ngay khi dependency vừa hoạt động lại.

**Ví dụ:** dịch vụ định giá ngừng hoạt động trong 15 phút. Client không nên gửi hàng nghìn lần retry mỗi giây. Hệ thống có thể tạm dừng chức năng báo giá mới, giữ các thao tác đang chờ ở trạng thái rõ ràng nếu nghiệp vụ cho phép, đồng thời duy trì các chức năng không phụ thuộc vào dịch vụ định giá. Kiểm thử phải đo phạm vi ảnh hưởng, trạng thái circuit breaker, tài nguyên được giải phóng và cách xử lý request tồn sau phục hồi.

## 4. Lỗi gián đoạn (intermittent failure)

Lỗi gián đoạn xuất hiện không liên tục: cùng một thao tác có lúc thành công, lúc thất bại, trong khi điều kiện bề ngoài có vẻ giống nhau. Thời điểm lỗi có thể khó dự đoán và không có chu kỳ ổn định.

Nguyên nhân thường gặp gồm:

- Một node hoặc instance không ổn định trong cụm, khiến request chỉ lỗi khi được định tuyến đến node đó.
- Packet loss hoặc kết nối mạng chập chờn.
- Race condition, lock contention hoặc deadlock chỉ xuất hiện khi các thao tác trùng thời điểm.
- Một pool tài nguyên thỉnh thoảng cạn rồi được giải phóng.
- Replica lag thay đổi theo tải hoặc lịch sử xử lý.
- Lỗi phần cứng hoặc tiến trình chỉ bộc lộ ở một số điều kiện nhất định.

Lỗi gián đoạn khó chẩn đoán vì một lần chạy lại có thể thành công. Chỉ xem log của request thất bại mà không có dữ liệu đối chiếu request thành công sẽ thiếu ngữ cảnh. Cần correlation ID, trace theo từng lần gọi, định danh node/replica, timestamp đồng bộ và metric phân nhóm theo instance, vùng, tenant hoặc dependency.

Retry có thể làm người dùng ít thấy lỗi hơn nhưng đồng thời che khuất node không ổn định. Vì vậy hãy ghi cả kết quả lần thử đầu, tổng số lần thử, latency end-to-end và kết quả cuối. Không chỉ đánh giá tỷ lệ thành công sau retry.

**Ví dụ:** 1 trong 10 instance có connection pool bị cấu hình thấp. Một số request ngẫu nhiên timeout tùy theo load balancer định tuyến. Tỷ lệ lỗi toàn cụm có thể nhỏ, nhưng các request vào instance đó thường xuyên thất bại. Kiểm thử cần phân tích kết quả theo instance và xác minh hệ thống phát hiện, loại node lỗi khỏi pool hoặc giới hạn ảnh hưởng đúng cách.

## 5. Lỗi lặp theo chu kỳ (periodic failure)

Lỗi lặp theo chu kỳ xuất hiện theo một nhịp tương đối ổn định: mỗi phút, mỗi giờ, mỗi ngày, vào thời điểm backup hoặc khi một tác vụ định kỳ chạy. Đây là một dạng có thể dự đoán về thời gian, dù mức độ ảnh hưởng mỗi lần có thể khác nhau.

Nguyên nhân thường gặp:

- Cron job, batch processing hoặc báo cáo định kỳ tiêu thụ CPU, I/O và database connection.
- Backup, snapshot, compaction hoặc log rotation tạo ra tải I/O lớn.
- Token, chứng thư hoặc credential được làm mới theo chu kỳ.
- Cache refresh đồng loạt khiến nhiều client cùng gọi lại dependency.
- Autoscaling, scale-in hoặc tác vụ dọn dẹp chạy theo lịch.
- Giới hạn quota của nhà cung cấp được reset hoặc bị tiêu thụ theo cửa sổ thời gian.

Điểm khác với lỗi gián đoạn là lỗi định kỳ có nhịp có thể quan sát hoặc dự đoán. Một sự cố có thể bị bỏ sót nếu bài test chỉ chạy trong vài phút và không đi qua thời điểm tác vụ định kỳ xảy ra. Cần quan sát đủ lâu để bao phủ nhiều chu kỳ, ghi timestamp và so sánh các cửa sổ tương ứng.

**Ví dụ:** mỗi đầu giờ, một batch job quét dữ liệu lớn làm database I/O tăng và p99 của API tăng trong ba phút. Nếu test chỉ chạy giữa hai lần batch, hệ thống có vẻ ổn định. Soak test qua nhiều chu kỳ sẽ cho thấy quan hệ giữa thời điểm batch, queue depth, I/O latency và tail latency.

## 6. So sánh bốn kiểu diễn biến

| Kiểu lỗi | Đặc điểm thời gian | Dấu hiệu thường thấy | Cách xử lý cần kiểm tra |
|---|---|---|---|
| Tạm thời | Ngắn, tự hết hoặc hồi phục nhanh | Một đợt timeout/reset ngắn | Retry có giới hạn, deadline, idempotency |
| Kéo dài | Liên tục cho đến khi có điều kiện khắc phục | Error rate duy trì cao, breaker mở, dependency không khỏe | Dừng retry vô ích, cô lập, fallback, failover hoặc can thiệp |
| Gián đoạn | Lúc xảy ra lúc không, không có nhịp ổn định | Lỗi phân tán theo node/request hoặc race condition | Correlation, phân nhóm, theo dõi từng attempt, kiểm tra tính ổn định |
| Lặp theo chu kỳ | Tái xuất hiện theo lịch hoặc chu kỳ | Spike lặp lại theo giờ/ngày hoặc sự kiện định kỳ | Soak test nhiều chu kỳ, điều chỉnh lịch/tải, jitter và phân tán công việc |

Một mô hình lỗi nên mô tả thêm cường độ và phạm vi. Ví dụ, “database lỗi gián đoạn” chưa đủ cụ thể. Mô tả có thể là: “một replica trong cụm từ chối kết nối khoảng 2% request đọc, lỗi không có nhịp cố định, kéo dài trong vài phút và không ảnh hưởng primary”. Mô tả càng cụ thể, kịch bản kiểm thử càng có thể tái hiện và đánh giá.

## 7. Thiết kế kịch bản kiểm thử theo mô hình lỗi

Một kịch bản reliability test nên liên kết điều kiện tiêm lỗi với hành vi dự kiến và bằng chứng đo được. Trình tự tham khảo:

1. **Chọn hành trình và SLI/SLO.** Xác định thao tác người dùng, tỷ lệ thành công, p95/p99, tính đúng đắn, độ mới dữ liệu và giới hạn thời gian phục hồi.
2. **Mô tả fault model.** Ghi thành phần, biểu hiện lỗi, thời lượng, tần suất, phạm vi, tương quan và điều kiện phục hồi.
3. **Đặt baseline.** Thu metric, log, trace, queue depth, tài nguyên, trạng thái replica và kết quả nghiệp vụ trước khi tiêm lỗi.
4. **Tiêm lỗi có kiểm soát.** Bắt đầu với một biến chính: latency, packet loss, connection reset, dừng instance, giới hạn tài nguyên hoặc tác vụ định kỳ. Tăng cường độ theo từng bước.
5. **Xác minh cơ chế bảo vệ.** Quan sát timeout, retry budget, circuit breaker, bulkhead, load shedding, failover và hành vi fallback.
6. **Khôi phục và đối soát.** Loại bỏ fault, theo dõi queue drain, replica catch-up, trạng thái giao dịch và dữ liệu đã ACK. Xác định thời điểm dịch vụ thật sự trở lại SLO.
7. **Lưu bằng chứng và kết luận.** So sánh kết quả với tiêu chí pass/fail đã định; lưu timeline, cấu hình, workload, trace và dữ liệu đối soát để có thể chạy lại.

Mẫu mô tả fault model:

```yaml
failure_scenario:
  name: dependency-intermittent-timeout
  journey: checkout
  target:
    component: inventory-service
    scope: selected-instance
  pattern:
    type: intermittent
    symptom: request-timeout
    frequency: "<controlled rate>"
    duration: "<injection window>"
    recovery: automatic
  expected_behavior:
    - bounded_retry_with_jitter
    - no_duplicate_order
    - unrelated_journeys_remain_within_slo
  measurements:
    - first_attempt_error_rate
    - final_journey_success_rate
    - end_to_end_p99
    - error_rate_by_instance
    - order_inventory_consistency
  recovery_evidence:
    - dependency_health_restored
    - queue_drained
    - business_invariants_hold
```

Các giá trị trong dấu ngoặc nhọn cần được thay bằng mức đã thống nhất cho môi trường thử nghiệm. Không dùng một tỷ lệ lỗi giả định làm ngưỡng chung cho mọi hệ thống.

## 8. Ví dụ thực hành: lỗi định kỳ và lỗi gián đoạn trong cùng hệ thống

Giả sử một nền tảng xử lý đơn hàng có database primary và hai replica đọc. Mỗi đêm, tác vụ tổng hợp báo cáo chạy và tạo tải I/O cao. Trong ngày, một replica đôi khi mất kết nối trong vài giây.

Hai mô hình lỗi cần được kiểm tra riêng:

**Tình huống A — Lỗi lặp theo chu kỳ:**

1. Chạy tải đọc/ghi đại diện xuyên qua nhiều lần tác vụ báo cáo.
2. Ghi thời điểm bắt đầu batch, CPU, disk I/O, queue depth, replication lag và p95/p99 của API.
3. Xác minh tác vụ báo cáo không làm hành trình đặt hàng vượt SLO hoặc làm replication lag vượt giới hạn.
4. Kiểm tra batch có giới hạn tài nguyên, chia nhỏ công việc hoặc chạy lệch thời điểm để giảm cạnh tranh.

**Tình huống B — Lỗi gián đoạn:**

1. Tiêm connection reset vào một replica được chọn với tần suất và khoảng thời gian có kiểm soát.
2. Theo dõi lỗi lần đầu, retry, node được chọn, độ trễ end-to-end và tỷ lệ lỗi theo replica.
3. Xác minh client không retry vô hạn, replica lỗi được phát hiện và traffic đọc được chuyển theo chính sách.
4. Khi kết nối phục hồi, kiểm tra replica catch-up, dữ liệu đọc đúng và node chỉ được nhận lại traffic sau khi health check đạt yêu cầu.

Sau cả hai tình huống, đối soát đơn hàng đã xác nhận, trạng thái tồn kho và dữ liệu báo cáo. Bài test chỉ đạt khi hành trình cốt lõi nằm trong SLO, không có ghi trùng hoặc mất ghi đã xác nhận, và dịch vụ trở lại trạng thái ổn định sau khi fault được loại bỏ.

## 9. Liên hệ với chạy dài hạn, failover và RTO/RPO

Chạy dài hạn (soak test) đặc biệt quan trọng với lỗi gián đoạn và lỗi định kỳ. Thời lượng test phải đủ để quan sát nhiều lần lặp, nhiều lần refresh token, batch, backup hoặc chu kỳ autoscaling có liên quan. Theo dõi xu hướng tăng dần của memory, file descriptor, queue, connection và replication lag; một hệ thống có thể vượt qua một chu kỳ nhưng suy giảm sau nhiều chu kỳ.

Failover thường được kích hoạt bởi lỗi kéo dài hoặc mất node. Kiểm thử cần phân biệt thời điểm phát hiện lỗi, thời điểm ra quyết định, thời điểm chuyển traffic và thời điểm hành trình người dùng đạt lại tiêu chí. Một health check quá nhạy có thể loại node tốt khi chỉ gặp lỗi tạm thời; health check quá chậm có thể giữ traffic trên node đã hỏng. Cần kiểm tra cả false positive và phát hiện muộn.

RTO và RPO cung cấp hai giới hạn phục hồi khác nhau:

- **RTO (Recovery Time Objective):** mục tiêu thời gian để dịch vụ trở lại mức hoạt động được chấp nhận. Đo từ mốc sự cố đã thống nhất đến khi hành trình và SLI thực sự trở lại tiêu chí, không chỉ đến khi tiến trình khởi động xong.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận. Đối chiếu điểm dữ liệu nhất quán sau phục hồi với các thao tác đã được xác nhận trước sự cố.

Với lỗi lặp theo chu kỳ, cần kiểm tra hệ thống có trở lại bình thường trước chu kỳ kế tiếp hay không. Với lỗi gián đoạn, cần đảm bảo retry và failover không tạo giao dịch trùng. Với lỗi kéo dài, cần xác minh fallback, chuyển dự phòng và quy trình khôi phục dữ liệu. Mọi trường hợp đều phải kiểm tra tính nhất quán sau phục hồi.

## 10. Các sai lầm khi áp dụng mô hình lỗi

- **Coi mọi lỗi ngắn là vô hại.** Một lỗi chỉ kéo dài vài giây vẫn có thể làm mất giao dịch hoặc kích hoạt retry storm.
- **Retry mọi lỗi.** Lỗi cấu hình, credential hoặc dependency ngừng lâu thường không tự hết; retry liên tục làm tăng tải và che nguyên nhân.
- **Chỉ chạy test ngắn.** Có thể bỏ qua batch, backup, token rotation, leak tài nguyên và các lỗi lặp theo lịch.
- **Gộp lỗi gián đoạn với lỗi định kỳ.** Lỗi gián đoạn không có nhịp ổn định; lỗi định kỳ có thể liên hệ với lịch hoặc chu kỳ xác định. Cách thu thập bằng chứng và thời lượng test khác nhau.
- **Chỉ quan sát kết quả cuối sau retry.** Cần giữ dữ liệu từng attempt để phát hiện node không ổn định và latency bị che.
- **Chỉ kiểm tra endpoint đã hoạt động lại.** Phải xác minh queue, replica, dữ liệu, giao dịch và SLI/SLO đã phục hồi.
- **Tiêm lỗi không có giới hạn.** Thử nghiệm cần phạm vi, điều kiện dừng và cách khôi phục để tránh tác động ngoài dự kiến.

Một failure model tốt giúp nhóm chuyển mô tả mơ hồ như “dependency thỉnh thoảng chậm” thành giả thuyết có thể kiểm chứng: thành phần nào, biểu hiện gì, trong bao lâu, lặp với tần suất nào, ảnh hưởng đến nhóm request nào và hệ thống phải phản ứng ra sao. Khi kết hợp mô hình lỗi với SLI/SLO, fault injection, soak test, failover và đối soát dữ liệu, nhóm có thể chứng minh hệ thống chịu được lỗi trong phạm vi thiết kế và phục hồi đúng theo mục tiêu đã cam kết.
