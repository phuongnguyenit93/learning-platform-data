# Chờ ứng dụng sẵn sàng trước khi cho nhận lưu lượng

Một tiến trình có thể đã khởi động nhưng chưa thể xử lý yêu cầu an toàn. Ứng dụng vừa tạo container có thể còn tải cấu hình, mở kết nối database, nạp cache, dựng chỉ mục hoặc khởi tạo bộ xử lý nền. Nếu load balancer gửi request ngay khi tiến trình vừa tồn tại, người dùng có thể gặp lỗi khởi động, timeout hoặc kết quả không nhất quán.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, readiness gate là điểm kiểm soát quan trọng giữa triển khai và phục vụ. Pipeline cần xác nhận ứng dụng đã sẵn sàng, sau đó nền tảng mới đưa instance vào nhóm nhận traffic. Quy tắc này áp dụng cho lần tạo mới, rolling update, canary, blue-green và cả khi khôi phục sau sự cố.

## 1. Phân biệt “đang chạy” và “sẵn sàng phục vụ”

Một workload có thể đi qua nhiều trạng thái trong vòng đời:

1. **Created:** tài nguyên đã được tạo và bộ điều phối đã ghi nhận workload.
2. **Starting:** tiến trình đang khởi động, đọc cấu hình và khởi tạo thành phần.
3. **Ready:** ứng dụng có thể xử lý loại request mà nó được thiết kế để phục vụ.
4. **Serving:** instance đã được đưa vào endpoint pool hoặc routing table và có thể nhận traffic.
5. **Draining:** instance ngừng nhận request mới, nhưng đang hoàn tất request hoặc connection hiện có.
6. **Stopped/Unhealthy:** instance đã dừng hoặc không còn đủ điều kiện phục vụ.

Running thường chỉ cho biết container hoặc process đang tồn tại. Ready là tín hiệu về khả năng phục vụ. Serving còn phụ thuộc vào việc bộ định tuyến đã nhận cập nhật endpoint và thực sự chuyển traffic đến instance.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Starting
    Starting --> Ready: Khởi tạo và kiểm tra đạt
    Starting --> Unhealthy: Khởi tạo thất bại
    Ready --> Serving: Endpoint được publish
    Serving --> Draining: Ngừng nhận request mới
    Draining --> Stopped: Request/connection hoàn tất
    Serving --> Unhealthy: Không còn đủ điều kiện phục vụ
    Unhealthy --> Starting: Restart hoặc phục hồi
    Stopped --> [*]
~~~

Ví dụ, một API có thể mở cổng HTTP ngay sau khi process start nhưng vẫn chưa có connection pool đến database. Nếu readiness endpoint trả thành công chỉ vì server HTTP đang lắng nghe, nền tảng sẽ đánh dấu instance sẵn sàng quá sớm. Readiness cần phản ánh điều kiện thực tế để xử lý request.

## 2. Readiness gate là gì?

**Readiness gate** là điều kiện phải đạt trước khi một instance hoặc release được phép nhận lưu lượng phục vụ. Gate có thể được triển khai bằng readiness probe, health check của load balancer, bước xác minh trong pipeline hoặc tổ hợp các cơ chế đó.

Một readiness gate tốt trả lời câu hỏi: “Nếu gửi một request thuộc phạm vi phục vụ của instance này ngay bây giờ, ứng dụng có thể xử lý nó theo hợp đồng đã công bố không?”

Điều kiện thường gồm:

- Cấu hình bắt buộc đã được đọc và validate.
- Runtime đã khởi tạo xong.
- Cổng và protocol phục vụ đã sẵn sàng.
- Dependency thiết yếu cho loại request đó có thể được sử dụng.
- Schema hoặc phiên bản dữ liệu tương thích.
- Cache hoặc dữ liệu khởi tạo cần thiết đã ở trạng thái dùng được.
- Instance đã đăng ký và có thể được định tuyến.
- Không có trạng thái bảo trì hoặc khóa khởi tạo ngăn phục vụ.

Không phải mọi ứng dụng đều cần mọi điều kiện trên. Một API đọc dữ liệu có thể sẵn sàng dù một worker nền chưa chạy; một worker tiêu thụ message có thể cần xác minh queue và quyền nhận message nhưng không cần mở HTTP endpoint công khai. Gate phải gắn với chức năng mà instance được phép thực hiện.

### Readiness là tín hiệu động

Readiness không chỉ được kiểm tra một lần lúc khởi động. Một instance đang phục vụ có thể tạm thời mất khả năng nhận traffic mới, ví dụ khi đang nạp lại cấu hình, quá tải nghiêm trọng hoặc mất một dependency thiết yếu. Khi readiness chuyển sang false, bộ điều phối có thể ngừng gửi request mới đến instance đó.

Cần thiết kế điều kiện chuyển trạng thái cẩn thận. Nếu readiness nhạy quá mức với một dependency chập chờn, nhiều replica có thể đồng loạt bị loại khỏi pool, làm giảm capacity và khiến sự cố lan rộng. Dùng timeout, ngưỡng lỗi, cửa sổ quan sát và cơ chế phục hồi phù hợp với đặc tính dịch vụ.

## 3. Phân biệt startup, readiness và liveness probe

Ba loại probe phổ biến có mục đích khác nhau:

| Probe | Câu hỏi cần trả lời | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Bộ điều phối tiếp tục chờ hoặc restart theo chính sách |
| Readiness | Instance có thể nhận request mới không? | Loại instance khỏi endpoint pool |
| Liveness | Process còn hoạt động và có khả năng tiến triển không? | Restart container/process theo chính sách |

### Startup probe

Startup probe bảo vệ ứng dụng khởi động chậm. Trong thời gian startup probe chưa đạt, nền tảng có thể trì hoãn việc đánh giá readiness và liveness theo cấu hình của nền tảng. Điều này tránh việc một ứng dụng cần thời gian khởi tạo hợp lệ bị restart quá sớm.

Ví dụ: ứng dụng Java cần 45 giây để nạp thư viện, dựng cache nội bộ và khởi tạo framework. Startup probe cho phép cửa sổ khởi động đủ dài, thay vì dùng liveness với ngưỡng ngắn khiến process bị restart liên tục.

### Readiness probe

Readiness probe xác định instance có được đưa vào nhận request mới hay không. Khi probe thất bại, một nền tảng như Kubernetes thường giữ container tiếp tục chạy nhưng đánh dấu Pod chưa Ready và loại endpoint đó khỏi các Service endpoint tương ứng.

Readiness probe có thể kiểm tra một endpoint nội bộ như /health/ready. Endpoint cần trả kết quả nhanh, ổn định và không tạo tác dụng phụ. Nó không nên thực hiện truy vấn nặng hoặc kiểm tra toàn bộ dependency theo cách gây thêm tải khi hệ thống đang gặp sự cố.

### Liveness probe

Liveness probe phát hiện process bị treo hoặc không thể tiếp tục hoạt động. Khi thất bại đủ số lần theo cấu hình, bộ điều phối có thể restart container.

Không nên dùng liveness để kiểm tra mọi dependency bên ngoài. Nếu database tạm ngừng hoạt động và liveness của mọi API đều thất bại, nền tảng có thể restart hàng loạt instance dù restart không khắc phục được database. Điều này tạo thêm tải khởi động và làm hệ thống khó phục hồi hơn.

## 4. Thiết kế endpoint health check có ý nghĩa

Nhiều ứng dụng cung cấp ba endpoint hoặc ba mức kiểm tra:

- /health/startup: khởi tạo nền tảng ứng dụng đã hoàn tất.
- /health/ready: instance có thể xử lý request mới.
- /health/live: process còn hoạt động và không bị kẹt.

Tên endpoint chỉ là quy ước. Điều quan trọng là hợp đồng và ngữ nghĩa phải được tài liệu hóa.

### Readiness nên kiểm tra gì?

Một readiness endpoint có thể kiểm tra trạng thái nội bộ đã được cập nhật bởi quá trình khởi tạo:

- Cấu hình hợp lệ đã được nạp.
- Router và handler đã đăng ký.
- Connection pool có ít nhất một kết nối dùng được nếu mọi request cần database.
- Consumer hoặc client cần thiết đã khởi tạo nếu chức năng yêu cầu.
- Ứng dụng không ở trạng thái maintenance hoặc draining.

Nếu có nhiều loại request với dependency khác nhau, một cờ readiness toàn cục có thể quá thô. Có thể tách trạng thái theo capability hoặc endpoint, ví dụ API đọc vẫn hoạt động trong khi chức năng ghi tạm thời bị khóa. Tuy nhiên, bộ định tuyến và client phải hiểu rõ hợp đồng đó.

### Kiểm tra dependency một cách có chọn lọc

Cần phân biệt:

- **Dependency bắt buộc để phục vụ mọi request:** có thể là điều kiện readiness.
- **Dependency chỉ phục vụ một chức năng phụ:** không nên làm toàn bộ instance mất readiness nếu chức năng chính vẫn hoạt động.
- **Dependency có thể retry hoặc degrade:** ứng dụng có thể tiếp tục phục vụ một phần với fallback được thiết kế.
- **Dependency ngoài quyền kiểm soát:** readiness cần tránh tạo vòng lặp restart hoặc loại bỏ toàn bộ capacity khi bên ngoài gặp lỗi.

Ví dụ, một API đơn hàng cần database chính để đọc/ghi đơn hàng, nhưng gửi email là tác vụ bất đồng bộ qua queue. Nếu email provider lỗi, API vẫn có thể nhận đơn và ghi sự kiện vào outbox. Readiness của API không nhất thiết phải thất bại chỉ vì email provider không truy cập được.

### Kiểm tra nhanh, an toàn và có timeout

Health endpoint được gọi định kỳ bởi nhiều thành phần. Nó cần:

- Trả kết quả trong thời gian ngắn và có timeout.
- Không thực hiện truy vấn full table scan hoặc thao tác ghi dữ liệu.
- Không tạo đơn hàng, thanh toán hoặc message mới.
- Không trả thông tin nhạy cảm như connection string, token hay stack trace.
- Có log/metric phù hợp nhưng tránh tạo log quá nhiều do tần suất probe cao.
- Có hành vi xác định khi một phép kiểm tra không hoàn tất.

Một HTTP 200 không tự động chứng minh dịch vụ khỏe. Nội dung và trạng thái phải phản ánh đúng điều kiện được kiểm tra.

## 5. Từ readiness đến routing: instance được đưa vào nhận traffic như thế nào?

Readiness probe chỉ tạo ra tín hiệu. Một hoặc nhiều thành phần điều phối phải chuyển tín hiệu đó thành quyết định routing.

Luồng điển hình:

~~~mermaid
flowchart TD
    A[Container/process khởi động] --> B[Startup check]
    B -->|Đạt| C[Readiness check]
    B -->|Chưa đạt| B
    C -->|Đạt| D[Đánh dấu endpoint Ready]
    C -->|Chưa đạt| E[Không publish endpoint]
    D --> F[Service discovery / Endpoint controller]
    F --> G[Load balancer / Gateway]
    G --> H[Instance nhận request mới]
    H --> I[Theo dõi readiness liên tục]
    I -->|Mất readiness| E
~~~

Các bước có thể diễn ra không đồng thời:

1. Ứng dụng trả readiness thành công.
2. Orchestrator cập nhật trạng thái Pod hoặc instance.
3. Service discovery hoặc endpoint controller cập nhật danh sách backend.
4. Ingress, load balancer hoặc service mesh nhận thay đổi.
5. Các proxy cập nhật routing table và connection pool.
6. Request mới bắt đầu đến instance.

Do có độ trễ truyền trạng thái, thời điểm probe thành công không nhất thiết là thời điểm request đầu tiên đến instance. Nền tảng cần quản lý propagation và ứng dụng phải chịu được khoảng chuyển tiếp.

### Phân biệt health check ở các lớp

- **Application readiness:** ứng dụng có thể xử lý request theo hợp đồng.
- **Pod/container readiness:** bộ điều phối xác nhận workload đủ điều kiện.
- **Service endpoint readiness:** endpoint được công bố cho service discovery.
- **Load balancer health:** backend được bộ cân bằng tải xem là đủ điều kiện.
- **Release gate:** toàn bộ release đã đạt các điều kiện kiểm thử để tăng traffic.

Các lớp có thể dùng những phép kiểm tra khác nhau. Một backend có thể được đánh dấu healthy bởi load balancer vì cổng TCP mở, trong khi ứng dụng chưa hoàn tất khởi tạo dữ liệu. Vì vậy, nên đồng bộ ý nghĩa health check hoặc bổ sung gate ở lớp phù hợp.

## 6. Cấu hình probe và thời gian chờ

Các tham số probe quyết định tốc độ phát hiện lỗi và khả năng chịu khởi động chậm:

| Tham số | Ý nghĩa | Cân nhắc |
|---|---|---|
| Initial delay | Thời gian chờ trước lần kiểm tra đầu | Phù hợp với thời gian khởi tạo dự kiến |
| Period | Khoảng cách giữa các lần probe | Cân bằng tốc độ phát hiện và tải kiểm tra |
| Timeout | Thời gian tối đa cho một lần kiểm tra | Không để probe treo quá lâu |
| Success threshold | Số lần thành công liên tiếp để đạt trạng thái | Tránh bật Ready do một lần thành công thoáng qua |
| Failure threshold | Số lần thất bại liên tiếp để đổi trạng thái | Tránh loại instance vì một lỗi ngắn |
| Startup window | Cửa sổ tối đa cho khởi tạo | Phải dựa trên số lần và chu kỳ probe |

Không có một bộ giá trị đúng cho mọi ứng dụng. Cần đo thời gian startup và thời gian phục hồi thực tế, sau đó chọn ngưỡng có khoảng dự phòng hợp lý. Nếu startup biến động lớn do tải hoặc cache lạnh, cần kiểm tra nguyên nhân thay vì chỉ tăng timeout vô hạn.

### Ví dụ cấu hình Kubernetes

Manifest sau minh họa startup, readiness và liveness probe cho một API. Các giá trị thời gian cần được điều chỉnh theo số liệu thực tế của ứng dụng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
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
      containers:
        - name: orders-api
          image: registry.example/orders-api:1.8.2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Trong ví dụ:

- Startup probe cho phép khoảng khởi động dài hơn trước khi liveness/readiness được đánh giá.
- Readiness yêu cầu hai lần thành công liên tiếp trước khi chuyển sang Ready và ba lần thất bại liên tiếp để rời trạng thái Ready.
- Liveness chỉ kiểm tra khả năng sống của process.
- minReadySeconds yêu cầu Pod phải duy trì Ready đủ thời gian trước khi Deployment xem nó là available trong quá trình rollout.
- maxUnavailable: 0 yêu cầu giữ đủ số replica hiện có trong lúc thay thế, nếu cluster có đủ capacity để tạo Pod mới.

Probe không tự xác minh toàn bộ release. Deployment controller có thể xem rollout hoàn tất khi các replica đạt điều kiện availability, nhưng pipeline vẫn cần smoke test và kiểm tra nghiệp vụ sau đó.

## 7. Chờ readiness trong rolling update

Trong rolling update, phiên bản mới được khởi chạy theo từng đợt. Chỉ những instance mới đạt readiness mới được tính vào nhóm phục vụ và cho phép quá trình thay thế tiếp tục theo chính sách của bộ điều phối.

Ví dụ, một dịch vụ có 3 replica:

1. Giữ 3 replica cũ đang phục vụ.
2. Tạo một replica mới.
3. Chờ startup và readiness probe đạt.
4. Chờ thời gian ổn định theo minReadySeconds nếu được cấu hình.
5. Cho controller tiếp tục loại một replica cũ theo rolling policy.
6. Lặp lại cho đến khi đủ 3 replica mới.
7. Chạy smoke test và xác minh release.

Nếu replica mới không đạt readiness, controller không nên tiếp tục thay toàn bộ replica cũ. Pipeline cần phát hiện rollout bị đình trệ, thu thập event/log và dừng hoặc rollback theo chính sách.

### Availability trong lúc rollout

Các tham số như maxSurge và maxUnavailable ảnh hưởng số instance có thể chạy thêm hoặc tạm thời thiếu trong quá trình cập nhật. Chúng phải phù hợp với capacity của cluster và khả năng chịu tải của dịch vụ.

- maxSurge cao có thể tăng tốc rollout nhưng cần thêm tài nguyên.
- maxUnavailable cao có thể giảm nhu cầu tài nguyên bổ sung nhưng làm giảm capacity phục vụ.
- maxUnavailable: 0 giúp giữ số replica khả dụng, nhưng cần đủ chỗ để tạo instance mới trước khi loại instance cũ.

Không nên chỉ đặt các giá trị này theo thói quen. Hãy tính đến startup time, tài nguyên, số replica tối thiểu và tải production.

## 8. Chờ readiness trong canary và blue-green

### Canary

Canary đưa phiên bản mới vào phục vụ một tỷ lệ traffic nhỏ. Readiness của instance mới là điều kiện đầu tiên; sau đó release cần vượt qua cửa sổ quan sát với traffic thực.

Quy trình ví dụ:

1. Triển khai canary nhưng chưa gửi traffic.
2. Chờ tất cả instance canary đạt readiness.
3. Chạy smoke test trực tiếp đến canary hoặc qua route kiểm thử.
4. Chuyển một tỷ lệ nhỏ traffic.
5. Theo dõi error rate, latency, saturation và chỉ số nghiệp vụ.
6. Tăng traffic nếu đạt ngưỡng; nếu không, ngừng canary và chuyển traffic về phiên bản ổn định.

Readiness cho biết instance có thể phục vụ; nó không chứng minh phiên bản mới hoạt động đúng dưới traffic thật. Hai gate này bổ sung cho nhau.

### Blue-green

Ở blue-green, môi trường green được triển khai và kiểm tra độc lập trong khi blue tiếp tục phục vụ. Green cần đạt readiness, smoke test và các kiểm tra tích hợp trước khi bộ định tuyến chuyển traffic.

Sau cutover, cần tiếp tục quan sát green. Nếu phát hiện lỗi, có thể chuyển traffic về blue khi dữ liệu và dependency vẫn tương thích. Readiness không thay thế kiểm tra tương thích schema hoặc khả năng rollback.

## 9. Xác minh ở cấp release trước khi mở traffic

Một release có thể có nhiều replica. Tất cả replica Ready là điều kiện cần, nhưng đôi khi chưa đủ để cho toàn bộ release nhận traffic.

Các gate ở cấp release có thể gồm:

- Tất cả instance mong muốn đã Ready và available.
- Image digest và config revision đúng với release record.
- Service endpoint hoặc route đã được publish.
- Smoke test qua đường truy cập gần client thật thành công.
- Kết nối database, cache và message broker đạt điều kiện.
- API contract và một số luồng nghiệp vụ chính hoạt động.
- Migration tương thích với phiên bản cũ và mới đang cùng chạy.
- Metric không vượt ngưỡng cảnh báo ngay sau khi bắt đầu nhận traffic.
- Không có lỗi bảo mật hoặc policy blocking chưa được xử lý.

Pipeline nên phân biệt trạng thái triển khai, trạng thái readiness và trạng thái release được chấp nhận:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Deployed | Artifact đã được cài vào môi trường | Chờ khởi tạo |
| Ready | Instance có thể nhận request | Chạy smoke test |
| Available | Instance duy trì Ready theo điều kiện controller | Tiếp tục rollout |
| Verified | Kiểm tra release và luồng nghiệp vụ đạt | Có thể mở/tăng traffic |
| Promoted | Release nhận phạm vi traffic dự kiến | Theo dõi sau phát hành |
| Failed/Blocked | Một gate không đạt | Dừng, điều tra hoặc rollback |

## 10. Khi ứng dụng không đạt readiness

Readiness thất bại không phải lúc nào cũng là lỗi probe. Cần điều tra nguyên nhân ở đúng lớp:

- **Cấu hình sai:** thiếu biến, sai kiểu, endpoint hoặc secret reference.
- **Khởi tạo chậm:** migration, cache warm-up hoặc tải dữ liệu mất nhiều thời gian.
- **Dependency lỗi:** database, broker hoặc identity provider không truy cập được.
- **Resource pressure:** thiếu CPU/memory, OOM hoặc CPU throttling.
- **Probe sai:** path, port, scheme, timeout hoặc quyền truy cập không khớp.
- **Network policy:** probe hoặc ứng dụng không thể kết nối thành phần cần thiết.
- **Logic readiness sai:** endpoint báo thành công quá sớm hoặc kiểm tra dependency không cần thiết.
- **Schema không tương thích:** phiên bản ứng dụng mới không thể đọc dữ liệu hiện tại.

### Quy trình điều tra

1. Kiểm tra trạng thái Pod/container và lý do chưa Ready.
2. Đọc event của orchestrator, log khởi động và log ứng dụng.
3. Gọi endpoint health từ vị trí phù hợp để kiểm tra response.
4. Xác minh port, protocol, timeout, network policy và service account.
5. Kiểm tra dependency bằng phép thử có giới hạn, tránh tạo thêm tải.
6. Đối chiếu config revision, artifact digest và schema version.
7. Sửa nguyên nhân, triển khai lại và xác minh readiness từ đầu.

Không nên tăng failureThreshold hoặc timeoutSeconds chỉ để làm cho probe chuyển xanh nếu ứng dụng thực sự chưa sẵn sàng. Điều chỉnh ngưỡng phải dựa trên thời gian startup và phục hồi đã đo.

## 11. Ngừng nhận traffic và draining an toàn

Readiness cũng tham gia vào quá trình kết thúc vòng đời instance. Khi một instance cần được thay thế hoặc dừng, hệ thống phải ngừng gửi request mới và cho request hiện tại hoàn tất.

Một trình tự graceful shutdown thường là:

1. Đánh dấu instance đang draining hoặc chuyển readiness sang false.
2. Chờ service discovery và load balancer cập nhật endpoint.
3. Ngừng nhận connection hoặc request mới.
4. Hoàn tất request đang chạy trong giới hạn thời gian.
5. Xử lý connection dài, WebSocket, stream hoặc tác vụ nền theo chính sách.
6. Flush telemetry và đóng kết nối dependency.
7. Dừng process trước khi hết termination grace period.

Cần tính đến độ trễ propagation giữa readiness, endpoint controller và load balancer. Nếu process thoát ngay sau khi readiness false, một proxy chưa kịp cập nhật có thể vẫn gửi request đến instance đã dừng.

Đối với worker nhận message, draining có thể bao gồm ngừng nhận message mới, hoàn tất hoặc trả lại message đang xử lý, xác nhận offset/ack đúng thời điểm và tránh xử lý trùng ngoài ý muốn.

## 12. Tích hợp readiness gate vào CI/CD

Pipeline nên điều phối các bước theo trạng thái thực tế, không chỉ dựa vào việc lệnh deploy trả về thành công.

~~~mermaid
flowchart TD
    A[Build và kiểm tra artifact] --> B[Deploy workload]
    B --> C[Chờ startup probe]
    C --> D{Startup đạt?}
    D -->|Không| X[Dừng và thu thập log/event]
    D -->|Đạt| E[Chờ readiness]
    E --> F{Instance Ready?}
    F -->|Không| X
    F -->|Đạt| G[Chờ Available và endpoint publish]
    G --> H[Smoke test qua route]
    H --> I{Release verification đạt?}
    I -->|Không| J[Block traffic hoặc rollback]
    I -->|Đạt| K[Canary hoặc promote traffic]
    K --> L[Theo dõi SLO và nghiệp vụ]
    L --> M{Ngưỡng đạt?}
    M -->|Không| J
    M -->|Đạt| N[Hoàn tất release]
~~~

Một pipeline hoàn chỉnh cần:

- Có timeout tổng cho từng gate để không chờ vô hạn.
- Khi timeout, lưu trạng thái, event, log và release metadata.
- Không mở traffic khi instance chưa Ready.
- Chạy smoke test sau khi route đã được publish.
- Chỉ tăng traffic khi metric và chỉ số nghiệp vụ đạt.
- Có cơ chế dừng rollout và rollback đã được kiểm chứng.
- Ghi nhận thời gian startup, thời gian đạt readiness và thời gian endpoint được publish.

### Readiness timeout và xử lý khi chờ quá lâu

Timeout cần phản ánh SLA triển khai và đặc tính ứng dụng. Khi vượt timeout:

- Dừng bước promote hoặc tăng traffic.
- Giữ phiên bản ổn định tiếp tục phục vụ nếu chiến lược rollout cho phép.
- Thu thập bằng chứng để phân loại lỗi.
- Quyết định retry có giới hạn, sửa cấu hình, deploy lại hoặc rollback.
- Không retry vô hạn vì có thể che giấu lỗi khởi tạo hoặc làm cạn tài nguyên.

## 13. Ví dụ thực tế: triển khai orders-api

Giả sử orders-api có ba replica và phụ thuộc PostgreSQL, Redis cùng message broker. Mỗi replica cần tải cấu hình, khởi tạo connection pool và đăng ký route nội bộ.

**Bước 1 — Deploy:** pipeline triển khai image mới với ba replica. Bộ điều phối tạo container và bắt đầu startup probe.

**Bước 2 — Startup:** ứng dụng đọc cấu hình, xác minh secret reference, khởi tạo framework và đăng ký handler. Startup probe đạt khi bước khởi tạo chính hoàn tất.

**Bước 3 — Readiness:** ứng dụng kiểm tra cấu hình bắt buộc, connection pool đến PostgreSQL và trạng thái router. Redis là dependency cho một luồng cache có fallback nên không nhất thiết làm toàn bộ API mất readiness khi Redis tạm lỗi. Message broker phục vụ xử lý bất đồng bộ; API có thể nhận đơn nếu outbox/database vẫn hoạt động.

**Bước 4 — Publish endpoint:** cả ba replica đạt readiness. Endpoint controller cập nhật backend; ingress nhận danh sách mới. Pipeline đợi propagation và gọi smoke test qua hostname staging.

**Bước 5 — Promote:** smoke test tạo và truy vấn một đơn hàng kiểm thử thành công. Pipeline bắt đầu canary 5%, theo dõi error rate, p95 latency, database connection và tỷ lệ tạo đơn thành công.

**Bước 6 — Drain phiên bản cũ:** sau khi traffic được chuyển hết, các replica cũ chuyển readiness sang false, chờ endpoint được cập nhật, hoàn tất request đang chạy rồi mới dừng.

Nếu một replica mới không kết nối được PostgreSQL, readiness của replica đó không đạt. Nó không được đưa vào endpoint pool; pipeline ghi lại event và log, đồng thời giữ các replica cũ phục vụ. Nhóm có thể sửa secret, network policy hoặc connection configuration trước khi tiếp tục.

## 14. Những lỗi thiết kế thường gặp

- **Đánh dấu Ready ngay khi process start:** request đến trước khi cấu hình và dependency được khởi tạo.
- **Dùng liveness thay readiness:** instance bị restart khi chỉ cần tạm ngừng nhận traffic.
- **Kiểm tra tất cả dependency trong liveness:** lỗi một dịch vụ ngoài gây restart dây chuyền.
- **Readiness endpoint thực hiện truy vấn nặng:** probe tự tạo tải trong lúc hệ thống đang yếu.
- **Probe luôn trả HTTP 200:** tín hiệu không phản ánh khả năng phục vụ.
- **Không có startup probe cho ứng dụng khởi động chậm:** process bị restart trước khi hoàn tất khởi tạo.
- **Timeout quá ngắn hoặc quá dài:** phát hiện sai trạng thái hoặc trì hoãn quá lâu việc loại instance lỗi.
- **Mở traffic trước khi endpoint propagation hoàn tất:** request đầu tiên đến backend chưa được cập nhật hoặc đã dừng.
- **Không có smoke test ở cấp release:** mọi Pod Ready nhưng route hoặc nghiệp vụ vẫn lỗi.
- **Không drain khi shutdown:** request đang chạy bị ngắt hoặc message bị xử lý dở.
- **Không quan sát thời gian readiness:** rollout chậm kéo dài nhưng không có dữ liệu để tìm nguyên nhân.

## 15. Checklist trước khi cho instance nhận traffic

### Ứng dụng

- [ ] Startup hoàn tất và cấu hình bắt buộc hợp lệ.
- [ ] Readiness endpoint phản ánh đúng khả năng phục vụ.
- [ ] Liveness chỉ kiểm tra khả năng sống/tiến triển của process.
- [ ] Dependency được phân loại thành bắt buộc, tùy chọn hoặc có fallback.
- [ ] Health check nhanh, có timeout và không tạo tác dụng phụ.
- [ ] Readiness được cập nhật đúng khi instance vào draining hoặc mất khả năng phục vụ.

### Nền tảng và routing

- [ ] Startup/readiness/liveness probe được cấu hình đúng path, port và timeout.
- [ ] Instance chưa Ready không xuất hiện trong endpoint pool phục vụ.
- [ ] Load balancer/gateway đồng bộ trạng thái backend đúng cách.
- [ ] Có thời gian propagation và graceful shutdown phù hợp.
- [ ] Rolling policy giữ đủ capacity theo yêu cầu.
- [ ] Có cơ chế quan sát event, probe result và endpoint state.

### Pipeline và release

- [ ] Pipeline chờ startup, readiness và availability với timeout hữu hạn.
- [ ] Smoke test chạy qua đường truy cập gần với client.
- [ ] Release verification đạt trước khi mở hoặc tăng traffic.
- [ ] Canary có ngưỡng dừng dựa trên metric và chỉ số nghiệp vụ.
- [ ] Khi gate thất bại, pipeline dừng promote và lưu bằng chứng.
- [ ] Có phương án rollback và xác minh sau rollback.
- [ ] Thời gian startup, readiness và endpoint propagation được ghi nhận.

## Kết luận

Chờ ứng dụng sẵn sàng trước khi cho nhận traffic giúp tách biệt việc khởi động process với khả năng phục vụ thực tế. Startup probe bảo vệ giai đoạn khởi tạo, readiness probe quyết định instance có nhận request mới hay không, còn liveness probe phát hiện process bị treo cần restart. Các tín hiệu này phải được kết nối đúng với service discovery, load balancer và pipeline.

Readiness của instance là điều kiện cần; smoke test và release verification xác nhận thêm hành vi của toàn release. Khi rollout, routing và draining đều tôn trọng các trạng thái này, hệ thống có thể đưa phiên bản mới vào phục vụ từng bước, giữ capacity trong lúc thay thế và tránh gửi request đến instance chưa sẵn sàng.

