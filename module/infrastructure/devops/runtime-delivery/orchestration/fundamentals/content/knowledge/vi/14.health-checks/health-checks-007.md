# Xử lý ứng dụng khởi động chậm hoặc cần làm nóng bộ nhớ đệm

## Vì sao cần thiết kế health check cho giai đoạn khởi động?

Một container có thể đã được tạo nhưng ứng dụng bên trong vẫn chưa sẵn sàng phục vụ. Ứng dụng có thể cần nạp cấu hình, kết nối database, dựng chỉ mục, tải model, giải mã dữ liệu hoặc làm nóng cache. Nếu Service gửi yêu cầu tới Pod ngay khi container vừa chạy, người dùng có thể nhận lỗi hoặc độ trễ rất cao. Nếu liveness probe coi quá trình khởi động dài là lỗi, kubelet có thể liên tục restart container và khiến ứng dụng không bao giờ hoàn tất khởi động.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, health check là tín hiệu để Kubernetes phối hợp vòng đời workload. Người vận hành cần phân biệt ứng dụng đã khởi động, có thể nhận traffic và còn hoạt động bình thường. Ba trạng thái này liên quan nhưng không giống nhau:

- **Startup:** ứng dụng đã hoàn tất các bước khởi tạo cần thiết.
- **Readiness:** ứng dụng hiện có thể nhận và xử lý yêu cầu mới.
- **Liveness:** tiến trình còn hoạt động và không rơi vào trạng thái cần được khởi động lại.

Với ứng dụng khởi động chậm hoặc cần cache warmup, thiết kế đúng là cho ứng dụng đủ thời gian khởi động, giữ Pod khỏi Service endpoint cho tới khi có thể phục vụ và tránh restart chỉ vì một dependency hoặc cache chưa sẵn sàng.

## 1. Phân biệt container đã chạy và ứng dụng đã sẵn sàng

Kubernetes có thể tạo Pod, khởi chạy container và hiển thị trạng thái Running trong khi ứng dụng vẫn đang thực hiện công việc khởi tạo. Trạng thái Running chỉ cho biết container đang chạy; nó không chứng minh ứng dụng đã có thể xử lý request.

Ví dụ một API có các bước khởi động:

1. Tiến trình được tạo và đọc tham số.
2. Ứng dụng nạp cấu hình, chứng thư và schema.
3. Kết nối tới database hoặc message broker.
4. Tải danh mục dữ liệu vào bộ nhớ.
5. Tạo cache, chỉ mục hoặc cấu trúc tìm kiếm.
6. Mở chế độ nhận request bình thường.

Một số bước có thể chạy song song. Thời gian hoàn tất có thể thay đổi theo kích thước dữ liệu, tải của node, độ trễ mạng và trạng thái dependency. Vì vậy, một giá trị initialDelaySeconds cố định không phải lúc nào cũng phản ánh đúng thời gian khởi động thực tế.

Pod có thể ở các trạng thái sau:

| Trạng thái quan sát | Ý nghĩa |
|---|---|
| Pending | Pod chưa được gán node hoặc chưa hoàn tất chuẩn bị cần thiết |
| ContainerCreating | Kubelet đang chuẩn bị container, network hoặc volume |
| Running, Ready=false | Container đang chạy nhưng Pod chưa được xem là sẵn sàng |
| Running, Ready=true | Pod được xem là sẵn sàng theo các probe và readiness gates |
| CrashLoopBackOff | Container liên tục kết thúc và kubelet đang tăng thời gian chờ trước lần restart tiếp theo |

Ứng dụng khởi động chậm thường cần phân biệt rõ giai đoạn process boot với giai đoạn cache warmup. Nếu tiến trình chưa thể hoạt động cho tới khi hoàn tất warmup, warmup là một phần của startup. Nếu tiến trình đã hoạt động và có thể phục vụ một số chức năng trong lúc cache được nạp nền, warmup có thể được biểu diễn bằng readiness.

## 2. Startup probe, readiness probe và liveness probe

Kubernetes cung cấp ba loại probe có mục tiêu riêng:

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| **startupProbe** | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Khi số lần thất bại liên tiếp đạt failureThreshold, kubelet restart container |
| **readinessProbe** | Container có thể nhận traffic mới không? | Container/Pod bị đánh dấu chưa sẵn sàng; không restart chỉ vì readiness thất bại |
| **livenessProbe** | Container còn hoạt động đúng hay cần restart? | Kubelet restart container khi thất bại liên tiếp vượt ngưỡng |

Khi Pod khai báo startupProbe, kubelet chưa chạy liveness và readiness probe cho container đó cho tới khi startup probe thành công. Cơ chế này bảo vệ ứng dụng khởi động chậm khỏi bị liveness probe kết luận nhầm là bị treo.

Readiness và liveness có thể tiếp tục chạy độc lập sau khi startup probe thành công. Readiness có thể thất bại tạm thời trong lúc cache đang được làm nóng, còn liveness vẫn thành công vì tiến trình vẫn hoạt động bình thường.

### Chọn probe theo trạng thái thực tế

- Dùng startup probe để bảo vệ giai đoạn khởi tạo có thời gian dài hoặc khó dự đoán.
- Dùng readiness probe để giữ Pod khỏi luồng traffic khi cache, cấu hình hoặc thành phần bắt buộc chưa sẵn sàng.
- Dùng liveness probe để phát hiện tiến trình bị deadlock hoặc không còn khả năng tự phục hồi.

Không nên dùng liveness probe để kiểm tra mọi dependency bên ngoài. Nếu database tạm thời chậm và liveness thất bại, kubelet có thể restart đồng loạt các replica; việc tạo thêm kết nối và warmup có thể làm database quá tải hơn. Một dependency tạm thời lỗi thường nên ảnh hưởng readiness hoặc khả năng xử lý một chức năng cụ thể, không nhất thiết phải restart process.

## 3. Thiết kế startupProbe cho thời gian khởi động dài

Startup probe cho phép xác định một ngân sách thời gian khởi động đủ rộng. Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 30
~~~

Với chu kỳ 10 giây và 30 lần thất bại liên tiếp, ứng dụng có khoảng 5 phút để startup endpoint trả về thành công, chưa kể ảnh hưởng nhỏ của thời điểm probe đầu tiên và thời gian timeout từng lần. Đây là ngân sách xấp xỉ; cần đo trên workload thật và kiểm tra event từ kubelet.

Các trường thường dùng:

| Trường | Ý nghĩa | Cách cân nhắc |
|---|---|---|
| initialDelaySeconds | Thời gian chờ trước lần probe đầu | Dùng khi cần tránh probe quá sớm; không đặt quá dài nếu startup probe đã có ngân sách lớn |
| periodSeconds | Khoảng cách giữa các lần probe | Chu kỳ ngắn phát hiện nhanh hơn nhưng tạo thêm request health check |
| timeoutSeconds | Thời gian tối đa cho một lần probe | Phải lớn hơn thời gian phản hồi bình thường của health endpoint |
| failureThreshold | Số lần thất bại liên tiếp trước khi kết luận thất bại | Quyết định mức chịu đựng của giai đoạn startup |
| successThreshold | Số lần thành công liên tiếp để probe chuyển sang thành công | Với startup và liveness, giá trị phải là 1 |

Nếu startup probe có ngân sách quá ngắn, container có thể restart trước khi hoàn tất nạp dữ liệu. Nếu ngân sách quá dài, một ứng dụng thực sự bị treo có thể chiếm tài nguyên lâu trước khi bị restart. Hãy dựa trên phân bố thời gian khởi động ở tải thực tế, bao gồm trường hợp node bận hoặc dependency chậm.

Tránh cộng dồn một initialDelaySeconds rất dài với failureThreshold * periodSeconds rất lớn mà không tính tổng thời gian chờ. Khi đã dùng startup probe, thường có thể để initial delay nhỏ hoặc bằng 0 và điều khiển ngân sách bằng chu kỳ cùng failure threshold.

## 4. Readiness khi ứng dụng đang làm nóng cache

Cache warmup có thể diễn ra theo nhiều cách:

- Nạp toàn bộ dữ liệu cần thiết trước khi phục vụ request.
- Nạp một phần dữ liệu quan trọng trước, phần còn lại nạp nền.
- Nạp theo nhu cầu khi request đầu tiên truy cập từng key.
- Tải dữ liệu từ một cache dùng chung hoặc hệ thống bên ngoài.

Readiness nên phản ánh khả năng phục vụ theo mục tiêu của ứng dụng. Nếu cache là bắt buộc để đáp ứng SLA, Pod chỉ nên Ready khi các dữ liệu quan trọng đã có. Nếu cache chỉ tối ưu hiệu năng, ứng dụng có thể Ready sớm hơn và chấp nhận một giai đoạn cache miss có kiểm soát.

Ví dụ, ứng dụng tìm kiếm có thể chỉ đánh dấu Ready khi đã nạp chỉ mục tối thiểu cho các truy vấn phổ biến. Phần dữ liệu phụ có thể được nạp dần sau khi bắt đầu nhận traffic. Cách này rút ngắn thời gian đưa Pod vào phục vụ nhưng cần giới hạn độ trễ và tỷ lệ cache miss trong giai đoạn warmup.

### Tránh hai cực đoan

**Đánh dấu Ready quá sớm:** Service có thể gửi traffic tới Pod đang thiếu dữ liệu quan trọng. Request đầu tiên có thể gây cache miss hàng loạt, truy vấn database dồn dập hoặc trả kết quả chưa đầy đủ.

**Chờ toàn bộ cache mới Ready:** Nếu cache rất lớn và một phần dữ liệu ít được dùng, thời gian khởi động có thể kéo dài không cần thiết. Rollout hoặc scale-out sẽ chậm, đồng thời các replica cũ phải gánh traffic lâu hơn.

Nên xác định ngưỡng sẵn sàng dựa trên phần dữ liệu bắt buộc để phục vụ đúng hợp đồng ứng dụng. Có thể dùng số lượng partition đã nạp, tỷ lệ key quan trọng, trạng thái đồng bộ version hoặc một cờ warmup do ứng dụng quản lý.

## 5. Thiết kế các health endpoint

Ứng dụng nên cung cấp các endpoint có ngữ nghĩa riêng, thay vì dùng một endpoint duy nhất cho cả startup, readiness và liveness.

| Endpoint minh họa | Thành công khi | Không nên kiểm tra |
|---|---|---|
| /health/startup | Các bước khởi tạo cốt lõi đã hoàn tất, process có thể chuyển sang giai đoạn vận hành | Toàn bộ dependency tùy chọn hoặc mọi cache ít quan trọng |
| /health/ready | Instance có thể nhận request theo tiêu chí nghiệp vụ; cache quan trọng đã đủ nóng | Chỉ kiểm tra process tồn tại hoặc cổng đã mở |
| /health/live | Event loop/worker chính còn tiến triển, process không bị deadlock | Database, API ngoài hoặc cache warmup có thể phục hồi độc lập |

Health endpoint nên nhẹ, có thời gian phản hồi ổn định và không tạo tải đáng kể. Không nên thực hiện một truy vấn database nặng, quét toàn bộ cache hoặc gọi nhiều API bên ngoài trong mỗi lần probe.

Nếu endpoint readiness phụ thuộc một dịch vụ bên ngoài, hãy cân nhắc hậu quả khi dịch vụ đó gián đoạn. Nếu mọi replica cùng chuyển NotReady, Service có thể không còn backend. Chỉ đưa dependency vào readiness khi ứng dụng thực sự không thể xử lý chức năng chính nếu thiếu dependency đó.

Endpoint health không nên trả về thông tin nhạy cảm như connection string, token, stack trace hoặc trạng thái nội bộ chi tiết. Kubelet chỉ cần biết probe thành công hay thất bại; thông tin chẩn đoán chi tiết nên nằm trong log/metric có kiểm soát.

## 6. Ví dụ Deployment cho ứng dụng cần warmup cache

Giả sử ứng dụng catalog cần khoảng 2-4 phút để nạp cấu hình và dựng cache ban đầu. Sau bước bootstrap, ứng dụng tiếp tục làm nóng các key phổ biến trong nền. Nó chỉ sẵn sàng nhận traffic khi cache quan trọng đã đạt ngưỡng.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 900
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: example/catalog:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1536Mi
~~~

Ý nghĩa của cấu hình:

1. Startup probe cho ứng dụng khoảng 5 phút để hoàn tất bootstrap. Trong thời gian này, readiness và liveness chưa được thực thi.
2. Sau khi startup thành công, readiness kiểm tra cache quan trọng đã đủ nóng chưa. Hai lần thành công liên tiếp giúp tránh chuyển Ready do một lần kiểm tra nhất thời.
3. Liveness chỉ kiểm tra process có còn hoạt động; cache chưa đủ nóng không làm process bị restart.
4. minReadySeconds: 10 yêu cầu Pod giữ trạng thái Ready trong khoảng thời gian đó trước khi được Deployment tính là Available.
5. maxUnavailable: 0 giúp rollout giữ các replica cũ trong khi replica mới khởi động và đạt readiness, nếu cluster có đủ tài nguyên cho surge Pod.
6. progressDeadlineSeconds: 900 đặt giới hạn theo dõi tiến độ rollout dài hơn ngân sách khởi động dự kiến. Nếu vượt quá, Deployment được đánh dấu không tiến triển; Kubernetes không tự động rollback chỉ vì điều kiện này.
7. Requests được tính để có đủ CPU và memory cho giai đoạn warmup, vốn có thể tiêu thụ nhiều tài nguyên hơn trạng thái ổn định.

Các endpoint trong ví dụ là do ứng dụng tự triển khai. Cần đo thời gian thực tế để chọn probe threshold, rollout deadline và tài nguyên phù hợp. Không sao chép các con số này cho mọi workload.

## 7. Khi nào cache warmup là một phần của startup?

Có hai mô hình thường gặp.

### Warmup bắt buộc trước khi process phục vụ

Ứng dụng không thể xử lý đúng bất kỳ request nào cho tới khi cache hoặc index hoàn tất. Trong trường hợp này:

- Startup endpoint chỉ trả thành công sau khi warmup bắt buộc hoàn tất.
- Startup probe được cấp ngân sách đủ dài.
- Readiness probe có thể kiểm tra thêm điều kiện phục vụ sau startup.
- Liveness chỉ kiểm tra khả năng sống của process sau khi startup hoàn tất.

Nếu warmup thất bại do dữ liệu sai hoặc cấu hình không hợp lệ, ứng dụng nên ghi log rõ nguyên nhân và có chính sách kết thúc hoặc báo trạng thái phù hợp. Không nên để startup probe thất bại lặp lại vô hạn mà không có dấu hiệu chẩn đoán.

### Warmup chạy nền sau bootstrap

Ứng dụng đã có thể phục vụ một số request, nhưng cache quan trọng vẫn đang được nạp. Trong trường hợp này:

- Startup endpoint trả thành công khi process và cấu trúc cơ bản đã sẵn sàng chạy.
- Readiness endpoint giữ NotReady cho tới khi cache đạt ngưỡng phục vụ.
- Liveness tiếp tục thành công nếu process vẫn tiến triển bình thường.
- Ứng dụng có thể giới hạn concurrency hoặc ưu tiên warmup để không cạnh tranh quá mức với request.

Mô hình này giúp phân biệt một process đã khởi động với một instance đã đủ chất lượng để nhận traffic.

## 8. Lựa chọn chiến lược warmup cache

| Chiến lược | Cách hoạt động | Phù hợp khi | Rủi ro cần quản lý |
|---|---|---|---|
| Eager warmup | Nạp toàn bộ dữ liệu trước khi Ready | Dataset vừa phải, mọi key đều quan trọng | Khởi động lâu, tốn CPU/memory và băng thông |
| Critical-set warmup | Nạp tập dữ liệu quan trọng trước, phần còn lại chạy nền | Có thể xác định key/partition thiết yếu | Cần định nghĩa ngưỡng Ready rõ ràng |
| Lazy loading | Nạp khi request truy cập key chưa có | Dataset lớn, phân bố truy cập không đồng đều | Cache miss đầu tiên gây latency spike |
| Shared cache | Nhiều replica dùng cache ngoài process | Cache lớn hoặc cần chia sẻ dữ liệu giữa replica | Dependency ngoài, network latency và quyền truy cập |
| Snapshot/precomputed cache | Khởi tạo từ snapshot hoặc artifact đã chuẩn bị | Dữ liệu thay đổi theo phiên bản và có thể tạo trước | Snapshot cũ, tương thích version và quy trình cập nhật |

Không có chiến lược duy nhất phù hợp mọi workload. Hãy đo thời gian warmup, tỷ lệ cache hit, độ trễ request và mức tiêu thụ tài nguyên. Với critical-set warmup, readiness có thể dựa trên trạng thái nạp các partition hoặc nhóm key quan trọng thay vì đợi toàn bộ dataset.

### Tránh warmup đồng loạt gây quá tải dependency

Khi rollout nhiều replica hoặc autoscaler tăng nhanh số Pod, mỗi Pod mới có thể đồng thời tải cùng một lượng dữ liệu. Điều này tạo ra một đợt truy vấn database hoặc object storage tăng đột biến.

Có thể giảm tải bằng:

- Giới hạn concurrency và tốc độ warmup trên mỗi Pod.
- Dùng jitter hoặc hàng đợi để phân tán thời điểm nạp dữ liệu.
- Tái sử dụng shared cache hoặc snapshot khi phù hợp.
- Giới hạn tốc độ scale-out hoặc rollout surge.
- Dùng backoff khi dependency trả lỗi hoặc quá tải.
- Đảm bảo warmup có thể chạy lại an toàn và không tạo side effect trùng lặp.

Readiness nên giữ Pod khỏi nhận traffic khi warmup chưa đạt ngưỡng, nhưng không nên dùng probe để tạo tải warmup. Warmup là công việc của ứng dụng hoặc controller; probe chỉ quan sát trạng thái.

## 9. Vai trò của init container và giới hạn của nó

Init container chạy hoàn tất trước khi container ứng dụng bắt đầu. Nó phù hợp với các bước chuẩn bị tuần tự như kiểm tra cấu hình, tạo file, tải artifact vào shared volume hoặc chờ một dependency theo chính sách có giới hạn.

Ví dụ:

~~~yaml
spec:
  initContainers:
    - name: prepare-index
      image: example/catalog-tools:v1
      command:
        - sh
        - -c
        - /opt/tools/prepare-index --output /work/index
      volumeMounts:
        - name: work
          mountPath: /work
  containers:
    - name: app
      image: example/catalog:v2
      volumeMounts:
        - name: work
          mountPath: /var/lib/catalog
  volumes:
    - name: work
      emptyDir: {}
~~~

Ví dụ này tạo dữ liệu index trong emptyDir để container ứng dụng sử dụng. Init container và app container chia sẻ volume, nhưng không chia sẻ process hoặc memory heap.

Một init container không thể trực tiếp làm nóng cache nằm trong bộ nhớ riêng của process ứng dụng, vì init container kết thúc trước khi app container chạy và mỗi container có process/memory riêng. Nếu cache là dữ liệu trong RAM của ứng dụng, chính ứng dụng phải nạp cache trong giai đoạn startup hoặc warmup nền. Init container chỉ phù hợp khi dữ liệu warmup có thể được tạo thành file trong volume dùng chung hoặc được nạp vào một cache service bên ngoài.

Nếu nhiều Pod chạy cùng init job để nạp một shared cache, cần idempotency, khóa hoặc cơ chế phối hợp để tránh tất cả Pod cùng tải lại dữ liệu lớn.

## 10. Ảnh hưởng tới Rolling Update và StatefulSet

Trong Deployment RollingUpdate, readiness quyết định khi nào replica mới được xem là sẵn sàng để controller tiếp tục giảm replica cũ. Nếu cache warmup mất nhiều phút, rollout cũng có thể kéo dài tương ứng.

Một số trường cần cân nhắc:

- maxSurge: số Pod bổ sung trong rollout. Surge cao có thể tăng tốc rollout nhưng tạo nhiều warmup đồng thời.
- maxUnavailable: số Pod tối đa có thể không sẵn sàng trong rollout. Giá trị 0 giúp giữ replica cũ nhưng cần đủ tài nguyên cho Pod mới.
- minReadySeconds: khoảng thời gian Pod phải duy trì Ready trước khi được tính là Available.
- progressDeadlineSeconds: thời gian Deployment chờ tiến triển; khi vượt ngưỡng, rollout được đánh dấu ProgressDeadlineExceeded nhưng không tự động rollback.

Với StatefulSet dùng OrderedReady (mặc định), việc tạo Pod theo thứ tự có thể chờ Pod trước đó Ready. Nếu mỗi replica phải warmup lâu, scale-up tuần tự sẽ mất nhiều thời gian. StatefulSet podManagementPolicy: Parallel có thể tạo hoặc xóa Pod song song trong một số thao tác, nhưng không thay đổi yêu cầu dữ liệu và readiness của từng replica; chỉ dùng khi ứng dụng chịu được thứ tự khởi động khác.

Không nên tăng maxSurge hoặc chuyển sang tạo Pod song song nếu database, registry hay cache backend không chịu được số lượt warmup tăng cùng lúc.

## 11. Tác động tới autoscaling và tài nguyên

Cache warmup có thể làm CPU và memory của Pod tăng cao hơn trạng thái bình thường. Nếu requests quá thấp, scheduler có thể đặt nhiều Pod lên node không đủ tài nguyên thực tế; nếu requests quá cao, Pod mới có thể Pending dù node còn mức sử dụng tức thời thấp.

Khi dùng Horizontal Pod Autoscaler:

- Tính cả tài nguyên trong giai đoạn startup và warmup khi chọn requests.
- Tránh để warmup của nhiều replica tạo đợt tải lớn lên database hoặc cache backend.
- Theo dõi số Pod Ready cùng số Pod desired, không chỉ tổng số Pod Running.
- Kiểm tra hành vi HPA trong lúc Pod mới chưa sẵn sàng và khi metrics khởi động chưa ổn định.
- Cân nhắc stabilization window và scale behavior để giảm dao động khi tải thay đổi nhanh.

HPA dựa trên metrics và cấu hình scaling; nó không đảm bảo replica mới lập tức phục vụ traffic. Nếu thời gian warmup dài, cần theo dõi khoảng cách giữa desired replicas và available replicas để phát hiện capacity chưa được đưa vào sử dụng.

## 12. Chẩn đoán ứng dụng khởi động chậm hoặc không Ready

Bắt đầu bằng việc xem trạng thái Pod, probe và sự kiện:

~~~bash
# Xem Pod, node và trạng thái Ready
kubectl get pods -n store -o wide

# Xem probe, condition và Events
kubectl describe pod <pod-name> -n store

# Xem log container hiện tại
kubectl logs <pod-name> -n store -c app --since=15m

# Nếu container đã restart, xem log lần trước
kubectl logs <pod-name> -n store -c app --previous

# Theo dõi rollout
kubectl rollout status deployment/catalog -n store
kubectl describe deployment catalog -n store

# Xem ReplicaSet và sự kiện namespace
kubectl get replicasets -n store
kubectl get events -n store --sort-by=.lastTimestamp
~~~

Các dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Startup probe failed | Ngân sách startup quá ngắn, endpoint chưa mở hoặc bootstrap bị lỗi | Đo thời gian startup, xem log và kiểm tra endpoint startup |
| CrashLoopBackOff trong lúc warmup | Liveness chạy quá sớm hoặc startup probe không đủ ngân sách | Thêm/điều chỉnh startup probe; kiểm tra nguyên nhân restart |
| Pod Running nhưng Ready=false | Cache chưa đạt ngưỡng hoặc readiness endpoint thất bại | Kiểm tra warmup progress, key/partition quan trọng và log |
| Pod mới lâu được đưa vào Service | Readiness chưa thành công hoặc selector/endpoint có vấn đề | Kiểm tra Pod conditions, Service selector và EndpointSlice |
| Rollout đứng ở một replica mới | Pod mới không Ready, thiếu tài nguyên hoặc startup quá lâu | Kiểm tra probe, events, requests, surge capacity và progress deadline |
| Warmup làm database quá tải | Nhiều replica tải dữ liệu cùng lúc hoặc thiếu giới hạn concurrency | Giới hạn warmup, jitter, cache dùng chung và kiểm soát scale |
| Liveness restart liên tục khi dependency lỗi | Liveness phụ thuộc database/API ngoài | Chỉ kiểm tra sức khỏe process; dùng readiness cho dependency thiết yếu |
| Pod mới khởi động chậm hơn khi node bận | Requests thấp hoặc node bị tranh chấp CPU/memory | Đo peak warmup và điều chỉnh requests/limits, capacity |

### Phân biệt lỗi probe với lỗi ứng dụng

Probe thất bại là triệu chứng. Cần kiểm tra endpoint trả mã gì, thời gian phản hồi, port, path, scheme và trạng thái ứng dụng. Nếu endpoint trả lỗi vì cache chưa đủ nóng theo thiết kế, readiness đang hoạt động đúng. Nếu startup endpoint không bao giờ thành công do ứng dụng không thể kết nối dependency bắt buộc, cần xem log và retry policy thay vì chỉ tăng failure threshold.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách thiết kế tốt hơn |
|---|---|---|
| Dùng liveness cho toàn bộ health check | Dependency chậm khiến container restart liên tục | Tách startup, readiness và liveness theo ngữ nghĩa |
| Readiness trả thành công ngay khi port mở | Pod nhận traffic khi cache hoặc dữ liệu quan trọng chưa sẵn sàng | Kiểm tra điều kiện phục vụ thực tế |
| Startup probe có ngân sách quá ngắn | Container bị restart trước khi bootstrap hoàn tất | Đo thời gian startup và đặt budget phù hợp |
| Startup probe có budget quá dài mà không có quan sát | Process treo chiếm tài nguyên lâu | Theo dõi startup duration, log và cảnh báo |
| Health endpoint truy vấn dependency nặng | Probe tự tạo thêm tải và làm hệ thống chậm hơn | Dùng trạng thái nội bộ nhẹ, cache kết quả kiểm tra khi phù hợp |
| Chờ toàn bộ cache không cần thiết | Rollout và scale-out kéo dài | Xác định critical set và warmup nền |
| Dùng init container để nạp RAM của app | Dữ liệu biến mất khi init container kết thúc | Nạp trong process app hoặc dùng shared volume/external cache |
| Tăng maxSurge không tính tải warmup | Dependency bị quá tải khi rollout | Giới hạn surge và warmup concurrency |
| Chỉ theo dõi Running | Không phát hiện replica chưa nhận traffic | Theo dõi Ready, Available, startup duration và endpoint count |

## 14. Các chỉ số nên quan sát

Để đánh giá chất lượng startup và warmup, nên theo dõi:

- Thời gian từ container start tới startup probe success.
- Thời gian từ startup success tới readiness success.
- Số lần startup probe hoặc liveness probe thất bại.
- Số Pod Running, Ready và Available theo Deployment.
- Tiến độ warmup: số partition/key đã nạp, phần trăm dữ liệu quan trọng hoặc cache version.
- Cache hit ratio, miss rate và latency trong giai đoạn sau rollout.
- CPU, memory, network và I/O trong warmup so với trạng thái ổn định.
- Tải phát sinh lên database, object storage hoặc cache backend.

Nên phân biệt startup duration với warmup duration. Nếu startup duration tăng, có thể do image, bootstrap, node resource hoặc dependency. Nếu startup ổn định nhưng warmup duration tăng, cần xem nguồn dữ liệu, concurrency, cache backend và kích thước dataset.

## 15. Tự kiểm tra mức độ hiểu

1. Container Running có đồng nghĩa ứng dụng Ready không? **Không.** Process có thể đang khởi tạo hoặc warmup; readiness mới phản ánh khả năng nhận traffic.
2. Startup probe thành công thì readiness và liveness bắt đầu chạy khi nào? **Sau khi startup probe thành công, kubelet bắt đầu thực hiện các probe còn lại theo cấu hình.**
3. Readiness probe thất bại có làm container restart không? **Không.** Pod bị đánh dấu chưa sẵn sàng; liveness hoặc startup probe mới có thể dẫn tới restart.
4. Vì sao không nên kiểm tra database liên tục trong liveness probe? **Database chậm có thể làm nhiều container restart đồng thời, tăng tải và kéo dài sự cố.**
5. Nếu cache warmup chạy nền sau bootstrap, nên dùng probe nào để giữ Pod khỏi traffic? **Readiness probe; startup probe chỉ bảo vệ giai đoạn bootstrap, còn liveness kiểm tra process.**
6. Init container có thể làm nóng trực tiếp heap memory của ứng dụng không? **Không.** Init container và app container có process/memory riêng; chỉ có thể chia sẻ dữ liệu qua volume hoặc hệ thống bên ngoài.
7. Vì sao maxSurge cao có thể gây quá tải khi rollout? **Nhiều Pod mới có thể warmup đồng thời và cùng truy cập database/cache backend.**

Ứng dụng khởi động chậm cần một ngân sách startup đủ rộng để tránh restart nhầm. Cache warmup cần được biểu diễn theo khả năng phục vụ: nếu là bước bắt buộc trước khi chạy, đưa nó vào giai đoạn startup; nếu chạy nền sau bootstrap, dùng readiness để giữ Pod khỏi traffic cho tới khi đạt ngưỡng. Liveness nên kiểm tra sức khỏe của process, không biến mọi sự cố dependency thành restart. Kết hợp probe đúng ngữ nghĩa với tài nguyên, rollout, autoscaling và quan sát warmup giúp workload được đưa vào phục vụ có kiểm soát.
