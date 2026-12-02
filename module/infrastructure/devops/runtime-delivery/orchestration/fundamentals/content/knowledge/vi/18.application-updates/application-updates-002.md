# Phân biệt thay tiến trình tại chỗ với tạo workload từ phiên bản mới

Khi cần đưa thay đổi vào một ứng dụng đang chạy, có hai cách tiếp cận thường bị nhầm lẫn. Cách thứ nhất tác động trực tiếp đến tiến trình hiện tại: nạp lại cấu hình hoặc khởi động lại tiến trình trong môi trường đang tồn tại. Cách thứ hai tạo workload mới từ image và cấu hình phiên bản mới, kiểm tra khả năng phục vụ rồi chuyển traffic và kết thúc workload cũ.

Trong Kubernetes, cách thứ hai thường được triển khai bằng cách cập nhật Pod template của Deployment để controller tạo ReplicaSet và Pod mới. Đây là cơ sở của rolling update, canary và blue-green deployment. Cách thứ nhất vẫn hữu ích với ứng dụng hỗ trợ hot reload hoặc khi cần khởi động lại một tiến trình, nhưng nó không tương đương với việc phát hành một workload mới.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách cluster duy trì trạng thái mong muốn và quản lý vòng đời workload. Phân biệt hai cách cập nhật giúp chọn đúng cơ chế, tránh cấu hình chạy lệch với manifest, kiểm soát thời gian gián đoạn và có thể quay lui khi phiên bản mới gặp lỗi.

## 1. Hai cách cập nhật khác nhau ở đâu?

### Thay tiến trình tại chỗ

Thay tiến trình tại chỗ là thao tác trên môi trường đang chạy. Ứng dụng có thể nhận tín hiệu để nạp lại cấu hình, hoặc tiến trình bị dừng rồi một tiến trình mới chạy lại trong cùng container.

Ví dụ:

- Gửi SIGHUP cho server để nạp lại file cấu hình nếu ứng dụng hỗ trợ.
- Gọi endpoint quản trị để làm mới routing table hoặc chứng chỉ.
- Dùng process supervisor khởi động lại tiến trình con trong cùng container.
- Restart container sau khi tiến trình chính thoát.

Các thao tác này không nhất thiết tạo Pod mới hoặc thay image. Nếu chỉ reload cấu hình, PID và phần lớn trạng thái trong bộ nhớ của tiến trình có thể được giữ nguyên. Nếu restart tiến trình, trạng thái RAM của tiến trình mất và chương trình khởi động lại từ binary/config hiện có.

### Tạo workload từ phiên bản mới

Tạo workload mới nghĩa là mô tả một phiên bản ứng dụng mới trong trạng thái mong muốn, thường gồm image mới, cấu hình mới và Pod template mới. Controller tạo Pod mới theo template, chờ chúng sẵn sàng rồi thay thế Pod cũ theo chiến lược cập nhật.

Ví dụ:

- Build image mới từ source code đã review.
- Gắn tag phiên bản hoặc digest bất biến.
- Cập nhật image trong Deployment.
- Kubernetes tạo ReplicaSet mới và các Pod mới.
- Service chuyển traffic đến các endpoint Ready theo selector.
- Pod cũ được kết thúc theo tiến độ rollout.

### So sánh nhanh

| Tiêu chí | Thay tiến trình tại chỗ | Tạo workload từ phiên bản mới |
|---|---|---|
| Đối tượng thay đổi | Cấu hình hoặc tiến trình bên trong môi trường đang chạy | Pod template, image và cấu hình khai báo |
| Pod UID | Thường giữ nguyên nếu chỉ reload/restart process hoặc container | Pod mới có UID mới |
| Image | Thường giữ image hiện tại | Có thể dùng image phiên bản mới |
| Trạng thái RAM | Reload có thể giữ; restart process thì mất | Pod mới bắt đầu với RAM mới |
| IP Pod | Thường giữ nếu Pod không bị thay thế | Pod mới thường có IP mới |
| Khả năng kiểm tra trước khi nhận traffic | Hạn chế nếu thao tác trực tiếp trên replica đang phục vụ | Có thể kiểm tra readiness của Pod mới trước khi chuyển traffic |
| Khả năng quay lui | Phụ thuộc cơ chế ứng dụng và cách lưu cấu hình | Có revision của controller, image và manifest để triển khai lại |
| Tính tái lập | Dễ tạo khác biệt giữa môi trường chạy và khai báo | Dễ tái lập từ image và cấu hình đã version hóa |
| Trường hợp phù hợp | Reload cấu hình có hỗ trợ, làm mới tài nguyên không đổi binary | Phát hành code, runtime, dependency hoặc cấu hình cần rollout |

Không có nghĩa reload tại chỗ luôn sai hoặc rollout luôn cần thiết. Điều quan trọng là hiểu thao tác nào thực sự thay đổi và trạng thái nào sẽ mất.

## 2. Phân biệt reload, process restart, container restart và Pod replacement

Các thuật ngữ “restart ứng dụng” thường được dùng chung, nhưng Kubernetes quản lý chúng ở những lớp khác nhau.

| Thao tác | Tiến trình | Container | Pod | Điều thường được giữ lại |
|---|---|---|---|---|
| Hot reload cấu hình | Cùng tiến trình, nạp lại một phần cấu hình | Giữ | Giữ | PID, phần lớn RAM và volume |
| Restart process con bằng supervisor | Process mới | Container giữ nguyên | Giữ | Pod, volume; RAM của process cũ mất |
| Process chính thoát và kubelet restart container | Process mới | Container instance mới | Thường giữ Pod UID | Pod spec, Pod IP và volume; writable layer của container được tạo lại |
| Xóa Pod do controller quản lý | Process mới | Container mới | Pod mới | PVC có thể gắn lại; RAM, Pod IP và emptyDir của Pod cũ mất |
| Deployment rollout | Process mới trong Pod mới | Container mới | Pod mới | Dữ liệu ở dịch vụ ngoài và volume bền vững theo cấu hình |

### Hot reload

Hot reload chỉ hoạt động nếu ứng dụng có logic đọc lại cấu hình hoặc thay thế tài nguyên đang dùng một cách an toàn. Một số server có thể mở file cấu hình mới, xác thực nội dung, tạo cấu hình runtime mới rồi chuyển request sang cấu hình mới. Nếu file không hợp lệ, ứng dụng có thể giữ cấu hình cũ và báo lỗi.

Hot reload thường phù hợp với:

- Cấu hình logging hoặc mức log.
- Bảng routing hoặc danh sách endpoint.
- Chứng chỉ TLS khi ứng dụng hỗ trợ reload an toàn.
- Feature flag hoặc quy tắc nghiệp vụ có thể thay đổi độc lập với binary.

Không phải mọi thay đổi cấu hình đều có thể reload. Thay đổi cổng lắng nghe, cấu trúc thread pool, schema nội bộ hoặc thư viện đã nạp có thể yêu cầu restart.

### Restart process

Restart process tạo một tiến trình mới từ executable và môi trường hiện có. Nó có thể khắc phục một số trạng thái bị kẹt hoặc nạp lại cấu hình chỉ đọc lúc khởi động. RAM, connection pool, cache cục bộ và request đang xử lý của process cũ bị mất.

Nếu tiến trình được supervisor quản lý, container có thể tiếp tục chạy trong lúc process con được thay thế. Nếu process chính của container thoát, runtime báo trạng thái container đã kết thúc và kubelet áp dụng restart policy của Pod.

### Container restart

Khi container restart trong cùng Pod, Pod UID và Pod IP thường vẫn giữ nguyên, nhưng container instance và tiến trình bên trong được tạo lại. Volume gắn vào Pod vẫn còn; writable layer thuộc container được tạo lại. Dữ liệu trong RAM mất. Dữ liệu ở emptyDir còn trong vòng đời Pod.

### Pod replacement

Khi Pod bị xóa và controller tạo Pod mới, Pod mới có UID và IP riêng, container mới và filesystem tạm mới. Pod mới được tạo từ Pod template hiện tại của controller. PVC có thể được gắn lại nếu storage class, access mode, topology và trạng thái volume cho phép.

Điểm quan trọng: lệnh restart container không tự động cập nhật image hoặc cấu hình Pod template. Muốn phát hành phiên bản mới có kiểm soát, cần cập nhật trạng thái mong muốn và để controller tạo workload từ phiên bản đó.

## 3. Vì sao cập nhật workload mới phù hợp với mô hình khai báo?

Kubernetes hoạt động theo mô hình khai báo. Người vận hành mô tả trạng thái mong muốn; controller liên tục so sánh trạng thái thực tế với trạng thái đó và điều chỉnh để hội tụ.

Với Deployment:

- Deployment giữ số replica và Pod template mong muốn.
- ReplicaSet đại diện cho một phiên bản Pod template.
- ReplicaSet tạo hoặc xóa Pod để đạt số replica được yêu cầu.
- Service chọn các Pod phù hợp với selector và chuyển traffic đến endpoint sẵn sàng.

Khi image hoặc một trường trong Pod template thay đổi, Deployment nhận ra template mới và tạo ReplicaSet mới. Controller điều phối rollout giữa ReplicaSet cũ và mới.

~~~mermaid
flowchart TD
    M["Manifest / GitOps source"] --> D["Deployment: desired Pod template v2"]
    D --> R2["ReplicaSet v2"]
    R2 --> P2A["Pod v2 A"]
    R2 --> P2B["Pod v2 B"]
    D --> R1["ReplicaSet v1"]
    R1 --> P1["Pod v1"]
    P2A --> H["Readiness checks"]
    P2B --> H
    H --> S["Service endpoints"]
    P1 --> S
    D -->|"rollout complete"| X["Scale down ReplicaSet v1"]
~~~

Sơ đồ minh họa giai đoạn chuyển tiếp: Pod cũ và mới có thể cùng tồn tại. Chỉ Pod đáp ứng điều kiện endpoint mới nhận traffic thông thường; cấu hình rollout quyết định tốc độ thay thế và mức gián đoạn cho phép.

### Khai báo là nguồn sự thật

Nếu sửa file trong container bằng lệnh shell, thay binary thủ công hoặc đổi cấu hình trực tiếp trên một Pod, trạng thái thực tế có thể lệch với manifest. Pod bị thay thế sau đó sẽ được tạo lại từ template cũ và thao tác thủ công biến mất.

Với GitOps, controller còn có thể liên tục đồng bộ cluster về trạng thái trong repository. Thay đổi trực tiếp ngoài Git có thể bị ghi đè. Vì vậy, thay đổi phiên bản nên được ghi vào source of truth, review và triển khai qua pipeline hoặc GitOps controller.

## 4. Image phiên bản mới và tính bất biến

Một rollout chỉ đáng tin khi biết chính xác image nào được triển khai.

### Tránh phụ thuộc vào tag có thể thay đổi

Tag như `latest`, `stable` hoặc `prod` có thể được registry trỏ sang nội dung khác theo thời gian. Nếu nhiều node kéo cùng tag ở các thời điểm khác nhau, chúng có thể chạy các image khác nhau dù Pod template hiển thị cùng một chuỗi tag.

Nên dùng:

- Tag phiên bản duy nhất theo release, ví dụ `orders-api:2.4.1`.
- Tốt hơn nữa, pin image theo digest SHA-256 để tham chiếu đúng nội dung artifact.
- Quy trình build tạo provenance và chữ ký nếu hệ thống yêu cầu xác minh nguồn gốc.
- Registry policy ngăn ghi đè tag release đã phát hành.

Ví dụ:

~~~yaml
containers:
  - name: api
    image: registry.example.com/orders-api:2.4.1
~~~

Hoặc tham chiếu theo digest:

~~~yaml
containers:
  - name: api
    image: registry.example.com/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest ví dụ ở trên chỉ minh họa định dạng; khi triển khai phải dùng digest thật do registry trả về.

### ImagePullPolicy không cập nhật container đang chạy

ImagePullPolicy quyết định hành vi kéo image khi container được tạo. Nó không làm container đang chạy tự thay đổi khi tag trong registry đổi.

- `IfNotPresent`: dùng image đã có trên node nếu phù hợp với reference.
- `Always`: khi khởi động container, kubelet hỏi registry để phân giải reference; với tag có thể thay đổi, nội dung được phân giải tại thời điểm pull.
- `Never`: không kéo từ registry; image phải có sẵn trên node.

Nếu Pod template không đổi, thay nội dung của tag trong registry không tự kích hoạt Deployment rollout. Muốn rollout có kiểm soát, hãy cập nhật reference trong Pod template, tốt nhất bằng tag duy nhất hoặc digest.

## 5. Điều gì tạo ra một Deployment rollout?

Deployment rollout xảy ra khi Pod template trong `.spec.template` thay đổi. Những thay đổi thường gặp:

- Image container.
- Environment variables hoặc tham chiếu ConfigMap/Secret.
- Command, args, ports hoặc volume mounts.
- Labels/annotations trong Pod template.
- Probe, resource requests/limits hoặc security context.
- ServiceAccount hoặc scheduling constraints.

Thay đổi metadata của Deployment bên ngoài Pod template không nhất thiết tạo ReplicaSet mới. Nếu cần kích hoạt rollout để Pod đọc cấu hình mới, thay đổi cần được phản ánh trong Pod template, ví dụ thêm checksum của ConfigMap/Secret vào annotation.

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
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
      annotations:
        config-revision: "2026-12-02-01"
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

Annotation `config-revision` là ví dụ về cách ghi nhận phiên bản cấu hình trong Pod template. Trong pipeline thực tế, có thể dùng checksum được tạo từ nội dung cấu hình thay vì chuỗi ngày giờ thủ công.

## 6. RollingUpdate và Recreate

Deployment hỗ trợ hai chiến lược cập nhật chính.

### RollingUpdate

RollingUpdate tạo Pod mới và giảm Pod cũ theo từng đợt. Đây là chiến lược phổ biến để giảm downtime.

Hai tham số quan trọng:

- `maxSurge`: số Pod vượt quá số replica mong muốn có thể tồn tại trong rollout.
- `maxUnavailable`: số Pod có thể không sẵn sàng trong rollout.

Ví dụ ba replica với `maxSurge: 1` và `maxUnavailable: 0` cho phép tạo thêm tối đa một Pod và yêu cầu giữ đủ ba Pod sẵn sàng trong tiến trình rollout. Điều này cần cluster có đủ CPU, memory, quota, IP và capacity scheduling cho Pod mới.

RollingUpdate có thể làm phiên bản cũ và mới chạy đồng thời. Ứng dụng, API, message format và database schema phải tương thích trong giai đoạn này.

### Recreate

Recreate kết thúc các Pod hiện tại trước khi tạo Pod mới. Chiến lược này phù hợp khi hai phiên bản không thể chạy đồng thời, chẳng hạn ứng dụng chỉ cho phép một instance truy cập tài nguyên độc quyền hoặc hai phiên bản không tương thích về định dạng file dùng chung.

Đổi lại, dịch vụ có thể có khoảng downtime trong khi Pod mới khởi động và trở nên Ready. Recreate không tự bảo vệ dữ liệu; ứng dụng vẫn cần lưu state bền vững và có kế hoạch phục hồi.

### So sánh

| Tiêu chí | RollingUpdate | Recreate |
|---|---|---|
| Pod cũ và mới cùng tồn tại | Có thể | Không theo quy trình chiến lược |
| Downtime | Có thể giảm mạnh nếu có đủ replica và readiness đúng | Thường có khoảng gián đoạn |
| Nhu cầu capacity | Cần capacity cho Pod surge | Có thể cần ít capacity đồng thời hơn |
| Tương thích phiên bản | Phải hỗ trợ coexistence | Không cần coexist trong thời gian cập nhật, nhưng vẫn cần tương thích dữ liệu |
| Trường hợp phù hợp | API stateless, service có thể chạy nhiều replica | Ứng dụng single-instance hoặc không tương thích khi chạy song song |

## 7. Readiness quyết định khi nào Pod mới nhận traffic

Pod mới không nên nhận traffic ngay khi container process vừa khởi động. Nó có thể cần nạp cấu hình, kết nối database, khởi tạo cache hoặc kiểm tra dependency.

Readiness probe cho biết Pod có thể nhận request mới hay không. Khi readiness thất bại, Pod bị loại khỏi tập endpoint sẵn sàng của Service. Khi probe thành công, endpoint có thể được đưa trở lại.

Lưu ý:

- Readiness không restart container.
- Liveness mới là probe khiến kubelet restart container khi thất bại liên tiếp theo ngưỡng.
- Startup probe dành cho quá trình khởi động dài; trong thời gian startup probe chưa thành công, readiness và liveness chưa bắt đầu.
- Readiness endpoint nên phản ánh khả năng phục vụ, không chỉ trả HTTP 200 cố định.
- Dependency tùy chọn không nhất thiết phải làm Pod NotReady nếu ứng dụng có thể graceful-degrade.

Nếu Pod mới không Ready, Deployment có thể không giảm thêm Pod cũ theo tiến độ mong đợi. Điều này bảo vệ dịch vụ nhưng cũng có thể làm rollout bị treo; cần xem Events, probe, image pull và capacity.

## 8. Graceful termination của workload cũ

Khi Pod cũ được thay thế, Kubernetes gửi tín hiệu dừng cho container theo quy trình termination. Ứng dụng nên bắt SIGTERM để:

1. Ngừng nhận request hoặc công việc mới.
2. Đánh dấu readiness false và drain traffic.
3. Hoàn tất request đang xử lý trong giới hạn thời gian.
4. Commit dữ liệu hoặc lưu checkpoint.
5. Đóng connection pool, consumer và tài nguyên.
6. Thoát trước khi hết `terminationGracePeriodSeconds`.

`preStop` có thể khởi động logic drain trước khi SIGTERM được gửi. Thời gian chạy hook nằm trong grace period, vì vậy phải tính tổng thời gian drain và shutdown. Nếu tiến trình không thoát đúng hạn, runtime có thể gửi SIGKILL.

Không nên dựa vào việc Service ngừng chọn endpoint là đủ để kết thúc request đang chạy. Kết nối keep-alive hoặc request đã được chuyển đến Pod cũ có thể vẫn tồn tại trong giai đoạn chuyển tiếp. Ứng dụng cần xử lý drain ở tầng server.

Với worker, khi dừng phải ngừng nhận message mới, hoàn tất hoặc trả lại công việc chưa commit, cập nhật checkpoint và ack đúng thứ tự. Consumer cần idempotent vì message có thể được gửi lại sau khi worker cũ bị dừng.

## 9. Cấu hình và Secret trong quá trình cập nhật

Không phải mọi thay đổi ConfigMap/Secret đều tự động tạo Pod mới.

### Environment variables

Giá trị được nạp vào environment khi container khởi động. Nếu ConfigMap hoặc Secret được sửa, environment của tiến trình đang chạy không tự thay đổi. Cần tạo Pod mới hoặc ứng dụng có cơ chế khác để lấy cấu hình mới.

### Volume mount

Kubernetes có thể cập nhật nội dung projected ConfigMap/Secret volume sau một khoảng thời gian đồng bộ. Ứng dụng phải đọc lại file để sử dụng nội dung mới. Mount qua `subPath` không nhận cập nhật tự động theo cơ chế này.

### Cách triển khai có kiểm soát

- Version hóa cấu hình hoặc tính checksum từ nội dung ConfigMap/Secret.
- Ghi checksum/revision vào annotation trong Pod template để tạo rollout.
- Chỉ cập nhật Secret thông qua secret manager hoặc pipeline được kiểm soát.
- Kiểm tra readiness sau khi Pod mới nạp cấu hình.
- Tránh ghi secret rõ vào annotation, label hoặc log.

Nếu ứng dụng hỗ trợ hot reload, có thể dùng cơ chế reload thay cho rollout đối với một số loại cấu hình. Cần xác nhận ứng dụng đã nạp cấu hình thành công và có cách quay lại cấu hình trước nếu nội dung mới lỗi.

## 10. Giữ tương thích khi phiên bản cũ và mới cùng chạy

Rolling update không chuyển tất cả replica cùng một thời điểm. Trong một khoảng thời gian, client có thể gọi Pod phiên bản cũ hoặc mới. Vì vậy, các thành phần chia sẻ cần tương thích ngược và tiến.

### API compatibility

- Không xóa field request/response đang được client cũ sử dụng ngay trong rollout.
- Thêm field mới theo cách client cũ có thể bỏ qua.
- Nếu thay đổi semantics, dùng versioning hoặc feature flag.
- Kiểm tra các client nội bộ, job và worker vẫn còn chạy phiên bản cũ.

### Database schema compatibility

Dùng quy trình expand-and-contract:

1. Thêm cột/bảng mới nhưng chưa xóa cấu trúc cũ.
2. Triển khai code có thể làm việc với cả schema cũ và mới.
3. Backfill dữ liệu và kiểm tra.
4. Chuyển toàn bộ workload sang phiên bản mới.
5. Sau khi chắc chắn không còn consumer cũ, mới xóa cấu trúc cũ trong release riêng.

### Message compatibility

Nếu producer mới gửi event format mới trong khi consumer cũ còn chạy, consumer cũ phải bỏ qua field không biết hoặc schema phải có version. Không nên thay đổi ý nghĩa field hiện có mà không có bước chuyển đổi.

### Feature flag

Feature flag giúp tách phát hành code khỏi thời điểm bật tính năng. Có thể triển khai code mới nhưng giữ chức năng tắt, quan sát metrics rồi bật dần. Flag cũng cần có owner và kế hoạch xóa sau khi chuyển đổi để tránh tích lũy nhánh logic cũ.

## 11. Canary và blue-green deployment

RollingUpdate là chiến lược thay replica theo tiến độ. Canary và blue-green là cách điều phối traffic ở cấp cao hơn, thường dùng hai nhóm workload hoặc routing rule riêng.

### Canary

Canary đưa một tỷ lệ nhỏ traffic đến phiên bản mới trước. Nếu metrics và error rate đạt tiêu chí, tăng dần tỷ lệ; nếu không, chuyển traffic về phiên bản ổn định.

~~~mermaid
flowchart TD
    C["Client traffic"] --> G["Gateway / traffic router"]
    G -->|"90%"| V1["Stable workload v1"]
    G -->|"10%"| V2["Canary workload v2"]
    V1 --> M["Metrics and SLO"]
    V2 --> M
    M --> D{"Healthy?"}
    D -->|"Yes"| P["Increase v2 traffic"]
    D -->|"No"| R["Return traffic to v1"]
~~~

Canary cần cách chia traffic rõ ràng, metrics có thể phân biệt phiên bản và ngưỡng dừng. Chỉ chạy một Pod mới nhưng Service chọn ngẫu nhiên mọi endpoint chưa chắc tạo ra tỷ lệ canary ổn định.

### Blue-green

Blue-green duy trì hai môi trường/workload:

- Blue là phiên bản hiện đang phục vụ.
- Green là phiên bản mới được triển khai và kiểm tra riêng.
- Khi Green đạt tiêu chí, router hoặc Service selector chuyển traffic sang Green.
- Blue được giữ lại trong thời gian quan sát để có thể chuyển ngược nhanh.

Blue-green cần capacity để chạy đồng thời hai phiên bản và cần xử lý tương thích dữ liệu. Chuyển traffic về Blue không đảo ngược các thay đổi database hoặc side effect đã được phiên bản Green tạo ra.

## 12. Rollback và giới hạn của việc quay lui

Deployment lưu lịch sử revision của Pod template. Có thể xem trạng thái và lịch sử:

~~~bash
kubectl rollout status deployment/orders-api -n shop
kubectl rollout history deployment/orders-api -n shop
kubectl rollout history deployment/orders-api -n shop --revision=3
~~~

Quay về revision trước:

~~~bash
kubectl rollout undo deployment/orders-api -n shop
~~~

Hoặc triển khai lại một image reference đã biết:

~~~bash
kubectl set image deployment/orders-api api=registry.example.com/orders-api:2.4.0 -n shop
kubectl rollout status deployment/orders-api -n shop
~~~

Trong môi trường GitOps, thay đổi rollback nên được ghi vào Git hoặc source of truth để controller không đồng bộ phiên bản lỗi trở lại. `kubectl rollout undo` tác động đến Deployment trong cluster; nếu Git vẫn khai báo phiên bản mới, GitOps controller có thể đưa trạng thái về phiên bản đó.

Rollback Pod template không tự động:

- Khôi phục dữ liệu database đã biến đổi.
- Hoàn tác giao dịch hoặc message đã phát.
- Thu hồi secret hoặc certificate đã thay.
- Khôi phục file đã ghi lên PVC/object storage.
- Đảo ngược side effect với hệ thống đối tác.

Vì vậy, rollback cần đi cùng migration tương thích, backup, forward-fix hoặc quy trình phục hồi dữ liệu. Không chạy migration phá hủy schema nếu chưa có kế hoạch tương thích và khôi phục.

## 13. Theo dõi tiến độ và chẩn đoán rollout

Các lệnh thường dùng:

~~~bash
kubectl get deployment orders-api -n shop
kubectl rollout status deployment/orders-api -n shop
kubectl rollout history deployment/orders-api -n shop
kubectl get replicasets -n shop -l app=orders-api
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe deployment orders-api -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

### Pod mới không khởi động

Kiểm tra:

- Image reference có tồn tại và node có kéo được image không.
- Registry credential, DNS và network.
- Pod có bị Pending do thiếu CPU/memory, quota, taint/toleration hoặc affinity không.
- ConfigMap, Secret, volume và ServiceAccount có tồn tại không.
- Container command/args và application log.

### Pod chạy nhưng không Ready

Kiểm tra readiness endpoint, startup duration, dependency, cache warmup và Events. Nếu readiness quá nghiêm ngặt, Pod có thể không bao giờ nhận traffic. Nếu readiness quá dễ, Pod chưa phục vụ được đã nhận request.

### Rollout bị kẹt

Kiểm tra:

- Pod mới có ImagePullBackOff, CrashLoopBackOff hoặc Pending không.
- `maxSurge` có vượt capacity không.
- `maxUnavailable` có khiến quá ít replica phục vụ không.
- Probe có cấu hình sai port/path hoặc timeout không.
- Admission policy hoặc quota có từ chối Pod mới không.
- `progressDeadlineSeconds` có bị vượt không.

### Rollback nhưng lỗi vẫn còn

Kiểm tra database schema, ConfigMap/Secret, message format, external side effects và dữ liệu đã ghi. Deployment undo chỉ đưa Pod template về revision trước; nó không đảm bảo mọi dependency đã quay lại trạng thái trước đó.

## 14. Quy trình phát hành workload mới

Một quy trình có thể áp dụng cho Deployment:

1. **Build:** build image từ commit đã review; tạo tag release và digest.
2. **Verify:** chạy test, scan và xác minh provenance/signature theo chính sách.
3. **Prepare:** cập nhật manifest/Helm values/Kustomize/GitOps source với image digest và cấu hình mới.
4. **Review:** kiểm tra thay đổi Pod template, quyền, resource requests/limits, probe và rollout strategy.
5. **Deploy:** áp dụng thay đổi qua pipeline hoặc GitOps.
6. **Observe:** theo dõi rollout status, readiness, error rate, latency, restart, saturation và business metrics.
7. **Promote:** nếu dùng canary, tăng traffic theo các ngưỡng đã định.
8. **Complete:** xác nhận replica mới sẵn sàng, workload cũ đã kết thúc và revision được ghi nhận.
9. **Rollback hoặc forward-fix:** nếu tiêu chí thất bại, chuyển về phiên bản đã xác minh hoặc phát hành bản sửa tương thích.

Không nên chỉ kiểm tra trạng thái Pod là Running. Running cho biết container đang chạy; Ready mới thể hiện Pod đáp ứng readiness condition và có thể được Service sử dụng theo cấu hình.

## 15. Chọn cách cập nhật theo tình huống

| Tình huống | Cách phù hợp | Lý do |
|---|---|---|
| Thay đổi mức log mà ứng dụng hỗ trợ reload | Hot reload | Không cần thay binary hoặc Pod |
| Cập nhật chứng chỉ có cơ chế reload an toàn | Reload hoặc rollout có kiểm soát | Chọn theo khả năng ứng dụng và yêu cầu audit |
| Sửa lỗi code hoặc cập nhật thư viện | Image mới và rollout | Cần artifact mới, kiểm tra readiness và có revision |
| Thay runtime/base image | Image mới và rollout | Toàn bộ môi trường chạy thay đổi |
| Thay environment variable | Tạo Pod mới từ template mới | Environment của process đang chạy không tự cập nhật |
| Cập nhật file ConfigMap được mount | Reload file hoặc rollout | Phụ thuộc ứng dụng có đọc lại file và kiểu mount |
| Hai phiên bản không thể chạy đồng thời | Recreate hoặc kế hoạch migration riêng | Tránh xung đột khi coexist, chấp nhận downtime nếu cần |
| Phát hành có rủi ro cao | Canary hoặc blue-green | Giới hạn blast radius và có điểm dừng rõ |
| Cần thay process bị kẹt nhưng không đổi code/config | Restart process/container theo cơ chế phù hợp | Tác động hẹp, nhưng không phải release phiên bản mới |

## 16. Những nhầm lẫn thường gặp

**“Restart Pod là cập nhật image mới.”** Pod được tạo lại từ Pod template hiện tại. Nếu template vẫn tham chiếu image cũ, Pod mới vẫn dùng image cũ.

**“Đổi tag trong registry sẽ làm Pod đang chạy đổi binary.”** Container đang chạy không tự kéo hoặc thay image. Cần thay Pod template để kích hoạt rollout.

**“kubectl rollout restart khởi động lại process trong cùng Pod.”** Lệnh này kích hoạt rollout bằng cách thay đổi Pod template, khiến Deployment tạo Pod mới.

**“Pod Running là có thể nhận traffic.”** Running không thay thế readiness. Pod có thể đang chạy nhưng chưa khởi tạo xong hoặc chưa kết nối được dependency.

**“RollingUpdate không bao giờ có downtime.”** Thiếu capacity, readiness sai, ứng dụng không tương thích phiên bản hoặc lỗi dependency vẫn có thể gây gián đoạn.

**“Rollback Deployment sẽ hoàn tác toàn bộ release.”** Rollback chủ yếu phục hồi Pod template. Database, message, dữ liệu lưu trữ và side effect ngoài cluster cần kế hoạch riêng.

**“Sửa file bên trong container là một bản phát hành.”** Thay đổi thủ công có thể mất khi container/Pod bị thay thế và không được ghi nhận trong source of truth.

**“Hot reload luôn an toàn hơn restart.”** Reload một phần cấu hình có thể tạo trạng thái không nhất quán nếu ứng dụng không áp dụng nguyên tử hoặc không kiểm tra cấu hình mới.

## 17. Tự kiểm tra

1. Hot reload, process restart, container restart và Pod replacement khác nhau thế nào về PID, RAM, filesystem và Pod UID?
2. Vì sao thay nội dung của image tag trong registry không tự kích hoạt Deployment rollout?
3. Trường nào của Deployment thay đổi để tạo ReplicaSet mới?
4. Khi nào nên chọn RollingUpdate và khi nào nên chọn Recreate?
5. Vì sao readiness probe quan trọng khi Pod cũ và mới cùng tồn tại?
6. Một phiên bản mới đổi schema database. Cần làm gì để Pod cũ và mới cùng hoạt động trong thời gian rollout?
7. Vì sao `kubectl rollout undo` không đủ để khôi phục một release đã thay đổi dữ liệu?
8. Nếu dùng GitOps, vì sao cần ghi rollback vào source of truth thay vì chỉ chạy lệnh trong cluster?
9. Hãy chọn cách cập nhật cho một thay đổi logging, một bản vá code và một thay đổi environment variable; giải thích lý do.

Thay tiến trình tại chỗ phù hợp với những thay đổi mà ứng dụng hỗ trợ nạp lại hoặc cần khởi động lại trong cùng môi trường. Tạo workload từ phiên bản mới phù hợp với phát hành code, runtime và cấu hình khai báo. Khi dùng Deployment rollout, image bất biến, readiness, graceful termination, tương thích giữa phiên bản và kế hoạch rollback, cluster có thể thay workload theo từng bước mà vẫn kiểm soát được trạng thái dịch vụ.
