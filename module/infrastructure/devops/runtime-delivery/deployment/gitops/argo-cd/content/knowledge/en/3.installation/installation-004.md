# Phân biệt mô hình cài đặt thông thường và mô hình sẵn sàng cao

## Mục tiêu bài học

Sau bài này, bạn có thể so sánh cài đặt Argo CD non-HA và HA, giải thích vì sao số replica chưa đủ chứng minh sẵn sàng cao, nhận diện phụ thuộc và failure domain, đồng thời xác định bằng chứng cần có trước khi coi một cài đặt đáp ứng mục tiêu vận hành.

Bài thuộc chương **Cài đặt** của module `DEVOPS_ARGO_CD`. Cả hai mô hình đều phục vụ GitOps: đọc cấu hình mong muốn, đối soát với Kubernetes và phân phối ứng dụng. Khác biệt nằm ở khả năng duy trì hoặc khôi phục chức năng khi thành phần gặp sự cố và ở mức đầu tư vận hành cần thiết.

## 1. Non-HA và HA khác nhau ở mục tiêu chịu lỗi

**Non-HA** là cách cài thông thường cho môi trường học, đánh giá hoặc thử nghiệm, không có đầy đủ bố trí dự phòng cho các thành phần cần thiết. Khi một thành phần đơn lẻ ngừng hoạt động, chức năng phụ thuộc vào nó có thể phải chờ Kubernetes khởi động lại hoặc bố trí Pod thay thế.

**High Availability — HA** hướng tới duy trì chức năng hoặc giảm thời gian gián đoạn khi một phần hệ thống hỏng. Argo CD có bộ manifest HA với các thành phần được điều chỉnh cho khả năng sẵn sàng và nhiều replica ở nơi được hỗ trợ. Tài liệu khuyến nghị HA cho production và non-HA cho đánh giá, demo, thử nghiệm. [Các kiểu cài đặt Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

| Khía cạnh | Cài đặt thông thường non-HA | Cài đặt HA |
| --- | --- | --- |
| Mục tiêu ban đầu | Đơn giản, thuận tiện học và đánh giá | Giảm gián đoạn trong phạm vi lỗi đã thiết kế |
| Số bản sao | Ít hơn, có các thành phần đơn lẻ | Tăng dự phòng cho thành phần hỗ trợ |
| Bố trí Pod | Có thể tập trung trên ít node | Cần xét phân tán theo failure domain |
| Cache và phụ thuộc | Cấu hình đơn giản hơn | Cần mô hình failover và phụ thuộc phù hợp |
| Tài nguyên | Thường thấp hơn | Cần thêm tài nguyên và dung lượng dự phòng |
| Kiểm chứng | Cài được và thực hiện chức năng | Còn phải kiểm chứng hành vi khi có lỗi |

HA luôn có phạm vi: chịu được mất một Pod, một node hay một zone là những yêu cầu khác nhau. Cụm từ “đã cài HA” cần gắn với một tập kịch bản đã kiểm tra, thay vì chỉ tên file manifest.

## 2. Đừng nhập nhiều lựa chọn cài đặt thành một

Argo CD có nhiều trục lựa chọn độc lập:

| Trục lựa chọn | Câu hỏi |
| --- | --- |
| Non-HA hay HA | Mức dự phòng và chịu lỗi của lớp CD là gì? |
| Multi-tenant hay Core | Cần đầy đủ API/UI và các chức năng sử dụng nào? |
| Cluster scoped hay namespace scoped | Quyền của instance trong cluster cài đặt được tổ chức thế nào? |
| YAML, Kustomize hay Helm | Cấu hình cài đặt được đóng gói và quản lý bằng công cụ nào? |
| Một instance hay nhiều instance | Phạm vi quản lý được chia theo đội, môi trường hoặc vùng ra sao? |

Chọn Helm không tự làm hệ thống thành HA. Chọn namespace riêng cũng không tạo dự phòng. Core là kiểu cài ít thành phần, không bao gồm API server/UI theo mô hình đầy đủ; nó không phải từ đồng nghĩa của cài đặt tiêu chuẩn non-HA. [Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

Trong một release Argo CD, các đường dẫn bundle thường được phân biệt như sau:

```text
manifests/install.yaml               → bundle tiêu chuẩn non-HA
manifests/ha/install.yaml            → bundle HA tương ứng
manifests/namespace-install.yaml     → phạm vi quyền theo namespace
manifests/ha/namespace-install.yaml  → biến thể HA theo phạm vi đó
```

Phải đọc bundle tại đúng release và các tùy chỉnh đang dùng để biết thành phần, quyền và số replica thực tế. Đường dẫn là cách nhận diện loại bundle, không phải khuyến nghị cài mọi bundle cùng lúc.

## 3. Những chức năng nào cần sẵn sàng?

Argo CD không chỉ có một màn hình web. Có ít nhất những luồng chức năng cần đánh giá:

1. Người dùng hoặc automation truy cập API, xác thực và gửi thao tác.
2. Hệ thống lấy source và tạo manifest mong muốn.
3. Controller quan sát cluster, so sánh và xử lý sync.
4. ApplicationSet tiếp tục sinh hoặc cập nhật tập Application khi có thay đổi.
5. Hệ thống lưu và đọc được cấu hình cần thiết.

```mermaid
flowchart LR
    U[Người dùng và automation] --> IN[Đường truy cập API]
    IN --> S[API server: replica được hỗ trợ]
    S --> K[Kubernetes API của cluster quản lý]
    C[Application controller theo topology được cấu hình] --> K
    C --> R[Repo-server: replica được hỗ trợ]
    R --> G[Git, chart và dependency]
    C --> T[Kubernetes API các cluster đích]
    S --> CACHE[Redis/cache và mô hình failover]
    C --> CACHE
    R --> CACHE
```

Sơ đồ mô tả các lớp phụ thuộc, không phải số replica mặc định của mọi bản cài. Một UI còn truy cập được chưa chứng minh repo-server đang tạo manifest hoặc controller đang đối soát bình thường. Ngược lại, API/UI lỗi không nhất thiết có nghĩa mọi controller đã ngừng hoạt động.

Để đánh giá HA, cần đo các luồng thực tế như đọc Application, render một thay đổi và triển khai workload thử nghiệm, đồng thời quan sát thời gian chúng phục hồi sau lỗi.

## 4. Mỗi thành phần có cách mở rộng và chịu lỗi riêng

### API server

API server phục vụ UI/CLI/API và các thao tác quản lý. Nhiều replica có thể giúp duy trì endpoint khi một Pod không sẵn sàng, nếu Service, ingress/load balancer, readiness và quá trình nâng cấp được cấu hình phù hợp.

Chỉ thêm replica nhưng đường truy cập vẫn đi qua một điểm lỗi đơn thì khả năng sử dụng từ bên ngoài vẫn có thể gián đoạn.

### Repository server

Repo-server truy cập nguồn và sinh manifest. Nhiều replica có thể phục vụ nhu cầu render và giảm phụ thuộc vào một Pod. Tuy nhiên, tất cả cùng phụ thuộc vào một máy chủ Git đang hỏng thì thêm replica không giải quyết được lỗi nguồn.

Cache local có thể phải được làm nóng lại khi Pod mới xuất hiện. Cần đo thời gian render và tải Git sau sự cố, không chỉ thời gian Pod chuyển sang Ready.

### Application controller

Application controller quản lý vòng đối soát. Việc tăng replica thường liên quan đến **sharding**: phân chia cluster hoặc phần công việc theo cấu hình được hỗ trợ. Không nên coi mọi replica là bản dự phòng đồng thời xử lý cùng một tập tài nguyên.

Với cơ chế sharding tĩnh được tài liệu mô tả, số replica và cấu hình liên quan phải nhất quán. Khi một shard không phục vụ, các cluster thuộc shard đó có thể bị trì hoãn cho tới khi cơ chế khôi phục tương ứng hoàn tất. [Mở rộng các thành phần Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Một số phiên bản còn có cơ chế phân phối cluster động với trạng thái tính năng và điều kiện bật riêng. Phải kiểm tra tài liệu đúng phiên bản; không mặc định đổi số replica là mọi cơ chế phân phối và failover đều đã hoạt động. [Dynamic Cluster Distribution](https://argo-cd.readthedocs.io/en/stable/operator-manual/dynamic-cluster-distribution/).

### Identity và controller bổ sung

Không áp dụng máy móc `replicas: 3` cho mọi Deployment. Các thành phần có trạng thái trong bộ nhớ hoặc yêu cầu phối hợp riêng có thể không phù hợp cách đó. Ví dụ, tài liệu HA lưu ý hạn chế khi tăng replica Dex do cơ sở dữ liệu trong bộ nhớ. [Lưu ý theo thành phần](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Nếu tăng replica ApplicationSet controller hoặc thành phần bổ sung khác, cần dùng cơ chế phối hợp được phiên bản đó hỗ trợ và kiểm chứng đúng chức năng, thay vì chỉ kiểm tra số Pod.

## 5. Redis là cache, còn dữ liệu quản lý ở đâu?

Argo CD lưu cấu hình dưới dạng đối tượng Kubernetes, như Application, AppProject, Secret và ConfigMap. Những đối tượng này được lưu qua Kubernetes API và hệ thống lưu trữ của cluster. Redis đóng vai trò cache có thể được dựng lại; nó không thay thế nguồn cấu hình và dữ liệu Kubernetes. [Trạng thái và cache trong Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

| Loại dữ liệu | Ý nghĩa khi thiết kế khôi phục |
| --- | --- |
| Manifest/configuration trong Git | Tái tạo phần trạng thái mong muốn đã được lưu và kiểm soát phiên bản |
| Application, AppProject, cấu hình Argo CD | Cần được quản lý và khôi phục bằng quy trình phù hợp |
| Credential/trust cần thiết | Cần cơ chế quản lý, cấp lại hoặc khôi phục an toàn |
| Redis/cache | Có thể tái dựng, nhưng quá trình làm nóng có thể tăng tải và độ trễ |
| Dữ liệu ứng dụng | Phải có chiến lược riêng ngoài việc khôi phục Argo CD |

Cài Redis HA giúp giảm một số rủi ro của lớp cache theo topology được cấu hình. Nó không bảo vệ khỏi mất dữ liệu etcd của cluster quản lý hoặc xóa nhầm Application có tác động đến workload.

Tương tự, Git còn nguyên không bảo đảm khôi phục được ngay một instance nếu credential, cấu hình xác thực hoặc các đầu vào cần thiết chưa được quản lý. Cần xem yêu cầu backup/restore riêng. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

## 6. Failure domain: ba Pod có thể cùng hỏng

Failure domain là phạm vi có thể chịu một lỗi chung, ví dụ node, máy host vật lý, rack hoặc zone.

```text
Ba replica trên một node:
  mất node → có thể mất cả ba replica

Replica trên nhiều node nhưng cùng host vật lý:
  mất host → có thể mất toàn bộ node giả lập

Replica phân tán theo zone phù hợp:
  có cơ hội tiếp tục phục vụ khi một zone lỗi,
  nếu các phụ thuộc và dung lượng còn lại cũng đáp ứng
```

Kubernetes có các cơ chế như pod anti-affinity và topology spread constraints để tác động cách phân bố Pod. Cấu hình còn phụ thuộc label topology, selector và tài nguyên node. [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).

Bộ manifest HA Argo CD tiêu chuẩn có yêu cầu ít nhất ba node khác nhau do anti-affinity. Cần đối chiếu với release/bundle sử dụng. Nếu một lab một node áp dụng nguyên cấu hình đó, Pod Pending có thể là hệ quả đúng của ràng buộc lập lịch. [Yêu cầu topology HA](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Chuyển required anti-affinity thành preferred có thể giúp Pod chạy trong lab hạn chế tài nguyên, nhưng đồng thời thay đổi mức bảo vệ. Từ việc mọi Pod đã Running không thể kết luận lab đó chịu được lỗi node như topology ban đầu.

Ba node kind chạy trên cùng laptop là môi trường tốt để học cách scheduler phân bố Pod, nhưng không cung cấp ba failure domain vật lý độc lập khi laptop tắt.

## 7. PDB, readiness và nâng cấp không thay thế nhau

Một số cơ chế thường cùng xuất hiện trong thiết kế HA nhưng có vai trò khác:

| Cơ chế | Vai trò |
| --- | --- |
| Readiness probe | Cho biết Pod có sẵn sàng nhận traffic hoặc công việc theo kiểm tra được định nghĩa |
| Replica | Cung cấp nhiều bản chạy cho thành phần hỗ trợ |
| Anti-affinity/spread | Phân tán các bản chạy trên topology |
| PodDisruptionBudget | Hạn chế một số gián đoạn tự nguyện qua Eviction API |
| Chiến lược rollout | Điều khiển thay thế Pod khi cập nhật workload của chính Argo CD |
| Resource requests và dung lượng dư | Giúp Pod được lập lịch và còn khả năng phục vụ khi mất một phần tài nguyên |

PDB không ngăn sự cố phần cứng hoặc mọi cách xóa Pod. Rolling update của Deployment/StatefulSet còn chịu cấu hình riêng, không chỉ PDB. [Disruptions trong Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

Ví dụ, đặt `minAvailable` cao hơn khả năng lập lịch thực tế có thể làm drain bị chặn. Ngược lại, PDB rộng không sửa được readiness check quá yếu khiến Pod chưa phục vụ đúng vẫn được coi là sẵn sàng.

Trong nâng cấp Argo CD, cần kiểm tra phiên bản, thay đổi API/CRD, tùy chỉnh và thứ tự phù hợp. Nhiều replica có thể giảm một số gián đoạn của lần cập nhật Pod, nhưng không bảo đảm cấu hình hoặc phiên bản mới không có lỗi.

## 8. HA, khả năng mở rộng và disaster recovery là ba mục tiêu

| Mục tiêu | Câu hỏi đánh giá |
| --- | --- |
| Sẵn sàng cao | Một phần hệ thống hỏng thì chức năng tiếp tục hoặc phục hồi trong bao lâu? |
| Khả năng mở rộng | Hệ thống xử lý được thêm bao nhiêu Application, cluster và yêu cầu render? |
| Disaster recovery | Sau sự cố lớn hoặc mất trạng thái, có thể tái tạo hệ thống và dữ liệu thế nào? |

Một controller được tăng CPU có thể xử lý tải tốt hơn nhưng vẫn chỉ có một Pod. Hai repo-server có thể giúp chịu lỗi Pod nhưng vẫn không đáp ứng tải khi cả hai thiếu tài nguyên. Một bộ backup tốt có thể khôi phục hệ thống sau sự cố mà không làm endpoint sẵn sàng trong lúc sự cố xảy ra.

Khi đặt mục tiêu, nên ghi rõ:

- Chức năng nào cần phục vụ: API, reconcile, sync hay toàn bộ luồng phát hành?
- Kịch bản lỗi nào được tính: Pod, node, zone hay toàn cluster?
- Thời gian gián đoạn có thể chấp nhận là bao lâu?
- Trạng thái nào được phép mất và khôi phục từ đâu?

RTO là mục tiêu thời gian khôi phục; RPO liên quan mức mất dữ liệu có thể chấp nhận theo thời gian. Đây là mục tiêu phải được thiết kế và kiểm chứng trong môi trường cụ thể, không phải giá trị tự có chỉ vì chọn bundle HA.

## 9. Quan sát bản cài thực tế

Các lệnh sau giúp đọc cấu hình sau khi cài, giả định namespace là `argocd` và `kubectl` đã trỏ đúng cluster quản lý:

```bash
kubectl -n argocd get deployments,statefulsets
kubectl -n argocd get pods -o wide
kubectl -n argocd get poddisruptionbudgets
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n argocd get events --sort-by=.lastTimestamp
```

Không chỉ đếm replicas mong muốn; cần kiểm tra số bản Ready/Available và nơi chúng đang chạy. Nếu Pod Pending, đọc điều kiện scheduler để phân biệt thiếu tài nguyên với anti-affinity, taint hoặc ràng buộc topology.

Có thể xem workload quan trọng theo tên của bản cài:

```bash
kubectl -n argocd get deployment argocd-server -o yaml
kubectl -n argocd get deployment argocd-repo-server -o yaml
kubectl -n argocd get statefulset argocd-application-controller -o yaml
```

Tên và loại workload có thể khác theo release, chart và tính năng đã bật. Các ví dụ giúp định hướng kiểm tra, không thay thế việc đọc kết quả `get deployments,statefulsets` của hệ thống thật.

Nên đối chiếu ba lớp:

```text
Cấu hình được quản lý trong Git/chart/overlay
                    ↓
Workload và policy thực tế trong Kubernetes
                    ↓
Hành vi quan sát được khi bình thường và khi có lỗi
```

Nếu chỉnh replica trực tiếp nhưng cấu hình cài Argo CD được GitOps quản lý, thay đổi có thể bị đưa về nguồn khai báo. Các điều chỉnh HA cần được lưu đúng nơi quản lý lâu dài.

## 10. Kiểm chứng HA bằng kịch bản có mục tiêu

Trong sandbox hoặc môi trường kiểm thử được chuẩn bị, xây dựng một bài kiểm chứng cho từng kịch bản. Không cần bắt đầu bằng một thử nghiệm lỗi diện rộng.

| Kịch bản | Điều cần quan sát |
| --- | --- |
| Một API server replica không phục vụ | Endpoint ngoài còn đọc Application và xử lý yêu cầu không? |
| Một repo-server replica mất | Render mới có tiếp tục được và độ trễ thay đổi thế nào? |
| Một controller shard bị gián đoạn | Application/cluster thuộc shard đó phục hồi đối soát khi nào? |
| Một node không còn khả dụng | Pod còn lại có được phân tán và đủ tài nguyên không? |
| Cache chuyển trạng thái/failover | API, reconcile và tải làm nóng cache có nằm trong mục tiêu không? |
| Git hoặc identity provider gián đoạn | Những chức năng nào bị ảnh hưởng và quy trình khôi phục là gì? |

Mỗi bài kiểm chứng cần có trạng thái ban đầu, phạm vi tác động, tiêu chí thành công và cách đưa môi trường về bình thường. Ghi lại thời điểm lỗi bắt đầu, thời điểm chức năng phục hồi và các tín hiệu như lỗi API, thời gian render hoặc hàng đợi reconcile.

Một kiểm tra chỉ dùng port-forward tới một Pod không đại diện đầy đủ cho đường truy cập load balancer mà người dùng production sử dụng. Cũng không thể kết luận HA chỉ bằng việc Pod bị xóa rồi Kubernetes tạo Pod mới; cần đo chức năng trong khoảng giữa hai thời điểm.

## 11. Lựa chọn và chuyển từ non-HA sang HA

Với mục tiêu học Application, diff, sync, drift và cấu trúc Git, non-HA thường giúp giữ lab dễ quan sát. Khi đánh giá khả năng chịu lỗi hoặc chuẩn bị vận hành production, hãy chuyển sang topology có đủ node và phụ thuộc phù hợp để kiểm chứng HA.

Một lộ trình chuyển đổi có thể gồm:

1. Chọn cùng một release và xác định rõ phương thức quản lý cài đặt.
2. Lưu các tùy chỉnh hiện có: quyền, SSO, ingress, repo/plugin và tham số.
3. So sánh bộ manifest hoặc chart values dự định dùng, gồm Redis và các workload controller.
4. Chuẩn bị topology, tài nguyên, chính sách lập lịch và đường truy cập.
5. Lập kế hoạch thay đổi, khôi phục và backup cần thiết.
6. Triển khai trong môi trường kiểm thử rồi xác nhận cả chức năng và kịch bản lỗi.
7. Giữ cấu hình cuối cùng trong nguồn quản lý để tái tạo và review.

Không nên cài một release mới, đổi phương thức cài và thay toàn bộ topology cùng lúc nếu mục tiêu chỉ là đánh giá một thay đổi HA; chia thay đổi giúp hiểu nguyên nhân khi có vấn đề. Đây là khuyến nghị thiết kế quy trình dựa trên khả năng quan sát, không phải giới hạn của Argo CD.

## 12. Những kết luận dễ sai

| Kết luận | Cách hiểu cần sửa |
| --- | --- |
| Ba replica nghĩa là chịu được mất node | Còn phụ thuộc nơi đặt Pod và các thành phần khác |
| API còn truy cập được nghĩa là CD hoạt động đầy đủ | Cần kiểm tra render, reconcile và sync |
| HA của Argo CD làm ứng dụng tự thành HA | Workload cần topology, replica và phụ thuộc riêng |
| Redis HA là backup cấu hình Argo CD | Cache và trạng thái bền vững có vai trò khác nhau |
| Tăng mọi controller replica như nhau là đủ | Cần cơ chế phối hợp/sharding của từng thành phần |
| Bundle HA bảo vệ khỏi xóa nhầm Git | Thay đổi hợp lệ về quyền vẫn có thể được đồng bộ |
| GitOps thay thế disaster recovery | Cần quản lý trạng thái, credential và dữ liệu ngoài Git |

## 13. Bài tập phân tích

Một nhóm cài ba replica API server và hai repo-server trên một node duy nhất; controller vẫn có một Pod; Redis dùng cấu hình đơn; Git chạy trên cùng máy host. Nhóm gọi đây là “Argo CD HA”.

Hãy phân tích:

1. Những lỗi Pod nào có thể được giảm tác động?
2. Khi node hoặc host hỏng, các replica còn ý nghĩa dự phòng không?
3. Nếu Git ngừng hoạt động, thêm repo-server có giải quyết được không?
4. Khi controller dừng, UI còn sống có bảo đảm sync tiếp tục không?
5. Cần thu thập bằng chứng nào trước khi tuyên bố chịu được mất một node?

Gợi ý: xem từng chức năng và phụ thuộc; replica cùng failure domain có thể mất đồng thời; controller và API là hai đường chức năng; kiểm chứng cần topology thực tế, dung lượng còn lại và thời gian phục hồi của các luồng CD.

Hãy chọn mô hình dựa trên **mục tiêu chịu lỗi, topology, phụ thuộc và bằng chứng kiểm thử**. Đây là cách biến một lựa chọn cài đặt thành thiết kế vận hành có thể giải thích và kiểm chứng được.