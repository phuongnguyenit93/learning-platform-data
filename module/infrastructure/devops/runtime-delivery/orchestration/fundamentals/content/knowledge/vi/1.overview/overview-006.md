# Mối liên hệ giữa orchestration, containerization, deployment và quản lý hạ tầng

Trong một hệ thống hiện đại, đưa ứng dụng lên máy chủ chỉ là một phần của công việc vận hành. Đội ngũ cần đóng gói ứng dụng sao cho có thể chạy nhất quán, chuẩn bị môi trường có đủ tài nguyên, phát hành phiên bản mới an toàn và duy trì nhiều thành phần hoạt động cùng nhau. Bốn khái niệm **containerization**, **deployment**, **quản lý hạ tầng** và **orchestration** giải quyết những phần việc khác nhau nhưng liên kết chặt chẽ trong quy trình đó.

Có thể hình dung mối quan hệ này như sau: containerization tạo ra đơn vị phần mềm có thể triển khai; quản lý hạ tầng cung cấp môi trường để chạy đơn vị đó; deployment đưa phiên bản và cấu hình mong muốn vào môi trường; orchestration điều phối các workload trong lúc chúng chạy và liên tục đưa trạng thái thực tế về trạng thái mong muốn. Kubernetes là một nền tảng orchestration phổ biến, thường được dùng để điều phối workload dạng container trên cluster.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách cluster điều phối workload qua trạng thái mong muốn, scheduling, discovery, lưu trữ, rollout, tự phục hồi, autoscaling và phân quyền; đồng thời thực hành chẩn đoán sự cố. Bài tổng quan này đặt các năng lực đó trong mối quan hệ với cách đóng gói ứng dụng, phát hành phiên bản và quản lý nền tảng bên dưới.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mục đích và phạm vi của containerization, deployment, quản lý hạ tầng và orchestration.
- Mô tả cách bốn hoạt động kết nối thành một luồng từ mã nguồn đến vận hành trên cluster.
- Giải thích vai trò của image, container, cluster, workload, Deployment và Service trong một ví dụ Kubernetes.
- Xác định lớp có khả năng gây ra sự cố dựa trên biểu hiện ban đầu của ứng dụng.

## 1. Bốn khái niệm giải quyết bốn nhóm vấn đề

### Containerization: đóng gói ứng dụng để chạy nhất quán

**Containerization** là cách đóng gói ứng dụng cùng các thành phần cần thiết để chạy ứng dụng, chẳng hạn thư viện, runtime và tệp cấu hình mặc định, thành một **container image**. Image được dùng để khởi tạo container trong môi trường thực thi có hỗ trợ container.

Image thường được xây dựng từ mã nguồn và một bản mô tả như `Dockerfile`, sau đó lưu trong image registry. Vì image là một artifact có phiên bản, cùng một image có thể được đưa qua môi trường kiểm thử, staging và production. Điều này giảm tình trạng “máy của tôi chạy được” do mỗi môi trường cài đặt dependency khác nhau.

Container cung cấp ranh giới cô lập tiến trình, filesystem và tài nguyên ở mức hệ điều hành. Khác với máy ảo đầy đủ, container thường dùng chung kernel của máy chủ hoặc của môi trường máy ảo bên dưới. Vì vậy, container khởi động tương đối nhanh và có thể đóng gói gọn hơn, nhưng vẫn phụ thuộc vào kernel, tài nguyên và cấu hình của môi trường chạy.

Containerization trả lời câu hỏi: **Ứng dụng cần những gì để chạy, và làm thế nào để đóng gói chúng thành một artifact có thể tái sử dụng?**

Containerization tự nó không quyết định container chạy trên node nào, có bao nhiêu bản sao, được truy cập qua địa chỉ nào hoặc phải được khởi động lại khi gặp lỗi. Những vấn đề đó thuộc về vận hành workload và orchestration.

### Deployment: đưa một phiên bản ứng dụng vào môi trường

**Deployment** là quá trình phát hành một phiên bản ứng dụng cùng cấu hình tương ứng đến một môi trường đích. Quá trình này có thể bao gồm lấy artifact từ registry, cập nhật manifest, cung cấp cấu hình, áp dụng thay đổi, kiểm tra sức khỏe sau phát hành và khôi phục phiên bản trước nếu cần.

Trong quy trình CI/CD, pipeline có thể thực hiện các bước như:

1. Biên dịch và chạy kiểm thử mã nguồn.
2. Xây dựng container image và gắn phiên bản.
3. Đẩy image lên registry.
4. Cập nhật tham chiếu image hoặc cấu hình triển khai.
5. Gửi thay đổi đến môi trường đích và kiểm tra kết quả.

Deployment trả lời câu hỏi: **Phiên bản nào cần được phát hành, với cấu hình nào, đến môi trường nào và làm thế nào để xác nhận việc phát hành thành công?**

Trong Kubernetes, `Deployment` còn là tên một loại API resource. Resource này mô tả trạng thái mong muốn của một nhóm Pod, chẳng hạn image, số replica và chiến lược cập nhật. Cần phân biệt nghĩa rộng của deployment trong quy trình phát hành với đối tượng `Deployment` cụ thể của Kubernetes. Pipeline phát hành có thể tạo hoặc cập nhật resource này; controller của Kubernetes sau đó thực hiện việc duy trì trạng thái mà resource mô tả.

### Quản lý hạ tầng: chuẩn bị và duy trì nền tảng chạy ứng dụng

**Quản lý hạ tầng** (infrastructure management) bao gồm việc thiết kế, cấp phát, cấu hình, bảo trì và theo dõi các tài nguyên nền tảng mà ứng dụng cần. Tùy hệ thống, hạ tầng có thể gồm:

- Máy chủ vật lý, máy ảo hoặc node trong cluster.
- Mạng, subnet, định tuyến, DNS, firewall và cân bằng tải.
- Lưu trữ block, file hoặc object và các chính sách sao lưu.
- Danh tính, quyền truy cập, chứng thư và các cơ chế bảo mật nền tảng.
- Cluster Kubernetes, control plane và các thành phần phụ trợ.

Hạ tầng có thể được quản lý thủ công, thông qua dịch vụ cloud hoặc bằng **Infrastructure as Code (IaC)**. IaC mô tả tài nguyên bằng mã để có thể xem xét, kiểm soát phiên bản và tái tạo môi trường một cách nhất quán. Việc quản lý hạ tầng còn tiếp tục sau khi cấp phát: đội ngũ phải theo dõi dung lượng, cập nhật hệ thống, quản lý chi phí, xử lý lỗi node, bảo vệ dữ liệu và duy trì tính sẵn sàng.

Quản lý hạ tầng trả lời câu hỏi: **Nền tảng nào cung cấp CPU, bộ nhớ, mạng, lưu trữ và các dịch vụ cần thiết để workload có thể chạy an toàn, ổn định?**

Một cluster Kubernetes cần có hạ tầng phù hợp, nhưng không phải mọi thao tác orchestration đều tự động tạo ra hạ tầng. Ví dụ, scheduler có thể chọn một node đã tồn tại cho Pod; việc bổ sung node mới thường cần một cơ chế quản lý cluster hoặc dịch vụ cloud riêng. Một số controller và dịch vụ tích hợp có thể yêu cầu cloud tạo tài nguyên, nhưng khả năng đó phụ thuộc vào thành phần được cài đặt và cấu hình.

### Orchestration: điều phối nhiều workload trong suốt vòng đời chạy

**Orchestration** là việc phối hợp và tự động hóa vòng đời của nhiều workload cùng các quan hệ phụ thuộc giữa chúng. Với workload dạng container, nền tảng orchestration thường đảm nhiệm:

- Đặt workload lên node có đủ tài nguyên và thỏa các ràng buộc scheduling.
- Duy trì số lượng bản sao theo trạng thái mong muốn.
- Khởi tạo lại hoặc thay thế workload khi tiến trình hay node gặp sự cố.
- Cung cấp cơ chế nhận diện dịch vụ và kết nối giữa các workload.
- Điều phối cập nhật phiên bản, rollout và rollback theo cấu hình.
- Hỗ trợ mở rộng hoặc thu hẹp workload theo số lượng hay tín hiệu tải.
- Áp dụng các chính sách về tài nguyên, quyền truy cập và cấu hình vận hành.

Orchestration trả lời câu hỏi: **Làm thế nào để nhiều workload được lập lịch, kết nối, cập nhật, mở rộng và duy trì hoạt động theo trạng thái mong muốn?**

Trong Kubernetes, người vận hành khai báo trạng thái mong muốn qua API. Các controller liên tục quan sát trạng thái thực tế và thực hiện hành động để thu hẹp khác biệt giữa hai trạng thái. Cơ chế này được gọi là **reconciliation loop**. Chẳng hạn, nếu một Deployment yêu cầu ba Pod nhưng hiện chỉ có hai Pod tồn tại, controller sẽ tìm cách tạo Pod thay thế để đạt số lượng mong muốn, miễn là cluster có đủ điều kiện để thực hiện. Nếu cả ba Pod đều tồn tại nhưng một Pod chưa sẵn sàng, controller không nhất thiết tạo thêm Pod thứ tư; cần kiểm tra nguyên nhân khiến Pod đó chưa Ready.

Orchestration không thay thế việc xây dựng image hoặc thiết kế ứng dụng. Nó cũng không tự động bảo đảm ứng dụng đúng về mặt nghiệp vụ. Nền tảng có thể giữ đủ số Pod đang chạy, nhưng ứng dụng vẫn có thể trả kết quả sai hoặc phụ thuộc vào một dịch vụ bên ngoài đang lỗi.

## 2. Phạm vi và ranh giới giữa các khái niệm

Bốn hoạt động thường xuất hiện trong cùng một hệ thống, nhưng mỗi hoạt động quản lý một loại đối tượng và đưa ra một kết quả khác nhau.

| Hoạt động | Đối tượng chính | Câu hỏi cần trả lời | Kết quả điển hình |
|---|---|---|---|
| Containerization | Mã nguồn, dependency, image | Đóng gói ứng dụng như thế nào? | Container image có phiên bản |
| Quản lý hạ tầng | Máy, mạng, lưu trữ, cluster, quyền nền tảng | Ứng dụng chạy trên nền tảng nào? | Môi trường và tài nguyên sẵn sàng |
| Deployment | Artifact, cấu hình phát hành, môi trường đích | Phát hành phiên bản nào và bằng cách nào? | Phiên bản ứng dụng được đưa vào môi trường |
| Orchestration | Pod, workload, service và trạng thái cluster | Duy trì và điều phối workload ra sao? | Workload được lập lịch, kết nối và duy trì theo khai báo |

Các ranh giới này giúp xác định đúng nơi cần xử lý. Nếu image chứa dependency sai, cần sửa quy trình build hoặc image. Nếu cluster thiếu node hay storage, cần xử lý ở lớp hạ tầng hoặc năng lực cluster. Nếu pipeline phát hành nhầm image, cần xem lại deployment. Nếu Pod không được lập lịch hoặc số replica không được duy trì, cần xem xét orchestration và điều kiện của cluster.

## 3. Cách bốn hoạt động kết nối thành một luồng

Một luồng điển hình bắt đầu từ mã nguồn và kết thúc ở hệ thống đang được theo dõi trong production. Các bước có thể diễn ra qua nhiều công cụ và nhóm phụ trách khác nhau.

```mermaid
flowchart TD
    A[Ma nguon va dependency] --> B[Containerization: build image]
    B --> C[Image registry]
    D[Quan ly ha tang: may, mang, luu tru, cluster] --> E[Moi truong chay san sang]
    C --> F[Deployment: chon image va cau hinh]
    E --> F
    F --> G[Orchestration: ap dung trang thai mong muon]
    G --> H[Workload duoc lap lich va ket noi]
    H --> I[Quan sat va phan hoi van hanh]
    I --> J[Dieu chinh image, cau hinh, tai nguyen hoac chinh sach]
    J --> F
    J --> D
```

### Bước 1: đóng gói và lưu image

Nhóm phát triển chuẩn bị mã nguồn, dependency và hướng dẫn build. Hệ thống CI xây dựng image, chạy các kiểm tra phù hợp rồi đẩy image lên registry. Một phiên bản image nên được nhận diện rõ ràng, ví dụ `web:1.4.2`, để pipeline và người vận hành biết chính xác artifact nào đang được phát hành.

### Bước 2: chuẩn bị môi trường

Nhóm nền tảng cấp phát hoặc cập nhật máy chủ, mạng, lưu trữ, quyền truy cập và cluster. Với Kubernetes, môi trường cần có control plane, node có thể nhận workload và các thành phần mạng/lưu trữ tương ứng với yêu cầu ứng dụng. Cluster phải có đủ tài nguyên và quyền truy cập registry để có thể tải image.

### Bước 3: khai báo và phát hành phiên bản

Pipeline cập nhật manifest hoặc tham số phát hành để chỉ đến image đã xây dựng. Pipeline sau đó áp dụng cấu hình vào môi trường đích. Thay đổi có thể bao gồm số replica, giới hạn tài nguyên, biến môi trường, cấu hình mạng và các kiểm tra sức khỏe.

### Bước 4: orchestration đưa workload vào trạng thái mong muốn

Kubernetes nhận các resource được khai báo. Scheduler chọn node cho Pod dựa trên tài nguyên và các ràng buộc. Kubelet trên node phối hợp với container runtime để khởi chạy container. Controller quan sát tiến trình và tạo hoặc thay thế Pod khi trạng thái thực tế lệch khỏi trạng thái khai báo.

Các workload cần giao tiếp có thể được kết nối thông qua Service. Client gọi một địa chỉ dịch vụ ổn định thay vì phải biết địa chỉ IP thay đổi của từng Pod. Tùy kiến trúc, lưu lượng từ bên ngoài cluster có thể đi qua Ingress, Gateway hoặc cơ chế cân bằng tải khác.

### Bước 5: quan sát và điều chỉnh

Đội ngũ vận hành theo dõi trạng thái Pod, sự kiện cluster, log, metric và trace. Nếu ứng dụng thiếu tài nguyên, cấu hình sai hoặc có lỗi trong phiên bản mới, thông tin quan sát giúp xác định thay đổi cần thực hiện. Thay đổi có thể nằm ở image, manifest, chính sách orchestration hoặc hạ tầng bên dưới.

Vì vậy, luồng này không chỉ chạy một lần. Nó tạo thành vòng lặp: phát hành, điều phối, quan sát, học từ kết quả và cập nhật hệ thống.

## 4. Ví dụ: phát hành một dịch vụ web lên Kubernetes

Giả sử nhóm phát triển có một dịch vụ web cần chạy ba bản sao để phục vụ lưu lượng. Dịch vụ được đóng gói thành image `registry.example.com/demo/web:1.4.2`. Cluster Kubernetes đã được chuẩn bị và có thể tải image từ registry.

Manifest dưới đây minh họa hai resource: `Deployment` mô tả các Pod cần duy trì; `Service` cung cấp một địa chỉ ổn định để các thành phần khác trong cluster truy cập chúng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/demo/web:1.4.2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Trong ví dụ này, mỗi khái niệm đảm nhận một phần:

- **Containerization:** image `web:1.4.2` chứa ứng dụng và dependency cần thiết. Image được lưu trong registry để cluster có thể tải về.
- **Quản lý hạ tầng:** cluster cung cấp node, mạng, dung lượng CPU/bộ nhớ và quyền truy cập registry. Nếu không có node phù hợp, Pod có thể không được lập lịch dù manifest hợp lệ.
- **Deployment:** pipeline hoặc người vận hành áp dụng manifest vào cluster. Việc đổi image tag trong manifest là một phần của quá trình phát hành phiên bản mới.
- **Orchestration:** Kubernetes cố gắng duy trì ba Pod theo khai báo. Readiness probe cho biết Pod đã sẵn sàng nhận lưu lượng hay chưa; liveness probe giúp phát hiện container cần được khởi động lại. Service chọn các Pod có nhãn `app: web` và cung cấp điểm truy cập ổn định.

Có thể áp dụng và theo dõi ví dụ bằng các lệnh sau:

```bash
kubectl apply -f web.yaml
kubectl rollout status deployment/web
kubectl get deployment,pods,service
```

Nếu phát hành phiên bản mới và rollout gặp vấn đề, người vận hành có thể xem lịch sử và cân nhắc quay lại revision trước:

```bash
kubectl rollout history deployment/web
kubectl rollout undo deployment/web
```

Lệnh rollback chỉ khôi phục cấu hình revision trước của Deployment. Nó không tự đảo ngược các thay đổi cơ sở dữ liệu hoặc tác động bên ngoài mà phiên bản mới đã thực hiện. Các thay đổi dữ liệu cần có kế hoạch tương thích và phục hồi riêng.

## 5. Vòng điều khiển của orchestration khác gì với thao tác deployment?

Sự khác biệt này rất quan trọng khi vận hành Kubernetes.

Deployment trong quy trình CI/CD thường là một **hành động có thời điểm**: pipeline gửi phiên bản và cấu hình mới đến môi trường. Sau khi thao tác hoàn tất, pipeline có thể kết thúc.

Orchestration là một **quá trình liên tục**. Sau khi nhận cấu hình, controller vẫn theo dõi trạng thái. Nếu một Pod bị xóa, controller có thể tạo Pod khác. Nếu số replica được đổi từ ba thành năm, controller điều chỉnh số lượng. Nếu node mất kết nối, các thành phần điều khiển có thể xử lý workload bị ảnh hưởng theo chính sách và trạng thái cluster.

Ví dụ, khi manifest yêu cầu ba replica:

1. Người vận hành khai báo `replicas: 3`.
2. Controller tạo hoặc điều chỉnh ReplicaSet để quản lý số Pod tương ứng.
3. Scheduler gán các Pod chưa có node vào node phù hợp.
4. Container runtime khởi chạy container trên node.
5. Controller tiếp tục theo dõi số lượng và trạng thái của workload.
6. Nếu một Pod biến mất, hệ thống tìm cách tạo Pod thay thế để trở về ba replica.

Đây là mô hình **desired state** (trạng thái mong muốn) và **actual state** (trạng thái thực tế). Người vận hành khai báo kết quả cần đạt; hệ thống điều khiển liên tục tìm cách đạt và duy trì kết quả đó. Việc khôi phục có thể bị giới hạn bởi tài nguyên, cấu hình, quyền truy cập, lỗi image hoặc sự cố hạ tầng. Vì vậy, khai báo đúng là điều kiện cần nhưng không bảo đảm mọi yêu cầu đều có thể được thực hiện ngay.

## 6. Tình huống thực tế và cách xác định lớp cần kiểm tra

Khi ứng dụng không hoạt động, biểu hiện bên ngoài có thể giống nhau dù nguyên nhân nằm ở các lớp khác nhau. Bảng dưới đây gợi ý hướng kiểm tra ban đầu.

| Biểu hiện | Lớp nên kiểm tra trước | Ví dụ nguyên nhân |
|---|---|---|
| Không thể tải hoặc khởi chạy image | Containerization, registry, quyền truy cập | Sai tên/tag image, registry không truy cập được, thiếu thông tin xác thực |
| Pod ở trạng thái `Pending` lâu | Orchestration và hạ tầng cluster | Không đủ CPU/bộ nhớ, ràng buộc node không phù hợp, thiếu volume cần thiết |
| Container liên tục khởi động lại | Ứng dụng, image và cấu hình workload | Ứng dụng thoát do lỗi, biến môi trường sai, liveness probe không phù hợp |
| Pod chạy nhưng không nhận lưu lượng | Orchestration và cấu hình mạng | Readiness chưa đạt, Service selector không khớp nhãn Pod, định tuyến sai |
| Phiên bản mới không được phát hành như dự kiến | Deployment và cấu hình phát hành | Pipeline trỏ sai image, manifest không được áp dụng, rollout bị chặn |
| Nhiều workload cùng bị gián đoạn | Hạ tầng và trạng thái cluster | Node hoặc mạng gặp sự cố, control plane không sẵn sàng, lưu trữ dùng chung bị lỗi |

Đây là hướng phân loại ban đầu, không phải quy tắc kết luận tuyệt đối. Một sự cố có thể lan qua nhiều lớp. Chẳng hạn, node thiếu bộ nhớ là vấn đề năng lực hạ tầng; scheduler không thể đặt Pod lên node đó; số replica sẵn sàng giảm; cuối cùng người dùng thấy dịch vụ chậm hoặc không truy cập được.

Một cách điều tra có hệ thống là đi từ triệu chứng đến lớp gần nhất rồi lần theo dependency:

1. Xác định thành phần nào không hoạt động: image, container, Pod, Service, node hay cluster.
2. Kiểm tra trạng thái và sự kiện để biết thao tác gần nhất thất bại ở đâu.
3. Đối chiếu trạng thái thực tế với cấu hình mong muốn.
4. Kiểm tra dependency của lớp đó, chẳng hạn registry, tài nguyên node, volume, DNS hoặc quyền truy cập.
5. Thực hiện thay đổi ở đúng lớp và xác nhận lại bằng trạng thái, log hoặc phép thử từ phía client.

## 7. Những nhầm lẫn thường gặp

**Cho rằng có container là đã có orchestration.** Một container có thể chạy trực tiếp trên một máy chủ. Khi cần nhiều bản sao, phân phối lên nhiều node, cập nhật an toàn và tự phục hồi, hệ thống cần thêm cơ chế điều phối.

**Cho rằng Kubernetes xây dựng image.** Kubernetes điều phối workload dựa trên image được tham chiếu. Việc biên dịch ứng dụng, đóng gói image và đẩy image lên registry thường do công cụ build và pipeline CI đảm nhiệm.

**Cho rằng tạo Kubernetes Deployment đồng nghĩa đã tạo hạ tầng.** Resource `Deployment` mô tả workload. Nó không mặc nhiên tạo máy chủ, mạng, cluster hay dung lượng lưu trữ cần thiết để chạy workload.

**Cho rằng deployment chỉ là một lệnh `kubectl apply`.** Lệnh này có thể gửi cấu hình đến API server, nhưng phát hành phần mềm còn cần quản lý artifact, cấu hình, kiểm tra kết quả, xử lý lỗi và chiến lược khôi phục.

**Cho rằng orchestration bảo đảm ứng dụng luôn đúng và luôn sẵn sàng.** Orchestration có thể duy trì số Pod theo khai báo, nhưng không thay thế kiểm thử nghiệp vụ, thiết kế dự phòng dữ liệu, quan sát ứng dụng hoặc quản lý dependency bên ngoài.

**Cho rằng autoscaling luôn tự bổ sung máy chủ.** Horizontal Pod Autoscaler có thể điều chỉnh số Pod theo metric. Việc bổ sung node cho cluster là một năng lực riêng, thường cần cluster autoscaler hoặc cơ chế của nhà cung cấp hạ tầng. Nếu cluster không có đủ tài nguyên và không thể mở rộng node, Pod mới vẫn có thể ở trạng thái Pending.

## 8. Nguyên tắc phối hợp khi thiết kế hệ thống

Để bốn hoạt động phối hợp tốt, đội ngũ nên thống nhất một số nguyên tắc:

- **Artifact có thể truy vết:** image cần có phiên bản rõ ràng và liên kết được với commit, lần build và kết quả kiểm thử. Tránh phụ thuộc vào tag thay đổi liên tục như `latest` trong quy trình phát hành cần kiểm soát.
- **Môi trường có thể tái tạo:** mô tả hạ tầng và cấu hình cluster bằng mã khi phù hợp; quản lý thay đổi qua quy trình review và phiên bản.
- **Khai báo workload rõ ràng:** xác định replica, resource requests/limits, probe, cấu hình mạng và cách xử lý dữ liệu phù hợp với đặc tính ứng dụng.
- **Phát hành có kiểm soát:** triển khai theo từng bước, quan sát tiến trình rollout và có phương án xử lý khi phiên bản mới không đạt yêu cầu.
- **Quan sát xuyên lớp:** kết hợp trạng thái cluster, sự kiện, log, metric và trace để phân biệt lỗi ứng dụng với lỗi nền tảng.
- **Phân định trách nhiệm:** thống nhất ai quản lý image, pipeline, cluster, quyền truy cập và dữ liệu; đồng thời thiết lập giao diện phối hợp khi sự cố vượt qua ranh giới nhóm.

Không có một công cụ đơn lẻ nào giải quyết trọn vẹn cả bốn nhóm vấn đề. Một nền tảng Kubernetes có thể là trung tâm orchestration, nhưng hệ thống vẫn cần quy trình build image, cơ chế phát hành, nền tảng hạ tầng, quản lý cấu hình và thực hành vận hành phù hợp.

## Kết luận

Containerization chuẩn hóa cách đóng gói ứng dụng; quản lý hạ tầng chuẩn bị và duy trì môi trường chạy; deployment đưa artifact cùng cấu hình vào môi trường; orchestration điều phối workload và duy trì trạng thái mong muốn trong suốt thời gian vận hành. Khi hiểu rõ vai trò và ranh giới của từng phần, đội ngũ có thể thiết kế luồng phát hành nhất quán, xác định đúng lớp gây lỗi và vận hành cluster hiệu quả hơn.
