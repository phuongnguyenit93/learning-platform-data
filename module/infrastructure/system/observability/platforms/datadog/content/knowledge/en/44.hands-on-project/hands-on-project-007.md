# Triển khai Agent và APM cho workload Kubernetes

Một Pod ứng dụng ở trạng thái `Running` chưa chứng minh telemetry đang tới Datadog. Một Agent khỏe cũng chưa chứng minh ứng dụng đã được instrument. Bài thực hành này triển khai hai service mẫu, nối tracer tới Agent trên node và kiểm tra đường đi của một request qua cả hai services.

Bạn sẽ dùng Helm để cài Agent, Unix Domain Socket để chuyển traces từ ứng dụng và thư viện `dd-trace` cho ứng dụng Node.js CommonJS. Kết quả cần quan sát là metrics của workload cùng một distributed trace có các spans thuộc `checkout-api` và `inventory-api`, sau đó phân biệt được lỗi triển khai, lỗi kết nối tracer và lỗi phía intake.

Mọi tên namespace, service và dữ liệu trả về đều dành cho lab. Các tệp được nêu trong bài là tài liệu thực hành để người học tạo trong thư mục làm việc riêng. Không có API key thật trong manifests hoặc code mẫu.

## 1. Kiến trúc và phạm vi bài thực hành

```mermaid
flowchart LR
    C[curl từ máy thực hành] --> F[kubectl port-forward]
    F --> A[Pod checkout-api]
    A -->|HTTP nội bộ, truyền trace context| B[Service và Pod inventory-api]
    A -->|UDS trên node của A| N1[Node Agent / Trace Agent]
    B -->|UDS trên node của B| N2[Node Agent / Trace Agent]
    N1 -->|Kết nối outbound| D[Datadog intake của site đã chọn]
    N2 -->|Kết nối outbound| D
    CA[Cluster Agent] -->|Metadata và chức năng cấp cluster| N1
    CA --> N2
```

Hai workload có thể ở cùng node hoặc khác nodes. Mỗi ứng dụng dùng socket của Agent trên node đang chạy nó; không chia sẻ một file socket giữa các nodes qua Service DNS.

| Thành phần | Vai trò trong bài |
| --- | --- |
| Node Agent | Thu telemetry của node/containers theo cấu hình triển khai |
| Trace Agent | Nhận traces từ tracers rồi gửi tới backend |
| Cluster Agent | Hỗ trợ chức năng và metadata ở phạm vi cluster |
| Tracer trong ứng dụng | Tạo spans và truyền context qua lời gọi được instrument |
| Kubernetes Service | Định tuyến request nghiệp vụ giữa hai workloads |
| Datadog UI | Xem workload, service và trace trong đúng site/phạm vi |

Traces nghiệp vụ trong bài không đi qua Kubernetes API server để tới Cluster Agent. Cần phân biệt đường metadata với đường tracer → Trace Agent → intake khi điều tra.

### 1.1. Vì sao chọn Helm và instrument trong image

Bài chọn một luồng để làm rõ từng cấu hình: Helm quản lý Agent, image ứng dụng chứa tracer và tự preload tracer khi khởi động. Single Step Instrumentation và Admission Controller là các lựa chọn khác cần được quản lý như một phương thức triển khai riêng.

Không bật đồng thời nhiều cách inject thư viện vào cùng workload trong lúc thực hành mà chưa hiểu cách chúng phối hợp. Ở cấu hình mẫu, phần inject được tắt để Pod sử dụng đúng tracer đã đóng gói trong image.

Datadog hỗ trợ UDS, TCP và Kubernetes Service cho APM, với UDS là lựa chọn được khuyến nghị trong tài liệu Kubernetes APM. [Tài liệu Kubernetes APM Trace Collection](https://docs.datadoghq.com/containers/kubernetes/apm/).

### 1.2. Điều kiện môi trường

Cần cluster lab có Linux nodes, quyền triển khai Agent bằng Helm và quyền tạo workload trong namespace riêng. Nodes cần đủ tài nguyên, kéo được images và có đường outbound tới những endpoints Datadog cần cho site đang dùng.

Luồng UDS thủ công trong bài dùng `hostPath` tới thư mục socket. Nếu môi trường không cho phép cách mount này, chọn phương thức được hỗ trợ cho distribution của bạn trước khi triển khai; không hạ chính sách cluster chỉ để chép nguyên mẫu. Kubernetes lưu ý `hostPath` truy cập filesystem của node và cần được quản lý phù hợp. [Tài liệu Kubernetes hostPath](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath).

Cần các công cụ `kubectl`, Helm, Docker hoặc công cụ build image tương đương, npm và runtime Node.js tương thích để chuẩn bị ứng dụng. Các lệnh shell trong bài dùng cú pháp kiểu Bash; khi dùng PowerShell, thay cách xuống dòng và gán biến tương ứng.

### 1.3. Ghi phiên bản trước khi bắt đầu

Không lấy từ “latest” làm hồ sơ triển khai. Chọn và ghi:

```text
Kubernetes version và distribution:
Helm chart version:
Node Agent / Cluster Agent image versions sau render:
Node.js base image tag/digest và kiến trúc:
dd-trace version đã khóa trong package-lock.json:
Application image digest:
Datadog site, cluster name và môi trường:
```

Đối chiếu Kubernetes/Agent với bảng tương thích và hướng dẫn riêng của distribution. Datadog nêu một số tính năng cần Agent/Cluster Agent tối thiểu theo Kubernetes version. [Tài liệu cài Agent trên Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

Với ứng dụng mẫu, chọn Node.js và `dd-trace` còn được hỗ trợ cùng nhau, đúng OS/kiến trúc của image; không suy tương thích chỉ vì package cài được. [Tài liệu Node.js Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/nodejs/).

## 2. Chuẩn bị context, namespace và credential

### 2.1. Kiểm tra đúng cluster đích

```shell
kubectl config current-context
kubectl get nodes -o wide
helm version
```

Đối chiếu context với cluster lab đã chọn. Các lệnh apply/Helm phía sau đều sử dụng context hiện tại; namespace không thay thế việc chọn đúng cluster.

Bài dùng namespace `datadog-lab` cho Agent và `apm-lab` cho ứng dụng. Chỉ tạo mới khi chúng chưa tồn tại và không thuộc một hệ thống khác:

```shell
kubectl create namespace datadog-lab
kubectl create namespace apm-lab
```

Nếu môi trường đã có Datadog quản lý bằng một release/Operator khác, không cài một bộ Agent thứ hai trên cùng nodes. Ánh xạ bài sang bộ hiện có cùng người quản lý hoặc dùng cluster lab tách biệt.

### 2.2. Đưa API key tới Agent qua Secret

Chuẩn bị API key hợp lệ cho đúng organization/site qua cơ chế quản lý secrets của đội. Với lab, một cách tạo Secret từ file credential riêng là:

```shell
kubectl create secret generic datadog-api-key \
  --namespace datadog-lab \
  --from-file=api-key=<API_KEY_FILE>
```

`<API_KEY_FILE>` là đường dẫn phải thay bằng file đã chuẩn bị, chứa đúng giá trị key, không có BOM hoặc newline thừa. Không đặt file đó trong repository hay thư mục chia sẻ. Không dùng `kubectl get secret -o yaml` rồi đưa output vào hồ sơ thực hành.

Secret phải ở cùng namespace với release Agent và có field `api-key`. Ứng dụng không cần API key để gửi traces tới socket Agent trong luồng này. Không copy Secret sang namespace ứng dụng chỉ vì APM chưa có dữ liệu.

### 2.3. Chọn site một cách tường minh

Site là đích gửi telemetry của tổ chức, không phải tên cluster. Trong values dưới đây, `<DATADOG_SITE>` cần được thay bằng site thực tế, ví dụ giá trị phù hợp tài khoản của bạn theo tài liệu Datadog. Không giữ một site mẫu khi API key thuộc organization ở site khác.

Giữ API key ngoài values và command-line arguments hiển thị giá trị key. Lệnh render/diff cũng cần được xử lý như dữ liệu cấu hình nội bộ khi chia sẻ kết quả.

## 3. Cài Agent và bật receiver APM qua UDS

### 3.1. Lấy chart và chọn version

```shell
helm repo add datadog https://helm.datadoghq.com
helm repo update
helm search repo datadog/datadog --versions
```

Chọn `<CHART_VERSION>` sau khi đối chiếu môi trường. Đọc các giá trị của đúng version đã chọn:

```shell
helm show values datadog/datadog --version <CHART_VERSION>
```

Chỉ ghi overrides cần thiết vào `agent-values.yaml`, không chép toàn bộ defaults rồi xem chúng là cấu hình cố định của mọi phiên bản.

### 3.2. Values cho luồng của bài

```yaml
targetSystem: linux

datadog:
  apiKeyExistingSecret: datadog-api-key
  site: <DATADOG_SITE>
  clusterName: apm-k8s-lab
  tags:
    - env:lab
    - team:learning-platform
  apm:
    socketEnabled: true
    socketPath: /var/run/datadog/apm.socket
    hostSocketPath: /var/run/datadog
    portEnabled: false
    instrumentation:
      enabled: false
  logs:
    enabled: false

clusterAgent:
  enabled: true
  admissionController:
    enabled: false
```

Các keys này thuộc Datadog Helm chart; kiểm tra lại chúng với version đã pin. Chart dùng `apiKeyExistingSecret` để tham chiếu Secret có key `api-key`; các flags socket/port và instrumentation là những cấu hình khác nhau. [Tham chiếu Datadog Helm Chart](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/README.md).

Bài chưa bật container logs collection hoặc profiling. `kubectl logs` vẫn dùng được để đọc stdout/stderr của Pod, nhưng đó không có nghĩa log ứng dụng đã được lưu trên Datadog.

`portEnabled: false` là lựa chọn receiver của lab dùng UDS. Không đổi sang `true` để sửa lỗi permission của socket mà chưa xác định đường kết nối ứng dụng cần dùng.

### 3.3. Xem cấu hình render rồi cài

```shell
helm template dd-lab datadog/datadog \
  --namespace datadog-lab \
  --version <CHART_VERSION> \
  --values agent-values.yaml
```

Đọc workload, service accounts/RBAC, volumes, images và receiver được render theo chart đã chọn. Nếu muốn dùng Helm dry-run/diff, kiểm tra khả năng của phiên bản Helm/plugin đang có; không mặc định dry-run chứng minh mọi admission hoặc quyền lúc chạy sẽ thành công.

Khi cấu hình đã phù hợp cluster lab:

```shell
helm upgrade --install dd-lab datadog/datadog \
  --namespace datadog-lab \
  --version <CHART_VERSION> \
  --values agent-values.yaml \
  --wait --timeout 5m
```

Không thêm `--reuse-values` theo thói quen khi chưa biết cấu hình cũ; overrides của lần triển khai trước có thể khiến kết quả khác bản bạn vừa đọc.

### 3.4. Kiểm tra Agent trước khi triển khai ứng dụng

```shell
helm status dd-lab --namespace datadog-lab
kubectl get daemonset,deployment,pods -n datadog-lab -o wide
```

Lấy tên DaemonSet và Deployment từ output thực tế, sau đó kiểm tra rollout:

```shell
kubectl rollout status daemonset/<AGENT_DAEMONSET> -n datadog-lab --timeout=180s
kubectl rollout status deployment/<CLUSTER_AGENT_DEPLOYMENT> -n datadog-lab --timeout=180s
```

Đối chiếu số Agent Pods sẵn sàng với các nodes dự kiến được giám sát. Node có taints, node selector hoặc thiếu tài nguyên có thể chưa chạy Agent dù các Pods còn lại khỏe.

Chọn một Pod Agent thực tế và đúng container:

```shell
kubectl exec -n datadog-lab <AGENT_POD> -c agent -- agent status
kubectl logs -n datadog-lab <AGENT_POD> -c trace-agent --since=10m
```

Tên container cần khớp chart render. Ghi trạng thái APM receiver, lỗi thu/kết nối và thời gian kiểm tra; không đưa toàn bộ output chưa rà vào nơi chia sẻ.

Nếu Agent chưa sẵn sàng, giải quyết lớp triển khai trước. Chưa có tracer nên chưa thấy request spans ở giai đoạn này là điều bình thường.

## 4. Chuẩn bị image ứng dụng có tracer

Ứng dụng demo dùng cùng một image cho hai service names. Nó cung cấp vài routes tĩnh, không xử lý thanh toán thật hoặc dữ liệu khách hàng. Mục tiêu là có một inbound HTTP span, một outbound call và một inbound span ở service đích.

### 4.1. Tạo package và khóa tracer version

Trong thư mục ứng dụng lab, chạy:

```shell
npm init -y
npm install --save-exact dd-trace@<TRACER_VERSION>
```

Thay `<TRACER_VERSION>` bằng version đã chọn theo bảng tương thích. Giữ `package.json` và `package-lock.json` cùng source để lần build sau dùng cùng dependency graph. Không cài tracer bằng một lệnh khởi động container mỗi lần Pod chạy.

Node.js tracer cần được khởi tạo trước những modules cần instrument. Cách preload CommonJS bằng `node --require dd-trace/init ...` được Datadog mô tả trong hướng dẫn Node.js. ESM/bundled applications có yêu cầu khác, không dùng nguyên lệnh CommonJS để suy cho mọi ứng dụng. [Tài liệu Tracing Node.js Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/).

### 4.2. Source `app.cjs`

```javascript
'use strict';

const http = require('node:http');
const { URL } = require('node:url');

const serviceName = process.env.DD_SERVICE || 'apm-demo';
const downstreamBase = process.env.DOWNSTREAM_URL || 'http://inventory-api:3000';
const routes = {
  '/checkout': '/inventory',
  '/checkout-slow': '/inventory-slow',
  '/checkout-error': '/inventory-error'
};

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://local.invalid').pathname;
  const started = Date.now();

  function reply(status, details) {
    if (res.writableEnded) return;
    res.writeHead(status, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ service: serviceName, ...details }));
    if (path !== '/healthz') {
      console.log(JSON.stringify({
        event: 'request_completed',
        service: serviceName,
        path,
        status,
        duration_ms: Date.now() - started
      }));
    }
  }

  if (path === '/healthz') return reply(200, { ready: true });
  if (req.method !== 'GET') return reply(405, { error: 'method_not_allowed' });

  if (path === '/inventory') return reply(200, { available: true });
  if (path === '/inventory-error') return reply(500, { error: 'demo_inventory_error' });
  if (path === '/inventory-slow') {
    setTimeout(() => reply(200, { available: true, demo_delay_ms: 400 }), 400);
    return;
  }

  const downstreamPath = routes[path];
  if (!downstreamPath) return reply(404, { error: 'route_not_found' });

  const target = new URL(downstreamPath, downstreamBase);
  const call = http.get(target, (upstream) => {
    upstream.resume();
    upstream.on('end', () => {
      const status = upstream.statusCode || 502;
      reply(status, { downstream_status: status });
    });
    upstream.on('error', () => reply(502, { error: 'upstream_response_error' }));
  });
  call.setTimeout(2000, () => call.destroy(new Error('demo_upstream_timeout')));
  call.on('error', () => reply(502, { error: 'upstream_unreachable' }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log(JSON.stringify({ event: 'listening', service: serviceName, port: 3000 }));
});

process.on('SIGTERM', () => server.close());
```

`/checkout-slow` gọi `/inventory-slow`; delay cố định 400 ms ở service đích tạo một khác biệt dễ quan sát. `/checkout-error` nhận HTTP 500 từ inventory rồi trả cùng status ra phía gọi. Lỗi kết nối downstream được trả 502, giúp phân biệt với lỗi demo 500.

Code có logging tối thiểu ra stdout để đối chiếu request. Nó không tự cấu hình thu logs lên Datadog hoặc chứng minh correlation bằng trace ID. Không gửi payload hay thêm định danh người dùng vào span tags trong bài này.

### 4.3. Dockerfile và image

```dockerfile
ARG NODE_IMAGE
FROM ${NODE_IMAGE}

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY app.cjs ./

USER node
EXPOSE 3000
CMD ["node", "--require", "dd-trace/init", "app.cjs"]
```

`NODE_IMAGE` phải là image Node.js tương thích đã chọn, có user `node` và npm như Dockerfile yêu cầu. Chọn image Linux đúng kiến trúc nodes; dùng tag/digest rõ ràng trong hồ sơ build. Nếu base image khác không có user đó, điều chỉnh Dockerfile và security context theo image thực tế thay vì chạy ứng dụng bằng root cho nhanh.

Build và push theo registry của môi trường lab:

```shell
docker build \
  --build-arg NODE_IMAGE=<NODE_IMAGE_TAG_OR_DIGEST> \
  --tag <REGISTRY>/apm-k8s-lab:v1 .
docker push <REGISTRY>/apm-k8s-lab:v1
```

Các placeholder phải được thay trước khi chạy. Nodes cần có quyền pull image; cấu hình image pull credentials bằng cơ chế của cluster nếu registry yêu cầu. Ghi digest sau push và dùng nó thay tag khi muốn cố định chính xác artifact triển khai.

Không đặt Datadog API key vào Dockerfile, build args hoặc image. Tracer trong ứng dụng chỉ cần địa chỉ receiver và các tags ở phần tiếp theo.

## 5. Deploy hai workload và mount socket

### 5.1. Ba tags thống nhất ở workload, Pod và tracer

Đặt labels `tags.datadoghq.com/env`, `service`, `version` trên Deployment và Pod template. Với tracer, lấy `DD_ENV`, `DD_SERVICE`, `DD_VERSION` từ Pod labels qua Downward API.

Datadog dùng ba tags này cho Unified Service Tagging và hướng dẫn cấu hình ở cả workload/Pod cùng các environment variables của tracer. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Downward API cho phép đưa một số thông tin Pod vào environment variables, tránh phải viết lại cùng giá trị ở nhiều vị trí. [Tài liệu Kubernetes về Pod environment variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/).

Không đặt `service` bằng Pod name. Pod name thay đổi theo rollout/replica; service name cần ổn định để so sánh phiên bản và xem dependency.

### 5.2. Manifest `workload.yaml`

Thay `<APP_IMAGE>` ở cả hai Deployment bằng cùng image đã build, tốt nhất theo digest. Mọi resources dưới đây được apply vào namespace `apm-lab` ở bước sau.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  labels:
    app: checkout-api
    tags.datadoghq.com/env: lab
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/version: v1
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: v1
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: app
          image: <APP_IMAGE>
          ports:
            - name: http
              containerPort: 3000
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
            - name: DD_TRACE_AGENT_URL
              value: unix:///var/run/datadog/apm.socket
            - name: DOWNSTREAM_URL
              value: http://inventory-api:3000
          volumeMounts:
            - name: apm-socket-dir
              mountPath: /var/run/datadog
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
          securityContext:
            runAsNonRoot: true
            runAsUser: 1000
            allowPrivilegeEscalation: false
            capabilities:
              drop: [ALL]
      volumes:
        - name: apm-socket-dir
          hostPath:
            path: /var/run/datadog
            type: Directory
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 3000
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  labels:
    app: inventory-api
    tags.datadoghq.com/env: lab
    tags.datadoghq.com/service: inventory-api
    tags.datadoghq.com/version: v1
spec:
  replicas: 1
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: inventory-api
        tags.datadoghq.com/version: v1
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: app
          image: <APP_IMAGE>
          ports:
            - name: http
              containerPort: 3000
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
            - name: DD_TRACE_AGENT_URL
              value: unix:///var/run/datadog/apm.socket
          volumeMounts:
            - name: apm-socket-dir
              mountPath: /var/run/datadog
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
          securityContext:
            runAsNonRoot: true
            runAsUser: 1000
            allowPrivilegeEscalation: false
            capabilities:
              drop: [ALL]
      volumes:
        - name: apm-socket-dir
          hostPath:
            path: /var/run/datadog
            type: Directory
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
spec:
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 3000
      targetPort: http
```

Resources ở đây là điểm bắt đầu cho ứng dụng demo, cần quan sát thực tế trong lab. Chúng không mô tả sizing của Agent hoặc workload sản xuất.

### 5.3. Quan hệ của hostPath và socket URL

Có ba nơi phải khớp:

| Vị trí | Giá trị của bài |
| --- | --- |
| Agent host socket directory | `/var/run/datadog` |
| Mount trong application container | `/var/run/datadog` |
| URL tracer kết nối | `unix:///var/run/datadog/apm.socket` |

Với Helm, Agent tạo socket trong thư mục host được cấu hình; ứng dụng mount thư mục đó và dùng `DD_TRACE_AGENT_URL` để trỏ tới socket. [Hướng dẫn cấu hình application Pod qua UDS](https://docs.datadoghq.com/containers/kubernetes/apm/#configure-your-application-pods-to-submit-traces-to-datadog-agent).

`type: Directory` yêu cầu thư mục host đã tồn tại, giúp phát hiện node chưa được chuẩn bị. Một thư mục rỗng do thao tác khác tạo ra cũng chưa chứng minh socket Agent đang lắng nghe. Kiểm tra file và process thực tế nếu có lỗi.

Không dùng `localhost:8126` làm địa chỉ Node Agent trong Pod ứng dụng này: localhost là network namespace của Pod ứng dụng, trong khi bài không triển khai Trace Agent sidecar ở đó.

### 5.4. Apply và kiểm tra cả hai rollout

```shell
kubectl apply --dry-run=server -n apm-lab -f workload.yaml
kubectl apply -n apm-lab -f workload.yaml
kubectl rollout status deployment/checkout-api -n apm-lab --timeout=180s
kubectl rollout status deployment/inventory-api -n apm-lab --timeout=180s
kubectl get pods,services -n apm-lab -o wide
```

Nếu dry-run bị policy từ chối, đọc resource và lý do cụ thể. Nếu rollout timeout, xem events và container state thay vì chạy apply lặp lại không thay đổi gì.

Sau rollout, ghi node của từng application Pod. Đối chiếu Agent Pod trên từng node đó; việc Agent có mặt ở một node khác không cung cấp socket cho workload hiện tại.

Readiness `/healthz` chỉ cho biết tiến trình ứng dụng đang trả được phản hồi đó. Nó không kiểm tra tracer đã gửi được hoặc intake đã nhận traces; các bước xác minh APM phía sau vẫn cần làm.

## 6. Tạo traffic có giới hạn và biết kết quả mong đợi

### 6.1. Mở port-forward tới checkout

Trong một terminal riêng:

```shell
kubectl port-forward -n apm-lab service/checkout-api 8080:3000
```

Giữ terminal này chạy trong lúc thử. Port-forward chỉ đưa request từ máy thực hành vào service ứng dụng; nó không vận chuyển traces thay cho đường socket/Agent đã cấu hình.

Trong terminal khác, gọi lần lượt:

```shell
curl --silent --show-error --max-time 5 \
  --write-out '\nHTTP %{http_code} time=%{time_total}s\n' \
  http://127.0.0.1:8080/checkout

curl --silent --show-error --max-time 5 \
  --write-out '\nHTTP %{http_code} time=%{time_total}s\n' \
  http://127.0.0.1:8080/checkout-slow

curl --silent --show-error --max-time 5 \
  --write-out '\nHTTP %{http_code} time=%{time_total}s\n' \
  http://127.0.0.1:8080/checkout-error
```

Kết quả mong đợi của code mẫu:

| Route gọi từ máy thực hành | Route ở inventory | HTTP kết quả | Dấu hiệu cần xem |
| --- | --- | --- | --- |
| `/checkout` | `/inventory` | 200 | Chuỗi call bình thường |
| `/checkout-slow` | `/inventory-slow` | 200 | Có delay mô phỏng khoảng 400 ms ở inventory |
| `/checkout-error` | `/inventory-error` | 500 | Có response lỗi demo ở downstream và upstream |

Thời gian end-to-end còn có overhead mạng, lịch chạy CPU và port-forward; không cần bằng đúng 400 ms. Lỗi 502 cho biết đường call tới upstream không hoàn tất như bình thường, cần xem connectivity/response trước khi diễn giải nó thành lỗi demo 500.

### 6.2. Phát một nhóm request ngắn

Khi ba lời gọi đơn đã đúng, có thể tạo traffic lặp hữu hạn bằng Bash:

```shell
for i in $(seq 1 10); do
  for route in checkout checkout-slow checkout-error; do
    curl --silent --show-error --max-time 5 \
      --output /dev/null \
      --write-out "${route} HTTP=%{http_code} seconds=%{time_total}\n" \
      "http://127.0.0.1:8080/${route}"
  done
  sleep 1
done
```

Đây là nhóm 30 request nghiệp vụ để quan sát, không phải benchmark hoặc stress test. Ghi thời điểm tuyệt đối và timezone của lần chạy. HTTP 500 ở route error là kết quả dự kiến; curl output giúp kiểm tra mà không cần in payload.

Readiness probes hoặc request thử khác có thể tạo thêm spans. Không so tổng mọi spans trong UI với 30 request rồi kết luận thu trùng. Một request qua hai services cũng tạo nhiều spans, còn sampling/retention ảnh hưởng dữ liệu trace chi tiết có thể tìm lại.

### 6.3. Xem stdout trong đúng khoảng

```shell
kubectl logs -n apm-lab deployment/checkout-api -c app --since=10m
kubectl logs -n apm-lab deployment/inventory-api -c app --since=10m
```

Dùng logs để đối chiếu route/status của demo và lỗi tracer nếu xuất hiện. Với nhiều replicas, kiểm tra đúng Pod thay vì cho rằng một lệnh theo Deployment luôn lấy đủ output từ mọi instance.

Không đổi cả Agent lẫn tracer sang debug trên toàn cluster ngay khi trace chưa xuất hiện. Trước hết xác định request đã chạy, instance đang xem và chặng nào chưa có bằng chứng.

## 7. Xác minh từ Kubernetes tới Datadog

### 7.1. Bằng chứng của lớp triển khai

Kiểm tra ba nhóm tách biệt:

| Nhóm | Bằng chứng cần có |
| --- | --- |
| Agent | Pods và containers sẵn sàng trên các nodes chạy ứng dụng |
| Ứng dụng | Hai rollout hoàn tất, Service có backend và requests trả đúng kết quả |
| Instrumentation | Image chứa tracer, command thực tế preload đúng, env/socket URL đúng |

Có thể xem workload và events:

```shell
kubectl get pods -n apm-lab -o wide
kubectl describe pod -n apm-lab <APPLICATION_POD>
kubectl get events -n apm-lab --sort-by=.metadata.creationTimestamp
```

`describe` có thể hiển thị cấu hình môi trường; rà nội dung trước khi chia sẻ. Không dùng một lệnh dump toàn bộ environment hoặc mọi Secrets để tìm lỗi kết nối.

### 7.2. Kiểm tra cấu hình tracer được container nhận

Chọn Pod cụ thể khi có nhiều replicas. Ví dụ lệnh Node chỉ in các trường đã biết của bài:

```shell
kubectl exec -n apm-lab <APPLICATION_POD> -c app -- node -e \
  'console.log({env:process.env.DD_ENV,service:process.env.DD_SERVICE,version:process.env.DD_VERSION,agentUrl:process.env.DD_TRACE_AGENT_URL})'
```

Mong đợi `lab`, đúng service name của Pod, version `v1` và URL UDS đã cấu hình. Environment đúng chưa chứng minh tracer đã nạp: cần đối chiếu command của container và startup/connection logs.

Kiểm tra loại file socket bằng runtime sẵn trong image:

```shell
kubectl exec -n apm-lab <APPLICATION_POD> -c app -- node -e \
  'const fs=require("node:fs");const s=fs.statSync("/var/run/datadog/apm.socket");console.log({isSocket:s.isSocket(),mode:(s.mode&0o777).toString(8),uid:s.uid,gid:s.gid})'
```

`isSocket: true` xác nhận loại file nhìn thấy từ container tại thời điểm đó. Nó chưa tự chứng minh process receiver đang đọc được traces hoặc UID ứng dụng có quyền kết nối. Lỗi thực tế của tracer và trạng thái Trace Agent vẫn cần được đọc cùng nhau.

Nếu file không tồn tại, đối chiếu node của ứng dụng, Agent trên node, hostPath/mount path và socket path. Nếu permission denied, đối chiếu UID/GID/mode cùng cơ chế security của môi trường; không sửa quyền rộng trên toàn `/var/run`.

### 7.3. Kiểm tra Agent có nhận rồi có gửi được không

Xem `agent status` và logs của `trace-agent` trên đúng node vừa xử lý workload. Phân biệt:

1. Receiver chưa hoạt động hoặc không nhận được gì từ ứng dụng.
2. Receiver đã nhận nhưng có lỗi xử lý/giới hạn dữ liệu.
3. Agent có dữ liệu cần gửi nhưng gặp lỗi outbound, xác thực hoặc site.

Các messages/counters cụ thể có thể thay đổi theo Agent version. Ghi tên, giá trị và thời điểm thực tế trong hồ sơ thay vì dựa vào một dòng status được chép từ môi trường khác.

Datadog hướng dẫn tìm lỗi SDK–Agent trong tracer startup/debug logs của ứng dụng. [Tài liệu APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/).

Một health endpoint hoặc một lần đọc socket thành công không thay cho việc quan sát traces của request thật đi tới nơi cần đến.

### 7.4. Xem workload và service trên Datadog

Mở đúng site của organization. Chọn khoảng thời gian có nhóm request vừa chạy, `env:lab`, cluster `apm-k8s-lab` và namespace `apm-lab` ở các trang hỗ trợ những filters tương ứng.

Ở phần containers/Kubernetes, tìm workload và node của nó. Đối chiếu labels/tags, tình trạng container và số liệu tài nguyên có sẵn. Sự có mặt của metrics là bằng chứng của đường thu tương ứng, không phải một kiểm tra thay thế APM.

Trong APM, tìm `checkout-api` và `inventory-api`, kiểm tra môi trường và version. Nếu một service bị đặt tên theo image hoặc giá trị mặc định, kiểm tra tags/env thực tế trước khi tạo dashboard xoay quanh tên sai đó.

### 7.5. Mở một distributed trace đại diện

Bắt đầu từ service và khoảng request kiểm thử, rồi mở trace phù hợp. Cần thấy quan hệ gọi tương ứng:

```text
checkout-api inbound request
  └─ checkout-api HTTP client call
       └─ inventory-api inbound request
```

Tên operation/resource chính xác phụ thuộc tracer, plugin và phiên bản. Mục tiêu là cùng một trace có các spans đúng services, quan hệ parent/child hợp lý và HTTP status phù hợp, không phải ép UI giống hệt một ảnh minh họa.

Với route slow, xem đoạn chờ nằm ở lời gọi inventory và span server phía inventory. Với route error, đối chiếu HTTP 500 và cách spans được đánh dấu lỗi theo cấu hình tracer. Nếu việc gắn error khác kỳ vọng, kiểm tra quy tắc instrumentation trước khi kết luận lỗi đã biến mất.

Không cộng duration của mọi spans lồng nhau để tính tổng latency: các intervals có thể bao chứa hoặc chồng nhau. Dùng timeline và phạm vi span để xem phần thời gian nào đang cần giải thích.

Nếu chỉ có hai traces riêng rẽ, kiểm tra HTTP client/server instrumentation, propagation headers và khả năng proxy/gateway làm thay đổi headers trên đường đi. Chỉ nhìn thấy tên cả hai services chưa chứng minh trace context đã nối thành công.

## 8. Khắc phục theo chặng, tránh đổi nhiều thứ cùng lúc

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý theo bằng chứng |
| --- | --- | --- |
| Agent Pod Pending | Events, resources, taints/node selection | Điều chỉnh phạm vi/sizing phù hợp nodes được giám sát |
| Ứng dụng ImagePullBackOff | Tên image/digest, registry, quyền pull | Sửa artifact hoặc quyền kéo image của cluster |
| Pod lỗi mount | Host directory và node có Agent | Đối chiếu thứ tự triển khai và đường mount |
| App chạy, socket ENOENT | URL, mount, node, socket thực tế | Sửa chỗ không khớp; xác nhận Agent tạo socket |
| Socket permission denied | UID/GID/mode, security policy | Cấp quyền kết nối theo cách được môi trường hỗ trợ |
| App không thấy tracer | Dependency trong image và command | Build lại đúng artifact/preload rồi rollout |
| Có metrics, không có traces | Tracer → socket → Trace Agent | Kiểm tra riêng pipeline APM |
| Agent nhận nhưng UI chưa thấy | Site, API key, outbound và timeframe/filter | Giữ bằng chứng lỗi gửi và sửa đúng chặng |
| Có checkout, thiếu inventory | Traffic downstream, tracer của inventory và context | Xác minh call thật và cả hai phía instrument |
| CPU/OOM tăng sau thêm tracer | Requests/limits, restarts và mức tải | Đo overhead, điều chỉnh trong lab có đối chiếu |

### 8.1. ENOENT khác với ECONNREFUSED hoặc timeout

Một path không tồn tại thường hướng tới mount/socket setup. Một file còn hiện diện nhưng receiver không hoạt động là tình huống khác. Lỗi network ở chặng ứng dụng → inventory cũng khác lỗi tracer → Agent; code demo trả 502 không nói được chặng telemetry đang lỗi hay không.

Ghi nguyên loại lỗi đã rà nội dung, timestamp và process phát nó. Sửa một giả thuyết rồi tạo lại một nhóm request ngắn để xem bằng chứng thay đổi.

### 8.2. Đừng dùng `localhost` hoặc mở port để thử ngẫu nhiên

Bài cấu hình UDS, nên tracer cần URL `unix://...` đúng mount. Một biến `DD_AGENT_HOST` được thêm tùy ý không sửa được URL UDS sai nếu `DD_TRACE_AGENT_URL` vẫn có hiệu lực.

Trong cấu hình Node.js, `DD_TRACE_AGENT_URL` ghi đè host/port khi được đặt. [Tài liệu cấu hình Node.js SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/nodejs/).

Nếu chọn TCP thay UDS, cần thiết kế lại cả receiver và Pod configuration theo hướng dẫn của môi trường: địa chỉ Agent/node, port và đường mạng phải khớp. Đó là một phương thức kết nối khác, không phải thêm vài biến song song rồi chờ tracer tự chọn đúng.

### 8.3. Cluster dùng hạn chế riêng

GKE Autopilot, Fargate, Windows nodes, OpenShift hoặc môi trường dùng chính sách chặt có mô hình quyền/mount khác. Quay về hướng dẫn distribution và phương thức thu được hỗ trợ; bài Linux hostPath không chứng minh khả năng triển khai nguyên trạng trên các môi trường đó.

Nếu cần dùng Admission Controller/SSI, kiểm tra điều kiện, namespace mục tiêu, thư viện được inject và Pod đã được tạo lại hay chưa. Không giữ tracer cài tay trong image rồi mặc định việc inject bổ sung sẽ có hành vi giống bài này.

### 8.4. Debug có cửa sổ và kết thúc rõ

Khi cần debug, chỉ chọn service/instance liên quan, ghi mốc bắt đầu và cách trả cấu hình trước đó. Logs có thể chứa cấu hình, địa chỉ và nội dung cần rà; chỉ chia sẻ phần phục vụ câu hỏi hỗ trợ.

Sau khi thu đủ bằng chứng, tắt debug và kiểm tra lại workload. Không để mức thu cao vô thời hạn chỉ vì lab đã chạy được.

## 9. Thử rollout và thay đổi node một cách có kiểm soát

### 9.1. Xác minh lại sau khi thay Pod

Có thể scale checkout trong lab khi đủ tài nguyên:

```shell
kubectl scale deployment/checkout-api -n apm-lab --replicas=2
kubectl rollout status deployment/checkout-api -n apm-lab --timeout=180s
kubectl get pods -n apm-lab -o wide
```

Hai replicas không bảo đảm nằm ở hai nodes; kiểm tra placement thực tế. Không drain node dùng chung chỉ để hoàn thành bài. Nếu muốn kiểm tra đa node, lập kế hoạch placement trên cluster lab và xác minh Agent trên từng node được dùng.

Port-forward qua Service có thể gắn vào một Pod được chọn trong phiên hiện tại. Vì vậy, một nhóm curls qua port-forward chưa chứng minh mọi replica đã nhận traffic. Để xác minh từng replica, chọn Pod cụ thể cho phiên port-forward riêng hoặc dùng cách tạo traffic nội bộ đã được chuẩn bị cho lab.

Mỗi instance được kiểm tra cần cho thấy tags đúng, thấy socket của node của nó và có bằng chứng gửi traces. Nếu chỉ instance ở một node thất bại, tập trung cấu hình/Agent/security của node đó trước.

### 9.2. Phiên bản ứng dụng và rollback

Khi tạo image v2, đổi image/digest cùng labels version trên workload và Pod template. Environment của tracer lấy từ labels của Pod mới; kiểm tra `DD_VERSION` sau rollout, không suy từ tên tag của image.

Trước thay đổi, ghi revision:

```shell
kubectl rollout history deployment/checkout-api -n apm-lab
```

Nếu cần rollback lab, chọn đúng revision đã biết và kiểm tra cả application behavior lẫn telemetry sau rollback:

```shell
kubectl rollout undo deployment/checkout-api -n apm-lab --to-revision=<REVISION>
kubectl rollout status deployment/checkout-api -n apm-lab --timeout=180s
```

Không dùng rollback ứng dụng như cách sửa API key/site của Agent. Mỗi thay đổi thuộc một lớp quản lý và cần đối chiếu revision tương ứng.

## 10. Bằng chứng hoàn thành và quản lý phạm vi thu

### 10.1. Hồ sơ nghiệm thu của người học

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Đúng môi trường | Context, cluster name, namespaces và site đã xác nhận |
| Agent sẵn sàng | Workloads Agent khỏe trên những nodes thực tế chạy ứng dụng |
| Instrument đúng | Image/lockfile, preload, tags và URL receiver khớp |
| Traffic đúng | 200, slow 200 và demo 500 được ghi nhận theo route |
| Trace end-to-end | Một trace đại diện có cả checkout và inventory với quan hệ phù hợp |
| Tagging | Env/service/version đúng ở những nguồn đã quan sát |
| Định vị lỗi | Có thể phân biệt lỗi workload, SDK–Agent và Agent–intake |
| Tài nguyên | Ghi restarts, OOM hoặc giới hạn nếu gặp, không bỏ qua overhead |
| Dữ liệu/chi phí | Biết tính năng nào đã bật và không tăng mức thu ngoài mục tiêu |

Một mẫu ghi nhận ngắn:

```text
Context / cluster / site:
Chart và image versions:
Service names / env / version:
Pods và nodes đã kiểm tra:
Socket path / tracer URL:
Khoảng traffic, timezone và kết quả routes:
Trace đại diện và điều đã xác minh:
Metrics/workload đã quan sát:
Lỗi gặp phải, bằng chứng và thay đổi đã thử:
Giới hạn chưa kiểm tra:
Các cấu hình tạm đã khôi phục:
```

Không đưa Secrets, full environment hoặc raw diagnostic chưa rà vào bản bàn giao. Một đường link tới trace/dashboard cũng cần quyền truy cập phù hợp và phạm vi đã ghi rõ.

### 10.2. Không dùng trace detail làm sổ đếm request tuyệt đối

Sampling, retention, cửa sổ tìm kiếm và lựa chọn spans ảnh hưởng trace detail thấy trong Explorer. Dùng trace đại diện để giải thích đường call; khi cần RED tổng hợp, chọn nguồn thống kê có hợp đồng thu và phạm vi phù hợp.

Đừng tăng sampling lên mọi request hoặc bật thu mọi logs để sửa một lỗi mount socket. Trước hết làm cho pipeline đúng, sau đó chọn mức thu cần thiết cho câu hỏi vận hành.

### 10.3. Dọn lab theo đúng owner

Dừng vòng tạo traffic và terminal port-forward. Nếu namespace `apm-lab` chỉ chứa tài nguyên của bài và bạn đã xác minh điều đó, có thể xóa đúng manifests đã apply:

```shell
kubectl delete -n apm-lab -f workload.yaml
```

Chỉ gỡ release Agent khi đó là release riêng của lab, không đang phục vụ workloads khác:

```shell
helm uninstall dd-lab --namespace datadog-lab
```

Kiểm tra tài nguyên còn lại và quản lý Secret, image, namespace hoặc dữ liệu lưu trên Datadog theo vòng đời lab của đội. Không xóa toàn namespace hoặc CRDs dùng chung chỉ vì Helm release đã kết thúc. Việc gỡ Agent cũng không tự xóa dữ liệu đã gửi trước đó.

Một lần triển khai đạt mục tiêu khi bạn theo được một request từ ứng dụng qua receiver tới Datadog, giải thích được tags và vị trí các spans, đồng thời biết bằng chứng nào cần kiểm tra khi một chặng không hoạt động. Đó là cơ sở để mở rộng sang workloads thực tế với cấu hình và mức thu phù hợp.