# Xác định yêu cầu về thời gian gián đoạn và mức độ sẵn sàng

> **Chương: Tiêu chí lựa chọn.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; sau đó thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, giữ tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bước đầu tiên để chọn đúng chiến lược là **biến yêu cầu “triển khai không gián đoạn” thành các chỉ tiêu có thể đo và kiểm chứng**.

## 1. Vì sao phải chốt yêu cầu trước khi chọn chiến lược?

Hai hệ thống cùng chạy trên Kubernetes có thể cần hai cách triển khai khác nhau:

- Một cổng quản trị nội bộ được phép ngừng 10 phút sau giờ làm việc. Recreate có thể phù hợp vì đơn giản và tiết kiệm tài nguyên.
- Một API thanh toán phục vụ 24/7 phải tiếp nhận yêu cầu trong lúc cập nhật. Cần duy trì các phiên bản hoạt động đồng thời hoặc chuyển lưu lượng sang môi trường đã sẵn sàng; Recreate thường không đáp ứng.
- Một hệ thống có lượng truy cập lớn sắp thay đổi thuật toán rủi ro. Dù không được gián đoạn, chuyển ngay 100% người dùng sang bản mới vẫn quá nguy hiểm. Canary có thể giúp giới hạn phạm vi ảnh hưởng khi đánh giá bản phát hành.

Vì vậy, trước khi hỏi “dùng Rolling Update hay Blue-Green?”, hãy trả lời:

1. **Ai** bị ảnh hưởng nếu dịch vụ ngắt hoặc suy giảm?
2. **Bao lâu** được phép gián đoạn trong một lần triển khai và trong cả kỳ đo?
3. **Bao nhiêu phần trăm** người dùng/yêu cầu có thể bị ảnh hưởng, trong bao lâu?
4. **Dịch vụ phải phục hồi nhanh đến mức nào** khi bản mới lỗi, và có được mất dữ liệu không?
5. **Hạ tầng, ứng dụng, dữ liệu và định tuyến** có thực sự hỗ trợ mục tiêu đó không?

Không có chiến lược triển khai nào tự bảo đảm “zero downtime” chỉ bằng tên gọi. Tính sẵn sàng là kết quả của toàn chuỗi: ứng dụng, replica, health check, cân bằng tải, cơ sở dữ liệu, năng lực tài nguyên và quy trình rollback.

## 2. Định nghĩa đúng “gián đoạn” từ góc nhìn người dùng

**Downtime** là khoảng thời gian dịch vụ không đáp ứng mức chức năng đã cam kết cho đối tượng sử dụng. Cần thống nhất phạm vi đo, vì “Pod đang Running” không đồng nghĩa “khách hàng giao dịch thành công”.

| Dạng ảnh hưởng | Ví dụ trong lúc triển khai | Cần ghi nhận thế nào? |
| --- | --- | --- |
| Gián đoạn hoàn toàn | Toàn bộ request trả lỗi hoặc không kết nối được | Thời gian bắt đầu, kết thúc, số request/người dùng ảnh hưởng |
| Gián đoạn một phần | Một khu vực hoặc 5% người dùng nhận lỗi | Phạm vi người dùng, tỷ lệ lỗi, nhóm chức năng |
| Suy giảm chất lượng | API vẫn trả 200 nhưng p95 latency tăng từ 200 ms lên 3 s | SLI độ trễ và ngưỡng được phép |
| Mất chức năng nghiệp vụ | Trang mở được nhưng không tạo được đơn hàng | Synthetic test/giao dịch nghiệp vụ, không chỉ HTTP health |
| Đứt phiên/kết nối dài | WebSocket rớt hoặc công việc đang xử lý bị hủy khi Pod dừng | Tỷ lệ phiên đứt, khả năng reconnect/retry, số tác vụ thất bại |
| Gián đoạn bảo trì dự kiến | Tạm ngừng có thông báo vào khung giờ bảo trì | Quy tắc tính vào SLO/SLA phải được thỏa thuận trước |

Nên phân biệt **downtime toàn dịch vụ** với **ảnh hưởng của một lần phát hành**. Một bản triển khai có thể không làm dịch vụ ngừng hoàn toàn nhưng vẫn tăng tỷ lệ lỗi ở một nhóm người dùng; trường hợp này vẫn phải được theo dõi.

### 2.1. Chốt phạm vi đo

Với từng dịch vụ, hãy ghi rõ:

- **Hành trình quan trọng:** ví dụ đăng nhập, tạo đơn, thanh toán, tra cứu đơn; không gộp tất cả endpoint nếu mức độ quan trọng khác nhau.
- **Người dùng và vùng phục vụ:** nội bộ hay công khai, một vùng hay đa vùng, giờ hành chính hay 24/7.
- **Điểm đo:** từ bên ngoài qua Ingress/load balancer và các kiểm thử nghiệp vụ; chỉ số bên trong Pod dùng để chẩn đoán bổ sung.
- **Tình huống cần tính:** mất kết nối, HTTP 5xx, timeout, phản hồi quá chậm, lỗi dữ liệu hoặc yêu cầu xử lý lại.
- **Khung thời gian:** mỗi lần phát hành, một ngày, chu kỳ 30 ngày và những khoảng tải cao.

Ví dụ, với API tạo đơn, một HTTP 200 chứa kết quả “không thể lưu đơn hàng” vẫn là thất bại nghiệp vụ. Ngược lại, một số HTTP 4xx do dữ liệu đầu vào không hợp lệ có thể không phải lỗi sẵn sàng của dịch vụ; quy tắc phân loại cần được thống nhất.

## 3. Chuyển yêu cầu thành SLI, SLO và ngân sách lỗi

- **SLI (Service Level Indicator):** phép đo chất lượng thực tế, chẳng hạn tỷ lệ request hợp lệ được xử lý thành công, p95 latency, tỷ lệ thanh toán hoàn tất.
- **SLO (Service Level Objective):** mục tiêu định lượng cho SLI trong một khoảng thời gian, ví dụ “99,95% request tạo đơn hợp lệ thành công trong 30 ngày”.
- **SLA (Service Level Agreement):** cam kết dịch vụ với hệ quả hoặc điều khoản thương mại nếu không đạt; không phải hệ thống nào cũng có SLA chính thức.
- **Error budget (ngân sách lỗi):** phần sai lỗi được phép theo SLO. Đây là ngân sách cho **toàn bộ** nguồn lỗi, bao gồm cả triển khai, sự cố hạ tầng và phụ thuộc bên ngoài, nếu chúng nằm trong phạm vi SLI.

Với SLI dựa trên request:

```text
Availability = số request đủ điều kiện thành công / tổng số request đủ điều kiện
Error budget (request) = tổng request đủ điều kiện × (1 - mục tiêu SLO)
```

Với SLI dựa trên thời gian khả dụng và giả định chu kỳ **30 ngày = 43.200 phút**, ngân sách thời gian gián đoạn tương đương:

| SLO thời gian khả dụng | Thời gian gián đoạn tối đa trong 30 ngày |
| --- | ---: |
| 99,5% | 3 giờ 36 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | 4 phút 19,2 giây |

**Lưu ý cách diễn giải:** bảng là phép đổi từ SLO **dựa trên thời gian**, không phải quyền được ngắt dịch vụ từng ấy phút cho mỗi lần phát hành. Với SLO dựa trên request, lượng truy cập thay đổi theo giờ nên không thể đổi chính xác error budget thành số phút downtime chỉ từ phần trăm SLO.

Ví dụ, dịch vụ có SLO 99,9% theo thời gian chỉ có 43 phút 12 giây ngân sách trong 30 ngày. Nếu bốn lần Recreate mỗi lần ngừng 10 phút, riêng các lần phát hành đã dùng khoảng 40 phút, gần hết ngân sách dù chưa tính lỗi mạng, database và sự cố bất ngờ.

### 3.1. Tách mục tiêu toàn kỳ khỏi giới hạn của từng lần phát hành

Một đặc tả vận hành có thể gồm:

| Chỉ tiêu | Ví dụ yêu cầu | Ý nghĩa với cách triển khai |
| --- | --- | --- |
| SLO khả dụng | ≥ 99,95% request hợp lệ thành công mỗi 30 ngày | Phải đo từ lưu lượng thực; mọi đợt phát hành cần giữ ngân sách lỗi |
| Gián đoạn hoàn toàn mỗi lần phát hành | Không chấp nhận mất khả năng nhận request ở quy mô toàn dịch vụ | Loại Recreate đối với luồng trực tuyến này |
| Ảnh hưởng cục bộ | Tăng lỗi không quá 0,2 điểm phần trăm so với baseline trong 5 phút quan sát | Cần metric theo phiên bản và ngưỡng dừng rollout |
| Độ trễ | p95 của luồng tạo đơn ≤ 500 ms khi chuyển phiên bản | Phải kiểm tra khả năng chịu tải của replica còn lại |
| Phục hồi sau phát hành lỗi | Hoàn nguyên lưu lượng/phiên bản trong ≤ 5 phút | Cần cơ chế rollback đã diễn tập |
| Mất dữ liệu | RPO = 0 cho giao dịch đã xác nhận | Cần bảo đảm ở tầng dữ liệu, không chỉ đổi image |

Các số trong bảng là **ví dụ để viết tiêu chí nghiệm thu**, không phải chuẩn áp dụng sẵn cho mọi dịch vụ. Đội sản phẩm, vận hành và người chịu trách nhiệm dữ liệu phải thống nhất ngưỡng thực tế.

## 4. Phân biệt downtime, RTO, RPO và thời gian rollback

Các thuật ngữ thường bị dùng lẫn nhau nhưng trả lời những câu hỏi khác nhau:

| Thuật ngữ | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Downtime khi triển khai** | Khách hàng không sử dụng được dịch vụ bao lâu lúc phát hành bình thường? | Không được ngắt toàn dịch vụ |
| **RTO — Recovery Time Objective** | Sau sự cố, chậm nhất bao lâu phải khôi phục dịch vụ về mức chấp nhận được? | RTO ≤ 5 phút đối với lỗi release |
| **RPO — Recovery Point Objective** | Khi phục hồi dữ liệu, tối đa được mất bao nhiêu dữ liệu tính theo thời gian? | RPO = 0 với giao dịch đã ghi nhận |
| **Rollback time** | Từ lúc quyết định quay lại đến khi bản/luồng cũ phục vụ ổn định mất bao lâu? | Chuyển lại target group trong ≤ 2 phút |
| **Detection time** | Từ khi lỗi xuất hiện đến khi hệ thống phát hiện và ra quyết định mất bao lâu? | Alert sau 2 cửa sổ quan sát liên tiếp |

Rollback nhanh là một phần để đạt RTO, nhưng **RTO còn gồm thời gian phát hiện, ra quyết định, thực thi và xác nhận phục hồi**. Rollback mã ứng dụng cũng không tự phục hồi dữ liệu đã bị ghi sai hoặc đã bị migration phá hủy.

Với yêu cầu nghiêm ngặt, nên đo cả thời gian phục hồi thực tế từ lần diễn tập gần nhất. Một lệnh rollback có sẵn nhưng mất 15 phút chờ pull image, warm cache hoặc cập nhật định tuyến sẽ không đáp ứng RTO 5 phút.

## 5. Các yếu tố kỹ thuật quyết định có đạt được mức sẵn sàng hay không

### 5.1. Replica và năng lực tải dự phòng

Rolling Update thường cần ít nhất hai replica sẵn sàng cho dịch vụ trực tuyến; một replica duy nhất **có thể** được cập nhật không gián đoạn nếu cho phép tạo Pod mới trước khi xóa Pod cũ, có đủ tài nguyên và điều phối lưu lượng đúng, nhưng vẫn là một điểm yếu về độ sẵn sàng.

Đặt `maxUnavailable: 0` giúp Deployment không chủ động giảm số Pod khả dụng trong quá trình Rolling Update, nhưng không loại bỏ lỗi ứng dụng, node hỏng hay thiếu tài nguyên. Đặt `maxSurge: 1` yêu cầu có chỗ cho một Pod bổ sung; nếu cluster không có khả năng cấp phát Pod mới, rollout có thể bị kẹt.

Blue-Green cần tài nguyên để vận hành đồng thời môi trường cũ và mới trong giai đoạn chuyển đổi (có thể gần gấp đôi phần compute của workload). Canary cần một tập Pod hoặc môi trường bản mới và khả năng phân bổ lưu lượng theo tỷ lệ/đối tượng.

### 5.2. Kiểm tra sức khỏe và vòng đời kết nối

Trong Kubernetes:

- **Readiness probe:** báo Pod đã đủ điều kiện nhận request mới. Một Pod chạy được process nhưng chưa kết nối tới phụ thuộc thiết yếu có thể vẫn chưa Ready.
- **Startup probe:** cho ứng dụng khởi động chậm một khoảng phù hợp trước khi các probe khác được áp dụng đầy đủ.
- **Liveness probe:** phát hiện process không thể phục hồi và cần khởi động lại; không nên dùng liveness để quyết định Pod có nhận được traffic ngay lúc khởi tạo hay không.
- **Graceful shutdown:** khi nhận SIGTERM, ứng dụng ngừng nhận công việc mới, hoàn tất/ủy quyền công việc đang xử lý và đóng kết nối trong `terminationGracePeriodSeconds` hợp lý.
- **Load balancer draining:** phía Ingress/gateway/LB phải ngừng gửi yêu cầu mới tới backend sắp rời dịch vụ và xử lý đúng các kết nối đang hoạt động. Việc thay đổi EndpointSlice và cân bằng tải có độ trễ lan truyền.

Không nên dùng “Pod Ready” làm thước đo duy nhất của availability. Cần probe phù hợp, theo dõi error rate/latency và kiểm thử giao dịch thực qua đường truy cập của người dùng.

### 5.3. Tương thích giữa các phiên bản và trạng thái dữ liệu

Trong Rolling Update hoặc Canary, **bản cũ và bản mới thường cùng phục vụ**. Blue-Green cũng cần khả năng quay về bản cũ nếu phát hiện lỗi. Vì vậy:

- API, định dạng message và event phải có giai đoạn tương thích; consumer cũ vẫn đọc được dữ liệu mà producer mới ghi, hoặc có chiến lược chuyển đổi rõ ràng.
- Migration database nên theo hướng **expand → migrate/backfill → contract**: bổ sung cấu trúc mới tương thích, chuyển dần ứng dụng/dữ liệu, chỉ xóa cấu trúc cũ sau khi không còn cần rollback.
- Tác vụ nền, queue consumer, session và cache phải được xem xét riêng; chuyển HTTP traffic không mặc nhiên chuyển hoặc dừng các tác vụ này.
- RPO được bảo vệ bằng thiết kế lưu trữ, giao dịch, replication/backup và quy trình phục hồi; chiến lược thay Pod không bảo đảm RPO.

Nếu thay đổi schema không tương thích bắt buộc phải dừng mọi writer, downtime có thể là giới hạn thực tế dù dùng Blue-Green. Khi đó cần thay đổi thiết kế migration hoặc thống nhất cửa sổ bảo trì.

### 5.4. Định tuyến và khả năng quan sát

Để chuyển lưu lượng an toàn, cần biết lưu lượng đang đi tới phiên bản nào và phiên bản đó có khỏe không. Các metric tối thiểu: request rate, error rate, latency, saturation (CPU, bộ nhớ, connection pool), lỗi nghiệp vụ, queue lag và tình trạng database. Khi Canary, cần **tách metric theo phiên bản/nhóm traffic** để không che khuất lỗi của nhóm nhỏ trong số liệu trung bình toàn hệ thống.

Rolling Update thuần Kubernetes thay lần lượt các Pod và phân phối tới các endpoint Ready; nó **không bảo đảm định tuyến chính xác 5%/95% theo mong muốn**. Muốn điều khiển Canary bằng tỷ lệ traffic thường cần Ingress/gateway, service mesh hoặc cơ chế progressive delivery hỗ trợ weighted routing.

## 6. So sánh chiến lược theo yêu cầu downtime và availability

| Chiến lược | Gián đoạn dự kiến khi vận hành đúng | Tài nguyên bổ sung | Phạm vi rủi ro và yêu cầu chính | Phù hợp khi |
| --- | --- | --- | --- | --- |
| **Recreate** | Có khoảng trống phục vụ vì dừng bản cũ rồi mới chạy bản mới | Thấp, thường không cần hai bản cùng chạy | Ảnh hưởng toàn dịch vụ trong lúc đổi bản; rollback cũng có thể tạo gián đoạn | Có lịch bảo trì chấp nhận được, yêu cầu đơn giản hoặc không thể chạy hai phiên bản cùng lúc |
| **Rolling Update** | Có thể gần như không gián đoạn nếu đủ replica, capacity, readiness và draining | Tăng tạm thời theo `maxSurge` | Nhiều phiên bản cùng tồn tại; lỗi có thể lộ dần khi bản mới nhận traffic | Dịch vụ nhiều replica, thay đổi tương thích ngược, muốn cập nhật liên tục với chi phí vừa phải |
| **Blue-Green** | Có thể chuyển gần như không gián đoạn sau khi Green khỏe; kết nối cũ, TTL hoặc LB vẫn cần xử lý | Cao: duy trì hai môi trường/nhóm workload | Chuyển đồng loạt có thể ảnh hưởng nhiều người dùng; quay về Blue nhanh nếu dữ liệu còn tương thích | Cần kiểm thử trọn môi trường trước cutover, chuyển/hoàn nguyên nhanh, chấp nhận chi phí tài nguyên |
| **Canary** | Có thể gần như không gián đoạn; lỗi bản mới chỉ ảnh hưởng nhóm nhận traffic thử nghiệm nếu điều phối đúng | Thêm workload và hạ tầng định tuyến/quan sát | Giới hạn phạm vi ảnh hưởng theo từng bước, nhưng rollout và rollback phức tạp hơn | Thay đổi có rủi ro cao, lưu lượng lớn, cần quyết định dựa trên metric sản xuất |

**Không có lựa chọn tốt nhất cho mọi trường hợp.** Recreate có thể đáp ứng SLO của hệ thống được phép bảo trì; Rolling Update có thể thất bại nếu thiếu capacity; Blue-Green không sửa được migration không tương thích; Canary không có ý nghĩa nếu không đo riêng được lỗi của nhóm canary.

### Quy tắc chọn nhanh theo yêu cầu

1. **Có được gián đoạn toàn dịch vụ trong lúc phát hành không?** Nếu có và rủi ro vận hành nhỏ, cân nhắc Recreate với thời gian bảo trì đã được phê duyệt.
2. **Nếu không được ngắt, có thể chạy hai phiên bản đồng thời không?** Nếu chưa, xử lý tương thích dữ liệu, session hoặc tài nguyên trước khi chọn Rolling/Blue-Green/Canary.
3. **Có đủ replica và tài nguyên dự phòng cho cập nhật từng phần không?** Nếu có, Rolling Update thường là điểm khởi đầu hợp lý.
4. **Có cần một môi trường mới được kiểm thử đầy đủ trước khi nhận traffic và khả năng chuyển lại nhanh không?** Nếu có và đủ chi phí, cân nhắc Blue-Green.
5. **Rủi ro thay đổi có buộc phải giới hạn nhóm người dùng và quan sát bằng metric không?** Nếu có, cân nhắc Canary với weighted routing và quy tắc tăng/giảm traffic rõ ràng.

Mỗi câu trả lời phải gắn với phép đo và điều kiện hạ tầng, không dựa vào cảm giác rằng một chiến lược “an toàn hơn”.

## 7. Ví dụ triển khai yêu cầu bằng Kubernetes

Giả sử API `orders-api` có SLO 99,95% trong 30 ngày, không chấp nhận ngắt toàn dịch vụ khi phát hành, có ba replica và cluster đủ chỗ cho một Pod bổ sung. Một cấu hình Rolling Update ban đầu có thể là:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/orders-api:2.0.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Ý nghĩa với yêu cầu availability:

- `maxUnavailable: 0`: Deployment chỉ tiến lên khi vẫn duy trì số Pod sẵn sàng yêu cầu, trong điều kiện vận hành bình thường.
- `maxSurge: 1`: cho phép chạy tối đa một Pod bổ sung trong quá trình cập nhật; phải dự trù CPU, RAM, quota và lịch xếp Pod.
- `readinessProbe` và `minReadySeconds`: tránh đưa bản chưa sẵn sàng vào luồng truy cập quá sớm; endpoint `/readyz` phải phản ánh khả năng phục vụ thực tế.
- `terminationGracePeriodSeconds`: tạo thời gian cho ứng dụng xử lý SIGTERM và hoàn tất yêu cầu đang chạy. Ứng dụng và load balancer **vẫn phải triển khai graceful shutdown/draining**; khai báo thời gian không tự làm việc này.

Đây là cấu hình minh họa, chưa bao gồm Service, Ingress, HPA, PDB hay cấu hình triển khai riêng cho ứng dụng. Dù rollout báo thành công, vẫn phải đo SLI từ phía người dùng. `PodDisruptionBudget` chủ yếu áp dụng cho các thao tác eviction tự nguyện như drain node; không thay thế `maxUnavailable` của Deployment khi Rolling Update.

Có thể theo dõi và quay lại phiên bản trước bằng:

```bash
kubectl rollout status deployment/orders-api --timeout=5m
kubectl rollout history deployment/orders-api
kubectl get pods -l app=orders-api -o wide
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api --timeout=5m
```

Chỉ chạy `rollout undo` khi đã đạt điều kiện rollback; một bản revision trước đó phải còn tồn tại. Sau rollback vẫn phải kiểm tra lỗi, latency, dữ liệu và các luồng giao dịch quan trọng; `rollout status` chỉ xác nhận trạng thái rollout của Kubernetes.

Với **Blue-Green**, thay vì thay các Pod trong cùng Deployment, duy trì hai nhóm workload, đưa Green qua health check và synthetic test rồi chuyển Service/Ingress/LB sang Green. Để quay về, chuyển routing lại Blue nếu Blue còn khỏe và dữ liệu tương thích. Với **Canary**, duy trì Stable và Canary, định tuyến ví dụ 5% → 20% → 50% → 100% theo metric; tỷ lệ chính xác cần bộ định tuyến có hỗ trợ, không thể suy ra chỉ từ số Pod.

## 8. Đặt tiêu chí dừng và rollback trước khi phát hành

Một kế hoạch triển khai chỉ khả thi khi định nghĩa **trước** các điều kiện cho phép tiến lên, tạm dừng hoặc quay lại.

| Giai đoạn | Kiểm tra | Hành động nếu không đạt |
| --- | --- | --- |
| Trước phát hành | Baseline error rate/latency ổn định, replica và tài nguyên dự phòng đủ, bản cũ còn phục hồi được, migration tương thích | Chưa phát hành; sửa điều kiện thiếu |
| Khởi động bản mới | Startup/readiness thành công, synthetic test chạy được qua đường truy cập dự kiến | Không chuyển thêm traffic |
| Chuyển traffic / tăng tỷ lệ Canary | So error rate, latency, số giao dịch lỗi, saturation theo bản cũ và mới; quan sát đủ lưu lượng | Tạm dừng tăng traffic, điều tra hoặc rollback |
| Sau cutover | Giao dịch người dùng thành công, kết nối dài không rớt bất thường, queue và dữ liệu đồng bộ | Quay lại bản/luồng cũ nếu còn tương thích; kích hoạt phương án phục hồi dữ liệu nếu cần |
| Hoàn tất | SLO và ngưỡng mỗi lần phát hành còn được đáp ứng, có log mốc thời gian, metric và quyết định | Ghi nhận sự cố/error budget đã dùng và cải thiện lần sau |

Ví dụ giả định cho một Canary API:

```text
Điều kiện tăng từ 5% lên 20%:
- Có tối thiểu 10 phút và đủ số request để metric có ý nghĩa.
- Tỷ lệ lỗi 5xx và lỗi nghiệp vụ của Canary không vượt baseline
  quá 0,2 điểm phần trăm trong cửa sổ quan sát đã thống nhất.
- p95 latency của Canary không vượt 500 ms.
- Không có lỗi migration, mất dữ liệu hoặc queue lag tăng kéo dài.

Điều kiện rollback:
- Chạm ngưỡng lỗi nghiêm trọng đã định nghĩa, hoặc
- SLI xấu đi trong hai cửa sổ liên tiếp, hoặc
- Phát hiện sai lệch dữ liệu/không thể hoàn tất giao dịch quan trọng.
```

Các ngưỡng trên là ví dụ. Với ít traffic, việc thấy “0 lỗi trong 10 phút” không chứng minh bản mới an toàn; phải đủ mẫu hoặc bổ sung synthetic test. Không tăng traffic chỉ vì Pod đã Ready.

**Điểm cần nhớ về rollback:** nếu bản mới đã ghi dữ liệu theo cấu trúc mà bản cũ không đọc được, chuyển traffic lại ngay có thể làm lỗi nặng hơn. Kế hoạch rollback phải bao gồm khả năng đọc/ghi dữ liệu của cả hai bản, trạng thái tác vụ nền và cách xử lý dữ liệu đã phát sinh.

## 9. Ba tình huống lựa chọn

### Tình huống A — Cổng quản trị nội bộ

Ứng dụng chỉ được sử dụng trong giờ hành chính, có khung bảo trì tối đa 15 phút ban đêm, một replica và không có nhu cầu truy cập trong thời gian bảo trì. Phiên bản mới yêu cầu dừng hoàn toàn tiến trình cũ.

**Khuyến nghị:** Recreate trong cửa sổ đã thống nhất, kèm kiểm thử sau khi chạy và kế hoạch quay lại. Đo thời gian thực tế từ khi ngừng phục vụ đến khi giao dịch quản trị hoạt động lại; phải có dư địa nếu khởi động bản mới thất bại. Xác nhận rõ bảo trì có được loại khỏi SLO/SLA hay không.

### Tình huống B — API đặt hàng hoạt động liên tục

API có ba replica, đủ tài nguyên cho một Pod bổ sung, yêu cầu không ngắt toàn dịch vụ và có thể duy trì hai phiên bản ứng dụng cùng kết nối database. Bản phát hành chủ yếu sửa lỗi logic nhỏ.

**Khuyến nghị:** Rolling Update với readiness, draining, capacity dự phòng và theo dõi tỉ lệ giao dịch thành công. Sử dụng giới hạn `maxUnavailable` phù hợp; diễn tập rollback. Nếu triển khai gây lỗi nghiệp vụ dù Pod khỏe, phải dừng hoặc quay lại theo metric.

### Tình huống C — Thay đổi lớn trên hệ thống có hàng triệu request

Hệ thống có SLO nghiêm ngặt, không được ngắt toàn dịch vụ, đang thay thuật toán định giá và cần đánh giá trên traffic thật. Hạ tầng có khả năng phân luồng, giám sát chi tiết theo phiên bản, dữ liệu tương thích và đủ tài nguyên.

**Khuyến nghị:** Canary với các bước tăng traffic và ngưỡng rollback. Chỉ mở rộng khi so sánh error rate, latency và kết quả nghiệp vụ đủ tin cậy. Nếu yêu cầu cốt lõi là kiểm thử toàn bộ môi trường mới trước khi đổi một lần và cần khả năng chuyển về rất nhanh, Blue-Green là lựa chọn thay thế đáng xem xét; đổi đồng loạt 100% vẫn cần quản trị rủi ro riêng.

## 10. Bài thực hành: viết yêu cầu có thể nghiệm thu

Một nhóm viết đề bài như sau:

> “Dịch vụ xử lý đơn hàng phải uptime cao, deploy không lỗi, rollback nhanh. Hiện có 3 Pod, triển khai trên Kubernetes và database dùng chung.”

Yêu cầu này **chưa đủ để chọn chiến lược**. Hãy điền phiếu sau bằng thông tin từ Product Owner, SRE và nhóm dữ liệu:

| Trường cần chốt | Câu trả lời cần có |
| --- | --- |
| Giao dịch nghiệp vụ quan trọng | Endpoint/luồng nào, yêu cầu nào được tính là thành công |
| SLI và cửa sổ đo | Thành công/đủ điều kiện, độ trễ, phạm vi người dùng, 30 ngày hay kỳ khác |
| SLO và error budget | Mục tiêu phần trăm và ngân sách còn lại |
| Giới hạn của một lần release | Gián đoạn hoàn toàn tối đa bao nhiêu giây; lỗi tăng tối đa bao nhiêu |
| Recovery | RTO cho lỗi phát hành, thời gian phát hiện và thời gian rollback đã thử |
| Dữ liệu | RPO, phiên bản schema, tương thích đọc/ghi, phương án backfill và khôi phục |
| Hạ tầng | Replica, khả năng `maxSurge`, autoscaling, zone, health check, LB draining |
| Điều phối traffic | Chỉ rolling theo Pod, chuyển Blue/Green, hay weighted Canary |
| Quy tắc quyết định | Ngưỡng tiến lên, tạm dừng, rollback; ai chịu trách nhiệm |

**Ví dụ đáp án được lượng hóa** (các số giả định, cần hiệu chỉnh theo thực tế):

> “Trong chu kỳ 30 ngày, ≥ 99,95% request tạo đơn hợp lệ phải thành công và p95 latency ≤ 500 ms. Mỗi lần phát hành không được làm toàn bộ dịch vụ mất khả năng nhận request. Khi triển khai, độ tăng tỷ lệ lỗi nghiệp vụ so với baseline không quá 0,2 điểm phần trăm trong cửa sổ 5 phút; nếu vượt ngưỡng hai cửa sổ liên tiếp thì dừng và rollback. RTO khi lỗi release ≤ 5 phút, RPO = 0 đối với đơn đã xác nhận. Cluster phải đủ tài nguyên chạy tối thiểu ba Pod Ready và một Pod surge; ứng dụng hỗ trợ graceful shutdown, hai phiên bản cùng thao tác an toàn trên schema hiện tại. Đo thành công từ phía ingress và synthetic order test.”

Với các giả định đó, **Rolling Update** là phương án ban đầu hợp lý. Nếu phát hành có rủi ro cao và có bộ điều phối traffic cùng metric theo nhóm, chuyển sang **Canary**. Nếu buộc phải chuyển cả môi trường và cần quay lại nhanh với chi phí dự phòng được chấp nhận, xem xét **Blue-Green**. Không đủ thông tin về tương thích dữ liệu hoặc tài nguyên thì chưa thể khẳng định bất kỳ phương án nào đáp ứng SLO.

### Câu hỏi tự kiểm tra

1. Dịch vụ có SLO thời gian khả dụng 99,99% theo 30 ngày. Vì sao không thể lên kế hoạch cho một lần bảo trì ngừng 10 phút mà vẫn giữ SLO, nếu khoảng bảo trì được tính trong thời gian đo?
2. Vì sao `maxUnavailable: 0` không đủ để cam kết không có request lỗi khi Rolling Update?
3. Một Canary cho kết quả 0 request lỗi sau 2 phút nhưng chỉ nhận 10 request. Có nên tăng lên 100% traffic không? Cần bổ sung bằng chứng gì?
4. Bản mới đã xóa cột database mà bản cũ còn đọc. Có thể rollback an toàn chỉ bằng lệnh `kubectl rollout undo` không?

**Gợi ý đối chiếu:** (1) 99,99% trên 30 ngày chỉ tương đương khoảng 4 phút 19 giây downtime; (2) còn ứng dụng, readiness, LB, capacity, kết nối dài và dữ liệu; (3) chưa đủ mẫu, cần cửa sổ quan sát/metric nghiệp vụ/synthetic test phù hợp; (4) không, phải có tương thích schema hoặc kế hoạch khôi phục dữ liệu an toàn.

## Ghi nhớ khi ra quyết định

Viết yêu cầu deployment theo dạng **“SLI/SLO + giới hạn ảnh hưởng từng release + RTO/RPO + năng lực hạ tầng/dữ liệu + điều kiện rollback”**. Sau đó mới đối chiếu:

- **Chấp nhận downtime toàn dịch vụ, ưu tiên đơn giản:** Recreate.
- **Phải liên tục phục vụ, có replica và phiên bản tương thích:** Rolling Update.
- **Cần môi trường song song và khả năng chuyển/hoàn nguyên nhanh:** Blue-Green.
- **Cần giới hạn phạm vi rủi ro và đo chất lượng bản mới trên traffic thật:** Canary.

Mục tiêu là bảo vệ **hành trình người dùng và dữ liệu**, được chứng minh bằng phép đo trong phát hành thực tế, chứ không chỉ đạt trạng thái rollout thành công trên hạ tầng.
