# ConfigMap

ConfigMap là tài nguyên Kubernetes dùng để lưu cấu hình không bí mật dưới dạng key-value hoặc file, rồi cung cấp cấu hình đó cho container. Ứng dụng có thể nhận giá trị ConfigMap qua environment variable, tham số command/argument, volume mount hoặc projected volume. Cách này tách cấu hình khỏi container image, giúp cùng một image được triển khai ở nhiều môi trường với giá trị cấu hình khác nhau.

Trong quản lý attack surface của container và Kubernetes, ConfigMap là một phần của đường cấu hình từ control plane đến workload. Một giá trị bị sửa có thể thay đổi endpoint, feature flag, proxy, logging, TLS behavior, đường dẫn file hoặc hành vi khởi động của ứng dụng. ConfigMap không phải kho bí mật: người có quyền đọc object, tạo workload có thể mount object hoặc truy cập node/backup liên quan có thể tiếp cận dữ liệu cấu hình. Vì vậy, cần phân biệt rõ dữ liệu cấu hình công khai với credential, giới hạn quyền đọc và sửa, kiểm soát nguồn triển khai, theo dõi thay đổi và xác minh cách ứng dụng tiêu thụ giá trị.

Mục tiêu là kiểm kê ConfigMap theo namespace và workload, phân loại nội dung, xác định consumer và cách mount, áp dụng RBAC least privilege, quản lý vòng đời và update semantics, bảo vệ GitOps/CI/CD, ngăn config injection, và phát hiện thay đổi ngoài quy trình. Inventory cần liên kết ConfigMap với owner, namespace, application, keys, data classification, Pod/Deployment consumer, service account, source repository, policy và bằng chứng xác minh.

## 1. ConfigMap là gì?

ConfigMap là Kubernetes API object thuộc namespace, được thiết kế để lưu dữ liệu cấu hình không nhạy cảm. Nó cho phép container đọc giá trị cấu hình mà không cần đóng cứng chúng vào image.

Ví dụ cấu hình ứng dụng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config
  namespace: production
data:
  APP_MODE: "production"
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "false"
  config.yaml: |
    server:
      port: 8080
    database:
      host: orders-db.internal
      port: 5432
```

ConfigMap có thể lưu:

- Giá trị cấu hình đơn giản như log level, port, feature flag và tên môi trường.
- File cấu hình như YAML, JSON, INI hoặc cấu hình web server.
- Endpoint hoặc hostname của dịch vụ không chứa credential.
- Tham số ứng dụng không bí mật và dữ liệu mặc định.
- Nội dung binary phù hợp với trường binaryData, nếu thực sự cần lưu dưới dạng ConfigMap.

Không dùng ConfigMap để lưu password, access token, private key, database connection string có credential, signing key hoặc dữ liệu bí mật khác. Dùng Kubernetes Secret hoặc secret manager phù hợp, đồng thời cấu hình encryption at rest và quyền truy cập cho Secret theo yêu cầu.

## 2. ConfigMap nằm ở đâu trong Kubernetes attack surface?

ConfigMap đi qua nhiều thành phần của control plane và data plane:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Kubernetes API server | Nhận, xác thực và phân quyền thao tác ConfigMap | RBAC quá rộng, API access trái phép |
| etcd | Lưu trạng thái cluster | Backup hoặc quyền truy cập etcd làm lộ cấu hình |
| Git repository | Nguồn khai báo cấu hình | Thay đổi trái phép, lộ dữ liệu, supply-chain compromise |
| CI/CD hoặc GitOps controller | Render và apply manifest | Pipeline identity quá quyền, drift hoặc deploy sai |
| Admission controller | Kiểm tra object trước khi lưu | Policy thiếu hoặc bị bypass |
| kubelet | Lấy ConfigMap và cung cấp cho Pod | Node compromise, cache và quyền node |
| Pod/Container | Đọc env, argument hoặc file mount | Config exposure, config poisoning, hành vi ứng dụng thay đổi |
| Service account | Danh tính workload khi gọi Kubernetes API | Quyền đọc/list/watch ConfigMap không cần thiết |
| Operator/controller | Tạo hoặc cập nhật ConfigMap tự động | Controller compromise hoặc reconcile ngoài ý muốn |
| Audit/logging | Ghi nhận thay đổi và truy cập | Không có bằng chứng hoặc log chứa dữ liệu nhạy cảm |

Một thay đổi nhỏ trong ConfigMap có thể tác động nhiều Pod nếu object được dùng chung. Cần xác định mọi consumer, kể cả Job, CronJob, StatefulSet, DaemonSet, init container, sidecar và operator.

## 3. Cấu trúc dữ liệu: data, binaryData và giới hạn

ConfigMap có hai trường dữ liệu chính:

- data: map các key và value dạng chuỗi UTF-8.
- binaryData: map key và nội dung binary được biểu diễn dạng base64 trong API serialization.

Key phải tuân theo quy tắc tên của Kubernetes và một key không được xuất hiện đồng thời trong cả data lẫn binaryData. Tổng kích thước dữ liệu của một ConfigMap bị giới hạn khoảng 1 MiB. Với cấu hình lớn, hãy chia theo domain hoặc dùng cơ chế phân phối cấu hình phù hợp thay vì tạo object quá lớn.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-renderer-config
  namespace: reporting
data:
  FORMAT: "pdf"
  LOG_LEVEL: "warn"
binaryData:
  public-profile.bin: "AAECAwQ="
```

Base64 trong binaryData là cách biểu diễn dữ liệu binary, không phải mã hóa bảo mật. Người có quyền đọc object vẫn có thể giải mã nội dung. Không dùng base64 để che giấu secret.

## 4. ConfigMap và Secret khác nhau thế nào?

| Tiêu chí | ConfigMap | Secret |
|---|---|---|
| Mục đích | Cấu hình không bí mật | Credential và dữ liệu nhạy cảm |
| Nội dung API | Chuỗi hoặc binary | Giá trị nhạy cảm, thường được biểu diễn base64 |
| Mặc định về tính bí mật | Không có cơ chế bảo mật nội dung riêng | Cũng cần cấu hình quyền và encryption at rest; base64 không phải encryption |
| RBAC | Cần giới hạn get/list/watch/create/update/patch/delete | Cần giới hạn chặt hơn do chứa dữ liệu nhạy cảm |
| Sử dụng trong Pod | env, args, volume, projected volume | env, volume, projected volume |
| Quản lý ngoài cluster | GitOps/config repository thường phù hợp với dữ liệu không bí mật | Nên dùng secret manager hoặc cơ chế mã hóa/sealed workflow phù hợp |

Không chuyển secret sang ConfigMap chỉ để thuận tiện cho template hoặc GitOps. Nếu một file cấu hình chứa cả giá trị thường và credential, hãy tách thành phần không bí mật vào ConfigMap và secret vào Secret/secret manager; ứng dụng ghép chúng ở runtime bằng cơ chế được kiểm soát.

## 5. Cách Pod tiêu thụ ConfigMap

Pod có thể sử dụng ConfigMap theo một số cách. Mỗi cách có hành vi cập nhật và bề mặt lộ dữ liệu khác nhau.

| Cách sử dụng | Cách hoạt động | Điểm cần lưu ý |
|---|---|---|
| env với configMapKeyRef | Đưa một key vào environment variable | Giá trị cố định khi container khởi động |
| envFrom | Đưa nhiều key thành environment variable | Có thể đưa nhiều cấu hình hơn mức ứng dụng cần |
| command/args | Dùng giá trị làm tham số tiến trình | Không diễn giải dữ liệu thành shell/code |
| Volume mount | Cung cấp key dưới dạng file | Volume cập nhật dần khi object thay đổi |
| Projected volume | Kết hợp ConfigMap với các nguồn volume khác | Cần xác định toàn bộ nguồn dữ liệu và quyền |
| Init container/sidecar | Đọc hoặc biến đổi cấu hình trước/sát ứng dụng | Có thể tạo thêm bản sao và đường truy cập |

Ví dụ đưa một key vào environment variable:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  containers:
    - name: api
      image: registry.example.test/orders-api:v2
      env:
        - name: LOG_LEVEL
          valueFrom:
            configMapKeyRef:
              name: orders-api-config
              key: LOG_LEVEL
```

Ví dụ mount file cấu hình:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-renderer
  namespace: reporting
spec:
  containers:
    - name: renderer
      image: registry.example.test/report-renderer:v4
      volumeMounts:
        - name: app-config
          mountPath: /etc/report-renderer
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: report-renderer-config
        items:
          - key: LOG_LEVEL
            path: log-level
          - key: renderer.yaml
            path: renderer.yaml
```

Chỉ mount những key ứng dụng cần. Không mount toàn bộ ConfigMap vào mọi container nếu chỉ một container cần một file.

## 6. ConfigMap là dữ liệu cấu hình, không phải code tin cậy

Giá trị ConfigMap thường ảnh hưởng đến hành vi ứng dụng. Một số ứng dụng đọc cấu hình rồi sử dụng làm command-line argument, shell variable, template, policy, URL hoặc đoạn cấu hình cho proxy/web server. Nếu dữ liệu bị sửa bởi principal không phù hợp, tác động có thể vượt quá việc đổi một giá trị hiển thị.

Ví dụ cấu hình có thể điều khiển:

- Endpoint của API hoặc database.
- Proxy, DNS resolver hoặc upstream service.
- Feature flag và đường xử lý nghiệp vụ.
- CORS origin, redirect URL hoặc callback host.
- Logging destination và mức log.
- TLS mode, CA bundle hoặc hostname validation.
- Plugin, module, script path hoặc file được load.
- Command/argument mà entrypoint sử dụng.

Phân loại từng key theo tác động. Một key LOG_LEVEL có thể ít rủi ro; một key UPSTREAM_URL, AUTH_MODE, PLUGIN_PATH hoặc STARTUP_COMMAND có thể thay đổi đường dữ liệu, ranh giới tin cậy hoặc hành vi thực thi.

Không giả định cấu hình trong cluster là đáng tin chỉ vì nó không đến trực tiếp từ HTTP request. Nguồn cấu hình có thể bị tác động bởi Git account, CI/CD token, controller, operator, cluster admin hoặc người có quyền sửa object.

## 7. Config injection và config poisoning

Config injection xảy ra khi dữ liệu cấu hình được diễn giải trong một context có cú pháp hoặc quyền đặc biệt. Config poisoning là việc thay đổi cấu hình nhằm khiến ứng dụng hoạt động sai, gửi dữ liệu đến đích không mong muốn hoặc bỏ qua kiểm soát.

Ví dụ rủi ro:

- Đổi upstream URL để chuyển traffic sang endpoint do attacker kiểm soát.
- Sửa CORS allowlist hoặc redirect host để mở rộng origin tin cậy.
- Tắt TLS verification hoặc đổi CA reference.
- Bật debug mode và làm lộ stack trace hoặc dữ liệu nhạy cảm.
- Đổi log destination hoặc telemetry endpoint để chuyển dữ liệu ra ngoài.
- Chỉnh file cấu hình proxy để mở route nội bộ.
- Đưa chuỗi cấu hình vào shell script dùng eval hoặc command substitution không an toàn.
- Thay plugin/module path để ứng dụng nạp thành phần ngoài dự kiến.

Biện pháp:

- Chỉ cho phép người và controller có owner sửa ConfigMap.
- Review thay đổi theo rủi ro của từng key, không chỉ theo diff tổng quát.
- Validate schema, kiểu dữ liệu, enum, URL scheme/host và range.
- Không thực thi hoặc evaluate nội dung ConfigMap như code.
- Dùng API/argument binding an toàn thay vì nối chuỗi vào shell command.
- Giới hạn endpoint theo allowlist và xác minh TLS.
- Tách cấu hình vận hành nhạy cảm khỏi cấu hình ứng dụng thông thường.
- Theo dõi thay đổi bất thường và có quy trình rollback.

## 8. RBAC: quyền đọc và sửa ConfigMap

ConfigMap được bảo vệ bởi Kubernetes RBAC. Các quyền cần xem xét gồm get, list, watch, create, update, patch và delete.

Rủi ro của từng quyền:

- get: đọc một ConfigMap cụ thể.
- list: liệt kê object và có thể nhận nội dung nhiều ConfigMap trong phạm vi được cấp.
- watch: nhận cập nhật object liên tục; có thể quan sát thay đổi cấu hình.
- create: tạo object mới có thể được workload khác tham chiếu nếu tên/namespace phù hợp.
- update/patch: thay đổi hành vi workload đang dùng object.
- delete: làm workload không thể khởi tạo hoặc reload cấu hình, gây outage.

Nguyên tắc least privilege:

- Chỉ cấp quyền đọc cho service account thực sự cần gọi Kubernetes API.
- Không cấp list hoặc watch toàn namespace nếu ứng dụng chỉ cần một object cụ thể.
- Tách quyền đọc ConfigMap khỏi quyền tạo/sửa/xóa.
- Giới hạn Role/RoleBinding trong namespace cần thiết.
- Dùng tên resource cụ thể trong resourceNames khi phù hợp; lưu ý giới hạn của resourceNames với các thao tác collection như list/watch tùy cách request được gửi.
- Không cấp quyền quản lý ConfigMap cho mọi developer hoặc mọi workload.
- Review ClusterRoleBinding và RoleBinding định kỳ.
- Xóa binding và service account không còn owner.

Ví dụ Role chỉ cho phép đọc một ConfigMap cụ thể:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-api-config"]
    verbs: ["get"]
```

Ví dụ này chỉ minh họa quyền đọc qua API. Pod dùng ConfigMap bằng env hoặc volume không nhất thiết cần service account có quyền get ConfigMap; kubelet lấy object để cung cấp cho Pod. Không cấp quyền API cho workload chỉ vì Pod đang tham chiếu ConfigMap.

## 9. Pod creation là đường truy cập ConfigMap gián tiếp

Chỉ kiểm tra ai có quyền get configmaps là chưa đủ. Một principal có thể không đọc ConfigMap trực tiếp nhưng có quyền tạo Pod, Deployment, Job hoặc workload tùy ý trong namespace. Nếu principal đó có thể chỉ định image/command và tham chiếu ConfigMap, workload do họ tạo có thể đọc giá trị qua environment variable hoặc volume rồi gửi dữ liệu ra ngoài.

Đây là đường truy cập gián tiếp cần đưa vào threat model:

1. Principal có quyền tạo workload trong namespace.
2. Principal tạo Pod tham chiếu ConfigMap mà workload được phép dùng.
3. Container đọc cấu hình qua env hoặc file mount.
4. Nếu workload được kiểm soát tùy ý và có network egress, dữ liệu có thể được đưa ra ngoài.

Kiểm soát:

- Hạn chế quyền tạo Pod/Deployment/Job trong namespace chứa cấu hình nhạy cảm.
- Admission policy giới hạn image registry, command, hostPath, privileged mode và egress theo baseline.
- Tách namespace theo trust boundary và ứng dụng; tránh đặt ConfigMap có phạm vi rộng trong namespace dùng chung.
- Kiểm soát pods/exec, ephemeral containers và debug access.
- Giới hạn egress của workload và kiểm soát service account.
- Không lưu dữ liệu nhạy cảm trong ConfigMap ngay cả khi namespace được coi là private.

Namespace là ranh giới tổ chức và RBAC, không phải ranh giới cô lập tuyệt đối. Quyền tạo workload, quyền node và quyền cluster-admin có thể mở đường tiếp cận dữ liệu trong namespace.

## 10. Namespace và phạm vi tham chiếu

ConfigMap là namespaced resource. Pod tham chiếu ConfigMap trong cùng namespace của Pod; không thể tham chiếu trực tiếp ConfigMap ở namespace khác bằng cách ghi tên namespace trong Pod spec.

Điều này giúp phân tách cấu hình theo ứng dụng và môi trường, nhưng không thay thế RBAC hay network isolation.

Thực hành:

- Tạo ConfigMap trong namespace của workload tiêu thụ nó.
- Dùng namespace riêng cho production, staging và development khi cần ranh giới rõ.
- Không gom cấu hình của nhiều ứng dụng có mức tin cậy khác nhau vào một object dùng chung.
- Gán label/annotation để nhận diện owner, app, environment và source.
- Hạn chế cross-namespace controller hoặc automation có quyền đọc/sửa hàng loạt.
- Kiểm soát quyền tạo Pod và RoleBinding trong namespace.
- Dùng network policy để giới hạn kết nối workload; namespace đơn lẻ không chặn network traffic.

Nếu cần chia sẻ cùng một cấu hình cho nhiều namespace, hãy phân phối qua pipeline/controller có identity riêng, kiểm tra nội dung và ghi nhận từng bản sao. Không cấp một ClusterRole đọc mọi ConfigMap chỉ để tránh quản lý bản sao.

## 11. Environment variable và rủi ro lộ cấu hình

ConfigMap có thể đưa giá trị vào environment variable thông qua env hoặc envFrom. Đây là cách tiện lợi cho ứng dụng nhưng làm giá trị trở thành một phần environment của tiến trình container.

Các rủi ro:

- Environment có thể xuất hiện trong diagnostic output, crash dump hoặc công cụ debug.
- Ứng dụng có thể vô tình ghi toàn bộ environment vào log.
- Một số thư viện hiển thị cấu hình khi khởi động hoặc khi lỗi.
- Quyền exec hoặc debug vào container có thể cho phép đọc environment.
- envFrom có thể đưa nhiều key không cần thiết vào container.
- Key trùng hoặc tên không hợp lệ có thể gây hành vi khó dự đoán giữa ứng dụng và runtime.

Nguyên tắc:

- Chỉ map key cần thiết thay vì import toàn bộ ConfigMap khi có thể.
- Không đặt secret trong environment lấy từ ConfigMap.
- Không log toàn bộ environment hoặc dump cấu hình đầy đủ.
- Hạn chế pods/exec, debug endpoint và quyền đọc process metadata.
- Dùng prefix để tránh xung đột tên nếu phù hợp.
- Kiểm tra tên key và giá trị trước khi đưa vào environment.
- Tài liệu hóa precedence giữa env từ image, Pod spec và ConfigMap.

Environment variable được đọc khi container khởi động. Thay đổi ConfigMap không tự cập nhật environment của tiến trình đang chạy; cần tạo Pod mới hoặc rollout phù hợp.

## 12. Volume mount và file permission

Khi mount ConfigMap dưới dạng volume, Kubernetes cung cấp key thành file trong container. Volume ConfigMap được mount read-only; tuy vậy, process vẫn có thể đọc nội dung và ứng dụng có thể sao chép file sang nơi khác nếu có quyền.

Rà soát:

- Chỉ mount key cần thiết bằng items.
- Chọn mountPath không ghi đè thư mục chứa file quan trọng của image.
- Dùng defaultMode phù hợp và kiểm tra user/group của process có thể đọc file.
- Không mount toàn bộ ConfigMap vào mọi container trong Pod.
- Tránh mount cấu hình nhạy cảm vào sidecar không cần dữ liệu.
- Kiểm tra init container có copy file sang shared volume hay không.
- Không để ứng dụng ghi ngược vào nguồn ConfigMap; dùng volume writable riêng cho runtime state.
- Không dùng hostPath để chia sẻ file cấu hình giữa workload nếu không có yêu cầu rõ.

ConfigMap volume không phải vùng lưu bí mật. File có thể được đọc bởi process trong container và các principal có quyền debug hoặc node-level access phù hợp.

## 13. Projected volume, init container và sidecar

Projected volume có thể kết hợp ConfigMap với Secret, Downward API hoặc service account token. Đây là cách tiện lợi nhưng cần kiểm tra từng nguồn dữ liệu và container được mount.

Các câu hỏi:

- Volume có chứa cả ConfigMap và Secret không?
- Container nào được mount volume và có thật sự cần tất cả file không?
- Init container có copy hoặc biến đổi cấu hình vào emptyDir không?
- Sidecar có quyền đọc cấu hình chính của ứng dụng không?
- File output sau khi ghép có thể chứa secret nhưng được lưu trên volume chia sẻ không?
- Token service account có được mount vào container không cần gọi API không?

Không gộp dữ liệu bí mật và không bí mật thành một file duy nhất nếu điều đó buộc nhiều container phải đọc cả hai. Tách mount theo container và đường dẫn, chỉ cấp nguồn dữ liệu cần thiết.

## 14. Cập nhật ConfigMap và hành vi rollout

Khi ConfigMap thay đổi, cách workload nhận giá trị mới phụ thuộc phương thức tiêu thụ:

| Cách tiêu thụ | Hành vi khi ConfigMap thay đổi |
|---|---|
| Environment variable | Không tự cập nhật trong container đang chạy; cần tạo container/Pod mới |
| command/args | Giá trị được xác định khi Pod được tạo; cần rollout để áp dụng |
| ConfigMap volume | Kubelet cập nhật nội dung sau một khoảng trễ theo cơ chế đồng bộ/cache |
| Volume mount qua subPath | Không nhận bản cập nhật ConfigMap tự động |
| Ứng dụng đọc file một lần khi startup | File có thể được cập nhật nhưng ứng dụng vẫn dùng giá trị cũ |
| Ứng dụng theo dõi file và reload | Có thể áp dụng thay đổi sau khi volume được cập nhật và ứng dụng xử lý đúng |

Thay đổi ConfigMap không tự động làm Deployment rollout. Nếu ứng dụng dùng environment variable hoặc chỉ đọc file khi startup, cần kích hoạt rollout. Một mẫu phổ biến là thêm hash/checksum của nội dung ConfigMap vào Pod template annotation để thay đổi cấu hình tạo ReplicaSet mới.

Không giả định tất cả Pod đổi cấu hình cùng một thời điểm. Trong rollout, có thể tồn tại đồng thời Pod cũ và mới; cần bảo đảm hai phiên bản tương thích với backend và schema trong khoảng chuyển đổi.

## 15. Immutable ConfigMap và versioned configuration

ConfigMap hỗ trợ trường immutable: true. Khi đặt immutable, dữ liệu của object không thể bị thay đổi; muốn đổi nội dung cần tạo object mới và cập nhật workload tham chiếu. Cách này giảm nguy cơ sửa đổi ngoài ý muốn và giúp cấu hình có tính bất biến trong vòng đời triển khai.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v3
  namespace: production
immutable: true
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "false"
```

Thực hành:

- Dùng tên/version hoặc content hash để phân biệt các bản cấu hình.
- Đặt immutable khi mô hình triển khai cho phép.
- Cập nhật Pod template để tham chiếu ConfigMap version mới.
- Giữ bản cũ trong khoảng rollback được phê duyệt.
- Xóa bản cũ sau khi xác minh không còn workload tham chiếu.
- Không tạo object mới với tên cố định rồi xóa/tạo liên tục nếu có thể dùng versioned name.

Immutable không ngăn người có quyền xóa object, tạo object khác hoặc sửa Deployment để trỏ sang cấu hình khác. RBAC và admission policy vẫn cần thiết.

## 16. ConfigMap update race và consistency

Nếu nhiều Pod cùng dùng một ConfigMap có thể thay đổi, các Pod có thể quan sát giá trị mới ở thời điểm khác nhau. Ứng dụng có thể đọc file trong khi cấu hình đang được thay đổi hoặc reload nhiều key không đồng bộ theo logic nghiệp vụ.

Rủi ro:

- Một phần cấu hình mới được áp dụng trong khi phần còn lại vẫn cũ.
- Các Pod trong cùng Deployment xử lý request với config version khác nhau.
- Backend hoặc schema đã đổi nhưng một số Pod vẫn dùng cấu hình cũ.
- Controller cập nhật object nhiều lần trong thời gian ngắn.
- Ứng dụng reload không atomic hoặc giữ state cũ trong memory.

Kiểm soát:

- Ưu tiên ConfigMap immutable và versioned rollout cho thay đổi quan trọng.
- Nhóm các key cần tính nhất quán vào một file/config version.
- Ứng dụng validate toàn bộ config trước khi reload.
- Dùng reload atomic hoặc restart có kiểm soát.
- Ghi config version/hash trong log và metric, không ghi toàn bộ giá trị.
- Rollout có readiness check và khả năng rollback.
- Tránh thay đổi nhiều object liên quan theo cách không có transaction hoặc orchestration.

## 17. ConfigMap và command, shell, template

Một số image dùng entrypoint script để đọc biến môi trường hoặc file cấu hình rồi tạo command. Nếu script diễn giải giá trị như shell code, nội dung ConfigMap có thể trở thành nguồn injection.

Ví dụ thiết kế rủi ro:

```sh
# Không dùng dữ liệu cấu hình không tin cậy làm shell code.
eval "$APP_EXTRA_OPTIONS"
```

Ưu tiên truyền tham số qua array hoặc API phù hợp, xác minh giá trị theo allowlist và không gọi eval. Không ghép chuỗi cấu hình vào câu lệnh shell, SQL, template engine hoặc expression language mà không có parser/encoder phù hợp.

Với file cấu hình của Nginx, Envoy, application server hoặc agent, hãy kiểm tra khả năng cấu hình có thể tạo route, listener, upstream, plugin hay lệnh mở rộng. ConfigMap được quản lý như code: review diff, validate bằng parser chính thức, test trong staging và phê duyệt trước production.

## 18. ConfigMap và network/security policy

Một số key cấu hình có thể tác động trực tiếp đến network attack surface:

- Upstream host/port và service discovery.
- Proxy URL, egress destination hoặc webhook target.
- CORS allowed origins và redirect URI.
- TLS mode, certificate path, CA bundle và hostname validation.
- Bind address, listener port và debug interface.
- DNS resolver và proxy bypass list.
- Authentication mode hoặc feature flag liên quan đến access control.

Rà soát những key này như thay đổi network/security policy. Dùng allowlist hostname/IP theo nhu cầu, yêu cầu TLS verification, tránh cấu hình wildcard ngoài ý muốn, và kiểm tra thay đổi có làm workload gửi dữ liệu đến endpoint ngoài tổ chức không.

Không để ConfigMap tắt kiểm tra certificate, mở debug/admin endpoint hoặc giảm authentication mà không có exception được phê duyệt và thời hạn rõ ràng.

## 19. GitOps, Helm, Kustomize và nguồn cấu hình

ConfigMap thường được tạo từ manifest, Helm chart, Kustomize generator, GitOps controller hoặc pipeline CI/CD. Vì vậy, bảo vệ nguồn cấu hình và quá trình render quan trọng ngang với bảo vệ object trong cluster.

Rà soát:

- Repository có owner, branch protection, review và audit không?
- Ai có quyền merge hoặc tag release cấu hình production?
- Pipeline identity có thể sửa ConfigMap ở namespace nào?
- Helm values hoặc Kustomize overlay có chứa dữ liệu nhạy cảm không?
- Template có render nhầm secret vào ConfigMap hoặc log không?
- Có kiểm tra manifest sau render thay vì chỉ kiểm tra source template không?
- GitOps controller có quyền cluster-wide vượt nhu cầu không?
- Drift giữa Git và runtime có được phát hiện và xử lý không?
- Rollback có xác định được config version trước đó không?

Không commit secret vào Git chỉ vì repository private. Git history, artifact, pull request và build log có thể tồn tại lâu hoặc được nhiều người truy cập. Dùng secret manager và cơ chế tích hợp được kiểm soát cho dữ liệu bí mật.

## 20. Admission policy và validation

Admission controller có thể kiểm tra ConfigMap và workload trước khi được lưu vào API server. Đây là nơi phù hợp để thực thi baseline và ngăn một số cấu hình nguy hiểm từ đầu.

Policy có thể kiểm tra:

- Namespace và label owner/environment bắt buộc.
- Tên và prefix của ConfigMap theo convention.
- Không cho phép key có tên gợi ý chứa credential hoặc secret nếu policy tổ chức yêu cầu.
- Giới hạn kích thước và số lượng object.
- Ngăn workload tham chiếu ConfigMap không thuộc allowlist của namespace/team khi phù hợp.
- Không cho phép container chạy command/entrypoint tùy ý từ ConfigMap trong workload nhạy cảm.
- Yêu cầu image registry, securityContext và egress policy cho workload đọc cấu hình nhạy cảm.
- Kiểm soát immutable, version và annotation checksum.

Policy tên key chỉ là kiểm tra hỗ trợ; không thể xác định mọi secret bằng regex hoặc từ khóa. Cần secret scanning và data classification trong pipeline. Admission policy cũng cần được test để tránh chặn nhầm rollout hợp lệ hoặc tạo đường bypass qua controller khác.

## 21. Encryption at rest, etcd và backup

ConfigMap được lưu trong Kubernetes API storage, thường là etcd do control plane quản lý. Nội dung ConfigMap không có tính bí mật mặc định. Nếu cluster có encryption at rest cho các resource phù hợp, dữ liệu có thể được bảo vệ khi lưu trên storage; phạm vi và cách cấu hình phụ thuộc cluster/provider.

Rà soát:

- Encryption at rest của API data/etcd có được bật theo baseline không?
- Cấu hình encryption có bao phủ loại resource cần thiết không?
- KMS key và quyền decrypt có được giới hạn và audit không?
- Backup etcd/cluster state được lưu ở đâu, mã hóa và ai có quyền tải?
- Snapshot hoặc backup có được copy sang account/project/region khác không?
- Restore procedure có giữ policy và quyền phù hợp không?
- Quyền node/control plane có thể truy cập dữ liệu cấu hình nào?

Encryption at rest không thay thế RBAC. Người có quyền đọc ConfigMap qua API vẫn có thể nhận nội dung đã giải mã. Không lưu secret trong ConfigMap với giả định etcd encryption sẽ làm nó trở thành Secret.

## 22. Service account, kubelet và node-level access

Kubelet chịu trách nhiệm cung cấp ConfigMap cho Pod theo Pod specification. Node compromise hoặc quyền quản trị node có thể làm lộ dữ liệu được mount cho workload trên node đó.

Các điểm cần xem xét:

- Pod chạy trên node nào và có dữ liệu cấu hình nào được mount?
- Node admin, SSH access hoặc debug agent có thể đọc volume/runtime data không?
- Kubelet credentials và quyền API có được bảo vệ không?
- Workload có cần service account token để gọi Kubernetes API không?
- automountServiceAccountToken có thể tắt cho Pod không cần token không?
- Service account có RoleBinding đọc ConfigMap ngoài nhu cầu không?
- Ephemeral container hoặc pods/exec có thể đọc file cấu hình không?
- Node log, diagnostic bundle và crash dump có thể chứa config không?

Không cấp quyền API đọc ConfigMap cho ứng dụng chỉ để lấy cấu hình đã được mount. Nếu ứng dụng cần watch ConfigMap qua API để reload, hãy tạo service account và Role giới hạn vào đúng namespace/object, đồng thời xác minh cách client watch/list hoạt động với policy.

## 23. ConfigMap trong sidecar, operator và controller

Sidecar hoặc operator có thể đọc ConfigMap để điều khiển proxy, agent, service mesh, logging hoặc certificate reload. Một controller có quyền đọc nhiều namespace có thể trở thành điểm truy cập tập trung đến nhiều cấu hình.

Rà soát:

- Controller nào tạo/sửa ConfigMap và nguồn desired state là gì?
- Service account của controller có quyền list/watch toàn cluster không?
- Sidecar có thực sự cần mọi key trong object không?
- ConfigMap được đồng bộ giữa namespace hoặc cluster bằng cơ chế nào?
- Controller có xác thực nguồn và xử lý conflict không?
- Thay đổi từ operator có được audit và gắn owner không?
- Nếu controller bị compromise, phạm vi ConfigMap có thể bị đọc/sửa là bao nhiêu?

Tách controller theo domain hoặc namespace nếu phù hợp. Tránh cấp ClusterRole rộng cho một controller chỉ vì tiện triển khai; nếu cần quyền rộng, ghi nhận lý do, giảm capability và giám sát.

## 24. Logging, audit và monitoring

ConfigMap chứa cấu hình có thể tiết lộ topology, endpoint, feature flag và chi tiết vận hành. Log thay đổi rất hữu ích, nhưng không nên ghi toàn bộ giá trị nếu có nguy cơ lộ dữ liệu.

Sự kiện nên theo dõi:

- ConfigMap create, update, patch và delete.
- Principal, user agent, source identity và namespace.
- Resource name, labels, annotation, timestamp và request ID.
- Workload rollout hoặc restart sau thay đổi.
- ConfigMap được tạo bởi controller/CI identity nào.
- RBAC Role/RoleBinding thay đổi liên quan đến ConfigMap.
- Pod/Deployment mới tham chiếu ConfigMap nhạy cảm.
- Service account được cấp get, list hoặc watch rộng hơn.
- ConfigMap bị xóa khi workload vẫn đang tham chiếu.
- GitOps drift hoặc object thay đổi ngoài source of truth.

Không log secret hoặc toàn bộ nội dung object một cách mặc định. Dùng audit policy ghi metadata cần thiết và bảo vệ quyền truy cập log. Với các key có rủi ro cao, có thể lưu checksum/version và reference đến diff trong repository được kiểm soát thay vì phát tán giá trị trong alert.

Alert nên tập trung vào thay đổi bất thường: ConfigMap production bị sửa bởi identity lạ, key liên quan đến endpoint/TLS/auth thay đổi, object được tạo bởi user không thuộc owner, hoặc Pod mới mount ConfigMap nhạy cảm.

## 25. Thiết kế inventory cho ConfigMap

Inventory cần mô tả cả object và cách workload tiêu thụ. Chỉ liệt kê tên ConfigMap không cho biết ai đọc được, giá trị được dùng ở đâu hoặc thay đổi có thể gây tác động gì.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | ConfigMap name, namespace, cluster ID | Xác định object |
| Ownership | Business owner, application owner, platform owner | Giao trách nhiệm |
| Context | Environment, application, data classification | Xác định mức quan trọng |
| Content | Key names, value type, size, binaryData presence | Phân loại cấu hình |
| Sensitivity | Secret scan result, sensitive-key review | Phát hiện dữ liệu không phù hợp |
| Consumers | Pod, Deployment, StatefulSet, Job, CronJob, sidecar | Xác định workload phụ thuộc |
| Consumption | env, envFrom, args, volume, projected volume | Xác định đường phân phối |
| Access | RBAC get/list/watch/create/update/patch/delete | Xác định principal truy cập |
| Source | Git repo, Helm/Kustomize, controller, manual | Truy vết nguồn thay đổi |
| Lifecycle | Immutable, version/hash, created/updated, expiry | Quản lý update và cleanup |
| Policy | Admission result, namespace policy, egress impact | Ghi nhận kiểm soát |
| Evidence | Audit reference, test date, observed_at | Truy vết và độ mới |

Ví dụ bản ghi:

```yaml
configmap_id: orders-api-config-v3
cluster: production-cluster
namespace: production
application: orders-api
owner: commerce-platform
classification: internal_configuration
content:
  keys:
    - LOG_LEVEL
    - UPSTREAM_HOST
    - FEATURE_NEW_CHECKOUT
  secret_scan: passed
  contains_credentials: false
consumers:
  - workload: orders-api
    kind: Deployment
    method: env_and_volume
access:
  reader: orders-api-config-reader
  writers:
    - production-config-gitops
source:
  type: gitops
  repository_ref: approved-config-repository
lifecycle:
  immutable: true
  version: v3
  rollout_hash: tracked
review:
  date: recorded-in-evidence
  audit_reference: recorded-in-evidence
```

Các giá trị chỉ minh họa. Không sao chép nội dung cấu hình nhạy cảm hoặc credential vào inventory. Lưu tên key, classification và reference đến source có quyền truy cập phù hợp.

## 26. Kiểm thử ConfigMap có phạm vi

Kiểm thử cần xác định cluster, namespace, ConfigMap, workload, principal và loại thao tác được phép. Không đọc hoặc export cấu hình của namespace/ứng dụng ngoài phạm vi.

Kế hoạch nên ghi:

- Cluster ID, namespace và môi trường.
- ConfigMap name/version và owner.
- Workload consumer và phương thức mount.
- User/service account thử nghiệm và quyền RBAC.
- Các key được phép quan sát; key nhạy cảm bị loại trừ.
- Kiểm tra control plane, data plane hay GitOps pipeline.
- Giới hạn thao tác create/update/delete và rollout.
- Điều kiện dừng, người liên hệ và cách rollback.
- Audit reference, config hash và cách lưu bằng chứng.

Các bước xác minh an toàn:

1. Đối chiếu ConfigMap inventory với object runtime và GitOps source.
2. Xác minh namespace, owner, labels và classification.
3. Kiểm tra nội dung có credential hoặc dữ liệu nhạy cảm bị đặt sai chỗ không; chỉ dùng scanner được phê duyệt.
4. Xác minh Role/RoleBinding cho get, list, watch, create, update, patch và delete.
5. Kiểm tra quyền tạo Pod/Deployment/Job và khả năng mount ConfigMap gián tiếp.
6. Xác minh workload chỉ nhận key cần thiết qua env hoặc volume.
7. Kiểm tra mount path, mode, subPath và container nào có thể đọc file.
8. Xác minh update behavior: env, volume, reload và rollout.
9. Kiểm tra immutable/versioning và rollback trong staging.
10. Đối chiếu audit log với thay đổi GitOps/CI identity.
11. Kiểm tra admission policy và drift detection.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không sửa ConfigMap production hoặc xóa object đang được workload dùng trong bài kiểm thử thông thường. Dùng namespace thử nghiệm, giá trị giả lập và workload disposable; nếu cần kiểm tra update/rollout, có owner phê duyệt và kế hoạch rollback.

## 27. Khắc phục và ứng phó khi ConfigMap bị thay đổi trái phép

Khi phát hiện ConfigMap bị sửa, bị đọc ngoài ý muốn hoặc chứa credential, cần xác định phạm vi từ nguồn cấu hình đến mọi workload consumer.

Quy trình xử lý:

1. Xác định cluster, namespace, ConfigMap, resource version, timestamp và principal thực hiện.
2. Bảo toàn audit event, Git commit, pipeline run và controller log.
3. Xác định Pod/Deployment/Job/sidecar đang tiêu thụ object và thời điểm chúng nhận cấu hình.
4. So sánh runtime object với desired state và phiên bản đã phê duyệt.
5. Nếu cấu hình có thể chuyển traffic hoặc tắt kiểm soát, áp dụng rollback/containment theo quy trình thay đổi khẩn cấp.
6. Thu hồi quyền hoặc token của principal/controller bị nghi ngờ.
7. Nếu phát hiện credential trong ConfigMap, coi credential đã lộ: chuyển sang secret manager, rotate/revoke và xóa bản sao khỏi các nơi có thể truy cập.
8. Kiểm tra log, egress, DNS, proxy và ứng dụng để tìm hành vi phát sinh từ cấu hình bị thay đổi.
9. Tạo ConfigMap version mới hoặc khôi phục bản đã xác minh; rollout workload và xác minh hành vi.
10. Cập nhật RBAC, admission policy, inventory và alert để ngăn tái diễn.

Không chỉ sửa object trong cluster nếu Git hoặc controller vẫn chứa giá trị sai; reconciliation có thể ghi đè lại. Cần xử lý nguồn desired state, pipeline identity và mọi bản sao ở namespace khác.

## 28. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên khả năng đọc/sửa, tác động của từng key, số workload tiêu thụ và quyền của các principal có thể thay đổi cấu hình.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Sensitivity | ConfigMap có chứa credential hoặc dữ liệu nhạy cảm không? |
| Exposure | Ai có get, list, watch hoặc quyền tạo workload trong namespace? |
| Integrity | Ai có create, update, patch hoặc quyền sửa nguồn GitOps? |
| Consumer scope | Bao nhiêu Pod/service phụ thuộc vào object? |
| Behavior impact | Key có điều khiển endpoint, TLS, auth, proxy, command hoặc feature không? |
| Delivery | Cấu hình đi qua env, volume, projected volume, sidecar hay controller? |
| Update semantics | Thay đổi có tự reload, cần restart hay có thể gây mixed version? |
| Supply chain | Git, CI/CD, Helm, Kustomize và controller có được bảo vệ không? |
| Runtime access | Node, kubelet, exec và debug principal có thể đọc file không? |
| Confidence | Runtime object và consumer đã được đối chiếu với desired state chưa? |

Các trường hợp thường cần ưu tiên cao:

- ConfigMap chứa password, token, private key hoặc connection string có credential.
- Production ConfigMap có nhiều principal ngoài owner được quyền sửa.
- Service account có list/watch ConfigMap toàn namespace hoặc cluster mà không cần.
- Principal có thể tạo workload tùy ý trong namespace chứa cấu hình nhạy cảm.
- ConfigMap điều khiển upstream, TLS verification, auth mode hoặc startup command.
- GitOps/CI identity có quyền cluster-wide và secret nằm trong repository.
- Một ConfigMap mutable được nhiều workload quan trọng dùng chung mà không có rollout/rollback rõ.
- Audit log không ghi nhận thay đổi hoặc không xác định được người sửa.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ ConfigMap có owner, namespace và consumer inventory | Đo độ bao phủ tài sản |
| Tỷ lệ ConfigMap qua secret scanning | Phát hiện dữ liệu nhạy cảm đặt sai chỗ |
| Số principal có quyền list/watch rộng | Đo mức phơi lộ qua API |
| Số workload có thể tạo Pod trong namespace nhạy cảm | Theo dõi đường truy cập gián tiếp |
| Tỷ lệ ConfigMap production immutable/versioned | Đo kiểm soát thay đổi |
| Tỷ lệ object được quản lý qua source có review | Đo supply-chain governance |
| Số thay đổi runtime không khớp desired state | Phát hiện drift |
| Tỷ lệ ConfigMap có audit coverage | Đo khả năng truy vết |
| Số ConfigMap chứa secret hoặc key nhạy cảm | Theo dõi misconfiguration |
| Thời gian rollback/rotate sau thay đổi trái phép | Đo hiệu quả ứng phó |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng số ConfigMap immutable; cần xem quyền sửa, quyền tạo workload và tác động của consumer.

## 29. Ví dụ thực hành: cấu hình upstream của API trong production

Một Deployment orders-api đọc UPSTREAM_HOST, LOG_LEVEL và FEATURE_NEW_CHECKOUT từ ConfigMap. Object được quản lý qua GitOps. Khi rà soát, nhóm phát hiện một developer có quyền patch ConfigMap production trực tiếp, service account của một công cụ hỗ trợ có quyền list toàn bộ ConfigMap trong namespace và Pod mount toàn bộ object dù chỉ cần hai key.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Developer có quyền patch trực tiếp | Thay đổi endpoint hoặc feature ngoài review | Chuyển quyền ghi sang GitOps identity, developer chỉ đọc theo nhu cầu |
| Service account có list toàn namespace | Có thể đọc cấu hình của ứng dụng khác | Thu hẹp Role và bỏ list nếu không cần |
| Pod nhận toàn bộ ConfigMap | Lộ thêm key không cần thiết | Dùng configMapKeyRef hoặc items cho key cụ thể |
| ConfigMap mutable và không có rollout hash | Pod có thể chạy config version không đồng nhất | Dùng immutable/versioned name và checksum rollout |
| Audit không gắn với Git commit | Khó xác định nguồn thay đổi | Liên kết audit event với pipeline identity và commit |

Nhóm tạo ConfigMap version mới với immutable: true, giới hạn key được mount, cập nhật Pod template bằng checksum, thu hẹp Role và loại bỏ quyền patch trực tiếp. CI kiểm tra schema và secret scanning; GitOps controller apply thay đổi đã review. Kiểm thử trong staging xác nhận rollout tạo Pod mới, rollback về version trước hoạt động và audit event truy được về commit.

Ví dụ cho thấy một ConfigMap không chứa password vẫn có thể tác động lớn nếu nó điều khiển upstream hoặc feature behavior. Bảo vệ cả tính bí mật, tính toàn vẹn và nguồn cung cấp cấu hình là cần thiết.

## 30. Sai lầm thường gặp

- **Dùng ConfigMap lưu secret vì base64 hoặc repository private:** dữ liệu vẫn có thể đọc qua API, Pod hoặc backup.
- **Chỉ giới hạn quyền get:** bỏ qua list, watch, quyền tạo workload và node access.
- **Cho mọi workload đọc toàn namespace:** mở rộng phạm vi lộ cấu hình.
- **Cho rằng Pod tham chiếu ConfigMap cần RBAC get:** kubelet cung cấp object; chỉ cấp API permission khi ứng dụng thực sự gọi API.
- **Dùng envFrom cho mọi cấu hình:** đưa key không cần thiết vào environment của container.
- **Tin update ConfigMap tự restart ứng dụng:** environment không tự đổi và ứng dụng có thể không reload file.
- **Dùng subPath rồi mong file tự cập nhật:** mount kiểu này không nhận update tự động.
- **Chia sẻ ConfigMap giữa nhiều ứng dụng:** một thay đổi có thể tác động consumer không được biết.
- **Coi namespace là ranh giới tuyệt đối:** Pod creation, cluster-admin và node access có thể vượt giả định.
- **Đưa giá trị vào shell bằng eval:** biến cấu hình thành code có thể thực thi.
- **Quản lý bằng console ngoài GitOps:** tạo drift và mất khả năng truy vết.
- **Chỉ audit API object mà không inventory consumer:** không biết Pod nào đã nhận cấu hình bị thay đổi.
- **Không version hóa hoặc rollback:** khó khôi phục cấu hình tốt sau sự cố.
- **Cho rằng immutable giải quyết mọi thay đổi:** object vẫn có thể bị xóa hoặc workload có thể tham chiếu object khác.

## 31. Checklist quản lý ConfigMap

- [ ] Đã kiểm kê ConfigMap theo cluster, namespace, owner và workload consumer.
- [ ] Nội dung chỉ chứa cấu hình không bí mật; credential được chuyển sang Secret/secret manager.
- [ ] data và binaryData được dùng đúng mục đích; không coi base64 là encryption.
- [ ] Kích thước object và số lượng ConfigMap được giới hạn phù hợp.
- [ ] Mỗi workload chỉ nhận key cần thiết qua env, args hoặc volume.
- [ ] Volume mount có path, mode và container scope phù hợp; không dùng mount writable không cần thiết.
- [ ] RBAC cho get/list/watch/create/update/patch/delete được giới hạn theo namespace và resource.
- [ ] Quyền tạo Pod/Deployment/Job, exec và ephemeral container được tính vào đường truy cập gián tiếp.
- [ ] Service account không có quyền đọc ConfigMap qua API nếu không cần.
- [ ] Namespace và network policy phản ánh đúng trust boundary.
- [ ] ConfigMap điều khiển endpoint, TLS, auth, proxy hoặc command có validation/allowlist.
- [ ] Không diễn giải ConfigMap như shell code, template code hoặc SQL.
- [ ] Update semantics của env, volume và subPath được hiểu và kiểm thử.
- [ ] Production config quan trọng dùng immutable/versioned rollout khi phù hợp.
- [ ] GitOps/CI/CD source có branch protection, review, least privilege và audit.
- [ ] Admission policy kiểm tra metadata, workload và cấu hình quan trọng.
- [ ] etcd/backup có encryption at rest và quyền truy cập phù hợp.
- [ ] Node/kubelet, debug và log không làm lộ cấu hình ngoài nhu cầu.
- [ ] Audit ghi nhận ai tạo/sửa/xóa object và workload nào bị ảnh hưởng.
- [ ] Có quy trình rollback, rotate credential và xử lý config poisoning.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

ConfigMap là cơ chế phân phối cấu hình thuận tiện nhưng cũng là một đường điều khiển hành vi workload. Khi nội dung được phân loại đúng, quyền đọc/sửa và quyền tạo Pod được giới hạn, nguồn GitOps được bảo vệ, update được version hóa và consumer được kiểm kê, tổ chức có thể giảm nguy cơ lộ cấu hình, config poisoning và thay đổi trái phép trong Kubernetes.
