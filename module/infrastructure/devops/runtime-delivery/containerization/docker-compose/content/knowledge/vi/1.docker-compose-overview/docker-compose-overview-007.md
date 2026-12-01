# Phân biệt Docker Compose với Docker Swarm và Kubernetes

Khi một ứng dụng có nhiều container, ta thường cần khai báo dịch vụ, kết nối mạng, lưu dữ liệu, cấp cấu hình và biết khi nào từng thành phần sẵn sàng. **Docker Compose**, **Docker Swarm** và **Kubernetes** đều hỗ trợ một phần hoặc toàn bộ các nhu cầu đó, nhưng chúng giải quyết những bài toán vận hành ở các cấp độ khác nhau.

Trong module **DEVOPS_DOCKER_COMPOSE**, trọng tâm là dùng Docker Compose để khai báo và vận hành stack nhiều container có thể tái tạo cho phát triển và kiểm thử tích hợp. Hiểu ranh giới với Swarm và Kubernetes giúp chọn công cụ đúng, tránh kỳ vọng rằng một file `compose.yaml` tự động biến thành hệ thống điều phối production trên nhiều máy.

## 1. Ba công cụ giải quyết những câu hỏi nào?

- **Docker Compose**: *Làm thế nào khởi chạy và quản lý một ứng dụng gồm nhiều container thông qua một cấu hình thống nhất?* Compose CLI đọc file theo Compose Specification, tạo service, network, volume và điều khiển container qua Docker Engine mà CLI đang kết nối. Cách dùng thường gặp là một máy của lập trình viên, máy CI hoặc máy chủ đơn.
- **Docker Swarm**: *Làm thế nào duy trì các service với số bản sao mong muốn trên một cụm Docker Engine?* Swarm mode tích hợp trong Docker Engine, có manager, worker, scheduler, service, task, overlay network và cơ chế cập nhật bản sao.
- **Kubernetes**: *Làm thế nào khai báo và vận hành workload trên cụm máy với hệ thống điều phối và API phong phú?* Kubernetes sử dụng các đối tượng như Pod, Deployment, Service, ConfigMap, Secret, PersistentVolumeClaim; bộ điều khiển liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn.

```mermaid
flowchart TB
    A["Ứng dụng gồm nhiều container"] --> B{"Nhu cầu vận hành"}
    B -->|"Dựng stack trên một Docker Engine"| C["Docker Compose"]
    B -->|"Phân phối service trên cụm Docker Engine"| D["Docker Swarm"]
    B -->|"Điều phối cụm với API và hệ sinh thái mở rộng"| E["Kubernetes"]
    C --> F["Service, network, volume, healthcheck"]
    D --> G["Replica, scheduling, rolling update"]
    E --> H["Deployment, Service, probe, PVC, controller"]
```

**Điểm mấu chốt:** Compose là công cụ định nghĩa và chạy ứng dụng nhiều container; Swarm và Kubernetes là nền tảng **điều phối cụm**. Một stack Compose có thể phục vụ production đơn giản nếu chấp nhận giới hạn vận hành của một Docker Engine, nhưng Compose tự nó không tạo scheduler phân phối replica qua nhiều node.

## 2. Bảng so sánh nhanh

| Tiêu chí | Docker Compose | Docker Swarm | Kubernetes |
|---|---|---|---|
| Đơn vị khai báo | `services`, `networks`, `volumes`, `secrets` trong `compose.yaml` | Service/stack và cấu hình `deploy` | Các tài nguyên API: Pod, Deployment, Service, PVC, ... |
| Phạm vi chạy điển hình | Một Docker Engine tại một thời điểm | Cụm manager/worker dùng Docker Engine | Cụm có control plane và worker node |
| Khởi chạy | `docker compose up` | `docker stack deploy`, `docker service create` | `kubectl apply` hoặc công cụ triển khai tương ứng |
| Nhân bản service | Có thể tăng số container trên cùng Engine; cần lưu ý xung đột cổng/tài nguyên | Scheduler phân phối replica trên các node đủ điều kiện | Scheduler đặt Pod trên các node đủ điều kiện |
| Duy trì trạng thái mong muốn | Lệnh Compose quản lý vòng đời; chính sách restart của Docker Engine có thể khởi động lại container | Swarm manager đối chiếu replica và thay thế task lỗi | Controller liên tục đối chiếu trạng thái khai báo; kubelet quản lý container trong Pod |
| Mạng và khám phá dịch vụ | Network của Docker, DNS theo tên service | Overlay network và service discovery, có routing mesh | Service/DNS trong cụm; kết nối Pod qua CNI |
| Cập nhật ứng dụng | Thường chạy lại `docker compose up -d`; không có quy trình rollout cụm tích hợp như Swarm/K8s | Rolling update và rollback cấu hình ở mức service | Rolling update, rollout history/rollback ở mức Deployment |
| Dữ liệu bền vững | Named/bind volume trên Engine hoặc volume driver | Cần giải quyết nơi lưu dữ liệu khi task chuyển node | PVC, StorageClass/CSI; workload có trạng thái thường dùng StatefulSet |
| Độ phức tạp | Thấp, tiện cho dev và CI | Trung bình, phù hợp cụm Docker tương đối gọn | Cao hơn, nhiều API và thành phần vận hành |

Các công cụ có thể cùng tồn tại trong quy trình làm việc: đội phát triển dùng Compose ở máy cá nhân và CI, sau đó đóng gói image đưa lên Swarm hoặc Kubernetes. **Image có thể dùng lại; cấu hình triển khai không nhất thiết chuyển đổi một-một.**

## 3. Ví dụ Docker Compose: môi trường tích hợp có thể tái tạo

Giả sử cần một PostgreSQL cùng giao diện Adminer để kiểm tra dữ liệu. Tạo `compose.yaml` như sau:

```yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - lab
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

  adminer:
    image: adminer:4
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - lab

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data:

networks:
  lab:
```

Trước khi chạy, tạo file `secrets/db_password.txt` chứa một mật khẩu đủ mạnh (một dòng), giữ file này ngoài Git. File phải tồn tại tại đường dẫn tương đối tính từ `compose.yaml`. Đây là **secret dạng file được Compose mount vào container**, không phải kho bí mật được mã hóa tự động trên máy chủ.

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs -f db
```

Nhấn `Ctrl+C` để ngừng theo dõi log (container vẫn chạy). Truy cập `http://localhost:8080`, nhập user `demo`, database `demo` và mật khẩu vừa tạo; server trong Adminer là `db`. Sau khi thử nghiệm:

```bash
docker compose down
```

Trong ví dụ này:

1. **Service** `db` và `adminer` được mô tả cùng một nơi; `docker compose up` tạo container tương ứng.
2. **Network** `lab` cho phép Adminer kết nối PostgreSQL qua DNS nội bộ `db`, không cần công bố cổng PostgreSQL ra host.
3. **Volume** `db_data` lưu dữ liệu PostgreSQL khi container được tạo lại. `docker compose down` thông thường vẫn giữ named volume; **`docker compose down --volumes` sẽ xóa volume của dự án**, khiến dữ liệu thử nghiệm có thể mất.
4. **Biến môi trường** cấu hình database và điểm kết nối. `.env` thường dùng để thay thế biến trong Compose, còn `env_file`/`environment` đưa biến vào container; không nên xem `.env` là secret manager.
5. **Healthcheck** dùng `pg_isready` xác nhận PostgreSQL có thể nhận kết nối. `depends_on: condition: service_healthy` khiến Adminer chỉ được tạo/khởi chạy sau khi `db` đạt trạng thái healthy tại thời điểm khởi động. Điều này **không** đảm bảo DB luôn khỏe hoặc tự động khởi động lại Adminer khi kết nối hỏng về sau; ứng dụng vẫn cần retry/backoff.

Đây là kiểu stack rất phù hợp để học cách tái tạo môi trường, xử lý cấu hình, kiểm thử tích hợp và điều tra lỗi bằng `docker compose ps`, `docker compose logs`, `docker compose exec`.

## 4. Khi bài toán chuyển thành cụm: Docker Swarm

Giả sử một web service cần ba bản sao trên nhiều Docker host. Swarm cho phép khai báo số replica, chính sách cập nhật và mạng overlay. Ví dụ `stack.yml` dành cho Swarm:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 8080
        protocol: tcp
        mode: ingress
    networks:
      - frontend
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        order: start-first
      restart_policy:
        condition: on-failure

networks:
  frontend:
    driver: overlay
```

Trên node manager của một Swarm đã được thiết lập, chạy:

```bash
docker stack deploy -c stack.yml demo
docker stack services demo
docker service ps demo_web
```

Swarm manager tạo các **task** để đạt `replicas: 3` và có thể đặt chúng trên các node phù hợp. `update_config` giúp triển khai bản mới theo từng lượt; ingress routing mesh nhận kết nối trên cổng được công bố. Muốn chạy trên nhiều máy thật sự, phải có các node đã gia nhập Swarm, mạng liên node và image có thể pull từ các node đó.

**Đừng mặc định file Compose dùng cho local sẽ chạy nguyên vẹn bằng `docker stack deploy`:** Swarm stack deployment hỗ trợ tập tính năng khác Compose CLI. Đặc biệt, `build` không được thực thi để tạo image khi deploy stack; cần build/push image trước. `depends_on` không thiết lập thứ tự sẵn sàng trong Swarm. Các thiết lập `deploy` cũng có ngữ nghĩa phụ thuộc công cụ chạy; phải kiểm tra lệnh triển khai thực tế thay vì nhìn tên field rồi suy ra hành vi.

Swarm có **Docker secrets** do cụm quản lý và phân phối đến service được cấp quyền. Cơ chế đó khác với secret dạng file local trong Compose. Với database có volume, cần storage dùng được khi task được chuyển node; một named volume chỉ tồn tại trên một host không tự biến thành kho dữ liệu dùng chung cho cả Swarm.

## 5. Khi cần hệ sinh thái điều phối rộng hơn: Kubernetes

Kubernetes tách workload và điểm truy cập thành các tài nguyên. Ví dụ `web.yaml` triển khai ba Pod chạy Nginx cùng một Service nội bộ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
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
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Trên máy đã cấu hình `kubectl` truy cập cụm:

```bash
kubectl apply -f web.yaml
kubectl get deployments,pods,services
kubectl rollout status deployment/web
kubectl port-forward service/web 8080:80
```

Lệnh `port-forward` chạy trong terminal để kiểm thử `http://localhost:8080`; Service kiểu `ClusterIP` chỉ cung cấp điểm truy cập **bên trong cụm**. Muốn phục vụ người dùng bên ngoài cần thiết kế cách expose phù hợp như LoadBalancer hoặc Ingress/Gateway cùng thành phần hỗ trợ.

Kubernetes dùng Deployment controller để duy trì số Pod mong muốn, scheduler để chọn node và Service để định tuyến tới các Pod phù hợp. `readinessProbe` xác định thời điểm Pod được đưa vào tập endpoint nhận traffic. `livenessProbe` được dùng khi muốn kubelet khởi động lại container không còn hoạt động; `startupProbe` hữu ích cho ứng dụng cần nhiều thời gian khởi động. Một probe không thay thế toàn bộ logic retry và xử lý lỗi của ứng dụng.

Đối với stack có database, Kubernetes thường dùng **PersistentVolumeClaim (PVC)** cùng StorageClass/CSI phù hợp; workload có danh tính và dữ liệu bền vững thường được mô hình hóa qua **StatefulSet**. ConfigMap chứa cấu hình thông thường; Secret chứa dữ liệu nhạy cảm, nhưng dữ liệu Secret trong manifest/API không mặc nhiên được mã hóa đầu cuối. Cần chính sách truy cập và cấu hình mã hóa khi lưu trữ phù hợp.

## 6. Những khác biệt dễ gây lỗi khi chuyển môi trường

| Vấn đề | Compose local | Swarm/Kubernetes trên cụm | Hệ quả thực hành |
|---|---|---|---|
| **Phụ thuộc khi khởi động** | `depends_on` có thể chờ healthcheck ban đầu | Không nên dựa vào thứ tự khởi động service | Ứng dụng phải kết nối lại khi DB/cache chưa sẵn sàng hoặc tạm mất kết nối. |
| **Container/Pod bị lỗi** | Docker restart policy có thể khởi động lại trên host đó | Bộ điều phối cố duy trì số bản sao và có thể bố trí workload lên node phù hợp khác | Cần số replica, health signal và tài nguyên đáp ứng mục tiêu sẵn sàng. |
| **Mở cổng** | `ports: "127.0.0.1:8080:8080"` công bố cổng trên host | Swarm có publish/ingress; Kubernetes có Service và cơ chế expose riêng | Không suy ra một service trong cụm truy cập từ Internet chỉ vì có `containerPort`. |
| **Dữ liệu bền vững** | Named volume gắn với Engine hoặc driver | Scheduling có thể di chuyển workload giữa các node | Thiết kế storage, backup và phục hồi theo nơi workload thực sự chạy. |
| **Secrets** | File secret mount từ host; `.env` không phải kho bí mật | Swarm có secret store của cụm; Kubernetes có Secret và cơ chế bảo vệ cần cấu hình | Tránh commit mật khẩu, kiểm soát quyền và vòng đời secret ở từng nền tảng. |
| **Triển khai image** | Có thể `docker compose up --build` từ source local | Node cần truy cập được image đã build/push | Pipeline cần tạo và phân phối image, nên dùng tag/digest rõ ràng. |
| **Giám sát và xử lý sự cố** | `docker compose ps/logs/exec` | `docker service ps/logs` hoặc `kubectl describe/logs/events` | Cách tìm nguyên nhân lỗi thay đổi theo đối tượng quản lý. |

### Vì sao healthcheck và số replica không đồng nghĩa với khả năng chịu lỗi tuyệt đối?

Một service `healthy` vẫn có thể lỗi ở tầng nghiệp vụ hoặc phụ thuộc bên ngoài. Ba replica trên cùng một host vẫn có thể mất cùng lúc khi host hỏng. Ngay cả khi scheduler phân phối Pod/task trên nhiều node, còn phải xét tài nguyên, cách cập nhật, lưu trữ, database, cân bằng tải và chiến lược phục hồi. Trong bài thử nghiệm, hãy cố ý ngắt database hoặc dừng container để quan sát khả năng tự phục hồi thực tế thay vì chỉ nhìn cấu hình.

## 7. Chọn công cụ theo yêu cầu thực tế

**Chọn Docker Compose khi:**

- Cần dựng môi trường dev hoặc integration test giống nhau cho các thành viên và CI.
- Có vài service liên quan như API, DB, cache, message broker; muốn quản lý network, volume, biến môi trường, healthcheck trong một file.
- Triển khai trên một Docker Engine và chấp nhận tự quản lý backup, restart, cập nhật cũng như giới hạn sẵn sàng của host đó.

**Cân nhắc Docker Swarm khi:**

- Đã sử dụng Docker Engine và cần phân phối replica trên một cụm tương đối gọn.
- Muốn scheduler, overlay networking, rolling update và Docker secrets mà không cần toàn bộ hệ sinh thái Kubernetes.
- Đã có phương án cung cấp image, storage, mạng và theo dõi lỗi giữa các node.

**Cân nhắc Kubernetes khi:**

- Cần điều phối nhiều workload/nhóm dịch vụ với các chính sách triển khai, tài nguyên, truy cập và tích hợp phong phú.
- Cần các khả năng như autoscaling (khi cài đặt và cấu hình thành phần tương ứng), nhiều loại controller, chính sách placement và hệ sinh thái operator/observability.
- Đội ngũ có khả năng vận hành cụm hoặc chọn nền tảng Kubernetes được quản lý.

Không có quy tắc “lên production là bắt buộc dùng Kubernetes”. Lựa chọn phụ thuộc mức độ sẵn sàng cần đạt, số lượng máy và service, năng lực vận hành, ngân sách và chi phí phức tạp.

## 8. Bài thực hành ngắn và câu hỏi tự kiểm tra

Với stack Compose ở mục 3, hãy thử theo thứ tự:

1. Chạy `docker compose config --quiet`, rồi `docker compose up -d`; xem `docker compose ps` cho biết trạng thái `db` và `adminer`.
2. Truy cập Adminer, tạo một bảng và ghi một bản ghi; chạy `docker compose down` rồi `docker compose up -d` và xác nhận dữ liệu vẫn tồn tại trong volume `db_data`.
3. Xem log bằng `docker compose logs db`; tạm dừng hoặc khởi động lại `db` để kiểm tra tác động lên Adminer. Giải thích vì sao `depends_on` không thay thế retry khi đang chạy.
4. Trả lời: Nếu cần ba replica API chạy trên ba máy, chỉ thêm `deploy.replicas: 3` vào file Compose và chạy `docker compose up` đã giải quyết bài toán chưa? **Chưa**: cần nền tảng điều phối cụm, image được phân phối và kiến trúc mạng, storage thích hợp.
5. So sánh cách công bố cổng của `adminer` trong Compose với Service `ClusterIP` ở Kubernetes: tại sao hai cấu hình này có phạm vi truy cập khác nhau?

**Ghi nhớ:** Compose giúp **mô tả và tái tạo stack nhiều container**; Swarm giúp **điều phối service trên cụm Docker**; Kubernetes cung cấp **hệ thống điều phối cụm với API và controller phong phú**. Khi chuyển giữa chúng, cần thiết kế lại các khía cạnh scheduling, networking, persistent storage, secrets, healthcheck, rollout và cách xử lý lỗi theo đúng nền tảng đích.
