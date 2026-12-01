# Thực hiện Canary trong từng vòng hoặc từng vùng của chiến dịch lớn

> **Chương:** Phối hợp chiến lược  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một chiến dịch phát hành lớn có thể trải rộng qua nhiều region, zone, cụm Kubernetes, nhóm VM, tenant hoặc nhóm dịch vụ. Nếu bật phiên bản mới trên toàn bộ phạm vi cùng lúc, một lỗi nhỏ có thể tác động tới nhiều khách hàng và nhiều failure domain. Canary giúp giảm blast radius bằng cách đưa một phần nhỏ traffic hoặc một cohort vào phiên bản mới, quan sát kết quả rồi mở rộng từng bước.

Trong chiến dịch lớn, Canary cần được tổ chức theo **vòng (ring/wave)** và **vùng (region/failure domain)**. Mỗi vùng có điều kiện capacity, traffic, dependency, latency và lịch cao điểm khác nhau. Một canary thành công ở region đầu tiên không chứng minh rằng tất cả region còn lại đều an toàn. Vì vậy cần có quyết định promotion riêng cho từng vòng/vùng, cùng một bộ tiêu chí toàn chiến dịch để bảo đảm tiến độ và khả năng rollback nhất quán.

Sau bài học, người học có thể:

- Thiết kế chiến dịch Canary nhiều vòng và nhiều region.
- Phân biệt ring, wave, region, cohort và traffic slice.
- Chọn region/canary cohort đại diện nhưng có blast radius được giới hạn.
- Phân bổ traffic theo request thực tế, tenant, zone hoặc nhóm người dùng.
- Tính capacity khi candidate nhận traffic và khi phải failback.
- Xây dựng promotion gate theo SLO, business metric, sample size và bake time.
- Quan sát đồng thời metric theo region, release, cohort và dependency.
- Phối hợp rollout với database/schema, message contract, cache và session.
- Xử lý lỗi cục bộ một region mà không tự động lan sang các region khác.
- Điều phối pause, abort, rollback và roll-forward trong một chiến dịch có nhiều vòng.
- Ghi nhận bằng chứng, trạng thái và quyền quyết định cho từng bước phát hành.

## 1. Canary trong chiến dịch lớn

Canary là cách thử phiên bản mới trên một phần traffic hoặc một nhóm target nhỏ trước khi mở rộng. Candidate (phiên bản mới) chạy song song với stable (phiên bản hiện tại). Traffic được định tuyến có kiểm soát tới candidate, sau đó hai nhóm được so sánh bằng cùng loại workload và cùng khoảng thời gian.

Trong chiến dịch lớn, cần phân biệt bốn chiều:

| Chiều | Ý nghĩa | Ví dụ |
|---|---|---|
| Region | Vùng triển khai độc lập về địa lý hoặc control plane | ap-southeast-1, eu-west-1 |
| Ring/wave | Nhóm target được phát hành theo thứ tự | internal, pilot, broad, fleet |
| Cohort | Nhóm traffic hoặc khách hàng được chọn | employee, tenant thử nghiệm, 1% request |
| Release stage | Bước traffic/capacity của candidate | 1%, 5%, 20%, 50%, 100% |

Một region có thể có nhiều ring; mỗi ring có thể tăng traffic qua nhiều stage. Một chiến dịch có thể chạy canary ở một region pilot trước, rồi lặp lại canary nhỏ tại từng region tiếp theo. Cách làm này phát hiện được cả lỗi chung của artifact lẫn lỗi chỉ xuất hiện ở một vùng.

### 1.1. Ring không phải là traffic percentage

Ring xác định **target nào được phép nhận release**. Traffic percentage xác định **bao nhiêu request được gửi tới candidate** trong target đó.

Ví dụ, ring pilot có 10% số instance của một region. Nếu load balancer chia request đều theo connection, nhóm instance đó có thể nhận 10% traffic hoặc nhiều hơn/ít hơn tùy session, connection lifetime và routing policy. Không được suy ra traffic share chỉ từ tỷ lệ replica.

Tương tự, canary 5% traffic không có nghĩa candidate chỉ cần 5% capacity. Nếu request mix của 5% traffic nặng hơn phần còn lại hoặc có sticky session, tải trên candidate có thể vượt dự kiến.

### 1.2. Campaign, wave và stage

- **Campaign:** toàn bộ chiến dịch phát hành có một release ID, artifact/config revision và mục tiêu.
- **Wave:** nhóm region hoặc target được xử lý theo thứ tự.
- **Ring:** cohort target có mức độ tin cậy hoặc blast radius tương tự.
- **Stage:** bước tăng traffic/capacity bên trong một ring.
- **Bake window:** thời gian giữ một stage để thu đủ dữ liệu và quan sát lỗi trễ.
- **Promotion:** quyết định cho phép chuyển sang stage/ring tiếp theo.

Một chiến dịch có thể được biểu diễn bằng ma trận region × ring × stage. Mỗi ô có trạng thái riêng: pending, running, baking, promoted, paused, aborted hoặc rolled back.

## 2. Chọn cách tổ chức Canary theo region

Có ba mẫu thường gặp. Chọn mẫu dựa trên mức độc lập giữa region, cách định tuyến và khả năng failover.

### 2.1. Pilot region trước, sau đó canary từng region

1. Chọn một region pilot có traffic đại diện và blast radius có thể giới hạn.
2. Chạy canary nhỏ trong region pilot.
3. Mở rộng candidate trong region pilot theo các stage đã định.
4. Sau khi pilot đạt gate, chuyển sang region tiếp theo.
5. Tại mỗi region mới, bắt đầu lại với cohort nhỏ và bake window riêng.
6. Chỉ mở rộng toàn fleet sau khi các region bắt buộc đạt tiêu chí.

Ưu điểm là dễ cô lập lỗi vùng và giảm khả năng một vấn đề toàn cầu tác động cùng lúc. Nhược điểm là chiến dịch kéo dài và cần giữ version cũ/mới tương thích lâu hơn.

### 2.2. Canary đồng thời ở nhiều region

Có thể bắt đầu candidate với tỷ lệ nhỏ ở nhiều region nếu:

- Artifact và config giống nhau.
- Mỗi region có đủ capacity độc lập.
- Telemetry phân tách theo region và release.
- Routing có thể pause/rollback từng region.
- Dependency và data plane không tạo blast radius toàn cầu.

Mẫu này cho kết quả nhanh hơn về sự khác biệt địa lý nhưng làm tăng tổng blast radius. Nếu lỗi nằm trong artifact chung, nhiều region cùng chịu ảnh hưởng trước khi có đủ dữ liệu để quyết định.

### 2.3. Canary theo ring toàn cầu

Một ring có thể bao gồm cohort tương tự ở nhiều region, ví dụ internal users hoặc tenant thử nghiệm. Ring tiếp theo mở rộng sang một nhóm khách hàng hoặc workload rộng hơn.

Mẫu này hữu ích khi cohort được định danh toàn cầu và traffic có thể định tuyến theo identity. Tuy nhiên, phải bảo đảm cohort không bị dồn vào một region hoặc một shard, và có thể xử lý trường hợp user/session chuyển vùng.

### 2.4. So sánh mẫu điều phối

| Mẫu | Blast radius | Tốc độ học | Độ phức tạp | Phù hợp khi |
|---|---|---|---|---|
| Pilot region rồi tuần tự | Thấp hơn | Chậm hơn | Vừa | Region có failure domain độc lập |
| Canary nhỏ đồng thời nhiều region | Rộng hơn | Nhanh | Cao | Cần kiểm tra khác biệt địa lý sớm |
| Ring cohort toàn cầu | Theo identity/cohort | Nhanh nếu traffic đủ | Cao | Có global routing và cohort ổn định |
| Một lần mở rộng toàn fleet | Rất rộng | Không có giai đoạn học an toàn | Thấp về điều phối, cao về rủi ro | Không phải Canary; chỉ dùng khi chấp nhận blast radius |

Không có mẫu duy nhất phù hợp mọi chiến dịch. Có thể kết hợp pilot region tuần tự với ring cohort bên trong từng region.

## 3. Chọn region và cohort canary

### 3.1. Tiêu chí chọn region đầu tiên

Region pilot nên có:

- Traffic đủ lớn và request mix đại diện để có sample có ý nghĩa.
- Capacity dư để candidate nhận traffic mà không làm stable quá tải.
- Dependency và topology tương tự các region còn lại.
- Observability đầy đủ, có thể tách candidate/stable.
- Routing và rollback có thể điều khiển riêng.
- On-call coverage trong toàn bộ bake window.
- Blast radius chấp nhận được nếu candidate gây lỗi.

Không mặc định chọn region ít traffic nhất. Region quá nhỏ có thể không tạo đủ sample, còn region có traffic đặc biệt có thể không đại diện cho fleet. Có thể chọn region ít rủi ro nhưng cần kiểm tra nó có đủ tương đồng với các vùng sau hay không.

### 3.2. Phân tầng region

Trước chiến dịch, phân nhóm region theo đặc tính:

| Nhóm | Đặc điểm cần xét | Cách đưa vào chiến dịch |
|---|---|---|
| Large traffic | RPS cao, nhiều tenant, peak lớn | Có thể làm pilot nếu headroom và kiểm soát tốt |
| Low traffic | Sample thấp, burst thất thường | Dùng canary theo thời gian dài hơn |
| High latency | Khoảng cách mạng hoặc dependency xa | Có gate latency riêng theo baseline |
| Specialized dependency | DB/cache/broker hoặc quota riêng | Canary độc lập và kiểm tra dependency tương ứng |
| Regulatory/data boundary | Data residency hoặc policy khác | Coi là wave riêng, xác minh policy trước |
| Limited capacity | Khó scale hoặc quota thấp | Pre-scale, batch nhỏ và kiểm tra failback |

### 3.3. Chọn cohort

Canary cohort có thể dựa trên:

- Tỷ lệ request ngẫu nhiên.
- Tenant hoặc account được cho phép thử.
- Employee/internal users.
- Header, cookie hoặc user ID hash.
- Một nhóm instance/pod/VM.
- Một zone hoặc shard cụ thể.
- Một nhóm operation hoặc API route.

Cohort cần ổn định trong suốt thử nghiệm. Nếu cùng một user liên tục đổi giữa stable và candidate, session/cache/state có thể làm kết quả khó diễn giải. Với session affinity, kiểm tra cả thời gian sống session và cách chuyển phiên bản.

### 3.4. Tránh cohort thiên lệch

Một cohort nội bộ thường có request mix khác khách hàng thực. Một cohort chỉ gồm read traffic không chứng minh write path an toàn. Một cohort chỉ gồm tenant nhỏ không đại diện tenant có dữ liệu lớn.

Đảm bảo candidate nhận được các nhóm request quan trọng theo tỷ lệ đủ để đánh giá:

- Read/write và query phức tạp.
- Tenant nhỏ/lớn.
- Request đồng bộ và background job.
- Các zone/availability path.
- Các API có dependency khác nhau.
- Các luồng nghiệp vụ có side effect.

## 4. Định tuyến traffic tới candidate

Canary có thể định tuyến theo request, connection, session, user, tenant hoặc target. Cần biết chính xác router đang chia theo đơn vị nào.

### 4.1. Traffic weight

Ví dụ stage:

| Stage | Candidate traffic | Stable traffic | Mục tiêu |
|---|---:|---:|---|
| Smoke | 0,1% hoặc test-only | Phần còn lại | Xác minh routing và startup |
| Canary 1 | 1% | 99% | Phát hiện lỗi nghiêm trọng sớm |
| Canary 2 | 5% | 95% | Thu thêm sample và kiểm tra dependency |
| Canary 3 | 20% | 80% | Xác minh capacity và request mix |
| Canary 4 | 50% | 50% | So sánh tải gần tương đương |
| Promote | 100% | 0% | Candidate trở thành stable mới |

Các tỷ lệ chỉ là ví dụ. Tỷ lệ phù hợp phụ thuộc volume, risk tolerance, sample size, khả năng rollback và capacity.

### 4.2. Request-based và connection-based routing

Request-based routing có thể chia tỷ lệ gần với số request. Connection-based routing chia theo kết nối; với HTTP/2, gRPC, WebSocket hoặc keep-alive, một connection có thể mang rất nhiều request. Khi đó weight 10% connection không đồng nghĩa 10% request.

Kiểm tra:

- Router áp dụng weight theo request hay connection.
- Session affinity có giữ client ở stable không.
- DNS caching hoặc client-side load balancing có làm chậm traffic shift không.
- Connection draining và long-lived connection có làm candidate exposure tăng chậm không.
- Có route nội bộ bypass gateway không.

### 4.3. Canary theo tenant/user

Routing theo tenant/user giúp giữ trải nghiệm nhất quán nhưng tạo sample có thể thiên lệch. Dùng hash ổn định và có danh sách allow/deny rõ ràng. Đảm bảo user không vô tình được chuyển cohort giữa các request nếu workflow yêu cầu session consistency.

### 4.4. Canary theo region

Regional routing có thể dựa trên DNS, global load balancer, anycast, service mesh hoặc gateway. Với DNS, TTL và resolver cache có thể khiến traffic không chuyển ngay. Với global load balancer, failover policy có thể tự động gửi traffic từ region lỗi sang region khác và làm sai lệch sample/capacity.

Trong thời gian canary, ghi actual request share theo region/candidate; không chỉ ghi configured weight.

## 5. Capacity và failback trong từng region

Mỗi region cần đủ capacity cho cả candidate và stable trong lúc chạy song song. Cần tính cả trạng thái failback, vì khi candidate bị loại, toàn bộ traffic candidate phải quay về stable.

### 5.1. Capacity candidate

Đặt:

- \(L_r\): tổng offered load của region \(r\).
- \(p\): tỷ lệ traffic thực tế gửi tới candidate.
- \(C_{c,r}\): sustainable capacity candidate trong region.
- \(C_{s,r}\): sustainable capacity stable trong region.

Tải dự kiến:

\[
L_{c,r}=pL_r
\]

\[
L_{s,r}=(1-p)L_r
\]

Điều kiện cơ bản:

\[
L_{c,r}\leq C_{c,r},\quad L_{s,r}\leq C_{s,r}
\]

Phải dùng sustainable capacity tại SLO và thêm headroom cho burst/retry. Không lấy peak benchmark làm \(C\).

### 5.2. Failback capacity

Khi candidate bị loại, stable phải hấp thụ lại \(pL_r\). Nếu stable đang chạy sát capacity, rollback traffic có thể làm stable quá tải dù candidate đã bị cô lập.

Kiểm tra:

- Stable có đủ capacity cho 100% region load không?
- Candidate có thể bị drain mà không tạo retry storm không?
- Có cần pre-scale stable trước khi tăng canary percentage không?
- HPA/Autoscaler có đủ quota và thời gian scale-out không?
- Database/cache/broker có chịu được traffic quay về stable không?

### 5.3. Ví dụ capacity theo region

Một region nhận 10.000 req/s. Stable có sustainable capacity 12.000 req/s, candidate có capacity 2.000 req/s tại SLO. Ở stage 10%, candidate nhận 1.000 req/s và stable nhận 9.000 req/s. Cả hai đều đủ capacity theo phép tính đơn giản.

Nếu candidate fail và toàn bộ traffic quay về stable, stable nhận lại 10.000 req/s, vẫn dưới 12.000 req/s nhưng chỉ còn 2.000 req/s headroom. Nếu retry tăng 15%, tải có thể lên 11.500 req/s và vẫn trong capacity giả định; tuy nhiên cần kiểm tra resource/dependency thực tế và tail latency.

Nếu stable chỉ có capacity 9.500 req/s, canary 10% có thể chạy được nhưng failback 100% không an toàn. Trước khi thử canary, cần pre-scale stable hoặc giảm offered load/giới hạn concurrency để rollback có thể thực hiện.

### 5.4. Capacity toàn cầu không thay thế capacity vùng

Một region còn dư capacity không tự động giúp region khác nếu routing, data locality, quota hoặc dependency không cho phép. Tính theo từng region trước, sau đó mới tổng hợp toàn cầu.

Nếu failover cross-region được dùng, tính thêm:

- Cross-region bandwidth và latency.
- Database replication lag và write authority.
- Session/token affinity.
- Data residency và compliance.
- Quota và capacity của region nhận failover.
- Retry/reconnect surge khi client chuyển endpoint.

## 6. Promotion gate theo từng vòng/vùng

Không promote chỉ dựa vào một dashboard toàn cầu. Một region có traffic lớn có thể che giấu lỗi ở region nhỏ; một metric trung bình toàn fleet có thể trông tốt trong khi một cohort đang lỗi nặng.

### 6.1. Ba lớp gate

**Gate candidate:** candidate có thực sự chạy đúng release/config và nhận đúng traffic không?

- Image/artifact digest đúng.
- Config/secret revision đúng.
- Runtime version được xác minh.
- Candidate health/readiness đạt.
- Actual request share phù hợp configured weight.

**Gate regional:** region hiện tại có đáp ứng SLO và capacity không?

- p95/p99 latency và error rate.
- Business success/transaction correctness.
- Candidate/stable comparison theo request class.
- CPU/memory/network/disk và connection pool.
- Database/cache/broker/external dependency.
- Queue age, retry, timeout và saturation.
- Capacity failback còn đủ.

**Gate campaign:** toàn chiến dịch có thể tiến tới wave tiếp theo không?

- Các region bắt buộc đã đạt gate regional.
- Không có region đang paused/unknown mà bị bỏ qua.
- Artifact/config giống nhau hoặc khác biệt đã được khai báo.
- Dependency và schema tương thích trong thời gian mixed-version.
- Error budget và change window còn phù hợp.
- On-call/rollback coverage cho wave tiếp theo đã sẵn sàng.

### 6.2. Mẫu ngưỡng

Threshold cần lấy từ SLO/baseline của service. Ví dụ minh họa:

| Metric | Promotion condition mẫu | Hold/abort condition mẫu |
|---|---|---|
| Error rate | Không tăng đáng kể so với stable và dưới SLO | Vượt hard error threshold |
| p99 latency | Trong SLO và không regression đáng kể | Vượt SLO liên tục |
| Business success | Không giảm so với control | Invariant hoặc success rate vi phạm |
| Capacity | Per-instance utilization dưới target | Saturation hoặc thiếu failback headroom |
| Dependency | DB/cache/broker còn headroom | Pool/quota/lag vượt hard limit |
| Queue | Age/lag ổn định | Backlog tăng liên tục |
| Health | Candidate Ready/Available | Candidate unhealthy hoặc runtime mismatch |
| Telemetry | Sample và dimension đầy đủ | Thiếu dữ liệu hoặc cohort không rõ |

Không áp dụng một con số CPU, latency hoặc error rate cho mọi region. Một region có baseline latency cao hơn vì khoảng cách mạng cần SLO regional riêng, nhưng vẫn phải phát hiện regression so với chính baseline đó.

### 6.3. Sample size và tỷ lệ lỗi

Canary 1% trong một region ít traffic có thể tạo quá ít request để phát hiện lỗi hiếm. Không thấy lỗi trong 100 request không chứng minh tỷ lệ lỗi bằng 0.

Với mô hình đơn giản, nếu quan sát \(n\) request độc lập và không thấy lỗi, quy tắc gần đúng “3/n” cho giới hạn trên 95% của tỷ lệ lỗi. Ví dụ không thấy lỗi trong 3.000 request thì giới hạn trên xấp xỉ 0,1%. Đây là ước lượng gần đúng, giả định request độc lập và điều kiện ổn định; traffic thực có thể tương quan theo user, tenant hoặc thời gian.

Vì vậy gate cần xét:

- Số request/transaction tối thiểu.
- Thời gian quan sát tối thiểu.
- Số tenant/user/cohort được đại diện.
- Request mix và business outcome.
- Sự kiện lỗi hiếm hoặc side effect trễ.

Nếu sample chưa đủ, kéo dài bake window hoặc tăng exposure có kiểm soát. Không promote chỉ vì hết thời gian nếu dữ liệu không đủ.

### 6.4. Bake window

Bake window nên bao phủ các dạng tải và độ trễ có liên quan:

- Warmup/cache fill.
- Một chu kỳ peak traffic.
- Background job hoặc batch định kỳ.
- Token/session expiry nếu release tác động tới auth/session.
- Queue processing và retry delay.
- Database replication/async processing.
- Billing/reporting hoặc tác vụ hoàn tất muộn.

Không nhất thiết phải đợi cả ngày cho mọi service. Chọn khoảng thời gian dựa trên failure mode và chu kỳ nghiệp vụ.

## 7. Quan sát theo region, ring và release

### 7.1. Các dimension bắt buộc

Mỗi metric quan trọng nên phân tách được theo:

- Campaign ID và release ID.
- Region, zone và cluster.
- Ring, stage và cohort.
- Stable/candidate và image digest.
- Service/endpoint/request class.
- Tenant hoặc customer segment ở mức cardinality được kiểm soát.

Nếu không thể tách candidate và stable, không thể so sánh canary đáng tin cậy.

### 7.2. Regional dashboard

Dashboard mỗi region nên hiển thị:

1. Offered/achieved RPS và actual candidate traffic share.
2. p50/p95/p99 latency theo stable/candidate.
3. Error, timeout, retry và business success.
4. Ready/Available replicas và unhealthy targets.
5. CPU, memory, network, disk, thread/connection pool.
6. Database QPS/connection/lock/replication lag.
7. Cache hit/miss và broker lag/queue age.
8. Failback headroom và autoscaler status.
9. Release/config revision và thời gian stage.

### 7.3. Global campaign dashboard

Dashboard toàn chiến dịch nên tổng hợp:

- Trạng thái từng region × ring × stage.
- Số region promoted/paused/aborted/pending.
- Candidate exposure theo request thực tế.
- Error budget consumption.
- Region đang có alert hoặc telemetry gap.
- Release/config digest consistency.
- Tiến độ wave và thời gian bake còn lại.
- Năng lực failback ở từng region.

Tổng hợp toàn cầu giúp nhìn tiến độ, nhưng quyết định promote vẫn cần regional evidence.

### 7.4. Không để aggregate che khuất lỗi

Ví dụ, region A có 90.000 request/phút và error 0,1%; region B có 1.000 request/phút và error 10%. Global error rate khoảng 0,21%, có thể vẫn dưới một hard threshold toàn cầu 0,5%, trong khi region B đang có sự cố nghiêm trọng.

Do đó dùng cả global gate lẫn regional hard gate. Một region quan trọng không được phép bị che bởi volume của region khác.

## 8. Phối hợp dữ liệu và dependency trong chiến dịch nhiều vùng

Canary thường chạy nhiều version cùng lúc. Trong chiến dịch đa region, khoảng thời gian mixed-version có thể kéo dài hơn vì các wave không hoàn tất cùng lúc.

### 8.1. Database schema compatibility

Áp dụng chiến lược expand-and-contract:

1. Expand schema theo cách version cũ và mới đều đọc/ghi được.
2. Deploy code mới có thể tương thích schema cũ/mới.
3. Canary ở region pilot và quan sát read/write behavior.
4. Mở rộng từng region sau khi gate đạt.
5. Chờ toàn bộ version cũ được loại bỏ và mọi region đã hội tụ.
6. Contract schema ở release riêng sau khi xác minh không còn consumer cũ.

Không chạy migration phá vỡ tương thích trước khi các region cũ được cập nhật. Rollback code không thể phục hồi dữ liệu đã bị xóa hoặc biến đổi không đảo ngược.

### 8.2. Replication lag và write authority

Trong multi-region deployment, xác minh:

- Region nào là writer cho dữ liệu.
- Replication lag có ảnh hưởng read-after-write không.
- Candidate và stable có cùng serialization/schema contract không.
- Failover có thể chuyển writer trong khi canary không.
- Rollback có làm version cũ đọc được record do version mới ghi không.

Không dùng canary traffic để thử thay đổi write authority nếu chưa có kế hoạch consistency/fencing.

### 8.3. Message/event contract

Nếu candidate phát hoặc tiêu thụ message:

- Version cũ phải đọc được message mới trong mixed-version window hoặc ngược lại.
- Schema registry/contract phải hỗ trợ consumer compatibility.
- Queue retry và dead-letter behavior được theo dõi.
- Không chạy hai consumer group cạnh tranh trên cùng message nếu semantics không cho phép.
- Idempotency key và side effect phải ổn định khi rollback.

### 8.4. Cache và session

Cache key/serialization thay đổi có thể làm candidate và stable đọc dữ liệu khác nhau. Session/token format thay đổi có thể khiến người dùng chuyển giữa region hoặc version gặp lỗi. Dùng versioned key, dual-read/dual-write hoặc migration tương thích khi cần.

### 8.5. Dependency rollout

Nếu service A candidate phụ thuộc service B candidate ở region khác, phải ghi rõ dependency matrix. Tránh để canary của service A nhận traffic trước khi dependency contract sẵn sàng. Với release nhiều service, promotion gate có thể cần xác nhận toàn bộ dependency chain.

## 9. Điều phối campaign bằng state machine

Chiến dịch nhiều region không nên phụ thuộc vào ghi chú thủ công hoặc một người nhớ thứ tự. Dùng state machine có trạng thái rõ, transition được kiểm soát và audit log.

### 9.1. Trạng thái gợi ý

| State | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| Planned | Campaign đã định nghĩa | Artifact/config/target đã pin |
| Preflight | Kiểm tra capacity, compatibility, routing, telemetry | Tất cả preflight gate đạt |
| Canary | Candidate nhận traffic nhỏ | Routing xác nhận actual exposure |
| Baking | Giữ stage để thu dữ liệu | Đủ sample và thời gian |
| Promotable | Regional/campaign gates đạt | Release owner phê duyệt promotion |
| Promoted | Stage hoặc region được mở rộng | Ghi nhận release/traffic state |
| Paused | Tạm dừng mở rộng | Có nguyên nhân, owner và next review |
| Aborted | Dừng candidate trong campaign | Candidate bị loại hoặc campaign hủy |
| RollingBack | Đang trả traffic/target về stable | Stable nhận tải và health đạt |
| RolledBack | Candidate đã được loại khỏi traffic | Runtime/routing được xác minh |
| Completed | Campaign hoàn tất | Tất cả scope yêu cầu đạt và evidence lưu |

### 9.2. Campaign manifest minh họa

~~~yaml
campaign:
  id: checkout-2026-11-wave-a
  release: checkout-v18
  artifact_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config_revision: checkout-config-42
  strategy: regional-canary
  regions:
    - name: region-a
      order: 1
      required: true
      stages:
        - candidate_request_weight: 1
          min_requests: 3000
          min_bake_minutes: 15
        - candidate_request_weight: 5
          min_requests: 10000
          min_bake_minutes: 30
        - candidate_request_weight: 20
          min_requests: 30000
          min_bake_minutes: 30
    - name: region-b
      order: 2
      required: true
      stages:
        - candidate_request_weight: 1
          min_requests: 3000
          min_bake_minutes: 15
        - candidate_request_weight: 5
          min_requests: 10000
          min_bake_minutes: 30
  gates:
    regional_slo_required: true
    global_slo_required: true
    business_invariants_required: true
    failback_capacity_required: true
  failure_policy:
    pause_remaining_regions: true
    rollback_failed_region_first: true
    require_owner_for_resume: true
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của một công cụ cụ thể. Giá trị request count, weight và bake time cần hiệu chỉnh theo traffic thật. Nếu region B không đạt gate, campaign phải dừng mở rộng các region sau theo policy đã thống nhất.

### 9.3. Idempotency và concurrency control

Orchestrator cần:

- Campaign ID duy nhất.
- Release/artifact/config revision bất biến.
- Một owner/lock cho từng region hoặc scope.
- Idempotent action để retry không nhân đôi thao tác.
- Timeout và deadline cho từng stage.
- Audit log cho mọi transition.
- Fencing token hoặc generation để worker cũ không ghi đè quyết định mới.
- Cơ chế reconcile trạng thái thực tế nếu controller restart.

Không cho hai pipeline đồng thời thay routing weight hoặc scale cùng một region mà không có coordination. Nếu control plane mất kết nối, giữ trạng thái an toàn và không tự promotion.

### 9.4. Pause toàn campaign hay chỉ một region?

Chính sách phải được xác định trước:

- **Pause region:** lỗi chỉ có bằng chứng cục bộ, các region khác độc lập và campaign policy cho phép tiếp tục.
- **Pause wave/global:** lỗi có thể liên quan artifact, schema, shared dependency hoặc global control plane.
- **Abort campaign:** release có regression chung, data corruption hoặc vi phạm business invariant nghiêm trọng.

Nếu chưa biết phạm vi lỗi, mặc định giữ nguyên promotion ở các region chưa bắt đầu trong lúc phân loại. Không mở rộng blast radius để thu thêm dữ liệu khi lỗi có thể là lỗi chung của artifact.

## 10. Pause, rollback và failback theo region

Rollback campaign có thể cần rollback từng region theo thứ tự khác nhau. Đầu tiên ngừng tăng exposure, sau đó đưa traffic candidate về stable và xác minh capacity/health.

### 10.1. Thứ tự xử lý

1. Freeze promotion và giữ nguyên release/config evidence.
2. Xác định lỗi có cục bộ một region hay ảnh hưởng artifact/shared dependency.
3. Giảm candidate traffic về 0 ở region lỗi hoặc route tới stable.
4. Drain candidate connection/session theo timeout đã kiểm thử.
5. Theo dõi stable nhận lại traffic và dependency load.
6. Xác minh error, latency, business success và queue trở lại baseline.
7. Nếu lỗi có khả năng chung, pause các region chưa triển khai hoặc chưa promote.
8. Chỉ rollback code/config/data khi compatibility và recovery plan cho phép.
9. Ghi trạng thái từng region và quyết định tiếp theo.

### 10.2. Rollback traffic khác rollback artifact

Đưa candidate traffic về stable không nhất thiết xóa hoặc revert candidate artifact. Với Canary, có thể giữ candidate để điều tra trong khi không nhận traffic. Việc xóa Pod/VM có thể làm mất log, core dump hoặc forensic evidence; lưu evidence trước khi cleanup.

### 10.3. Regional rollback

Nếu lỗi chỉ xảy ra ở region B:

- Đặt candidate weight region B về 0.
- Giữ region A ở stable/candidate theo quyết định campaign owner.
- Không tự động rollback toàn cầu nếu data/schema và dependency độc lập.
- Đánh giá xem region B có khác config, quota, traffic mix hoặc data shape không.
- Chỉ resume các region khác sau khi loại trừ lỗi chung.

### 10.4. Global rollback

Nếu lỗi nằm trong artifact chung, protocol, schema hoặc shared dependency:

- Freeze tất cả wave chưa bắt đầu.
- Chuyển traffic các region đang canary về stable nếu stable tương thích.
- Kiểm tra capacity failback từng region.
- Đồng bộ version/config và verify business invariants.
- Xác minh các queue/async jobs phát sinh trong thời gian candidate chạy.

### 10.5. Rollback không an toàn

Nếu candidate đã ghi dữ liệu không tương thích hoặc migration phá hủy schema, rollback binary có thể làm tình hình xấu hơn. Khi đó:

- Giữ traffic ở version có khả năng đọc dữ liệu hiện tại.
- Dừng thao tác ghi gây thêm dữ liệu lỗi nếu business policy cho phép.
- Dùng roll-forward hoặc repair/migration tương thích.
- Khôi phục dữ liệu từ backup theo quy trình đã kiểm chứng nếu cần.
- Không xóa dữ liệu hoặc rollback schema bằng lệnh ad hoc.

## 11. Các failure mode đặc thù multi-region

### 11.1. Region pilot không đại diện

Pilot có request mix đơn giản, ít tenant lớn hoặc không có peak traffic nên candidate pass. Region tiếp theo có data shape hoặc traffic pattern khác làm lỗi xuất hiện. Khắc phục bằng phân tầng region và chọn cohort đại diện cho các failure mode.

### 11.2. Global metric che giấu regional regression

Volume lớn từ region khỏe làm global average trông tốt. Dùng regional hard gate, percentile và business metric theo region.

### 11.3. Routing weight khác actual traffic

DNS cache, sticky sessions, long-lived connections hoặc client-side routing khiến candidate nhận tỷ lệ khác cấu hình. Theo dõi actual request share và session cohort.

### 11.4. Failback làm quá tải stable

Candidate có thể gây lỗi nhưng stable không đủ capacity để nhận lại toàn bộ traffic. Tính failback trước khi bắt đầu canary; giữ surge capacity hoặc giới hạn load trong thời gian phục hồi.

### 11.5. Cross-region failover làm sai sample

Global load balancer có thể tự chuyển traffic khỏi region candidate lỗi. Dashboard region đó sẽ giảm request, còn region khác tăng tải. Theo dõi origin region, serving region và routing decision riêng biệt.

### 11.6. Dependency version không đồng bộ

Service mới ở region A gọi dependency cũ ở region B. Nếu contract không tương thích, lỗi có thể chỉ xuất hiện trên cross-region path. Canary cần bao gồm các dependency route thực tế.

### 11.7. Data replication lag

Candidate đọc từ replica có lag hoặc write sang region khác có thể tạo lỗi nhất quán chỉ xuất hiện sau một khoảng thời gian. Đo replication lag, read-after-write và conflict/retry.

### 11.8. Control plane hoặc orchestrator mất kết nối

Nếu orchestrator không nhận được health report, không được coi đó là pass. Đặt trạng thái Unknown/Paused, giữ traffic weight an toàn và yêu cầu reconcile từ nguồn trạng thái thực.

### 11.9. Clock skew và telemetry delay

Metric/log/trace giữa các region có thể trễ hoặc lệch giờ. Đồng bộ clock, dùng event timestamp và ingestion timestamp, đồng thời không promotion khi dữ liệu chưa đến đủ.

### 11.10. Quota/capacity khác nhau

Một region có thể không scale được do quota hoặc instance type capacity. Không copy nguyên batch size của pilot sang tất cả region. Tính lại capacity, surge và failback cho từng vùng.

## 12. Runbook điều phối chiến dịch Canary lớn

### 12.1. Preflight toàn chiến dịch

1. Pin release ID, artifact digest, config revision và feature flag revision.
2. Liệt kê region, zone, cluster, ring và target scope.
3. Xác minh database/schema/message contract tương thích trong mixed-version window.
4. Kiểm tra capacity stable, candidate và failback từng region.
5. Kiểm tra quota, autoscaler, subnet/IP, storage và dependency.
6. Xác minh routing có thể điều khiển theo region/cohort.
7. Kiểm tra dashboard/alert có dimension region, release, stable/candidate.
8. Đặt sample minimum, bake window, warning/pause/abort thresholds.
9. Xác định campaign owner, regional owner và người có quyền rollback.
10. Kiểm tra change window, on-call coverage và runbook.

### 12.2. Thực hiện từng region

1. Chọn ring/target của region hiện tại.
2. Chạy smoke test với traffic thử nghiệm hoặc exposure rất nhỏ.
3. Xác minh candidate runtime version và routing actual share.
4. Tăng traffic theo stage đã định.
5. Giữ bake window, thu đủ sample và so sánh candidate với stable.
6. Kiểm tra regional SLO, business outcome, capacity và dependency.
7. Ghi quyết định promote/hold/pause/abort cùng evidence.
8. Nếu promote, chuyển stage tiếp theo hoặc đánh dấu region hoàn tất.
9. Nếu lỗi, failback region và đánh giá phạm vi ảnh hưởng trước khi tiếp tục campaign.

### 12.3. Kết thúc campaign

1. Xác minh tất cả region bắt buộc đã hoàn tất.
2. Kiểm tra actual candidate exposure đạt 100% ở các scope mục tiêu.
3. Xác minh không còn target cũ nhận traffic ngoài kế hoạch.
4. Giữ bake window sau khi promote toàn fleet.
5. Theo dõi business metric, async queue và replication.
6. Chốt version/config inventory theo region.
7. Chỉ sau khi không còn consumer cũ mới lên lịch contract schema/cleanup.
8. Lưu report, timeline, decision log và lessons learned.

### 12.4. Mẫu decision log

| Timestamp | Campaign | Region | Ring/stage | Actual candidate share | SLO/sample | Decision | Owner/evidence |
|---|---|---|---|---:|---|---|---|
| … | … | … | … | … | … | PROMOTE/HOLD/PAUSE/ABORT | … |

Mỗi quyết định cần ghi metric window, sample count, artifact/config revision và lý do. Không chỉ ghi “green” hoặc “pass”.

## 13. Bài thực hành: Canary qua ba region và hai ring

Thực hiện trong staging hoặc môi trường mô phỏng. Không chuyển traffic production khi chưa có phê duyệt chiến dịch và runbook.

Giả định:

- Ba region: A, B, C.
- Hai ring: pilot và broad.
- Candidate là cùng một artifact digest.
- Region A có traffic lớn nhất; B có latency nền cao hơn; C có capacity hạn chế.
- Mỗi region có stable và candidate pool riêng.

### 13.1. Lập kế hoạch

1. Ghi sustainable capacity, offered load, SLO và failback headroom của A/B/C.
2. Chọn region A hoặc một region đại diện có blast radius chấp nhận được làm pilot.
3. Chọn pilot cohort có đủ request mix, không chỉ internal read-only traffic.
4. Định nghĩa stages 1%, 5%, 20%, 50%, 100% và sample/bake requirement riêng cho từng region.
5. Xác định điều kiện pause global khi lỗi artifact chung và pause regional khi lỗi cục bộ.
6. Pin release/config revision và kiểm tra schema compatibility.

### 13.2. Chạy pilot

1. Chuyển 1% traffic ở region pilot tới candidate.
2. Xác minh actual request share và runtime digest.
3. Quan sát error, p99, business success, capacity và dependency.
4. Khi đủ sample/bake và gate đạt, promote lên 5%.
5. Tiếp tục 20% và 50% với cùng bộ gate.
6. Nếu một metric vượt threshold, pause stage; nếu hard gate vi phạm, đưa traffic về stable.

### 13.3. Mở rộng region

1. Sau khi pilot đạt, bắt đầu canary 1% ở region B.
2. Dùng baseline latency riêng của B và kiểm tra cross-region dependency.
3. Chỉ promote B khi regional gate đạt.
4. Bắt đầu region C với batch/weight phù hợp capacity thấp hơn.
5. Không copy cấu hình weight hoặc batch size từ A sang C nếu capacity khác nhau.
6. Khi cả ba region hoàn tất pilot ring, bắt đầu broad ring theo campaign policy.

### 13.4. Mô phỏng lỗi

Chọn một tình huống trong lab:

- Candidate có lỗi chỉ xuất hiện ở region B.
- Global error rate thấp nhưng regional error rate B vượt hard gate.
- Candidate nhận 5% configured weight nhưng 18% actual request do connection skew.
- Candidate fail và stable không đủ failback headroom.
- Region C không scale được do quota.
- Telemetry region A đến trễ khiến sample chưa đủ.

Với từng tình huống:

1. Phân loại lỗi local, shared artifact hay shared dependency.
2. Quyết định pause region, pause wave hay abort campaign.
3. Chọn routing action và xác minh actual traffic.
4. Kiểm tra stable capacity/failback và business outcome.
5. Ghi decision log và điều kiện cho phép resume.

### 13.5. Bảng kết quả

| Region | Ring | Stage | Configured weight | Actual share | Requests | p99 | Error/business | Capacity failback | Decision |
|---|---|---|---:|---:|---:|---:|---|---|---|
| A | Pilot | 1% | … | … | … | … | … | … | … |
| A | Pilot | 5% | … | … | … | … | … | … | … |
| B | Pilot | 1% | … | … | … | … | … | … | … |
| C | Pilot | 1% | … | … | … | … | … | … | … |
| A/B/C | Broad | … | … | … | … | … | … | … | … |

### 13.6. Tiêu chí hoàn thành

- Người học mô hình hóa được campaign theo region × ring × stage.
- Chọn được cohort/region có căn cứ và giải thích giới hạn đại diện.
- Tính được candidate/stable load và failback capacity theo từng region.
- Phân biệt configured traffic weight với actual request share.
- Xây dựng gate regional và global, có sample minimum và bake window.
- Nhận diện được trường hợp global aggregate che giấu lỗi cục bộ.
- Xử lý được ít nhất một regional rollback và một campaign-wide pause.
- Chứng minh được schema/message/config tương thích trong mixed-version window.
- Lưu decision log có release ID, region, stage, metric và owner.

## 14. Checklist trước khi promote wave tiếp theo

- [ ] Campaign ID, release ID, artifact digest và config revision đã được pin.
- [ ] Region/ring/cohort và thứ tự wave đã được xác định.
- [ ] Region pilot đủ đại diện và blast radius được giới hạn.
- [ ] Actual request share được đo, không suy ra từ replica count.
- [ ] Candidate và stable đủ capacity trong từng region.
- [ ] Stable đủ capacity để nhận 100% traffic khi failback.
- [ ] Cross-region failover và quota đã được tính.
- [ ] Database/schema/message/cache/session compatibility đã được xác minh.
- [ ] Regional SLO và business invariant đạt.
- [ ] Global gate đạt và không che giấu regional regression.
- [ ] Sample count và bake window đủ cho failure mode.
- [ ] Dependency, queue, replication lag và retry ổn định.
- [ ] Telemetry phân tách region, ring, release và candidate/stable.
- [ ] Routing/rollback đã được thử và actual state được xác minh.
- [ ] Campaign state machine, lock và owner không có xung đột.
- [ ] Regional/global pause và abort policy đã được thống nhất.
- [ ] Decision log và evidence được lưu trước promotion.
- [ ] On-call coverage có mặt trong wave tiếp theo.

**Nguyên tắc vận hành:** Canary trong chiến dịch lớn là chuỗi quyết định nhỏ có bằng chứng tại từng region và từng ring. Chỉ mở rộng khi candidate có đủ sample, đáp ứng SLO, còn capacity failback và tương thích với các version đang chạy. Một region xanh không tự động làm các region khác được promote; mỗi vùng phải chứng minh trạng thái an toàn của chính nó, còn campaign gate bảo đảm không có lỗi chung bị bỏ qua.
