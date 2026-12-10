# Flapping và việc chuyển đi chuyển lại không ổn định

Trong hệ thống có chuyển đổi dự phòng, một node hoặc vùng có thể liên tục bị đánh dấu không khỏe rồi khỏe trở lại. Bộ điều phối chuyển traffic hoặc quyền lãnh đạo sang nơi dự phòng; ngay sau đó health check lại thành công và hệ thống chuyển về node cũ. Khi tình trạng lặp đi lặp lại, hệ thống rơi vào **flapping**: trạng thái và quyết định failover thay đổi liên tục trong một khoảng thời gian ngắn.

Flapping có thể làm dịch vụ kém ổn định hơn cả sự cố ban đầu. Mỗi lần chuyển đổi có thể tạo connection churn, cache cold-start, replication catch-up, queue redelivery, retry và thay đổi routing. Nếu chuyển quyền ghi liên tục, dữ liệu có thể bị stale hoặc phát sinh xung đột. Một node vừa được phục hồi chưa chắc đã đủ ổn định để nhận traffic hoặc trở lại làm leader.

Kiểm thử độ tin cậy cần xác minh hệ thống phân biệt được lỗi thoáng qua với sự cố kéo dài, có cơ chế chống dao động và chỉ chuyển đổi khi điều kiện đủ chắc chắn. Bài học này thuộc chương **Chuyển đổi dự phòng** của module **kiểm thử độ tin cậy**, tập trung vào tình huống **Flapping và việc chuyển đi chuyển lại không ổn định**. Mục tiêu là hiểu nguyên nhân dao động, đo tác động, thiết kế hysteresis/cooldown và kiểm chứng failover/failback theo SLI/SLO, tính nhất quán dữ liệu và RTO/RPO.

## 1. Flapping là gì?

Flapping là hiện tượng một thành phần hoặc một quyết định điều phối thay đổi trạng thái qua lại nhiều lần trong thời gian ngắn. Trong failover, các biểu hiện phổ biến gồm:

- Health check luân phiên healthy/unhealthy.
- Traffic liên tục chuyển giữa primary và standby.
- Leader được bầu lại nhiều lần dù không có sự cố mới.
- Node bị loại khỏi cụm rồi được thêm lại liên tục.
- Circuit breaker liên tục chuyển open/half-open/closed.
- Route hoặc endpoint thay đổi qua lại giữa các replica.
- Autoscaler liên tục scale-out rồi scale-in quanh một ngưỡng.

Một lần failover có kiểm soát sau sự cố thật không phải flapping. Flapping xảy ra khi hệ thống không giữ được quyết định ổn định: vừa chuyển sang trạng thái mới đã đổi ngược, hoặc lặp lại cùng một chu kỳ mà không có điều kiện phục hồi bền vững.

### 1.1. Flapping khác với failover lặp lại có chủ đích

Có thể cần nhiều lần chuyển đổi trong một bài test nếu mỗi lần là một failure scenario độc lập và được điều khiển rõ. Flapping là một chuỗi chuyển đổi tự phát hoặc không cần thiết do tín hiệu thiếu ổn định, ngưỡng quá nhạy hoặc policy không có cơ chế dampening.

Hãy phân biệt:
- **Failover hợp lệ:** lỗi đủ nghiêm trọng, quyền được chuyển an toàn, hệ thống duy trì trạng thái mới.
- **Failback hợp lệ:** node cũ đã phục hồi, đồng bộ dữ liệu và đủ thời gian ổn định trước khi nhận lại vai trò.
- **False positive:** health check báo lỗi dù dịch vụ vẫn có thể phục vụ.
- **Flapping:** tín hiệu hoặc quyết định thay đổi liên tục, khiến routing/leadership dao động.
- **Failover loop:** một chuỗi chuyển đổi gây ra hoặc kích hoạt chính điều kiện khiến lần chuyển đổi tiếp theo xảy ra.

### 1.2. Ví dụ về chu kỳ flapping

Một primary database có độ trễ tăng nhẹ trong vài giây. Health check có timeout rất ngắn nên đánh dấu primary unhealthy. Standby được promote và traffic chuyển sang. Primary cũ nhanh chóng trả lời probe thành công, nên automation lập tức failback. Khi traffic ghi quay lại, primary cũ chưa bắt kịp replication hoặc connection pool chưa warm; latency tăng và health check lại fail. Hệ thống promote standby lần nữa.

Chu kỳ này có thể lặp lại dù không có outage dài. Mỗi lần đổi primary lại tạo thêm replication work, reconnect, retry và gián đoạn request. Vì vậy, tiêu chí phục hồi cần đo trạng thái ổn định trong một khoảng thời gian, không chỉ một probe thành công.

## 2. Vì sao flapping nguy hiểm?

Flapping làm tăng số lần hệ thống phải thực hiện công việc chuyển đổi và làm mất lợi ích của failover.

Tác động thường gặp:

- **Availability giảm:** request bị gián đoạn khi route hoặc leader thay đổi.
- **Latency tăng:** client reconnect, DNS/service discovery cập nhật và cache được làm nóng lại.
- **Connection churn:** pool đóng/mở kết nối liên tục, tạo tải lên database, proxy và TLS handshake.
- **Retry amplification:** request bị lỗi trong lúc chuyển đổi được gửi lại, làm tăng arrival rate.
- **Replication lag:** mỗi lần đổi primary có thể tạo catch-up hoặc thay đổi luồng replication.
- **Queue backlog:** consumer bị đổi hoặc restart, message bị redeliver và throughput giảm.
- **Data risk:** quyền ghi hoặc trạng thái leader không được fencing đúng có thể tạo stale writer hay xung đột.
- **Control-plane load:** health probe, election, route update và orchestration event tăng.
- **Alert fatigue:** cảnh báo lặp lại làm người vận hành khó nhận ra sự cố thật.
- **RTO kéo dài:** dịch vụ không duy trì được trạng thái phục hồi ổn định.

Một hệ thống có thể báo “failover completed” nhiều lần nhưng hành trình người dùng vẫn liên tục lỗi. Vì vậy, phải đo cả số lần chuyển đổi và chất lượng phục vụ trong toàn bộ cửa sổ dao động.

## 3. Các nguyên nhân phổ biến

### 3.1. Ngưỡng health check đặt quá sát mức bình thường

Nếu latency dao động quanh ngưỡng timeout, những biến động nhỏ có thể làm health check thay đổi trạng thái liên tục. Ví dụ, probe timeout ở 200 ms trong khi dependency có p99 bình thường gần 190 ms; chỉ một chút jitter cũng có thể tạo false failure.

Cần kiểm tra:
- Ngưỡng có dựa trên phân phối latency thực tế không?
- Timeout có tính đến network jitter và scheduler delay không?
- Một probe thất bại có đủ để đổi trạng thái không?
- Có yêu cầu nhiều lần thất bại liên tiếp không?
- Recovery có dùng ngưỡng riêng hay chỉ cần một lần thành công?

### 3.2. Network jitter và packet loss ngắt quãng

Mạng có thể không hoàn toàn down nhưng có latency tăng, packet loss, retransmission hoặc bất đối xứng giữa các đường. Heartbeat có thể đến trễ trong khi request data plane vẫn hoạt động, hoặc probe đi qua một đường mạng khác với traffic thật.

Cần phân biệt:
- Node thực sự chết.
- Node còn chạy nhưng bị cô lập khỏi một nhóm thành viên.
- Chỉ một hướng mạng bị lỗi.
- Control-plane probe bị chậm nhưng data plane vẫn phục vụ.
- Mạng phục hồi từng phần, tạo các khoảng khỏe/yếu xen kẽ.

Một health check đơn lẻ không thể xác định chính xác mọi trường hợp này. Quyết định leader/failover cần dựa vào quorum, quyền ghi và cơ chế fencing phù hợp.

### 3.3. Quá tải làm health check tự thất bại

Khi CPU, thread pool hoặc connection pool gần bão hòa, health endpoint có thể bị chậm dù process chưa chết. Health check timeout tạo failover; traffic dồn sang replica còn lại khiến replica đó quá tải và cũng fail health check. Đây là một vòng phản hồi dương.

Không nên dùng cùng một tài nguyên bị quá tải để quyết định hệ thống đã chết mà không xem xét tín hiệu khác. Cần tách liveness, readiness, dependency health và business health theo mục đích.

### 3.4. Health check phụ thuộc quá nhiều vào dependency

Nếu liveness của service phụ thuộc vào database hoặc API ngoài, một outage dependency có thể khiến tất cả replica bị restart hoặc bị loại khỏi routing cùng lúc. Khi dependency phục hồi chập chờn, các instance liên tục đổi trạng thái.

Readiness có thể xét dependency thiết yếu để quyết định nhận traffic; liveness thường nên tập trung vào khả năng tiến triển của process. Cần xác định dependency nào bắt buộc cho hành trình đang được kiểm tra và có degraded mode hay không.

### 3.5. Failback quá sớm

Một node vừa báo healthy có thể chưa:
- Bắt kịp replication.
- Hoàn tất recovery log.
- Warm cache.
- Khôi phục connection pool.
- Đạt capacity cần thiết.
- Nhận được membership/term mới.
- Có quyền ghi hợp lệ.

Nếu automation failback ngay sau một probe thành công, node có thể bị chuyển vai trò khi chưa sẵn sàng. Điều này tạo chu kỳ failover/failback lặp lại.

### 3.6. Policy timeout và retry không nhất quán

Các thành phần có thể dùng heartbeat interval, election timeout, health threshold, client timeout và circuit-breaker threshold khác nhau. Nếu các timer không được thiết kế theo một ngân sách chung, một tầng có thể quyết định failover trong khi tầng khác vẫn đang retry hoặc chờ.

Cần lập timeline của tất cả policy, xác định quan hệ giữa chúng và kiểm tra hành vi khi timer callback bị trễ hoặc đồng hồ có sai số.

## 4. Phản hồi dương tạo thành failover loop

Một failover loop có thể hình thành theo chuỗi:

1. Dependency hoặc node chậm.
2. Health check thất bại và node bị loại.
3. Traffic chuyển sang các node còn lại.
4. Các node còn lại nhận tải cao hơn và latency tăng.
5. Health check của node còn lại cũng thất bại.
6. Hệ thống tiếp tục chuyển traffic hoặc bầu leader mới.
7. Reconnect, retry và recovery work tạo thêm tải.
8. Hệ thống khó giữ được trạng thái ổn định dù fault ban đầu đã giảm.

Có thể xem đây là vòng phản hồi dương: hành động bảo vệ được kích hoạt bởi suy giảm, nhưng chính hành động đó lại làm suy giảm nặng hơn.

### 4.1. Phân biệt nguyên nhân gốc và hệ quả

Khi điều tra, không chỉ xem node nào bị unhealthy đầu tiên. Hãy đối chiếu:
- Fault ban đầu xảy ra ở dependency, network hay process?
- Health probe nào thất bại và probe đó kiểm tra gì?
- Traffic thay đổi ra sao sau mỗi quyết định?
- Tài nguyên của các node còn lại tăng thế nào?
- Retry và reconnect bắt đầu trước hay sau khi failover?
- Có node nào đủ khỏe nhưng bị loại do shared dependency?
- Failback có diễn ra trước khi state/capacity ổn định không?

Một timeline theo Run ID và correlation ID giúp phân biệt lỗi gốc với tác động dây chuyền.

## 5. Hysteresis: dùng ngưỡng khác nhau khi vào và ra trạng thái lỗi

**Hysteresis** là cơ chế dùng điều kiện khác nhau cho chuyển trạng thái theo hai chiều để tránh dao động quanh một ngưỡng.

Ví dụ, một node bị đánh dấu unhealthy nếu health score thấp hơn 60 trong một số cửa sổ liên tiếp; node chỉ được đánh dấu healthy lại khi score vượt 80 trong nhiều cửa sổ. Khoảng cách giữa hai ngưỡng tạo vùng đệm, giảm việc chuyển đổi liên tục khi metric dao động quanh 60–80.

Với latency, có thể:
- Đánh dấu degraded nếu p95 vượt ngưỡng cao trong nhiều cửa sổ.
- Chỉ phục hồi khi p95 xuống thấp hơn ngưỡng phục hồi trong một khoảng ổn định.
- Giữ trạng thái degraded trong thời gian tối thiểu để tránh chuyển đi chuyển lại.

Hysteresis cần được thiết kế theo metric và mục tiêu. Ngưỡng cao/thấp không được chọn tùy tiện; phải dựa trên baseline, SLO, mức tải và độ trễ của tín hiệu.

### 5.1. Hysteresis không thay thế quorum hoặc fencing

Hysteresis làm quyết định health ổn định hơn, nhưng không tự bảo đảm chỉ có một writer hoặc một leader. Với failover có quyền ghi, vẫn cần quorum/consensus, term/epoch, lease và fencing tại tài nguyên đích.

Một node không được tiếp tục ghi chỉ vì bộ health check cục bộ của nó báo healthy. Quyền ghi phải được xác minh bằng protocol được thiết kế cho mục đích đó.

## 6. Consecutive failures, success threshold và cửa sổ đánh giá

Thay vì đổi trạng thái sau một probe, hệ thống có thể yêu cầu một số lần thất bại liên tiếp hoặc tỷ lệ thất bại trong một cửa sổ.

Ví dụ:
- 3 lần probe thất bại liên tiếp để chuyển sang unhealthy.
- 5 lần probe thành công liên tiếp để chuyển về healthy.
- Trong 30 giây, ít nhất 80% probe phải thành công mới được xem là phục hồi.

Các cách này giúp giảm ảnh hưởng của một mẫu lỗi đơn lẻ. Tuy nhiên:
- Nhiều probe liên tiếp không độc lập nếu cùng đi qua một network path.
- Cửa sổ quá dài làm phát hiện lỗi chậm và tăng RTO.
- Cửa sổ quá ngắn vẫn nhạy với jitter.
- Probe quá dày có thể tự tạo tải lên dependency.

Cần ghi rõ cửa sổ, tần suất probe, timeout, số lần thành công/thất bại và tác động đến detection delay.

### 6.1. Tỷ lệ lỗi trong cửa sổ

Có thể dùng tỷ lệ probe thất bại trong cửa sổ:

\[
FailureRatio = \frac{\text{Failed probes}}{\text{Total probes}}
\]

Một node có thể chuyển sang degraded khi failure ratio vượt ngưỡng trong một cửa sổ, và chỉ trở lại healthy khi ratio xuống dưới một ngưỡng thấp hơn. Việc dùng hai ngưỡng khác nhau tạo hysteresis.

Không nên dùng tỷ lệ probe nếu probe count quá ít hoặc sampling không đều mà không điều chỉnh. Hãy ghi mẫu số, thời gian quan sát và tình trạng probe bị mất do collector.

## 7. Cooldown, hold-down và dampening

**Cooldown** là khoảng thời gian sau một hành động chuyển đổi mà hệ thống hạn chế lặp lại hành động tương tự. **Hold-down timer** giữ trạng thái hiện tại trong một khoảng tối thiểu trước khi cho phép chuyển đổi tiếp theo, trừ khi có điều kiện khẩn cấp đã định nghĩa. **Dampening** làm giảm độ nhạy với các thay đổi ngắn hoặc lặp lại.

Các cơ chế này có thể giúp:
- Tránh failback ngay sau một probe thành công.
- Cho node mới có thời gian ổn định và warm cache.
- Cho replication bắt kịp.
- Giảm số lần route update hoặc leader election.
- Hạn chế control-plane churn.

Tuy nhiên, cooldown quá dài có thể giữ traffic ở node thực sự lỗi và làm phục hồi chậm. Cần có điều kiện override cho sự cố nghiêm trọng, nhưng override phải an toàn và có bằng chứng.

### 7.1. Cooldown khác với thời gian phục hồi

Cooldown là policy điều phối; recovery time là thời gian thực tế để dịch vụ phục hồi. Không báo cáo cooldown như thể dịch vụ đã phục hồi. Nếu node đang bị giữ trong cooldown, cần đo SLI để biết traffic có đang được phục vụ đúng không.

### 7.2. Giới hạn số lần chuyển đổi

Có thể đặt giới hạn số lần failover/failback trong một khoảng thời gian. Khi vượt giới hạn:
- Tạm giữ trạng thái an toàn đã chọn.
- Phát cảnh báo flapping.
- Ngừng tự động failback.
- Yêu cầu đánh giá điều kiện health và data consistency.
- Chỉ cho phép chuyển tiếp khi có tiêu chí rõ ràng.

Giới hạn cần được thiết kế để ngăn vòng lặp, không được khóa hệ thống ở một node không an toàn. Nếu node hiện tại mất quorum hoặc bị fencing, policy phải tôn trọng cơ chế bảo vệ quyền ghi.

## 8. Tách điều kiện failover và failback

Failover và failback thường có mục tiêu khác nhau nên không nên dùng cùng một điều kiện.

**Failover** cần phản ứng đủ nhanh khi node hoặc failure domain không còn đáp ứng. Điều kiện có thể dựa trên nhiều probe, quorum, mất quyền ghi hoặc health degradation nghiêm trọng.

**Failback** cần thận trọng hơn:
- Node cũ đã phục hồi process và dependency.
- Replication đã bắt kịp hoặc state đã được reconcile.
- Node nhận đúng term/epoch và không còn quyền cũ.
- Capacity và cache đã sẵn sàng.
- Health ổn định qua một cửa sổ dài hơn.
- Việc chuyển traffic có thể diễn ra theo từng bước.
- Có khả năng rollback nếu metric xấu trở lại.

Một cách thiết kế là tự động failover theo policy, nhưng failback chỉ diễn ra sau thời gian ổn định và kiểm tra state/capacity đầy đủ; với hệ thống quan trọng có thể cần quyết định vận hành có kiểm soát.

### 8.1. Canary failback

Thay vì chuyển toàn bộ traffic về node cũ ngay, có thể chuyển một tỷ lệ nhỏ traffic trước. Theo dõi latency, error rate, replication và business invariant. Nếu đạt tiêu chí trong cửa sổ đã định, tăng tỷ lệ theo từng bước; nếu xấu đi, dừng chuyển và giữ topology ổn định hiện tại.

Canary failback cần bảo đảm routing và dữ liệu cho phép hai nhóm cùng phục vụ theo thiết kế. Với primary-only writer, không được gửi ghi đến hai primary chỉ để thử canary.

## 9. Health check đa chiều và tín hiệu ổn định

Không nên quyết định failover chỉ từ một endpoint hoặc một metric. Tùy kiến trúc, cần kết hợp:
- Process liveness.
- Readiness cho traffic.
- Dependency health.
- Network reachability giữa các thành viên.
- Quorum và membership.
- Replication freshness.
- Term/lease/fencing status.
- Business synthetic transaction.
- Capacity và saturation.
- Error rate/latency trong cửa sổ.

Các tín hiệu phải có ngữ nghĩa rõ. Ví dụ, một follower có thể sẵn sàng phục vụ read nhưng không đủ điều kiện promote làm leader. Một node có thể khỏe về process nhưng không có quorum để commit write.

### 9.1. Tránh shared failure trong probe

Nếu mọi replica gọi cùng một dependency để health check, dependency lỗi có thể khiến tất cả replica cùng unhealthy. Nếu probe dùng cùng thread pool với request nghiệp vụ, quá tải có thể làm probe chậm và tự tạo false failure.

Có thể:
- Dùng probe nhẹ và bounded.
- Tách liveness khỏi dependency checks.
- Giới hạn concurrency và timeout của probe.
- Phân biệt lỗi cục bộ với lỗi dependency dùng chung.
- Kiểm tra quorum từ góc nhìn membership protocol.
- Dùng synthetic transaction riêng để xác minh hành trình, không dùng nó làm liveness duy nhất.

## 10. Circuit breaker flapping và sự phối hợp với failover

Circuit breaker có thể liên tục chuyển giữa open, half-open và closed nếu dependency hồi phục chập chờn hoặc threshold quá nhạy.

Rủi ro:
- Half-open cho quá nhiều probe cùng lúc.
- Breaker đóng ngay sau một success rồi mở lại khi request tiếp theo fail.
- Nhiều instance cùng chuyển trạng thái, tạo synchronized retry.
- Failover router và circuit breaker đưa ra quyết định trái ngược.
- Fallback che giấu dependency vẫn đang lỗi.

Cần phối hợp:
- Breaker có minimum open duration và giới hạn half-open probes.
- Thành công cần đủ mẫu hoặc ổn định trong một cửa sổ.
- Failover policy biết breaker đang bảo vệ dependency nào.
- Retry chỉ diễn ra khi còn budget và thao tác idempotent.
- Metrics tách breaker transition khỏi node failover transition.

Circuit breaker bảo vệ caller khỏi dependency; failover chuyển workload hoặc quyền phục vụ. Hai cơ chế có thể hỗ trợ nhau nhưng không thay thế nhau.

## 11. Leader election và flapping

Trong hệ thống leader-based, heartbeat timeout quá nhạy có thể khiến follower liên tục nghi ngờ leader. Nếu election timeout gần với latency jitter, election có thể lặp dù leader chưa chết.

Các yếu tố cần kiểm tra:
- Heartbeat interval và election timeout.
- Scheduler pause, GC pause và CPU starvation.
- Network jitter và packet loss.
- Quorum availability.
- Term/epoch tăng bất thường.
- Fencing token được cấp liên tục.
- Candidate có đủ log/state để được promote không.
- Leader cũ có bị từ chối ghi sau khi term mới được chấp nhận không.

Randomized election timeout giúp giảm khả năng nhiều candidate bắt đầu cùng lúc, nhưng không tự giải quyết timeout sai hoặc mạng chập chờn. Hãy kiểm tra election rate, term changes và successful write continuity.

## 12. Đo flapping và tác động đến SLI/SLO

Một báo cáo chỉ ghi “node healthy” hoặc “failover success” không đủ. Cần đo số lần chuyển đổi, thời gian ở mỗi trạng thái và chất lượng phục vụ.

Các metric hữu ích:

**State transitions**
- Số lần healthy → unhealthy.
- Số lần unhealthy → healthy.
- Số lần leader change.
- Số lần failover/failback.
- Số lần route/endpoint change.
- Số lần circuit breaker transition.

**Stability**
- Thời gian ở mỗi trạng thái.
- Khoảng cách giữa hai lần chuyển đổi.
- Số lần chuyển đổi trong rolling window.
- Số chu kỳ failover/failback.
- Thời gian ổn định liên tục dài nhất.
- Tỷ lệ thời gian degraded.

**Impact**
- Request success rate.
- p95/p99 latency.
- Timeout và retry rate.
- Connection creation/close rate.
- Queue depth và oldest message age.
- Replication lag.
- Duplicate/missing transaction.
- Error budget consumption.

Có thể định nghĩa một chỉ số flapping đơn giản cho một đối tượng:

\[
FlapRate = \frac{\text{State transitions}}{\text{Observation duration}}
\]

Đơn vị có thể là transitions/hour. Chỉ số này cần đi cùng định nghĩa trạng thái và cửa sổ quan sát; không có ngưỡng chung cho mọi hệ thống. Một lần chuyển trạng thái hợp lệ trong incident không nên bị đánh đồng với nhiều lần dao động vô ích.

### 12.1. Đo thời gian ổn định

Có thể định nghĩa stable window là khoảng liên tục mà:
- Health/readiness đạt điều kiện.
- Không có failover/failback mới.
- SLI nằm trong ngưỡng.
- Replication lag và queue age nằm trong giới hạn.
- Không có invariant dữ liệu bị vi phạm.

Thời gian phục hồi chỉ được xem là hoàn tất khi hành trình nghiệp vụ duy trì điều kiện trong stable window đã định, không chỉ khi probe đầu tiên thành công.

## 13. Timeline và bằng chứng điều tra

Ghi các mốc thời gian sau, tùy kiến trúc:

- fault_applied_at
- first_probe_failure_at
- unhealthy_declared_at
- failover_requested_at
- traffic_switch_started_at
- new_target_ready_at
- first_success_after_switch_at
- old_target_recovered_at
- failback_eligible_at
- failback_started_at
- failback_completed_at
- stable_window_started_at
- service_restored_at

Dùng timestamp UTC để đối chiếu log giữa hệ thống và monotonic duration trong cùng process/agent để đo khoảng thời gian. Ghi Run ID, node/zone ID, version, health policy version và correlation ID.

Một timeline cần cho biết mỗi lần chuyển đổi được kích hoạt bởi probe nào, threshold nào, state nào và action nào. Không dựa riêng vào timestamp nếu clock giữa host có thể lệch; đối chiếu thêm sequence, trace, election term và routing event.

## 14. Thiết kế kịch bản kiểm thử flapping

Một kịch bản tốt tạo dao động có kiểm soát quanh ngưỡng health, sau đó kiểm tra hệ thống có dampening và giữ topology ổn định hay không.

### 14.1. Các bước chuẩn bị

1. Xác định đối tượng: node, service, dependency, leader hoặc route.
2. Ghi health check, timeout, threshold, consecutive failure và recovery policy.
3. Ghi baseline SLI, capacity, replication lag và traffic distribution.
4. Xác định failure domain cô lập và fault controller.
5. Chuẩn bị stop condition và cách gỡ fault.
6. Gắn Run ID và bật event/audit cần thiết.

### 14.2. Tạo dao động

Có thể mô phỏng:
- Latency dao động quanh probe timeout.
- Packet loss theo burst ngắn.
- Dependency trả lỗi xen kẽ success.
- CPU hoặc thread pool gần ngưỡng.
- Heartbeat bị trễ ngắt quãng.
- Node pause rồi resume.
- Replication lag tăng rồi giảm quanh ngưỡng promote/failback.

Không cần tạo outage hoàn toàn. Mục tiêu là kiểm tra phản ứng trước tín hiệu không ổn định, nhưng fault phải nằm trong môi trường và phạm vi được phép.

### 14.3. Quan sát quyết định

Ghi:
- Số probe thất bại liên tiếp.
- Thời điểm node chuyển degraded/unhealthy.
- Số lần failover/failback.
- Thời gian cooldown và hold-down.
- Quorum, term/epoch và fencing.
- Route change và connection churn.
- SLI trong lúc chuyển đổi.
- Trạng thái replication/cache/queue.

### 14.4. Gỡ fault và xác minh phục hồi

Sau khi ngừng fault:
- Xác minh node phục hồi liên tục đủ stable window.
- Kiểm tra dữ liệu và replication trước failback.
- Xác minh quyền ghi hiện hành.
- Quan sát canary hoặc staged traffic shift nếu có.
- Đảm bảo không có vòng chuyển đổi mới.
- Đối soát request, transaction, message và queue.
- Đo RTO, thời gian ổn định và error budget đã tiêu thụ.

## 15. Ma trận kịch bản fault injection

| Kịch bản | Cách tạo điều kiện | Hành vi cần xác minh |
|---|---|---|
| Latency quanh ngưỡng | Thêm delay biến thiên gần probe timeout | Hysteresis tránh đổi trạng thái theo từng spike |
| Packet loss theo burst | Mô phỏng mất gói ngắt quãng | Timeout không tạo election/failover storm |
| Health endpoint chập chờn | Probe trả success/failure xen kẽ | Consecutive threshold và recovery window hoạt động |
| Dependency shared outage | Dependency chung chậm với mọi replica | Không restart/failover hàng loạt do liveness sai |
| CPU/worker saturation | Tăng tải có kiểm soát | Probe và business SLI được phân biệt |
| Leader heartbeat delay | Làm trễ heartbeat nhưng giữ data path theo kịch bản | Election và quorum giữ an toàn |
| Replication lag dao động | Thay đổi tốc độ replication | Không failback khi state chưa bắt kịp |
| Node pause/resume | Pause một node rồi cho chạy lại | Stale node không lấy lại quyền cũ |
| Circuit breaker flapping | Inject lỗi xen kẽ success | Half-open probe và open duration được giới hạn |
| Route update delay | Làm chậm propagation của routing | Không tạo split traffic hoặc route oscillation |
| Autoscaling threshold oscillation | Tạo tải quanh scale threshold | Scale policy có stabilization window |
| Failback canary | Cho node cũ nhận một phần traffic | Tăng traffic từng bước, dừng khi SLI xấu |

Chạy từng failure mode riêng trước, rồi mới kết hợp nếu cần. Mỗi test phải có target, duration, baseline, stop condition và cách gỡ fault.

## 16. Ví dụ: health check dao động quanh ngưỡng

Giả sử readiness probe có timeout 300 ms. Dependency trả lời trong khoảng 250–350 ms do jitter. Policy hiện tại chuyển node sang unhealthy sau một lần probe fail và đưa lại healthy ngay sau một lần success.

Kết quả có thể là:
- Một lần probe mất 320 ms làm node bị loại.
- Traffic chuyển sang replica khác.
- Probe tiếp theo mất 270 ms, node cũ được thêm lại.
- Request tiếp tục được phân phối trở lại.
- Một spike 340 ms lại kích hoạt loại node.

Cách cải thiện có thể gồm:
- Dùng nhiều lần fail liên tiếp hoặc tỷ lệ lỗi trong cửa sổ.
- Tạo ngưỡng phục hồi riêng thấp hơn ngưỡng degraded.
- Yêu cầu một stable window trước khi failback.
- Giới hạn số lần chuyển đổi trong rolling window.
- Kiểm tra dependency latency và business SLI thay vì chỉ probe đơn.
- Giữ readiness và liveness tách biệt.

Sau thay đổi, chạy lại cùng profile jitter và so sánh số lần chuyển đổi, thời gian phát hiện, availability, p99 và thời gian phục hồi. Hysteresis không được làm detection delay vượt mục tiêu khi node thực sự mất.

## 17. Ví dụ: failback quá sớm khi replication chưa bắt kịp

Giả sử node A là primary, node B được promote sau khi A mất kết nối. A phục hồi process và health endpoint trả success, nhưng replication log vẫn chậm hơn B một khoảng đáng kể.

Nếu automation failback ngay:
- Traffic ghi quay về A.
- A có thể thiếu các transaction đã commit ở B.
- Client thấy trạng thái cũ hoặc ghi bị từ chối.
- Replication lại bắt đầu theo chiều ngược.
- Latency và health check có thể xấu đi, tạo một lần failover khác.

Điều kiện failback cần gồm:
- Node A nhận term/epoch hiện hành.
- A đồng bộ tới log position yêu cầu.
- Fencing bảo đảm chỉ writer hiện hành được chấp nhận.
- Capacity và dependency readiness đạt.
- Health ổn định qua cửa sổ đủ dài.
- Chuyển traffic có kiểm soát và có rollback.

Health endpoint thành công chỉ là một tín hiệu trong điều kiện phục hồi, không phải điều kiện đủ.

## 18. Ví dụ policy chống flapping

Một policy minh họa có thể dùng ngưỡng và cửa sổ riêng cho degraded, failover và failback:

~~~yaml
health_policy:
  probe:
    interval_ms: 1000
    timeout_ms: 400
    consecutive_failures_to_degrade: 3
    success_ratio_window_seconds: 30
    minimum_success_ratio_to_recover: 0.95

  failover:
    require_unhealthy_duration_seconds: 5
    require_quorum: true
    enforce_fencing: true
    minimum_hold_down_seconds: 20
    max_transitions_per_10m: 3

  failback:
    automatic: false
    minimum_stable_seconds: 120
    replication_lag_max_ms: 50
    require_current_term: true
    require_capacity_check: true
    traffic_shift: staged

  alerts:
    flap_rate_threshold_per_hour: 4
    repeated_leader_change: true
    unstable_readiness: true

  stop_conditions:
    - multiple_writers_detected
    - data_invariant_violation
    - critical_slo_breached
    - fault_outside_test_scope
~~~

Các giá trị chỉ minh họa. Threshold, window, hold-down và transition limit phải được xác định từ latency distribution, failure detection target, RTO, topology và SLO. Tự động failback bị tắt trong ví dụ để minh họa lựa chọn policy cho hệ thống cần failback có kiểm soát; đây không phải yêu cầu chung cho mọi hệ thống.

### 18.1. Pseudocode hysteresis và hold-down

~~~text
if state == HEALTHY:
    if failure_ratio >= unhealthy_threshold
       for required_failure_window:
        mark DEGRADED
        start hold_down timer

if state == DEGRADED:
    if critical_failure_confirmed and quorum_allows:
        fence old writer if required
        perform failover
        mark FAILOVER_ACTIVE

if state == FAILOVER_ACTIVE:
    if old_target_is_healthy
       and replication_is_current
       and stable_window_completed
       and hold_down_elapsed:
        mark FAILBACK_ELIGIBLE
        perform staged failback according to policy

if transitions_in_window > transition_limit:
    raise FLAPPING_ALERT
    suppress automatic failback
    keep only a protocol-safe serving authority
~~~

Pseudocode mô tả ý tưởng, không phải thuật toán consensus. Các điều kiện về quorum, term và fencing phải được thực hiện bởi protocol hoặc thành phần có thẩm quyền. Hold-down không được phép làm một writer đã mất quyền tiếp tục ghi.

## 19. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Health signal không đổi trạng thái liên tục vì một spike đơn lẻ trong phạm vi jitter đã thử.
- Failover xảy ra trong thời gian mục tiêu khi lỗi thật sự được xác nhận.
- Failback chỉ diễn ra sau khi node cũ đồng bộ, đủ capacity và ổn định.
- Số lần chuyển đổi nằm trong giới hạn policy trong cửa sổ quan sát.
- Không có hai writer được chấp nhận cho cùng tài nguyên.
- Route và client không bị chuyển qua lại ngoài policy.
- Retry, connection churn và queue backlog không tạo vòng quá tải thứ hai.
- Critical SLI/SLO được duy trì hoặc degraded mode được thực hiện đúng.
- Dữ liệu và transaction không mất, trùng hoặc vi phạm invariant.
- Dịch vụ duy trì stable window và đáp ứng RTO/RPO đã định.

### Điều kiện dừng

- Phát hiện nhiều writer hoặc split-brain.
- Data invariant bị vi phạm.
- Error rate hoặc p99 vượt safety threshold.
- Số lần chuyển đổi vượt transition limit.
- Tất cả replica mất readiness hoặc quorum.
- Fault lan ngoài phạm vi thử.
- Không thể gỡ fault hoặc không còn telemetry để đánh giá an toàn.

Không chờ đến khi toàn cụm mất khả năng phục vụ mới dừng. Stop condition cần được thiết lập trước khi tạo dao động.

## 20. Phân tích kết quả và chọn biện pháp cải thiện

Khi flapping xuất hiện, phân loại theo nguyên nhân:

- **Threshold too sensitive:** tăng failure confirmation, điều chỉnh timeout hoặc dùng hysteresis dựa trên baseline.
- **Probe path không đại diện:** tách health signal và bổ sung business synthetic check.
- **Dependency shared failure:** không dùng dependency phụ làm liveness; định nghĩa degraded mode.
- **Overload feedback loop:** giới hạn concurrency, retry, queue và chuyển traffic theo bước.
- **Failback premature:** thêm replication/capacity validation và stable window.
- **Network instability:** điều chỉnh failure detector theo jitter, quorum và topology; không chỉ kéo dài mọi timeout.
- **Control-plane race:** serialize state transition hoặc dùng version/term để bỏ qua action cũ.
- **Autoscaling oscillation:** stabilization window, scale rate limit và min/max capacity.
- **Clock/timer mismatch:** dùng monotonic duration trong process, đồng bộ timestamp và kiểm tra timer semantics.

Sau khi thay đổi, chạy lại cùng kịch bản và so sánh:
- Flap rate và số transition.
- Detection delay và failover duration.
- Stable recovery time.
- Availability, error rate và tail latency.
- Retry amplification và connection churn.
- Replication lag và data invariant.
- RTO/RPO và error budget.

Không tối ưu chỉ để giảm flap count nếu điều đó làm detection quá chậm hoặc giữ traffic ở node lỗi. Mục tiêu là cân bằng phát hiện đúng, chuyển đổi an toàn và duy trì phục vụ ổn định.

## 21. Những sai lầm thường gặp

- **Failback ngay sau một probe success:** node có thể chưa đồng bộ hoặc chưa đủ capacity.
- **Dùng cùng một threshold cho failover và failback:** dễ dao động quanh ranh giới.
- **Cooldown quá dài:** có thể giữ dịch vụ ở trạng thái suy giảm khi cần chuyển đổi thật.
- **Cooldown quá ngắn:** không cho node mới đủ thời gian ổn định.
- **Chỉ đếm health probe:** bỏ qua business SLI và quyền ghi.
- **Dùng liveness phụ thuộc mọi dependency:** outage dùng chung có thể restart toàn bộ replica.
- **Không tính network jitter:** heartbeat timeout tạo false election.
- **Chuyển traffic toàn bộ ngay:** một node vừa phục hồi có thể bị quá tải.
- **Không giới hạn half-open probes:** circuit breaker tạo burst khi thử phục hồi.
- **Bỏ qua route propagation:** các client có thể cùng lúc dùng endpoint cũ và mới.
- **Không đo connection churn và retry:** flapping tự tạo thêm tải.
- **Không kiểm tra replication trước failback:** có thể quay về node stale.
- **Chỉ giảm transition count:** che giấu lỗi bằng cách làm detection chậm quá mức.
- **Không ghi policy version:** khó giải thích vì sao một lần chuyển đổi xảy ra.

## 22. Checklist kiểm thử flapping và failover ổn định

- [ ] Đã xác định state machine và các trạng thái healthy/degraded/unhealthy/failover/failback.
- [ ] Đã ghi probe interval, timeout, failure threshold và recovery threshold.
- [ ] Đã xác định hysteresis, consecutive failure/success và observation window.
- [ ] Có cooldown/hold-down/dampening cùng điều kiện override an toàn.
- [ ] Failover và failback dùng điều kiện phù hợp với mục đích khác nhau.
- [ ] Readiness, liveness, dependency health và business health được phân biệt.
- [ ] Quorum, term/epoch và fencing bảo vệ quyền ghi.
- [ ] Replication freshness và capacity được xác minh trước failback.
- [ ] Có transition limit và cảnh báo flap rate.
- [ ] Đã thử network jitter, packet loss, probe flapping và dependency chập chờn.
- [ ] Đã thử quá tải, heartbeat delay, replication lag và route propagation delay.
- [ ] Đã đo failover/failback count, stable window, SLI/SLO và error budget.
- [ ] Retry, connection churn, queue và replication overhead được theo dõi.
- [ ] Không có duplicate, missing transaction hoặc nhiều writer.
- [ ] RTO/RPO và thời điểm phục hồi ổn định được xác minh.
- [ ] Stop conditions, Run ID và fault removal được chuẩn bị trước.

## 23. Ghi nhớ

Flapping xảy ra khi health signal hoặc quyết định failover/failback đổi qua lại liên tục. Nguyên nhân thường nằm ở threshold quá nhạy, network jitter, quá tải, dependency dùng chung, policy timer không nhất quán hoặc failback trước khi node thật sự sẵn sàng. Mỗi lần chuyển đổi lại tạo thêm routing, connection, retry, replication và queue work, nên có thể khuếch đại sự cố ban đầu.

Hãy dùng hysteresis, nhiều lần xác nhận, observation window, cooldown/hold-down và điều kiện failback riêng. Kết hợp health check với quorum, replication freshness, capacity và fencing; đo flap rate cùng SLI/SLO và stable recovery window. Chỉ kết luận failover ổn định khi hệ thống ngừng dao động, chỉ một quyền ghi hợp lệ tồn tại, dữ liệu nhất quán và hành trình nghiệp vụ duy trì mục tiêu phục hồi đã định.
