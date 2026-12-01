# Kết hợp dữ liệu sử dụng với phản hồi định tính của nhóm phát triển

Một Internal Developer Platform (IDP) có thể ghi nhận số lượng service được tạo, số lần dùng template, thời gian provisioning, tỷ lệ deployment thành công và số thao tác được tự động hóa. Những con số này cho biết developer đang sử dụng nền tảng như thế nào. Nhưng chúng không tự giải thích vì sao một nhóm chọn dùng golden path, vì sao nhóm khác quay lại quy trình thủ công, hoặc vì sao một capability được dùng thường xuyên nhưng vẫn gây nhiều khó khăn.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Đánh giá tác động của sản phẩm cần kết hợp dữ liệu sử dụng định lượng với phản hồi định tính từ các nhóm phát triển. Dữ liệu định lượng chỉ ra xu hướng, quy mô và nơi xảy ra friction; phản hồi định tính giúp hiểu bối cảnh, động cơ, workaround và tác động đến công việc. Bài viết trình bày cách đặt câu hỏi đo lường, chọn nguồn dữ liệu, thiết kế nghiên cứu hỗn hợp, phân tích và đối chiếu bằng chứng, bảo vệ quyền riêng tư, rồi chuyển insight thành thay đổi có thể kiểm chứng.

## 1. Vì sao cần kết hợp hai loại bằng chứng?

Dữ liệu định lượng và định tính trả lời những câu hỏi khác nhau. Usage data có thể cho biết 70% service mới được tạo từ template chuẩn, nhưng không cho biết 30% còn lại không dùng template vì thiếu capability, thiếu quyền, không tin tưởng output hay đơn giản là chưa biết tính năng tồn tại. Phỏng vấn có thể tìm ra nguyên nhân, nhưng một vài câu chuyện riêng lẻ không cho biết vấn đề phổ biến đến đâu.

### 1.1. Dữ liệu định lượng cho biết điều gì đang xảy ra

Ví dụ:

- Bao nhiêu team active dùng IDP trong tháng.
- Tỷ lệ request hoàn tất đến trạng thái ready.
- Thời gian từ request đến first successful use.
- Tỷ lệ developer bỏ dở giữa bước cấu hình và provisioning.
- Số lần phải mở ticket hoặc nhờ platform team can thiệp.
- Tỷ lệ deployment qua golden path so với quy trình khác.
- Tỷ lệ resource được tạo nhưng không được sử dụng hoặc bị xóa sớm.

Các số liệu này giúp nhận diện quy mô, tần suất, xu hướng và khác biệt giữa cohort.

### 1.2. Phản hồi định tính giúp giải thích vì sao

Developer có thể mô tả:

- Template thiếu một cấu hình đặc thù nên team phải fork repository.
- Portal báo request thành công nhưng endpoint chưa dùng được.
- Permission model khó hiểu nên developer yêu cầu quyền rộng hơn cần thiết.
- Tài liệu có đủ thông tin nhưng không khớp với phiên bản plugin đang chạy.
- Golden path nhanh với service mới nhưng migration service cũ quá tốn công.
- Team không dùng một capability vì không biết ai chịu trách nhiệm khi có sự cố.

Đây là thông tin về bối cảnh, kỳ vọng, niềm tin và công việc thực tế mà event telemetry khó quan sát trực tiếp.

### 1.3. Kết hợp để tránh kết luận sai

| Usage data | Phản hồi định tính | Cách hiểu tốt hơn |
|---|---|---|
| Template adoption tăng | Developer nói template giúp bắt đầu nhanh nhưng còn thiếu tùy chọn runtime | Adoption tốt, nhưng cần mở rộng khả năng cấu hình có kiểm soát |
| Provisioning time giảm | Team vẫn nói phải chờ approval nhiều giờ | Platform execution nhanh hơn, nhưng gross developer wait chưa giảm tương ứng |
| Portal visits cao | Phỏng vấn cho biết người dùng phải mở portal nhiều lần để tìm thông tin | Traffic cao có thể phản ánh friction, không phải value cao |
| Ticket volume thấp | Developer nói họ tự xử lý workaround bên ngoài IDP | Ít ticket không nhất thiết có nghĩa trải nghiệm tốt |
| Self-service rate cao | Service owner nói nhiều resource phải sửa lại sau provisioning | Automation tăng nhưng quality hoặc readiness có thể chưa đạt |

Không nên dùng một nguồn dữ liệu để thay thế nguồn còn lại. Kết luận đáng tin thường đến từ việc các nguồn hỗ trợ, bổ sung hoặc làm rõ giới hạn của nhau.

## 2. Bắt đầu từ câu hỏi về tác động

Trước khi chọn dashboard hoặc công cụ survey, hãy xác định quyết định nào cần được hỗ trợ. Đo lường chỉ có ích khi nó giúp platform team chọn việc cần cải thiện, kiểm tra một thay đổi hoặc giải thích giá trị của IDP.

### 2.1. Phân biệt activity, outcome và impact

| Lớp | Câu hỏi | Ví dụ IDP |
|---|---|---|
| Activity | Người dùng hoặc hệ thống đã làm gì? | Số lần mở catalog, số template run, số provisioning request |
| Output | Hệ thống đã tạo ra kết quả trực tiếp nào? | Repository, database, pipeline hoặc environment được tạo |
| Outcome | Công việc của developer thay đổi ra sao? | Thời gian đến usable giảm, ít thao tác thủ công, ít lỗi cấu hình |
| Impact | Điều đó đóng góp gì cho tổ chức? | Team đưa service mới ra production nhanh hơn, giảm toil và cải thiện độ tin cậy |

Activity dễ đo nhưng không tự chứng minh impact. Một capability có thể được dùng nhiều vì người dùng buộc phải dùng, trong khi outcome vẫn kém.

### 2.2. Câu hỏi nghiên cứu mẫu

- Developer có thể tự tạo service mà không cần hỗ trợ thủ công không?
- Golden path có giảm thời gian đến khả năng sử dụng thực tế không?
- Những nhóm nào ít dùng IDP và điều gì đang cản trở họ?
- Developer có tin tưởng resource/configuration do template tạo ra không?
- Những bước nào khiến developer rời workflow hoặc chuyển sang công cụ ngoài?
- Sau khi dùng IDP, nhóm có giảm thao tác lặp lại và thời gian xử lý platform toil không?
- Capability mới có giải quyết vấn đề của nhóm mục tiêu hay chỉ tăng số lần tương tác với portal?

### 2.3. Viết giả thuyết có thể kiểm tra

Ví dụ:

> Nếu golden path bổ sung database provisioning và workload identity tự động, các nhóm tạo service mới sẽ giảm số bước cấu hình thủ công và tăng tỷ lệ journey hoàn tất mà không cần ticket hỗ trợ.

Giả thuyết này có cả chỉ số định lượng (journey completion, ticket rate, manual steps) và câu hỏi định tính (developer có thấy workflow dễ hiểu, đáng tin và phù hợp không?).

### 2.4. Xác định phạm vi và đơn vị phân tích

Đơn vị có thể là developer, team, service, provisioning journey hoặc một lần sử dụng capability. Không trộn chúng tùy tiện. Ví dụ, một team có 40 service nhưng chỉ 5 developer active; adoption theo service và adoption theo developer sẽ cho góc nhìn khác nhau.

## 3. Xây dựng khung chỉ số sử dụng

Usage metrics nên bao phủ discovery, activation, successful use, repeated use và outcome. Chỉ số cần có định nghĩa, mẫu số, cửa sổ thời gian và nguồn dữ liệu.

### 3.1. Discovery và awareness

- Số team/developer truy cập catalog.
- Tỷ lệ người dùng mục tiêu biết capability tồn tại, nếu có khảo sát.
- Tỷ lệ lượt xem chuyển thành bắt đầu một journey.
- Số lần tìm kiếm không có kết quả hoặc truy cập tài liệu liên quan.

Portal traffic chỉ phản ánh lượt truy cập. Một người phải tìm kiếm nhiều lần hoặc mở đi mở lại trang có thể đang gặp khó khăn.

### 3.2. Activation và adoption

- Số team có ít nhất một service được tạo qua IDP.
- Tỷ lệ service mới dùng golden path được hỗ trợ.
- Tỷ lệ team mục tiêu kích hoạt capability trong một khoảng thời gian.
- Thời gian từ onboarding đến lần sử dụng thành công đầu tiên.
- Tỷ lệ template được dùng lại sau lần đầu.

Nên định nghĩa rõ `active team`, `active developer` và `adopted service`. Ví dụ, một lần đăng nhập không đủ để xem team đã adopt IDP.

### 3.3. Task success và workflow health

- Journey completion rate.
- Tỷ lệ request đạt readiness contract.
- Tỷ lệ retry, timeout, cancel và manual intervention.
- Tỷ lệ resource phải sửa lại sau provisioning.
- Tỷ lệ deployment rollback hoặc post-ready incident.
- Thời gian từ request đến first successful use.

### 3.4. Repeated use và retention

- Tỷ lệ team quay lại dùng capability trong kỳ tiếp theo.
- Số service mới được tạo qua golden path theo cohort.
- Tỷ lệ service hiện hữu được migrate sang chuẩn IDP.
- Tỷ lệ template/plugin được duy trì trong phiên bản được hỗ trợ.

Retention cần diễn giải theo chu kỳ công việc. Một team chỉ tạo service vài tháng một lần có thể vẫn hài lòng dù không dùng portal mỗi tuần.

### 3.5. Efficiency và toil

- Thời gian developer tự khai báo tiết kiệm được, có baseline và phương pháp rõ.
- Số thao tác/ticket thủ công trên mỗi journey.
- Số lần platform team phải can thiệp.
- Tỷ lệ request cần copy/paste cấu hình hoặc chuyển qua hệ thống ngoài.
- Thời gian platform engineer dành cho support lặp lại so với cải tiến sản phẩm.

Không nên quy đổi mọi phút tiết kiệm thành tiền hoặc năng suất thực tế nếu chưa có giả định và cách xác minh phù hợp.

## 4. Chọn nguồn dữ liệu định lượng

Một bức tranh sử dụng thường cần ghép nhiều nguồn. Mỗi nguồn có coverage, độ trễ và sai lệch riêng.

| Nguồn | Dữ liệu hữu ích | Giới hạn cần biết |
|---|---|---|
| IDP event telemetry | Request, phase, operation state, readiness, retry | Có thể thiếu event hoặc chỉ đo được phần workflow có instrument |
| API/access logs | Request volume, response code, latency | Không chứng minh người dùng hoàn thành công việc |
| Service catalog | Owner, service, template, lifecycle và resource relation | Metadata có thể stale hoặc chưa đồng bộ |
| CI/CD system | Build, deploy, rollback và pipeline duration | Không bao phủ công việc ngoài pipeline |
| Cloud/Kubernetes provider | Resource, usage, capacity và cost | Có thể khó ánh xạ về service/team nếu thiếu tags |
| Ticket/support system | Loại yêu cầu, thời gian xử lý, escalation | Ticket không phản ánh mọi workaround ngoài hệ thống |
| Documentation/search analytics | Nội dung được tìm, query không có kết quả | Lượt đọc không đồng nghĩa hiểu hoặc áp dụng được |
| Survey/feedback forms | Satisfaction, perceived effort, confidence | Có non-response và recall bias |
| Developer research | Bối cảnh và trải nghiệm chi tiết | Mẫu nhỏ, cần thận trọng khi khái quát |

### 4.1. Xác định nguồn có thẩm quyền

Với mỗi chỉ số, ghi nguồn chính và cách đối chiếu. Ví dụ operation readiness lấy từ operation state store; deployment duration lấy từ CI/CD events; team ownership lấy từ catalog có thẩm quyền. Không cộng dữ liệu trùng từ nhiều hệ thống như thể đó là nhiều journey khác nhau.

### 4.2. Dùng định danh liên kết có kiểm soát

`operation_id`, `service_id`, `template_id`, `team_id` và `correlation_id` giúp liên kết event. Các ID này cần ổn định theo semantics và được bảo vệ theo access policy. Không dùng email cá nhân hoặc tên người làm key phân tích nếu không cần.

### 4.3. Ghi nhận version và thời điểm

Usage data cần biết template/plugin version, policy version, event schema version và thời điểm thu thập. Nếu template thay đổi, không nên gộp dữ liệu trước/sau như cùng một trải nghiệm.

## 5. Thu thập phản hồi định tính từ nhóm phát triển

Phản hồi định tính giúp hiểu mục tiêu, quy trình thực tế, điểm khó, niềm tin và workaround. Cần chọn phương pháp theo câu hỏi nghiên cứu.

### 5.1. Phỏng vấn bán cấu trúc

Phỏng vấn 30–60 phút với developer, tech lead, service owner hoặc platform champion. Dùng một bộ câu hỏi lõi nhưng cho phép đào sâu theo trải nghiệm thực tế.

Ví dụ câu hỏi:

- Lần gần nhất bạn tạo service hoặc môi trường mới diễn ra như thế nào?
- Bạn bắt đầu từ đâu và đã phải chuyển qua những công cụ nào?
- Bước nào dễ hiểu nhất? Bước nào khiến bạn phải dừng lại hoặc nhờ người khác?
- Có lúc nào IDP báo hoàn tất nhưng kết quả chưa dùng được không?
- Bạn đã làm workaround nào ngoài golden path? Vì sao?
- Bạn cần bằng chứng gì để tin rằng resource đã được cấp đúng?
- Nếu có thể thay một điều trong workflow, bạn sẽ thay điều gì trước?

### 5.2. Contextual inquiry và quan sát công việc

Quan sát developer thực hiện một task thật trong môi trường được đồng ý. Ghi nhận thời điểm họ tìm tài liệu, đổi tab, hỏi đồng nghiệp, copy command, sửa output hoặc bỏ qua một bước. Hành vi quan sát được có thể khác với điều người tham gia nhớ lại trong phỏng vấn.

Không yêu cầu người tham gia chia sẻ secret, source code nhạy cảm hoặc dữ liệu khách hàng. Có thể dùng môi trường demo và dữ liệu synthetic.

### 5.3. Diary study

Với workflow ít xảy ra hoặc kéo dài nhiều ngày, yêu cầu một nhóm nhỏ ghi lại sự kiện ngay sau khi hoàn thành: mục tiêu, thời gian chờ, công cụ đã dùng, khó khăn và kết quả. Diary giảm phụ thuộc vào trí nhớ nhưng cần hướng dẫn ngắn, dễ thực hiện.

### 5.4. Support ticket và retrospective

Ticket, incident review, platform office hours và retrospective chứa nhiều tín hiệu về friction. Phân tích chúng theo chủ đề và mức độ ảnh hưởng. Tuy nhiên, nhóm ít tạo ticket có thể vẫn gặp vấn đề nhưng giải quyết bằng chat riêng hoặc workaround; cần đối chiếu với nguồn khác.

### 5.5. Open feedback trong sản phẩm

Một câu hỏi ngắn sau khi hoàn tất journey như “Điều gì làm bước này khó hơn mong đợi?” có thể thu được phản hồi đúng thời điểm. Tránh hiện survey quá thường xuyên hoặc chặn luồng công việc.

## 6. Thiết kế khảo sát định lượng kết hợp câu hỏi mở

Survey giúp đo perception trên mẫu lớn hơn phỏng vấn. Nó có thể kết hợp câu hỏi thang đo và câu hỏi mở để biết mức độ cũng như lý do.

### 6.1. Các dạng câu hỏi hữu ích

- **Task success:** “Bạn có hoàn thành mục tiêu mà không cần hỗ trợ ngoài IDP không?”
- **Ease of use:** “Việc tạo service theo workflow này dễ hay khó?”
- **Confidence:** “Bạn tin tưởng đến mức nào rằng resource đã được cấu hình đúng?”
- **Satisfaction:** “Bạn hài lòng thế nào với trải nghiệm vừa rồi?”
- **Open text:** “Điều gì cần thay đổi để lần sau dễ hơn?”

Có thể dùng thang 1–5 hoặc 1–7 nhưng cần giữ wording và scale nhất quán khi so sánh theo thời gian.

### 6.2. Chọn câu hỏi phù hợp

Không nên dùng NPS như chỉ số duy nhất để đánh giá IDP. Câu hỏi “sẵn sàng giới thiệu nền tảng” có thể hữu ích cho sentiment tổng thể, nhưng không cho biết bước provisioning nào đang gây lỗi. Nên kết hợp task-level ease, confidence, completion và câu hỏi mở.

### 6.3. Giảm leading questions

Tránh câu như “Golden path đã giúp bạn tiết kiệm rất nhiều thời gian chưa?”. Câu này giả định lợi ích đã xảy ra. Dùng wording trung lập: “So với cách bạn thường làm trước đây, thời gian hoàn thành task thay đổi thế nào?” và cho phép chọn `không rõ/không áp dụng`.

### 6.4. Thời điểm gửi survey

- Sau journey: đo ease, success và confidence của lần sử dụng cụ thể.
- Theo chu kỳ: đo adoption, trust và satisfaction tổng thể.
- Sau thay đổi lớn: tìm phản ứng với template, portal hoặc policy mới.
- Sau support incident: tìm hiểu chất lượng khôi phục và tài liệu hỗ trợ.

Không gửi mọi survey cho cùng người sau mọi event. Áp dụng sampling và frequency cap.

### 6.5. Ghi nhận non-response

Người trả lời có thể là nhóm rất hài lòng hoặc rất không hài lòng. Theo dõi response rate theo team, role và journey; so sánh đặc điểm người trả lời với population mục tiêu trong phạm vi dữ liệu được phép. Không coi kết quả survey là đại diện cho mọi developer nếu mẫu bị lệch.

## 7. Chọn mẫu và phân đoạn nhóm phát triển

Một nhóm platform có thể phục vụ nhiều loại team. Nhóm mới onboard, team vận hành hệ thống lâu năm, team có yêu cầu compliance cao và team thử nghiệm sẽ có trải nghiệm khác nhau.

### 7.1. Các chiều phân đoạn

- Team maturity và mức độ quen với cloud/platform.
- Loại service và criticality.
- Ngôn ngữ/runtime/framework.
- Environment: development, staging, production.
- New service so với migration service hiện hữu.
- Team size và mức độ tự chủ vận hành.
- Adoption level: chưa dùng, thử nghiệm, dùng thường xuyên, đã rời bỏ.
- Khu vực/đơn vị kinh doanh nếu điều đó có ý nghĩa và được phép sử dụng.

### 7.2. Lấy mẫu có chủ đích

Phỏng vấn không nhất thiết phải chọn ngẫu nhiên. Có thể chọn purposeful sample để bao phủ nhóm mới dùng, nhóm dùng nhiều, nhóm bỏ dở và nhóm có workaround. Mục tiêu là khám phá các kiểu trải nghiệm khác nhau.

### 7.3. Không chỉ phỏng vấn champion

Platform champion thường hiểu sản phẩm và có động lực hợp tác, nhưng có thể không đại diện cho developer thông thường. Cần nghe cả người mới, người ít dùng, người đã rời golden path và người phải trực tiếp xử lý incident.

### 7.4. Kết hợp sample định lượng và định tính

Usage data có thể xác định cohort có abandonment cao; từ đó mời một số người trong cohort tham gia phỏng vấn. Ngược lại, phỏng vấn phát hiện một vấn đề mới có thể dẫn đến event instrumentation hoặc survey item để đo độ phổ biến.

### 7.5. Saturation và giới hạn khái quát

Tiếp tục phỏng vấn đến khi các cuộc trao đổi bổ sung ít tạo ra chủ đề mới cho câu hỏi cụ thể. Không có một con số mẫu cố định cho mọi nghiên cứu. Báo cáo cần nêu loại team, role, số người tham gia và giới hạn khả năng khái quát.

## 8. Thiết kế mixed-method research

Mixed-method là cách phối hợp dữ liệu định lượng và định tính trong cùng một câu hỏi nghiên cứu. Có nhiều cách tổ chức tùy mục tiêu.

### 8.1. Explanatory sequential

Đầu tiên phân tích usage data để tìm pattern, sau đó phỏng vấn cohort liên quan để giải thích. Ví dụ, funnel cho thấy nhiều request dừng ở bước workload identity; nhóm nghiên cứu phỏng vấn các team bỏ dở để hiểu permission model hoặc tài liệu đang gây khó.

### 8.2. Exploratory sequential

Đầu tiên phỏng vấn/quan sát để khám phá vấn đề, sau đó chuyển insight thành survey hoặc event metrics để kiểm tra mức độ phổ biến. Ví dụ, nhiều developer nói không biết resource đã ready hay chưa; nhóm tạo metric về readiness uncertainty và câu hỏi confidence.

### 8.3. Convergent design

Thu thập usage data và feedback trong cùng giai đoạn, phân tích riêng rồi đối chiếu. Cách này hữu ích khi cần đánh giá một release hoặc capability trong khoảng thời gian xác định.

### 8.4. Quy trình nghiên cứu mẫu

```mermaid
flowchart TD
    A[Define impact question] --> B[Collect usage and operational data]
    A --> C[Collect interviews, survey and observations]
    B --> D[Analyze adoption, funnel, latency and failure]
    C --> E[Code themes, friction and workarounds]
    D --> F[Joint interpretation]
    E --> F
    F --> G[Identify evidence gaps and alternative explanations]
    G --> H[Prioritize product changes]
    H --> I[Ship and measure again]
```

### 8.5. Chọn thiết kế theo quyết định cần đưa ra

Nếu cần hiểu vì sao funnel giảm, explanatory sequential phù hợp. Nếu chưa biết developer đang gặp vấn đề gì, bắt đầu bằng exploratory research. Nếu cần đánh giá release trong một quý, convergent design có thể giúp đối chiếu nhiều nguồn cùng lúc.

## 9. Instrumentation và taxonomy cho usage data

Telemetry cần phản ánh các hành động có ý nghĩa đối với journey, không chỉ mọi click trên giao diện.

### 9.1. Event taxonomy gợi ý

| Event | Ý nghĩa |
|---|---|
| `catalog.capability.viewed` | Người dùng xem capability/profile |
| `journey.started` | Bắt đầu một workflow |
| `request.submitted` | Gửi request |
| `request.accepted` | IDP tiếp nhận request hợp lệ |
| `approval.requested/decided` | Approval được gửi và có quyết định |
| `provisioning.phase.completed` | Một phase cấp phát hoàn tất |
| `journey.ready` | Readiness contract đạt |
| `journey.failed/cancelled` | Journey kết thúc không thành công |
| `manual_intervention.created` | Cần hỗ trợ hoặc thao tác thủ công |
| `first_successful_use` | Một thao tác đại diện đầu tiên thành công |
| `feedback.submitted` | Người dùng gửi feedback |

### 9.2. Event envelope minh họa

```json
{
  "schemaVersion": "1.0",
  "eventId": "evt-2048-ready",
  "eventType": "journey.ready",
  "occurredAt": "2026-12-01T09:20:00Z",
  "operationId": "op-2048",
  "serviceId": "catalog-api",
  "teamId": "team-platform-consumer",
  "journeyType": "create-service",
  "templateId": "service-go-standard",
  "templateVersion": "3.4.1",
  "environment": "staging",
  "result": "success"
}
```

Ví dụ chỉ lưu metadata cần cho phân tích. Không ghi source code, secret, token hoặc nội dung request nhạy cảm vào event.

### 9.3. Định nghĩa metric có mẫu số rõ

Ví dụ adoption rate có thể là:

\[
\text{Adoption rate} = \frac{\text{Teams có ít nhất một journey thành công trong kỳ}}{\text{Teams thuộc population mục tiêu}} \times 100\%
\]

Journey completion rate:

\[
\text{Completion rate} = \frac{\text{Journeys đạt readiness contract}}{\text{Journeys hợp lệ đã bắt đầu}} \times 100\%
\]

Phải nêu rõ cách xử lý request trùng, test run, canceled, pending và service migration. Mẫu số thay đổi có thể làm metric thay đổi dù behavior không đổi.

### 9.4. Instrumentation phải có version và owner

Event schema, semantics, source system và owner cần được quản lý. Khi đổi định nghĩa `journey.ready`, cần version hóa và chú thích dashboard để không so sánh dữ liệu khác semantics như cùng một metric.

## 10. Phân tích định tính: từ ghi chú đến chủ đề

Phỏng vấn và câu trả lời mở thường chứa nhiều chi tiết. Cần phương pháp phân tích nhất quán để tránh chỉ chọn những câu trích dẫn phù hợp với giả thuyết ban đầu.

### 10.1. Chuẩn bị dữ liệu

- Ghi rõ ngày, nhóm/role, journey và bối cảnh.
- Xin consent trước khi ghi âm hoặc lưu transcript.
- Loại bỏ thông tin cá nhân không cần thiết.
- Giữ liên kết giữa trích dẫn và mã participant trong kho có quyền hạn.
- Tách quan sát trực tiếp khỏi diễn giải của người nghiên cứu.

### 10.2. Coding và thematic analysis

Đọc ghi chú/transcript, gán mã cho đoạn liên quan, sau đó nhóm mã thành chủ đề. Codebook ban đầu có thể gồm:

- Discoverability: không tìm thấy capability hoặc tài liệu.
- Comprehension: không hiểu thuật ngữ, input hoặc trạng thái.
- Trust: không tin output, permission hoặc readiness.
- Workflow friction: phải đổi công cụ, nhập lại hoặc chờ lâu.
- Missing capability: thiếu runtime, provider hoặc customization.
- Support dependency: phải nhờ platform team hoặc người khác.
- Migration burden: service cũ khó chuyển sang golden path.
- Operational fit: output không phù hợp cách team deploy/monitor/secure.

Cho phép mã mới xuất hiện từ dữ liệu; không ép mọi phản hồi vào codebook ban đầu.

### 10.3. Ghi nhận tần suất và mức độ ảnh hưởng riêng

Một chủ đề được nhắc nhiều không nhất thiết nghiêm trọng nhất. Ghi cả số người/nhóm đề cập, mức ảnh hưởng đến công việc, tần suất xảy ra và hậu quả nếu không xử lý. Không biến số lần trích dẫn thành tỷ lệ population nếu mẫu phỏng vấn không đại diện.

### 10.4. Tìm negative cases

Nếu đa số người nói template dễ dùng nhưng một nhóm có trải nghiệm rất khác, hãy tìm hiểu điều kiện tạo ra khác biệt. Negative case có thể chỉ ra nhóm service, runtime hoặc policy chưa được thiết kế phù hợp.

### 10.5. Dùng quote có ngữ cảnh

Trích dẫn nên ngắn, ẩn danh và gắn với role/journey cần thiết. Không chỉnh sửa quote để thay đổi ý nghĩa. Có thể paraphrase khi cần bảo vệ danh tính, nhưng phải ghi rõ đó là diễn giải.

## 11. Triangulation: đối chiếu bằng chứng giữa các nguồn

Triangulation là cách kiểm tra một nhận định bằng nhiều nguồn hoặc phương pháp. Mục tiêu không phải buộc mọi nguồn phải đồng ý, mà hiểu vì sao chúng hội tụ hoặc khác nhau.

### 11.1. Các dạng quan hệ giữa bằng chứng

| Quan hệ | Diễn giải | Hành động |
|---|---|---|
| Convergent | Usage data và feedback cùng chỉ ra vấn đề | Tăng confidence, ưu tiên xử lý |
| Complementary | Một nguồn cho biết quy mô, nguồn kia giải thích nguyên nhân | Kết hợp để tạo insight đầy đủ |
| Divergent | Các nguồn có vẻ mâu thuẫn | Kiểm tra cohort, định nghĩa, sampling và alternative explanations |
| Missing | Một nguồn không có dữ liệu hoặc coverage yếu | Bổ sung instrumentation/research trước khi kết luận mạnh |

### 11.2. Ví dụ: adoption cao nhưng sentiment thấp

Telemetry cho thấy hầu hết service mới dùng template mặc định. Survey cho thấy developer đánh giá ease thấp. Phỏng vấn phát hiện template là đường duy nhất được support, nhưng người dùng phải sửa nhiều file sau khi scaffold.

Kết luận phù hợp không phải “template adoption chứng minh thành công”. Adoption cao phản ánh lựa chọn phổ biến; feedback cho thấy output chưa phù hợp. Hành động có thể là cải thiện template options, giảm post-generation edits và kiểm tra task success sau scaffold.

### 11.3. Ví dụ: ticket giảm nhưng friction tăng

Ticket volume giảm, nhưng phỏng vấn cho biết developer ngại mở ticket và tự viết script riêng. Cần kiểm tra tỷ lệ manual workaround, repo fork, direct provider usage và thời gian tự xử lý. Ticket count thấp không đủ chứng minh support burden giảm.

### 11.4. Joint display

Một bảng joint display đặt metric và chủ đề cạnh nhau:

| Journey/segment | Usage evidence | Qualitative theme | Insight/giả thuyết |
|---|---|---|---|
| New service, team mới | Abandonment cao ở identity setup | Thuật ngữ permission khó hiểu | Cần giải thích principal/scope và preview quyền trước submit |
| Database provisioning | p90 thấp nhưng nhiều retry | Developer không biết request đang chờ provider | Cần status rõ, operation timeline và next action |
| Legacy service migration | Adoption thấp | Chi phí migration lớn, template thiên về greenfield | Cần migration path và import existing metadata |
| Golden path default | Adoption cao, post-create edits nhiều | Thiếu runtime option | Cần đo edit burden và bổ sung profile được kiểm soát |

### 11.5. Giữ lại sự bất đồng

Không xóa dữ liệu mâu thuẫn để tạo một câu chuyện đơn giản. Có thể một metric cải thiện cho team mới nhưng giảm cho team legacy. Báo cáo cần nêu rõ cohort nào được lợi, cohort nào chưa và dữ liệu nào còn thiếu.

## 12. Phân tích funnel và hành vi sử dụng

Funnel giúp nhìn nơi người dùng rời workflow. Kết hợp interview giúp hiểu tại sao họ rời.

### 12.1. Funnel mẫu

1. Xem capability.
2. Bắt đầu journey.
3. Gửi request.
4. Request được chấp nhận.
5. Provisioning hoàn tất.
6. Deployment hoàn tất.
7. Readiness đạt.
8. First successful use.

### 12.2. Tỷ lệ chuyển bước

Với mỗi bước, tính số journey chuyển sang bước tiếp theo trên số journey đủ điều kiện ở bước hiện tại. Phân biệt abandonment, rejection, cancellation và failure. Một request bị policy từ chối không giống một developer bỏ dở vì UI khó hiểu.

### 12.3. Cohort và time window

So sánh cohort theo tuần onboard, template version hoặc team maturity. Một nhóm vừa được đào tạo có thể adoption tăng tạm thời; cần theo dõi repeated use sau thời gian đầu.

### 12.4. Kết hợp với qualitative follow-up

Chọn một số participant ở từng điểm rơi: người bắt đầu nhưng không submit, người bị reject, người provisioning thất bại và người đạt ready nhưng không quay lại. Câu hỏi nên bám vào event/step cụ thể để giảm recall bias.

## 13. Đánh giá thay đổi và tránh suy luận nhân quả sai

Nếu usage tăng sau một release, không thể kết luận release là nguyên nhân duy nhất. Cùng thời điểm có thể có onboarding campaign, migration mandate, thay đổi staffing hoặc provider capacity.

### 13.1. Before/after

Đo baseline trước thay đổi và so với giai đoạn sau. Giữ cohort, metric definition và time window tương đồng. Ghi các thay đổi đồng thời và seasonality.

### 13.2. Comparison cohort

Nếu phù hợp, so sánh nhóm dùng template mới với nhóm tương đồng tiếp tục dùng template cũ trong một khoảng thời gian. Chọn cohort theo đặc điểm liên quan và tránh so team hoàn toàn khác nhau.

### 13.3. Experiment hoặc phased rollout

Có thể rollout theo team/cohort và quan sát adoption, task success, time-to-usable cùng qualitative feedback. Không ép thử nghiệm nếu capability bắt buộc vì security/compliance hoặc nếu việc giữ nhóm đối chứng gây rủi ro.

### 13.4. Dùng định tính để hiểu cơ chế tác động

Phỏng vấn có thể cho biết thay đổi giảm bước nào, tạo workaround mới nào hoặc vì sao một nhóm không nhận được lợi ích. Nó giúp giải thích cơ chế, nhưng không tự chứng minh quy mô tác động trong toàn population.

### 13.5. Nêu mức độ confidence

Phân biệt:

- Quan sát trực tiếp từ telemetry.
- Kết quả survey từ mẫu trả lời.
- Chủ đề xuất hiện trong phỏng vấn.
- Diễn giải/giả thuyết của nhóm nghiên cứu.
- Quan hệ nhân quả đã được kiểm tra bằng thiết kế phù hợp.

Không dùng ngôn ngữ chắc chắn hơn mức bằng chứng cho phép.

## 14. Dashboard và báo cáo tác động

Dashboard cần giúp người xem đi từ chỉ số đến câu hỏi tiếp theo. Không nên dồn mọi metric vào một bảng tổng hợp không có ngữ cảnh.

### 14.1. Các lớp dashboard

| Lớp | Nội dung |
|---|---|
| Adoption | Active teams, activated capabilities, repeat use, cohort retention |
| Journey health | Completion, failure, retry, time-to-usable, abandonment funnel |
| Developer experience | Ease, confidence, satisfaction, qualitative themes |
| Operational impact | Manual intervention, support load, resource quality, post-ready issues |
| Platform investment | Template/plugin coverage, cost, capacity, roadmap outcomes |
| Evidence quality | Telemetry coverage, survey response rate, interview sample and recency |

### 14.2. Không chỉ hiển thị điểm trung bình

Với survey, hiển thị phân phối câu trả lời và sample size. Với time-to-usable, hiển thị percentile. Với interview, tóm tắt theme, số nhóm/role đề cập và quote có ngữ cảnh. Một điểm trung bình 4/5 có thể che một nhóm gặp trải nghiệm rất kém.

### 14.3. Gắn metric với owner và action

Mỗi chỉ số quan trọng cần owner, threshold hoặc câu hỏi review, nguồn dữ liệu và đường dẫn tới backlog/runbook. Nếu dashboard cho thấy identity setup là bottleneck, người xem cần biết team chịu trách nhiệm và nghiên cứu nào đã giải thích vấn đề.

### 14.4. Báo cáo định kỳ

Một báo cáo tháng/quý có thể gồm:

- Mục tiêu và giả thuyết đã kiểm tra.
- Thay đổi trong adoption, journey success và time-to-usable.
- Các chủ đề qualitative nổi bật.
- Bằng chứng hội tụ và mâu thuẫn.
- Nhóm được lợi và nhóm còn gặp friction.
- Hành động đã thực hiện và kết quả kiểm chứng.
- Giới hạn dữ liệu và câu hỏi cần nghiên cứu tiếp.

## 15. Bảo vệ quyền riêng tư và tạo niềm tin cho người tham gia

Đo lường trải nghiệm developer có thể tạo cảm giác bị giám sát nếu mục đích và cách dùng dữ liệu không rõ. Nền tảng cần minh bạch về dữ liệu thu thập và giới hạn sử dụng.

### 15.1. Data minimization

Chỉ thu thập dữ liệu cần để trả lời câu hỏi nghiên cứu. Thường không cần ghi nội dung source code, secret, payload khách hàng hoặc toàn bộ command của developer để đo adoption.

### 15.2. Tách đo lường sản phẩm khỏi giám sát cá nhân

Ưu tiên phân tích theo journey, team, template và capability. Không dùng usage telemetry để xếp hạng năng suất cá nhân hoặc tạo quyết định nhân sự ngoài mục đích đã công bố.

### 15.3. Consent và tham gia nghiên cứu

Phỏng vấn, quan sát và ghi âm cần thông báo mục đích, cách lưu, người được truy cập và thời gian giữ dữ liệu. Người tham gia cần biết họ có thể bỏ qua câu hỏi hoặc dừng tham gia.

### 15.4. Access, retention và anonymization

Giới hạn người truy cập raw events, transcripts và survey responses. Xóa hoặc ẩn danh dữ liệu nhận dạng khi không còn cần. Khi trích dẫn, loại bỏ tên service/team nếu có thể nhận diện người nói và không cần cho kết luận.

### 15.5. Báo cáo aggregate có ngưỡng

Không hiển thị kết quả cohort quá nhỏ nếu có thể suy ra người tham gia. Có thể gộp nhóm hoặc ẩn ô dữ liệu theo policy. Team cần hiểu rằng feedback được dùng để cải thiện platform, không phải đánh giá cá nhân.

## 16. Từ insight đến ưu tiên và hành động

Nghiên cứu không kết thúc ở dashboard. Insight cần được chuyển thành thay đổi có owner, mức ưu tiên và tiêu chí kiểm chứng.

### 16.1. Mô tả insight theo cấu trúc

- **Evidence:** dữ liệu nào cho thấy vấn đề?
- **Affected cohort:** ai gặp vấn đề và trong bối cảnh nào?
- **User impact:** công việc bị chậm, lỗi hoặc tăng effort ra sao?
- **Root cause hypothesis:** nguyên nhân có khả năng là gì?
- **Confidence/gap:** bằng chứng mạnh đến đâu và còn thiếu gì?
- **Action:** thay đổi nào có thể kiểm tra?
- **Success criteria:** metric và feedback nào cho biết thay đổi có hiệu quả?

### 16.2. Ưu tiên theo impact và effort

Có thể cân nhắc số team bị ảnh hưởng, mức nghiêm trọng, tần suất, rủi ro, chi phí workaround và effort sửa. Một vấn đề ít gặp nhưng chặn hoàn toàn production onboarding có thể ưu tiên hơn một vấn đề UI nhỏ xuất hiện thường xuyên.

### 16.3. Chọn action phù hợp với nguyên nhân

- Discoverability kém: cải thiện catalog/search/docs.
- Permission khó hiểu: thêm preview quyền và reason code.
- Provisioning status mơ hồ: timeline, phase và next action.
- Template thiếu option: mở rộng profile có guardrail.
- Legacy migration khó: tạo import/migration path.
- Nhiều manual intervention: sửa workflow hoặc provider adapter.
- Thiếu niềm tin vào readiness: thêm evidence, smoke test và contract rõ.

### 16.4. Đóng vòng phản hồi

Thông báo cho nhóm đã góp ý về thay đổi và kết quả. Nếu không xử lý, giải thích lý do hoặc dependency đang chờ. Việc đóng vòng giúp tăng niềm tin và khuyến khích phản hồi chất lượng trong các chu kỳ tiếp theo.

## 17. Ví dụ end-to-end: đánh giá golden path tạo service

Giả sử IDP phát hành golden path mới để tạo một service Go gồm repository, pipeline, runtime namespace, database, secret reference và deployment mẫu.

### 17.1. Câu hỏi và giả thuyết

**Câu hỏi:** Golden path mới có giúp team tạo service mới nhanh và ít cần hỗ trợ hơn không?

**Giả thuyết:** Team dùng golden path mới sẽ có journey completion cao hơn, time-to-usable thấp hơn và ít manual intervention hơn; developer cũng hiểu rõ hơn trạng thái provisioning và quyền workload identity.

### 17.2. Bằng chứng định lượng

Theo dõi trong một cohort team:

- Số team bắt đầu và hoàn tất journey.
- Tỷ lệ request đạt readiness contract.
- p50/p90 time-to-usable.
- Abandonment tại từng bước.
- Retry, ticket và manual intervention trên mỗi journey.
- Tỷ lệ resource phải sửa sau scaffold.
- Tỷ lệ service quay lại dùng pipeline/template chuẩn.

### 17.3. Bằng chứng định tính

Phỏng vấn team mới dùng, team dùng thường xuyên và team bỏ dở. Quan sát một số developer tạo service. Hỏi họ về template fit, permission clarity, status visibility, tài liệu và mức độ tin tưởng vào output.

### 17.4. Joint findings minh họa

| Quantitative finding | Qualitative finding | Diễn giải |
|---|---|---|
| Time-to-usable giảm 25% | Developer nói repository/runtime được tạo nhanh hơn | Có bằng chứng cải thiện provisioning path |
| Manual intervention giảm nhẹ | Team vẫn phải sửa thủ công file pipeline | Cần xem template output và version compatibility |
| Abandonment cao ở identity step | Developer không hiểu workload identity và scope | Cần cải thiện permission explanation và docs |
| Adoption cao ở team mới, thấp ở legacy | Team legacy lo ngại migration và ownership | Cần migration path, không chỉ thêm onboarding |

Các con số là ví dụ giả định để minh họa cách kết hợp bằng chứng, không phải kết quả thực tế của một hệ thống.

### 17.5. Hành động và đánh giá lại

Platform team có thể cải thiện template pipeline, thêm preview permission và tạo migration guide. Sau rollout tiếp theo, đo lại cùng metric/cohort và phỏng vấn một số người dùng để kiểm tra friction đã giảm hay chuyển sang bước khác.

### 17.6. Kết luận có giới hạn

Nếu adoption tăng và interview phản ánh trải nghiệm tốt hơn, có thể nói bằng chứng cho thấy golden path đang tạo giá trị cho cohort được khảo sát. Chỉ kết luận tác động nhân quả mạnh khi thiết kế so sánh và kiểm soát các yếu tố gây nhiễu phù hợp.

## 18. Những sai lầm thường gặp

- **Chỉ đo page views và clicks:** traffic không chứng minh task thành công. Đo journey outcome và usability.
- **Chỉ dùng survey satisfaction:** điểm hài lòng không giải thích bước nào có vấn đề. Kết hợp event/funnel và câu hỏi mở.
- **Chỉ phỏng vấn champion:** bỏ sót người mới, người ít dùng và nhóm đã rời golden path. Lấy mẫu đa dạng.
- **Coi ticket volume thấp là friction thấp:** developer có thể workaround ngoài hệ thống. Đối chiếu với phỏng vấn và telemetry.
- **Coi adoption cao là impact:** người dùng có thể bị bắt buộc dùng nhưng vẫn tốn công sửa output. Đo outcome và post-use effort.
- **Đặt câu hỏi dẫn dắt:** tạo câu trả lời thiên lệch. Dùng wording trung lập và hỏi về trải nghiệm gần nhất.
- **Khái quát interview nhỏ thành toàn population:** qualitative sample nhằm hiểu sâu. Nêu rõ giới hạn và kiểm tra mức phổ biến bằng dữ liệu khác.
- **Chọn quote phù hợp với giả thuyết:** bỏ qua negative cases. Giữ lại bằng chứng trái chiều.
- **Gộp cohort khác nhau:** so sánh không công bằng giữa team mới và legacy. Phân đoạn theo bối cảnh.
- **Không version hóa event/metric:** thay đổi semantics làm trend sai. Ghi schema và definition version.
- **Dùng metric để xếp hạng cá nhân:** làm mất niềm tin và tạo hành vi gaming. Đo sản phẩm và hệ thống.
- **Đưa ra quan hệ nhân quả từ before/after đơn giản:** bỏ qua seasonality và thay đổi đồng thời. Nêu alternative explanations.
- **Thu thập quá nhiều dữ liệu:** tăng rủi ro riêng tư. Áp dụng data minimization và retention.
- **Không đóng vòng phản hồi:** developer không biết góp ý có tác dụng. Chia sẻ action và kết quả.

## 19. Checklist kết hợp dữ liệu sử dụng với phản hồi định tính

Trước khi công bố một đánh giá tác động của IDP, hãy xác nhận:

- [ ] Câu hỏi nghiên cứu gắn với quyết định hoặc thay đổi sản phẩm cụ thể.
- [ ] Phân biệt activity, output, outcome và impact.
- [ ] Metric có định nghĩa, mẫu số, cohort, time window và nguồn dữ liệu.
- [ ] Có usage data về discovery, adoption, task success, retention, time-to-usable và manual effort.
- [ ] Nguồn dữ liệu có owner, freshness, version và giới hạn coverage.
- [ ] Có phương pháp qualitative phù hợp: interview, observation, diary, ticket hoặc open feedback.
- [ ] Mẫu nghiên cứu bao phủ team mới, team thường xuyên, nhóm ít dùng và nhóm bỏ dở.
- [ ] Survey dùng wording trung lập, scale nhất quán và ghi nhận non-response.
- [ ] Event taxonomy phản ánh hành động có ý nghĩa, có operation/service/template IDs phù hợp.
- [ ] Event được deduplicate và liên kết đúng với service/team/version.
- [ ] Phân tích định tính có codebook, negative cases và quote có ngữ cảnh.
- [ ] Có joint display để đối chiếu metric và theme.
- [ ] Bằng chứng hội tụ, bổ sung, mâu thuẫn và thiếu hụt được nêu rõ.
- [ ] Cohort được so sánh trong điều kiện tương đồng.
- [ ] Kết luận nhân quả không vượt quá thiết kế nghiên cứu.
- [ ] Dashboard hiển thị sample size, phân phối, trend và data quality.
- [ ] Raw telemetry, survey và transcript có access/retention policy.
- [ ] Không dùng dữ liệu sản phẩm để xếp hạng năng suất cá nhân ngoài mục đích đã công bố.
- [ ] Insight có affected cohort, user impact, confidence, owner và action.
- [ ] Có success criteria để đo lại sau khi thay đổi.
- [ ] Nhóm phát triển được thông báo về kết quả và hành động từ feedback của họ.

Kết hợp dữ liệu sử dụng với phản hồi định tính giúp đánh giá IDP dựa trên cả hành vi quan sát được và trải nghiệm thực tế của nhóm phát triển. Usage data cho biết adoption, funnel, latency và failure xảy ra ở đâu; phỏng vấn, quan sát, survey và support feedback giải thích bối cảnh, động cơ và workaround. Khi các nguồn được đối chiếu theo cohort, định nghĩa và giới hạn rõ ràng, platform team có thể phân biệt activity với outcome, tránh kết luận vội về impact và chuyển insight thành thay đổi có thể kiểm chứng. Việc đóng vòng phản hồi sau mỗi lần cải tiến giúp IDP phát triển như một sản phẩm nội bộ dựa trên nhu cầu thật của developer.
