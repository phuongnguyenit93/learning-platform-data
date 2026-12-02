# Phân biệt quay lui phiên bản với chuyển vùng để khôi phục dịch vụ

> **Chương:** Triển khai đa vùng  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** phân biệt rollback phiên bản ứng dụng với regional failover; xác định hành động theo phạm vi lỗi, RTO/RPO, trạng thái dữ liệu và năng lực vùng dự phòng; phối hợp traffic routing, fencing, phục hồi và failback trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa rollback phiên bản và chuyển traffic sang vùng khác.
2. Nhận diện khi nào lỗi cần rollback ứng dụng, khi nào cần failover vùng, và khi nào cần phối hợp cả hai.
3. Đánh giá phạm vi ảnh hưởng, RTO, RPO, replication lag và khả năng phục hồi trước khi chọn hành động.
4. Tránh split-brain, ghi dữ liệu đồng thời và mất nhất quán khi chuyển vùng.
5. Lập runbook failover/failback có kiểm tra quyền sở hữu dữ liệu, routing, capacity và health.
6. Thực hành các kịch bản lỗi release trong một vùng, lỗi hạ tầng toàn vùng và lỗi dữ liệu dùng chung.

## 2. Hai hành động khác nhau giải quyết hai loại vấn đề

Trong triển khai đa vùng, dịch vụ có thể chạy ở nhiều region, mỗi region có cluster Kubernetes, workload, gateway và kết nối dữ liệu riêng. Khi có sự cố, người vận hành thường nghe hai hành động: **rollback** và **failover**. Chúng có thể được dùng cùng nhau, nhưng không thay thế nhau.

**Rollback phiên bản (application/version rollback)** đưa ứng dụng hoặc cấu hình từ release hiện tại về một phiên bản đã biết tốt. Mục tiêu là loại bỏ regression do thay đổi phần mềm, manifest, config hoặc feature. Rollback có thể thực hiện trong cùng một region hoặc lần lượt ở nhiều region.

**Chuyển vùng (regional failover)** chuyển lưu lượng và quyền phục vụ từ region đang lỗi sang region dự phòng hoặc region còn khỏe. Mục tiêu là khôi phục khả năng phục vụ khi một vùng hoặc đường phụ thuộc của vùng đó không còn đáp ứng. Failover có thể giữ nguyên release đang chạy, hoặc dùng release khác nếu vùng đích có phiên bản tương thích.

| Tiêu chí | Rollback phiên bản | Regional failover |
|---|---|---|
| Vấn đề chính | Regression do release/config/feature | Region, cluster, network hoặc dependency theo vùng bị gián đoạn |
| Thay đổi chính | Image, manifest, config, feature flag | Traffic route, vùng active, quyền ghi và đôi khi topology dữ liệu |
| Phạm vi | Một workload/service hoặc nhiều service | Một region hoặc một cell địa lý |
| Dữ liệu | Cần tương thích với phiên bản cũ | Cần xác định replica, replication lag và quyền sở hữu dữ liệu |
| Rủi ro nổi bật | Code cũ không đọc được dữ liệu mới | Split-brain, stale data, mất dữ liệu hoặc capacity không đủ |
| Thành công được xác nhận bằng | Phiên bản tốt chạy ổn và nghiệp vụ đúng | Traffic đến vùng khỏe, dữ liệu đúng và vùng đích phục vụ đủ tải |

Một câu hỏi hữu ích để phân biệt:

- Nếu vẫn phục vụ được ở region hiện tại nhưng release mới làm lỗi API, hãy điều tra rollback phiên bản.
- Nếu region hiện tại mất điện, mất kết nối mạng diện rộng hoặc cluster không thể phục vụ, hãy đánh giá failover.
- Nếu release mới gây lỗi trên toàn bộ các region vì cùng dùng một image/config lỗi, chuyển vùng đơn thuần sẽ đưa traffic tới một bản lỗi khác. Cần rollback release ở vùng đích hoặc phối hợp rollback và failover.
- Nếu lỗi nằm ở database toàn cục, failover ứng dụng sang region khác không giải quyết được cho tới khi xác định được trạng thái và quyền ghi dữ liệu.

## 3. Kiến trúc đa vùng và các thành phần cần phân biệt

Một kiến trúc tham khảo:

```text
                   Global DNS / Traffic Manager
                              |
                 +------------+------------+
                 |                         |
             Region A                  Region B
             (primary)                 (standby)
                 |                         |
          Regional Gateway          Regional Gateway
                 |                         |
          Kubernetes Cluster        Kubernetes Cluster
          - checkout v2             - checkout v2
          - order service           - order service
          - workers                 - workers
                 |                         |
          Local cache/queue         Local cache/queue
                 |                         |
             DB primary  ===== replication =====> DB replica
                 |
          External dependencies / shared services
```

Sơ đồ chỉ minh họa mô hình primary/standby có sao chép dữ liệu một chiều. Thực tế có thể là active-active, multi-primary, cell-based hoặc managed database có cơ chế failover riêng. Không giả định mọi thành phần đều có cùng topology:

- **Application plane:** Deployment, Pod, Service, Gateway/Ingress, service mesh.
- **Traffic plane:** DNS, global load balancer, CDN, API gateway, health-based routing.
- **Data plane:** database, object storage, cache, event broker, replication.
- **Control plane:** GitOps, CI/CD, cluster management, secrets, identity và automation.
- **External dependencies:** payment, email, identity provider, partner API, third-party services.

Một region có thể khỏe ở application plane nhưng không khỏe ở data plane. Ví dụ Pod Ready nhưng không kết nối được database primary. Ngược lại, DB replica có thể nhận replication bình thường nhưng Gateway của region không route được traffic.

Do đó, quyết định failover phải kiểm tra khả năng phục vụ end-to-end, không chỉ trạng thái Kubernetes.

## 4. Nhận diện nguyên nhân trước khi chọn hành động

Không nên chuyển vùng chỉ vì một deployment có Pod lỗi; cũng không nên rollback code khi toàn bộ region mất kết nối. Hãy xác định lỗi thuộc lớp nào và có phạm vi bao nhiêu.

| Dấu hiệu | Phạm vi có thể gặp | Hướng điều tra ban đầu |
|---|---|---|
| 5xx tăng ngay sau release ở một service | Ứng dụng/release | So sánh version, log, trace, feature flag; cân nhắc rollback |
| CrashLoop hoặc readiness fail ở Pod mới | Workload/config/runtime | Pod events, image, secret, probe, resource |
| Nhiều service trong một region mất kết nối | Region/network/control plane | Regional network, DNS, gateway, cluster và dependency |
| Region A lỗi nhưng Region B vẫn khỏe | Regional failure | Kiểm tra dữ liệu/capacity rồi failover nếu đủ điều kiện |
| Cả A và B cùng lỗi sau một release | Release/config dùng chung | Xác minh cùng artifact/config; rollback ở các region bị ảnh hưởng |
| Database primary lỗi hoặc replication lag cao | Data plane | Database health, promotion eligibility, RPO và fencing |
| Global DNS/traffic manager lỗi | Traffic/control plane | Kiểm tra control plane độc lập, health probe và phương án route |
| Một dependency bên ngoài lỗi ở mọi region | Shared dependency | Failover region có thể không giúp; cần degrade/fallback hoặc chờ dependency |

### 4.1. Dùng phạm vi lỗi để định hướng

- **Một Pod hoặc một replica:** để Deployment/controller tự phục hồi nếu không có dấu hiệu regression; không cần regional failover.
- **Một service trong một region:** xác định release/config; rollback service có thể đủ.
- **Nhiều service trong một region:** điều tra hạ tầng và shared dependency; cân nhắc regional failover.
- **Cùng một lỗi ở mọi region:** nghi ngờ release, cấu hình hoặc dependency toàn cục; rollback/forward-fix và đánh giá tác động chung.
- **Dữ liệu không nhất quán hoặc database mất quyền ghi:** ưu tiên bảo toàn dữ liệu, xác định primary và fencing trước khi mở traffic ghi ở vùng khác.

Không dùng một tín hiệu duy nhất để kết luận region đã chết. Health check cần tránh false positive do một endpoint hoặc dependency chập chờn.

## 5. Cây quyết định rollback hay failover

Quy trình rút gọn:

```text
Phát hiện dịch vụ suy giảm
          |
          v
Xác định phạm vi lỗi
          |
          +--> Chỉ release/service bị lỗi?
          |          |
          |          +--> Region còn khỏe và data path ổn?
          |                    |
          |                    +--> Có: rollback/disable feature
          |                    +--> Không: điều tra data/region
          |
          +--> Region hoặc hạ tầng vùng mất khả năng phục vụ?
                     |
                     v
             Region dự phòng đủ khỏe?
                     |
                     v
             Data replica đủ mới và an toàn?
                     |
                     v
             Fencing primary cũ thành công?
                     |
                     +--> Có: failover traffic/data
                     +--> Chưa: giữ write traffic, tiếp tục incident response

Sau khôi phục:
  xác minh nghiệp vụ -> ổn định -> lập kế hoạch failback
```

Trước khi chuyển traffic, phải trả lời được:

1. Vùng hiện tại còn nhận được traffic hay đã bị cô lập?
2. Region đích có application version và config tương thích không?
3. Region đích có đủ CPU, memory, connection, IP và database capacity không?
4. Dữ liệu replica mới nhất đến thời điểm nào?
5. Primary cũ đã bị fencing hoặc chắc chắn không thể tiếp tục ghi chưa?
6. Global traffic manager có thể route đúng và có thể quan sát hiệu lực không?
7. Rollback hoặc failback có thể thực hiện nếu vùng đích gặp vấn đề không?

Nếu chưa biết ai đang giữ quyền ghi, không cho hai vùng cùng nhận write. Giữ an toàn dữ liệu quan trọng hơn việc chuyển traffic ghi thật nhanh.

## 6. Rollback phiên bản trong kiến trúc đa vùng

Rollback release là hành động thay đổi phần mềm. Trong môi trường nhiều region, cần quyết định rollback ở đâu và theo thứ tự nào.

### 6.1. Release mới chỉ được triển khai ở một region

Ví dụ Region A đã chạy v2, Region B vẫn ở v1. Nếu v2 gây lỗi ở A và B chưa nhận release:

- Dừng pipeline không cho promotion tiếp sang B.
- Xác định lỗi thuộc v2 hay một dependency dùng chung.
- Nếu data/schema tương thích, rollback A về v1.
- Giữ B ở v1 và kiểm tra nó có đủ capacity nhận traffic nếu cần.
- Theo dõi database/event do v2 đã ghi trước khi quay lại v1.

Không cần failover chỉ vì A đang chạy release lỗi nếu A vẫn hoạt động và có thể rollback an toàn.

### 6.2. Release mới đã triển khai ở mọi region

Nếu v2 đã được rollout tới A và B, lỗi logic chung có thể xảy ra đồng thời. Chuyển traffic từ A sang B không giúp nếu B cũng chạy v2.

Cần:

1. Dừng promotion toàn cục.
2. Xác định revision/image digest đã biết tốt.
3. Kiểm tra schema, event và side effect do v2 tạo.
4. Rollback từng region hoặc theo cơ chế điều phối có thứ tự.
5. Xác minh service và dữ liệu ở mỗi region.
6. Chỉ route traffic tới vùng đã xác nhận khỏe.

Nếu data migration không tương thích ngược, không rollback code một cách mù quáng. Cần forward-fix, adapter hoặc phục hồi dữ liệu theo RPO.

### 6.3. Dùng image digest và config version đồng nhất

Trong multi-region, tag như `latest` hoặc tag có thể bị ghi đè làm cho hai region chạy binary khác nhau dù tên tag giống nhau. Ghi lại:

- Image digest.
- Git commit hoặc chart version.
- Deployment revision.
- ConfigMap/Secret reference và version.
- Feature flag/config version.
- Database migration version.
- Release ID và thời điểm áp dụng theo region.

Có thể rollback application nhưng giữ nguyên cấu hình hoặc schema nếu chúng đã được thiết kế tương thích. Không giả định mọi thành phần phải quay về cùng một timestamp; xác định dependency giữa code, config và dữ liệu.

### 6.4. Ví dụ rollback Deployment trong một cluster

Nếu Deployment được quản lý trực tiếp:

```bash
kubectl rollout history deployment/checkout-api -n production
kubectl rollout history deployment/checkout-api -n production --revision=<known-good-revision>
kubectl rollout undo deployment/checkout-api -n production --to-revision=<known-good-revision>
kubectl rollout status deployment/checkout-api -n production --timeout=10m
```

Đây là rollback Pod template của Deployment trong cluster đang thao tác. Nó không chuyển traffic toàn cầu, không khôi phục database và không rollback tự động ở cluster khác.

Nếu GitOps/Helm quản lý trạng thái, revert commit hoặc rollback release qua nguồn trạng thái chuẩn. Nếu chỉnh trực tiếp bằng kubectl, reconciler có thể ghi đè lại.

## 7. Regional failover: chuyển vùng để khôi phục khả năng phục vụ

Failover là quy trình chuyển workload/traffic và đôi khi quyền sở hữu dữ liệu từ vùng gặp sự cố sang vùng dự phòng. Phạm vi failover có thể là:

- **Traffic failover:** chuyển request mới sang region khác.
- **Application failover:** khởi động hoặc scale workload tại region đích.
- **Data failover:** promote database replica hoặc chuyển quyền ghi.
- **Dependency failover:** chuyển endpoint/cache/broker hoặc dùng dịch vụ thay thế.
- **Control-plane failover:** dùng hệ thống quản trị/automation dự phòng khi control plane chính không truy cập được.

Các lớp này có thể cần thứ tự khác nhau. Ví dụ, nếu database replica chưa được promote, ứng dụng ở region B có thể khởi động nhưng không ghi được. Nếu route traffic trước khi dữ liệu sẵn sàng, người dùng có thể đọc dữ liệu cũ hoặc nhận lỗi giao dịch.

### 7.1. Active-passive

Trong mô hình active-passive:

- Region A phục vụ chính.
- Region B giữ workload và dữ liệu dự phòng, có thể chạy ở quy mô nhỏ hơn.
- Khi A gặp sự cố, B được scale up, data replica được promote và traffic được chuyển.
- Sau khi A phục hồi, hai vùng cần đồng bộ và thực hiện failback có kiểm soát.

Ưu điểm là quyền ghi thường rõ ràng hơn. Nhược điểm là vùng standby có thể chưa được kiểm chứng dưới tải đầy đủ; capacity và quy trình scale-up phải được diễn tập.

### 7.2. Active-active

Trong active-active, nhiều region cùng phục vụ traffic. Điều này giảm thời gian chuyển traffic trong một số sự cố nhưng làm phức tạp data consistency:

- Dữ liệu có thể được ghi tại nhiều region.
- Cần quy tắc conflict resolution hoặc partition ownership.
- Có thể cần global transaction/consistency mechanism hoặc mô hình eventual consistency.
- Session, cache, queue và idempotency phải hoạt động qua region.
- Khi một vùng mất kết nối, phải tránh hai phía cùng nghĩ mình là primary.

Active-active không có nghĩa mọi database đều multi-primary an toàn. Nếu hệ thống dữ liệu chỉ hỗ trợ một writer, ứng dụng có thể active-active nhưng write vẫn phải được điều phối về một primary hoặc shard owner.

### 7.3. Warm standby và pilot light

- **Warm standby:** vùng dự phòng có workload và dịch vụ dữ liệu đang chạy ở quy mô thấp, sẵn sàng scale.
- **Pilot light:** giữ các thành phần cốt lõi như data replication, image, config và automation; workload ứng dụng được khởi chạy khi có sự cố.
- **Cold standby:** phần lớn tài nguyên chỉ được tạo khi failover; chi phí thấp hơn nhưng RTO thường dài hơn.

Mức sẵn sàng phải được kiểm tra thực tế. “Có cluster dự phòng” chưa đủ nếu thiếu secret, certificate, image, quota, route hoặc kết nối tới dependency.

## 8. RTO, RPO và trạng thái dữ liệu quyết định khả năng failover

**RTO (Recovery Time Objective)** là thời gian mục tiêu để khôi phục dịch vụ về mức chấp nhận được.

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

Một kế hoạch failover phải đáp ứng cả hai. Chuyển traffic trong 30 giây không có nghĩa RPO đạt nếu replica chậm 10 phút và có thể mất các giao dịch mới nhất.

### 8.1. Thành phần thời gian phục hồi

```text
T_failover =
  T_detect
+ T_decide
+ T_fence
+ T_promote_data
+ T_scale_or_start
+ T_route
+ T_validate
```

Trong đó:

- T_detect: phát hiện và xác nhận sự cố.
- T_decide: phân loại và quyết định failover.
- T_fence: cô lập writer cũ để ngăn split-brain.
- T_promote_data: promote replica hoặc chuyển quyền dữ liệu.
- T_scale_or_start: khởi chạy/scale ứng dụng và worker.
- T_route: chuyển traffic tại DNS/global load balancer.
- T_validate: xác minh health, endpoint và nghiệp vụ.

Nếu một bước được chuẩn bị trước hoặc chạy song song, thời gian có thể giảm. Tuy nhiên không bỏ bước fencing hoặc xác minh dữ liệu chỉ để đạt RTO trên giấy.

### 8.2. Đọc replication lag trước khi promote

Replication lag là độ trễ giữa dữ liệu đã commit ở primary và dữ liệu đã áp dụng ở replica. Cần đo:

- Thời điểm commit cuối cùng đã được replica áp dụng.
- Số transaction/LSN/offset còn chờ.
- Replication có đang chạy hay đã dừng.
- Replica có lỗi apply hoặc conflict không.
- Có thể xác định giao dịch nào bị thiếu sau failover không.

Với replication bất đồng bộ, một số giao dịch đã xác nhận ở primary có thể chưa tới replica. Nếu primary mất hoàn toàn, các giao dịch đó có thể mất. Nếu yêu cầu RPO bằng 0, phải có cơ chế đồng bộ hoặc xác nhận commit phù hợp với topology; không suy ra RPO bằng 0 chỉ từ việc có replica.

### 8.3. Ví dụ quyết định theo RPO

Giả sử RPO cho phép mất tối đa 60 giây dữ liệu. Replica hiện lag 15 giây và vẫn bắt kịp; vùng primary mất kết nối.

- Nếu đo được replica đã áp dụng tới thời điểm nằm trong giới hạn 60 giây và quy trình cho phép promote, có thể tiếp tục failover theo runbook.
- Nếu lag tăng lên 5 phút hoặc không xác định được trạng thái, chưa đủ bằng chứng để khẳng định RPO đạt.
- Nếu giao dịch bị thiếu có thể ảnh hưởng tiền hoặc tồn kho, cần chuẩn bị đối soát/compensation sau phục hồi.

Không lấy thời điểm heartbeat của replica thay cho watermark dữ liệu commit đã áp dụng.

## 9. Fencing và ngăn split-brain

**Split-brain** xảy ra khi hai vùng cùng tin rằng mình là primary và cùng nhận write. Hậu quả có thể là xung đột dữ liệu, ghi đè, tạo giao dịch trùng hoặc hai luồng xử lý không thể hợp nhất.

Trước khi promote region B, cần chắc chắn region A không còn quyền ghi. Các cơ chế có thể gồm:

- Fencing token/epoch tăng đơn điệu, database chỉ chấp nhận writer có epoch hiện hành.
- Lease hoặc quorum từ control plane độc lập.
- Thu hồi quyền ghi/credential của writer cũ.
- Cô lập network hoặc tắt workload/route tới primary cũ.
- Database-native failover/leader election có cơ chế fencing được hỗ trợ.

Chỉ đổi DNS không phải fencing. Region A có thể vẫn nhận request từ connection cũ, worker nội bộ hoặc client gọi trực tiếp. Cần chặn write ở tầng dữ liệu hoặc identity, không chỉ ở traffic manager.

### 9.1. Thứ tự failover an toàn

1. Tuyên bố incident và dừng các promotion/deploy liên quan.
2. Xác định primary/writer hiện tại và trạng thái replication.
3. Fence writer cũ hoặc xác nhận quorum đã thu hồi quyền.
4. Xác minh replica đích đủ mới theo RPO.
5. Promote database/partition theo cơ chế được hỗ trợ.
6. Cập nhật endpoint/secret/service discovery của ứng dụng.
7. Khởi chạy hoặc scale workload và worker ở vùng đích.
8. Chuyển traffic theo từng bước hoặc theo routing policy đã chuẩn bị.
9. Chạy smoke test và đối soát nghiệp vụ.
10. Theo dõi ổn định và khóa vùng cũ khỏi ghi cho tới khi được tái đồng bộ.

Trong một số managed database, dịch vụ điều phối leader election và fencing tự động. Runbook vẫn phải xác minh trạng thái primary mới và bảo đảm ứng dụng không dùng endpoint cũ.

### 9.2. Worker và queue cần được fencing riêng

Ngay cả khi database chỉ có một primary, worker ở region cũ có thể tiếp tục xử lý message. Dùng:

- Consumer ownership/lease có fencing token.
- Consumer group và offset được quản lý theo một writer/owner.
- Idempotency key cho side effect.
- Pause worker cũ trước khi bật worker mới nếu topology yêu cầu.
- Kiểm tra message in-flight, retry và dead-letter queue.

Không giả định chuyển traffic HTTP sẽ tự dừng background worker.

## 10. Quy trình regional failover trên Kubernetes/cloud

Giả sử Region A là primary, Region B là standby, mỗi vùng có Kubernetes cluster riêng và global traffic manager route tới regional Gateway.

### 10.1. Preflight trước sự cố

Phải chuẩn bị và diễn tập:

- Cluster B có phiên bản Kubernetes, CRD, controller và policy tương thích.
- Image digest và manifest đã được đồng bộ.
- ConfigMap/Secret, certificate, IAM/workload identity và quota sẵn sàng.
- Namespace, Service, Gateway/Ingress và NetworkPolicy đã được tạo.
- Autoscaler/node pool có thể scale trong RTO.
- Database replica và replication monitoring hoạt động.
- Queue, object storage, cache và external dependency có phương án.
- Global DNS/load balancer có health check và quyền thay đổi.
- Runbook có owner, lệnh, tiêu chí dừng và bằng chứng thành công.

Không chờ đến khi Region A mất mới phát hiện Region B thiếu image pull secret hoặc quota.

### 10.2. Kiểm tra sức khỏe vùng đích

Trước khi route:

```bash
kubectl get nodes
kubectl get deployments -A
kubectl get pods -n production -o wide
kubectl get services -n production
kubectl get endpointslices -n production
kubectl get events -n production --sort-by=.lastTimestamp
```

Các lệnh này chạy trong context cluster của Region B. Xác nhận kube-context trước khi thao tác để không vô tình sửa Region A. Sau đó kiểm tra:

- Deployment desired/ready/available replicas.
- EndpointSlice có endpoint Ready.
- Gateway/Ingress route và certificate.
- Pod có thể kết nối tới database writer mới.
- Worker chỉ hoạt động ở vùng được phép xử lý.
- Synthetic request qua đường ingress thực tế đạt.

### 10.3. Chuyển traffic

Global traffic manager có thể điều chỉnh weight hoặc loại Region A khỏi pool. Cần lưu ý:

- DNS TTL không bảo đảm mọi client chuyển ngay.
- Connection đang mở có thể tiếp tục tới vùng cũ.
- Session affinity có thể giữ user ở region cũ.
- Health probe có thể phát hiện lỗi chậm hoặc false positive.
- CDN cache có thể giữ response từ vùng cũ.
- Client/mobile có thể cache endpoint hoặc retry theo policy riêng.

Sau khi đổi route, kiểm tra request count thực tế theo region, không chỉ nhìn cấu hình control plane. Giữ khả năng route lại nếu vùng đích có regression.

### 10.4. Xác minh sau khi chuyển vùng

- Request mới tới Region B.
- Region A đã bị loại khỏi đường phục vụ hoặc bị fencing đúng cách.
- Database writer/endpoint là vùng đã promote.
- Không có hai writer hoạt động.
- Error rate, latency, saturation và queue lag trong ngưỡng.
- Luồng nghiệp vụ đọc/ghi và idempotency đạt.
- Không có dữ liệu thiếu vượt RPO đã thống nhất.
- On-call và business owner xác nhận mức phục vụ được khôi phục.

## 11. Khi nào cần kết hợp rollback và failover?

Một số tình huống cần cả hai hành động, theo thứ tự có kiểm soát.

### Tình huống A — Release v2 lỗi chỉ ở Region A

- Region A vẫn có hạ tầng và database khỏe.
- Region B chạy v1 và sẵn sàng.
- v2 gây lỗi do config hoặc code.

Có thể rollback A về v1, giữ B ở v1. Failover traffic sang B chỉ cần nếu A không thể phục vụ trong thời gian rollback hoặc cần giảm tải sự cố. Nếu B chưa được kiểm chứng hoặc không đủ capacity, route sang B có thể làm tình hình xấu hơn.

### Tình huống B — Region A mất toàn bộ network, nhưng v2 đã rollout ở B

- A không thể phục vụ.
- B còn khỏe về hạ tầng nhưng đang chạy v2.
- Lỗi v2 đã được phát hiện ở một luồng nghiệp vụ.

Cần đánh giá rollback B về release tốt trước khi/đồng thời chuyển traffic. Nếu traffic được route sang B khi v2 còn lỗi, failover chỉ chuyển người dùng từ một region hỏng sang một region có release lỗi.

### Tình huống C — Cùng một release lỗi ở tất cả region

- Cả A và B đều chạy v2.
- Cả hai cùng xuất hiện lỗi sau deploy.
- Region B không phải nơi an toàn hơn.

Ưu tiên dừng promotion và rollback/forward-fix release ở các region. Không failover giữa hai vùng đang cùng gặp regression.

### Tình huống D — Region A mất kết nối database, replica B lag cao

- Ứng dụng B vẫn Ready.
- Replica B chưa đáp ứng RPO.
- A có thể vẫn đang ghi nhưng đường kết nối bị phân vùng.

Không promote B và mở write chỉ dựa trên trạng thái Pod. Cần xác định A còn writer hay không, fence A, đánh giá watermark dữ liệu và quyết định chấp nhận RPO/restore theo quy trình. Đây là tình huống cần điều phối dữ liệu trước khi chuyển vùng.

### Tình huống E — Database dùng chung ở vùng thứ ba bị lỗi

Cả A và B không thể ghi vì cùng phụ thuộc database trung tâm. Regional failover ứng dụng không giải quyết lỗi data plane. Cần phục hồi database hoặc kích hoạt kiến trúc dữ liệu dự phòng; trong thời gian đó có thể chuyển dịch vụ sang chế độ read-only/degraded nếu nghiệp vụ cho phép.

## 12. Failback: quay về vùng ban đầu sau khi phục hồi

Failback là đưa dịch vụ từ vùng đang phục vụ sau failover về vùng ban đầu hoặc topology bình thường. Đây là hoạt động có rủi ro riêng; không nên tự động chuyển lại ngay khi region cũ báo healthy.

Trước failback:

1. Xác định nguyên nhân sự cố đã được khắc phục.
2. Tái tạo hoặc đồng bộ dữ liệu từ vùng đang active về vùng cũ.
3. Kiểm tra replication lag và xác nhận watermark.
4. Bảo đảm vùng cũ không còn quyền writer độc lập.
5. Cập nhật ứng dụng/config/secret và xác minh tương thích.
6. Chạy smoke test và load test ở vùng cũ.
7. Chọn cửa sổ ít tải và thông báo các bên liên quan nếu cần.
8. Chuyển traffic từng bước hoặc theo quy trình cutover đã diễn tập.
9. Theo dõi error/latency/data consistency.
10. Chỉ sau khi ổn định mới đưa topology về trạng thái standby/active-active dự kiến.

### 12.1. Không đảo chiều replication một cách tùy tiện

Sau failover, Region B có thể trở thành writer mới và chứa giao dịch phát sinh trong thời gian A ngừng hoạt động. A có thể có dữ liệu cũ hoặc các giao dịch đã commit trước khi mất kết nối nhưng chưa được replicate.

Không bật A làm writer ngay và không tự động đảo chiều replication nếu chưa biết dữ liệu nào là authoritative. Cần cơ chế re-seed/resync, conflict resolution hoặc quy trình database-native để đưa A theo trạng thái mới.

### 12.2. Failback có thể dùng traffic shift theo bước

Ví dụ:

- 100% traffic ở Region B sau failover.
- 5% sang Region A để kiểm tra route/latency và đọc.
- 10–25% sau khi health và dữ liệu đạt.
- 50% khi capacity và consistency đạt.
- 100% sau final validation.

Tỷ lệ này chỉ dùng nếu hai vùng có thể cùng phục vụ an toàn trong topology dữ liệu hiện tại. Với database single-writer, phải chuyển quyền ghi theo một cutover rõ ràng; không dùng traffic split để tạo hai writer ngoài thiết kế.

## 13. Runbook mẫu: release lỗi trong Region A và chuyển dịch vụ sang Region B

**Bối cảnh:** Region A đang chạy checkout v2 và nhận traffic chính. Region B chạy checkout v1, có database replica và capacity dự phòng. Sau release v2, 5xx tăng mạnh ở A. Đội vận hành cần đảm bảo B đủ điều kiện phục vụ.

### Giai đoạn 1 — Xác định lỗi và dừng promotion

1. Tuyên bố incident theo quy trình.
2. Dừng pipeline release để không triển khai v2 thêm.
3. Xác định lỗi chỉ thuộc checkout v2 hay nhiều service.
4. Kiểm tra Region B đang chạy release nào và có health tốt không.
5. Thu thập image digest, config version, deployment revision, log, trace và metric.

### Giai đoạn 2 — Quyết định rollback hay failover

- Nếu A còn khỏe và rollback v2 về v1 đáp ứng RTO, rollback A rồi giữ traffic.
- Nếu A không thể phục vụ trong RTO, đánh giá failover B.
- Nếu B cũng chạy v2 lỗi, rollback B trước khi route.
- Nếu lỗi thuộc database hoặc dependency dùng chung, giải quyết data plane/dependency trước khi chuyển vùng.

### Giai đoạn 3 — Kiểm tra dữ liệu và fencing

1. Xác định database primary hiện tại.
2. Đọc replication lag/watermark của B.
3. Kiểm tra các giao dịch v2 đã commit và tính tương thích của v1.
4. Fence writer A nếu chuyển quyền ghi sang B.
5. Promote replica B theo database runbook.
6. Cập nhật secret/endpoint của ứng dụng B tới writer mới.
7. Xác minh chỉ có một writer hợp lệ.

### Giai đoạn 4 — Chuyển traffic và xác minh

1. Scale workload B đủ capacity.
2. Kiểm tra Pod Ready, Service/EndpointSlice và Gateway.
3. Route traffic sang B theo global traffic manager.
4. Xác minh request count thực tế và loại A khỏi pool phục vụ.
5. Chạy smoke test đọc/ghi, kiểm tra order/payment và queue.
6. Theo dõi 5xx, latency, DB connection, replication và business metric.

### Giai đoạn 5 — Ổn định và lập kế hoạch failback

- Giữ A ở trạng thái không ghi.
- Thu thập dữ liệu và nguyên nhân gốc.
- Re-seed/resync A từ writer hiện tại khi phù hợp.
- Diễn tập kiểm tra A trước khi nhận lại traffic.
- Thực hiện failback riêng sau khi có kế hoạch và owner phê duyệt.

## 14. Bài thực hành: chọn rollback, failover hay phối hợp cả hai

**Bối cảnh:** Dịch vụ order-api chạy ở ba region: Region A (primary), Region B (warm standby) và Region C (warm standby). A vừa triển khai v3; B/C vẫn chạy v2. Database có primary tại A và replica bất đồng bộ tại B/C. RPO mục tiêu là 30 giây, RTO mục tiêu là 10 phút.

### Kịch bản 1 — v3 lỗi logic ở A

- A còn network và database khỏe.
- v3 tạo HTTP 500 do thay đổi API client.
- B/C chạy v2 và chưa nhận release.

Yêu cầu: xác định có thể rollback A về v2 không; kiểm tra v3 đã ghi schema/event gì; xác định có cần route traffic sang B không nếu rollback trong RTO.

### Kịch bản 2 — A mất kết nối vùng

- Cluster A không truy cập được.
- Replica B lag 12 giây, replica C lag 28 giây.
- B/C có application health tốt.
- Không biết A còn writer hay không.

Yêu cầu: chọn vùng đích theo RPO, xác định fencing cần thiết, kiểm tra capacity và thứ tự promote data/route traffic. Không chỉ chọn B vì lag nhỏ hơn; phải đánh giá khả năng fencing, trạng thái replica và runbook database.

### Kịch bản 3 — Release v3 lỗi ở mọi vùng

- Pipeline đã rollout v3 tới A/B/C.
- Cùng một lỗi tính phí xuất hiện ở cả ba region.
- Data plane còn khỏe.

Yêu cầu: dừng promotion, chọn revision tốt, xác định schema compatibility và rollback các region. Giải thích vì sao regional failover không giải quyết regression chung.

### Kịch bản 4 — Replica vượt RPO

- A mất kết nối.
- B lag 90 giây, C lag 120 giây.
- RPO mục tiêu là 30 giây.

Yêu cầu: đánh giá việc promote có vi phạm RPO không, xác định các phương án restore/reconciliation và ai có thẩm quyền chấp nhận mức mất dữ liệu nếu không còn replica đạt mục tiêu.

### Bảng ghi quyết định

| Hạng mục | Region A | Region B | Region C |
|---|---|---|---|
| Application version | | | |
| Config version | | | |
| Cluster/Gateway health | | | |
| Database role | | | |
| Replication lag/watermark | | | |
| Writer fenced? | | | |
| Ready capacity | | | |
| Traffic weight | | | |
| Business validation | | | |
| Quyết định | | | |

### Câu hỏi tự kiểm tra

1. **Rollback phiên bản có tự chuyển traffic sang region khác không?**  
   *Không. Rollback thay đổi image/config/feature của workload trong phạm vi thao tác; global routing là hành động riêng.*

2. **Regional failover có sửa được regression do cùng một image lỗi không?**  
   *Không nếu vùng đích chạy cùng image/config lỗi. Cần rollback hoặc forward-fix release ở vùng đích.*

3. **Vì sao phải fence writer cũ trước khi promote replica?**  
   *Để ngăn hai vùng cùng nhận write và tạo split-brain hoặc dữ liệu xung đột.*

4. **Replica lag 90 giây có đáp ứng RPO 30 giây không?**  
   *Không theo watermark đã biết. Cần đánh giá restore/reconciliation hoặc quyết định chấp nhận RPO khác theo thẩm quyền, không tuyên bố RPO đạt.*

5. **Pod Ready ở Region B có đủ để failover không?**  
   *Không. Cần xác minh data path, quyền ghi, capacity, route, dependency và nghiệp vụ end-to-end.*

6. **Khi nào có thể failback về Region A?**  
   *Sau khi nguyên nhân được xử lý, dữ liệu A đã được resync từ nguồn authoritative, quyền writer được điều phối và traffic shift đã được kiểm chứng.*

## 15. Checklist vận hành đa vùng

**Phân loại và quyết định**

- [ ] Đã xác định lỗi thuộc release, workload, region, data plane hay dependency toàn cục.
- [ ] Đã xác định các region đang chạy image/config/schema version nào.
- [ ] Đã dừng promotion hoặc pipeline liên quan.
- [ ] Đã so sánh rollback, failover và phương án phối hợp theo RTO/RPO.

**Trước regional failover**

- [ ] Region đích có cluster, image, config, secret, certificate và quota sẵn sàng.
- [ ] Workload, Gateway, Service và EndpointSlice khỏe.
- [ ] Database replica có watermark/lag đo được và đáp ứng RPO.
- [ ] Writer cũ đã được fence trước khi mở write ở vùng đích.
- [ ] Queue/worker, object storage, cache và external dependency có phương án.
- [ ] Global traffic manager và đường route đã được kiểm chứng.
- [ ] Capacity vùng đích đủ cho tải dự kiến.

**Sau failover**

- [ ] Traffic thực tế đã tới region đích.
- [ ] Không có hai writer.
- [ ] Smoke test đọc/ghi và business invariant đạt.
- [ ] Error rate, latency, saturation, queue và dependency ổn định.
- [ ] Giao dịch thiếu/trễ được đối soát theo RPO.
- [ ] Region cũ không tự nhận lại traffic hoặc quyền ghi.

**Trước failback**

- [ ] Nguyên nhân gốc đã được khắc phục.
- [ ] Dữ liệu vùng cũ đã được resync từ nguồn authoritative.
- [ ] Replication và consistency đã được xác minh.
- [ ] Application/config version tương thích.
- [ ] Quyền writer và traffic shift có kế hoạch rõ.
- [ ] Có người điều phối, cửa sổ và tiêu chí dừng.

**Kết luận:** rollback phiên bản khắc phục regression của phần mềm; regional failover khôi phục khả năng phục vụ khi một vùng không còn đáp ứng. Chọn đúng hành động bằng cách xác định phạm vi lỗi, trạng thái release, data plane, RTO/RPO và năng lực vùng dự phòng. Khi failover có thay đổi quyền ghi, phải fencing writer cũ và xác minh replica trước khi mở traffic. Khi vùng cũ phục hồi, failback cần resync dữ liệu và chuyển traffic có kiểm soát. Hai quy trình có thể phối hợp, nhưng mỗi quy trình giải quyết một nguyên nhân khác nhau và cần bằng chứng thành công riêng.
