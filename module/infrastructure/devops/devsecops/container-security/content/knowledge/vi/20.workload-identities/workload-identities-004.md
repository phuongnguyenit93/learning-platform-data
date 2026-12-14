# Projected token, audience và thời hạn sử dụng

## 1. Bài toán: Pod có danh tính, nhưng token đang được tin ở đâu?

Một ứng dụng xử lý sự kiện chạy trong Kubernetes cần gọi Kubernetes API để xem một ConfigMap, đồng thời dùng danh tính workload để lấy credential ngắn hạn từ một dịch vụ lưu trữ bí mật bên ngoài. Nhóm vận hành nhận thấy cả hai luồng đều dùng một chuỗi JWT có tên “ServiceAccount token”, rồi đề xuất mount cùng một token cho mọi ứng dụng và cho nó sống vài năm để tránh lỗi hết hạn.

Đề xuất này bỏ qua ba ranh giới quan trọng:

- **Danh tính:** token đại diện cho ServiceAccount nào, trong namespace nào, gắn với Pod hoặc đối tượng nào?
- **Audience:** token được phát hành cho *bên tiếp nhận nào*? Một token để gửi tới dịch vụ A không mặc nhiên nên được dịch vụ B chấp nhận.
- **Thời hạn:** token còn hợp lệ đến lúc nào, kubelet cấp lại ra sao và ứng dụng đã thật sự đọc token mới chưa?

Nếu một Pod bị chiếm quyền, token có thể bị đọc từ volume hoặc memory. Nếu một dịch vụ bên ngoài kiểm tra chữ ký JWT nhưng bỏ kiểm tra `aud`, token được phát hành để dùng ở Kubernetes API có thể bị sử dụng sai mục đích tại dịch vụ đó. Nếu app giữ token cũ trong RAM, việc kubelet cập nhật file không tự làm token cũ “sống lại”.

Bài này thuộc chương **Danh tính workload** của module **DEVSECOPS_CONTAINER_SECURITY**: xây dựng tư duy bảo mật container suốt build, phân phối và chạy workload, kết hợp image hardening, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm là cách thiết kế **projected ServiceAccount tokens đúng audience, đúng thời hạn và đúng quyền**, chứ không đơn giản chỉ “mount token là xong”.

> **Thông điệp cốt lõi:** Projected token là một *credential có điều kiện*—issuer, subject, audience, thời hạn, liên kết với đối tượng và chính sách xác thực/ủy quyền. Token được ký hợp lệ không có nghĩa mọi API được phép chấp nhận nó hoặc workload chắc chắn đáng tin.

### 1.1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt Kubernetes ServiceAccount identity, projected token, legacy Secret-based token và TokenRequest.
2. Giải thích các JWT claims quan trọng: `iss`, `sub`, `aud`, `iat`, `nbf`, `exp` và claims liên quan ServiceAccount/Pod.
3. Thiết kế audience cụ thể cho Kubernetes API và hệ thống ngoài, không dùng token như mật khẩu dùng chung.
4. Hiểu TTL được yêu cầu khác TTL được cấp, thời gian hết hạn khác quyền thu hồi và **file token rotation** khác **application credential reload**.
5. Đọc và phân tích PodSpec có `serviceAccountToken` projection, `expirationSeconds` và `audience` mà không lộ JWT thật.
6. So sánh xác minh offline bằng OIDC/JWKS với `TokenReview` online và giới hạn của từng phương pháp.
7. Kết hợp least-privilege RBAC, Pod Security, NetworkPolicy, Workload Identity Federation và quản lý secrets.
8. Làm các lab an toàn bằng payload giả, cấu hình Kubernetes mẫu, symlink rotation mock và phân loại lỗi `401`/`403`/`expired`.
9. Thiết kế runbook và kiểm tra evidence khi token bị lộ, đổi audience, thu hồi hoặc rotation gặp sự cố.

## 2. Workload identity không phải chỉ là một chuỗi token

### 2.1. Kubernetes ServiceAccount

ServiceAccount (SA) là một API object trong namespace, đại diện cho một danh tính được workload sử dụng khi giao tiếp với Kubernetes API hoặc hệ thống tin vào token của Kubernetes. Pod chỉ định `spec.serviceAccountName`; nếu không chỉ định, tùy namespace và admission defaults, Pod có thể sử dụng ServiceAccount `default`.

Tên nhận diện thường có dạng:

~~~text
system:serviceaccount:<namespace>:<serviceaccount-name>
~~~

Ví dụ `system:serviceaccount:training:metrics-reader` là một **identity**, không phải bằng chứng rằng identity ấy có quyền `get secrets`. Quyền là quyết định **authorization** do RBAC/admission và các chính sách bổ sung kiểm soát.

### 2.2. Ba tầng phân biệt

| Tầng | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Workload identity | Ai đang yêu cầu? | ServiceAccount trong namespace |
| Credential | Chứng cứ gì được trình ra? | JWT được cấp qua TokenRequest/projection |
| Authorization | Sau xác thực, được làm gì? | RBAC `get configmaps`, policy của Vault/cloud |

Không đánh đồng xác thực thành công với quyền truy cập. Token đúng `aud` mà identity không có RBAC permission vẫn có thể nhận `403 Forbidden`.

### 2.3. ServiceAccount không phải user người thật

SA phù hợp cho ứng dụng, controller hoặc job. Nó không thay xác thực người dùng/nhân viên, không nên dùng chung cho nhiều workload có rủi ro khác nhau, và không nên được cấp `cluster-admin` chỉ để “test cho chạy”.

### 2.4. Default SA là lựa chọn cần review

Ứng dụng không cần gọi Kubernetes API có thể sử dụng `automountServiceAccountToken: false` để tránh tự động mount API token mặc định. Nếu thực sự cần token cho một dịch vụ riêng, hãy **explicitly project** token với audience phù hợp thay vì bật blanket access cho mọi container.

## 3. TokenRequest và projected ServiceAccount token

### 3.1. Luồng cấp phát

~~~mermaid
flowchart TD
  P["Pod serviceAccountName"] --> K["kubelet trên node"]
  K --> R["TokenRequest tới kube-apiserver"]
  R --> SIGN["API server phát hành JWT có aud/exp và binding"]
  SIGN --> V["Projected volume qua kubelet"]
  V --> APP["Ứng dụng đọc đường dẫn token"]
  APP --> RP["Relying party: Kubernetes API hoặc dịch vụ ngoài"]
  RP --> VER["Verify issuer, signature, audience, time, identity, authorization"]
  K -. "Refresh trước khi hết hạn theo behavior phiên bản" .-> R
~~~

Kubelet có thể yêu cầu token ngắn hạn qua **TokenRequest API** cho các projected volumes, đặt token vào container qua volume. Token được gắn với ServiceAccount và có thể có **object binding** như Pod. TokenRequest cũng có thể được gọi trực tiếp bởi principal có quyền phù hợp, ví dụ CLI `kubectl create token` trong một môi trường được cấp quyền.

### 3.2. Dạng volume projection

~~~yaml
volumes:
  - name: identity-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "https://vault.example.invalid"
            expirationSeconds: 3600
~~~

`path` là tên file tương đối trong projected volume. `audience` là audience mà relying party cần yêu cầu/xác minh. `expirationSeconds` là TTL được **yêu cầu**, không phải lời bảo đảm API server luôn cấp đúng từng giây. Dùng một audience có ý nghĩa rõ với verifier thực tế; địa chỉ `example.invalid` chỉ là minh họa, không phải dịch vụ có thể gọi.

### 3.3. Phân biệt API token mặc định với token projection riêng

Trên nhiều phiên bản Kubernetes hiện đại, Pod được tự động gắn một projected token cho Kubernetes API ở đường dẫn quen thuộc như:

~~~text
/var/run/secrets/kubernetes.io/serviceaccount/token
~~~

Đường dẫn và quá trình auto-injection phụ thuộc cấu hình SA/Pod/admission. Token tự động này chủ yếu dành cho **Kubernetes API audience** theo cấu hình cụm. Không tự gửi nó tới một web service ngoài rồi yêu cầu service ấy bỏ kiểm tra audience.

### 3.4. Legacy ServiceAccount token Secrets

Các triển khai cũ có thể sử dụng token dài hạn trong Secret loại `kubernetes.io/service-account-token`. Trong các Kubernetes phiên bản hiện đại, cơ chế mặc định được cải thiện theo hướng **TokenRequest/projection với TTL và object binding**, nhưng legacy tokens hoặc Secret được tạo thủ công vẫn có thể tồn tại.

Không tự khẳng định “mọi token trong cluster đều ngắn hạn”. Phải inventory token nguồn nào, aud/TTL/binding ra sao và có legacy Secret-based credentials nào cần thu hồi hoặc di trú.

## 4. JWT claims: đọc để hiểu, không coi decode là xác minh

### 4.1. Cấu trúc JWT

Một JWT compact thường có ba đoạn Base64URL:

~~~text
<header>.<payload>.<signature>
~~~

**Decode payload không xác minh chữ ký.** Bất kỳ ai cũng có thể tạo JSON trông giống `iss`, `sub` và `aud`. Chỉ một verifier được cấu hình trust đúng mới được quyết định chấp nhận token.

### 4.2. Những claims cần hiểu

| Claim | Ý nghĩa | Kiểm tra cần thiết |
|---|---|---|
| `iss` | Issuer của token | So đúng issuer được tin; không nhận tùy ý từ token |
| `sub` | Subject, thường SA username | Ràng buộc namespace/SA theo policy |
| `aud` | Relying party được nhắm tới | Yêu cầu phù hợp expected audience, tránh confused deputy |
| `exp` | Thời điểm hết hạn (Unix seconds) | Không nhận token đã hết hạn |
| `nbf` | Thời điểm chưa được dùng trước đó (nếu có) | Không nhận quá sớm; xét clock skew hợp lý |
| `iat` | Thời điểm phát hành (nếu có) | So lifecycle và giới hạn tuổi theo policy |
| `jti` | ID token (nếu được phát hành) | Không tự là cơ chế thu hồi/replay protection |
| Claims riêng của Kubernetes | Metadata ServiceAccount/Pod/Node binding theo version | Đọc schema được hỗ trợ, xác minh context bằng nguồn tin cậy |

Claim `aud` có thể là chuỗi hoặc mảng tùy phát hành/thư viện; verifier phải xử lý đúng các dạng hợp lệ theo tiêu chuẩn và chính sách.

### 4.3. Payload **giả** để học

~~~json
{
  "iss": "https://issuer.example.invalid/cluster-training",
  "sub": "system:serviceaccount:training:billing-reader",
  "aud": ["https://vault.example.invalid"],
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800003600,
  "kubernetes.io": {
    "namespace": "training",
    "serviceaccount": {"name": "billing-reader", "uid": "SA-UID-PLACEHOLDER"},
    "pod": {"name": "billing-api-abc", "uid": "POD-UID-PLACEHOLDER"}
  }
}
~~~

Giá trị trên là **fixture JSON**, không phải JWT do Kubernetes phát hành và không có chữ ký. Các claims Kubernetes thực tế có thể khác theo bản phân phối/phiên bản và token binding. Không đưa các UID giả này vào policy production.

### 4.4. Không dựa vào claim do client tự khai

Ví dụ backend nhận một HTTP header `X-ServiceAccount: billing-reader` không có authentication rồi cho đọc secret: đây không phải workload identity. Header do client tự đưa, còn claims sau JWT verification hoặc TokenReview được issuer đáng tin xác nhận. Ngay cả token hợp lệ, application vẫn phải áp **authorization riêng theo mục đích**.

## 5. Audience: giới hạn token được dùng ở *đâu*

### 5.1. Khái niệm relying party

Một JWT được phát hành với `aud` cụ thể nhằm gửi tới verifier tương ứng. Ví dụ:

~~~text
Pod billing-api:
  token A → aud = Kubernetes API audience (để gọi kube-apiserver)
  token B → aud = https://vault.example.invalid (để gọi Vault-like service)
~~~

**Hai audience không tương đương hai quyền RBAC.** Mỗi relying party phải tự xác thực token và áp chính sách authorization của riêng nó.

### 5.2. Confused deputy và token replay sai mục tiêu

Nếu backend Vault-like chấp nhận mọi token có issuer Kubernetes và chữ ký hợp lệ nhưng **không kiểm tra `aud`**, nó có thể chấp nhận token được tạo cho Kubernetes API. Attacker chiếm được token ở ngữ cảnh khác có cơ hội tái sử dụng tại backend đó.

Biện pháp: verifier kiểm tra **issuer, signature, expected audience, timestamps, SA identity/binding và authorization**. Namespace/SA allowlist không thay audience check.

### 5.3. Một hoặc nhiều audiences

TokenRequest API có thể nhận danh sách audiences, còn projected volume field `serviceAccountToken.audience` là **một chuỗi** cho nguồn projection đó. Nếu cần hai service khác nhau, thường nên cấp **hai projected token files**, mỗi file cho một relying party, thay vì phát hành một token đa audience dùng rộng.

Token với nhiều audiences có thể hợp lệ nếu một verifier thấy expected audience, nhưng nó **mở rộng số dịch vụ có thể chấp nhận cùng credential**, khiến blast radius cao hơn. Chỉ dùng đa audience khi threat model và issuer/verifier thật sự cần.

### 5.4. Audience không phải network policy

Token `aud=https://vault.example.invalid` không tự ngăn container gọi endpoint khác hoặc đưa token ra ngoài. Audience chỉ hữu ích khi **bên nhận thực thi kiểm tra**. Cần thêm network egress restrictions, credential handling, TLS và workload runtime isolation.

### 5.5. API audience không phải một hằng số toàn cầu

Kubernetes API server có cấu hình audiences được chấp nhận (ví dụ thông qua `--api-audiences` và service-account issuer settings). Giá trị mặc định hoặc định dạng audience có thể khác giữa cụm và nhà cung cấp. Không hard-code một chuỗi ví dụ vào mọi cluster; platform team phải công bố trust policy cho kube-apiserver và dịch vụ ngoài.

## 6. Issuer, signing keys và chuỗi tin cậy

### 6.1. Ai ký token?

Kubernetes API server được cấu hình để phát hành ServiceAccount JWT, ký bằng key tương ứng và công bố hoặc cung cấp thông tin xác minh theo khả năng cluster. Một relying party ngoài có thể:

- Sử dụng **OIDC discovery/JWKS** được cấu hình tin cậy để kiểm tra JWT offline.
- Gửi **TokenReview** tới Kubernetes API để nhờ API server xác thực JWT (cần quyền gọi TokenReview).

Không lấy địa chỉ issuer từ JWT rồi tự truy cập và tin mọi public key mà địa chỉ ấy trả về. Issuer/JWKS endpoints phải nằm trong **allowlist và trust configuration được quản lý độc lập**.

### 6.2. Issuer khác audience

~~~text
Issuer (iss)  → ai phát hành credential?
Subject (sub) → credential đại diện identity nào?
Audience (aud)→ credential dành cho relying party nào?
Expiry (exp)  → khi nào credential không còn hợp lệ?
~~~

Một issuer hợp lệ có thể cấp token cho nhiều audiences và ServiceAccounts. Verifier chấp nhận một issuer không có nghĩa phải chấp nhận mọi subject/audience do issuer đó tạo.

### 6.3. Phân biệt signing key rotation và token rotation

| Thay đổi | Điều xảy ra | Yêu cầu vận hành |
|---|---|---|
| Projected token refresh | Một JWT mới có expiration mới được đặt vào volume | App mở lại file/token mới |
| ServiceAccount bị đổi/xóa | Identity và các token/binding liên quan có thể bị ảnh hưởng | Revalidate authorization, không dùng token cũ |
| Issuer signing key rotation | Chữ ký JWT mới có thể dùng key mới | JWKS/cache/trust root refresh; overlap đúng policy |
| Relying party policy đổi | Audience/subject/issuer không còn được phép | Chặn tiếp nhận kể cả khi JWT chưa hết hạn |
| API server issuer đổi | Token mới có `iss` khác | Federation/TokenReview verifiers phải được cập nhật có kiểm soát |

Offline verifier có thể tiếp tục chấp nhận token cũ tới hết TTL nếu vẫn tin key và không biết ServiceAccount/Pod đã bị thu hồi; TokenReview có thể kiểm tra hiệu lực liên quan Kubernetes objects tại thời điểm yêu cầu.

### 6.4. Nhiều cluster không đồng nghĩa một issuer

Nếu hai clusters cấp issuer khác nhau, backend cần cấu hình rõ từng issuer/key set và ánh xạ mỗi cluster+namespace+SA tới quyền ứng dụng. Không chỉ cho phép `sub=system:serviceaccount:training:reader` trên **mọi issuer**, vì namespace/SA name có thể trùng giữa clusters.

Nếu nhiều cluster dùng issuer chung ngoài ý muốn, phải đánh giá nguy cơ danh tính giao thoa và kiểm soát key/cluster provenance. Đừng tự dùng subject string làm ID duy nhất toàn doanh nghiệp khi thiếu issuer/cluster context.

## 7. Thời hạn token: `expirationSeconds`, `exp` và clock

### 7.1. TTL được yêu cầu không phải TTL tuyệt đối

Ví dụ:

~~~yaml
serviceAccountToken:
  path: token
  audience: "https://vault.example.invalid"
  expirationSeconds: 3600
~~~

`3600` yêu cầu TTL khoảng một giờ. API server có thể áp giới hạn tối thiểu/tối đa và chính sách riêng; TTL thực sự phải đọc từ `exp` của token **đã xác minh** hoặc metadata do issuer tin cậy cung cấp. Trong Kubernetes, TokenRequest expiration minimum thường là **600 giây** ở các phiên bản hỗ trợ, nhưng không phải mọi triển khai/giá trị đều được chấp nhận như nhau; cần xem phiên bản và admission/API validation đang dùng.

### 7.2. JWT NumericDate

`exp`, `nbf`, `iat` thường biểu thị số giây theo Unix epoch UTC. Verifier phải kiểm tra đồng hồ hiện tại cùng chính sách clock skew hữu hạn. Không dùng local timezone hiển thị để thay phép so epoch.

~~~text
issued at (iat) = T0
not before (nbf) <= now
expiration (exp) > now
~~~

Đây chỉ là một phần điều kiện. Chữ ký, issuer, audience, subject và authorization vẫn bắt buộc.

### 7.3. Token hết hạn không đồng nghĩa Pod chết

Ứng dụng vẫn có thể chạy và trả `/livez=200` sau khi token hết hạn, nhưng gọi API nhận `401 Unauthorized`. Đừng chọn **liveness restart liên tục** làm phản ứng mặc định với lỗi xác thực: nếu app giữ token cũ trong RAM, cần sửa logic reload; nếu issuer/audience sai, restart không giải quyết.

### 7.4. TTL quá dài và quá ngắn

| TTL | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Rất dài | Ít lần refresh | Stolen-token replay window dài, thay quyền chậm nếu verifier offline |
| Rất ngắn | Giảm thời gian token bị lộ còn dùng được | Tăng TokenRequest/refresh, nguy cơ clock-skew/outage và app cache lỗi |
| Đủ ngắn, có rotation | Cân bằng exposure và availability | Cần retry, reopen file, metrics và tests |

Không có một TTL “tối ưu” cho mọi dịch vụ. Lựa chọn theo client behavior, TokenReview/offline validation, khả năng issuer, rủi ro exfiltration và dependency SLA.

### 7.5. Token lifetime và quyền không cùng hạn

Giả sử JWT có `exp` còn 30 phút nhưng RBAC đã thu hồi RoleBinding của SA. Token có thể vẫn **xác thực** identity, song Kubernetes API từ chối thao tác vì authorization thay đổi. Với external relying party offline cache quyền cũ, có thể khác: chính sách của backend phải có TTL/recheck và cách revoke riêng.

## 8. Kubelet rotation và trách nhiệm của ứng dụng

### 8.1. File được thay mới, không phải một string bất biến

Kubelet thường thay nội dung projected ServiceAccount token trước khi hết hạn theo logic refresh của phiên bản đang chạy. Một số bản thực hiện refresh khi token đi qua một phần lớn TTL (thường được mô tả khoảng 80%) hoặc tới ngưỡng thời gian bảo vệ; **không thiết kế dựa trên mốc giây tuyệt đối** vì còn scheduling/network/API server delays.

### 8.2. Hai vòng đời riêng

~~~mermaid
flowchart TD
  K["Kubelet có token T1"] --> F["Projected file token → T1"]
  F --> A["App đọc T1 và cache"]
  K --> R["TokenRequest refresh T2"]
  R --> W["Volume projection đổi file/symlink → T2"]
  W --> A2{"App có đọc lại path?"}
  A2 -->|"Có"| NEW["App dùng T2"]
  A2 -->|"Không"| OLD["App tiếp tục gửi T1 → hết hạn"]
~~~

**Kubelet cập nhật file không tự cập nhật giá trị JWT đã được ứng dụng đọc vào một biến, header hoặc connection pool**. Nếu app dùng library Kubernetes client có token reload support, kiểm tra behavior của phiên bản library; không tự giả định mọi client đều làm vậy.

### 8.3. Cách đọc token an toàn hơn

- Lưu **đường dẫn** token trong cấu hình, không lưu raw JWT dưới environment variable do app khởi tạo.
- Đọc token ngay trước khi cần hoặc dùng cache với TTL ngắn hơn `exp` và cơ chế reload.
- Khi nhận `401`, phân biệt token expiry/audience/issuer với RBAC denial, thử reload/retry **có giới hạn**.
- Không ghi token vào exception/log/HTTP tracing, process arguments, metrics label, crash dump hoặc support ticket.
- Nếu cần token nhiều lần/giây, dùng client library được audit có auto-refresh hoặc cache thời hạn ngắn và concurrent-safe.
- Dùng TLS tới relying party và không gửi token tới endpoint bị redirect ngoài trust domain.

### 8.4. File descriptor cũ có thể giữ dữ liệu cũ

Kubernetes projected volumes thường sử dụng **atomic writer** với versioned directories và symlink `..data`. Một process giữ FD tới file cũ có thể tiếp tục đọc inode cũ; mở lại **đường dẫn** sau khi projection cập nhật có thể đọc token mới.

Khi cần reload, đừng dựa hoàn toàn vào filesystem event trên final symlink path: watch behavior phụ thuộc inode/rename. Có thể dùng periodic re-open, library callback hoặc watch directory với thuật toán phù hợp.

### 8.5. `subPath` và projected tokens

Volume projection được thiết kế để refresh, nhưng khi mount một file từ projected source qua `subPath`, cập nhật không được phản ánh như whole volume mount trong các cơ chế Kubernetes thông thường. **Không dùng `subPath` cho token cần rotation trừ khi giải pháp cụ thể đã được xác minh**, hoặc chấp nhận rollout mới theo policy.

## 9. Đường dẫn token, symlink và quyền filesystem

### 9.1. Đường dẫn mặc định và đường dẫn riêng

~~~text
Kubernetes API default token (nếu auto-mounted):
  /var/run/secrets/kubernetes.io/serviceaccount/token

Explicit external-audience projection (ví dụ):
  /var/run/secrets/workload/vault-token
~~~

Đường dẫn ví dụ không có ý nghĩa bảo mật chỉ vì tên “vault-token”. Quyết định bảo mật nằm ở token audience/issuer/binding, filesystem permissions, volume mounts và relying-party verifier.

### 9.2. Projected volume có symlinks hợp lệ

~~~text
/var/run/secrets/workload/
├── vault-token -> ..data/vault-token
├── ..data -> ..2027_01_01_12_00_00.xxxxx/
└── ..2027_01_01_12_00_00.xxxxx/
    └── vault-token
~~~

Đây là sơ đồ minh họa cơ chế atomic projection, không phải bố cục bảo đảm ở mọi CSI/provider. **Không xóa `..data`** hoặc chặn mọi symlink trong projected token directory vì tưởng là path traversal. Vùng này được kubelet quản lý; khác hẳn directory uploads do người dùng có thể viết.

### 9.3. UID/GID/mode và non-root

Một container chạy UID 10001 phải có quyền đọc token theo permissions thực tế. `defaultMode`, `runAsUser`, `fsGroup` và kubelet volume ownership behavior có thể tác động. Không chữa `EACCES` bằng `chmod 777`, `privileged: true` hoặc mount host runtime socket.

### 9.4. Chỉ mount token nơi thực sự cần

Trong Pod có sidecars, **mọi container được mount token** có thể đọc credential đó nếu quyền filesystem cho phép. Hãy chỉ định `volumeMounts` cho những container cần token và tách danh tính theo workload/Pod khi trust boundaries khác nhau. Pod không phải hàng rào cô lập hoàn hảo giữa các containers của nó; cân nhắc threat model và shared process/volume features.

## 10. Tự động mount và token projection rõ mục đích

### 10.1. `automountServiceAccountToken`

Trường này có thể đặt trên ServiceAccount và Pod; thiết lập ở Pod có thể override cấu hình ServiceAccount. Khi false, Kubernetes không tự gắn default API token qua cơ chế auto-mount thông thường.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-external-client
  namespace: training
automountServiceAccountToken: false
~~~

Đặt false **không ngăn mọi đường có credential** (ví dụ env secrets, external CSI hoặc manual projected volume). Nếu Pod có nhu cầu rõ ràng, vẫn có thể khai báo **explicit** `serviceAccountToken` projection với audience riêng theo khả năng cluster, thay vì bật blanket access cho mọi workload identity.

### 10.2. Không cần Kubernetes API thì tránh token API mặc định

Một ứng dụng tĩnh chỉ phục vụ HTML không cần gọi kube-apiserver hoặc external credential federation có thể tắt auto-mount và không projection gì cả. Cấp một bearer token chỉ vì “Pod nào cũng có SA” tăng bề mặt đánh cắp credential.

### 10.3. Cần Kubernetes API thì làm đúng

Nếu workload phải đọc ConfigMap qua Kubernetes API:

1. Dùng ServiceAccount riêng cho workload.
2. Cấp `Role`/`RoleBinding` tối thiểu theo namespace/resource/verbs.
3. Dùng token cho Kubernetes API audience, theo cơ chế auto projection được quản lý hoặc explicit projection phù hợp.
4. Không đưa token qua CLI args/logs.
5. Kiểm tra cả `401` authentication và `403` authorization.

Nếu workload đồng thời gọi external relying party, dùng một projected token audience khác ở path khác; không tự coi API audience là hợp lệ cho service ngoài.

## 11. Ví dụ Pod dùng projected token audience ngoài

### 11.1. ServiceAccount được chỉ định tường minh

~~~yaml
# TEMPLATE: áp dụng chỉ trong namespace lab được cấp phép.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: vault-client
  namespace: training
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: vault-client-demo
  namespace: training
  labels:
    app: vault-client-demo
spec:
  serviceAccountName: vault-client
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
      image: registry.example.invalid/team/token-reader@sha256:VERIFIED_DIGEST
      env:
        - name: WORKLOAD_TOKEN_PATH
          value: /var/run/secrets/workload/vault-token
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
      volumeMounts:
        - name: external-identity
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: external-identity
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: vault-token
              audience: "https://vault.example.invalid"
              expirationSeconds: 3600
~~~

**Không chạy nguyên mẫu:** image digest `VERIFIED_DIGEST` là placeholder, dịch vụ `example.invalid` không tồn tại, ServiceAccount/namespace/secret policies và admission phải được kiểm tra. `defaultMode: 0440` là **octal YAML** (tương đương 288 decimal cho JSON); mode/owner hiệu lực phụ thuộc kubelet/securityContext và nên được kiểm chứng trong cluster lab.

### 11.2. Tại sao tắt auto-mount nhưng vẫn có token?

Vì Pod **khai báo projection tường minh** cho external audience. `automountServiceAccountToken: false` chỉ ngăn cơ chế tự gắn default token thông thường; nó không tự cấm mọi TokenRequest projection. Cần kiểm tra policy cụm có cho phép projection thủ công hay không.

### 11.3. Vì sao không đưa JWT vào `env.value`?

Environment value nếu chứa raw token có thể bị lưu ở PodSpec, crash dumps, traces hoặc diagnostic commands; nó cũng không tự refresh khi kubelet thay file. Mẫu chỉ đưa **đường dẫn file** vào environment, ứng dụng đọc token từ volume và không in nội dung.

### 11.4. Token của Pod này được làm gì?

Nếu external verifier cấu hình issuer/audience và cho phép `sub=system:serviceaccount:training:vault-client` theo authorization riêng, token có thể được dùng để xin credential ngắn hạn. **Nó không mặc nhiên cho phép đọc Kubernetes Secrets, ghi ConfigMaps hoặc điều khiển Pods**.

## 12. Ví dụ hai audiences cho hai client khác nhau

### 12.1. Mount theo phạm vi thực sự cần

Ví dụ một workload phải gọi cả Kubernetes API và dịch vụ ngoài. Có thể tạo hai projected sources:

~~~yaml
# PSEUDO-FRAGMENT: giá trị API_AUDIENCE phải do Platform cung cấp.
volumes:
  - name: k8s-api-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "API_AUDIENCE_FROM_CLUSTER_POLICY"
            expirationSeconds: 3600
  - name: vault-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "https://vault.example.invalid"
            expirationSeconds: 1800
~~~

Mỗi nguồn có thể được mount tới **container cần dùng** ở đường dẫn khác nhau. Đây là fragment để review, không phải PodSpec hoàn chỉnh. Không sử dụng `API_AUDIENCE_FROM_CLUSTER_POLICY` như giá trị thật và không mặc định dịch vụ ngoài chấp nhận Kubernetes API token.

### 12.2. Tách quyền đọc theo container

Nếu một sidecar chỉ gọi external Vault-like service, chỉ mount `vault-token` cho sidecar; nếu app chính chỉ gọi Kubernetes API, chỉ mount `k8s-api-token` cho app. Tuy nhiên **ServiceAccount identity là cấp Pod**, nhiều containers vẫn dùng cùng SA; nếu hai thành phần cần quyền Kubernetes RBAC khác nhau, xem xét tách thành các Pods/workloads với ServiceAccounts riêng.

### 12.3. Chia sẻ một token cho nhiều services làm tăng rủi ro

Không đặt cùng một raw token trong shared `emptyDir` để mọi container đọc và gửi tới bất cứ endpoint nào. Hạn chế token exposure, dùng distinct audiences/paths và kiểm soát mounts; không dùng public Ingress hay log collector như kênh phân phối credential.

### 12.4. Chống cấu hình audience sai

Thiết kế tests bảo đảm:

- Token API có expected API audience (theo cấu hình cụm).
- Token external có expected external audience.
- External verifier **reject** token API audience, kể cả chữ ký hợp lệ.
- API server không chấp nhận token external nếu audience đó không được cấu hình là API audience.
- Token mỗi bên còn phải đáp ứng subject/namespace/SA policy và quyền riêng.

## 13. Kubernetes RBAC: xác thực có thể PASS, quyền vẫn FAIL

### 13.1. Role cho một ConfigMap cụ thể

~~~yaml
# TEMPLATE chỉ để hiểu RBAC; cần review theo namespace và use case.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-approved-config
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["runtime-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-config-reader
  namespace: training
subjects:
  - kind: ServiceAccount
    name: metrics-reader
    namespace: training
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-approved-config
~~~

Không thể suy RoleBinding này có hiệu lực với SA `vault-client` ở mục 11; nó dành cho `metrics-reader`. Có thể sửa subject theo workload thực, nhưng **không cấp quyền đọc `secrets`** chỉ để tránh `403`.

### 13.2. `get` khác `list` và `watch`

`resourceNames` và `get` giới hạn tới resource đã chỉ định. Các hành vi `list/watch` có semantics khác khi kết hợp resourceNames/field selectors, vì thế không tự thay `get` bằng `list` để đơn giản hóa code nếu không cần.

### 13.3. AuthN/AuthZ matrix

| Token và request | Xác thực | Ủy quyền | Kết quả điển hình |
|---|---|---|---|
| Sai signature/issuer | FAIL | Chưa tới | 401 |
| Sai audience | FAIL | Chưa tới | 401 |
| Hết `exp` | FAIL | Chưa tới | 401 |
| Token hợp lệ, SA thiếu `get configmaps` | PASS | FAIL | 403 |
| Token hợp lệ, RoleBinding đúng resource/verb | PASS | PASS | Request có thể thành công |
| Token hợp lệ nhưng ConfigMap không tồn tại | PASS | Có thể PASS | 404 hoặc kết quả tương ứng |

Mã HTTP chỉ là tín hiệu ban đầu; reverse proxies/admission webhooks/backend có thể có response khác. Dùng API audit, auth result và error body **đã redacted** để xác định root cause.

### 13.4. Tránh ServiceAccount `default` làm tất cả

Tạo SA riêng theo workload có owner rõ, không share giữa nhiều apps với RBAC khác nhau. Nếu attacker lấy token của một app, blast radius của quyền SA bị hạn chế hơn so với một SA dùng chung có quyền quản trị namespace.

## 14. TokenReview: nhờ Kubernetes xác minh credential

### 14.1. Khi nào dùng?

Một dịch vụ ngoài cluster hoặc service mesh auth component có thể gửi JWT của workload tới Kubernetes TokenReview API, yêu cầu API server kiểm tra token cho **audience mà dịch vụ ấy phục vụ**. Cách này hữu ích khi relying party cần kiểm chứng token binding với ServiceAccount/Pod đang tồn tại theo khả năng API server, thay vì chỉ giải chữ ký offline.

### 14.2. TokenReview request

~~~yaml
# CHỈ MẪU SCHEMA: đừng đưa JWT thật vào file Git/ticket/log.
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "REDACTED_JWT_NOT_REAL"
  audiences:
    - "https://vault.example.invalid"
~~~

Trong dịch vụ thật, credential cần được truyền qua kênh TLS bảo vệ, request không bị log body. Trường `spec.audiences` phải tương ứng với **relying party** muốn xác minh, không để trống do tiện tay nếu yêu cầu external audience.

### 14.3. Một kết quả TokenReview hợp lệ

~~~yaml
# FIxture mô tả, không phải phản hồi đã chạy từ cluster.
status:
  authenticated: true
  audiences:
    - "https://vault.example.invalid"
  user:
    username: "system:serviceaccount:training:vault-client"
    uid: "SA-UID-PLACEHOLDER"
    groups:
      - "system:serviceaccounts"
      - "system:serviceaccounts:training"
      - "system:authenticated"
~~~

Relying party cần kiểm tra `authenticated=true`, **audience được xác minh**, danh tính thuộc allowlist và ủy quyền riêng. Không suy từ `authenticated=true` rằng ServiceAccount này được đọc mọi secret. Phần `status.audiences`/`status.user.extra` thực tế có thể thay đổi theo token/cluster/version.

### 14.4. Ai có quyền gọi TokenReview?

TokenReview là Kubernetes API resource cần permission phù hợp, thường `create` trên `tokenreviews.authentication.k8s.io`. Cần cấp quyền cho **verifier service**, không cấp cho mọi workload client chỉ để tránh lỗi `403`.

~~~yaml
# TEMPLATE: ClusterRole có phạm vi nhạy cảm; chỉ platform owner
# được xét quyền và binding với verifier identity cụ thể.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: external-tokenreview-verifier
rules:
  - apiGroups: ["authentication.k8s.io"]
    resources: ["tokenreviews"]
    verbs: ["create"]
~~~

Vì TokenReview API là **cluster-scoped**, binding quyền phải được cấu hình đúng cho resource cluster-scoped (thường ClusterRoleBinding) và gắn với verifier principal được phê duyệt. Không tạo binding wildcard hay cấp `cluster-admin`.

### 14.5. TokenReview cũng có tradeoffs

- API server/đường mạng có thể lỗi hoặc bị quá tải.
- Mỗi lần kiểm tra tạo độ trễ/cost; caching cần TTL ngắn và revocation semantics rõ.
- Relying party cần credential riêng để gọi API server, không được lộ.
- Phải biết đang xác minh **cluster nào** nếu cùng verifier hỗ trợ nhiều clusters.
- API server trả `authenticated` chưa thay authorization của Vault-like service.
- Không trả raw JWT vào response hoặc access logs khi token invalid.

Một fallback nguy hiểm là “TokenReview không phản hồi thì mặc định allow”. Phải có fail-safe behavior, circuit breaker có kiểm soát và operational recovery plan.

## 15. Offline verification bằng OIDC/JWKS

### 15.1. Luồng xác minh

~~~mermaid
flowchart TD
  B["Backend nhận JWT từ workload"] --> ISS["Expected issuer allowlist"]
  ISS --> KEY["Lấy JWKS từ issuer tin cậy qua TLS"]
  KEY --> SIG["Xác minh chữ ký với algorithm/key whitelist"]
  SIG --> TIME["exp/nbf/iat và clock skew"]
  TIME --> AUD["aud khớp expected relying-party audience"]
  AUD --> SUB["sub và Kubernetes identity restrictions"]
  SUB --> AUTH["Backend authorization và policy"]
  AUTH --> RESP["Cấp quyền/short-lived backend credential"]
~~~

JWT header `kid` có thể chỉ key phù hợp trong JWKS. Nhưng không được cho token tự quyết định một arbitrary `jku`, `x5u` hoặc `alg` rồi tin nguồn ngoài allowlist. Phải chống thuật toán `none`/algorithm confusion bằng thư viện được audit và expected algorithms cấu hình trước.

### 15.2. Những điều phải kiểm tra

1. Issuer chính xác và trusted signing keys, không dựa vào claim chưa verify.
2. JWT signature và thuật toán được chấp nhận.
3. `exp` chưa hết, `nbf` đã đến, giới hạn `iat`/token age theo policy.
4. `aud` chứa relying-party audience **được cấu hình**.
5. `sub` nằm trong SA/namespace/repository/workload allowlist, có kiểm soát issuer/cluster.
6. Nếu relying party yêu cầu Pod-bound identity, phải biết claims binding và cách xác minh hiệu lực.
7. Authorization của backend (secret path, role, account, TTL) không lấy mù quáng từ token.

### 15.3. Giới hạn về thu hồi

Verifier offline kiểm tra signature/claims có thể **không phát hiện ngay** Pod bị xóa, SA bị xóa/recreate hoặc quyền bị thu hồi trước `exp`. TokenReview online có thể phản ánh thông tin hiệu lực tương ứng qua Kubernetes API; mức độ bảo đảm phụ thuộc issuer/server/đường mạng/caching và token binding.

Vì vậy, TTL ngắn và cache TTL phù hợp rất quan trọng nếu không gọi TokenReview cho mỗi yêu cầu.

### 15.4. JWKS cache/rotation

Nếu API server xoay key, backend cần refresh JWKS từ nguồn tin cậy. Cache quá lâu khiến token mới bị từ chối; cache quá ngắn tăng tải hoặc biến issuer outage thành login outage. Không chọn cách “tắt signature verification” để vượt lỗi key rotation.

## 16. Federation: đổi token Kubernetes lấy credential bên ngoài

### 16.1. Pattern

~~~mermaid
flowchart LR
  POD["Pod / KSA"] --> TOK["Projected JWT với external audience"]
  TOK --> EXT["External STS/Vault-like verifier"]
  EXT --> TR["Issuer/JWKS hoặc TokenReview"]
  TR --> MAP["Mapping issuer + SA + namespace → backend role"]
  MAP --> SHORT["Short-lived scoped backend credential"]
  SHORT --> API["Cloud API / secret backend"]
~~~

Điểm mạnh là hạn chế phân phối static cloud API keys qua Kubernetes Secrets hoặc Docker images. Nhưng nếu backend nhận identity rộng, mọi Pod có cùng SA hoặc attacker có token đúng audience có thể xin credential theo role mapping đó.

### 16.2. Chọn audience cho federation

Audience thường là một identifier cụ thể do external STS/Vault/cloud provider quy định. Nó có thể không phải HTTP URL; **đừng tự sáng tạo một hostname** khi provider có yêu cầu cố định. Mẫu `https://vault.example.invalid` chỉ để minh họa cách cấu hình.

### 16.3. Federation trust policy

Phải ràng buộc:

- Issuer/cluster cụ thể.
- Expected audience chính xác.
- ServiceAccount namespace và name; cân nhắc UID/object binding nếu hệ thống hỗ trợ.
- Backend role/permissions tối thiểu.
- TTL tối đa của credential trao đổi.
- Egress/protocol/TLS tới endpoint nhận token.
- Audit về credential exchange, kể cả lỗi `aud`/`iss`/`sub`.

### 16.4. Thời hạn hai credential khác nhau

Token Kubernetes có thể hết hạn sau một giờ, trong khi cloud credential phát hành từ STS có TTL riêng, có thể ngắn hoặc dài hơn theo policy provider. **Không suy rằng hết hạn Kubernetes token lập tức thu hồi cloud credential đã cấp**. Cần đánh giá revoke/caching/session lifetime của bên ngoài.

### 16.5. External role không là Kubernetes RBAC

Một Pod không có quyền `get secrets` trong Kubernetes vẫn có thể được Vault-like backend cho đọc một đường dẫn secret riêng **nếu** federation mapping cho phép. Đây là hai hệ authorization khác nhau; phải review cả hai, không giả định RBAC bảo vệ mọi external service.

## 17. Threat model: token bị đánh cắp có thể được phát lại

### 17.1. Các đường lộ thường gặp

| Nguồn lộ | Cách phát sinh | Kiểm soát |
|---|---|---|
| Read file trong Pod | RCE đọc projected token | App hardening, non-root, least permissions, egress controls |
| Env/log/debug output | App in `Authorization: Bearer ...` | Redaction, logging allowlist, tracing scrub |
| Sidecar/agent | Mount chung hoặc exec được cấp quyền | Mount tối thiểu, isolate trust domains |
| CI/build artifacts | Script copy token từ runtime/runner | Không đưa runtime token vào image/artifact, secret scanning |
| HostPath/runtime socket | Pod quyền cao đọc node volumes/containers | Pod Security, seccomp/LSM, chặn privileged/hostPath |
| SSRF/proxy misuse | Gửi token đến endpoint không đáng tin | URL allowlist, TLS, redirects/egress restrictions |
| Metrics/crash dumps | Token nằm trong heap, logs, traces | Dump controls, encryption/retention, scopes |
| API debug web UI | Admin vô tình copy token lên ticket | Redacted diagnostics và access reviews |

### 17.2. Audience giảm phạm vi, không vô hiệu credential theft

Nếu token được phát hành cho backend A, dịch vụ B thực thi expected audience đúng sẽ từ chối nó. Nhưng attacker vẫn có thể sử dụng token tại **chính backend A** trong thời hạn hiệu lực nếu không có binding bổ sung hoặc cơ chế bảo vệ khỏi replay. TLS không ngăn người đã lấy được raw token sử dụng credential ở nơi được phép.

### 17.3. TTL giảm exposure window, không sửa RCE

Một token hết hạn sau 15 phút làm giảm thời gian dùng lại, nhưng nếu attacker còn quyền đọc file trong Pod, họ có thể lấy token mới sau rotation. Phải sửa lỗ hổng ứng dụng, thu hẹp RBAC/backend role, cô lập workload và kiểm tra hoạt động trái phép.

### 17.4. Object binding và offline revocation

Pod-bound token có thể trở nên không hợp lệ khi đối tượng bound bị xóa theo quy tắc Kubernetes. Tuy nhiên relying party xác minh **chỉ JWT offline** có thể không biết việc xóa Pod ngay lập tức. Đừng nhầm “token có Pod UID claim” với khả năng offline verifier tự biết trạng thái Pod sống/chết.

### 17.5. Token là bearer credential

Phần lớn ServiceAccount tokens dạng bearer: ai trình token hợp lệ trong phạm vi xác thực có thể impersonate identity, trừ khi relying party có controls khác. Không mặc định token bị ràng buộc cryptographically vào mạng/IP/process đang chạy. Có thể dùng mTLS/DPoP hoặc cơ chế sender-constrained khác nếu hệ sinh thái hỗ trợ, nhưng chúng **không xuất hiện mặc định** chỉ vì token có `aud`.

## 18. Pod hardening để hạn chế đọc và xuất token

### 18.1. Baseline runtime

~~~yaml
# TEMPLATE securityContext; cần kiểm tra image hỗ trợ non-root/read-only.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: app
    image: registry.example.invalid/demo/app@sha256:VERIFIED_DIGEST
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
~~~

Chỉ là fragment cho review, không phải một Pod hoàn chỉnh. Cần ServiceAccount riêng, resource budgets, NetworkPolicy/egress policy, admission, image verification và secrets design.

### 18.2. Read-only token mount không làm token không thể đánh cắp

`readOnly: true` ngăn ghi/đổi projected token từ container theo mount semantics thông thường, nhưng app có quyền đọc vẫn có thể sao chép token sang stdout, memory, network hoặc file khác. Muốn giảm nguy cơ cần giảm quyền của process, giảm attack surface, egress và backend role.

### 18.3. Không nâng quyền để sửa lỗi TokenRequest

Nếu kubelet báo lỗi không mount được projected token hoặc ứng dụng nhận `EACCES`, không bật `privileged`, `hostNetwork` hoặc mount Docker socket để “chữa”. Kiểm tra Pod/serviceAccount existence, TokenRequest API authorization/config, projected volume path/mode, UID/GID và node logs theo quyền được cấp.

### 18.4. Secrets và tokens phải được quản lý riêng

Một projected token có thể dùng để **đổi** lấy database/cloud credential ngắn hạn; không copy raw token vào image config, ConfigMap hoặc PV dùng chung. Nếu cần lưu credential sau exchange, dùng memory/secret manager hoặc mount tối thiểu và retention phù hợp.

### 18.5. Sidecar không đồng nghĩa boundary tin cậy độc lập

Hai containers cùng Pod có thể chia sẻ network namespace, một số volumes và ServiceAccount identity. Không coi chúng có isolation giống hai Pods độc lập với identity/RBAC riêng. Khi sidecar không đáng tin bằng ứng dụng chính, cân nhắc tách Pods hoặc cơ chế isolation/credential broker được đánh giá.

## 19. Tính sẵn sàng: token expiry và 401 storm

### 19.1. Lỗi khi app cache token suốt đời tiến trình

~~~text
T0:  kubelet ghi T1, exp = T0 + ~1h
T1:  app đọc T1 một lần lúc startup
T2:  kubelet refresh T2 vào file projection
T3:  app vẫn giữ T1 → API trả 401 khi T1 hết hạn
T4:  operator restart Pod → app đọc T2, tạm hết lỗi
~~~

Restart có thể tạm giúp ứng dụng đọc token mới, nhưng **root cause** là refresh logic của client. Không xây runbook chỉ định restart hàng loạt mỗi giờ.

### 19.2. Recovery tốt hơn

1. Giữ path token thay vì raw token cố định.
2. Reopen file trước yêu cầu hoặc cache có expiry.
3. Khi 401, đọc token mới đúng một lần và retry có hạn (không loop).
4. Phân biệt 403/authorization failure với 401/credential invalid.
5. Nếu token vẫn mới nhưng 401, kiểm tra audience/issuer, time drift và key rotation.
6. Có circuit breaker để không gửi hàng nghìn TokenReview khi backend lỗi.
7. Giám sát latency/availability của issuer/TokenRequest và relying party.

### 19.3. Liveness và readiness

Nếu external verifier lỗi, app có thể tạm NotReady nếu không thể đáp ứng chức năng chính. Nhưng liveness restart mỗi khi backend trả 401/503 có thể gây restart storm. Health contract phải phân biệt ứng dụng deadlocked với dependency/auth problem có thể phục hồi.

### 19.4. Kubelet/TokenRequest outage

Nếu API server tạm không cấp token mới, token hiện tại có thể tiếp tục dùng **tới khi hết hạn**; sau đó auth có thể thất bại. Cần metrics và retry/backoff nhưng không tự tăng TTL lên nhiều năm vì một sự cố nhất thời. Đánh giá HA của control plane và budget refresh.

## 20. Chẩn đoán sự cố dựa trên tín hiệu đúng lớp

### 20.1. Bảng phân biệt

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| Pod không có token file | auto-mount disabled, thiếu explicit projection hoặc mount lỗi | PodSpec hiệu lực, ServiceAccount, kubelet events |
| `Permission denied` khi đọc file | UID/GID/`fsGroup`/mode/LSM | Metadata ownership và securityContext |
| 401 sau gần một giờ | App giữ token cũ | `exp`/rotation/reopen behavior, request timestamps |
| 401 ngay từ đầu | Sai issuer/audience/signature/clock, file token sai | Expected aud/iss, verifier trust config, TLS/TokenReview |
| 403 khi gọi API | Identity xác thực nhưng thiếu RBAC | Role/RoleBinding, resource/verb, audit |
| 403 từ Vault-like backend | Policy backend không cho path/role | Backend role mapping, issuer+sub+aud |
| TokenReview `authenticated=false` | Token không hợp lệ theo API server/audience | TokenReview status.error (redacted), audiences |
| Backend lỗi sau key rotation | JWKS cache quá lâu hoặc trusted keys sai | Key set/issuer metadata, cache expiry, logs |
| Sau Pod deletion, verifier offline vẫn chấp nhận JWT | Không kiểm tra object binding online | Offline validation mode, remaining TTL |
| Token khác giữa hai lần đọc | Kubelet rotation bình thường | File update timing, exp delta; không so raw tokens trong logs |
| Rò credential trong logs | Header/exception/debug leak | Redacted traces, log access, incident evidence |
| JWT có `aud` đúng nhưng backend cấp quyền quá rộng | Authorization mapping sai | Backend policy, group/subject allowlist |

### 20.2. Kế hoạch triage `401`

1. Có nhận được HTTP response từ **đúng relying party** qua TLS không?
2. Token lấy từ projected path nào, có đang dùng bản cache cũ không?
3. `iss` và expected issuer có khớp policy của relying party không?
4. `aud` có chứa audience được phía nhận chấp nhận không?
5. `exp/nbf` và clock skew thế nào?
6. JWKS/key rotation hoặc TokenReview availability có vấn đề không?
7. ServiceAccount/Pod binding còn hiệu lực không?
8. Nếu xác thực PASS nhưng thao tác FAIL, có phải `403` từ RBAC/backend role không?

Không log raw `Authorization` header để tìm lỗi. Thay vào đó lưu request ID, reason code, expected audience alias, issuer identifier **đã được duyệt ghi log**, token age/expiry bucket (không raw JWT).

### 20.3. Pod status không phản ánh token validity

Pod `Running`, `Ready` hoặc Docker HEALTHCHECK `healthy` không tự bảo đảm external relying party vẫn chấp nhận token. Có thể đo một **readiness dependency condition** riêng khi ứng dụng hoàn toàn không thể phục vụ nếu không xác thực được, nhưng tránh đưa network-heavy TokenReview vào `livenessProbe` làm restart storm.

### 20.4. Node events và cluster health

Nếu token projection không thành công, có thể có kubelet volume setup/TokenRequest errors. Kiểm tra node pressure, network tới control plane, ServiceAccount existence và feature/version support. Không tự sửa kube-apiserver signing key/issuer production chỉ vì một Pod báo `401`.

## 21. Audience và quyền: ma trận thiết kế

### 21.1. Tách các relying parties

| Workload | Nhu cầu | Audience | Authority/authorization |
|---|---|---|---|
| Config reader | Đọc một ConfigMap | Kubernetes API audience của cluster | Namespaced Role/RoleBinding |
| Vault client | Xin credential cho path cụ thể | Audience Vault-like backend | Backend role gắn issuer+SA |
| Cloud storage uploader | Đổi token lấy STS credential | Audience do cloud provider yêu cầu | Cloud IAM trust policy và scoped role |
| Public web frontend | Không cần Kubernetes API/federation | Không mount token | Không cấp unnecessary SA credential |
| Metrics sidecar | Truy cập metrics riêng | Có thể không cần SA token | App-specific authentication hoặc network policy |
| One-off migration Job | Truy cập resource theo công việc | Audience đúng bên nhận | SA/job-scoped RBAC, time-boxed execution |

### 21.2. Một ServiceAccount cho mọi workload là anti-pattern

Nếu 50 Deployments cùng dùng `default` SA có RoleBinding rộng, bất kỳ Pod nào bị RCE cũng có thể thừa hưởng quyền chung. Chia SA theo workload/trust domain và scope, để giảm blast radius; tách riêng ServiceAccount cho controller có quyền quản trị so với application chỉ đọc một ConfigMap.

### 21.3. Token không nên vượt qua boundary bất ngờ

Ví dụ token được tạo cho Vault-like backend nhưng ứng dụng gửi nó kèm mọi HTTP request tới API khách hàng: chính sách audience của các bên nhận có thể từ chối, nhưng token đã bị **phát tán** tới nhiều chỗ. Thiết kế HTTP client chỉ gắn Authorization header ở endpoint được allowlist, cấm redirect cross-origin và không tái sử dụng một session chung cho mọi domain.

### 21.4. Multiple cluster federation

Một backend phục vụ clusters A và B nên có cấu hình trust per issuer/cluster và identity mapping. Một SA tên `default` hoặc `payments` không đủ phân biệt quyền nếu namespace/name trùng; ràng buộc thêm issuer và cluster account/subject conditions theo khả năng provider.

## 22. Kiểm soát tại CI/CD, GitOps và admission

### 22.1. Policy nên kiểm tra

- Workload có ServiceAccount riêng, không dùng `default` trừ khi được duyệt.
- `automountServiceAccountToken: false` cho workloads không cần Kubernetes API token tự động.
- Nếu projection, audience chính xác và không wildcard/broad.
- TTL yêu cầu nằm trong khoảng chuẩn theo policy và khả năng API server.
- Projected token chỉ mount cho container cần dùng, read-only.
- Không truyền raw token qua env value, image build args hoặc command-line arguments.
- Role/RoleBinding giới hạn namespace/resourceNames/verbs đúng use case.
- External verifier cấu hình issuer, audience, subject, backend role và token cache policy.
- Pod security: non-root, drop capabilities, seccomp/LSM, no hostPath/privileged trừ ngoại lệ.
- Image được quét, xác minh signer/provenance và deploy theo digest.
- Có tests token refresh, 401 recovery, revocation/binding và key rotation behavior.

### 22.2. Policy giả mô tả ý định

~~~yaml
# PSEUDO-POLICY — KHÔNG phải schema áp thẳng cho Kubernetes,
# OPA/Gatekeeper, Kyverno hoặc Sigstore policy-controller.
workload_identity_policy:
  no_unneeded_default_api_token: true
  require_serviceaccount_per_workload: true
  require_explicit_audience_for_external_token: true
  allowed_external_audiences:
    - "https://vault.example.invalid"
  max_requested_token_ttl_seconds: 3600
  forbid_legacy_nonexpiring_tokens: true
  require_verified_issuer_and_subject: true
  require_tokenreview_or_trusted_jwks_validation: true
  forbid_raw_token_in_env_logs_or_images: true
  require_mount_scoping_and_readonly: true
  require_nonroot_and_runtime_restrictions: true
  require_external_role_allowlist: true
  require_rotation_and_revocation_tests: true
~~~

Các keys là **ý tưởng kiểm soát**. Chúng không tự trở thành admission rules nếu chưa được triển khai và test trong policy engine/backend, và không áp cùng một TTL mọi workloads khi có yêu cầu hệ thống đặc biệt.

### 22.3. GitOps source vs PodSpec hiệu lực

Admission webhook, default ServiceAccount selection hoặc mutation có thể tạo volume mounts/tokens không nằm trong source YAML. Phải kiểm tra **Pod object đang chạy và kubelet-projected file behavior** theo quyền, không chỉ source Git.

### 22.4. Dynamic risk

RBAC thay đổi, signer keys rotate, Pod bị xóa, identity policy backend thay đổi hoặc CVE mới có thể làm trạng thái tin cậy khác đi sau deploy. Admission không tự đánh giá lại mọi Pod khi các điều kiện đó đổi; cần monitoring/reconciliation.

## 23. Quy tắc lab và bảo vệ credential

### 23.1. Phạm vi

Các lab A–F đầu tiên sử dụng **fixture không phải token thật**, Python standard library hoặc YAML minh họa. Lab tùy chọn với Kubernetes yêu cầu **namespace riêng được phép**, ServiceAccount giả và quyền truy cập tối thiểu.

Tuyệt đối không:

- In một JWT thật bằng `cat`/`echo` rồi dán vào chat, issue, CI logs hoặc notebook.
- Dump `kubectl get secrets -o yaml` để tìm ServiceAccount token.
- Dùng token production để thử phát lại ở dịch vụ ngoài.
- Đặt token thật vào Dockerfile, `ENV`, git repo hoặc public gist.
- Cố đánh cắp token từ Pod/service của người khác.
- Tắt TLS/signature/audience verification chỉ để lab pass.

### 23.2. Bảng trạng thái bài nộp

Mỗi lab phải ghi `PASS`, `FAIL` hoặc `NOT_EXECUTED` theo evidence. Nếu chỉ đọc ví dụ mà chưa chạy, ghi `NOT_EXECUTED` chứ không tự báo thành công trên cluster thật.

### 23.3. Phân biệt validation giả và production verifier

Hàm Python kiểm tra claims trong một dictionary chỉ minh họa điều kiện, **không có khả năng xác thực chữ ký**. Một payload tự viết với `iss` và `aud` đúng vẫn không được phép dùng làm bearer credential. TokenReview/OIDC trust verification thật phải được thực thi bởi thành phần có quyền/trust configuration đã được duyệt.

## 24. Lab A — Tính TTL và kiểm tra claims bằng dữ liệu hoàn toàn giả

### 24.1. Mục tiêu

Hiểu logic `aud`, `iss`, `sub`, `nbf` và `exp` qua một Python dictionary. Lab **không phát hành JWT**, không tải JWKS, không sử dụng Kubernetes API và không tạo secrets.

### 24.2. Chương trình Python standard library

~~~python
from copy import deepcopy

# FIXTURE KHÔNG CÓ SIGNATURE: không dùng để xác thực người dùng thật.
CLAIMS = {
    "iss": "https://issuer.example.invalid/cluster-training",
    "sub": "system:serviceaccount:training:vault-client",
    "aud": ["https://vault.example.invalid"],
    "iat": 1800000000,
    "nbf": 1800000000,
    "exp": 1800003600,
}
NOW = 1800000300  # thời gian giả cố định, không dùng đồng hồ thực
EXPECTED_ISSUER = "https://issuer.example.invalid/cluster-training"
EXPECTED_AUDIENCE = "https://vault.example.invalid"
EXPECTED_SUBJECT = "system:serviceaccount:training:vault-client"


def check_claims_only(data, now):
    """Demo logic, tuyệt đối không phải token verifier."""
    if data.get("iss") != EXPECTED_ISSUER:
        return "REJECT_ISSUER"
    audience = data.get("aud")
    if isinstance(audience, str):
        audience = [audience]
    if not isinstance(audience, list) or EXPECTED_AUDIENCE not in audience:
        return "REJECT_AUDIENCE"
    if data.get("sub") != EXPECTED_SUBJECT:
        return "REJECT_SUBJECT"
    timestamps = [data.get(k) for k in ("iat", "nbf", "exp")]
    if any(type(v) not in (int, float) for v in timestamps):
        return "REJECT_TIME_FORMAT"
    if data["nbf"] > now or data["iat"] > now + 30:
        return "NOT_YET_VALID"
    if data["exp"] <= now:
        return "EXPIRED"
    if data["exp"] <= data["iat"]:
        return "INVALID_TTL"
    return "CLAIMS_MATCH_FIXTURE_ONLY"


cases = {
    "matching": deepcopy(CLAIMS),
    "wrong_audience": dict(CLAIMS, aud=["kubernetes.default.svc"]),
    "wrong_issuer": dict(CLAIMS, iss="https://attacker.example.invalid"),
    "wrong_subject": dict(CLAIMS, sub="system:serviceaccount:other:admin"),
    "expired": dict(CLAIMS, exp=NOW - 1),
    "not_yet_valid": dict(CLAIMS, nbf=NOW + 100),
}
outcomes = {name: check_claims_only(value, NOW)
            for name, value in cases.items()}
print(outcomes)

assert outcomes == {
    "matching": "CLAIMS_MATCH_FIXTURE_ONLY",
    "wrong_audience": "REJECT_AUDIENCE",
    "wrong_issuer": "REJECT_ISSUER",
    "wrong_subject": "REJECT_SUBJECT",
    "expired": "EXPIRED",
    "not_yet_valid": "NOT_YET_VALID",
}
assert CLAIMS["exp"] - CLAIMS["iat"] == 3600
~~~

### 24.3. Phân tích

- `wrong_audience` bị từ chối dù `iss` và `sub` đúng.
- `wrong_subject` bị từ chối dù chữ `vault` xuất hiện trong `aud`.
- `expired` không thể được chấp nhận chỉ vì signature (nếu có) vẫn toán học hợp lệ.
- Các con số `NOW`, `iat`, `exp` là UTC epoch **giả**; thay bằng thời gian thật chỉ khi triển khai verifier được audit.

### 24.4. Giới hạn không được bỏ qua

Hàm `check_claims_only` **không verify signature, JWKS, TLS, Pod binding hoặc authorization**. Một attacker có thể tạo dictionary giống `CLAIMS`; vì vậy kết quả `CLAIMS_MATCH_FIXTURE_ONLY` không bao giờ là `AUTHENTICATED=true`.

### 24.5. Câu hỏi

1. Tại sao chỉ kiểm tra `sub` mà không kiểm tra `aud` là nguy hiểm?
2. Vì sao `exp-iat=3600` trong fixture không chứng minh API server thật đã cấp token đúng TTL?
3. Nếu backend thực tế nhận token có `aud` là mảng hai giá trị, nó nên áp policy gì?
4. Nếu clock skew của node và verifier lệch, lỗi nào có thể xuất hiện?

## 25. Lab B — Decode một JWT giả mà không xác minh chữ ký

### 25.1. Mục tiêu

Hiểu rằng **Base64URL decode chỉ là giải mã văn bản**, không phải authentication. Lab tạo một chuỗi JWT **không có chữ ký hợp lệ** và minh họa vì sao thay `aud` trong payload dễ dàng nhưng không biến nó thành credential được tin.

### 25.2. Chương trình

~~~python
import base64
import json


def encode_json(value):
    raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_payload_without_verification(fake_compact):
    pieces = fake_compact.split(".")
    if len(pieces) != 3:
        raise ValueError("not a compact 3-part format")
    data = pieces[1]
    padded = data + "=" * (-len(data) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


# Đây là chuỗi vô hiệu, không được gửi tới bất kỳ API server nào.
header = {"typ": "JWT", "alg": "none"}
payload = {
    "iss": "https://issuer.example.invalid/training",
    "sub": "system:serviceaccount:training:demo",
    "aud": ["https://vault.example.invalid"],
    "exp": 1800003600,
}
fake = encode_json(header) + "." + encode_json(payload) + "."
decoded = decode_payload_without_verification(fake)
assert decoded == payload

# Một người bất kỳ có thể thay payload nếu KHÔNG verify signature.
forged_payload = dict(payload, aud=["https://other.example.invalid"])
forged = encode_json(header) + "." + encode_json(forged_payload) + "."
assert decode_payload_without_verification(forged)["aud"] == [
    "https://other.example.invalid"
]

print("DECODE_ONLY_NOT_AUTHENTICATED")
print("original audience:", decoded["aud"])
print("forged audience:", forged_payload["aud"])
~~~

### 25.3. Kết luận

Nếu một backend chỉ chạy `json.loads(base64url(jwt.payload))` rồi kiểm tra `aud`, attacker có thể tạo JWT giả đáp ứng mọi claims. Verifier thực phải dùng cryptographic JWT library tin cậy, issuer/JWKS allowlist, expected algorithm, `exp/nbf/aud/sub` và backend authorization.

### 25.4. Không dùng với token thật

Lab cố ý không có private/public signing keys. Không sửa chương trình thành “in toàn bộ JWT thật” từ Pod để thử. Khi cần chẩn đoán, chỉ xuất metadata đã được phép và không đăng raw JWT ở nơi khác.

## 26. Lab C — Mô phỏng kubelet rotation và file descriptor cũ

### 26.1. Mục tiêu

Giải thích bằng code vì sao **mở lại token path** đọc nội dung mới còn FD đã mở có thể đọc nội dung cũ. Lab tạo đúng ba file marker giả trong `TemporaryDirectory`, không có ServiceAccount token thật.

### 26.2. Code cho Linux/POSIX với symlink support

~~~python
import os
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="token-rotation-lab-") as tmp:
    root = Path(tmp)
    version1 = root / "..version-1"
    version2 = root / "..version-2"
    version1.mkdir(mode=0o700)
    version2.mkdir(mode=0o700)
    (version1 / "identity.token").write_text("FAKE_TOKEN_V1\n")
    (version2 / "identity.token").write_text("FAKE_TOKEN_V2\n")

    active = root / "..data"
    active.symlink_to(version1.name)
    token_path = root / "identity.token"
    token_path.symlink_to("..data/identity.token")

    with token_path.open("r", encoding="utf-8") as old_fd:
        first_read = old_fd.read()
        assert first_read == "FAKE_TOKEN_V1\n"

        next_link = root / "..data.next"
        next_link.symlink_to(version2.name)
        os.replace(next_link, active)   # Thay symlink name atomically

        # Reopen pathname → đi qua ..data mới.
        reopened = token_path.read_text(encoding="utf-8")
        assert reopened == "FAKE_TOKEN_V2\n"

        # FD cũ vẫn đọc inode đã mở trước đó.
        old_fd.seek(0)
        cached_fd_read = old_fd.read()
        assert cached_fd_read == "FAKE_TOKEN_V1\n"

    print("old FD:", cached_fd_read.strip())
    print("reopened path:", reopened.strip())

print("LAB PASS: token path changed, old file descriptor did not")
~~~

### 26.3. Ý nghĩa vận hành

Projected volume của kubelet thường dùng versioned directories và symlink `..data` theo atomic writer pattern. Một app đọc JWT vào biến một lần có vấn đề tương tự việc giữ FD cũ—nó tiếp tục gửi token cũ sau khi file đã refresh.

### 26.4. Giới hạn

Code là mô phỏng tuần tự, không chạy kubelet/TokenRequest thực. Nó không chứng minh scheduler/CSI driver/Windows node có hành vi giống hệt, và không kiểm tra timestamp/TTL thật. Nếu platform không cho phép tạo symlink, ghi `NOT_EXECUTED`; không cần sudo hay đổi quyền host.

### 26.5. Câu hỏi

1. Tại sao app đọc token vào `ENV` ở startup có thể lỗi khi token cũ hết hạn?
2. Khi `..data` đổi, một process đang giữ FD cũ có tự đọc sang inode mới không?
3. Khi nào nên dùng periodic re-open và khi nào nên dùng token-aware client library?
4. Nếu projected file bị mount qua `subPath`, cơ chế refresh còn đúng như lab không?

## 27. Lab D — Audit Pod token projection bằng metadata, không đọc JWT

### 27.1. Mục tiêu

Nếu có namespace Kubernetes **lab** được cấp quyền, kiểm tra một Pod đã tồn tại và xác định ServiceAccount, audience, requested TTL và mounts. Không yêu cầu đọc token bytes, không gọi `kubectl get secret -o yaml` và không yêu cầu quyền quản trị.

### 27.2. Xem Pod identity

~~~bash
# Chỉ chạy trên namespace lab, thay POD_NAME bằng Pod được cấp quyền đọc.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'

kubectl -n training get serviceaccount vault-client \
  -o jsonpath='{.metadata.name}{"\tautomount="}{.automountServiceAccountToken}{"\n"}'
~~~

Một field trống có thể biểu thị **không set explicit** và cần xem default/injection behavior; không tự suy “false”.

### 27.3. Xem projection sources không lộ token

~~~bash
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\n"}{range .projected.sources[*]}{.serviceAccountToken.path}{" audience="}{.serviceAccountToken.audience}{" ttl="}{.serviceAccountToken.expirationSeconds}{"\n"}{end}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .volumeMounts[*]}{.name}{" => "}{.mountPath}{" ro="}{.readOnly}{" subPath="}{.subPath}{"\n"}{end}{end}'
~~~

Metadata path/audience có thể được quản trị viên coi là nhạy cảm về topology; chỉ chia sẻ sau redaction. Nếu Pod không có projected token, output có thể trống.

### 27.4. Quan sát metadata file khi được phép

Trong Pod lab có lệnh `ls`/`stat` và quyền `kubectl exec` riêng, có thể xem symlink/mode mà không đọc nội dung:

~~~bash
# Optional: chỉ trên Pod do nhóm lab sở hữu, không in JWT.
kubectl -n training exec POD_NAME -c app -- \
  ls -ld /var/run/secrets/workload
~~~

Không đưa `cat /var/run/secrets/workload/vault-token`, `base64`, `xxd` hoặc `env` vào bài nộp. Nếu app distroless không có `ls`, không cài shell vào production image chỉ để hoàn thành lab.

### 27.5. Phiếu kiểm tra

| Câu hỏi | Evidence |
|---|---|
| SA nào được gắn? | `spec.serviceAccountName`, ServiceAccount UID nếu được phép |
| Có auto API token không? | SA/Pod automount, effective mounts |
| External audience nào? | `serviceAccountToken.audience` |
| TTL yêu cầu? | `expirationSeconds` trong PodSpec |
| File có tự refresh được không? | Whole projection vs `subPath`, app behavior |
| Container nào được mount? | `volumeMounts` theo container |
| Có mount read-only? | `volumeMounts[].readOnly` và runtime confirmation |

Không kết luận Pod dùng token mới chỉ vì YAML có `expirationSeconds`; cần kiểm tra application reload bằng integration test có approval.

## 28. Lab E — TokenRequest ở cluster lab, không để lộ bearer token

### 28.1. Mục tiêu và điều kiện

Lab **tùy chọn**, chỉ thực hiện nếu có namespace `training`, ServiceAccount `vault-client`, quyền TokenRequest phù hợp và approval dùng **credential giả/không có quyền quan trọng**. Khác các lab trước, lệnh `kubectl create token` **thực sự phát hành bearer credential**; vì vậy tuyệt đối không chạy trên cluster production mà chưa có quy trình/phê duyệt.

### 28.2. Cách dùng CLI

~~~bash
# OPTIONAL LAB ONLY — không dùng token của tài khoản có quyền thật.
# Tắt shell tracing để credential không bị ghi vào transcript.
set +x
umask 077
TOKEN_FILE="$(mktemp)"

# Redirect trực tiếp stdout vào file riêng; KHÔNG hiển thị raw token.
kubectl -n training create token vault-client \
  --audience="https://vault.example.invalid" \
  --duration=10m > "$TOKEN_FILE"

# Chỉ xác nhận local file có data, không in JWT.
test -s "$TOKEN_FILE" && echo "LAB_TOKEN_RECEIVED"
~~~

Nếu lệnh báo thiếu quyền hoặc không hỗ trợ flags ở Kubernetes client/server version hiện có, ghi `NOT_EXECUTED`/`FAIL` đúng nguyên nhân. Không nâng quyền hoặc sử dụng một SA production nhiều quyền để làm lab pass.

### 28.3. In **metadata tối thiểu** của fixture lab (unverified)

Nếu được phép kiểm tra thông tin trong token lab, dùng Python chỉ in các claims đã được kiểm tra whitelist, **không in raw JWT**:

~~~bash
python3 - "$TOKEN_FILE" <<'PY'
import base64
import json
import sys

with open(sys.argv[1], "r", encoding="ascii") as stream:
    jwt_text = stream.read().strip()

parts = jwt_text.split(".")
if len(parts) != 3:
    raise SystemExit("NOT_COMPACT_JWT")

payload_segment = parts[1]
payload_segment += "=" * (-len(payload_segment) % 4)
untrusted_claims = json.loads(base64.urlsafe_b64decode(payload_segment))

# Decode/print không verify chữ ký. KHÔNG dùng làm authorization.
for key in ("iss", "sub", "aud"):
    value = untrusted_claims.get(key)
    print(key, str(value)[:200])  # chỉ demo trên identity của lab

iat = untrusted_claims.get("iat")
exp = untrusted_claims.get("exp")
if isinstance(iat, int) and isinstance(exp, int):
    print("requested_vs_issued_ttl_seconds:", exp - iat)
print("UNVERIFIED_CLAIMS_ONLY")
PY
~~~

Ngay cả `iss`, `sub` và `aud` cũng có thể là metadata nhạy cảm của hạ tầng; dùng namespace/issuer lab và hạn chế chia sẻ. Không lưu token file lâu hoặc copy nó vào build context, ticket, notebook hay CI artifacts.

### 28.4. Cleanup

~~~bash
# Chỉ xóa đúng file mktemp của chính lab; kiểm tra trước.
if [ -n "$TOKEN_FILE" ] && [ -f "$TOKEN_FILE" ]; then
  rm -f -- "$TOKEN_FILE"
fi
unset TOKEN_FILE
~~~

Xóa file không bảo đảm secure erasure trên SSD/snapshot, nhưng credential lab có TTL ngắn và quyền tối thiểu. Với token thật bị lộ, dùng runbook revoke/quarantine thay vì tin rằng `rm` đủ.

### 28.5. Giới hạn của kết quả

Lệnh `kubectl create token` không nhất thiết tạo một **Pod-bound token** trừ khi chỉ định binding options phù hợp và được API server hỗ trợ. TokenRequest CLI output không chứng minh ứng dụng đã reload projected token; nó chỉ chứng minh một request cấp token được thực hiện trong phạm vi permission. Không nhầm token này với service account token **legacy Secret**.

## 29. Lab F — Mô phỏng TokenReview đúng và sai audience

### 29.1. Mục tiêu

Relying party phải kiểm tra **kết quả đã được Kubernetes xác thực**, bao gồm audience và identity, trước khi áp backend authorization. Lab dùng responses được viết thủ công, không có JWT thật, không gọi cluster.

### 29.2. Fixture Python

~~~python
from copy import deepcopy

EXPECTED_AUDIENCE = "https://vault.example.invalid"
EXPECTED_USER = "system:serviceaccount:training:vault-client"

ok = {
    "status": {
        "authenticated": True,
        "audiences": [EXPECTED_AUDIENCE],
        "user": {
            "username": EXPECTED_USER,
            "uid": "SA-UID-TEST",
        },
    }
}
other_audience = deepcopy(ok)
other_audience["status"]["audiences"] = ["kubernetes-api-audience"]
other_sa = deepcopy(ok)
other_sa["status"]["user"]["username"] = (
    "system:serviceaccount:training:default"
)
not_authenticated = {"status": {"authenticated": False}}
server_error = {"status": {"error": "SIMULATED_UNAVAILABLE"}}


def decision_from_trusted_tokenreview(response):
    """Chỉ mô phỏng backend sau TokenReview có nguồn tin cậy."""
    status = response.get("status") or {}
    if status.get("authenticated") is not True:
        return "DENY_NOT_AUTHENTICATED"
    audiences = status.get("audiences") or []
    if EXPECTED_AUDIENCE not in audiences:
        return "DENY_AUDIENCE"
    user = status.get("user") or {}
    if user.get("username") != EXPECTED_USER:
        return "DENY_SUBJECT"
    return "ELIGIBLE_FOR_BACKEND_AUTHORIZATION"


results = {
    "correct": decision_from_trusted_tokenreview(ok),
    "audience_mismatch": decision_from_trusted_tokenreview(other_audience),
    "wrong_sa": decision_from_trusted_tokenreview(other_sa),
    "invalid": decision_from_trusted_tokenreview(not_authenticated),
    "outage": decision_from_trusted_tokenreview(server_error),
}
print(results)
assert results == {
    "correct": "ELIGIBLE_FOR_BACKEND_AUTHORIZATION",
    "audience_mismatch": "DENY_AUDIENCE",
    "wrong_sa": "DENY_SUBJECT",
    "invalid": "DENY_NOT_AUTHENTICATED",
    "outage": "DENY_NOT_AUTHENTICATED",
}
~~~

### 29.3. Kết quả và ý nghĩa

- `authenticated=true` chưa đủ nếu audience/subject khác.
- `status.audiences` phải được xét, không chỉ `status.user.username`.
- TokenReview outage không được tự coi là PASS.
- Ngay cả `ELIGIBLE_FOR_BACKEND_AUTHORIZATION` cũng chưa cấp secret: backend còn cần check path/role/tenant/TTL.

### 29.4. Rủi ro trust boundary

Hàm chỉ đúng khi input được lấy từ **TokenReview API đã xác thực qua TLS**, không phải JSON do client tự gửi. Trong production, attacker có thể tự gửi payload `{"authenticated":true}` nếu endpoint backend không giới hạn nguồn response. Không bao giờ dùng trực tiếp script trên làm auth service.

## 30. Lab G — Ma trận RBAC và quyền federation là hai hệ riêng

### 30.1. Dữ liệu giả

Một SA được Kubernetes API xác thực, có quyền đọc ConfigMap tên `runtime-settings`, nhưng không có quyền đọc Kubernetes Secret. External Vault-like backend lại có policy riêng để cấp một credential theo path đã được duyệt.

~~~python
IDENTITY = "system:serviceaccount:training:config-reader"
K8S_PERMISSIONS = {
    ("get", "configmaps", "runtime-settings"),
}
EXTERNAL_ROLE_PERMISSIONS = {
    ("read", "secret/data/training/metrics"),
}


def k8s_can(verb, resource, name):
    return (verb, resource, name) in K8S_PERMISSIONS


def external_can(verb, path):
    return (verb, path) in EXTERNAL_ROLE_PERMISSIONS


assert k8s_can("get", "configmaps", "runtime-settings")
assert not k8s_can("get", "secrets", "db-password")
assert not k8s_can("delete", "pods", "critical-api")
assert external_can("read", "secret/data/training/metrics")
assert not external_can("read", "secret/data/production/root")

print("LAB_PASS_SEPARATE_AUTHORIZATION_DOMAINS")
~~~

### 30.2. Cần xác minh gì thêm?

Một hệ thống thực phải nhận identity từ **đã xác thực token**, không phải đặt hằng `IDENTITY` trong code; Kubernetes API dùng RBAC đã quản trị, backend dùng role policy theo issuer/audience/sub. Nếu mất token đúng audience, attacker vẫn có thể xin những quyền external role **nằm trong scope ấy**, dù không có Kubernetes `get secrets`.

### 30.3. Bài tập

1. Vì sao deny `get secrets` ở Kubernetes chưa đủ bảo vệ mọi Vault secret?
2. Vì sao `aud` đúng chưa chứng minh có quyền đọc `secret/data/production/root`?
3. Nếu SA dùng chung giữa 20 Pods thì blast radius thay đổi thế nào?
4. Có nên tách SA/controller khác quyền khỏi app server không?

## 31. Lab H — Diễn tập incident: token bị lộ trước khi hết hạn

### 31.1. Kịch bản hoàn toàn giả

~~~text
LAB-INCIDENT-WID-004
T+00m  Pod A có projected token audience=Vault, TTL 3600s.
T+05m  Ứng dụng vô tình ghi Authorization header vào debug logs.
T+10m  Monitoring phát hiện token-like content trong log pipeline.
T+12m  Security xác nhận token của namespace training đã bị lộ.
T+15m  Team đề xuất "đợi 45 phút token tự hết hạn" và đóng incident.
T+20m  Team khác đề xuất chỉ restart Pod A để lấy token mới.
~~~

Không có JWT thật trong kịch bản. Nếu xảy ra trong thực tế, **không copy giá trị token ra thêm hệ thống khác để kiểm tra**; dùng hashes/fingerprints đã được IR phê duyệt và redaction.

### 31.2. Quyết định mong đợi

1. Xác định issuer, audience, SA/namespace, Pod UID, bound object, TTL và affected backend roles (không in JWT).
2. Đánh giá liệu token có bị truy cập/tái sử dụng trong exposure window hay không qua backend audit.
3. Khóa đường lộ: tắt debug raw header, sửa log redaction, hạn quyền xem logs.
4. Nếu rủi ro cao, cô lập/redeploy workload hoặc thu hồi/đổi SA/binding/policy theo runbook; **không giả định restart tự thu hồi token cũ ở mọi verifier offline**.
5. Hạn chế backend role/temporarily deny SA identity hoặc issuer-sub mapping khi cần theo quyền; điều này có thể chặn cả traffic hợp lệ, nên có owner/phương án khôi phục.
6. Thu hồi/rotate **credential bên ngoài đã được cấp qua federation**, nếu có; hết hạn SA token không tự thu hồi credential STS.
7. Kiểm tra sidecars, build/log caches, monitoring exports và storage retention.
8. Xác minh các workloads mới nhận tokens đúng audience/TTL và không còn rò header.
9. Lưu incident timeline, evidence và kế hoạch ngăn tái diễn.

### 31.3. Vì sao không chỉ đợi `exp`?

Trong 45 phút còn lại, bearer token có thể được dùng ở **đúng relying party**. Nếu attacker đang kiểm soát Pod hoặc log agent, họ có thể lấy token mới. Thời hạn ngắn giảm window nhưng không xóa root cause.

### 31.4. Vì sao chỉ restart chưa đủ?

Một Pod mới có thể có token mới, nhưng JWT cũ bị lộ **có thể vẫn hợp lệ tới `exp`** đối với verifier offline nếu chưa có cơ chế revoke/reject. Cần thay policy/backend access hoặc biện pháp khác theo threat model, đánh giá token binding/TokenReview semantics và exposure.

### 31.5. Bài nộp

Lập bảng: timestamp, affected identities, audiences, token/bound-object state, backend authorizations, evidence, immediate containment, credential rotation, remediation owner và post-fix verification. Không ghi raw tokens.

## 32. Lab I — Kiểm tra policy token projection bằng fixture

### 32.1. Mục tiêu

Một policy CI/admission cần phân biệt **default API token không cần thiết**, explicit token cho audience ngoài và các exceptions đã được duyệt. Lab mô phỏng với Python dictionaries; không chạy admission, không thay cluster.

### 32.2. Dữ liệu

~~~python
# FAKE EFFECTIVE POD SPECS — tuyệt đối không phải Kubernetes admission.
pods = [
    {
        "name": "static-frontend",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [],
    },
    {
        "name": "external-vault-client",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "https://vault.example.invalid",
                "expirationSeconds": 1800,
                "readOnly": True,
                "usesSubPath": False,
            }
        ],
    },
    {
        "name": "wrong-audience",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "kubernetes-default-api",
                "expirationSeconds": 3600,
                "readOnly": True,
                "usesSubPath": False,
            }
        ],
    },
    {
        "name": "long-lived",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "https://vault.example.invalid",
                "expirationSeconds": 86400,
                "readOnly": True,
                "usesSubPath": False,
            }
        ],
    },
    {
        "name": "stale-subpath",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "https://vault.example.invalid",
                "expirationSeconds": 1800,
                "readOnly": True,
                "usesSubPath": True,
            }
        ],
    },
]

APPROVED_EXTERNAL_AUDIENCES = {"https://vault.example.invalid"}
MAX_EXTERNAL_TTL_SECONDS = 3600
MIN_POLICY_TTL_SECONDS = 600


def lab_check(pod):
    if not pod["needs_k8s_api"] and pod["automount_api_token"]:
        return "BLOCK_UNUSED_API_TOKEN"
    for source in pod["projections"]:
        if source["audience"] not in APPROVED_EXTERNAL_AUDIENCES:
            return "BLOCK_AUDIENCE"
        if not (MIN_POLICY_TTL_SECONDS <= source["expirationSeconds"]
                <= MAX_EXTERNAL_TTL_SECONDS):
            return "BLOCK_TTL"
        if not source["readOnly"]:
            return "BLOCK_WRITABLE_MOUNT"
        if source["usesSubPath"]:
            return "BLOCK_SUBPATH_STALE_ROTATION"
    return "PASS_CONFIG_FIXTURE_ONLY"


outcomes = {pod["name"]: lab_check(pod) for pod in pods}
print(outcomes)
assert outcomes == {
    "static-frontend": "PASS_CONFIG_FIXTURE_ONLY",
    "external-vault-client": "PASS_CONFIG_FIXTURE_ONLY",
    "wrong-audience": "BLOCK_AUDIENCE",
    "long-lived": "BLOCK_TTL",
    "stale-subpath": "BLOCK_SUBPATH_STALE_ROTATION",
}
~~~

### 32.3. Mẫu policy chỉ là một mặt của vấn đề

Fixture không có ServiceAccount issuer, signing key trust, Pod UID binding, RBAC, backend role, app reload hay Kubernetes Server validation. `readOnly=True` là một field giả, không được client tự khai trong production.

### 32.4. Cải tiến để dùng trong doanh nghiệp

- Policy engine đọc **effective PodSpec**, không tin JSON do requester tự cung cấp.
- Phân biệt token Kubernetes API audience với external audience.
- Cho ngoại lệ có owner, lý do, hạn hết hiệu lực và evidence.
- Test workload cần custom TTL/TokenReview performance trước khi áp rule.
- Kết hợp RBAC, Pod Security Admission, image signature/SBOM/CVE, secret scanning, NetworkPolicy và runtime observability.
- Tài liệu hóa token support và default values theo version/kubelet/API server.

### 32.5. Câu hỏi

1. Nếu ServiceAccount automount false nhưng Pod set true thì effective config nào thắng?
2. Nếu Pod template không có token mount nhưng admission inject một mount, source Git có đủ làm evidence không?
3. Vì sao một audience allowlist chỉ bảo vệ khi backend thật cũng verify audience?
4. Nếu TokenReview outage, có nên để script “force PASS” cho mọi token?

## 33. Quy trình thiết kế end-to-end cho workload identity

### 33.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
  NEED["Ứng dụng cần gọi API nào?"] --> K8S{"Có cần Kubernetes API?"}
  K8S -->|"Không"| NO["Disable default automount"]
  K8S -->|"Có"| ROLE["Dedicated ServiceAccount + least-privilege RBAC"]
  NO --> EXT{"Có cần external identity exchange?"}
  ROLE --> EXT
  EXT -->|"Không"| DEP["Deploy với minimum credentials"]
  EXT -->|"Có"| AUD["External audience được provider phê duyệt"]
  AUD --> PROJ["Explicit projected token, bounded TTL, scoped mount"]
  PROJ --> VERIFY["Verifier: trusted issuer + signature/TokenReview + aud/sub/time"]
  VERIFY --> AUTH["Backend authorization + short-lived scoped credential"]
  AUTH --> RELOAD["App refresh token/credential, redacted telemetry"]
  RELOAD --> DEP
  DEP --> MON["Watch rotation failures, 401/403, policy drift, exfil signs"]
~~~

### 33.2. Mẫu yêu cầu danh tính

~~~text
Service / namespace / environment:
Workload owner:
ServiceAccount name and UID:
Trusted cluster/issuer:
Business operation requiring identity:
Relying party and expected audience:
Projected token requested TTL:
Pod/ServiceAccount automount decision:
Token file path and mounted containers:
Verifier mode: TokenReview / OIDC-JWKS:
Verifier service authorization and outage behavior:
Allowed subject/namespace/SA and backend role:
External credential TTL/revoke semantics:
Rotation/reload strategy and library:
Logs/redaction/egress policy:
Incident owner and expiry of exceptions:
~~~

Không điền raw JWT hay client private signing key vào biểu mẫu. Đây là tài liệu thiết kế, không phải secret container.

### 33.3. Thiết kế đúng khi app **không** cần token

`automountServiceAccountToken: false` và không mount explicit projection. Cần vẫn kiểm tra ServiceAccount/Pod admission defaults, controller sidecars và mọi credential khác (env, CSI). Không bật token chỉ vì muốn dùng hostname DNS Kubernetes; DNS không đòi một bearer token per Pod.

### 33.4. Thiết kế khi app cần Kubernetes API

Dùng projected API token được kubelet quản lý, RBAC với verbs/resources tối thiểu, client library reload, HTTPS/TLS tới API server và audit. Không dùng static bearer token không hết hạn trong ConfigMap để “đơn giản hóa”.

### 33.5. Thiết kế khi app cần external service

Relying party công bố audience/issuer trust; workload project token dành riêng cho audience đó; verifier dùng TokenReview hoặc trusted JWKS và mapping subject→role; client refresh file và credential exchange. Mỗi bước có metrics và tests fail closed.

### 33.6. Khi cần cả hai

Tách paths và audiences; không dùng token một bên để thay token bên kia. Tách SA/Pod theo quyền nếu code/trust domains thật sự khác. Một process có hai token vẫn là điểm chung rủi ro bị RCE, nên code hardening và egress rất quan trọng.

## 34. Monitoring: thời hạn, audience và lỗi xác thực

### 34.1. Các metrics cần có

| Signal | Cách diễn giải | Không được suy |
|---|---|---|
| Token refresh success/failure | Kubelet/client có nhận và dùng token mới? | Mọi service đã chấp nhận token |
| Remaining TTL buckets | Credential sắp hết hạn? | Raw JWT cần được log |
| 401 rate theo relying party | AuthN failure tăng | Mọi 401 đều do expired token |
| 403 rate | AuthZ denial tăng | Chữ ký hoặc issuer luôn sai |
| Audience mismatch count | Relying party nhận token sai đối tượng | Kết nối mạng tự bị chặn |
| Issuer/JWKS fetch failures | Trust-key refresh gặp lỗi | Nên disable signature verification |
| TokenReview latency/error rate | Online verification degraded | Tất cả tokens đều không hợp lệ |
| Pod/SA deletion vs active sessions | Revocation/replay risk | Offline verifier biết tình trạng Pod tức thời |
| Backend STS exchange failures | Federation role/TTL/key errors | Kubernetes RBAC đủ giải thích |
| Unexpected token access paths | Dấu hiệu credential exposure | Có thể công khai path/token ở logs |

### 34.2. Alert có hành động

- AuthN 401 tăng mạnh sau đúng chu kỳ token TTL.
- Tokens sắp hết hạn nhưng app chưa nhận refresh (từ metrics app được thiết kế, không bằng in token).
- TokenReview failure cùng API server availability degradation.
- JWKS key rotation khiến nhiều verifiers không còn trust key mới.
- Token dùng ở relying party với audience không mong đợi.
- SA bị gắn ClusterRoleBinding quyền cao ngoài change approval.
- Pod phát sinh mount default token dù workload policy không cần.
- Debug logging có dấu bearer credential hoặc token-like strings.
- Backend role mapping của một SA đột ngột mở rộng.

### 34.3. Thu thập evidence an toàn

~~~text
Incident/workload ID:
Cluster/namespace/SA name and UID:
Pod UID and image digest:
Expected issuer/audience (identifier được phê duyệt hiển thị):
Requested TTL and issued/observed expiry bucket:
Verifier mode and policy version:
Auth error class and request correlation ID:
TokenReview/JWKS availability:
External role and resource accessed:
Recent RBAC/Pod/issuer/key changes:
Security controls and containment status:
~~~

Không log `Authorization` header, raw JWT hoặc private keys. Nếu cần correlation nhiều requests, security team có thể sử dụng token fingerprint **được thiết kế chống liên kết ngoài ý muốn**, được phân quyền và không lưu toàn bộ credential.

### 34.4. Lỗi startup vs runtime

Một Pod có thể không start vì kubelet không mount được token, khác với process đã start nhưng auth thất bại sau một giờ. Giám sát node kubelet/TokenRequest separately from application/relying-party metrics. Không dùng một alert `Pod Unhealthy` chung để gán mọi lỗi là “token expired”.

## 35. Runbook khi token hết hạn, bị dùng sai audience hoặc bị lộ

### 35.1. Bước 1 — Xác định đúng failure mode

~~~mermaid
flowchart TD
  AL["Auth alert / token finding"] --> C{"Credential file có tồn tại?"}
  C -->|"Không"| M["PodSpec, kubelet projection, SA, node events"]
  C -->|"Có"| R{"Lỗi 401, 403 hay token leak?"}
  R -->|"401"| A["Verify aud/iss/exp/nbf/reload/key rotation"]
  R -->|"403"| B["RBAC/backend role and resource policy"]
  R -->|"Leak"| L["Incident response + privilege containment"]
  A --> V["Recheck TokenReview/JWKS trust"]
  B --> V
  M --> V
  L --> V
  V --> E["Evidence + remediation + regression tests"]
~~~

### 35.2. Bước 2 — Khoanh vùng đối tượng

Ghi namespace/ServiceAccount/UID, Pod UID, issuer, audience, TTL/exp (dạng metadata), verifier và backend roles, timestamps. Không dùng tên SA đơn lẻ nếu có nhiều clusters hoặc SA bị xóa rồi tạo lại với cùng name.

### 35.3. Bước 3 — Kiểm tra đường lộ

- Có raw token trong logs, traces, issue, Git, CI artifacts hoặc image layers không?
- Có Pod/sidecar/agent khác mount cùng token volume không?
- Có unapproved hostPath, privileged workload hoặc API server proxy route không?
- Có process/RCE có thể tiếp tục đọc token mới sau rotation không?
- Có token được gửi qua HTTP không xác minh TLS hoặc redirect sai domain không?

Nếu có khả năng lộ thật, phải coi token là credential bị compromise theo incident policy; không đợi token tự hết hạn như biện pháp duy nhất.

### 35.4. Bước 4 — Containment

Tùy mức độ ảnh hưởng:

1. Chặn nguồn phát tán hoặc sửa logging ngay.
2. Thu hẹp backend role hoặc tạm deny identity nếu có approval.
3. Cô lập/redeploy Pod bị nghi compromise để cắt khả năng lấy token mới; cân nhắc bảo toàn evidence.
4. Thu hồi/rotate credential đã được cấp qua token exchange, nếu cơ chế backend hỗ trợ.
5. Xử lý SA/RBAC/binding/ký token theo đúng quyền, không tự sửa signing key toàn cluster.
6. Kiểm tra active sessions, API audit và resource access trong exposure window.

### 35.5. Bước 5 — Khắc phục gốc

- Sửa client token reload nếu 401 do token T1 cache sau rotation.
- Sửa audience mismatch ở **token projection hoặc verifier**, không disable check.
- Sửa issuer/JWKS cache/trust config nếu key rotation gây lỗi.
- Thu gọn RBAC và backend role nếu privilege scope quá lớn.
- Tách shared SA khi nhiều apps có trust/permission khác nhau.
- Loại raw token khỏi logs/build artifacts/images; chạy secret scanning và rebuild nếu cần.
- Vá ứng dụng/sidecar có RCE hoặc leak path.

### 35.6. Bước 6 — Xác minh sau remediation

| Điều cần chứng minh | Evidence phù hợp |
|---|---|
| Workload có đúng SA | Effective PodSpec và SA object |
| Projection đúng audience/TTL | PodSpec và, nếu được duyệt, token metadata đã redacted |
| App đã đọc token mới | Integration test của client, token age metrics và auth success |
| External verifier không nhận sai audience | Negative test trong môi trường lab |
| RBAC không vượt quyền | Authorization check trong namespace test |
| Backend role tối thiểu | IAM/Vault policy diff và audit |
| Token cũ bị ngăn dùng lại theo yêu cầu | TokenReview/revocation policy test hoặc chờ hết `exp` được ghi nhận |
| Không còn leak | CI/logging regression tests và secret scan |
| Không còn restart storm | Readiness/liveness/restart/error-rate metrics |

### 35.7. Điều không thể khẳng định

Không thể nói “đã restart Pod nên token cũ lập tức không dùng được ở mọi external verifier”. Khả năng từ chối token cũ phụ thuộc object binding, TokenReview/offline verification, cache, issuer key policy và thời gian `exp`.

## 36. Các ngộ nhận phải loại bỏ

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Pod nào cũng cần Kubernetes API token.” | Nhiều app có thể tắt auto-mount khi không cần. |
| “ServiceAccount là người dùng đăng nhập.” | SA đại diện workload; human auth là hệ khác. |
| “Có JWT hợp lệ tức được truy cập mọi API.” | AuthN khác RBAC/backend authorization. |
| “Audience là quyền đọc Secret.” | `aud` chỉ xác định intended relying party; quyền do policy khác quyết. |
| “Audience chỉ là metadata, backend có thể bỏ qua.” | Bỏ kiểm tra tạo nguy cơ token dùng sai mục đích. |
| “Có `aud` thì container bị chặn network ngoài audience.” | Token audience không phải egress firewall. |
| “Tên audience là URL nên JWT tự gửi request đến URL đó.” | Audience là định danh dành cho verifier, không phải hành động network. |
| “Issuer đúng là đủ để tin token.” | Cần signature, expected audience, time, subject và authorization. |
| “Decode Base64URL là xác minh JWT.” | Decode không verify chữ ký. |
| “Bất kỳ JWKS URL trong JWT đều đáng tin.” | JWKS/issuer phải được cấu hình độc lập. |
| “Token hết hạn sau đúng `expirationSeconds` luôn luôn.” | API server có TTL policy; kiểm `exp` thực tế. |
| “Nếu `exp` còn 10 phút, quyền của SA không thể đổi.” | RBAC/backend policy có thể thay trước expiry. |
| “Token TTL 10 phút thì attacker không thể làm gì.” | Bearer token có thể bị dùng trong 10 phút đó và attacker có thể đọc token mới. |
| “Token projected không có khả năng lộ.” | App/sidecar/RCE/logs/host access có thể lấy bearer credential. |
| “Kubelet rotation tự sửa mọi HTTP clients.” | App/library phải reload file/token. |
| “Có `..data` symlink là attack.” | Native projected volume thường dùng symlink hợp lệ. |
| “Đọc token vào ENV một lần vẫn cập nhật sau rotation.” | ENV/cache không tự thay khi file mới được mount. |
| “Dùng `subPath` vẫn luôn nhận token mới.” | Thường làm mất update behavior của whole projected volume. |
| “Không cần đọc lại token vì Pod Ready.” | Probe có thể pass dù auth token đã hết hạn. |
| “401 và 403 có cùng nguyên nhân.” | 401 thường authN; 403 thường authZ, cần kiểm evidence. |
| “TokenReview trả authenticated=true thì cấp mọi secret.” | Relying party còn phải kiểm aud, sub và backend roles. |
| “TokenReview backend outage thì allow để không gián đoạn.” | Fail-open có thể tạo auth bypass. |
| “Offline OIDC verifier biết ngay Pod bị xóa.” | Offline thường không có live object-state revocation. |
| “Restart Pod luôn thu hồi mọi token cũ.” | Đặc biệt verifier offline có thể tiếp tục nhận JWT còn hạn. |
| “Cloud credential tự hết hạn khi projected JWT hết hạn.” | Credential sau exchange có TTL/revocation riêng. |
| “RBAC không cho get Secrets thì Vault cũng không cho.” | Kubernetes RBAC và external IAM policy độc lập. |
| “Một SA dùng chung cho 50 apps không sao.” | Compromise một app có thể mở quyền chung. |
| “`readOnly: true` bảo đảm token không bị đánh cắp.” | Container vẫn đọc và có thể exfiltrate. |
| “Token ký hợp lệ nghĩa image của Pod an toàn.” | Cần image scan/signature/Pod security riêng. |
| “Không còn raw token trong Pod là mọi bản sao đã biến mất.” | Logs, cache, downstream STS credentials và backups có vòng đời riêng. |

## 37. Bộ tình huống xác minh thực tế

### Tình huống 1 — API chỉ xác minh issuer

Một backend kiểm tra chữ ký và `iss` của Kubernetes nhưng không xét `aud`. Token dành cho kube-apiserver được gửi tới backend và được chấp nhận.

**Quyết định:** **BLOCK cấu hình verifier**. Thêm expected audience và mapping subject/backend role, test negative bằng token audience khác. Đây là confused-deputy risk, không sửa bằng tăng TTL.

### Tình huống 2 — Pod không cần Kubernetes API nhưng có default token

Một web frontend tĩnh đang được auto-mount default SA token.

**Quyết định:** tắt `automountServiceAccountToken` theo Pod/SA, kiểm tra effective mounts. Không cần cấp RBAC chỉ vì ứng dụng chạy trên Kubernetes.

### Tình huống 3 — External token đúng audience nhưng SA không được phép

JWT dành cho Vault-like service, issuer và signature hợp lệ, nhưng `sub` là SA của namespace khác.

**Quyết định:** backend phải deny nếu subject không nằm trong allowlist/role mapping. Audience không tự quyết định authorization.

### Tình huống 4 — `kubectl create token` thành công, Pod vẫn lỗi

Operator tạo token thủ công và thấy CLI chạy thành công nhưng ứng dụng báo 401.

**Quyết định:** TokenRequest CLI không chứng minh projected volume đang mount đúng, app reload, backend issuer/audience config hoặc Pod-bound state. Kiểm tra từng lớp, không copy token CLI vào app ENV.

### Tình huống 5 — Dùng token API cho cloud STS

App gửi default Kubernetes API token tới provider yêu cầu audience riêng.

**Quyết định:** STS nên từ chối audience mismatch. Project riêng token audience provider yêu cầu và giữ default API token chỉ khi app cần.

### Tình huống 6 — Token đúng nhưng kube-apiserver trả 403

SA có token hợp lệ, gọi `get secrets` nhận Forbidden.

**Quyết định:** đây thường là RBAC denial. Không cấp `cluster-admin`; xem nhu cầu thực và chỉ grant verbs/resources tối thiểu, hoặc không grant.

### Tình huống 7 — Token hết hạn, app vẫn khỏe

Pod Ready nhưng external API trả 401 sau khoảng một giờ, restart tạm giúp.

**Quyết định:** kiểm tra app có cache token T1 suốt đời process không, thêm token-aware reload và regression test. Liveness không phải auth refresh manager.

### Tình huống 8 — Secret-like token file có symlink

Scanner phát hiện `..data` trong Kubernetes projected token volume.

**Quyết định:** xác minh nguồn kubelet projection; symlink có thể là cơ chế rotation hợp lệ. Không xóa file; bảo vệ riêng uploads directory không tin cậy.

### Tình huống 9 — Token file mount bằng `subPath`

Ứng dụng mount chỉ token file qua `subPath` và không bao giờ nhận nội dung mới.

**Quyết định:** dùng whole projected volume và app reload, hoặc thiết kế rollout/rotation khác đã được xác minh. Không tăng TTL lên 1 năm để che lỗi.

### Tình huống 10 — TokenReview outage

Backend không gọi được Kubernetes API để TokenReview, developer đề xuất coi mọi bearer token hợp lệ.

**Quyết định:** không fail-open không kiểm soát. Có degraded-mode policy/rate limit/short cache được duyệt nếu yêu cầu availability, nhưng phải định nghĩa rủi ro, TTL và audit; mặc định deny khi không có kết quả đáng tin.

### Tình huống 11 — Signing key rotation

Cluster phát hành JWT với key mới, một verifier dùng JWKS cache quá cũ và từ chối mọi token mới.

**Quyết định:** sửa trusted JWKS/key rollover và cache policy; không bỏ signature verification hoặc chấp nhận `alg=none`.

### Tình huống 12 — Nhiều cluster có cùng tên ServiceAccount

Backend chỉ kiểm tra `sub=system:serviceaccount:prod:api` và cho quyền admin, dù token tới từ issuer không được duyệt.

**Quyết định:** bind role với trusted issuer/cluster và audience. Subject name một mình không tạo định danh duy nhất toàn doanh nghiệp.

### Tình huống 13 — Pod bị xóa nhưng token cũ còn `exp`

Offline verifier vẫn chấp nhận token đã từng gắn với Pod cũ.

**Quyết định:** hiểu giới hạn offline revocation; sử dụng TokenReview hoặc bounded TTL/revocation policy theo mức bảo đảm cần. Không hứa xóa Pod thu hồi ngay ở mọi nơi.

### Tình huống 14 — Namespace attacker có SA cùng tên

Backend trust policy chỉ kiểm SA name `vault-client`, không kiểm namespace.

**Quyết định:** ràng buộc namespace+SA+issuer/audience và authorization của tài nguyên backend; không cho namespace bất kỳ tự nhận role.

### Tình huống 15 — Container sidecar có token không cần

Logging sidecar đọc được cùng projected token của app chính.

**Quyết định:** giới hạn `volumeMounts` theo container, review shared volumes, process isolation và SA identity; tách Pods nếu trust boundary khác nhau.

### Tình huống 16 — Token bị đưa vào Docker `ARG`

CI lấy bearer JWT từ Pod, truyền vào Docker build arg rồi xóa ở bước sau.

**Quyết định:** coi như credential exposure; điều tra build logs/layers/caches, sửa pipeline/BuildKit secrets, rotate/revoke theo policy. Không chỉ xóa file trong final image.

### Tình huống 17 — External STS credential có TTL 12 giờ

JWT dùng đổi credential hết hạn sau 15 phút nhưng STS session vẫn còn 12 giờ.

**Quyết định:** giảm/kiểm tra TTL backend credential, revoke sessions nếu incident, không nhầm TTL nguồn và TTL kết quả exchange.

### Tình huống 18 — Cluster API audience không giống ví dụ trên Internet

Ứng dụng hard-code `aud=kubernetes.default.svc` và API từ chối.

**Quyết định:** dùng cấu hình/trust policy của cluster; không giả định mọi kube-apiserver có cùng audience. Kiểm tra TokenRequest/supported audience.

### Tình huống 19 — Clock skew

Token có `nbf` trong tương lai so với đồng hồ verifier, liên tục bị `not yet valid`.

**Quyết định:** đồng bộ clock, kiểm tra UTC epoch/skew allowance hợp lý; không vô hiệu hóa toàn bộ expiry checks.

### Tình huống 20 — Shared ServiceAccount có ClusterRoleBinding cao

Một helper Pod không tin cậy và một controller dùng chung SA có quyền tạo Pods/Secrets trên nhiều namespaces.

**Quyết định:** tách identities và giảm RBAC ngay theo change process; điều tra access nếu helper bị compromise. Audience không khắc phục quyền RBAC quá rộng.

### Tình huống 21 — App tự đọc JWT, parse JSON và cho quyền

Code tự Base64URL-decode `sub` và `aud` rồi cho phép đọc tài liệu mà không kiểm signature.

**Quyết định:** đây là authentication bypass. Dùng JWT verifier đáng tin/TokenReview với issuer/key/algorithm/audience/time checks, sau đó backend authorization.

### Tình huống 22 — Pod health pass, TokenReview fail

HTTP `/livez` trả 200 nhưng relying party không nhận được auth do TokenReview unavailable.

**Quyết định:** đây là dependency availability, không chứng minh process deadlock. Dùng readiness/circuit breaker/backoff theo SLO, không restart mọi Pod bằng liveness.

### Tình huống 23 — Thay ServiceAccount nhưng Pod chưa rollout

GitOps cập nhật Pod template nhưng một số Pods cũ vẫn dùng SA hoặc projected volume trước đó.

**Quyết định:** xác minh PodSpec, Pod UID, rollout/reconciliation và actual identity trên Pods mới/cũ. Không cho rằng Git commit đã cập nhật mọi running workloads.

### Tình huống 24 — Issuer phục vụ JWKS qua URL không đáng tin

Backend đọc `iss` từ JWT không verify rồi tự tải JWKS theo issuer URL đó.

**Quyết định:** nguy cơ attacker-controlled JWKS/SSRF; dùng trusted issuer allowlist và HTTPS/trust configuration độc lập. Không tự lấy mọi key theo input chưa được xác thực.

### Câu hỏi nhanh

1. `aud` có thay thế Kubernetes RBAC không? **Không.**
2. Decode JWT payload có xác minh signature không? **Không.**
3. `expirationSeconds` là TTL được yêu cầu hay luôn là TTL thực? **Được yêu cầu; kiểm `exp` thực.**
4. Kubelet refresh file có buộc app đổi header ngay không? **Không.**
5. `subPath` có phù hợp token cần auto-refresh không? **Thường không.**
6. `automountServiceAccountToken: false` có cấm explicit projection không? **Không tự cấm.**
7. Xóa Pod có bảo đảm verifier offline từ chối JWT ngay không? **Không.**
8. TokenReview có tự cấp mọi quyền backend không? **Không.**
9. Token dành cho provider A có nên gửi tới provider B không? **Không.**
10. STS credential có tự hết hạn cùng JWT nguồn không? **Không nhất thiết.**
11. TLS có thay issuer/audience checks không? **Không.**
12. Signature hợp lệ có chứng minh image không có CVE không? **Không.**

## 38. Checklist triển khai projected tokens, audience và TTL

### A. Kiểm kê danh tính

- [ ] Mỗi workload có owner, namespace, ServiceAccount name/UID và mục đích rõ.
- [ ] Không dùng chung ServiceAccount có quyền rộng giữa các workloads khác trust domain.
- [ ] Không dùng `default` ServiceAccount có đặc quyền ngoài ý muốn.
- [ ] Đã liệt kê tất cả Pod/Job/CronJob/controller và sidecars cần token.
- [ ] Có inventory legacy long-lived ServiceAccount token Secrets và kế hoạch migrate/revoke.
- [ ] Workload không cần API/federation đã vô hiệu auto-mount mặc định khi phù hợp.
- [ ] Không nhầm danh tính người dùng với workload identity.

### B. TokenRequest và projection

- [ ] Token được cấp qua TokenRequest/projected volume có TTL/binding phù hợp.
- [ ] Namespace/SA đã tồn tại và TokenRequest API hoạt động trong môi trường cần dùng.
- [ ] Projection sources khai báo `path`, `audience` và `expirationSeconds` có chủ đích.
- [ ] Token API và external token dùng **audience riêng** theo verifier policy.
- [ ] Requested TTL được xét với API server giới hạn và threat model.
- [ ] Không giả định issued TTL bằng requested TTL; app dùng expiry của credential thật.
- [ ] Token chỉ mount tới container cần dùng và ở đường dẫn không lộ public.
- [ ] Không dùng `subPath` làm mất auto-refresh khi ứng dụng cần rotated token.
- [ ] App/library có refresh/re-open logic, không chỉ cache token lúc startup.
- [ ] Kiểm tra file permissions cho UID/GID non-root mà không nâng đặc quyền.

### C. Xác minh issuer/audience/subject

- [ ] Verifier có trusted issuer/JWKS hoặc TokenReview endpoint được cấp phép.
- [ ] Issuer và expected audience được cấu hình **bên ngoài token**.
- [ ] Không lấy arbitrary `jku/x5u/alg` từ JWT làm trust authority.
- [ ] Signature/algorithm được verify với library/audited configuration.
- [ ] `exp`, `nbf`, `iat` và clock skew được kiểm tra.
- [ ] Expected subject/namespace/ServiceAccount được ràng buộc với issuer/cluster.
- [ ] Nếu yêu cầu Pod-bound revocation, đã xác định TokenReview vs offline limits.
- [ ] TokenReview response kiểm `authenticated`, audiences và user, không chỉ một boolean.
- [ ] Verifier outage xử lý theo fail-safe policy, không âm thầm fail-open.
- [ ] JWKS/key rollover và issuer changes có runbook và tests.

### D. Quyền truy cập

- [ ] Kubernetes RBAC có verbs/resources/resourceNames/namespace tối thiểu.
- [ ] Không cấp `cluster-admin` hoặc wildcard `get/list/watch secrets` để chữa 403.
- [ ] Backend federation role mapping xét issuer, aud, namespace, SA, resource scope.
- [ ] Cloud STS/secret-manager permissions được hạn và có TTL riêng.
- [ ] Multi-cluster identity không chỉ dựa trên tên SA trùng nhau.
- [ ] Sidecar/agent cần quyền khác đã được tách mount hoặc Pod/SA hợp lý.
- [ ] Network egress/TLS/redirect policies ngăn gửi token tới endpoint sai.

### E. Pod/runtime và supply chain

- [ ] Container non-root, least capabilities, `allowPrivilegeEscalation=false` khi phù hợp.
- [ ] Seccomp/LSM, read-only rootfs và resource budgets có hiệu lực.
- [ ] Không có unapproved privileged/hostPath/runtime-socket mounts.
- [ ] Không đặt raw JWT trong Dockerfile, build ARG/ENV, image layers hoặc source repository.
- [ ] Không ghi JWT vào logs, traces, crash dumps, process arguments hoặc metrics labels.
- [ ] Artifact image có SBOM/CVE/secret scan, signatures/provenance và immutable digest.
- [ ] Effective PodSpec được kiểm tra sau admission/mutation, không chỉ Git YAML.
- [ ] Mọi container với volumeMount token đã được inventory/authorization review.

### F. Rotation, availability và sự cố

- [ ] Có tests token T1→T2 trong khi process không restart.
- [ ] Có tests 401 expired/reload/retry có hạn và 403 authorization denial.
- [ ] Có tests wrong audience/wrong issuer/wrong SA/TokenReview outage.
- [ ] App không liveness-restart vô hạn khi external credential backend lỗi.
- [ ] Có monitoring token expiry buckets, 401/403, TokenReview/JWKS errors.
- [ ] Có kế hoạch secret/provider credential revoke khi token nguồn bị lộ.
- [ ] Hiểu giới hạn offline verifier sau Pod deletion.
- [ ] Có runbook bearer-token exfiltration, key rotation và RBAC privilege drift.
- [ ] Logs/evidence đã redacted, có retention và least-privilege access.
- [ ] Exceptions có owner, phạm vi, ngày hết hạn và kiểm tra lại.

### G. Kiểm chứng sau rollout

- [ ] Pod sử dụng đúng `serviceAccountName`, namespace và spec mới.
- [ ] Token mount ở đúng container/path, không bị lộ ở containers không cần.
- [ ] Verifier nhận token của **đúng** audience, từ chối token khác audience.
- [ ] Backend policy chỉ cấp resource được phép.
- [ ] Client thực sự nhận token mới sau rotation, kể cả khi giữ kết nối lâu.
- [ ] Logs/metrics không chứa JWT thật.
- [ ] Không còn 401 hàng loạt quanh thời điểm TTL expire.
- [ ] Image digest và Pod security controls khớp release đã được duyệt.

## 39. Rubric đánh giá và báo cáo thực hành

### 39.1. Tiêu chí

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| SA identity | Phân biệt ServiceAccount, Pod binding, issuer và subject | Gọi token là quyền admin tự động |
| TokenRequest | Biết requested TTL, actual `exp` và volume projection | Xem mọi tokens đều legacy/không hết hạn |
| Audience | Phân biệt Kubernetes API và external relying party, negative test | Bỏ kiểm `aud` hoặc dùng token bất kỳ |
| Trust verifier | Kiểm issuer/JWKS/TokenReview, signature, time, subject | Decode Base64URL rồi cho quyền |
| TTL | Hiểu expiry vs revoke và backend STS credential TTL riêng | Tin JWT exp tự thu hồi mọi downstream access |
| Rotation | App re-open/reload token, không giữ FD/ENV cũ | Chỉ restart Pod định kỳ để làm refresh |
| Secret projection | Hiểu `..data` hợp lệ, `subPath` update caveat | Xóa symlink kubelet hoặc dùng subPath mặc định |
| RBAC | Quyền tối thiểu theo SA/namespace/resource/verb | Cấp cluster-admin để chữa 403 |
| Federation | Ràng buộc issuer/audience/sub→backend role | Tin chỉ subject hoặc URL token |
| Pod hardening | Non-root, scoped mounts, least capabilities, TLS/egress | Mount token mọi containers hoặc privileged |
| Lab A/B | Claims test giả và decode không nhận là verification | Báo JWT giả đã authenticated |
| Lab C/D | Mô phỏng rotation và kiểm tra Pod metadata-only | Dump raw JWT/Secret contents |
| Lab E/F | TokenRequest tùy chọn an toàn, TokenReview fixture | In credential thật hoặc fail-open |
| Lab G/H/I | Phân biệt hai hệ auth, incident và policy | Đóng sự cố chỉ vì token hết hạn |
| Evidence | PASS/FAIL/NOT_EXECUTED, version, scope và source rõ | Tự báo đã test production khi chỉ dùng fixture |

### 39.2. Mẫu bài nộp

~~~text
Lesson: workload-identities-004
Module: DEVSECOPS_CONTAINER_SECURITY
Lab environment: local Python / authorized Kubernetes test namespace
No production bearer token disclosed: YES / NO (nếu NO, escalate)

Workload identity:
  cluster and trusted issuer identifier:
  namespace / ServiceAccount / Pod UID:
  audience Kubernetes API (if needed):
  audience external relying party (if needed):
  requested TTL, observed time claims:
  TokenRequest/Pod binding context:

Trust verification:
  TokenReview or OIDC/JWKS mode:
  issuer and expected algorithm policy:
  audience/subject policy:
  RBAC scope / external backend role:
  offline revocation limitations:

Token lifecycle:
  volume mount path (metadata only):
  automount setting:
  subPath usage:
  client refresh/reopen behavior:
  401/403 recovery behavior:

Labs:
  A claims/expiry fixture: PASS / FAIL / NOT_EXECUTED
  B forged/decode-only illustration: PASS / FAIL / NOT_EXECUTED
  C symlink/FD rotation mock: PASS / FAIL / NOT_EXECUTED
  D Pod metadata read-only: PASS / FAIL / NOT_EXECUTED
  E optional authorized TokenRequest: PASS / FAIL / NOT_EXECUTED
  F TokenReview response fixture: PASS / FAIL / NOT_EXECUTED
  G RBAC/federation policy comparison: PASS / FAIL / NOT_EXECUTED
  H incident tabletop: PASS / FAIL / NOT_EXECUTED
  I policy fixture: PASS / FAIL / NOT_EXECUTED

Risks and remediation:
  findings:
  accepted exceptions and expiry:
  owner:
  verification evidence without token contents:
  remaining unknowns:
~~~

### 39.3. Không cần quyền production

Đạt bài không yêu cầu phải gọi TokenRequest với token thật ở production. Với lab không có Kubernetes, có thể làm A/B/C/F/G/H/I và phân tích YAML mẫu cho D/E, ghi rõ `NOT_EXECUTED`. Không cố chạy `kubectl exec` trên Pod của người khác hoặc yêu cầu `cluster-admin`.

### 39.4. Dọn dẹp lab

Các fixtures A/B/F/G/I chỉ dùng Python dictionaries; Lab C dùng `TemporaryDirectory` và tự dọn khi context kết thúc. Nếu dùng Lab E, chỉ xóa **đúng file `mktemp` của chính mình** sau khi kiểm tra đường dẫn, không dùng lệnh recursive delete. Không đưa token vào shell history/CI trace và không coi `rm` là secure erasure.

## 40. Tài liệu tham khảo

Kubernetes ServiceAccount/TokenRequest/audience/rotation phụ thuộc phiên bản và cấu hình issuer/API server. Trước khi áp production, đối chiếu tài liệu chính thức **đúng version** đang chạy và trust policy của provider:

1. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — identity và use cases.
2. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — automount, serviceAccountName và TokenRequest.
3. [Kubernetes — Service Accounts Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) — quản trị token/controller/binding và migration.
4. [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — ServiceAccount token issuer/audience và authN.
5. [Kubernetes — TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/) — audience, expiration, bound objects.
6. [Kubernetes — TokenReview API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-review-v1/) — online verification và status.
7. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, RoleBinding, ClusterRole.
8. [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — serviceAccountToken projection, file paths, source configuration.
9. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — secret delivery/rotation, env vs volume, security.
10. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `subPath` và update caveats.
11. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, `fsGroup`, capabilities.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/Baseline/Privileged.
13. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — giới hạn egress/network trust.
14. [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — credential handling và RBAC.
15. [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) — `iss`, `aud`, `exp` và NumericDate.
16. [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517) — JWKS public keys.
17. [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — chống algorithm confusion, trust misconfiguration.
18. [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html) — issuer metadata và key discovery.
19. [SPIFFE](https://spiffe.io/docs/latest/spiffe-about/overview/) — workload identities trong hệ sinh thái service-to-service, khác Kubernetes JWT mặc định.
20. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — giảm đặc quyền runtime.
21. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời và phòng lộ credentials.
22. [Docker — Build Secrets](https://docs.docker.com/build/building/secrets/) — tránh đưa tokens vào image build context/layers.

## 41. Tổng kết: token phải đúng đối tượng, đúng thời điểm và đúng quyền

Projected ServiceAccount token giúp Kubernetes cấp **credential có thời hạn** cho workload thay vì buộc mọi ứng dụng giữ bí mật tĩnh dài hạn. Nhưng mô hình chỉ an toàn khi **cả nơi phát hành, workload sử dụng và bên nhận token** đều thực thi hợp đồng tin cậy rõ ràng.

Chín nguyên tắc cần ghi nhớ:

1. **ServiceAccount là danh tính, JWT là credential, RBAC/backend policy là quyền.** Xác thực token không đồng nghĩa cho phép mọi thao tác.
2. **Đúng audience là bắt buộc.** Kubernetes API và mỗi external relying party có audience/trust policy riêng. Đừng dùng một bearer token cho mọi endpoint.
3. **Issuer, signature và subject phải được xác minh độc lập.** Base64URL decoding không phải authentication; verifier cần trusted JWKS/TokenReview, expected algorithm, `iss`, `aud`, `sub` và time claims.
4. **TTL được yêu cầu khác TTL thực.** `expirationSeconds` được API server áp chính sách; kiểm `exp` và clock, không giả định token tồn tại chính xác một giờ hoặc vô hạn.
5. **Kubelet refresh không đồng nghĩa app refresh.** Projected file có thể thay qua `..data` symlink; process giữ JWT/FD cũ vẫn có thể nhận 401 sau expiry. Reopen/reload phải được test.
6. **Hết hạn khác thu hồi.** Xóa Pod hoặc thu RBAC có thể làm token/permissions thay đổi theo API server, nhưng verifier offline và downstream STS credentials có thể tiếp tục hợp lệ theo TTL/caches riêng.
7. **Chỉ cấp token cần thiết.** `automountServiceAccountToken: false` cho workloads không cần API token, explicit projections cho external audiences, mount scopes tối thiểu và SA/RBAC per workload.
8. **Bảo vệ bearer credential như secret.** Không đưa JWT vào image/ENV/logs/tickets; dùng TLS, egress controls, non-root/least privileges, audit và incident response.
9. **Đóng quyết định bằng evidence.** Kiểm tra effective PodSpec, TokenRequest/TokenReview/JWKS policy, app reload, negative audience tests, 401/403 metrics và hậu kiểm credential exchange; không tuyên bố PASS nếu chỉ chạy fixture.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi vận hành quan trọng nhất không phải **“Pod có token hay chưa?”**, mà là **“Token do issuer nào cấp, được ràng buộc với workload nào, dành cho audience nào, còn hợp lệ bao lâu, ai đang xác minh/ủy quyền và điều gì xảy ra khi token bị lộ, hết hạn hoặc được kubelet thay mới?”**











