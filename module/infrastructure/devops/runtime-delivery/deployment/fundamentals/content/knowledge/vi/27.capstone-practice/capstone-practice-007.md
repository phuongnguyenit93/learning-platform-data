# So sánh recreate, rolling, blue-green và canary trên cùng tình huống

Một chiến lược rollout quyết định cách phiên bản mới thay thế phiên bản đang chạy, cách traffic được chuyển, mức tài nguyên cần chuẩn bị và khả năng phục hồi khi phát hiện lỗi. Recreate, rolling, blue-green và canary đều có thể triển khai cùng một artifact, nhưng tạo ra những trạng thái trung gian và rủi ro khác nhau. Không có chiến lược tốt nhất cho mọi dịch vụ; lựa chọn cần dựa trên yêu cầu downtime, capacity, khả năng tương thích dữ liệu, mức độ quan sát và tốc độ phục hồi.

Bài thực hành này dùng cùng một tình huống Orders API để so sánh bốn chiến lược. Mục tiêu là xây dựng quyết định có căn cứ: xác định ràng buộc, mô tả trình tự rollout, dự đoán failure mode, chọn guardrail và giải thích vì sao một chiến lược phù hợp hơn trong điều kiện cụ thể.

## 1. Tình huống chung

Một hệ thống thương mại điện tử đang chạy Orders API phiên bản 4.2.1 trên production. Nhóm chuẩn bị phát hành phiên bản 4.3.0, bổ sung trường trạng thái giao hàng, tối ưu truy vấn danh sách đơn và thay đổi cách phát event sang message broker.

Thông tin vận hành:

| Thuộc tính | Giá trị giả định |
|---|---|
| Service | orders-api |
| Phiên bản hiện tại | 4.2.1 |
| Phiên bản mới | 4.3.0 |
| Runtime | 6 replica trên 3 node, phân bố ở 2 availability zone |
| Traffic | Khoảng 1.200 request/giây ở giờ cao điểm |
| Availability target | Dịch vụ cần tiếp tục nhận đơn trong giờ hoạt động |
| SLO minh họa | 99,9% request thành công theo cửa sổ đo đã thống nhất |
| Latency guardrail | p95 không vượt ngưỡng đã định của service |
| Database | Một datastore dùng chung cho cả phiên bản cũ và mới |
| Event broker | Consumer hiện tại vẫn đọc schema event cũ |
| Release artifact | Image 4.3.0 đã build, scan và kiểm thử; định danh bằng digest bất biến |
| Rollback target | Artifact 4.2.1 và cấu hình production trước release vẫn còn |

Các con số là dữ liệu của bài tập, không phải ngưỡng khuyến nghị cho mọi hệ thống. Khi áp dụng thực tế, cần thay bằng traffic profile, SLO, capacity và tiêu chí nghiệp vụ đã được đo.

### Thay đổi kỹ thuật trong 4.3.0

- API response bổ sung trường delivery status.
- Database có cột mới để lưu trạng thái chuẩn hóa.
- Event mới có thêm trường và thay đổi một phần semantics.
- Phiên bản mới có thể đọc cả dữ liệu cũ và mới trong giai đoạn chuyển tiếp.
- Consumer cũ chưa hiểu trường event mới nhưng có thể bỏ qua unknown optional fields.

Để rollout an toàn, nhóm áp dụng expand–migrate–contract: thêm cấu trúc tương thích trước, triển khai code có thể đọc schema cũ và mới, backfill dữ liệu theo batch, chuyển consumer theo kế hoạch rồi mới contract cấu trúc cũ ở release sau. Không xóa trường cũ trong cùng lần phát hành 4.3.0.

## 2. Bốn chiến lược hoạt động như thế nào?

### Recreate

Recreate dừng hoặc loại bỏ các instance phiên bản cũ trước khi tạo instance phiên bản mới. Trong khoảng chuyển tiếp, service có thể không có instance phục vụ traffic. Cách này đơn giản về trạng thái phiên bản vì thường không có giai đoạn hai phiên bản cùng phục vụ, nhưng có nguy cơ downtime.

Trình tự điển hình:

1. Xác minh artifact, cấu hình và dependency.
2. Ngừng nhận traffic mới, drain request đang xử lý.
3. Dừng các instance 4.2.1.
4. Tạo instance 4.3.0.
5. Chờ startup và readiness.
6. Chạy smoke test.
7. Mở lại traffic nếu kiểm tra đạt.

Nếu 4.3.0 không khởi động được, nhóm cần tạo lại 4.2.1 và chờ readiness. Downtime bao gồm cả thời gian dừng phiên bản cũ, khởi tạo phiên bản mới và thời gian rollback nếu cần.

### Rolling update

Rolling update thay instance cũ bằng instance mới theo từng batch. Trong phần lớn quá trình, hệ thống có thể duy trì một số replica phục vụ traffic. Tuy nhiên, phiên bản cũ và mới cùng tồn tại trong một khoảng thời gian nên API, schema, event và shared state phải tương thích.

Trình tự điển hình:

1. Xác minh đủ capacity và cấu hình rollout.
2. Tạo một hoặc một nhóm instance 4.3.0.
3. Chờ readiness và kiểm tra health.
4. Chỉ sau khi batch mới đạt điều kiện, giảm một phần instance 4.2.1.
5. Lặp lại đến khi tất cả replica chạy 4.3.0.
6. Chạy smoke test và kiểm tra metric sau rollout.

Các tham số như max surge, max unavailable, batch size và progress deadline quyết định mức capacity tạm thời và tốc độ thay thế. Nếu batch mới lỗi, controller có thể pause hoặc rollback theo khả năng nền tảng, nhưng rollback vẫn cần xem xét schema và dữ liệu đã thay đổi.

### Blue-green

Blue-green duy trì hai môi trường hoặc hai nhóm tài nguyên riêng: blue đang phục vụ phiên bản hiện tại, green được chuẩn bị với phiên bản mới. Sau khi green được xác minh, routing chuyển traffic từ blue sang green. Blue có thể được giữ lại trong cửa sổ rollback.

Trình tự điển hình:

1. Giữ blue 4.2.1 tiếp tục phục vụ.
2. Tạo green với 4.3.0 và cấu hình tương ứng.
3. Kiểm tra readiness, smoke test, dependency và capacity trên green.
4. Chuyển một phần hoặc toàn bộ traffic sang green theo routing plan.
5. Theo dõi health và business metrics.
6. Nếu đạt, xác nhận green là active; giữ blue theo thời hạn đã định.
7. Nếu lỗi, chuyển traffic về blue khi dữ liệu và schema còn tương thích.

Blue-green cần capacity để duy trì hai môi trường trong giai đoạn chuyển tiếp. Việc chuyển routing có thể nhanh, nhưng không tự động làm dữ liệu quay ngược. Nếu 4.3.0 ghi dữ liệu mà 4.2.1 không đọc được, chuyển traffic về blue có thể khiến ứng dụng lỗi dù blue vẫn đang chạy.

### Canary

Canary đưa phiên bản mới đến một phần nhỏ traffic hoặc một cohort trước, sau đó mở rộng dần khi các guardrail đạt. Mục tiêu là phát hiện vấn đề dưới workload production thực tế với blast radius giới hạn.

Trình tự điển hình:

1. Triển khai 4.3.0 vào canary pool.
2. Xác minh readiness và chạy smoke test trực tiếp vào canary.
3. Chuyển một tỷ lệ traffic hoặc cohort nhỏ đến canary.
4. So sánh error rate, latency, saturation và chỉ số nghiệp vụ giữa canary và stable.
5. Pause nếu dữ liệu chưa đủ hoặc guardrail có dấu hiệu xấu.
6. Tăng traffic theo từng bước khi các điều kiện đạt.
7. Hoàn tất rollout khi canary đã được mở rộng và xác minh toàn bộ.

Canary giảm phạm vi ảnh hưởng ban đầu nhưng cần routing có khả năng phân biệt phiên bản, telemetry phân đoạn theo version và đủ request để đánh giá. Nếu sample quá nhỏ hoặc workload canary khác stable, kết quả có thể không đáng tin.

## 3. So sánh trên cùng tình huống

| Tiêu chí | Recreate | Rolling | Blue-green | Canary |
|---|---|---|---|---|
| Cách thay thế | Dừng cũ rồi tạo mới | Thay theo batch | Chuẩn bị green rồi chuyển traffic | Mở traffic dần cho phiên bản mới |
| Downtime | Có thể có downtime rõ rệt | Có thể gần như không nếu capacity và readiness đủ | Có thể rất thấp nếu routing chuyển nhanh | Thường không cần downtime nếu stable vẫn phục vụ |
| Capacity tạm thời | Thấp hơn trong quá trình thay thế, nhưng có thể mất serving capacity | Có thể cần max surge | Thường cần gần như hai môi trường | Cần thêm capacity cho canary |
| Hai phiên bản cùng tồn tại | Thường ít hoặc không có | Có | Có | Có |
| Blast radius ban đầu | Có thể ảnh hưởng toàn service | Theo batch | Có thể giới hạn ở bước chuyển traffic, tùy routing | Nhỏ nếu cohort/weight được giới hạn |
| Độ phức tạp routing | Thấp đến trung bình | Thường do orchestrator quản lý | Cần chuyển blue/green | Cần phân bổ và quan sát traffic theo version |
| Đòi hỏi tương thích dữ liệu | Cần tương thích với trạng thái dữ liệu hiện tại và rollback | Cao trong thời gian mixed-version | Cao nếu cần quay lại blue sau khi green đã ghi dữ liệu | Cao trong thời gian stable và canary cùng ghi |
| Khả năng phục hồi | Cần khởi tạo lại bản cũ, có thể mất thời gian | Có thể pause hoặc thay ngược theo batch | Chuyển traffic lại blue nếu dữ liệu tương thích | Dừng canary và đưa traffic về stable |
| Observability | Cần xác minh service sau khi thay | Theo batch và version | Theo blue/green và thời điểm switch | Phải so sánh stable/canary công bằng |
| Trường hợp phù hợp | Downtime được chấp nhận, service đơn giản | Phát hành thường xuyên, cần giữ serving capacity | Cần switch nhanh và đủ tài nguyên song song | Rủi ro thay đổi cao, muốn kiểm chứng trên traffic thật |

Không nên đánh giá chiến lược chỉ bằng thời gian chuyển traffic. Cần tính cả thời gian chuẩn bị, kiểm thử, quan sát, phục hồi và xác minh dữ liệu.

## 4. Áp dụng recreate cho Orders API

Với recreate, nhóm dừng toàn bộ 6 replica 4.2.1 trước khi tạo 6 replica 4.3.0. Cách này giảm khoảng thời gian hai phiên bản cùng phục vụ, nhưng sẽ tạo cửa sổ không có instance sẵn sàng nếu không có cơ chế phục vụ thay thế.

### Kế hoạch thực hiện

1. Xác nhận change window và thông báo ảnh hưởng downtime.
2. Xác minh database đã được expand theo cách 4.2.1 vẫn đọc/ghi được.
3. Xác minh event consumer tương thích với event phát ra trong giai đoạn chuyển tiếp.
4. Drain request, tạm dừng worker nếu cần và xử lý message đang chạy.
5. Dừng 4.2.1 và khởi chạy 4.3.0.
6. Chờ readiness, chạy smoke test tạo/đọc đơn trong test tenant.
7. Mở lại traffic và theo dõi error rate, latency, event lag.

### Rủi ro và phục hồi

- Người dùng không thể tạo đơn trong cửa sổ downtime.
- Nếu 4.3.0 không startup, phải tạo lại 4.2.1 và chờ readiness.
- Nếu migration đã thay đổi dữ liệu không tương thích, bản cũ có thể không chạy được.
- Nếu event schema mới phá vỡ consumer cũ, queue có thể tích tụ hoặc message bị từ chối.

Recreate phù hợp khi hệ thống chấp nhận downtime đã thông báo, việc khởi động nhanh và có thể khôi phục dễ dàng. Với Orders API cần phục vụ liên tục, đây thường là lựa chọn yếu nếu không có một cơ chế phục vụ thay thế.

## 5. Áp dụng rolling update cho Orders API

Với rolling, nhóm thay lần lượt 6 replica. Ví dụ, cấu hình max surge cho phép thêm tối đa 2 replica và max unavailable cho phép không quá 1 replica tạm thời không phục vụ. Giá trị thực tế phải dựa trên capacity node, quota và khả năng chịu tải.

### Kế hoạch thực hiện

1. Xác minh đủ tài nguyên để tạo replica mới trong khi replica cũ vẫn chạy.
2. Triển khai batch đầu tiên của 4.3.0.
3. Chờ startup/readiness và chạy smoke test vào batch mới.
4. Kiểm tra error rate, latency và event compatibility.
5. Nếu batch đạt, giảm một replica cũ và tiếp tục batch tiếp theo.
6. Lặp đến khi toàn bộ replica chạy 4.3.0.
7. Theo dõi thêm một cửa sổ sau khi rollout hoàn tất.

### Rủi ro và phục hồi

Trong thời gian rollout, 4.2.1 và 4.3.0 cùng xử lý request và có thể cùng ghi database hoặc phát event. Vì vậy:

- Schema phải tương thích với cả hai phiên bản.
- Event mới phải được consumer cũ bỏ qua an toàn hoặc phải duy trì schema tương thích.
- Thay đổi semantics không được khiến hai phiên bản hiểu cùng một trạng thái theo cách khác nhau.
- Migration cần idempotent và được quản lý riêng, không chạy lại vô hạn khi replica restart.
- Khi một batch lỗi, pause rollout trước khi thay tiếp các replica còn lại.

Rolling có thể là lựa chọn thực tế cho release thường xuyên nếu service hỗ trợ mixed-version. Tuy nhiên, controller chỉ biết readiness và progress theo cấu hình; nhóm vẫn cần kiểm tra metric nghiệp vụ và tương thích dữ liệu.

## 6. Áp dụng blue-green cho Orders API

Nhóm giữ blue 4.2.1 tiếp tục phục vụ và tạo green 4.3.0 với capacity đủ đáp ứng traffic dự kiến sau khi chuyển. Green được cấu hình để dùng database và broker theo contract tương thích.

### Kế hoạch thực hiện

1. Xác minh green có đủ replica, network policy, secrets và resource quota.
2. Khởi chạy green nhưng chưa nhận traffic người dùng.
3. Chạy smoke test và kiểm tra tích hợp trên green.
4. Nếu có thể, chuyển một phần traffic nội bộ hoặc synthetic traffic đến green.
5. Chuyển traffic production theo routing plan đã phê duyệt.
6. Theo dõi metric và giữ blue trong thời hạn rollback.
7. Khi release ổn định và hết cửa sổ rollback, giải phóng blue theo quy trình.

### Rủi ro và phục hồi

- Cần capacity đủ cho blue và green cùng chạy.
- Cấu hình green có thể khác production nếu secret, endpoint hoặc policy bị thiếu.
- Session hoặc connection đang mở có thể bị ảnh hưởng khi switch.
- Blue vẫn tồn tại nhưng không thể rollback an toàn nếu green đã ghi dữ liệu mà blue không đọc được.
- Event consumer và background worker có thể xử lý trùng nếu cả hai stack cùng chạy worker không được fencing.

Blue-green phù hợp khi cần switch nhanh, có khả năng giữ hai stack song song và có routing rõ. Cần kiểm soát worker side effects để blue và green không cùng thực hiện một tác vụ độc quyền.

## 7. Áp dụng canary cho Orders API

Nhóm tạo canary pool 4.3.0, trong khi stable 4.2.1 tiếp tục nhận phần lớn traffic. Canary có thể bắt đầu với một cohort nội bộ hoặc tỷ lệ nhỏ, sau đó tăng dần khi có đủ bằng chứng.

### Kế hoạch thực hiện

1. Tạo canary pool và xác minh release ID/digest.
2. Chạy smoke test trực tiếp đến canary endpoint.
3. Chuyển nhóm request phù hợp đến canary, giữ stable làm đối chứng.
4. Theo dõi metrics phân đoạn theo version và route.
5. Kiểm tra trace/log khi latency hoặc error rate thay đổi.
6. Chỉ tăng tỷ lệ khi số mẫu đủ và mọi guardrail quan trọng đạt.
7. Dừng canary nếu phát hiện lỗi dữ liệu, bảo mật hoặc suy giảm vượt ngưỡng.

### Rủi ro và phục hồi

- Canary nhận quá ít request nên không phát hiện lỗi hiếm.
- Traffic mix giữa stable và canary khác nhau khiến so sánh sai.
- Hai phiên bản cùng ghi dữ liệu và phát event, đòi hỏi compatibility.
- Routing có thể gửi nhầm request hoặc sticky session làm tỷ lệ thực tế khác cấu hình.
- Nếu canary đã tạo dữ liệu, đưa traffic về stable không tự động hoàn tác dữ liệu đó.

Canary phù hợp khi rủi ro thay đổi cao, có telemetry tốt và có thể kiểm soát cohort/traffic. Đây là lựa chọn mạnh để phát hiện vấn đề trên workload thực tế, nhưng đòi hỏi thiết kế quan sát và dữ liệu tốt hơn một lần smoke test đơn lẻ.

## 8. Kiểm tra tương thích schema và event trước mọi chiến lược

Trong tình huống này, database được dùng chung và event broker nhận message từ cả hai phiên bản. Do đó, cả rolling, blue-green và canary đều có giai đoạn mixed-version. Recreate có thể giảm thời gian mixed-version của application nhưng không loại bỏ yêu cầu tương thích của dữ liệu đã tồn tại hoặc consumer.

Một trình tự expand–migrate–contract phù hợp:

1. **Expand:** thêm cột mới hoặc schema event optional, không xóa trường cũ.
2. **Deploy compatible code:** phiên bản mới đọc được dữ liệu cũ và mới; phiên bản cũ không bị lỗi khi gặp trường mới optional.
3. **Migrate/backfill:** chuyển dữ liệu theo batch, có checkpoint và đối soát.
4. **Switch reads/writes:** chuyển dần ứng dụng và consumer sang trường/contract mới.
5. **Observe:** xác minh không còn consumer cũ hoặc truy cập trường cũ.
6. **Contract later:** xóa trường hoặc contract cũ trong release riêng sau khi hết phụ thuộc và cửa sổ rollback.

Trước khi chọn chiến lược, cần trả lời:

- Phiên bản cũ có đọc được dữ liệu sau migration không?
- Phiên bản mới có hoạt động khi một phần bản ghi chưa backfill không?
- Consumer cũ có bỏ qua field mới không?
- Có thể phát đồng thời event cũ và mới trong giai đoạn chuyển tiếp không?
- Retry có tạo event hoặc giao dịch trùng không?
- Có thể đối soát và phục hồi dữ liệu nếu mapping sai không?

Nếu câu trả lời chưa rõ, không nên dựa vào khả năng rollback của deployment controller để bù cho một migration chưa an toàn.

## 9. Capacity và traffic trong từng chiến lược

Mỗi chiến lược tạo ra một dạng nhu cầu tài nguyên khác nhau:

| Chiến lược | Capacity cần chuẩn bị | Điều cần xác minh |
|---|---|---|
| Recreate | Có thể không cần chạy hai phiên bản cùng lúc, nhưng cần capacity để khởi động lại đủ replica | Downtime, thời gian startup và khả năng phục hồi nhanh |
| Rolling | Capacity cho surge và headroom trong lúc một số replica unavailable | Node quota, scheduling, max surge/unavailable và khả năng chịu tải khi ít replica hơn |
| Blue-green | Capacity gần như hai stack trong thời gian song song | Chi phí, quota, database connection và worker duplication |
| Canary | Capacity bổ sung cho canary cùng stable | Canary pool đủ xử lý cohort và stable còn đủ capacity cho phần traffic còn lại |

Không nên chỉ kiểm tra CPU trung bình. Cần xem memory peak, connection pool, database capacity, queue consumer, network throughput và giới hạn quota. Blue-green có thể làm số connection database tăng gần gấp đôi; canary có thể thêm worker mới làm tăng concurrency; rolling có thể tạm thời giảm số replica sẵn sàng.

## 10. Guardrails và tiêu chí dừng chung

Dù chọn chiến lược nào, cần xác định guardrail trước khi bắt đầu:

- Readiness của instance mới phải đạt trong deadline.
- Smoke test critical phải pass trên đúng release và target.
- Error rate, timeout và latency không vượt ngưỡng.
- Database connection, lock wait và replication lag không tăng bất thường.
- Queue lag và tỷ lệ event lỗi nằm trong giới hạn.
- Không có dấu hiệu sai lệch dữ liệu, giao dịch trùng hoặc vi phạm authorization.
- Traffic thực tế được gửi đến đúng phiên bản theo rollout plan.
- Có đủ stable capacity để tiếp tục phục vụ khi dừng rollout.

Điều kiện dừng cần phân biệt warning, pause và stop. Một cảnh báo latency ngắn có thể yêu cầu quan sát thêm; lỗi dữ liệu hoặc truy cập chéo tenant có thể yêu cầu dừng ngay. Không nên tiếp tục rollout chỉ vì deployment controller báo tiến độ thành công nếu business metric đang xấu.

## 11. So sánh khả năng rollback

Rollback cần xét cả application, routing, configuration, schema và side effects:

| Chiến lược | Cách quay lại | Giới hạn quan trọng |
|---|---|---|
| Recreate | Dừng 4.3.0, tạo lại 4.2.1 | Có thêm downtime để khởi tạo lại; cần schema tương thích |
| Rolling | Thay dần replica 4.3.0 bằng 4.2.1 hoặc dùng revision trước | Trong lúc rollback vẫn có mixed-version; cần kiểm soát batch và dữ liệu |
| Blue-green | Chuyển routing về blue 4.2.1 | Chỉ an toàn nếu blue đọc được dữ liệu do green ghi và worker side effects được kiểm soát |
| Canary | Dừng canary, chuyển traffic về stable 4.2.1 | Dữ liệu do canary đã ghi vẫn còn; cần xác minh và xử lý riêng |

Rollback code không đồng nghĩa rollback database. Nếu phiên bản mới đã ghi dữ liệu theo semantics mới, cần xác minh phiên bản cũ có thể đọc và xử lý được. Nếu không, có thể cần roll-forward hoặc một migration sửa dữ liệu thay vì quay lại artifact cũ.

## 12. Quyết định chiến lược cho tình huống này

Với Orders API cần tiếp tục nhận đơn, có database dùng chung và event consumer đang ở nhiều phiên bản, recreate có rủi ro downtime rõ rệt. Nếu nhóm có đủ capacity, telemetry tốt và routing theo version, canary là lựa chọn phù hợp để kiểm chứng thay đổi có rủi ro trên một phần traffic trước. Rolling có thể được dùng sau khi contract tương thích đã được chứng minh và muốn thay replica theo batch. Blue-green phù hợp nếu cần khả năng chuyển traffic nhanh, có đủ tài nguyên chạy hai stack và có thể kiểm soát worker side effects.

Một phương án triển khai kết hợp có thể là:

1. Expand schema và xác minh phiên bản 4.2.1 vẫn hoạt động.
2. Triển khai 4.3.0 vào canary pool với traffic/cohort nhỏ.
3. Chạy smoke test và so sánh stable/canary theo route, version và business outcome.
4. Backfill dữ liệu theo batch, theo dõi checkpoint và replication/DB health.
5. Mở rộng canary theo các bước đã phê duyệt.
6. Khi guardrail ổn định, dùng rolling để thay phần replica còn lại hoặc chuyển sang blue-green nếu cần switch nhanh.
7. Giữ 4.2.1 artifact và cấu hình trong cửa sổ rollback.
8. Chỉ contract schema/event cũ trong release riêng sau khi xác minh mọi consumer đã chuyển.

Đây là một quyết định dựa trên giả định của tình huống. Nếu nhóm không có khả năng phân đoạn traffic và so sánh telemetry theo version, canary có thể tạo cảm giác an toàn giả; khi đó cần cải thiện observability hoặc chọn rolling với gate theo batch. Nếu capacity không đủ để chạy hai stack, blue-green có thể không khả thi.

## 13. Quy trình thực hiện và điểm kiểm soát

Trước rollout:

- Chốt release ID, artifact digest và cấu hình theo môi trường.
- Xác minh schema expand và event contract tương thích.
- Kiểm tra capacity, quota, network, secrets và dependency.
- Chuẩn bị dashboard theo version, route, region và business outcome.
- Xác định batch/traffic steps, timeout, guardrail và observation window.
- Chuẩn bị rollback artifact, routing/config revision và runbook dữ liệu.
- Xác định release owner, approver, operator và người phụ trách database/broker.

Trong rollout:

- Xác minh target và release identity của từng instance.
- Chờ readiness trước khi gửi traffic.
- Chạy smoke test trên đúng version.
- Quan sát metrics, logs, traces, database và queue.
- Pause hoặc stop khi guardrail không đạt.
- Ghi lại tỷ lệ traffic, batch đã hoàn tất và quyết định ở từng bước.

Sau rollout:

- Xác minh toàn bộ replica/target chạy đúng digest.
- Chạy smoke test qua route production chính.
- Đối soát dữ liệu và event.
- Theo dõi thêm cửa sổ sau release.
- Ghi release outcome, issue và quyết định phục hồi nếu có.
- Chỉ loại bỏ artifact/cấu hình cũ hoặc contract schema sau khi hết phụ thuộc.

## 14. Bài tập thực hành

Sử dụng tình huống Orders API ở phần 1. Trả lời các câu hỏi sau và nêu rõ giả định nếu cần.

### Bài 1: Chọn chiến lược

Hệ thống cần phục vụ liên tục, có đủ capacity cho tối đa hai stack, routing chuyển traffic nhanh và nhóm muốn giữ phiên bản cũ để phục hồi. Hãy chọn chiến lược chính và giải thích điều kiện cần để rollback an toàn.

### Bài 2: Ràng buộc capacity

Cluster không đủ tài nguyên để chạy đồng thời hai stack đầy đủ, nhưng có thể tạo thêm một replica trong lúc thay thế. Chiến lược nào phù hợp hơn? Những tham số nào cần đặt để tránh giảm capacity quá mức?

### Bài 3: Mixed-version

Consumer event cũ không hiểu semantics mới dù có thể bỏ qua unknown optional field. Hãy xác định liệu rolling/canary có an toàn không và cần thay đổi event contract hoặc thứ tự rollout như thế nào.

### Bài 4: Canary metric

Canary nhận 3% traffic, p95 ổn định nhưng chỉ có vài chục request tạo đơn. Có thể kết luận release an toàn để tăng lên 50% không? Hãy nêu dữ liệu bổ sung cần thu thập.

### Bài 5: Rollback sau migration

Backfill đã cập nhật 40% bản ghi sang trạng thái mới, nhưng 4.2.1 không hiểu một số giá trị mới. Hãy mô tả vì sao chuyển traffic về stable có thể không an toàn và đưa ra lựa chọn phục hồi.

### Bài 6: Dừng rollout

Trong rolling update, batch đầu tiên có readiness đạt nhưng error rate của POST /orders tăng mạnh. Hãy nêu hành động tức thời, bằng chứng cần xem và điều kiện để tiếp tục.

## 15. Đáp án gợi ý và cách lập luận

**Bài 1:** Blue-green phù hợp với điều kiện đã cho vì có thể chuẩn bị green độc lập, kiểm tra trước và chuyển routing nhanh; blue được giữ làm đường quay lại. Tuy nhiên, rollback chỉ an toàn nếu database/schema và event do green tạo vẫn tương thích với 4.2.1, đồng thời worker không xử lý trùng side effect. Cần kiểm tra capacity, connection pool và routing trước switch.

**Bài 2:** Rolling phù hợp hơn vì chỉ có headroom cho một replica bổ sung. Cần đặt max surge không vượt capacity, giới hạn max unavailable ở mức service vẫn chịu được, kiểm tra readiness từng batch và không giảm replica cũ trước khi batch mới đạt gate. Cần tính capacity thực tế trong giờ cao điểm, không chỉ số replica mong muốn.

**Bài 3:** Chưa thể kết luận an toàn chỉ vì consumer bỏ qua unknown field. Nếu semantics của field hoặc event thay đổi, consumer cũ có thể hiểu sai nghiệp vụ. Cần giữ contract tương thích, phát event versioned hoặc dual-publish trong giai đoạn chuyển tiếp; triển khai consumer hiểu schema mới trước khi producer thay đổi semantics. Chỉ bắt đầu mixed-version rollout sau contract test.

**Bài 4:** Chưa đủ bằng chứng. Cần thêm số mẫu tối thiểu, thời gian quan sát đủ bao phủ traffic pattern, phân đoạn theo route và loại giao dịch, smoke test chủ động, kiểm tra trace/log và các business outcome. Có thể giữ 3% hoặc tăng một bước nhỏ theo policy sau khi đủ mẫu; không nhảy lên 50% chỉ dựa trên p95 của vài chục request.

**Bài 5:** 4.2.1 có thể đọc sai hoặc từ chối các bản ghi đã backfill, dù routing quay lại thành công. Cần pause rollout/backfill, xác định chính xác các giá trị đã chuyển, kiểm tra mapping và khả năng chuyển ngược. Nếu dữ liệu có thể khôi phục an toàn, chạy correction migration có checkpoint; nếu không, ưu tiên roll-forward phiên bản tương thích với schema hiện tại hoặc restore theo kế hoạch đã kiểm chứng. Không sửa trực tiếp dữ liệu hàng loạt khi chưa đối soát.

**Bài 6:** Pause rollout ngay và giữ các replica ổn định tiếp tục phục vụ. Không thay batch tiếp theo. Phân đoạn error theo version, route và status; kiểm tra trace/log của POST /orders, database write, event publish, schema và dependency. Tiếp tục chỉ khi nguyên nhân đã được xác định và khắc phục, smoke test đạt, business metric trở lại ngưỡng và owner có thẩm quyền chấp thuận. Nếu dữ liệu không tương thích với phiên bản cũ, không rollback code một cách máy móc.

## 16. Checklist lựa chọn chiến lược rollout

Trước khi chọn chiến lược, hãy xác nhận:

- Downtime tối đa được chấp nhận và có change window hay không.
- Capacity cho recreate, rolling surge, blue-green hoặc canary đã được tính.
- Các phiên bản có thể cùng chạy có tương thích API, schema, event và shared state không.
- Routing có hỗ trợ chuyển traffic hoặc cohort theo version không.
- Có thể xác minh request thực sự đến đúng backend/version không.
- Smoke test và telemetry đủ để kiểm tra từng batch hoặc traffic step không.
- Guardrail, sample size và observation window đã được xác định.
- Artifact và cấu hình cũ còn sẵn sàng trong cửa sổ rollback.
- Rollback có an toàn với dữ liệu đã ghi và migration đã chạy không.
- Worker, queue, scheduled job và side effect có được kiểm soát khi hai phiên bản cùng tồn tại không.
- Có owner, approver, operator và runbook cho pause/stop/rollback/roll-forward không.
- Điều kiện hoàn tất và đối soát sau release đã được định nghĩa.

Recreate đơn giản nhưng có thể tạo downtime; rolling thay thế theo batch và cần tương thích mixed-version; blue-green cần hai stack và routing switch rõ; canary giới hạn blast radius ban đầu nhưng đòi hỏi telemetry và sample đủ tin cậy. So sánh trên cùng một tình huống giúp nhìn thấy trade-off thực tế. Quyết định tốt là quyết định phù hợp với downtime, capacity, data compatibility, traffic control và khả năng phục hồi đã được kiểm chứng của chính dịch vụ.
