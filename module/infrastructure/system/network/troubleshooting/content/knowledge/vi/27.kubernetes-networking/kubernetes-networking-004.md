# Phân biệt Pod chưa sẵn sàng với lỗi chuyển tiếp mạng

Một Service Kubernetes có ba Pod ở trạng thái **Running**, nhưng người dùng nhận HTTP 503. Nhóm vận hành lập tức nghi kube-proxy hoặc CNI làm rơi lưu lượng. Khi kiểm tra **EndpointSlice**, họ thấy không có endpoint nào có điều kiện **ready=true**: ứng dụng vẫn khởi tạo cơ sở dữ liệu nên readiness probe trả 503. Trong một sự cố khác, Pod đã **Ready=True**, EndpointSlice chứa địa chỉ Pod và cổng đúng, nhưng request qua Service ClusterIP lại timeout do dataplane hoặc NetworkPolicy. Hai tình huống có triệu chứng tương tự nhưng **điểm cần sửa khác nhau**.

Bài thuộc chương **Kubernetes** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là luyện quy trình chẩn đoán từ triệu chứng đến DNS, IP, routing, TCP, TLS, HTTP và gRPC bằng **kubectl, logs, EndpointSlice, route và packet capture**. Trọng tâm: **phân biệt Pod chưa đủ điều kiện nhận traffic với lỗi chuyển tiếp từ client qua Service đến Pod**, tránh restart Pod, xóa NetworkPolicy hoặc sửa CNI khi chưa có bằng chứng.

Các ví dụ dùng namespace **shop**, Service **checkout-svc**, Deployment **checkout**, Pod **checkout-7d8b6c9f5-x1abc**, cổng **8080**, Pod IP **10.244.2.15**, ClusterIP **10.96.12.34** và hostname **checkout-svc.shop.svc.cluster.local**. Đây là dữ liệu giả định trong một cluster lab; CIDR và IP thực phụ thuộc cluster, CNI và IPAM. Chỉ thực hiện phép thử trên namespace, node và workload được cấp quyền.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **Pod phase Running**, cột **READY**, điều kiện **ContainersReady/Ready**, container state và readiness gates.
2. Giải thích **readinessProbe, livenessProbe, startupProbe** khác nhau ở cơ chế loại traffic và restart.
3. Đọc **Service selector**, **targetPort**, **EndpointSlice addresses/ports** và **ready/serving/terminating**.
4. So sánh **trong Pod**, **client → Pod IP**, **client → Service ClusterIP** và **client → Service DNS**.
5. Tách lỗi không có backend, backend không Ready, DNS, NetworkPolicy, Service dataplane, Pod CNI và ứng dụng/TLS.
6. Thu chứng cứ có đối chứng bằng lệnh chỉ đọc, request nhỏ, logs và packet capture.
7. Kết luận cơ chế và nghiệm thu từ đúng client từng bị ảnh hưởng.

## 2. Bốn lớp không được đánh đồng

~~~mermaid
flowchart LR
    C["Client Pod"] --> D["DNS: checkout-svc"]
    D --> V["Service VIP:80"]
    V --> T["Dataplane: kube-proxy / eBPF / CNI"]
    T --> P["Pod endpoint:8080"]
    R["Pod Ready / EndpointSlice conditions"] --> T
~~~

Đây là sơ đồ logic. **EndpointSlice và readiness là dữ liệu điều khiển backend selection**, không phải một hop packet đi qua. **CoreDNS không forward TCP request**: DNS trả địa chỉ, client kết nối tới đích. Service VIP do dataplane thực hiện, có thể dùng kube-proxy hoặc giải pháp thay thế.

| Lớp | Câu hỏi | Bằng chứng chính |
| --- | --- | --- |
| **Pod/application** | Container chạy, app listen, ứng dụng ready? | Conditions, probes, sockets, logs |
| **Service/control plane** | Service chọn Pod nào, endpoint nào có thể nhận traffic? | Selector, labels, EndpointSlice, ports |
| **Service/CNI dataplane** | Gói từ client tới backend được chuyển tiếp đúng? | Service VIP, Pod IP, node/CNI/NetworkPolicy, captures |
| **DNS và ứng dụng** | Client tới đúng IP:port và phản hồi TLS/HTTP đúng? | DNS, TCP trace, SNI/Host, status |

**Pod Ready=True không chứng minh Service route tốt. Có endpoint cũng không chứng minh request hoàn tất.** Và một Service không có ready endpoints chưa đủ để quy lỗi CNI.

## 3. Pod Running khác Pod Ready

| Trường | Ý nghĩa thực hành | Không được suy |
| --- | --- | --- |
| **status.phase=Running** | Pod đã vào node và có container đang chạy/đang khởi tạo hoặc restart theo định nghĩa phase | Toàn bộ containers đều ready |
| **Container state=Running** | Process trong container đang chạy | HTTP /ready thành công |
| **ContainersReady=True** | Các containers đã đạt điều kiện container ready | Pod Ready chắc True nếu có readiness gate |
| **Pod condition Ready=True** | Điều kiện sẵn sàng tổng hợp của Pod đã đạt | Network từ mọi client đều đi được |
| **kubectl get pods READY 1/1** | Số container ready trên tổng số được hiển thị | Custom Pod readiness gates chắc đều True |
| **CrashLoopBackOff** ở cột STATUS | Cách kubectl hiển thị container restart/backoff | Đây là Pod phase |
| **Terminating** ở kubectl | Pod đang được xóa/drain | Các TCP sessions đã kết thúc ngay |

~~~text
NAME                           READY   STATUS    RESTARTS   AGE
checkout-7d8b6c9f5-x1abc       0/1     Running   0          2m
checkout-7d8b6c9f5-y2def       1/1     Running   0          2m
~~~

Pod đầu tiên **Running nhưng container chưa ready**. Với readiness gates, cũng có thể thấy **1/1** nhưng **Pod Ready condition=False**. Nên đọc **PodScheduled**, **Initialized**, **ContainersReady**, **Ready** và các custom conditions. Một số phiên bản còn hiển thị **PodReadyToStartContainers**; không mặc định condition này có ở mọi cluster.

**Pending** có thể do lịch gán node, image pull, storage, init container hoặc sandbox/CNI. Phải kiểm tra Events và lý do cụ thể, không gọi mọi Pending là network failure.

## 4. Readiness, liveness và startup probes

| Probe | Mục tiêu | Nếu thất bại |
| --- | --- | --- |
| **readinessProbe** | Có thể nhận request mới? | Container không ready; Pod Ready có thể False; thường bị loại khỏi ready endpoints |
| **livenessProbe** | Container còn sống theo tiêu chí? | Kubelet có thể restart sau failureThreshold |
| **startupProbe** | Ứng dụng đã khởi tạo đủ để áp liveness/readiness? | Chưa thành công thì liveness/readiness chưa chạy; hết ngưỡng có thể restart |

**Readiness fail không tự restart container**, còn **liveness fail có thể restart**. 503 được trả ở ingress/proxy hay TCP timeout phụ thuộc nơi client kết nối và implementation; không phải mọi “no backend” đều tạo cùng HTTP status.

Ví dụ một phần Pod spec:

~~~yaml
containers:
  - name: checkout
    image: example.invalid/checkout:demo
    ports:
      - name: http
        containerPort: 8080
    readinessProbe:
      httpGet:
        path: /ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
    startupProbe:
      httpGet:
        path: /startup
        port: http
      periodSeconds: 5
      failureThreshold: 24
~~~

Đây là đoạn minh họa, không phải manifest đầy đủ hay ngưỡng chuẩn cho mọi workload. Phải chọn thông số theo startup, độ trễ phụ thuộc và SLO.

## 5. Unready cũng có thể bắt nguồn từ network path tới probe

Kubelet thực hiện HTTP/TCP probes thường theo đường **node → Pod IP:port**, không phải client → Service VIP. Vì vậy:

- App chỉ listen **127.0.0.1:8080** có thể trả lời curl localhost trong Pod nhưng không nhận HTTP/TCP probe tới **Pod IP:8080**.
- Probe **/ready** trả 404 hoặc 503 do app/dependency vẫn làm Pod Unready dù TCP connect tốt.
- **Node → Pod IP** lỗi do CNI/route/firewall cũng có thể làm probe timeout; không được kết luận mọi Unready là app bug.
- **exec probe** chạy trong container có góc nhìn khác probe HTTP/TCP của kubelet.
- **gRPC probe** có health semantics riêng; không suy mọi Pod đều có HTTP /ready.

Để kết luận, đọc **probe spec + Events + app logs + Pod IP test**; đừng xóa probe cho “xanh dashboard”. Làm thế có thể đưa backend chưa đủ khả năng phục vụ vào Service.

## 6. Service selector, targetPort và backend thực

~~~text
Service selector: app=checkout
Pod A labels: app=checkout, tier=api      -> match
Pod B labels: app=inventory, tier=api     -> không match
Service port: 80
Service targetPort: http
Pod/container named port http: 8080
EndpointSlice port: 8080
~~~

Service có **selector** thường chọn Pod qua labels và controller phản ánh endpoints vào EndpointSlice. Service không selector có thể quản trị endpoint qua cơ chế khác. Để điều tra **checkout-svc:80**, cần xác minh **port 80 → targetPort 8080**.

**containerPort** là metadata khai báo, không tạo listener; **targetPort** có thể là tên hoặc số. Tên phải khớp named container port theo thiết kế. Không suy từ replica count rằng Service chắc có bấy nhiêu ready endpoints.

## 7. Đọc toàn bộ EndpointSlices và điều kiện

~~~bash
kubectl -n shop get svc checkout-svc -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

Một Service có thể có **nhiều EndpointSlices**. Xem **addresses**, **ports**, **targetRef**, **nodeName**, **addressType** và **conditions** của từng endpoint; không chỉ đọc một slice hoặc suy mọi slice từ Endpoint resource cũ.

| Condition | Diễn giải | Ngoại lệ |
| --- | --- | --- |
| **ready** | Điều kiện đủ nhận traffic thông thường theo controller/policy | Service publishNotReadyAddresses và backend semantics đặc biệt |
| **serving** | Endpoint còn được xem là phục vụ, kể cả khi đang terminating | Không tự bảo đảm mọi request thành công |
| **terminating** | Endpoint liên quan Pod đang trong quá trình xóa | Không đồng nghĩa mọi connection dừng ngay |

Ở terminating endpoints, **ready thường false**, còn **serving có thể true** để hỗ trợ drain/traffic policy có điều kiện. Một số dataplanes có xử lý đặc biệt đối với local terminating endpoints; phải kiểm tra chính sách và implementation, không suy chắc là luôn được hoặc không được chọn.

Với **publishNotReadyAddresses=true**, có ngoại lệ so với readiness-based filtering thông thường; **không đồng nhất cứng ready flag với Pod Ready** khi chưa đọc cấu hình Service.

## 8. Readiness gates và rolling update

Pod có **readinessGates** yêu cầu thêm custom conditions ngoài các container. Khi container đã ready mà gate chưa True, Pod vẫn có thể **Ready=False**. Trong rolling update, Pod mới có thể Running nhưng chưa Ready (warm-up), còn Pod cũ đang Terminating và drain connections.

Các thông tin cần đọc thêm: **readyReplicas**, **availableReplicas**, **minReadySeconds**, **maxUnavailable/maxSurge**, shutdown grace và các custom readiness conditions. Không ép custom gates True hoặc hạ probe chỉ để Service có endpoints nếu workload chưa an toàn.

## 9. Bốn phép thử theo chặng

| Test | Nguồn | Đích | Điều gì được kiểm tra |
| --- | --- | --- | --- |
| **A. In-Pod** | Pod checkout | localhost:8080 hoặc PodIP:8080 | Process/listener/app |
| **B. Direct Pod IP** | Client Pod được phép | PodIP:8080 | CNI/NetworkPolicy/Pod listener |
| **C. Service VIP** | Cùng client Pod | ClusterIP:80 | Service selection/dataplane |
| **D. Service DNS** | Cùng client Pod | checkout-svc.shop.svc.cluster.local:80 | DNS + Service |

**A tốt, B lỗi:** nghĩ tới bind loopback, CNI/NetworkPolicy. **B tốt, C lỗi:** kiểm tra selector, EndpointSlice, targetPort và Service dataplane. **C tốt, D lỗi:** DNS/name/family có thể là ứng viên. **B thành công không chứng minh C thành công.** Giữ cùng client Pod, thời gian, protocol/path, TLS Host/SNI phù hợp.

## 10. Đọc Pod/Service/Deployment ở đúng namespace

~~~bash
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get deploy checkout -o wide
kubectl -n shop get svc checkout-svc -o yaml
kubectl -n shop describe pod checkout-7d8b6c9f5-x1abc
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc -o yaml
~~~

Ghi **Pod IP/node/labels/conditions**, container readiness/restarts, probe config, Service selector/ports/targetPort. Lệnh dùng namespace **-n shop** minh họa; phải thay bằng namespace được giao. **Forbidden** do RBAC không có nghĩa tài nguyên không tồn tại. Không dùng **-A** trên cluster đa tenant khi ngoài quyền điều tra.

## 11. Xem nguyên nhân Unready qua describe, Events và log

Trong cùng cửa sổ lỗi:

~~~bash
kubectl -n shop describe pod checkout-7d8b6c9f5-x1abc
kubectl -n shop logs checkout-7d8b6c9f5-x1abc -c checkout --tail=150 --timestamps
kubectl -n shop get events --sort-by=.metadata.creationTimestamp
~~~

**kubectl describe** có thể hiển thị **Conditions**, cấu hình probes, container restart count và Events như *Readiness probe failed: HTTP probe failed with statuscode: 503* hoặc *connection refused*. Tên/trình bày Event phụ thuộc Kubernetes version và component. **Một Event chỉ xác nhận kubelet ghi nhận probe lỗi**; cần tìm nguyên nhân từ response, socket, application dependencies hoặc đường node→Pod.

Nếu container đã restart, logs của phiên trước có thể giúp giải thích:

~~~bash
kubectl -n shop logs checkout-7d8b6c9f5-x1abc -c checkout --previous --tail=150 --timestamps
~~~

**--previous** có thể lỗi nếu không có phiên trước; không xem đó là bằng chứng restart không từng xảy ra. Với Deployment nhiều replicas, đọc log **Pod đang lỗi** và log của Pod đối chứng, tránh trộn request từ các Pod.

### Phân biệt một số thông báo probe

| Event/log | Giả thuyết ưu tiên | Chứng cứ tiếp |
| --- | --- | --- |
| HTTP **503** từ /ready | App có nhận request nhưng tự báo chưa sẵn sàng | App startup, DB/cache, dependency |
| HTTP **404** từ /ready | Sai path/virtual host/route hoặc app chưa expose endpoint | Probe spec, app routes, Host headers |
| **connection refused** tới Pod IP | App chưa listen hoặc bind loopback/sai port, có thể active reject | Pod socket, port, SYN/RST |
| **context deadline exceeded** / timeout | App quá chậm, CPU stall, node→Pod network loss | Latency, CPU, CNI path, packet capture |
| **exec probe failed** | Command trong container hoặc app check lỗi | Command output, executable, permissions |
| **FailedCreatePodSandBox** | CNI/sandbox/network setup không thành công | Events, runtime/kubelet/CNI logs |
| Restart tăng do liveness | Container bị kubelet restart theo threshold | Liveness spec, prior logs, node health |

**Không dùng Event text đơn lẻ để kết luận root cause**: một TCP timeout có thể đến từ app chưa chấp nhận kết nối, network path, firewall hoặc node bị nghẽn.

## 12. Lệnh lấy điều kiện Ready chính xác từ API

Đọc gọn điều kiện Pod thay vì chỉ nhìn cột READY:

~~~bash
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc \
  -o jsonpath='{range .status.conditions[*]}{.type}={.status} reason={.reason}{"\n"}{end}'
~~~

Đọc trạng thái containers:

~~~bash
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc \
  -o jsonpath='{range .status.containerStatuses[*]}{.name} ready={.ready} restarts={.restartCount}{"\n"}{end}'
~~~

Đọc chỉ riêng spec readiness gates nếu có:

~~~bash
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc \
  -o jsonpath='{.spec.readinessGates}'
~~~

Nếu **ContainersReady=True** và **Ready=False**, kiểm tra readiness gates/custom Pod conditions, Pod deletion và trạng thái node; không gọi ngay là lỗi TCP. Nếu container chưa ready, xem các cấu hình probe và startup/app status. JSONPath chỉ minh họa cho kubectl hỗ trợ; một số field không tồn tại sẽ in trống, cần đọc YAML đầy đủ khi nghi ngờ.

## 13. Service selector trượt labels: không phải lỗi chuyển tiếp gói

Ví dụ Service cấu hình:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-svc
  namespace: shop
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Nhưng Pod có label **app=checkout**. **Service không chọn Pod đó**, dù Pod có Ready=True và app trả HTTP 200 qua Pod IP. Hậu quả là EndpointSlice do Service controller tạo có thể không có endpoint của Pod này.

Đối chứng:

~~~bash
kubectl -n shop get svc checkout-svc -o yaml
kubectl -n shop get pods -l app=checkout-api --show-labels
kubectl -n shop get pods -l app=checkout --show-labels
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

**Cơ chế trực tiếp:** selector mismatch ở control plane, không phải CNI làm mất SYN. Nếu cần sửa labels/selector, phải biết owner của Deployment/Service và rollout scope; một nhãn có thể được nhiều Service/NetworkPolicy dựa vào, thay nó có thể mở hoặc đóng traffic ngoài ý muốn.

## 14. targetPort sai có thể gây lỗi dù endpoint ready

Giả sử Service:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: 9090
~~~

Trong khi app **listen 0.0.0.0:8080**. Một số endpoint entries vẫn có thể được tạo với **port 9090**, và Pod Ready có thể True nếu readiness probe kiểm tra port 8080. Client gọi Service:80 sẽ bị chuyển tới PodIP:9090, nơi không có listener.

**Phân biệt ba thông tin**:

| Trường | Ví dụ | Công dụng |
| --- | --- | --- |
| Service **port** | 80 | Cổng mà client dùng với Service VIP/DNS |
| Service **targetPort** | 9090 | Cổng backend mà Service hướng tới |
| App listening socket | 8080 | Cổng thực trên Pod IP theo process |

Nếu targetPort là **named port**, đọc tên **trên Pod được chọn**, không chỉ dựa vào Pod mẫu khác. Với workload có Pod templates khác nhau, cùng Service có thể xuất hiện Endpoints với named-port resolution khác nếu API/controller hỗ trợ; phải xem EndpointSlice thực thay vì giả định.

**Một khai báo containerPort:8080 không tự tạo listener**. App có thể không chạy, bind loopback hoặc phục vụ cổng khác.

## 15. EndpointSlice rỗng, endpoint chưa ready và Pod IP lỗi là ba điều khác

| Trạng thái quan sát | Ý nghĩa có thể | Hướng đầu tiên |
| --- | --- | --- |
| Không có EndpointSlice hoặc addresses cho Service selector-based | Chưa chọn Pod, controller sync delay, selector hoặc endpoint management sai | Service selector/Pod labels/controller |
| Có addresses nhưng **ready=false** | Pod unready/terminating/gates; Service policy có ngoại lệ | Pod conditions, probes, terminating, publishNotReadyAddresses |
| Có **ready=true** và đúng port | Control plane báo có backend đủ điều kiện | Test direct Pod IP và Service VIP để xác minh dataplane |
| Direct Pod IP không đi được từ client | CNI route, NetworkPolicy, Pod listener hoặc firewall | Source→PodIP capture, node/Pod socket |
| Direct Pod IP được, Service VIP không | Selector/endpoint metadata, targetPort hoặc Service dataplane | EndpointSlice/Service policy + node dataplane |
| Service VIP được, FQDN không | DNS record/search domain/family/cache | DNS query, CoreDNS, policy |

**Không có ready backend không đồng nghĩa network packet bị drop.** Ngược lại, Kubernetes báo ready backend nhưng dataplane vẫn có thể bị lỗi: dữ liệu điều khiển hợp lệ không bảo đảm tất cả nodes đã lập trình hoặc forwarding thành công.

## 16. Thu service endpoints theo đúng address family và port

Lệnh đọc:

~~~bash
kubectl -n shop get svc checkout-svc \
  -o jsonpath='{.spec.type}{" "}{.spec.clusterIP}{" "}{.spec.ipFamilies}{"\n"}'
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

Các thông tin quan trọng:

- **addressType: IPv4 hoặc IPv6** của EndpointSlice; đừng so IPv4 ClusterIP với một IPv6-only Pod endpoint không phù hợp.
- **ports[].protocol** là TCP, UDP hoặc SCTP theo cấu hình; dùng TCP test cho UDP Service không có ý nghĩa.
- **ports[].name/port** phải tương ứng Service targetPort được chọn.
- **targetRef** nếu có giúp nối tới Pod, nhưng EndpointSlice có thể do controller khác quản lý; không đoán từ tên slice.
- **nodeName/zone/hints** có thể liên quan topology-aware routing nếu được bật.
- **publishNotReadyAddresses**, **internalTrafficPolicy/externalTrafficPolicy**, **sessionAffinity** và termination có thể thay endpoint selection.

Đối với **headless Service (clusterIP: None)**, DNS có thể trả trực tiếp địa chỉ endpoints thay vì một Service VIP. Vì thế **không có ClusterIP để thử** không phải lỗi Service; chẩn đoán name resolution và Pod IP, readiness/endpoint publication theo headless semantics.

## 17. Test A: kiểm tra ứng dụng ngay trong Pod

Trong Pod được cấp quyền và có công cụ:

~~~bash
kubectl -n shop exec checkout-7d8b6c9f5-x1abc -c checkout -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://127.0.0.1:8080/ready'
~~~

Nếu image có **ss**:

~~~bash
kubectl -n shop exec checkout-7d8b6c9f5-x1abc -c checkout -- \
  sh -c 'ss -lnt'
~~~

Không phải image nào cũng có **sh, curl, ss**. Lỗi **executable not found** chỉ nói thiếu công cụ, **không chứng minh network lỗi**. Nếu chính Pod có nhiều containers, các containers trong cùng Pod thường **chia sẻ network namespace** nên cùng thấy localhost/socket namespace, dù filesystem/process view khác nhau.

**Nếu app chỉ bind 127.0.0.1**, test localhost có thể thành công nhưng kubelet TCP/HTTP probe và client Pod khác tới Pod IP không được. Do đó nếu được phép, đo thêm bằng **PodIP:8080** hoặc xem app socket bind, không chỉ test localhost.

## 18. Test B: client Pod đến Pod IP trực tiếp

Từ **cùng Pod nguồn đã gặp lỗi**, khi có công cụ:

~~~bash
kubectl -n shop exec client-demo -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://10.244.2.15:8080/ready'
~~~

**client-demo** và IP chỉ là placeholders; cần dùng Pod/endpoint thật từ inspect. Một số workload áp NetworkPolicy khác nhau theo **namespace/pod labels**: test từ một random debug Pod khác identity **có thể không đại diện cho client thật**.

Nếu B thất bại, ghi **actual Pod IP/port, source Pod IP/node/labels, destination node**, kiểm tra route, CNI, NetworkPolicy, ingress/egress chính sách và app bind. Nếu B thành công, xác định ít nhất **đường source→PodIP:8080** và app trả được request đó; chưa chứng minh Service VIP/dataplane hoặc mọi backend khác hoạt động.

## 19. Test C/D: ClusterIP và DNS trong cùng client Pod

~~~bash
kubectl -n shop exec client-demo -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://10.96.12.34:80/ready'

kubectl -n shop exec client-demo -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://checkout-svc.shop.svc.cluster.local:80/ready'
~~~

**Sử dụng /ready ở ví dụ chỉ để đối chiếu cùng app path**. Trong hệ thống thật, readiness endpoint có thể riêng nội bộ hoặc không đại diện API business; dùng test đúng app contract và authorization. **Không nhầm Service port 80 với Pod port 8080.**

Lựa chọn test:

- **VIP thành công, DNS lỗi:** ghi DNS answer, search domains, resolver và actual family.
- **Pod IP tốt, VIP lỗi:** kiểm tra backend metadata, Service port/targetPort, dataplane và traffic policy.
- **VIP tốt nhưng FQDN trả HTTP 404/421:** có thể HTTP Host, virtual host, TLS SNI hoặc routing chứ không phải DNS.
- **VIP đôi khi thành công:** Service có thể chọn nhiều backend, một số Pod/endpoint bị lỗi; cần ghép request tới backend thực thay vì chỉ một lần curl.

Một phép thử HTTP đơn lẻ không chứng minh toàn bộ Service khỏe, nhất là khi có nhiều replicas, load balancing, session affinity và proxy.

## 20. NetworkPolicy: backend Ready nhưng kết nối bị chặn

**NetworkPolicy không quyết định trực tiếp Pod Ready**; nó mô tả chính sách ingress/egress giữa các endpoints khi **CNI triển khai hỗ trợ và thực thi NetworkPolicy**. Không có NetworkPolicy không nhất thiết có nghĩa không có bất kỳ firewall/security group nào; policy có thể tồn tại ở node, cloud, service mesh hoặc nền tảng khác.

~~~bash
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy checkout-policy
kubectl -n shop get networkpolicy -o yaml
~~~

Tên **checkout-policy** chỉ là ví dụ. Để đánh giá một flow, cần biết:

- **Pod nguồn** thuộc namespace nào và mang **labels** nào.
- **Pod đích** thuộc namespace nào và mang **labels** nào.
- NetworkPolicy nào chọn **Pod đích** cho ingress, và policy nào chọn **Pod nguồn** cho egress.
- **policyTypes**, **ports**, **protocol**, **podSelector/namespaceSelector/ipBlock** có match flow thực không.
- CNI có thực thi policy như mong đợi không, và có các cơ chế ngoài NetworkPolicy không.

Nếu Pod bị isolation cho hướng **Ingress**, inbound traffic cần được **một rule allow tương ứng**; nếu Pod nguồn bị isolation cho **Egress**, outbound cần được allow. Để flow đi được khi cả hai phía chịu chính sách, cần **đủ cả hai hướng**. NetworkPolicies chuẩn có tính chất **additive allow**, không đọc thứ tự policy như ACL deny/allow tuyến tính.

### Ví dụ policy minh họa

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-policy
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Với policy trên, **Pod trong cùng namespace shop có label role=frontend** là nguồn phù hợp rule minh họa. Pod khác namespace **không tự được allow** chỉ vì có label role=frontend; muốn cross-namespace cần thiết kế namespaceSelector hoặc kết hợp selectors rõ ràng. NetworkPolicy port nói về **destination Pod port (8080)**, không mặc nhiên là Service port (80).

**Lưu ý:** cách packet được xét trước/sau Service DNAT/SNAT khác nhau theo network plugin, nên khi dùng ipBlock cho ClusterIP hoặc source NAT cần tham khảo implementation và đo packet thực. Không suy mọi plugin đánh giá Service VIP và Pod IP theo cùng địa chỉ ở cùng hook.

## 21. Bảng đối chứng giúp phân biệt NetworkPolicy với Service dataplane

Giả sử checkout Pod Ready=True, EndpointSlice ready=true:

| Phép thử | Kết quả | Hướng khoanh vùng |
| --- | --- | --- |
| checkout localhost:8080 | Pass | App ít nhất hoạt động trong namespace |
| frontend Pod cùng namespace → checkout PodIP:8080 | Pass | CNI/path/policy cho nguồn này hoạt động |
| client Pod khác namespace → cùng PodIP:8080 | Timeout | Nghi source identity/NetworkPolicy, cross-namespace path |
| frontend → checkout-svc:80 | Pass | Service dataplane cho frontend hoạt động |
| client Pod khác namespace → checkout-svc:80 | Timeout | Source policy, egress/ingress, route hoặc dataplane per-node |

Các nhận định là **giả thuyết**, không kết luận từ bảng một mình. Nếu source Pod ở **node khác**, còn frontend ở cùng node với backend, lỗi cross-node CNI cũng có thể giải thích khác biệt. Hãy so thêm **client cùng label trên node khác**, **client khác label trên cùng node** nếu có nguồn đối chứng hợp lệ.

Một NetworkPolicy có thể cho phép **readiness probe từ kubelet/node** theo behavior của CNI nhưng chặn **client Pod**, vì vậy Pod vẫn Ready trong khi một consumer nhận timeout. Ngược lại, cấu hình CNI/host policy sai có thể chặn đường probe khiến Pod Unready; **không giả định kubelet probe luôn bị/luôn không bị NetworkPolicy chặn**.

## 22. CNI Pod-to-Pod networking: phân biệt same-node và cross-node

Mỗi Pod thông thường có IP riêng trong Pod network, các container thuộc cùng Pod chia sẻ network namespace. Đường **Pod → Pod** có thể qua veth/bridge, vRouter, overlay VXLAN/Geneve, routing underlay, eBPF forwarding hoặc cloud network interface tùy plugin.

~~~text
Client Pod P1 trên Node A
   | TCP tới 10.244.2.15:8080
   v
Node A CNI forwarding / routing / policy
   |
   +-- cùng node? --> veth/Pod đích
   |
   +-- khác node? --> underlay/overlay/tunnel → Node B → Pod đích
~~~

Đối chứng tối thiểu:

1. Lấy **PodIP, nodeName** của client và backend.
2. Chọn một backend **cùng node** và một backend **khác node** nếu có và được phép.
3. Thử **direct Pod IP:port** theo cùng protocol/time từ cùng source.
4. So packet capture ở Pod/source node/destination node với CNI counters/logs.
5. Ghi route/MTU/tunnel/firewall state và packet translations thực.

**Same-node tốt nhưng cross-node lỗi** gợi underlay/overlay/encapsulation/MTU/security-group giữa nodes hơn là ứng dụng chưa Ready, nhưng phải kiểm tra selector, policy, node taints và chính backend khác nhau trước khi quy lỗi.

## 23. Service VIP được thực thi ra sao?

**Service ClusterIP** là virtual address của Service. Nó thường không tương ứng một process bind trực tiếp ClusterIP trên mọi node. Tùy cụm, Service packet translation và backend selection có thể do:

- **kube-proxy iptables mode**;
- **kube-proxy IPVS mode**;
- **kube-proxy nftables mode** trên các phiên bản/nền tảng hỗ trợ;
- **eBPF-based kube-proxy replacement** hoặc dataplane của CNI/cloud;
- **user-space proxy / L7 service mesh** ở những kiến trúc khác.

**Không có kube-proxy DaemonSet không tự chứng minh Service dataplane hỏng**: có thể dùng kube-proxy replacement hoặc control plane managed. Ngược lại, **Pod kube-proxy Running** không tự bảo đảm toàn bộ Service rules/BPF maps được lập trình đúng trên node đang lỗi.

Thông tin cần:

| Câu hỏi | Bằng chứng |
| --- | --- |
| Node nguồn dùng dataplane nào? | CNI/operator config, node agent/component logs được cấp quyền |
| Service VIP và port được lập trình? | iptables/IPVS/nftables/eBPF maps/counters tương ứng implementation |
| Endpoints đã đồng bộ? | EndpointSlice trạng thái mới và dataplane backend state |
| Traffic được NAT/forward tới Pod IP nào? | Conntrack/flow logs, TCP capture |
| Có node-specific failure không? | So client Pods trên nhiều nodes theo cùng request |

Đừng đụng **iptables -F**, **nft flush**, xóa BPF maps hay restart node agent để “nạp lại Service” khi chưa có change approval; có thể làm mất traffic của cả node.

## 24. Service endpoints tốt nhưng VIP thất bại trên một node

Giả sử **PodIP:8080** từ client trên Node A hoạt động; **Service VIP:80** từ Node A timeout, nhưng Service VIP từ Node B thành công. EndpointSlice cùng lúc có backend ready và Service/targetPort đúng.

Khả năng cần xem:

- Node A chưa đồng bộ **Service backend programming**;
- kube-proxy/eBPF agent ở Node A lỗi hoặc configuration drift;
- Policy/service routing xử lý khác trên Node A;
- conntrack state cũ/sai tuple hoặc source NAT;
- Node A chọn một backend bị lỗi theo sessionAffinity/topology; Node B chọn backend khác;
- CNI path đến backend được VIP chọn không giống direct Pod IP test trước.

**Không kết luận kube-proxy hỏng chỉ vì direct Pod IP pass, VIP fail.** Direct test có thể nhắm Pod A, còn Service chọn Pod B; hãy xác định backend thực qua application header/log, trace ID, socket flows hoặc capture khi được cấp quyền.

Một phép thử từ node host thay vì client Pod cũng có thể đi qua dataplane **OUTPUT/host path** khác luồng **Pod-to-Service**. So từ **cùng client Pod** là ưu tiên.

## 25. Headless Service: không có VIP là hành vi bình thường

Với **spec.clusterIP: None**, Service headless có thể dùng DNS trả về tập **endpoint addresses** phù hợp, thay vì một ClusterIP chung.

~~~text
checkout-headless.shop.svc.cluster.local
  → 10.244.2.15
  → 10.244.3.22
~~~

Vì vậy:

- **Không thử ClusterIP:80** như Service VIP nếu Service không có ClusterIP.
- Kiểm tra DNS record A/AAAA, Pod readiness/publication và EndpointSlice.
- Client có thể tự chọn Pod IP từ DNS; behavior load balancing/connection reuse nằm ở client library/DNS caching.
- **publishNotReadyAddresses** có thể làm địa chỉ chưa Ready được publish theo mục đích discovery (ví dụ một số StatefulSet bootstraps); không tự gọi đây là lỗi controller.

Một Service DNS lookup trả nhiều Pod IP không đồng nghĩa mọi Pod đó đang phục vụ tốt; cần thử từng endpoint, logs và status theo yêu cầu workload.

## 26. DNS: Pod Ready và Service VIP khỏe vẫn có thể lỗi tên

Kubernetes thường cung cấp Service DNS qua CoreDNS hoặc giải pháp tích hợp, nhưng một container có thể sử dụng **dnsPolicy/dnsConfig**, NodeLocal DNSCache hoặc DNS proxy riêng. Kiểm tra từ **Pod nguồn**:

~~~bash
kubectl -n shop exec client-demo -- sh -c 'cat /etc/resolv.conf'
kubectl -n shop exec client-demo -- sh -c 'getent hosts checkout-svc.shop.svc.cluster.local'
~~~

Nếu image không có **getent/sh**, dùng client logs hoặc debug workflow được phê duyệt. Nếu có **nslookup**, có thể thử DNS A/AAAA nhưng chú ý cách tool dùng resolver/search domain không hoàn toàn giống ứng dụng.

| Kết quả | Hướng điều tra |
| --- | --- |
| ClusterIP literal TCP/HTTP thành công, Service FQDN NXDOMAIN | Sai tên namespace, cluster domain, DNS records/Policy |
| FQDN trả IP khác ClusterIP dự kiến | Headless Service, cache, name shadowing, wrong namespace |
| FQDN DNS timeout | Pod DNS route/NetworkPolicy egress tới resolver, CoreDNS health |
| DNS thành công, TCP timeout | Chuyển sang Service/endpoint/dataplane, không gọi DNS lỗi |
| DNS trả AAAA, client IPv6 không đi được | IP family/dual-stack, DNS client selection và IPv6 path |

Trong một namespace, tên ngắn **checkout-svc** thường được mở rộng qua search domains; từ namespace khác nên dùng **checkout-svc.shop** hoặc FQDN theo cluster domain. **Không mặc định cluster domain luôn cluster.local**; hãy đọc cluster config/resolv.conf nếu có sai lệch.

## 27. InternalTrafficPolicy Local và Topology-aware Routing

Service có thể ảnh hưởng backend selection theo cấu hình:

| Cơ chế | Ảnh hưởng | Cạm bẫy |
| --- | --- | --- |
| **internalTrafficPolicy: Cluster** | Thông thường cho phép chuyển tới endpoints trên toàn cluster | Vẫn bị NetworkPolicy/CNI hạn chế |
| **internalTrafficPolicy: Local** | Chỉ nhận endpoints local với node nguồn cho traffic nội bộ của Service | Node không có local endpoint phù hợp có thể không phục vụ Service |
| **externalTrafficPolicy: Local** | Hành vi cho traffic NodePort/LB external theo local endpoints | Không áp suy luận trực tiếp cho mọi ClusterIP client |
| **topology-aware routing/hints** | Ưu tiên backend theo topology khi các điều kiện phù hợp | Không bảo đảm mọi request luôn cùng zone |
| **sessionAffinity: ClientIP** | Có thể ghim backend theo nguồn trong thời hạn cấu hình | Một backend lỗi có thể khiến cùng client liên tục fail |

Ví dụ **internalTrafficPolicy: Local** có thể tạo hiện tượng: client trên Node A kết nối Service thất bại khi Node A không có local ready endpoint, trong khi Pod IP ở Node B vẫn truy cập được trực tiếp. Đây có thể là hành vi **đúng chính sách**, không phải kube-proxy bug.

Đọc:

~~~bash
kubectl -n shop get svc checkout-svc \
  -o jsonpath='{.spec.internalTrafficPolicy}{" "}{.spec.externalTrafficPolicy}{" "}{.spec.sessionAffinity}{"\n"}'
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

**Không chuyển ngay Local → Cluster để chữa timeout** nếu Local là yêu cầu bảo toàn locality/source IP hoặc policy chi phí. Xác minh intended design và rollout placement.

## 28. Ingress, Gateway API và LoadBalancer thêm nhiều chặng

Một request từ Internet có thể đi:

~~~text
Internet client
  → cloud LB / node external IP / ingress gateway
  → Ingress/Gateway controller proxy
  → Service checkout-svc:80
  → endpoint PodIP:8080
  → app handler / dependency
~~~

Nếu client nhận **503 từ ingress** nhưng **Service VIP:80 từ Pod nội bộ thành công**, cần xem ingress backend registration, routing Host/path/TLS, backend namespace, controller health hoặc auth/policy. Nếu Service VIP thất bại ngay trong client Pod, ưu tiên Service/endpoint path trước khi quy lỗi cloud LB.

**Ingress object không tự forward packet**: controller/proxy thực thi, phải biết implementation. **Gateway API** có resource như Gateway/HTTPRoute và attachment conditions; quy trình cần xác định controller, listener, route matching, ReferenceGrant (nếu cross-namespace) và backendRefs, không suy toàn bộ 503 đều do EndpointSlice.

Không mở public NodePort hoặc thay LoadBalancer health check tùy tiện; thay đổi có thể tác động an ninh và availability.

## 29. Thu packet capture và log theo đúng chặng

Khi PodIP test và Service VIP test cho kết quả khác nhau, **packet evidence** giúp biết SYN tới đâu, có SYN-ACK/RST không và điểm nào đổi tuple. Có thể cần quan sát:

~~~text
P1: source client Pod / network namespace
  |
P2: source node dataplane / CNI / Service translation
  |
P3: destination node dataplane (nếu khác node)
  |
P4: destination Pod network namespace
  |
P5: process listener / application log
~~~

Nếu đã có quyền truy cập shell/node và được phê duyệt capture, Linux tcpdump ví dụ:

~~~bash
sudo tcpdump -i any -nn -s 128 -c 250 \
  -w /secure/incident/client-to-checkout.pcap \
  'tcp and (host 10.96.12.34 or host 10.244.2.15) and port 80 or tcp and host 10.244.2.15 and port 8080'
~~~

Biểu thức BPF trên chỉ là **ví dụ phạm vi hẹp**, cần điều chỉnh cặp IP:port và dấu ngoặc theo topology thật. Với CNI/NAT, packet ở source side có thể mang destination **ClusterIP:80**, trong khi ở destination Pod mang **PodIP:8080**; capture filter chỉ theo một tuple có thể bỏ lỡ phần còn lại. **-i any** và host capture cũng có thể tạo bản sao packet do nhìn nhiều interfaces; không đếm frame trùng là retransmission.

Ở cluster dùng eBPF/overlay, host capture không nhất thiết thấy mọi hook; cần xem **CNI-specific flow observability** hoặc capture ở Pod/node phù hợp. **Packet capture không được phép thì dừng tại logs, EndpointSlice, controller dataplane metrics**; không tự chạy privileged debug Pod hoặc truy cập node ngoài quyền.

### Khi đọc PCAP

| Dấu hiệu | Diễn giải có giới hạn |
| --- | --- |
| Client gửi SYN tới ClusterIP | Client đã cố kết nối Service VIP |
| Thấy DNAT tới PodIP | Có bằng chứng một phần Service translation |
| SYN tới PodIP, không có SYN-ACK | Listener, policy, Pod path hoặc capture miss |
| RST từ Pod | Có phản hồi reject tại endpoint/stack; xác minh origin và port |
| Pod trả SYN-ACK nhưng client không nhận | Nghi return path/NAT/stateful policy, capture fidelity |
| TCP established, HTTP 503 | Lỗi ở HTTP/proxy/app hoặc backend health, không còn là không TCP |

**Không suy packet loss chỉ từ không thấy gói trong một PCAP.** Ghi capture location, interface, dropped packets, offload/encapsulation và đồng bộ clock. Hai captures có thể khác IP/port do DNAT/SNAT hoặc do L7 proxy terminate TCP.

## 30. Kết hợp request ID và thời gian, không chỉ nhìn HTTP status

Trong một incident, cần ghép:

- **Client request ID/trace ID**, source Pod/namespace/node và FQDN/IP thực.
- **Service ClusterIP/port**, các EndpointSlices và chính sách traffic tại thời điểm request.
- **Backend selected** nếu log/app header/proxy trace có cho biết.
- **Pod conditions/probe Events** và trạng thái terminating theo cùng time window.
- **TCP SYN/SYN-ACK/RST**, HTTP status, gRPC status/trailers, TLS SNI/certificate.
- **Policy/drop counters**, CNI/node dataplane logs và route evidence nếu nghi forwarding.

Một HTTP 503 có thể đến từ **ứng dụng backend**, **Ingress/proxy khi không có ready upstream** hoặc **service mesh sidecar**. Hãy kiểm tra response headers, proxy logs và request IDs để xác định **ai phát 503**. Không lấy mỗi status 503 làm bằng chứng “Pod Unready”.

Nếu **gRPC trên HTTP/2** có HTTP 200 nhưng **grpc-status=14 (UNAVAILABLE)** trong trailers, RPC vẫn lỗi. Nếu TCP SYN/RST diễn ra trước TLS handshake, chưa có lý do điều tra application endpoint; nếu TLS handshake thành công nhưng SNI/Host không khớp, kube-proxy không nhất thiết là nguyên nhân.

## 31. So sánh source Pod trên nhiều node để tìm lỗi theo vị trí

Ma trận chẩn đoán mẫu:

| Nguồn thử | Node nguồn | Direct PodIP | Service VIP | DNS Service |
| --- | --- | --- | --- | --- |
| client-a | node-a | Pass | Pass | Pass |
| client-b | node-b | Pass | Fail | Fail |
| client-c | node-b | Pass | Fail | Fail |

Nếu **DNS Service Fail** nghĩa là **không phân giải tên** thì cần đo riêng resolver. Nhưng nếu lệnh curl theo tên thất bại **sau DNS resolution** do cùng TCP timeout như VIP, chưa chứng minh DNS lỗi. Ghi tách **DNS answer**, **TCP outcome**, **HTTP status** cho từng cell.

Mẫu này gợi ý **node-b-specific Service dataplane**; tuy nhiên còn có internalTrafficPolicy Local, backend affinity, source identity/NetworkPolicy, node health hoặc sự khác nhau về traffic family. Cần so Pod labels/policy, route, backend được chọn và agent metrics trước khi quy component.

Nếu **direct PodIP cùng node pass nhưng cross-node fail**, ưu tiên CNI/underlay/overlay/policy. Nếu **mọi source đều không direct tới một Pod** nhưng những Pod khác pass, ưu tiên Pod listener/Pod sandbox/node của endpoint đó.

## 32. Thời gian đồng bộ và thay đổi endpoint trong lúc rollout

Một kết luận có thể sai nếu đo ở nhiều thời điểm không tương ứng:

~~~text
10:00:00 Pod mới Running, Ready=False
10:00:05 Pod cũ terminating, EndpointSlice ready=False
10:00:07 Client request tới Service thất bại
10:00:10 Pod mới Ready=True, EndpointSlice cập nhật
10:00:12 CNI/dataplane đồng bộ backend
10:00:15 Lệnh curl thử lại thành công
~~~

Các mốc minh họa, không phải thời gian Kubernetes bảo đảm. **Không dùng snapshot EndpointSlice sau khi hệ thống phục hồi để phủ nhận thời điểm đã không có ready endpoints.** Trong triển khai rolling update, có thể có độ trễ giữa Pod condition, EndpointSlice update và dataplane convergence.

Quan sát theo thời gian có thể dùng:

~~~bash
kubectl -n shop get pods -l app=checkout -w
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -w
~~~

**-w** giữ kết nối theo dõi; dừng bằng Ctrl+C khi đủ dữ liệu. Hai command chạy ở những phiên riêng và timestamps màn hình có thể không căn tuyệt đối. Với các thay đổi nhanh, dùng timestamps/Events/metrics thích hợp và tránh lạm dụng watch trên API server.

## 33. Tình huống A — Pod Running, probe trả 503 vì phụ thuộc chưa sẵn sàng

**Bối cảnh:** Deployment checkout có 3 Pod Running, nhưng cả ba đều 0/1 READY. Client tới ingress nhận HTTP 503.

~~~text
describe pod:
  Ready: False
  Readiness probe failed: HTTP probe failed with statuscode: 503
app log:
  startup waiting for database connection pool
EndpointSlice checkout-svc:
  3 endpoints, conditions.ready=false
~~~

**Cơ chế trực tiếp:** ứng dụng chủ động báo chưa ready, nên Service không có endpoint ready thông thường để nhận request. **Root cause ứng viên:** DB dependency chưa sẵn sàng; cần logs/metrics DB, network đến DB, auth và app startup để xác minh. Không gọi đây là CNI Service forwarding failure khi chưa có bằng chứng.

**Hành động an toàn:** giải quyết dependency hoặc cấu hình readiness đúng contract; không xóa readinessProbe để traffic vào Pod đang chưa phục vụ được.

## 34. Tình huống B — Readiness HTTP probe sai path

**Bối cảnh:** app có endpoint **/health/ready** trả 200, nhưng manifest readinessProbe kiểm tra **/ready** và nhận 404. Kubelet ghi Readiness probe failed, containers Running.

**Nhận định:** HTTP request tới Pod IP đã nhận phản hồi, nên không có bằng chứng mất TCP tại chặng probe. Cơ chế trực tiếp là **readiness path mismatch**, không phải kube-proxy drop.

**Đối chứng:** log route, probe spec, curl PodIP:port với path đúng và sai, Host header nếu app dùng virtual host. Chỉ sửa probe path sau khi xác minh contract; không đổi port Service để che lỗi readiness.

## 35. Tình huống C — Container Ready nhưng Pod Ready=False vì readiness gate

**Bối cảnh:** kubectl get pods hiển thị 1/1 Running, nhưng Pod condition **Ready=False**. Container Ready=True; custom gate **example.invalid/ExternalAdmissionReady** còn False.

**Cơ chế ứng viên:** controller bên ngoài chưa xác nhận Pod có thể phục vụ, hoặc gate management lỗi. **Không thể kết luận Pod Ready chỉ dựa vào 1/1**.

**Cần đo:** Pod spec readinessGates, custom condition/reason, controller owner/logs và những endpoint ready hiện tại. Không tự patch Pod status hay xóa gate để ép lưu lượng vào trước khi điều kiện ngoài hoàn tất.

## 36. Tình huống D — Pod Ready nhưng Service selector sai

**Bối cảnh:** Pod checkout Ready=True và direct PodIP:8080 trả 200. Service checkout-svc có selector **app=checkout-api**, trong khi tất cả Pod mang **app=checkout**.

~~~text
kubectl get pod --show-labels:
  checkout-... app=checkout
kubectl get svc checkout-svc -o yaml:
  selector: app=checkout-api
kubectl get endpointslice -l kubernetes.io/service-name=checkout-svc:
  không có endpoint của checkout
~~~

**Cơ chế trực tiếp:** control-plane selection không chọn backend, **không phải CNI chưa forward packet tới Pod**. Đối chiếu owner Deployment/Helm/GitOps và các Service khác dùng cùng labels trước khi sửa. Nếu có Service không selector và EndpointSlices được quản trị riêng, phải đọc controller thay vì áp suy luận selector cho mọi trường hợp.

## 37. Tình huống E — Pod Ready, EndpointSlice có IP nhưng targetPort sai

**Bối cảnh:** app listen **0.0.0.0:8080**, probe /ready kiểm tra 8080 và Pod Ready=True. Service **port 80 → targetPort 9090**; EndpointSlice cũng ghi backend port 9090.

~~~text
PodIP:8080 -> HTTP 200
PodIP:9090 -> connection refused
ServiceVIP:80 -> refused hoặc lỗi theo dataplane
EndpointSlice: ready=true, port=9090
~~~

**Cơ chế:** Service map tới sai backend port, không phải mất route tới Pod IP. Kiểm tra targetPort (tên/số) và app socket. **Không dùng health probe pass để chứng minh Service port mapping đúng**; hai cấu hình có thể dùng port khác nhau.

## 38. Tình huống F — App chỉ bind localhost trong Pod

**Bối cảnh:** trong checkout Pod, curl **127.0.0.1:8080** trả HTTP 200 nhưng từ Pod khác tới **10.244.2.15:8080** gặp RST. Một HTTP readinessProbe tới Pod IP cũng không thành công.

**Cơ chế ứng viên mạnh:** app chỉ listen **127.0.0.1:8080** trong Pod network namespace, không bind Pod IP. Kiểm tra **ss -lnt** hoặc logs trước khi sửa.

**Điểm phân biệt:** probe chạy kiểu exec có thể thành công khi gọi localhost; điều đó **không bảo đảm** kết nối từ client Pod khác vào Pod IP được. Với Pod có sidecar proxy, xem socket thực của proxy/app và đường traffic đã được sidecar intercept.

## 39. Tình huống G — Pod Ready, policy chặn client khác namespace

**Bối cảnh:** checkout Pod Ready=True và EndpointSlice ready=true. Client trong namespace **shop** có label role=frontend gọi PodIP:8080 tốt; client namespace **reports** timeout dù FQDN và Pod IP đều chính xác.

**Đối chiếu:**

~~~text
NetworkPolicy checkout-policy:
  ingress cho Pod role=frontend cùng namespace shop
Client reports:
  namespace=reports, role=frontend
Readiness probe:
  vẫn pass và Pod Ready=True
~~~

**Cơ chế ứng viên:** policy giới hạn nguồn theo namespace; label role giống nhau không tự vượt ranh giới namespace. Tuy nhiên còn phải xem **egress NetworkPolicy của reports**, policy ngoài Kubernetes và thực thi CNI.

**Phép thử xác nhận:** source labels/namespace, policy rules, flow drop logs/counters, capture gần endpoints. Chỉ sửa selector/allow rule theo **nguồn cần thiết**, không xóa NetworkPolicy toàn namespace.

## 40. Tình huống H — Same-node tốt, cross-node CNI lỗi

**Bối cảnh:** checkout Pod trên Node B Ready=True. Client trên Node B gọi PodIP:8080 tốt; client trên Node A tới cùng PodIP timeout. Service VIP đôi khi thành công vì chọn backend ở Node A.

**Giả thuyết:** underlay/overlay routing, tunnel encapsulation, host firewall, CNI agent hoặc NetworkPolicy cross-node. Cần xác định source labels và traffic policy giống nhau, rồi xem node routing/MTU, tunnel/VTEP logs và capture ở Node A, Node B.

**Không kết luận ngay** Pod Unready; kubelet trên Node B có thể probe Pod local thành công, trong khi Node A không route được tới PodIP ở Node B. Hệ quả là readiness và cross-node connectivity **có thể lệch nhau**.

## 41. Tình huống I — PodIP tốt, Service VIP chỉ lỗi trên Node A

**Bối cảnh:** Service checkout-svc có EndpointSlice ready=true và đúng port. Client trên Node A gọi trực tiếp **10.244.2.15:8080** được, nhưng gọi **10.96.12.34:80** timeout. Client trên Node B gọi cả hai được.

**Giả thuyết ưu tiên:** Service dataplane/backend programming hoặc flow state khác ở Node A; cũng có thể traffic policy Local, backend selection khác hoặc rule theo source.

**Cần xác minh:** Service spec, Endpoints, policy, node-specific kube-proxy/eBPF agent metrics, NAT/conntrack, real backend được VIP chọn và packet path. **Kube-proxy pod Running cũng không tự bảo đảm rules đúng**; không restart kube-proxy/CNI trên toàn cluster để thử.

## 42. Tình huống J — internalTrafficPolicy Local làm VIP không có backend trên node

**Bối cảnh:** Service cấu hình **internalTrafficPolicy: Local**, checkout ready Pod chỉ chạy trên Node B. Client ở Node A thử ClusterIP:80 thất bại, nhưng direct PodIP của backend Node B lại hoạt động và client trên Node B gọi VIP tốt.

**Cơ chế theo thiết kế:** traffic nội bộ qua Service cần local endpoint phù hợp trên Node A; không có thì Service có thể không forward. Điều này khác với CNI L3 không route được đến Node B.

**Hướng xử lý:** xác minh Local là yêu cầu kiến trúc hay lỗi cấu hình, các replicas/placement/DaemonSet topology và hậu quả nếu đổi traffic policy. Không tự chuyển Local → Cluster hoặc ép lịch Pod khi chưa có change approval.

## 43. Tình huống K — Headless Service không có ClusterIP

**Bối cảnh:** StatefulSet sử dụng **checkout-headless** với **clusterIP: None**. Operator kiểm tra **kubectl get svc** và tưởng Service hỏng vì ClusterIP trống; DNS trả các địa chỉ Pod IP thay vì VIP.

**Giải thích:** headless Service không tạo VIP kiểu ClusterIP thông thường; traffic đi theo IP do client nhận từ DNS/EndpointSlice. Nếu DNS không trả địa chỉ, xem Pod readiness, publishNotReadyAddresses, EndpointSlice và DNS logic.

**Không sửa** bằng cách tạo một Service ClusterIP tùy tiện cho StatefulSet có nhu cầu DNS/endpoint identity riêng. Một cơ chế discovery hợp lệ không phải bằng chứng lỗi forward.

## 44. Tình huống L — ClusterIP hoạt động, tên Service không phân giải

**Bối cảnh:** cùng client Pod:

~~~text
curl http://10.96.12.34:80/ready    -> HTTP 200
getent hosts checkout-svc.shop.svc.cluster.local -> không có kết quả
curl http://checkout-svc.shop.svc.cluster.local:80/ready -> lỗi resolve
~~~

**Cơ chế ứng viên:** DNS name, dnsPolicy/resolv.conf, CoreDNS/NodeLocal DNSCache hoặc DNS egress policy, không phải trực tiếp Service VIP forwarding. Kiểm tra hostname/namespace/cluster domain, DNS query logs, UDP/TCP 53 reachability và cache.

**Cẩn trọng:** **DNS resolve thành công nhưng curl theo tên trả 404** là vấn đề khác: HTTP Host/virtual host hoặc SNI có thể thay route; không gom mọi khác biệt giữa IP URL và FQDN URL thành DNS failure.

## 45. Tình huống M — Ingress 503 trong khi Service nội bộ tốt

**Bối cảnh:** trong client Pod của namespace shop, **checkout-svc:80** trả HTTP 200. Client Internet qua Ingress **checkout.example.test** nhận 503 từ proxy.

**Khoanh vùng:** Ingress/Gateway controller backend reference, namespace/port match, route Host/path, TLS SNI, readiness cache của controller, Service name, ingress auth/service mesh và backend health. Đọc proxy access/error logs và backend request ID.

**Không quy Pod Unready** khi EndpointSlice của Service có ready endpoints và internal Service path đã được xác minh trong đúng thời gian, trừ khi proxy chọn backend khác hoặc trạng thái endpoint thay đổi trong thời gian lỗi.

## 46. Tình huống N — Rolling update tạo khoảng trống ready endpoints

**Bối cảnh:** Deployment checkout có Pod cũ bị xóa và các Pod mới đang warm-up. Trong một cửa sổ ngắn, **all new Pods Running nhưng Ready=False**; EndpointSlice không có ready endpoints. Ingress 503 rồi tự hồi phục.

**Cơ chế trực tiếp:** rollout/readiness coverage gap, không nhất thiết CNI mất packet. Xem rollout strategy, readiness/startup probes, minReadySeconds, terminating Pods/draining, PDB và capacity; ghi timeline trước-sau.

**Chú ý:** trạng thái **terminating/serving** có thể khiến một số dataplanes tiếp tục hỗ trợ traffic drain theo policy đặc thù. Không suy từ tên trạng thái một mình rằng mọi terminating endpoint đều được dùng hoặc bị loại.

## 47. Tình huống O — TCP qua Service tốt, TLS/gRPC lỗi

**Bối cảnh:** TCP SYN/SYN-ACK hoàn tất qua ClusterIP:443 đến Pod backend; nhưng HTTPS báo certificate mismatch hoặc gRPC trả **grpc-status=14 UNAVAILABLE**.

**Phân biệt:**

- **TLS mismatch:** kiểm tra SNI, URL hostname, certificate SAN/CA, TLS termination tại ingress/sidecar/backend.
- **HTTP 404/421:** kiểm tra Host/:authority, virtual host/route, không quy lỗi gói IP ngay.
- **gRPC UNAVAILABLE:** kiểm tra HTTP/2 backend, deadline, trailers, path service/method và upstream logs.
- **HTTP 200** không đồng nghĩa gRPC RPC thành công nếu grpc-status trong trailers là lỗi.

**Cơ chế:** kết nối transport có thể tốt nhưng application protocol sai. Thay kube-proxy/NetworkPolicy khi chưa có bằng chứng L3/L4 thất bại thường không giải quyết lỗi TLS/gRPC.

## 48. Tình huống P — Dual-stack: IPv4 tốt, IPv6 thất bại

**Bối cảnh:** Service có ipFamilies gồm IPv4 và IPv6, client Pod dùng AAAA/VIP IPv6 nhưng app hoặc CNI thiếu đường IPv6 backend, trong khi gọi IPv4 VIP thành công.

**Đối chiếu:** Service ipFamilyPolicy/ipFamilies/clusterIPs, EndpointSlice **addressType**, source Pod IPv6 route, destination Pod IPv6 listener, CNI/NetworkPolicy IPv6, NDP và PMTU/ICMPv6. Phép thử **IPv4** không chứng minh Service **IPv6** hoạt động.

Nếu IPv6 DNS answer hợp lệ nhưng TCP không có route, ưu tiên IPv6 path chứ không đổi probe HTTP. Nếu IPv6 TCP tốt mà TLS không hợp lệ, chuyển kiểm tra SNI/cert. **Không tắt toàn bộ IPv6 hoặc xóa AAAA** chỉ để làm mất triệu chứng của một nhóm client; làm vậy có thể vi phạm yêu cầu dual-stack.

## 49. Các ngộ nhận dễ dẫn đến sửa sai tầng

| Nhận định vội | Cách hiểu đúng |
| --- | --- |
| “Pod Running là đã sẵn sàng nhận traffic.” | Đọc **containerReady, Pod Ready, readiness gates** và probes |
| “READY 1/1 nghĩa Pod Ready=True trong mọi trường hợp.” | Readiness gates có thể giữ Pod Ready=False |
| “Pod Unready chứng minh CNI hỏng.” | App/dependency/probe config cũng có thể fail; CNI là một ứng viên cần đo |
| “Readiness fail sẽ luôn restart container.” | Readiness khác liveness; liveness/startup có thể dẫn tới restart |
| “Probe pass nghĩa client qua Service chắc gọi được.” | Kubelet probe từ node đến Pod, không phải mọi client/Service path |
| “Replica count=3 nghĩa Service có ba ready endpoints.” | Service selector, readiness và EndpointSlice quyết định |
| “Pod Ready=True nghĩa Service đã chọn Pod.” | Selector/labels hoặc Service không selector còn quan trọng |
| “EndpointSlice có address là ready endpoint.” | Phải đọc conditions.ready/serving/terminating và policy |
| “Một EndpointSlice chứa hết backend.” | Service có thể có nhiều slices |
| “targetPort và Service port luôn giống nhau.” | Port 80 có thể map tới Pod port 8080 |
| “containerPort khai 8080 chứng minh app listen.” | containerPort chỉ metadata, phải xem socket thực |
| “PodIP pass nghĩa VIP chắc pass.” | Service selection/dataplane là đường khác |
| “VIP pass nghĩa DNS hoạt động.” | DNS query độc lập, đo riêng FQDN/answer |
| “FQDN HTTP 404 nghĩa DNS lỗi.” | HTTP Host/SNI/route có thể thay response sau DNS |
| “NetworkPolicy là firewall theo thứ tự allow/deny.” | K8s NetworkPolicy chuẩn là additive allow khi hướng đã isolated |
| “Không thấy NetworkPolicy nghĩa không có security rule.” | Cloud SG, mesh, host firewall, CNI-specific policy vẫn có thể áp dụng |
| “Readiness probe và client Pod bị cùng NetworkPolicy.” | Source/host path và CNI behavior có thể khác |
| “kube-proxy pod Running chứng minh VIP ổn.” | Dataplane rules/maps và convergence cần kiểm chứng |
| “Không có kube-proxy DaemonSet là Service hỏng.” | Có thể dùng eBPF/kube-proxy replacement |
| “Service VIP là process bind IP trên mỗi node.” | Thường là virtual translation/forwarding trong dataplane |
| “Không có ClusterIP ở headless Service là bug.” | Headless Service chủ ý trả Pod endpoints qua DNS |
| “Local traffic policy mà node không có backend là CNI lỗi.” | Có thể đúng policy khi không có local ready endpoint |
| “Ingress trả 503 nghĩa Service mất endpoint.” | Ingress routing, controller, backend refs và app cũng có thể trả 503 |
| “TCP established nghĩa TLS/HTTP/gRPC đều tốt.” | Mỗi lớp có handshake/status riêng |
| “HTTP 200 nghĩa gRPC thành công.” | Phải kiểm tra grpc-status/trailers |
| “Một curl từ debug Pod thay thế client thật.” | Khác labels, namespace, node, policy, proxy và routing |
| “Test PodIP trực tiếp bằng IP luôn tương đương HTTPS FQDN.” | SNI/Host/certificate khác nếu thay hostname |
| “Xóa NetworkPolicy sẽ chứng minh nguyên nhân.” | Thay đổi mở quyền rộng, có rủi ro và mất chứng cứ |
| “Restart kube-proxy/CNI là bước thử vô hại.” | Có thể ảnh hưởng traffic nhiều Pods/nodes |
| “EndpointSlice hiện tại chứng minh trạng thái 10 phút trước.” | Phải ghép timestamp/probe Events/rollout timeline |

## 50. Quy trình quyết định từ triệu chứng đến nguyên nhân

~~~mermaid
flowchart TD
    A["Service lỗi: 503 / timeout / refused"] --> B["Xác định source, dest, transport và thời điểm"]
    B --> C["Đọc Pod phase, Ready/ContainersReady, probes"]
    C --> D{"Pod chưa Ready?"}
    D -->|Có| E["Probe Events, readiness gates, app/dependency, node→Pod path"]
    D -->|Không| F["Service selector, labels, targetPort, EndpointSlice"]
    E --> G["Đọc EndpointSlice ready/serving/terminating"]
    F --> G
    G --> H{"Có backend đủ điều kiện theo policy?"}
    H -->|Không| I["Control plane / readiness / rollout / selector"]
    H -->|Có| J["Thử app local, PodIP, ServiceVIP, ServiceDNS"]
    J --> K{"Direct PodIP lỗi?"}
    K -->|Có| L["Pod listener, CNI, policy, route, node topology"]
    K -->|Không| M{"Service VIP lỗi?"}
    M -->|Có| N["Service dataplane/ports/traffic policy/backend selection"]
    M -->|Không| O{"Service DNS hoặc L7 lỗi?"}
    O -->|Có| P["DNS/Host/SNI/proxy/TLS/HTTP/gRPC"]
    O -->|Không| Q["So cohort, rollout timeline, intermittent failures"]
    I --> R["Đối chiếu logs/packets/flow và giả thuyết bác bỏ"]
    L --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Mitigation được duyệt, rollback, nghiệm thu client thực"]
~~~

### Checklist vận hành 16 bước

1. **Định nghĩa lỗi:** source Pod/namespace/node, destination FQDN/VIP:port, TCP/UDP, status/error, request ID và timestamp.
2. **Giới hạn phạm vi:** một Pod, một node, một namespace, một Service hay nhiều AZ/cluster?
3. **Đọc Deployment/Pod:** phase, restarts, Conditions, readiness gates, probe config và Events.
4. **Phân loại probe failure:** app HTTP 503/404, refused, timeout, exec failure hay CNI sandbox setup.
5. **Đọc Service spec:** namespace/name, selector, type, clusterIP(s), ports, targetPort, traffic policies.
6. **Đọc tất cả EndpointSlices:** addresses, addressType, ports, targetRef, nodeName, ready/serving/terminating.
7. **Xác định ngoại lệ:** headless, publishNotReadyAddresses, terminating/drain, internalTrafficPolicy Local.
8. **Thử app local trong Pod:** localhost/Pod IP, process listener, app health và backend dependencies.
9. **Thử direct Pod IP từ source thật:** kiểm tra CNI/NetworkPolicy/route và Pod listener.
10. **Thử Service VIP từ cùng source:** tách Service mapping/dataplane; so backend được chọn.
11. **Thử FQDN từ cùng source:** ghi DNS answer, address family, search domain, TCP status và HTTP Host.
12. **So nodes/labels:** source Pod trên node khác, backend local/remote, namespace/policy khác nhau.
13. **Thu network evidence khi cần:** CNI agent/flow logs, kube-proxy/eBPF state, NAT/conntrack và SYN/ACK captures.
14. **Xác minh L7:** Ingress/Gateway route, mesh, TLS SNI/cert, HTTP/gRPC status và request trace.
15. **Ghép timeline:** rollout/Pod terminating, EndpointSlice update, dataplane convergence, source retry.
16. **Kết luận và nghiệm thu:** cơ chế trực tiếp, root cause nếu đủ bằng chứng, phê duyệt, rollback, thử lại đúng client/SLO.

**Không nhảy từ bước 1 đến bước 13** chỉ vì một request timeout: nhiều tình huống đã được giải thích đầy đủ bởi readiness, selector hoặc targetPort. Ngược lại, nếu Service có endpoint ready mà TCP vẫn thất bại, đừng chỉnh probe trước khi xác minh dataplane.

## 51. Mẫu biên bản tách readiness và forwarding

~~~text
Incident ID, ngày giờ UTC, timezone, người chịu trách nhiệm:
Symptom: HTTP status/TCP errno/gRPC status/timeout, request ID:
Client/source Pod, namespace, PodIP, node, labels, network policy:
Đích FQDN, A/AAAA, Service ClusterIP(s), port/protocol:
Deployment/Pod names, PodIPs, nodeNames, replica counts:
Pod phase, ContainersReady, Pod Ready, readinessGates:
Readiness/liveness/startup probe definitions và failures:
Pod Events, prior/current app logs và timestamps:
Service selector, Pod labels, type, port/targetPort:
Service traffic policy, publishNotReadyAddresses:
Tất cả EndpointSlices: addressType, addresses, ports:
Endpoint conditions ready/serving/terminating, targetRef:
Tình trạng rollout/termination và EndpointSlice timeline:
Test A in-Pod localhost/PodIP và app listener:
Test B source→PodIP:port, DNS N/A, TCP/TLS/HTTP:
Test C source→ClusterIP:servicePort, backend selected:
Test D source→Service FQDN:port, DNS answer, SNI/Host:
Source cùng node/khác node, same/different namespace test:
NetworkPolicy ingress/egress, CNI flow drops và logs:
Service dataplane mode, node-specific rules/maps/counters:
Route/CNI/overlay/MTU, source/destination before/after NAT:
Packet capture P1/P2/P3/P4: filter, drops, clock quality:
Ingress/Gateway/mesh logs, Host/path/backendRef, status:
TLS/gRPC/request trace và application dependencies:
Thay đổi gần đây: image/probe/selector/targetPort/policy/CNI:
Giả thuyết và phép thử bác bỏ:
Cơ chế trực tiếp đã chứng minh:
Root cause nếu đã xác minh, điểm chưa chắc chắn:
Change owner, phê duyệt, rollback và blast radius:
Nghiệm thu đúng nguồn, error rate, latency và SLO:
~~~

### Kết luận ví dụ khi thiếu chứng cứ

> “Service checkout-svc trả timeout từ client Pod trên Node A. Checkout Pods đều có Ready=True và EndpointSlice chứa ready endpoints, nhưng chưa có phép thử direct PodIP và chưa biết client đang bị NetworkPolicy nào chọn. Không đủ căn cứ quy lỗi kube-proxy; cần đối chứng từ cùng client tới PodIP/VIP, kiểm tra traffic policy và node dataplane.”

### Kết luận khi cơ chế readiness đã rõ

> “Trong 10:02–10:07, ba Pods checkout đều Running nhưng Ready=False. Kubelet ghi HTTP readiness probe /ready trả 503, app log cùng thời gian báo chưa kết nối được dependency. EndpointSlice không có ready endpoints theo Service policy thông thường. Cơ chế trực tiếp khiến Service không có backend đủ điều kiện là readiness failure; chưa khẳng định dependency lỗi do network hay application cho tới khi đối chiếu kết nối và log DB.”

### Kết luận khi có bằng chứng forwarding

> “Trong khoảng 10:02–10:07, EndpointSlice có PodIP:8080 ready=true, app local và direct PodIP từ client A đều trả 200, nhưng request tới ClusterIP:80 từ A timeout. Cấu hình Service port/targetPort và traffic policy đã được đối chiếu. Capture node A thấy SYN tới VIP nhưng không có forward tương ứng tới ready backend trong thời gian lỗi; client B trên Node B vẫn kết nối Service tốt. Cơ chế nghi vấn được khoanh tại Service dataplane phía Node A, nhưng root cause kube-proxy/eBPF/conntrack cần xác minh thêm qua agent logs/counters.”

## 52. Biện pháp sửa và tiêu chí nghiệm thu an toàn

| Cơ chế xác minh | Hướng khắc phục theo thiết kế | Rủi ro sửa sai |
| --- | --- | --- |
| Readiness path/port sai | Sửa probe đúng app contract, cân nhắc startup time | Route traffic tới Pod thật sự chưa sẵn sàng |
| App chờ dependency | Sửa dependency/connectivity/capacity, readiness theo khả năng thật | Tắt probe che outage |
| Readiness gate chưa đạt | Xem controller/condition owner và lifecycle | Ép Ready có thể phá logic an toàn |
| Selector/labels mismatch | Đồng bộ Service selector và Deployment labels theo owner | Thay label có thể ảnh hưởng Service/Policy khác |
| Service targetPort sai | Sửa mapping Service backend theo listener thật | Gián đoạn tất cả clients gọi Service |
| App chỉ bind loopback | Sửa listener interface có kiểm soát | Tăng bề mặt truy cập Pod |
| NetworkPolicy chặn sai nguồn | Sửa allow rule giới hạn namespace/pod/port | Mở truy cập ngang nếu nới quá rộng |
| Cross-node CNI path lỗi | Sửa route/tunnel/firewall/MTU theo evidence | Ảnh hưởng nhiều Pods/nodes |
| Node Service dataplane stale | Sửa agent/config/state theo runbook nhà cung cấp | Restart agent hàng loạt làm mất traffic |
| Local traffic policy không có backend | Thay placement/replicas hoặc policy theo thiết kế | Đổi semantics locality/source |
| Ingress route lỗi | Sửa Host/path/backendRef/cert theo request logs | Ảnh hưởng public endpoints |
| DNS resolution lỗi | Sửa dnsPolicy, resolver/CoreDNS/NetworkPolicy scope | Thay cluster DNS gây tác động rộng |
| IPv4/IPv6 mismatch | Đồng bộ IP families, routes, listeners và policy | Có thể làm nhóm client dual-stack khác lỗi |

**Tránh thao tác phá chứng cứ:** kubectl delete Pod/EndpointSlice/NetworkPolicy, scale deployment về 0, patch Pod status, rollout restart, restart CNI/kube-proxy/CoreDNS hoặc flush conntrack/iptables như phép thử đầu. Những thao tác ấy **thay trạng thái cluster và có thể làm gián đoạn production**; chỉ dùng sau khi đủ căn cứ, được chủ sở hữu phê duyệt và có rollback.

Nếu image không có curl/ss, dùng logs hoặc debug công cụ được tổ chức phê duyệt. **kubectl debug/ephemeral containers và triển khai debug Pod là thao tác có thay đổi cluster state/quyền**, không phải lệnh chỉ đọc; cần xác nhận RBAC, policy, image trust và thu thập tối thiểu.

### Tiêu chí nghiệm thu

1. Pod Ready/ContainersReady đúng theo **probe/gate contract**, không chỉ “trở thành màu xanh”.
2. Service selector và EndpointSlices cho thấy **backend đúng, cổng đúng và điều kiện phù hợp**, kể cả rolling update/terminating.
3. **Direct PodIP** và **Service VIP** đều phục vụ từ **nguồn từng lỗi** theo thiết kế; so trên nhiều nodes/labels.
4. Service DNS trả **địa chỉ đúng family**, client kết nối thành công qua tên thực.
5. Ingress/Gateway/proxy nếu có trả HTTP/gRPC status đúng, TLS SNI/certificate hợp lệ.
6. Error rate, latency và SLO end-to-end cải thiện trong cửa sổ tương đương.
7. NetworkPolicy và publish exposure vẫn đáp ứng security policy; không mở dư quyền.
8. Sau rollout/redeploy, backend selection, readiness và dataplane vẫn ổn; có owner giám sát và rollback.

## 53. Bài tự luyện và gợi ý đáp án

### Bài 1 — Running có đủ để Service nhận Pod?

Một Pod đang phase Running nhưng cột READY 0/1; client nhận lỗi qua Service. Có thể kết luận CNI mất packet không?

**Gợi ý:** chưa. Kiểm tra Pod conditions/readiness probe, Service selector, EndpointSlice conditions. Pod chưa Ready có thể bị loại khỏi backend selection trước khi cần điều tra chuyển tiếp gói.

### Bài 2 — Readiness khác liveness

Pod Running, readinessProbe trả 503 nhiều lần, restartCount không tăng. Điều này có bất thường?

**Gợi ý:** không. Readiness fail làm Pod không ready theo ngữ nghĩa probe nhưng **không tự restart container**; liveness/startup có thể dẫn đến restart theo ngưỡng.

### Bài 3 — 1/1 nhưng Pod Ready=False

kubectl get pods hiển thị 1/1 Running, nhưng .status.conditions Ready=False. Nên đọc gì?

**Gợi ý:** **readinessGates** và custom Pod conditions, ContainersReady, deletion state và Events. Cột READY báo số containers ready, không thay thế Pod Ready condition.

### Bài 4 — Probe HTTP 503

Kubelet báo readiness /ready HTTP 503, app logs ghi “warming cache”. Có thể gọi đây là lỗi forwarding qua Service?

**Gợi ý:** chưa. Probe tới Pod đã nhận HTTP response. Cơ chế trực tiếp là app chưa ready theo contract; root cause cache/warm-up cần app/dependency telemetry.

### Bài 5 — Probe timeout có chắc app lỗi?

Kubelet HTTP probe timeout, trong khi một số request từ Pod khác vẫn hoạt động. Có thể khẳng định app bị deadlock?

**Gợi ý:** không. Kiểm tra node→Pod IP path, CNI, host firewall, latency, app load, kubelet Events và packet capture. Probe có source/path khác client.

### Bài 6 — Selector không match

Service có selector app=checkout-api, các Pod Ready=True lại mang app=checkout. EndpointSlice thiếu backend checkout. Lớp lỗi?

**Gợi ý:** **Service/control plane selection**; cần đồng bộ selector/labels theo thiết kế. Không sửa kube-proxy khi Service chưa chọn endpoint.

### Bài 7 — Service port và targetPort

Client gọi Service port 80, Service targetPort 9090, app listen 8080. PodIP:8080 được nhưng Service VIP:80 refused. Cơ chế hợp lý?

**Gợi ý:** **targetPort sai** hoặc backend port không có listener. Kiểm tra EndpointSlice port và app socket; Service port không bắt buộc bằng container port.

### Bài 8 — Named targetPort

Service targetPort=http; Pod có named port http:8080. Có đủ bằng chứng process đang listen 8080 không?

**Gợi ý:** không. Named container port chỉ hỗ trợ mapping; cần socket/process log hoặc TCP test trên PodIP:8080.

### Bài 9 — EndpointSlice có địa chỉ nhưng ready=false

EndpointSlice chứa PodIP:8080, conditions.ready=false. Có được xem như backend healthy cho mọi request không?

**Gợi ý:** không. Đọc Pod Ready, terminating, serving, publishNotReadyAddresses và Service policy. Có address không đồng nghĩa ready cho traffic thông thường.

### Bài 10 — Terminating và serving

Pod đang Terminating, EndpointSlice ready=false, serving=true. Có thể khẳng định nó không bao giờ nhận traffic nữa không?

**Gợi ý:** chưa. Một số traffic policies và dataplanes có logic drain/local terminating endpoints. Phải xem implementation, endpoint conditions và thời gian rollout.

### Bài 11 — A tốt nhưng B lỗi

Checkout Pod curl localhost:8080 thành công, client Pod khác gọi checkout PodIP:8080 bị refused. Hai giả thuyết cần ưu tiên?

**Gợi ý:** app **chỉ bind 127.0.0.1** hoặc có **active reject/policy** theo đường remote. Đọc socket bind và SYN/RST.

### Bài 12 — B tốt nhưng C lỗi

Từ cùng client, direct PodIP:8080 HTTP 200, ClusterIP:80 timeout. Nên kiểm tra gì trước khi restart CNI?

**Gợi ý:** Service selector, EndpointSlices, Service targetPort/traffic policy, backend VIP thật sự chọn và node Service dataplane. Direct Pod IP không kiểm thử VIP translation.

### Bài 13 — C tốt nhưng D lỗi

Client Pod gọi literal ClusterIP:80 trả 200, nhưng FQDN checkout-svc.shop.svc.cluster.local không resolve. Có phải Pod unready?

**Gợi ý:** chưa. VIP đã phục vụ; ưu tiên **DNS/search domains/dnsPolicy/CoreDNS/NodeLocal DNSCache**, kiểm tra actual query và network tới resolver.

### Bài 14 — NetworkPolicy ingress/egress

Một Pod nguồn bị egress-isolated và Pod đích bị ingress-isolated. Chỉ allow ingress ở đích thì flow có chắc được không?

**Gợi ý:** không. Khi cả hai chiều bị isolation, **egress ở nguồn và ingress ở đích** đều cần được một rule allow phù hợp; chính sách Kubernetes chuẩn cộng dồn các allow rules.

### Bài 15 — Cùng label nhưng khác namespace

Policy ở namespace shop có from podSelector role=frontend (không có namespaceSelector). Pod role=frontend trong namespace reports có được allow tự động?

**Gợi ý:** không. podSelector đơn thuần trong peer của policy namespace shop thường chỉ chọn Pods cùng namespace; muốn cross-namespace phải dùng namespaceSelector đúng thiết kế.

### Bài 16 — Same-node/cross-node

Client trên Node B gọi PodIP backend Node B được; client cùng labels trên Node A không được. Gợi ý hướng đo?

**Gợi ý:** cross-node CNI routing, overlay/VTEP, underlay firewall/MTU, source route và flow logs hai nodes. Readiness của Pod đích trên Node B không bảo đảm Node A route tới được.

### Bài 17 — eBPF Service không có kube-proxy

Một cluster không có kube-proxy DaemonSet nhưng Service ClusterIP hoạt động. Điều này có mâu thuẫn không?

**Gợi ý:** không. Cụm có thể dùng **kube-proxy replacement/eBPF** hoặc dataplane managed. Cần xác định implementation thật trước khi đọc iptables/IPVS hoặc kết luận component thiếu.

### Bài 18 — Local traffic policy

Service có internalTrafficPolicy Local, client ở Node A không có local ready endpoint, còn Pod backend ở Node B. Direct PodIP Node B hoạt động nhưng VIP lỗi. Vì sao?

**Gợi ý:** Service policy có thể cố ý chỉ forward tới local endpoints. Không nhất thiết là CNI loss; xem placement và intended policy.

### Bài 19 — Headless Service

Service clusterIP: None, DNS trả hai Pod IP. Có phải control plane quên cấp VIP?

**Gợi ý:** không. **Headless Service** không dùng VIP ClusterIP thông thường; client sử dụng DNS-returned endpoints theo semantics cấu hình.

### Bài 20 — Ingress 503

Client trong Pod gọi Service VIP HTTP 200, client Internet qua Ingress nhận HTTP 503. Kiểm tra thành phần nào?

**Gợi ý:** Ingress/Gateway controller, backend service reference/port, HTTP Host/path, TLS SNI, proxy upstream/logs, auth/mesh; không mặc định kube-proxy hoặc Pod readiness là nguyên nhân.

### Bài 21 — HTTP/2 và gRPC

Gói TCP kết nối Service thành công, HTTP/2 response có status 200 nhưng gRPC trailer có grpc-status=14. RPC có thành công không?

**Gợi ý:** không. grpc-status=14 là UNAVAILABLE; kiểm tra method/deadline/backend logs và gRPC-level behavior, không đánh đồng với TCP success.

### Bài 22 — Đọc dữ liệu theo thời gian

Sau rollout 10:10 các Pod đều Ready, nhưng có bằng chứng ingress 503 lúc 10:07. Có được dùng snapshot 10:10 để khẳng định lúc 10:07 endpoint luôn ready?

**Gợi ý:** không. Cần Pod/EndpointSlice readiness timeline, terminating/serving states, rollout Events và dataplane convergence trong đúng thời gian lỗi.

### Bài 23 — Dual-stack

Service IPv4 ClusterIP thành công nhưng IPv6 VIP timeout, EndpointSlice IPv6 có địa chỉ. Có đủ cơ sở sửa readiness probe HTTP?

**Gợi ý:** chưa. Kiểm tra IPv6 source/destination route, CNI/NetworkPolicy family, Pod IPv6 listener, NDP/ICMPv6 PMTU và Service dataplane IPv6.

### Bài 24 — Viết kết luận có trách nhiệm

Bạn có: checkout Pods Ready=True, EndpointSlice ready=true đúng port, direct PodIP từ client Node A trả 200, ClusterIP từ Node A timeout, VIP từ Node B trả 200; chưa có packet capture node A hay agent logs. Viết kết luận.

**Gợi ý:** “Service có backend đủ điều kiện; direct PodIP hoạt động, còn VIP lỗi tập trung ở client Node A. Nghi node-specific Service dataplane, traffic policy, backend selection hoặc source policy. Chưa khẳng định kube-proxy/eBPF lỗi; cần ghép flow từ Node A qua VIP tới backend và đọc agent/counters trước khi can thiệp.”

## 54. Ghi nhớ

**Pod Running không đồng nghĩa Ready; Ready không đồng nghĩa Service path hoạt động.** Bắt đầu bằng **Pod conditions, readiness/liveness/startup probes và readiness gates**, sau đó kiểm tra **Service selector, targetPort và tất cả EndpointSlices** với các điều kiện **ready/serving/terminating**. Khi endpoint chưa đủ điều kiện, ưu tiên lý giải **readiness/control plane**; khi endpoint đã ready nhưng client vẫn timeout, tách **app local → PodIP → ClusterIP → Service DNS** từ cùng nguồn để tìm đúng ranh giới.

**Readiness probe có thể fail vì ứng dụng chưa sẵn sàng hoặc vì node→Pod network path có vấn đề.** Vì vậy phải đọc Events/log/packet thực trước khi quy app hoặc CNI. NetworkPolicy, cross-node CNI, kube-proxy/eBPF, trafficPolicy Local, headless DNS, ingress, TLS/HTTP/gRPC và IPv4/IPv6 có semantics riêng. Không restart Pod, xóa NetworkPolicy, ép Ready, flush conntrack hoặc sửa route theo phỏng đoán. Một kết luận tốt chỉ rõ **đã thấy gì, cơ chế trực tiếp, phép thử bác bỏ, còn thiếu bằng chứng nào**, rồi nghiệm thu bằng **request của client từng gặp lỗi** với policy và SLO đúng thiết kế.
