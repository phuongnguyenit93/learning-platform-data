# Ngăn vòng lặp khởi động lại do kiểm tra quá nhạy

Health check giúp nền tảng triển khai nhận biết ứng dụng đã khởi động, có thể nhận lưu lượng hay còn hoạt động bình thường. Tuy nhiên, nếu kiểm tra quá thường xuyên, đặt timeout quá ngắn hoặc gộp mọi dependency vào một endpoint, một sự chậm trễ tạm thời có thể khiến nền tảng đánh dấu ứng dụng không khỏe và khởi động lại liên tục. Việc restart làm mất thời gian khởi tạo, tăng tải lên dependency và có thể khiến một sự cố nhỏ lan thành gián đoạn diện rộng.

Hiện tượng này thường xuất hiện khi ứng dụng cần thời gian warm-up, tải cache, chạy migration nhẹ, thiết lập connection pool hoặc chờ một dịch vụ phụ thuộc. Nếu liveness probe thất bại trong giai đoạn đó, bộ điều phối có thể kết thúc tiến trình trước khi ứng dụng kịp sẵn sàng. Sau nhiều lần thất bại, workload có thể rơi vào trạng thái restart lặp lại, chẳng hạn `CrashLoopBackOff` trong Kubernetes.

Để tránh tình trạng này, cần phân biệt rõ **startup**, **readiness** và **liveness**, thiết kế mỗi kiểm tra đúng mục đích, đặt ngưỡng theo thời gian khởi động thực tế và quan sát nguyên nhân thất bại trước khi tăng số lần restart.

## 1. Phân biệt ba loại kiểm tra sức khỏe

Ba loại probe phổ biến giải quyết ba câu hỏi khác nhau. Không nên dùng một endpoint duy nhất để trả lời tất cả các câu hỏi này.

| Loại kiểm tra | Câu hỏi | Khi thất bại, nền tảng thường làm gì? |
|---|---|---|
| Startup probe | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Tiếp tục chờ và kiểm tra lại; nếu vượt ngưỡng thất bại, workload có thể bị restart |
| Readiness probe | Instance hiện có thể nhận lưu lượng mới không? | Ngừng gửi traffic tới instance đó; tiến trình vẫn tiếp tục chạy |
| Liveness probe | Tiến trình còn ở trạng thái có thể tự phục hồi và tiếp tục hoạt động không? | Khởi động lại container hoặc tiến trình theo chính sách của nền tảng |

**Startup** bảo vệ ứng dụng có thời gian khởi động dài hoặc không ổn định giữa các lần chạy. Khi startup probe chưa thành công, readiness và liveness probe thường chưa được thực hiện theo cấu hình startup gate của Kubernetes. Điều này tránh việc liveness đánh giá ứng dụng quá sớm.

**Readiness** điều khiển việc nhận traffic. Một instance chưa nạp xong cache hoặc tạm thời không thể phục vụ request có thể báo chưa sẵn sàng mà không cần restart. Khi điều kiện được khôi phục, instance có thể trở lại trạng thái sẵn sàng.

**Liveness** nhằm phát hiện tình trạng tiến trình bị kẹt hoặc không thể tự phục hồi, ví dụ event loop bị deadlock hoặc vòng xử lý chính ngừng tiến triển. Liveness không nên thất bại chỉ vì một dependency bên ngoài tạm thời chậm hoặc mất kết nối.

## 2. Vì sao health check quá nhạy tạo ra restart loop?

Một probe có thể thất bại vì nhiều lý do không đồng nghĩa với việc tiến trình đã hỏng:

- Ứng dụng chưa hoàn tất warm-up hoặc đang tải dữ liệu ban đầu.
- JVM, runtime hoặc framework cần thời gian JIT, nạp module và tạo connection pool.
- CPU hoặc I/O đang bận trong một giai đoạn ngắn.
- Probe timeout ngắn hơn độ trễ bình thường khi hệ thống chịu tải.
- Endpoint health phụ thuộc vào database, cache hoặc API bên ngoài đang chậm.
- Probe tạo request quá nặng, truy vấn sâu hoặc thực hiện thao tác có side effect.
- Nhiều replica chạy probe cùng lúc và tạo thêm tải lên chính ứng dụng.
- `failureThreshold` thấp khiến một vài lỗi thoáng qua bị xem là lỗi nghiêm trọng.

Khi liveness thất bại liên tiếp, nền tảng restart tiến trình. Restart lại kích hoạt warm-up, mở kết nối, tải cache và tạo tải ban đầu. Nếu dependency vẫn đang chậm, ứng dụng mới khởi động có thể tiếp tục thất bại trước khi hoàn tất warm-up. Vòng lặp cứ lặp lại và workload không bao giờ đạt trạng thái phục vụ ổn định.

```mermaid
flowchart TD
    A[Ung dung bat dau khoi dong] --> B[Warm-up va ket noi dependency]
    B --> C[Liveness probe chay qua som]
    C --> D[Probe timeout hoac that bai]
    D --> E[Nen tang restart tien trinh]
    E --> F[Warm-up lai va tao them tai]
    F --> G{Ung dung kip san sang?}
    G -->|Khong| C
    G -->|Co| H[Phuc vu binh thuong]
```

Restart loop không chỉ làm giảm availability của một replica. Nếu nhiều replica cùng bị restart, capacity của toàn dịch vụ có thể giảm mạnh. Các replica còn sống phải nhận thêm traffic, làm tăng latency và khiến probe của chúng cũng dễ thất bại hơn.

## 3. Đặt đúng trách nhiệm cho từng endpoint

Thiết kế endpoint rõ ràng giúp nền tảng đưa ra hành động phù hợp.

### Startup endpoint

Startup endpoint báo ứng dụng đã hoàn tất những bước bắt buộc để tiến trình có thể tiếp tục chạy. Các bước có thể gồm nạp cấu hình, khởi tạo cấu trúc dữ liệu trong bộ nhớ, nạp model hoặc hoàn thành warm-up cần thiết.

Endpoint này không nhất thiết phải kiểm tra mọi dependency bên ngoài. Nếu ứng dụng có thể khởi động và tiếp tục retry kết nối database mà không gây hại, việc database tạm thời không sẵn sàng không nên tự động khiến startup bị đánh giá thất bại vô hạn.

### Readiness endpoint

Readiness endpoint trả thành công khi instance có thể nhận loại traffic mà nó chịu trách nhiệm. Nếu service cần database để xử lý request đọc/ghi, readiness có thể xem xét trạng thái connection pool hoặc khả năng truy vấn nhẹ. Nếu một dependency không bắt buộc cho mọi request bị lỗi, readiness không nhất thiết phải đánh dấu toàn bộ service chưa sẵn sàng.

Readiness có thể phản ánh trạng thái như đang drain trước khi dừng, đang nạp cache hoặc đang tạm ngừng nhận công việc. Khi readiness thất bại, tiến trình vẫn sống và có thể tự phục hồi.

### Liveness endpoint

Liveness endpoint nên kiểm tra những điều kiện cốt lõi cho biết tiến trình còn có thể tiếp tục hoạt động. Ví dụ, event loop vẫn tiến triển, thread quan trọng không bị deadlock hoặc vòng xử lý chính vẫn phản hồi.

Liveness nên nhẹ, nhanh, ít phụ thuộc và không tạo side effect. Tránh thực hiện truy vấn database nặng, gọi API bên thứ ba, gửi message hoặc kiểm tra toàn bộ chuỗi dependency ở mỗi lần probe. Nếu database tạm thời ngừng hoạt động nhưng tiến trình vẫn có thể retry và phục hồi, restart toàn bộ service có thể làm tình hình tệ hơn.

## 4. Chọn timeout, chu kỳ và ngưỡng thất bại dựa trên dữ liệu

Các tham số probe cần được chọn theo thời gian khởi động và đặc tính vận hành đo được, không dựa vào một giá trị mặc định dùng cho mọi ứng dụng.

| Tham số | Ý nghĩa | Điều cần cân nhắc |
|---|---|---|
| Initial delay | Thời gian chờ trước lần kiểm tra đầu tiên trong cấu hình không dùng startup probe | Phải bao phủ giai đoạn khởi động dự kiến; startup probe thường phù hợp hơn khi thời gian khởi động biến động lớn |
| Period | Khoảng cách giữa các lần kiểm tra | Quá ngắn làm tăng tải và phản ứng với nhiễu; quá dài làm chậm phát hiện lỗi thật |
| Timeout | Thời gian tối đa chờ một lần probe | Cần lớn hơn độ trễ bình thường có biên an toàn, nhưng không quá dài khiến phát hiện lỗi bị trì hoãn |
| Failure threshold | Số lần thất bại liên tiếp trước khi đánh dấu không khỏe | Tăng ngưỡng giúp chịu lỗi thoáng qua, nhưng kéo dài thời gian phát hiện lỗi |
| Success threshold | Số lần thành công liên tiếp để xác nhận phục hồi trong những probe hỗ trợ tham số này | Hữu ích khi tránh bật traffic lại sau một kết quả thành công đơn lẻ không ổn định |
| Termination grace period | Thời gian tiến trình được phép dừng có trật tự trước khi bị kết thúc cưỡng bức | Cần đủ thời gian drain request, đóng kết nối và hoàn tất công việc được phép |

Ví dụ, nếu startup mất 45 đến 90 giây tùy lần chạy, đặt liveness bắt đầu sau 10 giây với timeout 1 giây và failure threshold 3 sẽ gần như bảo đảm restart trước khi ứng dụng khởi động xong. Có thể dùng startup probe với ngân sách đủ lớn để bảo vệ khoảng warm-up, sau đó mới kích hoạt readiness và liveness.

Không nên tăng mọi timeout hoặc threshold một cách tùy tiện. Ngưỡng quá rộng có thể giữ một tiến trình thực sự bị treo trong thời gian dài. Hãy đo phân phối thời gian khởi động, độ trễ endpoint, thời gian phục hồi và thời gian chịu tải; sau đó chọn ngân sách phát hiện lỗi phù hợp với yêu cầu dịch vụ.

## 5. Dùng startup probe để bảo vệ giai đoạn khởi động

Trong Kubernetes, startup probe được thiết kế để xử lý ứng dụng cần thời gian khởi động dài. Khi startup probe được cấu hình, kubelet chờ probe này thành công trước khi bắt đầu thực hiện liveness và readiness probe. Nếu startup probe thất bại liên tiếp vượt `failureThreshold`, container bị restart.

Ví dụ cấu hình minh họa:

```yaml
containers:
  - name: orders-api
    image: registry.example.com/orders-api:2.5.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
```

Trong ví dụ, startup probe kiểm tra mỗi 5 giây và cho phép tối đa 30 lần thất bại liên tiếp. Ngân sách khởi động xấp xỉ 150 giây theo chu kỳ kiểm tra, nhưng thời điểm thực tế còn phụ thuộc thời gian timeout và lịch thực hiện probe. Các con số chỉ để minh họa; cần thay bằng số đo của ứng dụng.

Startup probe không thay thế readiness hoặc liveness. Nó chỉ bảo vệ giai đoạn khởi động. Sau khi startup thành công, readiness vẫn quyết định instance có nhận traffic hay không, còn liveness tiếp tục phát hiện tình trạng tiến trình không thể tự phục hồi.

## 6. Tránh đưa dependency bên ngoài vào liveness

Một lỗi thiết kế phổ biến là `/health` thực hiện truy vấn database, gọi cache, message broker, identity provider và API bên ngoài rồi chỉ trả thành công khi tất cả đều phản hồi. Nếu endpoint đó được dùng làm liveness, sự cố của một dependency có thể khiến toàn bộ ứng dụng bị restart.

Hãy phân biệt:

- **Process health:** tiến trình có thể tiếp tục chạy và xử lý công việc hay không?
- **Dependency health:** các dịch vụ mà ứng dụng cần có đang hoạt động hay không?
- **Service readiness:** instance có thể phục vụ loại request dự kiến hay không?

Thông tin dependency có thể được cung cấp ở endpoint chẩn đoán riêng hoặc metric, nhưng không nên mặc định mọi dependency lỗi đều phải restart tiến trình. Ví dụ, nếu database mất kết nối trong 20 giây và connection pool có khả năng reconnect, liveness nên tiếp tục thành công trong khi readiness có thể tạm thời thất bại nếu ứng dụng không thể phục vụ request cần database.

Với dependency tùy chọn, readiness có thể vẫn thành công nếu chức năng cốt lõi còn hoạt động. Với dependency bắt buộc, readiness có thể thất bại để ngừng traffic, nhưng liveness vẫn thành công để tiến trình có cơ hội retry. Khi dependency phục hồi, readiness trở lại thành công và instance nhận traffic trở lại.

## 7. Giữ probe nhẹ và không tạo thêm tải

Probe được gọi lặp lại trên mọi replica. Một endpoint health quá nặng có thể trở thành nguồn tải đáng kể, đặc biệt khi có nhiều workload hoặc nhiều cluster.

Thiết kế probe nên tuân theo các nguyên tắc:

- Trả lời nhanh và có giới hạn thời gian rõ ràng.
- Không truy vấn dữ liệu lớn, quét bảng, gọi API bên ngoài hoặc thực hiện công việc có side effect.
- Tránh tạo kết nối mới tới dependency trong mỗi lần probe nếu có thể dùng trạng thái connection pool hoặc kiểm tra nội bộ nhẹ.
- Không ghi log một dòng ở mức thông tin cho mọi lần probe nếu tần suất cao; dùng metric hoặc log lấy mẫu khi phù hợp.
- Không để endpoint health chờ một lock hoặc thread pool đang có thể bị nghẽn bởi request nghiệp vụ.
- Tách đường xử lý health khỏi các tài nguyên có thể bị cạn kiệt bởi tải request, nếu kiến trúc cho phép.
- Bảo vệ endpoint chẩn đoán chi tiết; chỉ expose tối thiểu thông tin cần cho probe của nền tảng.

Probe không nên trả thành công giả khi tiến trình thực sự không thể hoạt động. Mục tiêu là phân biệt sự cố của tiến trình với sự cố tạm thời của dependency và tránh để bản thân phép đo làm tăng mức độ sự cố.

## 8. Xử lý shutdown và rollout để tránh restart không cần thiết

Restart loop cũng có thể xuất hiện khi tiến trình không được cấp đủ thời gian dừng hoặc bị probe đánh giá trong lúc đang drain. Khi nhận tín hiệu dừng, ứng dụng nên chuyển readiness sang thất bại để ngừng nhận traffic mới, sau đó hoàn tất request đang xử lý, đóng kết nối và thoát trong khoảng grace period.

Trình tự dừng thường là:

1. Nhận tín hiệu shutdown từ nền tảng.
2. Đánh dấu instance không còn sẵn sàng để nhận traffic mới.
3. Ngừng nhận request hoặc message mới.
4. Hoàn tất hoặc chuyển giao công việc đang xử lý trong giới hạn cho phép.
5. Đóng connection pool, listener và tài nguyên runtime.
6. Thoát trước khi hết termination grace period.

Nếu liveness tiếp tục thất bại trong giai đoạn shutdown, nền tảng có thể kết thúc tiến trình cưỡng bức trước khi công việc được hoàn tất. Ứng dụng và probe cần phân biệt trạng thái đang dừng với trạng thái bị treo.

Trong rolling update, cần đặt `maxUnavailable`, `maxSurge` hoặc cơ chế tương đương phù hợp với capacity. Nếu mọi replica bị thay thế quá nhanh hoặc readiness không được kiểm tra đúng, dịch vụ có thể mất toàn bộ năng lực phục vụ. Probe tốt phải hỗ trợ rollout tiến triển an toàn, không chỉ quyết định restart.

## 9. Đọc dấu hiệu restart loop và tìm nguyên nhân gốc

Khi workload restart liên tục, không nên chỉ tăng `failureThreshold` ngay lập tức. Trước tiên cần xác định tiến trình thoát do lỗi ứng dụng, bị OOMKilled, bị kết thúc bởi probe hay bị một cơ chế khác tác động.

Những dữ liệu cần kiểm tra:

- Số lần restart và thời điểm restart bắt đầu tăng.
- Exit code, termination reason và trạng thái lần chạy trước.
- Event của orchestrator, bao gồm thông báo probe thất bại và container bị kill.
- Log từ lần khởi động trước, không chỉ log của tiến trình hiện tại.
- Thời gian từ process start đến lần probe thất bại đầu tiên.
- CPU, memory, I/O, thread/worker pool và connection pool trong giai đoạn khởi động.
- Latency và availability của database, cache, queue hoặc API phụ thuộc.
- Sự khác biệt giữa instance lỗi và instance hoạt động bình thường.

Với Kubernetes, các lệnh đọc trạng thái thường dùng gồm:

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl get pod <pod-name> -n <namespace> -o wide
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

`--previous` giúp xem log của container đã kết thúc gần nhất. Event và `describe` có thể cho biết liveness/startup probe thất bại, OOMKilled hoặc lỗi khác. Lệnh chỉ mang tính minh họa; cần thay tên Pod và namespace bằng giá trị thực tế.

## 10. Điều chỉnh probe theo nguyên nhân, không che giấu lỗi

Sau khi xác định nguyên nhân, chọn thay đổi phù hợp:

| Nguyên nhân | Hướng xử lý |
|---|---|
| Warm-up dài hơn dự kiến | Thêm startup probe hoặc tăng startup budget dựa trên số đo |
| Endpoint health phản hồi chậm do truy vấn dependency | Tách endpoint; chuyển dependency check sang readiness hoặc telemetry phù hợp |
| Timeout thấp hơn latency bình thường | Đo latency phân vị và điều chỉnh timeout với biên an toàn |
| Lỗi thoáng qua gây fail liên tiếp | Điều chỉnh period/failure threshold hợp lý và tìm nguyên nhân lỗi thoáng qua |
| Thread/event loop bị kẹt thật | Sửa deadlock hoặc nghẽn tài nguyên; giữ liveness để phát hiện tình trạng không tự phục hồi |
| OOM hoặc thiếu CPU/memory | Điều chỉnh request/limit, profiling và giảm mức sử dụng tài nguyên; không chỉ tăng probe threshold |
| Dependency mất kết nối | Cải thiện retry/backoff, timeout và circuit breaker; tránh restart toàn bộ tiến trình |
| Shutdown không hoàn tất | Sửa graceful shutdown, readiness drain và termination grace period |

Tăng timeout hoặc threshold chỉ là một phần của điều chỉnh. Nếu ứng dụng bị deadlock, việc cho probe chờ lâu hơn chỉ trì hoãn phát hiện. Nếu memory leak gây OOM, startup probe dài hơn không xử lý nguyên nhân. Mọi thay đổi probe cần được xác minh trong điều kiện tải và khởi động gần với production.

## 11. Quan sát sức khỏe và cảnh báo sớm

Probe chỉ là một tín hiệu. Để biết ứng dụng có đang tiến gần tới restart loop hay không, cần kết hợp metric nền tảng và metric ứng dụng.

Những tín hiệu hữu ích:

- Restart count theo Pod/container và tốc độ tăng restart.
- Số lần startup/readiness/liveness probe thất bại.
- Thời gian từ process start tới startup success.
- Phân phối latency của endpoint health.
- Số replica ready so với desired replicas.
- OOMKilled, exit code và termination reason.
- CPU throttling, memory working set, file descriptor và thread count.
- Dependency connection error, retry rate và queue lag.
- Request error rate, latency và traffic bị chuyển khỏi instance.

Alert nên phát hiện xu hướng bất thường, chẳng hạn restart tăng nhanh, thời gian startup vượt ngân sách hoặc số replica ready thấp kéo dài. Tránh cảnh báo nghiêm trọng cho một probe thất bại đơn lẻ nếu nền tảng tự phục hồi và dịch vụ vẫn đáp ứng SLO.

## 12. Ví dụ: API cần warm-up và database tạm thời chậm

Giả sử `catalog-api` cần khoảng 70 giây để nạp chỉ mục vào bộ nhớ. Database đôi khi mất 15 giây để chấp nhận kết nối sau bảo trì. Cấu hình cũ dùng một `/health` endpoint gọi truy vấn database và được đặt làm liveness với timeout 1 giây, chu kỳ 5 giây và ngưỡng thất bại 3 lần.

Trong một lần khởi động, endpoint thất bại khi index chưa sẵn sàng hoặc database chưa nhận kết nối. Sau khoảng vài lần probe, orchestrator restart container. Ứng dụng lại phải nạp index từ đầu và tạo thêm kết nối tới database, khiến tình trạng kéo dài.

Thiết kế lại:

- `/health/startup` chỉ thành công sau khi cấu hình và index bắt buộc đã sẵn sàng.
- `/health/ready` kiểm tra instance có thể phục vụ request catalog; nếu database bắt buộc chưa kết nối được, readiness tạm thời thất bại.
- `/health/live` kiểm tra event loop và tiến trình chính còn phản hồi, không gọi database.
- Connection pool retry với backoff có giới hạn; lỗi dependency được ghi metric và log có kiểm soát.
- Startup budget được đặt dựa trên thời gian warm-up đo ở nhiều lần chạy, có tính đến tải và biến động môi trường.

Với thiết kế này, ứng dụng được phép hoàn tất warm-up, không nhận traffic trước khi sẵn sàng và không bị restart chỉ vì database chậm trong thời gian ngắn. Nếu event loop thật sự bị kẹt, liveness vẫn có thể phát hiện và yêu cầu restart.

## 13. Checklist thiết kế health check

Trước khi triển khai probe lên môi trường đích, hãy xác nhận:

- [ ] Startup, readiness và liveness có mục đích riêng, không dùng lẫn hành động của chúng.
- [ ] Startup budget bao phủ thời gian khởi động thực tế ở điều kiện tải và môi trường đại diện.
- [ ] Readiness phản ánh khả năng nhận traffic và có thể thất bại mà không restart tiến trình.
- [ ] Liveness chỉ kiểm tra tình trạng tiến trình không thể tự phục hồi.
- [ ] Liveness không phụ thuộc trực tiếp vào mọi database, cache hoặc API bên ngoài.
- [ ] Probe nhẹ, có timeout và không tạo side effect hoặc tải đáng kể.
- [ ] Period, timeout, failure threshold và success threshold được chọn từ dữ liệu đo.
- [ ] Graceful shutdown và termination grace period đủ để drain request/công việc hợp lệ.
- [ ] Có metric cho probe failure, restart count, startup duration và replica readiness.
- [ ] Đã thử nghiệm dependency chậm, CPU/memory pressure và rollout trong môi trường đại diện.
- [ ] Có hướng dẫn xem event, log trước đó và termination reason khi restart loop xảy ra.
- [ ] Thay đổi probe không chỉ che giấu lỗi ứng dụng hoặc thiếu tài nguyên.

## 14. Những sai lầm thường gặp

- **Dùng một endpoint cho cả readiness và liveness:** dependency chậm có thể làm tiến trình bị restart dù vẫn có thể tự phục hồi.
- **Đặt liveness chạy ngay khi process bắt đầu:** ứng dụng chưa warm-up xong đã bị kết luận không khỏe.
- **Đặt timeout quá ngắn:** dao động latency nhỏ cũng tạo probe failure liên tiếp.
- **Kiểm tra mọi dependency trong liveness:** một sự cố database có thể làm restart toàn bộ service và tăng tải lên database.
- **Probe thực hiện truy vấn nặng:** health check tự tạo thêm tải và làm tình trạng nghẽn nghiêm trọng hơn.
- **Tăng threshold mà không điều tra:** lỗi thật như deadlock hoặc OOM bị phát hiện muộn hơn.
- **Không quan sát log lần chạy trước:** bỏ lỡ nguyên nhân khiến container kết thúc.
- **Không phân biệt readiness với liveness khi shutdown:** instance đang drain có thể bị restart cưỡng bức.
- **Không thử nghiệm dưới tải:** cấu hình hoạt động trong development nhưng quá nhạy ở production.

Một hệ thống health check tốt phải cho nền tảng biết khi nào cần chờ, khi nào nên ngừng gửi traffic và khi nào thực sự cần restart. Khi mỗi probe được gắn đúng trách nhiệm, đặt ngưỡng theo dữ liệu và được quan sát liên tục, ứng dụng có thể vượt qua warm-up và lỗi phụ thuộc tạm thời mà không rơi vào vòng lặp khởi động lại, đồng thời vẫn phát hiện được tình trạng hỏng cần can thiệp.
