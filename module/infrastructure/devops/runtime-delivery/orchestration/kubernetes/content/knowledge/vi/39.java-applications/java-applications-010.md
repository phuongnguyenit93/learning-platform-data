# Triển khai, kiểm thử tải và xác minh khả năng phục hồi ứng dụng mẫu

> **Chương:** Ứng dụng Java
>
> **Phạm vi module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. Bài toán: chạy được chưa đủ, phải chịu tải và phục hồi được

Một ứng dụng Java trả HTTP 200 sau khi `kubectl apply` chưa chứng minh nó có thể vận hành an toàn trên Kubernetes. Cần trả lời thêm: Pod có đủ CPU/RAM không? Thời gian khởi động JVM ảnh hưởng readiness thế nào? Service có ngừng đưa request tới Pod đang thoát không? Khi một Pod mất giữa đợt tải, tỷ lệ lỗi và độ trễ có nằm trong ngưỡng chấp nhận được không? Rolling update có giữ đủ replica phục vụ không?

Bài này xây một ứng dụng Java HTTP **không dùng framework ngoài JDK**, đóng gói thành container, triển khai ba replica và thử tải có giới hạn. Sau đó diễn tập mất một Pod, rolling restart, đối chiếu thời gian hồi phục và hành vi nhìn từ client. Các bước dùng cơ chế Kubernetes nền tảng: Deployment, ReplicaSet, Service, readiness/liveness/startup probes, PodDisruptionBudget (PDB), requests/limits, scheduling và điều phối trạng thái mong muốn.

Sau bài này, người học có thể:

1. Biên dịch và đóng gói Java 21 thành image với JDK build stage, JRE runtime, người dùng non-root.
2. Tạo Deployment, Service và PDB có probes, graceful shutdown, tài nguyên và rollout strategy hợp lý.
3. Phân biệt smoke test qua `port-forward` với load test thực đi qua ClusterIP Service.
4. Chạy kiểm thử tải có VU, throughput, p95, error rate và ngưỡng PASS/FAIL rõ ràng.
5. Gây gián đoạn **một Pod trong sandbox**, quan sát ReplicaSet tự phục hồi, EndpointSlice và lỗi client.
6. Thử rolling update, phân tích chỗ dự phòng (headroom), các ràng buộc của PDB và khả năng chịu lỗi node.
7. Ghi biên bản diễn tập, điều kiện dừng, phục hồi cấu hình và rút ra ranh giới của lab so với hệ thống production.

**An toàn:** Chỉ chạy lệnh build, deploy, tạo tải và xóa Pod trên cluster sandbox hoặc namespace thử nghiệm được cho phép. Không chạy test nặng vào endpoint production hoặc các dependency dùng chung. Nếu không có cluster thử nghiệm, vẫn có thể học phần manifest, cách tính tải và quy trình kiểm chứng; không suy diễn rằng các bài thử đã thực sự đạt.

## 2. Mô hình của lab và các tiêu chí cần đo

```mermaid
flowchart LR
    K["k6 Job trong namespace lab"] --> S["ClusterIP Service :80"]
    S --> P1["Pod Java A :8080"]
    S --> P2["Pod Java B :8080"]
    S --> P3["Pod Java C :8080"]
    D["Deployment replicas=3"] -.-> P1
    D -.-> P2
    D -.-> P3
    PDB["PDB minAvailable=2"] -.-> E["Eviction qua drain"]
    R["Readiness probe"] -.-> S
```

**Các endpoint của ứng dụng mẫu:**

| Endpoint | Ý nghĩa | Trạng thái dự kiến |
|---|---|---|
| `GET /health/live` | JVM/HTTP server còn xử lý request | `200` khi tiến trình chạy |
| `GET /health/ready` | Pod sẵn sàng nhận traffic | Ban đầu `503`, sau warm-up `200`; khi shutdown chuyển `503` |
| `GET /api/work` | Mô phỏng xử lý một request với độ trễ cố định; trả tên Pod | `200` và JSON khi sẵn sàng |
| `GET /api/stats` | Chỉ số đơn giản trong **một instance** | `200` với số request hoàn thành và đang xử lý |

`/api/work` dùng `Thread.sleep` để mô phỏng độ trễ I/O, **không phải** benchmark CPU hay một web framework production. Mỗi Pod có thread pool hữu hạn, nên tăng tải có thể làm request phải chờ và p95 tăng. Không có database, hàng đợi, session hay external dependency, vì thế kết luận độ bền chỉ có giá trị với ứng dụng stateless của lab.

### 2.1. Các tín hiệu quan sát

| Tín hiệu | Thu từ đâu | Dùng để trả lời |
|---|---|---|
| Ready/desired replicas, restart count | Deployment/Pod status | Desired state đã được khôi phục chưa? |
| EndpointSlice và `ready` condition | EndpointSlice của Service | Request có còn đường tới Pod đang Ready không? |
| HTTP error rate, request duration p95/p99, RPS | k6 và telemetry | Người dùng có bị ảnh hưởng khi tăng tải/mất Pod không? |
| CPU/RAM usage và throttling/OOM | Metrics Server, Prometheus, container events | Tài nguyên có là điểm nghẽn không? |
| Scheduling, image pull, startup/readiness time | Pod Events, logs, kubelet metrics | Bước nào kéo dài phục hồi? |
| Độ trễ phục hồi | Timestamp từ khi xóa Pod đến lúc replica mới Ready | Hệ thống mất bao lâu để quay lại số replica mong muốn? |

Đề xuất **ngưỡng thử nghiệm minh họa**: trong tải thấp–vừa, `http_req_failed < 1%` và `p95 < 400 ms`. Đây chỉ là ngưỡng để hướng dẫn thao tác và phụ thuộc tài nguyên cluster; ứng dụng production phải dùng SLO nghiệp vụ và mức tải đại diện, không lấy hai con số này làm tiêu chuẩn chung.

### 2.2. Chuẩn bị công cụ và quyền

- Java 21 JDK và Docker/Podman hoặc một cơ chế build container tương đương.
- `kubectl` đã kết nối đúng sandbox; quyền tạo Namespace (hoặc namespace được cấp sẵn), Deployment, Service, PDB, ConfigMap, Job và đọc Pod logs/events. Nếu muốn kiểm tra tài nguyên live cần Metrics Server và quyền `kubectl top`.
- Image có thể truy cập từ **node Kubernetes**, không chỉ từ máy xây dựng; với kind có thể dùng `kind load docker-image`, với cluster khác cần push vào registry được phép và cấu hình pull credentials nếu cần.
- Dư địa cho ít nhất 3 Pod ứng dụng và một Pod kiểm thử tải; nếu Pod bị Pending vì thiếu node/IP/quota, cần sửa năng lực sandbox trước khi kết luận về recovery.

Trước mọi thao tác ghi:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

Nếu context không đúng hoặc namespace lab đã được người khác dùng, **không tiếp tục bằng cách ghi đè**. Chọn cluster và tên namespace khác được phê duyệt, đồng bộ lại toàn bộ ví dụ.

## 3. Viết ứng dụng Java mẫu bằng JDK HTTP Server

Tạo cây file trong **workspace thực hành riêng**:

```text
java-resilience-demo/
├── src/
│   └── RecoveryDemo.java
├── Dockerfile
├── k8s/
│   ├── namespace.yaml
│   ├── workload.yaml
│   └── load-job.yaml
└── load/
    └── load.js
```

### 3.1. Java source: readiness, request, thống kê, graceful shutdown

File `src/RecoveryDemo.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class RecoveryDemo {
    private static final AtomicBoolean READY = new AtomicBoolean(false);
    private static final AtomicLong IN_FLIGHT = new AtomicLong();
    private static final AtomicLong COMPLETED = new AtomicLong();
    private static final String INSTANCE =
            System.getenv().getOrDefault("HOSTNAME", "local");

    public static void main(String[] args) throws IOException {
        int port = boundedEnv("PORT", 8080, 1, 65535);
        int workMs = boundedEnv("WORK_MS", 40, 0, 1000);
        int threads = boundedEnv("WORK_THREADS", 8, 1, 64);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", port), 128);
        ExecutorService workers = Executors.newFixedThreadPool(threads);
        server.setExecutor(workers);

        server.createContext("/health/live",
                exchange -> respond(exchange, 200, "{\"live\":true}"));

        server.createContext("/health/ready", exchange ->
                respond(exchange, READY.get() ? 200 : 503,
                        "{\"ready\":" + READY.get() + "}"));

        server.createContext("/api/work", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "{\"error\":\"method not allowed\"}");
                return;
            }
            if (!READY.get()) {
                respond(exchange, 503, "{\"error\":\"not ready\"}");
                return;
            }
            IN_FLIGHT.incrementAndGet();
            try {
                Thread.sleep(workMs); // Mô phỏng I/O; không đo CPU.
                long count = COMPLETED.incrementAndGet();
                respond(exchange, 200, "{\"instance\":\"" + INSTANCE
                        + "\",\"completed\":" + count + "}");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                respond(exchange, 503, "{\"error\":\"interrupted\"}");
            } finally {
                IN_FLIGHT.decrementAndGet();
            }
        });

        server.createContext("/api/stats", exchange ->
                respond(exchange, 200, "{\"instance\":\"" + INSTANCE
                        + "\",\"ready\":" + READY.get()
                        + ",\"inFlight\":" + IN_FLIGHT.get()
                        + ",\"completed\":" + COMPLETED.get() + "}"));

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            READY.set(false);
            System.out.println("SIGTERM: marking unready and draining");
            try {
                Thread.sleep(3000); // Cho trạng thái endpoint lan truyền.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            server.stop(10); // Đợi request đang xử lý, tối đa 10 giây.
            workers.shutdown();
        }, "shutdown"));

        server.start();
        System.out.println("listening on " + port
                + "; workMs=" + workMs + "; threads=" + threads);
        Thread warmup = new Thread(() -> {
            try {
                Thread.sleep(2000); // Mô phỏng JVM/app warm-up.
                READY.set(true);
                System.out.println("readiness=true");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "warmup");
        warmup.setDaemon(true);
        warmup.start();
    }

    private static int boundedEnv(
            String name, int fallback, int min, int max) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) return fallback;
        int parsed = Integer.parseInt(value);
        if (parsed < min || parsed > max) {
            throw new IllegalArgumentException(name + " out of range");
        }
        return parsed;
    }

    private static void respond(
            HttpExchange exchange, int code, String json) throws IOException {
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.sendResponseHeaders(code, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        }
    }
}
```

Ở mức demo, `READY` chỉ đại diện cho quá trình warm-up và tín hiệu shutdown; nó không kiểm tra database hay cache. Trong ứng dụng Spring Boot/Quarkus/Micronaut thật, readiness nên phản ánh khả năng xử lý request thiết yếu; liveness chỉ kiểm tra tiến trình không bị mắc kẹt, tránh thiết kế liveness phụ thuộc trực tiếp vào một dịch vụ ngoài cluster vì có thể gây restart hàng loạt khi dependency gặp lỗi.

**Các ranh giới của source:** `HttpServer` là HTTP server đơn giản của JDK (module `jdk.httpserver`), không có TLS, auth, tracing hay connection limits tinh chỉnh như stack production. `Thread.sleep(workMs)` mô phỏng thao tác chờ I/O nên số lượng request đồng thời và thread pool là điểm nghẽn dễ thấy; không dùng kết quả để suy ra hiệu năng của toàn bộ hệ thống Java.

### 3.2. Chạy thử trên máy local

Từ thư mục `java-resilience-demo` có JDK 21:

```bash
mkdir -p out
javac --add-modules jdk.httpserver -d out src/RecoveryDemo.java
java --add-modules jdk.httpserver -cp out RecoveryDemo
```

Ở terminal khác:

```bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/api/work
curl -i http://127.0.0.1:8080/api/stats
```

Trong khoảng 2 giây đầu `/health/ready` có thể trả `503`; sau warm-up trả `200`. `/api/work` trả JSON có `instance=local` hoặc tên host tương ứng cùng bộ đếm `completed`. Dừng ứng dụng bằng `Ctrl+C`, chờ shutdown hook thực hiện thay vì ngay lập tức `kill -9`.

## 4. Đóng gói Java image cho Kubernetes

### 4.1. Dockerfile nhiều giai đoạn

File `Dockerfile`:

```dockerfile
# Biên dịch bằng JDK; Java runtime image không cần compiler.
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace
COPY src/RecoveryDemo.java ./src/RecoveryDemo.java
RUN mkdir -p out \
    && javac --add-modules jdk.httpserver \
       -d out src/RecoveryDemo.java

# Runtime JRE, chạy bằng UID không có quyền root.
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
RUN groupadd -g 10001 app \
    && useradd -r -u 10001 -g app app
COPY --from=build /workspace/out/ /app/classes/
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "--add-modules", "jdk.httpserver", "-cp", "/app/classes", "RecoveryDemo"]
```

**Ý nghĩa:** Chỉ class file được copy sang runtime stage; tiến trình dùng UID/GID 10001, port `8080` không cần đặc quyền root. Lab cố ý không yêu cầu Maven/Gradle hoặc tải dependency Java bên ngoài, nhưng vẫn cần lấy base image từ registry. Với ứng dụng thực cần pin image base bằng digest, quét lỗ hổng, xây dựng SBOM và lưu provenance của image.

Để tránh các lớp nhớ bị cấu hình quá lớn so với cgroup, manifest ở phần sau đặt JVM options qua `JAVA_TOOL_OPTIONS`. Chỉ dùng `MaxRAMPercentage` như điểm khởi đầu, vì Java dùng cả heap lẫn native memory, direct buffer, thread stacks, code cache và overhead.

### 4.2. Build và cấp image cho node

```bash
docker build -t java-resilience-demo:1.0.0 .
docker image inspect java-resilience-demo:1.0.0
```

Nếu sandbox là **kind** và bạn quản lý cluster đó:

```bash
kind get clusters
kind load docker-image java-resilience-demo:1.0.0 \
  --name ten-kind-cluster-cua-ban
```

Thay `ten-kind-cluster-cua-ban` bằng tên cluster kind thực. Lệnh `kind load` nạp image vào node kind đang tồn tại. Với các cluster khác, cần tag/push image vào **registry thực** mà node đọc được, chẳng hạn theo cơ chế:

```bash
export IMAGE="registry.example.com/nhom-thu-nghiem/java-resilience-demo:1.0.0"
docker tag java-resilience-demo:1.0.0 "$IMAGE"
docker push "$IMAGE"
```

Địa chỉ registry ở ví dụ chỉ là **placeholder**: phải thay bằng registry do tổ chức cấp, bảo đảm login/pull secret và thay đúng trường `image` trong Deployment. `docker build` thành công trên laptop không chứng minh kubelet sẽ kéo được image. Lưu hash/tag image dùng trong biên bản để so sánh các lần thử tải và diễn tập.

## 5. Manifest: Namespace, Deployment, Service và PDB

### 5.1. Namespace dành riêng cho thử nghiệm

File `k8s/namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: java-resilience-lab
  labels:
    purpose: resilience-lab
```

Nếu thiếu quyền tạo Namespace, yêu cầu quản trị viên cấp một namespace thử nghiệm riêng rồi **cập nhật mọi giá trị namespace/đường dẫn DNS** của lab cho khớp; không dùng namespace production. Việc tạo Namespace chỉ là một phần của lab, không tự triển khai bất cứ ứng dụng nào.

### 5.2. Deployment, Service và PodDisruptionBudget

File `k8s/workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-resilience-demo
  namespace: java-resilience-lab
spec:
  replicas: 3
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: java-resilience-demo
  template:
    metadata:
      labels:
        app: java-resilience-demo
    spec:
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: java-resilience-demo
                topologyKey: kubernetes.io/hostname
      containers:
        - name: java
          image: java-resilience-demo:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: PORT
              value: "8080"
            - name: WORK_MS
              value: "40"
            - name: WORK_THREADS
              value: "8"
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=60 -XX:-UsePerfData -XX:+ExitOnOutOfMemoryError"
          startupProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: java-resilience-demo
  namespace: java-resilience-lab
spec:
  type: ClusterIP
  selector:
    app: java-resilience-demo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: java-resilience-demo
  namespace: java-resilience-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: java-resilience-demo
```

**Đọc manifest theo cơ chế vận hành:**

| Trường | Ý nghĩa | Rủi ro khi cấu hình sai |
|---|---|---|
| `replicas: 3` | ReplicaSet cố giữ ba Pod | Không đồng nghĩa ba node/failure domains khác nhau |
| `maxSurge: 1`, `maxUnavailable: 0` | RollingUpdate có thể tạo một Pod mới trước khi loại Pod cũ | Cần **headroom** một Pod trên node và trong quota namespace |
| `startupProbe` | Cho phép thời gian JVM khởi động trước khi liveness/readiness thường hoạt động | Ngưỡng quá ngắn sẽ restart app khởi động chậm |
| `readinessProbe` | Pod chỉ được đưa vào endpoint phục vụ khi sẵn sàng | Probe quá dễ có thể đưa traffic tới app chưa sẵn sàng |
| `livenessProbe` | Khởi động lại container khi tiến trình liên tục mất khả năng phản hồi | Đưa dependency ngoài vào liveness dễ gây restart storm |
| `preStop` + shutdown hook | Có thời gian rút endpoint và chờ request đang chạy | Force kill vẫn có thể làm request lỗi |
| `requests/limits` | Scheduler đặt chỗ, kubelet quản lý cgroup | CPU throttling, OOM hoặc `Pending` nếu thiếu tài nguyên |
| `podAntiAffinity` preferred | Cố phân tán Pod theo hostname khi có lựa chọn | **Không bảo đảm** Pod không tập trung trên cùng node |
| `PDB minAvailable: 2` | Hạn chế eviction tự nguyện qua Eviction API | Không ngăn `kubectl delete pod` trực tiếp hoặc node hỏng |
| `securityContext` | Non-root, không tăng đặc quyền, root FS chỉ đọc | App cần ghi vào đường dẫn không có volume sẽ lỗi |

`PDB` không buộc Deployment tạo ba replica, không tạo thêm node và không bảo đảm điều kiện sẵn sàng trước một lỗi node bất ngờ. Khi chỉ có một worker node, cả ba Pod có thể cùng ở node đó: mất node vẫn làm mất toàn bộ dịch vụ dù có `replicas: 3`. Để thử failure domain thực, cần nhiều node và quy tắc phân tán phù hợp cùng capacity dự phòng.

`JAVA_TOOL_OPTIONS` dùng `-XX:MaxRAMPercentage=60` như cấu hình lab để heap JVM không chiếm toàn bộ limit 256Mi; vẫn phải quan sát RSS, GC và native memory. `readOnlyRootFilesystem` kết hợp `emptyDir` gắn `/tmp`; ứng dụng mẫu không ghi dữ liệu lâu dài. Với hệ thống stateful cần PVC và quy trình backup riêng.

### 5.3. Apply và xác minh baseline

Trước khi apply, đảm bảo image tương ứng đã có trên node hoặc sửa `image` và credentials theo registry. Sau đó:

```bash
kubectl config current-context
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/workload.yaml

export NS=java-resilience-lab
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
kubectl -n "$NS" get deployment,replicasets,pods,service,pdb -o wide
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
```

Chỉ tiếp tục khi Deployment `READY 3/3` và có endpoint Ready. Nếu rollout timeout, đọc Events và tình trạng Pod:

```bash
kubectl -n "$NS" describe deployment java-resilience-demo
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Các nguyên nhân khác nhau có thể cho cùng `0/3 Ready`: `ImagePullBackOff` do image chưa có trên node, `Pending` do node/namespace thiếu resources, lỗi Pod Security/registry, hoặc readiness luôn 503 vì app không khởi động. Không tăng replica để che lỗi cơ bản.

## 6. Smoke test đúng phạm vi

Ở một terminal, mở cổng local để kiểm tra nhanh:

```bash
kubectl -n java-resilience-lab \
  port-forward service/java-resilience-demo 18080:80
```

Ở terminal khác:

```bash
curl -fsS --max-time 5 http://127.0.0.1:18080/health/live
curl -fsS --max-time 5 http://127.0.0.1:18080/health/ready
curl -fsS --max-time 5 http://127.0.0.1:18080/api/work
curl -fsS --max-time 5 http://127.0.0.1:18080/api/stats
```

**Giới hạn quan trọng:** `kubectl port-forward service/...` chọn một Pod backend để chuyển tiếp qua API server; **không** phải một phép thử chính xác cơ chế cân bằng tải giữa ba Pod, cũng không đại diện cho đường ingress/LB production. Port-forward có thể đứt khi Pod được chọn bị xóa. Dùng nó cho smoke test và debug; load test ở phần sau được chạy từ một Pod **trong cluster** tới DNS của ClusterIP Service để có đường traffic gần thực tế hơn.

Kiểm tra logs và resource usage nếu cụm hỗ trợ:

```bash
kubectl -n "$NS" logs deployment/java-resilience-demo --tail=30
kubectl -n "$NS" top pods -l app=java-resilience-demo
```

`kubectl top` cần Metrics Server; nếu thiếu thì ghi nhận nguồn metrics không khả dụng, không suy đoán CPU=0. Dừng `port-forward` bằng `Ctrl+C` trước khi diễn tập xóa Pod.

## 7. Kiểm thử tải từ trong cluster bằng k6

### 7.1. Vì sao đặt bộ phát tải trong cluster?

Một test `curl` hoặc `port-forward` chứng minh ứng dụng trả lời được một số request. Để kiểm tra đường Service, nhiều replica và khả năng phục hồi khi Pod thay đổi, bộ phát tải cần gửi request tới:

```text
http://java-resilience-demo.java-resilience-lab.svc.cluster.local/api/work
```

Tên DNS trên chỉ sử dụng được từ nơi phân giải được cluster DNS (chẳng hạn một Pod trong cluster); thường không dùng trực tiếp từ laptop. Ví dụ giả định cluster domain mặc định là `cluster.local`; nếu cluster có domain tùy chỉnh, đổi `BASE_URL` tương ứng hoặc dùng tên Service rút gọn `http://java-resilience-demo:80` khi k6 cùng namespace. Dùng một `Job` k6 trong namespace lab có ba lợi ích: tái lập số virtual users (VU) và khoảng thời gian thử, truy cập Service qua DNS/dataplane Kubernetes, lưu kết quả trong logs của Job.

Mặc dù vậy, nguồn tải nằm **cùng cluster** vẫn cạnh tranh CPU/RAM và mạng với ứng dụng. Kết quả khác test từ bên ngoài qua Ingress/WAF/LB và không tự chứng minh khả năng phục vụ người dùng Internet. Với load test chuẩn, cần bố trí load generator đủ năng lực và tách failure domain phù hợp.

### 7.2. Script k6 với ngưỡng rõ ràng

File `load/load.js`:

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const baseUrl = __ENV.BASE_URL
  || 'http://java-resilience-demo.java-resilience-lab.svc.cluster.local';

export const options = {
  stages: [
    { duration: '10s', target: 5 },
    { duration: '20s', target: 10 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const res = http.get(baseUrl + '/api/work', {
    timeout: '3s',
    tags: { scenario: 'java-resilience-lab' },
  });

  check(res, {
    'HTTP 200': (response) => response.status === 200,
    'instance field exists': (response) =>
      response.status === 200
      && response.body.includes('"instance":'),
  });
  sleep(0.2);
}
```

Ý nghĩa kết quả:

- **`http_reqs`**: số request thực hiện và thông lượng trung bình (req/s). Đây là kết quả đo được, không phải số request ứng dụng **có thể** xử lý tối đa.
- **`http_req_duration p(95)`**: 95% thời lượng request ở hoặc thấp hơn ngưỡng báo cáo; theo mặc định không tính thời gian ngủ `sleep(0.2)` của VU.
- **`http_req_failed`**: tỷ lệ request lỗi theo tiêu chí HTTP/network của k6; một HTTP 503 từ app tính vào failure.
- **`checks`**: tỷ lệ khẳng định `HTTP 200` và nội dung JSON của response thành công. Mỗi VU lặp các bước này cho đến khi giai đoạn kết thúc.
- **`vus`**: số virtual users đồng thời. 10 VU không đồng nghĩa chính xác 10 req/s, bởi vì mỗi vòng có request duration và `sleep`.

Thời lượng tổng của ba stage khoảng **40 giây**, tối đa **10 VU** theo cấu hình; trong sandbox nhỏ nên bắt đầu với tải này và không tự động nhân lên hàng trăm VU. Nếu workload hoặc dependency đang có dấu hiệu bất thường, dừng bài thử theo ngưỡng đã đặt.

### 7.3. Job Kubernetes để chạy k6

File `k8s/load-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: java-load-baseline
  namespace: java-resilience-lab
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: k6
          image: grafana/k6:0.54.0
          imagePullPolicy: IfNotPresent
          args:
            - run
            - /scripts/load.js
          env:
            - name: BASE_URL
              value: http://java-resilience-demo.java-resilience-lab.svc.cluster.local
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: k6-script
              mountPath: /scripts
              readOnly: true
      volumes:
        - name: k6-script
          configMap:
            name: java-load-script
```

Ở đây `grafana/k6:0.54.0` là tag minh họa đã chọn cho bài, không phải khẳng định bản k6 mới nhất. Với cluster không thể kéo public image, hãy mirror image được phê duyệt vào registry nội bộ, cập nhật image reference và ghi lại digest dùng để so sánh kết quả.

Job mặc định sẽ thất bại nếu k6 kết thúc với exit code khác 0 (ví dụ vượt ngưỡng) vì `backoffLimit: 0` không tự retry để che lần thất bại. `ttlSecondsAfterFinished` chỉ hỗ trợ tự xóa Job/Pod sau thời gian quy định khi TTL controller hoạt động; **lưu kết quả logs trước khi hết TTL**.

### 7.4. Chạy baseline và lưu bằng chứng

Xác minh Deployment `READY 3/3` và không có lỗi trước khi thử. Tạo ConfigMap từ file script **trong namespace lab**:

```bash
export NS=java-resilience-lab
kubectl -n "$NS" create configmap java-load-script \
  --from-file=load.js=load/load.js \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f k8s/load-job.yaml
kubectl -n "$NS" get job java-load-baseline
kubectl -n "$NS" get pods -l job-name=java-load-baseline
kubectl -n "$NS" logs -f job/java-load-baseline
```

Nếu ngay sau `apply`, `kubectl logs` chưa tìm thấy Pod của Job, đợi Pod xuất hiện và chạy lại lệnh xem log; không coi đó là lỗi HTTP của ứng dụng. Khi Pod kết thúc, kiểm tra Job:

```bash
kubectl -n "$NS" get job,pods
kubectl -n "$NS" describe job java-load-baseline
kubectl -n "$NS" logs job/java-load-baseline
```

Nếu muốn xem trạng thái hoàn thành bằng lệnh chờ:

```bash
kubectl -n "$NS" wait --for=condition=complete \
  job/java-load-baseline --timeout=180s
```

**Cách diễn giải:** `Complete` cho biết container k6 đã thoát thành công và thresholds trong script đạt. `Failed` có thể do **tải vượt ngưỡng**, nhưng cũng có thể do `ImagePullBackOff`, DNS/CNI lỗi, Job không schedule được, cấu hình ConfigMap hoặc thiếu tài nguyên cho k6. Phải đọc Pod status/Events/logs để phân biệt; không ghi “ứng dụng quá tải” chỉ vì Job không Complete.

Trong quá trình chạy, mở một terminal khác:

```bash
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
kubectl -n "$NS" top pods -l app=java-resilience-demo
```

Nếu `top` không khả dụng, bỏ lệnh đó và ghi rõ giới hạn quan sát. Không poll `kubectl get` liên tục với tần suất cao khi thử tải lớn; bản thân API server cũng có giới hạn.

### 7.5. Từ số liệu sang quyết định công suất

Giả sử một lần chạy **minh họa, không phải kết quả đã đo của lab** cho:

| Chỉ số | Giá trị giả định | Diễn giải |
|---|---:|---|
| VU cao nhất | 10 | 10 vòng lặp client đồng thời, không phải 10 CPU |
| Throughput | 35 req/s | Mức tải thực tế do script phát ra |
| p95 | 70 ms | Dưới ngưỡng minh họa 400 ms |
| HTTP error rate | 0,0% | Không có lỗi trong cửa sổ thử |
| Deployment Ready | 3/3 | Không mất replica trong baseline |

Chỉ dựa trên các con số giả định này **không** thể kết luận ứng dụng chịu được 350 req/s hoặc chịu mất cả node. Muốn đo headroom, tăng tải từng nấc trong sandbox, giữ nấc đủ lâu để JVM, connection pool và dependency ổn định; xem p95/p99, lỗi, CPU/RAM và thời gian GC. Dừng khi chạm ngưỡng an toàn, không kéo tới mức làm gián đoạn workload dùng chung.

**HPA không phải nội dung đo mặc định ở lab:** `Thread.sleep` mô phỏng I/O, do đó CPU usage có thể thấp dù latency tăng vì thread pool đầy. HPA dựa trên CPU sẽ không nhất thiết scale đúng khi loại nghẽn này xảy ra. Nếu cần autoscaling theo queue depth/concurrency/RPS, phải có metrics adapter hoặc cơ chế autoscaling phù hợp và kiểm chứng độc lập. Không bật HPA và tự động `kubectl scale` cùng một Deployment trong cùng bài đo nếu chưa kiểm soát nguồn ghi `spec.replicas`.

## 8. Diễn tập mất một Pod giữa đợt tải

### 8.1. Giả thuyết và điều kiện dừng

**Giả thuyết:** Với ba Pod Ready và tải đủ thấp để hai Pod còn lại xử lý được, việc xóa trực tiếp một Pod ứng dụng sẽ khiến Deployment tạo Pod thay thế; Service ngừng định tuyến về backend cũ khi EndpointSlice được cập nhật. Trong thời gian chuyển tiếp vẫn có thể xuất hiện request lỗi hoặc chậm. Mục tiêu là **đo ảnh hưởng và thời gian hồi phục**, không cam kết zero downtime chỉ vì có ba replicas.

Trước thử nghiệm, kiểm tra:

```bash
export NS=java-resilience-lab
kubectl -n "$NS" get deployment java-resilience-demo
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get pdb java-resilience-demo
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
```

Chỉ chạy nếu `READY 3/3`, cluster sandbox còn dư CPU/RAM/Pod slots và k6 đã được kiểm chứng ở tải baseline. Quy tắc dừng: nếu Job lỗi nghiêm trọng, Pod còn lại liên tục restart, tài nguyên cluster căng hoặc ảnh hưởng workload ngoài lab, **dừng phát tải, không xóa thêm Pod**, khôi phục cấu hình bình thường và lưu chứng cứ.

### 8.2. Bắt đầu đợt tải mới

Lưu kết quả baseline trước khi xóa Job:

```bash
kubectl -n "$NS" logs job/java-load-baseline > baseline-k6.log
kubectl -n "$NS" delete job java-load-baseline --ignore-not-found=true
kubectl apply -f k8s/load-job.yaml
kubectl -n "$NS" logs -f job/java-load-baseline
```

Log được ghi vào `baseline-k6.log` trong workspace học tập, không chứa password hay token. Job này chạy khoảng 40 giây; cần giữ terminal tải chạy rồi chuyển sang terminal quan sát/gián đoạn. Nếu Job đã kết thúc trước khi bạn xóa Pod, lần thử đó **không phải** thử dưới tải đồng thời; chạy lại theo quy trình có kiểm soát.

Ở terminal quan sát:

```bash
kubectl -n "$NS" get pods -l app=java-resilience-demo -w
```

Ở terminal thao tác riêng, khi k6 đang chạy, chọn **một** Pod của Deployment và ghi lại tên:

```bash
POD=$(kubectl -n "$NS" get pods \
  -l app=java-resilience-demo \
  -o jsonpath='{.items[0].metadata.name}')
echo "$POD"
kubectl -n "$NS" delete pod "$POD" --wait=false
```

**Không dùng** `--force --grace-period=0`, không xóa nhiều Pod, không chọn Pod ở namespace khác. Đây là gián đoạn do người vận hành chủ động trong **sandbox**, và lệnh `kubectl delete pod` trực tiếp **không** đi qua Eviction API nên **không được PDB bảo vệ**. PDB chủ yếu kiểm soát các eviction tự nguyện, chẳng hạn `kubectl drain`; node failure cũng không bị PDB ngăn.

Theo dõi EndpointSlice và Deployment (terminal không dùng lệnh `-w`):

```bash
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo -o yaml
kubectl -n "$NS" get deployment java-resilience-demo
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Điều cần thấy:

1. Pod cũ có thể chuyển sang `Terminating` và EndpointSlice đánh dấu endpoint đang kết thúc hoặc không Ready. Không chỉ đếm tổng địa chỉ endpoint; xem `conditions.ready`/`terminating` khi cần.
2. ReplicaSet tạo một Pod mới để hội tụ `replicas: 3`. Pod mới có thể đi qua `Pending`, `ContainerCreating`, `Running` và cuối cùng `Ready`.
3. Khi Pod mới Ready, Deployment quay lại `3/3`; Service có đủ endpoint Ready. Tốc độ phụ thuộc scheduling, image cache, startupProbe và readiness.
4. Trong k6, latency/error rate có thể tăng ở thời điểm chuyển tiếp. Nếu kết quả vẫn dưới threshold, ghi **PASS cho cửa sổ thử này**, không suy rộng sang mất node/zone hoặc tải gấp 10.

Đo thời gian phục hồi bằng timestamp khi xóa Pod và timestamp lúc Deployment đã quay lại `3/3 Ready`. Thời gian này là số đo **phục hồi số replica**, không tương đương RTO từ góc nhìn người dùng; với user-facing RTO còn phải xem request thành công và SLO xuyên suốt.

### 8.3. Phân tích hai trường hợp khác nhau

| Kết quả | Giải thích có thể | Việc cần kiểm chứng |
|---|---|---|
| Deployment trở lại 3/3, k6 không có lỗi | Pod thay thế kịp, hai Pod cũ còn đủ sức xử lý; routing ổn trong cửa sổ thử | Kiểm tra request count, p95/p99, không suy ra zero-risk |
| Deployment trở lại 3/3 nhưng k6 có lỗi/latency tăng | Endpoint propagation, in-flight connection bị ngắt, server thread pool hoặc capacity còn lại thiếu | Correlate timestamp deletion với Events/latency/logs |
| Pod mới `Pending` lâu | Thiếu node capacity, taint/affinity, Pod slots, IP hoặc quota | `describe pod`, scheduler Events, requests/limits |
| Pod mới `ImagePullBackOff` | Image không còn trên node, tag sai hoặc registry không truy cập | Pull credentials, image digest/cache, Events |
| Pod mới liên tục `NotReady` | Startup chậm, probe sai, OOM/GC hoặc app không trả HTTP | Logs, `describe pod`, Java memory và probe |
| k6 Job `Failed` nhưng ứng dụng vẫn Ready | k6 image/ConfigMap/Job không chạy được hoặc threshold bị vượt | Phân biệt job infrastructure failure và request failure |

Đôi khi Pod bị xóa nằm trên node khác với Pod k6, còn các lần chạy khác tất cả Pod có thể cùng một node. Do đó hãy lưu `kubectl get pods -o wide` trong biên bản: **khả năng hồi phục trước lỗi một Pod** không tự suy ra **khả năng hồi phục trước lỗi node**.

## 9. Diễn tập rolling restart và mở rộng có kiểm soát

### 9.1. Rolling update cần thêm capacity

Deployment có `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`. Khi đổi Pod template (đổi image tag hoặc `kubectl rollout restart`), controller cố khởi tạo Pod thuộc ReplicaSet mới và chờ Ready trước khi loại Pod cũ. Vì vậy nếu quota namespace chỉ cho phép đúng 3 Pod, hoặc node không còn chỗ cho Pod thứ tư, rollout có thể **kẹt** dù 3 Pod cũ vẫn Ready.

Sau khi kết thúc bài thử xóa Pod và Deployment ổn định `3/3`, diễn tập:

```bash
kubectl -n "$NS" rollout restart \
  deployment/java-resilience-demo
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
kubectl -n "$NS" get deployment,replicasets,pods -o wide
kubectl -n "$NS" rollout history \
  deployment/java-resilience-demo
```

Lệnh `rollout restart` thêm/đổi annotation trên Pod template để kích hoạt RollingUpdate, **không nâng phiên bản Java/image**. Nếu muốn đo under load, áp dụng quy trình tạo k6 Job ở phần 8 rồi chạy restart trong thời gian Job còn phát tải. Luôn lưu timestamp để biết lỗi xảy ra trước, trong hay sau rollout.

Trong lúc theo dõi, lưu ít nhất:

- Thời gian từ khi restart đến `rollout status` hoàn tất.
- Số Pod Ready, Pod đang Terminating và Pod mới qua từng giai đoạn.
- Độ trễ tạo Pod, image pull, startup/readiness và CPU/memory trong thời gian surge.
- HTTP error rate và p95/p99 của k6 theo giai đoạn.

PDB không phải cơ chế dùng để điều khiển trực tiếp RollingUpdate của Deployment; chiến lược `maxSurge`/`maxUnavailable` của Deployment là lớp bảo vệ chính trong thao tác này. Nhưng các eviction khác chạy đồng thời có thể làm giảm dự phòng. Không tiến hành drain node, scale mạnh và rollout cùng lúc khi chưa thiết kế phép thử đa lỗi.

### 9.2. Thử scale thủ công và các giới hạn

Nếu cluster sandbox đủ capacity, sau khi rollout hoàn tất:

```bash
kubectl -n "$NS" scale \
  deployment/java-resilience-demo --replicas=4
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
```

Tăng từ 3 lên 4 Pod không đồng nghĩa throughput tăng đúng 33%: khi nguồn tải không đủ lớn, RPS gần như không đổi; khi database, thread pool, network hoặc Load Generator mới là nút nghẽn, nhiều Pod cũng có thể không cải thiện SLO. Để so sánh capacity, chạy lại cùng k6 scenario và đồng thời theo dõi tài nguyên/node/endpoint count.

Khôi phục số replica của lab:

```bash
kubectl -n "$NS" scale \
  deployment/java-resilience-demo --replicas=3
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
```

Nếu bật HPA cho Deployment, HPA có thể ghi lại số replica nên thử scale thủ công không còn là thí nghiệm ổn định. Hãy lựa chọn một nguồn điều khiển scale trong từng phép đo.

### 9.3. PDB và lỗi node khác nhau

`PodDisruptionBudget minAvailable: 2` có ý nghĩa khi eviction từ các quy trình bảo trì được thiết kế để tôn trọng Eviction API. Tuy nhiên, để drain thành công một node đang chứa nhiều Pod mẫu, cluster phải có node khác đủ chỗ và scheduler constraints cho phép đặt lại. `preferred` anti-affinity không bảo đảm phân tán: trước khi đề xuất diễn tập node drain cần kiểm tra `kubectl get pods -o wide` và các workload **khác** nằm trên node đó.

**Không chạy `kubectl drain` trong bài lab này** trên cluster chia sẻ: nó tác động cả Pod của các namespace khác, có thể bị PDB của workload ngoài lab chặn hoặc gây gián đoạn nếu dùng các cờ bỏ qua an toàn. Nếu cần chứng minh khả năng chịu mất node/zone, hãy có cluster cô lập dành cho fault testing, runbook uncordon/rollback, quyền quản trị và đo SLO riêng.

### 9.4. Rolling rollback khi thay đổi image gây lỗi

Trong một lần deploy image mới thực sự, nếu rollout không đạt, quy trình xử lý gồm:

1. Dừng các thay đổi đồng thời, giữ thông tin image digest và Events.
2. Kiểm tra Pod mới `Pending` hay `CrashLoopBackOff`; đừng nhầm image lỗi với hết capacity hoặc registry timeout.
3. Nếu bản trước còn hợp lệ và tổ chức cho phép, `kubectl rollout undo deployment/java-resilience-demo` có thể yêu cầu Deployment quay về revision trước (khi revision history còn). Kiểm tra lại desired/ready replicas, HTTP và dữ liệu; không coi lệnh undo thành công là rollback ứng dụng thành công.
4. Đồng bộ lại manifest nguồn/GitOps về revision đã được phê duyệt để tránh reconcile đưa image lỗi trở lại.

Rollback Deployment **không rollback database schema hoặc external state**. Lab không có database nên ít phức tạp; sản xuất phải kiểm soát compatibility giữa app image, schema migration, queue consumer và session.

## 10. Chẩn đoán khi tải tăng hoặc phục hồi không đạt

Một kết quả `Job Failed`, `Pod Pending` hoặc `rollout status timeout` chỉ là **triệu chứng**. Hãy đi từ đường client tới ứng dụng và nền tảng thay vì tăng CPU/replicas một cách mù quáng.

| Triệu chứng | Lớp cần xem đầu tiên | Kiểm tra và hướng xử lý |
|---|---|---|
| `ImagePullBackOff` | Registry/image availability | Image/tag đã push hoặc nạp lên node chưa, imagePullSecret, quyền registry, lỗi DNS/egress |
| Pod `Pending: Insufficient cpu/memory` | Scheduler/node allocatable | Requests, pod slots, quota, taints, affinity; cần headroom cho Pod surge |
| Container `OOMKilled` hoặc exit code 137 | JVM heap + native memory / cgroup | RSS/GC/heap, thread stacks, `MaxRAMPercentage`, limit; không chỉ tăng heap đến bằng memory limit |
| CPU throttling, p95 tăng | CPU limits và lượng công việc | CPU usage/throttling, `WORK_MS`, thread pool, requests/limits, node load |
| Ready không lên / probe 503 | Warm-up, app health, Service port | Startup logs, `startupProbe`, readiness path, timing, dependency/credentials |
| Liveness restart trong lúc tải cao | Probe chia sẻ tài nguyên bị nghẽn | Kiểm tra thread pool/CPU stall, timeout, GC; không tăng liveness quá nhạy |
| k6 không tìm thấy DNS Service | CoreDNS, namespace hoặc NetworkPolicy | Địa chỉ `*.svc.cluster.local`, Pod resolver, Service tồn tại và cho phép egress |
| k6 trả 503 sau khi xóa Pod | Pod Terminating, readiness, endpoint routing | EndpointSlice conditions, grace period, retry/idempotency, in-flight requests |
| k6 p95 cao nhưng CPU thấp | I/O wait, thread queue, dependency hoặc network | `WORK_THREADS`, `WORK_MS`, request concurrency, queueing và connection |
| `rollout status` bị timeout | New Pod không Ready hoặc không schedule được | Deployment conditions, ReplicaSet events, maxSurge/quota, image pull |
| Service có 3 Pod nhưng chỉ 1 instance trong response | Client pinning, connection reuse, Service routing | Phân biệt port-forward một Pod với ClusterIP, xem EndpointSlice và kết nối lâu sống |
| PDB hiển thị `DisruptionsAllowed: 0` | Số Pod Ready/desired và minAvailable | Không drain bừa; cần Pod Ready và capacity đủ trước Eviction |
| K6 Job Pending/Failed không có HTTP metric | Hạ tầng Job k6 | `describe job/pod`, image k6, ConfigMap script, quota, logs |

### 10.1. Runbook ngắn: Deployment chưa đạt 3/3

```bash
export NS=java-resilience-lab
kubectl -n "$NS" get deployment java-resilience-demo -o wide
kubectl -n "$NS" describe deployment java-resilience-demo
kubectl -n "$NS" get replicaset,pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Nếu có Pod lỗi cụ thể, thay tên thực:

```bash
POD="ten-pod-can-kiem-tra"
kubectl -n "$NS" describe pod "$POD"
kubectl -n "$NS" logs "$POD" -c java --previous
```

`--previous` hữu ích sau lần container restart; nếu chưa từng restart, lệnh có thể báo không có previous container. Khi ấy dùng `kubectl -n "$NS" logs "$POD" -c java --tail=100`. Không chẩn đoán toàn bộ quá trình dựa trên một Pod nếu lỗi xảy ra ở scheduler/admission trước khi Pod được tạo.

### 10.2. Runbook ngắn: HTTP lỗi nhưng Pod đều Ready

1. Xác minh k6 gọi đúng DNS/namespace và `Service.spec.selector` có chọn Pod đúng không.
2. Xem `EndpointSlice`: có ba endpoint Ready hay còn endpoint terminating?
3. Chạy smoke test `/health/ready` và `/api/work` từ client được phép; so sánh response và độ trễ.
4. Tách thời gian: trước tải, trong tải, thời điểm xóa Pod, thời gian Pod thay thế Ready và sau phục hồi.
5. Quan sát CPU/memory, GC pause, thread pool và network; ứng dụng demo chỉ có số `inFlight/completed` **theo từng Pod**, không phải tổng cluster.
6. Xác nhận test generator không tự bị throttle hoặc timeout; nếu nguồn tải bị nghẽn, kết quả không đại diện đúng năng lực Service.
7. Sau thay đổi, **chạy lại cùng kịch bản** và so sánh error rate, latency, throughput; không đổi nhiều biến một lúc.

### 10.3. Cẩn trọng với Java lifecycle và probes

Trong mã mẫu, cùng một `ExecutorService` phục vụ cả health endpoint và `/api/work`. Ở mức tải cực cao, tất cả worker thread có thể bận, khiến request `/health/live` bị xếp hàng và timeout dù JVM chưa hỏng. Nếu liveness liên tiếp thất bại, kubelet có thể restart container, làm tình hình xấu hơn. Đây là đặc điểm của demo, không phải điều kiện lý tưởng cho production.

Ứng dụng thực nên:

- Tách hoặc ưu tiên xử lý health request để liveness không phụ thuộc quá lớn vào traffic nghiệp vụ; đặt probe threshold theo startup/GC quan sát được.
- Chỉ báo `Ready` khi có thể nhận request mới an toàn, và chuyển sang unready **trước** khi ngừng phục vụ; đồng bộ với graceful shutdown của framework/container.
- Cấu hình shutdown grace lớn hơn thời gian preStop và yêu cầu request đang xử lý; kiểm tra upstream timeout, keep-alive, connection draining và retry.
- Dùng metrics per-Pod và tracing để phân biệt lỗi JVM, dependency, network, scheduler và Service routing.
- Xem readiness là **điều kiện chọn backend**, không phải một phép kiểm thử nghiệp vụ end-to-end. Pod Ready vẫn có thể trả 5xx vì database hoặc cấu hình sai.

## 11. Các giới hạn của thử nghiệm và cách mở rộng hợp lý

| Mức thử | Đã kiểm chứng | Chưa thể kết luận |
|---|---|---|
| Local Java + curl | JVM khởi động, endpoint và JSON phản hồi | Cluster scheduling, CNI, Service, tải phân tán |
| Cluster smoke test | Deployment/Service hoạt động trên sandbox | Thông lượng tối đa và khả năng chịu tải dài hạn |
| k6 baseline trong cluster | Latency/error rate dưới một profile tải cụ thể | Ingress/public route, TLS/WAF, zone failover |
| Xóa một Pod khi tải chạy | Deployment phục hồi một replica và tác động tới client trong thử nghiệm | Mất node/zone, dữ liệu stateful, lỗi đồng thời |
| Rolling restart | Đủ headroom cho surge tại thời điểm thử và độ trễ rollout | Nâng schema/database, rollback mọi dependency |
| Scale 3 → 4 | Scheduler tạo Pod thêm và đường Service dùng được | Throughput tăng tuyến tính hoặc HPA đã tối ưu |

Một ứng dụng production cần bổ sung:

- **Dữ liệu và dependency thật:** database, queue, cache, external API với timeout, circuit breaker, backoff và idempotency. Kiểm thử mất Pod kết hợp lỗi dependency có thể làm lộ lỗi ghi trùng hoặc mất message.
- **Bảo mật và supply chain:** image digest, SBOM, image scan, secret manager, network policy, RBAC, TLS, auth, admission policy.
- **Độ tin cậy theo failure domain:** nhiều node/zone, `topologySpreadConstraints` hoặc anti-affinity cứng khi thiết kế capacity đủ; xác minh khả năng chịu mất toàn node/zone trong cluster dành riêng.
- **Autoscaling:** HPA/KEDA hoặc metrics thích hợp cho CPU/queue/concurrency; phân biệt khả năng đáp ứng metric với tốc độ Pod startup và node autoscaler.
- **Quan sát thực:** logs có request ID, tracing, JVM/JFR/GC, metrics từ Micrometer/OpenTelemetry/Prometheus, service SLO và cảnh báo theo error budget.
- **Quản trị thay đổi:** rollout canary/blue-green khi cần, GitOps làm nguồn sự thật, quota/PDB/headroom, rollback image và compatibility dữ liệu.

## 12. Dọn dẹp sandbox và bảo đảm không còn tải thử

Sau khi lưu log, bảng số liệu và trạng thái hệ thống, dừng mọi phiên `port-forward`, watch và k6 Job. Kiểm tra trước khi xóa:

```bash
export NS=java-resilience-lab
kubectl -n "$NS" get job,pods,deploy,svc,pdb,configmap
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Nếu Job k6 vẫn chạy và cần dừng thử ngay:

```bash
kubectl -n "$NS" delete job java-load-baseline --ignore-not-found=true
```

**Chỉ sau khi xác minh namespace `java-resilience-lab` là namespace riêng của bài, không chứa tài nguyên của người khác**, xóa namespace và mọi resource thuộc lab:

```bash
kubectl delete namespace java-resilience-lab
```

Không dùng lệnh xóa Namespace này trong môi trường shared namespace hoặc production. Lab không có PVC, nhưng với bài tương tự có stateful workload, xóa namespace/PVC có thể dẫn đến xóa dữ liệu theo reclaim policy của StorageClass/PV.

## 13. Mẫu biên bản và tiêu chí hoàn thành

### 13.1. Biên bản cho ba giai đoạn

| Trường phải ghi | Baseline | Xóa một Pod dưới tải | Rolling restart |
|---|---|---|---|
| Cluster/context và namespace thử nghiệm | ... | ... | ... |
| Git commit/image digest và `WORK_MS`/`WORK_THREADS` | ... | ... | ... |
| Ready replicas trước khi chạy | ... | ... | ... |
| VU profile, thời gian bắt đầu/kết thúc | ... | ... | ... |
| Tổng requests và RPS đo được | ... | ... | ... |
| `http_req_failed`, `checks`, p95/p99 | ... | ... | ... |
| CPU/RAM của Pod và node (nếu có metrics) | ... | ... | ... |
| Events/EndpointSlice ở thời điểm tác động | Không áp dụng | ... | ... |
| Timestamp xóa Pod/restart và thời gian phục hồi | Không áp dụng | ... | ... |
| Số Pod Ready sau khi ổn định | ... | ... | ... |
| Quyết định PASS/FAIL/INCONCLUSIVE, nguyên nhân | ... | ... | ... |

**PASS** chỉ khi điều kiện của kịch bản được chứng minh: Job có dữ liệu hợp lệ, latency/error rate nằm trong mục tiêu của bài, Deployment hội tụ lại số replica và không có dấu hiệu ảnh hưởng ngoài phạm vi lab. **FAIL** khi metric vượt threshold hoặc recovery không hội tụ trong thời gian cho phép. **INCONCLUSIVE** khi Job không chạy do lỗi image/network, log không đủ, thiếu timestamp tương ứng hoặc tải đã kết thúc trước khi xóa Pod.

### 13.2. Câu hỏi tự kiểm tra

1. Vì sao việc `kubectl get pods` hiển thị `Running` chưa đủ để đánh giá Java API đã sẵn sàng nhận traffic?
2. `startupProbe`, `readinessProbe` và `livenessProbe` khác nhau như thế nào? Vì sao liveness không nên phụ thuộc trực tiếp database bên ngoài?
3. Khi container có memory limit 256Mi, tại sao không nên đặt Java heap bằng 256Mi?
4. Vì sao load test qua `kubectl port-forward service/...` có thể gây hiểu lầm về cân bằng tải nhiều Pod?
5. `http_req_duration p95`, `http_req_failed`, `checks` và VU đo các khía cạnh khác nhau ra sao?
6. Một Pod bị xóa, Deployment lại `READY 3/3` nhưng trong cửa sổ xóa có HTTP 503. Đánh giá phục hồi thế nào?
7. Vì sao PDB `minAvailable: 2` không ngăn việc xóa Pod trực tiếp và không bảo đảm dịch vụ sống sót khi mất node?
8. Vì sao RollingUpdate với `maxSurge: 1` có thể không thực hiện được nếu quota chỉ cho tối đa ba Pod?
9. K6 đo latency tăng nhưng CPU Java thấp. Thread pool, `WORK_MS` và autoscaling dựa CPU có liên quan gì?
10. Nếu rollout image mới thất bại và bạn `rollout undo`, những trạng thái ngoài Deployment nào vẫn cần được đánh giá trước khi mở traffic?

**Kết quả mong đợi:** Người học triển khai được ứng dụng Java mẫu theo nguyên tắc desired state, kiểm tra tải **đúng đường Service**, hiểu tại sao probes và graceful shutdown ảnh hưởng routing, đo được sự phục hồi khi mất một Pod và biết giới hạn của PDB, rollout và HPA. Kết luận về “khả năng phục hồi” phải dựa trên **bằng chứng của client, cluster và thời gian**, không dựa đơn độc vào số Pod đang `Running`.
