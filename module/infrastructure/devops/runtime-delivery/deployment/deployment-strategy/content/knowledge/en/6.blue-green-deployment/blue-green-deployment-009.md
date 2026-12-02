# Xác định thời gian giữ môi trường cũ trước khi thu hồi tài nguyên

> **Phạm vi bài học:** Triển khai Blue-Green trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học giúp xác định thời điểm an toàn để giữ, thu nhỏ hoặc thu hồi môi trường Blue sau khi Green nhận traffic. Trọng tâm là thời hạn rollback, cửa sổ quan sát, drain kết nối, tương thích dữ liệu, tác vụ nền, chi phí tài nguyên và bằng chứng cần có trước khi giải phóng môi trường cũ trên Kubernetes hoặc cloud.

## 1. Vì sao không nên thu hồi Blue ngay sau khi chuyển traffic?

Trong Blue-Green, hai môi trường được duy trì song song. Blue là phiên bản đang phục vụ trước release; Green là phiên bản mới được dựng và kiểm tra riêng. Khi Green đạt điều kiện, lớp định tuyến chuyển request mới từ Blue sang Green.

Việc chuyển route thành công chỉ xác nhận điểm đến mới đã được thay đổi. Nó chưa chứng minh mọi request, kết nối dài, job nền, message hoặc tác vụ nghiệp vụ đã rời Blue; cũng chưa chứng minh Green đã ổn định qua các chu kỳ tải và nghiệp vụ quan trọng.

Ví dụ dịch vụ checkout chuyển từ Blue v1 sang Green v2:

~~~text
Trước chuyển đổi:
Client ──> Gateway / Service ──> Blue v1 (3 Pod)
                                Green v2 (3 Pod, kiểm tra riêng)

Ngay sau khi chuyển:
Client ──> Gateway / Service ──> Green v2 (3 Pod)
                                Blue v1 (3 Pod, giữ để rollback)

Sau khi drain:
Client ──> Gateway / Service ──> Green v2
                                Blue v1 (không còn request mới,
                                         đã hết kết nối/job cần giữ)

Sau thời hạn rollback và đủ điều kiện:
Client ──> Gateway / Service ──> Green v2
                                Blue v1 (được scale down hoặc thu hồi)
~~~

Nếu xóa Blue quá sớm, một lỗi chỉ xuất hiện sau peak traffic, batch job, đối soát hoặc một chu kỳ nghiệp vụ có thể khiến nhóm không còn đường quay lại nhanh. Nếu giữ Blue vô thời hạn, tổ chức phải trả thêm chi phí compute, IP, load balancer, cache, storage, license và vận hành hai môi trường.

Bài toán là chọn **thời gian giữ đủ dài để phát hiện và xử lý lỗi**, đồng thời xác định **các điều kiện kỹ thuật và dữ liệu** cần đạt trước khi giải phóng tài nguyên.

## 2. Phân biệt bốn khoảng thời gian thường bị nhầm lẫn

Không nên dùng một con số duy nhất cho mọi hoạt động sau chuyển đổi. Có ít nhất bốn khoảng thời gian khác nhau:

| Khoảng thời gian | Bắt đầu và kết thúc | Mục đích |
| --- | --- | --- |
| **Traffic switch / propagation** | Từ lúc đổi route đến khi thành phần định tuyến và client áp dụng thay đổi | Xác minh request mới đi đến Green, hiểu độ trễ đồng bộ và kết nối cũ |
| **Drain window** | Từ lúc Blue ngừng nhận request mới đến khi request/kết nối/job cần thiết đã hoàn tất hoặc được bàn giao | Đảm bảo không cắt ngang công việc đang chạy |
| **Soak / observation window** | Sau khi Green nhận traffic, trong thời gian theo dõi metric và nghiệp vụ | Phát hiện lỗi runtime, tải thực, dữ liệu hoặc chu kỳ nghiệp vụ |
| **Rollback retention window** | Khoảng thời gian Blue và các artifact/cấu hình liên quan phải còn khả dụng để quay lại | Duy trì phương án phục hồi khi lỗi xuất hiện muộn |

Các khoảng này có thể chồng lấp nhưng không thay thế nhau. Ví dụ, drain Blue có thể hoàn thành trong vài phút, soak có thể kéo dài vài giờ, còn rollback retention có thể phải kéo dài qua một chu kỳ batch hoặc đối soát.

Cũng cần phân biệt **giữ môi trường Blue** với **giữ artifact và bằng chứng release**. Sau khi xóa Pod hoặc VM Blue, nhóm vẫn nên giữ image digest, manifest, cấu hình đã version hóa, log, trace, migration record và release metadata theo chính sách lưu trữ. Giữ image không đồng nghĩa với có thể rollback nhanh nếu không còn capacity, secret, network hoặc cấu hình cần thiết để dựng lại môi trường.

## 3. Mô hình giữ Blue sau khi chuyển Green

Có thể chia giai đoạn sau chuyển đổi thành các mức vận hành:

~~~text
                    CHUYỂN TRAFFIC
                          |
                          v
             Green nhận traffic mục tiêu
                          |
                          v
                 GIAI ĐOẠN WARM
        Blue vẫn chạy, Ready, đã rời public route
                          |
                 đủ điều kiện drain
                          v
                 GIAI ĐOẠN DRAINED
        Không request mới; kết nối/job đã kết thúc
                          |
                qua soak + guardrail
                          v
                 GIAI ĐOẠN COLD
        Blue scale down, artifact/config vẫn giữ
                          |
              hết rollback retention window
                          v
                 DECOMMISSION
        Thu hồi compute/network/storage theo kế hoạch
~~~

### 3.1. Warm standby — giữ Blue nóng

Blue vẫn chạy với đủ replica cần thiết, health check đạt và có thể nhận traffic nhanh nếu cần rollback.

**Ưu điểm:**

- Thời gian quay lại nhanh vì không cần khởi động lại toàn bộ môi trường.
- Có thể chuyển route về Blue sau khi xác nhận tương thích dữ liệu.
- Dễ kiểm tra Blue còn khỏe và có đủ capacity.
- Phù hợp dịch vụ có RTO rollback ngắn hoặc mức độ quan trọng cao.

**Chi phí và hạn chế:**

- Tiếp tục trả compute, memory, network và một phần chi phí phụ trợ.
- Cần tránh Blue tiếp tục chạy worker hoặc scheduler gây side effect.
- Blue vẫn có thể trở nên lỗi thời về cấu hình, certificate hoặc dependency nếu giữ quá lâu mà không kiểm tra.

Warm không có nghĩa là Blue tiếp tục xử lý nghiệp vụ. Một số thành phần có thể phải tắt job nền, consumer hoặc ghi dữ liệu trong khi vẫn giữ API Pod sẵn sàng để rollback. Cần thiết kế riêng cho từng loại workload.

### 3.2. Cold standby — scale down nhưng giữ khả năng dựng lại

Blue được scale về 0 hoặc dừng VM/instance sau khi đã drain. Artifact, manifest, cấu hình và dữ liệu cần thiết vẫn được lưu để có thể khởi tạo lại.

**Ưu điểm:**

- Giảm chi phí compute trong thời gian chờ.
- Giảm rủi ro hai phiên bản cùng chạy job hoặc xử lý side effect.
- Vẫn có thể phục hồi nếu artifact và môi trường phụ thuộc còn sẵn sàng.

**Chi phí và hạn chế:**

- Rollback lâu hơn vì phải cấp tài nguyên, schedule, pull image, khởi động và chờ readiness.
- Node/cluster có thể không còn capacity khi cần scale lại.
- Certificate, secret, IP hoặc dependency có thể đã thay đổi.
- Không phù hợp nếu RTO yêu cầu chuyển route gần như tức thời.

Cold standby cần được thử nghiệm phục hồi định kỳ. Một Deployment scale về 0 nhưng chưa từng được dựng lại trong môi trường hiện tại không phải bằng chứng đủ mạnh rằng rollback sẽ thành công.

### 3.3. Decommission — thu hồi hoàn toàn

Sau khi hết thời hạn rollback và đạt các gate, nhóm xóa Deployment/VM Blue, network rule, load balancer target, cache, storage tạm hoặc tài nguyên liên quan theo kế hoạch.

Trước khi xóa phải xác nhận:

- Blue không còn nhận request, kết nối, queue message hoặc job cần thiết.
- Không có cron, worker, scheduler hay webhook nào còn trỏ tới Blue.
- Không còn consumer/producer hoặc integration phụ thuộc vào hostname, IP hay certificate của Blue.
- Dữ liệu cần giữ đã được đồng bộ, sao lưu hoặc lưu ở hệ thống chính thức.
- Artifact, manifest, config, image digest và release record đã được lưu.
- Người sở hữu dịch vụ chấp thuận kết thúc đường rollback nhanh.
- Có phương án phục hồi khác được xác nhận nếu sự cố xuất hiện sau khi Blue bị xóa.

## 4. Xác định thời gian giữ Blue theo rủi ro

Không có một thời gian giữ Blue đúng cho mọi dịch vụ. Mốc 15 phút, 1 giờ, 24 giờ hay 7 ngày đều chỉ có ý nghĩa khi gắn với tải, chu kỳ nghiệp vụ, thời gian phát hiện lỗi và RTO của hệ thống.

### 4.1. Những yếu tố quyết định

**Mức độ quan trọng của dịch vụ**

- Dịch vụ thanh toán, đặt hàng, xác thực hoặc dữ liệu lõi thường cần khả năng rollback nhanh và thời gian quan sát kỹ.
- Dịch vụ nội bộ ít người dùng có thể chấp nhận thời gian phục hồi dài hơn nếu downtime được phê duyệt.
- Hệ thống có tác động tài chính hoặc dữ liệu không thể đảo ngược cần giữ phương án phục hồi tương ứng với rủi ro nghiệp vụ.

**Thời gian phát hiện lỗi**

Một lỗi có thể chỉ xuất hiện khi đạt tải cao, khi một tenant đặc biệt sử dụng tính năng mới, khi cache hết hạn hoặc khi một batch job chạy. Thời gian giữ cần bao phủ khoảng thời gian có khả năng phát hiện các lỗi quan trọng đó.

**Chu kỳ nghiệp vụ**

- Dịch vụ có traffic liên tục: cần đủ request và peak period đại diện.
- Dịch vụ chạy batch theo giờ: cần quan sát ít nhất một chu kỳ batch liên quan.
- Dịch vụ đối soát cuối ngày: cần chờ kết quả đối soát.
- Hệ thống theo tuần/tháng: có thể cần một gate bổ sung hoặc giữ rollback lâu hơn.
- Consumer xử lý message chậm: cần chờ queue backlog và retry window đạt điều kiện.

**Khả năng tương thích dữ liệu**

Nếu Green ghi dữ liệu mà Blue không đọc được, giữ Blue nóng cũng không tạo ra rollback an toàn. Thời gian giữ chỉ có giá trị khi khả năng quay lại đã được chứng minh hoặc có chiến lược forward fix/restore được chấp thuận.

**RTO và chi phí**

Nếu RTO yêu cầu phục hồi trong vài phút, warm standby có thể cần được giữ đủ capacity. Nếu RTO cho phép hàng giờ, cold standby có thể phù hợp hơn. Quyết định cần tính cả thời gian phát hiện, phê duyệt, khởi động, readiness, chuyển route và xác minh nghiệp vụ.

### 4.2. Cách xây dựng thời hạn

Có thể dùng mô hình sau để lập kế hoạch:

```
Thời hạn giữ Blue tối thiểu =
max(
  thời gian quan sát cần thiết,
  chu kỳ nghiệp vụ quan trọng cần kiểm chứng,
  thời gian phát hiện lỗi muộn đã biết,
  thời hạn rollback được service owner phê duyệt
)
```

Sau đó xác định mức giữ tài nguyên (warm hay cold) theo RTO và chi phí.

Đây là mô hình ra quyết định, không phải công thức toán học tự động. Ví dụ, nếu soak cần 2 giờ nhưng batch đối soát chỉ chạy cuối ngày, hoàn thành 2 giờ soak không đủ để kết luận release đã qua chu kỳ nghiệp vụ quan trọng. Có thể giữ Blue warm qua thời điểm đối soát, hoặc dùng một gate sau batch trong khi đã giảm bớt tài nguyên Blue theo phương án phục hồi được phê duyệt.

### 4.3. Ví dụ chính sách theo loại dịch vụ

| Loại dịch vụ | Cửa sổ quan sát gợi ý để lập kế hoạch | Cách giữ Blue có thể cân nhắc | Điều kiện trước decommission |
| --- | --- | --- | --- |
| API stateless, traffic đều | Bao phủ peak và đủ request đại diện | Warm ngắn, sau đó cold | SLI ổn định, không lỗi theo version, rollback cold đã thử |
| Checkout/thanh toán | Bao phủ peak, luồng giao dịch và đối soát liên quan | Warm theo mức RTO | Giao dịch đúng, đối soát đạt, dữ liệu tương thích |
| Worker/queue consumer | Qua backlog, retry và ít nhất chu kỳ xử lý liên quan | Giữ image/config; tắt worker Blue nếu không cần | Queue lag bình thường, không message lỗi hoặc side effect chưa xử lý |
| Batch theo ngày | Qua ít nhất một chu kỳ batch quan trọng | Có thể cold compute nhưng giữ artifact và dữ liệu phục hồi | Batch hoàn tất, đối chiếu kết quả và xác nhận owner |
| Hệ thống ít quan trọng, có maintenance | Theo thời gian kiểm chứng được phê duyệt | Cold standby | RTO chấp nhận được, dựng lại đã thử và không còn phụ thuộc Blue |

Các khoảng thời gian trong chính sách release cần được xác định bằng dữ liệu thực tế của dịch vụ. Không áp dụng máy móc số giờ trong bảng cho production.

## 5. Xác định thời điểm bắt đầu tính retention

Mốc bắt đầu cần được ghi rõ để mọi người tính cùng một cách. Có thể chọn thời điểm **Green nhận 100% traffic mới** hoặc thời điểm release được xác nhận đã hoàn tất chuyển đổi. Không nên tính từ lúc bắt đầu deploy Green, vì khi đó Green có thể chưa nhận request thực tế.

Một quy ước rõ ràng:

- **T0 — Route switch initiated:** bắt đầu thay đổi route.
- **T1 — Traffic converged:** Gateway/Service/load balancer đã áp dụng route mới và request mới quan sát được đi đến Green.
- **T2 — Drain complete:** Blue không còn request/kết nối/job cần tiếp tục.
- **T3 — Soak passed:** Green qua cửa sổ quan sát và các gate nghiệp vụ.
- **T4 — Rollback retention expired:** hết thời hạn giữ rollback được phê duyệt.
- **T5 — Decommission approved:** owner chấp thuận thu hồi Blue.

~~~text
T0              T1              T2              T3              T4          T5
|---------------|---------------|---------------|---------------|-----------|
Route switch    Traffic         Drain           Soak passed     Retention   Decommission
initiated       converged       complete                        expired     approved
                    <--- Blue warm / rollback-ready --->
                                                    <--- warm hoặc cold --->
~~~

Trong thực tế, T1 không nhất thiết trùng với một lệnh patch thành công. EndpointSlice, proxy, load balancer, DNS cache, connection pool và client có thể cập nhật theo thời gian khác nhau. Phải dùng telemetry và request thực tế để xác định traffic đã hội tụ.

Nếu có nhiều region hoặc tenant chuyển route theo từng đợt, có thể cần mốc T1 riêng cho từng cohort và chỉ bắt đầu retention toàn cục khi nhóm cuối cùng đã chuyển đổi, hoặc quản lý retention theo cohort.

## 6. Drain Blue trước khi thu nhỏ hoặc xóa

### 6.1. Ngừng nhận request mới

Sau khi route chuyển sang Green, kiểm tra Blue không còn là backend nhận request mới. Có thể quan sát access log, metric request rate theo version, EndpointSlice, target group health và proxy telemetry.

Không dựa riêng vào selector hoặc trạng thái route. Kết nối keep-alive, WebSocket, gRPC stream, sticky session và client cache có thể vẫn giữ đường tới Blue.

### 6.2. Xử lý kết nối đang mở

- Đặt thời gian drain phù hợp với timeout và thời lượng request tối đa.
- Cho phép request đang chạy hoàn tất khi an toàn.
- Đóng hoặc chuyển kết nối dài theo giao thức ứng dụng.
- Theo dõi số active connections và request đang xử lý.
- Nếu có timeout, xác định cách client retry để tránh tạo giao dịch trùng.

Không dừng Pod hoặc VM chỉ vì metric request rate gần 0 trong một cửa sổ ngắn. Một kết nối dài hoặc tác vụ hiếm có thể vẫn tồn tại.

### 6.3. Dừng worker và scheduler

Blue có thể không nhận HTTP traffic nhưng vẫn chạy background worker, cron hoặc scheduler. Nếu Blue và Green cùng thực hiện side effect, có thể xảy ra:

- Gửi email hoặc webhook hai lần.
- Xử lý cùng một message hai lần.
- Tạo giao dịch hoặc cập nhật trạng thái trùng.
- Chạy cùng một batch job ở hai môi trường.
- Ghi đè dữ liệu bởi hai phiên bản với logic khác nhau.

Cần có một trong các cơ chế: leader election, distributed lock, queue consumer ownership, idempotency, scheduler singleton hoặc quy trình tắt worker cũ trước khi bật worker mới. Kiểm tra trạng thái thực tế và log, không chỉ xem Pod còn Running hay không.

### 6.4. Xác minh dependency không còn trỏ về Blue

Kiểm tra DNS, callback URL, webhook target, service discovery, firewall rule, allowlist, database connection, object storage và các hệ thống bên ngoài. Một dependency có thể gọi trực tiếp IP/hostname cũ mà không đi qua public Gateway.

## 7. Dữ liệu quyết định rollback có còn an toàn không

Giữ Blue là hữu ích khi có thể đưa request trở lại phiên bản cũ. Nhưng trong thời gian Green phục vụ, dữ liệu có thể thay đổi theo schema hoặc logic mới.

### 7.1. Ma trận tương thích

| Thành phần | Câu hỏi trước khi giữ rollback | Điều kiện để chuyển Blue sang cold/decommission |
| --- | --- | --- |
| Database schema | Blue có đọc/ghi được schema hiện tại không? | Hết nhu cầu quay lại Blue hoặc có phương án phục hồi khác |
| Dữ liệu mới | Green đã ghi giá trị Blue không hiểu chưa? | Đã xác minh tương thích, chuyển đổi hoặc chấp nhận forward fix |
| API/event | Message mới có thể được consumer Blue xử lý không? | Không còn message hoặc producer phụ thuộc vào Blue |
| Cache/session | Blue có hiểu key, serialization và token mới không? | State đã hết hạn/chuyển đổi hoặc có cách khởi tạo an toàn |
| Queue/job | Blue có thể tiếp tục message đang xử lý dở không? | Không còn job phụ thuộc và side effect đã đối soát |
| File/object | Blue có đọc được định dạng file Green tạo không? | File đã chuyển đổi hoặc Blue không còn cần truy cập |
| External side effect | Giao dịch, email, webhook đã phát có thể bù trừ không? | Tác động đã đối soát và có owner chấp thuận |

### 7.2. Expand – Migrate – Contract

Ví dụ Green đổi cấu trúc cột `account_status`:

1. **Expand:** thêm cấu trúc mới mà không xóa cột cũ; Blue tiếp tục hoạt động.
2. **Migrate:** Green đọc/ghi theo quy tắc tương thích; backfill có checkpoint và khả năng chạy lại.
3. **Observe:** xác nhận Blue vẫn đọc được dữ liệu mới trong môi trường kiểm thử hoặc bản sao dữ liệu phù hợp.
4. **Contract:** chỉ loại bỏ cột cũ sau khi hết thời hạn rollback và mọi consumer đã chuyển đổi.

Nếu Green ghi dữ liệu không tương thích Blue, không được tuyên bố rollback an toàn chỉ vì Blue còn chạy. Có thể cần forward fix, data repair, compensation hoặc restore theo kế hoạch. Việc chuyển route về Blue mà không kiểm tra dữ liệu có thể gây lỗi hoặc làm hỏng thêm dữ liệu.

### 7.3. Khi nào Blue còn sống nhưng không còn là rollback hợp lệ?

Ví dụ Green đã hoàn tất migration phá hủy và bắt đầu ghi schema mới. Blue vẫn Ready và route có thể chuyển về, nhưng code Blue không thể đọc schema mới. Khi đó Blue chỉ còn là một môi trường cũ để tham chiếu hoặc phục vụ mục đích điều tra, không phải đường phục hồi production an toàn.

Cần cập nhật trạng thái release/runbook: rollback application không còn được hỗ trợ; nếu phát hiện lỗi phải dùng forward fix hoặc phương án phục hồi dữ liệu đã phê duyệt.

## 8. Triển khai Blue-Green trên Kubernetes

Kubernetes Deployment không có trường `strategy.type: BlueGreen` tích hợp sẵn. Mô hình thường dùng hai Deployment riêng và một Service hoặc Gateway route để chuyển traffic.

### 8.1. Hai Deployment và một Service

Ví dụ dưới đây giả định namespace `demo-bg`, Blue v1 và Green v2 đều có ba Pod. Service `checkout` ban đầu chọn Blue. Các image là placeholder, cần thay bằng artifact thực tế.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
  namespace: demo-bg
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: blue
  template:
    metadata:
      labels:
        app: checkout
        color: blue
        version: v1
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
  namespace: demo-bg
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: green
  template:
    metadata:
      labels:
        app: checkout
        color: green
        version: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-green-test
  namespace: demo-bg
spec:
  type: ClusterIP
  selector:
    app: checkout
    color: green
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: demo-bg
spec:
  selector:
    app: checkout
    color: blue
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Blue và Green có selector Deployment riêng để controller không quản lý nhầm Pod của màu còn lại. Service public chọn đúng một màu tại một thời điểm. Manifest cũng tạo Service `checkout-green-test` kiểu ClusterIP để kiểm tra Green bên trong cluster trước khi chuyển route; nếu cần giới hạn pod nào được gọi Service này, bổ sung NetworkPolicy phù hợp.

### 8.2. Chuyển route sang Green

Sau khi Green Ready và smoke test đạt:

~~~bash
kubectl -n demo-bg get deployments
kubectl -n demo-bg get pods -l app=checkout,color=green
kubectl -n demo-bg get endpointslices \
  -l kubernetes.io/service-name=checkout-green-test

# Chuyển Service public sang Green
kubectl -n demo-bg patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"green"}}}'

# Kiểm tra endpoint sau khi đổi selector
kubectl -n demo-bg get endpointslices \
  -l kubernetes.io/service-name=checkout
~~~

Sau khi chuyển, xác minh request thực tế trả version v2, error rate và latency bình thường. Service selector thay đổi trong Kubernetes API; EndpointSlice và dataplane cần thời gian đồng bộ. Kết nối đang mở có thể vẫn dùng backend cũ, vì vậy cần drain Blue.

### 8.3. Giữ Blue để rollback

Trong rollback retention window, giữ Deployment Blue ở trạng thái đủ năng lực theo RTO đã chọn. Nếu warm standby, giữ replicas và health check hoạt động; nếu muốn giảm chi phí, có thể scale xuống sau khi đã qua các gate và chấp nhận thời gian dựng lại lâu hơn.

Không scale Blue về 0 ngay khi patch Service thành công. Đầu tiên cần xác nhận Green thực sự nhận traffic, Blue đã drain và quyết định giữ warm/cold đã được owner phê duyệt.

### 8.4. Rollback route về Blue

Nếu Green có lỗi và Blue vẫn tương thích dữ liệu:

~~~bash
# Đảm bảo Blue đang có đủ Pod Ready trước khi chuyển route
kubectl -n demo-bg get deployment checkout-blue
kubectl -n demo-bg get pods -l app=checkout,color=blue

# Chuyển Service về Blue
kubectl -n demo-bg patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"blue"}}}'

# Xác minh EndpointSlice và request thực tế
kubectl -n demo-bg get endpointslices \
  -l kubernetes.io/service-name=checkout
~~~

Nếu Blue đã scale về 0, scale lên và chờ readiness trước khi đổi selector:

~~~bash
kubectl -n demo-bg scale deployment/checkout-blue --replicas=3
kubectl -n demo-bg rollout status deployment/checkout-blue --timeout=300s
~~~

Chỉ chuyển route sau khi Blue Ready, đủ capacity và dữ liệu tương thích. Nếu không, giữ maintenance hoặc dùng forward fix theo incident runbook.

### 8.5. Scale down Blue sau khi hết thời hạn giữ nóng

Sau khi drain hoàn tất, soak đạt và owner đồng ý chuyển sang cold standby:

~~~bash
kubectl -n demo-bg scale deployment/checkout-blue --replicas=0
kubectl -n demo-bg get deployment checkout-blue
~~~

Scale về 0 vẫn giữ Deployment, Pod template và lịch sử ReplicaSet theo cấu hình. Đây là bước có thể đảo ngược bằng cách scale lên nếu artifact, config, capacity và dữ liệu vẫn sẵn sàng. Tuy nhiên, thời gian rollback sẽ dài hơn warm standby.

Chỉ xóa Deployment Blue sau khi hết rollback retention window và có phê duyệt decommission. Trước khi xóa, lưu release manifest, image digest, cấu hình version hóa và bằng chứng kiểm chứng cần thiết.

Ví dụ thao tác thu hồi sau khi gate decommission đã được phê duyệt:

~~~bash
# Kiểm tra lại public Service vẫn chọn Green
kubectl -n demo-bg get service checkout -o yaml
kubectl -n demo-bg get endpointslices -l kubernetes.io/service-name=checkout

# Chỉ xóa Deployment Blue và Service kiểm tra riêng của Green
kubectl -n demo-bg delete deployment checkout-blue
kubectl -n demo-bg delete service checkout-green-test

# Xác nhận Green tiếp tục phục vụ
kubectl -n demo-bg get deployment checkout-green
kubectl -n demo-bg get endpointslices -l kubernetes.io/service-name=checkout
~~~

Đây là ví dụ cho lab. Trước khi chạy trên môi trường thật, rà soát toàn bộ tài nguyên phụ thuộc và xác nhận các lệnh chỉ nhắm tới tài nguyên Blue/candidate đã được phê duyệt. Không xóa namespace hoặc Service public dùng chung trong bước này.

## 9. Thu hồi tài nguyên trên cloud

Với cloud load balancer, VM scale set, container service hoặc managed deployment, thao tác cụ thể tùy nền tảng. Các nguyên tắc chung:

- Xác minh target Blue không còn nhận request mới.
- Chờ connection draining hoặc deregistration delay hoàn tất.
- Xác minh session affinity, long-lived connection và client retry.
- Dừng background worker/scheduler theo runbook.
- Giữ target group, instance hoặc service Blue ở mức cần thiết trong retention window.
- Khi chuyển sang cold, giảm desired capacity hoặc dừng compute nhưng giữ image, config và thông tin dựng lại.
- Khi decommission, xóa target, VM/instance, network rule, IP, volume tạm và tài nguyên phụ trợ theo danh sách đã review.

Không xóa load balancer target group hoặc network rule trước khi xác nhận không còn DNS, webhook, callback hoặc client nào gọi trực tiếp Blue. Nếu IP hoặc hostname được dùng trong allowlist của đối tác, phải cập nhật và xác nhận trước khi thu hồi.

## 10. Điều kiện chuyển từ warm sang cold

Không nên scale down Blue chỉ dựa trên thời gian đã trôi qua. Cần có các điều kiện kỹ thuật và vận hành đồng thời.

### Gate warm-to-cold

| Gate | Bằng chứng cần có | Nếu chưa đạt |
| --- | --- | --- |
| Traffic | Request mới đã hội tụ về Green; Blue không còn traffic ngoài dự kiến | Giữ Blue warm, điều tra route/client |
| Drain | Active request/connection/job đã kết thúc hoặc được bàn giao | Tiếp tục drain |
| Health Green | Replica/target Ready, không restart bất thường | Giữ nguyên và xử lý lỗi |
| SLI | Error rate, latency, saturation trong ngưỡng suốt soak | HOLD, chưa scale down |
| Nghiệp vụ | Luồng quan trọng, batch/đối soát và dữ liệu đạt | Giữ rollback capacity |
| Data compatibility | Rollback về Blue vẫn an toàn hoặc đã chấp nhận forward-fix-only | Không tuyên bố rollback-ready; quyết định riêng |
| Background work | Blue không còn worker/scheduler gây side effect | Dừng hoặc chuyển ownership |
| Observability | Dashboard, alert, log và trace hoạt động | Khôi phục quan sát trước |
| Recovery | Blue có thể được dựng lại trong RTO nếu chuyển cold | Giữ warm hoặc bổ sung năng lực |
| Approval | Service owner/release owner chấp thuận | Không scale down |

Nếu một gate bắt buộc chưa đạt, Blue tiếp tục được giữ ở mức tài nguyên đã chọn. Nếu chỉ một số chức năng Blue còn cần để đối soát hoặc truy cập dữ liệu, có thể tách riêng chúng khỏi compute phục vụ API và ghi rõ mục đích.

## 11. Điều kiện decommission hoàn toàn

Sau khi Blue đã ở trạng thái cold và hết retention window, cần một gate cuối trước khi xóa:

1. Green đã phục vụ ổn định qua cửa sổ quan sát và chu kỳ nghiệp vụ cần thiết.
2. Không có lỗi mở hoặc incident cần Blue để điều tra/phục hồi.
3. Không có traffic, kết nối, worker, scheduler hoặc integration phụ thuộc Blue.
4. Data owner xác nhận migration, backfill và đối soát đạt.
5. Backup/restore và phương án phục hồi sau decommission được xác định.
6. Artifact, image digest, manifest, config, secret reference và release metadata được lưu theo chính sách.
7. Owner chấp thuận rằng rollback nhanh về Blue kết thúc; phương án thay thế đã rõ.
8. Danh sách tài nguyên cần xóa được review để tránh xóa nhầm dữ liệu hoặc tài nguyên dùng chung.

### Danh sách tài nguyên cần rà soát

| Nhóm tài nguyên | Ví dụ | Kiểm tra trước khi thu hồi |
| --- | --- | --- |
| Compute | Deployment, Pod, VM, instance group, autoscaling group | Không còn request/job; biết cách dựng lại nếu cần |
| Routing | Service, target group, listener rule, Ingress/Gateway route | Không còn consumer hoặc route phụ thuộc |
| Network | IP, security group, firewall, DNS record | Không còn allowlist/callback dùng địa chỉ cũ |
| Storage | Volume, cache, object bucket tạm | Dữ liệu cần giữ đã backup/di chuyển và owner xác nhận |
| Identity | Service account, IAM role, certificate, secret | Không xóa quyền/secret còn được Green hoặc hệ thống khác dùng |
| Observability | Dashboard, alert, log stream, trace label | Lưu bằng chứng release và giữ monitoring cần thiết |
| Automation | CronJob, scheduler, pipeline, webhook | Không còn job tự khởi động lại Blue |

Không phải mọi tài nguyên mang tên Blue đều chỉ phục vụ Blue. Trước khi xóa phải kiểm tra quan hệ phụ thuộc và ownership; tránh xóa network, secret hoặc storage dùng chung.

## 12. Mẫu chính sách retention cho một release

Có thể ghi chính sách ở cấp service như sau:

| Trường | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Release ID | checkout-2026.11.30 | Định danh release |
| Blue version | v1 / digest cũ | Phiên bản trước |
| Green version | v2 / digest mới | Phiên bản mới |
| T0 | 09:00 | Bắt đầu chuyển route |
| T1 | 09:05 | Traffic hội tụ về Green |
| T2 | 09:12 | Drain Blue hoàn tất |
| Soak | 2 giờ | Cửa sổ quan sát tối thiểu của ví dụ |
| Business gate | Đối soát cuối ngày | Chu kỳ nghiệp vụ phải qua |
| Warm retention | Đến khi soak và business gate đạt | Giữ Blue chạy đủ capacity |
| Cold retention | Theo chính sách service owner | Giữ artifact/config, compute scale down |
| Decommission | Sau phê duyệt và hết retention | Thu hồi Blue |
| Rollback RTO | Ví dụ 10 phút khi warm | Mục tiêu phục hồi |
| Owner | Service owner / release owner | Người phê duyệt |

Các mốc trong bảng chỉ minh họa cách ghi. Nếu batch đối soát chạy cuối ngày, thời gian 2 giờ không đủ để vượt business gate; Blue có thể cần tiếp tục warm đến khi đối soát đạt hoặc phải có phương án cold rollback đã thử và được chấp nhận.

### Ví dụ quyết định

Dịch vụ checkout chuyển Green lúc 09:05. Sau 2 giờ, error rate và latency ổn định, nhưng đối soát giao dịch chạy lúc 23:00. Nhóm có ba lựa chọn cần đánh giá:

- Giữ Blue warm qua thời điểm đối soát để có rollback nhanh.
- Scale Blue về cold sau khi chứng minh dựng lại trong RTO chấp nhận được, giữ artifact/config và đảm bảo dữ liệu tương thích.
- Nếu migration đã khiến Blue không còn tương thích, ghi nhận rollback về Blue không còn khả dụng và yêu cầu forward fix/restore plan trước khi decommission.

Quyết định cần dựa vào RTO, chi phí, dữ liệu và mức rủi ro được owner chấp nhận, không chỉ vì đã hết một số giờ cố định.

## 13. Bài thực hành Kubernetes: chuyển Green, giữ Blue, rồi thu hồi

### Mục tiêu

- Dựng Blue và Green song song.
- Chuyển Service sang Green.
- Theo dõi traffic và drain Blue.
- Mô phỏng rollback trong thời gian retention.
- Chuyển Blue sang cold standby và kiểm tra khả năng scale lại.
- Chỉ decommission khi đủ gate.

### Điều kiện lab

- Kubernetes cluster thử nghiệm và `kubectl`.
- Namespace `demo-bg`.
- Image v1/v2 của ứng dụng demo.
- Hai Deployment `checkout-blue` và `checkout-green`.
- Service public `checkout` và Service nội bộ kiểm tra Green.
- Endpoint `/readyz`, `/version` và dashboard/log theo version.
- Không chạy thử xóa tài nguyên trên production.

### Thực hành A — Chuyển traffic và giữ Blue warm

1. Apply hai Deployment và các Service trong mục 8.
2. Xác nhận Blue và Green đều có ba Pod Ready.
3. Gửi request qua public Service và xác nhận version v1.
4. Kiểm tra Green qua Service test nội bộ, xác nhận version v2 và smoke test đạt.
5. Patch public Service selector sang Green.
6. Quan sát EndpointSlice, request log và metric để xác nhận traffic mới đến Green.
7. Kiểm tra Blue không còn request mới; chờ kết nối và tác vụ cần thiết drain.
8. Giữ Blue ở ba replica trong cửa sổ warm retention.
9. Mô phỏng lỗi Green và chuyển route về Blue; xác minh Blue Ready và dữ liệu thử tương thích.

### Thực hành B — Chuyển Blue sang cold standby

1. Chuyển route lại Green sau khi lab rollback đã được xác nhận.
2. Theo dõi soak và ghi error rate, p95, restart, nghiệp vụ.
3. Giả lập một chu kỳ job hoặc batch; xác nhận kết quả Green đúng và Blue không chạy trùng.
4. Khi gate warm-to-cold đạt, scale Blue về 0.
5. Đo thời gian scale Blue lên lại, pull image nếu cần, chờ Ready và smoke test.
6. So sánh RTO cold với mục tiêu đã đặt.
7. Scale Blue về 0 lần nữa nếu lab tiếp tục kiểm tra decommission.

### Thực hành C — Decommission có kiểm soát

1. Xác nhận hết retention window và không còn lỗi cần rollback.
2. Lưu manifest, image digest, config version, log và release record.
3. Kiểm tra không còn route, DNS, job, webhook hoặc dependency trỏ Blue.
4. Xin xác nhận owner trong bài lab mô phỏng.
5. Xóa Deployment Blue và Service test chỉ khi không còn nhu cầu sử dụng.
6. Xác nhận public Service vẫn chọn Green và request thật hoạt động.
7. Ghi lại thời gian, tài nguyên đã thu hồi và phương án phục hồi sau decommission.

### Nhật ký thực hành

| Mốc | Blue replicas | Green replicas | Route | Kết quả |
| --- | ---: | ---: | --- | --- |
| Baseline | 3 | 3 | Blue | v1 phục vụ |
| Green validated | 3 | 3 | Blue | v2 test pass |
| Switched | 3 | 3 | Green | Traffic hội tụ |
| Drain complete | 3 | 3 | Green | Blue không còn request/job |
| Warm retention | 3 | 3 | Green | Theo dõi soak |
| Cold standby | 0 | 3 | Green | Rollback đã thử |
| Decommission | 0 / đã xóa | 3 | Green | Owner phê duyệt, route ổn định |

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Xóa Blue ngay khi patch Service thành công | Mất đường rollback khi lỗi xuất hiện muộn hoặc kết nối chưa drain | Xác minh traffic, drain, soak và retention |
| Chọn retention cố định cho mọi service | Bỏ sót batch/peak hoặc giữ tài nguyên quá lâu | Gắn thời hạn với SLO, RTO và chu kỳ nghiệp vụ |
| Coi Blue Ready là rollback an toàn | Schema hoặc dữ liệu Green có thể không tương thích Blue | Kiểm tra data compatibility và side effect |
| Giữ Blue chạy cả worker/scheduler | Xử lý trùng job hoặc message | Tách API khỏi worker, ownership và idempotency |
| Scale Blue về 0 mà chưa thử dựng lại | Cold rollback có thể vượt RTO hoặc thất bại do thiếu capacity | Diễn tập scale-up và smoke test |
| Dựa vào metric tổng | Lỗi Green bị che bởi dữ liệu lịch sử hoặc nhóm khác | Phân tách metric theo version/cohort |
| Cắt kết nối Blue ngay sau chuyển route | Request dài hoặc giao dịch bị gián đoạn | Drain theo timeout và giao thức |
| Thu hồi DNS/IP/secret không kiểm tra dependency | Callback hoặc hệ thống bên ngoài bị lỗi | Rà soát integration, allowlist và ownership |
| Xóa mọi tài nguyên có tên Blue | Có thể xóa storage/network/secret dùng chung | Review danh sách tài nguyên và quan hệ phụ thuộc |
| Nhầm soak với rollback retention | Kết thúc quan sát nhưng không còn đủ năng lực phục hồi | Quản lý hai mốc riêng biệt |

## 15. Tự kiểm tra kiến thức

1. Vì sao chuyển Service sang Green thành công chưa đủ để xóa Blue?
2. Phân biệt traffic propagation, drain window, soak window và rollback retention window.
3. Một API đã qua soak 2 giờ nhưng batch đối soát chạy mỗi ngày. Có thể decommission Blue ngay không? Cần thêm bằng chứng gì?
4. Warm standby và cold standby khác nhau như thế nào về chi phí và RTO?
5. Vì sao Blue có thể Ready nhưng không còn là rollback hợp lệ?
6. Những kết nối và tác vụ nào cần drain hoặc bàn giao trước khi scale down Blue?
7. Nếu Green đã ghi schema mới mà Blue không đọc được, hành động nào phù hợp hơn: route về Blue hay forward fix?
8. Khi nào có thể bắt đầu tính rollback retention window?
9. Trước khi scale Blue về 0, cần kiểm tra những gate nào?
10. Trước khi xóa hoàn toàn Blue, cần rà soát các nhóm tài nguyên nào?

**Gợi ý đối chiếu:** (1) còn kết nối, job, lỗi muộn và tương thích dữ liệu; (2) lần lượt là hội tụ route, kết thúc công việc đang chạy, quan sát hành vi và duy trì khả năng phục hồi; (3) chưa, cần qua chu kỳ đối soát hoặc có gate/phương án phục hồi thay thế; (4) warm có capacity sẵn và rollback nhanh nhưng tốn tài nguyên, cold tiết kiệm nhưng cần dựng lại; (5) dữ liệu/schema/event mới có thể không tương thích; (6) request dài, WebSocket/gRPC, queue consumer, cron, worker, scheduler; (7) forward fix hoặc phương án phục hồi dữ liệu đã duyệt; (8) theo mốc traffic hội tụ được định nghĩa và ghi nhận; (9) traffic, drain, SLI, nghiệp vụ, dữ liệu, background work, observability, recovery và approval; (10) compute, routing, network, storage, identity, observability và automation.

---

**Nguyên tắc vận hành:** giữ Blue đủ lâu theo rủi ro và RTO, không theo một con số mặc định. Chỉ scale down khi Green đã ổn định, traffic và tác vụ cũ đã drain, dữ liệu và chu kỳ nghiệp vụ được xác minh, đồng thời rollback cold đã được đánh giá. Chỉ decommission sau khi hết retention, lưu đủ artifact/bằng chứng và owner chấp thuận kết thúc đường rollback về Blue.
