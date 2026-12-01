# Cấu hình ingress, TLS và kết nối gRPC hoặc gRPC-Web

Một endpoint Argo CD phải phục vụ được cả giao diện web và các lời gọi API từ CLI. Trang đăng nhập mở được chưa chứng minh đường gRPC đã đúng; CLI kết nối được bằng `--grpc-web` cũng chưa chứng minh native gRPC đi xuyên qua proxy thành công.

Bài học thuộc chương **Cài đặt** của module `DEVOPS_ARGO_CD`. Mục tiêu là chọn rõ vị trí kết thúc TLS, cấu hình đường vào Argo CD và kiểm chứng từng loại lưu lượng trước khi dùng endpoint đó để quản lý Application, ApplicationSet và triển khai GitOps.

## 1. Hiểu các lớp kết nối

```text
Browser hoặc CLI
      |
      | DNS + TCP + TLS + giao thức ứng dụng
      v
Load balancer / ingress controller / gateway
      |
      | HTTP, HTTPS hoặc h2c theo thiết kế backend
      v
Service argocd-server
      |
      v
Pod argocd-server
```

Mỗi mũi tên cần được cấu hình đúng. Ví dụ, client có thể bắt tay TLS thành công với ingress nhưng ingress lại gửi HTTP/1.1 đến một route yêu cầu gRPC trên HTTP/2, khiến CLI vẫn lỗi.

Hãy chốt trước:

| Dữ kiện | Câu hỏi |
|---|---|
| Hostname | Client dùng tên nào, DNS trỏ đến đâu? |
| TLS phía client | Thành phần nào đưa certificate cho browser/CLI? |
| Backend protocol | Từ proxy đến Argo CD là HTTP, h2c hay HTTPS/HTTP2? |
| Giao thức CLI | Dùng native gRPC, gRPC-Web hay hỗ trợ cả hai? |
| Path | Argo CD ở `/` hay một subpath? |
| Quyền sở hữu cấu hình | Helm, Kustomize hoặc repo Git nào quản lý các tài nguyên? |

## 2. HTTP, native gRPC và gRPC-Web khác nhau ở đâu?

| Loại lưu lượng | Yêu cầu cần hiểu | Bằng chứng nên kiểm tra |
|---|---|---|
| Web UI/HTTP API | Route HTTP và URL công khai đúng | Trang tải được, đăng nhập và request API đúng |
| Native gRPC | Đường truyền hỗ trợ gRPC trên HTTP/2, gồm cách chuyển đến backend | CLI thực hiện RPC qua đúng route native |
| gRPC-Web | Đóng gói giao thức phù hợp đường HTTP/proxy không phục vụ native gRPC như mong muốn | CLI chạy với `--grpc-web` và thao tác thành công |

gRPC có các kiểu RPC và trạng thái riêng; một phản hồi HTTP nhìn có vẻ bình thường chưa đủ để xác nhận lời gọi RPC đã thành công. [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/)

gRPC-Web là giao thức khác native gRPC, không phụ thuộc vào framing HTTP/2 theo cùng cách. Content-Type và cách mang thông tin trạng thái/trailers khác nhau. Vì vậy, đừng route mọi nội dung có chữ `grpc` vào cùng một backend protocol khi chưa hiểu matcher. [gRPC-Web Protocol](https://raw.githubusercontent.com/grpc/grpc/master/doc/PROTOCOL-WEB.md)

Argo CD CLI có `--grpc-web` để dùng gRPC-Web, hữu ích khi proxy không hỗ trợ HTTP/2 theo đường CLI cần. Cờ này không thay đổi quyền người dùng, không bỏ kiểm tra TLS và không sửa manifest ứng dụng. [argocd login Options](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)

## 3. Chọn mô hình TLS trước khi viết route

### 3.1. Kết thúc TLS ở ingress, backend không TLS

```text
Client -- HTTPS/TLS --> Edge -- HTTP hoặc h2c --> argocd-server
```

Edge giữ certificate bên ngoài. Argo CD API server được cấu hình không tự phục vụ TLS ở backend. Với native gRPC, backend h2c là HTTP/2 không TLS, không phải một tên khác của HTTPS.

Mô hình này đơn giản để thực hành nhưng đoạn edge–backend không được mã hóa bởi TLS của Argo CD. Phải phù hợp với chính sách mạng của môi trường và giới hạn đường truy cập trực tiếp backend.

### 3.2. Kết thúc TLS ở edge rồi mã hóa lại đến backend

```text
Client -- TLS A --> Edge -- TLS B --> argocd-server
```

Có hai phiên TLS độc lập. Proxy phải dùng đúng backend protocol và xác minh certificate phía Argo CD theo hostname/SNI/CA đã cấu hình. Certificate hợp lệ ở edge không tự làm certificate backend hợp lệ.

### 3.3. TLS passthrough

```text
Client -- TLS xuyên qua bộ chuyển tiếp --> argocd-server
```

Argo CD API server kết thúc TLS. Lớp chuyển tiếp cần hỗ trợ passthrough phù hợp; nó không đồng thời áp dụng các rule HTTP header/path như một proxy đã giải mã cùng kết nối. Certificate ở Argo CD phải phù hợp hostname client dùng.

Argo CD có cấu hình TLS và Secret certificate riêng cho API server; `argocd-server-tls` phục vụ TLS của chính `argocd-server`. Nó không tự cấu hình certificate cho một ingress controller bên ngoài. [Argo CD TLS Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/)

## 4. Phân biệt ba cấu hình dễ nhầm

| Cấu hình | Nơi tác động | Ý nghĩa |
|---|---|---|
| `server.insecure: "true"` hoặc `argocd-server --insecure` | Tiến trình API server | Tắt TLS ở listener của server đó |
| `argocd ... --insecure` | Argo CD CLI | Bỏ xác minh certificate/hostname phía server |
| `argocd ... --plaintext` | Argo CD CLI | Dùng kết nối không TLS |

Chúng không thay thế cho nhau. Nếu client vẫn đến endpoint HTTPS ở edge, việc backend server tắt TLS không có nghĩa CLI phải dùng `--plaintext`. Nếu client không tin certificate edge, thêm `--grpc-web` cũng không sửa vấn đề tin cậy.

Các tùy chọn client và server có phạm vi khác nhau; hãy đọc command reference đúng thành phần trước khi đổi cờ. [Argo CD CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/), [Argo CD Server TLS](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/#inbound-tls-options-for-argocd-server)

## 5. Chuẩn bị môi trường cho ví dụ Traefik v3

Phần thực hành dùng **Traefik v3 đã được cài**, bật Kubernetes CRD provider và có entryPoint `websecure`. Argo CD multi-tenant đang chạy trong namespace `argocd`, Service `argocd-server` có cổng `80` trỏ đúng Pod API server.

Ví dụ dùng hostname `argocd.example.com`. Thay bằng tên bạn kiểm soát, có DNS hoặc cấu hình phân giải trong lab và certificate phù hợp. Không dùng tên ví dụ nguyên trạng rồi kỳ vọng DNS/certificate công khai tồn tại.

Chuẩn bị thêm:

- CRD `IngressRoute` của Traefik tương thích phiên bản controller đang chạy.
- Certificate/private key từ CA mà browser/CLI của lab tin cậy.
- Quyền tạo route và TLS Secret tại namespace `argocd`.
- Nguồn quản lý các ConfigMap Argo CD đã được xác định để thay đổi không bị ghi đè.
- Không có route cũ cùng hostname gây xung đột hoặc redirect không rõ nguồn.

Ingress tiêu chuẩn Kubernetes cần một controller thực thi; annotation và hỗ trợ giao thức phụ thuộc implementation. `IngressRoute` bên dưới là CRD của Traefik, không phải `networking.k8s.io/v1 Ingress`. [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/), [Traefik IngressRoute](https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/crd/http/ingressroute/)

Về lựa chọn controller, dự án cộng đồng `kubernetes/ingress-nginx` đã nghỉ bảo trì từ tháng 3/2026; cần phân biệt nó với các sản phẩm/controller NGINX khác. Ví dụ này dùng Traefik đã có sẵn trong lab. [Kubernetes: Ingress NGINX Retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)

## 6. Cấu hình Argo CD cho TLS termination tại edge

### 6.1. Thiết lập backend không TLS

Ghép trường sau vào nguồn quản lý `argocd-cmd-params-cm`, giữ các cấu hình hiện có:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
data:
  server.insecure: "true"
```

Đây là lựa chọn cho mô hình edge termination của bài. Không áp dụng cùng giá trị này cho một thiết kế đang cần Argo CD kết thúc TLS hoặc một proxy đang gửi HTTPS đến backend.

Cấu hình command parameters được truyền vào các thành phần theo bộ cài; sau khi cập nhật cần bảo đảm Pod server đã nhận cấu hình mới. Nếu cách cài không tự rollout, thực hiện rollout có kiểm soát cho workload server tương ứng. Với tên Deployment chuẩn:

```bash
kubectl -n argocd rollout restart deployment/argocd-server
kubectl -n argocd rollout status deployment/argocd-server --timeout=180s
```

Nếu Helm/GitOps quản lý server, thay đổi tại values/nguồn tương ứng và theo dõi rollout, tránh duy trì cấu hình thủ công đối nghịch. [Argo CD Command Parameters](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/)

### 6.2. Khai báo URL công khai

Ghép URL vào `argocd-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
```

URL này là địa chỉ đối ngoại của Argo CD, đặc biệt liên quan khi cấu hình SSO. Nó không tạo DNS, route hay certificate. [Argo CD Configuration: url](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/)

### 6.3. Kiểm tra Service và backend

```bash
kubectl -n argocd get service argocd-server -o yaml
kubectl -n argocd get endpointslices -l kubernetes.io/service-name=argocd-server
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-server
```

Xác nhận route sắp tạo trỏ đúng cổng Service và backend có endpoint sẵn sàng. Số `80`/`443` trên Service là cấu hình định tuyến, không tự chứng minh giao thức tiến trình đang phục vụ; phải đối chiếu cả server mode và target port.

## 7. Tạo certificate tại edge và route cho hai loại lưu lượng

### 7.1. TLS Secret cho Traefik

Với cặp certificate/private key đã được cấp cho hostname lab, tạo Secret mới:

```bash
kubectl -n argocd create secret tls argocd-edge-tls --cert=cert.pem --key=key.pem
```

Thay đường dẫn file theo nơi lưu an toàn. Private key không được đưa vào Git plaintext. Nếu dùng cert-manager hoặc cơ chế cấp certificate khác, để công cụ đó quản lý Secret; không đồng thời cập nhật cùng Secret bằng nhiều quy trình.

`argocd-edge-tls` được controller ingress đọc. Nó khác về vai trò với `argocd-server-tls` mà chính tiến trình Argo CD có thể đọc trong mô hình server TLS.

### 7.2. IngressRoute

Lưu cấu hình lab:

```yaml
apiVersion: traefik.io/v1alpha1
kind: IngressRoute
metadata:
  name: argocd-edge
  namespace: argocd
spec:
  entryPoints:
    - websecure
  routes:
    - kind: Rule
      match: Host(`argocd.example.com`) && Header(`Content-Type`, `application/grpc`)
      priority: 20
      services:
        - name: argocd-server
          port: 80
          scheme: h2c
    - kind: Rule
      match: Host(`argocd.example.com`)
      priority: 10
      services:
        - name: argocd-server
          port: 80
  tls:
    secretName: argocd-edge-tls
```

Áp dụng theo nguồn cấu hình của lab, ví dụ khi file tên `argocd-edge.yaml`:

```bash
kubectl apply -f argocd-edge.yaml
kubectl -n argocd get ingressroute argocd-edge
```

Route ưu tiên cao nhận native gRPC có Content-Type được nêu và dùng h2c đến backend không TLS. Route còn lại phục vụ lưu lượng HTTP gồm UI và đường gRPC-Web phù hợp. Mẫu phân luồng gRPC/h2c cho Traefik được Argo CD hướng dẫn; với client có Content-Type khác, kiểm tra matcher thực tế thay vì mở rộng nó một cách tùy tiện. [Argo CD: Traefik](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/#traefik-v30)

Traefik quy định `tls.secretName` tham chiếu Secret certificate cùng namespace với IngressRoute. Route priority và entryPoint phải khớp cấu hình controller đang dùng. [Traefik IngressRoute Configuration](https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/crd/http/ingressroute/)

Luồng kết quả:

```text
UI/HTTP/gRPC-Web -- TLS --> Traefik -- HTTP --> Argo CD server
Native gRPC     -- TLS --> Traefik -- h2c  --> Argo CD server
```

Không có TLS trên hai đoạn backend trong ví dụ. Nếu yêu cầu phải mã hóa đoạn này, chuyển sang thiết kế TLS backend và cấu hình CA/SNI/protocol của Traefik tương ứng; không chỉ bật TLS server mà giữ `scheme: h2c`.

## 8. Kiểm chứng từ DNS đến RPC

### 8.1. Kiểm tra phân giải và certificate

Xác nhận hostname trỏ đến endpoint ingress. Mở `https://argocd.example.com/` bằng browser và kiểm tra certificate: hostname/SAN, issuer/chain và thời hạn. Không coi việc vượt qua cảnh báo certificate là một kết quả xác minh TLS đạt.

Nếu có OpenSSL trong môi trường:

```bash
openssl s_client -connect argocd.example.com:443 -servername argocd.example.com -alpn h2 -verify_return_error
```

Lệnh giúp quan sát phiên TLS và ALPN mà công cụ đang thương lượng. Trust store của OpenSSL có thể khác browser; dùng CA phù hợp của lab khi cần. Có ALPN `h2` ở client–edge vẫn chưa chứng minh edge–backend đã dùng đúng HTTP/2.

Với HTTP client có sẵn, có thể đọc response headers/redirect:

```bash
curl -I https://argocd.example.com/
```

Trên Windows PowerShell có alias `curl`, dùng `curl.exe` nếu muốn gọi binary curl. Xem hostname, mã phản hồi và `Location`; một vòng redirect liên tục cần được phân tích trước khi thử login nhiều lần.

### 8.2. Kiểm tra UI và đăng nhập

Xác nhận trang tải được, asset không lỗi và đăng nhập bằng tài khoản/SSO được cấp. Với SSO, kiểm tra URL/callback của identity provider khớp endpoint công khai.

UI đạt là một phép thử riêng. Tiếp tục kiểm tra CLI vì route/protocol có thể khác.

### 8.3. Kiểm tra native gRPC

Đảm bảo cờ/env của terminal không tự bật gRPC-Web trong lần thử native:

```bash
argocd login argocd.example.com --name edge-native
argocd --argocd-context edge-native account get-user-info
argocd --argocd-context edge-native app list
```

Nhập credential tại prompt. Danh sách ứng dụng trống có thể hợp lệ; điều cần xem là RPC thành công và đúng danh tính/phạm vi.

### 8.4. Kiểm tra gRPC-Web riêng

```bash
argocd login argocd.example.com --grpc-web --name edge-web
argocd --argocd-context edge-web account get-user-info --grpc-web
argocd --argocd-context edge-web app list --grpc-web
```

Dùng tên context riêng giúp phân biệt kết quả. Không đưa password/token trực tiếp vào câu lệnh hoặc báo cáo.

Khi gRPC-Web đạt còn native gRPC lỗi, tập trung vào route Content-Type, HTTP/2/h2c và đường proxy của native gRPC. Không kết luận toàn bộ Argo CD lỗi hoặc credential sai chỉ từ một đường giao thức thất bại.

## 9. Nếu hệ thống dùng Ingress tiêu chuẩn hoặc Gateway API

Với `networking.k8s.io/v1 Ingress`, cần đọc tài liệu controller cho backend protocol, TLS termination/passthrough và cách phục vụ native gRPC. Annotation của một controller không có ý nghĩa tương đương trên controller khác. Một số thiết kế dùng hostname riêng cho UI và gRPC; một số hỗ trợ cùng hostname; gRPC-Web có thể phù hợp khi đường HTTP hiện tại không phục vụ native gRPC.

Gateway API cung cấp các loại route HTTP/gRPC và chính sách backend TLS theo khả năng implementation. Khi chọn hướng đó, kiểm tra controller có hỗ trợ các tài nguyên/tính năng cần dùng và trạng thái route đã được chấp nhận. Tài liệu ingress của Argo CD có ví dụ Gateway API để tham khảo theo topology. [Argo CD Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/)

Điều phải giữ nguyên khi chuyển công cụ là bản thiết kế: TLS kết thúc ở đâu, client dùng giao thức nào, proxy đến backend bằng gì và hostname/path có được bảo toàn đúng không.

## 10. Khi chạy dưới subpath

Ví dụ chính đặt Argo CD ở `/`. Nếu muốn dùng `https://platform.example.com/argo-cd`, cần thống nhất:

- Route proxy nhận và chuyển prefix thế nào.
- API server dùng root path nào.
- UI dựng URL asset theo base href nào.
- CLI gRPC-Web dùng root path nào.
- URL đối ngoại và callback SSO có cùng quy ước không.

Argo CD có các command parameters như `server.rootpath`, `server.basehref`; CLI có `--grpc-web-root-path`. Chúng không tự sửa rule rewrite sai ở proxy. [Argo CD Command Parameters](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/)

Ví dụ lời gọi khi hệ thống đã cấu hình subpath tương ứng:

```bash
argocd login platform.example.com --grpc-web --grpc-web-root-path /argo-cd
```

Đừng thêm subpath chỉ ở URL browser rồi kỳ vọng API và CLI tự suy ra toàn bộ cấu hình. Trong lab mới, hoàn thành endpoint ở root trước sẽ giúp thu hẹp nguyên nhân khi cần thử subpath sau đó.

## 11. Chẩn đoán lỗi theo từng đoạn

| Triệu chứng | Điểm cần kiểm tra trước |
|---|---|
| DNS không tìm được hostname | Bản ghi DNS, nơi truy vấn, endpoint load balancer |
| Certificate sai tên/không tin cậy | SAN, Secret edge, chain CA, hostname/SNI |
| Redirect HTTP↔HTTPS lặp | Vị trí termination, server mode, forwarded scheme và URL công khai |
| `502`/`503` | Backend Service/port, endpoint Ready, backend protocol và log proxy |
| UI hoạt động, native CLI lỗi | HTTP/2 ở cả đoạn cần thiết, matcher Content-Type, h2c/HTTPS backend |
| Native lỗi nhưng gRPC-Web đạt | Phân biệt hai route và cơ chế xử lý protocol qua proxy |
| CLI nhận HTML hoặc lỗi Content-Type | Request đi vào route UI/default backend, redirect hoặc trang auth của proxy |
| Login được nhưng thao tác bị từ chối | Danh tính và RBAC, không chỉ ingress |
| UI thiếu asset/API dưới subpath | Root path, base href và rewrite có nhất quán không |
| Phiên dài/log stream bị cắt | Timeout/buffering/streaming của load balancer và proxy |

Thu thập timestamp, host, path, mã lỗi và router/backend được chọn từ log controller. Đối chiếu với log `argocd-server` để biết request đã đến server hay dừng ở edge. Không ghi token/cookie vào log chia sẻ.

Các lệnh đọc phía Kubernetes:

```bash
kubectl -n argocd describe ingressroute argocd-edge
kubectl -n argocd get service argocd-server
kubectl -n argocd get endpointslices -l kubernetes.io/service-name=argocd-server
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-server
```

Để so sánh đường trực tiếp với edge trong đúng mô hình backend HTTP của bài:

```bash
kubectl -n argocd port-forward svc/argocd-server 8080:80
```

Đường loopback này đi đến backend không TLS, nên phép thử CLI trực tiếp phải dùng chế độ phù hợp, ví dụ `--plaintext` khi kết nối `localhost:8080`. Nó chỉ là cách cô lập lỗi trong lab; endpoint ngoài vẫn là HTTPS. Đừng áp dụng cách thử đó nguyên trạng nếu backend thực tế vẫn bật TLS.

## 12. Giữ cấu hình và tiêu chí nghiệm thu rõ ràng

Lưu route, URL công khai và command parameters trong nguồn cấu hình được quản lý. Với TLS Secret, dùng cơ chế cấp/luân chuyển certificate phù hợp thay vì đưa private key vào repo. Sau khi certificate được gia hạn, kiểm tra client thật đang nhận certificate mới từ đúng lớp termination.

Một bản ghi kết quả nên có:

| Mục | Giá trị/bằng chứng |
|---|---|
| Hostname và DNS | Endpoint thực tế client đi đến |
| Termination | Edge, mã hóa lại backend hay passthrough |
| Certificate | Nơi quản lý, SAN/issuer/thời hạn và cách kiểm tra gia hạn |
| Backend | Service/port, HTTP/h2c/HTTPS và server mode |
| UI | Kết quả tải trang và đăng nhập |
| Native gRPC | Kết quả RPC và context thử riêng |
| gRPC-Web | Kết quả RPC và flags/root path nếu dùng |
| Giới hạn | Giao thức, SSO, stream hoặc topology chưa được kiểm chứng |

Bạn cần giải thích được vì sao UI và CLI có thể cho kết quả khác nhau, TLS được kết thúc tại đâu và từng cờ tác động lên bên nào. Khi ba điều này rõ ràng, việc sửa route, certificate hoặc backend protocol sẽ có căn cứ thay vì thử thêm cờ kết nối một cách ngẫu nhiên.
