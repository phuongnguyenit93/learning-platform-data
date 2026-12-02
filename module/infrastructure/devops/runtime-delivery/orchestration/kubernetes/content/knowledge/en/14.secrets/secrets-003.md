# Tạo Secret bằng data, stringData hoặc công cụ quản lý bí mật

Ứng dụng chạy trong Kubernetes thường cần mật khẩu kết nối database, token truy cập API, chứng chỉ TLS hoặc thông tin xác thực để kéo image từ registry riêng. Nếu đặt những giá trị này trực tiếp trong image, manifest Deployment, ConfigMap hoặc biến môi trường của pipeline mà không có biện pháp bảo vệ, chúng có thể bị lộ qua Git, logs, quyền đọc API hoặc hệ thống triển khai. Kubernetes cung cấp đối tượng **Secret** để quản lý dữ liệu nhạy cảm và đưa vào Pod, nhưng việc tạo được Secret **chưa đồng nghĩa đã bảo vệ bí mật an toàn từ đầu đến cuối**.

Bài học thuộc chương **Secret** trong lộ trình điều phối Kubernetes: từ Pod/Deployment, Service đến networking, lưu trữ, RBAC, triển khai và vận hành an toàn theo trạng thái mong muốn. Trọng tâm là ba cách đưa dữ liệu bí mật vào quy trình triển khai: khai báo `data`, khai báo `stringData`, và sử dụng **công cụ quản lý bí mật** bên ngoài Kubernetes.

Sau bài học, bạn có thể:

- Phân biệt `Secret.data` (giá trị dạng base64) và `Secret.stringData` (chuỗi nhập trực tiếp), bao gồm cách API server xử lý khi có cả hai.
- Tạo Secret qua YAML, `kubectl create secret generic`, file, TLS hoặc Docker registry config mà không vô tình tiết lộ credential.
- Chọn đúng `type`, tên key, namespace và cơ chế dùng Secret trong Pod: `env`, `envFrom`, volume hoặc `imagePullSecrets`.
- Giải thích khi nào cập nhật Secret được phản ánh vào Pod, khi nào cần tạo lại Pod/rollout, và tác động của `immutable`.
- So sánh cách dùng SOPS, Sealed Secrets, External Secrets Operator, Secrets Store CSI Driver hoặc secret manager của cloud/Vault.
- Xác định rủi ro với etcd, RBAC, audit/log, GitOps và quyền tạo Pod trong namespace.
- Thực hành tạo Secret **chỉ chứa giá trị giả**, mount vào Deployment, cập nhật Secret và quan sát sự khác nhau giữa biến môi trường và file.

> **Quy ước an toàn:** mọi giá trị giống credential trong bài đều là dữ liệu minh họa, như `demo-v1` hay `demo-user`, **không phải bí mật thật**. Không thay chúng bằng password/token production khi chạy lệnh mẫu, chia sẻ màn hình, ghi log hoặc commit bài lab.

## 1. Secret giải quyết vấn đề gì, và không giải quyết gì?

Secret là đối tượng API thuộc **namespace**; nó chứa dữ liệu dạng cặp khóa–giá trị dưới `data` và có thể có `type`, `immutable`. Kubelet có thể chuyển dữ liệu cần thiết vào container theo PodSpec hoặc dùng thông tin xác thực để kéo image. Đối tượng Secret tạo sự phân tách giữa **cấu hình workload** và **giá trị bí mật**, thuận lợi cho RBAC, luân chuyển credential và tự động hóa triển khai.

~~~mermaid
flowchart TD
    SOURCE["Nguồn bí mật: quản trị viên / secret manager"] --> PROVISION["Tạo hoặc đồng bộ Secret theo quy trình"]
    PROVISION --> API["Kubernetes API server"]
    API --> STORE["etcd và cơ chế encryption-at-rest nếu được bật"]
    API --> KUBELET["Kubelet của node chạy Pod"]
    KUBELET --> POD["Pod: env / file volume"]
    API --> POLICY["RBAC / admission / audit"]
    POD --> APP["Ứng dụng sử dụng credential"]
~~~

Đây là sơ đồ khái quát; driver CSI hoặc credential provider có thể có đường truyền khác. **Kubernetes Secret không tự mã hóa dữ liệu ở phía ứng dụng, không tự xoay token, không tự bảo đảm key không bị log và không tự thay thế kho bí mật chuyên dụng.**

| Thành phần | Chịu trách nhiệm | Điều phải bảo vệ |
| --- | --- | --- |
| **Nguồn bí mật** | Tạo, quản lý vòng đời và thu hồi credential | Ai được tạo, đọc, đổi, thu hồi |
| **Kubernetes API/etcd** | Lưu Secret object và phục vụ truy vấn theo quyền | RBAC, encryption at rest, audit, backup etcd |
| **Kubelet/node** | Phân phối Secret tới Pod cần dùng | Quyền quản trị node, dữ liệu trong memory/volume và container runtime |
| **Pod/ứng dụng** | Dùng credential để kết nối DB/API hoặc đọc key | Log, dump, lỗi ứng dụng, endpoint debug |
| **CI/CD/GitOps** | Đưa tham chiếu/bản mã vào cluster, tạo rollout | Runner, repository, token triển khai, lịch sử pipeline |

### 1.1. Secret khác ConfigMap ở đâu?

Về mặt API, cả Secret và ConfigMap đều mang cấu hình dạng key–value, nhưng **Secret được thiết kế dành cho dữ liệu nhạy cảm** và có các kiểu Secret phục vụ một số nghiệp vụ. Tuy vậy, một Secret **không tự cung cấp sự bảo mật tuyệt đối**: nếu cấp quyền API quá rộng hoặc không bật encryption at rest, người truy cập có thể lấy được nội dung.

Không cất password trong ConfigMap chỉ vì ConfigMap thuận tiện cho GitOps. Ngược lại, không cần cất mọi tham số không nhạy cảm như port, feature flag hoặc endpoint công khai trong Secret; tách dữ liệu theo độ nhạy và chính sách quyền.

## 2. Cấu trúc Secret và hai trường data, stringData

Một Secret `Opaque` thông dụng có dạng:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credentials
  namespace: team-a
type: Opaque
data:
  username: ZGVtby11c2Vy
  password: ZGVtby1wYXNzd29yZA==
~~~

Giá trị `username` là biểu diễn base64 của chuỗi `demo-user` và `password` là biểu diễn base64 của `demo-password`. Đây đều là giá trị giả. **Base64 là encoding, không phải encryption**: ai xem được chuỗi base64 đều có thể giải mã trở lại nội dung gốc.

### 2.1. data: byte array được biểu diễn bằng base64

Trường `data` là map từ key đến **bytes**. Khi truyền qua JSON/YAML của Kubernetes API, bytes được biểu diễn dưới dạng chuỗi base64 hợp lệ. Ví dụ với Bash/Unix:

~~~bash
# Chỉ demo dữ liệu giả; printf tránh tạo ký tự newline ngoài ý muốn
printf '%s' 'demo-user' | base64
# Kết quả minh họa: ZGVtby11c2Vy
~~~

Nếu dùng `echo`, shell thường thêm ký tự xuống dòng. Khi đó:

~~~bash
echo 'demo-user' | base64
~~~

sẽ cho nội dung base64 khác vì đã mã hóa cả newline, làm credential lưu trong Secret có thêm ký tự xuống dòng không mong muốn. Với credential thật, **không đưa giá trị lên dòng lệnh hoặc terminal history** chỉ để base64-encode; dùng quy trình secret management phù hợp.

Một Secret có thể chứa file nhị phân như chứng chỉ hoặc khóa ở `data`. Do vậy, `data` không chỉ dành cho text. Kubernetes Secret có giới hạn kích thước thường là **1 MiB mỗi Secret**, không phù hợp để lưu dump, file lớn hoặc dữ liệu ứng dụng cần storage.

### 2.2. stringData: thuận tiện khi khai báo chuỗi

Khi tạo Secret bằng YAML, bạn có thể ghi chuỗi trực tiếp vào `stringData`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credentials
  namespace: team-a
type: Opaque
stringData:
  username: demo-user
  password: demo-password
~~~

API server chuyển dữ liệu `stringData` thành bytes trong `data` của Secret được lưu. Khi đọc lại đối tượng:

~~~bash
kubectl -n team-a get secret app-credentials -o yaml
~~~

bạn thường thấy `data` đã được mã hóa base64 chứ **không có `stringData` nguyên văn**. Trường `stringData` là **đầu vào dạng write-only**, không phải một nơi riêng để lưu plaintext lâu dài. Vì thế nó thuận tiện để viết manifest trong môi trường thử nghiệm, nhưng không bảo vệ dữ liệu khi manifest bị commit, sao lưu hoặc đi qua pipeline.

**Không đưa bí mật thật vào `stringData` trong Git repository plaintext.** Dù Kubernetes hiển thị dưới `data` sau khi lưu, nội dung plaintext đã nằm trong manifest nguồn, review, lịch sử commit hoặc log pipeline. Điều đó không được “sửa” bằng việc API server base64-encode.

### 2.3. Nếu cả data và stringData chứa cùng một key

Ví dụ chỉ để giải thích quy tắc merge:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: overlap-demo
type: Opaque
data:
  mode: b2xk
stringData:
  mode: new
~~~

`b2xk` là base64 của `old`. Khi nhận object, **giá trị `stringData.mode` ghi đè `data.mode`**, nên dữ liệu được lưu cho key `mode` là bytes của `new`. Hãy tránh khai báo trùng key để biểu đồ cấu hình dễ kiểm tra.

### 2.4. stringData và server-side apply

Theo tài liệu Kubernetes, `stringData` **không hoạt động tốt với server-side apply (SSA)**. Nó là trường đầu vào được chuyển vào `data`, khiến việc theo dõi field ownership/merge trong SSA không trực quan. Trong một quy trình GitOps dùng SSA để quản lý desired state, cần cân nhắc:

- Dùng tool đồng bộ Secret chuyên dụng hoặc manifest với `data` thích hợp (được bảo vệ từ nguồn).
- Dùng secret manager/CSI thay vì đưa plaintext qua YAML.
- Kiểm thử cách GitOps controller xử lý cập nhật, drift và ownership.

**Không dùng `stringData` như cách để tránh lưu dữ liệu trong Git**: nó không cung cấp encryption và không phải API persist của Secret.

### 2.5. Quy tắc key, type và namespace

Key trong `data`/`stringData` được dùng khi mount thành tên file hoặc tên biến môi trường theo PodSpec. Tên key phải tuân theo cú pháp cho phép của Secret; khi dùng `envFrom`, key còn cần hợp lệ theo quy tắc đặt tên environment variable của container/runtime. Key không phù hợp có thể bị bỏ qua khi ánh xạ sang biến môi trường, với Events giúp chẩn đoán.

Secret thuộc **một namespace**, ví dụ `team-a`. Pod trong namespace `team-b` không thể tham chiếu trực tiếp Secret `team-a/app-credentials` qua `secretKeyRef` hoặc secret volume. Cần cấp credential phù hợp ở namespace đích hoặc dùng cơ chế secret manager có chính sách rõ ràng.

## 3. Các loại Secret thường gặp

`type` giúp API/client và các thành phần khác diễn giải dữ liệu theo mục đích:

| `type` | Mục đích | Các key quan trọng |
| --- | --- | --- |
| `Opaque` | Secret chung do người dùng tự định nghĩa | Tùy ứng dụng: `username`, `password`, `token`… |
| `kubernetes.io/tls` | Chứng chỉ TLS và private key | `tls.crt`, `tls.key` |
| `kubernetes.io/dockerconfigjson` | Credential theo cấu trúc Docker config JSON, dùng cho image pull | `.dockerconfigjson` |
| `kubernetes.io/dockercfg` | Kiểu credential Docker cũ | `.dockercfg` |
| `kubernetes.io/basic-auth` | Thông tin username/password cho basic authentication | Thường dùng `username`, `password` theo định dạng tương ứng |
| `kubernetes.io/ssh-auth` | Khóa SSH private | `ssh-privatekey` |
| `kubernetes.io/service-account-token` | Kiểu Secret token ServiceAccount dài hạn theo mô hình legacy | Không nên dùng làm lựa chọn mặc định cho workload hiện đại |
| `bootstrap.kubernetes.io/token` | Bootstrap token cho một số quy trình thêm node | Có cấu trúc và mục đích chuyên biệt |

### 3.1. Chọn type đúng nhưng không nhầm với cơ chế bảo mật

Một Secret `kubernetes.io/tls` cần key và cert tương ứng; nếu ứng dụng yêu cầu file `tls.crt` và `tls.key`, kiểu này giúp thể hiện mục đích. Nhưng type đúng **không chứng minh chứng chỉ hợp lệ, chưa hết hạn, đã được ký bởi CA tin cậy hoặc private key được bảo vệ trên node**. Phải kiểm tra cả vòng đời chứng chỉ.

Tương tự, `kubernetes.io/dockerconfigjson` chứa thông tin xác thực registry; nếu token hết hạn hoặc repository không cho phép pull thì Pod vẫn có thể `ImagePullBackOff`.

### 3.2. Không chủ động tạo ServiceAccount token legacy nếu không cần

Workload cần gọi Kubernetes API nên ưu tiên **ServiceAccount token được cấp theo TokenRequest API**, thường được mount dạng projected token có thời hạn và cơ chế rotation phù hợp. Không tự tạo Secret `kubernetes.io/service-account-token` dài hạn chỉ vì dễ copy token: nó làm tăng phạm vi rò rỉ và khó thu hồi. Nếu một hệ thống legacy bắt buộc dùng token dài hạn, cần kế hoạch quyền và rotation riêng.

## 4. Tạo Secret bằng kubectl hoặc manifest

Có ba nhóm thao tác thường gặp:

1. **Manifest `data` / `stringData`:** phù hợp để diễn giải cấu trúc, lab hoặc khi đã có công cụ bảo vệ nguồn manifest.
2. **`kubectl create secret`:** tạo từ file hoặc input được cung cấp tại máy quản trị, tránh phải tự base64-encode.
3. **Công cụ quản lý bí mật:** lấy giá trị từ kho chuyên dụng, có thể đồng bộ thành Kubernetes Secret hoặc mount vào Pod mà không nhất thiết tạo Secret object.

### 4.1. Tạo từ YAML và xem metadata

Lưu manifest Secret với **giá trị giả**:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: sample-config
  namespace: demo
type: Opaque
stringData:
  demo-key: training-not-secret
~~~

Chỉ sau khi namespace `demo` được tạo trong cluster **thử nghiệm**, có thể tạo:

~~~bash
kubectl -n demo create -f sample-secret.yaml
kubectl -n demo get secret sample-config
kubectl -n demo describe secret sample-config
~~~

`kubectl describe secret` thường chỉ hiển thị **tên key và kích thước dữ liệu**, không in giá trị Secret. `kubectl get secret -o yaml/json` trả về dữ liệu dưới dạng base64 và các metadata khác; vẫn phải coi đầu ra ấy là **nhạy cảm** vì có thể giải mã.

**Cẩn trọng với `kubectl apply` client-side:** trường `kubectl.kubernetes.io/last-applied-configuration` có thể ghi lại manifest đã apply trong annotation và làm lộ plaintext nếu manifest dùng `stringData`. Với Secret thật, hãy dùng quy trình GitOps/secret manager an toàn đã được kiểm chứng, không lấy việc “apply rồi đọc lại chỉ còn base64” làm bằng chứng bảo vệ.

### 4.2. Tạo Secret generic từ file

Nếu ứng dụng cần một file cấu hình bí mật `app.properties`, câu lệnh mẫu:

~~~bash
kubectl -n team-a create secret generic app-properties \
  --from-file=app.properties=/secure/input/app.properties
~~~

Tên key được khai báo là `app.properties`, dữ liệu là **bytes của file**. Đường dẫn `/secure/input/app.properties` chỉ là ví dụ; phải tồn tại trên máy chạy `kubectl`. Kết quả là Secret cùng namespace. Nếu bỏ `app.properties=` và chỉ dùng `--from-file=/secure/input/app.properties`, key thường lấy theo tên file.

Lợi ích so với gõ trực tiếp password là không cần dán secret vào command line. Tuy nhiên vẫn phải bảo vệ file nguồn: permissions, backup, ổ đĩa, bộ nhớ tạm, lịch sử thao tác và xóa an toàn theo quy trình tổ chức. Đừng copy file bí mật vào repository Git chỉ để tạo Secret.

### 4.3. Tạo từ env-file

Ví dụ file `app.env` **chỉ có dữ liệu giả**:

~~~text
API_USER=demo-user
API_TOKEN=training-not-secret
~~~

Tạo:

~~~bash
kubectl -n team-a create secret generic app-env \
  --from-env-file=./app.env
~~~

`--from-env-file` đọc các cặp khóa–giá trị từ file theo cú pháp CLI hỗ trợ. Tên key phải phù hợp với nhu cầu của ứng dụng; hãy kiểm tra môi trường có hỗ trợ ký tự đặc biệt/quote hay không trước khi đưa file `.env` thực tế vào production. **File env không được tự mã hóa** chỉ vì kubectl đưa nó vào Secret.

### 4.4. Tạo từ literal: thuận tiện nhưng có rủi ro lộ lệnh

~~~bash
# CHỈ DỮ LIỆU GIẢ, không thay bằng token thật trong terminal chia sẻ.
kubectl -n team-a create secret generic app-literal \
  --from-literal=API_TOKEN=training-not-secret
~~~

Tham số `--from-literal=...` xuất hiện trong dòng lệnh; tùy môi trường nó có thể bị ghi vào shell history, command telemetry hoặc danh sách tiến trình. Không dùng cách này với credential production nếu không có biện pháp cụ thể hạn chế phơi lộ. Với Secret thật, nên dùng file đầu vào đã bảo vệ hoặc secret manager.

### 4.5. Tạo TLS Secret

~~~bash
kubectl -n team-a create secret tls web-tls \
  --cert=/secure/certs/tls.crt \
  --key=/secure/certs/tls.key
~~~

Private key trong `tls.key` phải được bảo vệ. Secret này có `type: kubernetes.io/tls`; giá trị vẫn cần được quản lý theo vòng đời cấp phát, gia hạn, thu hồi chứng chỉ và bảo vệ filesystem/node. Nếu Ingress/controller hoặc workload dùng TLS Secret, phải kiểm tra cách thành phần đó phát hiện rotation.

### 4.6. Tạo registry pull Secret

Một cách tạo từ file Docker config:

~~~bash
kubectl -n team-a create secret generic private-registry \
  --from-file=.dockerconfigjson=/secure/docker/config.json \
  --type=kubernetes.io/dockerconfigjson
~~~

Secret `private-registry` thường được tham chiếu bằng `spec.imagePullSecrets` của Pod hoặc cấu hình ServiceAccount phù hợp. File Docker config cần có cấu trúc hợp lệ và credential đọc đúng registry. Đừng lưu password dưới dạng tham số `--docker-password` trong script/log nếu có cách an toàn hơn; cả file config và Secret Kubernetes đều phải được bảo vệ.

## 5. Đưa Secret vào Pod: env, envFrom, file volume và imagePullSecrets

Các cách tiêu thụ Secret có tính chất cập nhật và an toàn khác nhau.

### 5.1. Một biến môi trường bằng secretKeyRef

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
  namespace: team-a
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      env:
        - name: API_TOKEN
          valueFrom:
            secretKeyRef:
              name: app-credentials
              key: token
~~~

Kubelet lấy giá trị `token` của Secret `app-credentials` trong **cùng namespace** rồi đưa vào biến môi trường `API_TOKEN` của container khi khởi chạy. Ứng dụng thấy giá trị plaintext trong environment, dù nó không xuất hiện trực tiếp ở PodSpec.

**Rủi ro:** biến môi trường có thể bị ứng dụng, crash dump, debug endpoint hoặc công cụ quan sát in ra. Không log toàn bộ môi trường process trong production. Secret thiếu hoặc key thiếu thường khiến container không khởi chạy như mong đợi; xem `kubectl describe pod` và Events.

### 5.2. envFrom: lấy nhiều key thành biến môi trường

~~~yaml
envFrom:
  - secretRef:
      name: app-env
~~~

Các key phù hợp sẽ được đưa thành biến môi trường. Nếu key không hợp lệ với tên biến môi trường theo runtime/API version, có thể bị bỏ qua và kubelet ghi Event. Khi nhiều nguồn khai báo trùng tên biến, cần hiểu quy tắc thứ tự/ưu tiên và kiểm tra output thực tế, không dựa vào việc tất cả key được đặt một cách “tự nhiên”.

`envFrom` có thể tiện nhưng làm tăng số secret values đi vào container. Chỉ expose **những key mà ứng dụng thực sự cần**; `secretKeyRef` từng trường thường rõ ràng hơn cho quyền và review.

### 5.3. Secret volume: mỗi key thành file

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: file-reader
  namespace: team-a
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: credentials
          mountPath: /etc/credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: app-credentials
        items:
          - key: token
            path: token
        defaultMode: 0440
~~~

File `/etc/credentials/token` chứa **bytes gốc**, không phải chuỗi base64. Volume mount thường được xem read-only trong container. Nếu muốn giới hạn key lộ ra container, dùng `items` để chỉ chọn những key cần thiết; nếu một key bắt buộc không tồn tại, việc dựng volume có thể thất bại.

`defaultMode` chỉ là permission bit của file theo hệ điều hành; **không thay thế RBAC**, không đảm bảo ứng dụng chạy đúng UID/GID có quyền đọc và không bao trùm mọi semantics Windows/CSI. Kiểm tra `securityContext`, filesystem permissions và khả năng ứng dụng xử lý file.

### 5.4. Projected volume

Kubernetes còn có projected volume để kết hợp các nguồn như Secret, ConfigMap hoặc ServiceAccount token trong cùng thư mục theo cấu hình. Với token ServiceAccount ngắn hạn, projected `serviceAccountToken` thường là lựa chọn thích hợp hơn Secret token legacy. Mỗi nguồn có cơ chế cập nhật và quyền khác nhau; không mặc định việc một projected volume được mount nghĩa là mọi credential đều tự động xoay và được app đọc lại.

### 5.5. imagePullSecrets không tương đương env/volume

~~~yaml
spec:
  imagePullSecrets:
    - name: private-registry
  containers:
    - name: app
      image: registry.example.com/team/api:2.0.0
~~~

`imagePullSecrets` phục vụ kubelet/runtime xác thực với container registry để **tải image**; nó không tự chuyển secret thành biến môi trường của ứng dụng. Secret phải ở cùng namespace với Pod, đúng kiểu/định dạng credential, còn hạn và có quyền đọc repository. Một số platform dùng node identity hoặc registry credential provider thay vì imagePullSecrets; theo hướng dẫn của cluster thực tế.

## 6. Rotation: khi đổi Secret, container đang chạy nhận gì?

Một sai lầm thường gặp là nghĩ rằng `kubectl patch secret ...` sẽ thay ngay mọi giá trị trong process và ứng dụng bắt đầu dùng credential mới. Thực tế tùy cách tiêu thụ:

| Cách tiêu thụ | Sau khi Secret được cập nhật | Hành động thường cần |
| --- | --- | --- |
| `env.valueFrom.secretKeyRef` | Giá trị trong **process đang chạy** không tự thay đổi | Tạo lại container/Pod; với Deployment thường dùng rollout/reconcile |
| `envFrom.secretRef` | Các biến môi trường trong process đang chạy vẫn là snapshot | Tạo lại Pod để đọc giá trị mới |
| Secret volume thông thường | Kubelet cập nhật nội dung file **cuối cùng sẽ hội tụ**, không phải đồng bộ tức thời | Ứng dụng phải đọc lại file/reload; kiểm tra propagation |
| Secret volume dùng `subPath` mount | **Không nhận cập nhật Secret tự động** theo cơ chế volume thường | Thay Pod hoặc thiết kế mount khác |
| Secret `immutable: true` | Không thể cập nhật `data` của object đang tồn tại | Quy trình thay Secret và Pod có kế hoạch, không patch trực tiếp |
| CSI external secret mount | Phụ thuộc driver, provider và cấu hình rotation/sync | Theo dõi tài liệu driver, refresh và hành vi ứng dụng |

### 6.1. Kubelet cập nhật Secret volume có độ trễ

Với Secret volume thông thường, kubelet theo dõi thay đổi thông qua cơ chế cấu hình và đồng bộ; cập nhật không phải một sự kiện đồng bộ ngay khi API server trả thành công. Độ trễ phụ thuộc chính sách phát hiện thay đổi Secret, thời gian cache/watch và chu kỳ sync kubelet.

Nếu ứng dụng chỉ đọc file một lần khi startup, **file đã cập nhật cũng chưa chắc thay đổi hành vi ứng dụng**. Cần app reload handler, SIGHUP hoặc rollout Pod có kiểm soát. Với TLS certificate, kiểm tra thư viện/server có tự reload file hay cần khởi động lại.

### 6.2. Rotation cần overlap với credential cũ

Nếu password hoặc token có thể cùng tồn tại nhiều phiên bản trong giai đoạn chuyển:

1. Tạo/cho phép credential mới ở hệ thống nguồn.
2. Cập nhật Secret hoặc external provider, kiểm tra đồng bộ.
3. Rollout/reload ứng dụng, xác nhận Pod mới kết nối thành công.
4. Theo dõi traffic, error rate, connection pool và credential usage.
5. Chỉ thu hồi credential cũ **khi chắc chắn không còn consumer phụ thuộc**.

Với hệ thống **không hỗ trợ overlap** (ví dụ chỉ một password DB hoạt động), cần có kế hoạch ngừng/đổi phù hợp, tránh rollout dở làm một phần Pod có credential cũ và phần khác có credential mới khiến ứng dụng lỗi.

### 6.3. immutable Secret có lợi gì và hạn chế gì?

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-token-v1
type: Opaque
immutable: true
stringData:
  token: training-not-secret
~~~

`immutable: true` ngăn thay đổi nội dung `data` và không thể đảo ngược về mutable trên object hiện tại. Nó hữu ích cho cấu hình gắn với một bản phát hành cố định, giảm nhu cầu watch và tránh cập nhật ngoài ý muốn. Tuy nhiên, muốn rotate giá trị phải **tạo Secret mới** (thường dùng tên versioned) và cập nhật Pod tham chiếu, hoặc xóa/tạo lại theo runbook. Những Pod dùng Secret bị xóa và tạo lại không nhất thiết thấy dữ liệu mới cho tới khi được tạo lại, vì thế không dùng `immutable` nếu quy trình còn đòi hỏi chỉnh trực tiếp Secret.

## 7. Bảo mật Secret: base64, etcd, RBAC và quyền tạo Pod

### 7.1. Base64 không bảo vệ khỏi người đọc API

Kubernetes thường hiển thị giá trị `data` là base64. Người có quyền `get/list/watch` Secret có thể lấy bytes và giải mã. Một câu lệnh như:

~~~bash
kubectl -n <NAMESPACE> get secret <SECRET_NAME> -o yaml
~~~

có thể in toàn bộ nội dung Secret dưới dạng có thể giải mã. **Không dán output này vào issue, chat, wiki hay log CI**. `kubectl describe secret` thường an toàn hơn cho bước kiểm tra key/type/size, nhưng ngay cả metadata (tên credential, cấu trúc key) cũng có thể cần kiểm soát.

### 7.2. Mã hóa Secret at rest ở etcd

Secret objects trong Kubernetes có thể được lưu trong etcd **không được mã hóa ở tầng ứng dụng** nếu cluster chưa cấu hình encryption at rest. Cần kiểm tra chính sách **EncryptionConfiguration** của cluster hoặc khả năng mã hóa được nhà cung cấp managed Kubernetes bật. Mã hóa at rest giảm nguy cơ lộ dữ liệu khi truy cập trực tiếp backend lưu trữ, nhưng **không ngăn người đã có quyền API hợp lệ đọc Secret**.

Ngoài ra:

- Bảo vệ backup/snapshot etcd như dữ liệu nhạy cảm.
- Dùng TLS và quyền thích hợp cho đường API server ↔ etcd và node ↔ API.
- Bảo vệ node và kubelet: người có quyền root hoặc quyền đọc container trên node có thể truy cập giá trị Secret Pod đang sử dụng.
- Giới hạn ai có thể xem log, exec vào Pod, attach debug container hoặc đọc crash dump.

### 7.3. RBAC và namespace boundary

RBAC cho Secret nên theo nguyên tắc tối thiểu:

- Chỉ cấp `get` cho tên Secret cần thiết nếu ứng dụng/operator thực sự gọi Kubernetes API đọc Secret.
- Tránh `list`/`watch` Secret toàn namespace nếu không cần; các quyền này có thể phơi lộ nhiều đối tượng.
- Không cấp `cluster-admin` cho controller chỉ cần đồng bộ một loại Secret.
- Tách namespace/team và ServiceAccount theo hệ thống; audit người có quyền `create/update` Pod và `pods/exec`.

**Quan trọng:** một người có quyền tạo Pod trong namespace có thể thiết kế Pod tham chiếu và mount Secret cùng namespace, rồi đọc giá trị qua Pod, ngay cả khi RBAC không cấp trực tiếp quyền `get secret`. Do đó không thể chỉ kiểm tra Role/ClusterRole có quyền đọc Secret: phải xét quyền tạo workload, các admission policy và ranh giới trust giữa tenant.

### 7.4. Tránh bí mật trong manifest, logs và pipeline

Các vị trí dễ rò rỉ:

| Vị trí | Rủi ro | Biện pháp |
| --- | --- | --- |
| Git repository plaintext | Dữ liệu lưu vĩnh viễn trong lịch sử commit/fork | Không commit secret thật; dùng encrypted manifest hoặc external source |
| `stringData` trong client-side apply | Last-applied annotation hoặc artifact CI có thể chứa plaintext | Dùng workflow bảo mật được kiểm chứng |
| Shell command history | `--from-literal` và các flags có password | Dùng input file bảo vệ/secret manager, hạn chế log shell |
| Pod logs / debug endpoint | In environment, exception hoặc config | Redaction, không log secrets, hạn chế quyền đọc logs |
| CI/CD stdout và artifacts | Tham số tool, diff, kubeconfig, kết quả decode | Masking, phân quyền runner, artifact retention, audit |
| Container image/layer | Đưa khóa vào Dockerfile/ENV và image history | Không bake secret vào image; dùng secret mount/BuildKit secret đúng quy trình |
| Secret mounted vào quá nhiều Pod | Tăng bề mặt lộ từ compromise | Chia nhỏ Secret theo chức năng, chỉ mount key cần thiết |

Nếu phát hiện credential thật đã bị commit hoặc log, **chỉ xóa dòng khỏi manifest không đủ**. Phải xem credential bị lộ, thực hiện rotate/revoke, rà soát audit và xử lý dữ liệu trong lịch sử/lưu trữ theo quy trình bảo mật.

## 8. Công cụ quản lý bí mật: chọn theo mô hình trách nhiệm

Khi vận hành GitOps/CI/CD, nhu cầu lớn không phải “cách base64 nhanh nhất” mà là **secret đến cluster như thế nào mà không bị rò rỉ qua source, review, runner và API**. Những mô hình phổ biến:

| Mô hình | Nguồn giá trị | Kubernetes nhận gì? | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- | --- | --- |
| YAML `data`/`stringData` thủ công | Tệp plaintext hoặc biến pipeline | Native Kubernetes Secret | Đơn giản, dễ hiểu cho lab | Có thể rò rỉ ở Git/CLI/log; base64 không bảo mật |
| **SOPS** | Manifest được mã hóa bằng KMS/age/PGP theo cấu hình | Secret được giải mã khi triển khai | Có thể lưu **ciphertext** trong Git và review cấu trúc | Phải quản lý decrypt key/quyền CI hoặc controller, tránh plaintext artifact/log |
| **Sealed Secrets** | SealedSecret được mã hóa bằng public key của controller | Controller giải mã và tạo native Secret | Git lưu ciphertext ràng buộc với controller/scope | Phải backup/rotate key controller; không thay thế bảo mật native Secret |
| **External Secrets Operator (ESO)** | Kho ngoài như cloud secret manager hoặc Vault | Controller đồng bộ thành native Secret | Tách giá trị khỏi Git, quản lý tập trung, hỗ trợ refresh | Cần CRD/controller, quyền truy cập và bảo vệ Secret trong etcd sau sync |
| **Secrets Store CSI Driver** | Secret store qua provider trên node | Mount dữ liệu vào Pod dưới dạng file; có thể hỗ trợ sync native Secret tùy cấu hình | Pod có thể dùng dữ liệu ngoài mà không tạo Secret object trong một số cấu hình | Phụ thuộc driver/provider/node và cơ chế rotation; đồng bộ native Secret nếu bật vẫn có rủi ro API/etcd |
| **Ứng dụng gọi Vault/cloud API** | Secret manager truy cập trực tiếp | Ứng dụng nhận dữ liệu tại runtime | Có thể dùng short-lived/dynamic credentials và chính sách tập trung | App phải quản lý auth, cache, expiry/retry, network và rotation |

Không có công cụ nào tự giải quyết tất cả rủi ro. Ví dụ ESO tránh đặt password trong Git nhưng khi đồng bộ vào native Secret, quyền đọc Secret và encryption at rest **vẫn phải kiểm soát**. CSI mount từ external store có thể tránh tạo native Secret, nhưng một tiến trình trên node hoặc container đã có quyền đọc file vẫn có thể lấy credential.

### 8.1. SOPS: mã hóa trước khi commit

Mô hình khái niệm:

~~~mermaid
flowchart LR
    EDIT["Secret manifest tại môi trường được bảo vệ"] --> ENC["SOPS + KMS/age: encrypt"]
    ENC --> GIT["Git: chỉ ciphertext"]
    GIT --> CTRL["CI/GitOps controller có quyền giải mã"]
    CTRL --> K8S["Kubernetes Secret"]
    K8S --> POD["Pod dùng Secret"]
~~~

Nguyên tắc:

1. Định nghĩa người và controller nào được decrypt; dùng KMS/age key theo chính sách.
2. Đảm bảo CI/GitOps không xuất plaintext vào diff/log/artifact.
3. Phân quyền đọc kho Git, review những thay đổi về key/recipient, không chỉ giá trị.
4. Backup cơ chế khôi phục khóa, có kế hoạch rotate khi thành viên/team thay đổi.
5. Kiểm tra GitOps reconciliation có tạo Secret đúng namespace/type và không vô tình giữ plaintext trong metadata.

SOPS **không tự xoay mật khẩu database** khi file mã hóa được cập nhật; nó bảo vệ quá trình lưu và chuyển manifest. Rotation nguồn vẫn cần được thực hiện.

### 8.2. Sealed Secrets: ciphertext theo phạm vi controller

Sealed Secrets thường lưu một Custom Resource `SealedSecret` trong Git. Controller có private key giải mã để tạo native Secret. Ciphertext có thể ràng buộc với namespace/tên Secret theo scope; thay tên hoặc chuyển namespace có thể cần seal lại, tùy scope cấu hình.

**Không làm mất private key của controller mà không có kế hoạch khôi phục:** các bản sealed ciphertext cũ có thể không giải mã được trên cluster mới. Cũng không coi mã hóa bằng public key là cho phép gửi ciphertext tới mọi nơi mà không cần quy định phân quyền/scope.

### 8.3. External Secrets Operator: đồng bộ từ secret manager

ESO thường sử dụng các resource như `SecretStore`/`ClusterSecretStore` và `ExternalSecret` để mô tả cách lấy giá trị từ external secret provider rồi ghi vào native Secret trong namespace.

Mẫu luồng:

~~~text
Cloud Secret Manager / Vault
        ↓ (định danh workload / token / IAM)
External Secrets Operator
        ↓ (reconcile định kỳ theo cấu hình)
Kubernetes Secret team-a/app-credentials
        ↓
Deployment mount Secret hoặc env
~~~

Lợi ích: xoay secret tại nguồn, quản lý quyền truy cập tập trung, audit provider. Cần đánh giá refresh interval, hành vi khi provider mất kết nối, quyền controller, multi-tenancy, `deletionPolicy`/ownership và phương án phục hồi. Secret đồng bộ vẫn là native Kubernetes Secret nên cần RBAC/encryption at rest.

### 8.4. Secrets Store CSI Driver: mount từ provider

Driver CSI có thể gắn dữ liệu từ external store vào Pod như file, tùy provider và `SecretProviderClass`. Một số cấu hình cho phép **đồng bộ thành Kubernetes Secret** nếu tính năng/provider hỗ trợ, nhưng không nên mặc định mọi mount đều tạo Secret object hoặc mọi nguồn đều tự xoay tức thì.

Khi chọn mô hình này:

- Xác định identity Pod/node dùng để auth với provider.
- Kiểm tra vòng đời mount, refresh/rotation và hành vi khi provider hoặc CSI node plugin gặp sự cố.
- Đảm bảo app reload khi file đổi hoặc áp dụng rollout có kiểm soát.
- Xem cách giới hạn quyền exec/host access và bảo vệ dữ liệu tại node.

## 9. GitOps, CI/CD và quy trình luân chuyển Secret an toàn

Một pipeline Kubernetes thường quản lý Deployment/Service/Secret theo GitOps. Nhưng **Secret values không nên được review và lưu như cấu hình plaintext thông thường**.

### 9.1. Quy trình đề xuất cho credential có độ nhạy cao

1. **Xác định owner nguồn bí mật:** DBA, security, cloud secret manager hoặc hệ thống cấp phát token. Đặt TTL, người được cấp quyền và lịch rotate.
2. **Phân loại cách cung cấp:** native Secret từ encrypted manifest, sync từ external store, CSI mount hoặc app fetch trực tiếp.
3. **Tạo namespace và ServiceAccount riêng:** cấp RBAC và cloud IAM đúng phạm vi; kiểm tra quyền tạo Pod/exec/log của nhóm người dùng.
4. **Không đặt giá trị trong image/Git/log:** pipeline chỉ giữ ciphertext hoặc tham chiếu/identity phù hợp.
5. **Đảm bảo version/rotation:** cập nhật nguồn, kiểm tra sync, xác nhận Pod đã nhận và ứng dụng đã reload; triển khai theo rolling update nếu cần.
6. **Theo dõi lỗi:** `CreateContainerConfigError`, `FailedMount`, `ImagePullBackOff`, credential expired, 401/403 từ DB/API ngoài.
7. **Thu hồi credential cũ đúng thời điểm:** chỉ sau khi toàn bộ consumer đã chuyển hoặc thời gian overlap kết thúc theo kế hoạch.
8. **Audit và ứng phó sự cố:** log được redaction, có cảnh báo truy cập bất thường và quy trình revoke ngay khi rò rỉ.

### 9.2. Secret mới tạo không tự restart Deployment

Khi cập nhật giá trị Secret:

- Deployment `spec.template` **không thay đổi chỉ vì Secret data đổi**.
- Pod đã chạy vẫn có thể giữ biến môi trường cũ.
- Secret volume thường được cập nhật cuối cùng, nhưng app có thể cần reload.
- Nếu muốn Pod mới tiêu thụ secret đã rotate, triển khai một thay đổi Pod template hoặc có controller hỗ trợ restart/reconcile có kiểm soát.

Ví dụ trên Deployment trong môi trường thử nghiệm:

~~~bash
kubectl -n <NAMESPACE> rollout restart deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

Lệnh `rollout restart` **không nên là phản xạ mặc định trên production**: nó làm thay Pod và có thể gây gián đoạn nếu readiness/availability/capacity không phù hợp. Với hệ thống stateful, phải hiểu các kết nối và thứ tự thay thế trước khi restart.

### 9.3. Khi một hệ thống có cả Secret và ConfigMap

ConfigMap có thể chứa endpoint, timeout hoặc cờ tính năng không nhạy cảm; Secret chứa credential. Pod có thể dùng cả hai, nhưng cần phân biệt rotation: cả dữ liệu config lẫn secret từ env thường đòi hỏi tạo lại container để cập nhật trong process. Một tổ chức có thể dùng checksum annotation của dữ liệu cấu hình trong Pod template để kích hoạt rollout; **không đưa plaintext secret vào annotation** để tạo checksum hoặc debug.

## 10. Bài thực hành: data, stringData và cập nhật Secret qua Pod

Lab chỉ dùng giá trị giả, không tạo API token thật, không yêu cầu truy cập kho bí mật ngoài hoặc quyền quản trị node. Cần cluster thử nghiệm với `kubectl`, quyền tạo namespace/Secret/Deployment và node có thể tải image BusyBox.

### 10.1. Tạo namespace thử nghiệm

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace secret-lab
~~~

Đảm bảo kubeconfig đang trỏ đúng **cluster thử nghiệm** trước khi làm. Các bước có tạo/xóa tài nguyên chỉ giới hạn trong namespace `secret-lab`.

### 10.2. Tạo Secret có cả data và stringData

Lưu file `demo-credentials.yaml` (chỉ chứa dữ liệu giả):

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials
  namespace: secret-lab
  labels:
    app: secret-reader-demo
type: Opaque
data:
  username: ZGVtby11c2Vy
stringData:
  token: demo-v1
~~~

`username` giải mã thành `demo-user`; `token` được khai báo dưới dạng chuỗi và API server sẽ chuyển nó thành `data.token` khi lưu.

~~~bash
# Dùng create trên namespace lab để tránh cần thiết minh họa
# client-side apply/last-applied annotation của stringData.
kubectl -n secret-lab create -f demo-credentials.yaml
kubectl -n secret-lab get secret demo-credentials
kubectl -n secret-lab describe secret demo-credentials
~~~

Kiểm tra tên, loại Secret nhưng không in dữ liệu:

~~~bash
kubectl -n secret-lab get secret demo-credentials \
  -o custom-columns='NAME:.metadata.name,TYPE:.type'
~~~

**Lưu ý:** không thêm cột `.data` vào custom-columns trên Secret thật, vì nó có thể hiển thị cả giá trị encoded chứ không chỉ tên key. Để kiểm tra tên key và kích thước trên hệ thống thật, ưu tiên `kubectl describe secret`.

Nếu muốn tự xác minh base64 ở môi trường lab, trên máy Unix có công cụ `base64`:

~~~bash
# Chỉ Secret với giá trị demo; câu lệnh này in plaintext sau decode.
kubectl -n secret-lab get secret demo-credentials \
  -o jsonpath='{.data.username}' | base64 --decode
~~~

Kết quả là `demo-user`. Với Secret thật, không giải mã rồi in ra terminal hoặc log chỉ để xác minh “nó đã được tạo”; dùng kiểm tra checksum/health/reload không tiết lộ giá trị.

### 10.3. Tạo Deployment tiêu thụ Secret theo hai cách

Lưu file `secret-reader.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-reader
  namespace: secret-lab
  labels:
    app: secret-reader-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-reader-demo
  template:
    metadata:
      labels:
        app: secret-reader-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: reader
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "while true; do sleep 300; done"]
          env:
            - name: API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: demo-credentials
                  key: token
          volumeMounts:
            - name: credentials
              mountPath: /etc/credentials
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
      volumes:
        - name: credentials
          secret:
            secretName: demo-credentials
            items:
              - key: token
                path: token
~~~

Triển khai và chờ:

~~~bash
kubectl -n secret-lab create -f secret-reader.yaml
kubectl -n secret-lab rollout status deployment/secret-reader --timeout=180s
kubectl -n secret-lab get pods -l app=secret-reader-demo -o wide
~~~

Khi Pod chạy, nó có một **env snapshot `API_TOKEN`** và một **Secret volume file `/etc/credentials/token`**. Ứng dụng giả chỉ ngủ; không in credential ra stdout.

### 10.4. Xác minh giá trị ban đầu mà không in ra token

Các lệnh sau chỉ trả text kiểm thử, **không in toàn bộ environment**:

~~~bash
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$API_TOKEN" = "demo-v1" && echo "env-v1-ok"'

kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$(cat /etc/credentials/token)" = "demo-v1" && echo "file-v1-ok"'
~~~

Nếu hai kiểm tra thành công, bạn sẽ thấy `env-v1-ok` và `file-v1-ok`. Chúng kiểm tra **giá trị giả đã biết** và chỉ có ý nghĩa minh họa; trong hệ thống thật, không nhúng credential vào so sánh shell hoặc log.

### 10.5. Thay Secret, quan sát env khác file

Dùng patch chỉ trên Secret lab với giá trị giả:

~~~bash
kubectl -n secret-lab patch secret demo-credentials --type=merge \
  -p '{"stringData":{"token":"demo-v2"}}'
~~~

Lúc này:

- Secret object trong API đã có giá trị `token` mới.
- **Process đang chạy** vẫn có `API_TOKEN=demo-v1` từ khi container được tạo.
- File ở `/etc/credentials/token` **cuối cùng sẽ được kubelet cập nhật** sang `demo-v2` theo cơ chế projection/sync; có thể mất một khoảng thời gian.

Kiểm tra env snapshot không đổi:

~~~bash
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$API_TOKEN" = "demo-v1" && echo "env-still-v1"'
~~~

Sau khi kubelet cập nhật volume, kiểm tra file:

~~~bash
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$(cat /etc/credentials/token)" = "demo-v2" && echo "file-updated-v2"'
~~~

Nếu chưa ra `file-updated-v2`, xem trạng thái Pod, quyền mount và thử lại sau khi projection đã hội tụ; không tự khẳng định update thất bại ngay tại thời điểm patch. Trong lab này **không dùng `subPath`**, vì mount kiểu subPath không tự nhận update Secret.

### 10.6. Tạo lại Pod qua rollout để env đọc Secret mới

~~~bash
kubectl -n secret-lab rollout restart deployment/secret-reader
kubectl -n secret-lab rollout status deployment/secret-reader --timeout=180s
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$API_TOKEN" = "demo-v2" && echo "env-updated-v2"'
~~~

Sau rollout, container mới có env snapshot từ Secret mới. Điều đó cho thấy **thay Secret không tự đổi env của process đang chạy**, và một rollout có kiểm soát là một cách để container mới nhận credential.

### 10.7. Quan sát lỗi tham chiếu thiếu Secret (không bắt buộc)

Trong cluster lab, có thể tạo một Pod **không thể khởi chạy** do `secretKeyRef.name` trỏ tới tên không tồn tại. Dùng `kubectl describe pod` và Events để phân tích lỗi như `CreateContainerConfigError` thay vì chỉ xem `STATUS`. Bài không yêu cầu bạn tạo thêm tài nguyên lỗi này; nếu thử, chỉ làm ở namespace lab và dọn Pod trước khi kết thúc.

### 10.8. Dọn lab

Sau khi xác nhận namespace chỉ dành riêng cho bài thực hành, không có dữ liệu thật:

~~~bash
kubectl delete namespace secret-lab
~~~

Lệnh xóa **mọi tài nguyên namespaced** trong namespace, bao gồm Secret và Deployment. Không chạy trên namespace dùng chung/production. Nếu bạn đã đặt file manifest demo trên máy quản trị, xử lý file theo chính sách lab; với dữ liệu thật phải theo quy trình bảo mật thay vì xóa thủ công rồi cho rằng credential đã được thu hồi.

## 11. Troubleshooting: Secret có nhưng ứng dụng vẫn lỗi

Đừng kết luận từ việc `kubectl get secret` trả về một object rằng application đã có credential đúng và hoạt động. Hãy phân biệt API, kubelet, file/env và hệ thống đích:

~~~bash
# Các lệnh đọc metadata, không cố giải mã credential.
kubectl config current-context
kubectl -n <NAMESPACE> get secret
kubectl -n <NAMESPACE> describe secret <SECRET_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `CreateContainerConfigError` | Secret/key bắt buộc không tồn tại, tham chiếu sai namespace/tên/key | Kiểm tra PodSpec, namespace, Secret metadata, Events |
| `FailedMount` | Secret volume không tìm thấy, key ở `items` vắng, kubelet chưa lấy được Secret | `describe pod`, volume spec, Events và trạng thái node/kubelet |
| Pod chạy nhưng biến môi trường là giá trị cũ | Env được lấy khi container bắt đầu, Secret đã rotate sau đó | Kiểm tra Pod tuổi/revision; rollout có kiểm soát |
| Secret file chưa đổi sau patch | Kubelet projection/update trễ, app chỉ đọc một lần | Kiểm tra sync; app reload nếu cần |
| Secret volume mãi giữ giá trị cũ | Dùng `subPath` hoặc Secret `immutable`, Pod chưa tái tạo | Đổi cách mount/quy trình rotation |
| Pod có file nhưng ứng dụng báo Permission denied | Quyền UID/GID, mount/defaultMode, filesystem/securityContext | Kiểm tra process user, permissions và Pod security config |
| `ImagePullBackOff` với private registry | imagePullSecrets sai type, credential hết hạn, registry không cho pull, node network/TLS | Kiểm tra registry credential đúng namespace, node→registry path, Events |
| TLS vẫn dùng chứng chỉ cũ | Ingress/app chưa reload file, Secret cập nhật nhưng controller cache | Xem certificate expiry, controller logs, rotation/reload runbook |
| Secret được tạo từ file nhưng key khác tên app mong đợi | `--from-file` dùng filename làm key nếu không chỉ định | Kiểm tra key names qua `describe secret` |
| Mã hóa base64 báo lỗi | Giá trị `data` không phải base64 hợp lệ; copy nhầm newline/whitespace | Dùng đầu vào bytes đúng, xem API validation, tránh tự sửa tay credential thật |
| Không tạo/sửa được Secret | RBAC/admission/namespace policy từ chối | `kubectl auth can-i create/get/patch secrets -n ...` phù hợp |
| GitOps cứ ghi đè Secret vừa patch | Secret được controller quản lý từ nguồn khác | Cập nhật secret manager/encrypted manifest tại nguồn; tránh drift thủ công |
| Secret bị mất khi đổi namespace | Secret là tài nguyên namespace-scoped | Cấp Secret thích hợp ở namespace mới, không tham chiếu xuyên namespace |
| Có Secret nhưng API backend trả 401 | Token sai/đã thu hồi, scope không đủ hoặc app chưa nhận bản mới | Đối chiếu provider audit, app health và rotation timeline |

### 11.1. Quy trình điều tra theo từng lớp

1. **Context/namespace:** xác nhận đúng cluster, đúng Pod và namespace.
2. **Secret metadata:** có object, đúng type, đúng key, không bị immutable chặn cập nhật.
3. **PodSpec:** `env.valueFrom`, `envFrom`, `volumes.secret` hoặc `imagePullSecrets` trỏ đúng tên/key.
4. **Kubelet/Pod Events:** phân biệt thiếu Secret, lỗi mount, image pull và application crash.
5. **Dữ liệu runtime:** ứng dụng dùng env snapshot hay file, có cơ chế reload không; hạn chế in plaintext.
6. **Nguồn bí mật:** secret manager đã rotate chưa, credential còn hiệu lực/scopes đúng không.
7. **Controller sở hữu:** có GitOps/ESO/CSI đang đồng bộ hay ghi đè Secret không.
8. **Khôi phục an toàn:** sửa tại nguồn, kiểm tra sync, rollout nếu cần và xác nhận ứng dụng hoạt động.

### 11.2. Xác minh quyền RBAC

~~~bash
kubectl auth can-i get secrets -n <NAMESPACE>
kubectl auth can-i list secrets -n <NAMESPACE>
kubectl auth can-i create pods -n <NAMESPACE>
kubectl auth can-i create pods/exec -n <NAMESPACE>
~~~

Các lệnh `can-i` kiểm tra khả năng theo identity đang dùng, không thay thế review RoleBinding/ClusterRoleBinding hoặc admission policy và trust boundary. Khi có nhiều tenant, quyền tạo Pod và quyền exec có thể tạo đường đọc Secret gián tiếp.

## 12. Các tình huống chọn công cụ phù hợp

### Tình huống A: bài lab cục bộ, chỉ có token giả

**Lựa chọn:** `stringData` trong manifest để minh họa, hoặc `kubectl create secret generic --from-literal` với **dữ liệu giả**.  
**Vì sao:** học cú pháp và đường truyền vào Pod mà không cần cài operator.  
**Không làm:** dùng password production, commit credential thật hoặc coi base64 là encryption.

### Tình huống B: CI/CD quản lý ứng dụng ở nhiều cluster qua GitOps

**Lựa chọn:** SOPS hoặc Sealed Secrets theo chính sách tổ chức, hoặc ESO từ nguồn trung tâm.  
**Vì sao:** Git nên chứa cấu hình có thể review mà không chứa plaintext credential.  
**Đánh đổi:** phải kiểm soát key giải mã, quyền CI/controller, namespace scoping, rotation và phục hồi khi controller/KMS gặp sự cố.

### Tình huống C: secret cần rotate hàng ngày

**Lựa chọn:** secret manager có lifecycle/rotation, ESO sync hoặc CSI/provider hỗ trợ; ứng dụng được thiết kế reload hoặc rollout đúng thời điểm.  
**Vì sao:** người vận hành không nên patch thủ công hàng loạt Secret mỗi ngày.  
**Đánh đổi:** kiểm tra propagation delay, bản credential cũ và sự ổn định của dependency; app dùng env vẫn phải được tạo lại để nhận giá trị mới.

### Tình huống D: Pod kéo image từ registry private

**Lựa chọn:** `kubernetes.io/dockerconfigjson` qua `imagePullSecrets` hoặc credential provider/node identity phù hợp.  
**Vì sao:** cần auth ở node/runtime **trước khi app chạy**.  
**Đánh đổi:** secret phải đúng namespace/registry, node network/TLS hoạt động, token còn hạn.

### Tình huống E: cần hạn chế footprint Secret trong etcd

**Lựa chọn:** cân nhắc CSI external mount hoặc app fetch từ secret manager thay vì đồng bộ native Secret, nếu độ sẵn sàng/latency/chính sách hệ thống cho phép.  
**Vì sao:** có thể tránh thêm một bản sao dữ liệu bí mật trong Kubernetes API/etcd ở một số cấu hình.  
**Đánh đổi:** dữ liệu vẫn tồn tại tại runtime/node, identity/provider/network có thể trở thành dependency khi startup hoặc rotation; phải bảo vệ volume, log và quyền exec.

### Tình huống F: Secret quan trọng phải bất biến theo phiên bản phát hành

**Lựa chọn:** tên Secret có version và `immutable: true`, cập nhật Pod template tham chiếu Secret version mới theo pipeline.  
**Vì sao:** giảm cập nhật ngoài ý muốn, dễ truy vết revision.  
**Đánh đổi:** cần quản lý retention và cleanup Secret cũ, đảm bảo Pod được rollout; không để GC xóa Secret đang được Pod cũ dùng.

## 13. Checklist vận hành production

- **Nguồn và danh tính:** ai tạo credential, ai có quyền đọc/rotate, app identity ra sao, khi nào hết hạn?
- **Manifest:** Secret đúng namespace/type/key; không có plaintext hoặc base64 của bí mật thật trong Git không được bảo vệ.
- **Storage:** cluster đã bật cơ chế encryption at rest phù hợp; etcd backup và quyền truy cập node được bảo vệ.
- **RBAC:** `get/list/watch secrets`, tạo Pod, `pods/exec`, logs và quyền GitOps/controller đúng tối thiểu.
- **Workload:** chỉ mount key cần thiết, không tự mount ServiceAccount token nếu không dùng, hạn chế env/log leak.
- **Rotation:** phân biệt env snapshot, projected volume, subPath, immutable và khả năng reload của ứng dụng.
- **Registry:** imagePullSecret khác app credential; node có thể pull đúng image/digest.
- **Pipeline:** credential không xuất hiện trong command history, CI output, last-applied annotation, debug artifact hoặc container image.
- **External tool:** SOPS/Sealed Secrets/ESO/CSI được triển khai theo version và chính sách khả dụng; key/identity được backup và luân chuyển.
- **Đo lường:** có cảnh báo credential sắp hết hạn, sync lỗi, mount lỗi, auth 401/403, rollout bất thường.
- **Khôi phục:** có runbook revoke/rotate khi rò rỉ, diễn tập với dữ liệu thử nghiệm và kiểm tra audit trail.

## 14. Câu hỏi tự kiểm tra

**1. Vì sao `data.password` là base64 chưa đủ an toàn để commit lên Git?**  
Vì base64 có thể giải mã trực tiếp, không bảo vệ tính bí mật; người đọc Git/manifest sẽ lấy lại plaintext.

**2. `stringData` có được lưu dưới dạng plaintext trong API sau khi tạo Secret không?**  
`stringData` là trường write-only; API chuyển các chuỗi này thành bytes trong `data`. Nhưng manifest gốc hoặc log truyền plaintext vẫn có thể lộ.

**3. Khi cùng key có mặt ở `data` và `stringData`, giá trị nào thắng?**  
Giá trị từ `stringData` ghi đè `data` tương ứng trong quá trình lưu.

**4. Vì sao `stringData` có thể gây khó khăn với server-side apply?**  
Vì nó được chuyển sang `data` rồi không tồn tại như trường persisted, làm field ownership/reconcile không thuận lợi cho SSA.

**5. Secret có thể được Pod ở namespace khác tham chiếu trực tiếp qua `secretKeyRef` không?**  
Không. Secret là namespaced resource; Pod phải tham chiếu Secret trong namespace của chính mình.

**6. Tạo Secret bằng `kubectl create secret generic --from-file` có bảo đảm file nguồn an toàn không?**  
Không. File nguồn vẫn cần quản lý permission, lifecycle, backup và cơ chế thu hồi; chỉ tránh tự nhập/base64 thủ công.

**7. Cập nhật Secret thì biến môi trường của container đang chạy có đổi không?**  
Không tự đổi trong process đang chạy. Thường cần tạo lại container/Pod hoặc rollout Deployment.

**8. Secret mount bằng volume có nhận update không?**  
Volume Secret thông thường được kubelet cập nhật cuối cùng theo cơ chế đồng bộ; **mount qua `subPath` không tự cập nhật**.

**9. `imagePullSecrets` có tự trở thành biến môi trường trong Pod không?**  
Không. Nó phục vụ registry auth ở kubelet/runtime khi tải image, khác app credential trong env/volume.

**10. ESO đồng bộ external secret thành native Secret có loại bỏ nhu cầu RBAC/encryption-at-rest không?**  
Không. Native Secret vẫn tồn tại trong Kubernetes API/etcd và có thể bị đọc nếu quyền quá rộng.

**11. Vì sao người có quyền tạo Pod có thể gián tiếp đọc Secret dù không được `get secret` trực tiếp?**  
Họ có thể tạo Pod mount Secret cùng namespace rồi truy cập dữ liệu qua Pod, tùy quyền exec/log và admission policy. Cần xem cả quyền workload creation.

**12. Có thể patch `data` của Secret `immutable: true` để rotate không?**  
Không. Phải chuyển sang Secret mới hoặc có kế hoạch delete/recreate và tái tạo Pod; thao tác phải tính tới availability.

**13. Mất private key của Sealed Secrets controller có thể ảnh hưởng gì?**  
Các sealed manifests cũ có thể không được giải mã sau khi mất key; cần backup/restore và quy trình key rotation.

**14. `kubectl --dry-run=client` có che nội dung credential khỏi terminal không?**  
Không. Dry-run chỉ thay cách tạo/kiểm tra Kubernetes object; không phải công cụ che giấu plaintext khỏi người quan sát lệnh/output.

**15. Nên kiểm tra điều gì trước khi dùng rollout restart để cập nhật Secret env?**  
Đảm bảo Secret nguồn đã rotate, app chấp nhận credential mới, Deployment readiness/rolling update đủ capacity và rollback/overlap credential được chuẩn bị.

## 15. Bảng ghi nhớ và tài liệu tham khảo

| Nhu cầu | Trường/công cụ |
| --- | --- |
| Khai báo bytes dạng base64 | `Secret.data` |
| Khai báo chuỗi đầu vào | `Secret.stringData` |
| Kiểu dữ liệu Secret | `Secret.type` |
| Ngăn sửa dữ liệu Secret hiện có | `Secret.immutable` |
| Tạo Secret từ YAML | `kubectl create -f <FILE>` |
| Tạo Secret từ file | `kubectl create secret generic --from-file=...` |
| Tạo Secret từ env-file | `kubectl create secret generic --from-env-file=...` |
| Tạo TLS Secret | `kubectl create secret tls --cert=... --key=...` |
| Tạo registry pull Secret | `kubernetes.io/dockerconfigjson` và `imagePullSecrets` |
| Tiêu thụ một key trong env | `env[].valueFrom.secretKeyRef` |
| Tiêu thụ nhiều key trong env | `envFrom[].secretRef` |
| Tiêu thụ bằng file | `volumes[].secret` + `volumeMounts[]` |
| Luân chuyển env | Tạo lại Pod/rollout nếu cần |
| Secret không hiện trong Git plaintext | SOPS/Sealed Secrets hoặc external secret manager |
| Đồng bộ external store → native Secret | External Secrets Operator |
| Mount secret ngoài cluster vào Pod | Secrets Store CSI Driver/provider phù hợp |
| Xem metadata mà không in value | `kubectl describe secret <NAME>` |
| Chẩn đoán lỗi | `kubectl describe pod`, Events, controller/provider logs |

Tài liệu chính thức và tài liệu dự án để tra cú pháp theo phiên bản triển khai:

- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — `data`, `stringData`, Secret types và các lưu ý bảo mật.
- [Managing Secrets using kubectl](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-kubectl/) — tạo từ command line/file và chỉnh Secret.
- [Managing Secrets using configuration files](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-config-file/) — manifest Secret và cách khai báo giá trị.
- [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — đưa Secret vào Pod.
- [Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — mã hóa dữ liệu API/etcd.
- [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, phân quyền và bảo vệ secrets.
- [SOPS](https://github.com/getsops/sops) — công cụ mã hóa file cấu hình.
- [Sealed Secrets](https://github.com/bitnami-labs/sealed-secrets) — mã hóa bí mật để lưu vào Git.
- [External Secrets Operator](https://external-secrets.io/) — đồng bộ external secret provider.
- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — mount bí mật từ external secret stores.

**Kết luận:** `data` và `stringData` chỉ là **hai cách cung cấp bytes cho Kubernetes Secret**, không phải hai mức độ mã hóa bí mật. `data` dùng base64; `stringData` dùng plaintext đầu vào rồi được chuyển thành `data`; các công cụ như SOPS, Sealed Secrets, ESO và CSI giúp bảo vệ hoặc tách nguồn bí mật khỏi quy trình manifest theo những cách khác nhau. Vận hành an toàn phải kết hợp **quyền tối thiểu, mã hóa at rest, bảo vệ pipeline/Git, rotation có kiểm soát, khả năng reload của ứng dụng và giám sát truy cập**, thay vì tin rằng tạo một Secret object đã giải quyết xong bảo mật.
