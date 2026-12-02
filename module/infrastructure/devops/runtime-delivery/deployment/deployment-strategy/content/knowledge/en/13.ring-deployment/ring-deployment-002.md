# Tổ chức vòng nội bộ, nhóm tự nguyện, nhóm đại diện và toàn bộ người dùng

> **Chương: Triển khai theo vòng.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn tổ chức các vòng phát hành tăng dần từ nội bộ, nhóm tự nguyện, nhóm đại diện đến toàn bộ người dùng. Mục tiêu là **mở rộng phạm vi theo từng bước có kiểm soát, học từ mỗi vòng và chỉ chuyển tiếp khi bằng chứng đủ tin cậy**.

## 1. Ring deployment là gì?

Ring deployment (triển khai theo vòng) là cách phát hành một phiên bản mới lần lượt tới các nhóm người dùng, thiết bị, tenant, site hoặc workload được xác định trước. Mỗi vòng có phạm vi ảnh hưởng, điều kiện tham gia và tiêu chí nghiệm thu riêng. Khi vòng hiện tại hoạt động ổn định, nhóm phát hành mới mở rộng sang vòng tiếp theo.

Một cấu trúc thường gặp:

```text
Ring 0 — Nội bộ / dogfood
       |
       v
Ring 1 — Nhóm tự nguyện / early adopters
       |
       v
Ring 2 — Nhóm đại diện có kiểm soát
       |
       v
Ring 3 — Phạm vi rộng / phần lớn người dùng
       |
       v
Ring 4 — Toàn bộ người dùng / fleet
```

Tên gọi và số vòng có thể thay đổi theo tổ chức. Một số đội gộp nhóm nội bộ với nhóm tự nguyện; một số đội có vòng riêng cho region, tenant lớn, thiết bị đặc thù hoặc workload quan trọng. Điều quan trọng không phải số lượng vòng cố định, mà là mỗi vòng có:

- Đối tượng được đưa vào và lý do chọn.
- Phạm vi traffic/tài nguyên bị ảnh hưởng.
- Phiên bản, cấu hình và chính sách flag áp dụng.
- Metric và guardrail cần đạt.
- Thời gian quan sát và số mẫu tối thiểu.
- Người chịu trách nhiệm quyết định tiếp tục, tạm dừng hoặc rollback.
- Kế hoạch quay lại trạng thái ổn định nếu phát hiện lỗi.

Ring deployment thường được dùng cho ứng dụng desktop/mobile, hệ điều hành, agent, thiết bị IoT, SaaS nhiều tenant và dịch vụ cloud. Với phần mềm client, vòng có thể dựa trên nhóm thiết bị hoặc người dùng. Với backend, vòng có thể dựa trên cluster, region, tenant, shard hoặc cohort traffic.

## 2. Vì sao nên phát hành theo vòng?

Một bản phát hành có thể vượt qua unit test, integration test và staging nhưng vẫn gặp vấn đề trong môi trường thực: thiết bị khác nhau, dữ liệu cũ, cấu hình riêng, tải đột biến, dependency không đồng nhất hoặc hành vi người dùng khó dự đoán.

Phát hành toàn bộ cùng lúc khiến một lỗi chưa được phát hiện có thể ảnh hưởng diện rộng. Ring deployment tạo các điểm dừng để:

1. Kiểm chứng chức năng trong điều kiện sử dụng thực tế nhưng phạm vi nhỏ.
2. Thu thập lỗi và phản hồi trước khi mở rộng.
3. Kiểm tra những nhóm có đặc tính khác nhau như region, thiết bị, gói dịch vụ hoặc workload.
4. Giảm blast radius khi bản mới có lỗi.
5. Xác nhận năng lực hỗ trợ, giám sát và rollback trước khi phát hành rộng.
6. Điều chỉnh tốc độ rollout dựa trên bằng chứng thay vì một lịch cố định.

Ring deployment không tự động làm bản phát hành an toàn. Nếu vòng đầu tiên chứa sai đối tượng, metric không đủ hoặc rollback không hoạt động, lỗi vẫn có thể lan sang các vòng tiếp theo.

## 3. Thiết kế các vòng phát hành

### 3.1. Ring 0 — Nội bộ và dogfooding

Ring 0 là nhóm nhỏ do tổ chức kiểm soát, thường gồm kỹ sư, QA, SRE, product owner, support hoặc nhân viên nội bộ. Có thể triển khai trong môi trường pre-production trước, sau đó dùng một nhóm nội bộ trên production nếu cần kiểm tra dependency và dữ liệu thực.

Mục tiêu:

- Kiểm tra cài đặt, khởi động, nâng cấp và cấu hình.
- Xác nhận luồng nghiệp vụ chính.
- Kiểm tra log, metric, tracing, alert và runbook.
- Phát hiện lỗi dễ tái hiện trước khi người dùng bên ngoài tiếp xúc.
- Thử nghiệm rollback và khả năng hỗ trợ.

Giới hạn:

- Nhân viên nội bộ thường có kiến thức kỹ thuật và hành vi khác khách hàng.
- Dữ liệu nội bộ có thể sạch hơn hoặc ít đa dạng hơn dữ liệu production.
- Tải và thiết bị có thể không đại diện cho toàn bộ người dùng.

Vì vậy, Ring 0 đạt không có nghĩa bản phát hành đã sẵn sàng cho toàn bộ khách hàng. Nó chỉ xác nhận những điều kiện đầu tiên.

### 3.2. Ring 1 — Nhóm tự nguyện và early adopters

Ring 1 gồm người dùng hoặc tenant tự nguyện tham gia chương trình preview/early access, hoặc nhóm khách hàng đã đồng ý thử nghiệm.

Mục tiêu:

- Thu phản hồi từ người sử dụng thật.
- Kiểm tra workflow và dữ liệu thực tế trong phạm vi có thể hỗ trợ.
- Phát hiện vấn đề về usability, tích hợp và cấu hình đặc thù.
- Xác nhận tài liệu, support và quy trình liên lạc khi có lỗi.

Nhóm tự nguyện thường có ưu điểm là hợp tác và phản hồi nhanh. Nhưng họ có thể là người dùng am hiểu công nghệ, chấp nhận rủi ro cao và không đại diện cho số đông. Kết quả Ring 1 cần được diễn giải đúng: phản hồi tốt từ early adopters không chứng minh trải nghiệm của người dùng phổ thông sẽ tương tự.

Phải có cơ chế đăng ký/rút khỏi chương trình, thông báo phạm vi thử nghiệm, cách gửi phản hồi và cách trở về phiên bản ổn định nếu cần.

### 3.3. Ring 2 — Nhóm đại diện có kiểm soát

Ring 2 được chọn để phản ánh cơ cấu người dùng và điều kiện vận hành thực tế. Việc chọn nhóm nên dựa trên các thuộc tính có thể ảnh hưởng tới kết quả:

- Region, network, timezone và ngôn ngữ.
- Loại thiết bị, hệ điều hành, phiên bản client và cấu hình phần cứng.
- Gói sản phẩm, quy mô tenant và mức sử dụng.
- Loại workflow, quyền hạn và tích hợp bên ngoài.
- Mức traffic, số giao dịch và thời điểm cao điểm.
- Đặc điểm dữ liệu cũ/mới hoặc trạng thái migration.

Mục tiêu không phải chọn một nhóm “trung bình” duy nhất. Cần bảo đảm những phân khúc có rủi ro cao đều được đại diện, nhưng vẫn giới hạn blast radius. Có thể chia Ring 2 thành các wave nhỏ theo region hoặc nhóm thiết bị để dễ quan sát.

### 3.4. Ring 3 — Phạm vi rộng

Ring 3 mở rộng tới phần lớn người dùng hoặc workload sau khi các vòng trước đạt tiêu chí. Ở giai đoạn này:

- Tải và độ đa dạng tăng đáng kể.
- Metric có thể rõ hơn do số mẫu lớn.
- Một số lỗi hiếm hoặc chỉ xuất hiện ở quy mô lớn mới bắt đầu lộ ra.
- Capacity, rate limit, support và downstream dependency chịu áp lực cao hơn.

Không nên bỏ qua kiểm tra capacity chỉ vì Ring 2 ổn định. Khi traffic tăng, queue lag, database connection, cache, API quota và chi phí có thể thay đổi phi tuyến.

### 3.5. Ring 4 — Toàn bộ người dùng

Ring cuối đưa phiên bản tới toàn bộ phạm vi mục tiêu. Trước khi vào vòng này, cần xác nhận:

- Các vòng trước đạt guardrail và không còn blocker nghiêm trọng.
- Phân khúc quan trọng đã được kiểm tra hoặc có ngoại lệ được phê duyệt.
- Hệ thống hỗ trợ, monitoring và capacity đáp ứng quy mô toàn bộ.
- Rollback/forward-fix đã được chuẩn bị và có người chịu trách nhiệm.
- Tương thích dữ liệu, API, client và dependency được xác minh.
- Quyết định mở rộng được ghi lại và có thể kiểm toán.

“100% rollout” chỉ nói về phạm vi triển khai theo policy. Nó không đảm bảo mọi thiết bị đã cài xong, mọi client đã khởi động phiên bản mới hoặc mọi cache đã hết hạn. Cần định nghĩa rõ trạng thái hoàn tất theo từng loại workload.

## 4. Không phải mọi vòng đều là một tỷ lệ phần trăm

Ring deployment có thể được tổ chức theo nhóm có ý nghĩa nghiệp vụ/kỹ thuật, không nhất thiết là 1%, 5%, 10%, 50%, 100%.

| Cách phân vòng | Ví dụ | Lợi ích | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Theo user cohort | Nhân viên → tự nguyện → nhóm đại diện → toàn bộ user | Dễ quản lý trải nghiệm và phản hồi | User share không đồng nghĩa traffic share |
| Theo tenant | Tenant nội bộ → tenant preview → tenant đại diện → tất cả tenant | Giữ workflow nhất quán trong tổ chức | Tenant lớn có thể chiếm phần lớn tải |
| Theo region/site | Một site → một region → nhiều region → toàn cầu | Khoanh vùng sự cố và kiểm tra hạ tầng địa phương | Region có thể khác nhau về tải và dependency |
| Theo thiết bị/fleet | Thiết bị lab → nhóm pilot → model đại diện → toàn fleet | Phù hợp agent, OS, firmware và IoT | Thiết bị offline có thể cập nhật muộn |
| Theo workload | Service ít quan trọng → service đại diện → luồng cốt lõi | Giảm rủi ro hạ tầng | Workload chia sẻ database có thể ảnh hưởng lẫn nhau |
| Theo traffic weight | 1% → 5% → 25% → 50% → 100% | Điều khiển tải tăng dần | Không tự bảo đảm cohort người dùng ổn định |

Có thể kết hợp nhiều chiều. Ví dụ Ring 2 chỉ gồm 5% tenant, nhưng phải có tenant nhỏ/lớn, nhiều region và nhiều gói dịch vụ. Cần mô tả rõ điều kiện tham gia để tránh chọn nhầm một nhóm thuận tiện nhưng thiếu tính đại diện.

## 5. Chọn nhóm đại diện và tránh selection bias

Nhóm đại diện phải phản ánh các yếu tố có khả năng làm thay đổi kết quả. Không nhất thiết phải đại diện chính xác mọi đặc điểm dân số; hãy ưu tiên thuộc tính có liên quan tới rủi ro kỹ thuật và hành vi nghiệp vụ.

### 5.1. Lập ma trận phân khúc

Ví dụ với một ứng dụng SaaS:

| Phân khúc | Lý do cần đại diện | Bằng chứng cần thu |
| --- | --- | --- |
| Tenant nhỏ | Số lượng lớn, workflow đơn giản | Tỷ lệ lỗi, onboarding, latency |
| Tenant lớn | Nhiều user, nhiều request và dữ liệu lớn | Saturation, concurrency, query performance |
| Region có latency cao | Network và dependency khác biệt | p95/p99 latency, timeout, retry |
| Client phiên bản cũ | Có thể phụ thuộc API contract cũ | Contract test, lỗi tương thích |
| Tenant có tích hợp ngoài | Webhook/API partner có thể khác | Delivery rate, schema, rate limit |
| Dữ liệu lâu năm | Có trạng thái/record cũ | Migration compatibility, data invariant |

### 5.2. Selection bias ở nhóm tự nguyện

Người tự nguyện thường có động cơ, mức độ hiểu biết và mức chấp nhận lỗi khác người dùng bình thường. Nếu chỉ dựa vào họ, nhóm phát hành có thể bỏ sót:

- Người dùng ít kỹ năng kỹ thuật.
- Thiết bị hoặc mạng cũ.
- Workflow ít phổ biến nhưng quan trọng.
- Tenant có tích hợp phức tạp.
- Người dùng chỉ hoạt động vào giờ cao điểm hoặc cuối kỳ.

Vì vậy, nhóm tự nguyện nên là một vòng riêng. Ring đại diện cần được chọn theo tiêu chí đã xác định trước, có thể lấy mẫu ngẫu nhiên trong từng strata và có giới hạn theo blast radius.

### 5.3. Cân bằng giữa tính đại diện và mức rủi ro

Một nhóm rất đại diện có thể lớn và làm tăng phạm vi ảnh hưởng. Một nhóm rất nhỏ có thể an toàn nhưng không đủ mẫu để phát hiện lỗi. Hãy cân bằng:

- Số đơn vị độc lập (user/tenant/device/site).
- Lưu lượng và số giao dịch.
- Mức độ quan trọng của workflow.
- Khả năng giám sát và hỗ trợ.
- Khả năng rollback ở từng nhóm.

Nếu chỉ có vài tenant lớn, nên triển khai từng tenant theo thứ tự có chủ đích và quan sát riêng. Không để một tenant lớn vô tình chiếm 40% traffic của vòng pilot nếu kế hoạch chỉ dự trù 5%.

## 6. Tiêu chí promotion giữa các vòng

Mỗi ring cần một release gate. Không chuyển vòng chỉ vì đã hết thời gian chờ hoặc vì không có ai báo lỗi.

### 6.1. Nhóm tiêu chí

| Nhóm | Ví dụ chỉ số/kiểm tra | Điều kiện cần xem xét |
| --- | --- | --- |
| Health | Startup/readiness, crash loop, restart, heartbeat | Không có lỗi khởi động kéo dài |
| Reliability | 5xx, timeout, connection reset, retry | Trong SLO và không xấu hơn baseline quá ngưỡng |
| Performance | p95/p99 latency, CPU, memory, queue lag | Đủ capacity ở quy mô vòng kế tiếp |
| Business | Đơn hàng, thanh toán, phê duyệt, đồng bộ | Tỷ lệ thành công và invariant đạt |
| Compatibility | API, schema, client, event, session | Các phiên bản cùng tồn tại hoạt động đúng |
| Security | Permission, secret, audit, policy | Không có vi phạm nghiêm trọng |
| Support | Ticket, phản hồi, hướng dẫn, runbook | Đội hỗ trợ xử lý được vấn đề phát sinh |
| Recovery | Rollback time, data recovery, feature kill switch | Có thể phục hồi trong RTO/RPO đã định |

### 6.2. Quy tắc Continue, Pause và Rollback

- **Continue:** metric đủ mẫu, guardrail đạt, không có blocker, capacity và rollback sẵn sàng.
- **Pause:** chưa đủ mẫu, telemetry không đáng tin, có tín hiệu bất thường cần điều tra hoặc support chưa sẵn sàng.
- **Rollback/Abort:** lỗi nghiêm trọng, dữ liệu sai, vi phạm bảo mật, SLO bị đe dọa hoặc không thể bảo đảm an toàn cho vòng tiếp theo.

Một lỗi bảo mật hoặc data integrity nghiêm trọng cần dừng ngay, không đợi hai cửa sổ metric liên tiếp. Ngược lại, một chênh lệch nhỏ trong mẫu thấp có thể cần pause để xác minh thay vì rollback vội vàng.

### 6.3. Thời gian quan sát phải phù hợp chu kỳ sử dụng

Một vòng chỉ quan sát trong 30 phút có thể không phát hiện lỗi xuất hiện cuối ngày, cuối tuần hoặc cuối chu kỳ thanh toán. Chọn cửa sổ theo:

- Tần suất sử dụng tính năng.
- Chu kỳ batch và scheduler.
- Thời gian đồng bộ dữ liệu.
- Chu kỳ cache/credential/token.
- Các đợt tải cao và thời điểm nghiệp vụ quan trọng.

Nếu lỗi chỉ xuất hiện khi tenant chốt sổ cuối tháng, cần kiểm thử hoặc quan sát qua chu kỳ phù hợp trước khi mở rộng. “Không có lỗi trong 1 giờ” không đủ nếu workflow quan trọng chỉ chạy mỗi tuần một lần.

## 7. Thiết kế telemetry cho từng ring

Mỗi request, thiết bị hoặc workload cần có metadata đủ để phân biệt:

- Release/version đang chạy.
- Ring và cohort.
- Environment, region/site và loại thiết bị/workload.
- Thời điểm bắt đầu rollout và config revision.
- Trạng thái health và kết quả cập nhật.

Metric cần tách theo ring để không che khuất lỗi ở nhóm nhỏ. Ví dụ, nếu Ring 1 có 2% traffic và error rate 50%, trong khi phần còn lại không lỗi, metric tổng có thể chỉ khoảng 1%. Con số tổng này có thể khiến sự cố ở ring nhỏ bị đánh giá thấp.

### 7.1. Metric tối thiểu

| Metric | Mục đích |
| --- | --- |
| Eligible / assigned / installed / active | Phân biệt ai đủ điều kiện, ai được gán, ai đã cài và ai thực sự chạy phiên bản |
| Request count theo ring | Đo traffic thực tế, không chỉ số lượng user |
| Error/timeout theo ring | Phát hiện suy giảm riêng nhóm |
| p95/p99 latency | Phát hiện tail latency |
| CPU/RAM/disk/network | Kiểm tra tác động tài nguyên |
| Update success/failure | Tỷ lệ thiết bị/workload cập nhật thành công |
| Rollback count và duration | Đánh giá khả năng phục hồi |
| Business outcome | Đo luồng nghiệp vụ chính |
| Support tickets/feedback | Nhận biết vấn đề chưa xuất hiện trong metric kỹ thuật |

### 7.2. Phân biệt trạng thái triển khai và trạng thái sử dụng

Một thiết bị có thể đã tải gói nhưng chưa cài; một Pod có thể đã chạy image mới nhưng readiness chưa đạt; một user có thể được gán vào ring nhưng chưa sử dụng tính năng.

Nên theo dõi riêng:

1. **Eligible:** nằm trong phạm vi có thể nhận release.
2. **Assigned:** được chọn vào ring.
3. **Delivered:** artifact/config đã được gửi hoặc tải xuống.
4. **Installed/deployed:** phiên bản mới đã được cài hoặc rollout.
5. **Healthy:** vượt qua health check.
6. **Active/exposed:** thực sự xử lý traffic hoặc user đã sử dụng.

Chỉ báo cáo “95% rollout” mà không nói mẫu số là eligible, assigned, installed hay active sẽ dễ gây hiểu nhầm.

## 8. Điều phối vòng theo từng loại hệ thống

### 8.1. SaaS/backend

Có thể chia vòng theo tenant, region, cluster hoặc cohort:

- Tạo một tập tenant nội bộ.
- Route tenant preview vào cluster/version mới.
- Mở rộng theo strata tenant và region.
- Dùng feature flag hoặc gateway để kiểm soát cohort.
- Giữ Stable đủ capacity trong thời gian rollback.

Khi nhiều tenant dùng chung database, phải bảo đảm schema và dữ liệu tương thích giữa tenant ở các ring. Nếu một migration thay đổi cấu trúc dùng chung, không thể giả định tenant ở ring cũ không bị ảnh hưởng.

### 8.2. Desktop/mobile client

Vòng có thể dựa trên user, device ID, OS version hoặc kênh phân phối:

- Internal build.
- Beta/preview opt-in.
- Nhóm đại diện theo thiết bị/OS/region.
- Progressive store rollout.
- Full availability.

Thiết bị offline hoặc người dùng không mở ứng dụng có thể nhận bản mới muộn. Cần xác định phiên bản cũ được hỗ trợ trong bao lâu, API có tương thích và có cơ chế rollback/downgrade an toàn không. Một số store hoặc nền tảng không hỗ trợ downgrade trực tiếp; khi đó rollback có thể cần hotfix hoặc server-side feature disable.

### 8.3. IoT/agent/firmware fleet

Vòng nên cân nhắc loại thiết bị, site, mạng, nguồn điện, firmware hiện tại và khả năng phục hồi từ xa. Với thiết bị khó tiếp cận, cần:

- Signed artifact và xác minh integrity.
- A/B partition hoặc boot fallback nếu phần cứng hỗ trợ.
- Watchdog và health signal sau cập nhật.
- Rate limit theo site/network.
- Staged download để tránh bão tải.
- Kênh quản trị để dừng wave và thu thập trạng thái.

Không nên đưa toàn bộ thiết bị cùng model vào vòng đầu nếu chúng cùng dùng một dependency hoặc firmware có lỗi có thể làm mất khả năng kết nối từ xa.

### 8.4. Kubernetes/cloud workload

Ring có thể là namespace, cluster, region hoặc tập tenant được route tới version mới. Có thể dùng:

- GitOps promotion qua từng environment/cluster.
- Deployment/Argo Rollouts cho progressive delivery trong cluster.
- Gateway/service mesh để route tenant/cohort.
- Feature flags để kiểm soát chức năng sau khi deploy.

Phải phân biệt ring ở cấp cluster với Canary ở cấp request. Một cluster pilot có thể nhận toàn bộ traffic của một nhóm tenant; Canary trong cluster lại chia request giữa Stable và phiên bản mới. Hai cấp có thể phối hợp nhưng cần đo và quản trị riêng.

## 9. Ví dụ kế hoạch ring deployment cho một dịch vụ SaaS

Giả sử `billing-api` phát hành phiên bản 4.3, thay đổi workflow hóa đơn và query database. Dịch vụ có 1.000 tenant ở ba region, gồm nhiều gói và kích thước khác nhau.

| Ring | Đối tượng | Phạm vi dự kiến | Mục tiêu và điều kiện chuyển tiếp |
| --- | --- | --- | --- |
| Ring 0 | Nhân viên và tenant kiểm thử nội bộ | 5 tenant nội bộ | Smoke test, migration, quyền truy cập, log/alert, rollback diễn tập |
| Ring 1 | Tenant tự nguyện preview | 20 tenant | Phản hồi workflow, contract, lỗi tích hợp và support |
| Ring 2 | Tenant đại diện theo region/plan/size | 100 tenant | Kiểm tra dữ liệu đa dạng, p95, queue, capacity và nghiệp vụ |
| Ring 3 | Nhóm mở rộng | 400 tenant | Xác nhận tải lớn, support và metric ổn định qua chu kỳ sử dụng |
| Ring 4 | Tất cả tenant còn lại | 1.000 tenant | Hoàn tất rollout, theo dõi toàn hệ thống và đóng rollback window |

Các con số chỉ là ví dụ. Không thể mặc định 5, 20, 100, 400 tenant tạo ra các tỷ lệ traffic tương ứng. Cần đo request volume và mức độ hoạt động thực tế của từng nhóm.

### 9.1. Guardrail minh họa

| Chỉ số | Ngưỡng tiếp tục | Điều kiện dừng/rollback |
| --- | --- | --- |
| HTTP 5xx | Không tăng quá ngưỡng so với baseline và còn trong SLO | Vượt hard threshold hoặc tăng kéo dài |
| p95 latency | Trong SLO và capacity còn dư | Vượt SLO hoặc gây ảnh hưởng dependency |
| Invoice completion | Không giảm quá mức đã thống nhất | Giao dịch lỗi/duplicate vượt hard guardrail |
| Data integrity | Không có sai lệch invariant | Bất kỳ sai lệch nghiêm trọng nào cần dừng ngay |
| Queue lag | Ổn định trong ngưỡng | Tăng kéo dài hoặc phát sinh dead-letter |
| Support | Ticket trong mức đội hỗ trợ xử lý được | Sự cố diện rộng hoặc không có phương án hỗ trợ |

Mỗi ngưỡng cần có cửa sổ đo, số mẫu tối thiểu, owner và hành động. Không chỉ ghi “ổn định” mà không định nghĩa cách xác nhận.

## 10. Rollback theo vòng

Rollback có thể chỉ ảnh hưởng vòng đang triển khai hoặc cần dừng toàn bộ các vòng đã nhận phiên bản mới. Phạm vi phụ thuộc lỗi:

- Lỗi chỉ xảy ra trên một loại thiết bị: có thể dừng ring thiết bị đó và giữ các ring khác nếu không có dependency chung.
- Lỗi schema dùng chung: có thể ảnh hưởng tất cả ring dù chỉ một nhóm đang chạy code mới.
- Lỗi security nghiêm trọng: thường cần dừng hoặc tắt chức năng ở mọi ring có khả năng bị ảnh hưởng.
- Lỗi capacity: có thể giảm tốc độ promotion, giảm traffic hoặc scale hạ tầng trước khi tiếp tục.

### 10.1. Quy trình rollback

1. Dừng promotion để không có ring mới nhận release.
2. Xác định phạm vi ảnh hưởng theo version, ring, region, tenant và thiết bị.
3. Chọn rollback, disable feature flag, route về Stable hay forward-fix.
4. Xác nhận dữ liệu và migration tương thích với phiên bản trước.
5. Rút traffic hoặc dừng cập nhật ở ring bị ảnh hưởng.
6. Khôi phục artifact/config phù hợp và kiểm tra health.
7. Xác minh giao dịch nghiệp vụ, queue, session và dữ liệu.
8. Thông báo support/khách hàng theo phạm vi đã xác định.
9. Ghi lại thời gian phát hiện, dừng promotion và phục hồi.

### 10.2. Không mặc định có thể downgrade

Với desktop/mobile/firmware, downgrade có thể không được hỗ trợ hoặc có thể làm mất dữ liệu local. Với backend, migration database có thể khiến phiên bản cũ không đọc được schema mới. Với client, server API có thể đã bỏ contract cũ.

Trước khi mở ring, cần xác định:

- Có thể rollback artifact không?
- Có thể khôi phục config/flag không?
- Có thể đọc/ghi dữ liệu hiện tại bằng phiên bản cũ không?
- Nếu không thể downgrade, hotfix/forward-fix nào sẵn sàng?
- RTO/RPO có đáp ứng yêu cầu nghiệp vụ không?

## 11. Quản lý trạng thái và promotion

Mỗi ring nên có trạng thái rõ ràng:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Planned | Đã xác định đối tượng và kế hoạch, chưa triển khai |
| Ready | Đã qua preflight, có thể bắt đầu |
| Deploying | Đang phân phối artifact/config |
| Observing | Đã triển khai, đang thu thập bằng chứng |
| Paused | Dừng promotion để xác minh hoặc chờ đủ mẫu |
| Approved | Đạt gate, được phép mở rộng |
| Rejected/Aborted | Không đạt điều kiện, dừng vòng |
| Rolled back | Đã quay lại phiên bản/trạng thái ổn định |
| Completed | Đã hoàn tất vòng và ghi nhận kết quả |

Không chuyển Planned thẳng sang Approved chỉ vì không có alert. Trạng thái Approved phải có bằng chứng metric, số mẫu, người quyết định và thời điểm.

### 11.1. Promotion có kiểm soát

Một promotion record nên lưu:

- Release ID, artifact digest và config revision.
- Ring nguồn và ring đích.
- Đối tượng đủ điều kiện, được gán và thực tế đã cập nhật.
- Cửa sổ quan sát và số mẫu.
- Kết quả guardrail và business metric.
- Blocker/exception được chấp nhận.
- Người hoặc automation phê duyệt.
- Thời điểm promotion và cách rollback.

Record này giúp đội vận hành trả lời “vì sao đã mở rộng sang ring tiếp theo?” bằng bằng chứng, không dựa vào trí nhớ hoặc một thông báo chat.

## 12. Những lỗi thường gặp khi tổ chức ring

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Ring 0 chỉ có kỹ sư | Bỏ sót hành vi người dùng phổ thông | Bổ sung nhóm tự nguyện và nhóm đại diện |
| Chọn volunteer làm đại diện toàn bộ | Selection bias | Tạo ring đại diện theo strata |
| Chia theo % user nhưng bỏ qua traffic | Một tenant lớn tạo phần lớn tải | Theo dõi cả user/tenant share và request/resource share |
| Mở ring theo lịch cố định | Lỗi chưa được phát hiện đã lan rộng | Promotion dựa trên release gate |
| Quan sát quá ngắn | Bỏ sót batch, cuối tuần hoặc chu kỳ billing | Chọn cửa sổ theo workflow |
| Chỉ xem metric tổng | Lỗi ring nhỏ bị che khuất | Dashboard và alert theo ring/version |
| Không giữ capacity Stable | Rollback làm Stable quá tải | Dự trù capacity và diễn tập nhận lại traffic |
| Không kiểm tra schema chung | Ring cũ bị ảnh hưởng bởi migration ring mới | Expand-contract và compatibility test |
| Không có owner ring | Không ai quyết định pause/abort | Gán người chịu trách nhiệm và escalation |
| Coi 100% assigned là 100% installed | Báo cáo sai trạng thái rollout | Theo dõi eligible/assigned/delivered/installed/healthy/active |

## 13. Bài thực hành: xây dựng kế hoạch phát hành theo vòng

### Bối cảnh

Một công ty chuẩn bị phát hành agent giám sát mới cho 10.000 máy chủ ở nhiều region. Agent mới thay đổi cách thu thập metric và có thêm cơ chế gửi dữ liệu theo batch. Một số máy chủ có workload quan trọng, tài nguyên hạn chế và kết nối mạng không ổn định.

Thông tin:

- 100 máy chủ lab/nội bộ.
- 300 máy chủ thuộc nhóm vận hành tự nguyện.
- 1.000 máy chủ đại diện theo OS, region và loại workload.
- 3.000 máy chủ mở rộng.
- 10.000 máy chủ toàn fleet.

### Nhiệm vụ

1. Xây dựng năm ring và tiêu chí chọn đối tượng mỗi vòng.
2. Giải thích vì sao Ring 0 và Ring 1 chưa đủ đại diện.
3. Xác định metric health, resource, data delivery và support.
4. Đặt điều kiện Continue/Pause/Rollback cho từng vòng.
5. Xác định cách dừng rollout khi agent làm CPU hoặc network tăng.
6. Đề xuất cơ chế rollback hoặc forward-fix nếu agent không hỗ trợ downgrade.
7. Thiết kế báo cáo phân biệt assigned, installed, healthy và active.

### Gợi ý lời giải

Ring 0 dùng 100 máy lab/nội bộ để kiểm tra cài đặt, nâng cấp, chữ ký artifact, kết nối và telemetry. Ring 1 dùng 300 máy tự nguyện để thu phản hồi vận hành nhưng cần lưu ý nhóm này có thể không đại diện. Ring 2 chọn 1.000 máy theo strata OS, region, workload, capacity và network; không chọn ngẫu nhiên hoàn toàn nếu có máy chủ trọng yếu cần kiểm soát riêng. Ring 3 mở 3.000 máy khi metric và support đạt; Ring 4 chỉ mở toàn fleet sau khi kiểm tra tải backend nhận telemetry và khả năng phục hồi.

Theo dõi CPU/memory overhead, network egress, batch delivery success, queue lag, agent crash/restart, missing telemetry và thời gian rollback. Nếu CPU/network vượt hard threshold, pause promotion và dừng wave; nếu agent gây mất kết nối quản trị hoặc làm gián đoạn workload trọng yếu, abort theo incident plan. Nếu downgrade không an toàn, cần server-side kill switch, config rollback hoặc forward-fix agent đã ký; không tự ép downgrade khi có nguy cơ mất trạng thái local.

## 14. Checklist trước khi mở rộng một ring

### Đối tượng và phạm vi

- [ ] Ring có mục tiêu và owner rõ ràng.
- [ ] Đối tượng được chọn theo tiêu chí có thể giải thích.
- [ ] Có phân khúc đại diện cho region, thiết bị, tenant và workload quan trọng.
- [ ] Đã tính user share, traffic share và blast radius.
- [ ] Có danh sách đối tượng eligible/assigned và trạng thái thực tế.

### Kỹ thuật và vận hành

- [ ] Artifact digest, config revision và release ID được ghi nhận.
- [ ] Health check, telemetry và alert hoạt động theo ring.
- [ ] Capacity của ring hiện tại và ring tiếp theo đủ.
- [ ] API/schema/session/event tương thích trong giai đoạn rollout.
- [ ] Support, runbook và người trực đã sẵn sàng.
- [ ] Rollback/forward-fix được xác minh và có RTO/RPO.

### Promotion gate

- [ ] Đủ thời gian và số mẫu quan sát.
- [ ] Error rate, latency, resource và business metric đạt.
- [ ] Không có lỗi dữ liệu/bảo mật nghiêm trọng.
- [ ] Lỗi và phản hồi người dùng đã được phân loại.
- [ ] Có người hoặc automation phê duyệt bước tiếp theo.
- [ ] Quyết định và bằng chứng được lưu trong promotion record.

## Ghi nhớ

Ring deployment tổ chức phát hành từ **nội bộ → nhóm tự nguyện → nhóm đại diện → phạm vi rộng → toàn bộ người dùng**. Mỗi vòng giúp kiểm chứng một lớp rủi ro khác nhau: khả năng cài đặt, trải nghiệm thực, tính đại diện, tải quy mô lớn và mức sẵn sàng toàn hệ thống.

Không mở rộng chỉ vì vòng trước đã hết thời gian. Hãy yêu cầu metric đủ mẫu, guardrail đạt, dữ liệu tương thích, support sẵn sàng và rollback khả thi. Phân biệt số user được gán với traffic thực tế và số thiết bị đã cập nhật; giữ trạng thái từng ring để biết chính xác phiên bản đang ở đâu và vì sao được phép đi tiếp.
