# Đánh giá một dịch vụ mẫu và lập hồ sơ lựa chọn chiến lược triển khai

> **Chương:** Thực hành tổng hợp  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu capstone

Capstone này yêu cầu người học đánh giá một dịch vụ mẫu từ yêu cầu kinh doanh đến kiến trúc, dữ liệu, hạ tầng, vận hành và khả năng phục hồi. Kết quả cuối cùng là một **Deployment Strategy Decision Dossier** có lập luận và bằng chứng, không chỉ là lựa chọn tên chiến lược.

Sau khi hoàn thành, người học có thể:

1. Thu thập và phân loại yêu cầu về downtime, SLO, tải, dữ liệu, bảo mật, chi phí và khả năng vận hành.
2. Mô tả topology của dịch vụ và xác định những thành phần tham gia vào release.
3. So sánh Recreate, Rolling Update, Blue-Green và Canary trên cùng một bộ giả định.
4. Tính capacity headroom, peak resource và ảnh hưởng của hai version cùng chạy.
5. Đánh giá tương thích API, database schema, event, cache, session và protocol.
6. Chọn chiến lược chính, chiến lược dự phòng và giải thích các điều kiện làm thay đổi quyết định.
7. Thiết kế health gate, traffic shift, observability, pause, rollback và forward recovery.
8. Tạo runbook có thể thực hiện trong môi trường lab cô lập.
9. Xây dựng kế hoạch kiểm thử và lưu evidence để người khác review, tái hiện.
10. Trình bày quyết định trước hội đồng kỹ thuật và bảo vệ trade-off bằng dữ liệu.

## 1. Nhiệm vụ tổng thể

Bạn là kỹ sư DevOps/SRE phụ trách release cho Catalog API, một dịch vụ hỗ trợ ứng dụng thương mại điện tử tra cứu và cập nhật thông tin sản phẩm. Nhóm phát triển chuẩn bị phát hành phiên bản v2. Dịch vụ hiện đang chạy ổn định, nhưng bản mới thay đổi một số trường dữ liệu, cập nhật cách tạo cache key và bổ sung event cho hệ thống tìm kiếm.

Nhiệm vụ của bạn:

- Đánh giá bốn chiến lược triển khai.
- Chọn một chiến lược phù hợp nhất với yêu cầu của dịch vụ.
- Chỉ ra các điều kiện khiến chiến lược đã chọn không còn an toàn.
- Thiết kế kế hoạch release, health gate, quan sát, pause và rollback.
- Chứng minh dữ liệu vẫn tương thích trong khoảng thời gian hai version cùng chạy.
- Lập hồ sơ quyết định đủ rõ để một kỹ sư khác thực hiện và review.

Không có một đáp án duy nhất cho mọi tổ chức. Điểm số phụ thuộc vào việc bạn sử dụng đúng giả định, chứng minh được trade-off, nhận diện rủi ro và xây dựng đường phục hồi khả thi.

## 2. Hồ sơ dịch vụ mẫu: Catalog API

### 2.1. Bối cảnh kinh doanh

Catalog API phục vụ trang danh sách sản phẩm, trang chi tiết, tìm kiếm và một số thao tác cập nhật catalog. Dịch vụ được gọi bởi web/mobile backend và các service nội bộ.

Thông tin giả định cho bài tập:

| Thuộc tính | Giá trị |
|---|---|
| Service | Catalog API |
| Release | v1 hiện tại, v2 candidate |
| Runtime | Container stateless trên Kubernetes hoặc nền tảng cloud tương đương |
| Production topology | Một region, hai availability zones |
| API replicas | 6 Pod ở giờ bình thường |
| Peak traffic | 1.200 request/giây |
| Average traffic | 250 request/giây |
| SLO availability | 99,95% theo tháng |
| Latency objective | p95 dưới 250 ms cho request đọc |
| Error budget gate | Không vượt 0,1% lỗi ứng dụng trong cửa sổ quan sát |
| Database | PostgreSQL managed, dùng chung bởi API và worker |
| Cache | Redis managed |
| Async processing | Queue/topic cho event cập nhật search index |
| Release cadence | Một đến hai lần mỗi tuần |
| Rollback objective | Khôi phục khả năng phục vụ trong 10 phút |
| Downtime tolerance | Tối đa 30 giây cho release thông thường |
| Data retention | Catalog và audit history phải được bảo toàn |

Các con số trên là giả định của capstone, không phải benchmark hoặc cam kết của một nhà cung cấp cloud. Khi dùng môi trường thực tế, thay bằng số liệu đo và SLO đã được phê duyệt.

### 2.2. Thành phần và luồng dữ liệu

Catalog API gồm:

- **HTTP API:** đọc và cập nhật product.
- **PostgreSQL:** lưu product, category và audit record.
- **Redis:** cache product detail và category lookup.
- **Event producer:** phát event khi product thay đổi.
- **Search worker:** đọc event và cập nhật search index.
- **Gateway/Ingress:** định tuyến request tới API.
- **Observability:** metrics, logs, traces, dashboards và alert.
- **CI/CD:** build image, scan, ký artifact, deploy và ghi release record.

Luồng cập nhật điển hình:

1. Client gửi yêu cầu cập nhật product.
2. API xác thực và kiểm tra request.
3. API ghi transaction vào PostgreSQL.
4. API phát event thông qua outbox hoặc cơ chế bảo đảm publish phù hợp.
5. Search worker xử lý event và cập nhật index.
6. Cache được invalidate hoặc refresh theo policy.
7. Client đọc lại product từ API.

Lưu ý: PostgreSQL, Redis và queue là dependency dùng chung. Chạy hai version API cùng lúc có thể làm tăng connection, tạo cache key khác nhau hoặc phát payload mà worker cũ chưa hiểu.

### 2.3. Thay đổi trong v2

Candidate v2 có các thay đổi:

- Thêm field **normalized_name** để phục vụ tìm kiếm.
- Thêm trạng thái **visibility** với một giá trị mới.
- Event **ProductUpdated** có thêm field và metadata version.
- Cache key chuyển từ prefix **catalog:v1:** sang **catalog:v2:**.
- API có thêm endpoint đọc dữ liệu theo filter mới.
- Một số response field cũ vẫn được giữ trong giai đoạn đầu.
- Search worker sẽ được cập nhật ở một release riêng sau API.

Những thay đổi này tạo rủi ro mixed-version. Trong rollout, API v1 và v2 có thể cùng chạy; worker v1 có thể tiếp tục nhận event; dữ liệu do v2 ghi có thể được v1 đọc lại.

### 2.4. Giả định hạ tầng

- Kubernetes hỗ trợ Deployment, Service, readiness/liveness probe và PodDisruptionBudget.
- Gateway có thể chuyển traffic giữa backend theo cơ chế được cấu hình.
- Có thể tạo namespace lab riêng và database/schema test.
- Image được pin bằng digest.
- Stable và candidate có thể cùng chạy trong một khoảng thời gian nếu đủ quota.
- PostgreSQL và Redis không được nhân đôi tự động theo mỗi API version.
- Mọi thao tác thực hành chỉ chạy trong lab; không chạy lệnh phá hủy trên production.

Nếu nền tảng không hỗ trợ weighted routing native, người học phải ghi rõ cách mô phỏng và giới hạn của nó.

## 3. Phân tích yêu cầu trước khi chọn chiến lược

Không chọn chiến lược chỉ dựa trên mong muốn "zero downtime". Hãy chuyển yêu cầu thành điều kiện có thể đo.

### 3.1. Yêu cầu chức năng và vận hành

| Nhóm | Yêu cầu | Cách xác minh |
|---|---|---|
| Availability | Release không gây downtime vượt 30 giây | Synthetic request và availability timeline |
| Latency | p95 đọc dưới 250 ms | Dashboard theo version |
| Errors | Lỗi ứng dụng dưới 0,1% trong gate window | Error rate theo version |
| Capacity | Stable vẫn chịu peak khi candidate bị loại | Load test và headroom |
| Data | Không mất product/audit record | Query invariant/checksum |
| Events | Không mất hoặc xử lý trùng event | Event ID, outbox và deduplication |
| Compatibility | v1 và v2 coexist an toàn | Mixed-version contract test |
| Rollback | Khôi phục trong 10 phút | Rehearsal có đo thời gian |
| Security | Chỉ deploy artifact đã verify | Digest, signature, provenance policy |
| Observability | Có thể phân biệt stable/candidate | Release/version labels |
| Cost | Peak overlap nằm trong budget | Resource/cost estimate |
| Audit | Mọi promotion/rollback có người và thời điểm | Release record |

### 3.2. Phân biệt yêu cầu bắt buộc và mong muốn

Đánh dấu từng điều kiện:

- **Must:** không đạt thì release không được tiếp tục.
- **Should:** cần đạt, ngoại lệ phải có owner và lý do.
- **Could:** cải thiện nếu ngân sách và nền tảng cho phép.

Ví dụ:
- Data integrity là Must.
- Có actual traffic share theo version là Must nếu chọn Canary.
- Giữ hai full environment warm có thể là Should vì tăng chi phí.
- Tự động phân tích anomaly nâng cao có thể là Could nếu vẫn có gate thủ công đáng tin cậy.

### 3.3. Phát hiện điều kiện loại trừ

Một số yêu cầu có thể loại trừ chiến lược trước khi chấm điểm:

- Nếu không thể chạy hai version đồng thời và downtime được chấp nhận, Recreate có thể là lựa chọn thực tế.
- Nếu cần traffic split theo request nhưng gateway không hỗ trợ và không có router khác, Canary theo weight không khả thi.
- Nếu database v2 ghi format mà v1 không đọc được, mọi chiến lược có mixed-version window đều cần thay đổi thứ tự migration hoặc compatibility trước.
- Nếu capacity không đủ cho hai environment, Blue-Green full footprint có thể vượt budget.
- Nếu không thể xác minh candidate health theo version, không nên tự động promotion theo metric tổng.

Ghi rõ điều kiện loại trừ trong dossier; đừng che giấu bằng điểm số.

## 4. Lập baseline trước release

### 4.1. Baseline cần đo

Trước khi deploy candidate, thu thập ít nhất một cửa sổ baseline đại diện:

- Request rate và traffic mix.
- Error rate theo endpoint.
- p50/p95/p99 latency.
- CPU/memory và restart.
- Database connection, query latency, lock và saturation.
- Redis hit/miss, latency và eviction.
- Queue age/lag, retry và DLQ.
- Search indexing delay.
- Business success rate.
- Actual active replica và capacity headroom.

### 4.2. Baseline manifest

Ghi nhận:

| Metadata | Giá trị cần lưu |
|---|---|
| Release ID | Mã release duy nhất |
| Stable image | Registry URI và digest |
| Config revision | ID/version của cấu hình |
| Schema version | Migration hiện tại |
| Event schema | Version producer/consumer |
| Gateway revision | Route/controller revision |
| Feature flags | Snapshot revision và scope |
| Dataset | Fixture version/seed |
| Traffic profile | Request mix, RPS, duration |
| Cluster | Version, region, node pool |
| Dependency | PostgreSQL/Redis/queue version hoặc tier |
| Start time | Timestamp và timezone |

Không lưu secret value hoặc dữ liệu cá nhân thô trong manifest.

### 4.3. Ví dụ Run Manifest

```yaml
run:
  id: catalog-capstone-2026-11-30-01
  service: catalog-api
  scenario: strategy-comparison
  stable:
    version: v1
    image: registry.example.com/catalog-api@sha256:1111111111111111111111111111111111111111111111111111111111111111
  candidate:
    version: v2
    image: registry.example.com/catalog-api@sha256:2222222222222222222222222222222222222222222222222222222222222222
  config_revision: catalog-config-v8
  database_schema: 10
  event_schema: 3
  dataset: catalog-fixture-v4
  traffic_profile: catalog-mixed-v2
  environment: lab-catalog-capstone
```

Digest và ID là dữ liệu giả lập. Khi thực hành, dùng digest thật được build và verify trong lab.

## 5. Phân tích capacity và chi phí

### 5.1. Tính capacity baseline

Giả sử 6 API Pod có thể phục vụ peak 1.200 RPS khi p95 vẫn trong SLO. Trong thực tế, cần xác minh bằng load test và không mặc định tải phân phối đều.

Tính request load trung bình trên mỗi Pod theo giả định phân phối đều:

\[
1200 / 6 = 200 \text{ RPS/Pod}
\]

Nếu cần giữ stable đủ sức chịu toàn peak khi candidate bị loại, stable fleet phải có capacity tối thiểu tương đương 1.200 RPS, cộng headroom theo chính sách của tổ chức.

Không lấy tổng capacity lý thuyết làm capacity an toàn nếu database hoặc Redis đã bão hòa trước API.

### 5.2. Capacity trong Rolling Update

Rolling Update có thể chạy thêm Pod theo **maxSurge**. Nếu 6 replica và **maxSurge: 2**, trong giai đoạn overlap có thể cần tối đa 8 Pod, tùy controller và trạng thái rollout.

Tính:
- CPU/memory request và limit của 8 Pod.
- Database connection pool tổng của 8 Pod.
- Redis connection tổng.
- Tổng concurrent request.
- HPA min/max và quota.
- Node capacity để schedule Pod surge.

Nếu mỗi Pod có pool tối đa 40 connection, upper bound cấu hình là 320 connection khi 8 Pod cùng đạt pool max. Đây là upper bound theo cấu hình, không phải dự báo connection thực tế. So sánh với connection budget của PostgreSQL và các workload khác.

### 5.3. Capacity trong Blue-Green

Blue-Green có thể giữ 6 Pod Blue và 6 Pod Green cùng chạy, tổng 12 Pod trước cutover hoặc trong rollback window.

Tính:
- Peak CPU/memory của cả hai fleet.
- Connection pool của cả hai.
- Cache warm-up.
- Traffic test tới Green.
- Chi phí giữ Green warm.
- Capacity khi Blue phải nhận lại toàn bộ traffic sau rollback.

Nếu database shared, Blue-Green không nhân đôi database capacity nhưng cả hai API version có thể cùng tiêu thụ connection và query throughput.

### 5.4. Capacity trong Canary

Canary thường cần candidate footprint nhỏ hơn full Blue-Green, nhưng traffic share không đồng nghĩa instance share.

Ví dụ candidate nhận 10% request:
- Candidate vẫn có thể cần ít nhất một Pod.
- Một số endpoint nặng có thể chiếm phần lớn tài nguyên.
- Sticky session hoặc long-lived connection có thể làm traffic share lệch.
- Candidate có thể tạo connection pool tối thiểu dù chỉ nhận ít request.

Đo actual request share và resource consumption theo version thay vì suy ra số Pod từ phần trăm routing.

### 5.5. Resource worksheet

Điền bảng sau cho mỗi chiến lược:

| Resource | Baseline | Recreate peak | Rolling peak | Blue-Green peak | Canary peak |
|---|---:|---:|---:|---:|---:|
| API Pod | 6 | | | | |
| CPU request | | | | | |
| Memory request | | | | | |
| DB connections | | | | | |
| Redis connections | | | | | |
| Queue consumers | | | | | |
| Temporary storage | | | | | |
| Gateway/backend resources | | | | | |
| Estimated cost | | | | | |

Không điền bằng phỏng đoán nếu có thể đo. Nếu dùng giả định, đánh dấu là estimate và nêu cách kiểm chứng.

## 6. So sánh bốn chiến lược trên cùng dịch vụ

### 6.1. Recreate

**Cách thực hiện:** dừng v1, triển khai v2, đợi readiness rồi mở traffic.

Ưu điểm:
- Cách vận hành tương đối đơn giản.
- Không phải duy trì hai fleet ứng dụng lâu.
- Không có thời gian API v1/v2 cùng phục vụ nếu trình tự dừng trước tạo sau được thực hiện đúng.
- Có thể phù hợp khi thay đổi không tương thích và có maintenance window.

Nhược điểm:
- Có khoảng trống phục vụ request.
- Request đang xử lý có thể bị gián đoạn.
- Client retry có thể tạo duplicate nếu thao tác không idempotent.
- Rollback cần triển khai lại v1 và kiểm tra state v2 đã ghi.
- Không phù hợp với downtime tolerance rất thấp.

Rủi ro riêng:
- Database migration đã chạy nhưng v2 không khởi động.
- API tạm không có endpoint Ready.
- Client retry làm tăng tải sau khi service trở lại.
- Worker/queue vẫn tiếp tục xử lý event theo version cũ.

### 6.2. Rolling Update

**Cách thực hiện:** thay Pod v1 bằng v2 từng bước, giữ Service và controller quản lý replicas.

Ưu điểm:
- Giảm hoặc tránh downtime nếu readiness, capacity và app compatibility đúng.
- Không cần hai môi trường đầy đủ.
- Dễ dùng với Deployment stateless.
- Có controller progress và rollout history.

Nhược điểm:
- Hai version cùng tồn tại trong thời gian rollout.
- Cần version compatibility cho database, cache, event và API.
- Pod surge làm tăng resource/connection.
- Rollout có thể bị kẹt nếu candidate không Ready.
- Traffic share không nhất thiết theo phần trăm chính xác.

Rủi ro riêng:
- v2 ghi data v1 không đọc được.
- Worker v1 nhận event v2.
- HPA scale và surge cùng lúc vượt quota.
- Pod Ready nhưng business operation lỗi.

### 6.3. Blue-Green

**Cách thực hiện:** triển khai Green riêng, test, sau đó chuyển route từ Blue sang Green; giữ Blue cho rollback.

Ưu điểm:
- Green có thể được kiểm thử trước khi nhận user traffic.
- Cutover có thể nhanh nếu routing primitive phù hợp.
- Có môi trường Blue sẵn để chuyển lại.
- Dễ phân biệt resource và release version.

Nhược điểm:
- Có thể gần gấp đôi application capacity trong overlap.
- Cần routing/cutover mechanism rõ.
- Database, cache và event state vẫn có thể dùng chung.
- Route switch không đảo ngược side effect đã commit.
- Nếu Green ghi data không tương thích, chuyển về Blue có thể làm lỗi tăng.

Rủi ro riêng:
- Blue và Green cùng ghi dữ liệu không có single-writer.
- Cache namespace khác nhau tạo cache miss.
- Cutover route chưa hội tụ đồng đều.
- Giữ Blue quá lâu gây chi phí nhưng xóa sớm làm mất đường rollback.

### 6.4. Canary

**Cách thực hiện:** candidate nhận một phần traffic hoặc cohort nhỏ, sau đó tăng dần khi các health gate đạt.

Ưu điểm:
- Giới hạn blast radius ban đầu.
- Có thể quan sát candidate với traffic thật.
- Có thể pause hoặc đưa weight về 0 khi guardrail fail.
- Phù hợp với release cần giảm rủi ro regression.

Nhược điểm:
- Cần routing/cohort capability.
- Cần telemetry theo version và đủ sample.
- Tăng độ phức tạp phân tích.
- Stable và candidate cùng chạy nên vẫn có mixed-version risk.
- Actual traffic share có thể khác configured weight.

Rủi ro riêng:
- Candidate chỉ nhận sample không đại diện.
- Error rate tổng che lỗi candidate.
- Long-lived connection giữ backend cũ.
- Candidate đã ghi dữ liệu trước khi rollback route.

### 6.5. Bảng so sánh tổng hợp

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Downtime | Có thể có downtime | Thường thấp nếu cấu hình đúng | Có thể rất thấp khi cutover tốt | Thường thấp |
| Peak resource | Thấp hơn khi không overlap | Tăng theo surge | Thường cao nhất | Tăng theo candidate footprint |
| Blast radius | Có thể toàn dịch vụ khi switch | Tăng dần theo Pod | Có thể toàn traffic khi cutover | Giới hạn theo cohort/weight |
| Mixed-version window | Thấp hoặc không có ở API tier | Có | Có | Có |
| Routing complexity | Thấp | Thấp-vừa | Vừa-cao | Cao |
| Rollback code | Redeploy v1 | Rollout về revision trước | Route về Blue | Candidate weight về 0 |
| Data rollback | Không tự động | Không tự động | Không tự động | Không tự động |
| Observability cần có | Availability timeline | Version-aware health | Blue/Green health và route | Version-aware metrics và sample |
| Phù hợp | Maintenance window | Stateless, backward-compatible | Cần cutover rõ, đủ capacity | Cần giảm blast radius và có telemetry |

Không dùng bảng này như xếp hạng cố định. Điểm thực tế phụ thuộc controller, gateway, dữ liệu, tải, quota và năng lực vận hành.

## 7. Thiết kế tương thích dữ liệu trước rollout

### 7.1. Database expand-contract

Với field **normalized_name**, kế hoạch có thể là:

1. Migration expand: thêm column nullable và index phù hợp.
2. Deploy code tương thích: v1 không lỗi khi column tồn tại; v2 đọc được cả record cũ và mới.
3. Backfill: tính normalized name cho record cũ theo batch có checkpoint.
4. Chuyển writer: v2 ghi field mới sau khi consumer/reader cần thiết đã tương thích.
5. Xác minh: so số record, null count, checksum và business invariant.
6. Contract: chỉ đặt NOT NULL hoặc bỏ field cũ sau rollback window và khi không còn v1 phụ thuộc.

Không chạy migration destructive trước khi xác minh mọi version đang hoạt động.

### 7.2. Event schema compatibility

V2 thêm metadata version vào **ProductUpdated**. Cần:
- Consumer v1 bỏ qua field không biết nếu schema contract cho phép.
- Producer không gửi enum/value mới mà consumer v1 xử lý sai.
- Có schema registry hoặc contract test nếu phù hợp.
- Event có ID và idempotency key.
- Outbox/retry không làm mất event.
- DLQ và replay được kiểm soát.

Nếu worker chưa được cập nhật, hãy giữ payload tương thích hoặc phát hành worker tương thích trước khi bật producer behavior mới.

### 7.3. Cache migration

Prefix mới **catalog:v2:** cần có kế hoạch:
- v2 có thể đọc cache v1 hay luôn fallback database?
- Có thể warm cache mới trước traffic không?
- Cache miss có làm database vượt capacity?
- v1 có tiếp tục ghi cache cũ không?
- Khi nào được xóa namespace cũ?
- Rollback có đọc được cache/state hiện tại không?

Một lựa chọn là dual-read trong thời gian chuyển đổi, nhưng cần tránh stale data và cache stampede.

### 7.4. Session và API contract

Xác nhận:
- Response v2 giữ các field v1 consumer đang dùng.
- API client cũ vẫn hoạt động.
- Pagination/cursor không đổi semantics ngoài kế hoạch.
- Session/token format tương thích.
- Feature flag mặc định an toàn.
- Error response và retry semantics không gây duplicate update.

### 7.5. Compatibility matrix cần đính kèm

| Producer/Writer | Consumer/Reader | Kết quả | Evidence |
|---|---|---|---|
| API v1 | Schema expand | | |
| API v2 | Schema expand | | |
| API v2 event | Worker v1 | | |
| API v2 event | Worker v2 | | |
| Cache v1 value | API v2 | | |
| Cache v2 value | API v1 | | |
| Data do v2 ghi | API v1 rollback | | |

Nếu một tổ hợp không tương thích, hãy thay đổi thứ tự release hoặc giữ feature chưa bật cho đến khi compatibility đạt.

## 8. Chấm điểm lựa chọn chiến lược

### 8.1. Xác định tiêu chí và trọng số

Ví dụ trọng số cho Catalog API:

| Tiêu chí | Trọng số | Câu hỏi |
|---|---:|---|
| Availability/downtime | 25% | Có đáp ứng downtime tolerance? |
| Data compatibility/rollback | 20% | Có bảo vệ state và đường phục hồi? |
| Blast radius | 15% | Có giới hạn ảnh hưởng khi candidate lỗi? |
| Capacity/cost | 15% | Có nằm trong resource/cost budget? |
| Operational complexity | 10% | Đội ngũ có vận hành được? |
| Observability/control | 10% | Có đủ dữ liệu để quyết định? |
| Release speed | 5% | Có đạt thời gian release cần thiết? |
| **Tổng** | **100%** | |

Trọng số là ví dụ. Người học có thể điều chỉnh nhưng phải giải thích vì sao. Không thay trọng số sau khi xem điểm để ép một chiến lược thắng.

### 8.2. Thang điểm

Dùng thang 1–5:

| Điểm | Ý nghĩa |
|---:|---|
| 1 | Không đáp ứng hoặc rủi ro không thể chấp nhận |
| 2 | Đáp ứng yếu, cần thay đổi lớn hoặc exception |
| 3 | Đáp ứng một phần, có mitigation rõ |
| 4 | Đáp ứng tốt, còn rủi ro kiểm soát được |
| 5 | Đáp ứng rất tốt với evidence phù hợp |

Điểm cao nghĩa là tốt hơn theo tiêu chí. Với tiêu chí complexity, điểm 5 nghĩa là dễ vận hành hơn.

### 8.3. Bảng chấm điểm mẫu

Bảng dưới đây là ví dụ minh họa để học cách lập luận, không phải kết quả đo của Catalog API. Người học phải tự chấm sau khi hoàn thành capacity, compatibility và routing assessment.

| Tiêu chí | Trọng số | Recreate | Rolling | Blue-Green | Canary |
|---|---:|---:|---:|---:|---:|
| Availability | 25 | 1 | 4 | 5 | 5 |
| Data compatibility/rollback | 20 | 2 | 3 | 3 | 3 |
| Blast radius | 15 | 1 | 3 | 2 | 5 |
| Capacity/cost | 15 | 5 | 4 | 2 | 4 |
| Operational simplicity | 10 | 4 | 4 | 3 | 2 |
| Observability/control | 10 | 2 | 3 | 4 | 5 |
| Release speed | 5 | 4 | 4 | 4 | 3 |

Tính điểm tổng có trọng số:

\[
Score = \sum_{i=1}^{n} Weight_i \times \frac{Rating_i}{5}
\]

Với trọng số dạng phần trăm, chia tổng cho 100 để đưa điểm về thang 1–5. Có thể tính bằng spreadsheet hoặc bảng tính.

Không để điểm tổng che điều kiện Must. Nếu một chiến lược không đạt downtime requirement hoặc không có đường rollback dữ liệu, chiến lược đó có thể bị loại dù điểm tổng cao.

### 8.4. Sensitivity analysis

Thử thay đổi giả định:
- Nếu downtime tolerance tăng từ 30 giây lên 10 phút, lựa chọn có đổi không?
- Nếu quota không đủ chạy Blue và Green cùng lúc, điểm Blue-Green thay đổi thế nào?
- Nếu gateway không hỗ trợ traffic split, Canary có còn khả thi không?
- Nếu v1 không đọc được dữ liệu v2 ghi, điều kiện nào phải sửa trước?
- Nếu peak traffic tăng gấp đôi, stable có đủ capacity khi rollback không?
- Nếu release cadence tăng lên mỗi ngày, chi phí vận hành chiến lược nào trở nên đáng kể?

Một quyết định tốt nêu rõ vùng giả định mà nó còn đúng.

## 9. Mẫu hồ sơ quyết định

Dossier cần đủ thông tin để reviewer có thể hiểu, phản biện và thực hiện quyết định.

### 9.1. Decision summary

Điền:
- Service và release.
- Chiến lược chính được chọn.
- Chiến lược dự phòng.
- Hai hoặc ba lý do quan trọng nhất.
- Điều kiện Must.
- Rủi ro còn lại.
- Người sở hữu quyết định.
- Ngày review và thời hạn hiệu lực.

### 9.2. Requirement register

| ID | Requirement | Must/Should/Could | Metric/threshold | Owner | Evidence |
|---|---|---|---|---|---|
| R-01 | Downtime | Must | | | |
| R-02 | p95 latency | Must | | | |
| R-03 | Error rate | Must | | | |
| R-04 | Data integrity | Must | | | |
| R-05 | Rollback time | Must | | | |
| R-06 | Peak capacity | Must | | | |
| R-07 | Cost | Should | | | |
| R-08 | Auditability | Should | | | |

### 9.3. Architecture and dependency map

Đính kèm:
- Component diagram.
- Request flow.
- Event flow.
- Shared state inventory.
- Database/schema ownership.
- Routing control point.
- Observability path.
- External dependency và quota.

### 9.4. Strategy comparison

Với từng chiến lược, ghi:
- Cách triển khai cụ thể trên nền tảng đã chọn.
- Downtime và traffic behavior.
- Peak resource/cost.
- Mixed-version window.
- Data compatibility.
- Health gate.
- Rollback steps.
- Rủi ro và mitigation.
- Điều kiện loại trừ.

### 9.5. Decision rationale

Trả lời:
1. Vì sao chiến lược được chọn đáp ứng Must?
2. Vì sao các lựa chọn còn lại kém phù hợp hơn trong giả định hiện tại?
3. Rủi ro nào vẫn tồn tại?
4. Bằng chứng nào cần thu trước production?
5. Giả định nào nếu thay đổi sẽ làm quyết định đổi?

## 10. Kế hoạch release mẫu theo giai đoạn

Một release plan nên định nghĩa gate trước khi thực thi.

### Giai đoạn A — Prepare

- Chốt source commit và artifact digest.
- Verify signature, provenance, SBOM và vulnerability policy.
- Review config và feature flag.
- Hoàn tất expand migration.
- Xác nhận v1/v2 compatibility.
- Kiểm tra quota và capacity.
- Xác minh backup/restore hoặc recovery point.
- Kiểm tra dashboard và alert.
- Xác định release owner và incident contact.

**Gate A:** không còn blocker về artifact, data compatibility, capacity hoặc observability.

### Giai đoạn B — Deploy candidate

- Deploy candidate theo strategy.
- Chờ readiness/startup health.
- Chạy smoke test và contract test.
- Kiểm tra dependency access và permissions.
- Xác minh image digest thực tế.
- Không tăng traffic khi candidate chưa đạt health gate.

**Gate B:** candidate healthy và đúng artifact/config đã phê duyệt.

### Giai đoạn C — Observe

Theo dõi:
- Error rate theo version.
- p95/p99 latency.
- Request/traffic share thực tế.
- Database/Redis saturation.
- Queue lag/retry/DLQ.
- Business invariant.
- Pod restart/readiness.
- Resource headroom.
- Data compatibility.

**Gate C:** đủ sample và observation window; mọi metric Must nằm trong threshold.

### Giai đoạn D — Promote hoặc rollback

Nếu đạt:
- Tăng traffic hoặc hoàn tất rollout theo từng bước.
- Xác minh stable/candidate version distribution.
- Giữ rollback artifact và config.
- Theo dõi sau promotion.

Nếu fail:
- Pause.
- Giảm candidate exposure hoặc rollback theo runbook.
- Kiểm tra in-flight connection/event.
- Xác minh dữ liệu và side effect.
- Ghi incident/release record.

### Giai đoạn E — Close

- Xác nhận không còn traffic mới tới version đã retire.
- Drain connection và worker cũ.
- Hoàn tất backfill.
- Chỉ contract schema sau rollback window.
- Dọn tài nguyên candidate theo retention.
- Lưu evidence, timeline và lessons learned.

## 11. Health gate và điều kiện dừng

### 11.1. Ví dụ gate

Các threshold sau là ví dụ của capstone, cần hiệu chỉnh bằng baseline và SLO thật:

| Signal | Điều kiện tiếp tục | Điều kiện pause/rollback |
|---|---|---|
| Candidate error rate | Dưới 0,1% và không xấu hơn baseline đáng kể | Vượt 0,1% trong sample đủ lớn |
| p95 latency | Dưới 250 ms | Vượt SLO liên tục |
| Readiness | Tất cả candidate replica Ready | Readiness fail hoặc restart loop |
| DB saturation | Connection/query latency trong budget | Pool/lock/latency vượt threshold |
| Redis | Hit rate và latency gần baseline | Miss storm hoặc eviction bất thường |
| Queue | Lag/retry ổn định | DLQ/age tăng liên tục |
| Data integrity | Invariant/checksum đạt | Missing/duplicate/corrupt record |
| Capacity | Stable có đủ headroom rollback | Stable không thể nhận lại full traffic |
| Routing | Actual share gần desired sau convergence | Route chưa hội tụ hoặc sai backend |

### 11.2. Minimum sample và observation window

Không quyết định promotion chỉ dựa trên một timer. Xác định:
- Minimum request count.
- Minimum successful business operation.
- Observation window.
- Tải đại diện theo endpoint/tenant.
- Thời gian đủ để quan sát scheduled/background work.
- Độ trễ của metrics pipeline.

Nếu candidate chỉ nhận 10 request, error rate bằng 0 không đủ để chứng minh an toàn.

### 11.3. Guardrail cứng và mềm

- **Hard guardrail:** vi phạm là dừng exposure hoặc rollback ngay theo runbook.
- **Soft guardrail:** cần pause, phân tích và quyết định bởi release owner.
- **Informational signal:** ghi nhận nhưng không tự động dừng.

Ví dụ data corruption, authorization bypass và duplicate financial side effect là hard guardrail. Một mức latency tăng nhỏ nhưng còn trong SLO có thể là soft guardrail tùy chính sách.

## 12. Runbook thực hành trong lab

### 12.1. Chuẩn bị môi trường

- Namespace riêng, ví dụ **lab-catalog-capstone**.
- Stable và candidate image digest.
- Database/schema test.
- Redis namespace/prefix test.
- Queue/topic test.
- Gateway route riêng.
- Synthetic fixture.
- Traffic generator.
- Dashboard và log filter.
- ResourceQuota và cleanup TTL.

Không dùng production secret hoặc customer data.

### 12.2. Kiểm tra trước khi chạy

Các lệnh sau là ví dụ read-only:

```bash
kubectl get namespace lab-catalog-capstone
kubectl get deployment,service,pods -n lab-catalog-capstone
kubectl get events -n lab-catalog-capstone --sort-by=.lastTimestamp
```

Xác minh:
- Namespace đúng.
- Artifact digest đúng.
- Stable Ready.
- Dependency test reachable.
- Dashboard nhận telemetry.
- Traffic generator đang idle.
- ResourceQuota đủ cho scenario.

### 12.3. Thực hiện strategy

Người học chạy ít nhất một chiến lược end-to-end và mô phỏng thêm hai chiến lược ở mức phù hợp với lab. Với mỗi lần chạy, lưu:
- Start/end timestamp.
- Release ID.
- Image digest.
- Config/schema version.
- Desired/actual traffic share.
- Error/latency.
- Peak resource.
- Decision gate.
- Pause/rollback event.
- Data validation result.

### 12.4. Cleanup

Sau thực hành:
- Dừng traffic generator.
- Đưa route về stable hoặc trạng thái an toàn.
- Xác nhận không còn candidate traffic.
- Lưu evidence.
- Reset schema/fixture theo đúng run ID.
- Xóa namespace/resource test khi hoàn tất.
- Xác minh không còn queue, bucket prefix, DNS hoặc external resource sót lại.

Cleanup không được xóa log/evidence cần review.

## 13. Kế hoạch rollback chi tiết

### 13.1. Rollback trigger

Định nghĩa trigger cụ thể:
- Candidate vượt error/latency hard gate.
- Data integrity check fail.
- Queue DLQ tăng vượt ngưỡng.
- Candidate không Ready trong deadline.
- Dependency saturation đe dọa stable.
- Security/provenance verification fail.
- Release owner tuyên bố incident.

### 13.2. Rollback sequence

1. Pause promotion.
2. Dừng tăng traffic/candidate replica.
3. Nếu an toàn, đưa traffic mới về stable.
4. Kiểm tra route convergence và connection đang mở.
5. Dừng producer/feature behavior gây dữ liệu không tương thích.
6. Kiểm tra event in-flight, retry và DLQ.
7. Xác minh database schema/data state.
8. Chọn rollback image, compatibility patch hoặc forward fix.
9. Chạy smoke test và business invariant.
10. Đo recovery time và xác nhận SLO.
11. Ghi release/incident record.

Không xóa candidate trước khi xác định có cần giữ evidence hay không.

### 13.3. Rollback code và rollback data

Rollback code có thể chỉ đổi image hoặc route. Rollback data có thể cần:
- Restore snapshot.
- Reverse migration nếu an toàn.
- Backfill/repair.
- Replay event.
- Deduplicate.
- Compensation transaction.
- Forward fix.

Không giả định database migration có thể rollback chỉ vì tool tạo migration có lệnh down. Một số thay đổi mất dữ liệu hoặc không thể đảo ngược.

### 13.4. Recovery objectives

Đo:
- **Time to detect:** từ lỗi đầu tiên tới khi phát hiện.
- **Time to decide:** từ phát hiện tới quyết định pause/rollback.
- **Time to route:** thời gian traffic mới ngừng vào candidate.
- **Time to recover:** tới khi service đạt SLO trở lại.
- **Data recovery time:** thời gian xác minh/sửa dữ liệu.
- **Rollback success rate:** số lần rehearsal thành công trên tổng số lần.

## 14. Deliverables cần nộp

Hồ sơ capstone phải bao gồm các deliverable sau:

| Deliverable | Nội dung tối thiểu | Định dạng gợi ý |
|---|---|---|
| D1. Service assessment | Bối cảnh, workload, SLO, topology, dependency | Markdown/PDF |
| D2. Requirement register | Must/Should/Could, metric và owner | Bảng |
| D3. Strategy comparison | Bốn chiến lược, downtime/resource/risk | Bảng + diễn giải |
| D4. Capacity worksheet | Baseline, peak overlap, connection budget, cost | Spreadsheet |
| D5. Compatibility matrix | API, schema, event, cache, session | Bảng |
| D6. Decision dossier | Chiến lược chính/dự phòng, rationale, assumptions | ADR/Markdown |
| D7. Release plan | Prepare, deploy, observe, promote, close | Runbook |
| D8. Health gates | Metric, threshold, sample/window, action | Bảng/policy |
| D9. Rollback plan | Trigger, sequence, data recovery, RTO | Runbook |
| D10. Evidence bundle | Timeline, metrics, logs/traces, test result, digest | Folder/links |
| D11. Reproduction guide | IaC revision, seed, traffic profile, reset | README/runbook |
| D12. Presentation | Quyết định và phản biện trade-off | 8–12 slides |

Nếu không có khả năng chạy cloud/Kubernetes thật, có thể nộp lab mô phỏng. Phải ghi rõ phần nào là measured, simulated hoặc assumed.

## 15. Rubric chấm điểm

Tổng điểm 100:

| Hạng mục | Điểm | Tiêu chí đạt |
|---|---:|---|
| Requirement analysis | 10 | Yêu cầu đo được, có Must/Should/Could |
| Architecture understanding | 10 | Đúng topology, dependency và shared state |
| Strategy comparison | 15 | So sánh đủ bốn chiến lược trên cùng giả định |
| Capacity/cost analysis | 10 | Có peak overlap và dependency budget |
| Data compatibility | 15 | Có matrix, migration order và event/cache/session |
| Decision rationale | 10 | Chọn strategy có lập luận và sensitivity analysis |
| Release/health gates | 10 | Có threshold, sample và action rõ |
| Rollback/recovery | 10 | Có code/data recovery và rehearsal |
| Evidence/reproducibility | 5 | Artifact, config, dataset và timeline có thể truy vết |
| Presentation | 5 | Trình bày rõ và trả lời phản biện |
| **Tổng** | **100** | |

### 15.1. Mức đánh giá

- **90–100: Xuất sắc.** Quyết định có bằng chứng, kiểm soát mixed-version và rollback dữ liệu rõ; người khác có thể thực hiện.
- **80–89: Tốt.** Phân tích đầy đủ, còn một số giả định hoặc evidence cần bổ sung.
- **65–79: Đạt.** Có lựa chọn hợp lý nhưng thiếu chiều sâu ở capacity, compatibility hoặc recovery.
- **Dưới 65: Chưa đạt.** Lựa chọn chưa gắn với yêu cầu hoặc không có runbook/evidence đáng tin.

### 15.2. Điều kiện không đạt bắt buộc

Dù tổng điểm cao, capstone chưa đạt nếu:
- Không pin artifact identity.
- Không có data compatibility assessment.
- Không xác định được stable/candidate và actual traffic.
- Không có rollback hoặc forward recovery plan.
- Dùng production data/secret trong lab không được phép.
- Kết luận dựa vào giả định nhưng trình bày như số đo thực tế.
- Không chứng minh được release có thể dừng khi hard guardrail vi phạm.

## 16. Câu hỏi phản biện trong buổi bảo vệ

Hội đồng có thể hỏi:

1. Nếu candidate chỉ nhận 5% traffic nhưng lỗi 20% request, dashboard tổng sẽ thể hiện điều gì?
2. Nếu route weight về 0 nhưng HTTP/2 connection cũ còn mở, khi nào candidate thực sự ngừng nhận request?
3. Nếu v2 đã ghi normalized_name và v1 không đọc được, bạn có rollback image ngay không? Vì sao?
4. Nếu Blue-Green cần 12 Pod nhưng quota chỉ đủ 8, bạn thay đổi thiết kế thế nào?
5. Nếu database connection budget không đủ cho cả hai fleet, chiến lược nào ít rủi ro hơn?
6. Nếu worker v1 không hiểu event v2, thứ tự phát hành API và worker cần thay đổi ra sao?
7. Nếu health check pass nhưng business invariant fail, gate nào phải thắng?
8. Nếu scanner hoặc signature verifier không truy cập được trong release, policy fail-open hay fail-closed?
9. Nếu candidate lỗi chỉ với một tenant có dữ liệu cũ, bạn chọn sample và reproduction thế nào?
10. Khi nào nên dùng forward fix thay vì rollback?
11. Nếu traffic thấp không đạt minimum sample, có được promote theo timer không?
12. Điều kiện nào cho phép xóa Blue hoặc đóng rollback window?

Câu trả lời cần nêu evidence, trade-off và điều kiện dừng; tránh trả lời chỉ bằng tên công cụ.

## 17. Mẫu Decision Record có thể điền

```text
DECISION ID:
SERVICE:
RELEASE:
DATE:
OWNER:

1. CONTEXT
- Business objective:
- SLO/downtime:
- Traffic and workload:
- Architecture/dependencies:
- Shared state:

2. REQUIREMENTS
- Must:
- Should:
- Could:
- Hard constraints:

3. OPTIONS
- Recreate:
- Rolling Update:
- Blue-Green:
- Canary:

4. CAPACITY
- Baseline:
- Peak overlap:
- Dependency budget:
- Cost estimate:
- Evidence/assumptions:

5. COMPATIBILITY
- API:
- Database:
- Event:
- Cache/session:
- Protocol:
- Rollback compatibility:

6. DECISION
- Primary strategy:
- Fallback strategy:
- Weighted score:
- Disqualifying constraints:
- Sensitivity analysis:

7. RELEASE PLAN
- Prepare:
- Deploy:
- Observe:
- Promote:
- Close:

8. GUARDRAILS
- Hard:
- Soft:
- Minimum sample:
- Observation window:

9. RECOVERY
- Pause:
- Rollback route/code:
- Data recovery/forward fix:
- RTO:
- Owner:

10. EVIDENCE
- Artifact digest:
- Config revision:
- Dataset/traffic profile:
- Dashboard/log/trace:
- Test report:

11. RISKS AND FOLLOW-UPS
- Residual risks:
- Mitigations:
- Action owner:
- Due date:

12. APPROVAL
- Engineering:
- SRE/Operations:
- Data owner:
- Security:
```

## 18. Ví dụ một kết luận có lập luận

Một dossier có thể kết luận Canary là chiến lược chính cho HTTP API nếu:
- Gateway hỗ trợ routing có trọng số và actual traffic share đo được.
- Candidate có metrics theo version.
- Sample đủ lớn và traffic đại diện.
- Stable có đủ capacity nhận lại toàn bộ traffic.
- v1/v2 tương thích với schema expand và event contract.
- Có thể pause/rollback route nhanh.
- Data integrity được kiểm tra sau candidate writes.

Rolling Update có thể là lựa chọn phù hợp hơn nếu tổ chức ưu tiên đơn giản hóa vận hành, candidate tương thích ngược, controller health đủ mạnh và không cần kiểm soát traffic theo phần trăm.

Blue-Green có thể thắng khi cần test Green riêng trước cutover, capacity overlap đủ và shared state có chiến lược tương thích. Recreate có thể phù hợp cho workload có maintenance window và không thể chạy hai version song song.

Ví dụ kết luận không phải đáp án mẫu bắt buộc. Người học phải dùng dữ liệu của lab và điều kiện nền tảng để xác định chiến lược.

## 19. Tiêu chí hoàn thành capstone

Capstone hoàn thành khi reviewer có thể trả lời "có" cho các câu hỏi:

- Tôi hiểu service làm gì và thành phần nào bị ảnh hưởng bởi release.
- Tôi biết requirement nào là bắt buộc và đo bằng cách nào.
- Tôi thấy đủ bốn chiến lược được so sánh trên cùng giả định.
- Tôi hiểu resource peak và dependency impact của phương án được chọn.
- Tôi thấy version compatibility được chứng minh cho khoảng coexistence.
- Tôi biết ai/điều gì quyết định promotion.
- Tôi biết metric nào khiến release pause hoặc rollback.
- Tôi biết cách khôi phục code và dữ liệu.
- Tôi có thể tái hiện bài thực hành từ artifact/config/dataset/traffic manifest.
- Tôi biết các giả định và giới hạn của kết quả.

Nếu một câu trả lời còn thiếu evidence, ghi rõ là open item và gán owner/deadline. Không biến open item thành kết luận đã được xác minh.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao capstone phải bắt đầu từ yêu cầu và topology thay vì chọn ngay Canary hoặc Blue-Green?

*Gợi ý trả lời:* Chiến lược chỉ có ý nghĩa khi biết workload, downtime, state, routing, capacity và khả năng vận hành. Cùng một tên chiến lược có thể có rủi ro khác nhau giữa hai dịch vụ.

**Câu 2.** Tại sao một chiến lược có điểm tổng cao vẫn có thể bị loại?

*Gợi ý trả lời:* Must requirement hoặc hard constraint không đạt là điều kiện loại trừ. Điểm tổng không được bù cho data loss, downtime vượt ngưỡng hoặc thiếu đường rollback.

**Câu 3.** Traffic weight 10% có đồng nghĩa candidate dùng 10% resource không?

*Gợi ý trả lời:* Không. Instance tối thiểu, connection pool, request mix, concurrency, duration và sticky session làm resource share khác traffic share.

**Câu 4.** Khi nào rollback route không đủ?

*Gợi ý trả lời:* Khi candidate đã ghi dữ liệu, phát event, thay cache/session hoặc tạo side effect mà version cũ không hiểu hoặc không thể đảo ngược.

**Câu 5.** Vì sao cần kiểm tra producer/consumer compatibility trước khi bật event mới?

*Gợi ý trả lời:* Producer mới có thể phát field/enum/semantics mà consumer cũ không xử lý an toàn; lỗi có thể tích lũy trong queue hoặc tạo dữ liệu sai.

**Câu 6.** Health gate nên dùng metric tổng hay metric theo version?

*Gợi ý trả lời:* Cần metric theo version để không che regression của candidate. Metric tổng vẫn hữu ích để xem tác động toàn dịch vụ và SLO.

**Câu 7.** Điều gì phải xảy ra trước khi contract schema cũ?

*Gợi ý trả lời:* Không còn consumer/connection/job cũ, backfill và invariant đạt, rollback window đã đóng và data owner phê duyệt.

**Câu 8.** Làm sao phân biệt measured result với assumption trong dossier?

*Gợi ý trả lời:* Gắn nguồn, timestamp, phương pháp đo và run ID cho số đo; đánh dấu estimate/assumption, nêu cách kiểm chứng và không trình bày như kết quả thực nghiệm.

## Kết luận

Một hồ sơ lựa chọn chiến lược triển khai tốt bắt đầu từ yêu cầu đo được và topology thực tế. Nó so sánh Recreate, Rolling Update, Blue-Green và Canary trên cùng workload, tính đến downtime, peak resource, blast radius, routing, mixed-version compatibility, observability và khả năng phục hồi dữ liệu.

Capstone yêu cầu người học đưa ra một quyết định có điều kiện, không áp dụng một chiến lược như công thức chung. Hãy pin artifact và cấu hình, kiểm tra schema/event/cache/session, xác định health gate và minimum sample, diễn tập pause/rollback/forward recovery, rồi lưu evidence theo release ID. Quyết định chỉ có thể được phê duyệt khi các điều kiện bắt buộc đạt và reviewer có thể tái hiện hoặc kiểm chứng các luận điểm quan trọng.

