# Phân chia theo tenant, phân khúc khách hàng hoặc cụm vận hành

## 1. Vì sao triển khai theo ring?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro. Các chiến lược đó mô tả cách thay phiên bản và chuyển lưu lượng. Triển khai theo vòng (ring deployment) bổ sung một chiều kiểm soát khác: **chọn nhóm khách hàng hoặc phạm vi vận hành nào được tiếp xúc với phiên bản mới trước**.

Thay vì mở bản phát hành cho tất cả người dùng cùng lúc, nhóm chia đối tượng thành các vòng có ranh giới rõ ràng. Vòng đầu có phạm vi nhỏ, dễ quan sát và dễ hỗ trợ. Khi phiên bản mới đáp ứng các điều kiện về sức khỏe, hiệu năng, tính đúng đắn và kết quả nghiệp vụ, nhóm mới mở rộng sang vòng tiếp theo.

Một ring có thể được xác định theo:

- **Tenant hoặc organization:** một khách hàng doanh nghiệp, tài khoản tổ chức hoặc nhóm workspace.
- **Phân khúc khách hàng:** nhóm theo quy mô, gói dịch vụ, ngành nghề, mức độ sử dụng hoặc mức độ sẵn sàng tham gia thử nghiệm.
- **Cụm vận hành:** cluster Kubernetes, namespace, region, cell, nhóm node hoặc một miền hạ tầng có ranh giới vận hành.
- **Kết hợp nhiều chiều:** ví dụ một nhóm tenant thử nghiệm trong một region cụ thể, sau đó mở rộng sang các tenant cùng phân khúc ở region khác.

Ring deployment giúp giới hạn phạm vi ảnh hưởng, kiểm tra tính tương thích với nhiều loại khách hàng và phát hiện vấn đề theo từng miền vận hành. Tuy nhiên, việc chia nhóm chỉ có ích khi hệ thống định tuyến đúng ring, telemetry phân biệt được ring và nhóm có quy tắc rõ ràng để promote, pause hoặc rollback.

Sau bài học, người học có thể:

1. Phân biệt ring theo tenant, phân khúc khách hàng và cụm vận hành.
2. Chọn tiêu chí xây dựng ring dựa trên rủi ro, tính đại diện, mức tải và khả năng hỗ trợ.
3. Thiết kế thứ tự mở rộng từ nhóm nội bộ tới phạm vi lớn hơn.
4. Định tuyến request theo tenant hoặc cohort bằng danh tính đáng tin cậy.
5. Phân biệt điều khiển ring ở tầng ứng dụng, gateway, cluster và hạ tầng.
6. Theo dõi chỉ số riêng từng ring và chỉ số toàn hệ thống.
7. Quản lý dữ liệu, session, queue và dependency dùng chung khi nhiều ring chạy các phiên bản khác nhau.
8. Lập kế hoạch pause, rollback và diễn tập chuyển ring về phiên bản ổn định.

## 2. Ring là gì và khác Canary ở điểm nào?

Một ring là một nhóm đối tượng hoặc một miền hạ tầng được xác định trước, có chính sách phát hành và tiêu chí quan sát riêng. Ví dụ:

- Ring 0: nhân viên nội bộ và tài khoản kiểm thử.
- Ring 1: một số tenant đã đồng ý tham gia chương trình preview.
- Ring 2: các tenant nhỏ hoặc nhóm khách hàng có cấu hình phổ biến.
- Ring 3: tenant lớn, có tải cao hoặc quy trình nghiệp vụ phức tạp.
- Ring 4: phần còn lại của quần thể.

Các ring không nhất thiết phải có kích thước bằng nhau. Nhóm có thể chọn ring theo mức độ rủi ro hoặc mức độ đại diện thay vì chỉ lấy một tỷ lệ phần trăm.

**Canary** thường nhấn mạnh việc đưa một phần traffic hoặc một số instance tới phiên bản mới để quan sát lỗi và hiệu năng. **Ring deployment** nhấn mạnh thứ tự mở rộng qua các nhóm đã xác định, chẳng hạn tenant, customer segment hoặc cluster. Hai cách có thể kết hợp: một ring tenant được mở vào canary backend, rồi sau khi đạt guardrail mới chuyển cả ring sang phiên bản mới.

| Khía cạnh | Canary | Ring deployment |
|---|---|---|
| Cách chọn phạm vi | Tỷ lệ request, Pod, instance hoặc một cohort | Nhóm tenant, phân khúc, cluster hoặc miền vận hành |
| Đơn vị quan sát | Thường là request/instance/version | Ring và từng đối tượng thuộc ring |
| Mục tiêu chính | Phát hiện regression khi mở một phần traffic | Mở rộng có thứ tự theo nhóm có ranh giới và đặc tính xác định |
| Cách tăng phạm vi | Tăng weight hoặc số instance | Promote ring tiếp theo sau khi ring trước đạt tiêu chí |
| Kết hợp | Có thể dùng làm cơ chế routing trong một ring | Có thể dùng Canary, Blue-Green hoặc Rolling Update bên trong ring |

Ring không thay thế chiến lược cập nhật Pod. Một ring cluster có thể dùng Rolling Update; một ring tenant có thể được định tuyến tới Blue-Green backend; một ring theo phân khúc có thể bật feature flag. Cần phân biệt **phạm vi người dùng được mở** với **cơ chế thay phiên bản trên hạ tầng**.

## 3. Chọn cách phân chia ring

Không có một cách chia ring đúng cho mọi hệ thống. Thiết kế phải phản ánh cấu trúc khách hàng, tải thực tế, kiến trúc dữ liệu và năng lực vận hành.

### 3.1. Ring theo tenant

Tenant là một đơn vị khách hàng hoặc tổ chức có dữ liệu, cấu hình và người dùng thuộc cùng một miền quản lý. Chọn tenant làm đơn vị ring phù hợp khi:

- Người dùng trong cùng tổ chức chia sẻ dữ liệu hoặc quy trình.
- Một thay đổi cần được bật nhất quán cho toàn bộ thành viên của tenant.
- Có thể định tuyến request theo tenant ID đã xác thực.
- Có thể đo lỗi, latency và kết quả nghiệp vụ theo tenant.
- Có thể giới hạn số tenant được mở trong mỗi giai đoạn.

Ví dụ, một SaaS có 500 tenant. Ring đầu có 3 tenant nội bộ; ring tiếp theo có 10 tenant preview; ring kế tiếp gồm một nhóm tenant nhỏ có cấu hình tiêu chuẩn; sau đó mở rộng tới tenant có tải cao và cuối cùng là phần còn lại.

Không nên chỉ chọn tenant theo thứ tự tạo tài khoản. Tenant lâu năm có thể dùng API cũ; tenant lớn có thể có dữ liệu đặc biệt; tenant mới có thể chưa kích hoạt đủ tính năng. Hãy chọn nhóm có chủ đích để kiểm tra cả trường hợp phổ biến và các tình huống rủi ro.

### 3.2. Ring theo phân khúc khách hàng

Phân khúc giúp nhóm chọn các đối tượng có hành vi hoặc yêu cầu tương tự. Các chiều phân khúc có thể gồm:

| Chiều phân khúc | Ví dụ | Lợi ích khi triển khai |
|---|---|---|
| Quy mô | Small, medium, enterprise | Phát hiện giới hạn tải và dữ liệu lớn |
| Gói dịch vụ | Free, Standard, Premium | Kiểm tra quyền lợi và feature entitlement |
| Mức sử dụng | Low, medium, high traffic | Đánh giá hiệu năng ở các mức tải |
| Độ phức tạp cấu hình | Default, customized, integrations-heavy | Phát hiện lỗi tương thích cấu hình và tích hợp |
| Khu vực | Một region hoặc thị trường | Kiểm tra latency, dữ liệu và phụ thuộc địa phương |
| Ngành nghiệp vụ | Retail, logistics, finance | Kiểm tra luồng nghiệp vụ và quy tắc chuyên biệt |

Không nên gộp nhiều thuộc tính thành một phân khúc quá phức tạp khiến khó hiểu vì sao một tenant thuộc ring nào. Hãy chọn một số chiều quan trọng và lưu lý do phân loại. Phân khúc cần được xác định từ dữ liệu đáng tin cậy và có owner.

### 3.3. Ring theo cụm vận hành

Với hạ tầng phân tán, ring có thể là cluster, region, cell hoặc một nhóm workload. Ví dụ:

- Ring 0: staging hoặc một cluster nội bộ.
- Ring 1: một production cluster có tải thấp và khả năng phục hồi tốt.
- Ring 2: các cluster còn lại trong cùng region.
- Ring 3: region thứ hai.
- Ring 4: toàn bộ region hoặc fleet.

Cách này phù hợp với thay đổi liên quan tới Kubernetes version, node image, CNI, service mesh, ingress controller, storage driver hoặc cấu hình nền tảng. Việc chọn cluster cần xem xét tính đại diện: cluster ít tải có thể không phát hiện vấn đề xuất hiện khi concurrency cao; cluster có loại node khác có thể bộc lộ lỗi kiến trúc CPU hoặc driver.

### 3.4. Kết hợp ring theo nhiều chiều

Có thể kết hợp tenant và cluster, ví dụ chỉ mở một nhóm tenant preview trong một cluster production trước. Cách này giới hạn blast radius ở cả hai chiều, nhưng tăng độ phức tạp của routing và phân tích.

Mỗi đối tượng cần có một ring quyết định rõ ràng tại thời điểm release. Nếu tenant di chuyển cluster hoặc thay đổi gói dịch vụ trong khi rollout, hệ thống phải biết policy nào có hiệu lực và cách giữ tính nhất quán trong cửa sổ phát hành.

## 4. Thiết kế thứ tự ring và tiêu chí chọn thành viên

### 4.1. Tăng dần theo rủi ro và tính đại diện

Một trình tự minh họa:

| Ring | Thành viên | Mục đích kiểm tra | Điều kiện promote |
|---|---|---|---|
| 0 – Internal | Nhân viên, tài khoản test | Smoke test, quyền truy cập, luồng cơ bản | Không có lỗi nghiêm trọng; telemetry hoạt động |
| 1 – Preview | Tenant đồng ý tham gia | Hành vi thực tế, tích hợp phổ biến | Guardrail kỹ thuật và nghiệp vụ đạt |
| 2 – Standard | Tenant nhỏ/vừa có cấu hình phổ biến | Tải và hành vi đại diện | Đủ mẫu, không có regression theo phân đoạn |
| 3 – Complex | Tenant lớn hoặc nhiều tích hợp | Capacity, dữ liệu lớn, luồng đặc biệt | Có bằng chứng cho các tình huống rủi ro |
| 4 – General | Phần còn lại | Hoàn tất phát hành | Các ring trước đạt và capacity toàn hệ thống đủ |

Thứ tự có thể thay đổi. Nếu thay đổi ảnh hưởng đặc biệt tới tenant lớn, cần thử một tenant đại diện có tải cao trong môi trường kiểm soát trước khi mở rộng rộng rãi. Nếu thay đổi chỉ liên quan tới một tính năng dành cho gói Premium, không cần đưa nhóm Free vào ring thử nghiệm đó.

### 4.2. Không dùng số tenant làm đại diện duy nhất cho blast radius

10 tenant nhỏ có thể tạo ít traffic hơn một tenant enterprise. Ngược lại, một tenant lớn có thể chiếm phần lớn tải database hoặc queue. Vì vậy, cần đo ít nhất:

- Số tenant.
- Request/s và concurrency.
- Tỷ lệ giao dịch hoặc tác vụ nền.
- Dung lượng dữ liệu và tốc độ tăng dữ liệu.
- Mức sử dụng dependency dùng chung.
- Mức độ quan trọng và khả năng phục hồi của tenant.

Có thể giới hạn cả số tenant và tỷ trọng traffic trong từng ring. Ví dụ, ring preview có tối đa 10 tenant nhưng cũng không được vượt 5% request production. Các giới hạn này phải dựa trên số đo thật.

### 4.3. Chọn nhóm có khả năng hỗ trợ

Ring đầu cần có cách liên hệ, quy trình báo lỗi và người chịu trách nhiệm. Với khách hàng bên ngoài, phải có thỏa thuận preview hoặc thông báo phù hợp. Không nên chọn một tenant có nghiệp vụ quan trọng nhưng không có khả năng phối hợp kiểm thử nếu rủi ro của thay đổi chưa rõ.

Một danh sách thành viên ring nên ghi:

- Tenant/customer ID hoặc cluster ID.
- Phân khúc và lý do lựa chọn.
- Owner phía vận hành và owner phía sản phẩm nếu có.
- Phiên bản hiện tại và phiên bản mục tiêu.
- Trạng thái opt-in/eligibility.
- Ngày bắt đầu, ngày hết hạn hoặc điều kiện rời ring.
- Các ngoại lệ đã được phê duyệt.

Không ghi dữ liệu cá nhân hoặc thông tin bí mật vào file cấu hình ring nếu không cần thiết.

## 5. Định tuyến request theo ring tenant

### 5.1. Tenant identity phải đến từ nguồn đáng tin cậy

Để chọn ring tenant, gateway hoặc service cần biết tenant của request. Tenant ID nên được lấy từ danh tính đã xác thực, token đã kiểm tra, session server-side hoặc context được cấp bởi một lớp tin cậy.

Không được tin một header do client tự gửi như `X-Tenant-ID` nếu gateway chưa xác minh. Nếu client có thể tự đổi tenant ID hoặc ring header, họ có thể truy cập dữ liệu hoặc tính năng không được phép. Việc xác định tenant và kiểm tra authorization phải diễn ra trước khi dùng ring để định tuyến.

Một luồng điển hình:

1. Client gửi request và thông tin xác thực.
2. Gateway xác thực token/session.
3. Gateway xác định tenant thuộc danh tính đã được cấp quyền.
4. Ring policy service tra cứu tenant đang thuộc ring nào cho release cụ thể.
5. Router chọn backend/version phù hợp.
6. Context tenant, ring và release được truyền xuống service theo cơ chế tin cậy.
7. Logs/metrics ghi nhận ring và release để phân tích.

~~~mermaid
flowchart TD
    A["Client request"] --> B["Gateway xác thực"]
    B --> C["Lấy tenant từ identity đã xác minh"]
    C --> D["Tra cứu ring policy theo release"]
    D --> E{"Ring được promote?"}
    E -->|Chưa| F["Stable backend"]
    E -->|Rồi| G["Candidate backend"]
    F --> H["Service xử lý và ghi telemetry"]
    G --> H
    H --> I["Metrics/logs theo tenant, ring, release"]
~~~

### 5.2. Ring policy phải ổn định trong một release

Nếu một tenant liên tục đổi ring giữa các request, user có thể gặp hành vi không nhất quán. Ví dụ, request đọc dữ liệu đi tới stable nhưng request ghi dữ liệu đi tới candidate; hai phiên bản có thể xử lý schema hoặc cache khác nhau.

Với một release, nên lưu mapping tenant → ring/variant có tính ổn định. Mỗi request tra cứu cùng một quyết định hoặc dùng context đã ký/truyền nội bộ. Thay đổi membership nên được thực hiện như một thao tác có kiểm soát, có audit log và thời điểm hiệu lực rõ ràng.

Nếu một tenant được promote, cần xác định:

- Thời điểm bắt đầu áp dụng ring mới.
- Các request đang chạy ở backend cũ được drain thế nào.
- Session hoặc kết nối dài có tiếp tục ở backend cũ không.
- Queue message đã được tạo bởi phiên bản nào.
- Các service downstream có nhận cùng release context không.

### 5.3. Không dùng label Kubernetes làm cơ chế authorization

Labels như `track: stable`, `track: candidate` hoặc `ring: preview` hữu ích để chọn Pod và quan sát workload. Chúng không phải cơ chế bảo vệ dữ liệu tenant. Authorization vẫn phải được thực hiện trong ứng dụng hoặc lớp policy đáng tin cậy.

Kubernetes Service selector có thể chọn Pod theo label, nhưng selector không thể tự phân tích tenant trong HTTP request. Muốn route từng tenant tới stable hoặc candidate, cần L7 gateway, service mesh, tenant-aware router hoặc logic ứng dụng phù hợp.

## 6. Ví dụ Kubernetes: tách backend stable và candidate

Hai Deployment có thể chạy song song, mỗi nhóm gắn nhãn track:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-stable
spec:
  replicas: 4
  selector:
    matchLabels:
      app: billing
      track: stable
  template:
    metadata:
      labels:
        app: billing
        track: stable
        app.kubernetes.io/version: "3.8.1"
    spec:
      containers:
        - name: app
          image: registry.example.com/billing@sha256:STABLE_DIGEST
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
  name: billing-candidate
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing
      track: candidate
  template:
    metadata:
      labels:
        app: billing
        track: candidate
        app.kubernetes.io/version: "3.9.0"
    spec:
      containers:
        - name: app
          image: registry.example.com/billing@sha256:CANDIDATE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
~~~

Thay `STABLE_DIGEST` và `CANDIDATE_DIGEST` bằng digest đầy đủ đã được kiểm thử. Hai Deployment có selector riêng nên Pod không bị chọn nhầm giữa hai track.

Tạo Service riêng cho mỗi track:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: billing-stable
spec:
  selector:
    app: billing
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: billing-candidate
spec:
  selector:
    app: billing
    track: candidate
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Gateway hoặc tenant-aware router sẽ chọn Service tương ứng theo ring policy. Đoạn cấu hình định tuyến theo tenant phụ thuộc controller/gateway được dùng, vì Kubernetes Service thuần không có khả năng chọn backend theo tenant.

Pseudocode minh họa quyết định routing:

~~~text
identity = authenticate(request)
tenant = authorized_tenant(identity, request)
ring = ring_policy.lookup(release_id, tenant.id)

if ring in promoted_rings:
    upstream = billing_candidate
else:
    upstream = billing_stable

forward(request, upstream, trusted_context={
    tenant_id: tenant.id,
    ring: ring,
    release_id: release_id
})
~~~

Đây là logic minh họa, không phải cấu hình có thể áp dụng trực tiếp cho mọi gateway. Trong triển khai thật, phải xác minh context được tạo sau authentication, không thể bị client giả mạo và được truyền nhất quán qua các service.

## 7. Ring theo cụm vận hành và region

### 7.1. Chọn cluster đại diện

Khi phát hành thay đổi nền tảng hoặc workload theo cluster, ring thường dựa trên:

- Kubernetes version và cấu hình control plane.
- Node OS, CPU architecture, instance type.
- CNI, CSI, ingress, service mesh và runtime.
- Region, availability zone và network topology.
- Mức tải, số namespace và số workload.
- Mức độ quan trọng của dịch vụ chạy trên cluster.

Ring đầu nên có khả năng quan sát tốt và đủ đại diện cho các cluster còn lại. Một cluster staging quá nhỏ có thể không phản ánh giới hạn conntrack, IP allocation hoặc tải của production. Cần thử các điều kiện gần thực tế trong một phạm vi có thể phục hồi.

### 7.2. Cluster ring khác tenant ring

Nếu tenant được gán vào một cluster cố định, có thể mở một cluster trước rồi mở cluster tiếp theo. Nhưng nếu tenant có thể được phục vụ bởi nhiều cluster, chỉ định ring theo cluster không bảo đảm mọi request của tenant đi tới cùng phiên bản.

Cần chọn một trong hai mô hình:

- **Cluster-pinned:** tenant được gắn với một cluster trong thời gian phát hành; route và dữ liệu giữ tính nhất quán theo cluster.
- **Tenant-aware routing across clusters:** router tra cứu tenant ring và chọn cluster/backend theo policy; cần xử lý session, failover và dữ liệu liên vùng.

Không nên giả định DNS hoặc geo-routing tự giữ tenant ở cùng ring. DNS cache, failover và client connection có thể khiến request đi tới cluster khác. Nếu cần pinning, hãy dùng một cơ chế định tuyến có trạng thái hoặc mapping rõ ràng.

### 7.3. Region rollout

Khi mở rộng theo region, cần quan sát các khác biệt:

- Latency giữa client và region.
- Database replication lag.
- Data residency và chính sách lưu trữ.
- Phụ thuộc dịch vụ bên ngoài theo vùng.
- Khả năng failover và capacity dự phòng.
- Tải đồng bộ khi chuyển traffic.

Không nên promote region tiếp theo chỉ vì region đầu hoạt động ổn định nếu region sau có topology, dữ liệu hoặc phụ thuộc khác biệt đáng kể.

## 8. Đo sức khỏe và kết quả theo từng ring

Một dashboard tổng hợp toàn hệ thống có thể che giấu lỗi chỉ xảy ra ở ring nhỏ. Cần có cả góc nhìn per-ring và global.

### 8.1. Chỉ số kỹ thuật

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| Reliability | 4xx/5xx, timeout, request success rate | Ring candidate có lỗi tăng so với stable không? |
| Latency | p50/p95/p99 theo route | Nhóm khách hàng nào bị chậm hơn? |
| Capacity | CPU, memory, throttling, connection pool | Ring mới có gây quá tải dependency không? |
| Database | Query latency, lock, connection saturation | Tenant lớn có tạo tải bất thường không? |
| Queue | Lag, retry, dead-letter | Công việc nền của ring có bị tồn đọng không? |
| Pod health | Readiness, restart, OOM, pending | Candidate có ổn định trong cluster không? |
| Routing | Request count theo ring/backend/version | Request có tới đúng ring không? |

### 8.2. Chỉ số nghiệp vụ

Tùy module, có thể theo dõi:

- Tỷ lệ tạo hoặc xử lý giao dịch thành công.
- Tỷ lệ tác vụ hoàn tất trong SLA.
- Tỷ lệ đơn bị hủy, hoàn hoặc xử lý lại.
- Tỷ lệ lỗi tích hợp theo tenant.
- Số yêu cầu hỗ trợ hoặc khiếu nại theo ring.
- Tính đầy đủ và chính xác của dữ liệu.

Các metric cần có định nghĩa và mẫu số nhất quán. Ví dụ, so sánh tỷ lệ lỗi của một ring 3 tenant với ring 300 tenant mà không xét số request có thể gây hiểu nhầm.

### 8.3. Baseline theo ring

Tenant enterprise thường có traffic và cấu hình khác tenant nhỏ. Không nên so sánh trực tiếp p95 của hai ring nếu cơ cấu request khác nhau. Nên so sánh:

- Candidate với stable trong cùng tenant hoặc cùng phân khúc.
- Trước và sau phát hành trong cùng cluster và cùng khung thời gian.
- Cùng loại route, workload và mức tải.
- Chỉ số tổng hợp toàn hệ thống để phát hiện tác động lên dependency dùng chung.

Khi ring nhỏ có ít mẫu, dùng metric định tính, kiểm tra luồng nghiệp vụ và kéo dài thời gian quan sát thay vì kết luận chỉ từ một tỷ lệ có mẫu số rất nhỏ.

### 8.4. Guardrail và quyết định promote

Một ring chỉ được promote khi tất cả điều kiện bắt buộc đạt. Ví dụ:

~~~text
PROMOTE ring tiếp theo khi:
  - Candidate Ready và đủ capacity
  - Request được định tuyến đúng tenant/ring
  - Error rate và latency trong giới hạn
  - Không có lỗi dữ liệu hoặc phân quyền
  - Queue/database/shared dependency ổn định
  - Đủ mẫu hoặc đã hoàn tất các luồng nghiệp vụ cần kiểm tra
  - Owner ring xác nhận không có vấn đề chưa giải quyết

PAUSE khi:
  - Telemetry thiếu hoặc routing chưa xác minh
  - Chưa đủ mẫu
  - Có tín hiệu bất thường chưa rõ nguyên nhân

ROLLBACK ring hiện tại khi:
  - Hard guardrail vi phạm
  - Có lỗi dữ liệu, bảo mật hoặc nghiệp vụ nghiêm trọng
  - Candidate không thể phục hồi trong thời hạn đã đặt
~~~

Không tự động promote chỉ vì hết thời gian chờ. Nếu hệ thống quan sát không hoạt động, trạng thái an toàn là pause cho tới khi có bằng chứng.

## 9. Quản lý dữ liệu và dependency khi các ring chạy khác phiên bản

### 9.1. Database dùng chung

Nếu stable và candidate cùng truy cập một database, migration phải tương thích với cả hai phiên bản trong suốt thời gian mixed-version.

Dùng quy trình expand–migrate–contract:

1. **Expand:** thêm schema mới theo cách phiên bản cũ vẫn hoạt động.
2. **Migrate:** backfill dữ liệu và xác minh.
3. **Rollout:** mở candidate theo ring, giữ schema tương thích.
4. **Contract:** chỉ xóa schema cũ sau khi mọi ring đã chuyển và cửa sổ rollback kết thúc.

Nếu mỗi tenant có database riêng, có thể migrate theo ring tenant, nhưng phải quản lý version schema của từng tenant và xử lý tenant bị chậm hoặc migration thất bại. Nếu nhiều tenant dùng chung database, không được giả định có thể rollback schema riêng cho một tenant mà không ảnh hưởng tenant khác.

### 9.2. Cache và session

Cache key, session format và cookie có thể khác giữa phiên bản. Trong cửa sổ ring rollout:

- Duy trì định dạng session mà cả stable và candidate hiểu được.
- Version hóa cache key nếu schema cache thay đổi.
- Không để tenant đổi ring giữa một luồng nghiệp vụ nếu state chưa được đồng bộ.
- Xác định session affinity có giữ user ở backend cũ hay không.
- Kiểm tra cache invalidation và dữ liệu stale sau rollback.

### 9.3. Queue và background worker

Web request có thể được route theo tenant ring nhưng message được xử lý sau đó bởi worker ở một cluster khác. Nếu producer candidate phát message theo schema mới mà consumer stable không hiểu, lỗi có thể xuất hiện ngoài thời điểm request.

Cần gắn tenant, schema version và release context vào message theo hợp đồng đã định nghĩa. Consumer phải kiểm tra quyền và xử lý idempotent. Khi chỉ một phiên bản được phép thực hiện side effect cho tenant, cần một policy hoặc fencing mechanism rõ ràng để ngăn hai worker cùng xử lý.

### 9.4. Ngăn lỗi rò rỉ dữ liệu giữa tenant

Ring routing không được thay thế tenant isolation. Mọi truy vấn, cache key, object storage path và message handler vẫn phải kiểm tra tenant scope. Một lỗi routing có thể gửi request tới candidate, nhưng không được làm thay đổi tenant authorization.

Kiểm thử cần bao gồm:

- Tenant A không thể đọc dữ liệu tenant B.
- Header tenant giả mạo bị từ chối hoặc ghi đè bởi gateway tin cậy.
- Cache không dùng chung key giữa các tenant nếu dữ liệu cần cách ly.
- Background worker kiểm tra tenant context trước side effect.
- Rollback không làm mất mapping hoặc quyền truy cập của tenant.

## 10. Pause, promote và rollback theo ring

### 10.1. Promote từng ring

Một lần promote nên là một thao tác có thể audit:

1. Xác nhận ring hiện tại đạt guardrail.
2. Kiểm tra capacity của ring tiếp theo.
3. Xác định danh sách thành viên và ngoại lệ.
4. Cập nhật policy hoặc route cho release.
5. Xác minh request thực tế tới backend mục tiêu.
6. Theo dõi metric và luồng nghiệp vụ.
7. Ghi thời điểm, người phê duyệt và kết quả.

Không nên mở đồng thời nhiều ring nếu chưa có bằng chứng rằng các ring độc lập và dependency dùng chung còn đủ capacity.

### 10.2. Rollback một ring hay toàn bộ release?

Có thể rollback riêng ring nếu:

- Ring được định tuyến độc lập.
- Phiên bản stable còn tương thích với dữ liệu candidate đã ghi.
- Dependency dùng chung không bị ảnh hưởng theo cách lan sang ring khác.
- Các worker và side effect được giới hạn đúng ring.

Nếu lỗi nằm ở database migration, shared service, authorization hoặc cấu hình toàn cục, rollback riêng một ring có thể không đủ. Cần đánh giá phạm vi ảnh hưởng và có thể rollback toàn bộ release hoặc roll forward.

### 10.3. Runbook rollback ring tenant

| Bước | Hành động | Bằng chứng |
|---|---|---|
| 1 | Pause việc promote ring tiếp theo | Release policy ngừng tăng phạm vi |
| 2 | Xác định tenant/ring/version bị ảnh hưởng | Ring mapping và release ID |
| 3 | Kiểm tra stable có khỏe và tương thích dữ liệu | Health check, schema, session và queue |
| 4 | Chuyển tenant bị ảnh hưởng về stable | Routing policy được cập nhật |
| 5 | Xác minh request mới đi tới stable | Access log/version và synthetic request |
| 6 | Drain candidate và worker liên quan | Active request/stream/queue đã xử lý |
| 7 | Kiểm tra nghiệp vụ và dữ liệu | Giao dịch, record và metric phục hồi |
| 8 | Ghi nhận nguyên nhân, thời gian và quyết định | Incident/release record |

Nếu tenant có request đang xử lý hoặc kết nối dài, route mới không tự chuyển kết nối hiện tại. Cần drain theo giao thức và timeout. Không xóa candidate ngay sau khi đổi mapping.

## 11. Ví dụ kế hoạch ring cho dịch vụ SaaS

Giả sử dịch vụ billing có 500 tenant. Phiên bản 3.9.0 thay đổi cách tính hóa đơn và cần kiểm tra tenant có cấu hình thuế, tích hợp và khối lượng giao dịch khác nhau.

Một kế hoạch minh họa:

| Ring | Thành viên | Giới hạn | Mục tiêu |
|---|---|---|---|
| 0 | Nhân viên và tenant sandbox | Không có giao dịch thật | Kiểm tra logic và telemetry |
| 1 | 3 tenant preview đã opt-in | Tối đa 1% request | Kiểm tra luồng thật với dữ liệu được phép |
| 2 | 15 tenant nhỏ có cấu hình tiêu chuẩn | Tối đa 5% request | Xác nhận hành vi phổ biến và tải |
| 3 | 5 tenant lớn/enterprise | Tối đa 15% request | Kiểm tra tải, tích hợp và dữ liệu lớn |
| 4 | Các tenant còn lại | Tăng theo từng batch | Mở rộng phạm vi sau khi các ring trước đạt |

Con số chỉ mang tính minh họa. Ring 3 có 5 tenant nhưng có thể tạo phần lớn giao dịch; cần giới hạn traffic và theo dõi capacity thay vì chỉ đếm tenant. Nếu billing chạy batch theo chu kỳ tháng, phải quan sát ít nhất một luồng nghiệp vụ phù hợp hoặc dùng dữ liệu thử nghiệm tái hiện chu kỳ trước khi promote.

Kế hoạch cũng cần kiểm tra việc stable và candidate cùng đọc/ghi schema hóa đơn. Nếu candidate ghi một trường mới mà stable không hiểu, rollback ring 3 có thể thất bại. Migration phải mở rộng tương thích trước khi tenant thật được chuyển.

## 12. Bài thực hành: thiết kế và promote ring

### Mục tiêu

Thiết kế quy trình ring deployment cho một dịch vụ SaaS có nhiều tenant, sau đó triển khai candidate cho từng ring trong namespace hoặc môi trường cloud thử nghiệm. Người học cần chứng minh định tuyến đúng nhóm, thu thập metric theo ring và diễn tập rollback.

### Chuẩn bị

- Một service stable và một candidate có release ID/digest riêng.
- Danh sách tenant giả lập với thuộc tính phân khúc và mức tải.
- Một ring policy map tenant → ring cho release cụ thể.
- Gateway hoặc router có thể định tuyến theo tenant context đáng tin cậy.
- Service stable/candidate riêng.
- Dashboard có metric theo ring, version, tenant segment và dependency.
- Database/session/message contract tương thích giữa hai phiên bản.
- Runbook promote, pause và rollback.

### Các bước

1. Tạo 20 tenant giả lập: tenant nhỏ, vừa, enterprise và tenant có tích hợp đặc biệt.
2. Xác định thuộc tính và lý do chọn từng tenant vào ring 0, 1, 2 hoặc 3.
3. Tạo ring policy có release ID, owner, giới hạn thành viên, traffic cap và trạng thái.
4. Xác minh tenant ID được lấy từ identity đã xác thực; thử gửi header tenant giả mạo và xác nhận bị từ chối/ghi đè.
5. Deploy stable và candidate bằng digest riêng; xác nhận readiness và capacity.
6. Cấu hình router đưa ring 0 tới candidate, các ring khác tới stable.
7. Gửi request từ tenant thuộc mỗi ring; ghi response version và routing decision.
8. Theo dõi error rate, latency, database/queue usage và business metric theo ring.
9. Promote ring 1 sau khi đạt guardrail; xác minh mapping và request thực tế.
10. Tạo một lỗi có kiểm soát chỉ ảnh hưởng ring 2; pause ring tiếp theo và quyết định rollback.
11. Chuyển ring 2 về stable; xác minh request, session, dữ liệu và worker.
12. Kiểm tra ring khác không bị ảnh hưởng bởi rollback cục bộ.
13. Tổng hợp thời gian promote, thời gian hội tụ, blast radius và kết quả.

### Bảng ghi kết quả

| Ring | Số tenant | Traffic thực tế | Candidate version | Error rate | p95 latency | DB/queue health | Quyết định |
|---|---:|---:|---|---:|---:|---|---|
| 0 – Internal |  |  |  |  |  |  |  |
| 1 – Preview |  |  |  |  |  |  |  |
| 2 – Standard |  |  |  |  |  |  |  |
| 3 – Complex |  |  |  |  |  |  |  |

### Câu hỏi phân tích

- Vì sao một ring gồm 5 tenant có thể tạo nhiều traffic hơn ring gồm 20 tenant?
- Tenant ID nên được lấy từ đâu và vì sao không tin header do client tự gửi?
- Khi một tenant đổi ring, session và request đang chạy được xử lý thế nào?
- Nếu tenant dùng chung database, rollback một tenant có thể ảnh hưởng tenant khác không?
- Nếu một cluster ring hoạt động tốt, điều đó chứng minh region khác an toàn chưa?
- Khi nào nên rollback riêng một ring và khi nào cần rollback toàn bộ release?
- Làm sao chứng minh routing đúng ring thay vì chỉ nhìn cấu hình policy?
- Cần bao nhiêu mẫu và bao lâu để đánh giá một tenant có traffic thấp?

### Tiêu chí hoàn thành

- Có ring map và lý do phân nhóm rõ ràng.
- Có tenant identity đáng tin cậy và routing decision có thể audit.
- Request được xác minh đi đúng stable/candidate theo ring.
- Có metric per-ring và global, có phân tích theo traffic thực tế.
- Guardrail và điều kiện promote/pause/rollback được định nghĩa.
- Diễn tập rollback một ring và xác nhận dữ liệu/session/worker.
- Giải thích được giới hạn của ring theo tenant, phân khúc và cluster.

## 13. Checklist trước khi mở ring tiếp theo

- [ ] Ring membership và tiêu chí phân loại đã được xác định.
- [ ] Có owner, release ID và thời điểm hiệu lực cho từng ring.
- [ ] Tenant identity được lấy từ nguồn đã xác thực.
- [ ] Client không thể tự giả mạo tenant hoặc ring header.
- [ ] Routing có thể kiểm tra bằng request thực tế và log.
- [ ] Candidate dùng artifact digest đã được phê duyệt.
- [ ] Ring tiếp theo đủ capacity theo request/concurrency thực tế.
- [ ] Có metric per-ring, per-version và global.
- [ ] Baseline so sánh cùng phân khúc và loại workload.
- [ ] Database, cache, session, queue và API tương thích giữa phiên bản.
- [ ] Tenant isolation và authorization vẫn được kiểm tra ở mọi service.
- [ ] Có traffic cap và giới hạn blast radius.
- [ ] Có điều kiện promote, pause, abort và rollback.
- [ ] Đã diễn tập rollback riêng ring và đánh giá tác động shared dependency.
- [ ] Có kế hoạch giữ stable/candidate và dữ liệu quan sát trong cửa sổ rollback.

## 14. Tự đánh giá

Người học hoàn thành bài khi có thể chọn cách chia ring theo tenant, phân khúc khách hàng hoặc cụm vận hành dựa trên rủi ro và tính đại diện. Người học phải mô tả được cách xác định membership, định tuyến bằng identity đáng tin cậy, quan sát metric theo ring và mở rộng có điều kiện.

**Sai lầm cần tránh:** coi số tenant bằng tỷ lệ traffic; dùng header do client tự gửi để quyết định tenant; dùng Kubernetes labels như một cơ chế authorization; promote cluster ít tải rồi suy ra mọi region đều an toàn; bỏ qua worker và dependency dùng chung; hoặc cho rằng rollback selector sẽ chuyển các kết nối đang mở ngay lập tức.

Kết quả cuối cùng là một kế hoạch ring deployment có thứ tự mở rộng, membership rõ ràng, giới hạn traffic, guardrail, bằng chứng định tuyến và runbook rollback. Nhờ đó, nhóm có thể đưa phiên bản mới tới các nhóm khách hàng hoặc cụm vận hành theo cách có thể quan sát, kiểm soát và giải thích được.

