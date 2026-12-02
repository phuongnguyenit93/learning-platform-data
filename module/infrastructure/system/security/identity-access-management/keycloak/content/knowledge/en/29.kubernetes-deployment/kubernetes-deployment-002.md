# Triển khai bằng manifest hoặc Keycloak Operator

Kubernetes có thể giữ các Pod Keycloak hoạt động, tạo Service và thực hiện rollout. Để biến những Pod đó thành một nền tảng danh tính có thể vận hành, vẫn cần quyết định về database, hostname, TLS, secret, cluster, health và cập nhật phiên bản. Có hai cách tổ chức phổ biến: tự quản tài nguyên Kubernetes bằng manifest, hoặc giao một phần vòng đời triển khai cho Keycloak Operator.

Trong chương **Triển khai Kubernetes**, bài này giải thích cách chọn, chuẩn bị và kiểm chứng hai phương án. Phạm vi là triển khai Keycloak như hệ thống quản lý danh tính tập trung nói chung, không phụ thuộc vào Java hay Spring.

## 1. Mục tiêu và phạm vi ví dụ

Sau bài học, người học có thể:

- Phân biệt manifest quản lý trực tiếp workload với Custom Resource do Operator reconcile.
- Xác định những phụ thuộc mà cả hai phương án đều cần.
- Tổ chức Secret, TLS, database và probe mà không đưa credential vào YAML chia sẻ.
- Đọc một mẫu Deployment/Service và một mẫu Keycloak CR.
- Kiểm tra readiness, cluster, endpoint và luồng đăng nhập sau triển khai.
- Tránh để nhiều bộ điều khiển cùng sở hữu một deployment.

Các mẫu là khung triển khai có điều kiện đầu vào, chưa thay cho thiết kế production đầy đủ. Phải thay image reference, hostname và endpoint bằng giá trị đã được duyệt; đối chiếu schema của đúng Kubernetes, Keycloak và Operator đang dùng.

Hai phương án dưới đây là lựa chọn thay thế cho cùng một deployment. Không áp dụng đồng thời để tạo hai nhóm server dùng chung dữ liệu ngoài một kiến trúc đã được thiết kế và kiểm chứng.

## 2. Ai chịu trách nhiệm cho những phần nào?

| Hạng mục | Manifest trực tiếp | Keycloak Operator |
|---|---|---|
| Workload, Service, probe | Đội triển khai khai báo và duy trì | Operator sinh và quản lý theo CR/phiên bản |
| Cấu hình máy chủ | Env, ConfigMap, file, Secret và command | Các field của CR, additional options và Secret reference |
| Reconcile tài nguyên | Deployment/StatefulSet controller và GitOps nếu dùng | Thêm vòng reconcile của Operator |
| Database | Đội triển khai cung cấp | Vẫn do đội triển khai hoặc dịch vụ khác cung cấp |
| Image tùy chỉnh | Đội triển khai build và kiểm thử | Vẫn cần build/kiểm thử theo hợp đồng custom image của Operator |
| Ingress/TLS | Tự tổ chức theo controller | Có hỗ trợ khai báo, nhưng vẫn phụ thuộc ingress controller và TLS mode |
| Update strategy | Tự đánh giá tương thích và điều phối | Có cơ chế hỗ trợ, nhưng không bỏ qua yêu cầu tương thích |
| Realm/client/user | Công cụ quản trị danh tính đã chọn | Chỉ theo CR/tính năng được phiên bản hỗ trợ, không suy ra quản lý mọi tài nguyên |
| Backup/restore, SLO | Trách nhiệm vận hành | Trách nhiệm vận hành vẫn còn |

Operator không tự cấp một database production. Tài liệu Keycloak yêu cầu chuẩn bị database, hostname và certificate trước khi tạo deployment. [Keycloak Operator — Basic deployment](https://www.keycloak.org/operator/basic-deployment).

### Khi nào chọn manifest?

Manifest phù hợp khi đội đã có nền tảng triển khai, kiểm soát được probe, cấu hình, cập nhật và quan sát; hoặc có yêu cầu workload chưa phù hợp phạm vi Operator. Đổi lại, đội phải duy trì nhiều chi tiết và theo dõi thay đổi qua các bản Keycloak.

### Khi nào chọn Operator?

Operator phù hợp khi muốn một API khai báo theo mô hình Keycloak và vòng reconcile chuyên biệt. Đội cần chấp nhận phạm vi cấu hình được hỗ trợ, quản lý CRD/RBAC và hiểu tác động khi Operator thay đổi hoặc tự cập nhật.

Helm, Kustomize hoặc GitOps có thể dùng để đóng gói cả manifest trực tiếp lẫn CR. Chúng không phải một mô hình session hoặc một bản phân phối Keycloak mới; cần phân biệt công cụ đóng gói với bộ điều khiển thực sự sở hữu workload.

## 3. Chuẩn bị các phụ thuộc chung

| Phụ thuộc | Điều kiện cần xác nhận |
|---|---|
| Namespace và RBAC | Đúng môi trường, đúng nhóm có quyền tạo workload/CR và đọc Secret |
| Database | Engine/version được hỗ trợ, lưu bền, backup, tài khoản và kết nối phù hợp |
| Hostname | URL public ổn định, DNS và issuer theo thiết kế |
| TLS | Certificate/key, CA trust và kế hoạch gia hạn |
| Image | Phiên bản/digest được duyệt, feature và provider đúng |
| Network | DNS, database, cluster transport, ingress và management có đường truy cập đúng |
| Resource | CPU/RAM, số replica và ngân sách connection toàn cụm |
| Quan sát | Probe, log, metrics và nguồn thu thập được bảo vệ |
| Quyền quản trị ban đầu | Bootstrap/recovery có vòng đời và quy trình bảo mật |

Database không được coi là bền vững chỉ vì nằm trong một Pod. Nếu tự chạy database trên Kubernetes, cần thiết kế storage, replication, backup và phục hồi theo engine. Một database dùng `emptyDir` chỉ thích hợp cho dữ liệu có thể bỏ trong môi trường thử.

Không dùng `start-dev` làm cấu hình production. Chọn production startup và các tùy chọn bảo vệ phù hợp; số replica lớn không bù cho database tạm hoặc hostname/TLS sai.

## 4. Chuẩn bị image tối ưu hóa và cấu hình môi trường

Ví dụ trong bài giả định có một custom image đã được build cho PostgreSQL, bật health và metrics, với provider/theme cần thiết. Sau build, runtime chạy `start --optimized`.

Keycloak hướng dẫn thực hiện bước build tối ưu hóa trong quá trình tạo image. Build options phải khớp với artifact và không chứa credential môi trường. [Keycloak — Running in a container](https://www.keycloak.org/server/containers).

Định danh image minh họa:

```text
registry.example.net/identity/keycloak:<approved-build>@sha256:<verified-digest>
```

Các phần trong dấu `<...>` phải được thay trước khi áp dụng. Không dùng chuỗi này như một image reference hợp lệ nguyên văn. Artifact được kiểm thử nên được đưa qua các môi trường bằng cùng digest, còn runtime config/secret được cấp riêng.

### Secret đầu vào cho mẫu manifest

Giả định namespace `identity` đã có:

| Secret | Key | Công dụng |
|---|---|---|
| `keycloak-database` | `username`, `password` | Credential database |
| `keycloak-server-tls` | `tls.crt`, `tls.key` | TLS phía Keycloak |
| `keycloak-bootstrap` | `username`, `password` | Credential admin tạm cho bootstrap khi cần |

Các Secret được tạo bằng quy trình cấp bí mật của tổ chức. Bài không đặt giá trị thật hoặc Base64 của chúng vào YAML. Secret reference không thay thế RBAC và quyền truy cập Pod; người có quyền chạy mã với Secret vẫn có thể đọc giá trị.

## 5. Phương án A: Deployment và Service tự quản

Mẫu dưới đây tạo hai replica, dùng database bên ngoài và HTTPS tại Keycloak. Service chỉ công bố cổng dịch vụ trong cluster; management port chỉ dùng cho probe và đường giám sát được thiết kế riêng.

Mẫu chọn `Recreate` để không mặc định chạy xen kẽ các phiên bản khi đổi image. Điều này có downtime khi thay workload; nếu muốn rolling, phải xác nhận thay đổi được Keycloak hỗ trợ và thiết kế drain/readiness tương ứng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: keycloak
  namespace: identity
spec:
  replicas: 2
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: keycloak
  template:
    metadata:
      labels:
        app: keycloak
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: keycloak
          image: registry.example.net/identity/keycloak:<approved-build>@sha256:<verified-digest>
          args: ["start", "--optimized"]
          ports:
            - name: https
              containerPort: 8443
            - name: management
              containerPort: 9000
          env:
            - name: KC_HOSTNAME
              value: https://sso.example.net
            - name: KC_DB_URL_HOST
              value: database.internal.example.net
            - name: KC_DB_URL_DATABASE
              value: keycloak
            - name: KC_DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: keycloak-database
                  key: username
            - name: KC_DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: keycloak-database
                  key: password
            - name: KC_HTTPS_CERTIFICATE_FILE
              value: /run/keycloak-tls/tls.crt
            - name: KC_HTTPS_CERTIFICATE_KEY_FILE
              value: /run/keycloak-tls/tls.key
            - name: KC_HTTP_MANAGEMENT_RELATIVE_PATH
              value: /
            - name: KC_BOOTSTRAP_ADMIN_USERNAME
              valueFrom:
                secretKeyRef:
                  name: keycloak-bootstrap
                  key: username
            - name: KC_BOOTSTRAP_ADMIN_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: keycloak-bootstrap
                  key: password
          volumeMounts:
            - name: server-tls
              mountPath: /run/keycloak-tls
              readOnly: true
          startupProbe:
            httpGet:
              path: /health/started
              port: management
              scheme: HTTPS
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /health/ready
              port: management
              scheme: HTTPS
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: management
              scheme: HTTPS
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: server-tls
          secret:
            secretName: keycloak-server-tls
---
apiVersion: v1
kind: Service
metadata:
  name: keycloak
  namespace: identity
spec:
  type: ClusterIP
  selector:
    app: keycloak
  ports:
    - name: https
      port: 443
      targetPort: https
```

### Điều kiện của mẫu

- Image đã build với database vendor và health/metrics như giả định; không chỉ đổi tên image rồi chạy `--optimized` trên một artifact khác.
- Database và Secret đã tồn tại, DNS/routing hoạt động.
- Certificate và key đọc được với user của image; certificate phù hợp các tên mà client cần xác minh.
- Management kế thừa HTTPS trong cấu hình ví dụ, không yêu cầu client certificate từ native probe.
- Các giá trị CPU/RAM, probe và thời gian shutdown chỉ minh họa, cần kiểm thử theo tải/startup thực tế.

Các biến bootstrap chỉ phục vụ khởi tạo admin tạm theo cơ chế Keycloak; không đổi lại mật khẩu admin hiện có mỗi lần restart. Sau khi có quyền quản trị an toàn hơn, xử lý tài khoản tạm và bỏ nguồn cấp không còn cần theo runbook. [Keycloak — Bootstrap and recovery](https://www.keycloak.org/server/bootstrap-admin-recovery).

Mẫu chưa tạo ingress public, policy mạng, topology spread hoặc quy trình backup. Nó cung cấp khung workload để tiếp tục thiết kế các phần đó, không phải dấu xác nhận production-ready.

## 6. Hiểu probe và trạng thái dữ liệu của mẫu

Startup, readiness và liveness có mục đích khác nhau. Readiness quyết định instance có nhận request mới; liveness phục vụ quyết định thay tiến trình; startup bảo vệ giai đoạn khởi động theo hành vi của phiên bản.

Không trỏ mọi probe vào `/health` hoặc dùng việc cổng TCP đã mở làm bằng chứng toàn bộ khởi tạo đã hoàn tất. Health/metrics cần được bật trong artifact và dùng đúng scheme, port, path.

Kubelet HTTP probe với `scheme: HTTPS` bỏ qua xác minh certificate server. Probe thành công không chứng minh CA/hostname đã đúng cho trình duyệt, ingress hoặc collector khác; cần kiểm tra TLS riêng. [Kubernetes — HTTP probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/#http-probes).

### Không cần PVC chỉ để giữ Pod Keycloak sống qua restart

Dữ liệu bền vững chính được lưu theo kiến trúc database/session đã chọn, không nên giữ một database phát triển trong filesystem của Pod rồi kỳ vọng Deployment làm nó an toàn. Cache/trạng thái tạm vẫn có đặc tính riêng khi node dừng.

Nếu provider hoặc chức năng tùy chỉnh cần ghi file, xác định rõ thư mục, vòng đời và cơ chế lưu. Không dùng PVC như cách thay thế backup database hoặc replication của hệ thống danh tính.

## 7. Phương án B: cài Operator và tạo Keycloak CR

Operator thêm một controller cùng các CRD để nhận khai báo theo mô hình Keycloak. Cần cài CRD và controller phiên bản được duyệt trước khi tạo CR; API server không hiểu `kind: Keycloak` chỉ vì có YAML.

Tài liệu cài đặt hiện hành có các phạm vi single-namespace và cluster-wide tùy phiên bản. Chọn phạm vi watch và RBAC cần thiết, pin release của tài nguyên cài đặt và kiểm tra quyền trước khi triển khai. [Keycloak Operator — Installation](https://www.keycloak.org/operator/installation).

Một luồng cài đặt nên có:

```text
Chọn release tương thích
    → kiểm tra CRD/RBAC và namespace watch
    → cài Operator theo hướng dẫn release đó
    → chờ controller sẵn sàng
    → chuẩn bị Secret/database/TLS
    → tạo Keycloak CR
    → theo dõi status và tài nguyên sinh ra
```

Không tải manifest nhánh phát triển không cố định vào production chỉ vì nó là ví dụ mới. CRD và Operator phải phù hợp với nhau và với các CR đã lưu.

### Mẫu Keycloak CR

Mẫu dùng cùng loại phụ thuộc như phương án A, tắt ingress tự sinh để đội triển khai quản lý đường vào riêng. Nó giả định custom image tối ưu hóa tương thích với Operator đã chọn.

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: keycloak
  namespace: identity
spec:
  instances: 2
  image: registry.example.net/identity/keycloak:<approved-build>@sha256:<verified-digest>
  db:
    vendor: postgres
    host: database.internal.example.net
    database: keycloak
    usernameSecret:
      name: keycloak-database
      key: username
    passwordSecret:
      name: keycloak-database
      key: password
  http:
    tlsSecret: keycloak-server-tls
  hostname:
    hostname: https://sso.example.net
  ingress:
    enabled: false
  resources:
    requests:
      cpu: "500m"
      memory: "1Gi"
    limits:
      cpu: "2"
      memory: "2Gi"
```

`v2beta1` và các field cần được xác nhận với CRD đang cài. Mẫu không dùng cơ chế tự sinh ingress nên chưa công khai endpoint cho người dùng ngoài cluster. Service và workload do Operator sinh phải được tra cứu theo tên/status của phiên bản đang dùng, thay vì suy đoán mọi label hoặc cấu trúc là cố định.

## 8. Reconcile và ranh giới quyền của Operator

Khi có CR, Operator đọc desired state rồi tạo/cập nhật các tài nguyên cần thiết. Nếu sửa trực tiếp workload con, reconcile có thể đưa nó trở lại theo CR.

```text
Nguồn cấu hình được duyệt
    → Keycloak CR
        → Operator reconcile
            → workload / Service / cấu hình liên quan
```

Vì vậy, với phương án Operator, chỉnh CR hoặc cấu hình đầu vào được hỗ trợ. Không để GitOps đồng thời quản lý toàn bộ StatefulSet do Operator sở hữu bằng một bản khác.

Các field chính thức và `additionalOptions` là đường cấu hình được thiết kế. `spec.env` hoặc `unsupported.podTemplate` không tương đương một API ổn định cho mọi thay đổi; logic của Operator có thể không nhìn thấy hoặc không hỗ trợ đầy đủ chúng. [Keycloak Operator — Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

### Ai được sửa CR cần được xem là có quyền cao

Người sửa image, Pod template hoặc Secret reference có thể khiến workload đọc credential hoặc chạy mã khác. Quyền tạo/sửa CR không chỉ là quyền thay một dòng cấu hình vô hại.

Giới hạn người sửa CR, người đọc Secret và danh tính controller. Khi dùng cluster-wide Operator, đánh giá phạm vi RBAC rộng hơn và sự cách ly giữa các namespace/tenant.

Không xóa CRD như một thao tác “gỡ rồi cài lại Operator” thông thường. Xóa CRD có thể xóa các custom resource thuộc loại đó và gây hệ quả vòng đời tài nguyên; quản lý nâng cấp/gỡ cài đặt theo runbook của release.

## 9. Public hostname, Ingress và TLS mode

Cả hai phương án đều cần một đường public phù hợp nếu người dùng ở ngoài cluster. Không có một Ingress YAML dùng đúng cho mọi controller và TLS mode.

| TLS mode | Điều cần cấu hình |
|---|---|
| Passthrough | TLS kết thúc ở Keycloak; proxy TCP không chèn HTTP header bên trong |
| Re-encrypt | Ingress kết thúc TLS rồi tạo HTTPS đến Keycloak, xác minh backend phù hợp |
| Edge termination | Ingress dùng HTTP đến backend; Keycloak bật HTTP và đoạn mạng được bảo vệ có chủ đích |

Với proxy HTTP kết thúc TLS, cấu hình `Forwarded` hoặc `X-Forwarded-*` đúng họ header, proxy ghi đè giá trị client gửi và giới hạn nguồn proxy được tin cậy. Không bật đọc proxy headers cho TLS passthrough chỉ để lấy IP client.

Trong Operator, field proxy và ingress cần phù hợp CRD, controller và topology. Operator không thay thế việc kiểm tra ingress có thực sự thực hiện rewrite, TLS hoặc giới hạn đường admin theo thiết kế. [Keycloak — Reverse proxy](https://www.keycloak.org/server/reverseproxy).

Hostname public phải khớp certificate và các URL Keycloak tạo ra. Khi thay hostname/prefix, kiểm tra discovery, issuer, callback và tài nguyên tĩnh; không chỉ thử trang chủ.

### Management không phải đường public

Giữ health/metrics trong mạng được bảo vệ. Không thêm cổng `9000` vào Ingress public hoặc Service kiểu LoadBalancer chỉ để dễ kiểm tra. Probe và collector cần đường riêng có quyền phù hợp. [Keycloak — Management Interface](https://www.keycloak.org/server/management-interface).

## 10. HA cần thêm cluster và hạ tầng đúng

Hai replica giúp giảm phụ thuộc một tiến trình nhưng chưa đủ để kết luận HA. Cần xác nhận:

- Các node cùng deployment phát hiện và kết nối cluster đúng theo mode đã chọn.
- Dữ liệu bền vững nằm trên database có kiến trúc HA/backup phù hợp.
- Pod được phân bố theo failure domain; không cùng mất chỉ vì một node vật lý dừng.
- Còn đủ CPU/RAM và ngân sách database connection khi mất node hoặc rollout.
- Load balancer tuân theo readiness và có fallback đúng.
- Cache/session mode có hành vi phục hồi đã được kiểm thử.

Trong mô hình embedded hiện hành, discovery có thể dùng database theo stack được hỗ trợ. Nó vẫn cần transport giữa các node; chỉ mở đường database chưa chứng minh cluster giao tiếp được. Đối chiếu cổng, bind/advertise address, TLS và policy mạng theo tài liệu cache của phiên bản. [Keycloak — Distributed caches](https://www.keycloak.org/server/caching).

Không suy ra Deployment hoặc StatefulSet tự quyết định trạng thái session. Loại workload cung cấp những đặc tính Kubernetes khác nhau; persistence và tính nhất quán còn thuộc Keycloak/database/cache.

## 11. Realm import và quản lý cấu hình sau bootstrap

Triển khai máy chủ xong chưa có nghĩa đã cấu hình client, role, group hoặc authentication flow cho ứng dụng. Cần một đường quản trị realm riêng có nguồn có thẩm quyền.

Với startup import, realm đã tồn tại thường được bỏ qua. Với `KeycloakRealmImport`, tài liệu Operator nêu đây là cơ chế tạo realm mới, không cập nhật/xóa realm hiện có và không đồng bộ ngược những thay đổi trực tiếp trên Keycloak về CR. [Keycloak Operator — Realm import](https://www.keycloak.org/operator/realm-import).

Vì vậy không thay file import rồi restart với kỳ vọng mọi client đang chạy được reconcile. Chọn Admin API, công cụ cấu hình hoặc các loại CR được phiên bản thực sự hỗ trợ cho nhu cầu cập nhật tương ứng.

Không đưa realm export thô có credential hoặc dữ liệu cá nhân vào repository. Khi dùng placeholder/Secret cho import, quản trị quyền tạo/sửa job/CR và nơi giá trị được phân giải; artifact không có secret ban đầu vẫn có thể sinh ra plaintext ở bước sau.

## 12. Áp dụng và kiểm tra theo từng lớp

Trước khi áp dụng trong môi trường đã chọn, kiểm tra context, namespace và prerequisite. Có thể dùng server-side dry run và diff với manifest/CR không chứa giá trị nhạy cảm:

```bash
kubectl config current-context
kubectl get namespace identity
kubectl apply --server-side --dry-run=server -f keycloak.yaml
kubectl diff -f keycloak.yaml
```

Các lệnh minh họa giả định file đã được chuẩn bị. Với CR, CRD và controller phù hợp phải có trước. Dry run kiểm tra API/schema và một số admission rule; nó không chứng minh database, TLS, probe hoặc luồng đăng nhập hoạt động.

Sau khi áp dụng phương án đã chọn, kiểm tra bằng lệnh phù hợp:

```bash
# Phương án manifest trực tiếp
kubectl rollout status deployment/keycloak -n identity
kubectl get pods -n identity -l app=keycloak
kubectl get service keycloak -n identity

# Phương án Operator
kubectl get keycloak keycloak -n identity
kubectl describe keycloak keycloak -n identity
```

Không chạy cả hai nhóm như thể luôn tồn tại cùng các tài nguyên. Với Operator, dùng conditions/status/events để biết controller đang chờ gì, rồi mới xem workload con thực tế.

### Kiểm tra chức năng sau readiness

1. Discovery trả issuer, authorization/token endpoint và JWKS URL public đúng.
2. TLS được trình duyệt/ứng dụng xác minh đúng, không cần bỏ verify.
3. Đăng nhập, đổi code, refresh và logout hoạt động theo client thử.
4. MFA/broker/SAML/LDAP cần dùng được kiểm tra theo cấu hình thực tế.
5. Token chứa claim/quyền mong đợi và API đích chấp nhận đúng audience.
6. Health/metrics chỉ đến được từ nguồn được phép.
7. Rút một Pod trong môi trường thử, quan sát routing và session/failover.

Pod `Running` chỉ nói container đang chạy; Pod `Ready` cũng chưa thay toàn bộ các kiểm tra end-to-end này.

## 13. Cập nhật và phục hồi phải được thiết kế từ đầu

Manifest trực tiếp cho đội triển khai toàn quyền chọn update strategy, nhưng cũng giao trách nhiệm xác định tương thích phiên bản và database migration. RollingUpdate của Kubernetes không tự chứng minh hai phiên bản Keycloak được phép dùng chung dữ liệu trong giai đoạn chuyển tiếp.

Operator có chiến lược như `Auto` trong các phiên bản hỗ trợ để đánh giá rolling/recreate. Cần hiểu điều kiện, trạng thái controller, graceful shutdown và readiness thay vì ép rolling cho mọi thay đổi. [Keycloak Operator — Rolling updates](https://www.keycloak.org/operator/rolling-updates).

Trước thay đổi có thể ảnh hưởng schema, có database backup, artifact/config cũ và kế hoạch phục hồi đã thử. Đổi image về bản cũ không tự đảo ngược schema đã migrate.

Theo dõi cả Secret/certificate update: env của tiến trình không tự đổi chỉ vì nguồn Secret được sửa, còn file mount và cơ chế đọc lại có quy tắc riêng. Operator có thể thực hiện rollout theo những tham chiếu mà nó quản lý; kiểm tra đúng phiên bản và không suy ra mọi nguồn tùy chỉnh đều được theo dõi.

## 14. Chẩn đoán nhanh

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| `ImagePullBackOff` | Image/digest, registry DNS, quyền và image pull credential |
| `CreateContainerConfigError` | Secret/ConfigMap/key có tồn tại trong đúng namespace không |
| Crash lúc `--optimized` | Artifact build options, provider và runtime config có khớp không |
| Database không kết nối | DNS, route, TLS, credential, engine và pool budget |
| Probe `404` hoặc sai scheme | Health đã build chưa, management port/path/TLS có đúng không |
| Probe tốt nhưng trình duyệt lỗi TLS | Native HTTPS probe không xác minh certificate như trình duyệt |
| Trang login có nhưng redirect/issuer sai | Hostname, TLS mode, prefix và forwarded headers |
| Hai Pod nhưng không cùng cluster | Discovery, transport, bind address, certificate và network policy |
| Sửa workload rồi bị đổi lại | Có Operator/GitOps đang sở hữu tài nguyên đó |
| CR không được xử lý | CRD, Operator health, watch namespace, RBAC và conditions |
| Đã sửa realm import nhưng realm không đổi | Nhầm bootstrap/import với reconcile cập nhật |

Log cần phục vụ chẩn đoán nhưng không chứa token, cookie, password hoặc toàn Secret. Ưu tiên mã lỗi, tên tài nguyên, condition và kết nối cần thiết theo mức dữ liệu được phép.

## 15. Tiêu chí chọn và hoàn tất triển khai

Trước khi coi deployment đã sẵn sàng vận hành, đội cần biết:

- Manifest hay Operator là nguồn điều khiển chính, ai có quyền thay đổi.
- Phiên bản/digest của image, CRD và Operator nếu có.
- Database, Secret, TLS, DNS và network dependency đã được kiểm chứng.
- Probe, resource và cluster phù hợp workload cùng mục tiêu chịu lỗi.
- Endpoint public/admin/management được mở đúng phạm vi.
- Quy trình bootstrap và quản trị realm không làm lộ credential.
- Cách cập nhật, backup và phục hồi có bằng chứng thử nghiệm.
- Kết quả đăng nhập/token/phân quyền đã được kiểm tra qua đường ứng dụng thực tế.

Manifest trực tiếp đem lại quyền kiểm soát chi tiết; Operator cung cấp API và vòng reconcile chuyên biệt. Cả hai đều cần cùng một thiết kế dữ liệu, mạng và bảo mật đúng. Lựa chọn phù hợp là cách đội có thể duy trì nhất quán, kiểm chứng khi thay đổi và phục hồi khi có sự cố.
