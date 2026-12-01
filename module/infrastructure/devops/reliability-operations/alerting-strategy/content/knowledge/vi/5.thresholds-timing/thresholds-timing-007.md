# Thiết lập thời gian chờ sau khởi động hoặc triển khai

Khi một tiến trình vừa khởi động hoặc một phiên bản mới vừa được triển khai, dịch vụ có thể cần thời gian để nạp cấu hình, khôi phục kết nối, làm nóng cache, biên dịch mã hoặc tăng dần số lượng replica sẵn sàng. Trong giai đoạn này, một số chỉ số có thể dao động khác thường. Nếu cảnh báo dùng cùng ngưỡng như khi dịch vụ đã ổn định, hệ thống có thể gửi nhiều thông báo không cần thiết. Ngược lại, nếu tạm ngừng cảnh báo quá lâu, một lần khởi động thất bại hoặc một bản triển khai gây lỗi nghiêm trọng có thể bị phát hiện muộn.

Trong **DEVOPS_ALERTING_STRATEGY**, thời gian chờ sau khởi động hoặc triển khai là một phần của thiết kế ngưỡng và thời điểm cảnh báo. Cần xác định khoảng thời gian khởi động hợp lệ, cách nhận biết dịch vụ đã sẵn sàng, tín hiệu nào vẫn phải được theo dõi ngay và cách kiểm tra rằng cảnh báo trở lại đầy đủ sau khi hết thời gian chờ. Mục tiêu là giảm nhiễu trong giai đoạn chuyển tiếp mà vẫn bảo vệ trải nghiệm người dùng và SLO.

## 1. Vì sao cần thời gian chờ

Một dịch vụ có thể chưa đạt trạng thái ổn định ngay sau khi process bắt đầu chạy. Các hoạt động thường gặp gồm:

- Nạp cấu hình, secret và chứng chỉ.
- Khởi tạo connection pool, kết nối tới database hoặc message broker.
- Nạp dữ liệu tham chiếu hoặc khôi phục trạng thái từ persistent storage.
- Làm nóng cache, JIT compiler hoặc bộ tối ưu truy vấn.
- Khởi tạo worker, consumer và các background job.
- Đăng ký service discovery, hoàn tất health check và bắt đầu nhận traffic.
- Tăng dần số replica trong một đợt rolling deployment.

Trong khoảng này, CPU có thể tăng cao, queue chưa có consumer, tỷ lệ lỗi nội bộ có thể tạm thời tăng hoặc độ trễ có thể chưa ổn định. Một số hiện tượng là bình thường nếu diễn ra trong giới hạn đã biết và không ảnh hưởng tới người dùng. Tuy nhiên, cùng các triệu chứng đó cũng có thể là dấu hiệu ứng dụng không thể khởi động, dependency không truy cập được hoặc bản phát hành bị lỗi.

Thời gian chờ chỉ có ý nghĩa khi có trạng thái khởi động và tiêu chí hoàn tất rõ ràng. Không nên đặt một khoảng chờ cố định chỉ để làm cho alert ít xuất hiện hơn. Cần biết dịch vụ đang ở giai đoạn nào, dự kiến mất bao lâu và điều gì sẽ xảy ra nếu vượt quá giới hạn.

## 2. Phân biệt startup, readiness, liveness và warm-up

Các trạng thái này trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ý nghĩa vận hành |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất quá trình khởi tạo ban đầu chưa? | Xác định thời gian ứng dụng được phép khởi động |
| Readiness | Instance đã đủ khả năng nhận traffic chưa? | Quyết định có đưa instance vào endpoint phục vụ hay không |
| Liveness | Process còn sống và có thể tiếp tục chạy không? | Phát hiện process bị treo hoặc không thể tự phục hồi |
| Warm-up | Hiệu năng đã ổn định sau khi khởi tạo chưa? | Xác định khi nào một số chỉ số hiệu năng có thể được đánh giá theo ngưỡng bình thường |
| Deployment progress | Bản triển khai có đạt trạng thái mong đợi trong thời hạn không? | Phát hiện rollout bị kẹt hoặc làm giảm năng lực phục vụ |

Một process có thể đã startup thành công nhưng chưa ready vì chưa kết nối được dependency. Một instance có thể ready nhưng hiệu năng vẫn đang warm-up. Một rollout có thể còn đang diễn ra dù một số instance mới đã phục vụ traffic. Vì vậy, không nên dùng một tín hiệu duy nhất để đại diện cho tất cả các trạng thái.

### Dùng probe đúng mục đích trong Kubernetes

Kubernetes cung cấp startup probe, readiness probe và liveness probe. Startup probe cho ứng dụng thời gian hoàn tất khởi tạo. Khi startup probe được cấu hình, kubelet chưa chạy readiness và liveness probe cho đến khi startup probe thành công. Readiness probe xác định instance có nên nhận traffic hay không; liveness probe xác định container có cần được khởi động lại hay không.

Ví dụ cấu hình minh họa:

```yaml
containers:
  - name: checkout-api
    image: example/checkout-api:v2
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 36
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
```

Với `periodSeconds: 5` và `failureThreshold: 36`, startup probe cho phép khoảng 180 giây lỗi kiểm tra trước khi kubelet kết luận startup thất bại và khởi động lại container. Đây là ngân sách khởi động minh họa, cần thay bằng số liệu đo được của ứng dụng. Endpoint startup nên phản ánh việc khởi tạo đã hoàn tất; endpoint readiness nên kiểm tra khả năng nhận traffic; endpoint liveness nên đủ nhẹ và không phụ thuộc vào mọi dịch vụ bên ngoài theo cách có thể gây restart dây chuyền.

Không dùng liveness để kiểm tra một dependency tạm thời như database nếu việc mất kết nối đó không đồng nghĩa process đã chết. Nếu mọi replica đều restart khi database gặp sự cố, việc kiểm tra quá chặt có thể làm tình hình xấu hơn. Readiness có thể loại instance khỏi traffic khi nó chưa phục vụ an toàn, trong khi alert riêng theo dõi dependency và tác động dịch vụ.

## 3. Phân biệt các loại thời gian chờ trong hệ thống cảnh báo

Nhiều cấu hình có tên hoặc hành vi liên quan đến thời gian chờ, nhưng chúng tác động ở những giai đoạn khác nhau:

| Cơ chế | Bắt đầu tính từ đâu | Tác dụng | Có ngăn phát hiện rule không? |
|---|---|---|---|
| Startup grace period | Khi process hoặc instance bắt đầu khởi động | Cho phép hoàn tất khởi tạo trước khi đánh giá một số điều kiện | Có, nếu rule chủ động dùng điều kiện trạng thái/tuổi instance để gating |
| Warm-up window | Khi instance bắt đầu nhận traffic hoặc hoàn tất startup | Cho phép chỉ số hiệu năng ổn định trước khi áp dụng ngưỡng bình thường | Có thể, nếu rule có điều kiện warm-up rõ ràng |
| `for` trong Prometheus | Từ lúc biểu thức alert bắt đầu đúng | Yêu cầu điều kiện duy trì liên tục trước khi chuyển sang firing | Không; rule vẫn được đánh giá và có thể ở pending |
| Evaluation interval | Theo chu kỳ đánh giá rule | Xác định độ thường xuyên rule được tính lại | Không; chỉ ảnh hưởng độ phân giải thời gian phát hiện |
| `group_wait` trong Alertmanager | Khi nhóm alert mới được tạo | Chờ để gom các alert liên quan trước thông báo đầu tiên | Không; alert đã firing, chỉ thông báo bị trì hoãn |
| Silence | Trong khoảng thời gian silence có hiệu lực | Tạm ngừng gửi thông báo khớp matcher | Không; rule và trạng thái alert vẫn được đánh giá |
| Inhibition | Khi alert nguồn đang firing và điều kiện nhãn khớp | Ngăn gửi thông báo của alert đích | Không; chỉ ảnh hưởng thông báo phù hợp |

Điểm cần nhớ là `for` không phải startup grace period. Nếu biểu thức đúng ngay khi instance khởi động, alert vẫn đi vào pending và chỉ firing sau thời gian `for`. `group_wait` cũng không phải thời gian chờ khởi động; nó chỉ trì hoãn thông báo đầu tiên để gom nhóm. Silence và inhibition không làm rule ngừng đánh giá.

## 4. Ước lượng thời gian chờ từ dữ liệu thực tế

Thời gian chờ nên phản ánh phân bố thời gian khởi động và ổn định của dịch vụ. Cần đo từ lúc container/process bắt đầu cho đến khi instance ready, rồi đo thêm thời gian để chỉ số quan sát ổn định sau khi nhận traffic.

Một cách lập ngân sách thời gian đơn giản:

\[
T_{grace} = T_{startup} + T_{warmup} + T_{observation} + T_{margin}
\]

Trong đó:

- `T_startup`: thời gian từ lúc process bắt đầu đến khi hoàn tất khởi tạo và đạt điều kiện startup.
- `T_warmup`: thời gian từ khi bắt đầu phục vụ traffic đến khi hiệu năng ổn định.
- `T_observation`: khoảng thời gian cần thu thập đủ mẫu để đánh giá chỉ số đáng tin cậy.
- `T_margin`: phần dự phòng cho biến động bình thường, lịch scheduling và độ trễ hạ tầng.

Công thức trên dùng khi các giai đoạn diễn ra tuần tự. Nếu một số công việc chạy song song, hãy đo critical path thực tế thay vì cộng tất cả thời gian một cách máy móc.

`T_observation` chỉ tính cho khoảng thu thập mẫu chưa được phản ánh trong cửa sổ truy vấn hoặc thời gian `for`. Tránh cộng lặp cùng một cửa sổ quan sát vào cả grace period lẫn `for`, vì sẽ làm thời gian phát hiện dài hơn dự kiến.

Nên dùng p95 hoặc p99 của thời gian startup/ready từ nhiều lần triển khai thành công để chọn ngân sách ban đầu. Ví dụ, nếu p99 startup là 75 giây, warm-up sau khi nhận traffic thường mất 90 giây và cần thêm một cửa sổ 60 giây để chỉ số ổn định, thời gian chờ có thể được đặt gần 4 phút sau khi cộng phần dự phòng hợp lý. Đây chỉ là ví dụ; cần kiểm tra theo tải và môi trường production.

Không lấy lần khởi động chậm nhất từng thấy làm ngưỡng vô hạn. Nếu p99 tăng dần hoặc nhiều instance vượt grace period, đó có thể là dấu hiệu hồi quy startup cần được cảnh báo và xử lý. Nên có một giới hạn tối đa để phân biệt khởi động chậm bất thường với khởi động hợp lệ.

### Tách thời gian chờ khỏi thời gian phát hiện

Thời điểm người trực nhận thông báo có thể gồm nhiều thành phần:

\[
T_{page} \approx T_{grace} + T_{evaluation} + T_{for} + T_{group\_wait} + T_{delivery}
\]

Đây là mô hình ước lượng cho một rule được gating bởi grace period. `T_evaluation` phụ thuộc evaluation interval và thời điểm điều kiện xuất hiện; `T_for` là thời gian điều kiện phải duy trì; `T_group_wait` chỉ áp dụng nếu Alertmanager đang chờ gom nhóm; `T_delivery` là độ trễ của receiver. Nếu cộng các khoảng này mà vượt quá thời gian phản hồi cho phép của SLO hoặc quy trình trực, thiết kế đang chậm và cần xem lại.

Ví dụ, grace period 4 phút, `for: 2m`, evaluation interval 30 giây và group wait 30 giây có thể khiến thông báo xuất hiện sau khoảng 6 đến 7 phút cộng thêm độ trễ giao nhận. Nếu sự cố có thể ảnh hưởng người dùng ngay từ phút đầu, không được dùng một rule duy nhất với toàn bộ khoảng chờ này để bảo vệ dịch vụ.

## 5. Chọn phạm vi áp dụng grace period

Thời gian chờ nên được áp dụng theo đúng đối tượng vừa khởi động hoặc vừa triển khai. Trong rolling deployment, các instance cũ vẫn đang phục vụ trong khi instance mới được khởi động lần lượt. Nếu dùng một grace period toàn dịch vụ bắt đầu từ thời điểm rollout, alert có thể bị tắt cho cả các instance cũ đang gặp sự cố.

Ưu tiên các nguyên tắc sau:

- Áp dụng startup grace theo từng instance hoặc pod nếu triệu chứng chỉ xuất hiện trên instance mới.
- Dùng trạng thái readiness để biết instance nào đã sẵn sàng nhận traffic.
- Theo dõi tỷ lệ replica ready và số replica tối thiểu ở cấp dịch vụ trong suốt rollout.
- Chỉ trì hoãn cảnh báo về chỉ số có biến động khởi động đã được chứng minh là bình thường.
- Giữ cảnh báo về lỗi người dùng, mất khả năng phục vụ, không đủ replica và rollout vượt thời hạn hoạt động liên tục.
- Khi một instance đã ready và hết warm-up, áp dụng ngưỡng vận hành bình thường.

Nếu dùng metric deployment marker ở cấp dịch vụ, cần hiểu rằng nó có thể che vấn đề trên toàn dịch vụ trong thời gian rollout. Trong nhiều trường hợp, gating theo tuổi instance an toàn hơn gating toàn dịch vụ. Với chỉ số tổng hợp ở cấp dịch vụ, hãy đánh giá tác động của toàn bộ replica và traffic thay vì bỏ qua alert chỉ vì có một deployment mới.

## 6. Gating cảnh báo theo tuổi instance

Với một số chỉ số tài nguyên có dao động khởi động đã biết, có thể yêu cầu instance đã chạy đủ lâu trước khi đánh giá alert. Ví dụ PromQL sau chỉ cho phép cảnh báo CPU khi process đã chạy hơn 5 phút:

```promql
(
  rate(process_cpu_seconds_total[5m]) > 0.8
)
and on (job, instance)
(
  time() - process_start_time_seconds > 300
)
```

Trong biểu thức này, `process_start_time_seconds` là timestamp khởi động của process; `process_cpu_seconds_total` là counter CPU. Ngưỡng 0.8 tương ứng mức sử dụng 0,8 CPU core trong ví dụ, còn 300 giây là thời gian chờ minh họa. Các metric phải có nhãn `job` và `instance` tương thích để phép `and on` ghép đúng cùng một process.

Có thể đặt biểu thức trong rule với thời gian xác nhận riêng:

```yaml
groups:
  - name: instance-warmup-alerts
    rules:
      - alert: SustainedHighProcessCpu
        expr: |
          (rate(process_cpu_seconds_total[5m]) > 0.8)
          and on (job, instance)
          (time() - process_start_time_seconds > 300)
        for: 2m
        labels:
          severity: ticket
          team: checkout
        annotations:
          summary: "CPU của process vẫn cao sau warm-up"
          description: "Process đã chạy hơn 5 phút và CPU vượt ngưỡng liên tục 2 phút."
```

Biểu thức chỉ minh họa gating ở cấp process. Nếu `process_start_time_seconds` biến mất, phần điều kiện tuổi instance không tạo kết quả và alert CPU có thể không xuất hiện. Cần có alert riêng cho target mất, process không khởi động được hoặc metric startup không có. Đối với dịch vụ có nhiều replica, hãy bảo đảm việc ghép nhãn và aggregation phản ánh đúng phạm vi cần cảnh báo.

Không dùng gating này cho mọi loại alert. Tỷ lệ lỗi request, synthetic check thất bại, không còn endpoint ready hoặc số replica khỏe mạnh thấp có thể là dấu hiệu người dùng đang bị ảnh hưởng ngay lập tức. Các alert đó cần tiếp tục được đánh giá trong giai đoạn startup và rollout.

## 7. Thiết kế cảnh báo riêng cho quá trình triển khai

Một deployment có các trạng thái và rủi ro riêng: rollout bắt đầu, replica mới được tạo, readiness tăng, traffic chuyển sang phiên bản mới và rollout hoàn tất. Nên theo dõi tiến trình triển khai thay vì chỉ tắt các alert khác trong một khoảng thời gian.

Các điều kiện cần xem xét:

| Tình huống | Hành vi mong đợi | Loại cảnh báo phù hợp |
|---|---|---|
| Instance mới đang startup trong ngân sách | Chờ startup hoàn tất | Chưa cần page về chỉ số warm-up đã biết |
| Startup vượt giới hạn | Instance không đạt startup thành công | Cảnh báo rollout/startup thất bại |
| Readiness không đạt | Instance chưa thể nhận traffic | Cảnh báo tiến độ rollout hoặc thiếu capacity nếu ảnh hưởng dịch vụ |
| Tỷ lệ lỗi người dùng tăng | Traffic đang gặp lỗi | Cảnh báo tác động dịch vụ ngay, không chờ grace period chung |
| Số replica ready thấp hơn tối thiểu | Năng lực phục vụ giảm | Cảnh báo capacity/availability theo mức ảnh hưởng |
| Rollout không tiến triển trước deadline | Phiên bản mới bị kẹt hoặc không thể thay thế replica cũ | Cảnh báo rollout stalled |
| Rollout hoàn tất và chỉ số ổn định | Hết giai đoạn chuyển tiếp | Trở về ngưỡng bình thường và đóng alert liên quan |

Nên ghi nhận sự kiện triển khai với service, environment, version, thời điểm bắt đầu và kết quả. Sự kiện này có thể cung cấp annotation cho dashboard và hỗ trợ phân tích tương quan. Nếu dùng marker để gating alert, phải có cơ chế kiểm tra marker tồn tại, được cập nhật đúng và hết hiệu lực; marker cũ có thể vô tình giữ grace period sau nhiều giờ.

### Dùng silence và inhibition một cách giới hạn

Silence có thể phù hợp với một đợt bảo trì đã lên lịch, có phạm vi matcher cụ thể, người tạo, lý do và thời điểm hết hạn. Silence không nên được dùng như cơ chế mặc định cho mọi lần triển khai vì nó có thể che cả sự cố thật trong khoảng thời gian đó.

Inhibition có thể giảm thông báo thứ cấp khi alert nguồn như `DeploymentInProgress` đang firing, nhưng chỉ nên áp dụng cho các alert ít nghiêm trọng và có quan hệ rõ ràng. Không ức chế page về lỗi người dùng, mất toàn bộ replica hoặc rollout không thể hoàn tất. Cả silence và inhibition chỉ ảnh hưởng việc gửi thông báo phù hợp; rule vẫn được đánh giá và alert vẫn có thể firing.

## 8. Bảo vệ các tín hiệu không được trì hoãn

Thời gian chờ không được làm mất khả năng phát hiện một sự cố nghiêm trọng trong lúc startup hoặc deployment. Cần phân loại alert theo mức độ và bản chất tín hiệu:

| Nhóm tín hiệu | Áp dụng grace period? | Lý do |
|---|---|---|
| CPU hoặc memory spike ngắn do warm-up | Có thể, theo từng instance và có giới hạn | Dao động đã biết trong giai đoạn khởi động |
| Tỷ lệ lỗi request từ người dùng | Thường không áp dụng grace chung | Phản ánh tác động đang xảy ra |
| Synthetic check của hành trình quan trọng | Không nên tắt; có thể dùng xác nhận ngắn theo thiết kế | Kiểm tra góc nhìn người dùng |
| Không có replica ready hoặc capacity dưới mức tối thiểu | Không áp dụng grace chung dài | Dịch vụ có nguy cơ hoặc đã mất khả năng phục vụ |
| Startup không hoàn tất trước deadline | Không; đây là điều kiện cần phát hiện | Khởi động thất bại là sự cố triển khai |
| Metric riêng chỉ có ý nghĩa sau khi cache warm-up | Có thể trì hoãn đánh giá metric đó | Tránh cảnh báo do trạng thái khởi tạo dự kiến |
| Mất telemetry hoặc pipeline cảnh báo | Không nên trì hoãn theo grace của ứng dụng | Cần bảo vệ chính khả năng quan sát và phát hiện |

Một thiết kế tốt thường có hai lớp song song: lớp theo dõi quá trình khởi động/triển khai với deadline rõ ràng, và lớp theo dõi tác động thực tế tới người dùng. Khi instance chưa ready, alert startup cho biết tiến trình có vượt ngân sách hay không; khi traffic đã đi vào hệ thống, alert SLO vẫn quan sát lỗi và độ trễ.

## 9. Tránh các lỗi do thời gian chờ

Một số lỗi thường gặp:

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một grace period dài cho toàn dịch vụ | Che sự cố ở replica cũ trong lúc rollout | Gating theo instance hoặc readiness, giữ alert SLO cấp dịch vụ |
| Cộng dồn grace, `for` và `group_wait` mà không tính thời gian phát hiện | Page đến quá muộn | Tính ngân sách end-to-end và đối chiếu thời gian phản hồi mục tiêu |
| Tăng grace period mỗi khi alert gây nhiễu | Che hồi quy startup và làm chậm phát hiện | Đo startup distribution, đặt deadline và sửa nguyên nhân |
| Chỉ kiểm tra process sống | Process chạy nhưng chưa thể nhận traffic | Dùng readiness riêng |
| Dùng liveness để kiểm tra mọi dependency | Restart dây chuyền khi dependency gặp sự cố | Tách health check process khỏi dependency health |
| Dùng silence rộng trong mỗi lần deploy | Bỏ sót lỗi người dùng và rollout thất bại | Dùng gating hẹp hoặc inhibition có kiểm soát |
| Không kiểm tra marker deployment hết hạn | Grace period có thể kéo dài ngoài dự kiến | Kiểm tra timestamp, TTL và alert khi marker stale |
| Không có alert startup timeout | Instance lỗi có thể không bao giờ vào trạng thái bình thường | Cảnh báo startup/rollout không tiến triển |

## 10. Quy trình xác định và cấu hình thời gian chờ

Có thể áp dụng quy trình sau khi bổ sung một alert cho dịch vụ:

1. **Xác định triệu chứng:** ghi rõ alert nào bị ảnh hưởng bởi startup hoặc deployment và vì sao dao động ban đầu là bình thường.
2. **Đo trạng thái khởi động:** thu thập thời gian process start, startup success, readiness và thời điểm bắt đầu nhận traffic.
3. **Đo warm-up:** theo dõi khi nào cache, CPU, latency, queue hoặc error rate ổn định dưới tải đại diện.
4. **Chọn grace period:** dùng p95/p99 hoặc phân bố phù hợp, cộng phần dự phòng có giới hạn.
5. **Chọn phạm vi gating:** theo instance, pod hoặc metric cụ thể; tránh tắt cảnh báo toàn dịch vụ khi không cần thiết.
6. **Đặt deadline thất bại:** xác định thời gian tối đa để startup và rollout hoàn tất; quá hạn phải tạo alert.
7. **Bảo vệ tín hiệu quan trọng:** giữ alert user impact, SLO, capacity và telemetry hoạt động.
8. **Tính thời gian page:** cộng grace, evaluation, `for`, group wait và delivery để kiểm tra không vượt mục tiêu phản hồi.
9. **Kiểm thử cả hai chiều:** xác nhận alert không firing trong warm-up bình thường, firing khi startup quá hạn hoặc tác động người dùng tăng, và trở lại bình thường sau phục hồi.
10. **Rà soát sau triển khai:** so sánh thời gian thực tế với ngân sách, điều chỉnh nếu ứng dụng hoặc tải thay đổi.

Mỗi cấu hình nên có owner, lý do chọn thời gian, ngày đo dữ liệu và điều kiện xem xét lại. Khi thay đổi kiến trúc, runtime, cache hoặc cách rollout, thời gian startup và warm-up có thể thay đổi; không nên giữ ngưỡng cũ mà không đánh giá.

## 11. Kịch bản kiểm thử

Kiểm thử cần mô phỏng cả quá trình khởi động bình thường và các lỗi không được che bởi grace period. Nên dùng staging hoặc dữ liệu giả lập để kiểm tra trước khi áp dụng production.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Process khởi động trong ngân sách | Startup probe thành công, readiness đạt sau khi sẵn sàng | Không có alert warm-up ngoài chính sách |
| Startup chậm nhưng vẫn trong grace | Instance chưa nhận traffic cho đến khi ready | Grace period đủ dài nhưng có giới hạn |
| Startup vượt deadline | Instance không đạt startup success | Alert startup/rollout failure được gửi |
| Instance ready nhưng CPU còn warm-up | Chỉ alert tài nguyên được gating theo chính sách | Alert không ảnh hưởng người dùng vẫn được đánh giá |
| Một replica mới lỗi trong rolling deploy | Replica đó bị loại khỏi traffic; rollout có thể báo lỗi nếu không tiến triển | Không mute lỗi ở replica cũ hoặc toàn dịch vụ |
| Tỷ lệ lỗi người dùng tăng trong deployment | Alert SLO/page vẫn firing theo ngưỡng đã định | Grace không che tác động thật |
| Không còn đủ replica ready | Cảnh báo capacity/availability được gửi | Không chờ hết grace chung |
| Deployment marker bị thiếu hoặc stale | Hệ thống phát hiện thiếu tín hiệu trạng thái | Không vô tình suppress alert vô thời hạn |
| Deployment hoàn tất | Gating kết thúc, ngưỡng bình thường có hiệu lực | Alert được đánh giá lại và trạng thái resolve đúng |
| Receiver hoặc pipeline thông báo lỗi | Lỗi giao nhận được phát hiện | Grace ứng dụng không che lỗi hệ thống alerting |

Trong diễn tập, cần ghi lại thời điểm bắt đầu process, startup success, readiness, bắt đầu nhận traffic, thời điểm điều kiện alert đúng, firing, gửi thông báo và xác nhận. Các mốc này cho phép tính thời gian thực tế và xác định chậm trễ nằm ở ứng dụng, rule engine hay notification pipeline.

## 12. Runbook khi startup hoặc deployment vượt thời gian chờ

Khi alert startup hoặc rollout stalled firing, người trực có thể đi theo trình tự:

1. Xác định dịch vụ, phiên bản, cluster, pod/instance và thời điểm triển khai.
2. Kiểm tra trạng thái startup probe, readiness, restart count và log khởi động.
3. Kiểm tra dependency như database, secret store, DNS, message broker và service discovery.
4. So sánh thời gian khởi động với p95/p99 lịch sử và ngân sách đã đặt.
5. Kiểm tra số replica ready, traffic hiện tại và tác động tới SLO.
6. Xác định có cần dừng rollout, rollback hoặc tăng thời gian chờ theo quy trình đã được phê duyệt hay không.
7. Sau hành động, xác nhận instance ready, traffic ổn định và các alert bị gating đã được đánh giá lại.
8. Ghi nhận nguyên nhân, thời gian thực tế và thay đổi cần thực hiện với startup, probe hoặc alert rule.

Không nên tăng grace period ngay trong lúc sự cố mà chưa xác định nguyên nhân. Nếu một phiên bản không thể khởi động do cấu hình hoặc dependency, tăng thời gian chờ chỉ làm chậm việc phát hiện. Nếu thời gian khởi động tăng vì tải hoặc kích thước cache thay đổi, cần đo lại và điều chỉnh ngân sách có cơ sở.

## 13. Checklist trước khi đưa thời gian chờ vào vận hành

- [ ] Đã phân biệt startup, readiness, liveness, warm-up và deployment progress.
- [ ] Có dữ liệu đo thời gian startup và thời gian ổn định sau khi nhận traffic.
- [ ] Grace period dựa trên phân bố thời gian thực tế và có giới hạn tối đa.
- [ ] Phạm vi chờ được áp dụng theo instance hoặc metric phù hợp.
- [ ] `for`, evaluation interval, `group_wait` và delivery delay đã được tính vào thời gian page.
- [ ] Có cảnh báo riêng cho startup timeout và rollout không tiến triển.
- [ ] Alert về lỗi người dùng, SLO, capacity và mất telemetry vẫn hoạt động trong deployment.
- [ ] Silence/inhibition có phạm vi, lý do và thời hạn rõ ràng nếu được sử dụng.
- [ ] Có xử lý deployment marker thiếu, sai hoặc stale.
- [ ] Đã kiểm thử startup bình thường, startup thất bại, warm-up kéo dài và tác động người dùng.
- [ ] Runbook có bước xác nhận, giảm thiểu, rollback và xác minh phục hồi.
- [ ] Có owner và lịch rà soát lại khi thay đổi ứng dụng hoặc quy trình triển khai.

Thời gian chờ sau khởi động hoặc triển khai nên phản ánh thời gian cần thiết để instance thực sự sẵn sàng và chỉ số đạt độ ổn định có thể đo được. Khi grace period có giới hạn, được áp dụng đúng phạm vi và đi cùng cảnh báo startup/rollout cùng cảnh báo tác động người dùng, hệ thống có thể giảm nhiễu mà vẫn phát hiện kịp thời những lần khởi động hoặc triển khai thất bại.
