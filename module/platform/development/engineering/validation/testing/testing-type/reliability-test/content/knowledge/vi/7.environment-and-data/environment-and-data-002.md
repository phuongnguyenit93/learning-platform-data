# Giữ tương đồng về phiên bản, cấu hình và topology cần kiểm chứng

Một bài kiểm thử độ tin cậy có thể đạt trong môi trường thử nghiệm nhưng thất bại khi triển khai thật vì hai môi trường khác nhau ở những chi tiết quyết định hành vi: phiên bản database, giới hạn connection pool, feature flag, số replica, cách định tuyến traffic hoặc phân bố dữ liệu. Khi đó, kết quả test chỉ chứng minh hệ thống hoạt động trong môi trường đã thử, chưa chứng minh nó chịu được điều kiện production.

**Environment fidelity** là mức độ môi trường kiểm thử phản ánh đúng các đặc tính có ảnh hưởng đến giả thuyết cần kiểm chứng. Mục tiêu không phải sao chép mọi chi tiết production một cách máy móc. Nhóm cần xác định đặc tính nào ảnh hưởng đến failure mode, SLI/SLO, tính nhất quán dữ liệu và khả năng phục hồi; sau đó giữ tương đồng ở các đặc tính đó hoặc ghi rõ giới hạn nếu không thể tái tạo.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, độ tương đồng môi trường là nền tảng để kiểm tra lỗi dependency, quá tải, chạy dài hạn, fault injection, failover và khôi phục theo RTO/RPO. Bài học này tập trung vào phiên bản phần mềm, cấu hình, topology và dữ liệu cần được ghi nhận, so sánh và xác minh trước khi tin vào kết quả.

## 1. Vì sao môi trường thử nghiệm cần tương đồng

Mỗi môi trường có thể tạo ra hành vi khác nhau dù chạy cùng mã nguồn. Ví dụ:

- Database ở production có ba replica và quorum, trong khi môi trường test chỉ có một node. Test không thể chứng minh failover hoặc hành vi khi mất một failure domain.
- Production dùng phiên bản message broker mới hơn, có semantics hoặc mặc định khác về retry, persistence và consumer group.
- Connection pool ở test lớn hơn production nên test không phát hiện tình trạng cạn connection khi tải tăng.
- Production bật một feature flag thay đổi đường xử lý, nhưng test dùng cấu hình mặc định khác.
- Dữ liệu test ít và phân bố đều, trong khi production có tenant rất lớn, hot key và lịch sử dữ liệu dài.
- Network latency giữa các vùng trong production không xuất hiện trong môi trường test chạy trên một máy.

Những sai khác này có thể làm kết quả quá lạc quan hoặc quá bi quan. Nếu test thất bại vì môi trường thử nghiệm yếu hơn nhiều so với mục tiêu, nhóm có thể kết luận sai về sản phẩm. Nếu test đạt vì môi trường dễ hơn production, nhóm có thể bỏ sót rủi ro thực tế.

Một kết luận test luôn gắn với điều kiện đã chạy: phiên bản, cấu hình, topology, dependency, dữ liệu, tải và cách quan sát. Vì vậy, báo cáo không chỉ lưu kết quả PASS/FAIL mà phải lưu được môi trường đã tạo ra kết quả đó.

## 2. Xác định những đặc tính cần tương đồng

Không phải mọi khác biệt đều quan trọng như nhau. Bắt đầu từ failure mode và giả thuyết, sau đó lập danh sách các đặc tính có thể làm thay đổi kết quả.

| Nhóm | Đặc tính cần ghi nhận | Rủi ro nếu khác biệt |
|---|---|---|
| Ứng dụng | Version, build ID, commit, image digest, runtime và thư viện | Khác logic, lỗi runtime hoặc hành vi thư viện |
| Cấu hình ứng dụng | Timeout, retry, pool size, queue limit, circuit breaker, cache TTL | Thay đổi ngưỡng chịu tải và cách lan truyền lỗi |
| Feature và policy | Feature flag, routing rule, rate limit, auth policy | Test đi qua nhánh xử lý khác production |
| Hạ tầng | CPU, memory, disk, network, container/VM limit, autoscaling | Khác capacity, contention và hành vi khi cạn tài nguyên |
| Topology | Số node/replica, zone, quorum, leader election, load balancer | Không tái hiện được failover, split-brain hoặc failure domain |
| Dependency | Version, endpoint class, protocol, quota, timeout và semantics | Khác hành vi bên ngoài hoặc lỗi tương tác |
| Dữ liệu | Kích thước, phân bố, độ lệch, lịch sử, quan hệ và tốc độ thay đổi | Không tạo được tải truy vấn, contention hoặc lỗi dữ liệu đại diện |
| Quan sát | Agent/collector, sampling, dashboard, alert và đồng bộ thời gian | Không đo được cùng tín hiệu hoặc bỏ sót failure |

Hãy ưu tiên tương đồng cho các đặc tính có quan hệ trực tiếp với giả thuyết. Nếu đang kiểm tra connection exhaustion, pool size, giới hạn file descriptor, số worker và tải đến là các yếu tố quan trọng. Nếu kiểm tra failover, topology, quorum, replication mode và routing là bắt buộc. Nếu kiểm tra độ bền dữ liệu, version database, transaction settings, write acknowledgment và cơ chế backup/restore cần được so sánh.

## 3. So sánh theo mức rủi ro thay vì đòi hỏi hai môi trường giống hệt

Có thể phân loại đặc tính thành ba nhóm:

- **Bắt buộc tương đồng:** khác biệt có thể làm thay đổi trực tiếp kết luận. Ví dụ, số replica và quorum trong bài test failover; transaction isolation trong bài test tính nhất quán; timeout và retry budget trong bài test lỗi dependency.
- **Có thể thay thế có kiểm soát:** không thể dùng hạ tầng production nhưng có thể mô phỏng đặc tính tương đương. Ví dụ, dùng network emulator để tạo latency/packet loss hoặc dùng service giả lập có contract và giới hạn đã xác minh.
- **Khác biệt được chấp nhận:** không ảnh hưởng đến giả thuyết cụ thể, nhưng phải được ghi lại. Ví dụ, hostname khác hoặc số lượng dữ liệu lịch sử nhỏ hơn trong một test chỉ kiểm tra logic retry, miễn là khác biệt đó không tác động đến đường thực thi.

| Mục tiêu test | Đặc tính bắt buộc tương đồng hoặc mô phỏng | Khác biệt có thể chấp nhận nếu được ghi rõ |
|---|---|---|
| Retry và timeout | Timeout từng hop, deadline, retry budget, latency dependency | Tên miền và địa chỉ endpoint |
| Capacity/overload | CPU/memory limit, worker/pool, queue, tải đến, dữ liệu có phân bố tương đương | Quy mô cụm nhỏ hơn nếu vẫn tái hiện đúng điểm nghẽn được kiểm tra |
| Failover | Số node, failure domain, quorum, routing, replication và quyền ghi | Nhà cung cấp hạ tầng khác nếu semantics và failure behavior đã được xác minh |
| Soak test | Version/runtime, tài nguyên giới hạn, lịch batch/backup, tốc độ tích lũy dữ liệu | Thời lượng rút gọn chỉ khi không tuyên bố đã kiểm tra chu kỳ dài hơn |
| Data consistency | Database version/settings, replication mode, transaction boundary, dữ liệu và nguồn chuẩn | Giá trị dữ liệu đã ẩn danh nhưng giữ cấu trúc và phân bố cần thiết |
| Backup/restore | Công cụ, định dạng backup, encryption, thứ tự phụ thuộc và quy trình phục hồi | Storage backend thay thế nếu đã xác minh cùng hành vi cần kiểm tra |

Một môi trường nhỏ hơn có thể hữu ích cho test component hoặc contract, nhưng không tự động phù hợp để kết luận về capacity hay failover. Kết luận phải nêu rõ phần nào đã được kiểm chứng và phần nào chưa.

## 4. Khóa phiên bản phần mềm và dependency

Chỉ ghi nhãn như `latest` hoặc `v2` là chưa đủ để tái tạo một lần chạy. Nên lưu version cụ thể và định danh artifact bất biến:

- Commit hoặc release ID của ứng dụng.
- Image digest hoặc checksum của artifact được triển khai.
- Phiên bản runtime, hệ điều hành nền, thư viện quan trọng và agent quan sát.
- Phiên bản database, broker, cache, proxy, service mesh và công cụ migration.
- Phiên bản schema/API/event contract của dependency.
- Phiên bản load generator và fault injector nếu kết quả phụ thuộc vào chúng.

Nếu production và test dùng cùng tag image nhưng tag có thể bị ghi đè, chưa chắc hai bên chạy cùng artifact. Image digest hoặc checksum giúp xác nhận nội dung thực tế. Khi test một bản nâng cấp database hoặc broker, cần ghi cả phiên bản trước/sau và cấu hình migration, bởi thay đổi mặc định có thể ảnh hưởng đến durability, replication hoặc timeout.

Dependency bên ngoài có thể thay đổi mà nhóm không kiểm soát. Trong trường hợp đó, ghi endpoint class, API version, contract, quota/rate limit, vùng kết nối và thời điểm kiểm tra. Nếu dùng sandbox hoặc stub, phải mô tả giới hạn so với nhà cung cấp thật; test sandbox không chứng minh được capacity hay failure behavior của production provider.

## 5. Kiểm soát cấu hình và phát hiện configuration drift

Configuration drift là tình trạng cấu hình thực tế lệch khỏi cấu hình dự kiến hoặc giữa các môi trường. Sai khác có thể đến từ thay đổi thủ công, biến môi trường, secret reference, feature flag, default mới sau nâng cấp hoặc một lần triển khai không đồng bộ.

Các cấu hình cần quan tâm trong reliability testing:

- Timeout, deadline propagation, retry count, backoff, jitter và retry budget.
- Connection pool, thread/worker pool, queue capacity, rate limit và concurrency limit.
- Circuit breaker threshold, open duration, half-open probe và fallback policy.
- Cache TTL, eviction, replication lag threshold và consistency mode.
- Autoscaling target, minimum/maximum replicas, health check và termination grace period.
- Database durability, transaction isolation, replication acknowledgment và backup schedule.
- Feature flag, routing, traffic split, authentication và authorization policy.

Nên quản lý cấu hình bằng source có version, chẳng hạn Infrastructure as Code hoặc configuration repository. Mỗi lần chạy test cần lưu snapshot cấu hình đã áp dụng, không chỉ lưu file mong muốn. Nếu có giá trị bí mật, chỉ lưu tên tham chiếu, version hoặc fingerprint phù hợp; không đưa password, token hay private key vào báo cáo hoặc artifact test.

Một quy trình kiểm soát drift có thể gồm:

1. Tạo baseline cấu hình được phê duyệt cho môi trường mục tiêu.
2. Thu thập cấu hình thực tế sau khi triển khai, bao gồm giá trị mặc định đã resolve.
3. So sánh theo các trường có ảnh hưởng đến failure mode; phân loại khác biệt bắt buộc, có thể mô phỏng và được chấp nhận.
4. Chặn hoặc đánh dấu test không hợp lệ nếu trường bắt buộc lệch baseline.
5. Lưu diff, người/tiến trình tạo thay đổi và thời điểm áp dụng.

Không nên so sánh secret value trực tiếp. Hãy xác minh secret reference, version và quyền truy cập; kiểm tra rằng secret có thể được nạp đúng mà không ghi giá trị nhạy cảm ra log.

## 6. Xác minh topology và failure domain

Topology mô tả cách các thành phần được triển khai và kết nối: node, replica, zone, region, load balancer, quorum, routing và đường mạng. Với reliability test, topology quyết định lỗi nào có thể được tái hiện.

Ví dụ, muốn kiểm tra failover database thì cần biết:

- Có bao nhiêu node, node nào là primary và replica?
- Replica đồng bộ hay bất đồng bộ; write acknowledgment yêu cầu bao nhiêu replica?
- Cơ chế phát hiện primary lỗi và bầu leader là gì?
- Quorum được hình thành như thế nào khi mất một node hoặc một zone?
- Fencing hoặc cơ chế nào ngăn primary cũ tiếp tục ghi?
- Load balancer hoặc client cập nhật route trong bao lâu?
- Replica mới có đủ capacity để nhận tải không?

```mermaid
flowchart TD
    C[Client / Service] --> LB[Load Balancer]
    LB --> P[Primary - Zone A]
    P --> R1[Replica - Zone B]
    P --> R2[Replica - Zone C]
    P --> L[(Replication / quorum state)]
    R1 --> L
    R2 --> L
```

Sơ đồ chỉ là ví dụ minh họa một topology nhiều failure domain. Mỗi hệ thống có thể dùng replication và quorum khác nhau. Nếu môi trường test chỉ có một database node, có thể kiểm tra restart và recovery cục bộ nhưng không thể kết luận failover đa node đã đạt.

Topology cần bao gồm cả dependency dùng chung. Hai service chạy ở hai zone vẫn có thể cùng phụ thuộc vào một broker hoặc DNS resolver duy nhất. Nếu thành phần dùng chung đó hỏng, failure có thể ảnh hưởng cả hai zone. Hãy xác định single point of failure và kiểm tra đường phụ thuộc gián tiếp.

## 7. Dữ liệu thử nghiệm phải đại diện cho rủi ro

Môi trường có topology tương đồng nhưng dữ liệu quá nhỏ hoặc quá sạch vẫn có thể tạo kết quả sai lệch. Dữ liệu cần phản ánh các đặc tính làm thay đổi tải, query plan, contention và consistency:

- **Quy mô:** số bản ghi, dung lượng index, kích thước object, số event và lịch sử lưu trữ.
- **Phân bố:** tenant lớn/nhỏ, hot key, giá trị phổ biến, dữ liệu lệch và tỷ lệ null/optional.
- **Quan hệ:** foreign key, tham chiếu chéo, thứ tự event và ràng buộc nghiệp vụ.
- **Thời gian:** dữ liệu mới/cũ, burst theo giờ, batch, retention, TTL và tốc độ phát sinh.
- **Trạng thái:** bản ghi đang xử lý, giao dịch pending, retry, dead-letter và dữ liệu cần đối soát.
- **Kích thước payload:** bản ghi nhỏ/lớn, file lớn, event có nhiều thuộc tính và trường tùy chọn.

Không nhất thiết sao chép toàn bộ dữ liệu production. Có thể tạo dữ liệu tổng hợp hoặc ẩn danh, nhưng cần giữ những phân bố và quan hệ có ảnh hưởng đến giả thuyết. Việc ẩn danh phải tránh tái nhận dạng; không đưa thông tin cá nhân hoặc dữ liệu nhạy cảm thật vào môi trường test nếu không có cơ chế được phê duyệt.

Với dữ liệu tổng hợp, kiểm tra rằng generator tạo đúng cardinality, skew, quan hệ và chuỗi thời gian mong muốn. Một tập dữ liệu ngẫu nhiên đều có thể bỏ sót hot partition hoặc tenant chiếm phần lớn lưu lượng. Ghi seed và tham số generator để có thể tái tạo tập dữ liệu.

## 8. Kiểm tra backup, restore và khả năng tái lập dữ liệu

RTO/RPO chỉ có ý nghĩa khi môi trường kiểm thử có thể tái hiện đường phục hồi và xác minh trạng thái dữ liệu. Cần ghi nhận:

- Công cụ và định dạng backup, encryption, retention và vị trí lưu.
- Điểm thời gian của full/incremental backup và transaction log.
- Phụ thuộc giữa database, object storage, event log và cấu hình ứng dụng.
- Thứ tự phục hồi, cách dựng lại replica và cách xác định điểm dữ liệu nhất quán.
- Quy trình đối soát các ghi đã ACK, event đã phát và giao dịch nghiệp vụ.

Một bài restore test không hoàn tất khi database chỉ khởi động được. Cần chạy truy vấn kiểm tra, xác minh quan hệ dữ liệu, kiểm tra quyền truy cập, đối soát số lượng và khóa nghiệp vụ, rồi chạy hành trình đại diện. Với hệ thống bất đồng bộ, cần xác minh queue được xử lý đúng, không bỏ sót và không tạo giao dịch trùng.

RTO đo thời gian để dịch vụ trở lại mức hoạt động được chấp nhận theo SLI/SLO đã định. RPO đo giới hạn mất dữ liệu có thể chấp nhận, thường bằng khoảng thời gian dữ liệu có thể bị mất. Test cần xác định điểm bắt đầu, điểm service restore, điểm dữ liệu nhất quán cuối cùng và các thao tác đã xác nhận trước sự cố.

Nếu môi trường test dùng storage hoặc backup backend khác production, phải nêu rõ khác biệt. Test đó có thể chứng minh quy trình logic phục hồi, nhưng chưa chắc chứng minh được thời gian hoặc durability của backend production.

## 9. Quy trình chuẩn bị và xác minh môi trường trước khi test

Một checklist thực hành có thể đi theo các bước:

1. **Xác định giả thuyết:** nêu failure mode, hành trình, SLI/SLO, invariant và mục tiêu RTO/RPO cần kiểm chứng.
2. **Lập ma trận tương đồng:** liệt kê version, cấu hình, topology, dependency, tài nguyên, dữ liệu và quan sát; đánh dấu trường bắt buộc.
3. **Triển khai artifact bất biến:** dùng đúng build/image digest đã chọn và ghi version của dependency liên quan.
4. **Áp dụng cấu hình có version:** nạp cấu hình từ nguồn kiểm soát, resolve default và thu snapshot thực tế; kiểm tra drift.
5. **Xác minh topology:** kiểm tra node/replica, zone, quorum, routing, network path và failure domain.
6. **Chuẩn bị dữ liệu:** tạo hoặc nạp dữ liệu đại diện, xác minh phân bố, quan hệ, tính hợp lệ và khả năng đối soát.
7. **Kiểm tra hệ thống quan sát:** xác minh metric, log, trace, alert, collector heartbeat và đồng bộ thời gian.
8. **Chạy smoke/health check:** xác nhận các thành phần sẵn sàng trước khi tạo tải hoặc tiêm fault.
9. **Đóng băng manifest lần chạy:** lưu mọi định danh và tham số để kết quả có thể tái lập.
10. **Đánh giá sai khác:** nếu một đặc tính bắt buộc không đạt, sửa môi trường hoặc hạ phạm vi kết luận; không coi test là bằng chứng cho điều kiện chưa được tái tạo.

## 10. Mẫu manifest môi trường cho reliability test

Mẫu sau minh họa cách ghi nhận những yếu tố cần so sánh. Các giá trị phải thay theo hệ thống và mục tiêu test cụ thể.

```yaml
environment_manifest:
  run_id: reliability-run-001
  target_profile: production-relevant
  application:
    version: approved-release
    image_digest: sha256:approved-digest
    runtime: approved-runtime-version
  configuration:
    source_revision: config-revision
    timeout_profile: approved-timeout-profile
    retry_policy: approved-retry-policy
    feature_flags_revision: flags-revision
    secret_references:
      - name: database-credential
        version: approved-secret-version
  topology:
    application_replicas: approved-count
    database_nodes: approved-count
    failure_domains: approved-zone-layout
    replication_mode: approved-mode
    routing_profile: approved-routing
  dependencies:
    - name: message-broker
      version: approved-version
      contract: approved-contract-version
  data_profile:
    generator_version: approved-generator
    seed: reproducible-seed
    record_count: representative-volume
    tenant_skew: representative-distribution
  observability:
    collector_version: approved-version
    trace_sampling_policy: approved-policy
    time_sync_verified: true
  deviations:
    - item: external-payment-provider
      test_representation: sandbox
      impact_on_conclusion: provider-capacity-not-validated
```

Manifest nên được lưu cùng kết quả test. Không đưa secret value, token hoặc thông tin cá nhân vào manifest. Những trường placeholder phải được thay bằng giá trị thực tế đã xác minh trước khi dùng làm bằng chứng.

## 11. Ví dụ thực hành: môi trường test không tái hiện được failover

Giả sử nhóm chạy thử nghiệm database failover. Production có ba database node trải trên ba zone, replication bất đồng bộ, cơ chế bầu primary và fencing để ngăn node cũ tiếp tục ghi. Môi trường test chỉ có một node database và một volume lưu trữ.

Khi nhóm dừng database trong test, service khởi động lại sau đó và mọi request hoạt động bình thường. Kết quả này chứng minh được quy trình restart và kết nối lại ở môi trường một node. Nó không chứng minh được:

- Leader election khi primary mất kết nối.
- Hành vi quorum khi mất một zone.
- Fencing và ngăn split-brain.
- Replication lag và điểm dữ liệu phục hồi.
- Routing traffic sang replica và capacity sau failover.
- RTO/RPO của topology production.

Để kiểm chứng failover, cần dựng topology test có số node và failure domain đủ đại diện hoặc dùng môi trường chuyên biệt có semantics tương đương đã xác minh. Sau đó chạy tải tạo đơn, tiêm lỗi vào primary, ghi timeline failover, đối chiếu các thao tác đã ACK, xác minh quyền ghi duy nhất, kiểm tra queue/replica catch-up và đo thời gian hành trình trở lại SLO.

Nếu không thể dựng topology tương đương, báo cáo phải giới hạn kết luận ở restart/reconnect. Không được ghi “failover production đã đạt” chỉ từ kết quả của môi trường một node.

## 12. Đánh giá kết quả và quản lý sai khác

Trước khi kết luận, phân loại mỗi sai khác:

| Sai khác | Cách xử lý |
|---|---|
| Version ứng dụng khác build mục tiêu | Dừng hoặc triển khai đúng artifact; không gộp kết quả vào cùng baseline |
| Timeout/retry/pool lệch cấu hình bắt buộc | Đồng bộ cấu hình và chạy lại; nếu không, hạ phạm vi kết luận |
| Thiếu replica hoặc failure domain | Không dùng kết quả để khẳng định failover/quorum; bổ sung topology |
| Dependency ngoài được sandbox hóa | Ghi giới hạn về quota, latency, availability và hành vi provider chưa được kiểm chứng |
| Dữ liệu test quá nhỏ hoặc không có skew | Bổ sung dữ liệu đại diện trước khi kết luận về capacity hoặc query performance |
| Collector hoặc trace sampling khác | Xác minh độ bao phủ đo; kết quả có thể INCONCLUSIVE nếu thiếu bằng chứng cần thiết |
| Khác biệt không liên quan giả thuyết | Ghi lại lý do chấp nhận và giữ nguyên trong manifest |

Một sai khác không nhất thiết làm toàn bộ test vô giá trị. Nó làm giới hạn những kết luận có thể rút ra. Ví dụ, test có thể hợp lệ để xác minh retry logic dù dùng database giả lập, nhưng không đủ để chứng minh database failover. Báo cáo phải nối từng kết luận với đặc tính môi trường đã thực sự được kiểm chứng.

## 13. Những sai lầm thường gặp

- **Chỉ so sánh version ứng dụng.** Runtime, database, broker, proxy và agent quan sát cũng có thể làm thay đổi hành vi.
- **Dùng cấu hình mong muốn thay cho cấu hình thực tế.** Giá trị mặc định, biến môi trường và feature flag có thể làm môi trường chạy khác manifest.
- **Coi cùng số node là cùng topology.** Zone, quorum, replication mode, routing và failure domain mới quyết định nhiều hành vi failover.
- **Dùng dữ liệu ít và sạch.** Không tái hiện hot key, tenant lớn, queue backlog, index và lịch sử dữ liệu thực tế.
- **Copy dữ liệu production nguyên trạng.** Có thể làm lộ dữ liệu nhạy cảm; cần dữ liệu tổng hợp hoặc ẩn danh có kiểm soát.
- **Dùng sandbox để kết luận về provider thật.** Sandbox không đại diện cho capacity, quota hoặc availability production nếu chưa xác minh.
- **Không ghi sai khác.** Người đọc không thể biết kết quả bao phủ môi trường nào và phần nào còn rủi ro.
- **Coi database khởi động lại là phục hồi hoàn tất.** Cần kiểm tra dữ liệu, quyền ghi, queue, replica và hành trình người dùng.

Một kết quả reliability test chỉ đáng tin trong phạm vi môi trường mà nó đã kiểm chứng. Giữ tương đồng có chủ đích về version, cấu hình, topology, dependency và dữ liệu giúp giảm khoảng cách giữa test và production. Khi không thể tái tạo một đặc tính, hãy ghi rõ sai khác và giới hạn kết luận. Cách làm này giúp nhóm biết test đã chứng minh điều gì, còn rủi ro nào chưa được kiểm tra và cần bổ sung bằng chứng nào trước khi dựa vào kết quả để phát hành.
