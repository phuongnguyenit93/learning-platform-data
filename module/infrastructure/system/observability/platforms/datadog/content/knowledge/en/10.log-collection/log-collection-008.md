# Thu thập Kubernetes logs theo workload

Trong Kubernetes, một dịch vụ có thể thay pod sau rollout, chạy nhiều replica và có sidecar. Nếu chỉ chọn log theo tên pod cố định, cấu hình dễ hỏng khi pod được tạo lại. Nếu thu mọi container mà không chọn lọc, khối lượng tăng và dữ liệu có thể vượt nhu cầu điều tra.

Thu thập theo workload nghĩa là quản lý lựa chọn nguồn cùng cấu hình triển khai: container nào cần lấy log, service và source là gì, môi trường được xác định ở đâu, và Agent nào có trách nhiệm đọc dữ liệu trên node.

Bài học giải thích mô hình đó và dùng một Deployment lab tạo log JSON qua stdout. Agent đã được triển khai bằng cơ chế hỗ trợ của tổ chức là điều kiện đầu vào; bài không cung cấp một manifest Agent có quyền rộng để thay cho thiết kế nền tảng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả đường container stdout/stderr tới Agent và Datadog.
- Chọn thu toàn bộ hoặc chọn nguồn theo workload với phạm vi rõ.
- Đặt annotation vào pod template thay vì chỉ metadata của controller.
- Dùng đúng tên container trong annotation Autodiscovery logs.
- Giữ service, môi trường và version nhất quán qua rollout.
- Kiểm tra log tại pod, node Agent và organization đích.
- Tránh thu trùng giữa stdout, file và sidecar.

Chuẩn bị một cluster lab được phép sử dụng, `kubectl` đúng context, namespace riêng, Datadog Agent hỗ trợ runtime đang dùng, quyền đọc trạng thái liên quan và quyền xem logs trong organization. Việc thu logs có thể phát sinh mức sử dụng.

## 2. Đường log trong một mô hình phổ biến

```mermaid
flowchart LR
    A[Container ứng dụng: stdout / stderr] --> B[Container runtime và log trên node]
    B --> C[Agent phụ trách node theo triển khai]
    D[Pod labels / annotations / metadata] --> C
    C --> E[Thu thập và xử lý nguồn]
    E --> F[Datadog site và organization đích]
```

Một mô hình phổ biến là Agent theo node đọc logs của các container trên node đó. Các nền tảng đặc thù hoặc serverless có thể dùng đường thu thập khác; cần theo mô hình được hỗ trợ của môi trường.

Không suy ra rằng một pod điều phối ở control plane tự đọc được mọi file container trên mọi node. Kiểm tra thành phần thực sự thu thập tại nơi workload chạy.

### Stdout/stderr khác file bên trong container

Ứng dụng ghi ra stdout/stderr được runtime xử lý theo cơ chế Kubernetes. Một file tùy ý bên trong container không tự trở thành log runtime.

Nếu chọn nguồn file, cần thiết kế đường Agent hoặc thành phần chuyển tiếp đọc được file. Nếu dùng sidecar để chuyển file ra stdout, phải kiểm tra có đang đồng thời thu file gốc và output sidecar hay không.

## 3. Bật pipeline và chọn chiến lược phạm vi

Agent cần được bật log collection qua cấu hình triển khai, ví dụ những giá trị môi trường được hỗ trợ:

```text
DD_LOGS_ENABLED=true
```

Có thể gặp lựa chọn thu container logs toàn bộ:

```text
DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL=true
```

Hoặc giữ lựa chọn đó là false và khai báo những nguồn cần thu theo workload, tùy cơ chế triển khai.

Đây là các giá trị logic cần được cung cấp cho đúng Agent, không phải hướng dẫn sửa thủ công mọi pod Agent. Nếu Agent do Helm, Operator hoặc hệ thống quản lý cấu hình điều khiển, thay đổi ở nguồn quản lý tương ứng và kiểm tra cấu hình có hiệu lực.

### So sánh hai chiến lược

| Chiến lược | Lợi ích | Điều cần quản lý |
| --- | --- | --- |
| Thu rộng theo chính sách nền tảng | Có độ bao phủ cho nhiều workload | Nguồn không cần thiết, dữ liệu nhạy cảm, khối lượng và loại trừ |
| Chọn nguồn theo workload | Phạm vi rõ và cấu hình đi cùng ứng dụng | Workload mới hoặc đổi tên container phải được cấu hình đúng |

Các bộ lọc include/exclude toàn cục hoặc riêng logs có thể ảnh hưởng kết quả. Một annotation đúng chưa đủ nếu nguồn bị loại ở lớp khác. Kiểm tra quy tắc có hiệu lực và thứ tự áp dụng của phiên bản đang dùng.

## 4. Annotation cần dùng tên container chính xác

Hình dạng annotation Kubernetes thường gặp cho Autodiscovery logs:

```yaml
ad.datadoghq.com/app.logs: >-
  [{"source":"python","service":"k8s-log-lab"}]
```

`app` trong key là tên container được chọn trong pod, không phải tên Deployment, image hoặc namespace.

Nếu container đổi từ `app` thành `api`, annotation tương ứng cũng cần được đánh giá và cập nhật. Giữ key cũ có thể làm nguồn không được chọn theo thiết kế.

Giá trị là JSON được chứa trong YAML. Cần đồng thời đúng cú pháp YAML và JSON. Không đưa object YAML vào nơi cơ chế yêu cầu chuỗi JSON rồi mặc định chúng tương đương.

### Pod có nhiều container

Với chiến lược chọn nguồn, có thể khai báo cấu hình cho từng container cần lấy. Sidecar không nhất thiết cùng service hoặc source với ứng dụng chính.

Không gán tên dịch vụ của API cho mọi container chỉ vì chúng ở cùng pod. Service mô tả thành phần phát log, còn pod là đơn vị triển khai có thể gồm nhiều vai trò.

## 5. Đặt annotation vào pod template

Nếu dùng Deployment, metadata cấp ngoài mô tả Deployment. Metadata trong pod template mới được áp dụng cho các pod mà controller tạo.

| Loại đối tượng | Vị trí metadata nguồn cần kiểm tra |
| --- | --- |
| Pod trực tiếp | `metadata` của pod |
| Deployment, StatefulSet, DaemonSet | `spec.template.metadata` |
| Job | `spec.template.metadata` |
| CronJob | `spec.jobTemplate.spec.template.metadata` |

Chỉ đặt annotation ở `metadata.annotations` cấp ngoài của Deployment chưa đủ để kết luận pod có annotation đó.

Thay pod template thường đi cùng việc tạo pod mới theo cơ chế controller. Kiểm tra pod thực tế sau rollout, không chỉ file manifest đã lưu.

## 6. Labels, service và môi trường

Các labels theo quy ước unified service tagging có thể hỗ trợ ngữ cảnh:

```yaml
labels:
  tags.datadoghq.com/env: lab
  tags.datadoghq.com/service: k8s-log-lab
  tags.datadoghq.com/version: "1.0.0"
```

Cần áp dụng ở đúng lớp và xác nhận enrichment của Agent đang dùng. Không mặc định mọi label tùy ý đều trở thành tag Datadog; mapping có thể cần cấu hình riêng.

### Namespace không tự đồng nghĩa env

Namespace tên `staging` có thể giúp tổ chức tài nguyên nhưng không tự chứng minh mọi dữ liệu có `env:staging`. Hãy cấu hình quy ước và kiểm tra tag thực tế.

### Version phải theo đúng workload

Pod mới có thể chạy version mới. Giá trị version trong metadata và trong log ứng dụng cần cùng nguồn triển khai hoặc được quản lý nhất quán.

Một node có nhiều dịch vụ hoặc nhiều môi trường không nên làm mọi log bị gắn cùng danh tính ứng dụng ở cấp host. Giữ thuộc tính về đúng phạm vi.

## 7. Manifest lab: một ứng dụng chỉ tạo log khi được gọi

Tạo file lab riêng, ví dụ `lab-workload.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: datadog-log-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: k8s-log-lab
  namespace: datadog-log-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: k8s-log-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: k8s-log-lab
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: k8s-log-lab
        tags.datadoghq.com/version: "1.0.0"
      annotations:
        ad.datadoghq.com/app.logs: >-
          [{"source":"python","service":"k8s-log-lab","tags":["project:k8s-log-learning"]}]
    spec:
      containers:
        - name: app
          image: python:3.12-slim
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              from datetime import datetime, timezone
              from http.server import BaseHTTPRequestHandler, HTTPServer
              from urllib.parse import urlsplit

              class Handler(BaseHTTPRequestHandler):
                  sequence = 0

                  def log_message(self, format, *args):
                      return

                  def do_GET(self):
                      path = urlsplit(self.path).path
                      if path == "/probe":
                          Handler.sequence += 1
                          event = {
                              "timestamp": datetime.now(timezone.utc).isoformat(),
                              "level": "info",
                              "message": "workload log lab probe",
                              "lab_event_id": "k8s-log-probe",
                              "sequence": Handler.sequence,
                              "env": "lab",
                              "version": "1.0.0"
                          }
                          print(json.dumps(event), flush=True)
                          status = 200
                          body = b"probe logged\n"
                      elif path == "/health":
                          status = 200
                          body = b"ok\n"
                      else:
                          status = 404
                          body = b"not found\n"
                      self.send_response(status)
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

Image và tài nguyên là ví dụ cho lab nhỏ, không phải cấu hình production hoặc cam kết phù hợp với mọi chính sách cluster. Dùng phiên bản hoặc digest đã được môi trường phê duyệt khi cần tái hiện.

Ứng dụng ghi một dòng JSON cho mỗi `/probe`, không ghi query string hay header. `/health` không tạo record probe nên readiness không làm tăng số log thử.

API key Datadog không nằm trong pod ứng dụng. Agent được quản lý riêng giữ thông tin xác thực để chuyển tiếp.

## 8. Triển khai và xác định pod cùng node

Trước khi áp dụng, kiểm tra context và namespace mục tiêu bằng quy trình cluster của bạn. Những lệnh dưới đây chỉ dành cho môi trường lab đã được giao.

```bash
kubectl apply -f lab-workload.yaml
kubectl rollout status deployment/k8s-log-lab -n datadog-log-lab
kubectl get pods -n datadog-log-lab -l app.kubernetes.io/name=k8s-log-lab -o wide
```

Ghi tên pod và node. Chúng giúp tìm Agent phụ trách nơi workload đang chạy.

Kiểm tra pod thực tế có labels, annotations và container tên `app` đúng không. Nếu không giống template mong muốn, kiểm tra rollout hoặc chính sách biến đổi workload.

### Readiness không xác nhận telemetry

Readiness của ứng dụng chỉ cho biết endpoint được khai báo phản hồi theo phép kiểm tra. Nó không xác nhận Agent đã discovery nguồn hoặc gửi logs thành công.

Trước khi tạo dữ liệu dùng làm bằng chứng, kiểm tra Agent trên node và cấu hình nguồn theo khả năng của triển khai.

## 9. Tạo ba log sau khi nguồn đã sẵn sàng

Mở port-forward chỉ trên loopback:

```bash
kubectl port-forward -n datadog-log-lab deployment/k8s-log-lab 18083:8080 --address 127.0.0.1
```

Giữ phiên đó chạy. Trong terminal khác, ví dụ PowerShell:

```powershell
Get-Date -Format o
1..3 | ForEach-Object {
    Invoke-WebRequest 'http://127.0.0.1:18083/probe' | Out-Null
}
Get-Date -Format o
```

Ghi lại khoảng thời gian. Ba request tạo ba record có cùng dấu mốc `k8s-log-probe` và sequence tăng trong vòng đời tiến trình.

Xem log tại workload:

```bash
kubectl logs -n datadog-log-lab deployment/k8s-log-lab -c app --tail=20
```

Lab chỉ có một replica nên lựa chọn qua Deployment dễ kiểm soát. Với nhiều pod, chọn đúng pod hoặc cách truy vấn có phạm vi rõ; không dùng log của một replica để xác nhận tất cả replica.

### kubectl exec không tự ghi vào stdout chính của ứng dụng

Output của một lệnh chạy qua phiên exec không nên được mặc định là log của tiến trình chính mà runtime đang lưu cho container. Vì vậy, lab dùng request tới ứng dụng để chính tiến trình ứng dụng ghi stdout.

Không cần ghi vào file hệ thống hoặc sửa stream bằng cách khác chỉ để tạo probe.

## 10. Kiểm tra Agent trên đúng node

Theo mô hình triển khai, tìm Agent phụ trách node đã ghi nhận. Kiểm tra:

- Agent có chạy và đáp ứng điều kiện scheduling của node đó không?
- Pipeline logs có bật không?
- Có thể đọc nguồn runtime logs theo nền tảng không?
- Metadata pod và annotation có được nhận không?
- Có bộ lọc nào loại namespace hoặc container không?
- Có lỗi đọc, xử lý hoặc chuyển tiếp không?

Một hình dạng lệnh xem trạng thái khi có pod Agent phù hợp:

```bash
kubectl exec -n <agent-namespace> <agent-pod> -c <agent-container> -- agent status
```

Thay placeholder bằng đối tượng thực tế và chỉ dùng quyền đã được cấp. Tên container cùng executable tùy triển khai.

Không chọn ngẫu nhiên một Agent ở node khác rồi kết luận nguồn lab không tồn tại. Cũng không dùng metrics CPU trên node làm bằng chứng pipeline logs của container đã hoạt động.

### Quyền metadata khác quyền đọc log trên node

Agent có thể cần thông tin Kubernetes để nhận diện pod và nguồn, đồng thời cần đường truy cập runtime logs theo mô hình được hỗ trợ. Có metadata không tự chứng minh đọc được file, và ngược lại.

Nếu thiếu quyền, xác định đúng thao tác hoặc nguồn trước khi điều chỉnh. Không cấp cluster-admin như biện pháp mặc định để giải quyết một lỗi thu thập chưa được khoanh vùng.

## 11. Xác nhận dữ liệu ở Datadog

Mở đúng organization, site và khoảng thời gian vừa tạo probe. Bắt đầu với:

```text
service:k8s-log-lab env:lab
```

Tìm chuỗi `k8s-log-probe`. Nếu JSON đã được xử lý thành thuộc tính phù hợp, có thể lọc theo trường tương ứng; trước hết raw message vẫn là bằng chứng nội dung cần đối chiếu.

Kiểm tra:

- Có ba record theo phép thử trong vòng đời đã biết không?
- Timestamp và sequence có phù hợp không?
- Service và source có đúng không?
- Namespace, pod, container và node được gắn theo cơ chế mong muốn không?
- Version có khớp workload không?

Tên tag hoặc trường metadata cụ thể có thể phụ thuộc pipeline và cấu hình. Xem dữ liệu thực tế thay vì chỉ giả định từ tên label trong manifest.

Một record tới nơi chứng minh một đường đi tại thời điểm đó. Sau rollout hoặc reschedule, cần xác nhận pod mới tiếp tục được thu theo chính sách workload.

## 12. Kiểm tra rollout, replica và vòng đời pod

Workload thay pod là hoạt động bình thường. Cấu hình trên pod template giúp nguồn mới tiếp tục mang lựa chọn thu thập, nhưng vẫn cần kiểm tra những điều kiện của node và runtime.

Các tình huống cần xem xét:

- Replica mới được tạo trên node có Agent phù hợp không?
- Tên container có đổi trong bản phát hành không?
- Annotation và service có được giữ đúng không?
- Version mới có được phát nhất quán vào metadata cùng log không?
- Pod cũ đã dừng có còn dữ liệu lịch sử cần phân biệt không?

Sequence trong lab được reset khi tiến trình mới khởi động. Không dùng riêng sequence để nhận diện toàn cục qua nhiều pod. Khi cần điều tra record cụ thể, kết hợp metadata và thời gian phù hợp.

Không đưa tên pod thay đổi nhanh vào service name chỉ để phân biệt replica. Giữ danh tính dịch vụ ổn định và dùng metadata để đi sâu.

## 13. Tránh thu trùng stdout, file và sidecar

Một ứng dụng có thể vừa ghi stdout vừa ghi cùng nội dung vào file. Sidecar có thể tiếp tục tail file ra stdout. Nếu mọi đường đều được thu, một sự kiện có thể xuất hiện nhiều lần.

Vẽ nguồn thực tế:

```text
Sự kiện ứng dụng
├─ stdout → runtime → Agent
└─ file → sidecar stdout → runtime → Agent
```

Chọn đường có trách nhiệm rõ ràng cho từng nhu cầu. Nếu cần hai đường vì mục tiêu riêng, phải biết cách phân biệt và cách các truy vấn đếm dữ liệu.

Thêm tag không tự khử trùng. Hai record giống nội dung nhưng khác metadata cũng không tự trở thành một sự kiện duy nhất trong mọi pipeline.

Kiểm tra cả cấu hình collect-all, annotation và nguồn file thủ công để tránh lựa chọn chồng nhau.

## 14. Ranh giới record và dữ liệu nhạy cảm

JSON một dòng giúp lab có ranh giới rõ. Ứng dụng Java hoặc một số framework có stack trace nhiều dòng cần cấu hình multiline phù hợp tại đúng nguồn thu thập.

Runtime cũng có thể có cách chia hoặc đóng gói dữ liệu riêng. Phân biệt lớp runtime với multiline của ứng dụng trước khi thêm quy tắc.

Không ghi secret, token, header xác thực hoặc dữ liệu người dùng không cần thiết vào log. Namespace riêng không làm dữ liệu đã gửi lên hệ quan sát tự mất yêu cầu bảo vệ.

Metadata như pod UID hoặc container ID hữu ích để điều tra vòng đời, nhưng khi sinh custom metrics từ logs cần đánh giá cardinality riêng. Việc một trường xuất hiện trong log không có nghĩa nên dùng nó làm tag cho mọi metric.

## 15. Khối lượng và chính sách workload

Khối lượng tăng theo số replica, mức log, kích thước record và hoạt động ứng dụng. Một cấu hình lab nhỏ không phản ánh ngay mức sử dụng khi triển khai hàng trăm pod.

Trước khi mở rộng:

- Xác định container và loại record thực sự cần thu.
- Kiểm tra debug hoặc access log có tạo quá nhiều dữ liệu không.
- Định nghĩa service, source và ownership nhất quán.
- Kiểm tra chính sách lọc, lưu giữ và khả năng tìm kiếm.
- Theo dõi nguồn không được thu do filter hoặc thiếu Agent.

Chính sách giảm index hoặc lưu giữ có thể khác giảm dữ liệu ngay tại nguồn. Kiểm tra mô hình sử dụng của sản phẩm, không suy ra chi phí từ số pod hoặc số dòng đơn lẻ.

## 16. Bảng khoanh vùng lỗi

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Pod có log nhưng Datadog trống | Agent đúng node, log pipeline, nguồn runtime và chuyển tiếp |
| Annotation nằm trong manifest nhưng pod không có | Vị trí pod template, rollout và biến đổi workload |
| Container đổi tên rồi mất log | Key `ad.datadoghq.com/<container>.logs` có khớp tên mới không? |
| Chỉ một số replica có dữ liệu | Node placement, Agent scheduling và filter theo nguồn |
| Agent có metadata nhưng không đọc log | Quyền hoặc đường truy cập runtime logs |
| Có record nhưng service sai | Annotation, labels và pipeline có hiệu lực |
| Không có env mong muốn | Mapping hoặc unified tagging đã áp dụng đúng chưa? Namespace có bị hiểu nhầm thành env không? |
| Probe xuất hiện nhiều lần | Nguồn stdout/file/sidecar, collect-all và nguồn thủ công |
| JSON hoặc stack trace bị tách sai | Ranh giới ứng dụng, runtime và cấu hình multiline |
| Agent đã gửi nhưng tìm kiếm không có | Organization, thời gian, quyền và chính sách dữ liệu |

Mỗi dòng là hướng kiểm tra, không phải kết luận tự động. Ghi chặng cuối đã có bằng chứng trước khi thay quyền hoặc mở rộng thu thập.

## 17. Mẫu ghi nhận một workload

```text
Cluster / namespace / workload:
Container cần thu:
Agent và mô hình triển khai:
Node / pod trong lần thử:

Chiến lược: collect-all hoặc chọn nguồn
Annotation và nơi đặt:
Filter có hiệu lực:
Service / source / env / version:
Cách ứng dụng phát log:
Nguồn file hoặc sidecar có chồng không?

Khoảng thời gian và dấu mốc probe:
Bằng chứng kubectl logs:
Bằng chứng Agent nhận nguồn:
Bằng chứng tại Datadog:
Kết quả sau rollout hoặc reschedule nếu đã thử:
Giới hạn còn tồn tại:
```

Không ghi API key, token Kubernetes hoặc toàn bộ thông tin xác thực vào báo cáo. Giữ đủ metadata để người có quyền tìm đúng nguồn.

## 18. Dừng và dọn lab

Dừng phiên port-forward khi kết thúc. Xóa đúng Deployment lab:

```bash
kubectl delete deployment k8s-log-lab -n datadog-log-lab
```

Namespace có thể còn tồn tại. Chỉ xóa namespace nếu đã xác nhận nó dành riêng cho bài học và không chứa tài nguyên cần giữ.

Dữ liệu đã gửi lên Datadog tiếp tục chịu chính sách lưu giữ của organization. Không thay hoặc xóa Agent dùng chung để dọn một workload lab.

## 19. Tự kiểm tra

1. Log stdout/stderr đi qua những lớp nào trước khi tới Datadog?
2. File tùy ý bên trong container có tự trở thành runtime log không?
3. Tên trong annotation Autodiscovery phải khớp đối tượng nào?
4. Vì sao annotation cấp ngoài Deployment chưa đủ cho pod?
5. Namespace và env khác nhau như thế nào?
6. Readiness hoặc `kubectl logs` thành công chưa chứng minh những chặng nào?
7. Vì sao cần kiểm tra đúng Agent trên node của pod?
8. Các đường stdout, file và sidecar có thể gây thu trùng ra sao?
9. Sau rollout cần xác nhận những phần nào để chính sách thu workload tiếp tục đúng?

Hãy trả lời bằng pod template, container, node Agent và một record có thời gian rõ ràng. Cách tiếp cận này giúp log collection đi theo vòng đời workload và giữ khả năng điều tra khi Kubernetes thay đổi các thực thể chạy bên dưới.
