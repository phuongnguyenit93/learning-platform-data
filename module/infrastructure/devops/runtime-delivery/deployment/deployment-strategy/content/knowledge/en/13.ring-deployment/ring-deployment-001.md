# Hiểu triển khai theo vòng (ring deployment) và phạm vi từng nhóm nhận trước

**Ring deployment** (triển khai theo vòng) là cách phát hành một phiên bản mới lần lượt tới các nhóm mục tiêu đã xác định trước. Nhóm đầu tiên thường nhỏ và có khả năng phản hồi nhanh, chẳng hạn nhân viên nội bộ hoặc môi trường pilot. Sau khi phiên bản vượt qua các điều kiện kiểm tra, nhóm vận hành mở rộng sang các nhóm lớn hơn, đại diện hơn, rồi mới phát hành cho toàn bộ đối tượng.

Điểm quan trọng của ring deployment là mỗi vòng có **phạm vi người nhận và mục đích riêng**. Vòng đầu giúp phát hiện lỗi khởi động và lỗi chức năng cơ bản; vòng pilot kiểm tra với cách sử dụng thực tế; vòng đại diện kiểm tra thêm tải, khu vực và loại khách hàng; vòng rộng xác nhận khả năng vận hành ở quy mô lớn. Bài học này thuộc chương **Triển khai theo vòng** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ xác định phạm vi từng ring, lựa chọn thứ tự mở rộng, thiết kế điều kiện promote và thực hành điều phối nhóm nhận phiên bản trên Kubernetes hoặc cloud.

## 1. Ring deployment hoạt động như thế nào?

Thay vì đưa phiên bản mới tới tất cả người dùng hoặc thiết bị cùng lúc, đội phát hành chia đối tượng thành các ring. Mỗi ring được xác định bằng tiêu chí cụ thể và có thứ tự triển khai. Khi ring hiện tại đạt tiêu chí, nhóm mới chuyển sang ring kế tiếp.

```text
Chuẩn bị release
      |
      v
Ring 0: nội bộ / lab
      |
      v  kiểm tra cơ bản đạt
Ring 1: pilot / beta opt-in
      |
      v  đủ mẫu, không vi phạm guardrail
Ring 2: nhóm đại diện / một số tenant hoặc khu vực
      |
      v  ổn định ở quy mô rộng hơn
Ring 3: phần lớn đối tượng
      |
      v  xác nhận cuối
Ring 4: toàn bộ đối tượng đủ điều kiện
```

Ví dụ, một bản cập nhật ứng dụng nội bộ có thể được cài trước cho nhóm IT, sau đó cho một phòng ban pilot, tiếp theo cho một số đơn vị kinh doanh ở các khu vực khác nhau và cuối cùng cho toàn công ty. Với một dịch vụ SaaS, ring có thể là nhóm tenant nội bộ, tenant beta, một nhóm tenant đại diện, một số region rồi toàn bộ tenant.

Ring deployment là một quy trình phát hành có kiểm soát theo nhóm. Ring không nhất thiết tương ứng với một tỷ lệ phần trăm cố định. Một ring có thể gồm 20 nhân viên, 10 tenant, một cluster, một region hoặc một tập thiết bị có cùng cấu hình. Điều quan trọng là nhóm phải biết chính xác ai hoặc hệ thống nào nằm trong từng vòng và vì sao nhóm đó được chọn.

## 2. Vì sao chia phạm vi thành nhiều ring?

Triển khai theo vòng giúp giảm blast radius — phạm vi bị ảnh hưởng nếu release có lỗi — và tạo cơ hội thu thập phản hồi trước khi mở rộng. Nó cũng giúp phân biệt lỗi chỉ xuất hiện ở một loại môi trường với lỗi phổ biến trên toàn hệ thống.

Các mục tiêu chính gồm:

- **Phát hiện sớm:** tìm lỗi khởi động, cấu hình, tương thích và chức năng ở nhóm nhỏ.
- **Giới hạn ảnh hưởng:** nếu bản mới lỗi, chỉ nhóm đã nhận release chịu tác động trực tiếp.
- **Tăng tính đại diện:** mở rộng từ nhóm nội bộ sang các nhóm có thiết bị, dữ liệu, khu vực và hành vi đa dạng.
- **Tạo thời gian quan sát:** mỗi ring có khoảng soak time để metric và phản hồi phản ánh điều kiện thực tế.
- **Hỗ trợ điều phối:** đội vận hành có thể lập lịch, thông báo và hỗ trợ theo từng nhóm.
- **Quyết định dựa trên bằng chứng:** chỉ mở ring tiếp theo khi các điều kiện kỹ thuật và nghiệp vụ đã đạt.

Ring deployment không tự làm phiên bản mới an toàn. Nếu mọi ring dùng chung database và bản mới thực hiện migration phá hủy, lỗi dữ liệu có thể ảnh hưởng cả những nhóm chưa được chuyển. Vì vậy vẫn cần tương thích schema, kiểm soát side effect, telemetry theo release và phương án rollback.

## 3. Xác định phạm vi từng ring

Phạm vi ring cần được thiết kế dựa trên kiến trúc và cách sử dụng của sản phẩm. Một ring tốt đủ nhỏ để giới hạn rủi ro, nhưng đủ đa dạng để phát hiện vấn đề mà nhóm đầu tiên có thể không gặp.

### Các chiều có thể dùng để phân nhóm

| Chiều phân nhóm | Ví dụ | Khi hữu ích | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Vai trò người dùng | IT, kỹ sư hỗ trợ, nhân viên nội bộ, beta tester | Nhóm đầu có thể phản hồi nhanh và hiểu cách báo lỗi | Nhân viên nội bộ có thể không đại diện hành vi khách hàng |
| Tenant/account | Tenant nội bộ, tenant beta, nhóm khách hàng theo quy mô | SaaS B2B, dữ liệu và cấu hình theo tổ chức | Tenant lớn có thể chiếm tỷ lệ tải cao hơn số lượng tenant |
| Khu vực/region | Một region hoặc một cụm datacenter | Hạ tầng đa vùng, mạng và dependency khác nhau | Lỗi ở region khác có thể chưa được phát hiện |
| Thiết bị/nền tảng | Một nhóm OS, phiên bản client hoặc loại thiết bị | Ứng dụng desktop/mobile/IoT | Một nhóm thiết bị có thể thiếu bản vá hoặc cấu hình đặc thù |
| Cluster/node pool | Dev cluster, staging, một production cluster | Kubernetes hoặc hạ tầng phân tán | Cluster đầu tiên có thể không đại diện capacity toàn hệ thống |
| Mức độ sử dụng | Người dùng ít hoạt động, nhóm pilot, nhóm tải cao | Kiểm tra dần từ tải thấp tới tải lớn | Chỉ thử tải thấp có thể bỏ sót vấn đề saturation |
| Tính năng/luồng nghiệp vụ | Nhóm dùng thanh toán, báo cáo hoặc tích hợp cụ thể | Release chỉ tác động một capability | Cần tránh bỏ sót các luồng ít dùng nhưng quan trọng |

Không nên chia ring chỉ theo danh sách ngẫu nhiên nếu mục tiêu là kiểm tra sự khác biệt về môi trường. Ví dụ, nếu ring đầu chỉ gồm nhân viên dùng một loại laptop và một mạng văn phòng, nhóm có thể không phát hiện lỗi trên thiết bị cũ, mạng di động hoặc region khác.

### Ví dụ phạm vi ring cho dịch vụ SaaS

| Ring | Nhóm nhận trước | Mục đích kiểm tra |
| --- | --- | --- |
| Ring 0 — Internal | Tenant nội bộ và tài khoản kiểm thử của đội vận hành | Khởi động, đăng nhập, luồng cơ bản, log và cấu hình |
| Ring 1 — Pilot | Một số tenant beta đã đồng ý tham gia | Luồng nghiệp vụ thực, tích hợp, phản hồi người dùng |
| Ring 2 — Representative | Tenant thuộc các ngành/quy mô/khu vực khác nhau | Tính đại diện của dữ liệu, cấu hình và hành vi |
| Ring 3 — Broad | Phần lớn tenant đủ điều kiện, có thể chia theo region | Tải production rộng, latency, capacity và lỗi hiếm |
| Ring 4 — General | Tất cả tenant còn lại | Hoàn tất phát hành và xác nhận không còn nhóm bị bỏ sót |

Đây là cấu trúc minh họa. Một sản phẩm có thể chỉ cần ba ring hoặc cần nhiều ring hơn nếu có nhiều nền tảng, region hay nhóm khách hàng có rủi ro khác nhau.

## 4. Chọn kích thước và thứ tự ring

Kích thước ring không nên chỉ dựa trên số lượng đối tượng. Một ring gồm 5 tenant có thể tạo 40% lưu lượng, trong khi 50 tenant nhỏ chỉ tạo 2%. Cần xem cả số đối tượng, tỷ trọng request, mức độ quan trọng nghiệp vụ và mức độ đa dạng.

Khi thiết kế thứ tự, cân nhắc:

1. **Blast radius:** nếu release lỗi, số người dùng, giao dịch hoặc thiết bị bị ảnh hưởng là bao nhiêu?
2. **Khả năng phản hồi:** nhóm có thể phát hiện và báo lỗi nhanh không? Có đầu mối hỗ trợ không?
3. **Tính đại diện:** ring có bao gồm các kiểu dữ liệu, thiết bị, region và tích hợp quan trọng không?
4. **Tải:** nhóm có tạo đủ traffic để đánh giá latency, throughput và resource utilization không?
5. **Khả năng rollback:** có thể đưa riêng ring đó về bản trước mà không ảnh hưởng các ring đã nâng cấp không?
6. **Phụ thuộc:** ring có dùng chung database, queue, API hoặc cấu hình với các ring khác không?
7. **Lịch vận hành:** có đủ người trực và thời gian quan sát cho toàn bộ ring không?

Một quy tắc hữu ích là tăng phạm vi theo từng bước có ý nghĩa, thay vì tăng theo cấp số nhân một cách máy móc. Nếu ring 0 chỉ kiểm tra chức năng cơ bản, ring 1 nên bổ sung nhóm người dùng thực; ring 2 nên bổ sung tính đa dạng; ring 3 mới kiểm tra quy mô rộng.

## 5. Ring deployment khác Canary, Rolling Update và Blue-Green như thế nào?

Các chiến lược có thể kết hợp với nhau, nhưng mô tả những lớp điều khiển khác nhau.

| Kỹ thuật | Đơn vị/đối tượng chính | Cách mở rộng | Câu hỏi trọng tâm |
| --- | --- | --- | --- |
| **Ring deployment** | Các nhóm được xác định trước: người dùng, tenant, thiết bị, cluster hoặc region | Mở lần lượt từ ring này sang ring kế tiếp sau khi đạt gate | Nhóm nào nhận trước và khi nào nhóm tiếp theo được phép nhận? |
| **Canary** | Một tỷ lệ request, connection hoặc cohort được chọn | Tăng weight/tỷ lệ candidate theo các chặng | Phiên bản mới có đủ an toàn để tăng traffic không? |
| **Rolling Update** | Pod/replica trong một Deployment | Thay Pod cũ bằng Pod mới theo `maxSurge` và `maxUnavailable` | Làm sao thay workload mà duy trì số Pod khả dụng? |
| **Blue-Green** | Hai môi trường/backend độc lập | Kiểm tra Green rồi chuyển tuyến từ Blue sang Green | Khi nào chuyển phần lớn/toàn bộ traffic sang môi trường mới? |
| **Feature flag** | Nhánh hành vi hoặc tính năng trong cùng codebase | Bật theo user/tenant/cohort hoặc điều kiện | Ai được sử dụng hành vi mới trong phiên bản đã deploy? |

Ring deployment là cách tổ chức phạm vi phát hành theo nhóm. Canary thường được mô tả bằng tỷ lệ traffic; một Canary có thể là một ring nếu nhóm người nhận được xác định trước. Rolling Update là cơ chế thay Pod; một ring có thể được cập nhật bằng Rolling Update trong phạm vi cluster đó. Blue-Green có thể được thực hiện riêng cho từng ring hoặc cho toàn hệ thống.

Ví dụ: nhóm chọn tenant nội bộ làm Ring 0, rồi dùng Gateway route để đưa các tenant đó tới backend Green. Sau khi đạt tiêu chí, nhóm thêm tenant pilot vào Ring 1. Trong mỗi ring, Deployment của Green có thể được cập nhật bằng Rolling Update. Như vậy ring xác định **ai được nhận**, còn cơ chế deployment/routing quyết định **mã được triển khai và request được xử lý như thế nào**.

## 6. Thiết kế promotion gate cho từng ring

Mỗi ring cần điều kiện vào, thời gian quan sát và điều kiện ra rõ ràng. Không nên mở ring tiếp theo chỉ vì đã qua một số giờ nếu số mẫu chưa đủ hoặc metric chưa đạt.

Một promotion gate có thể gồm:

- **Health:** Pod/instance healthy, readiness đạt, restart không bất thường.
- **Reliability:** error rate, timeout và availability nằm trong ngưỡng.
- **Performance:** p95/p99 latency, throughput, CPU/RAM và queue lag không xấu hơn giới hạn.
- **Business correctness:** các giao dịch đại diện thành công, dữ liệu không sai lệch.
- **Compatibility:** phiên bản mới tương thích với schema, API, event và consumer hiện tại.
- **Feedback:** không có lỗi nghiêm trọng chưa giải quyết từ người dùng trong ring.
- **Coverage:** đủ request, thiết bị, tenant hoặc luồng nghiệp vụ cần đánh giá.
- **Approval:** người chịu trách nhiệm release xác nhận bằng chứng và quyết định promote.

| Loại gate | Ví dụ kiểm tra | Khi nào không được promote |
| --- | --- | --- |
| Kỹ thuật | Readiness, crash loop, 5xx, timeout | Pod chưa ổn định hoặc lỗi vượt ngưỡng |
| Hiệu năng | p95/p99, CPU, RAM, throttling | Có dấu hiệu quá tải hoặc latency tăng đáng kể |
| Dữ liệu | Đối soát số bản ghi, giao dịch, event | Có mất/trùng/sai dữ liệu chưa giải thích |
| Trải nghiệm | Hoàn tất workflow, phản hồi pilot | Luồng quan trọng thất bại hoặc có phản hồi nghiêm trọng |
| Phạm vi | Tỷ lệ ring nhận thành công, số mẫu, loại thiết bị | Chưa bao phủ nhóm cần kiểm tra |
| Vận hành | Runbook, rollback, người trực | Không có người quyết định hoặc đường phục hồi khả thi |

Với lỗi nghiêm trọng như sai tiền, mất dữ liệu hoặc lộ thông tin, dừng rollout ngay theo runbook; không chờ hết soak time. Với metric dao động nhỏ, dùng ngưỡng và khoảng quan sát đã định trước để tránh quyết định theo một mẫu bất thường.

## 7. Soak time và phản hồi của từng ring

**Soak time** là khoảng thời gian phiên bản được vận hành trong một ring trước khi quyết định mở rộng. Thời gian này cần đủ để quan sát các chu kỳ sử dụng phù hợp với hệ thống.

Ví dụ:

- Ứng dụng nội bộ có thể cần vài giờ để kiểm tra login, workflow cơ bản và tích hợp.
- Dịch vụ SaaS có giao dịch theo ngày có thể cần quan sát qua một chu kỳ nghiệp vụ hoặc thời điểm cao tải.
- Thiết bị IoT có thể cần lâu hơn để quan sát kết nối không ổn định, đồng bộ chậm và pin.
- Hệ thống xử lý batch có thể cần chờ ít nhất một lần chạy batch hoàn chỉnh.

Không có một soak time chuẩn cho mọi sản phẩm. Cần dựa trên tần suất giao dịch, độ trễ phát hiện lỗi, tính mùa vụ và hậu quả nếu mở rộng quá sớm.

### Thu thập phản hồi có cấu trúc

Với ring nội bộ/pilot, chuẩn bị kênh báo lỗi và mẫu phản hồi thống nhất:

- Release ID, ring, tenant/thiết bị ở dạng định danh phù hợp.
- Thời điểm và khu vực xảy ra lỗi.
- Chức năng hoặc workflow bị ảnh hưởng.
- Kết quả mong đợi và kết quả thực tế.
- Mã request/correlation ID và ảnh chụp/log đã loại bỏ dữ liệu nhạy cảm nếu cần.
- Mức độ ảnh hưởng: blocker, nghiêm trọng, trung bình hoặc nhỏ.

Không chỉ dựa vào khảo sát “có ổn không?”. Phản hồi định tính cần được kết hợp với telemetry và kiểm thử nghiệp vụ. Người dùng có thể không báo lỗi nhỏ, trong khi metric cho thấy latency hoặc tỷ lệ retry đang tăng.

## 8. Quản lý ring và assignment nhất quán

Để điều phối theo vòng, hệ thống cần biết đối tượng nào thuộc ring nào và release nào được phép phục vụ đối tượng đó.

Một chính sách ring nên ghi:

- Ring ID và tên dễ hiểu.
- Tiêu chí thành viên: user, tenant, thiết bị, cluster, region hoặc danh sách được phê duyệt.
- Phiên bản/release được gán cho ring.
- Thời điểm bắt đầu, trạng thái hiện tại và người sở hữu.
- Điều kiện promote, pause và rollback.
- Cách xử lý đối tượng mới phát sinh trong khi rollout.
- Cách xử lý khi một đối tượng chuyển tenant, region hoặc loại thiết bị.

Ví dụ cấu hình chính sách minh họa:

```yaml
release: checkout-2026.11
rings:
  - id: ring-0
    name: internal
    members:
      tenants: [company-internal]
    target: checkout-v2
    gate: internal-smoke-and-health
  - id: ring-1
    name: pilot
    members:
      tenants: [pilot-a, pilot-b, pilot-c]
    target: checkout-v2
    gate: pilot-workflow-and-slo
  - id: ring-2
    name: representative
    members:
      regions: [ap-southeast-1]
      tenant_group: representative
    target: checkout-v2
    gate: regional-slo-and-data-check
```

Đây là cấu hình khái niệm do ứng dụng hoặc release orchestrator quản lý, không phải schema Kubernetes chuẩn. Cần thay danh sách thành viên và gate theo hệ thống thực tế. Không ghi thông tin cá nhân hoặc secret vào policy; dùng ID nội bộ và phân quyền truy cập.

### Giữ assignment ổn định

Nếu cùng một tenant hoặc user thay đổi ring liên tục giữa các request, trải nghiệm và dữ liệu có thể không nhất quán. Nên dùng mapping được quản lý tập trung hoặc hash ổn định với seed cố định khi phù hợp. Khi thay đổi ring membership, ghi version của policy và thời điểm hiệu lực.

Nếu một tenant lớn được đưa vào Ring 1, tất cả request của tenant có thể tạo tải đáng kể. Cần đo cả số thành viên và tỷ trọng traffic. Với một số hệ thống, có thể chia nhỏ theo workspace hoặc user; với hệ thống khác, phải giữ nguyên tenant để tránh dữ liệu và workflow bị chia phiên bản.

## 9. Điều phối ring trên Kubernetes và cloud

Kubernetes không có resource chuẩn tên `RingDeployment` để tự quản lý các vòng phát hành. Ring thường được thực hiện bằng sự kết hợp của pipeline/orchestrator, Deployment, Service, Gateway/Ingress, feature flag và metadata thành viên ring.

### Cách 1 — Tách workload theo cluster hoặc namespace

Với ring theo cluster/region, pipeline có thể triển khai release vào cluster Ring 0 trước, quan sát, rồi lần lượt triển khai sang cluster Ring 1, Ring 2. Mỗi cluster có thể dùng cùng Helm chart/Kustomize nhưng nhận giá trị cấu hình và image digest đã pin.

Ưu điểm là phạm vi hạ tầng rõ và có thể rollback theo cluster. Cần chú ý dependency dùng chung: database, message broker hoặc control plane toàn cục có thể khiến lỗi từ cluster đầu ảnh hưởng các ring chưa nâng cấp.

### Cách 2 — Tách Service và route theo ring

Với ring theo tenant/user trong cùng cluster, có thể duy trì Service stable và candidate riêng. Gateway định tuyến theo identity hoặc header nội bộ do thành phần đáng tin cậy gắn vào request.

Ví dụ HTTPRoute cho Ring 0:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-ring-routing
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - headers:
            - type: Exact
              name: x-deployment-ring
              value: ring-0
      backendRefs:
        - name: checkout-candidate
          port: 80
    - backendRefs:
        - name: checkout-stable
          port: 80
```

Ví dụ giả định Gateway API controller, Gateway, listener và hai Service đã được cấu hình. Edge gateway phải xác thực tenant/user, xóa header `X-Deployment-Ring` do client gửi và tự ghi header nội bộ trước khi route được đánh giá. Nếu không, client có thể tự nhận mình thuộc Ring 0.

Khi promote, cập nhật policy để thêm thành viên của ring tiếp theo hoặc tạo rule phù hợp. Kiểm tra trạng thái `HTTPRoute`, metric theo backend và request thực. Gateway API controller khác nhau có thể có cách triển khai và thời gian hội tụ khác nhau; cần kiểm tra implementation đang chạy.

### Cách 3 — Feature flag theo ring

Nếu cùng một phiên bản mã đã deploy cho tất cả Pod nhưng chỉ muốn bật tính năng cho một số nhóm, feature flag có thể gán hành vi theo tenant/user/ring. Cách này hữu ích khi ring là phạm vi sử dụng tính năng, không phải phạm vi thay image hoặc hạ tầng.

Flag cần có fallback, owner, audit và rule membership rõ ràng. Đảm bảo mọi Pod hỗ trợ flag trước khi bật; khi rollout có nhiều phiên bản cùng chạy, cần giữ tương thích giữa các phiên bản.

### Chọn cách triển khai

| Phạm vi ring | Cơ chế phù hợp | Điều cần xác minh |
| --- | --- | --- |
| Cluster/region | Pipeline triển khai tuần tự tới cluster hoặc region | Database/dependency dùng chung, capacity và failover |
| Tenant/user | Gateway/Ingress/service mesh routing hoặc feature flag | Identity đáng tin cậy, session affinity, metric theo cohort |
| Thiết bị/client app | MDM, app store phased release hoặc update service | Tỷ lệ thiết bị online, rollback package và phiên bản OS |
| Node pool/workload | Deployment/Helm theo namespace hoặc pool | Scheduling, quota, PDB, resource và endpoint |

## 10. Theo dõi metric theo ring

Metric gộp toàn hệ thống có thể che khuất lỗi trong ring nhỏ. Telemetry nên gắn release ID và ring ID để so sánh từng nhóm với baseline.

| Nhóm | Chỉ số cần theo dõi | Câu hỏi |
| --- | --- | --- |
| Coverage | Số user/tenant/cluster/thiết bị trong ring, số đã nhận release | Có đúng đối tượng dự kiến được cập nhật không? |
| Reliability | 5xx, timeout, crash, restart, availability | Ring hiện tại có lỗi tăng không? |
| Performance | p50/p95/p99, throughput, CPU/RAM, throttling | Phiên bản có đáp ứng tải của ring không? |
| Business | Giao dịch thành công, đơn lỗi, thanh toán, workflow completion | Hành vi nghiệp vụ có chính xác không? |
| Data | Schema errors, duplicate/missing records, event lag | Dữ liệu có nhất quán giữa phiên bản không? |
| Feedback | Ticket, lỗi được báo, mức độ ảnh hưởng | Nhóm nhận trước có gặp vấn đề chưa được telemetry phát hiện không? |
| Rollback | Thời gian phát hiện, thời gian đưa ring về bản cũ | Khả năng phục hồi có đáp ứng RTO không? |

So sánh ring với baseline phù hợp. Ring nội bộ có thể có request pattern khác khách hàng; không nên lấy số liệu của ring 0 làm đại diện duy nhất cho toàn bộ sản phẩm. Khi mở rộng, kiểm tra metric theo endpoint, region, tenant size và loại thiết bị.

## 11. Quy trình promote, pause và rollback

Mỗi lần chuyển ring cần có trạng thái và quyết định rõ ràng. Một ring có thể ở các trạng thái `Planned`, `Deploying`, `Observing`, `ReadyToPromote`, `Paused`, `RollingBack` hoặc `Completed`.

Quy trình điển hình:

1. **Plan:** chốt release, danh sách thành viên, thứ tự ring, gate và người trực.
2. **Deploy:** triển khai candidate vào phạm vi ring hiện tại; kiểm tra image digest, cấu hình, secret và readiness.
3. **Observe:** theo dõi metric, log, trace, phản hồi và các luồng nghiệp vụ trong soak time.
4. **Evaluate:** so sánh với baseline và kiểm tra promotion gate.
5. **Promote:** mở ring kế tiếp khi gate đạt và có người xác nhận.
6. **Pause:** dừng mở rộng khi thiếu mẫu, có lỗi chưa rõ nguyên nhân hoặc cần chờ phản hồi.
7. **Rollback:** đưa riêng ring bị ảnh hưởng về release trước nếu dữ liệu và kiến trúc cho phép; nếu lỗi có phạm vi toàn cục, dừng cả rollout.
8. **Close:** khi toàn bộ ring hoàn tất, cập nhật release record, cấu hình mong muốn và tài liệu vận hành.

### Khi nào nên pause?

- Metric có xu hướng xấu nhưng chưa đủ bằng chứng để rollback.
- Ring chưa có đủ traffic hoặc chưa trải qua chu kỳ nghiệp vụ cần thiết.
- Có phản hồi nghiêm trọng cần tái hiện.
- Dependency hoặc hạ tầng đang có sự cố độc lập với release.
- Không đủ nhân sự hỗ trợ ring tiếp theo trong khoảng thời gian dự kiến.

Pause giữ phạm vi hiện tại và ngăn thêm nhóm nhận release. Nó không tự đưa những nhóm đã cập nhật về phiên bản cũ. Nếu đã có tác động dữ liệu hoặc lỗi nghiêm trọng, cần quyết định riêng có rollback ring đã mở hay không.

### Rollback theo ring

Nếu các ring độc lập về routing và workload, có thể rollback ring bị lỗi trong khi các ring khác tiếp tục ở phiên bản hiện tại. Tuy nhiên, nếu tất cả ring dùng chung schema đã thay đổi hoặc cùng queue, rollback một ring có thể không an toàn. Cần kiểm tra:

- Phiên bản cũ có đọc được dữ liệu do phiên bản mới tạo không?
- Migration có thay đổi phá hủy không?
- Có message/event mới mà consumer cũ không hiểu không?
- Session, cache và file có tương thích không?
- Có thể route riêng ring về stable mà không ảnh hưởng ring khác không?

Không dùng rollback routing như thể đó là rollback dữ liệu. Nếu schema hoặc dữ liệu đã chuyển sang định dạng mới, có thể cần roll forward hoặc migration phục hồi có kiểm soát.

## 12. Quản lý thông báo và hỗ trợ theo ring

Ring deployment giúp đội phát hành biết nhóm nào nhận release trước, từ đó có thể chuẩn bị thông báo và hỗ trợ theo từng nhóm.

Với ring nội bộ/pilot:

- Thông báo release ID, mục tiêu thử nghiệm, thời gian và chức năng cần kiểm tra.
- Cung cấp kênh báo lỗi, hướng dẫn lấy correlation ID và người liên hệ.
- Nêu rõ đây là nhóm nhận trước và có thể có thay đổi hoặc gián đoạn.
- Ghi nhận phản hồi có cấu trúc, tránh thu thập dữ liệu nhạy cảm không cần thiết.

Với ring khách hàng:

- Xác định tenant/khu vực được đưa vào và đầu mối hỗ trợ.
- Truyền đạt thay đổi theo chính sách phát hành và cam kết dịch vụ.
- Chuẩn bị hướng dẫn khi người dùng gặp lỗi và cách chuyển về phiên bản ổn định nếu có.
- Theo dõi ticket và sự cố theo ring để nhận diện mẫu lỗi.

Không thông báo một release đã hoàn tất cho toàn bộ khách hàng nếu vẫn còn ring chưa nhận bản mới hoặc đang bị pause. Release record nên phản ánh trạng thái thực tế của từng ring.

## 13. Những lỗi thường gặp khi thiết kế ring

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Ring 0 chỉ gồm người dùng kỹ thuật | Bỏ sót lỗi trong workflow và dữ liệu thực tế | Bổ sung ring pilot có người dùng nghiệp vụ đại diện |
| Chọn ring theo số lượng mà không đo traffic | Ring nhỏ có thể tạo tải rất lớn | Đo request, giao dịch và tài nguyên theo nhóm |
| Mở ring kế tiếp theo lịch cố định | Bỏ qua lỗi chưa được phát hiện hoặc thiếu mẫu | Dùng gate và soak time dựa trên bằng chứng |
| Không giữ assignment ổn định | Một user/tenant liên tục đổi phiên bản | Dùng mapping hoặc hash ổn định, ghi policy version |
| Không tách telemetry theo ring | Lỗi ở nhóm nhỏ bị metric tổng che khuất | Gắn ring ID, release ID và backend vào telemetry |
| Chỉ rollback router | Dữ liệu do phiên bản mới ghi vẫn còn | Kiểm tra schema, event, session và đối soát dữ liệu |
| Quên dependency dùng chung | Ring chưa nâng cấp vẫn bị ảnh hưởng | Lập bản đồ database, queue, cache và control plane dùng chung |
| Không cập nhật trạng thái rollout | Đội hỗ trợ không biết nhóm nào đã nhận release | Duy trì release record và danh sách thành viên ring |

## 14. Thực hành: triển khai checkout API theo từng ring

**Bối cảnh:** `checkout-api:v1` đang phục vụ các tenant production. Nhóm chuẩn bị `v2` có tối ưu truy vấn và thay đổi cách tính phí vận chuyển. Các tenant dùng chung database, nhưng gateway có thể định tuyến theo tenant đã xác thực. Mục tiêu là mở rộng `v2` theo ring và giữ khả năng quay lại stable nếu phát hiện lỗi.

### Phần A — Xác định ring

1. Chọn Ring 0 gồm tenant nội bộ và tài khoản kiểm thử.
2. Chọn Ring 1 gồm một số tenant pilot có đầu mối phản hồi.
3. Chọn Ring 2 gồm tenant đại diện cho quy mô, khu vực và loại nghiệp vụ khác nhau.
4. Chọn Ring 3 để mở rộng phần lớn traffic, sau đó Ring 4 cho toàn bộ tenant còn lại.
5. Ghi số tenant, tỷ trọng request, loại workflow và người hỗ trợ của từng ring.

### Phần B — Chuẩn bị release

1. Kiểm tra `v2` và schema database tương thích với `v1` trong thời gian cùng phục vụ.
2. Tạo Service stable và candidate riêng; kiểm tra readiness và capacity.
3. Cấu hình gateway lấy tenant từ identity đã xác thực, xóa header ring do client gửi và tự gắn ring nội bộ.
4. Bật telemetry theo `release_id`, `ring_id`, endpoint và tenant group.
5. Đặt gate, soak time, ngưỡng dừng và người quyết định cho từng ring.

### Phần C — Mở rộng từng ring

1. Đưa Ring 0 tới `v2`, chạy smoke test và luồng tính phí.
2. Theo dõi đủ thời gian, kiểm tra lỗi, latency, tài nguyên và đối soát dữ liệu.
3. Nếu đạt, mở Ring 1; thu thập phản hồi pilot và kiểm tra tích hợp.
4. Tiếp tục Ring 2 để đánh giá tính đại diện; so sánh theo loại tenant và khu vực.
5. Chỉ mở Ring 3/Ring 4 khi promotion gate đạt và người chịu trách nhiệm xác nhận.

### Phần D — Pause và rollback

Trong môi trường thực hành, tạo một lỗi có kiểm soát khi Ring 2 nhận `v2`, ví dụ kết quả tính phí sai ở một loại đơn cụ thể. Pause các ring chưa mở rộng, xác định tenant bị ảnh hưởng và đưa riêng Ring 2 về stable nếu dữ liệu tương thích. Kiểm tra các đơn đã được tạo, message và cache do `v2` xử lý; ghi thời gian phát hiện và phục hồi.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Ring definition | ID, tiêu chí thành viên, số tenant/thiết bị/cluster và owner |
| Release | Image digest, manifest, cấu hình và migration version |
| Routing | Policy version, backend đích và thời điểm áp dụng |
| Coverage | Đối tượng đã nhận, request share và luồng nghiệp vụ đã thử |
| Soak time | Bắt đầu/kết thúc quan sát và số mẫu |
| Promotion gate | Metric, guardrail, phản hồi và người xác nhận |
| Pause/rollback | Ring bị dừng, phạm vi ảnh hưởng, thời gian route về stable |
| Data correctness | Đối soát đơn, event, queue và dữ liệu dùng chung |
| Final state | Trạng thái từng ring và release record sau phát hành |

## 15. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích ring deployment và lý do phát hành theo các nhóm có phạm vi xác định.
2. Thiết kế ring dựa trên vai trò, tenant, region, thiết bị, cluster hoặc mức độ sử dụng.
3. Chọn kích thước và thứ tự ring theo blast radius, tính đại diện, traffic và khả năng hỗ trợ.
4. Phân biệt ring deployment với Canary, Rolling Update, Blue-Green và feature flag.
5. Định nghĩa promotion gate, soak time và bằng chứng cần có trước khi mở rộng.
6. Giữ assignment nhất quán và định tuyến theo identity tin cậy.
7. Theo dõi metric theo ring, phát hiện lỗi và quyết định promote/pause/rollback.
8. Đánh giá ảnh hưởng của database, queue, cache và dependency dùng chung khi rollback một ring.
9. Thực hành mở rộng và thu hồi release theo ring trên Kubernetes hoặc cloud.

Ring deployment giúp phát hành theo phạm vi có chủ đích: nhóm đầu nhỏ để kiểm tra nhanh, nhóm tiếp theo đa dạng hơn để tăng độ tin cậy, rồi mới mở rộng toàn bộ. Chất lượng của quy trình phụ thuộc vào việc chọn đúng thành viên cho từng ring, đo đúng tín hiệu và chỉ promote khi có bằng chứng rằng phiên bản mới an toàn cho phạm vi lớn hơn.
