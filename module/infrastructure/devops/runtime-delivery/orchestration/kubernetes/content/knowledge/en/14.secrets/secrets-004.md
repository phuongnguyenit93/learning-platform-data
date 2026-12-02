# Cấp Secret qua biến môi trường hoặc volume với phạm vi quyền tối thiểu

## 1. Bài toán: ứng dụng cần credential nhưng không được làm lộ credential

Một API chạy trong Kubernetes cần mật khẩu kết nối database, token gọi dịch vụ hoặc khóa chứng thực. Ghi các giá trị đó trực tiếp vào image, Dockerfile, Deployment YAML công khai hay biến cấu hình không bảo mật có thể làm lộ thông tin trong repository, pipeline CI/CD và log. Kubernetes cung cấp đối tượng **Secret** để quản lý và cấp dữ liệu nhạy cảm cho Pod mà không cần nhúng chúng vào image.

Tuy vậy, **đặt một chuỗi vào Secret không đồng nghĩa chuỗi đó tự động an toàn**. Người có quyền đọc Secret, tạo Pod tham chiếu Secret, truy cập node hoặc thu thập nội dung tiến trình vẫn có thể tìm được giá trị nếu các lớp bảo vệ khác bị bỏ qua. Việc chọn **biến môi trường** hay **volume** còn quyết định khả năng xoay vòng credential và cách ứng dụng nhận bản mới.

Bài thuộc chương **Secret** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung gắn với mục tiêu triển khai, cập nhật, giám sát và khắc phục sự cố Pod/Deployment/Service trên cluster theo nguyên tắc **trạng thái mong muốn** và **vận hành an toàn**, đồng thời sử dụng RBAC và cơ chế bảo vệ node để thu hẹp phạm vi quyền.

Sau bài học, bạn có thể:

1. Phân biệt Secret với ConfigMap và nhận biết **base64 không phải mã hóa bảo mật**.
2. Cấp đúng key của Secret cho container bằng `env.valueFrom.secretKeyRef`, `envFrom.secretRef` hoặc `volumes[].secret`.
3. Giải thích tại sao Secret từ env **không tự đổi**, còn volume Secret có thể được làm mới sau độ trễ nhưng cần cơ chế reload.
4. Thiết kế phạm vi quyền tối thiểu: Pod chỉ mount giá trị cần thiết, ServiceAccount không mang token/API role không dùng, RBAC cấp đúng đối tượng cho trường hợp thật sự gọi API.
5. Thực hành xoay vòng một **giá trị hoàn toàn giả** mà không in nội dung Secret vào log, rồi quan sát hành vi của env và volume.

## 2. Secret là gì và những điều nó không tự bảo đảm

Secret là API object có **phạm vi namespace**. Với Pod tham chiếu Secret qua `secretKeyRef` hoặc Secret volume thông thường, Secret phải nằm trong **cùng namespace**. Một Pod trong namespace A không thể chỉ định trực tiếp Secret thuộc namespace B bằng reference loại này.

Ví dụ minh họa một Secret loại `Opaque` với dữ liệu **giả, không dùng để xác thực thật**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credential
  namespace: demo
type: Opaque
stringData:
  API_TOKEN: "placeholder-not-a-real-token"
```

Trường `stringData` cho phép nhập chuỗi dễ đọc khi gửi yêu cầu đến API server. Kubernetes chuyển nội dung sang `data` lưu dưới dạng byte; khi lấy object qua API, `stringData` không được lưu như một trường riêng. Trường `data` biểu diễn byte bằng **base64** trong YAML/JSON. Điều này **không phải encryption**: người được quyền đọc dữ liệu có thể giải mã dễ dàng.

| Thuộc tính | Điều cần hiểu |
| --- | --- |
| `metadata.name` và `metadata.namespace` | Xác định Secret được Pod cùng namespace tham chiếu |
| `type: Opaque` | Loại tổng quát dành cho key/value bí mật tùy ứng dụng |
| `data` | Byte được biểu diễn base64 trong API/YAML |
| `stringData` | Cách nhập chuỗi thuận tiện; API server chuyển sang `data` |
| `immutable: true` | Không cho sửa nội dung `data` sau khi thiết lập; hữu ích cho Secret versioned |
| `kubernetes.io/tls`, `kubernetes.io/dockerconfigjson` và một số `type` khác | Loại Secret chuyên dụng có quy ước key/validation tương ứng |

Secret không phải kho dữ liệu lớn; kích thước mỗi Secret bị giới hạn khoảng **1 MiB**. Không dùng nó làm database, nơi lưu backup, log hoặc tệp cấu hình khổng lồ. Nếu cần quản lý phiên bản, rotation, audit tập trung hay tích hợp HSM/KMS, phải cân nhắc secret manager và cơ chế đồng bộ được tổ chức phê duyệt.

### 2.1. So sánh Secret và ConfigMap

| Tiêu chí | ConfigMap | Secret |
| --- | --- | --- |
| Dữ liệu | Cấu hình **không bí mật** | Credential, khóa, token hoặc dữ liệu được phân loại nhạy cảm |
| Có thể dùng cho env/volume | Có | Có |
| Nội dung có thể đọc từ API khi được cấp quyền | Có | **Có**, dù `data` hiển thị base64 |
| Tự bảo đảm mã hóa at rest | Không | **Không mặc định cho mọi cluster**; phải kiểm tra cấu hình encryption at rest |
| Có thể commit giá trị thật dạng rõ vào Git | Có nếu không nhạy cảm và theo chính sách | **Không**; dùng secret manager hoặc quy trình mã hóa được phê duyệt |

Không coi Secret là ranh giới bảo mật đủ mạnh nếu mọi người trong namespace có `get/list/watch secrets` hoặc có thể tự tạo Pod để mount chúng.

### 2.2. Những lớp bảo vệ thực sự cần có

- **API access:** Kubernetes API được bảo vệ bằng xác thực/ủy quyền; RBAC phải giới hạn ai được xem hoặc thay Secret.
- **Dữ liệu lưu trữ:** cấu hình **encryption at rest** cho Secret ở tầng Kubernetes/etcd theo hướng dẫn của nhà quản trị; không giả định đã bật.
- **Node và runtime:** kubelet chuyển dữ liệu cần dùng đến node chạy Pod. Trên Linux, Secret volume được cung cấp bằng cơ chế lưu trữ trong bộ nhớ như `tmpfs` trong các triển khai phổ biến, nhưng node/quyền quản trị cao vẫn là bề mặt cần bảo vệ.
- **Ứng dụng:** không log credential, không đưa vào URL, header chẩn đoán, metric label, thông báo lỗi hoặc crash dump.
- **Nguồn cấu hình:** không lưu giá trị rõ vào Git, ticket, pipeline artifact hay backup không kiểm soát.
- **Vòng đời:** hỗ trợ rotation, thu hồi khóa cũ và điều tra khi credential nghi ngờ bị lộ.

## 3. Cấp Secret cho container qua biến môi trường

Kubernetes có thể lấy giá trị của một key trong Secret để tạo **biến môi trường tại thời điểm khởi tạo container**.

### 3.1. Chọn chính xác một key bằng `secretKeyRef`

Ví dụ một đoạn **container spec**, chưa phải manifest đầy đủ:

```yaml
containers:
  - name: api
    image: your-registry/api:version
    env:
      - name: DATABASE_PASSWORD
        valueFrom:
          secretKeyRef:
            name: database-credentials
            key: password
```

Kubelet lấy giá trị `password` từ Secret `database-credentials` **trong namespace của Pod** và truyền nó vào biến môi trường `DATABASE_PASSWORD` khi container được tạo. Không cần ghi rõ giá trị vào Pod template.

**Lưu ý:** tên biến trong Pod spec và key trong Secret không nhất thiết phải giống nhau. Nếu Secret hoặc key bắt buộc bị thiếu, container có thể không khởi động và báo `CreateContainerConfigError`, ví dụ thông báo `couldn't find key`. `optional: true` chỉ phù hợp nếu ứng dụng thực sự chịu được giá trị thiếu.

### 3.2. Nạp nhiều key bằng `envFrom.secretRef`

```yaml
containers:
  - name: api
    image: your-registry/api:version
    envFrom:
      - prefix: APP_
        secretRef:
          name: api-credentials
```

`envFrom` cố gắng chuyển các key của Secret thành biến môi trường. Một số tên key không phù hợp quy tắc đặt tên biến môi trường được Kubernetes/phiên bản sử dụng có thể bị bỏ qua và tạo Event liên quan `InvalidVariableNames`. `prefix` giúp hạn chế xung đột nhưng **không giới hạn nội dung key được đưa vào container**. Đối với quyền tối thiểu, `secretKeyRef` từng key thường dễ rà soát hơn khi container chỉ cần một vài giá trị.

### 3.3. Vì sao biến môi trường không cập nhật khi Secret đổi?

Khi container đang chạy, **biến môi trường thuộc về tiến trình đã được khởi tạo**. Sửa `Secret.data` hoặc `stringData` phía API không tự thay nội dung biến môi trường của tiến trình đó.

```mermaid
flowchart LR
    A["Secret v1"] --> B["Kubelet tạo container"]
    B --> C["Tiến trình có env v1"]
    D["Secret đổi thành v2"] --> E["API cập nhật Secret"]
    E -.-> F["Env của tiến trình cũ vẫn v1"]
    G["Tạo container/Pod mới"] --> H["Env v2"]
```

Với Deployment, cần thay Pod template có chủ đích hoặc `rollout restart` để Pod mới lấy lại env từ Secret hiện tại. Rollout có thể ảnh hưởng traffic, nên phải dùng readiness, nhiều replica hoặc kế hoạch cập nhật thích hợp với yêu cầu hệ thống.

### 3.4. Bề mặt lộ lọt khi dùng env

Giá trị env có thể xuất hiện trong:

- Log khởi động nếu ứng dụng in toàn bộ môi trường hoặc cấu hình.
- Diagnostic endpoint, crash dump, công cụ theo dõi tiến trình hoặc thao tác `kubectl exec` của người có quyền.
- Process con được tiến trình tạo ra và truyền env xuống.
- Một số công cụ debugging, ticket hoặc bản chụp màn hình.

Không đọc/ghi lại biến như `DATABASE_PASSWORD` trong log và không dùng lệnh liệt kê toàn bộ env trên Pod thật chỉ để “kiểm tra xem Secret đã mount chưa”. Để xác minh, ưu tiên quan sát trạng thái Pod, Events và kết quả kết nối được thiết kế không tiết lộ credential.

## 4. Cấp Secret qua volume tệp

Secret volume phù hợp khi ứng dụng cần đọc **tệp** như khóa TLS, chứng thư hoặc credential trên đường dẫn cụ thể. Pod spec dùng `volumes[].secret` và `volumeMounts`:

```yaml
spec:
  containers:
    - name: api
      image: your-registry/api:version
      volumeMounts:
        - name: credentials
          mountPath: /var/run/app-credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: api-credentials
        items:
          - key: token
            path: token
```

Đây là trích đoạn Pod spec. Nếu Secret `api-credentials` có key `token`, nội dung được project thành tệp `/var/run/app-credentials/token`. Khi dùng `items`, chỉ các key được liệt kê mới được project dưới volume đó. Nếu Secret hoặc key bắt buộc thiếu, Pod có thể bị chặn ở bước mount; kiểm tra Events `FailedMount`.

**Không mặc định mọi container cùng Pod sẽ có tệp này.** Chỉ container có `volumeMount` tương ứng mới có mount đó trong filesystem của nó. Tuy nhiên, các container trong cùng Pod không phải ranh giới bảo mật độc lập tuyệt đối; cần đánh giá các quyền `exec`, process namespace, mount khác và mức độ tin cậy của sidecar.

### 4.1. Quyền đọc tệp: `defaultMode`, UID/GID và `fsGroup`

Secret volume thường có quyền file mặc định cho phép chủ sở hữu đọc và có thể cho những tiến trình khác trong container đọc tùy mode. Để giới hạn quyền hơn, có thể chỉ định:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 20001
  containers:
    - name: api
      image: your-registry/api:version
      volumeMounts:
        - name: credentials
          mountPath: /var/run/app-credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: api-credentials
        defaultMode: 0440
```

Đây là **ví dụ phân tích quyền**, không phải manifest chạy độc lập. Với một Pod Linux và runtime hỗ trợ cơ chế nhóm sở hữu volume như mong đợi, `fsGroup` giúp tiến trình thuộc group được phép đọc tệp có group-read. `defaultMode: 0440` là cú pháp bát phân của YAML tương ứng quyền `r--r-----`; khi biểu diễn bằng JSON cần giá trị thập phân `288`. Luôn xác minh permission thực tế trong môi trường của ứng dụng/CSI và không chỉ dựa trên lý thuyết.

**Bẫy phổ biến:** đặt `defaultMode: 0400` (chủ sở hữu root có quyền đọc) nhưng chạy container bằng UID không phải root và không có quyền tương ứng. Khi đó ứng dụng không đọc được tệp dù Pod có thể Running. Giải quyết bằng mode, nhóm và securityContext phù hợp; không bật `privileged` hoặc root chỉ để sửa quyền đọc một file.

### 4.2. Volume có nhận Secret mới khi rotation không?

Với **Secret volume thông thường, không mount qua `subPath`**, kubelet cập nhật nội dung project **sau một khoảng trễ** khi Secret thay đổi. Thời gian phụ thuộc kubelet sync, watch/cache và điều kiện node; **không có bảo đảm cập nhật ngay lập tức**.

Ứng dụng phải thật sự đọc/reload tệp mới. Một tiến trình chỉ đọc tệp lúc startup hoặc giữ file descriptor cũ có thể vẫn dùng credential cũ dù đường dẫn đã có nội dung mới. Do đó rotation không kết thúc ở bước cập nhật API.

**Nếu mount bằng `volumeMounts[].subPath`, tệp Secret sẽ không nhận cập nhật tự động**. Với image cần tệp nằm đúng một đường dẫn đơn, hãy cân nhắc mount cả thư mục ở nơi phù hợp và cập nhật cấu hình ứng dụng, hoặc tạo lại Pod theo quy trình. Với **Secret `immutable: true`**, cũng không có vòng cập nhật nội dung cùng tên như Secret mutable; cần chiến lược tạo Secret mới và thay Pod tham chiếu.

| Cách cấp Secret | Tác động khi Secret đổi | Yêu cầu ứng dụng / vận hành |
| --- | --- | --- |
| `env.secretKeyRef` | Env của container hiện tại **giữ nguyên** | Tạo lại container/Pod để có giá trị mới |
| `envFrom.secretRef` | Các biến env hiện tại **giữ nguyên** | Tạo lại container/Pod |
| Secret volume thường | Nội dung file được làm mới **eventually** | Ứng dụng đọc lại/reload; kiểm tra độ trễ |
| Secret volume qua `subPath` | **Không** tự làm mới file đã mount | Thường phải tạo lại Pod |
| Truy vấn Kubernetes API trực tiếp | Có thể lấy phiên bản mới khi `get/watch` | RBAC, token, retry và logic xử lý thay đổi |

## 5. Phạm vi quyền tối thiểu: bí mật nào tới container nào?

Nguyên tắc **least privilege** phải áp dụng ở nhiều tầng, không chỉ RBAC:

1. **Secret scope:** một Secret chỉ chứa các key cùng nhu cầu bảo vệ/vòng đời; không gom credential của nhiều hệ thống không liên quan.
2. **Namespace scope:** tạo Secret và Pod trong namespace đúng trách nhiệm; Pod reference thông thường không hỗ trợ mount Secret từ namespace khác.
3. **Container scope:** chỉ mount/inject key thiết yếu vào container cần dùng; đừng đưa credential vào sidecar không cần.
4. **File scope:** dùng `items` để project key cần thiết và mode/UID/GID cho phép đúng tiến trình đọc.
5. **Kubernetes API scope:** hạn chế user/ServiceAccount có thể `get/list/watch` Secret hoặc tạo Pod sử dụng Secret.
6. **Node scope:** bảo vệ kubelet, runtime, host namespaces, quyền quản trị node và cơ chế audit.
7. **Vòng đời:** cho phép rotation, thu hồi và kiểm tra chứng cứ không rò rỉ trong log/backup.

### 5.1. Điểm then chốt: Pod mount Secret **không cần** ServiceAccount có `get secrets`

Khi một Pod khai báo `secretKeyRef` hoặc Secret volume, **kubelet** xử lý việc lấy dữ liệu để tạo container/mount volume qua cơ chế ủy quyền của node. Ứng dụng chạy trong container **không cần được cấp Role `get secrets`** chỉ để tiêu thụ Secret bằng hai cách đó.

Điều đó có nghĩa manifest sau hoàn toàn có ý nghĩa:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: your-registry/app:version
      env:
        - name: APP_TOKEN
          valueFrom:
            secretKeyRef:
              name: app-credential
              key: token
```

`automountServiceAccountToken: false` ngăn tự động mount token API của ServiceAccount vào Pod, **không chặn kubelet cung cấp Secret được Pod reference**. Đây là lựa chọn tốt cho ứng dụng không cần gọi API server, vì giảm bề mặt lộ token API không dùng.

**Lưu ý bảo mật quan trọng:** một user có quyền tạo Pod trong namespace có thể thiết kế Pod tham chiếu tới Secret trong namespace đó và khiến tiến trình của họ đọc Secret, **ngay cả khi user không có quyền `get secrets` trực tiếp**. Vì vậy, cần kiểm soát cả quyền **create/update Pods hoặc workload controllers**, Pod admission và phạm vi namespace.

### 5.2. Khi ứng dụng thật sự phải gọi Secret API

Nếu một controller/agent có nghiệp vụ cần đọc **đúng một Secret qua Kubernetes API**, có thể dùng Role giới hạn quyền `get` theo `resourceNames`. Ví dụ dưới đây chỉ để minh họa phân quyền; **không áp dụng cho lab ở mục 8**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-secret-reader
  namespace: secret-delivery-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: single-secret-reader
  namespace: secret-delivery-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["app-credential-lab"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: single-secret-reader-binding
  namespace: secret-delivery-lab
subjects:
  - kind: ServiceAccount
    name: api-secret-reader
    namespace: secret-delivery-lab
roleRef:
  kind: Role
  name: single-secret-reader
  apiGroup: rbac.authorization.k8s.io
```

Role trên **không cấp `list`, `watch`, `create` hoặc `update`**; nó chỉ cho phép `get` Secret có tên chính xác trong namespace. Nếu ứng dụng không cần gọi API, **không tạo các quyền này**. Trong ứng dụng có API client thực sự, token ServiceAccount phải được cấu hình/rotated phù hợp và các request cần được audit.

Không mặc định chuyển RoleBinding thành ClusterRoleBinding: điều đó có thể mở rộng quyền ngoài namespace. `list secrets` thường trả cả nội dung Secret, không chỉ metadata; đây là quyền nhạy cảm.

### 5.3. Kiểm tra quyền nhưng không xem nội dung

```bash
kubectl --context LAB_CONTEXT auth can-i get secrets -n secret-delivery-lab
kubectl --context LAB_CONTEXT auth can-i list secrets -n secret-delivery-lab
kubectl --context LAB_CONTEXT auth can-i create pods -n secret-delivery-lab
kubectl --context LAB_CONTEXT auth can-i get pods/log -n secret-delivery-lab
```

`LAB_CONTEXT` là placeholder; thay bằng context lab đã xác minh. Các câu hỏi trên phản ánh quyền của **danh tính trong kubeconfig**, không tự kiểm tra quyền của ServiceAccount trong Pod. Kiểm tra một SA khác bằng `--as=system:serviceaccount:NAMESPACE:NAME` có thể cần quyền impersonate và cần được tổ chức cho phép.

## 6. Xoay vòng credential mà không gây lộ hoặc gián đoạn ngoài ý muốn

**Rotation** là quá trình thay giá trị bí mật, bảo đảm ứng dụng sử dụng giá trị mới và thu hồi giá trị cũ đúng lúc. Chỉ sửa Secret object chưa phải hoàn thành rotation.

```mermaid
flowchart TD
    A["Tạo credential mới trong hệ thống nguồn"] --> B["Cập nhật Secret hoặc secret manager"]
    B --> C{"Pod dùng Secret theo cách nào?"}
    C -->|Env| D["Rollout/tạo Pod mới"]
    C -->|Volume thường| E["Chờ kubelet project; ứng dụng reload file"]
    C -->|subPath| F["Tạo Pod mới"]
    D --> G["Kiểm chứng request/auth thành công, không log credential"]
    E --> G
    F --> G
    G --> H["Chỉ sau khi xác minh: thu hồi credential cũ"]
```

### Quy trình đề xuất

1. Xác nhận chủ sở hữu Secret, phạm vi ứng dụng, loại credential, thời hạn và quy trình phối hợp với hệ thống phát hành khóa.
2. Tạo credential mới trong nguồn tin cậy; nếu hệ thống cho phép, duy trì **khoảng chồng lấn** khi cả khóa cũ và mới còn hợp lệ để giảm lỗi chuyển đổi.
3. Cập nhật nguồn cấp Secret theo quy trình có kiểm soát. Với GitOps, **không commit giá trị rõ hoặc base64** vào Git; sử dụng secret manager, encryption hoặc cơ chế được phê duyệt.
4. Nếu ứng dụng dùng env, rollout Pod có chủ đích; nếu dùng volume, xác minh file đã được project và ứng dụng thực sự reload. Cần xử lý riêng khi dùng `subPath` hoặc Secret immutable.
5. Quan sát readiness, số request thất bại, kết quả xác thực với hệ thống đích, log/metrics **không chứa giá trị credential**.
6. Chỉ sau khi tất cả workload dùng giá trị mới, thu hồi credential cũ và xác minh không có Pod hay job trì hoãn dùng bản cũ.
7. Ghi lại kết quả, thời điểm, chủ sở hữu và quy trình ứng phó khi cần quay lại; không sao chép bí mật vào biên bản.

**Không khuyến nghị dùng `kubectl create secret --from-literal=TOKEN=<giá trị thật>` như thói quen vận hành**: giá trị có thể rơi vào shell history, danh sách tiến trình hoặc log của công cụ. Việc lưu Secret YAML chứa `stringData` dạng rõ rồi `kubectl apply` cũng có thể làm giá trị rơi vào tệp local, Git hoặc annotation `kubectl.kubernetes.io/last-applied-configuration` của client-side apply. Trong bài lab chỉ dùng chuỗi giả; trên hệ thống thật hãy dùng cách cấp Secret đã được bảo mật và đánh giá theo môi trường.

### 6.1. Secret immutable và đặt tên theo phiên bản

`immutable: true` ngăn sửa `data`/`binaryData` trong object. Nếu cần rotation, tạo Secret **mới** (ví dụ tên versioned do pipeline quản lý), cập nhật Pod reference và rollout; chỉ dọn Secret cũ sau khi không còn Pod tham chiếu và đã xác minh dữ liệu ngoài cluster.

Khi xóa/tạo lại Secret immutable với cùng tên, các Pod hiện tại **không được bảo đảm nhận dữ liệu mới** trong volume; phải lên kế hoạch tạo lại Pod. Đặt tên theo version hoặc hash giúp đối chiếu revision nào dùng key nào mà không đưa giá trị bí mật vào tên/annotation.

## 7. Mẫu manifest an toàn và những anti-pattern cần tránh

### 7.1. Chỉ cấp key cần thiết, không mount token API thừa

Một Pod ứng dụng có thể dùng đồng thời env và volume để cấp **hai key khác nhau** nhưng không nhất thiết nên dùng cả hai cho cùng credential. Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: illustrative-consumer
  namespace: demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: your-registry/app:version
      env:
        - name: SERVICE_PASSWORD
          valueFrom:
            secretKeyRef:
              name: service-auth
              key: password
      volumeMounts:
        - name: service-ca
          mountPath: /var/run/service-ca
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: service-ca
      secret:
        secretName: service-auth
        items:
          - key: ca.crt
            path: ca.crt
```

Manifest này chỉ để minh họa; `image`, Secret và namespace là placeholder, không thể chạy độc lập. Trong hệ thống thực, nếu `ca.crt` là chứng thư CA công khai, có thể phân loại và lưu riêng trong ConfigMap. Quan trọng là **chỉ những thành phần và key cần thiết** được truyền vào container.

### 7.2. Checklist các anti-pattern

| Anti-pattern | Vì sao nguy hiểm | Hướng thay thế |
| --- | --- | --- |
| Commit Secret YAML có giá trị thật trong `stringData` | Lộ plaintext trong Git và bản sao/backup | Secret manager hoặc quy trình mã hóa được tổ chức duyệt |
| Coi `data` base64 là mã hóa bảo mật | Người đọc có thể giải mã ngay | Encryption at rest + RBAC + bảo vệ lifecycle |
| In toàn bộ env hoặc `cat` file Secret vào log/ticket | Credential rò ra hệ thống tập trung | Kiểm tra trạng thái/khả năng auth, không in giá trị |
| Dùng `envFrom` để cấp cả Secret nhiều key cho mọi container | Mở rộng phạm vi lộ và khó audit | `secretKeyRef` từng key, mount `items` cụ thể |
| Cấp `cluster-admin` để Pod mount Secret | Pod mount không cần app có `get secrets` | Không cấp API role nếu không cần; giới hạn quyền tạo Pod |
| Mount token ServiceAccount cho ứng dụng không gọi API | Tăng một credential không cần thiết trong Pod | `automountServiceAccountToken: false` |
| Dùng `subPath` rồi kỳ vọng Secret file tự đổi | Không nhận update tự động | Mount thư mục thường hoặc tạo lại Pod |
| Rotation bằng cách thay Secret API nhưng không restart env consumer | Pod cũ tiếp tục dùng credential cũ | Kiểm tra cách tiêu thụ, rollout/reload đúng chỗ |
| Để một Secret chứa mọi credential của tổ chức | Một sự cố làm lộ phạm vi lớn | Tách theo ứng dụng, mục đích, namespace và vòng đời |
| Bật `privileged`/`hostPath` để sửa lỗi permission Secret | Mở quyền host quá rộng | Điều chỉnh mode, UID/GID, fsGroup và security policy |

## 8. Lab: quan sát env cố định và volume đổi sau rotation giả lập

**Mục tiêu:** tạo một Secret **hoàn toàn giả** có key `DEMO_TOKEN` mang chuỗi `lab-v1-placeholder`; một Deployment đọc key đó qua env và qua volume. Sau khi cập nhật thành `lab-v2-placeholder`, chương trình **chỉ in dấu hiệu so sánh**, **không in giá trị Secret**. Điều này chứng minh file có thể đổi trong khi env giữ nguyên; sau rollout restart, cả hai phản ánh phiên bản mới.

Lab chỉ dùng cluster **kind/minikube hoặc môi trường thử nghiệm được cấp phép** và namespace riêng. Hai chuỗi mẫu **không phải credential thật**, không được dùng để đăng nhập dịch vụ nào. Nếu đang làm việc trên production hoặc namespace chia sẻ, **không chạy các bước tạo/xóa dưới đây**.

### Bước 1 — Kiểm tra context, node và namespace

Thay `LAB_CONTEXT` bằng context lab thực tế sau khi kiểm tra:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace secret-delivery-lab
```

Nếu namespace chưa tồn tại, `NotFound` là bình thường. Nếu tên đã được người khác sử dụng, chọn một namespace khác và thay đồng nhất trong manifest/lệnh; không xóa namespace có sẵn.

### Bước 2 — Tạo Secret giả và Deployment không có quyền API

Lưu manifest sau thành `secret-delivery-demo.yaml` trên máy thực hành:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secret-delivery-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: secret-lab-app
  namespace: secret-delivery-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Secret
metadata:
  name: app-credential-lab
  namespace: secret-delivery-lab
type: Opaque
stringData:
  DEMO_TOKEN: "lab-v1-placeholder"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-consumer
  namespace: secret-delivery-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-consumer
  template:
    metadata:
      labels:
        app: secret-consumer
    spec:
      serviceAccountName: secret-lab-app
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        fsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                if [ "$DEMO_TOKEN" = "lab-v2-placeholder" ]; then
                  env_is_v2=yes
                else
                  env_is_v2=no
                fi
                if grep -qx "lab-v2-placeholder" /var/run/app-secret/token; then
                  file_is_v2=yes
                else
                  file_is_v2=no
                fi
                echo "env_is_v2=$env_is_v2 file_is_v2=$file_is_v2"
                sleep 5
              done
          env:
            - name: DEMO_TOKEN
              valueFrom:
                secretKeyRef:
                  name: app-credential-lab
                  key: DEMO_TOKEN
          volumeMounts:
            - name: app-secret
              mountPath: /var/run/app-secret
              readOnly: true
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -r /var/run/app-secret/token"]
            periodSeconds: 5
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-secret
          secret:
            secretName: app-credential-lab
            defaultMode: 0440
            items:
              - key: DEMO_TOKEN
                path: token
```

Giải thích thiết kế lab:

- Secret chỉ chứa một **chuỗi giả**; manifest có giá trị rõ vì mục tiêu là học cơ chế. **Không sao chép pattern `stringData` chứa credential thật vào Git.**
- ServiceAccount riêng **không được cấp Role/RoleBinding**, và `automountServiceAccountToken: false` ở cả SA/Pod. Pod vẫn tiêu thụ Secret qua kubelet.
- Secret chỉ được mount vào container `reader`; volume `defaultMode: 0440`, `fsGroup: 65534` và UID/GID không root cho phép tiến trình đọc file theo mô hình Linux thông thường.
- `readOnlyRootFilesystem: true`, `capabilities.drop: ALL`, `allowPrivilegeEscalation: false`, `seccompProfile: RuntimeDefault` phù hợp bài lab không cần đặc quyền.
- Shell chỉ kiểm tra Secret có bằng **giá trị placeholder của v2** hay chưa và in `yes/no`; **không xuất nội dung token**. Cách so sánh giá trị mẫu này chỉ dành cho học tập, **không hardcode credential thật vào image/Pod template**.

### Bước 3 — Triển khai và xem log an toàn

```bash
kubectl --context LAB_CONTEXT apply -f secret-delivery-demo.yaml
kubectl --context LAB_CONTEXT -n secret-delivery-lab rollout status deployment/secret-consumer --timeout=120s
kubectl --context LAB_CONTEXT -n secret-delivery-lab get secret app-credential-lab -o name
kubectl --context LAB_CONTEXT -n secret-delivery-lab get pods -l app=secret-consumer -o wide
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs deployment/secret-consumer -c reader --tail=10
```

Kỳ vọng khi Secret v1:

```text
env_is_v2=no file_is_v2=no
env_is_v2=no file_is_v2=no
```

**Chú ý:** bài lab cố ý **không dùng** `kubectl get secret -o yaml`, `printenv` hoặc `cat /var/run/app-secret/token`. Người học chỉ kiểm tra object tồn tại, Pod Ready và dấu hiệu logic không chứa credential.

### Bước 4 — Xoay vòng giá trị giả mà không tạo Pod mới

Trong file `secret-delivery-demo.yaml` trên máy lab, **chỉ đổi**:

```yaml
stringData:
  DEMO_TOKEN: "lab-v2-placeholder"
```

Sau đó áp dụng lại nguồn manifest:

```bash
kubectl --context LAB_CONTEXT apply -f secret-delivery-demo.yaml
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs deployment/secret-consumer -c reader --follow --tail=12
```

Đầu tiên bạn có thể vẫn thấy `no/no`. Sau khi kubelet cập nhật Secret volume, log sẽ có dạng:

```text
env_is_v2=no file_is_v2=no
env_is_v2=no file_is_v2=yes
env_is_v2=no file_is_v2=yes
```

Đây là **kết quả minh họa**. Thời gian đồng bộ volume không cố định; tùy chu kỳ kubelet/watch/cache và trạng thái node. **Env vẫn không đổi** vì container hiện tại được khởi tạo bằng `lab-v1-placeholder`. Dừng `--follow` bằng `Ctrl+C`; điều này chỉ dừng việc xem log.

Xác minh Deployment không cần rollout chỉ vì Secret đổi:

```bash
kubectl --context LAB_CONTEXT -n secret-delivery-lab get deployment secret-consumer -o wide
kubectl --context LAB_CONTEXT -n secret-delivery-lab get pods -l app=secret-consumer -o wide
```

### Bước 5 — Tạo lại Pod để env nhận v2

```bash
kubectl --context LAB_CONTEXT -n secret-delivery-lab rollout restart deployment/secret-consumer
kubectl --context LAB_CONTEXT -n secret-delivery-lab rollout status deployment/secret-consumer --timeout=120s
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs deployment/secret-consumer -c reader --tail=10
```

Kỳ vọng:

```text
env_is_v2=yes file_is_v2=yes
```

Pod mới có env lấy từ Secret v2 và volume mới chứa dữ liệu v2. Trong production, quá trình này phải đi qua hệ thống quản lý trạng thái mong muốn (GitOps/Helm/pipeline) và chiến lược rollout phù hợp SLO. **Không dùng kết quả so sánh placeholder làm phương pháp xác thực credential thật**; nên kiểm chứng bằng request nghiệp vụ có quyền hạn và log đã che dữ liệu nhạy cảm.

### Bước 6 — Dọn tài nguyên

Chỉ xóa namespace `secret-delivery-lab` nếu chắc chắn **do bạn tạo riêng cho bài và không có resource của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace secret-delivery-lab
kubectl --context LAB_CONTEXT -n secret-delivery-lab get deployments,pods,serviceaccounts,secrets
kubectl --context LAB_CONTEXT delete namespace secret-delivery-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/secret-delivery-lab --timeout=120s
```

Nếu dùng namespace chia sẻ, chỉ xóa các đối tượng do bài tạo theo tên/owner đã kiểm tra, **không xóa cả namespace**. File manifest trên máy local không bị xóa bởi `kubectl delete namespace`; vì lab chỉ chứa chuỗi giả nên có thể dọn như file lab thông thường. Với Secret thật, cần quy trình thu hồi/cleanup credential, bản sao và backup độc lập.

## 9. Chẩn đoán lỗi khi Pod không đọc được Secret

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| `CreateContainerConfigError` | Secret/key trong `secretKeyRef` không tồn tại hoặc tên sai | `describe pod`, Events, Pod spec, đối chiếu tên/key/namespace |
| `FailedMount` / Pod kẹt `ContainerCreating` | Secret volume hoặc `items` thiếu key, lỗi kubelet/mount | `describe pod`, trạng thái node/kubelet, quyền và tham chiếu volume |
| Ứng dụng báo `Permission denied` khi đọc file | `defaultMode` quá chặt, UID/GID/fsGroup không phù hợp | Kiểm tra securityContext và thiết kế quyền, không bật privileged tùy tiện |
| Secret đổi nhưng env vẫn cũ | Env chỉ lấy tại thời điểm tạo container | Kiểm tra revision, rollout có chủ đích và trạng thái Pod mới |
| File volume chưa đổi ngay | Kubelet sync/cache trễ hoặc Secret immutable | Đối chiếu cách mount/Secret type, chờ chu kỳ thích hợp |
| File volume không bao giờ cập nhật | Mount `subPath` hoặc ứng dụng giữ file descriptor cũ | Chuyển sang mount thư mục/reload hoặc tạo lại Pod |
| Pod Ready nhưng xác thực thất bại sau rotation | Ứng dụng chưa reload, credential cũ bị thu hồi sớm hoặc dữ liệu chưa đồng bộ | Xem auth failure không log token, phối hợp hệ thống phát hành khóa |
| Secret có ở namespace khác nhưng Pod không tìm thấy | Native Secret reference giới hạn trong namespace của Pod | Cấp Secret đúng namespace bằng cơ chế quản lý được phê duyệt |
| `Forbidden` khi ứng dụng gọi Secret API | ServiceAccount thiếu RBAC `get` hoặc token API không được mount | Chỉ cấp quyền API nếu app thật sự cần gọi API; phân biệt với volume/env |
| `Forbidden` khi người vận hành `get secret` | Quyền user không đủ | Đánh giá quyền cần thiết, không cấp `cluster-admin` tùy tiện |
| Pod mount được Secret nhưng sidecar không thấy file | Sidecar không có `volumeMount` tương ứng | Chỉ mount nếu sidecar thật sự cần; không mở rộng quyền để debug |
| Secret xuất hiện trong logs/CI/ticket | Ứng dụng hoặc pipeline làm rò rỉ dữ liệu | Ngăn phát tán, phân loại sự cố, rotate credential và audit |

Lệnh chẩn đoán ưu tiên **không in Secret**:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n secret-delivery-lab get secret app-credential-lab -o name
kubectl --context LAB_CONTEXT -n secret-delivery-lab get deployment secret-consumer -o yaml
kubectl --context LAB_CONTEXT -n secret-delivery-lab get pods -l app=secret-consumer -o wide
kubectl --context LAB_CONTEXT -n secret-delivery-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n secret-delivery-lab describe deployment secret-consumer
```

**Lưu ý:** `get deployment -o yaml` thường chỉ hiển thị **tham chiếu Secret**, không hiển thị giá trị Secret, nhưng vẫn có thể chứa giá trị nhạy cảm nếu ai đó đã ghi trực tiếp vào env hoặc annotation. Trước khi chia sẻ output chẩn đoán, phải rà soát các trường có thể chứa dữ liệu bí mật. Không dùng `kubectl get secret -o yaml` hoặc in toàn bộ env trong kênh log/ticket không an toàn.

Khi cần xem một Pod cụ thể:

```bash
kubectl --context LAB_CONTEXT -n secret-delivery-lab describe pod TEN_POD
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs pod/TEN_POD -c reader --tail=50
```

`TEN_POD` là placeholder thay bằng tên từ `get pods`. Lệnh `logs` chỉ nên dùng khi bạn đã xác minh ứng dụng không in credential; với log thực tế chưa được kiểm soát, áp dụng biện pháp bảo vệ/che dữ liệu theo quy trình tổ chức.

## 10. Quy trình thiết kế quyền tối thiểu trong production

### 10.1. Tách quyền theo lớp

| Lớp | Câu hỏi bắt buộc | Biện pháp |
| --- | --- | --- |
| Tổ chức/ứng dụng | Ai sở hữu credential và thời hạn? | Phân loại, rotation, thu hồi, audit |
| Namespace | Workload nào thật sự cần Secret? | Namespace và policy phù hợp, tránh chia sẻ không cần |
| Pod/container | Key nào được inject/mount? | `secretKeyRef` cụ thể hoặc `items`, chỉ mount cho container cần |
| File/tiến trình | UID/GID nào đọc được? | `defaultMode`, `fsGroup`, non-root, read-only mount |
| API | Ứng dụng có gọi Kubernetes API để đọc Secret không? | Mặc định không cấp RBAC; nếu cần `get` theo `resourceNames` |
| ServiceAccount | Token API có cần mount không? | `automountServiceAccountToken: false` khi không dùng API |
| Người quản trị | Ai được `get/list secrets`, tạo Pod hoặc exec vào Pod? | RBAC, admission, audit, phân nhiệm |
| Node/runtime | Ai có quyền trên host và kubelet? | Bảo vệ node, hạn chế privileged/hostPath và quyền root |
| Lưu trữ | Secret được mã hóa ở đâu? | Encryption at rest, KMS phù hợp, kiểm soát backup |
| Triển khai | Giá trị có lọt vào Git/CI không? | Secret manager, mã hóa cấu hình, log redaction |

### 10.2. Cân nhắc secret manager và tích hợp ngoài cluster

Secret dạng Kubernetes API object phù hợp nhiều ứng dụng, nhưng tổ chức có thể yêu cầu cấp credential ngắn hạn, tự động rotation, audit tập trung và chính sách truy cập chặt. Khi đó có thể dùng **external secret manager**, controller đồng bộ Secret hoặc **Secrets Store CSI Driver**. Các thành phần này **không được mặc định cài sẵn**, và cách ứng dụng nhận cập nhật phụ thuộc provider/driver; cần kiểm chứng riêng thay vì áp dụng mặc định quy tắc native Secret volume cho mọi integration.

Dù dùng phương án nào, nguyên tắc vẫn là **chỉ cấp giá trị cần thiết, qua kênh phù hợp, cho workload đúng danh tính, trong thời gian cần thiết**.

## 11. Tình huống luyện tập và tổng kết

1. **Pod dùng `env.secretKeyRef` để đọc password; Secret được cập nhật thành password mới. Container đang chạy có đổi env không?** Không. Cần tạo lại container/Pod, rồi xác nhận ứng dụng nhận giá trị mới.
2. **Ứng dụng đọc private key từ Secret volume thường và hỗ trợ reload file. Có cần rollout luôn không?** Không nhất thiết; file có thể được cập nhật sau trễ, nhưng phải xác nhận kubelet đã project và ứng dụng thực sự reload. Nếu dùng `subPath`, cần kế hoạch tạo Pod mới.
3. **Một ServiceAccount không có `get secrets`, Pod vẫn mount Secret được không?** Có thể. Kubelet cấp Secret theo Pod reference; ứng dụng không cần API permission chỉ để dùng env/volume.
4. **User không được `get secret` nhưng được `create pods` trong namespace. Có rủi ro truy cập Secret không?** Có. User có thể tạo Pod tham chiếu Secret rồi đọc qua tiến trình, nên phải kiểm soát cả quyền tạo workload và admission.
5. **Vì sao `data` base64 của Secret chưa đủ an toàn?** Vì base64 chỉ là biểu diễn dữ liệu; người đọc object có thể giải mã. Cần RBAC, encryption at rest, bảo vệ node và quy trình vận hành.
6. **Container non-root không đọc được file Secret có `defaultMode: 0400`. Nên bật privileged?** Không. Đánh giá UID/GID, `fsGroup` và mode tối thiểu phù hợp.
7. **Một Pod chỉ gửi request ra API bên ngoài bằng token được mount. Có cần mount ServiceAccount token của Kubernetes không?** Không nếu không gọi Kubernetes API. Dùng `automountServiceAccountToken: false`.
8. **Secret `immutable: true` có thể patch `data` để xoay vòng không?** Không. Tạo Secret mới/đổi tham chiếu và rollout theo quy trình.
9. **Có nên dùng `envFrom.secretRef` cho Secret chứa mười credential khi ứng dụng chỉ cần một key?** Không nên. `secretKeyRef` một key giới hạn phạm vi tốt hơn.
10. **Sau khi cập nhật Secret, lúc nào được thu hồi credential cũ?** Khi đã xác minh các Pod/Job có liên quan dùng giá trị mới và hoạt động đúng; kiểm tra hệ thống phát hành và khoảng chồng lấn.
11. **Có thể kiểm chứng Secret an toàn bằng `kubectl logs` hiển thị password không?** Không. Kiểm tra sự hiện diện, trạng thái và request xác thực có kiểm soát, không in giá trị credential.

### Ghi nhớ

- **Secret không đồng nghĩa mã hóa tuyệt đối**: `data` là base64, còn an toàn phụ thuộc RBAC, encryption at rest, node và quy trình.
- **Env cố định theo vòng đời container; Secret volume thường cập nhật eventual**, nhưng `subPath` và các ứng dụng không reload sẽ không tự nhận giá trị mới.
- **Pod mount Secret không đòi ServiceAccount có `get secrets`**. Hạn chế quyền đọc Secret **và quyền tạo/sửa Pod** có thể mount nó.
- **Giảm bề mặt credential:** chỉ một số key cần thiết, chỉ container cần dùng, token API không cần thì không mount, file permission vừa đủ.
- **Rotation là quy trình đầu-cuối:** cập nhật nguồn, chuyển Pod/ứng dụng, xác minh xác thực rồi thu hồi credential cũ.
- **Không bao giờ dùng credential thật trong lab hoặc log**, không commit `stringData` rõ/base64 lên Git và không biến `kubectl get secret -o yaml` thành cách chẩn đoán thông thường.

Một thiết kế cấp Secret an toàn không bắt đầu từ câu hỏi “làm thế nào để Pod nhìn thấy giá trị?”, mà từ câu hỏi **“Pod nào, container nào, danh tính nào và trong bao lâu thật sự cần giá trị đó?”**. Khi trả lời được, việc chọn env hay volume và triển khai quyền tối thiểu sẽ rõ ràng hơn, giúp Kubernetes vận hành an toàn qua các lần triển khai, cập nhật và khắc phục sự cố.
