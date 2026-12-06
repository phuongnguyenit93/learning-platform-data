# DaemonSet, Deployment và sidecar: phạm vi trách nhiệm

OpenTelemetry Collector có thể triển khai theo nhiều hình thức trên Kubernetes. Ba mô hình thường gặp là **DaemonSet**, **Deployment gateway** và **sidecar**. Chúng khác nhau ở phạm vi thu thập, vị trí nhận telemetry, cách mở rộng, mức độ cô lập và chi phí vận hành.

Không có một mô hình duy nhất phù hợp cho mọi signal. DaemonSet phù hợp với telemetry gắn với node và việc nhận dữ liệu gần ứng dụng; Deployment phù hợp với gateway tập trung để xử lý, định tuyến và export; sidecar phù hợp khi mỗi workload cần một Collector riêng trong cùng Pod. Hệ thống thực tế thường kết hợp các mô hình này.

## 1. Collector agent và Collector gateway

Trước khi chọn Kubernetes workload, cần phân biệt hai vai trò triển khai:

- **Agent:** Collector chạy gần nơi phát telemetry, thường nhận dữ liệu từ ứng dụng hoặc node cục bộ.
- **Gateway:** Collector chạy như dịch vụ tập trung, nhận telemetry từ nhiều agent hoặc ứng dụng rồi xử lý và gửi đến backend.

~~~mermaid
flowchart TD
    subgraph N1["Node A"]
      A1["orders Pod"] --> AG1["Collector DaemonSet"]
      A2["payments Pod"] --> AG1
    end
    subgraph N2["Node B"]
      B1["inventory Pod"] --> AG2["Collector DaemonSet"]
    end
    AG1 --> GW["Collector Gateway Deployment"]
    AG2 --> GW
    GW --> B["Observability backends"]
~~~

Agent và gateway là vai trò logic. Agent thường được triển khai bằng DaemonSet hoặc sidecar; gateway thường được triển khai bằng Deployment. Không nên đồng nhất agent với một loại Kubernetes object cụ thể.

## 2. DaemonSet: một Collector trên mỗi node

DaemonSet đảm bảo một Pod được lập lịch trên mỗi node phù hợp với selector, affinity, toleration và các ràng buộc khác. Khi thêm node, Kubernetes tạo Pod DaemonSet trên node đó; khi node bị loại bỏ, Pod tương ứng cũng được thu hồi.

Mô hình này phù hợp cho Collector cần quan sát tài nguyên hoặc log ở phạm vi node:

- Đọc container logs từ filesystem của node.
- Thu thập host metrics như CPU, memory, filesystem và network.
- Thu thập thông tin runtime/container ở phạm vi node.
- Nhận OTLP từ ứng dụng trên cùng node qua endpoint nội bộ.
- Gắn metadata node và Kubernetes workload vào telemetry.

~~~mermaid
flowchart TD
    subgraph NODE["Kubernetes node"]
      APP1["Application Pod A"]
      APP2["Application Pod B"]
      LOGS["Container log files"]
      HOST["Host metrics"]
      OTEL["Collector DaemonSet Pod"]
      APP1 -->|"OTLP"| OTEL
      APP2 -->|"OTLP"| OTEL
      LOGS --> OTEL
      HOST --> OTEL
    end
    OTEL --> GW["Gateway hoặc backend"]
~~~

DaemonSet giảm số endpoint mà ứng dụng cần biết nếu ứng dụng gửi telemetry đến Collector cục bộ. Nó cũng cho phép thu thập log và host metrics mà một sidecar trong từng ứng dụng không thể quan sát đầy đủ.

### 2.1. Ưu điểm của DaemonSet

- Số Collector tăng theo số node thay vì số application Pod.
- Có thể truy cập log files và thông tin host theo quyền được cấp.
- Thu thập host metrics tại đúng node.
- Ứng dụng trên cùng node có thể dùng một agent chung.
- Khi workload được reschedule sang node khác, nó dùng agent của node mới.

### 2.2. Giới hạn của DaemonSet

- Agent trên một node có thể nhận tải lớn nếu node có nhiều Pod.
- Pod cần quyền và volume mount để đọc log hoặc quan sát host; quyền rộng làm tăng phạm vi ảnh hưởng nếu Pod bị xâm nhập.
- Không phải mọi node đều có cùng cấu hình runtime hoặc đường dẫn log.
- Nếu ứng dụng gửi đến địa chỉ node thay vì endpoint ổn định, cần quản lý discovery và port.
- DaemonSet không tự tạo một gateway HA; mỗi Pod chỉ xử lý phần tải được gửi đến nó.

Không cấp quyền privileged, hostPath hoặc hostNetwork nếu chức năng không cần đến. Nếu cần đọc container logs, chỉ mount các thư mục cần thiết ở chế độ read-only và giới hạn quyền của service account.

## 3. Ví dụ DaemonSet cho Collector agent

Manifest dưới đây minh họa workload DaemonSet cơ bản. ConfigMap và image phải được thay bằng cấu hình, distribution và phiên bản Collector thực tế.

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: otel-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: otel-agent
  template:
    metadata:
      labels:
        app: otel-agent
    spec:
      serviceAccountName: otel-agent
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<version>
          args:
            - --config=/conf/collector.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
              hostPort: 4317
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
            - name: container-logs
              mountPath: /var/log
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-agent-config
        - name: container-logs
          hostPath:
            path: /var/log
            type: Directory
~~~

Các điểm cần cân nhắc:

- Ví dụ dùng hostPort để minh họa endpoint trên node; triển khai thực tế có thể chọn Service, hostNetwork hoặc cơ chế discovery khác.
- Nếu mọi node cần nhận OTLP, phải đảm bảo ứng dụng định tuyến đến đúng node đang chạy.
- hostPort có thể xung đột nếu có nhiều workload cùng dùng cổng; chỉ một Pod DaemonSet trên mỗi node thường tránh xung đột giữa các replica cùng DaemonSet, nhưng cần xét các agent khác.
- Đường dẫn container logs khác nhau theo runtime và cấu hình node.
- Dùng image tag cụ thể hoặc digest đã kiểm thử; tránh tag latest.
- Bật TLS/authentication nếu endpoint có thể được truy cập từ workload không tin cậy.

## 4. Deployment: Collector gateway tập trung

Deployment quản lý một hoặc nhiều replica Pod theo desired state. Khi dùng với Service, nó tạo một endpoint ổn định để agent và ứng dụng gửi telemetry đến gateway.

Gateway thường đảm nhiệm:

- Nhận OTLP từ nhiều node hoặc service.
- Chuẩn hóa Resource và attributes.
- Redaction, filtering và routing.
- Tail sampling khi cần quyết định theo toàn bộ trace.
- Batching và retry đến backend.
- Fan-out đến nhiều exporter.
- Quản lý credentials và kết nối backend tập trung.

~~~mermaid
flowchart LR
    A["Node agent A"] --> S["Gateway Service"]
    B["Node agent B"] --> S
    C["Application Pod"] --> S
    S --> G1["Gateway replica 1"]
    S --> G2["Gateway replica 2"]
    G1 --> E["Backend exporters"]
    G2 --> E
~~~

Deployment giúp mở rộng gateway theo lưu lượng. Tuy nhiên, tăng replica không tự bảo đảm mọi loại xử lý có trạng thái đều đúng. Các processor cần gom dữ liệu theo trace hoặc giữ state phải được thiết kế cùng cơ chế routing và affinity.

### 4.1. Ưu điểm của gateway

- Cấu hình exporter và credentials tập trung.
- Dễ thay backend mà không cập nhật từng ứng dụng.
- Có thể tách policy theo signal hoặc destination.
- Có thể scale độc lập với ứng dụng.
- Giảm số ứng dụng cần kết nối trực tiếp tới backend.
- Dễ theo dõi sức khỏe export và queue ở một tầng chuyên trách.

### 4.2. Giới hạn của gateway

- Là tầng mạng bổ sung, có thể tăng latency.
- Có thể trở thành điểm nghẽn nếu CPU, memory hoặc queue không đủ.
- Mất kết nối đến gateway có thể ảnh hưởng nhiều ứng dụng cùng lúc.
- Cần thiết kế load balancing, autoscaling, rollout và disruption budget.
- Một số processor có state không hoạt động đúng khi request của cùng trace đi đến các replica khác nhau.

## 5. Ví dụ Deployment gateway và Service

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-gateway
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: otel-gateway
  template:
    metadata:
      labels:
        app: otel-gateway
    spec:
      serviceAccountName: otel-gateway
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<version>
          args:
            - --config=/conf/gateway.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
              protocol: TCP
            - name: otlp-http
              containerPort: 4318
              protocol: TCP
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-gateway-config
---
apiVersion: v1
kind: Service
metadata:
  name: otel-gateway
  namespace: observability
spec:
  selector:
    app: otel-gateway
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
~~~

Service cung cấp DNS nội bộ để agent và ứng dụng gửi OTLP. Trong production, cấu hình NetworkPolicy để chỉ cho phép các workload được phê duyệt truy cập cổng nhận telemetry.

Ba replica trong ví dụ là con số minh họa, không phải khuyến nghị cố định. Số replica phải dựa trên throughput, kích thước payload, processor, queue, latency mục tiêu và khả năng backend.

## 6. Sidecar: một Collector trong mỗi application Pod

Sidecar là container phụ chạy cùng Pod với ứng dụng. Các container trong Pod chia sẻ network namespace và có thể giao tiếp qua localhost. Ứng dụng có thể gửi OTLP đến Collector sidecar mà không cần biết địa chỉ node hoặc gateway.

~~~mermaid
flowchart LR
    subgraph POD["Application Pod"]
      APP["Spring Boot container"]
      SIDE["Collector sidecar"]
      APP -->|"localhost:4317"| SIDE
    end
    SIDE --> GW["Collector gateway"]
    GW --> BE["Backend"]
~~~

Sidecar phù hợp khi mỗi workload cần cấu hình hoặc chính sách telemetry riêng, ví dụ một service cần filter đặc thù, enrichment theo Pod hoặc buffer cục bộ.

### 6.1. Ưu điểm của sidecar

- Ứng dụng gửi đến localhost, đơn giản hóa endpoint.
- Có thể cấu hình riêng cho từng workload hoặc nhóm workload.
- Không cần chia sẻ một agent giữa các ứng dụng khác mức độ tin cậy.
- Có thể xử lý telemetry trước khi gửi đến gateway.
- Sidecar có vòng đời cùng Pod nên dễ gắn với workload.

### 6.2. Giới hạn của sidecar

- Mỗi application Pod có thêm một Collector process.
- CPU và memory tăng theo số Pod.
- Số lượng cấu hình, container và log vận hành tăng.
- Khi autoscale ứng dụng, số Collector sidecar cũng tăng theo.
- Việc nâng cấp hoặc thay đổi cấu hình phải rollout workload chứa sidecar.
- Sidecar không tự giải quyết thu thập host metrics hoặc log của toàn node.

Sidecar có thể hợp lý cho workload có yêu cầu cô lập cao hoặc số lượng Pod vừa phải. Với cluster có hàng nghìn Pod, cần tính kỹ overhead của việc chạy một Collector trong từng Pod.

## 7. Ví dụ sidecar trong Pod

Kubernetes Pod có thể khai báo application container và Collector container trong cùng danh sách containers:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: applications
  labels:
    app: orders-api
spec:
  containers:
    - name: application
      image: registry.example.com/orders-api:<version>
      env:
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: http://127.0.0.1:4317
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: grpc
      ports:
        - containerPort: 8080

    - name: otel-sidecar
      image: otel/opentelemetry-collector-contrib:<version>
      args:
        - --config=/conf/sidecar.yaml
      ports:
        - name: otlp-grpc
          containerPort: 4317
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
      volumeMounts:
        - name: collector-config
          mountPath: /conf
          readOnly: true

  volumes:
    - name: collector-config
      configMap:
        name: orders-otel-sidecar
~~~

Trong ví dụ, ứng dụng gửi OTLP đến localhost vì các container trong cùng Pod dùng chung network namespace. Collector sidecar sau đó có thể export đến gateway Service.

Pod minh họa không bao gồm readiness/liveness probes, securityContext, TLS, authentication hoặc volume lưu queue. Cần bổ sung các thiết lập này theo yêu cầu vận hành và distribution Collector.

## 8. So sánh phạm vi trách nhiệm

| Tiêu chí | DaemonSet agent | Deployment gateway | Sidecar |
|---|---|---|---|
| Phạm vi | Mỗi node | Cụm dịch vụ tập trung | Mỗi application Pod |
| Mục tiêu chính | Host/node telemetry và nhận dữ liệu gần node | Xử lý, định tuyến, export tập trung | Cô lập và xử lý theo workload |
| Số Collector | Xấp xỉ số node | Theo replica được cấu hình | Xấp xỉ số application Pod |
| Host metrics | Phù hợp | Không trực tiếp nếu không có receiver/host access riêng | Thường không phù hợp |
| Container log files | Phù hợp với hostPath và quyền phù hợp | Thường không trực tiếp | Chỉ khi được mount/chia sẻ rõ |
| Cấu hình | Thường dùng chung theo node | Tập trung theo gateway | Có thể riêng từng workload |
| Overhead | Theo node | Theo gateway replica | Theo application Pod |
| Scale | Theo số node và tải node | Scale độc lập theo tải ingest | Tăng theo số Pod ứng dụng |
| Cô lập workload | Trung bình | Thấp hơn ở tầng gateway chung | Cao hơn giữa các Pod |
| Use case | Logs, host metrics, node-local agent | Tail sampling, routing, export | Workload có policy riêng |

## 9. Kết hợp DaemonSet và gateway

Một topology phổ biến là DaemonSet nhận telemetry từ các ứng dụng trên node và gateway xử lý tập trung.

~~~mermaid
flowchart TD
    subgraph CLUSTER["Kubernetes cluster"]
      subgraph NA["Node A"]
        P1["orders Pod"]
        P2["payments Pod"]
        D1["Collector DaemonSet"]
        P1 --> D1
        P2 --> D1
      end
      subgraph NB["Node B"]
        P3["inventory Pod"]
        D2["Collector DaemonSet"]
        P3 --> D2
      end
      S["Gateway Service"]
      G1["Gateway Deployment replica A"]
      G2["Gateway Deployment replica B"]
      D1 --> S
      D2 --> S
      S --> G1
      S --> G2
    end
    G1 --> BE["Backends"]
    G2 --> BE
~~~

Phân công gợi ý:

- DaemonSet nhận OTLP từ workload cùng node, đọc container logs và thu thập host metrics.
- Gateway áp dụng policy chung, tail sampling, redaction, routing và export.
- Backend nhận telemetry đã được xử lý theo từng pipeline.

Topology này tách công việc thu thập gần node khỏi công việc xử lý và export tập trung. Cần thiết kế endpoint node-local để ứng dụng tìm đúng agent. Nếu ứng dụng gửi đến một Service cân bằng ngẫu nhiên trên toàn DaemonSet, request có thể đến agent ở node khác; khi cần local collection, dùng cơ chế định tuyến theo node như host IP, service discovery hoặc cấu hình tương ứng của nền tảng.

## 10. Khi nào chọn sidecar thay cho DaemonSet?

Sidecar phù hợp khi:

- Mỗi application Pod cần policy telemetry khác nhau.
- Ứng dụng cần endpoint localhost và không muốn phụ thuộc agent node.
- Cần cô lập queue và lỗi export theo workload.
- Workload có yêu cầu bảo mật hoặc trust boundary riêng.
- Số Pod và chi phí tài nguyên sidecar nằm trong ngân sách.

DaemonSet phù hợp hơn khi nhiều ứng dụng trên cùng node có thể chia sẻ agent và cần thu thập dữ liệu cấp node. Nếu tất cả sidecar dùng cùng một cấu hình, cùng endpoint và cùng policy, lợi ích cô lập có thể không bù được chi phí chạy Collector lặp lại.

Không chọn sidecar chỉ vì localhost dễ cấu hình. Cần tính số Pod tối đa trong autoscaling, mức memory tối thiểu của Collector và chi phí tổng khi rollout.

## 11. Tail sampling và yêu cầu trace affinity

Tail sampling cần quan sát các span của cùng một trace trước khi quyết định giữ hay loại trace. Nếu các span của cùng trace bị phân phối đến nhiều gateway replica, mỗi replica có thể chỉ nhìn thấy một phần trace và đưa ra quyết định không đầy đủ.

Với tail sampling ở gateway:

- Cần định tuyến span theo Trace ID để các span của cùng trace đến cùng collector instance.
- Dùng load-balancing exporter hoặc cơ chế routing tương thích với topology.
- Bảo đảm gateway có đủ memory và decision window cho trace volume.
- Theo dõi trace bị phân mảnh, dropped spans và sampling decisions.
- Tránh autoscale hoặc rollout làm phân phối trace không ổn định trong thời gian decision.

Không thể giả định Kubernetes Service load balancing thông thường sẽ giữ mọi span của một trace trên cùng replica. Service phân phối connection hoặc request theo cơ chế mạng, không hiểu ngữ nghĩa Trace ID.

Nếu chưa cần tail sampling, gateway có thể scale bằng Service và nhiều replica đơn giản hơn. Khi thêm stateful processing, cần thiết kế affinity trước khi tăng replica.

## 12. Cluster-level receivers và tránh thu thập trùng

Một số receiver thu thập dữ liệu ở phạm vi toàn cluster, ví dụ Kubernetes cluster metrics hoặc event stream. Nếu chạy cùng receiver đó trên mọi replica gateway hoặc mọi node mà không có cơ chế leader election/ownership, cùng dữ liệu có thể được thu thập nhiều lần.

Phân biệt:

- Receiver node-local nên chạy theo node, thường là DaemonSet.
- Receiver cluster-wide nên có một instance hoạt động hoặc cơ chế leader election phù hợp.
- Receiver nhận OTLP từ workload có thể chạy nhiều replica nếu dữ liệu được phân phối đúng.
- Receiver scrape target cần phân vùng target để tránh nhiều Collector scrape cùng endpoint ngoài chủ đích.

Khi dùng Deployment nhiều replica cho receiver cluster-wide, hãy xác minh cơ chế phân chia target hoặc leader election của receiver. Replica count lớn không tự tạo sharding.

## 13. Scaling và tài nguyên

Collector xử lý telemetry tiêu tốn CPU, memory, network và file descriptors. Requests/limits cần dựa trên loại signal, throughput, kích thước payload, số processor và số exporter.

Các yếu tố cần đo:

- Spans, metric points và log records mỗi giây.
- Kích thước trung bình và p95 của payload.
- Tỷ lệ sampling và cardinality metrics.
- Số exporter, batch size và compression.
- Queue utilization, retry và export latency.
- Memory khi tail sampling hoặc giữ state.
- CPU khi transform, parsing, regex hoặc enrichment.

### 13.1. Requests và limits

- `requests.cpu` và `requests.memory` giúp scheduler đặt Pod trên node có đủ tài nguyên.
- `limits.cpu` có thể gây throttling khi Collector cần xử lý burst.
- `limits.memory` là ranh giới quan trọng; vượt giới hạn có thể khiến container bị OOMKilled.
- Queue trong memory cần nằm trong memory budget cùng với processor state và runtime overhead.

Không copy requests/limits từ ví dụ vào production mà chưa benchmark. Với gateway, nên thử tải ở mức peak và kiểm tra queue/memory khi một backend chậm.

### 13.2. Autoscaling

Gateway có thể scale bằng Horizontal Pod Autoscaler nếu có metrics phù hợp. CPU đơn thuần có thể không phản ánh backlog hoặc export failure; nên xem xét queue utilization, accepted/refused telemetry và exporter send latency nếu có thể cung cấp custom metrics.

DaemonSet thường tăng số Pod khi cluster tăng node; nó không scale số replica tùy ý trên cùng node. Nếu một node có tải quá lớn, cần phân tích phân bổ workload, cấu hình agent hoặc chuyển một phần xử lý sang gateway.

Sidecar tăng theo replica của application workload. Khi ứng dụng scale từ 10 lên 100 Pod, số Collector cũng tăng tương ứng.

## 14. High availability và rollout

Deployment gateway nên có nhiều replica nếu backend và workload cần tiếp tục gửi telemetry khi một Pod lỗi. Tuy nhiên, HA còn phụ thuộc Service, node distribution, PodDisruptionBudget, readiness và khả năng tiếp nhận của backend.

Các điểm cần xem xét:

- Dùng topology spread constraints hoặc pod anti-affinity để phân tán replica.
- Cấu hình readiness/liveness probes phù hợp với health endpoint của Collector.
- Dùng PodDisruptionBudget để giới hạn số replica bị gián đoạn đồng thời.
- Cấu hình rolling update để duy trì capacity khi rollout.
- Theo dõi queue và exporter khi Pod terminate.
- Cấp termination grace period đủ cho shutdown và flush theo khả năng exporter.
- Có kế hoạch xử lý dữ liệu còn nằm trong memory queue khi Pod bị mất đột ngột.

DaemonSet rollout theo node; maxUnavailable và update strategy ảnh hưởng số node tạm thời không có agent. Với node có workload quan trọng, cần chọn chiến lược rollout và disruption phù hợp.

Sidecar được cập nhật cùng application Pod. Điều này có thể làm mỗi lần deploy ứng dụng cũng thay đổi Collector; nên quản lý phiên bản sidecar và cấu hình qua template hoặc admission mechanism có kiểm soát.

## 15. Network và bảo mật

Collector thường nhận telemetry từ nhiều workload và có thể chuyển tiếp đến backend bên ngoài cluster. Cần xác định rõ ai được phép gửi, ai được phép truy cập health/debug endpoint và dữ liệu đi qua mạng nào.

Các biện pháp:

- Chỉ expose OTLP receiver trong phạm vi cần thiết.
- Dùng TLS hoặc mTLS khi đi qua trust boundary.
- Dùng authentication extension hoặc cơ chế xác thực tương ứng nếu endpoint được chia sẻ.
- Áp dụng NetworkPolicy cho ingress và egress.
- Dùng service account với quyền RBAC tối thiểu.
- Mount certificate/secret dưới dạng read-only và xoay vòng theo quy trình.
- Không để debug endpoint hoặc pprof endpoint public.
- Hạn chế hostPath, hostNetwork, privileged và capabilities.
- Redact dữ liệu nhạy cảm trước khi export đến backend.

Sidecar có thể dùng localhost giữa application và Collector, nhưng đường từ sidecar đến gateway vẫn cần bảo mật theo network boundary. Localhost không tự bảo vệ dữ liệu sau khi rời Pod.

## 16. Kubernetes metadata và RBAC

Collector có thể cần gắn metadata như namespace, Pod name, node name, workload labels vào Resource hoặc attributes. Kubernetes attributes processor thường cần quyền đọc metadata từ API server và cần xác định Pod dựa trên connection information hoặc các thuộc tính nhận diện phù hợp.

Khi cấu hình:

- Dùng service account riêng cho agent/gateway.
- Chỉ cấp quyền get/list/watch với resource thực sự cần.
- Xác định cách association Pod metadata với incoming telemetry.
- Tránh đưa toàn bộ labels/annotations vào telemetry nếu có thể chứa secret hoặc tạo cardinality cao.
- Kiểm tra metadata có chính xác khi chạy qua proxy, gateway hoặc NAT.
- Với DaemonSet, có thể tận dụng node identity để giới hạn phạm vi tra cứu nếu processor hỗ trợ.

Không cấp cluster-admin cho Collector chỉ để Kubernetes attributes processor hoạt động. Hãy bắt đầu từ quyền tối thiểu theo tài liệu component và xác nhận bằng audit/RBAC tests.

## 17. ConfigMap, Secret và quản lý cấu hình

Cấu hình Collector thường được mount từ ConfigMap. Credentials và private keys nên được quản lý bằng Secret hoặc secret provider được phê duyệt.

Một quy trình triển khai an toàn:

1. Lưu cấu hình trong version control.
2. Validate YAML và component với đúng distribution Collector.
3. Kiểm thử pipeline bằng dữ liệu mẫu.
4. Tạo ConfigMap/Secret theo phiên bản.
5. Rollout DaemonSet, Deployment hoặc application Pod theo chiến lược.
6. Kiểm tra log khởi động, health và exporter.
7. Theo dõi dropped data, queue, memory và backend ingest.
8. Rollback cấu hình/image nếu telemetry bị lỗi.

Một số Collector hỗ trợ reload cấu hình, nhưng không nên giả định mọi thay đổi đều được áp dụng động. Xác định cơ chế reload của phiên bản triển khai; nếu cần restart, dùng rollout có kiểm soát.

Không lưu token hoặc certificate private key trong ConfigMap. Tránh in toàn bộ cấu hình có chứa secret vào log chẩn đoán.

## 18. Chọn topology theo nhu cầu

| Nhu cầu | Mô hình gợi ý | Lý do |
|---|---|---|
| Thu thập host CPU/memory/filesystem | DaemonSet | Mỗi node có agent cục bộ |
| Đọc container logs trên node | DaemonSet | Có thể mount log directory của node |
| Gateway tập trung đến nhiều backend | Deployment | Scale và quản lý exporter tập trung |
| Tail sampling theo trace | Gateway Deployment có trace affinity | Các span của cùng trace cần đến cùng decision point |
| Policy riêng từng application Pod | Sidecar | Cô lập cấu hình và queue theo Pod |
| Workload ít, cần localhost endpoint | Sidecar | Cấu hình endpoint đơn giản |
| Cluster-wide events/metrics | Deployment singleton hoặc leader-elected | Tránh nhiều replica thu thập trùng |
| Nhiều node và nhiều service | DaemonSet + gateway | Tách node collection khỏi central processing |

Đây là gợi ý ban đầu. Một cluster có thể cần kết hợp ba mô hình theo từng signal, không nhất thiết chọn một mô hình cho tất cả traces, metrics và logs.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng không gửi được OTLP đến agent | Sai node endpoint, port hoặc receiver bind | Kiểm tra endpoint, Service/hostPort và receiver logs |
| Sidecar không nhận telemetry | Ứng dụng trỏ sai localhost port hoặc protocol | Kiểm tra env vars, receiver port và protocol |
| Log container bị thiếu | Sai hostPath hoặc runtime log path | Kiểm tra mount read-only và file path trên node |
| Host metrics bị thiếu | Thiếu receiver, quyền hoặc host mount | Kiểm tra config, node access và RBAC |
| Gateway CPU/memory cao | Fan-in lớn, transform nặng, batch/queue lớn | Đo throughput, processor cost và queue |
| Trace tail sampling thiếu span | Các span của cùng trace đến nhiều replica | Kiểm tra routing theo Trace ID |
| Kubernetes attributes không có | RBAC hoặc Pod association sai | Kiểm tra service account, Role/ClusterRole và connection metadata |
| Logs bị trùng | DaemonSet filelog và app OTLP cùng gửi một event | Lập sơ đồ ingestion paths |
| Gateway rollout làm mất telemetry | Replica disruption hoặc queue chưa flush | Kiểm tra PDB, rollout strategy và shutdown grace |
| Cluster events bị nhân bản | Nhiều replica chạy cluster-wide receiver | Kiểm tra leader election hoặc target sharding |

## 20. Checklist triển khai

- [ ] Đã xác định Collector đóng vai trò agent, gateway hay sidecar.
- [ ] DaemonSet chỉ dùng cho dữ liệu node-local hoặc workload phù hợp.
- [ ] Gateway Deployment có Service ổn định và capacity phù hợp.
- [ ] Sidecar được cân nhắc theo số Pod và chi phí tài nguyên.
- [ ] Đã chọn đúng receiver cho traces, metrics và logs.
- [ ] Đã kiểm tra routing local-agent và gateway.
- [ ] Tail sampling có trace affinity.
- [ ] Cluster-wide receiver có singleton/leader election/sharding phù hợp.
- [ ] Requests/limits dựa trên benchmark và memory budget.
- [ ] Readiness/liveness, rollout và PodDisruptionBudget được cấu hình.
- [ ] RBAC và service account tuân theo least privilege.
- [ ] TLS/mTLS, authentication và NetworkPolicy phù hợp.
- [ ] Secrets không nằm trong ConfigMap hoặc source control.
- [ ] ConfigMap/image được version hóa và có rollback.
- [ ] Có dashboard cho queue, export failures, dropped telemetry, CPU và memory.
- [ ] Đã kiểm tra duplicate ingestion giữa OTLP, stdout và filelog receiver.

## 21. Kết luận

DaemonSet, Deployment và sidecar giải quyết ba phạm vi triển khai khác nhau. DaemonSet đặt một Collector trên mỗi node để nhận telemetry gần workload và thu thập dữ liệu cấp node. Deployment tạo gateway tập trung để xử lý, định tuyến và export với khả năng mở rộng độc lập. Sidecar đặt Collector trong cùng Pod với ứng dụng để cung cấp endpoint localhost và policy riêng theo workload.

Hãy chọn mô hình theo signal, trust boundary, phạm vi dữ liệu và cách mở rộng. Với hệ thống lớn, DaemonSet kết hợp gateway thường là điểm khởi đầu phù hợp; sidecar dành cho workload cần cô lập hoặc cấu hình riêng. Khi vận hành, chú ý trace affinity cho tail sampling, tránh cluster-wide receiver chạy trùng, cấp quyền tối thiểu và đo tài nguyên theo tải thật. Các lựa chọn này giúp Collector thu thập telemetry ổn định mà không tạo thêm điểm nghẽn hoặc rủi ro bảo mật cho ứng dụng Java/Spring Boot.
