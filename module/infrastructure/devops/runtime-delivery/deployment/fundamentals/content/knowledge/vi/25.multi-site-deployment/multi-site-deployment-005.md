# Tương thích với độ trễ, sao chép dữ liệu và phụ thuộc dùng chung

Triển khai ứng dụng ở nhiều địa điểm giúp giảm độ trễ cho người dùng ở các khu vực khác nhau và tăng khả năng duy trì dịch vụ khi một site gặp sự cố. Tuy nhiên, nhiều site không tự động tạo ra một hệ thống có tính sẵn sàng cao. Các site cần phối hợp về dữ liệu, phiên bản ứng dụng, định tuyến traffic và những dependency dùng chung. Một site có thể vẫn khỏe về process nhưng không phục vụ được giao dịch vì phải gọi database ở xa, chờ replication hoặc phụ thuộc vào một dịch vụ trung tâm đang gián đoạn.

Khi thiết kế multi-site deployment, cần đánh giá đồng thời ba yếu tố: **độ trễ giữa các địa điểm**, **cách dữ liệu được sao chép và đồng bộ**, và **các dependency nằm ngoài từng site**. Các yếu tố này ảnh hưởng trực tiếp đến trải nghiệm người dùng, tính nhất quán, RTO/RPO và cách failover. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, hiểu các ràng buộc này giúp chọn topology, rollout và phương án phục hồi phù hợp với đặc tính của ứng dụng.

## 1. Multi-site deployment giải quyết vấn đề gì?

Một site có thể là một region cloud, data center, availability zone độc lập hoặc một cụm hạ tầng tại một địa điểm địa lý. Triển khai nhiều site thường hướng đến:

- Giảm network round-trip time bằng cách phục vụ người dùng từ site gần họ.
- Duy trì dịch vụ khi một site hoặc một đường mạng gặp sự cố.
- Phân phối tải và tăng capacity tổng thể.
- Đáp ứng yêu cầu lưu trữ hoặc xử lý dữ liệu theo khu vực.
- Hỗ trợ bảo trì từng site mà không dừng toàn bộ dịch vụ.

Các mục tiêu này có thể xung đột. Phục vụ ghi dữ liệu tại site gần người dùng giúp giảm latency, nhưng nếu cùng một bản ghi được ghi ở nhiều site thì cần xử lý xung đột. Dùng một database primary ở một site giúp đơn giản hóa write ownership, nhưng các site còn lại phải chịu latency khi ghi qua mạng liên vùng.

Vì vậy, cần xác định mục tiêu ưu tiên cho từng workload: latency thấp, consistency mạnh, khả năng tiếp tục ghi khi mất liên lạc giữa các site, hay khả năng phục hồi với RPO gần bằng không. Không có một topology duy nhất tối ưu cho mọi ứng dụng.

## 2. Các topology nhiều site phổ biến

### Active-passive

Một site chính phục vụ traffic, site dự phòng được duy trì ở trạng thái sẵn sàng hoặc warm standby. Dữ liệu được sao chép từ site chính sang site dự phòng. Khi site chính không thể phục vụ, hệ thống chuyển traffic và có thể promote database hoặc dịch vụ dự phòng.

Ưu điểm là write ownership tương đối rõ và ít xung đột dữ liệu hơn. Hạn chế là site dự phòng có thể chưa được kiểm chứng dưới tải thực tế, thời gian failover phụ thuộc vào việc promote dữ liệu và chuyển routing, còn capacity dự phòng có thể chưa đủ nếu chỉ chạy ở mức tối thiểu.

### Active-active

Nhiều site cùng nhận traffic và xử lý request. Mô hình này có thể giảm latency và tận dụng capacity tại nhiều khu vực. Tuy nhiên, dữ liệu ghi đồng thời, cache, session, queue và dependency dùng chung cần có semantics rõ ràng.

Active-active không nhất thiết có nghĩa mọi dữ liệu đều được ghi tự do ở mọi site. Có thể chia write ownership theo tenant, region, account hoặc loại dữ liệu để giảm xung đột.

### Read-local, write-home

Người dùng đọc dữ liệu từ bản sao gần nhất, nhưng các thao tác ghi được gửi về site hoặc shard sở hữu dữ liệu. Mô hình này giảm latency cho read nhưng write có thể chậm hơn do round trip liên vùng. Read replica cũng có thể bị trễ, vì vậy consumer phải chấp nhận stale read hoặc chuyển sang nguồn authoritative khi cần đọc sau ghi.

### Sharded hoặc regional ownership

Dữ liệu được phân chia theo tenant, region hoặc một khóa nghiệp vụ. Mỗi shard có site hoặc nhóm site chịu trách nhiệm ghi. Cách này giúp giảm xung đột và giữ dữ liệu gần nơi sử dụng, nhưng yêu cầu routing nhất quán, quy trình di chuyển shard và khả năng xử lý khi site sở hữu shard bị lỗi.

| Topology | Đặc điểm | Điểm cần cân nhắc |
|---|---|---|
| Active-passive | Một site phục vụ chính, site khác dự phòng | RPO, thời gian promote và capacity standby |
| Active-active | Nhiều site cùng phục vụ | Conflict resolution, consistency và shared dependencies |
| Read-local/write-home | Read gần người dùng, write về site sở hữu | Write latency và replication lag |
| Sharded/regional ownership | Mỗi vùng sở hữu một phần dữ liệu | Routing, shard migration và failover theo shard |

## 3. Độ trễ liên vùng và ngân sách latency

Mỗi lời gọi đồng bộ qua mạng liên vùng thêm round-trip time (RTT) vào thời gian xử lý. Một request có thể đi qua gateway, service A, service B và database; nếu mỗi bước lại gọi một site xa, tổng latency có thể tăng nhanh.

Khi phân tích latency, cần tách:

- Thời gian xử lý CPU tại service.
- Thời gian chờ connection, DNS và TLS.
- Network RTT giữa client và site.
- Network RTT giữa các service hoặc database ở các site khác nhau.
- Thời gian chờ replication hoặc quorum.
- Thời gian retry và backoff.

Ví dụ, một API có ngân sách p95 là 300 ms. Nếu mỗi request thực hiện ba lời gọi đồng bộ liên vùng, mỗi lần mất 70 ms RTT, riêng phần round trip đã tiêu tốn khoảng 210 ms trước khi tính xử lý ứng dụng. Nếu một lời gọi bị retry, ngân sách có thể bị vượt.

Các cách giảm latency:

- Đặt service và dependency thường xuyên gọi nhau cùng site khi có thể.
- Giữ request path ngắn, hạn chế chuỗi lời gọi đồng bộ qua region.
- Dùng cache gần người dùng cho dữ liệu có thể chấp nhận stale.
- Gom nhiều thao tác thành batch hoặc xử lý bất đồng bộ nếu phù hợp.
- Dùng connection pooling và tái sử dụng kết nối an toàn.
- Đặt timeout theo ngân sách tổng, tránh mỗi hop tự đặt timeout quá dài.
- Truyền deadline qua các service để dependency không tiếp tục xử lý sau khi caller đã hết thời gian.

Không nên tối ưu latency bằng cách bỏ qua xác minh dữ liệu hoặc giảm consistency mà không đánh giá tác động nghiệp vụ.

## 4. Locality của ứng dụng và dependency

Một site chỉ đem lại lợi ích latency nếu các thành phần quan trọng của request path cũng ở gần. Nếu frontend/API chạy tại site A nhưng mọi request đều gọi database, identity provider hoặc message broker ở site B, người dùng vẫn chịu độ trễ liên vùng.

Nên lập bản đồ dependency theo site:

- Service nào chạy tại từng site?
- Database hoặc shard nào là authoritative?
- Cache có local hay được chia sẻ?
- Message broker và consumer được đặt ở đâu?
- Identity, authorization và key management có endpoint gần không?
- DNS, service discovery, configuration và secrets có phụ thuộc một control plane trung tâm không?
- Observability pipeline có thể nhận telemetry khi một site bị cô lập không?

Các dependency đồng bộ nằm trên critical path cần được ưu tiên về locality. Với dependency không thể đặt tại mỗi site, cần đo latency thực tế và xác định hành vi khi kết nối liên vùng bị gián đoạn.

## 5. Sao chép dữ liệu đồng bộ và bất đồng bộ

Replication giữ dữ liệu giữa các site gần nhau theo một cơ chế được định nghĩa.

**Synchronous replication** thường chỉ xác nhận transaction sau khi một hoặc nhiều replica đã xác nhận ghi theo điều kiện quorum hoặc policy. Điều này có thể giảm nguy cơ mất dữ liệu đã xác nhận, nhưng thêm latency và làm khả năng ghi phụ thuộc vào khả năng liên lạc giữa các site. Nếu một site hoặc đường mạng chậm, write latency tăng hoặc transaction có thể bị từ chối.

**Asynchronous replication** xác nhận ghi tại nguồn trước, sau đó truyền thay đổi đến replica. Write latency thấp hơn và nguồn có thể tiếp tục ghi khi replica tạm thời chậm, nhưng replica có thể chưa có dữ liệu mới nhất. Khi site nguồn mất trước khi thay đổi được sao chép, có thể mất một phần dữ liệu đã xác nhận.

| Thuộc tính | Synchronous | Asynchronous |
|---|---|---|
| Write latency | Có thể cao hơn do chờ xác nhận liên site | Thường thấp hơn do không chờ replica hoàn tất |
| Độ mới của replica | Theo điều kiện commit/quorum được cấu hình | Có replication lag |
| Khả năng ghi khi mất liên lạc | Có thể bị hạn chế nếu không đạt quorum | Site nguồn có thể tiếp tục ghi |
| Rủi ro mất dữ liệu khi failover | Thấp hơn nếu commit policy bảo đảm replica đã xác nhận | Có thể mất các thay đổi chưa được replicate |
| Vấn đề chính | Latency và availability khi quorum không đạt | Stale read, lag và RPO khác 0 |

Semantics cụ thể phụ thuộc công nghệ database và cấu hình. Từ “synchronous” không tự động có nghĩa mọi site đều có bản sao bền vững trước khi client nhận thành công; cần hiểu quorum, durability và failure model của nền tảng.

## 6. Replication lag và stale reads

Replication lag là khoảng chậm giữa thay đổi tại nguồn và thời điểm replica có thể đọc thay đổi đó. Lag có thể tăng do network congestion, tốc độ ghi cao, replica thiếu tài nguyên, transaction lớn hoặc consumer replication bị dừng.

Nếu ứng dụng đọc từ replica gần người dùng, người dùng có thể vừa tạo đơn ở site A rồi truy vấn tại site B nhưng chưa thấy đơn đó. Đây là stale read. Ứng dụng cần xác định những luồng nào chấp nhận dữ liệu trễ và những luồng nào yêu cầu read-after-write consistency.

Các biện pháp thường dùng:

- Sau khi ghi, định tuyến các lần đọc liên quan về primary hoặc authoritative site trong một khoảng thời gian.
- Trả về version/commit token để consumer yêu cầu replica đã áp dụng ít nhất đến mốc đó.
- Chỉ đọc từ replica khi replication lag nằm trong ngưỡng cho phép.
- Dùng session affinity hoặc regional ownership cho workflow nhiều bước.
- Hiển thị trạng thái đang đồng bộ nếu nghiệp vụ cho phép eventual consistency.
- Cảnh báo hoặc ngừng dùng replica khi lag vượt ngưỡng.

Không nên chỉ đo replication lag trung bình. Cần theo dõi p95/p99, tuổi của thay đổi cũ nhất chưa áp dụng, queue/backlog và thời gian catch-up sau đợt tải cao.

## 7. Conflict resolution và write ownership

Trong active-active, hai site có thể cập nhật cùng một bản ghi trước khi nhận được thay đổi của nhau. Hệ thống cần quy tắc xác định trạng thái cuối.

Một số chiến lược:

- **Single-writer per record/shard:** mỗi bản ghi hoặc shard có một nơi sở hữu quyền ghi. Các site khác chuyển write về owner.
- **Version check/optimistic concurrency:** cập nhật chỉ thành công nếu version hiện tại khớp version client đã đọc.
- **Last-write-wins:** chọn thay đổi dựa trên timestamp hoặc version ordering; đơn giản nhưng có thể làm mất cập nhật hợp lệ nếu đồng hồ hoặc quy tắc tie-break không đáng tin.
- **Application-level merge:** kết hợp các trường theo quy tắc nghiệp vụ, ví dụ cộng dồn counter hoặc hợp nhất tập hợp.
- **Conflict queue/manual resolution:** giữ các xung đột cần xử lý riêng thay vì tự chọn một giá trị.

Không phải mọi dữ liệu đều có thể merge tự động. Hai lần đặt cùng một tài nguyên, hai giao dịch thanh toán hoặc hai lần chuyển trạng thái đơn hàng có thể cần thứ tự nghiệp vụ và kiểm tra invariants. Chọn last-write-wins cho dữ liệu tài chính mà không có idempotency và audit có thể gây mất giao dịch.

Write ownership cần được ghi rõ theo tenant, shard, region hoặc loại dữ liệu. Khi di chuyển ownership, phải có quy trình fencing hoặc epoch để site cũ không tiếp tục ghi sau khi site mới đã được promote.

## 8. Network partition và nguy cơ split-brain

Network partition xảy ra khi các site không thể liên lạc với nhau dù từng site vẫn đang chạy. Nếu cả hai site đều cho rằng mình là primary và tiếp tục nhận ghi, hệ thống có thể tạo split-brain: hai nhánh dữ liệu phát triển độc lập và khó hợp nhất.

Các biện pháp hạn chế:

- Dùng quorum hoặc consensus khi cần một quyết định leader nhất quán.
- Dùng fencing token/epoch để ngăn leader cũ tiếp tục ghi sau failover.
- Giới hạn write ownership rõ ràng.
- Từ chối hoặc queue các thao tác không thể bảo đảm consistency khi mất liên lạc.
- Có quy trình reconcile và đối soát trước khi mở lại ghi trên nhiều site.

Không nên chỉ dựa vào health check cục bộ để promote site dự phòng. Site A không phản hồi từ góc nhìn của site B chưa chắc đã hỏng; có thể chỉ có lỗi mạng một chiều. Quy trình failover cần xác minh quorum, quyền sở hữu dữ liệu và khả năng ngăn primary cũ ghi tiếp.

## 9. Dependency dùng chung có thể trở thành điểm lỗi chung

Nhiều site có thể vẫn phụ thuộc vào một dịch vụ trung tâm. Khi dependency đó hỏng, tất cả site cùng mất khả năng phục vụ một chức năng, làm giảm lợi ích của multi-site.

| Shared dependency | Rủi ro khi dùng chung | Hướng giảm phụ thuộc |
|---|---|---|
| Database primary ở một site | Site khác chịu latency và phụ thuộc đường liên vùng | Replica gần, sharding hoặc thiết kế write ownership |
| Identity provider | Không đăng nhập/xác thực được khi endpoint trung tâm lỗi | Regional endpoint, cache token/keys có giới hạn và quy trình outage |
| Message broker trung tâm | Tác vụ nền từ mọi site bị dồn vào một điểm | Broker/cluster theo vùng, replication và routing có kiểm soát |
| DNS hoặc service discovery | Không phân giải được endpoint khi control plane lỗi | Resolver đa vùng, cache TTL phù hợp và endpoint dự phòng |
| KMS/secrets service | Không lấy được key/secret khi site bị cô lập | Regional key access theo policy và cache an toàn có thời hạn |
| Configuration/control plane | Các site không thể nhận thay đổi cấu hình | Cache last-known-good, rollout cấu hình có version và quy trình offline |
| Artifact registry | Site mới không tải được image khi registry trung tâm lỗi | Replication/cache artifact theo vùng và pin digest |
| Observability backend | Mất khả năng gửi telemetry hoặc truy vấn tập trung | Buffer cục bộ, store-and-forward và đường quản trị độc lập |

Không phải dependency nào cũng cần nhân bản toàn bộ. Cần xác định dependency nào nằm trên critical path, dependency nào có thể cache, dependency nào có thể hoạt động degraded và dependency nào cần một phương án dự phòng độc lập.

## 10. Thiết kế graceful degradation khi dependency mất kết nối

Nếu một shared dependency tạm thời không khả dụng, ứng dụng có thể:

- Tiếp tục phục vụ chức năng không phụ thuộc vào dependency đó.
- Dùng cache hoặc dữ liệu last-known-good trong giới hạn freshness được chấp nhận.
- Queue công việc để xử lý sau nếu nghiệp vụ cho phép.
- Từ chối sớm thao tác cần consistency mạnh thay vì chờ timeout dài.
- Giảm concurrency và retry có backoff để tránh làm dependency quá tải khi phục hồi.
- Hiển thị trạng thái degraded rõ ràng cho người dùng hoặc operator.

Graceful degradation phải dựa trên quy tắc nghiệp vụ. Cache thông tin sản phẩm có thể chấp nhận stale vài phút, nhưng không nên dùng dữ liệu quyền truy cập cũ quá lâu nếu có nguy cơ cấp quyền đã bị thu hồi. Không được dùng fallback để bỏ qua kiểm tra authorization hoặc ghi giao dịch không thể đối soát.

## 11. Traffic routing giữa các site

Traffic có thể được định tuyến theo địa lý, latency, health, weighted policy hoặc tenant ownership. DNS steering, global load balancer, anycast và application-level routing có đặc tính khác nhau về thời gian hội tụ và khả năng kiểm soát.

Khi thiết kế routing, cần xác định:

- Site nào được phép nhận traffic cho từng service hoặc tenant?
- Health check kiểm tra process, readiness hay cả dependency thiết yếu?
- Thời gian phát hiện lỗi và thời gian chuyển traffic là bao lâu?
- DNS TTL, connection reuse và client caching ảnh hưởng thế nào đến failover?
- Session hoặc workflow đang mở được xử lý ra sao khi chuyển site?
- Traffic có thể quay lại site cũ tự động hay cần approval?
- Routing có giữ được data locality và residency policy không?

Health của site nên phản ánh khả năng phục vụ thật. Một site có process healthy nhưng không truy cập được database authoritative có thể không nên nhận write traffic. Ngược lại, nếu một dependency tùy chọn lỗi, site vẫn có thể phục vụ các chức năng khác.

## 12. Failover và failback

**Failover** chuyển workload hoặc traffic từ site đang gặp sự cố sang site khác. Trước khi thực hiện, cần xác minh site đích có capacity, artifact/config đúng, dữ liệu đủ mới và quyền sở hữu ghi đã được chuyển an toàn.

Một trình tự failover có thể gồm:

1. Xác định site nguồn không thể phục vụ và phạm vi lỗi.
2. Ngăn primary cũ nhận ghi nếu có nguy cơ split-brain.
3. Xác minh replica lag, commit position hoặc dữ liệu có thể phục hồi.
4. Promote site dự phòng theo quy trình database/platform.
5. Xác nhận fencing/epoch và write ownership mới.
6. Chuyển traffic theo từng bước và chạy smoke test.
7. Theo dõi latency, error rate, replication và chỉ số nghiệp vụ.

**Failback** đưa traffic hoặc workload trở lại site ban đầu sau khi site đó phục hồi. Không nên chỉ đổi routing về site cũ. Trước tiên cần đồng bộ dữ liệu theo chiều ngược, xác minh schema/version, xác định owner mới và đảm bảo site cũ không còn trạng thái lỗi. Failback có thể được thực hiện như một lần migration có kiểm soát thay vì thao tác đảo ngược tức thời.

## 13. RTO, RPO và tiêu chí chấp nhận

Multi-site architecture cần mục tiêu phục hồi cụ thể:

- **RTO (Recovery Time Objective):** thời gian tối đa mong muốn để khôi phục chức năng ở mức chấp nhận được.
- **RPO (Recovery Point Objective):** lượng dữ liệu có thể mất tối đa khi phục hồi, thường biểu diễn theo thời gian hoặc mốc dữ liệu.

Active-passive với asynchronous replication có thể có RPO lớn hơn 0 nếu primary mất trước khi replica nhận hết thay đổi. Synchronous/quorum replication có thể giảm RPO nhưng làm write latency và availability phụ thuộc vào mạng liên site. RTO còn phụ thuộc phát hiện, fencing, promote, routing, startup và verification.

Nên đặt RTO/RPO theo loại dữ liệu và chức năng. Một dashboard đọc có thể chấp nhận dữ liệu trễ; giao dịch thanh toán hoặc quyền truy cập có thể yêu cầu semantics chặt hơn. Không nên đưa một con số RPO chung cho toàn bộ hệ thống nếu các datastore có cơ chế replication khác nhau.

## 14. Rollout phiên bản trên nhiều site

Triển khai nhiều site cần tránh để các phiên bản không tương thích cùng ghi vào dữ liệu hoặc trao đổi message theo schema khác nhau.

Một quy trình an toàn có thể là:

1. Xác minh artifact digest và compatibility với schema/API/message đang dùng.
2. Cập nhật cấu trúc dữ liệu theo hướng expand trước khi rollout nếu cần.
3. Triển khai một site canary hoặc site ít rủi ro trước.
4. Chạy smoke test và theo dõi logs, metrics, traces cùng replication lag.
5. Mở rộng sang site tiếp theo khi guardrail đạt.
6. Giữ khả năng tương thích giữa phiên bản cũ và mới trong thời gian rollout song song.
7. Chỉ contract/xóa cấu trúc cũ sau khi mọi site và consumer đã chuyển.

Nếu các site dùng GitOps, cần bảo đảm desired state và revision được promote có kiểm soát. Nếu dùng push pipeline, deployment plan phải ghi rõ thứ tự site, target ID và trạng thái hoàn tất của từng site. Không nên để một pipeline retry mù quáng áp dụng cùng thay đổi vào site đã ở trạng thái khác.

## 15. Observability cho multi-site

Telemetry cần cho biết request và dữ liệu thuộc site nào. Các thuộc tính hữu ích gồm service, version, release ID, site/region, shard hoặc tenant group, trace ID và replication source/target.

Các chỉ số nên theo dõi:

- Request rate, error rate và latency p50/p95/p99 theo site.
- Cross-site RTT và packet loss trên các đường kết nối quan trọng.
- Replication lag, backlog, apply rate và conflict count.
- Số lần failover/failback và thời gian hội tụ routing.
- Connection error, timeout và retry đến shared dependency.
- Capacity, queue depth và saturation ở từng site.
- Tỷ lệ request được phục vụ local so với request phải đi liên vùng.
- Số giao dịch stale, duplicate hoặc cần reconcile nếu nghiệp vụ có thể đo.

Dashboard tổng thể cần có drill-down theo site. Một metric trung bình toàn hệ thống có thể che giấu việc một region đang lỗi trong khi region khác vẫn khỏe. Alert cần phân biệt site failure với network partition hoặc shared dependency outage.

## 16. Kiểm thử sự cố liên site

Multi-site cần được kiểm thử trong các tình huống lỗi thực tế, không chỉ kiểm tra từng site khi mọi kết nối đều hoạt động.

Các kịch bản nên diễn tập:

- Mất kết nối giữa hai site nhưng cả hai vẫn chạy.
- Site chính ngừng hoạt động đột ngột.
- Replication lag tăng vượt ngưỡng.
- Database replica không thể promote hoặc thiếu dữ liệu.
- Identity provider, DNS, KMS hoặc registry dùng chung bị gián đoạn.
- Routing chuyển site nhưng client giữ connection cũ.
- Failback khi site cũ đã lệch dữ liệu.
- Hai phiên bản ứng dụng khác nhau cùng chạy trong quá trình rollout.

Mỗi bài diễn tập cần xác định blast radius, điều kiện kích hoạt, người quyết định, hành động, tiêu chí thành công và cách khôi phục môi trường sau test. Không thực hiện fault injection trên production nếu chưa có phạm vi, thời gian và kiểm soát phù hợp.

## 17. Ví dụ: triển khai Orders API ở hai region

Giả sử nền tảng thương mại điện tử có Orders API tại region A và region B. Cả hai site nhận request đọc, nhưng mỗi tenant có một region sở hữu ghi để tránh hai site cùng cập nhật đơn hàng. Dữ liệu được replicate bất đồng bộ sang site còn lại để phục vụ read gần người dùng và hỗ trợ phục hồi.

Khi người dùng tạo đơn tại region A, API ghi vào datastore authoritative của tenant, sau đó event được replicate sang region B. Nếu người dùng chuyển sang region B ngay sau khi tạo đơn, request đọc có thể đến replica chưa cập nhật. Ứng dụng dùng session/commit token để định tuyến lần đọc tiếp theo về owner hoặc chờ replica áp dụng đến mốc cần thiết.

Trong rollout phiên bản 4.4.0, nhóm triển khai region A trước với một phần traffic, xác minh API contract và replication lag, sau đó mới promote cùng artifact digest sang region B. Cả hai phiên bản được giữ tương thích với schema trong giai đoạn chuyển tiếp.

Nếu region A mất kết nối, nhóm không tự động cho region B nhận ghi cho cùng tenant chỉ dựa vào health check. Họ xác minh fencing và promote ownership theo epoch để region A cũ không thể tiếp tục ghi khi mạng phục hồi. Sau khi region B phục vụ, dữ liệu được đối soát và replication được thiết lập lại. Khi region A trở lại, failback chỉ diễn ra sau khi đồng bộ dữ liệu và kiểm tra routing, capacity cùng compatibility.

## 18. Các lỗi thường gặp khi triển khai nhiều site

**Chỉ nhân bản application, không nhân bản critical dependency:** mọi site vẫn phụ thuộc database hoặc identity trung tâm. Lập dependency map và xác định failure domain dùng chung.

**Giả định replication luôn tức thời:** read tại site gần có thể trả dữ liệu cũ. Đo lag và thiết kế read-after-write semantics.

**Cho phép mọi site ghi cùng dữ liệu mà không có conflict policy:** tạo lost update hoặc split-brain. Xác định write ownership, versioning và fencing.

**Failover chỉ dựa vào health check cục bộ:** có thể promote nhầm khi network partition. Xác minh quorum, leader ownership và khả năng ngăn primary cũ ghi.

**Failback bằng cách đổi DNS ngay:** dữ liệu ở site cũ có thể chưa đồng bộ và client còn connection cũ. Đồng bộ dữ liệu, kiểm tra owner và chuyển traffic theo bước.

**Không tính latency liên vùng vào deadline:** request hết timeout sau nhiều hop và retry làm tải tăng. Đặt latency budget, deadline propagation và retry limit.

**Dùng dashboard tổng hợp duy nhất:** lỗi một site bị che bởi site còn lại. Phân đoạn metric và alert theo site, shard và dependency.

**Triển khai schema phá vỡ tương thích theo từng site:** phiên bản cũ và mới không thể cùng hoạt động. Dùng expand–migrate–contract và compatibility test.

**Dùng shared control plane làm điểm lỗi chung:** khi control plane hỏng, mọi site không thể nhận cấu hình hoặc artifact. Chuẩn bị cache, regional access hoặc quy trình phục hồi phù hợp.

## 19. Checklist trước khi đưa workload lên nhiều site

Trước khi triển khai:

- Mục tiêu latency, availability, RTO và RPO được xác định theo workload.
- Topology active-passive, active-active, read-local/write-home hoặc sharded có write ownership rõ.
- Dependency map xác định critical path và điểm lỗi dùng chung.
- Network RTT, timeout, deadline và retry budget đã được đo.
- Replication mode, lag threshold, consistency và conflict policy đã được mô tả.
- Có fencing/epoch hoặc cơ chế tương đương để ngăn split-brain.
- Artifact và schema tương thích với các phiên bản có thể chạy đồng thời.
- Mỗi site có capacity, secrets, certificate, DNS và routing được kiểm tra.
- Health check phân biệt process, readiness và khả năng truy cập dependency bắt buộc.
- Failover và failback có runbook, owner và tiêu chí xác minh.
- Observability phân đoạn theo site, version, shard và dependency.
- Đã diễn tập network partition, site outage, replication lag và shared dependency outage.

Trong và sau rollout:

- Triển khai theo thứ tự site đã định và dùng cùng artifact digest đã kiểm tra.
- Chạy smoke test tại từng site trước khi mở rộng traffic.
- Theo dõi latency, error rate, replication lag, conflict và shared dependency health.
- Xác minh routing đưa request đến đúng site và đúng owner dữ liệu.
- Pause rollout nếu một site hoặc đường replication vượt guardrail.
- Không tự động failover/failback khi chưa xác minh quyền sở hữu ghi và trạng thái dữ liệu.
- Ghi lại release, site, routing change, replication state và quyết định vận hành.

Triển khai nhiều site chỉ cải thiện độ sẵn sàng khi ứng dụng, dữ liệu, routing và dependency cùng được thiết kế theo failure domain thực tế. Đánh giá độ trễ liên vùng, replication semantics, write ownership và các điểm phụ thuộc dùng chung trước release giúp nhóm tránh stale read, split-brain và failover không an toàn. Khi mỗi site được kiểm tra độc lập và có runbook chuyển đổi dữ liệu/traffic rõ ràng, hệ thống có thể tận dụng lợi ích địa lý mà vẫn giữ được tính đúng đắn của nghiệp vụ.
