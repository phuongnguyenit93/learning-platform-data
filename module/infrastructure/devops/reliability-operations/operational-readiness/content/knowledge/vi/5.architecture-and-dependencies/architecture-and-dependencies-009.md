# Đối chiếu kiến trúc với mục tiêu chất lượng và khả năng khôi phục

Một kiến trúc dịch vụ chỉ được xem là phù hợp khi cách các thành phần được tổ chức có thể đáp ứng mục tiêu chất lượng và phục hồi đã xác định. Sơ đồ có nhiều replica, nhiều vùng hoặc nhiều lớp cache chưa tự chứng minh dịch vụ có độ tin cậy cao. Nhóm cần chỉ ra mỗi quyết định kiến trúc hỗ trợ thuộc tính chất lượng nào, giới hạn nào đang tồn tại, lỗi có thể lan truyền ra sao và bằng chứng nào xác nhận hệ thống có thể phục hồi.

Trong đánh giá sẵn sàng vận hành, việc đối chiếu này nối ba nhóm thông tin: nhu cầu và SLI/SLO của dịch vụ, kiến trúc cùng các phụ thuộc thực tế, và khả năng khôi phục khi thành phần hoặc cả môi trường gặp sự cố. Kết quả cần giúp người review trả lời được liệu thiết kế hiện tại có đáp ứng mức dịch vụ mong muốn trong điều kiện bình thường, khi tải tăng và khi xảy ra lỗi hay không.

## 1. Bắt đầu từ mục tiêu chất lượng

Trước khi đánh giá một lựa chọn kiến trúc, cần xác định dịch vụ phải bảo đảm điều gì cho người dùng. Các mục tiêu thường gặp gồm:

- **Availability:** người dùng có thể thực hiện giao dịch hoặc sử dụng chức năng khi cần.
- **Latency:** request hoàn thành trong thời gian chấp nhận được, thường được theo dõi bằng percentile như p95 hoặc p99.
- **Throughput và capacity:** dịch vụ xử lý được lưu lượng dự kiến, đỉnh tải và tăng trưởng mà không vượt giới hạn.
- **Durability:** dữ liệu đã được xác nhận ghi nhận được bảo vệ khỏi mất mát trong phạm vi cam kết.
- **Correctness và consistency:** kết quả nghiệp vụ đúng và dữ liệu nhất quán theo mô hình mà chức năng yêu cầu.
- **Freshness:** dữ liệu hoặc sự kiện được cập nhật trong khoảng thời gian phù hợp.
- **Security và recoverability:** dữ liệu, quyền truy cập được bảo vệ; dịch vụ và dữ liệu có thể khôi phục trong giới hạn đã xác định.

Không phải mọi dịch vụ đều cần cùng mức mục tiêu. Một hệ thống xử lý thanh toán có yêu cầu nghiêm ngặt về tính đúng đắn và khả năng đối soát; một dịch vụ phân tích có thể chấp nhận dữ liệu trễ hơn nhưng cần xử lý được backlog lớn. Mục tiêu phải xuất phát từ hành trình người dùng, mức độ quan trọng, yêu cầu hợp đồng và chi phí vận hành.

### Làm rõ SLI/SLO trước khi chọn kiến trúc

Với mỗi mục tiêu, cần có SLI đo được và SLO định lượng. Ví dụ:

| Thuộc tính | Ví dụ SLI | Câu hỏi kiến trúc cần trả lời |
|---|---|---|
| Availability | Tỷ lệ request hợp lệ thành công trong cửa sổ 30 ngày | Có điểm lỗi đơn nào trên đường đi của request? Có thể cô lập hoặc chuyển vùng khi lỗi không? |
| Latency | Tỷ lệ request hoàn thành dưới ngưỡng hoặc p95/p99 | Thành phần nào tạo độ trễ? Có queue, network hop hoặc retry làm tăng tail latency không? |
| Throughput | Request hoặc message xử lý mỗi giây | Thành phần nào là bottleneck? Có thể scale ngang và phân bổ tải không? |
| Durability | Tỷ lệ giao dịch được lưu bền vững theo định nghĩa | Khi node hoặc vùng mất, dữ liệu đã xác nhận có còn không? |
| Freshness | Tỷ lệ sự kiện được xử lý trong giới hạn tuổi dữ liệu | Backlog tăng thì thời gian xử lý hết hàng đợi là bao lâu? |
| Recovery | Thời gian khôi phục và lượng dữ liệu mất trong diễn tập | Có backup, restore, failover và quy trình vận hành đã thử chưa? |

SLI cần nêu rõ mẫu số, phạm vi, nguồn dữ liệu và cách loại trừ. Ví dụ, availability theo request khác với availability theo thời gian; một health check thành công không chứng minh toàn bộ giao dịch nghiệp vụ hoạt động. SLO cần có cửa sổ đánh giá, owner và hành động khi mục tiêu bị đe dọa.

## 2. Lập ma trận truy vết từ mục tiêu đến quyết định kiến trúc

Nhóm nên lập một ma trận để nối từng mục tiêu chất lượng với thành phần, quyết định thiết kế, failure mode và bằng chứng. Việc này tránh tình trạng kiến trúc được mô tả bằng danh sách công nghệ nhưng không giải thích được chúng giải quyết yêu cầu nào.

| Mục tiêu | Quyết định kiến trúc thường gặp | Rủi ro cần kiểm tra | Bằng chứng phù hợp |
|---|---|---|---|
| Availability | Replica, load balancing, health check, multi-zone, failover | Các replica cùng failure domain; health check không phản ánh chức năng; failover không hoạt động | Sơ đồ failure domain, kiểm thử mất node/vùng, kết quả failover, SLI sau chuyển đổi |
| Latency | Cache, placement gần người dùng, connection pool, async processing | Cache stale, cache stampede, pool cạn, queue tạo trễ | p95/p99 theo luồng, load test, cache metrics, queue lag |
| Throughput | Horizontal scaling, partitioning, sharding, queue, autoscaling | Hot partition, giới hạn downstream, scale chậm, quota | Load test, capacity model, saturation metrics, kiểm thử burst |
| Durability | Replication, transaction log, backup, object versioning | Replication đồng bộ lỗi hoặc xóa nhầm lan rộng; backup không khôi phục được | Kết quả restore, kiểm tra consistency, backup report, diễn tập mất dữ liệu |
| Correctness/consistency | Transaction boundary, idempotency, outbox, reconciliation | Giao dịch một phần, event trùng, cập nhật sai thứ tự, dữ liệu lệch | Contract test, invariant check, đối soát và diễn tập replay |
| Freshness | Event streaming, CDC, consumer scaling, cache invalidation | Consumer lag, event bị kẹt, thứ tự sự kiện, invalidation thất bại | Lag dashboard, freshness SLI, kiểm thử backlog và replay |
| Recovery | Backup, replication, standby, IaC, runbook, automation | RTO/RPO không đạt; phụ thuộc khôi phục cũng lỗi; thao tác thủ công không khả thi | Restore/DR drill, đo RTO/RPO, bằng chứng quyền truy cập và runbook |

Ma trận cần phản ánh thiết kế thực tế. Nếu một mục tiêu không có quyết định kiến trúc hoặc kiểm soát tương ứng, đó là khoảng trống cần làm rõ. Nếu một thành phần được đưa vào chỉ vì “best practice”, nhóm vẫn cần chứng minh nó có ích trong ngữ cảnh tải, dữ liệu và rủi ro cụ thể.

## 3. Đối chiếu kiến trúc availability và fault tolerance

Availability đầu cuối phụ thuộc vào toàn bộ đường đi của giao dịch. Một ứng dụng có ba replica vẫn có thể không phục vụ được nếu tất cả cùng phụ thuộc vào một database không có phương án dự phòng, một DNS resolver hoặc một identity provider duy nhất.

### Tìm điểm lỗi đơn và failure domain

Đọc sơ đồ theo từng luồng nghiệp vụ và đánh dấu:

- Thành phần bắt buộc phải hoạt động để hoàn thành giao dịch.
- Thành phần dùng chung giữa nhiều dịch vụ hoặc nhiều vùng.
- Node, rack, zone, region, tài khoản cloud, control plane và tuyến mạng có thể tạo failure domain.
- Điểm mà khi lỗi sẽ làm mọi replica cùng mất khả năng phục vụ.
- Phụ thuộc quản trị cần thiết để triển khai, mở rộng, cấp secret hoặc khôi phục.

Hai replica chỉ tạo dự phòng khi lỗi của một replica không đồng thời làm lỗi replica còn lại và hệ thống có thể định tuyến lưu lượng đến phần còn hoạt động. Nếu hai replica nằm cùng node hoặc cùng vùng, chúng vẫn có thể chịu chung sự cố. Cần xác minh placement, anti-affinity, topology spread, network path, storage và control plane.

### Tính availability theo chuỗi phụ thuộc

Với các thành phần nối tiếp và giả định độc lập, availability đầu cuối có thể được ước lượng bằng tích availability của các thành phần. Ví dụ, nếu một luồng cần ba thành phần nối tiếp có availability lần lượt 99,9%, 99,95% và 99,9%, availability lý thuyết của chuỗi xấp xỉ:

\[
0{,}999 \times 0{,}9995 \times 0{,}999 \approx 99{,}75\%
\]

Đây chỉ là mô hình đơn giản. Các thành phần thường có lỗi tương quan, dự phòng, cache, retry hoặc chế độ suy giảm nên phép nhân không thể thay thế phép đo đầu cuối. Dùng phép tính để phát hiện mục tiêu không tương thích, sau đó xác minh bằng telemetry và thử nghiệm.

### Kiểm tra cơ chế dự phòng

- **Load balancing:** kiểm tra health check có phát hiện đúng lỗi, thời gian loại node lỗi và hành vi khi tất cả backend đều không khỏe.
- **Redundancy:** xác nhận replica được phân bố qua failure domain độc lập và có đủ năng lực khi một phần hệ thống mất.
- **Failover:** kiểm tra trigger, thời gian chuyển đổi, cách tránh split-brain và cách quay lại trạng thái bình thường.
- **Circuit breaker và bulkhead:** kiểm tra ngưỡng, thời gian mở/đóng, cô lập pool và cảnh báo khi circuit mở.
- **Graceful degradation:** xác định chức năng nào có thể suy giảm, dữ liệu nào được phép dùng cache và chức năng nào phải fail closed.
- **Health check:** phân biệt liveness, readiness và kiểm tra nghiệp vụ; tránh để health check phụ thuộc quá nhiều vào một thành phần khiến toàn bộ instance bị loại khi chỉ một chức năng phụ trợ lỗi.

Không nên chỉ kiểm tra rằng cấu hình dự phòng tồn tại. Cần thử mất node, mất kết nối, lỗi phụ thuộc và tình huống failover trong môi trường phù hợp; ghi lại thời gian phát hiện, thời gian chuyển đổi và ảnh hưởng đến SLI.

## 4. Đối chiếu latency, throughput và capacity

Một kiến trúc đáp ứng được tải trung bình vẫn có thể thất bại khi traffic tăng đột biến hoặc một phụ thuộc chậm. Đánh giá cần xem xét cả độ trễ, năng lực xử lý và mức sử dụng tài nguyên.

### Phân tích đường đi của request

Với một giao dịch quan trọng, phân rã latency theo các thành phần: gateway, xác thực, service call, database, queue, serialization và network. Distributed tracing giúp xác định span nào chiếm thời gian, nhưng cần kiểm tra sampling để không bỏ lỡ lỗi hiếm hoặc request chậm.

Xem xét:

- Số lượng network hop và lời gọi đồng bộ trên critical path.
- Timeout của từng tầng so với deadline đầu cuối.
- Retry có làm tăng p95/p99 hoặc tạo tải khuếch đại không.
- Connection pool, thread pool, worker và queue có giới hạn phù hợp không.
- Cache hit ratio, cache invalidation, dữ liệu stale và cache stampede.
- Database query, lock contention, index, IOPS và giới hạn kết nối.

### Kiểm tra khả năng mở rộng

Horizontal scaling chỉ hữu ích khi thành phần có thể chạy song song, dữ liệu được phân vùng hợp lý và phụ thuộc downstream chịu được tải tăng. Cần xác định bottleneck thực tế, thời gian autoscaling, giới hạn quota và hành vi khi scale đến ngưỡng tối đa.

Load test nên mô phỏng lưu lượng bình thường, giờ cao điểm, burst, tăng trưởng dự kiến và trường hợp mất một phần năng lực. Đo latency theo percentile, throughput, error rate, saturation, queue lag và tác động đến các tenant khác. Với tài nguyên dùng chung, kiểm tra noisy neighbor và quota của từng dịch vụ.

## 5. Đối chiếu kiến trúc dữ liệu với durability và consistency

Khả năng phục hồi của dịch vụ phụ thuộc nhiều vào cách dữ liệu được ghi, sao chép, lưu giữ và đối soát. Replica dữ liệu giúp tăng khả năng tiếp tục phục vụ, nhưng không phải bản sao lưu độc lập trong mọi tình huống.

### Replication không thay thế backup

Replication có thể giúp tiếp tục phục vụ khi node hoặc vùng lỗi, nhưng thay đổi sai, xóa nhầm, mã hóa dữ liệu bởi ransomware hoặc lỗi logic có thể được sao chép sang replica. Backup có lịch sử và chính sách lưu giữ độc lập giúp phục hồi về trạng thái trước sự cố, nếu bản backup còn nguyên và có thể restore.

Nhóm cần phân biệt:

- **Replication:** duy trì bản sao dữ liệu để hỗ trợ tính sẵn sàng hoặc giảm mất dữ liệu khi hỏng phần cứng/vùng.
- **Backup:** tạo bản sao phục hồi có điểm thời gian, chính sách retention và quyền bảo vệ riêng.
- **Snapshot:** ảnh chụp trạng thái tại thời điểm nhất định; tính nhất quán phụ thuộc cơ chế snapshot và workload.
- **Archive:** lưu trữ dài hạn, thường tối ưu chi phí và có thể có thời gian truy xuất dài.

Đối với database, cần xác định transaction log, consistency point, backup full/incremental, encryption key, quyền truy cập, vị trí lưu trữ và cách restore. Đối với object storage, xem xét versioning, retention lock hoặc cơ chế chống xóa theo yêu cầu. Đối với event stream, xác định retention, offset, schema compatibility và khả năng replay an toàn.

### Xác định mô hình consistency

Một số luồng cần strong consistency hoặc transaction để bảo vệ tính đúng đắn, ví dụ ghi nhận số dư hoặc trạng thái thanh toán. Một số luồng có thể chấp nhận eventual consistency, ví dụ cập nhật chỉ mục tìm kiếm hoặc báo cáo phân tích. Nhóm phải ghi rõ mức nhất quán được yêu cầu và trạng thái mà người dùng nhìn thấy trong khoảng trễ.

Khi dùng event-driven architecture, cần xử lý giao nhận lặp, thứ tự sự kiện, consumer retry, dead-letter queue và idempotency. Mẫu outbox có thể giúp đồng bộ việc ghi dữ liệu nghiệp vụ với việc phát sự kiện; tuy nhiên vẫn cần theo dõi publisher, xử lý message trùng và đối soát downstream.

## 6. Thiết kế khả năng khôi phục từ RTO và RPO

**RTO (Recovery Time Objective)** là khoảng thời gian mục tiêu tối đa để khôi phục dịch vụ sau gián đoạn theo định nghĩa đã thống nhất. **RPO (Recovery Point Objective)** là khoảng thời gian dữ liệu tối đa có thể mất, tính ngược từ thời điểm sự cố theo mô hình khôi phục.

Hai mục tiêu này cần xuất phát từ tác động nghiệp vụ. Nếu quy trình đặt hàng chỉ có thể gián đoạn 30 phút và có thể chấp nhận mất tối đa 5 phút dữ liệu đã ghi, nhóm có thể đặt RTO 30 phút và RPO 5 phút làm mục tiêu thiết kế. Các con số này chỉ là ví dụ; owner nghiệp vụ và người chịu trách nhiệm dữ liệu cần xác nhận.

RTO/RPO không phải kết quả tự động có được từ cấu hình replication. Nhóm phải chứng minh thời gian phát hiện, quyết định, chuyển đổi, khôi phục dữ liệu, xác minh và mở lại traffic nằm trong mục tiêu. RPO cũng cần được đo bằng dữ liệu thực tế có thể mất, không chỉ bằng chu kỳ chạy backup trên lịch.

### Ánh xạ mục tiêu phục hồi sang lựa chọn kiến trúc

| Chiến lược | Mô tả | RTO/RPO tương đối | Đánh đổi chính |
|---|---|---|---|
| Backup and restore | Khôi phục hạ tầng và dữ liệu từ backup sau sự cố | Thường dài hơn; RPO phụ thuộc tần suất backup và log | Chi phí thấp hơn nhưng cần thời gian provision, restore và xác minh |
| Pilot light | Duy trì một phần nền tảng cốt lõi ở môi trường dự phòng, mở rộng khi cần | Nhanh hơn backup/restore; vẫn cần thời gian scale và đồng bộ | Tốn chi phí duy trì thành phần nền tảng và kiểm tra cấu hình |
| Warm standby | Môi trường dự phòng chạy ở năng lực thấp hơn, dữ liệu được đồng bộ | Thường nhanh hơn pilot light | Chi phí thường trực cao hơn; cần quản lý drift và capacity khi chuyển tải |
| Hot standby / active-passive | Môi trường dự phòng gần như sẵn sàng, chuyển đổi khi môi trường chính lỗi | Có thể rất ngắn nếu failover được tự động hóa và dữ liệu đồng bộ phù hợp | Chi phí cao, cần chống split-brain và kiểm thử failover thường xuyên |
| Active-active | Nhiều vùng cùng xử lý traffic | Có thể duy trì phục vụ khi một vùng lỗi; RPO phụ thuộc mô hình dữ liệu | Phức tạp về consistency, routing, xung đột ghi và vận hành |

Các mức RTO/RPO chỉ mang tính tương đối, không phải bảo đảm của từng chiến lược. Cùng một kiến trúc active-active vẫn có thể mất dữ liệu hoặc gián đoạn nếu thiết kế định tuyến, đồng bộ, quorum hoặc phụ thuộc chung không phù hợp. Cần đo bằng diễn tập thực tế.

### Xây dựng kế hoạch khôi phục

Kế hoạch cần xác định:

1. Sự kiện kích hoạt và tiêu chí tuyên bố disaster hoặc chuyển sang quy trình khôi phục.
2. Người có quyền quyết định, incident commander, nhóm kỹ thuật và kênh liên lạc.
3. Thứ tự khôi phục các phụ thuộc và dịch vụ theo thứ tự ưu tiên nghiệp vụ.
4. Nguồn backup, điểm khôi phục, khóa mã hóa, secret, cấu hình và quyền truy cập cần thiết.
5. Cách provision hạ tầng, restore dữ liệu, chuyển traffic và kiểm tra tính nhất quán.
6. Cách xác minh dịch vụ và dữ liệu trước khi mở lại toàn bộ traffic.
7. Cách xử lý dữ liệu phát sinh trong thời gian gián đoạn và đồng bộ lại hai môi trường.
8. Điều kiện quay lại môi trường chính, đóng sự cố và cập nhật hồ sơ.

Runbook cần đủ chi tiết để người trực có thể thực hiện, kể cả khi người thiết kế hệ thống không có mặt. Nếu khôi phục cần quyền truy cập chỉ một cá nhân nắm giữ, secret không có bản sao an toàn hoặc tài liệu nằm trong hệ thống đang bị mất, mục tiêu RTO có thể không thực tế.

## 7. Kiểm tra backup, restore và disaster recovery

Một báo cáo backup thành công chỉ cho biết tác vụ tạo bản sao đã hoàn tất theo hệ thống báo cáo. Nó không chứng minh bản sao có thể giải mã, dữ liệu nhất quán hoặc dịch vụ có thể khởi động từ trạng thái đã restore.

Chương trình kiểm chứng nên bao gồm:

- Kiểm tra backup gần nhất, retention, encryption, quyền xóa và khả năng truy cập khi môi trường chính bị xâm phạm.
- Thử restore định kỳ vào môi trường cô lập, xác minh dữ liệu, schema, quyền và tính nhất quán.
- Đo thời gian thực tế từ lúc bắt đầu khôi phục đến khi dịch vụ đạt tiêu chí phục vụ.
- Kiểm tra các phụ thuộc cần thiết để restore: KMS, secret manager, DNS, image registry, package repository và IaC state.
- Thử khôi phục một phần và toàn bộ theo các kịch bản lỗi khác nhau.
- Xác minh dữ liệu sau restore bằng checksum, invariant nghiệp vụ, đối soát hoặc truy vấn kiểm tra.
- Lưu kết quả, vấn đề gặp phải, thời gian, người thực hiện và hành động khắc phục.

Diễn tập DR nên tăng dần mức độ: tabletop để xác nhận vai trò và quyết định; thử restore một thành phần; chuyển đổi một vùng trong môi trường kiểm thử; sau đó mới xem xét diễn tập production có kiểm soát theo chính sách. Mỗi bài tập cần có phạm vi, điều kiện dừng, giám sát và phương án quay lại.

## 8. Đối chiếu bảo mật và khả năng phục hồi

Khả năng phục hồi không thể tách rời bảo mật. Một kiến trúc khôi phục nhanh nhưng để lộ dữ liệu, sử dụng quyền quá rộng hoặc không bảo vệ backup khỏi xóa trái phép không đáp ứng yêu cầu vận hành an toàn.

Kiểm tra các điểm sau:

- Backup được mã hóa khi truyền và khi lưu; khóa mã hóa có thể truy cập trong kịch bản DR nhưng được bảo vệ khỏi cùng miền lỗi hoặc cùng tài khoản bị xâm phạm.
- Quyền restore, quyền xóa backup và quyền quản trị production được phân tách phù hợp; thao tác nhạy cảm có audit.
- Secret, certificate và identity provider có phương án sử dụng trong môi trường khôi phục; quy trình rotate không làm mất khả năng khởi động.
- Môi trường DR có network policy, firewall, segmentation và kiểm soát truy cập tương đương yêu cầu.
- Bản backup và image triển khai được kiểm tra tính toàn vẹn, nguồn gốc và nguy cơ chứa mã độc.
- Dữ liệu được restore đúng vùng và chính sách lưu trữ; không sao chép dữ liệu nhạy cảm sang môi trường không được phê duyệt.

Nếu kịch bản DR dựa vào một tài khoản quản trị duy nhất hoặc một hệ thống identity đang nằm trong vùng lỗi, nhóm cần thiết kế quyền truy cập khẩn cấp được kiểm soát, có audit và được thử trước.

## 9. Sơ đồ tham chiếu cho kiến trúc có vùng dự phòng

Sơ đồ sau minh họa một dịch vụ chạy ở vùng chính, sao chép dữ liệu sang vùng dự phòng và có backup tách biệt. Đây là mô hình khái niệm; cách đồng bộ và chuyển đổi cần phù hợp với công nghệ và yêu cầu consistency thực tế.

```mermaid
flowchart TB
    U[Người dùng] --> G[Global DNS / Traffic Manager]
    G --> P[Region A - Primary]
    G -. failover .-> S[Region B - Standby]
    subgraph Primary[Region A]
        P --> A[Service instances]
        A --> D[(Primary database)]
        A --> Q[Queue / workers]
    end
    subgraph Standby[Region B]
        S --> B[Standby service instances]
        B --> R[(Replica database)]
    end
    D == replication ==> R
    D --> BK[Backup vault - isolated account]
    R --> BK
    BK --> T[Restore test environment]
```

Khi review mô hình, cần xác minh global traffic manager, DNS TTL, chứng thư, network route, secret, quota và khả năng tăng năng lực ở vùng dự phòng. Nếu vùng dự phòng chỉ có một phần capacity, nhóm cần biết mức traffic tối đa có thể tiếp nhận và cách ưu tiên chức năng khi chuyển vùng.

## 10. Kiểm chứng kiến trúc bằng thử nghiệm

Tài liệu thiết kế mô tả ý định; thử nghiệm và telemetry cho biết hệ thống thực sự hành xử thế nào. Các kiểm tra cần bám vào SLI/SLO, failure mode và RTO/RPO.

| Thử nghiệm | Điều cần xác minh | Chỉ số hoặc bằng chứng |
|---|---|---|
| Load test | Hệ thống chịu tải bình thường, đỉnh và burst | Throughput, p95/p99, error rate, saturation, queue lag |
| Dependency failure | Timeout, lỗi hoặc mất kết nối có lan truyền không | SLI đầu cuối, circuit state, retry volume, alert và blast radius |
| Node/zone failure | Replica còn lại có tiếp tục phục vụ không | Thời gian phát hiện, failover, request lỗi và capacity còn lại |
| Database restore | Dữ liệu có thể phục hồi và kiểm chứng không | Restore duration, consistency check, dữ liệu mất so với RPO |
| DR exercise | Toàn bộ dịch vụ có thể khôi phục trong mục tiêu không | RTO/RPO thực tế, các bước thủ công, blocker và runbook |
| Queue backlog/replay | Hệ thống xử lý lại công việc mà không gây trùng hoặc mất dữ liệu không | Consumer lag, drain time, duplicate handling, DLQ và freshness |
| Secret/certificate recovery | Dịch vụ khởi động và kết nối được sau khi khôi phục không | Thời gian cấp quyền, rotate, audit và lỗi xác thực |

Thử nghiệm cần có giới hạn an toàn, giám sát và tiêu chí dừng. Không thực hiện fault injection gây ảnh hưởng production nếu chưa có phê duyệt và phương án bảo vệ phù hợp. Với hệ thống quan trọng, nên diễn tập từng kịch bản nhỏ trước khi thử một sự cố diện rộng.

## 11. Đọc kết quả và xử lý khoảng trống

Khi kết quả thử nghiệm không đạt mục tiêu, nhóm cần xác định nguyên nhân thuộc thiết kế, cấu hình, năng lực, dữ liệu, công cụ hay quy trình. Ví dụ:

- RTO vượt mục tiêu vì cần provision thủ công: tự động hóa IaC hoặc duy trì standby phù hợp.
- RPO vượt mục tiêu vì backup quá thưa: điều chỉnh tần suất backup, log shipping hoặc replication; sau đó thử lại restore.
- Failover làm tăng lỗi do DNS TTL hoặc health check chậm: điều chỉnh routing và kiểm tra end-to-end.
- SLO latency không đạt khi tải cao: tìm bottleneck, giới hạn downstream, tối ưu truy vấn hoặc thay đổi đường đi request.
- Restore thành công nhưng dữ liệu sai nghiệp vụ: bổ sung invariant, đối soát và kiểm tra consistency trước khi mở traffic.
- Vùng dự phòng không đủ capacity: điều chỉnh quota, scale plan hoặc giới hạn mức dịch vụ khi DR.

Mỗi khoảng trống cần có mô tả, tác động, mức độ, owner, thời hạn và bằng chứng cần cung cấp để đóng. Nếu chưa thể khắc phục trước go-live, chuyển thành rủi ro cần người có thẩm quyền chấp nhận theo chính sách. Không thay thế bằng một tuyên bố chung rằng kiến trúc “có HA” hoặc “đã backup”.

## 12. Sử dụng kết quả trong Operational Readiness Review

Trong ORR, nhóm cần trình bày một chuỗi truy vết rõ ràng:

1. Mục tiêu chất lượng và phục hồi đã được thống nhất với owner nghiệp vụ.
2. SLI/SLO, RTO/RPO và phạm vi đo đã được định nghĩa.
3. Quyết định kiến trúc hỗ trợ từng mục tiêu được ghi nhận cùng giả định và giới hạn.
4. Dependency map và failure domain cho thấy ảnh hưởng khi thành phần hoặc vùng lỗi.
5. Bằng chứng load test, failover, backup/restore và DR drill xác nhận hành vi thực tế.
6. Dashboard, alert, runbook, quyền truy cập và người trực có thể thực hiện các bước phát hiện và phục hồi.
7. Rủi ro còn lại, biện pháp giảm thiểu, owner và quyết định chấp nhận được ghi nhận.

Các câu hỏi review quan trọng:

- Kiến trúc có đáp ứng SLO đầu cuối khi tải bình thường và khi mất một thành phần quan trọng không?
- Các replica có nằm trong failure domain độc lập và có đủ capacity khi chuyển tải không?
- Dữ liệu đã xác nhận được bảo vệ thế nào trước lỗi node, lỗi vùng, xóa nhầm và lỗi logic?
- Backup có được restore và kiểm tra dữ liệu theo lịch không?
- RTO/RPO có được đo trong diễn tập với đầy đủ phụ thuộc và người thực hiện không?
- Các mục tiêu có thể đạt khi DNS, identity, KMS, secret manager hoặc công cụ triển khai gặp sự cố không?
- Có runbook, owner, quyền truy cập và kênh escalation cho failover và restore không?
- Những giới hạn nào chưa được xử lý và ai có thẩm quyền chấp nhận chúng?

Bằng chứng nên có nguồn, thời điểm, môi trường, phiên bản kiến trúc và phạm vi thử nghiệm. Một bài test từ trước khi thay đổi topology hoặc database không nhất thiết còn đại diện cho production hiện tại.

## 13. Ví dụ: dịch vụ đặt hàng với RTO và RPO xác định

Một dịch vụ đặt hàng xử lý giao dịch trực tuyến. Owner nghiệp vụ xác định dịch vụ cần khôi phục trong vòng 30 phút sau sự cố nghiêm trọng và dữ liệu đơn hàng đã xác nhận chỉ được phép mất tối đa 5 phút. Nhóm dùng các giá trị này làm RTO 30 phút và RPO 5 phút cho kịch bản DR đã xác định.

Kiến trúc hiện tại có service instance ở hai availability zone, database có replication trong vùng và backup định kỳ sang tài khoản lưu trữ riêng ở vùng khác. Nhóm không kết luận rằng có hai zone và backup là đủ. Họ kiểm tra các kịch bản:

- Mất một instance: load balancer chuyển request sang instance còn lại; capacity vẫn đáp ứng tải dự kiến.
- Mất một zone: database và dịch vụ chuyển sang phần còn lại; nhóm đo thời gian phát hiện và thời gian phục hồi SLI.
- Hỏng dữ liệu do thao tác sai: dùng backup hoặc point-in-time recovery, xác minh đơn hàng và đối soát các giao dịch phát sinh sau điểm khôi phục.
- Mất toàn bộ vùng chính: kích hoạt DR, provision hoặc mở rộng vùng dự phòng, restore/đồng bộ dữ liệu, xác minh consistency rồi chuyển traffic.

Trong diễn tập, nhóm đo thời gian thực tế và phát hiện bước lấy khóa mã hóa từ KMS bị chậm vì quyền truy cập khẩn cấp chưa được chuẩn bị. Tổng thời gian khôi phục vượt 30 phút. Finding được giao cho Platform và Security để thiết kế quyền break-glass có kiểm soát, cập nhật runbook và thử lại. Sau khi thử lại đạt mục tiêu, hồ sơ ORR ghi bằng chứng, phạm vi kịch bản đã kiểm tra và các giới hạn còn lại.

Ví dụ cho thấy mục tiêu RTO/RPO phải được kiểm chứng trên toàn bộ chuỗi khôi phục, gồm cả con người, quyền truy cập, công cụ và phụ thuộc nền tảng.

## 14. Checklist đối chiếu kiến trúc trước go-live

Trước khi trình ORR, hãy kiểm tra:

1. Các thuộc tính chất lượng quan trọng đã được chuyển thành SLI/SLO có thể đo chưa?
2. Mỗi SLO có quyết định kiến trúc và thành phần hỗ trợ được truy vết chưa?
3. Critical path, phụ thuộc trực tiếp/gián tiếp, điểm lỗi đơn và failure domain đã được xác định chưa?
4. Replica, load balancing, health check, failover và capacity khi mất một phần hệ thống đã được kiểm chứng chưa?
5. Latency, throughput, quota, saturation và queue backlog đã được thử dưới tải đại diện chưa?
6. Mô hình consistency, durability, idempotency và xử lý dữ liệu trùng/mất đã rõ chưa?
7. Backup có tách biệt, có retention phù hợp và đã được restore kiểm chứng chưa?
8. RTO/RPO được owner nghiệp vụ chấp thuận và đã đo trong diễn tập chưa?
9. DR runbook bao gồm phụ thuộc, quyền truy cập, secret, KMS, DNS, traffic routing và xác minh dữ liệu chưa?
10. Dashboard, alert, người trực và escalation có hỗ trợ phát hiện và khôi phục không?
11. Các giới hạn, giả định, rủi ro còn lại có owner, thời hạn và người chấp nhận phù hợp không?
12. Bằng chứng còn hiệu lực với kiến trúc, phiên bản và môi trường production dự kiến không?

Đối chiếu kiến trúc với mục tiêu chất lượng và khả năng khôi phục giúp nhóm chuyển từ nhận định “thiết kế có vẻ đủ tốt” sang một kết luận dựa trên SLI/SLO, failure mode và kết quả diễn tập. Khi mỗi mục tiêu có quyết định thiết kế, owner và bằng chứng tương ứng, ORR có cơ sở rõ ràng để quyết định triển khai và bàn giao dịch vụ.
