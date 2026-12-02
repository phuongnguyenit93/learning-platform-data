# Các kiểu Secret và lựa chọn dữ liệu phù hợp trong Kubernetes

## Mục tiêu học tập

Ứng dụng trên Kubernetes thường cần thông tin không nên công khai: mật khẩu cơ sở dữ liệu, khóa riêng TLS, thông tin đăng nhập container registry hoặc token truy cập một API. Kubernetes cung cấp đối tượng **Secret** để lưu dữ liệu nhạy cảm và cung cấp chúng cho Pod hoặc các controller phù hợp. Tuy nhiên, Secret **không tự trở thành kho bí mật an toàn tuyệt đối** chỉ vì mang tên “Secret”; độ an toàn còn phụ thuộc RBAC, mã hóa dữ liệu khi lưu, cách đưa dữ liệu vào cluster, quyền đọc trên node và vòng đời xoay vòng khóa.

Bài thuộc chương **Secret** của lộ trình Kubernetes, kết nối việc quản lý cấu hình bảo mật với Pod, Deployment, Service, networking, RBAC, storage và các thao tác triển khai, cập nhật, giám sát, khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

Sau khi hoàn thành, bạn có thể:

1. Phân biệt Secret và ConfigMap, dữ liệu nhạy cảm và dữ liệu cấu hình không nhạy cảm.
2. Nhận diện các kiểu Secret dựng sẵn, xác định đúng `type` cho tài khoản, TLS, SSH, registry, service account hoặc bootstrap token.
3. Hiểu `data`, `stringData`, Base64, quy tắc key, namespace và giới hạn kích thước.
4. Tạo/quan sát Secret bằng YAML và `kubectl` mà không đưa credential thật vào shell history, terminal log hoặc Git.
5. Chọn hình thức sử dụng qua **environment variables**, **Secret volume**, **imagePullSecrets** hoặc projected service account token đúng mục đích.
6. Giải thích cập nhật, rotation, `immutable`, quyền truy cập RBAC, mã hóa at rest và các rủi ro rò rỉ qua Pod/log.
7. Thực hành trên namespace riêng với giá trị giả, kiểm chứng ứng dụng nhận được Secret mà không in nội dung bí mật.

## 1. Secret giải quyết điều gì và không giải quyết điều gì?

**Secret là tài nguyên API có `apiVersion: v1`, `kind: Secret`** và luôn thuộc một namespace. Đối tượng lưu các cặp key–value dạng byte (trong manifest `data` được mã hóa Base64). Khi Pod hoặc controller được cấu hình sử dụng Secret, kubelet hoặc thành phần tương ứng có thể lấy dữ liệu và cung cấp cho tiến trình.

~~~mermaid
flowchart LR
    O["Nguồn bí mật được quản lý<br/>vault / hệ thống cấp phát / pipeline"]
    S["Kubernetes Secret<br/>namespace: app-lab"]
    API[("kube-apiserver / etcd<br/>RBAC + encryption at rest nếu bật")]
    K["kubelet trên node có Pod"]
    P["Container ứng dụng<br/>env hoặc volume mount"]
    C["Controller tích hợp<br/>Ingress, registry, operator"]
    O -->|"quy trình tạo / đồng bộ có kiểm soát"| S
    S --> API
    API -->|"API có kiểm soát"| K --> P
    API -->|"nếu được phép và hỗ trợ"| C
~~~

Secret giúp **tách credential khỏi image ứng dụng** và đặt cơ chế cấp phát qua Kubernetes API, nhưng không tự:

- Mã hóa dữ liệu chỉ vì `data` chứa chuỗi Base64.
- Ngăn mọi người có quyền `get`/`list` Secret hoặc có quyền tạo Pod sử dụng Secret trong cùng namespace đọc giá trị.
- Bảo đảm credential không xuất hiện trong log, biến môi trường, bộ nhớ tiến trình, bản sao lưu hoặc công cụ quan sát.
- Xoay vòng mật khẩu ở hệ thống nguồn hay buộc ứng dụng nạp lại giá trị mới.
- Thay thế hệ thống quản lý secret chuyên dụng, HSM/KMS hoặc giải pháp danh tính ngắn hạn khi rủi ro cao.

### Secret và ConfigMap

| Tiêu chí | Secret | ConfigMap |
|---|---|---|
| Mục đích | Dữ liệu nhạy cảm và dữ liệu cần kiểm soát truy cập | Cấu hình không nhạy cảm |
| Ví dụ | API credential, password, private key, registry auth | URL dịch vụ công khai, feature flag không nhạy cảm, port, template thông thường |
| API | `kind: Secret` | `kind: ConfigMap` |
| Dạng dữ liệu | `data` (bytes, Base64 trong YAML) và `stringData` (chuỗi đầu vào) | `data` (string) và `binaryData` (bytes, Base64) |
| Kiểm soát | RBAC, admission, encryption at rest, Pod access; cần cấu hình đúng | RBAC vẫn quan trọng nhưng không thiết kế để chứa credential |
| Có được bảo mật tự động? | **Không**; cần cấu hình cluster và workflow | **Không**; không lưu bí mật |

**Ranh giới thực tế:** host database dạng công khai như `db.internal.svc` thường có thể là ConfigMap, còn mật khẩu/truy cập phải là Secret. Tuy nhiên một URL **chứa username/password hoặc token** là dữ liệu nhạy cảm, kể cả khi trường có tên `DATABASE_URL`.

## 2. Tám kiểu Secret dựng sẵn của Kubernetes

Trường `type` là một **chuỗi xác định quy ước dữ liệu**, giúp Kubernetes hoặc công cụ tiêu thụ nhận ra ý nghĩa của Secret. Không phải loại nào cũng do Kubernetes tự sử dụng trong mọi trường hợp; nhiều kiểu chỉ hữu ích khi Pod/controller được cấu hình tham chiếu đến nó.

| `type` | Dùng cho | Các key dữ liệu thường gặp | Lưu ý |
|---|---|---|---|
| `Opaque` | Credential/tài liệu nhạy cảm tùy ứng dụng | Key tùy chọn như `password`, `api-token` | Mặc định khi không chỉ định `type`; không có schema credential chuyên dụng. |
| `kubernetes.io/service-account-token` | Token gắn với ServiceAccount theo cơ chế **legacy** | `token`, `namespace`, `ca.crt`; annotation `kubernetes.io/service-account.name` | Không nên tạo token dài hạn cho workload thông thường; ưu tiên TokenRequest/projected token. |
| `kubernetes.io/dockercfg` | Thông tin đăng nhập registry theo định dạng Docker cũ | `.dockercfg` | Legacy; thường chọn `dockerconfigjson` cho cấu hình hiện đại. |
| `kubernetes.io/dockerconfigjson` | Docker registry authentication | `.dockerconfigjson` | Dùng qua `imagePullSecrets`; dữ liệu là JSON hợp lệ theo cấu trúc config. |
| `kubernetes.io/basic-auth` | Username/password cho ứng dụng hoặc dịch vụ dùng Basic Auth | `username`, `password` | Dữ liệu phải đi cùng bảo vệ đường truyền; type không tự bật HTTP Basic Auth. |
| `kubernetes.io/ssh-auth` | SSH private key | `ssh-privatekey` | Private key rất nhạy cảm; ứng dụng tự triển khai kết nối và xác minh host key. |
| `kubernetes.io/tls` | TLS certificate và private key | `tls.crt`, `tls.key` | Hay dùng với Ingress/controller có hỗ trợ; phải quản lý hết hạn và tương thích key/cert. |
| `bootstrap.kubernetes.io/token` | Bootstrap token khi node tham gia cluster theo quy trình bootstrap | `token-id`, `token-secret` và các trường cấu hình bootstrap | Thường ở namespace `kube-system`; dành cho quản trị cluster, không phải credential của ứng dụng. |

### 2.1. Khi nào chọn `Opaque`?

Chọn `Opaque` khi dữ liệu nhạy cảm **không thuộc hợp đồng định dạng đặc biệt** của các kiểu dựng sẵn, ví dụ API key của ứng dụng, mật khẩu database, signing secret hoặc webhook secret.

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-api-credentials
  namespace: secrets-lab
type: Opaque
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
~~~

**Đây chỉ là giá trị giả** để học cú pháp. Với credential thật, **không** lưu giá trị rõ trong manifest được commit lên Git hoặc đăng lên chat/ticket. Dùng quy trình tạo và đồng bộ bí mật an toàn của tổ chức.

`Opaque` không buộc key phải là `username` hay `api-token`. **Ứng dụng mới là nơi quyết định** key nào phải tồn tại, định dạng giá trị và cách sử dụng.

### 2.2. `kubernetes.io/basic-auth` cho Basic Authentication

Một số ứng dụng cần bộ username/password có ý nghĩa rõ. Kiểu `basic-auth` dùng quy ước `username` và `password`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-basic-auth
  namespace: secrets-lab
type: kubernetes.io/basic-auth
stringData:
  username: "demo-user"
  password: "DEMO_ONLY_NOT_A_REAL_PASSWORD"
~~~

Secret type này **không cấu hình HTTP server hoặc reverse proxy để tự bật authentication**. Chỉ controller/ứng dụng biết đọc Secret mới thực thi Basic Auth. HTTP Basic Authentication gửi thông tin định danh theo cách có thể giải mã từ header; trên đường truyền thực phải có TLS và chính sách truy cập phù hợp.

### 2.3. `kubernetes.io/ssh-auth` cho SSH private key

Kiểu `ssh-auth` dùng key `ssh-privatekey`. Trong vận hành, có thể tạo từ file chứa private key tại đường dẫn đã được bảo vệ:

~~~bash
# Ví dụ cú pháp; KHÔNG thực thi nếu không có private key thử nghiệm được phép dùng.
kubectl -n secrets-lab create secret generic demo-ssh-key \
  --type=kubernetes.io/ssh-auth \
  --from-file=ssh-privatekey=/secure/path/to/test_private_key
~~~

Kubernetes kiểm tra định dạng/khóa ở một mức nhất định theo Secret type nhưng **không thay thế kiểm tra rằng private key hợp lệ, đúng quyền, không bị lộ hoặc khớp server/host key**. SSH host verification vẫn là vấn đề riêng (ví dụ tệp `known_hosts` được quản lý phù hợp).

Không nhúng private key thật trực tiếp vào ví dụ YAML, command line hoặc tài liệu; không dùng Secret như một cách bỏ qua yêu cầu về bảo vệ và luân chuyển khóa.

### 2.4. `kubernetes.io/tls` cho chứng chỉ và khóa riêng TLS

Kiểu `tls` quy ước hai key bắt buộc trong dữ liệu:

- `tls.crt`: chứng chỉ PEM (và chuỗi trung gian nếu controller yêu cầu).
- `tls.key`: private key PEM tương ứng.

Có thể tạo từ các file đã được quản lý:

~~~bash
# Chỉ chạy nếu file được phép sử dụng và cluster/namespace đã xác minh.
kubectl -n secrets-lab create secret tls demo-web-tls \
  --cert=/secure/path/to/tls.crt \
  --key=/secure/path/to/tls.key
~~~

Kubernetes Secret object **không tự động làm cổng 443 phục vụ HTTPS**. Một Ingress controller, gateway, ứng dụng hoặc TLS termination component phải được cấu hình tham chiếu Secret; còn phải kiểm tra tên miền, chuỗi chứng chỉ, thời hạn, thuật toán và private key khớp chứng chỉ. Việc Secret đã tạo thành công **không chứng minh chứng chỉ được browser tin cậy**.

Ví dụ Ingress tham chiếu Secret trong **cùng namespace**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-web
  namespace: secrets-lab
spec:
  ingressClassName: your-controller
  tls:
    - hosts:
        - demo.example.com
      secretName: demo-web-tls
  rules:
    - host: demo.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
~~~

Đây là **cấu trúc minh họa**, không phải một manifest đủ điều kiện triển khai: `ingressClassName`, DNS, controller, Service và chứng chỉ cần tồn tại/thỏa mãn trước. Đừng dùng `demo.example.com` hoặc key thử nghiệm cho production.

### 2.5. `kubernetes.io/dockerconfigjson` để pull image từ private registry

Với registry cần đăng nhập, Secret loại `kubernetes.io/dockerconfigjson` chứa key `.dockerconfigjson`, thường được cấp cho kubelet qua `imagePullSecrets`.

~~~bash
# Cú pháp tạo từ một Docker config JSON thử nghiệm đã được kiểm tra nội dung.
kubectl -n secrets-lab create secret generic demo-registry-auth \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/path/to/config.json
~~~

Ví dụ Pod tham chiếu:

~~~yaml
spec:
  imagePullSecrets:
    - name: demo-registry-auth
  containers:
    - name: app
      image: registry.example.com/team/app:1.0.0
~~~

Secret registry phải tồn tại trong **cùng namespace với Pod**. `imagePullSecrets` cung cấp thông tin để kéo image, **không** có nghĩa dữ liệu registry được mount thành environment variable trong ứng dụng.

**Bảo mật file nguồn:** Docker config có thể chứa credential dạng mã hóa có thể đảo ngược hoặc thông tin đăng nhập nhiều registry. Đừng sao chép nguyên `~/.docker/config.json` vào cluster nếu nó chứa quyền rộng không cần thiết. Một số config chỉ tham chiếu credential helper và không chứa auth inline phù hợp để dùng trực tiếp. Ưu tiên credential pull giới hạn quyền đọc, scope repository rõ, có TTL/rotation.

Kiểu `kubernetes.io/dockercfg` dùng key `.dockercfg` cho định dạng Docker cũ. Chỉ chọn khi công cụ cần định dạng ấy; phần lớn quy trình mới nên dùng `dockerconfigjson`. API kiểm tra JSON ở mức cú pháp theo type, **không tự xác minh credential thật sự được registry chấp nhận**.

### 2.6. `kubernetes.io/service-account-token`: cơ chế legacy, tránh dùng mặc định

Một Secret kiểu `kubernetes.io/service-account-token` được gắn với ServiceAccount thông qua annotation như `kubernetes.io/service-account.name`. Controller có thể điền token và dữ liệu liên quan cho cơ chế token lâu dài/legacy.

**Với workload thông thường, không nên tự tạo loại Secret này.** Kubernetes hiện đại ưu tiên **projected service account token** với TokenRequest: token được gắn theo thời hạn và đối tượng sử dụng, kubelet có thể refresh phù hợp. Nếu cần token cho một tác vụ quản trị có kiểm soát, có thể dùng cơ chế yêu cầu token tạm thời:

~~~bash
# Lệnh sẽ in credential nhạy cảm ra stdout; chỉ chạy theo quy trình được phép.
kubectl -n secrets-lab create token demo-service-account --duration=10m
~~~

`demo-service-account` phải tồn tại và người gọi phải có quyền thích hợp. `--duration` là thời hạn được yêu cầu; thời hạn thực tế chịu chính sách của API server. Không dán token vào log, chat hoặc ticket và không coi việc có token là đã có RBAC mong muốn.

Đối với Pod không cần gọi Kubernetes API, nên xem xét:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

Đối với Pod cần API, thiết kế ServiceAccount riêng có quyền RBAC tối thiểu, ưu tiên token ngắn hạn/rotation thay vì phát token tĩnh lâu dài.

### 2.7. `bootstrap.kubernetes.io/token`: dùng cho quản trị cluster

Kiểu `bootstrap.kubernetes.io/token` phục vụ cơ chế **bootstrap token** khi node đăng ký với control plane qua luồng bootstrap được cấu hình. Đây không phải Secret cấp API key cho ứng dụng.

Nó thường có tên theo định dạng `bootstrap-token-<token-id>` và được quản lý trong `kube-system` với các trường như `token-id`, `token-secret`, `expiration` và các cờ `usage-bootstrap-...`. Cách dùng thực tế phụ thuộc chính sách bootstrap và công cụ quản trị cluster như kubeadm.

Không tạo, chỉnh hoặc xóa bootstrap token trong cluster đang vận hành chỉ để thử kiểu Secret. Sai sót có thể ảnh hưởng quy trình node join và quyền xác thực.

### 2.8. Secret type tùy chỉnh

Kubernetes cũng cho phép giá trị `type` tùy chỉnh, ví dụ `secrets.example.com/vendor-credential`. Khi ấy các key dữ liệu và ý nghĩa do **controller/ứng dụng** của tổ chức định nghĩa; API core không tự hiểu định dạng tùy chỉnh như một kiểu dựng sẵn.

Nếu controller yêu cầu một type cụ thể, đừng thay bằng `Opaque` chỉ vì nhìn thấy dữ liệu bên trong tương tự: controller có thể chọn Secret dựa vào `type` hoặc yêu cầu các key riêng.

## 3. Chọn loại Secret theo trường hợp sử dụng

| Nhu cầu | Nên cân nhắc | Dữ liệu cần kiểm soát | Khi nào cân nhắc lựa chọn khác |
|---|---|---|---|
| Mật khẩu database / API token của ứng dụng | `Opaque` | Key do ứng dụng quy định, ví dụ `db-password` | Nếu có workload identity hoặc dynamic secret có TTL ngắn, có thể không cần lưu credential tĩnh lâu dài. |
| Username/password theo giao thức Basic Auth | `kubernetes.io/basic-auth` | `username` và `password` | Một ứng dụng có hợp đồng riêng có thể dùng `Opaque` nếu không tiêu thụ type này. |
| Chứng chỉ TLS và private key | `kubernetes.io/tls` | `tls.crt`, `tls.key` | Dịch vụ quản lý chứng chỉ/operator có thể tự cấp và rotate Secret theo quy trình. |
| SSH private key | `kubernetes.io/ssh-auth` | `ssh-privatekey` | Ưu tiên identity/token ngắn hạn hoặc cơ chế không cần private key nếu hỗ trợ. |
| Kéo image từ registry riêng | `kubernetes.io/dockerconfigjson` | `.dockerconfigjson` | Registry có node/workload identity hoặc credential provider phù hợp có thể tránh Secret tĩnh. |
| Tương thích Docker config cũ | `kubernetes.io/dockercfg` | `.dockercfg` | Với cấu hình mới nên chuyển sang dockerconfigjson khi có thể. |
| Workload gọi Kubernetes API | Projected ServiceAccount token (không cần tự tạo legacy Secret) | Token ngắn hạn do hệ thống cấp | Chỉ dùng legacy service-account-token Secret khi có yêu cầu tương thích và kiểm soát rõ. |
| Node bootstrap | `bootstrap.kubernetes.io/token` | Token bootstrap và metadata tham gia cluster | Chỉ dành cho cluster administrator và quy trình bootstrap được phê duyệt. |
| Cấu hình không nhạy cảm | **ConfigMap**, không phải Secret | Feature flag, URL không có credential | Nếu giá trị chứa password/token, chuyển sang Secret hoặc nguồn bí mật phù hợp. |

**Nguyên tắc:** chọn theo **người tiêu thụ dữ liệu** và mức nhạy cảm, không chỉ dựa vào tên gọi. Kiểu TLS không thay thế việc kiểm tra certificate chain; kiểu Docker config không tự bảo đảm pull image; kiểu basic-auth không tự bật xác thực tại ứng dụng.

## 4. `data`, `stringData` và Base64: đọc đúng trước khi lưu

### 4.1. `data` là byte được biểu diễn bằng Base64

Trong YAML/JSON của Kubernetes Secret, `data` là map key → byte string; ở biểu diễn JSON/YAML, giá trị được mã hóa Base64:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-encoded
  namespace: secrets-lab
type: Opaque
data:
  message: ZGVtby1vbmx5
~~~

`ZGVtby1vbmx5` là Base64 của chuỗi **`demo-only`**. Bất kỳ ai có giá trị Base64 đều có thể giải mã. Vì vậy:

- **Base64 là encoding, không phải encryption**, không có khóa giải mã hay cơ chế bảo mật.
- File YAML chứa `data` Base64 của mật khẩu thật vẫn là **chứa mật khẩu** xét về rủi ro lộ lọt.
- Câu lệnh `kubectl get secret ... -o yaml/json` có thể lộ các giá trị này; `kubectl describe secret` thường chỉ hiển thị tên key và kích thước, an toàn hơn cho quan sát thông thường, nhưng vẫn phải kiểm soát metadata.

### 4.2. `stringData` cho đầu vào là chuỗi

`stringData` cho phép viết giá trị dạng chuỗi, API server chuyển thành `data` khi lưu:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-strings
  namespace: secrets-lab
type: Opaque
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
~~~

Khi đọc lại đối tượng live, bạn thường thấy dữ liệu ở `data` dạng Base64; `stringData` là trường **write-only** dùng để nhập liệu. Nếu cùng một key xuất hiện ở cả `data` và `stringData` lúc tạo/cập nhật, giá trị từ `stringData` có ưu tiên khi tổng hợp.

**Cảnh báo với server-side apply:** `stringData` **không hoạt động tốt với cơ chế server-side apply/field ownership** vì không được lưu như trường thông thường. Trong workflow GitOps/SSA, cần xem hướng dẫn của công cụ quản lý Secret và cân nhắc cơ chế cấp phát từ bên ngoài thay vì lưu plaintext trong Git.

### 4.3. Quy tắc key, kích thước và namespace

- Key dưới `data`/`stringData` dùng ký tự chữ, số, `-`, `_`, `.`; với `envFrom`, tên nào không hợp lệ theo quy tắc environment variable có thể bị bỏ qua.
- Một Secret có kích thước dữ liệu bị giới hạn, thông thường **tối đa 1 MiB**. Secret không phải nơi lưu bản sao database, file media hay certificate bundle lớn tùy tiện.
- Secret là tài nguyên **namespaced**. Pod và Secret được tham chiếu theo cơ chế Pod thông thường nằm **cùng namespace**; không giả định Pod có thể mount trực tiếp Secret từ namespace khác chỉ qua trường tên.
- Tên Secret và key là dữ liệu cấu hình, không nên chứa chính credential hoặc thông tin cá nhân nhạy cảm.
- Tạo quá nhiều Secret rất lớn cũng có chi phí bộ nhớ và API, nhất là khi có nhiều Pod/volume cần đồng bộ dữ liệu.

### 4.4. Đừng nhầm `type` với cách dữ liệu được bảo vệ

Kiểu `Opaque`, `tls`, `basic-auth` đều lưu dữ liệu qua cùng cơ chế Secret của Kubernetes. `type` giúp chọn **cấu trúc và hợp đồng tiêu thụ**, không quyết định “mã hóa mạnh hơn”. Secret type khác nhau có thể có **kiểm tra các key bắt buộc** khác nhau, nhưng không bảo đảm dữ liệu bên trong thực sự hợp lệ với hệ thống đích.

## 5. Đưa Secret vào Pod: env, volume và imagePullSecrets

### 5.1. Tham chiếu một key qua environment variable

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-env-consumer
  namespace: secrets-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "test -n \"$DEMO_TOKEN\" && echo 'token is present' && sleep 3600"]
      env:
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-strings
              key: api-token
~~~

Khi container khởi động, kubelet đưa giá trị `api-token` thành environment variable `DEMO_TOKEN`. **Không in `$DEMO_TOKEN` ra log**. Giá trị đưa qua env có thể lộ qua chính tiến trình, crash report, debug shell hoặc cơ chế quan sát với quyền cao.

**Cập nhật Secret không tự đổi environment variable của một container đang chạy.** Phải chủ động cho ứng dụng/Pod khởi động lại theo quy trình rollout nếu muốn nhận env mới. Ngoài ra, không nhầm thay `Secret.data` với thay `Deployment.spec.template`: Kubernetes không tự tạo revision Deployment chỉ vì Secret đã đổi.

### 5.2. `envFrom` nạp nhiều key nhưng phải kiểm soát tên

~~~yaml
envFrom:
  - secretRef:
      name: demo-strings
~~~

`envFrom` nạp những key phù hợp làm tên environment variable; nếu key không hợp lệ cho tên biến môi trường theo quy tắc áp dụng, kubelet có thể bỏ qua key đó và tạo Event. Với tên như `api-token` có dấu `-`, **không nên dùng `envFrom` khi muốn chắc chắn tạo `DEMO_TOKEN`**. Dùng `env[].valueFrom.secretKeyRef` để đặt tên biến rõ ràng.

Nạp toàn bộ Secret còn tăng phạm vi dữ liệu mà container nhìn thấy; hãy chỉ chuyển những key nó cần.

### 5.3. Mount Secret thành file

~~~yaml
spec:
  volumes:
    - name: app-credentials
      secret:
        secretName: demo-strings
        items:
          - key: api-token
            path: token
        defaultMode: 0400
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "test -s /run/credentials/token && echo 'token file exists' && sleep 3600"]
      volumeMounts:
        - name: app-credentials
          mountPath: /run/credentials
          readOnly: true
~~~

Kubelet cung cấp các key đã chọn thành file trong Secret volume. `defaultMode: 0400` minh họa chế độ chỉ owner đọc theo semantics filesystem; quyền thực tế còn phụ thuộc user/group, fsGroup, chính sách bảo mật và container runtime.

**Điểm cần nhớ khi rotation:**

- Với Secret volume được mount thông thường, kubelet có cơ chế cập nhật dữ liệu **theo thời gian**, không đồng bộ tức thì. Ứng dụng còn phải **đọc lại file** hoặc reload cấu hình để nhận giá trị mới.
- Secret dùng trong volume với `subPath` **không nhận cập nhật tự động** theo cơ chế Secret volume thông thường.
- Khi Secret được đánh dấu `immutable`, không thể sửa `data`; rotation thường phải tạo Secret mới và đổi reference.
- Nếu ứng dụng giữ file descriptor cũ hoặc cache credential, dù file mới xuất hiện, tiến trình vẫn có thể dùng giá trị cũ.

### 5.4. Secret để kéo image

`imagePullSecrets` nằm ở **Pod spec** (hoặc có thể được thiết lập qua ServiceAccount để Pod sử dụng theo cơ chế tương ứng). Kubelet dùng credential này để xác thực với registry khi cần kéo image.

~~~yaml
spec:
  imagePullSecrets:
    - name: demo-registry-auth
  containers:
    - name: app
      image: registry.example.com/team/app:1.0.0
~~~

Không trộn `imagePullSecrets` với `env` hay `volumeMounts`: cái đầu là credential phục vụ **image pulling**, hai cách sau cấp dữ liệu cho tiến trình ứng dụng. Khi `ImagePullBackOff`, phải điều tra registry, image, token scope, network/TLS và Events, không mặc định lỗi Pod application.

### 5.5. Tính tùy chọn và lỗi thiếu key

Nếu Pod tham chiếu Secret hoặc một key bắt buộc nhưng không tồn tại, container có thể không được tạo đúng cách; Events sẽ cho biết lý do (ví dụ cấu hình thiếu). Cờ `optional: true` ở những vị trí được hỗ trợ có thể cho phép thiếu Secret/key, nhưng **không nên dùng** để che một credential thật sự bắt buộc cho startup.

Đối với Secret được cập nhật sau khi Pod chạy, không có bảo đảm mọi controller bên ngoài (Ingress, CSI, operator) tự reload giống Secret volume. Luôn đọc tài liệu của **thành phần tiêu thụ**.

## 6. Mô hình bảo mật: ai có thể nhìn thấy dữ liệu?

### 6.1. Đọc Secret là đọc credential

Secret chứa dữ liệu nhạy cảm ở dạng có thể khôi phục; người hoặc service account có quyền `get`/`list` Secret trong namespace thường có thể truy xuất các giá trị đó. **List permission** còn có thể lộ nhiều Secret cùng lúc. Không coi quy tắc đặt tên Secret hay Base64 là một lớp bảo vệ.

~~~bash
# Lệnh xem quyền, không hiển thị dữ liệu của Secret
kubectl auth can-i get secrets -n secrets-lab
kubectl auth can-i list secrets -n secrets-lab
kubectl auth can-i create pods -n secrets-lab
kubectl auth can-i update secrets -n secrets-lab
~~~

Khi RBAC cho phép tạo Pod trong namespace, một tác nhân có thể có cách **gián tiếp** tiếp cận Secret của namespace đó bằng cách tạo Pod tham chiếu Secret, ngay cả khi tác nhân không có quyền đọc Secret trực tiếp, tùy admission/security policy đang áp dụng. Vì vậy chỉ hạn chế `get secrets` mà cấp quyền tạo Pod tùy ý **chưa đủ** để tạo ranh giới bí mật mạnh.

Áp dụng:

- Namespace tách theo miền tin cậy phù hợp, không chỉ theo tên ứng dụng.
- ServiceAccount riêng cho workload, quyền tối thiểu; nhiều ứng dụng **không cần quyền API để dùng Secret đã mount**.
- Kiểm soát cả quyền `create/patch/update pods` và quyền sửa Deployment/StatefulSet, vì Pod template có thể được dùng để tham chiếu Secret.
- Admission policy và các kiểm soát cluster giúp giới hạn image, runtime, namespace, mount, service account và truy cập mạng.
- Bảo vệ `kubectl exec`/ephemeral debug containers, vì người có quyền gắn vào container hoặc chạy lệnh phù hợp có thể đọc môi trường và file đã mount.

### 6.2. Encryption at rest: khác Base64

Kubernetes có cơ chế **encryption at rest** cho dữ liệu API được hỗ trợ, bao gồm Secret, khi quản trị viên cấu hình phù hợp. Trong cluster chưa bật cơ chế đó, Secret có thể được lưu ở etcd mà không được mã hóa ở tầng lưu trữ Kubernetes. Hệ thống cần xem xét:

1. EncryptionConfiguration và cơ chế mã hóa do API server hỗ trợ.
2. Envelope encryption/KMS khi yêu cầu quản lý khóa tập trung.
3. Quyền truy cập vào etcd, snapshot/backup, disk và hạ tầng control plane.
4. Rotation của khóa mã hóa và quy trình re-encrypt theo chính sách.
5. Audit truy cập API và bảo vệ log để không lưu credential ngoài ý muốn.

Mã hóa at rest bảo vệ dữ liệu khi lưu **trong phạm vi thiết kế**, không biến dữ liệu thành không thể đọc với những chủ thể có quyền API hợp lệ. Kubelet/container vẫn phải nhận được giá trị rõ để sử dụng.

### 6.3. Node và ứng dụng vẫn là bề mặt tấn công

Khi Pod cần Secret, kubelet trên node có cơ chế lấy và cung cấp dữ liệu cho Pod đó. Secret volume được hỗ trợ bằng cơ chế lưu trữ tạm trên node (thường RAM-backed), nhưng kẻ tấn công có quyền đặc quyền trên node hoặc quyền truy cập vào tiến trình vẫn có thể đọc dữ liệu phù hợp.

Một số rủi ro:

| Đường lộ lọt | Ví dụ | Biện pháp |
|---|---|---|
| Source control | Commit YAML `stringData.password` thật | Dùng hệ thống cấp phát bí mật/secret scanning, không lưu plaintext trong Git. |
| Terminal và CI | `--from-literal=password=...` được lưu shell history, process args hoặc pipeline logs | Ưu tiên file protected/stdin hoặc tích hợp vault/CI secret store; không bật shell trace. |
| Log ứng dụng | In tất cả env để debug | Redact/không log credential, kiểm tra framework và lỗi exception. |
| Container debug | Người có quyền exec đọc env hoặc Secret volume | RBAC tối thiểu, admission/runtime policy, audit và giới hạn debug. |
| Node | Process đặc quyền đọc memory/mount | Cứng hóa node, giới hạn privileged/hostPath, kiểm soát root và kubelet access. |
| API/etcd backup | Secret trích qua `get -o yaml` hoặc snapshot | Mã hóa at rest, bảo vệ backup, giới hạn quyền đọc và audit. |
| File tạo tạm | Copy PEM/private key vào thư mục chung | Tệp nguồn giới hạn quyền, dọn an toàn, không đóng gói vào image. |

**Không dùng Secret như cơ chế truyền dữ liệu tùy ý giữa các nhóm không tin cậy trong cùng namespace.** Namespace/RBAC/Pod access cần được thiết kế đồng bộ với mức nhạy cảm của dữ liệu.

## 7. Vòng đời: tạo, cập nhật, rotate và thu hồi

Secret thường không tồn tại độc lập mà gắn với **vòng đời credential** tại một hệ thống nguồn:

~~~mermaid
flowchart LR
    A["Cấp credential<br/>phạm vi và TTL"]
    B["Đưa vào cluster<br/>quy trình an toàn"]
    C["Pod/controller<br/>dùng Secret"]
    D["Xoay vòng<br/>cấp phiên bản mới"]
    E["Xác minh workload<br/>đã dùng phiên bản mới"]
    F["Thu hồi credential cũ<br/>sau thời gian chuyển tiếp"]
    A --> B --> C --> D --> E --> F
~~~

### 7.1. Đổi dữ liệu Secret không có nghĩa mọi ứng dụng đã nhận giá trị mới

| Cách tiêu thụ | Khi Secret được cập nhật | Việc cần làm |
|---|---|---|
| `env.valueFrom.secretKeyRef` | Environment variable hiện có của container **không tự thay đổi** | Rollout/restart Pod có kiểm soát hoặc cơ chế tự lấy credential khác. |
| `envFrom.secretRef` | Tương tự env: giá trị đã nạp không đổi cho tiến trình đang chạy | Thay thế/restart Pod theo chiến lược có kiểm soát. |
| Secret volume thông thường | Kubelet có thể cập nhật file **sau một độ trễ** | Ứng dụng phải đọc lại hoặc reload file; kiểm tra propagation. |
| Secret volume dùng `subPath` | Không nhận cập nhật động như volume mount bình thường | Tránh subPath nếu cần rotation tự động; thay Pod khi cần. |
| `imagePullSecrets` | Dùng khi cần pull image/đăng nhập registry | Kiểm tra lần pull mới và cấp quyền registry; Pod đang chạy không cần pull lại chỉ vì Secret đổi. |
| TLS Secret dùng bởi Ingress/controller | Phụ thuộc khả năng watch/reload của controller | Kiểm tra tài liệu controller, chứng chỉ đang phục vụ thực tế và thời điểm hết hạn. |
| Projected service account token | Kubelet có thể refresh token khi cần theo cơ chế TokenRequest | Ứng dụng/client phải đọc lại token đúng cách; không giữ token quá hạn trong cache. |

Đừng chỉ nhìn `kubectl get secret` để kết luận rotation thành công. Cần kiểm tra **nguồn credential**, **Pod/ứng dụng thực tế** và **thời điểm thu hồi khóa cũ**. Nếu thu hồi quá sớm, những Pod chưa reload có thể ngừng hoạt động; nếu thu hồi quá muộn, khóa cũ vẫn là một bề mặt rủi ro.

### 7.2. `immutable: true`

Với Secret có dữ liệu **không cần thay đổi** trong vòng đời, có thể dùng:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-immutable-v1
  namespace: secrets-lab
type: Opaque
immutable: true
stringData:
  token: "DEMO_ONLY_IMMUTABLE_V1"
~~~

Khi `immutable: true` được thiết lập, dữ liệu Secret không thể được sửa tại chỗ; cũng không thể chỉ đổi lại `immutable` thành `false` để bỏ ràng buộc. Với rotation, tạo **Secret mới có tên khác** (ví dụ `demo-immutable-v2`), cập nhật các reference của Pod/Deployment và rollout có kiểm soát.

Không mặc định xóa rồi tạo lại **cùng tên** sẽ tự cập nhật mọi container/volume đang dùng một Secret immutable cũ. Kubelet và Pod đã tồn tại có thể tiếp tục dùng dữ liệu cũ; cần kế hoạch thay Pod. Tính immutable có thể giảm một số chi phí watch và tránh sửa nhầm, nhưng không thay quản trị credential.

### 7.3. Giảm thời gian sống của credential

Khi có thể, ưu tiên:

- Workload identity/federation thay vì lưu access key lâu dài.
- Credential chỉ có quyền cần thiết, scope theo dịch vụ và môi trường.
- Token ngắn hạn được refresh tự động, có đường thu hồi/đối soát.
- Cơ chế Secret manager/KMS và controller được quản trị để đồng bộ dữ liệu vào Kubernetes khi thực sự cần.
- Image pull credential read-only theo registry/repository.

**External Secrets Operator**, **Secrets Store CSI Driver**, **Sealed Secrets** và các giải pháp tương tự là các **thành phần bổ sung**, không phải cách mọi cluster Kubernetes mặc định hoạt động. Chúng có các đặc tính bảo mật khác nhau; ví dụ có giải pháp đồng bộ thành **Kubernetes Secret** còn giải pháp khác mount trực tiếp từ kho bí mật ngoài. Phải hiểu điểm lưu plaintext, quyền provider, quy trình rotation và xử lý mất kết nối.

## 8. Thực hành an toàn: Secret giả và Pod tiêu thụ

**Mục tiêu:** tạo một Secret kiểu `Opaque` với **dữ liệu giả**, cho một Pod đọc qua env và file, quan sát cấu trúc mà không in credential. Không sử dụng password, token, chứng chỉ hoặc registry credential thật.

**Chuẩn bị:** có cluster lab (kind, minikube hoặc cluster thử nghiệm được cấp), `kubectl`, kubeconfig đúng, quyền tạo namespace, Secret và Pod. Nếu không có quyền tạo namespace, sử dụng namespace lab được cấp **sau khi** điều chỉnh tất cả manifest/lệnh; không lấy namespace production làm nơi học.

### Bước 1 — Xác minh context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Nếu context đúng cluster thử nghiệm và được phép, tạo namespace riêng:

~~~bash
kubectl create namespace secrets-lab
kubectl auth can-i create secrets -n secrets-lab
kubectl auth can-i create pods -n secrets-lab
~~~

**Dừng trước khi ghi** nếu thấy context sai hoặc chính sách không cho phép. `kubectl auth can-i` chỉ đánh giá quyền được mô tả; admission policy, quota hoặc cấu hình cluster vẫn có thể từ chối thao tác.

### Bước 2 — Tạo Secret chỉ chứa giá trị giả

Lưu thành file `lab-secret.yaml` trên máy lab:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: secrets-lab
  labels:
    purpose: training
type: Opaque
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
~~~

Xem trước và áp dụng:

~~~bash
kubectl apply --dry-run=server -f lab-secret.yaml
kubectl apply -f lab-secret.yaml
kubectl -n secrets-lab get secrets
kubectl -n secrets-lab describe secret lab-credentials
~~~

Đọc `Type`, `Data`, tên key và kích thước trong `describe`; đừng xuất toàn bộ Secret ra terminal vì các lệnh như `get -o yaml` sẽ chứa dữ liệu Base64 có thể giải mã. Vì ở lab chỉ có giá trị giả, bạn có thể học định dạng mà không gây lộ credential thật.

### Bước 3 — Tạo Pod đọc Secret qua hai cơ chế

Lưu thành `lab-pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-consumer
  namespace: secrets-lab
  labels:
    app: demo-consumer
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          test -n "$DEMO_USER"
          test -n "$DEMO_TOKEN"
          test -s /run/credentials/token
          echo "PASS: env and mounted secret file exist; values not printed"
          sleep 120
      env:
        - name: DEMO_USER
          valueFrom:
            secretKeyRef:
              name: lab-credentials
              key: username
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: lab-credentials
              key: api-token
      volumeMounts:
        - name: credential-files
          mountPath: /run/credentials
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: credential-files
      secret:
        secretName: lab-credentials
        items:
          - key: api-token
            path: token
~~~

Pod dùng `DEMO_USER`/`DEMO_TOKEN` từ `secretKeyRef` và mount cùng key `api-token` dưới dạng file `/run/credentials/token`. Script chỉ kiểm tra **sự tồn tại**, không log nội dung. `automountServiceAccountToken: false` tránh tự cấp token Kubernetes API không cần thiết cho Pod lab.

~~~bash
kubectl apply --dry-run=server -f lab-pod.yaml
kubectl apply -f lab-pod.yaml
kubectl -n secrets-lab get pod demo-consumer -o wide
kubectl -n secrets-lab wait --for=condition=Ready pod/demo-consumer --timeout=120s
kubectl -n secrets-lab logs pod/demo-consumer -c app
~~~

Kết quả mong đợi khi Pod chạy và script kiểm tra thành công:

~~~text
PASS: env and mounted secret file exist; values not printed
~~~

Trong ví dụ Pod ngủ khoảng hai phút rồi exit `0`; nếu đọc log hoặc `wait` sau khi nó đã hoàn tất, condition Ready có thể không còn phù hợp để quan sát. Khi đó xem `status.containerStatuses` và logs thay vì chạy lại toàn bộ. Nếu Pod Pending, ContainerCreating hoặc có lỗi mount, dùng `describe pod` và Events.

### Bước 4 — Chẩn đoán thiếu Secret/key mà không lộ nội dung

Các lệnh an toàn hơn để điều tra cấu trúc:

~~~bash
kubectl -n secrets-lab describe secret lab-credentials
kubectl -n secrets-lab describe pod demo-consumer
kubectl -n secrets-lab get events --sort-by=.lastTimestamp
kubectl -n secrets-lab get pod demo-consumer -o wide
~~~

Nếu `secretKeyRef.key` trong Pod không trùng tên key của Secret, container có thể chưa được khởi động vì không lấy được cấu hình. Nếu Secret nằm ở namespace khác, reference bằng tên không tự đi qua namespace ấy. Nếu key tồn tại nhưng script vẫn lỗi, kiểm tra path mount, chế độ file, environment variable name và script, **không in credential thật để debug**.

### Bước 5 — Xem khác biệt giữa env và volume khi rotation

Với **giá trị giả của lab**, bạn có thể sửa `lab-secret.yaml` thành:

~~~yaml
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_ROTATED_V2"
~~~

Đây là **trích đoạn cần thay bên trong Secret hiện có**, không phải một manifest độc lập. Sau đó chạy:

~~~bash
kubectl apply -f lab-secret.yaml
kubectl -n secrets-lab describe secret lab-credentials
~~~

Nếu Pod vẫn chạy, Secret volume thông thường có thể được kubelet làm mới sau một khoảng trễ, còn biến môi trường `DEMO_TOKEN` đã nhận khi container khởi động **không tự đổi**. Bài lab không yêu cầu in hoặc so sánh giá trị; hãy hiểu hành vi theo cơ chế. Với ứng dụng thật, phải có probe/metric hoặc khả năng kiểm tra phiên bản credential không làm lộ giá trị.

Do `stringData` là trường write-only và không hoạt động tốt với SSA, quy trình rotation production cần tuân theo công cụ quản lý cấu hình của tổ chức. Không biến ví dụ lab thành cách lưu plaintext thật trong Git.

### Bước 6 — Dọn dẹp

Xác nhận lại context và namespace trước khi xóa:

~~~bash
kubectl config current-context
kubectl -n secrets-lab get pods,secrets
~~~

Chỉ nếu `secrets-lab` do bạn tạo riêng cho bài học và **không có dữ liệu/workload của người khác**:

~~~bash
kubectl delete namespace secrets-lab
~~~

Xóa namespace sẽ yêu cầu xóa toàn bộ tài nguyên namespaced bên trong. Với credential thật, xóa Secret khỏi cluster **không thay thế việc thu hồi credential ở nguồn** nếu khóa đã từng được sử dụng hoặc có nguy cơ lộ.

## 9. Chẩn đoán theo kiểu Secret và đường tiêu thụ

| Dấu hiệu | Nguyên nhân cần nghĩ tới | Hướng xác minh |
|---|---|---|
| API từ chối Secret TLS | Thiếu `tls.crt` hoặc `tls.key`, dữ liệu sai cấu trúc | Kiểm tra keys và kiểu, xác minh file cert/key trước khi tạo. |
| Ingress vẫn không phục vụ HTTPS | Secret sai namespace/tên, controller không đọc được, DNS hoặc chứng chỉ không phù hợp | `describe ingress`, Events và log controller được cấp quyền. |
| Pod `ImagePullBackOff` dù đã tạo registry Secret | Secret sai namespace, `imagePullSecrets` chưa tham chiếu, auth/token scope lỗi, registry inaccessible | `describe pod`, `ServiceAccount`, tên image, registry và network. |
| Pod không tạo container vì thiếu key | `secretKeyRef`/Secret volume tham chiếu key không tồn tại hoặc Secret chưa tạo | `describe pod`, `describe secret`, kiểm tra tên/namespace. |
| Secret đã đổi nhưng ứng dụng vẫn dùng mật khẩu cũ | Env không tự refresh, ứng dụng cache credential hoặc mount `subPath` | Đường tiêu thụ, lịch rollout, cơ chế reload của ứng dụng. |
| Secret volume đã cập nhật mà TLS endpoint vẫn cũ | Controller không tự reload hoặc giữ TLS session/config cũ | Kiểm tra tài liệu controller, chứng chỉ đang phục vụ và trạng thái reconciliation. |
| ServiceAccount token hết hạn | Ứng dụng cache token, token TTL/audience không phù hợp | Kiểm tra projected token, client reload và RBAC, không chuyển sang token legacy lâu dài tùy tiện. |
| Secret được tạo nhưng ứng dụng Unauthorized | Credential không đúng, bị thu hồi hoặc scope thiếu | Xác minh credential ở nguồn và chính sách quyền; type chỉ mô tả dữ liệu. |
| `Forbidden` khi đọc Secret | RBAC không cho phép verb/resource/namespace | `kubectl auth can-i` với đúng context, ServiceAccount và namespace. |
| `data` hiển thị Base64 gây hiểu nhầm “đã mã hóa” | Base64 chỉ là biểu diễn byte | Không xem đó là bảo mật; rà lại RBAC và encryption at rest. |
| Secret bị ghi đè sau khi patch | GitOps/operator/ExternalSecret controller đang reconcile | Xem nguồn quản lý, field ownership, policy và quá trình sync. |
| Không thể sửa Secret có `immutable: true` | Dữ liệu được khóa bất biến | Cấp Secret tên mới, đổi Pod reference và rollout. |
| Secret quá lớn hoặc quota vượt ngưỡng | Kích thước Secret > giới hạn, giới hạn namespace | Dùng hệ thống lưu trữ/cấu hình khác cho file lớn, giảm phạm vi dữ liệu. |

### Quy trình khắc phục có kiểm soát

1. **Xác định context và namespace**, không lấy credential ở môi trường khác để thử.
2. **Xác định consumer**: Pod env, volume, registry pull, Ingress TLS hay controller ngoài.
3. **Kiểm tra type/key/reference**, tập trung vào cấu trúc, không xuất nội dung nhạy cảm.
4. **Kiểm tra quyền**: RBAC, ServiceAccount, policy và kết nối tới secret manager/registry.
5. **Kiểm tra vòng đời**: Secret đã rotate, Pod đã restart/reload, controller có watch và xử lý thay đổi không.
6. **Kiểm tra lỗi thực**: Events, Pod conditions, log ứng dụng đã redact và metric.
7. **Phục hồi theo nguồn quản lý**, tránh sửa live nhiều lần trong lúc GitOps/Helm/operator đồng bộ lại.

## 10. Các nguyên tắc lựa chọn và quản trị Secret

### Checklist trước khi triển khai

- [ ] Phân loại dữ liệu: thật sự nhạy cảm hay chỉ là cấu hình thông thường.
- [ ] Chọn `type` đúng hợp đồng tiêu thụ: `Opaque`, `tls`, `dockerconfigjson`, `basic-auth`, `ssh-auth` hoặc cơ chế token chuyên dụng.
- [ ] Dùng đúng key bắt buộc; kiểm tra certificate, private key, Docker config, token format **tại nguồn**.
- [ ] Không lưu plaintext credential hoặc Base64 của credential thật trong Git, code, image, ticket và pipeline logs.
- [ ] Xác định namespace, ServiceAccount và RBAC tối thiểu; kiểm soát cả người có quyền tạo Pod/Deployment.
- [ ] Kiểm tra encryption at rest, KMS và bảo vệ etcd backup theo chính sách hạ tầng.
- [ ] Chỉ cấp đúng key cho đúng container, hạn chế `envFrom` không cần thiết.
- [ ] Biết ứng dụng nhận Secret qua env, volume, image pull hay controller và cách nó nạp lại dữ liệu.
- [ ] Có kế hoạch rotation và thời điểm thu hồi khóa cũ; kiểm thử trên staging trước khi áp dụng.
- [ ] Nếu dùng `immutable`, tạo tên Secret có version và có quy trình đổi reference.
- [ ] Ưu tiên credential ngắn hạn/workload identity khi khả thi.
- [ ] Có metric/cảnh báo chứng chỉ sắp hết hạn, auth failure, đồng bộ Secret lỗi và Secret không được dùng.
- [ ] Kiểm soát quyền debug/log và không để credential xuất hiện trong output của lệnh hỗ trợ.

### So sánh những lựa chọn thường gặp

| Hoàn cảnh | Cách ưu tiên |
|---|---|
| Ứng dụng cần một token bí mật tĩnh nhỏ trong cluster lab | `Opaque` với key ứng dụng xác định; chỉ dùng token giả cho học tập. |
| Production cần credential có rotation tự động | Secret manager và controller/CSI/workload identity phù hợp; kiểm tra ranh giới plaintext. |
| Pod cần gọi Kubernetes API | ServiceAccount + RBAC tối thiểu + projected token ngắn hạn, không tạo legacy token tĩnh khi không cần. |
| Private registry pull | Registry auth Secret `dockerconfigjson` hoặc credential provider/identity được hỗ trợ; quyền chỉ đọc. |
| TLS termination | `kubernetes.io/tls` và controller được cấu hình; thiết lập cấp/renew cert phù hợp. |
| Giá trị cấu hình công khai | ConfigMap hoặc cấu hình ứng dụng, không tăng Secret vô ích. |

**Điểm trọng tâm:** Secret type giải quyết **định dạng và cách nhận biết dữ liệu**, còn bảo mật thực tế cần hệ thống kiểm soát cấp phát, lưu, đọc, rotate và thu hồi.

## 11. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`data` Base64 nghĩa là đã được mã hóa an toàn.” | Base64 chỉ encoding và có thể giải mã không cần khóa. |
| “Secret an toàn tuyệt đối hơn ConfigMap mà không cần cấu hình thêm.” | Secret cần RBAC, encryption at rest, bảo vệ node và workflow. |
| “Dùng type TLS là Kubernetes tự bật HTTPS.” | Cần Ingress/controller/ứng dụng tham chiếu và TLS cert hợp lệ. |
| “`imagePullSecrets` cung cấp token đăng nhập cho app.” | Nó phục vụ image pulling; env/volume là luồng riêng. |
| “Secret của namespace A có thể mount trực tiếp vào Pod namespace B.” | Pod và Secret thường phải cùng namespace; không có đường dẫn cross-namespace trực tiếp trong Pod spec. |
| “Đổi Secret là mọi Pod nhận giá trị mới ngay.” | Env cần container restart; volume có độ trễ; ứng dụng/controller phải reload. |
| “`stringData` nên dùng mặc định trong mọi GitOps server-side apply.” | `stringData` write-only và có hạn chế với SSA; không lưu credential thật trong Git. |
| “Tạo Secret là đăng nhập registry/TLS chắc chắn thành công.” | Kubelet/controller vẫn cần network, scope, format và hợp đồng tiêu thụ đúng. |
| “Cứ tạo service-account-token Secret để workload gọi API.” | Ưu tiên projected token/TokenRequest ngắn hạn theo cơ chế hiện đại. |
| “`immutable: true` giúp credential rotate dễ hơn.” | Dữ liệu bị khóa, thường phải tạo Secret mới và đổi reference. |
| “Không có `get secret` thì không ai đọc Secret được.” | Chủ thể có quyền tạo Pod/Pod template trong namespace có thể truy cập gián tiếp tùy policy. |
| “Xóa Secret khỏi cluster cũng thu hồi credential ở nguồn.” | Phải revoke/rotate credential tại hệ thống cấp phát. |

## 12. Câu hỏi tự kiểm tra

1. Khi nào nên dùng ConfigMap thay Secret, và một URL kết nối database chứa password thuộc loại nào?
2. Phân biệt `Opaque`, `kubernetes.io/basic-auth` và `kubernetes.io/tls` theo cách consumer hiểu dữ liệu.
3. Vì sao `ZGVtby1vbmx5` không phải một dạng encryption? Nếu file manifest chứa Base64 của token thật bị lộ, rủi ro là gì?
4. `stringData` khác `data` thế nào về nhập liệu, lưu trữ và server-side apply?
5. Với private registry, vì sao `imagePullSecrets` có mục đích khác `env.valueFrom.secretKeyRef`?
6. Secret có `api-token`; khi nào nên dùng `env` với tên biến `DEMO_TOKEN` thay vì `envFrom`?
7. Vì sao Kubernetes hiện đại ưu tiên projected ServiceAccount token hơn tạo Secret legacy `kubernetes.io/service-account-token`?
8. Khi Secret volume thay đổi, vì sao một ứng dụng vẫn có thể dùng giá trị cũ? `subPath` ảnh hưởng thế nào?
9. Secret bị đánh dấu `immutable: true`; bạn sẽ rotate credential thế nào mà không sửa dữ liệu tại chỗ?
10. Vì sao chỉ cho phép `get secrets` với nhóm quản trị nhưng cho mọi developer tạo Pod tùy ý trong namespace vẫn có thể là rủi ro?
11. Secret `kubernetes.io/tls` đã tồn tại nhưng HTTPS không hoạt động. Bạn kiểm tra những thành phần nào trước?
12. Khi `ImagePullBackOff` xảy ra, bằng chứng nào giúp phân biệt registry credential sai với image/tag sai?
13. Encryption at rest bảo vệ ranh giới nào, và vì sao nó không thay thế RBAC hoặc bảo vệ log?
14. Khi rotate một credential production, tại sao không nên thu hồi khóa cũ ngay sau khi cập nhật Secret mà chưa xác nhận tất cả consumer đã nhận giá trị mới?

**Ghi nhớ:** chọn Secret dựa vào **loại credential và hợp đồng tiêu thụ**, không chỉ vì nó là chuỗi trông có vẻ bí mật. Dùng `Opaque` cho dữ liệu tùy ứng dụng, `tls` cho cert/key TLS, `dockerconfigjson` cho registry, các kiểu khác khi đúng mục đích; với service account, ưu tiên token ngắn hạn. Base64 không bảo mật dữ liệu. Sự an toàn đến từ **nguồn cấp phát, RBAC, encryption at rest, cách mount/nạp dữ liệu, rotation, kiểm soát log và thu hồi credential đúng lúc**.
