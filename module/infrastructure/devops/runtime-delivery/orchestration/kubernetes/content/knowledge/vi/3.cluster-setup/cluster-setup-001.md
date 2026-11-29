# Chuẩn bị kiến thức Linux, container, mạng và YAML cần cho thực hành Kubernetes

## Mục tiêu và phạm vi

Trước khi thiết lập một cụm Kubernetes hoặc triển khai workload, người học cần nhận diện được các lớp hệ thống mà Kubernetes sử dụng: **Linux** cung cấp tiến trình, hệ thống tệp, tài nguyên và cơ chế cô lập; **container** đóng gói ứng dụng để chạy; **mạng** kết nối node, Pod, Service và người dùng; **YAML** biểu diễn tài nguyên cùng trạng thái mong muốn để Kubernetes điều phối.

Đây là nền tảng để tiếp tục học Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, rồi thực hành triển khai, cập nhật, giám sát và khắc phục sự cố trên cluster một cách an toàn.

Sau bài này, bạn có thể:

1. Đọc thông tin một máy Linux, kiểm tra tiến trình/dịch vụ, CPU, RAM, đĩa và log cơ bản.
2. Phân biệt image, container, container runtime, Pod và vai trò của các tính năng cô lập trong nhân Linux.
3. Giải thích IP, port, DNS, CIDR, định tuyến và đường đi kết nối giữa Pod với Service.
4. Đọc và tự viết một manifest YAML hợp lệ, phân biệt *apiVersion*, *kind*, *metadata*, *spec*, *status*.
5. Thực hiện một bài kiểm tra trước khi tạo cluster và dùng công cụ Kubernetes để quan sát lỗi theo từng lớp.

**Điều kiện thực hành:** dùng máy Linux/VM hoặc môi trường lab có quyền phù hợp; phần cuối cần thêm một cluster Kubernetes thử nghiệm và *kubectl*. Không cần quyền quản trị trên môi trường production để hoàn thành phần kiến thức nền.

## 1. Bản đồ từ hệ điều hành đến workload Kubernetes

~~~mermaid
flowchart TB
    U["Người dùng / CI-CD<br/>kubectl, manifest YAML"]
    A["Kubernetes API<br/>ghi nhận desired state"]
    C["Control plane<br/>controller và scheduler"]
    N["Worker node"]
    K["kubelet"]
    R["Container runtime<br/>qua CRI"]
    P["Pod: một hoặc nhiều container"]
    L["Linux kernel<br/>process, namespaces, cgroups, networking"]
    NET["CNI / DNS / Service dataplane<br/>kết nối workload"]
    U --> A
    A <--> C
    C --> N
    N --> K
    K --> R
    R --> P
    P --> L
    P <--> NET
~~~

Các khái niệm phải được tách bạch:

- **Node:** một máy vật lý hoặc máy ảo làm thành viên cluster; thường chạy kubelet và container runtime.
- **Container:** tiến trình ứng dụng chạy trong môi trường có cơ chế cô lập và giới hạn tài nguyên; container thường chia sẻ nhân Linux của host.
- **Pod:** đơn vị triển khai nhỏ nhất Kubernetes quản lý; container trong cùng Pod chia sẻ không gian mạng và có thể giao tiếp qua *localhost*.
- **Deployment:** khai báo cách duy trì và cập nhật một tập Pod qua ReplicaSet.
- **Service:** cung cấp địa chỉ/điểm truy cập ổn định đến các Pod phù hợp với selector; khả năng phục vụ còn phụ thuộc endpoint và readiness.
- **Kubernetes Namespace:** phạm vi logic cho nhiều đối tượng API. Khác với **Linux namespace**, là cơ chế nhân Linux cô lập tài nguyên của tiến trình.

Kubernetes áp dụng mô hình **trạng thái mong muốn**: manifest mô tả mục tiêu, còn scheduler, controller và kubelet phối hợp làm trạng thái quan sát tiến gần mục tiêu. Vì vậy, khi một Pod chưa Ready, hãy tìm nguyên nhân ở lớp tương ứng thay vì chỉ gửi lại lệnh *apply*.

## 2. Linux: các thao tác cần biết trước khi làm việc với node

### 2.1. Shell, quyền truy cập và hệ thống tệp

Các thao tác cơ bản nên thực hiện được:

| Kiến thức | Lệnh ví dụ | Mục đích |
|---|---|---|
| Nhận diện môi trường | *pwd*, *whoami*, *id*, *uname -r* | Biết thư mục hiện tại, danh tính, nhóm và phiên bản kernel. |
| Xem thông tin hệ điều hành | *cat /etc/os-release* | Phân biệt bản phân phối Linux và cơ chế quản lý gói. |
| Duyệt tệp và xem quyền | *ls -la*, *stat ten-tep*, *cat ten-tep* | Hiểu owner/group và các bit *rwx*. |
| Tìm và lọc nội dung | *find*, *grep*, *less*, *tail* | Lần tìm cấu hình và log. |
| Thống kê tài nguyên | *free -h*, *df -h*, *lsblk* | Kiểm tra RAM, dung lượng và ổ đĩa. |
| Xem tiến trình | *ps aux*, *top* | Phân tích tiến trình tiêu thụ CPU/RAM. |
| Xem dịch vụ | *systemctl status ten-dich-vu* | Kiểm tra dịch vụ khi host sử dụng systemd. |
| Xem log | *journalctl -u ten-dich-vu* | Đọc log của dịch vụ systemd. |

Ví dụ khảo sát một node Linux:

~~~bash
whoami
id
uname -r
cat /etc/os-release
free -h
df -h
lsblk
ip -br address
ip route
~~~

Hãy tự trả lời: máy đang dùng hệ điều hành gì, có bao nhiêu RAM còn khả dụng, phân vùng chứa dữ liệu còn bao nhiêu dung lượng, địa chỉ IP nào thuộc giao diện mạng chính và default route đi qua đâu?

**Quyền Linux:** người dùng thường có thể đọc thông tin cơ bản, nhưng thay đổi dịch vụ, mạng, firewall hoặc thư mục hệ thống cần quyền quản trị. *sudo* nâng quyền cho một lệnh, vì vậy chỉ dùng khi thật sự cần và đã hiểu tác động. Cấu hình *kubeconfig* có thể chứa chứng thư, khóa hoặc token; không đăng công khai tệp này hay log lộ credential.

### 2.2. Tiến trình, systemd và log

Trên node Kubernetes cài theo mô hình truyền thống, *kubelet* chạy như một dịch vụ host, còn các container được runtime quản lý. Tùy bản phân phối và cách cài, thành phần hoặc tên dịch vụ có thể khác.

~~~bash
# Chỉ có ý nghĩa trên máy có cài kubelet và dùng systemd
systemctl status kubelet
systemctl status containerd

# Xem log khi được cấp quyền truy cập
journalctl -u kubelet --since "15 minutes ago" --no-pager
~~~

Khi kubelet không hoạt động, câu hỏi cần kiểm tra là dịch vụ có đang chạy không, có lỗi kết nối API server không, container runtime có sẵn sàng không và máy có thiếu tài nguyên không. Không nên khởi động lại hàng loạt dịch vụ khi chưa hiểu log lỗi.

### 2.3. Tài nguyên và các cơ chế Linux đứng sau container

Hai khả năng của nhân Linux đóng vai trò quan trọng:

- **Namespaces** cô lập góc nhìn của tiến trình đối với PID, mạng, mount, hostname, người dùng... Tùy cấu hình, container có thể không nhìn thấy toàn bộ tiến trình hay giao diện mạng của host.
- **cgroups** theo dõi và giới hạn tài nguyên của một nhóm tiến trình, đặc biệt là CPU và bộ nhớ. Trong Kubernetes, *resources.requests* hỗ trợ quyết định scheduling; *resources.limits* ảnh hưởng cách runtime/kernel thực thi giới hạn khi được áp dụng. Request và limit là hai khái niệm khác nhau.

Ví dụ, CPU request *100m* nghĩa là 0,1 CPU; memory request *128Mi* tương ứng 128 mebibyte. Khi bộ nhớ chạm giới hạn, container có thể bị kết thúc do OOM; nếu node thiếu tài nguyên, scheduler có thể không bố trí được Pod và Pod ở trạng thái Pending.

Ổ đĩa cũng quan trọng: image/container layers, log và dữ liệu tạm tiêu thụ dung lượng node. PersistentVolume cung cấp cách gắn lưu trữ cho workload nhưng không có nghĩa dữ liệu ứng dụng được lưu trong etcd.

### 2.4. Các điều kiện host cần kiểm tra trước khi dựng cluster

Trước một bài thực hành với *kubeadm*, *kind* hay *minikube*, hãy xác định:

- CPU, RAM, dung lượng đĩa và khả năng kết nối mạng phù hợp quy mô bài lab.
- Phiên bản Linux/kernel, kiến trúc CPU và khả năng chạy container/ảo hóa tương ứng với công cụ đã chọn.
- Hostname, địa chỉ IP, phân giải DNS và đồng bộ thời gian đáng tin cậy.
- Runtime và driver được hỗ trợ; với *kubeadm*, kiểm tra container runtime tương thích CRI và cấu hình kubelet.
- Cơ chế firewall và các cổng cần thiết theo **đúng** công cụ triển khai, network plugin và chính sách mạng.
- Phương án swap và cgroups theo phiên bản Kubernetes/kubelet đang sử dụng. Không áp dụng máy móc quy tắc cũ “mọi cluster luôn phải tắt swap”: khả năng sử dụng swap phụ thuộc cấu hình và phiên bản.

Không tự thay đổi iptables, sysctl, swap hoặc vô hiệu hóa firewall trên một máy dùng chung chỉ để “cho lab chạy được”. Trước hết đọc yêu cầu của công cụ triển khai và xác minh nguyên nhân.

## 3. Container: từ image đến tiến trình được quản lý

### 3.1. Image, registry, container và runtime

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Image | Gói bất biến theo nội dung, chứa filesystem và metadata cần chạy ứng dụng; thường được phân phối theo các layer. | Image Nginx trên registry. |
| Registry | Dịch vụ lưu trữ/phân phối image. | Registry nội bộ hoặc registry công khai. |
| Container | Một thể hiện đang chạy hoặc đã dừng được tạo từ image, với phần trạng thái ghi riêng. | Tiến trình Nginx đang phục vụ HTTP. |
| Container runtime | Thành phần quản lý vòng đời container và phối hợp với kernel. | containerd, CRI-O, runtime cấp thấp như runc. |
| CRI | Giao diện Kubernetes dùng để kubelet giao tiếp với runtime. | Kubelet làm việc với containerd qua CRI. |

~~~mermaid
flowchart LR
    D["Nguồn ứng dụng + Dockerfile"]
    I["Build thành image"]
    G["Registry"]
    K["Kubelet"]
    R["Runtime (CRI)"]
    P["Container trong Pod"]
    D --> I --> G
    G -->|"pull"| R
    K -->|"yêu cầu tạo / dừng"| R
    R --> P
~~~

Kubernetes hiện đại giao tiếp với runtime qua CRI; **không nên mặc định mọi node phải có Docker Engine** hoặc cho rằng lệnh *docker ps* sẽ hiện đầy đủ Pod khi node sử dụng containerd. Trên node do bạn quản trị, *crictl* có thể giúp chẩn đoán CRI nếu được cấu hình; trên cluster quản lý, nên bắt đầu với Kubernetes API.

### 3.2. Đọc Dockerfile ở mức nền tảng

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
USER 10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
~~~

Ý nghĩa:

- *FROM* chọn image nền; *WORKDIR* đặt thư mục làm việc; *COPY* đưa tệp vào image.
- *USER* chọn danh tính chạy tiến trình. Môi trường production nên tránh chạy root khi không cần.
- *CMD* khai báo lệnh mặc định; ứng dụng cần tồn tại trong image và thực sự khởi động được.
- *EXPOSE* là metadata mô tả cổng ứng dụng thường lắng nghe, **không tự công bố cổng lên host**.

Đây là ví dụ đọc Dockerfile, không phải ứng dụng hoàn chỉnh: cần có tệp *app.py* thực sự lắng nghe trên cổng 8080. Trong workload thật, cần quan tâm quản lý secret, image provenance, quét lỗ hổng, quyền filesystem và tag/digest rõ ràng.

### 3.3. Phân biệt thao tác local và thao tác trên cluster

Trên máy thực hành có Docker Engine, các lệnh sau giúp hiểu vòng đời container độc lập với Kubernetes:

~~~bash
docker image ls
docker run --rm --name web-demo -d -p 127.0.0.1:8080:80 nginx:stable
docker ps
curl -I http://127.0.0.1:8080/
docker logs web-demo
docker stop web-demo
~~~

Nếu Docker chưa được cài hoặc không có quyền dùng daemon, bỏ qua bài thử này. Cổng 8080 phải chưa bị chiếm; phép ánh xạ *-p 127.0.0.1:8080:80* chỉ xuất bản lên loopback host để giảm phạm vi truy cập.

Với Kubernetes, quá trình tương ứng diễn ra qua manifest Pod/Deployment, kubelet và runtime. Khi debug một ứng dụng, cần phân biệt ba trạng thái:

- **ImagePullBackOff:** kubelet chưa kéo được image (tên/tag, registry, chứng thực hoặc kết nối).
- **CrashLoopBackOff:** container đã được thử khởi chạy nhưng tiến trình thất bại lặp lại; xem log và cấu hình, không kết luận lỗi mạng ngay.
- **Running nhưng chưa Ready:** tiến trình container có thể vẫn chạy nhưng readiness probe hoặc điều kiện sẵn sàng chưa đạt.

### 3.4. Những điều khác nhau giữa Pod và container

Một Pod có thể chứa một container chính và các container hỗ trợ. Container trong cùng Pod thường có chung IP và network namespace, vì vậy nếu hai container cùng lắng nghe một cổng TCP trên cùng IP, chúng có thể xung đột cổng. Chúng có thể dùng *localhost* để gọi nhau, nhưng hai Pod khác nhau **không** dùng *localhost* để giao tiếp với nhau.

Pod có vòng đời riêng; khi Pod bị thay thế, địa chỉ IP của Pod mới có thể khác. Ứng dụng cần liên lạc ổn định với một nhóm Pod nên dùng Service thay vì hard-code Pod IP.

## 4. Mạng: kiến thức tối thiểu để hiểu Pod và Service

### 4.1. IP, subnet, CIDR, gateway và routing

Địa chỉ IP nhận diện một giao diện ở lớp mạng. Prefix CIDR xác định phần mạng, ví dụ:

| Ví dụ | Cách đọc |
|---|---|
| 192.168.56.10/24 | Một địa chỉ thuộc mạng 192.168.56.0/24. |
| 10.244.0.0/16 | Một dải thường được chọn làm ví dụ cho mạng Pod; không phải giá trị mặc định chung của Kubernetes. |
| 10.96.0.0/12 | Một dải ví dụ thường gặp cho Service; cấu hình thực tế có thể khác. |
| 127.0.0.1 | Loopback của network namespace đang chạy lệnh; trong container không mặc nhiên là host. |

Trên Linux:

~~~bash
ip -br address     # IP gắn với giao diện
ip route           # bảng định tuyến, gồm default route
ss -lnt            # các TCP port đang lắng nghe
getent hosts localhost
~~~

**Gateway** là điểm chuyển tiếp khi đích nằm ngoài subnet trực tiếp. **Routing** quyết định gói tin đi qua giao diện hoặc next hop nào. **NAT** có thể biến đổi địa chỉ/port khi lưu lượng đi qua một điểm chuyển tiếp; đó là cơ chế thường gặp ở các lớp ra/vào mạng và một số cách triển khai Service.

Khi lên kế hoạch dựng cluster, mạng node, Pod CIDR, Service CIDR và các mạng công ty/VPN phải được chọn để tránh xung đột hoặc chồng lấn gây định tuyến mơ hồ. Dải Pod/Service cụ thể phụ thuộc CNI và cách thiết lập cluster, không phải thông số cố định cho mọi môi trường.

### 4.2. TCP, UDP, port và cách tìm lỗi

IP xác định đích mạng; **port** giúp hướng lưu lượng tới dịch vụ. TCP hỗ trợ kết nối có trạng thái và truyền tin đáng tin cậy; UDP không có cơ chế đảm bảo tương tự ở lớp transport. HTTP có thể chạy qua nhiều transport/protocol stack khác nhau; HTTPS thường bảo vệ bằng TLS.

Khi một ứng dụng “không truy cập được”, hỏi lần lượt:

1. Tên miền có phân giải được IP không (*DNS*)?
2. IP đích có tuyến đường đi đến được không (*routing* và network policies/firewall)?
3. Dịch vụ có lắng nghe trên địa chỉ/port phù hợp không (*bind* và *listen*)?
4. Kết nối có được thiết lập không, TLS có hợp lệ không?
5. Ứng dụng trả HTTP status gì, có lỗi backend hoặc readiness không?

Ví dụ các lệnh thăm dò trên một máy đã có công cụ:

~~~bash
getent hosts example.com
ip route get 1.1.1.1
ss -lnt
curl -v --max-time 5 https://example.com/
~~~

Kết quả phụ thuộc mạng lab. Lệnh *curl* lỗi có thể phản ánh proxy, DNS, TLS, kết nối hoặc HTTP; cần đọc thông báo cụ thể. Không nên tự động diễn giải mọi timeout là “Kubernetes bị lỗi”.

### 4.3. Mạng Kubernetes: Pod, CNI, DNS, Service

Các lớp quan trọng:

- **Node network:** các máy control-plane/worker cần giao tiếp theo yêu cầu của mô hình triển khai.
- **Pod network:** các Pod nhận IP từ cấu hình networking của cluster. **CNI plugin** thiết lập phần mạng cho Pod; chi tiết định tuyến/overlay và khả năng NetworkPolicy phụ thuộc plugin.
- **Service:** thường cung cấp ClusterIP và cổng ảo để các client kết nối tới các Pod backend phù hợp; dataplane có thể do kube-proxy hoặc giải pháp khác thực thi.
- **EndpointSlice:** ghi các endpoint được Service sử dụng; khi selector sai hoặc backend chưa đủ điều kiện nhận lưu lượng, Service có thể không có endpoint khả dụng.
- **DNS:** dịch vụ DNS của cluster (thường là CoreDNS) giúp phân giải tên Service, ví dụ *web.foundations-lab.svc.cluster.local*.
- **Ingress/Gateway/LoadBalancer/NodePort:** các cơ chế đưa lưu lượng từ bên ngoài tới ứng dụng, với cấu hình và hạ tầng bổ sung tùy loại. Không đồng nhất ClusterIP với IP truy cập từ Internet.

~~~mermaid
flowchart LR
    C["Pod client<br/>DNS lookup: web"]
    DNS["DNS cluster<br/>web.foundations-lab.svc.cluster.local"]
    S["Service web<br/>ClusterIP:80"]
    E["EndpointSlice"]
    P1["Pod web-1:80"]
    P2["Pod web-2:80"]
    C -.->|"truy vấn tên"| DNS
    DNS -.->|"trả về Service IP"| C
    C -->|"HTTP tới Service IP:80"| S
    E -.->|"các backend"| S
    S --> P1
    S --> P2
~~~

Ví dụ một Service *web* trong namespace *foundations-lab* có thể được truy cập bằng tên ngắn *web* từ Pod cùng namespace; từ namespace khác thường dùng *web.foundations-lab* hoặc FQDN phù hợp. Một Pod khác không thể gọi ứng dụng bằng *localhost:80* trừ khi ứng dụng nằm ngay trong network namespace của Pod đó.

### 4.4. Ba kiểu cổng dễ nhầm lẫn

| Trường hoặc khái niệm | Nói về điều gì? |
|---|---|
| *containerPort* trong Pod spec | Khai báo cổng dự kiến container dùng; không tự công bố cổng ra ngoài cluster. |
| *port* trong Service | Cổng client gọi trên địa chỉ Service. |
| *targetPort* trong Service | Cổng đích trên Pod backend (hoặc tên port được khai báo). |

Ví dụ Service nhận TCP trên cổng 80 và chuyển tới cổng 8080 của Pod thì *port: 80*, *targetPort: 8080*. Một Deployment có *containerPort: 8080* chỉ mô tả cổng container, không tự tạo Service.

## 5. YAML: cách khai báo tài nguyên để Kubernetes hiểu đúng

### 5.1. Nguyên tắc cú pháp

YAML thể hiện cấu trúc theo **thụt lề bằng dấu cách**. Dùng nhất quán hai dấu cách mỗi cấp, tránh tab; dấu *-* tạo phần tử trong danh sách và dấu *:* ngăn khóa với giá trị.

~~~yaml
app:
  name: web
  replicas: 2
  enabled: true
  ports:
    - 80
    - 443
  tags:
    team: learning
    tier: frontend
  description: |
    Ứng dụng minh họa.
    Dòng thứ hai được giữ nguyên khi phân tích cú pháp.
~~~

Các lưu ý thực tế:

- *replicas: 2* là số; *enabled: true* là boolean; *"true"* là chuỗi. Field của Kubernetes có kiểu dữ liệu xác định, không thể thay tùy tiện.
- Nên đặt dấu ngoặc kép cho các giá trị chủ định là chuỗi mà YAML có thể hiểu nhầm, chẳng hạn *"yes"*, *"on"*, số có số 0 đầu hoặc biến môi trường mang giá trị boolean dạng chữ.
- Dùng *#* để ghi chú; dấu *---* tách nhiều tài liệu YAML trong cùng một file.
- YAML hợp lệ về cú pháp **chưa chắc hợp lệ với Kubernetes schema**: tên field sai, kiểu dữ liệu sai hoặc selector không khớp vẫn gây lỗi hoặc tạo workload không như mong đợi.

Ví dụ sai thường gặp:

~~~yaml
# SAI: labels nằm sai cấp thụt lề của metadata
metadata:
  name: web
labels:
  app: web
~~~

Để đặt label cho chính đối tượng, cần viết:

~~~yaml
metadata:
  name: web
  labels:
    app: web
~~~

### 5.2. Bộ khung đối tượng Kubernetes

Đa số manifest đối tượng Kubernetes có những trường sau:

| Trường | Vai trò |
|---|---|
| *apiVersion* | Nhóm API và phiên bản của loại đối tượng, ví dụ *apps/v1*. |
| *kind* | Loại đối tượng, ví dụ Deployment, Service, ConfigMap. |
| *metadata* | Tên, namespace, labels, annotations và thông tin định danh. |
| *spec* | Trạng thái mong muốn được khai báo. |
| *status* | Trạng thái quan sát do các thành phần Kubernetes cập nhật; thường không tự viết khi tạo tài nguyên. |

Labels là cặp khóa–giá trị để phân loại/nhóm đối tượng; Service và controller có thể dùng **selector** để chọn Pod. Namespace giúp phân nhóm tài nguyên API, nhưng không phải ranh giới bảo mật tuyệt đối nếu thiếu RBAC và chính sách phù hợp.

### 5.3. Manifest hoàn chỉnh: Deployment và Service

Ví dụ tạo hai Pod Nginx và một Service nội bộ. Trước khi áp dụng cần tạo namespace *foundations-lab*; bài lab phải chạy trên cluster thử nghiệm mà bạn có quyền thao tác.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: foundations-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: foundations-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

Đọc mối liên hệ trong manifest:

1. *Deployment.spec.replicas: 2* yêu cầu hai Pod, không khẳng định tức thời hai Pod đã Ready.
2. *spec.selector.matchLabels.app: web* phải khớp nhãn ở *spec.template.metadata.labels*. Với Deployment, selector không thể thay đổi tùy tiện sau khi tạo.
3. *Service.spec.selector.app: web* tìm Pod cùng namespace có nhãn phù hợp; nó không trỏ tới Deployment bằng tên.
4. *readinessProbe* cho biết ứng dụng đã sẵn sàng nhận lưu lượng hay chưa; ứng dụng có thể Running trước khi Ready.
5. *requests* giúp scheduler xét tài nguyên; *limits* ràng buộc mức dùng tài nguyên theo cơ chế của runtime/kernel. Đơn vị *m* dùng cho CPU, *Mi* dùng cho bộ nhớ.
6. Tag *nginx:stable* phù hợp để minh họa nhưng có thể trỏ tới image khác theo thời gian. Với môi trường cần tái lập chặt chẽ, dùng phiên bản hoặc digest được kiểm soát.

## 6. Thực hành theo từng mức sẵn sàng

### Bài A — Kiểm tra host, không cần cluster

Trên một máy Linux mà bạn được phép kiểm tra:

~~~bash
cat /etc/os-release
uname -r
id
free -h
df -h
ip -br address
ip route
ss -lnt
~~~

Lập một bảng nhỏ ghi lại: bản phân phối/kernel, quyền hiện tại, RAM khả dụng, dung lượng đĩa trống, IP chính, default gateway và các port đang lắng nghe. Nếu một lệnh không có sẵn, tìm công cụ tương đương trên bản phân phối đó; không cần thay đổi cấu hình máy.

### Bài B — Quan sát DNS và HTTP, không cần cluster

~~~bash
getent hosts example.com
curl -I --max-time 5 https://example.com/
~~~

Đặt câu hỏi: nếu *getent* không trả địa chỉ thì nhóm lỗi nào cần kiểm tra? Nếu có IP nhưng kết nối HTTPS thất bại thì cần xem tiếp routing, proxy, firewall, TLS hay dịch vụ đích? Nếu HTTP trả 403/404, kết nối mạng có nhất thiết lỗi không?

### Bài C — Đọc và triển khai YAML trên cluster lab

**Chuẩn bị:** đã có kubeconfig phù hợp, *kubectl* và một cluster dùng cho học tập. Lưu manifest ở mục 5.3 vào file *web.yaml* trên máy thực hành.

Trước khi tạo tài nguyên, xác nhận đang kết nối đúng cluster:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps --namespace=foundations-lab
~~~

Lệnh kiểm tra quyền với namespace chưa tồn tại có thể chỉ mang tính tham khảo và phụ thuộc chính sách cluster; nếu thiếu quyền, nhờ quản trị viên cấp namespace lab sẵn hoặc thực hành trong namespace được cho phép.

Nếu có quyền tạo namespace:

~~~bash
kubectl create namespace foundations-lab
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n foundations-lab get deployments,pods,services -o wide
kubectl -n foundations-lab rollout status deployment/web
~~~

*kubectl diff* có thể trả mã thoát khác 0 khi phát hiện khác biệt; đó không nhất thiết là lỗi thực thi. Với một số môi trường, lệnh *diff* cần quyền truy cập API và quyền tương ứng. Nếu Pod chưa Ready, xem *kubectl describe pod* và *kubectl get events* trước khi thay cấu hình.

Quan sát rõ labels, selector và endpoint:

~~~bash
kubectl -n foundations-lab get pods --show-labels
kubectl -n foundations-lab get service web -o yaml
kubectl -n foundations-lab get endpointslices -l kubernetes.io/service-name=web
kubectl -n foundations-lab describe deployment web
~~~

Một Service *ClusterIP* thường không truy cập được trực tiếp từ Internet. Để thử cục bộ, trên máy có *kubectl* chạy:

~~~bash
# Terminal 1: giữ lệnh này chạy
kubectl -n foundations-lab port-forward service/web 8080:80

# Terminal 2:
curl -I http://127.0.0.1:8080/
~~~

Nếu cổng 8080 đã bị chiếm, thay bằng cổng local khác. Lệnh *port-forward* yêu cầu API server và một Pod backend phù hợp có thể truy cập được; nó phục vụ chẩn đoán/lab, không thay thế cơ chế công bố dịch vụ production.

Thử thay đổi trạng thái mong muốn:

~~~bash
kubectl -n foundations-lab scale deployment/web --replicas=3
kubectl -n foundations-lab rollout status deployment/web
kubectl -n foundations-lab get pods
kubectl -n foundations-lab get deployment web -o yaml
~~~

So sánh *spec.replicas* và *status.readyReplicas*. Nếu không đạt ba replica, hãy đọc lý do Pending/NotReady trước. Khi xong, dừng *port-forward* bằng Ctrl+C, rồi xóa riêng namespace lab nếu chính bạn đã tạo và không có workload nào khác cần giữ:

~~~bash
kubectl delete namespace foundations-lab
~~~

## 7. Quy trình chẩn đoán nhanh theo lớp

Một lỗi hiển thị ở Kubernetes có thể bắt nguồn từ Linux, image, runtime, mạng, YAML hoặc quyền API.

| Triệu chứng | Lớp kiểm tra đầu tiên | Lệnh/quan sát gợi ý |
|---|---|---|
| Không gọi được *kubectl* hoặc không tới API server | kubeconfig, context, mạng, TLS, API server | *kubectl config current-context*, *kubectl cluster-info* |
| Không tạo/sửa được object dù API có phản hồi | RBAC, admission, schema | *kubectl auth can-i*, thông báo từ *kubectl apply* |
| Pod Pending | Scheduling, requests, taints, volume | *kubectl describe pod*, sự kiện gần nhất |
| ImagePullBackOff | Image/registry/DNS/chứng thực | *kubectl describe pod*, tên image, imagePullSecrets |
| CrashLoopBackOff | Tiến trình ứng dụng, lệnh khởi động, cấu hình, probe | *kubectl logs POD*, *kubectl logs POD --previous*, *kubectl describe pod* |
| Container Running nhưng Pod chưa Ready | Readiness probe, ứng dụng, phụ thuộc | *kubectl describe pod*, log ứng dụng |
| Service không chuyển lưu lượng tới Pod | Selector, EndpointSlice, readiness, targetPort, NetworkPolicy/CNI | *kubectl get pods --show-labels*, *kubectl get endpointslices*, kiểm tra port |
| Node NotReady | Kubelet, runtime, tài nguyên hoặc mạng node | *kubectl describe node*; nếu có quyền, xem *journalctl -u kubelet* |

Khi debug, đi từ **thông báo lỗi cụ thể → tài nguyên Kubernetes → node/runtime → mạng và ứng dụng**. Giữ lại lệnh đã chạy, thời điểm và các thông điệp lỗi liên quan; tránh đăng credentials hoặc toàn bộ cấu hình nhạy cảm.

## 8. Checklist sẵn sàng cho các bài thiết lập cluster

Trước bài lab tiếp theo, bạn nên tự kiểm tra:

- [ ] Tôi biết cách xác định Linux distribution, phiên bản kernel, CPU/RAM/đĩa và quyền của mình.
- [ ] Tôi phân biệt Linux namespace, cgroups và Kubernetes Namespace.
- [ ] Tôi hiểu image khác container, container khác Pod, và kubelet làm việc với runtime qua CRI.
- [ ] Tôi đọc được IP, subnet/CIDR, default route, DNS, TCP port; hiểu *localhost* là theo network namespace.
- [ ] Tôi biết Pod IP có thể thay đổi, Service cung cấp điểm truy cập ổn định và selector phải khớp nhãn Pod.
- [ ] Tôi đọc được YAML với *apiVersion*, *kind*, *metadata*, *spec*; biết *status* là trạng thái quan sát và kiểm tra đúng kiểu dữ liệu/thụt lề.
- [ ] Tôi xác nhận *kubectl current-context* và namespace trước khi chạy lệnh tạo/xóa.
- [ ] Tôi biết bắt đầu từ *get*, *describe*, *logs*, *events* để chẩn đoán, thay vì chỉnh cấu hình mù quáng.

### Tự kiểm tra

1. Tại sao hai container trong cùng Pod có thể giao tiếp qua *localhost*, còn hai Pod trên cùng node không thể mặc định làm như vậy?
2. Một Deployment yêu cầu bốn replica nhưng chỉ hai Pod Ready. Số nào là trạng thái mong muốn, số nào là trạng thái quan sát, và cần kiểm tra lớp nào trước?
3. Một Service trên port 80 tới Pod chạy ứng dụng trên port 8080 cần khai báo *port* và *targetPort* thế nào? Vì sao chỉ có *containerPort* chưa đủ?
4. *kubectl* báo Forbidden khi tạo Deployment. Đây là dấu hiệu của lỗi YAML, lỗi mạng hay có thể là lỗi phân quyền nào? Bạn dùng lệnh nào để xác nhận?
5. Pod ở ImagePullBackOff khác CrashLoopBackOff ở giai đoạn nào trong vòng đời container?
6. Vì sao cần xem *kubectl config current-context* trước khi dùng *kubectl delete*? Điều gì có thể xảy ra khi hai mạng có CIDR chồng lấn?

**Tóm lược:** Linux là lớp thực thi; container là cách đóng gói và chạy ứng dụng; mạng tạo đường đi giữa các workload; YAML biểu diễn trạng thái mong muốn. Nắm bốn nền tảng này giúp người học dựng cluster có kiểm soát, triển khai/cập nhật workload đúng cách và khoanh vùng sự cố Kubernetes theo bằng chứng.
