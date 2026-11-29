# Vai trò ConfigMap và ranh giới với dữ liệu bí mật

## 1. Vì sao Kubernetes cần ConfigMap?

Một ứng dụng thường cần cấu hình khác nhau giữa môi trường phát triển, kiểm thử và sản xuất: địa chỉ dịch vụ nội bộ, mức ghi log, thời gian timeout, cờ bật tính năng hoặc nội dung một tệp cấu hình. Nếu ghi cứng tất cả vào image, mỗi thay đổi nhỏ đều có thể buộc bạn build lại image, làm khó việc quản lý phiên bản và đưa cấu hình của từng môi trường vào mã nguồn.

**ConfigMap** là một API object của Kubernetes lưu trữ **dữ liệu cấu hình không bí mật** ở dạng cặp khóa–giá trị. Pod có thể tham chiếu ConfigMap để nhận biến môi trường hoặc đọc các tệp được mount vào container; ứng dụng cũng có thể đọc ConfigMap qua Kubernetes API nếu danh tính của nó được cấp quyền thích hợp.

Ví dụ:

- `LOG_LEVEL=info` và `FEATURE_NEW_UI=false` có thể nằm trong ConfigMap.
- `API_BASE_URL=http://catalog.default.svc.cluster.local` có thể là cấu hình không chứa credential.
- **Mật khẩu database, API token, private key, OAuth client secret, kubeconfig có thông tin xác thực** không được đặt trong ConfigMap; chúng cần được phân loại và quản lý như dữ liệu bí mật.

Bài thuộc chương **ConfigMap** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong hành trình vận hành Pod, Deployment, Service, networking, lưu trữ, RBAC và autoscaling, ConfigMap là công cụ quan trọng để tách **trạng thái cấu hình mong muốn** khỏi image, đồng thời cần hiểu giới hạn cập nhật và bảo mật để triển khai, giám sát, khắc phục sự cố an toàn.

Sau bài học, bạn cần:

1. Giải thích ConfigMap dùng để làm gì và khác Secret ở điểm nào.
2. Đọc đúng `data`, `binaryData`, tên, namespace và cách tham chiếu từ Pod.
3. Phân biệt hành vi cập nhật khi dùng **biến môi trường** và **volume ConfigMap**.
4. Nhận diện rủi ro lộ thông tin, quyền RBAC, cơ chế GitOps, `immutable` và giới hạn kích thước.
5. Thực hành một lab không dùng thông tin bí mật, quan sát cấu hình file cập nhật nhưng biến môi trường không đổi cho đến khi tạo lại Pod.

## 2. Cấu trúc một ConfigMap

ConfigMap là đối tượng Kubernetes **có phạm vi namespace**. Pod sử dụng nó thông thường phải nằm trong **cùng namespace** với ConfigMap được tham chiếu; tên trong `configMapKeyRef` hoặc `volumes[].configMap.name` được giải quyết trong namespace của Pod, không thể tùy ý chỉ tới ConfigMap ở namespace khác.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: application-settings
  namespace: demo
  labels:
    app.kubernetes.io/name: catalog-api
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_UI: "false"
  SERVICE_URL: "http://catalog.demo.svc.cluster.local"
  application.yaml: |
    server:
      requestTimeoutMs: 3000
    cache:
      enabled: true
```

Trường `data` chứa các cặp khóa–giá trị **chuỗi UTF-8**. Cách Kubernetes giữ các giá trị **không** làm chúng trở thành biến môi trường hay file một cách tự động: chính Pod spec phải quyết định cách tiêu thụ.

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `metadata.name` | Tên để Pod tham chiếu ConfigMap | Phân biệt với tên Secret hoặc tài nguyên khác |
| `metadata.namespace` | Phạm vi tồn tại của object | Không dùng trực tiếp chéo namespace qua Pod reference thông thường |
| `metadata.labels/annotations` | Metadata phục vụ quản lý, truy vấn và GitOps | Không đặt credential trong annotation |
| `data` | Các giá trị chuỗi UTF-8 | Có thể trở thành biến môi trường hoặc nội dung file |
| `binaryData` | Các giá trị byte biểu diễn bằng **base64** trong YAML/JSON | Base64 là mã hóa biểu diễn, **không phải mã hóa bảo mật** |
| `immutable: true` | Cấm sửa `data`/`binaryData` sau khi đã đặt immutable | Muốn đổi nội dung phải tạo object khác hoặc xóa/tạo lại và xử lý Pod tham chiếu |

**Giới hạn:** một ConfigMap có giới hạn kích thước khoảng **1 MiB cho dữ liệu của object**; không dùng ConfigMap để giữ cả file nhị phân lớn, bản backup, artifact hay dữ liệu ứng dụng thay đổi liên tục. Chọn object storage, PVC hoặc hệ thống lưu trữ phù hợp cho loại dữ liệu đó.

### 2.1. `binaryData` không có nghĩa là an toàn hơn

Ví dụ byte `hello` có thể biểu diễn như sau:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: binary-example
  namespace: demo
binaryData:
  banner.bin: "aGVsbG8="
```

Giá trị `aGVsbG8=` chỉ là chuỗi base64 của byte `hello`. Người có quyền đọc ConfigMap có thể giải mã dễ dàng. Mục đích `binaryData` là hỗ trợ dữ liệu byte không biểu diễn phù hợp bằng chuỗi UTF-8, **không phải che giấu bí mật**. Không dùng cùng một key ở cả `data` và `binaryData`.

### 2.2. ConfigMap lưu cấu hình, không lưu trạng thái kinh doanh

Một ConfigMap được Kubernetes lưu như **API object có quản lý vòng đời**, không phải database ứng dụng. Không ghi session, lượt mua hàng, file tạm hoặc log theo từng request vào ConfigMap: dữ liệu thay đổi nhanh có thể làm tăng tải API server/etcd, khiến các bản cập nhật xung đột và khó bảo đảm tính nhất quán. Với ứng dụng cần trạng thái dài hạn, sử dụng cơ sở dữ liệu hoặc storage thích hợp.

## 3. Ranh giới quan trọng: ConfigMap so với Secret

Kubernetes có API object **Secret** để lưu và phân phối **dữ liệu bí mật** cho workload, chẳng hạn token, mật khẩu hoặc khóa. Tuy nhiên, **Secret không phải két an toàn tuyệt đối**: bản thân việc lưu dữ liệu vào Secret chỉ là một phần của thiết kế bảo mật.

| Tiêu chí | ConfigMap | Secret |
| --- | --- | --- |
| Mục đích | Cấu hình **không bí mật** | Dữ liệu nhạy cảm cần quyền truy cập và kiểm soát chặt |
| Kiểu dữ liệu | `data` là chuỗi UTF-8; `binaryData` là byte dạng base64 | `data` thường là byte dạng base64, `stringData` thuận tiện khai báo chuỗi |
| Tính bí mật tự động | **Không** | Không được bảo đảm chỉ nhờ object type; cần RBAC, encryption at rest và bảo vệ node/runtime |
| Sử dụng trong Pod | Biến môi trường, tệp volume, API | Biến môi trường, tệp volume, API hoặc tích hợp quản lý bí mật |
| Mức độ cần hạn chế truy cập | Phù hợp độ nhạy của cấu hình | Thường phải nghiêm ngặt hơn nhiều |
| Có thể commit giá trị lên Git? | Có, **nếu đã phân loại là không bí mật** | Không commit credential dạng rõ/base64; dùng hệ thống mã hóa/tích hợp secrets phù hợp |
| Cập nhật tự động qua env? | Không, cần tạo lại container/Pod để nhận env mới | Tương tự: env không tự cập nhật |

**Base64 không phải encryption.** Một trường `data.password` của Secret được biểu diễn base64 trong YAML có thể giải mã ngay nếu ai đó đọc được object. Kubernetes hỗ trợ **mã hóa dữ liệu Secret khi lưu trữ (encryption at rest)** khi cluster được cấu hình phù hợp; không nên mặc định cơ chế đó luôn đang bật. Dữ liệu còn cần bảo vệ ở API access, node/kubelet, memory, log và quy trình sao lưu.

### 3.1. Phân loại theo tính nhạy cảm, không theo định dạng

| Ví dụ | Lưu ở đâu? | Vì sao |
| --- | --- | --- |
| `LOG_LEVEL=debug` | ConfigMap | Cấu hình hành vi, không phải credential |
| `FEATURE_CHECKOUT_V2=true` | ConfigMap | Cờ tính năng không chứa bí mật |
| URL DNS nội bộ không kèm mật khẩu/token | Thường là ConfigMap | Vẫn xem xét độ nhạy của topology theo tổ chức |
| Database **hostname/port** | Có thể ConfigMap | Chỉ khi không nhúng username/password nhạy cảm |
| Database password | Secret hoặc secret manager được phê duyệt | Là credential |
| Bearer token, API key, OAuth client secret | Secret/secret manager | Cho phép truy cập tài nguyên khác |
| TLS private key | Secret hoặc hệ thống quản lý khóa phù hợp | Có thể dùng để giả mạo danh tính |
| Kubeconfig chứa token/client key | Quản lý như bí mật | Không được phân loại là cấu hình công khai |
| Chứng thư CA **công khai**, không có private key | Có thể ConfigMap | Dữ liệu không nhất thiết bí mật; kiểm soát tính toàn vẹn vẫn quan trọng |

Một file như `application.properties` có thể chứa cả URL và password. **Không đặt nguyên cả file vào ConfigMap** chỉ vì phần lớn khóa không nhạy cảm: tách file cấu hình không bí mật và nguồn cung cấp credential thành các cơ chế riêng, hoặc thiết kế ứng dụng đọc nhiều nguồn cấu hình.

### 3.2. Threat model: “Chuyển sang Secret” chưa đủ

- Người có quyền `get` hoặc `list` Secret trong namespace có thể truy cập nội dung; `list` trả dữ liệu đối tượng, không chỉ tên.
- Người có quyền tạo/sửa Pod trong namespace đôi khi có thể khiến Pod của họ mount Secret trong namespace dù bản thân không được `get secrets` trực tiếp; phải đánh giá cả quyền quản lý workload và admission.
- Pod đã mount credential có thể vô tình ghi chúng vào log, crash report hoặc file kết xuất.
- Cluster administrator hoặc người có quyền truy cập node/runtime nhạy cảm có thể có khả năng nhìn thấy dữ liệu Secret đang được sử dụng.
- GitOps/CI/CD, backup, ticket, terminal history và công cụ chẩn đoán cũng là đường lộ dữ liệu.

Vì vậy, cần áp dụng **RBAC tối thiểu, chính sách tạo Pod, quản lý token, encryption at rest, giới hạn quyền node và kiểm toán**. Với credential có yêu cầu vòng đời nâng cao, có thể dùng secret manager chuyên dụng hoặc tích hợp CSI/External Secrets được tổ chức kiểm soát; lựa chọn phải phù hợp kiến trúc và không mặc định các plugin này đã có trong cluster.

## 4. ConfigMap vào container bằng biến môi trường

Khi ứng dụng đọc cấu hình lúc khởi động, biến môi trường là cách sử dụng đơn giản. Có hai phương án chính.

### 4.1. Một key qua `configMapKeyRef`

```yaml
containers:
  - name: app
    image: your-registry/app:version
    env:
      - name: LOG_LEVEL
        valueFrom:
          configMapKeyRef:
            name: application-settings
            key: LOG_LEVEL
```

Đây là **đoạn container spec**, không phải manifest Pod hoàn chỉnh; tên image chỉ minh họa. Khi kubelet tạo container, `LOG_LEVEL` lấy từ `data.LOG_LEVEL` của ConfigMap cùng namespace.

Nếu ConfigMap hoặc key bắt buộc không tồn tại, container có thể không khởi động và Pod báo lỗi như `CreateContainerConfigError`. Có thể khai báo `optional: true` khi thiết kế ứng dụng thật sự xử lý được giá trị thiếu; không dùng `optional` để che cấu hình sai.

### 4.2. Nhiều key qua `envFrom`

```yaml
containers:
  - name: app
    image: your-registry/app:version
    envFrom:
      - configMapRef:
          name: application-settings
```

`envFrom` cố gắng chuyển các key hợp lệ thành biến môi trường, thuận tiện khi nhiều giá trị có tên phù hợp. Tuy nhiên, key như `application.yaml` thường **không phải tên biến môi trường hợp lệ đối với mọi runtime/phiên bản cấu hình**; Kubernetes có thể bỏ qua key không hợp lệ và tạo Event cảnh báo `InvalidVariableNames` thay vì chuyển toàn bộ. Đừng giả định mọi file-like key đều trở thành env.

Có thể dùng `prefix` để tránh xung đột tên biến:

```yaml
envFrom:
  - prefix: APP_
    configMapRef:
      name: app-env
```

Nếu nhiều nguồn cung cấp cùng biến, cần hiểu thứ tự và quy tắc ưu tiên; giá trị khai báo tường minh trong `env` thường được ưu tiên so với nguồn `envFrom`. Để dễ vận hành, tốt nhất thiết kế tên không xung đột.

### 4.3. Thay ConfigMap có thay env trong container đang chạy không?

**Không.** Biến môi trường được xác định khi container được tạo. Nếu `ConfigMap.data.LOG_LEVEL` đổi từ `info` sang `debug`, tiến trình trong container **không nhận giá trị env mới tự động**. Cần tạo lại container/Pod thông qua rollout, ví dụ trên Deployment:

```bash
kubectl --context LAB_CONTEXT -n configmap-lab rollout restart deployment/config-reader
kubectl --context LAB_CONTEXT -n configmap-lab rollout status deployment/config-reader
```

Các lệnh chỉ có ý nghĩa sau khi bài lab tạo Deployment `config-reader`. Trên production, việc rollout phải đi qua nguồn trạng thái mong muốn và quy trình thay đổi; `rollout restart` có thể thay Pod và ảnh hưởng traffic.

## 5. ConfigMap vào container bằng volume tệp

Ứng dụng cần đọc một file cấu hình (chẳng hạn `application.yaml` hoặc `nginx.conf`) có thể mount ConfigMap thành **volume**. Kubernetes tạo file trong mount path, với tên file thường lấy theo tên key.

```yaml
spec:
  containers:
    - name: app
      image: your-registry/app:version
      volumeMounts:
        - name: app-config
          mountPath: /etc/app-config
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: application-settings
        items:
          - key: application.yaml
            path: application.yaml
```

**Đây chỉ là trích đoạn Pod spec**. Theo ví dụ, dữ liệu của `data.application.yaml` được mount tại `/etc/app-config/application.yaml`. Trường `items` chỉ chọn những key cần trình bày làm file; nếu yêu cầu một key không tồn tại và không dùng cơ chế tùy chọn phù hợp, quá trình tạo/mount Pod có thể thất bại.

### 5.1. Volume có thể nhận cập nhật sau khi ConfigMap đổi

Với **volume ConfigMap thông thường, không dùng `subPath`**, kubelet cập nhật nội dung được project vào Pod **sau một khoảng trễ**. Độ trễ phụ thuộc chu kỳ đồng bộ kubelet và cơ chế cache/watch; **không có cam kết một giá trị thời gian áp dụng tức thì trên mọi cluster**.

Muốn ứng dụng thật sự sử dụng cấu hình mới cần xem **cách tiến trình đọc file**:

- Nếu tiến trình **mở/đọc lại file mỗi lần**, nó có thể quan sát nội dung mới sau khi volume được làm mới.
- Nếu tiến trình chỉ đọc file **một lần lúc startup**, nó sẽ tiếp tục giữ cấu hình cũ dù file trên disk đã đổi, trừ khi có cơ chế reload phù hợp.
- Nếu tiến trình giữ file descriptor lâu dài, cơ chế thay đổi file được project có thể khiến nó chưa đọc được phiên bản mới cho đến khi đóng/mở lại file.
- Một số ứng dụng hỗ trợ signal/API reload; chỉ sử dụng đúng cơ chế đã thiết kế, không giả định Kubernetes tự gửi reload signal.

### 5.2. `subPath` và sự khác biệt quan trọng

Nếu mount **một file** từ ConfigMap bằng `volumeMounts[].subPath`, container **không nhận cập nhật tự động** vào file đó khi ConfigMap thay đổi. Đây là bẫy thường gặp với ứng dụng cần mount một file đúng vị trí trong thư mục đã có dữ liệu.

| Cách tiêu thụ | Khi ConfigMap được cập nhật | Có cần rollout/reload? |
| --- | --- | --- |
| `env` / `envFrom` | Env trong container hiện tại **không đổi** | Tạo lại Pod để nhận env mới |
| Volume ConfigMap bình thường | File được cập nhật **eventually**, không tức thời | Ứng dụng cần đọc lại/reload nếu không tự theo dõi file |
| Mount qua `subPath` | File đã mount **không nhận cập nhật tự động** | Thường phải tạo lại Pod |
| Ứng dụng đọc Kubernetes API | Có thể lấy dữ liệu mới khi thực hiện `get/watch` | Cần RBAC, logic xử lý cập nhật và kiểm soát tải API |

ConfigMap volume được mount để đọc cấu hình; không dùng nó làm nơi ứng dụng ghi dữ liệu bền vững. Nếu muốn ứng dụng tự tạo file, dùng storage phù hợp, chẳng hạn `emptyDir` hoặc PVC, rồi phân biệt rõ dữ liệu gốc và cấu hình.

## 6. Cập nhật cấu hình đúng theo trạng thái mong muốn

Trong Kubernetes, **cập nhật ConfigMap không tự thay Pod template của Deployment**. Điều này đặc biệt quan trọng khi dùng rollout và GitOps:

```mermaid
flowchart LR
    A["Thay data trong ConfigMap"] --> B["Kubernetes API lưu ConfigMap mới"]
    B --> C["Pod env: giữ giá trị được tạo lúc startup"]
    B --> D["ConfigMap volume: kubelet cập nhật sau trễ"]
    C --> E["Tạo lại Pod / rollout để lấy env mới"]
    D --> F["Ứng dụng đọc lại/reload để dùng file mới"]
```

Các cách quản lý thường gặp:

1. **Manifest có phiên bản trong Git:** thay giá trị không bí mật trong YAML, review/merge và để công cụ CD apply theo cơ chế của tổ chức.
2. **Rollout có chủ đích:** nếu cấu hình qua env hoặc chỉ đọc lúc startup, thay Pod template/rollout restart đúng quy trình; kiểm tra readiness và kết quả request.
3. **ConfigMap bất biến hoặc tên theo nội dung:** dùng phiên bản/tên chứa hash do Kustomize/Helm hoặc pipeline tạo, rồi cập nhật Pod reference để kích hoạt rollout. Cách này giúp rõ mỗi revision đang dùng cấu hình nào.
4. **Kiểm soát độ tương thích:** app phiên bản cũ/mới có thể chạy đồng thời khi RollingUpdate; đổi cấu hình phá vỡ compatibility có thể gây lỗi nếu không điều phối thứ tự.
5. **Đối chiếu cấu hình thực tế:** xem revision, Pod spec, ConfigMap object và logs/traces; một Pod hiện `Running` không chứng minh app đã nạp cấu hình mới.

**Quan trọng:** nếu ConfigMap được quản lý bởi Helm/GitOps, sửa thủ công bằng `kubectl edit` có thể bị công cụ quản lý đưa về giá trị trong Git. Khi khắc phục lỗi khẩn, cần có cơ chế quản trị thay đổi, tránh để cấu hình đang chạy và nguồn khai báo lệch nhau.

### 6.1. `immutable: true`

Với ConfigMap không cần thay đổi trong suốt vòng đời, có thể dùng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: static-feature-flags-v1
  namespace: demo
immutable: true
data:
  FEATURE_X: "false"
```

Khi đặt `immutable: true`, không thể sửa `data` hoặc `binaryData` và không thể đổi nó trở lại mutable trên cùng object. Muốn cập nhật, cần tạo object có tên mới và đổi tham chiếu Pod, hoặc dùng quy trình xóa/tạo lại có chủ đích. Với ConfigMap đã bị xóa/tạo lại cùng tên, Pod đã mount volume immutable cũ **không được bảo đảm tự nhận bản mới**; hãy tạo lại Pod theo quy trình.

Immutable có lợi cho cấu hình tĩnh và giảm việc theo dõi thay đổi, nhưng không nên dùng cho giá trị mà ứng dụng dự kiến reload thường xuyên.

## 7. RBAC, quyền đọc và rủi ro lộ dữ liệu

ConfigMap không được thiết kế là ranh giới giữ bí mật. Kubernetes API cho phép các danh tính được cấp quyền `get`, `list` hoặc `watch` đọc dữ liệu ConfigMap theo phạm vi Role/ClusterRole và binding tương ứng. Vì nội dung ConfigMap có thể xuất hiện trực tiếp trong kết quả API, không đặt dữ liệu có tính xác thực vào đó.

Ví dụ kiểm tra quyền **của danh tính hiện tại trong kubeconfig**, trên namespace lab:

```bash
kubectl --context LAB_CONTEXT auth can-i get configmaps -n configmap-lab
kubectl --context LAB_CONTEXT auth can-i list configmaps -n configmap-lab
kubectl --context LAB_CONTEXT auth can-i update configmaps -n configmap-lab
kubectl --context LAB_CONTEXT auth can-i get secrets -n configmap-lab
```

Các lệnh trên không tự tạo quyền hay đọc nội dung Secret. Chúng kiểm tra **ai được làm gì**, không thay cho đánh giá quyền tạo/sửa Pod, ServiceAccount, admission, Node và cơ chế audit.

Một Role chỉ cho phép xem ConfigMap trong namespace (ví dụ minh họa, **không cần áp dụng để chạy lab**):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: configmap-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

Role chỉ là **định nghĩa quyền**; cần RoleBinding gắn với user/group/ServiceAccount mới thực sự cấp quyền. `get/list/watch` có thể bộc lộ nội dung đầy đủ nên phải đánh giá độ nhạy ngay cả với cấu hình không chứa credential.

### 7.1. Vận hành an toàn với log và môi trường

- **Không in toàn bộ biến môi trường** vào log/ticket: trong Pod thực tế có thể có Secret được inject chung với ConfigMap.
- Không sao chép `kubectl get secret -o yaml` vào nơi công khai, vì base64 có thể giải mã.
- Không đưa token hoặc password vào `kubectl create configmap --from-literal`: ngoài sai loại đối tượng, giá trị command-line có thể xuất hiện trong shell history hoặc công cụ giám sát tiến trình.
- Với cấu hình liên quan đường mạng, IP nội bộ và feature flag, vẫn phải xem xét mức độ nhạy cảm theo chính sách tổ chức.
- Với chứng thư TLS, phân biệt **CA/public certificate** có thể công khai và **private key** phải bảo vệ nghiêm ngặt.

## 8. Lab: quan sát env không đổi nhưng file ConfigMap cập nhật

**Mục tiêu:** tạo ConfigMap không bí mật có hai key biểu diễn cùng giá trị; Deployment đọc key thứ nhất qua biến môi trường và key thứ hai qua volume. Khi cập nhật ConfigMap, log sẽ cho thấy **file chuyển từ `demo-v1` sang `demo-v2` nhưng env vẫn là `demo-v1`**. Sau khi rollout restart, cả hai trở thành `demo-v2`.

Chỉ thực hành trên **kind/minikube hoặc cluster lab được phép thao tác**. Không sử dụng credential, Secret thật hoặc namespace production. Các lệnh dùng `LAB_CONTEXT` là placeholder: thay bằng context thực tế đã xác nhận.

### Bước 1 — Xác minh context và tên namespace

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace configmap-lab
```

Nếu namespace chưa tồn tại, kết quả `NotFound` là bình thường. Nếu namespace đã tồn tại và có tài nguyên của người khác, **không xóa hoặc ghi đè**; chọn tên namespace lab riêng và thay đồng bộ trong manifest/lệnh.

### Bước 2 — Tạo manifest cấu hình và Deployment

Lưu nội dung sau thành `configmap-demo.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: configmap-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: configmap-lab
data:
  APP_MODE: "demo-v1"
  app-mode: "demo-v1"
  LOG_LEVEL: "info"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-reader
  namespace: configmap-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-reader
  template:
    metadata:
      labels:
        app: config-reader
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        seccompProfile:
          type: RuntimeDefault
      automountServiceAccountToken: false
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                printf 'env_APP_MODE=%s file_app_mode=%s\n' "$APP_MODE" "$(cat /etc/app-config/app-mode)"
                sleep 5
              done
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: APP_MODE
          volumeMounts:
            - name: app-config
              mountPath: /etc/app-config
              readOnly: true
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -r /etc/app-config/app-mode"]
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
        - name: app-config
          configMap:
            name: app-settings
            items:
              - key: app-mode
                path: app-mode
```

Hai key `APP_MODE` và `app-mode` được cố ý tạo riêng vì **`env`** và **`items` trong volume** tham chiếu khác nhau. Giá trị đều không bí mật. Container có read-only root filesystem nhưng volume ConfigMap được kubelet project phục vụ đọc file; không cần mount token API hoặc ghi dữ liệu lên host.

Áp dụng:

```bash
kubectl --context LAB_CONTEXT apply -f configmap-demo.yaml
kubectl --context LAB_CONTEXT -n configmap-lab rollout status deployment/config-reader --timeout=120s
kubectl --context LAB_CONTEXT -n configmap-lab get configmap app-settings -o yaml
kubectl --context LAB_CONTEXT -n configmap-lab get pods -l app=config-reader -o wide
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --tail=10
```

Kỳ vọng: một Pod Ready, log có dạng:

```text
env_APP_MODE=demo-v1 file_app_mode=demo-v1
env_APP_MODE=demo-v1 file_app_mode=demo-v1
```

### Bước 3 — Sửa ConfigMap trong nguồn YAML

Trong file `configmap-demo.yaml` trên máy, **chỉ sửa hai giá trị** trong `ConfigMap.data`:

```yaml
data:
  APP_MODE: "demo-v2"
  app-mode: "demo-v2"
  LOG_LEVEL: "info"
```

Không thay Pod template. Lệnh áp dụng lại:

```bash
kubectl --context LAB_CONTEXT apply -f configmap-demo.yaml
kubectl --context LAB_CONTEXT -n configmap-lab get configmap app-settings -o yaml
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --follow --tail=12
```

Trong lúc theo dõi có thể thấy:

```text
env_APP_MODE=demo-v1 file_app_mode=demo-v1
env_APP_MODE=demo-v1 file_app_mode=demo-v2
env_APP_MODE=demo-v1 file_app_mode=demo-v2
```

**Đây là output minh họa**, không cam kết cập nhật trong đúng 5 giây. Kubelet có thể cần thời gian làm mới dữ liệu file; nếu file chưa đổi ngay, tiếp tục quan sát thay vì mặc định dữ liệu mất. `env_APP_MODE` không đổi vì tiến trình/container đang chạy **không tự nhận biến môi trường mới**.

Nhấn `Ctrl+C` để dừng theo dõi log, **không dừng Pod**. Kiểm tra Deployment không tạo rollout chỉ vì ConfigMap đổi:

```bash
kubectl --context LAB_CONTEXT -n configmap-lab get deployment config-reader -o wide
kubectl --context LAB_CONTEXT -n configmap-lab get pods -l app=config-reader -o wide
```

### Bước 4 — Tạo lại Pod qua rollout có chủ đích

```bash
kubectl --context LAB_CONTEXT -n configmap-lab rollout restart deployment/config-reader
kubectl --context LAB_CONTEXT -n configmap-lab rollout status deployment/config-reader --timeout=120s
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --tail=10
```

Kỳ vọng Pod mới có cả hai giá trị:

```text
env_APP_MODE=demo-v2 file_app_mode=demo-v2
```

**Giải thích:** rollout restart làm Pod template thay đổi, Deployment tạo Pod mới. Khi tạo container, kubelet lấy lại giá trị `APP_MODE` từ ConfigMap hiện tại; volume của Pod mới cũng project dữ liệu mới. Trong môi trường thật, hãy review nguồn GitOps/Helm và khả năng phục vụ trước khi tạo rollout.

### Bước 5 — Dọn namespace thử nghiệm

Chỉ xóa nếu `configmap-lab` **do bạn tạo và không có tài nguyên ngoài bài lab**:

```bash
kubectl --context LAB_CONTEXT get namespace configmap-lab
kubectl --context LAB_CONTEXT -n configmap-lab get deployments,configmaps,pods
kubectl --context LAB_CONTEXT delete namespace configmap-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/configmap-lab --timeout=120s
```

Nếu namespace được dùng chung, chỉ xóa Deployment và ConfigMap do lab tạo theo tên sau khi kiểm tra chủ sở hữu; **không xóa namespace chia sẻ**. File `configmap-demo.yaml` nằm trên máy local, không bị xóa bởi lệnh Kubernetes. Lab không tạo Secret, PVC, Service ngoài cluster hoặc hạ tầng cloud.

## 9. Những lỗi ConfigMap hay gặp và cách xử lý

| Hiện tượng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| `CreateContainerConfigError` sau khi thêm env | ConfigMap/key trong `configMapKeyRef` bị thiếu | `describe pod`, tên/key/namespace, `optional` nếu phù hợp |
| Pod `ContainerCreating` và Events báo mount fail | ConfigMap hoặc key dùng trong volume không tồn tại, mount path không phù hợp | `describe pod`, `volumes[].configMap`, `items` và quyền filesystem |
| Đổi ConfigMap nhưng env vẫn cũ | Env chỉ được tạo lúc container khởi động | Triển khai lại Pod/Deployment theo quy trình |
| ConfigMap file mount chưa cập nhật ngay | Kubelet đồng bộ/caching trễ hoặc app chưa đọc lại | Chờ refresh, quan sát file và cơ chế reload |
| File qua `subPath` luôn cũ | `subPath` không nhận cập nhật project tự động | Cân nhắc mount thư mục hoặc tạo lại Pod |
| App báo file không tồn tại | `items.path`, tên key, mountPath hoặc case khác nhau | Kiểm tra Pod spec và nội dung volume |
| `envFrom` thiếu một vài key | Key không hợp lệ làm tên biến môi trường hoặc conflict | `describe pod`, Events `InvalidVariableNames`, kiểm tra prefix |
| Không sửa được ConfigMap | Object `immutable: true` hoặc thiếu RBAC `update/patch` | `get configmap -o yaml`, `auth can-i`, chính sách phiên bản |
| ConfigMap lớn bị từ chối | Vượt giới hạn object hoặc hạn chế admission | Chia cấu hình hợp lý, chuyển file lớn sang storage khác |
| App đọc file mới nhưng không đổi hành vi | App cache nội dung, chỉ đọc lúc startup hoặc giữ file descriptor | Xác minh logic reload, restart nếu cần |
| Pod không đọc được ConfigMap từ namespace khác | ConfigMap reference thông thường là cùng namespace | Tạo nguồn cấu hình tại namespace cần thiết qua cơ chế quản lý có kiểm soát |
| Cấu hình trong cluster tự đổi lại | Helm/GitOps ghi đè sửa tay hoặc nhiều field manager | Sửa nguồn trạng thái mong muốn, xem revision và ownership |
| Bí mật xuất hiện trong `kubectl get cm -o yaml` | Credential bị đưa nhầm vào ConfigMap | Dừng lan truyền, chuyển sang cơ chế secret phù hợp và **rotate credential đã lộ** |

Các lệnh chỉ đọc để khoanh vùng, với tên từ lab:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n configmap-lab get configmaps
kubectl --context LAB_CONTEXT -n configmap-lab get configmap app-settings -o yaml
kubectl --context LAB_CONTEXT -n configmap-lab get pods -l app=config-reader -o wide
kubectl --context LAB_CONTEXT -n configmap-lab describe deployment config-reader
kubectl --context LAB_CONTEXT -n configmap-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --tail=100
```

Trong môi trường thật, **không tự xuất toàn bộ ConfigMap khi chưa xác nhận mức độ nhạy cảm**; dữ liệu có thể bị phân loại sai hoặc chứa credential do lỗi quy trình. Nếu có dấu hiệu lộ thông tin, kiểm tra quyền, ngừng chia sẻ output, lập kế hoạch thu hồi/rotate credential thay vì chỉ di chuyển nó sang Secret và coi như đã an toàn.

## 10. Lựa chọn ConfigMap, Secret hay nguồn khác trong thiết kế hệ thống

Hãy tự hỏi lần lượt:

1. **Giá trị có dùng để xác thực, ký, giải mã hoặc cấp quyền không?** Nếu có, đó là bí mật; dùng Secret hoặc secret manager phù hợp, không dùng ConfigMap.
2. **Dữ liệu có quá lớn hoặc thay đổi liên tục không?** Nếu có, xem lại: có thể cần database, PVC, object storage hoặc hệ thống cấu hình chuyên dụng.
3. **Ứng dụng đọc cấu hình một lần hay liên tục?** Chọn env + rollout hoặc volume + cơ chế reload theo thiết kế.
4. **Cấu hình cần rollback, audit và đồng bộ nhiều môi trường không?** Đưa nguồn giá trị không bí mật vào GitOps/manifest, dùng naming/versioning/chính sách rollout.
5. **Ai có thể đọc/sửa object hoặc tạo Pod sử dụng nó?** Kiểm tra RBAC, ServiceAccount, Pod Security/admission và quyền vào CI/CD.

```mermaid
flowchart TD
    A["Ứng dụng cần một giá trị cấu hình"] --> B{"Có phải credential / private key / token?"}
    B -->|Có| C["Secret hoặc secret manager + RBAC/encryption phù hợp"]
    B -->|Không| D{"Dữ liệu lớn hoặc thay đổi liên tục?"}
    D -->|Có| E["Database/PVC/object storage hoặc dịch vụ cấu hình"]
    D -->|Không| F["ConfigMap"]
    F --> G{"Ứng dụng cần nhận thay đổi khi đang chạy?"}
    G -->|Không| H["Env + rollout khi thay cấu hình"]
    G -->|Có| I["Volume thường + ứng dụng đọc lại/reload"]
```

### Ví dụ phối hợp ConfigMap và Secret trong một ứng dụng

Một API truy cập database có thể nhận:

- `DB_HOST`, `DB_PORT`, `LOG_LEVEL` từ **ConfigMap**;
- `DB_USERNAME` và `DB_PASSWORD` từ **Secret/secret manager** theo chính sách của tổ chức;
- Các tham số TLS công khai (CA certificate) và private key từ các nguồn khác nhau theo mức bảo mật;
- Pod template và ServiceAccount được kiểm soát qua Deployment và RBAC.

Không cần in giá trị credential trong manifest, log hoặc câu lệnh chẩn đoán. Ngay cả khi password được inject vào env từ Secret, nó vẫn có thể lộ qua dump process/log; ứng dụng và đội vận hành cần che dữ liệu nhạy cảm.

## 11. Câu hỏi tự kiểm tra và tổng kết

1. **ConfigMap có bảo mật hơn nếu đổi từ `data` sang `binaryData` không?** Không. `binaryData` chỉ biểu diễn byte bằng base64, có thể giải mã.
2. **Mật khẩu database nên để ở ConfigMap hay Secret?** Secret hoặc cơ chế secret manager được phê duyệt. Đồng thời cần RBAC, bảo vệ at rest/in transit và xử lý vòng đời credential.
3. **Vì sao cập nhật `ConfigMap.data.LOG_LEVEL` không làm biến env trong Pod hiện tại đổi?** Env được xác định lúc tạo container; cần tạo lại Pod/container.
4. **Mount ConfigMap thành thư mục thông thường rồi sửa object, file có thay ngay không?** Có thể được làm mới sau độ trễ kubelet; ứng dụng phải đọc lại/reload mới dùng giá trị mới.
5. **Mount một file ConfigMap bằng `subPath` có nhận cập nhật tự động không?** Không. Cần phương án mount/restart phù hợp.
6. **Pod namespace A tham chiếu `configMapKeyRef` tới ConfigMap chỉ có ở namespace B có chạy không?** Không theo cơ chế Pod reference thông thường; cần ConfigMap trong cùng namespace.
7. **`kubectl get all` có luôn hiển thị ConfigMap không?** Không. Dùng `kubectl get configmaps` để liệt kê rõ loại resource.
8. **`immutable: true` có thể tắt lại trên cùng object không?** Không. Cần chiến lược đặt tên/version hoặc xóa tạo lại kèm cập nhật Pod theo quy trình.
9. **Một người có quyền `list secrets` có được xem nội dung Secret không?** Có thể. `list` trả các object gồm dữ liệu Secret; phải bảo vệ như quyền đọc dữ liệu nhạy cảm.
10. **Ứng dụng chỉ có 3 giá trị cấu hình nhưng mỗi lần sửa đều phải build image. ConfigMap giúp gì?** Tách giá trị không bí mật khỏi image; cập nhật từ manifest và rollout/reload theo cơ chế tiêu thụ.

### Ghi nhớ

- **ConfigMap chứa cấu hình không bí mật**, tách các giá trị vận hành khỏi image và có phạm vi namespace.
- **Secret dành cho dữ liệu bí mật nhưng base64 không phải encryption**; cần thiết kế bảo mật đầy đủ, tránh commit credential dạng rõ vào Git.
- **Env không tự đổi, volume có thể đổi sau một khoảng trễ**; `subPath` không nhận cập nhật tự động và ứng dụng phải có logic reload nếu cần.
- **Cập nhật ConfigMap không đồng nghĩa rollout Deployment**: điều phối qua trạng thái mong muốn và kiểm tra khả năng phục vụ thực tế.
- **RBAC, quyền tạo Pod, chính sách admission và quyền node cùng ảnh hưởng khả năng lộ dữ liệu**; phân loại dữ liệu trước khi chọn object.
- **Không dùng ConfigMap thay database hoặc kho file lớn**, không biến object cấu hình thành nơi ghi log/dữ liệu nghiệp vụ.

Sử dụng ConfigMap đúng cách giúp triển khai và vận hành Kubernetes linh hoạt hơn. Nhưng giá trị bền vững của thiết kế nằm ở việc **phân loại dữ liệu chính xác, kiểm soát quyền, hiểu thời điểm cấu hình có hiệu lực và giữ nguồn cấu hình nhất quán với trạng thái mong muốn**.
