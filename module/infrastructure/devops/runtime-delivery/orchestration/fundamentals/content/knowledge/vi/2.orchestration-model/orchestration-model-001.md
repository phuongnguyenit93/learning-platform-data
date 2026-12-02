# Phân biệt trạng thái mong muốn, trạng thái quan sát được và trạng thái thực tế

## 1. Vì sao phải phân biệt ba trạng thái?

Trong một cluster, yêu cầu triển khai của người vận hành, thông tin mà control plane đang ghi nhận và những gì thật sự diễn ra trên các node có thể khác nhau. Một Deployment có thể được khai báo chạy ba bản sao, API có thể báo đã tạo đủ ba Pod, nhưng chỉ hai Pod sẵn sàng nhận lưu lượng. Nếu xem ba loại thông tin này là một, người vận hành dễ kết luận sai rằng ứng dụng đã triển khai thành công hoặc không biết nên bắt đầu chẩn đoán từ đâu.

Trong điều phối container, ba khái niệm cần được tách bạch:

- **Trạng thái mong muốn (desired state):** kết quả mà người dùng hoặc hệ thống quản lý cấu hình yêu cầu cluster đạt tới.
- **Trạng thái quan sát được (observed state):** thông tin mà control plane và các controller đã thu thập, lưu lại hoặc đọc được về cluster tại một thời điểm.
- **Trạng thái thực tế (actual state):** những gì đang thực sự xảy ra với workload và hạ tầng, chẳng hạn container nào đang chạy, tiến trình có hoạt động, kết nối mạng có thông suốt và yêu cầu của người dùng có được xử lý hay không.

Kubernetes là ví dụ tiêu biểu cho mô hình này. Người vận hành khai báo trạng thái mong muốn trong các Kubernetes API object. Controller đọc cấu hình và trạng thái hiện có, sau đó liên tục thực hiện các hành động để đưa cluster về gần trạng thái mong muốn. Các node agent như kubelet báo cáo tình trạng Pod và container về control plane. Quá trình này diễn ra liên tục, có độ trễ và phụ thuộc vào chất lượng tín hiệu quan sát.

## 2. Trạng thái mong muốn: hệ thống cần đạt điều gì?

Trạng thái mong muốn mô tả kết quả cần có, không nhất thiết mô tả từng lệnh phải chạy. Trong Kubernetes, phần lớn yêu cầu này được khai báo trong trường `spec` của tài nguyên. Ví dụ, một Deployment có thể yêu cầu:

- Duy trì ba bản sao của ứng dụng.
- Sử dụng image `example/checkout:2.4.0`.
- Gắn nhãn các Pod để Service tìm thấy chúng.
- Cấp giới hạn CPU và bộ nhớ cho container.
- Đáp ứng readiness probe trước khi nhận lưu lượng.

Ví dụ manifest rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: example/checkout:2.4.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

Trong ví dụ này, `spec.replicas: 3` thể hiện yêu cầu duy trì ba Pod. Image trong Pod template thể hiện phiên bản ứng dụng cần triển khai. Readiness probe mô tả điều kiện để một Pod được xem là sẵn sàng phục vụ. Các trường này thể hiện ý định của người khai báo; chúng chưa chứng minh rằng ba Pod đã được tạo hoặc ứng dụng đã xử lý được yêu cầu.

Trạng thái mong muốn có thể đến từ manifest được quản lý trong Git, một pipeline triển khai, một người vận hành gọi Kubernetes API hoặc một controller khác. Với autoscaling, chẳng hạn, Horizontal Pod Autoscaler có thể cập nhật số bản sao thông qua scale subresource. Vì vậy, khi vận hành cần xác định nguồn nào đang có quyền quyết định giá trị mong muốn tại thời điểm đang xem.

## 3. Trạng thái quan sát được: control plane đang biết điều gì?

Trạng thái quan sát được là bức tranh mà hệ thống điều phối thu thập được từ các thành phần của cluster. Trong Kubernetes, người vận hành thường xem thông tin này qua `status` của API object, trạng thái Pod, điều kiện của Node, sự kiện và dữ liệu quan sát từ metrics hoặc logs.

Với Deployment, một số trường thường gặp gồm:

| Trường | Ý nghĩa |
|---|---|
| `status.observedGeneration` | Phiên bản cấu hình (`metadata.generation`) mà Deployment controller đã quan sát. |
| `status.replicas` | Số Pod không ở trạng thái terminated mà Deployment đang ghi nhận. |
| `status.updatedReplicas` | Số Pod đang dùng Pod template mới nhất của Deployment. |
| `status.readyReplicas` | Số Pod được ghi nhận là Ready. |
| `status.availableReplicas` | Số Pod được ghi nhận là Available theo điều kiện sẵn sàng và thời gian khả dụng của Deployment. |

Một phần status minh họa có thể trông như sau:

```yaml
metadata:
  generation: 12
status:
  observedGeneration: 12
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 2
  availableReplicas: 2
```

Đây là ví dụ về dữ liệu do Kubernetes cập nhật, không phải phần status mà người dùng tự thêm vào manifest khi tạo Deployment. Dữ liệu cho biết controller đã quan sát cấu hình thế hệ 12, đã ghi nhận ba Pod theo template mới, nhưng mới có hai Pod Ready và Available.

Trạng thái quan sát được có ba đặc điểm cần nhớ:

1. **Có độ trễ.** Sau khi thay đổi `spec`, controller, scheduler, kubelet và runtime cần thời gian để xử lý rồi cập nhật báo cáo. Trong khoảng thời gian đó, status có thể vẫn phản ánh cấu hình hoặc tình trạng trước đó.
2. **Có phạm vi giới hạn.** Mỗi thành phần chỉ báo cáo những gì nó có thể kiểm tra. API server không trực tiếp nhìn thấy mọi thao tác bên trong tiến trình ứng dụng; kubelet cũng không thể tự kết luận rằng toàn bộ nghiệp vụ của ứng dụng đang đúng.
3. **Có thể thiếu hoặc cũ.** Node mất kết nối, agent gặp lỗi, sự kiện hết thời hạn lưu giữ hoặc metrics chưa được thu thập có thể khiến bức tranh quan sát không đầy đủ.

`observedGeneration` đặc biệt hữu ích khi kiểm tra độ mới của báo cáo. Nếu `metadata.generation` lớn hơn `status.observedGeneration`, controller chưa báo đã quan sát phiên bản cấu hình mới nhất. Nếu hai giá trị bằng nhau, điều đó chỉ cho biết controller đã quan sát generation hiện tại; không có nghĩa rollout đã hoàn tất hoặc ứng dụng đã khỏe mạnh.

## 4. Trạng thái thực tế: điều gì đang xảy ra trong cluster?

Trạng thái thực tế mô tả tình hình đang diễn ra ở các lớp bên dưới và ở góc nhìn của người sử dụng. Nó bao gồm những chi tiết mà một trường status đơn lẻ có thể không thể hiện hết:

- Container runtime có thực sự tạo và chạy container theo image mong muốn hay không.
- Tiến trình bên trong container có tiếp tục hoạt động hay đang treo, deadlock hoặc liên tục lỗi.
- Pod có giao tiếp được với DNS, Service, database, message broker và các dịch vụ phụ thuộc hay không.
- Volume có được mount và đọc ghi được hay không.
- Request thực tế có đến đúng Pod, hoàn tất đúng hạn và trả về kết quả hợp lệ hay không.

Không có một API field duy nhất biểu diễn toàn bộ trạng thái thực tế. Người vận hành phải kết hợp nhiều nguồn bằng chứng: trạng thái runtime trên node, log của ứng dụng, metrics, traces, kiểm tra kết nối, phép thử nghiệp vụ và tín hiệu từ người dùng. Trạng thái thực tế cũng gắn với thời điểm và phạm vi kiểm tra; một request thành công không chứng minh mọi request đều thành công.

Trạng thái quan sát được là thông tin về trạng thái thực tế, nhưng không đồng nhất với nó. Một Pod có thể được báo Ready vì probe chỉ kiểm tra tiến trình HTTP còn sống, trong khi thao tác thanh toán vẫn thất bại do ứng dụng không kết nối được database. Khi đó, control plane đang quan sát đúng kết quả của probe, nhưng tín hiệu probe chưa đủ để đại diện cho sức khỏe nghiệp vụ.

## 5. Ba trạng thái tương tác trong vòng lặp điều phối

Controller trong Kubernetes hoạt động theo vòng lặp reconcile. Controller đọc trạng thái mong muốn và trạng thái hiện có mà nó quan sát được, xác định phần chênh lệch, thực hiện hành động phù hợp rồi quan sát lại. Các hành động có thể là tạo Pod, xóa Pod dư, cập nhật tài nguyên, hoặc chờ một điều kiện bên ngoài được đáp ứng.

```mermaid
flowchart TD
    A[Trạng thái mong muốn<br/>spec] --> C[Controller đọc và so sánh]
    B[Trạng thái quan sát được<br/>API status, Pod, Node] --> C
    C --> D{Đã đạt điều kiện mong muốn?}
    D -- Chưa --> E[Thực hiện hành động điều phối]
    E --> F[Scheduler, kubelet, container runtime]
    F --> G[Workload và hạ tầng thay đổi]
    G --> H[Thu thập trạng thái mới]
    H --> B
    D -- Rồi --> I[Tiếp tục theo dõi]
    I --> B
    G -. Kiểm chứng bằng metrics,<br/>logs và request thực tế .-> J[Đánh giá trạng thái thực tế]
```

Mục tiêu của vòng lặp là đưa hệ thống về trạng thái mong muốn và duy trì trạng thái đó khi có sai lệch. Vì các bước diễn ra bất đồng bộ, ba trạng thái không cần trùng nhau ở mọi thời điểm. Điều cần quan tâm là sai lệch có đang được xử lý, có giảm theo thời gian và có vượt quá ngưỡng chấp nhận được hay không.

Ví dụ, khi yêu cầu tăng số bản sao từ hai lên ba, trạng thái mong muốn thay đổi ngay sau khi API chấp nhận cập nhật. Scheduler có thể chưa tìm được node phù hợp; sau khi có node, kubelet mới tải image và khởi chạy container. Tiếp đó, readiness probe cần thành công trước khi Pod được đưa vào tập endpoint sẵn sàng. Trong suốt quá trình này, observed state lần lượt ghi nhận các bước trung gian, còn actual state trên node thay đổi theo tiến độ thực thi.

## 6. Đọc một tình huống triển khai chưa hội tụ

Giả sử nhóm vận hành cập nhật Deployment `checkout` lên image `2.4.0` và yêu cầu ba bản sao. Sau một thời gian, các tín hiệu cho thấy:

| Góc nhìn | Kết quả |
|---|---|
| Mong muốn | Ba bản sao dùng image `2.4.0`. |
| Quan sát được | `observedGeneration` đã bằng `generation`; có ba Pod theo template mới, nhưng chỉ hai Pod Ready và Available. |
| Thực tế kiểm tra trên node và ứng dụng | Hai Pod xử lý request thành công; Pod còn lại đã tạo container nhưng không vượt qua readiness check vì không kết nối được dịch vụ phụ thuộc. |

Từ đó có thể kết luận controller đã nhận biết cấu hình mới và phần lớn workload đã được cập nhật, nhưng hệ thống chưa hội tụ về điều kiện phục vụ mong muốn. Việc `updatedReplicas` bằng ba không chứng minh cả ba Pod đã sẵn sàng. Việc container đã chạy cũng không chứng minh ứng dụng có thể phục vụ request.

Người vận hành nên lần theo chuỗi bằng chứng: kiểm tra Pod nào chưa Ready, đọc condition và event, xem log container, xác minh DNS và kết nối tới dịch vụ phụ thuộc, sau đó kiểm tra cấu hình mạng hoặc thông tin xác thực liên quan. Nếu chỉ nhìn `kubectl get deployment` và thấy ba replica, nguyên nhân có thể bị bỏ sót.

Một số kiểu sai lệch phổ biến khác:

| Dấu hiệu | Cách diễn giải và hướng kiểm tra |
|---|---|
| Mong muốn là ba Pod, quan sát mới có hai Pod | Quá trình tạo Pod chưa hoàn tất. Kiểm tra scheduler, tài nguyên node, quota, admission policy và event. |
| Mong muốn dùng image mới, Pod vẫn dùng image cũ | Rollout chưa hoàn tất hoặc template mới chưa được controller xử lý. So sánh Pod template, generation và trạng thái rollout. |
| API báo Pod Ready nhưng request thật thất bại | Probe có thể quá nông, endpoint hoặc mạng có vấn đề, hoặc lỗi nằm ở nghiệp vụ/phụ thuộc. Kiểm tra request, logs, traces và metrics. |
| Pod đã bị xóa nhưng tài nguyên vẫn còn trên node | Có thể đang trong giai đoạn termination hoặc runtime chưa hoàn tất dọn dẹp. Kiểm tra trạng thái xóa, kubelet và container runtime. |
| Trạng thái quan sát không cập nhật khi node mất kết nối | Báo cáo có thể cũ. Kiểm tra Node condition, heartbeat và kết nối giữa node với control plane. |

## 7. Quy trình kiểm tra khi ba trạng thái không khớp

Khi một workload không đạt kết quả mong muốn, có thể đi theo trình tự sau:

1. **Xác nhận yêu cầu.** Đọc manifest hoặc nguồn cấu hình có thẩm quyền để biết image, replica, tài nguyên, selector, probe và các ràng buộc cần đạt. Kiểm tra xem autoscaler hoặc controller khác có đang điều chỉnh cùng trường hay không.
2. **Kiểm tra báo cáo của control plane.** Đọc `spec`, `status`, `generation`, `observedGeneration`, conditions và trạng thái rollout. Xác định báo cáo có phản ánh cấu hình mới nhất không.
3. **Khoanh vùng workload.** Liệt kê Pod, node đang chạy, trạng thái container, restart count, readiness và các event liên quan.
4. **Kiểm chứng thực tế.** Đọc log, kiểm tra metrics và traces, thử kết nối tới các dịch vụ phụ thuộc, kiểm tra endpoint và gửi request đại diện cho luồng nghiệp vụ.
5. **Sửa nguyên nhân và quan sát lại.** Điều chỉnh cấu hình, tài nguyên, image, probe hoặc hạ tầng tùy bằng chứng. Sau đó theo dõi vòng reconcile và xác nhận kết quả ở cả status lẫn góc nhìn ứng dụng.

Một số lệnh Kubernetes hữu ích:

```bash
# Đọc cấu hình và status của Deployment
kubectl get deployment checkout -n production -o yaml

# Xem tiến độ rollout
kubectl rollout status deployment/checkout -n production

# Xem Pod, node, trạng thái và số lần restart
kubectl get pods -n production -l app=checkout -o wide

# Xem condition, event và nguyên nhân mà Kubernetes ghi nhận
kubectl describe pod <pod-name> -n production

# Đọc log của container
kubectl logs <pod-name> -n production -c checkout

# Xem event gần đây trong namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

Các lệnh trên giúp đọc trạng thái quan sát được và một phần bằng chứng từ workload. Để đánh giá trạng thái thực tế, vẫn cần kiểm tra request, kết nối và chỉ số nghiệp vụ phù hợp với ứng dụng.

## 8. Những nguyên tắc vận hành cần ghi nhớ

**Dùng một nguồn có thẩm quyền cho trạng thái mong muốn.** Nếu manifest trong Git, pipeline và thao tác thủ công cùng thay đổi một tài nguyên, hệ thống có thể liên tục bị kéo theo các yêu cầu khác nhau. Hãy xác định nguồn cấu hình chính và quy trình thay đổi rõ ràng.

**Thiết kế tín hiệu quan sát có ý nghĩa.** Readiness probe nên phản ánh khả năng nhận lưu lượng của ứng dụng. Liveness probe nên phát hiện tình trạng tiến trình cần được khởi động lại. Không nên đưa mọi phụ thuộc bên ngoài vào liveness probe nếu điều đó có thể khiến nhiều Pod khởi động lại đồng loạt khi một dịch vụ phụ thuộc tạm thời gặp sự cố.

**Phân biệt đã quan sát với đã hoàn tất.** `observedGeneration` cho biết controller đã nhìn thấy phiên bản cấu hình nào; các trường replica và condition cho biết tiến độ; phép thử ứng dụng cho biết người dùng có nhận được kết quả mong muốn hay không. Mỗi tín hiệu trả lời một câu hỏi khác nhau.

**Đánh giá sai lệch theo thời gian.** Một khoảng chênh lệch ngắn trong rollout thường là bình thường. Một chênh lệch kéo dài, tăng lên hoặc ảnh hưởng tới mức phục vụ cần được điều tra và cảnh báo. Nên kết hợp thời gian hội tụ với các chỉ số như tỷ lệ request thành công, độ trễ và số replica khả dụng.

**Thiết kế controller và quy trình có thể lặp lại an toàn.** Reconcile có thể chạy nhiều lần. Hành động điều phối nên có tính idempotent và dựa trên trạng thái hiện tại để tránh tạo tác dụng phụ khi controller thử lại sau lỗi hoặc gián đoạn.

## 9. Tự kiểm tra

1. Một Deployment khai báo `spec.replicas: 4`, còn `status.readyReplicas: 3`. Trường nào thể hiện trạng thái mong muốn và trường nào thể hiện trạng thái quan sát được?
2. `metadata.generation` bằng `status.observedGeneration` có chứng minh toàn bộ Pod đã sẵn sàng nhận lưu lượng không? Vì sao?
3. Một Pod được báo Ready nhưng request thanh toán thất bại do không truy cập được database. Bạn cần kiểm tra thêm những bằng chứng nào để xác định trạng thái thực tế?
4. Vì sao không nên xem trạng thái `Running` của Pod là bằng chứng duy nhất cho thấy ứng dụng khỏe mạnh?

**Gợi ý trả lời:** `spec.replicas` là yêu cầu; `status.readyReplicas` là báo cáo về số Pod Ready. Hai generation bằng nhau chỉ cho biết controller đã quan sát cấu hình mới nhất. Cần kiểm tra probe, log, metrics, traces, kết nối tới database và request nghiệp vụ. `Running` mô tả trạng thái vòng đời của Pod/container, không đảm bảo readiness hoặc tính đúng đắn của nghiệp vụ.
