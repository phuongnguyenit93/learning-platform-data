# Kết nối kho bí mật bên ngoài và danh tính ngắn hạn

> **Chương:** Quản lý bí mật  
> **Bài học:** Kết nối kho bí mật bên ngoài và danh tính ngắn hạn  
> **Phạm vi:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container từ build, phân phối đến runtime; tập trung vào cách workload và CI truy cập bí mật mà không phải mang theo khóa truy cập lâu dài trong image, repository hay manifest.

## 1. Vấn đề cần giải quyết

Một ứng dụng chạy trong Kubernetes phải kết nối cơ sở dữ liệu, gọi API thanh toán hoặc kéo gói từ registry riêng. Cách thuận tiện nhưng nguy hiểm là tạo một khóa truy cập dùng nhiều tháng, đặt nó trong `.env`, khai báo `ENV` ở Dockerfile hoặc lưu trực tiếp trong YAML Deployment. Khóa này dễ đi theo image, log, cache build, file cấu hình, bản sao lưu và nhiều môi trường; khi bị lộ, người tấn công có thể tiếp tục sử dụng cho đến khi khóa bị thu hồi.

Mô hình tốt hơn gồm **hai cơ chế tách biệt**:

1. **Danh tính workload ngắn hạn:** container chứng minh danh tính của chính nó bằng token được cấp có thời hạn và đối tượng nhận cụ thể; hệ thống bên ngoài kiểm tra danh tính đó và cho phép truy cập theo chính sách.
2. **Kho bí mật bên ngoài (external secrets store):** mật khẩu, khóa API, chứng chỉ hoặc thông tin đăng nhập động được quản lý, phân quyền, ghi audit và xoay vòng tại một hệ thống chuyên trách, chẳng hạn HashiCorp Vault, AWS Secrets Manager, Azure Key Vault hoặc Google Secret Manager.

Mấu chốt là **không cần gắn một access key dài hạn vào Pod để Pod có thể lấy một bí mật**. Tuy vậy, danh tính ngắn hạn không tự động khiến bí mật được lấy về cũng ngắn hạn: mật khẩu tĩnh trong kho vẫn là mật khẩu tĩnh nếu không có cơ chế rotate. Cần thiết kế và kiểm chứng cả hai vòng đời.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Vẽ được luồng tin cậy từ Kubernetes ServiceAccount hoặc CI workload đến identity provider, kho bí mật và ứng dụng.
- Phân biệt token ServiceAccount, token truy cập của cloud/Vault, secret tĩnh và thông tin đăng nhập động có lease.
- Giải thích các trường `issuer`, `subject`, `audience`, `expiration` và quyền liên kết (binding) trong xác thực OIDC/workload identity.
- Chọn giữa SDK trực tiếp, Secrets Store CSI Driver, External Secrets Operator và Vault Agent theo mô hình rủi ro.
- Cấu hình ví dụ ServiceAccount token có thời hạn và kết nối kho bí mật theo nguyên tắc quyền tối thiểu.
- Đo được khả năng xoay vòng, thu hồi, audit, khả năng khởi động khi kho bí mật gặp sự cố và phạm vi ảnh hưởng khi token bị lộ.

**Điều kiện thực hành:** hiểu Pod, ServiceAccount, RBAC, Secret, Kubernetes volume và thao tác `kubectl` cơ bản. Các lab dùng namespace thử nghiệm; lab kết nối kho AWS thực tế cần EKS, quyền IAM và External Secrets Operator (ESO) đã được quản trị viên thiết lập. Không sử dụng khóa hay mật khẩu sản xuất trong ví dụ.

## 2. Làm rõ ba khái niệm dễ bị lẫn

| Đối tượng | Ví dụ | Mục đích | Ai cấp/quản lý? | Vòng đời |
| --- | --- | --- | --- | --- |
| **Danh tính workload** | `system:serviceaccount:secrets-lab:orders-api` | Xác định workload nào đang yêu cầu quyền | Kubernetes và bộ kiểm tra danh tính bên ngoài | Gắn với service account và chính sách |
| **Bằng chứng danh tính có thời hạn** | Projected ServiceAccount JWT | Trình cho identity provider để đổi lấy quyền phù hợp | Kubernetes TokenRequest / kubelet | Có `exp`, `aud` và ràng buộc với đối tượng |
| **Phiên truy cập bên ngoài** | AWS STS credentials, Vault token, OAuth access token | Gọi API được cho phép tại kho bí mật | Cloud STS, Vault hoặc identity provider | TTL, scope/policy và khả năng thu hồi tùy hệ thống |
| **Bí mật ứng dụng** | Mật khẩu DB, API key, TLS private key | Xác thực ứng dụng tới hệ thống đích | Kho bí mật/CA/database | Có thể tĩnh hoặc động |
| **Thông tin đăng nhập động** | User/password DB do Vault tạo theo lease | Cấp quyền giới hạn thời gian hoặc kết nối | Secret engine/broker | TTL, gia hạn/thu hồi theo lease và hệ thống đích |

Ví dụ: Pod có token Kubernetes hiệu lực 10 phút, đổi token này lấy phiên Vault hiệu lực 15 phút rồi đọc một **mật khẩu DB tĩnh** đã tồn tại 180 ngày. Token và phiên Vault là ngắn hạn nhưng mật khẩu DB vẫn có thể dùng lâu. Muốn giảm nguy cơ, cần rotate mật khẩu DB hoặc cấp thông tin DB động có TTL, đồng thời quản lý kết nối ứng dụng khi quyền hết hạn.

### 2.1. OIDC và các claim thường gặp

Một JWT thường có ba phần header, payload và signature. **Giải mã payload chỉ để quan sát, không phải xác minh chữ ký hoặc độ tin cậy.** Bên nhận token cần xác minh chữ ký với khóa tin cậy, nguồn phát hành, đối tượng nhận, thời gian hiệu lực và các điều kiện ràng buộc khác.

| Claim | Câu hỏi cần trả lời | Ví dụ minh họa |
| --- | --- | --- |
| `iss` — issuer | Ai đã phát hành token? | OIDC issuer của Kubernetes cluster |
| `sub` — subject | Danh tính cụ thể nào? | `system:serviceaccount:secrets-lab:orders-api` |
| `aud` — audience | Token dành cho dịch vụ nào? | `sts.amazonaws.com` hoặc audience do Vault cấu hình |
| `iat`, `nbf`, `exp` | Token được phát hành, bắt đầu và hết hạn khi nào? | Có thể là token hiệu lực khoảng 10 phút |
| Claims ràng buộc Pod (nếu có) | Token có gắn với Pod/UID cụ thể không? | Thông tin Kubernetes trong JWT bound token |

Không đủ để chỉ kiểm tra chữ ký hợp lệ: token dành cho Kubernetes API không nên được chấp nhận mặc nhiên bởi kho bí mật nếu `aud` không đúng. Tương tự, chỉ tin cậy `sub` dạng namespace rộng sẽ tạo đường truy cập cho Pod không mong muốn.

### 2.2. Các vòng đời phải được quản lý riêng

```text
Kubelet / TokenRequest
    | phát hành, xoay vòng projected JWT
    v
Identity provider / Token exchange
    | xác minh issuer + audience + subject + trust policy
    | cấp phiên truy cập/STS/Vault token
    v
External secrets store
    | kiểm tra policy, ghi audit, trả secret hoặc cấp lease động
    v
Ứng dụng / file mount / Kubernetes Secret
    | sử dụng và cập nhật khi dữ liệu thay đổi
    v
Hệ thống đích (DB, API, registry)
```

**Khi JWT hết hạn:** workload cần có token mới để tiếp tục đổi phiên. **Khi phiên STS/Vault hết hạn:** client hoặc agent cần xin phiên mới. **Khi mật khẩu DB được rotate:** ứng dụng cần nhận mật khẩu mới và xử lý kết nối đang mở. Ba sự kiện không nhất thiết xảy ra cùng lúc.

## 3. Vì sao nên kết nối kho bí mật bên ngoài?

Kho bí mật chuyên trách có thể cung cấp phân quyền theo đường dẫn/tài nguyên, version, mã hóa, audit, rotation, revocation, dynamic credentials hoặc PKI. Tính năng cụ thể phụ thuộc dịch vụ và cách triển khai.

Các nguồn thường dùng:

- **HashiCorp Vault:** xác thực qua Kubernetes/OIDC, policy, KV secrets, secret engine tạo credential DB động, lease và khả năng thu hồi.
- **AWS Secrets Manager:** quản lý secret có version, rotation theo cấu hình, tích hợp AWS IAM/KMS; các workload EKS có thể dùng vai trò IAM liên kết với ServiceAccount hoặc cơ chế Pod Identity được quản trị thiết lập.
- **Azure Key Vault:** secrets, keys, certificates, tích hợp Entra workload identity và Azure RBAC/access policies theo mô hình được chọn.
- **Google Secret Manager:** version và IAM trên secret; workload GKE có thể dùng Workload Identity Federation for GKE để nhận danh tính phù hợp.
- **Hệ thống tự vận hành:** có thể phù hợp khi có yêu cầu kiểm soát riêng nhưng cần quản trị HA, mã hóa, backup, audit, upgrade và phục hồi.

**Kho bên ngoài không đồng nghĩa với dữ liệu luôn ở bên ngoài cluster.** Nếu ESO sao chép giá trị về Kubernetes Secret, bản sao tồn tại trong API/etcd. Nếu agent ghi xuống filesystem dùng chung, bí mật tồn tại trong volume trong thời gian chạy. Nếu client gọi SDK, bí mật hiện diện trong memory của process. Cần chọn đường phân phối theo nơi cần giữ secret và khả năng refresh của ứng dụng.

## 4. Luồng tin cậy từ workload tới secret store

```mermaid
flowchart LR
    P["Pod / CI job"] -->|"Projected identity JWT"| I["Issuer danh tính"]
    P -->|"Đưa JWT tới kênh liên kết"| B["STS / Vault auth / Workload Federation"]
    I -. "Public keys và issuer trust" .-> B
    B -->|"Phiên ngắn hạn, phạm vi hẹp"| C["Client / agent / operator"]
    C -->|"Get secret theo policy"| S["External secret store"]
    S -->|"Giá trị secret hoặc credential có lease"| D["Ứng dụng"]
    S -. "Audit" .-> A["Audit và phát hiện"]
```

Sơ đồ mô tả quan hệ tin cậy; triển khai thực tế có thể gộp client/agent/operator và ứng dụng thành một tiến trình.

**Bốn điểm kiểm tra bắt buộc:**

1. **Nguồn danh tính:** token được phát hành bởi issuer mà bên nhận tin cậy; không tin token tự ký từ một nơi không được phép.
2. **Ràng buộc danh tính:** principal cụ thể, ví dụ ServiceAccount `orders-api` trong namespace `payments-prod`, được ánh xạ đến đúng role.
3. **Phạm vi quyền:** role chỉ đọc được secret hoặc path cần dùng, không có quyền liệt kê toàn bộ kho, tạo role, sửa policy hoặc truy cập secret của đội khác.
4. **Thời hạn và vòng đời:** JWT, phiên truy cập và secret có cơ chế xoay vòng/hết hạn tương ứng; ứng dụng tiếp tục vận hành hoặc dừng an toàn khi refresh lỗi.

### 4.1. Hai tuyến kết nối phổ biến

**Tuyến A — Federation đến cloud:** Kubernetes/CI phát hành token OIDC → cloud STS xác minh issuer, `aud` và `sub` → STS cấp credential có thời hạn → ứng dụng/ESO/CSI gọi Secret Manager. Không phải nhúng AWS access key hoặc cloud client secret lâu dài vào Pod.

**Tuyến B — Xác thực với Vault:** workload cung cấp projected token theo audience cấu hình → Vault xác thực bằng Kubernetes auth hoặc JWT/OIDC auth → Vault cấp token với policy và TTL → ứng dụng/agent đọc KV secret hoặc xin DB credentials có lease.

Việc ánh xạ danh tính thường được quản lý **ngoài manifest ứng dụng**: trust policy của cloud, Vault role/policy, cấu hình OIDC provider, firewall, CA và audit. Tạo một ServiceAccount chỉ là bước đầu; **chưa tự động cấp quyền đọc secrets từ cloud**.

## 5. Chọn cơ chế phân phối bí mật cho Pod

| Cách tiếp cận | Dữ liệu đi tới ứng dụng | Lợi ích | Rủi ro/công việc còn lại |
| --- | --- | --- | --- |
| **SDK/API trực tiếp** | Process lấy secret qua TLS và giữ trong memory/cache của nó | Không nhất thiết tạo Kubernetes Secret; ứng dụng kiểm soát refresh | Ứng dụng cần code xử lý auth, retry, TTL, cache, circuit breaker và log an toàn |
| **Secrets Store CSI Driver + provider** | File từ CSI volume gắn vào Pod | Ứng dụng đọc như file; có thể tránh bản sao trong Kubernetes Secret | Cần driver/provider, policy và xử lý rotation; **bật Secret sync** sẽ tạo Kubernetes Secret |
| **External Secrets Operator (ESO)** | Operator đồng bộ external secret thành Kubernetes Secret | Tương thích workload vốn dùng Kubernetes Secret | Secret tồn tại trong Kubernetes API/etcd; RBAC, encryption at rest, audit và vòng đời sync rất quan trọng |
| **Vault Agent/sidecar/injector** | File/rendered template hoặc proxy/cache theo cấu hình | Có thể xử lý token/lease và render credential; hỗ trợ ứng dụng cũ | Sidecar, policy, token lifecycle, file permissions và app reload phải được thiết kế |
| **CI secret broker/federation** | Job đổi OIDC token để nhận credential tạm thời | Không lưu khóa cloud dài hạn trong CI variables | Trust policy phải giới hạn repository, branch, environment và sự kiện; PR từ fork không được nhận quyền phát hành |

**Chọn theo nhu cầu**, không theo tên công cụ:

- Ứng dụng đã hỗ trợ SDK và refresh: cân nhắc lấy trực tiếp để giảm bản sao trong cluster.
- Ứng dụng chỉ đọc file: CSI hoặc Agent phù hợp nếu driver triển khai hỗ trợ vòng đời bí mật.
- Ứng dụng chỉ biết Kubernetes Secret: ESO dễ tích hợp nhưng tạo thêm bản sao phải bảo vệ.
- Cần mật khẩu DB động và thu hồi lease: cân nhắc Vault dynamic secret + agent/client có cơ chế đổi credential và quản lý connection pool.
- Cần nhiều tenant hoặc môi trường không tin cậy: tách ServiceAccount, role, namespace, secret path, cache và operator permissions theo ranh giới phù hợp.

## 6. Danh tính Kubernetes: ServiceAccount và projected token

### 6.1. ServiceAccount không phải mật khẩu

ServiceAccount đại diện cho danh tính của Pod khi tương tác với Kubernetes và, qua cơ chế federation, có thể được ràng buộc với hệ thống ngoài cluster. Kubernetes hỗ trợ token được tạo qua **TokenRequest API** và token chiếu (projected) vào Pod; kubelet có thể thay thế token trước khi hết hạn khi volume được cấu hình đúng.

Khác với các token ServiceAccount kiểu Secret lâu dài trước đây, token theo TokenRequest có `exp` và audience. Không nên quay lại tạo token không hết hạn chỉ để tránh lỗi refresh.

**Ba lựa chọn quan trọng trên Pod:**

1. `serviceAccountName`: Pod phải chạy với danh tính dành riêng cho ứng dụng, không dùng mặc định vì tiện.
2. `automountServiceAccountToken: false`: tắt tự động gắn token dùng cho Kubernetes API nếu app không cần. Nếu app cần token có audience riêng, gắn **projected volume** đã khai báo tường minh.
3. `expirationSeconds` và `audience`: yêu cầu thời hạn phù hợp và đối tượng nhận cụ thể; API server có thể điều chỉnh thời hạn thực, vì vậy phải quan sát claim `exp`.

### 6.2. Nguyên tắc gắn token

- Đặt audience trùng với bên thực sự nhận token (ví dụ audience mà Vault role kiểm tra hoặc `sts.amazonaws.com` nếu dùng AWS IRSA).
- Không chuyển token dành cho cloud STS sang dịch vụ khác; không sử dụng token Kubernetes API như mật khẩu chung.
- Không đưa JWT vào Dockerfile, ConfigMap, image layer, log build, APM trace, URL query hoặc ticket.
- Không gắn token vào các container/sidecar không cần nó. Nếu có nhiều container trong Pod, phải xem khả năng chia sẻ filesystem và quyền process.
- Nếu cần Kubernetes API, cấp RBAC tối thiểu cho ServiceAccount; **đổi audience không thay thế RBAC**.
- Kiểm tra trust policy bên ngoài ràng buộc chính xác `issuer + subject + audience`, và điều kiện repository/branch/environment đối với CI.

## 7. Thực hành A — Quan sát token ngắn hạn mà không làm lộ token

**Mục tiêu:** tạo một Pod thử nghiệm có projected token riêng cho kho bí mật giả định, đọc **chỉ các claim không nhạy cảm** để xác nhận `sub`, `aud`, `iat` và `exp`. Lab này không kết nối Vault hoặc cloud; mục tiêu là kiểm tra vòng đời danh tính nguồn.

**Điều kiện:** một Kubernetes cluster thử nghiệm cho phép tạo namespace/Pod và pull image; dùng `kubectl` có quyền thao tác trong namespace lab. Không chạy bài lab trên workload sản xuất.

Tạo file `identity-lab.yaml` trong **môi trường thực hành của người học**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secrets-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: secrets-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: identity-reader
  namespace: secrets-lab
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: python:3.12-alpine
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/identity
          readOnly: true
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: vault.example.invalid
              expirationSeconds: 600
```

`vault.example.invalid` là audience **minh họa**, không phải một endpoint để kết nối; khi tích hợp thật hãy thay bằng audience mà bên nhận xác minh. Tag image trong lab giúp dễ thử; phát hành thật cần xác minh nguồn và pin digest.

Áp dụng và quan sát:

```bash
kubectl apply -f identity-lab.yaml
kubectl -n secrets-lab wait --for=condition=Ready pod/identity-reader --timeout=120s
kubectl -n secrets-lab get pod identity-reader -o wide
kubectl -n secrets-lab get pod identity-reader \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'
```

Lệnh sau giải mã payload **ngay trong Pod** và chỉ in danh sách claim đã chọn. Lệnh **không xuất bearer token thô** ra terminal:

```bash
kubectl -n secrets-lab exec identity-reader -- python3 -c '
import base64, json, pathlib, time
token = pathlib.Path("/var/run/identity/token").read_text().strip()
parts = token.split(".")
assert len(parts) == 3, "Khong phai JWT 3 phan"
payload = parts[1] + "=" * (-len(parts[1]) % 4)
claims = json.loads(base64.urlsafe_b64decode(payload))
print({k: claims.get(k) for k in ("iss", "sub", "aud", "iat", "exp")})
print("ttl_con_lai_giay=", int(claims["exp"] - time.time()))
'
```

**Kỳ vọng:** `sub` là `system:serviceaccount:secrets-lab:orders-api`; `aud` có `vault.example.invalid`; `exp` nằm trong tương lai với TTL hữu hạn. Nếu giá trị thực khác thời gian 600 giây đã yêu cầu, dựa vào `exp` thực tế thay vì coi request là bảo đảm.

**Đánh giá:**

1. Pod có thể đọc projected token nhưng không có token mặc định khác được tự động gắn chỉ vì nó dùng ServiceAccount.
2. Khi Pod bị xóa, token được ràng buộc với Pod không nên tiếp tục được tin là danh tính hợp lệ; độ trễ thu hồi và cách xác minh phụ thuộc hệ thống kiểm tra token. Token đã bị đánh cắp vẫn có thể dùng trong cửa sổ hiệu lực nếu bên nhận chỉ xác minh JWT offline và không kiểm tra trạng thái bound object.
3. Nếu một dịch vụ khác chỉ kiểm tra signature mà bỏ qua `aud` hoặc `sub`, lab **chưa chứng minh** dịch vụ đó từ chối token sai đối tượng. Bài thực hành xác nhận claim ở phía nguồn, không thay thế kiểm thử xác thực ở phía kho bí mật.
4. Không dùng `kubectl exec ... cat /var/run/identity/token` để chụp bằng chứng; token là credential thật trong thời gian nó còn hiệu lực.

Dọn tài nguyên **chỉ sau khi hoàn thành lab**:

```bash
kubectl -n secrets-lab delete pod identity-reader
kubectl -n secrets-lab delete serviceaccount orders-api
# Chỉ xóa namespace nếu đây là namespace lab riêng và không còn tài nguyên khác:
# kubectl delete namespace secrets-lab
```

## 8. Thiết lập federation: ai được phép đổi danh tính thành quyền đọc secret?

Hãy lấy ví dụ ServiceAccount `orders-api` trong namespace `secrets-lab`. Bên ngoài Kubernetes phải có **trust binding** riêng cho ServiceAccount này.

### 8.1. Mẫu ràng buộc đủ chặt

```text
Nguồn:   OIDC issuer chính xác của cluster A
Audience: dịch vụ đổi token dự kiến (STS/Vault)
Subject: system:serviceaccount:secrets-lab:orders-api
Quyền:   get/read riêng secret "team/orders-api/db"
TTL:     ngắn, tự refresh được, có audit
Từ chối: subject/namespace khác, audience khác, issuer khác
```

Nếu một trust policy chấp nhận mọi `system:serviceaccount:*:*`, tài khoản ở namespace khác có thể được nâng quyền lên kho bí mật nếu nó tạo được token hợp lệ. Nếu pipeline CI federation tin mọi branch hoặc mọi pull request, một thay đổi mã chưa được review cũng có thể lấy credential phát hành.

### 8.2. Các hình thức kết nối nhà cung cấp

| Môi trường | Nhận dạng workload | Bước đổi quyền | Điều kiện cần đối chiếu |
| --- | --- | --- | --- |
| AWS EKS với IRSA | Token OIDC từ ServiceAccount và annotation IAM role | AWS STS `AssumeRoleWithWebIdentity` | OIDC issuer, `aud: sts.amazonaws.com`, `sub`, IAM trust/policy |
| AWS EKS Pod Identity | Danh tính Pod gắn với association do EKS quản lý | EKS Pod Identity Agent / cơ chế AWS tương ứng | Cluster/namespace/ServiceAccount association, role và quyền truy cập |
| GKE Workload Identity Federation | Danh tính Kubernetes liên kết IAM principal | Google token exchange/metadata server | Workload identity pool, namespace/ServiceAccount và IAM binding |
| Azure Workload Identity | Projected SA token và federated identity credential | Microsoft Entra token endpoint | Issuer, subject, audience và role cho Key Vault |
| Vault Kubernetes auth | ServiceAccount JWT, xác thực thông qua Kubernetes TokenReview | Vault cấp token theo role/policy | Namespace/ServiceAccount được bind, audience, TTL và policy |

Đây là **các lựa chọn khác nhau**, không nên trộn biến môi trường, endpoint hay annotation giữa các cơ chế. Ví dụ IRSA và EKS Pod Identity đều có thể dẫn tới IAM role nhưng cách thiết lập danh tính không giống nhau.

## 9. Thực hành B — Kết nối AWS Secrets Manager bằng External Secrets Operator

Bài lab này minh họa đường đi: **ESO → token gắn với ServiceAccount → IAM role ngắn hạn → AWS Secrets Manager → Kubernetes Secret → ứng dụng**. Đây là ví dụ một nhà cung cấp để hiểu mô hình, không phải khuyến nghị tất cả hệ thống phải dùng AWS.

### 9.1. Điều kiện và ranh giới quyền

- Có cluster **EKS thử nghiệm** với OIDC issuer dành cho IRSA đã được cấu hình.
- ESO và CRDs đã được cài đặt, phiên bản hỗ trợ `external-secrets.io/v1`; kiểm tra phiên bản CRD trên cluster trước khi áp dụng. Với phiên bản khác, điều chỉnh manifest theo API hỗ trợ thay vì sửa ngẫu nhiên.
- Quản trị IAM đã tạo role `eso-orders-read` với **trust chỉ cho ServiceAccount** `secrets-lab:eso-store-reader`; role chỉ có quyền đọc một secret hoặc nhóm secret tối thiểu cần thiết.
- AWS Secrets Manager đã có một secret thử nghiệm `team/orders-api/db` (ví dụ cấu trúc JSON có thuộc tính `password`); tuyệt đối không đưa giá trị thật vào tài liệu hoặc output terminal.
- Namespace `secrets-lab` được phép thử nghiệm. Không cấp đặc quyền IAM cho mọi Pod trong namespace.

**Minh họa trust policy của IAM role cho IRSA** (thay issuer/account/region bằng giá trị của **cluster lab**):

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::111122223333:oidc-provider/oidc.eks.ap-southeast-1.amazonaws.com/id/EXAMPLE"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "oidc.eks.ap-southeast-1.amazonaws.com/id/EXAMPLE:sub": "system:serviceaccount:secrets-lab:eso-store-reader",
        "oidc.eks.ap-southeast-1.amazonaws.com/id/EXAMPLE:aud": "sts.amazonaws.com"
      }
    }
  }]
}
```

IAM **permission policy** tương ứng chỉ cho phép đọc secret đích:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"],
    "Resource": "arn:aws:secretsmanager:ap-southeast-1:111122223333:secret:team/orders-api/db-ABC123"
  }]
}
```

Các ARN trên chỉ mang tính minh họa; ARN secret thực tế có suffix do dịch vụ cấp. Nếu secret dùng customer-managed KMS key, role còn cần quyền `kms:Decrypt` được **giới hạn đúng key và điều kiện sử dụng**. Không gán `secretsmanager:*` hoặc `Resource: "*"` chỉ để giải quyết lỗi truy cập.

### 9.2. ServiceAccount và SecretStore

Trên EKS dùng IRSA, ESO có thể xin token cho ServiceAccount được tham chiếu trong `SecretStore` và trao token cho AWS STS. Tạo tài nguyên có tên riêng trong namespace lab:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: eso-store-reader
  namespace: secrets-lab
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/eso-orders-read
---
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: orders-aws
  namespace: secrets-lab
spec:
  provider:
    aws:
      service: SecretsManager
      region: ap-southeast-1
      auth:
        jwt:
          serviceAccountRef:
            name: eso-store-reader
```

**Lưu ý cơ chế:** Đây là cấu hình **ESO provider AWS sử dụng ServiceAccount được tham chiếu**, không có nghĩa mọi Pod chạy trong namespace đều được IAM role này. Cần đối chiếu lại IAM trust condition và cấu hình provider thực tế. Nếu đội ngũ dùng EKS Pod Identity hoặc role của controller ESO thay cho `serviceAccountRef`, hãy sử dụng cấu hình tương ứng đã được quản trị phê duyệt.

### 9.3. Đồng bộ đúng một thuộc tính bí mật

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-db
  namespace: secrets-lab
spec:
  refreshInterval: 5m
  secretStoreRef:
    name: orders-aws
    kind: SecretStore
  target:
    name: orders-db
    creationPolicy: Owner
  data:
    - secretKey: password
      remoteRef:
        key: team/orders-api/db
        property: password
```

Manifest này yêu cầu ESO lấy trường `password` từ secret JSON bên ngoài và ghi thành khóa `password` trong Kubernetes Secret `orders-db`. `refreshInterval: 5m` là chu kỳ đối soát **yêu cầu**, không bảo đảm mọi cập nhật sẽ có mặt ngay trong Pod đúng tại mốc 5 phút; thời gian thực phụ thuộc controller, lỗi mạng/API và trạng thái đồng bộ.

Áp dụng trên cluster lab sau khi lưu hai khối YAML riêng hoặc cùng file:

```bash
kubectl -n secrets-lab apply -f eso-store.yaml
kubectl -n secrets-lab apply -f orders-external-secret.yaml

# Quan sát trạng thái và metadata mà không in secret ra log.
kubectl -n secrets-lab get secretstore orders-aws
kubectl -n secrets-lab get externalsecret orders-db
kubectl -n secrets-lab describe externalsecret orders-db
kubectl -n secrets-lab get secret orders-db -o name
```

**Tiêu chí PASS:**

1. `SecretStore` và `ExternalSecret` có trạng thái Ready/đồng bộ thành công theo CRD phiên bản đang chạy.
2. Kubernetes Secret `orders-db` được tạo trong đúng namespace; không cần in `.data` hoặc `kubectl get secret -o yaml` ra terminal để kiểm chứng.
3. IAM audit ghi nhận yêu cầu tới secret dự kiến từ role `eso-orders-read`; không thấy role có quyền đọc ngoài phạm vi thiết kế.
4. Không có AWS access key lâu dài, KMS key material hoặc mật khẩu DB trong Pod manifest, Dockerfile, Git repository, ConfigMap hay CI log.
5. Các Pod khác không được tự do gọi API đọc Kubernetes Secret `orders-db` chỉ vì cùng namespace.

**Giới hạn bảo mật quan trọng:** ESO **sao chép** giá trị thành Kubernetes Secret; bản sao này có thể nằm trong etcd và xuất hiện trong backup. Phải bật encryption at rest phù hợp, quản lý RBAC, audit, backup và quyền đọc API. Thao tác `get/list/watch secrets` rộng trong namespace có thể làm lộ giá trị; tránh cấp quyền này cho service account ứng dụng không cần dùng API Secret.

### 9.4. Cho ứng dụng tiêu thụ bằng file

Ví dụ **trích đoạn** Pod template trong Deployment; dùng K8s Secret đã được tạo, không truyền mật khẩu qua biến môi trường:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/orders
              readOnly: true
      volumes:
        - name: db-credentials
          secret:
            secretName: orders-db
            defaultMode: 0440
```

Đây là **trích đoạn minh họa**, cần ghép vào Deployment hoàn chỉnh, thay placeholder digest và bổ sung cấu hình ứng dụng. Nếu đã xóa ServiceAccount `orders-api` khi dọn Lab A, cần tạo lại ServiceAccount này trong `secrets-lab` trước khi triển khai; workload tiêu thụ Kubernetes Secret qua volume không cần nhận IAM role của ESO. `fsGroup` giúp nhóm của process có thể đọc file secret theo permission đã chọn, tùy cách volume được quản lý. Hạn chế mount chỉ ở container cần dùng secret.

Khi Kubernetes Secret đổi, projected Secret volume thường được kubelet cập nhật sau một độ trễ; **mount qua `subPath` không nhận cập nhật tự động theo cách đó**. File mới không tự khiến ứng dụng đóng và mở lại DB connection. Ứng dụng cần đọc lại file, reinitialize client, hoặc được rollout/restart có kiểm soát khi dữ liệu đổi. Biến môi trường từ Secret **không cập nhật trong process đã chạy**.

### 9.5. Kiểm chứng vòng đời xoay vòng

Trong **lab riêng**, quản trị viên thay phiên bản secret nguồn bằng một mật khẩu giả hoặc credential test đã sẵn sàng sử dụng; không thực hiện rotation tự phát trên hệ thống thật.

1. Ghi thời điểm update version ở kho bên ngoài; không ghi giá trị bí mật.
2. Xem điều kiện `Ready` và thời điểm refresh của ExternalSecret; xác nhận Kubernetes Secret có thay đổi resourceVersion mà không in data.
3. Xác nhận volume file được cập nhật trong Pod thích hợp; không lấy bí mật ra stdout.
4. Xác minh ứng dụng đọc được dữ liệu mới và kết nối thành công bằng health check; kiểm tra rollback hoặc dual credential window nếu hệ thống đích có hỗ trợ.
5. Kiểm thử mất kết nối kho: định nghĩa hành vi khi credential hiện tại hết hạn, hoặc khi secret nguồn bị xóa; không mặc định operator xóa Kubernetes Secret theo cùng một cách ở mọi cấu hình.

**Kết luận riêng lab B:** đồng bộ thành công chứng minh luồng lấy secret hoạt động; **chưa chứng minh** bí mật không tồn tại trong Kubernetes hoặc ứng dụng đã tự reload.

## 10. Phương án khác: Secrets Store CSI Driver và Vault Agent

### 10.1. Secrets Store CSI Driver: mount file từ provider

Luồng thường thấy:

```text
Pod gắn CSI volume
      |
Secrets Store CSI Driver (node plugin) + provider
      |
Xác thực bằng workload identity / credentials phù hợp
      |
External secrets store
      |
File được mount vào Pod
```

Tài nguyên `SecretProviderClass` mô tả provider, đường dẫn hoặc object cần mount. Cú pháp `parameters` phụ thuộc provider, vì vậy phải dùng manifest tương ứng với AWS, Azure hoặc Vault provider đã cài, tránh sao chép lẫn nhau.

Đặc điểm vận hành:

- Nếu **không bật tính năng đồng bộ Kubernetes Secret**, phương pháp này có thể tránh tạo bản sao Secret trong API/etcd chỉ vì CSI mount.
- Phải kiểm tra quyền file, ServiceAccount, quyền của plugin trên node, phạm vi provider IAM/Vault role và đường gắn mount.
- Rotation không tự động đồng nghĩa ứng dụng đã đọc lại; tính năng rotation và hành vi refresh phụ thuộc phiên bản/cấu hình driver/provider.
- Một Pod có quyền đọc file mount vẫn có thể làm lộ dữ liệu qua process, log hoặc kết nối mạng khi bị chiếm.

### 10.2. Vault Agent và dynamic credentials

Giả sử Vault có database secrets engine tạo tài khoản DB chỉ đọc theo role `orders-ro`; credential trả về có lease và có thể bị thu hồi. Quyền Vault nên giới hạn tới path chính xác:

```hcl
path "database/creds/orders-ro" {
  capabilities = ["read"]
}
```

Sau khi quản trị viên **đã cấu hình** Kubernetes auth method, kết nối Vault đến Kubernetes API và policy `orders-ro-read`, một role minh họa có thể gắn đúng ServiceAccount:

```bash
vault write auth/kubernetes/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=secrets-lab \
  policies=orders-ro-read \
  audience=vault \
  token_ttl=15m
```

Role này không thay thế bước kiểm tra cấu hình trust giữa Vault và cluster. Projected JWT đưa tới Vault phải có audience đúng; không dùng token audience `vault.example.invalid` của Lab A nếu role đang đòi `vault`. Nếu Vault phục vụ nhiều cluster, phải kiểm tra ranh giới issuer và cấu hình phương thức auth riêng phù hợp.

Ví dụ **template** mà Vault Agent có thể render vào file (cú pháp template của Vault Agent, không phải Dockerfile):

```go
{{- with secret "database/creds/orders-ro" -}}
username={{ .Data.username }}
password={{ .Data.password }}
{{- end -}}
```

Dữ liệu có thể thay đổi theo lease. Agent và ứng dụng cần thống nhất: refresh khi nào, ghi file atomically hay không, ai sở hữu file, quyền đọc, cách ứng dụng reload và cách giải phóng connection cũ. Nếu database engine thu hồi tài khoản trước khi ứng dụng chuyển phiên, kết nối mới có thể thất bại. Ngược lại, nếu quyền DB cũ vẫn tồn tại quá lâu sau khi Pod bị xóa, thì mục tiêu “ngắn hạn” chưa được đáp ứng.

### 10.3. So sánh secret tĩnh và secret động

| Tiêu chí | Secret tĩnh trong kho | Credential động có lease |
| --- | --- | --- |
| Quyền truy cập | Policy kho giới hạn ai được đọc | Policy kho giới hạn ai được tạo credential theo role |
| Thời hạn dữ liệu | Do vòng rotate thay đổi | Theo lease/TTL do engine cấp |
| Thu hồi | Đổi giá trị/khóa tại hệ thống đích, vô hiệu hóa bản cũ | Revoke lease hoặc engine thực hiện cleanup theo cấu hình |
| Vòng đời ứng dụng | Tải secret mới và đổi kết nối | Gia hạn hoặc lấy credential mới, chuyển connection pool |
| Mức độ phức tạp | Thấp hơn nhưng dễ tích lũy credential dùng chung | Cao hơn; cần kiểm tra engine, số lượng connection, revoke/renew |
| Rủi ro khi mất kho | Có thể tiếp tục dùng giá trị đã cache đến khi đổi | Credential cũ sẽ hết hạn; cần chiến lược degraded mode/retry |

“Dynamic credential” có lợi nhất khi **hệ thống đích thực thi được TTL/thu hồi** và ứng dụng thực sự làm mới. Chỉ gắn trường `ttl` vào một object JSON không biến mật khẩu tĩnh thành credential động.

## 11. Danh tính ngắn hạn cho CI khi build và phát hành image

Quy tắc của DevSecOps container áp dụng cả trước runtime:

- **Job build từ PR chưa tin cậy:** không được tự động đổi OIDC token lấy quyền đọc secret phát hành, ký image hoặc push registry sản xuất.
- **Job release tin cậy:** nếu CI hỗ trợ OIDC, cấp token với audience cụ thể, ràng buộc tới repository, branch/tag, workflow và environment đã duyệt; dùng STS hoặc broker để nhận quyền ngắn hạn.
- **Secret cho build:** ưu tiên cơ chế secret mount của builder tương thích (ví dụ BuildKit), không đưa secret vào `ARG`, `ENV`, Dockerfile, layer, cache hoặc provenance không được kiểm soát.
- **Tách quyền:** role đọc dependency, role push image, role ký và role deploy nên có phạm vi riêng. Không dùng cùng một cloud role toàn năng cho mọi giai đoạn.
- **Runner cách ly:** danh tính ngắn hạn không cứu được runner đặc quyền đã bị chiếm trong thời gian token còn hiệu lực. Kết hợp cô lập runner, network egress và phân tách cache.

Ví dụ logic chính sách federation cho job phát hành:

```text
CHO PHÉP khi:
  issuer = CI OIDC issuer đã tin cậy
  audience = cloud STS / secrets broker đã cấu hình
  repository = team/orders-api
  ref = refs/heads/main hoặc tag phát hành hợp lệ
  environment = production đã qua approval
  quyền = push một repository registry đích
TỪ CHỐI khi:
  pull request từ fork, branch thử nghiệm, repo khác,
  token cấp cho audience khác hoặc job chưa được phê duyệt
```

Các claim chính xác và cách biểu diễn policy phụ thuộc CI provider; đây là **quy tắc thiết kế**, không phải đoạn cấu hình trực tiếp của một nhà cung cấp.

## 12. Rotation, refresh và revocation phải được kiểm chứng

### 12.1. Ma trận vòng đời

| Thành phần | Điều cần đặt giới hạn | Dấu hiệu sai |
| --- | --- | --- |
| Projected SA JWT | Audience riêng, TTL ngắn hợp lý, token gắn với Pod, kubelet có thể rotate | Token có quyền rộng, không giới hạn audience, bị chép vào file build |
| Cloud STS / Vault token | Role hẹp, TTL hợp lý, refresh/re-login khi hết hạn | Token lâu dài, ứng dụng không thử lại khi 401/403 |
| Secret trong kho | Version, policy, rotate/revoke, audit | Credential quá lâu, không ai chịu trách nhiệm thu hồi |
| ESO / CSI / Agent | Chu kỳ refresh, lỗi đồng bộ, permission, trạng thái provider | Kho đã đổi mà file hoặc K8s Secret vẫn cũ không có cảnh báo |
| Ứng dụng | Reload config, connection pool, error handling | Secret đổi nhưng process vẫn dùng giá trị cũ |
| Hệ thống đích | Chấp nhận secret mới và thu hồi secret cũ | Hai credential cùng hoạt động vô hạn |

### 12.2. Bốn phép thử có ý nghĩa

**Phép thử 1 — Sai danh tính:** dùng một ServiceAccount khác cùng namespace để thử kết nối tới role. Kỳ vọng bị từ chối ở identity provider/kho; không cần thử khai thác quyền root hay truy cập token của workload khác.

**Phép thử 2 — Sai audience:** yêu cầu token cho audience không hợp lệ đối với store; bên nhận phải từ chối, kể cả JWT được Kubernetes ký hợp lệ.

**Phép thử 3 — Rotation:** thay secret test ở nguồn, xác nhận agent/operator/SDK tải giá trị mới và ứng dụng sử dụng thành công; không xuất giá trị trước/sau vào log.

**Phép thử 4 — Revoke hoặc timeout:** thu hồi phiên/credential thử nghiệm hoặc mô phỏng provider không khả dụng trong môi trường lab; xác nhận retry/backoff, cảnh báo, ngừng phát hành quyền và cách phục hồi. Không làm gián đoạn credential hoặc dịch vụ sản xuất để thử.

**Phân biệt hai loại thu hồi:** thu hồi role IAM/trust policy chặn **phiên mới**, nhưng credential STS đã cấp có thể còn hiệu lực đến hết hạn hoặc theo cơ chế vô hiệu hóa phiên của nhà cung cấp. Xóa Pod cũng không bảo đảm lập tức làm vô hiệu mọi phiên Vault/cloud đã đổi trước đó. Khi xử lý sự cố cần xem từng tầng và các phiên đang tồn tại.

## 13. Kiểm soát an toàn trong Kubernetes

### 13.1. RBAC tối thiểu

Pod ứng dụng chỉ đọc secret từ **file do kubelet mount** thường không cần quyền `get secrets` qua Kubernetes API. Không cấp role rộng kiểu `get/list/watch secrets` cho ServiceAccount chỉ vì Pod tiêu thụ dữ liệu secret.

Ví dụ một ServiceAccount ứng dụng **không có RoleBinding được cấp quyền đọc Secret API**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: secrets-lab
automountServiceAccountToken: false
```

Nếu có RoleBinding khác cho tài khoản này, phải kiểm tra chúng; không có RoleBinding trong một manifest không chứng minh ServiceAccount hoàn toàn không có quyền.

Quan sát quyền với `kubectl auth can-i` (khi có quyền impersonate):

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:secrets-lab:orders-api \
  -n secrets-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:secrets-lab:orders-api \
  -n secrets-lab
```

Kết quả mong đợi với tài khoản không cần đọc Secret API là `no`. Lệnh này kiểm tra Kubernetes RBAC; **không** kiểm tra IAM/Vault policy bên ngoài. Người chạy cần quyền kiểm tra impersonation, và admission/authorizer khác có thể ảnh hưởng thực tế.

### 13.2. Những đường làm lộ bí mật cần đóng

- Không đưa token, password, client secret hay private key vào image, Dockerfile, Git history, CI logs, Pod annotations tùy ý hoặc URL query.
- Không bật debug logging HTTP headers có `Authorization`; cấu hình APM, crash dump và tracing có thể thu thập payload chứa secret.
- Chỉ mount Secret/file vào container cần đọc; hạn chế process có thể xem memory và filesystem bằng securityContext, capability tối thiểu, seccomp, network policy.
- Với ESO, kiểm soát Kubernetes API/etcd encryption, RBAC, backup, audit và quyền của operator controller.
- Với CSI/Agent, xem xét đặc quyền của daemonset/sidecar, dữ liệu trên node, cơ chế rotation, file mode và cách xóa Pod/volume.
- Với external store, giới hạn egress tới endpoint TLS chính xác; kiểm tra chứng chỉ và CA; không tắt TLS verification để “chữa” lỗi kết nối.
- Phân tách non-production và production bằng identity provider role, secret path, namespace, network và account/project/subscription nếu cần.
- Dùng cảnh báo cho IAM AccessDenied bất thường, số lần đọc secret tăng mạnh, truy cập từ principal khác, rotation thất bại, lease renewal lỗi và secret sync chậm.

## 14. Các lỗi cấu hình thường gặp

| Biểu hiện | Cần kiểm tra | Không nên làm |
| --- | --- | --- |
| `AccessDenied` khi đọc secret | IAM/Vault policy đúng path? Role đã được assume? KMS decrypt đủ hẹp? | Gán `*` cho resource/action |
| `InvalidIdentityToken` / token audience mismatch | Issuer, JWKS, `aud`, `sub`, clock và OIDC trust policy | Bỏ kiểm tra audience/signature |
| Vault trả 403 ở Kubernetes auth | Role gắn SA/namespace? Token có audience phù hợp? Config TokenReview/issuer hợp lệ? | Gắn một token Vault root cố định cho mọi Pod |
| `ExternalSecret` không Ready | ESO/CRD/provider, SecretStore, IAM, remote key/property, network | In giá trị Secret hoặc private token ra log để debug |
| Kubernetes Secret được tạo nhưng app lỗi | Key/định dạng file, permission, đường mount, app config | Cho container chạy privileged/root vô điều kiện |
| Secret nguồn đã rotate mà app vẫn dùng cũ | Refresh ESO/CSI/Agent, mount `subPath`, ứng dụng chưa reload | Kéo dài tuổi thọ secret cũ vô thời hạn |
| Pod start thất bại lúc kho bí mật mất kết nối | Thời hạn retry, cách cache, fail-safe và SLO | Bỏ xác thực hoặc hard-code fallback production password |
| Token bị lộ từ log | Structured logging, redaction, telemetry, quyền đọc log | Chỉ xóa log mà bỏ qua thu hồi và điều tra phiên đã cấp |
| Token JWT hợp lệ nhưng role sai | Trust policy quá rộng, nhầm namespace/cluster, nhiều issuer dùng chung | Chấp nhận mọi ServiceAccount để “cho chạy” |
| Pod không có projected token | `automountServiceAccountToken`, volume projection, TokenRequest/API, quyền đọc file | Tạo Secret ServiceAccount token không hết hạn |

## 15. Kịch bản ứng phó sự cố rò rỉ credential

Giả sử cảnh báo cho biết token/secret của `orders-api` xuất hiện trong log của pipeline.

1. **Xác định loại dữ liệu đã lộ:** token ServiceAccount, STS credentials, Vault token, mật khẩu DB hay private key. Ghi lại phạm vi và thời điểm lộ nhưng không phát tán giá trị.
2. **Khoanh vùng ngay:** cô lập job/runner/Pod nghi vấn, hạn chế quyền đọc log, chặn đường egress bất thường và giữ bằng chứng theo quy trình.
3. **Vô hiệu hóa quyền theo từng tầng:** khóa federation trust hoặc role nếu cần, revoke Vault token/lease, rotate mật khẩu DB/API key, xử lý phiên STS đang tồn tại theo khả năng nhà cung cấp.
4. **Kiểm tra tác động:** đối chiếu audit của identity provider, secret store, DB, registry và Kubernetes; xác định secret nào bị truy cập, workload nào đã chạy và artifact nào đã được phát hành.
5. **Tái tạo môi trường sạch:** hủy Pod/VM runner nghi ngờ, làm mới credential/secret và xác minh nguồn image, cấu hình, policy, phiên mới trước khi khôi phục.
6. **Chặn tái diễn:** sửa cấu hình log, quyền secret, thời hạn token, trust conditions, egress và kiểm thử tự động.

**TTL ngắn chỉ giảm thời gian sử dụng của một credential bị lộ; nó không bù được việc cấp quyền quá rộng hoặc thiếu audit.** Ngược lại, chỉ xoay mật khẩu không đủ nếu một vai trò bị chiếm vẫn có quyền đọc phiên bản mật khẩu mới.

## 16. Bài tập tình huống

### Tình huống 1 — Một SecretStore cho mọi namespace

Nhóm vận hành dùng một `ClusterSecretStore` và role cloud có quyền đọc mọi secret sản xuất. Tất cả nhóm đều có thể tạo ExternalSecret trỏ đến secret tùy ý.

**Nhận định:** đây là rủi ro leo thang quyền qua control plane. Cần giới hạn namespace/đối tượng được phép tham chiếu store, tách store/role theo nhóm, ràng buộc path ở IAM/Vault policy, kiểm soát quyền tạo ExternalSecret và audit quyền của controller. Chọn namespace-scoped `SecretStore` khi giảm được blast radius.

### Tình huống 2 — Token 15 phút, mật khẩu 6 tháng

Pod lấy mật khẩu DB tĩnh bằng token Vault 15 phút; reviewer tuyên bố không còn secret dài hạn.

**Nhận định:** không chính xác. Token Vault ngắn hạn, nhưng mật khẩu DB có thể sống 6 tháng. Phải kiểm tra rotation của mật khẩu hoặc dùng DB dynamic credentials có lease và quy trình xử lý kết nối.

### Tình huống 3 — CSI mount đã bật rotation

File được cập nhật theo chu kỳ, nhưng ứng dụng chỉ đọc file khi khởi động.

**Nhận định:** vẫn có nguy cơ dùng mật khẩu cũ. Cần app reload, watcher, rollout có kiểm soát hoặc cấu trúc client tự làm mới. Phải kiểm chứng end-to-end bằng một lần rotate ở lab.

### Tình huống 4 — PR từ fork được cấp cloud role

CI job của PR có OIDC token và trust policy chỉ kiểm tra repository, bỏ qua event/branch/environment. Job có thể đọc khóa ký image.

**Nhận định:** ràng buộc danh tính quá rộng. Chỉ job phát hành đã phê duyệt mới được quyền ký hoặc publish; giới hạn claim theo provider, tách runner và kiểm tra luồng PR.

### Tình huống 5 — Xóa Pod để thu hồi ngay

Một Pod bị nghi rò rỉ thông tin được xóa. Đội vận hành kết luận mọi phiên STS và mật khẩu DB mà Pod đã nhận đều mất hiệu lực.

**Nhận định:** không đủ bằng chứng. Token và phiên đã phát hành có thể còn hiệu lực, đặc biệt khi bên nhận xác minh JWT offline. Phải thu hồi/đổi credential và xem audit ở hệ thống cấp quyền lẫn hệ thống đích.

## 17. Checklist chấp nhận trước khi đưa vào sản xuất

### Danh tính và quyền

- [ ] Mỗi workload hoặc miền tin cậy có ServiceAccount riêng và chủ sở hữu rõ ràng.
- [ ] Token có issuer, audience, subject và thời hạn phù hợp; không sử dụng credential dài hạn gắn sẵn vào image/Pod.
- [ ] Trust policy gắn đúng cluster, namespace, ServiceAccount; với CI ràng buộc thêm repo/ref/event/environment.
- [ ] Role chỉ được đọc đúng secret/path cần thiết; KMS/decrypt cũng có phạm vi tối thiểu.
- [ ] Kubernetes RBAC không vô tình cho workload hoặc nhóm vận hành quyền `get/list/watch secrets` toàn namespace.
- [ ] Không dùng chung credential production với PR, environment thử nghiệm hoặc runner thiếu tin cậy.

### Phân phối và vòng đời

- [ ] Đã chọn rõ SDK, CSI, ESO hoặc Agent; hiểu bí mật nằm ở memory, volume, Kubernetes Secret/etcd hay cả ba.
- [ ] Tất cả token/phiên được refresh hợp lệ; credential động có lease, renewal và revocation rõ ràng.
- [ ] Rotation đã được thử từ kho nguồn qua cơ chế đồng bộ tới ứng dụng và hệ thống đích.
- [ ] Ứng dụng xử lý retry, lỗi xác thực, hết hạn và provider outage với giới hạn thời gian phù hợp.
- [ ] Không mount bằng `subPath` nếu phụ thuộc cập nhật file; không mặc định ENV sẽ refresh khi Secret đổi.
- [ ] Secret được bảo vệ trong log, backup, audit, cache và artifact; file permission và quyền process được kiểm tra.

### Quan sát và ứng phó

- [ ] Audit cho hoạt động assume role, truy cập kho, cập nhật Secret và sửa policy được bật và giới hạn người xem.
- [ ] Có cảnh báo cho truy cập trái dự kiến, sync/rotation lỗi, token renewal lỗi và secret quá hạn.
- [ ] Đã thử đường từ chối cho subject/audience sai và đường thu hồi ở môi trường lab.
- [ ] Có quy trình cô lập workload, vô hiệu hóa phiên, rotate credential và tái tạo runner/Pod sau sự cố.

## 18. Tự kiểm tra

1. Pod có ServiceAccount token hết hạn 10 phút. Điều gì vẫn có thể dùng lâu hơn 10 phút sau khi Pod đã lấy mật khẩu DB tĩnh?
2. Vì sao `aud` và `sub` cần được kiểm tra đồng thời trong federation?
3. Ưu và nhược điểm lớn nhất khi chọn ESO thay vì Secrets Store CSI Driver là gì?
4. Tại sao kết quả `kubectl auth can-i get secrets = no` không chứng minh Pod không thể đọc secret từ external store?
5. Khi secret nguồn đổi, cần kiểm tra những lớp nào trước khi tuyên bố rotation thành công?
6. Vì sao xóa Pod không đồng nghĩa thu hồi ngay mọi phiên STS/Vault và mọi mật khẩu mà Pod đã đọc?

**Gợi ý đối chiếu:** (1) mật khẩu tĩnh; (2) token đúng nguồn, đúng đối tượng và đúng principal; (3) dễ tích hợp Kubernetes Secret nhưng lưu bản sao trong etcd; (4) RBAC Kubernetes khác IAM/Vault policy; (5) nguồn → operator/agent/SDK → file/Secret → ứng dụng → hệ thống đích; (6) phiên/credential có TTL và cơ chế revoke riêng.

## 19. Ghi nhớ

**Không chôn credential lâu dài vào image hoặc manifest để “kết nối được kho bí mật”.** Hãy để workload chứng minh danh tính bằng token có issuer, subject, audience và TTL rõ ràng; liên kết danh tính ấy với role có quyền tối thiểu tại kho bí mật bên ngoài. Sau đó chọn đúng đường phân phối, xác định bí mật được lưu ở đâu, kiểm thử rotation/revocation tới tận ứng dụng và bật audit đủ để điều tra sự cố. Đó là cách bảo mật container trong giai đoạn build, phân phối và runtime vận hành thành **một chuỗi kiểm soát thống nhất**, thay vì mỗi thành phần giữ một bản mật khẩu khó quản lý.
