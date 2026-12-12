# Đánh giá thời gian phản hồi, độ ổn định và chi phí bảo trì

Contract testing giúp nhóm phát hiện sớm thay đổi phá vỡ tích hợp giữa consumer và provider. Tuy nhiên, một chương trình contract testing chỉ tạo ra giá trị vận hành khi nó cung cấp phản hồi đủ nhanh, chạy ổn định và có chi phí duy trì hợp lý. Nếu provider verification mất hàng chục phút, thường xuyên flaky hoặc cần nhiều công sức cập nhật contract, nhóm có thể bỏ qua test, tắt gate hoặc không còn tin vào kết quả.

Đánh giá chương trình contract testing cần nhìn đồng thời ba trục:

1. **Thời gian phản hồi:** mất bao lâu từ lúc có thay đổi đến lúc nhóm nhận được kết quả có thể hành động; bao gồm thời gian chạy consumer tests, provider verification, truy vấn Broker và CI queue.
2. **Độ ổn định:** kết quả có lặp lại được không, tỷ lệ flaky/failure giả là bao nhiêu, bằng chứng có gắn đúng contract và application version không, các dependency như Pact Broker/repository có sẵn sàng không.
3. **Chi phí bảo trì:** tổng công sức để viết, review, cập nhật, chạy, debug, nâng cấp và vận hành hệ thống contract testing; gồm cả chi phí hạ tầng và chi phí do feedback chậm.

Ba trục này có quan hệ với nhau. Tăng parallelism có thể giảm thời gian nhưng tăng CPU, memory và độ cạnh tranh dữ liệu test. Thêm nhiều interaction có thể tăng độ bao phủ nhưng cũng tăng chi phí bảo trì. Một gate nghiêm ngặt có thể ngăn release không tương thích nhưng nếu false failure quá cao, nhóm sẽ tìm cách bypass. Mục tiêu là thiết kế một hệ thống đủ nhanh và đáng tin để nhóm duy trì lâu dài.

Bài thuộc chương **Vận hành và quản trị** của module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Nội dung tập trung vào đo lường, scorecard, SLO nội bộ, phân tích xu hướng, chi phí sở hữu, quản trị exception và ví dụ cải tiến CI/CD. Các ngưỡng số trong ví dụ chỉ minh họa cách thiết lập mục tiêu; mỗi nhóm phải chọn ngưỡng dựa trên baseline, rủi ro và kiến trúc thực tế.

## 1. Xác định đúng đối tượng đang đo

Cụm từ “thời gian phản hồi” có thể chỉ nhiều đại lượng. Cần đặt tên rõ trước khi thu thập số liệu.

| Đại lượng | Định nghĩa | Dùng để đánh giá |
|---|---|---|
| Contract test duration | Thời gian thực thi test process/task | Chi phí chạy test |
| Pipeline feedback time | Từ commit/PR đến kết quả contract gate | Tốc độ phản hồi cho developer |
| Broker query latency | Thời gian lấy Pact/verification data từ Broker | Sức khỏe dependency và selection |
| Provider verification duration | Thời gian chạy các interactions trên provider | Hiệu quả provider test harness |
| Consumer test duration | Thời gian chạy consumer Pact/SCC stub tests | Tốc độ kiểm tra client |
| Production API latency | Thời gian API thực tế phản hồi khi phục vụ request | Hiệu năng dịch vụ production |
| Broker service latency | Thời gian Pact Broker trả lời request | Hiệu năng control-plane service |

Không dùng thời gian provider verification để kết luận API production nhanh hay chậm. Contract verification thường gửi một số request có kiểm soát, không tạo tải đủ để đo capacity hoặc latency distribution của production. Nếu cần đánh giá p95/p99 của endpoint, phải dùng performance/load testing với workload và môi trường phù hợp.

### 1.1. Phân biệt thời gian chạy với thời gian chờ

Một pipeline có thể có test thực thi chỉ mất 90 giây nhưng developer chờ 12 phút vì:
- CI runner đang xếp hàng.
- Dependency/artifact phải tải lại.
- Docker image pull chậm.
- Pact Broker hoặc repository phản hồi chậm.
- Build trước đó chiếm worker.
- Retry tự động làm tăng elapsed time.

Vì vậy, đo cả **execution time** và **end-to-end feedback time**. Tối ưu test code không giải quyết được queue time; tăng runner capacity không sửa được test suite chậm do setup lặp lại.

## 2. Xây dựng bộ chỉ số thời gian phản hồi

Bộ chỉ số tối thiểu nên có:

- p50, p90 và p95 pipeline feedback time.
- p50 và p95 consumer contract test duration.
- p50 và p95 provider verification duration.
- Thời gian setup/teardown broker, database hoặc container.
- CI queue time.
- Broker query/download latency.
- Tỷ lệ job vượt ngưỡng thời gian.
- Thời gian từ failure đầu tiên đến khi có chẩn đoán có thể hành động.

Trung bình (mean) có ích để tính chi phí tổng, nhưng có thể che khuất một số ít run rất chậm. p95 cho biết phần lớn các run nằm dưới một mốc cụ thể nhưng vẫn phản ánh tail latency. Theo dõi cả phân vị và xu hướng theo ngày/tuần.

### 2.1. Tính pipeline feedback time

Có thể mô hình hóa:

```text
Feedback time =
    CI queue time
  + dependency/setup time
  + contract test execution
  + report/publication time
  + result notification delay
```

Ví dụ minh họa:

| Thành phần | Thời gian |
|---|---:|
| CI queue | 2 phút 10 giây |
| Dependency và container setup | 1 phút 35 giây |
| Consumer tests | 55 giây |
| Provider verification | 2 phút 40 giây |
| Publish/report | 25 giây |
| **Tổng** | **7 phút 45 giây** |

Nếu mục tiêu là feedback trong 6 phút, tối ưu 20 giây ở publish/report không đủ. Phần queue và setup chiếm tỷ trọng lớn hơn. Đo từng phần giúp chọn đúng điểm đầu tư.

### 2.2. Dùng phân vị thay vì chỉ mean

Giả sử một tuần có 100 PR runs:

| Chỉ số | Giá trị giả định |
|---|---:|
| p50 | 4,2 phút |
| p90 | 7,8 phút |
| p95 | 10,5 phút |
| p99 | 18 phút |
| Mean | 5,1 phút |

Mean 5,1 phút có thể trông đạt mục tiêu 6 phút, nhưng 10% run chậm hơn 7,8 phút. Nhóm nên tìm nguyên nhân ở tail: runner saturation, image pulls, Broker retry hoặc một số provider suites có fixture nặng.

## 3. Đo độ ổn định và tính tái lập

Một test đáng tin phải cho kết quả giống nhau khi:
- Cùng commit.
- Cùng contract revision.
- Cùng provider build.
- Cùng configuration.
- Cùng dependency/image versions.
- Cùng dữ liệu đầu vào hoặc provider state tương đương.

Độ ổn định không đồng nghĩa với “tỷ lệ pass cao”. Một test luôn pass vì không chạy interaction nào là test vô dụng. Một test fail chính xác khi provider phá contract là hành vi mong muốn. Cần tách failure thật, infrastructure failure và flaky failure.

### 3.1. Phân loại kết quả

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Contract mismatch | Provider/consumer không đáp ứng contract | Điều tra implementation hoặc contract change |
| Test setup failure | Provider state, Spring context, test fixture lỗi | Sửa test harness |
| Infrastructure failure | Broker, repository, Docker, network không sẵn sàng | Điều tra dependency/runtime |
| Flaky failure | Cùng inputs nhưng kết quả thay đổi không ổn định | Tìm race, shared state, timing |
| Zero interactions/tests | Không có behavior thực sự được verify | Chặn false green, sửa discovery/selection |
| Stale evidence | Kết quả gắn với contract/provider version khác | Sửa versioning/provenance |
| Expected pending failure | Pact mới đang trong policy pending/WIP | Theo dõi policy, không coi là pass của provider |

Một dashboard chỉ có số pass/fail không đủ để quản trị. Hãy lưu category và root cause để biết nhóm đang mất thời gian vào incompatibility thật hay vào môi trường test.

### 3.2. Tỷ lệ flaky

Một cách định nghĩa:

```text
Flake rate =
  flaky runs / eligible test runs × 100%
```

Chỉ tính flaky khi cùng revision/configuration được chạy lại và kết quả thay đổi mà không có code/contract change giải thích. Đừng tự động phân loại mọi failure biến mất sau retry là flaky; lần đầu có thể là infrastructure outage thật hoặc race condition có thể tái hiện.

Ví dụ: 12 lần retry xác nhận có 3 failure không tái hiện được trên cùng commit trong 600 runs:

```text
Flake rate = 3 / 600 × 100% = 0.5%
```

Đây chỉ là ví dụ tính toán. Mục tiêu chấp nhận được phải dựa vào mức độ critical của gate; một deployment gate quan trọng có thể cần tolerance thấp hơn một suite advisory.

## 4. Đo độ ổn định của Pact Broker và artifact repositories

Contract pipeline phụ thuộc vào các control-plane services:
- Pact Broker để truy vấn Pact, consumer versions, branches, deployments và verification records.
- Maven/Ivy repository để tải SCC stub artifacts.
- CI artifact store để giữ test reports và generated artifacts.
- Container registry để tải broker images cho Testcontainers nếu có transport integration tests.

Các chỉ số nên theo dõi:
- Availability và error rate.
- p50/p95 request latency.
- 401/403/404/5xx counts.
- Timeout/retry rate.
- Artifact resolution success rate.
- Thời gian tải artifact theo kích thước.
- Tỷ lệ verification publish thành công.
- Số lần provider verification không có Pact được chọn.

Không gộp Broker 404 do provider/selector không có Pact với HTTP 5xx của Broker. Một query hợp lệ trả về zero Pact có thể là selection/configuration issue; service outage là một vấn đề khác.

### 4.1. Availability và freshness là hai khía cạnh riêng

Broker có thể available nhưng dữ liệu không fresh vì consumer publish task bị skip. Ngược lại, consumer đã publish Pact mới nhưng provider selector không chọn branch/version đó. Theo dõi:
- Lần publish Pact thành công gần nhất theo consumer.
- Consumer version/branch được publish.
- Thời điểm provider verification gần nhất.
- Pact revision đã được verify.
- Provider build/version đã publish verification result.

Một Broker dashboard xanh không chứng minh contract pipeline đang dùng đúng Pact mới nhất hoặc đúng consumer versions đang deployed.

## 5. Đo chi phí bảo trì theo vòng đời

Chi phí contract testing không chỉ là thời gian viết một contract. Tổng chi phí sở hữu (TCO) nên gồm:

1. **Authoring:** viết interaction, provider state, message metadata và matchers.
2. **Review:** review thay đổi contract, đánh giá breaking change và consumer impact.
3. **Test harness:** duy trì base classes, fixtures, Spring context, broker/container setup.
4. **Execution:** CI runners, container compute, artifact storage và network.
5. **Debugging:** phân loại lỗi, tái hiện failure, sửa flaky tests.
6. **Broker/repository operations:** upgrades, credentials, backup, access control, availability.
7. **Version governance:** branch/tag/deployment metadata, retention và cleanup.
8. **Upgrade/compatibility:** Pact JVM, SCC, Spring Boot, JUnit, Testcontainers và broker versions.
9. **Onboarding:** tài liệu, template, support và đào tạo consumer/provider teams.
10. **Exception handling:** waivers, expiry, risk review và follow-up.

Một contract test chạy nhanh nhưng cần 30 phút thủ công để debug mỗi lần fail có thể đắt hơn test chạy lâu hơn một chút nhưng có diagnostics rõ.

### 5.1. Tính công sức bảo trì

Có thể ghi nhận person-hours theo nhóm công việc mỗi sprint/tháng:

| Nhóm | Ví dụ effort/tháng |
|---|---:|
| Viết/cập nhật contracts | 12 giờ |
| Sửa provider state/test harness | 8 giờ |
| Debug flaky/infrastructure | 10 giờ |
| Broker/repository operations | 4 giờ |
| Upgrade dependencies | 6 giờ |
| Review/governance/onboarding | 5 giờ |
| **Tổng** | **45 giờ** |

Các con số chỉ là ví dụ. Hãy dùng issue labels, time tracking hoặc incident records để có dữ liệu thực. Đừng chỉ đo số dòng DSL hoặc số Pact files; số lượng không phản ánh công sức hay chất lượng.

### 5.2. Chi phí CI

Một cách ước tính đơn giản:

```text
Monthly CI cost =
  total runner minutes × cost per runner minute
  + container compute
  + artifact storage/egress
  + Broker/repository operating cost
```

Ví dụ giả định:
- 1.200 contract pipeline runs/tháng.
- Mỗi run dùng 6 runner-minutes.
- Đơn giá nội bộ là 0,012 đơn vị tiền/runner-minute.

```text
1,200 × 6 × 0.012 = 86.4 units/month
```

Đây chỉ là mô hình minh họa. Nếu runner dùng chung, cần phân bổ chi phí theo team/project hoặc theo resource usage. Không cộng trùng container minutes đã nằm trong runner billing.

## 6. Scorecard ba trục

Một scorecard giúp so sánh theo thời gian mà không ép mọi chỉ số vào một con số duy nhất.

| Trục | Chỉ số chính | Câu hỏi quản trị |
|---|---|---|
| Response time | p50/p95 feedback time, queue time, execution time | Developer nhận feedback đủ sớm không? |
| Stability | Flake rate, infrastructure failure rate, zero-test count, evidence freshness | Có thể tin kết quả và tái hiện không? |
| Maintenance cost | Person-hours, CI cost, incident/debug time, upgrade effort | Nhóm có duy trì được khi số consumer/contracts tăng không? |

Đánh giá theo xu hướng:
- Cải thiện nếu p95 giảm mà flake rate không tăng.
- Cải thiện nếu false failures giảm mà contract mismatch detection không bị mất.
- Cải thiện nếu maintenance hours giảm nhưng consumer/provider coverage vẫn giữ.
- Cảnh báo nếu pass rate tăng đột ngột cùng lúc interaction count giảm về 0.
- Cảnh báo nếu CI nhanh hơn nhờ bỏ qua provider verification hoặc dùng stale stub.

### 6.1. Không tối ưu một chỉ số đơn lẻ

Ví dụ, giảm provider test time bằng cách chỉ chạy 10% interactions có thể làm feedback nhanh nhưng mất coverage. Tăng retry có thể làm pipeline xanh nhiều hơn nhưng kéo dài feedback và che flaky tests. Xóa các Pact cũ có thể giảm Broker query time nhưng bỏ sót consumer version đang deployed.

Mọi tối ưu phải kèm guardrail: số interaction thực chạy, consumer versions được chọn, evidence freshness và false-negative risk.

## 7. Thiết lập SLO nội bộ cho contract pipeline

SLO nội bộ là mục tiêu chất lượng của pipeline, không phải cam kết latency API production. Ví dụ nhóm có thể đặt:

| SLI | SLO minh họa | Phạm vi |
|---|---|---|
| PR feedback p95 | ≤ 8 phút | Consumer + provider contract checks |
| Provider verification completion | ≥ 99% eligible runs | Không tính approved maintenance window |
| Flaky failure rate | ≤ 0,5% | Cùng revision/configuration |
| Zero-interaction runs | 0 ngoài trường hợp được phê duyệt | Required provider verification |
| Pact publish success | ≥ 99,5% | Consumer CI publication |
| Verification evidence freshness | Mỗi provider build release có record phù hợp | Provider version/contract revision |
| Debuggable failures | ≥ 95% failures có category và run link | CI reporting |

Các con số là ví dụ để minh họa cách viết SLO. Trước khi đặt target, đo baseline trong vài tuần, xác định run population và loại trừ có kiểm soát các maintenance windows. Đừng đặt 100% availability cho một dependency mà nhóm không sở hữu nếu không có cách đo/đảm bảo tương ứng.

### 7.1. Error budget

Nếu SLO cho phép một tỷ lệ failure, error budget giúp nhóm quyết định khi nào nên đầu tư vào độ ổn định thay vì mở rộng coverage hoặc nâng cấp framework. Ví dụ, nếu 1% eligible runs có thể bị gián đoạn bởi infrastructure, nhóm có budget hữu hạn để xử lý outage. Khi budget cạn, tạm ưu tiên sửa reliability trước khi thêm nhiều contract features.

Không dùng error budget để hợp thức hóa provider contract mismatch. Incompatibility thật là tín hiệu sản phẩm cần xử lý, không phải infrastructure noise.

## 8. Tối ưu thời gian phản hồi mà không làm mất bằng chứng

Các hướng tối ưu:

### 8.1. Chạy đúng scope

- Consumer test chỉ resolve stub artifacts cần cho consumer module.
- Provider verification chọn đúng consumer versions theo deployment/release policy.
- Tách HTTP và message contracts nếu harness/setup khác nhau.
- Không tải toàn bộ Pact history khi chỉ cần một tập version đã xác định.
- Tránh chạy lại tất cả module khi contract không liên quan thay đổi.

Không thu hẹp selector đến mức bỏ consumer đang deployed. Scope phải dựa trên policy, không chỉ dựa trên tốc độ.

### 8.2. Cache dependency và container images

Cache Gradle/Maven dependencies và Docker images có thể giảm setup time. Cần:
- Cache theo dependency lockfiles/version.
- Không cache credential hoặc token.
- Pin image digest/tag.
- Tránh dùng cache stale để che artifact publication lỗi.
- Ghi resolved dependency/image version trong build log.

### 8.3. Parallelism có kiểm soát

Có thể chạy song song provider suites độc lập, nhưng phải cô lập:
- Database/schema/test tenant.
- Provider state.
- Stub ports.
- Broker topics/consumer groups.
- Output directories và report files.

Nếu hai interaction cùng sửa shared database hoặc dùng cùng topic/group, parallelism có thể tăng flaky rate. Đo cả thời gian và tỷ lệ flake sau thay đổi.

### 8.4. Giảm Spring context startup

Spring test context startup có thể chiếm phần đáng kể. Có thể:
- Tái sử dụng context khi cấu hình giống nhau.
- Tách test slice khi không cần toàn bộ application.
- Tránh tạo lại container cho từng method nếu suite có thể dùng container scope an toàn.
- Không chia sẻ context nếu state leakage gây flaky tests.

Đừng tối ưu startup bằng cách thay provider bean quan trọng bằng mock trong provider verification; khi đó test không còn xác minh implementation thực.

## 9. Cải thiện độ ổn định

Các nguồn flaky phổ biến:
- Shared mutable database/test data.
- Provider state setup không idempotent.
- Test phụ thuộc thứ tự.
- Async message delivery và timeout quá ngắn.
- Port cố định/xung đột.
- Container lifecycle không đồng bộ Spring context.
- Consumer/provider version thay đổi giữa các task.
- Selector dùng latest không deterministic.
- Broker/repository transient failures.
- Generated tests không được discover ổn định.

Cách cải thiện:
1. Pin dependency, image và artifact versions.
2. Dùng provider states cô lập, có setup/teardown.
3. Dùng dynamic ports.
4. Dùng bounded polling thay vì sleep cố định.
5. Gắn event/request IDs duy nhất.
6. Log selected Pact coordinates và interaction count.
7. Không publish verification khi zero interactions ngoài policy.
8. Retry có giới hạn và phân biệt infrastructure retry với test retry.
9. Lưu JUnit XML, Broker response summary và artifact digest.
10. Chạy lại cùng commit để xác định flake, không đổi code trong lần retry chẩn đoán.

### 9.1. Retry phải có giới hạn

Retry mọi failure cho tới khi xanh tạo ra false confidence và feedback time không đoán được. Retry chỉ phù hợp với lỗi transient được phân loại, có số lần tối đa và vẫn giữ kết quả lần đầu. Một provider contract mismatch xác định không nên retry như lỗi mạng.

### 9.2. Reproducibility record

Mỗi run nên lưu:
- Git commit/provider build.
- Consumer version/branch.
- Pact revision hoặc SCC contract revision.
- Resolved stub artifact coordinates/digest.
- Pact Broker URL/environment.
- Dependency versions.
- Container image tags/digests.
- Test selectors/configuration.
- JUnit report và run ID.

Những dữ liệu này giúp tái hiện run và phát hiện stale evidence.

## 10. Giảm chi phí bảo trì bằng contract design tốt

Một contract dễ bảo trì:
- Mô tả behavior consumer thực sự cần.
- Dùng matcher cho dữ liệu biến động nhưng giữ semantic invariants.
- Không khóa các field provider không cam kết.
- Có provider states rõ ràng và tái lập.
- Đặt tên interaction theo hành vi.
- Tránh trùng lặp interaction không cần thiết.
- Có owner consumer/provider.
- Có version/branch policy nhất quán.
- Có cách retire contract khi consumer không còn deployed.

Contract quá chặt làm mỗi thay đổi nội bộ gây nhiều sửa đổi. Contract quá rộng bỏ lọt breaking change. Review phải hỏi: field/header/status này có phải dependency thật của consumer không? Nếu có, contract cần bảo vệ; nếu không, tránh khóa vô ích.

### 10.1. Đo contract churn

Có thể theo dõi:
- Số lần sửa interaction mỗi tháng.
- Tỷ lệ thay đổi contract gây provider verification failure.
- Số consumer cần cập nhật vì một thay đổi.
- Số lần waiver/override.
- Số contract không có owner.
- Số Pact/versions cũ còn được giữ do consumer deployed.

Contract churn cao không luôn xấu; API có thể đang phát triển nhanh. Cần phân biệt thay đổi có chủ đích với sửa contract liên tục do model không ổn định hoặc matcher không phù hợp.

### 10.2. Retire contract có kiểm soát

Không xóa Pact chỉ vì nó cũ. Trước khi retire:
- Xác nhận consumer version không còn deployed/released theo môi trường cần hỗ trợ.
- Kiểm tra deployment records.
- Xác nhận provider release policy không còn cần contract đó.
- Giữ retention theo audit policy.
- Ghi nhận quyết định/owner.

Với SCC stub artifacts, áp dụng retention theo release/consumer dependency policy; không xóa version đang được consumer build hoặc môi trường triển khai sử dụng.

## 11. Chi phí của lỗi giả và bypass

Một contract gate có nhiều false failures sẽ tạo chi phí ngoài CI:
- Developer rerun nhiều lần.
- Team phải điều tra infrastructure thay vì code.
- PR bị giữ lâu.
- Người dùng mất niềm tin vào gate.
- Nhóm tạo exception hoặc bỏ test.
- Release risk tăng vì bypass trở thành thói quen.

Một false pass cũng tốn kém:
- Provider mismatch lọt tới integration environment.
- Consumer lỗi khi deploy.
- Hotfix/rollback và incident response.
- Mất thời gian xác định version/contract nào đã được kiểm tra.

Có thể theo dõi:
- Số bypass/waiver theo tháng.
- Thời gian từ first failure tới root cause.
- Tỷ lệ failure do infrastructure.
- Tỷ lệ test retry chuyển từ fail sang pass.
- Số incident có nguyên nhân contract drift.
- Chi phí remediation sau release.

Không đánh giá thành công chỉ bằng số lượng test pass. Một gate đáng tin là gate phân loại đúng và giữ evidence có thể truy vết.

## 12. Governance: owner, exception và thay đổi mục tiêu

Mỗi provider/contract family nên có:
- Provider owner.
- Consumer owner hoặc participant team.
- Contract source owner.
- CI pipeline owner.
- Broker/repository platform owner.
- Người chịu trách nhiệm SLO và review định kỳ.

### 12.1. Exception/waiver

Khi phải bỏ qua một verification failure, waiver cần có:
- Consumer/provider pair và contract version.
- Lý do cụ thể.
- Risk/impact được chấp nhận.
- Người phê duyệt.
- Ngày hết hạn.
- Work item khắc phục.
- Điều kiện gỡ waiver.

Không tạo waiver vô thời hạn hoặc dùng chung cho toàn provider. Waiver không nên biến thành cơ chế thường xuyên để né provider mismatch.

### 12.2. Review định kỳ

Mỗi tháng hoặc mỗi release cycle, xem:
- p95 feedback time có tăng không?
- Flake/infrastructure failure có vượt budget?
- Consumer versions nào không còn được deploy?
- Contract nào không có owner?
- Broker/repository có lỗi hoặc backlog?
- Dependency upgrades nào đang bị trì hoãn?
- CI cost tăng do số run, thời gian run hay container setup?
- Waivers nào sắp hết hạn?

Review phải dẫn tới hành động có owner và deadline, không chỉ cập nhật dashboard.

## 13. Ví dụ scorecard vận hành

Một nhóm có thể dùng scorecard giả định sau để minh họa:

| Chỉ số | Baseline | Mục tiêu | Kết quả tháng | Đánh giá |
|---|---:|---:|---:|---|
| PR feedback p95 | 11 phút | 8 phút | 7,5 phút | Đạt |
| Provider verification p95 | 6 phút | 4 phút | 4,8 phút | Cần cải thiện |
| Flake rate | 1,2% | ≤ 0,5% | 0,4% | Đạt |
| Broker publish success | 98,7% | ≥ 99,5% | 99,7% | Đạt |
| Zero-interaction runs | 2 | 0 | 0 | Đạt |
| Maintenance effort | 52 giờ/tháng | 40 giờ | 43 giờ | Gần đạt |
| CI cost | 100 units | 90 units | 92 units | Gần đạt |

Các số trên chỉ là ví dụ. Không nên dùng màu/điểm tổng để che nguyên nhân. Provider verification p95 chưa đạt cần điều tra suite nào chậm, số interactions, provider state setup và Spring context startup. Maintenance effort gần mục tiêu có thể cần đầu tư vào shared test harness hoặc contract ownership.

### 13.1. Tính mức thay đổi

Nếu baseline p95 là 11 phút và kết quả mới là 7,5 phút:

```text
Improvement = (11 - 7.5) / 11 × 100%
            ≈ 31.8%
```

Nếu maintenance effort giảm từ 52 xuống 43 giờ/tháng:

```text
Reduction = (52 - 43) / 52 × 100%
          ≈ 17.3%
```

Đặt các con số này cạnh flake rate, interaction count và consumer coverage để chắc rằng cải thiện không đến từ việc bỏ bớt kiểm tra.

## 14. Quy trình điều tra khi chỉ số xấu đi

### Khi feedback time tăng

1. Tách queue, setup, execution và publication time.
2. Xác định suite/provider/consumer gây tăng.
3. So sánh interaction count và selectors.
4. Kiểm tra dependency/image download và Broker latency.
5. Kiểm tra Spring context/container startup.
6. Xác định có test mới chạy tuần tự hay parallel bị tắt không.
7. Chọn một thay đổi tối ưu và đo lại p50/p95.

### Khi flake rate tăng

1. Phân loại failure theo contract/setup/infrastructure/timing.
2. Chạy lại cùng commit/configuration để tái hiện.
3. Kiểm tra shared database, provider states, ports và async waits.
4. Kiểm tra Broker/repository retry.
5. Xác định thay đổi gần nhất về parallelism/dependency/image.
6. Sửa root cause và theo dõi flake rate sau thay đổi.

### Khi maintenance cost tăng

1. Chia effort theo authoring, debugging, operations và upgrades.
2. Tìm contracts trùng lặp hoặc không có owner.
3. Xác định test harness/fixture được copy nhiều lần.
4. Kiểm tra waiver và exception backlog.
5. Đánh giá contract matcher quá chặt hoặc quá rộng.
6. Tính CI cost theo runner/container/storage.
7. Chọn đầu tư có tác động lớn nhất và có owner.

## 15. Pact và Spring Cloud Contract: chỉ số chung và chỉ số riêng

Một số chỉ số áp dụng cho cả hai:
- Consumer/provider feedback time.
- Verification success/failure category.
- Flake rate.
- Interaction count.
- Contract churn.
- Maintenance effort.
- CI compute cost.
- Evidence freshness.

Một số chỉ số đặc thù:

| Khía cạnh | Pact/Pact Broker | Spring Cloud Contract |
|---|---|---|
| Source selection | Broker selectors, branches, deployments, tags | Contract DSL directory/build configuration |
| Artifact access | Pact Broker API | Stub JAR qua Maven/Ivy hoặc classpath |
| Verification evidence | Broker verification records | Generated test reports + publication gate |
| Consumer stubs | Pact mock server | Stub Runner mappings/server |
| Operational metric riêng | Broker query/publish/verification API latency | Stub artifact resolution/startup latency |
| Failure điều tra | Pact selection, participant/version metadata | DSL generation, classifier, mappings, Stub Runner mode |

Không gộp “Pact Broker latency” với “Maven repository artifact resolution” thành một chỉ số không phân biệt nguồn. Cả hai có thể ảnh hưởng feedback time nhưng có owner và nguyên nhân khác nhau.

## 16. Anti-pattern trong đánh giá vận hành

Tránh:
- Chỉ đo mean và bỏ qua p95/p99.
- Dùng consumer test pass để suy ra provider đã verify.
- Đếm task success mà không đếm interactions thực chạy.
- Retry mọi failure cho đến khi xanh.
- Chọn latest Pact/stub không deterministic trong release gate.
- Giữ waiver vô thời hạn.
- Xóa Pact/stub cũ mà không kiểm tra consumer deployed.
- Tối ưu runtime bằng cách giảm coverage âm thầm.
- Gọi provider verification duration là API production latency.
- Đánh giá cost chỉ theo CI bill, bỏ qua engineer hours.
- So sánh hai tháng có số PR/interaction khác nhau mà không chuẩn hóa.
- Dùng dashboard pass rate để che zero-test false green.

## 17. Kế hoạch cải tiến 30 ngày

Một kế hoạch thực tế có thể chia theo tuần:

| Giai đoạn | Việc làm | Kết quả cần có |
|---|---|---|
| Tuần 1 | Instrument queue/setup/execution/publication; phân loại failure | Baseline p50/p95, flake, infrastructure errors |
| Tuần 2 | Sửa 2–3 nguyên nhân lớn nhất về state isolation, caching hoặc runner saturation | Feedback time giảm, flake không tăng |
| Tuần 3 | Rà soát contract owners, selectors, waivers và artifact retention | Ownership và evidence policy rõ |
| Tuần 4 | Tính maintenance/CI cost, đặt SLO và review dashboard | Scorecard và backlog cải tiến có owner |

Không đặt mục tiêu giảm runtime bằng mọi giá. Mỗi thay đổi cần ghi lại:
- Metric trước/sau.
- Coverage/interaction count trước/sau.
- Flake rate trước/sau.
- Chi phí compute/person-hours.
- Risk hoặc trade-off được chấp nhận.

## 18. Checklist đánh giá định kỳ

### Response time
- [ ] Có đo end-to-end PR feedback time.
- [ ] Có tách queue, setup, test execution và publication.
- [ ] Theo dõi p50/p90/p95, không chỉ mean.
- [ ] Biết suite/provider nào chiếm phần lớn thời gian.
- [ ] Không nhầm test duration với production API latency.
- [ ] Tối ưu runtime không làm giảm interaction coverage âm thầm.

### Stability
- [ ] Failure được phân loại contract/setup/infrastructure/flaky.
- [ ] Có đo flake rate trên cùng revision/configuration.
- [ ] Provider state và test data được cô lập.
- [ ] Dependency, image, artifact version được pin.
- [ ] Có theo dõi Pact selection/interaction count.
- [ ] Zero-interaction/zero-test không được mặc định PASS.
- [ ] Verification evidence gắn đúng contract/provider version.
- [ ] Broker/repository availability và freshness được theo dõi.
- [ ] Retry có giới hạn và không che contract mismatch.

### Maintenance cost
- [ ] Có ghi effort authoring/review/debug/operations/upgrades.
- [ ] Có tính CI/container/storage cost.
- [ ] Contract có owner và lifecycle policy.
- [ ] Waiver có lý do, approver và expiry.
- [ ] Retention không xóa contract của consumer còn deployed.
- [ ] Có lịch upgrade Pact/SCC/Spring/Testcontainers.
- [ ] Có review định kỳ với action owner.
- [ ] Có theo dõi bypass và remediation effort.

## Kết luận

Đánh giá contract testing cần kết hợp **thời gian phản hồi, độ ổn định và chi phí bảo trì**. Thời gian phản hồi cho biết developer chờ bao lâu và phần nào của pipeline tạo độ trễ. Độ ổn định cho biết kết quả có thể tin và tái lập, có thực sự chạy đủ interactions và gắn đúng version hay không. Chi phí bảo trì cho biết nhóm có thể duy trì contracts, test harness, Broker, repository và CI khi số consumer/provider tăng lên hay không.

Đừng tối ưu một trục bằng cách âm thầm làm yếu hai trục còn lại. Pipeline nhanh nhưng flaky sẽ mất niềm tin; pipeline ổn định nhưng quá chậm sẽ bị bypass; pipeline nhiều contract nhưng chi phí cập nhật không kiểm soát sẽ trở thành gánh nặng. Hãy xây baseline, đo phân vị và failure categories, đặt SLO nội bộ, gắn ownership cho contract/evidence, rồi cải tiến theo xu hướng. Với Pact/Pact Broker và Spring Cloud Contract, cách quản trị này giúp CI/CD đưa ra bằng chứng tương thích nhanh, có thể truy vết và đủ kinh tế để duy trì lâu dài.

