# Điều kiện nên sử dụng Kubernetes và chi phí vận hành cần cân nhắc

Kubernetes là nền tảng điều phối container dựa trên **trạng thái mong muốn** (*desired state*). Người vận hành khai báo ứng dụng cần bao nhiêu bản sao, dùng image nào và được truy cập qua Service nào; các controller liên tục quan sát trạng thái thực tế để đưa hệ thống về trạng thái đã khai báo. Cơ chế này hữu ích khi phải triển khai, cập nhật, giám sát và khắc phục sự cố nhiều workload, nhưng bản thân Kubernetes không tự bảo đảm ứng dụng luôn sẵn sàng, tự động giảm mọi loại chi phí hoặc loại bỏ công việc vận hành.

Trong phần **Tổng quan Kubernetes** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, câu hỏi quan trọng trước khi học sâu về Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling là: **Hệ thống có thực sự cần mức độ điều phối này, và tổ chức có đủ nguồn lực để vận hành nó an toàn hay không?**

Sau bài này, bạn có thể:

- Nhận biết các yêu cầu kỹ thuật và tổ chức khiến Kubernetes trở thành lựa chọn hợp lý.
- Phân biệt lợi ích của Kubernetes với những điều vẫn phải tự thiết kế, đo lường và bảo trì.
- Ước tính tổng chi phí sở hữu (*Total Cost of Ownership* — TCO), gồm tài nguyên, mạng, lưu trữ, quan sát hệ thống và nhân lực.
- Lập một quyết định có căn cứ giữa Kubernetes, nền tảng container được quản lý, PaaS, máy ảo hoặc cách triển khai đơn giản hơn.

## 1. Kubernetes giải quyết vấn đề gì?

Giả sử một sản phẩm có các dịch vụ `web`, `catalog`, `checkout`, `payment-worker`. Mỗi dịch vụ có nhịp phát hành riêng và có thể phải tăng/giảm số bản sao theo tải. Khi chạy bằng các lệnh Docker thủ công trên một vài máy chủ, đội ngũ phải tự giải quyết việc đặt container lên máy nào, phát hiện container chết, thay thế bản sao, định tuyến lưu lượng, triển khai phiên bản mới và phân phối tài nguyên.

Kubernetes cung cấp một lớp điều phối thống nhất:

| Nhu cầu | Khả năng liên quan trong Kubernetes | Việc vẫn cần thiết kế/vận hành |
| --- | --- | --- |
| Tự phục hồi workload | Deployment và ReplicaSet tái tạo Pod để tiến tới số bản sao mong muốn | Khả năng xử lý lỗi của ứng dụng, health probe, phân bổ tài nguyên và sức chứa node |
| Triển khai và quay lui | Deployment hỗ trợ rolling update và theo dõi rollout | Kiểm thử, chiến lược phát hành, tương thích schema dữ liệu, quy trình rollback |
| Truy cập dịch vụ | Service và DNS nội bộ cung cấp địa chỉ ổn định cho nhóm Pod | Ingress/Gateway, TLS, cân bằng tải ngoài, NetworkPolicy và CNI tương thích |
| Tăng giảm số bản sao | Horizontal Pod Autoscaler (HPA) thay đổi số replica theo metric | Nguồn metric, cấu hình requests, khả năng mở rộng ứng dụng và sức chứa node |
| Phân phối workload | Scheduler xét requests, ràng buộc và tài nguyên khả dụng | Chọn cỡ node, node pool, affinity, topology spread, giới hạn và dự phòng |
| Trạng thái bền vững | PersistentVolumeClaim và StorageClass trừu tượng hóa yêu cầu lưu trữ | Chất lượng storage backend, backup/restore, hiệu năng và phục hồi dữ liệu |
| Kiểm soát quyền | RBAC giới hạn quyền đối với Kubernetes API | Danh tính workload, quản lý Secret, quyền cloud, chính sách bảo mật và kiểm toán |

Điểm mấu chốt: Kubernetes điều phối **cách chạy workload**; nó không thay cho thiết kế kiến trúc, kiểm thử ứng dụng, sao lưu dữ liệu, chính sách bảo mật hay quy trình ứng phó sự cố.

## 2. Những điều kiện cho thấy nên cân nhắc Kubernetes

Không có ngưỡng cố định như “từ 10 microservice trở lên thì phải dùng Kubernetes”. Quy mô và số dịch vụ chỉ là tín hiệu; **độ phức tạp vận hành, yêu cầu chất lượng dịch vụ và năng lực đội ngũ** mới quyết định.

| Tín hiệu thực tế | Vì sao Kubernetes có thể hữu ích | Điều kiện cần xác nhận |
| --- | --- | --- |
| Có nhiều dịch vụ cần phát hành độc lập | Chuẩn hóa Deployment, Service, quy trình cập nhật và cấu hình | CI/CD, registry, chuẩn image và quy tắc cấu hình đã rõ ràng |
| Tải biến động và cần nhiều replica | HPA có thể điều chỉnh replica; autoscaler của node có thể bổ sung sức chứa khi được cấu hình | Workload chịu được scale-out, metric đáng tin cậy, thời gian khởi động đáp ứng được yêu cầu |
| Đòi hỏi khôi phục khi một Pod/node lỗi | Controller thay thế Pod và scheduler đặt Pod ở vị trí có tài nguyên | Có replica dự phòng, tài nguyên khả dụng, phân tán lỗi và kiểm thử tình huống mất node |
| Nhiều đội cùng dùng một nền tảng | Namespace, quota, RBAC và chính sách giúp chuẩn hóa cách triển khai | Có quy định phân quyền, giới hạn tài nguyên, chủ sở hữu và cách chia chi phí |
| Nhiều môi trường cần quy trình nhất quán | Manifest, Helm hoặc GitOps có thể tái sử dụng cấu hình và kiểm soát thay đổi | Sự khác biệt môi trường được quản lý rõ, không sao chép cụm máy không cần thiết |
| Cần kiểm soát sâu về network, scheduling, runtime | Cho phép cấu hình Service, ingress, policy, node pool và scheduling | Có người hiểu CNI, DNS, TLS, storage driver và cập nhật cluster |
| Workload hỗn hợp: API, worker, job định kỳ | Deployment, Job và CronJob cung cấp các mô hình điều phối khác nhau | Đã làm rõ idempotency, hàng đợi, tài nguyên và quy tắc retry |

### 2.1. Ba điều kiện “vào cửa”

Một phương án Kubernetes nên thỏa **cả ba** câu hỏi:

1. **Có vấn đề cụ thể cần giải quyết:** ví dụ số lần phát hành tăng, khó chia tải, khôi phục chậm, cấu hình không đồng nhất hoặc cần kiểm soát tài nguyên trên nhiều đội. Đừng chọn Kubernetes chỉ vì đây là công nghệ phổ biến.
2. **Có năng lực quản trị lâu dài:** phải xác định ai phụ trách cluster, quyền truy cập, cập nhật phiên bản, backup, giám sát, ứng phó sự cố và chi phí. Với dịch vụ managed Kubernetes, nhà cung cấp quản lý một phần control plane; trách nhiệm với workload, quyền, node và nhiều thành phần đi kèm vẫn thuộc về người sử dụng.
3. **Lợi ích lớn hơn tổng chi phí và rủi ro:** phải so với phương án thực tế khác có thể đáp ứng cùng SLO, không chỉ so chi phí CPU/RAM trên hóa đơn.

### 2.2. Điều kiện sẵn sàng trước khi đưa workload quan trọng lên cluster

- **Ứng dụng phù hợp với container:** image tái lập được, không phụ thuộc file tạm trên máy chủ; cấu hình và Secret tách khỏi image; tín hiệu dừng và khởi động được xử lý đúng.
- **Khả năng phục vụ liên tục:** có `readinessProbe` phù hợp, nhiều replica khi cần, rollout có kiểm soát; đặt `PodDisruptionBudget` và phân tán Pod hợp lý. PDB có thể giới hạn gián đoạn tự nguyện, nhưng không chống được mọi lỗi bất ngờ.
- **Sức chứa và khả năng scheduling:** Pod có CPU/memory `requests`; node có tài nguyên thực sự còn trống; dự phòng đủ cho thời gian nâng cấp, node hỏng và đợt tải cao.
- **Mạng và lưu trữ rõ ràng:** hiểu đường đi của request từ bên ngoài tới Service/Pod; có phương án DNS, TLS, load balancer, kiểm soát truy cập mạng; dữ liệu quan trọng có backup và đã thử restore.
- **Bảo mật và quan sát:** RBAC theo quyền tối thiểu, danh tính workload, quản lý Secret, cập nhật image, log/metric/trace cần thiết và cảnh báo có người xử lý.
- **Quy trình phát hành an toàn:** kiểm tra manifest, quét image, kiểm thử staging, GitOps hoặc CI/CD, chiến lược rollback và diễn tập sự cố.

Khi một vài mục còn thiếu, có thể thử Kubernetes cho workload ít rủi ro để học cách vận hành, nhưng chưa nên coi việc chạy được một Pod là bằng chứng đã sẵn sàng cho production.

## 3. Khi nào một giải pháp đơn giản hơn phù hợp?

Kubernetes không phải mặc định tốt nhất cho mọi sản phẩm. Nhiều ứng dụng chỉ cần một dịch vụ web, một worker và cơ sở dữ liệu được quản lý có thể đáp ứng đủ yêu cầu bằng PaaS, serverless container hoặc dịch vụ container managed ở mức ứng dụng.

| Bối cảnh | Phương án thường đáng đánh giá trước | Lý do |
| --- | --- | --- |
| MVP, một vài dịch vụ, nhu cầu phát hành đơn giản | PaaS hoặc nền tảng chạy container managed | Giảm khối lượng vận hành cluster và networking |
| Ứng dụng chạy ổn định trên ít máy, ít thay đổi | Máy ảo/managed container; Docker Compose có thể hữu ích cho môi trường nhỏ hoặc phát triển | Dễ quan sát, ít lớp trừu tượng; phải tự đánh giá HA và khôi phục |
| Công việc kích hoạt theo sự kiện, chạy ngắn hạn | Serverless functions/jobs hoặc managed batch | Tránh giữ worker chạy liên tục nếu nền tảng hỗ trợ mô hình phù hợp |
| Chủ yếu cần cơ sở dữ liệu hoặc message broker | Dịch vụ dữ liệu managed | Giảm gánh nặng vận hành stateful workload và backup |
| Chưa có người trực vận hành hoặc năng lực bảo mật cluster | PaaS/managed application platform | Nhiều trách nhiệm nền tảng được nhà cung cấp đảm nhiệm hơn |

Các lựa chọn không loại trừ nhau: hệ thống có thể chạy API và worker trên Kubernetes nhưng dùng cơ sở dữ liệu, object storage hoặc message broker managed. Ngược lại, một tổ chức có ít dịch vụ vẫn có lý do chính đáng dùng Kubernetes nếu bắt buộc phải đáp ứng các ràng buộc về triển khai, kiểm soát hạ tầng hoặc chuẩn vận hành và có đội ngũ tương xứng.

## 4. Tổng chi phí sở hữu Kubernetes gồm những gì?

Chi phí Kubernetes không chỉ là “giá các máy worker”. Để so sánh công bằng, sử dụng **TCO theo cùng thời gian**, cùng mức độ sẵn sàng và cùng mức tải.

| Nhóm chi phí | Những khoản thường phát sinh | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Compute** | Node luôn chạy, node dự phòng, phần CPU/RAM dành cho hệ thống, node pool riêng, GPU nếu cần | Có trả tiền cho capacity nhàn rỗi? Có nhiều replica/node để chịu lỗi? |
| **Control plane/quản lý cluster** | Phí cluster managed (tùy nhà cung cấp), hoặc chi phí tự vận hành control plane, etcd, nâng cấp | Gói dịch vụ đã bao gồm thành phần nào? Ai chịu trách nhiệm cập nhật? |
| **Mạng** | Load balancer, địa chỉ IP, NAT gateway, egress internet, lưu lượng giữa vùng khả dụng, DNS/TLS | Luồng dữ liệu lớn nhất chạy qua đâu? Có phí theo lưu lượng không? |
| **Lưu trữ** | Volume, IOPS/throughput, snapshot, backup, sao chép và restore | Dữ liệu tăng bao nhiêu mỗi tháng? Thời gian lưu backup là bao lâu? |
| **Quan sát hệ thống** | Thu thập và lưu log, metric, trace, dashboard, cảnh báo | Chi phí tăng thế nào khi số Pod và lưu lượng log tăng? |
| **An ninh và tuân thủ** | Image scanning, Secret manager, policy, audit log, vá lỗi, kiểm toán | Thành phần nào cần mua thêm công cụ hoặc công sức con người? |
| **Nhân lực vận hành** | Thiết kế nền tảng, trực sự cố, nâng cấp cluster và add-on, FinOps, phục hồi sau thảm họa | Mỗi tháng cần bao nhiêu giờ của kỹ sư và người trực? |
| **Môi trường và dự phòng** | Staging, test, disaster recovery, buffer cho rolling update và lỗi node/zone | Có đang nhân bản chi phí cho quá nhiều cluster/môi trường không? |

### 4.1. Tài nguyên khai báo không đồng nhất với tài nguyên đang dùng

Khi scheduler sắp Pod lên node, `requests` là tín hiệu quan trọng để quyết định Pod có đủ chỗ hay không. `limits` giới hạn mức tài nguyên Pod được phép tiêu thụ theo cơ chế của runtime; chúng **không** thay thế việc khai báo `requests` và không bảo đảm ứng dụng có hiệu năng tốt. Giới hạn CPU quá thấp có thể dẫn tới throttling, còn vượt giới hạn memory có thể khiến tiến trình bị OOMKilled.

Ví dụ một container có thể khai báo:

```yaml
resources:
  requests:
    cpu: "250m"      # 0,25 vCPU được dùng khi scheduling
    memory: "256Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
```

Với hai replica giống nhau, tổng `requests` riêng của hai container là **0,5 vCPU và 512 MiB**, còn tổng `limits` tương ứng là **2 vCPU và 1 GiB**. Đây không phải số tiền trả trực tiếp cho mỗi Pod trên một cluster dùng máy ảo cố định: hóa đơn compute thường gắn với node thực tế đang được cấp phát, kể cả khi Pod sử dụng rất ít. Mô hình thanh toán theo Pod/serverless container có quy tắc khác và cần đọc biểu phí riêng.

Các thành phần hệ thống như kubelet, CNI, DNS, proxy, agent quan sát và DaemonSet cũng tiêu thụ tài nguyên. Vì vậy, không nên lấy tổng CPU/RAM danh nghĩa của máy rồi coi toàn bộ là sức chứa ứng dụng.

### 4.2. Autoscaling tối ưu sức chứa, nhưng không xóa chi phí nền

- **HPA** điều chỉnh số Pod replica dựa trên metric và chính sách cấu hình; trong trường hợp thông thường, HPA không tự đưa Deployment về 0 replica chỉ vì tải bằng 0.
- **Cluster Autoscaler** hoặc công cụ autoscaling node tương đương bổ sung/giảm node khi Pod cần chỗ hoặc node có thể thu gọn, tùy cấu hình, loại node và ràng buộc scheduling. HPA tăng replica mà cluster hết chỗ có thể để Pod ở trạng thái `Pending`.
- **Vertical Pod Autoscaler (VPA)** có thể đề xuất hoặc điều chỉnh `requests` theo cấu hình; việc thay đổi request cần đánh giá tác động đến lịch đặt Pod và tính sẵn sàng. Khi kết hợp với HPA, tránh cấu hình xung đột trên cùng metric tài nguyên.

Chi phí vẫn có mức nền: node tối thiểu, bản sao dự phòng, dịch vụ mạng, lưu trữ, giám sát và đội ngũ hỗ trợ. Quy trình scale-down có thể bị hạn chế bởi `PodDisruptionBudget`, topology constraints, workload khó di chuyển hoặc volume gắn node/vùng.

## 5. Ví dụ tính sức chứa và chi phí

Xét một hệ thống thương mại điện tử có nhiều API và worker. Tại giờ bình thường, tổng yêu cầu scheduling của các Pod ứng dụng là **8 vCPU** và **24 GiB RAM**. Giả sử dùng một loại node có 4 vCPU/16 GiB danh nghĩa; sau khi trừ tài nguyên hệ thống, **allocatable** của mỗi node chỉ còn khoảng **3,5 vCPU/14 GiB**. Đội vận hành muốn giữ khoảng **20% allocatable làm khoảng đệm** để tránh nhồi đầy node và phục vụ các đợt thay đổi ngắn hạn.

> Tất cả thông số node, đơn giá và giờ công sau đây là **giả định để minh họa cách tính**, không phải cấu hình chuẩn hoặc báo giá của một nhà cung cấp.

Sức chứa dùng cho `requests` theo mục tiêu 80%:

```text
CPU/node    = 3,5 vCPU × 80% = 2,8 vCPU
RAM/node    = 14 GiB × 80%   = 11,2 GiB
Node theo CPU = ceil(8 / 2,8)  = 3 node
Node theo RAM = ceil(24 / 11,2) = 3 node
=> Cần ít nhất 3 node cho tải thường theo phép tính tổng quát.
```

Tuy nhiên, nếu **một node bị mất**, hai node còn lại chỉ cung cấp 5,6 vCPU trong mức đệm 80%, không đủ cho 8 vCPU `requests`. Để duy trì cùng mức dự phòng sau lỗi một node theo mô hình đơn giản này, phải có ít nhất **4 node**, vì ba node còn lại cung cấp 8,4 vCPU và 33,6 GiB trong mức đệm. Đây mới là kiểm tra tổng dung lượng: thực tế còn phải xét kích thước từng Pod, số lượng node theo zone, cách chia node pool, affinity, topology spread và khả năng volume gắn vào node mới.

Giả định cụm vận hành với bốn worker node và các chi phí tháng sau:

| Hạng mục | Phép tính giả định | USD/tháng |
| --- | ---: | ---: |
| 4 worker node | `4 × 0,12 USD/giờ × 730 giờ` | 350,40 |
| Phí quản lý cluster | `0,10 USD/giờ × 730 giờ` | 73,00 |
| 2 load balancer | `2 × 20 USD/tháng` | 40,00 |
| Lưu trữ và backup | Giả định | 35,00 |
| Log/metric/trace | Giả định | 40,00 |
| Lưu lượng mạng/NAT | Giả định | 20,00 |
| Giờ công vận hành | `20 giờ × 30 USD/giờ` | 600,00 |
| **Tổng TCO minh họa** | **Tổng các dòng trên** | **1.158,40** |

Nếu chỉ cộng worker node, ta sẽ nhìn thấy **350,40 USD/tháng**; nhưng tổng giả định đã lên tới **1.158,40 USD/tháng**, hơn ba lần vì các khoản nền tảng và nhân lực. Các mục giá trên chỉ để thấy cấu trúc chi phí, **chưa bao gồm** database managed, môi trường staging, phí mạng thực tế theo GB, nhân lực ứng trực ngoài giờ, cam kết mua dài hạn, thuế hay khả năng tiết kiệm từ workload đặc thù.

Để so sánh với PaaS hoặc nền tảng container managed, hãy tính lại cùng số request, mức tải cao điểm, yêu cầu chịu lỗi, backup, SLO và công sức vận hành. Đơn giá compute thấp hơn không đồng nghĩa TCO thấp hơn.

## 6. Các khoản “ẩn” thường làm dự toán sai lệch

### 6.1. Kiến trúc sẵn sàng cao cần tài nguyên dư

Replica đặt trên cùng một node vẫn có thể cùng mất khi node lỗi. Khi cần chịu lỗi node hoặc zone, có thể sử dụng `topologySpreadConstraints`, node/pod affinity và phân bố nhiều zone; đồng thời phải dự trù tài nguyên để tiếp nhận Pod còn sống hoặc Pod được thay thế. `PodDisruptionBudget` giúp hạn chế một số gián đoạn có chủ đích khi drain/nâng cấp, nhưng nếu cấu hình quá chặt và thiếu sức chứa, việc bảo trì có thể bị kẹt. Phải diễn tập mất node, rollout và restore để xác nhận mục tiêu RTO/RPO.

### 6.2. Chi phí network có thể lớn hơn dự kiến

Service nội bộ không có nghĩa mọi kết nối đều miễn phí. Load balancer bên ngoài, NAT gateway, lưu lượng cross-zone và egress ra internet có thể tính phí riêng. Với hệ thống truyền nhiều dữ liệu giữa microservice hoặc log được xuất ra nền tảng bên ngoài, cần vẽ đường đi thực tế của dữ liệu và đối chiếu hóa đơn mạng.

### 6.3. Stateful workload làm tăng trách nhiệm

PersistentVolumeClaim chỉ mô tả nhu cầu volume; không tự tạo chiến lược backup, khôi phục, đảm bảo nhất quán giao dịch hoặc giải quyết lỗi cấp storage backend. Cơ sở dữ liệu chạy trong cluster có thể cần operator, công cụ backup, kiểm thử restore, theo dõi dung lượng và xử lý lỗi theo zone. Nên so sánh chi phí và rủi ro với database managed, đặc biệt khi đội chưa có kinh nghiệm vận hành stateful workload.

### 6.4. Cluster có “thuế phức tạp” về con người

Phải duy trì phiên bản Kubernetes và các add-on tương thích, cấu hình ingress, DNS, CNI, CSI, RBAC, chứng chỉ, image registry, Secret, quan sát hệ thống và chính sách triển khai. Mỗi thành phần thêm đường lỗi và nhu cầu đào tạo. Chi phí phát sinh cả khi lưu lượng ứng dụng không đổi.

## 7. Cách đo và tối ưu chi phí sau khi triển khai

Một chu trình FinOps thực tế nên đi từ số liệu đến thay đổi có thể kiểm chứng:

1. **Gắn chủ sở hữu:** thống nhất `namespace`, label của ứng dụng/đội/môi trường; kết hợp dữ liệu hóa đơn cloud và phân bổ chi phí shared cluster.
2. **Đo sử dụng:** xem CPU, memory thực tế theo thời gian, số Pod, mức `requests`/`limits`, sự kiện OOMKilled/throttling, node nhàn rỗi và phí mạng/lưu trữ. Đừng quyết định từ một ảnh chụp tải tại một thời điểm.
3. **Right-size requests:** điều chỉnh dần theo percentile tải, biến động cao điểm và SLO; đo lại sau triển khai. Requests quá cao gây khó scheduling và lãng phí node; quá thấp có thể dẫn đến tranh chấp tài nguyên, chất lượng dịch vụ giảm.
4. **Giảm tài nguyên không cần thiết:** tắt môi trường thử nghiệm khi phù hợp; đặt chính sách retention log; tối ưu traffic; dọn volume/load balancer không còn dùng; dùng node pool thích hợp và autoscaling có giới hạn.
5. **Xác thực khả năng phục hồi:** trước khi cắt node/buffer, kiểm tra rolling update, Pod `Pending`, node drain, lỗi một node/zone và thời gian khởi động khi scale-out.
6. **Theo dõi ngân sách theo chu kỳ:** đặt cảnh báo chi phí và mục tiêu chi phí trên mỗi giao dịch/request hoặc mỗi dịch vụ; đánh giá cùng SLO và tỉ lệ sự cố.

Một số lệnh **chỉ đọc** giúp kiểm tra nhanh trên cluster có quyền phù hợp:

```bash
kubectl get pods -A -o wide        # Pod đang ở node nào, có Pending hay không
kubectl describe nodes             # Allocatable và tổng requests/limits trên node
kubectl top nodes                  # CPU/RAM đo được, cần Metrics Server hoặc nguồn metric phù hợp
kubectl top pods -A                # Mức dùng hiện tại của Pod; không thay báo cáo lịch sử
kubectl get hpa -A                 # Mục tiêu và trạng thái autoscaling của workload
```

Lệnh `kubectl top` cho một lát cắt đo lường, không cung cấp chi phí tiền tệ, mức sử dụng dài hạn hay phí mạng. Cần kết hợp hệ thống metric lịch sử và dữ liệu billing thực tế.

## 8. Tình huống ra quyết định

**Tình huống A — Nên thử Kubernetes có kiểm soát.** Một sản phẩm có nhiều API, worker và job được các nhóm triển khai độc lập; lưu lượng đỉnh biến động, mục tiêu khôi phục được xác định rõ và đã có nhóm chịu trách nhiệm CI/CD, RBAC, giám sát, nâng cấp. Managed Kubernetes là ứng viên phù hợp. Bước tiếp theo là thử nghiệm với một workload có thể hoàn tác, đo chi phí theo tháng và kiểm tra thực tế khi mất Pod/node trước khi mở rộng.

**Tình huống B — Chưa có lý do đủ mạnh.** Một ứng dụng quản trị nội bộ gồm một web service và database managed, vài lần phát hành mỗi tháng, tải ổn định, một kỹ sư kiêm vận hành. PaaS hoặc managed container service có thể đáp ứng nhu cầu với ít công việc nền tảng hơn. Đội ngũ chỉ nên chuyển sang Kubernetes khi xuất hiện yêu cầu thực tế mà phương án hiện tại khó đáp ứng hoặc TCO cho thấy lợi ích rõ ràng.

**Tình huống C — Nằm giữa hai lựa chọn.** Một hệ thống đã có vài service, nhưng tổ chức chưa đủ năng lực vận hành cluster 24/7. Có thể ưu tiên managed application platform, chuẩn hóa image/CI/CD, quan sát và phân chia dịch vụ trước; sau đó đánh giá Kubernetes khi chi phí hoặc giới hạn kỹ thuật trở thành trở ngại có thể đo được.

### Bảng kiểm quyết định trước khi áp dụng

| Câu hỏi cần trả lời | Minh chứng mong đợi |
| --- | --- |
| Vấn đề vận hành hiện tại là gì? | Số liệu về deployment, incident, tải, khôi phục hoặc lỗi cấu hình |
| Yêu cầu chất lượng dịch vụ nào bắt buộc? | SLO, thời gian gián đoạn chấp nhận được, RTO/RPO và kịch bản sự cố |
| Ứng dụng có scale ngang và dừng/khởi động an toàn không? | Load test, readiness/liveness probe, hành vi retry/idempotency |
| Ai sở hữu cluster và hỗ trợ khi sự cố? | RACI, lịch trực, runbook, quy trình nâng cấp và kiểm thử restore |
| Đã mô hình hóa tải cao điểm và lỗi node chưa? | Tổng `requests`, allocatable, headroom, phân tán zone và thử nghiệm drain |
| Đã tính tất cả thành phần chi phí chưa? | TCO theo môi trường, compute, mạng, storage, observability và giờ công |
| Phương án thay thế có đáp ứng được không? | So sánh Kubernetes với PaaS/managed containers/VM theo cùng tiêu chí |

Nếu chưa trả lời được phần lớn câu hỏi bằng bằng chứng, nên làm một thử nghiệm nhỏ và đo đạc trước khi cam kết nền tảng cho toàn hệ thống.

## 9. Câu hỏi tự kiểm tra

1. Một Deployment có ba replica nhưng cả ba Pod nằm trên cùng node. Vì sao chưa thể kết luận hệ thống chịu được lỗi một node?
2. Vì sao tăng HPA từ hai lên mười replica không bảo đảm tất cả Pod sẽ chạy ngay?
3. Một node có 4 vCPU danh nghĩa, trong khi `allocatable` chỉ 3,5 vCPU. Khi ước tính sức chứa cho Pod nên dùng con số nào và vì sao?
4. Nếu hóa đơn compute là 300 USD/tháng, còn network, storage, observability và nhân lực là 700 USD/tháng, dựa riêng vào 300 USD có thể dẫn đến quyết định sai thế nào?
5. Khi nào database managed là lựa chọn ít rủi ro hơn so với tự chạy database trên StatefulSet?

**Gợi ý trả lời:** (1) Các replica có cùng điểm lỗi; cần phân tán và còn capacity để thay thế. (2) Pod có thể `Pending` nếu thiếu tài nguyên, gặp ràng buộc scheduling hoặc node autoscaling chưa kịp bổ sung sức chứa. (3) Dùng `allocatable`, sau đó trừ khoảng đệm theo mục tiêu vận hành. (4) Bỏ qua phần lớn TCO và dễ so sánh sai với phương án khác. (5) Khi đội chưa có năng lực backup/restore, nâng cấp và xử lý lỗi storage/database nhưng vẫn cần độ tin cậy cao.

Kubernetes đáng đầu tư khi **nhu cầu điều phối đủ rõ, tổ chức đủ năng lực vận hành, và TCO hợp lý so với lựa chọn thay thế**. Giá trị của nó đến từ khả năng duy trì trạng thái mong muốn ở quy mô phù hợp; chi phí cần được đánh giá từ toàn bộ vòng đời workload chứ không chỉ từ số lượng Pod chạy trên cluster.
