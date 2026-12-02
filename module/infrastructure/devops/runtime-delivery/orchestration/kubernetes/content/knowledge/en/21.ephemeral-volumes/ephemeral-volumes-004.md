# Projected volume kết hợp cấu hình, bí mật, metadata và token

Một ứng dụng Java chạy trong Pod cần bốn nhóm thông tin lúc khởi động và trong quá trình vận hành: **cấu hình không nhạy cảm** như feature flags, **bí mật** như credential kết nối, **metadata của chính Pod** như tên và namespace, và **service account token** để chứng thực với một hệ thống chỉ chấp nhận token có audience cụ thể. Nếu mỗi nguồn được mount ở một thư mục khác nhau, cấu hình ứng dụng trở nên phân tán và khó quản lý quyền truy cập. Kubernetes cung cấp **projected volume** để tổng hợp các nguồn được hỗ trợ thành **một cây tệp chỉ đọc** trong container.

Ví dụ, ứng dụng có thể đọc:

~~~text
/var/run/app-context/
├── config/
│   └── application.properties
├── secrets/
│   └── api-key
├── meta/
│   ├── pod-name
│   ├── namespace
│   └── labels
└── identity/
    └── token
~~~

Các tệp này có **nguồn dữ liệu và vòng đời khác nhau**, dù cùng nằm dưới một mount path: ConfigMap/Secret được cập nhật bởi Kubernetes; downwardAPI phản ánh metadata được phép của Pod; serviceAccountToken là token ngắn hạn do cơ chế TokenRequest cung cấp và kubelet xoay vòng. Đặt chung không có nghĩa toàn bộ nội dung sẽ đổi đồng thời, được bảo mật như nhau hay tự được ứng dụng nạp lại.

Bài thuộc chương **Volume tạm thời** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, đồng thời luyện quy trình triển khai, cập nhật, giám sát và xử lý sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **projected volume** là gì và vì sao nó thuộc nhóm volume gắn với vòng đời Pod, không thay thế persistent storage.
- Phân biệt bốn nguồn cốt lõi **configMap**, **secret**, **downwardAPI** và **serviceAccountToken**.
- Viết **volumes[].projected.sources** và **volumeMounts** để tổ chức các nguồn thành một cây tệp dễ đọc, tránh trùng đường dẫn.
- Hiểu **items.key**, **items.path**, **defaultMode**, **mode**, **optional** và các ràng buộc namespace.
- Phân biệt cập nhật nội dung ConfigMap/Secret theo volume với việc nạp cấu hình ở tầng ứng dụng; biết hạn chế của **subPath**.
- Hiểu downwardAPI qua **fieldRef** và **resourceFieldRef**, trường metadata nào phản ánh được và khi nào giá trị thay đổi.
- Mô tả TokenRequest, **audience**, **expirationSeconds**, token rotation, quyền của ServiceAccount và rủi ro lộ credential.
- Phân biệt token được **project thủ công** với token được **automount tự động** theo cấu hình Pod/ServiceAccount.
- Thiết kế quyền đọc file theo UID/GID, **fsGroup**, defaultMode, read-only filesystem và phạm vi mount.
- Thực hành một Pod ít đặc quyền với bốn nguồn, **không in Secret hoặc token ra logs**, và kiểm tra cập nhật tệp một cách an toàn.
- Chẩn đoán **FailedMount**, thiếu ConfigMap/Secret/key, sai path/mode, token không đọc được, cấu hình không refresh và ứng dụng không nạp lại.
- Biết khi nào cần dùng **emptyDir**, PVC, CSI ephemeral hoặc một công cụ quản lý Secret khác thay cho projected volume.

## 2. Projected volume giải quyết vấn đề gì?

Một **projected volume** là volume được định nghĩa trong **Pod.spec.volumes** bằng trường **projected**. Kubelet lấy dữ liệu từ các nguồn được liệt kê và trình bày chúng dưới dạng tệp trong một volume duy nhất cho các container có khai báo mount.

~~~mermaid
flowchart TD
    CM["ConfigMap app-config"] --> V["Projected volume: app-context"]
    SEC["Secret app-credential"] --> V
    META["Downward API của Pod"] --> V
    TOK["ServiceAccount TokenRequest"] --> V
    V --> M["Mount read-only /var/run/app-context"]
    M --> APP["Container ứng dụng"]
~~~

Ví dụ cấu hình tổng quát:

~~~yaml
spec:
  volumes:
    - name: app-context
      projected:
        sources:
          - configMap:
              name: app-config
          - secret:
              name: app-credential
          - downwardAPI:
              items:
                - path: pod-name
                  fieldRef:
                    fieldPath: metadata.name
          - serviceAccountToken:
              path: identity-token
              audience: my-audience
              expirationSeconds: 3600
  containers:
    - name: app
      volumeMounts:
        - name: app-context
          mountPath: /var/run/app-context
          readOnly: true
~~~

Đây là đoạn **Pod.spec** minh họa nguồn dữ liệu. Vì các nguồn có thể chứa các key trùng tên, trong bài thực hành chúng ta sẽ cấu hình **items.path** để tách từng nhóm vào thư mục con.

**Projected volume không biến Kubernetes thành database cho ứng dụng**. Các tệp được tổng hợp là đầu vào cấu hình và danh tính; dữ liệu do ứng dụng tạo ra cần volume khác nếu muốn ghi hoặc cần lưu bền.

### 2.1. Một volume, nhiều nguồn, một điểm mount

Với cách truyền thống, Pod có thể mount từng volume riêng:

~~~text
/config -> ConfigMap volume
/secret -> Secret volume
/meta   -> Downward API volume
/token  -> ServiceAccount token volume
~~~

Với projection, ta có thể tổ chức:

~~~text
/var/run/app-context/config/...
/var/run/app-context/secrets/...
/var/run/app-context/meta/...
/var/run/app-context/identity/...
~~~

Lợi ích:

- Có **một root path** dễ cấu hình và kiểm soát trong ứng dụng.
- Có thể chọn **một số key** từ từng ConfigMap/Secret, không nhất thiết chiếu toàn bộ.
- Dễ đặt tên các path để tránh nhầm public config với credential.
- Có thể áp dụng một số quyền tệp ở mức volume/entry phù hợp.
- Token có thể là **projected service account token ngắn hạn**, thay vì sao chép một credential tĩnh vào Secret.

Nhưng có đánh đổi: nếu một source hoặc key bắt buộc bị thiếu, **cả volume có thể không mount được** và Pod bị chặn startup. Một vấn đề quyền ở một path cũng có thể ảnh hưởng ứng dụng nếu nó đọc tất cả nguồn khi khởi động.

### 2.2. Vị trí của projected volume trong các loại volume

| Loại volume | Nội dung chính | Vòng đời/semantics |
| --- | --- | --- |
| **projected** | Tệp từ ConfigMap, Secret, downwardAPI, serviceAccountToken và nguồn khác tùy phiên bản | Gắn vào Pod; kubelet tái tạo/cập nhật theo source, không là nơi ghi dữ liệu |
| **configMap** | Config không nhạy cảm | Mount tệp từ một ConfigMap |
| **secret** | Giá trị nhạy cảm | Mount tệp từ một Secret, cần bảo vệ API/FS |
| **downwardAPI** | Metadata/resource fields của Pod | Cung cấp thông tin về chính Pod |
| **emptyDir** | Workspace/cache tạm để Pod ghi | Tạo khi Pod được gán node; tồn tại trong vòng đời Pod trên node |
| **PVC / PersistentVolume** | Dữ liệu cần lưu bền theo storage backend | Vòng đời storage tách với Pod theo policy |
| **generic ephemeral volume** | PVC được tạo theo Pod | PVC riêng theo Pod, do controller quản lý vòng đời |
| **CSI ephemeral volume** | Volume do CSI driver hỗ trợ | Phụ thuộc driver, nguồn và lifecycle riêng |

**Projected volume chỉ đọc** và không nên dùng cho logs, uploads, Java heap dumps, Maven cache, file lock hay database. Với ứng dụng cần một thư mục ghi tạm, dùng **emptyDir** hoặc một volume khác phù hợp.

### 2.3. Không phải tất cả nguồn đều có cùng mức bảo mật

ConfigMap thường chứa thông tin không nhạy cảm như feature flags, URL công khai hoặc log level. Secret chứa credentials và cần kiểm soát nghiêm ngặt. Service account token là **bearer credential** có thể được dùng để chứng thực theo audience/quyền tương ứng. Downward API có thể chứa Pod labels/annotations mà một số tổ chức dùng để mang thông tin vận hành; không nên đưa dữ liệu bí mật vào annotations rồi cho rằng chúng tự được bảo vệ như Secret.

**Cùng thư mục mount không làm các nguồn có cùng quyền truy cập, rotation hoặc SLA.** Thiết kế container nào được mount volume và quyền file cụ thể là bước bảo mật bắt buộc.

## 3. Cấu trúc của Pod projected volume

Mẫu dưới đây tách rõ bốn nhóm đường dẫn:

~~~yaml
volumes:
  - name: app-context
    projected:
      defaultMode: 0440
      sources:
        - configMap:
            name: app-config
            items:
              - key: application.properties
                path: config/application.properties
        - secret:
            name: app-credential
            items:
              - key: api-key
                path: secrets/api-key
        - downwardAPI:
            items:
              - path: meta/pod-name
                fieldRef:
                  fieldPath: metadata.name
              - path: meta/namespace
                fieldRef:
                  fieldPath: metadata.namespace
              - path: meta/labels
                fieldRef:
                  fieldPath: metadata.labels
        - serviceAccountToken:
            path: identity/token
            audience: lab-verifier
            expirationSeconds: 3600
            mode: 0440
~~~

Volume này có **một tên duy nhất** (**app-context**) và **bốn mục sources**. Mỗi mục chịu trách nhiệm cho dữ liệu và đường dẫn của mình.

### 3.1. defaultMode và mode

- **projected.defaultMode** quy định mode mặc định của những file được tạo trong volume, nếu một file không chỉ định mode riêng.
- Mỗi item phù hợp hoặc **serviceAccountToken.mode** có thể ghi đè mode mặc định.
- Giá trị mode theo quyền Unix thường được khai báo ở dạng bát phân trong YAML, ví dụ **0440** (đọc cho owner và group, không ghi/execute).
- Trong **JSON**, biểu diễn số bát phân không được chấp nhận; **0440 bát phân tương đương 288 thập phân**. Tránh copy một con số bát phân thẳng sang JSON như số nguyên thập phân.
- **Volume/file mode không tự đổi quyền của Pod ServiceAccount**; cần phân biệt UNIX file permissions với quyền Kubernetes RBAC.

Trong lab ta dùng **fsGroup** để hỗ trợ container không chạy root đọc các tệp yêu cầu nhóm phù hợp. Các chi tiết ownership/mode, đặc biệt với serviceAccountToken và những nền tảng khác nhau, phải được kiểm tra thực tế; không bảo đảm chỉ nhìn YAML là app đọc được mọi file.

### 3.2. items.key và items.path

Ví dụ ConfigMap:

~~~yaml
data:
  application.properties: |
    banner=stable
    feature.enabled=false
  log-level: INFO
~~~

Trong projected source:

~~~yaml
configMap:
  name: app-config
  items:
    - key: application.properties
      path: config/application.properties
~~~

**Chỉ key application.properties** được project, tại **config/application.properties**. Key **log-level** không xuất hiện vì **items** đã chọn cụ thể.

Nếu bỏ **items**, các key của nguồn được project theo quy tắc mặc định. Điều này dễ gây **trùng đường dẫn** khi nhiều nguồn có cùng key; với cấu hình phức tạp, nên liệt kê rõ key/path.

Đường dẫn **items.path** là đường dẫn **tương đối bên trong mount root**. Tránh slash mở đầu, đường dẫn đi ra ngoài qua **..** và các tên trùng nhau. Không dựa vào thứ tự sources để ghi đè file trùng path; có thể dẫn đến cấu hình khó quan sát hoặc bị API/kubelet từ chối tùy trường hợp.

### 3.3. Cấu trúc path không tạo namespace bảo mật độc lập

Một container được mount **app-context** có thể thấy các đường dẫn được mount tương ứng nếu quyền UNIX cho phép. Các thư mục **config/** và **secrets/** chỉ là cách tổ chức, không phải ranh giới RBAC.

Nếu container A được đọc config nhưng **không được đọc secret/token**, **đừng mount toàn bộ app-context vào container A** rồi hy vọng tên thư mục secrets bảo vệ nó. Hãy tách volume, tách containers hoặc điều chỉnh mount/permissions theo kiến trúc least privilege.

### 3.4. Không thể sửa tệp projected từ trong Pod

Projected volume được trình bày **read-only**; ứng dụng không được sửa **/var/run/app-context/config/application.properties** rồi mong Kubernetes ConfigMap thay đổi.

Cần cập nhật **ConfigMap/Secret API object hoặc nguồn danh tính thực**, sau đó chờ kubelet cập nhật projection; với config cần reload ở app. Khi app cần tạo file đã biến đổi, copy dữ liệu không nhạy cảm sang **emptyDir** theo quy trình phù hợp, hiểu rằng bản copy **không tự được cập nhật** và phải bảo vệ secrets khỏi disk/backup nếu có sao chép.

## 4. Nguồn ConfigMap: cấu hình không nhạy cảm

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: projection-lab
data:
  application.properties: |
    banner=lab-v1
    feature.enabled=true
  log-level: INFO
~~~

ConfigMap phù hợp cho:

- Feature flags không chứa dữ liệu nhạy cảm.
- Log level và các tham số ứng dụng.
- URL service public/internal không nhạy cảm.
- Cấu hình text, templates không cần che giấu.

**Không lưu database password, private keys, token hoặc credential vào ConfigMap** chỉ vì nó dễ sửa.

### 4.1. Chọn đúng key bằng items

~~~yaml
sources:
  - configMap:
      name: app-config
      items:
        - key: application.properties
          path: config/application.properties
~~~

Nếu ConfigMap tồn tại nhưng key **application.properties** không tồn tại, kubelet có thể không mount được projected volume khi key là bắt buộc. Pod có thể ở trạng thái chờ container với Event liên quan **FailedMount**.

### 4.2. optional cho ConfigMap

~~~yaml
sources:
  - configMap:
      name: optional-features
      optional: true
      items:
        - key: flags.properties
          path: config/flags.properties
~~~

**optional: true** cho phép nguồn/key thiếu theo semantics tương ứng, giúp Pod không bị chặn chỉ vì cấu hình không bắt buộc. Nhưng ứng dụng phải xử lý **tệp có thể không tồn tại**.

**Không dùng optional=true để che lỗi cấu hình bắt buộc** như thông số kết nối DB mà app không thể chạy nếu thiếu. Khi đó fail-fast hoặc FailedMount có thể an toàn hơn việc khởi động với giá trị ngầm định nguy hiểm.

### 4.3. Cấu hình thay đổi không có nghĩa app tự đổi behavior

Khi ConfigMap cập nhật, kubelet thường làm mới dữ liệu của volume theo cơ chế đồng bộ. Nhưng:

- Đây **không phải cập nhật tức thời**.
- Ứng dụng phải **đọc lại tệp** hoặc dùng file watcher/reload hook.
- Một Java process chỉ đọc config lúc startup sẽ tiếp tục dùng giá trị cũ cho đến khi restart/reload.
- Nếu mount bằng **subPath**, updates từ ConfigMap/Secret projected **không được phản ánh như volume mount bình thường**.
- Với ConfigMap **immutable: true**, không thể thay data in-place; cần object mới và thay tham chiếu/rollout theo thiết kế.

**Tầng kubelet cập nhật file** và **tầng Java ứng dụng nạp config vào bộ nhớ** là hai trách nhiệm khác nhau.

## 5. Nguồn Secret: credentials nhưng không tự an toàn tuyệt đối

Một Secret mẫu **chỉ dùng dữ liệu giả**:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credential
  namespace: projection-lab
type: Opaque
stringData:
  api-key: demo-only-not-a-real-secret
~~~

**Giá trị ở đây không phải credential thật.** Trong production, không commit Secret plaintext vào Git; dùng quy trình mã hóa/secret manager/admission phù hợp.

Trong projected volume:

~~~yaml
sources:
  - secret:
      name: app-credential
      items:
        - key: api-key
          path: secrets/api-key
          mode: 0440
~~~

### 5.1. Secret được mount vào Pod không đồng nghĩa được giữ kín trước mọi người

- Ai có quyền đọc Pod filesystem thông qua exec/debug/container compromise có thể đọc file nếu UNIX permissions cho phép.
- Quyền tạo Pod trong namespace có thể cho phép tham chiếu một Secret ở cùng namespace mà không cần bản thân ServiceAccount có quyền **get secrets**; vì kubelet thực hiện lấy Secret cho Pod. **Quyền tạo Pod cũng là quyền nhạy cảm**.
- Secret API thường lưu data dạng **base64** khi biểu diễn YAML/JSON; base64 **không phải mã hóa bảo mật**.
- Nên dùng **encryption at rest**, RBAC tối thiểu, audit, policy network, admission và secret manager theo yêu cầu tổ chức.
- Không in giá trị Secret ra logs, stdout, HTTP response, support ticket hoặc metrics labels.
- Không sao chép Secret sang một thư mục world-readable hoặc image layer trong Dockerfile.

### 5.2. Secret được cập nhật khi nào?

Khi Secret API được cập nhật, kubelet có thể làm mới nội dung file đã project sau độ trễ đồng bộ/cache. Nhưng process ứng dụng **cần reload/đọc lại** để dùng dữ liệu mới.

Các trường hợp làm dữ liệu bị cũ:

- Ứng dụng đọc Secret chỉ ở startup.
- File descriptor được giữ mở qua cơ chế đổi symlink và không được mở lại.
- Volume được mount bằng **subPath**.
- Secret được khai báo immutable hoặc đang bị quản lý bởi GitOps/controller ghi lại version cũ.
- Pod không thể truy cập API/kubelet gặp sự cố đồng bộ.

Không thiết kế quy trình rotation credential quan trọng chỉ dựa trên giả định file sẽ đổi tức thời và mọi connection pool sẽ tự dùng secret mới. Cần có chiến lược overlap credentials, reload và rollback khi phù hợp.

### 5.3. Phạm vi namespace

ConfigMap và Secret được tham chiếu bởi projected volume phải phù hợp **namespace của Pod**. Không trỏ thẳng một Secret ở namespace khác bằng một field namespace trong SecretProjection.

Nếu nhiều namespace cần credential, phải dùng giải pháp phân phối Secret theo chính sách được phê duyệt, không cấp cluster-admin cho mọi ứng dụng hoặc dùng ServiceAccount của namespace này để giả mạo quyền namespace khác.

## 6. Nguồn Downward API: metadata và tài nguyên của chính Pod

**Downward API** cho phép container đọc một tập thông tin được Kubernetes cung cấp về **Pod đang chạy**, không cần gọi trực tiếp Kubernetes API. Các trường được hỗ trợ có thể được đưa vào **environment variables** hoặc vào **downwardAPI volume files**, nhưng danh sách trường và hành vi cập nhật **không hoàn toàn giống nhau** giữa hai cơ chế.

Trong projected volume:

~~~yaml
sources:
  - downwardAPI:
      items:
        - path: meta/pod-name
          fieldRef:
            fieldPath: metadata.name
        - path: meta/namespace
          fieldRef:
            fieldPath: metadata.namespace
        - path: meta/pod-uid
          fieldRef:
            fieldPath: metadata.uid
        - path: meta/labels
          fieldRef:
            fieldPath: metadata.labels
        - path: meta/annotations
          fieldRef:
            fieldPath: metadata.annotations
~~~

Giả sử Pod tên **checkout-7c9f** chạy trong namespace **production**, có nhãn **app=checkout**. Khi volume được mount, ứng dụng có thể đọc:

~~~text
/var/run/app-context/meta/pod-name    -> checkout-7c9f
/var/run/app-context/meta/namespace   -> production
/var/run/app-context/meta/pod-uid     -> UID của Pod thật
/var/run/app-context/meta/labels      -> danh sách labels theo định dạng của Downward API
/var/run/app-context/meta/annotations -> danh sách annotations tương ứng
~~~

**Không cần cấp cho container RBAC get pods** chỉ để đọc các thông tin đã được kubelet project qua Downward API.

### 6.1. Nên dùng metadata nào?

| Metadata | Trường fieldPath | Ý nghĩa thường dùng |
| --- | --- | --- |
| Tên Pod | **metadata.name** | Gắn logs/metrics với instance |
| Namespace | **metadata.namespace** | Xác định môi trường/tenant namespace |
| UID Pod | **metadata.uid** | Định danh Pod không tái sử dụng như tên |
| Labels | **metadata.labels** | Phân loại phiên bản/workload, đọc nhãn đã gán |
| Annotations | **metadata.annotations** | Metadata phụ trợ mà hệ thống cung cấp |

Không dựa vào **Pod name** để xây dựng địa chỉ truy cập ổn định; Pod có thể được thay thế. Khi giao tiếp giữa workloads, dùng **Service DNS**, không hard-code metadata Pod.

### 6.2. Truy cập một nhãn cụ thể

Tùy fieldRef được hỗ trợ và cách biểu diễn, có thể dùng cú pháp subscript cho một label cụ thể:

~~~yaml
- path: meta/app
  fieldRef:
    fieldPath: metadata.labels['app.kubernetes.io/name']
~~~

Khi triển khai, nên kiểm tra cú pháp API và giá trị label có thật trong Pod template. Một số trường truy cập dạng subscript có ngữ nghĩa khác với việc project **metadata.labels** thành một tệp chứa danh sách toàn bộ labels.

Nếu nhãn được cập nhật trong metadata Pod, downwardAPI **volume file** có thể được làm mới theo đồng bộ của kubelet. Tuy nhiên, Downward API **environment variable** thường được chốt tại thời điểm container bắt đầu và không tự thay khi metadata đổi.

### 6.3. resourceFieldRef: tài nguyên requests/limits

Downward API không chỉ có metadata. **resourceFieldRef** có thể đưa một số giá trị tài nguyên được cấp cho container vào tệp:

~~~yaml
- path: meta/cpu-request
  resourceFieldRef:
    containerName: app
    resource: requests.cpu
    divisor: 1m
- path: meta/memory-limit-mi
  resourceFieldRef:
    containerName: app
    resource: limits.memory
    divisor: 1Mi
~~~

Giả sử container **app** có requests.cpu=250m và limits.memory=256Mi:

~~~text
requests.cpu / 1m      -> 250 (đơn vị millicore)
limits.memory / 1Mi    -> 256 (đơn vị MiB theo binary unit)
~~~

**containerName** phải trỏ tới container phù hợp trong Pod. Các trường **requests.cpu**, **requests.memory**, **limits.cpu**, **limits.memory** có cách diễn giải và giá trị mặc định/không khai báo phụ thuộc Kubernetes API semantics; không suy ra tài nguyên thực đang dùng từ các tệp này.

Nếu cluster hỗ trợ thay tài nguyên Pod in-place, cơ chế phản ánh resource fields có thể phụ thuộc tính năng/phiên bản. Hãy xác minh thực tế thay vì viết logic ứng dụng giả định mọi thay đổi limit được cập nhật tức thời.

### 6.4. Downward API không phải quyền xem tùy ý mọi Kubernetes object

Downward API chỉ phơi bày các trường được hỗ trợ của **Pod/container hiện tại**; nó không cung cấp quyền đọc mọi Node, Deployment, Secret hay toàn bộ annotations của namespace.

Nếu app cần quan sát Service/Deployment/Pod khác, phải dùng Kubernetes API client với **ServiceAccount token**, quyền RBAC tối thiểu và network policy phù hợp. **Không nên cấp thêm RBAC rộng** chỉ vì có thể đọc metadata đơn giản qua downwardAPI.

### 6.5. Cẩn trọng với dữ liệu trong annotations

Annotations có thể chứa:

- Tracking/release IDs.
- Đường dẫn vận hành.
- Thông tin từ admission controller.
- Dấu vết triển khai.

Chúng không phải nơi lưu credential. Nếu tổ chức đặt dữ liệu nhạy cảm trong Pod annotations và project toàn bộ metadata.annotations vào Pod, bất kỳ container nào được mount file có thể nhìn thấy nội dung đó.

Chỉ project những trường cần dùng, giới hạn quyền đọc file, và quản lý dữ liệu nhạy cảm bằng Secret/secret manager.

## 7. Nguồn serviceAccountToken: danh tính ngắn hạn theo Pod

**serviceAccountToken** trong projected volume là nguồn đặc biệt: kubelet xin token thông qua cơ chế **TokenRequest** cho **ServiceAccount của Pod**, sau đó cung cấp token cho container dưới dạng file và chủ động làm mới trước khi hết hạn theo cách triển khai.

~~~yaml
sources:
  - serviceAccountToken:
      path: identity/token
      audience: lab-verifier
      expirationSeconds: 3600
      mode: 0440
~~~

Các trường:

| Trường | Ý nghĩa | Cần nhớ |
| --- | --- | --- |
| **path** | Đường dẫn tương đối của token file trong mount | Bắt buộc, không trùng nguồn khác |
| **audience** | Đối tượng dịch vụ/validator mà token hướng tới | Validator phải kiểm chứng audience phù hợp |
| **expirationSeconds** | Thời lượng token mong muốn, đơn vị giây | API server/cluster có thể áp giới hạn, không tự hứa TTL chính xác |
| **mode** | Quyền file token | Phối hợp ownership/UID/GID để app đọc được |

Ví dụ file:

~~~text
/var/run/app-context/identity/token
~~~

**Đây là bearer token nhạy cảm**. Ai đọc được token có thể cố dùng nó để xác thực với một hệ thống chấp nhận audience và quyền tương ứng. Không in token ra logs, shell history, ticket hoặc output của ứng dụng.

### 7.1. TokenRequest khác Secret tĩnh

Mô hình cũ có thể lưu service account credential trong Secret dài hạn. Cơ chế token được project ưu tiên token **có thời hạn và gắn với danh tính/workload** theo khả năng Kubernetes hiện đại.

~~~mermaid
sequenceDiagram
    participant P as Pod
    participant K as Kubelet
    participant API as Kubernetes API Server
    participant FS as Projected volume file
    participant V as API/Token validator
    P->>K: Pod cần serviceAccountToken projection
    K->>API: TokenRequest cho ServiceAccount/audience
    API-->>K: Bound token có thời hạn
    K->>FS: Ghi token vào projection
    P->>FS: Đọc file token khi cần
    P->>V: Gửi token tới validator phù hợp
    Note over K,FS: Kubelet có thể refresh file trước hạn
~~~

**Token được gắn với ServiceAccount và Pod theo cơ chế bound tokens**, không phải mật khẩu dùng vĩnh viễn. Khi Pod bị xóa, token gắn với Pod không còn được coi là hợp lệ theo các kiểm tra bound-token thích hợp, dù caches/distributed validation có thể có độ trễ. Không dùng cơ chế này như lý do bỏ quy trình thu hồi access hoặc giám sát.

### 7.2. audience quyết định nơi token dùng được

Ví dụ token:

~~~yaml
audience: lab-verifier
~~~

được yêu cầu cho một **audience giả định lab-verifier**. Nó **không mặc định** là token để gọi Kubernetes API server. Nếu ứng dụng cần gọi Kubernetes API, audience phải phù hợp danh sách audiences mà API server chấp nhận theo cấu hình cluster; nếu cần xác thực với hệ thống bên ngoài, hệ thống đó phải xác minh token, issuer, expiry, audience và identity/binding phù hợp.

Ví dụ một external validator có thể dùng **TokenReview** nếu đã được triển khai và có quyền thích hợp. Điều này **không cấp quyền tự động** cho ứng dụng gọi mọi API.

**Đừng đặt audience tùy tiện rồi cho rằng một token bất kỳ được mọi hệ thống chấp nhận**. Audience là ranh giới hạn chế việc dùng lại credential ngoài mục đích.

### 7.3. expirationSeconds và rotation

Khi khai báo:

~~~yaml
expirationSeconds: 3600
~~~

Pod yêu cầu token với thời lượng mong muốn một giờ. Nhưng kubelet có thể chủ động làm mới token trước hạn, và thời gian thực tế chịu validation/giới hạn của API server.

Ứng dụng phải:

- **Đọc lại token file** khi cần refresh credential hoặc khi token sắp hết hạn/được thông báo không hợp lệ.
- Không giữ **một bản copy token trong memory mãi mãi** rồi dùng xuyên nhiều giờ/ngày.
- Không giả định token chỉ đổi vào đúng thời điểm expirationSeconds.
- Không cố dùng token cũ sau khi Pod/ServiceAccount bị xóa hay quyền thay đổi.
- Kiểm thử thư viện Java có khả năng reload token đúng theo rotation behavior.

Một cách triển khai an toàn thường là **mở lại path token mỗi lần cần credential mới** hoặc có token supplier theo dõi expiry/refresh, thay vì cache token string suốt vòng đời JVM.

### 7.4. Không cần tạo Secret riêng để lưu projected token

Khi sử dụng **serviceAccountToken projection**, kubelet và TokenRequest cung cấp credential theo vòng đời; không cần tạo một Secret token thủ công và mount nó chỉ để xác thực cùng ServiceAccount.

Secret lưu token tĩnh còn có chi phí rotation, expiry, revoke và lộ credential riêng. **Không sao chép token projected vào ConfigMap hoặc Secret khác để “giữ cho ổn định”**.

### 7.5. Phân biệt token tự động với token explicit

Kubernetes thường tự động mount một service account token cho Pod tùy cài đặt **automountServiceAccountToken** ở Pod/ServiceAccount. Các volume/paths và cách injection cụ thể có thể bị admission/controller/platform thay đổi.

Một Pod có thể khai báo:

~~~yaml
serviceAccountName: app-context-sa
automountServiceAccountToken: false
~~~

để **tắt auto-mount token mặc định**, đồng thời **khai báo riêng serviceAccountToken projected source** khi ứng dụng thực sự cần một token với path/audience xác định. Hai cơ chế có mục đích khác nhau: trường automount kiểm soát injection mặc định, còn nguồn project thủ công là yêu cầu rõ ràng trong Pod spec.

Điều này không có nghĩa Pod hoàn toàn không có token: **nếu bạn khai báo projection explicit, token vẫn xuất hiện ở đường dẫn đã chọn**. Hãy kiểm tra Pod spec thực tế và platform admission settings thay vì suy rằng automount=false luôn không có credential nào trong container.

### 7.6. ServiceAccount và RBAC

Ví dụ ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-context-sa
  namespace: projection-lab
automountServiceAccountToken: false
~~~

ServiceAccount **không tự có quyền đọc toàn cluster**. Trong lab, không tạo RoleBinding nào và token audience **lab-verifier** không dùng để gọi Kubernetes API. Nếu ứng dụng thật cần gọi API, hãy định nghĩa Role/RoleBinding rất hẹp theo verbs/resources/namespaces mà app thật sự cần.

Một token có danh tính hợp lệ nhưng không có RBAC phù hợp vẫn có thể nhận **403 Forbidden** khi gọi Kubernetes API. Ngược lại, lỗi **401 Unauthorized** có thể do token sai, audience không đúng, expired hoặc validator chưa chấp nhận token.

**Không cấp cluster-admin cho ServiceAccount** để sửa lỗi 403 khi chưa hiểu chính xác API action bị thiếu.

### 7.7. Kubelet có thể cần liên hệ API server để refresh

Projected serviceAccountToken phụ thuộc kubelet có thể yêu cầu/nhận token mới từ API server khi cần. Nếu kubelet/network/control plane gặp sự cố kéo dài, rotation có thể không diễn ra như kỳ vọng.

Ứng dụng cần có timeout, error handling, cách báo authentication failures và khả năng phục hồi khi API server hoặc external token validator khôi phục. Đừng cài retry vô hạn với token đã hết hạn mà không có cảnh báo.

## 8. Cơ chế cập nhật tệp: kubelet, cache và atomic writer

Projected volume thường được kubelet duy trì như một tập file trên node, với cơ chế cập nhật nội dung từ nguồn. Việc thay các tệp được thiết kế để giảm nguy cơ ứng dụng đọc thấy một file đang được ghi dở, thường bằng **atomic writer/symlink swapping** trên nền tảng hỗ trợ.

Một cấu trúc tượng trưng (chỉ để giải thích, không phải API filesystem ổn định cho app):

~~~text
/var/run/app-context/
  config/application.properties -> ..data/config/application.properties
  identity/token                -> ..data/identity/token
  ..data -> ..2026_some_revision/
~~~

Khi nội dung thay đổi, kubelet có thể tạo tập file mới rồi đổi symlink **..data** tới revision mới.

### 8.1. Tại sao app cần mở lại file?

Nếu process đã mở file descriptor của **config/application.properties**, inode cũ có thể vẫn được giữ ngay cả khi symlink đổi. Một lần **read()** tiếp theo trên file descriptor cũ không nhất thiết nhận nội dung revision mới.

Đối với Java:

- **Files.readString(path)** được gọi mỗi lần có thể mở path mới, nhận nội dung mới khi kubelet đã cập nhật.
- **FileInputStream** giữ mở liên tục có thể tiếp tục đọc revision cũ.
- **FileSystem WatchService** có semantics khác nhau theo filesystem/symlink; nhiều watcher cần theo dõi **thư mục** hoặc hiện tượng thay symlink, không chỉ một file inode.
- Framework như Spring Boot **không tự reload mọi property file bên ngoài** chỉ vì file đổi; cần cơ chế reload/restart/config refresh cụ thể.

**Volume update không tương đương ứng dụng tự cập nhật cấu hình đang chạy.**

### 8.2. Không có cam kết cập nhật ngay lập tức

Việc cập nhật projected ConfigMap/Secret/downwardAPI có thể chịu độ trễ từ:

- Thời gian API object thay đổi được kubelet quan sát.
- Cache/watch strategy và sync period của kubelet.
- Node/kubelet đang bận hoặc mạng tới API server có vấn đề.
- Quy trình atomic projection và ứng dụng mở lại file.

Không dùng polling 1ms và kỳ vọng được update ngay sau khi **kubectl apply**. Đặt mục tiêu refresh phù hợp SLO và đo thực tế.

### 8.3. subPath có thể làm dữ liệu bị cố định

Ví dụ không phù hợp khi muốn cập nhật trực tiếp:

~~~yaml
volumeMounts:
  - name: app-context
    mountPath: /etc/app/application.properties
    subPath: config/application.properties
    readOnly: true
~~~

Dạng **subPath** bind-mount một path cụ thể; container dùng projected/ConfigMap/Secret subPath **không nhận updates như một mount volume thông thường**.

Nếu muốn file cập nhật, ưu tiên mount cả volume vào thư mục riêng:

~~~yaml
volumeMounts:
  - name: app-context
    mountPath: /var/run/app-context
    readOnly: true
~~~

rồi cấu hình ứng dụng đọc **/var/run/app-context/config/application.properties**. Nếu ứng dụng bắt buộc đọc một path cố định, cân nhắc cấu hình lại app, symlink được chuẩn bị an toàn hoặc copy có cơ chế reload — không dùng subPath rồi kỳ vọng rotation token hoặc config tự cập nhật.

**Đặc biệt nguy hiểm khi mount token bằng subPath:** kubelet có thể xoay token nguồn nhưng container vẫn nhìn credential cũ, gây authentication errors sau expiry.

### 8.4. Đồng bộ nhiều nguồn không phải transaction chung

Các nguồn ConfigMap/Secret/Downward API/TokenRequest có lifecycle riêng. Dù kubelet có thể ghi một snapshot tệp bằng atomic writer, không có API đảm bảo **ConfigMap version N, Secret version M và token revision K được cập nhật đồng bộ trong một transaction nghiệp vụ**.

Nếu cấu hình ứng dụng yêu cầu các phiên bản khớp nhau (ví dụ public certificate với private key cùng cặp), cần:

- Lưu dữ liệu liên quan trong một nguồn hoặc versioned objects có quy trình publish.
- Sử dụng atomic rollout và readiness, không chuyển trạng thái nửa vời.
- Kiểm tra version/hash trong app trước khi áp dụng đồng thời.
- Chuẩn bị rollback và overlap window khi rotate credential.

Đừng suy từ **một mount root** rằng tất cả trường dữ liệu luôn nhất quán với nhau về mặt nghiệp vụ.

## 9. Quyền filesystem và giới hạn bảo mật

Ngay cả khi dữ liệu được mount read-only, ứng dụng vẫn có thể không đọc được nếu Unix file permissions không phù hợp.

Ví dụ một Pod chạy non-root:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  fsGroup: 20001
  seccompProfile:
    type: RuntimeDefault
~~~

Với file mode **0440**, mục tiêu là owner và group đọc được, người khác không đọc được. **fsGroup** thường giúp nhóm phụ trên volume phù hợp để container non-root đọc file, nhưng cách áp dụng ownership/permissions cho projected token và các volume sources có đặc thù Kubernetes/runtime. Phải **kiểm tra trong Pod lab** thay vì giả định tất cả platform cho kết quả giống nhau.

### 9.1. Chọn mode an toàn và thực dụng

| Mode | Quyền cơ bản | Đánh giá |
| --- | --- | --- |
| **0400** | Chỉ owner đọc | Tốt cho secret nếu process sở hữu đúng UID |
| **0440** | Owner và group đọc | Hợp lý khi dùng fsGroup/nhóm được kiểm soát |
| **0444** | Mọi user trong Pod có thể đọc file | Chỉ dùng dữ liệu không nhạy cảm hoặc khi đã đánh giá rủi ro |
| **0644** | Owner ghi/đọc, others đọc | Projected volume vẫn read-only; mode này quá rộng cho token/Secret |
| **0777** | Mọi user đọc/ghi/execute theo mode | Không phù hợp để cấp quyền token/Secret |

File mode là metadata quyền; **readOnly: true** ở mount và cơ chế projected volume vẫn ngăn chỉnh sửa nội dung nguồn trực tiếp, ngay cả khi mode có bit write.

### 9.2. Phạm vi mount quan trọng hơn chỉ số mode

Nếu Pod có:

~~~text
main container: cần config + secret + token
sidecar metrics: chỉ cần metadata và log labels
~~~

thì không nên mount toàn bộ projected volume chứa token/secret vào sidecar. Có thể tạo **hai projected volumes** với tập sources khác nhau:

- **app-context**: ConfigMap, Secret, Downward API, Token.
- **metrics-context**: Downward API (Pod labels/name) hoặc ConfigMap không nhạy cảm.

Đây là ranh giới mạnh hơn việc để sidecar thấy path secrets/ nhưng hy vọng mode chặn nó. Một container bị compromise có thể chạy với UID/GID/permissions giống app hoặc khai thác quyền trong Pod tùy security context.

### 9.3. Read-only RootFilesystem khác read-only projected mount

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: app-context
    mountPath: /var/run/app-context
    readOnly: true
~~~

- **readOnlyRootFilesystem** hạn chế việc container ghi vào filesystem của image.
- **Projected volume read-only** bảo vệ file cấu hình/token khỏi sửa trực tiếp trong container.
- Nếu ứng dụng Java cần ghi temp files/logs, tạo **emptyDir** ở path được phép với capacity/permissions phù hợp.
- Không mount Secret/token dưới thư mục mà app ghi files tự do hoặc server công khai static files.

### 9.4. Linux và Windows không có permissions giống nhau

Khái niệm UID/GID, fsGroup và octal mode ở đây chủ yếu dành cho **Linux nodes**. Kubernetes hỗ trợ các mô hình volume/security khác trên Windows; không áp dụng công thức **0440 + fsGroup** của Linux một cách máy móc cho Windows workloads.

Lab cố tình chọn **kubernetes.io/os: linux** để tránh kết quả mâu thuẫn với nền tảng.

## 10. Lab: một Pod dùng cả bốn nguồn projected

Lab tạo một Pod đơn giản tên **projected-demo**. Container chỉ đọc cấu hình thử nghiệm, metadata và **kiểm tra sự tồn tại/khả năng đọc** của Secret/token. Nó không gọi Kubernetes API, không tạo mạng public, không có Service hay NodePort và không làm thay đổi Node labels/taints.

**Bốn nguồn dùng trong lab:**

| Nguồn | Tài nguyên/field | Tệp trong container |
| --- | --- | --- |
| **configMap** | app-config/application.properties | config/application.properties |
| **secret** | app-credential/api-key | secrets/api-key |
| **downwardAPI** | Pod name/namespace/labels/annotations | meta/* |
| **serviceAccountToken** | app-context-sa, audience lab-verifier | identity/token |

### 10.1. Điều kiện thực hành

- Kubernetes cluster **thử nghiệm**, context đã xác minh, namespace riêng được cấp.
- Quyền tạo ConfigMap, Secret, ServiceAccount, Pod trong namespace lab và đọc Pod status/events; **không cần cluster-admin**.
- Ít nhất một Linux node có thể schedule và kéo image **busybox:1.36**.
- Cluster hỗ trợ **projected serviceAccountToken** và kubelet có thể xin token từ API server.
- Pod Security Admission/runtime cho phép non-root UID 10001 với **fsGroup 20001** và các security contexts tương ứng.
- Không đưa Secret/token thật vào manifest hoặc logs; dữ liệu Secret là **chuỗi giả** chỉ nhằm minh họa.

**Ranh giới quan trọng:** không chạy các bước tạo/sửa object vào production. Lab dùng **serviceAccountToken audience lab-verifier** chỉ để thấy file token được mount; **không gửi token này đến API server hoặc dịch vụ ngoài**.

### 10.2. Bước 1 — Kiểm tra context và quyền

~~~bash
kubectl config current-context
kubectl get nodes -l 'kubernetes.io/os=linux' -o wide

kubectl auth can-i create namespaces
kubectl create namespace projection-lab

kubectl auth can-i create configmaps -n projection-lab
kubectl auth can-i create secrets -n projection-lab
kubectl auth can-i create serviceaccounts -n projection-lab
kubectl auth can-i create pods -n projection-lab
kubectl auth can-i get pods -n projection-lab
~~~

Nếu không thể tạo namespace, dùng namespace thử nghiệm **đã được cấp riêng** và thay đồng bộ trường metadata.namespace cùng mọi lệnh **-n**. Nếu projection-lab đã tồn tại, không ghi đè các resource có cùng tên nếu chưa xác minh quyền sở hữu.

**Không tạo RoleBinding cluster-admin** để giải quyết lỗi quyền trong lab. Nhờ quản trị cấp quyền hẹp hoặc dừng đúng thao tác mà tài khoản không được phép.

### 10.3. Bước 2 — Lưu projected-demo.yaml

File này chứa **ConfigMap**, **Secret giả**, **ServiceAccount** và **Pod**; dấu phân cách **---** bắt đầu các YAML documents khác nhau.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: projection-lab
data:
  application.properties: |
    banner=lab-v1
    feature.enabled=true
  log-level: INFO
---
apiVersion: v1
kind: Secret
metadata:
  name: app-credential
  namespace: projection-lab
type: Opaque
stringData:
  api-key: demo-only-not-a-real-secret
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-context-sa
  namespace: projection-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: projected-demo
  namespace: projection-lab
  labels:
    app.kubernetes.io/name: projected-demo
    app.kubernetes.io/part-of: volume-lab
  annotations:
    lesson.example.com/revision: one
spec:
  serviceAccountName: app-context-sa
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: app-context
      projected:
        defaultMode: 0440
        sources:
          - configMap:
              name: app-config
              items:
                - key: application.properties
                  path: config/application.properties
          - secret:
              name: app-credential
              items:
                - key: api-key
                  path: secrets/api-key
          - downwardAPI:
              items:
                - path: meta/pod-name
                  fieldRef:
                    fieldPath: metadata.name
                - path: meta/namespace
                  fieldRef:
                    fieldPath: metadata.namespace
                - path: meta/labels
                  fieldRef:
                    fieldPath: metadata.labels
                - path: meta/annotations
                  fieldRef:
                    fieldPath: metadata.annotations
                - path: meta/cpu-request-millicores
                  resourceFieldRef:
                    containerName: inspector
                    resource: requests.cpu
                    divisor: 1m
          - serviceAccountToken:
              path: identity/token
              audience: lab-verifier
              expirationSeconds: 3600
              mode: 0440
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          base=/var/run/app-context
          echo "Lab projected volume mounted"
          echo "Pod: $(cat "$base/meta/pod-name")"
          echo "Namespace: $(cat "$base/meta/namespace")"
          echo "CPU request m: $(cat "$base/meta/cpu-request-millicores")"
          echo "Config:"
          cat "$base/config/application.properties"
          test -r "$base/secrets/api-key"
          echo "Secret file readable: yes (value hidden)"
          test -s "$base/identity/token"
          echo "ServiceAccount token present: yes (value hidden)"
          while true; do sleep 30; done
      volumeMounts:
        - name: app-context
          mountPath: /var/run/app-context
          readOnly: true
      resources:
        requests:
          cpu: 25m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - |
              test -r /var/run/app-context/config/application.properties &&
              test -r /var/run/app-context/secrets/api-key &&
              test -s /var/run/app-context/identity/token
        periodSeconds: 10
        failureThreshold: 3
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

### 10.4. Giải thích chi tiết manifest

**ConfigMap và Secret:**

- ConfigMap có một key được project và một key **log-level** không được project.
- Secret chỉ chứa chuỗi giả; giá trị được project vào **secrets/api-key**.
- Container in ConfigMap **không nhạy cảm**, nhưng chỉ dùng **test -r** cho Secret, không in secret value.

**ServiceAccount:**

- ServiceAccount **app-context-sa** không được cấp RoleBinding bổ sung.
- **automountServiceAccountToken: false** tránh tự động gắn credential mặc định.
- Nguồn **serviceAccountToken** trong projected volume vẫn yêu cầu **token riêng** với audience **lab-verifier**; không giả định token được dùng cho Kubernetes API.
- Container chỉ dùng **test -s** để xác nhận file có nội dung, **không cat token**.

**Downward API:**

- Pod name, namespace, labels, annotations được lấy từ metadata của Pod.
- **resourceFieldRef.containerName=inspector** khớp container thật.
- requests.cpu=25m và divisor=1m tạo giá trị dự kiến khoảng **25** trong file tương ứng.

**Filesystem/security:**

- Container chạy UID **10001**, fsGroup **20001**.
- Mode **0440** nhằm giữ file đọc được qua owner/group phù hợp, không world-readable.
- Không có privileged, hostNetwork, hostPID, hostPath hoặc ServiceAccount API permissions mở rộng.
- Read-only root filesystem và projected mount chỉ đọc; không phải nơi ghi logs/cache.
- Readiness probe kiểm tra tệp cần thiết **không tiết lộ nội dung**.

**Ghi chú kiểm thử:** Hành vi file group ownership, đặc biệt đối với token projection, có thể phụ thuộc node/runtime; nếu readiness không đạt do permission, xem hướng dẫn phần xử lý sự cố. Không sửa bằng cách chuyển Pod sang privileged/root hay đặt **0444** cho Secret/token trên môi trường thực.

### 10.5. Bước 3 — Server dry-run và apply

~~~bash
kubectl apply --dry-run=server -f projected-demo.yaml
kubectl apply -f projected-demo.yaml

kubectl -n projection-lab get pods -o wide
kubectl -n projection-lab wait \
  --for=condition=Ready pod/projected-demo --timeout=180s
kubectl -n projection-lab get pod projected-demo -o yaml
~~~

**Server dry-run** kiểm tra API validation và admission, không bảo đảm kubelet đã mount đầy đủ sources hoặc token sẽ đọc được ở UID của container. Nếu wait timeout, đọc Pod Events/describe thay vì lặp lại apply.

### 10.6. Bước 4 — Đọc logs an toàn

~~~bash
kubectl -n projection-lab logs pod/projected-demo -c inspector --tail=30
~~~

Kỳ vọng tương tự:

~~~text
Lab projected volume mounted
Pod: projected-demo
Namespace: projection-lab
CPU request m: 25
Config:
banner=lab-v1
feature.enabled=true
Secret file readable: yes (value hidden)
ServiceAccount token present: yes (value hidden)
~~~

**Không in hoặc sao chép token hay Secret**. Nếu logs không có dòng tiếp theo, container có thể đã thoát tại **test -r** hoặc **test -s** do thiếu file/permission; xem Pod status và logs trước đó.

### 10.7. Bước 5 — Kiểm tra cấu trúc mount

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -la /var/run/app-context

kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -l /var/run/app-context/config

kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -l /var/run/app-context/secrets

kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -l /var/run/app-context/identity
~~~

Danh sách có thể chứa symlinks/thư mục ẩn do atomic writer quản lý. **Không dựa vào tên thư mục nội bộ ..data như một API ổn định**; chỉ cấu hình ứng dụng đọc các file paths đã khai báo.

Kiểm tra tệp Secret/token **mà không in dữ liệu**:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  /bin/sh -c 'test -r /var/run/app-context/secrets/api-key && echo secret-readable'

kubectl -n projection-lab exec projected-demo -c inspector -- \
  /bin/sh -c 'test -s /var/run/app-context/identity/token && echo token-present'
~~~

Nếu một check bị lỗi, câu trả lời không phải cứ đổi quyền sang **0777**. Cần xem UID/GID, defaultMode, fsGroup và source mount Events.

### 10.8. Bước 6 — Kiểm tra Downward API

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/pod-name

kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/namespace

kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/cpu-request-millicores
~~~

Các giá trị mô tả **Pod đang chạy** và tài nguyên requests, không phải toàn cluster. **Không dùng Downward API để lấy Secret của namespace khác hoặc đọc Pod không liên quan**.

### 10.9. Bước 7 — Cập nhật ConfigMap và quan sát file

Thực hiện **chỉ trên ConfigMap lab**:

~~~bash
kubectl -n projection-lab patch configmap app-config --type=merge \
  -p '{"data":{"application.properties":"banner=lab-v2\nfeature.enabled=true\n"}}'

kubectl -n projection-lab get configmap app-config \
  -o jsonpath='{.data.application\.properties}{"\n"}'
~~~

Giữ Pod đang Running, sau một khoảng thời gian đồng bộ của kubelet thử đọc lại:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/config/application.properties
~~~

Kỳ vọng sau khi sync:

~~~text
banner=lab-v2
feature.enabled=true
~~~

Nếu ngay sau patch file vẫn có **lab-v1**, đừng kết luận project volume không hỗ trợ update. Cần phân biệt **API ConfigMap đã đổi**, **kubelet chưa sync**, và **ứng dụng vẫn giữ config cũ trong memory**.

**Đây là lab không dùng subPath**; nếu mount bằng subPath, nội dung file có thể bị cố định. Khi làm production với GitOps, cập nhật **nguồn config** được quản lý thay vì patch tay để tránh reconciler đảo ngược thay đổi.

### 10.10. Bước 8 — Cập nhật annotation và xem Downward API

Một thay đổi metadata an toàn trong **Pod lab**:

~~~bash
kubectl -n projection-lab annotate pod projected-demo \
  lesson.example.com/revision=two --overwrite

kubectl -n projection-lab get pod projected-demo \
  -o jsonpath='{.metadata.annotations.lesson\.example\.com/revision}{"\n"}'
~~~

Kiểm tra file:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/annotations
~~~

Sau kubelet sync, tệp có thể phản ánh annotation **revision=two**. Chỉ sửa Pod của lab. Không dùng annotations để chứa token/password hoặc thông tin bí mật.

**Tệp Pod name/namespace không đổi** vì hai thuộc tính này không bị sửa trong vòng đời Pod.

### 10.11. Bước 9 — Kiểm tra ý nghĩa của token rotation, không lộ token

Trong manifest, token được yêu cầu với **expirationSeconds: 3600**. Kubelet có thể thay token trước khi hạn tới, nhưng lab không yêu cầu chạy trong nhiều giờ và **không cần xem nội dung JWT**.

Chỉ kiểm tra file còn được project:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  /bin/sh -c 'test -s /var/run/app-context/identity/token && echo token-file-present'
~~~

**Không dùng cat, head, base64, jwt decode hoặc log token** để chứng minh nó tồn tại. Token expiry/rotation thật được xác minh trong integration test dành riêng cho token validator, với log che dữ liệu, không trong bài lab cơ bản.

### 10.12. Bước 10 — Dọn tài nguyên

~~~bash
kubectl -n projection-lab delete pod projected-demo --ignore-not-found
kubectl -n projection-lab delete serviceaccount app-context-sa --ignore-not-found
kubectl -n projection-lab delete secret app-credential --ignore-not-found
kubectl -n projection-lab delete configmap app-config --ignore-not-found
~~~

Nếu namespace **projection-lab** do bạn tạo riêng và **không có tài nguyên người khác**, có thể xóa namespace theo quy trình lab. **Không xóa namespace dùng chung** hoặc bất kỳ Secret/ServiceAccount nào không thuộc bài.

Sau cleanup, Pod bị xóa, projection của Pod không còn là nơi lưu dữ liệu. Các objects ConfigMap/Secret là tài nguyên API riêng, vì vậy phải xóa riêng hoặc theo namespace lifecycle; **xóa Pod không tự xóa ConfigMap/Secret**.

## 11. Lab bổ sung: failure modes có kiểm soát

Phần này dùng **lý thuyết hoặc namespace lab riêng**, không tạo cố ý lỗi trên cluster chung/production. Mục đích là nhận diện dấu hiệu, không phải gây sự cố.

### 11.1. ConfigMap thiếu

Nếu Pod projection tham chiếu **app-config** nhưng ConfigMap chưa tồn tại, kubelet có thể tạo Event **FailedMount** và container không bắt đầu vì không có file bắt buộc.

~~~text
Pod desired state -> volumes projected configMap app-config
ConfigMap app-config -> Missing
Kubelet -> không hoàn tất mount
Container -> chưa chạy
~~~

Điều tra:

~~~bash
kubectl -n projection-lab get configmap app-config
kubectl -n projection-lab describe pod projected-demo
kubectl -n projection-lab get events --sort-by=.metadata.creationTimestamp
~~~

Sửa bằng cách **tạo/cập nhật đúng ConfigMap**, không phải đổi Service type, NodePort hoặc Pod replicas.

### 11.2. Secret có object nhưng thiếu key

Pod yêu cầu **app-credential/api-key**, nhưng Secret chỉ có key **password**. Với key bắt buộc, volume không thể project như mong muốn. Error/Event có thể đề cập key không tồn tại.

Cách sửa: khôi phục Secret chứa key đúng, hoặc thay Pod spec/source theo desired state đã được phê duyệt. Không bật **optional: true** nếu app không có phương án hoạt động an toàn khi thiếu credential.

### 11.3. Token file có nhưng Java client báo 401

Các nguyên nhân thường gặp:

- Token audience **lab-verifier** không phải audience của API server hoặc service đang gọi.
- Token hết hạn vì ứng dụng giữ string cũ và không đọc lại file.
- Issuer/trust configuration của validator không phù hợp.
- Bound Pod/ServiceAccount bị thay/xóa.
- Token bị cắt/ghi sai khi app đọc.
- Validator kiểm tra thêm policy mà token không đáp ứng.

Phân biệt **401 Unauthorized** (token/identity/audience/expiry) và **403 Forbidden** (identity đã được chấp nhận nhưng không có quyền thao tác). Dù status codes có thể khác theo dịch vụ, logic phân loại này rất hữu ích.

Không dùng **cluster-admin** để chữa lỗi audience hoặc token expired.

### 11.4. Tệp mới nhưng ứng dụng vẫn dùng giá trị cũ

Đọc bằng lệnh **kubectl exec ... cat** thấy ConfigMap đã là v2, nhưng Java app vẫn báo v1:

1. Xem app có đọc config chỉ khi startup không.
2. App có cache map/properties hoặc connection pool giữ credential cũ không.
3. Có file descriptor mở lâu hoặc watcher theo inode cũ không.
4. Có một bản copy trong **emptyDir** hoặc subPath bị cố định không.
5. Có cần gửi signal/reload endpoint hoặc rollout restart không.

Nếu buộc phải restart, thực hiện theo **Deployment rolling update strategy**, readiness/PDB/capacity và nguồn desired state. **Không xóa toàn bộ Pods production đồng thời** chỉ để làm mới một property.

### 11.5. Pod Pending vì scheduling không liên quan projection

Không phải Pod chưa chạy nào cũng do projected volume. Nếu Event báo **Insufficient memory**, **untolerated taint**, **node affinity mismatch**, **PVC topology** hoặc image pull, cần xử lý scheduling/runtime đúng tầng.

Volume projection xảy ra trong tiến trình chuẩn bị container bởi kubelet trên node, còn scheduler phải tìm được node trước. Đừng nhầm **Pending vì không có node phù hợp** với **ContainerCreating/FailedMount** do nguồn volume thiếu.

## 12. Tích hợp với ứng dụng Java

Trong Java, nên xem các tệp projected là **cấu hình có thể thay đổi** hoặc **credential có vòng đời riêng**, không phải dữ liệu bất biến được nạp một lần rồi bỏ qua.

### 12.1. Đọc ConfigMap không nhạy cảm

Ví dụ Java 17+, đọc tệp properties:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class ProjectedSettings {
    private static final Path ROOT = Path.of("/var/run/app-context");

    public static Properties loadProperties() throws IOException {
        Path source = ROOT.resolve("config/application.properties");

        Properties properties = new Properties();
        try (var reader = Files.newBufferedReader(source)) {
            properties.load(reader);
        }
        return properties;
    }

    public static String readPodName() throws IOException {
        return Files.readString(ROOT.resolve("meta/pod-name")).trim();
    }

    private ProjectedSettings() {}
}
~~~

**Quan trọng:** gọi **loadProperties()** chỉ lúc khởi động sẽ không tự áp dụng updates sau khi kubelet thay tệp. Ứng dụng phải chủ động gọi lại, sử dụng framework refresh hoặc triển khai rollout restart theo mô hình vận hành đã chọn.

### 12.2. Credential supplier đọc file mới khi cần

Một ví dụ nguyên tắc (không phải client thư viện Kubernetes đầy đủ):

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ProjectedCredentials {
    private static final Path ROOT = Path.of("/var/run/app-context");

    public static String readServiceAccountToken() throws IOException {
        // Đọc path hiện tại; không lưu token lâu dài nếu không có refresh logic.
        // Không log giá trị trả về.
        return Files.readString(ROOT.resolve("identity/token")).trim();
    }

    public static String readApiKey() throws IOException {
        // Chỉ gọi khi thật sự cần; không đưa vào exception message/log.
        return Files.readString(ROOT.resolve("secrets/api-key")).trim();
    }

    private ProjectedCredentials() {}
}
~~~

Thực tế, framework/security client thường có **credential provider/token supplier** hoặc cơ chế refresh chuyên dụng. Ưu tiên dùng chúng nếu hỗ trợ short-lived tokens, TLS và HTTP connection management phù hợp.

**Không làm:**

~~~java
// Không dùng cho production:
// System.out.println(ProjectedCredentials.readServiceAccountToken());
// log.info("apiKey={}", ProjectedCredentials.readApiKey());
~~~

Không đưa credential vào structured logs, trace attributes, exception stack messages, metrics labels hoặc HTTP response.

### 12.3. Sử dụng Path chứ không dựa vào symlink nội bộ

Ứng dụng nên mở đường dẫn **/var/run/app-context/config/application.properties**, không đọc trực tiếp các thư mục mà kubelet dùng để triển khai atomic writer như **..data** hoặc **..timestamp**.

Nếu cần file watcher:

- Theo dõi **thư mục mount**, không chỉ inode cụ thể của file.
- Xác nhận sự kiện **create/rename/symlink swap** mà runtime/CNI/kernel phát sinh.
- Cân nhắc polling có giới hạn để kiểm chứng version khi watcher không đáng tin cậy.
- Parse và **validate toàn bộ cấu hình mới** trước khi áp dụng.
- Nếu cấu hình lỗi, giữ config hợp lệ trước đó và báo metric/event thay vì một cách ngẫu nhiên làm ứng dụng crash-loop.
- Không tải lại credential hay config hàng nghìn lần mỗi giây chỉ để theo đuổi updates gần thời gian thực khi không cần.

### 12.4. Nhiều tệp có quan hệ phụ thuộc

Ví dụ app đọc:

~~~text
config/application.properties      -> API endpoint URL
secrets/api-key                    -> credential cho API endpoint
identity/token                     -> token phục vụ validator ngoài
~~~

Nếu URL/credential bị đổi ở hai nguồn khác nhau, app có thể tạm đọc **endpoint mới + credential cũ**. Projected volume không đảm bảo một transaction ứng dụng giữa các Kubernetes objects.

Chiến lược tốt:

1. Phát hành backend và credential mới trước.
2. Duy trì overlap window cho credential cũ/mới khi khả thi.
3. Đổi cấu hình theo thứ tự được review.
4. Validate cả hai nguồn cùng lúc trước khi switch.
5. Dùng marker version/signed config nếu hệ thống cần consistency chặt.
6. Quan sát lỗi auth và rollback nếu không tương thích.

### 12.5. Tránh đưa dữ liệu secrets vào heap dumps không kiểm soát

Java thường giữ credential dạng String trong heap hoặc security client caches. Volume read-only chỉ hạn chế sửa file, không ngăn token/secret nằm trong memory process. Với hệ thống nhạy cảm:

- Hạn chế tạo các bản copy không cần thiết.
- Không bật heap dump công khai khi gặp OOM mà chưa có bảo vệ lưu trữ, quyền truy cập, retention và encryption.
- Không cho debug endpoint trả biến môi trường hoặc toàn bộ configuration.
- Định nghĩa chính sách thu thập/support diagnostics không được xuất Secret/token.
- Giới hạn quyền đọc Pod filesystem và attach debugger theo RBAC.

## 13. Tích hợp với Deployment, ConfigMap/Secret versioning và desired state

Một Pod lab được tạo trực tiếp rất tiện để quan sát, nhưng production thường dùng **Deployment** hoặc **StatefulSet** để quản lý desired replicas.

### 13.1. Vị trí cấu hình dưới Deployment

Projected volume nằm trong **spec.template.spec** của Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout-api
    spec:
      serviceAccountName: checkout-api-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        fsGroup: 20001
      volumes:
        - name: app-context
          projected:
            defaultMode: 0440
            sources:
              - configMap:
                  name: checkout-config-v2
                  items:
                    - key: application.properties
                      path: config/application.properties
              - secret:
                  name: checkout-credential-v3
                  items:
                    - key: api-key
                      path: secrets/api-key
              - downwardAPI:
                  items:
                    - path: meta/pod-name
                      fieldRef:
                        fieldPath: metadata.name
              - serviceAccountToken:
                  path: identity/token
                  audience: external-verifier
                  expirationSeconds: 3600
                  mode: 0440
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:1.2.0
          volumeMounts:
            - name: app-context
              mountPath: /var/run/app-context
              readOnly: true
~~~

Đây là **mẫu minh họa cấu trúc**, không phải Deployment hoàn chỉnh để apply. Phải thêm resource requests/limits, probes, security context, image/certificate/registry thật và chính sách ServiceAccount phù hợp.

Những tên như **checkout-config-v2**, **checkout-credential-v3** cho thấy pattern **versioned objects**. Với đối tượng immutable, tạo object phiên bản mới và đổi Pod template reference là cách khiến Deployment rollout Pod mới. Đừng hard-code một phiên bản giả rồi giả định nó tồn tại trên cluster.

### 13.2. Vì sao thay ConfigMap không tự rolling update?

Khi sửa **data** của ConfigMap được project, kubelet có thể cập nhật file của những Pod hiện có. Nhưng **Deployment controller không nhất thiết thay Pod**, vì **spec.template** của Deployment không đổi.

Nếu ứng dụng chỉ đọc config lúc startup, có thể chọn:

- **Nạp lại file động** qua framework/application logic.
- **Đổi tên ConfigMap/Secret theo phiên bản** rồi sửa Deployment template để tạo Pod mới.
- Thay annotation template theo version/config hash (được quản lý trong Helm/GitOps) để trigger rollout.
- **kubectl rollout restart deployment/...** theo runbook nếu môi trường cho phép và đã xét khả năng rollout.

Thận trọng nếu dùng checksum **của một Secret yếu/low-entropy** trong annotation công khai; ngay cả hash có thể tiết lộ thông tin qua suy đoán. Dùng cơ chế quản lý version/rollout phù hợp với yêu cầu bảo mật thay vì để lộ nội dung hoặc hash nhạy cảm.

### 13.3. RollingUpdate và projected sources

Trong rollout:

- Pod cũ có thể dùng file phiên bản cũ, Pod mới dùng bản mới.
- Service chỉ nên gửi traffic tới các Pod **Ready**.
- Nếu Secret/ConfigMap phiên bản mới chưa tồn tại, Pod mới có thể mắc **FailedMount**.
- Deployment có thể không đạt **availableReplicas**, làm rollout treo.
- PDB, maxSurge, maxUnavailable và capacity nodes ảnh hưởng thời gian thay Pod.
- Khi dùng token audience mới, external validator phải được cập nhật phù hợp trước khi cho Pod mới xử lý traffic.

**Hãy tạo và xác minh ConfigMap/Secret/ServiceAccount trước khi thay Pod template reference**. Không xóa object cũ ngay khi Pod cũ còn chạy hoặc rollback window còn hiệu lực.

### 13.4. Secret rotation ở nhiều replicas

Với ba replicas và Secret API vừa đổi:

~~~text
Pod A: kubelet node-A đã project credential mới
Pod B: kubelet node-B chưa sync
Pod C: ứng dụng đã đọc file mới nhưng connection pool còn dùng credential cũ
~~~

Một thời gian chuyển tiếp có thể tồn tại. Đối với hệ thống cần zero downtime:

1. Đưa credential mới vào backend/identity provider trước.
2. Cho phép cả cũ/mới trong overlap window nếu policy cho phép.
3. Cập nhật projected Secret/config và reload clients.
4. Đo lỗi xác thực trên toàn bộ Pods.
5. Thu hồi credential cũ sau khi xác minh các Pods đã chuyển.
6. Có phương án rollback khi một replica gặp lỗi.

Không thiết kế key rotation chỉ theo quan sát một Pod và một timestamp.

### 13.5. HPA và Pod scheduling

HPA có thể tăng replicas Deployment, tạo thêm Pod cần mount projected volume. Với một ConfigMap hoặc Secret bị xóa nhầm, **các Pods cũ có thể đang chạy** trong khi Pod mới thất bại mount, làm HPA không đạt desired replicas.

Sự cố này có thể trông giống bài toán capacity. Chẩn đoán cần phân biệt:

- Scheduler **không có node đủ requests**.
- Kubelet **không mount được projected source**.
- Image **không pull được**.
- Readiness probe không đạt dù mount thành công.

Tất cả có thể khiến số Ready Pods thấp, nhưng root cause và cách xử lý khác nhau.

## 14. Bảo mật danh tính: audience, RBAC và quyền tạo Pod

Projected service account token là credential mang identity của ServiceAccount. Cấu hình an toàn không chỉ là mode 0400/0440.

### 14.1. Least privilege ở API layer

Một ServiceAccount ứng dụng không nhất thiết cần quyền Kubernetes API. Nếu không cần API:

- **automountServiceAccountToken: false**.
- **Không khai báo serviceAccountToken source**.
- Không tạo RoleBinding chỉ để dự phòng.

Nếu cần token để xác thực với một hệ thống bên ngoài, dùng audience hẹp tương ứng và bảo đảm validator chỉ chấp nhận token có issuer/signature/binding hợp lệ. Nếu cần Kubernetes API, cấp Role/RoleBinding tối thiểu theo resources/verbs đã xác định.

### 14.2. Quyền tạo Pod có thể tiếp cận Secret

Một người dùng không có quyền **get secrets** nhưng có quyền tạo Pod trong namespace có thể trong một số trường hợp tạo Pod mount Secret và đọc dữ liệu từ container. Vì thế:

- Quyền **create/update Pods/Deployments** là quyền nhạy cảm.
- Admission policies và namespace separation quan trọng.
- Không xem RBAC get Secret bị từ chối là đủ để bảo vệ Secret trước mọi người có quyền điều khiển workload.
- Hạn chế exec/debug/attach, đặc biệt trên Pods gắn credential sản xuất.
- ServiceAccount thực thi trong Pod không cần được cấp get Secret chỉ để kubelet mount Secret được Pod tham chiếu.

### 14.3. Không phân phối token tới tất cả containers

Nếu Pod gồm app, sidecar proxy và sidecar metrics, chỉ những containers cần token mới nên được mount volume chứa token. **Per-container volumeMounts** là một công cụ phân tách quyền trong cùng Pod; tuy vậy các containers vẫn có các bề mặt chia sẻ khác (network namespace, process visibility tùy Pod), nên dữ liệu nhạy cảm cần policy defense in depth.

### 14.4. Ngoài những nguồn đã học

Kubernetes có thể bổ sung các nguồn projected volume khác ở những phiên bản và feature gates khác nhau, ví dụ liên quan trust bundles hoặc chứng chỉ của Pod. Bài này tập trung vào bốn nguồn **ConfigMap, Secret, Downward API, serviceAccountToken** như đề bài. Không áp dụng một source mới vào manifest production khi chưa xác minh API version, feature status, runtime và quy trình rotation/certificate trust của cluster.

## 15. Những kiểu lỗi thiết kế cần tránh

### 15.1. Dùng projected volume làm thư mục ghi

Không làm:

~~~yaml
volumeMounts:
  - name: app-context
    mountPath: /var/log/app
~~~

rồi để ứng dụng ghi logs vào đây. Projected volume không dành cho dữ liệu ghi. Tách logs ra stdout/stderr, hoặc dùng emptyDir/PVC khi cần theo chính sách.

### 15.2. Project cả Secret dù chỉ cần một key

Nếu Secret chứa **database-password**, **external-api-key**, **private-key**, nhưng container chỉ cần external-api-key, hãy dùng **items** chọn đúng key thay vì project toàn bộ. Điều này giảm bề mặt lộ dữ liệu và nhầm lẫn khi debug.

### 15.3. Đặt Secret và ConfigMap trùng đường dẫn

~~~yaml
sources:
  - configMap:
      name: config-a
  - secret:
      name: secret-b
~~~

Nếu cả hai có key **config.json**, đường dẫn project có thể bị va chạm. **Không dựa vào thứ tự sources như một quy tắc override an toàn**. Nên chọn cụ thể:

~~~yaml
sources:
  - configMap:
      name: config-a
      items:
        - key: config.json
          path: public/config.json
  - secret:
      name: secret-b
      items:
        - key: config.json
          path: private/config.json
~~~

Ngoài ra, tránh trùng **volumes[].name** và xung đột **mountPath** giữa những volumes của cùng container.

### 15.4. Dùng optional cho credential bắt buộc

Nếu Secret có **optional: true** nhưng không tồn tại, Pod có thể chạy mà không có secret file. Khi app mặc định dùng một credential yếu, không xác thực hoặc fallback ngoài ý muốn, đây là lỗi bảo mật.

Chỉ dùng optional cho dữ liệu thật sự không bắt buộc và app có logic **fail-closed** an toàn khi cần.

### 15.5. Dùng subPath cho token cần rotate

Khi token file được bind qua subPath, container có thể giữ bản cũ sau khi kubelet cập nhật nguồn; khi token hết hạn, auth thất bại. Mount cả projected volume hoặc cơ chế đọc lại tệp được hỗ trợ; không cố “refresh” bằng cách copy token sang một nơi tĩnh.

### 15.6. In token để debug

Tuyệt đối không:

~~~bash
# KHÔNG CHẠY với token/Secret thật:
# kubectl exec <pod> -- cat /var/run/app-context/identity/token
# kubectl exec <pod> -- cat /var/run/app-context/secrets/api-key
~~~

Bảo mật hơn là kiểm tra **file tồn tại/đọc được**, Pod Events, quyền file, API object references và kết quả xác thực **không chứa credential**. Nếu buộc phải chẩn đoán JWT claim, dùng công cụ/quy trình được phê duyệt và redaction, không paste JWT vào công cụ công khai.

### 15.7. Dùng environment variables cho credential cần cập nhật động

Env vars được chốt khi container khởi động trong phần lớn trường hợp. Với Secret/config cần tự động refresh trong quá trình chạy, projected volume + application reload thường phù hợp hơn env injection. Tuy nhiên volume không tự đảm bảo ứng dụng reload; chọn cơ chế theo yêu cầu runtime và framework.

## 16. Quy trình xử lý sự cố projected volume

Khi thấy Pod không Ready hoặc container không tìm được file, cần tách các tầng:

~~~mermaid
flowchart TD
    A["Pod không hoạt động như mong đợi"] --> B{"Pod đã được scheduler gán Node?"}
    B -->|Không| S["Xem requests, taints, nodeAffinity, node capacity"]
    B -->|Có| C{"Projected volume mount thành công?"}
    C -->|Không| V["FailedMount: ConfigMap, Secret, key, token source"]
    C -->|Có| D{"Tệp có đúng path/mode và process đọc được?"}
    D -->|Không| P["items.path, permissions, fsGroup, mountPath"]
    D -->|Có| E{"Dữ liệu đã cập nhật?"}
    E -->|Không| U["API source vs kubelet sync, subPath"]
    E -->|Có| F{"Ứng dụng reload và dùng đúng nguồn?"}
    F -->|Không| R["Cache, Java reader, token supplier, app rollout"]
    F -->|Có| G["Kiểm tra auth/audience/RBAC và nghiệp vụ"]
~~~

### 16.1. Bước 1 — Đọc Pod status và Events

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Xem:

- Pod có **spec.nodeName** hay vẫn Unschedulable?
- Event **FailedMount** có nhắc tên ConfigMap/Secret/volume không?
- Container state là **Waiting**, **Running**, **Terminated**?
- Có ReadinessProbe failure do file permissions không?
- Có image pull errors hoặc scheduling errors không liên quan volume?

**Không kết luận rằng volume lỗi chỉ vì Pod Pending**; status/Events giúp phân loại.

### 16.2. Bước 2 — Kiểm tra reference và tên/key của nguồn

~~~bash
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get configmap <configmap-name>
kubectl -n production get secret <secret-name>
kubectl -n production get serviceaccount <sa-name>
~~~

Với Secret, **chỉ kiểm tra object và danh sách key theo quyền được cấp**, không trích nội dung Base64 ra màn hình/log. Nếu tổ chức có quyền xem Secret metadata nhưng không xem data, nhờ nhóm sở hữu xác nhận key mà không tiết lộ credential.

So:

- Pod.spec.volumes[].name.
- Pod.spec.volumes[].projected.sources.
- configMap/secret **name** đúng cùng namespace.
- **items[].key** có tồn tại không?
- **items[].path** có hợp lệ, có trùng đường dẫn khác không?
- Pod.spec.serviceAccountName có tồn tại không?
- serviceAccountToken.path/audience/expirationSeconds hợp lệ và được cluster hỗ trợ?

### 16.3. Bước 3 — Kiểm tra đường dẫn mount và quyền tệp

~~~bash
kubectl -n production get pod <pod-name> \
  -o jsonpath='{.spec.containers[*].volumeMounts}{"\n"}'

kubectl -n production describe pod <pod-name>
~~~

Nếu có quyền exec và quy trình an toàn:

~~~bash
kubectl -n production exec <pod-name> -c <container-name> -- \
  ls -la /var/run/app-context

kubectl -n production exec <pod-name> -c <container-name> -- \
  /bin/sh -c 'test -r /var/run/app-context/config/application.properties && echo config-readable'
~~~

**Không dùng exec tới các Secret/token thật rồi cat nội dung**. Nếu container image không có **/bin/sh** hoặc **ls**, dùng công cụ quan sát phù hợp với image/runtime và chính sách debug; không tự thay image production chỉ để có shell.

Nếu file hiện hữu nhưng unreadable, đọc:

- Pod/container **runAsUser, runAsGroup, fsGroup**.
- Projected **defaultMode** và item **mode**.
- Container nào thực sự được mount volume.
- **mountPath** có đúng và bị một volume khác che không?
- Platform có behavior ownership khác cho ServiceAccount token không?

### 16.4. Bước 4 — So source API với file trong container

Khi ConfigMap thay nhưng app vẫn thấy cũ:

1. Xác nhận **ConfigMap.data** trong API đã là version mới (không tiết lộ Secret).
2. Xác nhận Pod vẫn tham chiếu đúng ConfigMap/Secret **name**.
3. Xác nhận file đang đọc **không qua subPath**.
4. Chờ/đo kubelet sync theo thời gian hợp lý.
5. Đọc lại path qua một process mới để phân biệt file mới với file descriptor cũ.
6. Đánh giá ứng dụng có reload hay không.

Nếu Secret mới trong API nhưng app vẫn dùng credential cũ, kiểm tra logic auth client và overlap window; không in Secret để so bằng mắt.

### 16.5. Bước 5 — Phân biệt lỗi token với RBAC

Một API request bằng token có thể trả:

| Dấu hiệu | Khả năng | Cần điều tra |
| --- | --- | --- |
| **401 Unauthorized** | Token sai/expired, audience/issuer/binding không hợp lệ | Token supplier, audience, validator, kubelet rotation |
| **403 Forbidden** | Identity được xác thực nhưng thiếu quyền | ServiceAccount, Role, RoleBinding, admission |
| Timeout/TLS error | Network/DNS/certificate lỗi | Service DNS, CNI, NetworkPolicy, trust store |
| Request thành công rồi lỗi sau một thời gian | Token bị cache và hết hạn | Ứng dụng có mở lại file token không? |
| Chỉ Pod trên một Node bị lỗi | Kubelet/node sync/volume runtime | Node events và kubelet/platform logs |
| Cùng Pod nhiều containers đọc khác nhau | Mounts/UID/GID không đồng nhất | Per-container volumeMounts và securityContext |

**Không sửa RBAC khi thật ra audience không được chấp nhận**. Ngược lại, token hợp lệ không có nghĩa ServiceAccount có quyền thao tác.

## 17. Bảng triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Xử lý có kiểm soát |
| --- | --- | --- |
| **FailedMount** vì ConfigMap không tồn tại | Sai tên/namespace hoặc object chưa apply | Tạo đúng object trước Pod/Deployment |
| **FailedMount** vì Secret key thiếu | items.key không tồn tại | Sửa key/path hoặc source of truth |
| Pod chạy nhưng tệp mong muốn không có | Source optional, items sai hoặc mountPath khác | So Pod volume spec với filesystem |
| Secret file hiện hữu nhưng process non-root đọc lỗi | UNIX permissions/ownership/fsGroup | Kiểm tra mode/UID/GID; không dùng 0777 |
| ServiceAccount token file chưa được tạo | TokenRequest/kubelet/API issue hoặc path/spec sai | Pod Events, node/control plane, config |
| Token có file nhưng API trả 401 | Audience/expiry/issuer không hợp lệ | Điều chỉnh audience và token refresh |
| API trả 403 | RBAC của ServiceAccount thiếu quyền | Cấp Role/RoleBinding hẹp, đúng namespace |
| automount=false nhưng vẫn có token | Có serviceAccountToken projection explicit | Kiểm tra volumes/volumeMounts thực tế |
| Token hết hạn sau vài giờ chạy | Ứng dụng cache token file cũ hoặc subPath | Reload token path khi cần, bỏ subPath |
| ConfigMap API đổi nhưng file vẫn cũ tạm thời | Kubelet chưa sync/cache/watch delay | Đợi/đo sync, xem kubelet health |
| File ConfigMap mới nhưng Java vẫn dùng v1 | App chỉ đọc lúc startup | Reload framework hoặc rollout Pod |
| Secret đã rotate nhưng connection vẫn dùng cũ | Connection pool/token supplier cache | Refresh credential và connections có kiểm soát |
| Projected volume không thể ghi | Đây là read-only volume | Dùng emptyDir/PVC cho writable data |
| Hai sources có cùng file name/path | Collision/override khó dự đoán | Dùng items.path tách thư mục |
| Downward API labels không thấy đổi trong env | Env vars tĩnh từ startup | Dùng volume file và reload khi cần |
| resourceFieldRef không hợp lệ | Sai containerName/resource/divisor | So container name và schema |
| Pod mới FailedMount nhưng Pod cũ vẫn chạy | Object tham chiếu bị xóa/đổi giữa rollout | Khôi phục source, quản lý phiên bản |
| ConfigMap immutable không sửa được | immutable: true | Tạo versioned object và đổi template |
| File quyền đúng nhưng sidecar không cần token vẫn thấy | Mount toàn volume vào sidecar | Tách volume/mount theo container |
| Tệp Secret/token bị lộ qua logs | Code/debug đã in dữ liệu | Thu hồi credential, redaction, incident response |
| Cluster Windows không dùng được fsGroup pattern | Khác semantics nền tảng | Thiết kế riêng và xác minh docs/runtime |
| Không có Pod Node phù hợp | Scheduler constraint, không phải volume | Xem FailedScheduling và resource requests |
| Thay ServiceAccount không đổi quyền như dự kiến | RoleBindings/token identity, Pod lifecycle | Kiểm tra SA, RBAC và Pod rollout |
| Config và credential đổi không đồng thời | Hai API objects cập nhật độc lập | Versioning/rollout/overlap window |
| Container dùng hard-coded /etc/app path | mountPath khác path app đọc | Sửa app config hoặc mount path an toàn |
| Kubelet không refresh token khi API server sự cố | TokenRequest không khả dụng tạm thời | Quan sát node/control plane, recovery policy |
| GitOps ghi đè ConfigMap vừa patch | Nguồn desired state không được cập nhật | Sửa Git/controller ownership |
| Tệp cũ còn qua file descriptor | Atomic writer đổi symlink, process giữ inode | Đóng/mở lại path đúng |
| Pod file tree hiển thị **..data** | Cơ chế atomic writer bình thường | Không sửa symlink nội bộ bằng tay |
| ReadinessProbe thất bại dù file có dữ liệu | Mode/permission hoặc command/path sai | Test quyền từ UID app, xem probe event |

## 18. Checklist thiết kế trước production

### Thiết kế sources và paths

- [ ] **projected** có thật là loại volume cần dùng, thay vì PVC/emptyDir?
- [ ] Bốn sources được lựa chọn có cần thiết cho từng container không?
- [ ] Các ConfigMaps/Secrets được tham chiếu cùng namespace với Pod?
- [ ] **items.key** và **items.path** đúng, không có collision/overlap?
- [ ] Đã đặt thư mục con tách **config**, **secrets**, **meta**, **identity**?
- [ ] Đã cân nhắc optional chỉ cho dữ liệu không bắt buộc?
- [ ] Đã kiểm tra các trường downwardAPI/resourceFieldRef thật sự hỗ trợ trên cluster?
- [ ] Có nguồn ConfigMap/Secret immutable hoặc versioned cần rollout không?

### Danh tính và bảo mật

- [ ] Có thật cần **serviceAccountToken** trong container này không?
- [ ] Nếu cần, **audience** có đúng validator và mục đích?
- [ ] **expirationSeconds** phù hợp với chính sách và thư viện token refresh?
- [ ] **automountServiceAccountToken** có chủ đích, không vô tình gắn thêm token mặc định?
- [ ] ServiceAccount có **RBAC tối thiểu** hoặc không có quyền nếu không dùng API?
- [ ] Quyền tạo Pod/Deployment, get/patch Secret và exec được giới hạn?
- [ ] UNIX file modes và ownership hoạt động với **runAsUser/fsGroup** trên platform thật?
- [ ] Token/Secret chỉ mount vào containers cần nó, không in logs/metrics?
- [ ] Secret được quản lý theo chính sách encryption/secret manager/audit?
- [ ] Có egress policy và TLS/identity validation cho hệ thống nhận token?
- [ ] Có incident/rotation procedure khi token/Secret bị lộ không?

### Cập nhật và vận hành

- [ ] Ứng dụng có reload file ConfigMap/Secret/token khi nội dung thay không?
- [ ] Không dùng **subPath** với source cần cập nhật?
- [ ] Đã đo kubelet sync delay và xác định SLO cập nhật phù hợp?
- [ ] Có cách chuyển credential với overlap window, tránh lỗi cho replicas chưa sync?
- [ ] Deployment rollout có readiness/maxSurge/maxUnavailable và capacity thích hợp?
- [ ] ConfigMap/Secret được tạo trước khi Pods mới tham chiếu?
- [ ] Có cơ chế versioning/checksum hoặc rollout khi app chỉ đọc lúc startup?
- [ ] GitOps/controller ownership không xung đột với thao tác sửa nóng?
- [ ] Có metrics/Events cảnh báo FailedMount, auth failures và config drift?
- [ ] Có runbook khi Pod Pending do scheduler khác với failure mount?
- [ ] Có cleanup và rollback cho ConfigMap/Secret versions sau khi xác minh ổn định?

## 19. Các hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Projected volume là ổ đĩa ghi tạm” | Nó là tập tệp chỉ đọc từ các nguồn được hỗ trợ |
| “Một projected volume tương đương một Secret” | Có thể kết hợp ConfigMap, Secret, downwardAPI, token |
| “Có thư mục secrets/ thì sidecar tự bị chặn” | Ranh giới là mounts/permissions/container security |
| “ConfigMap data update làm Deployment restart” | File có thể update nhưng Pod/app không tự restart/reload |
| “Secret luôn cập nhật lập tức” | Kubelet sync/cache có độ trễ |
| “Kubernetes sẽ tự reload properties trong Java” | App/framework phải reload hoặc rollout |
| “subPath nhận update giống mount thư mục” | subPath có thể giữ bản cũ |
| “readOnly mount nghĩa root process không thể đọc Secret” | Read-only cấm ghi, không cấm đọc khi có quyền |
| “base64 của Secret là mã hóa” | Base64 chỉ là encoding |
| “Pod ServiceAccount phải có get secrets để mount Secret” | Kubelet lấy Secret; quyền tạo Pod/refs cũng nhạy cảm |
| “Không có get secret là không ai tạo Pod đọc được Secret” | Người có quyền điều khiển Pod có thể tạo volume tham chiếu |
| “Downward API là toàn bộ Kubernetes API” | Chỉ các trường Pod/container được hỗ trợ |
| “metadata.labels trong env tự đổi khi labels đổi” | Env thường chốt lúc startup; volume file có thể cập nhật |
| “resourceFieldRef thể hiện CPU đang dùng” | Nó thể hiện request/limit được khai báo, không usage |
| “automount=false bảo đảm không bao giờ có token” | Explicit projection vẫn có thể tạo token |
| “Token audience nào cũng dùng gọi API server” | API server/validator phải chấp nhận audience |
| “expirationSeconds là giờ token thay chính xác” | Thời lượng mong muốn và kubelet refresh theo cơ chế riêng |
| “Token đã project có thể log để debug an toàn” | Đây là bearer credential nhạy cảm |
| “Đổi service account token tự cấp quyền admin” | RBAC/validation vẫn quyết định quyền |
| “Mọi sources đổi đồng bộ như một transaction DB” | Chúng có lifecycle và timestamps riêng |
| “Secret/ConfigMap có thể cross-namespace trực tiếp trong source” | Tham chiếu nguồn namespaced phải hợp lệ trong namespace Pod |
| “Xóa Pod là xóa ConfigMap và Secret” | Các API objects đó có vòng đời riêng |
| “ReadonlyRootFilesystem cấm mọi loại volume” | Writable volume khác có thể mount nếu được thiết kế |
| “Dùng 0444 cho token để khỏi lỗi permissions luôn an toàn” | World-readable mở rộng bề mặt đọc credential |
| “Tăng replicas sửa lỗi FailedMount thiếu Secret” | Thêm Pods sẽ tiếp tục gặp source thiếu |
| “Mọi project sources hỗ trợ như nhau trên mọi version” | Nguồn/feature tùy API version và platform |

## 20. Câu hỏi tự kiểm tra

1. Projected volume khác **emptyDir** về mục đích và quyền ghi như thế nào?
2. Bốn nguồn cơ bản được kết hợp trong bài là những nguồn nào?
3. **volumes[].projected.sources** có vai trò gì trong Pod.spec?
4. **items.key** khác **items.path** như thế nào?
5. Tại sao nên đặt config, secrets, metadata và token ở những thư mục con riêng?
6. Nếu ConfigMap và Secret đều có key **settings.json**, bạn sẽ tránh xung đột path thế nào?
7. Nếu một key bắt buộc của Secret không tồn tại, Pod có thể biểu hiện ra sao?
8. Khi nào nên dùng **optional: true** và khi nào nó che giấu lỗi nghiêm trọng?
9. Vì sao ConfigMap không nên chứa database password?
10. **metadata.name**, **metadata.namespace**, **metadata.labels** trong Downward API mô tả đối tượng nào?
11. Khác biệt cập nhật giữa Downward API **environment variable** và **volume file** là gì?
12. resourceFieldRef **requests.cpu** cho biết CPU usage hiện tại hay tài nguyên được yêu cầu?
13. Một value **250m** với divisor **1m** thường được biểu diễn ra sao?
14. ServiceAccount projected token khác Secret token tĩnh về vòng đời thế nào?
15. **audience** có ý nghĩa gì khi token được dùng bởi external validator?
16. **expirationSeconds: 3600** có bảo đảm token chỉ được đổi đúng mỗi giờ không?
17. Vì sao Java client cần cơ chế mở lại token file khi credential được rotate?
18. Pod đặt **automountServiceAccountToken: false** có thể có explicit projected token không?
19. Vì sao một ServiceAccount có token hợp lệ vẫn có thể nhận **403 Forbidden**?
20. Khi token bị từ chối với **401**, cần kiểm tra những nguyên nhân nào?
21. Tại sao file projected có thể được cập nhật nhưng app Java vẫn dùng config cũ?
22. **subPath** ảnh hưởng thế nào tới cập nhật ConfigMap/Secret/token?
23. **..data** symlink liên quan gì tới cơ chế cập nhật file?
24. Vì sao defaultMode **0440** không đủ để chắc chắn process UID 10001 đọc được file?
25. **fsGroup** có vai trò gì trên Linux và vì sao cần kiểm tra hiệu quả thật?
26. Nếu sidecar chỉ cần Pod name, có nên mount toàn bộ volume chứa Secret/token vào sidecar không?
27. Vì sao người có quyền tạo Pod cũng cần được kiểm soát như quyền đọc Secret?
28. Nếu ConfigMap và Secret đổi theo hai bước riêng, ứng dụng có nguy cơ đọc trạng thái không nhất quán thế nào?
29. Đổi ConfigMap data có tự trigger Deployment RollingUpdate không?
30. Khi dùng versioned Secret, cần cập nhật Deployment và giữ rollback window ra sao?
31. Trong lab, vì sao chỉ dùng **test -r**/**test -s** cho Secret/token thay vì **cat**?
32. Làm sao phân biệt Pod Pending do scheduling với Pod bị **FailedMount**?
33. Khi image container không có **sh** hoặc **ls**, nên debug projected volume ra sao theo quy trình?
34. Vì sao **readOnlyRootFilesystem: true** không thay thế projected volume readOnly?
35. Nếu API server gặp sự cố, cơ chế refresh serviceAccountToken có thể bị ảnh hưởng thế nào?
36. Khi nào nên chọn PVC, CSI ephemeral, Secret manager hoặc External Secrets thay cho projected volume đơn giản?

**Ghi nhớ:** **Projected volume gom cấu hình ConfigMap, dữ liệu Secret, metadata Downward API và serviceAccountToken thành một cây tệp chỉ đọc của Pod.** Mỗi nguồn có **path, mode, quyền truy cập, cách làm mới và vòng đời khác nhau**: ConfigMap/Secret/downwardAPI có thể được kubelet cập nhật với độ trễ, còn token được yêu cầu theo **audience/expirationSeconds** và cần được ứng dụng đọc lại khi xoay vòng. **Không dùng subPath cho dữ liệu cần refresh**, không in Secret/token ra logs, giới hạn RBAC và mounts, và xác minh cả **API objects → kubelet projection → quyền file → ứng dụng reload/authentication** khi xử lý sự cố. Với production, phải quản lý version, rollout, rotation, observability và rollback theo nguồn desired state.
