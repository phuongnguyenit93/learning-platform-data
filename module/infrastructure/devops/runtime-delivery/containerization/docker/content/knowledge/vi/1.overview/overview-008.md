# Phân biệt Docker với nền tảng điều phối và dịch vụ chạy container

Một ứng dụng được đóng gói thành **container image** có thể chạy trên laptop bằng Docker, trên cụm máy chủ bằng Kubernetes, hoặc trên một dịch vụ đám mây như Cloud Run. Dù cùng dùng image, các giải pháp này chịu trách nhiệm cho **những phần khác nhau trong vòng đời ứng dụng**. Hiểu ranh giới đó giúp chọn đúng công cụ, thiết kế quy trình triển khai và xác định ai phải xử lý khi container lỗi.

Trong mô-đun Docker, cần nắm chắc Docker Engine, image, container, network, volume, Dockerfile, BuildKit và Compose trước khi mở rộng sang bài toán điều phối nhiều máy chủ và các dịch vụ chạy container được quản lý.

## 1. Bốn lớp dễ bị nhầm lẫn

| Lớp | Trả lời câu hỏi | Ví dụ | Trách nhiệm chính |
| --- | --- | --- | --- |
| **Đóng gói và lưu trữ image** | Ứng dụng được tạo thành gói triển khai nào, lưu ở đâu? | Dockerfile, BuildKit, Docker Hub, registry OCI | Build image, gắn tag/digest, lưu và phân phối image |
| **Chạy container trên một máy** | Tiến trình trong container được tạo và quản lý thế nào? | Docker Engine, containerd, `runc`, CRI-O | Tạo container, thiết lập cô lập, tài nguyên, mạng và lưu trữ trên host |
| **Điều phối trên nhiều máy** | Container chạy ở node nào, cần bao nhiêu bản sao, node hỏng thì sao? | Kubernetes, Docker Swarm, HashiCorp Nomad, Amazon ECS | Lập lịch, duy trì trạng thái mong muốn, phân phối và cập nhật workload |
| **Dịch vụ container được quản lý** | Nhà cung cấp vận hành hộ những thành phần hạ tầng nào? | GKE, EKS, AKS, Cloud Run, Azure Container Apps, ECS trên Fargate | Cung cấp mô hình triển khai và mức quản lý hạ tầng tùy dịch vụ |

Đây là **các lớp chức năng**, không phải bốn sản phẩm thay thế nhau theo tỷ lệ một-một. Một hệ thống có thể dùng Dockerfile để build, registry để phân phối image, Kubernetes để điều phối và dịch vụ GKE để được quản lý control plane Kubernetes. Ngược lại, một ứng dụng nhỏ có thể chỉ cần Docker Engine và Docker Compose trên một máy chủ.

> **Phân biệt nhanh:** Docker Engine tập trung vào việc **chạy và quản lý container trên host**; orchestrator tập trung vào việc **quản lý workload trên tập hợp host**; dịch vụ chạy container trên cloud là **cách nhà cung cấp cung cấp và vận hành một hoặc nhiều lớp đó**.

## 2. Docker thực sự bao gồm những gì?

### Docker Engine, Docker CLI và container runtime

Docker CLI (`docker ...`) gửi lệnh đến Docker daemon (`dockerd`) thông qua API. Docker Engine thực hiện các thao tác như kéo image, tạo container, ánh xạ cổng, gắn volume, cấu hình network và giới hạn CPU/RAM. Trên Linux, Docker Engine sử dụng những thành phần cấp thấp như **containerd** và **`runc`** để quản lý vòng đời và khởi tạo container theo đặc tả runtime OCI.

Một container về cơ bản là nhóm tiến trình sử dụng cơ chế cô lập và kiểm soát tài nguyên của hệ điều hành, chẳng hạn namespaces và cgroups trên Linux. Nó **không phải một máy ảo đầy đủ** có kernel độc lập. Docker Desktop còn cung cấp môi trường chạy Docker trên máy cá nhân; trên Windows/macOS, container Linux thường chạy trong một môi trường Linux ảo hóa do Docker Desktop quản lý.

Ví dụ:

```bash
docker run -d --name web -p 8080:80 --memory=256m nginx:stable
docker ps
docker logs web
docker stop web
docker rm web
```

Trong ví dụ này, Docker quản lý container `web` trên Docker host đang được CLI kết nối. Lệnh `docker run` không tự tạo một cụm máy chủ, không chọn node từ nhiều máy và không tự chuyển container sang host khác khi host hiện tại ngừng hoạt động.

### Dockerfile, BuildKit, image và registry

- **Dockerfile** mô tả các bước tạo image; **BuildKit** là công nghệ build có khả năng tối ưu bộ nhớ đệm, thực hiện các bước build hiệu quả và hỗ trợ nhiều tính năng build nâng cao.
- **Image** là gói bất biến theo nội dung, gồm các layer và metadata để tạo container. Tag như `demo-api:1.0` là tên tham chiếu có thể thay đổi; **digest** định danh nội dung cụ thể của image.
- **Registry** (ví dụ Docker Hub hoặc registry riêng) lưu và phân phối image. Registry **không chạy** ứng dụng.
- **Docker Engine** có thể build/kéo image rồi chạy thành container. Một hệ thống khác cũng có thể chạy image tương thích chuẩn OCI; **không bắt buộc cài Docker Engine trên máy đích**.

Docker phổ biến hóa cách đóng gói và chạy container, nhưng **Docker, container image và tiêu chuẩn OCI không đồng nghĩa với nhau**. Image có thể được tạo bằng công cụ khác Docker; runtime cấp thấp cũng có thể được sử dụng mà không cần Docker CLI.

### Docker Compose giải quyết bài toán nào?

Compose mô tả một ứng dụng gồm nhiều service, network và volume trong file `compose.yaml`, rồi quản lý chúng thông qua Docker Engine. Ví dụ, lập trình viên có thể khởi chạy API, database và message broker bằng một lệnh `docker compose up -d`.

Compose hỗ trợ khai báo service, kết nối nội bộ, restart policy và số instance trong phạm vi môi trường Docker mà nó kết nối. Tuy nhiên, **Compose thông thường không phải bộ lập lịch đa node**: nó không cung cấp cơ chế điều phối cụm, tự thay node hỏng hoặc autoscaling theo tải như một nền tảng chuyên dụng. Cấu hình `restart: unless-stopped` giúp daemon khởi động lại container trong các điều kiện phù hợp, chứ không bảo đảm phục hồi khi cả host bị mất.

Docker còn có **Swarm mode**, đây mới là khả năng điều phối nhiều Docker Engine theo mô hình manager/worker, service, replicas và placement. Vì vậy cần phân biệt **Docker Compose** (mô tả/khởi chạy ứng dụng) với **Docker Swarm** (điều phối cụm Docker).

## 3. Nền tảng điều phối bổ sung điều gì?

Giả sử ứng dụng bán hàng cần ba bản sao API, hoạt động trên nhiều máy, được cập nhật không làm ngừng toàn bộ dịch vụ và phục hồi khi một node hỏng. Chạy ba lệnh `docker run` trên ba máy chỉ tạo ba container; nhóm vận hành vẫn phải tự trả lời:

1. Bản sao mới được đặt ở node nào còn đủ CPU/RAM?
2. Làm sao giữ số bản sao thực tế khớp số bản sao mong muốn?
3. Client tìm đến các bản sao nào khi IP container thay đổi?
4. Làm sao triển khai phiên bản mới, kiểm tra sức khỏe và quay về phiên bản cũ khi cần?
5. Dữ liệu, secret, cấu hình, quyền truy cập và quan sát hệ thống được quản lý ra sao?

**Orchestrator** cung cấp cơ chế giải quyết các bài toán này trên nhiều node. Ví dụ, với Kubernetes:

- Khai báo **Deployment** với `replicas: 3`; controller theo dõi trạng thái và tạo/thay thế Pod để tiến về trạng thái mong muốn.
- **Scheduler** chọn node phù hợp; **kubelet** trên node tương tác với runtime qua **Container Runtime Interface (CRI)** để chạy container.
- **Service** cung cấp điểm truy cập ổn định tới một tập Pod; Ingress/Gateway và thành phần mạng tương ứng hỗ trợ đưa lưu lượng từ bên ngoài vào.
- **Readiness/liveness probes**, rolling update, giới hạn tài nguyên và **PersistentVolumeClaim** hỗ trợ vận hành workload khi được cấu hình đúng.
- **Horizontal Pod Autoscaler** có thể tự điều chỉnh số replica theo metric, nhưng phải cấu hình và có nguồn metric phù hợp; không phải cứ cài Kubernetes là ứng dụng tự scale.

Kubernetes hiện đại thường dùng **containerd** hoặc **CRI-O** làm runtime qua CRI. **Kubernetes không cần Docker Engine để chạy Pod.** Thành phần `dockershim` tích hợp đã bị loại khỏi Kubernetes từ phiên bản 1.24; việc này không ngăn Kubernetes chạy các image được build bằng Docker.

Điều phối cũng **không tự giải quyết mọi vấn đề ứng dụng**. Chẳng hạn, tăng replica không sửa được transaction lỗi, cache thiếu đồng bộ hay database quá tải. Pod được tạo lại không đồng nghĩa dữ liệu đã được sao lưu; muốn ứng dụng bền vững vẫn phải thiết kế lưu trữ, backup, khả năng chịu lỗi, chính sách bảo mật và giám sát phù hợp.

## 4. Dịch vụ chạy container trên cloud khác nhau như thế nào?

Từ “dịch vụ container” bao hàm nhiều mức quản lý. Có dịch vụ cung cấp Kubernetes được quản lý; có dịch vụ điều phối theo mô hình riêng; có dịch vụ nhận image và URL, còn hạ tầng chạy phía sau gần như bị ẩn.

| Nhóm dịch vụ | Ví dụ | Người dùng thường cấu hình | Nhà cung cấp quản lý chủ yếu |
| --- | --- | --- | --- |
| **Managed Kubernetes** | Amazon EKS, Google GKE, Azure AKS | Workload Kubernetes, policy, network, storage, node hoặc chế độ compute phù hợp | Kubernetes control plane và một phần hoạt động của cluster theo gói dịch vụ |
| **Điều phối container do cloud cung cấp** | Amazon ECS | Task definition, service, số task, network, IAM và compute mode | Control plane/lịch điều phối ECS |
| **Compute chạy container được quản lý** | AWS Fargate dùng với ECS hoặc EKS | Tài nguyên task/Pod, cấu hình mạng và các thuộc tính workload | Máy chủ vật lý/ảo phía dưới dành cho workload theo mô hình Fargate |
| **Nền tảng chạy ứng dụng container cấp cao** | Google Cloud Run, Azure Container Apps, AWS App Runner | Image/source, cổng, môi trường, tài nguyên, truy cập, cơ chế scale | Phần lớn lớp máy chủ, scheduling và quản lý phiên bản theo khả năng dịch vụ |

Các tên trong bảng **không cùng cấp độ**:

- **ECS là nền tảng điều phối**, còn **Fargate là một lựa chọn compute** cho workload ECS (và một số workload EKS). “ECS hay Fargate?” vì thế thường là câu hỏi sai về cấu trúc: nhiều hệ thống dùng **ECS với Fargate**.
- **EKS/GKE/AKS là dịch vụ Kubernetes được quản lý**, không phải runtime thay cho `containerd`/CRI-O. Mức độ khách hàng phải quản lý node, add-on, phiên bản và cấu hình khác nhau giữa dịch vụ/chế độ triển khai.
- **Cloud Run/Container Apps/App Runner** thường phù hợp với API, web service hoặc job cần triển khai nhanh, giảm phần việc điều hành cluster. Khả năng scale-to-zero, xử lý request, job, networking và giới hạn runtime **phụ thuộc từng dịch vụ và cấu hình cụ thể**.

Không có một dịch vụ nào mặc nhiên “miễn phí vận hành” hay “tự bảo mật toàn bộ”. Người dùng vẫn phải cấu hình ứng dụng, image, secret, IAM, quyền truy cập, dữ liệu, ngân sách, giám sát và cập nhật những thành phần thuộc trách nhiệm của mình.

## 5. Một image đi qua các môi trường khác nhau

```mermaid
flowchart LR
    A["Mã nguồn + Dockerfile"] --> B["BuildKit / công cụ build image"]
    B --> C["Container image"]
    C --> D["Container registry"]
    D --> E["Docker Engine trên một host"]
    D --> F["Kubernetes / ECS / Swarm"]
    D --> G["Dịch vụ ứng dụng container quản lý"]
    E --> H["Container trên host"]
    F --> I["Workload trên các node"]
    G --> J["Workload trên hạ tầng của nhà cung cấp"]
```

**Điểm tách biệt quan trọng** nằm ở ranh giới giữa **artifact** và **nơi vận hành artifact**. Đội phát triển có thể tạo một image dùng chung cho các môi trường, nhưng cách khai báo port, domain, replica, secret, storage, health check và rollback phụ thuộc nền tảng chạy.

Tính di động của image **không đồng nghĩa tính di động tuyệt đối của hệ thống**. Image còn phải tương thích kiến trúc CPU, hệ điều hành, quyền người dùng và yêu cầu runtime; cấu hình triển khai cũng có thể phụ thuộc các dịch vụ cloud như load balancer, identity hoặc database.

### Bước 1: Đóng gói một HTTP API tối giản

Tạo file `app.py`:

```python
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/healthz"):
            self.send_error(404)
            return

        payload = {"status": "ok", "hostname": socket.gethostname()}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Tạo `Dockerfile` trong cùng thư mục:

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY app.py ./app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
```

Build image và chạy trên một máy:

```bash
docker build -t demo-api:1.0 .
docker run --rm -p 8080:8080 --memory=256m --cpus=1 demo-api:1.0
# Mở một terminal khác:
curl http://localhost:8080/healthz
```

Docker Engine đảm nhận phần chạy container, ánh xạ cổng và giới hạn tài nguyên. Lệnh `EXPOSE` trong Dockerfile chỉ mô tả cổng dự kiến; `-p 8080:8080` mới xuất bản cổng ra host trong ví dụ này. Đây là cấu hình tối giản phục vụ học tập; ứng dụng sản xuất cần các biện pháp quan sát, bảo mật và vận hành bổ sung.

### Bước 2: Dùng Compose để quản lý cấu hình trên Docker host

Tạo file `compose.yaml` cùng thư mục:

```yaml
services:
  api:
    build: .
    image: demo-api:1.0
    ports:
      - "8080:8080"
    restart: unless-stopped
```

Chạy:

```bash
docker compose up -d --build
docker compose ps
docker compose logs api
docker compose down
```

Compose giúp tái sử dụng khai báo và có thể mở rộng file bằng các service như database, cache, worker hay volume. Dù vậy, service `api` hiện vẫn chạy trong môi trường Docker Engine được chỉ định; file Compose này **không cung cấp scheduler cho một cluster**.

### Bước 3: Giữ image nhưng đổi cách triển khai trên Kubernetes

Để chạy trên Kubernetes, trước tiên cần đẩy image đến registry mà các node có thể truy cập. Ví dụ dưới dùng tên image **minh họa** `registry.example.com/team/demo-api:1.0`: phải thay bằng image đã push thực tế và thiết lập quyền pull nếu registry riêng tư.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/demo-api:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api
spec:
  selector:
    app: demo-api
  ports:
    - port: 80
      targetPort: 8080
  type: ClusterIP
```

Lưu manifest thành `k8s.yaml`, áp dụng lên cluster có sẵn và kiểm tra:

```bash
kubectl apply -f k8s.yaml
kubectl get deployment,pods,service
kubectl port-forward service/demo-api 8080:80
# Mở terminal khác để gọi http://localhost:8080/healthz
```

Deployment yêu cầu **hai Pod**; Kubernetes cố gắng duy trì hai bản sao theo lịch điều phối, tình trạng cluster và cấu hình đã khai báo. Service `ClusterIP` tạo điểm truy cập nội bộ; `kubectl port-forward` chỉ phục vụ kiểm thử, không thay thế cấu hình public endpoint cho sản xuất. Nếu chạy thử Compose và `kubectl port-forward` trên cùng máy, cần dừng một bên trước vì cùng dùng cổng 8080.

Trong môi trường cloud cấp cao, ta có thể triển khai image tương tự bằng cấu hình của Cloud Run hoặc Container Apps mà không trực tiếp viết Deployment/Service Kubernetes. Đổi lại, phải tuân theo mô hình request, network, tài nguyên, lưu trữ và triển khai của dịch vụ đã chọn.

## 6. So sánh theo bài toán vận hành

| Tiêu chí | Docker Engine + Compose | Orchestrator tự vận hành, ví dụ Kubernetes/Swarm | Dịch vụ container được quản lý |
| --- | --- | --- | --- |
| **Phạm vi quản lý** | Một Docker environment/host phổ biến | Nhiều node trong một cluster | Tùy dịch vụ: cluster được quản lý, task, service hoặc job |
| **Phân bổ workload** | Người vận hành chọn Docker host | Có scheduler/placement | Nhà cung cấp hoặc orchestrator do dịch vụ cung cấp đảm nhiệm |
| **Khôi phục khi host mất** | Cần cơ chế bên ngoài để đưa workload sang host khác | Có thể tái lập workload trên node khả dụng nếu đủ tài nguyên và cấu hình phù hợp | Phụ thuộc SLA, cấu hình và mô hình vận hành của dịch vụ |
| **Nhân bản/scale** | Chạy thêm container; tự thiết kế phân phối lưu lượng | Khai báo replicas; autoscaling tùy giải pháp và cấu hình | Nhiều dịch vụ có cơ chế autoscale, giới hạn và quy tắc riêng |
| **Chi phí vận hành** | Ít thành phần nhưng tự quản host, backup, patching | Nhiều quyền kiểm soát hơn, cần năng lực vận hành cluster | Ít gánh nặng hạ tầng hơn ở phần được quản lý; cần kiểm soát chi phí cloud và giới hạn dịch vụ |
| **Phù hợp** | Học tập, phát triển, CI, ứng dụng nhỏ hoặc máy chủ đơn | Nhiều service/node, chính sách và nhu cầu kiểm soát phức tạp | Muốn tăng tốc triển khai hoặc giảm phần việc vận hành hạ tầng |

Từ “quản lý” luôn cần hỏi thêm **quản lý đến đâu**. Managed Kubernetes vẫn yêu cầu hiểu Pod, Service, IAM, storage, networking và những thành phần khách hàng phải chăm sóc. Một dịch vụ serverless container giảm đáng kể việc quản lý node nhưng có thể hạn chế quyền điều khiển host, thời gian xử lý, truy cập network, cách scale hoặc khả năng chạy workload đặc biệt.

## 7. Chọn giải pháp từ nhu cầu thực tế

**Tình huống A — Lập trình viên chạy API, Redis và PostgreSQL trên laptop.** Dùng Docker Engine cùng Compose để các service có môi trường phát triển tái lập. Cần persist dữ liệu database bằng volume; không cần dựng cluster Kubernetes chỉ để giải quyết việc chạy nhiều container trên laptop.

**Tình huống B — Ứng dụng nội bộ nhỏ trên một VM.** Docker Engine + Compose có thể đủ nếu chấp nhận mức khả dụng của một host, có backup, giám sát và quy trình khôi phục. Nếu mất VM làm gián đoạn dịch vụ vượt quá yêu cầu cho phép, phải bổ sung kiến trúc sẵn sàng cao hoặc chuyển sang nền tảng phù hợp.

**Tình huống C — Hệ thống nhiều microservice cần triển khai đa node, rolling update, isolation và chính sách chi tiết.** Đánh giá Kubernetes (tự quản hoặc managed), ECS hoặc công cụ điều phối thích hợp. Tính cả chi phí vận hành, kỹ năng đội ngũ và các tích hợp cần có, thay vì chỉ nhìn khả năng chạy image.

**Tình huống D — HTTP API ít nhân lực vận hành, lưu lượng thay đổi nhiều.** Cân nhắc Cloud Run, Azure Container Apps hoặc dịch vụ ứng dụng container tương đương. Xác nhận các yêu cầu như scale-to-zero, cold start, kết nối database, thời gian request, job/background processing và quy tắc tính phí theo dịch vụ cụ thể.

**Tình huống E — Hệ thống đang dùng AWS và muốn tránh quản lý server cho container.** ECS kết hợp Fargate là một phương án; EKS kết hợp chế độ compute phù hợp là phương án khác khi cần API/hệ sinh thái Kubernetes. Không cần lựa chọn Kubernetes chỉ vì đang dùng container image.

**Ba câu hỏi quyết định nhanh:**

1. **Cần chạy bao nhiêu host và mức chịu lỗi nào?** Một host có thể dùng Docker/Compose; nhiều host và yêu cầu phục hồi gợi ý orchestrator hoặc dịch vụ được quản lý.
2. **Muốn tự kiểm soát điều gì?** Cần tùy biến chi tiết cluster/network/policy thì đánh giá Kubernetes/ECS; muốn giao bớt hạ tầng thì ưu tiên nền tảng managed cấp cao hơn.
3. **Workload có ràng buộc gì?** API nhận request, job ngắn hạn, tiến trình chạy liên tục và database stateful có yêu cầu khác nhau về scale, storage, shutdown, health check và chi phí.

## 8. Những hiểu lầm cần tránh

| Phát biểu thường gặp | Cách hiểu chính xác |
| --- | --- |
| “Kubernetes thay Docker nên không dùng Dockerfile nữa.” | Kubernetes điều phối workload; image vẫn có thể được build từ Dockerfile bằng Docker/BuildKit và chạy với runtime hỗ trợ OCI. |
| “Dùng Docker Compose là đã có Kubernetes.” | Compose quản lý ứng dụng trong Docker environment; Kubernetes có control plane, scheduler và controller cho workload của cluster. |
| “Đã đặt `restart: always` là chịu được lỗi mất máy chủ.” | Restart policy không chuyển container sang máy khác khi host không sẵn sàng. |
| “Docker Hub là nơi ứng dụng chạy.” | Docker Hub là registry; ứng dụng chạy ở Docker Engine, runtime của orchestrator hoặc dịch vụ compute khác. |
| “Fargate cạnh tranh trực tiếp với ECS.” | ECS là điều phối; Fargate là lựa chọn compute có thể dùng cùng ECS. |
| “Managed Kubernetes nghĩa là không còn quản trị cluster.” | Control plane được nhà cung cấp quản lý ở mức nhất định; cấu hình và vận hành workload, bảo mật, dữ liệu, chi phí vẫn cần trách nhiệm rõ ràng. |
| “Có ba replica thì database cũng tự an toàn.” | Replica của ứng dụng không thay thế cơ chế lưu trữ bền vững, đồng bộ, backup, khôi phục và kiến trúc HA cho database. |
| “Image chạy ở đâu cũng giống nhau.” | Cần kiểm tra kiến trúc CPU/OS, quyền, cấu hình, network, storage, secret và giới hạn của nền tảng chạy. |

## 9. Liên hệ bảo mật và vận hành xuyên suốt

Cho dù triển khai ở lớp nào, nên chia trách nhiệm thành hai phần: **bảo đảm image đáng tin cậy** và **bảo đảm môi trường chạy được kiểm soát**.

- **Khi build:** chọn base image tin cậy, cập nhật dependency, giảm thành phần không cần thiết, không nhúng secret vào Dockerfile/image, quét lỗ hổng và lưu thông tin nguồn gốc/SBOM khi cần. Sử dụng digest khi yêu cầu tái triển khai chính xác cùng artifact.
- **Khi chạy:** dùng user không đặc quyền nếu có thể, giới hạn CPU/RAM, cấu hình network và secret, xác định quyền với registry, áp dụng health check và logging. Runtime và orchestrator hỗ trợ những cơ chế khác nhau, phải bật và kiểm tra đúng nơi.
- **Khi điều phối:** thiết lập replicas, probes, rollout, quyền truy cập, policy, giám sát, khôi phục dữ liệu và tài nguyên phù hợp. Một control plane khỏe không thay thế kiểm thử khả năng phục hồi của ứng dụng.
- **Khi dùng cloud managed:** hiểu mô hình trách nhiệm chia sẻ; nhà cung cấp vận hành các thành phần đã cam kết, còn đội ứng dụng vẫn chịu trách nhiệm về mã nguồn, image, identity, cấu hình, dữ liệu và chi phí trong phạm vi của mình.

## 10. Tự kiểm tra kiến thức

1. Bạn build image bằng Docker trên laptop, nhưng cluster Kubernetes chỉ cài `containerd`. Cluster có thể chạy image đó không? Cần những điều kiện gì?
2. Vì sao `docker compose up -d` và `kubectl apply -f ...` có vẻ đều “bật ứng dụng”, nhưng tác động khác nhau khi một node bị mất?
3. Trong kiến trúc ECS trên Fargate, thành phần nào điều phối task, thành phần nào cung cấp compute?
4. Tại sao chuyển một API từ Docker Compose sang Cloud Run không đơn thuần là copy file `compose.yaml`?
5. Nếu ứng dụng có ba replica nhưng chỉ một database không backup, hệ thống đã đạt tính sẵn sàng cao chưa? Vì sao?

**Gợi ý đáp án:** (1) Có, nếu image/kiến trúc tương thích, node kéo được image và workload được cấu hình phù hợp; Docker Engine không bắt buộc ở node. (2) Compose phụ thuộc Docker environment đang chạy, còn Kubernetes có cơ chế đối soát trạng thái và đặt workload trên node còn khả dụng khi đáp ứng điều kiện. (3) ECS điều phối, Fargate cung cấp compute. (4) Cloud Run có tài nguyên khai báo, cách nhận request, network, identity, scaling và mô hình triển khai riêng. (5) Chưa; database là điểm lỗi đơn và nguy cơ mất dữ liệu nếu không có HA, backup và kế hoạch phục hồi.

**Kết nối với các phần học tiếp theo:** Docker Engine cung cấp các thao tác build, image, container, network, volume và kiểm soát tài nguyên ở cấp host; Dockerfile/BuildKit giúp tạo artifact triển khai; Compose gom ứng dụng nhiều service. Khi yêu cầu mở rộng qua nhiều host hoặc giảm công vận hành hạ tầng, mới xét thêm orchestrator và các dịch vụ container được quản lý theo yêu cầu cụ thể.
