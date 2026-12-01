# Thử nghiệm giải pháp bằng cùng hành trình và tiêu chí nghiệm thu

Khi lựa chọn một giải pháp cho Internal Developer Platform (IDP), nhóm nền tảng có thể cân nhắc tự xây dựng, mở rộng công cụ hiện có, dùng sản phẩm thương mại hoặc tích hợp một dự án mã nguồn mở. Demo của từng nhà cung cấp thường dùng dữ liệu, môi trường và kịch bản thuận lợi riêng. Một giải pháp có giao diện đẹp có thể mất nhiều bước để hoàn tất provisioning; một giải pháp khác có thể chạy nhanh nhưng thiếu audit, rollback hoặc khả năng vận hành khi dependency lỗi. Nếu mỗi ứng viên được thử theo một cách khác nhau, kết quả so sánh sẽ phản ánh chất lượng demo nhiều hơn khả năng đáp ứng nhu cầu thật.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để lựa chọn giải pháp có căn cứ, cần cho các ứng viên đi qua cùng một hành trình đại diện, dùng cùng dữ liệu và môi trường tương đương, rồi đánh giá theo cùng tiêu chí nghiệm thu. Bài viết trình bày cách xây dựng test protocol công bằng, xác định acceptance criteria, chạy PoC/pilot, thu thập bằng chứng về chức năng và vận hành, phân tích trade-off, chấm điểm có kiểm soát và ghi lại quyết định có thể kiểm chứng.

## 1. Vì sao phải thử nghiệm bằng cùng hành trình?

Một giải pháp IDP thường bao gồm nhiều capability: catalog, template, self-service API, workflow orchestration, provider integration, identity, policy, secrets, deployment và observability. Một bài demo chỉ tập trung vào một capability có thể bỏ qua phần quan trọng nhất: developer có hoàn thành công việc đầu-cuối hay không.

Thử nghiệm bằng cùng hành trình tạo ra một cơ sở so sánh chung. Mỗi ứng viên phải giải quyết cùng problem statement, nhận cùng input, thực hiện cùng các bước và chứng minh cùng kết quả. Khi đó, khác biệt về số bước, thời gian, độ ổn định, mức can thiệp thủ công và chi phí vận hành mới có ý nghĩa.

### 1.1. Demo thành phần không chứng minh được journey

Một portal có thể hiển thị catalog rất tốt nhưng không tạo được resource. Một provider adapter có thể gọi API thành công nhưng không xử lý idempotency khi timeout. Một pipeline có thể deploy ứng dụng nhưng không đăng ký ownership, secret reference hoặc runbook vào catalog.

Do đó, kiểm thử lựa chọn giải pháp cần trả lời câu hỏi: với cùng nhu cầu của developer, giải pháp có đưa service từ request hợp lệ đến trạng thái sẵn sàng sử dụng, có thể hỗ trợ và quản lý theo policy hay không?

### 1.2. Những kết quả cần thu được

- Xác định ứng viên nào đáp ứng các yêu cầu bắt buộc.
- So sánh chất lượng outcome trên cùng workload và điều kiện.
- Phát hiện khoảng trống cần customization hoặc quy trình thủ công.
- Đo thời gian, effort, lỗi, khả năng phục hồi và chi phí.
- Đánh giá mức phù hợp với architecture, security và operating model.
- Xác định rủi ro, dependency, lock-in và chi phí vòng đời.
- Có bằng chứng để quyết định chọn, thử thêm, kết hợp hoặc loại bỏ ứng viên.

### 1.3. Cùng hành trình không có nghĩa mọi ứng viên phải có kiến trúc giống nhau

Một ứng viên có thể dùng workflow engine, ứng viên khác dùng controller hoặc pipeline. Không cần ép chúng triển khai cùng cách. Điều cần thống nhất là input, outcome, điều kiện kiểm thử và cách đo. Khác biệt kiến trúc được ghi nhận như bằng chứng về trade-off.

## 2. Bắt đầu từ vấn đề và outcome cần đạt

Trước khi chọn sản phẩm hoặc công nghệ, cần mô tả vấn đề mà IDP phải giải quyết. Nếu chưa rõ problem statement, nhóm có thể tối ưu theo danh sách tính năng hoặc sở thích kỹ thuật.

### 2.1. Mô tả người dùng và công việc

Xác định persona chính và nhiệm vụ cụ thể. Ví dụ developer của một team sản phẩm muốn tạo service Go mới, có repository, pipeline, runtime namespace, database, workload identity và deployment mẫu. Service owner cần biết owner, endpoint, dashboard và cách hỗ trợ sau khi tạo.

### 2.2. Ghi nhận quy trình hiện tại

Mô tả các bước hiện tại: mở ticket, chờ approval, tạo repository, yêu cầu database, cấu hình secret, tạo pipeline, deploy và nhờ platform engineer xác minh. Đo baseline về elapsed time, số lần chuyển công cụ, thao tác thủ công, lỗi và support effort.

### 2.3. Viết outcome thay vì solution statement

Ví dụ:

> Một developer được quyền có thể tạo service mới theo chuẩn tổ chức, nhận resource và pipeline đã cấu hình, triển khai artifact đầu tiên và xác minh endpoint sẵn sàng mà không cần platform engineer thực hiện thủ công các bước thường lệ.

Outcome này mở cho nhiều giải pháp khác nhau. “Chúng ta cần mua sản phẩm X” hoặc “chúng ta cần dùng framework Y” là lựa chọn giải pháp, không phải problem statement.

### 2.4. Xác định phạm vi thử nghiệm

PoC nên kiểm tra một tập capability đủ đại diện để phân biệt ứng viên. Không cần tái tạo toàn bộ platform production trong vài ngày. Tuy nhiên, không thu hẹp đến mức chỉ kiểm tra giao diện hoặc một API đơn lẻ.

## 3. Chọn các ứng viên cần so sánh

Danh sách ứng viên có thể gồm build, buy, adopt hoặc extend. Cần mô tả rõ mỗi ứng viên là sản phẩm hoàn chỉnh, framework, dịch vụ cloud hay tập hợp nhiều thành phần.

### 3.1. Các hướng lựa chọn phổ biến

| Hướng | Ví dụ phạm vi | Câu hỏi cần làm rõ |
|---|---|---|
| Build | Tự phát triển portal, API và workflow | Có đủ năng lực product/engineering để duy trì lâu dài không? |
| Buy | Dùng sản phẩm IDP thương mại | License, data residency, extension và exit path thế nào? |
| Adopt open source | Triển khai framework/dự án mã nguồn mở | Support, upgrade, security response và integration do ai sở hữu? |
| Extend existing tools | Mở rộng CI/CD, Git portal hoặc cloud platform hiện tại | Có tạo trải nghiệm thống nhất và ownership rõ không? |
| Compose | Kết hợp catalog, workflow engine, policy và provider adapters | Contract và vận hành giữa các thành phần có kiểm soát được không? |

### 3.2. Shortlist theo yêu cầu bắt buộc

Trước PoC, kiểm tra các điều kiện loại trừ như deployment model, identity integration, audit, region/data residency, API access, provider support và license. Không cần dành thời gian thử sâu một ứng viên đã vi phạm hard requirement.

### 3.3. Mô tả cấu hình ứng viên

Với mỗi ứng viên, ghi version, edition, plugin, extension, infrastructure requirement, license tier và cấu hình cần thiết. Nếu một ứng viên cần module trả phí để đáp ứng acceptance criteria, chi phí đó phải được đưa vào thử nghiệm và TCO.

### 3.4. Ghi nhận mức hỗ trợ

Phân biệt capability native, plugin chính thức, plugin cộng đồng, customization do team tự viết và thao tác thủ công. Không gộp tất cả thành “được hỗ trợ” vì chi phí bảo trì và rủi ro khác nhau.

## 4. Thiết kế một hành trình tham chiếu chung

Hành trình tham chiếu là kịch bản mà mọi ứng viên phải thực hiện. Nó cần đủ thực tế để bộc lộ integration và operating concerns nhưng đủ nhỏ để lặp lại.

### 4.1. Journey mẫu: tạo và deploy một service

1. Developer đăng nhập bằng identity được cấp.
2. Tìm golden path phù hợp trong catalog.
3. Khai báo service name, owner team, environment và profile.
4. Xem estimate, quota, policy và điều kiện approval.
5. Submit request và nhận operation ID.
6. Tạo repository, branch protection và pipeline.
7. Provision runtime/database/network resource.
8. Thiết lập workload identity và secret reference.
9. Build artifact, chạy kiểm tra và deploy.
10. Xác minh readiness, endpoint và smoke test.
11. Cập nhật service catalog, dashboard, runbook và ownership.
12. Developer có thể thực hiện một thay đổi nhỏ và deploy lại.

### 4.2. Bao gồm một nhánh lỗi có kiểm soát

Ngoài happy path, chọn ít nhất một tình huống lỗi có thể phân biệt ứng viên, chẳng hạn provider timeout sau khi resource đã được tạo, quota bị từ chối, secret permission sai hoặc deployment readiness thất bại. Kiểm tra cách giải pháp hiển thị trạng thái, retry, tránh duplicate và phục hồi.

### 4.3. Journey phải đại diện cho nhu cầu thực

Chọn service, runtime và resource profile có trong roadmap của module. Không chọn ví dụ quá đơn giản chỉ vì một ứng viên demo tốt với nó. Nếu có nhiều persona quan trọng, có thể xây dựng một journey chính và một vài scenario phụ.

### 4.4. Chốt preconditions và terminal state

Mọi ứng viên phải bắt đầu với cùng identity, quyền, template inputs, resource limits và dependency readiness. Kết thúc khi cùng readiness contract đạt. `202 Accepted`, job queued hoặc resource tồn tại riêng lẻ không được xem là journey thành công.

## 5. Chuẩn hóa môi trường, dữ liệu và điều kiện thử nghiệm

Kết quả so sánh chỉ đáng tin khi môi trường và dữ liệu không tạo lợi thế không công bằng cho một ứng viên.

### 5.1. Môi trường tương đương

- Cùng provider account/project hoặc sandbox có giới hạn tương đương.
- Cùng region/zone và resource quota.
- Cùng network, DNS, identity provider và secret manager.
- Cùng version runtime, base image và artifact registry.
- Cùng mức tải hoặc concurrency khi đo performance.
- Cùng thời điểm hoặc cửa sổ thử nghiệm đủ gần để giảm ảnh hưởng capacity/pricing drift.

Nếu không thể dùng môi trường giống hệt, ghi rõ khác biệt và cách nó có thể ảnh hưởng kết quả.

### 5.2. Dữ liệu kiểm thử

Chuẩn bị một bộ input cố định: service name, owner team, environment, template version, resource profile, quota, policy và artifact. Dùng dữ liệu synthetic, không dùng production secrets hoặc customer payload.

### 5.3. Tài khoản và quyền

Dùng cùng role/permission scope cho developer, approver và platform operator. Nếu ứng viên yêu cầu quyền rộng hơn để thực hiện một bước, ghi nhận đây là finding về least privilege. Không âm thầm cấp admin cho một ứng viên để PoC chạy được.

### 5.4. Cấu hình và version freeze

Ghi version của sản phẩm, plugin, provider adapter, policy bundle, template và test harness. Trong một vòng so sánh, tránh thay đổi cấu hình giữa các lần chạy trừ khi đang thực hiện một test có chủ đích.

### 5.5. Chi phí thử nghiệm

Đặt budget, quota, TTL và cleanup policy. Tất cả resource tạo ra cần có test run ID và owner. Kiểm tra chi phí license, compute, storage, egress, support và thời gian engineering.

## 6. Xây dựng acceptance criteria trước khi chạy PoC

Acceptance criteria mô tả điều kiện có thể kiểm chứng để kết luận một capability đạt yêu cầu. Tiêu chí phải được chốt trước khi nhìn thấy kết quả nhằm tránh thay đổi thước đo để hợp thức hóa ứng viên yêu thích.

### 6.1. Nhóm tiêu chí

| Nhóm | Câu hỏi nghiệm thu | Bằng chứng |
|---|---|---|
| Functional | Developer có hoàn thành journey không? | Operation state, resource, deployment và smoke result |
| Developer experience | Workflow có dễ tìm, dễ hiểu và ít thao tác thủ công không? | Task observation, completion time, feedback |
| Integration | Có kết nối đúng provider, Git, CI/CD, identity và secrets không? | Contract/integration test và resource references |
| Security | Quyền, secret, audit và policy có đạt baseline không? | Permission test, audit event, security review |
| Reliability | Retry, timeout, failover và recovery có an toàn không? | Failure injection và recovery evidence |
| Performance | Thời gian và throughput có đáp ứng mục tiêu không? | p50/p95, queue wait, API latency |
| Operability | Có dashboard, logs, traces, alert và runbook không? | Operator walkthrough và incident exercise |
| Cost | License, infrastructure và maintenance có chấp nhận được không? | Estimate, actual test cost và TCO model |
| Extensibility | Có thể thêm template/provider/policy mà không fork khó duy trì không? | Extension exercise và upgrade test |
| Portability/exit | Có thể export metadata, config và resource references không? | Export/restore/exit exercise |

### 6.2. Tiêu chí định lượng và định tính

Định lượng có thể gồm completion rate, time-to-usable, number of manual steps, error rate, API latency, cost và recovery time. Định tính có thể gồm mức độ dễ hiểu, độ rõ trạng thái, khả năng tự xử lý và chất lượng tài liệu.

### 6.3. Hard gates và scored criteria

Một số yêu cầu là bắt buộc: identity integration, audit, secret handling, data residency hoặc khả năng rollback an toàn. Vi phạm hard gate có thể loại ứng viên dù tổng điểm các tiêu chí khác cao.

Các tiêu chí có thể đánh đổi như UX, extensibility, time-to-integrate và TCO có thể chấm điểm có trọng số. Không để điểm trung bình che một rủi ro không thể chấp nhận.

### 6.4. Definition of done cho journey

Ví dụ journey được nghiệm thu khi repository và resource đúng owner; policy và secret access đạt; artifact đúng digest được deploy; endpoint và smoke test thành công; catalog có metadata; operation ở terminal state hợp lệ; logs/metrics/traces có thể tra cứu; cleanup hoàn tất.

## 7. Viết test protocol để mọi ứng viên được thử như nhau

Test protocol là hướng dẫn thực thi có thể lặp lại. Nó quy định ai làm, dùng dữ liệu nào, bước nào phải thực hiện, đo ở đâu và lưu bằng chứng gì.

### 7.1. Nội dung protocol

- Mục tiêu và phạm vi.
- Candidate/version/configuration.
- Environment, account, region và quota.
- Test identity và role.
- Input dataset và preconditions.
- Journey steps và expected outputs.
- Acceptance criteria và hard gates.
- Timing/measurement method.
- Failure scenarios và expected recovery.
- Cleanup/teardown.
- Evidence location và reviewer.

### 7.2. Thực hiện cùng thứ tự và cùng mức hỗ trợ

Nếu có vendor hoặc expert hỗ trợ, ghi lại thời lượng và loại hỗ trợ. Không để một ứng viên được chuyên gia cấu hình trực tiếp trong khi ứng viên khác chỉ có tài liệu. Có thể chạy hai vòng: vòng self-service với tài liệu công khai và vòng assisted với mức hỗ trợ được chuẩn hóa.

### 7.3. Lặp lại đủ số lần

Một lần chạy thành công không chứng minh độ ổn định. Với timing/performance, chạy nhiều lần và báo phân phối. Với functional journey, lặp lại cả lần đầu và lần thứ hai để xem template reuse, idempotency và repeatability.

### 7.4. Đảo thứ tự ứng viên khi có thể

Nếu luôn thử ứng viên A trước và B sau, nhóm có thể học được từ lần đầu hoặc môi trường có thể thay đổi. Luân phiên thứ tự hoặc chạy trong cửa sổ gần nhau để giảm order effect.

### 7.5. Ghi deviations

Nếu cần thêm plugin, script, permission hoặc bước thủ công ngoài protocol, ghi deviation và effort. Không sửa kết quả để mọi ứng viên trông như đáp ứng native.

## 8. Kiểm tra chức năng theo cùng acceptance criteria

Functional testing xác nhận các capability được cam kết hoạt động đúng và kết quả nhất quán.

### 8.1. Request và identity

- Developer được phép có thể submit request.
- Actor không đủ quyền bị từ chối ở server side.
- Owner/team/environment được kiểm tra.
- Quota và policy decision có reason code.
- Request trùng có idempotency behavior rõ.

### 8.2. Provisioning và catalog

- Resource được tạo trong đúng account/project/namespace/region.
- Resource ID, owner, service ID và tags được lưu chính xác.
- Catalog hiển thị lifecycle, dependency và resource references.
- Không có duplicate resource khi retry.
- Desired state và actual state hội tụ theo contract.

### 8.3. Delivery và readiness

- Artifact được build và gắn digest/provenance.
- Deployment dùng đúng artifact và environment.
- Rollout hoàn tất theo policy.
- Readiness và smoke test đại diện thành công.
- Developer nhận endpoint, dashboard, runbook và support route.

### 8.4. Repeatability

Chạy lại journey cho service thứ hai hoặc cùng template với tên khác. Xác minh không có hard-coded resource name, shared state hoặc phụ thuộc thao tác thủ công không được tài liệu hóa.

## 9. Kiểm tra failure handling và resilience

Một IDP đáng tin cần xử lý lỗi provider và control plane mà không tạo resource mồ côi hoặc trạng thái sai.

### 9.1. Failure scenarios chung

- Provider API timeout trước khi tạo resource.
- Provider tạo resource nhưng response bị mất.
- Queue hoặc worker unavailable.
- Quota/policy từ chối request.
- Secret manager không cấp được reference/access.
- Catalog update thất bại sau provisioning.
- Deployment rollout lỗi hoặc readiness timeout.
- Duplicate event hoặc request retry.
- Hủy operation giữa workflow.

### 9.2. Expected behavior

Với từng lỗi, protocol cần xác định trạng thái mong đợi, thông báo cho developer, retry policy, idempotency, compensation và ai cần hành động. Không đánh giá ứng viên chỉ theo việc nó có thể “retry”; cần xác minh retry an toàn.

### 9.3. Recovery và cleanup

Đo thời gian phục hồi, khả năng tiếp tục operation, số thao tác operator cần thực hiện và resource còn sót. Kiểm tra rollback hoặc roll-forward path, đặc biệt với stateful resource.

### 9.4. Chaos có phạm vi

Chỉ inject failure trong sandbox/PoC có giới hạn. Đặt stop condition, owner và cleanup. Không gây lỗi trên production để chứng minh một ứng viên có khả năng chịu lỗi.

## 10. Đánh giá security và governance

Security là hard gate cho một platform có quyền tạo, sửa và xóa hạ tầng. Cần kiểm tra bằng cùng threat scenarios và permission model.

### 10.1. Identity và least privilege

- SSO/federation và group mapping.
- Workload identity và short-lived credentials.
- Scope theo team, service và environment.
- Separation of duties giữa requester và approver.
- Revocation khi user/team/service rời hệ thống.

### 10.2. Secrets và certificates

- Secret value nằm trong secret manager phù hợp.
- Catalog/API/log chỉ giữ reference và metadata cần thiết.
- Rotation và revocation được kiểm thử.
- Certificate chain, expiry và trust được xác minh.
- Không có plaintext secret trong test artifact hoặc audit event.

### 10.3. Policy, approval và audit

- Policy as code hoặc decision process có version.
- Enforcement ở server/control plane.
- Approval có actor, reason, timestamp và scope.
- Audit ghi actor, operation, resource và outcome.
- Policy fail-closed/fallback behavior được xác định.

### 10.4. Supply chain

Kiểm tra image/artifact signing, SBOM, provenance, dependency scanning, plugin trust và update mechanism theo baseline của tổ chức. Ghi rõ capability nào native và capability nào cần tích hợp ngoài.

### 10.5. Data protection và tenancy

Kiểm tra tenant isolation, encryption, data residency, retention, backup và quyền truy cập logs/traces. Một ứng viên không vượt qua hard security requirement không thể bù bằng UX tốt.

## 11. Đo developer experience và mức tự phục vụ

Developer experience cần được đo trên cùng persona và task. Không chỉ đánh giá giao diện bằng cảm nhận của người demo.

### 11.1. Các chỉ số

- Time-to-usable từ request đến readiness contract.
- Số bước và số lần chuyển công cụ.
- Tỷ lệ journey hoàn tất mà không cần hỗ trợ.
- Tỷ lệ retry, abandonment và manual intervention.
- Thời gian tìm capability và hiểu trạng thái.
- Mức độ tự tin rằng resource đã được cấu hình đúng.
- Chất lượng error message, docs và next action.

### 11.2. Task-based usability test

Cho developer cùng persona thực hiện cùng task mà không hướng dẫn từng bước. Ghi nhận thời gian, lỗi, câu hỏi, workaround và điểm cần trợ giúp. Có thể dùng cùng nhóm tester qua các ứng viên nhưng cần luân phiên thứ tự và ghi nhận learning effect.

### 11.3. First-use và repeat-use

Đánh giá cả lần đầu và lần sử dụng lại. Một sản phẩm có thể cần setup ban đầu dài nhưng sau đó rất nhanh; hoặc demo đầu dễ nhưng mỗi lần tạo service lại cần thao tác thủ công. Cả hai trải nghiệm đều quan trọng.

### 11.4. Phản hồi định tính

Sau task, hỏi điều gì rõ, điều gì gây bất ngờ, bước nào thiếu thông tin và người dùng có tin output không. Ghi quote/observation có ngữ cảnh, không chỉ một điểm satisfaction tổng thể.

## 12. Đánh giá performance, scalability và reliability

Thử nghiệm cần phản ánh tải dự kiến và growth path. Một PoC một developer không đủ chứng minh khả năng phục vụ hàng trăm team.

### 12.1. Performance dimensions

- API latency và throughput.
- Queue wait và operation completion time.
- Provisioning concurrency.
- Catalog search/read latency.
- Controller reconcile delay.
- Time-to-usable p50/p95.
- Recovery time sau dependency failure.

### 12.2. Load profile

Xây workload profile chung: số request đồng thời, burst, steady-state, resource mix và kích thước catalog. Không dùng load cao hơn khả năng của provider sandbox cho một ứng viên nhưng không cho ứng viên khác.

### 12.3. Reliability evidence

Kiểm tra HA của control plane, database/queue durability, backup/restore, retry, rate limiting và graceful degradation. Ghi failure mode nào được kiểm tra và failure mode nào chưa nằm trong PoC.

### 12.4. Scalability không chỉ là scale API

Xem xét worker pool, provider API quota, queue backlog, state store, plugin runtime, catalog index và support capacity. Một API scale ngang nhưng workflow queue bị nghẽn vẫn không đáp ứng growth.

## 13. Đánh giá operability và khả năng duy trì

Giải pháp phải có người vận hành, hỗ trợ và nâng cấp sau PoC. Cần thử các công việc mà operator thực sự phải làm.

### 13.1. Operator walkthrough

Yêu cầu operator thực hiện:

- Tìm operation đang pending và xác định phase bị kẹt.
- Tra cứu trace/log bằng operation ID.
- Xử lý retry hoặc replay an toàn.
- Reconcile resource drift.
- Rollback một template/plugin release.
- Rotate credential và revoke access.
- Restore state hoặc khôi phục sau dependency outage.

### 13.2. Observability

Kiểm tra logs có cấu trúc, metrics, traces, audit, dashboard và alert. Alert cần có owner, severity và runbook. Không chấp nhận một giải pháp chỉ có log debug trên máy developer.

### 13.3. Upgrade và compatibility

Thử nâng version sản phẩm, plugin và schema trong môi trường PoC. Kiểm tra backward compatibility, migration, rollback và thời gian downtime. Ghi rõ ai chịu trách nhiệm cập nhật dependency.

### 13.4. Support model

Đánh giá support tier, response target, escalation, release cadence, vulnerability handling, community health hoặc vendor roadmap. Với open source, cần xác định năng lực nội bộ thay thế phần support không có.

### 13.5. Bus factor và knowledge transfer

Đánh giá mức độ phụ thuộc vào một chuyên gia hoặc một nhóm nhỏ. Kiểm tra tài liệu, training, API clarity và khả năng team khác vận hành. Một customization chỉ một người hiểu là rủi ro maintainability.

## 14. So sánh chi phí và total cost of ownership

Giá license hoặc thời gian xây ban đầu không phản ánh đầy đủ chi phí. Cần tính cả vận hành, customization, support, upgrade và exit.

### 14.1. Các thành phần TCO

| Thành phần | Ví dụ |
|---|---|
| Acquisition | License, subscription, implementation fee |
| Build/integration | Engineering, adapter, migration và automation |
| Infrastructure | Compute, storage, database, queue, network |
| Operations | On-call, monitoring, backup, incident response |
| Maintenance | Upgrade, patch, compatibility và bug fixing |
| Support | Vendor support, training, professional services |
| Adoption | Onboarding, documentation, migration và change management |
| Exit | Export, replacement, data migration và contract termination |

### 14.2. So sánh cùng phạm vi và kỳ hạn

Dùng cùng số team, service, environment, workload và thời hạn phân tích. Ghi giả định growth, discount, support tier và currency. Tách chi phí một lần với recurring cost.

### 14.3. Chi phí customization

Ghi số extension/plugin/script cần tự duy trì, số giờ engineering và mức độ phụ thuộc API riêng. Một giải pháp có license thấp nhưng cần nhiều fork có thể có TCO cao hơn.

### 14.4. Chi phí cơ hội

Thời gian xây/duy trì IDP là thời gian không dùng cho reliability, security hoặc product capability khác. Ghi nhận opportunity cost và năng lực cần giữ trong dài hạn.

### 14.5. Sensitivity analysis

Tính low/base/high scenario cho số team, số service, growth, license tier và maintenance effort. Không đưa ra một con số TCO duy nhất khi các giả định chưa chắc chắn.

## 15. Kiểm tra extensibility, portability và lock-in

IDP sẽ thay đổi theo nhu cầu tổ chức. Giải pháp cần mở rộng được mà không khiến mỗi yêu cầu mới phải fork core hoặc phụ thuộc sâu vào một vendor.

### 15.1. Extension exercise

Thử thêm một resource profile, template parameter, provider adapter hoặc policy rule. Đo thời gian, số file cần thay đổi, mức độ cần fork và cách kiểm thử. Kiểm tra extension có survive upgrade không.

### 15.2. API và data portability

Kiểm tra export service metadata, ownership, resource references, templates, policy configuration và audit data theo quyền. Ghi format, completeness và phụ thuộc vào proprietary schema.

### 15.3. Exit exercise

Không cần thực hiện migration toàn diện trong PoC, nhưng nên xác minh có thể lấy dữ liệu và cấu hình ra, xác định các resource cần handoff và hiểu cách thay thế control plane. Nếu không thể export, ghi rõ rủi ro và biện pháp giảm thiểu.

### 15.4. Lock-in không chỉ là dữ liệu

Lock-in còn nằm ở workflow DSL, plugin API, identity model, policy language, proprietary metadata và kỹ năng đội ngũ. Đánh giá chi phí chuyển đổi các lớp này, không chỉ khả năng export database.

## 16. Phương pháp chấm điểm và tổng hợp bằng chứng

Sau khi chạy protocol, nhóm có thể dùng scorecard để so sánh. Điểm số giúp cấu trúc thảo luận; evidence và hard gates vẫn quyết định tính hợp lệ.

### 16.1. Scorecard có trọng số

Ví dụ trọng số tham khảo:

| Nhóm tiêu chí | Trọng số ví dụ |
|---|---:|
| Functional journey | 20% |
| Security/governance | 15% |
| Developer experience | 15% |
| Integration/extensibility | 15% |
| Reliability/operability | 15% |
| Performance/scalability | 8% |
| TCO | 7% |
| Portability/exit | 5% |

Trọng số phải được thống nhất trước khi xem điểm. Tổ chức có yêu cầu compliance cao có thể đặt security thành hard gate thay vì chỉ dùng trọng số.

### 16.2. Thang điểm

| Điểm | Diễn giải |
|---:|---|
| 0 | Không đáp ứng hoặc không có bằng chứng |
| 1 | Đáp ứng rất hạn chế, cần workaround lớn |
| 2 | Đáp ứng một phần, cần customization đáng kể |
| 3 | Đáp ứng yêu cầu với cấu hình/tích hợp hợp lý |
| 4 | Đáp ứng tốt, vận hành và mở rộng rõ ràng |
| 5 | Vượt yêu cầu với bằng chứng thực tế và effort duy trì thấp |

### 16.3. Evidence confidence

Gắn mỗi điểm với mức confidence:

- **High:** được xác minh qua test lặp lại trên sandbox/implementation thật.
- **Medium:** được xác minh một phần hoặc cần extension có owner.
- **Low:** dựa trên demo, tài liệu hoặc cam kết chưa được kiểm thử.

Không chấm 5 chỉ vì vendor nói capability nằm trong roadmap. Roadmap chưa phát hành là dependency/risk, không phải bằng chứng hiện có.

### 16.4. Không cộng điểm để bù hard gate

Nếu ứng viên không đáp ứng data residency hoặc không có audit bắt buộc, tổng điểm cao không làm nó trở thành lựa chọn hợp lệ. Ghi `pass/fail` cho hard gates riêng với weighted score.

### 16.5. Ghi trade-off thay vì chỉ xếp hạng

Ứng viên A có thể nhanh triển khai và UX tốt nhưng cần license cao; ứng viên B linh hoạt nhưng cần đội ngũ duy trì; ứng viên C tích hợp tốt với cloud hiện tại nhưng portability thấp. Quyết định cần ghi trade-off và điều kiện chấp nhận.

## 17. Tổ chức PoC và pilot theo từng giai đoạn

PoC giúp kiểm tra giả thuyết kỹ thuật; pilot kiểm tra khả năng sử dụng trong công việc thật với phạm vi hạn chế. Không nên gọi một demo có vendor hỗ trợ là pilot production-ready.

### 17.1. Phase A — Desk screening

Đọc tài liệu, architecture, security docs, license và support model. Loại ứng viên không đáp ứng hard requirements. Ghi câu hỏi chưa được xác minh.

### 17.2. Phase B — Controlled PoC

Chạy cùng journey và test protocol trên sandbox. Thu thập timing, output, failure behavior, operator effort và TCO inputs. Mọi workaround phải được ghi lại.

### 17.3. Phase C — Technical validation

Kiểm tra sâu security, reliability, scale, upgrade, extension và recovery. Có thể dùng failure injection và load profile có kiểm soát.

### 17.4. Phase D — Consumer pilot

Cho một số team đại diện thực hiện task thật trong môi trường giới hạn. Theo dõi adoption, support, developer feedback và post-use issues. Có support owner và rollback path.

### 17.5. Phase E — Decision review

Tổng hợp hard gates, scorecard, evidence confidence, TCO, risk register và feedback. Quyết định chọn, chọn có điều kiện, thử thêm, kết hợp hoặc không chọn ứng viên nào.

### 17.6. Entry/exit criteria

Mỗi phase cần tiêu chí vào và ra. Ví dụ PoC chỉ bắt đầu khi environment và acceptance criteria đã sẵn sàng; pilot chỉ bắt đầu khi security/reliability gate và rollback plan đạt.

## 18. Ví dụ: so sánh ba phương án cho golden path tạo service

Giả sử tổ chức cân nhắc ba phương án:

- **A — Extend existing CI/CD portal:** tận dụng Git provider và pipeline đang dùng.
- **B — Adopt IDP framework:** dùng catalog/workflow framework, tự xây provider adapters và policy integration.
- **C — Buy managed platform:** dùng sản phẩm thương mại có portal, catalog và workflow engine.

### 18.1. Hành trình chung

Developer tạo `orders-api` từ template Go, chọn staging, database PostgreSQL profile nhỏ, runtime Kubernetes, workload identity và pipeline deploy. Kết quả cần có repository, resource, secret reference, deployment, endpoint ready, catalog metadata và runbook.

### 18.2. Acceptance criteria chung

| ID | Tiêu chí | Loại |
|---|---|---|
| AC-01 | Developer hợp lệ hoàn tất journey không cần operator thao tác trực tiếp | Hard functional |
| AC-02 | Actor không đủ quyền bị từ chối và có audit event | Hard security |
| AC-03 | Resource có owner, tag và provider ID chính xác | Hard governance |
| AC-04 | Secret value không xuất hiện trong catalog/log/API response | Hard security |
| AC-05 | Retry sau provider timeout không tạo duplicate database | Hard reliability |
| AC-06 | Endpoint và smoke test đạt trước khi trạng thái ready | Hard functional |
| AC-07 | p95 time-to-usable đạt ngưỡng mục tiêu của pilot | Scored/performance |
| AC-08 | Operator tìm được operation lỗi bằng correlation ID và runbook | Scored/operability |
| AC-09 | Thêm resource profile mới không cần fork core | Scored/extensibility |
| AC-10 | TCO 3 năm nằm trong budget range đã thống nhất | Hard/financial threshold |

### 18.3. Bảng kết quả minh họa

| Tiêu chí | A — CI/CD portal | B — IDP framework | C — Managed platform |
|---|---|---|---|
| Journey completion | Đạt sau custom workflow | Đạt | Đạt |
| Security hard gates | Đạt sau bổ sung policy integration | Đạt | Cần xác minh audit export |
| Time-to-usable p95 | 18 phút | 14 phút | 11 phút |
| Manual steps | 4 | 2 | 1 |
| Extension effort | Cao hơn khi thêm provider | Trung bình | Thấp với plugin được hỗ trợ |
| Operator recovery | Dựa nhiều vào pipeline logs | Có workflow/trace view | Có managed console, export cần kiểm tra |
| TCO | Engineering cost cao, license thấp | Engineering/support trung bình | License cao hơn, maintenance nội bộ thấp hơn |
| Portability | Tương đối tốt | Tốt nếu giữ contract trung lập | Cần kiểm tra proprietary workflow/data |

Các kết quả là ví dụ giả định để minh họa cách trình bày, không phải benchmark sản phẩm thực tế. Nếu C chưa chứng minh audit export, hard gate vẫn ở trạng thái pending và không thể được coi là pass.

### 18.4. Diễn giải kết quả

A tận dụng hệ thống hiện có và có thể giảm chi phí mua sắm, nhưng customization và support effort cao hơn. B có thể cân bằng extensibility và control nhưng cần đầu tư đội ngũ platform. C rút ngắn time-to-usable trong thử nghiệm nhưng cần làm rõ portability, audit export và license growth.

### 18.5. Quyết định có điều kiện

Nhóm có thể chọn B để pilot nếu security hard gates đã đạt và có owner duy trì framework; hoặc tiếp tục xác minh C nếu audit/exit criteria là điều kiện bắt buộc. Không nên chọn C chỉ vì nó nhanh nhất trong một lần demo khi một hard gate còn chưa có bằng chứng.

## 19. Decision record và governance sau thử nghiệm

Kết quả PoC cần được lưu thành decision record để người khác hiểu tại sao chọn một hướng, điều kiện nào đã được kiểm tra và rủi ro nào còn tồn tại.

### 19.1. Nội dung decision record

- Problem statement và outcome mục tiêu.
- Candidate list và version/configuration.
- Journey/test protocol và acceptance criteria.
- Environment/data/identity assumptions.
- Hard gate results.
- Scorecard và evidence confidence.
- TCO assumptions và sensitivity.
- Findings, deviations và unresolved risks.
- Consumer/operator feedback.
- Decision, rationale và alternatives rejected.
- Conditions, owner, deadline và review date.
- Pilot scope, rollout/rollback và success metrics.

### 19.2. YAML decision record minh họa

```yaml
apiVersion: platform.example.io/v1
kind: SolutionDecision
metadata:
  decisionId: ADR-IDP-012
  date: "2026-12-01"
spec:
  problem: "Rút ngắn hành trình tạo và deploy service mới"
  journey: "create-go-service-to-ready"
  acceptanceCriteriaVersion: "1.2"
  candidates:
    - id: existing-cicd-portal
      result: conditional
    - id: idp-framework
      result: eligible
    - id: managed-idp
      result: pending-evidence
  selectedCandidate: idp-framework
  decision: "pilot-with-conditions"
  conditions:
    - "Hoàn thiện provider adapter recovery test"
    - "Xác nhận support ownership cho plugin runtime"
  owner: platform-product-team
  reviewAfter: "2027-03-01"
```

Đây là ví dụ minh họa, không phải quyết định thực tế của tổ chức. Record phải phản ánh bằng chứng và người phê duyệt thật.

### 19.3. Điều kiện trước khi mở rộng

Pilot cần đạt acceptance criteria, security/reliability guardrails, consumer feedback và support readiness. Chỉ mở rộng khi capacity và ownership đủ. Nếu điều kiện không đạt, có thể gia hạn pilot, giảm scope hoặc quay lại shortlist.

### 19.4. Review sau quyết định

Sau một khoảng thời gian, so sánh kết quả thực tế với giả định PoC: TCO, adoption, incident, upgrade effort, support load và time-to-usable. Quyết định chọn giải pháp không kết thúc trách nhiệm đánh giá.

## 20. Những sai lầm thường gặp

- **Mỗi ứng viên demo một kịch bản riêng:** không thể so sánh outcome. Dùng cùng journey và input.
- **Chỉ đánh giá giao diện:** bỏ qua provisioning, security, recovery và operations. Chạy đến readiness.
- **Đổi acceptance criteria sau khi xem demo:** tạo bias. Chốt tiêu chí và hard gates trước PoC.
- **Cho một ứng viên dùng admin credentials:** làm sai lệch security result. Dùng cùng role và scope.
- **So sánh môi trường khác nhau:** provider capacity hoặc region tạo lợi thế giả. Chuẩn hóa hoặc ghi deviation.
- **Chỉ chạy một lần:** không thấy timing variance và retry behavior. Lặp lại test cần thiết.
- **Không tính workaround:** capability trông như native dù cần script thủ công. Ghi effort và ownership.
- **Gộp hard gates vào điểm trung bình:** điểm cao che rủi ro bắt buộc. Tách pass/fail.
- **Dùng roadmap vendor như capability hiện tại:** chưa có bằng chứng triển khai. Ghi pending và điều kiện xác minh.
- **Chỉ so license:** bỏ qua engineering, support, upgrade và exit cost. Dùng TCO cùng kỳ hạn.
- **Bỏ qua operator task:** developer UX tốt nhưng trực vận hành khó. Thử recovery/upgrade/runbook.
- **Không kiểm tra lần dùng thứ hai:** PoC đầu có thể cần nhiều hỗ trợ. Đánh giá repeatability.
- **Không ghi evidence confidence:** demo và test thật có giá trị khác nhau. Gắn confidence cho finding.
- **Xếp hạng chỉ theo tổng điểm:** mất trade-off và điều kiện. Ghi rationale và risk register.
- **Không có owner sau PoC:** giải pháp được chọn nhưng không ai chịu trách nhiệm. Gán product/technical/support owner.

## 21. Checklist thử nghiệm giải pháp bằng cùng hành trình

Trước khi kết luận lựa chọn, hãy xác nhận:

- [ ] Problem statement, persona và desired outcome được mô tả rõ.
- [ ] Baseline hiện tại được đo để có điểm so sánh.
- [ ] Shortlist có mô tả version, edition, plugin và customization.
- [ ] Hard requirements và điều kiện loại trừ được thống nhất trước thử nghiệm.
- [ ] Cùng journey, input, artifact, identity và readiness contract được dùng cho mọi ứng viên.
- [ ] Environment, region, quota, provider và test window tương đương hoặc deviation được ghi.
- [ ] Acceptance criteria có thể kiểm chứng và version hóa.
- [ ] Hard gates được tách khỏi weighted score.
- [ ] Test protocol có preconditions, steps, expected outputs, timing và cleanup.
- [ ] Mức vendor/engineering assistance được ghi nhận và chuẩn hóa.
- [ ] Có happy path, negative path, retry và ít nhất một failure scenario quan trọng.
- [ ] Functional result được xác minh từ provider/resource thực tế.
- [ ] Developer usability được đo bằng task-based test và feedback.
- [ ] Security, identity, secret, audit và policy được kiểm tra bằng cùng role.
- [ ] Performance/reliability được thử với workload profile phù hợp.
- [ ] Operator có thể điều tra, recover, upgrade và rollback.
- [ ] Extensibility, portability và exit path được kiểm tra.
- [ ] TCO tính license, integration, infrastructure, support, maintenance và exit.
- [ ] Kết quả có repeatability, evidence confidence và deviations.
- [ ] Decision record ghi rationale, trade-off, unresolved risks và owner.
- [ ] Pilot có entry/exit criteria, support, rollback và success metrics.
- [ ] Có lịch review lại giả định sau khi giải pháp được dùng thực tế.

Thử nghiệm giải pháp bằng cùng hành trình và tiêu chí nghiệm thu giúp nhóm lựa chọn IDP dựa trên kết quả có thể kiểm chứng. Khi mọi ứng viên dùng cùng problem statement, input, môi trường tương đương và readiness contract, khác biệt về trải nghiệm, integration, security, reliability, operability và chi phí mới có thể được đánh giá công bằng. Hard gates bảo vệ các yêu cầu không thể đánh đổi; scorecard và evidence confidence giúp nhìn rõ trade-off; decision record giữ lại lý do và điều kiện. Sau PoC, pilot có phạm vi và rollback rõ ràng sẽ kiểm chứng rằng giải pháp phù hợp với công việc thật và có thể được duy trì như một sản phẩm nền tảng lâu dài.
