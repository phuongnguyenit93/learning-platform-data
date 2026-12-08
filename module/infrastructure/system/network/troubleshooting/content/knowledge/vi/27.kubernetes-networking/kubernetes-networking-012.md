# Dùng Pod chẩn đoán hoặc ephemeral container đúng ngữ cảnh cần kiểm tra

## Mục tiêu học tập

Trong chương **Kubernetes** của mô-đun **NETWORK_TROUBLESHOOTING**, một tình huống quen thuộc là: Pod ứng dụng `shop/web-7a` không gọi được Service `api.shop.svc.cluster.local:8080`, nhưng kỹ sư tạo một Pod `debug` rồi dùng `curl` thấy HTTP 200 và kết luận “mạng Kubernetes không lỗi”. Kết luận đó có thể sai: Pod chẩn đoán mới có **PodIP, node, labels, NetworkPolicy, service account, DNS policy và service-mesh interception khác** Pod đang gặp lỗi.

Chiều ngược lại cũng xảy ra: image ứng dụng dạng distroless không có `sh`, `curl`, `ss` hoặc `tcpdump`. Việc `kubectl exec ... -- sh` thất bại với thông báo không tìm thấy executable **không phải** bằng chứng container không có kết nối mạng. Đúng lúc này, **ephemeral container** có thể cho phép quan sát **trong cùng Pod network namespace**, nhưng nó vẫn là **container khác** với filesystem, process identity, environment và một số ngữ cảnh khác.

Bài học hướng dẫn chọn phương án phù hợp cho từng câu hỏi, thu bằng chứng từ DNS/IP/route/TCP/TLS/HTTP, EndpointSlice, NetworkPolicy, proxy và logs, đồng thời đánh giá giới hạn của mỗi phép đo. Mục tiêu không phải “cứ thêm container debug là biết nguyên nhân”, mà là **tạo phép thử phản ánh đúng đường mạng đang lỗi với tác động nhỏ nhất**.

Sau bài học, người học có thể:

1. Phân biệt quan sát chỉ đọc, `kubectl exec`, ephemeral container, Pod chẩn đoán độc lập, Pod sao chép và node-level debug.
2. Nêu rõ **network namespace**, **process namespace**, Kubernetes namespace, PodIP, node, source IP, labels/NetworkPolicy, DNS, service account, volume, proxy/TLS environment khác nhau thế nào.
3. Chọn **ephemeral container** khi cần quan sát socket/route/DNS trong chính network namespace Pod đích mà image ứng dụng thiếu công cụ, hiểu vai trò và giới hạn của `--target`.
4. Chọn **Pod chẩn đoán riêng** khi cần so vùng mạng, namespace, node, DNS/egress hoặc Service từ một nguồn thử độc lập, không lầm nó là replica đồng nhất của Pod lỗi.
5. Đọc RBAC, PodSecurity/admission, image trust, network policy, service mesh và resource impact trước khi tạo tiến trình/container mới.
6. Dùng các lệnh có giới hạn để phân biệt DNS NXDOMAIN/SERVFAIL/timeout, route, TCP refused/timeout, TLS alert, HTTP/gRPC timeout.
7. Thiết kế phép so **nguồn bị lỗi – nguồn đối chứng**, cùng timestamp, địa chỉ đích/port/protocol, đồng thời ghi lại những thuộc tính không giống nhau.
8. Biết khi nào packet capture ở Pod, node, hoặc cả hai có giá trị; không coi capture thiếu gói là bằng chứng router drop nếu collector bị mất gói.
9. Ghi báo cáo có bằng chứng, giả thuyết cạnh tranh và điều kiện canary/rollback cho bất kỳ thay đổi nào được đề xuất.

> **Nguyên tắc:** “Debug từ cùng Kubernetes namespace” **không đồng nghĩa** “debug từ cùng Pod network namespace”. “Cùng Pod network namespace” cũng **không đồng nghĩa** “dùng cùng process environment, chứng chỉ, proxy, service account hoặc HTTP client configuration”.

## 1. Trước tiên, xác định câu hỏi mà phép đo phải trả lời

Không nên chọn công cụ theo thói quen. Hãy xác định đối tượng cần kiểm chứng:

| Câu hỏi cần trả lời | Điểm đo gần nhất | Phép kiểm thích hợp |
| --- | --- | --- |
| Service có ClusterIP/port/selector gì? | Kubernetes API | `kubectl get/describe svc` |
| Backend có endpoints sẵn sàng không? | EndpointSlice/Pod status | `kubectl get endpointslices`, `get pods` |
| Ứng dụng đã log lỗi gì? | Container ứng dụng | `kubectl logs`, metrics/trace |
| DNS của chính Pod lỗi trả gì? | Pod lỗi network/DNS context | `exec` hoặc ephemeral trong Pod |
| Pod lỗi ra Service VIP có route không? | Pod lỗi netns | `ip route`, `ip route get` với caveat |
| Backend thật nghe trên IP:port nào? | Backend Pod netns | `ss -lnt`, app startup logs |
| Một Pod khác trên cùng node có bị lỗi tương tự? | Pod đối chứng cùng node | Pod chẩn đoán riêng, kiểm soát khác biệt |
| Chỉ traffic cross-node bị lỗi? | Pod nguồn + Pod đích + node CNI | So endpoint/direct PodIP, telemetry/capture |
| Bị policy chặn theo labels/namespace? | Đúng Pod/labels/policy | API + CNI flow logs + probe đúng nguồn |
| Traffic có qua sidecar/mesh và mTLS không? | Pod thật, proxy, logs | App/sidecar logs, thử với context tương ứng |
| SYN rời Pod nhưng không tới backend? | Hai đầu dataplane | Capture ngắn theo interface/hook hợp lệ |
| Pod thất bại có cùng CA/trust/proxy với debug shell không? | Container ứng dụng | Config/logs của app; không suy từ debug image |

**Bài toán chuẩn:** Pod `web-7a` ở namespace `shop`, IP `10.244.1.12` trên node `node-a`, gọi `api:8080` bị timeout. Hệ thống có Service `api` với ClusterIP `10.96.20.50`, backend `api-a` trên `node-b`. Đây là các giá trị **minh họa**, không phải thông số cluster được đảm bảo.

Trước khi chạy bất kỳ debug container nào, ghi lại **Pod nguồn/đích, request thật, mốc UTC và những gì đã quan sát**. Nếu HTTP 503 đã xuất hiện sau TCP connect, có thể log proxy hữu ích hơn một Pod chẩn đoán mới.

## 2. Những “ngữ cảnh” rất dễ bị đánh đồng

~~~text
                         Kubernetes cluster
  +--------------------------------------------------------------+
  | Namespace: shop                                              |
  |                                                              |
  |  Pod web-7a (node-a)              Pod diag-1 (node-a hoặc b)  |
  |  PodIP 10.244.1.12                PodIP 10.244.2.80           |
  |  Linux network namespace A        Linux network namespace B  |
  |  labels app=web                   labels purpose=triage       |
  |       |                                   |                  |
  |   +---+-----------------------+       +---+----------------+ |
  |   | Container app             |       | Container toolbox | |
  |   | Container ephemeral-debug |       | separate Pod      | |
  |   | (chung netns A)            |       | (netns B)         | |
  |   +---------------------------+       +--------------------+ |
  +--------------------------------------------------------------+
~~~

### 2.1. Kubernetes namespace không phải Linux network namespace

`shop` là **phạm vi Kubernetes API/tài nguyên và DNS naming**. Hai Pods trong `shop` thường vẫn có **network namespaces riêng**, IP riêng, labels riêng. NetworkPolicy có thể chọn Pods theo labels dù cùng namespace.

### 2.2. Containers trong cùng Pod chia sẻ network namespace

Ở mô hình Kubernetes Pod thông thường, containers trong cùng Pod chia sẻ **PodIP, interfaces, routing table, loopback và TCP/UDP socket table**. Nếu được thêm vào cùng Pod, ephemeral container quan sát **địa chỉ nguồn PodIP và route** rất gần với ứng dụng gốc.

Tuy nhiên một câu lệnh `curl` trong ephemeral container là **process mới với socket mới**. Nó không gửi lại gói SYN của ứng dụng đã lỗi, không sử dụng nguyên TCP connection pool và không tự áp toàn bộ thông số thư viện HTTP/TLS của ứng dụng.

### 2.3. Process namespace và network namespace khác nhau

Process namespace quyết định nhìn thấy những PID nào. Ephemeral container **không mặc định chắc chắn thấy mọi process của app**, mặc dù dùng cùng network namespace. `--target=app` yêu cầu nhắm process namespace của container app nếu runtime hỗ trợ; nếu không được hỗ trợ, việc chạy debug container vẫn có thể thành công nhưng **không thấy PID app trong `ps`**.

### 2.4. Filesystem và environment không được chia sẻ toàn bộ

Ephemeral container có filesystem/image, tool binaries, CA store, `/etc/hosts`, environment variables, UID/capabilities và mount configuration riêng; các dữ liệu Pod-level như network và một số DNS settings được runtime cung cấp theo Pod spec. App volumes có thể **không tự mount giống app**, và debug image không tự có app certificates, client credentials, tokens hay proxy variables.

### 2.5. Cùng Pod chưa chắc cùng traffic interception

Một số service mesh/iptables/eBPF implementations phân loại traffic theo **UID, cgroup, port, namespace, socket marks, sidecar exclusions hoặc policy**. Ephemeral container có cùng Pod netns nhưng có UID/cgroup/process khác app; vì vậy một phép `curl` từ đó **có thể** qua đường interception khác. Muốn kết luận liên quan mesh, đối chiếu application/sidecar logs và policy, không chỉ kết quả curl từ toolbox.

## 3. Ma trận chọn cách chẩn đoán

| Cách quan sát | Cùng Pod network namespace với app? | Có thay workload đang chạy? | Dùng khi nào |
| --- | --- | --- | --- |
| `kubectl get/describe/logs` | Không chạy trong Pod | Không tạo process trong Pod | Bước đầu tiên để thu trạng thái, logs |
| `kubectl exec` vào app container | **Có** | Tạo process trong container hiện có | Image có công cụ; cần filesystem/env của container |
| Ephemeral container trong Pod lỗi | **Có** | Thêm container mới vào Pod đang chạy | Image app tối giản; cần network/socket view tại đúng Pod |
| Pod chẩn đoán độc lập | **Không** | Tạo Pod mới nếu được cấp quyền | Test từ nguồn đối chứng, namespace/node/service khác |
| `kubectl debug --copy-to` | **Không**; Pod mới | Tạo Pod bản sao/thay đổi quá trình test | Nghi cấu hình startup, cần bản sao có kiểm soát |
| Node-level debug | Không phải Pod app; có thể vào host namespaces | Tạo workload debug trên node, có thể đặc quyền cao | CNI/host route/underlay khi Pod-level evidence không đủ |
| `kubectl port-forward` | Tạo đường qua Kubernetes API/control channel | Tạo kết nối tunnel từ máy quan sát | Test service/app qua control path; **không kiểm chứng Pod-to-Service dataplane thật** |

**Thứ tự mặc định:** API objects/logs → `exec` nếu công cụ sẵn có → ephemeral cùng Pod nếu cần và được phép → Pod đối chứng → node-level chỉ khi có giả thuyết phù hợp/phê duyệt.

### 3.1. Nếu chỉ cần biết selector hoặc endpoint, đừng tạo Pod

Nếu Service không có ready endpoints do label mismatch, thông tin `kubectl get svc`, `get endpointslices`, `get pods --show-labels` đã đủ để tạo giả thuyết mạnh. Một Pod debug không giải quyết metadata mismatch và còn tạo thêm tải/đối tượng phải dọn.

### 3.2. Khi cần quan sát “đúng source IP”, ưu tiên cùng Pod

NetworkPolicy, CNI routing và nguồn IP thường phụ thuộc PodID/PodIP/labels. Nếu câu hỏi là **“SYN xuất phát từ chính web-7a có bị chặn không?”**, một diagnostic Pod mới có IP khác không thể thay hoàn toàn phép đo trong `web-7a`. Ephemeral cùng Pod thường có giá trị hơn cho bước kiểm tra này, **với ngoại lệ về UID/mesh/process settings**.

### 3.3. Khi cần đối chứng node, Pod độc lập có giá trị

Nếu `web-7a` chỉ lỗi trên `node-a`, tạo Pod chẩn đoán **được phép** trên node-a và Pod đối chứng node-b có thể giúp khoanh vùng vấn đề CNI/node route. Nhưng phải kiểm soát **namespace, labels/NetworkPolicy, image, DNSPolicy, hostNetwork, proxy và privileges**; nếu không, khác biệt kết quả không chỉ do node.

## 4. Bước ít tác động nhất: đọc Kubernetes API và log

Những lệnh sau **chỉ đọc tài nguyên**, không tạo container. Thay namespace/names bằng giá trị thực được cấp quyền:

~~~bash
# Xác định context để tránh xem nhầm cluster.
kubectl config current-context

# Pod nguồn, Pod backend và node/IP.
kubectl -n shop get pods -o wide

# Service và các cổng/selector.
kubectl -n shop get svc api -o wide
kubectl -n shop describe svc api

# Các EndpointSlices của Service (có thể nhiều hơn một).
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide

# Pod labels và readiness.
kubectl -n shop get pods --show-labels
kubectl -n shop describe pod web-7a

# 100 dòng log gần nhất trong 10 phút.
kubectl -n shop logs web-7a -c app --since=10m --tail=100

# NetworkPolicy trong namespace.
kubectl -n shop get networkpolicy
~~~

**Lưu ý an toàn:** logs và Pod specs có thể chứa địa chỉ nội bộ, request payload, secret references và metadata nhạy cảm. Giữ lại phần cần thiết; không đăng nguyên `kubectl config view`, Pod environment hoặc tokens.

### 4.1. Đọc status không phải chứng minh network path

Một Pod `Running` chưa chắc `Ready` hay app nghe đúng cổng. `Service ClusterIP` tồn tại chưa chắc có backend. Các EndpointSlice conditions có thể cập nhật khi readiness/termination thay đổi; đọc trong **cùng cửa sổ sự cố**.

### 4.2. Không kết luận chỉ từ một lệnh get endpoints

Với Service hiện đại, **EndpointSlices** là nguồn backend metadata chính. Có thể có nhiều slices, nhiều address families và named ports. Không chỉ đọc một object Endpoints cũ rồi kết luận tất cả backends đều healthy.

### 4.3. Ghi thời gian và UID

Pod name có thể được tái sử dụng theo rollout/reschedule, trong khi Pod UID/PodIP/node thay đổi. Ghi **Pod UID, nodeName, PodIP và UTC** khi cần theo dõi sự cố kéo dài; đừng nối kết quả từ Pod cũ và Pod mới thành một flow.

## 5. Dùng kubectl exec khi image ứng dụng có công cụ

`kubectl exec` chạy một **process mới trong container hiện có**, thường chia sẻ network namespace, filesystem và phần environment cấu hình container với ứng dụng (nhưng process shell không tái hiện runtime state/HTTP connection pool của app).

~~~bash
# Chỉ khi được cấp quyền và image có shell/các tools.
kubectl -n shop exec web-7a -c app -- cat /etc/resolv.conf

kubectl -n shop exec web-7a -c app -- ip -br addr
kubectl -n shop exec web-7a -c app -- ip route

kubectl -n shop exec web-7a -c app -- ss -tn state established

# Kiểm tra health request có giới hạn, chỉ endpoint cho phép.
kubectl -n shop exec web-7a -c app -- \
  curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  http://api.shop.svc.cluster.local:8080/health
~~~

Các lệnh `exec` tạo một process ngắn nhưng không sửa app config; vẫn có overhead và cần RBAC. Không chạy vòng `while true` hoặc load test trên production.

### 5.1. Image không có shell không đồng nghĩa network hỏng

Một distroless/scratch image có thể cố tình không có `sh`, `cat`, `ip`, `curl`. Lỗi “executable file not found” của `exec` cho biết **thiếu binary**, không phải DNS timeout. Có thể ưu tiên application logs/metrics, hoặc ephemeral container nếu thật sự cần công cụ ngoài.

### 5.2. kubectl exec không phải SSH vào node

Lệnh chạy trong container/Pod context, **không tự cho quyền đọc host iptables, CNI maps hay node firewall**. Nếu đang hỏi về underlay/cross-node forwarding, cần dữ liệu node/CNI riêng qua phương thức được cấp quyền.

### 5.3. HTTP connect từ shell khác request ứng dụng

`curl` có thể dùng CA bundle, HTTP proxy environment, DNS cache và client timeout khác app. Khi cURL được 200 còn app lỗi, tiếp tục so **Host/SNI, TLS trust, mTLS client identity, proxy vars, retry budget, IPv4/IPv6, deadline và request path**; không tự kết luận mạng không có vấn đề.

## 6. Ephemeral container: công cụ đúng Pod khi app image tối giản

**Ephemeral container** là container được bổ sung vào một Pod **đang tồn tại** cho mục đích chẩn đoán. Nó dùng cùng **Pod network namespace** với container ứng dụng, nên hữu ích để quan sát `lo`, `eth0`, route, DNS settings, socket listeners và nguồn PodIP tại điểm lỗi.

Nó không phải một Deployment mới và không tạo PodIP mới; tuy nhiên đây vẫn là **thay đổi vào Pod spec thông qua subresource ephemeralcontainers**, có thể bị admission/RBAC chặn và có thể gây ảnh hưởng tài nguyên. Trong quy trình tác nghiệp phải **xin quyền/được phê duyệt trước khi thêm**.

### 6.1. Mô hình ngữ cảnh của ephemeral container

~~~text
Pod web-7a (một PodIP 10.244.1.12 và một network namespace)
  |
  +-- container app
  |      app filesystem, app process, app UID, app env
  |      TCP socket do app mở
  |
  +-- container ephemeral-netdiag
         debug image/tools, debug process, debug UID/env
         CÙNG: Pod network namespace, PodIP, lo, routing table
         KHÁC: root filesystem, process identity, có thể CA/proxy/volumes
~~~

### 6.2. Ví dụ kubectl debug với image đã phê duyệt

~~~bash
# CHỈ THỰC HIỆN SAU PHÊ DUYỆT.
# Image bên dưới là placeholder cho image nội bộ được tổ chức chấp thuận;
# phải thay bằng image thật đã được kiểm soát trước khi dùng.
kubectl -n shop debug pod/web-7a -it \
  --image=registry.example.invalid/approved/netdiag:v1 \
  --target=app -- /bin/sh
~~~

Lệnh yêu cầu thêm ephemeral container vào Pod `web-7a`. `--target=app` hướng đến process namespace của container `app` khi runtime hỗ trợ; **không phải tùy chọn “chọn Pod network namespace”** — ephemeral container vốn ở cùng Pod.

Một số client/runtime/kubelet và PodSecurity settings có thể xử lý `kubectl debug` hoặc `--target` khác nhau; kiểm tra `kubectl debug --help` và phiên bản cluster trước khi thực hiện. Nếu image chỉ có `sh` không có `bash`, phải chọn binary phù hợp.

### 6.3. Giới hạn vòng đời quan trọng

- Ephemeral container **không được tự động restart** như regular containers.
- Không thể đơn giản **xóa nó khỏi Pod spec** sau khi được thêm; mục nhập ephemeral container thường tồn tại trong spec tới khi Pod bị thay thế.
- Không dùng ephemeral containers để chạy workload lâu dài, service listener production hoặc init logic.
- Một số fields như probes, resource requests/limits và ports không có cùng hỗ trợ như regular container; vì allocation của Pod đã tồn tại, phải đánh giá nguy cơ **CPU/memory contention**.
- Chính sách image pull, admission, capabilities, UID và resource quota có thể giới hạn thao tác.

**Không đề xuất xóa Pod/restart Deployment** chỉ để “gỡ debug container” khi Pod production đang phục vụ; việc đó cần quy trình thay đổi riêng.

### 6.4. --target không bảo đảm thấy PID của app

Nếu runtime không hỗ trợ process namespace targeting, `ps` trong ephemeral có thể chỉ thấy process của debug container. Đây **không tự chứng minh process app đã chết**. Có thể vẫn đọc network sockets/route do cùng netns; để thấy PID/app files phải xác nhận process namespace, credentials và procfs permissions.

### 6.5. Khác biệt filesystem có thể gây false negative

App có thể đọc CA bundle hoặc mTLS cert từ mounted secret/volume, trong khi ephemeral image không có volume đó. Khi `curl` trong ephemeral báo `certificate verify failed`, nó có thể chỉ phản ánh **trust store của debug image**. Không gán lỗi TLS cho ứng dụng nếu app sử dụng certificate khác.

## 7. Quyền RBAC, PodSecurity và image trust trước khi debug

Thêm ephemeral container không phải một thao tác đọc thuần túy. Quyền thường liên quan đến **subresource `pods/ephemeralcontainers`**, và client có thể dùng request update/patch; `kubectl exec` cần quyền với **`pods/exec`**. Pod mới cần quyền tạo Pods.

~~~bash
# Chỉ kiểm tra khả năng RBAC của chính người dùng hiện tại.
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i create pods/exec -n shop

# Kiểm tra quyền subresource (lệnh nào thực sự cần tùy client).
kubectl auth can-i update pods/ephemeralcontainers -n shop
kubectl auth can-i patch pods/ephemeralcontainers -n shop

# Pod độc lập phải có quyền tạo Pod.
kubectl auth can-i create pods -n shop
~~~

`can-i yes` **không thay phê duyệt vận hành**; admission/PodSecurity/mutating webhooks, image policies, registry access và runtime support vẫn có thể chặn.

### 7.1. Quyền Docker/Kubernetes không tự là quyền escalation

Không tự thêm `privileged`, `hostPID`, `hostNetwork`, capability `NET_ADMIN` hoặc mount host paths nếu câu hỏi chỉ là DNS và TCP. Dùng image/toolbox **nguồn tin cậy, version/digest được phê duyệt**, tránh image có shell/debug binaries không rõ nguồn.

### 7.2. Các biến thể security profile

`kubectl debug` có thể có `--profile` với các profile phù hợp theo phiên bản CLI, nhưng danh sách, mặc định, fields và khả năng được chấp nhận có thể thay đổi. Không dùng `--profile=sysadmin` hoặc `netadmin` theo mặc định để chạy `tcpdump`; chỉ cấp quyền tối thiểu phù hợp chính sách.

### 7.3. Service account và token

Pod chẩn đoán mới có thể được gắn service account/token nếu cấu hình cho phép; debug image có thể quan sát files hoặc API permissions không cần thiết. Không dùng service account production để tạo Pod thử nếu không cần, không xuất env/volumes/secrets và tránh tự cấu hình `automountServiceAccountToken` theo phỏng đoán.

## 8. Quan sát từ ephemeral cùng Pod

Sau khi ephemeral được tạo **hợp lệ và có quyền**, lệnh sau chạy trong shell debug có tools tương ứng (chúng có thể không có trong image khác):

~~~bash
# Trong ephemeral shell: xác nhận IP/route/DNS trước.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
ip -br addr
ip route
ip -6 route
cat /etc/resolv.conf

# Socket table chia sẻ trong Pod network namespace.
ss -lnt
ss -tan
ss -uan
~~~

### 8.1. Hai điều mà ss chứng minh và không chứng minh

`ss -lnt` giúp nhìn các listener TCP trong Pod netns: app chỉ bind `127.0.0.1:8080` hay có `0.0.0.0:8080`? Nhưng `ss -p` có thể không gắn đúng PID do process namespace/permissions; **không thấy PID không có nghĩa socket vô chủ**.

`ss` không chứng minh gói qua CNI/node hop nào, cũng không biết TLS/HTTP request thành công. `ESTAB` chỉ là TCP transport state.

### 8.2. Route lookup không tự chứng minh Service VIP hoạt động

~~~bash
# Chỉ quan sát local route decision cho IP Service ví dụ.
ip route get 10.96.20.50
ip route get 10.244.2.21
~~~

Một ClusterIP có thể không xuất hiện như một địa chỉ interface/route thông thường vì Service routing được xử lý bởi dataplane. `ip route get` chỉ xem routing decision theo stack, **không xác minh Service DNAT hoặc backend readiness**. Đừng gọi “no route to ClusterIP” chỉ vì không có route riêng mang prefix Service CIDR trong bảng interface.

### 8.3. Nhìn DNS thật tại Pod nguồn

~~~bash
# Tùy image debug, có thể dùng getent hoặc nslookup.
getent hosts api.shop.svc.cluster.local

# Một số image có dig; chỉ khi tool sẵn có.
dig +time=2 +tries=1 api.shop.svc.cluster.local A
dig +time=2 +tries=1 api.shop.svc.cluster.local AAAA
~~~

Nếu `getent` cho IP khác `dig`, có thể do resolver/NSS, search domains, cache hoặc address family. App có thể dùng custom resolver/DoH; **toolbox trả DNS OK không đảm bảo runtime app đã resolve cùng record/TTL**.

### 8.4. Thử TCP/HTTP có giới hạn

~~~bash
# Chỉ health endpoint được phép, timeout ngắn.
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  http://api.shop.svc.cluster.local:8080/health
~~~

Đây là **request mới của debug process**, có thể có proxy, CA, UID hoặc socket policy khác app. Cần ghi HTTP status cùng DNS/TCP timing, không coi một HTTP 200 là bằng chứng mọi requests của app đều thành công.

## 9. Pod chẩn đoán độc lập: nguồn đối chứng nhưng không tương đương Pod lỗi

Pod chẩn đoán riêng hữu ích khi:

- Muốn thử **cùng Service từ namespace khác**.
- Muốn kiểm tra **node-a so node-b** và giả thuyết CNI cross-node.
- Cần toolbox nhưng **không muốn thêm ephemeral container vào Pod production**.
- Muốn đo đường đi từ một Pod không bị service mesh/NetworkPolicy đặc thù, nhằm tách thành phần nào gây khác biệt.
- Pod lỗi đang CrashLoop và không ổn định để `exec`/ephemeral; một Pod độc lập vẫn có thể kiểm tra hạ tầng chung.

**Nhưng:** Pod mới có **PodIP/netns riêng**, thường có labels khác nên NetworkPolicy khác, service account khác, node khác, DNSPolicy khác, admission injection khác và có thể không đi cùng sidecar egress proxy.

### 9.1. Ví dụ tạo Pod lab chỉ khi đã được phê duyệt

~~~bash
# CHỈ DÙNG TRONG LAB/INCIDENT ĐƯỢC PHÊ DUYỆT.
# Tạo một Pod mới; đây KHÔNG phải thao tác read-only.
# Image là placeholder cần thay bằng image nội bộ được kiểm định.
kubectl -n shop run netdiag-case-01 \
  --image=registry.example.invalid/approved/netdiag:v1 \
  --restart=Never --labels='purpose=network-triage' \
  --command -- sleep 120
~~~

Lệnh chỉ minh họa. Không tự tạo Pod trên production nếu thiếu phê duyệt, quota hoặc policy. Thời gian sống của process `sleep 120` **không có nghĩa Pod object tự biến mất**; sau khi hoàn tất phải có phương án cleanup do owner cho phép. Không gắn label `app=api` nếu nó có thể khiến Service chọn nhầm Pod debug làm backend.

### 9.2. Pod mới không tự nằm cùng node

Nếu không có `nodeSelector`, affinity hay scheduler constraint, Pod debug có thể được schedule lên **node-b** trong khi app lỗi ở **node-a**. Kết quả tốt từ node-b chưa bác bỏ vấn đề node-a. Ghi:

~~~bash
kubectl -n shop get pod web-7a netdiag-case-01 -o wide
~~~

Cần đặt Pod cùng node để so nguyên nhân node-specific phải xem xét scheduling policies, taints, affinity và yêu cầu thay đổi có quyền; không tự set `nodeName` hay tạo privileged Pod khi chưa được phép.

### 9.3. Policy theo labels có thể làm phép thử sai

Giả sử NetworkPolicy egress chọn `app=web` và chặn TCP/8080, còn Pod debug gắn label `purpose=network-triage` không bị chọn. Debug Pod gọi Service được **không chứng minh network path của app được phép**. Ngược lại, Pod debug có thể bị default-deny khác và thất bại dù app được cho phép. Luôn so policy selectors/labels ở **cả hai nguồn**.

## 10. Các cách debug khác và nguy cơ lệch ngữ cảnh

### 10.1. kubectl debug --copy-to tạo Pod mới, không phải Pod gốc

`kubectl debug --copy-to=...` có thể tạo một Pod sao chép/chỉnh sửa từ Pod mẫu để thử nghiệm. Nó có **UID, PodIP và thời điểm start mới**, có thể khác node, env, service account, sidecar injection và runtime state. Phép thử phù hợp để kiểm tra **startup/configuration hypothesis** trong điều kiện được kiểm soát; không mô tả chính xác TCP connection/cgroup/quota của Pod đang lỗi.

### 10.2. Copy Pod có thể vô tình trở thành endpoint production

Nếu Pod được copy giữ nguyên labels mà Service dùng trong selector, Pod debug có thể bị thêm vào backend set sau khi Ready hoặc tác động chính sách, tùy cấu hình. Vì vậy chỉ dùng trong môi trường có phê duyệt, sửa labels/owner constraints có chủ đích và kiểm tra Service/EndpointSlices. Không xem việc “tạo bản sao” là vô hại.

### 10.3. Node-level debug đòi quyền và có thể nhìn host files/processes

`kubectl debug node/...` trên một số cluster tạo Pod chẩn đoán được gắn với node, có thể truy cập host namespaces/mount qua `/host` và cần quyền cao. Đây là lựa chọn **cuối** nếu giả thuyết là host routing, CNI agent, underlay hoặc kernel counters, không phải bước đầu cho DNS lookup.

Việc quan sát từ node **khác network namespace của Pod** và có thể khác đường Service translation. Không dùng phép đo trên node để thay thế việc quan sát luồng từ chính Pod nguồn khi policy hoặc mesh xử lý traffic ở cấp Pod.

### 10.4. Port-forward không kiểm thử đường Pod → Service thật

`kubectl port-forward` dùng đường điều khiển/stream qua Kubernetes API/kubelet tới Pod hoặc backend được chọn; nó có thể truy cập app ngay cả khi NetworkPolicy/CNI đường **Pod nguồn→Service VIP** đang lỗi. Vì thế port-forward OK chỉ củng cố **app/listener có thể đáp ứng qua một đường khác**, không bác bỏ lỗi Service dataplane.

### 10.5. Debug container có thể đổi tải của Pod

Ephemeral process dùng CPU/memory/disk/network chung của Pod/node; packet capture hoặc `tcpdump` không giới hạn có thể làm tăng latency/OOM hoặc giảm packet capture quality. Luôn ưu tiên lệnh ngắn, output hẹp, thử ít lần và quan sát tác động.

## 11. Quyết định dùng phương án nào theo triệu chứng

Một cây quyết định ngắn có thể đặt vào runbook:

~~~text
Nhận triệu chứng tại Pod web-7a
             |
             v
Có Service/EndpointSlice/Pod/NetworkPolicy logs đủ giải thích chưa?
             |
        +----+----+
       Có         Chưa
        |           |
        v           v
  Ghi kết luận   App image có công cụ cần dùng?
                   |
              +----+----+
             Có         Không
              |           |
              v           v
       kubectl exec    Cần đúng source PodIP/netns?
                            |
                       +----+----+
                      Có         Không, cần nguồn đối chứng
                       |           |
                       v           v
                Ephemeral      Pod chẩn đoán riêng
                trong Pod      (so labels/node/policy)
                       |
                       v
                Cần biết selected backend?
                       |
                 API/flow logs, endpoint traces
                       |
                       v
                Chỉ khi có giả thuyết host/CNI
                       |
                       v
                Node telemetry/capture được duyệt
~~~

Cây quyết định là **hướng ưu tiên**, không phải quy tắc cứng. Nếu Pod đang CrashLoop, service mesh chặn khác nhau theo UID hoặc RBAC cấm ephemeral, phải chọn phép quan sát khác và ghi giới hạn.

### 11.1. Câu hỏi đúng và lựa chọn sai thường thấy

| Câu hỏi thực | Cách thử dễ gây hiểu nhầm | Cách khắc phục |
| --- | --- | --- |
| Web Pod có bị egress policy deny không? | Pod debug không gắn label web | Kiểm tra policy theo labels thực của web; probe trong web khi hợp lệ |
| Container app có route/DNS gì? | Shell trên máy quản trị | Exec/ephemeral trong đúng Pod, đối chiếu app config |
| Kết nối TCP của app có retransmission không? | Ping từ debug Pod khác | Socket/telemetry trên Pod nguồn và capture đúng flow |
| API backend nghe trên PodIP:9090 không? | Curl localhost ở Pod nguồn | Xem listener/log trong backend Pod |
| Cross-node Pod networking lỗi không? | Chỉ test Service chọn backend ngẫu nhiên | So endpoints cùng node và khác node với request có giới hạn |
| Cluster DNS lỗi không? | `nslookup` trong Pod khác namespace/policy | DNS query/rcode tại source Pod + policy |
| CA của app thiếu chứng chỉ không? | Curl của toolbox báo trusted | Kiểm tra app trust store, SNI, cert chain, client logs |
| NetworkPolicy đang chặn DNS hay backend? | Tắt policy để thử | Đọc policies/CNI flow logs và probe đúng đích |

## 12. Chẩn đoán DNS trong ngữ cảnh Pod nguồn

Giả sử `web-7a` gọi `api.shop.svc.cluster.local`. Trình tự đúng:

1. Đọc `/etc/resolv.conf` từ đúng Pod/container có phép thử.
2. Xác định tên gốc, namespace, DNS search suffix, `ndots`, A/AAAA được truy vấn.
3. Ghi DNS result thực: NXDOMAIN, SERVFAIL, REFUSED, timeout hay trả IP.
4. Nếu DNS trả Service ClusterIP, chuyển câu hỏi sang Service/EndpointSlice/TCP; **không tiếp tục gọi mọi lỗi HTTP là lỗi DNS**.
5. Nếu debug query khác app query, so custom resolver, cache, proxy, env và client retry behavior.

### 12.1. Các lệnh đọc có giới hạn

Trong ephemeral shell hoặc `exec` khi có tool:

~~~bash
cat /etc/resolv.conf
getent hosts api.shop.svc.cluster.local

# Nếu có dig: giới hạn retries và timeout.
dig +time=2 +tries=1 api.shop.svc.cluster.local A
dig +time=2 +tries=1 api.shop.svc.cluster.local AAAA
~~~

### 12.2. DNS của debug Pod riêng có thể khác

Pod mới có thể ở namespace khác, có `dnsPolicy` khác, custom `dnsConfig`, `hostNetwork` hoặc bị CNI egress policy khác. Thậm chí cùng namespace Kubernetes nhưng khác labels đã đủ khiến DNS requests bị filter khác.

### 12.3. RCODE và timeout có nghĩa khác nhau

| Dấu hiệu | Diễn giải ban đầu | Hướng kiểm chứng |
| --- | --- | --- |
| NXDOMAIN | Resolver báo tên không tồn tại theo câu hỏi đã gửi | Namespace/FQDN, search path, Service |
| SERVFAIL | Resolver không hoàn tất xử lý | CoreDNS/upstream/errors/logs |
| REFUSED | Resolver từ chối truy vấn | ACL/policy/resolver config |
| Timeout | Không nhận answer đúng hạn | Egress NetworkPolicy, UDP/TCP53, CNI/route, resolver health |
| A trả VIP nhưng TCP timeout | DNS đã có câu trả lời | Service/EndpointSlice/NetworkPolicy/route/TCP |
| A OK, AAAA khác | Family/policy/dual-stack | App address selection, IPv6 route/source |

**Đừng đồng nhất SERVFAIL với timeout**, hoặc NXDOMAIN với Service VIP bị packet drop. Một Pod có thể cố truy vấn nhiều search suffix; ghi tên truy vấn cuối cùng khi có thể.

## 13. Route, PodIP, Service VIP và EndpointSlice

Trong Pod nguồn:

~~~bash
ip -br addr
ip route
ip -6 route

# Với IP Service/Pod ví dụ, đây là route lookup chứ không mở TCP.
ip route get 10.96.20.50
ip route get 10.244.2.21
~~~

### 13.1. Route thông thường không tự mô tả Service translation

Service ClusterIP có thể được chuyển bằng kube-proxy iptables/IPVS/nftables hoặc CNI/eBPF; không nhất thiết có route cụ thể gắn vào interface. `ip route get` cho thấy quyết định của stack tại một vị trí, **không chứng minh VIP đã được mapping đúng endpoint**.

### 13.2. Đọc Service và tất cả EndpointSlices trước khi dùng PodIP probe

~~~bash
kubectl -n shop get svc api -o yaml

kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide

kubectl -n shop get pods -l app=api -o wide --show-labels
~~~

Xem Service type, ClusterIP, `port`, `targetPort`, protocol, selector; EndpointSlice addressType, addresses, ports, conditions ready/serving/terminating và nodeName. **Không suy `containerPort` đồng nghĩa app đang listen**.

### 13.3. Hai phép thử có câu hỏi khác nhau

~~~bash
# Từ đúng nguồn Pod (chỉ health endpoint được phép):
curl --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null \
  http://api.shop.svc.cluster.local:8080/health

# Tới backend trực tiếp, bỏ qua Service VIP và DNS:
curl --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null \
  http://10.244.2.21:9090/health
~~~

Trường hợp VIP fail, PodIP-direct OK có thể gợi ý Service translation hoặc endpoint selection; nhưng direct IP có thể **khác Host header, SNI, mTLS, mesh routing, policy và backend affinity**. Không dùng một phép thử khác protocol làm bằng chứng duy nhất.

### 13.4. Service không luôn dùng một VIP

Headless Service `clusterIP: None` có thể trả endpoint addresses; ExternalName Service dùng DNS alias; dual-stack Service có IPv4/IPv6 VIP. Chọn cách debug theo **Service type thật**, không mặc định mọi Service đều là ClusterIP load balancer.

## 14. TCP refused, timeout và ứng dụng lắng nghe sai địa chỉ

### 14.1. Khi TCP refused

`Connection refused` thường phù hợp với TCP RST hoặc local transport error. Có thể app không listen đúng IP:port, Pod đang đổi readiness, proxy reset hoặc policy/dataplane trả lỗi. Kiểm tra **backend listener**, Service port→targetPort và packet/log RST source.

Trong backend Pod hoặc ephemeral của backend, khi có quyền:

~~~bash
ss -lnt
ss -tn state established

# Nếu app chỉ nghe 127.0.0.1:9090,
# Pod khác gọi PodIP:9090 thường không match listener đó.
~~~

### 14.2. Khi TCP timeout

Timeout có thể do route/NetworkPolicy drop, CNI underlay, SYN-ACK return path, không có eligible endpoint hoặc process queue/resource pressure. Không thể xác định hop từ một status. So:

- DNS answer tới VIP hay PodIP?
- EndpointSlice có ready endpoints đúng port/family?
- Pod nguồn có bị egress policy deny?
- Pod đích có ingress policy chặn?
- Same-node endpoint khác remote-node endpoint thế nào?
- TCP SYN và reply có được quan sát tại hai bên không?

### 14.3. ESTABLISHED chưa chứng minh HTTP/gRPC thành công

Một socket TCP ESTAB không chứng minh TLS certificate, ALPN, HTTP status, gRPC method, database/upstream hoàn thành. Nếu debug cURL trả 200 nhưng ứng dụng vẫn timeout khi gọi API thật, xét **request path/size, timeouts, retries, keep-alive, HTTP/2 multiplexing và application worker**.

### 14.4. Không dùng ping ClusterIP để kết luận

Service VIP có thể không trả ICMP Echo. `ping VIP` fail **không chứng minh** TCP/8080 fail. Dùng TCP/application probe ít tác động đúng Service port khi được phép; ping PodIP cũng không chứng minh ứng dụng đang lắng nghe.

## 15. TLS, mTLS và HTTP: khi toolbox tạo kết quả khác ứng dụng

Một source IP/route đúng chưa đủ. Ở layer TLS/HTTP, debug image có thể khác ứng dụng ở:

- **SNI/hostname** và giá trị HTTP `Host`/:authority.
- **CA trust store** và certificate rotation.
- **Client certificate** cho mTLS; ephemeral container không tự có secret mount của app.
- **ALPN**: HTTP/1.1, HTTP/2, gRPC.
- **Proxy settings**: `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc proxy cấu hình trong runtime.
- **Connection reuse/timeout**: HTTP pool, keepalive, deadline, retry budget.
- **Service mesh**: identity/workload selectors, sidecar outbound interception theo UID/cgroup, mTLS authorization.
- **IPv4/IPv6 selection**: app có thể ưu tiên AAAA hoặc address cache khác curl.

### 15.1. Thử TLS có SNI đúng, không tắt verify

~~~bash
# Chỉ endpoint đã được phép; binary openssl phải có trong image.
openssl s_client -connect api.shop.svc.cluster.local:443 \
  -servername api.shop.svc.cluster.local \
  -verify_hostname api.shop.svc.cluster.local \
  -verify_return_error </dev/null
~~~

Nếu mTLS yêu cầu client identity mà debug image không có, handshake fail không tự chứng minh app fail. **Không sao chép private key/token vào debug Pod** hoặc dùng `curl -k` để bỏ qua TLS validation trong kết luận chính thức.

### 15.2. Pin IP nhưng giữ hostname để phân biệt DNS với TLS

~~~bash
# Chỉ minh họa khi VIP:443 thực có HTTPS và được phép thử.
curl --resolve api.shop.svc.cluster.local:443:10.96.20.50 \
  --connect-timeout 3 --max-time 8 -sS \
  -o /dev/null -w 'http=%{http_code} remote=%{remote_ip}\n' \
  https://api.shop.svc.cluster.local/health
~~~

`--resolve` bỏ qua DNS lookup cho hostname/port được chỉ định nhưng giữ hostname URL phục vụ SNI/Host. Nó **không vô hiệu hóa** NetworkPolicy, Service translation hay TLS verification. Phép thử tạo kết nối mới từ debug process chứ không tái tạo socket của app.

### 15.3. Debug Pod “HTTPS OK” không đủ bác bỏ lỗi app

Nếu debug Pod có CA khác, API token khác, request URL khác hoặc không qua sidecar, HTTP 200 không chứng minh **web-7a** được cấp quyền và tin certificate tương tự. So ứng dụng logs, request IDs, TLS alert, backend/proxy logs.

## 16. NetworkPolicy: tại sao một Pod debug thành công chưa nói được gì về Pod nguồn?

Kubernetes NetworkPolicy có thể chọn **Pod labels + namespace labels** và áp **egress cho Pod nguồn/ingress cho Pod đích**. Nếu CNI hỗ trợ enforcement, hai nguồn khác labels có thể có **quyền kết nối khác nhau**.

~~~text
Pod web-7a:
  labels: app=web
  egress policy: chỉ cho DNS và api:9090

Pod netdiag-case-01:
  labels: purpose=network-triage
  không khớp cùng policy

Cả hai gọi api:8080:
  Kết quả có thể KHÁC dù cùng namespace Kubernetes.
~~~

### 16.1. Đọc policies mà không sửa

~~~bash
kubectl -n shop get networkpolicy -o yaml

# Nếu Pod nguồn/đích khác namespace, xem cả hai.
kubectl -n backend get networkpolicy -o yaml
~~~

Không mặc định network policy được thực thi bởi mọi CNI, hoặc mọi cluster chỉ có Kubernetes NetworkPolicy chuẩn. Có thể có **CNI-specific/global policies**, service mesh authorization và cloud firewall.

### 16.2. Cẩn thận với label “đối chứng”

Gắn Pod debug cùng `app=web` có thể giúp khớp một policy, nhưng cũng có thể khiến **Deployment/Service/monitoring/mesh policies** nhận nhầm Pod mới. Không tự thêm labels của production vào Pod debug; hãy dùng **flow telemetry hoặc chính Pod nguồn** khi cần fidelity cao, và mô tả rõ policy differences trong báo cáo.

### 16.3. DNS và backend là hai flows riêng

Pod có thể bị chặn UDP/TCP 53 tới DNS dù backend TCP port được phép, hoặc resolve được DNS nhưng ingress policy của backend chặn targetPort. Cần xác định **đích thực tại thời điểm policy evaluation**, có thể khác VIP:port do Service mapping và CNI implementation. Không cố đoán enforcement pre/post DNAT từ một YAML policy.

## 17. Same-node và cross-node: Pod debug phải nằm đúng node khi cần

Giả sử `web-7a` ở `node-a`, backend `api-b` cùng node-a trả lời, còn `api-a` trên node-b timeout.

Có cơ sở điều tra **node-to-node PodCIDR route, overlay/underlay, CNI agent, firewall và MTU/PMTU**, nhưng chưa biết chắc lỗi ở đâu.

### 17.1. Vì sao Pod debug schedule ngẫu nhiên có thể làm sai kết luận?

Nếu Pod debug mới lên node-b, nó có thể gọi api-a **nội bộ node-b** thành công, trong khi web-7a phải đi **qua node-a→node-b** và thất bại. Kết quả tốt từ node-b **không bác bỏ** lỗi cross-node.

### 17.2. So phép thử theo ma trận node

| Nguồn | Đích | Cùng node? | Kết quả cần ghi |
| --- | --- | --- | --- |
| web-7a trên node-a | api-b trên node-a | Có | TCP/HTTP/timeout |
| web-7a trên node-a | api-a trên node-b | Không | TCP/HTTP/timeout |
| diag Pod được phép trên node-a | api-a trên node-b | Không | Đối chứng, phải so labels/policy |
| diag Pod được phép trên node-b | api-a trên node-b | Có | Đối chứng, không tương đương web |

Nếu cần đặt Pod đối chứng trên node cụ thể, đó là **tạo resource mới/scheduling constraint**, phải có quyền và bảo đảm không ảnh hưởng workload đang chạy. Không tự schedule privileged DaemonSet hoặc node debug để so vài packet.

### 17.3. Service load balancing có thể ẩn endpoint thật

Một kết nối HTTP/2/gRPC kéo dài có thể cố định vào một backend; nhiều requests không đảm bảo đổi endpoint. Để xác định backend, dùng request ID, backend logs, CNI flow telemetry hoặc ghi connection tuples — không suy từ số lượng requests.

## 18. Packet capture đúng lớp và giới hạn tác động

Một luồng Pod→Service→Pod có thể thay đổi địa chỉ sau Service translation:

~~~text
Trong Pod web trước/ở gần socket:
  PodIP 10.244.1.12 -> VIP 10.96.20.50:8080

Sau endpoint mapping:
  PodIP 10.244.1.12 -> Pod api-a 10.244.2.21:9090

Trên underlay có tunnel:
  NodeIP node-a -> NodeIP node-b (outer headers)
  PodIP -> PodIP (inner headers)

Trong Pod api-a:
  PodIP:9090 nhận SYN/HTTP, source có thể đã SNAT
~~~

Một số eBPF implementations thay packet tại socket/tc/XDP hook nên tuple quan sát ở từng chỗ **không giống iptables DNAT kinh điển**. Trước khi đọc pcap, xác minh **CNI/dataplane mode và interface thực**.

### 18.1. Capture ngắn trong netns khi được phép

Nếu toolbox có `tcpdump` và được cấp tối thiểu quyền cần thiết; **không thêm NET_ADMIN/privileged theo mặc định**:

~~~bash
# CHỈ CHẠY SAU PHÊ DUYỆT, với nguồn/đích thuộc phạm vi được phép.
# Gói được giới hạn 100, thời gian 8 giây, snaplen 128 bytes.
timeout -s INT 8 tcpdump -ni eth0 -c 100 -s 128 \
  'tcp and (host 10.96.20.50 or host 10.244.2.21)'
~~~

Image/PodSecurity có thể không cho mở packet socket vì thiếu capability. **Từ chối do permission không phải lỗi kết nối ứng dụng**. Nên dùng agent/observability được cấp phép thay vì nâng đặc quyền ad hoc.

### 18.2. Capture ở node có thể không thấy Pod inner IP

Underlay chỉ thấy NodeIP-to-NodeIP khi có encapsulation. Một flow same-node có thể không qua NIC vật lý. Không kết luận không có request chỉ vì `tcpdump -i eth0` của node không thấy. Chọn đúng Pod interface/tunnel/tracepoint theo CNI.

### 18.3. Capture drops và TLS privacy

`tcpdump` có thể báo `packets dropped by kernel`; NIC/driver/SPAN còn có thể làm mất bản sao trước capture. **Pcap thiếu SYN-ACK không chứng minh router làm mất** nếu collector thiếu gói. Tránh lưu payload/credentials; snaplen nhỏ, filter hẹp, retention giới hạn và mã hóa file theo chính sách.

### 18.4. Không cần pcap nếu metadata đã chứng minh lỗi

Nếu Service selector không khớp labels và EndpointSlices rỗng, một packet trace diện rộng không giúp hơn. Ưu tiên **dữ kiện đủ phân biệt** trước khi tạo debug container hoặc mở capture.

## 19. Quy trình thực hành chín bước: chẩn đoán có bằng chứng

### Bước 1 — Ghi lỗi nguyên văn và câu hỏi cần trả lời

Ghi application URL/RPC, lỗi DNS/TCP/TLS/HTTP gốc, timestamp UTC, request/trace ID, source Pod name/UID/IP/node, target Service/backend. Chọn câu hỏi cụ thể như “Pod web có kết nối TCP đến Service VIP:8080 không?” hoặc “chỉ endpoints ở node-b bị timeout?” thay vì “mạng cluster chậm”.

### Bước 2 — Xác minh cluster/namespace và log hiện hữu

Dùng `kubectl config current-context`, `get pods -o wide`, `get svc`, `get endpointslices`, `get networkpolicy`, `logs --tail/--since`. Không tạo debug Pod nếu selector/port/readiness/log đã chỉ ra vấn đề.

### Bước 3 — Liệt kê những điểm đo có thể tái hiện request

Ghi các trục ngữ cảnh:

| Trục | Pod ứng dụng | Điểm đo dự kiến |
| --- | --- | --- |
| Kubernetes namespace | shop | Có giống không? |
| Pod UID/IP | web-7a / 10.244.1.12 | Ephemeral: giống PodIP; Pod mới: khác |
| Node | node-a | Pod mới có cùng node không? |
| Pod labels/NetworkPolicy | app=web | Policy của debug process/Pod có khác không? |
| Network namespace | netns của web-7a | Exec/ephemeral cùng; Pod mới khác |
| DNS | dnsPolicy, search, nameserver | Có cùng resolv.conf và resolver runtime không? |
| Process/filesystem | App binary/CA/secret/proxy | Ephemeral có khác không? |
| Service mesh | Sidecar/UID/cgroup policy | Traffic debug có bị intercept như app không? |

### Bước 4 — Chọn phép đo ít tác động nhất

Nếu app image có tool, thử `kubectl exec` trong đúng container. Nếu image thiếu tools và cần **PodIP/netns thật**, đề xuất ephemeral sau phê duyệt. Nếu cần nguồn đối chứng, đề xuất Pod độc lập với labels/node/SA rõ ràng. Nếu cần host/CNI proof, dùng telemetry node được cấp quyền trước khi yêu cầu node debug.

### Bước 5 — Kiểm tra DNS, route rồi TCP, không đảo ngược kết luận

Trong đúng source context, thu DNS name/RCODE, PodIP/route, Service/EndpointSlice, TCP connect tới Service:port. Chỉ thử direct PodIP:targetPort nếu hiểu sự khác nhau của Host/SNI/mesh. Không tắt TLS certificate verification hoặc mở NetworkPolicy để “giúp test chạy”.

### Bước 6 — So ứng dụng và debug process

Đặt kết quả side-by-side: source IP, remote IP, DNS answers, proxy, CA/client certificate, TLS SNI/ALPN, HTTP method/path, timeout và response. Một cURL 200 từ ephemeral **không** phủ định một gRPC deadline ở process app vì hai phép thử có workload và client config khác nhau.

### Bước 7 — Khi cần, xác minh chiều đi và reply

So source-node và destination-node telemetry, packet SYN/SYN-ACK, Service translation, CNI policies và backend listener. Ghi capture points/drops. Nếu có CNI eBPF hay mesh, vị trí thay địa chỉ/policy khác iptables truyền thống.

### Bước 8 — Đánh giá tác động của chính công cụ debug

Ghi ai tạo ephemeral/Pod, image digest, RBAC, thời điểm, tài nguyên CPU/memory, số request thử và thời gian chạy. Không để process debug tiếp tục chạy hoặc triển khai debug DaemonSet ngoài phạm vi.

### Bước 9 — Kết luận, cleanup có phê duyệt và đề xuất thay đổi

Một kết luận tốt có dạng: “quan sát X từ đúng Pod, logs Y ở backend, chưa xác minh Z”. Pod debug **mới** có thể được cleanup theo quyền/owner sau khi lưu bằng chứng; ephemeral container **không gỡ riêng khỏi Pod spec như một Pod tạm**. Không xóa Pod production chỉ để dọn ephemeral. Nếu đề xuất thay đổi policy/service/config, có owner, baseline, canary và rollback.

## 20. Mười sáu tình huống chẩn đoán có lời giải

### Tình huống A — Image distroless không có shell

**Dữ kiện:** `kubectl exec web-7a -c app -- sh` báo không có executable. App logs vẫn ghi một HTTP timeout.

**Phân tích:** đây là **thiếu shell/tool binary**, không chứng minh DNS/route lỗi. Ưu tiên API/log; nếu cần kiểm tra netns chính Pod, dùng ephemeral image đã duyệt với quyền hợp lệ. Không cài shell vào image production theo phỏng đoán.

### Tình huống B — Pod debug độc lập OK, app Pod timeout

**Dữ kiện:** `netdiag-case-01` gọi `api:8080` trả 200, còn `web-7a` timeout. Web có label `app=web` bị chọn bởi egress NetworkPolicy, diag có `purpose=triage`.

**Phân tích:** hai sources có **NetworkPolicy context khác**. Debug Pod OK chỉ chứng minh một đường từ Pod debug. Đọc policy selectors/CNI flow logs và probe từ web khi được phép; không quy “app code lỗi” chỉ vì Pod debug thành công.

### Tình huống C — Ephemeral có cùng PodIP nhưng không thấy PID app

**Dữ kiện:** Debug container trong `web-7a` thấy `eth0` và route, nhưng `ps` chỉ hiện shell debug dù đã dùng `--target=app`.

**Phân tích:** có thể runtime không hỗ trợ process namespace targeting hoặc procfs/permissions hạn chế. Network namespace vẫn có thể được chia sẻ đúng. Không kết luận PID app chết; xem app logs/health và runtime behavior.

### Tình huống D — Curl ephemeral báo certificate fail, app vẫn gọi API được

**Dữ kiện:** App mount corporate CA secret, ephemeral image không có volume/cert. Ephemeral cURL báo `unknown issuer`, app logs có HTTP 200.

**Phân tích:** **trust store khác nhau**. Ephemeral thất bại không chứng minh cert chain bị hỏng đối với app. Không tắt verify hay sao chép private keys; cần so CA/SNI/chain một cách an toàn.

### Tình huống E — Ephemeral kết nối được nhưng app bị service mesh deny

**Dữ kiện:** App process chạy UID 1000 và sidecar proxy policy chặn outbound; ephemeral process UID khác không đi cùng capture rules, cURL 200.

**Phân tích:** cùng PodIP/netns nhưng có thể khác **UID/cgroup/proxy interception**. Cần mesh authorization/sidecar logs, identity và rule matching của flow app. Không tuyên bố NetworkPolicy đã được loại trừ chỉ từ cURL ephemeral.

### Tình huống F — Debug Pod nằm node khác Pod lỗi

**Dữ kiện:** Web ở node-a, diag tự schedule lên node-b; diag→api-a trên node-b thành công, web→api-a trên node-b timeout.

**Phân tích:** diag có thể dùng **same-node path**, web dùng cross-node. Đây không phải đối chứng tương đương. So node placement và thử đúng source/remote-node path khi có phép.

### Tình huống G — Service có VIP nhưng không có ready endpoints

**Dữ kiện:** DNS trong web resolve Service VIP; EndpointSlices không có eligible backend vì readiness fail hoặc Service selector không khớp labels.

**Phân tích:** metadata đã chỉ ra thiếu backend. Không cần tạo privileged Pod debug hoặc packet capture toàn node; kiểm tra probes, selector/labels/rollout.

### Tình huống H — Backend chỉ bind loopback

**Dữ kiện:** Backend app nghe `127.0.0.1:9090` trong Pod. Ephemeral trong backend gọi `localhost:9090` được, nguồn web gọi backend PodIP:9090 bị refused.

**Phân tích:** local loopback thành công **không chứng minh externally reachable qua PodIP**. Cần listener bind phù hợp và security review trước thay đổi.

### Tình huống I — DNS trong diag và web trả khác nhau

**Dữ kiện:** Web có `dnsPolicy: None` và custom nameserver; diag có default `ClusterFirst`. Web nhận NXDOMAIN, diag nhận ClusterIP.

**Phân tích:** DNS config khác, không thể dùng diag query để kết luận web DNS khỏe. Đọc resolv.conf của web và app resolver, so DNS policies rồi mới xét CNI DNS egress.

### Tình huống J — DNS timeout do egress policy ở source

**Dữ kiện:** App Pod được chọn bởi egress default deny; DNS UDP/TCP 53 chưa được allow theo cluster DNS path. Ephemeral cùng Pod cũng timeout, Pod diag khác labels resolve được.

**Phân tích:** phù hợp giả thuyết **Pod-level egress policy**. Xác minh CNI enforcement, DNS target/port, flow logs. Đề xuất rule tối thiểu qua owner, không xóa policy.

### Tình huống K — Port-forward OK nhưng web→Service timeout

**Dữ kiện:** Kỹ sư `kubectl port-forward` tới backend và HTTP 200; web→Service VIP timeout.

**Phân tích:** port-forward đi qua **đường điều khiển/tunnel khác**, không kiểm tra Service NAT/CNI/Pod policy của web. Có thể app khỏe nhưng dataplane/policy lỗi. Vẫn cần probe từ web hoặc flow telemetry.

### Tình huống L — Copy-to Pod khác state và gây hiểu nhầm

**Dữ kiện:** `kubectl debug --copy-to` tạo Pod mới lên node khác, không có exact env/volume, lại có labels trùng selector Service.

**Phân tích:** Pod copy không giống state/network của Pod lỗi, và labels có thể vô tình khiến nó trở thành backend. Cần cô lập labels/side effects, so Pod UID/node/image/config, không tạo bản sao tự phát trên production.

### Tình huống M — Ephemeral gây tăng memory/thời gian đáp ứng

**Dữ kiện:** Trong Pod giới hạn tài nguyên, debug image chạy capture và nhiều requests, sau đó app latency tăng.

**Phân tích:** công cụ debug có thể gây **resource contention** và làm sự cố nặng hơn. Dừng tác vụ thu thập theo quyền, giảm capture duration/output, theo dõi memory/OOM. Không dùng “debug thành công” để bỏ qua tác động tạo thêm process.

### Tình huống N — RBAC/admission từ chối ephemeral

**Dữ kiện:** `kubectl debug` báo `Forbidden` hoặc PodSecurity denies security context; `kubectl auth can-i` không cho cập nhật subresource.

**Phân tích:** đây là **giới hạn quyền/chính sách**, không phải lỗi mạng của web Pod. Không bypass bằng privileged/hostPath hoặc service account khác. Chuyển sang log/API hoặc nhờ owner hỗ trợ observability đã duyệt.

### Tình huống O — Chỉ IPv6 Service path lỗi

**Dữ kiện:** Service dual-stack, cURL `-4` trong web OK, `-6` timeout. Diag Pod chỉ có IPv4 và báo không tái hiện.

**Phân tích:** diag không phải đối chứng cho IPv6. Kiểm tra source IPv6 address/route, Service AAAA, EndpointSlice addressType IPv6, CNI dual-stack/policy và return path. Không kết luận “Service hoàn toàn khỏe”.

### Tình huống P — HTTP/2/gRPC deadline trong app, curl /health OK

**Dữ kiện:** Debug process gọi GET /health trả 200; app sử dụng gRPC HTTP/2 với mTLS client cert, gọi method dài bị DEADLINE_EXCEEDED.

**Phân tích:** khác **protocol, deadline, method, CA/client identity và workload**. Cần gRPC logs, ALPN, TLS/mTLS authorization, backend concurrency/DB dependency và request trace, không chỉ TCP reachability.

## 21. Mẫu biên bản điều tra và độ tin cậy của phép thử

~~~text
Incident ID / người quan sát / UTC:
Lỗi gốc, method/URL/port, request/trace ID:
Cluster/context, Kubernetes namespace:
Pod nguồn name/UID/IP/node, container app name:
Pod labels, service account, DNS policy, mesh sidecars:
NetworkPolicy egress/ingress và CNI enforcement:
Service type/ClusterIP/port/targetPort:
EndpointSlice addresses/conditions/backend nodes:
App image/runtime, bind IP:port, proxy/CA/ALPN:
Điều cần chứng minh (một câu hỏi cụ thể):
Phép thử dùng API/log, exec, ephemeral hay Pod độc lập:
Người phê duyệt, image digest, quyền RBAC, duration:
Nguồn phép thử: PodIP/netns/node/labels/SA/UID:
Những điểm NGỮ CẢNH KHÁC app (DNS, env, mesh, TLS):
Command, thời điểm, tool version, timeout:
DNS question, RCODE, A/AAAA/result:
IP route/source và target IP:port:
TCP connect/result, TLS/HTTP/gRPC status:
Backend request ID và process logs:
Timestamps của cả nguồn/đích/sidecar:
Capture point/filter/snaplen/dropped packet stats:
Giả thuyết H1 và H2 cạnh tranh:
Bằng chứng ủng hộ và bác bỏ từng giả thuyết:
Tác động của debug (CPU/memory/traffic):
Kế hoạch cleanup Pod đối chứng (nếu có):
Điều cần kiểm tra thêm và giới hạn của kết luận:
Nếu cần sửa: owner/approval/baseline/canary/rollback:
~~~

### 21.1. Ví dụ kết luận đúng phạm vi

> Lúc 02:10–02:12 UTC, Pod `shop/web-7a` ở node-a không hoàn tất TCP connect tới `api.shop.svc.cluster.local:8080`. DNS query từ ephemeral container trong chính Pod trả ClusterIP `10.96.20.50`. Service có ready endpoints trên node-a và node-b. Phép thử từ ephemeral tới backend node-a thành công, còn backend node-b timeout; Pod debug độc lập được schedule node-b gọi backend node-b thành công. Những dữ kiện này **ủng hộ giả thuyết path cross-node node-a→node-b**, nhưng chưa chứng minh hop lỗi, và cần xét differences về UID/mesh policy của ephemeral. Bước tiếp theo là đối chiếu CNI flow logs, SYN/SYN-ACK và return path trên hai nodes cùng mốc UTC. Chưa thay policy hoặc restart CNI.

Ngôn ngữ báo cáo phải tách **observed** (đã đo), **configured** (metadata) và **hypothesis** (chưa chứng minh). Một Pod debug mới trả 200 **không đủ** để ghi “application network OK” nếu chính source Pod đang lỗi.

## 22. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — Hai Pods cùng namespace có cùng network namespace không?

`web-7a` và `netdiag-case-01` đều ở Kubernetes namespace `shop`. Có chắc hai Pod dùng cùng `127.0.0.1` và source IP không?

**Đáp án:** không. Kubernetes namespace tổ chức API resources; mỗi Pod thông thường có network namespace/PodIP riêng. Hai container trong **cùng Pod** mới thường chia sẻ loopback/network namespace.

### Bài 2 — Khi image không có sh

`kubectl exec web-7a -- sh` báo executable not found. Kết luận “Pod không có route” đúng không?

**Đáp án:** không. Image có thể distroless, thiếu shell. Đọc app logs/Pod status; nếu cần đúng netns, xin quyền ephemeral container có image công cụ đã duyệt.

### Bài 3 — Ephemeral có tạo PodIP mới?

Thêm ephemeral container vào `web-7a` có cấp thêm một PodIP riêng cho debug container không?

**Đáp án:** trong mô hình Pod bình thường, không. Ephemeral dùng chung Pod network namespace/PodIP; nó có process/filesystem image riêng.

### Bài 4 — --target có nghĩa chọn network namespace?

`kubectl debug --target=app` dùng để chọn network namespace của app đúng không?

**Đáp án:** không. Trong cùng Pod, network namespace vốn được chia sẻ. `--target` đề nghị process namespace targeting vào container app, phụ thuộc runtime support.

### Bài 5 — Không thấy PID app trong ephemeral

Ephemeral `ps` không thấy app PID, nhưng `ss` thấy TCP listener. Có chắc app đã chết?

**Đáp án:** không. Process namespace/permissions có thể khác; socket table vẫn có thể chung trong Pod netns. Đối chiếu app/container status và logs.

### Bài 6 — HTTP 200 từ debug Pod

Pod debug mới trả 200 với API, Pod web timeout. Có thể bác bỏ NetworkPolicy không?

**Đáp án:** không. Pod debug có labels, PodIP, node, service account và policy khác web. Cần kiểm tra đúng source/NetworkPolicy selectors hoặc CNI flow logs.

### Bài 7 — DNS khác do dnsPolicy

Pod web có `dnsPolicy: None` và custom nameserver, Pod debug dùng ClusterFirst. Có thể so trực tiếp `nslookup` để kết luận CoreDNS hỏng không?

**Đáp án:** không. Hai Pods đang dùng resolver khác nhau. Phải đọc `resolv.conf` tại web và ghi actual queries/rcode.

### Bài 8 — DNS trả VIP nhưng HTTP timeout

Ephemeral trong web resolve `api.shop.svc.cluster.local` ra ClusterIP, nhưng cURL timeout. Bước tiếp?

**Đáp án:** đọc Service port/targetPort, tất cả EndpointSlices/ready endpoints, policies, CNI path và backend listener. DNS đã có answer, không thể quy timeout ngay cho DNS.

### Bài 9 — PodIP-direct OK, Service VIP fail

Từ web Pod, PodIP:9090 trả 200, Service:8080 timeout. Có chắc kube-proxy lỗi không?

**Đáp án:** chưa. Nghi Service mapping/endpoint selection/policy, nhưng direct request có thể bỏ qua Host/SNI/mesh. Cần so protocol, request identity và dataplane telemetry.

### Bài 10 — Port-forward thành công

Port-forward từ máy quản trị tới backend trả 200, web Pod vẫn bị timeout. Có chứng minh đường Pod→Service khỏe không?

**Đáp án:** không. Port-forward dùng đường tunnel qua control channel, không kiểm tra CNI/Service VIP path từ web.

### Bài 11 — Image của debug container thiếu CA nội bộ

App TLS thành công còn ephemeral curl báo unknown CA. Có nghĩa app không xác thực TLS đúng không?

**Đáp án:** không. Debug container có filesystem/trust store khác; so app TLS settings/certificate chain an toàn, không dùng `-k` làm kết luận.

### Bài 12 — Cùng Pod netns nhưng mesh interception khác

App UID 1000 bị sidecar chặn egress, ephemeral UID khác gọi được. Kết quả có mâu thuẫn không?

**Đáp án:** không. Mesh có thể áp rules theo UID/cgroup/process; cần so interception/authorization và app/sidecar logs.

### Bài 13 — Debug Pod được schedule lên node khác

Web ở node-a, debug Pod ở node-b, backend cũng node-b. Debug Pod thành công có bác bỏ lỗi cross-node từ node-a không?

**Đáp án:** không. Đây là path same-node của debug; phải so source/destination nodes.

### Bài 14 — Quyền ephemeral container

Muốn thêm ephemeral vào Pod hiện hữu cần kiểm tra quyền nào?

**Đáp án:** quyền với subresource `pods/ephemeralcontainers` (update/patch tùy operation/client), RBAC và admission/PodSecurity. Kiểm tra `kubectl auth can-i`, vẫn cần phê duyệt vận hành.

### Bài 15 — Thêm ephemeral có thể “gỡ sạch” không?

Sau debug có thể xóa riêng entry ephemeral khỏi Pod spec rồi giữ nguyên Pod đang chạy không?

**Đáp án:** thông thường không. Ephemeral không có lifecycle/xóa giống một Pod debug riêng; entry vẫn trong Pod spec đến khi Pod được thay thế. Không restart Pod production chỉ vì cleanup nếu không có quy trình thay đổi.

### Bài 16 — Pod đối chứng giữ label app=api

Tạo Pod chẩn đoán có label `app=api` trên cùng namespace. Rủi ro gì?

**Đáp án:** Service selector, NetworkPolicy, monitoring và sidecar policies có thể coi nó như workload API; nếu đủ điều kiện, nó có thể tác động endpoint pool. Dùng labels được duyệt, không nhái production labels tùy tiện.

### Bài 17 — TCP ESTAB có chứng minh gRPC thành công?

Ephemeral có TCP ESTAB tới backend, nhưng app gRPC deadline. Có chắc lỗi hết?

**Đáp án:** không. TCP ESTAB chỉ transport; cần mTLS/ALPN/HTTP2, request size, backend pool, timeout và logs.

### Bài 18 — Capture ở node không thấy gói

SYN từ web đã được backend app log, nhưng tcpdump trên NIC vật lý node-a không thấy PodIP packet. Có thể gọi CNI packet loss không?

**Đáp án:** không. Same-node traffic, overlay encapsulation hoặc eBPF hooks có thể không hiển thị PodIPs trên NIC; cũng phải kiểm tra collector drops và interface/filter.

### Bài 19 — Ephemeral cần NET_ADMIN để gọi curl?

Mục tiêu là kiểm tra DNS/TCP/HTTP; đồng nghiệp muốn dùng privileged + NET_ADMIN để cài tcpdump. Có cần không?

**Đáp án:** thường không. `curl`, `getent`, `ip route` và socket inspection đơn giản không yêu cầu đặc quyền mạng mở rộng trong nhiều môi trường. Chỉ xin capability tối thiểu có phê duyệt khi thật sự cần capture.

### Bài 20 — Chọn phép thử theo câu hỏi

Người dùng hỏi “Service có ready endpoints không?” và một kỹ sư đề nghị tạo DaemonSet debug trên mọi node. Lựa chọn tốt hơn?

**Đáp án:** đọc Service, EndpointSlices, Pod labels/readiness qua Kubernetes API trước. Không cần DaemonSet; chỉ mở rộng sang Pod/ephemeral/node probe khi metadata/log không trả lời câu hỏi.

## 23. Checklist trước khi dùng Pod chẩn đoán hoặc ephemeral container

- [ ] Tôi đã ghi **lỗi nguyên văn**, source Pod/namespace/node, timestamp UTC và request ID.
- [ ] Tôi biết rõ **câu hỏi** phép thử sẽ xác minh hoặc bác bỏ.
- [ ] Tôi đã đọc logs, Service, EndpointSlices và NetworkPolicy trước khi tạo debug resource.
- [ ] Tôi biết Kubernetes namespace **khác** Pod network namespace.
- [ ] Tôi không nhầm localhost của Pod debug độc lập với localhost của Pod app.
- [ ] Tôi kiểm tra image app có sẵn công cụ để dùng `kubectl exec` hay không.
- [ ] Tôi hiểu exec tạo process mới, không tái hiện exact app TCP connection.
- [ ] Nếu dùng ephemeral, tôi biết nó dùng chung PodIP/netns nhưng khác container image/filesystem/env.
- [ ] Tôi không coi `--target` là tùy chọn lựa chọn network namespace.
- [ ] Tôi kiểm tra process namespace support khi cần xem PID app.
- [ ] Tôi đã xác minh RBAC `pods/ephemeralcontainers`, admission, PodSecurity và phạm vi phê duyệt.
- [ ] Tôi chỉ dùng image toolbox tin cậy/được duyệt, không tự cấp privileged/hostNetwork/NET_ADMIN.
- [ ] Tôi biết ephemeral có thể không gỡ riêng khỏi Pod spec và tiêu thụ tài nguyên chung.
- [ ] Nếu tạo Pod đối chứng, tôi ghi PodIP, node, labels, service account và dnsPolicy mới.
- [ ] Tôi không coi Pod đối chứng cùng Kubernetes namespace là tương đương Pod nguồn.
- [ ] Tôi không sao chép labels khiến Service production chọn Pod debug.
- [ ] Tôi kiểm tra service mesh interception, proxy vars và TLS/CA/client-cert differences.
- [ ] Tôi đọc `resolv.conf` và DNS answers trong đúng source context.
- [ ] Tôi phân biệt DNS NXDOMAIN/SERVFAIL/REFUSED/timeout với TCP timeout.
- [ ] Tôi ghi Service type, ClusterIP, Service port và backend targetPort.
- [ ] Tôi đọc **tất cả EndpointSlices** và endpoint readiness/conditions khi liên quan.
- [ ] Tôi không coi `ip route get` là bằng chứng Service VIP mapping đã hoạt động.
- [ ] Tôi không coi `kubectl port-forward` OK là đường Pod→Service đã khỏe.
- [ ] Tôi phân biệt same-node và cross-node khi thử các backend khác nhau.
- [ ] Tôi không coi debug cURL 200 là bằng chứng app mTLS/gRPC/HTTP2 hoàn toàn khỏe.
- [ ] Tôi giới hạn timeout/số request, tránh port scan/load test.
- [ ] Nếu capture, tôi chọn đúng interface/netns, ghi dropped stats và không tự tăng đặc quyền.
- [ ] Tôi ghi rõ khác biệt giữa **observed**, **configured** và **hypothesis**.
- [ ] Tôi có phương án cleanup Pod debug độc lập với owner/approval, không tự xóa Pod production.
- [ ] Mọi đề xuất sửa Service/NetworkPolicy/CNI/mesh đều có baseline, canary, rollback và phê duyệt.

**Kết luận bài học:** sử dụng **Pod chẩn đoán hoặc ephemeral container đúng ngữ cảnh** là việc lựa chọn **điểm đo phản ánh câu hỏi thật**, không phải chỉ tìm một nơi có `curl`. `kubectl exec` quan sát trong container có sẵn; ephemeral container cho phép dùng công cụ trong **cùng Pod network namespace** khi image app tối giản, nhưng không sao chép toàn bộ process identity, trust store hay proxy/mesh behavior. Pod chẩn đoán độc lập phù hợp làm **nguồn đối chứng** nhưng khác IP, node, labels và policy; node debug hoặc port-forward chỉ trả lời những câu hỏi chuyên biệt. Khi ghép Kubernetes metadata với DNS/route/TCP/TLS/HTTP logs và phép thử ngắn đúng source, ta có thể tìm chặng lỗi có căn cứ mà **không thay đổi hạ tầng theo phỏng đoán**.




