# Chuẩn bị chuyển đổi dự phòng cùng người có thẩm quyền kích hoạt

Khi một region, database primary hoặc nền tảng phục vụ production gặp sự cố nghiêm trọng, chuyển đổi dự phòng (failover) có thể giúp khôi phục dịch vụ trên một failure domain khác. Tuy nhiên, failover không đơn giản là bật một máy dự phòng hoặc đổi địa chỉ traffic. Hành động này có thể làm thay đổi nơi ghi dữ liệu, quyền sở hữu tài nguyên, trạng thái replication, routing và cách các hệ thống phụ thuộc nhìn nhận dịch vụ. Nếu hai site cùng nhận ghi, replica chưa đủ dữ liệu hoặc người kích hoạt không có thẩm quyền, failover có thể tạo split brain, mất dữ liệu hoặc làm sự cố lan rộng.

**Chuẩn bị failover cùng người có thẩm quyền kích hoạt** là việc xác định trước điều kiện chuyển đổi, mục tiêu phục hồi, trạng thái dữ liệu, thứ tự thao tác, người đánh giá và người được phép ra quyết định kích hoạt. Nhóm vận hành chuẩn bị bằng chứng và phương án kỹ thuật; người có thẩm quyền cân nhắc tác động, chấp nhận rủi ro còn lại và quyết định thời điểm chuyển đổi theo policy. Khi tình huống khẩn cấp đòi hỏi kích hoạt theo tiêu chí đã được phê duyệt trước, quy trình phải nêu rõ ai được phép kích hoạt, giới hạn quyền và cách ghi nhận quyết định.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, failover là một phần của năng lực liên tục dịch vụ và bàn giao production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy phương án dự phòng cần có owner, RTO/RPO, capacity, quyền kích hoạt, bằng chứng readiness, runbook, liên lạc và kiểm thử. Operational Readiness Review (ORR) cần xác nhận cả site dự phòng lẫn quy trình ra quyết định đã sẵn sàng trước khi dịch vụ đi vào production.

## 1. Failover giải quyết điều gì?

Failover chuyển vai trò phục vụ một workload từ thành phần hoặc failure domain đang hoạt động sang thành phần dự phòng. Tùy kiến trúc, phạm vi có thể là một process, node, database, availability zone, region, cluster hoặc toàn bộ site.

Các mục tiêu thường gặp:

- Khôi phục khả năng phục vụ khi failure domain chính không còn đáp ứng yêu cầu.
- Giữ hoặc khôi phục dữ liệu trong giới hạn RPO đã thống nhất.
- Khôi phục service trong giới hạn RTO.
- Cô lập thành phần lỗi để ngăn lỗi lan rộng.
- Duy trì các workflow nghiệp vụ quan trọng trong chế độ bình thường hoặc degraded mode.
- Tạo một trạng thái ổn định để nhóm tiếp tục điều tra và phục hồi site chính.

Failover có thể gây gián đoạn ngắn, giảm capacity hoặc mất một phần dữ liệu trong giới hạn được chấp nhận. Mức độ đó phải được nêu trước trong continuity plan và được người có thẩm quyền chấp nhận.

### 1.1. Các kiểu failover

| Kiểu | Cách hoạt động | Điểm cần chuẩn bị |
|---|---|---|
| Process/instance | Một process hoặc instance khác tiếp nhận workload | Health check, state, connection draining và retry |
| Node/host | Workload chuyển sang node khác | Scheduler capacity, storage attachment và disruption budget |
| Zone | Workload chuyển sang availability zone khác | Capacity, network, quorum, storage và dependency theo zone |
| Database primary | Replica được promote thành primary | Replication lag, consistency, fencing và quyền ghi duy nhất |
| Cluster | Một cluster khác tiếp nhận workload | Data replication, secrets, config, ingress và service discovery |
| Regional | Region dự phòng tiếp nhận traffic | Regional capacity, data residency, DNS/global routing và dependency bên ngoài |
| Site/DR | Một site khôi phục vai trò production | Toàn bộ compute, data, network, identity, operations và business validation |

Không phải hệ thống nào cũng hỗ trợ failover tự động. Với một số workload, recovery từ backup và restore có thể là phương án phù hợp hơn. Cần phân biệt failover sang bản sao đã đồng bộ với disaster recovery từ backup hoặc rebuild.

### 1.2. Failover khác với load balancing

Load balancing phân phối traffic giữa các backend đang được phép phục vụ. Failover thay đổi vai trò khi một backend hoặc failure domain không còn đủ điều kiện. Một backend còn trả lời health endpoint nhưng dữ liệu stale hoặc không có quyền ghi hợp lệ không nên được đưa vào traffic chỉ vì load balancer thấy nó reachable.

### 1.3. Failover không tự động đồng nghĩa phục hồi hoàn chỉnh

Sau khi traffic chuyển sang site dự phòng, cần xác minh service SLI, workflow, dữ liệu, backlog, capacity và các dependency. API trả 200 chưa chứng minh giao dịch đang pending đã được xử lý hoặc dữ liệu đã nhất quán.

## 2. Xác định mục tiêu phục hồi trước khi thiết kế

Failover chỉ có ý nghĩa khi nhóm biết cần khôi phục điều gì và trong giới hạn nào.

### 2.1. RTO — Recovery Time Objective

RTO là khoảng thời gian mục tiêu để khôi phục dịch vụ hoặc năng lực nghiệp vụ sau gián đoạn, theo định nghĩa của tổ chức. Cần nêu rõ điểm bắt đầu và điểm kết thúc của phép đo.

Ví dụ, RTO có thể đo từ lúc incident được xác nhận đến khi operation critical đạt lại tiêu chí phục vụ, thay vì chỉ đo đến lúc VM dự phòng boot xong. Với workflow bất đồng bộ, cần xác định liệu RTO kết thúc khi API nhận request trở lại hay khi backlog và giao dịch tồn đọng được xử lý.

### 2.2. RPO — Recovery Point Objective

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất khi phục hồi. Với replication bất đồng bộ, replica có thể chậm hơn primary; promote replica có thể làm mất các transaction chưa được replicate.

RPO phải gắn với loại dữ liệu và semantics nghiệp vụ. Một bản cache có thể tái tạo; ledger thanh toán hoặc trạng thái đơn hàng có yêu cầu khác. Không dùng một RPO chung nếu các data store có đặc tính và mức độ quan trọng khác nhau.

### 2.3. RTO/RPO cần đo được

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Detection | Mất bao lâu để phát hiện và xác nhận failure domain chính không còn phục vụ? |
| Decision | Ai có quyền quyết định và mất bao lâu để có quyết định? |
| Fencing | Mất bao lâu để ngăn hệ thống cũ tiếp tục nhận ghi? |
| Promotion | Mất bao lâu để đưa replica/site dự phòng vào vai trò phục vụ? |
| Routing | Mất bao lâu để traffic và client chuyển sang endpoint mới? |
| Validation | Mất bao lâu để xác nhận SLI và workflow hoạt động? |
| Backlog/data | Cần bao lâu để xử lý dữ liệu hoặc công việc tồn đọng? |

RTO tổng thể có thể bị chi phối bởi bước chậm nhất hoặc các bước phải thực hiện tuần tự. Đo thời gian trong diễn tập và incident thực tế để xác nhận mục tiêu khả thi.

## 3. Xác định người có thẩm quyền kích hoạt

Failover có thể thay đổi nơi ghi dữ liệu, làm gián đoạn traffic hoặc chấp nhận một mức mất dữ liệu. Vì vậy, quyền kích hoạt phải được xác định trước và gắn với vai trò, điều kiện và phạm vi.

### 3.1. Các vai trò cần phân biệt

| Vai trò | Trách nhiệm |
|---|---|
| Service Owner | Chịu trách nhiệm service, SLI/SLO, dependency và continuity plan |
| Incident Commander (IC) | Điều phối incident, tổng hợp bằng chứng và đưa ra khuyến nghị |
| Technical Lead/DR Lead | Đánh giá khả năng kỹ thuật, data state, fencing và thứ tự chuyển đổi |
| Data/Database Owner | Xác nhận replication, consistency, RPO và rủi ro dữ liệu |
| Authorized Activator | Người/role có thẩm quyền phê duyệt hoặc kích hoạt failover theo policy |
| Change/Business Approver | Chấp nhận tác động nghiệp vụ hoặc thay đổi lớn khi policy yêu cầu |
| Operators/On-call | Thực hiện runbook trong phạm vi được giao và báo bằng chứng |
| Communications Lead | Thông báo stakeholder, khách hàng hoặc đối tác theo quy trình |

Trong incident nhỏ, một người có thể giữ nhiều vai trò nếu policy cho phép. Với failover database, region hoặc site có tác động lớn, nên tách người đánh giá kỹ thuật khỏi người chấp nhận rủi ro/kích hoạt theo separation of duties.

### 3.2. Ma trận quyền kích hoạt

Một ma trận minh họa:

| Tình huống | Người đánh giá | Người có quyền kích hoạt |
|---|---|---|
| Instance/node failover tự động trong policy | Platform/on-call | Automation theo policy đã duyệt; on-call giám sát |
| Database primary failover | DBA/Data Owner và Technical Lead | Database/service authority được chỉ định |
| Zone failover | Platform/Network/Data owners | Authorized Activator theo continuity policy |
| Regional failover | IC, Service Owner, Data Owner và DR Lead | Người/ủy ban có thẩm quyền business/technology theo policy |
| Site-level disaster recovery | Incident leadership và các domain owner | Disaster Recovery Authority được chỉ định |

Tên chức danh và quyền thực tế phụ thuộc tổ chức. Tài liệu phải nêu tên role/group có thể tra cứu, cơ chế thay thế khi người chính vắng mặt và cách xác minh quyền tại thời điểm incident.

### 3.3. Điều kiện ủy quyền trước

Không nên để nhóm tranh luận về quyền kích hoạt ngay giữa incident. Continuity policy có thể cho phép người trực kích hoạt khi các điều kiện khách quan đã đạt, ví dụ:

- Failure domain chính không thể phục vụ trong thời gian vượt ngưỡng.
- Health/readiness và data checks của site dự phòng đạt.
- RPO dự kiến nằm trong giới hạn đã được chấp nhận.
- Fencing hoặc cơ chế ngăn ghi đồng thời đã hoàn tất.
- Không có bằng chứng cho thấy chuyển đổi sẽ làm tăng rủi ro lớn hơn.
- Người trực thuộc role được ủy quyền và ghi lại activation event.

Nếu điều kiện không đầy đủ hoặc rủi ro vượt policy, cần escalation đến Authorized Activator. Quyền emergency activation phải được mô tả cụ thể, có audit và review sau incident.

### 3.4. Không đồng nhất IC với người phê duyệt

IC điều phối và có thể khuyến nghị failover, nhưng không mặc nhiên có quyền thay đổi data authority hoặc chấp nhận mất dữ liệu. Continuity plan cần chỉ rõ IC được quyền quyết định gì, việc nào cần Authorized Activator và cách xử lý khi không liên lạc được người có quyền.

## 4. Xây dựng điều kiện kích hoạt dựa trên bằng chứng

Không nên kích hoạt chỉ vì một alert firing. Cần kết hợp health, impact, dependency, data state và readiness của site dự phòng.

### 4.1. Xác nhận failure domain chính

Kiểm tra:

- Service SLI và synthetic checks theo region/zone.
- Error rate, latency, timeout và traffic acceptance.
- Health của compute, storage, network, DNS và identity.
- Database primary/replica state và khả năng ghi.
- Provider/dependency status.
- Telemetry freshness và nguồn xác minh độc lập.
- Phạm vi ảnh hưởng và khả năng phục hồi tại site chính.

Phân biệt lỗi ứng dụng với lỗi toàn site. Nếu chỉ một operation bị lỗi do provider bên ngoài, chuyển toàn bộ region có thể không giúp ích và có thể tạo thêm rủi ro.

### 4.2. Xác định điều kiện failover

Một điều kiện kích hoạt nên có:

- Trigger cụ thể và thời gian duy trì.
- Phạm vi failure domain.
- SLI/impact threshold.
- Bằng chứng tối thiểu cần có.
- Điều kiện site dự phòng phải đạt.
- RPO/consistency gate.
- Người có quyền quyết định.
- Stop condition nếu precondition thay đổi.

### 4.3. Phân biệt failover, failback và failover không cần thiết

| Quyết định | Khi nào xem xét |
|---|---|
| Failover | Site chính không thể phục vụ và site dự phòng đủ điều kiện |
| Stay/mitigate in place | Tác động có thể kiểm soát tại site chính hoặc dự phòng chưa an toàn |
| Degraded mode | Chỉ một phần capability bị lỗi; có thể giảm chức năng để giữ luồng quan trọng |
| Failback | Site chính đã được sửa, kiểm tra và đủ điều kiện nhận lại vai trò |
| Abort/cancel | Precondition failover không còn đúng hoặc rủi ro vượt policy |

Không chuyển đổi chỉ để “thử xem có hoạt động không”. Kiểm thử failover phải diễn ra trong một exercise có phạm vi, lịch, người tham gia và điều kiện dừng đã thống nhất.

## 5. Đánh giá readiness của site dự phòng

Site dự phòng chỉ sẵn sàng khi có thể thực hiện workload thực tế trong giới hạn RTO/RPO và policy.

### 5.1. Compute và capacity

- Đủ CPU, memory, storage IOPS và network throughput cho tải dự kiến.
- Autoscaling, quota và capacity reservation đã được xác minh.
- Scheduler/cluster có thể đặt workload ở failure domain dự phòng.
- Có headroom cho traffic peak và recovery backlog.
- Không phụ thuộc vào node, control plane hoặc registry nằm trong site chính đã lỗi.

Không đánh giá capacity chỉ theo số VM/pod. Cần đo workload representative, startup burst, cache warm-up, connection storm và downstream load khi traffic chuyển đồng loạt.

### 5.2. Network, routing và DNS

- Network path, firewall/security group và route đã được cấu hình.
- Ingress/egress, NAT, private connectivity và service discovery hoạt động.
- DNS/global traffic manager có thể chuyển endpoint theo policy.
- TTL, cache và client behavior được tính vào thời gian chuyển đổi.
- Certificate, TLS, WAF, rate limit và allowlist phù hợp.
- Network dependency không cùng failure domain với site chính.

### 5.3. Identity, secrets và access

- Workload identity và service account hoạt động tại site dự phòng.
- Secret, certificate và key có thể được truy cập theo policy.
- IAM, KMS/HSM hoặc identity provider không phụ thuộc duy nhất vào site chính.
- On-call có quyền thực hiện runbook từ môi trường quản trị dự phòng.
- Break-glass access có thời hạn, audit và người chịu trách nhiệm.

Không sao chép secret thủ công vào file hoặc kênh incident. Dùng secret management và cơ chế replication/rotation đã được phê duyệt.

### 5.4. Data và dependency

- Replica hoặc backup có trạng thái, freshness và integrity đo được.
- Replication lag phù hợp RPO.
- Storage mount, encryption key và schema version tương thích.
- Database, broker, cache, search và object storage có đường truy cập tại site mới.
- External provider cho phép source IP, region hoặc identity mới.
- Data residency, retention và policy vùng địa lý được đáp ứng.
- Backup/restore và reconciliation procedure đã được kiểm thử.

### 5.5. Operations và observability

- Dashboard, metrics, logs, traces và alert vẫn hoạt động sau chuyển đổi.
- Alert routing gửi đến đúng on-call và Authorized Activator.
- Runbook có link, quyền truy cập và thông số site dự phòng.
- Incident bridge, contact tree và vendor support có thể truy cập.
- Deployment/config tooling có thể thao tác khi site chính không khả dụng.
- Monitoring phân biệt site đang active và site standby.

## 6. Kiểm soát dữ liệu và replication trước khi promote

Đây là một trong những bước rủi ro nhất của failover có state.

### 6.1. Kiểm tra replication lag

Ghi lại:

- Replication mode: synchronous, semi-synchronous hoặc asynchronous.
- Last applied/committed log sequence hoặc watermark.
- Replication lag theo thời gian và bytes/records.
- Transaction đang in-flight hoặc chưa được replicate.
- Replica health, replay status và error state.
- RPO dự kiến tại thời điểm kích hoạt.

Một replica có lag thấp ở lần kiểm tra trước có thể đã tụt lại ngay trước lúc promote. Lấy bằng chứng gần thời điểm quyết định và ghi timestamp.

### 6.2. Đánh giá RPO thực tế

So sánh điểm dữ liệu mới nhất đã commit ở primary với điểm đã apply/commit ở replica. Nếu không thể xác định điểm cuối hoặc telemetry bị thiếu, trạng thái là unknown; không tự giả định RPO bằng 0.

Nếu RPO dự kiến vượt giới hạn:

- Xác định transaction/window có nguy cơ mất.
- Tham vấn Data Owner và người có thẩm quyền chấp nhận rủi ro.
- Cân nhắc chờ replication catch-up nếu primary còn an toàn.
- Cân nhắc degraded mode hoặc restore từ nguồn khác.
- Ghi rõ quyết định và kế hoạch reconciliation sau chuyển đổi.

Không che giấu khả năng mất dữ liệu trong thông báo “failover thành công”.

### 6.3. Ngăn split brain và dual writer

Split brain xảy ra khi hai site cùng tin rằng mình là primary hoặc cùng nhận quyền ghi. Hậu quả có thể là dữ liệu phân nhánh và không thể merge an toàn.

Các control thường cần:

- Fencing token/epoch hoặc cơ chế lease có thẩm quyền.
- Quorum/consensus để xác định leader.
- STONITH hoặc cơ chế cô lập node/site cũ khi phù hợp.
- Network/storage fencing để ngăn writer cũ tiếp tục commit.
- Promotion chỉ sau khi xác nhận writer cũ đã bị fence hoặc không thể ghi.
- Một nguồn authority rõ ràng cho primary role.

Không dựa duy nhất vào việc ping site chính không trả lời. Network partition có thể khiến site chính vẫn hoạt động nhưng không thể liên lạc với nhóm điều phối. Trước khi promote, phải có cơ chế loại bỏ khả năng writer cũ tiếp tục ghi.

### 6.4. Kiểm tra tính nhất quán sau promote

Sau khi replica trở thành primary:

- Xác nhận role/epoch mới và chỉ có một writer.
- Kiểm tra schema/version và transaction log state.
- Chạy consistency checks phù hợp với workload.
- Kiểm tra foreign key, ledger invariant hoặc business constraints.
- Xác minh consumer offsets, outbox/inbox và idempotency records.
- Đối chiếu external provider nếu có transaction không rõ trạng thái.

Không mở toàn bộ traffic nếu các invariant critical chưa đạt mà policy yêu cầu xác minh trước.

## 7. Quy trình ra quyết định kích hoạt

Quyết định cần dựa trên impact, trạng thái site chính, readiness site dự phòng, data risk và quyền hạn.

### 7.1. Câu hỏi decision gate

1. Site chính có còn phục vụ an toàn hoặc có thể phục hồi trong RTO không?
2. Failure domain có được xác nhận hay chỉ là telemetry/network issue?
3. Phạm vi người dùng và workflow bị ảnh hưởng là gì?
4. Site dự phòng có đủ compute, network, identity, data và dependency không?
5. Replication lag và RPO thực tế là bao nhiêu?
6. Có thể fence writer/site cũ chắc chắn không?
7. Có giới hạn pháp lý, data residency hoặc provider routing không?
8. Ai có quyền kích hoạt và có đủ approval theo policy không?
9. Tác động dự kiến sau failover và stop/abort conditions là gì?
10. Có cách xác minh thành công và phương án nếu chuyển đổi thất bại không?

### 7.2. Ma trận quyết định minh họa

| Site chính | Site dự phòng | Data/fencing | Hướng xử lý |
|---|---|---|---|
| Healthy/degraded trong RTO | Ready | Đạt | Mitigate tại chỗ hoặc giữ site chính; chưa cần failover |
| Không phục vụ | Ready | RPO đạt, fencing đạt | Đề xuất/kích hoạt theo authority policy |
| Không phục vụ | Ready | RPO vượt ngưỡng | Cần Data Owner và Authorized Activator chấp nhận rủi ro hoặc chọn phương án khác |
| Không phục vụ | Not ready | Không liên quan | Không promote mù; xem degraded mode, restore hoặc phương án khẩn cấp khác |
| Không xác định do partition | Có vẻ ready | Writer cũ chưa fence | Dừng promotion cho đến khi có fencing/quorum evidence |
| Site chính phục hồi trong quá trình chuẩn bị | Ready | Chưa promote | Đánh giá lại; có thể abort theo policy |

Ma trận là hướng dẫn thảo luận, không thay thế policy của tổ chức. Các ngưỡng và quyền phải được phê duyệt trước production.

### 7.3. Ghi activation decision

Decision record nên chứa:

- Incident/change ID và thời điểm.
- Site/failure domain chính và dự phòng.
- SLI/impact evidence và time range.
- Data replication point, RPO ước tính và limitation.
- Fencing/quorum evidence.
- Readiness checklist của site dự phòng.
- Người đề xuất, người phê duyệt/kích hoạt và authority basis.
- Rủi ro được chấp nhận và tác động dự kiến.
- Thứ tự thao tác, owner và stop conditions.
- Kênh liên lạc và thời điểm cập nhật tiếp theo.

Nếu quyết định theo emergency delegation, ghi rõ policy clause/role được ủy quyền và thực hiện post-incident review theo quy định.

## 8. Trình tự failover tham khảo

Thứ tự cụ thể phụ thuộc nền tảng. Runbook cần nêu dependency và điều kiện hoàn tất từng bước.

```mermaid
flowchart TD
    A[Detect and declare incident] --> B[Confirm impact and primary failure domain]
    B --> C[Assess standby readiness and capacity]
    C --> D[Check replication, RPO and data integrity]
    D --> E[Present evidence to authorized activator]
    E --> F{Activation authorized?}
    F -->|No| G[Mitigate, wait or choose alternate recovery]
    F -->|Yes| H[Fence old writer / establish authority]
    H --> I[Promote standby data/service]
    I --> J[Validate primary role and consistency]
    J --> K[Switch traffic and dependencies]
    K --> L[Run smoke tests and monitor SLI]
    L --> M{Recovery criteria met?}
    M -->|No| N[Stop expansion, mitigate or execute approved recovery]
    M -->|Yes| O[Declare service restored and monitor]
    O --> P[Plan failback separately]
```

### 8.1. Giai đoạn 1 — phát hiện và xác nhận

- Xác nhận alert và SLI từ nguồn telemetry phù hợp.
- Kiểm tra synthetic/user-facing signals.
- Xác định failure domain, phạm vi và thời gian tác động.
- Mở incident, chỉ định IC và workstream.
- Thu thập evidence cần thiết trước thay đổi nếu an toàn.

### 8.2. Giai đoạn 2 — đánh giá readiness và quyền

- Kiểm tra standby health, capacity và dependency.
- Xác minh RPO/replication và data consistency.
- Xác minh fencing/quorum và quyền ghi duy nhất.
- Xác nhận runbook, credentials, network và routing.
- Trình bày decision record cho Authorized Activator.
- Ghi nhận approval/activation event.

### 8.3. Giai đoạn 3 — fence và promote

- Ngăn site/writer cũ tiếp tục ghi theo fencing procedure.
- Xác minh fencing đã có hiệu lực.
- Promote replica/site theo thứ tự được duyệt.
- Kiểm tra role/epoch/leader và trạng thái replication.
- Chạy consistency checks và ghi data point mới.

Không đồng thời promote và chuyển traffic nếu hệ thống yêu cầu xác nhận primary mới trước. Không bỏ qua bước fencing chỉ để đạt RTO.

### 8.4. Giai đoạn 4 — chuyển traffic

- Chuyển routing, ingress, DNS hoặc global traffic policy theo runbook.
- Kiểm tra TLS, certificate, WAF, allowlist và client connectivity.
- Chuyển từng cohort/region nếu kiến trúc hỗ trợ staged traffic.
- Theo dõi connection storm, cache warm-up, retry và downstream capacity.
- Giữ rollback/stop point trước khi mở toàn bộ traffic.

### 8.5. Giai đoạn 5 — xác minh và tuyên bố phục hồi

- Chạy smoke test cho operation critical.
- Xác nhận availability, latency, error rate và completion SLI.
- Kiểm tra write/read path, transaction và business invariants.
- Kiểm tra backlog, DLQ, replication và dependency.
- Theo dõi đủ observation window.
- Ghi phần dữ liệu có thể mất, unknown hoặc cần reconciliation.
- IC cập nhật trạng thái; Authorized Activator/Service Owner xác nhận theo policy.

## 9. Quản lý traffic và client behavior

Traffic switching có thể mất thời gian do DNS cache, connection pooling, retry policy và client resolver.

### 9.1. DNS/global routing

- Biết TTL cấu hình và hành vi cache thực tế của client/resolver.
- Kiểm tra health probe dùng để quyết định endpoint.
- Xác minh record/route mới và khả năng rollback.
- Không giả định mọi client cập nhật DNS cùng lúc.
- Có thể cần giữ endpoint cũ trả response có kiểm soát hoặc reject write sau fencing.

### 9.2. Connection và retry storm

Khi traffic chuyển đồng loạt, connection mới có thể tạo burst lên database/provider. Cần:

- Giới hạn connection ramp-up và worker concurrency.
- Dùng exponential backoff/jitter cho retry.
- Tránh client retry request có side effect nếu không có idempotency.
- Theo dõi pool saturation, queue age và downstream quota.
- Ưu tiên traffic critical nếu capacity hạn chế.

### 9.3. Session, cache và state ngoài database

Xác định state nào được replicate hoặc có thể tái tạo:

- Session/token state.
- Cache và cache invalidation.
- Object storage metadata.
- Message broker offsets và consumer state.
- Search index/projection.
- Scheduler leases và leader election.
- Secret/config/feature flag state.

Một service có thể boot ở site mới nhưng không hoạt động đúng nếu session, key hoặc consumer offset không sẵn sàng.

## 10. Sau failover: backlog, reconciliation và vận hành degraded

Failover có thể khôi phục request path trước khi mọi công việc nền hoàn tất.

### 10.1. Backlog recovery

Kiểm tra queue depth, oldest message age, consumer lag, scheduled job và DLQ. Ước lượng drain time dựa trên throughput bền vững và arrival rate. Giới hạn concurrency để không làm site mới bão hòa.

### 10.2. Transaction ở trạng thái unknown

Request có thể timeout trong lúc primary cũ hoặc provider đã commit. Trước replay:

- Đối chiếu idempotency key và business reference.
- Kiểm tra provider/ledger/outbox/inbox.
- Phân loại success, failed, pending, unknown, duplicate và inconsistent.
- Chỉ retry khi biết thao tác an toàn hoặc có compensation được phê duyệt.

### 10.3. Degraded mode

Nếu site dự phòng có capacity thấp hơn, có thể cần:

- Tạm dừng batch hoặc workload không critical.
- Giới hạn request rate/tenant tier.
- Tắt feature không thiết yếu.
- Giảm mức xử lý song song.
- Ưu tiên operation có SLO/business criticality cao.

Degraded mode cần owner, thông báo và điều kiện thoát. Không để giới hạn tạm thời trở thành trạng thái production không được quản lý.

## 11. Failback về site chính

Failback là một thay đổi riêng, không phải thao tác tự động đảo ngược failover. Site chính có thể đã lỗi thời, dữ liệu có thể đã phát sinh trên site mới và topology có thể cần resynchronize.

### 11.1. Điều kiện trước failback

- Nguyên nhân sự cố ở site chính đã được xử lý hoặc cô lập.
- Compute, network, storage, identity và dependency đã được kiểm tra.
- Site chính đã được đồng bộ dữ liệu từ site đang active.
- Replication direction và lag được xác minh.
- Fencing/authority transition được lên kế hoạch.
- Capacity và routing đã sẵn sàng.
- Có approval và maintenance/traffic window phù hợp.
- Rollback/abort path rõ ràng.

### 11.2. Trình tự failback

1. Lập change/continuity plan riêng.
2. Kiểm tra site chính và dependency.
3. Đồng bộ dữ liệu từ site active hiện tại về site chính.
4. Xác minh consistency và replication catch-up.
5. Chọn thời điểm và freeze/limit writes nếu cần.
6. Xin approval từ authority được chỉ định.
7. Fence writer hiện tại và chuyển authority theo runbook.
8. Promote/activate site chính.
9. Chuyển traffic theo cohort và xác minh SLI/workflow.
10. Giữ site còn lại ở trạng thái standby có kiểm soát.
11. Theo dõi và cập nhật continuity inventory.

Không failback chỉ để đưa hệ thống “về bình thường” khi site hiện tại đang ổn định và chưa có bằng chứng site chính an toàn.

## 12. Truyền thông và phối hợp khi kích hoạt

Failover ảnh hưởng nhiều nhóm và có thể tác động khách hàng/đối tác. Continuity plan cần quy định:

- Ai thông báo activation decision và thời điểm.
- Kênh incident bridge và kênh dự phòng nếu hệ thống chính lỗi.
- Stakeholder nội bộ, business owner, customer support và vendor cần nhận thông tin.
- Nội dung thông báo: phạm vi, trạng thái, tác động dữ liệu đã biết, hành động và mốc cập nhật tiếp theo.
- Ai được phép tuyên bố service restored hoặc data reconciled.
- Cách handoff giữa các ca trực.

Không khẳng định “không mất dữ liệu” nếu chưa xác minh RPO và reconciliation. Thông báo cần phân biệt dữ liệu đã xác nhận, dữ liệu có nguy cơ và phần chưa rõ.

## 13. Runbook kích hoạt failover

Runbook cần chứa các bước có thể thực hiện, expected result và stop condition. Ví dụ cấu trúc:

### 13.1. Trước khi trình kích hoạt

1. Xác nhận incident severity và failure domain.
2. Ghi SLI, synthetic check và phạm vi ảnh hưởng.
3. Xác minh trạng thái site chính và khả năng phục hồi tại chỗ.
4. Kiểm tra site dự phòng theo readiness checklist.
5. Lấy replication lag, last applied position và RPO estimate.
6. Xác minh fencing/quorum và quyền ghi duy nhất.
7. Kiểm tra capacity, network, identity, secrets và external dependencies.
8. Chuẩn bị traffic switch plan và rollback/abort criteria.
9. Trình decision record cho Authorized Activator.

### 13.2. Khi có quyết định kích hoạt

1. Ghi approval/activation event, actor, timestamp và authority basis.
2. Freeze hoặc hạn chế writes nếu policy yêu cầu.
3. Fence writer/site cũ và xác minh không thể ghi.
4. Promote standby theo thứ tự phụ thuộc.
5. Xác minh primary role, epoch, consistency và data point.
6. Chuyển traffic theo routing plan.
7. Chạy smoke test và business validation.
8. Theo dõi SLI, capacity, queue và error budget.
9. Ghi nhận RPO thực tế/ước tính, unknown transaction và reconciliation task.
10. Cập nhật incident status và thông báo stakeholder.

### 13.3. Stop conditions

Dừng mở rộng chuyển đổi và escalation nếu:

- Không xác định được ai có quyền kích hoạt.
- Site dự phòng không đạt readiness hoặc capacity.
- Không thể fence writer cũ.
- Replication state/RPO không rõ và vượt quyền chấp nhận rủi ro.
- Consistency check thất bại.
- Routing chuyển sang endpoint sai hoặc TLS/identity không hoạt động.
- SLI/dependency suy giảm mạnh sau khi mở traffic.
- Xuất hiện duplicate, data corruption hoặc invariant violation.

Không tiếp tục theo kiểu “best effort” qua các gate critical. Ghi rõ trạng thái đang dừng ở đâu và người cần quyết định tiếp.

## 14. Metrics và dashboard cho continuity/failover

Theo dõi khả năng sẵn sàng trước, trong và sau chuyển đổi.

| Nhóm | Metric/indicator | Câu hỏi |
|---|---|---|
| Primary health | Availability, latency, error rate, synthetic result | Site chính còn phục vụ được không? |
| Standby readiness | Health, capacity headroom, config drift, dependency status | Site dự phòng có thể nhận workload không? |
| Replication | Lag, last applied position, replication errors | RPO hiện tại là bao nhiêu? |
| Authority/fencing | Leader epoch, lease, fencing status, writer count | Có đúng một writer không? |
| Routing | DNS/route propagation, endpoint health, traffic share | Traffic đã chuyển đến đâu? |
| Recovery | RTO elapsed, smoke test, SLI restoration | Đã đạt tiêu chí phục hồi chưa? |
| Data | Reconciliation mismatch, unknown transactions, duplicate count | Dữ liệu và workflow có nhất quán không? |
| Backlog | Queue depth, oldest age, drain rate | Công việc tồn đọng còn bao nhiêu? |
| Capacity | CPU/memory/IOPS/network/pool/provider quota | Site mới có chịu được tải không? |
| Governance | Approval state, activation actor, decision timestamp | Quyết định có đúng thẩm quyền không? |

Alert cần cảnh báo khi standby không ready, replication lag vượt RPO budget, fencing health không rõ, certificate/secret sắp hết hạn, capacity headroom thấp hoặc runbook/authority contact không thể truy cập.

## 15. Kiểm thử và diễn tập failover

Một continuity plan chưa được diễn tập có thể chỉ đúng trên sơ đồ. Cần kiểm thử theo mức độ rủi ro và phạm vi được phê duyệt.

### 15.1. Các hình thức kiểm thử

| Hình thức | Phạm vi | Mục tiêu |
|---|---|---|
| Document/tabletop review | Người và quy trình | Xác nhận quyền, decision gate, contact và thứ tự |
| Component test | Một database/service/dependency | Kiểm tra promotion, replication hoặc health |
| Controlled failover test | Một workload/cohort trong môi trường phù hợp | Đo thời gian và kiểm tra traffic/data |
| Regional/site exercise | Failure domain lớn theo lịch đã duyệt | Xác nhận continuity end-to-end |
| Unannounced chaos test | Chỉ khi có chương trình và guardrail được phê duyệt | Kiểm tra khả năng phát hiện/phản ứng trong điều kiện bất ngờ |

Không tự ý tắt site production hoặc giả lập mất network trên diện rộng. Mức kiểm thử phải phù hợp safety guardrail và được người có thẩm quyền phê duyệt.

### 15.2. Kịch bản cần diễn tập

- Site chính mất hoàn toàn.
- Network partition khiến primary không reachable nhưng có thể vẫn ghi.
- Replica lag vượt RPO.
- Standby thiếu capacity hoặc quota.
- Identity provider/secret manager phụ thuộc site chính.
- DNS/traffic manager không cập nhật đúng.
- External provider từ chối source region mới.
- Failover thành công nhưng queue/backlog tăng mạnh.
- Người có thẩm quyền chính không liên lạc được.
- Activation bị abort do fencing hoặc consistency gate fail.
- Failback sau khi site chính đã phục hồi.

### 15.3. Đo kết quả

Ghi:

- Thời điểm phát hiện, xác nhận, decision và activation.
- Thời điểm fencing, promotion, routing và smoke test.
- RTO thực tế theo định nghĩa.
- RPO thực tế/ước tính và giới hạn đo.
- Lỗi thao tác, approval delay và contact delay.
- SLI trước/sau và observation window.
- Data reconciliation và backlog drain time.
- Các step chưa thực hiện được và action owner.

### 15.4. Kiểm tra người có thẩm quyền

Diễn tập phải chứng minh người được chỉ định có thể:

- Nhận thông tin cần thiết qua kênh phù hợp.
- Truy cập evidence và readiness checklist.
- Hiểu RTO/RPO, data risk và lựa chọn thay thế.
- Xác nhận quyền kích hoạt hoặc từ chối có lý do.
- Ghi nhận quyết định và người thực hiện.
- Chỉ định người thay thế nếu không thể tham gia.

## 16. Mẫu activation decision record

```yaml
failover_decision:
  incident_id: "INC-[identifier]"
  service: "[service name]"
  primary_failure_domain: "[region/zone/cluster/site]"
  standby_target: "[approved target]"
  assessed_at: "[UTC timestamp]"
  impact:
    critical_operations: ["[operation]"]
    affected_regions: ["[region]"]
    sli_state: "[IMPACTED/AT_RISK/UNKNOWN]"
  recovery_objectives:
    rto_target: "[approved duration]"
    rpo_target: "[approved duration or data point]"
  evidence:
    primary_health: "[dashboard/query reference]"
    standby_readiness: "[checklist reference]"
    replication_position: "[log sequence/watermark]"
    estimated_rpo: "[duration/data point + limitation]"
    fencing_status: "[evidence reference]"
    capacity_status: "[evidence reference]"
  decision:
    recommendation: "FAILOVER / WAIT / DEGRADED_MODE / ABORT"
    rationale: "[evidence-based reason]"
    accepted_risks: ["[known risk]"]
    authorized_by: "[authorized role]"
    authority_reference: "[policy/delegation reference]"
    decided_at: "[UTC timestamp]"
  execution:
    runbook_version: "[version]"
    executor: "[operator/team]"
    fencing_completed_at: null
    promotion_completed_at: null
    traffic_switch_completed_at: null
    recovery_verified_at: null
  follow_up:
    reconciliation_owner: "[team/role]"
    failback_review: "[planned/not planned]"
```

Các trường là mẫu tham khảo. Không ghi secret hoặc dữ liệu nhạy cảm; dùng link có RBAC đến evidence. Decision record phải giữ cả quyết định abort/wait để giải thích vì sao không failover.

## 17. Mẫu standby readiness checklist

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Ownership | Ai sở hữu site và ai trực? | Owner/on-call reference |
| Compute | Capacity có đủ cho workload và burst không? | Load/capacity test |
| Network | Route, firewall, DNS, ingress/egress sẵn sàng? | Network test |
| Identity | Workload identity, IAM và break-glass hoạt động? | Access test/audit |
| Secrets | Key/certificate/config có sẵn và đúng version? | Secret reference/rotation test |
| Data | Replica/backup đủ mới và integrity đạt? | Replication/restore report |
| Fencing | Có thể ngăn writer cũ? | Fencing/epoch test |
| Dependencies | Provider/broker/storage có thể truy cập? | Dependency checks |
| Observability | Dashboard, logs, alerts và routing hoạt động? | Synthetic/alert drill |
| Operations | Runbook, authority contact và bridge sẵn sàng? | Exercise record |
| Business | Workflow critical và data residency được đáp ứng? | Business validation |
| Recovery | RTO/RPO đã được đo trong diễn tập? | Exercise report |

## 18. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không xác định người kích hoạt | Trì hoãn hoặc kích hoạt sai thẩm quyền | Authority matrix và delegation rõ |
| IC mặc nhiên có quyền promote | Quyết định vượt thẩm quyền | Tách coordination và activation authority |
| Chỉ dựa vào một alert | Failover không cần thiết hoặc sai failure domain | Đối chiếu SLI, synthetic và dependency evidence |
| Không kiểm tra replication lag | Mất dữ liệu vượt RPO | Lấy data point gần thời điểm quyết định |
| Promote trước fencing | Split brain/dual writer | Fence và xác minh trước promotion |
| Standby chưa test capacity | Quá tải ngay sau traffic switch | Load test và capacity headroom |
| Quên identity/secrets/network | Service boot nhưng không thể hoạt động | Standby readiness checklist toàn diện |
| Chuyển traffic toàn bộ ngay | Retry/connection storm và blast radius lớn | Staged traffic và guardrail |
| Chỉ kiểm tra HTTP 200 | Workflow/data có thể chưa phục hồi | SLI, business validation, reconciliation và backlog |
| Failback quá sớm | Lặp lại outage hoặc mất dữ liệu mới | Kế hoạch failback riêng và readiness gate |
| Không diễn tập authority | Người có quyền không sẵn sàng khi cần | Tabletop có activation decision thực hành |
| Không ghi RPO risk | Stakeholder hiểu sai về mất dữ liệu | Decision record nêu rõ data point và limitation |

## 19. Checklist ORR cho failover và continuity

Reviewer cần xác nhận:

1. Service có continuity plan và failure domain được định nghĩa.
2. RTO/RPO được xác định theo service/workflow/data class và có cách đo.
3. Người có thẩm quyền kích hoạt, người thay thế và emergency delegation được chỉ rõ.
4. IC, Technical Lead, Data Owner, Operator và Communications role được phân công.
5. Điều kiện trigger, evidence tối thiểu, decision gate và stop condition được phê duyệt.
6. Site dự phòng có compute, network, storage, identity, secrets và dependency readiness.
7. Capacity đã được kiểm tra với workload/burst representative.
8. Replication lag, last applied point, RPO và data consistency có telemetry.
9. Fencing/quorum/leader authority ngăn split brain và dual writer.
10. Traffic routing, DNS, certificate, client retry và staged switch đã được kiểm thử.
11. Dashboard, alert, runbook, incident bridge và vendor contact hoạt động từ site dự phòng.
12. Quy trình activation decision có audit, approval và evidence reference.
13. Smoke test, business validation, reconciliation và backlog recovery được định nghĩa.
14. Failback có kế hoạch, approval, data sync và stop condition riêng.
15. Tabletop/controlled exercise đã kiểm tra người có thẩm quyền và đo RTO/RPO thực tế.
16. Có action owner/deadline cho mọi gap và lịch diễn tập tiếp theo.

Các thiếu sót có thể chặn phát hành gồm: không có Authorized Activator hoặc delegation; RTO/RPO không rõ; site dự phòng chưa được kiểm thử; không thể fence writer cũ; replication state không đủ để đánh giá data loss; thiếu quyền truy cập/runbook/observability; hoặc chưa có cách xác minh dữ liệu và workflow sau chuyển đổi. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 20. Tiêu chí hoàn thành

Phương án failover sẵn sàng cho production khi nhóm có thể trả lời và chứng minh:

- Failure domain nào kích hoạt phương án và bằng chứng xác nhận là gì?
- RTO/RPO áp dụng cho service, workflow và data class nào?
- Site dự phòng có đủ capacity, identity, network, secrets và dependency không?
- Replication point và RPO thực tế được xác định ra sao?
- Ai có quyền kích hoạt, ai thay thế và emergency delegation được dùng khi nào?
- Làm thế nào để fence writer cũ và bảo đảm chỉ có một authority ghi?
- Thứ tự promote, routing, validation và stop condition là gì?
- Dữ liệu, backlog và giao dịch unknown được đối soát thế nào?
- Ai xác nhận service restored và data reconciled?
- Failback được phê duyệt và thực hiện như một thay đổi riêng ra sao?
- Bằng chứng diễn tập chứng minh thời gian và khả năng thực hiện của con người thế nào?

Failover an toàn cần cả site dự phòng đủ điều kiện lẫn một quyết định có thẩm quyền dựa trên bằng chứng. Khi authority, RTO/RPO, fencing, data readiness, traffic switch, recovery validation và failback đều được chuẩn bị và diễn tập, nhóm có thể chuyển đổi trong tình huống khẩn cấp mà vẫn kiểm soát được rủi ro dữ liệu, blast radius và trách nhiệm vận hành.
