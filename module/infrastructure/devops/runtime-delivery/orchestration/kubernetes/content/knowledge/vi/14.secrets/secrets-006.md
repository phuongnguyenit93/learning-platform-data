# Cập nhật, luân chuyển và thu hồi bí mật khi ứng dụng đang chạy

## Mục tiêu bài học

Trong một hệ thống Kubernetes, ứng dụng thường cần mật khẩu database, API token, chứng chỉ TLS hoặc credential của registry. Khi credential sắp hết hạn hoặc nghi bị lộ, người vận hành không chỉ cần sửa giá trị trong một Secret. Họ còn phải bảo đảm **workload đang chạy sử dụng được giá trị mới**, không làm gián đoạn traffic và **thu hồi được giá trị cũ tại nơi credential thực sự được kiểm tra**.

Ba hành động sau rất khác nhau:

1. **Cập nhật Secret:** thay đổi dữ liệu trong đối tượng `Secret` của Kubernetes.
2. **Luân chuyển credential (rotation):** cấp giá trị mới, làm ứng dụng chuyển sang dùng giá trị mới và xác minh hoạt động.
3. **Thu hồi (revocation):** làm giá trị cũ không còn được hệ thống đích chấp nhận, đồng thời xử lý phiên/kết nối còn hiệu lực theo chính sách.

**Secret được cập nhật không có nghĩa mọi container đã dùng credential mới. Secret bị xóa không có nghĩa credential cũ đã bị vô hiệu hóa.** Đây là ranh giới quan trọng nhất của bài.

Sau bài học, bạn có thể:

- Phân biệt Secret object, nguồn credential bên ngoài và cách Pod tiêu thụ Secret.
- Giải thích vì sao Secret qua **biến môi trường** không được cập nhật trong tiến trình đang chạy.
- Giải thích cách kubelet cập nhật **Secret volume**, độ trễ đồng bộ, cơ chế đọc lại tệp và bẫy `subPath`.
- Thiết kế chiến lược **có giai đoạn chồng lấp (overlap)** để chuyển credential mà giảm downtime.
- Biết khi nào cần rollout/restart Deployment, reload ứng dụng, làm mới connection pool hoặc cập nhật Service/Ingress.
- Phân biệt xóa key trong Secret, xóa Secret, rotate tại hệ thống đích và revoke token/session.
- Xử lý Secret có `immutable: true` theo chiến lược tên phiên bản và cập nhật Pod template.
- Áp dụng kiểm soát RBAC, audit, mã hóa at rest, giới hạn phạm vi và bảo vệ dữ liệu nhạy cảm trong log, shell và Git.
- Thực hành trên kind: đổi **giá trị giả**, quan sát env giữ snapshot, tệp volume được cập nhật và việc tái tạo Pod.
- Xây runbook rotation, rollback và xác minh thu hồi an toàn cho workload thực tế.

**Phạm vi học:** Bài thuộc chương **Secret** của module Kubernetes, liên hệ trực tiếp đến Pod, Deployment, Service, networking, lưu trữ, RBAC, autoscaling, rollout và troubleshooting theo nguyên tắc trạng thái mong muốn. Các ví dụ sử dụng **giá trị thử nghiệm không có quyền truy cập thực**. Không đưa credential thật vào tài liệu, Git, terminal history hay log.

## 1. Tình huống: đổi mật khẩu database mà không gián đoạn dịch vụ

Giả sử Deployment `orders-api` có ba replica, mỗi Pod kết nối tới database bằng mật khẩu lấy từ Kubernetes Secret:

```text
orders-api Deployment (3 replicas)
  ├── Pod A ---> DATABASE_PASSWORD
  ├── Pod B ---> DATABASE_PASSWORD
  └── Pod C ---> DATABASE_PASSWORD
                  |
                  v
       Secret orders-db-credential
                  |
                  v
         Database kiểm tra mật khẩu
```

Đội bảo mật yêu cầu đổi credential vì mật khẩu đã dùng quá lâu. Nếu người vận hành sửa `Secret.data.password` rồi lập tức vô hiệu hóa mật khẩu cũ, điều gì sẽ xảy ra?

- Nếu ứng dụng nhận mật khẩu qua **environment variable**, các process đang chạy vẫn giữ giá trị cũ.
- Nếu ứng dụng nhận qua **volume**, kubelet có thể cập nhật tệp sau một khoảng trễ, nhưng ứng dụng vẫn có thể **cache** mật khẩu cũ trong bộ nhớ.
- Nếu connection pool đã mở các phiên xác thực, chúng có thể tiếp tục hoạt động hoặc bị ngắt tùy chính sách của database; không thể suy ra chỉ từ Kubernetes.
- Một Pod mới được tạo trong lúc chuyển đổi có thể nhận credential mới và chạy tốt, trong khi Pod cũ nhận credential cũ và bắt đầu lỗi khi reconnect.

Vì vậy, trình tự rotation cần kiểm tra cả **Kubernetes**, **ứng dụng** và **hệ thống xác thực đích**.

### 1.1. Sơ đồ các lớp trạng thái

```mermaid
flowchart LR
    P["Hệ thống cấp credential<br/>Database, IdP, Vault, CA"] -->|"Cấp mới / vô hiệu hóa cũ"| T["Credential hợp lệ ở hệ thống đích"]
    P -->|"Đồng bộ giá trị"| S["Kubernetes Secret<br/>API server / etcd"]
    S --> K["kubelet trên Node"]
    K --> E["Env lúc container được tạo"]
    K --> V["Secret volume được đồng bộ"]
    E --> A["Ứng dụng / connection pool"]
    V --> A
    A -->|"Kết nối, xác thực"| T
```

Secret trong API server và credential hợp lệ tại database **không phải cùng một bản ghi**. Việc đồng bộ hoặc revoke giữa hai hệ thống có thể diễn ra qua automation nhưng phải có cơ chế cụ thể, không tự phát sinh chỉ nhờ sửa một Secret.

## 2. Ôn lại Secret đúng mức cần thiết cho rotation

Kubernetes `Secret` là đối tượng **namespaced** chứa dữ liệu có thể được ứng dụng sử dụng để xác thực hoặc bảo vệ giao tiếp. Những loại thường gặp:

| Kiểu Secret | Thường chứa gì? | Cần lưu ý khi rotation |
|---|---|---|
| `Opaque` | Password, API token hoặc chuỗi cấu hình nhạy cảm do ứng dụng định nghĩa | Secret và hệ thống xác thực bên ngoài cần được chuyển đồng bộ |
| `kubernetes.io/tls` | Các khóa `tls.crt` và `tls.key` | Phải quản lý cặp cert/key, chain, thời hạn và cơ chế reload của consumer |
| `kubernetes.io/dockerconfigjson` | Registry auth cho image pull | Kubelet dùng khi pull image; khác credential process đang chạy |
| Secret dùng cho token ServiceAccount kiểu cũ | Token Kubernetes API lâu sống theo cơ chế legacy | Không tự chỉnh dữ liệu để “rotate”; ưu tiên projected token ngắn hạn khi phù hợp |

### 2.1. data và stringData

Secret Opaque có thể khai báo:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: sample-credential
  namespace: secret-rotation-lab
type: Opaque
stringData:
  app-password: "demo-only-v1"
```

Đây là **giá trị minh họa công khai**, không phải mật khẩu an toàn. `stringData` giúp viết chuỗi không cần tự base64, còn API server lưu các byte tương ứng trong `data`. `stringData` là đầu vào tiện dụng, không được phản hồi như một nơi lưu trữ plaintext riêng.

Nếu sử dụng `data`:

```yaml
type: Opaque
data:
  app-password: ZGVtby1vbmx5LXYx
```

Chuỗi trên chỉ là **base64 của `demo-only-v1`**, không phải mã hóa. Người có quyền đọc dữ liệu có thể giải mã. **Không lưu Secret thật vào Git dưới dạng base64 với giả định nó đã được bảo mật.**

`stringData` không phù hợp tốt với một số quy trình **server-side apply**; với production, nên dùng quy trình quản lý Secret/field ownership đã được kiểm thử hoặc controller đồng bộ từ nguồn bảo mật. Trong bài lab ta chỉ dùng giá trị giả để minh họa.

### 2.2. Secret không tự được mã hóa at rest trong mọi cluster

Kubernetes truyền API qua TLS trong cấu hình đúng, nhưng việc **mã hóa dữ liệu Secret lưu trong etcd** phụ thuộc thiết lập *encryption at rest* của cluster và nhà cung cấp. Không mặc định Secret đã an toàn chỉ vì có tên “Secret”. Cần:

- Bật và kiểm tra encryption at rest, bảo vệ khóa mã hóa/KMS.
- Bảo vệ backup etcd, snapshot, audit log và quyền quản trị control plane.
- Giới hạn RBAC `get/list/watch secrets`, quyền tạo Pod và quyền exec.
- Cân nhắc hệ thống quản lý Secret chuyên biệt khi cần rotation, audit và lease.
- Giữ giá trị nhạy cảm khỏi log, CI output, câu lệnh shell và repo.

### 2.3. Phạm vi namespace và khóa

Pod tham chiếu Secret trong **cùng namespace**. Ví dụ:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credential
        key: password
```

Container không thể dùng `secretKeyRef.name` để trỏ trực tiếp Secret khác namespace bằng một tên có dấu chấm. Nếu cần cung cấp credential cho nhiều namespace, thiết kế đồng bộ/phân quyền rõ ràng; không tạo một Secret toàn cluster bằng cách suy diễn sai phạm vi.

## 3. Cập nhật qua biến môi trường: snapshot lúc tạo container

Kubernetes có thể truyền dữ liệu Secret vào process qua `env.valueFrom.secretKeyRef`:

```yaml
containers:
  - name: api
    image: example.invalid/orders-api:1.0
    env:
      - name: DATABASE_PASSWORD
        valueFrom:
          secretKeyRef:
            name: orders-db-credential
            key: password
```

Image `example.invalid` chỉ là placeholder. Khi container được tạo, kubelet cung cấp giá trị Secret vào environment. Sau đó:

1. Operator cập nhật `Secret.data.password`.
2. API server chấp nhận version mới của Secret.
3. **Biến môi trường của process đang chạy không tự đổi**.
4. Ứng dụng tiếp tục dùng giá trị đã có khi khởi chạy, trừ khi nó có nguồn cấu hình khác.
5. Container mới được tạo sau khi kubelet quan sát Secret mới có thể nhận giá trị mới.

Đây là lý do đổi Secret **không tự kích hoạt rolling update** của Deployment. Secret là đối tượng riêng; Pod template của Deployment không thay đổi chỉ vì dữ liệu Secret đổi.

### 3.1. envFrom cũng là snapshot

```yaml
envFrom:
  - secretRef:
      name: orders-db-credential
```

`envFrom` đưa các khóa hợp lệ thành biến môi trường khi container được tạo. Nó cũng **không tự cập nhật process đang chạy**. Tên khóa không hợp lệ làm tên biến môi trường có thể bị bỏ qua, với sự kiện cảnh báo theo điều kiện tương ứng. Cần kiểm tra cách đặt tên key và tránh vô tình tiêm quá nhiều thông tin.

### 3.2. Cách chuyển sang Secret mới khi ứng dụng dùng env

Với Deployment, cách thường dùng là **tạo rollout Pod mới sau khi credential mới được chấp nhận**:

```bash
# Giả định đã xác minh context/namespace và credential mới đã sẵn sàng.
kubectl --context <LAB_OR_APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout restart deployment/<DEPLOYMENT_NAME>

kubectl --context <LAB_OR_APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout status deployment/<DEPLOYMENT_NAME> --timeout=300s
```

Các placeholder phải được thay bằng giá trị đã xác minh. **Không chạy lệnh restart production chỉ vì đọc bài.** Rollout tạo Pod mới theo strategy và điều kiện readiness. Nếu có nhiều replica cùng Service, nên thiết kế `maxUnavailable`/`maxSurge` và readiness phù hợp để tránh downtime.

Một số controller/công cụ có thể thay đổi annotation checksum của Pod template để kích hoạt rollout khi Secret thay đổi. Đây là hành vi của công cụ hoặc template được cấu hình, **không phải phản ứng mặc định của Deployment khi Secret.data đổi**.

### 3.3. Vì sao restart container và rollback không đơn giản?

Trong Pod của Deployment, nếu container restart sau crash, kubelet có thể xây môi trường mới từ Secret hiện hành; nhưng dựa vào crash để ép làm mới credential là thiết kế nguy hiểm. Hãy chủ động rollout có kiểm soát khi cần.

`kubectl rollout undo deployment/...` khôi phục **revision Pod template**, không tự:

- Hoàn nguyên nội dung Secret đã cập nhật.
- Khôi phục credential cũ đã bị database vô hiệu hóa.
- Khôi phục session/transaction đã mất.

Vì thế rollback của Pod template và rollback của credential phải được lập kế hoạch **riêng nhưng phối hợp**.

## 4. Cập nhật qua Secret volume: kubelet cập nhật tệp, ứng dụng phải đọc lại

Một container có thể mount Secret dưới dạng volume:

```yaml
spec:
  containers:
    - name: api
      image: example.invalid/orders-api:1.0
      volumeMounts:
        - name: credentials
          mountPath: /etc/app-credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: orders-db-credential
```

Giả sử Secret có key `password`, trong container thường có tệp `/etc/app-credentials/password`. Mỗi key được chọn có thể trở thành tệp được quản lý bởi kubelet.

**Khác env**, khi một Secret volume thông thường tham chiếu Secret có thể cập nhật, kubelet có thể đồng bộ dữ liệu mới vào volume sau khi Secret được chỉnh.

### 4.1. Cập nhật không đồng bộ

Trình tự:

```text
T0  Secret password = v1
    Container đọc /etc/app-credentials/password -> v1

T1  API server nhận Secret password = v2

T2  kubelet quan sát thay đổi qua cơ chế theo dõi/cache/sync

T3  Tệp trong Secret volume được làm mới -> v2

T4  Ứng dụng mở lại tệp và đọc được v2
```

Không có cam kết mặc định “API update thành công thì mọi Pod đọc v2 ngay lập tức”. Độ trễ phụ thuộc chu kỳ đồng bộ kubelet và chiến lược phát hiện thay đổi (ví dụ Watch, TTL cache, polling), Node/network và cách ứng dụng đọc file. **Ứng dụng phải chấp nhận khoảng thời gian các replica dùng hai phiên bản credential khác nhau.**

### 4.2. Atomic writer, symlink và file descriptor cũ

Kubernetes thường triển khai cập nhật nội dung projected/Secret volume bằng cơ chế quản lý tệp và liên kết, để công bố một phiên bản nội dung mới. Một ứng dụng:

- Mỗi lần cần giá trị đều **mở lại đường dẫn tệp**: có thể nhận dữ liệu mới sau khi kubelet đồng bộ.
- Mở tệp một lần và giữ file descriptor mãi: có thể tiếp tục đọc nội dung cũ.
- Chỉ theo dõi một inode cũ bằng file watcher: có thể bỏ lỡ thay đổi do cách volume thay thế symlink/directory.
- Đọc lại đường dẫn định kỳ hoặc theo dõi đúng thay đổi thư mục: thường đáng tin cậy hơn, nhưng cần kiểm thử theo runtime.

**Tệp mới không có nghĩa connection pool tự mở lại.** Một Java service có thể đọc mật khẩu từ tệp lúc startup rồi lưu vào datasource; cho dù tệp đổi, datasource vẫn dùng giá trị cũ cho đến khi ứng dụng reload và tạo kết nối mới.

### 4.3. Bẫy subPath

Nếu mount một **tệp riêng** qua `subPath`:

```yaml
volumeMounts:
  - name: credentials
    mountPath: /app/config/password
    subPath: password
    readOnly: true
```

container **không nhận cập nhật Secret volume thông qua subPath** theo cơ chế thông thường. Nếu cần cập nhật động, mount cả thư mục Secret volume (ví dụ `/etc/app-credentials`) rồi đọc file bên trong.

Đừng thử sửa quyền hay xóa symlink trong container để “ép” đồng bộ: Secret volume do kubelet quản lý, được mount read-only theo cơ chế thích hợp.

### 4.4. Cách đọc lại từ ứng dụng

Một phương án an toàn:

1. Ứng dụng đọc Secret file vào cấu hình hiện tại.
2. Khi nhận tín hiệu reload hoặc phát hiện file đổi, mở **lại path**.
3. Validate giá trị mới (cú pháp, chứng chỉ/khóa hoặc thử xác thực với endpoint an toàn).
4. Tạo connection pool/certificate context mới.
5. Chuyển traffic dần sang cấu hình mới; giữ pool cũ đủ lâu để hoàn tất request phù hợp.
6. Giải phóng tài nguyên cũ, ghi metric rotation **không chứa bí mật**.

Không nên lập trình ứng dụng log toàn bộ nội dung file để chứng minh nó đã reload. Hãy quan sát version/timestamp hoặc kết quả kiểm tra xác thực không tiết lộ credential.

### 4.5. So sánh env và volume

| Tiêu chí | Secret qua env/secretKeyRef | Secret qua volume |
|---|---|---|
| Cách ứng dụng đọc | `System.getenv` hoặc environment process | Đọc file qua path mount |
| Khi Secret object đổi | Process đang chạy **không tự nhận giá trị mới** | Kubelet có thể cập nhật file sau độ trễ |
| Cần rollout để ứng dụng đổi credential? | Thường **có** nếu không có nguồn khác | Không nhất thiết, **nếu** ứng dụng thật sự reload file |
| Ứng dụng có thể cache giá trị cũ? | Có, chính env là snapshot | Có, nếu không mở lại file/connection |
| Bị `subPath` ngăn cập nhật? | Không liên quan | Có, khi mount qua subPath |
| Nếu Secret/key không tồn tại lúc start? | Container có thể không khởi động, trừ cấu hình optional phù hợp | Volume có thể không mount và Pod bị chặn, trừ optional phù hợp |
| Có phải rotation credential tại hệ thống đích? | Không | Không |

## 5. Luân chuyển an toàn: cấp mới → chuyển consumer → thu hồi cũ

Trong hệ thống production có yêu cầu tính sẵn sàng cao, hãy suy nghĩ theo **hai phiên bản credential có thể cùng hợp lệ trong một khoảng chuyển tiếp**, nếu nhà cung cấp dịch vụ đích hỗ trợ.

```mermaid
sequenceDiagram
    participant OP as Người vận hành / Automation
    participant ID as Database / IdP / Secret Manager
    participant K as Kubernetes Secret
    participant A as Application replicas
    OP->>ID: Tạo credential v2, giữ v1 hợp lệ
    ID-->>OP: v2 đã có thể xác thực
    OP->>K: Đồng bộ giá trị v2
    OP->>A: Rollout Pod mới hoặc reload file
    A->>ID: Thử xác thực bằng v2
    ID-->>A: Thành công
    OP->>A: Xác minh toàn bộ replica đã chuyển
    OP->>ID: Thu hồi v1 sau cửa sổ chuyển tiếp
    ID-->>OP: v1 không còn được chấp nhận
    OP->>A: Giám sát reconnect/error/traffic
```

### 5.1. Bước 0 — Kiểm kê consumer và phụ thuộc

Trước khi rotate:

- Secret đang được Pod/Deployment/Job/StatefulSet nào tham chiếu?
- Consumer đọc qua env, volume, file do CSI driver cung cấp hay controller riêng?
- Ứng dụng đọc một lần lúc startup hay hỗ trợ hot reload?
- Có connection pool, cache token, worker queue hoặc session dài không?
- Secret đang là nguồn chính hay được controller đồng bộ từ một vault/secret manager?
- Có Job chỉ chạy định kỳ, Pod scale về 0 hoặc môi trường DR có thể còn dùng credential cũ?
- Có consumer ngoài Kubernetes sử dụng cùng tài khoản?
- Có cơ chế quan sát số kết nối còn dùng v1 hoặc ít nhất chứng minh mọi consumer đã chuyển?

Không thể an toàn thu hồi credential cũ nếu chưa biết ai đang dùng nó.

### 5.2. Bước 1 — Cấp credential mới tại nơi xác thực

Ví dụ DB hỗ trợ nhiều tài khoản cùng quyền tối thiểu: tạo tài khoản `orders_app_v2` với quyền phù hợp trong khi `orders_app_v1` vẫn hoạt động. Với API token, tạo token mới trong IdP/secret manager. Với chứng chỉ, cấp chứng chỉ mới đúng SAN/chain/expiry và có private key tương ứng.

**Không phải hệ thống nào cũng cho hai mật khẩu cùng hợp lệ cho một tài khoản.** Nếu không hỗ trợ overlap, có thể dùng hai account/token hoặc phải lập lịch downtime/điều phối chuyển đổi chặt chẽ. Không giả định có thể đồng thời giữ v1 và v2 nếu provider không cho phép.

### 5.3. Bước 2 — Phân phối v2 tới Kubernetes

Đồng bộ Secret mới theo quy trình kiểm soát truy cập. Không paste token thật lên dòng lệnh với `--from-literal` vì có thể để lại dấu vết trong shell history, process arguments và CI log. Ưu tiên nguồn cung cấp bí mật an toàn, file tạm được bảo vệ hoặc controller quản lý Secret đã được kiểm thử.

Nếu dùng External Secrets Operator, Secrets Store CSI Driver hoặc giải pháp tương tự, **xem cơ chế đồng bộ thực tế của từng controller/driver**. Không mặc định việc kho bí mật bên ngoài đổi sẽ đồng thời update Kubernetes Secret, volume và ứng dụng tức thì.

### 5.4. Bước 3 — Chuyển consumer và kiểm chứng

Với env: kích hoạt rollout có kiểm soát, bảo đảm các Pod mới Ready trước khi loại Pod cũ, xem image digest, rollout status và error rate.

Với volume: chờ kubelet cập nhật, ứng dụng reload file và xác thực thật sự qua v2; kiểm tra cả connection mới lẫn connection pool cũ. Với StatefulSet, phải xét thứ tự update/quorum; với Job đang chạy, phải cân nhắc retry và checkpoint.

### 5.5. Bước 4 — Thu hồi v1 tại nguồn cấp

Khi đã xác minh consumer chuyển hoàn toàn và cửa sổ rollback được cân nhắc, vô hiệu hóa v1 trong **database/IdP/CA/registry** theo cách phù hợp. Việc chỉ xóa v1 khỏi Kubernetes Secret không thu hồi quyền truy cập của bản sao đã nằm trong process, log, file copy hoặc client bên ngoài.

Khi revoke, cần xét **session đang tồn tại**: một số DB/token có hiệu lực trên kết nối đã xác thực tới khi reconnect, hết hạn hoặc bị người quản trị ngắt. Chính sách thu hồi session phải được xác nhận với hệ thống đích.

### 5.6. Bước 5 — Giám sát và đóng đợt rotation

Sau thu hồi:

- Xác minh tỉ lệ xác thực thành công và lượng lỗi 401/403 hoặc authentication failure.
- Xem retry, connection pool churn, readiness và Service endpoints.
- Xác nhận cả Pod dự phòng, Job theo lịch và consumer ngoài cluster không còn dùng v1.
- Kiểm tra thông tin credential cũ đã được loại khỏi nguồn cấu hình đúng theo chính sách.
- Ghi audit: người duyệt, phiên bản credential, thời điểm cấp/chuyển/revoke và kết quả, **không ghi chính giá trị bí mật**.

Nếu bị nghi lộ credential, phản ứng có thể cần ưu tiên revoke tức thời hơn zero downtime. Đó là tình huống ứng cứu sự cố, không áp dụng máy móc phương án overlap cho một credential đã bị xâm phạm.

## 6. Thu hồi: xóa Secret có thực sự vô hiệu hóa quyền truy cập không?

**Không.** Secret là **bản sao dữ liệu được Kubernetes quản lý**, không mặc định là máy chủ cấp phép hoặc bộ phận xác thực của database, SaaS API, CA hay registry.

### 6.1. Phân biệt bốn thao tác

| Thao tác | Điều thay đổi | Điều không tự xảy ra |
|---|---|---|
| Sửa giá trị `Secret.data.password` | Phiên bản dữ liệu Secret ở API server thay đổi | Process dùng env không tự đổi; database chưa chắc đã chấp nhận giá trị mới |
| Xóa một key của Secret | Key không còn trong Secret object sau cập nhật | Client đã đọc hoặc cache key không tự quên |
| Xóa toàn bộ Secret object | Object không còn được API server phục vụ như cũ | Token/password ở provider không tự bị revoke; session đang mở không tự chấm dứt |
| Revoke token/credential tại provider | Provider không còn chấp nhận credential theo chính sách | Secret trong Kubernetes có thể vẫn chứa bản sao; app có thể tiếp tục thử credential cũ |

Một ứng dụng dùng `env.valueFrom.secretKeyRef` đã nhận token lúc startup; sau khi xóa Secret khỏi cluster, **chuỗi token trong bộ nhớ process vẫn có thể tồn tại**. Nếu provider vẫn chấp nhận token đó, quyền truy cập vẫn còn.

### 6.2. Xóa Secret trong lúc Pod đang chạy

Hệ quả có thể khác nhau theo cách tiêu thụ:

- **Env:** giá trị đã tiêm vào process không bị Kubernetes thu hồi khỏi environment của process đang chạy.
- **Volume:** trạng thái mount/file trong Pod đang tồn tại có thể không phản ánh việc xóa ngay lập tức; đừng dùng việc xóa Secret làm tín hiệu thu hồi tức thời. Pod mới hoặc lần tạo container cần tham chiếu bắt buộc có thể không khởi chạy được nếu Secret không còn.
- **Ứng dụng cache:** bản sao trong RAM, connection pool hoặc file đã được copy ra chỗ khác không bị xóa tự động.
- **Client ngoài cluster:** không bị ảnh hưởng bởi Kubernetes Secret deletion.

Do đó, **thu hồi có hiệu lực** phải được đo bằng phản ứng của **hệ thống xác thực đích**, không phải chỉ bằng `kubectl get secret` trả `NotFound`.

### 6.3. Vô hiệu hóa credential và phiên còn sống

Các cơ chế thường khác nhau:

| Nguồn credential | Thu hồi như thế nào? | Câu hỏi vận hành |
|---|---|---|
| Database account | Đổi password, vô hiệu hóa tài khoản hoặc thu quyền theo cơ chế DB | Connection đã xác thực còn sống đến khi nào? Có cần terminate session? |
| API token trong IdP/SaaS | Revoke token/credential theo API quản trị | Access token đã phát hành có hết hạn riêng? Refresh token có còn giá trị? |
| TLS private key/certificate | Cấp cert mới, thay trust/identity, revoke cert nếu hệ sinh thái hỗ trợ và client kiểm tra revocation | Client có thực sự kiểm tra CRL/OCSP? Có cần cập nhật trust store? |
| Registry robot token | Revoke token tại registry | Pod đang chạy không cần pull lại, nhưng Pod mới/Node mới có thể cần credential mới |
| Credential có lease | Thu hồi lease hoặc để hết TTL theo policy | App có tự renew/reload trước khi hết hạn không? |

**Không đồng nhất “mật khẩu cũ không đăng nhập mới được” với “mọi kết nối cũ đã bị đóng”.** Đây là vấn đề semantics của hệ thống đích.

### 6.4. Thay khóa sau khi bị lộ: ưu tiên containment

Với credential có dấu hiệu bị đánh cắp:

1. Đánh giá phạm vi ảnh hưởng và quyền của credential.
2. Kích hoạt quy trình incident response của tổ chức.
3. Thu hồi hoặc giới hạn credential bị lộ tại hệ thống đích theo mức độ khẩn cấp.
4. Cấp credential mới có phạm vi tối thiểu.
5. Đồng bộ vào ứng dụng và xác minh.
6. Tìm bản sao bị lộ ở CI logs, repo, ticket, audit, backup, image layer.
7. Kiểm tra hành vi truy cập bất thường trước và sau thời điểm revoke.

Trong tình huống bị xâm phạm, **an ninh có thể phải ưu tiên hơn tính liên tục**. Không kéo dài cửa sổ hai credential cùng hợp lệ chỉ vì muốn rollout “đẹp” khi v1 đã không còn đáng tin.

## 7. Rotation theo loại ứng dụng: không có một công thức cho tất cả

### 7.1. API stateless trong Deployment

Đây là tình huống dễ tổ chức zero/low downtime hơn:

- Ít nhất hai replica Ready, `readinessProbe` kiểm tra khả năng phục vụ cần thiết.
- RollingUpdate có cấu hình `maxUnavailable`/`maxSurge` phù hợp capacity.
- Tạo credential v2 trước khi rollout.
- Pod mới nhận v2 và được xác nhận kết nối/Ready trước khi Pod cũ bị loại.
- Sau khi tất cả replica chuyển, revoke v1 với khả năng quan sát lỗi.

Ví dụ **trích Deployment** để mô tả Pod template:

```yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: api
          image: example.invalid/orders-api:2.0
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credential
                  key: password
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

Đây **không phải manifest hoàn chỉnh**; image là placeholder và ứng dụng cần thật sự có endpoint `/ready`. `maxUnavailable: 0` không bảo đảm zero downtime nếu cả cluster thiếu capacity, proxy gửi traffic sai hoặc ứng dụng đóng request không an toàn; đó chỉ là một thành phần của chiến lược.

### 7.2. StatefulSet có dữ liệu

Với database/cache/queue chạy trong StatefulSet, rollout thường thay Pod theo **ordinal có thứ tự**, chịu ảnh hưởng quorum, PVC attach/detach và protocol replication. Không tùy tiện gọi:

```bash
# Chỉ minh họa loại lệnh; KHÔNG chạy trên database production khi chưa có runbook.
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout restart statefulset/<STATEFULSET_NAME>
```

Trước khi thay đổi phải biết primary/leader hiện tại, khả năng failover, replication lag, backup, khoảng downtime chấp nhận được và chiến lược roll theo ứng dụng. **Kubernetes không tự bảo đảm DB quorum khi Secret xoay vòng.**

### 7.3. Job và CronJob đang/chưa chạy

Job thường có thời gian hữu hạn:

- Job **chưa được tạo** hoặc Pod **chưa khởi chạy** có thể dùng credential mới khi tạo container.
- Job **đang chạy qua env** tiếp tục giữ credential cũ; nếu revoke v1 giữa chừng, request mới có thể lỗi.
- Job **dùng Secret volume** có thể đọc file mới, nhưng logic batch phải hỗ trợ reconnect/reload và checkpoint.
- CronJob có thể tạo các Job mới sau rotation; phải kiểm tra cả **Job cũ còn chạy** và lịch Job kế tiếp.

Không xóa Job dài hạn chỉ để ép nhận Secret mới khi chưa biết trạng thái xử lý bên ngoài. Có thể cần suspend lịch mới, hoàn tất/cancel các Job cũ có kiểm soát, rồi tiếp tục khi v2 đã sẵn sàng.

### 7.4. Ingress TLS và service-to-service TLS

Secret loại `kubernetes.io/tls` thường có:

```yaml
type: kubernetes.io/tls
data:
  tls.crt: <BASE64_CERTIFICATE_BYTES>
  tls.key: <BASE64_PRIVATE_KEY_BYTES>
```

Đoạn trên là placeholder giải thích cấu trúc, không phải Secret triển khai được. Rotation TLS cần:

1. Chứng chỉ mới đúng tên miền/SAN và chain.
2. Private key khớp certificate, quản lý bảo mật khi cấp và lưu.
3. Consumer như Ingress controller, web server, proxy hoặc Java runtime **thực sự reload** cert/key.
4. Kiểm tra handshake TLS từ client, SNI, đường chứng chỉ tin cậy, hạn sử dụng và kết nối mới.
5. Thu hồi chứng chỉ/khóa cũ khi cần; cân nhắc khả năng thực tế của CRL/OCSP và cache trust phía client.

**Ingress controller khác nhau có hành vi reload khác nhau.** Việc Kubernetes Secret `tls.crt` đổi không cho phép khẳng định mọi Pod ứng dụng phải restart, cũng không bảo đảm controller đã nạp chứng chỉ mới ngay. Kiểm tra tài liệu/metric/handshake của controller được dùng.

### 7.5. imagePullSecrets cho registry

`imagePullSecrets` phục vụ **kéo image**, không phải biến môi trường của ứng dụng:

```yaml
spec:
  imagePullSecrets:
    - name: private-registry-credential
```

Sau khi registry credential xoay vòng, các Pod đang chạy bằng image đã tải có thể không cần pull lại ngay. Lỗi chỉ xuất hiện lúc Pod mới cần pull image (đặc biệt trên Node mới hoặc khi image chưa có trong cache). Cần thử một lần **pull thật sự** bằng credential mới trong cluster lab/staging, không chỉ dựa vào việc Pod cũ vẫn Running.

### 7.6. ServiceAccount token được projected

Credential để ứng dụng gọi Kubernetes API qua ServiceAccount hiện đại thường nên dùng **projected, short-lived tokens** cấp qua cơ chế TokenRequest và được kubelet làm mới theo vòng đời. Chúng không nên bị xử lý như một `Opaque Secret` thủ công cần định kỳ sửa `data.token`.

Ứng dụng có thể phải **đọc lại token từ file** khi token thay đổi; client library hỗ trợ tự làm mới tùy implementation. Token legacy lâu sống gắn với Secret có rủi ro và quy trình thu hồi khác. Khi cần hạn chế quyền, ưu tiên RBAC tối thiểu và cơ chế token ngắn hạn, không sao chép token ServiceAccount vào Secret Opaque để tiện.

## 8. Secret immutable và chiến lược phiên bản

Kubernetes cho phép khai báo:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: db-credential-v1
  namespace: example
immutable: true
type: Opaque
stringData:
  password: "demo-only-v1"
```

`immutable: true` ngăn thay đổi dữ liệu của Secret sau khi tạo. Nó có lợi cho trường hợp muốn chống cập nhật ngoài ý muốn hoặc tối ưu việc theo dõi Secret ở quy mô lớn. Nhưng **Secret immutable không thể được dùng như Secret mutable để sửa data ngay tại chỗ**; tính bất biến cũng không thể đơn giản đảo ngược bằng cập nhật cùng object.

### 8.1. Rotation bằng tên Secret theo phiên bản

Thay vì sửa `db-credential-v1`:

1. Tạo `db-credential-v2` với credential mới tại cùng namespace.
2. Đảm bảo provider đích đã chấp nhận v2.
3. Cập nhật Pod template tham chiếu tên `db-credential-v2`.
4. Rollout theo chiến lược và xác minh replica mới.
5. Thu hồi v1 tại provider sau khi mọi consumer đã chuyển.
6. Dọn Secret v1 sau khi xác minh không còn consumer và theo quy định retention.

Ví dụ trích Pod template:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: db-credential-v2
        key: password
```

Điểm mạnh của cách này là Pod template thực sự **thay đổi tên Secret**, nên Deployment/StatefulSet controller có thể tạo revision Pod mới theo cơ chế rollout. Nó cũng giúp audit “phiên bản consumer nào tham chiếu Secret nào” rõ hơn.

### 8.2. Vì sao không xóa rồi tạo lại Secret immutable cùng tên?

Xóa và tạo lại Secret tên cũ không bảo đảm mọi Pod đang chạy lập tức nhận nội dung mới. Kubelet và volume của Pod hiện hữu có thể giữ bản cũ theo vòng đời của chúng; người vận hành dễ tạo trạng thái không nhất quán hoặc Pod mới Pending khi Secret chưa kịp được tạo lại.

Đối với rotation có kiểm soát, **tên phiên bản mới + cập nhật tham chiếu + rollout** thường minh bạch hơn. Đừng xóa Secret immutable đang được workload quan trọng tham chiếu chỉ để vượt qua `immutable: true`.

### 8.3. So sánh cập nhật tại chỗ và versioned Secret

| Thiết kế | Ưu điểm | Rủi ro/cần kiểm soát |
|---|---|---|
| Một Secret mutable giữ nguyên tên | Ít thay đổi PodSpec, phù hợp ứng dụng volume hot reload | Env không tự đổi; cập nhật bất đồng bộ giữa các Node; khó nhận biết phiên bản theo tên |
| Secret mới `-v2`, cập nhật tham chiếu | Rollout rõ ràng, audit và rollback tham chiếu dễ hơn | Cần quản lý nhiều object, dọn bản cũ, đồng bộ với provider |
| Secret immutable | Chống thay đổi data ngoài ý muốn, hữu ích ở quy mô lớn | Không thể sửa tại chỗ; cần tạo object mới và thay consumer |
| Controller đồng bộ từ secret manager | Quản trị tập trung, có thể cấp credential động/lease | Phụ thuộc sync/reconcile và semantics của consumer; không tự đồng nghĩa app reload |

## 9. Quyền truy cập Secret: không chỉ RBAC get secrets

Một số đội ngũ chỉ khóa quyền `get secrets` rồi cho rằng người khác không thể đọc nội dung. Điều đó **chưa đủ** nếu người dùng vẫn có thể tạo Pod hoặc thực thi process trong Pod có quyền truy cập Secret.

### 9.1. Những quyền đặc biệt nhạy cảm

| Quyền/khả năng | Vì sao cần thận trọng? |
|---|---|
| `get` Secret | Đọc nội dung Secret trực tiếp nếu được cấp |
| `list/watch secrets` | Có thể làm lộ nhiều Secret trong namespace; watch/list không nên cấp bừa |
| `create pods` | Có thể tạo Pod mount hoặc đưa Secret cùng namespace vào env, rồi đọc trong container theo chính sách cluster |
| `pods/exec` | Có thể vào Pod đang chạy và đọc file/env của tiến trình phù hợp quyền OS |
| Sửa Deployment/StatefulSet Pod template | Có thể điều khiển container đọc và gửi Secret đi |
| Chỉnh admission, webhook hoặc controller quản lý credential | Có thể làm thay đổi luồng phân phối hoặc truy cập dữ liệu |
| Truy cập backup etcd hoặc quyền quản trị Node | Có thể tiếp cận dữ liệu Secret theo đường ngoài RBAC thông thường |

Tùy cluster, admission policy, Pod Security Admission, isolation, cấu hình Node và namespace có thể giảm rủi ro, nhưng **người có quyền tạo Pod trong namespace thường có khả năng sử dụng Secret namespace đó** ngay cả khi không có quyền `get Secret` trực tiếp.

### 9.2. Thiết kế quyền tối thiểu

- Phân tách namespace theo môi trường/nhóm sở hữu và mức nhạy cảm.
- Giới hạn quyền `get/list/watch secrets`, `pods/exec` và quyền sửa Pod template.
- Với service cần đọc một Secret cụ thể qua API, cân nhắc ràng buộc `resourceNames` cho thao tác hỗ trợ và không mặc định cấp `list/watch` toàn namespace.
- Không dùng ServiceAccount cluster-admin cho ứng dụng chỉ cần gọi database.
- Tắt tự mount API token với Pod không cần Kubernetes API: `automountServiceAccountToken: false`.
- Bật audit/giám sát truy cập theo chính sách; bảo vệ chính audit log khỏi chứa payload nhạy cảm.
- Kiểm tra admission, NetworkPolicy, filesystem permissions và secret manager; không giả định một biện pháp đơn lẻ đủ.

### 9.3. Không in Secret trong lệnh chẩn đoán

Các lệnh như:

```bash
# KHÔNG dùng với Secret thật nếu output có thể được ghi vào terminal/log/ticket.
kubectl get secret <NAME> -o yaml
```

có thể đưa dữ liệu base64 lên màn hình; **base64 dễ giải mã**. Tương tự, `kubectl diff` hoặc `kubectl apply --dry-run=server -o yaml` với Secret có thể làm lộ nội dung vào hệ thống lưu log. Các ví dụ chứa credential qua `--from-literal` có thể lưu dấu trong shell history/command arguments.

Với chẩn đoán bình thường, ưu tiên chỉ xem metadata không nhạy cảm hoặc tên key/kích thước khi được phép:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe secret <SECRET_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get secret <SECRET_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

`kubectl describe secret` thông thường không in giá trị Secret data nhưng **metadata label/annotation có thể chứa thông tin nhạy cảm nếu nhóm vận hành đã cấu hình sai**. Không copy nguyên output ra ticket công khai mà chưa kiểm tra.

### 9.4. Một phiên bản Secret có thể đã rò rỉ theo nhiều đường

Nếu token được đưa vào env, process có thể bị lộ qua dump/debug, môi trường tiến trình hoặc mã ứng dụng tự in. Nếu mount qua volume, process có quyền đọc tệp; một người có quyền exec trong container có thể đọc theo permission OS. Secret cũng có thể bị lộ qua:

- Manifest Git/CI artifact và annotation chứa last-applied configuration.
- `kubectl get -o yaml` được copy vào ticket.
- Log của app, exception stack trace hoặc debug HTTP payload.
- Container image layer do vô tình `COPY` file bí mật khi build.
- Backup, snapshot hoặc hệ thống thu thập audit.

Rotation xong mà nguồn rò rỉ vẫn tồn tại thì credential v2 cũng có nguy cơ bị lộ. **Xử lý đường rò rỉ cùng với việc thu hồi v1.**

## 10. Lab: cập nhật Secret khi Pod vẫn chạy

Mục tiêu lab là chứng minh **ba kết quả khác nhau của cùng một lần cập nhật Secret**:

1. Container `env-reader` vẫn nhận `demo-only-v1` qua biến môi trường.
2. Container `volume-reader` có thể đọc `demo-only-v2` từ tệp sau khi kubelet đồng bộ.
3. Container `subpath-reader` thường tiếp tục nhìn `demo-only-v1` trong mount qua `subPath`.

Sau đó ta **tái tạo Pod lab** và kiểm tra biến môi trường mới được điền từ v2. Toàn bộ nội dung Secret là **chuỗi giả công khai không có giá trị bảo mật**, không kết nối database hay API thật.

### 10.1. Điều kiện và nguyên tắc an toàn

Cần:

- `kubectl`, `kind` và container engine mà kind hỗ trợ.
- Khả năng tạo/xóa cluster local và Namespace lab.
- Node có đủ tài nguyên và mạng để kéo image `busybox:1.36`.
- Quyền tạo Secret và Pod trong Namespace của chính bạn.

**Không dùng lệnh thử nghiệm trên production hoặc cluster dùng chung.** Đặc biệt không in value Secret thật bằng `kubectl exec printenv`, `cat` hay `kubectl get -o yaml`.

Tên cluster và namespace được dùng:

```text
Kind cluster: secret-rotation-lab
Kubectl context: kind-secret-rotation-lab
Namespace: secret-rotation-lab
Secret: rotation-demo
Pod: secret-observer
```

### 10.2. Tạo cluster lab và xác minh context

```bash
kubectl version --client
kind version
kind get clusters

# Chỉ tạo nếu tên cluster này chưa thuộc một nhóm/người khác.
kind create cluster --name secret-rotation-lab

kubectl config get-contexts
kubectl --context kind-secret-rotation-lab cluster-info
kubectl --context kind-secret-rotation-lab get nodes -o wide
```

Nếu cluster `secret-rotation-lab` đã tồn tại, **không tạo lại hay xóa nó tùy tiện**. Hãy xác minh quyền sở hữu hoặc dùng tên lab khác và thay mọi context tương ứng.

Trước khi tạo namespace:

```bash
kubectl --context kind-secret-rotation-lab \
  get namespace secret-rotation-lab
```

Nếu nhận `NotFound` và đúng cluster thuộc quyền bạn:

```bash
kubectl --context kind-secret-rotation-lab \
  create namespace secret-rotation-lab
```

Nếu Namespace đã tồn tại và chứa tài nguyên không thuộc lab, chọn tên namespace khác và sửa cả manifest/lệnh. Không đè lên Secret người khác.

### 10.3. Tạo Secret v1 bằng giá trị giả

Tạo file `demo-secret-v1.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: rotation-demo
  namespace: secret-rotation-lab
  labels:
    app.kubernetes.io/name: secret-rotation-lab
    example.com/purpose: training-only
type: Opaque
stringData:
  app-password: "demo-only-v1"
```

**Giá trị trên là chuỗi thử nghiệm, không phải mật khẩu thật.** Với một credential thật, không lưu plaintext trong file được commit lên Git, không copy vào ticket và không để pipeline ghi command/input vào log. Lab này cố ý dùng dummy value để người học thấy cơ chế.

Kiểm tra và áp dụng:

```bash
# Không dùng -o yaml để tránh in giá trị Secret ra terminal.
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply --dry-run=server -f demo-secret-v1.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f demo-secret-v1.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get secret rotation-demo \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

Kỳ vọng lệnh cuối chỉ in tên và `resourceVersion`, **không in dữ liệu Secret**. Trên cluster thực tế, output của dry-run/diff, annotation last-applied và audit cần được quản lý tránh lộ data; lab không phải hướng dẫn cách đưa credential thật vào GitOps.

### 10.4. Tạo Pod với ba cách tiêu thụ Secret

Lưu file `observer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-observer
  namespace: secret-rotation-lab
  labels:
    app.kubernetes.io/name: secret-rotation-lab
    example.com/purpose: training-only
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: env-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "env-reader ready; not printing secret"
          while true; do sleep 300; done
      env:
        - name: APP_PASSWORD
          valueFrom:
            secretKeyRef:
              name: rotation-demo
              key: app-password
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
    - name: volume-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "volume-reader ready; not printing secret"
          while true; do sleep 300; done
      volumeMounts:
        - name: credentials
          mountPath: /etc/demo-credentials
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
    - name: subpath-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "subpath-reader ready; not printing secret"
          while true; do sleep 300; done
      volumeMounts:
        - name: credentials
          mountPath: /tmp/single-password
          subPath: app-password
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
  volumes:
    - name: credentials
      secret:
        secretName: rotation-demo
        items:
          - key: app-password
            path: app-password
```

Ba container nhận cùng Secret qua **những cách khác nhau**, không có credential thật và không cần Kubernetes API token. Khi production dùng nhiều container, quyền đọc dữ liệu của mỗi container cần được giới hạn theo nhu cầu; lab này cố ý chia sẻ cho mục đích quan sát.

| Container | Cách truy cập | Giá trị ở thời điểm khởi chạy |
|---|---|---|
| `env-reader` | `APP_PASSWORD` từ `secretKeyRef` | `demo-only-v1` |
| `volume-reader` | `/etc/demo-credentials/app-password` | `demo-only-v1` |
| `subpath-reader` | `/tmp/single-password` qua `subPath` | `demo-only-v1` |

### 10.5. Kiểm tra rồi chạy Pod

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply --dry-run=server -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  wait --for=condition=Ready pod/secret-observer --timeout=120s

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pod secret-observer -o wide

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  describe pod secret-observer
```

Nếu Pod `ContainerCreating` hoặc `CreateContainerConfigError`, đọc Events và tên Secret/key; nếu `ImagePullBackOff`, kiểm tra registry/network. Không kết luận Secret rotation bị lỗi khi container còn chưa chạy.

### 10.6. Kiểm tra ba container đang đọc v1 mà không in Secret

Vì dữ liệu chỉ là chuỗi giả, ta có thể **so sánh bằng `test` và chỉ in kết quả v1/v2**, không in trực tiếp nội dung. Trong production, cũng không nên in hash của credential có entropy thấp vì có thể bị thử đoán offline.

Đọc biến môi trường:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c env-reader -- sh -c \
  'if [ "$APP_PASSWORD" = "demo-only-v1" ]; then echo "env=v1"; else echo "env=unexpected"; fi'
```

Đọc file volume:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c volume-reader -- sh -c \
  'if [ "$(cat /etc/demo-credentials/app-password)" = "demo-only-v1" ]; then echo "volume=v1"; else echo "volume=unexpected"; fi'
```

Đọc file subPath:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c subpath-reader -- sh -c \
  'if [ "$(cat /tmp/single-password)" = "demo-only-v1" ]; then echo "subpath=v1"; else echo "subpath=unexpected"; fi'
```

Kỳ vọng:

```text
env=v1
volume=v1
subpath=v1
```

Nếu một lệnh báo lỗi `NotFound` hoặc không đọc được file, kiểm tra tên key, `mountPath`, `items.path` và log/Events trước khi tiếp tục.

### 10.7. Cập nhật Secret lên v2 trong khi Pod còn chạy

Tạo file **riêng** `demo-secret-v2.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: rotation-demo
  namespace: secret-rotation-lab
  labels:
    app.kubernetes.io/name: secret-rotation-lab
    example.com/purpose: training-only
type: Opaque
stringData:
  app-password: "demo-only-v2"
```

Đây là thay đổi **giá trị giả**, không cần tạo credential mới ở provider vì lab không có provider thực.

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply --dry-run=server -f demo-secret-v2.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f demo-secret-v2.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get secret rotation-demo \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.resourceVersion}{"\n"}'

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pod secret-observer \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.status.phase}{"\n"}'
```

Kỳ vọng tên/UID Pod **chưa đổi**, vì sửa Secret không tạo Pod mới và không tự thay PodSpec. `resourceVersion` của Secret có thể thay đổi; không dùng giá trị version tăng dần như bộ đếm ứng dụng.

### 10.8. Quan sát snapshot env và thay đổi volume

Kiểm tra env trong container đang chạy:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c env-reader -- sh -c \
  'if [ "$APP_PASSWORD" = "demo-only-v1" ]; then echo "env=still-v1"; elif [ "$APP_PASSWORD" = "demo-only-v2" ]; then echo "env=v2"; else echo "env=unexpected"; fi'
```

**Kỳ vọng: `env=still-v1`.** Giá trị environment của tiến trình đã được thiết lập lúc container khởi chạy, không đổi chỉ vì Secret object cập nhật.

Đọc volume sau khi kubelet có thời gian đồng bộ:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c volume-reader -- sh -c \
  'if [ "$(cat /etc/demo-credentials/app-password)" = "demo-only-v2" ]; then echo "volume=v2"; else echo "volume=not-yet-v2"; fi'
```

Ban đầu có thể thấy `volume=not-yet-v2`. Đọc lại sau một khoảng hợp lý. Khi file được cập nhật, kỳ vọng `volume=v2` mà **không phải xóa Pod**.

Đọc subPath:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c subpath-reader -- sh -c \
  'if [ "$(cat /tmp/single-password)" = "demo-only-v1" ]; then echo "subpath=still-v1"; else echo "subpath=changed-or-unexpected"; fi'
```

**Kỳ vọng `subpath=still-v1`** với mount qua subPath, dù volume-reader đã nhận v2. Đây không phải lỗi kubelet “quên” Pod; đó là giới hạn đã được biết của kiểu mount subPath.

Tóm tắt sau khi volume đã đồng bộ:

| Nguồn đọc | Kết quả kỳ vọng trong **cùng Pod cũ** | Nguyên nhân |
|---|---|---|
| Env | `demo-only-v1` | Snapshot lúc tạo container |
| Secret volume thư mục | `demo-only-v2` | Kubelet đồng bộ nội dung tệp |
| Secret volume qua subPath | `demo-only-v1` | Mount subPath không nhận cập nhật |

### 10.9. Tái tạo Pod lab để env nhận v2

**Chỉ trong lab này**: Pod độc lập không có Deployment controller nên để tạo instance mới, ta xóa Pod rồi apply lại manifest. Điều này có khoảng gián đoạn và không phải khuyến nghị cho production.

Trước khi xóa, đã ghi nhận Pod UID ở bước 10.7:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  delete pod secret-observer

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  wait --for=condition=Ready pod/secret-observer --timeout=120s

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pod secret-observer \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\n"}'
```

Pod mới có **UID khác** và container env-reader mới lấy v2:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c env-reader -- sh -c \
  'if [ "$APP_PASSWORD" = "demo-only-v2" ]; then echo "new-env=v2"; else echo "new-env=unexpected"; fi'
```

Kỳ vọng `new-env=v2`. Nếu không, kiểm tra Secret thực trong cùng namespace, trạng thái create container và liệu bạn có vô tình apply lại file v1 hay không.

Với **Deployment production**, thay vì xóa Pod độc lập như trên, hãy tổ chức rolling restart/rollout, theo dõi số replica Ready, trạng thái ứng dụng và quyền truy cập hệ thống đích trước khi revoke v1.

### 10.10. Dọn dẹp an toàn

Chỉ xóa những tài nguyên được tạo **riêng cho bài thực hành**; kiểm tra cluster và nội dung Namespace trước:

```bash
kubectl --context kind-secret-rotation-lab cluster-info

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pods,secrets

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  delete -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  delete -f demo-secret-v2.yaml

# Chỉ xóa Namespace nếu không có tài nguyên của người khác.
kubectl --context kind-secret-rotation-lab \
  delete namespace secret-rotation-lab

# Chỉ xóa cluster kind local nếu chắc chắn không còn workload/dữ liệu cần giữ.
kind delete cluster --name secret-rotation-lab
```

`kind delete cluster` xóa **toàn bộ cluster kind** có tên tương ứng. Nếu đang dùng cluster chung, không xóa cluster hoặc namespace; chỉ dọn tài nguyên bạn có quyền sở hữu. Dùng `delete -f demo-secret-v2.yaml` chỉ là xóa object lab cùng tên, **không phải cách revoke credential bên ngoài**.

### 10.11. Điều lab đã chứng minh và chưa chứng minh

**Đã chứng minh về mặt cơ chế:** Secret env là snapshot của container; mount Secret volume thông thường được kubelet đồng bộ bất đồng bộ; subPath có thể giữ nội dung cũ; tái tạo Pod sẽ nạp env từ Secret hiện hành.

**Chưa chứng minh:** ứng dụng thật đã reload connection pool, provider đã chấp nhận v2, v1 đã được revoke, TLS được xác thực an toàn hoặc production rollout không mất request. Các tiêu chí đó cần kiểm thử tích hợp với dịch vụ đích.

## 11. Troubleshooting: Secret đã đổi nhưng ứng dụng vẫn lỗi

Khi một đợt rotation thất bại, cần phân biệt **lỗi phân phối Secret**, **lỗi ứng dụng tiêu thụ** và **lỗi hệ thống đích không chấp nhận credential**.

### 11.1. Quy trình theo lớp

```mermaid
flowchart TD
    A["Ứng dụng xác thực lỗi sau rotation"] --> B{"Secret object tồn tại<br/>đúng namespace và key?"}
    B -->|Không| C["Kiểm tra metadata,<br/>nguồn đồng bộ, admission/RBAC"]
    B -->|Có| D{"Ứng dụng nhận Secret<br/>qua env hay volume?"}
    D -->|Env| E["Pod mới đã rollout?<br/>Container đã được tạo lại?"]
    D -->|Volume| F["File đã đồng bộ?<br/>Có subPath hay cache file?"]
    E --> G{"Ứng dụng đang<br/>thực sự dùng v2?"}
    F --> G
    G -->|Chưa| H["Sửa rollout/reload<br/>và kiểm tra lại"]
    G -->|Có| I{"Provider chấp nhận v2?"}
    I -->|Không| J["Kiểm tra cấp quyền,<br/>expiry, scope, tài khoản, chain"]
    I -->|Có| K["Kiểm tra connection pool,<br/>endpoint, DNS, network, readiness"]
    C --> L["Đối chiếu audit và tiêu chí thành công"]
    H --> L
    J --> L
    K --> L
```

### 11.2. Bảng triệu chứng và cách kiểm tra

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Pod mới báo `CreateContainerConfigError` | Secret hoặc key bắt buộc không tồn tại, cấu hình secretKeyRef sai | `describe pod`, Events, tên namespace/Secret/key |
| Pod mắc `FailedMount` hoặc `MountVolume.SetUp failed` | Secret volume không tìm thấy Secret/key hoặc sự cố kubelet/mount | Volume items, Pod Events, Node/kubelet |
| Pod vẫn Running nhưng app login bằng v1 | Env snapshot hoặc ứng dụng cache cấu hình | Pod UID/start time, `env` reference, version app nạp |
| Tệp volume vẫn chưa đổi ngay sau apply | Kubelet propagation trễ, Node chưa sync | Chờ và đọc lại, xem Node/Events |
| Volume thư mục đã đổi nhưng app vẫn dùng cũ | App giữ file descriptor, connection pool hoặc TLS context cũ | Reload implementation, kết nối mới, metric ứng dụng |
| File qua subPath không đổi | Giới hạn subPath | Mount thư mục Secret volume thay vì tệp subPath |
| New Pod bị `ImagePullBackOff` | Image pull credentials chưa được cập nhật/registry không cho phép | `imagePullSecrets`, registry permission, Events |
| `Forbidden` khi operator update Secret | RBAC/admission không cho phép | `auth can-i`, RoleBinding, policy |
| Secret update thành công nhưng database trả authentication failed | Provider chưa cấp v2, scope sai, app vẫn dùng v1 | Audit provider, credential version, quyền/expiry |
| Tất cả Pod Ready nhưng request DB lỗi | Readiness không kiểm tra khả năng phụ thuộc, connection pool chưa reload | App metric, DB auth, readiness semantics |
| Một replica được v2, replica khác còn v1 | Rollout chưa xong, kubelet Node trễ, app reload khác nhau | Deployment rollout, Pod age, log version không nhạy cảm |
| `immutable` từ chối update | Secret được đặt immutable | Tạo Secret tên phiên bản mới và cập nhật references |
| Xóa Secret nhưng token cũ vẫn gọi API được | Provider chưa revoke hoặc session/token còn hiệu lực | Revoke tại nguồn, xác minh deny thật |
| `kubectl rollout undo` không phục hồi kết nối | Secret/provider credential không rollback cùng template | Kế hoạch rollback riêng cho credential |
| Job định kỳ ngày hôm sau mới lỗi | CronJob/Job mới pull Secret mới, Job cũ không phản ánh thay đổi | Trạng thái Job mới, lịch, env/file, provider |
| Lỗi TLS sau rotate cert | Sai SAN/chain/key, proxy không reload, trust store cũ | TLS handshake, cert chain, controller reload |

### 11.3. Các lệnh chỉ đọc ưu tiên

Đổi placeholder thành cluster/namespace/đối tượng đã xác minh:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get secret <SECRET_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.type}{"\t"}{.metadata.resourceVersion}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout status deployment/<DEPLOYMENT_NAME> --timeout=120s
```

**Không dùng lệnh `kubectl get secret -o yaml` hoặc `kubectl exec -- cat /etc/credentials/...` rồi gửi kết quả vào ticket/log production.** Các lệnh đó có thể làm lộ dữ liệu, kể cả khi hiển thị dưới dạng base64. Nếu bắt buộc kiểm tra nội dung, dùng môi trường/công cụ quản trị được phê duyệt và biện pháp xử lý bí mật thích hợp.

### 11.4. Kiểm tra quyền nhưng không tự nâng quyền

```bash
# Ví dụ kiểm tra quyền của chính người đang thao tác.
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i get secrets

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i update secrets

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i create pods
```

Các phép kiểm tra này cho biết kết quả authorization theo user/context tại thời điểm gọi; chúng không thay thế toàn bộ kiểm toán RBAC/admission. Nếu thiếu quyền cần thiết, chuyển yêu cầu qua quy trình phân quyền, không đổi context sang cluster-admin tùy tiện.

### 11.5. missing key và optional: khi nào được phép thiếu Secret?

Mặc định, một Secret/key tham chiếu bắt buộc phải tồn tại khi Pod cần dùng nó. Có thể khai báo `optional: true`:

```yaml
env:
  - name: OPTIONAL_TOKEN
    valueFrom:
      secretKeyRef:
        name: optional-integration
        key: token
        optional: true
```

Hoặc trong volume:

```yaml
volumes:
  - name: integration-credential
    secret:
      secretName: optional-integration
      optional: true
```

Điều này cho phép trường hợp nguồn chưa có dữ liệu được xử lý theo semantics optional, nhưng **không làm token trở nên hợp lệ**. Nếu ứng dụng buộc phải có credential để khởi chạy, nên tham chiếu bắt buộc và báo lỗi cấu hình rõ ràng, thay vì bỏ qua rồi tạo lỗi xác thực khó hiểu ở runtime.

Khi thay đổi cấu trúc key trong Secret, cần bảo đảm cả **consumer phiên bản cũ và mới** vẫn tìm được key mà chúng tham chiếu trong cửa sổ chuyển tiếp. Đừng đổi `password` thành `newPassword` mà quên Pod template cũ đang trông đợi `password`.

## 12. Runbook rotation có điều kiện dừng và phương án khôi phục

Một quy trình production nên có **cửa kiểm tra** giữa các giai đoạn, đặc biệt khi Secret liên quan database hoặc hệ thống có quyền cao.

### 12.1. Bảng các giai đoạn

| Giai đoạn | Việc phải làm | Bằng chứng đạt | Nếu không đạt |
|---|---|---|---|
| 0. Chuẩn bị | Kiểm kê consumer, quyền, app reload và phụ thuộc, duyệt thay đổi | Có owner/run ID, phạm vi, cửa sổ, chỉ số baseline | Hoãn rotation |
| 1. Cấp v2 | Tạo credential mới, giữ v1 theo policy khi an toàn | Test v2 được provider chấp nhận | Sửa quyền/credential, chưa động tới consumer |
| 2. Đồng bộ Secret | Cập nhật object/provider sync với tên/namespace đúng | Secret có version/metadata mong đợi, không lộ data | Dừng rollout, sửa sync |
| 3. Chuyển consumer | Rollout env hoặc reload volume/connection | Pod mới Ready, kết nối v2 thành công, error rate ổn | Dừng rollout và điều tra |
| 4. Xác minh phủ hết | Kiểm tra mọi replica, Job, cron và DR consumer | Không còn consumer cần v1, phiên cũ đã drain | Giữ overlap hợp lệ trong thời gian đã duyệt |
| 5. Revoke v1 | Vô hiệu hóa v1 tại hệ thống xác thực | Test v1 bị từ chối, provider audit ghi nhận | Escalate và điều tra token/session |
| 6. Hậu kiểm | Giám sát lỗi xác thực, reconnect, truy cập lạ | Không phát sinh suy giảm hoặc truy cập v1 | Điều tra incident, fix forward/rollback phù hợp |

### 12.2. Go/no-go trước khi revoke

Không thu hồi v1 chỉ vì:

- `kubectl apply` cập nhật Secret thành công.
- Secret có `resourceVersion` mới.
- Một Pod duy nhất đã restart.
- Deployment cho thấy phần lớn replica Ready.
- Một kết nối database hiện tại vẫn chạy.

Cần xác nhận:

- **Tất cả** consumer liên quan (kể cả batch/cron, failover, autoscaling, region DR) đã có cách dùng v2.
- Provider thực sự chấp nhận v2 với **đúng quyền cần thiết**, không chỉ kết nối TCP được.
- Ứng dụng đã chuyển connection pool và các request mới.
- Có giải pháp xử lý khi v2 bị lỗi sau khi v1 bị revoke.
- Việc giữ v1 hợp lệ thêm một khoảng có được cho phép về mặt chính sách/rủi ro hay không.

### 12.3. Hai loại rollback

**Rollback trước khi revoke v1:** khi v1 vẫn hợp lệ và không bị lộ, có thể cần đưa consumer quay về cấu hình/v1 đã biết tốt, dừng rollout, sửa v2 rồi thử lại. Phải đánh giá dữ liệu đã ghi bằng v2 trong khoảng chuyển tiếp; rollback không luôn an toàn nếu quyền/format dữ liệu đã đổi.

**Sau khi revoke v1:** việc `kubectl rollout undo` hoặc apply Secret v1 cũ **không làm v1 tự có hiệu lực trở lại**. Nếu v2 lỗi, thường cần **fix forward** (cấp v3/khắc phục policy), hoặc kích hoạt quy trình phục hồi tại provider có kiểm soát; nếu v1 từng bị lộ, **không re-enable v1 chỉ để khôi phục dịch vụ** khi chưa có phê duyệt ứng cứu sự cố.

### 12.4. Sử dụng version ID không nhạy cảm trong quan sát

Ứng dụng có thể xuất metric/health field:

```text
credential_generation=2
credential_reload_success=1
credential_last_reload_timestamp=<timestamp>
auth_success_rate=<metric>
```

Đây là tên metric minh họa, không phải metric Kubernetes có sẵn. Chỉ dùng **mã phiên bản không bí mật** do hệ thống cấp (v1/v2 hoặc rotation ID), không phát giá trị password/token hoặc hash của secret yếu. Hash của mật khẩu ngắn có thể bị đoán ngoại tuyến; không coi nó an toàn chỉ vì không phải plaintext.

Đối với readiness, cần kiểm tra ứng dụng có thể phục vụ workload **thiết yếu**. Nhưng không biến mọi lỗi phụ thuộc tạm thời thành liveness restart hàng loạt, vì làm vậy có thể khiến cả hệ thống tự gây outage khi provider gặp sự cố.

## 13. Kịch bản tổng hợp: API có ba replica kết nối database

Một đội chuẩn bị thay credential database cho `billing-api`:

- Deployment ba replica, Service đưa request tới các Pod Ready.
- Secret `billing-db-credential` được truyền qua `env.secretKeyRef`.
- Ứng dụng tạo connection pool lúc startup.
- Database cho phép hai tài khoản ứng dụng có quyền tương đương trong giai đoạn chuyển đổi.
- Pod có readiness probe kiểm tra những điều kiện phục vụ phù hợp.

### 13.1. Trước khi xoay vòng

Ghi nhận:

```text
DB account v1: còn hợp lệ
Kubernetes Secret: trỏ credential v1
Pod A/B/C: env v1
Auth errors: trong ngưỡng bình thường
Deployment: 3/3 Ready
```

Trước khi cấp v2, đội vận hành xác minh quyền tài khoản, rotation run ID, trạng thái backup, SLA, PodDisruptionBudget khi liên quan và khả năng capacity cho rolling update.

### 13.2. Cấp và kiểm tra v2

Tạo tài khoản/token v2 với quyền ít nhất cần thiết, thử xác thực qua đường mạng tương đương ứng dụng, nhưng không ghi password vào log. Chỉ khi v2 thực sự dùng được mới đồng bộ vào Secret.

### 13.3. Đồng bộ Secret và rollout env

Vì `DATABASE_PASSWORD` lấy từ env, việc Secret đổi **không làm Pod A/B/C lập tức dùng v2**. Operator triển khai rolling restart và theo dõi:

```text
Trong khi rollout:
  Pod A(old): env v1
  Pod B(old): env v1
  Pod C(new): env v2

Sau rollout được xác minh:
  Pod A(new): env v2
  Pod B(new): env v2
  Pod C(new): env v2
```

Đây là timeline minh họa, không phải thứ tự controller cam kết. Readiness chỉ đạt khi ứng dụng sẵn sàng theo thiết kế. Nếu Pod C mới không xác thực được database, **dừng rollout và xử lý** thay vì revoke v1.

### 13.4. Revoke v1 và xác minh

Khi đã kiểm kê mọi consumer, DBA vô hiệu hóa v1 tại database. Xác minh:

- Kết nối mới bằng v2 vẫn thành công.
- Một phép kiểm tra v1 trong môi trường kiểm soát bị từ chối.
- Không còn replica/Job nền chạy credential v1.
- Connection cũ đã drain/ngắt theo chính sách, không còn hoạt động ngoài ý muốn.
- Có audit và cảnh báo nếu có truy cập bằng v1.

**Nếu chỉ xóa Secret v1 trong Kubernetes mà không disable account v1, mục tiêu bảo mật chưa hoàn thành.**

### 13.5. Vì sao rollback cần chuẩn bị riêng?

Sau revoke, rollback Deployment về revision cũ có thể chỉ quay về image/template cũ nhưng **mật khẩu v1 đã không còn hợp lệ**. Cần ưu tiên phục hồi ứng dụng tương thích v2 hoặc cấp credential v3 mới. Không sử dụng `rollout undo` như giải pháp duy nhất cho sự cố luân chuyển bí mật.

## 14. Kịch bản khác: chứng chỉ TLS sắp hết hạn

Một Ingress dùng Secret `frontend-tls` với `tls.crt` và `tls.key`. Chứng chỉ cũ sẽ hết hạn trong vài ngày.

Quy trình cần:

1. Cấp chứng chỉ mới từ CA phù hợp, kiểm tra SAN, thời hạn, chain và private key.
2. Đồng bộ cặp `tls.crt/tls.key` nhất quán vào Secret hoặc tạo Secret phiên bản mới theo thiết kế.
3. Quan sát Ingress controller/web server **reload đúng**, không giả định volume đã đổi là TLS handshake tự đổi.
4. Kiểm tra handshake mới từ client với SNI đúng, qua đường cân bằng tải thật, không chỉ đọc YAML.
5. Đánh giá connection TLS hiện tại, cache chứng chỉ/trust và thời gian hội tụ.
6. Thu hồi/không tiếp tục dùng cert/key cũ khi cần; đánh giá cơ chế revocation của client/CA.

Nếu ứng dụng Java đọc keystore một lần lúc startup, cần chiến lược reload context hoặc rollout có kiểm soát. Nếu Ingress controller tự watch Secret, có thể không cần restart các Pod ứng dụng HTTP phía sau. **Hành vi phụ thuộc đúng consumer**, không phải Secret type quyết định tất cả.

## 15. Sai lầm thường gặp

**Sai:** “Sửa Secret thì mọi Pod dùng env tự nhận giá trị mới.”  
**Đúng:** env của process hiện hành không tự đổi; cần tạo container mới hoặc cơ chế cấu hình khác.

**Sai:** “Secret volume đổi là connection pool lập tức dùng mật khẩu mới.”  
**Đúng:** ứng dụng phải mở lại tệp, validate, thay datasource/pool hoặc tạo kết nối mới theo thiết kế.

**Sai:** “Mount tệp Secret bằng subPath vẫn nhận cập nhật.”  
**Đúng:** subPath thường không nhận cập nhật nội dung Secret volume.

**Sai:** “Xóa Secret là đã revoke token.”  
**Đúng:** cần revoke tại provider; bản sao trong memory/session có thể vẫn tồn tại.

**Sai:** “Secret đã base64 nghĩa là đã mã hóa.”  
**Đúng:** base64 là encoding có thể giải mã trực tiếp, không bảo vệ bí mật.

**Sai:** “Không cấp get secrets thì người có create pods không thể dùng Secret.”  
**Đúng:** người có quyền tạo Pod có thể có khả năng mount/truy cập Secret cùng namespace; cần đánh giá quyền tạo Pod và exec.

**Sai:** “Secret immutable có thể đổi data bằng patch mạnh hơn.”  
**Đúng:** cần tạo Secret mới hoặc quy trình thay thế được thiết kế, không cố sửa data tại chỗ.

**Sai:** “Rollout undo sẽ khôi phục mật khẩu cũ tại database.”  
**Đúng:** Pod template và hệ thống xác thực có lifecycle khác nhau; rollback phải phối hợp.

**Sai:** “Tất cả Pod Ready nghĩa là đã revoke v1 an toàn.”  
**Đúng:** cần xác minh mọi consumer dùng v2 và provider đã vô hiệu hóa v1 theo chính sách, kể cả session cũ.

**Sai:** “Dùng imagePullSecret mới thì app trong Pod tự đổi token.”  
**Đúng:** imagePullSecret phục vụ kubelet pull image; không tương đương token ứng dụng.

**Sai:** “Vault/CSI/External Secrets xoay token thì ứng dụng luôn hot reload.”  
**Đúng:** mỗi lớp có cơ chế đồng bộ; ứng dụng vẫn phải hỗ trợ reload/rollout.

**Sai:** “Mật khẩu cũ bị lộ thì vẫn nên giữ nó song song cho tới khi rollout xong bất kể rủi ro.”  
**Đúng:** nếu đã bị xâm phạm, runbook ứng cứu có thể yêu cầu revoke ngay và chấp nhận gián đoạn để hạn chế thiệt hại.

## 16. Tự kiểm tra và bài tập thực hành

### Bài 1 — Phân biệt ba giai đoạn

Một Deployment dùng `env.secretKeyRef` lấy password database. Operator thay đổi Secret từ v1 sang v2 và thấy lệnh `kubectl apply` trả về thành công.

Hãy giải thích:

1. Điều gì đã thành công ở **Kubernetes API**?
2. Các Pod đang chạy có tự thay đổi biến `DATABASE_PASSWORD` không?
3. Nếu database chỉ chấp nhận v1 ở thời điểm này, những Pod mới dùng v2 sẽ ra sao?
4. Cần điều kiện gì trước khi revoke v1?
5. `kubectl rollout status` và test kết nối thực tế kiểm chứng hai điều khác nhau như thế nào?

**Gợi ý:** phân biệt Secret object, nguồn xác thực và process environment. Rollout thành công là bằng chứng một phần, không thay kiểm chứng quyền xác thực thực tế.

### Bài 2 — So sánh env, volume và subPath

Một Secret có key `password` và Pod có ba container:

```text
Container A: env secretKeyRef
Container B: mount Secret volume tại /etc/credentials
Container C: mount file qua subPath
```

Sau khi Secret cập nhật v1 → v2 nhưng Pod chưa restart:

- Container nào có thể đọc v2 mà không tạo container mới?
- Vì sao container A giữ v1?
- Vì sao container C giữ v1?
- Nếu container B đọc tệp v2 nhưng vẫn gửi password v1 tới database, nên kiểm tra ở đâu?
- Nếu kubelet chưa đồng bộ ngay, kết luận nào là quá vội?

**Đáp án định hướng:** B có thể nhận v2 sau sync; A là snapshot env; C bị giới hạn subPath; ứng dụng B có thể cache mật khẩu hoặc giữ connection pool cũ.

### Bài 3 — Chọn runbook ít gián đoạn

Một API ba replica dùng password env; database cho phép tạo **hai account riêng**. Hãy sắp xếp:

```text
A. Revoke account v1 tại database
B. Tạo account v2 và thử quyền truy cập
C. Đồng bộ Kubernetes Secret dùng account v2
D. Rolling restart / rollout consumer
E. Kiểm tra tất cả replica và kết nối mới bằng v2
F. Quan sát hậu thu hồi, kiểm tra lỗi xác thực và audit
```

**Gợi ý:** B → C → D → E → A → F khi v1 chưa bị lộ và chính sách cho phép overlap. Nếu v1 đã bị đánh cắp, phải đánh giá ưu tiên containment/revoke khẩn cấp khác.

### Bài 4 — Secret immutable

Bạn có:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-key-v1
immutable: true
type: Opaque
stringData:
  token: "dummy-v1"
```

Ứng dụng cần chuyển sang v2. Hãy giải thích:

1. Có nên cố patch `data.token` của object này không?
2. Cần tạo object và sửa trường nào trong Pod template?
3. Làm sao kiểm tra các Pod mới không còn tham chiếu tên v1?
4. Khi nào có thể xóa Secret v1?
5. Xóa Kubernetes Secret v1 có đồng nghĩa token v1 bị revoke ở SaaS API không?

### Bài 5 — Thu hồi có ý nghĩa gì?

Operator chạy `kubectl delete secret old-token`, nhưng một client ngoài cluster vẫn gọi API với token cũ thành công.

Hãy chỉ ra:

- Vì sao đây không phải lỗi ngẫu nhiên của kubelet.
- Thành phần nào phải thu hồi quyền của token cũ.
- Vì sao phiên/refresh token có thể cần xử lý riêng.
- Loại bằng chứng audit nào chứng minh việc revoke có hiệu lực.

### Bài 6 — Một Pod mới không khởi chạy

Pod template có:

```yaml
env:
  - name: API_TOKEN
    valueFrom:
      secretKeyRef:
        name: service-credential
        key: api-token
```

Sau khi xóa key `api-token` khỏi Secret để chỉ còn `new-token`, các Pod mới lỗi cấu hình. Hãy tìm nguyên nhân, đề xuất phương án chuyển tiếp an toàn cho consumer cũ và mới, và giải thích vì sao thêm `optional: true` không mặc định sửa được việc ứng dụng không có credential.

### Bài 7 — TLS certificate rotation

Một Ingress đã cập nhật Secret TLS nhưng client vẫn thấy certificate cũ.

Hãy kiểm tra theo thứ tự:

1. Cặp cert/key mới có khớp và đúng SAN/chain không?
2. Secret đúng namespace và đúng tên được Ingress tham chiếu chưa?
3. Controller có cơ chế watch/reload Secret không, và lần reload gần nhất thành công không?
4. Load balancer/proxy có nhiều instance hay cache chứng chỉ không?
5. Kết nối TLS mới qua đúng SNI/host có trả cert mới không?

Vì sao `kubectl get secret -o yaml` không phải công cụ phù hợp để đưa vào ticket sự cố này?

### Bài 8 — Image pull Secret sau rotation

Registry robot account v1 đã bị revoke, v2 được lưu trong Secret mới. Pod hiện có vẫn Running nhưng Pod mới trên Node khác báo `ImagePullBackOff`.

Giải thích vì sao tình huống này hợp lý, xác định cần xem `imagePullSecrets`, quyền repository, kubelet Events và thử một lần pull image thật bằng credential mới. Vì sao không thể dùng tình trạng Pod cũ làm bằng chứng registry authentication đã được sửa?

### Bài 9 — Thiết kế quan sát an toàn

Đề xuất ít nhất năm metric/audit field để theo dõi một đợt rotation nhưng **không làm lộ giá trị bí mật**. Phân biệt:

- Mã generation/rotation ID không nhạy cảm.
- Tỉ lệ authentication success/failure.
- Số replica đã rollout và Ready.
- Số client connection còn dùng phiên cũ nếu hệ thống đích cung cấp metric.
- Thời điểm revoke và kết quả xác minh deny.

Giải thích vì sao log hash của một mật khẩu có entropy thấp vẫn có thể rủi ro.

### Bài 10 — Phân tích rollback

Một Deployment đã rollout consumer v2 nhưng DB v2 bị sai quyền. Người vận hành muốn dùng `kubectl rollout undo` để trở về v1, trong khi account v1 đã bị vô hiệu hóa.

Hãy nêu:

- Những gì `rollout undo` thực sự có thể thay đổi.
- Vì sao rollback template không giúp xác thực.
- Khi nào có thể cần cấp v3 hoặc fix-forward.
- Điều kiện để không kích hoạt lại credential v1 từng bị lộ.
- Những log/audit nào cần giữ để điều tra nguyên nhân.

### Bài 11 — Phân biệt Secret rotation và TokenRequest

Ứng dụng đang dùng Kubernetes API qua ServiceAccount. Một nhân viên đề xuất tạo Secret Opaque chứa token dài hạn rồi chạy cron để sửa token mỗi tháng.

Hãy đánh giá vì sao **projected short-lived ServiceAccount token** với cơ chế refresh phù hợp thường là lựa chọn tốt hơn. Ứng dụng cần làm gì nếu client library giữ token cũ trong bộ nhớ và không đọc lại file?

### Bài 12 — Hoàn thành lab

Trong cluster kind riêng:

1. Ghi tên/UID của Pod `secret-observer` trước khi update.
2. Áp dụng file Secret v2 và đọc `resourceVersion` mà không in data.
3. Xác minh `env-reader` vẫn nhận v1.
4. Đọc lại thư mục Secret volume đến khi nhận v2.
5. Xác minh mount qua `subPath` vẫn giữ v1.
6. Tái tạo Pod **chỉ trong lab**, kiểm tra UID mới và env v2.
7. Giải thích tại sao bước tái tạo Pod lab không phải hướng triển khai zero downtime cho production.
8. Dọn tài nguyên lab sau khi xác nhận quyền sở hữu.

## 17. Checklist cuối cùng trước khi kết thúc một đợt rotation

Đợt rotation chỉ được xem là hoàn tất khi đã đáp ứng những tiêu chí có thể kiểm chứng, không chỉ khi một lệnh cập nhật Secret trả thành công:

| Câu hỏi nghiệm thu | Bằng chứng phù hợp |
|---|---|
| Credential mới được nguồn xác thực chấp nhận? | Xác thực v2 bằng test có kiểm soát, đúng quyền và scope |
| Secret trong Kubernetes trỏ đúng giá trị/phiên bản mới? | Metadata/rotation ID, nguồn đồng bộ được duyệt, kiểm tra bảo mật |
| Consumer env đã được tạo mới khi cần? | Pod age/UID, Deployment rollout revision và kết quả kết nối |
| Consumer volume đã đọc lại file? | Metric reload version, kiểm thử kết nối mới, không log plaintext |
| Không còn replica/công việc dùng v1? | Kiểm kê Pod, Job/CronJob, DR và consumer ngoài cluster |
| v1 bị revoke ở provider? | Provider audit và thử xác thực v1 bị từ chối |
| Session v1 cũ đã được xử lý? | Policy/metric provider, termination khi cần |
| Tính sẵn sàng được duy trì? | Readiness, Service endpoints, error rate, latency, SLO |
| Có phương án sửa nếu v2 phát sinh lỗi? | Runbook fix-forward/rollback hợp lệ, người phụ trách |
| Dữ liệu bí mật không lọt vào logs/Git/ticket? | Kiểm tra pipeline, audit và đường phân phối |
| Có ghi nhận thay đổi có thể truy nguyên? | Rotation ID, thời điểm, approvals, kết quả kiểm tra |

Nếu một tiêu chí trọng yếu chưa đạt, trạng thái đúng là **rotation còn mở** hoặc **cần điều tra**, không phải “hoàn thành” chỉ vì Secret đã được update.

## 18. Tổng kết

**Cập nhật Secret** chỉ thay đổi dữ liệu mà Kubernetes lưu trữ. Nếu ứng dụng nhận Secret qua **environment variable**, giá trị trong process đang chạy **không tự thay đổi** và thường cần tạo container mới/rolling restart. Nếu ứng dụng nhận qua **Secret volume**, kubelet có thể cập nhật file sau một khoảng thời gian, nhưng ứng dụng phải **mở lại file và reload cấu hình/connection pool**; mount qua **subPath** thường không nhận cập nhật.

**Luân chuyển credential** là một quy trình nhiều lớp: cấp v2 ở nơi xác thực, đồng bộ Secret, chuyển mọi consumer, kiểm chứng kết nối và trạng thái phục vụ, sau đó **thu hồi v1 tại provider** khi an toàn hoặc theo mức ưu tiên incident response. Chỉ xóa một Secret trong Kubernetes **không thu hồi** token/password đã được process hay bên thứ ba lưu giữ.

Đối với Secret **immutable**, nên cân nhắc tên phiên bản mới và cập nhật Pod template có kiểm soát thay vì cố thay data tại chỗ. Với TLS, image pull credentials và ServiceAccount tokens, phải hiểu đúng **consumer nào thực sự dùng credential** và vòng đời cập nhật riêng của chúng.

Cuối cùng, rotation an toàn đòi hỏi **RBAC tối thiểu, encryption at rest, bảo vệ Secret ngoài log/Git, kiểm kê consumer, readiness/rollout, audit và phương án phục hồi**. Khi phân biệt rõ trạng thái mong muốn trong Kubernetes với hiệu lực xác thực thực tế ở hệ thống đích, bạn có thể cập nhật, luân chuyển và thu hồi bí mật cho workload đang chạy một cách có bằng chứng, hạn chế gián đoạn và giảm rủi ro bảo mật.
