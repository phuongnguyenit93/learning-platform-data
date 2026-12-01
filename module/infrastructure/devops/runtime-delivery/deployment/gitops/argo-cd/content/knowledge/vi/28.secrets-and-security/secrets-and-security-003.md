# Đánh giá SOPS hoặc Vault qua cơ chế tích hợp phù hợp

SOPS và Vault giải quyết những phần khác nhau của bài toán bí mật. SOPS giúp mã hóa dữ liệu trong file để có thể lưu cùng lịch sử cấu hình. Vault cung cấp một dịch vụ quản lý bí mật, xác thực, policy và những cơ chế vòng đời phù hợp với từng secrets engine.

Trong hệ thống dùng Argo CD, quyết định quan trọng là **bí mật được giải mã hoặc lấy về ở đâu, bằng danh tính nào và plaintext đi qua những thành phần nào**. Chỉ nói “dùng SOPS” hoặc “dùng Vault” chưa trả lời được các câu hỏi đó.

Bài học đưa ra các kiến trúc tích hợp, tiêu chí đánh giá và một thử nghiệm nhỏ cho từng hướng. Các ví dụ chỉ dùng dữ liệu lab và địa chỉ minh họa; chúng không phải một bộ cài Vault, operator hoặc plugin hoàn chỉnh.

## 1. Đặt yêu cầu trước khi chọn công cụ

Bắt đầu bằng một ứng dụng cụ thể, chẳng hạn `catalog` cần credential cơ sở dữ liệu.

| Câu hỏi | Vì sao ảnh hưởng lựa chọn? |
|---|---|
| Bí mật tĩnh hay credential được cấp động? | Cách lưu, cấp lại và hết hạn khác nhau |
| Có cần đổi bí mật mà không đổi Git không? | Quyết định nơi lưu giá trị và cơ chế refresh |
| Ai được đọc plaintext? | Xác định danh tính và phạm vi tin cậy |
| Argo CD có được tiếp cận giá trị thật không? | Quyết định giải mã lúc render hay ở cluster đích |
| Ứng dụng đọc environment hay file? | Quyết định cách reload sau rotation |
| Bao lâu phải thu hồi được quyền? | Ảnh hưởng token, lease và lịch sử ciphertext |
| Có bao nhiêu cluster và đội dùng chung? | Ảnh hưởng cô lập quyền và vận hành |
| Backend mất kết nối thì workload phải hoạt động ra sao? | Quyết định cache, TTL và khả năng khởi động lại |
| Cần khôi phục trong thời gian nào? | Cần kế hoạch key, backup và bootstrap |

Đừng dùng một password tĩnh không bao giờ đổi để chứng minh một kiến trúc đáp ứng tốt credential động có TTL ngắn. Thử nghiệm phải đại diện cho nhu cầu thực.

## 2. Phân biệt bốn nơi dữ liệu có thể xuất hiện

~~~text
Git
  → bước render của Argo CD
  → Kubernetes API/etcd
  → process hoặc filesystem của ứng dụng
~~~

Một giải pháp có thể bảo vệ dữ liệu ở Git nhưng vẫn tạo plaintext ở ba nơi còn lại.

Ví dụ:

- SOPS bảo vệ giá trị trong file đã mã hóa.
- Plugin giải mã có thể tạo manifest chứa giá trị thật.
- Kubernetes Secret lưu dữ liệu để workload sử dụng.
- Ứng dụng cuối cùng phải đọc credential ở một dạng có thể dùng được.

Kubernetes Secret không tự tạo một biên bảo mật chỉ vì có chữ “Secret”. Dữ liệu base64 không phải mã hóa bí mật; quyền API, mã hóa at rest và quyền truy cập workload vẫn cần được kiểm soát. Xem [tài liệu Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Khi đánh giá, vẽ luồng dữ liệu và đánh dấu từng nơi có plaintext. Đó là cơ sở để quyết định quyền đọc, log, cache và backup cần được bảo vệ.

## 3. SOPS phù hợp với phần việc nào?

[SOPS](https://getsops.io/docs/) là công cụ xử lý file mã hóa với các định dạng như YAML/JSON và các nguồn khóa như age hoặc KMS.

Một luồng điển hình:

~~~mermaid
flowchart LR
    A[Người có quyền soạn bí mật] --> B[SOPS mã hóa]
    B --> C[Ciphertext trong Git]
    C --> D[Thành phần có quyền giải mã]
    E[age key hoặc danh tính KMS] --> D
    D --> F[Secret hoặc đầu vào ứng dụng]
~~~

SOPS thường phù hợp khi:

- Giá trị bí mật tương đối tĩnh.
- Nhóm muốn review cấu trúc và phiên bản cấu hình qua Git.
- Có cách phân phối quyền giải mã đáng tin cậy.
- Việc thay giá trị theo commit là một phần của quy trình mong muốn.
- Chi phí vận hành một secret service riêng chưa phù hợp nhu cầu.

Nhưng file đã mã hóa không tự được Kubernetes hiểu hoặc Argo CD giải mã. Phải có một cơ chế tích hợp thực hiện bước giải mã.

### 3.1. Ciphertext trong Git vẫn cần quản lý quyền

Quyền đọc repository và quyền giải mã là hai quyền khác nhau. Một người có ciphertext nhưng không có khóa có thể chưa đọc được giá trị, nhưng metadata vẫn có thể lộ tên ứng dụng, key hoặc cách tổ chức môi trường.

Ngược lại, người có ciphertext lịch sử và khóa giải mã cũ có thể vẫn đọc được dữ liệu cũ. Xóa một recipient khỏi file hiện tại không làm mọi bản sao lịch sử biến mất.

Đánh giá khả năng thu hồi quyền cần tính cả những bản sao đã được lấy ra trước đó, thay vì chỉ xem HEAD của repository.

### 3.2. age và KMS tạo mô hình vận hành khác nhau

Với age, phải bảo vệ private key và kế hoạch khôi phục nó. Với KMS, cần danh tính, policy và kết nối tới dịch vụ giải mã khi thành phần tích hợp cần dùng khóa.

Vì vậy “SOPS không cần Vault” không đồng nghĩa mọi cấu hình SOPS có thể hoạt động hoàn toàn offline. Nếu dùng KMS, backend KMS và danh tính vẫn là dependency của bước giải mã.

Không lưu private key cạnh ciphertext trong cùng một repository mà cùng nhóm người đều đọc được, rồi coi đó là phân tách quyền.

## 4. Vault phù hợp với phần việc nào?

Vault cung cấp một dịch vụ để lưu hoặc cấp bí mật theo secrets engine, đồng thời kiểm soát danh tính và quyền truy cập.

Các nhu cầu có thể dẫn tới Vault:

- Quản lý bí mật tập trung cho nhiều hệ thống.
- Phân quyền theo path, role và danh tính.
- Cấp credential động có thời hạn.
- Gia hạn hoặc cấp lại theo vòng đời.
- Cần dữ liệu audit cho hoạt động truy cập.
- Giá trị cần thay đổi độc lập với Git.

Không phải mọi bí mật trong Vault đều có cùng vòng đời. KV lưu giá trị khác với engine cấp credential động.

[Tài liệu lease của Vault](https://developer.hashicorp.com/vault/docs/concepts/lease) phân biệt lease của dynamic secret với KV. Không thể đặt một password vào KV rồi mặc định nó đã được cấp động, tự gia hạn và tự thu hồi ở cơ sở dữ liệu.

### 4.1. Vault không tự phân phối secret vào workload

Vẫn cần một đường tích hợp:

~~~text
Vault → plugin render
Vault → operator tạo Kubernetes Secret
Vault → agent/CSI đưa dữ liệu vào workload
Vault → ứng dụng gọi API trực tiếp
~~~

Mỗi đường có danh tính, cache và cơ chế cập nhật riêng. Một Vault server khỏe không chứng minh một Pod đã nhận credential mới.

### 4.2. Vault là một dịch vụ cần được vận hành

Đánh giá gồm availability, storage, backup, TLS, audit, seal/unseal hoặc auto-unseal, auth method và kế hoạch khôi phục.

Một bản dev server trong lab không đủ làm bằng chứng đáp ứng yêu cầu production. Có thể dùng dịch vụ được quản lý hoặc vận hành riêng tùy điều kiện tổ chức; cần ghi rõ ai chịu trách nhiệm cho phần này.

## 5. Chọn cơ chế tích hợp trước khi so sánh ưu nhược điểm

| Cơ chế | Git chứa gì? | Nơi xử lý plaintext chính | Ai cần quyền đọc/giải mã backend? |
|---|---|---|---|
| SOPS qua bước render | Ciphertext và cấu hình giải mã | Môi trường render, rồi cluster đích | Plugin/thành phần render |
| Vault qua Argo CD Vault Plugin | Placeholder hoặc reference | Môi trường render, rồi cluster đích | Plugin |
| Vault qua operator tại cluster đích | CR tham chiếu secret | Operator, Kubernetes Secret, workload | Operator hoặc danh tính được ủy quyền |
| Vault Agent/CSI hoặc ứng dụng gọi API | Cấu hình/reference | Pod hoặc thành phần runtime | Workload/agent/driver phù hợp |

Đây là các kiến trúc, không phải một bảng xếp hạng tuyệt đối. SOPS cũng có thể được giải mã ngoài Argo CD nếu tổ chức có một controller hoặc quy trình đã được kiểm chứng cho mục đích đó.

[Tài liệu secret management của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/) khuyến nghị xử lý secret ở cluster đích thay vì chèn giá trị trong bước manifest generation. Một lý do là manifest sau generate có thể được cache trong Redis và đi qua repo-server.

Điều đó tạo một tiêu chí lựa chọn rõ ràng: nếu yêu cầu là giảm việc plaintext đi qua control plane phân phối, cần đánh giá operator/runtime integration trước khi chọn plugin render.

Tuy nhiên, “không chèn plaintext trong render” không tự chứng minh mọi thành phần Argo CD tuyệt đối không thể đọc Secret. Quyền Kubernetes rộng, cache tài nguyên và quyền quản trị cluster vẫn cần được xem xét riêng.

## 6. Hướng A: SOPS được giải mã trong bước render

Một cách tích hợp là dùng công cụ như KSOPS với Kustomize hoặc một Config Management Plugin phù hợp để giải mã.

[KSOPS](https://github.com/viaduct-ai/kustomize-sops) là một ví dụ tích hợp SOPS với Kustomize. Đây là thành phần bổ sung, không phải khả năng giải mã SOPS mặc định của mọi cài đặt Argo CD.

Luồng dữ liệu:

~~~text
Git ciphertext
  → repo-server/CMP nhận source
  → công cụ có quyền giải mã
  → stream manifest chứa secret
  → Argo CD so sánh và sync
  → Kubernetes Secret
~~~

### 6.1. Điều kiện cần kiểm tra

- Phiên bản Argo CD và kiểu plugin hỗ trợ.
- Phiên bản SOPS, Kustomize và plugin tương thích.
- Danh tính KMS hoặc private key chỉ được cấp đúng phạm vi.
- Cách plugin nhận file và render đủ toàn bộ ứng dụng.
- Nơi lưu plaintext tạm, log và output lỗi.
- Bảo vệ repo-server, Redis và đường truy cập nội bộ.
- Quyền của người có thể sửa source đưa vào plugin.

Một người sửa repository có thể ảnh hưởng đầu vào mà thành phần có quyền giải mã xử lý. Nếu plugin còn chạy script từ repository hoặc có credential rộng, ranh giới tin cậy lớn hơn quyền đọc một file ciphertext.

### 6.2. CMP sidecar không phải một CR tùy ý để apply

Argo CD hiện dùng cấu hình plugin bên trong sidecar theo cơ chế tương ứng. Manifest `ConfigManagementPlugin` trong tài liệu là cấu hình theo quy ước, không phải một CRD để tùy ý apply vào cluster.

[Tài liệu CMP](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/) mô tả entrypoint, file cấu hình, quyền container và việc tách thư mục tạm. Cần làm theo release đang dùng thay vì chép một ví dụ plugin cũ vào `argocd-cm`.

Không mở quyền thực thi plugin rộng cho mọi repository chỉ để một ứng dụng giải mã được. Dùng image công cụ đã pin, wrapper được quản lý và phạm vi nguồn rõ ràng.

### 6.3. Lỗi giải mã phải là lỗi render

Một tích hợp đúng không được biến lỗi KMS hoặc thiếu age key thành một tập manifest trống thành công.

Với các chuỗi pipeline, bảo đảm shell truyền lỗi, kiểm tra exit code và đầu ra cần thiết. Argo CD cảnh báo CMP tạo output rỗng có thể dẫn tới loại bỏ tài nguyên khi các điều kiện prune cho phép.

Không dùng `|| true` quanh lệnh giải mã hoặc in một Secret với giá trị trống để “cho sync tiếp tục”. Khi dữ liệu bí mật không lấy được, cần báo lỗi ở đúng lớp.

## 7. Thử SOPS bằng dữ liệu lab, không triển khai vào cluster

Mục tiêu thử nghiệm là chứng minh:

~~~text
ciphertext tạo được
+ danh tính có quyền giải mã đọc được
+ danh tính không có quyền bị từ chối
+ không cần in plaintext vào log
~~~

Ví dụ Bash trên máy lab có `age-keygen` và SOPS phù hợp với cú pháp đã chọn. Tài liệu [SOPS v3.11.0](https://github.com/getsops/sops/blob/v3.11.0/README.rst) mô tả mã hóa có chọn lọc với `encrypted-regex`.

### 7.1. Tạo dữ liệu và khóa riêng cho lab

~~~bash
umask 077
LAB_ROOT="$(mktemp -d)"
mkdir -p "$LAB_ROOT/keys" "$LAB_ROOT/secrets"

age-keygen -o "$LAB_ROOT/keys/age.txt"
AGE_RECIPIENT="$(age-keygen -y "$LAB_ROOT/keys/age.txt")"

cat > "$LAB_ROOT/input-secret.yaml" <<'YAML'
apiVersion: v1
kind: Secret
metadata:
  name: catalog-demo
  namespace: catalog-lab
type: Opaque
stringData:
  password: demo-only-not-a-real-password
YAML

sops encrypt \
  --age "$AGE_RECIPIENT" \
  --encrypted-regex '^(data|stringData)$' \
  "$LAB_ROOT/input-secret.yaml" \
  > "$LAB_ROOT/secrets/catalog-demo.enc.yaml"
~~~

Dữ liệu trên là giả. Thư mục lab vẫn có file đầu vào và private key; chỉ file đã mã hóa là ứng viên để lưu vào repository. Không đưa toàn bộ `LAB_ROOT` vào Git hoặc artifact CI.

Các field metadata nằm ngoài regex vẫn có thể đọc được. Đó là chủ ý của ví dụ, cần phù hợp với yêu cầu bảo vệ metadata của tổ chức.

### 7.2. Kiểm tra giải mã mà không in giá trị

~~~bash
export SOPS_AGE_KEY_FILE="$LAB_ROOT/keys/age.txt"

sops decrypt "$LAB_ROOT/secrets/catalog-demo.enc.yaml" > /dev/null
~~~

Exit code thành công là bằng chứng cho phép thử giải mã cụ thể này, chưa chứng minh tích hợp Argo CD đã đúng.

Thử negative test trong một môi trường riêng không có private key, KMS credential hoặc nguồn giải mã thay thế. Chỉ unset một biến chưa chắc đã loại bỏ key trong các vị trí mặc định khác.

### 7.3. Phân biệt các loại rotation

- Cập nhật recipients thay đổi ai có thể giải mã file theo cấu hình.
- Rotate data key thay đổi khóa mã hóa dữ liệu của file.
- Đổi password ở hệ thống đích là một hoạt động khác.

Một lần re-encrypt không tự đổi password trong database. Ngược lại, đổi password ở database nhưng không cập nhật ciphertext sẽ làm nguồn triển khai chứa giá trị cũ.

Các lệnh như `sops updatekeys` và `sops rotate` cần được dùng theo ý định cụ thể, với kiểm tra lịch sử và khả năng khôi phục. Không coi chúng là một nút “thu hồi mọi bản sao đã bị lộ”.

## 8. Hướng B: Vault qua Argo CD Vault Plugin

Argo CD Vault Plugin đọc placeholder/reference và thay bằng dữ liệu từ backend được cấu hình.

Luồng điển hình:

~~~text
Git chứa template
  → plugin xác thực Vault
  → đọc secret
  → thay placeholder
  → xuất manifest
  → Argo CD sync
~~~

Ví dụ template để đọc hiểu:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db
  namespace: catalog
  annotations:
    avp.kubernetes.io/path: kv/data/apps/catalog
type: Opaque
stringData:
  password: <password>
~~~

`<password>` là placeholder của cơ chế plugin trong ví dụ, không phải giá trị thật. Cần kiểm tra path, KV version và cấu hình plugin tương ứng. Đừng apply trực tiếp template chưa được xử lý rồi mong Kubernetes tự gọi Vault.

[Tài liệu How it Works](https://argocd-vault-plugin.readthedocs.io/en/stable/howitworks/) mô tả việc thay placeholder và xử lý lỗi. Việc thay biến có thể áp dụng cả ngoài Secret, nên cần kiểm soát đầu ra để tránh vô tình đưa dữ liệu nhạy cảm vào ConfigMap hoặc annotation.

### 8.1. Vault được dùng nhưng plaintext vẫn qua render

Dùng Vault làm backend không tự loại bỏ plaintext khỏi Redis, repo-server hoặc output của plugin. Đường dữ liệu này có điểm tin cậy gần với SOPS render-time, dù cách quản lý nguồn bí mật khác.

Nếu chọn cách này, cần chấp nhận và bảo vệ các thành phần đó trong thiết kế bảo mật, thay vì chỉ đánh giá Vault server.

### 8.2. Giá trị Vault đổi không nhất thiết làm Git đổi

Nếu template tham chiếu “giá trị hiện tại”, cùng một commit có thể render ra dữ liệu khác ở hai thời điểm.

Tài liệu [usage của plugin](https://argocd-vault-plugin.readthedocs.io/en/stable/usage/#refreshing-values-from-secrets-managers) mô tả hard refresh để lấy giá trị mới khi không có code change. Đừng suy rằng mọi vòng refresh, cache và backend event đều tự tạo một lần render mới giống nhau.

Cần quyết định rõ dùng version cố định hay giá trị mới nhất và cách rotation được đưa vào ứng dụng.

### 8.3. Cấp quyền theo path, không theo tên gọi chung

Một token có quyền đọc toàn bộ `kv/data/*` có thể khiến một thay đổi template truy cập nhiều dữ liệu hơn dự kiến.

Ràng buộc danh tính plugin theo ứng dụng hoặc phạm vi được quản lý, đồng thời kiểm soát người được sửa reference. Không dùng Vault root token làm credential render của Argo CD.

## 9. Hướng C: Vault qua operator tại cluster đích

Với cách này, Git chứa mô tả tham chiếu; Argo CD áp CR. Operator đọc Vault và tạo/cập nhật Kubernetes Secret.

~~~mermaid
flowchart LR
    A[Git chứa SecretStore và ExternalSecret] --> B[Argo CD áp CR]
    B --> C[Operator ở cluster đích]
    D[Vault] --> C
    C --> E[Kubernetes Secret]
    E --> F[Ứng dụng]
~~~

Có thể đánh giá External Secrets Operator hoặc Vault Secrets Operator theo yêu cầu.

- [External Secrets Operator với Vault](https://external-secrets.io/latest/provider/hashicorp-vault/) cung cấp một cách lấy dữ liệu từ Vault qua các CR của operator.
- [Vault Secrets Operator](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/vso) cung cấp các CR và cơ chế đồng bộ dành cho Vault.

Không giả định hai operator có cùng kiểu API, refresh, lease renewal hoặc điều khiển rollout. Chọn và kiểm chứng một cơ chế cụ thể.

### 9.1. Ưu điểm của việc tách khỏi render

Argo CD có thể áp cấu hình tham chiếu mà không cần được cấp credential để lấy giá trị từ Vault trong bước generate. Việc refresh secret có thể độc lập với một lần release ứng dụng.

Nhưng vẫn có thêm một controller và một đường xác thực cần vận hành. Kubernetes Secret đầu ra còn chịu quyền đọc API, backup, encryption at rest và quyền truy cập của workload.

### 9.2. Không để hai controller cùng ghi Secret

Nếu Argo CD đang quản lý một Secret trực tiếp, đừng cho operator khác cùng quản lý dữ liệu của chính Secret đó mà chưa chuyển ownership.

Một thiết kế rõ ràng:

~~~text
Argo CD quản lý CR tham chiếu.
Operator quản lý Secret đầu ra.
Ứng dụng chỉ tiêu thụ Secret.
~~~

Argo CD Synced cho ExternalSecret chưa chứng minh operator đã lấy được dữ liệu. Phải xem trạng thái CR, Secret đầu ra và kết quả dùng credential của ứng dụng.

## 10. Ví dụ External Secrets Operator đọc Vault KV v2

Ví dụ dùng `external-secrets.io/v1` như tài liệu hiện hành. Cluster có CRD cũ phải dùng đúng API được phục vụ hoặc nâng theo kế hoạch; không đổi version string chỉ để tránh lỗi.

Giả định đã có:

- Vault tại endpoint HTTPS và trust chain hợp lệ.
- KV v2 mount tên `kv`.
- Dữ liệu lab ở path `apps/catalog`, có property `password`.
- Vault Kubernetes auth được cấu hình cho cluster.
- Role `catalog-reader` gắn đúng ServiceAccount, namespace và audience.
- ESO có quyền dùng cơ chế xác thực đã chọn.
- Namespace `catalog` đã tồn tại.

### 10.1. Danh tính dành riêng cho đọc secret

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-secrets
  namespace: catalog
~~~

Danh tính này không tự có quyền đọc Vault chỉ vì tồn tại trong Kubernetes. Vault role, policy và cấu hình auth phải cùng khớp.

Một policy Vault KV v2 minh họa:

~~~hcl
path "kv/data/apps/catalog" {
  capabilities = ["read"]
}
~~~

Đây là một policy đọc path cụ thể, chưa bao gồm việc tạo auth role hoặc vận hành Vault. API path KV v2 có đoạn `data`; tham số path của provider không nhất thiết viết theo cùng cách.

### 10.2. SecretStore

~~~yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: catalog-vault
  namespace: catalog
spec:
  provider:
    vault:
      server: https://vault.example.com
      path: kv
      version: v2
      auth:
        kubernetes:
          mountPath: kubernetes
          role: catalog-reader
          serviceAccountRef:
            name: catalog-secrets
            audiences:
              - vault
~~~

Endpoint là placeholder. Audience cần khớp Vault role và khả năng của phiên bản. [Tài liệu Kubernetes auth của Vault](https://developer.hashicorp.com/vault/docs/auth/kubernetes) mô tả việc ràng buộc ServiceAccount, namespace và các thành phần xác thực.

Không tạo một ClusterRole rất rộng cho mọi workload chỉ để xử lý một lỗi auth. Trước tiên xác định danh tính nào cấp token, danh tính nào thực hiện TokenReview và quyền nào thực sự thiếu.

### 10.3. ExternalSecret

~~~yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: catalog-db
  namespace: catalog
spec:
  refreshPolicy: Periodic
  refreshInterval: 5m
  secretStoreRef:
    name: catalog-vault
    kind: SecretStore
  target:
    name: catalog-db
    creationPolicy: Owner
  data:
    - secretKey: password
      remoteRef:
        key: apps/catalog
        property: password
~~~

Ở đây `path: kv` chọn mount; `remoteRef.key` là key bên trong mount theo provider. Không tự thêm `kv/data` vào mọi trường path mà chưa đọc cách provider xử lý.

`refreshInterval: 5m` là thông số minh họa cho KV tĩnh. Nó không phải cấu hình lease renewal đầy đủ cho mọi dynamic secrets engine.

Theo [API ExternalSecret](https://external-secrets.io/latest/api/externalsecret/), refresh policy và target policy có ý nghĩa riêng. Với `creationPolicy: Owner`, cần hiểu quan hệ sở hữu của Secret đầu ra và tác động khi ExternalSecret bị xóa/prune.

### 10.4. Xác minh mà không in password

~~~bash
kubectl -n catalog get secretstore catalog-vault

kubectl -n catalog get externalsecret catalog-db

kubectl -n catalog wait \
  --for=condition=Ready \
  externalsecret/catalog-db \
  --timeout=120s

kubectl -n catalog get secret catalog-db \
  -o go-template='{{if index .data "password"}}password key present{{else}}password key missing or empty{{end}}{{"\n"}}'
~~~

Ready của operator cần được kết hợp với việc ứng dụng xác thực thành công bằng credential mới. Không xuất toàn bộ Secret hoặc password vào log để chứng minh “đã đồng bộ”.

## 11. Hướng D: Vault Agent, CSI hoặc ứng dụng đọc trực tiếp

Nếu yêu cầu là tránh tạo Kubernetes Secret chứa dữ liệu, có thể đánh giá đường runtime phù hợp thay vì đồng bộ vào Secret.

[Vault Agent Injector](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector) có thể bổ sung agent vào Pod và render dữ liệu vào shared memory volume để container dùng file.

Điều cần kiểm tra:

- Ứng dụng có đọc được file và reload khi file đổi không?
- Agent có thể xác thực và gia hạn/cấp lại credential không?
- Pod mới có phụ thuộc Vault đang sẵn sàng không?
- Startup, readiness và lỗi token được biểu diễn thế nào?
- File có bị copy vào log, image hoặc disk khác không?
- Cơ chế CSI đang chọn có tùy chọn đồng bộ thêm sang Kubernetes Secret không?

Không mặc định “dùng CSI” là luôn không có Kubernetes Secret; cấu hình và driver quyết định hành vi.

Ứng dụng gọi Vault trực tiếp có thể chủ động quản lý lifecycle nhưng thêm trách nhiệm trong mã ứng dụng. Cần xem đội phát triển có khả năng thực hiện và kiểm thử phần đó hay không.

## 12. Danh tính, policy và đa đội

Các kiến trúc đều cần trả lời cùng một câu hỏi: một thay đổi Git của đội A có thể khiến thành phần tích hợp lấy bí mật của đội B hay không?

Với SOPS:

- Key hoặc KMS policy có tách môi trường/đội không?
- Người có quyền chạy plugin có thể đưa thêm ciphertext khác vào không?
- Credential giải mã có quá rộng so với nguồn được phép render không?

Với Vault:

- Role có ràng buộc ServiceAccount và namespace cụ thể không?
- Policy có giới hạn path và capability phù hợp không?
- Người được sửa SecretStore/reference có thể chọn một danh tính rộng hơn không?
- Namespace Kubernetes và Vault namespace có đang bị hiểu lẫn không?

Với operator, một namespaced SecretStore không tự bảo đảm remote path đã được cô lập nếu danh tính backend vẫn có quyền đọc rất rộng. [Hướng dẫn bảo mật ESO](https://external-secrets.io/latest/guides/security-best-practices/) là nguồn để đối chiếu quyền của tenant và controller.

Ngoài quyền đọc Secret, xem cả quyền tạo workload trong namespace: một người có thể tạo Pod dùng danh tính hoặc mount Secret cần được đánh giá theo mô hình quyền thực tế.

## 13. Rotation phải đi tới process sử dụng dữ liệu

Một chuỗi rotation đầy đủ:

~~~text
Backend đổi credential
  → tích hợp lấy giá trị mới
  → file hoặc Kubernetes Secret đổi
  → process ứng dụng sử dụng giá trị mới
  → credential cũ bị thu hồi theo kế hoạch
~~~

Bỏ sót bước process là một lỗi phổ biến.

- Environment của process đang chạy không tự thay khi Secret đổi.
- Volume có thể cập nhật theo cơ chế Kubernetes, nhưng ứng dụng vẫn phải đọc/reload phù hợp.
- Mount bằng subPath hoặc một bản copy riêng có giới hạn cập nhật cần xét.
- Credential database trong connection pool có thể còn được giữ lâu hơn file nguồn.

Đừng coi một Secret có resourceVersion mới là bằng chứng mọi request đã dùng credential mới.

Với dynamic secret, tích hợp cần xử lý lease, renewability, thời điểm hết hạn và cấp lại. [Tài liệu Vault Secrets Operator về nguồn Vault](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/vso/sources/vault) phân biệt secret tĩnh và credential có lease; chỉ bật tính năng được bản đang dùng hỗ trợ.

Chọn TTL cùng với thời gian refresh, độ trễ rollout và khả năng reload. Đặt TTL rất ngắn trong khi ứng dụng chỉ đọc environment lúc startup có thể tạo một hệ thống liên tục dùng credential hết hạn.

## 14. Git rollback không đồng nghĩa rollback secret

Với SOPS, quay về một commit có thể đưa ciphertext cũ trở lại. Nhưng password bên ngoài có thể đã được đổi hoặc thu hồi.

Với Vault reference tới “latest”, quay về cùng template Git cũ vẫn có thể lấy giá trị hiện tại của Vault. Với reference pin một KV version, phiên bản đó cũng cần còn tồn tại và còn phù hợp với hệ thống đích.

[Tài liệu Vault KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2) mô tả versioning của dữ liệu KV. Không dùng version của một KV record để suy rằng credential đó còn có quyền đăng nhập vào database.

Một runbook phục hồi cần ghi:

~~~text
Application revision:
secret reference/version mong muốn:
nguồn cấp credential:
credential cũ còn hợp lệ không:
ai có thể cấp lại:
cách reload ứng dụng:
điều kiện runtime:
~~~

Với credential động, khôi phục thường có thể là cấp credential mới hợp lệ, không phải cố sống lại một lease đã bị thu hồi.

## 15. Availability, bootstrap và khôi phục

| Tình huống | SOPS theo kiểu giải mã đã chọn | Vault theo tích hợp đã chọn |
|---|---|---|
| Backend khóa mất kết nối | age local khác KMS online | Có thể không lấy/gia hạn được secret |
| Cluster workload mất | Cần ciphertext và quyền giải mã để tái tạo | Cần CR, operator/runtime integration và auth tới Vault |
| Control plane Argo CD mất | Cần dựng lại plugin/danh tính nếu giải mã ở render | Tùy đường operator hay plugin |
| Key hoặc dữ liệu backend bị mất | Git một mình chưa đủ | Manifests Git một mình chưa đủ |
| Secret hiện có vẫn trong cluster | Có thể tiếp tục dùng nếu còn hợp lệ | Có thể tiếp tục dùng nếu còn hợp lệ; TTL là yếu tố riêng |

Thiết kế bootstrap phải tránh vòng phụ thuộc không có điểm bắt đầu. Ví dụ thành phần cần Vault để lấy credential nhưng Vault lại chỉ được khởi động khi có chính credential đó.

Giữ kế hoạch khôi phục key, cấu hình auth, backend storage và các danh tính bootstrap theo cơ chế quản trị riêng. Không đặt root token hoặc toàn bộ dữ liệu mở khóa vào cùng một repository để “tiện khôi phục”.

Cần thử cold start: dựng lại một môi trường lab từ Git và các yếu tố bootstrap được phép. Một hệ thống chỉ hoạt động vì đã có token hoặc Secret cũ trong cluster chưa chứng minh khả năng khôi phục.

## 16. Audit và kiểm tra mà không phát tán plaintext

Đánh giá khả năng trả lời:

- Danh tính nào đã giải mã hoặc đọc secret?
- Nó truy cập secret/path nào và lúc nào?
- Operation thành công hay bị từ chối?
- Giá trị đã được đưa tới ứng dụng nào?
- Ai đổi policy, recipient hoặc reference?

Git ghi nhận thay đổi file hoặc reference, không tự ghi nhận mọi lần runtime đọc bí mật. Vault/KMS có dữ liệu audit riêng theo cấu hình. [Tài liệu audit của Vault](https://developer.hashicorp.com/vault/docs/audit) mô tả thành phần cần vận hành cho đường này.

Các biện pháp quan sát nên dùng metadata, condition và kết quả chức năng. Tránh:

- In plaintext để so sánh trong CI.
- Lưu manifest đã giải mã làm artifact phổ biến.
- Chụp toàn bộ biến môi trường hoặc Secret.
- Bật shell tracing quanh lệnh lấy credential.
- Đặt secret trong tên tài nguyên, URL hoặc annotation để tiện debug.

Hash cũng không tự làm mọi giá trị an toàn để công khai, nhất là dữ liệu có không gian đoán nhỏ. Chỉ thu thập bằng chứng cần thiết và bảo vệ nơi lưu bằng chứng.

## 17. Ma trận quyết định cho một ứng dụng cụ thể

| Tiêu chí | SOPS với giải mã phù hợp | Vault với tích hợp phù hợp |
|---|---|---|
| Giá trị tĩnh cần gắn chặt commit | Thường phù hợp | Có thể dùng pin/reference nhưng phải thiết kế |
| Cấp credential động | Không phải vai trò của mã hóa file | Có thể phù hợp với engine và consumer hỗ trợ |
| Ít dịch vụ online để vận hành | Có thể đơn giản hơn với age | Cần Vault hoặc dịch vụ tương ứng |
| Không muốn plaintext qua Argo CD render | Cần giải mã ngoài render nếu chọn SOPS | Ưu tiên operator/runtime integration phù hợp |
| Thay giá trị độc lập Git | Cần quy trình khác ngoài ciphertext cố định | Phù hợp với backend và refresh được thiết kế |
| Audit việc truy cập tập trung | Phụ thuộc nguồn khóa và đường giải mã | Có thể dùng audit Vault khi được cấu hình |
| Khôi phục | Cần file, key/danh tính và công cụ | Cần backend, auth và thành phần tích hợp |
| Nhiều đội | Cần tách quyền giải mã và nguồn | Cần tách role/path và quyền reference |

Đừng cộng điểm để bỏ qua một yêu cầu bắt buộc. Nếu yêu cầu không cho plaintext đi qua render, một phương án render-time không trở thành phù hợp chỉ vì ít thành phần hơn.

SOPS và Vault cũng có thể cùng tồn tại cho các lớp bí mật khác nhau. Ví dụ một nhóm dùng file mã hóa cho một số cấu hình bootstrap được quản lý riêng và Vault cho credential runtime. Mỗi lớp vẫn cần nguồn quyền và runbook rõ ràng.

## 18. Thử nghiệm đánh giá và kế hoạch chuyển đổi

Một thử nghiệm có ý nghĩa nên bao gồm cả thành công và thất bại:

| Thử nghiệm | Bằng chứng mong muốn |
|---|---|
| Đọc/giải mã đúng danh tính | Có output cần thiết hoặc trạng thái Ready, không lộ giá trị |
| Danh tính sai | Bị từ chối ở lớp policy phù hợp |
| Đội A yêu cầu path/key của đội B | Không vượt biên quyền |
| Backend tạm mất kết nối | Hành vi lỗi/cache khớp yêu cầu |
| Secret đổi | Process thực sự dùng giá trị mới |
| Credential cũ bị thu hồi | Không còn được consumer dựa vào ngoài thiết kế |
| Git rollback | Không đưa hệ thống vào trạng thái dùng credential vô hiệu |
| Xóa/prune CR hoặc nguồn Secret | Tác động vòng đời được hiểu trước |
| Dựng lại môi trường | Bootstrap và khôi phục đạt mục tiêu |

Khi chuyển từ Secret trực tiếp sang operator, cân nhắc tạo Secret mới với tên riêng, kiểm tra dữ liệu và chuyển consumer có kiểm soát. Tránh để Argo CD prune Secret cũ khi workload vẫn đang dùng nó.

Không để hai controller cùng ghi một Secret trong giai đoạn “chuyển từ từ” mà không có quy tắc ownership. Với target policy như Owner/Orphan/Merge, đọc tài liệu của phiên bản operator và kiểm thử tác động xóa trước khi áp dụng cho bí mật quan trọng.

Record quyết định cuối cùng nên có:

~~~text
Nhu cầu secret:
Phương án và topology được chọn:
Nơi xuất hiện plaintext:
Danh tính và phạm vi quyền:
Nguồn cấu hình/version công cụ:
Refresh, TTL và reload:
Ownership và deletion policy:
Audit:
Bootstrap và recovery:
Các phép thử đã thực hiện:
Giới hạn chưa được chứng minh:
~~~

Lựa chọn tốt là lựa chọn có đường dữ liệu, quyền truy cập và vòng đời có thể giải thích được. SOPS có thể làm rõ quản lý ciphertext theo Git; Vault có thể cung cấp một dịch vụ quản lý và cấp bí mật. Cơ chế tích hợp quyết định chúng đi vào luồng Argo CD thế nào, và quá trình kiểm chứng quyết định kiến trúc đó có đáp ứng ứng dụng của bạn hay không.
