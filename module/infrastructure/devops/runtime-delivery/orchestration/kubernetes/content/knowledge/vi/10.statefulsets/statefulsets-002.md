# Pod ordinal, hostname và vai trò Service headless

## Mục tiêu bài học

Khi một ứng dụng stateless cần ba bản sao giống nhau, ta thường chỉ quan tâm “có ba Pod khỏe mạnh”. Nhưng với một hệ thống có trạng thái như cơ sở dữ liệu phân tán, hàng đợi hay cụm xử lý có thành viên cố định, việc phân biệt **node số 0**, **node số 1** và **node số 2** có thể quan trọng. Một thành viên bị thay thế phải có cách được nhận diện lại, dù Pod mới nhận IP khác.

**StatefulSet** cung cấp danh tính Pod ổn định theo **ordinal** (chỉ số thứ tự), kết hợp với **hostname** và một **Service headless** để tạo danh tính mạng dễ dự đoán. Bài này tập trung vào cơ chế ấy và các giới hạn cần biết trước khi sử dụng cho workload có dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt danh tính của Pod trong StatefulSet với Pod được Deployment/ReplicaSet tạo.
- Giải thích quy tắc tên `<tên-StatefulSet>-<ordinal>`, tập ordinal khi scale và tùy chọn `spec.ordinals.start`.
- Phân biệt **Pod name**, **UID**, **hostname**, **subdomain**, **Pod IP** và **DNS FQDN**.
- Hiểu vai trò của `spec.serviceName` và vì sao StatefulSet thường cần một **Headless Service** có `clusterIP: None`.
- Phân tích bản ghi DNS của Service headless và bản ghi theo từng Pod; biết quan hệ giữa DNS, readiness và EndpointSlice.
- Biết khi nào cân nhắc `publishNotReadyAddresses` và vì sao nó không tương đương “Pod đã khỏe”.
- Liên hệ thứ tự tạo/xóa Pod với `OrderedReady`, `Parallel`, update strategy, phân vùng và rolling update.
- Giải thích liên kết giữa ordinal và PVC của `volumeClaimTemplates` mà không nhầm danh tính mạng với khả năng lưu trữ bền.
- Thực hành tạo StatefulSet ba replica, phân giải DNS của từng Pod, scale, xóa một Pod để quan sát danh tính được tái sử dụng và khắc phục lỗi.
- Vận dụng cơ chế danh tính ổn định trong thiết kế triển khai, giám sát và vận hành Kubernetes theo trạng thái mong muốn.

**Phạm vi:** Bài thuộc chương *StatefulSet* của module Kubernetes về điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Các thao tác thay đổi tài nguyên chỉ dành cho **cluster lab riêng**; với hệ thống có dữ liệu thật, cần thêm thiết kế quorum, replication, backup và phục hồi.

## 1. Tại sao StatefulSet cần danh tính riêng cho từng Pod?

Giả sử dịch vụ `orders-api` chỉ xử lý HTTP và giữ trạng thái trong một database bên ngoài. Ba Pod có thể thay thế lẫn nhau, và Service chỉ cần đưa request đến một trong các Pod Ready. Deployment là mô hình phù hợp cho đa số trường hợp như vậy.

Ngược lại, một ứng dụng dạng cụm có thể cần:

- Một thành viên được gọi là `member-0` để làm seed ban đầu.
- Thành viên `member-1` và `member-2` dùng tên riêng để gia nhập cụm.
- Mỗi thành viên có vùng dữ liệu riêng và cần nhận lại đúng volume khi được tạo lại.
- Quá trình thêm hoặc loại thành viên phải tuân theo một trình tự nhất định.

Nếu Pod được tạo với tên hậu tố ngẫu nhiên, việc cấu hình danh sách peer ổn định sẽ phức tạp. StatefulSet giải quyết **danh tính theo vị trí trong tập replica**, không phải tự triển khai cơ chế đồng thuận hay sao chép dữ liệu.

### 1.1. Deployment và StatefulSet khác nhau ở đâu?

| Thuộc tính | Deployment | StatefulSet |
|---|---|---|
| Mục đích phổ biến | Workload stateless, replica có thể thay thế lẫn nhau | Workload cần danh tính Pod ổn định, thường gắn với lưu trữ riêng |
| Tên Pod | Thường có tên ReplicaSet và hậu tố ngẫu nhiên | Theo dạng `web-0`, `web-1`, `web-2` |
| Định danh replica | Thường không dựa vào vị trí cụ thể | Mỗi replica có **ordinal** ổn định |
| Pod bị xóa khi còn trong số replica mong muốn | Pod mới thường có tên mới | StatefulSet tạo lại Pod với **cùng tên/ordinal**, UID mới |
| Điều khiển Pod | Qua ReplicaSet | StatefulSet controller trực tiếp quản lý Pod |
| PVC riêng theo replica | Phải thiết kế riêng | `volumeClaimTemplates` giúp gắn PVC theo ordinal |
| Đường DNS tới từng replica | Không tự bảo đảm tên Pod có cấu trúc ổn định | Kết hợp `serviceName` + Service headless cung cấp tên mạng theo ordinal |
| Thứ tự scale mặc định | Không cam kết Pod identity theo ordinal | Mặc định theo `OrderedReady` |

**Không phải mọi ứng dụng có database đều cần StatefulSet.** Nếu database được vận hành bên ngoài cluster, các API stateless vẫn có thể dùng Deployment. Ngược lại, nếu cần giữ ổn định một danh tính mạng hoặc volume per replica, StatefulSet có thể hữu ích dù workload không phải database.

### 1.2. Ba lớp “ổn định” nhưng không hoàn toàn giống nhau

Khi nói StatefulSet giữ danh tính ổn định, cần phân biệt:

1. **Ordinal và Pod name:** `web-1` luôn là vị trí ordinal 1 của StatefulSet `web` khi vị trí ấy thuộc tập replica mong muốn.
2. **Tên DNS theo Pod:** `web-1.nginx-headless.sts-identity-lab.svc.cluster.local` có thể tiếp tục là tên được dùng để tìm thành viên 1, dù IP hiện tại đổi.
3. **PVC riêng theo ordinal (khi cấu hình):** một PVC có tên liên kết với ordinal có thể tiếp tục tồn tại và được Pod tương ứng sử dụng sau khi thay thế.

Điều **không** được bảo đảm giữ nguyên: `metadata.uid`, container ID, Pod IP, Node đang chạy Pod, thời điểm tạo, trạng thái readiness và dữ liệu ứng dụng nếu không có lưu trữ/replication phù hợp.

## 2. Ordinal: quy tắc đặt tên có thể dự đoán

Một StatefulSet tên `web` với `replicas: 3` theo cách mặc định thường có các Pod:

```text
StatefulSet: web
Desired replicas: 3

Ordinal 0 -> Pod name: web-0
Ordinal 1 -> Pod name: web-1
Ordinal 2 -> Pod name: web-2
```

Tên Pod được tạo theo quy tắc:

```text
<statefulset-name>-<ordinal>
```

Ordinal là số nguyên không âm dùng để định danh vị trí của Pod trong tập StatefulSet. Thông thường, danh sách bắt đầu từ `0` và tiếp tục tuần tự theo số replica.

### 2.1. Scale lên và xuống

Ví dụ StatefulSet `web` ban đầu có ba replica:

| Desired replicas | Ordinal mong muốn với điểm bắt đầu 0 | Pod tương ứng |
|---:|---|---|
| 1 | `0` | `web-0` |
| 2 | `0, 1` | `web-0`, `web-1` |
| 3 | `0, 1, 2` | `web-0`, `web-1`, `web-2` |
| 4 | `0, 1, 2, 3` | Thêm `web-3` |

Mặc định, khi tăng từ 3 lên 4 sẽ có Pod `web-3`. Khi giảm từ 4 về 2, các Pod ordinal cao hơn là `web-3` và `web-2` sẽ được loại bỏ theo chính sách quản lý thích hợp. Việc xóa Pod **không mặc định xóa PVC của nó** nếu dùng volumeClaimTemplates; chính sách lưu giữ PVC cần được xem riêng.

**Scale không đồng nghĩa cân bằng dữ liệu.** Nếu hệ thống lưu dữ liệu theo shard hoặc duy trì quorum, thêm/bớt Pod chỉ là một thay đổi về tài nguyên Kubernetes. Ứng dụng hoặc Operator phải quản lý việc gia nhập/rời cụm, rebalancing và bảo đảm an toàn dữ liệu.

### 2.2. Bắt đầu từ một ordinal khác

Trên phiên bản Kubernetes hỗ trợ `spec.ordinals.start`, StatefulSet có thể cấu hình điểm bắt đầu:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
spec:
  ordinals:
    start: 5
  replicas: 3
  # ... phần serviceName, selector và Pod template khác
```

Khi đó các Pod theo danh tính ordinal là:

```text
web-5
web-6
web-7
```

Quy tắc tổng quát là từ `start` đến `start + replicas - 1`. Trường `ordinals.start` là tính năng của Kubernetes hiện đại; hãy kiểm tra **version API server** và schema được hỗ trợ trước khi dùng trong môi trường cũ.

**Không nên thay đổi ordinal start tùy tiện trong hệ thống đang vận hành có dữ liệu.** Nó có thể thay đổi tập danh tính Pod, tên PVC gắn với ordinal và cách ứng dụng nhận diện thành viên. Bài thực hành dùng giá trị mặc định 0 để tránh tạo migration không cần thiết.

### 2.3. Label liên quan đến danh tính StatefulSet

Kubernetes gắn một số label hệ thống hữu ích cho Pod do StatefulSet quản lý, ví dụ:

- `statefulset.kubernetes.io/pod-name`: có thể nhận giá trị `web-0`, `web-1`...
- `apps.kubernetes.io/pod-index`: thể hiện ordinal của Pod trên phiên bản hỗ trợ tính năng này.

Các label giúp truy vấn Pod theo danh tính hoặc dùng làm đầu vào chính sách khi thích hợp. Chúng không thay thế `metadata.name` và cũng không phải cơ chế chọn leader mặc định.

Ví dụ đọc label:

```bash
kubectl -n sts-identity-lab get pods \
  -L statefulset.kubernetes.io/pod-name,apps.kubernetes.io/pod-index
```

Trên cluster cũ hoặc có khác biệt triển khai, kiểm tra label thực tế bằng `--show-labels`. Trong lab, **đọc chính tên Pod** vẫn là cách kiểm tra ordinal đơn giản nhất.

## 3. Pod name, hostname, subdomain, FQDN và IP khác gì nhau?

Giả sử có:

```text
Namespace       = sts-identity-lab
StatefulSet name = web
Governing Service= nginx-headless
Pod ordinal      = 1
Cluster domain   = cluster.local (giả định giá trị thông dụng)
```

Các danh tính liên quan:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Pod name | `web-1` | `metadata.name`, ổn định theo ordinal |
| Pod UID | Một UUID do API server cấp | Duy nhất cho **lần tồn tại** cụ thể; đổi khi Pod bị xóa và tạo lại |
| Hostname | `web-1` | Tên host của Pod theo cơ chế StatefulSet thông dụng |
| Subdomain | `nginx-headless` | Liên quan tới Service điều khiển domain của Pod |
| Namespace | `sts-identity-lab` | Phạm vi tên của Pod và Service |
| Pod IP | Ví dụ `10.244.1.12` | Địa chỉ được CNI cấp tại thời điểm hiện hành, có thể đổi |
| FQDN | `web-1.nginx-headless.sts-identity-lab.svc.cluster.local` | Tên DNS dành cho Pod theo Service/namespace/domain |

**FQDN** là *Fully Qualified Domain Name* — tên DNS đầy đủ. Với cách cấu hình chuẩn, quy tắc là:

```text
<pod-name>.<service-name>.<namespace>.svc.<cluster-domain>
```

Ví dụ:

```text
web-0.nginx-headless.sts-identity-lab.svc.cluster.local
web-1.nginx-headless.sts-identity-lab.svc.cluster.local
web-2.nginx-headless.sts-identity-lab.svc.cluster.local
```

### 3.1. Tên ổn định không có nghĩa địa chỉ IP bất biến

Khi `web-1` bị xóa, StatefulSet controller có thể tạo một Pod mới với **cùng tên `web-1`** để duy trì replica mong muốn. Pod mới có:

- **Tên/ordinal:** giữ nguyên `web-1` và `1`.
- **UID:** mới, vì đây là object Pod mới.
- **Pod IP:** được cấp lại; có thể khác hoặc tình cờ giống IP cũ.
- **Node:** có thể là Node khác nếu scheduling, affinity hoặc volume cho phép.
- **DNS name:** theo mẫu cũ; bản ghi có thể được cập nhật trỏ tới Pod IP mới khi endpoint có điều kiện thích hợp.

Đừng ghi cứng Pod IP vào cấu hình ứng dụng hoặc coi IP cũ còn dùng được sau khi reschedule. **Tên DNS ổn định là danh tính truy cập, không phải lời hứa rằng mọi kết nối TCP sẽ sống sót khi Pod bị thay thế.**

### 3.2. Hostname có phải lúc nào cũng là FQDN?

Thông thường hostname ngắn của Pod StatefulSet là `web-1`. Có thể có cấu hình như `setHostnameAsFQDN` làm thay đổi cách hệ điều hành trong Pod báo hostname. Không suy ra `hostname` trong mọi image sẽ luôn in cả chuỗi `web-1.nginx-headless...`.

Đối với client cần tìm Pod khác, nên dùng **tên DNS dự kiến** và kiểm tra nó từ bên trong cluster. Với Kubernetes, `spec.hostname`, `spec.subdomain`, `dnsPolicy`, Service và cluster DNS cùng ảnh hưởng hành vi phân giải.

### 3.3. Vì sao hậu tố `cluster.local` không phải hằng số toàn cầu?

`cluster.local` là domain mặc định thường gặp; nhiều cluster tùy chỉnh `clusterDomain`. Vì vậy tài liệu, chart và ứng dụng production không nên mặc định mọi cụm Kubernetes đều dùng đúng hậu tố này.

Từ một Pod chạy trong cluster, `/etc/resolv.conf` thường có search domain liên quan namespace và cluster, giúp phân giải tên ngắn. Có thể dùng `nslookup` từ Pod debug để kiểm tra tên thực, thay vì copy FQDN mặc định từ ví dụ sang môi trường khác.

## 4. Service headless: công cụ then chốt để công bố tên riêng từng Pod

### 4.1. Service thông thường làm gì?

Một Service loại `ClusterIP` thông thường có IP logic ổn định để client gọi ứng dụng. Dưới tầng mạng, Service dataplane xử lý chuyển tiếp lưu lượng tới các backend phù hợp và sẵn sàng theo cách triển khai cluster.

Ví dụ Service:

```yaml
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

Client gọi tên `web` thường quan tâm **một điểm truy cập dịch vụ**, không cần biết replica nào được chọn.

### 4.2. Headless Service là gì?

**Headless Service** là Service có:

```yaml
spec:
  clusterIP: None
```

Khi Service headless có selector và backend phù hợp, cluster DNS có thể trả về **các địa chỉ IP của endpoint** thay vì một ClusterIP ảo để kube-proxy hoặc dataplane cân bằng theo Service VIP.

Một Service headless dùng cho StatefulSet:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-headless
  namespace: sts-identity-lab
spec:
  clusterIP: None
  selector:
    app: stateful-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Không có ClusterIP ảo không đồng nghĩa thiếu Service.** Đây vẫn là một Service API object dùng để tổ chức endpoint và DNS.

### 4.3. Tại sao StatefulSet thường dùng Service headless?

StatefulSet khai báo `spec.serviceName` trỏ tới tên Service chịu trách nhiệm về domain mạng của các Pod:

```yaml
spec:
  serviceName: nginx-headless
```

Khi kết hợp với Headless Service cùng namespace:

1. StatefulSet đặt tên Pod theo ordinal: `web-0`, `web-1`, `web-2`.
2. Pod được gắn thông tin hostname/subdomain tương ứng với tên Service.
3. DNS trong cluster công bố tên cho Service và, theo điều kiện endpoint, tên riêng của Pod.
4. Client có thể kết nối một thành viên cụ thể bằng `web-1.nginx-headless`, thay vì chỉ gọi ngẫu nhiên một replica.

**StatefulSet controller không tự tạo Headless Service.** Bạn cần khai báo Service đó như một tài nguyên độc lập, bảo đảm `metadata.name` trùng `StatefulSet.spec.serviceName` và cùng namespace.

### 4.4. Sơ đồ luồng truy vấn DNS

```mermaid
flowchart TB
    CL["Pod client trong namespace sts-identity-lab"] --> DNS["CoreDNS / cluster DNS"]
    DNS --> Q{"Tên được truy vấn?"}
    Q -->|"nginx-headless"| ALL["Tập IP endpoint của Service<br/>thường gồm các Pod Ready"]
    Q -->|"web-0.nginx-headless"| P0["IP Pod web-0"]
    Q -->|"web-1.nginx-headless"| P1["IP Pod web-1"]
    Q -->|"web-2.nginx-headless"| P2["IP Pod web-2"]
    ALL --> H["Client chọn và kết nối tới endpoint"]
    P0 --> H
    P1 --> H
    P2 --> H
```

Sơ đồ mô tả DNS phổ biến khi mọi Pod đã sẵn sàng. Trong thực tế, câu trả lời DNS còn phụ thuộc việc Service có selector, trạng thái EndpointSlice, readiness, chính sách `publishNotReadyAddresses`, cluster DNS và bộ nhớ đệm của client.

### 4.5. Truy vấn chung và truy vấn riêng khác nhau

| Tên cần tra | Câu trả lời kỳ vọng khi các Pod sẵn sàng | Trường hợp dùng |
|---|---|---|
| `nginx-headless.sts-identity-lab.svc.cluster.local` | Có thể có nhiều địa chỉ IP endpoint | Tìm tập thành viên có thể kết nối |
| `web-0.nginx-headless.sts-identity-lab.svc.cluster.local` | Địa chỉ của Pod ordinal 0 nếu endpoint được công bố | Gọi seed/member 0 |
| `web-1.nginx-headless.sts-identity-lab.svc.cluster.local` | Địa chỉ của Pod ordinal 1 nếu endpoint được công bố | Gọi member 1 |
| `web-2.nginx-headless.sts-identity-lab.svc.cluster.local` | Địa chỉ của Pod ordinal 2 nếu endpoint được công bố | Gọi member 2 |

Headless Service không tự quyết định client nên gọi replica nào, và cũng không bảo đảm load balancing qua một IP ảo. **Client hoặc ứng dụng** phải xử lý lựa chọn địa chỉ, retry, timeout và failover theo đặc tính workload.

## 5. Service selector, EndpointSlice và readiness quyết định bản ghi DNS

Một hiểu lầm thường gặp là “Pod tên `web-0` tồn tại nghĩa là DNS `web-0.nginx-headless` luôn phân giải được”. Thực tế cần kiểm tra một số điều kiện.

### 5.1. Service selector phải khớp Pod label

Nếu Headless Service khai báo:

```yaml
selector:
  app: stateful-web
```

thì Pod template của StatefulSet phải có label `app: stateful-web`. Nếu Pod dùng `app: web`, Service không chọn những Pod đó; EndpointSlice và DNS có thể không có backend như mong đợi.

Đây là lý do các label selector **ổn định** nên được thiết kế nhất quán ngay từ đầu. Với StatefulSet, `spec.selector.matchLabels` cũng phải khớp Pod template, nhưng **StatefulSet selector và Service selector nằm ở hai đối tượng khác nhau**.

### 5.2. EndpointSlice đóng vai trò gì?

EndpointSlice là API object biểu diễn tập backend và thông tin liên quan của Service. Với Service có selector, Kubernetes controller phù hợp theo dõi Pod và tạo/cập nhật EndpointSlice.

```bash
kubectl -n sts-identity-lab get endpointslices \
  -l kubernetes.io/service-name=nginx-headless
```

Đọc EndpointSlice giúp biết:

- Có những địa chỉ backend nào.
- Endpoint nào được báo Ready hoặc đang trong trạng thái kết thúc.
- Tập endpoint có tương ứng với Pod/Service selector không.

Không nên coi EndpointSlice là nơi để ứng dụng tự ghi đè khi Service đã được quản lý bằng selector. Trong vận hành, dùng Pod/Service manifest và controller làm nguồn trạng thái mong muốn.

### 5.3. Pod NotReady thì sao?

Trong cấu hình Headless Service thông thường, DNS của các endpoint không sẵn sàng có thể **chưa được công bố** như các endpoint Ready. Hệ quả:

1. `web-0` có thể đang `Pending` hoặc `Running` nhưng chưa `Ready`.
2. Service selector vẫn có thể khớp label của Pod.
3. Tên `web-0.nginx-headless...` có thể tạm thời **không có bản ghi DNS sử dụng được**.

Với workload cần các thành viên tìm thấy nhau **trước khi readiness có thể đạt**, việc chỉ chờ một bản ghi DNS sẵn sàng có thể tạo vòng phụ thuộc.

### 5.4. Khi nào dùng `publishNotReadyAddresses`?

Kubernetes cho phép Service khai báo:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peer-discovery
  namespace: example
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: peer-app
  ports:
    - name: peer
      port: 7000
      targetPort: 7000
```

Lựa chọn này có thể hữu ích cho ứng dụng stateful cần **khám phá peer để hoàn tất bootstrap**. Nó làm thay đổi cách endpoint được xem xét để công bố, nên client có thể thấy địa chỉ Pod **chưa sẵn sàng phục vụ ứng dụng**.

**Cảnh báo:** `publishNotReadyAddresses: true` không khiến container khỏe hơn, không sửa readiness probe, không bảo đảm cổng đã mở và không tự tạo quorum. Với Service sử dụng để nhận lưu lượng thông thường, nó có thể khiến client thử kết nối Pod chưa sẵn sàng; phải cân nhắc tách Service discovery và Service client traffic nếu có nhu cầu.

### 5.5. DNS cache và negative caching

Ngay cả sau khi Pod mới đã Ready, truy vấn DNS từ một client có thể vẫn trả kết quả cũ do caching. Nếu trước đó `web-2.nginx-headless` chưa tồn tại, một kết quả “không tìm thấy” cũng có thể bị cache (*negative caching*).

Điều đó có nghĩa:

- Không nên thiết kế ứng dụng chỉ gọi DNS **một lần** khi khởi động rồi coi lỗi là vĩnh viễn.
- Cần retry với backoff hợp lý và giới hạn thời gian theo nhu cầu.
- Không dựa vào một giá trị TTL cố định: cấu hình CoreDNS và thư viện DNS của client có thể khác nhau.
- Cần kiểm tra cả EndpointSlice lẫn DNS khi chẩn đoán tên chưa xuất hiện.

**Ổn định tên ≠ phân giải tức thời ≠ kết nối thành công.** Ba điều này thuộc ba lớp khác nhau.

## 6. Đọc một StatefulSet hoàn chỉnh

Ví dụ dưới đây tạo hai tài nguyên: Headless Service cho DNS và StatefulSet giữ ba Pod NGINX. Dữ liệu NGINX trong ví dụ **không cần lưu bền**; ta chỉ tập trung vào danh tính mạng.

### 6.1. Service headless

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-headless
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  clusterIP: None
  selector:
    app: stateful-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Điểm chính:

- `clusterIP: None` tạo Service headless, không cấp ClusterIP ảo.
- `selector.app=stateful-web` tìm những Pod thuộc workload.
- `ports[].name: http` định nghĩa tên cổng để tra cứu và tham chiếu nhất quán.
- Tên Service `nginx-headless` sẽ được dùng trong `StatefulSet.spec.serviceName`.

### 6.2. StatefulSet và Pod template

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  serviceName: nginx-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: stateful-web
  template:
    metadata:
      labels:
        app: stateful-web
        app.kubernetes.io/name: nginx
        app.kubernetes.io/component: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 128Mi
```

Giải thích theo từng vùng:

| Trường | Ý nghĩa |
|---|---|
| `metadata.name: web` | Tiền tố của tên các Pod `web-0`, `web-1`, `web-2` |
| `spec.serviceName: nginx-headless` | Tên Service chi phối domain mạng ổn định của các Pod |
| `spec.replicas: 3` | Muốn duy trì ba Pod với các ordinal theo cấu hình |
| `spec.podManagementPolicy: OrderedReady` | Mặc định tổ chức việc tạo/xóa Pod có thứ tự |
| `spec.selector.matchLabels` | Bộ label StatefulSet dùng để nhận diện Pod của nó |
| `spec.template.metadata.labels` | Nhãn của các Pod mới; phải khớp StatefulSet selector và nên khớp Service selector |
| `readinessProbe` | Xác định NGINX đã sẵn sàng theo HTTP hay chưa |
| `resources.requests/limits` | Hỗ trợ scheduling và giới hạn tài nguyên |

Các image tag và thời điểm phát hành có thể thay đổi; trong hệ thống nghiêm túc nên **pin image digest**, kiểm tra nguồn image và tính tương thích trước khi dùng. Bài lab yêu cầu có thể kéo được image từ registry.

### 6.3. Tại sao không khai báo volumeClaimTemplates trong ví dụ này?

Mục tiêu bài là quan sát **ordinal, hostname và DNS**. Thêm PVC ngay sẽ làm lab phụ thuộc StorageClass/CSI và backend lưu trữ, có thể khiến Pod `Pending` ở cluster chưa cấu hình storage. Trong production, nếu workload có dữ liệu bền, phải thiết kế lưu trữ riêng; ví dụ ở mục sau minh họa liên kết giữa PVC và ordinal.

## 7. Danh tính mạng không thay thế lưu trữ: volumeClaimTemplates

StatefulSet thường được dùng cùng `volumeClaimTemplates` để cấp một PVC riêng cho mỗi Pod ordinal. Ví dụ trích từ StatefulSet có tên `db`:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
  namespace: database
spec:
  serviceName: db-headless
  replicas: 3
  selector:
    matchLabels:
      app: db
  template:
    metadata:
      labels:
        app: db
    spec:
      containers:
        - name: database
          image: example.invalid/database:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 10Gi
```

**Manifest này chỉ để giải thích**, không phải cấu hình database có thể triển khai an toàn: image không có thật, thiếu thông số ứng dụng, probe, bảo mật, backup, StorageClass và các cơ chế phục hồi/replication.

Với StatefulSet tên `db`, claim template tên `data`, các PVC thường có tên:

```text
data-db-0
data-db-1
data-db-2
```

Liên kết cơ bản:

| Ordinal | Pod name | PVC từ template `data` |
|---:|---|---|
| 0 | `db-0` | `data-db-0` |
| 1 | `db-1` | `data-db-1` |
| 2 | `db-2` | `data-db-2` |

Khi `db-1` bị thay thế bằng Pod mới cùng tên, Pod mới có thể gắn lại PVC `data-db-1` nếu storage và Node cho phép. **PVC không nhất thiết đồng nghĩa dữ liệu được sao chép sang vùng lỗi khác**: đó là trách nhiệm của storage backend và kiến trúc ứng dụng.

### 7.1. PVC retention và xóa StatefulSet

Theo mặc định thông dụng, PVC được tạo từ volumeClaimTemplates **được giữ lại** khi scale down hoặc xóa StatefulSet, để giảm nguy cơ mất dữ liệu ngoài ý muốn. Kubernetes hiện đại có chính sách `persistentVolumeClaimRetentionPolicy` cho phép cấu hình hành vi trong các trường hợp hỗ trợ; không nên suy rằng mọi bản phân phối/phiên bản đều dùng cùng chính sách.

Vì vậy:

- `kubectl delete pod db-1` không mặc định có nghĩa xóa dữ liệu của ordinal 1.
- `kubectl scale statefulset/db --replicas=2` không mặc định xóa PVC `data-db-2`.
- Xóa StatefulSet rồi tạo lại cần được xem xét quyền sở hữu PVC, selector, StorageClass và dữ liệu hiện có.
- Khi cần xóa dữ liệu thật, phải tuân thủ runbook backup, retention và xác nhận phạm vi, không chỉ đọc tên Pod.

### 7.2. Access mode không phải bản kế hoạch failover

PVC `ReadWriteOnce` thường ràng buộc việc mount read-write tới một Node tại một thời điểm theo khả năng backend, không bảo đảm quá trình detach/attach hoàn tất ngay khi Pod chuyển Node. Với lưu trữ cần một Pod độc quyền, có thể cân nhắc `ReadWriteOncePod` ở các CSI environment hỗ trợ.

Nếu Node cũ mất kết nối, Pod mới có thể `Pending`/`ContainerCreating` vì volume chưa attach được. **Ổn định ordinal và DNS không bảo đảm volume sẵn sàng tức thời**.

## 8. Thứ tự tạo/xóa Pod: OrderedReady và Parallel

StatefulSet có thể quản lý Pod theo hai chính sách phổ biến:

| `podManagementPolicy` | Khi scale up | Khi scale down | Điều cần chú ý |
|---|---|---|---|
| `OrderedReady` (mặc định) | Tạo Pod theo thứ tự ordinal tăng dần, chờ điều kiện chạy/Ready phù hợp trước khi tiến Pod tiếp theo | Loại bỏ theo thứ tự ordinal giảm dần với các bảo đảm tương ứng | Hữu ích cho ứng dụng cần bootstrap có thứ tự |
| `Parallel` | Có thể tạo/xóa nhiều Pod theo nhu cầu mà không chờ tuần tự giống OrderedReady | Có thể xử lý song song hơn | Không làm mất danh tính ordinal hoặc tên DNS |

Ví dụ StatefulSet ba replica theo OrderedReady:

```text
Tạo web-0
  -> chờ web-0 Running/Ready
Tạo web-1
  -> chờ web-1 Running/Ready
Tạo web-2
  -> chờ web-2 Running/Ready
```

Nếu `web-0` không thể Ready vì ứng dụng đợi `web-1` trước, các Pod sau có thể chưa được tạo theo chính sách mặc định. Đây là một lý do phải thiết kế bootstrap cẩn thận, không chỉ bật readiness một cách tùy tiện.

**Quan trọng:** `Parallel` chủ yếu thay đổi hành vi **scale**; không nên suy diễn nó xóa mọi quy tắc thứ tự của rolling update. Hành vi cập nhật StatefulSet phụ thuộc `updateStrategy` và các thiết lập liên quan.

### 8.1. RollingUpdate của StatefulSet

StatefulSet thường dùng `updateStrategy: RollingUpdate` theo mặc định. Khi Pod template đổi, controller thay thế Pod theo thứ tự phù hợp (thường từ ordinal lớn xuống nhỏ), quan sát điều kiện readiness trước khi tiếp tục.

```text
StatefulSet web, 3 replicas:
web-0 web-1 web-2

Thay đổi image trong Pod template:
  -> cập nhật web-2
  -> sau khi web-2 sẵn sàng, cập nhật web-1
  -> sau khi web-1 sẵn sàng, cập nhật web-0
```

Cần cân nhắc tính tương thích giữa các phiên bản ứng dụng: trong rollout có thể đồng thời tồn tại nhiều phiên bản. Hệ thống dữ liệu phân tán có thể có yêu cầu quorum, schema/format, protocol hoặc lịch upgrade khác nhiều so với ứng dụng HTTP stateless.

### 8.2. OnDelete và partition

Với `updateStrategy.type: OnDelete`, khi Pod template thay đổi, controller không chủ động rolling replace Pod đang chạy; việc Pod được xóa/tạo lại trở thành thao tác cần quy trình quản lý.

Với RollingUpdate, `rollingUpdate.partition` có thể dùng để giới hạn ordinal nào nhận Pod template mới trong quá trình cập nhật. Đây là cơ chế hữu ích cho một số cách thử phiên bản, nhưng không thay thế backup hoặc rollback dữ liệu.

**Tránh thay đổi update strategy hoặc partition trên cụm dữ liệu thật chỉ để quan sát.** Nếu rollout bị kẹt do readiness, cần tìm nguyên nhân; trong một số tình huống không thể chỉ sửa lại template là tự động giải quyết Pod đã được tạo từ revision lỗi mà không có bước vận hành tiếp theo.

## 9. Ứng dụng có được “gán vai trò” nhờ ordinal không?

Bạn có thể nhìn Pod `db-0` và nghĩ “ordinal 0 chắc chắn là leader”. Kubernetes **không** cam kết điều đó.

StatefulSet cung cấp:

- Tên Pod ổn định theo ordinal.
- Đường DNS riêng cho từng Pod khi mạng, Service và DNS hoạt động.
- Liên kết thông thường giữa ordinal và PVC khi cấu hình.
- Một số bảo đảm thứ tự trong thao tác tạo/xóa/cập nhật.

StatefulSet **không** tự cung cấp:

- Leader election.
- Quorum, consensus, replication hoặc snapshot dữ liệu.
- Phân bổ shard và tái cân bằng.
- Bảo đảm dữ liệu nhất quán hoặc không mất dữ liệu.
- Tự động nhận biết Pod nào là primary/replica và chuyển hướng ghi.

Một số ứng dụng **chủ đích** dùng ordinal 0 làm seed để khám phá peer ban đầu. Nhưng “seed” không nhất thiết là “leader”, và leader có thể chuyển sang ordinal khác sau failover. Nếu cần route ghi đến primary hiện tại, nên dùng cơ chế ứng dụng/Operator hoặc Service được cập nhật theo vai trò hiện hành, thay vì hard-code `web-0` là primary mãi mãi.

### 9.1. Phân biệt bootstrap và steady state

Trong thời điểm khởi động:

1. `web-0` có thể cần xuất hiện trước để cung cấp endpoint seed.
2. `web-1` liên hệ với `web-0.nginx-headless` rồi gia nhập cụm.
3. `web-2` tìm các peer qua DNS.
4. Khi cụm đã vận hành, ứng dụng vẫn phải tự xử lý thành viên tạm mất kết nối, retry, phát hiện split-brain và thay đổi vai trò.

Nếu readiness của `web-0` yêu cầu đã có đủ ba peer, trong khi OrderedReady chưa tạo `web-1`/`web-2` cho đến khi `web-0` Ready, hệ thống có thể **deadlock khi bootstrap**.

Đây là lỗi thiết kế probe/quy trình khởi động, không đơn thuần là lỗi DNS. Cân nhắc phân biệt readiness phục vụ client và trạng thái đủ điều kiện tham gia discovery; dùng `publishNotReadyAddresses` có chủ đích hoặc thay quy trình bootstrap khi ứng dụng thực sự yêu cầu.

## 10. Lab thực hành: theo dõi ordinal, hostname và DNS

### 10.1. Điều kiện và phạm vi an toàn

Lab dùng **một cluster kind riêng** và Namespace `sts-identity-lab`. Bạn cần:

- `kubectl`, `kind` và container engine được kind hỗ trợ.
- Quyền tạo/xóa cluster local, Namespace, Service, StatefulSet và Pod thử nghiệm.
- Node có đủ CPU/RAM/đĩa, kết nối đến image registry.
- Không có cluster kind tên `sts-identity-lab` thuộc người khác.

Chỉ sử dụng lệnh sửa/xóa trên cluster lab bạn sở hữu. Các tên context trong ví dụ được chỉ định tường minh để giảm nguy cơ thao tác nhầm môi trường.

### 10.2. Tạo và xác minh cluster

```bash
# Kiểm tra công cụ và các cluster kind đã có
kubectl version --client
kind version
kind get clusters

# Chỉ chạy khi chưa có cluster này và bạn được phép tạo lab
kind create cluster --name sts-identity-lab

# kind thường tạo context với tiền tố kind-
kubectl config get-contexts
kubectl --context kind-sts-identity-lab cluster-info
kubectl --context kind-sts-identity-lab get nodes -o wide
```

Nếu cluster không Ready, kiểm tra container engine, image registry, mạng Pod và Node resources trước khi tiếp tục. Không cố xóa hoặc sửa thành phần mạng của một cluster khác.

### 10.3. Tạo Namespace riêng

Trước khi tạo:

```bash
kubectl --context kind-sts-identity-lab \
  get namespace sts-identity-lab
```

Nếu trả `NotFound` đúng như kỳ vọng và cluster thuộc quyền bạn:

```bash
kubectl --context kind-sts-identity-lab \
  create namespace sts-identity-lab
```

Nếu Namespace đã tồn tại và có tài nguyên không thuộc lab của bạn, chọn namespace mới và sửa lại **tất cả** manifest/tên DNS/lệnh bên dưới. Đừng apply đè workload của người khác.

### 10.4. Lưu file `web-stateful.yaml`

Đây là manifest **đầy đủ** cho Headless Service và StatefulSet:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-headless
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  clusterIP: None
  selector:
    app: stateful-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  serviceName: nginx-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: stateful-web
  template:
    metadata:
      labels:
        app: stateful-web
        app.kubernetes.io/name: nginx
        app.kubernetes.io/component: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 128Mi
```

Điểm đáng chú ý: **Service và StatefulSet cùng namespace**, `spec.serviceName` đúng tên Service, và label `app: stateful-web` xuất hiện ở cả Service selector lẫn Pod template. Đây là các điều kiện cơ bản để DNS chọn đúng Pod.

### 10.5. Kiểm tra trước khi áp dụng

```bash
# Namespace đã tồn tại nên có thể dry-run phía server
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  apply --dry-run=server -f web-stateful.yaml -o yaml

# Diff so với trạng thái hiện có; exit code 1 thường là có khác biệt
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  diff -f web-stateful.yaml

# Chỉ áp dụng khi đã đối chiếu đích và manifest
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  apply -f web-stateful.yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  rollout status statefulset/web --timeout=180s
```

Nếu image không kéo được, Node thiếu tài nguyên hoặc Pod không Ready, OrderedReady có thể khiến replica tiếp theo chưa xuất hiện. Khi đó đọc Pod Events và nguyên nhân thay vì tăng timeout mãi.

### 10.6. Quan sát ordinal và thứ tự tạo Pod

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get statefulset web

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -o wide

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web --show-labels

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  describe statefulset web
```

Khi thành công, bạn thấy ba Pod `web-0`, `web-1`, `web-2`. Giá trị `READY` thường là `1/1` cho từng Pod khi NGINX phục vụ HTTP ổn định.

Các cột IP/Node không giống nhau giữa các cluster là bình thường. Kiểm tra `statefulset.kubernetes.io/pod-name` và, nếu được gắn, `apps.kubernetes.io/pod-index`. Không nên tự gắn lại các label hệ thống để làm sai danh tính.

### 10.7. Đọc hostname và subdomain của Pod

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-0 \
  -o jsonpath='{.metadata.name}{"\n"}{.spec.hostname}{"\n"}{.spec.subdomain}{"\n"}{.status.podIP}{"\n"}{.metadata.uid}{"\n"}'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec web-1 -c nginx -- hostname
```

Thứ tự các dòng JSONPath trên là:

1. `metadata.name`.
2. `spec.hostname`.
3. `spec.subdomain`.
4. `status.podIP`.
5. `metadata.uid`.

Kỳ vọng quan sát hostname `web-0` với subdomain `nginx-headless` (và `web-1` khi chạy `hostname` trong container). Nếu image không có tiện ích `hostname`, dùng PodSpec/Pod status; không cần thay image production chỉ để xem lệnh.

### 10.8. Xác minh Service thực sự headless

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get service nginx-headless -o wide

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get service nginx-headless \
  -o jsonpath='{.spec.clusterIP}{"\n"}{.spec.selector}{"\n"}'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get endpointslices -l kubernetes.io/service-name=nginx-headless -o yaml
```

Trường `spec.clusterIP` phải có giá trị `None`. EndpointSlice cho thấy địa chỉ và trạng thái endpoint được tạo từ Pod phù hợp; cần đối chiếu với Pod IP/Ready hiện tại.

### 10.9. Tạo Pod kiểm tra DNS

Ta dùng một Pod BusyBox để tra DNS **từ trong namespace lab**. Đây là Pod debug, không thuộc StatefulSet:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  run dns-client --image=busybox:1.36 --restart=Never \
  --command -- /bin/sh -c 'sleep 3600'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  wait --for=condition=Ready pod/dns-client --timeout=120s
```

Đọc DNS search path:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- cat /etc/resolv.conf
```

Tra tên chung:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup nginx-headless.sts-identity-lab.svc.cluster.local
```

Kỳ vọng khi ba Pod Ready: có thể nhận được nhiều địa chỉ backend. **Đừng coi thứ tự IP trả về là thứ tự ordinal**; DNS có thể trả địa chỉ theo thứ tự khác.

Tra tên riêng:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-0.nginx-headless.sts-identity-lab.svc.cluster.local

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-1.nginx-headless.sts-identity-lab.svc.cluster.local

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-2.nginx-headless.sts-identity-lab.svc.cluster.local
```

So sánh các địa chỉ trả về với `kubectl get pods -o wide`. Tên `web-1.nginx-headless...` phải liên hệ tới **member 1**, không phải một Pod ngẫu nhiên như khi gọi Service ClusterIP thông thường.

Thử kết nối HTTP tới thành viên cụ thể:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- wget -q -O - http://web-0.nginx-headless:80/

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- wget -q -O - http://web-1.nginx-headless:80/
```

Nếu DNS và mạng Pod/Service hoạt động, BusyBox nhận nội dung trang mặc định NGINX. Thí nghiệm này **chưa kiểm chứng TLS, replication, dữ liệu bền hoặc failover ứng dụng**.

### 10.10. Scale và xem danh tính ordinal mới

Chỉ trên lab:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  scale statefulset/web --replicas=4

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  rollout status statefulset/web --timeout=180s

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -o wide
```

Kỳ vọng có thêm Pod `web-3`. Thử:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-3.nginx-headless.sts-identity-lab.svc.cluster.local
```

Sau đó giảm về 3 replica:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  scale statefulset/web --replicas=3

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -w
```

Dừng watch bằng `Ctrl+C`. Khi scale down, `web-3` không còn thuộc tập ordinal mong muốn. Nếu DNS client còn cache bản ghi cũ, kết quả có thể chưa thay đổi tức thì; không dùng một lần `nslookup` làm bằng chứng duy nhất.

### 10.11. Xóa Pod ordinal 1 và quan sát tái tạo

Ta muốn kiểm tra **cùng tên nhưng UID khác**. Trước khi xóa, ghi lại:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-1 \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.status.podIP}{"\n"}'
```

Chỉ khi chắc chắn đây là cluster lab của mình:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  delete pod web-1

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -w
```

Sau khi Pod mới được tạo và Ready, nhấn `Ctrl+C` rồi đọc:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-1 \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.status.podIP}{"\n"}'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-1.nginx-headless.sts-identity-lab.svc.cluster.local
```

Kết quả quan trọng:

- **Tên Pod vẫn là `web-1`**, vì StatefulSet phải duy trì ordinal 1.
- **UID thay đổi**, vì Pod cũ đã bị xóa và Pod mới là object khác.
- Pod IP có thể đổi hoặc tình cờ được cấp lại như cũ; **không có bảo đảm giữ IP**.
- FQDN dự kiến vẫn cùng một chuỗi nhưng DNS cần thời gian hội tụ và endpoint Ready.
- Không thể suy ra có dữ liệu cũ vì lab **không dùng PVC**.

Trong thực tế, Pod mới vẫn có thể chưa Ready do image, scheduling, CNI, volume hoặc lỗi ứng dụng; StatefulSet không tạo sẵn khả năng chữa mọi sự cố.

### 10.12. Dọn dẹp lab

Chỉ thực hiện nếu Service, StatefulSet, Pod DNS và cluster đều được tạo **riêng cho bài này**:

```bash
kubectl --context kind-sts-identity-lab cluster-info
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get statefulset,service,pods

# Xóa đúng Pod debug riêng
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  delete pod dns-client

# Xóa các tài nguyên được quản lý trong web-stateful.yaml
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  delete -f web-stateful.yaml

# Chỉ xóa Namespace nếu không có dữ liệu/tài nguyên của người khác
kubectl --context kind-sts-identity-lab \
  delete namespace sts-identity-lab

# Chỉ xóa cluster local này nếu chắc chắn không còn workload cần giữ
kind delete cluster --name sts-identity-lab
```

**Không dùng lệnh này cho StatefulSet dữ liệu thật.** Xóa StatefulSet hoặc Namespace có thể ảnh hưởng PVC và dữ liệu theo chính sách retention đã cấu hình; hãy xác định chính sách cùng backup trước khi xóa bất kỳ StatefulSet production nào.

## 11. Chẩn đoán khi Pod đúng tên nhưng DNS không phân giải

Một lỗi hay gặp là `web-1` đã hiện trong `kubectl get pods`, nhưng `nslookup web-1.nginx-headless` thất bại. Đừng vội cài lại CoreDNS; phân tích từng tầng.

### 11.1. Quy trình theo thứ tự

1. **Đúng cluster/namespace?** Kiểm tra `--context`, `-n` và tên đầy đủ của Pod.
2. **Pod tồn tại và đã được gán IP?** Xem `get pod -o wide`, conditions, Events.
3. **Governing Service có đúng tên?** So sánh `StatefulSet.spec.serviceName` với `Service.metadata.name`.
4. **Service có thật sự headless?** Xem `Service.spec.clusterIP` có `None` không.
5. **Service selector có khớp Pod labels?** Xem `spec.selector` và `Pod.metadata.labels`.
6. **Pod đã Ready?** Nếu chưa, địa chỉ có thể không được công bố theo chính sách mặc định.
7. **EndpointSlice có backend?** Xem địa chỉ, hostname và điều kiện endpoint.
8. **DNS trong Pod client có đúng không?** Kiểm tra `/etc/resolv.conf`, CoreDNS, network và NetworkPolicy.
9. **Có caching âm hoặc DNS cache phía client không?** Thử lại sau thời gian phù hợp, kiểm chứng từ một Pod mới nếu cần.

### 11.2. Các lệnh chỉ đọc hỗ trợ

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get statefulset web -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get service nginx-headless -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-1 -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get endpointslices -l kubernetes.io/service-name=nginx-headless -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  describe pod web-1

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Nếu cần kiểm tra DNS cluster:

```bash
kubectl --context kind-sts-identity-lab -n kube-system \
  get pods,services

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- cat /etc/resolv.conf
```

Trong managed Kubernetes, tên Deployment/label CoreDNS có thể khác hoặc nhà cung cấp quản lý một phần cluster DNS. Kiểm tra theo bản phân phối, không mặc định mọi cluster đều dùng cấu trúc Pod hệ thống giống kind.

### 11.3. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên xem |
|---|---|---|
| Không thấy `web-1` | StatefulSet chưa tạo tới ordinal 1 do OrderedReady chờ `web-0`, replica nhỏ hơn 2 hoặc lỗi controller | `get sts`, Pod/Events của ordinal thấp |
| `web-1` Pending | Scheduling, resource requests, volume hoặc node affinity | `describe pod` và Node conditions |
| `web-1` Running nhưng NotReady | Readiness probe không đạt, ứng dụng chưa lên | Pod conditions, log, Events |
| Service không có ClusterIP | **Bình thường** nếu `clusterIP: None` | Kiểm tra Service headless thay vì coi là lỗi |
| Service headless không có endpoint | Selector sai, Pod chưa sẵn sàng, không có Pod | So sánh Service selector, Pod labels và EndpointSlice |
| `web-1.nginx-headless` không tồn tại | Sai `serviceName`, namespace/domain hoặc chưa publish endpoint | `get sts/svc/pod/endpointslice`, DNS từ Pod |
| Tra tên Service chung ra nhiều IP | **Bình thường** với Headless Service có nhiều endpoint | So sánh với Pod IP và readiness |
| Sau xóa Pod DNS vẫn ra IP cũ | Client/CoreDNS caching hoặc endpoint chưa hội tụ | EndpointSlice, thử từ client mới, retry |
| Tên phân giải nhưng TCP thất bại | Pod chưa phục vụ cổng, ứng dụng lỗi, NetworkPolicy/CNI, address cũ | Endpoint Ready, container port, log và policy |
| Pod ordinal mới không nhận volume | PVC Pending/attach/mount hoặc StorageClass/CSI lỗi | `get pvc`, Events, backend storage |
| Scale up mãi không có Pod ordinal tiếp theo | OrderedReady bị chặn bởi replica trước chưa Ready | `get pods -w`, `describe sts/pod` |
| Cluster có Service proxy thay thế kube-proxy | Không phải lỗi của Headless Service | Kiểm chứng DNS/endpoint, không suy luận từ DaemonSet |

### 11.4. Đừng chữa DNS bằng cách bỏ readiness vô điều kiện

Nếu bỏ readiness probe hoặc bật `publishNotReadyAddresses` mà không hiểu lý do, bạn có thể làm ứng dụng client kết nối tới Pod chưa hoàn tất bootstrap. Với hệ thống stateful, hậu quả có thể là kết nối lỗi hàng loạt hoặc thao tác vào replica chưa đồng bộ.

Hãy xác định **mục đích của tên**:

- Dùng cho **peer discovery/bootstrap**: cần thấy thành viên sớm, có retry và ứng dụng tự xác minh trạng thái.
- Dùng cho **client serving**: thường nên ưu tiên các backend Ready, hoặc có một Service riêng route tới vai trò hiện hành.

Không nên gộp hai nhu cầu khác nhau vào một giả định “có DNS nghĩa là dùng được”.

## 12. Mô hình thực tế: cluster database ba thành viên

Một database phân tán có thể định nghĩa:

```text
Namespace: database
StatefulSet: ledger
Headless Service: ledger-peers

ledger-0.ledger-peers.database.svc.cluster.local
ledger-1.ledger-peers.database.svc.cluster.local
ledger-2.ledger-peers.database.svc.cluster.local
```

Khi một member bị crash, controller cố duy trì một Pod có tên ordinal đó; khi Pod mới được chạy, nó có thể tìm lại các peer qua DNS. Nếu có PVC gắn với ordinal, Pod mới có thể tìm thấy dữ liệu cũ.

Nhưng để hệ thống thật an toàn:

1. Ứng dụng/Operator phải hiểu **ai là member**, cách xác thực peer và quá trình gia nhập/rời cụm.
2. Có cơ chế **leader election hoặc consensus** thích hợp; không mặc định ordinal 0 là primary.
3. Có replication và quorum hợp lý để tránh mất dữ liệu/split-brain.
4. Có backup/snapshot và quy trình recovery được kiểm thử.
5. Có readiness/startup/liveness đúng với semantics của database, không gây restart khi chỉ tạm thiếu peer.
6. Có StorageClass/CSI hỗ trợ yêu cầu volume, topology và khả năng attach/detach.
7. Có NetworkPolicy/TLS/RBAC/secrets phù hợp; Service headless không phải biện pháp bảo mật.
8. Có giám sát replication lag, leader status, disk capacity, latency, error rate và lịch nâng cấp.

### 12.1. Hai Service cho hai mục tiêu

Một thiết kế thường gặp là:

- `ledger-peers` (headless): dùng **DNS danh tính từng member** cho giao tiếp peer-to-peer.
- `ledger-client` (ClusterIP hoặc Service do Operator cập nhật selector): cung cấp **địa chỉ ứng dụng client** theo chính sách định tuyến, có thể chỉ tới primary hiện hành hoặc tập replica phù hợp.

Đừng dùng truy vấn tên headless làm cơ chế chọn leader ngẫu nhiên. Nếu client phải ghi vào primary, lớp điều phối ứng dụng phải biết primary là ai và cập nhật routing/failover.

### 12.2. Điều gì xảy ra khi ordinal 1 chết?

```mermaid
sequenceDiagram
    participant A as Ứng dụng client/peer
    participant DNS as Cluster DNS
    participant C as StatefulSet controller
    participant S as Scheduler
    participant K as kubelet/runtime
    A->>DNS: Resolve ledger-1.ledger-peers
    DNS-->>A: Địa chỉ hiện có (nếu Ready/published)
    Note over K: Pod ledger-1 bị xóa/thất bại
    C->>S: Cần Pod ledger-1 mới
    S->>K: Gán Pod mới tới Node thích hợp
    K-->>C: Pod mới có UID/IP được cấp
    Note over DNS: EndpointSlice/DNS cập nhật bất đồng bộ
    A->>DNS: Retry resolve ledger-1.ledger-peers
    DNS-->>A: IP mới khi endpoint được công bố
    A->>K: Kết nối lại theo protocol ứng dụng
```

Sơ đồ là mô hình chung, không cam kết mọi Pod sẽ được thay thế ngay hoặc DNS luôn có record tại mọi thời điểm. Nếu volume chưa attach, Node thiếu tài nguyên hoặc cluster mất quorum, ứng dụng vẫn cần quy trình phục hồi của riêng nó.

## 13. Các lỗi tư duy thường gặp

**Sai:** “StatefulSet đảm bảo Pod IP không đổi.”  
**Đúng:** ordinal và tên DNS ổn định theo mô hình; Pod IP có thể đổi khi tái tạo.

**Sai:** “`web-0` có cùng tên thì chắc là cùng Pod.”  
**Đúng:** đối chiếu UID; StatefulSet có thể tạo Pod mới cùng tên sau khi Pod cũ bị xóa.

**Sai:** “Tạo StatefulSet là Kubernetes tự tạo Headless Service.”  
**Đúng:** Service phải được khai báo riêng, khớp `serviceName` và có cấu hình network/selector phù hợp.

**Sai:** “Headless Service có một ClusterIP cố định giống Service thường.”  
**Đúng:** `clusterIP: None`; DNS thường công bố các địa chỉ endpoint thay vì một Service VIP.

**Sai:** “DNS tìm được Pod thì ứng dụng chắc chắn Ready.”  
**Đúng:** readiness, `publishNotReadyAddresses`, cache và trạng thái kết nối là các điều kiện riêng.

**Sai:** “Bật `publishNotReadyAddresses` làm ứng dụng đạt readiness.”  
**Đúng:** chỉ thay đổi cách công bố endpoint; không kiểm tra hay sửa tình trạng ứng dụng.

**Sai:** “Ordinal 0 mặc định là database primary.”  
**Đúng:** Kubernetes không cấp vai trò primary; cần logic ứng dụng/Operator/quorum.

**Sai:** “Scale StatefulSet đồng nghĩa dữ liệu được cân bằng an toàn.”  
**Đúng:** controller quản lý Pod, còn dữ liệu/shard/replication cần cơ chế riêng.

**Sai:** “Xóa Pod sẽ xóa PVC theo Pod.”  
**Đúng:** PVC từ volumeClaimTemplates có vòng đời/retention riêng, thông thường được giữ lại.

**Sai:** “Parallel làm StatefulSet giống hệt Deployment.”  
**Đúng:** ordinal, tên Pod và danh tính mạng/lưu trữ vẫn được StatefulSet duy trì; thay đổi chủ yếu là trình tự quản lý Pod trong một số thao tác.

## 14. Vận hành an toàn và cập nhật có kiểm soát

### 14.1. Trước khi scale hoặc xóa Pod

1. Xác minh context, namespace, tên StatefulSet và owner của workload.
2. Đọc `replicas`, `podManagementPolicy`, `updateStrategy` và revision hiện tại.
3. Kiểm tra Pod/Node/EndpointSlice/PVC, các thành viên đang Ready và khả năng quorum của ứng dụng.
4. Đọc runbook ứng dụng: có cần drain, remove member, snapshot hoặc tắt ghi trước khi giảm replica không?
5. Xác nhận backup và đường phục hồi cho dữ liệu quan trọng.
6. Thao tác theo quy trình được duyệt rồi quan sát Pod Ready, DNS, replication, metric ứng dụng.

Đừng dùng `kubectl delete pod ... --force --grace-period=0` như cách khắc phục thông thường đối với database: xóa cưỡng bức có thể làm khó xác định tiến trình cũ đã thực sự dừng hay chưa, tăng rủi ro truy cập đồng thời vào dữ liệu hoặc split-brain theo mô hình ứng dụng.

### 14.2. Giám sát cả Kubernetes và ứng dụng

| Tầng | Tín hiệu nên quan sát |
|---|---|
| Controller | `StatefulSet.status.replicas`, `readyReplicas`, `currentReplicas`, `updatedReplicas`, revision |
| Pod | Phase, conditions, readiness, restartCount, Events, Node |
| Networking | Service headless, EndpointSlice, DNS resolution, kết nối peer |
| Storage | PVC Bound, PV, attach/detach, disk usage, I/O latency |
| Ứng dụng | Quorum, leader/primary, replication lag, health, throughput, lỗi dữ liệu |
| Bảo mật | RBAC, ServiceAccount, NetworkPolicy, TLS/mTLS, quyền Secret và volume |

Một StatefulSet có `3/3 Ready` chưa chắc database có quorum hoặc đã đồng bộ dữ liệu đúng. Ngược lại, nếu thành viên 2 đang resync, ứng dụng có thể cố tình chưa đánh dấu Ready trong một thời gian.

### 14.3. Bảo mật tên DNS theo ordinal

Tên `ledger-0.ledger-peers...` giúp phát hiện/định tuyến tới Pod, **không xác thực danh tính mạng**. Một peer thực nên xác minh chứng chỉ/định danh/khóa theo protocol, không tin “hostname có hậu tố `-0`” là đủ.

Headless Service cũng **không tự giới hạn truy cập mạng**. Dùng NetworkPolicy (khi plugin mạng thực thi), TLS, cơ chế xác thực ứng dụng và giới hạn quyền Kubernetes API phù hợp. Tránh đưa token/bí mật vào label hoặc annotation chỉ để Pod khác đọc được.

## 15. Bài tập tự kiểm tra

### Bài 1 — Tính tên Pod theo ordinal

Cho StatefulSet `cache` trong namespace `platform`, `replicas: 4` và mặc định ordinal bắt đầu từ 0. Hãy liệt kê:

- Tên bốn Pod.
- Pod nào được bổ sung khi tăng replicas lên 5.
- Những ordinal nào không còn mong muốn khi giảm replicas xuống 2.
- Vì sao UID của `cache-1` có thể khác trước dù tên vẫn giống?

**Gợi ý:** thứ tự `cache-0` đến `cache-3`, tăng thêm `cache-4`; khi giảm còn 2 giữ `cache-0` và `cache-1`.

### Bài 2 — Tính FQDN

Cho:

```text
StatefulSet = ledger
Namespace   = database
serviceName = ledger-peers
replicas    = 3
clusterDomain = cluster.local
```

Hãy viết:

1. Tên Pod ordinal 2.
2. FQDN của Pod ordinal 2.
3. FQDN của Service headless.
4. Hai điều kiện về Service/Pod mà bạn kiểm tra khi FQDN Pod không phân giải.

**Gợi ý:** `ledger-2.ledger-peers.database.svc.cluster.local` là FQDN Pod; `ledger-peers.database.svc.cluster.local` là tên Service.

### Bài 3 — Tìm lỗi YAML

StatefulSet:

```yaml
metadata:
  name: web
spec:
  serviceName: web-peers
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
```

Headless Service:

```yaml
metadata:
  name: web-headless
spec:
  clusterIP: None
  selector:
    app: other-web
```

Hãy chỉ ra ít nhất **hai điểm không nhất quán** khiến Service/DNS không cung cấp đúng danh tính theo kỳ vọng và viết lại các trường cần thiết. Bạn cần giữ nguyên selector StatefulSet hay chỉnh tên Service cho phù hợp với thiết kế gốc?

### Bài 4 — Headless không có ClusterIP

Một kỹ sư thấy `kubectl get svc nginx-headless` có cột ClusterIP là `None` và kết luận “Service bị lỗi”. Hãy giải thích:

- `clusterIP: None` có ý nghĩa gì?
- Khi Service có ba backend Ready, câu trả lời DNS cho tên chung thường khác Service ClusterIP thông thường ra sao?
- Client nên dùng tên chung hay tên riêng `web-1.nginx-headless` khi cần gửi lệnh đến một member cụ thể?

### Bài 5 — Vòng phụ thuộc readiness

Một StatefulSet dùng `OrderedReady`; `db-0` chỉ đạt readiness khi kết nối được `db-1` và `db-2`. Nhưng hai Pod sau mãi chưa xuất hiện. Hãy giải thích nguyên nhân và cân nhắc:

- Quy trình bootstrap của database có yêu cầu sai không?
- Có nên tách tiêu chí peer discovery khỏi readiness phục vụ client không?
- `publishNotReadyAddresses` giúp gì và rủi ro gì?
- Dùng `Parallel` có giải quyết hoàn toàn vấn đề quorum và replication không?

### Bài 6 — Kịch bản thay thế Pod

Ghi nhận trước khi xóa `web-1`:

```text
name = web-1
uid  = 1234-OLD
ip   = 10.244.1.8
```

Sau khi StatefulSet tạo lại:

```text
name = web-1
uid  = 5678-NEW
ip   = 10.244.2.11
```

Hãy phân biệt **cái gì đã giữ ổn định**, **cái gì thay đổi** và DNS cần cập nhật ở tầng nào. Nếu workload có PVC từ template `data`, tên PVC của ordinal 1 sẽ theo mẫu nào?

### Bài 7 — Phân biệt leader với ordinal

Một database ba thành viên dùng ordinal 0, 1, 2. Sau sự cố Node, ứng dụng tự bầu ordinal 2 làm leader. Vì sao không nên buộc mọi client ghi vào `db-0.db-headless` chỉ vì nó là “Pod đầu tiên”? Hãy đề xuất cơ chế khám phá leader hoặc routing đúng với ứng dụng.

### Câu hỏi ghi nhớ

1. StatefulSet quản lý Pod trực tiếp hay qua ReplicaSet như Deployment?
2. Ordinal có thay đổi khi Pod bị thay thế nhưng vẫn ở cùng vị trí replica không?
3. Pod name, Pod UID và Pod IP khác nhau thế nào về tính ổn định?
4. `spec.serviceName` tham chiếu tài nguyên nào và tài nguyên đó có được StatefulSet tự tạo không?
5. Vì sao Headless Service dùng `clusterIP: None`?
6. DNS cho tên Service headless và tên Pod cụ thể khác nhau ra sao?
7. Tại sao DNS của Pod chưa Ready có thể chưa có record?
8. `publishNotReadyAddresses: true` có làm Pod đạt readiness không?
9. Mặc định `OrderedReady` tạo các Pod theo thứ tự nào?
10. `Parallel` có làm mất quy tắc tên `web-0`, `web-1` không?
11. PVC tạo bởi `volumeClaimTemplates` gắn với ordinal bằng tên như thế nào?
12. StatefulSet có tự triển khai replication/quorum/leader election cho ứng dụng không?
13. Khi scale down, vì sao phải kiểm tra chính sách retention và backup?
14. Vì sao tên DNS ổn định không có nghĩa các kết nối mạng cũ tiếp tục hoạt động?
15. Khi FQDN của Pod không phân giải, bạn sẽ kiểm tra Service, EndpointSlice, readiness và DNS cache theo thứ tự nào?

## 16. Tổng kết

**Ordinal** là nền tảng của danh tính StatefulSet: các Pod được đặt tên theo dạng `<StatefulSet>-<ordinal>`, nhờ đó thành viên có thể được nhận diện lại sau khi Pod bị thay thế. **Pod name/hostname và DNS FQDN** có thể ổn định theo ordinal, còn **UID, Pod IP và Node** có thể thay đổi.

**Headless Service** có `clusterIP: None`, được tạo **riêng** và liên kết qua `StatefulSet.spec.serviceName`, giúp công bố DNS cho tập endpoint và từng Pod cụ thể. Việc DNS thực sự có bản ghi phụ thuộc selector, readiness, EndpointSlice, `publishNotReadyAddresses` và bộ nhớ đệm; phân giải được tên cũng chưa đảm bảo ứng dụng sẵn sàng.

**StatefulSet không tự làm database trở nên an toàn.** Thứ tự tạo/xóa, tên DNS và PVC theo ordinal chỉ là các cơ chế Kubernetes cung cấp. Dữ liệu bền, replication, leader election, quorum, backup, TLS, NetworkPolicy, tài nguyên và quy trình nâng cấp vẫn cần thiết kế ở tầng ứng dụng và nền tảng.

Khi nắm vững ranh giới này, bạn có thể sử dụng StatefulSet cho workload có danh tính ổn định, kiểm tra network discovery có hệ thống và triển khai, giám sát, khắc phục sự cố theo nguyên tắc trạng thái mong muốn mà không nhầm “tên Pod ổn định” với “toàn hệ thống luôn sẵn sàng”.
