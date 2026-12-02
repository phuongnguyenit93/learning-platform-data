# Chuyển lưu lượng liên vùng và giới hạn do DNS hoặc dữ liệu

Khi một region hoặc site gặp sự cố, chuyển traffic sang địa điểm khác có thể khôi phục một phần dịch vụ. Nhưng thay đổi DNS hoặc cập nhật global load balancer chưa đủ để bảo đảm hệ thống an toàn. Site dự phòng phải có capacity, artifact và cấu hình tương thích; dữ liệu phải đủ mới và có quyền ghi rõ ràng; các kết nối cũ, cache DNS, queue và tác vụ nền cũng cần được xử lý.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai nhiều địa điểm (multi-site deployment) kết hợp routing, health check, replication và quy trình vận hành để duy trì dịch vụ khi một địa điểm mất khả năng phục vụ. Hai giới hạn thường gây khó khăn nhất là **DNS không chuyển hướng tức thời trên mọi client** và **dữ liệu giữa các site không nhất thiết đồng nhất tại cùng một thời điểm**. Nếu bỏ qua một trong hai, traffic có thể đi đến site chưa sẵn sàng hoặc ghi dữ liệu vào hai primary khác nhau.

Bài này trình bày cách chọn mô hình active-active/active-passive, thiết kế traffic steering, hiểu TTL và cache DNS, đánh giá replication/consistency, lập kế hoạch RTO/RPO, thực hiện failover có fencing và failback có kiểm soát.

## 1. Mục tiêu và phạm vi của multi-site deployment

Một hệ thống có thể chạy ở nhiều địa điểm để đáp ứng một hoặc nhiều mục tiêu:

- **Availability:** tiếp tục phục vụ khi một site hoặc region gặp sự cố.
- **Disaster recovery:** phục hồi dịch vụ sau sự cố lớn ở địa điểm chính.
- **Latency:** đưa người dùng đến endpoint gần họ hơn.
- **Capacity:** phân phối tải qua nhiều site.
- **Maintenance:** chuyển traffic trước khi bảo trì một địa điểm.
- **Data locality:** xử lý hoặc lưu dữ liệu tại vùng được phép.
- **Resilience:** giảm phụ thuộc vào một mạng, facility hoặc provider.

Các mục tiêu này có thể xung đột. Routing người dùng đến site gần nhất có thể không phù hợp nếu dữ liệu của họ chỉ được phép lưu ở một region. Active-active tăng khả năng phục vụ nhưng làm phức tạp ghi dữ liệu và xử lý xung đột. Synchronous replication giảm mất dữ liệu nhưng tăng độ trễ và phụ thuộc vào liên kết liên vùng.

Vì vậy, thiết kế phải xác định rõ dịch vụ cần bảo vệ, failure domain, loại dữ liệu, yêu cầu phục hồi và mức độ gián đoạn được chấp nhận.

### Các failure domain cần xem xét

- Một process hoặc container.
- Một node hoặc rack.
- Một availability zone.
- Một site hoặc data center.
- Một region hoặc cloud region.
- Một provider, backbone hoặc DNS provider.
- Control plane quản lý routing hoặc deployment.
- Hệ thống identity, secret manager hoặc registry dùng chung.

Hai site có tên khác nhau nhưng cùng dùng một DNS provider, một identity endpoint hoặc một network gateway có thể vẫn có failure domain chung. Multi-site chỉ có ý nghĩa khi các phụ thuộc quan trọng được phân tích cùng.

## 2. Thuật ngữ: site, region, primary và secondary

- **Site:** một địa điểm triển khai cụ thể, chẳng hạn một data center hoặc một cụm hạ tầng.
- **Region:** vùng địa lý/cloud region có thể chứa nhiều availability zone.
- **Primary:** site đang giữ vai trò chính cho một chức năng, chẳng hạn nhận ghi dữ liệu.
- **Secondary:** site dự phòng hoặc site phụ, có thể ở trạng thái standby hoặc đang phục vụ một phần traffic.
- **Failover:** chuyển vai trò hoặc traffic khỏi site gặp sự cố sang site có thể tiếp tục phục vụ.
- **Failback:** đưa dịch vụ hoặc vai trò chính trở lại site ban đầu sau khi site đó đã phục hồi và đồng bộ.
- **Traffic steering:** quyết định request được gửi đến endpoint/site nào.
- **Replication lag:** độ trễ giữa thay đổi được ghi ở nguồn và thay đổi được áp dụng ở đích.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau sự cố.

RPO và RTO là mục tiêu thiết kế, không phải cam kết tự động đạt được. Cần đo bằng diễn tập và dữ liệu vận hành thực tế.

## 3. Chọn mô hình active-active hay active-passive

Hai mô hình phổ biến có đặc tính khác nhau.

### Active-passive

Một site phục vụ traffic chính; site còn lại được duy trì để tiếp nhận traffic khi primary gặp sự cố.

Đặc điểm:

- Luồng ghi thường có một primary rõ ràng.
- Secondary có thể chạy standby hoặc duy trì một phần capacity.
- Cấu hình, artifact và dữ liệu cần được đồng bộ trước sự cố.
- Failover thường cần promote database/queue hoặc bật workload.
- Cần xác minh secondary có đủ capacity và quyền phục vụ.

Ưu điểm là mô hình ownership dữ liệu đơn giản hơn. Nhược điểm là tài nguyên dự phòng có thể không được sử dụng thường xuyên và cần diễn tập để tránh phát hiện lỗi cấu hình vào lúc failover.

### Active-active

Nhiều site cùng nhận traffic trong trạng thái bình thường.

Đặc điểm:

- Traffic được phân phối qua nhiều site.
- Mỗi site cần capacity và dependency phù hợp.
- Dữ liệu có thể được ghi đa site hoặc phân vùng quyền ghi.
- Cần xử lý consistency, conflict, duplicate và thứ tự sự kiện.
- Khi một site lỗi, các site còn lại phải chịu được traffic chuyển đến.

Ưu điểm là tài nguyên được sử dụng thường xuyên và failover traffic có thể nhanh hơn. Nhược điểm là dữ liệu và vận hành phức tạp hơn; hai site cùng nhận ghi không có nghĩa mọi database đều an toàn khi multi-writer.

### So sánh

| Tiêu chí | Active-passive | Active-active |
|---|---|---|
| Traffic bình thường | Chủ yếu ở primary | Nhiều site cùng phục vụ |
| Ghi dữ liệu | Thường một primary | Một writer hoặc nhiều writer có cơ chế conflict |
| Capacity dự phòng | Có thể để dành | Được sử dụng trong vận hành thường ngày |
| Failover | Có thể cần promote và chuyển traffic | Thường giảm weight/loại site lỗi, nhưng dữ liệu vẫn phải an toàn |
| Độ phức tạp dữ liệu | Thường thấp hơn | Cao hơn nếu ghi đa site |
| Chi phí | Có thể thấp hơn nhưng vẫn cần duy trì standby | Có thể cao hơn do nhiều site active |
| Phù hợp | DR, hệ thống có một write authority | Workload phân vùng được hoặc có data model hỗ trợ |

Không chọn active-active chỉ vì muốn giảm latency. Nếu dữ liệu có một thứ tự ghi toàn cục hoặc transaction chặt chẽ, mô hình multi-writer có thể tạo rủi ro lớn hơn lợi ích.

## 4. Kiến trúc điều phối traffic toàn cầu

Traffic steering có thể được thực hiện ở nhiều lớp:

1. **DNS-based routing:** DNS trả về địa chỉ của site được chọn theo policy.
2. **Global load balancer:** một lớp phân phối traffic đến regional endpoint theo health, latency hoặc weight.
3. **Anycast routing:** nhiều site quảng bá cùng địa chỉ IP; routing mạng đưa client đến điểm phù hợp.
4. **Application-level routing:** ứng dụng hoặc gateway chọn region dựa trên tenant, data locality hoặc policy.

~~~mermaid
flowchart TD
    U[Người dùng / client] --> G[Global traffic steering]
    G --> H{Site nào đủ điều kiện?}
    H -->|Primary healthy| A[Site A / Region A]
    H -->|Failover hoặc policy| B[Site B / Region B]
    A --> LA[Regional load balancer]
    B --> LB[Regional load balancer]
    LA --> AA[Application instances]
    LB --> AB[Application instances]
    AA --> DA[(Data service A)]
    AB --> DB[(Data service B)]
    DA <-->|Replication / consistency protocol| DB
~~~

Sơ đồ chỉ minh họa. Một hệ thống thực tế có thể dùng DNS, global load balancer hoặc Anycast; data topology có thể là một primary, replicated standby hoặc phân vùng theo tenant.

### Phân biệt control plane và data plane

- **Control plane** quyết định routing, cấu hình DNS, health policy và trạng thái site.
- **Data plane** xử lý request, connection, replication và lưu lượng thực tế.

Control plane có thể báo đã cập nhật DNS trong khi resolver/client vẫn dùng địa chỉ cũ. Tương tự, global load balancer có thể ngừng gửi connection mới đến site lỗi nhưng connection đang mở vẫn tồn tại cho đến khi timeout hoặc bị đóng.

Kế hoạch failover phải xác minh hành vi ở data plane, không chỉ trạng thái cấu hình của control plane.

## 5. DNS-based traffic steering

DNS có thể trả lời một hostname bằng một hoặc nhiều địa chỉ IP. Hệ thống DNS có thể dùng health check, weight, địa lý hoặc policy để quyết định câu trả lời.

Các kiểu phổ biến:

- **Failover record:** trả địa chỉ primary khi khỏe, chuyển sang secondary khi primary không đạt health policy.
- **Weighted response:** phân phối tỷ lệ câu trả lời giữa các endpoint.
- **Geolocation routing:** chọn endpoint theo vị trí resolver/client được xác định.
- **Latency-based routing:** chọn endpoint có độ trễ ước lượng thấp hơn.
- **Multi-value response:** trả nhiều địa chỉ để client chọn hoặc thử lần lượt.

DNS routing không điều khiển trực tiếp từng HTTP request. Nó cung cấp thông tin phân giải tên; hành vi tiếp theo phụ thuộc resolver, client, connection pool và giao thức ứng dụng.

### DNS không phải cơ chế failover tức thời

Sau khi authoritative DNS thay đổi, các thành phần khác có thể tiếp tục dùng câu trả lời cũ:

- Recursive resolver cache.
- ISP hoặc enterprise DNS cache.
- OS resolver cache.
- Runtime hoặc application DNS cache.
- Browser hoặc SDK cache.
- Connection pool giữ TCP/TLS connection đã mở.
- Client dùng địa chỉ IP cố định hoặc cache riêng.

Vì vậy, thời gian failover thực tế có thể dài hơn TTL được cấu hình. Một số resolver còn phục vụ stale answer trong tình huống lỗi theo policy riêng.

## 6. TTL và giới hạn cache DNS

TTL (Time To Live) là khoảng thời gian resolver được phép cache một DNS record trước khi cần hỏi lại authoritative server theo quy tắc DNS.

Ví dụ, TTL 60 giây có nghĩa record được công bố với thời gian cache 60 giây; điều đó không đảm bảo mọi client sẽ chuyển endpoint trong đúng 60 giây.

### Vì sao giảm TTL không giải quyết mọi vấn đề?

- Resolver có thể đã cache record cũ trước khi TTL được giảm.
- Một số client cache DNS lâu hơn kỳ vọng.
- Application runtime có DNS cache riêng.
- Connection pool không phân giải DNS lại khi mỗi request.
- TCP keepalive hoặc HTTP/2 connection có thể tiếp tục dùng socket cũ.
- Client có thể retry cùng IP thay vì phân giải lại.
- Resolver có thể áp dụng minimum TTL hoặc serve-stale policy.

Nếu muốn giảm TTL trước một thay đổi đã lên lịch, cần hạ TTL đủ sớm để các cache cũ hết hạn trước thời điểm chuyển. Hạ TTL ngay lúc incident không xóa các cache đã nhận TTL dài trước đó.

### TTL quá thấp cũng có chi phí

TTL thấp làm tăng số lượng DNS query và tải lên authoritative/recursive infrastructure. Nó cũng không bảo đảm failover nhanh hơn nếu client giữ connection lâu hoặc có cache riêng.

Chọn TTL dựa trên khả năng DNS, hành vi client, mục tiêu RTO và mô hình connection. Đo thời gian chuyển thực tế trong diễn tập.

### Negative caching

Nếu resolver nhận NXDOMAIN hoặc NODATA, câu trả lời âm cũng có thể được cache theo negative caching rules. Tạo record ngay sau khi client đã cache câu trả lời âm không có nghĩa client sẽ thấy record ngay lập tức.

Tránh xóa record để mô phỏng failover nếu policy và cache behavior chưa được hiểu rõ.

## 7. Health check cho DNS và global load balancer

Health check cần xác định site có thực sự đủ điều kiện nhận traffic hay không.

Các loại check:

- **Liveness:** process còn sống và không bị treo.
- **Readiness:** instance có thể nhận request mới.
- **Dependency readiness:** các dependency bắt buộc đang đáp ứng mức tối thiểu.
- **Synthetic transaction:** một luồng nghiệp vụ đại diện thực hiện thành công.
- **Regional health:** kiểm tra từ bên ngoài site để phát hiện lỗi network hoặc routing.

### Tránh health check quá nông

Một endpoint trả HTTP 200 nhưng database đã mất kết nối có thể khiến DNS tiếp tục gửi traffic đến site không thể phục vụ nghiệp vụ. Ngược lại, nếu health check phụ thuộc vào một dependency dùng chung bị lỗi toàn cầu, tất cả site có thể bị loại cùng lúc dù một số chức năng vẫn hoạt động.

Thiết kế health policy theo chức năng:

- Kiểm tra đường đi thực tế của request quan trọng.
- Phân biệt lỗi cục bộ với lỗi dependency toàn cầu.
- Đặt timeout và threshold hợp lý.
- Yêu cầu nhiều lần thất bại trước khi đánh dấu unhealthy nếu lỗi transient.
- Xác minh endpoint từ nhiều vantage point.
- Có cơ chế phục hồi health ổn định trước khi đưa site trở lại.

### Health check và traffic admission

Một site chỉ nên nhận traffic khi cả ứng dụng, dữ liệu và dependency đã sẵn sàng. Pod Ready không chứng minh region Ready. Region Ready cần xét capacity, database role, replication state, secrets, certificates, routing và các tác vụ nền.

## 8. Global load balancer và Anycast

Global load balancer có thể điều phối traffic ở tầng HTTP/TCP và thường có khả năng kiểm soát connection mới tốt hơn DNS thuần.

Các policy có thể gồm:

- Health-based failover.
- Weighted routing.
- Latency-based selection.
- Geo-based routing.
- Header/path/tenant-based routing.
- Connection draining.
- Circuit breaker hoặc outlier detection.

Tuy nhiên, global load balancer vẫn có giới hạn: connection đang mở, stateful session, dependency và dữ liệu không tự động chuyển theo traffic.

Anycast quảng bá cùng địa chỉ IP từ nhiều địa điểm và dựa trên routing mạng để đưa traffic đến một site. Khi route hoặc site gặp lỗi, thay đổi BGP có thể chuyển traffic, nhưng thời gian hội tụ và hành vi của upstream network không phải lúc nào cũng xác định chính xác. Anycast phù hợp với một số dịch vụ stateless hoặc edge; không thay thế data consistency protocol.

## 9. Connection draining và session affinity

Khi ngừng gửi traffic mới đến site cũ, các request hoặc connection đang tồn tại vẫn có thể tiếp tục.

Cần xác định:

- Thời gian tối đa một request được phép chạy.
- Keepalive và HTTP/2/gRPC connection lifetime.
- WebSocket hoặc streaming connection.
- Session affinity/sticky session.
- Background request hoặc upload đang dở.
- Retry behavior của client.
- Cách xử lý request không idempotent.

### Graceful connection draining

Một quy trình thường gồm:

1. Ngừng nhận connection mới tại site cũ.
2. Đánh dấu endpoint không còn Ready cho traffic mới.
3. Chờ request đang xử lý hoàn tất trong giới hạn.
4. Gửi tín hiệu đóng connection hoặc cho client reconnect.
5. Hết drain timeout thì kết thúc connection còn lại theo policy.
6. Xác minh request retry không gây side effect trùng.

Nếu session state chỉ tồn tại trong memory của một site, chuyển DNS có thể đưa client đến site khác nhưng session không còn. Cần dùng shared session store, token stateless hoặc cơ chế session migration có kiểm soát.

## 10. Replication: dữ liệu có sẵn ở site dự phòng không?

Chuyển traffic chỉ an toàn nếu site đích có dữ liệu và vai trò phù hợp. Replication có thể là:

- **Synchronous replication:** transaction chỉ được xác nhận theo điều kiện replica đã nhận/commit dữ liệu theo semantics của hệ thống.
- **Asynchronous replication:** primary xác nhận trước, replica nhận thay đổi sau.
- **Semi-synchronous/quorum-based:** chờ một số replica hoặc quorum theo protocol.
- **Log shipping/CDC:** truyền transaction log hoặc change event.
- **Snapshot/backup restore:** phục hồi dữ liệu từ bản snapshot hoặc backup.

Cách thức và guarantees phụ thuộc database hoặc storage engine. “Replica healthy” không đồng nghĩa “replica đã nhận mọi transaction mới nhất”.

### Replication lag

Lag có thể được đo bằng:

- Thời gian chậm so với primary.
- Log sequence number/replication offset.
- Số transaction chưa áp dụng.
- Khoảng cách watermark.
- Tuổi của event mới nhất tại replica.

Với hệ thống event-driven, cần đo cả consumer lag và số message chưa xử lý. Một database replica có lag thấp nhưng queue consumer bị dừng vẫn có thể khiến nghiệp vụ ở site dự phòng không đầy đủ.

### RPO và replication mode

- Async replication thường có RPO lớn hơn 0 trong sự cố đột ngột.
- Sync replication có thể giảm RPO nhưng tăng write latency và có thể giảm availability khi liên kết/replica không đạt quorum.
- Snapshot/backup restore thường có RPO phụ thuộc lịch backup và log archive.

RPO phải được tính theo dữ liệu thực tế có thể mất trong failure mode, không suy ra chỉ từ tên công nghệ.

## 11. RTO và RPO phải gắn với từng workload

Một tổ chức có thể có nhiều RTO/RPO khác nhau:

| Workload/data | RPO mục tiêu | RTO mục tiêu | Ghi chú |
|---|---:|---:|---|
| Catalog read-only | Có thể chấp nhận dữ liệu cũ ngắn hạn | Ngắn | Có thể phục vụ từ cache/replica |
| Order write path | Rất thấp | Ngắn đến trung bình | Cần bảo vệ transaction và idempotency |
| Analytics | Có thể lớn hơn | Có thể dài hơn | Có thể rebuild từ event/source |
| Session/cache | Có thể tái tạo một phần | Ngắn | Phụ thuộc login/session model |
| Audit/financial ledger | Rất thấp hoặc bằng 0 theo policy | Theo yêu cầu nghiệp vụ | Cần durability và reconciliation |

Các mục tiêu trong bảng là ví dụ định tính, không phải giá trị áp dụng chung.

### RTO không chỉ là thời gian đổi DNS

Tổng thời gian phục hồi có thể gồm:

- Phát hiện và xác nhận incident.
- Quyết định failover.
- Fence hoặc cô lập primary cũ.
- Promote database/queue.
- Kiểm tra replication và consistency.
- Cập nhật routing.
- Chờ resolver/client cập nhật.
- Drain connection cũ.
- Scale workload và warm cache.
- Chạy smoke test và xác minh nghiệp vụ.

DNS có thể cập nhật trong vài giây nhưng hệ thống vẫn chưa thể nhận ghi nếu database chưa được promote an toàn.

## 12. Consistency và giới hạn đọc dữ liệu liên vùng

Replication không nhất thiết làm dữ liệu nhất quán tức thời. Khi client ghi ở region A rồi đọc từ region B, có thể thấy dữ liệu cũ nếu replica chưa áp dụng thay đổi.

Các mô hình thường gặp:

- **Strong consistency:** đọc/ghi tuân theo thứ tự nhất quán theo guarantee của hệ thống.
- **Eventual consistency:** các replica hội tụ nếu không có thay đổi mới và replication hoàn tất.
- **Read-your-writes:** client đọc được dữ liệu mình vừa ghi, có thể cần route về home region hoặc mang version token.
- **Monotonic reads:** client không thấy dữ liệu lùi về version cũ hơn trong một session.
- **Causal consistency:** quan hệ nhân quả giữa các thao tác được giữ theo guarantee cụ thể.

Không nên dùng từ “consistent” chung chung. Cần nói rõ consistency guarantee ở database, cache, search index, queue và API.

### Read locality và stale reads

Đọc từ site gần nhất giảm latency nhưng có thể trả dữ liệu cũ. Có thể dùng home region, version watermark hoặc route read về primary cho các thao tác cần dữ liệu mới nhất.

Với dữ liệu catalog hoặc nội dung ít thay đổi, stale read ngắn có thể chấp nhận. Với số dư, quyền truy cập hoặc trạng thái đơn hàng, đọc stale có thể tạo quyết định sai.

## 13. Split-brain và fencing

Split-brain xảy ra khi hai site cùng tin rằng mình là primary có quyền ghi cho cùng một dữ liệu hoặc tài nguyên. Điều này có thể tạo hai nhánh lịch sử không thể tự động hợp nhất.

Nguyên nhân có thể là:

- Network partition làm mất liên lạc giữa các site.
- Health checker chỉ thấy một phía và promote secondary quá sớm.
- Lease/quorum không được kiểm tra.
- Primary cũ vẫn chạy và nhận request sau khi traffic đã chuyển.
- Operator thực hiện promote thủ công ở hai nơi.
- Automation không có lock hoặc fencing token.

### Fencing là gì?

Fencing ngăn primary cũ tiếp tục ghi sau khi quyền primary đã chuyển. Cơ chế có thể gồm:

- Lease hoặc quorum-based leader election.
- Fencing token tăng đơn điệu và được storage kiểm tra.
- Thu hồi network/storage access của primary cũ.
- Tắt writer hoặc cô lập site cũ theo runbook.
- Database-native promotion/failover protocol.

Chỉ đổi DNS không phải fencing. Client cũ, job nền hoặc service-to-service connection vẫn có thể ghi vào primary cũ.

### Không promote khi chưa xác định quyền ghi

Trước khi promote secondary, cần xác định primary cũ đã bị fence hoặc có protocol bảo đảm không thể ghi song song. Nếu không thể xác minh, ưu tiên giữ trạng thái an toàn và thực hiện quy trình incident có thẩm quyền thay vì tạo hai primary.

## 14. Active-active và xử lý xung đột ghi

Active-active có nhiều kiểu dữ liệu và ownership. Không phải mọi dữ liệu đều cần multi-master.

### Một writer cho mỗi entity hoặc partition

Có thể phân vùng dữ liệu theo tenant, account hoặc key range. Mỗi partition có một home region chịu trách nhiệm ghi; các region khác phục vụ đọc hoặc xử lý tác vụ được phân công.

Lợi ích:

- Giảm conflict.
- Dễ xác định thứ tự ghi.
- Có thể failover ownership theo protocol.
- Traffic được route theo data owner.

Cần xử lý việc chuyển ownership, cache, queue và request đang chạy trong lúc chuyển.

### Multi-writer với conflict resolution

Nếu nhiều site cùng ghi một entity, cần quy tắc conflict rõ ràng:

- Last-write-wins với clock/version có semantics phù hợp.
- Version vector hoặc causal metadata.
- Merge function theo domain.
- CRDT cho kiểu dữ liệu hỗ trợ.
- Transaction coordinator hoặc consensus protocol.

Last-write-wins dựa trên timestamp không tự động an toàn nếu clock lệch hoặc hai thao tác có ý nghĩa nghiệp vụ khác nhau. Ví dụ, hai giao dịch trừ tiền không thể giải quyết đơn giản bằng cách giữ bản ghi có timestamp mới hơn.

Với nghiệp vụ tài chính, inventory hoặc booking, thường cần ownership và transaction semantics chặt chẽ hơn.

## 15. Queue, scheduler và background worker khi chuyển site

Traffic HTTP chỉ là một phần của hệ thống. Queue consumer, cron job, scheduler, webhook và worker cũng cần failover policy.

Các câu hỏi:

- Queue có replicate sang site dự phòng không?
- Consumer offset/checkpoint đã được đồng bộ chưa?
- Một message có thể được xử lý ở hai site không?
- Scheduler có leader election hay cả hai site cùng chạy cron?
- Webhook callback được gửi đến endpoint nào?
- Outbound job có idempotency key không?
- Dead-letter queue và retry policy có được giữ?
- Thứ tự message có cần được bảo toàn không?

Nếu hai site cùng chạy một scheduler mà không có lock/lease, một tác vụ có thể thực hiện hai lần. Nếu queue replica lag, site dự phòng có thể thiếu message hoặc xử lý lại message đã hoàn tất.

Dùng consumer ownership, fencing, idempotency và deduplication theo semantics của hệ thống. Không giả định chuyển DNS sẽ tự chuyển quyền sở hữu queue hoặc scheduler.

## 16. Cache, session và dependency liên vùng

Một số state không nằm trong database chính:

- Session store.
- Cache và distributed lock.
- Search index.
- Object storage.
- File upload tạm.
- Rate-limit counter.
- Feature flag.
- Secret/certificate.
- Service discovery và config cache.

Cần xác định mỗi state được replicate, tái tạo hay chấp nhận mất. Cache có thể được warm lại, nhưng nếu cache chứa distributed lock hoặc state nghiệp vụ thì không thể coi là dữ liệu tạm.

### Cache warm-up

Sau failover, site mới có thể nhận traffic lớn trong khi cache lạnh. Điều này có thể làm database hoặc downstream quá tải. Có thể warm cache theo nhóm dữ liệu, giới hạn request và scale capacity trước khi tăng traffic.

### Session affinity

Nếu client gắn với một site, failover có thể làm mất session hoặc buộc login lại. Dùng session store được chia sẻ, token stateless hoặc cơ chế chuyển session. Cần cân bằng giữa availability, security và trải nghiệm người dùng.

## 17. Capacity và overload khi một site nhận traffic thay site khác

Nếu hai site bình thường chia traffic 50/50, một site còn lại có thể phải gánh gần gấp đôi lưu lượng khi site kia ngừng hoạt động. Capacity phải được thiết kế cho failure mode, không chỉ tải bình thường.

Kiểm tra:

- CPU/memory và số replica có thể scale.
- Database connection và write throughput.
- Cache capacity.
- Queue throughput.
- Network bandwidth/egress.
- External API quota.
- Rate limit và license theo region.
- Registry/image pull capacity nếu cần scale mới.
- Autoscaler có hoạt động khi control plane hoặc metric source gặp lỗi không.

### Degraded mode

Nếu không đủ capacity cho toàn bộ chức năng, xác định degraded mode:

- Ưu tiên luồng ghi hoặc đọc quan trọng.
- Tắt tính năng không cốt lõi.
- Giảm batch và background work.
- Giới hạn request hoặc áp dụng admission control.
- Cache read-only content.
- Trả thông báo rõ cho chức năng tạm dừng.

Không chuyển 100% traffic sang site dự phòng nếu nó không thể chịu tải. Traffic steering cần có weight và rate control phù hợp.

## 18. Data locality, residency và policy

Routing theo địa lý có thể xung đột với yêu cầu lưu trữ hoặc xử lý dữ liệu. Một request từ người dùng ở quốc gia A không có nghĩa dữ liệu của họ được phép chuyển sang region B.

Thiết kế cần xác định:

- Data classification.
- Residency requirement.
- Region được phép lưu dữ liệu.
- Backup và replica có được phép ở region khác không.
- Log, trace và telemetry có chứa dữ liệu cá nhân không.
- Encryption key được quản lý ở đâu.
- Failover có thay đổi nơi xử lý dữ liệu không.
- External processor có được phép nhận dữ liệu không.

Nếu một tenant bị giới hạn ở một region, failover có thể cần một site thứ hai trong cùng vùng pháp lý hoặc một degraded mode. Không dùng geolocation DNS như cơ chế bảo đảm data residency; policy cần được áp dụng tại application/data layer.

## 19. Quy trình failover có kiểm soát

Một runbook failover cần phân biệt loại sự cố và quyền quyết định. Các bước cụ thể phụ thuộc topology, nhưng có thể theo thứ tự:

1. Xác nhận incident và xác định failure domain.
2. Pause rollout, config automation hoặc thay đổi không liên quan.
3. Xác định service và data set bị ảnh hưởng.
4. Đánh giá primary còn khả năng ghi hay không.
5. Đọc replication lag, watermark và RPO dự kiến.
6. Fence primary cũ hoặc xác minh protocol đã thu hồi quyền ghi.
7. Promote secondary theo database/queue procedure.
8. Xác minh write authority duy nhất và consistency.
9. Kiểm tra workload, secrets, certificates, config và capacity ở site đích.
10. Cập nhật global load balancer/DNS/traffic weights.
11. Drain connection hoặc xử lý client cũ theo policy.
12. Chạy smoke test và transaction test an toàn.
13. Theo dõi error rate, latency, saturation, replication và business metric.
14. Ghi nhận thời điểm, dữ liệu có thể mất và quyết định đã thực hiện.

~~~mermaid
flowchart TD
    A[Phát hiện site lỗi] --> B[Pause rollout và xác định phạm vi]
    B --> C[Đánh giá primary và replication]
    C --> D{Có thể xác minh quyền ghi an toàn?}
    D -->|Không| E[Giữ traffic hạn chế / incident escalation]
    D -->|Có| F[Fence primary cũ]
    F --> G[Promote secondary]
    G --> H[Verify data role, lag và consistency]
    H --> I[Kiểm tra workload và capacity]
    I --> J[Chuyển traffic từng bước]
    J --> K[Smoke test và business verification]
    K --> L[Theo dõi và ghi nhận kết quả]
~~~

### Chuyển traffic trước hay promote data trước?

Với write workload active-passive, thông thường phải bảo đảm secondary có quyền ghi an toàn trước khi đưa write traffic đến đó. Chuyển traffic trước khi database sẵn sàng có thể tạo lỗi ghi hoặc ghi vào replica read-only.

Nếu dịch vụ read-only và replica có thể phục vụ stale data theo policy, có thể chuyển một phần read traffic trước. Quyết định phụ thuộc data contract, không áp dụng một thứ tự cho mọi service.

### Failover không tự động có nghĩa là thành công

Sau khi traffic chuyển, cần xác minh:

- Request đến site dự phòng.
- Runtime chạy đúng artifact/config.
- Write path hoạt động và không có hai writer.
- Data lag hoặc data loss nằm trong RPO đã chấp nhận.
- Queue/scheduler ownership đúng.
- Error rate và business metric đạt.
- Dependency bên ngoài hoạt động từ site mới.

## 20. DNS failover runbook và kiểm tra sau thay đổi

Một runbook DNS nên ghi rõ:

- Zone và record cần thay.
- TTL hiện tại và thời điểm đã giảm TTL nếu có.
- Health-check policy và threshold.
- Primary/secondary endpoint.
- Người hoặc automation có quyền thay đổi.
- Cách kiểm tra authoritative answer.
- Cách kiểm tra qua nhiều recursive resolver.
- Cách xác minh client traffic thực tế.
- Cách rollback record nếu site đích không ổn định.

### Kiểm tra authoritative và recursive answer

Sau khi cập nhật record, kiểm tra authoritative server trước, sau đó kiểm tra resolver từ các mạng khác nhau. Hai kết quả có thể khác nhau trong thời gian cache cũ còn hiệu lực.

Có thể dùng công cụ DNS query theo môi trường được phê duyệt. Không kết luận failover hoàn tất chỉ vì một lệnh dig hoặc nslookup trả về IP mới.

### Theo dõi traffic thật

Quan sát access log hoặc metric theo site/region để biết request thực tế đã chuyển đến đâu. Gắn region/site label vào telemetry. Theo dõi cả client còn kết nối đến site cũ và tỷ lệ lỗi của các request đó.

## 21. Failback: đưa traffic về site ban đầu

Failback thường phức tạp hơn failover vì site cũ có thể đã tụt dữ liệu hoặc cấu hình trong thời gian ngừng hoạt động.

Không chuyển traffic về chỉ vì site cũ đã ping được hoặc Pod đã Ready.

Một quy trình failback có thể:

1. Xác nhận nguyên nhân sự cố đã được sửa.
2. Kiểm tra hạ tầng, network, registry, identity và capacity.
3. Rebuild hoặc cập nhật workload theo desired state hiện tại.
4. Đưa site cũ trở lại ở vai trò replica/read-only trước.
5. Đồng bộ dữ liệu từ primary hiện tại về site cũ.
6. Đối chiếu watermark, transaction và business invariant.
7. Xác nhận site cũ đủ capacity và dependency.
8. Chọn thời điểm chuyển write ownership theo protocol.
9. Fence writer hiện tại nếu cần và promote role mới theo runbook.
10. Chuyển traffic từng bước, theo dõi metric và connection.
11. Giữ khả năng quay lại site đang phục vụ nếu có vấn đề.
12. Kết thúc khi data consistency, workload health và traffic ổn định.

### Tránh failback ngay sau khi failover

Nếu nguyên nhân gốc chưa được xử lý, chuyển traffic qua lại có thể tạo flap và tăng rủi ro. Giữ site đang phục vụ làm primary cho đến khi có kế hoạch failback được kiểm tra và phê duyệt theo quy trình.

## 22. Ví dụ: active-passive với DNS và database replica

Giả sử orders-api chạy ở Region A và Region B:

- Region A là primary, nhận read/write traffic.
- Region B chạy standby workload và database replica async.
- Global DNS trả endpoint Region A khi health policy đạt.
- Dữ liệu được replicate từ A sang B.

Khi Region A mất kết nối:

1. Monitoring phát hiện lỗi từ nhiều vantage point.
2. Incident commander xác nhận Region A không thể phục vụ.
3. Team database kiểm tra replication watermark ở B.
4. Primary A được fence hoặc xác minh không thể tiếp tục ghi.
5. Database B được promote theo quy trình.
6. Team ứng dụng xác minh secret, config, workload và connection pool ở B.
7. DNS/global routing chuyển traffic sang B.
8. Team kiểm tra authoritative và recursive DNS answer.
9. Theo dõi traffic thực tế, error rate, latency và order completion.
10. Đối chiếu giao dịch gần watermark cuối và ghi nhận phần dữ liệu có thể mất theo RPO.

Nếu async replication còn lag 20 giây tại thời điểm sự cố, một số transaction đã được primary A xác nhận có thể chưa xuất hiện ở B. Không được giả định mọi order đều đã chuyển. Cần reconciliation từ log/ledger hoặc nguồn giao dịch phù hợp trước khi đóng incident.

Các con số trong ví dụ chỉ minh họa. RPO thực tế phụ thuộc database, replication mode và dữ liệu được xác nhận tại thời điểm failover.

## 23. Ví dụ: active-active theo home region của tenant

Một SaaS có Region A và Region B cùng phục vụ API. Mỗi tenant có home region và dữ liệu được ghi tại region đó.

- Tenant thuộc A được route write về A.
- Tenant thuộc B được route write về B.
- Site còn lại có thể phục vụ read theo consistency policy.
- Global routing chọn site gần người dùng nhưng application routing vẫn tôn trọng tenant ownership.

Khi Region A gặp sự cố:

1. Xác định tenant A bị ảnh hưởng.
2. Kiểm tra replica/backup và RPO của tenant data.
3. Fence write authority ở A.
4. Chuyển ownership tenant sang B theo lease/fencing protocol.
5. Cập nhật routing metadata cho tenant.
6. Kiểm tra idempotency và queue consumer.
7. Mở write traffic theo từng nhóm tenant.
8. Theo dõi conflict, duplicate và data reconciliation.

Không chỉ thay DNS toàn hệ thống nếu tenant ở B vẫn hoạt động bình thường. Routing theo tenant có thể giảm blast radius, nhưng cần bảo đảm metadata ownership nhất quán và không có hai region cùng nhận quyền ghi.

## 24. Diễn tập failover và đo thời gian phục hồi

Kế hoạch multi-site chỉ đáng tin khi được diễn tập. Một sơ đồ kiến trúc hoặc runbook chưa được thử có thể thiếu quyền, credential, DNS access hoặc dependency cần thiết.

Diễn tập nên bao gồm:

- Site mất network nhưng process vẫn chạy.
- Database primary mất khả năng phục vụ.
- Registry hoặc identity endpoint không truy cập được.
- DNS provider chậm hoặc resolver cache cũ.
- Replication lag vượt ngưỡng.
- Một region thiếu capacity.
- Queue consumer hoặc scheduler còn chạy ở site cũ.
- Failback sau khi site phục hồi.

### Đo RTO thực tế

Ghi timestamp cho từng bước: detect, declare, fence, promote, route, first successful request và business recovery. So sánh với RTO mục tiêu để tìm bước chiếm nhiều thời gian.

### Đo RPO thực tế

So sánh transaction/event cuối cùng được xác nhận ở primary với dữ liệu có thể đọc/ghi sau promote. Đánh giá cả dữ liệu trong database, queue, object storage và hệ thống phụ trợ.

Không dùng “replication lag gần 0” làm bằng chứng duy nhất nếu chưa đối chiếu transaction commit semantics.

### Diễn tập có giới hạn

Bắt đầu trong môi trường thử nghiệm hoặc với một workload nhỏ. Xác định blast radius, rollback plan và người có quyền dừng diễn tập. Không mô phỏng sự cố bằng cách ngắt production network hoặc tắt primary mà không có kế hoạch được phê duyệt.

## 25. Quan sát multi-site health và traffic

Dashboard cần phân biệt trạng thái theo site và toàn hệ thống:

- Site health và readiness.
- Traffic weight và request volume theo region.
- DNS answer/TTL và resolver observation nếu có.
- Connection mới/cũ và draining status.
- Error rate, p95/p99 latency và saturation.
- Database role, replication lag và watermark.
- Queue lag, consumer ownership và scheduler lease.
- Cache hit/miss và warm-up load.
- Business transaction success và reconciliation.
- Capacity còn lại sau khi mất một site.

### Tránh tổng hợp làm che lỗi

Nếu Region A nhận 90% traffic và Region B nhận 10%, metric toàn hệ thống có thể che lỗi ở B hoặc làm chậm phát hiện khi A suy giảm. Luôn phân tích theo site, version, tenant cohort và request class.

### Alert theo trạng thái và tác động

Ví dụ alert:

- Site unhealthy kéo dài qua nhiều health interval.
- DNS answer còn trỏ vào site đã bị loại.
- Replica lag vượt RPO budget.
- Hai site cùng báo primary cho cùng partition.
- Remaining site vượt capacity guardrail.
- Queue/scheduler ownership trùng.
- Business success rate giảm sau traffic shift.

Alert split-brain hoặc write ownership conflict cần severity cao vì có thể gây hỏng dữ liệu.

## 26. Các lỗi thiết kế và vận hành thường gặp

- **Tin TTL là thời gian failover chính xác:** resolver và client có thể giữ câu trả lời cũ lâu hơn.
- **Chỉ đổi DNS:** database, queue và session chưa chắc đã sẵn sàng.
- **Health check quá nông:** endpoint xanh nhưng nghiệp vụ không thể ghi.
- **Health check quá sâu hoặc dùng chung dependency:** có thể loại tất cả site cùng lúc.
- **Không fence primary cũ:** hai site cùng ghi và tạo split-brain.
- **Promote replica chưa kiểm tra lag:** dữ liệu đã xác nhận có thể bị mất.
- **Dùng active-active nhưng không có conflict policy:** update ghi đè hoặc transaction sai.
- **Chỉ test từ một resolver:** bỏ qua cache và khác biệt mạng.
- **Không drain connection:** client tiếp tục gửi request đến site cũ.
- **Bỏ qua queue và scheduler:** job chạy trùng hoặc message bị bỏ sót.
- **Không tính capacity khi mất site:** region còn lại bị overload.
- **Failback quá sớm:** site cũ chưa đồng bộ dữ liệu hoặc chưa ổn định.
- **Chỉ diễn tập traffic shift:** không kiểm tra write authority và data reconciliation.
- **Dùng geolocation routing để bảo đảm residency:** DNS không kiểm soát toàn bộ đường đi và lưu trữ dữ liệu.
- **Không lưu lại RPO thực tế:** incident report không phản ánh dữ liệu đã mất hoặc chưa xác định.

## 27. Checklist thiết kế multi-site deployment

### Kiến trúc và failure domain

- [ ] Mục tiêu availability, latency, DR và data locality được xác định.
- [ ] Failure domain chung giữa các site được lập danh sách.
- [ ] Active-active hoặc active-passive phù hợp với data model.
- [ ] Artifact, config, secrets và certificates có ở site dự phòng.
- [ ] Site dự phòng có capacity cho failure scenario.
- [ ] Registry, identity, DNS và control plane có phương án dự phòng.

### Traffic steering và DNS

- [ ] DNS/global routing policy và health check được định nghĩa.
- [ ] TTL và negative caching được hiểu theo client/resolver thực tế.
- [ ] Đã đo thời gian chuyển traffic qua nhiều resolver.
- [ ] Connection draining, session affinity và retry được xử lý.
- [ ] Có cách xác minh traffic thực tế theo site.
- [ ] Data locality policy được áp dụng ngoài DNS.

### Dữ liệu và consistency

- [ ] RPO/RTO được xác định theo từng workload/data class.
- [ ] Replication mode, lag và watermark được theo dõi.
- [ ] Có quy tắc promote và write ownership rõ.
- [ ] Primary cũ có fencing mechanism.
- [ ] Active-active có partition/ownership hoặc conflict resolution.
- [ ] Queue, scheduler, object storage và session state có recovery plan.
- [ ] Có reconciliation cho transaction/event gần thời điểm failover.

### Vận hành và phục hồi

- [ ] Runbook failover có owner và quyền quyết định.
- [ ] Failback có quy trình đồng bộ và chuyển ownership.
- [ ] Capacity, autoscaling và degraded mode đã được kiểm tra.
- [ ] Dashboard hiển thị site health, traffic, lag và business metrics.
- [ ] Đã diễn tập và đo RTO/RPO thực tế.
- [ ] Incident record lưu thời điểm, quyết định và data loss nếu có.

## Kết luận

Chuyển traffic liên vùng chỉ là một phần của multi-site failover. DNS TTL và cache có thể khiến client tiếp tục đến site cũ; connection đang mở có thể không chịu ảnh hưởng của DNS update; replication có thể còn lag; queue, session và scheduler có thể vẫn giữ state ở site cũ. Vì vậy, routing, data ownership, capacity và recovery phải được thiết kế cùng nhau.

Với active-passive, cần fence primary cũ, xác minh replica và promote trước khi đưa write traffic đến site dự phòng. Với active-active, cần ownership hoặc conflict resolution rõ cho từng loại dữ liệu, cùng cơ chế chống ghi trùng và split-brain. Failback phải chờ site phục hồi, đồng bộ dữ liệu và chuyển vai trò theo runbook. Diễn tập thường xuyên, đo RTO/RPO thực tế và theo dõi traffic theo site giúp đội vận hành biết hệ thống có thể phục hồi đến mức nào khi một địa điểm mất khả năng phục vụ.

