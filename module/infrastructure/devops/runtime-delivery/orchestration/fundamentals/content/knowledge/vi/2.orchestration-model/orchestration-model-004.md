# Mô hình khai báo và mô hình điều khiển bằng chuỗi lệnh

## Bối cảnh: điều phối cần quản lý trạng thái

Trong một cluster, một ứng dụng thường gồm nhiều thành phần chạy trên nhiều máy: Pod chứa container, Deployment quản lý số lượng bản sao, Service cung cấp điểm truy cập ổn định, cùng các tài nguyên cấu hình và lưu trữ. Những thành phần này có thể được tạo, thay đổi hoặc gặp lỗi vào các thời điểm khác nhau. Vì vậy, vận hành cluster cần một cách mô tả điều gì phải tồn tại và một cách đưa trạng thái thực tế tiến gần đến mục tiêu đó.

Hai cách tiếp cận phổ biến là **điều khiển bằng chuỗi lệnh (imperative)** và **quản lý theo mô hình khai báo (declarative)**. Cả hai đều có thể được dùng với Kubernetes. Điểm khác biệt nằm ở cách người vận hành diễn đạt yêu cầu và phần việc mà hệ thống điều phối đảm nhận.

## Mô hình điều khiển bằng chuỗi lệnh

Với mô hình imperative, người vận hành ra lệnh cho hệ thống thực hiện từng hành động cụ thể. Mỗi lệnh thường mô tả một thao tác tại thời điểm chạy, chẳng hạn tạo một Deployment, thay đổi số replica, cập nhật image hoặc xóa một tài nguyên.

Ví dụ, các lệnh sau tạo một Deployment rồi tăng số Pod mong muốn lên bốn:

```bash
kubectl create deployment web --image=nginx:1.27
kubectl scale deployment web --replicas=4
kubectl get deployment web
```

Người vận hành quyết định thứ tự các thao tác. Nếu quy trình cần tạo Deployment, mở rộng số bản sao, rồi thay image, chuỗi lệnh hoặc script phải thể hiện các bước đó. Công cụ thực hiện những hành động được yêu cầu; người vận hành hoặc pipeline chịu trách nhiệm xác định bước tiếp theo dựa trên kết quả.

Mô hình này hữu ích khi cần thao tác nhanh, xử lý một tình huống cụ thể, thử nghiệm trong môi trường phát triển hoặc thực hiện một hành động chẩn đoán. Lệnh `kubectl scale` cũng phù hợp để thay đổi replica ngay trong một tình huống vận hành khẩn cấp.

Tuy nhiên, chuỗi lệnh có thể phụ thuộc vào trạng thái hiện tại của cluster. Một lệnh `create` có thể thất bại nếu tài nguyên đã tồn tại; một script có thể cần kiểm tra kết quả của bước trước khi chạy bước sau. Nếu các thay đổi chỉ được thực hiện trực tiếp trên cluster mà không lưu lại trong cấu hình hoặc hệ thống quản lý phiên bản, nhóm vận hành sẽ khó biết trạng thái nào là chủ đích và khó tái tạo chính xác môi trường.

Điều đó không có nghĩa mọi lệnh imperative đều không thể lặp lại an toàn. Ví dụ, đặt replica thành một giá trị cụ thể có thể cho cùng kết quả khi chạy nhiều lần. **Tính lặp lại an toàn (idempotency) là thuộc tính của thao tác**, không phải đặc quyền riêng của một mô hình. Dù vậy, chuỗi lệnh vẫn yêu cầu người viết quy trình quản lý thứ tự, điều kiện và các bước khôi phục phù hợp.

## Mô hình khai báo

Với mô hình declarative, người vận hành mô tả **trạng thái mong muốn (desired state)** của tài nguyên. Họ khai báo cluster cần có loại tài nguyên nào, tên gì, chạy image nào, cần bao nhiêu bản sao và các thuộc tính liên quan. Bộ điều khiển trong hệ thống điều phối theo dõi trạng thái thực tế, so sánh với trạng thái mong muốn rồi thực hiện các hành động cần thiết để đưa hai trạng thái lại gần nhau.

Ví dụ, manifest sau khai báo một Deployment tên `web` với ba Pod chạy image `nginx:1.27`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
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
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
```

Lưu nội dung này vào `deployment.yaml`, sau đó có thể kiểm tra khác biệt và áp dụng cấu hình:

```bash
kubectl diff -f deployment.yaml
kubectl apply -f deployment.yaml
kubectl rollout status deployment/web
```

Manifest nói rõ **kết quả cần đạt**, nhưng không liệt kê từng bước nội bộ để tạo và duy trì ba Pod. Người vận hành không cần tự viết lệnh tạo từng Pod, theo dõi từng Pod rồi tạo Pod thay thế khi có Pod bị xóa. Deployment controller đảm nhận phần điều phối vòng đời ReplicaSet và Pod để duy trì số replica đã khai báo.

Trong Kubernetes, trường `spec` của đối tượng thường chứa cấu hình mong muốn. Trường `status` phản ánh những gì hệ thống quan sát được, chẳng hạn số replica đã sẵn sàng. Người vận hành cập nhật `spec`; các controller và thành phần liên quan liên tục làm việc để `status` tiến gần đến mục tiêu trong `spec`.

## Vòng lặp đối soát trạng thái

Trung tâm của mô hình khai báo là **vòng lặp đối soát (reconciliation loop)**. Một controller thường thực hiện chu trình khái quát sau:

1. **Quan sát:** đọc tài nguyên và trạng thái hiện tại từ API của cluster.
2. **So sánh:** đối chiếu trạng thái hiện tại với trạng thái mong muốn.
3. **Tính hành động:** xác định phần chênh lệch cần xử lý.
4. **Thực thi:** tạo, cập nhật hoặc xóa tài nguyên liên quan để thu hẹp chênh lệch.
5. **Lặp lại:** tiếp tục quan sát và đối soát, kể cả khi lần trước đã thực hiện hành động.

Ví dụ, Deployment khai báo `replicas: 3` nhưng chỉ còn hai Pod hoạt động. Deployment controller nhận thấy số Pod hiện có thấp hơn mục tiêu và yêu cầu tạo Pod thay thế thông qua ReplicaSet. Scheduler tìm node phù hợp cho Pod chưa được gán node; kubelet trên node được chọn phối hợp với container runtime để khởi chạy container. Khi Pod đáp ứng điều kiện sẵn sàng, trạng thái của Deployment được cập nhật tương ứng.

Nếu một người hoặc một tiến trình xóa một Pod do Deployment quản lý, controller có thể tạo Pod khác để khôi phục số lượng mong muốn. Đây là cơ sở của khả năng tự phục hồi ở cấp workload. Nếu cluster không còn node đủ tài nguyên hoặc image không thể tải, controller vẫn có thể tiếp tục thử đối soát nhưng mục tiêu chưa đạt được. Vì thế, trạng thái khai báo không bảo đảm mọi yêu cầu sẽ hoàn thành tức thì; nó cung cấp mục tiêu để các thành phần điều phối liên tục cố gắng đạt tới.

Quá trình này thường mang tính **hội tụ dần (eventual convergence)**. Có độ trễ giữa lúc người vận hành gửi cấu hình, lúc API lưu thay đổi và lúc các controller hoàn tất hành động. Trong khoảng thời gian đó, trạng thái quan sát được có thể chưa khớp với trạng thái mong muốn. Việc kiểm tra `status`, sự kiện và log giúp xác định quá trình đang tiến triển hay bị chặn bởi một điều kiện nào đó.

## So sánh hai cách tiếp cận

| Khía cạnh | Điều khiển bằng chuỗi lệnh (imperative) | Mô hình khai báo (declarative) |
|---|---|---|
| Cách diễn đạt | Nêu hành động cần thực hiện | Nêu trạng thái cần đạt |
| Trách nhiệm điều phối | Người vận hành hoặc script sắp xếp các bước | Controller liên tục đối soát và thực hiện các bước cần thiết |
| Thông tin chính | Lệnh và thứ tự thực thi | Manifest và trạng thái mong muốn |
| Phản ứng với sai lệch | Cần chạy thêm lệnh hoặc logic trong script | Controller phát hiện sai lệch trong các vòng đối soát |
| Khả năng xem lại | Phụ thuộc vào lịch sử lệnh và script được lưu | Có thể xem, review và quản lý manifest trong hệ thống phiên bản |
| Tình huống phù hợp | Thao tác nhanh, thử nghiệm, chẩn đoán hoặc xử lý trực tiếp | Quản lý workload ổn định, lặp lại và đồng bộ cấu hình trên cluster |

Khác biệt quan trọng nhất là nơi lưu giữ ý định vận hành. Với imperative, ý định thường được thể hiện qua các hành động đã chạy. Với declarative, ý định được thể hiện rõ trong cấu hình trạng thái mong muốn và có thể được áp dụng lại để khôi phục trạng thái.

## Một thay đổi declarative diễn ra như thế nào?

Giả sử ứng dụng cần tăng từ ba lên năm Pod. Người vận hành sửa manifest, đổi `spec.replicas` từ `3` thành `5`, rồi áp dụng lại:

```yaml
spec:
  replicas: 5
```

Sau khi API server chấp nhận cập nhật, Deployment controller quan sát thấy mục tiêu mới. Controller cập nhật ReplicaSet để duy trì năm Pod. Scheduler xử lý các Pod chưa được gán node; kubelet trên những node phù hợp tạo và theo dõi container. Deployment controller tiếp tục theo dõi số Pod sẵn sàng và cập nhật trạng thái rollout.

Nếu nhóm vận hành cần nâng phiên bản ứng dụng, họ thay trường `image` trong manifest, chẳng hạn từ `nginx:1.27` sang một phiên bản đã kiểm thử. Khi áp dụng cấu hình, Deployment controller điều phối rollout theo chiến lược được khai báo trong Deployment. Với chiến lược RollingUpdate, các Pod phiên bản mới được tạo và kiểm tra mức độ sẵn sàng theo chính sách rollout; các Pod cũ được thay thế dần theo giới hạn cập nhật. Người vận hành theo dõi tiến trình bằng `kubectl rollout status deployment/web`.

Trong toàn bộ quá trình, người vận hành mô tả phiên bản và quy mô đích. Kubernetes quyết định các bước cụ thể để tiến đến trạng thái đó, dựa trên controller, scheduler, cấu hình rollout và tài nguyên hiện có của cluster.

## Kết hợp imperative và declarative trong vận hành

Hai mô hình có thể cùng xuất hiện trong một quy trình. Một nhóm có thể dùng manifest để quản lý cấu hình dài hạn, đồng thời dùng lệnh imperative để kiểm tra hoặc xử lý một tình huống tạm thời. Ví dụ:

```bash
# Kiểm tra trạng thái workload
kubectl get deployment web
kubectl describe deployment web

# Xem các Pod do workload tạo ra
kubectl get pods -l app=web -o wide

# Theo dõi rollout sau khi cập nhật manifest
kubectl rollout status deployment/web
```

Trong môi trường production, manifest thường được lưu trong hệ thống quản lý phiên bản. Thay đổi đi qua review và pipeline triển khai; công cụ triển khai hoặc GitOps controller áp dụng cấu hình đã được phê duyệt vào cluster. Cách làm này tạo dấu vết thay đổi, hỗ trợ khôi phục cấu hình và giúp nhiều môi trường sử dụng cùng một nguồn cấu hình có kiểm soát.

Lệnh imperative vẫn hữu ích cho thao tác có chủ đích, nhưng nếu thay đổi một trường đang được manifest hoặc GitOps quản lý, cấu hình nguồn có thể không còn phản ánh trạng thái thực tế. Ở lần áp dụng tiếp theo, hệ thống có thể đưa trường đó trở lại giá trị trong manifest. Vì vậy, sau một điều chỉnh tạm thời, nhóm vận hành nên quyết định rõ có cập nhật thay đổi vào cấu hình nguồn hay hoàn nguyên cluster về cấu hình đã khai báo.

## Những điểm cần chú ý khi dùng mô hình khai báo

- **Khai báo trạng thái không đồng nghĩa hoàn tất ngay:** `kubectl apply` xác nhận yêu cầu đã được gửi và xử lý ở API; cần quan sát rollout, Pod và sự kiện để biết workload đã sẵn sàng hay chưa.
- **Cần quản lý nguồn cấu hình:** lưu manifest trong hệ thống quản lý phiên bản, review thay đổi và ghi nhận phiên bản image giúp tái tạo cũng như truy vết trạng thái mong muốn.
- **Tránh nhiều bên cùng quản lý một trường:** nếu script, người vận hành và controller khác nhau liên tục ghi cùng một trường, cấu hình có thể dao động hoặc khó xác định bên sở hữu. Với Server-Side Apply, Kubernetes hỗ trợ theo dõi quyền sở hữu field; nhóm vận hành vẫn cần thống nhất quy tắc quản lý.
- **Hiểu rõ hành vi xóa:** xóa một tài nguyên khỏi file manifest không tự động có nghĩa `kubectl apply` sẽ xóa tài nguyên đó khỏi cluster. Việc dọn tài nguyên không còn khai báo cần cơ chế prune được cấu hình rõ ràng hoặc công cụ quản lý vòng đời có hỗ trợ hành vi này.
- **Khai báo cả điều kiện vận hành cần thiết:** số replica, probe, giới hạn tài nguyên, chính sách cập nhật và cấu hình lưu trữ ảnh hưởng trực tiếp đến khả năng duy trì workload. Chỉ khai báo image và số replica có thể chưa đủ cho một dịch vụ production.
- **Theo dõi cả nguyên nhân không hội tụ:** thiếu CPU hoặc bộ nhớ, node không sẵn sàng, lỗi kéo image, cấu hình quyền truy cập sai hoặc volume không gắn được đều có thể khiến trạng thái thực tế không đạt mục tiêu.

## Chọn mô hình phù hợp

Imperative phù hợp khi cần thực hiện một hành động đơn lẻ, thao tác khám phá hoặc can thiệp có kiểm soát trong lúc chẩn đoán. Declarative phù hợp khi cần mô tả và duy trì trạng thái workload qua nhiều lần triển khai, nhiều node hoặc nhiều môi trường. Với cluster Kubernetes được vận hành lâu dài, cấu hình khai báo được quản lý bằng phiên bản thường là nền tảng tốt để duy trì tính nhất quán; các lệnh imperative hỗ trợ kiểm tra và xử lý tình huống cụ thể.

Khi lựa chọn, hãy xác định ai chịu trách nhiệm duy trì trạng thái sau thao tác. Nếu một lệnh chỉ thay đổi cluster tại một thời điểm, cần biết thay đổi đó có được ghi vào cấu hình nguồn hay sẽ bị lần đối soát tiếp theo thay thế. Nếu manifest mô tả trạng thái đích, cần có cơ chế theo dõi để phát hiện khi cluster chưa hội tụ và tìm ra nguyên nhân.

Trong điều phối container, tư duy khai báo kết nối trực tiếp với các năng lực cốt lõi của cluster: scheduler phân bổ workload, controller duy trì số lượng và vòng đời Pod, Service hỗ trợ discovery và truy cập, các controller lưu trữ xử lý yêu cầu volume, còn cơ chế rollout và tự phục hồi giúp ứng dụng tiếp tục hoạt động khi trạng thái thực tế thay đổi. Hiểu rõ hai mô hình giúp người học giải thích được vì sao Kubernetes tập trung vào trạng thái mong muốn và vì sao việc quan sát trạng thái thực tế vẫn là một phần thiết yếu của vận hành.
