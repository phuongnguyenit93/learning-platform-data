# Đánh giá mức chấp nhận rủi ro, phạm vi ảnh hưởng và khả năng phục hồi

> **Chương:** Tiêu chí lựa chọn  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — lựa chọn và thực hành Recreate, Rolling Update, Blue-Green, Canary trên Kubernetes hoặc cloud theo downtime, tài nguyên và rủi ro.

Một bản phát hành có thể triển khai thành công về mặt kỹ thuật nhưng vẫn không an toàn cho người dùng. Chẳng hạn, tất cả Pod đều ở trạng thái `Running` trong khi API thanh toán trả sai kết quả; hoặc ứng dụng mới hoạt động tốt nhưng cơ sở dữ liệu đã bị thay đổi theo cách khiến phiên bản cũ không thể chạy lại. Vì vậy, chọn chiến lược triển khai phải bắt đầu từ **rủi ro mà hệ thống chấp nhận được, số người dùng có thể bị ảnh hưởng và khả năng khôi phục dịch vụ khi xảy ra sự cố**.

Sau bài học, người học có thể:

- Xác định mức chấp nhận rủi ro từ SLO, yêu cầu kinh doanh, loại thay đổi và khả năng giám sát.
- Ước lượng **blast radius** (phạm vi ảnh hưởng) của Recreate, Rolling Update, Blue-Green và Canary.
- Đặt mục tiêu phát hiện sự cố, khôi phục dịch vụ, giới hạn mất dữ liệu bằng các chỉ số phù hợp.
- Thiết kế điều kiện tiếp tục/dừng triển khai; kiểm tra sức khỏe, chuyển lưu lượng và rollback trong Kubernetes.
- Nhận biết trường hợp rollback ứng dụng không thể hoàn tác một thay đổi dữ liệu.

## 1. Ba câu hỏi phải trả lời trước khi triển khai

### 1.1. Chấp nhận được mức rủi ro nào?

**Risk tolerance** (mức chấp nhận rủi ro) là mức độ gián đoạn và thiệt hại mà tổ chức cho phép trong một lần phát hành. Không thể đánh giá chỉ bằng câu hỏi “có downtime hay không?”. Cần xét đồng thời:

| Khía cạnh | Câu hỏi cần làm rõ | Ví dụ ràng buộc |
|---|---|---|
| Tính sẵn sàng | Có được ngừng phục vụ trong thời gian triển khai không? | API công khai không chấp nhận gián đoạn theo kế hoạch |
| Tính đúng đắn | Có thể chấp nhận kết quả sai, thanh toán trùng hoặc mất đơn hàng không? | Không chấp nhận sai lệch giao dịch dù chỉ với một nhóm nhỏ |
| Quy mô người dùng | Một lỗi được phép ảnh hưởng tối đa đến bao nhiêu yêu cầu/người dùng? | Ban đầu chỉ cho nhóm nội bộ hoặc 1% lưu lượng |
| Thời gian tác động | Phải phát hiện lỗi và phục hồi nhanh đến đâu? | Phát hiện trong 3 phút, phục hồi trong 10 phút tiếp theo |
| Dữ liệu | Có được mất dữ liệu? Thay đổi schema có đảo ngược được không? | RPO = 0 đối với dữ liệu giao dịch đã xác nhận |
| Nguồn lực | Có đủ tài nguyên để chạy hai phiên bản cùng lúc? | Chỉ có 20% năng lực dự phòng |
| Khả năng quan sát | Có đo được lỗi theo phiên bản, tuyến API và nhóm người dùng? | Có dashboard, log và cảnh báo gắn nhãn phiên bản |

Hai thay đổi có thể dùng hai chiến lược khác nhau dù cùng triển khai một dịch vụ: sửa giao diện trang giới thiệu thường có hậu quả thấp hơn thay đổi logic tính tiền. Đánh giá nên kết hợp **xác suất phát sinh lỗi**, **mức nghiêm trọng khi lỗi xảy ra** và **khả năng phát hiện, giới hạn, phục hồi lỗi**, thay vì chỉ gắn một nhãn “rủi ro thấp/cao”.

SLO (Service Level Objective) giúp chuyển yêu cầu chung thành một ngưỡng đo được. Ví dụ, nếu SLO là **99,9% yêu cầu thành công trong tháng**, thì với một triệu yêu cầu thuộc phạm vi đo của SLO, ngân sách lỗi tương ứng là khoảng **1.000 yêu cầu** trong kỳ. Đây là ngân sách cho toàn bộ các nguồn lỗi, không phải hạn mức được tự động cấp riêng cho mỗi lần phát hành. Một canary có tỉ lệ lỗi cao vẫn có thể tiêu thụ nhanh ngân sách lỗi dù chỉ nhận một phần lưu lượng.

Lỗi nghiệp vụ nghiêm trọng (ví dụ ghi sai số tiền) phải có điều kiện dừng riêng; không được coi là “an toàn” chỉ vì HTTP 5xx hoặc latency chưa vượt SLO.

### 1.2. Nếu có lỗi, phạm vi ảnh hưởng rộng đến đâu?

**Blast radius** là tập người dùng, yêu cầu, Pod, vùng triển khai hoặc tài nguyên có thể bị tác động bởi lỗi của bản mới. Ước lượng theo nhiều chiều:

- **Lưu lượng:** bao nhiêu phần trăm request đi vào phiên bản mới, trong bao lâu.
- **Đơn vị hạ tầng:** bao nhiêu Pod/node/zone hoặc region bị thay đồng thời.
- **Chức năng:** chỉ một endpoint hay toàn bộ luồng đăng ký, đặt hàng, thanh toán.
- **Dữ liệu dùng chung:** thay đổi bảng, queue, cache hoặc API contract có thể làm hỏng cả phiên bản cũ.
- **Phụ thuộc lan truyền:** phiên bản mới gây quá tải database, khóa tài nguyên hoặc phát thông điệp không tương thích; dù canary chỉ có 1% lưu lượng, ảnh hưởng thực tế có thể rộng hơn 1%.

Ước lượng sơ bộ số yêu cầu được phơi nhiễm ở một bước canary:

```text
Số request đi vào bản mới ≈ tổng request/phút × tỉ lệ traffic × số phút quan sát
```

Ví dụ dịch vụ có 20.000 request/phút, canary nhận 2% trong 15 phút thì bản mới xử lý xấp xỉ **6.000 request**. Đây là số lượt yêu cầu, **không phải** 6.000 người dùng riêng biệt; phân phối thực tế còn phụ thuộc cân bằng tải, phiên kết nối, nhóm người dùng và kiểu định tuyến. Với lỗi liên quan dữ liệu dùng chung, công thức này không còn là giới hạn trên đáng tin cậy của phạm vi ảnh hưởng.

### 1.3. Khi lỗi xảy ra, khôi phục được bằng cách nào?

Khả năng phục hồi cần mô tả **đường quay về trạng thái dịch vụ tốt** và thời gian thực hiện, thay vì chỉ xác nhận có lệnh rollback.

| Chỉ số/khái niệm | Ý nghĩa trong phát hành | Cách kiểm chứng |
|---|---|---|
| Thời gian phát hiện | Từ khi lỗi xuất hiện đến khi tín hiệu được nhận biết | Thử tạo lỗi có kiểm soát ở staging và đo thời gian cảnh báo |
| **RTO** (Recovery Time Objective) | Mục tiêu thời gian tối đa để khôi phục dịch vụ/hoạt động sau sự cố | Diễn tập toàn bộ quá trình phát hiện, ra quyết định, rollback và xác nhận |
| **RPO** (Recovery Point Objective) | Mức mất dữ liệu tối đa cho phép, đo theo khoảng thời gian | Xác định khả năng sao lưu, phục hồi, replication và xử lý giao dịch |
| Rollback ứng dụng | Đưa lưu lượng/chạy lại phiên bản mã trước | Kiểm tra artifact, cấu hình, khả năng khởi chạy và tương thích dữ liệu |
| Phục hồi dữ liệu | Sửa, bù trừ hoặc phục hồi dữ liệu bị thay đổi | Kiểm tra migration, backup, restore và quy trình đối soát |
| Roll-forward | Sửa lỗi bằng bản phát hành mới khi quay lui không an toàn | Chuẩn bị hotfix và tiêu chí dùng thay vì rollback |

Một mục tiêu “phục hồi trong 15 phút” cần phân rã thành thời gian phát hiện, quyết định, chuyển lưu lượng/khởi động lại và xác nhận kết quả. Nếu chỉ chạy `kubectl rollout undo` nhanh nhưng mất 20 phút để phiên bản cũ sẵn sàng, mục tiêu vẫn thất bại. RPO = 0 là yêu cầu thiết kế và kiểm chứng về mất dữ liệu; **không** tự động đạt được chỉ nhờ rollback Deployment.

## 2. Phân tích rủi ro của bốn chiến lược

| Chiến lược | Cách đưa bản mới vào phục vụ | Blast radius điển hình khi bản mới lỗi | Downtime và tài nguyên | Phục hồi và điểm phải cảnh giác |
|---|---|---|---|---|
| **Recreate** | Dừng bản cũ rồi tạo bản mới | Gần như toàn bộ dịch vụ trong khoảng chuyển đổi | Thường có downtime; không cần chạy đồng thời hai phiên bản đầy đủ | Triển khai lại bản cũ, nhưng cần thời gian khởi động và có thể vướng schema mới |
| **Rolling Update** | Thay dần Pod của Deployment | Ban đầu một phần Pod; tăng dần trong quá trình rollout | Có thể tránh downtime khi đủ replica, capacity và readiness chuẩn; cần năng lực dự phòng theo `maxSurge` | `rollout undo` tạo quá trình rollout đảo chiều, không phải chuyển mạch tức thì; bản cũ và mới phải tương thích |
| **Blue-Green** | Chạy hai môi trường/bộ phiên bản, chuyển tuyến active sang bản mới | Nếu chuyển 100% traffic một lần, lỗi bản mới tác động gần toàn bộ dịch vụ | Có thể chuyển không gián đoạn; thường tốn gần gấp đôi capacity ứng dụng khi giữ hai bộ đầy đủ | Chuyển tuyến về bản cũ có thể nhanh nếu bản cũ còn khỏe; kết nối đang mở, cache và dữ liệu có thể làm chậm hoặc cản rollback |
| **Canary** | Đưa một phần traffic đến bản mới, tăng dần sau mỗi cổng kiểm tra | Giới hạn theo nhóm lưu lượng được chọn **nếu** không có tác động lên thành phần dùng chung | Có thể tránh downtime; dùng thêm capacity và hạ tầng định tuyến/quan sát | Giảm traffic về 0 hoặc đưa về bản ổn định; cần metric có ý nghĩa và đủ mẫu |

Các nhận định trong bảng là **đặc tính có điều kiện**, không phải bảo đảm tuyệt đối:

- **Rolling Update** dùng `maxUnavailable` và `maxSurge` để giới hạn Pod được phép mất hoặc tạo thêm; readiness đúng và tài nguyên đủ mới giúp duy trì khả năng phục vụ. Service có thể phân phối request đến Pod của cả hai phiên bản.
- **Blue-Green** hữu ích khi cần kiểm thử môi trường mới hoàn chỉnh và giữ bản cũ làm đường lùi. Nhưng chuyển toàn bộ lưu lượng sang green vẫn là một thay đổi có phạm vi ảnh hưởng lớn.
- **Canary** giảm phạm vi phơi nhiễm ban đầu, nhưng không tự động ngăn lỗi ở database, queue hoặc cache chung. Kubernetes Service thông thường cũng không bảo đảm định tuyến chính xác “5% request”; muốn kiểm soát trọng số HTTP thường cần ingress, gateway, service mesh hoặc rollout controller có hỗ trợ.
- **Recreate** có thể phù hợp khi không thể chạy đồng thời hai phiên bản (ví dụ một thành phần độc quyền không hỗ trợ song song), miễn là khoảng dừng dịch vụ được phép và kế hoạch phục hồi đã được thử.

## 3. Phương pháp chấm mức chấp nhận rủi ro

Có thể dùng thang ba mức để thống nhất quyết định giữa nhóm sản phẩm, vận hành và kỹ thuật. Đây là khung trao đổi, không phải một công thức bảo đảm an toàn.

| Tiêu chí | Mức thấp | Mức trung bình | Mức cao |
|---|---|---|---|
| Hậu quả lỗi | Vấn đề hiển thị, dễ sửa | Gián đoạn một chức năng, ảnh hưởng một nhóm người dùng | Mất/sai dữ liệu, tiền bạc, bảo mật hoặc toàn bộ giao dịch |
| Phạm vi ảnh hưởng khi bắt đầu | Nội bộ, một nhóm rất nhỏ | Một tập Pod hay phân đoạn traffic | Toàn bộ dịch vụ, region hoặc dữ liệu chung |
| Khả năng phát hiện | Có metric theo phiên bản và cảnh báo kịp thời | Có log, metric nhưng chậm/chưa phân đoạn | Thiếu tín hiệu hoặc lỗi chỉ lộ ra sau nhiều giờ |
| Khả năng hoàn tác | Rollback đã được diễn tập, dữ liệu tương thích | Có đường lùi nhưng tốn thời gian/phụ thuộc thao tác tay | Migration phá vỡ tương thích, tác động ngoài hệ thống không đảo ngược |
| Năng lực dự phòng | Có thể chạy đủ phiên bản song song | Chỉ đủ một lượng surge nhất định | Không còn dư năng lực khi triển khai |

**Quy trình ra quyết định:**

1. **Phân loại thay đổi.** Liệt kê API contract, schema, queue event, feature flag, cấu hình, secret và các dịch vụ phụ thuộc bị tác động.
2. **Định nghĩa tác hại không chấp nhận được.** Ví dụ: mất đơn hàng, trùng giao dịch, ngưng đăng nhập quá 2 phút; ghi rõ chỉ số phát hiện từng loại.
3. **Đặt giới hạn phơi nhiễm.** Quy định tỉ lệ traffic/nhóm người dùng/zone ở bước đầu, thời gian theo dõi và điều kiện tăng mức.
4. **Chọn cách rollback thực tế.** Xác nhận bản cũ vẫn chạy được với dữ liệu mới, artifact và cấu hình cũ còn sẵn, đường định tuyến có thể khôi phục.
5. **Đối chiếu capacity và công cụ.** Có đủ replica, quota, ngân sách hạ tầng, khả năng routing theo trọng số, telemetry, người trực xử lý hay không.
6. **Quyết định go/no-go.** Nếu chưa có tín hiệu để phát hiện lỗi nghiêm trọng hoặc chưa có cách phục hồi đáp ứng RTO/RPO, hoãn phát hành để bổ sung kiểm soát.

Một chiến lược tinh vi hơn không tự động an toàn hơn. Một canary thiếu cảnh báo theo phiên bản có thể âm thầm lan lỗi, trong khi Rolling Update với readiness, rollback rehearsal và metric tốt có thể phù hợp cho một dịch vụ ít rủi ro.

## 4. Cổng kiểm tra: khi nào tiếp tục và khi nào rollback?

Thiết lập **release gate** trước khi triển khai, tránh đưa ra quyết định dựa vào cảm giác khi đang có sự cố.

| Giai đoạn | Điều kiện tiếp tục | Tín hiệu dừng/khôi phục |
|---|---|---|
| Trước phát hành | CI và kiểm thử contract qua; baseline bình thường; rollback artifact có sẵn; dữ liệu tương thích | Đang có sự cố production, thiếu capacity hoặc migration chưa diễn tập |
| Bước đầu | Readiness thành công, đủ healthy endpoints, không có CrashLoopBackOff | Pod không ready, image lỗi, quá hạn tiến độ rollout |
| Quan sát traffic | Tỉ lệ lỗi, latency p95/p99, saturation và metric nghiệp vụ không suy giảm vượt ngưỡng đã thống nhất | 5xx tăng, timeout, backlog queue bất thường, tỷ lệ checkout thất bại hoặc bất biến dữ liệu bị vi phạm |
| Tăng traffic | Đủ mẫu và thời gian bao phủ luồng quan trọng; cảnh báo ổn định; ngân sách lỗi còn phù hợp | Dữ liệu chưa đủ kết luận, có cảnh báo chưa giải thích, thiếu người trực giám sát |
| Hoàn tất | 100% traffic qua bản mới, bản cũ chỉ gỡ khi hết thời gian giữ lại và an toàn dữ liệu | Sau khi tăng toàn bộ traffic có suy giảm; cần chuyển về bản cũ hoặc roll-forward |

Các ngưỡng như “5xx tăng 0,5 điểm phần trăm” chỉ có ý nghĩa nếu phù hợp lưu lượng, baseline, SLO và mức độ nghiêm trọng. Với ít request, một tỷ lệ phần trăm có thể dao động mạnh; cần thêm số lượng mẫu, khoảng quan sát và tín hiệu nghiệp vụ. Với lỗi nghiêm trọng như nhân đôi thanh toán, chỉ cần một sự kiện có bằng chứng có thể đủ để dừng ngay, không chờ ngưỡng thống kê.

Các phép đo hữu ích thường gồm:

- **Golden signals:** latency, traffic, errors, saturation.
- **Health của workload:** số Pod ready/available, restart, CPU/memory, lỗi scheduling, endpoint được Service chọn.
- **Metric theo version:** `version=v1/v2` trên request, trace, log để không che khuất lỗi canary trong số liệu tổng.
- **Tín hiệu nghiệp vụ:** tỷ lệ thanh toán thành công, số đơn trùng, chênh lệch số dư, tỷ lệ hoàn tất checkout.
- **Hệ thống phụ thuộc:** DB connections, lock, replication lag, queue lag, tỉ lệ lỗi upstream.

Lưu ý: **liveness** báo container cần khởi động lại, **readiness** quyết định container có sẵn sàng nhận traffic hay chưa, **startup probe** hỗ trợ giai đoạn khởi động chậm. Readiness chỉ là một điều kiện tối thiểu; HTTP 200 ở `/ready` không chứng minh toàn bộ chức năng nghiệp vụ đúng.

## 5. Bảo đảm khả năng phục hồi khi dữ liệu thay đổi

Phần khó nhất của rollback thường nằm ngoài Deployment. Một bản ứng dụng cũ không thể đọc lại dữ liệu do bản mới ghi có thể khiến “chuyển traffic về blue” hoặc “rollout undo” làm sự cố nặng hơn.

Dùng **expand–migrate–contract** cho thay đổi schema cần hỗ trợ chạy nhiều phiên bản:

1. **Expand:** thêm bảng/cột/index theo cách tương thích ngược. Ví dụ thêm cột mới cho phép NULL và giữ trường cũ, thay vì xóa hoặc đổi nghĩa trường cũ ngay.
2. **Migrate:** triển khai code hiểu cả định dạng cũ/mới; backfill dữ liệu theo lô có kiểm soát, kiểm tra độ đầy đủ, cân nhắc dual-read/dual-write chỉ khi thực sự cần và có cơ chế đối soát.
3. **Contract:** chỉ gỡ cột/luồng cũ sau khi tất cả phiên bản cần tương thích đã được loại bỏ và hết thời gian rollback; kiểm tra client và consumer bất đồng bộ còn tồn tại.

Ví dụ: phiên bản v2 ghi dữ liệu vào cột `total_amount_v2`. Nếu v1 chỉ đọc `total_amount` mà v2 ngừng cập nhật cột cũ quá sớm, rollback về v1 có thể hiển thị số tiền lỗi thời. Đường lùi an toàn yêu cầu **giai đoạn chuyển đổi hai chiều** hoặc một cách khôi phục/đối soát dữ liệu đã được kiểm chứng.

Đối với queue/event/API, giữ khả năng xử lý message của cả hai phiên bản trong giai đoạn chạy song song; thêm field tùy chọn thường an toàn hơn đổi tên/xóa field bắt buộc. Với migration phá hủy dữ liệu, phải lập kế hoạch riêng cho backup, khôi phục, bù trừ và thời gian downtime; không được mặc định rollback ứng dụng sẽ hoàn tác schema hoặc transaction đã phát sinh.

**Một release được coi là có đường phục hồi** khi cả mã, cấu hình, định tuyến, kết nối và trạng thái dữ liệu sau chuyển đổi đều đã được kiểm thử.

## 6. Thực hành trên Kubernetes: quan sát và kiểm soát phạm vi ảnh hưởng

Các cấu hình dưới đây là mẫu huấn luyện, giả định namespace `prod` và ứng dụng có endpoint kiểm tra sức khỏe tương ứng. Thực hành trước trên môi trường staging; các địa chỉ và tên tài nguyên cần thay cho đúng hệ thống.

### 6.1. Rolling Update: khống chế số Pod bị ảnh hưởng đồng thời

Một Deployment mẫu có 8 replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: prod
spec:
  replicas: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v2  # Thay bằng image thực tế
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
```

Với `maxSurge: 2`, Kubernetes có thể tạo thêm tối đa hai Pod vượt số replica mong muốn trong quá trình rollout. Với `maxUnavailable: 0`, controller cố duy trì số replica **available** bằng mức mong muốn; để đáp ứng cần còn tài nguyên và các Pod mới trở nên ready. Các thiết lập này **không** loại trừ mọi sự cố ứng dụng, node hoặc phụ thuộc, và không giới hạn tuyệt đối số người dùng bị ảnh hưởng nếu Pod mới trả kết quả sai.

Kiểm tra rollout, Pod và lịch sử:

```bash
kubectl -n prod rollout status deployment/api --timeout=5m
kubectl -n prod get deployment api
kubectl -n prod get pods -l app=api -o wide
kubectl -n prod rollout history deployment/api
```

Nếu có lỗi và bản cũ vẫn tương thích, yêu cầu rollback:

```bash
kubectl -n prod rollout undo deployment/api
kubectl -n prod rollout status deployment/api --timeout=5m
```

Sau lệnh, vẫn cần theo dõi metric và xác nhận Pod cũ sẵn sàng; `rollout undo` khởi tạo rollout về Pod template cũ, không đưa toàn bộ kết nối về bản cũ ngay lập tức.

### 6.2. Blue-Green: chuyển hướng nhanh, kiểm tra rủi ro toàn bộ traffic

Giả sử hai Deployment `api-blue` và `api-green` đều sẵn sàng, mỗi nhóm có nhãn `app: api` và `track: blue/green`. Service đang chọn blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: prod
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Sau khi thử green qua địa chỉ nội bộ/route kiểm thử, đổi selector Service thành `track: green` và áp dụng manifest mới. Đo thời gian endpoints cập nhật, kết nối cũ được xử lý, dashboard lỗi/latency và luồng nghiệp vụ. Nếu cần rollback và blue còn an toàn, chuyển selector trở về `blue`. Nếu muốn chuyển 5% rồi mới chuyển 100%, cần công cụ định tuyến theo trọng số; **thay selector Service là chuyển tập endpoint**, không phải weighted canary.

Trong cloud có thể thực hiện tương tự bằng cách chuyển target group, backend pool hoặc route của load balancer. Thời gian chuyển đổi thực tế phụ thuộc health check, cơ chế cập nhật tuyến và connection draining; cần đo thay vì giả định bằng không.

### 6.3. Canary: giới hạn phơi nhiễm bằng trọng số lưu lượng

Giả sử có hai Service `api-stable` và `api-canary`, mỗi Service trỏ đến Deployment phiên bản tương ứng. Ví dụ Istio VirtualService dưới đây chuyển 5% HTTP traffic sang canary:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: api-rollout
  namespace: prod
spec:
  hosts:
    - api.example.com
  gateways:
    - public-gateway
  http:
    - route:
        - destination:
            host: api-stable.prod.svc.cluster.local
          weight: 95
        - destination:
            host: api-canary.prod.svc.cluster.local
          weight: 5
```

Cấu hình giả định cluster đã cài Istio và có Gateway, Service, Deployment phù hợp; chỉ đưa YAML vào cluster chưa đủ để tạo các thành phần đó. Trọng số là **mục tiêu phân phối traffic trên các request được route**, không đồng nghĩa đúng 5% người dùng hay bảo đảm 5% request trong một cửa sổ ngắn.

Quy trình mẫu: 1% → 5% → 20% → 50% → 100%. Mỗi bước phải có khoảng quan sát và số mẫu đủ để kiểm tra; điều kiện tăng tỉ lệ dựa trên metric đã định nghĩa. Nếu phát hiện vấn đề, thay trọng số về `stable: 100`, `canary: 0`; xác nhận traffic và lỗi trở về baseline, rồi điều tra dữ liệu đã được canary xử lý. Hệ thống có thể dùng Argo Rollouts hoặc giải pháp tương đương để tự động hóa phân giai đoạn và phân tích metric, nhưng vẫn phải chuẩn bị chính sách rollback rõ ràng.

## 7. Tình huống lựa chọn có giải thích

Một nhóm chuẩn bị phát hành phiên bản mới cho API checkout: 20.000 request/phút, yêu cầu duy trì phục vụ liên tục, lỗi tính tiền không được chấp nhận, có khả năng định tuyến theo trọng số và metric phân theo phiên bản. Bản mới bổ sung cột dữ liệu, nhưng bản cũ vẫn đọc được schema mở rộng. Hệ thống có 25% capacity dự phòng.

**Đánh giá:**

- **Recreate:** không phù hợp vì chủ động làm gián đoạn toàn bộ checkout.
- **Rolling Update:** có thể duy trì availability với readiness và capacity đủ, nhưng request bắt đầu vào bản mới theo tiến độ thay Pod, khó kiểm soát chính xác 1–2% lưu lượng.
- **Blue-Green:** có đường chuyển về blue nhanh nếu giữ blue sống, song chuyển 100% sang green có thể làm lỗi tính tiền lan rộng trước khi cảnh báo kịp nhận biết; chạy song song đầy đủ còn có thể vượt 25% dự phòng.
- **Canary:** phù hợp hơn để giới hạn tiếp xúc ban đầu và xác minh các bất biến nghiệp vụ, **với điều kiện** metric phát hiện được lỗi tính tiền ngay và không có ảnh hưởng lan qua dữ liệu chung.

Một kế hoạch hợp lý là kiểm tra nội bộ trước, sau đó canary 1% và tăng theo các cổng kiểm tra. Thời gian chờ mỗi bước phải dựa vào khối lượng mẫu và các luồng thực tế; không tự động tăng chỉ vì đã hết một khoảng thời gian cố định. Khi có lỗi tính tiền hoặc sai lệch đối soát, dừng ngay, đưa traffic về stable, đánh giá các giao dịch đã xử lý và chọn biện pháp khôi phục dữ liệu phù hợp. Chỉ gỡ phiên bản stable sau khi đã hết cửa sổ rollback và xác nhận dữ liệu tương thích.

**Biến thể:** Nếu phát hành chỉ chỉnh giao diện nội bộ, chấp nhận bảo trì 5 phút và thiếu capacity, Recreate trong cửa sổ bảo trì có thể hợp lý hơn. Nếu thay đổi liên quan DB migration không tương thích ngược, cần thiết kế lại thứ tự migration hoặc lập kế hoạch downtime và phục hồi dữ liệu; chọn Canary hay Blue-Green không tự khắc giải quyết bất tương thích.

## 8. Bài thực hành: tự đo blast radius và thời gian phục hồi

Trong môi trường staging có traffic giả lập, chuẩn bị `v1` hoạt động bình thường và `v2` có lỗi có kiểm soát trên một endpoint thử nghiệm. Không dùng lỗi gây mất dữ liệu thật.

1. **Đặt giả thiết:** ghi SLO, mức downtime cho phép, ngưỡng lỗi, thời gian phát hiện/RTO dự kiến và tiêu chí rollback. Xác định trường dữ liệu nào v1/v2 cùng đọc/ghi.
2. **Chạy Rolling Update:** cấu hình `maxSurge`, `maxUnavailable` và readiness, đo số Pod available, số request lỗi, tốc độ rollout; dùng `rollout undo` rồi đo thời điểm phục hồi thật.
3. **Chạy Blue-Green:** kiểm tra green bằng route thử, chuyển Service/route sang green, quan sát độ trễ chuyển tuyến và thời điểm xuất hiện lỗi; chuyển lại blue và đo thời gian ổn định.
4. **Chạy Canary:** chuyển 1% rồi 5% traffic qua v2, quan sát 5xx, p95 latency và metric nghiệp vụ theo version; tạo điều kiện dừng để đưa traffic về 0%.
5. **Kiểm tra dữ liệu:** xác minh v1 chạy được sau khi v2 ghi dữ liệu; diễn tập tình huống bản cũ không đọc được một thay đổi schema và nêu biện pháp sửa trước khi production.
6. **Báo cáo:** so sánh số request bị ảnh hưởng, downtime thực đo, tài nguyên phát sinh, thời gian từ lỗi đến cảnh báo, thời gian khôi phục và các điều kiện không đạt.

Bảng ghi nhận có thể dùng trong buổi lab:

| Chiến lược | Request/nhóm bị ảnh hưởng | Downtime đo được | Tài nguyên đỉnh | Thời gian phát hiện | Thời gian khôi phục | Phát hiện về dữ liệu |
|---|---|---|---|---|---|---|
| Recreate | Điền sau kiểm thử | … | … | … | … | … |
| Rolling Update | … | … | … | … | … | … |
| Blue-Green | … | … | … | … | … | … |
| Canary | … | … | … | … | … | … |

**Tiêu chí hoàn thành:** người học giải thích được vì sao tỉ lệ traffic vào bản mới không luôn bằng blast radius của lỗi; lựa chọn chiến lược bằng ràng buộc đo được; chứng minh được bản cũ còn hoạt động với dữ liệu sau phát hành; và xuất trình bằng chứng từ metric/log rằng rollback thực sự đạt hoặc không đạt RTO.

## 9. Checklist ra quyết định trước production

- [ ] Đã xác định chức năng quan trọng và mức thiệt hại không thể chấp nhận.
- [ ] Có SLO/baseline và metric lỗi nghiệp vụ theo phiên bản, nhóm người dùng hoặc tuyến API.
- [ ] Đã xác định phạm vi phơi nhiễm ban đầu và cách tăng/giảm traffic.
- [ ] Đã kiểm tra readiness, availability, tài nguyên dư và khả năng chạy song song các phiên bản.
- [ ] Đã kiểm tra tương thích API, schema, queue/event và cấu hình giữa bản cũ/mới.
- [ ] Có đường rollback **đã diễn tập**, có người chịu trách nhiệm quyết định và xác nhận sau rollback.
- [ ] Đã đặt ngưỡng dừng, cửa sổ quan sát, yêu cầu số mẫu và cách xử lý khi không đủ dữ liệu.
- [ ] Đã đo thời gian phát hiện và khôi phục so với RTO; kiểm tra phương án dữ liệu so với RPO.
- [ ] Có phương án xử lý lỗi lan qua database/cache/queue, thay vì chỉ dựa vào phần trăm canary.
- [ ] Chỉ chuyển 100% traffic hoặc gỡ bản cũ khi các cổng kiểm tra được đáp ứng.

**Nguyên tắc áp dụng:** chọn chiến lược dựa trên **mức tác hại tối đa có thể chấp nhận, cách kiểm soát phạm vi ảnh hưởng và khả năng phục hồi đã được kiểm chứng**. Downtime và chi phí tài nguyên là ràng buộc quan trọng, nhưng không thay thế được kiểm tra đúng đắn nghiệp vụ và tương thích dữ liệu.

