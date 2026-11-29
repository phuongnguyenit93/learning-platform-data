# Thiết kế control plane sẵn sàng cao và đường truy cập API

## 1. Control plane sẵn sàng cao giải quyết vấn đề gì?

Control plane là tập thành phần quyết định và điều hòa **trạng thái mong muốn (desired state)** của Kubernetes. Khi người vận hành cập nhật Deployment, kube-scheduler chọn Node cho Pod mới, controller điều chỉnh replica, kubelet báo trạng thái Node hoặc HPA thay đổi số replica, các hoạt động này đều phụ thuộc vào Kubernetes API ở những mức độ khác nhau.

Nếu chỉ có một máy control plane và máy đó ngừng hoạt động, Kubernetes API có thể không còn truy cập được. Các container đang chạy trên worker **không nhất thiết dừng ngay**, nhưng những thao tác cần control plane như tạo Pod mới, scheduling, cập nhật cấu hình và điều hòa đối tượng có thể gián đoạn. Một hệ thống phục vụ người dùng có thể tạm duy trì lưu lượng nhưng mất khả năng khôi phục khi Pod hoặc Node khác gặp lỗi.

Trong chương **Vận hành control plane** của mô-đun Kubernetes, trọng tâm là thiết kế đường điều khiển có thể chịu lỗi và vận hành an toàn, bảo đảm các thành phần điều phối vẫn có khả năng thực hiện trạng thái mong muốn khi hạ tầng thay đổi hoặc một thành phần bị sự cố.

**High availability (HA)** nhằm tránh để sự cố của *một thành phần đơn lẻ* khiến toàn bộ đường điều khiển mất khả dụng. Một thiết kế HA tốt phải xét đồng thời:

- **Đường truy cập API ổn định:** `kubectl`, kubelet, controller và automation có endpoint nhất quán khi một API Server hỏng.
- **Nhiều bản sao API Server:** còn đủ backend sẵn sàng để tiếp nhận request và watch.
- **Độ bền và quorum của etcd:** dữ liệu trạng thái Kubernetes còn có thể đọc/ghi khi mất một thành viên trong phạm vi thiết kế.
- **Controller và scheduler tiếp tục làm việc:** cơ chế leader election giúp bản còn sống đảm nhận vai trò điều khiển.
- **Vùng lỗi độc lập:** mất một máy, một zone hoặc một thành phần mạng không được làm sập mọi bản sao cùng lúc.
- **Khả năng vận hành an toàn:** backup, nâng cấp tuần tự, giám sát, diễn tập failover và kiểm soát chứng chỉ/truy cập.

**Mục tiêu bài học:** thiết kế kiến trúc HA phù hợp với kubeadm và môi trường managed Kubernetes; hiểu luồng request tới API, quorum etcd và leader election; phân tích các kịch bản lỗi, kiểm tra sức khỏe bằng công cụ đọc dữ liệu và lập kế hoạch kiểm chứng failover mà không tạo rủi ro không cần thiết cho production.

## 2. Nhìn đúng trách nhiệm của các thành phần

### 2.1. Control plane và đường dữ liệu workload

| Thành phần | Vai trò | Điều gì xảy ra khi mất khả dụng? |
| --- | --- | --- |
| **kube-apiserver** | Cổng giao tiếp Kubernetes API; xử lý xác thực, phân quyền, admission và truy cập trạng thái | Client không thể thao tác với API qua backend đó |
| **etcd** | Kho khóa–giá trị nhất quán lưu dữ liệu trạng thái API | Mất quorum có thể làm API không còn thực hiện được các thao tác cần etcd |
| **kube-controller-manager** | Chạy nhiều vòng lặp điều khiển để tiến về desired state | Khi chưa có leader hoạt động, các vòng điều khiển liên quan bị gián đoạn |
| **kube-scheduler** | Tìm Node phù hợp cho Pod chưa được gán | Pod mới có thể tiếp tục chờ scheduling |
| **Cloud controller manager** (nếu dùng) | Đồng bộ tài nguyên cloud, node/load balancer/route theo khả năng nền tảng | Các vòng điều khiển cloud tương ứng có thể chậm hoặc gián đoạn |
| **Load balancer / API endpoint** | Phân phối kết nối client đến API Server có thể sử dụng | Nếu bản thân endpoint là điểm lỗi duy nhất, nhiều API Server vẫn không giúp client kết nối |

Các Pod đã chạy trên worker do kubelet và runtime duy trì. **HA của control plane không đồng nghĩa HA của ứng dụng**: workload vẫn cần replica, readiness, topology spread, Service routing, storage và cơ chế phục hồi riêng. Ngược lại, một ứng dụng nhiều replica vẫn khó tự phục hồi khi control plane không thể cấp phát Pod mới.

### 2.2. API Server có thể hoạt động song song; scheduler/controller bầu leader

Nhiều bản sao **kube-apiserver** có thể cùng phục vụ request tại một thời điểm. Chúng không cần một API Server "leader" duy nhất để nhận HTTP request. Vì vậy, API Server thường được đặt sau một load balancer có health check phù hợp.

Ngược lại, nhiều bản sao **kube-scheduler** và **kube-controller-manager** thường dùng **leader election** dựa trên đối tượng coordination `Lease` để tại một thời điểm chỉ bản chủ động của mỗi nhóm thực hiện công việc điều khiển tương ứng. Khi leader mất, bản khác có thể tiếp quản sau một khoảng thời gian phát hiện và bầu chọn. Việc chuyển leader không bảo đảm hoàn toàn không có độ trễ.

Không được nhầm cơ chế leader election của controller/scheduler với **quorum Raft của etcd**. etcd cần đa số thành viên để thống nhất và ghi trạng thái, còn controller/scheduler cần một leader hợp lệ để thực hiện tác vụ.

## 3. Một request đi qua control plane như thế nào?

Ví dụ người vận hành chạy `kubectl apply` để cập nhật một Deployment.

```mermaid
flowchart LR
    CLI["kubectl / GitOps / kubelet<br/>/ automation"] --> DNS["DNS: api.k8s.example.internal"]
    DNS --> LB["API load balancer<br/>VIP / managed endpoint"]
    LB --> A1["kube-apiserver 1"]
    LB --> A2["kube-apiserver 2"]
    LB --> A3["kube-apiserver 3"]
    A1 <--> E["etcd quorum"]
    A2 <--> E
    A3 <--> E
    A1 -. "Watch / API" .-> CM["Controller manager"]
    A2 -. "Watch / API" .-> SC["Scheduler"]
```

Luồng khái niệm:

1. `kubectl` đọc `clusters[].cluster.server` từ kubeconfig, ví dụ `https://api.k8s.example.internal:6443`.
2. DNS và network dẫn kết nối tới **địa chỉ ổn định**; load balancer chọn API Server backend có thể phục vụ.
3. API Server xác thực danh tính client, kiểm tra authorization/admission rồi xử lý request. Các thao tác thay đổi trạng thái được ghi vào etcd khi phù hợp.
4. Controller/scheduler quan sát thay đổi qua Kubernetes API và điều hòa Deployment, ReplicaSet, Pod.
5. Kubelet trên worker quan sát Pod được gán qua API rồi yêu cầu container runtime triển khai; status được cập nhật lại.

Đường đi thực tế có thể qua private endpoint, proxy hoặc hạ tầng mạng của cloud provider. Trong một cluster managed, người dùng thường chỉ thấy endpoint ổn định, còn bản sao API Server, load balancer và etcd được nhà cung cấp quản lý.

**Điểm mấu chốt:** nhiều API Server không có giá trị HA khi mọi client vẫn kết nối đến IP của duy nhất một máy control plane. Tên DNS/VIP, chứng chỉ và hạ tầng load balancer phải được thiết kế ngay từ đầu.

## 4. Hai mô hình HA control plane phổ biến

### 4.1. Stacked control plane: etcd ở cùng các máy control plane

```mermaid
flowchart TB
    C["Clients → API load balancer"] --> CP1["CP-1<br/>API / controller / scheduler<br/>etcd-1"]
    C --> CP2["CP-2<br/>API / controller / scheduler<br/>etcd-2"]
    C --> CP3["CP-3<br/>API / controller / scheduler<br/>etcd-3"]
    CP1 <-->|"Raft peer"| CP2
    CP2 <-->|"Raft peer"| CP3
    CP3 <-->|"Raft peer"| CP1
```

Trong mô hình **stacked**, mỗi máy control plane thường chạy một thành viên etcd và các thành phần API/controller/scheduler. Với cụm ba thành viên etcd, mất một máy control plane làm mất đồng thời một API Server và một thành viên etcd; hai máy còn lại vẫn có thể duy trì etcd quorum nếu mạng và các thành phần còn khỏe.

Ưu điểm: số máy ít hơn, triển khai thuận tiện với nhiều mô hình kubeadm. Nhược điểm: tài nguyên CPU/disk/network giữa control plane và etcd dùng chung host; sự cố host ảnh hưởng nhiều thành phần cùng lúc.

### 4.2. External etcd: cụm etcd tách khỏi các máy control plane

```mermaid
flowchart TB
    C["Clients → API load balancer"] --> CP["3 API Server<br/>+ controller/scheduler"]
    CP --> E1["etcd-1"]
    CP --> E2["etcd-2"]
    CP --> E3["etcd-3"]
    E1 <-->|Raft| E2
    E2 <-->|Raft| E3
    E3 <-->|Raft| E1
```

Trong mô hình **external etcd**, các thành viên etcd chạy trên nhóm máy/nền tảng lưu trữ riêng. API Server kết nối tới các endpoint etcd đã cấu hình. Kiến trúc này tạo ranh giới quản trị và tài nguyên rõ hơn, nhưng yêu cầu nhiều host/VM hơn, mạng ổn định và quy trình chứng chỉ, backup, nâng cấp cho hai cụm riêng biệt.

| Tiêu chí | Stacked etcd | External etcd |
| --- | --- | --- |
| Thành phần trên mỗi host | Control plane và etcd cùng host | Etcd tách khỏi API/controller/scheduler |
| Quy mô hạ tầng tối thiểu thường gặp | 3 máy control plane | 3 máy control plane + 3 máy etcd |
| Mất một host control plane | Mất một API và một etcd member | Mất API; etcd có thể không bị ảnh hưởng |
| Độ phức tạp vận hành | Thường thấp hơn | Cao hơn: nhiều host và kết nối |
| Vùng lỗi | Cần đặt các host độc lập | Cần thiết kế vùng lỗi của cả hai nhóm |
| Khả năng cô lập tải | Etcd chia sẻ host với control plane | Etcd có tài nguyên riêng |

Cả hai đều có thể là HA nếu thiết kế đúng. **External etcd không tự giải quyết mọi single point of failure**, vì load balancer, DNS, mạng, certificate authority và nguồn cấp máy vẫn có thể tập trung ở một điểm.

## 5. Quorum etcd quyết định mức chịu lỗi

Etcd dùng cơ chế đồng thuận Raft. Với `N` thành viên voting, để giữ quorum cần:

```text
quorum = floor(N / 2) + 1
số thành viên có thể mất mà vẫn giữ quorum = N - quorum
```

| Số thành viên etcd voting | Quorum | Có thể mất tối đa |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Thông thường chọn **3 hoặc 5 thành viên** phù hợp nhu cầu chịu lỗi; số lẻ đạt số lần lỗi chịu được tốt hơn trên cùng hoặc ít máy hơn so với tăng lên số chẵn kế tiếp. **Ba control plane không luôn có nghĩa là ba thành viên etcd**: cần xác minh topology đang triển khai.

### 5.1. Vì sao mất quorum nghiêm trọng?

Giả sử etcd có ba thành viên `e1`, `e2`, `e3`. Khi `e1` mất kết nối, `e2` và `e3` vẫn có quorum 2/3, có thể bầu/duy trì leader và tiếp tục xử lý những thao tác nhất quán cần thiết.

Nếu `e2` cũng không liên lạc được với `e3`, không bên nào có đa số. Khi đó, dù API Server vẫn lắng nghe cổng TCP 6443, các thao tác API phụ thuộc etcd có thể lỗi, timeout hoặc không hoàn thành. **TCP port mở không chứng minh control plane khỏe**.

Một thành viên etcd ở phân vùng mạng thiểu số không nên tiếp tục tự nhận quyền ghi trạng thái độc lập. Việc cố "ép" một thành viên rời rạc trở thành cụm mới mà không có quy trình khôi phục có thể làm mất dữ liệu hoặc tạo trạng thái không nhất quán.

### 5.2. Chọn vùng lỗi và lưu trữ etcd

- Đặt các thành viên trên **host/failure domain độc lập**, cân nhắc zone/rack và điều kiện mất mạng chung.
- Đảm bảo độ trễ mạng giữa các thành viên phù hợp workload điều khiển; trải rộng địa lý quá xa có thể làm Raft chậm hoặc mất ổn định.
- Dùng lưu trữ có **latency fsync thấp và ổn định** cho etcd; dung lượng đĩa còn trống không đủ để chứng minh hiệu năng.
- Giữ đồng hồ, chứng chỉ, route, DNS và firewall đúng giữa các thành viên.
- Dự trù tài nguyên cho `kube-apiserver` và etcd; chạy monitoring hoặc workload nặng chung host có thể tranh chấp CPU/IO.

Phân vùng mạng có thể khiến số máy còn hoạt động về mặt vật lý nhiều hơn nhưng **không tạo thành đa số có liên lạc với nhau**. Khi xem xét khả năng chịu lỗi, phải xét mạng và failure domain, không chỉ đếm VM.

### 5.3. Sao lưu không thay cho quorum

Snapshot etcd giúp phục hồi khi mất dữ liệu hoặc cần disaster recovery, nhưng **không giúp quá trình điều khiển tiếp tục tức thì khi cụm đã mất quorum**. Một kế hoạch vận hành cần cả HA đang hoạt động lẫn backup/restore đã được kiểm thử.

Snapshot có thể chứa đối tượng Kubernetes và **Secret** (tùy cấu hình mã hóa tại nơi lưu trữ). Vì vậy backup phải được mã hóa, giới hạn người đọc, kiểm tra tính toàn vẹn và giữ theo retention thích hợp. Khi phục hồi etcd phải theo quy trình tương thích phiên bản, membership, kube-apiserver và topology cụ thể.

## 6. Thiết kế endpoint API: DNS, load balancer và TLS

### 6.1. Địa chỉ ổn định được mọi client dùng chung

Một endpoint ví dụ:

```text
api.k8s.example.internal:6443
```

Địa chỉ này nên được tham chiếu trong kubeconfig của người dùng/automation và cấu hình kubelet. DNS có thể trỏ tới VIP hoặc dịch vụ load balancer có nhiều bản sao/hạ tầng dự phòng. Cần quyết định liệu endpoint là **private** hay **public**; với production, chỉ mở rộng phạm vi truy cập khi thực sự cần và bảo vệ bằng chính sách mạng/xác thực.

**Tránh:** client kết nối trực tiếp `https://cp-1:6443` rồi phải chỉnh kubeconfig khi `cp-1` lỗi. Nếu thiết kế từ đầu có endpoint ổn định, hoạt động chuyển backend thường không đòi đổi cấu hình từng client.

### 6.2. LB lớp 4 và kiểm tra backend

Một cách đơn giản là TCP load balancer chuyển kết nối tới port `6443` của các API Server. Khi dùng **TLS passthrough**, phiên TLS từ client đi tới kube-apiserver, giúp Kubernetes giữ nguyên cơ chế xác thực client và chứng chỉ API Server.

Tuy nhiên, **TCP health check chỉ chứng minh có kết nối TCP**, không khẳng định API Server thật sự sẵn sàng. Backend có thể mở cổng nhưng không đọc/ghi được etcd hoặc đang tạm ngừng phục vụ. Nên dùng health check phù hợp với API Server readiness (chẳng hạn HTTPS `/readyz`) nếu loại LB hỗ trợ, với phương án xác thực/trust và giới hạn quyền rõ ràng.

| Kiểm tra | Phát hiện được | Không kết luận được |
| --- | --- | --- |
| TCP `:6443` | Port chấp nhận kết nối | API có thể xử lý thao tác cần etcd |
| HTTPS `/livez` | Tiến trình có dấu hiệu còn sống | API đã sẵn sàng phục vụ request bình thường |
| HTTPS `/readyz` | Các readiness checks của API Server đạt yêu cầu tại thời điểm kiểm tra | Tất cả controller/workload đều khỏe; backup và failover đã bảo đảm |
| Request API có xác thực | Đường client → LB → API thực hiện được một thao tác | Mọi API backend độc lập đều khỏe |
| Theo dõi từng backend | Nhận biết CP nào lỗi/chậm | Hạ tầng LB/DNS bên ngoài đã dự phòng đầy đủ |

Khi cấu hình LB HTTP health check, không sử dụng proxy/TLS termination mà bỏ qua xác minh danh tính hoặc vô tình làm mất thông tin xác thực client. Các phương án sử dụng client certificate, TLS passthrough và kiểm tra readiness cần phù hợp với LB và chính sách cluster; không tự động bật `--insecure-skip-tls-verify` trong các kubeconfig vận hành.

### 6.3. LB cũng phải có HA

Ba API Server đặt sau **một VM chạy HAProxy** vẫn có single point of failure ở VM đó. Có thể dùng:

- Managed load balancer đã có khả năng chịu lỗi theo dịch vụ cung cấp.
- Nhiều instance LB kết hợp cơ chế VIP/failover được vận hành đúng, có health check và tránh xung đột IP.
- Endpoint private có khả năng failover qua các zone tùy nhà cung cấp hạ tầng.

DNS chỉ là cơ chế tìm địa chỉ; giảm TTL không đảm bảo mọi client đang giữ kết nối cũ sẽ đổi IP ngay. Cần kiểm tra behavior retry/reconnect của client, thời gian DNS cache và cách LB rút backend hỏng khỏi pool.

### 6.4. Certificate SAN phải khớp tên endpoint

Khi client truy cập `https://api.k8s.example.internal:6443`, chứng chỉ TLS của API Server phải được CA đáng tin cậy ký và có **Subject Alternative Name (SAN)** tương ứng với tên DNS/IP truy cập. Nếu cert chỉ hợp lệ cho `cp-1.internal` mà client dùng `api.k8s.example.internal`, kiểm tra hostname sẽ lỗi.

Kubeconfig thường chứa:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: prod-cluster
    cluster:
      server: https://api.k8s.example.internal:6443
      certificate-authority-data: <BASE64_CA_CERT>
```

Đoạn cấu hình chỉ minh họa phần `clusters`, **không phải kubeconfig hoàn chỉnh** để chạy `kubectl`. `certificate-authority-data` là dữ liệu chứng chỉ CA được biểu diễn Base64; client phải xác thực chuỗi tin cậy TLS và danh tính endpoint. Không nhầm **chứng chỉ CA công khai** với **private key** của CA.

Khi thay endpoint hoặc chứng chỉ, phải xét các client kubelet, automation, admission webhook, aggregated API và kubeconfig liên quan. Một thay đổi DNS/LB không nhất thiết yêu cầu thay mọi kubeconfig nếu tên endpoint ổn định từ đầu; ngược lại, thay tên endpoint có thể đòi cập nhật cert SAN và cấu hình.

## 7. Ví dụ bootstrap HA bằng kubeadm

### 7.1. Điều kiện trước khi chạy

Với cụm **kubeadm tự quản lý** và mô hình stacked etcd ba control plane, cần chuẩn bị:

1. Ba host control plane khác nhau (`cp-1`, `cp-2`, `cp-3`) với hệ điều hành/CRI/kubelet phù hợp.
2. Load balancer API ổn định `api.k8s.example.internal:6443`, chuyển đến port `6443` trên các control plane có thể phục vụ.
3. DNS, certificate trust, route/firewall được kiểm thử từ cả host control plane và worker.
4. Pod network/CNI phù hợp cùng CIDR đã thiết kế; tránh xung đột với mạng hạ tầng.
5. Quy trình bootstrap credentials, rotation, backup etcd và xử lý lỗi khi join.

Ví dụ minh họa trên **control plane đầu tiên**, chỉ thực hiện trong cluster mới được phê duyệt:

```bash
sudo kubeadm init \
  --control-plane-endpoint "api.k8s.example.internal:6443" \
  --apiserver-cert-extra-sans "api.k8s.example.internal" \
  --upload-certs
```

`--control-plane-endpoint` khai báo tên/địa chỉ ổn định cho control plane. `--apiserver-cert-extra-sans` minh họa tên cần có trong chứng chỉ API Server; kiểm tra cấu hình và SAN thực tế vì kubeadm có thể tự bổ sung một số tên liên quan.

**Không copy chạy nguyên xi ở production:** bootstrap thực tế còn cần version tương thích, cấu hình mạng Pod, CRI socket, advertise address, CA/certificate, access control và tham số theo runbook. Dùng `kubeadm init --config ...` khi hệ thống cần cấu hình phức tạp, với schema đúng phiên bản kubeadm. Một số cloud managed hoàn toàn không dùng thao tác này từ phía khách hàng.

### 7.2. Gia nhập thêm control plane

Sau khi khởi tạo, kubeadm cung cấp lệnh join có token, CA hash và (cho control plane) certificate key nếu dùng chia sẻ certificate qua `--upload-certs`. Cú pháp khái quát:

```bash
sudo kubeadm join api.k8s.example.internal:6443 \
  --token <bootstrap-token> \
  --discovery-token-ca-cert-hash sha256:<ca-public-key-hash> \
  --control-plane \
  --certificate-key <certificate-key>
```

Các giá trị `<...>` là placeholder cần được hệ thống/bootstrap cấp, không phải thông tin để đưa vào tài liệu vận hành công khai. Certificate key và bootstrap token là thông tin nhạy cảm; không ghi chúng vào log, ticket hoặc repository. Certificate upload key có vòng đời hữu hạn và có thể cần thực hiện lại bước phù hợp khi đã hết hạn.

Gia nhập từng host, kiểm tra trạng thái API và etcd trước khi thêm host kế tiếp. Khi dùng external etcd, trình tự và file cấu hình khác; không chạy lại lệnh stacked etcd rồi giả định cụm etcd bên ngoài được tích hợp tự động.

### 7.3. Control plane static Pods và nâng cấp

Ở cluster kubeadm phổ biến, `kube-apiserver`, `kube-controller-manager`, `kube-scheduler` và etcd local (nếu stacked) được chạy dưới dạng **static Pod** do kubelet quản lý. Manifest static Pod trên host thường ở `/etc/kubernetes/manifests`.

Khi sửa file static Pod manifest, kubelet có thể tự tạo lại Pod tương ứng; thao tác đó ảnh hưởng trực tiếp tới control plane. Vì vậy không chỉnh sửa file static Pod để thử khắc phục nhanh khi chưa xác nhận backup, thứ tự nâng cấp, certificate và phương án rollback.

Trong cluster managed, nhà cung cấp có thể dùng kiến trúc triển khai/upgrade riêng; không kỳ vọng truy cập static Pod hay host control plane được.

## 8. Mạng và bảo mật đường control plane

Các kết nối điển hình cần được xem xét:

| Luồng | Cổng/transport thường gặp | Mục đích |
| --- | --- | --- |
| Client/kubelet/controller → API endpoint | HTTPS TCP `6443` | Kubernetes API |
| API Server → etcd | mTLS TCP `2379` (mặc định) | Truy cập dữ liệu etcd |
| Etcd member ↔ etcd member | mTLS TCP `2380` (mặc định) | Raft peer traffic |
| API Server → kubelet | HTTPS TCP `10250` (thường gặp) | Các chức năng API liên quan logs/exec/port-forward theo thiết kế |
| Control plane ↔ admission/aggregated API | Theo webhook/APIService cụ thể | Admission, aggregation, service discovery |

Đây là các **cổng thường gặp**, có thể khác khi cluster tùy biến. Không mở tất cả cổng ra Internet hoặc mọi namespace. Thiết kế firewall/security group/NetworkPolicy theo **nguồn–đích cụ thể**, loại traffic và ranh giới trách nhiệm.

Các nguyên tắc cần giữ:

- Xác thực danh tính và TLS end-to-end cho Kubernetes API; xem xét mTLS và certificate rotation cho etcd.
- RBAC, admission, audit log, API Priority and Fairness (APF) và rate limiting phù hợp để giảm rủi ro từ client lỗi hoặc truy cập quá rộng.
- Bảo vệ client credentials, kubeconfig, bootstrap token và certificate private keys. Quyền `cluster-admin` không phải lựa chọn mặc định cho monitoring.
- Giới hạn quyền vào metrics, audit log và etcd snapshots; chúng có thể lộ tên resource, cấu hình hay Secret.
- Phân biệt private API access và public API access, thiết kế đường truy cập khẩn cấp không phá cơ chế xác thực.

**HA và bảo mật liên quan nhau:** một endpoint có thể luôn truy cập được nhưng cho phép client chưa được phân quyền làm thay đổi cluster; đó không phải một control plane được vận hành an toàn.

## 9. Kiểm tra API endpoint và các backend bằng thao tác đọc

### 9.1. Kiểm tra kubeconfig đang dùng đường nào

```bash
kubectl config current-context
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
kubectl cluster-info
```

Đường `clusters[0].cluster.server` minh họa truy xuất phần tử đầu của kubeconfig view đã thu gọn theo context. Nếu nhiều cluster hoặc cấu hình phức tạp, xác minh kết quả thay vì suy mặc định.

Địa chỉ hiển thị nên là endpoint có chủ đích của tổ chức, ví dụ `https://api.k8s.example.internal:6443`. Kubeconfig của một số component nội bộ có thể dùng địa chỉ khác theo kiến trúc; điều quan trọng là các client cần HA không bị phụ thuộc vào duy nhất một host dễ lỗi.

### 9.2. Kiểm tra readiness từ đường client

```bash
kubectl get --raw='/livez'
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/version'
```

`kubectl get --raw` dùng kubeconfig hiện tại gửi request API đến endpoint cấu hình. `/livez` và `/readyz` là các health endpoints của API Server; khả năng được phép truy cập và thông tin hiển thị phụ thuộc cluster, phiên bản và cấu hình xác thực/phân quyền.

Một lần kiểm tra thành công qua LB chứng minh **ít nhất một đường** đang hoạt động, không chứng minh tất cả backend khỏe. Để kiểm tra từng control plane, cần monitoring/health check riêng của từng API Server hoặc đường truy cập được quản trị cho từng backend.

### 9.3. Quan sát thành phần control plane và leader Lease

```bash
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get leases
kubectl get nodes -o wide
```

Trên cluster kubeadm, Pod của các static component có thể xuất hiện ở namespace `kube-system` với tên liên quan `kube-apiserver-<node>`, `kube-controller-manager-<node>` và `kube-scheduler-<node>`. Trong managed Kubernetes, chúng có thể **không hiển thị** cho tài khoản khách hàng.

Lease của controller-manager/scheduler giúp quan sát holder identity và thời điểm renew, khi deployment/version sử dụng leader election dạng Lease. Tên resource chính xác cần đọc thực tế thay vì mặc định luôn giống trên mọi distribution.

**Không coi `kubectl get pods` là kiểm tra duy nhất của control plane**: nếu API đang lỗi nặng, chính lệnh này có thể không trả lời; phải dùng thêm LB metrics, endpoint checks, host metrics hoặc kênh quản trị ngoài cluster.

### 9.4. Kiểm tra TLS và DNS

Từ máy quản trị có quyền và công cụ phù hợp:

```bash
# DNS: xác nhận tên endpoint phân giải đến địa chỉ mong đợi.
nslookup api.k8s.example.internal

# Xem thông tin TLS certificate từ endpoint; kiểm tra SAN,
# issuer, hạn sử dụng và chuỗi chứng chỉ theo CA tin cậy.
openssl s_client \
  -connect api.k8s.example.internal:6443 \
  -servername api.k8s.example.internal \
  -showcerts
```

`s_client -showcerts` hiển thị chứng chỉ, còn xác minh SAN/CA và kết quả verify cần được thực hiện đúng với trust store/CA của cluster. Chỉ thấy chứng chỉ được gửi về không tự chứng minh certificate hợp lệ. Không bỏ qua TLS verify để "chữa" lỗi hostname của API endpoint.

## 10. Giám sát tính sẵn sàng, độ trễ và etcd

Dashboard HA nên có **tín hiệu từ ngoài API**, từ từng API Server và từ etcd. Nếu chỉ có dashboard được truy vấn qua chính API đang lỗi, việc điều tra lúc sự cố sẽ khó khăn.

| Thành phần | Tín hiệu quan sát | Giá trị vận hành |
| --- | --- | --- |
| API endpoint LB | TCP/TLS reachability, HTTP readiness, backend healthy count | Có đường truy cập client và bao nhiêu backend sẵn sàng? |
| Từng kube-apiserver | Request rate, 5xx, latency, in-flight requests, readiness | Một backend hỏng/chậm hay toàn cụm bị ảnh hưởng? |
| Etcd | Leader/quorum, disk fsync latency, request/commit latency, DB size, backend errors | Dữ liệu control plane có còn nhất quán và phản hồi kịp? |
| Controller/scheduler | Leader election, queue depth, workqueue latency, scheduling failures | Các vòng điều hòa có thực hiện tiến độ? |
| Mạng/DNS/TLS | DNS resolution, certificate expiry, LB errors, network loss | Endpoint ổn định trên giấy có thực sự truy cập được? |
| Workload | Pending Pod, available replicas, node health, ứng dụng 5xx/p95 | Sự cố control plane ảnh hưởng kết quả người dùng đến đâu? |

Ví dụ PromQL, **chỉ có ý nghĩa khi Prometheus đang scrape từng kube-apiserver** và labels khớp:

```promql
# Tốc độ lỗi 5xx trên từng API Server instance, request/giây
sum by (instance) (
  rate(apiserver_request_total{code=~"5.."}[5m])
)
```

```promql
# p95 request duration theo API Server instance (giây)
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(apiserver_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Etcd member có leader hay không, nếu metric được xuất/thu thập
etcd_server_has_leader
```

Những tên metric/labels có thể khác theo phiên bản, cấu hình scrape và backend. `etcd_server_has_leader` phản ánh góc nhìn của từng thành viên; đọc cùng thông tin membership, kết nối và quorum thay vì xem một sample đơn lẻ như bằng chứng toàn cụm khỏe. Metric `up==1` chỉ chứng minh Prometheus scrape được target, không đồng nghĩa mọi request API đều thành công.

**Mục tiêu SLO cần phân biệt:**

- *API availability*: tỉ lệ thao tác API đủ điều kiện có thể hoàn tất trong thời gian mục tiêu.
- *API latency*: độ trễ request theo verb/resource; đừng gộp mọi thao tác với cùng kỳ vọng.
- *Control-plane convergence*: thời gian từ cập nhật desired state đến khi controller/scheduler thực hiện hiệu quả.
- *Etcd health*: khả năng duy trì quorum và latency của các thao tác nhất quán.

Alert nên tránh báo nhiễu chỉ vì rollout/nâng cấp tuần tự khiến một backend tạm ngừng. Tuy nhiên, mất quorum, tất cả backend `/readyz` thất bại hoặc certificate gần hết hạn cần được ưu tiên theo tác động thực.

## 11. Các kịch bản lỗi và phạm vi ảnh hưởng

| Kịch bản | Hệ quả có thể thấy | Vì sao HA giúp hoặc không giúp |
| --- | --- | --- |
| Mất một API Server host | Một backend timeout/không Ready | LB loại backend; API Server khác tiếp tục phục vụ nếu etcd khỏe |
| LB duy nhất hỏng | Mọi client dùng endpoint đó thất bại | Nhiều API Server **không giải quyết** nếu LB là SPOF |
| DNS API không phân giải | Client mới không tìm được endpoint | Cần DNS HA/caching behavior phù hợp, không chỉ tăng API replica |
| Một etcd member mất | Cụm 3 member còn quorum 2/3 | Thao tác điều khiển có thể tiếp tục, hiệu năng có thể bị ảnh hưởng |
| Hai etcd member của cụm 3 mất | Mất quorum | API Server còn sống vẫn có thể lỗi khi cần etcd |
| Một control plane mất leader controller | Tạm gián đoạn vòng điều khiển | Bản còn lại bầu leader mới nếu API/etcd đủ khả dụng |
| TLS certificate API hết hạn | Client từ chối kết nối | Tăng replica không giúp khi mọi backend cùng dùng cert lỗi |
| Một zone mất điện | Mất các thành phần ở zone đó | Chỉ chịu lỗi nếu LB, API và etcd được phân bố đúng failure domain |
| CNI hoặc mạng worker bị lỗi | Pod traffic hoặc liên lạc worker/API bị ảnh hưởng | HA control plane không tự sửa mạng dữ liệu của workload |
| Client/API request quá tải | 429, 5xx, latency, watch chậm | Cần kiểm soát client, APF/capacity và scaling phù hợp |

Không phải cứ đặt ba VM ở ba tên khác nhau là đạt HA: nếu tất cả cùng storage backend, network switch, rack hoặc security group misconfiguration, sự cố chung vẫn ảnh hưởng đồng thời.

## 12. Runbook phân tích sự cố đường API

### 12.1. Client nhận timeout hoặc `connection refused`

**Dấu hiệu:** `kubectl get nodes` timeout, CD/GitOps không kết nối API, kubelet báo lỗi liên lạc.

Trình tự:

1. Kiểm tra đúng kubeconfig/context và endpoint URL; xác nhận lỗi với **nhiều client ở mạng khác nhau** nếu có.
2. Kiểm tra DNS phân giải, route, firewall và VIP/LB có tồn tại không.
3. Xem LB backend health và log; phân biệt "LB không nhận kết nối" với "LB nhận nhưng không có API backend sẵn sàng".
4. Qua kênh quản trị có quyền, kiểm tra sức khỏe từng API Server, kubelet/static Pod hoặc service quản lý.
5. Nếu API Server vẫn sống nhưng `/readyz` thất bại, điều tra etcd/connectivity và các readiness check chi tiết.
6. Xác minh sau khi khắc phục bằng một thao tác API có xác thực và quan sát workload cần điều hòa.

**Không vội chỉnh kubeconfig sang một host control plane** rồi coi cluster đã ổn định; cách đó có thể che lỗi ở endpoint chung và khiến các client khác tiếp tục thất bại.

### 12.2. HTTP trả về nhưng request chậm/5xx tăng

**Dấu hiệu:** `kubectl` đôi lúc chạy được; `/livez` thành công nhưng `/readyz` hoặc thao tác API cần etcd gặp lỗi.

Ưu tiên:

- So sánh từng API backend; xem error rate, latency, CPU/memory, in-flight requests.
- Kiểm tra etcd leader, member connectivity, disk latency/fsync, quorum và trạng thái storage.
- Xem API Priority and Fairness, số request/watch, client làm list/watch liên tục, admission webhook timeout.
- Xem log có timestamp của `kube-apiserver`, controller/scheduler và hạ tầng LB trong khoảng thời gian lỗi.
- Đối chiếu thay đổi certificate, config, phiên bản API Server, webhook và topology gần thời điểm xảy ra.

Một admission webhook không đáp ứng có thể làm một số thao tác tạo/cập nhật object timeout ngay cả khi `/readyz` của API Server hoạt động. Điều tra cần nhìn cả request verb/resource và dependency, tránh quy mọi lỗi HTTP 5xx cho etcd.

### 12.3. Etcd mất quorum hoặc latency tăng

Nếu có quyền truy cập trực tiếp etcd và công cụ/chứng chỉ phù hợp, ví dụ **đọc trạng thái** bằng `etcdctl`:

```bash
# Chỉ minh họa. Thay endpoint và đường chứng chỉ phù hợp,
# thực hiện trên host/trạm quản trị đã được cấp quyền.
ETCDCTL_API=3 etcdctl \
  --endpoints=https://etcd-1.example.internal:2379,https://etcd-2.example.internal:2379,https://etcd-3.example.internal:2379 \
  --cacert=/secure/path/etcd-ca.crt \
  --cert=/secure/path/etcd-client.crt \
  --key=/secure/path/etcd-client.key \
  endpoint status --write-out=table
```

Đọc thông tin leader, Raft index/term, DB size và lỗi phản hồi theo endpoint. Không chạy lệnh membership change, compaction, defrag, snapshot restore hoặc `force-new-cluster` như bước "thử xem có hết lỗi không". Những thao tác này có thể ảnh hưởng tính nhất quán, thời gian đáp ứng và khả năng phục hồi; cần runbook backup và hiểu quorum hiện tại.

Khi mất quorum, trọng tâm là xác định **thành viên nào còn dữ liệu/đường mạng hợp lệ** và liệu có thể phục hồi đa số theo quy trình chính thức. Khôi phục từ snapshot là hoạt động disaster recovery riêng biệt, có đánh giá RPO/RTO và tính nhất quán dữ liệu, không phải một phép restart thông thường.

### 12.4. Kube-scheduler/controller không tiến độ dù API còn sống

Quan sát:

```bash
kubectl get pods -A --field-selector=status.phase=Pending -o wide
kubectl -n kube-system get leases
kubectl -n kube-system get pods -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Nếu Pending Pod có Event `Insufficient cpu`, taint không được toleration hoặc PVC constraint, đó là lỗi scheduling theo tài nguyên/ràng buộc, **không chứng minh kube-scheduler down**. Nếu có nhiều Pod chưa được gán `spec.nodeName`, Event không tiến triển, scheduler leader không được duy trì và log/metric cho thấy lỗi watch/API, cần điều tra control plane election/communication.

Với controller manager, đối chiếu Deployment `spec.replicas`, `status.availableReplicas`, ReplicaSet và Event; sự khác biệt desired/observed có thể do Pod không khởi động được chứ không luôn do controller bị lỗi.

## 13. Thiết kế nâng cấp và bảo trì không làm mất HA

Một cụm ba control plane có thể chịu một lỗi độc lập, nhưng **không có dư địa để mất thêm một thành viên trong lúc đang bảo trì một máy** nếu đang dùng stacked etcd ba member. Do đó:

1. Kiểm tra trước khi làm: API endpoint, cả ba backend, etcd quorum, backup, certificate expiry, workload quan trọng, tài nguyên dự trữ và trạng thái monitoring.
2. Đặt cửa sổ bảo trì và phương án rollback; xác định ai chịu trách nhiệm LB, control plane, etcd, mạng và storage.
3. Nâng cấp **từng control plane một**, theo thứ tự/phương pháp của distribution; không đồng thời khởi động lại tất cả API Server/etcd.
4. Sau mỗi máy, xác minh Node/host, API readiness, LB backend, etcd membership/quorum, leader election và hoạt động controller.
5. Chỉ tiếp tục sang máy kế tiếp khi khả năng chịu lỗi đã phục hồi đủ theo kế hoạch.
6. Khi kết thúc, kiểm tra các thao tác API quan trọng, scheduling Pod thử nghiệm ở môi trường cho phép và SLI của workload.

Trong cluster kubeadm stacked, thao tác bảo trì Node (cordon/drain) **không tự động dừng hoặc quản lý static Pod của control plane như Pod thông thường**; kế hoạch phải bao gồm kubelet/static Pod lifecycle và etcd member. PodDisruptionBudget bảo vệ một số voluntary eviction của workload được quản lý, **không đảm bảo** control plane static Pods sẽ giữ quorum khi host bị tắt.

Nếu cluster do provider quản lý, dùng quy trình upgrade/nâng cấp control plane do provider hỗ trợ, lưu ý maintenance window, phiên bản hỗ trợ, API deprecation và thay đổi admission/CNI/CSI.

### 13.1. Chứng chỉ và API compatibility

Giám sát hạn chứng chỉ của API Server, etcd peer/client, kubelet client, các webhook và kubeconfig trong phạm vi tự quản. Một bộ cert đồng loạt hết hạn có thể gây sự cố trên tất cả bản sao dù kiến trúc máy đã HA. Việc luân chuyển cert cần xét thời gian chồng lấn trust, reload/restart component và tính tương thích client.

HA cũng không sửa được **lỗi phần mềm hoặc cấu hình triển khai đồng loạt**. Cập nhật admission policy, webhook, RBAC hoặc API version không tương thích có thể khiến toàn bộ control plane nhận request nhưng không thực hiện được thay đổi mong muốn.

## 14. Backup, restore và mục tiêu khôi phục

Các khái niệm:

- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian có thể chấp nhận khi cần khôi phục.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để phục hồi dịch vụ sau sự cố.
- **HA failover:** tiếp tục phục vụ khi một thành phần đơn lẻ thất bại trong phạm vi chịu lỗi.
- **Disaster recovery:** khôi phục khi lỗi vượt phạm vi HA, ví dụ mất phần lớn etcd members hoặc mất cả vùng hạ tầng.

Một thiết kế thực tế phải nêu:

| Năng lực | Câu hỏi cần có câu trả lời |
| --- | --- |
| Snapshot etcd | Tần suất nào, lưu ở đâu, ai có thể truy cập, có mã hóa không? |
| Kiểm thử restore | Đã thử phục hồi trong môi trường cô lập với phiên bản tương thích chưa? |
| Khôi phục certificate/CA | Có bản sao và quy trình bảo vệ private key không? |
| Bootstrap control plane | Có thể cấp lại host, LB/DNS, network, manifests và cấu hình không? |
| Khôi phục workload | Sau khi API trở lại, Deployment/PVC/Service có đạt desired state và SLO không? |
| Phân vùng mất toàn bộ | Có runbook khi cả zone, LB hoặc cụm etcd đều mất không? |

Etcd snapshot chứa trạng thái Kubernetes tại thời điểm chụp; nó **không thay thế backup dữ liệu ứng dụng trong PV/PVC hoặc database**. Việc restore etcd có thể khiến desired state quay về mốc cũ, còn dữ liệu ở external storage, cloud resource và worker hiện tại đã thay đổi. Do đó phải đối chiếu và hòa giải giữa control plane restored state với thế giới bên ngoài.

## 15. Diễn tập HA an toàn trong lab/staging

**Điều kiện:** cluster lab/staging ba control plane có LB và topology etcd rõ ràng; quyền vận hành đã được cấp; có quan sát sức khỏe và cách đưa host trở lại. Bài học có thể hoàn thành bằng **chỉ đọc** nếu không có lab riêng để tạo lỗi.

### Bước 1 — Xác định topology

Ghi lại:

```text
API endpoint: api.k8s.example.internal:6443
LB: một hay nhiều instance? Managed hay tự vận hành?
API backends: cp-1 / cp-2 / cp-3
Etcd: stacked hay external? 3 hay 5 members voting?
Failure domains: host, zone, rack, network, storage
Clients: kubelet, kubectl, GitOps, controllers, automation
```

Tính quorum từ số voting member. Với ba member, hệ thống chỉ chịu được **một thành viên lỗi** mà vẫn có quorum.

### Bước 2 — Xác nhận trạng thái trước diễn tập

```bash
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
kubectl get --raw='/readyz?verbose'
kubectl -n kube-system get leases
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

Ngoài những lệnh API, kiểm tra dashboard độc lập về trạng thái từng LB/backend API và etcd. Ghi thời gian UTC, latency request, số Pod Pending và trạng thái ứng dụng thử nghiệm.

### Bước 3 — Mô phỏng mất một API backend trong lab

Chỉ trong môi trường có thể phục hồi và theo runbook được phép, rút **một** backend API ra khỏi LB hoặc đưa một host control plane lab ra bảo trì. **Không cố tình làm nhiều etcd member ngừng cùng lúc** chỉ để thử quorum.

Quan sát:

- LB có loại backend không Ready khỏi pool không?
- Các request API có xác thực tiếp tục thành công với endpoint ổn định không?
- Kubelet và CD/GitOps có còn kết nối và retry đúng không?
- Etcd có giữ quorum không, leader election của scheduler/controller có hoạt động khi cần không?
- Workload có thể tạo Pod mới và đạt Ready/Available khi đủ Node resource không?

Khôi phục backend trước khi thử kịch bản tiếp. Nếu bất kỳ health signal quan trọng nào không đạt, dừng diễn tập và khôi phục trạng thái an toàn.

### Bước 4 — Đọc bằng chứng sau khi phục hồi

So sánh số liệu trước–trong–sau: HTTP API success/latency, thời điểm LB bỏ backend, etcd quorum, Node/Pod status, controller progress và error rate ứng dụng. Nếu request API thất bại vài giây trong lúc TCP connection đang dùng bị đóng, ghi nhận thời gian gián đoạn và hành vi client retry; **HA không mặc định là zero failed request**.

### Bước 5 — Viết kết quả

Mẫu biên bản:

```text
Mục tiêu: API endpoint còn sử dụng được khi mất 1 control-plane backend
Cluster: <cluster-id>, môi trường: staging
Topology: 3 API Server, 3 etcd voting members, LB: <loai>
Quorum yêu cầu: 2/3
Thời điểm bắt đầu/kết thúc (UTC): <timestamps>
Thao tác lab: <thao tac duoc phep>
Kết quả LB health check: <backend nào bị loại, sau bao lâu>
Kết quả API: <success rate, latency, lỗi/kết nối bị reset>
Kết quả etcd: <leader/quorum/latency>
Kết quả controllers/scheduler: <leader và hoạt động điều hòa>
Tác động workload: <Pending Pod, ready replicas, SLI>
Điểm cần cải thiện: <runbook/monitoring/network/TLS/retry>
Rollback/khôi phục: <bằng chứng backend và quorum đã trở lại>
```

Không ghi bootstrap token, certificate key, kubeconfig chứa private key hoặc Secret vào báo cáo. Chỉ lưu đường dẫn tham chiếu tới hệ thống bằng chứng có quyền truy cập phù hợp.

## 16. Checklist thiết kế control plane HA

| Câu hỏi kiểm tra | Kết quả mong đợi |
| --- | --- |
| Client đang dùng endpoint API nào? | DNS/VIP ổn định, không gắn với một host |
| LB có chịu lỗi và kiểm tra backend đúng? | Có failover và health check readiness phù hợp |
| Có bao nhiêu kube-apiserver thực sự phục vụ? | Nhiều backend độc lập, theo dõi từng bản |
| Etcd có bao nhiêu voting member và quorum? | Tính rõ số lỗi chịu được, kiểm tra membership |
| Etcd phân bố failure domain và disk phù hợp? | Không chia sẻ single point of failure ngoài ý muốn |
| Controller/scheduler có leader election hoạt động? | Leader Lease/metric và quy trình failover kiểm chứng |
| Endpoint TLS certificate có SAN đúng? | Kubeconfig trust đúng CA và tên truy cập |
| Network/firewall cho API và etcd được giới hạn? | Chỉ nguồn–đích cần thiết, TLS/mTLS và audit |
| Chỉ báo health có nhìn từng tầng? | LB, API readiness/latency, etcd, controller, scheduler |
| Có backup etcd và diễn tập restore không? | Có kiểm soát Secret, RPO/RTO và kiểm thử trong môi trường cô lập |
| Nâng cấp có giữ được quorum và capacity? | Thực hiện tuần tự, có checkpoint giữa các bước |
| Mất một thành phần thì workload phục hồi được không? | API usable, controller tiến độ, Pod schedule, SLI ứng dụng |

## 17. Tổng kết

Control plane HA là **kiến trúc của một đường điều khiển hoàn chỉnh**: client dùng endpoint API ổn định, LB đưa kết nối tới nhiều kube-apiserver sẵn sàng, controller/scheduler tiếp quản vai trò qua leader election và etcd còn quorum để duy trì trạng thái nhất quán. Ba bản sao API Server không có ý nghĩa đầy đủ nếu load balancer duy nhất hỏng, DNS/cert sai hoặc etcd không còn đa số.

Khi thiết kế và vận hành Kubernetes, cần đồng thời quan sát **tính sẵn sàng API**, **sức khỏe etcd**, **tiến độ điều hòa desired state** và **ảnh hưởng tới workload thực tế**. Việc phân bố failure domain, backup/restore, nâng cấp tuần tự và diễn tập failover được kiểm soát giúp giảm rủi ro gián đoạn trong quá trình triển khai, cập nhật, giám sát và khắc phục sự cố cluster.
