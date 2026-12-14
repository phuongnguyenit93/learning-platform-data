# Kiểm chứng kết nối được phép và kết nối phải bị chặn

Triển khai chính sách mạng cho container chỉ là **bước khai báo ý định**. Một file Kubernetes `NetworkPolicy` được API server chấp nhận, một cổng Docker đã được đổi sang loopback, hoặc một rule firewall vừa được cập nhật **không tự chứng minh** những kết nối nguy hiểm đã bị chặn. Cần kiểm chứng trực tiếp trên đường dữ liệu (*dataplane*): đúng workload, đúng nguồn, đúng đích, đúng cổng và giao thức; kiểm tra cả kết nối **phải thành công** lẫn kết nối **phải thất bại**.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, người học xây dựng tư duy bảo mật container xuyên suốt **build → phân phối → chạy workload**: thiết kế image, quét lỗ hổng, SBOM, registry, Linux privileges, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài thuộc chương **Mạng container** này giải quyết câu hỏi thực hành: **Làm sao chứng minh một chính sách ingress/egress thực sự cho phép đường cần thiết và từ chối đường không được phép, mà không nhầm lỗi ứng dụng, DNS, RBAC hoặc mạng với kết quả bảo mật?**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xây dựng ma trận kiểm chứng **nguồn × đích × giao thức × cổng × chiều lưu lượng × kết quả kỳ vọng**.
2. Phân biệt việc kiểm tra cấu hình với kiểm tra đường dữ liệu, cùng các mức độ bằng chứng `ALLOW`, `DENY` và `INCONCLUSIVE`.
3. Thiết kế **positive test** (kết nối phải được phép) và **negative test** (kết nối phải bị chặn) có đối chứng, không tạo kết luận sai vì probe hoặc ứng dụng bị lỗi.
4. Dùng `kubectl`, HTTP/TCP probe, trạng thái Pod và khả năng quan sát của CNI để kiểm tra NetworkPolicy cả ingress lẫn egress.
5. Thực hành lab Kubernetes với hai cổng đang lắng nghe, ba Pod và các phép thử tách riêng nguồn, cổng, ingress và egress.
6. Vận dụng kiểm thử cho DNS, mạng Docker, lưu lượng giữa namespace, external egress, NAT, IPv6 và các ngoại lệ như host-network.
7. Đưa bộ kiểm chứng vào CI/GitOps, thu thập bằng chứng, phát hiện drift và có cách xử lý khi kết quả không như kỳ vọng.

## 1. Từ ý định bảo mật đến bằng chứng

Xét một dịch vụ API chỉ nên nhận TCP/8080 từ frontend, và chỉ được ra ngoài để truy cập database và DNS đã duyệt. Một pipeline kiểm tra YAML có thể xác nhận rằng đã tồn tại `NetworkPolicy`. Nhưng nếu CNI chưa hỗ trợ enforcement, có một policy `allow-all` khác, nhãn Pod bị đổi hoặc traffic đi theo đường host-network khác thì **kết nối thực tế** vẫn có thể trái với thiết kế.

```mermaid
flowchart LR
    A["Thiết kế luồng được phép"] --> B["Manifest, NetworkPolicy, firewall"]
    B --> C["Triển khai và xác minh cấu hình"]
    C --> D["Positive probe: phải kết nối được"]
    D --> E["Negative probe: phải bị chặn"]
    E --> F["Quan sát CNI / gateway / app"]
    F --> G{"Bằng chứng đủ và nhất quán?"}
    G -- "Có" --> H["PASS + lưu bằng chứng"]
    G -- "Không" --> I["FAIL hoặc INCONCLUSIVE; điều tra"]
```

### Ba loại kết luận phải phân biệt

| Kết luận | Điều kiện | Không được nhầm với |
| --- | --- | --- |
| **PASS — ALLOW** | Probe từ nguồn đúng, tới đích/cổng đúng, thành công theo giao thức; ứng dụng phản hồi đúng kỳ vọng | Lệnh `kubectl exec` thành công nhưng request bên trong thất bại |
| **PASS — DENY** | Từ nguồn bị cấm, một kết nối **mới** không thể thiết lập; probe/đích và nguồn đối chứng đều hoạt động; tốt nhất có flow log cho thấy policy drop/reject | Một timeout đơn lẻ do server chết, DNS hỏng, image thiếu `wget`, RBAC cấm `exec` hoặc route lỗi |
| **INCONCLUSIVE** | Probe, DNS, Pod, CNI hoặc quyền truy cập chưa được xác nhận; không phân biệt được lỗi từ policy với lỗi khác | Gán nhãn `PASS — DENY` chỉ vì lệnh trả exit code khác 0 |

Đối với HTTP, mã `401` hoặc `403` thường chứng minh request **đã tới lớp ứng dụng/gateway** và bị từ chối ở L7; đó **không phải** bằng chứng NetworkPolicy đã chặn kết nối TCP. Ngược lại, TCP handshake thành công không chứng minh ứng dụng cho phép truy cập dữ liệu; kiểm tra L3/L4 và L7 phải tách riêng.

**Quy tắc:** Một negative test đáng tin phải có **control test** xác nhận cổng đang lắng nghe, nguồn kiểm thử hoạt động và đường tương đương được phép có thể hoàn tất. Kết quả từ CNI flow visibility hoặc bộ lọc host/gateway giúp tăng độ tin cậy cho khẳng định “bị chặn do policy”.

## 2. Xây ma trận kết nối trước khi viết lệnh

Mỗi dòng của ma trận cần trả lời đủ sáu câu: **Ai gọi? Gọi tới đâu? Bằng giao thức nào? Cổng nào? Kỳ vọng gì? Quan sát ở đâu?** Tối thiểu nên ghi các thuộc tính:

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| Source identity | Pod label `app=frontend` ở namespace `web`; ServiceAccount; node | NetworkPolicy chọn Pod/namespace, nhưng ServiceAccount và node cũng cần kiểm tra ở policy khác |
| Destination identity | Pod `app=api` ở `backend`; IP/CIDR ngoài | Xác nhận điểm đến thật, tránh nhầm Service VIP với Pod IP |
| Protocol/port | TCP/8080, TCP/5432, UDP/TCP 53 | Allowlist ở L4; kiểm tra đúng cổng đang lắng nghe |
| Direction | Ingress tới backend và/hoặc egress rời nguồn | Khi hai phía bị cô lập, **cả hai phía** đều phải cho phép |
| Expected | ALLOW/DENY | Test âm và dương phải được hoạch định rõ |
| Evidence | Exit code, HTTP status, timestamps, CNI verdict, policy hash | Chứng minh được kết quả và giúp điều tra hồi quy |

Ma trận ví dụ cho một hệ thống:

| Nguồn | Đích | Luồng | Kỳ vọng | Rủi ro kiểm soát |
| --- | --- | --- | --- | --- |
| `frontend` | `api` TCP/8080 | Nội bộ Pod → Pod | ALLOW | Ứng dụng hoạt động đúng |
| `untrusted` | `api` TCP/8080 | Nội bộ Pod → Pod | DENY | Di chuyển ngang trái phép |
| `frontend` | `api` TCP/9090 | Port quản trị giả lập | DENY | Chặn port không công bố |
| `api` | `database` TCP/5432 | Egress → DB | ALLOW | Duy trì dependency cần thiết |
| `untrusted` | `database` TCP/5432 | Egress/ingress | DENY | Ngăn truy cập DB trái phép |
| `api` | DNS cluster UDP/TCP 53 | Egress → resolver | ALLOW | Giữ khả năng phân giải tên |
| `api` | Endpoint ngoài không được duyệt TCP/443 | Egress → Internet | DENY | Hạn chế exfiltration |
| Internet | Admin port của node | External → host | DENY | Không lộ dịch vụ quản trị |

**Một dòng DENY chỉ có giá trị khi đường đích tồn tại.** Ví dụ test `frontend → api:9090` nên dùng máy chủ thật sự lắng nghe port 9090, nếu không một thất bại có thể chỉ là “port đóng”, chưa chứng minh NetworkPolicy.

## 3. Hiểu lớp mạng nào đang bị kiểm tra

### 3.1 Mô hình luồng Kubernetes

```mermaid
flowchart LR
    C["Client Pod"] --> S["Service VIP"]
    S --> T["Target Pod"]
    C -. "Egress policy" .-> E["CNI thực thi"]
    E -. "Ingress policy" .-> T
    G["Ingress/Gateway/LB"] --> S
    T --> D["DNS / database / Internet"]
```

Kubernetes `Service` giúp định tuyến tới Pod, **không tự là allowlist người gọi**. `NetworkPolicy` chuẩn kiểm soát ingress/egress **L3/L4** tới/từ Pod được chọn khi CNI thực thi. Chính sách mặc định có tính **cộng gộp các allow rule**: không có thứ tự ưu tiên deny trong API chuẩn. Nếu policy khác cho phép tất cả tới cùng Pod, thêm một policy default-deny **không** thu hồi được sự cho phép đó.

Lưu lượng có thể bị thay đổi địa chỉ do Service DNAT, SNAT, egress gateway hoặc LoadBalancer; nơi chính sách được áp dụng trước/sau NAT phụ thuộc CNI và topology. Khi kiểm chứng, thử **đường đi thật mà người dùng sử dụng** (Service/Gateway) và **đường trực tiếp Pod IP** nếu cần phân lập nguyên nhân.

### 3.2 Bằng chứng không thay thế cho nhau

| Kiểm tra | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| `kubectl apply --dry-run=server` | API/admission chấp nhận manifest | CNI chặn được gói tin |
| `kubectl get/describe networkpolicy` | Rule/selectors đã được lưu | Lưu lượng thực sự theo rule |
| `kubectl get pods -o wide` | Pod, IP, node, trạng thái hiện tại | Ứng dụng đang lắng nghe/đường được phép |
| `kubectl exec pod -- true` | API/exec vào Pod hoạt động | Kết nối mạng của Pod được phép |
| HTTP/TCP/UDP probe | Quan sát traffic và lớp ứng dụng tại thời điểm thử | Tự nó không phân biệt chắc chắn policy deny với network fault |
| CNI flow log/verdict | CNI báo ALLOW/DROP/REJECT với nguồn/đích/port | L7 auth đã đúng; policy ở gateway/host có được kiểm tra hay không |
| Gateway/firewall log | Đường ingress/egress ngoài cluster theo điểm quan sát | Lưu lượng Pod↔Pod không đi qua gateway đó |

Không có tool nào nói thay mọi lớp. Tập bằng chứng hợp lý kết hợp **manifest, snapshot đối tượng và dataplane probe**; với negative test, nên có **policy verdict** nếu CNI hỗ trợ.

### 3.3 NetworkPolicy chỉ có hiệu lực khi plugin hỗ trợ

Kubernetes API có thể nhận NetworkPolicy ngay cả khi CNI không thực thi. Trước lab, xác định CNI và khả năng thực thi ingress/egress ở cluster thử nghiệm. CNI có thể cung cấp flow observability khác nhau (ví dụ Hubble với Cilium, Flow Logs với Calico hoặc log từ egress gateway). Không sao chép lệnh của một CNI rồi mặc định nó hoạt động ở CNI khác.

Một số đường lưu lượng đặc biệt (Pod ↔ node, host-network Pod, control-plane, loopback, node-local DNS) được xử lý theo ngoại lệ hoặc hành vi của từng CNI; **không lấy một kết quả thử Pod↔Pod để tuyên bố bảo vệ toàn node hay Internet**.

## 4. Thiết kế positive test và negative test không cho kết quả giả

### 4.1 Positive test cần phản hồi xác định

Để xác nhận HTTP `ALLOW`, nên chọn endpoint ổn định, không đòi credential thật và có mã trạng thái kỳ vọng (ví dụ `200`). Nếu ứng dụng trả `404`, `503` hoặc chỉ TCP handshake thành công, kết luận phải phản ánh đúng lớp được kiểm tra. Với TCP thuần có thể dùng probe handshake; với HTTP cần xác nhận HTTP status; với DNS cần kiểm tra resolver và kết quả record được kỳ vọng.

### 4.2 Negative test có đối chứng

Một probe bị timeout có thể do:

1. Pod đích không Ready, server chưa listen.
2. IP/port sai hoặc Pod bị reschedule và đổi IP.
3. `kubectl exec` bị RBAC/API server từ chối hoặc client không có `wget/curl/nc`.
4. DNS lỗi; kết nối còn chưa tới điểm đích muốn thử.
5. CNI không hoạt động, route bị mất, node/firewall chặn ngoài dự kiến.
6. NetworkPolicy hoặc host firewall **đúng là đang chặn**.

Vì vậy, thứ tự kiểm tra tối thiểu là **server self-health → probe tool health → baseline allowed connection → apply deny → denied connection → CNI observation → restore allow → allowed connection**.

### 4.3 Thử kết nối mới, không nhầm với kết nối đã mở

Một số triển khai dùng connection tracking; kết nối đã thiết lập có thể không bị cắt tức thì khi policy thay đổi. Mỗi phép thử nên khởi tạo **kết nối TCP mới** bằng tiến trình probe mới, không tái sử dụng HTTP keep-alive. Chờ policy hội tụ nếu cluster có độ trễ áp dụng, giới hạn số lần thử, ghi timestamps. Không dùng infinite retry làm mất dấu hiệu lỗi.

### 4.4 Ma trận kết quả có trạng thái “không kết luận”

| Quan sát | Kết luận hợp lý |
| --- | --- |
| Positive HTTP 200 khi được phép | `PASS — ALLOW` tại thời điểm thử |
| Negative thất bại và CNI báo policy deny, đối chứng vẫn hoạt động | `PASS — DENY` có bằng chứng mạnh |
| Negative timeout, đối chứng HTTP 200 nhưng không có flow verdict | `OBSERVED DENIAL` phù hợp policy; cần bổ sung flow evidence trước khi khẳng định nguyên nhân chắc chắn |
| Negative trả HTTP 403 | Traffic đã tới lớp HTTP; **FAIL** nếu mục tiêu là chặn L3/L4 |
| Negative bị `kubectl exec` Forbidden | `INCONCLUSIVE` về NetworkPolicy |
| Positive 200 tới sai Pod hoặc Service khác | `FAIL` do đo sai luồng; cần sửa cách chọn đích |
| Negative timeout, positive cũng timeout | `INCONCLUSIVE` hoặc vấn đề sẵn sàng ứng dụng/network, không tự đánh dấu PASS |

## 5. Lab chuẩn bị — mô hình 3 Pod và 2 port đang lắng nghe

Lab tập trung vào **kiểm chứng**, không phải thử tấn công. Sử dụng namespace riêng `net-verify-lab` với ba Pod:

- `server`: phục vụ HTTP trên **hai port 8080 và 9090**, để chứng minh việc port 9090 bị chặn là do chính sách chứ không phải do không có listener.
- `allowed`: nguồn dự kiến được phép tới server TCP/8080.
- `blocked`: nguồn dự kiến phải bị từ chối tới server TCP/8080, mặc dù vẫn có egress tới đích để cô lập tác dụng của ingress phía server.

**Điều kiện:** Linux/macOS/WSL shell có Bash, `kubectl`; cluster **thử nghiệm** được phân quyền tạo namespace/Pod/NetworkPolicy; CNI có enforcement. Có kết nối để pull `python:3.13-alpine` và `busybox:1.36.1` từ registry, hoặc image mirror nội bộ tin cậy. Không tạo Secret, không mở NodePort/LoadBalancer và không gửi traffic tới Internet.

> **Giới hạn:** Ví dụ chỉ phù hợp môi trường thử nghiệm. Khi dùng production, pin image theo digest đã xác minh, dùng account/namespace được kiểm soát và triển khai policy có review, rollout/rollback. Không chạy các bước phá kết nối trên namespace đang phục vụ người dùng.

### Bước 1 — Tạo namespace thử nghiệm

```bash
kubectl create namespace net-verify-lab
kubectl get namespace net-verify-lab
```

Nếu namespace đã tồn tại, xác minh nó là lab của bạn, **không tự xóa hoặc ghi đè** tài nguyên của nhóm khác. Để giữ lệnh ngắn gọn, từ đây dùng:

```bash
NS=net-verify-lab
```

### Bước 2 — Tạo ba Pod

Lưu file `pods.yaml` trong **thư mục lab riêng của người học** (không phải trong repository bài học):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: server
  labels:
    role: server
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.13-alpine
      command:
        - sh
        - -c
        - |
          python -m http.server 8080 --bind 0.0.0.0 --directory /tmp &
          exec python -m http.server 9090 --bind 0.0.0.0 --directory /tmp
      ports:
        - containerPort: 8080
        - containerPort: 9090
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: allowed
  labels:
    role: allowed
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: blocked
  labels:
    role: blocked
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Áp dụng và ghi lại thông tin:

```bash
set -euo pipefail
kubectl apply -n "$NS" -f pods.yaml
kubectl wait -n "$NS" \
  --for=condition=Ready \
  pod/server pod/allowed pod/blocked --timeout=180s
kubectl get pods -n "$NS" -o wide --show-labels
SERVER_IP="$(kubectl get pod server -n "$NS" -o jsonpath='{.status.podIP}')"
test -n "$SERVER_IP"
printf 'Server Pod IP: %s\n' "$SERVER_IP"
```

Trong lab ta sử dụng **Pod IP**, không đi qua Service và không cần DNS. Đây là cách loại trừ ảnh hưởng từ DNS/Service routing để kiểm tra trực tiếp kết nối Pod ↔ Pod. Pod có thể được reschedule và đổi IP; mỗi khi Pod đổi, **resolve lại** `SERVER_IP` trước khi thử.

### Bước 3 — Kiểm chứng bản thân probe và hai listener

Lệnh sau xác nhận HTTP server thật sự trả mã 200 **trên cả hai port** bên trong Pod:

```bash
kubectl exec -n "$NS" server -- python -c \
  'import urllib.request
for port in (8080, 9090):
    response = urllib.request.urlopen(
        f"http://127.0.0.1:{port}/", timeout=3
    )
    assert response.status == 200, (port, response.status)
print("PASS: both listeners healthy")'

kubectl exec -n "$NS" allowed -- sh -c 'command -v wget >/dev/null'
kubectl exec -n "$NS" blocked -- sh -c 'command -v wget >/dev/null'
```

Nếu bước này lỗi, **dừng lab** và kiểm tra Pod logs/readiness/image thay vì tiếp tục đánh dấu `DENY`. Python HTTP server chỉ phục vụ một thư mục thử nghiệm không có dữ liệu nhạy cảm.

### Bước 4 — Hàm probe có phân biệt lỗi

Trong cùng shell Bash, định nghĩa:

```bash
probe_http() {
  local source="$1"
  local port="$2"
  kubectl exec -n "$NS" "$source" -- \
    wget -q -T 3 -O /dev/null "http://$SERVER_IP:$port/"
}

expect_allow() {
  local source="$1" port="$2"
  kubectl exec -n "$NS" "$source" -- true
  if probe_http "$source" "$port"; then
    printf 'PASS ALLOW: %s -> %s:%s\n' "$source" "$SERVER_IP" "$port"
  else
    printf 'FAIL ALLOW: %s -> %s:%s\n' "$source" "$SERVER_IP" "$port" >&2
    return 1
  fi
}

expect_block_observed() {
  local source="$1" port="$2"
  # Kiểm soát: API/exec và probe tool vẫn hoạt động.
  kubectl exec -n "$NS" "$source" -- true
  kubectl exec -n "$NS" "$source" -- sh -c 'command -v wget >/dev/null'
  if probe_http "$source" "$port" >/dev/null 2>&1; then
    printf 'FAIL DENY: %s reached %s:%s\n' "$source" "$SERVER_IP" "$port" >&2
    return 1
  else
    printf 'OBSERVED DENIAL: %s -> %s:%s\n' "$source" "$SERVER_IP" "$port"
  fi
}
```

Hàm thứ hai ghi **OBSERVED DENIAL**, không tự gán nguyên nhân “do CNI đã chặn”. Để nâng lên `PASS — DENY` có căn cứ, cần đảm bảo đối chứng vẫn thành công và, nếu khả thi, **đọc flow verdict từ CNI**. Hàm `expect_allow` cố ý không dựa vào exit code của `kubectl exec -- true` như kết quả mạng; request `wget` phải thật sự thành công.

## 6. Lab kiểm thử — baseline, deny, allow và tách hai chiều

### Bước 5 — Baseline khi chưa có NetworkPolicy

Kiểm thử rằng tất cả các cặp sẽ hoạt động khi **chưa có chính sách nào khác** hạn chế chúng trong namespace:

```bash
expect_allow allowed 8080
expect_allow allowed 9090
expect_allow blocked 8080
```

Nếu bất kỳ probe nào lỗi, không thể dùng kết quả âm của những bước sau làm bằng chứng. Kiểm tra network plugin, container readiness, routing, node firewall và policy mặc định từ cluster.

### Bước 6 — Áp dụng default-deny cho cả ingress và egress

Lưu `default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

```bash
kubectl apply -n "$NS" -f default-deny.yaml
kubectl get networkpolicies -n "$NS"

# Bảo đảm server vẫn khỏe qua localhost bên trong Pod.
kubectl exec -n "$NS" server -- python -c \
  'import urllib.request; assert urllib.request.urlopen("http://127.0.0.1:8080/", timeout=3).status == 200'

expect_block_observed allowed 8080
expect_block_observed blocked 8080
```

**Kỳ vọng:** cả hai nguồn không tới được server theo Pod IP; DNS không tham gia. Nếu vẫn tới được, có thể CNI không thực thi policy, còn policy allow ở namespace hoặc không đúng nhãn/đường mạng. Đợi CNI áp dụng rule theo giới hạn hợp lý, kiểm tra các NetworkPolicy đang chọn Pod và quan sát flow, **không mở `allow-all` để sửa tạm**.

### Bước 7 — Chỉ mở egress từ hai nguồn; giữ ingress ở server bị chặn

Mục đích là chứng minh **egress cho phép không thể tự vượt ingress bị cô lập**. Lưu `probes-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-probes-egress
spec:
  podSelector:
    matchExpressions:
      - key: role
        operator: In
        values: ["allowed", "blocked"]
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              role: server
      ports:
        - protocol: TCP
          port: 8080
        - protocol: TCP
          port: 9090
```

```bash
kubectl apply -n "$NS" -f probes-egress.yaml
expect_block_observed allowed 8080
expect_block_observed blocked 8080
```

Đến đây, egress từ cả hai probe tới server trên TCP/8080 và TCP/9090 đã được **cho phép bởi policy egress**; server vẫn không có allow ingress. Vì vậy thất bại (kèm flow verdict phù hợp) chứng minh kiểm soát **ingress của đích** có hiệu lực độc lập.

### Bước 8 — Chỉ mở ingress từ allowed tới TCP/8080

Lưu `allow-server-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-server-ingress
spec:
  podSelector:
    matchLabels:
      role: server
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: allowed
      ports:
        - protocol: TCP
          port: 8080
```

Kiểm tra cả **nguồn** và **port**, thay vì chỉ test một đường dương:

```bash
kubectl apply -n "$NS" -f allow-server-ingress.yaml
expect_allow allowed 8080
expect_block_observed blocked 8080
expect_block_observed allowed 9090
```

**Lý do ba kết quả có ý nghĩa:**

- `allowed → server:8080` thành công: egress phía nguồn và ingress phía đích đều cho phép.
- `blocked → server:8080` thất bại: phía nguồn vẫn có egress đến 8080, nhưng **không nằm trong selector ingress** phía đích.
- `allowed → server:9090` thất bại: 9090 **có listener hoạt động** (đã đối chứng ở bước 3/5) và nguồn có egress tới 9090, nhưng ingress chỉ mở TCP/8080.

Một kết quả âm vẫn có thể do lỗi CNI/network khác; đối chiếu các đường dương và CNI flow log để kết luận về tác động của policy.

### Bước 9 — Bỏ egress allow, giữ ingress allow: chứng minh vai trò nguồn

```bash
# Chỉ trong namespace lab của bạn.
kubectl delete networkpolicy allow-probes-egress -n "$NS"

# Server vẫn cho ingress từ allowed:8080 nhưng nguồn đã mất egress allow.
expect_block_observed allowed 8080

# Khôi phục chính sách đã review; đường được phép phải hoạt động lại.
kubectl apply -n "$NS" -f probes-egress.yaml
expect_allow allowed 8080
```

Thao tác này cô lập biến số **egress ở nguồn**, nhờ ingress allow của server vẫn giữ nguyên. Sau khi khôi phục, nếu `expect_allow` không thành công thì **chưa thể kết luận lab PASS**; kiểm tra lại networkpolicy object, CNI rule propagation, server health và namespace labels.

### Bước 10 — Bảng ghi nhận kết quả lab

| Giai đoạn | Nguồn → đích | Kỳ vọng | Giải thích nếu đúng |
| --- | --- | --- | --- |
| Baseline | `allowed → server:8080` | ALLOW | Xác nhận probe và listener |
| Baseline | `allowed → server:9090` | ALLOW | Xác nhận port dùng test âm thật sự mở |
| Baseline | `blocked → server:8080` | ALLOW | Xác nhận nguồn `blocked` có mạng ban đầu |
| Default-deny | `allowed → server:8080` | DENY | Không có allow ở hai hướng |
| Egress-only | `allowed → server:8080` | DENY | Ingress của server vẫn chặn |
| Egress + ingress | `allowed → server:8080` | ALLOW | Cả hai phía cho phép |
| Egress + ingress | `blocked → server:8080` | DENY | Selector nguồn của ingress có tác dụng |
| Egress + ingress | `allowed → server:9090` | DENY | Rule giới hạn TCP destination port |
| Xóa egress | `allowed → server:8080` | DENY | Egress của nguồn có tác dụng |
| Khôi phục egress | `allowed → server:8080` | ALLOW | Không làm hỏng luồng nghiệp vụ |

Lưu timestamps, tên cluster/namespace, phiên bản CNI, image digest, labels, danh sách policy và kết quả probe. Nếu CNI cung cấp log flow, lưu verdict tương ứng vào nơi có quyền truy cập phù hợp, không đưa dữ liệu nhạy cảm vào artifact công khai.

### Bước 11 — Thu dọn đúng tài nguyên lab

```bash
# Chỉ xóa nếu namespace thuộc quyền sở hữu lab và không có workload khác.
kubectl delete namespace net-verify-lab
```

Không xóa namespace chung để dọn lab. Các file YAML được hướng dẫn tạo nằm trong thư mục riêng của người thực hành, không phải yêu cầu sửa các file học liệu khác.

## 7. Kiểm chứng network policy giữa namespace

Lab ở trên dùng `podSelector` cùng namespace. Hệ thống thật thường cần giao tiếp `ingress-system → payments`, `frontend → backend` hoặc `monitoring → exporter` qua nhiều namespace. Khi đó phải kiểm thử cả **namespace được phép** và **namespace cùng nhãn Pod nhưng không được phép**.

Ví dụ một policy **trong namespace backend** chỉ cho phép Pod `app=gateway` thuộc namespace có nhãn `team=edge` tới TCP/8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-ingress-from-edge-gateway
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              team: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

Vì hai selector nằm trong **cùng một `from` item**, điều kiện là **AND**. Nếu tách thành hai item, chúng trở thành **OR**, có thể mở quyền cho mọi Pod trong namespace `team=edge` **hoặc** mọi Pod `app=gateway` của namespace backend — khác hoàn toàn chính sách mong muốn.

Ma trận kiểm thử:

| Pod nguồn | Namespace nguồn | Nhãn Pod | Kỳ vọng tới backend:8080 |
| --- | --- | --- | --- |
| `gateway-prod` | `edge` với `team=edge` | `app=gateway` | ALLOW |
| `unrelated` | `edge` với `team=edge` | `app=other` | DENY |
| `fake-gateway` | `sandbox` với `team=sandbox` | `app=gateway` | DENY |

Trong kiểm thử thật, tạo hai nguồn âm **đã xác minh egress tới đích** để tránh nhầm lỗi do chính sách egress nguồn. Sau đó xem ingress verdict của backend. Các nhãn Pod/namespace phải được **quản trị bằng RBAC/admission**: nếu bên không tin cậy có quyền tự gắn `team=edge`, chính sách dựa trên nhãn không tạo ra ranh giới tin cậy mong muốn.

## 8. Kiểm chứng DNS, TCP/UDP, FQDN và egress bên ngoài

### 8.1 Tách bước DNS khỏi bước kết nối

Khi một Pod không thể gọi `https://api.partner.example`, ít nhất bốn lớp có thể lỗi: phân giải DNS, routing/TCP, TLS và HTTP auth. Không nên đánh dấu `DENY` ở NetworkPolicy chỉ vì ứng dụng báo “could not resolve host”.

Quy trình tách riêng:

1. Kiểm tra DNS resolver thật của Pod (DNS Service/NodeLocal DNSCache/proxy), kiểm tra `/etc/resolv.conf` nếu có quyền.
2. Kiểm tra một truy vấn tên miền thử nghiệm mà tổ chức kiểm soát, ghi rõ resolver và kết quả.
3. Kiểm tra TCP tới **IP/port** của endpoint thử nghiệm đã được phép.
4. Kiểm tra TLS hostname/certificate, HTTP status và quyền API ở lớp ứng dụng.

Ví dụ lệnh mang tính minh họa, yêu cầu Pod có các công cụ tương ứng:

```bash
# Tất cả chạy trên namespace thử nghiệm và endpoint do tổ chức kiểm soát.
kubectl exec -n "$NS" allowed -- cat /etc/resolv.conf
kubectl exec -n "$NS" allowed -- nslookup kubernetes.default.svc.cluster.local
```

Với default-deny egress, DNS có thể bị chặn đến khi thêm rule UDP **và** TCP port 53 cho resolver thật. Nếu cluster dùng NodeLocal DNSCache hoặc host-network DNS, policy chỉ chọn Pod CoreDNS trong `kube-system` có thể **không khớp đường đi DNS**; cần xác minh cụ thể theo CNI và topology. `nslookup` thành công chưa chứng minh ứng dụng được phép kết nối tới IP trả về.

### 8.2 UDP không kiểm tra như TCP

UDP không có TCP handshake. Một gói tin UDP được gửi thành công **không chứng minh đích nhận**, và một timeout có thể đến từ ứng dụng không phản hồi. Khi kiểm tra UDP:

- Dùng dịch vụ thử nghiệm có phản hồi xác định (ví dụ DNS do bạn kiểm soát hoặc UDP echo server trong lab).
- Xác minh cả request và response, port và giao thức UDP, cùng CNI flow verdict nếu có.
- Không dùng `nc -z` TCP rồi tuyên bố policy UDP đã được kiểm chứng.

### 8.3 NetworkPolicy chuẩn không kiểm soát trực tiếp FQDN

Kubernetes `NetworkPolicy` tiêu chuẩn hỗ trợ Pod/namespace selector, `ipBlock`, port và protocol; **không có allowlist trực tiếp theo hostname, URL path hay certificate identity**. Nếu yêu cầu egress `api.partner.example`, có thể dùng:

- Egress proxy/gateway kiểm soát hostname/HTTP destination và TLS, với audit và xác thực.
- FQDN-aware policy của CNI nếu môi trường hỗ trợ, sau khi kiểm tra cơ chế DNS observation, TTL, cache và IPv6.
- IP/CIDR do tổ chức quản lý khi endpoint cố định; phải xét thay đổi IP và cloud NAT.

Không coi `TCP 443 → 0.0.0.0/0` là egress allowlist phù hợp; nó cho phép rất nhiều đích không liên quan. Với IPv6, thử `::/0` và IPv6 CIDR riêng nếu cluster dual-stack; chính sách chỉ cover IPv4 có thể bỏ sót đường IPv6.

### 8.4 Đích kiểm thử an toàn và metadata endpoint

Khi test rằng egress ra ngoài phải bị chặn, hãy dùng **endpoint canary thuộc quyền kiểm soát của tổ chức/lab**, không gửi request thử tới tài sản người khác. Với các endpoint metadata hoặc API node, ưu tiên kiểm tra policy/firewall, flow logging và cơ chế metadata-hardening được cloud hỗ trợ; không thử trích xuất credential hay dữ liệu nhạy cảm.

Lưu lượng Pod ↔ node, host-network workload, SNAT/DNAT qua Service, NAT gateway và egress proxy có thể được CNI xử lý khác traffic Pod ↔ Pod. Một bài test tới Pod IP trong lab **không thay thế** bộ kiểm chứng Internet, node và LoadBalancer.

## 9. Docker và cổng host: kiểm chứng từ ngoài vào

Kiểm chứng ingress Docker cần phân biệt **dịch vụ trong container**, **cổng host được publish** và **firewall từ máy ngoài**.

Ví dụ chỉ mở HTTP trên loopback của Docker host:

```bash
# Trên host lab, với port 18080 chưa sử dụng:
docker run -d --rm --name verify-loopback \
  -p 127.0.0.1:18080:80 nginx:stable-alpine

docker port verify-loopback
docker inspect --format '{{json .NetworkSettings.Ports}}' verify-loopback
curl --fail --max-time 3 http://127.0.0.1:18080/ -o /dev/null
```

Ba kiểm tra tương ứng:

| Probe | Nguồn kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Container nội bộ tới port 80 | Container trong network cho phép | ALLOW |
| `curl` tới `127.0.0.1:18080` trên Docker host | Chính host | ALLOW |
| Máy thứ hai trong mạng lab tới IP LAN của Docker host port 18080 | Máy thứ hai được cấp phép | DENY theo binding và firewall được cấu hình |

Lệnh kiểm thử từ **máy thứ hai** (chỉ trên mạng thử nghiệm được cho phép):

```bash
# Thay <DOCKER_HOST_LAN_IP> bằng IP LAN thật của host lab.
# Không dùng IP công cộng hay quét dải mạng.
curl --connect-timeout 3 --max-time 5 \
  "http://<DOCKER_HOST_LAN_IP>:18080/"
```

Lệnh từ máy ngoài dự kiến **không** kết nối được; để kết luận mạnh cần kiểm tra host có route và firewall hoạt động, trong khi probe localhost vẫn thành công. Docker Desktop trên Windows/macOS có đường forward port qua VM; Docker Engine cũ từng có ngoại lệ tiếp cận loopback-published port từ máy cùng L2 trong một số cấu hình. **Luôn kiểm chứng từ mạng ngoài thật** và dùng host/cloud firewall như một lớp bảo vệ độc lập.

```bash
docker rm -f verify-loopback
```

Nếu container dùng `--network host`, port publishing `-p` thường không còn ý nghĩa; cần kiểm tra trực tiếp listeners trên host và giới hạn quyền. NetworkPolicy Kubernetes tiêu chuẩn cũng có giới hạn với host-network Pod tùy CNI.

## 10. Tự động hóa bộ kiểm chứng trong CI/GitOps

Để không dựa vào kiểm tra thủ công, định nghĩa **test case có kỳ vọng rõ**, chạy sau khi workload và NetworkPolicy hội tụ trong cluster staging. Một ví dụ cấu trúc dữ liệu kiểm thử:

```yaml
tests:
  - id: frontend-to-api
    source: {namespace: web, podLabel: "app=frontend"}
    target: {namespace: backend, service: api, port: 8080, protocol: TCP}
    expect: allow
    response: "http:200"
  - id: sandbox-to-api
    source: {namespace: sandbox, podLabel: "app=probe"}
    target: {namespace: backend, service: api, port: 8080, protocol: TCP}
    expect: deny
    requireControl: true
  - id: api-to-unapproved-egress
    source: {namespace: backend, podLabel: "app=api"}
    target: {ip: "<owned-canary-ip>", port: 443, protocol: TCP}
    expect: deny
    requireControl: true
```

Đây là **schema minh họa** cho hệ thống kiểm thử tự xây dựng, không phải file đầu vào mặc định của `kubectl` hay một tool có sẵn. Một CI harness thật phải chọn đúng Pod theo label, resolve Service/Pod IP, tạo probe mới và ghi lại evidence.

### Cổng CI gợi ý

```mermaid
flowchart TD
    A["PR thay đổi network policy / workload"] --> B["Validate YAML, selectors, policyTypes"]
    B --> C["Review các đường mới được cho phép"]
    C --> D["Deploy vào namespace/cluster staging"]
    D --> E["Đợi workload Ready và CNI hội tụ"]
    E --> F["Run ALLOW controls"]
    F --> G{"Control pass?"}
    G -- "Không" --> X["INCONCLUSIVE / FAIL: dừng release"]
    G -- "Có" --> H["Run DENY probes"]
    H --> I{"Không có đường cấm nào mở?"}
    I -- "Không" --> X
    I -- "Có" --> J["Review CNI verdict / flow logs"]
    J --> K{"Evidence đủ?"}
    K -- "Không" --> X
    K -- "Có" --> L["Ghi báo cáo, yêu cầu approval"]
```

**Nguyên tắc thực thi:**

- Positive test sai là **FAIL**; negative test kết nối được cũng là **FAIL**.
- Probe hỏng, thiếu quyền, CNI không hỗ trợ hoặc không rõ nguyên nhân là **INCONCLUSIVE** và **không cho qua gate**.
- Chạy test trong namespace cô lập; job được cấp quyền tối thiểu để `get/list/exec` đúng Pod, đọc NetworkPolicy và quan sát flow cần thiết.
- Không tạo wildcard network policy `allow all` trong môi trường production để chạy test.
- Lưu bản ghi gồm commit/GitOps revision, image digest, namespace, nhãn Pod, policy version, CNI version, timestamp, nguồn/đích/port, exit code, HTTP status và verdict. Che thông tin nhạy cảm trong output; không upload kubeconfig/ServiceAccount token.
- Kiểm thử lại sau thay đổi CNI, upgrade Kubernetes, ingress controller, DNS architecture, firewall, service mesh, egress gateway hoặc network topology.

### Kiểm chứng negative theo nhiều lớp

Với một testcase `DENY`, nên đo ít nhất:

1. **Control của server:** endpoint có listener và trả đúng khi truy cập từ nguồn cho phép.
2. **Control của probe:** có tool và `kubectl exec` vẫn hoạt động.
3. **Đường bị cấm:** tạo kết nối mới từ nguồn không được phép tới đúng IP/port.
4. **Đối chiếu:** CNI có verdict DROP/REJECT tương ứng, hoặc gateway/firewall có bản ghi chặn; nếu chưa có log thì nêu rõ mức độ chứng cứ.
5. **Khôi phục:** sau thay đổi policy có chủ đích, thử lại một đường ALLOW để phát hiện policy gây gián đoạn.

Đặc biệt lưu ý: timeout có thể do **lỗi hạ tầng**, chứ không phải do **bảo mật đúng**. Không dùng “command exited nonzero” làm tiêu chí duy nhất cho độ tin cậy của hệ thống.

## 11. Xử lý sự cố khi kết quả trái ma trận

### Trường hợp A — Kết nối phải bị chặn nhưng vẫn thành công

1. Xác minh không kiểm thử nhầm Pod/port/namespace: kiểm tra `kubectl get pods -o wide --show-labels`.
2. Đọc **toàn bộ** NetworkPolicy chọn Pod theo hướng ingress/egress. NetworkPolicy chuẩn là phép hợp của allow rule; một policy `allow-all` khác có thể mở đường.
3. Xem podSelector, namespaceSelector có đang biểu diễn AND/OR như mong muốn không; xác minh nhãn Pod/namespace do ai có quyền thay đổi.
4. Kiểm tra CNI support/enforcement, pod hostNetwork, đường Service/NAT, IPv6, traffic tới node và network plugin exceptions.
5. Đối chiếu CNI flow logs/verdict; xác nhận đây là kết nối mới, không phải kết nối cũ còn conntrack.
6. Thu hẹp rule thừa hoặc sửa policy theo review, thử lại cả positive và negative để tránh chặn nhầm luồng nghiệp vụ.

### Trường hợp B — Kết nối phải được phép nhưng bị chặn

1. Kiểm tra application health, listener port, protocol, Pod Ready và endpoint; tránh sửa policy khi ứng dụng đang lỗi.
2. Kiểm tra source egress và destination ingress, kể cả default-deny ở cả hai phía.
3. Nếu gọi bằng hostname, xác minh DNS, NodeLocal DNSCache, UDP/TCP 53 rồi thử tới IP.
4. Kiểm tra `Service`, `targetPort`, selector/endpoints, NAT/SNAT và network policy của gateway nếu traffic qua controller.
5. Kiểm tra flow logs và chi tiết lỗi (DNS failure, TCP timeout, connection refused, HTTP 401/403/5xx), không nhập nhằng giữa các lớp.
6. Bổ sung **rule hẹp nhất** cần thiết, chạy lại matrix ALLOW/DENY và audit thay đổi.

### Trường hợp C — Kết quả không nhất quán theo thời gian

Xem khả năng CNI policy propagation, Pod bị reschedule đổi IP, Service endpoint thay đổi, DNS TTL/cache, IP của external endpoint bị rotate, node khác nhau, MTU, source NAT, session/conntrack hoặc network path không đối xứng. Ghi kết quả trên nhiều node/replica nhưng với số lần thử có giới hạn; phải đánh dấu `INCONCLUSIVE` nếu chưa xác định được nguyên nhân.

## 12. Ứng phó khi phát hiện rò rỉ đường egress

Giả sử ma trận quy định Pod `api` chỉ được kết nối database và egress gateway, nhưng quan sát flow thấy kết nối trực tiếp tới IP lạ:

1. **Ghi nhận:** Pod UID, namespace, image digest, node, ServiceAccount, thời điểm, IP/port đích, policy snapshot và CNI/gateway verdict; hạn chế đưa payload nhạy cảm vào log/ticket.
2. **Khoanh vùng:** xác nhận IP có thuộc allowlist hoặc là gateway/proxy sau NAT; phân biệt health check, DNS, telemetry với traffic bất thường.
3. **Hạn chế kết nối:** sử dụng policy/CNI/firewall theo runbook, đánh giá ảnh hưởng đến luồng ALLOW; không xóa bừa toàn bộ policy trong sự cố.
4. **Bảo vệ secrets:** nếu nghi dữ liệu xác thực bị lộ, phối hợp thu hồi/rotate token, đánh giá truy cập tiếp theo và audit ServiceAccount/RBAC.
5. **Tìm gốc:** xác định lỗ hổng ứng dụng, dependency, image, runtime configuration hoặc quyền bị lợi dụng; đối chiếu network logs, runtime alerts và build provenance khi cần.
6. **Khôi phục:** triển khai image đã xác minh, siết allowlist, chạy lại ma trận positive/negative và giám sát nguy cơ tái diễn.
7. **Hậu kiểm:** cập nhật test case, cảnh báo drift và quy trình approval ngoại lệ theo chủ sở hữu/thời hạn.

Kiểm tra network không chứng minh rằng dữ liệu chưa bị rò trước thời điểm test. Đây là **bằng chứng về hành vi tại thời điểm quan sát**, cần kết hợp giám sát liên tục và điều tra sự cố.

## 13. Những sai lầm thường gặp khi kiểm chứng

| Sai lầm | Vì sao kết luận sai | Sửa thế nào |
| --- | --- | --- |
| Chỉ chạy `kubectl apply` rồi ghi “đã chặn” | API server nhận YAML không chứng minh dataplane | Probe thực và xem CNI policy enforcement |
| Chỉ test cổng chưa có listener | Fail có thể do service đóng, không do policy | Mở hai port trong lab và test baseline cả hai |
| Chỉ test negative, không có positive control | Server chết vẫn làm negative “thành công” | Kiểm tra health và đường được phép trước/sau |
| Dùng `wget` lỗi vì không cài tool | Exit code khác 0 bị hiểu nhầm là policy deny | Kiểm tra command/tool và `kubectl exec` |
| Dùng HTTP 403 làm bằng chứng network deny | HTTP response chỉ xuất hiện khi L7 nhận request | Phân biệt L4 block và app/gateway auth |
| Chỉ kiểm tra ingress, bỏ egress | Pod bị xâm nhập vẫn có thể outbound | Ma trận hai chiều và bài test egress riêng |
| Đánh giá policy như danh sách có thứ tự | Standard NetworkPolicy là phép hợp allow rules | Xem toàn bộ policy chọn Pod |
| Nhầm OR/AND trong selectors | Vô tình mở rộng nguồn được phép | Kiểm tra YAML indentation, test namespace âm |
| Chỉ kiểm tra IPv4 | Dual-stack có thể cho lưu lượng qua IPv6 | Bổ sung test IPv6 và policy CIDR phù hợp |
| Cho rằng ClusterIP/Ingress tự xác thực caller | Định tuyến không thay thế authorization | Kiểm tra policy mạng **và** auth/TLS ứng dụng |
| Kiểm thử Pod IP rồi kết luận external LB an toàn | Bỏ qua NodePort, NAT, cloud firewall, ingress controller | Thử đúng từng đường truy cập thực |
| Dùng host-network Pod làm probe thông thường | Host network có hành vi chính sách khác Pod network | Chọn probe Pod network, kiểm tra host path riêng |
| Chỉ kiểm tra một lần sau deploy | Drift từ policy, labels, CNI hoặc topology có thể mở đường | Tự động hóa, audit và kiểm thử định kỳ |

## 14. Checklist kiểm chứng trước khi phát hành

- [ ] Có ma trận các kết nối **ALLOW và DENY** theo nguồn/đích/giao thức/cổng/chiều, được chủ dịch vụ duyệt.
- [ ] Biết chính xác Pod, namespace, labels, image digest và CNI version đang kiểm tra.
- [ ] Đã xác minh ứng dụng đích thật sự lắng nghe và phản hồi trên **cổng dùng test âm**.
- [ ] Có ít nhất một positive control đang hoạt động cho mỗi loại endpoint.
- [ ] Probe tool và quyền `kubectl exec`/API/ServiceAccount đủ để chạy, không dùng lỗi RBAC làm tín hiệu deny.
- [ ] Các policy được áp dụng trong namespace thử nghiệm, CNI có thực thi `Ingress` và `Egress`.
- [ ] Kiểm tra **cả hai phía** cho kết nối Pod↔Pod: egress nguồn và ingress đích.
- [ ] Với kết nối bị chặn, kiểm tra từ **nguồn sai** tới đúng port và từ **nguồn đúng** tới port sai đã có listener.
- [ ] Với đường được phép, ghi nhận HTTP/TCP/UDP kết quả phù hợp, không chỉ ping hoặc `exec true`.
- [ ] Đối chiếu verdict trong CNI/host/gateway nếu có; timeout không rõ nguyên nhân được ghi `INCONCLUSIVE`.
- [ ] Đã kiểm tra DNS, Service VIP, SNAT/DNAT, node/host-network, egress proxy và IPv6 nếu các đường này thuộc phạm vi.
- [ ] Không gửi probe tới endpoint không thuộc quyền kiểm soát; không làm gián đoạn production để chạy bài test.
- [ ] Đã lưu timestamps, policy snapshot, kết quả dương/âm, version và lý do ngoại lệ trong nơi lưu an toàn.
- [ ] CI/GitOps từ chối release nếu positive fail, negative thông, hoặc test không kết luận được.
- [ ] Có kế hoạch rollback, xử lý incident, rescan image và tái kiểm chứng sau thay đổi CNI/topology.

## 15. Câu hỏi tự kiểm tra

1. Tại sao `kubectl get networkpolicy` cho thấy policy tồn tại không đồng nghĩa traffic bị chặn?
2. Tại sao negative test cần một port thật sự đang lắng nghe? Nếu port đóng thì kết luận nào là hợp lý?
3. Vì sao HTTP `403` không thể được coi là bằng chứng NetworkPolicy chặn ở L4?
4. Trong lab, vì sao ở bước “egress-only” kết nối từ `allowed` tới server vẫn phải thất bại?
5. Vì sao `blocked → server:8080` phải thất bại dù egress của `blocked` đã được phép?
6. Bước nào chứng minh độc lập tác dụng của egress phía nguồn?
7. Khi cả positive và negative đều timeout, trạng thái nào cần ghi thay vì PASS?
8. Vì sao phép thử DNS thành công chưa chứng minh TCP/443 tới endpoint ngoài đã được phép?
9. Khi thử external endpoint thay đổi IP, điểm yếu của NetworkPolicy `ipBlock` tĩnh là gì?
10. Một policy `allow-all` mới được thêm có thể ảnh hưởng default-deny cũ như thế nào?
11. Tại sao cần kiểm tra hostNetwork, NAT, IPv6 và nguồn ngoài cluster riêng với Pod↔Pod?
12. Nếu CNI không cung cấp deny verdict, cần trình bày giới hạn bằng chứng như thế nào?
13. Khi thay đổi policy làm đứt đường hợp lệ, bạn kiểm tra theo thứ tự nào trước khi thêm rule?
14. Những thông tin nào phải được ghi lại để tái tạo và đánh giá một kết quả `PASS — DENY`?

## Tài liệu tham khảo

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): cách chọn Pod, policyTypes, allow rule, vấn đề kết nối tới node và NAT.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): Service VIP, endpoints và các loại Service.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): phân giải tên, cấu hình DNS trong Pod.
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/): thực hành kiểm tra DNS, Service và endpoint.
- [Docker — Publishing and exposing ports](https://docs.docker.com/engine/network/port-publishing/): bind port host, phạm vi mạng và giới hạn của loopback.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): kết nối container trong mạng bridge.

**Ghi nhớ:** Bảo mật mạng container không được đánh giá chỉ bằng việc “có NetworkPolicy”. Phải **chứng minh đường hợp lệ hoạt động, đường không hợp lệ không đi qua, và xác định nguyên nhân bằng kiểm thử có đối chứng**. Kiểm tra đúng nguồn, đích, giao thức, port, cả ingress/egress và các đường DNS/NAT/host-network liên quan; lưu lại bằng chứng để chính sách luôn có thể được kiểm chứng và cải thiện trong vận hành.
