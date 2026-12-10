# Phát hiện lỗi và thời điểm chuyển lưu lượng

Failover chỉ bảo vệ được dịch vụ khi hệ thống nhận biết đúng một thành phần hoặc miền lỗi đã mất khả năng phục vụ, đưa ra quyết định chuyển đổi phù hợp và đưa lưu lượng đến đích còn hoạt động trong thời gian chấp nhận được. Phát hiện quá chậm kéo dài gián đoạn; phát hiện quá nhạy có thể loại bỏ một node vẫn khỏe, gây chuyển đổi liên tục hoặc làm giảm capacity không cần thiết. Ngay cả khi lỗi đã được phát hiện chính xác, người dùng vẫn có thể tiếp tục gửi request đến đích cũ do health state chưa được truyền tới load balancer, DNS cache, service discovery hoặc các kết nối đang mở.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trọng tâm là tách các mốc phát hiện, quyết định và chuyển lưu lượng; hiểu cách các cơ chế health check và failure detector hoạt động; đo thời gian từ khi lỗi xảy ra đến khi người dùng phục hồi; và thiết kế thử nghiệm để xác minh traffic shift không gây mất dữ liệu, split-brain hoặc quá tải phần còn lại.

## 1. Failover gồm nhiều giai đoạn

Failover không phải một sự kiện duy nhất. Trong một hệ thống phân tán, nhiều thành phần tham gia phát hiện và chuyển hướng. Một chuỗi khái quát gồm:

1. **Failure occurrence:** thành phần bắt đầu lỗi hoặc không còn đáp ứng chức năng.
2. **Failure observation:** probe, client, node khác hoặc control plane nhận thấy tín hiệu bất thường.
3. **Failure confirmation:** hệ thống đánh giá tín hiệu đủ tin cậy để phân loại thành unhealthy hoặc unavailable.
4. **Failover decision:** bộ điều phối quyết định loại đích lỗi, promote replica hoặc chuyển traffic.
5. **Traffic propagation:** trạng thái mới được truyền đến load balancer, router, service discovery, DNS hoặc client.
6. **Traffic convergence:** request mới thực sự đi đến đích phù hợp; kết nối cũ được drain, đóng hoặc hết hạn theo chính sách.
7. **User-visible recovery:** người dùng có thể hoàn thành chức năng theo tiêu chí SLI/SLO.

Các giai đoạn có thể chồng lấn hoặc được thực hiện bởi nhiều thành phần. Ví dụ, load balancer tự đánh dấu một backend unhealthy và ngừng gửi request mới mà không cần một control plane trung tâm. Với database primary, hệ thống có thể cần quorum bầu leader, fencing node cũ, promote replica rồi mới cho phép ứng dụng ghi vào node mới.

Do đó, cần đo từng mốc quan trọng thay vì chỉ ghi “failover mất 20 giây”. Một con số tổng không cho biết thời gian bị tiêu tốn ở phát hiện, quyết định, truyền cấu hình hay xử lý kết nối cũ.

## 2. Phát hiện lỗi (failure detection)

Phát hiện lỗi là quá trình thu thập tín hiệu và xác định một thành phần có còn đáp ứng yêu cầu hay không. Trong môi trường phân tán, một thành phần không phản hồi có thể đã hỏng, nhưng cũng có thể chỉ bị chậm do tải, mất gói mạng, GC pause, nghẽn CPU hoặc đường quan sát bị lỗi.

Không có một phép đo đơn giản nào luôn phân biệt hoàn hảo giữa node đã chết và node chỉ tạm thời không thể liên lạc. Vì vậy, failure detection thường dựa trên timeout, số lần kiểm tra liên tiếp, ngưỡng latency, quorum hoặc kết hợp nhiều tín hiệu.

### 2.1. Health check và các loại trạng thái

Các hệ thống thường có nhiều loại health check, mỗi loại trả lời một câu hỏi khác nhau:

- **Liveness:** tiến trình còn sống và có thể tiếp tục chạy không? Nếu liveness thất bại, nền tảng có thể khởi động lại tiến trình.
- **Readiness:** instance có sẵn sàng nhận request mới không? Nếu readiness thất bại, bộ định tuyến nên ngừng đưa traffic mới đến instance đó.
- **Startup check:** ứng dụng đã hoàn tất khởi tạo và có thể bắt đầu được kiểm tra liveness/readiness chưa?
- **Synthetic/user-facing probe:** một hành trình hoặc request từ bên ngoài có hoàn tất đúng không?
- **Dependency health:** dependency cần thiết có đáp ứng điều kiện tối thiểu cho chức năng đang xét không?

Không nên gộp các trạng thái này thành một boolean `healthy` duy nhất. Một ứng dụng có thể còn sống nhưng chưa sẵn sàng vì đang warm-up cache. Một instance có thể sẵn sàng phục vụ chức năng đọc nhưng không thể ghi do database primary đang failover. Một dependency phụ có thể lỗi nhưng không nên làm toàn bộ instance bị loại khỏi load balancer nếu chức năng cốt lõi vẫn hoạt động.

| Kiểm tra | Mục đích | Hành động thường gặp khi thất bại |
|---|---|---|
| Startup | Tránh kiểm tra quá sớm khi ứng dụng chưa khởi tạo xong | Chờ startup hoàn tất trước khi áp dụng các probe khác |
| Liveness | Phát hiện tiến trình bị kẹt hoặc không thể tiếp tục | Restart theo chính sách, có giới hạn để tránh restart loop |
| Readiness | Xác định instance có thể nhận traffic mới | Loại instance khỏi endpoint/backend pool |
| Synthetic | Kiểm tra chức năng từ góc nhìn người dùng | Cảnh báo hoặc kích hoạt quy trình failover theo thiết kế |
| Dependency | Xác định một dependency cụ thể có đáp ứng không | Retry, fallback, circuit breaker hoặc giới hạn chức năng phụ thuộc |

### 2.2. Health check quá nông và quá sâu

Một health endpoint chỉ trả `200 OK` có thể không phát hiện lỗi ở database, queue hoặc luồng nghiệp vụ. Ngược lại, nếu readiness gọi đồng bộ mọi dependency phụ, một sự cố ở dịch vụ báo cáo có thể khiến tất cả API instance bị loại khỏi traffic dù luồng đăng nhập hoặc tra cứu vẫn hoạt động.

Thiết kế probe cần phù hợp với chức năng và quyết định được đưa ra:

- Probe liveness nên kiểm tra tiến trình có thể tiếp tục chạy, tránh phụ thuộc vào dịch vụ ngoài dễ gây restart dây chuyền.
- Probe readiness nên kiểm tra điều kiện tối thiểu để instance nhận loại request được định tuyến tới nó.
- Probe nghiệp vụ đầu cuối nên đo trải nghiệm người dùng và correctness, không nhất thiết dùng làm tín hiệu restart instance.
- Dependency health nên được phân loại theo mức độ bắt buộc, có fallback hay không và phạm vi chức năng bị ảnh hưởng.

Nếu một ứng dụng có nhiều nhóm endpoint với dependency khác nhau, có thể cần readiness theo capability hoặc routing policy phù hợp. Không nên đánh dấu toàn bộ ứng dụng unhealthy chỉ vì một chức năng phụ không sẵn sàng.

## 3. Timeout, ngưỡng và độ nhạy của failure detector

Timeout quyết định một lần kiểm tra được xem là không phản hồi sau bao lâu. Hệ thống thường yêu cầu nhiều lần thất bại liên tiếp trước khi đánh dấu unhealthy nhằm giảm false positive. Các tham số phổ biến gồm:

- **Probe interval:** khoảng cách giữa các lần kiểm tra.
- **Timeout:** thời gian chờ tối đa cho một probe.
- **Failure threshold:** số lần thất bại liên tiếp trước khi đổi trạng thái.
- **Success threshold:** số lần thành công liên tiếp cần có để đánh dấu healthy trở lại.
- **Detection window:** cửa sổ thời gian mà tín hiệu được tích lũy hoặc đánh giá.
- **Cooldown/stabilization:** khoảng ổn định trước khi cho phép một quyết định tiếp theo.

Giả sử probe chạy mỗi 2 giây, timeout 1 giây và cần 3 lần thất bại liên tiếp. Thời gian phát hiện không đơn giản luôn bằng 3 giây: nó còn phụ thuộc thời điểm lỗi xảy ra so với lần probe tiếp theo, timeout thực tế và cách bộ điều khiển xử lý lần kiểm tra đang chạy. Nếu probe tuần tự và mỗi lần chờ timeout, thời gian có thể dài hơn đáng kể so với probe song song hoặc có lịch cố định.

Vì vậy, không suy ra detection time chỉ từ cấu hình. Hãy đo timestamp của lỗi được tiêm, từng lần probe, thời điểm trạng thái đổi và sự kiện điều khiển tương ứng.

### 3.1. False positive và false negative

- **False positive:** thành phần vẫn có thể phục vụ nhưng bị đánh dấu unhealthy. Hệ quả có thể là loại nhầm backend, giảm capacity, tạo thêm tải lên các node còn lại hoặc kích hoạt failover không cần thiết.
- **False negative:** thành phần đã hỏng hoặc không đáp ứng yêu cầu nhưng vẫn bị xem là healthy. Traffic tiếp tục được gửi đến đích lỗi, kéo dài lỗi người dùng.

Ngưỡng quá nhạy có thể biến một đợt tăng latency ngắn thành failover. Ngưỡng quá lỏng có thể để request timeout lặp lại trong thời gian dài. Cần chọn ngưỡng dựa trên phân bố latency bình thường, mức độ quan trọng của chức năng, khả năng chịu tải của phần còn lại và mục tiêu RTO.

### 3.2. Hysteresis và chống flapping

Một node dao động giữa healthy và unhealthy có thể làm traffic chuyển qua lại liên tục. Hiện tượng này gọi là flapping. Hysteresis dùng điều kiện khác nhau cho lúc chuyển sang unhealthy và lúc trở lại healthy, chẳng hạn cần 3 lần probe lỗi để loại node nhưng cần 5 lần thành công và một khoảng ổn định để nhận traffic lại.

Các biện pháp giảm flapping:

- Dùng failure threshold và success threshold phù hợp.
- Có cooldown hoặc thời gian ổn định trước khi tái nhập backend pool.
- Tránh probe phụ thuộc vào một nguồn tài nguyên đang quá tải bởi chính probe.
- Phân biệt lỗi tạm thời với lỗi kéo dài qua nhiều cửa sổ quan sát.
- Ghi sự kiện trạng thái để điều tra nếu node liên tục bị loại và đưa lại.

Hysteresis làm tăng một phần thời gian phát hiện hoặc phục hồi. Cần đánh giá trade-off bằng thử nghiệm và SLO, không chọn ngưỡng chỉ để giảm số lần chuyển trạng thái.

## 4. Các nguồn tín hiệu phát hiện lỗi

### 4.1. Active health check

Một bộ kiểm tra chủ động gửi probe theo chu kỳ đến backend. Nó có thể kiểm tra TCP connect, HTTP endpoint, gRPC health service hoặc một thao tác nghiệp vụ nhẹ.

Ưu điểm là có tín hiệu liên tục kể cả khi không có request người dùng. Hạn chế là probe có thể không đi cùng đường mạng, danh tính hoặc dữ liệu như traffic thật; endpoint kiểm tra có thể khỏe trong khi chức năng thực tế lỗi.

### 4.2. Passive health check

Passive health check suy ra trạng thái từ traffic thật, ví dụ tỷ lệ timeout, reset connection, lỗi 5xx hoặc latency vượt ngưỡng. Nó phản ánh đường sử dụng thực tế nhưng có thể cần một lượng request đủ lớn để nhận biết vấn đề. Một endpoint ít được gọi có thể không có đủ tín hiệu để đánh giá.

### 4.3. Client-side failure detection

Client có thể nhận thấy timeout, connection reset hoặc lỗi phân giải tên trước khi control plane cập nhật trạng thái backend. Retry, endpoint cache hoặc client-side load balancing có thể tiếp tục gửi request đến địa chỉ cũ. Cần kiểm tra chính sách retry và discovery ở các client, đặc biệt với kết nối dài hạn.

### 4.4. Quorum và heartbeat

Trong hệ thống có leader hoặc cluster, heartbeat và quorum giúp xác định node còn tham gia được vào nhóm hay không. Mất heartbeat không luôn có nghĩa node đã chết; có thể là network partition. Cơ chế bầu leader cần fencing hoặc lease phù hợp để tránh hai node cùng tin rằng mình là primary.

### 4.5. Tín hiệu bên ngoài và synthetic monitoring

Probe từ ngoài hệ thống có thể phát hiện sự cố DNS, gateway, TLS, routing hoặc trải nghiệm người dùng mà health check nội bộ bỏ qua. Nhiều điểm quan sát giúp phân biệt lỗi cục bộ với lỗi diện rộng. Tuy nhiên, bản thân probe và đường telemetry cũng có thể gặp sự cố; cần theo dõi trạng thái của hệ thống quan sát.

## 5. Quyết định failover và điều kiện trước khi chuyển traffic

Phát hiện một backend lỗi không đồng nghĩa luôn phải chuyển toàn bộ traffic ngay lập tức. Hệ thống cần quyết định hành động phù hợp với loại thành phần, vai trò, dữ liệu và capacity còn lại.

Các câu hỏi quan trọng:

- Đích hiện tại thực sự không thể phục vụ hay chỉ chậm tạm thời?
- Có backend thay thế đã sẵn sàng và đủ capacity không?
- Replica dữ liệu đã đồng bộ đến mức được chấp nhận chưa?
- Có cần promote node hoặc bầu leader trước khi chuyển traffic không?
- Node cũ có thể tiếp tục ghi không; cần fencing hoặc thu hồi quyền ghi như thế nào?
- Phạm vi traffic cần chuyển là một instance, một zone, một region hay một chức năng?
- Có nên chuyển một phần traffic trước để kiểm chứng đích mới không?
- Điều kiện nào cho phép failback và ai chịu trách nhiệm quyết định?

Với ứng dụng stateless, loại backend lỗi khỏi pool và gửi request mới đến instance còn khỏe có thể đủ. Với database hoặc dịch vụ stateful, failover cần xử lý quyền sở hữu dữ liệu, replication lag, quorum, fencing và consistency trước khi mở ghi.

## 6. Thời điểm chuyển lưu lượng và các cơ chế định tuyến

Ngay cả khi bộ điều khiển đã ra quyết định, traffic không nhất thiết chuyển ngay. Cơ chế routing quyết định thời gian lan truyền trạng thái mới và cách các request đang tồn tại được xử lý.

### 6.1. Load balancer và backend pool

Load balancer có thể chủ động probe backend và ngừng gửi request mới đến node unhealthy. Cần đo:

- Thời điểm probe đầu tiên thất bại.
- Thời điểm backend được đánh dấu unhealthy.
- Thời điểm backend bị loại khỏi pool hoặc trọng số được cập nhật.
- Thời điểm request mới cuối cùng được gửi đến backend lỗi.
- Thời điểm request đầu tiên được xử lý thành công bởi backend thay thế.

Một số load balancer chỉ áp dụng health state ở lần cập nhật cấu hình tiếp theo. Một số khác có thể giữ connection pool hoặc connection reuse đến backend cũ. Kiểm thử cần xác định hành vi thực tế thay vì giả định mọi request sẽ đổi đích ngay khi health check thất bại.

### 6.2. DNS failover và TTL

DNS failover thay đổi câu trả lời phân giải tên để client kết nối đến địa chỉ mới. Thời gian hội tụ phụ thuộc TTL, cache ở resolver trung gian, cache trong ứng dụng, hệ điều hành, browser và cách client tái sử dụng connection.

TTL thấp có thể rút ngắn thời gian giữ cache nhưng làm tăng truy vấn DNS và không bảo đảm mọi client cập nhật ngay. Client có thể giữ kết nối TCP/TLS hiện tại dù DNS record đã đổi. Một số resolver áp dụng minimum TTL hoặc stale answer theo chính sách riêng.

Khi thử DNS failover, đo riêng:

- Thời điểm record hoặc routing policy được cập nhật.
- Thời điểm authoritative DNS trả lời mới.
- Thời điểm các resolver quan sát trả lời mới.
- Thời điểm client thực tế phân giải được địa chỉ mới.
- Thời điểm request đầu tiên hoàn tất qua đích mới.

Không lấy TTL cấu hình làm thời gian failover thực tế. Phải kiểm tra cache và kết nối ở các client đại diện.

### 6.3. Service discovery và service mesh

Service discovery có thể cập nhật danh sách endpoint cho client hoặc proxy. Service mesh sidecar có thể áp dụng health state, retry, outlier detection và connection draining. Thời gian chuyển đổi phụ thuộc chu kỳ cập nhật endpoint, thời gian truyền cấu hình và trạng thái proxy.

Kiểm tra cả proxy đang chạy và proxy mới khởi động. Nếu control plane bị gián đoạn, proxy có thể tiếp tục dùng cấu hình cũ trong một thời gian. Hãy xác định hệ thống ưu tiên tiếp tục dùng endpoint cache hay ngừng định tuyến khi không nhận được cấu hình mới.

### 6.4. Orchestrator và tự phục hồi instance

Orchestrator có thể đánh dấu pod/instance không ready, khởi động lại tiến trình hoặc tạo bản thay thế. Các mốc cần phân biệt gồm phát hiện, quyết định restart, thời gian scheduling, image pull, startup, readiness và thời điểm load balancer đưa instance mới vào pool.

Một instance đã chạy process chưa chắc đã sẵn sàng. Nếu nhận traffic trước khi warm-up hoàn tất, nó có thể gây thêm lỗi. Ngược lại, readiness quá chặt có thể giữ instance ngoài pool lâu hơn cần thiết.

## 7. Connection draining và request đang xử lý

Traffic shift thường áp dụng cho request mới. Các kết nối đang mở, WebSocket, streaming, gRPC hoặc request dài có thể tiếp tục đi đến backend cũ. Khi backend bị loại khỏi pool, cần có chính sách drain:

- Ngừng nhận kết nối mới.
- Cho request đang xử lý hoàn tất trong thời gian grace period.
- Gửi tín hiệu shutdown phù hợp cho ứng dụng.
- Đóng kết nối còn lại khi hết thời hạn.
- Đảm bảo client có thể reconnect và tiếp tục thao tác an toàn.

Nếu đóng kết nối quá sớm, client có thể retry một thao tác đã được server commit, gây tác dụng phụ trùng nếu thiếu idempotency. Nếu drain quá lâu, traffic có thể tiếp tục gắn với backend đã suy giảm hoặc làm chậm quá trình bảo trì.

Với WebSocket hoặc session stateful, cần xác định client reconnect tới đâu, session được lưu ở đâu và trạng thái phiên có được chia sẻ hoặc khôi phục không. Không giả định load balancer có thể chuyển một kết nối đã thiết lập sang backend khác mà không ảnh hưởng phiên.

## 8. Đo các mốc thời gian phát hiện và chuyển traffic

Để phân tích failover, thống nhất các timestamp và định nghĩa trước khi chạy thử. Một mô hình có thể dùng:

- \(t_0\): thời điểm fault bắt đầu theo bộ điều khiển hoặc mốc sự cố được chọn.
- \(t_o\): thời điểm tín hiệu đầu tiên quan sát được.
- \(t_d\): thời điểm failure detector xác nhận trạng thái unhealthy.
- \(t_a\): thời điểm failover controller ra quyết định.
- \(t_p\): thời điểm thay đổi routing được áp dụng hoặc bắt đầu truyền đi.
- \(t_s\): thời điểm traffic mới thực sự đi đến đích thay thế.
- \(t_u\): thời điểm người dùng hoàn tất lại thao tác theo tiêu chí SLI.
- \(t_c\): thời điểm backlog và dữ liệu liên quan hội tụ theo yêu cầu.

Các khoảng thời gian hữu ích:

\[
T_{observation} = t_o - t_0
\]

\[
T_{detection} = t_d - t_0
\]

\[
T_{decision} = t_a - t_d
\]

\[
T_{propagation} = t_s - t_p
\]

\[
T_{traffic\_switch} = t_s - t_0
\]

\[
T_{user\_recovery} = t_u - t_0
\]

Không phải hệ thống nào cũng có thể quan sát mọi mốc. Nếu không có timestamp routing update hoặc traffic thực tế, không suy đoán thời gian propagation từ log quyết định. Ghi rõ mốc nào được đo trực tiếp, mốc nào được ước lượng và sai số đồng hồ.

### 8.1. RTO không chỉ là thời gian chuyển route

RTO là mục tiêu thời gian khôi phục dịch vụ theo định nghĩa nghiệp vụ và kế hoạch liên tục hoạt động. Với một luồng người dùng, thời điểm phục hồi có thể cần dựa trên request hợp lệ hoàn tất đúng và ổn định, không chỉ dựa trên việc traffic đã được chuyển.

Ví dụ, routing chuyển sang vùng dự phòng trong 8 giây nhưng database replica cần thêm 20 giây để mở quyền ghi và đối soát trạng thái. Người dùng chỉ có thể tạo đơn thành công sau 28 giây. Nếu RTO được định nghĩa theo khả năng hoàn tất luồng tạo đơn, kết quả phải dùng mốc 28 giây.

RPO liên quan đến điểm dữ liệu có thể khôi phục và lượng dữ liệu mất có thể chấp nhận. Traffic shift nhanh không chứng minh RPO đạt. Cần đối chiếu transaction marker, replication lag và dữ liệu sau chuyển đổi.

## 9. Active-passive và active-active

### 9.1. Active-passive

Một node hoặc vùng chính phục vụ traffic; node/vùng dự phòng chờ tiếp quản. Khi lỗi được xác nhận, hệ thống promote hoặc kích hoạt standby rồi chuyển traffic.

Các yếu tố ảnh hưởng thời gian:

- Standby ở trạng thái cold, warm hay hot.
- Thời gian cấp phát compute và khởi động ứng dụng.
- Thời gian đồng bộ dữ liệu, promote database và fencing primary cũ.
- Thời gian cập nhật DNS, load balancer hoặc service discovery.
- Capacity và warm-up sau khi nhận traffic.

Cold standby có thể tiết kiệm tài nguyên nhưng cần thời gian khởi động dài. Hot standby có thể chuyển đổi nhanh hơn nhưng cần đồng bộ dữ liệu, capacity và kiểm tra quyền ghi liên tục.

### 9.2. Active-active

Nhiều vùng hoặc cụm cùng phục vụ traffic. Khi một vùng lỗi, traffic được phân phối sang vùng còn lại. Thời gian chuyển đổi có thể ngắn hơn vì đích đã phục vụ sẵn, nhưng vẫn cần kiểm tra capacity, routing, session, consistency và xung đột ghi.

Các rủi ro cần đánh giá:

- Vùng còn lại có đủ capacity khi nhận thêm traffic không?
- Cơ chế định tuyến có chuyển traffic theo tỷ lệ hoặc trọng số phù hợp không?
- Dữ liệu đa vùng có consistency model rõ ràng không?
- Hai vùng có thể cùng nhận quyền ghi cho một đối tượng gây conflict không?
- Khi một vùng trở lại, traffic có được phân phối lại quá sớm không?

Active-active không tự động nhanh hoặc an toàn hơn active-passive. Kiến trúc và mục tiêu dữ liệu quyết định trade-off.

## 10. Các rủi ro khi phát hiện và chuyển traffic

### 10.1. Chuyển traffic quá sớm

Một node chậm tạm thời có thể bị đánh dấu unhealthy rồi traffic dồn sang node khác. Nếu node còn lại không đủ capacity, lỗi sẽ lan rộng. Hãy thử latency spike ngắn và dài khác nhau để kiểm tra hysteresis, threshold và khả năng chống flapping.

### 10.2. Chuyển traffic quá muộn

Nếu timeout quá dài hoặc cần quá nhiều lần probe thất bại, request tiếp tục đi đến node lỗi. Đo số request thất bại trong khoảng từ \(t_0\) đến \(t_s\), không chỉ đo thời gian detector báo unhealthy.

### 10.3. Thundering herd sau chuyển đổi

Khi nhiều client cùng retry hoặc chuyển đến một backend mới, traffic có thể tăng đột biến. Node thay thế bị quá tải ngay khi tiếp nhận. Backoff, jitter, rate limit, connection pool và capacity headroom cần được kiểm tra.

### 10.4. Split-brain và quyền ghi kép

Trong hệ thống stateful, node cũ có thể vẫn hoạt động và nhận request sau khi node mới được promote. Nếu cả hai cùng ghi, dữ liệu có thể phân nhánh hoặc mất nhất quán. Cần fencing, lease/quorum hoặc cơ chế khác bảo đảm chỉ một primary có quyền ghi hợp lệ.

### 10.5. Routing đã đổi nhưng client còn dùng đích cũ

DNS cache, keep-alive, connection pool, service discovery cache và session affinity có thể giữ traffic ở backend cũ. Kiểm thử cần bao gồm client kết nối mới, client có kết nối đang mở và client giữ cache lâu.

### 10.6. Đích thay thế chưa sẵn sàng

Một backend có thể được thêm vào pool trước khi load dữ liệu, cache, khóa, chứng thư hoặc dependency đã sẵn sàng. Kiểm tra readiness thực tế, warm-up và một số request nghiệp vụ trước khi đưa đích vào phục vụ đầy đủ.

## 11. Thiết kế kiểm thử phát hiện lỗi và thời điểm chuyển traffic

Mỗi kịch bản cần một giả thuyết rõ ràng, trạng thái ban đầu, lỗi được tiêm, điểm đo và tiêu chí kết thúc. Bắt đầu bằng một fault đơn lẻ trước khi kết hợp nhiều fault.

### 11.1. Ma trận kịch bản

| Kịch bản | Điều cần xác minh | Bằng chứng chính |
|---|---|---|
| Dừng một backend | Health detector và load balancer loại backend lỗi | Probe timeline, unhealthy timestamp, request cuối đến node lỗi, request đầu đến node thay thế |
| Tăng latency ngắn | Ngưỡng có tránh false positive không | Probe failure count, trạng thái backend, flapping và traffic shift |
| Tăng latency kéo dài | Detection time và chuyển traffic có đáp ứng mục tiêu không | \(t_0\), \(t_d\), \(t_s\), user-facing error rate |
| Mất kết nối giữa node và control plane | Hệ thống phân biệt node lỗi với mất đường điều khiển thế nào | Heartbeat, quorum, routing state và quyết định failover |
| DNS record thay đổi | Client và resolver hội tụ trong bao lâu | TTL, cache, DNS answer và destination thực tế của request |
| Backend có kết nối dài hạn | Drain và reconnect có đúng không | Connection count, active request, reset, reconnect và duplicate operation |
| Database primary lỗi | Replica promote và quyền ghi duy nhất | Quorum, fencing, promotion, replication lag, transaction marker |
| Một zone mất | Capacity và routing vùng còn lại | Traffic share, latency, saturation, availability theo vùng |
| Node phục hồi | Đưa node trở lại pool đúng thời điểm | Readiness, warm-up, replication catch-up, traffic ramp-up |

### 11.2. Đo request trong cửa sổ failover

Tạo logical operation có ID duy nhất và ghi attempt ID cho từng lần gửi. Trong khoảng từ lúc tiêm lỗi đến khi traffic chuyển xong, phân loại:

- Request hoàn tất đúng trên backend cũ trước khi lỗi có hiệu lực.
- Request thất bại do backend lỗi.
- Request timeout nhưng operation có thể đã được commit.
- Request retry và hoàn tất trên backend mới.
- Request bị từ chối có kiểm soát.
- Operation còn pending hoặc unresolved sau failover.

Đối chiếu dữ liệu để phát hiện mất hoặc trùng tác dụng phụ. Không coi mọi timeout trong cửa sổ failover là giao dịch thất bại cuối cùng.

### 11.3. Xác định traffic đã chuyển thực sự

Không chỉ đọc cấu hình load balancer. Cần có bằng chứng từ request thực tế, ví dụ backend ID hoặc zone ID được ghi trong response test, log gateway, trace span hoặc access log. Với DNS, ghi câu trả lời phân giải ở client và đích kết nối thực tế.

Một tiêu chí có thể là: sau thời điểm \(t_s\), không có request mới nào của cohort thử nghiệm được gửi đến backend bị loại, ngoại trừ kết nối đang drain theo grace period đã định. Tiêu chí cần phù hợp với chính sách giữ kết nối của hệ thống.

## 12. Ví dụ: failover dịch vụ đặt hàng giữa hai vùng

Giả sử dịch vụ đặt hàng chạy active-passive. Vùng A đang phục vụ; vùng B có ứng dụng standby và database replica. Load balancer toàn cục chuyển traffic khi vùng A không còn đáp ứng. Mục tiêu minh họa là khôi phục luồng tạo đơn trong 60 giây và không mất giao dịch đã xác nhận theo RPO đã được nghiệp vụ phê duyệt.

Nhóm chuẩn bị:

- Synthetic probe chạy liên tục từ nhiều điểm quan sát, thực hiện luồng tạo đơn bằng tenant kiểm thử.
- Mỗi logical operation có idempotency key và transaction marker.
- Dashboard ghi health probe, backend state, traffic share, database lag, queue depth và SLI.
- Đồng hồ được đồng bộ; mỗi sự kiện có run ID và correlation ID.
- Vùng B đã được xác nhận đủ capacity và có runbook promote/fencing.

Kịch bản dừng kết nối tới vùng A trong môi trường thử nghiệm. Giả sử các mốc quan sát được là:

| Mốc | Thời điểm tương đối | Diễn giải |
|---|---:|---|
| Fault bắt đầu \(t_0\) | 0 giây | Mất kết nối vùng A theo kịch bản |
| Probe đầu tiên thấy lỗi \(t_o\) | 2 giây | Synthetic probe timeout |
| Detector xác nhận unhealthy \(t_d\) | 8 giây | Đạt failure threshold |
| Controller quyết định failover \(t_a\) | 10 giây | Đủ điều kiện promote vùng B |
| Routing update bắt đầu \(t_p\) | 12 giây | Chính sách traffic được cập nhật |
| Request mới đi đến B \(t_s\) | 19 giây | Traffic đã chuyển ở điểm quan sát |
| Giao dịch tạo đơn thành công ổn định \(t_u\) | 27 giây | User-facing SLI trở lại tiêu chí |

Các mốc trên là ví dụ minh họa. Kết quả cho thấy traffic switch mất 19 giây, nhưng người dùng cần 27 giây để hoàn tất lại thao tác ổn định. Nhóm tiếp tục đối chiếu transaction marker và replica lag để đánh giá RPO. Nếu có đơn đã được xác nhận ở vùng A nhưng không có ở vùng B, bài thử chưa đạt correctness dù thời gian phục hồi người dùng thấp hơn 60 giây.

Sau đó, nhóm kiểm tra vùng A quay lại. Không đưa vùng A vào pool ngay khi network phục hồi. Trước tiên cần xác minh node cũ bị fencing, dữ liệu được đồng bộ, không còn quyền ghi kép, readiness đạt và traffic được tăng dần theo chính sách. Failback được đo như một sự kiện riêng.

## 13. Các chỉ số cần quan sát

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Detection | Probe interval, timeout, failure threshold, detection time | Hệ thống nhận biết lỗi nhanh và ổn định đến đâu? |
| Routing | Backend unhealthy time, config propagation, traffic share, destination ID | Request mới chuyển sang đích thay thế lúc nào? |
| Client | Request success, timeout, retry, connection reset, latency p95/p99 | Người dùng chịu tác động bao lâu và ở mức nào? |
| Capacity | CPU, memory, pool, queue, network, saturation | Đích mới có đủ khả năng nhận traffic không? |
| Data | Replica lag, transaction marker, duplicate/missing record, quorum | Dữ liệu sau failover có đúng không? |
| Recovery | User recovery time, RTO, RPO, drain time, failback time | Dịch vụ và dữ liệu đã phục hồi theo mục tiêu chưa? |
| Stability | Flapping count, false positive, false negative, repeated failover | Cơ chế phát hiện có ổn định không? |

Phân rã theo endpoint, zone, backend, loại client và nhóm người dùng khi cần. Không đưa request ID hoặc user ID làm nhãn metric có cardinality cao; dùng log/trace để truy vết chi tiết.

## 14. Quy trình đánh giá và báo cáo

1. **Chọn luồng và mục tiêu:** xác định chức năng cần bảo vệ, SLI/SLO, RTO/RPO và phạm vi lỗi.
2. **Mô tả kiến trúc failover:** active-passive/active-active, detector, controller, routing, data replication và fencing.
3. **Định nghĩa các mốc:** fault start, observation, detection, decision, routing update, traffic switch và user recovery.
4. **Chuẩn bị baseline:** xác minh dependency, replica, quorum, queue, capacity, probe và dữ liệu.
5. **Thiết lập phép đo:** run ID, timestamp, backend/zone ID, operation marker, log, metric, trace và probe.
6. **Tiêm lỗi có kiểm soát:** bắt đầu với một fault, ghi chính xác target và thời điểm.
7. **Quan sát traffic:** đo request cuối đến đích lỗi và request đầu đến đích thay thế; theo dõi connection drain.
8. **Đối soát dữ liệu:** kiểm tra giao dịch, retry, duplicate, missing record, replication lag và backlog.
9. **Khôi phục và failback:** xác minh node cũ an toàn trước khi nhận traffic lại; đo riêng thời gian hội tụ.
10. **Kết luận:** so sánh với SLO/RTO/RPO, nêu sai lệch, false detection, giới hạn và hành động khắc phục.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn luồng và SLO/RTO/RPO] --> B[Thiết kế detector và routing]
    B --> C[Định nghĩa mốc thời gian]
    C --> D[Đo baseline và xác nhận replica]
    D --> E[Tiêm fault]
    E --> F[Quan sát detection và failover decision]
    F --> G[Đo traffic propagation và user recovery]
    G --> H[Đối soát dữ liệu và backlog]
    H --> I[Kiểm tra failback và báo cáo]
```

## 15. Những sai lầm thường gặp

- **Đồng nhất health check xanh với trải nghiệm tốt:** endpoint probe có thể khỏe trong khi giao dịch người dùng thất bại.
- **Dùng một probe cho mọi quyết định:** liveness, readiness, dependency và user-facing SLI có mục tiêu khác nhau.
- **Chọn timeout không dựa trên latency thực tế:** ngưỡng quá nhạy gây false positive; quá lỏng làm failover chậm.
- **Không chống flapping:** backend liên tục bị loại và đưa lại, làm routing và capacity dao động.
- **Chỉ đo lúc controller ra quyết định:** traffic có thể tiếp tục đi đến đích cũ do propagation, DNS cache hoặc connection reuse.
- **Coi TTL DNS là thời gian hội tụ:** client và resolver có thể giữ cache hoặc kết nối lâu hơn.
- **Không kiểm tra kết nối dài hạn:** request đang xử lý có thể bị reset hoặc tiếp tục đến backend lỗi.
- **Promote database mà không fencing primary cũ:** có nguy cơ split-brain và ghi kép.
- **Chuyển toàn bộ traffic sang vùng chưa đủ capacity:** failover tạo overload mới.
- **Đưa node trở lại pool ngay khi process chạy:** node có thể chưa đồng bộ dữ liệu hoặc warm-up xong.
- **Chỉ kiểm tra availability:** bỏ sót dữ liệu mất/trùng và RPO không đạt.
- **Gộp failover và failback:** hai quá trình có điều kiện và rủi ro khác nhau, cần đo riêng.

## 16. Tiêu chí hoàn tất

Một bài kiểm thử phát hiện lỗi và thời điểm chuyển traffic chỉ nên kết thúc khi:

1. Các loại probe và vai trò của chúng được định nghĩa rõ.
2. Timeout, threshold, hysteresis và điều kiện unhealthy/healthy có thể giải thích và đo được.
3. Các mốc phát hiện, quyết định, routing propagation, traffic switch và user recovery được ghi lại.
4. Bằng chứng traffic thực tế cho thấy request mới đi đến đích phù hợp sau failover.
5. Connection drain, retry và session reconnect không tạo tác dụng phụ sai.
6. Đích thay thế đủ capacity và dữ liệu đạt yêu cầu consistency/RPO.
7. RTO được đánh giá theo tiêu chí phục hồi đã thống nhất, không chỉ theo thời điểm đổi route.
8. Failback được thực hiện sau khi node cũ an toàn, dữ liệu đồng bộ và quyền ghi được kiểm soát.
9. False positive, false negative, flapping và giới hạn telemetry được ghi nhận.
10. Run ID, timestamp, cấu hình, log/metric/trace, transaction marker và hành động khắc phục được lưu đủ để xem xét lại.

Phát hiện lỗi và chuyển lưu lượng là hai phần liên tiếp nhưng khác nhau của failover. Khi đo riêng thời điểm tín hiệu xuất hiện, detector xác nhận, controller quyết định, routing hội tụ và người dùng hoàn tất lại thao tác, nhóm có thể xác định chính xác độ trễ nằm ở đâu. Kết hợp bằng chứng traffic thực tế với capacity, consistency và RTO/RPO giúp chứng minh failover đã khôi phục chức năng nghiệp vụ, thay vì chỉ thay đổi trạng thái của một thành phần hạ tầng.
