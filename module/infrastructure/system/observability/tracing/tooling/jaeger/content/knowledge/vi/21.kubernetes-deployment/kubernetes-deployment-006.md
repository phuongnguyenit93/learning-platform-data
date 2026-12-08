# Service, DNS, ingress và định tuyến riêng cho OTLP cùng query

Trong Kubernetes, Jaeger v2 thường nhận trace từ ứng dụng qua OpenTelemetry Protocol (OTLP) và phục vụ người dùng qua Jaeger Query/UI. Hai luồng này có mục đích, giao thức, client và yêu cầu bảo mật khác nhau. OTLP là đường ingest dành cho SDK hoặc OpenTelemetry Collector; Query là đường đọc dành cho UI, người điều tra và công cụ truy vấn. Thiết kế Service, DNS và Ingress riêng giúp kiểm soát ai được gửi trace, ai được xem trace, đồng thời tránh để endpoint ingest và giao diện quản trị dùng chung một chính sách truy cập.

Một triển khai all-in-one có thể chạy OTLP receiver và Query trong cùng Pod, nhưng vẫn nên tạo hai Kubernetes Service riêng: một Service chỉ công bố các cổng OTLP và một Service chỉ công bố HTTP Query. Nếu triển khai tách Collector và Query thành workload riêng, Service cần chọn đúng Pod labels tương ứng. Ingress hoặc Gateway chỉ nên mở các endpoint cần thiết ra ngoài cluster; traffic nội bộ nên dùng ClusterIP và DNS service.

## 1. Phân biệt ba endpoint chính

Các cổng thường gặp trong Jaeger v2:

| Endpoint | Cổng mặc định thường dùng | Giao thức | Client điển hình | Mục đích |
|---|---:|---|---|---|
| OTLP/gRPC | `4317` | gRPC trên HTTP/2 | OpenTelemetry SDK/Collector | Gửi trace đến receiver |
| OTLP/HTTP | `4318` | HTTP | OpenTelemetry SDK/Collector | Gửi trace qua HTTP, thường là `POST /v1/traces` |
| Jaeger Query/UI | `16686` | HTTP | Trình duyệt, API client | Tìm trace, xem chi tiết và truy vấn metadata |

Đây là các port phổ biến của Jaeger v2 và OpenTelemetry; cấu hình thực tế có thể thay đổi theo file YAML hoặc image đang triển khai. Hãy đối chiếu endpoint receiver và Query server của đúng release. Một Kubernetes `containerPort` chỉ mô tả cổng trong Pod; nó không tự tạo Service hoặc mở cổng ra ngoài cluster.

Không dùng chung một hostname/route mà không phân biệt giao thức. gRPC yêu cầu HTTP/2 và cấu hình upstream phù hợp; OTLP/HTTP dùng đường dẫn HTTP; Jaeger UI cần phục vụ HTML, static assets và Query API. Tách hostname hoặc ít nhất tách Service/port giúp policy rõ ràng hơn.

## 2. Kiến trúc định tuyến đề xuất

Với ứng dụng trong cluster, ưu tiên gửi OTLP qua ClusterIP Service và DNS nội bộ. Người dùng truy cập UI qua một hostname riêng sau Ingress/Gateway có TLS và authentication.

```text
Ứng dụng trong namespace app
          |
          | OTLP gRPC :4317 hoặc HTTP :4318
          v
   jaeger-otlp.observability.svc
          |
          v
     Jaeger v2 receiver
          |
          v
      Trace pipeline
          |
          v
       Trace storage

Người dùng / on-call
          |
          | HTTPS :443
          v
  tracing.example.com
      Ingress/Gateway
          |
          | HTTP nội bộ :16686
          v
   jaeger-query.observability.svc
          |
          v
       Jaeger Query/UI
          |
          v
       Trace storage
```

Trong mô hình all-in-one, hai Service có thể chọn cùng một Pod nhưng chỉ công bố các port tương ứng. Trong mô hình tách vai trò, `jaeger-otlp` chọn các Pod Collector/ingest còn `jaeger-query` chọn các Pod Query. Không được dùng cùng selector chung nếu điều đó làm Service gửi traffic đến Pod không có receiver hoặc Query listener cần thiết.

## 3. Receiver phải bind vào địa chỉ có thể truy cập từ Service

Trong Pod, receiver cần lắng nghe trên interface mà traffic từ Pod network có thể đi tới. Nếu cấu hình OTLP chỉ bind `127.0.0.1:4317`, request từ Pod khác đến ClusterIP Service sẽ không thể kết nối.

Ví dụ cấu hình receiver trong Jaeger v2 YAML:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là phần receiver/pipeline minh họa; cần ghép với storage exporter và extension hợp lệ của deployment. `0.0.0.0` cho phép listener nhận kết nối trên các interface của Pod. Service vẫn quyết định client nào có thể định tuyến đến port đó; bind `0.0.0.0` không đồng nghĩa tự động public endpoint ra Internet.

Query HTTP server cũng cần lắng nghe trên interface phù hợp với cách Service truy cập. Port và bind address của Query phụ thuộc cấu hình Jaeger Query extension/server trong release đang chạy. Hãy xác nhận listener thực tế bằng log khởi động hoặc kiểm tra trong Pod trước khi tạo Service.

## 4. Tạo hai Service riêng cho OTLP và Query

Với all-in-one Pod có label `app: jaeger`, có thể tạo hai Service dùng cùng selector nhưng expose port khác nhau:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: query-http
      port: 16686
      targetPort: 16686
      protocol: TCP
```

Service đầu chỉ công bố OTLP ports; Service thứ hai chỉ công bố Query HTTP. Cả hai là `ClusterIP`, vì vậy chỉ được định tuyến trong cluster hoặc qua một gateway/Ingress có thể truy cập chúng. `targetPort` phải khớp listener trong container. Nếu container dùng port khác, sửa targetPort theo cấu hình thực tế.

Nếu triển khai tách role, dùng labels riêng, ví dụ `app: jaeger-ingest` cho Service OTLP và `app: jaeger-query` cho Service Query. Đảm bảo selector chỉ khớp Pod khỏe và đúng workload. Một selector không khớp Pod sẽ tạo Service không có EndpointSlice endpoint; một selector quá rộng có thể gửi request đến Pod không mở port.

## 5. DNS service trong Kubernetes

Kubernetes DNS cung cấp tên ổn định cho Service. Trong cùng namespace `observability`, client có thể dùng tên ngắn `jaeger-otlp`. Từ namespace khác, dùng `jaeger-otlp.observability` hoặc FQDN đầy đủ:

```text
jaeger-otlp.observability.svc.cluster.local
jaeger-query.observability.svc.cluster.local
```

Ví dụ cấu hình ứng dụng:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Với OTLP/gRPC, endpoint thường trỏ đến host và port `4317`; cấu hình TLS/insecure của SDK phải phù hợp với Service và transport thực tế. Với OTLP/HTTP, SDK dùng endpoint HTTP và gửi trace đến `/v1/traces` theo OTLP/HTTP specification. Một số SDK cho phép đặt endpoint chung và tự thêm signal path; SDK khác có biến endpoint traces riêng. Đọc tài liệu exporter của ngôn ngữ đang dùng để tránh lặp hoặc thiếu `/v1/traces`.

DNS Service giữ nguyên khi Pod được thay thế. Client không nên lưu Pod IP vì IP có thể đổi sau rollout hoặc reschedule. Nếu DNS không resolve, kiểm tra CoreDNS, namespace, tên Service và NetworkPolicy; nếu resolve được nhưng connect timeout, kiểm tra EndpointSlice, port mapping và listener.

## 6. Dùng Ingress riêng cho Jaeger Query/UI

Jaeger UI và Query API dùng HTTP, nên có thể được đưa qua Ingress HTTP/HTTPS. Một host riêng giúp deep link `/trace/<trace-id>`, API `/api/*` và static assets cùng đi đến Query service.

Ví dụ Ingress root path:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-query
  namespace: observability
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - tracing.example.com
      secretName: tracing-tls
  rules:
    - host: tracing.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  name: query-http
```

Ingress controller phải hỗ trợ TLS và route đến Service trong namespace theo cấu hình của cluster. Secret `tracing-tls` phải tồn tại trong cùng namespace `observability` và certificate có SAN phù hợp với `tracing.example.com`. Ví dụ chỉ minh họa routing; cần bổ sung authentication/authorization, rate limit và policy bảo vệ Query trước khi public.

Không tạo Ingress cho Query chỉ vì cần cho ứng dụng gửi OTLP. OTLP ingest và UI/query là hai luồng riêng. Ứng dụng trong cluster nên dùng ClusterIP DNS; chỉ expose OTLP qua gateway/LB khi có client bên ngoài cluster thực sự cần gửi trace.

## 7. Định tuyến OTLP/gRPC qua Ingress hoặc Gateway

gRPC dùng HTTP/2. Ingress controller phải hỗ trợ gRPC upstream và được cấu hình đúng protocol; một route HTTP mặc định có thể trả 502/503 hoặc làm hỏng HTTP/2 stream.

Với ingress-nginx, cấu hình upstream protocol cho gRPC có thể dùng annotation `nginx.ingress.kubernetes.io/backend-protocol: "GRPC"`. Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-otlp-grpc
  namespace: observability
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - otlp-grpc.example.com
      secretName: otlp-grpc-tls
  rules:
    - host: otlp-grpc.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-otlp
                port:
                  name: otlp-grpc
```

Annotation trên là đặc thù ingress-nginx, không phải thuộc tính Kubernetes Ingress chuẩn và không áp dụng cho mọi controller. Với TLS từ gateway đến backend, ingress-nginx có cấu hình protocol khác như `GRPCS`; cần theo tài liệu đúng controller. Kiểm tra hỗ trợ HTTP/2, TLS termination, timeout và gRPC status handling trước khi dùng production.

Ưu tiên host riêng cho gRPC như `otlp-grpc.example.com`. gRPC method path không giống `/v1/traces` của OTLP/HTTP; dùng path `/` prefix để chuyển tiếp các method gRPC đến receiver. Không cấu hình rewrite path gRPC như route REST thông thường.

## 8. Định tuyến OTLP/HTTP riêng

OTLP/HTTP dùng HTTP POST, thường đến `/v1/traces`. Có thể dùng host riêng `otlp-http.example.com` và chuyển tiếp path đến OTLP HTTP receiver port `4318`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-otlp-http
  namespace: observability
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - otlp-http.example.com
      secretName: otlp-http-tls
  rules:
    - host: otlp-http.example.com
      http:
        paths:
          - path: /v1/traces
            pathType: Prefix
            backend:
              service:
                name: jaeger-otlp
                port:
                  name: otlp-http
```

Giữ nguyên `/v1/traces` khi chuyển tiếp đến receiver. Nếu proxy bỏ prefix hoặc rewrite sang `/`, receiver có thể trả 404 vì không còn đúng OTLP path. Một số exporter gửi thêm signal path như `/v1/metrics` hoặc `/v1/logs`; nếu chỉ nhận trace, không cần mở các route signal không sử dụng.

Khi dùng một host cho cả OTLP/HTTP và Query UI, phải định tuyến path cẩn thận và đảm bảo không có route catch-all đưa `/v1/traces` đến Query. Host riêng giúp cấu hình DNS, TLS, rate limit và auth độc lập hơn.

## 9. Không trộn chính sách bảo mật của ingest và query

OTLP receiver nhận dữ liệu từ ứng dụng; Query trả dữ liệu trace có thể chứa thông tin nhạy cảm. Hai luồng có hướng dữ liệu và threat model khác nhau.

| Luồng | Client | Kiểm soát nên có |
|---|---|---|
| Ứng dụng → OTLP | SDK/Collector | Chỉ cho workload được phép gửi; TLS/mTLS hoặc auth phù hợp; rate limit và giới hạn kích thước |
| Người dùng → Query/UI | Browser/on-call/tooling | HTTPS, OIDC/session hoặc bearer token tại gateway, authorization, audit và rate limit |
| Gateway → Query | Ingress controller | Network restriction; TLS nội bộ/mTLS khi cần; chỉ route đến Query service |
| Collector → storage | Storage exporter | Credential và quyền ghi backend riêng, không dùng credential UI |

Không expose OTLP receiver công khai mà không có kiểm soát. Nếu client ngoài cluster cần gửi trace, dùng endpoint ingestion riêng, TLS và xác thực workload; tránh mở Query cùng host/port chỉ vì tiện cấu hình. Không xem CORS là bảo vệ OTLP hay Query API; CORS chỉ ảnh hưởng trình duyệt.

## 10. NetworkPolicy giới hạn đường truy cập

Service DNS định tuyến traffic nhưng không tự giới hạn workload nào được kết nối. Kubernetes NetworkPolicy có thể giới hạn nguồn đến OTLP và Query theo namespace/pod labels, nếu CNI hỗ trợ enforcement.

Ví dụ chỉ cho Pod trong namespace `apps` truy cập OTLP của Jaeger:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-apps-to-jaeger-otlp
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: jaeger
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
```

Policy trên là ví dụ minh họa cho workload all-in-one có label `app: jaeger`; nó chỉ cho namespace `apps` đến hai cổng OTLP. Nó chưa cho phép ingress controller truy cập Query port 16686, vì vậy cần policy riêng cho Query nếu Pod có ingress isolation. Nếu dùng chung Pod label cho OTLP và Query, policy cần cho phép thêm đúng nguồn gateway trên port Query, nhưng vẫn không cho namespace ứng dụng truy cập Query.

Với triển khai tách role, selector của policy nên nhắm riêng `app: jaeger-ingest` hoặc `app: jaeger-query`. Kiểm tra namespace labels, ingress controller namespace và CNI trước khi áp dụng. NetworkPolicy không có tác dụng nếu CNI không thực thi; cũng cần policy egress phù hợp để Query/Collector kết nối storage, DNS và các dịch vụ cần thiết.

## 11. Health check, readiness và EndpointSlice

Service chỉ chuyển traffic đến endpoint phù hợp theo trạng thái Pod readiness. Probe cần kiểm tra đúng chức năng của workload:

- Ingest Pod cần sẵn sàng nhận OTLP và xử lý pipeline.
- Query Pod cần sẵn sàng phục vụ UI/API và truy cập storage theo thiết kế.
- Nếu dùng Jaeger health check extension, cấu hình port/path và probe khớp endpoint thực tế.
- Không dùng một TCP probe trên port OTLP để kết luận Query API hoạt động.
- Không dùng HTTP probe Query cho ingest-only Pod không chạy Query server.

Kiểm tra endpoint của Service:

```bash
kubectl -n observability get svc
kubectl -n observability get endpointslices
kubectl -n observability get pods -o wide --show-labels
```

Nếu Service không có EndpointSlice endpoint, kiểm tra selector và Pod labels. Nếu endpoint có nhưng kết nối bị từ chối, kiểm tra container listener, targetPort và readiness. `containerPort` trong Pod spec không bắt buộc để Service hoạt động, nhưng khai báo port có tên giúp cấu hình targetPort dễ đọc và giảm nhầm lẫn.

## 12. Kiểm tra định tuyến từ trong cluster

Trước khi kiểm tra Ingress bên ngoài, xác nhận DNS và Service nội bộ:

```bash
# Kiểm tra DNS từ một Pod trong namespace ứng dụng
nslookup jaeger-otlp.observability.svc.cluster.local

# Kiểm tra TCP port OTLP (nếu image debug có công cụ phù hợp)
nc -vz jaeger-otlp.observability.svc.cluster.local 4317
nc -vz jaeger-otlp.observability.svc.cluster.local 4318

# Kiểm tra HTTP receiver/endpoint theo cấu hình thực tế
curl -v http://jaeger-otlp.observability.svc.cluster.local:4318/
```

`curl /` có thể trả 404 dù receiver vẫn hoạt động, vì OTLP/HTTP trace endpoint thường là `/v1/traces` và yêu cầu POST payload OTLP hợp lệ. Lệnh này chỉ giúp quan sát kết nối/HTTP server, không phải kiểm thử ingest đầy đủ. Dùng OpenTelemetry SDK hoặc `otel-cli`/test client tương thích để gửi trace thử.

Kiểm tra Query từ gateway hoặc một Pod được phép:

```bash
curl -I http://jaeger-query.observability.svc.cluster.local:16686/
```

Nếu Query được bảo vệ bằng auth ở gateway nhưng Service nội bộ chỉ cho gateway truy cập, phép thử từ Pod không được phép phải thất bại theo NetworkPolicy. Không nới policy chỉ để lệnh debug từ namespace tùy ý chạy được.

## 13. DNS và Ingress ngoài cluster

Hostname public phải trỏ đến địa chỉ load balancer/Ingress controller. Kiểm tra:

1. DNS A/AAAA hoặc CNAME trỏ đến đúng load balancer.
2. Ingress rule dùng đúng host và `ingressClassName`.
3. TLS Secret nằm trong namespace của Ingress và chứa certificate đúng SAN.
4. Backend Service tồn tại, port name/number khớp.
5. Controller hỗ trợ protocol upstream cần thiết, đặc biệt với gRPC.
6. Firewall/security group cho phép traffic đến listener public.
7. Authentication và authorization được áp dụng cho Query; OTLP public có policy ingest riêng.

Không chia sẻ hostname nội bộ như `jaeger-query.observability.svc.cluster.local` cho người dùng ngoài cluster. Dùng hostname canonical như `tracing.example.com`. Nếu có nhiều môi trường, tách hostname production/staging để giảm nguy cơ truy vấn nhầm dữ liệu.

## 14. Timeout và giới hạn kích thước theo giao thức

OTLP và Query có đặc điểm request khác nhau. OTLP gRPC sử dụng HTTP/2 và có thể gửi batch telemetry; OTLP/HTTP gửi payload qua POST. Query Search có thể tốn thời gian khi time range rộng hoặc storage chậm. Không dùng một timeout chung cho tất cả endpoint.

| Luồng | Timeout/giới hạn cần xem xét |
|---|---|
| OTLP/gRPC | gRPC deadline, HTTP/2 idle/stream timeout, max message size và retry của SDK |
| OTLP/HTTP | Client timeout, proxy body size, request timeout và retry policy |
| Query/UI | Gateway read timeout, Query/storage timeout, result size và rate limit |
| Ingress controller | Upstream connect/read/send timeout, request buffering và protocol support |

Nếu OTLP payload lớn hơn giới hạn proxy, client có thể nhận 413 hoặc connection reset dù receiver có thể xử lý payload nhỏ hơn bình thường. Nếu gRPC upstream bị cấu hình như HTTP/1.1, client có thể gặp protocol error hoặc 502. Nếu Query timeout, giới hạn time range/result và xem storage latency trước khi tăng timeout một cách toàn cục.

## 15. Cấu hình Service khi Collector và Query tách workload

Trong mô hình phân tách, các selector và DNS nên phản ánh vai trò:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-ingest
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger-ingest
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
---
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger-query
  ports:
    - name: query-http
      port: 16686
      targetPort: query-http
```

Trong Pod spec tương ứng, khai báo port name `otlp-grpc`, `otlp-http` hoặc `query-http` trỏ đến port listener thật. Service DNS `jaeger-ingest.observability.svc.cluster.local` được cấu hình cho SDK/Collector; `jaeger-query.observability.svc.cluster.local` được cấu hình cho Ingress/Gateway.

Nếu Collector chỉ ingest rồi export đến backend Jaeger storage, nó không nhất thiết chạy Query server. Nếu Query là deployment riêng, chỉ Query Service chọn Pod Query. Cách tách này giúp scale ingest theo throughput và Query theo số người dùng mà không làm lẫn endpoint.

## 16. Chọn ClusterIP, LoadBalancer hay NodePort

| Service type | Phạm vi | Khi nào dùng |
|---|---|---|
| `ClusterIP` | Nội bộ cluster | Lựa chọn mặc định cho OTLP và Query phía sau Ingress/Gateway |
| `LoadBalancer` | Có external/internal load balancer tùy cloud | Khi cần endpoint L4 riêng, ví dụ OTLP gRPC từ hệ thống ngoài cluster |
| `NodePort` | Mở port trên node | Chỉ dùng khi kiến trúc hạ tầng yêu cầu; cần firewall và quản lý node exposure |

Không đổi OTLP Service thành `LoadBalancer` chỉ để SDK trong cluster kết nối được; ClusterIP DNS đã đủ. Nếu cần public OTLP, cân nhắc private/internal LoadBalancer hoặc gateway chuyên dụng, TLS/mTLS, authentication, IP allowlist, rate limit và giới hạn payload. Tránh public Query và OTLP trên cùng một LoadBalancer nếu không có policy route và auth tách biệt.

## 17. Chẩn đoán lỗi routing

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| DNS `jaeger-otlp` không resolve | Sai namespace/tên Service hoặc CoreDNS lỗi | `kubectl get svc`, `nslookup`, CoreDNS logs |
| DNS resolve nhưng connection refused | targetPort sai hoặc receiver chỉ bind localhost | Kiểm tra Service ports, Pod listener và config OTLP |
| Service có IP nhưng không có endpoint | Selector không khớp Pod labels hoặc Pod chưa Ready | Kiểm tra EndpointSlice và labels/readiness |
| OTLP/gRPC trả 502/protocol error | Ingress upstream không dùng gRPC/HTTP2 đúng cách | Kiểm tra backend protocol annotation và controller logs |
| OTLP/HTTP trả 404 | Path `/v1/traces` bị rewrite hoặc exporter dùng endpoint sai | Kiểm tra request path và giữ nguyên route đến receiver |
| OTLP trả 413 | Proxy giới hạn request body quá thấp | Kiểm tra max body size và batch size |
| UI mở nhưng Search API lỗi | Ingress chỉ route UI path hoặc API route bị rewrite sai | Kiểm tra `/api/*`, upstream service và Query logs |
| UI truy cập được từ ngoài dù không nên | Query Service/Pod bị expose qua LoadBalancer/NodePort hoặc đường bypass | Kiểm tra Service types, firewall và NetworkPolicy |
| Ingress TLS lỗi | Secret sai namespace, certificate hết hạn hoặc SAN không khớp | Kiểm tra TLS Secret và certificate chain |
| Pod ingest nhận trace nhưng Query không thấy | Pipeline/exporter/storage hoặc Query backend reference sai | Kiểm tra exporter metrics, storage logs và Query config |

## 18. Bài thực hành: tách OTLP và Query qua hai Service

Thực hiện trong cluster staging:

1. Triển khai Jaeger v2 với OTLP receiver trên `0.0.0.0:4317` và `0.0.0.0:4318`, Query HTTP trên port đã xác minh.
2. Tạo Service `jaeger-otlp` kiểu ClusterIP chỉ expose 4317/4318.
3. Tạo Service `jaeger-query` kiểu ClusterIP chỉ expose Query HTTP.
4. Kiểm tra selector và EndpointSlice của cả hai Service.
5. Từ namespace ứng dụng, resolve `jaeger-otlp.observability.svc.cluster.local` và gửi trace thử bằng OTLP/gRPC hoặc HTTP.
6. Xác nhận trace xuất hiện trong Jaeger storage và Search API.
7. Tạo Ingress host `tracing-staging.example.com` chuyển `/` đến `jaeger-query` qua HTTPS.
8. Nếu cần client ngoài cluster, tạo route OTLP riêng: gRPC với upstream HTTP/2/gRPC hoặc OTLP/HTTP giữ path `/v1/traces`.
9. Áp dụng NetworkPolicy chỉ cho namespace ứng dụng truy cập OTLP và chỉ cho ingress controller truy cập Query.
10. Thử truy cập Query từ namespace ứng dụng và OTLP từ nguồn không được phép; xác nhận policy từ chối.
11. Kiểm tra trace deep link, API route, TLS, DNS và log ingress.

Kết quả đạt yêu cầu khi SDK trong cluster chỉ cần DNS Service OTLP, người dùng truy cập UI qua hostname Query có TLS/auth, route gRPC/HTTP hoạt động đúng giao thức và NetworkPolicy phân tách được hai luồng. Nếu dùng all-in-one, hai Service có thể cùng chọn Pod nhưng vẫn công bố port và chính sách riêng.

## 19. Checklist triển khai production

- [ ] Đã xác minh listener/port của OTLP gRPC, OTLP HTTP và Query trong đúng Jaeger release.
- [ ] OTLP receiver bind vào interface có thể nhận traffic từ Pod network.
- [ ] Có Service ClusterIP riêng cho OTLP và Query.
- [ ] Service selector chỉ chọn đúng workload; EndpointSlice có endpoint Ready.
- [ ] SDK dùng DNS Service, không dùng Pod IP.
- [ ] OTLP/gRPC đi qua upstream hỗ trợ HTTP/2/gRPC.
- [ ] OTLP/HTTP giữ đúng `/v1/traces` và không bị rewrite sai.
- [ ] Ingress Query chuyển tiếp `/trace`, `/api` và static assets.
- [ ] Query chỉ được expose qua gateway có TLS và authentication/authorization.
- [ ] OTLP public (nếu có) dùng endpoint riêng, TLS/auth và rate limit phù hợp.
- [ ] NetworkPolicy phân tách nguồn OTLP và nguồn Query.
- [ ] Service type không vô tình public endpoint nội bộ qua NodePort/LoadBalancer.
- [ ] Probe kiểm tra đúng vai trò ingest hoặc Query.
- [ ] Timeout, request size và gRPC settings được kiểm thử với payload thực.
- [ ] Có dashboard/log cho receiver, exporter, ingress, Query và storage.
- [ ] Đã kiểm thử DNS, routing, TLS, auth và failure scenarios từ đúng network zone.

Service, DNS và Ingress nên phản ánh ranh giới giữa ingest và truy vấn. Dùng ClusterIP cùng DNS ổn định cho OTLP nội bộ; dành Service và hostname riêng cho Query/UI sau TLS và authentication. Nếu phải đưa OTLP ra ngoài cluster, định tuyến gRPC và HTTP theo đúng giao thức, giữ nguyên OTLP HTTP path và giới hạn nguồn gửi. Khi tách hai luồng ở cả Service, selector, Ingress và NetworkPolicy, ứng dụng có thể gửi trace mà không cần quyền xem trace, còn người dùng có thể truy vấn qua gateway mà không được truy cập endpoint ingest ngoài nhu cầu.

## Tài liệu tham khảo

- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes - Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes - DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes - NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [ingress-nginx - Backend protocol](https://kubernetes.github.io/ingress-nginx/user-guide/nginx-configuration/annotations/#backend-protocol)
