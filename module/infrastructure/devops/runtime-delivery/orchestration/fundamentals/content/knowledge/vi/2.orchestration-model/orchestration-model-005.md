# Hội tụ, tính lũy đẳng và giới hạn bảo đảm của một lần thao tác

## 1. Vì sao một thao tác điều phối không kết thúc ở lúc gửi lệnh?

Trong một cluster, người vận hành thường gửi yêu cầu để tạo, cập nhật, mở rộng hoặc xóa workload. Tuy nhiên, việc API server tiếp nhận yêu cầu mới chỉ là một bước trong quá trình. Sau đó, controller cần quan sát tài nguyên, so sánh trạng thái hiện tại với trạng thái được khai báo, rồi thực hiện các thay đổi cần thiết. Scheduler có thể phải tìm node phù hợp; kubelet cần khởi chạy container; ứng dụng cần vượt qua các bước kiểm tra sẵn sàng trước khi nhận lưu lượng.

Vì các hoạt động này diễn ra qua nhiều thành phần và có thể kéo dài, một lệnh trả về thành công không đồng nghĩa ứng dụng đã hoạt động hoàn chỉnh. Điều phối container vì thế dựa vào ba ý tưởng có liên quan:

- **Hội tụ (*convergence*):** trạng thái thực tế dần tiến tới trạng thái mong muốn khi các điều kiện cần thiết được đáp ứng.
- **Tính lũy đẳng (*idempotency*):** thực hiện cùng một thao tác nhiều lần có thể tạo ra hiệu quả cuối cùng tương đương với thực hiện một lần.
- **Giới hạn bảo đảm của một lần thao tác:** cần phân biệt yêu cầu đã được tiếp nhận, tài nguyên đã được cập nhật, workload đã sẵn sàng và ứng dụng đã phục vụ đúng nghiệp vụ.

Ba ý tưởng này giúp thiết kế quy trình triển khai có thể thử lại an toàn, hiểu đúng trạng thái bất đồng bộ và chẩn đoán được trường hợp một thao tác đã thành công ở một lớp nhưng chưa hoàn thành ở lớp tiếp theo.

## 2. Hội tụ trạng thái là gì?

Một hệ thống điều phối thường có hai góc nhìn về trạng thái:

- **Trạng thái mong muốn (*desired state*):** mục tiêu được khai báo trong tài nguyên, ví dụ Deployment cần ba replica của một phiên bản image.
- **Trạng thái quan sát được (*observed state*):** những gì cluster đang ghi nhận, ví dụ có hai Pod đang chạy, một Pod đang chờ lập lịch và chỉ có một Pod sẵn sàng.

Gọi trạng thái mong muốn là `D`, trạng thái thực tế tại thời điểm `t` là `A(t)`. Khi `A(t)` khác `D`, controller thực hiện hành động để giảm khác biệt. Nếu các điều kiện phù hợp được duy trì, trạng thái thực tế có thể tiến dần tới một trạng thái ổn định đáp ứng `D`.

Ví dụ, Deployment `orders-api` yêu cầu ba Pod. Ban đầu cluster chưa có Pod nào. Deployment controller tạo ReplicaSet; ReplicaSet tạo các Pod; scheduler gán Pod vào node; kubelet khởi chạy container. Trong quá trình này, số Pod có thể lần lượt là 0, 1, 2 rồi 3. Sau đó, readiness probe kiểm tra ứng dụng. Chỉ khi đủ điều kiện, các Pod mới được tính là sẵn sàng phục vụ.

```mermaid
flowchart TD
    A[Đọc trạng thái mong muốn] --> B[Quan sát trạng thái hiện tại]
    B --> C{Đã đáp ứng mục tiêu?}
    C -- Chưa --> D[Xác định phần chênh lệch]
    D --> E[Thực hiện hành động điều chỉnh]
    E --> F[Chờ hệ thống và workload phản hồi]
    F --> B
    C -- Rồi --> G[Tiếp tục theo dõi]
    G --> B
```

Quá trình này được gọi là *reconciliation loop* (vòng lặp đối soát hoặc điều hòa trạng thái). Controller không chỉ chạy một lần sau khi người dùng gửi lệnh. Nó tiếp tục quan sát và xử lý thay đổi trong suốt vòng đời tài nguyên. Nếu một Pod bị xóa sau khi Deployment đã đạt ba replica, controller lại nhận ra số lượng bị thiếu và tạo Pod thay thế.

### 2.1. Hội tụ không có nghĩa mọi thành phần đổi trạng thái cùng lúc

Các thành phần trong cluster cập nhật trạng thái ở những thời điểm khác nhau. API server có thể lưu cấu hình mới trước khi controller xử lý; controller có thể tạo Pod trước khi scheduler gán node; kubelet có thể khởi chạy container trước khi ứng dụng sẵn sàng. Vì vậy, trạng thái trung gian là bình thường.

Hội tụ thường mang tính **cuối cùng** (*eventual convergence*): nếu hệ thống có đủ thời gian, các thành phần cần thiết hoạt động, không có thay đổi xung đột liên tục và các ràng buộc có thể thỏa mãn, trạng thái quan sát được sẽ tiến tới mục tiêu. Không nên hiểu eventual convergence là một cam kết rằng mọi yêu cầu đều hoàn thành trong một khoảng thời gian cố định.

Ví dụ, manifest yêu cầu ba replica nhưng cluster chỉ còn đủ CPU cho hai Pod. Controller vẫn có thể tạo đối tượng Pod thứ ba, nhưng scheduler để Pod đó ở trạng thái `Pending`. Cấu hình mong muốn đã được lưu, song workload chưa hội tụ vì thiếu tài nguyên. Khi có node mới hoặc tài nguyên được giải phóng, Pod có thể được lập lịch và quá trình tiếp tục.

### 2.2. Điều kiện giúp hệ thống hội tụ

Hội tụ phụ thuộc vào cả mục tiêu lẫn môi trường thực thi. Một số điều kiện thường cần có:

1. Tài nguyên được khai báo hợp lệ và có thể được API server chấp nhận.
2. Controller, scheduler, kubelet và các thành phần phụ thuộc hoạt động đủ ổn định để tiếp tục xử lý.
3. Cluster có đủ tài nguyên hoặc có khả năng bổ sung tài nguyên đáp ứng yêu cầu.
4. Image, cấu hình, Secret, volume và các dịch vụ phụ thuộc có thể truy cập.
5. Các ràng buộc scheduling, chính sách bảo mật và quota không mâu thuẫn với mục tiêu.
6. Không có tác nhân khác liên tục ghi đè trạng thái theo một mục tiêu đối lập.

Nếu một điều kiện không được đáp ứng, hệ thống có thể tiếp tục thử lại nhưng vẫn không đạt trạng thái mong muốn. Ví dụ, image không tồn tại có thể khiến container liên tục gặp `ImagePullBackOff`; probe cấu hình sai có thể khiến Pod không bao giờ sẵn sàng; quota hết hạn mức có thể ngăn tạo thêm Pod.

Do đó, khi một tài nguyên không hội tụ, câu hỏi hữu ích là “điều kiện nào đang ngăn bước tiếp theo?” thay vì chỉ lặp lại lệnh triển khai. Cần quan sát trạng thái và sự kiện ở từng lớp để xác định điểm nghẽn.

## 3. Vòng lặp đối soát trong Kubernetes

Trong Kubernetes, nhiều controller chịu trách nhiệm cho các loại tài nguyên khác nhau. Một controller thường theo dõi một nhóm đối tượng, tính toán trạng thái cần có và tạo yêu cầu cập nhật thông qua API server. Những vòng lặp này hoạt động độc lập nhưng phối hợp qua trạng thái tài nguyên.

Ví dụ với Deployment:

1. Người dùng gửi manifest Deployment với `spec.replicas: 3`.
2. API server kiểm tra và lưu tài nguyên.
3. Deployment controller phát hiện Deployment cần một ReplicaSet tương ứng với Pod template.
4. ReplicaSet controller tạo các Pod để đạt số replica yêu cầu.
5. Scheduler chọn node cho từng Pod chưa được gán node.
6. Kubelet trên node yêu cầu container runtime tạo và chạy container.
7. Các probe và điều kiện trạng thái phản ánh khả năng khởi động, sẵn sàng và khả dụng của workload.
8. Controller tiếp tục quan sát; nếu có khác biệt, nó lại điều chỉnh.

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant API as API server
    participant DC as Deployment controller
    participant RC as ReplicaSet controller
    participant S as Scheduler
    participant K as Kubelet / Runtime
    U->>API: Apply Deployment (replicas=3)
    API-->>U: Tài nguyên được chấp nhận
    DC->>API: Quan sát Deployment, tạo/điều chỉnh ReplicaSet
    RC->>API: Tạo Pod theo số replica
    S->>API: Gán node cho Pod chưa được lập lịch
    K->>API: Cập nhật trạng thái Pod
    K->>K: Tải image và khởi chạy container
    K->>API: Báo cáo trạng thái và điều kiện sẵn sàng
    DC->>API: Tiếp tục đối soát trạng thái
```

Sơ đồ là luồng khái quát. Trên thực tế, các controller dùng cơ chế watch và hàng đợi để nhận biết thay đổi; chúng có thể xử lý lại cùng một đối tượng nhiều lần. Watch có thể bị ngắt hoặc cần đồng bộ lại, vì vậy controller phải dựa vào trạng thái hiện tại có thể đọc được từ API thay vì giả định mọi sự kiện đều được nhận đúng một lần.

Sự kiện (*event*) hữu ích để đánh thức hoặc cung cấp ngữ cảnh cho controller, nhưng không nên xem một sự kiện đơn lẻ là nguồn chân lý lâu dài. Trạng thái tài nguyên hiện tại mới là cơ sở để xác định còn việc gì cần làm. Một sự kiện có thể bị lặp, đến muộn hoặc không còn phản ánh tình trạng mới nhất khi controller xử lý nó.

## 4. Tính lũy đẳng: thử lại mà không nhân đôi hiệu quả

Một thao tác `f` được gọi là lũy đẳng nếu thực hiện nó một lần hay nhiều lần trên cùng trạng thái đều cho cùng kết quả cuối cùng:

\[
f(f(x)) = f(x)
\]

Ví dụ đơn giản: đặt số replica mong muốn của Deployment thành 3 là thao tác lũy đẳng ở mức trạng thái. Nếu mục tiêu đã là 3, gửi lại yêu cầu đặt thành 3 không làm số replica tăng thành 4 hoặc 5. Ngược lại, thao tác “tăng thêm một replica” là thao tác cộng dồn; lặp lại hai lần sẽ có thể tăng hai replica.

Tính lũy đẳng đặc biệt hữu ích trong hệ thống phân tán vì client không phải lúc nào cũng biết chắc yêu cầu đã được xử lý hay chưa. Một yêu cầu có thể đến API server và được áp dụng, nhưng phản hồi bị mất do mạng. Client chỉ thấy timeout. Nếu thao tác có tính lũy đẳng, client có thể gửi lại cùng mục tiêu mà không vô tình nhân đôi hiệu quả.

### 4.1. Khai báo trạng thái và thao tác mệnh lệnh

Hai cách làm dưới đây minh họa sự khác biệt:

```bash
# Khai báo trạng thái mong muốn: số replica phải là 3
kubectl scale deployment/orders-api --replicas=3
```

Dòng lệnh đặt giá trị đích. Gửi lại cùng lệnh sẽ tiếp tục yêu cầu trạng thái là 3. Ngược lại, một chương trình tự đọc số replica hiện tại rồi tính `hiện tại + 1` đang thực hiện thao tác cộng dồn. Nếu lần đầu đã tăng từ 3 lên 4 nhưng phản hồi bị mất, lần retry có thể đọc 4 rồi tăng tiếp lên 5. Cú pháp `kubectl scale --replicas=4` vẫn là đặt giá trị đích thành 4; rủi ro cộng dồn nằm trong logic đọc rồi tính toán của chương trình gọi lệnh.

Với tài nguyên khai báo, có thể lưu manifest và áp dụng lại:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
```

```bash
kubectl apply -f orders-api.yaml
```

Áp dụng lại cùng cấu hình không có nghĩa Kubernetes tạo thêm một Deployment mới mỗi lần. Công cụ cập nhật tài nguyên hiện có để phản ánh cấu hình được khai báo. Khi Pod template không thay đổi, việc apply lặp lại cùng manifest thường không tạo rollout mới. Nếu cấu hình thay đổi, hệ thống sẽ cập nhật tài nguyên và có thể kích hoạt rollout tương ứng.

### 4.2. Không phải lệnh nào cũng lũy đẳng

Một số ví dụ giúp nhận diện rủi ro khi thử lại:

| Ý định thao tác | Đặc điểm khi lặp lại | Lưu ý |
| --- | --- | --- |
| Đặt `replicas` thành 3 | Cùng một mục tiêu trạng thái; có thể gửi lại an toàn ở mức giá trị đích | Cần tránh controller khác cùng quản lý trường replicas |
| `kubectl apply -f` cùng manifest | Cập nhật tài nguyên để khớp cấu hình khai báo | Nội dung thay đổi có thể tạo tác động mới; server-side apply còn có quy tắc ownership field |
| `kubectl create` một tài nguyên đã tồn tại | Lần sau thường trả lỗi `AlreadyExists` | Không phải cơ chế cập nhật tài nguyên hiện hữu |
| Tăng bộ đếm thêm 1 | Mỗi lần chạy tạo thêm một hiệu quả | Retry có thể làm tăng nhiều hơn dự định |
| Gửi email hoặc tạo đơn hàng mới | Có thể tạo bản ghi hay tác động bên ngoài mới mỗi lần | Cần khóa nghiệp vụ hoặc idempotency key ở lớp ứng dụng |
| Xóa một tài nguyên theo tên | Lần sau có thể nhận `NotFound` nếu tài nguyên đã bị xóa | Kết quả phản hồi khác nhau; cần phân biệt mục tiêu “đảm bảo không còn” với “lệnh trả cùng phản hồi” |

Tính lũy đẳng nói về hiệu quả cuối cùng, không nhất thiết bảo đảm mọi lần gọi trả về cùng mã trạng thái hay cùng nội dung phản hồi. Ví dụ, lần tạo đầu tiên có thể thành công, lần tiếp theo trả `AlreadyExists`; trạng thái cluster vẫn chỉ có một đối tượng cùng tên.

Ngoài ra, một lệnh có vẻ lũy đẳng ở cấp tài nguyên vẫn có thể tạo tác động phụ nếu thiết kế hệ thống không phù hợp. Ví dụ, cập nhật Pod template có thể kích hoạt rollout; controller hoặc ứng dụng có thể thực hiện hook hay tác vụ khởi tạo. Cần xem xét cả tác động phụ, không chỉ trường cấu hình được ghi.

## 5. Retry, timeout và vấn đề “đã làm hay chưa?”

Giả sử client gửi yêu cầu cập nhật Deployment. API server lưu thành công nhưng phản hồi không tới client vì kết nối bị ngắt. Client nhìn thấy timeout và không biết yêu cầu đã được áp dụng hay chưa.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API server
    C->>API: Gửi yêu cầu đặt replicas=3
    API->>API: Kiểm tra và lưu thay đổi
    API--xC: Phản hồi bị mất trên đường truyền
    Note over C: Client chỉ thấy timeout
    C->>API: Gửi lại cùng mục tiêu replicas=3
    API-->>C: Trả về tài nguyên hiện tại
    Note over C,API: Trạng thái đích vẫn là replicas=3
```

Đây là lý do retry cần đi cùng tính lũy đẳng. Timeout chỉ cho biết client không nhận được phản hồi trong thời hạn chờ; nó không chứng minh server chưa thực hiện thao tác. Nếu retry một thao tác không lũy đẳng, hệ thống có thể thực hiện cùng hiệu quả hai lần.

Trong hệ thống nghiệp vụ, một cách phổ biến là dùng **idempotency key**: client gửi một mã duy nhất đại diện cho một yêu cầu nghiệp vụ. Server lưu mã này cùng kết quả xử lý; nếu nhận lại cùng mã, server trả kết quả đã có thay vì tạo thêm hiệu quả mới. Cơ chế này cần được lưu trữ bền vững và có phạm vi hết hạn phù hợp. Nó thường được kết hợp với ràng buộc duy nhất trong cơ sở dữ liệu hoặc transaction để xử lý cạnh tranh giữa các request.

Với Kubernetes, nhiều thao tác được mô hình hóa theo trạng thái mong muốn và controller liên tục đối soát. Điều đó hỗ trợ retry ở cấp điều phối. Tuy nhiên, các tác vụ bên ngoài cluster như tính phí, gửi email, cấp tài khoản hoặc cập nhật hệ thống khác vẫn cần cơ chế chống trùng lặp riêng ở lớp nghiệp vụ.

## 6. Đồng thời nhiều tác nhân: lũy đẳng chưa đủ

Ngay cả khi từng thao tác riêng lẻ có tính lũy đẳng, nhiều tác nhân cùng ghi một tài nguyên vẫn có thể tạo ra kết quả khó dự đoán.

Ví dụ, đội vận hành đặt Deployment có 4 replica, trong khi Horizontal Pod Autoscaler (HPA) đang điều chỉnh số replica dựa trên tải. Nếu một quy trình triển khai liên tục ghi `spec.replicas: 4`, nó có thể cạnh tranh với HPA và ghi đè quyết định mở rộng. Mỗi lần đặt 4 đều lũy đẳng nếu xét riêng, nhưng hai bộ điều khiển đang theo đuổi hai mục tiêu khác nhau nên trạng thái có thể dao động.

Kubernetes dùng cơ chế phiên bản tài nguyên và kiểm soát cập nhật để giảm nguy cơ ghi đè thay đổi không được quan sát. Trường `metadata.resourceVersion` đại diện phiên bản của đối tượng tại API server. Khi một client cập nhật dựa trên phiên bản cũ, server có thể từ chối bằng lỗi xung đột (`409 Conflict`); client cần đọc trạng thái mới rồi tính toán lại thay đổi.

Server-Side Apply còn theo dõi quyền sở hữu từng field thông qua `managedFields`. Nếu một manager khác đã sở hữu một field và thay đổi có xung đột, yêu cầu có thể bị từ chối trừ khi người gọi xử lý ownership một cách có chủ đích. Đây là tín hiệu cần thống nhất ai chịu trách nhiệm cho từng phần cấu hình.

Một số nguyên tắc khi có nhiều tác nhân:

- Mỗi trường quan trọng nên có một chủ sở hữu rõ ràng, chẳng hạn HPA quản lý số replica khi đã được cấu hình.
- Controller nên thay đổi phần trạng thái thuộc trách nhiệm của mình và tránh ghi đè không cần thiết lên các field khác.
- Khi gặp `Conflict`, cần đọc phiên bản mới và tính toán lại; không nên lặp vô hạn cùng một payload cũ.
- Với thao tác nhạy cảm như xóa đối tượng, có thể dùng precondition theo UID hoặc resource version để tránh tác động nhầm lên một đối tượng mới được tạo lại cùng tên.

## 7. Một lần thao tác bảo đảm được những gì?

Trong Kubernetes, các lớp hoàn thành cần được phân biệt rõ. Một lệnh `kubectl apply` thành công thường cho biết API server đã chấp nhận và lưu cấu hình tài nguyên. Nó không tự chứng minh toàn bộ các bước sau đã hoàn tất.

| Mức quan sát | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Client nhận phản hồi thành công từ API | Yêu cầu đã được API server xử lý theo kết quả trả về | Pod đã được tạo, ứng dụng đã chạy |
| Tài nguyên có `spec` mới | Trạng thái mong muốn đã được ghi nhận | Controller đã xử lý hết thay đổi |
| Controller đã quan sát generation mới | Controller đã nhận biết phiên bản cấu hình tương ứng | Tất cả Pod đã sẵn sàng |
| Pod ở trạng thái `Running` | Các container chính đã được khởi chạy theo trạng thái được báo cáo | Ứng dụng đã sẵn sàng hoặc nghiệp vụ hoạt động đúng |
| Deployment có đủ replica `Available` | Đủ số Pod khả dụng theo điều kiện Deployment | Người dùng bên ngoài chắc chắn truy cập thành công hoặc dữ liệu nghiệp vụ chính xác |
| Kiểm thử qua Service thành công | Đường truy cập được kiểm tra đang hoạt động tại thời điểm kiểm thử | Mọi vùng mạng, mọi request và mọi tình huống tải đều thành công |

### 7.1. API thành công không đồng nghĩa rollout hoàn tất

Ví dụ:

```bash
kubectl apply -f orders-api.yaml
```

Lệnh này áp dụng manifest. Để chờ rollout của Deployment, có thể dùng:

```bash
kubectl rollout status deployment/orders-api --timeout=120s
```

Lệnh thứ hai theo dõi trạng thái rollout trong thời hạn chờ đã đặt. Nếu hết thời gian mà Deployment chưa hoàn tất, lệnh trả lỗi timeout; điều đó không nhất thiết có nghĩa quá trình đã dừng. Controller vẫn có thể tiếp tục đối soát sau khi lệnh client kết thúc.

Ngay cả khi rollout hoàn tất, vẫn cần kiểm tra đường truy cập của ứng dụng, phụ thuộc bên ngoài và kết quả nghiệp vụ. Readiness probe chỉ có ý nghĩa theo logic do nhóm phát triển định nghĩa; nếu probe kiểm tra quá hời hợt, Pod có thể được đánh dấu sẵn sàng dù một chức năng quan trọng vẫn lỗi.

### 7.2. Một lần apply không phải transaction trên toàn cluster

Một thay đổi ứng dụng có thể liên quan đến Deployment, Service, ConfigMap, Secret, PVC và các tài nguyên khác. Việc áp dụng nhiều tài nguyên không tạo thành một transaction nguyên tử duy nhất trên toàn cluster. Một số tài nguyên có thể được cập nhật thành công trong khi tài nguyên khác bị từ chối do schema, quyền truy cập hoặc xung đột.

Vì vậy, quy trình phát hành cần có thứ tự phụ thuộc, bước xác minh sau mỗi giai đoạn và cách xử lý khi chỉ một phần thay đổi thành công. Với dữ liệu, cần tính đến tương thích ngược giữa phiên bản ứng dụng và schema; rollback manifest không tự hoàn tác dữ liệu đã thay đổi.

### 7.3. Không có bảo đảm “exactly once” chung cho mọi tác động

Trong hệ thống phân tán, việc bảo đảm một tác động xảy ra chính xác một lần qua mọi lỗi mạng, retry và khởi động lại là rất khó. Nhiều hệ thống chọn giao nhận ít nhất một lần (*at-least-once*) và thiết kế bên nhận có tính lũy đẳng để xử lý thông điệp trùng. Một số hệ thống chọn tối đa một lần (*at-most-once*), chấp nhận khả năng tác động bị mất để tránh lặp.

Kubernetes controller cũng cần chịu được việc cùng một đối tượng được đưa vào hàng đợi hoặc xử lý lại. Mục tiêu là đạt trạng thái mong muốn, không phải bảo đảm một hàm xử lý chỉ được gọi đúng một lần. Do đó, logic controller phải an toàn khi chạy lặp: đọc trạng thái hiện tại, xác định phần còn thiếu, tạo/cập nhật tài nguyên cần thiết và chấp nhận rằng lần reconcile tiếp theo có thể quan sát cùng trạng thái.

## 8. Ví dụ thực hành: cập nhật và xác minh Deployment

Giả sử nhóm vận hành muốn đưa `orders-api` lên phiên bản `1.4.0` với ba replica. Có thể thực hiện theo các bước sau:

**Bước 1 — Xem trạng thái hiện tại**

```bash
kubectl get deployment orders-api
kubectl get pods -l app=orders-api -o wide
```

**Bước 2 — Áp dụng trạng thái mong muốn**

```bash
kubectl apply -f orders-api.yaml
```

Nếu client timeout, trước tiên đọc lại tài nguyên và trạng thái rollout để xác định thay đổi đã được áp dụng hay chưa. Có thể gửi lại cùng manifest nếu mục tiêu vẫn đúng và manifest không chứa thao tác có tác động phụ ngoài ý muốn.

**Bước 3 — Theo dõi rollout**

```bash
kubectl rollout status deployment/orders-api --timeout=120s
kubectl get deployment orders-api -o wide
```

**Bước 4 — Kiểm tra Pod và điều kiện**

```bash
kubectl get pods -l app=orders-api
kubectl describe deployment orders-api
kubectl describe pod <pod-name>
```

**Bước 5 — Kiểm tra sự kiện khi chưa hội tụ**

```bash
kubectl get events --sort-by=.metadata.creationTimestamp
```

Một số dấu hiệu thường gặp:

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| Pod `Pending` | Thiếu CPU/bộ nhớ, quota, node selector, affinity, taint/toleration hoặc volume chưa gắn được |
| `ImagePullBackOff` | Tên/tag image sai, registry không truy cập được hoặc thiếu quyền kéo image |
| `CrashLoopBackOff` | Ứng dụng thoát liên tục, cấu hình hoặc dependency sai, lệnh khởi động lỗi |
| Pod `Running` nhưng `0/1 Ready` | Readiness probe thất bại, ứng dụng chưa hoàn tất khởi tạo hoặc chưa thể phục vụ |
| Deployment thiếu `Available` replica | Pod chưa sẵn sàng, rollout bị chặn hoặc thiếu tài nguyên |
| `Conflict` khi cập nhật | Client dùng phiên bản cũ hoặc field đang được manager khác sở hữu |

Để xem các trường trạng thái của Deployment:

```bash
kubectl get deployment orders-api -o yaml
```

Có thể đối chiếu `metadata.generation` với `status.observedGeneration` để biết controller đã quan sát generation hiện tại hay chưa. Sau đó xem các điều kiện trong `status.conditions`, cùng `replicas`, `readyReplicas` và `availableReplicas`. `observedGeneration` phù hợp để xác định controller đã nhận biết cấu hình mới; nó không tự chứng minh mọi replica đã sẵn sàng hoặc request nghiệp vụ thành công.

## 9. Thiết kế thao tác điều phối có thể thử lại an toàn

Khi xây dựng pipeline hoặc công cụ tự động hóa cluster, nên xác định rõ mỗi bước đang đặt trạng thái hay tạo một tác động cộng dồn.

| Câu hỏi thiết kế | Cách xử lý phù hợp |
| --- | --- |
| Có thể gửi lại yêu cầu sau timeout không? | Ưu tiên mô tả trạng thái đích; nếu là thao tác nghiệp vụ, bổ sung idempotency key hoặc ràng buộc chống trùng |
| Làm sao biết thay đổi đã được controller xử lý? | Quan sát generation, điều kiện trạng thái và trạng thái workload tương ứng |
| Có nhiều công cụ cùng sửa một tài nguyên không? | Xác định ownership theo field; dùng cơ chế kiểm soát xung đột và tránh hai nguồn cấu hình cạnh tranh |
| Một lần phát hành cập nhật nhiều tài nguyên? | Chia giai đoạn theo phụ thuộc, kiểm tra kết quả từng giai đoạn và có kế hoạch xử lý khi thành công một phần |
| Làm sao biết ứng dụng thực sự hoạt động? | Kiểm tra readiness, Service, đường truy cập thực tế và các chỉ số nghiệp vụ phù hợp |
| Điều gì xảy ra khi controller hoặc node tạm thời không khả dụng? | Thiết kế quy trình chờ, retry có backoff và quan sát sự kiện; không coi timeout của client là kết luận cuối cùng |

Một quy trình retry tốt cần có giới hạn số lần thử hoặc thời gian tổng, khoảng chờ tăng dần (*exponential backoff*) và thêm độ ngẫu nhiên (*jitter*) khi nhiều client có thể thử lại đồng thời. Retry liên tục với tốc độ cao có thể làm tăng tải lên API server hoặc dịch vụ đang gặp sự cố. Với lỗi không thể tự phục hồi như manifest sai hoặc thiếu quyền, cần dừng và báo lỗi rõ ràng thay vì tiếp tục lặp.

## 10. Những giới hạn cần nhớ

Hội tụ, tính lũy đẳng và retry giúp hệ thống điều phối bền vững trước những thay đổi và lỗi tạm thời, nhưng chúng không tạo ra bảo đảm tuyệt đối.

- Hội tụ cần điều kiện phù hợp; thiếu tài nguyên, phụ thuộc lỗi hoặc cấu hình không thể thỏa mãn có thể khiến trạng thái tiếp tục lệch mục tiêu.
- Tính lũy đẳng của một thao tác không loại bỏ xung đột khi nhiều tác nhân cùng quản lý một trường hoặc khi có tác động phụ.
- Timeout của client không cho biết chắc server đã thực hiện hay chưa.
- API server chấp nhận tài nguyên không có nghĩa workload đã chạy, sẵn sàng hoặc phục vụ đúng nghiệp vụ.
- Một lệnh áp dụng nhiều tài nguyên không phải transaction nguyên tử trên toàn cluster.
- Rollback cấu hình không tự hoàn tác dữ liệu, message đã gửi hoặc tác động tới hệ thống bên ngoài.
- Controller có thể xử lý cùng đối tượng nhiều lần; logic điều khiển phải an toàn khi lặp và dựa trên trạng thái hiện tại.

## 11. Câu hỏi tự kiểm tra

1. Vì sao API server trả về thành công chưa đủ để kết luận một Deployment đã hội tụ?
2. Nêu một ví dụ về thao tác lũy đẳng và một ví dụ về thao tác cộng dồn có rủi ro khi retry.
3. Nếu client bị timeout sau khi gửi yêu cầu, vì sao không thể kết luận server chưa xử lý?
4. `metadata.generation` và `status.observedGeneration` giúp quan sát điều gì? Chúng không chứng minh điều gì?
5. Vì sao hai tác nhân cùng ghi `spec.replicas` có thể khiến trạng thái dao động dù từng lần ghi đều đặt một giá trị cố định?
6. Khi Deployment có đủ replica `Available`, cần kiểm tra gì thêm để đánh giá khả năng phục vụ của ứng dụng?
7. Vì sao controller cần có khả năng xử lý lặp cùng một đối tượng?

Một hệ thống orchestration đáng tin cậy cần biến yêu cầu thành trạng thái đích có thể quan sát, tiếp tục đối soát cho đến khi đạt điều kiện phù hợp và cho phép thử lại mà không tạo tác động trùng lặp. Người vận hành cần hiểu rõ ranh giới giữa phản hồi của một lệnh, trạng thái tài nguyên và kết quả thực tế của ứng dụng để đưa ra kết luận chính xác khi triển khai hoặc xử lý sự cố.
