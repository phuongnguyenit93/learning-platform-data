# Thành phần điều khiển triển khai và thành phần xử lý lưu lượng

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học tìm hiểu cách đưa artifact, cấu hình và môi trường đích thành một phiên bản ứng dụng đang phục vụ người dùng; đồng thời lựa chọn chiến lược rollout, kiểm tra sức khỏe và xác minh sau phát hành. Để thực hiện quy trình đó, nền tảng triển khai thường có hai nhóm thành phần phối hợp: **thành phần điều khiển** quyết định trạng thái mong muốn và điều phối thay đổi, còn **thành phần xử lý lưu lượng** tiếp nhận và chuyển tiếp yêu cầu thực tế đến các phiên bản ứng dụng.

Hai nhóm này thường được gọi tương ứng là control plane và data plane. Hiểu rõ ranh giới và cách chúng phối hợp giúp đội ngũ biết thành phần nào chịu trách nhiệm tạo quyết định, thành phần nào thực thi quyết định, và cần kiểm tra ở đâu khi deployment đã báo thành công nhưng người dùng vẫn gặp lỗi.

Sau bài học này, người học có thể phân biệt control plane với data plane, nhận diện vai trò của deployment controller, scheduler, agent, service discovery, load balancer, gateway và proxy; mô tả luồng từ yêu cầu triển khai đến khi phiên bản mới nhận traffic; đồng thời chẩn đoán các lỗi thường gặp ở ranh giới giữa trạng thái triển khai và đường đi của lưu lượng.

## 1. Hai mặt phẳng với hai nhiệm vụ khác nhau

**Control plane (mặt phẳng điều khiển)** quản lý trạng thái, chính sách và quyết định của hệ thống. Nó tiếp nhận yêu cầu triển khai, lưu trạng thái mong muốn, lập lịch tài nguyên, điều phối rollout, cập nhật cấu hình định tuyến và đánh giá kết quả qua các tín hiệu quan sát.

**Data plane (mặt phẳng dữ liệu hoặc mặt phẳng xử lý lưu lượng)** nằm trên đường đi của traffic. Nó nhận kết nối hoặc request, áp dụng cấu hình đã được phân phối, rồi chuyển tiếp traffic đến endpoint phù hợp. Tùy nền tảng, data plane có thể thực hiện cân bằng tải, kết thúc TLS, định tuyến theo host hoặc path, giới hạn tốc độ, xác thực, retry hoặc ghi nhận số liệu.

| Góc nhìn | Control plane | Data plane |
|---|---|---|
| Câu hỏi chính | Hệ thống cần ở trạng thái nào và phải thay đổi ra sao? | Request hoặc packet hiện tại phải đi đâu và được xử lý thế nào? |
| Công việc | Nhận yêu cầu, lưu desired state, lập lịch, điều phối rollout, tạo và phân phối cấu hình | Nhận traffic, chọn endpoint, chuyển tiếp request, áp dụng policy runtime |
| Đầu vào | Manifest, release record, policy, trạng thái cluster, tín hiệu sức khỏe | Packet, connection, HTTP request, cấu hình định tuyến đã nhận |
| Đầu ra | Workload được yêu cầu, cấu hình routing, quyết định tiếp tục hoặc dừng rollout | Response, kết nối được chuyển tiếp, metric, log và trace |
| Nhịp hoạt động | Theo sự kiện, chu kỳ reconciliation hoặc thay đổi cấu hình | Liên tục trên từng kết nối, packet hoặc request |
| Ví dụ | Deployment controller, scheduler, gateway controller, service mesh control plane | Load balancer, ingress proxy, API gateway runtime, Envoy proxy, node forwarding |

Có thể hình dung control plane là nơi quyết định một phiên bản mới đã đủ điều kiện nhận 10% traffic hay chưa; data plane là nơi thực sự chuyển request đến phiên bản đó.

Hai mặt phẳng có quan hệ chặt chẽ nhưng không đồng nghĩa. Control plane có thể cập nhật policy mà không xử lý từng request. Data plane có thể tiếp tục chuyển tiếp traffic bằng cấu hình gần nhất đã nhận ngay cả khi control plane tạm thời không truy cập được. Hành vi khi mất kết nối phụ thuộc vào sản phẩm và chính sách được cấu hình.

**Lưu ý về thuật ngữ:** data plane trong bài này chỉ đường xử lý traffic của nền tảng. Nó không có nghĩa là cơ sở dữ liệu nghiệp vụ của ứng dụng. Một ứng dụng có thể có database riêng, trong khi data plane của gateway hoặc service mesh vẫn là các proxy chuyển tiếp request.

## 2. Những thành phần thường thuộc control plane

Control plane có thể gồm nhiều dịch vụ hoặc controller riêng biệt. Không phải nền tảng nào cũng có đầy đủ mọi thành phần dưới đây; tên gọi và ranh giới phụ thuộc vào kiến trúc.

| Thành phần | Trách nhiệm | Ví dụ công việc |
|---|---|---|
| Deployment API hoặc giao diện quản lý | Tiếp nhận yêu cầu triển khai và kiểm tra quyền | Nhận manifest, release request hoặc lệnh promote |
| Nơi lưu desired state | Lưu phiên bản và cấu hình mà hệ thống cần đạt tới | Lưu replica count, image digest, policy hoặc routing revision |
| Release orchestrator | Điều phối các giai đoạn của một bản phát hành | Chạy pre-check, canary, approval gate và post-check |
| Deployment controller | So sánh trạng thái thực tế với trạng thái mong muốn rồi tạo hành động điều chỉnh | Tạo ReplicaSet mới, thay đổi số instance hoặc dừng rollout |
| Scheduler hoặc placement engine | Chọn node, vùng hoặc nhóm tài nguyên để chạy workload | Đặt Pod lên node còn đủ CPU và memory |
| Node agent hoặc runtime agent | Nhận lệnh ở node và thực hiện công việc cục bộ | Kéo image, khởi chạy container, báo trạng thái |
| Service discovery/controller | Theo dõi endpoint có thể phục vụ và tạo danh sách endpoint | Cập nhật EndpointSlice khi Pod sẵn sàng hoặc ngừng hoạt động |
| Traffic/gateway controller | Chuyển policy định tuyến thành cấu hình cho load balancer hoặc proxy | Cập nhật host, path, backend, TLS và tỷ lệ traffic |
| Policy và approval service | Kiểm soát điều kiện được phép phát hành | Xác minh chữ ký artifact, change approval hoặc giới hạn môi trường |

Deployment controller thường làm việc theo mô hình reconciliation loop. Nó đọc trạng thái mong muốn, quan sát trạng thái thực tế, tính toán phần chênh lệch rồi thực hiện hành động để đưa hệ thống về gần trạng thái mong muốn. Controller có thể chạy lại nhiều lần; do đó các thao tác cần có tính idempotent hoặc có cơ chế theo dõi tiến độ để tránh tạo tác động lặp ngoài ý muốn.

Release orchestrator và deployment controller có thể là hai thành phần riêng. Orchestrator quản lý quy trình phát hành ở mức cao, ví dụ quyết định khi nào chuyển từ staging sang canary hoặc khi nào cần approval. Controller tập trung duy trì một loại tài nguyên hoặc trạng thái cụ thể. Trong một nền tảng nhỏ, các trách nhiệm này có thể nằm trong cùng một dịch vụ.

Node agent là cầu nối giữa quyết định ở cấp cluster và thao tác trên máy chạy workload. Agent thực hiện lệnh kéo image, tạo container hoặc báo trạng thái readiness. Nó không nhất thiết là một phần của traffic data plane: việc khởi chạy ứng dụng và việc chuyển request đến ứng dụng là hai nhiệm vụ khác nhau.

## 3. Những thành phần thường thuộc data plane

Data plane gồm các thành phần nằm trên đường đi của traffic hoặc trực tiếp xử lý traffic. Chúng thường được tối ưu cho khả năng xử lý liên tục, độ trễ thấp và thông lượng cao.

| Thành phần | Vai trò xử lý traffic | Cấu hình thường nhận từ đâu |
|---|---|---|
| External load balancer | Nhận kết nối từ bên ngoài và phân phối đến các đích phía sau | Cloud controller, API quản trị hoặc cấu hình hạ tầng |
| Ingress hoặc gateway proxy | Định tuyến HTTP/TCP theo host, path, header hoặc listener | Gateway/Ingress controller |
| Service proxy hoặc node forwarding | Chuyển traffic đến một endpoint của service trong mạng nội bộ | Service discovery, controller hoặc cơ chế mạng của nền tảng |
| Service mesh proxy | Chuyển request giữa các service và áp dụng policy giao tiếp | Service mesh control plane |
| Application server | Xử lý logic nghiệp vụ sau khi nhận request | Cấu hình runtime của ứng dụng |
| DNS resolver và hệ thống phân giải tên | Giúp client tìm địa chỉ đích theo tên dịch vụ | DNS control system hoặc nhà cung cấp DNS |

Một số sản phẩm có cả giao diện quản trị và tiến trình xử lý traffic. Ví dụ, API gateway có thể có control API để khai báo route, trong khi gateway proxy thực hiện định tuyến request. Tương tự, cloud load balancer controller có thể tạo hoặc cập nhật load balancer, còn load balancer do nhà cung cấp vận hành mới trực tiếp chuyển tiếp kết nối.

Không phải mọi request đều đi qua tất cả lớp. Một request nội bộ có thể đi trực tiếp qua service proxy; một request bên ngoài có thể đi qua external load balancer, gateway rồi đến service. Kiến trúc cần xác định đường đi thực tế để biết nơi nào có thể áp dụng TLS, xác thực, rate limit, retry và quan sát.

## 4. Control plane cung cấp cấu hình, data plane thực thi cấu hình

Quá trình phối hợp thường diễn ra theo chuỗi sau:

1. Người vận hành hoặc pipeline gửi yêu cầu triển khai với artifact, cấu hình, môi trường và chiến lược rollout đã xác định.
2. Control plane xác thực yêu cầu, lưu desired state và tạo release/deployment record.
3. Deployment controller tạo hoặc cập nhật workload; scheduler chọn nơi chạy; node agent kéo artifact và khởi chạy ứng dụng.
4. Ứng dụng khởi động và thực hiện readiness check. Chỉ instance đáp ứng điều kiện mới được công bố như endpoint sẵn sàng.
5. Service discovery và traffic controller cập nhật danh sách backend hoặc policy định tuyến.
6. Gateway, load balancer hoặc proxy nhận cấu hình mới và bắt đầu chuyển traffic theo chiến lược đã chọn.
7. Hệ thống quan sát thu thập health check, error rate, latency và các tín hiệu nghiệp vụ.
8. Control plane dùng kết quả để tiếp tục rollout, giữ nguyên tỷ lệ traffic, dừng hoặc kích hoạt phục hồi.

~~~mermaid
flowchart TD
    A["Pipeline hoặc người vận hành"] --> B["Control plane: nhận release request"]
    B --> C["Desired state và release record"]
    C --> D["Deployment controller"]
    D --> E["Scheduler và node agent"]
    E --> F["Instance mới khởi chạy"]
    F --> G["Readiness check"]
    G -->|Đạt| H["Service discovery cập nhật endpoint"]
    G -->|Không đạt| I["Báo trạng thái lỗi"]
    H --> J["Traffic controller tạo routing config"]
    J --> K["Data plane: gateway, load balancer, proxy"]
    K --> L["Request đến phiên bản mới"]
    L --> M["Metrics, logs, traces"]
    M --> N["Control plane đánh giá rollout"]
    N -->|Đạt| O["Tiếp tục hoặc hoàn tất rollout"]
    N -->|Không đạt| P["Dừng, giảm traffic hoặc phục hồi"]
    I --> N
~~~

Điểm quan trọng là **workload sẵn sàng** và **traffic đã được chuyển đến workload** là hai trạng thái khác nhau. Pod có thể Ready nhưng chưa xuất hiện trong backend của load balancer. Ngược lại, một proxy có thể giữ endpoint cũ trong một khoảng thời gian ngắn sau khi instance cũ đã bắt đầu dừng. Quy trình triển khai phải xác minh cả hai phía.

## 5. Ví dụ với Kubernetes

Kubernetes minh họa khá rõ sự phân tách giữa thành phần điều khiển và thành phần thực thi. Một Deployment mô tả trạng thái mong muốn của ứng dụng; Deployment controller và ReplicaSet controller tạo workload; scheduler chọn node; kubelet trên node yêu cầu container runtime chạy container. Service và cơ chế mạng cung cấp đường truy cập ổn định đến các Pod phù hợp.

Ví dụ rút gọn dưới đây khai báo ba bản sao của checkout API và một Service chọn Pod theo label:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example/checkout-api:2.4.1
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Trong ví dụ này:

- **Deployment API** tiếp nhận manifest và lưu trạng thái mong muốn.
- **Deployment controller** tạo ReplicaSet mới để đạt số replica yêu cầu.
- **Scheduler** chọn node cho Pod chưa được gán node.
- **Kubelet và container runtime** trên node kéo image và chạy container.
- **Readiness probe** giúp xác định container có đủ điều kiện nhận traffic hay chưa.
- **EndpointSlice controller** cập nhật danh sách endpoint của Service dựa trên Pod và trạng thái sẵn sàng.
- **Service data path** chuyển traffic đến một endpoint phù hợp. Tùy cấu hình cluster, việc chuyển tiếp có thể do kube-proxy với iptables/IPVS hoặc một triển khai mạng khác dựa trên eBPF thực hiện.
- **Ingress hoặc Gateway controller** có thể cấu hình load balancer/proxy để nhận traffic từ bên ngoài và chuyển vào Service.

Kubernetes control plane thường gồm API server, etcd, scheduler và các controller manager. Kubelet là agent ở node; nó thực thi trạng thái workload được giao và báo trạng thái về control plane. Kube-proxy là một cách triển khai service networking phổ biến, nhưng cluster có thể dùng giải pháp mạng thay thế. Vì vậy, không nên giả định mọi cluster đều có cùng tiến trình hoặc cùng đường đi traffic.

Trong một hệ thống sử dụng Gateway API, Gateway controller quan sát các tài nguyên Gateway và HTTPRoute rồi cấu hình data plane tương ứng. Gateway proxy thực sự nhận request và áp dụng route. Controller có thể báo trạng thái cấu hình đã được chấp nhận, nhưng vẫn cần kiểm tra proxy đã nhận cấu hình và backend thực sự hoạt động.

## 6. Điều phối traffic trong các chiến lược rollout

Control plane quyết định cách traffic được chuyển giữa các phiên bản. Data plane thực hiện quyết định đó trên các request thực tế.

| Chiến lược | Việc control plane điều phối | Việc data plane thực hiện | Điểm cần xác minh |
|---|---|---|---|
| Rolling deployment | Thay instance theo từng nhóm, giới hạn số instance mới/cũ cùng lúc | Phân phối request đến các endpoint đang được công bố | Endpoint cũ được rút khỏi traffic đúng lúc; endpoint mới chỉ nhận traffic khi Ready |
| Blue-green | Chuẩn bị môi trường mới và quyết định thời điểm đổi đích | Chuyển traffic từ blue sang green hoặc ngược lại | Route, session, dữ liệu và kết nối dài hạn tương thích sau khi đổi |
| Canary | Đặt tỷ lệ traffic nhỏ cho phiên bản mới, tăng dần khi đạt ngưỡng | Chọn backend theo tỷ lệ hoặc rule định tuyến | Tỷ lệ thực tế gần với tỷ lệ mong muốn; metric được phân tách theo phiên bản |
| Feature flag | Quyết định nhóm người dùng được bật chức năng | Ứng dụng hoặc gateway áp dụng điều kiện flag nếu được thiết kế ở lớp đó | Flag không bị nhầm với việc chuyển phiên bản; trạng thái flag có thể truy vết |

Với canary, control plane có thể yêu cầu 5% traffic đến phiên bản mới. Traffic controller phân phối cấu hình này đến gateway hoặc proxy. Proxy sau đó chọn backend cho từng request. Sau một cửa sổ quan sát, hệ thống phân tích error rate, latency và các chỉ số nghiệp vụ; nếu đạt ngưỡng, control plane nâng tỷ lệ lên 20%, 50% rồi 100%. Nếu không đạt, nó dừng tăng traffic và có thể chuyển tỷ lệ về 0%.

Tỷ lệ được khai báo không nhất thiết bằng chính xác tỷ lệ request quan sát được trong mọi khoảng thời gian. Kết nối dài hạn, session affinity, số lượng request thấp hoặc thuật toán phân phối có thể làm tỷ lệ thực tế dao động. Khi kiểm tra canary, nên dùng đủ thời gian và lượng traffic có ý nghĩa thống kê, đồng thời phân tích theo phiên bản backend.

## 7. Readiness, health check và trạng thái endpoint

Một deployment controller cần biết workload đã khởi chạy hay chưa; traffic controller cần biết endpoint nào được phép nhận request. Hai nhu cầu này liên quan nhưng không giống nhau.

- **Startup check** xác nhận ứng dụng đã hoàn tất giai đoạn khởi động. Nó hữu ích khi ứng dụng cần thời gian nạp dữ liệu hoặc khởi tạo cache.
- **Liveness check** phát hiện tiến trình bị kẹt hoặc không thể tiếp tục hoạt động và có thể kích hoạt restart.
- **Readiness check** xác định instance có thể nhận traffic hay chưa. Instance chưa Ready thường không nên được đưa vào endpoint phục vụ.
- **Smoke test** kiểm tra một số luồng chức năng quan trọng sau triển khai, thường ở mức service hoặc từ góc nhìn client.
- **Synthetic monitoring** mô phỏng hành vi người dùng theo chu kỳ để phát hiện lỗi ngoài luồng health check nội bộ.

Readiness không chứng minh mọi nghiệp vụ đều đúng. Endpoint có thể trả lời /ready thành công nhưng một thao tác thanh toán vẫn lỗi vì dịch vụ phụ thuộc bị gián đoạn. Vì vậy, cần kết hợp kiểm tra cấp instance với kiểm tra luồng nghiệp vụ và số liệu thực tế.

Khi một instance ngừng phục vụ, control plane hoặc service discovery cần cập nhật trạng thái endpoint; data plane cần ngừng gửi request mới đến instance đó. Với request đang chạy, kết nối dài hạn hoặc quá trình drain, cần có chính sách graceful shutdown để tránh cắt ngang giao dịch.

## 8. Ranh giới cấu hình và thời điểm hội tụ

Control plane có thể lưu trạng thái mong muốn trước khi mọi thành phần data plane nhận được cấu hình mới. Việc phân phối cấu hình thường là bất đồng bộ. Trong một khoảng thời gian ngắn, các proxy khác nhau có thể đang chạy các revision khác nhau.

Điều này tạo ra trạng thái eventual consistency: các thành phần sẽ hội tụ về cấu hình mong muốn nếu quá trình phân phối thành công và không có thay đổi cạnh tranh. Hệ thống cần theo dõi revision đã phát hành, revision từng proxy đã nhận và trạng thái áp dụng cấu hình.

Ví dụ, traffic controller cập nhật route để đưa 10% request đến backend v2. Một gateway đã nhận cấu hình mới nhưng gateway khác vẫn giữ revision cũ. Lưu lượng đi qua hai gateway có thể cho kết quả khác nhau trong một khoảng thời gian. Nếu control plane đánh dấu rollout hoàn tất ngay khi ghi xong cấu hình, đội vận hành có thể bỏ qua giai đoạn data plane chưa hội tụ.

Các biện pháp hữu ích gồm:

1. Gắn revision hoặc version vào cấu hình định tuyến.
2. Ghi nhận thời điểm control plane phát hành cấu hình và thời điểm từng proxy xác nhận đã áp dụng.
3. Chỉ hoàn tất bước rollout khi các điều kiện hội tụ cần thiết đạt yêu cầu.
4. Dùng cơ chế cập nhật nguyên tử hoặc chuyển traffic có kiểm soát nếu nền tảng hỗ trợ.
5. Có timeout và cảnh báo khi một proxy không nhận hoặc không áp dụng được cấu hình.
6. Giữ khả năng quay về revision trước hoặc áp dụng cấu hình an toàn khi có lỗi.

Không phải hệ thống nào cũng bảo đảm mọi proxy đổi cấu hình cùng một thời điểm. Tiêu chí hoàn tất cần phù hợp với mô hình nhất quán và mức độ rủi ro của dịch vụ.

## 9. Những lỗi thường gặp ở ranh giới control plane và data plane

| Triệu chứng | Nguyên nhân có thể | Nơi nên kiểm tra |
|---|---|---|
| Deployment báo thành công nhưng người dùng vẫn thấy phiên bản cũ | Route chưa đổi, cache DNS, gateway chưa nhận cấu hình hoặc traffic vẫn đến backend cũ | Release record, route revision, proxy config, DNS và backend thực tế |
| Pod Ready nhưng request trả 503 | Service không có endpoint, selector sai, gateway không kết nối được backend hoặc policy chặn traffic | Pod labels, EndpointSlice, Service, gateway cluster và network policy |
| Pod mới chạy nhưng không nhận traffic | Readiness chưa đạt, endpoint chưa được công bố hoặc weight của canary bằng 0 | Probe, endpoint status, routing weight |
| Canary được đặt 5% nhưng metric cho thấy 0% hoặc gần 100% | Proxy chưa nhận cấu hình, sticky session, lượng request thấp hoặc phân phối theo connection | Config revision, request count theo version, session affinity |
| Một số request đi đến instance đã dừng | Endpoint bị rút chậm, connection pooling hoặc connection drain chưa hoàn tất | Endpoint update, graceful shutdown, proxy connection state |
| Control plane không truy cập được nhưng traffic vẫn chạy | Data plane tiếp tục dùng cấu hình gần nhất | Control-plane health, config age, proxy status và chính sách failover |
| Các gateway xử lý route khác nhau | Cấu hình chưa hội tụ hoặc có revision không đồng nhất | Config version trên từng gateway và trạng thái ACK/NACK |
| Rollout bị treo dù instance đều khỏe | Controller không nhận được trạng thái, approval gate chưa đạt hoặc điều kiện hoàn tất quá chặt | Controller events, pipeline gate, rollout status và telemetry |

Khi điều tra, cần xác định lỗi nằm ở đâu trong chuỗi: yêu cầu chưa được control plane chấp nhận, workload chưa chạy, endpoint chưa được công bố, cấu hình traffic chưa được phân phối, hay data plane đã chuyển request nhưng ứng dụng xử lý lỗi. Việc phân tầng này giúp tránh thay đổi nhầm thành phần và làm sự cố lan rộng.

## 10. Quan sát hai mặt phẳng bằng các tín hiệu riêng

Để biết deployment thực sự hoàn tất, cần quan sát cả control plane lẫn data plane.

| Nhóm tín hiệu | Control plane | Data plane |
|---|---|---|
| Trạng thái | Desired replicas, available replicas, rollout phase, controller queue | Số backend đang hoạt động, proxy config revision, connection state |
| Lỗi | Reconciliation error, scheduling failure, API error, approval timeout | HTTP 5xx, upstream reset, connection timeout, TLS error |
| Độ trễ | Thời gian reconcile, thời gian chờ scheduler, thời gian phân phối config | Request latency, upstream latency, handshake latency |
| Khả năng mở rộng | Số event chờ xử lý, controller throughput, API saturation | Request rate, connection count, CPU/memory của proxy |
| Bằng chứng | Release ID, deployment event, desired-state revision | Request ID, route/backend, response code, proxy revision |

Log và trace nên mang thông tin tương quan như release ID, deployment ID, phiên bản ứng dụng và config revision. Khi một request thất bại, đội ngũ có thể lần từ trace đến gateway, backend, phiên bản ứng dụng và lần triển khai liên quan.

Một số câu hỏi nên có câu trả lời tự động trong dashboard:

- Control plane đang yêu cầu phiên bản và số replica nào?
- Có bao nhiêu instance thực sự sẵn sàng?
- Có bao nhiêu endpoint đang được công bố cho service?
- Các proxy đã nhận cùng routing revision chưa?
- Traffic đang được phân phối theo tỷ lệ nào ở từng phiên bản?
- Error rate và latency của phiên bản mới có khác baseline không?
- Có controller, scheduler hoặc gateway nào đang báo lỗi?

Không nên chỉ dùng một trạng thái tổng hợp như “deployment green”. Trạng thái tổng hợp cần được tạo từ các điều kiện có thể kiểm chứng ở từng lớp.

## 11. Bảo mật và độ tin cậy giữa hai mặt phẳng

Control plane thường có quyền thay đổi workload, cấu hình và traffic nên là mục tiêu có giá trị cao. Data plane tiếp xúc trực tiếp với traffic nên cần được bảo vệ trước request độc hại, quá tải và cấu hình sai.

Các nguyên tắc nên áp dụng:

- **Phân quyền control API:** chỉ pipeline hoặc người có quyền phù hợp mới được tạo release, thay đổi replica, sửa route hoặc promote phiên bản.
- **Xác thực thành phần:** agent và proxy cần xác minh danh tính khi kết nối với control service; không dùng thông tin xác thực dùng chung không giới hạn.
- **Bảo vệ cấu hình:** cấu hình cần có phiên bản, kiểm tra hợp lệ và lưu lịch sử thay đổi. Secret được tham chiếu từ hệ thống quản lý bí mật, không ghi trực tiếp vào manifest hoặc log.
- **Bảo vệ kênh phân phối:** dùng TLS và cơ chế xác thực phù hợp khi control plane gửi cấu hình đến agent hoặc proxy.
- **Kiểm tra policy:** giới hạn host, backend, port, quyền truy cập và phạm vi traffic mà một release có thể thay đổi.
- **Giới hạn ảnh hưởng:** rollout theo từng nhóm, canary hoặc giới hạn tỷ lệ giúp giảm blast radius khi cấu hình hoặc phiên bản mới có lỗi.
- **Duy trì cấu hình an toàn:** xác định data plane sẽ tiếp tục dùng cấu hình gần nhất, từ chối cấu hình mới hay chuyển sang chế độ fail-safe khi mất kết nối control plane.

Việc chọn fail-open hay fail-closed phụ thuộc vào chức năng. Với một policy bảo mật, tiếp tục cho phép traffic khi không thể xác minh có thể nguy hiểm. Với một dịch vụ cần duy trì kết nối, từ chối toàn bộ traffic khi control plane mất kết nối có thể gây gián đoạn không cần thiết. Quyết định phải dựa trên rủi ro và yêu cầu của dịch vụ.

## 12. Ví dụ: phát hành canary cho checkout API

Một nhóm chuẩn bị phát hành checkout API phiên bản 2.4.1. Phiên bản hiện tại 2.4.0 đang phục vụ toàn bộ traffic production.

**Giai đoạn chuẩn bị:** Pipeline kiểm tra artifact digest, cấu hình production, schema tương thích và quyền triển khai. Control plane tạo release record với deployment ID, phiên bản và routing policy dự kiến.

**Giai đoạn tạo workload:** Deployment controller yêu cầu thêm các instance 2.4.1. Scheduler chọn node; node agent kéo image và khởi chạy container. Readiness check xác nhận instance mới có thể nhận request. Service discovery cập nhật endpoint tương ứng.

**Giai đoạn canary:** Traffic controller gửi routing revision mới đến gateway/proxy: 95% request đến 2.4.0 và 5% đến 2.4.1. Data plane thực hiện phân phối request. Dashboard tách metric theo backend version và ghi nhận config revision đang chạy.

**Giai đoạn đánh giá:** Sau cửa sổ quan sát, control plane kiểm tra error rate, latency p95, tỷ lệ thanh toán thành công và lỗi từ dịch vụ phụ thuộc. Nếu đạt ngưỡng, nó tăng tỷ lệ canary lên 20%, 50% rồi 100%. Mỗi lần thay đổi đều cần xác nhận proxy đã nhận cấu hình và traffic thực tế phù hợp.

**Giai đoạn phục hồi nếu có lỗi:** Nếu tỷ lệ thanh toán thất bại tăng, control plane dừng rollout và yêu cầu route đưa traffic về 2.4.0. Data plane áp dụng routing revision mới; hệ thống xác minh request mới không còn đến 2.4.1, các kết nối đang mở được drain phù hợp và metric trở về mức chấp nhận được. Sau đó nhóm truy vết deployment ID, route revision và log để tìm nguyên nhân.

Trong ví dụ này, việc tạo Pod thành công mới chỉ xác nhận một phần công việc. Bản phát hành chỉ được coi là hoàn tất khi workload sẵn sàng, endpoint được cập nhật, proxy nhận đúng cấu hình, traffic thực tế được phân phối như dự kiến và các chỉ số sau phát hành đạt yêu cầu.

## 13. Nguyên tắc thiết kế và kiểm tra

Một kiến trúc triển khai dễ vận hành cần giữ rõ trách nhiệm giữa nơi quyết định và nơi thực thi:

1. Lưu desired state và release record có định danh rõ ràng.
2. Thiết kế controller theo mô hình reconciliation; xử lý retry và thao tác lặp an toàn.
3. Tách việc khởi chạy workload khỏi việc đưa endpoint vào traffic.
4. Dùng readiness và service discovery để công bố endpoint có thể phục vụ.
5. Phân phối routing policy có revision và theo dõi trạng thái áp dụng ở data plane.
6. Chỉ tăng traffic sau khi workload, endpoint và proxy đều đạt điều kiện cần thiết.
7. Quan sát riêng trạng thái controller, endpoint, proxy và kết quả nghiệp vụ.
8. Chuẩn bị cách dừng rollout, rút endpoint, drain connection và chuyển traffic về phiên bản ổn định.
9. Phân quyền và bảo vệ control API, agent, proxy cũng như kênh phân phối cấu hình.
10. Kiểm thử tình huống mất control plane, proxy nhận cấu hình chậm và backend không còn khỏe.

### Checklist trước khi hoàn tất deployment

- [ ] Release request chỉ rõ artifact, cấu hình, môi trường và chiến lược rollout.
- [ ] Control plane đã chấp nhận và lưu desired state.
- [ ] Controller và scheduler đã hoàn tất các bước tạo workload.
- [ ] Instance mới đạt readiness theo tiêu chí dịch vụ.
- [ ] Service discovery đã công bố đúng endpoint.
- [ ] Gateway, load balancer hoặc proxy đã nhận routing revision mong muốn.
- [ ] Traffic thực tế đến đúng backend và đúng tỷ lệ rollout.
- [ ] Error rate, latency và chỉ số nghiệp vụ đạt ngưỡng.
- [ ] Có thể dừng rollout và phục hồi traffic nếu phát hiện bất thường.
- [ ] Release ID, deployment event và config revision được lưu để truy vết.

## 14. Kết luận

Control plane quản lý trạng thái mong muốn và điều phối thay đổi; data plane thực thi cấu hình trên đường đi của traffic. Deployment controller có thể tạo workload, scheduler chọn nơi chạy, node agent khởi chạy ứng dụng, service discovery công bố endpoint và traffic controller cập nhật policy cho gateway hoặc proxy. Các thành phần xử lý lưu lượng sau đó nhận request và chuyển tiếp đến backend theo cấu hình đã áp dụng.

Một quy trình triển khai chỉ đáng tin cậy khi cả hai mặt phẳng phối hợp đúng. Ứng dụng cần chạy và sẵn sàng; endpoint cần được công bố; cấu hình traffic cần hội tụ; request thực tế cần đến đúng phiên bản; và hệ thống cần quan sát được kết quả để tiếp tục rollout hoặc phục hồi. Khi theo dõi được từng bước cùng release ID và revision tương ứng, đội ngũ có thể xác định chính xác nơi xảy ra lỗi và kiểm soát quá trình phát hành an toàn hơn.
