# Đo thời gian khôi phục toàn bộ chuỗi phụ thuộc

Một dịch vụ có thể khôi phục database trong 20 phút, tạo lại cluster trong 15 phút và triển khai ứng dụng trong 10 phút, nhưng người dùng vẫn phải chờ hàng giờ mới sử dụng được dịch vụ. Nguyên nhân thường nằm ở những bước bị bỏ sót khi lập kế hoạch: phát hiện và tuyên bố sự cố, cấp quyền khẩn cấp, khôi phục khóa mã hóa, dựng DNS và network, chờ nhà cung cấp, đồng bộ dữ liệu, khởi động consumer, kiểm tra tính toàn vẹn, chuyển lưu lượng và xác nhận hành trình nghiệp vụ.

Vì vậy, thời gian khôi phục cần được đo trên toàn bộ chuỗi phụ thuộc từ lúc dịch vụ bị gián đoạn đến khi dịch vụ thực sự có thể phục vụ lại theo tiêu chí đã thống nhất. Operational Readiness Review (ORR) phải kiểm tra được chuỗi này bằng một bài diễn tập có dấu thời gian, owner, bằng chứng và kết quả nghiệp vụ. Một báo cáo chỉ ghi thời gian restore của database hoặc thời gian pipeline chạy xong không chứng minh rằng dịch vụ đã đạt Recovery Time Objective (RTO).

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc đo toàn bộ thời gian khôi phục kết nối trực tiếp với khả năng bàn giao an toàn: nhóm vận hành phải biết cần gọi ai, phụ thuộc nào phải có trước, bước nào có thể chạy song song, nút thắt nằm ở đâu và điều kiện nào cho phép mở lại traffic. Mục tiêu là biến RTO thành một kết quả có thể đo, lặp lại và cải thiện thay vì một con số ước lượng trong tài liệu.

## 1. Xác định chính xác thời điểm bắt đầu và kết thúc RTO

RTO là khoảng thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn. Để đo được, tổ chức phải thống nhất sự kiện bắt đầu, sự kiện kết thúc và tiêu chí xác nhận dịch vụ đã phục hồi.

### Các mốc thời gian cần phân biệt

| Mốc | Ý nghĩa | Ví dụ bằng chứng |
|---|---|---|
| Disruption start | Thời điểm dịch vụ bắt đầu không đáp ứng mức phục vụ đã cam kết | SLI breach, synthetic check, incident timeline |
| Detection | Thời điểm monitoring hoặc người dùng phát hiện vấn đề | Alert timestamp, support ticket |
| Declaration | Thời điểm incident được tuyên bố và quy trình khôi phục được kích hoạt | Incident record, incident commander log |
| Recovery decision | Thời điểm chọn phương án khôi phục và phạm vi cần phục hồi | Quyết định DR/failover được ghi nhận |
| Recovery start | Thời điểm bắt đầu thao tác khôi phục kỹ thuật | Pipeline run, restore job, change record |
| Technical ready | Hạ tầng và ứng dụng đã chạy, các health check kỹ thuật đạt | Deployment status, endpoint health |
| Service usable | Hành trình nghiệp vụ tối thiểu hoàn tất, dữ liệu và kiểm soát cần thiết được xác minh | Synthetic transaction, business validation |
| Traffic reopened | Lưu lượng người dùng được mở lại theo phạm vi đã duyệt | Load balancer/DNS/route change |
| Normal operation | Dịch vụ trở lại mức năng lực và vận hành bình thường theo tiêu chí | SLI/SLO, queue backlog, on-call handover |

Trong nhiều chính sách, RTO được tính từ lúc gián đoạn bắt đầu đến lúc dịch vụ được khôi phục. Một số tổ chức dùng thời điểm incident được tuyên bố làm mốc chính thức. Dù chọn định nghĩa nào, phải ghi cả disruption start, detection, declaration và service usable để nhìn thấy thời gian mất đi trong phát hiện và điều phối.

Không nên kết thúc phép đo tại technical ready nếu người dùng chưa thể hoàn tất hành trình. Ví dụ, pod đã healthy nhưng database chưa có dữ liệu, certificate chưa được cấp hoặc payment provider chưa được kết nối thì dịch vụ chưa thực sự phục vụ được.

### Định nghĩa service usable

Service usable là trạng thái đáp ứng một tập tiêu chí được thống nhất trước. Tùy dịch vụ, các tiêu chí có thể gồm:

- Endpoint và các phụ thuộc thiết yếu có thể truy cập.
- Xác thực và phân quyền hoạt động đúng.
- Dữ liệu nằm trong giới hạn RPO và đã vượt qua kiểm tra toàn vẹn.
- Một giao dịch hoặc hành trình nghiệp vụ đại diện hoàn tất thành công.
- Không có lỗi nghiêm trọng hoặc lỗi dữ liệu chưa được kiểm soát.
- SLI quan trọng đạt ngưỡng phục hồi đã định.
- Có telemetry, cảnh báo và người trực nhận trách nhiệm.
- Lưu lượng được mở theo mức an toàn và có khả năng dừng/rollback.

Nếu dịch vụ có nhiều mức phục vụ, hãy định nghĩa riêng thời điểm khôi phục tối thiểu (minimum viable service) và thời điểm trở lại normal operation. Ví dụ, chế độ read-only có thể phục hồi trước, còn xử lý ghi và backlog chỉ trở lại sau khi hoàn tất đối soát. Không gộp hai mốc thành một nếu chúng có ý nghĩa nghiệp vụ khác nhau.

## 2. Phân biệt RTO, RPO và thời gian trở lại bình thường

RTO và Recovery Point Objective (RPO) đo hai khía cạnh khác nhau:

- **RTO:** Dịch vụ cần bao lâu để có thể phục vụ trở lại.
- **RPO:** Tổ chức chấp nhận mất tối đa bao nhiêu dữ liệu tính theo thời gian.

Một dịch vụ có thể đạt RTO nhưng không đạt RPO: hệ thống mở lại nhanh nhưng dữ liệu được khôi phục từ backup quá cũ. Ngược lại, dữ liệu có thể được bảo toàn gần như đầy đủ nhưng quá trình restore, kiểm tra và mở traffic mất quá lâu nên không đạt RTO.

Ngoài ra, cần theo dõi thời gian từ service usable đến normal operation. Trong khoảng này, hệ thống có thể đang chạy với capacity giảm, cache lạnh, queue backlog, consumer chưa bắt kịp hoặc một số chức năng bị tắt.

| Chỉ số | Câu hỏi | Cách đo |
|---|---|---|
| RTO actual | Bao lâu để dịch vụ phục vụ lại? | Disruption start đến service usable theo định nghĩa |
| RPO actual | Dữ liệu mới nhất được phục hồi cách thời điểm sự cố bao lâu? | So sánh timestamp/sequence của dữ liệu cuối cùng có thể khôi phục với thời điểm disruption |
| Time to normal | Bao lâu để trở lại năng lực vận hành bình thường? | Service usable đến khi SLI, capacity, backlog và chức năng đạt tiêu chí normal |
| Detection time | Bao lâu để phát hiện? | Disruption start đến detection |
| Decision time | Bao lâu để tuyên bố và chọn phương án? | Detection hoặc declaration đến recovery decision |
| Technical recovery time | Bao lâu để dựng lại thành phần kỹ thuật? | Recovery start đến technical ready |
| Validation/cutover time | Bao lâu để xác minh và mở traffic? | Technical ready đến service usable/traffic reopened |

Mỗi chỉ số phải có định nghĩa và nguồn thời gian thống nhất. Không cộng RTO với RPO hoặc dùng thời gian backup hoàn thành thay cho RPO.

## 3. Lập bản đồ toàn bộ chuỗi phụ thuộc phục hồi

Để đo RTO end-to-end, cần liệt kê các thành phần phải hoạt động trước khi hành trình nghiệp vụ được phục hồi. Chuỗi phụ thuộc thường rộng hơn runtime architecture vì quá trình khôi phục còn cần các dịch vụ điều khiển và công cụ vận hành.

### Các nhóm phụ thuộc thường gặp

| Nhóm | Thành phần | Câu hỏi khi phục hồi |
|---|---|---|
| Điều phối sự cố | Incident commander, người phê duyệt, liên hệ khẩn cấp | Ai có quyền tuyên bố DR, chọn vùng và mở traffic? |
| Danh tính và quyền | SSO, IAM, deployment role, break-glass | Có thể đăng nhập và thực hiện khôi phục khi identity chính lỗi không? |
| Network | VPC/VNet, route, firewall, peering, VPN | Đường kết nối giữa các thành phần đã được dựng và kiểm tra chưa? |
| DNS và traffic | DNS zone, resolver, load balancer, WAF, CDN | Có thể chuyển client đến môi trường phục hồi và thời gian hội tụ là bao lâu? |
| Khóa và secrets | KMS, HSM, secret manager, certificate authority | Có thể giải mã backup, lấy credential và cấp certificate không? |
| Backup catalog/storage | Backup index, object storage, snapshot repository | Có tìm và tải đúng bản backup trong thời gian mục tiêu không? |
| IaC và control plane | Repository, state backend, provider API, cluster control plane | Có thể dựng lại hạ tầng và quản lý tài nguyên không? |
| Compute/runtime | VM, container platform, node pool, runtime và agent | Có đủ capacity để chạy dịch vụ và worker không? |
| Dữ liệu | Database, object storage, search index, schema và transaction log | Restore, replay và kiểm tra consistency mất bao lâu? |
| Messaging | Broker, queue, topic, consumer group, outbox | Có thể khôi phục luồng sự kiện và xử lý backlog không? |
| Ứng dụng | Image, package, config, migration, feature flag | Có thể triển khai đúng phiên bản và tương thích dữ liệu không? |
| Observability | Log, metric, trace, alert, dashboard | Có thể quan sát và nhận cảnh báo ngay sau khi phục hồi không? |
| Bên ngoài | Payment gateway, SaaS, nhà cung cấp, allowlist | Provider có chấp nhận endpoint, credential và traffic mới không? |
| Nghiệp vụ | Business owner, support, đối soát và consumer | Ai xác nhận giao dịch, dữ liệu và hành trình đã đúng? |

Một dịch vụ có thể có nhiều nhánh phụ thuộc song song. Ví dụ, database restore và provisioning cluster có thể chạy đồng thời nếu network, quyền và storage đã sẵn sàng. Nhưng application deployment có thể phải chờ cả hai. Cần thể hiện quan hệ trước/sau thay vì chỉ liệt kê các thành phần.

### Sơ đồ phụ thuộc phục hồi minh họa

~~~mermaid
flowchart TD
    A[Incident declared] --> B[Recovery authority and access]
    B --> C[Network, DNS and security baseline]
    B --> D[Keys, secrets and backup catalog]
    C --> E[Compute and platform]
    D --> F[Locate and restore data]
    E --> G[Deploy application]
    F --> G
    G --> H[Connect messaging and external providers]
    H --> I[Technical and data validation]
    I --> J[Business transaction validation]
    J --> K[Traffic ramp-up]
    K --> L[Service usable]
    L --> M[Normal operation and handover]
~~~

Đây là sơ đồ rút gọn. Trong môi trường thực tế, DNS, KMS, registry, state backend hoặc observability có thể có phụ thuộc bootstrap riêng. Cần vẽ thêm những thành phần dùng chung mà bản thân quy trình khôi phục phụ thuộc vào.

## 4. Xác định critical path thay vì cộng thời gian mọi bước

Khi nhiều công việc có thể thực hiện song song, tổng RTO không bằng tổng thời lượng của tất cả task. Thời gian khôi phục bị chi phối bởi đường phụ thuộc dài nhất (critical path), cộng các khoảng chờ và điểm đồng bộ cần thiết.

Ví dụ:

- Nhánh A: dựng network và compute mất 35 phút.
- Nhánh B: tìm backup, cấp khóa và restore database mất 70 phút.
- Nhánh C: dựng DNS và chuẩn bị certificate mất 25 phút.
- Ứng dụng chỉ được triển khai khi A và B hoàn tất; mở traffic cần cả ứng dụng và C.

Nếu A, B và C thực sự chạy song song sau khi có quyền bootstrap, thời gian chờ đến khi cả ba hoàn tất là nhánh dài nhất, tức 70 phút, chứ không phải 130 phút. Sau đó mới cộng các bước tuần tự như deploy, validation và cutover. Nếu B cần network từ A trước khi tải backup, một phần nhánh B không thể chạy song song và critical path sẽ dài hơn.

### Cách dựng dependency graph

Với mỗi task, ghi:

| Trường | Ý nghĩa |
|---|---|
| Task ID | Mã duy nhất để liên kết timeline và bằng chứng |
| Owner | Nhóm hoặc vai trò chịu trách nhiệm |
| Predecessors | Task phải hoàn thành trước |
| Start condition | Điều kiện để bắt đầu |
| Duration | Thời gian thực hiện đo được |
| Wait time | Thời gian chờ phê duyệt, provider, quota hoặc tài nguyên |
| Parallelizable | Có thể chạy đồng thời với task nào |
| Evidence | Log, job ID, ticket hoặc timestamp xác nhận |
| Failure/retry path | Cách xử lý khi task thất bại hoặc phải chạy lại |

### Công thức ước lượng

Với một chuỗi tuần tự, thời gian đường đó bằng tổng thời lượng của các bước và thời gian chờ trên đường. Với các nhánh song song, thời gian đến điểm hợp nhất bằng nhánh hoàn tất muộn nhất:

\[
T_{\text{merge}} = \max(T_1, T_2, \ldots, T_n)
\]

Tổng thời gian đến service usable được xác định bởi critical path của đồ thị phụ thuộc, bao gồm các gate và thời gian chờ thực tế. Công thức này là cách mô hình hóa; phép đo cuối cùng vẫn phải lấy từ timestamp của bài diễn tập.

Đừng đánh dấu một bước là song song chỉ vì hai nhóm có thể bắt đầu cùng lúc. Nếu cả hai cần cùng một người phê duyệt, một credential, một quota hoặc một endpoint chưa tồn tại, thời gian thực tế có thể bị tuần tự hóa.

## 5. Bao gồm cả thời gian con người và thời gian chờ

Một kế hoạch khôi phục thường đo thời gian chạy lệnh nhưng bỏ qua thời gian chờ. Trong sự cố thật, thời gian chờ có thể chiếm phần lớn RTO:

- Chờ phát hiện và xác nhận mức độ nghiêm trọng.
- Chờ incident commander hoặc decision maker tham gia.
- Chờ quyền break-glass hoặc người có quyền cấp credential.
- Chờ phê duyệt thay đổi, quota hoặc tài nguyên từ nền tảng.
- Chờ nhà cung cấp hỗ trợ hoặc cập nhật allowlist.
- Chờ certificate, DNS propagation hoặc cache resolver hết TTL.
- Chờ backup được tìm, tải hoặc giải mã.
- Chờ data owner xác nhận consistency.
- Chờ business owner xác nhận có thể mở traffic.

Không loại các khoảng chờ này khỏi RTO chỉ vì chúng không phải thời gian chạy kỹ thuật. Nếu tổ chức muốn báo cáo riêng thời gian kỹ thuật và thời gian điều phối, có thể tách thành các chỉ số thành phần nhưng vẫn giữ end-to-end RTO.

### Phân biệt thời gian làm và thời gian chờ

| Loại | Ví dụ | Cách cải thiện |
|---|---|---|
| Active work | Chạy restore, dựng cluster, deploy ứng dụng | Tự động hóa, tối ưu throughput, chuẩn hóa runbook |
| Queue/wait | Chờ phê duyệt hoặc người có quyền | Ủy quyền trước, on-call roster, break-glass có audit |
| Provider wait | Chờ quota, support hoặc thay đổi allowlist | Thỏa thuận trước, quota dự phòng, quy trình escalation |
| Data wait | Chờ replication, replay hoặc consistency check | Tối ưu backup/log, kiểm thử throughput, chia batch |
| Propagation | DNS, certificate, route, cache | Hạ TTL phù hợp trước kế hoạch, kiểm thử resolver thực tế |
| Coordination | Chờ nhóm khác xác nhận xong dependency | Incident bridge, task owner, dependency dashboard |

Mỗi khoảng chờ cần có owner và cách giảm. Một bước không có owner hoặc kênh escalation là rủi ro RTO vì không ai chịu trách nhiệm làm nó tiến triển.

## 6. Xây dựng ngân sách RTO cho từng giai đoạn

Ngân sách RTO chia mục tiêu tổng thành các khoảng thời gian có thể quản lý. Nó giúp nhóm biết bước nào được phép tiêu thụ bao nhiêu thời gian và khi nào cần escalation.

Ví dụ một dịch vụ có RTO mục tiêu 180 phút:

| Giai đoạn | Ngân sách tham khảo | Kết quả cần đạt |
|---|---:|---|
| Phát hiện và xác nhận | 10 phút | Sự cố được xác nhận, mức ảnh hưởng rõ |
| Tuyên bố và quyết định | 10 phút | Chọn vùng/phương án, chỉ định incident lead |
| Cấp quyền và bootstrap | 15 phút | Có identity, network nền và quyền thao tác |
| Dựng hạ tầng | 30 phút | Compute, platform và endpoint cần thiết sẵn sàng |
| Khôi phục dữ liệu | 45 phút | Dữ liệu được restore trong giới hạn RPO |
| Kết nối phụ thuộc | 15 phút | DNS, KMS, messaging và provider thiết yếu hoạt động |
| Deploy ứng dụng | 15 phút | Đúng artifact và cấu hình được triển khai |
| Validation và cutover | 20 phút | Kiểm tra dữ liệu/hành trình và mở traffic an toàn |
| **Tổng ngân sách sử dụng** | **160 phút** | |
| **Dự phòng biến động** | **20 phút** | Sai lệch, retry và thời gian chờ ngoài dự kiến |
| **RTO mục tiêu** | **180 phút** | |

Đây là ví dụ lập ngân sách theo giai đoạn. Nếu dựng hạ tầng và restore dữ liệu có thể chạy song song, tổng thực tế sẽ dựa trên critical path; không được cộng máy móc mọi dòng. Ngược lại, nếu một bước restore cần network hoặc KMS được dựng trước, phần thời gian đó phải được mô hình hóa đúng.

### Đặt buffer dựa trên biến động

Buffer không nên là một tỷ lệ tùy ý. Hãy dùng kết quả nhiều lần diễn tập để xác định độ biến động của từng bước, thời gian chờ hiếm gặp và khả năng retry. Những bước có duration biến động lớn như tải backup, cấp quota hoặc provider failover cần buffer và phương án dự phòng rõ hơn.

Nếu một bước đã tiêu hết ngân sách, incident lead cần biết việc gì có thể chạy song song, phương án rút gọn nào được phê duyệt và ai có quyền quyết định. Không cắt validation dữ liệu hoặc bảo mật chỉ để đạt con số RTO.

## 7. Đo thời gian từng thành phần trong chuỗi phục hồi

Mỗi dependency cần có thời điểm bắt đầu, hoàn thành và tiêu chí hoàn thành. Chỉ đo thời gian của lệnh không đủ nếu công việc còn phải chờ xác minh.

### Identity và quyền truy cập

Đo thời gian để incident team đăng nhập, nhận quyền, xác thực MFA, lấy credential triển khai và truy cập các hệ thống cần thiết. Kiểm tra cả tình huống identity provider chính bị ảnh hưởng. Quyền break-glass phải được thử trong điều kiện gần thực tế, có audit và người chịu trách nhiệm.

### Network, DNS và traffic

Đo thời gian dựng network, route, firewall, peering, load balancer, WAF, DNS record và resolver. Đừng kết thúc khi record đã được cập nhật; đo đến khi resolver và client đại diện thực sự truy cập được endpoint mới. Ghi lại TTL, cache DNS và thời gian hội tụ.

### KMS, secrets và certificate

Đo thời gian lấy quyền giải mã, truy cập secret manager, cấp hoặc khôi phục certificate, cập nhật trust chain và xác minh workload identity. Nếu khóa nằm trong HSM hoặc vùng khác, ghi thời gian phối hợp và điều kiện mở khóa.

### Backup catalog, storage và data restore

Đo từ lúc tìm được backup phù hợp đến khi dữ liệu đã restore, replay transaction log và vượt qua consistency check. Tách:

- Thời gian tìm và xác định đúng recovery point.
- Thời gian cấp quyền và lấy khóa giải mã.
- Thời gian tải snapshot hoặc backup.
- Thời gian restore vật lý/logical.
- Thời gian replay WAL/binlog/transaction log.
- Thời gian chạy migration hoặc rebuild index.
- Thời gian kiểm tra row count, checksum, invariant và dữ liệu nghiệp vụ.

Restore job báo completed không đồng nghĩa dữ liệu đã sẵn sàng cho ứng dụng. Một database có thể mở cổng nhưng vẫn đang recovery, thiếu index, lag replica hoặc chưa qua kiểm tra consistency.

### Compute, platform và application

Đo provisioning node/cluster, bootstrap agent, policy, runtime, deploy artifact, migration, secret injection và readiness. Tính cả thời gian tải image nếu registry hoặc network ở vùng phục hồi chưa được làm nóng.

### Messaging và external providers

Đo thời gian tạo topic/queue, khôi phục subscription, cấp credential, kiểm tra consumer group, cấu hình callback và allowlist. Nếu cần replay backlog, đo thời gian bắt đầu xử lý và thời gian đạt độ trễ message chấp nhận được.

### Observability và vận hành

Đo thời gian khôi phục log/metric/trace, dashboard, alert rule, notification route và quyền truy cập. Dịch vụ không nên được mở traffic nếu nhóm trực không thể quan sát lỗi hoặc nhận cảnh báo cần thiết.

## 8. Xác định bottleneck và các bước bị đánh giá thấp

Sau mỗi bài diễn tập, so sánh duration thực tế với ngân sách. Bước có thời gian dài nhất chưa chắc là nút thắt dễ cải thiện nhất; cần xem nó nằm trên critical path hay có thể chạy song song.

Các bottleneck thường gặp:

- Backup nằm ở region khác và throughput tải thấp hơn giả định.
- Khóa mã hóa hoặc quyền truy cập backup chỉ một nhóm nhỏ có thể cấp.
- IaC state backend phụ thuộc vào chính hạ tầng đang bị mất.
- DNS TTL hoặc resolver cache làm traffic chuyển chậm.
- Database restore nhanh nhưng replay transaction log kéo dài.
- Schema migration hoặc index rebuild cần chạy sau restore.
- Image và package không có sẵn ở region phục hồi.
- External provider cần allowlist endpoint hoặc cấp credential mới.
- Queue backlog lớn hơn năng lực consumer sau khi phục hồi.
- Business validation cần người có thẩm quyền nhưng không có lịch trực.
- Observability được khôi phục sau cùng nên nhóm thiếu tín hiệu trong phần lớn quá trình.

### Phân tích thời gian chờ và thời gian thực hiện

Với mỗi bước, so sánh:

\[
T_{\text{elapsed}} = T_{\text{active}} + T_{\text{wait}}
\]

Nếu active work chỉ 5 phút nhưng chờ phê duyệt 40 phút, tối ưu script sẽ không cải thiện đáng kể RTO. Nếu restore mất 70 phút do throughput, cần xem backup format, parallel restore, network, storage và recovery point. Nếu DNS propagation chiếm 30 phút, cần xem TTL, resolver và quy trình chuyển traffic.

Không tối ưu một bước đơn lẻ nếu nó không nằm trên critical path hoặc không giảm rủi ro. Ví dụ, giảm thời gian tạo dashboard từ 10 xuống 2 phút không cải thiện RTO nếu database restore vẫn mất 90 phút và dashboard không chặn service usable. Tuy nhiên, observability vẫn cần sẵn sàng đủ sớm để vận hành an toàn.

## 9. Tính toán và đo throughput của khôi phục dữ liệu

Thời gian restore dữ liệu phụ thuộc vào kích thước backup, tốc độ đọc/ghi, giải nén, mã hóa/giải mã, replay log và validation. Không nên ước lượng chỉ bằng kích thước file chia cho tốc độ mạng lý thuyết.

### Ước lượng ban đầu

Với một khối dữ liệu tuần tự:

\[
T_{\text{transfer}} \approx \frac{\text{Data size}}{\text{Effective throughput}}
\]

Effective throughput phải là tốc độ đo được qua toàn bộ đường truyền và storage thực tế. Tổng thời gian còn có thể gồm:

\[
T_{\text{restore}} =
T_{\text{locate}} +
T_{\text{transfer}} +
T_{\text{restore engine}} +
T_{\text{log replay}} +
T_{\text{validation}}
\]

Một số bước có thể chồng lấp, nhưng cần dùng timestamp thực tế để xác định critical path.

### Ví dụ

Một database có 600 GB backup. Đường truyền và storage cho effective throughput 300 MB/s, nên thời gian truyền lý thuyết khoảng 34 phút (dùng đơn vị thập phân). Nhưng thực tế còn 8 phút để xác định recovery point và lấy khóa, 12 phút giải nén/ghi vào database, 18 phút replay log và 10 phút validation. Nếu các bước tuần tự, thời gian dữ liệu gần 82 phút. Nếu replay bắt đầu trong khi một phần restore hoàn tất và hệ thống hỗ trợ song song, tổng có thể thấp hơn; phải đo bằng bài diễn tập.

Khi kích thước dữ liệu tăng, RTO có thể tăng tuyến tính hoặc phi tuyến tùy index, transaction log, IOPS, lock, CPU và giới hạn provider. Cần thử với dung lượng gần production, không suy ra từ một database nhỏ.

### Đo RPO cùng với RTO

Ghi timestamp hoặc sequence của transaction cuối cùng được khôi phục và so sánh với thời điểm disruption. Nếu backup snapshot lúc 02:00 và sự cố lúc 02:40, nhưng transaction log chỉ replay đến 02:35, RPO thực tế khoảng 5 phút. Cần kiểm tra dữ liệu đã commit, không chỉ file log đã tải xuống.

Không đánh đổi RPO để đạt RTO nếu chưa có quyết định rủi ro hợp lệ. Chọn backup cũ hơn có thể restore nhanh hơn nhưng gây mất dữ liệu vượt giới hạn.

## 10. Tính thời gian xử lý backlog và trở lại normal operation

Service usable có thể đến trước khi backlog được xử lý hết. Ví dụ API đã nhận request mới nhưng event consumer vẫn còn hàng triệu message cũ. Nếu backlog làm trễ hành trình hoặc tiêu thụ capacity, thời gian trở lại normal phải được đo riêng.

### Ước lượng thời gian drain queue

Nếu backlog có \(B\) message, consumer xử lý trung bình \(C\) message/giây và producer vẫn thêm \(P\) message/giây, tốc độ giảm backlog là \(C-P\). Khi \(C>P\):

\[
T_{\text{drain}} \approx \frac{B}{C-P}
\]

Ví dụ backlog 1.200.000 message, consumer xử lý 2.000 message/giây và producer tiếp tục thêm 500 message/giây. Tốc độ giảm ròng là 1.500 message/giây; thời gian drain ước tính khoảng 800 giây, tức 13 phút 20 giây. Đây là ước lượng lý tưởng; retry, partition skew, downstream limit và message lỗi có thể làm thời gian dài hơn.

Không tăng consumer concurrency vô hạn để drain nhanh. Tải replay có thể làm database hoặc provider quá tải, gây sự cố thứ cấp. Đặt tốc độ replay và theo dõi consumer lag, oldest message age, error rate, duplicate và downstream saturation.

### Phân biệt các mốc phục hồi

| Mốc | Ví dụ trạng thái |
|---|---|
| Minimum service usable | Người dùng có thể thực hiện hành trình tối thiểu; chức năng phụ có thể bị tắt |
| Full functional recovery | Các chức năng quan trọng đã hoạt động và dữ liệu được xác minh |
| Backlog within objective | Queue age/lag trở về giới hạn nghiệp vụ |
| Normal capacity | Capacity, latency và error rate đạt mức vận hành bình thường |
| Incident closed | Hành động khẩn cấp hoàn tất, owner nhận bàn giao và theo dõi sau sự cố được thiết lập |

Nếu chính sách RTO kết thúc tại minimum service usable, hãy công bố riêng time-to-normal và các chức năng còn suy giảm. Không báo cáo dịch vụ “hoàn toàn khôi phục” khi consumer, thông báo hoặc đối soát vẫn chưa hoàn tất.

## 11. Thiết kế bài diễn tập đo end-to-end RTO

Một bài diễn tập tốt tái hiện toàn bộ chuỗi phụ thuộc ở mức đủ đại diện mà không gây rủi ro không kiểm soát cho production. Có thể dùng môi trường DR, account/region thay thế hoặc một bản sao được cô lập.

### Chuẩn bị

1. Chọn dịch vụ, hành trình, failure scenario và RTO/RPO đã phê duyệt.
2. Xác định disruption start và service usable criteria.
3. Lập dependency graph và critical path dự kiến.
4. Chỉ định incident commander, task owner, reviewer và business validator.
5. Xác nhận quyền, quota, backup, khóa, artifact và liên hệ nhà cung cấp.
6. Đồng bộ thời gian trên các hệ thống ghi log.
7. Chuẩn bị nơi ghi timeline và thu thập evidence.
8. Đặt điều kiện dừng, phạm vi tác động và phương án rollback.

### Thực hiện

- Kích hoạt scenario và ghi disruption start.
- Để monitoring phát hiện hoặc ghi rõ thời điểm bắt đầu theo kịch bản.
- Tuyên bố incident, quyết định phương án và ghi thời gian từng gate.
- Thực hiện khôi phục từng nhánh theo dependency graph.
- Ghi start/end cho mỗi task, thời gian chờ, retry và blocker.
- Chạy data validation, application validation và business transaction.
- Mở traffic theo ramp-up đã duyệt.
- Ghi thời điểm service usable và time-to-normal riêng.
- Thu thập RPO thực tế, backlog, SLI và các lỗi phát sinh.

### Kết thúc và phân tích

So sánh actual timeline với RTO budget, tìm critical path thực tế và xác định bước nào tạo chênh lệch. Ghi rõ:

- Task nào mất nhiều thời gian hơn dự kiến?
- Khoảng chờ nào không có owner hoặc không có escalation?
- Dependency nào không sẵn sàng khi cần?
- Bước nào tưởng chạy song song nhưng thực tế bị chặn?
- Validation nào bị bỏ qua hoặc phải làm lại?
- Có đạt RTO và RPO không?
- Service usable có xảy ra trước khi normal operation không?
- Hành động nào giảm RTO nhiều nhất và ai chịu trách nhiệm?

Không chỉ ghi “diễn tập thành công”. Cần có timeline và bằng chứng cho từng mốc.

## 12. Mức độ kiểm thử và tần suất diễn tập

Không phải mọi bài test đều chứng minh toàn bộ RTO. Có thể kết hợp nhiều mức nhưng cần chỉ ra giới hạn của từng mức.

| Loại bài tập | Phạm vi | Có thể chứng minh điều gì? |
|---|---|---|
| Tabletop | Người, vai trò, quyết định, liên hệ và trình tự | Quy trình điều phối có rõ không; không chứng minh throughput restore |
| Component restore test | Một database, object store hoặc cluster | Thời gian và tính đúng đắn của một thành phần |
| Dependency-chain test | Một số nhánh liên kết như identity, network, KMS và database | Thời gian của một phần critical path |
| Full service recovery exercise | Toàn bộ chuỗi đến service usable | Bằng chứng mạnh nhất về end-to-end RTO/RPO |
| Regional/account DR exercise | Khôi phục ở failure domain khác | Khả năng phục hồi khi mất vùng hoặc tài khoản |
| Failback exercise | Chuyển dịch vụ về môi trường chính | Rủi ro đồng bộ ngược, split-brain và thời gian chuyển lại |

Tần suất phụ thuộc vào mức độ quan trọng, tốc độ thay đổi kiến trúc, yêu cầu pháp lý và lịch sử diễn tập. Dịch vụ quan trọng cần diễn tập toàn chuỗi định kỳ và sau thay đổi lớn về backup, network, identity, data platform hoặc provider. Các component test có thể chạy thường xuyên hơn để phát hiện regression.

Nếu chỉ thực hiện tabletop, không được báo cáo rằng RTO đã được kiểm chứng bằng thực nghiệm. Ghi rõ phạm vi đã thử và phần còn giả định.

## 13. Kiểm soát tính an toàn trong quá trình đo

Diễn tập phục hồi có thể tạo tài nguyên, thay đổi DNS, khôi phục dữ liệu hoặc gửi giao dịch. Cần giới hạn phạm vi và bảo vệ môi trường thật.

- Dùng account, region, namespace hoặc dataset được cô lập khi có thể.
- Dùng dữ liệu giả hoặc dữ liệu đã được phê duyệt cho bài test.
- Không chuyển traffic người dùng thật sang môi trường diễn tập ngoài kế hoạch.
- Dùng credential riêng, quyền tối thiểu và thời hạn ngắn.
- Đặt quota và budget cho tài nguyên dựng tạm.
- Kiểm tra DNS, callback và payment endpoint để không gửi giao dịch thật ngoài ý muốn.
- Có stop condition nếu nguồn chính, provider hoặc môi trường production bị ảnh hưởng.
- Xóa tài nguyên tạm theo quy trình và xác minh không còn quyền mở.
- Giữ bằng chứng cần thiết nhưng không lưu secret hoặc dữ liệu nhạy cảm không cần thiết.

Nếu cần thử failover production, phải có phê duyệt, người giám sát, cửa sổ thay đổi, tiêu chí dừng và kế hoạch khôi phục. Không tự ý gây mất vùng hoặc xóa dữ liệu production chỉ để đo thời gian.

## 14. Ví dụ: đo RTO end-to-end cho Order Processing API

Một dịch vụ xử lý đơn hàng chạy tại Region A. Khi region này không còn khả dụng, nhóm phải khôi phục tại Region B. Dịch vụ phụ thuộc vào identity, KMS, network, database, message broker, payment provider, DNS và observability.

### Chuỗi phụ thuộc

**Quyền và nền tảng:** Incident commander tuyên bố DR; nhóm nhận break-glass role; xác minh quota và network baseline tại Region B. KMS/secret manager được truy cập để giải mã backup và cấp credential.

**Dữ liệu và ứng dụng:** Backup catalog xác định recovery point; database được restore và replay log; cluster được dựng từ IaC; image đúng digest được deploy; schema compatibility và connection được xác minh.

**Tích hợp:** Broker topic/consumer được khôi phục; payment provider xác nhận endpoint/credential; DNS và load balancer trỏ về Region B; monitoring và alert route hoạt động.

**Xác nhận nghiệp vụ:** Nhóm chạy synthetic order bằng phương thức thanh toán test, xác nhận trạng thái đơn, event và consumer; business owner xác nhận kết quả; traffic được mở theo từng phần.

### Timeline diễn tập minh họa

| Mốc | Thời điểm từ disruption start | Bằng chứng |
|---|---:|---|
| Region A được xác nhận gián đoạn | 0 phút | Synthetic check và incident record |
| Incident được tuyên bố, phương án Region B được duyệt | 12 phút | Incident timeline |
| Quyền và KMS sẵn sàng | 22 phút | Access audit, key access test |
| Network/compute baseline sẵn sàng | 48 phút | IaC pipeline và network checks |
| Database restore và replay hoàn tất | 96 phút | Restore job, recovery point, consistency report |
| Broker và external provider kết nối | 112 phút | Connectivity test, provider confirmation |
| Application deploy và technical health đạt | 128 phút | Deployment ID, readiness check |
| Synthetic order và data validation đạt | 145 phút | Transaction ID test, reconciliation check |
| DNS/traffic ramp-up hoàn tất, service usable | 155 phút | Resolver checks, load balancer change, SLI |
| Queue backlog trở về mục tiêu, normal operation | 178 phút | Consumer lag, oldest message age, capacity dashboard |

Trong ví dụ, RTO nếu định nghĩa kết thúc tại service usable là 155 phút. Time-to-normal là 178 phút. Nếu RTO mục tiêu là 150 phút thì bài diễn tập không đạt, dù dịch vụ đã trở lại trước khi backlog được drain hoàn toàn. Nhóm phải tìm critical path và quyết định có thể giảm thời gian nào mà không bỏ validation.

### Phân tích critical path

Network/compute baseline và database restore có thể chạy song song sau khi có quyền và KMS. Application deploy phải chờ cả cluster và database. Traffic cutover phải chờ application, broker/provider và validation. Nếu database restore mất 74 phút tính từ lúc bắt đầu, đó có thể là nhánh dài nhất; nhưng thời gian 12 phút tuyên bố sự cố và 10 phút lấy quyền cũng nằm trước critical path và cộng vào tổng RTO.

Hành động cải thiện có thể gồm:

- Chuẩn bị quyền break-glass và kiểm tra định kỳ để giảm thời gian cấp quyền.
- Duy trì network baseline hoặc IaC artifact có thể dựng nhanh ở Region B.
- Tăng throughput restore hoặc dùng backup gần hơn nếu RPO cho phép.
- Chuẩn bị broker topic và provider allowlist trước khi xảy ra sự cố.
- Tự động hóa synthetic transaction và data validation.
- Đặt runbook DNS/traffic cutover cùng owner và resolver test.

Sau khi thay đổi, cần diễn tập lại để xác nhận RTO thực tế đã giảm.

## 15. Đo lường, timestamp và chất lượng dữ liệu timeline

Timeline chỉ đáng tin khi timestamp nhất quán và sự kiện có thể truy vết. Các hệ thống có thể ghi giờ theo timezone hoặc độ lệch khác nhau; điều này làm sai phép tính duration, nhất là khi task chạy song song.

### Quy tắc ghi thời gian

- Dùng UTC hoặc một chuẩn timezone được thống nhất; hiển thị rõ timezone.
- Đồng bộ NTP hoặc nguồn thời gian chuẩn trên host, cluster và công cụ.
- Ghi cả event timestamp và thời điểm người ghi nhận nếu có độ trễ.
- Dùng monotonic clock để đo duration trong cùng tiến trình khi phù hợp.
- Gắn task ID, incident ID, service, environment và owner vào mỗi event.
- Lưu nguồn timestamp như pipeline run, backup job, audit log hoặc incident tool.
- Không sửa timeline hồi tố mà không ghi audit và lý do.

### Các trường của một timeline event

| Trường | Mô tả |
|---|---|
| Incident ID | Mã sự cố hoặc diễn tập |
| Task ID | Mã công việc phục hồi |
| Event | Started, waiting, approved, completed, failed hoặc retried |
| Timestamp | Thời điểm sự kiện theo chuẩn |
| Actor/owner | Người hoặc hệ thống thực hiện |
| Dependency | Thành phần liên quan |
| Evidence reference | Job ID, ticket, log query hoặc báo cáo |
| Duration/wait reason | Thời gian thực hiện hoặc lý do chờ |
| Result | Pass, fail, partial hoặc blocked |

Nếu một task thất bại và chạy lại, ghi từng lần thử. Không chỉ lưu lần cuối thành công vì các lần thất bại cũng tiêu thụ RTO và cho thấy độ tin cậy của quy trình.

## 16. Theo dõi xu hướng RTO qua nhiều lần diễn tập

Một lần diễn tập chỉ cho biết kết quả của một tình huống và điều kiện cụ thể. RTO thực tế có thể thay đổi theo kích thước dữ liệu, tải, region, provider, số lượng dependency và mức độ sẵn sàng của người trực.

Nên theo dõi:

- RTO actual theo từng scenario và từng dịch vụ.
- RPO actual và recovery point được chọn.
- Detection, decision, access, restore, validation và cutover duration.
- Critical path và các task có thời gian chờ lớn.
- Số lần retry, task thất bại và manual intervention.
- Time-to-normal, queue drain và capacity recovery.
- Tỷ lệ đạt RTO/RPO qua các lần diễn tập.
- Số phát hiện chưa đóng và thời gian khắc phục.

### Dùng percentile và worst observed

Nếu có nhiều lần đo, báo cáo median và percentile cao như p90/p95 để hiểu biến động. Không dùng trung bình đơn lẻ vì một số lần khôi phục kéo dài có thể bị che khuất. Với dịch vụ có yêu cầu nghiêm ngặt, cần xem cả worst observed và scenario chưa được thử.

Không diễn giải p95 từ vài lần diễn tập như một xác suất bảo đảm. Số lượng mẫu nhỏ, kịch bản không độc lập và điều kiện thử nghiệm có thể khác production. Hãy nêu số lần thử, phạm vi và giới hạn của dữ liệu.

### Phân loại chênh lệch

| Kết quả | Cách xử lý |
|---|---|
| RTO/RPO đạt, ít biến động | Duy trì lịch diễn tập và kiểm soát thay đổi |
| RTO đạt nhưng sát giới hạn | Tăng buffer hoặc giảm bottleneck trước khi tải/dữ liệu tăng |
| RTO không đạt do thời gian kỹ thuật | Tối ưu restore, provisioning, throughput hoặc automation |
| RTO không đạt do chờ người/quyền | Sửa roster, ủy quyền, break-glass và escalation |
| RPO không đạt | Cải thiện backup/replication/log shipping; không chỉ tăng tốc restore |
| Service usable đạt nhưng time-to-normal dài | Tối ưu backlog, warm-up, capacity và quy trình chuyển chế độ |
| Chưa có full-chain evidence | Lập kế hoạch diễn tập toàn chuỗi; không tuyên bố RTO đã được chứng minh |

## 17. Runbook đo và điều phối khôi phục

Runbook cần vừa hướng dẫn khôi phục vừa thu thập bằng chứng thời gian. Nếu người trực phải tự nhớ ghi mốc, timeline sẽ thiếu đúng lúc áp lực cao nhất.

### Khi tuyên bố khôi phục

1. Ghi incident ID, disruption start, detection và declaration time.
2. Chỉ định incident commander, timeline recorder và owner cho từng nhánh.
3. Xác nhận RTO/RPO, service usable criteria và phạm vi phục hồi.
4. Mở incident bridge hoặc kênh phối hợp đã định.
5. Kiểm tra quyền, quota, backup, key và provider contact.

### Trong khi thực hiện

- Mỗi owner ghi start/end và evidence reference của task.
- Ghi thời gian chờ cùng lý do, người cần phản hồi và escalation.
- Cập nhật dependency graph nếu phát hiện bước bị chặn.
- Xác định critical path thực tế và task có thể chạy song song.
- Không bỏ qua validation hoặc thay đổi dữ liệu để rút ngắn thời gian.
- Báo incident commander khi một giai đoạn vượt ngân sách.

### Khi xác nhận service usable

- Chạy synthetic transaction và kiểm tra dữ liệu.
- Xác nhận SLI và dependency thiết yếu.
- Kiểm tra quyền, certificate, audit và cảnh báo.
- Ghi service usable timestamp và bằng chứng.
- Mở traffic theo ramp-up, theo dõi error/latency/capacity.
- Ghi time-to-normal riêng khi backlog và chức năng trở lại bình thường.
- Bàn giao owner trực và các rủi ro còn lại.

Runbook cần liên kết tới dashboard, pipeline, backup catalog, key recovery, DNS, provider support và danh bạ escalation. Không đặt secret hoặc credential trực tiếp trong tài liệu.

## 18. Bằng chứng cần có trong Operational Readiness Review

ORR phải xác minh RTO được định nghĩa theo hành trình và được đo trên toàn bộ chuỗi phụ thuộc. Các con số ước lượng từ từng nhóm chỉ là đầu vào; kết quả diễn tập mới cho biết quy trình tổng thể có đáp ứng mục tiêu hay không.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| RTO definition | Chính sách, disruption start và service usable criteria | Mọi nhóm có cùng hiểu điểm bắt đầu/kết thúc không? |
| RPO definition | Recovery point, data timestamp/sequence và mục tiêu | Dữ liệu phục hồi có nằm trong giới hạn chấp nhận không? |
| Dependency graph | Sơ đồ phụ thuộc, predecessor, owner và failure domain | Có bỏ sót dependency bootstrap hoặc bên ngoài không? |
| Critical path | Timeline và task graph | Các bước tuần tự/song song đã được xác định đúng chưa? |
| Human coordination | Roster, quyền, approval, escalation và vendor contact | Có thể ra quyết định và cấp quyền trong thời gian mục tiêu không? |
| Infrastructure | Pipeline, provisioning, DNS, network và security checks | Môi trường phục hồi có được dựng đủ nhanh và đúng policy không? |
| Data restore | Backup catalog, restore job, log replay, checksum và consistency | Restore hoàn tất và dữ liệu có thể sử dụng đúng không? |
| Application/integration | Artifact, deployment, migration, broker và provider test | Dịch vụ có thể xử lý hành trình thực tế không? |
| Validation/cutover | Synthetic transaction, business sign-off, resolver và traffic test | Service usable được xác nhận bằng bằng chứng nào? |
| Backlog/normalization | Queue age, consumer lag, capacity và SLI | Bao lâu để trở lại normal operation? |
| Timeline quality | Timestamp source, incident ID, task ID và failed attempts | Duration có thể kiểm toán và tái tính không? |
| Repeatability | Nhiều lần diễn tập, percentile và findings | Kết quả có ổn định qua các scenario không? |

### Tiêu chí readiness tối thiểu

Trước khi ORR kết luận khả năng khôi phục đã sẵn sàng, cần chứng minh:

- RTO, RPO, service usable và normal operation có định nghĩa rõ.
- Chuỗi phụ thuộc phục hồi có owner, thứ tự và điểm đồng bộ.
- Critical path được xác định từ dependency graph, không cộng máy móc mọi task.
- Thời gian phát hiện, quyết định, cấp quyền, provider wait và validation được tính vào timeline theo chính sách.
- Backup, khóa, state, hạ tầng, ứng dụng và tích hợp có thể được khôi phục.
- Dữ liệu được kiểm tra toàn vẹn và nằm trong RPO.
- Synthetic/business validation hoàn tất trước khi ghi service usable.
- Có timeline đầy đủ với timestamp và evidence reference.
- RTO actual và time-to-normal được báo cáo riêng.
- Bài diễn tập có phạm vi đủ rộng và được lặp lại theo mức quan trọng.
- Nút thắt và phát hiện có owner, hạn và kế hoạch cải thiện.

Nếu mới đo component restore hoặc chỉ chạy tabletop, ghi rõ giới hạn bằng chứng. Không báo cáo RTO end-to-end đạt chỉ từ tổng thời gian ước lượng của các nhóm.

## 19. Mẫu hồ sơ đo RTO toàn chuỗi

Mẫu YAML dưới đây giúp liên kết mục tiêu, định nghĩa mốc, dependency task và kết quả diễn tập. Điều chỉnh theo hệ thống incident/change và cách ghi timestamp của tổ chức.

~~~yaml
recovery_exercise:
  id: "DR-ORDER-2026-04"
  service: "Order Processing API"
  scenario: "Primary region unavailable; recover in secondary region"
  objectives:
    rto_target_minutes: 180
    rpo_target_minutes: 5
    service_usable_definition:
      - "Core API reachable"
      - "Authentication and authorization verified"
      - "Data consistency checks passed"
      - "Synthetic order completed"
      - "Critical alerts delivered to on-call"
  timestamps:
    disruption_start: "2026-12-01T01:00:00Z"
    detected_at: "2026-12-01T01:03:00Z"
    declared_at: "2026-12-01T01:12:00Z"
    recovery_started_at: "2026-12-01T01:15:00Z"
    technical_ready_at: "2026-12-01T03:08:00Z"
    service_usable_at: "2026-12-01T03:35:00Z"
    normal_operation_at: "2026-12-01T03:58:00Z"
  tasks:
    - id: "access"
      owner: "Platform on-call"
      depends_on: []
      started_at: "2026-12-01T01:12:00Z"
      completed_at: "2026-12-01T01:22:00Z"
      result: "passed"
      evidence: "[access audit reference]"
    - id: "network_compute"
      owner: "Infrastructure team"
      depends_on: ["access"]
      started_at: "2026-12-01T01:22:00Z"
      completed_at: "2026-12-01T02:00:00Z"
      result: "passed"
      evidence: "[provisioning run]"
    - id: "database_restore"
      owner: "Data platform"
      depends_on: ["access"]
      started_at: "2026-12-01T01:25:00Z"
      completed_at: "2026-12-01T02:36:00Z"
      result: "passed"
      evidence: "[restore and consistency report]"
    - id: "application_validation"
      owner: "Service team"
      depends_on: ["network_compute", "database_restore"]
      started_at: "2026-12-01T02:36:00Z"
      completed_at: "2026-12-01T03:35:00Z"
      result: "passed"
      evidence: "[synthetic transaction report]"
  measured:
    rto_actual_minutes: 155
    rpo_actual_minutes: 3
    time_to_normal_minutes: 178
    rto_result: "passed"
    rpo_result: "passed"
  findings:
    - item: "Provider allowlist approval consumed 8 minutes"
      owner: "Integration owner"
      due: "[date]"
  approvals:
    incident_commander: "[role]"
    business_validator: "[role]"
    operations_reviewer: "[role]"
~~~

Các timestamp và thời lượng trong mẫu là dữ liệu minh họa. Trong hồ sơ thật, mỗi task cần có start/end, wait reason, failed attempt nếu có và liên kết tới nguồn bằng chứng. RTO actual phải được tính theo định nghĩa đã phê duyệt, không nhập tay mà không có timestamp hỗ trợ.

## 20. Những sai lầm thường gặp

**Chỉ đo thời gian restore database.** Dịch vụ còn cần identity, network, KMS, ứng dụng, messaging, provider, DNS và validation. Đo toàn chuỗi đến service usable.

**Kết thúc RTO khi pod healthy.** Health check kỹ thuật không chứng minh dữ liệu, giao dịch và hành trình hoạt động. Dùng tiêu chí service usable đã thống nhất.

**Cộng thời gian của mọi task.** Các nhánh song song bị cộng trùng làm ước lượng quá cao; bỏ qua dependency lại làm ước lượng quá thấp. Dùng dependency graph và critical path.

**Bỏ thời gian chờ phê duyệt.** RTO thực tế bao gồm con người, quyền và provider. Ghi cả active work và wait time.

**Dùng duration ước tính thay cho diễn tập.** Một restore test nhỏ không đại diện cho production data size hoặc region khác. Thử với quy mô và failure scenario phù hợp.

**Không tính thời gian validation.** Mở traffic trước khi kiểm tra consistency có thể gây mất dữ liệu hoặc giao dịch sai. Validation là một phần của service usable.

**Nhầm RTO với time-to-normal.** API có thể phục vụ lại nhưng backlog còn lớn. Báo cáo riêng minimum service usable và normal operation.

**Không ghi lần thử thất bại.** Retry và lỗi tiêu thụ thời gian nhưng bị ẩn trong báo cáo cuối. Ghi mọi lần thử và lý do.

**Bỏ qua DNS, KMS hoặc observability.** Những dịch vụ nền tảng thường là dependency bootstrap. Thử khôi phục chúng trong kịch bản thực tế.

**Báo cáo percentile từ quá ít mẫu như một cam kết.** Nêu số lần diễn tập, scenario, điều kiện và giới hạn thống kê.

## 21. Checklist kết thúc đánh giá

Trước khi ORR xác nhận đã đo được thời gian khôi phục toàn bộ chuỗi phụ thuộc, hãy kiểm tra:

- RTO, RPO, disruption start, service usable và normal operation được định nghĩa.
- Hành trình nghiệp vụ và tiêu chí service usable có thể kiểm tra.
- Dependency graph bao gồm quyền, network, DNS, KMS, backup, state, compute, data, application, messaging, provider và observability.
- Mỗi task có owner, predecessor, start condition, duration, wait time và evidence.
- Các nhánh song song và critical path được xác định đúng.
- Thời gian phát hiện, tuyên bố, quyết định, cấp quyền và chờ nhà cung cấp được ghi nhận.
- Restore dữ liệu được đo cùng log replay, consistency validation và RPO.
- DNS/traffic cutover được đo đến khi client thực tế truy cập được.
- Synthetic transaction và business validation hoàn tất trước service usable.
- Backlog drain và time-to-normal được đo riêng.
- Timeline dùng timestamp nhất quán và lưu cả lần thử thất bại.
- Bài diễn tập đủ phạm vi, có điều kiện dừng và không gây rủi ro ngoài kiểm soát.
- RTO/RPO actual được so sánh với mục tiêu; bottleneck có owner và thời hạn.
- Kết quả được lặp lại sau thay đổi lớn và theo lịch phù hợp mức quan trọng.

RTO chỉ có ý nghĩa khi nó phản ánh thời gian để người dùng nhận lại một dịch vụ đúng và có thể sử dụng. Đo toàn bộ chuỗi phụ thuộc giúp tổ chức nhìn thấy các khoảng chờ, bước bị chặn và điều kiện kiểm chứng còn thiếu. Khi timeline được thu thập từ diễn tập thực tế, nhóm có thể cải thiện đúng bottleneck, bàn giao runbook rõ ràng và đưa ra quyết định ORR dựa trên năng lực phục hồi đã được chứng minh.
