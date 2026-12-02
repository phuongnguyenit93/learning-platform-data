# Giới hạn cập nhật khi gắn bằng subPath và nhu cầu tải lại cấu hình của ứng dụng

> **Chương: ConfigMap.** Thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, bài học gắn với mục tiêu hiểu cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm là phân biệt **ConfigMap đã được cập nhật trong API** với **tệp cấu hình mà container nhìn thấy** và **giá trị cấu hình ứng dụng thực sự đang sử dụng**, đặc biệt khi dùng `subPath`.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích ConfigMap cung cấp cấu hình cho Pod qua **volume thông thường**, **mount bằng `subPath`**, **biến môi trường**, hoặc truy vấn API, và chỉ ra cơ chế cập nhật của từng cách.
2. Nêu lý do **container dùng ConfigMap như một `subPath` volume mount không nhận được cập nhật nội dung ConfigMap tại mount đang tồn tại**.
3. Phân biệt ba bước: **ConfigMap trong API đổi** → **tệp mounted volume đổi** → **ứng dụng nạp lại cấu hình**; không coi chúng diễn ra đồng thời hoặc tự động.
4. Trình bày độ trễ cập nhật ConfigMap do kubelet theo dõi/đồng bộ và giới hạn khi ứng dụng chỉ đọc file một lần hoặc giữ file descriptor cũ.
5. So sánh các chiến lược **tải lại động**, **rollout restart**, **ConfigMap có phiên bản/immutable** và automation có kiểm soát.
6. Thực hành với hai Deployment đọc cùng ConfigMap qua **mount thư mục** và **mount `subPath`**, quan sát khác biệt khi sửa ConfigMap và khi tạo lại Pod.
7. Chẩn đoán ứng dụng dùng cấu hình cũ mà không làm gián đoạn workload production một cách tùy tiện.

## 1. Đừng nhầm ba loại “cấu hình hiện tại”

ConfigMap là đối tượng Kubernetes **namespaced** chứa dữ liệu cấu hình **không nhạy cảm**, chủ yếu qua `data` (chuỗi UTF-8) hoặc `binaryData` (giá trị mã hóa base64 khi mô tả trong YAML). Ứng dụng không nhất thiết đọc ConfigMap trực tiếp từ Kubernetes API: thông thường, kubelet cung cấp nội dung cho Pod ở dạng volume file hoặc inject thành biến môi trường lúc tạo container.

Một thay đổi như `MODE=blue` → `MODE=green` có **ba tầng trạng thái khác nhau**:

| Tầng | Đang chứa gì? | Khi nào đổi? |
|---|---|---|
| **1. ConfigMap object trên API server** | `data.MODE: green` sau `kubectl apply`. | Khi request cập nhật được API chấp nhận. |
| **2. File đang được mount vào container** | Ví dụ `/etc/myapp/app.conf`. | Với **volume ConfigMap thông thường**, kubelet cập nhật **sau một khoảng trễ**; với **`subPath` đang mount**, không nhận cập nhật live. |
| **3. Giá trị ứng dụng thực đang dùng** | Biến cấu hình được parse/nạp vào bộ nhớ, connection pool, feature flag. | Chỉ khi **ứng dụng chủ động đọc lại**, nhận tín hiệu reload hoặc được khởi động lại với dữ liệu mới. |

```mermaid
flowchart LR
    U["kubectl apply / GitOps"] --> CM["ConfigMap trong Kubernetes API"]
    CM -->|"kubelet đồng bộ bất đồng bộ"| PV["Volume ConfigMap thông thường"]
    CM -.->|"subPath bind mount không cập nhật live"| SP["Tệp subPath đang mount"]
    CM -->|"Inject lúc tạo container"| ENV["Biến môi trường"]
    PV -->|"Ứng dụng tự đọc lại / reload"| APP["Cấu hình hiệu lực của tiến trình"]
    SP -->|"Cần tạo mount mới khi muốn nội dung mới"| POD["Pod được thay thế"]
    POD --> APP
    ENV --> APP
```

Sơ đồ cho thấy **lớp Kubernetes có thể đã thay đổi thành công nhưng ứng dụng chưa thay đổi**. Sự khác biệt rất quan trọng khi rollout, vận hành blue/green, đổi config proxy hoặc khắc phục lỗi sau phát hành.

### 1.1 Các con đường cung cấp ConfigMap

| Cách sử dụng | Ví dụ | Khi sửa ConfigMap cùng tên | Cần lưu ý |
|---|---|---|---|
| **Mount cả thư mục của ConfigMap** | `volumeMounts[].mountPath: /etc/myapp/config` | Kubelet thường cập nhật file **bất đồng bộ** trong Pod đang chạy. | Ứng dụng vẫn có thể giữ cấu hình cũ nếu không đọc lại. |
| **Mount một file bằng `subPath`** | `mountPath: /etc/myapp/app.conf`, `subPath: app.conf` | **Không cập nhật nội dung ở mount hiện hữu**. | Tạo Pod mới/mount mới là cách đáng tin cậy để lấy nội dung mới. |
| **Biến môi trường `env`/`envFrom`** | `configMapKeyRef`, `configMapRef` | **Không đổi trong tiến trình/container đang chạy**. | Cần tạo lại container/Pod để nhận biến môi trường mới. |
| **Ứng dụng gọi Kubernetes API** | Client đọc `ConfigMap.data` khi được phép | Có thể thấy nội dung mới khi chủ động đọc/watch API. | Cần RBAC, xử lý retry/cache/watch và kiểm soát quyền. |
| **Projected volume chứa ConfigMap** | `volumes[].projected.sources[].configMap` | Thông thường được cập nhật bất đồng bộ; **khi gắn qua `subPath` cũng không live update**. | Cần kiểm tra từng source, đường file và cách ứng dụng đọc. |

**Chú ý:** thay dữ liệu ConfigMap **không tự tạo revision mới của Deployment**, và Kubernetes **không tự gọi lệnh reload trong ứng dụng**. Cần thiết kế đường chuyển cấu hình thành trạng thái hiệu lực.

## 2. Volume ConfigMap thông thường được cập nhật ra sao?

Pod có thể mount toàn bộ các key của ConfigMap thành các file trong một thư mục. Ví dụ ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: config-lab
data:
  app.conf: |
    MODE=blue
    FEATURE_LIMIT=10
  MODE: blue
```

Trích đoạn PodSpec sử dụng volume thông thường:

```yaml
volumes:
  - name: config
    configMap:
      name: app-settings
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: config
        mountPath: /etc/demo
        readOnly: true
```

Khi Pod được tạo, container có thể đọc `/etc/demo/app.conf` và `/etc/demo/MODE`. Với ConfigMap **không immutable**, khi object trên API thay đổi, kubelet cuối cùng có thể cập nhật tệp trong volume của Pod còn sống.

### 2.1 “Tự cập nhật” không có nghĩa “ngay lập tức”

Kubelet đồng bộ nội dung volume theo cơ chế theo dõi và lịch sync. Thời gian lan truyền phụ thuộc cơ chế phát hiện thay đổi được cấu hình như **watch**, **cache có TTL** hoặc **poll trực tiếp**, và chu kỳ đồng bộ kubelet.

Tài liệu Kubernetes thường mô tả độ trễ tối đa theo dạng:

> **Độ trễ đồng bộ của kubelet + độ trễ lan truyền của cơ chế cache/watch**.

Ví dụ một cấu hình kubelet có chu kỳ đồng bộ cỡ một phút; không có nghĩa mọi cluster bảo đảm đổi file trong đúng 60 giây. Cơ chế managed cluster, tải controller/node và đường API có thể ảnh hưởng thời gian thực tế. Đừng dùng việc cập nhật ConfigMap làm tín hiệu đồng bộ thời gian thực cho nghiệp vụ cần độ trễ chắc chắn.

**Cách đo đúng:** ghi lại thời điểm ConfigMap API đổi, thời điểm container nhìn thấy nội dung mới và thời điểm ứng dụng xác nhận đã áp dụng. Ba mốc này có thể khác nhau.

### 2.2 Cập nhật file theo kiểu thay thế nguyên tử

Kubernetes thường sử dụng cơ chế *atomic writer* cho các volume cấu hình được chiếu vào container: phiên bản file mới được chuẩn bị, sau đó liên kết tới bộ file hiện hành được chuyển đổi. Vì thế người quan sát có thể thấy các liên kết như `..data` trong thư mục mount.

Hệ quả đối với ứng dụng:

- **Mở lại đường dẫn file** khi cần đọc mới có thể thấy nội dung sau cập nhật.
- Nếu tiến trình giữ **file descriptor đang mở** tới nội dung cũ, đọc tiếp descriptor đó có thể vẫn nhìn dữ liệu cũ do nó trỏ tới file/inode trước khi đổi.
- Một watcher chỉ gắn `inotify` trên **inode file cũ** có thể bỏ lỡ cách Kubernetes thay liên kết; cần quan sát đường dẫn/thư mục phù hợp và **mở lại file** theo thiết kế. Không giả định mọi thư viện file watcher đều tương thích.
- Cập nhật volume không đồng nghĩa một thay đổi nghiệp vụ đã được áp dụng an toàn; app có thể cần parse/validate đầy đủ rồi chuyển cấu hình hiệu lực theo cơ chế riêng.

### 2.3 Mount cả thư mục có thể che nội dung vốn có trong image

Nếu image đã chứa `/etc/myapp/conf.d/default.conf` và bạn mount cả ConfigMap lên `/etc/myapp/conf.d`, các file sẵn có ở vị trí đó có thể **bị che** bởi volume mount. Đây là một lý do phổ biến khiến người vận hành chọn `subPath` để ghi đè **một** file mà giữ nguyên file khác trong thư mục.

Tuy nhiên, lợi ích “chỉ mount một file” đi kèm đánh đổi: **nội dung file gắn bằng `subPath` không được làm mới tự động**. Nếu ứng dụng cần cập nhật config tại runtime, cân nhắc mount cả ConfigMap vào **một thư mục riêng** (ví dụ `/etc/myapp/dynamic-config`) rồi chỉ cho app trỏ tới file ở đó, thay vì mount đè thư mục config gốc.

## 3. `subPath` là gì và tại sao nó chặn cập nhật live?

`volumeMounts[].subPath` cho phép container mount **một đường dẫn con** của volume tại một vị trí nhất định. Với ConfigMap, điều này thường dùng để mount **một key thành một file** trong thư mục cấu hình vốn đã tồn tại.

Ví dụ:

```yaml
volumes:
  - name: config
    configMap:
      name: app-settings
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: config
        mountPath: /tmp/app.conf
        subPath: app.conf
        readOnly: true
```

Cách hiểu:

- `volumes[].configMap.name: app-settings` xác định nguồn dữ liệu.
- `subPath: app.conf` chọn một đường dẫn con tương ứng với key/file trong volume.
- `mountPath: /tmp/app.conf` xác định đường dẫn container nhìn thấy.
- Kubelet tạo một **bind mount** cho đường dẫn con khi Pod/container được thiết lập.

Khi ConfigMap đổi, cơ chế cập nhật của volume gốc có thể thay file/liên kết đích. **Bind mount của `subPath` đã gắn với đường dẫn/file ban đầu không theo liên kết mới**, nên container **tiếp tục nhìn nội dung cũ** tại `/tmp/app.conf`.

Đây là **giới hạn thiết kế của kiểu mount**, không phải lỗi kubelet “chưa chờ đủ lâu”. Tăng thời gian chờ nhiều phút hoặc điều chỉnh `syncFrequency` không làm file `subPath` hiện hữu chuyển sang phiên bản mới.

### 3.1 Phân biệt `subPath` với `subPathExpr`

`subPathExpr` cho phép tạo đường dẫn con có biểu thức mở rộng biến môi trường được hỗ trợ; nó **không** phải cơ chế theo dõi ConfigMap. Một container dùng ConfigMap qua `subPathExpr` cũng **không nhận cập nhật live** tại mount đó. Không dùng `subPathExpr` để “sửa” hạn chế của `subPath`.

### 3.2 Một key bị đổi/xóa thì sao?

Với **mount thư mục**:

- Khi ConfigMap còn key và nội dung key thay đổi, kubelet có thể cập nhật file tương ứng sau độ trễ.
- Khi key bị xóa, file tương ứng có thể biến mất trong tập file projected mới; ứng dụng cần xử lý thiếu file/key.
- Nếu cấu hình dùng `items` để chọn một tập key, chỉ các đường file được chỉ định xuất hiện; sự thiếu key bắt buộc có thể khiến mount/Pod khởi động lỗi.

Với **mount `subPath` đang tồn tại**, không nên kỳ vọng file đang bind tự thay đổi hoặc biến mất theo ConfigMap. Khi Pod/container được tạo lại, kubelet sẽ thiết lập mount mới dựa trên cấu hình hiện tại, và **có thể gặp lỗi nếu key/path nguồn không còn**.

### 3.3 Trả lời câu hỏi quan trọng: “Restart container” hay “thay Pod”?

Trong một Deployment, phương án vận hành dễ dự đoán là **rollout để thay Pod**, buộc kubelet tạo **mount mới** từ ConfigMap hiện tại. `kubectl rollout restart deployment/...` thay Pod template annotation, làm Deployment triển khai Pod mới theo chiến lược; **không đơn thuần gửi SIGHUP vào tiến trình đang chạy**.

Nếu một container bị kubelet restart trong **cùng Pod**, đừng dựa vào điều đó như một quy trình chuẩn để bảo đảm mount `subPath` được thiết lập lại với dữ liệu mới. Muốn kết quả có thể kiểm chứng, hãy **tạo Pod mới** và quan sát dữ liệu tại mount sau khi Pod mới khởi động.

## 4. Biến môi trường cũng không cập nhật live

Trường hợp khác dễ gây nhầm:

```yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: MODE
```

Kubelet lấy giá trị `MODE` khi tạo container rồi cung cấp thành biến `APP_MODE` cho tiến trình. Sau khi ConfigMap đổi, **biến môi trường của tiến trình đang chạy vẫn giữ giá trị cũ**. Điều này khác với file mount thư mục có thể được kubelet cập nhật.

`envFrom.configMapRef` cũng hoạt động theo nguyên tắc inject biến lúc container khởi động. Tên key ConfigMap không hợp lệ làm tên biến môi trường có thể bị bỏ qua khi inject qua `envFrom`; ở ví dụ trên, `MODE` là tên hợp lệ, còn tên file `app.conf` **không phải tên biến môi trường phù hợp** để dùng làm env key mà không ánh xạ rõ qua `configMapKeyRef`.

Ngoài ra, ConfigMap có cờ `immutable: true`: khi đã bật, không thể cập nhật `data`/`binaryData` hoặc đổi ngược cờ immutable trên object đó. Muốn phát hành cấu hình mới, nên tạo **ConfigMap tên mới**, chỉnh tham chiếu trong Pod template rồi rollout; tránh xóa/tạo lại cùng tên một cách vội vàng vì Pod/mount hiện hữu và tham chiếu có thể không cư xử như mong đợi.

## 5. Ứng dụng có cần tải lại cấu hình hay không?

**Có thể có**, tùy ứng dụng. Việc nhìn thấy file mới tại đường dẫn volume và việc **ứng dụng sử dụng file mới** là hai việc khác nhau.

| Kiểu ứng dụng | Ứng dụng làm gì với file? | Mount thư mục tự cập nhật đủ chưa? |
|---|---|---|
| Đọc file **mỗi request** hoặc trước mỗi job | Mở đường dẫn và đọc lại theo luồng xử lý. | **Có thể đủ** sau khi kubelet cập nhật; cần cache/consistency phù hợp. |
| Đọc **một lần khi startup** | Parse file rồi giữ cấu hình trong bộ nhớ. | **Chưa đủ**; cần reload chính thức hoặc thay Pod. |
| Tự theo dõi file/thư mục | Watch rồi parse lại cấu hình. | **Có thể đủ**, nếu watcher tương thích kiểu thay liên kết của volume và xử lý lỗi. |
| Server hỗ trợ tín hiệu reload | Ví dụ phần mềm hỗ trợ `SIGHUP`/lệnh reload riêng. | Cần cơ chế gọi reload **sau khi nội dung file mới đã sẵn sàng**. |
| Dùng env `configMapKeyRef` | Đọc biến môi trường đã được inject lúc startup. | **Không**; thường cần thay container/Pod. |
| Dùng `subPath` | File ở bind mount hiện hữu giữ nội dung cũ. | **Không**; reload tiến trình vẫn đọc file cũ nếu mount chưa được tạo lại. |

### 5.1 Ba chiến lược cập nhật có kiểm soát

**Chiến lược A — Hot reload với mount thư mục:** Ứng dụng đọc lại file, hoặc có endpoint/tín hiệu reload; volume không dùng `subPath`. Xác minh nội dung mới đã có, parse/validate trước khi áp dụng, giữ cấu hình trước nếu parse lỗi, ghi log phiên bản đang dùng và có cơ chế rollback. Phù hợp với proxy, web server hoặc ứng dụng hỗ trợ dynamic config rõ ràng.

**Chiến lược B — Thay Pod qua rollout:** Dùng khi cấu hình chỉ đọc lúc startup, khi ứng dụng không hỗ trợ reload hoặc khi đang gắn `subPath`. Tạo revision Pod template mới (chẳng hạn thay tham chiếu ConfigMap hoặc dùng `kubectl rollout restart`) để Deployment tạo Pod với mount/env mới. Cấu hình readiness, rolling update, capacity và thời gian drain phải phù hợp để giảm gián đoạn.

**Chiến lược C — ConfigMap có phiên bản/immutable:** Tạo ConfigMap mới với tên hoặc hậu tố hash từ nội dung (ví dụ `app-settings-v2`), cập nhật `Deployment.spec.template.volumes[].configMap.name` sang tên đó, để Deployment rollout qua revision mới. Phương án này giúp **tái lập** cùng cấu hình cho các Pod của một revision và rollback rõ ràng hơn, miễn bản cấu hình cũ vẫn còn được lưu giữ.

### 5.2 Không có reload tự động do Kubernetes gửi

Kubelet chỉ có trách nhiệm cung cấp file qua volume; Kubernetes **không mặc nhiên gửi SIGHUP**, gọi API reload hay làm ứng dụng parse lại cấu hình khi ConfigMap thay đổi.

Nếu dùng controller reloader/sidecar bên ngoài:

- Xác định nó **theo dõi đối tượng nào** và hành động cụ thể là **kích hoạt rollout**, **gửi tín hiệu** hay **gọi API của ứng dụng**.
- Dùng RBAC tối thiểu, tránh cấp quyền sửa mọi Deployment/Secret trong cluster.
- Kiểm soát debounce, giới hạn tốc độ rollout và thay đổi đồng thời để tránh vòng cập nhật liên tục.
- Kiểm thử chuyện nhiều ConfigMap cùng thay đổi, đổi cấu hình sai và rollback.
- Lưu ý một sidecar cùng Pod **không tự có quyền gửi signal cho tiến trình container khác**; phụ thuộc chia sẻ process namespace, quyền tín hiệu hoặc giao diện reload của ứng dụng.

Một webhook/operator/reloader được cài thêm **không phải tính năng ngầm định của ConfigMap**. Khi thấy Pod tự rollout sau khi ConfigMap đổi, cần tìm controller đó hoặc automation CI/CD đang thực thi.

### 5.3 Chú ý tới thời điểm “config đã có” và “reload đã hoàn tất”

Với mount thư mục, pipeline không nên chạy:

1. Apply ConfigMap;
2. Ngay lập tức gửi reload tới mọi Pod;
3. Cho rằng kubelet đã cập nhật xong file trên mọi node.

Cách này có thể khiến vài Pod reload **file cũ** trong khi node khác đã thấy file mới. Nếu yêu cầu đồng bộ chặt, hãy dùng **ConfigMap versioned + rollout Pod template** hoặc cơ chế xác nhận rõ phiên bản cấu hình đang được mỗi ứng dụng phục vụ, thay vì phụ thuộc một khoảng sleep cố định.

## 6. Lab: so sánh mount thư mục và mount `subPath`

Bài thực hành sử dụng hai Deployment, cùng đọc một ConfigMap:

- `cm-directory-reader` đọc file qua **volume mount cả thư mục** `/etc/demo/app.conf`.
- `cm-subpath-reader` đọc cùng key qua **subPath mount một file** `/tmp/app.conf`.

Mỗi tiến trình trong hai container **chủ động mở file bằng `cat` sau mỗi 15 giây**. Thiết kế này cố tình loại bỏ yếu tố app chỉ đọc cấu hình một lần, để người học thấy rõ **sự khác biệt ở lớp mount**. Sau bài lab sẽ phân biệt với ứng dụng thực có cache config.

### 6.1 Manifest đầy đủ

Lưu nội dung sau vào `config-lab.yaml`. Namespace `config-lab` phải tồn tại trước khi apply.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  namespace: config-lab
data:
  app.conf: |
    MODE=blue
    FEATURE_LIMIT=10
  MODE: blue
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cm-directory-reader
  namespace: config-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cm-directory-reader
  template:
    metadata:
      labels:
        app: cm-directory-reader
    spec:
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "--- directory reader $(date -u) ---"
                cat /etc/demo/app.conf
                sleep 15
              done
          volumeMounts:
            - name: settings
              mountPath: /etc/demo
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
      volumes:
        - name: settings
          configMap:
            name: demo-settings
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cm-subpath-reader
  namespace: config-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cm-subpath-reader
  template:
    metadata:
      labels:
        app: cm-subpath-reader
    spec:
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "--- subPath reader $(date -u) ---"
                cat /tmp/app.conf
                sleep 15
              done
          volumeMounts:
            - name: settings
              mountPath: /tmp/app.conf
              subPath: app.conf
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
      volumes:
        - name: settings
          configMap:
            name: demo-settings
```

**Tại sao dùng BusyBox?** Chỉ để quan sát nội dung file dễ dàng. Trong hệ thống thật, image/app phải có cơ chế nạp cấu hình riêng; đọc file bằng `cat` định kỳ **không chứng minh ứng dụng nghiệp vụ biết hot reload**. Image tag và cấu hình security ở đây là minh họa, có thể cần mirror hoặc yêu cầu policy khác trên lab.

### 6.2 Kiểm tra cluster và namespace

Các lệnh đọc:

```bash
kubectl config current-context
kubectl get namespace config-lab
kubectl get nodes
```

Nếu namespace chưa có và bạn được phép tạo trong **cluster lab**, mới chạy:

```bash
kubectl create namespace config-lab
```

Không chạy bài thực hành trực tiếp trên production. Nếu chỉ có namespace được cấp riêng, sửa chính xác `metadata.namespace` của cả ba object cho nhất quán.

### 6.3 Dry-run và triển khai (lệnh ghi trong lab)

```bash
kubectl apply --dry-run=client -f config-lab.yaml -o yaml
kubectl apply --dry-run=server -f config-lab.yaml
kubectl diff -f config-lab.yaml

# Sau khi xác nhận context và quyền trên lab:
kubectl apply -f config-lab.yaml

kubectl rollout status deployment/cm-directory-reader -n config-lab --timeout=120s
kubectl rollout status deployment/cm-subpath-reader -n config-lab --timeout=120s
kubectl get pods -n config-lab -o wide
kubectl get configmap demo-settings -n config-lab
```

`kubectl diff` có thể trả mã thoát `1` vì có thay đổi dự kiến. Server-side dry-run cần RBAC, admission và namespace phù hợp; thành công **không xác nhận** image kéo thành công hoặc file đã được mount.

### 6.4 Đọc trạng thái ban đầu

```bash
kubectl logs -n config-lab deployment/cm-directory-reader --tail=10
kubectl logs -n config-lab deployment/cm-subpath-reader --tail=10
```

Kỳ vọng cả hai đều in:

```text
MODE=blue
FEATURE_LIMIT=10
```

Nếu một Deployment không Ready, kiểm tra `kubectl describe pod`, events, image pull, securityContext, nguồn ConfigMap và đường mount trước khi kết luận về hành vi cập nhật.

### 6.5 Chỉ thay ConfigMap, giữ nguyên hai Deployment

Lưu **một tệp riêng** tên `configmap-updated.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  namespace: config-lab
data:
  app.conf: |
    MODE=green
    FEATURE_LIMIT=20
  MODE: green
```

Sau đó:

```bash
kubectl apply --dry-run=server -f configmap-updated.yaml
kubectl diff -f configmap-updated.yaml

# Ghi: chỉ thay đúng ConfigMap trong lab:
kubectl apply -f configmap-updated.yaml

# Xem nội dung object trên API:
kubectl get configmap demo-settings -n config-lab -o yaml
```

**Cực kỳ quan trọng:** không `kubectl apply -f config-lab.yaml` ngay sau bước này nếu tệp cũ vẫn ghi `MODE=blue`; apply manifest cũ có thể **ghi đè trở về blue**, gây nhiễu kết quả. Với GitOps, cần sửa nguồn cấu hình trong Git tương ứng, nếu không controller có thể trả ConfigMap về trạng thái cũ.

### 6.6 Quan sát hai mount trong Pod hiện hữu

Chờ kubelet đồng bộ (có thể mất một khoảng tùy cluster), rồi đọc lại log:

```bash
kubectl logs -n config-lab deployment/cm-directory-reader --since=5m
kubectl logs -n config-lab deployment/cm-subpath-reader --since=5m
```

**Kỳ vọng trên những Pod không bị tạo lại:**

| Deployment | Trước cập nhật | Sau khi kubelet đồng bộ ConfigMap |
|---|---|---|
| `cm-directory-reader` | `MODE=blue`, `FEATURE_LIMIT=10` | **Chuyển sang `MODE=green`, `FEATURE_LIMIT=20`** vì vòng lặp `cat` mở lại file. |
| `cm-subpath-reader` | `MODE=blue`, `FEATURE_LIMIT=10` | **Tiếp tục đọc blue/10** tại mount `subPath` hiện hữu. |

Không có nghĩa `cm-directory-reader` “đã reload ứng dụng” theo cách tự động: **vòng lặp được lập trình rõ để đọc lại**. Nếu ứng dụng chỉ đọc config khi startup, nó có thể vẫn sử dụng blue/10 dù file trên disk đã green/20.

Nếu muốn xác nhận trực tiếp file của Pod, chọn tên Pod thật từ `kubectl get pods`:

```bash
kubectl get pods -n config-lab -l app=cm-directory-reader
kubectl get pods -n config-lab -l app=cm-subpath-reader

# Thay <directory-pod> và <subpath-pod> bằng tên Pod thật:
kubectl exec -n config-lab <directory-pod> -c reader -- cat /etc/demo/app.conf
kubectl exec -n config-lab <subpath-pod> -c reader -- cat /tmp/app.conf
```

Trước khi suy ra lỗi từ khác biệt, xác nhận Pod **chưa bị thay thế** sau lúc cập nhật. Nếu một Pod mới được tạo do crash, rollout hoặc node failure, nó có thể nhận mount mới và làm thay đổi kết quả của bài thử.

### 6.7 Thay Pod để `subPath` nhận cấu hình mới

Khi muốn `cm-subpath-reader` nhận nội dung hiện tại, trong lab chạy:

```bash
# Lệnh ghi: tạo revision Pod template mới và thay Pod theo Deployment strategy.
kubectl rollout restart deployment/cm-subpath-reader -n config-lab

kubectl rollout status deployment/cm-subpath-reader -n config-lab --timeout=120s
kubectl logs -n config-lab deployment/cm-subpath-reader --tail=12
```

Kỳ vọng **Pod mới** của `cm-subpath-reader` đọc `MODE=green`, vì kubelet tạo mount mới dựa trên ConfigMap hiện tại. Thao tác này không phải hot reload: Pod cũ được thay, Pod mới phải được schedule, kéo image nếu cần và khởi động.

Với `replicas: 1`, quá trình thay thế có thể tạo khoảng gián đoạn tùy chiến lược rollout, readiness/capacity và ứng dụng. Với production, thiết kế số replica, startup/readiness probe, `maxSurge`, `maxUnavailable` và graceful shutdown phù hợp.

### 6.8 Dọn tài nguyên lab an toàn

Chỉ khi bạn sở hữu ba object và không còn người dùng khác phụ thuộc:

```bash
kubectl delete deployment cm-directory-reader cm-subpath-reader -n config-lab
kubectl delete configmap demo-settings -n config-lab
```

Các lệnh `delete` **thay đổi cluster**; không mặc định xóa namespace `config-lab` vì namespace có thể còn tài nguyên người khác. Xóa ConfigMap khi vẫn còn Pod tham chiếu có thể gây lỗi tạo Pod mới hoặc làm thay đổi hành vi những Pod cần file config.

## 7. Giải pháp phát hành cấu hình trong môi trường production

### 7.1 Phương án 1 — Cập nhật live với mount thư mục

Chọn khi ứng dụng hỗ trợ reread hoặc reload. Quy trình gợi ý:

1. Đặt file cấu hình vào ConfigMap, mount **cả thư mục** tới đường riêng như `/etc/myapp/dynamic`.
2. Thực hiện validation nội dung trước khi apply, có thể kiểm tra schema/cú pháp cấu hình bằng cơ chế riêng của ứng dụng.
3. Apply ConfigMap qua hệ thống quản lý đã duyệt.
4. Đợi các Pod xác nhận đã nhìn thấy **version/hash** mới của config, thay vì chờ một khoảng sleep đoán mò.
5. Gọi reload/trigger nếu ứng dụng cần, hoặc để cơ chế watch đã kiểm thử tự xử lý.
6. Kiểm tra metric, log, readiness và request thực, rollback config đúng cách nếu phát hiện lỗi.

Cần biết ứng dụng có parse nhiều file cùng lúc hay không, có yêu cầu cập nhật **nguyên tử ở tầng nghiệp vụ** hay không và có giữ cache/file descriptor cũ hay không.

### 7.2 Phương án 2 — ConfigMap có phiên bản và rollout rõ ràng

Ví dụ tạo một ConfigMap bất biến (minh họa):

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-v2
  namespace: config-lab
immutable: true
data:
  app.conf: |
    MODE=green
    FEATURE_LIMIT=20
```

Trong `Deployment.spec.template.spec.volumes`, đổi:

```yaml
volumes:
  - name: settings
    configMap:
      name: app-settings-v2
```

Tham chiếu nằm trong **Pod template**, vì vậy Deployment thấy template đổi và thực hiện rollout mới. Pod mới được tạo với snapshot cấu hình từ ConfigMap `app-settings-v2`. Để rollback, cần giữ ConfigMap `app-settings-v1` và khôi phục **tham chiếu trong Pod template**, không chỉ gọi undo mà đã xóa mất ConfigMap cũ.

Ưu điểm:

- Mỗi revision ứng dụng tham chiếu tên cấu hình rõ ràng.
- Dễ audit image + config hash, đo được Pod đang dùng bản nào.
- Không phụ thuộc việc ứng dụng có hot reload hoặc mount dùng `subPath`.
- Có thể rollback đồng bộ về tổ hợp image/config cũ **nếu cả hai artifact vẫn tồn tại**.

Đánh đổi: cần quản lý vòng đời các ConfigMap cũ, quota/số lượng tài nguyên và cơ chế không xóa cấu hình vẫn được revision active hoặc rollback window sử dụng.

### 7.3 Phương án 3 — Hash/checksum annotation trong Pod template

Một số Helm chart/GitOps pipeline tính checksum nội dung cấu hình rồi ghi vào annotation của **Pod template**:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-of-rendered-config-content"
```

Đây là **giá trị minh họa**, không phải một checksum hợp lệ; automation phải tính từ đúng nội dung manifest đã render. Khi ConfigMap đổi, checksum đổi → Pod template đổi → Deployment rollout. Điều quan trọng là annotation phải ở **`spec.template.metadata.annotations`**, không chỉ trên `Deployment.metadata.annotations`.

Phương pháp này giúp cập nhật Pod ngay cả khi tên ConfigMap không đổi và app chỉ đọc cấu hình lúc start. Nhưng rollback về template cũ **không tự phục hồi nội dung ConfigMap** nếu object cùng tên đã bị sửa; do đó checksum annotation **không tương đương** versioned/immutable ConfigMap cho mục tiêu tái lập/rollback.

### 7.4 Nên chọn giải pháp nào?

| Yêu cầu | Cách làm thường phù hợp | Lưu ý |
|---|---|---|
| Ứng dụng hỗ trợ reload an toàn, muốn ít restart | Mount **thư mục**, theo dõi đổi file và reload có xác nhận. | Không dùng `subPath`; xử lý atomic writer, độ trễ và lỗi parse. |
| Ứng dụng chỉ đọc lúc startup | Rollout Pod có kiểm soát khi config đổi. | Readiness, capacity, số replica, ảnh hưởng đến request đang xử lý. |
| Chỉ muốn thay một file trong thư mục mặc định của image | `subPath` + **chấp nhận cần thay Pod**, hoặc mount ConfigMap thư mục khác và trỏ app tới đó. | Không quảng bá `subPath` như hot reload. |
| Cần rollback tái lập theo image + config | ConfigMap **có phiên bản/immutable** và tham chiếu trong Pod template. | Lưu retention bản cũ và kiểm tra dependency ngoài Pod. |
| Nhiều chart/repo có cơ chế tự rollout | Checksum annotation hoặc controller reloader được quản trị. | Tránh loop update và xung đột GitOps. |
| Cấu hình nhạy cảm/credential | **Secret** và phương án quản lý bí mật phù hợp, không dùng ConfigMap. | Secret volume qua `subPath` cũng có hạn chế cập nhật tương tự. |

## 8. Xử lý sự cố: ConfigMap đã cập nhật nhưng ứng dụng vẫn thấy bản cũ

Đi theo đường **API object → PodSpec → filesystem → process → traffic**. Không xóa hoặc restart nhiều workload khi chưa biết lỗi ở bước nào.

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `kubectl get cm -o yaml` vẫn hiện giá trị cũ | Apply nhầm namespace/context, GitOps ghi đè, tệp manifest cũ. | Context, namespace, `metadata.resourceVersion`, source Git/release. |
| API có `green` nhưng file trong Pod vẫn `blue` | Dùng `subPath`, kubelet chưa sync, key/path khác, Pod chưa thay, immutable/overlay đặc biệt. | Pod `volumeMounts` và `volumes`, thời gian update, đúng Pod/container và đường file. |
| File mount thư mục chuyển `green`, app vẫn dùng `blue` | App cache lúc startup, giữ file descriptor cũ hoặc watcher không hoạt động. | Log reload, app config version, test behavior, file watcher, lệnh reload được hỗ trợ. |
| Pod dùng env vẫn `blue` | Env inject lúc start, không live update. | `env`/`envFrom` trong PodSpec, thời điểm tạo Pod; rollout nếu cần. |
| Sau `rollout restart` Pod vẫn `blue` | Rollout chưa tạo Pod mới, Pod không Ready, config đã bị GitOps revert, mount sai nguồn, ứng dụng có cache ngoài. | ReplicaSet/Pod age, rollout status, content CM, đường mount và log ứng dụng. |
| Pod mới không start sau xóa/đổi key | Key bắt buộc thiếu hoặc ConfigMap tham chiếu không tồn tại. | `kubectl describe pod`, mount errors trong events, `items` và `configMapKeyRef`. |
| Đổi CM nhưng Deployment không có revision mới | Thay đổi đối tượng ConfigMap **không làm thay Pod template**. | `kubectl rollout history`, `Deployment.spec.template`, automation reloader. |
| File có nội dung mới nhưng watcher không báo | Atomic writer thay symlink/inode; watcher chỉ theo dõi inode cũ. | Kiểm tra loại watcher, watch thư mục/liên kết và logic reopen. |
| ConfigMap `immutable: true` không cho sửa `data` | Dữ liệu bất biến theo API. | Tạo ConfigMap version mới, đổi Pod template ref; không cố xóa/tạo cùng tên khi Pod đang dùng. |
| Một số Pod thấy green, Pod khác thấy blue | Kubelet trên các node đồng bộ bất đồng bộ, app reload khác thời điểm, Pod mới/cũ trộn. | So timestamp update, hash/version file và image/Pod revision theo từng Pod. |

### 8.1 Các lệnh quan sát hữu ích

```bash
kubectl config current-context
kubectl get configmap demo-settings -n config-lab -o yaml
kubectl get deployment cm-directory-reader -n config-lab -o yaml
kubectl get deployment cm-subpath-reader -n config-lab -o yaml
kubectl get pods -n config-lab -o wide
kubectl get events -n config-lab --sort-by=.metadata.creationTimestamp
kubectl rollout history deployment/cm-subpath-reader -n config-lab
```

Chọn đúng tên Pod/container rồi xem mount được khai báo và nội dung runtime. Đừng suy luận chỉ từ `kubectl get configmap`: nó phản ánh dữ liệu trên API **tại thời điểm đọc**, không xác nhận app đã nạp.

### 8.2 Khi nào dùng `kubectl rollout restart`?

Nên dùng khi:

- Tác vụ là **khởi tạo lại Pod từ cấu hình hiện tại**.
- Đã xác nhận đúng namespace/context và biết controller sở hữu workload.
- Ứng dụng không hot reload hoặc `subPath`/env đang giữ cấu hình cũ.
- Có đủ capacity/replica và readiness/graceful shutdown phù hợp.

Không nên lạm dụng khi:

- Bạn chưa xác nhận ConfigMap hiện tại có **đúng nội dung**.
- Nguyên nhân thực là API/Service/DB/outage bên ngoài.
- ConfigMap chứa cấu hình lỗi; restart sẽ khiến **tất cả Pod mới nhận lỗi**, có thể làm nặng sự cố.
- Hệ thống do GitOps/Helm quản lý nhưng nguồn khai báo chưa được cập nhật.
- Bạn chỉ muốn “reload” một app cần giữ session/kết nối lâu sống trong khi hot reload chính thức đã được hỗ trợ.

### 8.3 Đừng nhầm với Secret, PV hay file được ứng dụng tự ghi

ConfigMap là dữ liệu cấu hình thông qua Kubernetes API. Nó **không** là filesystem dùng để ứng dụng ghi dữ liệu bền vững. Volume ConfigMap thường được mount read-only; ứng dụng không nên ghi đè trực tiếp lên file đó để lưu state. Nếu cần file runtime ghi được, dùng volume thích hợp như `emptyDir` hoặc PVC, và thiết kế cơ chế copy/reload theo yêu cầu.

Secret có cách mount/env gần giống ConfigMap nhưng có chính sách bảo mật/khả năng mã hóa tùy cluster; **Secret cũng không tự trở thành hot-reload nếu dùng `subPath`**. Không đưa mật khẩu, token, key riêng vào ConfigMap; quản lý Secret, RBAC, audit và quyền file đúng yêu cầu.

## 9. Tình huống thực tế và lựa chọn kỹ thuật

### Tình huống A — Nginx cần cấu hình mới trong lúc chạy

Một proxy Nginx đọc file cấu hình lúc startup, file được mount qua **thư mục ConfigMap**. Kubelet đã cập nhật file nhưng Nginx vẫn phục vụ theo routing cũ.

**Cách xử lý:** kiểm tra nội dung file có mới, validate cú pháp Nginx, dùng cơ chế reload Nginx **được hỗ trợ và được phê duyệt** hoặc rollout Pod. Kubernetes **không tự gọi `nginx -s reload`** sau thay đổi ConfigMap. Không chỉ thay `containerPort` hoặc sửa Service nếu lỗi do process chưa reload.

### Tình huống B — Gắn một file bằng `subPath`

Một ứng dụng cần giữ nhiều file mặc định trong `/etc/app` nên mount `app.conf` qua `subPath`. ConfigMap đổi từ `blue` sang `green` nhưng ngay cả lệnh reload ứng dụng cũng vẫn đọc `blue`.

**Giải thích:** reload tiến trình vẫn đọc **bind mount cũ**. Muốn thay mà không đổi thiết kế, cần **tạo Pod mới**. Nếu muốn hot reload, thiết kế lại mount thư mục riêng thay cho subPath, đồng thời bảo đảm ứng dụng đọc lại file thực sự.

### Tình huống C — Chạy `rollout undo` nhưng config không quay về

Deployment đổi image và ConfigMap cùng tên cũng được sửa. Khi `kubectl rollout undo deployment/...`, Pod template trở lại nhưng các Pod mới vẫn mount **ConfigMap đã sửa**.

**Giải thích:** Deployment revision **không lưu phiên bản nội dung ConfigMap riêng**. Với yêu cầu rollback có thể tái lập, dùng ConfigMap có phiên bản và thay tham chiếu trong Pod template, hoặc quản lý rollback của ConfigMap bằng nguồn cấu hình riêng.

### Tình huống D — Nhiều Pod có config không đồng nhất

Ứng dụng có năm Pod trên nhiều node; một số đã thấy config mới, một số chưa. Ngay sau apply, hệ thống được yêu cầu chứng minh mọi replica đã áp dụng chính sách mới.

**Lựa chọn:** không cam kết đồng nhất tức thời bằng ConfigMap projected volume thông thường. Dùng cơ chế công bố phiên bản cấu hình, kiểm tra từng Pod đã reload và chỉ chuyển lưu lượng khi tất cả đạt yêu cầu; hoặc versioned ConfigMap + rollout có kiểm thử, cân nhắc dịch vụ cấu hình động chuyên dụng nếu cần đồng bộ mạnh hơn.

### Tình huống E — Cấu hình dùng `envFrom`

Một service đọc `FEATURE_MODE` từ biến môi trường ngay khi khởi động. ConfigMap thay đổi nhưng tiến trình không nhận giá trị mới.

**Giải thích:** môi trường tiến trình được tạo lúc container start. Cần Pod mới hoặc thiết kế lại thành nguồn cấu hình có thể reload; cập nhật ConfigMap không tự thay môi trường tiến trình.

## 10. Bài tập thực hành và câu hỏi ôn tập

**Bối cảnh:** một nhóm triển khai hai workload trên cùng cluster lab. Yêu cầu phải thay `MODE=blue` thành `MODE=green` mà không đưa dữ liệu bí mật vào ConfigMap.

1. Tạo `config-lab` trên cluster lab nếu được phép, triển khai `config-lab.yaml`, đọc log của cả `cm-directory-reader` và `cm-subpath-reader`.
2. Áp dụng riêng `configmap-updated.yaml`. Dự đoán đường file nào sẽ đổi sau khi kubelet đồng bộ, đường nào vẫn giữ giá trị cũ.
3. So sánh “process đọc file mỗi 15 giây” trong ví dụ với “process chỉ nạp config lúc startup”. Vì sao kết quả sử dụng cấu hình có thể khác dù mount thư mục đã cập nhật?
4. Rollout restart **chỉ** Deployment `cm-subpath-reader`. Xác minh Pod được thay thế và file ở mount subPath của Pod mới có thể chứa bản `green`.
5. Mô tả thay đổi cần làm nếu muốn phiên bản cấu hình có thể rollback rõ ràng và không phụ thuộc vào thay đổi cùng tên của ConfigMap.
6. Nếu chính sách rollout không cho phép Pod restart, bạn sẽ thiết kế lại đường mount và API reload của ứng dụng như thế nào?
7. Nếu ConfigMap cập nhật lúc 10:00 nhưng tới 10:00:05 một Pod vẫn đọc file cũ, điều này có chứng minh kubelet lỗi không? Cần kiểm tra những mốc nào?
8. Giải thích tại sao file watcher chỉ theo dõi inode cũ có thể không nhận thay đổi của projected volume.
9. Vì sao `ConfigMap.immutable: true` không nên được chỉnh trực tiếp thành dữ liệu mới bằng mọi giá?
10. Phân biệt nhu cầu cập nhật nội dung một `Secret` với cấu hình không nhạy cảm trong ConfigMap.

**Gợi ý đáp án:** (1–2) Directory mount cập nhật bất đồng bộ; subPath mount hiện hữu giữ bản cũ. (3) Kubelet đổi file không tự đổi cấu hình đã parse trong RAM. (4) Pod mới thiết lập mount mới từ dữ liệu hiện tại. (5) ConfigMap versioned/immutable + tham chiếu trong Pod template và retention bản cũ. (6) Mount thư mục riêng, app hỗ trợ reread/reload/watch và báo phiên bản hiệu lực. (7) Không, kubelet có độ trễ sync/cache; so API update, file update và app-effective time. (8) Atomic writer thay symlink/inode, watcher file cũ không nhất thiết thấy sự kiện mong muốn. (9) Cờ bất biến ngăn sửa dữ liệu, nên dùng object mới và rollout. (10) Secret cần quyền và xử lý dữ liệu nhạy cảm; cả Secret/ConfigMap dùng subPath đều không live update.

## Tài liệu tham khảo chính thức

- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — cách dùng ConfigMap, cập nhật ConfigMap và giới hạn `subPath`.
- [Kubernetes: Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — mount ConfigMap, `subPath`, env và cập nhật cấu hình.
- [Kubernetes: Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — ngữ nghĩa projected volume, `subPath` và giới hạn khi cập nhật.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — quản lý dữ liệu nhạy cảm và cách dùng Secret volume.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout/restart và Pod template revision.
- [Kubernetes: Kubelet Configuration](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/) — các tham số đồng bộ và chiến lược phát hiện thay đổi ConfigMap/Secret.

## Kết luận

Khi cập nhật ConfigMap, hãy phân biệt **API object đã đổi**, **file trong container đã đổi** và **ứng dụng đã tải lại cấu hình**. Với ConfigMap mount **cả thư mục**, kubelet có thể cập nhật file **sau độ trễ** nhưng ứng dụng vẫn cần đọc lại hoặc reload. Với **`subPath`**, bind mount hiện hữu **không nhận cập nhật live**, vì vậy một lần reload tiến trình chưa đủ; thường phải **tạo Pod mới**. Biến môi trường cũng chỉ nhận giá trị tại thời điểm tạo container. Để vận hành an toàn, hãy chọn chiến lược hot reload, rollout restart hoặc ConfigMap versioned/immutable theo khả năng ứng dụng; kiểm chứng từng bước bằng trạng thái file, phiên bản cấu hình hiệu lực, readiness và traffic thật thay vì chỉ dựa vào kết quả `kubectl apply`.
