# Đặt điều kiện chuyển vòng và khoảng quan sát giữa các vòng

> **Chương:** Triển khai theo vòng  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** thiết kế ring theo nhóm đối tượng hoặc phạm vi hạ tầng; xác định promotion gate, số mẫu, khoảng quan sát, cách chuyển sang vòng tiếp theo, giữ nguyên hoặc rollback; áp dụng trên Kubernetes và cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ring deployment và phân biệt ring với Canary theo tỷ lệ request thuần túy.
2. Thiết kế thứ tự ring từ nội bộ, pilot, nhóm khách hàng đại diện đến phạm vi rộng.
3. Đặt điều kiện chuyển vòng dựa trên sức khỏe kỹ thuật, SLO, nghiệp vụ, dữ liệu và năng lực rollback.
4. Chọn khoảng quan sát đủ số mẫu và bao phủ chu kỳ sử dụng đại diện.
5. Xử lý ba kết quả PASS, FAIL và INCONCLUSIVE một cách nhất quán.
6. Tổ chức promotion, pause và rollback theo từng ring trên Kubernetes hoặc cloud.
7. Lưu bằng chứng và quyết định để có thể kiểm toán, tái hiện và cải thiện quy trình phát hành.

## 2. Ring deployment là gì?

**Ring deployment** là cách phát hành phiên bản mới theo các nhóm đối tượng hoặc phạm vi được xác định trước, gọi là các vòng (ring). Phiên bản được đưa tới một vòng nhỏ trước, được quan sát và đánh giá, rồi mới mở rộng tới vòng tiếp theo.

Một kế hoạch ví dụ:

- **Ring 0 – Internal:** nhân viên kỹ thuật, QA và người dùng nội bộ được xác thực.
- **Ring 1 – Pilot:** một số tenant hoặc khách hàng đồng ý tham gia thử nghiệm.
- **Ring 2 – Early adopters:** nhóm khách hàng có mức độ đa dạng cao nhưng phạm vi còn giới hạn.
- **Ring 3 – Broad rollout:** phần lớn đối tượng đủ điều kiện.
- **Ring 4 – General availability:** toàn bộ đối tượng trong phạm vi phát hành.

Ring có thể được xác định bằng tenant, account, user, region, cluster, nhóm thiết bị hoặc môi trường. Điểm cốt lõi là mỗi vòng có ranh giới rõ ràng, điều kiện vào vòng, cách quan sát và tiêu chí chuyển tiếp.

```text
Build và kiểm thử release
          |
          v
Ring 0: Internal
          |
      Health + gates
          |
       PASS?
       /   \
     Có    Chưa đạt
     |       |
     v       v
Ring 1     Giữ / sửa / rollback
          |
      Health + gates
          |
       PASS?
          |
          v
Ring 2 -> Ring 3 -> Ring 4
          |
          v
Theo dõi sau phát hành
```

Sơ đồ này mô tả promotion tuần tự. Một số tổ chức cho phép các ring độc lập chạy song song, nhưng phải xác định rõ phụ thuộc, dữ liệu dùng chung và cách ngăn một ring chưa được phê duyệt nhận phiên bản mới.

Ring deployment giúp giới hạn phạm vi ảnh hưởng và chọn nhóm kiểm chứng có chủ đích. Nó không tự bảo đảm an toàn: nếu mọi ring dùng chung database, queue hoặc payment service, lỗi ở một ring vẫn có thể ảnh hưởng toàn hệ thống.

## 3. Phân biệt ring, canary, cohort và môi trường

Các khái niệm này có liên quan nhưng không hoàn toàn giống nhau.

| Khái niệm | Cách xác định | Mục đích chính |
|---|---|---|
| Ring | Một giai đoạn/nhóm đối tượng theo kế hoạch phát hành | Mở rộng phạm vi theo các cổng kiểm soát |
| Canary | Một phần traffic hoặc instance nhận phiên bản mới | Đo tác động của phiên bản mới dưới tải thật |
| Cohort | Nhóm đối tượng có thuộc tính hoặc assignment chung | Phân tích hành vi và so sánh các nhóm |
| Environment | Môi trường dev, staging, production | Kiểm tra và vận hành theo mức độ gần production |
| Region/cluster ring | Nhóm khu vực hoặc cụm hạ tầng | Giới hạn phạm vi hạ tầng và kiểm tra theo địa lý |

Một ring có thể sử dụng Canary bên trong nó. Ví dụ, Ring 1 gồm 20 tenant pilot; trong từng tenant, 5% request được route tới phiên bản mới. Sau khi đạt gate, Ring 1 có thể mở lên 100% tenant pilot trước khi đưa release tới Ring 2.

Không nên đồng nhất “Ring 1” với “5% traffic”. Một ring theo tenant có thể chỉ chiếm 2% số tenant nhưng tạo ra 40% traffic; một ring theo region có thể chứa tỷ lệ lớn dữ liệu hoặc giao dịch. Phải đo cả tỷ trọng đối tượng lẫn tải thực tế.

## 4. Thiết kế cấu trúc các ring

### 4.1. Bắt đầu bằng phạm vi và rủi ro của thay đổi

Trước khi tạo ring, phân loại thay đổi:

- Thay đổi giao diện hoặc nội dung ít side effect.
- Thay đổi API hoặc contract giữa service.
- Thay đổi logic tính giá, khuyến mãi, thanh toán hoặc quyền truy cập.
- Thay đổi database schema, event/message hoặc background worker.
- Thay đổi runtime, network, ingress, storage hoặc hạ tầng dùng chung.

Thay đổi càng có tác động rộng, ring đầu càng cần nhỏ và có tính cô lập. Nhưng ring quá nhỏ có thể không tạo đủ traffic hoặc dữ liệu để đánh giá. Cần cân bằng khả năng giới hạn rủi ro với khả năng quan sát.

### 4.2. Chọn tiêu chí phân nhóm

| Đơn vị ring | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Nhân viên nội bộ | Kiểm tra sớm, hỗ trợ phản hồi nhanh | Không đại diện cho tải và hành vi khách hàng |
| Tenant/account | SaaS nhiều tổ chức, workflow dùng chung | Quy mô và traffic giữa tenant có thể rất khác |
| User cohort | Tính năng cá nhân hoặc thử nghiệm UX | Một user có thể thuộc nhiều tenant |
| Region | Hạ tầng và traffic theo địa lý | Khác biệt latency, data residency và dependency |
| Cluster/cell | Cô lập blast radius ở hạ tầng | Cần đồng bộ schema/config và tránh lệch cấu hình |
| Device/client version | Mobile/web rollout | Client cũ có thể giữ phiên bản lâu |
| Internal service consumer | Phát hành API/provider theo consumer | Consumer chưa được đưa vào ring có thể vẫn gọi contract cũ |

Chọn một khóa phân nhóm ổn định và có thể truy vết. Với tenant, dùng tenant ID chuẩn từ hệ thống identity/authorization; không tin header tùy ý do client gửi. Với region, lấy thông tin từ routing và cấu hình hạ tầng đã xác thực.

### 4.3. Ring phải có thứ tự và tiêu chí vào rõ ràng

Một ring definition nên ghi:

- Tên và mục tiêu của ring.
- Danh sách/selector đối tượng đủ điều kiện.
- Phiên bản và cấu hình dự kiến.
- Tỷ lệ traffic hoặc instance trong ring.
- Owner chịu trách nhiệm.
- Điều kiện bắt đầu.
- Metric và thời gian quan sát.
- Điều kiện PASS/FAIL/INCONCLUSIVE.
- Phương án dừng, rollback và hỗ trợ khách hàng.
- Điều kiện chuyển sang ring tiếp theo.

Tránh dùng danh sách đối tượng thay đổi liên tục mà không có snapshot hoặc lịch sử. Nếu một tenant được thêm vào Ring 1 trong lúc rollout, cần biết nó nhận release ở thời điểm nào và theo quyết định nào.

## 5. Thiết kế promotion gate

**Promotion gate** là tập điều kiện cần đạt trước khi cho phép release đi từ ring hiện tại sang ring kế tiếp. Gate phải đo được, gắn với rủi ro của thay đổi và có hành động cụ thể khi không đạt.

### 5.1. Gate về sức khỏe workload

Các điều kiện cơ bản:

- Pod/instance mới đạt Ready và Available.
- Không có CrashLoopBackOff, OOMKilled hoặc restart bất thường.
- Startup, readiness và liveness probe hoạt động như thiết kế.
- Service, Gateway, Ingress hoặc load balancer route đúng tới ring.
- Không có lỗi cấu hình, secret, permission hoặc kết nối dependency nghiêm trọng.
- Replica, endpoint và capacity đáp ứng mức tải dự kiến.

Pod ở trạng thái Running chưa đủ. Cần xác nhận Ready, endpoint thực sự được route và request qua đường đi của người dùng hoạt động đúng.

### 5.2. Gate về SLO và metric kỹ thuật

| Nhóm | Metric | Câu hỏi |
|---|---|---|
| Reliability | HTTP 5xx, timeout, retry, failed request | Phiên bản mới có làm tăng lỗi không? |
| Latency | p50, p95, p99 theo endpoint | Có vi phạm SLO hoặc regression không? |
| Capacity | CPU, memory, throttling, connection pool | Có đủ headroom cho ring tiếp theo không? |
| Database | Query latency, lock, connection, replication lag | Có tạo tải hoặc lỗi dữ liệu không? |
| Queue | Backlog, consumer lag, retry, DLQ | Worker có xử lý kịp và đúng không? |
| Dependency | Downstream error, timeout, circuit breaker | Có lan lỗi sang service khác không? |
| Runtime | Restart, GC, thread/connection saturation | Có dấu hiệu suy giảm theo thời gian không? |

Nên so sánh ring mới với baseline Stable trong cùng cửa sổ và theo cùng loại request. Chỉ nhìn metric toàn hệ thống có thể che khuất lỗi của một ring nhỏ.

### 5.3. Gate về nghiệp vụ và dữ liệu

Metric kỹ thuật tốt không bảo đảm nghiệp vụ đúng. Cần xác định invariant theo dịch vụ:

- Tỷ lệ đơn hàng tạo thành công không giảm ngoài ngưỡng.
- Không tính sai giá, thuế, chiết khấu hoặc số tiền thanh toán.
- Không tạo giao dịch trùng, mất đơn hoặc cập nhật sai tồn kho.
- Không có vi phạm authorization hoặc rò rỉ dữ liệu giữa tenant.
- Event được phát đúng schema và consumer xử lý đúng.
- Retry không làm lặp side effect.
- Dữ liệu đối soát giữa các hệ thống nằm trong sai số cho phép.

Với lỗi nghiêm trọng như sai số tiền hoặc lộ dữ liệu, một trường hợp đã xác nhận có thể là hard stop, dù tỷ lệ trung bình thấp.

### 5.4. Gate về tính tương thích

Trước khi chuyển ring, xác nhận:

- Phiên bản cũ và mới cùng hoạt động được trong cửa sổ mixed-version.
- Database migration theo hướng tương thích và không xóa cấu trúc cũ quá sớm.
- API client/service consumer ở ring chưa cập nhật vẫn được hỗ trợ.
- Event/message mới không làm worker cũ lỗi.
- Cache key, session và serialized data tương thích.
- Rollback về phiên bản trước vẫn đọc được dữ liệu đã ghi.

Ring chỉ kiểm soát đối tượng nhận release. Nó không tách riêng dữ liệu nếu các ring dùng chung database. Nếu thay đổi dữ liệu không tương thích, cần migration theo giai đoạn hoặc cô lập dữ liệu theo tenant/cell.

### 5.5. Gate về khả năng rollback

Trước khi promotion, kiểm tra:

- Ring hiện tại có thể route về phiên bản ổn định không?
- Stable còn đủ capacity nhận lại traffic của ring?
- Image digest, manifest và config version cũ còn tồn tại?
- Database/schema và event vẫn tương thích?
- Có thể tắt feature flag hoặc route theo ring?
- Người trực và owner có sẵn sàng xử lý trong cửa sổ phát hành không?

Không tăng phạm vi nếu chưa có đường phục hồi đã kiểm chứng.

## 6. Chọn khoảng quan sát giữa các vòng

Khoảng quan sát là thời gian thu thập dữ liệu sau khi release được áp dụng trong ring hiện tại và trước khi quyết định promotion. Không nên chọn chỉ dựa trên một số phút cố định.

Cần đồng thời xem xét:

1. **Thời gian:** đủ dài để lỗi startup, timeout, retry hoặc suy giảm chậm xuất hiện.
2. **Số mẫu:** đủ request/giao dịch để so sánh có ý nghĩa.
3. **Tính đại diện:** bao phủ loại traffic, tenant, region hoặc workflow quan trọng.
4. **Chu kỳ nghiệp vụ:** bao phủ tác vụ bất đồng bộ, batch, settlement hoặc job định kỳ nếu thay đổi có liên quan.
5. **Độ trễ dữ liệu:** metric, log và đối soát có thể đến trễ sau khi request kết thúc.

### 6.1. Ước tính số request trong cửa sổ

Nếu tổng traffic là QPS, ring nhận tỷ lệ traffic `w`, cửa sổ quan sát có `t` giây:

```text
N_ring = QPS_total × w × t
```

Ví dụ tổng traffic 800 request/giây, ring nhận 2% traffic và quan sát 10 phút:

```text
N_ring = 800 × 0,02 × 600
       = 9.600 request
```

Đây là số request kỳ vọng, không phải số mẫu độc lập. Request có thể tương quan theo user, session, tenant hoặc retry. Nếu ring được chọn theo tenant, cần đếm số tenant và giao dịch thực tế trong ring, không suy ra chỉ từ tỷ lệ request.

### 6.2. Không có lỗi quan sát được không có nghĩa rủi ro bằng 0

Với `n` request độc lập và không quan sát lỗi, quy tắc gần đúng “rule of three” cho cận trên 95% của tỷ lệ lỗi là khoảng `3/n`. Không có lỗi trong 300 request vẫn tương ứng cận trên gần 1%; để cận trên gần 0,1% cần khoảng 3.000 request không lỗi theo giả định đơn giản.

Phép tính này chỉ là trực giác thống kê. Traffic thật thường không độc lập; lỗi có thể tập trung vào một tenant, region, loại thiết bị hoặc khoảng thời gian. Vì vậy phải phân tầng dữ liệu và kết hợp kiểm thử nghiệp vụ.

### 6.3. Khoảng quan sát theo loại tín hiệu

| Tín hiệu | Cửa sổ tham khảo | Lưu ý |
|---|---|---|
| Startup/readiness/restart | Ngay sau deploy và vài phút đầu | Phát hiện lỗi khởi động |
| HTTP 5xx/timeout | Đến khi đủ mẫu và có tải đại diện | Traffic thấp cần chờ lâu hơn |
| p95/p99 latency | Đủ request theo endpoint/transaction | Percentile thiếu ổn định khi mẫu ít |
| DB/queue/dependency | Theo thời gian xử lý và retry | Có thể xuất hiện trễ |
| Thanh toán/đơn hàng | Theo số giao dịch hoàn tất | Không chỉ đếm HTTP request |
| Batch/cron/settlement | Bao phủ ít nhất một chu kỳ phù hợp | Cửa sổ vài phút có thể không đủ |
| Memory leak/saturation | Vài chục phút hoặc lâu hơn tùy workload | Cần theo dõi xu hướng |
| Mobile/client cũ | Theo chu kỳ cập nhật và hoạt động client | Người dùng có thể giữ app cũ nhiều ngày |

Các mốc chỉ là định hướng. Nếu thay đổi liên quan tới job chạy hàng ngày, phải có bằng chứng từ một chu kỳ thực hoặc một lần replay/test đại diện trước khi promotion.

### 6.4. Chọn thời gian và số mẫu cùng lúc

Một ring không được promotion chỉ vì đã hết thời gian nếu số mẫu còn quá ít. Ngược lại, đủ số request sau 30 giây không chứng minh một workflow dài 20 phút đã hoàn tất đúng.

Có thể định nghĩa cửa sổ như sau:

- Thời gian tối thiểu: ví dụ 10 phút.
- Số request tối thiểu: ví dụ 5.000 request đủ điều kiện.
- Số giao dịch nghiệp vụ tối thiểu: ví dụ 100 đơn hoàn tất nếu metric cần đánh giá đơn.
- Phạm vi tải: ít nhất một khoảng traffic đại diện.
- Độ trễ metric: chờ dữ liệu hoàn tất thêm một khoảng đã đo.

Ví dụ chỉ được đánh giá khi cả thời gian và số mẫu đều đạt. Các con số phải lấy từ SLO, baseline và tần suất giao dịch của dịch vụ, không dùng nguyên ví dụ cho production.

## 7. Ba kết quả của promotion gate

Mỗi lần đánh giá ring phải trả về một trong ba trạng thái:

### PASS

Tất cả hard gate đạt, số mẫu đủ, metric hợp lệ và không có regression vượt ngưỡng. Người có thẩm quyền có thể cho phép chuyển sang ring tiếp theo.

### FAIL

Có bằng chứng vi phạm ngưỡng hoặc lỗi nghiêm trọng đã xác nhận. Dừng promotion, khoanh vùng tác động và thực hiện rollback/incident response theo runbook.

### INCONCLUSIVE

Chưa đủ dữ liệu, metric provider lỗi, telemetry bị trễ, traffic không đại diện hoặc các nhóm không thể so sánh tin cậy. Giữ ring hiện tại, kéo dài quan sát hoặc bổ sung test.

**INCONCLUSIVE không phải PASS.** Không promotion chỉ vì chưa thấy lỗi. Cũng không xem lỗi của hệ thống quan sát là lỗi ứng dụng; cần sửa telemetry rồi đánh giá lại.

## 8. Thiết kế lịch promotion theo ring

Một lịch minh họa:

| Ring | Phạm vi | Mục tiêu | Điều kiện rời ring |
|---|---|---|---|
| Ring 0 | Nội bộ/QA | Xác minh luồng cơ bản, cấu hình và smoke test | Health và functional test PASS |
| Ring 1 | 2–5 tenant pilot | Kiểm tra workflow và tích hợp thực tế | Đủ giao dịch, business invariant PASS |
| Ring 2 | 5–10% tenant hoặc một region nhỏ | Kiểm tra tính đa dạng và tải lớn hơn | SLO, capacity và compatibility PASS |
| Ring 3 | 25–50% đối tượng đủ điều kiện | Xác nhận ở quy mô đáng kể | Không regression, rollback vẫn khả thi |
| Ring 4 | 100% đối tượng đủ điều kiện | Hoàn tất phát hành | Final validation và theo dõi sau release |

Không phải mọi release đều cần năm ring. Một thay đổi nhỏ có thể dùng internal → pilot → general availability. Một thay đổi nền tảng có thể cần ring theo cluster/region và nhiều cửa sổ quan sát hơn.

### 8.1. Ring cần tăng dần về độ đa dạng

Ring đầu không nên chỉ gồm những người dùng “dễ” nhất. Hãy chọn nhóm có khả năng kiểm tra các trường hợp quan trọng:

- Tenant nhỏ và tenant lớn.
- Nhiều plan/entitlement.
- Region hoặc network khác nhau.
- Client version mới và cũ.
- Tích hợp bên ngoài khác nhau.
- Workflow đọc, ghi, retry và bất đồng bộ.

Có thể bắt đầu với phạm vi nhỏ nhưng vẫn bảo đảm có đại diện cho các rủi ro cần kiểm tra.

### 8.2. Không mở ring tiếp theo khi ring trước chưa kết thúc đánh giá

Nếu một ring đang INCONCLUSIVE, không tự động đưa ring kế tiếp vào rollout. Nếu có lý do cần chạy song song, phải tách blast radius và ghi rõ quyết định; ví dụ ring theo region độc lập, database và dependency không dùng chung. Nếu dùng chung tài nguyên, lỗi từ một ring có thể làm nhiễu kết quả của ring khác.

## 9. Quy trình chuyển từ ring này sang ring khác

### Bước 1 — Xác nhận đối tượng và release

- Xác định ring hiện tại và ring kế tiếp.
- Kiểm tra selector, danh sách tenant/user/region và tỷ trọng traffic.
- Xác nhận image digest, config version và feature flag.
- Đảm bảo release ID nhất quán trên dashboard, log và change record.

### Bước 2 — Kiểm tra readiness và đường traffic

- Pod/instance đạt Ready/Available.
- Service/Ingress/Gateway route đúng tới ring.
- Smoke test qua đường đi thực tế thành công.
- Không có endpoint cũ hoặc route ngoài ý muốn.
- Không có lỗi authentication, secret hoặc dependency.

### Bước 3 — Thu thập metric trong cửa sổ quan sát

- So sánh ring mới với Stable.
- Đếm request và giao dịch đủ điều kiện.
- Theo dõi error rate, latency, saturation và business metric.
- Chờ metric trễ và job bất đồng bộ hoàn tất.
- Ghi lại alert và sự kiện có thể làm nhiễu.

### Bước 4 — Đánh giá gate

- Hard gate không được vi phạm.
- Statistical gate đủ mẫu và nằm trong ngưỡng.
- Data/contract gate đạt.
- Capacity gate cho ring kế tiếp và rollback đạt.

### Bước 5 — Quyết định và ghi audit

Nếu PASS, người có thẩm quyền approve promotion. Nếu INCONCLUSIVE, giữ nguyên và xác định dữ liệu cần bổ sung. Nếu FAIL, dừng mở rộng và thực hiện runbook.

### Bước 6 — Chuyển ring và bắt đầu cửa sổ mới

Sau promotion, kiểm tra routing/assignment thực tế, sau đó reset cửa sổ quan sát cho ring mới. Không gộp dữ liệu ring trước và ring sau thành một metric duy nhất nếu tải hoặc đối tượng khác nhau.

## 10. Triển khai ring trên Kubernetes và cloud

Kubernetes Deployment không có khái niệm ring đối tượng cấp cao được tích hợp sẵn. Có thể xây dựng ring bằng namespace/cluster, labels, Service, Gateway/Ingress, service mesh, feature flag hoặc progressive delivery controller. Chọn cơ chế dựa trên đơn vị ring.

### 10.1. Ring theo tenant hoặc user bằng Gateway/feature flag

Với SaaS đa tenant, Gateway hoặc application layer có thể route theo tenant selector. Cần bảo đảm:

- Tenant identity được xác thực từ server.
- Mỗi tenant giữ assignment ổn định trong vòng đời rollout.
- Ring chưa được promotion không nhận traffic mới.
- Không dùng header do client tự khai báo làm căn cứ duy nhất.
- Dashboard phân biệt metric theo ring/variant.

Feature flag có thể quyết định nhánh logic, trong khi Gateway hoặc service mesh route tới workload riêng. Nếu hai ring dùng chung database, schema phải tương thích với cả phiên bản cũ và mới.

### 10.2. Ring theo cluster hoặc namespace

Với thay đổi hạ tầng hoặc workload, có thể triển khai theo cluster/cell:

1. Deploy vào cluster canary hoặc namespace thử nghiệm.
2. Chuyển một nhóm tenant/region tới cluster đó.
3. Quan sát metric và dependency.
4. Promotion sang cluster kế tiếp.
5. Tiếp tục cho tới toàn bộ fleet.

Cần kiểm tra khác biệt cấu hình, secret, IAM, network policy, storage class, DNS và phiên bản Kubernetes giữa các cluster. Một ring thành công ở cluster nhỏ không tự chứng minh cluster khác có cùng điều kiện.

### 10.3. Ví dụ dùng Argo Rollouts để kiểm soát traffic trong một ring

Argo Rollouts hỗ trợ Canary steps, AnalysisTemplate và pause. Có thể dùng nó bên trong mỗi ring, còn bộ điều phối cấp cao quản lý thứ tự tenant/region ring.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout-api
  namespace: ring-1
spec:
  replicas: 6
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
  strategy:
    canary:
      stableService: checkout-stable
      canaryService: checkout-canary
      steps:
        - setWeight: 5
        - pause:
            duration: 10m
        - setWeight: 20
        - pause:
            duration: 15m
        - setWeight: 50
        - pause: {}
```

Ví dụ minh họa các tỷ lệ và pause; chưa phải manifest hoàn chỉnh cho mọi cluster. Cần cấu hình Service, traffic routing provider, AnalysisTemplate, health checks và ngưỡng thật. Pause có duration chỉ chờ thời gian; muốn gate theo metric phải khai báo analysis. Pause không duration chờ quyết định thủ công.

Theo dõi:

```bash
kubectl argo rollouts get rollout checkout-api -n ring-1 --watch
kubectl get analysisruns -n ring-1
kubectl describe rollout checkout-api -n ring-1
```

Sau khi các bước trong ring đạt và owner phê duyệt, bộ điều phối mới đưa release tới ring kế tiếp. Không coi một Rollout trong namespace Ring 1 là bằng chứng các tenant thuộc Ring 2 đã sẵn sàng.

### 10.4. Ví dụ phân phối theo region trên cloud

Một hệ thống cloud có thể dùng load balancer, DNS, API gateway hoặc global traffic manager để đưa một region vào ring đầu:

- Ring 0: internal/staging.
- Ring 1: một region có traffic và dependency đại diện.
- Ring 2: hai region bổ sung.
- Ring 3: phần còn lại.

Cần cân nhắc DNS TTL, connection draining, session affinity, data residency, replication lag và khả năng rollback route. Chuyển DNS không nhất thiết có hiệu lực tức thời vì resolver và client có thể cache. Với dữ liệu ghi đa vùng, phải xác minh replication và consistency trước khi route traffic.

## 11. Quan sát và so sánh theo ring

Một dashboard hữu ích cần cho biết không chỉ “release xanh” mà cả ring nào đã nhận phiên bản, bao nhiêu đối tượng đã exposed và metric thay đổi ra sao.

### 11.1. Metric nên phân tầng

- release_id: xác định bản phát hành.
- ring: ring đang xử lý.
- version hoặc track: stable/canary.
- region/cluster: phạm vi hạ tầng.
- request_type hoặc endpoint: loại luồng.
- tenant_tier hoặc cohort label đã được kiểm soát.

Tránh dùng user ID hoặc tenant ID có cardinality rất cao làm label metric. Có thể dùng identifier chi tiết trong event analytics có kiểm soát quyền truy cập, còn metric tổng hợp theo ring/variant.

### 11.2. Theo dõi cả đối tượng được gán và đối tượng thực sự sử dụng

Phân biệt:

- **Eligible:** đối tượng đủ điều kiện vào ring.
- **Assigned:** đối tượng được gán vào ring.
- **Exposed:** đối tượng thực sự nhận hoặc thực thi phiên bản mới.
- **Adopted:** đối tượng đã sử dụng hành vi/tính năng mới theo định nghĩa sản phẩm.

Nếu 100 tenant được gán vào ring nhưng chỉ 20 tenant phát sinh request trong cửa sổ, không thể dùng 100 như mẫu giao dịch. Báo cáo phải cho biết denominator nào được dùng.

### 11.3. So sánh đúng baseline

So sánh ring với Stable trong cùng thời gian, cùng loại request và nhóm đối tượng tương đương. Khi traffic mix khác nhau, phân tầng theo endpoint, plan, region hoặc tenant size. Nếu Stable và ring chịu các sự cố downstream khác nhau, ghi rõ nhiễu và cân nhắc kéo dài cửa sổ.

## 12. Rollback theo ring và phạm vi ảnh hưởng

Ring deployment cho phép giới hạn rollback vào nhóm đã nhận release, nhưng chỉ khi kiến trúc và dữ liệu hỗ trợ.

### 12.1. Các cấp rollback

1. **Ring-scoped rollback:** đưa đối tượng trong một ring về phiên bản/flag ổn định, giữ các ring khác theo trạng thái đã xác minh.
2. **Global traffic rollback:** đưa tất cả traffic khỏi phiên bản mới.
3. **Application rollback:** khôi phục image/config/revision.
4. **Feature rollback:** tắt flag cho ring hoặc toàn bộ đối tượng.
5. **Data recovery:** sửa, đối soát hoặc compensation dữ liệu và side effect.

### 12.2. Điều kiện trước khi rollback ring

- Stable có đủ capacity nhận lại traffic của ring.
- Router/flag provider có thể xác định chính xác đối tượng thuộc ring.
- Image và config cũ còn tồn tại.
- Database/API/event tương thích với phiên bản cũ.
- Request/job đang chạy được xử lý theo chính sách.
- Không có dữ liệu dùng chung bị thay đổi theo cách ring cũ không đọc được.

Nếu ring theo region nhưng database toàn cục dùng chung, rollback route của region không hoàn tác các write đã thực hiện. Nếu một tenant bị lỗi, có thể tắt flag theo tenant nhưng phải kiểm tra job/worker dùng cùng dữ liệu.

### 12.3. Không giữ ring khác chạy nếu lỗi có phạm vi toàn cục

Nếu lỗi nằm trong thư viện dùng chung, database migration, payment integration hoặc security boundary, các ring khác có thể bị ảnh hưởng dù chưa nhận phiên bản mới. Khi đó phải dừng promotion toàn bộ và đánh giá global rollback hoặc forward-fix.

Không tiếp tục mở ring khác chỉ vì metric của ring hiện tại chưa xấu nếu đã có bằng chứng lỗi ở một dependency dùng chung.

### 12.4. Kiểm tra sau rollback

- Đối tượng trong ring đã route về Stable chưa?
- Không còn request mới vào phiên bản lỗi?
- Pod/instance Stable đạt Ready và endpoint hợp lệ?
- Error rate, latency và business metric đã trở về baseline?
- Queue, retry và job bất đồng bộ có được xử lý đúng?
- Dữ liệu/giao dịch đã tạo trong ring được đối soát?
- Các ring khác có bị ảnh hưởng bởi shared dependency không?

Tắt flag hoặc chuyển traffic không xóa side effect đã phát sinh. Thanh toán, email, event và dữ liệu cần runbook riêng.

## 13. Ví dụ thực tế: phát hành checkout theo tenant ring

**Bối cảnh:** SaaS có 1.000 tenant. Release checkout-v2 thay đổi cách tính khuyến mãi và truy vấn database. Đội phát hành muốn rollout theo tenant để hỗ trợ rollback riêng.

Kế hoạch minh họa:

| Ring | Quy mô | Mục tiêu |
|---|---:|---|
| Ring 0 | Nhân viên và tenant test | Kiểm tra smoke, contract và log |
| Ring 1 | 5 tenant pilot | Xác minh nhiều plan, tích hợp và workflow |
| Ring 2 | 50 tenant (5%) | Kiểm tra dữ liệu và tải đại diện |
| Ring 3 | 250 tenant (25%) | Mở rộng theo tenant size/region |
| Ring 4 | 1.000 tenant đủ điều kiện | Hoàn tất release |

Không chọn ngẫu nhiên 5 tenant nhỏ nhất. Hãy chọn pilot có đại diện cho plan, region, volume, payment method và tích hợp. Với tenant có nhiều giao dịch, có thể giới hạn phần trăm request trong tenant để bảo vệ capacity.

### 13.1. Điều kiện chuyển Ring 0 → Ring 1

- Image digest và config đúng release.
- Smoke test tạo/đọc đơn trong tenant test đạt.
- Không có lỗi schema hoặc authorization.
- Không có side effect ngoài dự kiến.
- Metric và trace phân biệt được release/ring.
- Rollback về v1 đã được diễn tập.

### 13.2. Điều kiện chuyển Ring 1 → Ring 2

Ví dụ gate cần cấu hình theo SLO thực tế:

- Tối thiểu 500 đơn hoàn tất trên nhóm pilot.
- HTTP 5xx không tăng quá biên đã thống nhất so với Stable.
- p95 latency không vi phạm SLO.
- Payment success và discount correctness đạt.
- Không có đơn trùng, sai số tiền hoặc lỗi dữ liệu.
- Database query/connection còn headroom.
- v1 đọc được dữ liệu do v2 ghi trong cửa sổ rollback.
- Owner nghiệp vụ và SRE phê duyệt.

Nếu số đơn chưa đủ, kết quả là INCONCLUSIVE và cần kéo dài cửa sổ, không tự động promotion.

### 13.3. Điều kiện chuyển Ring 2 → Ring 3

Ngoài các gate trước đó, cần xác minh:

- Cohort 5% đại diện cho nhiều plan, region và tenant size.
- Không có nhóm riêng nào có error rate cao bị che bởi trung bình.
- Capacity Stable đủ nhận lại toàn bộ traffic nếu rollback.
- Các worker và consumer xử lý event từ cả hai phiên bản.
- Không có alert hoặc incident liên quan đến shared dependency.

### 13.4. Tình huống phát hiện lỗi sau khi mở Ring 3

Giả sử một nhóm tenant trong Ring 3 có chiết khấu bị tính sai:

1. Dừng promotion sang Ring 4.
2. Xác định tenant, loại đơn và thời điểm bị ảnh hưởng.
3. Tắt flag/route v2 cho nhóm liên quan nếu rollback theo tenant an toàn.
4. Kiểm tra v1 có đọc được dữ liệu v2 đã ghi không.
5. Đối soát đơn hàng và payment; không tự động refund nếu chưa xác định giao dịch.
6. Theo dõi ring còn lại để xác định lỗi có ảnh hưởng toàn cục không.
7. Chỉ tiếp tục sau khi sửa, test và có approval mới.

## 14. Bài thực hành: thiết kế promotion gate cho năm ring

**Bối cảnh:** Dịch vụ inventory-api có 500 tenant. Phiên bản mới thay đổi thuật toán giữ tồn kho và thêm một event field. Các worker cũ vẫn chạy trong lúc rollout.

### Nhiệm vụ

1. Chọn đơn vị ring: tenant, region hay cluster; giải thích theo blast radius.
2. Thiết kế Ring 0 internal, Ring 1 pilot, Ring 2 5%, Ring 3 25% và Ring 4 100%.
3. Xác định các nhóm tenant đại diện theo quy mô, region và loại tích hợp.
4. Đặt hard gate cho tồn kho âm, giữ hàng trùng và event không hợp lệ.
5. Đặt statistical gate cho error rate, p95, DB latency và queue lag.
6. Xác định số mẫu tối thiểu theo request và nghiệp vụ; tính cửa sổ quan sát.
7. Kiểm tra consumer cũ xử lý event mới và rollback về image cũ.
8. Thiết kế approval packet cho từng promotion.
9. Mô phỏng kết quả PASS, FAIL và INCONCLUSIVE ở Ring 2.
10. Dừng promotion, rollback riêng Ring 2 và đối soát dữ liệu.
11. Xác định trường hợp cần global stop do shared dependency.
12. Ghi lại thời gian phát hiện, quyết định và phục hồi.

### Mẫu bảng theo dõi ring

| Ring | Đối tượng | Assigned | Exposed | Request/transaction | Gate | Owner | Quyết định |
|---|---|---:|---:|---:|---|---|---|
| 0 | Internal/test | | | | | | |
| 1 | Pilot | | | | | | |
| 2 | Small cohort | | | | | | |
| 3 | Broad cohort | | | | | | |
| 4 | General availability | | | | | | |

### Câu hỏi tự kiểm tra

1. **Vì sao Ring 1 theo tenant không đồng nghĩa 1% traffic?**  
   *Tenant có quy mô và lưu lượng khác nhau; phải đo traffic thực tế bên cạnh số tenant.*

2. **Khi nào một ring được xem là PASS?**  
   *Khi hard gate đạt, đủ mẫu, metric hợp lệ, nghiệp vụ đúng và khả năng rollback được xác nhận.*

3. **Đã hết 10 phút nhưng số giao dịch quá ít thì có promotion không?**  
   *Không. Đây là INCONCLUSIVE; cần kéo dài cửa sổ hoặc bổ sung kiểm thử đại diện.*

4. **Ring-scoped rollback có luôn cô lập được sự cố không?**  
   *Không nếu các ring dùng chung database, queue, payment hoặc dependency bị ảnh hưởng toàn cục.*

5. **Vì sao cần kiểm tra Stable capacity trước khi mở ring mới?**  
   *Khi rollback, Stable phải nhận lại traffic của ring; thiếu capacity có thể biến rollback thành sự cố thứ hai.*

6. **Có thể tiếp tục Ring 4 khi một tenant ở Ring 3 phát hiện sai số tiền không?**  
   *Phải dừng promotion và xác định lỗi có phạm vi tenant hay shared logic. Lỗi nghiệp vụ nghiêm trọng cần được xử lý trước khi mở rộng.*

## 15. Checklist chuyển vòng

**Trước khi bắt đầu ring**

- [ ] Đã xác định selector và đơn vị phân nhóm.
- [ ] Có release ID, image digest, config version và owner.
- [ ] Ring có đại diện cho rủi ro cần kiểm tra.
- [ ] Có health check, smoke test và dashboard theo ring.
- [ ] Có kế hoạch tương thích API/schema/event và dữ liệu.
- [ ] Stable đủ capacity và rollback đã được diễn tập.

**Trong khoảng quan sát**

- [ ] Đủ thời gian tối thiểu và số mẫu tối thiểu.
- [ ] Traffic/tenant/region đại diện cho luồng nghiệp vụ cần kiểm tra.
- [ ] So sánh với Stable cùng thời điểm và cùng loại request.
- [ ] Theo dõi error rate, latency, saturation, dependency và business invariant.
- [ ] Chờ metric trễ, queue và batch job hoàn tất nếu có liên quan.
- [ ] Phân loại PASS, FAIL hoặc INCONCLUSIVE.

**Trước promotion**

- [ ] Tất cả hard gate đạt.
- [ ] Statistical gate đủ mẫu và trong ngưỡng.
- [ ] Không có incident hoặc thay đổi dùng chung gây nhiễu chưa được đánh giá.
- [ ] Ring kế tiếp có capacity và selector đúng.
- [ ] Có phê duyệt và audit record.

**Khi dừng hoặc rollback**

- [ ] Dừng promotion ở mọi pipeline liên quan.
- [ ] Xác định ring và đối tượng thực sự đã exposed.
- [ ] Đưa traffic/flag về Stable theo đúng phạm vi.
- [ ] Kiểm tra dữ liệu, queue, payment và side effect.
- [ ] Xác minh endpoint, smoke test và business metric sau phục hồi.
- [ ] Chỉ mở lại sau khi nguyên nhân được xử lý và gate được đánh giá lại.

**Kết luận:** ring deployment an toàn cần ba yếu tố gắn liền nhau: nhóm đối tượng được xác định rõ, promotion gate dựa trên rủi ro thực tế và khoảng quan sát đủ thời gian lẫn số mẫu. Chuyển vòng khi mọi hard gate đạt, metric có dữ liệu đại diện và rollback còn khả thi. Giữ nguyên khi kết quả INCONCLUSIVE; dừng và xử lý khi FAIL. Cách làm này giúp mở rộng release có kiểm soát mà vẫn nhận diện được lỗi theo tenant, region hoặc cell trước khi chúng ảnh hưởng toàn bộ hệ thống.
