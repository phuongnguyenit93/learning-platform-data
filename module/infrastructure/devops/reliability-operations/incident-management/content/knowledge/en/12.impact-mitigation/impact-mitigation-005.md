# Chuyển lưu lượng khỏi bản triển khai, vùng hoặc cụm có vấn đề

Khi một bản triển khai mới phát sinh lỗi, một cụm bị quá tải hoặc một vùng hạ tầng không còn phục vụ ổn định, đội ứng trực thường phải **ngừng gửi yêu cầu mới đến nơi đang gặp sự cố và chuyển chúng sang đích còn đủ năng lực**. Đây là một biện pháp giảm thiểu tác động (*impact mitigation*) thường dùng trong quản lý sự cố dịch vụ: ưu tiên bảo vệ trải nghiệm người dùng và dữ liệu trước khi có thể tìm ra, sửa và triển khai lại nguyên nhân gốc.

Trong module `DEVOPS_INCIDENT_MANAGEMENT`, kỹ năng này nối liền phát hiện sự cố, phân cấp mức độ ảnh hưởng, điều phối *Incident Command*, thực hiện giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp và theo dõi qua postmortem không đổ lỗi, runbook cùng các buổi diễn tập. Chuyển lưu lượng có thể khôi phục chức năng chính rất nhanh, nhưng **không an toàn chỉ vì đích đến đang hiển thị “healthy”**: hệ thống nhận có thể thiếu năng lực, dữ liệu chưa sẵn sàng hoặc các kết nối cũ vẫn tiếp tục gửi yêu cầu về nơi lỗi.

**Mục tiêu học tập**

1. Phân biệt chuyển lưu lượng (*traffic shifting*), ngừng nhận lưu lượng mới (*draining*), rollback, failover và khôi phục.
2. Đánh giá sự cố ở cấp phiên bản triển khai, instance, cụm/zone và region để chọn đúng phạm vi chuyển.
3. Xác minh năng lực đích, tính tương thích, trạng thái dữ liệu và đường quay lui trước khi thao tác.
4. Thực hiện chuyển lưu lượng có kiểm soát, đo lưu lượng **thực tế** và phát hiện tác dụng phụ.
5. Bàn giao quyết định, truyền thông trạng thái suy giảm và đưa lưu lượng trở lại sau sự cố.

## 1. Hiểu đúng hành động chuyển lưu lượng

*Traffic shifting* là thay đổi cách phân phối yêu cầu, kết nối hoặc công việc để giảm lượng gửi đến một nhóm đích. Nhóm đích có thể là phiên bản ứng dụng, nhóm pod, node, availability zone, cluster, region hoặc một nhà cung cấp. Các cơ chế có thể nằm ở load balancer, ingress, API gateway, service mesh, global traffic manager hoặc định tuyến do ứng dụng kiểm soát.

Ví dụ:

- Một phiên bản mới gây HTTP 5xx: đưa **100% yêu cầu mới** về phiên bản cũ đã xác minh tương thích.
- Một vài pod treo: rút pod lỗi khỏi endpoint pool và để request mới đến những pod khỏe.
- Một availability zone không còn truy cập được: ngừng định tuyến lưu lượng mới vào zone đó và phân phối sang zone còn năng lực.
- Một cluster bị lỗi network nội bộ: chuyển ingress sang cluster dự phòng với điều kiện dữ liệu và dịch vụ phụ trợ sẵn sàng.
- Một region mất khả năng phục vụ: thực hiện failover theo kế hoạch phục hồi thảm họa, đồng thời kiểm tra tính nhất quán và quyền ghi.

### Những khái niệm dễ nhầm

| Khái niệm | Hành động | Điều chưa được bảo đảm |
|---|---|---|
| **Traffic shift** | Điều chỉnh tỷ trọng/đường đến các đích | Không tự dừng request đang xử lý, không tự đồng bộ dữ liệu |
| **Drain** | Ngừng cấp request mới, cho kết nối/request cũ kết thúc có kiểm soát | Có thể còn kết nối dài, timeout hoặc job đang chạy |
| **Rollback** | Quay lại revision/configuration trước đó | Revision cũ có thể không tương thích schema/dữ liệu mới |
| **Failover** | Chuyển quyền phục vụ sang hệ thống dự phòng khi nguồn gặp sự cố | Không mặc định có đủ capacity, quyền ghi hoặc dữ liệu mới nhất |
| **Failback** | Đưa phục vụ trở lại đích ban đầu khi đã an toàn | Không thể giả định chỉ cần đảo trọng số là đủ, nhất là hệ thống stateful |
| **Recovery** | Xác minh dịch vụ và nghiệp vụ ở trạng thái chấp nhận được | Có thể chỉ đạt được nhờ biện pháp tình thế, chưa sửa nguyên nhân |

Đặt trọng số route của vùng lỗi về `0` chỉ là **trạng thái cấu hình mong muốn**. Một số yêu cầu vẫn có thể đến đó do DNS cache, keep-alive, kết nối gRPC/WebSocket tồn tại, session stickiness, upstream còn lưu endpoint cũ hoặc job nền không đi qua ingress. Vì vậy, **phải xác minh phân phối lưu lượng thực tế**, không chỉ đọc cấu hình.

## 2. Chọn cấp cô lập nhỏ nhất có khả năng giảm tác động

Thao tác càng rộng càng dễ làm nhiều thành phần phải thay đổi cùng lúc. Nên tìm cấp nhỏ nhất đủ cắt nguồn gây lỗi, đồng thời giữ khả năng mở rộng phạm vi nhanh nếu sự cố lan rộng.

| Cấp ảnh hưởng | Biện pháp thường cân nhắc | Kiểm tra bắt buộc |
|---|---|---|
| **Revision/canary** | Đưa trọng số revision lỗi về 0; dừng rollout; định tuyến về revision ổn định | Compatibility API/schema, các request đang chạy và instance revision cũ |
| **Instance/pod** | Bỏ endpoint không khỏe khỏi target group, drain kết nối | Readiness phản ánh sức khỏe thật, capacity còn lại, session và tác vụ nền |
| **Node/availability zone** | Tránh zone lỗi, phân phối sang zone còn lại | Network chung, năng lực từng zone, quorum và dữ liệu local/volume |
| **Cluster** | Chuyển ingress sang cluster dự phòng | Config/secret/certificate, phiên bản, quota, dependency, kết nối đến data plane |
| **Region** | Global failover với cơ chế định tuyến phù hợp | RPO/RTO, replication lag, writer ownership, data residency, DNS/client caching |

Một lỗi chỉ xuất hiện trên revision mới **không cần mặc định chuyển toàn bộ region**. Ngược lại, nếu một region bị cô lập mạng và không còn quorum ghi an toàn, chuyển riêng HTTP ingress có thể khiến hệ thống nhận request nhưng không thể hoàn tất giao dịch. Chọn cấp thao tác dựa trên **đường phụ thuộc thực tế**, không dựa vào tên tài nguyên trong dashboard.

### Lưu lượng nào sẽ được chuyển?

Không phải hệ thống nào cũng chỉ có HTTP request từ người dùng. Cần liệt kê các luồng có thể tồn tại:

- HTTP/HTTPS, gRPC, WebSocket, long polling và kết nối streaming.
- Traffic giữa các microservice, lưu lượng từ mobile client, cron và webhook bên ngoài.
- Message queue/consumer, background job, scheduler và batch job.
- Kết nối đến database/cache/identity provider, egress tới bên thứ ba.
- Health check, observability hoặc control plane dùng để cập nhật routing.

Chuyển ingress khỏi cluster lỗi không tự chuyển **consumer** đang xử lý queue hoặc **scheduler** vẫn chạy trong cluster đó. Nếu muốn tạm dừng một writer hoặc consumer, cần kế hoạch riêng để tránh chạy trùng tác vụ và mất khả năng đối soát.

## 3. Đánh giá tác động trước khi quyết định

Incident Commander (IC) cần trả lời hai câu hỏi:

1. **Không chuyển thì người dùng chịu tổn thất gì trong thời gian sắp tới?**
2. **Chuyển rồi có thể gây hại gì cho đích nhận, dữ liệu và các nhóm người dùng khác?**

Ghi nhận mức nghiêm trọng theo thang SEV/Priority của tổ chức, dựa trên tỷ lệ lỗi, độ trễ, thông lượng, tỷ lệ giao dịch thành công, số người dùng/vùng bị ảnh hưởng, tính đúng đắn dữ liệu và xu hướng lan rộng. Không có ngưỡng số học SEV dùng chung cho mọi sản phẩm.

Các quyết định trong sự cố nên có **giả thuyết và dấu hiệu kiểm chứng**. Ví dụ: “Chỉ revision `v2` ở cluster A sinh lỗi checkout sau deploy; định tuyến về `v1` dự kiến giảm 5xx mà không thay đổi writer DB”. Giả thuyết này rõ ràng hơn “cluster A có vấn đề”.

### Ma trận quyết định nhanh

| Tình hình | Hướng xử lý thường hợp lý | Cảnh báo |
|---|---|---|
| Revision mới lỗi, revision cũ còn tốt và tương thích | Ngừng rollout, shift về revision cũ, theo dõi giao dịch | Kiểm tra schema và dữ liệu đã sinh bởi revision mới |
| Một zone không khỏe, zone khác còn dự phòng | Drain zone lỗi, tăng dần traffic sang zone còn lại | Kiểm tra headroom và shared dependencies |
| Cluster đích chưa được kiểm thử, tác động ở nguồn còn hạn chế | Thu thập bằng chứng, cô lập nhỏ hơn hoặc thử trên phạm vi giới hạn | Thay đổi phạm vi lớn có thể làm lỗi lan rộng |
| Region nguồn mất khả năng ghi, region dự phòng sẵn sàng theo DR plan | Điều phối failover gồm **định tuyến + dữ liệu + quyền ghi** | Tránh split-brain và mất ghi do replication lag |
| Region đích thiếu capacity, nguồn đang gây hại | Bảo vệ chức năng trọng yếu bằng giới hạn tải, tạm dừng tính năng phụ, kết hợp chuyển phần traffic chịu được | Không dồn 100% tải vào đích quá tải |
| Nghi dữ liệu sai/trừ tiền trùng | Có thể cần chặn ghi có chủ đích trước khi mở traffic ở đích khác | Tính đúng đắn quan trọng hơn tỷ lệ HTTP 200 |

## 4. Trước khi chuyển: bốn điều kiện an toàn

### 4.1. Năng lực đích và phụ thuộc

Một đích nhận có health check xanh vẫn có thể không đủ sức chịu lưu lượng mới. Kiểm tra **CPU, memory, giới hạn connection/thread, số replica sẵn sàng, quota cloud, database, queue, cache, external API và băng thông**, đồng thời so sánh với tải cực đại có thể xuất hiện sau chuyển.

Giả sử hệ thống dùng hai region có cùng năng lực tối đa. Region A phục vụ 40% traffic, region B phục vụ 60%. Region B hiện sử dụng 70% năng lực tính toán theo tải đó. Nếu chuyển toàn bộ A sang B, mức sử dụng giả định có thể trở thành:

\[
U_{B,\mathrm{new}} \approx 70\%\times\frac{100\%}{60\%}\approx 116{,}7\%.
\]

Đây là phép ước lượng **chỉ đúng khi tải và chi phí xử lý tương đối tuyến tính, phân bố tương đương, năng lực hai vùng giống nhau**; nó minh họa vì sao “B còn khỏe” không có nghĩa “B chịu thêm 40% traffic toàn hệ thống”. Kết quả còn vượt khả năng xử lý trước khi tính cả retry, cold cache và kết nối khởi tạo đồng loạt.

Trong thực tế cần dùng **công suất đo được trên workload đại diện**, dự trữ headroom, giới hạn tự động mở rộng, sức chịu của DB/shared services và thời gian scale-up. Nếu đích không đủ sức chứa, có thể kết hợp load shedding, giảm tính năng không thiết yếu hoặc ưu tiên luồng giao dịch chính thay vì chuyển tất cả.

### 4.2. Tương thích mã, cấu hình và hợp đồng giao tiếp

Đảm bảo phiên bản đích:

- Hiểu API, schema, event format, cache key và phiên bản client đang tồn tại.
- Có cấu hình, secret, chứng chỉ, policy mạng và entitlement cần thiết.
- Gọi được dependency thiết yếu; không chung đúng điểm lỗi với nguồn.
- Có cơ chế health/readiness kiểm tra được **khả năng phục vụ thực**.
- Có quy tắc xử lý phiên giao dịch đang dang dở, session và yêu cầu idempotent.

Rollback một deployment sau migration có thể thất bại nếu phiên bản cũ không đọc được dữ liệu mới. Chuyển sang cluster dự phòng chỉ chạy phiên bản rất cũ cũng có rủi ro tương tự.

### 4.3. Trạng thái dữ liệu, writer ownership và nhất quán

Với ứng dụng **stateless/read-only**, việc đổi routing thường đơn giản hơn. Với giao dịch ghi, cần biết đích nhận dùng **cùng database an toàn** hay phải chuyển quyền ghi sang bản sao/cluster khác.

Các câu hỏi tối thiểu:

- **RPO thực tế** là gì? Có thể mất bao nhiêu dữ liệu nếu nguồn ngừng và replica chưa đồng bộ? Có chấp nhận được không?
- **RTO mục tiêu** là gì? Các bước failover và xác minh thường kéo dài bao lâu?
- Độ trễ sao chép (*replication lag*) hoặc offset cuối cùng đã áp dụng? Có dữ liệu đã ACK nhưng chưa được nhân bản?
- Ai là **writer hợp lệ duy nhất** sau thay đổi? Cơ chế *fencing*, lease/quorum hoặc ngăn ghi từ nguồn cũ có hoạt động không?
- Các giao dịch đang mở, external side effect, webhooks, idempotency key và xử lý bù sẽ được quản lý thế nào?

Nếu nguồn và đích cùng ghi trong lúc mất mạng, có thể xảy ra **split-brain** và các bản ghi xung đột. Chỉ chuyển DNS hoặc load balancer mà chưa cô lập quyền ghi là không đủ cho failover stateful. Nếu chưa chứng minh được an toàn dữ liệu, cân nhắc tạm dừng ghi/đưa dịch vụ vào chế độ suy giảm rõ ràng trong khi thực hiện quy trình phục hồi có kiểm soát.

**Backup không chứng minh failover an toàn.** Khôi phục backup có thể làm mất các ghi hợp lệ mới hơn; phải có kế hoạch xử lý, đối soát và chấp thuận theo trách nhiệm nghiệp vụ.

### 4.4. Khả năng hoàn tác và quan sát

Trước khi đổi, ghi **trọng số routing cũ, revision, target pool, rule ưu tiên, DNS record/TTL, phạm vi tenant/vùng** và thông tin owner. Xác định đường quay lui nếu chuyển tải không đạt kết quả, nhưng không giả định chỉ cần chuyển ngược là đủ: với dữ liệu đã chuyển quyền ghi, **failback có thể cần đồng bộ và fencing lại**.

Cần có metric phân tách nguồn/đích: số request mỗi giây, tỉ lệ lỗi, p95/p99, tỷ lệ giao dịch thành công, queue depth/age, CPU, connection pool, retry và các kiểm tra tính đúng đắn. Nếu không phân biệt được nhóm request theo route thực tế, rất khó biết traffic đã thực sự chuyển hay chưa.

## 5. Các cơ chế chuyển lưu lượng và giới hạn thực tế

### 5.1. Trọng số tại load balancer, ingress hoặc service mesh

Trong một deployment hoặc cluster, có thể chỉnh trọng số theo revision, subset hoặc target group. Ưu điểm: thường kiểm soát được tỷ lệ request mới khá nhanh, có thể làm theo bước và quan sát. Nhược điểm: session affinity, kết nối cũ, health check, cache cấu hình và route ưu tiên có thể khiến tỷ lệ nhận thực tế lệch khỏi tỷ lệ mong muốn.

Ví dụ **minh họa**, không phải file cấu hình cho một sản phẩm cụ thể:

```yaml
route: checkout-public
environment: production
weights_before:
  checkout-v1: 90
  checkout-v2: 10
weights_after:
  checkout-v1: 100
  checkout-v2: 0
intent: "Dừng request mới vào revision v2 đang lỗi"
verify: "Request thực tế vào v2 giảm theo thời gian drain"
```

Số `0` không bảo đảm *zero traffic* tại thời điểm vừa lưu cấu hình. Phải xác minh request đang chạy, retries, kết nối trực tiếp bỏ qua gateway và các service gọi `checkout-v2` theo địa chỉ riêng.

### 5.2. Drain endpoint và connection

Khi loại một pod hoặc instance khỏi pool, nên dùng cơ chế **ngừng nhận yêu cầu mới trước khi kết thúc tiến trình** nếu điều kiện cho phép. Các kết nối hiện hữu cần có giới hạn thời gian hợp lý:

- HTTP keep-alive và gRPC multiplexing có thể duy trì nhiều request trên một kết nối.
- WebSocket, streaming và job dài cần chính sách đóng, tiếp tục hoặc reconnect.
- Tác vụ ghi cần biết đã commit hay chưa; client timeout không có nghĩa server đã hủy tác vụ.
- Readiness/liveness probe và thời gian shutdown cần phù hợp với thời gian drain.

Một drain quá gấp có thể làm rơi request hợp lệ; drain quá lâu có thể tiếp tục để traffic mắc kẹt ở đích lỗi. Trong sự cố nguy cơ ghi sai dữ liệu, **chặn nhanh** có thể an toàn hơn cố hoàn tất request đã đi vào nhánh hỏng. Quyết định phải dựa trên tính chất giao dịch.

### 5.3. Định tuyến DNS và global traffic manager

Với traffic liên vùng, hệ thống có thể dùng DNS failover, anycast, global load balancer hoặc các cơ chế định tuyến cấp ứng dụng. Đổi DNS record **không buộc tất cả client đổi đích ngay**: resolver có cache, client lưu IP, kết nối TCP/TLS đã thiết lập và có thể có quy tắc TTL riêng.

Đối với failover toàn region, ngoài bản ghi DNS cần kiểm tra route đến edge, TLS certificate, WAF, firewall, CDN cache, health probe, quota và đường phản hồi. Nếu người dùng còn gắn session vào region cũ, phải biết họ sẽ reconnect hoặc bắt đầu lại giao dịch như thế nào.

Không suy rằng “TTL = 30 giây” thì toàn bộ traffic đã chuyển trong đúng 30 giây. Theo dõi request/connection thực tế ở cả nguồn và đích; truyền thông về phần tồn dư có thể chưa chuyển.

### 5.4. Rollback và traffic shift là hai công cụ có thể phối hợp

- **Dừng rollout/shift:** giữ code lỗi nhưng không gửi request mới vào nó, hữu ích để giảm tác động trong lúc kiểm tra.
- **Rollback:** thay thế hoặc đưa lại code/configuration trước đó. Điều này có thể cần khi phiên bản lỗi vẫn xử lý job nền hoặc đường nội bộ không chịu điều khiển bởi routing.
- **Cả hai:** tạm giảm trọng số revision lỗi về 0, rồi rollback hoặc sửa dứt điểm sau khi xác nhận an toàn.

Trong mọi trường hợp, kiểm tra schema, trạng thái phiên giao dịch và tương thích trước khi triển khai revision cũ.

## 6. Quy trình ứng cứu theo Incident Command

```mermaid
flowchart TD
    A["Phát hiện lỗi, phân cấp và mở Incident Command"] --> B["Xác định nguồn lỗi, phạm vi người dùng, tuyến traffic"]
    B --> C["Chọn đích dự phòng và cấp chuyển phù hợp"]
    C --> D{"Capacity, dependency, dữ liệu, writer an toàn?"}
    D -->|Chưa| E["Giới hạn tải/cô lập nguồn; kiểm tra hoặc chọn phương án khác"]
    E --> C
    D -->|Có| F["IC chốt owner, thứ tự chuyển, ngưỡng dừng, rollback"]
    F --> G["Thực hiện chuyển lưu lượng có kiểm soát"]
    G --> H["Đo traffic thực tế, lỗi, tải đích và tính đúng đắn"]
    H --> I{"Tác động giảm và đích còn an toàn?"}
    I -->|Không| J["Dừng, điều chỉnh hoặc quay lui khi an toàn"]
    J --> C
    I -->|Có| K["Theo dõi ổn định, xử lý backlog, truyền thông"]
    K --> L["Sửa nguyên nhân, kiểm thử, failback/khôi phục dần"]
```

### Bước 1 — Tạo một nhận định có thể kiểm chứng

IC cùng technical lead xác định hệ thống lỗi ở phiên bản, nhóm pod, cluster hay region nào. Ghi rõ **chức năng người dùng đang lỗi**, khoảng thời gian, tác động dữ liệu và luồng phụ thuộc; kiểm tra các thay đổi gần nhất. Ví dụ: lỗi chỉ xuất hiện ở revision `v2` của checkout, còn `v1` cho cùng API và dữ liệu vẫn phục vụ tốt.

Không phỏng đoán từ dashboard toàn cục. Phân tích theo route/revision, vùng, tenant và phiên bản client; giữ chi tiết vừa đủ để tránh biến metric thành nguồn quá tải do nhãn có cardinality cao.

### Bước 2 — Chọn đích và phương án chuyển

Với từng đích, xác nhận **năng lực nhận tăng tải**, phụ thuộc, phiên bản, dữ liệu, tình trạng mạng và khả năng đo sau thay đổi. Xem xét phương án không chuyển toàn bộ, như tắt tính năng phụ, rate limiting có chủ đích hoặc cô lập một tenant/nhóm request lỗi.

Ưu tiên thay đổi **nhỏ nhất đủ giảm ảnh hưởng**, trừ khi cần cắt ngay nguồn có nguy cơ làm hỏng dữ liệu hoặc lan rộng. Một phương án chưa đủ chắc chắn vẫn có thể triển khai trong sự cố khẩn cấp, nhưng phải ghi giả định, người chịu trách nhiệm và cách dừng để tránh tổn thất lớn hơn.

### Bước 3 — Phân vai và chuẩn bị ngưỡng dừng

- **Incident Commander:** chốt ưu tiên, phạm vi, các điểm đánh giá, ai ra quyết định tiếp tục/dừng, và mốc cập nhật.
- **Technical lead/on-call:** kiểm tra đường routing, khả năng tương thích, dữ liệu, capacity, triển khai và đo tác động.
- **Communications lead:** cập nhật bên liên quan về chức năng/vùng suy giảm, trạng thái khôi phục và thời điểm thông tin tiếp.
- **Phụ trách dữ liệu/bảo mật/nghiệp vụ:** tham gia khi chuyển writer, xử lý thanh toán, dữ liệu nhạy cảm, ràng buộc vùng hoặc hậu quả khó đảo ngược.

Ghi ngưỡng dừng **trước** khi chuyển, chẳng hạn: p95 ở đích tăng quá giới hạn chấp nhận; tỷ lệ lỗi giao dịch vượt ngưỡng; connection DB tiến gần mức nguy hiểm; backlog vượt tuổi cho phép; xuất hiện ghi trùng hoặc dữ liệu không nhất quán. **Ngưỡng phải lấy từ SLO/năng lực thực tế**, không dùng một phần trăm mặc định.

### Bước 4 — Chuyển theo bước và đo

Nếu nguồn không gây hại khó đảo ngược, có thể điều chỉnh trọng số từng phần, quan sát một cửa sổ đủ đại diện rồi tiếp tục. Thứ tự ví dụ là `10% → 25% → 50% → 100%`, **không phải lịch bắt buộc**. Trường hợp đích đã được xác minh nhưng nguồn đang làm hỏng dữ liệu, có thể cần chặn đường ghi ngay thay vì giữ các bước canary.

Tại mỗi bước:

1. Ghi thời điểm, rule/trọng số trước–sau, actor và tình trạng hệ thống.
2. Đo tỷ lệ request/connection thực tế ở nguồn và đích; không chỉ nhìn intended weight.
3. Kiểm tra tỷ lệ thành công **nghiệp vụ**, không chỉ HTTP 200; đo độ trễ và lỗi theo nhóm người dùng.
4. Kiểm tra capacity và phụ thuộc ở đích; lưu ý cold cache, retry, queue, database và egress.
5. Đánh giá tiêu chí dừng. Nếu thất bại, giữ nguyên hoặc quay lui theo trạng thái dữ liệu hiện tại.

Không để nhiều người cùng điều chỉnh trọng số, replica, DNS và writer trong những công cụ khác nhau mà thiếu điều phối. Cần một nhật ký quyết định để còn phân tích tín hiệu trước/sau.

### Bước 5 — Xác nhận khôi phục và xử lý phần còn lại

Sau khi đạt tỷ trọng đích mong muốn, tiếp tục quan sát **cửa sổ ổn định phù hợp** với cơ chế lỗi: lỗi tăng theo tải, rò rỉ bộ nhớ hoặc backlog sau một giờ không thể kiểm chứng chỉ bằng vài phút xanh. Xem xét:

- Có còn request chảy về nguồn do cache, sticky session, direct URL hoặc kết nối lâu dài?
- Có request đang xử lý dở, mất kết quả ACK hoặc giao dịch trạng thái chưa rõ?
- Các worker, queue, scheduler, callback từ nhà cung cấp ngoài còn chạy ở nguồn không?
- SLO/SLI và luồng người dùng ở đích có hồi phục? Các vùng khác có bị kéo chậm?
- Dữ liệu đã được đối soát và khả năng ghi có nhất quán không?

Cập nhật trạng thái **đã giảm tác động**, **đã phục hồi chức năng chính** hoặc **đã sửa nguyên nhân lâu dài** một cách chính xác. Nếu chức năng bị tắt, lưu lượng bị giới hạn hoặc một region vẫn ngừng hoạt động, ghi rõ suy giảm còn tồn.

## 7. Ví dụ 1: Canary checkout lỗi sau deploy

**Giả định:** Checkout `v2` được rollout 10% traffic. Sau 7 phút, 5xx của nhóm `v2` tăng lên 15%, trong khi `v1` giữ mức 0,2%. Nhóm ứng trực đã xác minh `v1` đọc được dữ liệu và schema hiện tại, không có thay đổi writer. Các chỉ số sau đây **chỉ minh họa**.

| Thời điểm | Tình trạng | Quyết định và ý nghĩa |
|---|---|---|
| 09:00 | `v2` nhận 10% request | Bắt đầu canary, theo dõi riêng từng revision |
| 09:07 | `v2` có tỷ lệ 5xx tăng mạnh, `v1` ổn định | Dừng mở rộng rollout, IC đánh giá tác động |
| 09:10 | Xác minh `v1` còn capacity và tương thích DB | Có đích an toàn để chuyển request mới |
| 09:11 | Đưa trọng số `v2` về 0, `v1` về 100 | Giảm thiểu trên đường vào; ghi trạng thái và owner |
| 09:14 | Traffic mới tới `v2` gần 0; còn ít request cũ đang drain | Xác nhận mức lan truyền cấu hình và kết nối tồn dư |
| 09:20 | Lỗi checkout trở lại mức nền, đối soát giao dịch chưa hoàn tất | Xác minh phục hồi thực tế; chưa sửa code lỗi |
| Sau sự cố | Tái hiện bug, sửa, kiểm thử, canary lại | Hoàn thành công việc lâu dài và cập nhật runbook |

**Vì sao hiệu quả?** Lỗi khu trú ở revision mới; routing có thể tắt đường lỗi mà không đổi data plane. Tuy nhiên, nếu `v2` cũng tạo background job hoặc viết dữ liệu không tương thích, chỉ đổi tỷ trọng HTTP không đủ; cần cô lập các đường phụ và xử lý dữ liệu đã tạo.

## 8. Ví dụ 2: Một availability zone hỏng, zone đích thiếu headroom

**Giả định:** Một cluster chạy ở ba zone. Zone A mất kết nối với một dependency và liên tục timeout; B và C vẫn hoạt động nhưng tổng công suất dự phòng chỉ nhận thêm khoảng một nửa tải từng vào A. Nếu chuyển toàn bộ A sang B/C, các zone còn lại sẽ chạm giới hạn kết nối DB và gây lỗi dây chuyền.

Đội ứng trực có thể phối hợp các bước:

1. Xác nhận zone A thật sự bị lỗi và các yêu cầu đang bị ảnh hưởng; không phải do shared database khiến mọi zone cùng chậm.
2. Ngừng đưa yêu cầu mới đến các endpoint hỏng trong A nếu an toàn; đo lượng request chưa được phục vụ.
3. Kích hoạt giới hạn tải ưu tiên **luồng cốt lõi**, tắt tính năng phụ hoặc tạm nhận công việc không gấp vào queue có giới hạn.
4. Tăng capacity ở B/C **nếu database, quota và mạng hạ nguồn cho phép**; tránh mở quá nhiều kết nối vào một DB đang sát trần.
5. Tăng tỷ trọng sang B/C từng bước phù hợp tốc độ scale; theo dõi error rate, latency, queue age và giao dịch thành công.
6. Công bố chức năng hoặc người dùng còn bị suy giảm cho đến khi có đủ capacity hoặc zone A được khôi phục.

**Điểm học:** Có thể đạt trạng thái *giảm tác động* bằng cách từ chối một số yêu cầu không ưu tiên hoặc tạm hoãn tác vụ, miễn là hành vi này được thiết kế, đo, công bố và giữ an toàn dữ liệu. Không nên gọi chuyển vùng “thành công” nếu chỉ có dashboard của A xanh vì A đã không còn nhận traffic, trong khi B/C đang trả lỗi nhiều hơn.

## 9. Ví dụ 3: Failover region với database bất đồng bộ

**Giả định:** Region A là writer chính, region B là nơi dự phòng nhận bản sao bất đồng bộ. Region A mất kết nối mạng. Nhiều client báo timeout, nhưng chưa biết một số giao dịch đã được ACK ở A trước khi kết nối đứt hay chưa. Region B vẫn có khả năng phục vụ HTTP.

Chuyển toàn bộ DNS sang B **ngay lập tức** có thể gây vấn đề nếu B chưa nhận đủ dữ liệu và A vẫn có khả năng ghi ở một phần mạng. Trước khi mở luồng ghi tại B, cần thực hiện các bước theo **runbook failover dữ liệu được thiết kế và kiểm thử**:

1. Phân biệt lỗi routing/compute với lỗi storage/database; kiểm tra trạng thái replication và quorum theo cách có thể tin cậy.
2. Xác định tính chấp nhận được của RPO và trạng thái những bản ghi đã ACK nhưng có thể chưa nhân bản; thông báo giới hạn nếu cần.
3. Đảm bảo **chỉ một writer được quyền ghi** thông qua cơ chế fencing/leader election/lease phù hợp; không tự suy A “đã chết” chỉ vì không truy cập được từ một điểm quan sát.
4. Promote hoặc kích hoạt writer dự phòng **theo quy trình hệ quản trị đang dùng**, xác minh database và phụ thuộc đã sẵn sàng.
5. Cập nhật global routing, kiểm tra traffic thực tế, xác thực, session, giao dịch và tải; xử lý request trạng thái không rõ bằng idempotency/đối soát.
6. Khi A quay lại, không tự động bật ghi song song hoặc chuyển traffic về; đánh giá dữ liệu, đồng bộ/failback và an toàn writer ownership trước.

Nếu không thể chứng minh dữ liệu an toàn, IC có thể quyết định đưa API ghi vào chế độ từ chối có chủ đích, tiếp tục phục vụ tính năng đọc đã xác minh nếu phù hợp và công bố tình trạng. **Giảm tính sẵn sàng ngắn hạn có thể là lựa chọn đúng để tránh hỏng dữ liệu khó đảo ngược.**

## 10. Mẫu runbook quyết định chuyển lưu lượng

Mẫu YAML sau để **ghi nhật ký quyết định**, không phải cấu hình tự thực thi hoặc lệnh cho một nền tảng cụ thể. Trong vận hành, thay các giá trị bằng dữ liệu được chứng minh tại thời điểm xảy ra sự cố.

```yaml
incident_id: "INC-EXAMPLE-305"
service: "checkout"
phase: "impact_mitigation"
severity: "Theo thang SEV nội bộ"
decision_owner: "Incident Commander"
technical_owner: "On-call checkout"
communications_owner: "Communications lead"
impact:
  observed: "HTTP 5xx của revision v2 tăng, người dùng thanh toán thất bại"
  affected_scope: "Checkout production, nhóm lưu lượng tới revision v2"
  data_risk: "Đang đối soát giao dịch chưa hoàn tất"
traffic_change:
  mechanism: "Load balancer weighted routing"
  source: "checkout-v2"
  destination: "checkout-v1"
  before: "v1=90%; v2=10%"
  desired: "v1=100%; v2=0%"
  action_started_at: "Ghi timestamp có timezone"
  reason: "Lỗi khu trú tại v2; v1 được xác minh tương thích"
preconditions:
  - "v1 đủ sức nhận lưu lượng chuyển sang"
  - "v1 tương thích schema và dữ liệu"
  - "Không còn đường ghi/job v2 gây hại chưa được cô lập"
  - "Đã ghi rule routing và revision trước thao tác"
expected_effect:
  - "Số request mới đến v2 giảm"
  - "Tỷ lệ giao dịch checkout thành công hồi phục"
verification:
  - "Đo request thực tế theo revision, cả in-flight và sticky session"
  - "So sánh 5xx, p95 và mức sử dụng DB/queue"
  - "Đối soát giao dịch trùng, thiếu và trạng thái chưa rõ"
stop_conditions:
  - "Tải của v1 hoặc database vượt ngưỡng an toàn"
  - "Phát hiện sai lệch dữ liệu hoặc giao dịch trùng"
  - "Lỗi người dùng không giảm sau cửa sổ quan sát"
failure_response: "Dừng mở rộng; đánh giá lại tuyến và khả năng hoàn tác"
residual_risks:
  - "Request đã đến v2 có thể còn đang xử lý"
  - "Nguyên nhân code v2 chưa được sửa"
communications:
  current_state: "Đang giảm thiểu; chưa tuyên bố khôi phục"
  next_update: "Theo mốc IC ấn định"
review: "Tại mốc đánh giá lại và bàn giao ca"
follow_up:
  - "Sửa nguyên nhân lỗi revision v2"
  - "Kiểm thử đường rollback, drain và canary"
  - "Cập nhật runbook và postmortem không đổ lỗi"
```

Với chuyển **region có writer riêng**, mẫu trên cần bổ sung trạng thái replication, RPO/RTO, quy trình fencing, owner dữ liệu, thứ tự promote và cách xác minh failback. Không thay thế runbook chuyên biệt của database bằng một YAML tổng quát.

## 11. Bằng chứng để kết luận chuyển lưu lượng thành công

Khi đọc dashboard sau khi chuyển, phải xác định chỉ số đang tính trên **traffic đã tới server** hay **toàn bộ nhu cầu người dùng**. Một nguồn bị rút khỏi load balancer sẽ tự có lượng request lỗi giảm; điều này không chứng minh toàn bộ người dùng được phục vụ ở nơi khác.

| Nhóm kiểm chứng | Điều cần quan sát | Dấu hiệu phải nghi ngờ |
|---|---|---|
| **Routing thực tế** | Lượng request/connection ở nguồn giảm tương ứng; đích tăng theo kỳ vọng | Intended weight đã đổi nhưng client vẫn đến nguồn |
| **Trải nghiệm người dùng** | Tỉ lệ giao dịch thành công, lỗi, p95/p99 và các luồng cốt lõi phục hồi | 5xx giảm do từ chối sớm hoặc traffic biến mất |
| **Năng lực đích** | CPU, memory, DB connection, queue, network và quota trong mức an toàn | Autoscaler không theo kịp, retry storm hoặc overload chuyển vùng |
| **Độ ổn định** | Chỉ số giữ mức chấp nhận trong cửa sổ phù hợp với chu kỳ tải | Chỉ xanh trong vài phút, cache chưa nóng, backlog vẫn tích tụ |
| **Dữ liệu và tác vụ tồn** | Không thiếu/trùng giao dịch; đối soát, retry và queue có kế hoạch xử lý | ACK không rõ, ghi đôi, queue bị xóa hoặc job cũ vẫn chạy |
| **Phạm vi ảnh hưởng** | Không lan sang vùng/tenant trước đó khỏe; phần còn suy giảm được ghi lại | Tỷ lệ lỗi tổng giảm nhưng một nhóm người dùng tiếp tục bị ảnh hưởng |

### Theo dõi hiện tượng “không chuyển hết”

Một số request có thể còn đến nguồn do DNS cache, direct connection, sticky session hoặc background job. Phải phân biệt:

- **Traffic tồn dư dự kiến:** in-flight request đang drain có điểm kết thúc được theo dõi.
- **Traffic bất thường:** request mới vẫn được route do rule khác, service discovery cache hoặc client hard-code đích.
- **Traffic ngoài ingress:** worker, scheduler, webhook, internal RPC hoặc replication chưa chuyển/cô lập.

Không vội terminate mọi kết nối chỉ để đạt số `0` trên dashboard; với tác vụ có tác dụng phụ, cắt giữa chừng có thể làm trạng thái không xác định. Nếu nguồn thực sự đang gây tổn hại dữ liệu, cần ưu tiên cơ chế ngăn ghi đã thiết kế.

## 12. Khi không có đích chuyển an toàn

Đôi khi cả hai region cùng phụ thuộc database lỗi, hoặc nơi dự phòng không có năng lực/độ đồng bộ đủ tốt. **Không cố failover bằng mọi giá.** Trong giới hạn được tổ chức cho phép, cân nhắc:

- Tắt tính năng không thiết yếu bằng feature flag, cô lập dependency lỗi.
- Rate limit/load shedding có chủ đích để ưu tiên luồng cốt lõi; báo rõ giới hạn sử dụng.
- Tạm ngừng ghi dễ gây sai lệch, cho phép truy vấn đọc đã được kiểm chứng nếu chính sách cho phép.
- Đưa tác vụ không gấp vào queue có giới hạn và thời hạn lưu giữ, với đường replay an toàn.
- Khôi phục capacity tại nguồn hoặc mở đích khác theo quy trình đã kiểm thử; escalation chuyên gia DB/network/security.

Các phương án này cần **chỉ số thành công, giới hạn thời gian, owner và cơ chế ngừng**. Một trạng thái “maintenance mode” có thể làm giảm SLI khả dụng nhưng vẫn đúng hơn việc trả kết quả sai hoặc tính tiền trùng.

## 13. Phục hồi và failback sau khi sự cố ổn định

Đưa traffic trở lại nguồn không đơn giản là đảo trọng số, nhất là khi đã chuyển writer/database. Nên thực hiện:

1. **Xác minh nguyên nhân:** lỗi version, network, resource exhaustion hay dữ liệu đã được giải quyết; có test và bằng chứng phù hợp.
2. **Xác nhận nguồn sẵn sàng:** revision đã kiểm thử, kết nối dependency, cache, quota, chứng chỉ, capacity và health check đều đúng.
3. **Kiểm tra dữ liệu:** nếu có failover writer, hoàn tất đồng bộ, xác định writer duy nhất, đánh giá bản ghi chưa đối soát và thực hiện kế hoạch failback của hệ quản trị.
4. **Chuyển từng phần:** dùng canary/weighted routing khi phù hợp; đo người dùng và tải của cả nguồn lẫn đích, giữ ngưỡng dừng.
5. **Xử lý backlog và kết nối cũ:** kiểm tra queue, job nền, session, webhook, retry và tài nguyên còn được ghim vào hệ thống dự phòng.
6. **Đóng vòng lặp:** ghi mốc phục hồi, cập nhật thông báo, gỡ workaround khi an toàn, giao action item cho người chịu trách nhiệm và đưa tình huống vào diễn tập.

Postmortem không đổ lỗi nên hỏi: Vì sao hệ thống không tự cô lập failure domain? Đích dự phòng có đủ headroom không? Tại sao traffic không chuyển hết? Quy trình writer fencing có được kiểm chứng không? Cảnh báo có phân tách theo revision/region không? Các câu hỏi này giúp cải thiện **năng lực dự phòng, quan sát, quy trình vận hành và thiết kế kiến trúc**, thay vì chỉ ghi “cần thao tác nhanh hơn”.

## 14. Sai lầm phổ biến

| Nhận định sai | Hệ quả | Cách làm phù hợp |
|---|---|---|
| “Đích hiện healthy nên chuyển được 100% traffic.” | Đích không đủ capacity, hạ nguồn quá tải | Tính headroom theo peak và shared dependencies, có kế hoạch giới hạn tải |
| “DNS đã đổi, toàn bộ người dùng đã sang vùng mới.” | Resolver cache và kết nối lâu sống vẫn bám vùng cũ | Đo traffic thực tế và xử lý kết nối tồn dư |
| “Rollback cùng traffic shift là một thao tác.” | Code cũ có thể không tương thích schema, job nền tiếp tục chạy | Kiểm tra từng đường xử lý và trạng thái dữ liệu |
| “Region A không phản hồi, chắc chắn không còn writer.” | Split-brain khi A vẫn ghi và B cũng được mở ghi | Fencing/leader election và quy trình promote có kiểm chứng |
| “Lỗi giảm ở nguồn chứng tỏ sự cố hết.” | Người dùng mất đường vào hoặc đích nhận bị quá tải | Đo tỷ lệ thành công đầu cuối và tổng nhu cầu |
| “Chuyển xong có thể xóa queue cũ.” | Mất tác vụ hợp lệ hoặc trạng thái giao dịch | Đối soát, replay có idempotency và giới hạn phù hợp |
| “Có thể failback ngay khi nguồn xanh lại.” | Dữ liệu hai phía khác nhau, chuyển tải dao động | Hoàn tất kiểm chứng dữ liệu và chuyển dần có ngưỡng dừng |
| “Sau khi giảm tải khỏi vùng lỗi thì không cần truyền thông.” | Người dùng ở nhóm tồn dư vẫn lỗi; chức năng có thể suy giảm | Cập nhật phạm vi đã/ chưa phục hồi và mốc thông tin tiếp |

## 15. Bài tập tình huống

**Tình huống A — Canary không khỏe.** Revision mới nhận 5% lưu lượng của API báo giá, có 12% request lỗi, revision cũ vẫn ổn định và tương thích database. Bạn nên đổi global DNS, thêm node hay tạm dừng rollout và đưa weight revision mới về 0?

*Gợi ý:* Cô lập ở cấp revision trước, vì đây là phạm vi phù hợp và có đích đã xác minh. Sau đổi, đo request thực tế, in-flight, lỗi và kết quả báo giá. Không kết luận đã sửa code cho đến khi điều tra hoàn tất.

**Tình huống B — Chuyển một vùng sang vùng đang gần đầy.** Region A có 30% yêu cầu, region B 70%; region B đang ở 85% giới hạn kết nối DB. Region A bắt đầu timeout. Đội muốn chuyển toàn bộ traffic sang B ngay.

*Gợi ý:* Kiểm tra capacity DB, timeout, retry và năng lực tăng thêm trước khi quyết định. Có thể cần giảm tải chức năng phụ, hạn chế concurrency hoặc mở năng lực đã được kiểm chứng; tránh đẩy B vào trạng thái lỗi dây chuyền. Nếu A đang gây tổn hại dữ liệu thì phải ưu tiên cô lập nguồn gây hại và thông báo suy giảm.

**Tình huống C — Writer chưa chắc đã dừng.** Region chính mất kết nối từ trung tâm giám sát; region dự phòng còn thiếu một phần log giao dịch và có thể promote để nhận ghi. Có người đề nghị chỉ đổi DNS là xong.

*Gợi ý:* Không đủ an toàn. Cần xử lý quyền ghi duy nhất, replication/RPO, fencing và trạng thái giao dịch chưa rõ. Nếu không thể xác minh, có thể tạm từ chối ghi trong lúc tiến hành failover dữ liệu theo runbook.

**Tình huống D — 100% trọng số đã chuyển nhưng còn lỗi.** Trọng số region A đã về 0, region B nhận yêu cầu tốt; một số mobile client vẫn kết nối WebSocket với A và worker thanh toán ở A còn xử lý job.

*Gợi ý:* Phân biệt cấu hình với kết nối thực tế và lưu lượng nền. Kiểm tra client reconnect, drain có giới hạn, worker ownership và tính đúng đắn giao dịch. Báo trạng thái *mitigated* với rủi ro tồn dư thay vì tuyên bố đã rút sạch nguồn.

## 16. Checklist dùng trong ca trực

**Trước khi chuyển**

- [ ] Mô tả lỗi theo người dùng, revision/instance/cluster/region, dữ liệu và mức nghiêm trọng.
- [ ] Xác định ranh giới chuyển phù hợp và tất cả luồng traffic/job chịu tác động.
- [ ] Kiểm tra capacity, quota, dependency và khả năng chịu tải của đích.
- [ ] Kiểm tra API/schema/configuration, session, dữ liệu, RPO/RTO và quyền ghi khi có state.
- [ ] Ghi routing/revision cũ, owner, ngưỡng dừng, điều kiện quay lui và cách đo hiệu quả.
- [ ] IC thống nhất quyết định và thời điểm truyền thông tiếp.

**Trong và sau khi chuyển**

- [ ] Thực hiện theo bước khi an toàn; ghi thời gian, rule/trọng số và người thao tác.
- [ ] Đo lượng traffic **thực** tới nguồn và đích, gồm kết nối còn mở và luồng ngoài ingress.
- [ ] Xác minh SLI/luồng nghiệp vụ, tài nguyên của đích và phụ thuộc hạ nguồn.
- [ ] Đối soát request chưa rõ, queue, tác vụ nền và tính đúng đắn dữ liệu.
- [ ] Dừng hoặc điều chỉnh nếu ngưỡng xấu vượt giới hạn, tránh chuyển tải qua lại liên tục.
- [ ] Cập nhật tình trạng còn suy giảm; giao owner và mốc xem xét cho biện pháp tình thế.
- [ ] Chỉ failback khi nguồn, dữ liệu và quyền ghi đã an toàn; cập nhật postmortem/runbook.

## Ghi nhớ

**Chuyển lưu lượng là thay đổi đường phục vụ, không phải phép bảo đảm khôi phục.** Hành động đúng có ba điều kiện đồng thời: **cắt được đường lỗi**, **đích nhận an toàn và đủ năng lực**, **người dùng cùng dữ liệu thực sự được bảo vệ**. Một cuộc ứng cứu tốt cần biết traffic còn tồn ở nguồn, tải phát sinh ở đích, trạng thái giao dịch chưa rõ và điều kiện dừng nếu giả thuyết sai.

Trong Incident Command, hãy chọn phạm vi nhỏ nhất đủ hiệu quả, phối hợp quyết định kỹ thuật với an toàn dữ liệu, theo dõi bằng chứng đầu cuối và truyền thông rõ các giới hạn còn tồn. Sau ổn định, hoàn tất sửa lỗi, khôi phục lưu lượng có kiểm soát, đối soát công việc tồn và cải tiến diễn tập, runbook, postmortem để lần chuyển tiếp theo an toàn và nhanh hơn.
