# Triển khai ứng dụng Java bằng Deployment và Service nội bộ

Trong bài thực hành này, bạn sẽ tự tạo một ứng dụng HTTP nhỏ bằng **Java 21**, đóng gói thành container image, chạy **ba Pod** do một **Deployment** quản lý và truy cập chúng thông qua một **Service loại ClusterIP**. Bạn sẽ kiểm chứng từ nhiều góc độ: image có chạy được không, Kubernetes có giữ đúng số replica không, Service có tìm được các Pod Ready không, và chuyện gì xảy ra khi cập nhật cấu hình hoặc xóa thử một Pod?

Điểm quan trọng là không chỉ làm cho `kubectl apply` báo thành công. Bạn phải quan sát **trạng thái mong muốn** (`spec.replicas`), **trạng thái thực tế** (`availableReplicas`, Pod Ready, EndpointSlice), đường mạng **client trong cluster → Service → Pod**, cũng như cách Deployment tự khôi phục và rolling update. Mọi thay đổi đều được thực hiện trên **cluster lab**, không đòi hỏi public Ingress, LoadBalancer hay cơ sở dữ liệu bên ngoài.

## 1. Kết quả học tập và sản phẩm cuối cùng

Sau khi hoàn thành, bạn có thể:

1. Biên dịch một ứng dụng Java HTTP không cần framework ngoài, cung cấp endpoint nghiệp vụ và health checks.
2. Xây dựng image nhiều giai đoạn với JDK ở bước biên dịch, JRE ở bước chạy; thực thi ứng dụng bằng user không có quyền root.
3. Viết manifest Kubernetes gồm Namespace, ConfigMap, Deployment và Service nội bộ.
4. Giải thích quan hệ giữa `Deployment`, `ReplicaSet`, `Pod`, readiness/liveness/startup probes và container resource requests/limits.
5. Chứng minh `Service.type: ClusterIP` chọn đúng Pod thông qua labels và EndpointSlice, và phân biệt truy cập nội bộ với port-forward để kiểm thử.
6. Thực hiện scale, cập nhật Pod template, xem rollout history và rollback có kiểm soát.
7. Chẩn đoán `ImagePullBackOff`, Pod Pending, `CrashLoopBackOff`, readiness thất bại và Service không có endpoint.
8. Dọn dẹp an toàn sau lab mà không xóa tài nguyên dùng chung.

**Đầu ra mong đợi** là một thư mục chứa mã Java, Dockerfile và các manifest có thể render/apply độc lập, cùng bằng chứng rằng ứng dụng trả kết quả qua Service nội bộ. Lab được xây dựng có thể chạy với **kind + Docker** hoặc một Kubernetes cluster khác có khả năng truy cập image.

## 2. Sơ đồ kiến trúc bạn sẽ triển khai

```mermaid
flowchart TD
    Client["Pod kiểm thử HTTP<br/>trong namespace java-lab"] --> DNS["CoreDNS<br/>java-http.java-lab.svc"]
    DNS --> SVC["Service/java-http<br/>ClusterIP:80"]
    SVC --> ES["EndpointSlice<br/>các endpoint Ready"]
    subgraph Cluster["Kubernetes cluster"]
        CM["ConfigMap/java-http-config"]
        DEP["Deployment/java-http<br/>replicas: 3"]
        DEP --> RS["ReplicaSet"]
        RS --> P1["Pod Java 1<br/>container:8080"]
        RS --> P2["Pod Java 2<br/>container:8080"]
        RS --> P3["Pod Java 3<br/>container:8080"]
        CM -.-> P1
        CM -.-> P2
        CM -.-> P3
        ES --> P1
        ES --> P2
        ES --> P3
    end
```

Client trong cluster gọi **Service DNS**. Service có một địa chỉ ClusterIP và `port: 80`, nhưng ứng dụng Java nghe cổng `8080` trong container. Trường `targetPort` ánh xạ giữa hai cổng. Service không trực tiếp quản lý số replica; **Deployment** quản lý Pod, còn Service chọn Pod bằng **label selector**.

Trong bài:

| Thành phần | Giá trị mẫu | Mục đích |
|---|---|---|
 Namespace | `java-lab` | Cô lập tài nguyên thực hành |
 Java | JDK/JRE 21 | Biên dịch và chạy HTTP server |
 Image | `java-http-demo:v1` | Image local để nạp vào kind |
 Deployment | `java-http` | Duy trì ba Pod Java |
 Pod label | `app: java-http` | Liên kết Deployment và Service |
 ConfigMap | `java-http-config` | Cung cấp câu chào qua biến môi trường |
 Container port | `8080` / tên `http` | Cổng ứng dụng lắng nghe |
 ClusterIP Service | `java-http`, port `80` | Điểm truy cập ổn định trong cluster |
 Health endpoints | `/health/live`, `/health/ready` | Probes cho kubelet |
 API demo | `/api/hello` | Quan sát version và Pod đang xử lý |

**Phạm vi chủ động giới hạn:** Không có database, PVC, public Ingress, HPA hoặc quyền cluster-admin dành cho ứng dụng. Chúng là các hướng mở rộng ở cuối bài, không phải điều kiện bắt buộc để hoàn thành lab.

## 3. Yêu cầu trước khi bắt đầu

Bạn cần một môi trường lab với:

- **JDK 21** nếu muốn chạy Java trực tiếp trên máy; nếu chỉ build qua Docker, bước compile sẽ dùng JDK trong build stage.
- **Docker** và Docker daemon hoạt động để build image. Có thể dùng công cụ container tương đương nếu cluster hỗ trợ, nhưng câu lệnh mẫu dùng Docker.
- **kubectl** tương thích với Kubernetes API Server theo version skew được hỗ trợ.
- **kind** nếu tự tạo cluster trên máy. Nếu đã có cluster thử nghiệm, bỏ qua bước tạo kind và đảm bảo cluster kéo được image từ registry.
- Quyền tạo Namespace, ConfigMap, Deployment, Service và Pod trong môi trường học tập.
- Kết nối tải base images `eclipse-temurin:21-jdk` / `eclipse-temurin:21-jre` và image kiểm thử `curlimages/curl`, hoặc image mirror được tổ chức cho phép.

Các kiểm tra ban đầu (chỉ đọc):

```bash
java -version
docker version
kubectl version --client
kind version
kubectl config get-contexts
```

Nếu không có lệnh `kind`, bạn vẫn có thể làm lab trên cluster Kubernetes sẵn có; điều chỉnh phần **đưa image vào cluster** ở mục 7. Không tự ý triển khai lên cluster sản xuất chỉ vì `kubectl config current-context` đang trỏ tới đó.

### Tránh thao tác nhầm context

```bash
kubectl config current-context
```

Trước mỗi lệnh thay đổi trạng thái, xác nhận context và namespace. Các ví dụ sử dụng tên **`java-lab`** và image **`java-http-demo:v1`**; nếu tổ chức có quy ước trùng tên, chọn tên lab riêng và cập nhật đồng bộ mọi tham chiếu.

## 4. Cấu trúc thư mục lab

Tạo cấu trúc sau trên máy phát triển:

```text
java-k8s-lab/
├── Main.java
├── Dockerfile
├── .dockerignore
└── k8s/
    ├── 01-namespace.yaml
    └── 02-app.yaml
```

Ở phần sau, mọi lệnh `docker build` và `kubectl apply -f k8s/...` giả định bạn đang đứng trong thư mục **`java-k8s-lab/`**. Nếu chạy từ thư mục khác, phải điều chỉnh đường dẫn.

Mã Java dùng `com.sun.net.httpserver.HttpServer` thuộc JDK, không cần Spring Boot, Maven hay thư viện tải từ bên thứ ba. Điều đó giúp làm rõ cơ chế Kubernetes mà không bị phân tán vào framework. Khi chuyển sang Spring Boot hoặc Quarkus, cách triển khai Deployment và Service về cơ bản tương tự, nhưng đường health check, image và yêu cầu tài nguyên phải được thay theo ứng dụng thật.

## 5. Viết ứng dụng Java 21

Tạo tệp `Main.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class Main {
    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void respond(HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(data);
        }
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(env("PORT", "8080"));
        String version = env("APP_VERSION", "v1");
        String greeting = env("APP_GREETING", "Xin chao");
        String podName = env("POD_NAME", "local");

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", port), 0);

        server.createContext("/health/live",
                exchange -> respond(exchange, 200, "live\n"));
        server.createContext("/health/ready",
                exchange -> respond(exchange, 200, "ready\n"));
        server.createContext("/api/hello", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                respond(exchange, 405, "Only GET is supported\n");
                return;
            }
            respond(exchange, 200,
                    greeting + " | version=" + version
                            + " | pod=" + podName + "\n");
        });

        ExecutorService workers = Executors.newFixedThreadPool(4);
        server.setExecutor(workers);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(1);
            workers.shutdown();
        }));

        server.start();
        System.out.println("Java HTTP server listening on port " + port);
    }
}
```

### Các điểm kỹ thuật cần hiểu

- `HttpServer` bind `0.0.0.0`, không chỉ `127.0.0.1`. Nếu chỉ nghe loopback, Pod khác hoặc Service có thể không kết nối được tới Pod IP.
- `PORT` được đọc từ environment và mặc định `8080`. Cổng này phải khớp với `containerPort`, `targetPort` và health probes.
- `/api/hello` trả câu chào, phiên bản cấu hình và tên Pod, giúp phân biệt request đang được xử lý ở đâu.
- `POD_NAME` do Kubernetes Downward API truyền vào qua manifest; app không phải gọi Kubernetes API để biết tên Pod.
- `/health/live` và `/health/ready` đang trả 200 khi process HTTP server có thể đáp ứng. Chúng **chưa kiểm tra database hoặc dependency** vì lab không có dependency ngoài.
- Shutdown hook dừng HTTP server và thread pool khi JVM nhận tín hiệu kết thúc thông thường. Production app cần thêm quan tâm đến kết nối đang xử lý, draining và shutdown timeout.

**Giới hạn của demo:** Liveness và readiness đều đơn giản, không có graceful readiness drain, JSON serialization, xác thực hoặc observability nâng cao. Không dùng mã HTTP server này như template ứng dụng production có dữ liệu nhạy cảm.

### Chạy trực tiếp bằng JDK (tùy chọn)

```bash
javac --release 21 Main.java
java Main
```

Ở terminal khác:

```bash
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/health/live
curl -fsS http://127.0.0.1:8080/health/ready
```

Kết quả ví dụ:

```text
Xin chao | version=v1 | pod=local
live
ready
```

Kết thúc tiến trình Java bằng `Ctrl+C` trước khi chạy container dùng cùng cổng. Nếu câu lệnh compile báo không thấy module `jdk.httpserver`, hãy kiểm tra đang sử dụng **bản JDK đầy đủ có module HTTP server**, thay vì một runtime Java đã được jlink cắt giảm.

## 6. Đóng gói ứng dụng vào container image

Tạo `Dockerfile`:

```dockerfile
# Stage 1: biên dịch với JDK 21.
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY Main.java .
RUN mkdir -p /out && javac --release 21 -d /out Main.java

# Stage 2: runtime chỉ dùng JRE 21.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /out/Main.class /app/Main.class

# User ID/GID không đặc quyền; container chỉ nghe cổng 8080.
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-cp", "/app", "Main"]
```

Tạo `.dockerignore` để tránh đưa file không cần thiết vào build context:

```text
.git/
.idea/
*.class
k8s/
README*
```

Image được build từ JDK nhưng chạy bằng JRE để giảm thành phần runtime so với việc dùng nguyên image JDK. Đây là minh họa về **multi-stage build**, không phải chứng nhận image đã an toàn: trong production cần pin **image digest**, kiểm soát nguồn base image, quét lỗ hổng, áp dụng SBOM và chính sách ký/xác minh image phù hợp.

Chạy:

```bash
docker build -t java-http-demo:v1 .
docker image ls java-http-demo
```

Thử container trên máy (không liên quan Kubernetes):

```bash
docker run --rm -p 8080:8080 \
  -e APP_VERSION=v1 \
  -e APP_GREETING="Chao tu Docker" \
  java-http-demo:v1
```

Ở terminal khác:

```bash
curl -fsS http://127.0.0.1:8080/api/hello
```

Kỳ vọng nhận `Chao tu Docker | version=v1 | pod=local`. Nếu container không chạy, xử lý lỗi Java/image/port **trước** khi triển khai Kubernetes. Dừng container bằng `Ctrl+C`.

## 7. Tạo cluster thử nghiệm và đưa image vào Node

### Lựa chọn A — kind trên máy cá nhân

Nếu chưa có cluster riêng cho lab, có thể tạo kind:

```bash
kind create cluster --name java-demo --wait 120s

# Xác minh context, Node và quyền trước khi apply.
kubectl config current-context
kubectl get nodes -o wide
```

Context thường được tạo với tên `kind-java-demo`. Nếu đã có cluster tên `java-demo`, không tự tạo trùng; xác minh cluster hiện có thuộc quyền sở hữu của bạn. Không dùng `kind delete cluster` trên cluster không phải do bạn tạo.

Đưa image local vừa build vào Node kind:

```bash
kind load docker-image java-http-demo:v1 --name java-demo
```

Lúc này kubelet của kind có thể tìm thấy image theo tag `java-http-demo:v1` nếu image đã được load đúng vào các Node liên quan. `imagePullPolicy: IfNotPresent` trong Deployment sẽ ưu tiên image có sẵn, thay vì luôn cố kéo từ registry không có image này.

### Lựa chọn B — cluster Kubernetes khác

Với managed cluster hoặc cluster remote, lệnh `docker build` trên laptop **không làm image xuất hiện trên Node**. Cần tag/push image tới registry mà các Node được phép pull, ví dụ:

```bash
# Ví dụ tên registry placeholder; không copy nguyên vào production.
docker tag java-http-demo:v1 registry.example.com/team/java-http-demo:v1
docker push registry.example.com/team/java-http-demo:v1
```

Sau đó sửa `spec.template.spec.containers[].image` trong Deployment thành tag/digest hợp lệ và cấu hình `imagePullSecrets` hoặc workload identity nếu registry riêng yêu cầu. Với production, nên pin image theo digest để tránh một tag bị gán lại nội dung khác.

**Không đặt `imagePullPolicy: Never` theo thói quen**: điều đó làm Pod thất bại trên Node không có image, đặc biệt khi autoscaler thêm Node mới. Ở lab kind, `IfNotPresent` là lựa chọn phù hợp khi image đã được nạp.

## 8. Tạo Namespace cho lab

Tệp `k8s/01-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: java-lab
  labels:
    app.kubernetes.io/part-of: java-k8s-hands-on
```

Tạo namespace trước để phân biệt rõ tài nguyên học tập:

```bash
kubectl apply -f k8s/01-namespace.yaml
kubectl get namespace java-lab
```

Namespace giúp nhóm tài nguyên, quota, policy và RBAC theo phạm vi, nhưng **không phải** ranh giới bảo mật tuyệt đối của mạng/runtime nếu cluster không có chính sách bổ sung. Lab sẽ đặt `metadata.namespace: java-lab` rõ ràng cho ConfigMap, Deployment và Service.

## 9. Tạo manifest ConfigMap, Deployment và Service

Tạo tệp `k8s/02-app.yaml` chứa **ba YAML documents** ngăn cách bằng `---`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: java-http-config
  namespace: java-lab
  labels:
    app: java-http
data:
  APP_GREETING: "Xin chao tu Java tren Kubernetes"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-http
  namespace: java-lab
  labels:
    app: java-http
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: java-http
  template:
    metadata:
      labels:
        app: java-http
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: java-http
          image: java-http-demo:v1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          env:
            - name: PORT
              value: "8080"
            - name: APP_VERSION
              value: "v1"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: APP_GREETING
              valueFrom:
                configMapKeyRef:
                  name: java-http-config
                  key: APP_GREETING
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "384Mi"
          startupProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: java-http
  namespace: java-lab
  labels:
    app: java-http
spec:
  type: ClusterIP
  selector:
    app: java-http
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Đây là một ví dụ có thể triển khai ở cluster hỗ trợ các tính năng Kubernetes phổ biến. Nếu môi trường có chính sách Pod Security, quota, admission hoặc quy định image riêng, manifest có thể cần điều chỉnh theo chính sách thực tế.

### Đọc các trường trong Deployment

| Trường | Ý nghĩa và tác động |
|---|---|
 `replicas: 3` | Desired state: Deployment muốn ba Pod thích hợp |
 `selector.matchLabels.app` | Controller chọn Pod/ReplicaSet thuộc Deployment; nên giữ ổn định, vì selector Deployment phần lớn không thể cập nhật tại chỗ |
 `template.metadata.labels.app` | Label thật trên Pod; phải khớp với Deployment selector và Service selector |
 `image` | Image Java đã build và load/push, tag `v1` phải tồn tại đúng registry/Node |
 `requests` | Cơ sở để scheduler chọn Node có tài nguyên phù hợp |
 `limits` | Giới hạn tài nguyên container; memory limit quá thấp có thể gây OOMKilled |
 `startupProbe` | Cho ứng dụng thời gian khởi động trước khi liveness/readiness probe được thực hiện theo cơ chế startup probe |
 `readinessProbe` | Pod chỉ trở thành endpoint sẵn sàng khi HTTP `/health/ready` thành công và các điều kiện khác đạt |
 `livenessProbe` | Kubelet có thể khởi động lại container khi probe thất bại kéo dài |
 `runAsNonRoot` / `capabilities.drop` | Giảm quyền của process; không làm ứng dụng cần quyền cluster-admin |
 `automountServiceAccountToken: false` | Không tự mount token API vào Pod vì ứng dụng không cần gọi Kubernetes API |
 `readOnlyRootFilesystem: true` | Không cho ghi vào filesystem image; `emptyDir` ở `/tmp` làm chỗ ghi tạm khi cần |

**Resource requests/limits trong lab** là điểm bắt đầu để thử scheduling, không phải số đo tải production. Khi chạy Java framework lớn, heap, metaspace, native memory và overhead phải được đo rồi điều chỉnh. Môi trường Node quá nhỏ có thể cần thay requests/limits sau khi kiểm tra năng lực.

### Vì sao Service dùng targetPort là tên?

Service khai báo:

```yaml
ports:
  - name: http
    port: 80
    targetPort: http
```

Trong Pod, container khai báo `name: http`, `containerPort: 8080`. Kubernetes ánh xạ **Service port 80 → container port tên http (8080)**. Nếu viết `targetPort: 8080` cũng có thể hoạt động, nhưng đặt tên cổng giúp đồng nhất khi port number thay đổi giữa các Pod version.

`containerPort` là metadata hữu ích về cổng mà ứng dụng dùng; nó không tự làm process Java mở cổng. Chính dòng `HttpServer.create(... port)` khiến Java lắng nghe 8080. Đổi `containerPort` mà quên đổi `PORT` hoặc Service target có thể làm probe/network thất bại.

### Vì sao Service không có NodePort hay Ingress?

`type: ClusterIP` tạo endpoint **trong mạng cluster**, không tự xuất bản cổng ra internet. Nó phù hợp cho microservice nội bộ như API, worker backend hoặc service được một gateway khác trong cluster gọi. Truy cập từ bên ngoài trong lab qua `kubectl port-forward` là một đường hầm phục vụ kiểm thử, **không** biến Service thành LoadBalancer công khai.

## 10. Kiểm tra manifest và triển khai

Trước khi tạo tài nguyên, xác minh context, Namespace và trạng thái image:

```bash
kubectl config current-context
kubectl get namespace java-lab
docker image ls java-http-demo
```

Với kind, kiểm tra bạn đã chạy `kind load docker-image` đúng tên cluster. Với remote cluster, đảm bảo `image` trong YAML được sửa thành đường dẫn registry đã push.

Thử server-side dry-run để kiểm tra schema/admission phù hợp:

```bash
kubectl apply --dry-run=server -f k8s/02-app.yaml
```

Sau khi không có lỗi:

```bash
kubectl apply -f k8s/02-app.yaml

kubectl -n java-lab rollout status \
  deployment/java-http --timeout=180s
```

Kết quả mong đợi gần giống:

```text
configmap/java-http-config created
deployment.apps/java-http created
service/java-http created
deployment "java-http" successfully rolled out
```

Nếu object đã tồn tại, `kubectl apply` có thể báo `configured` hoặc `unchanged` thay vì `created`. Đây là hành vi bình thường của **declarative apply**: lệnh đưa tài nguyên về trạng thái tương ứng manifest, không bắt buộc tạo lại từ đầu.

## 11. Xác minh Deployment đã đạt desired state

Chạy:

```bash
kubectl -n java-lab get deployment java-http -o wide
kubectl -n java-lab get replicasets -l app=java-http
kubectl -n java-lab get pods -l app=java-http -o wide
kubectl -n java-lab describe deployment java-http
```

Khi mọi Pod đã ổn định:

```text
NAME        READY   UP-TO-DATE   AVAILABLE   AGE
java-http   3/3     3            3           ...
```

Ý nghĩa:

- `READY 3/3`: ba replica mong muốn đang đáp ứng điều kiện Ready.
- `UP-TO-DATE 3`: ba replica thuộc Pod template mới nhất.
- `AVAILABLE 3`: ba Pod đạt tiêu chí availability của Deployment.
- `age` không phải thời gian phản hồi ứng dụng.

Số Pod có thể **tạm lớn hơn ba** trong một rolling update vì `maxSurge: 1`, hoặc nhỏ hơn ba khi cluster thiếu tài nguyên hay Pod chưa Ready. Đừng kết luận lỗi từ một ảnh chụp giữa rollout; xem trạng thái controller và Events.

### Đọc field theo JSONPath

```bash
kubectl -n java-lab get deployment java-http \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'
```

Trong giai đoạn chưa có Pod Ready, một số trường `status.*Replicas` có thể trống. Đó là tín hiệu cần đọc chi tiết, không phải bằng chứng ứng dụng đã đạt desired state.

## 12. Kiểm tra Service, EndpointSlice và label selector

Một Service khỏe cần:

1. Service có `selector` thực sự khớp với **labels của Pod**.
2. Có Pod đã được tạo, còn tồn tại và đạt điều kiện Ready.
3. EndpointSlice có địa chỉ Pod/port tương ứng.
4. Đường mạng và DNS trong cluster không bị chính sách chặn.
5. Process bên trong container nghe đúng `targetPort`.

Kiểm tra:

```bash
kubectl -n java-lab get service java-http -o wide
kubectl -n java-lab describe service java-http
kubectl -n java-lab get pods -l app=java-http --show-labels

# EndpointSlice là API phổ biến hiện nay để quan sát backend Service.
kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http

kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http -o yaml
```

Kỳ vọng Service có **ClusterIP** và port `80/TCP`; EndpointSlice phản ánh các Pod của ứng dụng. Nếu một Pod chưa Ready, EndpointSlice có thể vẫn liệt kê endpoint với `conditions.ready: false`, và đường cân bằng tải thông thường sẽ tránh chọn endpoint chưa sẵn sàng. Cần kiểm tra cả địa chỉ và điều kiện Ready, không chỉ đếm số dòng.

### Cơ chế selector

```mermaid
flowchart LR
    SVC["Service/java-http<br/>selector: app=java-http"] -->|match labels| P1["Pod A<br/>app=java-http"]
    SVC -->|match labels| P2["Pod B<br/>app=java-http"]
    SVC -->|match labels| P3["Pod C<br/>app=java-http"]
    SVC -.- X["Pod khác<br/>app=worker"]
```

Service **không chọn Deployment theo tên**. Nó chọn các Pod khớp label selector, kể cả Pod được tạo bởi controller khác nếu dùng chung nhãn. Vì vậy trong production nên dùng bộ label đủ đặc hiệu, bảo đảm selector Service không vô tình chọn Pod của phiên bản hoặc ứng dụng không liên quan.

## 13. Gửi HTTP request từ một Pod trong cluster

Đây là phần chứng minh Service thực sự hoạt động **nội bộ**. Từ một Pod HTTP client trong namespace `java-lab`, gọi:

```text
http://java-http.java-lab.svc:80/api/hello
```

Kubernetes DNS thường giải tên Service từ trong cluster. Tên đầy đủ có thể là `java-http.java-lab.svc.cluster.local`, nhưng **cluster domain không bắt buộc luôn là `cluster.local`**, nên dùng tên ngắn `java-http.java-lab.svc` cho bài lab.

Ví dụ tạo một Pod kiểm thử tạm thời bằng image `curlimages/curl`:

```bash
kubectl -n java-lab run curl-check \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --rm -i --command -- \
  curl -fsS --max-time 10 \
  http://java-http.java-lab.svc:80/api/hello
```

Khi thành công, đầu ra có dạng:

```text
Xin chao tu Java tren Kubernetes | version=v1 | pod=java-http-...-...
```

`--rm` dọn Pod kiểm thử khi lệnh kết thúc theo cơ chế `kubectl run`; nếu phiên kết nối bị ngắt bất thường, kiểm tra và dọn `Pod/curl-check` trước khi chạy lại. Trong môi trường hạn chế registry, có thể cần một image client nội bộ được tổ chức cho phép. Nếu Pod client không được cấp quyền tạo, nhờ môi trường lab cấp quyền phù hợp thay vì nâng quyền lên cluster-admin.

### Kiểm tra kết nối nhiều lần

Bạn có thể cho client gọi nhiều request trong cùng một Pod:

```bash
kubectl -n java-lab run curl-loop \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --rm -i --command -- \
  sh -c 'for i in 1 2 3 4 5; do curl -fsS --max-time 5 http://java-http.java-lab.svc/api/hello; done'
```

Bạn **có thể** thấy tên Pod khác nhau qua các lần gọi, nhưng **không được xem đó là tiêu chí bắt buộc**: phân phối endpoint phụ thuộc cơ chế Service, kết nối TCP/HTTP keep-alive, session affinity và đường mạng. Cần dùng EndpointSlice, Pod Ready và quan sát request để đánh giá routing; không suy luận rằng Service “hỏng” chỉ vì vài request liên tiếp vào cùng một Pod.

## 14. Port-forward chỉ để kiểm thử từ máy phát triển

Service ClusterIP không cung cấp public IP. Khi muốn xem response từ laptop, dùng port-forward:

```bash
kubectl -n java-lab port-forward service/java-http 8080:80
```

Trong terminal khác:

```bash
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/health/ready
```

**Lưu ý quan trọng:** `kubectl port-forward service/java-http` thường chọn một Pod phù hợp để thiết lập tunnel, **không phải phép kiểm thử cơ chế load balancing ClusterIP**. Nó cũng yêu cầu phiên `kubectl` đang chạy và kết nối tới API Server. Dừng bằng `Ctrl+C`. Nếu cổng 8080 trên máy đã bị chiếm, dùng ví dụ `18080:80` và truy cập `localhost:18080`.

Không triển khai Ingress/LoadBalancer chỉ để thử Service nội bộ; như vậy sẽ mở thêm đường mạng và chi phí ngoài phạm vi bài.

## 15. Thực hành mở rộng số replica

Deployment là controller giữ số Pod theo **desired state**. Để thử cơ chế mở rộng, tăng tạm lên bốn replica:

```bash
kubectl -n java-lab scale deployment/java-http --replicas=4
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
kubectl -n java-lab get deployment java-http
kubectl -n java-lab get pods -l app=java-http -o wide
```

Quan sát `4/4` Ready nếu Node đủ capacity. Nếu Pod thứ tư Pending, đọc Events để biết có thiếu CPU/memory, quota, node affinity hay lỗi image không. **Không mặc định tăng quota hoặc xóa Pod khác** để ép bài lab thành công.

### Imperative scale và declarative state

Trong `k8s/02-app.yaml`, `replicas` vẫn là **3**. Lệnh `kubectl scale --replicas=4` thay đổi live state trên API, nhưng không sửa file manifest. Lần `kubectl apply -f k8s/02-app.yaml` hoặc reconcile GitOps sau đó có thể đưa replicas trở lại 3, tùy ownership và cơ chế apply.

Đưa lab về trạng thái ban đầu:

```bash
kubectl -n java-lab scale deployment/java-http --replicas=3
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
```

Trong vận hành dài hạn, sửa nguồn manifest/GitOps để thay đổi desired replicas một cách có kiểm soát. HPA (nếu dùng) lại điều chỉnh `scale` dựa trên metric, nên cần tránh nhiều hệ thống cùng cố ghi replica count trái ngược nhau.

## 16. Thực hành khả năng tự khôi phục của Deployment

Deployment/ReplicaSet controller liên tục đối chiếu số Pod mong muốn và số Pod hiện có. Nếu một Pod được xóa, controller có thể tạo Pod khác để bù.

**Chỉ làm trong namespace lab** và chỉ chọn Pod có label `app=java-http`:

```bash
kubectl -n java-lab get pods -l app=java-http
```

Chọn chính xác tên một Pod mà bạn sở hữu:

```bash
# Thay <pod-name> bằng một tên thật từ kết quả lệnh phía trên.
kubectl -n java-lab delete pod <pod-name>
```

Quan sát:

```bash
kubectl -n java-lab get pods -l app=java-http -w
```

Dừng watch bằng `Ctrl+C`; sau đó:

```bash
kubectl -n java-lab get deployment java-http
kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http
```

Kỳ vọng một Pod mới được tạo để trở lại ba replica Ready sau thời gian khởi động. Trong khoảng Pod mới chưa Ready, Service chỉ định tuyến tới những endpoint đáp ứng readiness. Nếu cluster chỉ có một Node, bài lab chứng minh **khôi phục Pod**, **không chứng minh high availability khi Node hoặc AZ mất**. Muốn kiểm tra failure domain cần nhiều Node/zone, topology spread và năng lực dự phòng.

## 17. Thực hành rolling update bằng thay đổi Pod template

Trong tệp `k8s/02-app.yaml`, sửa:

```yaml
# Trích đoạn env trong Deployment.
- name: APP_VERSION
  value: "v2"
```

**Chỉ** sửa giá trị `APP_VERSION` từ `v1` sang `v2` ở Deployment, không đổi name/selector của Deployment hoặc Service. App đọc environment khi process khởi động, nên Pod mới sẽ trả `version=v2`.

Xem diff rồi apply:

```bash
kubectl diff -f k8s/02-app.yaml
kubectl apply -f k8s/02-app.yaml
kubectl -n java-lab rollout status deployment/java-http --timeout=180s

kubectl -n java-lab rollout history deployment/java-http
kubectl -n java-lab get replicasets -l app=java-http
```

Khi dùng `kubectl diff`, exit code **1** có thể chỉ nghĩa là có diff, không phải lỗi thực thi. Cần xem nội dung diff và xử lý exit code đúng trong pipeline CI.

### Điều gì xảy ra bên trong?

```mermaid
sequenceDiagram
    participant Dev as Người vận hành / GitOps
    participant API as Kubernetes API
    participant Deploy as Deployment controller
    participant RS as ReplicaSets
    participant Svc as Service / EndpointSlice
    Dev->>API: Apply Deployment APP_VERSION=v2
    API-->>Deploy: Pod template thế hệ mới
    Deploy->>RS: Tạo ReplicaSet v2, scale theo strategy
    RS-->>Svc: Pod v2 Ready trở thành endpoint
    Deploy->>RS: Giảm replica cũ theo readiness
    Svc-->>Dev: Service vẫn có endpoint Ready
```

Với `maxSurge: 1`, Deployment có thể tạm tạo **tối đa một Pod trên số replica mong muốn** trong quá trình rollout; với `maxUnavailable: 1`, có thể chấp nhận thiếu tạm một Pod Available. Đó là ràng buộc điều phối rollout, **không phải bảo đảm tuyệt đối request không lỗi**: readiness có thể quá đơn giản, app đang xử lý request dài, Node không đủ tài nguyên hoặc dependency khác hỏng.

Gọi lại Service từ Pod curl hoặc port-forward để quan sát `version=v2`. Trong thời gian rolling update, có thể thấy cả v1 và v2 tùy endpoint đang Ready; sau khi rollout hoàn tất, những Pod thuộc template mới sẽ trả v2.

### Quay lại phiên bản trước

Nếu chỉ thay Pod template và revision trước còn trong lịch sử:

```bash
kubectl -n java-lab rollout undo deployment/java-http
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
```

Điều này đưa live Deployment Pod template về revision trước. **File `k8s/02-app.yaml` vẫn chứa `APP_VERSION: "v2"`**, nên phải sửa lại thành v1 hoặc cập nhật Git để nguồn khai báo khớp với trạng thái mong muốn; nếu không, lần apply tiếp theo có thể đưa v2 trở lại.

`rollout undo` không khôi phục được dữ liệu database, ConfigMap/Secret đã xóa hay tài nguyên ngoài Deployment. Đừng dùng nó như cơ chế disaster recovery tổng quát.

## 18. Thực hành cập nhật ConfigMap và quan sát giới hạn env var

Đổi:

```yaml
data:
  APP_GREETING: "Cau chao moi"
```

trong ConfigMap của `k8s/02-app.yaml`, rồi apply:

```bash
kubectl apply -f k8s/02-app.yaml
kubectl -n java-lab get configmap java-http-config -o yaml
```

**Điểm cần quan sát:** ConfigMap đổi `data` nhưng Pod đã chạy có `APP_GREETING` lấy qua **environment variable**, nên tiến trình Java cũ **không tự nhận giá trị mới**. Nếu Deployment Pod template không đổi, rollout không nhất thiết xảy ra.

Trong lab, để kiểm chứng Pod mới nhận ConfigMap đã cập nhật, có thể tạo rollout có chủ đích:

```bash
kubectl -n java-lab rollout restart deployment/java-http
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
```

Gọi `/api/hello` để thấy `Cau chao moi`. Tuy nhiên, `rollout restart` là thao tác thay đổi live object; một hệ GitOps có thể xử lý annotations/field ownership khác nhau. Trong production, nên thiết kế **checksum/config hash vào Pod template**, generator có tên hash hoặc controller reload rõ ràng để nguồn Git giải thích được lý do restart.

**So sánh:** Khi ConfigMap được mount qua volume thông thường, kubelet có thể cập nhật file sau một khoảng thời gian, nhưng ứng dụng vẫn phải đọc lại file. Khi mount bằng `subPath`, cập nhật tự động theo cơ chế ConfigMap volume thông thường không xảy ra. Khi dùng env var, cần Pod mới.

## 19. Readiness, liveness và startup probes khác nhau thế nào?

| Probe | Khi thất bại | Vai trò trong lab |
|---|---|---|
 **Startup** | Trong giai đoạn chờ startup, kubelet chưa dùng liveness/readiness; nếu vượt ngưỡng thất bại, container có thể bị restart | Cho ứng dụng Java thời gian khởi động hợp lý |
 **Readiness** | Pod không còn được xem là endpoint sẵn sàng để Service định tuyến theo điều kiện Ready | Ngăn gửi request tới app chưa sẵn sàng |
 **Liveness** | Nếu thất bại đủ số lần, kubelet có thể restart container | Phát hiện tiến trình không còn đáp ứng theo phép thử đã thiết kế |

Với lab hiện tại, `/health/ready` luôn trả 200 nếu HTTP server còn hoạt động. Với ứng dụng có database hoặc queue, readiness thường cần kiểm tra điều kiện sẵn sàng **thực sự ảnh hưởng khả năng phục vụ**, nhưng cũng tránh probe quá nặng hoặc làm bão request tới dependency. Liveness không nên dùng để restart cả ứng dụng chỉ vì một dịch vụ ngoài tạm chậm.

Probe cần cấu hình đồng bộ giữa **HTTP path**, **named port**, **thời gian khởi động** và giới hạn tài nguyên. Nếu `readinessProbe.path` sai, Pod có thể Running nhưng `0/1 Ready`; Service thiếu endpoint Ready dù Java đang lắng nghe ở cổng khác.

## 20. Security, RBAC và ServiceAccount trong lab

Ứng dụng HTTP này **không gọi Kubernetes API**. Manifest đặt `automountServiceAccountToken: false` để không tự đưa token API vào filesystem container. Nó chạy UID/GID 10001, hạn chế capabilities, không cho privilege escalation, dùng seccomp RuntimeDefault và root filesystem read-only.

Những biện pháp này giảm rủi ro, nhưng không thay thế:

- Kiểm soát nguồn và digest của image, quét lỗ hổng và chu kỳ vá base image.
- NetworkPolicy để hạn chế nguồn kết nối nếu namespace/cluster yêu cầu.
- TLS/mTLS hoặc authentication khi một Service nội bộ mang dữ liệu nhạy cảm.
- RBAC tối thiểu cho người/CI áp dụng Namespace, ConfigMap, Deployment và Service.
- ResourceQuota/LimitRange, Pod Security Admission và audit/change management của môi trường.
- Không lưu mật khẩu/API token trong ConfigMap: dùng Secret và kho bảo mật phù hợp.

**Service ClusterIP không có nghĩa “chỉ Pod của ứng dụng này gọi được”**: nhiều Pod khác trong cluster có thể kết nối nếu mạng/chính sách cho phép. Một API nội bộ nhạy cảm vẫn cần ranh giới mạng và xác thực phù hợp.

### Những quyền người học cần

Nếu namespace `java-lab` đã được quản trị viên tạo, người học có thể chỉ cần quyền namespaced để quản lý `configmaps`, `deployments`, `services` và `pods` trong namespace đó. Quyền tạo Namespace là quyền cấp cluster và không phải mặc định ai cũng có.

```bash
kubectl auth can-i create namespace
kubectl auth can-i create deployments.apps -n java-lab
kubectl auth can-i create services -n java-lab
kubectl auth can-i create configmaps -n java-lab
kubectl auth can-i create pods -n java-lab
```

`kubectl auth can-i` kiểm tra authorization, không xác minh được image có thể pull, quota có đủ, admission policy có cho phép hoặc ứng dụng có hoạt động. Không mở rộng quyền lên `cluster-admin` chỉ để tránh phân tích một lỗi `Forbidden`.

## 21. Bảng chẩn đoán lỗi thực hành

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra |
|---|---|---|
 `ImagePullBackOff` / `ErrImagePull` | Image chưa được load vào kind, tag sai, registry không truy cập được, thiếu imagePullSecret | `kubectl describe pod`, Events, image/tag và cấu hình registry |
 `CrashLoopBackOff` | JVM lỗi lúc chạy, cấu hình `PORT` không hợp lệ, process exit hoặc liveness thất bại | `kubectl logs --previous`, `describe pod`, probe và limits |
 Pod `Pending` | Không đủ CPU/memory, quota, taints/affinity hoặc Node chưa Ready | `kubectl describe pod`, scheduler Events, `kubectl get nodes` |
 Pod `Running` nhưng `0/1 Ready` | Readiness URL/port sai, HTTP server chưa sẵn sàng, timeout | `describe pod`, logs, `/health/ready` |
 Service không có endpoint Ready | Service selector không khớp Pod labels hoặc Pod chưa Ready | `get svc -o yaml`, `get pods --show-labels`, EndpointSlice |
 Curl tới Service nhận `Connection refused` | App không nghe 8080, Service targetPort sai, Pod đang restart | Logs, port mapping, `describe svc`, Pod Ready |
 DNS không giải tên | Sai namespace/tên Service, CoreDNS/network lỗi, cluster domain giả định sai | `kubectl get svc`, thử `java-http.java-lab.svc`, log DNS nếu có quyền |
 Laptop không truy cập trực tiếp ClusterIP | ClusterIP không được công bố như public endpoint | Curl từ Pod nội bộ hoặc dùng `kubectl port-forward` |
 Curl báo `403` / `401` từ ứng dụng khác | Có auth, proxy hoặc policy của ứng dụng | Xác định lớp trả response; không nhầm với Kubernetes RBAC |
 `kubectl apply` báo `Forbidden` | Thiếu quyền RBAC cho người/CI, hoặc admission policy chặn | Error body, `kubectl auth can-i`, policy/audit |
 `CreateContainerConfigError` | ConfigMap không có, thiếu key, Secret ref sai | `describe pod`, ConfigMap/Secret trong cùng namespace |
 `OOMKilled` | Memory limit thấp hoặc app tiêu thụ quá nhiều memory | `describe pod`, memory metrics, JVM heap/native memory |
 Pod mới lỗi khi rollout v2 | Pod template/cấu hình lỗi, readiness fail, image không có | `rollout status`, `describe deployment`, Events và logs |
 `kubectl get endpointslices` không có kết quả | Service chưa có, permission bị thiếu hoặc selector không khớp | `get svc`, `describe svc`, API permission và Pod labels |

### Runbook ngắn khi rollout thất bại

```bash
kubectl -n java-lab get deployments,replicasets,pods
kubectl -n java-lab describe deployment java-http
kubectl -n java-lab get events --sort-by=.lastTimestamp

# Logs của một Pod được chọn từ Deployment (hoặc chỉ định Pod rõ ràng).
kubectl -n java-lab logs deployment/java-http --tail=100

# Khi restart nhiều lần, xem log container trước đó của Pod cụ thể.
kubectl -n java-lab logs <pod-name> --previous --tail=100

kubectl -n java-lab get service java-http -o yaml
kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http -o yaml
```

Đọc theo thứ tự: **Pod có được schedule? → image có chạy? → probe có pass? → EndpointSlice có Pod Ready? → DNS/network có chuyển đến process đúng port? → ứng dụng có trả response đúng?** Tránh tăng replica vô hạn hoặc xóa Pod liên tục khi nguyên nhân là sai image, thiếu ConfigMap hoặc probe path.

## 22. Các lỗi có thể tự tạo an toàn trên lab

Chỉ làm khi có thời gian quan sát, có thể áp dụng lại manifest đúng và namespace `java-lab` là môi trường riêng:

| Thử nghiệm | Thao tác có kiểm soát | Quan sát kỳ vọng | Phục hồi |
|---|---|---|---|
 Tham chiếu ConfigMap sai | Đổi `configMapKeyRef.name` sang tên không tồn tại trong manifest lab | Pod mới có thể `CreateContainerConfigError`; Deployment chưa đủ Ready | Khôi phục tên `java-http-config` và apply lại |
 Readiness path sai | Đổi `/health/ready` thành `/wrong-path` | Pod Running nhưng NotReady; endpoint giảm | Sửa path và apply lại |
 Sai image tag | Đổi tag sang tag không tồn tại trong môi trường lab | `ErrImagePull`/`ImagePullBackOff` khi tạo Pod mới | Đưa image/tag đúng vào Node/registry |
 Thay replica count | Từ 3 lên 4 rồi về 3 | Deployment tự tạo/xóa Pod để theo desired count | Khôi phục replicas trong manifest |
 Xóa một Pod | Xóa đúng một Pod do lab sở hữu | ReplicaSet tạo Pod mới | Quan sát đến khi Ready, không cần sửa controller |

**Không cố tình xóa Namespace dùng chung, Node, CNI hoặc thành phần control plane để thử.** Lab này minh họa reconciliation và mạng Service; sự cố hạ tầng cần một môi trường và runbook riêng.

## 23. Kiểm tra kết quả: bài đạt khi nào?

Bạn chỉ đánh dấu hoàn thành nếu có bằng chứng cho từng tiêu chí sau:

| Tiêu chí | Cách chứng minh |
|---|---|
 Java container chạy độc lập | `docker run` và curl `/api/hello` thành công |
 Deployment có desired replicas = 3 | `kubectl get deployment` báo `3/3` Ready/Available khi ổn định |
 Pod thuộc ReplicaSet/Deployment mong muốn | `get replicasets,pods -l app=java-http` và `describe deployment` |
 Pod health probes hoạt động | Pod Ready, Events không có liveness/readiness failures kéo dài |
 Service có type ClusterIP | `get service java-http -o wide` cho `ClusterIP` và `80/TCP` |
 Selector/endpoint đúng | Pod label `app=java-http`, EndpointSlice chứa backend Ready |
 HTTP nội bộ hoạt động | Curl từ Pod trong cluster đến `http://java-http.java-lab.svc/api/hello` thành công |
 Pod tự khôi phục | Xóa một Pod trong lab, Deployment tạo Pod thay thế |
 Rolling update hoạt động | Sửa `APP_VERSION` trong Pod template, rollout v2 thành công |
 Rollback/source state nhất quán | Có thể rollback, sau đó chỉnh nguồn YAML về version mong muốn |
 Không có public exposure ngoài ý muốn | Không tạo NodePort/LoadBalancer/Ingress cho app |
 Dọn lab có kiểm soát | Chỉ xóa những tài nguyên do lab sở hữu |

Nếu một tiêu chí chưa đạt, ghi **đầu ra lệnh, thời điểm, context, ảnh hưởng và giả thuyết**. Không chỉ chụp màn hình Pod Running: Pod có thể Running nhưng NotReady hoặc Service selector sai.

## 24. Dọn tài nguyên sau khi thực hành

Trước khi dọn:

```bash
kubectl config current-context
kubectl -n java-lab get deployments,services,configmaps,pods
```

Nếu namespace `java-lab` **chỉ dành riêng cho lab này**, có thể xóa các tài nguyên trong manifest:

```bash
kubectl delete -f k8s/02-app.yaml
```

Sau đó chỉ xóa Namespace nếu bạn **đã tạo riêng cho lab và xác minh không có tài nguyên của người khác**:

```bash
kubectl delete -f k8s/01-namespace.yaml
```

Việc xóa Namespace sẽ xóa các tài nguyên namespaced bên trong theo vòng đời Kubernetes và có thể kéo theo dữ liệu nếu có PVC; **không áp dụng trên namespace dùng chung**. Với cluster kind riêng do bạn tạo, có thể dọn cả cluster nếu không còn bài lab nào khác phụ thuộc:

```bash
# Chỉ khi chắc chắn kind cluster java-demo được tạo riêng cho lab.
kind delete cluster --name java-demo
```

Nếu muốn giữ môi trường để luyện tập nhiều lần, chỉ dọn Pod curl tạm thời, Deployment/Service/ConfigMap theo nhu cầu. Image Docker local không tự bị xóa khi xóa Kubernetes objects; quản lý disk/image cache bằng công cụ container riêng theo quy trình của bạn.

## 25. Câu hỏi tự kiểm tra

**1.** Tại sao cần cả Deployment lẫn Service, không thể chỉ tạo ba Pod Java?  
**Đáp án:** Deployment duy trì desired replica count, rolling update và khôi phục Pod; Service cung cấp DNS/ClusterIP ổn định để client không phải biết địa chỉ IP thay đổi của từng Pod.

**2.** Service khai báo `port: 80`, `targetPort: http`, Pod khai báo `name: http` và `containerPort: 8080`. Client trong cluster gọi cổng nào?  
**Đáp án:** Client gọi Service port **80**; Kubernetes chuyển đến container port **8080** theo named targetPort.

**3.** Nếu `Service.selector.app: java-api` nhưng tất cả Pod có `app: java-http`, điều gì xảy ra?  
**Đáp án:** Service không chọn được những Pod đó; EndpointSlice không có endpoint Ready cho ứng dụng, nên truy cập Service có thể thất bại.

**4.** Vì sao `kubectl port-forward service/java-http` không chứng minh Service đã cân bằng tải giữa cả ba Pod?  
**Đáp án:** Port-forward thường thiết lập tunnel tới một Pod được chọn, không đi qua cơ chế load balancing ClusterIP theo cách client nội bộ thông thường.

**5.** Bạn sửa ConfigMap cùng tên, nhưng Java vẫn trả lời câu chào cũ. Nguyên nhân hợp lý?  
**Đáp án:** `APP_GREETING` được nạp vào **environment** lúc container khởi động; Pod đang chạy không tự cập nhật env var. Cần Pod mới/rollout hoặc một kiến trúc reload khác.

**6.** Khi tăng replicas từ 3 lên 4, Pod thứ tư Pending với `Insufficient memory`. Có phải Service hoặc DNS lỗi không?  
**Đáp án:** Không. Scheduler không tìm thấy Node đủ memory requests; cần xem capacity, quota, requests và Node, không sửa DNS/Service.

**7.** Readiness probe thất bại, nhưng liveness probe vẫn thành công. Pod có được Service chọn không?  
**Đáp án:** Pod không Ready thường không được chọn như endpoint phục vụ traffic mới; tiến trình không nhất thiết bị restart chỉ do readiness thất bại.

**8.** Vì sao không nên dùng `kubectl rollout undo` mà quên sửa lại Git/YAML?  
**Đáp án:** Rollback thay live Deployment, còn manifest nguồn vẫn khai báo version mới; lần reconcile/apply tiếp theo có thể đưa version lỗi trở lại.

**9.** Chạy image bằng UID 10001 và `automountServiceAccountToken: false` có khiến Service ClusterIP không hoạt động không?  
**Đáp án:** Không. Ứng dụng chỉ cần nghe HTTP, không phải gọi Kubernetes API; Service routing do hạ tầng Kubernetes thực hiện. Phải bảo đảm image không cần quyền ghi vào root filesystem hoặc đặc quyền khác.

**10.** Cluster kind chỉ có một Node nhưng có ba Pod Ready. Điều đó chứng minh chịu được hỏng Node chưa?  
**Đáp án:** Chưa. Cả ba Pod cùng nằm trên một Node và mất Node có thể làm mất toàn bộ ứng dụng. Cần nhiều Node/failure domain, placement và dự phòng để bàn về HA hạ tầng.

## 26. Hướng mở rộng sau lab

Khi đã hoàn thành bài cơ bản, có thể thực hành tiếp theo thứ tự tăng dần:

1. **Kustomize base/overlay:** tách môi trường `dev` và `staging`, sinh ConfigMap theo hash để thay đổi cấu hình kéo theo Deployment rollout.
2. **NetworkPolicy:** giới hạn chỉ những Pod có label client phù hợp được gọi Service; kiểm chứng CNI có thực thi NetworkPolicy.
3. **ResourceQuota và LimitRange:** áp dụng cho namespace riêng để học cách scheduler/admission phản hồi khi hết quota.
4. **Topology spread/Pod anti-affinity:** chạy kind cluster nhiều Node, chia Pod qua các Node để tránh cùng một host, quan sát tác động khi Node thiếu capacity.
5. **HPA:** cài Metrics Server phù hợp với lab rồi autoscale Deployment theo CPU; hiểu rằng HPA và Node capacity là hai vấn đề khác nhau.
6. **Prometheus/metrics:** thêm quan sát HTTP latency, error rate và JVM memory; đừng dựa vào Pod Ready làm chỉ báo duy nhất cho SLO.
7. **Ingress/Gateway và TLS:** chỉ khi cần truy cập ngoài cluster và đã hiểu chính sách exposure, DNS, xác thực, chứng chỉ.
8. **Spring Boot hoặc Quarkus:** thay server mẫu bằng ứng dụng Java thực, dùng health/readiness endpoints tương ứng và đo resource consumption.

## 27. Tổng kết

- **Deployment** quyết định số Pod mong muốn và quản lý cập nhật. **ReplicaSet** tạo/duy trì Pod; **kubelet** chạy container trên Node được scheduler chọn.
- **Service ClusterIP** cho ứng dụng Java một tên DNS/địa chỉ nội bộ ổn định. Nó **không** tự expose ứng dụng ra internet và **không** chọn Pod dựa trên tên Deployment.
- **Pod Ready** là điều kiện quan trọng để Service chọn endpoint. Probes phải phản ánh ứng dụng; một HTTP server trả 200 đơn giản chưa phải readiness đầy đủ cho production.
- **Image phải có trên Node hoặc pull được từ registry**. Docker image chỉ nằm trên laptop không tự xuất hiện trên managed cluster.
- **Cấu hình qua environment không tự refresh** trong Pod đang chạy. Thay đổi Pod template, checksum hoặc controller reload phải được thiết kế rõ.
- **Trạng thái mong muốn khác trạng thái hiện tại**: hãy kiểm tra Deployment replicas, ReplicaSet, Pod, EndpointSlice, HTTP request và logs trước khi tuyên bố rollout thành công.
- **Rollback và cleanup phải có ranh giới**: khôi phục manifest nguồn sau rollback, chỉ xóa tài nguyên thuộc namespace lab và không coi một cluster single-node là kiến trúc HA.

### Tài liệu tham khảo chính thức

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Define a Command and Arguments for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-command-argument-container/)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [Eclipse Temurin — Official container images](https://hub.docker.com/_/eclipse-temurin)
