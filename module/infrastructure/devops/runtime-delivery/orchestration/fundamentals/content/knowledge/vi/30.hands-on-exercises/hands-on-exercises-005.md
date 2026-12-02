# Thử sức khỏe, dừng êm và phân phối lại lưu lượng giữa các bản sao

Một ứng dụng chạy nhiều bản sao chỉ thực sự sẵn sàng phục vụ khi Kubernetes biết bản sao nào đã khởi động xong, bản sao nào còn khỏe và bản sao nào cần ngừng nhận request. Nếu cấu hình health check sai, Pod chưa khởi tạo xong có thể nhận traffic, container bị treo nhưng vẫn được giữ lại, hoặc ứng dụng bị restart liên tục khi một dependency tạm thời lỗi. Nếu dừng Pod không đúng cách, request đang xử lý có thể bị ngắt, message có thể được xử lý dở hoặc client nhận lỗi trong lúc rollout.

Bài thực hành này xây dựng một service HTTP có ba replica, kiểm tra startup/readiness/liveness probe, quan sát EndpointSlice, tạo tải qua Kubernetes Service, chủ động làm một bản sao mất readiness, kiểm tra container restart khi liveness thất bại và quan sát quá trình graceful shutdown. Mọi thao tác gây lỗi được thực hiện trong namespace lab trên cluster thử nghiệm.

## Mục tiêu thực hành

Sau bài lab, người học có thể:

- Phân biệt startup probe, readiness probe và liveness probe theo mục đích và hậu quả.
- Cấu hình Service chỉ gửi traffic đến endpoint sẵn sàng.
- Quan sát cách EndpointSlice thay đổi khi Pod chưa Ready, bị xóa hoặc đang terminating.
- Kiểm tra traffic được phân phối qua nhiều replica và hiểu giới hạn của phép thử.
- Làm một Pod tạm thời mất readiness mà không làm container restart.
- Làm liveness probe thất bại và quan sát kubelet restart container.
- Kiểm tra ứng dụng nhận tín hiệu dừng, từ chối request mới và hoàn tất request đang chạy.
- Quan sát rollout, scale và drain trong khi các replica còn lại tiếp tục phục vụ.
- Đo thời gian phục hồi và xác định nguyên nhân khi health check hoặc shutdown không hoạt động như dự kiến.

## Mô hình hoạt động

Một Deployment quản lý các Pod replica. Service chọn Pod bằng label selector và công bố các endpoint qua EndpointSlice. Readiness probe ảnh hưởng đến trạng thái sẵn sàng của endpoint; liveness probe quyết định khi nào kubelet cần restart container; startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness kiểm tra quá sớm.

~~~mermaid
flowchart TD
    A[Client trong cluster] --> B[Service ClusterIP]
    B --> C[EndpointSlice]
    C --> D{Endpoint Ready?}
    D -->|Có| E[Pod replica 1]
    D -->|Có| F[Pod replica 2]
    D -->|Có| G[Pod replica 3]
    D -->|Không| H[Không chọn endpoint đó cho traffic mới]
    E --> I[Readiness / Liveness / Startup probes]
    F --> I
    G --> I
    I --> J[Kubelet cập nhật trạng thái Pod/container]
~~~

Service không tự kiểm tra endpoint HTTP. Kubelet chạy probe theo cấu hình Pod; trạng thái readiness được phản ánh vào Pod status và EndpointSlice. Dataplane của cluster (ví dụ kube-proxy hoặc implementation tương đương của CNI) dùng các endpoint phù hợp để chuyển traffic.

## Phân biệt ba loại probe

| Probe | Câu hỏi | Khi thất bại | Thiết kế endpoint |
|---|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi tạo chưa? | Container bị restart khi vượt failure threshold. | Chỉ thành công sau khi khởi tạo xong, nạp cấu hình và mở listener. |
| Readiness | Ứng dụng có thể nhận request mới ngay lúc này không? | Pod bị đánh dấu NotReady; endpoint không được chọn cho traffic mới qua Service thông thường. | Phản ánh khả năng phục vụ request, có thể tính đến dependency thiết yếu. |
| Liveness | Tiến trình có còn hoạt động theo cách cần thiết để tiếp tục chạy không? | Kubelet restart container khi vượt failure threshold. | Kiểm tra tình trạng nội tại của process; tránh phụ thuộc vào dịch vụ ngoài. |

Startup probe hữu ích cho ứng dụng khởi động lâu. Khi startup probe chưa thành công, readiness và liveness chưa được thực hiện. Sau khi startup thành công, các probe còn lại bắt đầu hoạt động theo cấu hình.

Readiness failure không restart container. Đây là cơ chế tạm rút một bản sao khỏi traffic khi nó đang khởi tạo, đang drain hoặc không thể phục vụ. Liveness failure dẫn đến restart container; nếu endpoint liveness phụ thuộc vào database, broker hoặc API ngoài, một sự cố dependency có thể khiến mọi replica restart đồng loạt.

Readiness cũng cần được thiết kế cẩn thận. Nếu một dependency dùng chung bị lỗi, việc tất cả Pod đồng loạt NotReady có thể khiến Service không còn endpoint. Điều đó có thể đúng nếu ứng dụng không thể phục vụ bất kỳ request nào; nhưng nếu ứng dụng có thể trả degraded response, dùng cache hoặc fallback, readiness quá chặt có thể làm mất toàn bộ capacity còn hữu ích. Hãy định nghĩa “sẵn sàng” theo khả năng phục vụ nghiệp vụ thực tế.

## Chuẩn bị môi trường lab

Sử dụng một Kubernetes cluster thử nghiệm có ít nhất một node worker và quyền tạo Namespace, Deployment, Service, PodDisruptionBudget. Để thử di chuyển giữa node, cần tối thiểu hai node phù hợp; bài chính không yêu cầu node failure.

Yêu cầu:

- kubectl trỏ đúng cluster test.
- Có quyền tạo tài nguyên trong namespace lab.
- Có thể build và push một image HTTP demo lên registry mà cluster truy cập được.
- Có Metrics Server nếu muốn xem CPU/memory bằng kubectl top.
- Có quyền xem Pod, EndpointSlice và event.

Tạo namespace:

~~~bash
kubectl config current-context
kubectl create namespace probe-lab
kubectl get namespace probe-lab
~~~

Không chạy các thao tác xóa Pod, gây probe failure hoặc drain trên namespace production. Nếu cluster dùng chung, xác nhận namespace và image registry trước khi tạo tài nguyên.

## Chuẩn bị ứng dụng demo

Ứng dụng demo cần có các endpoint:

| Endpoint | Hành vi |
|---|---|
| /health/startup | Trả HTTP 200 sau khi process đã hoàn tất khởi tạo. |
| /health/ready | Trả HTTP 200 khi nhận traffic được; trả 503 khi đang drain hoặc được yêu cầu tạm ngừng. |
| /health/live | Trả HTTP 200 khi process còn hoạt động; có thể chuyển sang 503 để mô phỏng lỗi nội bộ. |
| /whoami | Trả tên Pod để quan sát replica nào đã nhận request. |
| /lab/ready/off?seconds=30 | Chỉ dùng trong lab: làm readiness thất bại trong thời gian chỉ định. |
| /lab/live/off?seconds=120 | Chỉ dùng trong lab: làm liveness thất bại để quan sát restart. |
| /drain | Đánh dấu ứng dụng không nhận request mới; được gọi bởi preStop hook. |

Các endpoint /lab/* chỉ dành cho môi trường thử nghiệm. Không expose chúng qua Ingress/Gateway hoặc giữ nguyên trong ứng dụng production.

Ví dụ triển khai bằng Go:

~~~go
package main

import (
    "context"
    "fmt"
    "log"
    "net"
    "net/http"
    "os"
    "os/signal"
    "strconv"
    "sync/atomic"
    "syscall"
    "time"
)

var started atomic.Bool
var live atomic.Bool
var ready atomic.Bool
var draining atomic.Bool

func status(w http.ResponseWriter, code int, body string) {
    w.WriteHeader(code)
    _, _ = fmt.Fprintln(w, body)
}

func labDuration(r *http.Request, fallback time.Duration) time.Duration {
    seconds, err := strconv.Atoi(r.URL.Query().Get("seconds"))
    if err != nil || seconds < 1 {
        return fallback
    }
    if seconds > 300 {
        seconds = 300
    }
    return time.Duration(seconds) * time.Second
}

func main() {
    mux := http.NewServeMux()

    mux.HandleFunc("/health/startup", func(w http.ResponseWriter, r *http.Request) {
        if !started.Load() {
            status(w, http.StatusServiceUnavailable, "starting")
            return
        }
        status(w, http.StatusOK, "started")
    })

    mux.HandleFunc("/health/live", func(w http.ResponseWriter, r *http.Request) {
        if !live.Load() {
            status(w, http.StatusServiceUnavailable, "not-live")
            return
        }
        status(w, http.StatusOK, "live")
    })

    mux.HandleFunc("/health/ready", func(w http.ResponseWriter, r *http.Request) {
        if !started.Load() || !ready.Load() || draining.Load() {
            status(w, http.StatusServiceUnavailable, "not-ready")
            return
        }
        status(w, http.StatusOK, "ready")
    })

    mux.HandleFunc("/whoami", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() || draining.Load() {
            status(w, http.StatusServiceUnavailable, "draining")
            return
        }
        _, _ = fmt.Fprintf(w, "pod=%s\n", os.Getenv("POD_NAME"))
    })

    mux.HandleFunc("/lab/ready/off", func(w http.ResponseWriter, r *http.Request) {
        if r.Method != http.MethodPost {
            status(w, http.StatusMethodNotAllowed, "POST required")
            return
        }
        ready.Store(false)
        duration := labDuration(r, 30*time.Second)
        time.AfterFunc(duration, func() {
            if !draining.Load() {
                ready.Store(true)
            }
        })
        status(w, http.StatusAccepted, "readiness disabled temporarily")
    })

    mux.HandleFunc("/lab/live/off", func(w http.ResponseWriter, r *http.Request) {
        if r.Method != http.MethodPost {
            status(w, http.StatusMethodNotAllowed, "POST required")
            return
        }
        live.Store(false)
        ready.Store(false)
        duration := labDuration(r, 120*time.Second)
        time.AfterFunc(duration, func() {
            if !draining.Load() {
                live.Store(true)
                ready.Store(true)
            }
        })
        status(w, http.StatusAccepted, "liveness disabled temporarily")
    })

    mux.HandleFunc("/drain", func(w http.ResponseWriter, r *http.Request) {
        draining.Store(true)
        ready.Store(false)
        status(w, http.StatusOK, "draining")
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    listener, err := net.Listen("tcp", server.Addr)
    if err != nil {
        log.Fatal(err)
    }

    go func() {
        if err := server.Serve(listener); err != nil && err != http.ErrServerClosed {
            log.Printf("http server stopped: %v", err)
        }
    }()

    if seconds, err := strconv.Atoi(os.Getenv("STARTUP_DELAY_SECONDS")); err == nil && seconds > 0 {
        time.Sleep(time.Duration(seconds) * time.Second)
    }
    started.Store(true)
    live.Store(true)
    ready.Store(true)
    log.Printf("started pod=%s", os.Getenv("POD_NAME"))

    signals := make(chan os.Signal, 1)
    signal.Notify(signals, syscall.SIGTERM, syscall.SIGINT)
    <-signals

    draining.Store(true)
    ready.Store(false)
    log.Printf("received termination signal; draining")

    // Allow endpoint and load-balancer updates to propagate before closing.
    time.Sleep(5 * time.Second)

    ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
    defer cancel()
    if err := server.Shutdown(ctx); err != nil {
        log.Printf("graceful shutdown timed out: %v", err)
        _ = server.Close()
    }
    log.Printf("shutdown complete")
}
~~~

Build image từ source này bằng builder và registry đã được tổ chức phê duyệt. Ví dụ Dockerfile dạng template:

~~~dockerfile
FROM golang:<supported-version>-alpine AS build
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /probe-demo ./main.go

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /probe-demo /probe-demo
EXPOSE 8080
ENTRYPOINT ["/probe-demo"]
~~~

Thay <supported-version> bằng phiên bản Go được tổ chức hỗ trợ, build và push image. Trong manifest, nên dùng digest đã phát hành và được kiểm tra. Nếu dùng image khác, bảo đảm endpoint và hành vi drain tương đương.

## Tạo Deployment, Service và PodDisruptionBudget

Deployment chạy ba replica. Mỗi Pod khai báo startup, readiness và liveness probe riêng; readiness được kiểm tra thường xuyên để cập nhật endpoint nhanh. preStop gọi /drain, còn ứng dụng xử lý SIGTERM và chờ request đang chạy hoàn tất.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: probe-demo
  namespace: probe-lab
  labels:
    app: probe-demo
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: probe-demo
  template:
    metadata:
      labels:
        app: probe-demo
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: app
          image: registry.example.net/labs/probe-demo@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: STARTUP_DELAY_SECONDS
              value: "20"
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                host: 127.0.0.1
                path: /drain
                port: http
                scheme: HTTP
---
apiVersion: v1
kind: Service
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  type: ClusterIP
  selector:
    app: probe-demo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: probe-demo
~~~

Thay image digest bằng giá trị thực tế. Các resource request/limit chỉ là điểm bắt đầu cho app demo. failureThreshold: 1 ở readiness giúp lab thấy thay đổi nhanh; production thường cần cân nhắc dao động ngắn và có thể dùng threshold cao hơn.

STARTUP_DELAY_SECONDS=20 tạo một khoảng khởi động có chủ đích: listener đã mở nhưng /health/startup vẫn trả 503 trong 20 giây. Startup probe sẽ tiếp tục thử; readiness và liveness chỉ bắt đầu sau khi startup thành công. Có thể giảm hoặc bỏ biến này sau khi hoàn tất lab startup.

terminationGracePeriodSeconds: 40 là tổng thời gian dành cho preStop và quá trình kết thúc container. preStop gọi /drain để ứng dụng chuyển sang NotReady. Khi hook kết thúc, kubelet gửi SIGTERM; ứng dụng chờ 5 giây cho cập nhật endpoint lan truyền rồi gọi Server.Shutdown với timeout 25 giây. Nếu hết grace period, container có thể bị SIGKILL. Cần giữ tổng thời gian hook, drain và shutdown nhỏ hơn grace period.

PodDisruptionBudget với minAvailable: 2 bảo vệ tối thiểu hai Pod khỏi voluntary disruption thông qua Eviction API, ví dụ kubectl drain. PDB không phải cơ chế đảm bảo không mất replica khi node crash, và không điều khiển chiến lược rolling update của Deployment; Deployment dùng maxUnavailable/maxSurge của chính nó.

Áp dụng manifest:

~~~bash
kubectl apply -f probe-demo.yaml
kubectl rollout status deployment/probe-demo -n probe-lab --timeout=180s
kubectl get deployment,pods,service,pdb -n probe-lab -o wide
~~~

Kết quả mong đợi: Deployment có 3/3 available replica, ba Pod ở trạng thái Running/Ready và Service có endpoint tương ứng. Nếu Pod không Ready, xem event và probe failure trước khi tiếp tục.

## Lab 1: Xác minh startup, readiness và liveness

Xem probe trong Pod spec và trạng thái container:

~~~bash
kubectl describe pod <pod-name> -n probe-lab
kubectl get pods -n probe-lab
kubectl get pods -n probe-lab -o jsonpath='{range .items[*]}{.metadata.name}{" ready="}{.status.containerStatuses[0].ready}{" restarts="}{.status.containerStatuses[0].restartCount}{"\n"}{end}'
~~~

Xem các điều kiện của Pod:

~~~bash
kubectl get pod <pod-name> -n probe-lab -o jsonpath='{.status.conditions}'
~~~

Đọc log ứng dụng:

~~~bash
kubectl logs <pod-name> -n probe-lab -c app
~~~

Các điểm cần xác nhận:

- Startup probe chỉ thành công sau khi server đã mở listener và khởi tạo xong.
- Readiness probe trả 200 khi Pod có thể phục vụ.
- Liveness probe kiểm tra process còn hoạt động, không phụ thuộc database hoặc API bên ngoài.
- Một lần readiness failure không làm restart container.
- Một chuỗi liveness failure vượt failureThreshold làm kubelet restart container.

failureThreshold × periodSeconds chỉ là ước lượng thời gian phát hiện sau khi probe bắt đầu chạy; thời điểm thực tế còn phụ thuộc lịch probe, timeout và kubelet. Startup probe cũng giới hạn thời gian khởi động theo periodSeconds × failureThreshold sau khi bắt đầu kiểm tra.

## Lab 2: Quan sát EndpointSlice và phân phối traffic

Liệt kê endpoint của Service:

~~~bash
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o wide
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
~~~

Kiểm tra địa chỉ Pod và node:

~~~bash
kubectl get pods -n probe-lab -l app=probe-demo -o wide
~~~

Tạo một client trong cùng namespace và gửi nhiều request qua ClusterIP DNS của Service:

~~~bash
kubectl run traffic-client -n probe-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --command -- sh -c '
    for i in $(seq 1 40); do
      curl -sS -H "Connection: close" http://probe-demo/whoami
    done
  '
~~~

Đọc kết quả:

~~~bash
kubectl logs traffic-client -n probe-lab
kubectl get pod traffic-client -n probe-lab
~~~

Kết quả mong đợi là các response có thể chứa tên của nhiều Pod. Không yêu cầu số request chia đều tuyệt đối cho ba replica. Service routing thường chọn backend theo flow/connection; một HTTP keep-alive connection có thể gửi nhiều request đến cùng một Pod. Header Connection: close trong bài test yêu cầu đóng connection sau response để tạo nhiều flow mới.

Phép thử này không chứng minh thuật toán load balancing chia đều theo request. Kết quả còn phụ thuộc dataplane, số connection, session affinity, HTTP proxy, ingress/gateway và cách client tạo connection. Không dùng kubectl port-forward service/... để kết luận cách traffic production được phân phối vì port-forward không đại diện cho đường đi qua Service dataplane.

Nếu muốn xem số endpoint Ready, đọc trường conditions.ready của EndpointSlice. Endpoint đang terminating có thể vẫn xuất hiện trong EndpointSlice với condition riêng; thông thường endpoint terminating có ready: false, trừ trường hợp cấu hình publish-not-ready-addresses. Đừng chỉ đếm số dòng endpoint mà bỏ qua conditions.

## Lab 3: Làm một replica mất readiness

Chọn một Pod cụ thể:

~~~bash
kubectl get pods -n probe-lab -l app=probe-demo -o wide
~~~

Mở port-forward đến Pod đó trong một terminal:

~~~bash
kubectl port-forward -n probe-lab pod/<pod-name> 18080:8080
~~~

Trong terminal khác, xác nhận health hiện tại rồi tắt readiness trong 30 giây:

~~~bash
curl -i http://127.0.0.1:18080/health/ready
curl -i -X POST 'http://127.0.0.1:18080/lab/ready/off?seconds=30'
~~~

Quan sát Pod và EndpointSlice:

~~~bash
kubectl get pods -n probe-lab -w
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
~~~

Trong khoảng thời gian readiness bị tắt:

- Pod vẫn Running.
- ready của container/Pod trở thành false.
- Endpoint không được chọn cho traffic mới qua Service thông thường.
- Restart count không tăng chỉ vì readiness probe thất bại.
- Sau khoảng 30 giây, ứng dụng demo bật readiness lại và Pod có thể trở thành endpoint Ready sau lần probe thành công.

Gửi lại traffic qua Service trong lúc một Pod NotReady. Các request mới nên được phục vụ bởi các replica Ready còn lại. Kết thúc port-forward bằng Ctrl+C.

Nếu Pod vẫn nhận traffic mới, kiểm tra Service selector, EndpointSlice conditions, dataplane/CNI và liệu client có đang gọi trực tiếp Pod IP hoặc giữ kết nối cũ hay không. Việc rút endpoint khỏi Service không thể hủy request đã được gửi qua một connection đang tồn tại.

## Lab 4: Làm liveness thất bại và quan sát restart

Chọn một Pod khác hoặc dùng lại Pod sau khi readiness đã phục hồi. Mở port-forward đến đúng Pod và gửi yêu cầu làm liveness thất bại:

~~~bash
kubectl port-forward -n probe-lab pod/<pod-name> 18080:8080
~~~

~~~bash
curl -i -X POST 'http://127.0.0.1:18080/lab/live/off?seconds=120'
~~~

Quan sát trạng thái và restart count:

~~~bash
kubectl get pod <pod-name> -n probe-lab -w
kubectl describe pod <pod-name> -n probe-lab
kubectl get pods -n probe-lab -o wide
~~~

Liveness probe chạy mỗi 10 giây, timeout 2 giây và cần ba lần thất bại liên tiếp. Kubelet sẽ restart container sau khi điều kiện thất bại được xác nhận. Vì ứng dụng demo làm liveness thất bại trong 120 giây, container thường bị restart trước khi bộ hẹn giờ khôi phục được chạy đến cuối.

Với Pod do Deployment quản lý, tên Pod có thể giữ nguyên khi chỉ container trong Pod restart; restart count tăng và container ID thay đổi. Nếu Pod bị xóa/thay thế, tên Pod mới sẽ khác. Phân biệt container restart với Pod replacement khi đọc kết quả.

Không dùng liveness để phát hiện database outage chung. Nếu database ngừng hoạt động, liveness của mọi replica vẫn nên thành công khi process còn sống; readiness có thể phản ánh khả năng phục vụ theo chính sách ứng dụng.

## Lab 5: Kiểm tra graceful shutdown

Graceful shutdown giúp ứng dụng ngừng nhận request mới và hoàn tất request đang chạy trước khi container kết thúc. Khi Pod bị xóa, Kubernetes bắt đầu termination, cập nhật trạng thái endpoint và gọi preStop hook nếu có. Hook hoàn tất rồi kubelet gửi SIGTERM đến process. Container bị SIGKILL nếu vượt quá termination grace period.

Trong manifest lab:

1. preStop gọi /drain, làm readiness chuyển false.
2. Ứng dụng từ chối request mới đến /whoami.
3. Kubelet gửi SIGTERM sau khi preStop hoàn tất.
4. Ứng dụng chờ 5 giây cho endpoint/dataplane cập nhật.
5. http.Server.Shutdown ngừng nhận connection mới và chờ request đang xử lý hoàn tất, tối đa 25 giây.
6. Nếu tổng thời gian vượt 40 giây, kubelet có thể kết thúc container cưỡng bức.

Theo dõi log của một Pod rồi xóa Pod đó trong namespace lab:

~~~bash
kubectl logs -f <pod-name> -n probe-lab -c app
~~~

Trong terminal khác:

~~~bash
kubectl delete pod <pod-name> -n probe-lab
kubectl get pods -n probe-lab -w
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
~~~

Kết quả mong đợi:

- Pod cũ đi vào trạng thái Terminating.
- preStop gọi /drain và ứng dụng chuyển NotReady.
- Deployment/ReplicaSet tạo Pod thay thế để duy trì số replica mong muốn.
- Service tiếp tục gửi traffic mới đến các endpoint Ready còn lại.
- Log ứng dụng ghi nhận termination signal và shutdown complete.
- Request đang xử lý có thời gian hoàn tất trong grace period.

kubectl delete pod mặc định yêu cầu graceful deletion; đây không phải mô phỏng node mất điện hoặc SIGKILL tức thời. Để thử abrupt failure cần bài fault-injection riêng trong môi trường test.

### Tạo request dài để quan sát drain

Để kiểm tra request đang chạy, có thể bổ sung một endpoint lab như /work?seconds=15 vào ứng dụng demo: handler ngủ theo thời gian yêu cầu rồi trả kết quả. Gửi một request dài qua port-forward hoặc qua Service, sau đó xóa Pod đang xử lý request. Nếu request đi qua Pod đang terminating, xác minh nó hoàn tất trước khi process thoát. Kết quả phụ thuộc client connection, thời điểm endpoint bị rút và cơ chế routing; lặp lại nhiều lần và ghi nhận trường hợp request bị ngắt.

Trong ứng dụng thật, graceful shutdown cần xử lý cả HTTP keep-alive, HTTP/2, WebSocket, streaming, background worker và message consumer. Server.Shutdown của Go chờ HTTP request thông thường nhưng không tự quản lý mọi goroutine hoặc protocol ngoài HTTP; ứng dụng phải tự dừng các worker và chờ chúng kết thúc.

## Lab 6: Rollout và phân phối traffic khi thay phiên bản

Deployment đang dùng RollingUpdate với maxUnavailable: 0 và maxSurge: 1. Khi đổi image sang phiên bản mới, controller tạo Pod mới; Pod chỉ được tính available sau khi Ready và đáp ứng minReadySeconds. Sau đó controller mới giảm số Pod cũ theo chiến lược.

Có thể kích hoạt rollout bằng cách cập nhật image sang digest release mới:

~~~bash
kubectl set image deployment/probe-demo \
  app=registry.example.net/labs/probe-demo@sha256:<new-approved-digest> \
  -n probe-lab

kubectl rollout status deployment/probe-demo -n probe-lab --timeout=180s
kubectl rollout history deployment/probe-demo -n probe-lab
~~~

Trong lúc rollout, gửi traffic qua Service và ghi nhận:

- Có bao nhiêu Pod Ready ở từng thời điểm?
- Pod mới chỉ nhận traffic sau khi readiness probe thành công chưa?
- Pod cũ có chuyển NotReady trước khi process dừng không?
- Có response 5xx hoặc connection reset không?
- Có đủ capacity cho maxSurge không?
- Rollout có bị kẹt vì startup/readiness probe, quota hoặc scheduling không?

Nếu cần rollback Deployment:

~~~bash
kubectl rollout undo deployment/probe-demo -n probe-lab
kubectl rollout status deployment/probe-demo -n probe-lab
~~~

Rollback Deployment chỉ khôi phục revision của workload nếu revision còn tồn tại. Nó không rollback database schema, message format hoặc side effect đã phát sinh.

## Lab 7: Scale và kiểm tra PodDisruptionBudget

Tăng số replica:

~~~bash
kubectl scale deployment/probe-demo --replicas=5 -n probe-lab
kubectl rollout status deployment/probe-demo -n probe-lab
kubectl get pods -n probe-lab -l app=probe-demo -o wide
~~~

Giảm về ba replica:

~~~bash
kubectl scale deployment/probe-demo --replicas=3 -n probe-lab
kubectl get pods -n probe-lab -w
~~~

Quan sát Pod bị kết thúc có preStop, chuyển readiness và shutdown theo đúng trình tự hay không. Scale do Deployment controller thực hiện không bị giới hạn theo cách giống voluntary eviction của PDB; PDB chủ yếu bảo vệ các thao tác eviction được hỗ trợ.

Nếu cluster test có node riêng cho lab và đủ capacity, có thể thử drain node chứa một Pod:

~~~bash
kubectl get pods -n probe-lab -o wide
kubectl drain <lab-node> --ignore-daemonsets
~~~

Drain có thể bị PDB chặn nếu không thể duy trì tối thiểu hai Pod available. Chỉ thực hiện trên node test đã xác định; không dùng force hoặc bỏ qua eviction để vượt PDB trong bài này. Sau kiểm tra, nếu node vẫn được giữ lại:

~~~bash
kubectl uncordon <lab-node>
~~~

PDB không bảo vệ khỏi node crash, mất điện, kernel panic hoặc mọi hình thức gián đoạn ngoài ý muốn. Nó cũng không thay thế topology spread, replica count và capacity planning.

## Đọc trạng thái khi kết quả không như mong đợi

| Triệu chứng | Kiểm tra |
|---|---|
| Pod Running nhưng NotReady | Readiness endpoint, app initialization, dependency và Pod conditions. |
| Pod restart liên tục | Liveness/startup failure, exit code, OOMKilled và container logs. |
| Pod mới không nhận traffic | Readiness, Service selector, EndpointSlice conditions và network dataplane. |
| Chỉ một Pod nhận hầu hết request | Connection reuse, số flow, session affinity, client behavior và proxy. |
| Request lỗi khi rollout | Grace period, preStop, readiness, in-flight request, maxSurge và capacity. |
| Pod Terminating quá lâu | preStop hook, finalizer, volume unmount, app shutdown và grace period. |
| Drain bị chặn | PDB status, số Pod available và node selector/affinity. |
| Liveness restart toàn bộ replica | Liveness phụ thuộc vào shared dependency hoặc timeout quá ngắn. |

Các lệnh hỗ trợ:

~~~bash
kubectl describe pod <pod-name> -n probe-lab
kubectl logs <pod-name> -n probe-lab -c app --previous
kubectl get events -n probe-lab --sort-by=.metadata.creationTimestamp
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
kubectl get pdb -n probe-lab
kubectl top pods -n probe-lab
~~~

--previous lấy log của container instance trước đó nếu kubelet còn lưu. kubectl top cần Metrics Server; thiếu metric không có nghĩa Pod không hoạt động.

## Bảng ghi nhận kết quả

Ghi lại kết quả cho từng lần chạy để so sánh giữa cấu hình:

| Thử nghiệm | Trạng thái trước | Hành động | Kết quả cần ghi |
|---|---|---|---|
| Startup | Pod mới tạo | Theo dõi startup probe | Thời gian startup, số lần probe fail trước khi thành công. |
| Readiness | Ba replica Ready | Tắt readiness một Pod | Pod vẫn Running, restart count không đổi, endpoint Ready giảm. |
| Liveness | Pod Ready | Tắt liveness một Pod | Container restart, restart count tăng, Pod trở lại Ready. |
| Load distribution | Ba endpoint Ready | Gửi nhiều connection mới | Số Pod khác nhau nhận request, tỷ lệ quan sát được. |
| Graceful shutdown | Ba replica Ready | Xóa một Pod | preStop, SIGTERM, thời gian drain và lỗi request. |
| Rollout | Phiên bản cũ phục vụ | Cập nhật image | Thời gian rollout, replica Available và error rate. |
| PDB/drain | Ba replica Ready | Drain node test | Eviction được phép hay bị chặn, số replica còn Available. |

Đo thời gian từ lúc bắt đầu hành động đến khi Pod NotReady, container restart, Pod thay thế Ready và Service ổn định. Nếu có metrics HTTP, ghi request rate, error ratio, p95/p99 latency và số request bị reset trong cửa sổ thử nghiệm.

## Tiêu chí hoàn thành

- [ ] Deployment có ba replica Ready và Service có ba endpoint Ready.
- [ ] Startup probe bảo vệ giai đoạn khởi động.
- [ ] Readiness failure loại một Pod khỏi traffic mới mà không restart container.
- [ ] Liveness failure làm container restart sau số lần thất bại đã cấu hình.
- [ ] Nhiều connection mới có thể được phục vụ bởi nhiều replica; không yêu cầu chia đều tuyệt đối.
- [ ] preStop đánh dấu ứng dụng NotReady và SIGTERM kích hoạt graceful shutdown.
- [ ] Request đang chạy được xử lý trong grace period theo thiết kế.
- [ ] Rollout giữ đủ replica Available theo chiến lược đã chọn.
- [ ] PDB và hành vi drain được quan sát, hiểu đúng giới hạn.
- [ ] Có log, event và kết quả đo để giải thích mọi sai khác.

## Dọn dẹp lab

Sau khi lưu kết quả, xóa namespace lab để loại bỏ Deployment, Service, PDB và client Pod:

~~~bash
kubectl delete namespace probe-lab
~~~

Chỉ chạy lệnh khi đã xác nhận context và namespace đúng là môi trường lab, không chứa dữ liệu hoặc tài nguyên cần giữ.

## Ghi nhớ

Startup probe bảo vệ ứng dụng khởi động chậm; readiness probe quyết định Pod có nhận traffic mới hay không; liveness probe quyết định container có cần restart hay không. Service phân phối traffic đến endpoint phù hợp, nhưng không cam kết chia đều theo từng HTTP request vì connection reuse, session affinity và dataplane ảnh hưởng kết quả.

Khi Pod kết thúc, preStop, EndpointSlice update, SIGTERM và application shutdown cần phối hợp trong termination grace period. Ứng dụng phải ngừng nhận request mới, hoàn tất request đang chạy và dừng worker an toàn. Deployment rollout strategy điều khiển cập nhật replica; PDB bảo vệ một số voluntary disruption qua Eviction API và không ngăn mọi dạng node failure. Luôn kiểm tra bằng traffic, endpoint conditions, logs, events và số liệu phục hồi trong một namespace thử nghiệm.
