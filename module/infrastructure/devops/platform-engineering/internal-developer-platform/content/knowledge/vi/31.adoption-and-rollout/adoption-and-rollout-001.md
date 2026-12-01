# Chọn hành trình đầu tiên theo nhu cầu có giá trị và dễ kiểm chứng

## 1. Vì sao hành trình đầu tiên quyết định adoption của IDP?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. IDP có thể cung cấp service catalog, templates, self-service APIs, policy guardrails, workflow automation, observability và hỗ trợ vận hành. Nhưng việc xây dựng các capability này chưa tự động tạo ra adoption.

Developer chỉ quay lại dùng platform khi nó giúp họ hoàn thành một công việc quan trọng với ít ma sát hơn cách hiện tại. Nếu hành trình đầu tiên quá rộng, phụ thuộc nhiều team, thiếu quyền truy cập hoặc không tạo ra kết quả nhìn thấy được, pilot dễ kéo dài mà không chứng minh được giá trị. Ngược lại, nếu chọn một hành trình nhỏ nhưng có pain lặp lại, đầu ra rõ và có thể đo trước/sau, tổ chức có thể học nhanh rồi mở rộng.

Ví dụ, thay vì bắt đầu bằng mục tiêu “di chuyển toàn bộ developer workflow lên IDP”, nhóm platform có thể chọn hành trình **tạo một service HTTP mới từ template, đăng ký catalog, cấp namespace staging và triển khai bản đầu tiên**. Đây là công việc có điểm bắt đầu/kết thúc, có nhiều bước thủ công hiện tại, có thể chọn một nhóm pilot và đo thời gian từ request đến service ready. Nếu luồng này giảm việc chờ platform ticket, đồng thời áp dụng ownership, security và observability mặc định, giá trị có thể kiểm chứng.

Bài **“Chọn hành trình đầu tiên theo nhu cầu có giá trị và dễ kiểm chứng”** thuộc chương **Triển khai áp dụng** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học xem adoption là một bài toán product discovery và rollout: bắt đầu từ nhu cầu developer, chọn đúng journey, chứng minh kết quả, rồi mới tăng phạm vi.

Sau bài học, người đọc có thể:

1. Phân biệt platform capability, use case và end-to-end developer journey.
2. Thu thập bằng chứng về pain points và nhu cầu thực tế.
3. Đánh giá candidate journeys theo giá trị, tần suất, phạm vi, khả thi và rủi ro.
4. Chọn một journey có đầu ra rõ, phụ thuộc kiểm soát được và phù hợp golden path.
5. Xác định persona, design partners, pilot cohort và sponsor.
6. Đặt baseline, outcome metrics, guardrails và success criteria trước khi rollout.
7. Thiết kế pilot có feedback loop và cách xử lý failure.
8. Quyết định mở rộng, điều chỉnh hoặc dừng journey dựa trên evidence.

> **Nguyên tắc:** Hành trình đầu tiên phải giải quyết một công việc developer thực sự cần làm, tạo giá trị cho cả developer và tổ chức, có thể hoàn thành trong phạm vi kiểm soát được và có bằng chứng để xác nhận kết quả.

## 2. Phân biệt capability, use case và journey

Ba khái niệm này thường bị đánh đồng, khiến nhóm platform chọn việc cần xây thay vì việc developer cần hoàn thành.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Capability | Platform có khả năng gì? | Template service, cấp namespace, deploy |
| Use case | Ai dùng capability để đạt mục tiêu nào? | Team backend tạo service mới cho một sản phẩm |
| Journey | Người dùng đi qua những bước nào từ nhu cầu đến kết quả? | Chọn template → tạo repo → đăng ký catalog → cấp staging → deploy → nhận URL |
| Outcome | Điều gì thay đổi sau journey? | Service ready nhanh hơn, có ownership và telemetry mặc định |
| Adoption | Người dùng có chọn và tiếp tục dùng journey không? | Tỷ lệ service mới dùng golden path và tỷ lệ hoàn thành |

### 2.1. Capability không phải lý do đủ để ưu tiên

Một team có thể muốn xây template engine mới vì đó là công nghệ thú vị. Nhưng nếu developer đang mất nhiều ngày chờ database access, template engine có thể không giải quyết pain cấp bách. Discovery phải bắt đầu từ công việc và kết quả.

### 2.2. Journey phải bao trọn outcome

Một form tạo repository không phải journey hoàn chỉnh nếu developer vẫn phải mở ticket để cấp cloud role, tạo namespace, cấu hình CI và đăng ký catalog. Có thể pilot một phần nhỏ, nhưng phải nói rõ phần nào được tự động hóa và phần nào vẫn là handoff.

### 2.3. Outcome không đồng nghĩa activity

Số template được tạo, số API endpoint hoặc số lần portal được mở là activity. Outcome có thể là giảm lead time, giảm handoffs, tăng deployment success hoặc giảm số lần developer cần trợ giúp.

### 2.4. Một journey có thể dùng nhiều capability

Journey tạo service có thể chạm vào catalog, source control, CI, Kubernetes, secrets và observability. Developer trải nghiệm một công việc liền mạch; platform team phải điều phối nhiều capability ở phía sau.

## 3. Bắt đầu từ developer job và nhu cầu thực

Câu hỏi tốt không phải “team muốn platform có tính năng nào?” mà là “developer đang cố hoàn thành công việc gì, trong hoàn cảnh nào, và điều gì khiến công việc đó chậm hoặc khó?”

### 3.1. Job-to-be-done

Một job có thể mô tả theo cấu trúc:

- Khi [bối cảnh], tôi muốn [hành động], để [kết quả].
- Tôi phải phối hợp với [team/hệ thống] vì [ràng buộc].
- Tôi biết mình hoàn thành khi [bằng chứng/kết quả].

Ví dụ:

“Khi cần mở một service mới cho product checkout, tôi muốn tạo repo, cấu hình CI, đăng ký owner và có môi trường staging, để có thể triển khai feature đầu tiên mà không phải tự tìm từng tài liệu hoặc chờ nhiều ticket.”

Cách diễn đạt này làm rõ người dùng, trigger, việc cần làm và outcome.

### 3.2. Persona và bối cảnh

Một journey có thể khác nhau theo persona:
- Developer mới vào team.
- Senior engineer tạo service mới.
- Team lead chuẩn hóa một nhóm services.
- SRE/platform engineer hỗ trợ provisioning.
- Security/architecture reviewer phê duyệt capability.
- Product owner chịu trách nhiệm cost và service lifecycle.

Không cần tạo persona hư cấu quá chi tiết. Chỉ ghi khác biệt nào làm thay đổi workflow, quyền, thông tin hoặc tiêu chí thành công.

### 3.3. Phân biệt nhu cầu thường xuyên và nhu cầu hiếm

Tần suất quan trọng nhưng không phải yếu tố duy nhất. Một journey diễn ra mỗi ngày có thể tạo tiết kiệm nhỏ mỗi lần; một journey hiếm như production recovery có thể có giá trị rất lớn nếu giảm impact. Đánh giá cả frequency, cost per occurrence và risk reduction.

### 3.4. Xác định trigger và completion

Trigger có thể là:
- Một developer bắt đầu service mới.
- Một team cần môi trường preview cho pull request.
- Một service cần database staging.
- Một team chuẩn bị production release.
- Một service cần onboard vào observability.

Completion phải quan sát được, ví dụ catalog entity tồn tại, resource sẵn sàng, deployment healthy và owner nhận được endpoint. “Request submitted” chưa phải hoàn thành nếu developer chưa thể sử dụng kết quả.

## 4. Khám phá pain points bằng bằng chứng

Không nên chọn journey dựa trên một cuộc họp có nhiều ý kiến hoặc một stakeholder có tiếng nói lớn. Cần kết hợp phỏng vấn, quan sát workflow và dữ liệu vận hành.

### 4.1. Phỏng vấn theo sự kiện gần nhất

Hỏi developer kể lại lần gần nhất họ làm công việc:
- Họ bắt đầu từ đâu?
- Bước nào phải chờ?
- Họ phải hỏi ai?
- Có tài liệu nào không chính xác?
- Bước nào dễ sai hoặc bị từ chối?
- Họ biết request thành công bằng cách nào?
- Họ làm gì khi workflow lỗi?
- Có workaround hoặc script riêng không?

Hỏi về hành vi đã xảy ra thường đáng tin hơn câu hỏi giả định “nếu có portal mới thì bạn có dùng không?”.

### 4.2. Quan sát công việc thực tế

Shadowing một developer hoặc pairing trong một lần tạo service có thể phát hiện:
- Copy/paste từ repository cũ.
- Thay đổi YAML thủ công.
- Chờ quyền IAM hoặc network.
- Tìm đúng owner/approver.
- Chạy lại pipeline vì thiếu secret.
- Tạo ticket để platform team sửa cấu hình.
- Không biết endpoint hoặc logs nằm ở đâu.

Ghi thời gian chờ và thời gian thao tác riêng. Một workflow có thể chỉ cần 20 phút làm việc nhưng mất ba ngày do queue approval.

### 4.3. Dữ liệu vận hành

Có thể khai thác:
- Ticket volume và lead time.
- CI pipeline failure/retry.
- Thời gian cấp môi trường.
- Số lần chuyển giao giữa teams.
- Deployment frequency và change failure rate.
- Support requests lặp lại.
- Tỷ lệ resources thiếu owner/labels.
- Thời gian từ repo creation đến first deployment.
- Số service dùng template chuẩn.

Dữ liệu phải có định nghĩa và thời gian đo rõ; đừng suy luận nguyên nhân chỉ từ correlation.

### 4.4. Evidence log

| Observation | Evidence | Impact | Confidence |
| --- | --- | --- | --- |
| Tạo service mới mất nhiều bước | 6 lần shadowing, 4 ticket | Chờ platform team và copy cấu hình | Cao |
| Team không biết owner của resource | Audit/catalog mismatch | Handoff và cleanup chậm | Trung bình |
| CI fail do thiếu secrets | Pipeline logs của pilot candidates | Rework và retry | Cao |
| Developer không dùng portal | Analytics và interview | UX/fit chưa rõ | Trung bình |

Confidence giúp tránh biến một anecdote thành kết luận chung. Ghi cả evidence trái chiều.

### 4.5. Không chọn pain chỉ vì dễ đo

Một journey có event tracking đơn giản nhưng ít giá trị không nên tự động thắng. Đo lường cần phục vụ quyết định, không quyết định thay nhu cầu.

## 5. Lập bản đồ hành trình hiện tại (as-is)

Trước khi thiết kế to-be, hãy mô tả cách developer hoàn thành công việc hôm nay.

### 5.1. Các bước thường gặp khi tạo service

1. Tìm tài liệu hoặc repository mẫu.
2. Copy repository và chỉnh tên.
3. Tạo pipeline CI.
4. Yêu cầu workload identity, secrets hoặc permissions.
5. Đăng ký service catalog.
6. Mở ticket tạo namespace/network/database.
7. Cấu hình deployment manifests.
8. Tạo dashboards, alerts và runbook.
9. Deploy lên staging.
10. Tìm URL, logs và cách xử lý lỗi.

Không phải mọi tổ chức đều có đủ các bước này. Hãy quan sát quy trình thực tế của pilot candidates.

### 5.2. Service blueprint

| Stage | Developer action | System/team phía sau | Pain hoặc delay |
| --- | --- | --- | --- |
| Discover | Tìm template | Docs/catalog | Không biết template nào còn được hỗ trợ |
| Create | Tạo repo | Source control | Copy cấu hình cũ |
| Register | Khai báo owner | Catalog/identity | Owner field không rõ |
| Provision | Yêu cầu resource | Platform/cloud team | Ticket và approval queue |
| Configure | Thiết lập CI/secrets | CI/IAM | Thiếu quyền hoặc sai secret |
| Deploy | Chạy pipeline | Kubernetes/runtime | Thiếu manifest chuẩn |
| Operate | Tìm logs/alerts | Observability | Không có dashboard mặc định |

### 5.3. Đo thời gian theo stage

Tách:
- Active time: developer thực sự thao tác.
- Wait time: chờ queue, approval hoặc dependency.
- Rework time: sửa lỗi và làm lại.
- Handoff time: thời gian chuyển trách nhiệm.
- End-to-end elapsed time: từ trigger tới outcome.

Nếu chỉ đo active time, có thể bỏ qua phần delay lớn nhất mà IDP cần giải quyết.

### 5.4. Xác định variation

Một team có thể tạo service từ template, team khác copy repo cũ; một workload cần database, workload khác không. Phân loại variants để biết journey nào đủ phổ biến cho golden path và biến thể nào cần extension.

## 6. Tạo danh sách candidate journeys

Candidate nên được viết thành một câu mô tả công việc và kết quả, không chỉ là tên capability.

| Candidate journey | Trigger | Outcome có thể kiểm chứng |
| --- | --- | --- |
| Tạo HTTP service mới | Product cần service mới | Repo/catalog/staging deployment sẵn sàng |
| Tạo preview environment | Pull request mở | Preview URL hoạt động và tự hết hạn |
| Cấp database staging | Team cần persistent data | DB có owner, access và backup policy |
| Onboard service vào observability | Service sắp lên staging/prod | Logs, metrics, alerts và runbook được liên kết |
| Phát hành production | Release được phê duyệt | Deployment hoàn tất, rollout và rollback có evidence |
| Tạo queue/topic | Service cần async messaging | Topic/queue có ACL, quota và ownership |
| Retire service | Service không còn dùng | Resources được xử lý theo retention và audit |

### 6.1. Journey có trigger rõ

Một journey có trigger và completion cụ thể giúp xác định cohort, instrumentation và success criteria. “Cải thiện developer experience” là mục tiêu lớn; “giảm thời gian từ yêu cầu tạo staging database đến connection usable” là candidate có thể kiểm chứng.

### 6.2. Tránh gom nhiều job khác nhau

“Onboard mọi thứ” có thể gồm service creation, access, security review, deployment, monitoring và cost setup. Tách thành journeys có outcome riêng rồi chọn một hành trình có giá trị cao nhất.

### 6.3. Phân biệt journey mới và journey cải thiện

Không nhất thiết chọn workflow chưa từng tồn tại. Có thể chọn một bước có pain lớn trong workflow hiện tại và cải thiện nó, miễn là outcome đủ quan trọng và có thể quan sát.

## 7. Tiêu chí chọn journey đầu tiên

Một candidate tốt cần cân bằng value, reach, feasibility, repeatability, strategic fit và risk.

### 7.1. Giá trị cho developer

- Giảm thời gian chờ.
- Giảm thao tác lặp lại.
- Giảm lỗi cấu hình và rework.
- Giảm số handoffs.
- Giúp developer tự phục vụ mà không cần hiểu mọi chi tiết hạ tầng.
- Cung cấp feedback và trạng thái rõ ràng.
- Làm cho cách làm đúng trở thành cách dễ nhất.

### 7.2. Giá trị cho tổ chức

- Chuẩn hóa ownership và metadata.
- Tăng security/compliance coverage.
- Giảm support toil.
- Tăng deployment throughput.
- Giảm cloud waste và tài nguyên không owner.
- Tạo khả năng quan sát và audit.
- Giảm rủi ro vận hành.

### 7.3. Reach và frequency

Ưu tiên journey được nhiều developer thực hiện hoặc có chi phí/risk cao. Nhưng không nhất thiết chọn use case có số người dùng lớn nhất nếu nó quá phức tạp hoặc chỉ xảy ra một lần.

### 7.4. Feasibility

Xem xét:
- Các hệ thống phụ thuộc đã có API ổn định chưa?
- Platform team có quyền và capacity để tích hợp không?
- Approval và security requirements đã rõ chưa?
- Golden path có thể tạo outcome end-to-end không?
- Có dữ liệu baseline không?
- Có cohort sẵn sàng thử không?
- Có thể rollback hoặc vận hành thủ công khi pilot lỗi không?

### 7.5. Repeatability và leverage

Một journey có pattern lặp lại ở nhiều teams dễ trở thành reusable golden path. Nếu workflow chỉ đặc thù một service hoặc cần nhiều ngoại lệ, có thể chưa phù hợp làm journey đầu tiên.

### 7.6. Risk và blast radius

Journey đầu tiên nên giới hạn phạm vi và có cách xử lý failure. Tạo service staging thường dễ kiểm soát hơn tự động thay đổi production network hoặc quyền admin. Tuy nhiên, cần tính cả rủi ro của hệ thống hiện tại và controls bắt buộc.

## 8. Scorecard ưu tiên candidate

Scorecard giúp thảo luận nhất quán; nó không thay thế judgment hoặc mandatory requirements.

### 8.1. Ví dụ thang điểm

Chấm từng tiêu chí từ 1 đến 5:
- Developer pain: mức độ nghiêm trọng của pain.
- Reach: số team/developer có thể hưởng lợi.
- Frequency: tần suất công việc.
- Business value: tiết kiệm, throughput hoặc risk reduction.
- Feasibility: khả năng triển khai trong phạm vi pilot.
- Reusability: mức tái sử dụng across teams.
- Measurement: khả năng có baseline và outcome evidence.
- Risk: độ khó kiểm soát blast radius; điểm cao nghĩa là rủi ro thấp hơn/đã kiểm soát tốt.

Có thể dùng trọng số để phản ánh chiến lược, nhưng phải công khai. Ví dụ minh họa:

| Tiêu chí | Trọng số |
| --- | ---: |
| Developer pain | 20% |
| Business value | 20% |
| Reach and frequency | 15% |
| Feasibility | 15% |
| Reusability | 10% |
| Measurement confidence | 10% |
| Risk controllability | 10% |

Điểm tổng có thể tính bằng tổng điểm tiêu chí nhân trọng số. Không dùng kết quả số để bỏ qua security, compliance hoặc operational readiness bắt buộc.

### 8.2. Scorecard ví dụ

| Candidate | Pain | Reach | Value | Feasibility | Reuse | Measurement | Risk control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tạo HTTP service staging | 5 | 5 | 5 | 4 | 5 | 5 | 4 |
| Preview environment | 4 | 4 | 4 | 3 | 4 | 5 | 3 |
| Production release automation | 4 | 4 | 5 | 2 | 4 | 4 | 2 |
| Onboard observability | 3 | 5 | 4 | 5 | 5 | 4 | 5 |
| Tạo database production | 4 | 3 | 5 | 2 | 3 | 4 | 2 |

Điểm chỉ minh họa cách so sánh. Với tổ chức khác, kết quả có thể khác dựa trên pain evidence, capability maturity và rủi ro.

### 8.3. Mandatory gates

Dù điểm cao, candidate không nên đi vào pilot nếu:
- Không có resource owner chịu trách nhiệm.
- Identity/authorization chưa được xác minh.
- Không có cách rollback/cleanup.
- Có data/security requirement chưa rõ.
- Không có người vận hành workflow.
- Không thể xác định success criteria.
- Phụ thuộc vào một hệ thống không có owner hoặc API support.

### 8.4. Confidence và unknowns

Ghi mức confidence cho mỗi điểm. Một scorecard có điểm cao nhưng phần lớn dựa trên assumptions cần discovery bổ sung. Không giả vờ precision bằng một số tổng duy nhất.

## 9. Chọn phạm vi đầu tiên: đủ nhỏ để pilot, đủ lớn để có giá trị

Một journey tốt không quá rộng đến mức không thể hoàn thành, cũng không quá hẹp đến mức chỉ chứng minh được một nút bấm.

### 9.1. Xác định thin vertical slice

Ví dụ journey tạo HTTP service:
- Chọn một template đã được hỗ trợ.
- Nhập tên service, owner team và repository.
- Tạo repository với CI skeleton.
- Đăng ký catalog entity.
- Cấp namespace staging.
- Áp labels, quota và workload identity.
- Deploy hello-world service.
- Cung cấp URL, logs, metrics và runbook link.

Đây là vertical slice vì đi qua toàn bộ chuỗi để developer có một service usable.

### 9.2. Giới hạn biến thể

Pilot đầu tiên có thể giới hạn:
- Một ngôn ngữ/runtime.
- Một deployment target.
- Một environment.
- Một database profile hoặc không có database.
- Một nhóm identity/approval.
- Một template version.

Ghi rõ exclusions để tránh pilot bị kéo rộng vì mọi team muốn thêm ngoại lệ.

### 9.3. Đừng cắt bỏ control bắt buộc

Có thể chưa hỗ trợ production hoặc nhiều runtime profiles, nhưng không được bỏ ownership, secrets handling, access controls, audit hoặc cleanup nếu chúng cần cho staging workload. Scope nhỏ phải vẫn có safety baseline.

### 9.4. Define done từ outcome

“Template tạo thành công” là một technical milestone. Journey hoàn tất khi developer có thể deploy, tìm endpoint, xem telemetry và biết owner/support path. Định nghĩa completion theo người dùng.

## 10. Hypothesis và success criteria

Trước khi build pilot, viết hypothesis có thể kiểm chứng.

### 10.1. Hypothesis mẫu

“Nếu cung cấp golden path tạo HTTP service gồm repository, catalog registration, staging namespace và first deployment cho ba backend teams, thì median time-to-first-deployment sẽ giảm ít nhất 40% so với baseline, ít nhất 80% pilot journeys hoàn tất mà không cần ticket thủ công, và không làm tăng tỷ lệ deployment failure.”

Các con số cần được điều chỉnh theo baseline thực tế; đây là ví dụ, không phải target mặc định.

### 10.2. Hypothesis phải có đối tượng và điều kiện

Nêu rõ:
- Cohort nào.
- Journey nào.
- Thời gian đo.
- Baseline.
- Outcome metric.
- Guardrail metric.
- Điều kiện thành công/thất bại.
- Cách xử lý dữ liệu thiếu.

### 10.3. Leading và lagging indicators

Leading indicators:
- Template selection.
- Request acceptance.
- Step completion.
- Time in queue.
- First successful deployment.
- Help requests trong journey.

Lagging indicators:
- Adoption qua nhiều service.
- Deployment frequency.
- Support toil.
- Change failure rate.
- Developer satisfaction.
- Cost/resource hygiene.

Không dùng leading indicator như portal visits để tuyên bố outcome đã đạt.

### 10.4. Guardrails

Ví dụ:
- Không có cross-tenant access.
- Không tạo resource không owner.
- Không để credentials xuất hiện trong logs.
- Tỷ lệ failed provisioning dưới ngưỡng.
- Cleanup/TTL hoạt động.
- On-call load không tăng vượt capacity.
- Không làm SLO của shared platform xấu đi.

## 11. Baseline: đo trước khi thay đổi

Không có baseline, nhóm chỉ có thể nói “developer thấy nhanh hơn” nhưng khó chứng minh mức cải thiện.

### 11.1. Baseline cho journey

Đo ít nhất một giai đoạn đủ đại diện:
- End-to-end elapsed time.
- Active work time.
- Wait time theo approval/platform ticket.
- Số handoffs.
- Số manual steps.
- Retry/rework.
- First deployment success rate.
- Support requests.
- Developer confidence/satisfaction.
- Resource/policy compliance ở thời điểm hoàn tất.

### 11.2. Định nghĩa metric chính xác

Ví dụ:
- Time-to-first-deployment: từ thời điểm journey được bắt đầu tới lần đầu deployment healthy và có thể truy cập.
- Completion rate: số journeys đạt definition of done chia số journeys bắt đầu, trong cohort/time window.
- Self-service completion: journeys hoàn tất mà không cần intervention thủ công của platform team.
- Handoff count: số lần trách nhiệm chuyển giữa cá nhân/teams trong journey.

### 11.3. Không trộn các cohort khác nhau

Một service đơn giản không có database có thể nhanh hơn service cần private network và secrets. Segment theo profile, runtime, environment hoặc complexity để so sánh công bằng.

### 11.4. Baseline qualitative

Ngoài số liệu, ghi:
- Developer effort perception.
- Những bước gây bối rối.
- Tài liệu khó tìm.
- Mức tự tin khi thao tác.
- Lý do dùng workaround.

Một journey nhanh nhưng developer không hiểu trạng thái hoặc sợ tạo resource sai vẫn chưa phải trải nghiệm tốt.

## 12. Chọn design partners và pilot cohort

Nhóm pilot quyết định tốc độ học. Không chọn chỉ những người thân với platform team hoặc chỉ những người có kỹ năng cao nhất.

### 12.1. Tiêu chí chọn cohort

- Có nhu cầu thật trong thời gian pilot.
- Đại diện cho persona/stack mục tiêu.
- Có owner và sponsor.
- Sẵn sàng chia sẻ workflow/baseline.
- Có khả năng phản hồi nhanh.
- Có workload đủ an toàn cho thử nghiệm.
- Không có dependency đặc biệt chưa hiểu.
- Có thể so sánh với journey hiện tại.

### 12.2. Kết hợp early adopters và representative users

Early adopters giúp phát hiện nhanh vấn đề kỹ thuật. Representative users giúp kiểm tra liệu journey có dùng được bởi developer bình thường. Nếu chỉ pilot với experts, kết quả adoption có thể quá lạc quan.

### 12.3. Design partner agreement

Thống nhất:
- Problem và scope.
- Thời gian pilot.
- Những gì platform cung cấp.
- Những gì team pilot phải chuẩn bị.
- Data được thu thập và quyền truy cập.
- Kênh feedback/support.
- Success/stop criteria.
- Ai ra quyết định mở rộng.

### 12.4. Không dùng pilot để ép adoption

Pilot là cơ hội học và kiểm chứng. Nếu platform chưa ổn định, không bắt buộc team bỏ workflow hiện tại. Có fallback rõ để tránh gây ảnh hưởng delivery.

## 13. Readiness của platform trước khi mời pilot

Một journey có thể có value lớn nhưng chưa sẵn sàng vì các dependency cơ bản chưa ổn định.

### 13.1. Technical readiness

- API và template có version.
- Provisioning workflow có idempotency và status.
- Retry, timeout và cancellation được định nghĩa.
- Ownership và tenant context được xác minh.
- Policy checks chạy trước side effects.
- Quota và rate limits được áp.
- Secrets không nằm trong repo/logs.
- Observability và audit có correlation IDs.
- Cleanup/TTL và orphan handling có.
- Rollback hoặc recovery path được thử.

### 13.2. Operational readiness

- Capability owner và on-call.
- Runbook và escalation.
- Dashboard health.
- Support intake và triage.
- Known limitations.
- Maintenance window.
- Backup/restore nếu stateful.
- Incident communication.
- Capacity và quota headroom.

### 13.3. Product readiness

- Persona và problem statement.
- Journey map và definition of done.
- UX copy và error messages.
- Documentation/quickstart.
- Example project.
- Feedback channel.
- Success metrics/instrumentation.
- Pilot agreement và support plan.

### 13.4. Readiness không có nghĩa phải hoàn hảo

Pilot có thể bắt đầu với feature set nhỏ, nhưng phải biết rõ giới hạn, có fallback và không vi phạm safety gates. Đánh dấu feature beta/preview và nói rõ ai hỗ trợ.

## 14. Thiết kế golden path theo journey

Golden path là lộ trình được hỗ trợ, có opinionated defaults và guardrails. Nó nên giảm quyết định không cần thiết nhưng vẫn cho phép extension trong phạm vi.

### 14.1. Một flow mẫu

~~~mermaid
flowchart TD
    Start["Developer needs a new service"] --> Discover["Choose supported service profile"]
    Discover --> Inputs["Provide service name, owner and repo"]
    Inputs --> Validate["Validate identity, naming and policy"]
    Validate --> Repo["Create repository from template"]
    Repo --> Catalog["Register service and ownership"]
    Catalog --> Provision["Provision staging namespace and identity"]
    Provision --> Deploy["Run first deployment"]
    Deploy --> Ready["Show endpoint, logs, metrics and runbook"]
    Ready --> Feedback["Collect feedback and journey metrics"]
    Validate -->|Invalid input| Explain["Show actionable correction"]
    Provision -->|Failure| Recover["Retry, cancel or route to support"]
    Deploy -->|Failure| Recover
~~~

### 14.2. Hạn chế input

Chỉ hỏi thông tin developer biết và cần quyết định. Resolve tenant, owner group, policy profile, region và cost center từ registry khi có thể. Nếu cần approval, giải thích lý do và expected wait.

### 14.3. Defaults có chủ đích

Defaults nên có:
- Supported runtime/version.
- Secure base image.
- Health/readiness probes.
- Resource requests/limits.
- Workload identity.
- Secrets integration.
- Logging/metrics.
- Ownership labels.
- Deployment pipeline.
- Cleanup/lifecycle policy.

### 14.4. Error messages là một phần của journey

Thông báo cần nói:
- Bước nào thất bại.
- Vì sao.
- Có side effect nào đã xảy ra.
- Có thể retry/cancel không.
- Ai có thể giúp.
- Correlation/operation ID.
- Hành động tiếp theo.

### 14.5. Preserve escape hatches có kiểm soát

Một golden path không phải một chiếc hộp khóa cứng. Cho phép extension qua supported interfaces, policy review hoặc capability variants. Không tạo hidden manual path khiến developer phải nhờ platform team để hoàn thành bước cuối.

## 15. Journey ownership và cross-team dependencies

Journey end-to-end thường đi qua nhiều team. Nếu không có một owner điều phối, mỗi capability có thể hoạt động riêng nhưng toàn bộ trải nghiệm vẫn bị đứt đoạn.

### 15.1. Journey owner

Journey owner chịu trách nhiệm:
- Definition of done.
- Cross-team dependency map.
- Developer experience.
- End-to-end SLO/metrics.
- Feedback prioritization.
- Documentation.
- Incident/issue triage.
- Rollout decision.

Journey owner không nhất thiết sở hữu mọi service phía sau.

### 15.2. Capability owners

Ví dụ:
- Developer portal owner.
- Template/source-control integration owner.
- Catalog owner.
- Identity/provisioning owner.
- Kubernetes/platform runtime owner.
- CI/CD owner.
- Observability owner.
- Security/policy owner.

Mỗi dependency cần contact, API contract, SLO hoặc support expectation.

### 15.3. Dependency map

~~~mermaid
flowchart LR
    Journey["Create and deploy service journey"] --> Portal["Portal/API"]
    Journey --> Template["Template service"]
    Journey --> Catalog["Service catalog"]
    Journey --> Identity["Identity and policy"]
    Journey --> Runtime["Runtime provisioning"]
    Journey --> CI["CI/CD"]
    Journey --> Observe["Observability"]
    Template --> Source["Source control"]
    Runtime --> Cloud["Cloud/Kubernetes"]
    CI --> Registry["Artifact registry"]
    Observe --> Telemetry["Logs/metrics/traces"]
~~~

### 15.4. Handoff phải nhìn thấy được

Nếu một bước cần security approval, trạng thái và owner của handoff cần hiển thị trong journey. Không để developer gửi ticket vào một queue không có SLA hoặc không biết ai xử lý.

### 15.5. Escalation

Xác định:
- Journey owner.
- Capability owner.
- Platform on-call.
- Security approver.
- Product sponsor.
- Fallback path khi dependency outage.
## 16. Thiết kế measurement plan cho journey

Measurement plan phải được thống nhất trước khi mời cohort. Nếu event không được instrument hoặc baseline không có, nhóm khó phân biệt vấn đề sản phẩm với vấn đề vận hành.

### 16.1. Event model

Một journey có thể phát các events:
- journey.started
- template.selected
- input.validation_failed
- repository.created
- catalog.registration_completed
- resource.provisioning_started
- resource.provisioning_completed
- deployment.started
- deployment.healthy
- journey.completed
- journey.cancelled
- support.requested

Mỗi event nên có event ID, timestamp, journey ID, actor class, tenant/team/service scope đã xác minh, step, outcome và correlation ID. Chỉ thu thập attributes cần thiết cho mục tiêu đo lường.

### 16.2. Event semantics

Định nghĩa rõ event là gì:
- repository.created chỉ phát khi source control xác nhận repo tồn tại.
- deployment.healthy chỉ phát khi health criteria đạt, không phải khi pipeline kết thúc.
- journey.completed chỉ phát khi definition of done đã thỏa.
- support.requested phân biệt user chủ động cần trợ giúp với alert tự động.

Nếu các team phát event theo semantics khác nhau, số liệu không thể so sánh.

### 16.3. Correlation xuyên hệ thống

Dùng journeyId/operationId để nối portal, catalog, workflow, CI, provider và runtime. Không dùng email hoặc raw user identity làm metric dimension nếu không cần. Event payload phải có tenant context được backend xác minh.

### 16.4. Instrumentation coverage

Trước pilot, kiểm tra:
- Mọi bước chính có start/complete/failure events?
- Wait time và active time có phân biệt?
- Có thể nhận diện retries và duplicate events?
- Có thể nối deployment với commit/artifact digest?
- Có thể xác định user bỏ journey ở bước nào?
- Event loss hoặc collector outage có được phát hiện?

### 16.5. Data minimization

Không thu secrets, source code, raw command output hoặc customer payload để đo adoption. Với interview/survey, giải thích dữ liệu nào được ghi, ai xem và thời hạn lưu.

## 17. Bộ metrics: adoption, outcome, quality và guardrails

Một bộ metrics cân bằng cần đo cả việc dùng, giá trị đạt được và chất lượng của journey.

### 17.1. Adoption metrics

| Metric | Định nghĩa gợi ý | Câu hỏi |
| --- | --- | --- |
| Eligible teams | Teams có use case phù hợp | Mẫu số adoption là ai? |
| Activation rate | Teams eligible hoàn tất journey ít nhất một lần | Có ai thực sự bắt đầu? |
| Journey completion rate | Journeys đạt definition of done / journeys started | Người dùng có hoàn tất? |
| Repeat usage | Teams dùng journey lần tiếp theo | Có giá trị đủ để quay lại? |
| Golden-path share | Services mới tạo bằng golden path / services mới thuộc scope | Adoption có thay đổi cách làm? |
| Drop-off by step | Journeys dừng ở từng stage | Bước nào gây ma sát? |
| Self-service completion | Hoàn tất không cần manual platform intervention | Mức tự phục vụ ra sao? |

Không tính teams không có nhu cầu trong kỳ vào denominator một cách máy móc. Eligible cohort cần được định nghĩa trước.

### 17.2. Developer outcome metrics

- Time-to-first-deployment.
- End-to-end provisioning lead time.
- Active developer time.
- Wait time/handoff count.
- Rework và retry rate.
- First-time success rate.
- Time-to-recover từ journey failure.
- Developer satisfaction hoặc confidence.
- Số ticket cần thiết cho một journey.

### 17.3. Platform quality metrics

- Provisioning success rate.
- Workflow p50/p95 duration.
- API latency/error rate.
- Queue wait.
- Template failure rate.
- Deployment health.
- Resource drift.
- Quota denials.
- Orphan resource count.
- Platform incident rate.

### 17.4. Guardrail metrics

- Security/policy violations.
- Cross-tenant access attempts.
- Failed cleanup/TTL.
- Credentials leaked hoặc secret misconfiguration.
- Resource cost per successful journey.
- Shared platform SLO impact.
- On-call/support load.
- Change failure rate.

### 17.5. Không tối ưu một metric riêng lẻ

Giảm time-to-first-deployment bằng cách bỏ approval bắt buộc có thể làm risk tăng. Tăng completion bằng cách tự động đánh dấu success khi resource create xong có thể che deployment failure. Luôn đọc outcome cùng guardrails.

## 18. Định nghĩa funnel và phân tích drop-off

Funnel giúp biết developer không bắt đầu, bỏ dở hay thất bại ở bước nào.

### 18.1. Journey funnel mẫu

~~~mermaid
flowchart TD
    Eligible["Eligible developers/teams"] --> Discovered["Journey discovered"]
    Discovered --> Started["Journey started"]
    Started --> Configured["Inputs validated"]
    Configured --> Provisioned["Resources ready"]
    Provisioned --> Deployed["First deployment healthy"]
    Deployed --> Completed["Journey completed"]
    Started --> Abandoned["Abandoned or cancelled"]
    Configured --> Failed["Validation/provision failure"]
    Provisioned --> DeployFailed["Deployment failed"]
~~~

### 18.2. Đọc funnel đúng cách

- Discovery thấp: awareness, navigation hoặc eligibility chưa rõ.
- Start thấp dù discovery cao: value proposition hoặc trust chưa đủ.
- Input validation drop-off: schema, docs hoặc defaults chưa tốt.
- Provisioning failure: integration, permissions, quota hoặc provider.
- Deployment failure: template, CI, runtime config hoặc image.
- Completion thấp sau deploy: endpoint/telemetry/docs chưa đủ để developer tiếp tục.

Đừng mặc định mọi drop-off là UX issue. Có thể workflow đúng khi chặn request không hợp lệ.

### 18.3. Cohort và segmentation

Segment theo:
- Team maturity.
- Runtime/language.
- Service profile.
- Environment.
- First-time vs repeat user.
- New hire vs experienced developer nếu phù hợp và privacy policy cho phép.
- Region/cell.
- Dependency type.

So sánh các cohort tương đồng để không gán chênh lệch complexity cho chất lượng platform.

### 18.4. Abandonment có thể là kết quả hợp lý

Developer có thể dừng vì nhận ra service chưa cần tạo, request sai scope hoặc chọn sai capability. Cần phân biệt abandoned, cancelled by user, denied by policy và failed by platform.

## 19. Qualitative feedback và usability testing

Số liệu chỉ cho biết điều gì xảy ra; feedback giúp hiểu tại sao.

### 19.1. Feedback prompts

Sau journey, hỏi ngắn:
- Bạn đang cố hoàn thành công việc gì?
- Bước nào dễ hiểu nhất?
- Bước nào khiến bạn dừng hoặc phải hỏi người khác?
- Kết quả có đúng thứ bạn cần không?
- Bạn có tự tin vận hành service sau khi tạo không?
- Lần sau bạn sẽ dùng lại không? Vì sao?
- Có bước nào bạn vẫn làm ngoài platform?

### 19.2. Usability observation

Cho developer thực hiện task mà không hướng dẫn từng bước. Quan sát:
- Họ có tìm thấy journey không?
- Họ hiểu input và defaults không?
- Họ có đoán sai trạng thái không?
- Error messages có hướng giải quyết không?
- Họ tìm được endpoint/logs/runbook không?
- Họ có thể tự xử lý lỗi thường gặp không?

### 19.3. Phân loại feedback

- Discoverability: không tìm thấy capability.
- Comprehension: không hiểu thuật ngữ hoặc input.
- Trust: không rõ platform làm gì với resource.
- Control: không biết cancel/rollback.
- Reliability: workflow thất bại hoặc chậm.
- Fit: golden path không hỗ trợ use case.
- Support: không biết hỏi ai.
- Value: journey không cải thiện công việc.

### 19.4. Không phản ứng bằng cách thêm mọi option

Một yêu cầu feature có thể là triệu chứng của defaults kém hoặc docs thiếu. Trước khi thêm option, xác định job và frequency. Mỗi biến thể tăng test matrix và maintenance.

### 19.5. Close the loop

Phản hồi phải có disposition: fix now, backlog, document limitation, reject with rationale hoặc investigate. Người tham gia pilot cần biết feedback của họ được xử lý ra sao.

## 20. Pilot execution: chạy thử có kiểm soát

Pilot nên có thời gian giới hạn, cohort xác định, owner và support model.

### 20.1. Pilot charter

Ghi rõ:
- Problem/hypothesis.
- Journey scope và exclusions.
- Pilot cohort.
- Start/end dates.
- Baseline và metrics.
- Technical/operational readiness.
- Support channel.
- Known limitations.
- Guardrails.
- Stop conditions.
- Decision owner.

### 20.2. Kickoff

Trong kickoff:
- Demo journey end-to-end.
- Nói rõ ai phù hợp sử dụng.
- Giải thích quyền, resource lifecycle và cost.
- Hướng dẫn cancel/retry/support.
- Chia sẻ definition of done.
- Hướng dẫn gửi feedback.
- Nêu cách quay về workflow hiện tại nếu cần.

### 20.3. Assisted pilot và self-service pilot

Assisted pilot cho phép platform team quan sát và hỗ trợ sát, nhưng phải ghi nhận intervention. Sau khi flow ổn định, chạy self-service pilot để xem developer có thể hoàn thành mà không cần người hướng dẫn.

### 20.4. Daily/weekly review

Theo dõi:
- Journeys started/completed.
- Failures và drop-off.
- Queue/latency.
- Support requests.
- Guardrails.
- Feedback chưa xử lý.
- Blockers từ dependency owners.

Không biến pilot thành daily status meeting dài; review cần dẫn tới quyết định hoặc action owner.

### 20.5. Incident trong pilot

Khi pilot gây ảnh hưởng:
- Dừng intake nếu cần.
- Bảo vệ resource/data.
- Xác định blast radius.
- Thông báo cohort.
- Dùng runbook và rollback.
- Thu thập evidence.
- Tách lỗi platform khỏi input/policy denial.
- Chỉ mở lại khi stop condition được giải quyết.

## 21. Rollout theo các waves

Một rollout tốt mở rộng phạm vi theo readiness và evidence, không chỉ theo lịch.

### 21.1. Các waves gợi ý

1. Internal dogfood: platform team và một service của chính họ.
2. Design partners: 2–3 teams có pain rõ và phản hồi nhanh.
3. Representative pilot: thêm teams/stack đại diện.
4. Opt-in availability: mở cho mọi team đủ eligibility.
5. Default path: golden path trở thành cách mặc định được khuyến nghị.
6. Standardized adoption: đưa vào onboarding và service lifecycle governance.

Không cần mọi tổ chức đi qua đủ sáu waves. Chọn waves phù hợp risk và size.

### 21.2. Readiness gate giữa các waves

Trước khi mở rộng, kiểm tra:
- Success criteria đạt.
- Guardrails không vi phạm.
- Failure modes có cách xử lý.
- Support/on-call capacity đủ.
- Docs và quickstart hoàn chỉnh.
- Dependency owners cam kết.
- Feedback backlog có owner.
- Capacity forecast đáp ứng cohort tiếp theo.

### 21.3. Expand theo eligibility

Không gửi một thông báo tới mọi team nếu capability chỉ hỗ trợ một runtime hoặc region. Portal/catalog nên thể hiện eligibility và unsupported cases rõ.

### 21.4. Canary rollout

Có thể mở capability cho một nhóm nhỏ hoặc một cell trước. Theo dõi error rate, completion, latency và support load; tăng cohort từng bước. Nếu guardrail vượt threshold, pause rollout.

### 21.5. Rollout không phải adoption

Mở feature không có nghĩa người dùng nhận giá trị. Sau mỗi wave phải đo activation, completion, repeat usage và outcome.

## 22. Change management và truyền thông

Adoption cần thay đổi hành vi, tài liệu và kỳ vọng giữa developer, platform và các đội hỗ trợ.

### 22.1. Message theo nhu cầu

Truyền thông nên nói:
- Công việc nào được hỗ trợ.
- Ai nên dùng.
- Kết quả nhận được.
- Thời gian/điều kiện dự kiến.
- Giới hạn hiện tại.
- Cách bắt đầu.
- Nơi nhận hỗ trợ.

Không chỉ liệt kê tính năng hoặc công nghệ platform.

### 22.2. Enablement assets

- Quickstart có thể hoàn thành trong thời gian ngắn.
- Example repository.
- Short demo/video.
- Troubleshooting guide.
- FAQ và known limitations.
- Office hours.
- Migration guide từ workflow cũ.
- Runbook cho platform support.

### 22.3. Champion network

Một số developer đại diện có thể giúp thử journey, chia sẻ kinh nghiệm và phát hiện khác biệt giữa teams. Champion không thay thế support/on-call và không nên trở thành người duy nhất biết vận hành.

### 22.4. Onboarding integration

Khi journey ổn định, tích hợp vào:
- Developer onboarding.
- Service creation checklist.
- Architecture review.
- Repository templates.
- Internal docs.
- Team enablement sessions.

Đừng biến pilot beta thành mandatory policy trước khi reliability và support model đủ trưởng thành.

### 22.5. Sunsetting workflow cũ

Chỉ deprecate workflow cũ khi:
- Golden path đạt readiness.
- Migration path có.
- Exceptions được xác định.
- Owners/support được thông báo.
- Existing resources vẫn được hỗ trợ.
- Cutoff date và escalation rõ.

## 23. Product iteration sau pilot

Pilot không kết thúc ở một buổi demo. Nó tạo backlog có bằng chứng.

### 23.1. Prioritize feedback

Phân loại:
- Blocker: ngăn hoàn thành journey hoặc gây risk.
- High friction: khiến nhiều người bỏ dở hoặc cần intervention.
- Coverage gap: không hỗ trợ một profile có nhu cầu rõ.
- Enhancement: tăng tiện ích nhưng không chặn outcome.
- One-off customization: chỉ có một use case và chi phí duy trì cao.

### 23.2. Phân biệt bug, usability và scope gap

- Bug: behavior sai so với contract.
- Usability: behavior đúng nhưng khó hiểu/khó tìm.
- Scope gap: journey chưa hỗ trợ use case.
- Policy denial: request không được phép.
- Dependency outage: capability phía sau không sẵn sàng.
- Training gap: người dùng chưa biết workflow.

Mỗi loại có owner và cách xử lý khác nhau.

### 23.3. Chọn fix có leverage

Ưu tiên fix làm giảm pain cho nhiều journeys, như cải thiện error messages, idempotency hoặc status visibility, trước custom option cho một team. Nhưng security/critical defects luôn là ưu tiên bất kể reach.

### 23.4. Version và compatibility

Template/API changes phải có versioning, migration guidance và compatibility window. Đừng làm các service pilot bị hỏng khi platform cải thiện golden path.

### 23.5. Retest sau fix

Dùng reproduction cases và representative cohort. Một fix làm tăng completion nhưng gây policy regression không được xem là thành công.

## 24. Khi nào mở rộng, điều chỉnh hoặc dừng?

Quyết định phải dựa trên outcome, guardrails và readiness.

### 24.1. Expand

Mở rộng khi:
- Hypothesis được hỗ trợ bởi evidence.
- Completion/repeat usage đạt mục tiêu.
- Developer outcomes cải thiện.
- Guardrails giữ trong giới hạn.
- Support/on-call đủ capacity.
- Journey có thể tái sử dụng.
- Dependencies và docs sẵn sàng.

### 24.2. Iterate

Điều chỉnh khi:
- Value rõ nhưng drop-off ở một vài bước.
- Một dependency tạo wait time lớn.
- Journey fit tốt cho một profile nhưng chưa cho profile khác.
- Feedback cho thấy error/status/ownership chưa rõ.
- Metrics thiếu coverage nhưng có thể instrument bổ sung.

### 24.3. Pause

Tạm dừng intake khi:
- Security/policy guardrail bị vi phạm.
- Provisioning failure gây side effects khó cleanup.
- Shared platform SLO bị ảnh hưởng.
- Owner/on-call không thể hỗ trợ.
- Provider dependency đang outage.
- Metrics cho thấy false success hoặc data integrity issue.

### 24.4. Stop hoặc chọn candidate khác

Dừng khi:
- Pain không còn đáng kể sau discovery.
- Developer không dùng lại dù flow ổn định.
- Journey không tạo outcome tốt hơn workflow hiện tại.
- Cost/complexity cao hơn giá trị.
- Dependencies không thể giải quyết trong horizon hợp lý.
- Một candidate khác có value và feasibility cao hơn.

Dừng pilot không phải thất bại nếu nó ngăn tổ chức đầu tư lớn vào một journey không có demand.

## 25. Tình huống: chọn journey tạo service mới thay vì xây portal toàn diện

### 25.1. Bối cảnh

Một platform team muốn tăng adoption cho IDP. Có ba đề xuất:
- Xây portal mới với dashboard tổng quan.
- Tự động hóa production release.
- Chuẩn hóa journey tạo HTTP service tới lần deploy staging đầu tiên.

Discovery với tám developers từ bốn teams cho thấy:
- Tạo service mới thường mất 1–3 ngày elapsed time.
- Nhiều thời gian nằm ở chờ repo setup, catalog registration, namespace và CI permissions.
- Developer copy từ service cũ, dẫn tới labels và observability không đồng nhất.
- Production release có nhiều approvals và risk; chưa đủ baseline để pilot tự động hóa.
- Portal dashboard được đánh giá đẹp nhưng chưa giải quyết bottleneck chính.

### 25.2. Candidate comparison

| Candidate | Value | Feasibility | Measurement | Risk | Decision |
| --- | --- | --- | --- | --- | --- |
| Portal dashboard | Trung bình/chưa rõ | Cao | Khó nối với outcome | Thấp | Chưa ưu tiên |
| Production release automation | Cao | Thấp | Có baseline một phần | Cao | Discovery tiếp |
| Create service to staging | Cao | Cao | Rõ | Kiểm soát được | Chọn pilot |

### 25.3. Pilot scope

- Ba backend teams.
- Một HTTP service template.
- Source control repository tự tạo.
- Catalog registration với owner.
- Một staging namespace.
- CI pipeline và deployment.
- Logs, metrics, endpoint và runbook.
- Không bao gồm production deployment hoặc database provisioning.

### 25.4. Hypothesis và metrics

Hypothesis: giảm median time-to-first-staging-deployment ít nhất 40%, 80% journeys hoàn tất self-service và không tăng failed deployment rate.

Metrics:
- Journey completion.
- Time-to-first-healthy-deployment.
- Queue wait và manual handoffs.
- Retry/provisioning failure.
- Owner/metadata completeness.
- Support interventions.
- Developer satisfaction.
- Cost/resource cleanup.

### 25.5. Kết quả giả định sau pilot

Sau bốn tuần:
- Median time-to-first-deployment giảm từ 2 ngày xuống 3 giờ.
- 17/20 journeys hoàn tất.
- 14/17 hoàn tất mà không cần manual intervention.
- Ba failures đều do source-control permission mapping.
- Required ownership labels đạt 100%.
- Không có cross-tenant incident.
- Developer phản hồi tích cực về status và endpoint discovery, nhưng cần cải thiện error guidance.

Các số liệu là ví dụ minh họa. Trong thực tế phải dùng dữ liệu đo được và cohort được định nghĩa.

### 25.6. Quyết định

Mở rộng sang hai teams khác sau khi sửa permission mapping, bổ sung error guidance và xác nhận support capacity. Giữ production release automation ở discovery vì risk và dependencies chưa sẵn sàng.

### 25.7. Bài học

- Journey được chọn từ pain lặp lại, không từ danh sách feature.
- Thin vertical slice chứng minh được outcome đầu cuối.
- Exclusions giúp pilot không phình phạm vi.
- Baseline và guardrails ngăn số liệu adoption đánh lừa.
- Failure có thể tiết lộ dependency blocker quan trọng để xử lý trước rollout.

## 26. Bài tập: chọn adoption journey cho IDP

**Bối cảnh:** Một tổ chức có 30 development teams. Developer thường phải yêu cầu platform team tạo Kubernetes namespace, CI runner, database và observability. Platform có catalog và template engine ở mức beta, nhưng API provisioning và support process chưa đồng nhất.

Các candidate:
- A: tạo HTTP service mới tới staging deployment.
- B: tạo preview environment cho mọi pull request.
- C: self-service database provisioning.
- D: production deployment/rollback automation.
- E: onboard service vào observability.

### 26.1. Nhiệm vụ

1. Xác định persona, trigger và job-to-be-done cho từng candidate.
2. Thu thập evidence về pain, frequency, wait time và support toil.
3. Lập as-is journey và service blueprint.
4. Chấm value, reach, feasibility, reusability, measurement và risk.
5. Xác định mandatory readiness gates.
6. Chọn một journey và giới hạn thin vertical slice.
7. Viết hypothesis và definition of done.
8. Đặt baseline/leading/lagging/guardrail metrics.
9. Chọn design partners và representative pilot cohort.
10. Thiết kế instrumentation và feedback.
11. Lập pilot charter, stop conditions và support plan.
12. Đề xuất waves và readiness gates.
13. Xác định expand/iterate/pause/stop criteria.
14. Trình bày decision record và các assumptions còn thiếu.

### 26.2. Gợi ý hướng giải

- Không mặc định A là tốt nhất; dùng discovery evidence để so sánh.
- E có thể có feasibility cao và tạo leverage cho nhiều services.
- B có reach lớn nhưng cần TTL, cost controls và cleanup.
- C có value cao nhưng security, network và backup requirements phức tạp.
- D có risk cao và cần approval, audit, rollback maturity.
- Chọn candidate có pain thật, outcome rõ, dependency khả thi và cohort sẵn sàng.
- Nếu evidence chưa đủ, chạy discovery nhỏ trước khi build.

## 27. Game day: kiểm chứng journey đầu tiên từ góc nhìn developer

### 27.1. Giả thuyết

“Một developer thuộc cohort mục tiêu có thể tự hoàn thành journey từ trigger đến usable outcome, hiểu trạng thái và tự xử lý lỗi thường gặp; platform team có thể quan sát và hỗ trợ mà không can thiệp vào mọi bước.”

### 27.2. Chuẩn bị

- Chọn một journey và test cohort.
- Chuẩn bị staging environment và test identity.
- Bật event instrumentation/correlation.
- Ghi baseline workflow và known limitations.
- Có support owner, rollback và cleanup.
- Xác định guardrails và stop conditions.

### 27.3. Các bước

1. Cho developer tìm journey từ portal/catalog mà không hướng dẫn.
2. Bắt đầu journey bằng identity bình thường của họ.
3. Nhập thông tin service và quan sát validation.
4. Theo dõi repository/catalog/resource provisioning.
5. Cố ý đưa một input không hợp lệ để kiểm tra error guidance.
6. Khôi phục và tiếp tục deployment.
7. Tìm endpoint, logs, metrics và runbook.
8. Thử cancel một operation test an toàn.
9. Ghi active time, wait time, retries, handoffs và support interventions.
10. Thu feedback ngay sau task.
11. Đối chiếu events với resource state thực tế.
12. Kiểm tra ownership, quota, cleanup và audit.
13. Review kết quả với journey owner và design partners.
14. Ra quyết định fix, iterate, expand hoặc pause.

### 27.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Discoverability | Developer tự tìm được journey |
| Comprehension | Hiểu inputs, defaults và expected result |
| Completion | Đạt definition of done |
| Self-service | Manual intervention được ghi nhận và nằm trong mục tiêu |
| Reliability | Workflow success/latency trong ngưỡng |
| Recovery | Error/cancel/retry có hành vi rõ |
| Operability | Endpoint, logs, metrics và runbook tìm được |
| Governance | Ownership, policy và audit đúng |
| Measurement | Events nối được end-to-end và baseline có thể so |
| Feedback | Issues có owner và disposition |

## 28. Anti-pattern khi chọn hành trình đầu tiên

### 28.1. Chọn theo công nghệ muốn xây

Feature có thể thú vị nhưng không giải quyết pain. **Bắt đầu từ job và evidence**.

### 28.2. Chọn journey quá rộng

Pilot kéo dài, không biết outcome nào tạo giá trị. **Chọn thin vertical slice end-to-end**.

### 28.3. Chọn task quá nhỏ

Một nút tạo repo không chứng minh developer có service usable. **Định nghĩa completion theo outcome**.

### 28.4. Chỉ pilot với experts

Kết quả lạc quan và khó đại diện. **Kết hợp early adopters với representative users**.

### 28.5. Không đo baseline

Không chứng minh được cải thiện. **Đo trước/sau cùng definitions và cohort**.

### 28.6. Dùng portal visits làm adoption

Traffic không đồng nghĩa hoàn tất công việc. **Đo activation, completion, repeat usage và outcome**.

### 28.7. Ép adoption trước khi platform sẵn sàng

Developer mất niềm tin và quay về workaround. **Có readiness gates và fallback**.

### 28.8. Bỏ guardrails để tăng completion

Có thể tạo security/cost/operational debt. **Đo quality và safety cùng outcome**.

### 28.9. Thêm mọi feature request

Golden path trở nên phức tạp và khó bảo trì. **Ưu tiên theo job, frequency và leverage**.

### 28.10. Không có journey owner

Các capability teams đổ lỗi cho nhau khi flow đứt. **Một owner chịu trách nhiệm end-to-end**.

### 28.11. Pilot không có stop criteria

Một thử nghiệm rủi ro kéo dài vô hạn. **Định nghĩa pause/stop conditions trước khi chạy**.

### 28.12. Gọi rollout là adoption

Mở quyền truy cập không chứng minh người dùng nhận giá trị. **Theo dõi repeat usage và outcomes sau rollout**.

### 28.13. Không close feedback loop

Developer gửi góp ý nhưng không biết kết quả. **Mỗi feedback có disposition và owner**.

### 28.14. Deprecate workflow cũ quá sớm

Team chưa migrate bị block. **Chỉ sunset khi golden path và migration support sẵn sàng**.

## 29. Checklist chọn journey trước khi bắt đầu build

1. Job-to-be-done có rõ?
2. Persona và trigger có được xác định?
3. Pain có evidence từ interview/observation/data?
4. As-is journey và handoffs đã được map?
5. Candidate có outcome end-to-end quan sát được?
6. Reach và frequency có ước lượng?
7. Developer value và organizational value có nêu rõ?
8. Feasibility và dependencies đã được xác minh?
9. Golden-path fit và reuse potential có?
10. Risk/blast radius có kiểm soát?
11. Mandatory security/ownership/operations gates có?
12. Journey scope và exclusions rõ?
13. Definition of done theo outcome?
14. Hypothesis có thể falsify?
15. Baseline và metric definitions có?
16. Guardrails có threshold và owner?
17. Design partners/cohort có thật và có nhu cầu?
18. Platform readiness đã qua review?
19. Instrumentation và correlation có?
20. Journey owner/capability owners có?
21. Support, on-call và fallback có?
22. Pilot charter và stop conditions có?
23. Feedback/disposition workflow có?
24. Rollout waves và readiness gates có?
25. Expand/iterate/pause/stop criteria có?

## 30. Checklist sau pilot và trước khi mở rộng

1. Cohort và eligibility có đúng như kế hoạch?
2. Baseline và pilot metrics dùng cùng định nghĩa?
3. Completion và repeat usage có được đo?
4. Time-to-outcome có cải thiện?
5. Active time và wait time có tách?
6. Drop-off được giải thích theo từng step?
7. Manual interventions có được ghi?
8. Developer feedback có được phân loại?
9. Guardrails có giữ trong ngưỡng?
10. Security, ownership và cleanup có evidence?
11. Support/on-call load có chấp nhận được?
12. Dependencies có SLO và owner?
13. Known limitations có được công khai?
14. Critical bugs đã fix và retest?
15. Template/API compatibility có kế hoạch?
16. Representative teams có thể tự hoàn thành?
17. Documentation và quickstart có cập nhật?
18. Next wave có readiness và capacity?
19. Workflow cũ có deprecation/migration plan?
20. Decision record có evidence, owner và review date?

## 31. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, hành trình đầu tiên là cách chứng minh IDP giải quyết một công việc developer thực sự. Hãy bắt đầu bằng **job-to-be-done và pain có bằng chứng**, map quy trình hiện tại, tạo danh sách candidate và chọn theo developer value, business value, reach, feasibility, reusability, measurement confidence và risk. Scorecard giúp so sánh, còn mandatory gates bảo đảm journey không bỏ qua security, ownership hoặc operational readiness.

Một hành trình phù hợp nên là **thin vertical slice có outcome đầu cuối**: developer bắt đầu từ nhu cầu, đi qua golden path, nhận được kết quả usable và biết cách vận hành/hỗ trợ. Trước pilot, đặt hypothesis, baseline, event model, success criteria và guardrails; chọn design partners đại diện; chạy assisted rồi self-service pilot; đọc funnel, feedback và platform metrics; sau đó quyết định expand, iterate, pause hoặc stop.

Adoption không được chứng minh bằng số feature đã build hay số lượt truy cập portal. Nó được chứng minh khi developer hoàn thành công việc nhanh và tự tin hơn, quay lại sử dụng, còn tổ chức duy trì được security, reliability, ownership và cost controls. Chọn đúng journey đầu tiên giúp platform team học từ một kết quả cụ thể, tạo niềm tin và mở rộng golden paths dựa trên evidence thay vì giả định.
