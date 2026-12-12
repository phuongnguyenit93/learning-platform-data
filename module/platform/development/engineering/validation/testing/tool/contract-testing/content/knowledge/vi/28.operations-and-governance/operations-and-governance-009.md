# Checklist hoàn tất và kế hoạch mở rộng phạm vi áp dụng

Một chương trình contract testing không hoàn tất chỉ vì một vài Pact tests hoặc Spring Cloud Contract generated tests đã chạy xanh. Để đưa kiểm thử hợp đồng vào vận hành ổn định, nhóm cần chứng minh rằng các service quan trọng đã có contract được quản lý, consumer và provider có trách nhiệm rõ ràng, verification results gắn với đúng version, pipeline chặn được triển khai không tương thích, và bằng chứng được lưu đủ để điều tra khi có sự cố.

Bài học này đóng vai trò checklist vận hành và kế hoạch mở rộng cho chương trình kiểm thử hợp đồng Java/Spring sử dụng Pact, Pact Broker và Spring Cloud Contract. Nó giúp một nhóm xác định đã hoàn tất những gì, phần nào còn thiếu, ai sở hữu từng việc và khi nào có thể mở rộng sang service tiếp theo.

**Hoàn tất là trạng thái có thể chứng minh bằng evidence, ownership và quy trình lặp lại.** Một service chỉ được xem là đã áp dụng contract testing khi contract được tạo từ hành vi consumer có thật, provider verification chạy trên implementation cần bảo vệ, kết quả được publish đúng version, release gate dùng đúng deployment inventory và team có cách xử lý mismatch, exception, rollback và contract evolution.

Bài học thuộc chương **Vận hành và quản trị**, trong phạm vi thực hành tự động hóa contract testing bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là đánh giá mức độ sẵn sàng, hoàn tất checklist, thiết lập governance, đo hiệu quả và mở rộng chương trình theo rủi ro thay vì triển khai công cụ đại trà.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Xác định tiêu chí hoàn tất cho một service khi áp dụng contract testing.
2. Thu thập bằng chứng consumer, provider, Broker, CI/CD và deployment.
3. Phân biệt trạng thái đã cấu hình, đã chạy, đã verify và đã được dùng làm release gate.
4. Thiết lập ownership cho contract, provider state, test data, artifact và pipeline.
5. Xây dựng checklist trước khi đưa service vào phạm vi hỗ trợ chính thức.
6. Đánh giá chất lượng contract và độ tin cậy của verification results.
7. Quản lý exception, pending/WIP contracts và missing evidence.
8. Đo adoption, compatibility coverage, thời gian phản hồi và flaky rate.
9. Lập kế hoạch pilot, mở rộng theo nhóm service và chuẩn hóa toàn tổ chức.
10. Quản lý versioning, migration, deprecation và deployment records.
11. Thiết lập lịch review và cải tiến liên tục.
12. Xây dựng kế hoạch hành động có owner, deadline, exit criteria và evidence.

## 2. Điều kiện hoàn tất: không chỉ là pipeline màu xanh

Một pipeline có thể xanh nhưng chương trình vẫn chưa hoàn tất nếu:
- Chỉ chạy consumer tests với mock, chưa có provider verification.
- Pact được tạo nhưng chưa publish hoặc publish sai participant version.
- Provider verification chạy trên mock thay vì implementation thật.
- Stub Runner tải dynamic latest nên không tái lập được.
- Pact Broker không có deployment records chính xác.
- can-i-deploy không nằm trước deployment.
- CI bỏ qua contract tests nhưng job vẫn báo thành công.
- Chưa có owner xử lý mismatch hoặc contract change.
- Consumer đang chạy production chưa được đưa vào compatibility policy.
- Không có bằng chứng để biết test nào đã thực thi.

Nên đánh giá theo các lớp sau:

| Lớp | Điều kiện hoàn tất | Evidence |
|---|---|---|
| Contract source | Consumer expectations được mô tả từ behavior thật | Consumer test và Pact artifact hoặc SCC contract source |
| Consumer verification | Consumer client được test với contract/stub phù hợp | Test report và resolved artifact |
| Provider verification | Provider implementation được xác minh với contract liên quan | Pact verification hoặc SCC generated test report |
| Version/provenance | Evidence gắn với immutable versions | Commit SHA, artifact coordinates/digest, participant version |
| Compatibility gate | Candidate được kiểm tra trước deploy | can-i-deploy result hoặc gate report tương đương |
| Deployment inventory | Environment records phản ánh phiên bản đang chạy | Pact Broker deployment records hoặc inventory tích hợp |
| Operations | Có owner, runbook, alert và exception process | RACI, runbook, ticket và review record |
| Governance | Có policy evolution, retention, access và deprecation | Quy ước được công bố và được review |

Không được đánh đồng ba trạng thái:
1. **Configured:** đã khai báo dependency/task/annotation.
2. **Executed:** test thực sự được runner thực thi và có report.
3. **Enforced:** kết quả được dùng để cho phép hoặc chặn release.

Chương trình trưởng thành cần bằng chứng cho cả ba.

## 3. Definition of Done cho một service

Một service có thể được đưa vào danh sách đã áp dụng contract testing khi các điều kiện tối thiểu dưới đây được đáp ứng.

### 3.1. Boundary và ownership

- [ ] Xác định provider và các consumer thực tế.
- [ ] Liệt kê boundary HTTP, messaging hoặc gRPC cần bảo vệ.
- [ ] Có owner chịu trách nhiệm cho mỗi contract.
- [ ] Có contact/escalation path khi mismatch.
- [ ] Có quy tắc quyết định ai được approve contract change.
- [ ] Có danh sách dependency bên ngoài nằm ngoài phạm vi contract.

### 3.2. Consumer evidence

- [ ] Consumer tests gọi client/adapter thực tế của ứng dụng.
- [ ] Pact interactions hoặc SCC consumer-facing test mô tả behavior consumer phụ thuộc.
- [ ] Matchers đủ chặt để bắt breaking changes nhưng không khóa dữ liệu không liên quan.
- [ ] Test có assertion cho status, headers, body hoặc message semantics cần thiết.
- [ ] Test data độc lập và có thể tái lập.
- [ ] Test report chứng minh tests đã chạy, không chỉ được cấu hình.
- [ ] Pact được publish với consumer version bất biến nếu dùng Pact.

### 3.3. Provider evidence

- [ ] Provider verification chạy trên implementation thật.
- [ ] Provider state setup có thể chạy độc lập.
- [ ] Provider version trong report trùng version của candidate artifact.
- [ ] Mismatch report có interaction/path và expected/actual.
- [ ] Verification result được publish hoặc lưu ở nơi truy vấn được.
- [ ] Generated SCC tests được discover và thực thi nếu dùng SCC.
- [ ] Stub artifact được tạo từ contract source và có version bất biến.

### 3.4. Release integration

- [ ] Contract verification là dependency của pipeline release.
- [ ] Pipeline thất bại nếu required verification fail.
- [ ] Pipeline không coi skipped/not-generated/unknown là PASS.
- [ ] Compatibility gate chạy trước deploy.
- [ ] Gate xét các consumer versions đang deployed hoặc thuộc support policy.
- [ ] Artifact được deploy đúng là artifact đã qua gate.
- [ ] Deployment record chỉ được ghi sau rollout thành công.
- [ ] Rollback cập nhật inventory/deployment metadata.

### 3.5. Operations và governance

- [ ] Có runbook xử lý mismatch.
- [ ] Có quy trình exception với người phê duyệt và hạn hết hiệu lực.
- [ ] Có policy versioning, deprecation và retention.
- [ ] Credentials và quyền Broker/repository được quản lý.
- [ ] Logs/reports không làm lộ secrets hoặc PII.
- [ ] Có dashboard hoặc báo cáo adoption.
- [ ] Có lịch review contract và consumer inventory.
- [ ] Có kế hoạch cải thiện các gap còn lại.

Nếu một điều kiện critical chưa đạt, service nên được ghi là partial hoặc pilot thay vì fully adopted. Việc gắn nhãn chính xác giúp release teams không dựa vào một mức bảo vệ chưa tồn tại.

## 4. Checklist cấp chương trình

Ngoài checklist từng service, chương trình cần kiểm tra khả năng vận hành chung.

| Nhóm | Câu hỏi quản trị | Bằng chứng cần có |
|---|---|---|
| Standards | Có quy ước đặt tên participant/version/branch không? | Engineering standard |
| Toolchain | Pact/SCC/JDK/build plugin versions có được quản lý không? | Version catalog/BOM/build policy |
| Broker | Broker có backup, access control và retention policy không? | Operations runbook |
| Artifact repository | SCC stub artifacts có immutable coordinates không? | Repository policy |
| CI/CD | Gate có được enforce và có audit trail không? | Pipeline definitions/build logs |
| Deployment | Deployment records có phản ánh thực tế không? | Environment inventory reconciliation |
| Ownership | Ai sửa consumer, provider, contract và test setup? | RACI/ownership map |
| Exceptions | Có thời hạn và expiry cho waiver không? | Exception register |
| Metrics | Có đo coverage, verification freshness và flaky rate không? | Dashboard/reports |
| Adoption | Có lộ trình và tiêu chí chọn service tiếp theo không? | Rollout plan |

Một checklist chương trình không nên được hoàn thành một lần rồi bỏ quên. Nó cần được review định kỳ khi thêm service, đổi platform, nâng version tool hoặc thay đổi deployment topology.

## 5. Phân loại trạng thái adoption

Dùng một taxonomy nhất quán để tránh các nhóm tự gắn nhãn “done” theo tiêu chuẩn khác nhau.

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Not assessed | Chưa khảo sát boundary và ownership | Có inventory và owner |
| Planned | Đã chọn service và phạm vi | Có scope, milestone và acceptance criteria |
| Pilot | Đang thử trên một số interactions | Có consumer/provider evidence và feedback |
| Partial | Một số boundary đã có tests nhưng chưa có release enforcement | Hoàn tất missing evidence/gate |
| Enforced | Required contracts chạy và gate được enforce | Theo dõi ổn định trong các release |
| Operational | Có runbook, metrics, owner và review cadence | Duy trì định kỳ |
| Exception | Có gap được chấp thuận tạm thời | Khắc phục trước expiry hoặc gia hạn có review |
| Retired | Service/boundary đã ngừng hỗ trợ | Deployment/consumer inventory xác nhận |

Không nên gộp Enforced và Operational. Gate có thể được enforce nhưng Broker/deployment records chưa được vận hành tốt; ngược lại, một team có runbook nhưng gate vẫn advisory. Cần thấy cả enforcement lẫn khả năng duy trì.

### Trạng thái theo boundary

Một service có thể ở nhiều trạng thái khác nhau:
- HTTP boundary: Enforced.
- Kafka event boundary: Pilot.
- gRPC boundary: Not assessed.

Dashboard nên lưu trạng thái theo boundary khi service dùng nhiều protocol. Một nhãn tổng thể có thể là mức thấp nhất của các boundary critical hoặc ghi rõ coverage để tránh tạo ấn tượng tất cả đều đã được bảo vệ.

## 6. Ownership và RACI

Contract testing là trách nhiệm chung của consumer, provider và platform/release teams. Không nên giao toàn bộ cho một QA team hoặc một người quản lý Broker.

Một RACI minh họa:

| Hoạt động | Consumer team | Provider team | Platform/DevEx | Release/SRE |
|---|---|---|---|---|
| Xác định consumer behavior | A/R | C | I | I |
| Tạo consumer Pact | A/R | C | C | I |
| Viết provider contract SCC | C | A/R | C | I |
| Provider verification | C | A/R | C | I |
| Broker/repository vận hành | I | I | A/R | C |
| CI templates/toolchain | C | C | A/R | C |
| Compatibility gate policy | C | C | R | A |
| Deployment records | I | C | C | A/R |
| Exception approval | C | C | R | A |
| Contract deprecation | A/R nếu consumer-owned | A/R nếu provider-owned | C | C |

RACI phải phản ánh cách tổ chức thực tế. Với Pact, consumer thường sở hữu Pact definition và provider sở hữu verification. Với Spring Cloud Contract, provider thường sở hữu contract DSL, generated provider tests và stub artifacts; consumer sở hữu việc kiểm tra client với stub. Hai mô hình ownership khác nhau nên cần ghi rõ trong service onboarding.

### Mỗi contract cần một owner có thể liên hệ

Thông tin owner có thể lưu trong catalog/service registry nội bộ, không nhất thiết nhúng vào contract artifact. Tối thiểu cần:
- Team/service owner.
- Kênh liên hệ/escalation.
- Repository/source of truth.
- Contract review approver.
- Exception approver.
- Support window/deprecation policy.

Nếu owner rời nhóm hoặc service chuyển team, ownership phải được cập nhật trước khi contract trở thành orphaned.

## 7. Chọn service để mở rộng

Không nên rollout theo thứ tự alphabet hoặc chọn service dễ nhất mà bỏ qua rủi ro. Ưu tiên theo rủi ro tích hợp và giá trị của feedback sớm.

Một scoring model đơn giản:

| Tiêu chí | Điểm thấp | Điểm cao |
|---|---|---|
| Business criticality | Internal utility ít ảnh hưởng | Giao dịch/luồng doanh thu quan trọng |
| Consumer count | Một consumer | Nhiều consumer độc lập |
| Change frequency | Ít thay đổi | Thay đổi API thường xuyên |
| Incident history | Ít lỗi tích hợp | Có incident do contract drift |
| Deployment independence | Release đồng bộ | Deploy độc lập, khó phối hợp |
| Protocol complexity | Một HTTP endpoint | HTTP + events + gRPC/streaming |
| Readiness | Có test/build/owner tốt | Thiếu owner, versioning hoặc CI foundation |

Có thể chấm mỗi tiêu chí từ 1 đến 5, sau đó chọn service có rủi ro và giá trị học hỏi cao nhưng vẫn đủ readiness để pilot. Một service critical nhưng chưa có owner hoặc test isolation có thể cần chuẩn bị nền tảng trước khi đưa vào pilot.

### Không chỉ chọn service có nhiều endpoint

Số lượng endpoint không phản ánh đầy đủ rủi ro. Một event được phát đến hàng chục consumers có thể quan trọng hơn một service có nhiều endpoint nội bộ nhưng ít phụ thuộc. Ưu tiên theo dependency graph và failure impact.

## 8. Lộ trình mở rộng theo giai đoạn

Một rollout có thể chia thành năm giai đoạn. Thời lượng tùy số team, độ phức tạp và khả năng platform; không nên cam kết lịch cứng trước khi đo baseline.

~~~mermaid
flowchart LR
    A["Assess"]
    B["Pilot"]
    C["Standardize"]
    D["Expand"]
    E["Operate and improve"]

    A --> B --> C --> D --> E
~~~

### Giai đoạn 1 — Assess

- Lập service/consumer inventory.
- Xác định HTTP, messaging và gRPC boundaries.
- Xác định owner và release topology.
- Thu thập baseline test/incident metrics.
- Đánh giá CI, artifact repository và Broker readiness.
- Chọn một hoặc hai pilot boundaries.

Exit criteria:
- Scope và owner được xác nhận.
- Toolchain và source of truth được chọn.
- Có acceptance criteria và rollback plan cho pilot.

### Giai đoạn 2 — Pilot

- Viết consumer tests cho interactions có giá trị cao.
- Publish Pact hoặc tạo SCC contract/stub.
- Chạy provider verification.
- Tích hợp report vào CI.
- Chạy gate ở chế độ advisory ban đầu nếu cần.
- Điều tra mismatch và điều chỉnh matcher.
- Đo thời gian chạy, flaky rate và chi phí bảo trì.

Exit criteria:
- Có evidence consumer và provider.
- Team có thể tái hiện và xử lý mismatch.
- Version/provenance chính xác.
- Pilot không tạo false PASS do test skip hoặc artifact stale.
- Có review ghi nhận bài học và gap.

### Giai đoạn 3 — Standardize

- Chuẩn hóa naming/version policy.
- Tạo reusable CI templates.
- Chuẩn hóa Broker/repository access.
- Chuẩn hóa test data isolation.
- Xây dựng runbooks và exception process.
- Thiết lập dashboard và ownership catalog.
- Chuyển pilot gate từ advisory sang enforced khi đủ điều kiện.

Exit criteria:
- Tối thiểu một luồng chuẩn có thể được team khác áp dụng.
- Tool versions được pin.
- Gate decision có audit trail.
- Exception có owner/expiry.

### Giai đoạn 4 — Expand

- Chọn service tiếp theo theo risk score.
- Onboard từng boundary.
- Reuse template, không copy-paste pipeline tùy tiện.
- Đo adoption theo service và protocol.
- Kiểm tra consumer versions đang deployed.
- Mở rộng sang messaging/gRPC khi có tool support và test strategy rõ.

Exit criteria:
- Mỗi service mới có owner, scope, evidence và rollout decision.
- Không làm giảm độ tin cậy của các gate hiện có.
- Platform capacity đủ để hỗ trợ onboarding và operations.

### Giai đoạn 5 — Operate and improve

- Review metrics và incidents.
- Kiểm tra stale deployment records.
- Dọn obsolete contracts theo retention policy.
- Nâng cấp Pact/SCC/Gradle/JDK có kiểm soát.
- Cải thiện flaky tests và matcher quality.
- Review exceptions hết hạn.
- Định kỳ đánh giá lại service inventory và risk score.

Exit criteria không phải “xong vĩnh viễn”. Đây là vòng vận hành lặp lại.

## 9. Thiết kế pilot có phạm vi kiểm soát

Pilot nên đủ nhỏ để điều tra sâu, nhưng đủ thật để kiểm tra workflow end-to-end.

Một pilot phù hợp thường có:
- Một provider và ít nhất một consumer thật.
- Một hoặc vài interactions quan trọng.
- Một protocol boundary rõ ràng.
- Provider state/test fixture có thể cô lập.
- CI pipeline có thể publish artifacts.
- Một environment để thử compatibility/deployment metadata.
- Owner từ cả consumer và provider teams.

Tránh pilot chỉ dùng hai module trong cùng một build nếu mục tiêu cuối cùng là deploy độc lập giữa các repositories. Pilot cần phản ánh deployment topology thực tế hoặc ghi rõ phần nào chưa được kiểm tra.

### Pilot scope statement

Ghi rõ:
- Service/provider.
- Consumer(s).
- Boundary/protocol.
- Interactions được chọn.
- Consumer/provider versions.
- Toolchain.
- CI jobs.
- Broker/repository.
- Environment.
- Success criteria.
- Out-of-scope behavior.
- Owner và thời hạn review.

Một pilot không nên cố kiểm tra toàn bộ API ngay. Chọn interactions mà consumer thực sự phụ thuộc và có rủi ro cao.

## 10. Chuẩn hóa contract quality

Khi mở rộng, chất lượng contract quan trọng hơn số lượng contract files.

Review các câu hỏi:
- Contract được tạo từ consumer behavior hay do người viết đoán?
- Mỗi field/header có thực sự được consumer sử dụng?
- Matcher có đủ chặt cho field quan trọng?
- Matcher có quá rộng khiến breaking change lọt qua?
- Required/optional/null/absent semantics rõ chưa?
- Array ordering có thực sự là contract requirement?
- Error status và negative cases có được mô tả?
- Provider states có tên rõ và độc lập?
- Messaging destination, headers, key và event version có được kiểm tra?
- gRPC method/status/metadata có được bảo vệ?
- Contract có dữ liệu nhạy cảm không?

### Tránh hai cực matcher

**Quá chặt:** mọi giá trị đều literal, kể cả timestamp, generated ID và metadata không quan trọng. Điều này làm tests flaky và khiến provider khó evolution.

**Quá lỏng:** mọi field dùng type matcher hoặc optional, kể cả status, routing key, tenant, identifier và business state. Điều này làm contract không bắt được thay đổi gây lỗi consumer.

Mỗi matcher nên có lý do dựa trên consumer dependency. Khi consumer bắt đầu phụ thuộc một field mới, cập nhật contract để bảo vệ dependency đó.

## 11. Chuẩn hóa versioning và provenance

Chương trình cần quy định:
- Participant version là immutable build identity.
- Branch metadata được lưu riêng.
- Pact revision được liên kết với consumer version.
- Provider verification result được liên kết với provider version.
- Stub artifact coordinates không bị overwrite.
- Docker image digest được truyền xuyên suốt gate/deploy.
- Deployment record chỉ phản ánh artifact thực tế đang chạy.
- Plugin/framework versions được pin.
- Schema/contract source revision được lưu.

Một manifest minh họa:

~~~yaml
service: catalog-service
build:
  version: a72d911
  commit: a72d911
  imageDigest: sha256:example-digest
contracts:
  pactProviderVerification: PASS
  pactRevision: pact-revision-id
  springCloudContract:
    stubCoordinates: com.example:catalog-service:2.4.2:stubs
    providerTests: PASS
toolchain:
  jdk: "17"
  pactPlugin: pinned-version
  springCloudContract: pinned-version
deployment:
  environment: staging
  recorded: false
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của Pact Broker. Dữ liệu thực tế nên lấy từ build pipeline và artifact metadata.

## 12. Quản lý Pact Broker như một dịch vụ vận hành

Pact Broker là nơi lưu Pact documents và verification/deployment relationships. Khi trở thành một phần release process, Broker cần owner và operational controls.

Checklist:
- [ ] Có owner vận hành và escalation path.
- [ ] Có backup/restore procedure.
- [ ] Có monitoring cho availability và storage.
- [ ] Có access control theo read/publish/admin roles.
- [ ] Có secret rotation.
- [ ] Có retention policy cho Pact/verification/deployment records.
- [ ] Có quy trình upgrade và compatibility.
- [ ] Có quy trình xử lý outage.
- [ ] Có audit/logging theo nhu cầu tổ chức.
- [ ] Có cách kiểm tra Broker health từ CI.

### Broker outage và release policy

Nếu Broker không truy cập được khi chạy compatibility gate, kết quả là UNKNOWN hoặc gate không hoàn tất. Tổ chức cần quyết định rõ fail-closed hay exception process. Không được tự coi lỗi kết nối là PASS.

Nếu có exception:
- Chỉ áp dụng cho service/environment cụ thể.
- Có approver được chỉ định.
- Có thời hạn hết hiệu lực.
- Có evidence thay thế.
- Có kế hoạch khôi phục gate.
- Có audit trail.

## 13. Quản lý Spring Cloud Contract stub artifacts

Với SCC, stub artifacts thường được publish vào Maven repository và được consumer resolve bằng Stub Runner.

Checklist:
- [ ] Contract source có owner.
- [ ] Generated provider tests được chạy.
- [ ] Stub mappings được generate từ cùng source revision.
- [ ] Artifact coordinates rõ group/artifact/version/classifier.
- [ ] Release versions immutable.
- [ ] Consumer test pin exact version.
- [ ] Repository retention phù hợp.
- [ ] Credentials được quản lý.
- [ ] Resolved coordinates được ghi trong report.
- [ ] Old stub versions được giữ đủ lâu cho consumers còn support.

Không dùng Pact Broker làm Maven repository thay cho SCC stub artifact repository. Nếu tổ chức dùng cả hai, quản lý riêng artifact type, version và evidence.

## 14. Governance cho contract changes

Mỗi contract change nên được review theo impact:
- Consumer nào đang dùng field/method/event?
- Provider versions nào đang deployed?
- Change additive hay breaking?
- Có migration/overlap period không?
- Consumer cần deploy trước hay provider cần deploy trước?
- Có dual-read/dual-write hoặc versioned event strategy không?
- Khi nào contract cũ được retire?
- Verification nào cần chạy lại?

### Change classification

| Loại thay đổi | Ví dụ | Governance |
|---|---|---|
| Additive | Thêm optional response field | Review consumer behavior và parser compatibility |
| Restrictive | Field trước đây optional trở thành required | Đánh giá consumers cũ |
| Semantic | Status value đổi nghĩa | Cần review nghiệp vụ và migration |
| Structural | Rename field, đổi nesting | Xem wire/JSON/source compatibility |
| Transport | Đổi destination hoặc RPC method | Plan rollout và dual support nếu cần |
| Removal | Xóa endpoint/event/field | Chỉ retire khi không còn consumer được hỗ trợ |

Thay đổi có vẻ additive vẫn có thể gây lỗi nếu parser/consumer không chấp nhận unknown fields hoặc field mới làm đổi semantics. Đánh giá theo behavior consumer thật.

### Deprecation lifecycle

Một quy trình thường gồm:
1. Announce deprecation và migration path.
2. Publish contract mới hoặc versioned interaction.
3. Hỗ trợ cả old và new trong overlap period nếu cần.
4. Theo dõi consumer adoption.
5. Xác minh không còn deployed consumers phụ thuộc old behavior.
6. Cập nhật deployment inventory.
7. Remove old contract/implementation theo retention policy.

Không xóa contract chỉ vì không thấy traffic trong một khoảng ngắn. Cần kết hợp ownership, deployment records và usage evidence.

## 15. Exception management

Exception là biện pháp tạm thời khi có lý do chính đáng để chưa enforce một contract hoặc gate. Nó không nên trở thành trạng thái mặc định.

Một exception record nên có:
- Service/provider/consumer.
- Environment.
- Boundary/interaction.
- Lý do.
- Risk/impact.
- Evidence thay thế.
- Approver.
- Owner chịu trách nhiệm khắc phục.
- Ngày tạo và ngày hết hạn.
- Kế hoạch đóng exception.
- Cách giám sát trong thời gian ngoại lệ.

Ví dụ:

~~~yaml
exception:
  id: CT-EX-014
  service: catalog-service
  environment: staging
  boundary: product-search
  reason: "Consumer Pact chưa được publish từ legacy client"
  risk: "Compatibility chưa được xác minh tự động"
  compensatingEvidence: "Manual integration test report"
  owner: catalog-platform-team
  approver: release-engineering
  expires: 2027-01-15
  status: OPEN
~~~

Không dùng exception để bỏ qua một mismatch đã biết mà không có owner và expiry. Exception hết hạn phải tự động được đưa vào review/alert; không tự động gia hạn.

## 16. Metrics đo hiệu quả

Đo số lượng Pact files đơn thuần không cho biết chương trình có giảm rủi ro hay không. Cần metrics phản ánh coverage, freshness, reliability và operational outcomes.

| Metric | Cách hiểu | Cách sử dụng |
|---|---|---|
| Boundary adoption | Tỷ lệ critical boundaries có contract workflow | Theo dõi phạm vi áp dụng |
| Consumer publication rate | Tỷ lệ consumer builds publish Pact thành công | Phát hiện pipeline publish lỗi |
| Provider verification coverage | Tỷ lệ required provider versions có verification evidence | Tìm gaps ở provider |
| Gate enforcement rate | Tỷ lệ release candidate đi qua gate bắt buộc | Phân biệt advisory/enforced |
| Missing evidence rate | Tỷ lệ gate UNKNOWN do thiếu records | Cải thiện provenance |
| Contract failure rate | Tỷ lệ verification fail theo interactions/build | Theo dõi compatibility issues |
| Flaky rate | Tỷ lệ test fail không ổn định | Ưu tiên reliability work |
| Time to diagnose | Thời gian từ failure tới nguyên nhân rõ | Đo chất lượng report/runbook |
| Exception age | Thời gian exception còn mở | Kiểm soát nợ kỹ thuật |
| Stale deployment records | Records không khớp environment inventory | Cải thiện Broker data |
| Integration incidents | Incident do incompatibility sau deploy | Đo outcome cuối cùng |

### Định nghĩa mẫu

- Adoption = critical boundaries đã đạt trạng thái Enforced / tổng critical boundaries đã xác định.
- Missing evidence rate = gate runs UNKNOWN vì thiếu data / tổng gate runs.
- Flaky rate = failures không tái hiện được với cùng input / tổng test failures.
- Time to diagnose = thời gian từ failure timestamp đến khi root cause được ghi nhận.

Cần định nghĩa denominator rõ ràng. Nếu service inventory thiếu, adoption percentage có thể trông cao giả tạo. Ghi cả số lượng tuyệt đối và tỷ lệ.

### Không đặt target chỉ để đẹp dashboard

Mục tiêu nên dựa trên baseline và rủi ro. Ví dụ, giảm missing evidence và stale deployment records thường hữu ích hơn tăng số Pact files. Không khuyến khích teams tạo interactions không cần thiết để tăng coverage.

## 17. Dashboard và operational review

Dashboard nên trả lời:
- Service/boundary nào đã Enforced?
- Consumer/provider nào thiếu evidence?
- Verification nào đã stale?
- Gate nào UNKNOWN/FAIL?
- Exception nào sắp hết hạn?
- Stub artifact nào đang được consumer resolve?
- Deployment records nào không khớp inventory?
- Flaky tests nào đang ảnh hưởng release?
- Service nào chưa có owner?

Một review cadence minh họa:

| Nhịp | Hoạt động | Chủ trì |
|---|---|---|
| Mỗi build | Publish/verify contracts và lưu report | Consumer/provider teams |
| Mỗi deployment | Compatibility gate và record deployment | Release pipeline |
| Hàng tuần | Review gate failures, UNKNOWN và exceptions | Service/platform owners |
| Hàng tháng | Review adoption, stale records, flaky rate | Engineering enablement |
| Hàng quý | Review toolchain, retention, deprecation và risk inventory | Architecture/platform governance |

Cadence có thể điều chỉnh theo release frequency. Một team deploy hàng ngày cần automation nhiều hơn review thủ công hàng tháng.

## 18. Freshness và stale evidence

Evidence cũ không nhất thiết vô giá trị, nhưng có thể không mô tả candidate hiện tại. Cần theo dõi:
- Pact consumer version có trùng build được release không?
- Provider verification result có gắn candidate version không?
- Stub artifact có được generate từ contract revision mới nhất cần dùng không?
- Tool/plugin versions có thay đổi không?
- Deployment record có khớp environment inventory không?
- Consumer/provider code đã thay đổi kể từ lần verification không?

Đặt policy freshness theo loại evidence và release risk. Không dùng một khoảng thời gian chung cho mọi service. Ví dụ, provider candidate bất biến có thể dùng verification result gắn đúng digest; một deployment record cũ có thể vẫn đúng nếu version chưa đổi. Ngược lại, branch latest hoặc mutable tag cần được xem là không đủ provenance.

## 19. Quản lý flaky tests và độ tin cậy

Contract tests thường cần provider state, external dependencies, ports, queues và asynchronous behavior. Nếu test flaky, teams có thể dần bỏ qua gate.

Theo dõi:
- Test duration và timeout.
- Retry count.
- Shared resource usage.
- Test order dependency.
- Dynamic version resolution.
- Broker/repository availability.
- Test skip/ignore.
- Parallel execution.
- Provider state cleanup.

Quy trình xử lý:
1. Ghi lại failure đầu tiên trước rerun.
2. Xác định interaction và phase fail.
3. Thu thập raw report.
4. Tạo MRE.
5. Cô lập data/resource.
6. Sửa nguyên nhân.
7. Chạy lại MRE và suite phù hợp.
8. Ghi nhận flaky classification và fix.

Không tự động retry đến khi xanh rồi bỏ qua lần fail đầu. Retry có thể giúp phân loại flaky nhưng lần fail ban đầu vẫn là evidence cần lưu.

## 20. Security và dữ liệu trong contract artifacts

Contract artifacts có thể chứa request/response examples, headers, IDs và message payloads. Governance cần quy định:
- Không đưa secrets vào Pact hoặc SCC contract.
- Dùng synthetic test data.
- Redact credentials trong logs.
- Giới hạn quyền publish/read/admin.
- Tách quyền Broker khỏi deploy credentials.
- Quản lý token qua CI secret store.
- Không dùng production payload để tạo examples nếu chưa được xử lý theo policy.
- Retention và deletion theo quy định nội bộ.
- Audit access khi artifacts có dữ liệu nhạy cảm.

Contract là artifact có thể tồn tại lâu hơn một CI job. Coi nó như source/build artifact được lưu trữ, không phải log tạm thời.

## 21. Nâng cấp toolchain có kiểm soát

Pact, Pact plugins, Pact Broker, Spring Cloud Contract, Spring Boot, Gradle/Maven và JDK đều có thể được nâng cấp độc lập. Một thay đổi toolchain có thể ảnh hưởng:
- Pact specification/plugin compatibility.
- DSL syntax.
- Generated test names/paths.
- Stub artifact format.
- Test engine discovery.
- Serialization/matching behavior.
- Broker API/CLI flags.
- Runtime requirements.

Một kế hoạch upgrade nên:
1. Ghi current versions.
2. Chọn target versions và compatibility notes.
3. Thử trên pilot service.
4. Chạy consumer tests và provider verification.
5. So sánh reports/artifacts.
6. Kiểm tra Broker publish/selectors/can-i-deploy.
7. Cập nhật CI templates.
8. Rollout theo nhóm service.
9. Giữ rollback path nếu plugin/runtime không tương thích.

Không nâng cấp toolchain đồng thời với thay đổi contract lớn nếu khó phân biệt nguyên nhân regression. Nếu buộc phải làm cùng lúc, tách commit/stage và giữ evidence riêng.

## 22. Kế hoạch onboarding một service mới

Một checklist onboarding có thể dùng như runbook:

### Trước onboarding

- [ ] Service owner và consumer owners xác nhận.
- [ ] Boundary/protocol được liệt kê.
- [ ] Release/deployment topology được hiểu.
- [ ] CI/build tool hiện tại được khảo sát.
- [ ] Test isolation khả thi.
- [ ] Broker/repository access sẵn sàng.
- [ ] Critical interactions được chọn.
- [ ] Acceptance criteria được ghi.

### Trong onboarding

- [ ] Tạo consumer tests hoặc provider-owned SCC contracts theo model đã chọn.
- [ ] Tạo/publish artifacts với immutable versions.
- [ ] Chạy provider verification.
- [ ] Chạy consumer stub tests nếu phù hợp.
- [ ] Thu thập reports.
- [ ] Thử compatibility gate.
- [ ] Kiểm tra deployment records.
- [ ] Kiểm tra failure path và exception path.
- [ ] Xác nhận team biết đọc mismatch.

### Sau onboarding

- [ ] Ghi trạng thái adoption theo boundary.
- [ ] Ghi owner và escalation path.
- [ ] Đưa service vào dashboard.
- [ ] Ghi các gap và action items.
- [ ] Chuyển gate sang enforced khi exit criteria đạt.
- [ ] Lên lịch review tiếp theo.

## 23. Kế hoạch hành động 30/60/90 ngày

Thời gian dưới đây là ví dụ để lập kế hoạch, không phải cam kết cho mọi tổ chức.

| Mốc | Mục tiêu | Deliverables | Exit criteria |
|---|---|---|---|
| 0–30 ngày | Assess và pilot | Inventory, owner map, một pilot boundary, baseline metrics | Consumer/provider evidence có thể tái lập |
| 31–60 ngày | Standardize | CI template, version policy, runbook, dashboard cơ bản | Một pipeline chuẩn có gate và audit trail |
| 61–90 ngày | Expand | Onboard nhóm service tiếp theo, review exceptions, đo metrics | Critical boundaries ưu tiên đạt Enforced theo target đã duyệt |

### 0–30 ngày: Assess và pilot

- Chọn provider có ít nhất một consumer thật.
- Chốt Pact hoặc SCC model cho boundary.
- Tạo một interaction quan trọng.
- Chạy provider verification.
- Publish evidence.
- Kiểm tra Broker/repository.
- Chạy gate advisory trước.
- Ghi mismatch và thời gian điều tra.

### 31–60 ngày: Standardize

- Chuẩn hóa naming/versioning.
- Tạo reusable pipeline steps.
- Pin toolchain.
- Thiết lập role/secret policy.
- Chuẩn hóa report format.
- Viết runbook và exception template.
- Enforce gate cho pilot khi evidence ổn định.

### 61–90 ngày: Expand

- Chọn thêm services theo risk score.
- Đào tạo owners.
- Onboard theo boundary.
- Theo dõi missing evidence/flaky/stale records.
- Review adoption và điều chỉnh scope.
- Công bố trạng thái thật, bao gồm partial/exception.

## 24. Mẫu service adoption record

Một record giúp dashboard và review thống nhất cách lưu trạng thái:

~~~yaml
service: catalog-service
owner: catalog-platform-team
consumers:
  - order-service
  - search-service
boundaries:
  - name: product-http-api
    protocol: HTTP
    contractTool: Pact
    adoption: ENFORCED
    consumerEvidence: PASS
    providerVerification: PASS
    compatibilityGate: PASS
  - name: product-events
    protocol: messaging
    contractTool: SpringCloudContract
    adoption: PILOT
    consumerEvidence: PASS
    providerVerification: PASS
    compatibilityGate: NOT_ENFORCED
operations:
  runbook: "internal://catalog-contract-runbook"
  exceptionCount: 0
  lastReview: "2026-12-01"
nextActions:
  - "Enforce product-events gate after broker isolation work"
~~~

Đây là ví dụ cấu trúc quản trị nội bộ, không phải file metadata bắt buộc của Pact hoặc SCC. Nếu tổ chức đã có service catalog, nên lưu các trường tương đương tại đó thay vì tạo thêm nguồn dữ liệu song song.

## 25. Mẫu exception review

~~~text
Exception ID:
Service / boundary:
Consumer(s):
Environment:
Missing or failing evidence:
Business reason:
Risk if deployed:
Compensating controls:
Owner:
Approver:
Created:
Expires:
Remediation action:
Next review:
Closure evidence:
~~~

Review exception phải hỏi:
- Lý do ban đầu còn tồn tại không?
- Risk có thay đổi không?
- Compensating controls còn hoạt động không?
- Owner còn chịu trách nhiệm không?
- Có thể đóng exception không?
- Nếu gia hạn, tại sao và trong bao lâu?

Exception không có expiry hoặc owner nên được xem là governance gap.

## 26. Những anti-pattern khi mở rộng

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Đếm số Pact files làm adoption metric | Có nhiều artifacts nhưng không có gate | Đo enforced boundaries và evidence |
| Rollout cho mọi service cùng lúc | Platform/teams quá tải | Pilot rồi mở rộng theo risk |
| Chỉ platform team sở hữu contracts | Consumer/provider owners không chịu trách nhiệm | RACI rõ theo contract model |
| Coi configured task là executed test | False PASS | Kiểm tra report và test count |
| Coi provider verification PASS là deploy safe | Bỏ qua consumers đang deployed | Chạy compatibility gate |
| Coi can-i-deploy là test runner | Nhầm evidence query với test | Tách verification và compatibility |
| Dùng một trạng thái cho mọi protocol | Che giấu coverage gaps | Theo dõi adoption theo boundary |
| Không ghi deployment records | Gate dùng dữ liệu cũ | Tự động record và reconcile |
| Dùng latest stub | Test không tái lập | Pin immutable coordinates |
| Exception không hết hạn | Nợ kỹ thuật tồn tại vô thời hạn | Owner, approver và expiry |
| Matcher quá rộng | Breaking changes lọt qua | Review theo consumer dependency |
| Matcher quá chặt | Flaky và khó evolution | Chỉ khóa semantics cần thiết |
| Không giữ report fail đầu tiên | Mất evidence khi rerun | Lưu artifacts trước retry |
| Upgrade toolchain hàng loạt | Khó phân loại regression | Canary/pilot upgrade |
| Chỉ review khi có incident | Governance phản ứng chậm | Cadence định kỳ |

## 27. Checklist cuối cùng trước khi công bố service đã áp dụng

### Contract và test

- [ ] Boundary và consumer/provider đã được xác định.
- [ ] Contract phản ánh behavior consumer thực sự phụ thuộc.
- [ ] Matcher đã được review.
- [ ] Consumer tests đã chạy.
- [ ] Provider verification đã chạy trên implementation thật.
- [ ] Provider states/test data độc lập.
- [ ] Reports được lưu và truy vấn được.
- [ ] Không có secrets/PII trong artifacts.

### Version và evidence

- [ ] Consumer/provider versions bất biến.
- [ ] Pact revision hoặc SCC artifact coordinates rõ.
- [ ] Tool/plugin versions được pin.
- [ ] Verification result gắn đúng provider version.
- [ ] Stub artifact không bị overwrite.
- [ ] Image/artifact digest được truy nguyên.

### Pipeline và release

- [ ] Required tests được enforce.
- [ ] Skipped/unknown không được tính là PASS.
- [ ] Compatibility gate chạy trước deploy.
- [ ] Gate xét consumer versions đang deployed.
- [ ] Deployment record phản ánh version thực tế.
- [ ] Rollback cập nhật inventory.
- [ ] Smoke checks chạy sau deploy.

### Operations và governance

- [ ] Owner và escalation path có thật.
- [ ] Runbook đã được thử.
- [ ] Exception có owner/expiry.
- [ ] Broker/repository có access/backup/retention policy.
- [ ] Metrics/dashboard có định nghĩa.
- [ ] Service có adoption state theo boundary.
- [ ] Review cadence và next actions đã được lên lịch.

Chỉ công bố trạng thái Enforced/Operational khi các điều kiện critical đạt và có evidence. Nếu còn gap, ghi Partial hoặc Exception với kế hoạch đóng gap.

## 28. Bài tập tổng hợp

Hãy chọn một provider và một consumer trong môi trường thử nghiệm. Hoàn thành các phần sau:

### Phần A — Assessment

1. Vẽ dependency boundary giữa consumer và provider.
2. Liệt kê interactions mà consumer thực sự dùng.
3. Xác định HTTP/messaging/gRPC protocol.
4. Chọn Pact hoặc Spring Cloud Contract phù hợp.
5. Ghi owner và release topology.
6. Ghi những behavior nằm ngoài phạm vi contract.

### Phần B — Evidence

1. Chạy consumer tests.
2. Publish Pact hoặc stub artifact với immutable version.
3. Chạy provider verification trên implementation thật.
4. Thu thập raw report và version metadata.
5. Xác nhận generated tests không bị skipped/not discovered.
6. Lưu mismatch report nếu có.

### Phần C — Gate

1. Cấu hình compatibility check trước deploy.
2. Kiểm tra target environment và deployment records.
3. Thử case PASS.
4. Thử case FAIL với một contract mismatch có kiểm soát.
5. Thử case UNKNOWN bằng cách dùng test environment thiếu evidence.
6. Xác nhận pipeline chặn deploy ở FAIL/UNKNOWN theo policy.
7. Chỉ record deployment sau rollout thành công.

### Phần D — Governance

1. Tạo RACI.
2. Viết runbook mismatch.
3. Tạo exception record mẫu.
4. Chọn adoption state.
5. Ghi metrics baseline.
6. Lập 30/60/90-day plan.
7. Review kết quả với consumer/provider owners.

### Deliverables

- Service/boundary inventory.
- Consumer contract/test evidence.
- Provider verification report.
- Artifact/version manifest.
- Pre-deployment gate report.
- Deployment record evidence.
- RACI và runbook.
- Exception register nếu có.
- Adoption scorecard.
- Kế hoạch mở rộng với owners và exit criteria.

## 29. Tình huống và cách xử lý

### Tình huống A — Service có Pact nhưng không có provider verification

Consumer publish Pact thành công và consumer tests xanh, nhưng provider pipeline chưa verify.

**Phân tích:** Trạng thái mới là consumer evidence, chưa phải contract workflow hoàn chỉnh. Đặt service ở Partial/Pilot, bổ sung provider verification trên implementation thật và publish result theo provider version.

### Tình huống B — Provider verification xanh nhưng production consumers không được ghi nhận

Provider candidate pass với Pact từ main branch, nhưng deployment inventory thiếu consumer cũ.

**Phân tích:** Gate có thể đánh giá thiếu dependency. Reconcile deployment records với environment inventory và chạy compatibility query lại. Không công bố Enforced cho đến khi inventory đáng tin cậy.

### Tình huống C — Tất cả tasks được cấu hình nhưng test không chạy

CI log hiển thị task contractVerification, nhưng JUnit report có zero tests.

**Phân tích:** Configured không phải Executed. Kiểm tra generated source, test discovery, JUnit engine, task filters và skip flags. Báo trạng thái chưa đạt cho đến khi report chứng minh tests đã chạy.

### Tình huống D — Nhiều service cùng dùng một stub version mutable

Một team publish lại cùng stub version, consumer khác nhận nội dung thay đổi mà không biết.

**Phân tích:** Artifact provenance bị phá. Chuyển sang immutable versioning, không overwrite release coordinates và ghi resolved artifact/digest.

### Tình huống E — Team muốn mở rộng toàn bộ service trong một sprint

Platform team chưa có capacity hỗ trợ, nhưng adoption target yêu cầu rollout đại trà.

**Phân tích:** Ưu tiên theo criticality, consumer count, incident history và readiness. Chia thành waves, đo capacity và giữ exit criteria cho từng wave. Không đổi nhãn adoption để đáp ứng mục tiêu số lượng.

### Tình huống F — Exception tồn tại quá hạn

Một provider đã bỏ qua compatibility gate trong nhiều tháng vì legacy consumer.

**Phân tích:** Review risk, owner, compensating controls và consumer migration. Gia hạn chỉ khi có approver, lý do và expiry mới; nếu không, lập kế hoạch remediation hoặc dừng release.

### Tình huống G — Dashboard adoption 95% nhưng vẫn có incident incompatibility

Dashboard đếm số contract files thay vì boundaries được enforce.

**Phân tích:** Đổi denominator sang critical boundaries và tách Configured/Executed/Enforced/Operational. Đối chiếu incident với missing consumer, weak matcher hoặc stale deployment record.

### Tình huống H — Upgrade Pact/SCC làm hàng loạt tests fail

Toolchain upgrade và contract changes được merge cùng lúc.

**Phân tích:** Tách nguồn thay đổi bằng pilot/canary upgrade, pin versions, so sánh generated artifacts và reports. Không rollback contracts nếu chưa xác định lỗi do toolchain hay behavior change.

### Tình huống I — Contract cũ không có traffic nhưng vẫn còn consumer version deployed

Provider muốn xóa endpoint/event cũ.

**Phân tích:** Traffic thấp không chứng minh consumer không còn phụ thuộc. Kiểm tra deployment inventory, consumer ownership và support policy; deprecate, migrate và retire có kiểm soát.

### Tình huống J — Gate UNKNOWN do Broker outage

Broker không phản hồi trong release window.

**Phân tích:** UNKNOWN không phải PASS. Áp dụng fail-closed hoặc exception process có kiểm soát, ghi evidence thay thế, approver và expiry; khôi phục Broker và reconcile records sau đó.

## 30. Kết luận

Một chương trình contract testing được xem là hoàn tất khi có thể chứng minh consumer behavior đã được mô tả, provider implementation đã được xác minh, evidence gắn với immutable versions, compatibility được kiểm tra trước deploy và deployment inventory phản ánh thực tế. Pact/Pact Broker và Spring Cloud Contract có thể cùng tham gia nhưng cần giữ rõ sự khác nhau giữa Pact documents/verification records và SCC stub artifacts/generated tests.

Hãy dùng checklist theo service và theo boundary, phân biệt Configured/Executed/Enforced/Operational, giao ownership rõ ràng, theo dõi metrics có denominator đáng tin cậy và mở rộng theo risk score. Pilot chỉ nên chuyển sang Enforced khi evidence và failure paths đã được thử. Khi chương trình được vận hành bằng review cadence, exception expiry, version provenance và kế hoạch migration, contract testing trở thành một phần của release governance thay vì một nhóm test rời rạc.

