# Liên kết thay đổi cấu hình với rollout và kiểm tra schema cấu hình ứng dụng

Một Deployment chạy API đang tham chiếu ConfigMap chứa chế độ hoạt động, cổng HTTP và feature flags. Người vận hành đổi cấu hình từ **mode=stable** sang **mode=canary** và chạy **kubectl apply** thành công, nhưng ứng dụng vẫn dùng chế độ stable. Trong lần khác, dữ liệu trong ConfigMap hợp lệ về YAML nhưng ứng dụng không khởi động vì field **port** mang chuỗi **"8080"** thay vì số nguyên **8080**.

Hai hiện tượng này có nguyên nhân khác nhau:

1. **Cập nhật ConfigMap không tự làm Deployment rollout.** Đặc biệt, biến môi trường của một container đang chạy không tự thay đổi khi dữ liệu ConfigMap đổi.
2. **API server xác thực ConfigMap theo schema của Kubernetes, không tự biết schema cấu hình của ứng dụng.** Một JSON string sai về kiểu dữ liệu vẫn có thể được chấp nhận trong **ConfigMap.data**.

Bài học thuộc chương **ConfigMap** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, kết nối thực hành triển khai Pod, Deployment và Service với networking, lưu trữ, scheduling, RBAC, autoscaling và vận hành an toàn theo **trạng thái mong muốn**. Mục tiêu là liên kết **cấu hình được kiểm tra → bản phát hành có định danh → rollout hoặc reload → xác minh hành vi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ConfigMap lưu cấu hình ra sao, khác Secret thế nào và vì sao dữ liệu trong ConfigMap cần schema ứng dụng riêng.
- Phân biệt cách ConfigMap đi vào container bằng **env**, **envFrom**, volume, projected volume và **subPath**.
- Giải thích vì sao thay **ConfigMap.data** không tự tạo ReplicaSet mới hoặc khởi động lại Pod.
- Liên kết thay đổi cấu hình với rollout qua **kubectl rollout restart**, Pod template annotation checksum, ConfigMap có tên phiên bản/hash, Helm hoặc Kustomize.
- Kiểm tra syntax, schema, compatibility và hành vi riêng biệt; không coi server dry-run là kiểm thử cấu hình ứng dụng.
- Thiết kế Job kiểm tra **candidate config** trước khi cập nhật ConfigMap mà ứng dụng đang dùng.
- Quan sát Pod UID, rollout revision, readiness, EndpointSlice, logs và metrics để xác nhận thay đổi đã thực sự có hiệu lực.
- Đưa ra phương án rollback đồng bộ giữa image và config, tránh GitOps drift và phát hành cấu hình nhạy cảm không an toàn.

## 2. ConfigMap là gì và những giới hạn cơ bản

**ConfigMap** là object Kubernetes dùng để lưu **dữ liệu cấu hình không nhạy cảm**, tách khỏi container image. Các giá trị trong **data** là chuỗi; trường **binaryData** nhận dữ liệu nhị phân được mã hóa base64 trong manifest.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings
  namespace: staging
data:
  APP_MODE: "stable"
  RETRY_LIMIT: "3"
  app.json: |
    {
      "mode": "stable",
      "port": 8080,
      "feature_enabled": false
    }
~~~

Những điểm cần nhớ:

- **ConfigMap.data** là map **string → string**. **RETRY_LIMIT: "3"** vẫn là một chuỗi cho đến khi ứng dụng parse nó.
- Giá trị **app.json** là **một chuỗi chứa JSON**. Kubernetes không tự xác minh các khóa JSON hoặc business rules.
- ConfigMap có **namespace**; tham chiếu ConfigMap của Pod thông thường phải ở **cùng namespace**.
- ConfigMap có giới hạn dữ liệu khoảng **1 MiB**. Không dùng làm file store hay nơi chứa dữ liệu lớn.
- Không lưu mật khẩu, token, khóa API hay private key trong ConfigMap; dùng Secret và cơ chế quản lý bí mật phù hợp.
- Thay đổi ConfigMap là thay một API object, không đồng nghĩa tiến trình ứng dụng nhận hoặc áp dụng giá trị mới.

Nếu một ứng dụng dùng nhiều ConfigMap, phải xác định **chúng có cần đồng bộ phiên bản** hay không. Đổi hai object khác nhau không phải giao dịch atomic duy nhất ở tầng Kubernetes.

## 3. Hai đường tiêu thụ cấu hình: env và file volume

~~~mermaid
flowchart TD
    A["ConfigMap trên Kubernetes API server"] --> B{"Pod tiêu thụ thế nào?"}
    B -->|env / envFrom| C["Snapshot env khi container khởi tạo"]
    B -->|ConfigMap / projected volume| D["Kubelet cập nhật nội dung file theo thời gian"]
    C --> E["Container/Pod mới mới nhận giá trị mới"]
    D --> F["Ứng dụng phải đọc lại và reload"]
    E --> G["Readiness + metrics + kiểm chứng hành vi"]
    F --> G
~~~

Cần kiểm tra hai điều khác nhau:

1. **ConfigMap live đã được cập nhật?** Dùng **kubectl get configmap ... -o yaml**.
2. **Ứng dụng đang chạy đã dùng cấu hình mới?** Xem container env, file nội bộ, log phiên bản cấu hình hoặc endpoint ứng dụng.

### 3.1. Biến môi trường: snapshot lúc khởi tạo

~~~yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: api-settings
        key: APP_MODE
~~~

Hoặc:

~~~yaml
envFrom:
  - configMapRef:
      name: api-settings
~~~

Giá trị env được tạo khi container khởi động. Khi ConfigMap đổi từ **APP_MODE=stable** sang **APP_MODE=canary**, tiến trình đang chạy **không tự thấy env mới**. Container mới được tạo sau khi ConfigMap đổi sẽ nhận giá trị tại thời điểm khởi tạo; nhưng đừng dựa vào restart do crash ngẫu nhiên như một phương thức phát hành.

Với **envFrom**, chỉ những key hợp lệ theo quy tắc tên biến môi trường được đưa vào container. Một số key không hợp lệ có thể bị bỏ qua và tạo Event. Nếu key hoặc ConfigMap bắt buộc thiếu, việc khởi tạo container có thể thất bại. Không đặt **optional: true** cho những khóa mà ứng dụng thực sự cần để hoạt động.

### 3.2. ConfigMap volume: cập nhật nội dung không đồng nghĩa ứng dụng reload

~~~yaml
volumes:
  - name: config
    configMap:
      name: api-settings
containers:
  - name: api
    image: example.invalid/api:1.0.0
    volumeMounts:
      - name: config
        mountPath: /etc/app-config
        readOnly: true
~~~

Kubelet có thể cập nhật file projection sau khi ConfigMap thay đổi, nhưng **không tức thì**. Độ trễ phụ thuộc chu kỳ đồng bộ của kubelet và cơ chế cache/watch.

Dù file **/etc/app-config/app.json** đã đổi, ứng dụng đọc file một lần khi startup vẫn dùng bản cũ trong bộ nhớ. Ứng dụng cần tự hỗ trợ reload, đọc lại khi xử lý request hoặc được restart có kiểm soát.

Nếu sử dụng file watcher, phải hiểu cơ chế projected volume thường thay thế dữ liệu qua cấu trúc symlink/atomic writer. Watch trực tiếp inode của file cũ có thể không phát hiện update; thiết kế reload cần được kiểm chứng trên runtime thật.

### 3.3. subPath: không tự nhận cập nhật

~~~yaml
volumeMounts:
  - name: config
    mountPath: /etc/app/app.json
    subPath: app.json
~~~

Khi mount ConfigMap bằng **subPath**, container **không nhận cập nhật tự động** tương tự cách mount toàn thư mục. Không thiết kế hot reload dựa trên subPath. Projected volume cũng cần được đánh giá theo semantics của nguồn dữ liệu và cách mount, thay vì giả định mỗi file đều cập nhật ngay.

### 3.4. Chọn restart hay hot reload

| Cơ chế | Ưu điểm | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Env + rollout | Mỗi Pod mới có snapshot rõ ràng, dễ gắn revision | Phải kích hoạt rollout; Pod cũ/mới có thể dùng config khác nhau tạm thời |
| File volume + hot reload | Có thể đổi config mà không tạo Pod mới | Độ trễ kubelet, watcher, schema, atomic reload, đồng bộ replica |
| File volume + restart | Ứng dụng đơn giản, đọc file ở startup | Vẫn phải kích hoạt restart đúng lúc |
| ConfigMap có tên version/hash | Dễ rollback và gắn config với Pod revision | Cần quản lý thứ tự tạo, giữ phiên bản cũ và cleanup |

**Hot reload không mặc nhiên an toàn hơn rollout.** Với cấu hình có cross-field constraints hoặc thay đổi hành vi mạnh, một rollout kiểm soát được readiness có thể dễ audit và rollback hơn.

## 4. Vì sao chỉ sửa ConfigMap không tạo Deployment rollout?

Deployment controller tạo ReplicaSet revision mới khi **Deployment.spec.template** thay đổi. ConfigMap là object độc lập: nếu Deployment tiếp tục tham chiếu cùng tên **api-settings**, việc đổi dữ liệu ConfigMap không làm Pod template khác đi.

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: api
          envFrom:
            - configMapRef:
                name: api-settings
~~~

Nếu ConfigMap data đổi nhưng **name vẫn api-settings**:

- ConfigMap **resourceVersion** có thể đổi.
- Deployment **spec.template** vẫn giữ nguyên.
- Không mặc định có ReplicaSet revision mới.
- Các Pod đang chạy không tự bị thay thế.
- Env của tiến trình đang chạy thường giữ giá trị cũ.

~~~mermaid
flowchart LR
    C["ConfigMap api-settings: data A -> B"] -. "Không đổi reference" .-> T["Deployment Pod template"]
    T --> R["Không tự sinh revision mới"]
    X["Đổi checksum annotation hoặc tên ConfigMap"] --> N["Pod template thay đổi"]
    N --> Y["Deployment rollout -> Pod mới"]
~~~

**kubectl rollout status** có thể báo Deployment đã hoàn tất rollout cũ dù ứng dụng vẫn dùng dữ liệu config trước đó. Đó không phải bằng chứng cấu hình mới đã được nạp.

## 5. Cách liên kết cấu hình và rollout

### 5.1. Rollout restart thủ công

Sau khi cấu hình được kiểm tra và cập nhật:

~~~bash
kubectl -n production rollout restart deployment/api
kubectl -n production rollout status deployment/api --timeout=180s
~~~

**kubectl rollout restart** sửa annotation ở **Pod template**, kích hoạt rollout tạo Pod mới theo chiến lược Deployment. Pod mới dùng ConfigMap hiện hành khi khởi tạo.

Ưu điểm: đơn giản, dễ làm trong đợt thay đổi nhỏ.

Nhược điểm: phụ thuộc thao tác vận hành; không tự gắn một bản config bất biến vào revision; GitOps/Helm có thể ghi đè annotation thao tác tay; config có thể đổi trong lúc rollout, khiến Pod mới nhận các snapshot khác nhau.

### 5.2. Checksum ở Pod template annotation

Một pipeline có thể tính checksum từ nội dung cấu hình đã render và đặt tại:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "gia-tri-sha256-duoc-tinh-tu-cau-hinh"
~~~

Đây là **giá trị minh họa**, không phải hash thực. Khi checksum đổi, Pod template thay đổi, Deployment rollout. Chỉ đặt annotation ở **Deployment.metadata** mà không thay **spec.template** thì không tự rollout các Pod.

Ví dụ một đoạn **Helm template**:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum | quote }}
~~~

Khi chart render ConfigMap khác, checksum thường đổi. Cần đảm bảo hash được tính từ nguồn cấu hình **ứng dụng thực sự dùng**, render ổn định, không bị noise do thứ tự hoặc field không liên quan, và không làm lộ nội dung Secret trong annotation.

**metadata.resourceVersion không phải checksum nội dung** để lưu trong Git: nó phục vụ API concurrency/watch, không phải định danh config bền vững.

### 5.3. ConfigMap có phiên bản hoặc hash trong tên

~~~text
api-settings-v1 -> Deployment revision A
api-settings-v2 -> Deployment revision B
~~~

Pod template tham chiếu phiên bản mới:

~~~yaml
env:
  - name: APP_CONFIG_JSON
    valueFrom:
      configMapKeyRef:
        name: api-settings-v2
        key: APP_CONFIG_JSON
~~~

Tên tham chiếu đổi làm Pod template đổi và rollout. Giữ ConfigMap v1 đủ lâu cho Pod cũ/rollback; không xóa trước khi xác nhận không còn workload tham chiếu.

Có thể dùng **immutable: true**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings-v2
  namespace: staging
immutable: true
data:
  APP_MODE: "canary"
~~~

ConfigMap immutable không cho cập nhật **data/binaryData** về sau hoặc đổi ngược về mutable. Nếu cần giá trị mới, tạo tên mới; không xóa và tạo lại cùng tên trong lúc Pod đang dùng nếu chưa đánh giá hệ quả.

### 5.4. Kustomize configMapGenerator

Ví dụ:

~~~yaml
resources:
  - deployment.yaml
configMapGenerator:
  - name: api-settings
    files:
      - APP_CONFIG_JSON=app.json
~~~

Đây là **kustomization.yaml**; **deployment.yaml** ban đầu tham chiếu **api-settings**. Kustomize sinh ConfigMap với hậu tố hash và có thể rewrite những reference Kubernetes được hỗ trợ. Khi nội dung **app.json** đổi, tên được sinh đổi, Pod template đổi và rollout khi áp dụng manifest mới:

~~~bash
kubectl kustomize ./app
kubectl apply -k ./app
~~~

Nếu bật **disableNameSuffixHash: true**, việc đổi data không còn tự đổi tên ConfigMap; phải dùng cơ chế khác để kích hoạt rollout. Cần kiểm tra output render, thứ tự apply và cleanup các ConfigMap cũ.

## 6. Kubernetes schema không phải schema cấu hình ứng dụng

API server kiểm tra object ConfigMap: metadata, trường data/binaryData, kích thước và các ràng buộc Kubernetes. Nó **không biết** rằng ứng dụng yêu cầu:

- **mode** chỉ thuộc **stable** hoặc **canary**.
- **port** phải là số nguyên **8080** để khớp cấu hình HTTP/Service.
- **feature_enabled** phải là JSON boolean.
- Không được thiếu hoặc thêm key ngoài hợp đồng.
- Hai field phải tương thích nhau hoặc với version của ứng dụng.

Ví dụ sau có thể **hợp lệ với API server** nhưng sai với ứng dụng:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings
  namespace: staging
data:
  APP_CONFIG_JSON: |
    {"mode":"canary","port":"8080","feature_enabled":"true"}
~~~

Các giá trị **"8080"** và **"true"** trong JSON là chuỗi, không phải integer/boolean.

### 6.1. Một JSON Schema cho ứng dụng

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["mode", "port", "feature_enabled"],
  "additionalProperties": false,
  "properties": {
    "mode": {
      "type": "string",
      "enum": ["stable", "canary"]
    },
    "port": {
      "type": "integer",
      "const": 8080
    },
    "feature_enabled": {
      "type": "boolean"
    }
  }
}
~~~

Ý nghĩa: object có đủ ba key, không có key thừa; mode thuộc tập cho phép; port là integer có giá trị 8080; feature_enabled là boolean. Đây là schema **ứng dụng**, không phải Kubernetes CRD OpenAPI schema.

### 6.2. Các lớp validation khác nhau

| Bước | Bắt được lỗi gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| YAML/JSON syntax | Cấu trúc parse được | Field nghiệp vụ có kiểu đúng |
| Kubernetes API schema / admission | Object được API chấp nhận | JSON string trong ConfigMap hợp lệ với app |
| JSON Schema / validator | Key, type, enum, bounds, cross-field constraints cơ bản | External dependency và hiệu năng thực tế |
| Validation Job | Cấu hình ứng viên chạy được cùng validator/image | Mọi môi trường production hoạt động như test |
| Integration/smoke test | App thực sự khởi động, phục vụ request cơ bản | Mọi tình huống traffic production |
| Canary/rollout monitoring | Readiness, error rate, latency, metrics | Không có rủi ro còn lại |

**kubectl apply --dry-run=server** kiểm tra request ở API server. Nó **không tự chạy parser/schema validator của ứng dụng**. Cần có bước validate riêng.

### 6.3. Xử lý trường hợp schema đổi giữa hai image

Một ConfigMap hợp lệ cho image v2 có thể không hợp lệ cho image v1. Ví dụ thêm field mới khi schema cũ đặt **additionalProperties: false** khiến app cũ từ chối.

Quy trình release phải xét:

1. Trong rolling update, Pod v1 và v2 có thể cùng tồn tại?
2. Schema v1 có chấp nhận các key mới không?
3. Nếu rollback image, config hiện tại có chạy được với image cũ?
4. Nếu feature flag thay đổi dữ liệu bên ngoài, rollback có còn an toàn?
5. Validator preflight có dùng **cùng schema/version** với image sắp phát hành không?

Một phương án tốt là đóng gói validator hoặc schema version vào image, đồng thời test các tổ hợp config + image phù hợp.

## 7. Khi nào validate và ứng dụng xử lý lỗi ra sao?

**Trước merge:** parse cấu hình, chạy schema validator, kiểm tra key bắt buộc, type, giới hạn, compatibility và test quan trọng.

**Trước promote:** tạo cấu hình **ứng viên** có định danh riêng, chạy validation Job hoặc test bằng image ứng dụng sắp triển khai. Chỉ promote khi pass.

**Khi container startup:** validate một lần nữa trước khi trả Ready. Với lỗi bắt buộc, ứng dụng nên **fail fast** thay vì hoạt động trong trạng thái không xác định.

**Khi hot reload:** parse và validate toàn bộ bản mới **trước khi** thay thế cấu hình đang dùng. Nếu lỗi, giữ bản hợp lệ cuối cùng, báo metric/log/alert và không áp dụng một nửa cấu hình.

### 7.1. Fail fast khác restart loop do dependency

Một cấu hình sai cố định sẽ không tự sửa bằng container restart. Nếu image fail fast vì sai schema, Pod có thể vào CrashLoopBackOff; đây là tín hiệu cần sửa **config hoặc image**, không phải tăng liveness failureThreshold vô hạn.

Đồng thời, không nên cho **livenessProbe** phụ thuộc trực tiếp database hoặc service bên ngoài chỉ để xác minh cấu hình. Liveness dành cho lỗi nội tại mà restart có thể giải quyết; readiness dành cho khả năng nhận request. Cấu hình được parse hợp lệ nhưng dependency tạm thời lỗi là tình huống khác cần retry/backoff, circuit breaker và quyết định readiness có chủ đích.

## 8. Lab: cấu hình ứng viên và validation Job

Lab tạo **ConfigMap app-settings**, **ConfigMap mã kiểm tra**, **Deployment API** và **Service**. Một Job dùng **cùng validator** với ứng dụng để kiểm tra candidate trước khi thay dữ liệu đang phục vụ. Lab chỉ dùng Python standard library, không cần build image.

**Điều kiện:** cluster thử nghiệm, kubectl đã cấu hình, quyền tạo Namespace/ConfigMap/Deployment/Service/Job, node kéo được image **python:3.12-alpine**. Bài lab có một Job cố ý thất bại; không chạy trên production.

### 8.1. Xác nhận context và namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace config-lab
kubectl auth can-i create configmaps -n config-lab
kubectl auth can-i create deployments -n config-lab
kubectl auth can-i create jobs -n config-lab
kubectl auth can-i create services -n config-lab
~~~

Nếu namespace đã có, xác minh được dành riêng cho bài này; nếu không có quyền tạo Namespace, dùng namespace lab được cấp và sửa tất cả **metadata.namespace** và lệnh **-n**.

### 8.2. Tạo file demo.yaml

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: config-lab
data:
  APP_CONFIG_JSON: |
    {"mode":"stable","port":8080,"feature_enabled":false}
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-code
  namespace: config-lab
data:
  validator.py: |
    import json
    import os
    import sys
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    def validate():
        raw = os.environ.get("APP_CONFIG_JSON")
        if raw is None:
            raise ValueError("APP_CONFIG_JSON is missing")
        try:
            settings = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("invalid JSON") from exc
        if not isinstance(settings, dict):
            raise ValueError("configuration must be an object")
        required = {"mode", "port", "feature_enabled"}
        if set(settings) != required:
            raise ValueError("missing or unknown keys")
        if type(settings["mode"]) is not str:
            raise ValueError("mode must be a string")
        if settings["mode"] not in ("stable", "canary"):
            raise ValueError("unsupported mode")
        if type(settings["port"]) is not int or settings["port"] != 8080:
            raise ValueError("port must be integer 8080")
        if type(settings["feature_enabled"]) is not bool:
            raise ValueError("feature_enabled must be boolean")
        return settings

    def main():
        try:
            settings = validate()
        except ValueError as exc:
            print("CONFIG_INVALID:", exc, file=sys.stderr, flush=True)
            sys.exit(42)
        print("CONFIG_VALID:", json.dumps(settings), flush=True)
        if "--check" in sys.argv:
            return

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path in ("/livez", "/readyz"):
                    status, body = 200, b"ok\n"
                elif self.path == "/":
                    status = 200
                    body = json.dumps(settings).encode("utf-8")
                else:
                    status, body = 404, b"not found\n"
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        ThreadingHTTPServer(("0.0.0.0", settings["port"]), Handler).serve_forever()

    if __name__ == "__main__":
        main()
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app-demo
  namespace: config-lab
spec:
  replicas: 1
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: app-config-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: app-config-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: python:3.12-alpine
          command: ["python", "-u", "/opt/demo/validator.py"]
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: APP_CONFIG_JSON
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: APP_CONFIG_JSON
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 48Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: code
              mountPath: /opt/demo
              readOnly: true
      volumes:
        - name: code
          configMap:
            name: app-config-code
---
apiVersion: v1
kind: Service
metadata:
  name: app-demo
  namespace: config-lab
spec:
  selector:
    app.kubernetes.io/name: app-config-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
~~~

**Ý nghĩa thiết kế lab:**

- **app-settings** chứa cấu hình JSON ban đầu ở mode stable.
- **app-config-code** chứa **validator.py** dùng chung cho API và Job kiểm thử. Trong hệ thống production nên đóng gói validator vào image có version, không dùng ConfigMap làm nơi phát hành code thực thi.
- Deployment nhận **APP_CONFIG_JSON qua configMapKeyRef** nên app sử dụng snapshot env.
- Nếu JSON sai schema, chương trình ghi **CONFIG_INVALID**, thoát **42**, không mở HTTP server.
- Nếu hợp lệ, chương trình trả nội dung đã nạp ở đường dẫn **/**, có **/livez** và **/readyz** cho probes.
- Không cần hostPath, privileged hoặc quyền Kubernetes API bên trong Pod. Resources nhỏ và security context có hạn chế phù hợp lab.

### 8.3. Kiểm tra và triển khai baseline

~~~bash
kubectl apply --dry-run=server -f demo.yaml
kubectl apply -f demo.yaml
kubectl -n config-lab rollout status deployment/app-demo --timeout=180s
kubectl -n config-lab get pods -l 'app.kubernetes.io/name=app-config-demo' -o wide
~~~

Ghi lại Pod UID:

~~~bash
kubectl -n config-lab get pods \
  -l 'app.kubernetes.io/name=app-config-demo' \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{"\n"}{end}'
~~~

Đọc cấu hình **từ ứng dụng**, không chỉ ConfigMap:

~~~bash
kubectl -n config-lab exec deployment/app-demo -c api -- \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode())'
~~~

Kỳ vọng nhận JSON **mode=stable**, **port=8080**, **feature_enabled=false**. Nếu Pod chưa Ready, kiểm tra **describe pod**, Events và logs trước khi tiếp tục.

### 8.4. Tạo candidate có schema sai mà chưa ảnh hưởng app live

Lưu **candidate.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-candidate
  namespace: config-lab
data:
  APP_CONFIG_JSON: |
    {"mode":"canary","port":"8080","feature_enabled":true}
---
apiVersion: batch/v1
kind: Job
metadata:
  name: app-config-check-v2
  namespace: config-lab
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: check
          image: python:3.12-alpine
          command: ["python", "-u", "/opt/demo/validator.py", "--check"]
          env:
            - name: APP_CONFIG_JSON
              valueFrom:
                configMapKeyRef:
                  name: app-settings-candidate
                  key: APP_CONFIG_JSON
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          resources:
            requests:
              cpu: 25m
              memory: 48Mi
            limits:
              memory: 128Mi
          volumeMounts:
            - name: code
              mountPath: /opt/demo
              readOnly: true
      volumes:
        - name: code
          configMap:
            name: app-config-code
~~~

**port** đang là chuỗi **"8080"**, cố ý sai với yêu cầu integer.

~~~bash
kubectl apply --dry-run=server -f candidate.yaml
kubectl apply -f candidate.yaml
kubectl -n config-lab wait --for=condition=failed \
  job/app-config-check-v2 --timeout=120s
kubectl -n config-lab logs job/app-config-check-v2
kubectl -n config-lab describe job app-config-check-v2
~~~

Kỳ vọng server dry-run chấp nhận object, nhưng **validation Job báo CONFIG_INVALID**, exit code 42 rồi Failed. Nếu Job không tạo Pod vì quota hoặc image pull, cần xem Events để không gán nhầm lỗi hạ tầng thành lỗi schema.

Quan trọng: **ConfigMap app-settings và Pod API live vẫn giữ stable**. Candidate sai được kiểm tra tách biệt, không được đưa tới workload đang phục vụ.

### 8.5. Sửa candidate và chạy validation mới

Trong **candidate.yaml**, sửa dữ liệu thành:

~~~yaml
data:
  APP_CONFIG_JSON: |
    {"mode":"canary","port":8080,"feature_enabled":true}
~~~

Job Failed cũ không tự chạy lại khi ConfigMap candidate đổi. Với môi trường lab, có thể xóa **đúng Job do mình tạo** rồi apply lại:

~~~bash
kubectl -n config-lab delete job app-config-check-v2 --wait=true
kubectl apply --dry-run=server -f candidate.yaml
kubectl apply -f candidate.yaml
kubectl -n config-lab wait --for=condition=complete \
  job/app-config-check-v2 --timeout=120s
kubectl -n config-lab logs job/app-config-check-v2
~~~

Kỳ vọng **CONFIG_VALID**, Job **Complete**. Trong pipeline production, thường tạo Job tên riêng cho từng candidate/revision để giữ lịch sử audit, thay vì xóa Job kiểm tra cũ.

### 8.6. Promote ConfigMap, chứng minh ứng dụng vẫn dùng env cũ

Sau khi candidate đã pass, sửa **APP_CONFIG_JSON** của **ConfigMap app-settings trong demo.yaml** từ stable sang đúng JSON canary đã validate. Không sửa Deployment Pod template:

~~~json
{"mode":"canary","port":8080,"feature_enabled":true}
~~~

Kiểm tra rồi cập nhật:

~~~bash
kubectl diff -f demo.yaml
kubectl apply --dry-run=server -f demo.yaml
kubectl apply -f demo.yaml
kubectl -n config-lab get configmap app-settings \
  -o jsonpath='{.data.APP_CONFIG_JSON}{"\n"}'
~~~

**kubectl diff** có thể trả exit code 1 khi có khác biệt dự kiến; phân biệt với lỗi thật.

Đọc API đang chạy:

~~~bash
kubectl -n config-lab exec deployment/app-demo -c api -- \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode())'
~~~

Kỳ vọng kết quả **vẫn stable**, vì env của container cũ là snapshot. **Pod UID và Deployment Pod template** không tự đổi khi chỉ cập nhật ConfigMap.

Trong production quan trọng, cân nhắc **ConfigMap versioned** để không phải sửa dữ liệu đang có khả năng được nhiều Pod/consumer dùng trực tiếp.

### 8.7. Rollout Deployment để ứng dụng nhận canary

~~~bash
kubectl -n config-lab rollout restart deployment/app-demo
kubectl -n config-lab rollout status deployment/app-demo --timeout=180s
kubectl -n config-lab get pods -l 'app.kubernetes.io/name=app-config-demo' -o wide
~~~

Kiểm tra ứng dụng sau rollout:

~~~bash
kubectl -n config-lab exec deployment/app-demo -c api -- \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode())'

kubectl -n config-lab get endpointslices \
  -l 'kubernetes.io/service-name=app-demo' -o yaml
~~~

Kỳ vọng API trả **mode=canary** và **feature_enabled=true**, Pod mới có **UID mới** và EndpointSlice phản ánh Pod Ready phù hợp. Nếu rollout thất bại, đọc logs, container exit code, Events và Deployment conditions, không chỉ lặp lại rollout restart.

### 8.8. Rollback và dọn lab

Để trở về stable, sửa **demo.yaml** về JSON stable, validate lại nếu cần, apply ConfigMap rồi rollout restart:

~~~bash
kubectl apply --dry-run=server -f demo.yaml
kubectl apply -f demo.yaml
kubectl -n config-lab rollout restart deployment/app-demo
kubectl -n config-lab rollout status deployment/app-demo --timeout=180s
~~~

**kubectl rollout undo** của Deployment **không tự khôi phục dữ liệu ConfigMap mutable** đã bị thay đổi: ReplicaSet revision chỉ chứa Pod template, không chứa snapshot ConfigMap.data cũ. Đây là lý do cơ chế config có phiên bản/hash có giá trị đối với rollback.

Dọn đúng các tài nguyên bài lab:

~~~bash
kubectl -n config-lab delete job app-config-check-v2 --ignore-not-found
kubectl -n config-lab delete service app-demo --ignore-not-found
kubectl -n config-lab delete deployment app-demo --ignore-not-found
kubectl -n config-lab delete configmap app-settings --ignore-not-found
kubectl -n config-lab delete configmap app-settings-candidate --ignore-not-found
kubectl -n config-lab delete configmap app-config-code --ignore-not-found
~~~

Chỉ xóa namespace nếu do bạn tạo riêng và chắc chắn không chứa tài nguyên người khác.

## 9. Validation Job còn thiếu những gì?

Validation Job kiểm tra ứng viên bằng **cùng validator** với Deployment, nhưng chưa thể bảo đảm:

- Dependency ngoài như database/broker/identity service đang sẵn sàng.
- Runtime/architecture/node security policy ở production giống lab.
- Feature flag mới không gây lỗi business logic dưới traffic thật.
- Các replica cũ/mới cùng chạy an toàn trên DB schema hiện hành.
- Config đã được promote **chính xác giống byte đã validate**.
- Các settings được ứng dụng reload đồng bộ giữa nhiều Pod.

Quy trình đáng tin cậy cần gắn một hash/artefact ID với candidate, test và bản được promote. Nếu sau khi test pass lại sửa thêm dữ liệu, phải validate lại. Với production, ưu tiên dùng **image ứng dụng có chức năng kiểm tra cấu hình** hoặc schema package cùng version, không để validator của release cũ xác nhận release mới.

## 10. Quy trình hot reload an toàn

Nếu chọn file volume và ứng dụng hỗ trợ reload, quy trình nên là:

1. Đọc toàn bộ cấu hình phiên bản mới.
2. Parse syntax và kiểm tra **required fields, types, enum, bounds, cross-field constraints**.
3. Kiểm tra compatibility và những tài nguyên cần thiết theo chính sách.
4. Tạo một cấu trúc cấu hình **mới trong bộ nhớ**; không mutate từng field live khi chưa pass hết.
5. Hoán đổi cấu hình mới theo cơ chế **atomic/thread-safe**.
6. Ghi metric/log kết quả reload, config version/hash và lỗi nếu có, không log secrets.
7. Nếu thất bại, giữ bản hợp lệ cuối cùng và cảnh báo thay vì chạy trạng thái nửa cũ/nửa mới.

Các Pod khác nhau có thể nhìn thấy update file ở thời điểm khác nhau. Nếu hệ thống cần mọi replica chuyển trạng thái đồng bộ, hot reload thuần túy thường chưa đủ; cần thiết kế rollout, compatibility hoặc một giao thức chuyển phiên bản.

## 11. GitOps, Helm, rollback và phát hành config-only

Một thay đổi cấu hình là **release hành vi** ngay cả khi image không đổi. Nó có thể tăng connection pool, bật tính năng ghi DB, thay timeout hoặc routing.

~~~mermaid
flowchart TD
    A["PR config / schema / app version"] --> B["Validate syntax + schema + compatibility"]
    B --> C{"PASS?"}
    C -->|Không| X["Chặn phát hành"]
    C -->|Có| D["Candidate Job / integration test"]
    D --> E{"Test PASS?"}
    E -->|Không| X
    E -->|Có| F["Tạo ConfigMap version/hash hoặc checksum"]
    F --> G["Cập nhật Deployment Pod template"]
    G --> H["RollingUpdate, readiness, SLO"]
    H --> I{"Đạt yêu cầu?"}
    I -->|Có| J["Hoàn tất; giữ/cleanup config cũ theo policy"]
    I -->|Không| K["Rollback cả config và image khi cần"]
~~~

Thực hành:

- Sửa **Git/chart values/kustomization** là nguồn desired state, không dựa hoàn toàn vào patch trực tiếp.
- Render manifest và so **kubectl diff** trước khi apply.
- Đảm bảo ConfigMap tên mới **tồn tại trước** Pod mới cần nó.
- Với config-only release rủi ro cao, dùng canary và quan sát metrics như với binary release.
- Lưu lại image digest, config hash, Git commit và test result để tái hiện.
- Nếu cần rollback, đảm bảo config v1 còn tồn tại và vẫn tương thích image v1.
- Giữ các ConfigMap version cũ trong khoảng rollback window; dọn có kiểm soát sau khi xác nhận không còn tham chiếu.

**Đừng dùng metadata.resourceVersion làm định danh cấu hình** giữa môi trường: đó là token phục vụ API concurrency/watch.

## 12. Kiểm chứng rollout và hiệu lực thật của cấu hình

~~~bash
kubectl config current-context
kubectl -n production get configmap api-settings -o yaml
kubectl -n production get deployment api -o yaml
kubectl -n production rollout history deployment/api
kubectl -n production rollout status deployment/api --timeout=180s
kubectl -n production get pods -l app=api --show-labels -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=api' -o yaml
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Cần đối chiếu:

- **Pod UID** mới/old, ReplicaSet revision và ownerReferences.
- Pod template đang tham chiếu **ConfigMap version/name hoặc checksum** nào.
- Pod **Ready/Available** và EndpointSlice **conditions.ready** có phù hợp không.
- Ứng dụng báo config version/hash thực sự nạp, không log giá trị bí mật.
- Smoke test nghiệp vụ phản ánh config mới, không chỉ liveness HTTP 200.
- Error rate, latency, saturation, business metrics và rollback triggers.

Với nhiều replica, Pod cũ và Pod mới có thể cùng tồn tại trong rolling update. Không đọc env của một Pod rồi kết luận toàn bộ Deployment đã đồng bộ khi rollout chưa xong.

## 13. Bảo mật và quyền thay đổi ConfigMap

ConfigMap **không phải Secret**. Lưu token/mật khẩu trong ConfigMap hoặc in toàn bộ config ra logs là rủi ro. Đối với dữ liệu nhạy cảm, dùng Secret và cơ chế secret management, kết hợp RBAC, encryption at rest và rotation theo chính sách.

Cũng cần kiểm soát quyền **update/patch ConfigMap**, vì người có quyền sửa cấu hình có thể thay đổi hành vi ứng dụng khi Pod restart hoặc hot reload. Nếu ConfigMap chứa **script thực thi** như lab, quyền sửa ConfigMap còn có thể tương đương quyền thay code trong container.

Không cấp RBAC **get/list/watch/update** configmaps trên toàn cluster khi tác vụ chỉ cần quyền đọc vài resource trong một namespace. Automation tự rollout/reload phải có scope và audit rõ ràng.

## 14. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| ConfigMap đổi nhưng env app vẫn cũ | Snapshot env khi container khởi tạo | Rollout/restart sau validation |
| File ConfigMap mount cập nhật chậm | Kubelet sync/cache projection | Kiểm tra file, chờ propagation, logs |
| subPath mount không cập nhật | subPath không nhận auto-update | Đổi cách mount hoặc rollout |
| File đã đổi nhưng app vẫn dùng bản cũ | App không reload hoặc watcher bỏ lỡ update | Kiểm tra cơ chế reload, event, rollback |
| YAML API hợp lệ nhưng app crash | Schema JSON/kiểu dữ liệu sai | Validation Job, logs, exit code |
| CreateContainerConfigError | ConfigMap/key thiếu hoặc namespace sai | Describe Pod, configMapRef, key |
| CrashLoopBackOff sau config rollout | Fail-fast, runtime error, dependency hoặc memory | logs --previous, lastState, Events |
| Rollout không Complete | Pod mới không Ready vì config/port/resource | rollout status, Deployment conditions, EndpointSlice |
| rollout undo vẫn dùng config sai | Mutable ConfigMap không được snapshot bởi ReplicaSet | Revert config hoặc dùng tên version cũ |
| GitOps đưa annotation restart về trạng thái khác | Thao tác tay ngoài nguồn desired state | Đưa checksum/version vào nguồn Git |
| Kustomize không rollout sau config change | disableNameSuffixHash hoặc reference không được rewrite | Xem kubectl kustomize render |
| Helm rollout liên tục khi data không đổi | Hash input/render không ổn định | Chuẩn hóa canonical content và template |
| Pod mới không tạo được | ConfigMap version mới chưa tồn tại hoặc xóa sớm | Kiểm tra thứ tự apply và retention |
| Một số Pod stable, số khác canary | Rolling update hoặc reload không đồng bộ | So UID, replica, version/hash |
| Validation Job PASS nhưng app production lỗi | Validator lệch schema/image hoặc dependency lỗi | So config hash, image, smoke test |
| ConfigMap immutable không sửa được | immutable=true | Tạo object tên mới, update Pod template |
| 403 Forbidden | RBAC/Admission policy | kubectl auth can-i, policy và namespace |
| 409 Conflict | Concurrent update/SSA ownership | Đọc managedFields/resourceVersion, phối hợp manager |

### 14.1. Một quy trình xác minh ngắn

~~~bash
kubectl config current-context
kubectl -n production get configmap api-settings -o yaml
kubectl -n production get deployment api -o yaml
kubectl -n production get pods -l app=api -o wide
kubectl -n production describe deployment api
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Nếu Pod bị crash:

~~~bash
kubectl -n production describe pod <pod-name>
kubectl -n production logs <pod-name> -c api --previous
~~~

**--previous** chỉ có logs khi có container instance trước đó. Đừng tăng liveness threshold hoặc cấp RBAC rộng để che lỗi schema ứng dụng. Phân biệt API validation failure với runtime config failure.

## 15. Checklist phát hành cấu hình production

1. Có chứa dữ liệu nhạy cảm cần chuyển từ ConfigMap sang Secret không?
2. Schema cấu hình có version cùng image ứng dụng và kiểm tra đầy đủ keys/type/enum/bounds không?
3. Đã parse JSON/YAML trong ConfigMap **như dữ liệu ứng dụng**, không chỉ xác thực manifest chưa?
4. Candidate đã được kiểm tra trước khi thay cấu hình live chưa?
5. Có bằng chứng bytes/hash được promote đúng với candidate đã test không?
6. Pod nhận config qua env, envFrom, volume hay subPath?
7. Nếu dùng env, cơ chế trigger rollout/restart là gì?
8. Nếu dùng volume, ứng dụng có reload atomic, xử lý invalid config và độ trễ không?
9. Dùng checksum annotation, ConfigMap name hash/version hay trigger thủ công?
10. Config mới có tương thích cả image cũ và image mới trong rolling update không?
11. Rollback có phục hồi **cả config và image** không?
12. ConfigMap phiên bản cũ sẽ được giữ trong bao lâu, ai dọn và khi nào?
13. Có đủ node capacity, requests/limits, maxSurge/maxUnavailable và readiness cho rollout không?
14. Đã xác nhận Pod UID, ReplicaSet, EndpointSlice và hành vi nghiệp vụ mới chưa?
15. GitOps/Helm/Kustomize có phải nguồn desired state nhất quán không?
16. Quyền cập nhật ConfigMap và automation reloader có RBAC tối thiểu và audit không?
17. Có metrics/alerts cho lỗi validation, reload, CrashLoopBackOff và giảm availability không?
18. Đã chạy diff, server dry-run, schema validation, integration test và canary theo mức rủi ro chưa?

## 16. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Apply ConfigMap sẽ tự restart Pod” | ConfigMap đổi không tự tạo Deployment revision |
| “Env trong process sẽ cập nhật theo ConfigMap” | Env thường là snapshot lúc container khởi tạo |
| “File ConfigMap được cập nhật thì app tự áp dụng” | Ứng dụng cần đọc lại/reload, và propagation có độ trễ |
| “subPath nhận cập nhật file bình thường” | subPath không tự cập nhật nội dung ConfigMap |
| “ConfigMap hợp lệ với Kubernetes nghĩa là JSON hợp lệ cho app” | API server không biết schema nghiệp vụ bên trong data |
| “String 8080 và integer 8080 cùng kiểu” | JSON string và integer là hai kiểu khác nhau |
| “Đặt checksum ở Deployment.metadata cũng rollout” | Cần đổi **spec.template.metadata.annotations** |
| “rollout undo khôi phục ConfigMap.data cũ” | ReplicaSet history không chứa snapshot dữ liệu ConfigMap mutable |
| “Server dry-run là integration test” | Nó không chạy container hoặc validation nghiệp vụ |
| “Validation Job pass nghĩa production chắc chắn ổn” | Còn runtime, dependency, compatibility, SLO và config promote |
| “ConfigMap phù hợp để chứa mọi mật khẩu” | Dữ liệu nhạy cảm cần Secret/secrets management |
| “Immutable ConfigMap thì sửa dữ liệu bằng force được” | Phải tạo ConfigMap tên mới hoặc xử lý lifecycle đúng |
| “Hot reload luôn tốt hơn rollout” | Hot reload có consistency, watcher và atomicity risks |

## 17. Câu hỏi tự kiểm tra

1. Vì sao cập nhật **ConfigMap.data** không tự kích hoạt Deployment rollout?
2. Env từ **configMapKeyRef** khác volume mount về thời điểm nhận giá trị mới ra sao?
3. Vì sao mount qua **subPath** không phù hợp nếu cần cập nhật động?
4. Khi nào nên chọn rollout restart thay vì hot reload file?
5. Checksum annotation phải nằm ở đâu để làm Pod template thay đổi?
6. ConfigMap tên có hash giúp audit/rollback chính xác hơn mutable ConfigMap ở điểm nào?
7. Nếu **disableNameSuffixHash: true** trong Kustomize, điều gì có thể xảy ra khi chỉ thay data?
8. Kubernetes API validation khác JSON Schema của ứng dụng thế nào?
9. Vì sao JSON **"port":"8080"** vẫn có thể pass server dry-run nhưng bị validator từ chối?
10. Trong lab, vì sao cần tạo **candidate ConfigMap** và Job riêng thay vì sửa app-settings ngay?
11. Nếu validation Job đã Complete nhưng candidate sau đó bị sửa, có thể dùng lại kết quả test không?
12. Khi promote ConfigMap canary nhưng chưa rollout, vì sao ứng dụng vẫn trả stable?
13. Vì sao **kubectl rollout undo** không chắc khôi phục JSON stable?
14. Khi app reload từ volume, làm sao tránh áp dụng một phần cấu hình mới trước khi schema được kiểm tra?
15. Nếu Pod Ready nhưng behavior chưa đổi, bạn cần xem trường nào và test ở tầng nào?
16. Vì sao không nên để validator trong ConfigMap được sửa bởi người không có quyền phát hành code production?
17. Vì sao cần gắn cấu hình với image/schema version trong quá trình rolling update?
18. Một rollout thành công nhưng tỷ lệ lỗi nghiệp vụ tăng. Cần thực hiện bước xác minh và rollback nào?

**Ghi nhớ:** **Cập nhật ConfigMap và áp dụng cấu hình mới vào ứng dụng là hai việc khác nhau.** Kubernetes không tự validate schema nghiệp vụ trong ConfigMap.data và không tự tạo Deployment revision khi chỉ ConfigMap đổi. Hãy **validate candidate trước**, gắn thay đổi với **Pod template** qua checksum hoặc ConfigMap có phiên bản/hash (hoặc restart có kiểm soát), sau đó kiểm tra **Pod UID, readiness, EndpointSlice, logs, metrics và hành vi ứng dụng** để xác nhận một release cấu hình thực sự an toàn.
