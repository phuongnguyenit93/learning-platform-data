# Kiểm tra đường mạng và chứng thư tới Kubernetes API

Một cluster đã được đăng ký trong Argo CD vẫn có thể không truy cập được từ application-controller. Máy cá nhân có VPN, DNS hoặc trust store khác Pod; endpoint trong kubeconfig có thể là localhost, địa chỉ nội bộ hoặc hostname không khớp chứng thư. Vì vậy, kiểm tra multi-cluster cần bắt đầu từ đúng nơi gửi request và đi lần lượt qua DNS, TCP, proxy, TLS rồi mới đến xác thực/phân quyền.

Bài học xây dựng một quy trình thu bằng chứng không cần in token hoặc private key. Phần thực hành dùng một management cluster và một cluster đích lab; các phép thử mạng/TLS ban đầu không gửi credential.

## 1. Xác định đúng luồng cần kiểm tra

```mermaid
flowchart LR
    Laptop[Máy người vận hành] -->|CLI hoặc UI| Argo[Argo CD API server]
    Controller[Application controller trong management cluster] --> DNS[DNS và route]
    DNS --> Egress[Egress, NAT, firewall hoặc proxy]
    Egress --> LB[Endpoint hoặc load balancer API]
    LB --> API[Kubernetes API cluster đích]
```

Application controller quan sát live state và reconcile tài nguyên cluster đích. Argo CD server cũng có các thao tác cần kết nối cluster, nhưng đường đi từ máy cá nhân tới UI không thay thế kiểm tra từ controller thực sự phụ trách cluster. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Nếu dùng HA/sharding, ghi rõ Pod/controller shard nào đang xử lý cluster. Kết quả từ một Pod ở node A có thể khác Pod ở node B do route, NAT, DNS hoặc policy. Không chỉ thử một Pod rồi khẳng định mọi replica đều thông.

Phân biệt các kết nối TLS:

| Kết nối | Chứng thư/CA liên quan |
| --- | --- |
| CLI/trình duyệt → Argo CD server | Chứng thư endpoint Argo CD |
| Repo-server → Git/Helm repository | Trust của nguồn repository |
| Argo CD → Kubernetes API đích | CA và TLS settings trong cấu hình cluster |
| Controller → HTTPS proxy, nếu có | Trust riêng cho proxy theo client và cấu hình |

Sửa CA của Git hoặc dùng --insecure khi đăng nhập Argo CD server không phải cách sửa chứng thư Kubernetes API đích.

## 2. Kiểm tra theo lớp, tránh thay token quá sớm

| Lớp | Câu hỏi | Bằng chứng phù hợp |
| --- | --- | --- |
| Endpoint | Đang gọi đúng server URL, port, base path chưa? | Cluster registration và thông tin control plane được xác nhận |
| DNS | Hostname phân giải thành địa chỉ nào từ Pod? | A/AAAA, resolver, thời điểm truy vấn |
| TCP/route | Có kết nối được port đích theo đường thiết kế không? | Kết nối TCP và timeout/reset/refused |
| Proxy | Request đi trực tiếp hay qua proxy? | Cấu hình proxy và CONNECT response nếu có |
| TLS | CA, hostname, SNI, thời hạn có hợp lệ không? | Kiểm chứng chain/hostname và certificate metadata |
| HTTP/API | Đầu bên kia có trả Kubernetes response không? | HTTP status, content type và body phù hợp |
| Authentication/RBAC | Danh tính có được chấp nhận và đủ quyền không? | Lỗi 401/403, discovery/list/watch với đúng identity |

Một lỗi TCP timeout thường chưa được sửa bằng thay bearer token. Lỗi x509 unknown authority thường chưa liên quan RBAC. Ngược lại, HTTP 403 sau khi TLS xác minh thành công không nên bị gọi chung là “không thông mạng”.

Không cần ping thành công để Kubernetes API hoạt động: ICMP có thể bị chặn trong khi TCP tới API vẫn được phép. Cũng không dùng một lần TCP connect thành công để kết luận chứng thư và API đã đúng.

## 3. Chọn endpoint mà controller có thể truy cập

Cluster server URL cần đúng với vị trí của Argo CD, không chỉ với kubeconfig của người đăng ký:

```text
https://api.lab-b.example:6443
```

Các trường hợp cần nhận diện:

- https://127.0.0.1:<port> thường là local proxy/tunnel trên máy người dùng; trong Pod nó trỏ về chính Pod, không phải máy cá nhân.
- Một IP private chỉ dùng được nếu management cluster có route, DNS và chính sách mạng phù hợp.
- Endpoint public có thể giới hạn source IP; cần whitelist đúng địa chỉ NAT/egress, không mặc định là Pod IP hay IP laptop.
- https://kubernetes.default.svc là API của cluster mà Pod đang chạy; nó không đại diện cho mọi remote cluster.
- Endpoint có base path qua một gateway cần giữ đúng path trong cấu hình và phép thử.

Lệnh đăng ký cluster có lựa chọn endpoint như kubeconfig, kube-public hoặc internal tùy trường hợp. Việc chọn internal không tạo route hoặc tunnel giữa hai cluster. Review URL thực tế sau đăng ký. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Với control plane private, kiểm tra cùng nhóm hạ tầng về peering/VPN/transit, route hai chiều, firewall/security group và đường DNS private. Ghi rõ source thực tế sau NAT; đừng sửa ingress API theo một địa chỉ suy đoán.

## 4. Hiểu cấu hình TLS của cluster Argo CD

Cluster registration có cấu hình transport dạng JSON. Phần minh họa chỉ gồm các field mạng/TLS:

```json
{
  "proxyUrl": "",
  "tlsClientConfig": {
    "insecure": false,
    "caData": "BASE64_OF_THE_APPROVED_TARGET_CA_BUNDLE",
    "serverName": "api.lab-b.example"
  }
}
```

Không dùng JSON này để ghi đè toàn bộ config hiện có; config thật có thể chứa bearer token, client certificate/key hoặc exec/cloud authentication cần bảo toàn.

Ý nghĩa:

| Field | Vai trò |
| --- | --- |
| caData | PEM CA bundle được mã hóa base64 trong cấu hình JSON |
| serverName | Tên dùng cho SNI và kiểm tra chứng thư; nếu rỗng thì dùng hostname của endpoint |
| insecure=false | Giữ xác minh chứng thư server |
| proxyUrl | Proxy mà Kubernetes client dùng để tới API server |
| certData/keyData | Client certificate/key nếu dùng xác thực TLS client |

caData là dữ liệu chứng thư CA, không phải bearer token và không phải private key. Không nhầm lớp base64 của field trong JSON với base64 của data.config trong Kubernetes Secret; có thể gặp hai lớp mã hóa khác nhau khi đọc từ Secret API. [Declarative cluster configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

serverName không thay DNS hay TCP target. Nó giúp client xác minh một danh tính TLS đã được thiết kế và cấp chứng thư phù hợp; không phải một giá trị tùy ý để che việc gọi nhầm cluster.

### 4.1. Những gì cần đúng ở chứng thư

- Chain phải xây được tới CA tin cậy đúng cho endpoint đích.
- Tên xác minh phải khớp Subject Alternative Name của chứng thư; với endpoint IP cần danh tính IP phù hợp hoặc serverName được thiết kế chính thức.
- Thời gian hiện tại phải nằm trong thời hạn chứng thư; kiểm tra cả clock của môi trường.
- Load balancer/proxy phải đưa tới đúng certificate/endpoint, kể cả khi dùng SNI.
- Nếu server cần mTLS, client certificate/key cũng phải hợp lệ và được cấp đúng mục đích.

Không lấy chứng thư vừa nhận từ một kết nối chưa tin cậy rồi tự thêm vào trust store chỉ để phép thử pass. CA phải được xác minh qua nguồn quản trị cluster hoặc PKI tin cậy. [Kubernetes certificate guidance](https://kubernetes.io/docs/tasks/administer-cluster/certificates/).

## 5. Thu inventory mà không làm lộ cluster credential

Bắt đầu bằng context và Pod controller:

```bash
export MGMT_CONTEXT='management-lab'
export TARGET_CONTEXT='target-lab-b'
export ARGO_CONTEXT='argocd-lab'
export ARGO_NAMESPACE='argocd'
set -o pipefail

kubectl config get-contexts
argocd context
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" get pods \
  -l app.kubernetes.io/name=argocd-application-controller -o wide
```

Labels có thể khác theo cách cài; chọn đúng workload đã xác nhận. Ghi Pod name, UID, node, Pod IP và thời điểm. Với sharding, xác định controller phụ trách cluster bằng thông tin vận hành đang dùng.

Xem inventory cluster bằng quyền Argo CD được cấp; không xuất toàn bộ dữ liệu credential ra ticket. Nếu cần đọc registration Secret, chỉ người có quyền quản trị thực hiện và chỉ lấy field cần thiết.

Ví dụ với tên Secret đã biết, xem cấu hình đã rút gọn:

```bash
export CLUSTER_SECRET='cluster-lab-b-registration'

kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret "$CLUSTER_SECRET" -o jsonpath='{.data.config}' \
  | base64 --decode \
  | jq '{
      tls: {insecure: .tlsClientConfig.insecure,
            serverName: .tlsClientConfig.serverName,
            hasCAData: ((.tlsClientConfig.caData // "") | length > 0),
            hasClientCert: ((.tlsClientConfig.certData // "") | length > 0)},
      proxyConfigured: ((.proxyUrl // "") | length > 0),
      auth: {hasBearerToken: ((.bearerToken // "") | length > 0),
             hasExecProvider: (.execProviderConfig != null),
             hasCloudAuth: (.awsAuthConfig != null)}
    }'
```

Lệnh chỉ in các giá trị/boolean đã chọn, không in bearer token hoặc keyData. Proxy URL cũng có thể chứa credential nên ví dụ chỉ in trạng thái có cấu hình. Không thêm tee trước jq hoặc dump toàn Secret khi chia sẻ bằng chứng.

Nếu CA được cấp qua nguồn PKI riêng, dùng bản CA bundle từ nguồn đó. Nếu cần kiểm tra chính CA đang lưu trong registration, trích riêng caData vào file ngoài Git ở môi trường được bảo vệ:

```bash
umask 077
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret "$CLUSTER_SECRET" -o jsonpath='{.data.config}' \
  | base64 --decode \
  | jq -er '.tlsClientConfig.caData | select(type == "string" and length > 0)' \
  | base64 --decode > target-ca.pem

openssl x509 -in target-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
```

Nếu caData rỗng, dừng bước dùng file này và xác định client đang dựa vào trust store nào. Không tạo file CA rỗng rồi dùng -k để bỏ qua lỗi. Lệnh x509 ở trên hiển thị certificate đầu tiên nếu bundle có nhiều certificate; cần kiểm tra bundle đầy đủ theo công cụ PKI khi cần.

CA certificate không chứa private key, nhưng vẫn có thể lộ tên nội bộ. Chỉ chia sẻ metadata cần thiết. Không trích cả certData/keyData để phục vụ phép thử server TLS không cần xác thực client.

## 6. Chọn môi trường chẩn đoán đại diện cho controller

Kết quả lý tưởng đến từ network namespace/đường mạng của Pod controller đang có lỗi. Nếu image controller đã có công cụ phù hợp, có thể dùng exec chỉ để đọc/kiểm tra. Không mặc định image có sh, curl, openssl hoặc nc.

Khi thiếu công cụ, quản trị viên chọn một cách chẩn đoán đã được phép, chẳng hạn ephemeral debug container hoặc Pod công cụ riêng. Không cài thêm package hay sửa image production trực tiếp chỉ để chạy phép thử. [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/).

Pod công cụ cần đối chiếu:

| Thuộc tính | Vì sao quan trọng |
| --- | --- |
| Namespace, labels và NetworkPolicy | Có thể bị chọn bởi egress policy khác controller |
| Node/subnet/egress NAT | Source IP và route có thể khác |
| DNS policy/config | Resolver và kết quả private DNS có thể khác |
| Proxy/sidecar/service mesh | Request có thể đi theo đường khác |
| Trust bundle | Công cụ dùng CA nào để kiểm tra TLS |
| Identity cloud/ServiceAccount | Ảnh hưởng giai đoạn auth nếu có, không cần cho probe TLS ban đầu |

Cùng namespace chưa chứng minh hai Pod có chính sách mạng giống nhau. Đừng sao chép mọi label/ServiceAccount của controller sang Pod debug một cách mù quáng; chọn cấu hình chẩn đoán theo runbook và ghi các khác biệt còn lại.

Trong lab, giả sử quản trị viên đã chuẩn bị Pod api-network-probe với curl, OpenSSL, getent hoặc nslookup, nc và timeout; CA công khai đúng cluster được mount read-only ở /diagnostics/target-ca.pem. Pod không cần token cluster đích cho các bước DNS/TCP/TLS.

```bash
export PROBE_POD='api-network-probe'
export PROBE_CONTAINER='tools'
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  exec -it "$PROBE_POD" -c "$PROBE_CONTAINER" -- sh
```

Chọn tên Pod/container thực tế đã được chuẩn bị, không dùng placeholder trên Pod bất kỳ. Phần lệnh tiếp theo chạy bên trong môi trường probe đó. Các URL/IP ví dụ phải thay bằng endpoint đích đã xác nhận.

## 7. Lab đi qua DNS và TCP trước

### 7.1. Khai báo bộ giá trị nhất quán

```bash
export API_HOST='api.lab-b.example'
export API_PORT='6443'
export API_URL='https://api.lab-b.example:6443'
export API_TLS_NAME='api.lab-b.example'
export API_CA='/diagnostics/target-ca.pem'
```

API_URL lấy từ server URL mà Argo CD thực sự dùng. API_TLS_NAME lấy từ serverName nếu cấu hình có override, nếu không thì là hostname của URL. Lab dùng hostname DNS và không có base path; nếu endpoint thực tế có gateway path hoặc IPv6, điều chỉnh lệnh tương ứng mà không làm mất cấu trúc URL.

Đọc CA metadata trước khi kết nối:

```bash
openssl x509 -in "$API_CA" -noout -subject -issuer -dates -fingerprint -sha256
```

Đối chiếu fingerprint/nguồn cấp với cluster đích; không suy luận hai cluster cùng nhà cung cấp có cùng CA.

### 7.2. Kiểm tra phân giải tên

```bash
getent ahosts "$API_HOST"
```

Nếu image không có getent, dùng nslookup/dig theo công cụ đã chuẩn bị. Ghi A/AAAA và resolver. So sánh với địa chỉ control plane/LB được quản trị xác nhận, không chỉ với kết quả từ laptop.

Nếu lookup thất bại, kiểm tra tên sai, private DNS zone, forwarding, CoreDNS/upstream, policy cho DNS và DNS config của Pod. Nếu có nhiều địa chỉ, cần xem các địa chỉ có cùng đúng endpoint và đều reachable không; một địa chỉ lỗi có thể tạo hiện tượng chập chờn.

### 7.3. Kiểm tra port theo đường trực tiếp đã thiết kế

```bash
nc -vz -w 5 "$API_HOST" "$API_PORT"
```

Cú pháp nc thay đổi theo bản cài; dùng tùy chọn timeout tương đương của công cụ đã xác nhận. Nếu hệ thống thiết kế bắt buộc qua proxy, phép thử TCP trực tiếp này không đại diện cho request của client đi proxy; chuyển sang phần proxy để kiểm tra đúng đường.

Phân loại kết quả:

| Kết quả | Hướng xem tiếp |
| --- | --- |
| Timeout | Route, egress policy, firewall/drop, private endpoint hoặc đường trả về |
| Connection refused | Đích reachable nhưng không có listener hoặc bị reject chủ động |
| Reset/EOF sớm | LB/proxy/backend hoặc protocol; cần log và thời điểm |
| TCP connected | Tiếp tục TLS, chưa kết luận API đúng hoặc credential hợp lệ |

NetworkPolicy phụ thuộc plugin mạng thực thi và selector/source đích thực tế. Kiểm tra egress controller tới API cùng đường DNS cần thiết, thay vì mở mọi egress để làm phép thử pass. [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

## 8. Kiểm tra TLS có xác minh thật

### 8.1. Handshake, chain và hostname

Trong môi trường probe đã chuẩn bị, thử đường trực tiếp của lab:

```bash
timeout 15s openssl s_client \
  -connect "${API_HOST}:${API_PORT}" \
  -servername "$API_TLS_NAME" \
  -verify_hostname "$API_TLS_NAME" \
  -CAfile "$API_CA" \
  -verify_return_error \
  -brief < /dev/null
```

Cần có kết quả verification thành công, tên xác minh đúng và không có lỗi chain/time/hostname. timeout là công cụ giới hạn thời gian bên ngoài; nếu image không có, dùng cơ chế thời gian tương đương đã được xác nhận.

`-servername` gửi SNI, còn `-verify_hostname` yêu cầu kiểm tra tên. `-verify_return_error` làm lỗi verify thất bại thay vì chỉ hiển thị rồi vẫn tiếp tục như hành vi debug mặc định của s_client. Chỉ thấy dòng CONNECTED chưa đủ để coi TLS hợp lệ. [OpenSSL s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/).

Lệnh OpenSSL này không tự áp dụng proxyUrl hoặc HTTP_PROXY của Kubernetes client. Nếu Argo CD đi proxy, cần thực hiện phép thử đúng proxy và dùng trạng thái client Argo CD làm bằng chứng cuối.

### 8.2. Đọc metadata chứng thư server

Sau khi xác minh endpoint, có thể thu certificate chain công khai để xem SAN/thời hạn:

```bash
timeout 15s openssl s_client \
  -connect "${API_HOST}:${API_PORT}" \
  -servername "$API_TLS_NAME" \
  -verify_hostname "$API_TLS_NAME" \
  -CAfile "$API_CA" \
  -verify_return_error -showcerts \
  < /dev/null > api-handshake.txt 2> api-tls-errors.txt

openssl x509 -in api-handshake.txt -noout \
  -subject -issuer -dates -ext subjectAltName -fingerprint -sha256
```

Kiểm tra exit code của handshake trước khi diễn giải artifact là bằng chứng đã verify. x509 đọc certificate đầu tiên trong file; xem chain đầy đủ bằng công cụ PKI nếu cần tìm intermediate thiếu hoặc LB trả chain khác.

Có thể kiểm tra chứng thư leaf có hết hạn trong bảy ngày tới không:

```bash
openssl x509 -in api-handshake.txt -noout -checkend 604800
```

Phép checkend kiểm tra hạn dùng, không thay thế verify chain, hostname hoặc nguồn tin cậy. [OpenSSL x509](https://docs.openssl.org/3.5/man1/openssl-x509/).

Ghi UTC hiện tại của môi trường probe khi có lỗi not yet valid/expired. Kiểm tra clock node/client cùng lịch rotation của control plane; không kéo dài thời hạn giả hoặc tắt xác minh để bỏ qua lỗi thời gian.

### 8.3. Hostname và địa chỉ IP không thay thế tùy ý

Nếu URL gọi bằng IP nhưng certificate chỉ có DNS SAN, client xác minh IP có thể từ chối. Các hướng sửa có chủ đích là dùng endpoint DNS đúng, cấp chứng thư có SAN phù hợp hoặc dùng serverName đã được thiết kế cho danh tính endpoint đó.

Không tùy tiện đặt serverName thành bất kỳ SAN nào nhìn thấy để làm lỗi biến mất. Phải xác nhận certificate thực sự thuộc API đích, route/LB đúng và danh tính TLS được quản trị chấp thuận.

Trong lab API_HOST và API_TLS_NAME giống nhau. Khi registration có serverName khác hostname URL, curl thông thường kiểm tra hostname của URL, không tự đọc field serverName từ Argo CD. Dùng OpenSSL để kiểm tra tên override đúng và đối chiếu client Argo CD thực tế; không nhầm một phép thử curl khác tên với hành vi controller.

## 9. HTTP probe không gửi credential

Với lab direct connection và hostname URL chính là tên TLS cần kiểm tra:

```bash
curl --noproxy '*' \
  --cacert "$API_CA" \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error \
  --dump-header api-response-headers.txt \
  --output api-response-body.txt \
  --write-out 'http_code=%{http_code} remote_ip=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  "${API_URL}/version"
```

Không có Authorization header, client key hoặc bearer token trong phép thử này. `--noproxy '*'` chỉ dùng cho đường trực tiếp đã thiết kế của lab; nếu hệ thống dùng proxy, dùng phép thử proxy ở phần sau. Timeout tránh một phép đo treo không giới hạn.

Đọc kết quả theo cả exit code curl và HTTP response:

| Kết quả | Có thể kết luận | Chưa kết luận được |
| --- | --- | --- |
| TLS verify lỗi | Còn vấn đề trust/name/time hoặc đường tới endpoint | Chưa đánh giá token/RBAC |
| HTTP 200 với JSON version phù hợp | Đường TCP/TLS/HTTP tới API đã hoạt động ở phép thử này | Danh tính deploy có quyền list/watch/apply |
| HTTP 401 | Server yêu cầu/chưa chấp nhận xác thực cho request | Không đủ để kết luận mạng/TLS lỗi |
| HTTP 403 từ Kubernetes API | Request tới tầng HTTP và bị từ chối theo identity/anonymous context | Identity Argo CD đã được xác thực và có quyền cần thiết |
| HTTP 301/302 hoặc HTML login | Có thể đang tới proxy/SSO/gateway khác | Chưa chứng minh đúng Kubernetes API |
| HTTP 502/503 từ gateway | Gateway có phản hồi nhưng backend/path có vấn đề | Control plane backend khỏe hoặc reachable |

curl không được dùng --fail ở ví dụ vì cần quan sát 401/403. Exit code zero của curl chỉ nói transfer hoàn tất theo tùy chọn đã dùng, không biến mọi HTTP status thành kết quả nghiệp vụ thành công. [curl manual](https://curl.se/docs/manpage.html).

Không thêm -L và credential để đi theo mọi redirect một cách mù quáng. Xác định redirect và endpoint đúng trước khi gửi thông tin xác thực.

### 9.1. Thử từng IP nhưng giữ hostname TLS

Nếu DNS trả nhiều IP, chọn một IP đã được nhóm control plane xác nhận, chẳng hạn địa chỉ tài liệu dưới đây chỉ là placeholder:

```bash
export API_IP='192.0.2.20'

curl --noproxy '*' \
  --resolve "${API_HOST}:${API_PORT}:${API_IP}" \
  --cacert "$API_CA" \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code} remote_ip=%{remote_ip}\n' \
  "${API_URL}/version"
```

Thay IP bằng địa chỉ thật của endpoint lab. URL vẫn dùng hostname nên phép thử giữ danh tính TLS theo hostname, trong khi TCP dùng IP đã chọn. Không đổi URL thành IP rồi bỏ xác minh chứng thư để “so sánh DNS”.

Nếu một IP pass còn IP khác timeout hoặc trả certificate khác, kiểm tra LB/backend/route và DNS records. --resolve là công cụ chẩn đoán, không phải cách cố định IP tạm vào cấu hình production để tránh sửa DNS.

Với IPv6, dùng cú pháp địa chỉ/ngoặc của công cụ tương ứng. Nếu qua proxy, việc resolve hostname có thể ở proxy thay vì ở client; phép thử --resolve direct không còn đại diện đầy đủ cho đường proxy.

## 10. Kiểm tra proxy theo đúng cấu hình Kubernetes client

Nếu config có proxyUrl hoặc client sử dụng proxy từ môi trường, kiểm tra hostname/port của proxy, đường tới proxy, chính sách CONNECT và trust ở từng đoạn. Không suy luận repo-server truy cập Git qua proxy thì application-controller đã có proxy API giống vậy.

Ví dụ proxy HTTP không chứa credential, trên đường được thiết kế:

```bash
export API_PROXY='http://proxy.lab.example:3128'

curl --proxy "$API_PROXY" --noproxy '' \
  --cacert "$API_CA" \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code} remote_ip=%{remote_ip}\n' \
  "${API_URL}/version"
```

Ở phép thử này, remote_ip có thể là proxy, không phải API backend. Nếu có xác thực proxy, dùng cơ chế cung cấp credential được quản trị, không đặt password trong URL/dòng lệnh hoặc artifact.

Với HTTPS proxy, cần trust cho chứng thư proxy riêng theo client; CA API và CA proxy không nên bị lẫn. TLS interception nếu được tổ chức thiết kế cũng thay danh tính/chain quan sát được, cần đối chiếu kiến trúc và trust đã duyệt thay vì tự thêm CA vừa nhận.

Kiểm tra NO_PROXY theo đúng client/version và môi trường chạy thật. Các proxy implementation không nhất thiết có cùng quy tắc domain/CIDR. Một probe curl pass không tự chứng minh Kubernetes client đang chọn cùng proxy/bypass.

Cấu hình proxyUrl trong cluster config áp dụng cho kết nối Kubernetes API. Sửa nó qua chủ quản Secret/registration hiện có và bảo toàn các field xác thực khác; không ghi đè config bằng một JSON chỉ có proxy và TLS.

## 11. Tách server TLS khỏi xác thực và RBAC

Sau khi probe không credential đã xác minh đường mạng/TLS, kiểm tra kết nối thật của Argo CD. Chỉ dùng credential qua cơ chế quản trị đang có; không trích bearer token vào lệnh curl verbose hoặc mount toàn bộ cluster Secret vào Pod debug.

Những trường hợp xác thực có thể phát sinh lỗi riêng:

| Cơ chế | Điểm cần kiểm tra sau TLS server |
| --- | --- |
| Bearer token | Token còn hạn, audience/issuer phù hợp, identity còn được cấp quyền |
| Client certificate | Cert/key khớp, cert còn hạn, issuer/client usage và identity được API chấp nhận |
| Exec/cloud authentication | Binary có trong image, tham số/env/identity đúng, truy cập được dịch vụ cấp token |
| RBAC Kubernetes | Quyền discovery/list/watch và thao tác resource/namespace theo phạm vi được giao |

Lỗi lấy cloud token từ STS/identity endpoint có thể là một đường mạng khác; không sửa certificate Kubernetes API khi failure thực sự nằm ở credential provider.

HTTP 401 thường liên quan request chưa được xác thực thành công; HTTP 403 có thể là identity hoặc anonymous context không đủ quyền. Cần đọc response và identity thực tế, không suy luận 403 luôn chứng minh token Argo CD hợp lệ. [Authenticating to Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/authentication/), [Controlling API access](https://kubernetes.io/docs/concepts/security/controlling-access/).

Từ máy người vận hành, kubectl với TARGET_CONTEXT admin thành công chỉ là phép đối chứng cho endpoint/control plane từ máy đó. Nó không chứng minh controller ở management cluster có cùng đường mạng hay cùng quyền.

## 12. Xác minh lại trong Argo CD sau khi sửa

Thoát phiên probe, quay lại shell quản trị với các context đã chọn. Đặt server URL đúng như cluster registration:

```bash
export TARGET_SERVER='https://api.lab-b.example:6443'

argocd cluster get "$TARGET_SERVER" -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{name: .name, server: .server, connectionState: .connectionState}'
```

Chỉ in các field cần thiết. Kết quả phản ánh trạng thái quan sát/cached của hệ thống và có thể có độ trễ; không thay thế kiểm tra controller thật nếu vừa thay route hoặc certificate. [argocd cluster get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_get/).

Chọn một Application lab đã được phép triển khai tới cluster đích, đặt tên rõ ràng và refresh chỉ để so sánh trạng thái:

```bash
export CHECK_APP='network-check-lab'

argocd app get "$CHECK_APP" --refresh -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{name: .metadata.name, destination: .spec.destination,
         reconciledAt: .status.reconciledAt,
         conditions: .status.conditions,
         sync: .status.sync, health: .status.health}'
```

Thay CHECK_APP bằng Application lab thật nhắm đúng TARGET_SERVER. Nếu chưa có Application phù hợp, hoàn tất bước đăng ký/quyền theo quy trình lab trước; không sync một ứng dụng production chỉ để kiểm tra đường mạng.

Xác nhận controller có thể discovery/list/watch các resource/namespace trong phạm vi cần thiết. Một GET /version ngắn có thể pass trong khi watch bị proxy idle timeout hoặc credential không có quyền list resource. Quan sát thêm sự ổn định của cache/reconcile và lỗi controller trong khoảng phù hợp với chu kỳ vận hành.

Nếu cần đọc log:

```bash
export CONTROLLER_POD='replace-with-the-controller-pod-handling-this-cluster'
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  logs "$CONTROLLER_POD" --since=10m --tail=200
```

Chọn Pod/container thực tế của installation, lọc theo cluster/app và thời điểm trong công cụ log nếu có. Rút gọn/redact dữ liệu trước khi chia sẻ; không bật debug toàn hệ thống hoặc thu Secret chỉ để có thêm log.

## 13. Các mẫu lỗi và hướng sửa có chủ đích

| Thông báo/triệu chứng | Tầng nghi ngờ | Thay đổi nên xác minh |
| --- | --- | --- |
| no such host | DNS | Tên endpoint, private zone, forwarding và DNS egress |
| i/o timeout khi connect | Route/firewall/NAT/proxy | Source/đích thực tế và đường trả về |
| connection refused | Listener/port/backend | Endpoint, LB port và health backend |
| certificate signed by unknown authority | CA/chain | CA đúng cluster, intermediate và chain server cung cấp |
| certificate valid for X, not Y | Hostname/SAN | URL, serverName và certificate được cấp cho endpoint |
| certificate expired/not yet valid | Thời hạn/clock | Rotation, chain và thời gian client/node |
| TLS handshake timeout | Mạng/endpoint/TLS middlebox | Proxy/LB, tải API và handshake path; chưa quy thành RBAC |
| HTTP 401 | Authentication | Token/client cert/exec identity sau khi TLS đã được kiểm chứng |
| HTTP 403 | Authorization hoặc anonymous access | Identity thật, resource/verb/namespace được yêu cầu |
| GET ngắn pass, watch thường xuyên ngắt | Proxy/LB/session | Idle timeout, kết nối dài và log client/controller |

Không sửa mọi lỗi bằng insecure=true. Tắt verify bỏ qua kiểm chứng danh tính server và có thể khiến credential được gửi tới endpoint không đúng. Sửa trust, hostname hoặc endpoint theo nguồn quản trị đã xác nhận.

Đừng sửa firewall mở rộng đồng thời thay CA, proxy và credential rồi chỉ ghi “đã chạy”. Thay đổi từng lớp có giả thuyết và bằng chứng trước/sau để biết điều gì thực sự giải quyết lỗi.

## 14. Rotation CA hoặc thay endpoint

Một lần nâng cấp control plane, đổi LB hoặc rotate CA có thể làm đường kết nối đổi mà manifest Application không thay. Chuẩn bị inventory các client, endpoint, CA bundle và nguồn quản trị cluster registration trước maintenance.

Trình tự hợp lý:

1. Nhận endpoint/certificate/CA mới qua nguồn quản trị tin cậy và kiểm tra danh tính/SAN.
2. Đánh giá route, DNS, proxy và source allowlist cho endpoint mới.
3. Lập kế hoạch chuyển trust theo cơ chế rotation của cluster, có giai đoạn giao nhau nếu nền tảng hỗ trợ.
4. Cập nhật cluster config qua secret manager/GitOps quản trị, giữ nguyên các field auth không liên quan.
5. Chạy lại kiểm tra từ đường controller và xác nhận discovery/list/watch ổn định.
6. Thu hồi trust/cấu hình cũ theo kế hoạch sau khi tất cả client đã chuyển.

Không thêm CA mới chưa xác minh chỉ vì lỗi xuất hiện ngay sau maintenance. Nếu hệ thống đang có sự cố, bảo toàn thông tin lỗi và inventory trước khi thay credential; một lỗi chain không tự chứng minh token bị hỏng.

Tạo cảnh báo thời hạn chứng thư và runbook kiểm tra từ management cluster giúp phát hiện vấn đề trước khi toàn fleet ngừng reconcile. Theo dõi cả leaf và CA liên quan, không chỉ certificate của UI Argo CD.

## 15. Bài tập đối chứng và tiêu chí hoàn tất

Trong lab, có thể thử các đối chứng không cần gửi credential:

- Gọi từ laptop và probe Pod, ghi rõ sự khác biệt DNS/source route; không dùng kết quả laptop để thay kết quả controller.
- Dùng một tên xác minh sai đã biết ở OpenSSL để thấy hostname verification thất bại, sau đó trở về tên đúng.
- Dùng CA của một cluster lab khác để thấy verify không đạt; không nhập CA đó vào registration.
- Nếu DNS có nhiều IP, thử từng IP bằng --resolve nhưng giữ cùng hostname.
- Với thiết kế proxy, so sánh chỉ các đường direct/proxy đã được phép và ghi rõ đường Argo CD thực sự dùng.

Một phiếu bằng chứng cuối:

```text
Argo CD instance / management cluster: ...
Controller Pod UID / node / shard: ...
Cluster đích / server URL / base path: ...
Probe location và khác biệt so với controller: ...
DNS A/AAAA và resolver: ...
TCP/proxy path và source egress đã xác nhận: ...
TLS expected name / CA fingerprint / verify result: ...
HTTP probe không credential: ...
Argo CD actual auth + discovery/list/watch result: ...
Thay đổi đã thực hiện / nguồn quản trị / thời điểm: ...
Giới hạn còn lại và người theo dõi: ...
```

Hoàn tất khi đường kết nối của controller đã được xác minh đúng endpoint, TLS verify bật và hợp lệ, identity Argo CD truy cập được phạm vi cần thiết, reconcile hoạt động ổn định. Không chỉ kết luận từ một dòng Connected hoặc một HTTP 200.

Dọn Pod/file công cụ tạm đúng theo người tạo và runbook. Không xóa cluster registration, CA bundle đang dùng hoặc credential production chỉ vì kết thúc bài kiểm tra. Artifact lưu lại chỉ gồm metadata cần thiết, không chứa token/private key.

## 16. Tự kiểm tra hiểu biết

**1. Kubectl trên laptop thành công có chứng minh application-controller truy cập được cluster đích không?**

Không. DNS, VPN, route, proxy, source IP và identity có thể khác.

**2. TCP connected có chứng minh certificate đúng không?**

Không. Phải kiểm chứng chain, tên TLS và thời hạn bằng trust phù hợp.

**3. serverName có sửa route hoặc DNS không?**

Không. Nó điều khiển SNI/tên xác minh; TCP vẫn đi theo endpoint/transport đã cấu hình.

**4. Vì sao s_client cần verify_return_error trong phép thử này?**

Để lỗi xác minh thực sự làm phép kiểm tra thất bại, thay vì chỉ được in ra trong một phiên debug vẫn tiếp tục handshake.

**5. HTTP 403 trong phép thử không credential có nghĩa token Argo CD hợp lệ không?**

Không. Request có thể bị xử lý dưới anonymous context; cần kiểm tra identity thật ở bước auth/RBAC riêng.

**6. Vì sao thử từng IP nên giữ hostname URL?**

Để tách việc chọn địa chỉ TCP khỏi danh tính TLS, tránh biến một phép đối chứng mạng thành kết nối bỏ qua hostname verification.

**7. Vì sao GET /version pass chưa đủ chứng minh reconcile ổn định?**

Argo CD còn cần các thao tác discovery/list/watch và kết nối kéo dài với quyền đúng; proxy hoặc RBAC có thể gây lỗi ở những bước đó.

Kiểm tra multi-cluster hiệu quả cần đi từ vị trí controller, giữ danh tính TLS được xác minh và phân loại lỗi theo từng lớp. Bằng chứng DNS/TCP/TLS giúp thu hẹp nguyên nhân; kết quả client Argo CD thực tế mới xác nhận đường phân phối đã hoạt động trở lại.