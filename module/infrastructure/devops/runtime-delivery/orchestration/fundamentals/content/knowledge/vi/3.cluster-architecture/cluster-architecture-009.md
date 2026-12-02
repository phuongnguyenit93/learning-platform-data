# Phân biệt cụm tự quản với dịch vụ điều phối được nhà cung cấp quản lý

Khi triển khai Kubernetes, tổ chức cần quyết định ai chịu trách nhiệm xây dựng và vận hành cluster. Với **cụm tự quản** (*self-managed cluster*), đội ngũ vận hành tự cài đặt, cấu hình và bảo trì phần lớn thành phần của control plane lẫn worker node. Với **dịch vụ điều phối được nhà cung cấp quản lý** (*managed Kubernetes service*), nhà cung cấp nền tảng đảm nhiệm một phần công việc vận hành cluster, thường là control plane; khách hàng vẫn cấu hình cluster, quản lý workload và chịu trách nhiệm cho nhiều quyết định về bảo mật, mạng, dữ liệu và độ sẵn sàng của ứng dụng.

Hai mô hình đều có thể chạy cùng một Kubernetes API và cùng các workload như Deployment, StatefulSet, Service hay Job. Khác biệt chính nằm ở ranh giới trách nhiệm, mức độ kiểm soát hạ tầng, công sức vận hành và cách tổ chức xử lý sự cố. Hiểu đúng ranh giới này giúp chọn kiến trúc phù hợp với năng lực đội ngũ và yêu cầu của hệ thống.

## Cụm tự quản là gì?

Trong mô hình tự quản, tổ chức tự chịu trách nhiệm triển khai và duy trì các thành phần cần thiết để cluster hoạt động. Tùy cách xây dựng, cluster có thể chạy trên máy chủ vật lý, máy ảo tại trung tâm dữ liệu, hạ tầng đám mây hoặc kết hợp nhiều môi trường.

Đội ngũ vận hành thường phải quản lý:

- **Control plane:** API server, scheduler, controller manager và datastore của cluster (thường là etcd trong Kubernetes tiêu chuẩn).
- **Tính sẵn sàng của control plane:** số node, phân bố lỗi, cân bằng tải cho API server, quorum của etcd và khả năng khôi phục khi thành phần gặp sự cố.
- **Worker node:** hệ điều hành, kubelet, container runtime, tài nguyên CPU/bộ nhớ, vá lỗi và thay thế node.
- **Mạng và lưu trữ:** CNI, CSI, DNS, ingress, load balancer, network policy và tích hợp volume.
- **Vòng đời cluster:** cài đặt, nâng cấp, xoay vòng chứng thư, sao lưu, khôi phục, giám sát và xử lý sự cố.

Tự quản đem lại quyền kiểm soát sâu đối với phiên bản, cấu hình, topology và cách tích hợp hạ tầng. Đổi lại, tổ chức cần có quy trình vận hành đáng tin cậy và nhân sự hiểu rõ các thành phần của Kubernetes. Việc cài được một cluster chạy thử chưa đồng nghĩa đã có một nền tảng production có thể chịu lỗi, nâng cấp an toàn và khôi phục được dữ liệu.

## Dịch vụ Kubernetes được quản lý là gì?

Với dịch vụ được quản lý, nhà cung cấp đám mây hoặc nền tảng cung cấp một dịch vụ tạo và vận hành cluster. Các ví dụ phổ biến gồm Amazon Elastic Kubernetes Service (EKS), Azure Kubernetes Service (AKS) và Google Kubernetes Engine (GKE). Mỗi dịch vụ có cách triển khai và phạm vi trách nhiệm riêng, vì vậy cần đọc tài liệu, giới hạn phiên bản, SLA và điều khoản hỗ trợ của dịch vụ đang chọn.

Thông thường, nhà cung cấp quản lý control plane: triển khai API server, scheduler, controller manager và datastore nền tảng; duy trì khả năng sẵn sàng của các thành phần này; thực hiện một phần công việc vá lỗi và nâng cấp control plane theo chính sách dịch vụ. Khách hàng tạo cluster qua giao diện hoặc API của nhà cung cấp rồi kết nối bằng công cụ Kubernetes như `kubectl`.

Phần worker node có thể được cung cấp dưới dạng node pool hoặc node group do khách hàng cấu hình. Khách hàng thường chọn loại máy, số lượng, vùng sẵn sàng, cấu hình autoscaling và chính sách nâng cấp. Một số dịch vụ có chế độ quản lý node sâu hơn hoặc cung cấp cách chạy workload mà khách hàng không trực tiếp quản lý máy chủ. Các chế độ đó giảm thêm công việc hạ tầng nhưng có thể áp đặt giới hạn về cấu hình, loại workload hoặc khả năng truy cập node.

Do đó, từ “managed” không có nghĩa nhà cung cấp vận hành toàn bộ ứng dụng. Nhà cung cấp có thể chịu trách nhiệm cho control plane nhưng khách hàng vẫn cần quản lý cấu hình Kubernetes, quyền truy cập, node pool, image, Secret, network policy, dữ liệu ứng dụng, khả năng phục hồi và cách ứng dụng xử lý lỗi.

## Ranh giới trách nhiệm theo từng lớp

Có thể chia kiến trúc thành các lớp để xác định công việc thuộc về ai. Bảng sau mô tả mô hình thường gặp; chi tiết có thể khác nhau giữa nhà cung cấp, gói dịch vụ và chế độ quản lý node.

| Lớp | Cụm tự quản | Dịch vụ Kubernetes được quản lý |
|---|---|---|
| Hạ tầng nền | Tổ chức cấp máy chủ, mạng, lưu trữ và vùng lỗi. | Nhà cung cấp cung cấp hạ tầng dịch vụ; khách hàng chọn cấu hình và phạm vi triển khai được hỗ trợ. |
| Control plane | Tổ chức triển khai, bảo vệ, giám sát, sao lưu và nâng cấp các thành phần. | Nhà cung cấp thường vận hành control plane theo chính sách dịch vụ. |
| Datastore cluster | Tổ chức vận hành etcd hoặc datastore tương ứng, gồm quorum, backup và restore. | Nhà cung cấp thường quản lý datastore nội bộ của control plane; khách hàng cần xác minh phạm vi backup, restore và trách nhiệm với dữ liệu ứng dụng. |
| Worker node | Tổ chức cài đặt, vá lỗi, mở rộng và thay thế node. | Khách hàng thường quản lý node pool; nhà cung cấp có thể cung cấp cơ chế cấp phát, vá lỗi hoặc chế độ node được quản lý sâu hơn. |
| Mạng và lưu trữ cho workload | Tổ chức chọn và vận hành CNI, CSI, DNS, ingress, load balancer và chính sách mạng. | Nhà cung cấp có thể cung cấp tích hợp hoặc add-on được quản lý; khách hàng vẫn cấu hình kết nối, quyền, dung lượng, chính sách và tính sẵn sàng của ứng dụng. |
| Workload và dữ liệu ứng dụng | Tổ chức triển khai và vận hành. | Khách hàng triển khai và vận hành; dịch vụ Kubernetes không tự bảo đảm ứng dụng đúng hoặc dữ liệu nghiệp vụ có thể khôi phục. |
| Danh tính và quyền truy cập | Tổ chức thiết kế authentication, RBAC, chứng thư và audit. | Nhà cung cấp có thể tích hợp IAM hoặc hệ thống danh tính; khách hàng vẫn thiết kế quyền cluster, namespace và service account. |

Ranh giới này thường được gọi là **mô hình trách nhiệm chia sẻ** (*shared responsibility model*). Nhà cung cấp chịu trách nhiệm cho phần dịch vụ mà họ cung cấp; khách hàng chịu trách nhiệm cho cấu hình, workload và dữ liệu nằm trong phạm vi của mình. Không nên suy luận rằng một thành phần được nhà cung cấp quản lý thì mọi rủi ro liên quan đến thành phần đó đều đã được chuyển giao.

```mermaid
flowchart TB
    subgraph SELF[Cluster tự quản]
      S1[Đội ngũ vận hành] --> S2[Hạ tầng và control plane]
      S1 --> S3[Worker node và add-on]
      S1 --> S4[Workload và dữ liệu]
    end
    subgraph MANAGED[Dịch vụ Kubernetes được quản lý]
      P1[Nhà cung cấp] --> P2[Control plane và hạ tầng dịch vụ]
      C1[Đội ngũ khách hàng] --> C2[Node pool và cấu hình cluster]
      C1 --> C3[Workload, quyền và dữ liệu]
      C1 --> C4[Mạng, lưu trữ và add-on theo ranh giới dịch vụ]
    end
```

## Khác biệt trong vận hành hằng ngày

### Cài đặt và tạo cluster

Với cụm tự quản, đội ngũ phải chọn cách bootstrap control plane, thiết kế endpoint API, triển khai chứng thư, thiết lập datastore, kết nối mạng giữa node và cài các add-on cần thiết. Những lựa chọn ban đầu ảnh hưởng trực tiếp đến việc mở rộng và khôi phục sau này.

Với dịch vụ được quản lý, nhà cung cấp thường tạo control plane qua API hoặc giao diện. Khách hàng vẫn cần chọn vùng, mạng, phiên bản Kubernetes, danh tính truy cập, node pool, dải địa chỉ Pod/Service và các add-on. Quá trình tạo cluster đơn giản hơn, nhưng cấu hình sai về CIDR, IAM hoặc kết nối mạng vẫn có thể làm workload không hoạt động.

### Tính sẵn sàng cao và khả năng chịu lỗi

Trong cụm tự quản, tổ chức phải tự thiết kế control plane có khả năng chịu lỗi. Ví dụ, etcd cần quorum để chấp nhận ghi; triển khai nhiều thành viên phải phân bố hợp lý qua các miền lỗi. API server cần endpoint ổn định và cân bằng tải. Nếu control plane hoặc datastore không có quorum, cluster có thể mất khả năng xử lý thay đổi dù các container hiện tại vẫn tiếp tục chạy trên node.

Ở dịch vụ được quản lý, nhà cung cấp thường chịu trách nhiệm về tính sẵn sàng của control plane theo kiến trúc và SLA của dịch vụ. Điều này giảm gánh nặng vận hành control plane, nhưng không tự làm ứng dụng có tính sẵn sàng cao. Khách hàng vẫn phải phân bố worker node qua các vùng, cấu hình nhiều replica, readiness probe, disruption budget, autoscaling và thiết kế ứng dụng chịu được lỗi node hoặc vùng.

Một cluster có control plane sẵn sàng nhưng chỉ có một worker node vẫn có thể ngừng phục vụ khi node đó hỏng. Tương tự, nhiều replica cùng nằm trên một vùng lỗi không tạo ra khả năng phục hồi trước sự cố của toàn vùng.

### Nâng cấp và vá lỗi

Với cụm tự quản, đội ngũ quyết định lịch nâng cấp và chịu trách nhiệm phối hợp phiên bản control plane, kubelet, container runtime, CNI, CSI và add-on. Cần đọc hướng dẫn tương thích, kiểm tra API đã bị loại bỏ, thử nghiệm trên môi trường staging, nâng cấp theo thứ tự được hỗ trợ và chuẩn bị phương án rollback hoặc khôi phục.

Với dịch vụ được quản lý, nhà cung cấp duy trì các phiên bản control plane được hỗ trợ và quy trình nâng cấp tương ứng. Khách hàng vẫn phải chọn thời điểm nâng cấp, cập nhật node pool và kiểm tra add-on, API, ứng dụng. Một số dịch vụ có thời hạn hỗ trợ hoặc tự động nâng cấp theo chính sách; bỏ qua thời hạn có thể khiến cluster bị nâng cấp ngoài cửa sổ dự kiến hoặc không còn được hỗ trợ.

### Sao lưu và khôi phục

Trong cụm tự quản, tổ chức phải lập lịch sao lưu etcd, bảo vệ bản sao lưu, kiểm tra khả năng restore và ghi lại quy trình phục hồi control plane. Sao lưu cần nhất quán và được lưu ở nơi có thể truy cập khi hạ tầng cluster gặp sự cố.

Trong dịch vụ được quản lý, nhà cung cấp thường quản lý datastore của control plane, nhưng phạm vi backup/restore, thời gian lưu giữ và cách khách hàng yêu cầu khôi phục phụ thuộc vào dịch vụ. Dù control plane có thể được bảo vệ, khách hàng vẫn phải sao lưu dữ liệu ứng dụng như volume, cơ sở dữ liệu, object storage, cấu hình và Secret theo yêu cầu khôi phục của hệ thống. Một bản sao lưu chưa từng được thử phục hồi chưa chứng minh được mục tiêu RPO và RTO.

### Giám sát và xử lý sự cố

Đội ngũ tự quản có thể truy cập sâu hơn vào log và tiến trình control plane, nhưng cũng phải tự thu thập, lưu trữ và cảnh báo cho chúng. Với dịch vụ được quản lý, một phần log và metric control plane có thể được cung cấp qua dịch vụ giám sát của nhà cung cấp; mức độ chi tiết và thời gian lưu trữ tùy sản phẩm.

Trong cả hai mô hình, khách hàng cần giám sát trạng thái node, Pod, scheduling, tài nguyên, DNS, mạng, volume, lỗi ứng dụng và độ trễ dịch vụ. Khi xảy ra sự cố, phải xác định nó nằm ở control plane, worker node, add-on, hạ tầng bên dưới hay chính workload. Với dịch vụ được quản lý, thông tin trạng thái dịch vụ và kênh hỗ trợ của nhà cung cấp trở thành một phần của quy trình chẩn đoán.

## Bảng so sánh các yếu tố quyết định

| Tiêu chí | Cụm tự quản | Dịch vụ được quản lý |
|---|---|---|
| Quyền kiểm soát | Cao; có thể tùy chỉnh sâu topology và thành phần control plane. | Tập trung vào cấu hình được dịch vụ hỗ trợ; control plane có giới hạn truy cập và tùy chỉnh. |
| Công sức vận hành | Cao; cần đội ngũ duy trì control plane và toàn bộ vòng đời cluster. | Thấp hơn ở phần control plane; vẫn cần vận hành workload, node và tích hợp. |
| Thời gian triển khai | Phụ thuộc quy trình tự động hóa và năng lực đội ngũ. | Thường nhanh hơn nhờ API và quy trình tạo cluster có sẵn. |
| Nâng cấp | Chủ động hơn nhưng phải tự kiểm tra tương thích và thực hiện đầy đủ. | Nhà cung cấp duy trì nền tảng phiên bản; khách hàng vẫn lập kế hoạch và nâng cấp phần thuộc trách nhiệm của mình. |
| Tính sẵn sàng control plane | Tổ chức tự thiết kế, kiểm thử và vận hành. | Thường được cung cấp theo kiến trúc và SLA của dịch vụ. |
| Chi phí | Hạ tầng cộng với nhân sự, công cụ, trực vận hành và chi phí sự cố. | Phí dịch vụ và hạ tầng node cộng với chi phí workload, hỗ trợ, mạng, lưu trữ và vận hành phía khách hàng. |
| Tùy biến và môi trường đặc thù | Phù hợp khi cần kiểm soát sâu hoặc chạy trong môi trường hạn chế. | Phụ thuộc tính năng, chính sách và khu vực mà nhà cung cấp hỗ trợ. |
| Phụ thuộc nhà cung cấp | Có thể giảm phụ thuộc dịch vụ điều phối, nhưng vẫn phụ thuộc hạ tầng và bản phân phối đã chọn. | Có thể phụ thuộc IAM, load balancer, storage, network và API riêng của nhà cung cấp. |

Không có mô hình nào luôn rẻ hơn. Tự quản có thể giảm phí dịch vụ nhưng làm tăng chi phí nhân sự, trực sự cố và công việc bảo trì. Dịch vụ được quản lý có phí nền tảng nhưng có thể giảm thời gian dành cho control plane. So sánh nên dựa trên tổng chi phí sở hữu (*Total Cost of Ownership – TCO*) trong một khoảng thời gian đủ dài, bao gồm cả chi phí gián đoạn và năng lực đội ngũ.

## Các mức quản lý node trong dịch vụ được quản lý

Không phải mọi dịch vụ managed Kubernetes đều quản lý worker node ở cùng mức. Có thể gặp ba cách tiếp cận:

1. **Node do khách hàng quản lý:** khách hàng tạo máy ảo hoặc máy chủ, cài thành phần node và tự duy trì vòng đời của chúng.
2. **Node pool được dịch vụ hỗ trợ quản lý:** khách hàng khai báo loại máy, số lượng và chính sách; dịch vụ hỗ trợ tạo, thay thế hoặc nâng cấp node theo cấu hình.
3. **Chế độ workload không yêu cầu quản lý máy chủ trực tiếp:** nhà cung cấp cấp phát môi trường thực thi hoặc node theo nhu cầu. Khách hàng tập trung vào Pod và chính sách được hỗ trợ, nhưng có thể gặp giới hạn về loại workload, quyền truy cập node, tài nguyên hoặc cách scheduling.

Các tên gọi và tính năng cụ thể khác nhau theo nhà cung cấp. Khi đánh giá, cần xác minh ai vá hệ điều hành, ai thay node lỗi, ai xử lý capacity, cách tính phí tài nguyên và những tùy chỉnh nào không được hỗ trợ. Một lựa chọn quản lý node sâu hơn thường giảm thao tác hạ tầng nhưng làm giảm một phần quyền kiểm soát.

## Bảo mật trong mô hình trách nhiệm chia sẻ

Với cụm tự quản, tổ chức kiểm soát nhiều thành phần hơn và cũng phải tự bảo vệ nhiều bề mặt hơn: endpoint API, chứng thư, datastore, node, hệ điều hành, runtime, mạng và quyền truy cập. Cần giới hạn quyền quản trị, mã hóa dữ liệu nhạy cảm, kiểm soát network, cập nhật bản vá và lưu audit log.

Với dịch vụ được quản lý, nhà cung cấp bảo vệ hạ tầng và control plane trong phạm vi dịch vụ; khách hàng cấu hình danh tính, quyền Kubernetes, quyền cloud IAM, service account, Secret, image, network policy và dữ liệu. Tích hợp IAM có thể thuận tiện nhưng cần tránh cấp quyền quá rộng hoặc để credential tồn tại lâu hơn cần thiết.

Ở cả hai mô hình, các câu hỏi quan trọng vẫn là: ai có thể truy cập API server; workload dùng danh tính nào; Secret được mã hóa và luân chuyển ra sao; node và image được vá thế nào; lưu lượng giữa namespace có được giới hạn không; audit log được lưu bao lâu; và dữ liệu có thể khôi phục trong thời gian yêu cầu hay không.

## Khả năng di chuyển và phụ thuộc nền tảng

Kubernetes cung cấp API và mô hình workload tương đối nhất quán, nên Deployment, Service, ConfigMap và nhiều tài nguyên tiêu chuẩn có thể chuyển giữa các cluster. Tuy nhiên, khả năng di chuyển không đồng nghĩa mọi cấu hình đều hoạt động giống nhau ở mọi môi trường.

Các điểm thường tạo phụ thuộc nền tảng gồm:

- Cơ chế cấp quyền và tích hợp danh tính với IAM của nhà cung cấp.
- Load balancer, ingress controller, DNS và cách cấp địa chỉ IP.
- StorageClass, CSI driver, snapshot và chính sách lưu trữ.
- CNI, network policy, định tuyến và kết nối mạng riêng.
- Autoscaling node, chính sách scheduling và chế độ node không quản lý máy chủ.
- Logging, monitoring, secrets manager và dịch vụ dữ liệu bên ngoài cluster.

Nếu cần di chuyển, nên đóng gói workload bằng manifest hoặc Helm chart, quản lý cấu hình bằng GitOps, chuẩn hóa quy trình CI/CD và tách cấu hình phụ thuộc nền tảng thành lớp riêng. Cần thử nghiệm khôi phục dữ liệu và chuyển lưu lượng, vì dữ liệu có trạng thái thường khó di chuyển hơn manifest của workload.

## Chọn mô hình nào cho từng tình huống?

Cụm tự quản phù hợp khi tổ chức cần kiểm soát sâu control plane hoặc hạ tầng, phải chạy trong môi trường on-premises hoặc hạn chế kết nối, có yêu cầu tùy biến đặc thù, và có đội ngũ đủ năng lực vận hành liên tục. Mô hình này cũng phù hợp khi tổ chức đã có nền tảng tự động hóa, giám sát, backup và quy trình ứng phó sự cố trưởng thành.

Dịch vụ được quản lý thường phù hợp khi đội ngũ muốn tập trung vào sản phẩm và workload, cần tạo cluster nhanh, không muốn tự duy trì etcd và control plane, hoặc muốn sử dụng tích hợp sẵn với IAM, mạng, lưu trữ và dịch vụ cloud. Đây thường là lựa chọn thực tế cho đội ngũ nhỏ hoặc tổ chức đang chuẩn hóa nền tảng trên một nhà cung cấp.

Có thể dùng các câu hỏi sau để đưa ra quyết định:

1. Đội ngũ có người chịu trách nhiệm trực và xử lý control plane, datastore và nâng cấp Kubernetes không?
2. Có yêu cầu bắt buộc về vị trí dữ liệu, môi trường cô lập, phần cứng hoặc quyền kiểm soát control plane không?
3. Nhà cung cấp có hỗ trợ vùng triển khai, phiên bản, add-on, network và storage mà workload cần không?
4. Ai chịu trách nhiệm backup, restore và đáp ứng RPO/RTO cho cả cluster lẫn dữ liệu ứng dụng?
5. Tổng chi phí của hạ tầng, phí dịch vụ, nhân sự, công cụ, hỗ trợ và rủi ro gián đoạn là bao nhiêu?
6. Tổ chức cần mức độ di chuyển giữa các cloud hoặc giữa cloud và on-premises như thế nào?

Một số tổ chức sử dụng mô hình kết hợp: dịch vụ managed Kubernetes cho workload thông thường, cụm tự quản cho môi trường đặc thù hoặc tại biên. Mô hình kết hợp làm tăng số nền tảng cần chuẩn hóa và giám sát, nên cần thống nhất cách triển khai, chính sách bảo mật, logging và quy trình ứng phó sự cố.

## Ví dụ quy trình đánh giá trước khi đưa cluster vào production

Giả sử một nhóm phát triển muốn triển khai API phục vụ khách hàng với ba bản sao, autoscaling và yêu cầu khôi phục dữ liệu trong một khoảng thời gian xác định. Trước khi chọn mô hình, nhóm nên:

1. Xác định yêu cầu về tải, độ sẵn sàng, RPO/RTO, vùng triển khai và quy định dữ liệu.
2. Lập danh sách thành phần cần thiết: control plane, node pool, CNI, ingress, CSI, monitoring, logging, IAM và backup.
3. Đánh dấu rõ ai chịu trách nhiệm tạo, vá lỗi, nâng cấp, giám sát và khôi phục từng thành phần.
4. Ước tính TCO theo thời hạn vận hành, bao gồm nhân sự trực và chi phí dịch vụ.
5. Tạo môi trường thử nghiệm, triển khai workload và kiểm tra rollout, autoscaling, node failure, network failure và restore.
6. Ghi lại quy trình xử lý sự cố, ngưỡng cảnh báo, đầu mối hỗ trợ nhà cung cấp và điều kiện chuyển đổi dự phòng.

Sau khi tạo cluster, có thể kiểm tra kết nối và quan sát tài nguyên cơ bản bằng các lệnh Kubernetes:

```bash
# Kiểm tra API endpoint và thông tin cluster
kubectl cluster-info

# Xem node và trạng thái sẵn sàng
kubectl get nodes -o wide

# Xem workload trên mọi namespace
kubectl get pods -A

# Xem các lớp lưu trữ đã cấu hình
kubectl get storageclass

# Xem các sự kiện gần đây trong namespace hiện tại
kubectl get events --sort-by=.metadata.creationTimestamp
```

Các lệnh này giúp quan sát trạng thái Kubernetes, nhưng không thay thế việc kiểm tra hạ tầng và dịch vụ quản lý. Với cluster tự quản, cần kiểm tra thêm sức khỏe control plane, datastore, backup và endpoint cân bằng tải. Với cluster managed, cần xem trạng thái dịch vụ, node pool, chính sách nâng cấp và các cảnh báo do nhà cung cấp cung cấp.

## Ghi nhớ

Cụm tự quản trao quyền kiểm soát sâu nhưng yêu cầu tổ chức tự vận hành control plane, datastore, worker node và các tích hợp nền tảng. Dịch vụ Kubernetes được quản lý chuyển một phần công việc, thường là control plane, cho nhà cung cấp; khách hàng vẫn chịu trách nhiệm cho node theo chế độ đã chọn, cấu hình cluster, workload, bảo mật và dữ liệu ứng dụng.

Khi lựa chọn, hãy so sánh ranh giới trách nhiệm thực tế, mức độ kiểm soát, năng lực đội ngũ, tính sẵn sàng, khả năng khôi phục, TCO và mức phụ thuộc nền tảng. Một cluster chỉ phù hợp production khi có người chịu trách nhiệm rõ ràng cho từng lớp và các quy trình nâng cấp, giám sát, backup, restore đã được kiểm thử.
