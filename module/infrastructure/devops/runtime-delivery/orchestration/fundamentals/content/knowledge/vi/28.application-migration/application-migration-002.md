# Chuẩn hóa image, tín hiệu dừng và kiểm tra sức khỏe

Khi chuyển một ứng dụng vào Kubernetes, nhóm vận hành cần bảo đảm ba điều diễn ra nhất quán: mọi môi trường chạy cùng một phiên bản image đã xác định, ứng dụng có thể dừng mà không làm mất các yêu cầu đang xử lý, và cluster nhận biết chính xác khi nào container đã khởi động, sẵn sàng nhận lưu lượng hoặc thực sự gặp lỗi.

Ba điều này liên quan trực tiếp đến vòng đời workload. Image xác định phần mềm nào được chạy; tín hiệu dừng xác định cách workload rời khỏi cluster; các probe cung cấp tín hiệu để bộ điều phối quyết định có gửi lưu lượng hoặc khởi động lại container hay không. Nếu một trong ba phần được cấu hình sai, rollout có thể tạo ra lỗi gián đoạn dù image vẫn chạy được trên máy phát triển.

Bài học đặt các quyết định này trong bối cảnh chuyển ứng dụng sang nền tảng điều phối container: chuẩn hóa cách đóng gói và phát hành image, triển khai cơ chế graceful shutdown, sau đó khai báo health check để Kubernetes quản lý Pod theo trạng thái thực tế của ứng dụng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao nên phát hành image bất biến và dùng cùng một artifact giữa các môi trường.
- Xây dựng quy ước image dễ truy vết, có phiên bản, nguồn gốc và cấu hình bảo mật phù hợp.
- Mô tả trình tự Kubernetes kết thúc một Pod và vai trò của SIGTERM, preStop cùng thời gian chờ kết thúc.
- Phân biệt startup probe, readiness probe và liveness probe; chọn điều kiện kiểm tra phù hợp cho từng loại.
- Cấu hình Deployment có image, probe và chính sách dừng phù hợp với một ứng dụng HTTP.
- Kiểm tra rollout và chẩn đoán các tình huống image không tải được, Pod không Ready hoặc container liên tục khởi động lại.

## 1. Chuẩn hóa image ứng dụng

### 1.1. Image là artifact được phát hành

Container image đóng gói chương trình, runtime và các thư viện cần thiết để chạy ứng dụng. Khi triển khai qua nhiều môi trường, image nên được xem là artifact của một lần build. Cấu hình môi trường như địa chỉ dịch vụ, mức log, feature flag và thông tin xác thực được truyền khi chạy bằng ConfigMap, Secret hoặc cơ chế cấu hình tương ứng.

Cách làm này tạo ra quy trình nhất quán:

1. CI build image từ một revision của mã nguồn.
2. CI kiểm tra image, gắn metadata và đẩy image lên registry.
3. Môi trường kiểm thử triển khai artifact đã build.
4. Sau khi được chấp thuận, môi trường production triển khai chính artifact đó.
5. Mỗi lần phát hành đều có thể truy ngược về revision và digest tương ứng.

Nếu mỗi môi trường tự build một image riêng, kết quả build có thể khác nhau do dependency, thời điểm build hoặc cấu hình build. Khi sự cố xảy ra, nhóm vận hành khó xác định liệu khác biệt đến từ mã nguồn hay từ artifact.

### 1.2. Đặt tên, gắn tag và cố định digest

Một tên image thường có dạng:

**<registry>/<namespace>/<application>:<version>**

Ví dụ:

**registry.example.com/platform/orders-api:2.4.1**

Tag giúp con người nhận biết phiên bản, nhưng tag có thể bị registry cho phép trỏ sang nội dung khác. Vì vậy, tag không phải định danh bất biến. Kubernetes có thể tải image theo digest:

**registry.example.com/platform/orders-api@sha256:<digest>**

Digest được tính từ nội dung image, do đó xác định chính xác artifact. Một manifest phát hành có thể lưu cả tag dễ đọc trong hồ sơ release và digest dùng trong cấu hình triển khai.

Các quy tắc thực tế:

- Dùng tag phiên bản có quy ước rõ ràng, chẳng hạn **2.4.1**, thay vì chỉ dùng **latest**.
- Ghi lại digest sau khi push image và triển khai theo digest trong môi trường cần tính tái lập cao.
- Không ghi đè một tag release đã công bố. Nếu nội dung thay đổi, phát hành phiên bản mới.
- Cố định phiên bản hoặc digest của image nền trong Dockerfile và quản lý việc nâng cấp image nền như một thay đổi có kiểm soát.
- Dùng cùng digest ở staging và production để bảo đảm hai môi trường chạy cùng artifact.
- Với registry riêng, cấu hình quyền truy cập qua imagePullSecrets hoặc cơ chế danh tính workload được nền tảng hỗ trợ.

imagePullPolicy cũng cần phù hợp với cách định danh image. Với digest hoặc tag phiên bản bất biến, IfNotPresent thường phù hợp vì node có thể tái sử dụng image đã tải. Nếu dùng tag có thể thay đổi, Always yêu cầu kubelet kiểm tra registry khi khởi chạy; tuy vậy, đây vẫn không phải cách tốt để quản lý phiên bản vì cùng một manifest có thể chạy nội dung khác nhau ở những thời điểm khác nhau.

### 1.3. Tạo image nhỏ, có thể tái lập và dễ bảo trì

Một Dockerfile tốt tách bước build khỏi môi trường runtime. Multi-stage build giúp chỉ đưa binary hoặc các file cần thiết vào image cuối, giảm kích thước và bề mặt tấn công.

Ví dụ minh họa cho một dịch vụ Go:

~~~dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/orders ./cmd/orders

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/orders /orders

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders"]
~~~

Tên image nền trong ví dụ minh họa cách tách build stage và runtime stage. Trong pipeline thực tế, cần cố định image nền theo digest đã được phê duyệt và cập nhật digest có chủ đích. Với ứng dụng cần chứng thư, timezone, shell hoặc thư viện hệ thống, hãy chọn runtime image đáp ứng đúng nhu cầu; image nhỏ nhất không phải lúc nào cũng là lựa chọn phù hợp nhất.

Các nguyên tắc nên áp dụng:

- Chỉ cài dependency runtime cần thiết; không đưa compiler, cache package hoặc công cụ debug vào image production nếu không cần.
- Khóa dependency bằng lockfile và dùng lệnh cài đặt tái lập, chẳng hạn npm ci thay vì cài dependency theo phiên bản trôi nổi.
- Không đưa mật khẩu, token, private key hoặc file cấu hình môi trường vào image hay build argument có thể bị lưu trong layer.
- Chạy ứng dụng bằng user không phải root khi có thể; đặt quyền file phù hợp với user đó.
- Dùng dạng JSON/exec cho ENTRYPOINT hoặc CMD để tiến trình ứng dụng nhận tín hiệu hệ điều hành trực tiếp.
- Gắn nhãn OCI như source, revision và version để hỗ trợ truy vết. Pipeline có thể bổ sung SBOM, kết quả quét lỗ hổng và chữ ký image theo chính sách phát hành của tổ chức.

Ví dụ metadata có thể được gắn bằng các nhãn OCI:

~~~dockerfile
LABEL org.opencontainers.image.source="https://example.com/platform/orders-api"
LABEL org.opencontainers.image.version="2.4.1"
LABEL org.opencontainers.image.revision="0123456789abcdef"
~~~

Các giá trị trên phải lấy từ pipeline và revision thực tế. Không nên tự nhập một revision cố định vào Dockerfile rồi quên cập nhật khi phát hành.

### 1.4. Tách cấu hình khỏi image

Một image có thể được triển khai ở nhiều môi trường nếu cấu hình được đưa vào lúc chạy. Ví dụ:

- ConfigMap chứa cấu hình không bí mật như mức log, tên vùng hoặc địa chỉ endpoint nội bộ.
- Secret chứa mật khẩu, token và chứng thư cần thiết.
- Resource requests/limits và số replica được quản lý trong manifest hoặc lớp cấu hình triển khai.
- Không build image riêng chỉ để thay đổi URL của một dịch vụ phụ thuộc.

Cấu hình nên được quản lý theo phiên bản và quyền truy cập phù hợp. Khi Secret thay đổi, cần xác định ứng dụng có tự nạp lại cấu hình hay cần rollout Pod mới.

## 2. Tín hiệu dừng và graceful shutdown

### 2.1. Vì sao container cần xử lý tín hiệu dừng

Kubernetes thường xuyên kết thúc Pod trong các hoạt động như rollout phiên bản mới, scale down, thay node hoặc xóa workload. Việc container bị kết thúc là một phần bình thường của vòng đời hệ thống.

Nếu tiến trình bị dừng ngay lập tức, ứng dụng có thể:

- Ngắt kết nối khi đang xử lý request.
- Bỏ dở tác vụ hoặc message đã nhận nhưng chưa ghi kết quả.
- Không flush log, metric hoặc dữ liệu đang nằm trong buffer.
- Để lại giao dịch hoặc trạng thái trung gian chưa được giải phóng.
- Trả lỗi cho client trong thời gian rollout.

Graceful shutdown cho ứng dụng cơ hội ngừng nhận việc mới, hoàn thành việc đang xử lý trong giới hạn thời gian, đóng kết nối và thoát có kiểm soát.

### 2.2. Trình tự kết thúc Pod

Khi Kubernetes nhận yêu cầu xóa Pod, Pod chuyển sang trạng thái kết thúc. Endpoint controller cập nhật trạng thái endpoint để Service ngừng chọn Pod đó cho lưu lượng mới; việc cập nhật và lan truyền thay đổi có độ trễ tùy thành phần mạng và thời điểm quan sát.

Nếu container khai báo lifecycle hook, kubelet chạy preStop trước khi gửi tín hiệu dừng. Sau khi hook hoàn tất, kubelet gửi tín hiệu kết thúc, thông thường là SIGTERM, đến tiến trình trong container. Ứng dụng cần xử lý tín hiệu này và thoát trước khi hết terminationGracePeriodSeconds. Nếu quá thời hạn, tiến trình còn lại có thể bị kết thúc bằng SIGKILL.

Có thể hình dung trình tự như sau:

~~~mermaid
sequenceDiagram
    participant API as Kubernetes API
    participant K as Kubelet
    participant EP as Endpoint controller
    participant APP as Ứng dụng trong container

    API->>K: Yêu cầu kết thúc Pod
    API->>EP: Pod chuyển sang trạng thái terminating
    EP->>EP: Cập nhật endpoint để ngừng nhận lưu lượng mới
    K->>APP: Chạy preStop nếu được khai báo
    K->>APP: Gửi SIGTERM
    APP->>APP: Ngừng nhận request mới
    APP->>APP: Hoàn thành request và tác vụ đang chạy
    APP->>APP: Flush dữ liệu, đóng kết nối
    APP-->>K: Tiến trình thoát
    Note over K,APP: Nếu hết thời gian chờ, kubelet có thể gửi SIGKILL
~~~

Các bước cập nhật endpoint và thực thi hook có thể diễn ra gần như đồng thời ở các thành phần khác nhau. Ứng dụng vì thế vẫn cần tự chuyển sang trạng thái draining và từ chối công việc mới; không nên giả định rằng mọi proxy hoặc client đã ngừng gửi lưu lượng ngay khi nhận SIGTERM.

### 2.3. Bảo đảm tiến trình nhận được SIGTERM

Tiến trình chính trong container thường được quản lý như PID 1. Nếu Dockerfile dùng shell form hoặc một shell wrapper không chuyển tiếp tín hiệu, tiến trình ứng dụng có thể không nhận SIGTERM đúng cách.

Dạng exec truyền tiến trình ứng dụng trực tiếp làm entrypoint:

~~~dockerfile
ENTRYPOINT ["/orders"]
~~~

Nếu cần shell để chuẩn bị môi trường, script khởi chạy nên thay thế chính nó bằng ứng dụng bằng lệnh exec:

~~~sh
#!/bin/sh
set -eu

# Thực hiện bước chuẩn bị cần thiết tại đây.
exec /orders
~~~

Ứng dụng cũng phải đăng ký xử lý SIGTERM. Khi nhận tín hiệu, handler nên chuyển trạng thái nội bộ sang draining, ngừng nhận request mới, chờ các request đang chạy trong một giới hạn xác định, rồi đóng tài nguyên. Chỉ thêm terminationGracePeriodSeconds mà không xử lý tín hiệu trong ứng dụng sẽ không tạo ra graceful shutdown.

### 2.4. Chọn thời gian kết thúc và dùng preStop đúng cách

terminationGracePeriodSeconds là thời gian tối đa dành cho quá trình kết thúc Pod. Giá trị mặc định thường là 30 giây; workload có request dài, tác vụ nền hoặc quy trình flush dữ liệu có thể cần thời gian khác.

Khi chọn giá trị, hãy tính đến:

- Thời gian tối đa để một request đang chạy hoàn tất.
- Thời gian chờ queue hoặc message consumer dừng nhận việc mới.
- Thời gian đóng connection pool và flush dữ liệu.
- Độ trễ lan truyền thay đổi endpoint qua các thành phần mạng.
- Khoảng dự phòng để ứng dụng thoát trước khi hết grace period.

preStop hữu ích khi ứng dụng cần một hành động trước SIGTERM, ví dụ gọi endpoint nội bộ để bật chế độ draining. Hook này không thay thế signal handler. Thời gian chạy hook cũng nằm trong grace period, vì vậy một hook chờ quá lâu có thể làm giảm thời gian ứng dụng còn lại để hoàn tất công việc.

Ví dụ một ứng dụng cung cấp endpoint /internal/drain để chuyển readiness sang false:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: http
            scheme: HTTP
~~~

Endpoint /internal/drain phải được chính ứng dụng triển khai. Khi được gọi, ứng dụng đánh dấu trạng thái draining để readiness probe thất bại, từ chối request mới theo cách phù hợp và cho các request đang chạy thời gian hoàn tất. Sau đó kubelet gửi SIGTERM để ứng dụng thực hiện bước đóng tài nguyên cuối cùng.

Không nên thêm preStop chỉ để làm manifest trông đầy đủ. Một khoảng chờ cố định có thể hữu ích trong một số hệ thống để endpoint thay đổi được lan truyền, nhưng nó tiêu thụ grace period và không bảo đảm mọi tầng mạng đã cập nhật. Nếu dùng lệnh shell trong hook, cần bảo đảm image có shell; các image distroless thường không có shell. HTTP hook hoặc một chương trình nhỏ có sẵn trong image có thể phù hợp hơn.

## 3. Kiểm tra sức khỏe của container

Kubernetes cần biết container có khởi động xong không, có nên nhận request không và có cần khởi động lại không. Ba trạng thái này khác nhau nên Kubernetes cung cấp ba loại probe riêng.

### 3.1. Startup probe: ứng dụng đã khởi động xong chưa?

Startup probe xác định quá trình khởi động của ứng dụng đã hoàn tất hay chưa. Nó hữu ích với ứng dụng cần thời gian dài để nạp dữ liệu, dựng cache, khởi tạo runtime hoặc thực hiện migration nội bộ.

Khi đã cấu hình startup probe, Kubernetes chưa chạy readiness và liveness probe cho container cho đến khi startup probe thành công. Nếu startup probe thất bại liên tiếp đến ngưỡng cấu hình, container bị khởi động lại.

Startup probe tránh việc liveness probe kết luận nhầm rằng một ứng dụng khởi động chậm là ứng dụng bị treo.

Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~

Với periodSeconds: 5 và failureThreshold: 30, ứng dụng có khoảng thời gian kiểm tra xấp xỉ 150 giây trước khi bị coi là không khởi động thành công. Hãy chọn ngưỡng dựa trên thời gian khởi động đo được và giới hạn vận hành, không đặt giá trị lớn tùy ý để che giấu lỗi khởi động.

### 3.2. Readiness probe: ứng dụng đã sẵn sàng nhận lưu lượng chưa?

Readiness probe cho biết Pod có thể phục vụ request tại thời điểm hiện tại hay không. Khi probe thất bại, Pod được đánh dấu NotReady và endpoint tương ứng không được chọn cho lưu lượng Service thông thường. Container vẫn chạy; Kubernetes không khởi động lại container chỉ vì readiness probe thất bại.

Readiness nên phản ánh khả năng phục vụ thực tế. Một dịch vụ HTTP có thể kiểm tra:

- Server đã mở listener và hoàn tất khởi tạo.
- Ứng dụng chưa ở trạng thái draining.
- Các thành phần bắt buộc để xử lý request đang hoạt động.
- Tài nguyên nội bộ cần thiết đã sẵn sàng.

Không nên đưa mọi dependency bên ngoài vào readiness một cách máy móc. Ví dụ, nếu một dịch vụ có thể tiếp tục phục vụ request đọc cache khi một hệ thống báo cáo phụ trợ tạm thời lỗi, readiness không nhất thiết phải thất bại chỉ vì hệ thống báo cáo đó không truy cập được. Hãy kiểm tra những dependency thực sự quyết định khả năng phục vụ của request.

Ví dụ:

~~~yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
~~~

Endpoint readiness nên trả trạng thái thành công khi ứng dụng nhận việc mới được. Khi bắt đầu shutdown, endpoint này cần chuyển sang trạng thái thất bại để Pod ngừng nhận lưu lượng mới.

### 3.3. Liveness probe: ứng dụng còn hoạt động đúng không?

Liveness probe giúp phát hiện container mà tiến trình vẫn tồn tại nhưng ứng dụng không còn tiến triển, chẳng hạn event loop bị deadlock hoặc server không thể xử lý request. Khi liveness thất bại liên tiếp đến ngưỡng, kubelet khởi động lại container.

Liveness không nên kiểm tra một dependency từ xa có thể lỗi tạm thời, chẳng hạn database dùng chung hoặc API của nhà cung cấp. Nếu database gặp sự cố, mọi Pod có thể đồng loạt thất bại liveness và tự khởi động lại, làm tăng tải khi hệ thống phụ thuộc đang phục hồi. Liveness nên tập trung vào khả năng hoạt động của chính tiến trình và những điều kiện nội bộ cần thiết để tiến trình tiếp tục chạy.

Ví dụ:

~~~yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Endpoint liveness nên nhẹ, nhanh và không thực hiện truy vấn sâu qua nhiều dịch vụ. Nếu server vẫn xử lý được health request và event loop còn hoạt động, endpoint có thể trả thành công ngay cả khi một dependency phụ trợ đang tạm thời không khả dụng.

### 3.4. So sánh ba loại probe

| Probe | Câu hỏi cần trả lời | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Container bị khởi động lại khi vượt ngưỡng thất bại |
| Readiness | Pod có thể nhận lưu lượng mới ngay lúc này không? | Pod bị đánh dấu NotReady và ngừng được chọn làm endpoint phục vụ |
| Liveness | Tiến trình còn hoạt động đủ tốt để tiếp tục chạy không? | Container bị khởi động lại khi vượt ngưỡng thất bại |

Không nên dùng cùng một endpoint cho cả ba loại chỉ vì dễ cấu hình. Một endpoint duy nhất thường không thể diễn đạt đúng ba câu hỏi khác nhau. Ví dụ, database mất kết nối có thể khiến readiness thất bại nhưng không nhất thiết là lý do để liveness khởi động lại tiến trình.

### 3.5. Các kiểu kiểm tra được Kubernetes hỗ trợ

- **HTTP GET:** kubelet gọi một đường dẫn HTTP trên container. Phù hợp với ứng dụng web có endpoint health riêng. Phản hồi HTTP từ 200 đến 399 được xem là thành công.
- **TCP socket:** kubelet thử mở kết nối TCP đến cổng đã khai báo. Cách này xác nhận cổng có thể kết nối, nhưng không xác nhận ứng dụng xử lý giao thức ở tầng cao hơn đúng cách.
- **Exec:** kubelet chạy một lệnh trong container. Lệnh kết thúc với mã 0 được xem là thành công. Cần cân nhắc chi phí tạo tiến trình và bảo đảm lệnh có mặt trong image.
- **gRPC:** dùng health checking protocol của gRPC khi ứng dụng và phiên bản Kubernetes hỗ trợ. Cần cấu hình service health tương ứng trong ứng dụng.

periodSeconds quy định khoảng cách giữa các lần kiểm tra; timeoutSeconds giới hạn thời gian chờ một lần kiểm tra; failureThreshold quy định số lần thất bại liên tiếp trước khi áp dụng hành động; successThreshold quy định số lần thành công liên tiếp để phục hồi trạng thái. Với startup và liveness, successThreshold phải là 1. Các probe cũng có thể dùng initialDelaySeconds, nhưng startup probe thường là cách rõ ràng hơn để mô hình hóa ứng dụng khởi động chậm.

## 4. Manifest Deployment tham khảo

Ví dụ sau kết hợp image được cố định bằng digest, chạy bằng user không phải root, ba loại probe và cơ chế dừng có kiểm soát. Digest trong ví dụ chỉ minh họa cú pháp; khi triển khai phải thay bằng digest thực tế của image đã được CI phát hành.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/platform/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          envFrom:
            - configMapRef:
                name: orders-api-config
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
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
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
      volumes:
        - name: tmp
          emptyDir: {}
~~~

Manifest này giả định ứng dụng lắng nghe cổng 8080 và triển khai đủ bốn endpoint được khai báo. /health/startup báo thành công sau khi khởi tạo xong; /health/ready phản ánh khả năng nhận request mới; /health/live phản ánh sức khỏe của tiến trình; /internal/drain chuyển ứng dụng sang chế độ dừng nhận việc mới. Nếu ứng dụng không ghi file vào /tmp, có thể bỏ volume mount tương ứng. Nếu runtime cần thư mục ghi khác, phải khai báo volume và quyền truy cập phù hợp trước khi bật filesystem chỉ đọc.

maxUnavailable: 0 giúp giữ số Pod khả dụng trong rollout, nhưng cần cluster có đủ tài nguyên để tạo Pod mới trước khi thay Pod cũ. Nếu không đủ tài nguyên, rollout có thể chờ. Chính sách rollout phải được chọn cùng với capacity, readiness và thời gian khởi động của ứng dụng.

## 5. Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| ImagePullBackOff hoặc ErrImagePull | Sai tên image, digest không tồn tại, registry yêu cầu xác thực hoặc node không truy cập được registry | Kiểm tra image trong Pod spec, sự kiện Pod và cấu hình quyền tải image |
| CrashLoopBackOff | Ứng dụng thoát khi khởi động, cấu hình sai, thiếu dependency hoặc probe thất bại liên tục | Đọc log hiện tại và log của lần chạy trước; kiểm tra sự kiện và ngưỡng startup/liveness |
| Pod chạy nhưng 0/1 Ready | Readiness endpoint trả lỗi, sai path/port hoặc dependency bắt buộc chưa sẵn sàng | Gọi endpoint từ trong Pod, đối chiếu probe và log ứng dụng |
| Pod bị restart khi database tạm lỗi | Liveness kiểm tra database hoặc dependency dùng chung | Tách điều kiện readiness khỏi liveness; chỉ restart khi chính tiến trình không còn hoạt động |
| Request lỗi trong lúc rollout | Ứng dụng không xử lý SIGTERM, readiness chưa chuyển false, thời gian drain quá ngắn hoặc endpoint cập nhật chậm | Theo dõi EndpointSlice, log shutdown và thời gian request đang chạy |
| Pod mất quá lâu để kết thúc | preStop bị treo, ứng dụng không thoát hoặc grace period quá dài | Kiểm tra hook, signal handler và thời gian thực tế cần để drain |
| Image chạy được ở staging nhưng khác hành vi ở production | Hai môi trường dùng tag trôi nổi hoặc build artifact riêng | So sánh digest, revision và cấu hình runtime của hai môi trường |

Một số lệnh hữu ích khi chẩn đoán:

~~~bash
# Xem trạng thái và sự kiện chi tiết của Pod
kubectl describe pod <pod-name>

# Xem log của container hiện tại
kubectl logs <pod-name> -c app

# Xem log của lần chạy trước sau khi container restart
kubectl logs <pod-name> -c app --previous

# Theo dõi rollout của Deployment
kubectl rollout status deployment/orders-api

# Theo dõi Pod trong lúc rollout
kubectl get pods -l app=orders-api -w

# Theo dõi endpoint mà Service sử dụng
kubectl get endpointslices -l kubernetes.io/service-name=orders-api -w

# Xem các sự kiện mới nhất trong namespace
kubectl get events --sort-by=.lastTimestamp
~~~

Khi probe thất bại, hãy xác định probe nào thất bại và hành động mà Kubernetes thực hiện. Readiness thất bại làm Pod ngừng nhận lưu lượng qua Service; liveness hoặc startup thất bại đến ngưỡng có thể làm container khởi động lại. Phân biệt hai tình huống này giúp tránh tăng ngưỡng probe một cách tùy tiện và che khuất lỗi thật.

## 6. Kiểm chứng trước khi chuyển workload sang môi trường tiếp theo

Một quy trình kiểm chứng nên bao gồm cả artifact, trạng thái phục vụ và quá trình kết thúc:

1. **Xác minh artifact:** đối chiếu tag, digest, revision và nguồn image với kết quả CI. Xác nhận image có thể tải từ registry bằng danh tính mà cluster sử dụng.
2. **Kiểm tra cấu hình chạy:** xác nhận ConfigMap/Secret tồn tại, user trong container có quyền đọc cấu hình và ứng dụng không phụ thuộc vào file chỉ có trên máy phát triển.
3. **Kiểm tra khởi động:** triển khai Pod mới và theo dõi startup probe. Đo thời gian khởi động thực tế để chọn ngưỡng phù hợp.
4. **Kiểm tra readiness:** xác nhận Pod chỉ trở thành Ready sau khi có thể phục vụ request. Làm dependency bắt buộc tạm thời không khả dụng trong môi trường kiểm thử để xác minh hành vi readiness dự kiến.
5. **Kiểm tra liveness:** mô phỏng một tình trạng treo nội bộ có kiểm soát nếu môi trường cho phép, rồi xác nhận kubelet chỉ khởi động lại khi liveness thất bại đến ngưỡng.
6. **Kiểm tra shutdown:** gửi yêu cầu xóa một Pod trong khi tạo lưu lượng thử nghiệm. Xác nhận Pod ngừng nhận request mới, request đang xử lý có đủ thời gian hoàn tất, ứng dụng đóng tài nguyên và không bị SIGKILL trong điều kiện bình thường.
7. **Kiểm tra rollout:** quan sát số Pod Ready, EndpointSlice và tỷ lệ lỗi của client khi thay phiên bản. Xác nhận rollback có thể triển khai lại digest của phiên bản trước.

Không kiểm tra graceful shutdown chỉ bằng cách chạy container rồi nhấn Ctrl+C trên máy cá nhân. Hành vi cần được xác minh trong môi trường có kubelet, Service và cơ chế cập nhật endpoint tương tự môi trường triển khai thật.

## Checklist triển khai

- [ ] Image có tên registry và namespace rõ ràng; tag thể hiện phiên bản phát hành.
- [ ] Manifest production dùng digest đã được xác minh.
- [ ] Các môi trường dùng cùng artifact; cấu hình được truyền khi chạy.
- [ ] Image không chứa secret; tiến trình chạy bằng user phù hợp và chỉ có quyền cần thiết.
- [ ] Entrypoint chuyển tiếp SIGTERM đến tiến trình ứng dụng.
- [ ] Ứng dụng ngừng nhận việc mới, hoàn tất công việc đang chạy và đóng tài nguyên khi shutdown.
- [ ] terminationGracePeriodSeconds đủ cho thời gian drain đã đo.
- [ ] Startup, readiness và liveness probe trả lời ba câu hỏi riêng biệt.
- [ ] Liveness không phụ thuộc vào dịch vụ bên ngoài có thể lỗi tạm thời.
- [ ] Endpoint readiness chuyển sang không sẵn sàng khi ứng dụng draining.
- [ ] Rollout và xóa Pod đã được kiểm tra dưới lưu lượng thử nghiệm.
- [ ] Nhóm vận hành biết cách đọc Pod events, log lần chạy trước và EndpointSlice khi có sự cố.

Khi các quy ước này được áp dụng đồng bộ, mỗi lần phát hành có thể truy vết đến một artifact xác định, Pod có thể tham gia và rời khỏi Service theo trạng thái thực tế, còn Kubernetes có đủ tín hiệu để khởi động, đưa lưu lượng vào hoặc phục hồi container đúng lúc.

