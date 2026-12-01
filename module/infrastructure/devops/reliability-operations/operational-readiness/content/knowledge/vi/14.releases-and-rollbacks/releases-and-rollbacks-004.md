# Lựa chọn triển khai cuốn chiếu, canary hoặc blue-green theo bối cảnh

Chiến lược triển khai quyết định cách phiên bản mới đi vào production, cách lưu lượng được chuyển sang phiên bản đó và cách nhóm phản ứng khi có dấu hiệu suy giảm. Rolling, canary và blue-green đều có thể giảm rủi ro phát hành, nhưng mỗi cách tạo ra một kiểu coexistence, yêu cầu hạ tầng và khả năng quay lui khác nhau. Chọn chiến lược phù hợp cần dựa trên mức độ quan trọng của dịch vụ, kiến trúc, khả năng tương thích dữ liệu, lưu lượng, năng lực dự phòng, thời gian phát hiện lỗi và khả năng rollback.

Trong Operational Readiness, câu hỏi không chỉ là “công cụ có hỗ trợ chiến lược nào?” mà là “dịch vụ có thể triển khai theo cách đó mà vẫn giữ SLI/SLO, dữ liệu và khả năng vận hành an toàn không?”. Một rollout nhỏ vẫn có thể gây lỗi diện rộng nếu tất cả phiên bản cùng ghi vào schema không tương thích. Blue-green có thể chuyển traffic nhanh nhưng không giúp quay lui an toàn nếu phiên bản mới đã ghi dữ liệu mà phiên bản cũ không đọc được. Rolling có thể tiết kiệm tài nguyên nhưng kéo dài thời gian hai phiên bản cùng tồn tại.

Bài này thuộc module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hướng dẫn lựa chọn giữa rolling deployment, canary deployment và blue-green deployment theo bối cảnh thực tế. Nội dung liên kết chiến lược phát hành với capacity, data compatibility, quan sát, SLO, rollback, runbook và quyết định Go/No-Go.

## Ba chiến lược giải quyết bài toán gì?

Cả ba chiến lược đều thay đổi phiên bản đang chạy mà không nhất thiết dừng toàn bộ dịch vụ. Điểm khác nhau nằm ở cách thay instance và cách đưa traffic đến phiên bản mới.

| Chiến lược | Cách triển khai | Cách chuyển traffic | Đặc điểm chính |
|---|---|---|---|
| Rolling deployment | Thay từng nhóm instance cũ bằng instance mới | Traffic tiếp tục đi qua endpoint/service; tập instance healthy thay đổi dần | Triển khai tuần tự, không cần hai môi trường đầy đủ nhưng có giai đoạn coexistence |
| Canary deployment | Triển khai phiên bản mới lên một nhóm nhỏ riêng | Chỉ một tỷ lệ nhỏ traffic hoặc một nhóm người dùng được đưa đến canary, sau đó tăng dần | Giới hạn blast radius ban đầu và đánh giá bằng traffic production thực |
| Blue-green deployment | Dựng môi trường mới song song với môi trường hiện tại | Chuyển một phần hoặc toàn bộ traffic từ blue sang green qua router/load balancer | Cutover rõ ràng, có thể quay traffic về môi trường cũ nếu trạng thái dữ liệu tương thích |

Các chiến lược có thể kết hợp. Ví dụ, nhóm có thể triển khai rolling trong mỗi môi trường blue/green, hoặc dùng canary để thử green trước khi chuyển toàn bộ traffic. Tên gọi không quan trọng bằng cơ chế thực tế: phiên bản nào nhận traffic, dữ liệu được ghi ở đâu, có bao nhiêu phiên bản cùng hoạt động và điều kiện nào dừng rollout.

## Rolling deployment: thay instance theo từng đợt

Rolling deployment cập nhật một số instance tại một thời điểm. Orchestrator tạo instance mới, chờ health/readiness đạt rồi mới loại instance cũ theo cấu hình rollout. Quá trình lặp lại cho đến khi toàn bộ instance chạy phiên bản mới.

### Khi nào rolling phù hợp?

Rolling thường phù hợp khi:

- Dịch vụ stateless hoặc trạng thái phiên được lưu ở hệ thống dùng chung có hợp đồng ổn định.
- Phiên bản cũ và mới có thể cùng tồn tại, cùng đọc/ghi schema và giao thức trong thời gian rollout.
- Có đủ capacity để thay instance mà vẫn đáp ứng tải, kể cả khi một số instance đang khởi động.
- Readiness probe phản ánh đúng khả năng nhận traffic và shutdown hỗ trợ drain request.
- Nhóm muốn giảm nhu cầu nhân đôi toàn bộ môi trường.
- Rollout có thể chia thành các batch nhỏ và dừng khi guardrail vượt ngưỡng.

Rolling thường là lựa chọn hợp lý cho API stateless có backward-compatible change, worker có quy trình drain và dịch vụ có thể scale thêm replica tạm thời. Nó cũng hữu ích khi nền tảng đã cung cấp rolling update ổn định và nhóm hiểu rõ hành vi của orchestrator.

### Rủi ro và giới hạn

Trong một khoảng thời gian, phiên bản cũ và mới cùng nhận traffic. Vì vậy, cần kiểm tra compatibility matrix cho application/schema, producer/consumer, cache/session và cấu hình. Nếu phiên bản mới ghi giá trị mà phiên bản cũ không hiểu, rollback hoặc tiếp tục xử lý bằng instance cũ có thể thất bại.

Rolling cũng có thể làm giảm capacity trong lúc cập nhật. Nếu mỗi instance mới mất vài phút để khởi động hoặc warm cache, số instance sẵn sàng có thể thấp hơn bình thường. Cấu hình `maxUnavailable` quá cao làm giảm năng lực phục vụ; `maxSurge` quá thấp khiến rollout kéo dài; surge quá cao có thể làm database, broker hoặc quota bị quá tải do thêm kết nối đồng thời.

Với worker, rolling có thể tạo hai phiên bản cùng tiêu thụ queue. Cần bảo đảm payload, checkpoint, lock, lease và idempotency tương thích. Nếu worker không thể cùng chạy, phải có cơ chế pause/drain hoặc triển khai theo thứ tự riêng.

### Các điều kiện cần kiểm tra

- Readiness chỉ thành công khi instance có thể xử lý request mới.
- Instance cũ được drain trước khi kết thúc; request đang chạy có timeout và retry an toàn.
- `maxUnavailable`, `maxSurge`, batch size và thời gian chờ dựa trên capacity thực tế.
- Pod disruption, autoscaling và rollout controller không tạo quá nhiều thay đổi đồng thời.
- Phiên bản cũ có thể đọc dữ liệu mới được ghi trong giai đoạn coexistence, hoặc writer mới chưa phát định dạng không tương thích.
- Database migration theo expand-contract; thao tác destructive được tách khỏi rollout binary.
- Có tiêu chí dừng và khả năng pause rollout khi SLI/SLO suy giảm.

## Canary deployment: thử phiên bản mới trên một phần traffic

Canary đưa phiên bản mới đến một nhóm nhỏ traffic hoặc người dùng trước khi mở rộng. Nhóm so sánh hành vi canary với baseline hoặc nhóm control, sau đó quyết định tiếp tục, giữ nguyên tỷ lệ, dừng hay rollback.

Canary có thể dựa trên tỷ lệ traffic, tenant, region, user cohort, header, cookie hoặc một nhóm instance được chọn. Phân nhóm cần ổn định và có chủ đích; nếu cùng một người dùng liên tục bị chuyển giữa phiên bản cũ và mới, session hoặc trải nghiệm có thể không nhất quán.

### Khi nào canary phù hợp?

Canary đặc biệt hữu ích khi:

- Thay đổi có rủi ro hành vi hoặc hiệu năng chưa thể loại bỏ hoàn toàn bằng test trước production.
- Có đủ traffic để mẫu canary phản ánh hành vi thật và đủ nhanh để phát hiện sai lệch.
- Có khả năng định tuyến một phần traffic đến phiên bản mới.
- Có telemetry phân biệt được phiên bản, cohort hoặc nhóm traffic.
- Có thể dừng tăng tỷ lệ và đưa traffic về phiên bản ổn định trong thời gian ngắn.
- Thay đổi có thể được giới hạn theo tenant, region, endpoint hoặc loại request.

Canary phù hợp với thay đổi logic nghiệp vụ, tối ưu hiệu năng, thay đổi dependency hoặc cấu hình có ảnh hưởng đến một phần hành trình. Nó cũng hữu ích khi nhóm muốn kiểm tra tải thực và các hành vi khó tái tạo trong staging.

### Chọn cohort và tỷ lệ canary

Không có một tỷ lệ canary cố định đúng cho mọi dịch vụ. Tỷ lệ khởi đầu phụ thuộc blast radius, tổng lưu lượng, độ biến động, độ quan trọng và khả năng cô lập. Một dịch vụ có traffic lớn có thể thu được mẫu đủ lớn ở tỷ lệ nhỏ; dịch vụ ít traffic có thể cần thời gian quan sát dài hơn hoặc dùng synthetic traffic bổ sung.

Khi chọn cohort, xem xét:

- Người dùng nội bộ hay tenant thử nghiệm có đại diện cho workload thật không?
- Có tenant lớn hoặc khách hàng đặc biệt nào tạo tải khác biệt không?
- Có thể phân nhóm ổn định để request liên quan của cùng người dùng đi đến cùng phiên bản không?
- Canary có tiếp cận các dependency và vùng mạng tương tự production không?
- Có nguy cơ chỉ chọn nhóm dễ hoặc ít sử dụng, khiến lỗi chỉ xuất hiện ở nhóm còn lại không?
- Có cần giữ một nhóm control chạy phiên bản cũ để so sánh trong cùng khoảng thời gian không?

Canary theo tenant có thể cô lập tốt hơn nhưng cần tránh chọn một tenant duy nhất nếu hành vi của họ không đại diện. Canary theo tỷ lệ request có thể phân phối rộng, nhưng cần lưu ý một giao dịch gồm nhiều request có thể đi qua hai phiên bản nếu định tuyến không ổn định.

### Progressive delivery và phân tích canary

Một rollout canary thường tăng traffic theo các bước, ví dụ 1%, 5%, 10%, 25%, 50%, rồi 100%. Các tỷ lệ chỉ minh họa; tốc độ tăng phải dựa trên lượng mẫu, thời gian quan sát và độ rủi ro. Không tăng tỷ lệ chỉ vì đã hết một khoảng thời gian nếu telemetry chưa đủ hoặc có cảnh báo chưa được giải thích.

Ở mỗi bước, so sánh:

- Availability và error rate theo endpoint/operation.
- Latency p50, p95, p99 và timeout.
- Throughput, concurrency, queue age và saturation.
- Tỷ lệ retry, circuit breaker, dependency errors và fallback.
- Chỉ số nghiệp vụ như tỷ lệ thanh toán thành công, đơn hàng hoàn tất hoặc giao dịch trùng.
- Log/trace lỗi theo release version và cohort.
- Chi phí tài nguyên, cache hit và database load.

Phân tích cần tính đến baseline theo thời điểm. Lưu lượng giờ cao điểm có thể có latency cao hơn giờ thấp điểm dù release không gây lỗi. So sánh canary và control trong cùng khoảng thời gian hoặc điều chỉnh theo request mix, region và tenant khi phù hợp.

### Hạn chế của canary

Canary không bảo đảm phát hiện mọi lỗi. Một lỗi hiếm, chỉ xảy ra ở một tenant lớn hoặc sau nhiều giờ có thể không xuất hiện trong cohort nhỏ. Lỗi dữ liệu có thể tích lũy âm thầm dù error rate không tăng. Canary cũng cần capacity bổ sung vì phiên bản mới chạy song song và có thể làm tăng số kết nối hoặc cache footprint.

Nếu hai phiên bản cùng ghi dữ liệu, canary cần schema và semantics tương thích. Không dùng một tỷ lệ traffic nhỏ để hợp thức hóa migration phá hủy hoặc thay đổi không thể rollback. Nếu phiên bản mới tạo dữ liệu không đọc được bởi phiên bản cũ, phải có phương án forward fix hoặc phục hồi trước khi mở canary.

## Blue-green deployment: hai môi trường song song và cutover

Blue-green duy trì hai môi trường có khả năng phục vụ cùng một dịch vụ. Một môi trường hiện đang nhận traffic (blue), môi trường còn lại được cập nhật và kiểm tra (green). Khi green đạt điều kiện, router hoặc load balancer chuyển traffic sang green. Blue có thể được giữ lại trong một khoảng thời gian để hỗ trợ quay lại nếu trạng thái dữ liệu và dependency cho phép.

### Khi nào blue-green phù hợp?

Blue-green thường phù hợp khi:

- Cần cutover rõ ràng và thời gian chuyển traffic ngắn.
- Có khả năng cấp hoặc duy trì hai môi trường song song.
- Hệ thống có thể định tuyến traffic giữa hai môi trường mà không gây gián đoạn lớn.
- Có thể xác minh green trước khi nhận traffic người dùng.
- Trạng thái dữ liệu dùng chung hoặc được đồng bộ theo cách tương thích.
- Nhóm cần giữ môi trường cũ trong thời gian quan sát sau cutover.

Blue-green hữu ích cho dịch vụ cần kiểm tra toàn bộ stack mới, thay đổi nền tảng hoặc runtime lớn, hoặc cần chuyển đổi có điểm cutover dễ nhận biết. Nó có thể giảm thời gian chuyển traffic so với rolling, nhưng không tự động làm migration dữ liệu nhanh hay rollback dữ liệu an toàn.

### Rủi ro và giới hạn

Chi phí có thể gần gấp đôi ở lớp compute trong thời gian hai môi trường cùng tồn tại. Database, cache, broker và dependency dùng chung vẫn có thể là bottleneck. Nếu cả blue và green cùng chạy worker hoặc scheduler, có thể xử lý trùng job hoặc phát sự kiện hai lần.

Cutover cần kiểm tra DNS TTL, connection draining, session, cookie, WebSocket, long-running request và các endpoint bên ngoài. Nếu người dùng có session gắn với một môi trường, chuyển traffic có thể yêu cầu session store dùng chung hoặc cơ chế chuyển tiếp. Nếu green ghi vào database dùng chung, blue phải đọc được các thay đổi đó nếu cần rollback traffic.

Blue-green cũng có thể tạo false confidence khi green chỉ được smoke test mà chưa chịu traffic và request mix thật. Sau cutover, cần theo dõi guardrail và giữ khả năng chuyển ngược trong khoảng thời gian đã định.

### Các điều kiện cần kiểm tra

- Blue và green có cấu hình, secret, certificate, network và dependency đúng phiên bản không?
- Green đã chạy smoke test và kiểm tra readiness trong khi chưa nhận traffic production chưa?
- Có thể chuyển traffic theo tỷ lệ hoặc cutover toàn bộ? Ai có quyền thực hiện?
- Session, token, cache, connection và long-lived request được xử lý thế nào?
- Worker, scheduler và consumer có chạy đồng thời ở cả hai môi trường không? Nếu có, cơ chế ownership ra sao?
- Database và event schema có tương thích trong giai đoạn blue/green cùng tồn tại không?
- Có đủ capacity và quota cho hai môi trường cùng hoạt động không?
- Blue được giữ bao lâu, điều kiện nào cho phép hủy và điều kiện nào buộc rollback?
- Nếu green đã ghi dữ liệu mới, blue có thể tiếp tục hoạt động không?

## So sánh và lựa chọn theo bối cảnh

| Tiêu chí | Rolling | Canary | Blue-green |
|---|---|---|---|
| Cách giới hạn blast radius | Theo số instance được thay mỗi đợt | Theo tỷ lệ/cohort nhận traffic mới | Theo phạm vi môi trường và mức traffic chuyển sang green |
| Nhu cầu hạ tầng | Thường thấp hơn blue-green; có thể cần surge capacity | Cần chạy song song một nhóm canary và baseline | Thường cao nhất vì duy trì hai môi trường |
| Coexistence phiên bản | Có trong quá trình thay instance | Có trong suốt giai đoạn canary | Có trước và sau cutover nếu giữ blue |
| Quan sát production | Theo version, nhưng traffic mới tăng dần theo số instance | Cần phân tích riêng canary/control và guardrail | Cần theo dõi green sau cutover và so sánh với blue/baseline |
| Tốc độ chuyển toàn bộ traffic | Thường từ từ | Tăng dần theo các bước | Có thể nhanh khi cutover |
| Khả năng rollback traffic | Dựa vào việc thay lại instance hoặc rollout controller | Giảm tỷ lệ về 0 hoặc định tuyến về baseline | Chuyển router về blue nếu dữ liệu tương thích |
| Phù hợp với | Thay đổi tương thích, dịch vụ stateless, rollout thường xuyên | Thay đổi cần xác minh trên traffic thật và có phân nhóm | Thay đổi stack lớn, cutover rõ ràng và đủ năng lực song song |
| Rủi ro đặc thù | Phiên bản cũ/mới cùng truy cập schema; capacity thay đổi theo batch | Mẫu không đại diện, tín hiệu yếu, cohort sai hoặc side effect từ canary | Chi phí, drift giữa môi trường, shared state và rollback sau khi green ghi dữ liệu |

### Ma trận quyết định nhanh

| Bối cảnh | Chiến lược thường phù hợp | Điều kiện quan trọng |
|---|---|---|
| API stateless, thay đổi additive, nhiều replica và có readiness tốt | Rolling | Schema/API tương thích và surge/unavailable được tính toán |
| Thay đổi thuật toán hoặc logic có rủi ro ảnh hưởng một số hành trình | Canary | Có cohort đại diện, telemetry theo version và khả năng dừng nhanh |
| Nâng runtime hoặc nền tảng cần kiểm tra toàn stack trước cutover | Blue-green | Đủ capacity, cấu hình hai môi trường được đồng bộ và dữ liệu dùng chung tương thích |
| Dịch vụ ít traffic, không đủ mẫu canary nhanh | Rolling hoặc blue-green kèm synthetic/functional validation | Không kết luận từ mẫu thống kê quá nhỏ; cần thời gian quan sát phù hợp |
| Worker xử lý message dài và không thể cùng chạy hai phiên bản | Rolling có drain theo nhóm hoặc blue-green với ownership tách biệt | Không để hai consumer xử lý cùng công việc ngoài thiết kế |
| Migration database destructive | Không chiến lược nào tự làm an toàn | Expand-contract, backup/restore, rollback boundary và kế hoạch chuyển đổi dữ liệu riêng |
| Hệ thống cần giữ hai phiên bản để rollback traffic tức thời | Blue-green hoặc canary có baseline riêng | Phiên bản cũ phải đọc được dữ liệu mới và không có side effect không thể đảo ngược |
| Hạ tầng bị giới hạn quota hoặc chi phí | Rolling | Đủ headroom tối thiểu và giới hạn tốc độ thay instance |
| Thay đổi chỉ ảnh hưởng một region hoặc tenant | Canary theo region/tenant | Cách phân nhóm phản ánh đúng rủi ro và không làm sai lệch SLO chung |

Ma trận là gợi ý ban đầu. Quyết định cuối cùng cần dựa trên dependency, dữ liệu, lưu lượng và mục tiêu phục hồi cụ thể. Một dịch vụ có thể dùng rolling cho ứng dụng, canary cho traffic và blue-green cho thay đổi nền tảng; hãy mô tả cơ chế thực tế trong release plan.

## Các yếu tố quyết định cần đánh giá

### Mức độ quan trọng và blast radius

Dịch vụ hỗ trợ hành trình cốt lõi, dữ liệu tài chính hoặc hoạt động liên vùng thường cần rollout chậm hơn, guardrail chặt hơn và phương án dừng rõ hơn. Tuy nhiên, một dịch vụ ít quan trọng vẫn có thể là dependency chung; lỗi ở đó có thể ảnh hưởng nhiều hệ thống khác.

Đánh giá số người dùng, tenant, region, dữ liệu và dependency có thể bị ảnh hưởng. Nếu canary chỉ giới hạn traffic nhưng vẫn ghi vào database dùng chung, blast radius dữ liệu có thể lớn hơn tỷ lệ traffic. Nếu một worker chạy global reconciliation, một instance canary có thể sửa dữ liệu của mọi tenant. Phân tích theo đường tác động thực tế, không chỉ theo tỷ lệ request.

### Khả năng tương thích dữ liệu

Trước khi chọn chiến lược, xác định phiên bản cũ và mới có thể cùng đọc/ghi schema, event, cache và session không. Với rolling và canary, coexistence thường là điều kiện trực tiếp. Với blue-green, hai môi trường cũng có thể dùng chung database và cùng ghi trong giai đoạn chuyển traffic.

Áp dụng expand-contract cho schema: mở rộng trước, deploy phiên bản tương thích, backfill và đối soát, chuyển reader/writer, rồi contract sau khi hết compatibility window. Không đặt migration destructive vào cùng bước triển khai binary nếu còn khả năng cần rollback.

### Capacity và thời gian scale

Tính năng lực khi phiên bản cũ và mới cùng chạy. Rolling có thể giảm số instance sẵn sàng; canary thêm tài nguyên và có thể tạo thêm kết nối; blue-green cần gần đủ capacity cho hai môi trường. Kiểm tra database connection, cache memory, broker consumer, API quota, IP/port và giới hạn cloud.

Nếu autoscaling mất vài phút, đừng dựa vào scale-out để xử lý một burst xuất hiện trong vài giây. Giữ headroom, pre-warm hoặc giới hạn rollout. Không để việc tạo môi trường green hoặc canary làm hệ thống shared dependency bão hòa.

### Quan sát và khả năng phát hiện

Chiến lược chỉ giảm rủi ro nếu nhóm phát hiện được lỗi trước khi blast radius tăng. Cần có metric theo release version, log/trace, dashboard SLI/SLO, business KPI và alert routing. Canary cần khả năng so sánh cohort; blue-green cần biết green đã nhận traffic gì; rolling cần xác định lỗi có tập trung ở instance mới không.

Chọn cửa sổ quan sát dựa trên traffic và hành vi. Một lỗi xảy ra mỗi 10.000 giao dịch không thể đánh giá đáng tin sau vài chục request. Một job chạy mỗi ngày cần theo dõi ít nhất một chu kỳ liên quan hoặc có test riêng. Không dùng thời gian quan sát quá ngắn chỉ vì rollout pipeline cần hoàn tất nhanh.

### Khả năng rollback và forward recovery

Rollback có thể là chuyển traffic về phiên bản cũ, deploy lại artifact trước, tắt feature flag hoặc chạy forward fix. Nhưng rollback binary không đảo ngược dữ liệu đã ghi. Với thay đổi dữ liệu, phải xác định rollback boundary và cách xử lý dữ liệu mới.

Nếu thao tác có side effect bên ngoài như thanh toán, email, webhook hoặc lệnh điều khiển thiết bị, chuyển traffic về phiên bản cũ không thể thu hồi side effect đã xảy ra. Cần idempotency, outbox, compensation hoặc quy trình xử lý nghiệp vụ riêng. Release plan phải phân biệt rollback traffic, rollback application và data recovery.

## Quy trình chọn và phê duyệt chiến lược triển khai

```mermaid
flowchart TD
    A[Đánh giá thay đổi và blast radius] --> B[Kiểm tra tương thích dữ liệu/API/message]
    B --> C[Đánh giá capacity và khả năng định tuyến]
    C --> D[Đánh giá telemetry, guardrail và rollback]
    D --> E{Cần kiểm chứng traffic production theo nhóm?}
    E -- Có --> F[Chọn Canary hoặc rollout theo cohort]
    E -- Không --> G{Cần dựng toàn bộ stack song song?}
    G -- Có --> H[Chọn Blue-Green]
    G -- Không --> I[Chọn Rolling]
    F --> J[Diễn tập và phê duyệt release plan]
    H --> J
    I --> J
    J --> K[Triển khai theo bước và theo dõi SLI/SLO]
    K --> L{Guardrail đạt?}
    L -- Có --> M[Tiếp tục mở rộng hoặc hoàn tất cutover]
    L -- Không --> N[Dừng, rollback traffic hoặc forward fix]
    N --> O[Đối soát dữ liệu và ghi nhận finding]
```

### Bước 1: Mô tả thay đổi

Ghi artifact/version, schema migration, API/event changes, cấu hình, feature flags, dependency và hành trình người dùng bị ảnh hưởng. Phân biệt thay đổi code, thay đổi dữ liệu và thay đổi hạ tầng. Xác định thao tác có side effect hoặc không thể đảo ngược.

### Bước 2: Lập compatibility matrix

Liệt kê tổ hợp phiên bản ứng dụng, schema, producer/consumer, cache/session và client ngoài có thể cùng tồn tại. Xác định tổ hợp được phép, bị cấm và bằng chứng kiểm thử. Nếu chưa chứng minh tương thích, điều chỉnh thứ tự rollout hoặc tạo bước migration riêng.

### Bước 3: Đánh giá capacity và topology

Tính số instance trong từng giai đoạn, capacity khi mất một instance/zone, connection pool, cache footprint, queue throughput và quota. Với blue-green, tính chi phí và tài nguyên cho cả hai môi trường. Với canary, tính tải và overhead của hai phiên bản. Với rolling, xác định capacity tối thiểu khi một batch đang unavailable.

### Bước 4: Định nghĩa guardrail và tiêu chí thành công

Đặt ngưỡng cho error rate, latency, availability, business success, retry, queue age, saturation và các dependency quan trọng. Ghi rõ cửa sổ đo, nhóm traffic, người theo dõi, điều kiện pause và điều kiện rollback. Nếu dữ liệu thiếu hoặc telemetry không hoạt động, không tự động xem đó là trạng thái tốt.

### Bước 5: Diễn tập trong môi trường phù hợp

Chạy deployment rehearsal, migration, rolling/canary/blue-green routing, readiness, drain và rollback trên staging hoặc môi trường production-like. Kiểm tra quyền, secret, DNS, certificate, quota, pipeline và runbook. Với thay đổi chỉ có thể xác minh trên production, dùng canary nhỏ hoặc cutover có điều kiện được phê duyệt.

### Bước 6: Phê duyệt và triển khai

Release manager hoặc người có thẩm quyền xác nhận phạm vi, thời gian, người trực, dependency, điều kiện dừng và thông tin liên hệ. Thực hiện theo các bước đã định nghĩa; không tăng phạm vi nếu guardrail chưa đạt hoặc chưa đủ mẫu quan sát.

### Bước 7: Đóng rollout và cập nhật readiness

Sau khi rollout hoàn tất, xác minh phiên bản thực tế, schema, worker, job và client. Đóng hoặc duy trì compatibility window theo bằng chứng. Cập nhật runbook, dashboard, capacity model và action register. Hủy môi trường cũ chỉ sau khi đã hết thời gian giữ rollback và có approval.

## Guardrail, pause và rollback

Một chiến lược triển khai cần có hành động rõ ràng khi phát hiện lỗi. Guardrail nên bao gồm cả tín hiệu kỹ thuật và kết quả nghiệp vụ.

| Tín hiệu | Ví dụ điều kiện cần hành động | Hành động thường dùng |
|---|---|---|
| Error rate | Tăng vượt ngưỡng so với baseline hoặc control | Pause rollout, giảm traffic canary hoặc chuyển về phiên bản ổn định |
| Latency | p95/p99 tăng làm vi phạm SLO | Dừng tăng tỷ lệ, kiểm tra dependency và saturation |
| Business KPI | Tỷ lệ giao dịch hoàn tất hoặc thanh toán thành công giảm | Dừng rollout, kiểm tra dữ liệu và hành trình nghiệp vụ |
| Data integrity | Duplicate, missing, mismatch hoặc invariant bị vi phạm | Dừng writer/consumer liên quan, bảo toàn bằng chứng và chạy quy trình data recovery |
| Dependency saturation | Connection pool, quota, queue age hoặc I/O vượt ngưỡng | Giảm tốc độ rollout, load shed hoặc scale theo kế hoạch |
| Retry amplification | Retry ratio và attempts/request tăng nhanh | Giảm/tắt retry không thiết yếu, mở breaker và bảo vệ dependency |
| Observability gap | Metric/trace hoặc alert không có dữ liệu đủ tin cậy | Pause mở rộng cho đến khi có khả năng đánh giá |

Không dùng một ngưỡng đơn lẻ cho mọi dịch vụ. Ngưỡng cần được xác định theo SLO, baseline, lưu lượng và mức độ ảnh hưởng. Nếu canary có traffic quá thấp để đánh giá, cần tăng thời gian quan sát hoặc dùng kiểm thử bổ sung, không diễn giải “không thấy lỗi” thành “đã chứng minh an toàn”.

### Phân biệt pause, rollback và roll-forward

- **Pause:** dừng mở rộng rollout để giữ nguyên trạng thái và điều tra. Hữu ích khi tín hiệu chưa đủ rõ hoặc lỗi chưa nghiêm trọng.
- **Rollback traffic:** chuyển request khỏi phiên bản mới hoặc quay router về môi trường cũ. Cần chắc rằng phiên bản cũ đọc được dữ liệu đã ghi.
- **Rollback application:** triển khai lại artifact trước hoặc khôi phục phiên bản cũ. Có thể không cần hoặc không an toàn nếu schema đã thay đổi.
- **Roll-forward:** phát hành bản sửa tiếp theo khi quay lại phiên bản cũ không an toàn hoặc không giải quyết được nguyên nhân.
- **Data recovery/compensation:** khôi phục hoặc sửa dữ liệu, đảo giao dịch nghiệp vụ bằng quy trình được kiểm soát. Đây là bước riêng, không đồng nghĩa với rollback binary.

Kế hoạch phải nêu ai quyết định và cách liên lạc khi xảy ra sự cố. Không để pipeline tự rollback dữ liệu hoặc chạy down migration destructive chỉ vì health check thất bại.

## Ví dụ lựa chọn chiến lược theo ba tình huống

### Tình huống 1: API hồ sơ stateless thay đổi additive

API hồ sơ chạy nhiều replica, dữ liệu phiên nằm trong shared session store và release chỉ bổ sung một field response tùy chọn. Schema database được mở rộng theo hướng tương thích; client cũ bỏ qua field chưa biết. Dịch vụ có readiness probe, graceful shutdown và dashboard theo version.

Rolling là lựa chọn phù hợp vì thay instance theo batch, không cần nhân đôi toàn bộ môi trường. Nhóm đặt `maxUnavailable` thấp, có surge capacity, theo dõi lỗi theo version và giữ schema tương thích trong cửa sổ rollback. Nếu telemetry cho thấy lỗi chỉ xuất hiện ở instance mới, dừng rollout và đưa batch đã cập nhật về artifact ổn định.

### Tình huống 2: Thay đổi thuật toán tính giá

Một release thay đổi thuật toán tính giá có thể tác động đến một số loại đơn hàng và tenant. Lỗi không nhất thiết làm HTTP request thất bại; nó có thể tạo giá trị sai nhưng vẫn trả 200. Canary theo tenant hoặc cohort giúp nhóm so sánh kết quả tính giá giữa phiên bản mới và baseline, đồng thời theo dõi business invariant và tỷ lệ đơn hàng cần điều chỉnh.

Nhóm bắt đầu với nhóm nội bộ hoặc tenant thử nghiệm đã được chọn, sau đó tăng dần khi số mẫu và chỉ số đạt. Cần shadow comparison hoặc đối soát trước khi cho phép side effect thực tế nếu có thể. Nếu phát hiện sai lệch, dừng canary và tắt feature flag hoặc định tuyến về logic cũ. Không chỉ dựa vào error rate để quyết định.

### Tình huống 3: Nâng runtime và cấu hình toàn stack

Một dịch vụ cần nâng runtime, base image, agent bảo mật và cấu hình ingress. Nhóm muốn kiểm tra toàn bộ stack mới trong môi trường độc lập trước khi chuyển traffic. Blue-green phù hợp nếu đủ compute, database và quota dùng chung có thể chịu giai đoạn song song, và green có thể được smoke test an toàn.

Trước cutover, nhóm xác minh network, certificate, identity, observability, migration và session. Traffic được chuyển theo bước nếu router hỗ trợ. Blue được giữ lại trong thời gian quan sát; nếu green lỗi và dữ liệu vẫn tương thích, chuyển traffic về blue. Nếu green đã ghi dữ liệu theo format mới, rollback phải theo compatibility plan đã diễn tập thay vì chỉ đổi router.

## Mẫu release plan

YAML dưới đây minh họa cách ghi chiến lược, điều kiện và bằng chứng. Đây không phải schema chuẩn của một công cụ cụ thể; tổ chức có thể ánh xạ sang release management hoặc pipeline.

```yaml
release:
  service: example-api
  version: "2026.12.0"
  owner: "service-owner"
  strategy: canary
  scope:
    regions:
      - region-a
    initial_traffic_percent: 5
    progression:
      - 5
      - 10
      - 25
      - 50
      - 100
  compatibility:
    old_app_with_new_schema: verified
    new_app_with_old_data: verified
    rollback_after_new_writes: verified
  capacity:
    surge_available: true
    dependency_quota_verified: true
  guardrails:
    error_rate: "approved-threshold"
    latency_p95: "approved-threshold"
    business_success_rate: "approved-threshold"
    observation_window: "defined-per-step"
  actions:
    on_guardrail_breach: pause_and_assess
    rollback_owner: "release-manager"
    data_recovery_runbook: "runbook-reference"
  evidence:
    compatibility_test: "test-report-reference"
    load_test: "capacity-report-reference"
    rollback_rehearsal: "exercise-reference"
```

Các ngưỡng và đường dẫn trong ví dụ là chỗ thay thế. Release plan thật phải có threshold định lượng, cửa sổ quan sát, cohort, người quyết định, điều kiện rollback và liên kết bằng chứng có thể truy cập. Giá trị `verified` chỉ được dùng khi có kết quả kiểm thử tương ứng.

## Tích hợp lựa chọn chiến lược vào Operational Readiness Review

ORR cần đánh giá chiến lược triển khai trong bối cảnh kiến trúc và rủi ro của dịch vụ. Người đánh giá nên kiểm tra:

1. Vì sao chiến lược được chọn phù hợp với blast radius, traffic, topology và năng lực hiện tại?
2. Phiên bản cũ/mới, schema, API, message, cache và session có tương thích trong toàn bộ cửa sổ coexistence không?
3. Có đủ capacity, quota và network để thực hiện rolling surge, canary hoặc blue-green không?
4. Readiness, liveness, startup và graceful shutdown có hỗ trợ chiến lược không?
5. Canary có cohort đại diện, telemetry theo version và baseline/control đủ tin cậy không?
6. Blue-green có kiểm soát session, worker, scheduler, shared database và cutover không?
7. Rolling có giới hạn `maxUnavailable`/surge, batch size và thời gian drain không?
8. Guardrail kỹ thuật và nghiệp vụ có ngưỡng, cửa sổ và người theo dõi không?
9. Có thể pause, rollback traffic, rollback application hoặc roll-forward theo runbook không?
10. Rollback sau khi phiên bản mới ghi dữ liệu đã được diễn tập chưa?
11. Có rollback boundary và điều kiện contract/destructive migration rõ ràng không?
12. Có kế hoạch giữ hoặc hủy môi trường cũ, dọn tài nguyên và cập nhật capacity model không?

Bằng chứng có thể gồm deployment rehearsal, compatibility matrix, migration plan, canary analysis, blue-green cutover test, rolling update report, capacity calculation, dashboard, rollback exercise và runbook. Mỗi bằng chứng phải gắn với release candidate, môi trường, cấu hình và phạm vi thử nghiệm.

Nếu chiến lược chỉ hoạt động khi mọi instance đổi cùng lúc nhưng production không thể bảo đảm điều đó, hoặc rollback chỉ được mô tả mà chưa kiểm chứng dữ liệu, đây là khoảng trống readiness. Nhóm cần điều chỉnh kế hoạch, bổ sung kiểm thử hoặc giới hạn phạm vi phát hành theo quyết định có thẩm quyền.

## Checklist lựa chọn và xác minh

- [ ] Đã mô tả thay đổi, blast radius, hành trình nghiệp vụ và dependency bị ảnh hưởng.
- [ ] Đã xác định phiên bản và thành phần có thể cùng tồn tại trong rollout.
- [ ] Đã kiểm tra compatibility matrix cho ứng dụng, schema, API, message, cache và session.
- [ ] Đã đánh giá capacity, surge, quota và shared dependency cho từng giai đoạn.
- [ ] Đã chọn rolling, canary hoặc blue-green dựa trên yêu cầu cụ thể và ghi lý do.
- [ ] Rolling có readiness, drain, batch size và giới hạn unavailable/surge phù hợp.
- [ ] Canary có cohort, tỷ lệ, cửa sổ quan sát, baseline/control và business KPI.
- [ ] Blue-green có kiểm tra green, cutover, session, worker, shared state và thời gian giữ blue.
- [ ] Migration dữ liệu theo expand-contract; bước destructive được tách và phê duyệt.
- [ ] Guardrail kỹ thuật/nghiệp vụ và điều kiện pause/rollback được định lượng.
- [ ] Rollback traffic/application/data được phân biệt và có owner.
- [ ] Rollback sau khi phiên bản mới ghi dữ liệu đã được kiểm thử hoặc có phương án forward recovery.
- [ ] Có dashboard, alert, runbook, người trực và liên hệ escalation.
- [ ] Có kế hoạch kết thúc compatibility window, dọn tài nguyên và cập nhật tài liệu sau release.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng gắn với release. Không đánh dấu chiến lược an toàn chỉ vì pipeline hoàn tất; phải xác minh dữ liệu, hành trình nghiệp vụ, SLI/SLO và khả năng phục hồi.

## Những sai lầm thường gặp

- **Chọn chiến lược theo thói quen:** một mẫu triển khai không phù hợp mọi topology và mức rủi ro. Đánh giá blast radius, dữ liệu, capacity và observability trước.
- **Coi rolling là không downtime mặc định:** readiness sai, capacity thiếu hoặc shutdown không drain có thể gây lỗi. Kiểm thử lifecycle và giới hạn batch.
- **Coi canary 5% là luôn an toàn:** 5% traffic vẫn có thể ghi dữ liệu dùng chung hoặc chạm một dependency toàn cục. Phân tích blast radius theo dữ liệu và side effect.
- **Tăng canary theo đồng hồ mà không xem mẫu:** cửa sổ ngắn có thể không đủ request hoặc không bao phủ job định kỳ. Dựa trên lượng mẫu, hành vi và guardrail.
- **Coi blue-green là rollback dữ liệu tức thời:** router chỉ chuyển traffic; nó không đảo ngược transaction hoặc schema. Kiểm thử compatibility và data recovery.
- **Không tính capacity cho hai môi trường:** blue-green hoặc canary làm database/quota quá tải. Tính cả shared dependency và connection.
- **Chạy worker ở cả blue lẫn green:** job hoặc message có thể được xử lý hai lần. Quản lý ownership, lease và idempotency.
- **Chỉ theo dõi HTTP error:** lỗi nghiệp vụ hoặc dữ liệu sai có thể trả 200. Theo dõi business KPI và invariant.
- **Rollback binary nhưng giữ dữ liệu không tương thích:** phiên bản cũ không đọc được dữ liệu mới. Dùng expand-contract và xác định rollback boundary.
- **Xóa môi trường cũ quá sớm:** mất phương án chuyển traffic lại khi lỗi xuất hiện muộn. Giữ theo thời gian quan sát và chính sách đã định.
- **Không có người quyết định:** pipeline tự tiếp tục hoặc rollback không phù hợp. Chỉ định release owner, incident commander và thẩm quyền rõ ràng.
- **Không cập nhật runbook sau diễn tập:** quy trình production vẫn dựa trên giả định cũ. Ghi finding và xác minh lại sau khi sửa.

Lựa chọn rolling, canary hay blue-green là quyết định về cách giới hạn rủi ro trong suốt quá trình thay đổi phiên bản. Khi nhóm hiểu thời gian coexistence, năng lực cần thiết, tương thích dữ liệu, cách quan sát và điều kiện quay lui, chiến lược triển khai trở thành một phần có thể kiểm chứng của Operational Readiness. Release chỉ nên mở rộng khi bằng chứng ở từng bước cho thấy dịch vụ vẫn đáp ứng mục tiêu chất lượng và có phương án xử lý rõ ràng nếu kết quả không đạt.
