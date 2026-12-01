# Xử lý phân vùng mạng và quan sát trái ngược giữa các vùng

Trong hệ thống triển khai nhiều region, cùng một dịch vụ có thể được quan sát từ nhiều vị trí với kết quả khác nhau. Region A báo API timeout, region B vẫn phục vụ bình thường; health check nội bộ của một vùng xanh nhưng probe từ bên ngoài đỏ; một cụm cho rằng database primary đã mất kết nối trong khi cụm khác vẫn đọc được dữ liệu. Những tín hiệu này có thể trông như mâu thuẫn, nhưng thường phản ánh một thực tế của hệ thống phân tán: mạng có thể hỏng một phần, theo một chiều hoặc chỉ giữa một số cặp thành phần.

Phân vùng mạng (network partition) xảy ra khi một số thành phần không thể trao đổi thông tin với nhau trong khi các phần khác vẫn hoạt động. Hệ thống không nhất thiết ngừng hoàn toàn. Một region có thể tiếp tục xử lý request cục bộ nhưng không thể đồng bộ với region khác; control plane có thể mất kết nối trong khi data plane vẫn phục vụ; hoặc client ở một ISP chỉ không thể truy cập một vùng.

Khi quan sát trái ngược, nhiệm vụ của người trực là xác định phạm vi kết nối bị ảnh hưởng, phân biệt lỗi dịch vụ với lỗi đường quan sát, bảo vệ tính nhất quán của dữ liệu và chỉ failover khi có đủ bằng chứng. Không nên chọn một dashboard làm sự thật duy nhất hoặc tự động chuyển traffic chỉ vì một probe báo đỏ.

Sau bài học này, bạn có thể:

- Nhận diện phân vùng mạng đối xứng, bất đối xứng và lỗi một phần.
- Phân biệt lỗi data plane, control plane, health check và telemetry pipeline.
- Đọc các tín hiệu khác nhau theo region, availability zone, network path và vantage point.
- Hiểu ảnh hưởng của partition tới quorum, leader election, replication và split-brain.
- Thiết kế alert theo phạm vi vùng, dependency và chất lượng quan sát.
- Ra quyết định failover có kiểm soát, tránh ghi kép hoặc mất tính nhất quán.
- Điều phối điều tra khi các region báo trạng thái trái ngược và xác minh phục hồi sau partition.

## 1. Network partition là lỗi kết nối một phần

Trong mô hình đơn giản, một ứng dụng có thể được chia thành nhiều region:

~~~mermaid
flowchart LR
    U["Users"] --> G["Global traffic manager"]
    G --> A["Region A"]
    G --> B["Region B"]
    A <--> D["Replication / shared dependency"]
    B <--> D
    A <--> B
~~~

Khi mọi kết nối đều tốt, các vùng có thể trao đổi health, replication và metadata. Khi partition xảy ra, một hoặc nhiều đường kết nối bị gián đoạn:

~~~mermaid
flowchart LR
    U["Users"] --> G["Global traffic manager"]
    G --> A["Region A"]
    G --> B["Region B"]
    A -. "partition" .- D["Replication / shared dependency"]
    B <--> D
    A -. "partition" .- B
~~~

Region A có thể vẫn nhận request từ người dùng tại chỗ nhưng mất kết nối tới database hoặc region B. Region B có thể tiếp tục hoạt động và nhìn thấy A là unreachable. Nếu hệ thống chỉ quan sát từ B, có thể kết luận A đã chết; nếu chỉ quan sát từ A, có thể nghĩ dependency đã chết. Cả hai góc nhìn đều có thể đúng đối với đường mạng riêng mà chúng sử dụng.

### Những dạng lỗi thường gặp

- **Partition hai chiều:** hai nhóm thành phần không thể trao đổi thông tin với nhau.
- **Partition một chiều:** A gửi được tới B nhưng phản hồi từ B không quay lại được, hoặc chiều ngược lại.
- **Packet loss:** kết nối vẫn tồn tại nhưng một phần packet bị mất, gây retry và timeout.
- **Latency hoặc jitter cao:** request có thể tới đích nhưng trễ hơn timeout hoặc lease.
- **Routing blackhole:** một tuyến mạng đưa packet vào đường không có đích đến.
- **DNS hoặc service discovery sai lệch:** một vùng phân giải tới endpoint cũ hoặc không thể tìm endpoint mới.
- **Firewall hoặc policy change:** chỉ một protocol, port hoặc nguồn cụ thể bị chặn.
- **Congestion:** mạng quá tải làm control message, replication và request tranh chấp băng thông.
- **Dependency partition:** ứng dụng vẫn kết nối nội bộ nhưng mất một dịch vụ dùng chung như database, broker hoặc identity provider.

Một partition không đồng nghĩa toàn bộ region mất điện. Nó có thể chỉ ảnh hưởng một subnet, một availability zone, một carrier hoặc một kết nối liên vùng.

## 2. Vì sao các vùng có thể quan sát trái ngược?

Quan sát phụ thuộc vào vị trí đo, đường đi mạng, loại probe và dependency mà probe sử dụng. Hai probe không nhất thiết đo cùng một thứ.

Ví dụ:

| Quan sát | Region A | Region B | Cách diễn giải ban đầu |
|---|---|---|---|
| Health endpoint nội bộ | Healthy | Healthy | Process và một phần dependency cục bộ có thể còn hoạt động. |
| Probe từ Internet | Timeout | Healthy | Có thể lỗi route, ISP hoặc edge path tới A. |
| Replication lag | Không lấy được metric | 45 giây | Có thể đường quan sát hoặc replication tới A bị gián đoạn. |
| Database write | Timeout | Thành công | Có thể A mất kết nối tới writer hoặc đang bị fencing. |
| DNS resolution | IP cũ | IP mới | Có thể cache hoặc propagation không đồng nhất. |

Các kết quả này không tự mâu thuẫn. Chúng có thể mô tả những lát cắt khác nhau của hệ thống.

### Các nguồn tạo ra khác biệt

1. **Vantage point:** probe chạy trong cùng region, từ region khác, từ Internet hoặc từ thiết bị người dùng.
2. **Network path:** hai nguồn đi qua carrier, peering, firewall, NAT hoặc load balancer khác nhau.
3. **Probe semantics:** endpoint /health có thể chỉ kiểm tra process; synthetic transaction có thể kiểm tra cả database và luồng nghiệp vụ.
4. **Cache:** DNS, service discovery, CDN hoặc client cache có thể giữ trạng thái cũ.
5. **Replication delay:** dữ liệu hoặc cấu hình chưa đồng bộ tới mọi vùng.
6. **Clock skew:** timestamp lệch khiến thứ tự sự kiện trông sai.
7. **Telemetry pipeline:** scrape, remote write hoặc collector có thể mất dữ liệu dù dịch vụ vẫn hoạt động.
8. **Partial degradation:** một vùng vẫn trả lời nhưng chỉ một số API, tenant hoặc dependency bị lỗi.

Hãy ghi lại nguồn đo và đường đi của mỗi tín hiệu. “Region A unhealthy” là kết luận quá rộng nếu dữ liệu thực tế chỉ cho biết probe từ một ISP không gọi được một endpoint.

## 3. Phân biệt data plane và control plane

Data plane xử lý traffic hoặc dữ liệu của người dùng. Control plane điều phối cấu hình, định tuyến, membership, leader election hoặc quản lý tài nguyên. Hai mặt phẳng có thể hỏng độc lập.

| Thành phần | Data plane | Control plane |
|---|---|---|
| API service | Request hiện tại có thể vẫn được xử lý. | Config, route hoặc membership có thể không cập nhật. |
| Load balancer | Existing traffic có thể vẫn đi qua. | Không nhận được health update hoặc config mới. |
| Database | Replica có thể tiếp tục phục vụ read. | Leader election, membership hoặc replication control có thể bị gián đoạn. |
| Kubernetes | Pod đang chạy có thể tiếp tục phục vụ. | API server hoặc controller không thể điều phối workload mới. |
| DNS/service discovery | Client cache có thể tiếp tục dùng endpoint cũ. | Record hoặc registry không cập nhật. |

Nếu control plane mất kết nối nhưng data plane còn hoạt động, restart hàng loạt hoặc ép failover có thể làm tình hình tệ hơn. Trước khi hành động, hãy xác định thao tác nào cần control plane và thao tác nào có thể tác động trực tiếp lên workload đang phục vụ.

## 4. Dựng ma trận reachability thay vì kết luận theo một probe

Khi có tín hiệu trái ngược, hãy lập ma trận nguồn đo và đích được kiểm tra. Mỗi phép đo nên có source region, target, protocol, thời điểm và loại kiểm tra.

Ví dụ:

| Source | Target | Kết quả | Ý nghĩa cần kiểm tra |
|---|---|---|---|
| Region A | API A nội bộ | Thành công | Service cục bộ còn phản hồi. |
| Region B | API A | Timeout | Kết nối liên vùng hoặc edge path tới A có vấn đề. |
| Region A | API B | Thành công | Một phần kết nối liên vùng có thể vẫn hoạt động. |
| Region B | API B nội bộ | Thành công | B có thể vẫn phục vụ cục bộ. |
| External probe 1 | API A | Timeout | Có thể là vấn đề route/ISP tới A. |
| External probe 2 | API A | Thành công | Không phải mọi nguồn đều mất kết nối tới A. |

Ma trận giúp nhận diện partition bất đối xứng và cô lập đường đi lỗi. Nó cũng giúp tránh nhầm lẫn giữa “region chết” và “một nguồn không tới được region”.

### Tách probe theo mục tiêu

- **Liveness:** process còn chạy và event loop còn phản hồi không?
- **Readiness:** instance có đủ điều kiện nhận traffic không?
- **Dependency health:** kết nối tới database, broker hoặc service cần thiết có hoạt động không?
- **Synthetic user journey:** người dùng có hoàn thành được giao dịch quan trọng không?
- **Network reachability:** một source có thể kết nối tới một target qua protocol cụ thể không?
- **Replication health:** dữ liệu có được truyền và áp dụng trong giới hạn cho phép không?

Không gộp mọi loại probe thành một health bit duy nhất. Một service có thể live nhưng không ready; ready tại chỗ nhưng mất dependency liên vùng; hoặc phục vụ read trong khi write bị chặn vì mất quorum.

## 5. Quorum, leader election và nguy cơ split-brain

Nhiều hệ thống phân tán dùng quorum để quyết định một thao tác hoặc thay đổi membership có đủ số phiếu hợp lệ hay không. Với nhóm có N thành viên và quorum đa số, số phiếu cần thường là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ nhóm 3 node cần 2 phiếu; nhóm 5 node cần 3 phiếu. Khi mạng chia thành hai nhóm, chỉ nhóm có quorum mới có thể tiếp tục những thao tác yêu cầu quorum trong hệ thống đó. Cách triển khai cụ thể phụ thuộc database, consensus protocol và topology.

### Ví dụ nhóm 3 node

~~~text
Normal:
  Region A: Node 1
  Region B: Node 2
  Region C: Node 3
  Quorum = 2

Partition:
  Side X: Node 1
  Side Y: Node 2 + Node 3

Side X: 1 vote, không đủ quorum
Side Y: 2 votes, có quorum
~~~

Trong mô hình này, side Y có thể tiếp tục hoạt động yêu cầu quorum; side X phải từ chối hoặc giới hạn những thao tác cần quorum. Đây chỉ là ví dụ về đa số phiếu. Không suy ra mọi request read/write đều bị xử lý giống nhau; cần đọc semantics và chính sách của datastore cụ thể.

### Split-brain là gì?

Split-brain xảy ra khi hai phía của một hệ thống cùng tin rằng mình có quyền làm primary hoặc ghi dữ liệu độc lập. Nếu cả hai nhận write rồi sau đó kết nối trở lại, dữ liệu có thể xung đột hoặc không thể tự động hợp nhất.

Nguyên nhân thường liên quan đến:

- Failover dựa trên timeout mà không có cơ chế fencing.
- Hai region cùng được cấu hình cho phép write.
- Lease hoặc membership không được kiểm tra nhất quán.
- Network partition làm mất liên lạc với primary nhưng không thu hồi quyền ghi của primary cũ.
- Operator ép promote replica khi chưa xác minh trạng thái writer hiện tại.

Không tự promote một replica chỉ vì primary không phản hồi từ góc nhìn của một region. Cần xác định hệ thống consensus, quorum, fencing token, lease và quy trình failover được hỗ trợ.

### Fencing và single-writer safety

Fencing ngăn một writer cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển. Một số hệ thống dùng generation, epoch hoặc fencing token tăng đơn điệu; storage hoặc dependency từ chối thao tác từ writer có token cũ. Cơ chế cụ thể tùy nền tảng.

Trước khi chuyển writer:

- Xác minh writer hiện tại đã bị cô lập hoặc bị fencing.
- Xác minh replica đích đủ mới theo RPO cho phép.
- Xác minh quorum hoặc điều kiện promotion của hệ thống.
- Bảo đảm chỉ một phía có quyền ghi.
- Ghi lại epoch/term hoặc bằng chứng ownership nếu nền tảng cung cấp.

## 6. Nhất quán dữ liệu và hành vi khi mất liên vùng

Một số hệ thống ưu tiên availability cục bộ và chấp nhận replication trễ; hệ thống khác từ chối write khi không thể bảo đảm quorum. Người trực cần biết semantics của dependency thay vì giả định mọi region đều có thể tiếp tục mọi thao tác.

| Kiểu hoạt động | Hành vi có thể xảy ra khi partition | Câu hỏi vận hành |
|---|---|---|
| Local read từ replica | Có thể tiếp tục nhưng dữ liệu có thể cũ. | Read staleness tối đa được chấp nhận là bao nhiêu? |
| Write yêu cầu quorum | Có thể bị từ chối ở phía không đủ quorum. | Quorum nằm ở đâu và còn bao nhiêu thành viên liên lạc được? |
| Asynchronous replication | Region nhận write có thể tiếp tục nhưng replica khác bị lag. | RPO và nguy cơ mất dữ liệu khi failover là gì? |
| Synchronous replication | Write có thể bị chậm hoặc từ chối khi peer không phản hồi. | Timeout và policy khi mất peer được cấu hình ra sao? |
| Eventual consistency | Hai vùng có thể tạm thời quan sát giá trị khác nhau. | Có conflict resolution và giới hạn staleness không? |
| Single-writer | Chỉ một vùng được quyền ghi. | Cơ chế fencing có ngăn writer cũ hoạt động không? |

Không áp đặt một chính sách “luôn ưu tiên availability” hoặc “luôn ưu tiên consistency” cho mọi dependency. Quyết định phụ thuộc vào nghiệp vụ, khả năng chấp nhận mất dữ liệu, loại giao dịch và kiến trúc thực tế.

### Định nghĩa RPO và RTO cho failover

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất được biểu diễn theo thời gian hoặc điểm dữ liệu.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

Failover nhanh hơn không có nghĩa tốt hơn nếu replica đích chưa có đủ dữ liệu và gây mất giao dịch vượt RPO. Runbook cần chỉ rõ điều kiện chấp nhận promotion, mức replication lag tối đa và cách xác minh dữ liệu sau chuyển vùng.

## 7. Phân biệt lỗi dịch vụ với lỗi telemetry

Một vùng không có metric mới có thể là service down, exporter down, scrape path bị partition, remote write lỗi hoặc dashboard query không lấy được dữ liệu. Nếu coi “không có dữ liệu” là “giá trị bằng 0”, cảnh báo có thể báo khỏe giả.

| Dấu hiệu | Khả năng | Cách xác minh |
|---|---|---|
| Request probe lỗi, metrics vẫn cập nhật | Service hoặc đường request lỗi. | So sánh endpoint, logs, traces và dependency. |
| Probe thành công, metrics stale | Scrape/exporter/remote-write có thể lỗi. | Kiểm tra target health, scrape timestamp và collector. |
| Region A không thấy region B, probe từ ngoài vẫn tới B | Partition hoặc route nội bộ liên vùng. | Kiểm tra path từ nhiều vantage point và network telemetry. |
| Dashboard global trống nhưng local Prometheus có dữ liệu | Thất bại ở federation, remote write hoặc query layer. | So sánh nguồn dữ liệu local và global. |
| Mọi probe từ một ISP lỗi, probe khác thành công | ISP, peering, DNS hoặc edge path. | Dùng probe độc lập và kiểm tra route. |
| Health endpoint xanh, synthetic transaction đỏ | Process sống nhưng luồng nghiệp vụ hoặc dependency lỗi. | Kiểm tra từng bước của synthetic journey. |

### No data không phải zero

Khi một series biến mất, Prometheus có thể không trả về kết quả cho biểu thức đó. Một alert dựa trên phép so sánh metric có thể không firing nếu series không tồn tại. Vì vậy:

- Có alert riêng cho scrape failure, exporter down và telemetry pipeline.
- Theo dõi freshness của metric quan trọng.
- Dùng absent() hoặc absent_over_time() phù hợp với schema để phát hiện thiếu series.
- Không dùng giá trị mặc định 0 nếu 0 có ý nghĩa “không có lỗi” nhưng thực tế là không quan sát được.
- Hiển thị trạng thái unknown/degraded telemetry riêng với healthy/unhealthy.

Ví dụ kiểm tra metric không xuất hiện trong 10 phút:

~~~promql
absent_over_time(
  service_request_errors_total{service="checkout", region="region-a"}[10m]
)
~~~

Biểu thức này chỉ phù hợp nếu series được kỳ vọng luôn tồn tại trong điều kiện bình thường và selector xác định đúng series. Nếu metric chỉ được tạo khi có lỗi hoặc labels thay đổi động, cần một tín hiệu heartbeat hoặc metric inventory khác để phát hiện missing telemetry.

## 8. Thiết kế alert theo region và vantage point

Alert cần giữ thông tin để phân biệt nơi phát hiện và nơi bị ảnh hưởng:

- source_region: region chạy probe hoặc collector.
- target_region: region được kiểm tra.
- service: dịch vụ được quan sát.
- dependency: dependency đang được kiểm tra.
- probe_type: internal, external, synthetic hoặc network.
- network_path hoặc provider: chỉ dùng nếu giá trị hữu hạn và không tạo cardinality quá lớn.
- severity, team, environment.

Không gộp mọi region thành một giá trị global trước khi xác định phạm vi. Một alert tổng có thể che việc chỉ một khu vực hoặc một đường mạng bị ảnh hưởng.

### Ví dụ probe theo cặp vùng

Giả sử metric synthetic probe có labels source_region, target_region và result. Có thể tính tỷ lệ probe lỗi theo nguồn và đích:

~~~promql
sum by (source_region, target_region) (
  rate(synthetic_probe_failures_total[5m])
)
/
sum by (source_region, target_region) (
  rate(synthetic_probe_attempts_total[5m])
)
~~~

Tỷ lệ lỗi cao từ nhiều source tới cùng target gợi ý vấn đề tại target hoặc edge của target. Nếu chỉ một source không tới được nhiều target, cần xem mạng hoặc collector của source. Nếu chỉ một cặp source-target lỗi, có thể là route hoặc peering giữa hai vùng.

Biểu thức này yêu cầu cả hai counter có labels tương thích và cùng định nghĩa attempt. Cần xử lý trường hợp denominator bằng 0 hoặc metric không có dữ liệu; không diễn giải absence là 0% lỗi.

### So sánh nhiều vantage point

Một quyết định failover quan trọng nên có nhiều bằng chứng độc lập:

- Probe nội bộ từ từng region.
- Probe bên ngoài từ nhiều mạng hoặc khu vực địa lý.
- Synthetic transaction theo luồng nghiệp vụ.
- Application SLI theo region.
- Network telemetry như packet loss, latency, route changes.
- Dependency health và replication state.

Không cần mọi nguồn đều phải đồng thuận tuyệt đối. Cần hiểu chúng đo gì, độ tin cậy ra sao và bằng chứng nào đủ cho hành động cụ thể.

## 9. Xử lý quan sát trái ngược theo quy trình

Khi Region A báo B unreachable nhưng B báo healthy, hãy điều tra theo thứ tự:

1. **Xác định câu hỏi chính xác:** A không gọi được API B, hay A không thấy metric B, hay người dùng không truy cập được B?
2. **Xác minh timestamp:** so sánh event time, scrape time và clock skew.
3. **Lập ma trận reachability:** thử A tới B, B tới A và từ nguồn ngoài tới cả hai.
4. **Tách probe:** liveness, readiness, dependency, synthetic và network probe.
5. **Kiểm tra control/data plane:** traffic hiện tại có tiếp tục được xử lý không, hay chỉ điều khiển và cập nhật bị lỗi?
6. **Kiểm tra quorum và ownership:** leader, writer, replica lag, lease và fencing đang ở trạng thái nào?
7. **Đánh giá tác động người dùng:** request success, latency, business transaction và phạm vi tenant/region.
8. **Đánh giá telemetry:** scrape, remote write, collector và dashboard có đang nhận đủ dữ liệu không?
9. **Đưa ra giả thuyết cạnh tranh:** partition liên vùng, lỗi edge, lỗi dependency, telemetry gap hoặc service degradation.
10. **Chọn hành động có thể đảo ngược:** giảm traffic, pause write, route một luồng đọc hoặc mở incident bridge theo runbook.
11. **Chỉ failover khi đủ điều kiện:** xác minh single-writer, quorum, replication lag và RPO.
12. **Theo dõi sau hành động:** xác minh cả vùng cũ, vùng mới, dữ liệu và luồng người dùng.

### Ghi lại bằng chứng thay vì ghi kết luận mơ hồ

Mẫu incident note:

~~~text
Observed:
- Probe từ region-a tới API region-b timeout trong 5 phút.
- Probe từ external-vantage-2 tới API region-b thành công.
- API region-b local health và request success vẫn bình thường.
- Replication link A-B không cập nhật heartbeat.

Hypotheses:
- Inter-region path A-B bị partition hoặc packet loss.
- Collector tại A không thể scrape target B.
- Một policy network vừa thay đổi.

Not yet established:
- Region B có thực sự mất khả năng phục vụ người dùng hay không.
- Writer ownership và replication safety có thay đổi hay không.

Actions:
- Giữ nguyên writer hiện tại theo runbook.
- Kiểm tra route và packet loss từ nhiều vantage points.
- Tạm dừng thao tác thay đổi topology cho tới khi xác minh quorum.
~~~

Ghi rõ điều chưa biết giúp đội khác không hiểu nhầm giả thuyết thành sự thật.

## 10. Quyết định traffic failover an toàn

Failover traffic và failover dữ liệu là hai hành động khác nhau. Chuyển request đọc hoặc request stateless sang region khác có thể ít rủi ro hơn chuyển quyền ghi của database. Hãy phân loại luồng trước khi chuyển.

| Loại traffic | Cân nhắc khi partition | Điều kiện quan trọng |
|---|---|---|
| Static content/CDN | Có thể route sang edge hoặc origin khác. | Cache freshness và origin availability. |
| Stateless read | Có thể chuyển sang region khỏe nếu dependency và dữ liệu đủ mới. | Read staleness nằm trong giới hạn nghiệp vụ. |
| Read từ replica | Có thể tiếp tục nhưng dữ liệu có thể trễ. | Replication lag và semantics của read. |
| Idempotent write | Chỉ chuyển khi writer ownership và deduplication an toàn. | Idempotency key, single-writer hoặc consistency protocol. |
| Non-idempotent transaction | Rủi ro cao khi retry hoặc chuyển vùng. | Không xử lý hai lần; có trạng thái giao dịch rõ ràng. |
| Background job/consumer | Có thể bị chạy trùng nếu hai region cùng active. | Lease, partition ownership và fencing. |

### Trước khi chuyển traffic

- Xác định region đích có capacity để nhận thêm tải.
- Xác minh dependency cần thiết ở region đích.
- Kiểm tra cache, session và dữ liệu có thể truy cập.
- Xác định request nào idempotent và request nào có side effect.
- Kiểm tra DNS/traffic manager propagation và TTL.
- Đánh giá health của đường người dùng tới region đích từ nhiều vantage point.
- Có kế hoạch quay lại khi partition phục hồi.

Không route toàn bộ traffic sang region chỉ vì dashboard của region đó xanh. Nó có thể chưa chịu tải thực tế, chưa có dữ liệu mới nhất hoặc không có quyền ghi.

## 11. Quản lý write ownership và tránh split-brain

Với hệ thống single-writer, cần một cơ chế xác định duy nhất region nào có quyền ghi. Khi mất liên lạc, không thể chỉ dựa vào việc một region không thấy primary để kết luận primary đã chết.

Trước khi promote:

1. Xác định quorum hoặc cơ chế consensus đang dùng.
2. Kiểm tra trạng thái leader/primary từ nhiều nguồn được hỗ trợ.
3. Xác minh writer cũ đã bị fencing hoặc không thể tiếp tục ghi.
4. Đo replication lag và xác định dữ liệu có thể mất.
5. Kiểm tra RPO và phê duyệt cần thiết.
6. Promote theo runbook của datastore.
7. Ghi nhận epoch/term/ownership mới nếu hệ thống cung cấp.
8. Kiểm tra writer cũ khi mạng phục hồi; không cho phép nó tự quay lại làm primary.

Nếu hệ thống dùng multi-writer hoặc conflict resolution, hãy hiểu quy tắc merge, idempotency và cách xử lý xung đột trước khi mở write ở nhiều phía. Không suy ra an toàn chỉ vì datastore hỗ trợ multi-region.

### Đối với queue và background worker

Partition có thể làm hai region cùng nghĩ rằng một consumer hoặc scheduler đã mất heartbeat. Nếu cả hai cùng xử lý một job, side effect có thể bị lặp.

- Dùng lease có fencing token hoặc cơ chế ownership của broker.
- Thiết kế consumer idempotent.
- Gắn job ID và trạng thái xử lý bền vững.
- Tránh dựa duy nhất vào timeout để kết luận worker cũ đã dừng.
- Kiểm tra dead-letter queue và retry storm khi kết nối trở lại.

## 12. DNS, routing và cache trong sự cố liên vùng

DNS hoặc global traffic manager thường tham gia failover, nhưng thay đổi DNS không làm mọi client chuyển vùng ngay lập tức.

Các yếu tố cần xem:

- TTL của DNS record.
- Cache của resolver, runtime và ứng dụng.
- Health check của traffic manager và vị trí thực hiện check.
- Connection pooling và keep-alive tới endpoint cũ.
- CDN cache và origin failover.
- Anycast, BGP route và peering giữa các ISP.
- Firewall, NAT, security group và network policy.

Một health check chạy từ control plane của provider có thể thành công trong khi người dùng ở một ISP không tới được endpoint. Ngược lại, probe từ một mạng bị lỗi có thể báo đỏ dù phần lớn người dùng vẫn truy cập được.

Hãy kiểm tra kết quả từ nhiều mạng và theo dõi traffic thực tế sau khi thay đổi route. Không coi TTL là thời gian bảo đảm mọi client đã cập nhật.

## 13. Thiết kế alert để giảm nhiễu trong partition

Partition có thể tạo ra nhiều triệu chứng cùng lúc: timeout, retry, replication lag, missing metrics và health check fail. Cần phân biệt tín hiệu nguyên nhân, triệu chứng và telemetry failure.

### Alert theo failure domain

Labels nên giúp định vị:

- source_region và target_region.
- service và dependency.
- cluster hoặc availability zone.
- probe_type và network provider khi tập giá trị được kiểm soát.
- severity, team và environment.

Không đưa IP động, request ID hoặc trace ID vào metric labels nếu chúng tạo cardinality lớn. Dùng logs/traces để điều tra từng kết nối.

### Grouping và inhibition

Có thể group các alert probe theo target_region và dependency để một partition không tạo hàng loạt notification. Tuy nhiên, vẫn giữ source_region trong alert để biết vantage point nào bị ảnh hưởng.

Một alert gốc như InterRegionConnectivityDegraded có thể ức chế một số cảnh báo hệ quả cùng cặp vùng nếu quan hệ đã được xác minh. Không dùng một source “network down” quá rộng để ức chế mọi alert của region; database hoặc application issue độc lập vẫn cần được thông báo.

### Phân biệt unhealthy và unknown

Nên có trạng thái riêng:

- **Healthy:** có dữ liệu mới và probe thành công theo tiêu chí.
- **Unhealthy:** có bằng chứng request hoặc dependency thất bại.
- **Unknown:** thiếu dữ liệu, collector mất kết nối hoặc probe không chạy.
- **Degraded:** vẫn phục vụ nhưng latency, loss hoặc error vượt ngưỡng.

Unknown không được coi là healthy. Nhưng unknown cũng không tự động chứng minh dịch vụ đã down; cần alert về khả năng quan sát.

## 14. Ví dụ PromQL cho quan sát liên vùng

Giả sử có metric synthetic probe với labels source_region, target_region và service. Có thể tính tỷ lệ thất bại:

~~~promql
sum by (source_region, target_region, service) (
  rate(synthetic_probe_failures_total[5m])
)
/
sum by (source_region, target_region, service) (
  rate(synthetic_probe_attempts_total[5m])
)
~~~

Tỷ lệ này giúp xác định cặp nguồn-đích có lỗi. Cần xác minh:

- Hai counter cùng định nghĩa một attempt.
- Labels tương thích và không có series trùng.
- Mẫu số lớn hơn 0.
- Metric không bị mất do scrape failure.
- Các probe không chỉ kiểm tra một protocol trong khi ứng dụng dùng protocol khác.

Biểu thức này yêu cầu cả hai counter có labels tương thích và cùng định nghĩa attempt. Cần xử lý trường hợp denominator bằng 0 hoặc metric không có dữ liệu; không diễn giải absence là 0% lỗi.

### Phát hiện không có dữ liệu probe

Nếu có một metric inventory hoặc heartbeat kỳ vọng tồn tại cho mỗi cặp vùng, có thể dùng nó để phát hiện series mất:

~~~promql
absent_over_time(
  synthetic_probe_success{source_region="region-a",target_region="region-b"}[10m]
)
~~~

Ví dụ này chỉ đúng nếu metric success được phát liên tục kể cả khi probe thất bại. Nếu metric chỉ xuất hiện khi thành công, việc không có series có thể vừa là probe failure vừa là collector failure. Hãy có heartbeat riêng để phân biệt.

## 15. Khi partition bắt đầu phục hồi

Mạng vừa kết nối lại không có nghĩa mọi trạng thái đã đồng bộ và an toàn.

Kiểm tra theo thứ tự:

1. Packet loss, latency và route đã ổn định từ nhiều vantage point chưa?
2. DNS, service discovery và connection pool đã cập nhật chưa?
3. Replication lag có giảm về giới hạn cho phép không?
4. Có conflict, duplicate event hoặc backlog cần xử lý không?
5. Writer ownership và leader election có duy nhất không?
6. Worker hoặc scheduler cũ có còn chạy và xử lý job trùng không?
7. Cache và read replica có dữ liệu đủ mới không?
8. Synthetic transaction và business SLI có phục hồi ở từng region không?
9. Traffic có thể chuyển về topology bình thường mà không tạo tải đột biến không?
10. Alert và inhibition có trở lại trạng thái bình thường không?

### Tránh recovery storm

Khi kết nối phục hồi, hàng loạt retry, backlog, cache miss và replication catch-up có thể tạo tải tăng đột ngột. Hãy:

- Điều tiết retry bằng exponential backoff và jitter.
- Giới hạn tốc độ replay queue.
- Theo dõi replication và database load.
- Khôi phục traffic theo từng bước.
- Tránh restart hàng loạt nếu không cần.
- Giữ idempotency cho các thao tác có side effect.

## 16. Diễn tập và kiểm thử phân vùng mạng

Không nên đợi sự cố thật mới biết hệ thống xử lý partition thế nào. Kiểm thử cần có phạm vi và kế hoạch rollback rõ ràng.

| Kịch bản | Điều cần quan sát | Kết quả mong đợi |
|---|---|---|
| Mất kết nối A tới B | Probe hai chiều, replication, route. | Alert chỉ rõ source-target bị ảnh hưởng. |
| Partition một chiều | Request và response path. | Không giả định lỗi hai chiều; xác định chiều hỏng. |
| Packet loss tăng | Retry, latency, error và saturation. | Phát hiện degradation trước khi timeout hàng loạt. |
| DNS trả endpoint cũ | Resolver, cache và client connection. | Có thể xác định nguồn record sai hoặc stale. |
| Control plane mất nhưng data plane còn | Existing request và khả năng cập nhật config. | Không restart hoặc failover không cần thiết. |
| Mất quorum | Leader, write behavior và fencing. | Phía không có quorum không tạo writer mới trái phép. |
| Telemetry remote write lỗi | Local metrics và global dashboard. | Trạng thái unknown được phân biệt với healthy. |
| Failover region | RPO, RTO, capacity và ownership. | Chỉ một writer hợp lệ; luồng người dùng phục vụ đúng. |
| Partition phục hồi | Backlog, retry, replication và duplicate jobs. | Catch-up có kiểm soát, không tạo recovery storm. |

Thực hiện trong staging hoặc game day được phê duyệt. Dùng fault injection có giới hạn, xác định trước phạm vi và tiêu chí dừng. Không chặn mạng production tùy tiện để thử nghiệm.

## 17. Mẫu runbook ngắn cho quan sát trái ngược

**Kích hoạt:** Một region báo dependency hoặc region khác unreachable, trong khi nguồn quan sát khác vẫn healthy.

**Bước 1 — Xác định phạm vi**

- Ghi source_region, target_region, service, dependency và thời điểm.
- Xác định probe là internal, external, synthetic hay telemetry.
- Kiểm tra có bao nhiêu vantage point cùng báo lỗi.

**Bước 2 — Bảo vệ trạng thái dữ liệu**

- Xác định datastore có quorum hay không.
- Xác minh primary/leader, replica lag và fencing.
- Không promote writer mới khi chưa chứng minh writer cũ đã bị cô lập.
- Nếu cần, pause write hoặc giới hạn luồng rủi ro theo runbook.

**Bước 3 — Đánh giá người dùng**

- So sánh request success, latency và business transaction theo region.
- Kiểm tra read/write riêng biệt.
- Xác định cohort hoặc ISP bị ảnh hưởng.

**Bước 4 — Chọn mitigation**

- Giảm traffic khỏi đường bị lỗi nếu region đích đủ capacity.
- Giữ read-only hoặc từ chối write nếu không bảo đảm consistency.
- Thực hiện failover chỉ theo điều kiện RPO/RTO và quy trình datastore.

**Bước 5 — Xác minh phục hồi**

- Kiểm tra reachability hai chiều, replication và ownership.
- Theo dõi retry/backlog.
- Chuyển traffic từng bước và xác nhận business SLI.
- Ghi timeline, quyết định và bằng chứng.

## 18. Những lỗi thường gặp

- Kết luận cả region down từ một probe ở một vị trí.
- Xem health endpoint xanh là bằng chứng toàn bộ luồng nghiệp vụ khỏe.
- Coi missing metrics là zero hoặc healthy.
- Không phân biệt lỗi data plane với control plane.
- Failover chỉ vì primary không phản hồi từ một region.
- Cho phép hai vùng cùng ghi mà không có fencing hoặc conflict strategy.
- Quên rằng DNS, cache và connection pool có thể giữ endpoint cũ.
- Dùng một source alert quá rộng để inhibition mọi cảnh báo của region.
- Gộp alert theo region nhưng làm mất source_region và target_region.
- Chuyển toàn bộ traffic sang region chưa đủ capacity.
- Không kiểm tra replication lag, RPO và RTO trước promotion.
- Khôi phục toàn bộ traffic hoặc backlog quá nhanh gây recovery storm.
- Không phân biệt provider outage với collector hoặc remote-write outage.

## 19. Checklist trước và trong incident

- [ ] Mỗi probe ghi rõ source, target, protocol, vantage point và timestamp.
- [ ] Có probe nội bộ, bên ngoài và synthetic cho luồng quan trọng.
- [ ] Có ma trận reachability hai chiều giữa các region.
- [ ] Health, readiness, dependency và telemetry health được tách riêng.
- [ ] Có trạng thái unknown cho dữ liệu thiếu hoặc stale.
- [ ] Alert giữ labels source_region, target_region và dependency cần thiết.
- [ ] Có dashboard cho latency, packet loss, error, replication và business SLI.
- [ ] Đã xác định quorum, leader, writer ownership và fencing behavior.
- [ ] Runbook nêu rõ RPO, RTO và điều kiện promotion.
- [ ] Có capacity check trước khi chuyển traffic.
- [ ] Không có hai writer cùng hoạt động ngoài thiết kế.
- [ ] Retry, queue replay và recovery có rate limit/backoff.
- [ ] Inhibition chỉ áp dụng cho triệu chứng cùng failure domain.
- [ ] Có quy trình diễn tập partition và phục hồi được phê duyệt.
- [ ] Incident note ghi bằng chứng, giả thuyết và điều chưa biết riêng biệt.

## Kết luận

Phân vùng mạng tạo ra lỗi một phần và quan sát khác nhau giữa các vùng; mỗi góc nhìn có thể đúng đối với đường mạng và dependency mà nó đo. Hãy dựng ma trận reachability từ nhiều vantage point, tách data plane khỏi control plane, phân biệt service failure với telemetry gap và hiểu rõ quorum, replication, writer ownership trước khi failover. Giữ trạng thái unknown khi thiếu bằng chứng, bảo vệ single-writer safety và khôi phục traffic theo từng bước. Cách tiếp cận này giúp giảm quyết định sai trong lúc hệ thống phân tán không còn một bức tranh sức khỏe thống nhất.
