# Đánh giá lộ trình chuẩn bằng kết quả người dùng đạt được

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta thiết kế **Internal Developer Platform (IDP)** như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các **lộ trình chuẩn (golden paths)**. IDP kết nối service catalog, template, self-service API, chính sách bảo vệ, CI/CD, công cụ vận hành và khả năng quan sát. Các thành phần này không phải mục tiêu tự thân: chúng chỉ có giá trị khi **developer hoàn thành công việc nhanh hơn, an toàn hơn và có thể tự vận hành dịch vụ**.

Một nền tảng có thể báo cáo “đã tạo 200 repository từ template” nhưng vẫn thất bại nếu phần lớn người dùng không build được, phải nhờ đội nền tảng cấp quyền thủ công, không triển khai được hoặc không biết xem lỗi ở đâu. Ngược lại, một golden path ít lượt dùng có thể tạo giá trị lớn nếu phục vụ đúng một nhóm workload quan trọng và giải quyết được điểm nghẽn thực sự.

Bài học này trả lời câu hỏi: **Đánh giá golden path bằng kết quả người dùng đạt được như thế nào?** Sau khi học, bạn có thể:

1. Phân biệt hoạt động của nền tảng (**activity**), đầu ra của hệ thống (**output**), kết quả của người dùng (**outcome**) và tác động dài hạn (**impact**).
2. Xác định **job-to-be-done**, tiêu chí thành công và bằng chứng quan sát được cho từng golden path.
3. Định nghĩa các chỉ số end-to-end về hoàn tất công việc, thời gian, nỗ lực, khả năng tự phục vụ, an toàn và vận hành.
4. Thiết kế event schema và measurement plan nối portal, catalog, API, provisioning, CI/CD và telemetry.
5. Phân tích funnel, cohort, phân vị, nguyên nhân bỏ dở và phản hồi định tính mà không diễn giải sai dữ liệu.
6. Thiết kế kiểm chứng thay đổi, chống tối ưu sai KPI và ưu tiên backlog cải tiến lộ trình chuẩn.
7. Báo cáo rõ điều gì đã được đo, điều gì chỉ là giả thuyết và bằng chứng nào chưa đầy đủ.

**Tình huống xuyên suốt:** Đội phát triển dùng golden path **Java HTTP API** để tạo dịch vụ **inventory-api**. Mục tiêu không phải “click được nút tạo repository” mà là **đưa một thay đổi nghiệp vụ đầu tiên lên môi trường dev thành công, an toàn, có owner, có tín hiệu vận hành và không cần nhờ người thao tác thay những việc IDP đã hứa tự phục vụ**. Sau đó đội có thể tiếp tục phát hành và ứng cứu theo hợp đồng hỗ trợ của nền tảng.

## 1. Đo kết quả thay vì đếm hoạt động

### 1.1. Bốn lớp kết quả cần tách bạch

| Lớp | Câu hỏi | Ví dụ | Rủi ro khi dùng một mình |
|---|---|---|---|
| **Activity** | Người dùng/hệ thống đã làm gì? | Lượt mở portal, lượt chọn template, số API request | Có hoạt động không đồng nghĩa thành công |
| **Output** | Nền tảng đã tạo/cung cấp gì? | Repository, catalog entry, namespace, pipeline | Tài nguyên tồn tại nhưng có thể không dùng được |
| **Outcome** | Developer thực sự đạt được việc gì? | Tạo dịch vụ tự phục vụ và deploy khỏe, xem được logs để debug | Cần định nghĩa pass/fail và điểm kết thúc rõ |
| **Impact** | Tổ chức hưởng lợi bền vững thế nào? | Giảm ma sát phát triển, thay đổi an toàn hơn, thời gian đưa năng lực ra thị trường ngắn hơn | Nhiều yếu tố ngoài IDP có thể tác động |

Ví dụ: số lượng repository được scaffold tăng 40% là **output**. Nếu tỷ lệ đạt *first healthy deployment* lại giảm, trải nghiệm thực sự có thể đang xấu đi. **Không nên coi số thao tác, số template, số workflow hay số người đăng nhập là bằng chứng đủ về thành công của golden path.**

### 1.2. Một chuỗi giá trị có thể kiểm chứng

~~~mermaid
flowchart LR
    Need["Developer có nhu cầu tạo dịch vụ"] --> Path["Khám phá và chọn đúng golden path"]
    Path --> Create["Tạo repo, catalog, tài nguyên"]
    Create --> Code["Viết và kiểm thử thay đổi đầu"]
    Code --> Deploy["Deploy và health/smoke test đạt"]
    Deploy --> Observe["Tìm log, metric, trace, owner, runbook"]
    Observe --> Continue["Tự sửa, phát hành và vận hành tiếp"]
    Continue --> Outcome["Outcome: hoàn tất công việc an toàn, ít phụ thuộc thủ công"]
    Outcome --> Impact["Impact: phân phối phần mềm hiệu quả hơn"]
~~~

Mỗi mắt xích có thể phát sinh lỗi; thành công ở bước trước không bảo đảm bước sau. Vì vậy cần đo **hành trình đầy đủ** và cho phép điều tra từng điểm nghẽn, thay vì báo một chỉ số tổng thiếu ngữ cảnh.

### 1.3. Nguyên tắc chọn outcome

Outcome tốt có các đặc điểm:

- **Gắn với một nhu cầu thật:** “Tôi cần tạo một dịch vụ HTTP để thử một tính năng mới”, không phải “Tôi muốn sử dụng portal”.
- **Có dấu mốc xác minh:** artifact được build từ commit xác định, deployment đúng môi trường và health check pass.
- **Có ranh giới thời gian:** từ khi gửi yêu cầu hợp lệ đến khi đạt kết quả.
- **Đủ chính xác để đo:** định nghĩa thế nào là hoàn tất, bị bỏ dở, bị từ chối hay đang chờ.
- **Giữ chất lượng:** không chấp nhận đạt nhanh bằng cách tắt test, mở quyền quá rộng hoặc bỏ quan sát.
- **Có trách nhiệm:** xác định phần nền tảng kiểm soát, phần đội ứng dụng sở hữu và kết quả giao thoa.

Một golden path cho worker cần outcome khác HTTP API: thay vì trả HTTP 200, cần **nhận, xử lý an toàn một message thử, xác minh retry/dead-letter và telemetry**. Đo theo khả năng nghiệp vụ của workload, không ép mọi loại dịch vụ vào cùng một lệnh kiểm tra.

## 2. Xác định người dùng và job-to-be-done trước khi chọn KPI

“Developer” không phải một nhóm đồng nhất. Người tạo dịch vụ lần đầu, kỹ sư có kinh nghiệm, tech lead, SRE/on-call hay đội bảo mật có cách tiếp cận khác nhau với golden path.

### 2.1. Bảng người dùng, nhu cầu và kết quả

| Đối tượng | Công việc cần hoàn thành | Kết quả nhìn thấy | Điều không được bỏ qua |
|---|---|---|---|
| Lập trình viên mới dùng IDP | Tạo dịch vụ đầu tiên | Repo, pipeline, dev deployment healthy, hướng dẫn rõ | Không cần quyền admin hoặc ticket không dự kiến |
| Lập trình viên đã quen | Tạo dịch vụ và thực hiện thay đổi thường xuyên | Ít thao tác lặp lại, phản hồi CI rõ, deploy dự đoán được | Không tạo cấu hình bí mật/khó bảo trì |
| Tech lead / service owner | Đảm bảo dịch vụ có owner, phụ thuộc và chuẩn vận hành | Catalog đầy đủ, ownership rõ, SLO/runbook đúng phạm vi | Không bỏ trách nhiệm nghiệp vụ |
| Người trực vận hành | Điều tra và khôi phục khi release lỗi | Từ alert tìm được deployment, artifact, logs và phương án xử lý | Không đánh đồng “CI xanh” với “ứng dụng khỏe” |
| Đội bảo mật/nền tảng | Duy trì guardrails mà không tạo nút thắt | Policy được thực thi, bằng chứng audit, ít ngoại lệ không kiểm soát | Không tối ưu tốc độ bằng cách nới quy tắc bắt buộc |

Không cần đo tất cả đối tượng với một KPI. Ví dụ, “time to first healthy deployment” rất có ích với developer mới, nhưng “time to find the failing change and recover” phù hợp hơn với người đang trực sự cố.

### 2.2. Định nghĩa từng job dưới dạng câu hỏi có thể kiểm chứng

Ví dụ job của **inventory-api**:

> Khi bắt đầu một dịch vụ HTTP nội bộ mới, tôi muốn từ một yêu cầu hợp lệ tạo được repo, viết thay đổi đầu tiên và chạy bản đó trên môi trường dev có logs/metrics, để có thể tiếp tục phát triển nghiệp vụ mà không phụ thuộc vào thao tác hạ tầng thủ công.

Chuyển job thành **Definition of Done (DoD)**:

1. Team owner hợp lệ được đăng ký trong catalog.
2. Repo và mã mẫu tồn tại, có đường dẫn và hướng dẫn hoạt động.
3. Bộ test bắt buộc và các policy gates pass.
4. Artifact xác định bằng digest/commit được tạo.
5. Môi trường dev được cấp với quyền/quota phù hợp.
6. Artifact được deploy, workload ready và smoke test đạt.
7. Dashboard/logs có liên kết đúng service và environment.
8. Những thao tác thuộc cam kết self-service không phải thực hiện thủ công bởi đội nền tảng.
9. Các bước có bằng chứng và thời điểm; khi thất bại có mã lỗi và owner xử lý.

**Đừng yêu cầu một ứng dụng nghiệp vụ phức tạp hoàn thành mọi chức năng để chứng minh scaffold thành công.** Tách outcome “first healthy deployment” khỏi “first business feature delivered”. Chúng có thể liên hệ, nhưng chịu ảnh hưởng khác nhau từ phạm vi chức năng và đội sản phẩm.

### 2.3. Chọn phân khúc (cohort) có ý nghĩa

Nên phân nhóm theo:

- Golden path ID và phiên bản; runtime, language, template.
- Developer lần đầu hay đã từng sử dụng; đội và mức độ kinh nghiệm có thể đánh giá phù hợp.
- Loại workload: API, worker, job, stateful.
- Môi trường: dev, staging, production.
- Nhu cầu tài nguyên/profile, có dependency quản lý hay không.
- Yêu cầu đặc thù/ngoại lệ có hợp lệ hay không.
- Thời gian bắt đầu, ngày phát hành phiên bản mới và mùa vụ.

**Chỉ phân nhóm khi thực sự phục vụ quyết định cải tiến và bảo vệ dữ liệu cá nhân.** Không dùng KPI cá nhân để xếp hạng người lập trình; phần lớn kết quả chịu ảnh hưởng bởi nhiệm vụ, hạ tầng, team và quy trình.

## 3. Vẽ hành trình và những điểm có thể đo

Một bản đồ hành trình giúp chuyển lời kể “tạo service thường rất mệt” thành chặng nào xảy ra và bằng chứng nằm đâu.

### 3.1. Journey map của Java HTTP API

| Chặng | Developer làm gì | Hệ thống tương tác | Thành công quan sát được | Ma sát thường gặp |
|---|---|---|---|---|
| **Discover** | Tìm golden path cho HTTP API | Portal, catalog, docs | Chọn đúng path theo nhu cầu | Không tìm thấy, mô tả mơ hồ |
| **Request** | Chọn owner, template, môi trường | Portal/CLI/self-service API | Yêu cầu hợp lệ, operation ID | Thiếu quyền, form khó hiểu |
| **Provision** | Theo dõi cấp phát | Orchestrator, IaC, IAM, quota | Repo, catalog, tài nguyên ready | Timeout, thiếu quota, lỗi từng phần |
| **Develop** | Chạy test local, thêm code | Template, build tool, repo | Test cơ bản pass | Mã mẫu lỗi, tài liệu lạc hậu |
| **Validate** | Mở PR, sửa theo feedback | CI, policy, scanner | Gate bắt buộc pass, report rõ | CI chậm hoặc báo lỗi không hành động được |
| **Deploy** | Promote bản đã kiểm chứng | Artifact registry, CD/GitOps | Deployment healthy, đúng digest | Readiness fail, cấu hình môi trường sai |
| **Observe** | Mở dashboard/logs và tìm request thử | Telemetry, catalog, runbook | Có signal gắn service/env/version | Thiếu metadata, quyền xem log |
| **Continue** | Debug, thay đổi tiếp hoặc rollback thử | CI/CD, runtime, support | Tự thực hiện thao tác được hứa | Ticket ẩn, trách nhiệm không rõ |

**Điểm xuất phát (start)** và **điểm kết thúc (end)** tùy outcome, không nhất thiết là lúc người dùng mở trang portal. Thời gian tìm hiểu ban đầu rất quan trọng với DX nhưng nên đo riêng, vì không phải mọi nhu cầu đều bắt đầu từ cùng sự kiện.

### 3.2. Chọn phép đo theo giai đoạn

Mỗi giai đoạn nên có:

- Một event bắt đầu/kết thúc nếu có thể.
- Một trạng thái kết quả: thành công, lỗi, hủy, chờ, không xác định.
- Một mã nguyên nhân lỗi hoặc nhóm lỗi, không chứa bí mật.
- Một link đến bằng chứng: operation, CI job, deployment, dashboard.
- Người hoặc hệ thống có thể xử lý khi lỗi.
- Chi phí/thời gian và số lần retry khi phù hợp.

**Không chỉ instrument portal.** Người dùng có thể làm việc bằng CLI/API và GitOps. Nếu chỉ đo click trên UI, nền tảng sẽ bỏ qua một phần hành trình và có thể đánh giá sai mức hoàn tất.

## 4. Xây thước đo outcome thay vì một chỉ số duy nhất

Một chỉ số chủ đạo có thể định hướng sản phẩm, nhưng phải đi kèm thước đo chất lượng. Nếu chỉ ưu tiên nhanh, đội nền tảng có thể bị thúc đẩy bỏ kiểm thử hoặc báo thành công quá sớm.

### 4.1. North-star theo hành trình cụ thể

Một gợi ý **north-star** cho golden path tạo dịch vụ:

**Số hoặc tỷ lệ yêu cầu tạo dịch vụ hợp lệ đạt first healthy deployment bằng self-service, qua guardrails bắt buộc và có bằng chứng vận hành trong thời hạn mục tiêu.**

Cần xác định chi tiết:

- Thế nào là **yêu cầu hợp lệ**?
- Có tính các operation do người dùng tạo lại sau khi timeout không?
- **Healthy** gồm readiness, smoke test, artifact match và telemetry tối thiểu nào?
- “Bằng self-service” có cho phép hỗ trợ tài liệu/chat hay chỉ cấm thao tác tay của platform?
- Thời hạn mục tiêu có tính khoảng chờ hợp lệ do lịch người dùng hay không?
- Môi trường nào được đo và kỳ nào?

**Không đưa một ngưỡng số tùy ý làm chuẩn chung cho mọi tổ chức.** Mốc đo phải dựa trên baseline, user research và giá trị của use case.

### 4.2. Bộ metrics cân bằng

| Nhóm | Chỉ số điển hình | Kết quả người dùng phản ánh |
|---|---|---|
| **Task success** | Tỷ lệ hoàn thành DoD; first deployment healthy; successful recovery | Người dùng hoàn tất công việc định làm |
| **Speed / effort** | Time to first healthy deployment; active effort; thời gian chờ; số thao tác thủ công | Làm việc nhanh, ít ma sát |
| **Self-service** | Tỷ lệ không cần ticket/handoff; số lần chờ operator | Nền tảng giảm phụ thuộc người khác |
| **Discoverability / learnability** | Tỷ lệ chọn đúng path; thời gian hoàn tất quickstart; lỗi form phổ biến | Dễ tìm, dễ hiểu, dễ học |
| **Reliability** | Provisioning success; CI gate success; deployment/recovery result | Đường chuẩn đáng tin, không chỉ có UI đẹp |
| **Security / compliance** | Mandatory policy conformance; secret exposure; exceptions | Tốc độ không đánh đổi an toàn |
| **Operability** | Dashboard/runbook usable; time to locate issue; alert routing | Có thể điều tra và vận hành dịch vụ |
| **Cost/resource efficiency** | Tài nguyên dùng/quota, chi phí theo workload, resource leaks | Không tạo chi phí không cần thiết |
| **Developer sentiment** | Task confidence, mức dễ dùng, câu trả lời định tính | Bổ sung những điều telemetry chưa nhìn thấy |

Nhiều chỉ số là **diagnostic metrics**, không phải mục tiêu tối ưu độc lập. Ví dụ tăng số CI job có thể làm chất lượng tốt hơn hoặc làm feedback chậm; bản thân số job không nói lên outcome.

### 4.3. Chỉ số leading và lagging

- **Leading / early signal:** tỷ lệ hợp lệ ở form, thời gian provisioning, tỷ lệ CI pass lần đầu, tỷ lệ tài liệu mở tại lỗi.
- **Lagging / actual outcome:** hoàn tất first healthy deploy, team tự xử lý thay đổi, service có thể ứng cứu, mức hài lòng sau một hành trình.
- **Impact dài hạn:** lead time thay đổi, reliability, năng lực thử nghiệm sản phẩm; phải tránh khẳng định mọi tác động là do IDP.

Dùng early signals để tìm vấn đề trước khi outcome giảm, nhưng khi công bố hiệu quả golden path cần quay lại **người dùng thực sự hoàn thành được gì**.

## 5. Đặc tả các chỉ số cốt lõi

Đo lường chính xác bắt đầu bằng **định nghĩa tử số, mẫu số, thời gian, quy tắc loại trừ và đơn vị phân tích**. Nếu các team tính theo cách khác nhau, dashboard có thể đẹp mà không so sánh được.

### 5.1. Task completion rate

~~~text
Task completion rate =
  số hành trình hợp lệ đạt DoD trong cửa sổ quan sát
  / tổng hành trình hợp lệ đủ thời gian quan sát
~~~

Đơn vị có thể là **service creation journey**, không phải số event API. Một người có thể nhấn lại ba lần sau timeout nhưng vẫn thuộc một hành trình nếu các thao tác tương ứng cùng một ý định và idempotency key.

Cần phân biệt:

- **Rejected before acceptance:** request không hợp lệ hoặc không có quyền; có thể dùng làm chỉ số khả năng hiểu form/policy nhưng không tùy tiện trộn vào mẫu số provisioning.
- **Abandoned:** người dùng dừng trước outcome; là tín hiệu ma sát, không tự gán lỗi hạ tầng.
- **Failed platform:** provisioning/deploy lỗi do năng lực platform.
- **Failed application:** code/test nghiệp vụ lỗi; là ma sát cần hiểu nhưng không quy hoàn toàn cho nền tảng.
- **Pending/censored:** hành trình chưa đủ thời gian quan sát; không vội tính là thất bại hay thành công.
- **Out of scope:** người dùng chọn sai path hoặc nhu cầu ngoài phạm vi; cần ghi nhận vì phản ánh khả năng khám phá.

Đội nền tảng nên công bố **tỷ lệ completion thô** và, khi hữu ích, tỷ lệ theo nhóm lỗi để không che khuất những trường hợp người dùng không thể hoàn thành.

### 5.2. Time to first healthy deployment (TTFHD)

~~~text
TTFHD = timestamp của first healthy deployment
        - timestamp nhận yêu cầu tạo dịch vụ hợp lệ
~~~

**First healthy deployment** cần một sự kiện có thể kiểm chứng: đúng artifact và environment, workload đạt readiness hoặc health criterion thích hợp, smoke/functional check đạt, những guardrails cần thiết đã pass. Nếu yêu cầu bao gồm khả năng quan sát, phải định nghĩa rõ **telemetry ready** nằm trong chính DoD hay là mục bổ sung.

Nên xem **phân phối thời gian**: median, p75, p90/p95 theo phân khúc, không chỉ average. Các trường hợp rất lâu thường là nơi phát sinh nhiều ticket và khó chịu.

**Elapsed time** bao gồm cả thời gian chờ người dùng; **active effort** chỉ tính thời gian thao tác thực khi có cách đo đáng tin. Không trộn hai khái niệm. Ví dụ developer tạo repo rồi làm việc khác vài ngày trước commit đầu tiên: elapsed TTFHD lớn không nhất thiết do provisioning chậm. Nên tách **time to provision ready**, **time to first CI pass**, **time to deploy healthy**, và nếu đo được, **waiting time for manual handoff**.

### 5.3. Self-service completion rate

~~~text
Self-service completion rate =
  số journey hợp lệ đạt DoD mà không cần platform operator
  thực hiện thao tác thủ công nằm trong phạm vi đã hứa tự động
  / tổng journey hợp lệ đủ thời gian quan sát
~~~

Cần định nghĩa thế nào là **operator intervention**. Hỏi đáp qua tài liệu hoặc hướng dẫn cách sửa test không nhất thiết là can thiệp thủ công; việc platform engineer trực tiếp tạo namespace/cấp quyền vì automation thiếu mới phản ánh phụ thuộc chưa giải quyết.

Có thể đo thêm **support-assisted completion**: người dùng vẫn hoàn tất nhưng cần hỗ trợ. Điều này giúp phân biệt “tự phục vụ thật” với “thành công nhờ người phía sau”.

### 5.4. Rework và số lần thử

Hai hành trình cùng hoàn tất nhưng một hành trình cần một lần deploy, hành trình kia phải retry bảy lần vì pipeline không ổn định. Nên đo:

- Số lần submit/cancel/retry operation.
- Số lần CI fail và fail do nguyên nhân nào.
- Số lần deployment abort/rollback trước khi healthy.
- Số ticket mở trong một journey, kèm nhóm nguyên nhân.
- Số thao tác nằm ngoài workflow chuẩn mà người dùng buộc phải làm.

Chỉ số này cho thấy **chi phí ẩn**. Tránh phạt những lần test fail do developer cố ý thử một trường hợp mới; phân nhóm theo nguyên nhân và gắn với outcome.

### 5.5. Outcome vận hành sau lần deploy đầu

Một dịch vụ có first deployment healthy nhưng developer không tìm được logs hoặc alert gửi sai team vẫn chưa đáp ứng lời hứa “có thể tự vận hành”. Có thể thêm **operability tasks**:

1. Từ catalog mở đúng dashboard theo service/environment.
2. Tìm request thử hoặc một sự kiện test trong log/traces khi có sampling phù hợp.
3. Xác định deployment đang chạy thuộc artifact/commit nào.
4. Chạy rollback thử trên môi trường an toàn hoặc mô tả đầy đủ recovery plan.
5. Tìm đúng runbook, owner và kênh hỗ trợ.
6. Xử lý một failure drill trên môi trường thử trong giới hạn quyền được cấp.

Các nhiệm vụ này nên được đánh giá bằng thử nghiệm có quan sát hoặc kiểm tra kỹ thuật, **không mặc định log một lần mở dashboard là chứng minh developer đã hiểu và dùng được nó**.

### 5.6. Quality guardrails cho outcome

Để tránh tối ưu tốc độ bằng cách cắt giảm an toàn, cần theo dõi:

- Mandatory policy compliance, không tự bỏ qua security gates.
- Artifact provenance/digest và deployment history đầy đủ.
- Mức tăng sự cố/rollback sau khi thay golden path.
- Error budget/SLI của dịch vụ nếu phù hợp và có dữ liệu.
- Secret exposure, quyền quá rộng và ngoại lệ không được quản lý.
- Tài nguyên thừa, quota bị chiếm, chi phí không mong muốn.
- Số cảnh báo không có owner hoặc thiếu runbook.

Không nhất thiết gộp các chỉ số thành một điểm duy nhất. **Báo cáo các mặt đánh đổi cùng nhau** giúp ra quyết định minh bạch hơn.

## 6. Thiết kế dữ liệu sự kiện xuyên suốt hành trình

Muốn đo outcome qua nhiều hệ thống, cần **định danh và sự kiện có hợp đồng**. Portal, API, scaffolder, IaC, CI/CD, registry, runtime và telemetry thường lưu dữ liệu ở những nơi khác nhau.

### 6.1. Mô hình thực thể

- **User/team:** danh tính truy cập được phân quyền; khi phân tích tổng hợp ưu tiên ID giả danh hoặc nhóm thay vì thông tin cá nhân trực tiếp.
- **Service:** service ID cố định trong catalog, owner và golden path ID/version.
- **Journey:** một ý định tạo dịch vụ hoặc thực hiện một tác vụ; có journey ID.
- **Operation:** một việc cấp phát/chạy workflow bất đồng bộ; có operation ID và kết quả.
- **Build/artifact:** build ID, commit SHA, artifact digest, quality evidence.
- **Deployment:** deployment ID, environment, version, trạng thái kiểm chứng.
- **Support interaction:** ticket hoặc handoff thuộc phạm vi liên quan, loại hỗ trợ.
- **Telemetry evidence:** signal xác minh health, dashboard, logs, traces và alert routing.

**Journey ID** là điểm nối quan trọng. Không nên gộp sự kiện chỉ dựa trên tên service nếu người dùng hủy rồi tạo lại với mục đích khác; cần quy tắc correlation và deduplication công khai.

### 6.2. Event schema minh họa

Đây là một event JSON **minh họa nội bộ**, không phải schema tiêu chuẩn của một nhà cung cấp:

~~~json
{
  "eventId": "evt-9191",
  "eventType": "golden_path.deployment_verified",
  "eventSchemaVersion": "1",
  "occurredAt": "2026-12-01T09:05:00Z",
  "ingestedAt": "2026-12-01T09:05:03Z",
  "journeyId": "journey-287",
  "serviceId": "inventory-api",
  "ownerTeamId": "team-inventory",
  "goldenPathId": "java-http-api",
  "goldenPathVersion": "3.0",
  "environment": "dev",
  "operationId": "op-901",
  "deploymentId": "dep-532",
  "artifactDigest": "sha256:EXAMPLE_DIGEST_ONLY",
  "outcome": "PASS",
  "checks": {
    "ready": true,
    "smokeTest": true,
    "mandatoryPolicy": true,
    "artifactMatch": true
  }
}
~~~

**Lưu ý:** digest trên chỉ là placeholder, không phải SHA-256 hợp lệ để dùng triển khai. Schema thực tế cần schema registry/version, authorization, validation, retention và đường sửa dữ liệu. Tuyệt đối không gửi credentials, token, request body chứa dữ liệu khách hàng hoặc log nhạy cảm vào hệ đo UX.

### 6.3. Các sự kiện nên instrument

| Event | Nguồn ưu tiên | Ý nghĩa | Bằng chứng liên kết |
|---|---|---|---|
| **path_viewed / path_selected** | Portal | Khám phá và lựa chọn | Golden path ID/version |
| **creation_request_accepted** | Platform API | Điểm bắt đầu hợp lệ | Journey/operation ID |
| **creation_request_rejected** | API | Lý do chưa được chấp nhận | Mã lỗi/nhóm policy |
| **provisioning_started/completed/failed** | Orchestrator/IaC | Tiến độ cấp tài nguyên | Operation, resource refs |
| **repository_ready** | Scaffolder/Git integration | Code có thể truy cập | Repo link, template version |
| **first_ci_passed / ci_failed** | CI | Bằng chứng kiểm thử/build | Commit, job, test report |
| **artifact_published** | Registry/CI | Artifact được định danh | Digest, build metadata |
| **deployment_started/verified/failed** | CD/runtime checker | Trạng thái ứng dụng thật | Deployment ID, health result |
| **telemetry_verified** | Test/observability | Có signal tối thiểu theo contract | Service/env/version, dashboard |
| **support_handoff_requested** | Workflow/ticket | Người dùng cần can thiệp | Reason code, phạm vi tự phục vụ |
| **journey_completed/abandoned** | Bộ tính outcome hoặc tín hiệu có căn cứ | Thành công hoặc không hoàn tất | Snapshot bằng chứng và quy tắc suy diễn |

Các event nhạy với thay đổi công cụ nên được phát từ **nguồn có thẩm quyền**. Ví dụ deployment_verified phải đến từ bộ kiểm chứng runtime hoặc CD có bằng chứng, không chỉ từ thao tác người dùng bấm “Xong”.

### 6.4. Quy tắc thời gian và độ tin cậy dữ liệu

Cần quản lý:

1. **occurredAt so với ingestedAt:** mạng hoặc pipeline sự kiện có thể trễ.
2. **Clock skew:** thời gian từ CI, API và runtime có thể lệch; kiểm tra và chuẩn hóa múi giờ/đồng hồ.
3. **Event duplication:** retry, at-least-once delivery; cần event ID và deduplication.
4. **Out-of-order delivery:** sự kiện deploy hoàn tất có thể tới kho phân tích trước sự kiện bắt đầu.
5. **Missing events:** thiếu telemetry không tự chứng minh task fail; đánh dấu unknown/data quality issue.
6. **Schema evolution:** khi thay tên field, phải có version, mapping và khả năng so sánh qua kỳ.
7. **Service rename/ownership change:** liên kết ID ổn định, đừng dùng tên hiển thị làm khóa duy nhất.
8. **Retention:** giữ đủ thời gian phân tích nhưng tuân thủ chính sách về dữ liệu nhân viên và nội bộ.

### 6.5. Dòng xử lý dữ liệu gợi ý

~~~mermaid
flowchart TD
    Portal["Portal / CLI / API"] --> Events["Event ingestion + schema validation"]
    Provision["Orchestrator / IaC"] --> Events
    CI["CI / Artifact registry"] --> Events
    CD["CD / Runtime verification"] --> Events
    Support["Support workflow"] --> Events
    Events --> Normal["Normalize, deduplicate, correlate journey"]
    Normal --> Quality["Data quality checks + access policy"]
    Quality --> Store["Journey fact table + service inventory"]
    Store --> Metrics["Outcome computation + cohorts"]
    Metrics --> Dashboard["Scorecard, journey funnel, trend"]
    Dashboard --> Research["Điều tra định tính và review sản phẩm"]
    Research --> Backlog["Ưu tiên cải tiến golden path"]
~~~

**Đừng trộn measurement analytics với observability của chính dịch vụ.** Telemetry vận hành giúp chứng minh trạng thái runtime, trong khi event journey giúp giải thích công việc của developer. Hai loại dữ liệu có thể liên kết nhưng có mục đích và quy tắc phân quyền khác nhau.

## 7. Tính toán số liệu có thể tái lập

Một số KPI bị sai không phải do công cụ thống kê mà do quy tắc xác định **hành trình hợp lệ, điểm kết thúc và trạng thái bị chờ**.

### 7.1. Sổ định nghĩa chỉ số

Mỗi KPI nên có một bản đặc tả gồm:

| Trường | Cần ghi |
|---|---|
| Metric name/owner | Người phụ trách, nơi truy vấn và nguồn dữ liệu |
| Outcome question | Chỉ số trả lời câu hỏi nào của developer |
| Unit | Journey, service, deploy hay team |
| Numerator/denominator | Cách tính, điều kiện tính |
| Start/end and window | Các event chính xác và kỳ quan sát |
| Exclusions | Những trường hợp ngoài scope và lý do |
| Censoring | Pending/chưa đủ thời gian được xử lý thế nào |
| Segments | Path, version, workload, environment, newcomer |
| Data quality | Trạng thái thiếu event, lateness, deduplication |
| Guardrails | Chỉ số chất lượng phải đọc cùng |
| Decision use | Khi KPI thay đổi, đội nền tảng sẽ quyết định gì |

Không đổi định nghĩa KPI khi thấy số liệu “xấu” mà không công bố. Nếu cần sửa định nghĩa do phát hiện lỗi, hãy version hóa và tính lại lịch sử nếu có đủ dữ liệu.

### 7.2. Ví dụ pseudo-SQL tính completion rate

Giả sử một bảng **journey_facts** đã được chuẩn hóa, có một dòng mỗi journey, và có biến **observation_cutoff** của báo cáo. Pseudo-SQL bên dưới chỉ minh họa ý tưởng; cần chuyển theo dialect/semantics hệ quản trị dữ liệu thực tế.

~~~sql
WITH eligible AS (
  SELECT
    journey_id,
    path_id,
    path_version,
    status,
    do_d_verified,
    accepted_at,
    completed_at
  FROM journey_facts
  WHERE accepted_at >= :window_start
    AND accepted_at < :window_end
    AND scope = 'java-http-api-dev'
    AND is_valid_request = TRUE
    AND has_full_observation_window = TRUE
)
SELECT
  path_version,
  COUNT(*) AS eligible_journeys,
  SUM(CASE WHEN do_d_verified = TRUE THEN 1 ELSE 0 END)
    AS completed_journeys,
  1.0 * SUM(CASE WHEN do_d_verified = TRUE THEN 1 ELSE 0 END)
      / NULLIF(COUNT(*), 0) AS completion_rate
FROM eligible
GROUP BY path_version;
~~~

**Điểm cần hiểu:** chỉ các journey **đủ thời gian quan sát** mới được dùng trong công thức minh họa. Khi muốn theo dõi tiến độ realtime có thể hiển thị thêm pending riêng, chứ không ép chúng vào nhóm thất bại. Thuật toán production có thể dùng mô hình thời gian đến sự kiện/survival analysis nếu cần tính tới censoring; không nhất thiết phải làm phức tạp từ ngày đầu.

### 7.3. Phân tích funnel cần mẫu số nhất quán

Funnel bắt đầu từ **100 yêu cầu tạo dịch vụ hợp lệ** (số liệu hoàn toàn giả định):

| Mốc đạt | Số journey duy nhất | Tỷ lệ trên toàn bộ 100 | Tỷ lệ chuyển từ mốc trước |
|---|---:|---:|---:|
| Request accepted | 100 | 100% | — |
| Provisioning ready | 92 | 92% | 92% |
| Repository build/test pass | 81 | 81% | 88,0% của 92 |
| First deployment healthy | 68 | 68% | 84,0% của 81 |
| Telemetry/catalog verified | 60 | 60% | 88,2% của 68 |

Các tỷ lệ chuyển bước đã được làm tròn. Nếu DoD yêu cầu telemetry thì outcome hoàn tất là **60%**, không phải 92% “provisioning ready”. Nếu đội nền tảng chỉ báo 92%, họ đang trả lời một câu hỏi khác.

**Lưu ý:** Funnel này giả định các mốc xuất hiện theo thứ tự và cùng một tập journey đủ thời gian quan sát. Nếu người dùng đã có repo trước khi cấp môi trường, phải xác định lại mốc theo thực tế; không ép pipeline khác nhau vào một thứ tự giả.

### 7.4. Phân vị và dữ liệu lệch

Khi thời gian tạo dịch vụ có một số hành trình kéo dài nhiều ngày, **trung bình** có thể bị chi phối bởi vài giá trị rất lớn. Nên báo cùng lúc median và phân vị cao, ví dụ p90, theo từng path/cohort.

Không dùng p90 từ một nhóm rất nhỏ như sự thật chắc chắn; cần ghi rõ cỡ mẫu, khoảng thời gian và độ biến động. Khi người dùng bất ngờ mất vài giờ do ticket, cần đọc **trace hành trình** để biết thời gian nằm ở provisioning, chờ review hay sửa code.

## 8. Bổ sung định tính: kết quả kỹ thuật chưa mô tả hết trải nghiệm

Event và dashboard trả lời “điều gì xảy ra”, nhưng thường không biết đầy đủ “tại sao người dùng làm vậy”. Một hành trình thành công có thể vẫn gây khó hiểu, lo lắng hoặc cần nhiều giải pháp tạm không được log.

### 8.1. Ba cách thu thập bổ trợ

**Quan sát task-based usability:** mời developer thực hiện nhiệm vụ chuẩn trong môi trường thử, quan sát nơi họ dừng, chọn sai menu, xem docs hoặc lặp thao tác. Không nhắc quá sớm; ghi lại bước nào khó và bằng chứng nào họ cần.

**Phỏng vấn ngắn sau task:** hỏi phần nào là trở ngại, nơi họ cần trợ giúp, điều họ mong đợi nhưng IDP không cung cấp, và họ có đủ tin tưởng để dùng lại hay không.

**Survey định kỳ theo hành trình:** hỏi mức dễ tìm golden path, rõ ràng của lỗi, niềm tin vào việc deploy và điều tra sự cố, thời gian xử lý thủ công. Giữ câu hỏi ổn định để so theo kỳ; có thể thay câu hỏi theo mục tiêu nghiên cứu và cần ghi nhận thay đổi.

### 8.2. Mẫu câu hỏi tránh dẫn dắt

Không nên hỏi “Bạn có thấy portal mới rất dễ dùng không?”. Nên hỏi:

- “Bước nào khiến bạn mất nhiều thời gian nhất, và bạn đang cố đạt điều gì?”
- “Khi operation báo thành công, bạn đã dựa vào bằng chứng nào để tin dịch vụ chạy được?”
- “Có việc gì bạn phải nhờ một người khác làm thay không?”
- “Điều gì làm bạn khó chọn đúng golden path?”
- “Khi deployment không ready, bạn nhìn vào đâu đầu tiên? Thông tin nào còn thiếu?”
- “Nếu dùng lại lộ trình vào tuần sau, điều gì bạn muốn khác đi?”

Ghi lại **trích dẫn ngắn, bối cảnh và mức độ phổ biến**; không biến một ý kiến của một người thành sự thật phổ quát. Nên kết hợp định tính với số liệu hành trình và ticket để xem cùng một điểm nghẽn có lặp lại không.

### 8.3. Bảo vệ quyền riêng tư và niềm tin của nhân viên

Dữ liệu DX nên được dùng để **cải thiện hệ thống**, không để chấm điểm cá nhân. Các nguyên tắc tốt:

- Đo theo journey/team/cohort khi có thể, không hiển thị bảng xếp hạng developer.
- Thu thập tối thiểu dữ liệu cần thiết, hạn chế ID cá nhân và quy định thời gian lưu.
- Giải thích mục đích telemetry, phân quyền xem và cách phản hồi.
- Không dùng dữ liệu commit, test fail hoặc retry cá nhân để suy diễn năng lực của một nhân viên.
- Tách nghiên cứu ẩn danh/tự nguyện khỏi dữ liệu phải ghi cho an ninh vận hành.

Nếu developer sợ việc thất bại sẽ được dùng để đánh giá cá nhân, họ có thể né golden path, bỏ qua công cụ hoặc cung cấp phản hồi thiếu trung thực. Điều đó làm cả trải nghiệm lẫn đo lường tệ hơn.

## 9. Những bẫy khiến chỉ số đẹp nhưng kết quả không cải thiện

### 9.1. Goodhart's law trong bối cảnh IDP

Khi một chỉ số trở thành mục tiêu duy nhất, người quản lý có thể vô tình tạo động lực cải thiện **con số** thay vì **trải nghiệm thực**:

| Chỉ số bị tối ưu một chiều | Cách con số đẹp lên nhưng outcome xấu đi | Chỉ số/câu hỏi đối trọng |
|---|---|---|
| Số dịch vụ tạo mới | Sinh nhiều repo demo không dùng thật | Tỷ lệ đạt first healthy deploy và tiếp tục dùng |
| Tốc độ provisioning | Đánh dấu READY khi chưa có repo hoặc quyền đầy đủ | DoD end-to-end và trạng thái thực tế |
| Time to deploy | Bỏ test/gate hoặc coi apply manifest là success | Policy conformance, smoke test, artifact match |
| Self-service completion | Gắn nhãn ticket hỗ trợ thành “không cần hỗ trợ” | Phân loại operator intervention và nghiên cứu task |
| Adoption rate | Ép mọi team dùng path dù nhu cầu không phù hợp | Task success theo use case, ngoại lệ hợp lệ |
| CI success rate | Xóa bớt test khó hoặc không chạy test nghiệp vụ | Độ bao phủ kiểm chứng và lỗi sau release |
| “No incidents” | Không có telemetry/alert, lỗi không được ghi nhận | Data quality, alert coverage và trải nghiệm người dùng |
| Giảm ticket | Chặn kênh hỗ trợ thay vì giải quyết lỗi | Completion rate, thời gian mắc kẹt, satisfaction |
| Chi phí môi trường giảm | Hạ resource quá mức gây timeout/OOM | Reliability, latency, saturation và user outcome |

**Không dùng một điểm composite duy nhất để che giấu trade-off.** Một bản scorecard cần đặt tốc độ, outcome và guardrails cạnh nhau. Nếu metric tốc độ tốt hơn nhưng tính an toàn giảm, quyết định sản phẩm phải giải thích rõ.

### 9.2. Adoption là chỉ dấu chứ chưa phải thành công

Một golden path có adoption cao có thể do công ty bắt buộc dùng; developer vẫn có thể phải viết nhiều workaround. Ngược lại, adoption thấp có thể do ít workload thuộc phạm vi hoặc do người dùng không tìm thấy đúng template.

Vì vậy nên đặt ba câu hỏi riêng:

1. **Reach:** Trong nhóm workload thực sự phù hợp, bao nhiêu người biết và chọn path?
2. **Effectiveness:** Trong số journey hợp lệ, bao nhiêu đạt outcome mong muốn với chất lượng cần thiết?
3. **Fit:** Người dùng nào không chọn vì nhu cầu đặc thù thực sự nằm ngoài phạm vi; có alternative path hoặc off-ramp phù hợp không?

Không tính tổng số service của tổ chức làm mẫu số adoption cho một path chỉ hỗ trợ HTTP API stateless. Mẫu số sai sẽ khiến team đưa ra kế hoạch mở rộng thiếu căn cứ.

### 9.3. Không “đẩy” lỗi vào người dùng để cải thiện KPI của platform

Nếu operation tạo repo thành công nhưng template không build do cấu hình lỗi, đó là vấn đề chất lượng platform, không nên đổi nhãn thành “developer error”. Nếu code nghiệp vụ test fail thật, đội ứng dụng có trách nhiệm sửa, nhưng tài liệu và message lỗi của CI vẫn thuộc chất lượng trải nghiệm platform.

**Phân chia trách nhiệm giúp điều tra**, không phải hợp thức hóa việc loại mọi journey khó khỏi số liệu. Nên trình bày cả completion thực tế lẫn breakdown nguyên nhân, có trường **unattributed/unknown** khi chưa đủ bằng chứng.

### 9.4. Những giới hạn khác cần ghi trong báo cáo

- **Selection bias:** developer có kinh nghiệm thường thử path mới sớm hơn; nếu chỉ so người dùng sớm với người mới, kết quả dễ sai.
- **Seasonality và workload mix:** kỳ trước chủ yếu API đơn giản, kỳ sau chủ yếu workload có database; cần chuẩn hóa phạm vi.
- **Incomplete observation:** hành trình mở cuối kỳ chưa có đủ thời gian; kết quả thấp giả do censoring.
- **Survivorship bias:** chỉ khảo sát người đã deploy thành công sẽ bỏ qua nhóm bỏ dở.
- **Missing instrumentation:** telemetry bị mất không có nghĩa người dùng thất bại hoặc thành công.
- **Metric definition drift:** thay DoD hoặc event schema giữa hai kỳ nhưng vẫn vẽ một đường trend liên tục.
- **Small samples:** một vài journey có thể tạo biến động lớn; cần hiển thị cỡ mẫu, không suy kết quả quá tự tin.
- **Simpson's paradox:** tổng thể cải thiện nhờ thay đổi cơ cấu cohort, trong khi từng nhóm trải nghiệm có thể không đổi hoặc xấu đi.

## 10. Kiểm chứng cải tiến golden path bằng thí nghiệm và so sánh

Một thay đổi như **thêm progress page**, **sinh pipeline mới** hoặc **sửa tài liệu lỗi quota** có thể trùng thời điểm tỷ lệ hoàn tất tăng. Điều đó không tự chứng minh thay đổi ấy gây ra cải thiện. Nên chủ động xây kế hoạch kiểm chứng.

### 10.1. Viết giả thuyết trước khi làm

Mẫu giả thuyết:

> Với developer lần đầu tạo Java HTTP API, nếu portal chỉ rõ **quyền/owner và quota trước provisioning**, tỷ lệ request hợp lệ sẽ tăng và số hành trình thất bại ở bước tạo tài nguyên giảm, trong khi chính sách authorization vẫn được thực thi đầy đủ.

Từ đó xác định:

| Thành phần | Cách định nghĩa |
|---|---|
| Đối tượng | Developer lần đầu, use case Java HTTP API, môi trường dev |
| Thay đổi | Preflight rights/quota check và thông báo có hướng sửa |
| Outcome chính | Tỷ lệ first healthy deployment trong cửa sổ đo |
| Leading indicator | Tỷ lệ request được chấp nhận, lỗi thiếu quyền/quota sau submit |
| Guardrails | Không cấp quyền ngoài policy; không tăng tỷ lệ lỗi runtime |
| Baseline | Cùng định nghĩa, cùng phạm vi, trước thay đổi |
| Phương pháp | Pilot có nhóm so sánh phù hợp; hoặc phased rollout |
| Điều kiện dừng | Tăng lỗi bảo mật/không ổn định hoặc telemetry không đáng tin |
| Người quyết định | Product owner golden path cùng các owner kỹ thuật liên quan |

### 10.2. Chọn thiết kế kiểm chứng phù hợp

**Randomized A/B testing** có thể thích hợp cho thay đổi UI/UX có mức rủi ro thấp, đủ traffic và không ảnh hưởng đến các guardrails bắt buộc. Phải duy trì cùng quyền và chức năng cần thiết giữa hai nhóm; không randomize việc **bỏ qua chính sách an toàn** để lấy số đo.

**Phased rollout / canary cho nền tảng:** đưa phiên bản mới cho một số team hoặc cohort trước, thu bằng chứng ổn định rồi mở rộng. Cần hiểu các team thử sớm có thể khác nhóm còn lại.

**Before-after comparison:** dễ thực hiện nhưng bị ảnh hưởng bởi mùa vụ, thay đổi workload và kinh nghiệm đội ngũ. Không gọi mối tương quan đơn thuần là nhân quả.

**Difference-in-differences hoặc matched cohorts:** có thể hữu ích khi có nhóm chưa thay đổi và dữ liệu đủ tốt, nhưng đòi hỏi kiểm tra giả định về xu hướng nền, khả năng so sánh và các yếu tố tác động khác.

**Task-based usability study:** phù hợp khi không đủ mẫu event cho phân tích định lượng hoặc cần tìm nguyên nhân cụ thể của ma sát. Có thể cung cấp bằng chứng sản phẩm rất tốt mà không cần thống kê phức tạp.

### 10.3. Kỷ luật trước và sau thử nghiệm

1. Đăng ký trước câu hỏi, population, chỉ số, logic dữ liệu và khoảng đánh giá.
2. Kiểm tra instrumentation của cả nhóm thử và nhóm so sánh.
3. Đảm bảo thay đổi không phá contract bảo mật/hỗ trợ.
4. Theo dõi phân phối theo cohort và những guardrails ngoài metric chính.
5. Thu thập phản hồi định tính, nhất là nơi người dùng bỏ dở.
6. Ghi cả kết quả không thuận lợi, không chỉ “thắng” hoặc “tăng”.
7. Công bố điều kiện áp dụng, mức không chắc chắn và kế hoạch rollback.
8. Ra quyết định mở rộng, chỉnh sửa hoặc dừng dựa trên bằng chứng đã thống nhất.

Với mẫu nhỏ, có thể ưu tiên **mức thay đổi thực tế, khoảng biến động và tình huống thất bại cụ thể** hơn là nỗ lực chứng minh ý nghĩa thống kê bằng các con số thiếu cơ sở.

## 11. Case study: đánh giá cải tiến Java HTTP API golden path

### 11.1. Vấn đề và thay đổi giả định

Trong một quý, đội nền tảng nhận phản hồi rằng việc tạo **inventory-api** và các API tương tự có hai điểm nghẽn:

- Thông báo lỗi provisioning thiếu quyền/quota không rõ, khiến developer mở ticket.
- Dịch vụ đã deploy nhưng link telemetry trong service catalog thường chưa hoạt động hoặc thiếu metadata service/environment.

Đội bổ sung preflight validation ở self-service API, trạng thái operation dễ hiểu và bài kiểm tra telemetry sau deploy. Đồng thời cập nhật quickstart có ví dụ kiểm chứng. Mục tiêu sản phẩm là tăng **tỷ lệ developer đạt deployment usable bằng self-service**, không phải tăng số repository.

### 11.2. Dữ liệu đánh giá giả định

Giả sử hai kỳ so sánh đều có **100 journey hợp lệ**, cùng loại workload, cùng môi trường dev và **đã đủ cửa sổ quan sát**. Dữ liệu dưới đây hoàn toàn **giả định để minh họa phân tích**, không phải kết quả thực của một IDP.

| Chỉ số | Trước cải tiến | Sau cải tiến |
|---|---:|---:|
| Journey hợp lệ, đủ thời gian quan sát | 100 | 100 |
| Provisioning ready | 90 | 96 |
| Build/test đầu tiên đã pass | 80 | 88 |
| First deployment healthy | 70 | 82 |
| Telemetry và catalog verified, đạt DoD | 60 | 76 |
| Đạt DoD không cần operator thao tác thủ công | 44 | 68 |
| Đạt DoD nhưng có operator can thiệp | 16 | 8 |
| Journey có ít nhất một support ticket liên quan | 38 | 21 |
| Median TTFHD của journey hoàn tất | 94 phút | 62 phút |
| p90 TTFHD của journey hoàn tất | 420 phút | 175 phút |
| Lượt ghi nhận bỏ qua mandatory policy gate | 0 | 0 |

**Giải thích:** Outcome hoàn tất theo DoD là 60/100 = **60%** trước và 76/100 = **76%** sau, tương ứng **tăng 16 điểm phần trăm**. Đây không phải tăng 16% tương đối; mức tăng tương đối là khoảng **26,7%** so với mức 60% ban đầu.

Self-service outcome tăng từ **44% lên 68%**, tức **24 điểm phần trăm**. Nếu tính riêng những hành trình **đã hoàn tất**, tỷ lệ không cần operator tăng từ 44/60 ≈ **73,3%** lên 68/76 ≈ **89,5%**. Hai tỷ lệ trả lời câu hỏi khác nhau; không dùng chúng thay thế cho nhau.

Median TTFHD của **nhóm hoàn tất** giảm từ 94 xuống 62 phút, nhưng cần lưu ý **thành phần nhóm hoàn tất đã thay đổi**: nhiều journey khó hơn có thể đã hoàn tất trong kỳ sau. Không nên diễn giải median giảm là tất cả developer đều nhanh hơn đúng 32 phút.

### 11.3. Funnel cho biết nên điều tra ở đâu

Dựa trên bảng giả định:

| Chặng | Trước | Sau | Tỷ lệ chuyển chặng trước → sau |
|---|---:|---:|---|
| Accepted → Provision ready | 100 → 90 | 100 → 96 | 90,0% → 96,0% |
| Provision ready → Build/test pass | 90 → 80 | 96 → 88 | 88,9% → 91,7% |
| Build/test pass → Deploy healthy | 80 → 70 | 88 → 82 | 87,5% → 93,2% |
| Deploy healthy → Observability DoD | 70 → 60 | 82 → 76 | 85,7% → 92,7% |

Phân tích gợi ý tỷ lệ chuyển bước tốt hơn ở nhiều nơi. Tuy nhiên, chỉ số funnel **không giải thích nhân quả**. Cần mở các journey thất bại để xem lỗi là thiếu quyền, pipeline, app readiness, link catalog hay telemetry; đối chiếu ngày triển khai thay đổi và các yếu tố khác.

**Điều cần nói trong báo cáo:** dữ liệu nhất quán với giả thuyết rằng cải tiến giúp nhiều developer hoàn tất hơn, nhưng cần thêm nghiên cứu cohort/feedback hoặc thử nghiệm có đối chứng để kết luận mức tác động do thay đổi nào tạo ra.

### 11.4. Ba user stories phía sau số liệu

**Story A — Developer mới bị chặn quyền:** trước khi sửa portal, người dùng chờ provisioning rồi nhận lỗi chung. Sau cải tiến, preflight báo thiếu quyền team ngay, link đúng quy trình xin quyền. Outcome cải thiện không chỉ do giảm thời gian chạy API mà do **biết bước tiếp theo phải làm gì**.

**Story B — Dịch vụ đã ready nhưng thiếu telemetry:** portal trước đây gắn nhãn thành công ngay khi pod ready. User không tìm được logs và phải hỏi platform. Bộ kiểm tra mới liên kết dashboard và service ID, nên **DoD phản ánh giá trị thật**; nếu telemetry chưa sẵn sàng, hệ thống báo rõ phần nào chưa đạt.

**Story C — CI fail do code nghiệp vụ:** một developer viết test chưa đúng; pipeline chặn như dự kiến. Đây không phải lý do bỏ test để đẩy tỷ lệ completion. Chất lượng platform cần được đánh giá qua việc report CI chỉ đúng lỗi, documentation hữu ích và developer sửa được.

Ba story minh họa cách **kết hợp event và nghiên cứu định tính** để tránh kết luận đơn giản từ một biểu đồ.

### 11.5. Quyết định sản phẩm tiếp theo

Một kết quả giả định có thể dẫn tới các ưu tiên:

1. **Giữ preflight validation** và kiểm tra nó không bỏ qua authorization thực thi.
2. **Cải thiện telemetry verification** ở những runtime còn thiếu metadata.
3. **Tăng tính tìm thấy của quickstart** và đưa link xử lý lỗi vào response API.
4. **Giảm độ trễ CI** tại những cohort có feedback time cao.
5. **Điều tra 24 journey chưa đạt DoD** sau cải tiến theo nhóm nguyên nhân; không chỉ ăn mừng 76 journey thành công.
6. **Theo dõi dài hạn** khi cohort thay đổi và kiểm tra những rủi ro mới sau release.

## 12. Chuyển phân tích thành backlog cải tiến

Dashboard không tự tạo giá trị. Đội nền tảng cần quy trình biến dữ liệu thành giả thuyết, thử nghiệm và thay đổi sản phẩm có owner.

### 12.1. Từ dấu hiệu đến nguyên nhân

Ví dụ nhìn thấy “nhiều journey không đạt CI pass”:

~~~mermaid
flowchart TD
    Signal["Outcome giảm: CI pass sau scaffold thấp"] --> Segment["Phân nhóm path/version/team/loại test"]
    Segment --> Evidence["Đọc event, test report, ticket và quan sát task"]
    Evidence --> Cause{"Nguyên nhân chính?"}
    Cause -- "Template sinh code lỗi" --> FixTemplate["Sửa template + scaffold smoke test"]
    Cause -- "Thông báo CI mơ hồ" --> FixUX["Sửa thông báo lỗi + docs"]
    Cause -- "Nghiệp vụ/test thực tế" --> Guidance["Cung cấp tooling và hướng dẫn phù hợp"]
    Cause -- "Dữ liệu không đủ" --> Instrument["Bổ sung instrumentation/định nghĩa"]
    FixTemplate --> Validate["Kiểm chứng outcome sau thay đổi"]
    FixUX --> Validate
    Guidance --> Validate
    Instrument --> Validate
~~~

Đừng quyết định “thêm server CI” chỉ vì pipeline chậm nếu thời gian chủ yếu nằm ở chờ phê duyệt hoặc vòng test nghiệp vụ. Cần chia **elapsed time** theo từng đoạn và hỏi người dùng phần nào họ muốn platform chịu trách nhiệm.

### 12.2. Ưu tiên backlog bằng tác động người dùng

Một bộ câu hỏi định tính trước khi xếp hạng:

| Chiều | Câu hỏi đánh giá |
|---|---|
| Reach | Bao nhiêu journey/use case thực sự gặp vấn đề? |
| Outcome impact | Nếu sửa, tỷ lệ hoàn tất hoặc thời gian/nỗ lực có thể cải thiện ra sao? |
| Risk | Có rủi ro bảo mật, dữ liệu, availability hay tuân thủ nghiêm trọng không? |
| Confidence | Bằng chứng là event, task study, ticket hay chỉ một suy đoán? |
| Effort | Cần bao nhiêu tích hợp, migration, tài liệu và hỗ trợ lâu dài? |
| Reversibility | Nếu giải pháp không tốt, có rollback hoặc thử nghiệm giới hạn không? |
| Fit | Vấn đề thuộc use case của golden path hay ngoài phạm vi đã công bố? |

Không nhất thiết gán một công thức điểm số máy móc. Rủi ro bắt buộc hoặc lỗi gây mất dữ liệu có thể cần ưu tiên dù số journey bị ảnh hưởng ít. Đối với UX, có thể dùng một khung như **reach × impact × confidence / effort** làm phương tiện thảo luận, nhưng phải ghi rõ đây là **ước lượng**, không phải sự thật khách quan.

### 12.3. Đặt hành động kế tiếp sau mỗi review

Mỗi insight nên kết thúc bằng:

- **Owner** của quyết định và thay đổi.
- **Vấn đề có bằng chứng**: metric, path/version, cohort, ví dụ journey.
- **Giả thuyết** về nguyên nhân và giải pháp.
- **Thay đổi dự kiến**, phạm vi thử và ngày review.
- **Outcome/guardrail** cần quan sát trước và sau.
- **Tiêu chí dừng hoặc rollback** nếu xuất hiện tác động xấu.

Nếu không có hành động được sở hữu, báo cáo DX sẽ trở thành hoạt động trình bày số liệu định kỳ chứ không phải vòng cải tiến sản phẩm.

## 13. Đánh giá nhiều golden path mà không so sánh khập khiễng

Đường chuẩn tạo HTTP API, queue worker, data pipeline và database có **các job khác nhau**. Có thể áp dụng cùng **khung tư duy outcome** nhưng thay DoD và thời gian mục tiêu theo từng use case.

### 13.1. Ma trận outcome cho các path

| Golden path | Job thực tế | DoD dùng để đo completion | Quality guardrails |
|---|---|---|---|
| **Java HTTP API** | Đưa API mẫu lên dev và kiểm tra hoạt động | Repo/test pass, artifact, runtime ready, smoke + telemetry | Network, identity, policy, logs, owner |
| **Queue worker** | Chạy worker nhận và xử lý message thử | Deploy worker, xử lý message, xác nhận retry/ack và signal | Idempotency, dead-letter, quyền queue |
| **Batch job** | Chạy job theo lịch/trigger và xác nhận đầu ra | Job thực thi tới trạng thái thành công, output hợp lệ | Retry, timeout, resource quota, dữ liệu thử |
| **Managed database** | Cấp database phục vụ ứng dụng được ủy quyền | Resource ready, kết nối bằng identity hợp lệ, backup config nếu cần | Encryption, access policy, backup/retention |
| **Frontend static app** | Phát hành build lên môi trường test | Artifact được deploy, URL thử hoạt động, health/smoke | Headers, exposure, policy, ownership |
| **Stream processor** | Xử lý luồng dữ liệu với state/checkpoint | Xử lý tập sự kiện, checkpoint/restore đạt điều kiện | Processing lag, dữ liệu, recovery, blast radius |

Không nên xếp hạng “path tốt nhất” chỉ bằng số phút từ request đến DoD: cấp database và triển khai HTTP API có công việc khác nhau. Có thể dùng **task completion, self-service, ma sát và chất lượng** như các chiều chung, rồi so **xu hướng trong cùng path/cohort** để đưa ra quyết định.

### 13.2. Kết quả của service owner và đội vận hành

Trong nhiều trường hợp, “tạo dịch vụ” là outcome ban đầu, còn value của IDP kéo dài:

- Thay đổi cấu hình/tài nguyên mà không cần mở ticket đặc biệt.
- Tăng phiên bản runtime/template theo hợp đồng được hỗ trợ.
- Tìm team owner của dependency qua catalog.
- Điều tra lần phát hành lỗi từ dashboard tới commit trong thời gian ngắn hơn.
- Rollback hoặc recovery theo runbook đã kiểm thử.
- Hủy tài nguyên thử nghiệm, giải phóng quota và chi phí an toàn.

Nên có **outcome metrics theo vòng đời**, không chỉ một cohort onboarding. Tuy nhiên, đừng gộp tất cả thành một phép đo thiếu ranh giới; mỗi công việc cần start/end riêng.

## 14. Scorecard vận hành và nhịp review sản phẩm

Một scorecard tốt cho đội nền tảng cần **ngắn, có thể hành động, có đường drill-down và nêu độ tin cậy dữ liệu**.

### 14.1. Mẫu scorecard cho một golden path

| Mục | Câu hỏi phải trả lời | Trạng thái minh họa |
|---|---|---|
| Path/scope/version | Đang đánh giá chính xác lộ trình nào? | Java HTTP API 3.x / dev |
| Population | Bao nhiêu journey hợp lệ và đủ thời gian đo? | 100 kỳ này (giả định) |
| User outcome | Bao nhiêu người hoàn tất DoD? | 76/100 (giả định) |
| Self-service | Bao nhiêu người hoàn tất không cần operator? | 68/100 (giả định) |
| Speed | Median/p90 tới outcome là bao nhiêu? | 62/175 phút (giả định) |
| Funnel | Rơi nhiều nhất ở bước nào? | Xem chuyển bước theo cohort |
| Quality | Security/reliability/operability có vấn đề không? | Đọc các guardrails cùng outcome |
| Qualitative evidence | Những lý do người dùng nêu là gì? | Task study, issue/ticket có ngữ cảnh |
| Data confidence | Event thiếu, pending, mẫu có đủ không? | Có bảng chất lượng dữ liệu |
| Next decision | Ai làm việc gì và kiểm chứng ra sao? | Owner, thử nghiệm, ngày review |

**Không biến scorecard thành báo cáo hiệu suất cá nhân**. Dữ liệu chi tiết có thể phục vụ debug theo quyền, nhưng bản review sản phẩm nên trình bày theo journey/cohort và ẩn danh khi thích hợp.

### 14.2. Nhịp hoạt động gợi ý

**Trong vận hành hằng ngày:** theo dõi sự cố platform, lỗi provisioning/CD và sự suy giảm dữ liệu đo lường, nhất là những lỗi chặn hoàn toàn golden path. Những tín hiệu này thuộc vận hành, không cần đợi review DX.

**Hằng tuần hoặc mỗi chu kỳ sản phẩm:** đọc funnel, top error reasons và những ticket lặp lại; xem các phản hồi gần nhất; tạo hoặc điều chỉnh backlog có owner.

**Theo quý hoặc chu kỳ chiến lược:** đánh giá kết quả theo use case, mức adoption của cohort phù hợp, chi phí hỗ trợ, nợ phiên bản, sự thay đổi của developer effort và vấn đề sản phẩm cần đầu tư dài hạn. Chu kỳ cụ thể phụ thuộc tốc độ thay đổi và quy mô người dùng, không phải quy tắc bắt buộc.

### 14.3. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Platform product owner** | Chọn job/outcome, ưu tiên backlog, công bố phạm vi và quyết định |
| **Platform engineering** | Instrument API/provisioning/CI/CD, giữ chất lượng dịch vụ và test |
| **Developer experience / research** | Thử nghiệm task, phỏng vấn, nghiên cứu điểm ma sát |
| **Data/analytics** | Định nghĩa KPI, xử lý chất lượng dữ liệu, cohort và dashboard |
| **Security/SRE** | Bảo đảm guardrails, rủi ro và operability không bị tối ưu ngược |
| **Service teams** | Cung cấp tình huống thực, kiểm tra DoD nghiệp vụ và phản hồi |
| **Support** | Phân loại ticket/handoff và đóng vòng phản hồi với platform |

Không bắt buộc mỗi vai trò là một đội riêng. Điều quan trọng là **có người sở hữu câu hỏi outcome, định nghĩa số liệu và quyết định cải tiến**, chứ không giao hết cho một dashboard.

## 15. Quy trình triển khai đo outcome theo từng bước

Nếu tổ chức mới bắt đầu, không cần xây hệ phân tích phức tạp ngay. Có thể tiến theo một hành trình vừa đủ nhỏ để có kết quả đáng tin.

### Giai đoạn 1 — Chọn một job và định nghĩa DoD

- Chọn một golden path có lượng người dùng đủ để quan sát, ví dụ Java HTTP API.
- Phỏng vấn một số developer và đọc support tickets để xác nhận công việc họ cần làm.
- Viết DoD có thể test: request hợp lệ → repo/build → deployment healthy → telemetry.
- Chốt ranh giới: dev hay production, runtime nào, hỗ trợ tới đâu.
- Định nghĩa outcome chính và vài guardrails quan trọng.

**Deliverable:** một bản outcome contract được developer và platform owner đồng ý.

### Giai đoạn 2 — Nối định danh và thu sự kiện tối thiểu

- Dùng service ID và journey/operation ID nhất quán.
- Instrument accepted, provision ready/fail, CI pass/fail, deployment verified, telemetry verified.
- Liên kết hỗ trợ thủ công bằng reason code/ticket theo phạm vi cho phép.
- Xây kiểm tra duplicate, missing events, timestamp và quyền truy cập.
- Chọn cửa sổ quan sát và quy tắc pending/cancelled.

**Deliverable:** một journey fact table đáng tin, không nhất thiết có dashboard phức tạp.

### Giai đoạn 3 — Dựng baseline

- Tính completion rate và TTFHD có cỡ mẫu, phân vị.
- Tách self-service vs assisted, failed vs pending, path/version/cohort.
- Vẽ funnel và tìm các đoạn mất nhiều thời gian.
- Kiểm tra một số journey từ đầu tới cuối để xác minh phép đo trùng với thực tế.
- Thực hiện ít nhất vài quan sát task hoặc phỏng vấn để kiểm tra nguyên nhân.

**Deliverable:** baseline scorecard với hạn chế dữ liệu được công bố.

### Giai đoạn 4 — Thử một cải tiến rõ ràng

- Chọn điểm ma sát có bằng chứng và thuộc phạm vi nền tảng.
- Viết giả thuyết, tiêu chí thành công, guardrails và cách so sánh.
- Thay đổi trong phạm vi nhỏ, có rollback khi cần.
- Theo dõi outcome sau thay đổi, không chỉ event của tính năng mới.
- Tài liệu hóa kết luận và điều cần điều tra tiếp.

**Deliverable:** một quyết định sản phẩm dựa trên kết quả, không phải cảm giác.

### Giai đoạn 5 — Mở rộng sang nhiều path và vòng đời

- Chuẩn hóa metric dictionary và event schema có version.
- Thêm use case worker, batch, database với DoD riêng.
- Mở outcome cho các job vận hành: upgrade, rollback, decommission.
- Cân bằng metric nền tảng với guardrails bảo mật, chi phí và reliability.
- Duy trì research, support feedback và quyết định backlog định kỳ.

**Deliverable:** một hệ thống đánh giá IDP theo giá trị thực cho người dùng qua nhiều hành trình.

## 16. Checklist kiểm chứng chất lượng đánh giá golden path

### Về mục tiêu và outcome

- [ ] Có job-to-be-done rõ, nhóm người dùng và use case thuộc phạm vi.
- [ ] DoD xác định từ nhu cầu người dùng, không chỉ từ trạng thái công cụ.
- [ ] Outcome được phân biệt với output và impact dài hạn.
- [ ] Có ít nhất một phép đo task completion và quality guardrails.
- [ ] Có tiêu chí phù hợp với từng loại workload; không ép mọi path vào HTTP probe.
- [ ] Đơn vị phân tích, start/end, kỳ đo và cửa sổ quan sát được công bố.

### Về chất lượng dữ liệu

- [ ] Journey/service/operation/deployment có ID để correlation.
- [ ] Event đến từ nguồn có thẩm quyền, có schema và version.
- [ ] Có phân biệt pending, abandoned, failed, rejected, out-of-scope và completed.
- [ ] Có xử lý duplicate, sự kiện trễ, timestamp lệch và missing signals.
- [ ] Tính đúng mẫu số, có cỡ mẫu và phân vị thích hợp.
- [ ] Có phân đoạn theo path, version, môi trường và loại workload phù hợp.
- [ ] Quyền riêng tư developer và bảo vệ dữ liệu nội bộ được tôn trọng.
- [ ] Có thể truy ngược kết quả KPI tới bằng chứng journey, không phải chỉ giá trị tổng.

### Về diễn giải và cải tiến

- [ ] Báo các guardrails cùng chỉ số tốc độ và completion.
- [ ] Không gọi correlation là causation nếu không đủ bằng chứng.
- [ ] Có nghiên cứu định tính và support tickets để hiểu nguyên nhân.
- [ ] Chỉ số adoption được đọc theo population phù hợp, không xem là kết quả duy nhất.
- [ ] Có giả thuyết, phương pháp kiểm chứng và điều kiện dừng/rollback cho thay đổi.
- [ ] Review tạo ra backlog/action có owner và ngày xem lại.
- [ ] Có xem các journey chưa hoàn tất, không chỉ nghiên cứu người thành công.
- [ ] Scorecard nêu rõ phạm vi, dữ liệu chưa đủ và mức chắc chắn.

## 17. Bài tập thực hành

### Bài tập A — Thiết kế thước đo cho golden path tạo worker

Nền tảng có golden path tạo **notification-worker** từ template, cấp quyền queue và triển khai lên dev. Bộ phận product muốn “tăng adoption”, còn developer cho biết thường không biết worker có thực sự nhận message hay không.

Hãy đề xuất:

1. Job-to-be-done và DoD kiểm chứng được bằng một message thử.
2. Ít nhất sáu sự kiện cần ghi từ request đến xử lý message, gồm ID để liên kết.
3. Công thức completion rate, time to first healthy processing và self-service rate.
4. Chỉ số guardrail: retry, dead-letter, quyền queue, dữ liệu và resource.
5. Một task study giúp phát hiện vì sao người dùng không tin trạng thái “deploy success”.
6. Một đề xuất cải tiến và kế hoạch thử nghiệm có tiêu chí dừng.

### Bài tập B — Phân tích funnel và đề xuất ưu tiên

Trong 120 journey hợp lệ của một path, số lượng vượt qua từng mốc là:

| Mốc | Journey đạt |
|---|---:|
| Accepted | 120 |
| Provision ready | 114 |
| CI pass | 103 |
| Deployment healthy | 89 |
| Telemetry verified | 75 |

Giả sử tất cả journey đã đủ thời gian quan sát và các mốc tuần tự, hãy tính:

- Tỷ lệ hoàn tất khi DoD có telemetry.
- Tỷ lệ chuyển giữa các giai đoạn.
- Giai đoạn nào có số journey rời lớn nhất?
- Một nguyên nhân khả dĩ cho mỗi đoạn mất nhiều journey.
- Dữ liệu bổ sung cần thu để tránh kết luận sai.
- Một backlog item cùng outcome chính và guardrail để kiểm chứng.

*Gợi ý:* tỷ lệ hoàn tất cuối là **75/120 = 62,5%**. Số mất ở mỗi chặng lần lượt là 6, 11, 14 và 14. Không thể biết nguyên nhân chỉ từ bảng funnel.

### Bài tập C — Nhận diện metric gaming

Một đội báo cáo:

> “Golden path nhanh hơn 35% vì chúng tôi bỏ kiểm tra sau deploy và đổi trạng thái sang success ngay khi CD áp manifest. Ticket hỗ trợ giảm vì chúng tôi ẩn nút xin trợ giúp.”

Hãy giải thích:

1. Vì sao đây chưa phải bằng chứng cải thiện outcome?
2. Những tiêu chí DoD/guardrails nào bị thay đổi?
3. Cần khôi phục metric definition và nguồn sự kiện nào?
4. Cách kiểm tra task success thực tế của developer?
5. Phương án cải tiến tốc độ mà không giảm an toàn hoặc khả năng nhận hỗ trợ?

### Câu hỏi tự kiểm tra

1. Hoạt động, đầu ra, kết quả người dùng và tác động dài hạn khác nhau thế nào?
2. Vì sao số repository được tạo không chứng minh golden path thành công?
3. Làm thế nào định nghĩa first healthy deployment mà không đánh đồng với việc cấp tài nguyên thành công?
4. Task completion rate cần xử lý journey pending hoặc bị từ chối thế nào?
5. Self-service completion khác total completion như thế nào?
6. Vì sao median TTFHD giảm chưa chứng minh mọi developer làm việc nhanh hơn?
7. Thông tin nào bắt buộc để nối portal, CI, deployment và telemetry thành một journey?
8. Khi nào dùng task study thay vì cố làm A/B test?
9. Vì sao không thể so tốc độ của HTTP API và stateful stream processor bằng một con số?
10. Khi một KPI tăng nhưng guardrail giảm, product owner nên quyết định ra sao?
11. Những yếu tố nào gây sai lệch khi so số liệu trước/sau một bản golden path?
12. Sau mỗi buổi đọc scorecard, cần có đầu ra gì để cải tiến không dừng ở báo cáo?

**Tiêu chí hoàn tất bài tập:** phương án phải gắn **job → DoD → event/bằng chứng → metric → chẩn đoán → thay đổi → kiểm chứng**; nêu rõ mẫu số, cửa sổ quan sát, guardrails và trách nhiệm thực hiện.

## Kết luận

Đánh giá golden path là đánh giá **công việc mà lập trình viên thực sự làm xong**, không phải chỉ đếm số lần mở portal, số template được dùng hay số tài nguyên đã cấp. Internal Developer Platform có giá trị khi service catalog, self-service API, provisioning, CI/CD, guardrails và observability giúp developer **hoàn thành nhiệm vụ trong phạm vi tự phục vụ được hứa, với bằng chứng hoạt động và khả năng hỗ trợ rõ ràng**.

Một hệ đo đáng tin cần DoD theo từng use case, định nghĩa chỉ số tái lập được, sự kiện có correlation, kiểm soát dữ liệu thiếu, phân tích funnel/cohort và phản hồi định tính. Kết quả cần được đọc cùng chất lượng bảo mật, độ tin cậy, chi phí và vận hành, tránh tối ưu một con số dễ bị thao túng. Khi đội nền tảng liên tục chuyển insight thành giả thuyết, kiểm chứng và cải tiến có chủ sở hữu, golden path được vận hành đúng như **một sản phẩm nội bộ phục vụ kết quả của người phát triển**.


