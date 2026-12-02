# So sánh triển khai theo vòng với Canary theo tỷ lệ lưu lượng

## 1. Hai cách mở rộng phạm vi phát hành

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Ring deployment và Canary đều là cách phát hành dần, nhưng chúng tổ chức mức tiếp xúc với phiên bản mới theo hai góc nhìn khác nhau.

- **Ring deployment (triển khai theo vòng)** chia người dùng, tenant, thiết bị, khu vực hoặc cụm môi trường thành các nhóm có phạm vi và mức rủi ro tăng dần. Nhóm nhỏ hơn được cập nhật trước; khi có đủ bằng chứng, nhóm tiếp theo mới được cập nhật.
- **Canary theo tỷ lệ lưu lượng** định tuyến một tỷ lệ request hoặc traffic đến phiên bản mới, ví dụ 1%, 5%, 10% rồi tăng dần. Phần traffic còn lại tiếp tục đến phiên bản ổn định.

Ring thường trả lời câu hỏi: **nhóm nào được cập nhật trước và nhóm nào sẽ được cập nhật tiếp theo?** Canary theo tỷ lệ trả lời: **bao nhiêu traffic được phép đi tới phiên bản mới ở thời điểm này?** Hai cách có thể kết hợp, nhưng không nên nhầm nhóm người dùng với phần trăm request.

Sau bài học, bạn có thể phân biệt cohort/ring với weighted traffic, lựa chọn cách rollout theo cấu trúc người dùng và kiến trúc hệ thống, thiết kế điều kiện promote giữa các vòng, kiểm soát routing trên Kubernetes hoặc cloud, theo dõi tác động và rollback đúng phạm vi.

## 2. Ring deployment hoạt động như thế nào?

Một ring là một nhóm đã được xác định trước. Các ring được sắp xếp theo thứ tự từ phạm vi nhỏ, dễ kiểm soát đến phạm vi lớn hơn. Mỗi ring nhận phiên bản mới sau khi ring trước đáp ứng điều kiện sức khỏe và kiểm tra nghiệp vụ.

Ví dụ một dịch vụ B2B có thể chia nhóm như sau:

| Vòng | Nhóm nhận bản mới | Mục tiêu |
| --- | --- | --- |
| Ring 0 | Nhân viên nội bộ và tài khoản thử nghiệm | Kiểm tra luồng chính trong điều kiện thật nhưng có hỗ trợ trực tiếp |
| Ring 1 | Một số tenant đối tác đã đăng ký tham gia | Kiểm tra dữ liệu và hành vi của khách hàng có mức rủi ro thấp |
| Ring 2 | Một nhóm tenant đại diện theo ngành/khu vực | Kiểm tra tính đa dạng về cấu hình, tải và tích hợp |
| Ring 3 | Phần lớn tenant còn lại | Mở rộng sau khi có đủ bằng chứng ở các nhóm trước |
| Ring 4 | Toàn bộ phạm vi còn lại | Hoàn tất phát hành và theo dõi ổn định |

Các vòng không nhất thiết có kích thước bằng nhau. Ring 0 có thể chỉ có vài tài khoản, Ring 1 có thể gồm một số tenant, còn ring cuối bao phủ phần lớn người dùng. Mỗi ring có thể được giữ lại, mở rộng, tạm dừng hoặc rollback theo một quyết định riêng.

Điểm cốt lõi của ring là **thành viên được xác định theo cohort hoặc ranh giới vận hành**, ví dụ danh sách tenant, vùng địa lý, nhóm thiết bị, cluster hoặc nhóm nhân viên. Khi một tenant đã vào ring 1, các request của tenant đó thường tiếp tục được xử lý bởi phiên bản đã được chỉ định, nhằm giữ trải nghiệm nhất quán.

## 3. Canary theo tỷ lệ lưu lượng hoạt động như thế nào?

Canary theo tỷ lệ dùng bộ định tuyến để phân chia traffic giữa phiên bản cũ và phiên bản mới. Ví dụ:

| Giai đoạn | v1 ổn định | v2 Canary |
| --- | ---: | ---: |
| Bắt đầu | 99% | 1% |
| Mở rộng 1 | 95% | 5% |
| Mở rộng 2 | 90% | 10% |
| Mở rộng 3 | 75% | 25% |
| Mở rộng 4 | 50% | 50% |
| Hoàn tất | 0% | 100% |

Tỷ lệ thường được cấu hình ở Gateway, Ingress controller, service mesh hoặc cloud load balancer. Bộ định tuyến có thể phân phối theo request, connection, cookie hoặc thuật toán cụ thể. Vì vậy, tỷ lệ cấu hình không nhất thiết bằng tỷ lệ user, session hay giao dịch thực tế.

Ví dụ 5% request không có nghĩa 5% người dùng trải nghiệm v2. Một người có thể gửi nhiều request và một số request có thể được retry hoặc đi qua kết nối dài. Nếu cần giữ phiên bản nhất quán theo user/tenant, cần routing có tính ổn định theo key hoặc cohort.

## 4. So sánh Ring và Canary theo tỷ lệ traffic

| Tiêu chí | Ring deployment | Canary theo tỷ lệ lưu lượng |
| --- | --- | --- |
| Đơn vị mở rộng | Nhóm user, tenant, thiết bị, region, cluster hoặc môi trường | Request, connection, session hoặc tỷ lệ traffic theo khả năng router |
| Cách xác định phạm vi | Danh sách/điều kiện cohort được định nghĩa trước | Trọng số hoặc rule định tuyến được điều chỉnh theo giai đoạn |
| Tính ổn định nhóm | Thường cố định theo ring để giữ trải nghiệm nhất quán | Có thể ổn định hoặc thay đổi tùy thuật toán routing |
| Mục tiêu nổi bật | Kiểm tra theo từng nhóm có đặc điểm và mức rủi ro khác nhau | Kiểm tra hành vi phiên bản mới trên một phần traffic thật |
| Tốc độ mở rộng | Theo từng vòng và điều kiện chuyển vòng | Có thể tăng/giảm trọng số nhanh |
| Tính đại diện | Phụ thuộc cách chọn ring; ring đầu có thể không đại diện toàn bộ population | Có thể gần đại diện hơn nếu phân phối ngẫu nhiên đúng, nhưng tỷ lệ request không bảo đảm tỷ lệ user |
| Phạm vi rollback | Có thể quay lại một ring hoặc dừng trước khi cập nhật ring kế tiếp | Có thể đưa tỷ lệ v2 về 0 hoặc giảm xuống mức thấp |
| Yêu cầu routing | Cần nhận diện và giữ cohort/ring | Cần hỗ trợ weighted routing hoặc cơ chế chia traffic tương đương |
| Phân tích dữ liệu | So sánh theo ring, tenant, region hoặc loại thiết bị | So sánh theo version, tỷ lệ traffic, route và cohort nếu có |
| Rủi ro chính | Ring đầu chọn sai nhóm, bỏ sót đặc điểm của ring sau hoặc thành viên bị phân loại sai | Tỷ lệ traffic không phản ánh user; lỗi dùng chung có thể vượt phần Canary |

Ring và Canary đều thuộc progressive delivery. Ring nhấn mạnh thứ tự và ranh giới nhóm; Canary theo tỷ lệ nhấn mạnh mức traffic được phân phối tới phiên bản mới. Một triển khai có thể dùng ring để chọn tenant được tham gia và dùng tỷ lệ Canary bên trong ring đó để tăng request tới v2.

## 5. Khi nào nên chọn Ring deployment?

Ring phù hợp khi người dùng hoặc workload có thể chia thành các nhóm có ý nghĩa vận hành và cần trải nghiệm nhất quán trong từng nhóm.

Các tình huống thường gặp:

- **SaaS nhiều tenant:** cập nhật tenant nội bộ, tenant đối tác, nhóm khách hàng đại diện rồi mới mở rộng.
- **Ứng dụng doanh nghiệp:** phát hành trước cho một phòng ban hoặc đơn vị đã sẵn sàng hỗ trợ, sau đó tới các đơn vị khác.
- **Thiết bị/agent phân tán:** cập nhật một nhóm thiết bị, site hoặc khu vực trước; kiểm tra telemetry và khả năng kết nối trước khi mở rộng.
- **Hạ tầng nhiều cluster/region:** cập nhật một cluster hoặc region, quan sát khả năng tương thích và sự cố vùng trước khi triển khai nơi khác.
- **Tích hợp có mức rủi ro khác nhau:** bắt đầu với tenant có cấu hình đơn giản và khả năng phối hợp cao, sau đó mở tới nhóm tích hợp phức tạp.

Ring đặc biệt hữu ích khi lỗi phụ thuộc vào cấu hình hoặc môi trường của một nhóm. Ví dụ một phiên bản agent có thể hoạt động tốt trên Linux nhưng lỗi trên một nhóm Windows cũ. Chia ring theo nền tảng giúp phát hiện khác biệt trước khi cập nhật toàn bộ thiết bị.

Tuy nhiên, không nên mặc định ring 0 hoặc ring nội bộ đại diện cho mọi khách hàng. Nhân viên có thể dùng tài khoản, dữ liệu, quyền và luồng nghiệp vụ đơn giản hơn. Ring cần bao phủ các nhóm có rủi ro khác nhau trước khi hoàn tất.

## 6. Khi nào nên chọn Canary theo tỷ lệ traffic?

Canary theo tỷ lệ phù hợp khi:

- Hệ thống có Gateway, service mesh hoặc load balancer hỗ trợ weighted routing.
- Có lượng request đủ lớn để so sánh v1 và v2 trong cùng khoảng thời gian.
- Ứng dụng stateless hoặc có thể xử lý an toàn khi request được chia giữa hai phiên bản.
- Nhóm muốn tăng dần mức tải lên phiên bản mới để quan sát latency, lỗi, saturation và khả năng chịu tải.
- Có thể đưa traffic v2 về 0 nhanh chóng khi guardrail bị vi phạm.

Canary theo tỷ lệ thường hiệu quả với API có lưu lượng lớn, workload stateless và metric theo release rõ ràng. Nhưng cần xem xét sticky session, retry, long-lived connection, websocket, gRPC stream và request có side effect. Nếu mỗi request của một user có thể tới phiên bản khác nhau, hành vi ứng dụng và dữ liệu phải tương thích trong thời gian overlap.

## 7. Chọn Ring hay Canary: ma trận quyết định

| Đặc điểm hệ thống/thay đổi | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Nhiều tenant có cấu hình và tích hợp khác nhau | Ring theo tenant | Kiểm tra lần lượt các nhóm có đặc điểm thực tế khác nhau |
| API stateless, traffic lớn, cần tăng tải dần | Canary theo tỷ lệ | Dễ điều chỉnh exposure và so sánh metric theo version |
| Ứng dụng desktop/agent cập nhật theo thiết bị hoặc site | Ring theo thiết bị/site | Thành viên có định danh ổn định, có thể theo dõi trạng thái cập nhật |
| Hệ thống nhiều region/cluster | Ring theo region/cluster | Phát hiện vấn đề phụ thuộc topology hoặc cấu hình vùng |
| Cần thử tenant nội bộ trước, sau đó kiểm tra tải trong nhóm | Ring + Canary | Ring chọn population; Canary điều khiển tỷ lệ request bên trong population |
| Thay đổi có rủi ro cao với dữ liệu chung | Ring nhỏ hoặc Canary rất nhỏ sau khi kiểm tra tương thích | Giới hạn exposure, đồng thời theo dõi tác động lên dữ liệu dùng chung |
| Traffic thấp, không đủ mẫu theo phần trăm | Ring theo cohort có mục tiêu hoặc test bổ sung | Có thể chủ động chọn nhóm đủ điều kiện; vẫn cần kiểm tra tính đại diện |
| Không thể nhận diện user/tenant ổn định | Canary theo request hoặc connection nếu phù hợp | Ring theo cohort có thể không duy trì được membership |

Quyết định cuối cùng phải tính đến cách dữ liệu được chia sẻ. Nếu v2 ghi database mà v1 đọc, một ring nhỏ vẫn có thể ảnh hưởng user ở ring chưa cập nhật. Nếu Canary chỉ nhận 1% request nhưng chạy migration hoặc tạo tải lớn trên dependency dùng chung, blast radius vẫn có thể vượt 1%.

## 8. Thiết kế các vòng rollout có ý nghĩa

Không chia ring chỉ dựa trên số lượng người dùng. Hãy chọn thuộc tính liên quan đến rủi ro của thay đổi.

### 8.1. Chọn tiêu chí tạo ring

Các thuộc tính thường dùng:

- Mức độ tin cậy và khả năng phối hợp: nội bộ, đối tác, khách hàng tham gia sớm.
- Mức độ quan trọng nghiệp vụ: workload không critical trước, workload critical sau.
- Cấu hình kỹ thuật: hệ điều hành, phiên bản client, loại database, plugin hoặc integration.
- Địa lý/hạ tầng: region, site, cluster, zone hoặc network segment.
- Quy mô và tải: tenant nhỏ trước, tenant có tải cao sau, nếu nhóm nhỏ vẫn đủ đại diện.
- Đặc điểm dữ liệu: loại workflow, loại giao dịch, trạng thái dữ liệu hoặc mức độ phức tạp.

Không chọn ring chỉ vì nhóm đầu dễ tiếp cận. Cần đưa những nhóm có thể phơi bày rủi ro quan trọng vào kế hoạch, dù không nhất thiết phải đưa họ vào ring đầu tiên.

### 8.2. Đặt điều kiện chuyển vòng

Mỗi ring cần có:

1. Danh sách thành viên hoặc rule xác định membership.
2. Phiên bản và cấu hình được triển khai.
3. Cửa sổ quan sát đủ bao phủ hành vi liên quan.
4. Metric kỹ thuật và nghiệp vụ cùng guardrail.
5. Điều kiện promote sang ring tiếp theo.
6. Điều kiện hold, remove khỏi ring hoặc rollback.
7. Owner theo dõi và người có quyền quyết định.

Ví dụ bảng kế hoạch:

| Ring | Phạm vi | Cửa sổ quan sát | Điều kiện promote |
| --- | --- | --- | --- |
| 0 | Nhân viên nội bộ | Một chu kỳ smoke và luồng chính | Không có lỗi critical; log/metric và support channel hoạt động |
| 1 | 5 tenant đối tác | Ít nhất một chu kỳ nghiệp vụ phù hợp | Không vi phạm SLO; dữ liệu và integration đúng |
| 2 | 20 tenant đại diện | Qua giờ cao điểm hoặc chu kỳ batch cần thiết | Metric theo loại tenant ổn định; không có lỗi cấu hình phổ biến |
| 3 | 50% tenant còn lại | Theo cửa sổ được định trước | Capacity và dependency đủ; không có cohort quan trọng bị ảnh hưởng |
| 4 | Tất cả tenant | Sau khi mở rộng | Hoàn tất rollout, theo dõi hậu triển khai và đóng release |

Số tenant và thời gian trong ví dụ chỉ để minh họa. Hãy chọn số lượng theo mức độ đa dạng, traffic và thời gian cần thiết để quan sát nghiệp vụ.

## 9. Giữ membership và routing nhất quán

Với Ring, một user hoặc tenant nên tiếp tục thuộc cùng ring trong thời gian rollout trừ khi có quyết định chuyển nhóm. Nếu membership thay đổi theo từng request, người dùng có thể thấy hành vi không nhất quán và dữ liệu phân tích bị trộn.

Các cách xác định membership:

- Danh sách allowlist/denylist có kiểm soát cho ring nội bộ hoặc early adopter.
- Thuộc tính tenant/user được lưu trong hệ thống quản lý rollout.
- Hash ổn định của ID để gán cohort theo tỷ lệ, nếu cần phân bổ ngẫu nhiên có thể tái lập.
- Label hoặc metadata của thiết bị/site/cluster trong hệ thống quản lý fleet.
- Feature flag targeting rule có version và audit.

Không dùng header do client tự gửi làm nguồn tin cậy duy nhất để cấp quyền vào ring đặc quyền. Membership cần được xác thực từ identity hoặc metadata phía server.

Khi chuyển tenant từ ring này sang ring khác, ghi lại thời điểm và version. Nếu tenant đang có session, job hoặc giao dịch dài, xác định cách drain hoặc xử lý để tránh một workflow bắt đầu ở v1 nhưng tiếp tục ở v2 mà không tương thích.

## 10. Triển khai Ring trên Kubernetes hoặc cloud

Kubernetes không có một trường Deployment strategy chuẩn tên `Ring`. Ring thường được điều phối bởi CI/CD hoặc GitOps, kết hợp namespace/cluster, labels, feature flag và routing. Cần tự định nghĩa membership, thứ tự promote và điều kiện dừng trong pipeline hoặc hệ thống rollout.

### 10.1. Ring theo namespace hoặc cluster

Với một dịch vụ chạy ở nhiều cluster, pipeline có thể deploy cùng image digest lần lượt tới `ring-0`, `ring-1`, `ring-2`. Mỗi cluster/namespace có thể có cấu hình riêng, nhưng artifact phải được cố định để tránh triển khai các binary khác nhau giữa các vòng.

Ví dụ cấu hình metadata cho Deployment ở ring 0:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: ring-0
  labels:
    app: checkout
    rollout-ring: ring-0
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout
      rollout-ring: ring-0
  template:
    metadata:
      labels:
        app: checkout
        rollout-ring: ring-0
        version: v42
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout@sha256:REPLACE_WITH_IMMUTABLE_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

Label giúp truy vấn và quản lý workload, nhưng **label tự nó không giới hạn traffic**. Cần cấu hình Service/Gateway hoặc routing layer chỉ đưa traffic của ring 0 tới đúng backend. Khi deploy ring 1, dùng cùng image digest đã được kiểm chứng và thay đổi target cluster/namespace theo kế hoạch.

### 10.2. Ring theo tenant bằng feature flag

Với SaaS multi-tenant, tất cả tenant có thể dùng chung Deployment nhưng feature flag quyết định tenant nào nhận hành vi mới. Ví dụ:

```yaml
key: checkout.release-v42
type: release
owner: checkout-service-team
default_value: false
targeting:
  ring-0:
    tenant_ids: [internal-demo, qa-tenant]
  ring-1:
    tenant_ids: [partner-101, partner-205]
  ring-2:
    segment: representative-tenants
```

Đây là metadata minh họa, không phải schema chuẩn của mọi flag provider. Cần bảo đảm tenant ID được xác thực ở server, targeting có audit, assignment ổn định và có cách tắt toàn bộ release flag. Nếu flag provider không truy cập được, fallback phải theo chính sách đã định trước.

### 10.3. Canary theo tỷ lệ bên trong một ring

Nếu ring 1 gồm một nhóm tenant đã chọn, Gateway có thể phân phối một phần request của chính nhóm đó tới v2. Ví dụ 10% request của ring 1 đi tới v2, 90% còn lại tới v1. Khi đạt guardrail, có thể tăng lên 50% rồi 100% trong ring 1, sau đó mới đưa ring 2 vào.

Mô hình này giúp vừa kiểm tra một nhóm có membership ổn định, vừa kiểm soát mức traffic tới phiên bản mới. Cần đo cả:

- Tỷ lệ tenant thực sự thuộc ring.
- Tỷ lệ request thực tế v2 nhận trong ring đó.
- Lỗi/latency theo ring và version.
- Tác động lên dependency dùng chung của cả hệ thống.

## 11. Ví dụ Canary weighted routing trên Kubernetes

Kubernetes Service mặc định phân phối request tới các endpoint được chọn, nhưng không cung cấp weighted HTTP routing tổng quát giữa hai Deployment. Có thể dùng Gateway API implementation, Ingress controller, service mesh hoặc cloud load balancer có hỗ trợ trọng số.

Ví dụ khái niệm với Gateway API `HTTPRoute`, route 95% traffic tới v1 và 5% tới v2:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-canary
  namespace: demo
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - backendRefs:
        - name: checkout-v1
          port: 80
          weight: 95
        - name: checkout-v2
          port: 80
          weight: 5
```

Đây là ví dụ routing theo trọng số, không phải cấu hình ring hoàn chỉnh. Muốn áp dụng cho một ring, cần thêm rule match theo hostname, header/identity đã được xác thực hoặc Gateway riêng cho ring đó. Xác minh Gateway controller hỗ trợ các field và hành vi cần thiết; kiểm tra request count thực tế vì connection reuse, retry và session affinity có thể làm tỷ lệ quan sát khác tỷ lệ cấu hình.

## 12. Quan sát và điều kiện promote

Không promote chỉ vì ring hiện tại hoặc Canary nhỏ không báo lỗi. Cần xác nhận dữ liệu quan sát đủ mới, đủ mẫu và bao phủ đặc điểm của nhóm đang thử.

| Nhóm tín hiệu | Chỉ báo | Cách dùng |
| --- | --- | --- |
| Release health | Ready replicas, restart, OOM, startup/readiness failure | Xác nhận workload mới hoạt động |
| Reliability | 5xx, timeout, retry, crash | Phát hiện lỗi ứng dụng |
| Performance | p50/p95/p99, throughput, CPU/memory, throttling | Kiểm tra tải và latency |
| Dependency | DB connection/lock/query, cache, queue, external API | Phát hiện tác động dùng chung vượt cohort |
| Business | Đơn thành công, thanh toán, sai lệch dữ liệu, workflow hoàn tất | Xác nhận nghiệp vụ đúng |
| Cohort | Ring ID, tenant/region/device type, version | Phát hiện lỗi chỉ xuất hiện ở nhóm cụ thể |
| Data quality | Freshness, sample count, missing series, routing share | Đảm bảo quyết định dựa trên dữ liệu hợp lệ |

Với Ring, so sánh ring hiện tại với baseline phù hợp và các ring đã phát hành. Với Canary theo tỷ lệ, tách metric v1/v2 và kiểm tra tỷ lệ traffic thực tế. Trong cả hai cách, theo dõi v1 vì phiên bản cũ có thể bị ảnh hưởng bởi database, cache hoặc dependency dùng chung.

### 12.1. Điều kiện promote

Trước khi chuyển ring hoặc tăng trọng số, xác nhận:

- Đúng image digest, cấu hình và phạm vi cohort.
- Đủ thời gian và số mẫu để bao phủ các luồng quan trọng.
- Không có guardrail critical bị vi phạm.
- Metric nghiệp vụ và dữ liệu không có sai lệch chưa giải thích.
- Dependency dùng chung còn đủ capacity.
- Không có cohort quan trọng bị lỗi bị che bởi metric tổng hợp.
- Có người chịu trách nhiệm và rollback đã sẵn sàng.

Nếu dữ liệu thiếu hoặc mâu thuẫn, giữ nguyên giai đoạn và điều tra; không coi “không thấy lỗi” là bằng chứng an toàn khi telemetry không hoạt động.

## 13. Rủi ro và giới hạn của Ring deployment

### 13.1. Ring đầu không đại diện cho nhóm sau

Nhân viên nội bộ có thể dùng ít tính năng, có quyền cao hơn hoặc dữ liệu đơn giản hơn khách hàng. Một ring nội bộ thành công không đảm bảo ring có tích hợp phức tạp sẽ thành công. Chọn ring theo rủi ro và độ đa dạng, không chỉ theo sự thuận tiện.

### 13.2. Membership sai hoặc thay đổi ngoài ý muốn

Nếu tenant bị gán nhầm ring hoặc membership thay đổi giữa các request, một nhóm có thể nhận code chưa được duyệt. Cần xác thực rule, audit thay đổi và kiểm tra routing thực tế theo tenant/user.

### 13.3. Dữ liệu và dependency dùng chung

Ring nhỏ không cách ly được migration database, cache namespace dùng chung, queue consumer hoặc quota API ngoài. Một thao tác của ring 0 có thể ảnh hưởng ring 3. Phải kiểm tra compatibility hai chiều giữa phiên bản mới/cũ và kiểm soát write path.

### 13.4. Thời gian rollout kéo dài

Nếu mỗi ring cần quan sát một chu kỳ nghiệp vụ dài, rollout có thể kéo dài. Cần tính thời gian, chi phí duy trì nhiều phiên bản, rủi ro drift cấu hình và thời hạn hỗ trợ. Không rút ngắn cửa sổ quan sát nếu lỗi có độ trễ lớn như batch, đối soát hoặc queue.

### 13.5. Canary percentage có thể gây hiểu nhầm

Tỷ lệ request không bằng tỷ lệ người dùng, tenant hay giao dịch. Nếu request của cùng một user đi tới cả v1 và v2, kết quả có thể không nhất quán. Dùng sticky routing hoặc stable cohort khi nghiệp vụ yêu cầu, và đo actual exposure.

## 14. Rollback theo Ring và theo tỷ lệ Canary

### 14.1. Rollback theo Ring

Khi phát hiện lỗi ở ring hiện tại:

1. Dừng promote sang ring tiếp theo.
2. Xác định phạm vi ring bị ảnh hưởng và thời điểm bắt đầu.
3. Đưa cohort/ring đó về phiên bản ổn định hoặc tắt feature flag tương ứng.
4. Xác minh membership/routing thực tế đã quay lại đúng.
5. Kiểm tra dữ liệu, queue, cache và side effect do phiên bản mới tạo ra.
6. Chỉ tiếp tục các ring khác khi đã hiểu phạm vi lỗi và chứng minh chúng không bị ảnh hưởng.

Không nhất thiết rollback tất cả ring nếu lỗi chỉ giới hạn trong một cohort và các nhóm khác chưa bị ảnh hưởng. Tuy nhiên, nếu lỗi liên quan đến database/schema hoặc dependency dùng chung, cần đánh giá toàn hệ thống trước khi giữ các ring khác tiếp tục chạy.

### 14.2. Rollback Canary theo tỷ lệ

Với weighted routing, đưa trọng số v2 về 0 hoặc mức an toàn đã định. Xác minh gateway không còn gửi request mới đến v2, nhưng vẫn kiểm tra request đang mở và worker. Nếu v2 đã ghi dữ liệu, v1 phải tương thích với các thay đổi đó hoặc cần forward-fix/compensation.

### 14.3. Rollback kết hợp

Nếu dùng Ring + Canary, dừng mở rộng cả hai chiều: không đưa thêm tenant vào ring mới và không tăng trọng số v2 trong ring hiện tại. Có thể đưa tỷ lệ v2 trong ring hiện tại về 0, giữ các ring chưa tham gia ở v1, sau đó xử lý dữ liệu và dependency.

Rollback routing không tự hoàn tác migration, event, cache, thanh toán hoặc tác vụ ngoài. Runbook phải bao gồm cả workload, traffic và dữ liệu.

## 15. Bài thực hành: phát hành checkout tới các ring

Một nền tảng SaaS có 120 tenant. `checkout-api` v42 thay đổi logic tính phí vận chuyển và nâng phiên bản thư viện xử lý địa chỉ. Các tenant có cấu hình thuế, địa chỉ và tích hợp thanh toán khác nhau. Gateway hỗ trợ weighted routing; feature flag provider hỗ trợ targeting theo tenant ID. Database dùng chung cho mọi tenant.

Hãy lập kế hoạch rollout:

1. Chia tenant thành các ring theo mức độ rủi ro và độ đa dạng cấu hình.
2. Xác định ring 0 gồm nhân viên nội bộ hay tenant thử nghiệm; giải thích giới hạn tính đại diện.
3. Quyết định có dùng Canary theo tỷ lệ bên trong mỗi ring hay không.
4. Xác định metric release, metric nghiệp vụ và dependency cần theo dõi.
5. Kiểm tra v41 đọc được dữ liệu mà v42 có thể ghi; xác định migration/cache/event có dùng chung không.
6. Đặt điều kiện promote, hold và rollback cho từng ring.
7. Viết cách xác minh membership và routing thực tế theo tenant.
8. Xử lý tình huống ring 1 ổn định nhưng ring 2 gặp lỗi với một loại integration.
9. Xử lý tình huống v42 làm database lock tăng, ảnh hưởng cả tenant chưa vào ring.

### Hướng giải quyết tham khảo

Có thể chia ring 0 thành nhân viên nội bộ và tenant QA; ring 1 là một số tenant đối tác có cấu hình đơn giản; ring 2 gồm tenant đại diện có nhiều loại thuế/địa chỉ; ring 3 là nhóm còn lại; ring 4 là toàn bộ tenant. Chọn số lượng cụ thể dựa trên traffic và khả năng hỗ trợ.

Trong mỗi ring, có thể route một phần request tới v42 trước, ví dụ 10%, rồi tăng lên 50% và 100% khi guardrail đạt. Nhưng phải giữ tenant membership ổn định và đảm bảo các request trong cùng workflow không bị chia phiên bản ngoài ý muốn. Theo dõi 5xx, p95/p99, tỷ lệ checkout hoàn tất, sai lệch phí, lỗi payment, database lock/connection và lỗi theo loại integration.

Nếu ring 2 lỗi với một integration cụ thể, dừng promote ring 3, tách cohort lỗi, rollback tenant bị ảnh hưởng hoặc tắt flag cho integration đó. Nếu database lock tăng ảnh hưởng cả tenant chưa vào ring, đây là tác động dùng chung: dừng toàn bộ rollout, giảm hoặc dừng tác vụ gây lock và xử lý database trước khi tiếp tục. Không giả định ring chưa cập nhật thì không thể bị ảnh hưởng.

## 16. Checklist trước khi chọn Ring hoặc Canary

- [ ] Đã xác định đơn vị rollout: tenant, user, device, region, cluster hay request.
- [ ] Đã chọn tiêu chí chia ring có liên quan đến rủi ro và mức độ đa dạng.
- [ ] Membership ổn định, được xác thực và có audit.
- [ ] Đã phân biệt tỷ lệ tenant/user với tỷ lệ request/traffic.
- [ ] Đã kiểm tra sticky session, long-lived connection, retry và workflow nhiều bước.
- [ ] Đã xác nhận routing hỗ trợ đúng cách rollout dự kiến.
- [ ] Đã kiểm tra tương thích dữ liệu giữa phiên bản cũ và mới trong thời gian overlap.
- [ ] Có metric theo ring, version, cohort và dependency dùng chung.
- [ ] Có minimum sample/cửa sổ quan sát phù hợp với từng nhóm.
- [ ] Có điều kiện promote, hold và rollback rõ ràng cho từng giai đoạn.
- [ ] Có cách dừng mở rộng và đưa traffic/cohort về phiên bản ổn định.
- [ ] Đã xác định side effect và quy trình xử lý dữ liệu sau rollback.

Ring deployment tổ chức phát hành theo các nhóm có membership và thứ tự rõ ràng; Canary theo tỷ lệ traffic điều khiển lượng request được gửi đến phiên bản mới. Ring phù hợp khi cần kiểm tra theo tenant, thiết bị, region hoặc cluster có đặc điểm khác nhau. Canary theo tỷ lệ phù hợp khi muốn tăng dần tải trên phiên bản mới và có hạ tầng routing cùng telemetry đủ tốt. Khi cần vừa chọn nhóm người dùng cụ thể vừa kiểm soát tải trong nhóm đó, có thể kết hợp hai cách. Trong mọi trường hợp, quyết định mở rộng phải dựa trên health, dữ liệu nghiệp vụ, tính tương thích và ảnh hưởng của dependency dùng chung.
