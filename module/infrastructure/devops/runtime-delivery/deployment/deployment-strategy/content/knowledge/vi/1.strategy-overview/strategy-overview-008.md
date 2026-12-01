# Điều kiện tiên quyết và lộ trình học cách lựa chọn chiến lược triển khai

## 1. Bài toán cần giải quyết

Trong hệ thống chạy trên Kubernetes hoặc cloud, triển khai một phiên bản mới không chỉ là thay container image. Nhóm vận hành còn phải quyết định **khi nào phiên bản mới nhận lưu lượng, bao nhiêu người dùng chịu ảnh hưởng nếu có lỗi, cần thêm bao nhiêu tài nguyên, và có thể quay lại phiên bản cũ bằng cách nào**.

Bài học thuộc chương **Tổng quan chiến lược** này là bản đồ học tập để lựa chọn và thực hành bốn chiến lược: **Recreate, Rolling Update, Blue-Green và Canary**. Trọng tâm là đánh đổi giữa **downtime**, **tài nguyên** và **mức rủi ro**, sau đó kiểm chứng lựa chọn bằng chuyển lưu lượng, health check, quan sát bản phát hành, tương thích dữ liệu và rollback.

Sau bài học, người học cần có khả năng:

1. Nêu được điều kiện kỹ thuật và vận hành cần chuẩn bị trước khi triển khai.
2. Giải thích vì sao cùng một ứng dụng có thể phù hợp với các chiến lược khác nhau theo SLO, tài nguyên và khả năng điều phối lưu lượng.
3. Thực hành lần lượt bốn chiến lược trên môi trường thử nghiệm có khả năng đo lỗi, độ trễ và thời gian gián đoạn.
4. Viết được phương án phát hành và rollback có tiêu chí **tiếp tục, tạm dừng hoặc dừng triển khai** dựa trên dữ liệu đo được.

**Phân biệt:** *deployment* là đưa phiên bản mới vào môi trường chạy; *release* là cho người dùng sử dụng chức năng mới; *traffic shifting* là điều chỉnh lưu lượng giữa các phiên bản. Ba hoạt động có thể diễn ra ở những thời điểm khác nhau. Ví dụ, Blue-Green có thể triển khai bản green xong nhưng chưa chuyển lưu lượng; Canary có thể chỉ cấp 5% lưu lượng cho phiên bản mới.

## 2. Các điều kiện tiên quyết

### 2.1. Kiến thức nền cần có

| Nhóm kiến thức | Cần hiểu trước khi học chiến lược | Cách tự kiểm tra |
|---|---|---|
| Quy trình phát hành | Image/tag hoặc digest, artifact có thể tái sử dụng, cấu hình theo môi trường, CI/CD | Xác định chính xác phiên bản nào đang chạy và triển khai lại được phiên bản trước |
| Kubernetes cơ bản | Pod, Deployment, ReplicaSet, Service, selector, Ingress/Gateway, namespace | Trình bày được đường đi từ client đến Pod qua Service và các thành phần điều phối |
| Khả dụng và dung lượng | Replica, resource requests/limits, quota, autoscaling, SLO và khoảng gián đoạn có thể chấp nhận | Ước lượng được hệ thống có đủ chỗ chạy thêm Pod trong lúc cập nhật hay không |
| Kiểm tra sức khỏe | Startup, readiness và liveness probe; xử lý tín hiệu dừng và kết nối đang thực hiện | Chứng minh được Pod chưa sẵn sàng không nhận lưu lượng mới qua Service |
| Quan sát hệ thống | Logs, metrics, traces, dashboard, cảnh báo, nhãn phiên bản phát hành | So sánh error rate, latency và saturation giữa bản cũ và bản mới |
| Dữ liệu và phụ thuộc | Migration cơ sở dữ liệu, API/event contract, session, cache, hàng đợi | Giải thích được hai phiên bản có thể cùng truy cập một schema an toàn như thế nào |
| Ứng phó sự cố | Rollback image/Deployment, đổi tuyến lưu lượng, kiểm thử phục hồi | Viết được thao tác quay lại và cách xác nhận dịch vụ đã ổn định |

Người mới có thể thực hành ở một cụm Kubernetes thử nghiệm hoặc môi trường cloud tương đương. **Không cần hệ thống production**, nhưng cần quyền tạo/sửa Deployment và Service trong namespace riêng, một ứng dụng demo có endpoint sức khỏe, một công cụ tạo request, và cách ghi nhận số lượng lỗi hoặc độ trễ.

### 2.2. Sáu điều kiện bắt buộc phải trả lời cho mỗi lần phát hành

**(1) Giới hạn downtime.** Có chấp nhận gián đoạn theo lịch hay không? Nếu không, đường đi từ client đến các replica còn hoạt động phải được duy trì trong suốt chuyển đổi. SLO là mục tiêu cần đo; một cấu hình được gọi là “zero downtime” không tự bảo đảm mọi request đều thành công.

**(2) Dung lượng dự phòng.** Khi giữ bản cũ và khởi động bản mới cùng lúc, CPU, RAM, số node, quota và giới hạn kết nối có đủ không? Rolling Update thường cần một phần dung lượng tăng thêm; Blue-Green có thể cần gần gấp đôi tầng ứng dụng trong thời gian chuyển đổi; Canary cần đủ công suất cho cả nhóm ổn định và nhóm thử nghiệm.

**(3) Khả năng điều phối lưu lượng.** Hệ thống có thể thay Service selector hoặc backend của load balancer không? Có hỗ trợ chia tỷ trọng theo phần trăm, cookie, header hoặc người dùng không? **Kubernetes Deployment mặc định chỉ quản lý vòng đời Pod**; muốn chia lưu lượng chính xác cho Canary thường cần Ingress/controller, Gateway API, service mesh hoặc dịch vụ load balancer hỗ trợ tính năng đó.

**(4) Chất lượng tín hiệu sức khỏe.** Readiness phải phản ánh khả năng phục vụ request thật, không chỉ việc tiến trình còn sống. Startup probe giúp tránh đánh giá quá sớm lúc ứng dụng khởi động; liveness probe dùng khi cần phát hiện tiến trình mắc kẹt, không thay thế readiness. Cần hỗ trợ graceful shutdown và thoát các kết nối đang xử lý.

**(5) Quan sát và tiêu chí dừng.** Phải nhận biết được phiên bản, tỷ lệ lỗi, latency (ví dụ p95), lưu lượng, tài nguyên và chỉ số nghiệp vụ bị ảnh hưởng. Ngưỡng cảnh báo cần thống nhất trước khi đổi lưu lượng; không nên nhìn vài request thành công rồi kết luận Canary an toàn.

**(6) Tính tương thích và đường quay lại.** Bản cũ và bản mới có cùng đọc/ghi dữ liệu, gọi API và xử lý event an toàn không? Ảnh container cũ có còn truy cập được không? Quay lại bản mã **không đồng nghĩa** đảo ngược được giao dịch đã ghi, migration đã chạy hay thông điệp đã phát.

### 2.3. Checklist trước khi bắt đầu lab

- [ ] Có namespace thử nghiệm và quyền truy cập bằng kubectl hoặc công cụ cloud tương đương.
- [ ] Có hai image/version phân biệt được ở response và logs, tốt nhất tham chiếu bằng digest hoặc tag bất biến.
- [ ] Có ít nhất một đường truy cập ứng dụng và công cụ gửi request liên tục để nhìn thấy lỗi khi chuyển đổi.
- [ ] Có readiness probe thực sự kiểm tra khả năng nhận request; có kế hoạch shutdown và drain kết nối.
- [ ] Có dashboard hoặc tập lệnh đo request thành công/thất bại, p95 latency và số Pod Ready.
- [ ] Có lệnh khôi phục phiên bản cũ, định nghĩa ngưỡng dừng thử nghiệm và phân công người quyết định.
- [ ] Có kịch bản dữ liệu thử nghiệm để kiểm tra khi hai phiên bản chạy song song.

Nếu chưa hoàn thành các mục về **readiness, quan sát và rollback**, hãy bổ sung trước khi luyện Blue-Green hoặc Canary; nếu thiếu khả năng chia lưu lượng, vẫn có thể học Recreate, Rolling Update và Blue-Green bằng Service selector.

## 3. Bản đồ đánh đổi giữa bốn chiến lược

| Chiến lược | Downtime kỳ vọng | Tài nguyên đồng thời | Phạm vi ảnh hưởng khi bản mới lỗi | Điều kiện nổi bật và rollback |
|---|---|---|---|---|
| **Recreate** | Thường có gián đoạn: dừng bản cũ rồi mới chạy bản mới | Thấp, thường không phải duy trì cả hai bản | Toàn bộ dịch vụ khi cắt sang bản mới | Dễ hiểu, phù hợp khi chấp nhận downtime hoặc không thể chạy song song; rollback phải khởi động lại bản cũ và có thể tiếp tục gián đoạn |
| **Rolling Update** | Có thể gần như không gián đoạn nếu đủ replica, capacity, readiness và drain | Tăng theo cấu hình surge trong thời gian cập nhật | Tăng dần theo số Pod mới; hai phiên bản tồn tại tạm thời | Có sẵn với Deployment; dùng rollout history/undo, nhưng phải bảo đảm tương thích khi chạy hỗn hợp |
| **Blue-Green** | Có thể chuyển đổi rất nhanh, nhưng không bảo đảm mọi kết nối không gián đoạn | Hai môi trường/nhóm phiên bản cùng tồn tại, thường tốn đáng kể tài nguyên | Một lần chuyển tuyến có thể tác động phần lớn hoặc toàn bộ người dùng | Cần nhóm green được kiểm tra sẵn và cơ chế đổi tuyến; quay lại blue nhanh khi blue còn khỏe và dữ liệu tương thích |
| **Canary** | Có thể gần như không gián đoạn khi có tuyến stable phục vụ | Thêm một phần năng lực cho bản canary, tăng theo tỷ lệ được cấp | Bắt đầu ở nhóm lưu lượng nhỏ, tăng dần nếu đạt tiêu chí | Cần điều phối lưu lượng và telemetry theo phiên bản; rollback ưu tiên rút lưu lượng khỏi canary |

Các ô trong bảng là **đặc điểm thông thường, không phải cam kết tuyệt đối**. Downtime thực tế còn phụ thuộc thời gian khởi động, kết nối dài, DNS/cache, phiên làm việc, dependency và tài nguyên. Blue-Green giảm thời gian cutover nhưng có thể tạo “bước nhảy” rủi ro lớn; Canary giảm phạm vi tiếp xúc ban đầu nhưng đòi hỏi hệ thống đo và quyết định tốt hơn.

### 3.1. Cách ra quyết định theo thứ tự

1. **Đặt các ràng buộc cứng:** khoảng downtime tối đa, RTO kỳ vọng, dung lượng khả dụng, yêu cầu kiểm soát rủi ro và các thay đổi dữ liệu.
2. **Loại chiến lược không khả thi:** không thể đồng thời chạy hai bản thì không chọn Blue-Green; không có cơ chế điều phối tỷ trọng và đo theo phiên bản thì chưa thể dùng Canary có kiểm soát.
3. **Chọn mức độ giảm rủi ro:** nếu downtime được phép và ưu tiên đơn giản, xem xét Recreate; nếu cần duy trì dịch vụ với ít tài nguyên thêm, ưu tiên Rolling Update; nếu cần một môi trường được kiểm tra trước và đổi tuyến nhanh, cân nhắc Blue-Green; nếu cần mở rộng tiếp xúc theo từng bước và đủ dữ liệu đánh giá, cân nhắc Canary.
4. **Kiểm tra tương thích:** mọi phiên bản cùng tồn tại hoặc có thể được phục hồi phải hoạt động được với schema/API/event hiện tại; nếu không, phải tách migration thành các giai đoạn tương thích.
5. **Thiết kế ngưỡng dừng và rollback trước khi phát hành:** xác định số mẫu/thời gian quan sát tối thiểu, ngưỡng lỗi, người quyết định và thao tác phục hồi.
6. **Thử trong môi trường gần production:** tạo lỗi có chủ đích, đo độ gián đoạn và thời gian hồi phục, sau đó mới chấp nhận chiến lược.

~~~mermaid
flowchart TD
    A["Đã rõ downtime, capacity, dữ liệu và rollback?"] -->|Chưa| P["Hoàn thiện điều kiện tiên quyết"]
    A -->|Rồi| B{"Cho phép gián đoạn có kiểm soát?"}
    B -->|"Có, ưu tiên đơn giản"| R["Xem xét Recreate"]
    B -->|Không| C{"Có định tuyến giữa các bản?"}
    C -->|"Không có chia tỷ trọng"| U["Xem xét Rolling Update"]
    C -->|"Có"| D{"Cần thử với nhóm nhỏ và đo đủ tín hiệu?"}
    D -->|Có| K["Xem xét Canary"]
    D -->|"Không, ưu tiên đổi tuyến nguyên nhóm"| G["Xem xét Blue-Green"]
    R --> V["Thẩm định health, dữ liệu, tải và rollback"]
    U --> V
    K --> V
    G --> V
~~~

Sơ đồ chỉ là điểm khởi đầu để đặt câu hỏi, **không thay thế kiểm chứng tính khả thi**. Chẳng hạn, Rolling Update vẫn cần đủ replica và readiness để hạn chế downtime; Blue-Green vẫn cần kiểm tra sức khỏe, quan sát và dữ liệu tương thích.

## 4. Lộ trình thực hành tăng dần

Nên dùng **cùng một ứng dụng demo** cho mọi chặng để phép so sánh có ý nghĩa. Ví dụ, dịch vụ **catalog** có hai phiên bản: v1 trả về thông tin phiên bản trong response, v2 thêm một trường dữ liệu hoặc thay đổi cách xử lý. Client gửi tải đều đặn; mỗi lần triển khai ghi lại request thất bại, p95 latency, số Pod Ready, thời gian phục hồi và resource usage.

| Chặng | Mục tiêu học tập | Sản phẩm phải nộp | Tiêu chí chuyển chặng |
|---|---|---|---|
| **0. Đo baseline** | Xác định đường đi request, probes, dung lượng, SLO và điều kiện rollback | Sơ đồ lưu lượng, bảng baseline và kịch bản lỗi | Đọc được chỉ số của riêng v1; khôi phục được v1 |
| **1. Recreate** | Nhìn thấy khoảng trống giữa dừng bản cũ và Ready bản mới | Log thời điểm downtime, bài đo request lỗi | Giải thích được vì sao lỗi xảy ra và cách phục hồi |
| **2. Rolling Update** | Điều chỉnh replica, surge, unavailable, readiness và theo dõi rollout | Manifest, timeline Pod và kết quả rollback | Duy trì được dịch vụ theo tiêu chí lab; chứng minh hai bản có lúc chạy đồng thời |
| **3. Blue-Green** | Chuẩn bị bản mới độc lập, smoke test, đổi tuyến và quay lại | Hai nhóm Pod, Service selector trước/sau, runbook | Chuyển tuyến và trả về blue có bằng chứng trạng thái |
| **4. Canary** | Cấp 5% → 25% → 50% → 100% lưu lượng theo điều kiện đạt | Cấu hình routing, biểu đồ theo phiên bản và nhật ký quyết định | Dừng tăng tỷ trọng và rút canary khi ngưỡng lỗi bị vượt |
| **5. Quyết định tổng hợp** | Chọn chiến lược cho tình huống kinh doanh có dữ liệu và phụ thuộc thật | Phiếu lựa chọn chiến lược, sơ đồ dữ liệu, kế hoạch rollback | Bảo vệ được lựa chọn bằng ràng buộc và kết quả thử nghiệm |

### Chặng 0: Dựng phép đo và thử rollback cơ bản

Tạo một Deployment và Service cho catalog v1, khởi tạo nhiều replica khi muốn kiểm thử không gián đoạn. Gắn nhãn phiên bản vào logs/metrics hoặc response. Gửi request liên tục từ ngoài Pod và ghi lại thành công, HTTP 5xx, timeout cùng p95 latency. Quan sát Pod Ready/NotReady và thời gian startup.

Trước khi tăng độ phức tạp, cố tình dùng một image không hoạt động hoặc cấu hình readiness trả lỗi. Kiểm tra xem có cảnh báo, bản lỗi có được đưa vào Service hay không và thao tác phục hồi có đưa hệ thống về trạng thái ổn định không. Kết quả chặng 0 chính là **đường cơ sở** để so sánh ba chặng sau.

### Chặng 1: Recreate — học về downtime rõ ràng

Đổi chiến lược Deployment sang Recreate:

~~~yaml
spec:
  strategy:
    type: Recreate
~~~

Phát hành v2 khi client liên tục gọi API; đo khoảng thời gian không còn endpoint Ready để nhận request. So sánh thời gian shutdown, khởi động Pod, readiness và số request lỗi. Khi cố tình đưa v2 hỏng vào, thử khôi phục v1 và đo thời gian phục hồi.

**Câu hỏi phải trả lời:** Khoảng gián đoạn này có nằm trong cửa sổ bảo trì được phép không? Recreate có phù hợp nếu ứng dụng chỉ cho phép một phiên bản hoạt động vì khóa độc quyền hoặc không tương thích chạy song song không? Nếu đây là ứng dụng đối ngoại cần phục vụ liên tục, bằng chứng nào khiến nhóm loại phương án này?

### Chặng 2: Rolling Update — học cách duy trì năng lực phục vụ

Với ứng dụng stateless có đủ capacity, thử Deployment gồm bốn replica. Đoạn cấu hình minh họa phần cần chú ý:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 4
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
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: registry.example.com/catalog:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
~~~

Ví dụ giả định image demo thực sự có endpoint **/readyz** trên cổng 8080, Service trỏ tới Pod có nhãn **app: catalog**, và cụm có chỗ chạy thêm một Pod. **maxSurge: 1** cho phép tối đa một Pod vượt số replica mong muốn trong quá trình cập nhật; **maxUnavailable: 0** yêu cầu giữ số replica khả dụng ở mức mong muốn theo trạng thái Kubernetes, nhưng không bảo đảm mọi request bên ngoài đều thành công.

~~~bash
kubectl apply -f catalog-deployment.yaml
kubectl rollout status deployment/catalog
kubectl set image deployment/catalog app=registry.example.com/catalog:2.0.0
kubectl rollout status deployment/catalog
kubectl get pods -l app=catalog -w

# Khi phát hành lỗi và còn revision trước:
kubectl rollout undo deployment/catalog
kubectl rollout status deployment/catalog
~~~

Chạy lại với một readiness probe chậm hoặc sai, và quan sát rollout tiến triển/chững lại như thế nào. Đánh giá các kết nối đang xử lý khi Pod nhận tín hiệu dừng: ứng dụng cần ngừng nhận công việc mới và hoàn tất công việc hiện có trong giới hạn shutdown. Nếu capacity thiếu, Pod mới có thể Pending và rollout không đạt mục tiêu. Rollback code vẫn phải xét dữ liệu đã được v2 ghi.

### Chặng 3: Blue-Green — học cách tách chuẩn bị khỏi chuyển tuyến

Tạo hai Deployment độc lập:

- **Blue:** catalog v1, nhãn **app: catalog, track: blue**, đang phục vụ người dùng.
- **Green:** catalog v2, nhãn **app: catalog, track: green**, được kiểm thử trực tiếp qua một Service/đường truy cập thử nghiệm riêng trước khi mở cho người dùng.

Service phục vụ chính trước cutover có thể là:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  selector:
    app: catalog
    track: blue
  ports:
    - port: 80
      targetPort: 8080
~~~

Sau khi green Ready, đủ sức chịu tải và đạt smoke test, đổi **track: blue** thành **track: green** trong selector của Service rồi đo sự thay đổi backend, lỗi kết nối và độ trễ. Giữ blue còn khỏe trong cửa sổ rollback; nếu green lỗi, đổi selector trở về blue và xác nhận request đã phục hồi.

Phép đổi selector chỉ bắt đầu quá trình cập nhật tuyến/endpoints qua control plane; các proxy, kết nối đang mở và bộ nhớ đệm có thể cần thời gian hội tụ. Đừng giả định tất cả client được chuyển tại cùng một mili giây. Kiểm tra riêng phiên đăng nhập, kết nối WebSocket, tác vụ nền và các thành phần dùng chung như database.

### Chặng 4: Canary — học cách tăng dần phạm vi tiếp xúc

Chuẩn bị hai backend **catalog-stable** và **catalog-canary**. Nếu cụm có Gateway API cùng controller hỗ trợ HTTPRoute và một Gateway tên **public-gateway** đã cấu hình, có thể dùng ví dụ sau để gửi phần lớn lưu lượng tới stable:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
spec:
  parentRefs:
    - name: public-gateway
  rules:
    - backendRefs:
        - name: catalog-stable
          port: 80
          weight: 95
        - name: catalog-canary
          port: 80
          weight: 5
~~~

Đây là cấu hình minh họa, **không chạy được nếu cluster chưa cài Gateway API CRD/controller tương thích hoặc chưa tạo các backend Service/Gateway**. Tỷ trọng cấu hình là mục tiêu phân phối tổng thể, không có nghĩa cứ 20 request thì chắc chắn đúng 1 request tới canary.

Thực hiện chu trình **5% → quan sát → 25% → quan sát → 50% → quan sát → 100%**. Mỗi lần tăng tỷ trọng phải đạt thời gian và lượng request quan sát tối thiểu đã đặt trước, có đối chứng stable và đủ khả năng phát hiện lỗi. Đối với thao tác thanh toán hoặc ghi dữ liệu rủi ro cao, không nên chỉ dựa vào HTTP 200: phải kiểm tra các chỉ số nghiệp vụ và tính nhất quán của giao dịch.

Ví dụ về *release gate* trong lab (ngưỡng minh họa, cần hiệu chỉnh theo baseline và số mẫu):

| Tín hiệu | Điều kiện tiếp tục | Khi vi phạm |
|---|---|---|
| Readiness và saturation | Pod canary Ready, không thiếu capacity, không có xu hướng quá tải | Dừng tăng lưu lượng, điều tra tài nguyên/probe |
| Lỗi ứng dụng | Error rate canary không vượt ngưỡng SLO hoặc mức chênh cho phép so với stable | Chuyển tỷ trọng canary về 0, kiểm tra logs/traces |
| Độ trễ | p95 canary nằm trong giới hạn đã thống nhất khi so với stable | Tạm dừng, tìm bottleneck; rollback nếu tiếp tục xấu |
| Chỉ số nghiệp vụ | Không tăng giao dịch thất bại, lỗi ghi dữ liệu hoặc thất bại tích hợp | Dừng phát hành, xử lý các tác động đã xảy ra |
| Độ tin cậy của mẫu | Đủ lượng request và thời gian quan sát ở từng mức tỷ trọng | Tiếp tục quan sát, chưa kết luận an toàn |

Thử cố tình gây lỗi chỉ ở v2; xác nhận cảnh báo và routing có thể chuyển canary về 0. **Rút lưu lượng** là bước đầu của rollback Canary; sau đó còn phải xử lý request còn chạy, dữ liệu đã được ghi và nguyên nhân lỗi. Nếu phần trăm routing không được hỗ trợ, không nên dùng tỷ lệ replica làm bằng chứng cho phân phối lưu lượng chính xác.

### Chặng 5: Dữ liệu tương thích, sự cố và quyết định cuối

Thử tình huống v2 cần thêm trường **preferred_currency** vào bảng khách hàng. Một trình tự an toàn hơn cho Rolling, Blue-Green và Canary là:

1. **Expand:** thêm cột nullable hoặc cấu trúc mới theo cách v1 vẫn hoạt động; kiểm tra giới hạn schema, index và hiệu năng migration.
2. **Chuyển tiếp:** phát hành code có thể đọc dữ liệu cũ và mới; khi cần, ghi tương thích hai định dạng, thiết kế thao tác ghi idempotent và backfill có kiểm soát.
3. **Cutover:** chuyển lưu lượng hoặc tăng tỷ trọng sang v2, kiểm tra dữ liệu thực tế qua nhiều phiên bản cùng tồn tại.
4. **Contract:** chỉ xóa cột, định dạng hoặc API cũ sau khi hết cửa sổ rollback và mọi consumer đã chuyển xong.

Nếu đã xóa cột mà v1 còn phụ thuộc, đổi Service về blue hoặc undo Deployment **không thể bảo đảm phục hồi**. Vì thế rollback code, khôi phục dữ liệu và forward-fix cần kế hoạch riêng; không tự chạy migration đảo ngược có nguy cơ làm mất dữ liệu production.

Trong bài thực hành tổng hợp, giảng viên/người học đưa vào một lỗi có chủ đích ở v2: tăng 5xx, làm readiness fail, chậm truy cập database hoặc thay đổi API không tương thích. Người học phải phát hiện qua tín hiệu, dừng phát hành, khôi phục phục vụ và ghi hậu kiểm gồm thời điểm phát hiện, thời điểm xử lý, mức ảnh hưởng, giới hạn của rollback và biện pháp phòng ngừa.

## 5. Bài tập lựa chọn theo bối cảnh

Hãy lập luận trước khi nhìn gợi ý. Mỗi tình huống có thể có nhiều phương án chấp nhận được nếu nêu đủ giả định.

| Tình huống | Ràng buộc quyết định | Phương án khởi đầu để xem xét | Điều phải xác minh |
|---|---|---|---|
| Công cụ quản trị nội bộ có lịch bảo trì rõ ràng | Chấp nhận downtime, ít tài nguyên dự phòng | **Recreate** | Thời gian khởi động và thời gian quay lại nằm trong cửa sổ bảo trì |
| API stateless luôn có nhiều replica | Cần hạn chế downtime, cluster chỉ dư một phần công suất | **Rolling Update** | Đủ Ready replica, surge capacity, graceful shutdown, tương thích hai bản |
| Dịch vụ đối ngoại có thể dựng hai nhóm song song | Muốn kiểm thử đầy đủ bản mới trước khi đổi tuyến một lượt | **Blue-Green** | Năng lực chạy hai nhóm, cập nhật tuyến, dữ liệu chung và đường quay lại blue |
| API có mức rủi ro thay đổi cao, có hệ thống đo theo phiên bản | Muốn phát hiện lỗi khi ít người dùng chịu ảnh hưởng | **Canary** | Chia lưu lượng được, số mẫu đủ, chỉ số nghiệp vụ và ngưỡng dừng có hiệu lực |

Ví dụ, với API thanh toán có rủi ro cao, **Canary** có thể thích hợp khi dữ liệu tương thích, lưu lượng đủ để phát hiện lỗi và có cách rút tuyến nhanh. Nếu chưa có telemetry đáng tin hoặc thay đổi liên quan giao dịch không thể đảo ngược, việc gọi triển khai đó là Canary không tự làm nó an toàn. Có thể kết hợp Blue-Green để chuẩn bị hai nhóm rồi Canary để tăng dần lưu lượng, nhưng điều đó tăng yêu cầu điều phối và tài nguyên.

### Mẫu phiếu quyết định chiến lược

Điền phiếu này cho **một** dịch vụ cụ thể:

| Trường cần điền | Câu hỏi cần trả lời bằng chứng |
|---|---|
| Ứng dụng và mức quan trọng | Dịch vụ phục vụ ai? Lỗi ảnh hưởng đến chức năng/giao dịch nào? |
| Mục tiêu khả dụng | Downtime được phép, SLO, thời gian phát hiện và thời gian phục hồi là bao nhiêu? |
| Năng lực vận hành | Hiện có mấy replica? Dư bao nhiêu CPU/RAM? Có quota, autoscaling hay giới hạn chi phí nào? |
| Khả năng chuyển lưu lượng | Có Service/Ingress/Gateway/load balancer nào? Chia tỷ trọng hoặc chuyển theo nhóm được không? |
| Dữ liệu và phụ thuộc | v1 và v2 có thể đồng thời đọc/ghi không? Có schema, event, cache, session hay tác vụ nền cần điều chỉnh? |
| Bằng chứng quan sát | Xem error rate, p95, saturation và chỉ số nghiệp vụ ở đâu? Phân biệt các phiên bản như thế nào? |
| Chiến lược chọn và phương án loại | Vì sao chọn? Hai phương án gần nhất không thỏa ràng buộc nào? |
| Runbook phát hành | Kiểm tra trước, trình tự chuyển đổi, người chịu trách nhiệm, các mốc quan sát và tiêu chí tăng/giữ/giảm |
| Runbook phục hồi | Tác nhân kích hoạt, thao tác revert traffic/image, xác nhận hồi phục và xử lý dữ liệu đã thay đổi |
| Kết quả diễn tập | Timeline phát hành, số request lỗi, thời gian downtime, hiệu suất và bài học sau lỗi có chủ đích |

## 6. Tự đánh giá sau lộ trình

Một bài thực hành chỉ coi là đạt khi **chứng minh bằng quan sát**, không chỉ triển khai được manifest.

- **Kiến thức:** giải thích rõ trade-off downtime, tài nguyên, mức ảnh hưởng lỗi và tốc độ rollback của cả bốn chiến lược.
- **Kỹ thuật:** thực hiện ít nhất một lần đổi phiên bản và một lần rollback trên Kubernetes hoặc cloud; phân biệt readiness với liveness và hiểu vai trò traffic controller.
- **Quan sát:** trình bày được biểu đồ hoặc log về lượng request lỗi, p95 latency, số Pod Ready và đường đi của lưu lượng trước/trong/sau triển khai.
- **An toàn dữ liệu:** chỉ ra khi nào hai version phải cùng chạy, rủi ro migration phá tương thích và cách dùng expand–migrate–contract.
- **Ra quyết định:** bảo vệ được chiến lược đã chọn bằng các ràng buộc cụ thể; nêu ngưỡng dừng, thời gian đánh giá, người chịu trách nhiệm và trường hợp phải đổi phương án.

**Sai lầm cần tránh:** coi Rolling Update mặc nhiên không downtime; coi Blue-Green chuyển tuyến tức thời với mọi client; gọi việc tăng số Pod canary là chia lưu lượng chính xác; tăng Canary khi chưa đủ dữ liệu; hoặc cho rằng rollback image cũng hoàn tác thay đổi cơ sở dữ liệu.

Kết quả học tập cuối cùng là một **phiếu lựa chọn chiến lược có bằng chứng đo, thử lỗi và kế hoạch khôi phục**. Khi điều kiện hạ tầng hoặc yêu cầu kinh doanh thay đổi, người học có thể dùng lại phiếu để đánh giá Recreate, Rolling Update, Blue-Green và Canary mà không phụ thuộc vào tên gọi chiến lược.
