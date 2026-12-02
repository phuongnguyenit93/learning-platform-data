# Quản lý tác vụ khởi tạo trước khi ứng dụng chính hoạt động

Một ứng dụng thường cần hoàn tất một số việc trước khi có thể phục vụ yêu cầu: chuẩn bị tệp cấu hình, tạo thư mục, điều chỉnh quyền trên volume, tải dữ liệu khởi tạo hoặc xác nhận một dịch vụ phụ thuộc đã sẵn sàng. Nếu đưa toàn bộ các bước này vào tiến trình chính, việc khởi động ứng dụng sẽ khó kiểm soát và khó phân biệt lỗi chuẩn bị với lỗi nghiệp vụ.

Kubernetes cung cấp **init container** để chạy các tác vụ chuẩn bị đó trong vòng đời của Pod. Init container thông thường chạy trước các container ứng dụng, hoàn tất thành công rồi mới cho phép bước tiếp theo bắt đầu. Nhờ vậy, người vận hành có thể mô tả thứ tự khởi tạo ngay trong Pod template và để kubelet thực thi theo cùng một quy tắc trên các node.

Trong module **DevOps Orchestration Fundamentals**, init container là một phần của quản lý vòng đời workload: cluster cần đưa Pod qua giai đoạn chuẩn bị trước khi ứng dụng chính hoạt động, đồng thời theo dõi lỗi, thử lại và thay thế Pod khi cần. Bài học này tập trung vào cách khai báo, phối hợp, giới hạn và chẩn đoán các tác vụ khởi tạo đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò và thứ tự thực thi của init container trong một Pod.
- Chọn trường hợp phù hợp để dùng init container và phân biệt nó với container ứng dụng hoặc sidecar chạy lâu dài.
- Chia sẻ dữ liệu giữa init container và ứng dụng bằng volume của Pod.
- Thiết kế tác vụ khởi tạo có thể chạy lại an toàn, có giới hạn thời gian và có log rõ ràng.
- Theo dõi trạng thái init container và tìm nguyên nhân khi Pod chưa khởi động container ứng dụng.

## 1. Init container giải quyết vấn đề gì?

Một Pod có thể chứa nhiều container ứng dụng và một danh sách `initContainers`. Init container thông thường được chạy trước các container trong trường `containers`. Kubernetes thực thi các init container theo thứ tự khai báo: init container đầu tiên phải kết thúc thành công thì init container kế tiếp mới bắt đầu; tất cả init container phải hoàn tất thành công trước khi các container ứng dụng được khởi chạy.

Ví dụ, một dịch vụ web có thể cần:

- Chép tệp cấu hình từ ConfigMap sang một volume dùng chung và chuẩn hóa quyền đọc.
- Chờ DNS và endpoint của một dịch vụ phụ thuộc có thể truy cập.
- Tải bộ dữ liệu hoặc chứng thư công khai cần thiết vào volume tạm.
- Kiểm tra một điều kiện tiền đề đơn giản trước khi khởi chạy tiến trình chính.

Init container có thể dùng image khác với ứng dụng chính. Vì mỗi tác vụ được đóng gói riêng, image chuẩn bị có thể chỉ chứa các công cụ cần thiết như shell, `wget`, `cp` hoặc tiện ích kiểm tra. Ứng dụng chính không cần mang theo toàn bộ công cụ đó.

Init container chạy trong cùng Pod với container ứng dụng nên có thể sử dụng mạng của Pod và những volume được khai báo cho Pod. Cách phổ biến để truyền kết quả chuẩn bị là ghi tệp vào `emptyDir` hoặc volume thích hợp, sau đó mount volume đó vào container ứng dụng.

## 2. Thứ tự và vòng đời thực thi

Khi Pod đã được scheduler phân công đến node, kubelet trên node bắt đầu thực hiện Pod specification. Với init container thông thường, luồng cơ bản là:

1. Kubelet chuẩn bị các volume và môi trường cần thiết cho Pod.
2. Init container đầu tiên được tạo và chạy.
3. Khi tiến trình của init container kết thúc với mã thoát `0`, kubelet đánh dấu nó hoàn tất và chuyển sang init container tiếp theo.
4. Nếu một init container thất bại, kubelet thử khởi chạy lại theo chính sách restart của Pod.
5. Khi tất cả init container hoàn tất thành công, kubelet mới khởi chạy các container ứng dụng trong `containers`.
6. Kubelet tiếp tục giám sát container ứng dụng và cập nhật trạng thái Pod.

```mermaid
flowchart TD
    A[Pod duoc gan node] --> B[Kubelet chuan bi volume va sandbox]
    B --> C[Chay init container 1]
    C --> D{Exit code = 0?}
    D -->|Khong| E[Thu chay lai theo restart policy]
    E --> C
    D -->|Co| F{Con init container?}
    F -->|Co| G[Chay init container tiep theo]
    G --> D
    F -->|Khong| H[Khoi chay container ung dung]
    H --> I[Theo doi readiness va vong doi ung dung]
```

Thứ tự này áp dụng cho init container thông thường. Chúng không chạy song song với nhau và không chạy đồng thời với container ứng dụng. Nếu một init container chờ mãi vì dependency không sẵn sàng, ứng dụng chính sẽ chưa được khởi chạy.

### Điều gì xảy ra khi init container thất bại?

Hành vi thử lại phụ thuộc vào `restartPolicy` của Pod:

- Với `Always` hoặc `OnFailure`, kubelet tiếp tục thử chạy init container cho đến khi nó hoàn tất thành công.
- Với `Never`, nếu init container thất bại, Pod được đánh dấu `Failed` thay vì thử lại init container trong Pod đó.

Pod do Deployment quản lý thường dùng `restartPolicy: Always`. Với Job, Pod thường dùng `OnFailure` hoặc `Never` tùy cách thiết kế. Nếu một Pod bị thay thế bằng Pod mới, các init container của Pod mới sẽ chạy lại từ đầu. Vì vậy, tác vụ khởi tạo cần chịu được việc thực thi lặp lại; không nên giả định một lệnh init chỉ chạy đúng một lần trên toàn cluster.

Khi container ứng dụng bị restart bên trong cùng Pod, điều đó không đồng nghĩa toàn bộ Pod được tạo lại. Cần phân biệt việc tiến trình ứng dụng restart với việc Pod bị xóa và tạo mới. Trạng thái hoàn tất của init container thuộc vòng đời Pod và được kubelet theo dõi.

## 3. Khai báo init container trong Pod template

Init container được khai báo trong trường `spec.initContainers`, cùng cấp với `spec.containers` của Pod. Mỗi phần tử có các thuộc tính quen thuộc như `name`, `image`, `command`, `args`, `env`, `resources`, `securityContext` và `volumeMounts`.

Ví dụ tối giản:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  restartPolicy: OnFailure
  initContainers:
    - name: prepare-workdir
      image: busybox:1.36
      command: ["sh", "-c"]
      args: ["mkdir -p /work/reports && chmod 0750 /work/reports"]
      volumeMounts:
        - name: workdir
          mountPath: /work
  containers:
    - name: worker
      image: registry.example.com/analytics/report-worker:1.0.0
      volumeMounts:
        - name: workdir
          mountPath: /work
  volumes:
    - name: workdir
      emptyDir: {}
```

Init container tạo thư mục trong `emptyDir`; container `worker` nhìn thấy cùng nội dung tại `/work` sau khi init container hoàn tất. `emptyDir` tồn tại trong vòng đời Pod và bị xóa khi Pod bị loại bỏ khỏi node. Nếu dữ liệu phải tồn tại qua lần thay thế Pod, cần dùng PersistentVolume hoặc một hệ thống lưu trữ phù hợp.

Các container trong cùng Pod chia sẻ mạng của Pod. Tuy nhiên, filesystem riêng của từng container không tự động được chia sẻ; muốn truyền tệp giữa chúng phải mount cùng một volume. Cũng cần bảo đảm UID/GID và quyền truy cập tệp được init container tạo ra tương thích với user mà ứng dụng chính sử dụng.

## 4. Những mẫu tác vụ khởi tạo thường gặp

### Chuẩn bị cấu hình hoặc dữ liệu tạm

Một init container có thể chép tệp từ ConfigMap sang `emptyDir`, ghép các tệp cấu hình mẫu với thông tin không nhạy cảm hoặc tạo cấu trúc thư mục mà ứng dụng cần. Cách này hữu ích khi ứng dụng cần một bố cục file cụ thể nhưng đội ngũ vẫn muốn quản lý nguồn cấu hình bằng resource Kubernetes.

Nếu ConfigMap được cập nhật sau khi init container đã hoàn tất, tệp đã chép vào `emptyDir` không tự thay đổi. Muốn áp dụng nội dung mới, cần tạo lại Pod hoặc thiết kế cơ chế reload riêng. Điều này cần được tính đến trong quy trình rollout cấu hình.

### Chờ dịch vụ phụ thuộc sẵn sàng

Một init container có thể kiểm tra endpoint của database, API nội bộ hoặc dịch vụ khác trước khi cho ứng dụng chính chạy. Nên dùng DNS/service name thay vì IP Pod cố định, vì Pod có thể được thay thế và địa chỉ IP có thể thay đổi.

Việc chờ phải có timeout hoặc số lần thử hữu hạn. Nếu init container chờ vô hạn, Pod có thể bị kẹt ở trạng thái khởi tạo và không bao giờ chạy ứng dụng chính. Đồng thời, kiểm tra kết nối thành công chỉ chứng minh endpoint phản hồi theo phép thử; nó không bảo đảm schema, quyền truy cập hoặc dữ liệu nghiệp vụ đã sẵn sàng.

### Kiểm tra và chuẩn bị điều kiện đơn giản

Init container có thể xác minh một tệp bắt buộc tồn tại, kiểm tra định dạng cấu hình hoặc chuẩn bị quyền trên volume. Những thao tác này nên ngắn gọn, có kết quả rõ ràng và trả mã thoát khác `0` khi không thể hoàn tất.

Với các tác vụ thay đổi dữ liệu quan trọng như migration database, cần thận trọng khi chạy trong init container của Deployment nhiều replica. Mỗi Pod mới có thể chạy cùng migration đồng thời. Nếu công cụ migration không có khóa điều phối và tính idempotent, các Pod có thể xung đột hoặc thực hiện thay đổi lặp. Tác vụ migration dùng chung thường phù hợp hơn với Job hoặc một bước phát hành riêng được điều phối một lần, có kiểm soát thứ tự và khả năng phục hồi.

## 5. Ví dụ: chuẩn bị cấu hình rồi chờ database

Giả sử dịch vụ `catalog` cần đọc tệp `/etc/catalog/app.yaml` và chỉ bắt đầu sau khi database có thể trả lời health endpoint. ConfigMap cung cấp tệp cấu hình nguồn; init container thứ nhất chép tệp sang `emptyDir`; init container thứ hai kiểm tra database với số lần thử hữu hạn; cuối cùng container ứng dụng chính sử dụng tệp đã chuẩn bị.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
data:
  app.yaml: |
    http:
      port: 8080
    logging:
      level: info
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      volumes:
        - name: source-config
          configMap:
            name: catalog-config
        - name: runtime-config
          emptyDir: {}
      initContainers:
        - name: prepare-config
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - cp /source/app.yaml /work/app.yaml && chmod 0444 /work/app.yaml
          volumeMounts:
            - name: source-config
              mountPath: /source
              readOnly: true
            - name: runtime-config
              mountPath: /work
        - name: wait-for-database
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              for i in $(seq 1 60); do
                if wget -q -T 2 -O /dev/null http://database:8080/readyz; then
                  echo "database is ready"
                  exit 0
                fi
                sleep 2
              done
              echo "database did not become ready in time" >&2
              exit 1
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.1.0
          args: ["--config=/etc/catalog/app.yaml"]
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/catalog
              readOnly: true
```

Trong ví dụ:

1. `prepare-config` mount ConfigMap ở `/source`, chép `app.yaml` vào volume `runtime-config` và đặt quyền đọc.
2. Chỉ sau khi bước đầu thành công, `wait-for-database` mới bắt đầu. Nó gọi endpoint của Service `database` tối đa 60 lần, mỗi lần có timeout ngắn và nghỉ giữa các lần thử.
3. Khi database phản hồi thành công, init container kết thúc với mã `0`; kubelet mới khởi chạy container `catalog`.
4. Container `catalog` mount cùng volume ở `/etc/catalog` và đọc tệp đã chuẩn bị.

Service `database` trong ví dụ phải tồn tại trong namespace tương ứng và cung cấp endpoint `/readyz` trên cổng `8080`. Nếu database chỉ có TCP port mà không có HTTP health endpoint, cần thay phép thử bằng công cụ phù hợp với giao thức đó. Không nên giả định một image tối giản có sẵn mọi tiện ích mạng.

Không đặt tác vụ chờ vào một dependency mà chính nó lại chờ ứng dụng trong cùng Pod khởi động. Ví dụ, nếu init container chờ một Service chỉ có endpoint từ container ứng dụng của chính Pod đó, có thể tạo vòng phụ thuộc: init chưa hoàn tất nên ứng dụng chưa chạy, Service không có endpoint sẵn sàng, init tiếp tục chờ. Hãy thiết kế dependency theo hướng có thể khởi động độc lập.

## 6. Khác biệt giữa init container, container ứng dụng và sidecar

| Loại container | Thời điểm và vòng đời | Mục đích điển hình |
|---|---|---|
| Init container thông thường | Chạy tuần tự trước container ứng dụng và phải kết thúc thành công | Chuẩn bị file, kiểm tra tiền điều kiện, chờ dependency |
| Container ứng dụng | Chạy sau khi toàn bộ init container thông thường hoàn tất | Chạy tiến trình chính của workload |
| Sidecar | Chạy cùng ứng dụng trong suốt thời gian Pod hoạt động | Proxy, agent log, đồng bộ hoặc hỗ trợ liên tục |

Init container thông thường không phù hợp để chạy daemon cần tồn tại cùng ứng dụng. Nếu cần proxy, agent hoặc tiến trình hỗ trợ chạy lâu dài, hãy dùng sidecar. Kubernetes cũng hỗ trợ **restartable init container** (native sidecar): container được khai báo trong `initContainers` với `restartPolicy: Always` và tiếp tục chạy cùng các container ứng dụng. Loại này có ngữ nghĩa khác init container thông thường; cần xác nhận phiên bản Kubernetes và cấu hình cluster hỗ trợ trước khi sử dụng.

Init container thông thường không hỗ trợ các probe `startupProbe`, `readinessProbe`, `livenessProbe` hoặc lifecycle hook như container ứng dụng. Kết quả hoàn tất của nó được xác định qua trạng thái tiến trình và mã thoát. Do đó, một init container cần tự quản lý timeout, retry và báo lỗi rõ ràng trong script của mình.

## 7. Tài nguyên và bảo mật cho tác vụ khởi tạo

Init container có thể cần tài nguyên khác đáng kể so với ứng dụng chính. Ví dụ, bước giải nén dữ liệu có thể cần nhiều CPU hoặc memory trong thời gian ngắn, trong khi ứng dụng chỉ cần mức nhỏ hơn khi chạy ổn định.

Với init container thông thường, scheduler phải tính đến yêu cầu tài nguyên của chúng. Theo cách tính cơ bản cho mỗi loại tài nguyên, yêu cầu hiệu lực của Pod là giá trị lớn hơn giữa tổng request của các container ứng dụng và request lớn nhất của một init container; Pod overhead, nếu có, được cộng theo quy tắc tương ứng. Vì vậy, một init container có request memory rất cao có thể khiến Pod không được lập lịch dù container ứng dụng sử dụng ít bộ nhớ.

Một số nguyên tắc bảo mật cần áp dụng:

- Chọn image init nhỏ, có nguồn tin cậy và phiên bản có thể truy vết.
- Chạy bằng user không phải root nếu tác vụ không cần quyền cao; tránh `privileged` và capability dư thừa.
- Chỉ mount những ConfigMap, Secret và volume thật sự cần thiết; mount read-only khi có thể.
- Không in token, mật khẩu hoặc nội dung Secret ra stdout/stderr vì log có thể được nhiều người đọc.
- Nếu cần ghi vào volume dùng chung, giới hạn đường dẫn và quyền ghi của init container.
- Cấp quyền truy cập API tối thiểu. Nếu init container không cần gọi Kubernetes API, cân nhắc không mount service account token tự động cho Pod.

Các container trong cùng Pod chia sẻ danh tính ServiceAccount ở cấp Pod và các volume được khai báo cho Pod. Không nên xem init container là một ranh giới bảo mật độc lập với container ứng dụng.

## 8. Thiết kế tác vụ khởi tạo có thể chạy lại an toàn

Kubernetes có thể thử chạy lại init container khi nó thất bại và có thể tạo Pod mới trong quá trình tự phục hồi hoặc rollout. Vì vậy, tác vụ khởi tạo cần được thiết kế theo các nguyên tắc sau:

**Idempotent (có thể thực thi lặp lại):** chạy lại cùng một thao tác không làm hỏng trạng thái đã chuẩn bị. Ví dụ, tạo thư mục bằng `mkdir -p`, chép file theo cách có thể ghi đè an toàn và kiểm tra điều kiện trước khi thay đổi.

**Có timeout và giới hạn thử lại:** việc chờ dịch vụ hoặc tải dữ liệu cần có thời hạn rõ ràng. Khi hết thời hạn, init container nên kết thúc với mã lỗi và thông báo nguyên nhân thay vì chờ vô hạn.

**Có log dễ chẩn đoán:** ghi bước đang thực hiện, endpoint hoặc tên tài nguyên cần kiểm tra và lý do thất bại. Không ghi dữ liệu bí mật.

**Không tạo side effect dùng chung thiếu điều phối:** migration database, tạo tài khoản dùng chung hoặc cập nhật trạng thái toàn hệ thống có thể bị chạy đồng thời bởi nhiều Pod. Dùng Job, khóa phân tán hoặc một quy trình phát hành chuyên biệt khi cần bảo đảm chỉ một tác vụ thực hiện tại một thời điểm.

**Tách chuẩn bị khỏi readiness của ứng dụng:** init container xác nhận điều kiện tiền đề để ứng dụng bắt đầu; readiness probe của container ứng dụng xác nhận ứng dụng hiện có thể nhận lưu lượng. Hai tín hiệu giải quyết hai giai đoạn khác nhau.

Đối với Pod có `activeDeadlineSeconds`, thời hạn này áp dụng cho toàn bộ thời gian hoạt động của Pod, bao gồm cả giai đoạn init. Với Job, `backoffLimit` và `activeDeadlineSeconds` có thể được dùng để giới hạn số lần thử hoặc tổng thời gian thực hiện tác vụ. Các giới hạn này giúp tránh tác vụ khởi tạo lỗi kéo dài vô hạn.

## 9. Theo dõi và chẩn đoán init container

Khi Pod chưa chạy ứng dụng chính, hãy kiểm tra trạng thái init trước. Một số lệnh hữu ích:

```bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o jsonpath='{.status.initContainerStatuses}'
kubectl get events --sort-by=.lastTimestamp
```

Đọc log của init container theo tên:

```bash
kubectl logs <pod-name> -c prepare-config
kubectl logs <pod-name> -c wait-for-database
```

Nếu init container đã restart, xem log của lần chạy trước:

```bash
kubectl logs <pod-name> -c wait-for-database --previous
```

Các biểu hiện thường gặp:

| Biểu hiện | Ý nghĩa có thể có | Hướng kiểm tra |
|---|---|---|
| `Init:0/2` | Chưa init container nào trong hai bước hoàn tất | Pod Events, trạng thái init đầu tiên, image pull và volume |
| `Init:1/2` | Init đầu tiên đã hoàn tất; init thứ hai chưa xong | Log init thứ hai, DNS, endpoint và timeout |
| `Init:Error` hoặc `Init:CrashLoopBackOff` | Init container kết thúc lỗi và đang được thử lại hoặc Pod đã thất bại theo restart policy | Exit code, `--previous` logs, command, file và quyền |
| `ErrImagePull` / `ImagePullBackOff` | Node không tải được image init | Image reference, registry, pull secret và kết nối |
| `CreateContainerConfigError` | Thiếu hoặc sai tham chiếu cấu hình | ConfigMap, Secret, key và namespace |
| `FailedMount` | Volume chưa mount được | PVC/PV, driver lưu trữ, tên volume và quyền |
| Init chờ dependency quá lâu | Endpoint không sẵn sàng hoặc phép thử không đúng giao thức | DNS, Service, EndpointSlice, port, path và network policy |
| Init hoàn tất nhưng ứng dụng không Ready | Tác vụ chuẩn bị đã xong; vấn đề nằm ở ứng dụng hoặc điều kiện readiness | Log container chính, readiness probe và dependency lúc chạy |

`kubectl describe pod` đặc biệt hữu ích vì phần Events thường cho biết kubelet thất bại ở bước tải image, mount volume, tạo sandbox hay chạy container. Khi đọc trạng thái, hãy xác định init container nào đang chặn luồng trước khi điều tra container ứng dụng chưa được khởi chạy.

## 10. Những lỗi thiết kế thường gặp

**Chờ dependency vô hạn.** Một dịch vụ phụ thuộc có thể không bao giờ sẵn sàng. Không giới hạn thời gian khiến Pod bị kẹt ở init; hãy dùng timeout và log rõ ràng.

**Dùng init container để chạy tiến trình dài hạn.** Init container thông thường phải kết thúc mới cho ứng dụng chạy. Tiến trình cần tồn tại cùng ứng dụng nên được triển khai dưới dạng sidecar.

**Chạy migration dùng chung trong mọi replica.** Nhiều Pod có thể khởi tạo cùng lúc và cùng thay đổi database. Hãy tách migration thành Job hoặc bước phát hành được điều phối và bảo đảm tính an toàn khi retry.

**Ghi dữ liệu cần bền vững vào emptyDir.** `emptyDir` bị xóa khi Pod bị loại bỏ. Dữ liệu cần sống qua lần thay thế Pod phải được lưu trên PersistentVolume hoặc dịch vụ lưu trữ phù hợp.

**Quên quyền truy cập volume.** Init container có thể tạo file thuộc UID/GID khác với ứng dụng chính. Hãy thống nhất `runAsUser`, `runAsGroup`, `fsGroup` và quyền file theo nhu cầu thực tế.

**Dùng image chuẩn bị không tương thích.** Image có thể thiếu shell hoặc tiện ích được gọi trong `command`/`args`; kiến trúc CPU hoặc chứng thư TLS cũng có thể không phù hợp. Hãy kiểm tra image độc lập và ghim phiên bản.

## Kết luận

Init container cho phép khai báo những tác vụ phải hoàn tất trước khi ứng dụng chính hoạt động. Chúng chạy tuần tự, có thể chia sẻ dữ liệu qua volume, được kubelet thử lại theo restart policy và ảnh hưởng đến thời điểm Pod sẵn sàng. Khi tác vụ khởi tạo có thể chạy lại an toàn, có timeout, giới hạn quyền và log rõ ràng, vòng đời workload trở nên dễ dự đoán và dễ chẩn đoán hơn.
