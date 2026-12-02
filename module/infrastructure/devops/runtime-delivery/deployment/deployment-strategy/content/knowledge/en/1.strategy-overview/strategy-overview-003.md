# Mối liên hệ giữa phiên bản ứng dụng, cấu hình, dữ liệu và môi trường chạy

## 1. Vì sao một lần triển khai không chỉ là thay phiên bản ứng dụng?

Trong vận hành phần mềm, **phiên bản ứng dụng** chỉ là một phần của trạng thái hệ thống. Một bản phát hành có thể chạy đúng ở môi trường thử nghiệm nhưng lỗi ở production nếu cấu hình khác, dữ liệu chưa tương thích hoặc hạ tầng chạy thiếu điều kiện cần thiết. Vì vậy, triển khai thành công phải xét đồng thời bốn thành phần:

1. **Ứng dụng (A – Application):** mã nguồn đã build thành image hoặc gói triển khai cụ thể; bao gồm API, logic nghiệp vụ và cách đọc/ghi dữ liệu.
2. **Cấu hình (C – Configuration):** biến môi trường, feature flag, địa chỉ dịch vụ, timeout, giới hạn kết nối, chứng chỉ và tham chiếu đến secret.
3. **Dữ liệu (D – Data):** cấu trúc cơ sở dữ liệu, nội dung bản ghi, định dạng sự kiện, trạng thái cache và các dữ liệu tồn tại qua nhiều lần phát hành.
4. **Môi trường chạy (R – Runtime):** Kubernetes cluster hoặc cloud service, phiên bản runtime, node, CPU/memory, mạng, load balancer, IAM, storage và các dịch vụ phụ thuộc.

Có thể mô tả trạng thái một bản phát hành là **S = (A, C, D, R)**. Việc chuyển từ S1 sang S2 thường diễn ra theo nhiều bước; trong một khoảng thời gian, các Pod ứng dụng cũ và mới còn cùng phục vụ yêu cầu và truy cập **chung dữ liệu**. Tính tương thích trong khoảng giao nhau này quyết định liệu hệ thống có thể triển khai ít downtime và rollback an toàn hay không.

Ví dụ: phiên bản 2 của dịch vụ đặt hàng cần đọc một cột mới trong database. Nếu đẩy image v2 trước khi thêm cột, ứng dụng mới sẽ lỗi. Nếu xóa cột cũ ngay khi v2 được triển khai, các Pod v1 còn tồn tại trong Rolling Update sẽ lỗi. Nếu cấu hình v2 trỏ tới một endpoint chưa được cấp quyền mạng, Pod có thể khởi động nhưng không xử lý được đơn hàng. Không thể đánh giá rủi ro chỉ bằng việc kiểm tra image v2.

| Thành phần | Thứ cần được định danh | Ví dụ thay đổi | Hệ quả nếu không đồng bộ |
| --- | --- | --- | --- |
| Ứng dụng | Image digest, build ID, commit, release version | v1.8.0 → v1.9.0 | Logic v2 không hiểu dữ liệu hoặc API cũ |
| Cấu hình | Revision ConfigMap/Secret, bộ feature flag, tham số theo môi trường | Bật luồng thanh toán mới, đổi timeout | Hai Pod cùng image nhưng hành vi khác nhau |
| Dữ liệu | Phiên bản schema, contract dữ liệu, trạng thái migration | Thêm cột hoặc đổi enum | Ứng dụng cũ/mới đọc hoặc ghi sai |
| Runtime | Cluster, namespace, phiên bản nền tảng, quyền và tài nguyên | Đổi node pool, ingress, IAM policy | Pod không lên, không nhận traffic hoặc kết nối lỗi |

**Nguyên tắc cốt lõi:** cần quản lý một **tập hợp phiên bản có khả năng chạy cùng nhau**, thay vì xem mỗi file manifest hoặc image là một bản phát hành độc lập.

## 2. Bốn thành phần tương tác như thế nào?

### 2.1. Phiên bản ứng dụng định nghĩa hợp đồng với phần còn lại

Artifact nên được build một lần, kiểm thử và quảng bá qua các môi trường bằng **digest bất biến**. Tag như v2.4.0 thuận tiện để đọc nhưng có thể bị gán lại nếu registry không khóa tag; digest xác định chính xác nội dung image. Metadata release nên ghi commit, digest, thời điểm build và những phiên bản cấu hình/schema được hỗ trợ.

Ứng dụng tạo ra các hợp đồng: tham số bắt buộc, API cung cấp/tiêu thụ, bảng/cột cần đọc/ghi, định dạng message, cấu hình tài nguyên và health endpoint. Một thay đổi ở các hợp đồng này có thể cần thứ tự triển khai cụ thể. Ví dụ, thêm trường tùy chọn vào API thường dễ tương thích hơn đổi tên một trường bắt buộc mà không có giai đoạn chuyển tiếp.

### 2.2. Cấu hình quyết định hành vi của cùng một artifact

Cùng một image có thể chạy khác nhau khi timeout, endpoint, mức log hoặc feature flag khác nhau. Cấu hình giúp triển khai lại cùng artifact ở dev, staging và production, nhưng cũng là một **nguồn version drift** nếu bị sửa trực tiếp mà không ghi nhận revision.

Trên Kubernetes:

- **ConfigMap** chứa cấu hình không nhạy cảm; **Secret** chứa hoặc tham chiếu dữ liệu nhạy cảm và cần được kiểm soát quyền truy cập, mã hóa và vòng đời phù hợp.
- Khi giá trị được nạp qua **biến môi trường**, Pod đang chạy **không tự nhận** giá trị mới; cần rollout Pod mới.
- Khi ConfigMap/Secret được mount thành volume, nội dung có thể được cập nhật sau một độ trễ, nhưng ứng dụng phải tự hỗ trợ reload; mount bằng **subPath** không nhận cập nhật tự động theo cách này.
- Cấu hình thay đổi có thể làm thay đổi hành vi mà image không đổi. Nên dùng ConfigMap/Secret có tên theo revision hoặc thay annotation trong Pod template để tạo rollout có thể theo dõi.

Feature flag giúp tách thời điểm **đưa code vào production** khỏi thời điểm **mở chức năng cho người dùng**. Tuy nhiên, nếu cờ bật yêu cầu schema hoặc quyền truy cập mới, các điều kiện tiên quyết đó vẫn phải sẵn sàng trước khi bật cờ.

### 2.3. Dữ liệu sống lâu hơn Pod và phiên bản ứng dụng

Pod có thể bị thay trong vài giây, nhưng database và message tồn tại sau triển khai. Migrations, thay đổi giá trị enum, bản ghi do phiên bản mới tạo ra hoặc sự kiện đang nằm trong queue có thể khiến rollback code không khôi phục được hành vi cũ.

Phân biệt hai lớp tương thích:

- **Tương thích schema:** cột, bảng, kiểu dữ liệu, constraint, index mà ứng dụng đọc/ghi có còn hợp lệ không?
- **Tương thích dữ liệu:** những giá trị thực tế do v2 ghi có được v1 hiểu không? Ví dụ thêm trạng thái đơn hàng mới có thể khiến v1 lỗi, dù schema không đổi.

Ngoài database, hãy kiểm tra hợp đồng của Kafka/queue, REST/gRPC, job chạy nền, cache key, session và định dạng file. Trong triển khai cuốn chiếu, producer và consumer cũ/mới có thể cùng hoạt động; một sự kiện mới phải được thiết kế để consumer cũ không bị hỏng hoặc phải được định tuyến/cô lập thích hợp.

### 2.4. Môi trường chạy quyết định khả năng thực thi và phục vụ traffic

Manifest ứng dụng không đảm bảo mọi cluster có cấu hình tương đương. Khác biệt về kiến trúc CPU, version JVM/Node, network policy, service account/IAM, quota, DNS, ingress, chứng chỉ, storage class hoặc vùng triển khai có thể làm một image chạy tốt ở staging nhưng thất bại ở production.

Readiness, liveness và startup probe cần phản ánh chính xác hành vi thực tế:

- **Startup probe** cho ứng dụng thời gian khởi động dài trước khi liveness bắt đầu đánh giá.
- **Readiness probe** quyết định Pod có được đưa vào danh sách endpoint nhận request hay không. Nó nên kiểm tra khả năng phục vụ thiết yếu, tránh phụ thuộc quá rộng khiến cả hệ thống bị rút khỏi traffic khi một dịch vụ phụ không quan trọng gặp sự cố.
- **Liveness probe** phát hiện ứng dụng kẹt và yêu cầu khởi động lại; thiết kế sai có thể gây vòng lặp restart.
- **Graceful shutdown** cho phép ngừng nhận yêu cầu mới, hoàn tất request đang xử lý, đóng kết nối và dừng worker trước khi Pod bị xóa.

Khi cần chạy song song v1 và v2, runtime phải có đủ quota, capacity và quy tắc định tuyến; nếu không, mục tiêu zero downtime của chiến lược có thể thất bại dù image hoàn toàn đúng.

## 3. Trạng thái chuyển tiếp quan trọng hơn trạng thái cuối

Trong sơ đồ dưới đây, cả ứng dụng cũ lẫn mới truy cập chung một schema đã được mở rộng tương thích. Gateway quyết định tỷ lệ traffic cho từng nhóm Pod; cấu hình có thể khác theo revision và tất cả chạy trên một nền tảng có giới hạn tài nguyên cụ thể.

~~~mermaid
flowchart TB
    U[Người dùng] --> G[Ingress / Gateway]
    G -->|Traffic v1| O[Pod v1 + Config C1]
    G -->|Traffic v2| N[Pod v2 + Config C2]
    O --> D[(Database: schema mở rộng)]
    N --> D
    R[Cluster / cloud runtime] -.-> O
    R -.-> N
    Q[Queue / dịch vụ phụ thuộc] <--> O
    Q <--> N
~~~

Khi triển khai, cần trả lời đồng thời:

1. **v1 có chạy được với schema sau migration không?** Vì rollback image có thể đưa v1 quay lại.
2. **v2 có chịu được dữ liệu do v1 đang ghi không?** Vì request trong giai đoạn chuyển tiếp vẫn có thể được phục vụ bởi v1.
3. **Config C1 và C2 có cùng hợp lệ tại runtime R không?** Vì cấu hình mới có thể đòi quyền, endpoint hoặc secret mới.
4. **Hai phiên bản có thể cùng xử lý dữ liệu không?** Cần xem idempotency, lock, transaction, session và các consumer trong queue.
5. **Hệ thống phân biệt được lỗi của từng phiên bản không?** Nếu không gắn nhãn version/config revision vào telemetry, rất khó quyết định tiếp tục hay rollback canary.

Một bảng tương thích đơn giản trước triển khai:

| Tình huống | v1 + schema cũ | v1 + schema mở rộng | v2 + schema mở rộng | v1 + schema đã xóa cột cũ |
| --- | --- | --- | --- | --- |
| Chạy luồng cũ | Đạt | Cần kiểm thử, kỳ vọng đạt | Cần kiểm thử | Có thể lỗi |
| Đọc/ghi trường mới | Không hỗ trợ | Có thể bỏ qua trường tùy chọn | Hỗ trợ | Không áp dụng cho v1 |
| Rollback về v1 | Trạng thái ban đầu | Có thể nếu dữ liệu vẫn tương thích | Có thể nếu dữ liệu do v2 tạo ra vẫn được v1 hiểu | Không an toàn |

Các ô “cần kiểm thử” nhấn mạnh rằng tương thích không tự động xuất hiện chỉ vì migration có vẻ nhỏ. Chẳng hạn, code cũ dùng SELECT * rồi ánh xạ theo vị trí cột có thể hỏng khi schema thay đổi.

## 4. Ứng dụng bốn chiến lược triển khai vào quan hệ A–C–D–R

| Chiến lược | Downtime kỳ vọng | Tài nguyên bổ sung | Rủi ro đặc trưng | Điều kiện dữ liệu và cấu hình |
| --- | --- | --- | --- | --- |
| **Recreate** | Thường có khoảng gián đoạn khi dừng bản cũ rồi khởi động bản mới | Thấp; thường không cần hai nhóm Pod cùng lúc | Toàn bộ traffic chịu ảnh hưởng nếu bản mới lỗi | Có thể tránh chồng lấn v1/v2, nhưng migration vẫn phải bảo đảm khôi phục dữ liệu |
| **Rolling Update** | Có thể không gián đoạn nếu đủ replica, capacity, probe và graceful shutdown | Cần headroom theo maxSurge và mức sẵn sàng tối thiểu | v1/v2 cùng tồn tại; lỗi tương thích có thể chỉ xảy ra ở một phần request | Bắt buộc kiểm thử tương thích hai chiều trong giai đoạn chồng lấn |
| **Blue-Green** | Thường rất thấp khi chuyển traffic qua Service/gateway, nhưng việc chuyển không phải tức thời tuyệt đối | Cao; thường duy trì hai môi trường phục vụ song song | Chuyển traffic đồng loạt sang bản mới; vấn đề session, dữ liệu dùng chung và kết nối còn sống | Hai nhóm dùng cấu hình rõ revision; schema chung phải hỗ trợ cả hai cho đến khi hết khả năng quay về |
| **Canary** | Thường thấp nếu traffic được chuyển dần và health gate hoạt động | Cần ít nhất nhóm canary và phần capacity dư tương ứng | Chỉ một phần request thử bản mới, nhưng lỗi dữ liệu/side effect vẫn có thể tác động toàn hệ thống | Theo dõi telemetry theo version; bảo đảm dữ liệu do canary ghi không làm stable hỏng |

Độ rủi ro phụ thuộc bài toán, không có chiến lược luôn tốt nhất. Recreate có thể hợp lý cho dịch vụ nội bộ chấp nhận downtime và migration khó chạy song song. Rolling Update đơn giản cho dịch vụ stateless đã hỗ trợ schema tương thích. Blue-Green có lợi khi muốn xác minh một môi trường đầy đủ trước khi chuyển traffic. Canary phù hợp khi cần đo tác động thực tế theo tỷ lệ traffic và chấp nhận mức phức tạp điều phối cao hơn.

**Lưu ý quan trọng:** tạo hai bộ Pod không có nghĩa là có hai bộ dữ liệu độc lập. Blue-Green và Canary thường vẫn kết nối một database chung. Lỗi ghi dữ liệu của bản mới có thể tồn tại sau khi đã chuyển traffic về bản cũ.

## 5. Ví dụ xuyên suốt: phát hành API đơn hàng từ v1 sang v2

Giả sử dịch vụ **orders** đang chạy v1.8, sử dụng bảng orders có cột shipping_address. Phiên bản v2.0 cần lưu thêm delivery_note (ghi chú giao hàng) và dùng cấu hình timeout mới. Mục tiêu là triển khai không gián đoạn và còn khả năng quay lại v1.

### Bước 1 – Chuẩn bị schema theo mô hình Expand–Migrate–Contract

**Expand:** thêm cột tùy chọn mà không loại bỏ cột cũ.

~~~sql
ALTER TABLE orders
ADD COLUMN delivery_note TEXT NULL;
~~~

Sau migration này, v1 tiếp tục đọc/ghi shipping_address; v2 có thể đọc/ghi cả shipping_address và delivery_note. Vẫn phải kiểm tra các truy vấn đặc biệt, ORM, trigger, index, quyền và các client phụ thuộc schema. Trước migration production cần đánh giá loại database, kích thước bảng, lock, thời gian thực thi và khả năng rollback/forward.

**Migrate:** triển khai v2 theo từng bước; nếu có dữ liệu cần chuyển đổi, thực hiện backfill theo lô có thể chạy lại, đo tải database và kiểm chứng kết quả. Đọc dữ liệu cũ và mới theo logic tương thích cho đến khi quá trình chuyển đổi hoàn tất. Nếu thêm trạng thái nghiệp vụ hoặc enum mới, phải xác định v1 xử lý trạng thái đó như thế nào trước khi bật ghi giá trị mới.

**Contract:** chỉ bỏ cột shipping_address hoặc đưa ràng buộc mới vào sau khi không còn v1, consumer/job cũ, quy trình rollback cũ hay phụ thuộc nào cần đến dữ liệu đó. Contract thường là một lần phát hành riêng, không gộp với lúc đưa v2 vào production.

Một thứ tự triển khai an toàn thường là:

~~~text
Kiểm tra phụ thuộc và sao lưu/khả năng khôi phục
    → Expand schema
    → Kiểm thử v1 trên schema mới
    → Đưa Config C2 (chưa bật feature nguy hiểm)
    → Triển khai một phần Pod v2
    → Kiểm tra health và telemetry theo version
    → Tăng traffic v2, quan sát lỗi và dữ liệu
    → Hoàn tất chuyển đổi dữ liệu
    → Duy trì cửa sổ rollback
    → Contract schema trong phát hành sau
~~~

### Bước 2 – Gắn ứng dụng với cấu hình và runtime cụ thể

Manifest rút gọn dưới đây minh họa Rolling Update trên Kubernetes. Các tên image, ConfigMap và Secret là **ví dụ**; thay bằng artifact/digest và tài nguyên có thật khi thực hành.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 4
  revisionHistoryLimit: 10
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
        app-version: v2
      annotations:
        config-revision: "orders-config-2026-11-30-a"
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders
          image: registry.example.com/orders:2.0.0
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config-v2
            - secretRef:
                name: orders-secret-v2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
~~~

Trong production, nên dùng **image digest** đã được xác thực để tránh tag bị thay đổi nội dung. Các probe phải thực sự được ứng dụng cung cấp. Với bốn replica, maxSurge = 1 cho phép tối đa một Pod bổ sung trong rollout; maxUnavailable = 0 yêu cầu duy trì số Pod available theo mục tiêu của Deployment. Điều này giúp hạn chế downtime nhưng **không bảo đảm tuyệt đối zero downtime**: vẫn cần đủ tài nguyên, Pod sẵn sàng chính xác, Service routing, thời gian drain kết nối và điều kiện mạng phù hợp.

Cần có Service chọn đúng label của Pod. Đừng để label trong selector của Deployment lệch với label trong template. Nếu thay đổi cấu hình, tạo revision mới hoặc thay Pod template để Pod được khởi động với biến môi trường mới; sửa ConfigMap tại chỗ sẽ không cập nhật biến môi trường của Pod đang chạy.

### Bước 3 – Xác minh bản phát hành đang chạy

Các lệnh dưới đây giả định Deployment tên orders nằm trong namespace prod:

~~~bash
kubectl -n prod rollout status deployment/orders --timeout=5m
kubectl -n prod rollout history deployment/orders
kubectl -n prod get deployment orders
kubectl -n prod get pods -l app=orders -o wide
kubectl -n prod describe deployment orders
~~~

Những lệnh này xác minh tiến trình và trạng thái Kubernetes, **chưa đủ** để kết luận nghiệp vụ thành công. Cần thêm kiểm thử request thực qua Service/Ingress, tỷ lệ lỗi 5xx, p95/p99 latency, thời gian xử lý đơn hàng, queue lag, lỗi kết nối database, độ lệch replica và log/trace theo app-version + config-revision. Thu thập build ID, image digest, migration revision và khu vực/cluster để liên kết lỗi với đúng tổ hợp A–C–D–R.

### Bước 4 – Chuyển traffic bằng Blue-Green hoặc Canary khi cần

**Blue-Green:** chạy hai nhóm Pod với label track=blue và track=green; ban đầu Service orders trỏ đến blue. Chỉ chuyển selector của Service sang green sau khi green ready, chạy smoke test và xác nhận schema chung còn hỗ trợ blue. Ví dụ biểu diễn trạng thái selector:

~~~yaml
# Trước khi chuyển
spec:
  selector:
    app: orders
    track: blue

# Sau khi chuyển
spec:
  selector:
    app: orders
    track: green
~~~

Đây là hai trạng thái **minh họa của phần spec trong Service**, không phải hai manifest hoàn chỉnh để apply trực tiếp. Sau khi đổi selector, kiểm tra EndpointSlice/endpoint, request thực và connection draining; không giả định mọi kết nối lâu dài đều chuyển ngay. Giữ nhóm blue đủ lâu cho cửa sổ quay về; không vội xóa khi v2 vừa nhận traffic.

**Canary:** một Service Kubernetes thông thường dựa trên selector **không bảo đảm chia chính xác 95%/5% traffic**. Để chia trọng số, dùng ingress controller, service mesh hoặc cloud load balancer hỗ trợ weighted routing. Ví dụ với Istio dưới đây cần DestinationRule chia subset theo label track và VirtualService quyết định trọng số:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: orders
  namespace: prod
spec:
  host: orders
  subsets:
    - name: stable
      labels:
        track: stable
    - name: canary
      labels:
        track: canary
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - route:
        - destination:
            host: orders
            subset: stable
          weight: 95
        - destination:
            host: orders
            subset: canary
          weight: 5
~~~

Ví dụ yêu cầu Istio đã được cài, traffic thực sự đi qua mesh/gateway phù hợp, Service orders tồn tại, Pod được gắn label track tương ứng và từng nhóm có capacity đủ dùng. Có thể tăng trọng số 5% → 25% → 50% → 100% nếu các phép đo đạt tiêu chí; các tỷ lệ và thời gian quan sát phải được chọn theo tải thực tế, không dùng máy móc.

Canary chỉ giúp giảm phạm vi **request đi tới phiên bản mới**. Nếu bản mới ghi dữ liệu độc hại vào database chung, gọi dịch vụ thanh toán ngoài hoặc gửi message không tương thích, thiệt hại có thể lan sang toàn bộ hệ thống dù canary chỉ nhận 5% traffic.

## 6. Thiết kế rollback theo từng lớp, không chỉ theo image

Rollback ứng dụng trên Kubernetes có thể được thực hiện như sau:

~~~bash
kubectl -n prod rollout undo deployment/orders
kubectl -n prod rollout status deployment/orders --timeout=5m
~~~

Lệnh này quay lại **Pod template revision** của Deployment nếu lịch sử revision còn có sẵn; nó không tự hoàn tác migration database, message đã phát ra, thay đổi dữ liệu bên ngoài hoặc cấu hình độc lập đã chỉnh sửa sau đó. Trong hệ thống GitOps, trạng thái khai báo trong Git cũng phải được điều chỉnh phù hợp, nếu không bộ điều khiển có thể đưa Deployment về trạng thái mới.

| Lớp | Cách quay về thường gặp | Giới hạn cần nhớ |
| --- | --- | --- |
| Ứng dụng | Rollback Deployment, chuyển Service/gateway về stable | v1 phải hiểu dữ liệu và contract hiện hành |
| Cấu hình | Khôi phục revision cấu hình/feature flag; rollout lại Pod nếu cần | Env var không tự cập nhật; secret và endpoint có thể đã đổi |
| Dữ liệu | Ưu tiên migration tương thích và roll forward để sửa; dùng phục hồi dữ liệu có kế hoạch khi cần | Restore database có thể làm mất hoặc xung đột dữ liệu phát sinh sau backup; không thể đảo side effect bên ngoài chỉ bằng restore |
| Runtime | Khôi phục policy, route, node configuration hoặc version hạ tầng theo kế hoạch | Cần kiểm tra quyền, traffic, session, storage và trạng thái tài nguyên thực |

Phân biệt:

- **Rollback:** trở về artifact/route/cấu hình trước đó nếu tính tương thích vẫn còn.
- **Roll forward:** phát hành bản sửa mới khi đã có thay đổi dữ liệu không thể đảo an toàn.
- **Tắt feature flag:** vô hiệu hóa hành vi lỗi nhanh chóng nếu code cũ và mới cùng hỗ trợ trạng thái tắt.
- **Phục hồi dữ liệu:** hoạt động riêng, đòi hỏi đánh giá mất mát dữ liệu, độ nhất quán và các side effect với hệ thống ngoài.

Rollback cần có một **điều kiện khả thi được kiểm thử**: v1 có thể chạy với schema và nội dung dữ liệu hiện hành, config cũ còn có thể sử dụng, secret/credential chưa bị thu hồi, runtime còn capacity và traffic route cũ chưa bị phá hủy. Nếu một điều kiện không đạt, quyết định đúng có thể là dừng tăng traffic và sửa tiến thay vì quay lại phiên bản cũ.

## 7. Quan sát bản phát hành và xác định ngưỡng dừng

Một quy trình triển khai cần có tiêu chí cho từng giai đoạn, thay vì chỉ dựa vào trạng thái “Pod Running”. Ví dụ tiêu chí canary **minh họa** cho API orders:

| Tín hiệu | Kiểm tra | Quyết định mẫu |
| --- | --- | --- |
| Sức khỏe Pod | Ready/desired replicas, lỗi startup và restart | Dừng tăng traffic nếu Pod không ổn định |
| Request | Tỷ lệ 5xx, lỗi timeout, p95/p99 latency theo version | So sánh canary với stable trong cùng cửa sổ tải; dừng nếu vượt ngưỡng SLO đã xác định |
| Nghiệp vụ | Tỷ lệ tạo đơn thành công, giao dịch bị trùng, đơn thất bại | Rollback/tắt tính năng nếu xuất hiện sai lệch nghiệp vụ đáng kể |
| Dữ liệu | Migration state, DB lock, slow query, lỗi schema/enum | Dừng rollout nếu có dấu hiệu không tương thích hoặc áp lực DB bất thường |
| Hạ tầng | CPU/memory, throttling, HPA, số connection, lỗi ingress | Không tăng tỷ trọng traffic khi capacity chưa đáp ứng |
| Tích hợp | Queue lag, dead-letter, lỗi gọi dịch vụ phụ, retry | Khắc phục khi canary gây sự cố dây chuyền |

Ví dụ nhóm vận hành có thể đặt ngưỡng 5xx của canary không tăng quá 0,5 điểm phần trăm so với stable, p95 không tăng quá 20% và tỷ lệ tạo đơn vẫn đạt SLO, sau một cửa sổ đủ mẫu. **Đây là ví dụ cách định nghĩa gate, không phải ngưỡng chuẩn cho mọi dịch vụ.** Lưu lượng thấp cần thời gian quan sát dài hơn để kết luận có ý nghĩa. Metrics phải phân tách được version, environment, config revision và route; đồng thời theo dõi tổng hệ thống vì lỗi dữ liệu chung không nhất thiết thể hiện riêng ở canary.

Khi lỗi xuất hiện, nên:

1. **Đóng băng việc tăng traffic** và lưu snapshot metrics, log, trace, version manifest, migration revision.
2. **Giảm hoặc chuyển traffic khỏi bản mới** nếu route/feature flag hỗ trợ và dữ liệu vẫn tương thích.
3. **Đánh giá dữ liệu đã ghi** trong thời gian v2 hoạt động, đặc biệt giá trị mới hoặc side effect không thể đảo.
4. **Chọn rollback hay roll forward** theo ma trận tương thích, rồi kiểm tra end-to-end sau xử lý.
5. **Ghi nhận nguyên nhân** để bổ sung kiểm thử hoặc guardrail trước lần triển khai sau.

## 8. Các lỗi hay gặp khi chỉ nhìn một thành phần

| Triệu chứng | Nguyên nhân thường bị bỏ sót | Phòng ngừa |
| --- | --- | --- |
| Image chạy ổn ở staging, crash ở production | Secret thiếu, IAM khác, quota hoặc CPU architecture khác | Kiểm tra release contract theo môi trường, policy và capacity trước rollout |
| Bản mới chạy nhưng một số Pod xử lý khác nhau | ConfigMap bị thay tại chỗ, Pod không restart, feature flag phân phối không đồng đều | Quản lý revision cấu hình và rollout đồng nhất; gắn revision vào log |
| Rolling Update có lỗi ngắt quãng | v1/v2 cùng chạy nhưng DB/API/message không tương thích | Expand–Migrate–Contract; contract test cả hai phiên bản |
| Pod Ready nhưng người dùng vẫn lỗi | Readiness quá nông, app chưa kết nối thành phần thiết yếu hoặc load balancer/drain chưa chuẩn | Health endpoint đúng ngữ nghĩa; smoke test qua đường traffic thật |
| Blue-Green chuyển về blue mà lỗi vẫn còn | Green đã ghi dữ liệu mà blue không hiểu | Kiểm tra data compatibility trước khi mở green; thiết kế giá trị và schema tương thích |
| Canary 5% nhưng toàn bộ dịch vụ chậm | Query v2 khóa bảng, migration tải cao hoặc side effect dùng chung | Theo dõi DB, queue, shared dependencies và giới hạn tác động của canary |
| Rollback Deployment thành công nhưng config sai | Config/secret được cập nhật độc lập và không có lịch sử liên kết | Lưu release manifest gồm image digest, config revision, migration và environment |

## 9. Bài thực hành gợi ý trên Kubernetes hoặc cloud

**Bối cảnh:** một API giả lập có hai phiên bản v1/v2, bảng dữ liệu chung, ConfigMap/Secret theo revision và endpoint /health/ready. Có thể thực hiện trong một namespace thí nghiệm trên Kubernetes hoặc mô hình tương đương với cloud load balancer hỗ trợ weighted target groups.

**Chuẩn bị:** tạo dữ liệu đơn hàng mẫu, triển khai v1 với ít nhất hai replica, cấu hình monitoring/log theo version. Ghi nhận image digest, config revision, schema version, trạng thái Pod và thời gian phản hồi nền. Tạo đường quay về trước khi chạm traffic.

**Thực hành tuần tự:**

1. Chạy migration **Expand** thêm cột tùy chọn; xác nhận API v1 vẫn tạo/đọc đơn bình thường.
2. Triển khai v2 với **Rolling Update** có maxUnavailable = 0. Quan sát các Pod cũ/mới cùng tồn tại, readiness, số Pod available và lưu lượng qua Service.
3. Tạo hai nhóm **Blue-Green** hoặc stable/canary. Kiểm tra nhóm mới bằng request trực tiếp có chủ đích; sau đó chuyển route hoặc tăng tỷ lệ traffic qua ingress/mesh/load balancer.
4. Mô phỏng lỗi cấu hình ở nhóm mới (ví dụ endpoint phụ thuộc không truy cập được). Đo xem readiness, log và alert có phản ánh lỗi; thực hiện tắt feature hoặc đưa traffic về bản cũ.
5. Mô phỏng **thay đổi dữ liệu không tương thích** trong môi trường lab, chẳng hạn cho v2 sinh trạng thái đơn mà v1 chưa nhận biết. Phân tích vì sao quay image về v1 là không đủ; thiết kế cách sửa tiến hoặc dữ liệu tương thích.
6. Kiểm tra lại request thành công, queue/database, Pod health, telemetry và log sau khi khôi phục; chỉ thực hiện Contract khi hết yêu cầu hỗ trợ v1.

**Kết quả cần chứng minh:** người học chỉ ra được tổ hợp (app image, config revision, data/schema, runtime) đang chạy tại mỗi bước; giải thích downtime/tài nguyên/rủi ro của từng chiến lược; kiểm chứng health và chuyển traffic bằng dữ liệu quan sát; và nêu rõ rollback nào khả thi khi dữ liệu đã thay đổi.

## 10. Checklist triển khai và ghi nhớ

**Trước phát hành**

- [ ] Artifact xác định bằng digest; release có commit/build ID, revision cấu hình và migration đi kèm.
- [ ] Hợp đồng v1/v2 được kiểm thử với schema, bản ghi, API, queue và consumer liên quan.
- [ ] Runtime đích đáp ứng quyền, mạng, storage, quota, capacity và khả năng chạy song song.
- [ ] Database migration đã được rà soát lock, tải, thứ tự và khả năng phục hồi; tách Expand và Contract.
- [ ] Các probe, cơ chế drain kết nối, Service/gateway và telemetry có thể kiểm chứng thực tế.
- [ ] Có gate để dừng rollout, người quyết định và phương án rollback/roll forward được thử trước.

**Trong và sau phát hành**

- [ ] Theo dõi cả chỉ số hạ tầng, ứng dụng, nghiệp vụ và tác động tới dữ liệu chung.
- [ ] Quan sát stable và phiên bản mới theo cùng khoảng thời gian, tải và nhãn release.
- [ ] Không làm Contract hoặc hủy môi trường cũ trước khi hết cửa sổ rollback đã xác định.
- [ ] Lưu lại chính xác trạng thái đã phát hành: A, C, D, R và các quyết định chuyển traffic.

**Điểm cần nhớ:** Recreate, Rolling Update, Blue-Green và Canary khác nhau về cách thay Pod và điều phối lưu lượng. Tuy vậy, độ an toàn của bất kỳ chiến lược nào vẫn phụ thuộc vào **sự tương thích giữa ứng dụng, cấu hình, dữ liệu và môi trường chạy**. Thiết kế tốt phải chứng minh được cả trạng thái chuyển tiếp và đường khôi phục, không chỉ trạng thái cuối khi tất cả Pod đã lên phiên bản mới.
