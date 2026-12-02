# Vai trò của vòng lặp đối soát trong duy trì ứng dụng

Trong một cluster, ứng dụng liên tục chịu tác động của những thay đổi: Pod có thể bị xóa hoặc lỗi, node có thể ngừng hoạt động, tài nguyên có thể thiếu, và phiên bản ứng dụng có thể được cập nhật. Nếu người vận hành phải theo dõi từng thay đổi rồi chạy lệnh để sửa từng tài nguyên, hệ thống sẽ khó duy trì ổn định khi quy mô tăng lên.

Kubernetes giải quyết bài toán này bằng mô hình khai báo và các **vòng lặp đối soát** (*reconciliation loops*). Người vận hành mô tả trạng thái mong muốn; các bộ điều khiển liên tục quan sát trạng thái hiện tại, so sánh hai trạng thái và thực hiện hành động cần thiết để đưa cluster tiến gần trạng thái đã khai báo. Cơ chế này là nền tảng cho khả năng tự phục hồi, rollout và duy trì ứng dụng trong quá trình vận hành.

## Trạng thái mong muốn và trạng thái thực tế

Khi triển khai ứng dụng, ta thường quan tâm đến kết quả cần đạt được hơn là danh sách lệnh phải chạy theo thứ tự. Ví dụ, một ứng dụng web cần có ba bản sao, dùng một phiên bản image cụ thể và được gắn nhãn để Service tìm thấy. Đây là **trạng thái mong muốn** (*desired state*).

Trong Kubernetes, trạng thái mong muốn thường được biểu diễn trong phần `spec` của các API object như Deployment, StatefulSet, Service hoặc PersistentVolumeClaim. Trạng thái hiện tại được phản ánh qua các tài nguyên đang tồn tại trong cluster và thông tin quan sát được, bao gồm phần `status` của những object đó. Hai trạng thái có thể khác nhau vì cluster luôn biến động.

Ví dụ, Deployment khai báo `spec.replicas: 3`, nhưng tại một thời điểm chỉ có hai Pod đang tồn tại. Khi đó, trạng thái hiện tại chưa đáp ứng trạng thái mong muốn. Sự khác biệt này được gọi là **độ lệch trạng thái** (*drift*). Vòng lặp đối soát phát hiện độ lệch và khởi tạo hành động để khắc phục.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/web:v1
          ports:
            - containerPort: 8080
```

Manifest trên mô tả kết quả cần duy trì: có ba Pod thuộc Deployment `web`, mỗi Pod chạy container từ image đã chỉ định. Người vận hành không cần tự tạo từng Pod. Kubernetes sử dụng các bộ điều khiển để đưa cluster đến trạng thái đó.

## Một vòng lặp đối soát hoạt động như thế nào?

Về khái niệm, một vòng lặp đối soát thực hiện bốn hoạt động lặp đi lặp lại:

1. **Quan sát:** đọc các object liên quan và trạng thái hiện tại của cluster.
2. **So sánh:** đối chiếu trạng thái quan sát được với trạng thái mong muốn.
3. **Điều chỉnh:** tạo, cập nhật hoặc xóa tài nguyên để thu hẹp độ lệch.
4. **Quan sát lại:** kiểm tra kết quả của hành động và tiếp tục xử lý nếu vẫn còn độ lệch.

```mermaid
flowchart TD
    A[Trạng thái mong muốn trong API object] --> B[Bộ điều khiển quan sát cluster]
    B --> C[So sánh trạng thái mong muốn và hiện tại]
    C -->|Đã khớp| D[Chờ sự kiện hoặc lần đồng bộ tiếp theo]
    C -->|Có độ lệch| E[Tạo, cập nhật hoặc xóa tài nguyên]
    E --> F[Scheduler, kubelet và bộ điều khiển liên quan xử lý]
    F --> G[Trạng thái mới được cập nhật]
    G --> B
    D --> B
```

Các bộ điều khiển thường được đánh thức khi API server thông báo có thay đổi đối với object mà chúng theo dõi. Một số cơ chế còn thực hiện đồng bộ định kỳ để kiểm tra lại. Sự kiện giúp bộ điều khiển phản ứng nhanh, nhưng quyết định điều chỉnh vẫn cần dựa trên trạng thái hiện tại được đọc lại. Nhờ vậy, một sự kiện đến trễ hoặc được gộp với sự kiện khác không nhất thiết làm bộ điều khiển thực hiện hành động sai theo một chuỗi sự kiện cũ.

Một vòng lặp tốt có tính **lặp lại an toàn** (*idempotent*): nếu chạy lại nhiều lần trong cùng một trạng thái, nó không tạo ra thay đổi ngoài ý muốn. Bộ điều khiển tập trung vào kết quả cần đạt, thay vì giả định một sự kiện chỉ xảy ra đúng một lần. Nếu trạng thái đã đúng, lần đối soát tiếp theo thường không cần thay đổi gì.

## Các thành phần phối hợp trong Kubernetes

Kubernetes không có một bộ điều khiển duy nhất chịu trách nhiệm cho toàn bộ vòng đời ứng dụng. Nhiều bộ điều khiển và thành phần control plane đảm nhiệm các phần việc khác nhau, phối hợp để đạt trạng thái mong muốn.

| Thành phần | Vai trò trong quá trình duy trì ứng dụng |
|---|---|
| API server | Cung cấp giao diện API để tạo, đọc và cập nhật object; cung cấp cơ chế theo dõi thay đổi cho các thành phần cần quan sát. |
| Deployment controller | Theo dõi Deployment và quản lý các ReplicaSet cần thiết, bao gồm quá trình thay đổi phiên bản ứng dụng. |
| ReplicaSet controller | Duy trì số lượng Pod phù hợp với số bản sao được yêu cầu trong ReplicaSet. |
| Scheduler | Chọn node phù hợp và gán các Pod chưa được lập lịch vào node đó. |
| Kubelet | Trên mỗi node, theo dõi Pod được giao và làm việc với runtime để tạo, duy trì container; đồng thời báo cáo trạng thái. |
| Horizontal Pod Autoscaler (HPA) | Điều chỉnh số bản sao mong muốn của workload dựa trên metric và chính sách autoscaling đã cấu hình. |

Các thành phần này có phạm vi trách nhiệm riêng. Chẳng hạn, Deployment controller quản lý ReplicaSet; ReplicaSet controller quản lý số lượng Pod; scheduler chọn node cho Pod; kubelet thực thi Pod trên node. HPA có thể thay đổi số bản sao trong Deployment, sau đó ReplicaSet controller đưa số lượng Pod về mức mới. Việc tách trách nhiệm giúp mỗi bộ điều khiển có thể tập trung vào một loại trạng thái.

## Ví dụ: tự khôi phục khi một Pod bị xóa

Giả sử Deployment `web` yêu cầu ba bản sao. Khi cả ba Pod đang hoạt động, trạng thái quan sát được phù hợp với cấu hình. Sau đó, một Pod bị xóa do thao tác nhầm hoặc một sự cố khiến Pod biến mất.

Quá trình diễn ra theo các bước sau:

1. API server ghi nhận thay đổi của Pod.
2. ReplicaSet controller quan sát thấy ReplicaSet đang quản lý ít Pod hơn số lượng yêu cầu.
3. Bộ điều khiển tạo một object Pod mới để bù vào phần thiếu.
4. Scheduler chọn node đáp ứng các ràng buộc của Pod và gán Pod vào node.
5. Kubelet trên node nhận biết Pod được giao, yêu cầu container runtime tạo container và theo dõi quá trình chạy.
6. Trạng thái Pod được cập nhật. Khi Pod đáp ứng điều kiện sẵn sàng, ứng dụng dần trở lại trạng thái phục vụ đủ số bản sao.

Vòng lặp đối soát tiếp tục chạy trong suốt quá trình này. Nếu một Pod khác bị xóa, ReplicaSet controller lại phát hiện độ lệch và tạo Pod thay thế. Người vận hành không cần viết một quy trình riêng để xử lý từng lần Pod biến mất.

### Số Pod tồn tại không đồng nghĩa với số Pod sẵn sàng

Có một điểm cần phân biệt khi đọc trạng thái cluster: ReplicaSet controller duy trì số lượng Pod theo yêu cầu, nhưng việc tạo được object Pod không có nghĩa container bên trong đã chạy thành công hoặc Pod đã sẵn sàng nhận lưu lượng.

Ví dụ, ReplicaSet yêu cầu ba Pod và hiện có ba object Pod, nhưng một Pod ở trạng thái `Pending` vì cluster không còn node đủ tài nguyên. ReplicaSet đã có đủ số object Pod nên không nhất thiết tạo thêm Pod thứ tư. Scheduler và các thành phần liên quan cần giải quyết nguyên nhân khiến Pod chưa được gán node. Tương tự, lỗi kéo image, cấu hình sai hoặc volume chưa sẵn sàng có thể khiến Pod chưa thể hoạt động.

Vì vậy, khi đánh giá ứng dụng, cần xem đồng thời số bản sao mong muốn, số Pod hiện có, số Pod `Ready` và trạng thái rollout. Chỉ nhìn vào số lượng Pod có thể dẫn đến kết luận sai về khả năng phục vụ của ứng dụng.

## Vòng lặp đối soát hỗ trợ rollout và thay đổi cấu hình

Đối soát không chỉ dùng để bù Pod bị mất. Nó còn giúp đưa ứng dụng từ cấu hình cũ sang cấu hình mới theo cách có kiểm soát.

Khi người vận hành cập nhật image trong Deployment, Deployment controller nhận thấy `spec` đã thay đổi và tạo hoặc điều chỉnh ReplicaSet tương ứng với phiên bản mới. Tùy chiến lược cập nhật, controller tăng số Pod của ReplicaSet mới và giảm số Pod của ReplicaSet cũ theo từng bước. Các bộ điều khiển tiếp tục theo dõi trạng thái để xác định tiến trình rollout.

Với chiến lược `RollingUpdate`, các tham số như `maxSurge` và `maxUnavailable` giới hạn số Pod có thể được tạo thêm hoặc số Pod có thể không sẵn sàng trong quá trình cập nhật. Những giới hạn này giúp cân bằng giữa tốc độ rollout và khả năng duy trì dịch vụ. Nếu Pod mới không vượt qua điều kiện sẵn sàng, rollout có thể không tiến triển như dự kiến; người vận hành cần kiểm tra nguyên nhân thay vì chỉ chờ số lượng Pod thay đổi.

Autoscaling cũng dựa trên cách tiếp cận này. HPA quan sát metric, tính toán số bản sao phù hợp và cập nhật số lượng mong muốn của workload. ReplicaSet controller sau đó tạo hoặc xóa Pod để đạt số lượng mới. Như vậy, một bộ điều khiển có thể thay đổi trạng thái mong muốn, còn bộ điều khiển khác chịu trách nhiệm hiện thực hóa thay đổi đó.

## Vì sao vòng lặp đối soát quan trọng?

Vòng lặp đối soát mang lại một số khả năng cốt lõi cho vận hành ứng dụng trên cluster:

- **Tự phục hồi:** tài nguyên bị xóa hoặc thiếu có thể được tạo lại để đáp ứng cấu hình đã khai báo.
- **Duy trì cấu hình:** bộ điều khiển phát hiện và xử lý độ lệch trạng thái trong phạm vi trách nhiệm của nó.
- **Triển khai có kiểm soát:** thay đổi phiên bản và cấu hình được thực hiện qua các bước mà bộ điều khiển có thể theo dõi.
- **Mở rộng linh hoạt:** số lượng workload có thể thay đổi theo cấu hình hoặc theo quyết định của bộ điều khiển autoscaling.
- **Giảm thao tác thủ công:** người vận hành mô tả kết quả mong muốn và quan sát tiến trình thay vì liên tục sửa từng tài nguyên riêng lẻ.

Nhờ cơ chế này, trạng thái của ứng dụng được duy trì liên tục trong môi trường có nhiều thành phần và thay đổi đồng thời. Đây cũng là nền tảng của cách vận hành khai báo: cấu hình thể hiện mục tiêu, còn control plane chịu trách nhiệm tiến dần đến mục tiêu đó.

## Giới hạn và những tình huống cần người vận hành can thiệp

Đối soát không bảo đảm mọi sự cố đều tự biến mất. Nó chỉ có thể thực hiện những hành động nằm trong phạm vi quyền hạn và logic của bộ điều khiển, đồng thời phụ thuộc vào tài nguyên và điều kiện thực tế của cluster.

Một số ví dụ thường gặp:

- **Thiếu tài nguyên:** Pod được tạo nhưng không thể được scheduler gán vào node vì CPU hoặc bộ nhớ không đủ.
- **Image không hợp lệ hoặc không truy cập được:** kubelet không thể kéo image nên container không khởi động.
- **Cấu hình hoặc quyền truy cập sai:** workload không đọc được Secret, ConfigMap, volume hoặc tài nguyên cần thiết.
- **Phụ thuộc bên ngoài gặp lỗi:** ứng dụng không kết nối được cơ sở dữ liệu hoặc dịch vụ khác dù Pod đã chạy.
- **Lỗi bên trong ứng dụng:** tiến trình khởi động rồi lỗi liên tục, hoặc trả về kết quả không đúng về mặt nghiệp vụ.

Trong các tình huống này, bộ điều khiển vẫn có thể tiếp tục đối soát nhưng trạng thái mong muốn không đạt được. Hệ thống thường biểu diễn tiến trình qua điều kiện và trạng thái của object, sự kiện hoặc log. Người vận hành cần tìm nguyên nhân gốc, sửa cấu hình, bổ sung tài nguyên hoặc khôi phục dịch vụ phụ thuộc. Vòng lặp đối soát giúp phát hiện và phản ứng với độ lệch; nó không thay thế việc chẩn đoán ứng dụng.

Ngoài ra, các vòng lặp là cơ chế bất đồng bộ. Có một khoảng thời gian giữa lúc trạng thái thay đổi và lúc hệ thống hội tụ. Thời gian này phụ thuộc vào việc phát hiện sự kiện, lịch xử lý, khả năng cấp tài nguyên, thời gian tải image và thời gian khởi động ứng dụng. Vì vậy, không nên giả định một thay đổi sẽ có hiệu lực tức thì.

## Quan sát và chẩn đoán quá trình đối soát

Khi ứng dụng không đạt trạng thái mong muốn, hãy lần theo từng lớp trách nhiệm thay vì chỉ kiểm tra Deployment. Với ví dụ Deployment `web` yêu cầu ba bản sao, có thể bắt đầu bằng các lệnh sau:

```bash
# Xem Deployment, ReplicaSet và Pod thuộc ứng dụng
kubectl get deployment,replicaset,pods -l app=web

# Xem chi tiết trạng thái và điều kiện của Deployment
kubectl describe deployment web

# Xem các sự kiện gần đây trong namespace hiện tại
kubectl get events --sort-by=.metadata.creationTimestamp

# Xem nguyên nhân của một Pod cụ thể
kubectl describe pod <pod-name>

# Đọc log container khi container đã có thể ghi log
kubectl logs <pod-name>
```

Kết quả giúp xác định hệ thống đang dừng ở bước nào:

- Deployment chưa tạo hoặc chưa điều chỉnh ReplicaSet như mong đợi: kiểm tra trạng thái và điều kiện của Deployment.
- ReplicaSet có ít Pod hơn số bản sao yêu cầu: kiểm tra trạng thái ReplicaSet và sự kiện liên quan.
- Pod tồn tại nhưng ở trạng thái `Pending`: kiểm tra sự kiện để tìm vấn đề về scheduling, tài nguyên, volume hoặc ràng buộc node.
- Pod đã được gán node nhưng container không chạy: kiểm tra image, cấu hình, Secret, volume và log.
- Pod chạy nhưng chưa `Ready`: kiểm tra readiness probe và khả năng ứng dụng đáp ứng yêu cầu sẵn sàng.

Khi cần thay đổi ứng dụng, nên cập nhật manifest hoặc nguồn cấu hình được quản lý để trạng thái mong muốn phản ánh đúng ý định vận hành. Việc sửa trực tiếp một tài nguyên con do controller quản lý có thể chỉ có tác dụng tạm thời, vì vòng lặp đối soát có thể đưa tài nguyên đó trở lại trạng thái do tài nguyên cấp cao hơn khai báo.

## Phân biệt các cơ chế thường đi cùng vòng lặp đối soát

Một số cơ chế có liên quan nhưng giải quyết những câu hỏi khác nhau:

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| Vòng lặp đối soát | Trạng thái hiện tại có khớp trạng thái mong muốn không, và cần điều chỉnh gì? | ReplicaSet tạo Pod còn thiếu. |
| Scheduling | Pod chưa được gán node nên chạy ở đâu? | Scheduler chọn node dựa trên tài nguyên và các ràng buộc. |
| Health probe | Container hoặc ứng dụng có đang hoạt động và sẵn sàng theo tiêu chí đã khai báo không? | Liveness probe, readiness probe và startup probe. |
| Autoscaling | Cần bao nhiêu bản sao theo metric và chính sách hiện tại? | HPA cập nhật số bản sao mong muốn. |

Các cơ chế này phối hợp nhưng không thể thay thế nhau. Chẳng hạn, readiness probe cung cấp tín hiệu về khả năng nhận lưu lượng; nó không tự chọn node cho Pod. Scheduler chọn node; nó không quyết định ứng dụng cần ba hay năm bản sao. HPA tính toán số bản sao; ReplicaSet controller mới tạo hoặc xóa Pod để đáp ứng con số đó.

## Ghi nhớ

Vòng lặp đối soát là cơ chế phản hồi liên tục giữa trạng thái mong muốn và trạng thái hiện tại của cluster. Bộ điều khiển quan sát, so sánh, điều chỉnh rồi quan sát lại cho đến khi trạng thái hội tụ hoặc gặp một điều kiện không thể tự giải quyết. Trong Kubernetes, nhiều bộ điều khiển chuyên trách phối hợp với scheduler và kubelet để duy trì workload, xử lý thay đổi và hỗ trợ tự phục hồi.

Khi vận hành, hãy đọc cả `spec`, `status`, điều kiện, sự kiện và log để hiểu độ lệch đang nằm ở đâu. Việc xác định đúng thành phần chịu trách nhiệm sẽ giúp chẩn đoán nhanh hơn và tránh nhầm lẫn giữa số Pod tồn tại, số Pod sẵn sàng và khả năng thực tế của ứng dụng.
