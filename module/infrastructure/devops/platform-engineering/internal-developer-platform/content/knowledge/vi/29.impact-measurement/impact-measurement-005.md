# Kết hợp dữ liệu sử dụng với phản hồi định tính của nhóm phát triển

Một dashboard cho thấy tỷ lệ service tạo qua Internal Developer Platform (IDP) tăng từ 45% lên 68%. Tỷ lệ deployment thành công cũng tăng, thời gian provisioning p90 giảm. Nhìn vào số liệu, platform có vẻ đang cải thiện. Nhưng trong buổi trao đổi với ba team, developer lại nói họ thường tạo service bằng template rồi phải sửa hàng loạt file, không hiểu thông báo policy, và vẫn nhờ platform engineer xử lý secret binding. Một team khác đánh giá portal dễ dùng hơn vì họ đã có champion hướng dẫn; các team mới onboard chưa biết bắt đầu từ đâu.

Cả hai nguồn thông tin đều có giá trị. Telemetry cho biết hành vi xảy ra ở quy mô nào, bước nào mất thời gian và xu hướng thay đổi ra sao. Phản hồi định tính giúp hiểu ngữ cảnh, động cơ, kỳ vọng, workaround và lý do phía sau hành vi. Nếu chỉ xem dashboard, platform có thể tối ưu sai vấn đề. Nếu chỉ nghe một vài ý kiến, platform có thể xem trải nghiệm cá biệt là xu hướng chung.

Bài này hướng dẫn **kết hợp dữ liệu sử dụng với phản hồi định tính của nhóm phát triển** để đánh giá Internal Developer Platform như một sản phẩm nội bộ. Phương pháp này thường được gọi là mixed-methods research: kết hợp dữ liệu định lượng (quantitative) với dữ liệu định tính (qualitative) trong cùng một câu hỏi nghiên cứu và một vòng lặp ra quyết định.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, giúp platform team đọc số liệu cùng tiếng nói của developer để hiểu adoption, friction, task success và tác động của cải tiến.

Các số liệu, câu hỏi phỏng vấn, event, dashboard và tình huống trong bài là ví dụ tham khảo. Cần điều chỉnh theo quy mô tổ chức, mục tiêu nghiên cứu, hệ thống telemetry và chính sách privacy hiện hành.

> **Nguyên tắc:** Số liệu định lượng chỉ ra **điều gì, bao nhiêu và ở đâu**; nghiên cứu định tính giúp hiểu **vì sao và trong bối cảnh nào**. Hãy nối hai nguồn quanh cùng một câu hỏi, giữ rõ giới hạn của từng nguồn, tìm cả bằng chứng ủng hộ lẫn phản bác giả thuyết, rồi kiểm tra xem thay đổi có cải thiện công việc thực tế hay không.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dữ liệu định lượng và định tính trong nghiên cứu IDP.
2. Xác định câu hỏi nghiên cứu mà mỗi nguồn dữ liệu có thể trả lời.
3. Kết hợp telemetry, funnel, cohort, ticket themes, survey, interview và observation.
4. Thiết kế mixed-methods research theo trình tự exploratory, explanatory hoặc concurrent.
5. Chọn nhóm developer và team tham gia nghiên cứu có chủ đích.
6. Tránh suy luận prevalence từ vài cuộc phỏng vấn hoặc suy luận nguyên nhân từ dashboard.
7. Xây dựng interview guide và survey questions trung lập.
8. Quan sát journey thực tế và ghi nhận workaround mà không xâm phạm privacy.
9. Phân tích qualitative data bằng coding, themes và evidence trail.
10. Triangulate dữ liệu khi các nguồn đồng thuận, bổ sung hoặc mâu thuẫn.
11. Phân đoạn kết quả theo persona, maturity, capability và platform version.
12. Bảo vệ dữ liệu người tham gia và tránh biến research thành đánh giá cá nhân.
13. Chuyển insight thành opportunity, hypothesis, roadmap và experiment.
14. Đo lại outcome sau cải tiến bằng metric phù hợp.
15. Thiết lập research repository, metric definitions và governance có thể kiểm chứng.

## 2. Hai loại dữ liệu trả lời hai nhóm câu hỏi khác nhau

### 2.1. Dữ liệu định lượng

Dữ liệu định lượng mô tả những gì có thể đếm hoặc đo theo quy tắc nhất quán:
- Số developer/team đủ điều kiện và có qualifying use.
- Adoption theo capability.
- Journey completion và funnel conversion.
- Time-to-usable p50/p90.
- Retry, blocked, failed và manual intervention rate.
- Support contacts per 100 journeys.
- Template usage và service coverage.
- Survey rating hoặc mức độ đồng ý theo thang đo.

Dữ liệu này giúp biết quy mô, tần suất, phân phối, xu hướng và khác biệt giữa các nhóm. Nó thường cho biết **điều gì đang xảy ra**.

### 2.2. Dữ liệu định tính

Dữ liệu định tính mô tả trải nghiệm và ý nghĩa trong ngữ cảnh:
- Developer nghĩ gì khi thấy một policy error?
- Vì sao họ chọn template A thay vì B?
- Họ đang dùng workaround nào mà telemetry không ghi nhận?
- Khi nào họ cần platform team can thiệp?
- Họ hiểu “Ready” có nghĩa gì?
- Điều gì khiến họ tin tưởng hoặc không tin tưởng self-service?
- Một bước nào làm gián đoạn luồng công việc của họ?

Nguồn có thể là interview, observation, usability session, open-text feedback, support case themes, retrospective hoặc workshop. Nó giúp hiểu **vì sao và như thế nào**.

### 2.3. Không có nguồn nào tự thay thế nguồn kia

| Nguồn | Mạnh ở điểm nào | Giới hạn thường gặp |
| --- | --- | --- |
| Product telemetry | Hành vi và xu hướng ở quy mô lớn | Không biết động cơ hoặc ngữ cảnh |
| Funnel/cohort | Điểm rơi và khác biệt giữa nhóm | Không tự giải thích nguyên nhân |
| Survey | Ý kiến có cấu trúc từ nhiều người | Response bias, câu hỏi dẫn dắt |
| Interview | Chiều sâu và câu chuyện cụ thể | Mẫu nhỏ, không đại diện thống kê |
| Observation | Workaround và hành vi thực tế | Tốn thời gian, ảnh hưởng bởi observer |
| Support themes | Pain points phát sinh trong công việc | Chỉ thấy người đã tìm support |
| Workshop | Cùng tạo hiểu biết và ưu tiên | Người có tiếng nói lớn có thể chi phối |

## 3. Vì sao cần kết hợp dữ liệu sử dụng và phản hồi?

IDP có nhiều điểm tương tác giữa developer, portal, API, automation, policy và team vận hành. Một metric thường chỉ nhìn thấy một lát cắt.

### 3.1. Số liệu cho biết điểm bất thường

Ví dụ:
- 35% journey dừng ở bước template validation.
- Provisioning p90 tăng từ 18 lên 42 phút.
- 22% service creation journeys cần manual assistance.
- Developer satisfaction giảm ở cohort mới onboard.

Những tín hiệu này giúp chọn nơi cần điều tra.

### 3.2. Phản hồi giải thích cơ chế

Interview/observation có thể cho thấy:
- Field trong template dùng thuật ngữ nội bộ mà developer không hiểu.
- Error message nói “policy denied” nhưng không nêu field cần sửa.
- Owner metadata trong catalog cũ nên request được route sai.
- Người dùng tưởng resource Ready nghĩa là workload đã truy cập được.
- Team có một champion làm thay những bước mà platform nghĩ là self-service.

### 3.3. Kết hợp giúp kiểm tra giả thuyết

Nếu dashboard cho thấy support demand giảm, interview có thể xác nhận developer tự xử lý tốt hơn. Nhưng cũng có thể họ không biết kênh support. Nếu TTU giảm, observation có thể cho thấy automation thực sự loại bỏ bước chờ; hoặc end condition đã bị thay đổi. Research giúp phân biệt.

### 3.4. Research tốt có thể làm thay đổi câu hỏi ban đầu

Một team có thể yêu cầu “thêm template”. Sau quan sát, vấn đề thật có thể là họ không biết template nào phù hợp hoặc thiếu ví dụ cấu hình. Giải pháp có thể là catalog discovery, template comparison hoặc guided form thay vì thêm template mới.

## 4. Xây dựng câu hỏi nghiên cứu

Bắt đầu bằng một câu hỏi sản phẩm cụ thể, tránh thu thập dữ liệu chỉ vì có thể.

Ví dụ:

| Câu hỏi | Định lượng | Định tính |
| --- | --- | --- |
| Vì sao adoption template thấp ở team mới? | Template selection, create rate, activation cohort | Interview về discovery, docs và fit |
| Vì sao provisioning p90 tăng? | Stage duration, queue, retry, region | Interview/observation về status và handoff |
| Developer có tự phục vụ được không? | Assisted journey rate, manual steps | Quan sát task và hỏi về workaround |
| Policy error có dễ hiểu? | Denial rate, repeat attempts, support contacts | Usability session với error examples |
| Golden path có phù hợp service class? | Completion, exception, template reuse | Interview service owner và developer |
| Portal mới có cải thiện trải nghiệm? | Task success, TTU, support rate | Interview về mental model và trust |

### 4.1. Viết câu hỏi có phạm vi

Một câu hỏi tốt nêu:
- Population/persona.
- Capability/journey.
- Thời gian hoặc cohort.
- Outcome cần hiểu.
- Quyết định có thể thay đổi sau nghiên cứu.

Ví dụ: “Ở các team application mới onboard trong 60 ngày gần đây, bước nào khiến họ không hoàn tất service creation journey qua template chuẩn, và liệu vấn đề chủ yếu nằm ở discovery, validation hay CI bootstrap?”

### 4.2. Tránh câu hỏi quá rộng

“Developer có thích IDP không?” khó dẫn tới hành động. Tách thành:
- Developer có tìm được capability cần thiết?
- Họ có hiểu prerequisite?
- Họ có hoàn thành task?
- Họ có tin status?
- Họ có quay lại khi có nhu cầu?
- Họ có phải nhờ người khác làm hộ?

### 4.3. Gắn câu hỏi với quyết định

Trước khi nghiên cứu, viết rõ quyết định có thể đưa ra:
- Sửa template?
- Cải thiện error message?
- Thay đổi ownership?
- Tự động hóa bước?
- Viết lại onboarding?
- Đầu tư integration?
- Giữ nguyên vì đây là control cần thiết?

Nếu không có quyết định nào có thể thay đổi, xem lại chi phí nghiên cứu.

## 5. Thiết kế mixed-methods research

Có ba cách tổ chức phổ biến.

### 5.1. Explanatory sequential: số liệu trước, tìm nguyên nhân sau

~~~mermaid
flowchart TD
    Q["Research question"] --> DATA["Analyze quantitative data"]
    DATA --> FIND["Find segment / funnel anomaly"]
    FIND --> SAMPLE["Select participants and cases"]
    SAMPLE --> QUAL["Interview / observe"]
    QUAL --> SYNTH["Explain patterns and exceptions"]
    SYNTH --> ACTION["Product hypothesis and action"]
~~~

Dùng khi đã có telemetry và muốn hiểu một pattern. Ví dụ provisioning p90 tăng; chọn các request nhanh/chậm ở cùng service class để tìm khác biệt.

### 5.2. Exploratory sequential: lắng nghe trước, đo sau

~~~mermaid
flowchart TD
    Q["Research question"] --> QUAL["Interview / observe early users"]
    QUAL --> THEMES["Identify needs and vocabulary"]
    THEMES --> DEFINE["Define events / survey items"]
    DEFINE --> QUANT["Measure across eligible population"]
    QUANT --> ACTION["Prioritize and validate"]
~~~

Dùng khi domain mới, chưa có event taxonomy hoặc chưa hiểu ngôn ngữ developer. Interview giúp tìm category và hypothesis; telemetry sau đó đo mức phổ biến.

### 5.3. Concurrent: thu thập song song

Có thể chạy telemetry analysis, survey và interview trong cùng giai đoạn. Sau đó ghép kết quả quanh cùng journey/capability. Cách này nhanh khi cần quyết định, nhưng cần kế hoạch integration để không tạo ba báo cáo rời nhau.

### 5.4. Chọn design theo mục tiêu

| Tình huống | Design phù hợp |
| --- | --- |
| Metric bất thường cần giải thích | Explanatory sequential |
| Capability mới chưa rõ nhu cầu | Exploratory sequential |
| Đánh giá release đang rollout | Concurrent hoặc staged |
| Kiểm tra vấn đề có phổ biến không | Qualitative discovery rồi survey/telemetry |
| Xác nhận trải nghiệm task cụ thể | Observation + task metrics |
| Nghiên cứu chiến lược dài hạn | Kết hợp cohort, interview và longitudinal follow-up |

## 6. Lập kế hoạch nghiên cứu trước khi thu thập

Một research brief nên có:

1. Problem statement.
2. Câu hỏi nghiên cứu chính và phụ.
3. Quyết định sản phẩm cần hỗ trợ.
4. Persona/team/capability trong scope.
5. Định lượng cần truy vấn.
6. Định tính cần thu thập.
7. Sampling/recruitment approach.
8. Privacy, consent và retention.
9. Phương pháp phân tích.
10. Giới hạn và rủi ro bias.
11. Timeline, owner và reviewer.
12. Expected output: findings, evidence, recommendation và follow-up metric.

### 6.1. Phân biệt exploratory và evaluative research

- **Exploratory:** tìm hiểu nhu cầu, vấn đề, ngôn ngữ và cơ hội.
- **Evaluative:** kiểm tra một thiết kế, workflow hoặc giải pháp có hoạt động tốt không.

Một buổi interview không nên vừa khám phá toàn bộ nhu cầu, vừa đánh giá UI chi tiết, vừa hỏi hài lòng chung nếu thời lượng không đủ.

### 6.2. Định nghĩa “đủ bằng chứng”

Không đặt trước một con số phỏng vấn cứng cho mọi nghiên cứu. Số người tham gia phụ thuộc độ đa dạng persona, mức khác biệt giữa workflow, mức độ lặp lại của themes và rủi ro quyết định. Ghi lý do dừng sampling.

### 6.3. Chỉ thu thập dữ liệu phục vụ câu hỏi

Không lấy toàn bộ log, chat hoặc ticket content chỉ vì tiện. Chọn field tối thiểu và khoảng thời gian hợp lý.

## 7. Chọn mẫu developer và team

### 7.1. Purposeful sampling

Chọn người tham gia theo đặc điểm liên quan câu hỏi:
- Team mới onboard và team mature.
- Người tự hoàn tất journey và người cần assistance.
- Team có adoption cao và thấp.
- Developer, service owner, SRE, platform operator, approver.
- Các service class khác nhau.
- Người dùng template mới và template cũ.
- Region/environment khác nhau nếu chúng ảnh hưởng workflow.

### 7.2. Maximum variation

Nếu chỉ phỏng vấn champion của một team, kết quả có thể bỏ qua người mới hoặc team không dùng IDP. Cố gắng bao phủ các nhóm có trải nghiệm khác nhau, trong phạm vi câu hỏi.

### 7.3. Negative cases

Chủ động tìm trường hợp không khớp giả thuyết:
- Team adoption cao nhưng satisfaction thấp.
- Journey nhanh nhưng nhiều manual work.
- Team không dùng portal nhưng vẫn hoàn thành qua API.
- Người dùng mới không gặp lỗi dù metric cho thấy funnel drop.
- Team có support contacts cao nhưng task success vẫn tốt.

Negative cases giúp tránh kết luận một chiều.

### 7.4. Tránh tuyển người chỉ từ dashboard active users

Nếu chỉ mời người active, nghiên cứu sẽ bỏ qua người đã abandon hoặc chưa từng kích hoạt. Dùng eligibility/cohort data để tuyển cả non-adopters và users có journey chưa hoàn tất, với cách liên hệ tôn trọng privacy.

### 7.5. Team là bối cảnh, cá nhân là người trải nghiệm

Một team có thể có champion, new joiner và operator với trải nghiệm khác nhau. Ghi rõ vai trò của người tham gia nhưng không suy ra ý kiến cá nhân đại diện cả team.

## 8. Đọc telemetry trước khi phỏng vấn

Trước buổi nghiên cứu, tạo baseline ngắn gọn:
- Journey volume và eligible denominator.
- Funnel conversion theo stage.
- TTU p50/p90.
- Retry, blocked, failed, pending, unknown.
- Manual intervention và support contacts.
- Capability/template/platform version.
- Cohort maturity.
- Data freshness/completeness.

### 8.1. Chọn cases có đối chiếu

Ví dụ so sánh:
- Journey hoàn tất nhanh với journey chậm trong cùng service class.
- Team tự phục vụ với team cần operator.
- Request có và không có support contact.
- Template version trước/sau.
- Policy denial được giải quyết ngay và denial lặp lại.

Không chỉ chọn case cực đoan; lấy cả typical cases để hiểu trải nghiệm phổ biến.

### 8.2. Tạo timeline cho từng case

Một timeline có thể gồm:
- Request accepted.
- Validation.
- Approval.
- Queue.
- Provisioning.
- Access binding.
- Verification.
- Support contact.
- Manual intervention.
- Completion.

Timeline giúp người nghiên cứu hỏi về một bước cụ thể mà không phải nhớ toàn bộ quá trình.

### 8.3. Kiểm tra data quality trước khi kể câu chuyện

Nếu event missing, identity mapping sai hoặc denominator thay đổi, không dùng metric đó làm căn cứ mạnh. Ghi freshness và confidence ngay trong research brief.

## 9. Phỏng vấn developer: hỏi về hành vi và sự kiện cụ thể

Interview tốt tập trung vào trải nghiệm đã xảy ra thay vì chỉ hỏi ý kiến chung.

### 9.1. Mở đầu

Giải thích:
- Mục tiêu nghiên cứu là cải thiện IDP.
- Không có câu trả lời đúng/sai.
- Người tham gia có thể bỏ qua câu hỏi hoặc dừng.
- Nội dung được xử lý theo privacy/retention policy.
- Kết quả được tổng hợp theo nhóm, không dùng để đánh giá cá nhân.

### 9.2. Câu hỏi mở theo hành trình

**Discovery**
- “Lần gần nhất bạn cần tạo service mới, bạn bắt đầu tìm ở đâu?”
- “Bạn dựa vào thông tin nào để chọn template?”
- “Có lựa chọn nào bạn mong đợi nhưng không tìm thấy?”

**Request và provisioning**
- “Bạn có thể kể lại lần gần nhất gửi resource request?”
- “Bạn hiểu trạng thái request lúc đó như thế nào?”
- “Có bước nào bạn phải làm ngoài portal/API không?”

**Delivery**
- “Khi pipeline hoặc deployment thất bại, bạn tìm nguyên nhân ở đâu?”
- “Thông báo có giúp bạn biết bước tiếp theo không?”
- “Bạn đã nhờ ai hỗ trợ và vì sao?”

**Outcome**
- “Làm thế nào bạn biết service đã thực sự dùng được?”
- “Bạn có phải xác minh thủ công điều gì?”
- “Nếu làm lại, bước nào bạn muốn thay đổi đầu tiên?”

### 9.3. Probe trung lập

Dùng câu hỏi tiếp nối:
- “Bạn có thể kể ví dụ gần nhất?”
- “Điều gì xảy ra ngay trước đó?”
- “Bạn đã thử cách nào?”
- “Bạn dựa vào dấu hiệu nào để quyết định?”
- “Có trường hợp nào khác không?”

Tránh:
- “Bạn có thấy portal khó dùng không?”
- “Bạn có đồng ý template này rất tốt không?”
- “Platform team có làm chậm bạn không?”

### 9.4. Hỏi về workaround

Workaround thường quan trọng hơn đánh giá chung:
- Có spreadsheet riêng?
- Có script copy từ service cũ?
- Có nhờ một champion chạy lệnh?
- Có lưu secret/config ở nơi khác?
- Có bỏ qua catalog vì dữ liệu không đáng tin?
- Có deploy ngoài golden path vì workflow chuẩn quá chậm?

Không yêu cầu người tham gia tiết lộ secret hoặc dữ liệu khách hàng để chứng minh workaround.

## 10. Quan sát task thực tế

Interview cho biết người tham gia nhớ và kể lại trải nghiệm. Observation cho thấy họ thực sự làm việc như thế nào.

### 10.1. Task-based observation

Ví dụ task:
- Tìm template phù hợp cho một API service.
- Tạo service development.
- Request database.
- Xác định vì sao deployment bị blocked.
- Tìm owner và support route của component.

Yêu cầu người tham gia nói thành lời những gì họ đang tìm/đang nghĩ, nhưng không biến buổi quan sát thành bài kiểm tra cá nhân.

### 10.2. Ghi lại những gì quan sát được

- Điểm bắt đầu và đường đi.
- Các lần quay lại/backtrack.
- Field bị bỏ trống hoặc sửa nhiều lần.
- Tài liệu/tab/tool bên ngoài được mở.
- Hành động hỏi teammate.
- Error message và phản ứng.
- Thời gian chờ và cách người dùng hiểu status.
- Kết quả task và mức trợ giúp.

### 10.3. Phân biệt observation và interpretation

| Observation | Interpretation cần kiểm chứng |
| --- | --- |
| Developer mở 4 trang docs trước khi chọn template | Catalog discovery có thể chưa rõ |
| Developer copy file từ service cũ | Template có thể thiếu cấu hình |
| Developer hỏi owner qua chat | Catalog ownership có thể thiếu hoặc không đáng tin |
| Developer refresh status liên tục | Progress feedback có thể không đủ |
| Developer không submit request | Có thể chưa có nhu cầu, hoặc flow chưa rõ |

Không ghi interpretation như sự thật nếu chưa kiểm chứng.

### 10.4. Không quan sát nội dung nhạy cảm không cần thiết

Che secrets, customer data, source code không liên quan và thông tin cá nhân. Không ghi hình/ghi âm nếu chưa có consent và policy cho phép.

## 11. Survey và phản hồi có cấu trúc

Survey hữu ích khi cần biết một theme xuất hiện ở mức nào trong population lớn hơn hoặc theo dõi trend.

### 11.1. Câu hỏi rating

Ví dụ thang 1–5:
- “Tôi biết bước tiếp theo khi request bị blocked.”
- “Tôi tìm được template phù hợp với service của mình.”
- “Tôi tin tưởng trạng thái Ready được hiển thị trong portal.”
- “Tôi có thể hoàn tất task mà không cần nhờ người khác làm hộ.”

Nên có lựa chọn “Không áp dụng/Chưa từng sử dụng”.

### 11.2. Câu hỏi open-text

- “Bước nào gây khó khăn nhất trong lần dùng gần nhất?”
- “Bạn đã phải làm điều gì bên ngoài IDP?”
- “Điều gì sẽ giúp bạn tự hoàn thành task tiếp theo?”

Giữ số câu hỏi mở ở mức người tham gia có thể trả lời.

### 11.3. Tránh leading và double-barrelled questions

Không hỏi: “Portal nhanh và dễ dùng đến mức nào?” vì “nhanh” và “dễ dùng” là hai khái niệm. Không dùng câu hỏi gợi ý rằng platform tốt hoặc tệ.

### 11.4. Sampling và response bias

Người rất hài lòng hoặc rất không hài lòng có thể phản hồi nhiều hơn. Ghi:
- Ai được mời.
- Ai trả lời.
- Response rate.
- Kênh gửi survey.
- Thời điểm sau journey.
- Population bị bỏ sót.

Không coi response rate thấp là đại diện toàn bộ developer.

### 11.5. Trigger survey đúng thời điểm

Có thể hỏi ngay sau một journey hoàn tất hoặc bị blocked, nhưng cần giới hạn tần suất để tránh survey fatigue. Không hỏi sau mọi click.

## 12. Support themes và phản hồi tự phát

Support ticket, office hours, retrospective và chat intake có thể cho thấy friction xuất hiện tự nhiên.

### 12.1. Phân loại theo theme

Ví dụ:
- Access/permission.
- Template mismatch.
- Catalog ownership.
- CI/bootstrap.
- Provisioning.
- Policy explanation.
- Deployment/health.
- Documentation.
- Ownership/handoff.
- Missing capability.

### 12.2. Ticket không đại diện toàn bộ demand

Một số developer hỏi qua chat hoặc nhờ đồng nghiệp. Kết hợp ticket themes với manual intervention records, journey events và research interviews.

### 12.3. Không ingest raw conversation mặc định

Lưu category, reason code, journey reference và outcome cần thiết. Raw text có thể chứa secret, customer data hoặc thông tin cá nhân; giữ ở hệ thống nguồn với quyền hạn chế.

### 12.4. Phân biệt complaint và root cause

Một ticket có thể nói “portal chậm”, nhưng telemetry cho thấy queue bình thường và approval wait chiếm phần lớn. Phản hồi là tín hiệu về cảm nhận; cần ghép với timeline để tìm nguyên nhân.

## 13. Phân tích qualitative data: từ ghi chú tới themes

### 13.1. Chuẩn bị dữ liệu

- Gỡ thông tin nhận dạng không cần thiết.
- Gắn participant code/pseudonymous reference.
- Ghi persona/team maturity/capability context.
- Tách quote, observation và researcher interpretation.
- Giữ nguồn và ngày thu thập.
- Không đưa raw transcript vào dashboard rộng.

### 13.2. Coding

Gán nhãn cho đoạn dữ liệu liên quan:
- “Không biết bắt đầu ở đâu” → discovery.
- “Không hiểu lý do denied” → policy clarity.
- “Phải nhờ người khác chạy script” → manual workaround.
- “Status Ready nhưng app chưa kết nối” → state trust/verification.
- “Không biết ai sở hữu resource” → ownership.

Code có thể inductive (xuất hiện từ dữ liệu) hoặc deductive (dựa trên taxonomy có trước).

### 13.3. Tạo theme

Một theme nên mô tả pattern và cơ chế, không chỉ lặp lại category.

Ví dụ:
- **“Ready không có nghĩa dùng được”**: developer nhận trạng thái control-plane Ready nhưng thiếu access binding và không biết bước tiếp theo.
- **“Template có nhưng khó chọn”**: nhiều template tương tự, metadata thiếu service class và ví dụ output.
- **“Champion trở thành API thủ công”**: team phụ thuộc một cá nhân hiểu quy trình để thực hiện thao tác ngoài portal.

### 13.4. Evidence trail

Mỗi theme cần:
- Mô tả.
- Bằng chứng quan sát/interview.
- Số participant/cases liên quan (không suy ra prevalence).
- Persona/capability context.
- Counterexamples.
- Liên kết metric/timeline.
- Confidence và câu hỏi còn mở.

### 13.5. Inter-rater review

Nếu nhiều researcher cùng code, cùng review một phần dữ liệu để thống nhất codebook. Bất đồng cần được thảo luận và ghi nhận; không ép đồng thuận giả.

## 14. Triangulation: nối metric và phản hồi

Triangulation là so sánh nhiều nguồn evidence để tăng hiểu biết và kiểm tra cách giải thích.

| Telemetry pattern | Qualitative evidence cần tìm | Diễn giải có thể |
| --- | --- | --- |
| Template selection cao, completion thấp | Observation form/validation, interview về template fit | Chọn được template nhưng scaffold không phù hợp |
| TTU p90 tăng | Timeline + interview request chậm | Queue, approval hoặc status/handoff issue |
| Support tickets giảm, abandonment tăng | Interview non-completers, channel coverage | Unmet support demand |
| Adoption cao, satisfaction thấp | Observation power users và new users | Dùng vì bắt buộc nhưng còn friction |
| Retry rate tăng | Error examples và developer workaround | Error unclear hoặc operation không idempotent |
| Manual intervention thấp, policy exceptions tăng | Review exception cases | Automation có thể đẩy work sang exception path |
| Portal usage thấp, API usage cao | Interview automation/platform consumers | Portal không phải entry point chính của persona |
| Completion cao, service health thấp | Runtime outcomes và owner interviews | Completion contract quá nông |

### 14.1. Đồng thuận

Nếu telemetry cho thấy bước access chậm và nhiều developer mô tả phải chờ quyền, hai nguồn cùng củng cố giả thuyết access provisioning là bottleneck.

### 14.2. Bổ sung

Telemetry cho thấy support rate cao ở team mới; interview giải thích họ thiếu vocabulary về ownership. Hai nguồn bổ sung nhau mà không nhất thiết đo cùng một thứ.

### 14.3. Mâu thuẫn

Dashboard cho thấy completion tốt nhưng developer nói họ phải nhờ người khác. Có thể:
- Actor attribution sai.
- Manual intervention không được instrument.
- Completion contract quá yếu.
- Người được phỏng vấn không thuộc population telemetry.
- Developer nhớ một incident cũ.
- Dashboard đo capability khác.

Mâu thuẫn là lý do điều tra, không phải lý do chọn nguồn mình thích.

### 14.4. Không ép mọi insight thành một con số

Một số nhu cầu như cảm giác tin tưởng, mental model hoặc khả năng hiểu policy cần qualitative evidence. Không cần biến mọi quote thành sentiment score.

## 15. Kết hợp dữ liệu theo cùng journey và cohort

### 15.1. Journey-level join

Nếu privacy và data contract cho phép, có thể nối:
- Journey ID.
- Capability/service class.
- Stage/outcome/duration.
- Support case reference.
- Intervention category.
- Feedback response reference.
- Platform/template version.

Không nhất thiết nối danh tính thật của participant. Có thể dùng pseudonymous journey references.

### 15.2. Cohort-level synthesis

Nếu không thể join ở cấp journey, so sánh ở cấp cohort:
- Team mới onboard trong quý.
- Team dùng template version cụ thể.
- Service class.
- Capability.
- Region/tenant.
- Platform release.

Ghi rõ đây là correlation ở cấp cohort, không phải bằng chứng nguyên nhân ở từng cá nhân.

### 15.3. Chọn time window tương ứng

Interview hôm nay có thể nói về trải nghiệm sáu tháng trước; telemetry đang đo tuần này. Hỏi về journey gần nhất và ghi thời điểm. Không so trực tiếp nếu period khác nhau.

### 15.4. Không deanonymize participant qua event IDs

Pseudonymous references phải phục vụ research link có kiểm soát. Không dùng join để xác định danh tính cá nhân ngoài purpose/consent đã thông báo.

## 16. Ví dụ nghiên cứu: template adoption cao nhưng first-service success thấp

**Quantitative signal**
- 70% eligible developers mở template catalog.
- 52% chọn một template.
- 31% hoàn tất service-created contract.
- 18% journeys cần support contact.
- p90 từ template selection tới service-created là 55 phút.

**Qualitative research**
- Quan sát developer chọn template dựa vào tên, không hiểu khác biệt giữa “API standard” và “API with worker”.
- Form hỏi field runtime mà người dùng chưa biết.
- Error báo validation failed nhưng không highlight field.
- Một số team copy repository cũ vì template không tạo sẵn observability config.

**Synthesis**
- Discovery có reach tốt nhưng template metadata không giúp chọn đúng.
- Form validation xảy ra quá muộn.
- Golden path thiếu một cấu hình cần thiết cho một nhóm service class.
- Support contacts là symptom của discovery và template fit, không chỉ thiếu tài liệu.

**Product hypothesis**
- Thêm service-class comparison và generated-output preview.
- Pre-fill metadata từ catalog.
- Validate field tại thời điểm nhập.
- Bổ sung observability option vào template có owner.

**Primary metrics**
- Selection-to-service-created completion.
- p90 time to service-created.
- Support contacts per 100 template journeys.

**Guardrails**
- Wrong-template rate.
- Missing owner/security metadata.
- CI/bootstrap failure.
- Policy violations.

Đây là ví dụ minh họa; các tỷ lệ không phải benchmark của IDP thực tế.

## 17. Ví dụ nghiên cứu: dashboard nói TTU tốt nhưng developer vẫn không tin trạng thái

**Quantitative signal**
- Request-to-Ready p50 giảm.
- Request-to-Usable p90 gần như không đổi.
- Support contacts về access binding tăng.
- Một số deployment có rollout success nhưng health verification fail.

**Qualitative evidence**
- Developer hiểu “Ready” là có thể dùng ngay.
- Portal không phân biệt resource created, access bound và verified.
- Người dùng refresh portal hoặc hỏi support vì không biết trạng thái.
- Operator dùng CLI để xác nhận trạng thái cuối.

**Synthesis**
- Metric Ready không phải outcome developer mong muốn.
- UI state model và metric contract không cùng semantics.
- Handoff/verification thiếu visibility.

**Product hypothesis**
- Hiển thị các milestone riêng và next action.
- Dùng verified usable event làm end condition.
- Cung cấp link tới verification evidence đã redacted.

**Primary metrics**
- Request-to-Usable p90.
- Time from Ready to Verified.
- Support contacts per 100 requests.
- Status-related repeat contacts.

**Guardrails**
- False usable rate.
- Verification coverage.
- Access policy correctness.

## 18. Survey, interview và telemetry có thể lệch nhau như thế nào?

### 18.1. Survey score cao nhưng telemetry yếu

Có thể người trả lời là active champions; người chưa từng sử dụng không được mời; câu hỏi chỉ đo satisfaction chung; hoặc survey hỏi “dễ tìm portal” trong khi metric đo first-service completion.

### 18.2. Telemetry tốt nhưng interview tiêu cực

Có thể platform adoption là bắt buộc; người dùng hoàn tất nhờ workaround; metric chỉ đo backend success; hoặc nhóm được phỏng vấn có use case khác.

### 18.3. Interview tích cực nhưng usage thấp

Có thể người tham gia là early adopters; capability ít phát sinh nhu cầu; team đang dùng API/CLI thay portal; hoặc onboarding chưa phổ biến.

### 18.4. Cách xử lý

1. Kiểm tra định nghĩa metric và population.
2. Kiểm tra participant sample và response bias.
3. Đối chiếu capability, persona và time window.
4. Tìm negative cases.
5. Thu thập thêm evidence có mục tiêu.
6. Ghi rõ điều chưa thể kết luận.

## 19. Chuyển insight thành opportunity và roadmap

Một insight hữu ích nên có cấu trúc:

- **Evidence:** điều gì quan sát/đo được?
- **Context:** ai, capability nào, journey nào?
- **Problem:** công việc nào bị cản trở?
- **Impact:** mất thời gian, tăng risk, cần support hay giảm trust?
- **Cause hypothesis:** nguyên nhân nào có thể giải thích?
- **Confidence:** bằng chứng mạnh hay còn hạn chế?
- **Opportunity:** có thể thay đổi điều gì?
- **Metric:** làm sao biết tốt hơn?
- **Guardrail:** điều gì không được xấu đi?
- **Owner:** ai chịu trách nhiệm bước tiếp?

### 19.1. Opportunity tree

~~~mermaid
flowchart TD
    OUTCOME["Developer completes service journey independently"]
    OUTCOME --> O1["Find the right path"]
    OUTCOME --> O2["Understand requirements"]
    OUTCOME --> O3["Complete safely"]
    OUTCOME --> O4["Know what happened"]
    O1 --> A1["Improve catalog discovery"]
    O1 --> A2["Template comparison"]
    O2 --> A3["Preflight validation"]
    O2 --> A4["Contextual docs"]
    O3 --> A5["Self-service API coverage"]
    O3 --> A6["Policy-aware automation"]
    O4 --> A7["Progress and verification status"]
    O4 --> A8["Owner and next action"]
~~~

### 19.2. Prioritization

Có thể cân nhắc:
- Số journeys/team bị ảnh hưởng.
- Severity và frequency.
- Effort/time lost.
- Risk hoặc operational impact.
- Confidence của evidence.
- Feasibility/cost.
- Strategic fit và dependency.

Không ưu tiên chỉ vì một quote gây ấn tượng hoặc một metric đang nổi bật.

### 19.3. Separate symptom and cause

“Support contacts cao” là symptom. “Catalog owner stale khiến request route sai” là cause hypothesis. Product backlog nên mô tả vấn đề và evidence, không nhảy thẳng sang một feature đã định trước.

## 20. Đo lại sau khi cải tiến

Mỗi change nên có:
- Baseline period.
- Target cohort/population.
- Primary outcome metric.
- Diagnostic metrics.
- Guardrails.
- Qualitative follow-up.
- Observation window.
- Decision rule.

### 20.1. Before/after

So sánh trước/sau có thể hữu ích nhưng dễ bị ảnh hưởng bởi seasonality, team mix, release freeze, provider incident và onboarding volume. Ghi các yếu tố đồng thời.

### 20.2. Staged rollout hoặc comparison group

Nếu có thể, rollout theo team/cohort hoặc so sánh với nhóm tương đồng. Chọn unit phù hợp để tránh contamination khi team chia sẻ template.

### 20.3. Repeat qualitative research

Sau thay đổi, quan sát lại cùng task:
- Developer có chọn template đúng hơn?
- Có còn copy config từ repo khác?
- Error message có chỉ ra next action?
- Người dùng có hiểu status?
- Có còn cần operator làm hộ?

### 20.4. Đừng dừng ở launch

Một cải tiến có thể tạo adoption ban đầu nhưng gây friction sau vài tuần. Theo dõi cohort và phản hồi tiếp diễn, đặc biệt với capability tần suất thấp.

## 21. Qualitative evidence và confidence

Không phải mọi insight đều có cùng độ chắc chắn.

| Mức evidence | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Single anecdote | Một developer kể một lần lỗi | Tín hiệu để điều tra |
| Repeated theme | Nhiều người ở nhiều team mô tả cùng vấn đề | Pattern định tính đáng chú ý |
| Observed behavior | Quan sát task lặp lại cùng friction | Bằng chứng hành vi trong bối cảnh |
| Triangulated | Theme + telemetry/support pattern cùng hướng | Confidence tăng |
| Contradicted | Có nhiều negative cases hoặc data mismatch | Cần refine hypothesis |
| Quantified prevalence | Survey/telemetry trên population phù hợp | Có thể ước lượng tỷ lệ theo phương pháp |

### 21.1. Không đếm quote như votes

Năm quote từ một workshop không phải năm developer độc lập. Ghi số participant, số team và context; tránh dùng “đa số developer” nếu sample không hỗ trợ.

### 21.2. Confidence không phải cảm giác

Ghi:
- Nguồn evidence.
- Mức lặp lại.
- Độ đa dạng participant.
- Chất lượng telemetry.
- Counterexamples.
- Researcher interpretation.
- Câu hỏi còn mở.

### 21.3. Khi cần nghiên cứu thêm

Nếu một quyết định có risk cao và evidence mâu thuẫn, không ép chọn. Có thể chạy thêm interview có chủ đích, usability test, survey hoặc instrument một event còn thiếu.

## 22. Bias và giới hạn cần nhận diện

### 22.1. Selection bias

Người tham gia tự nguyện có thể khác người không tham gia. Mời đa dạng nhóm, ghi response rate và không giả định sample đại diện.

### 22.2. Survivorship bias

Chỉ hỏi người hoàn tất journey sẽ bỏ qua người abandon hoặc thất bại. Tuyển cả người chưa activation và journey chưa hoàn tất.

### 22.3. Recall bias

Người dùng nhớ không chính xác thời gian hoặc trình tự. Dùng timeline gần nhất và event records làm prompt, nhưng không áp đặt interpretation.

### 22.4. Social desirability bias

Developer có thể ngại phê bình platform hoặc đồng nghiệp. Tạo môi trường không đánh giá cá nhân, tổng hợp feedback và cho phép phản hồi riêng tư.

### 22.5. Observer effect

Người dùng có thể làm khác khi biết đang được quan sát. Giải thích mục tiêu, giữ task tự nhiên và kết hợp telemetry sau buổi.

### 22.6. Researcher confirmation bias

Người nghiên cứu có thể chỉ chọn quote ủng hộ giả thuyết. Chủ động tìm negative cases, peer review codebook và lưu evidence trái chiều.

### 22.7. Metric bias

Event có thể chỉ được phát ở portal, trong khi developer dùng CLI/API. Instrument nhiều entry points hoặc giới hạn kết luận vào population quan sát được.

## 23. Privacy và ethical developer research

Dữ liệu hành vi nội bộ có thể trở thành giám sát cá nhân nếu không có purpose rõ.

### 23.1. Purpose limitation

Thông báo nghiên cứu nhằm cải thiện IDP, workflow và developer experience. Không dùng kết quả để xếp hạng năng suất, đánh giá hiệu suất cá nhân hoặc xác định “developer chậm”.

### 23.2. Informed participation

Người tham gia cần biết:
- Mục tiêu buổi nghiên cứu.
- Dữ liệu nào được ghi.
- Có ghi âm/ghi hình hay không.
- Ai có thể truy cập.
- Cách trích dẫn/ẩn danh.
- Cách từ chối hoặc dừng tham gia.

Làm theo policy và consent requirements của tổ chức.

### 23.3. Data minimization

Không thu thập:
- Secrets/tokens.
- Customer/production payload.
- Source code không liên quan.
- Raw terminal/chat content nếu không cần.
- Keystrokes hoặc screen recording ngoài scope.
- Thông tin nhân sự nhạy cảm không phục vụ nghiên cứu.

### 23.4. Pseudonymization và aggregation

Dùng participant code/pseudonymous references. Dashboard/report mặc định aggregate theo nhóm đủ lớn. Quote cần loại bỏ tên repo, khách hàng, incident và chi tiết có thể nhận diện.

### 23.5. Retention và access

Raw recording/transcript có retention ngắn và quyền hạn chế hơn derived themes. Lưu consent, access audit và deletion policy theo yêu cầu nội bộ.

### 23.6. Không biến interview thành performance review

Quản lý trực tiếp không nên dùng câu trả lời cá nhân để đánh giá nhân viên. Research report nên nói về hệ thống, quy trình và trải nghiệm, không xếp hạng người tham gia.

## 24. Research repository và evidence management

Một repository nghiên cứu có thể lưu:
- Research brief.
- Participant criteria và sampling log.
- Interview guide/survey version.
- Sanitized notes/transcripts.
- Codebook và theme summaries.
- Quantitative query/metric definitions.
- Triangulation matrix.
- Findings, counterexamples và confidence.
- Product hypotheses và decisions.
- Follow-up measurement.

### 24.1. Link evidence có kiểm soát

Dashboard, ticket reference và research note có thể liên kết bằng IDs. Người xem chỉ truy cập được dữ liệu phù hợp role/purpose. Không đưa raw support content vào tài liệu product-wide.

### 24.2. Findings log

Một finding nên có:
- Finding ID/title.
- Date/cohort.
- Problem statement.
- Evidence summary.
- Participant/context count.
- Related metric.
- Confidence.
- Counterevidence.
- Recommended action.
- Owner/status.

### 24.3. Decision log

Ghi quyết định:
- Đã chọn làm gì?
- Dựa trên evidence nào?
- Vì sao chưa làm phương án khác?
- Guardrail nào phải theo dõi?
- Khi nào xem lại?

Điều này giúp tránh nghiên cứu lặp lại cùng câu hỏi.

## 25. Dashboard kết hợp quantitative và qualitative

Dashboard không nên chứa transcript. Nó nên hiển thị metric và theme summary có kiểm soát.

### 25.1. Product outcome

- Adoption/activation.
- Journey completion.
- Time-to-usable.
- Repeat use/opportunity adoption.
- Self-service completion.
- Developer satisfaction/task confidence.

### 25.2. Friction signals

- Funnel drop-off.
- Retry/blocked/unknown.
- Manual assistance.
- Support contacts per 100 journeys.
- Pending age.
- Top reason codes.

### 25.3. Qualitative themes

- Theme name and summary.
- Capability/persona/cohort.
- Evidence strength/confidence.
- Representative sanitized quote (nếu được phép).
- Counterexamples.
- Open research question.

### 25.4. Action tracking

- Opportunity/initiative.
- Owner.
- Hypothesis.
- Primary metric.
- Guardrails.
- Status and next review.

### 25.5. Ví dụ synthesis table

| Signal định lượng | Theme định tính | Cơ hội |
| --- | --- | --- |
| Template selection cao, create completion thấp | Người dùng không phân biệt được template | Comparison/preview và recommendation |
| Access support contacts cao ở team mới | Group ownership không rõ | Team-aware access request và owner routing |
| Ready-to-usable delay dài | Người dùng không hiểu access binding pending | Milestone status và verification |
| Retry tăng ở CI bootstrap | Error thiếu remediation | Actionable diagnostics và preflight |
| API adoption cao, portal usage thấp | Automation consumer dùng API trực tiếp | API-first docs/SDK, không ép portal usage |

## 26. Research cadence và operating model

### 26.1. Continuous signals

Theo dõi telemetry, support themes và feedback định kỳ. Dùng alerts để phát hiện anomaly, không thay research bằng dashboard.

### 26.2. Monthly/quarterly synthesis

Tổng hợp:
- Metric trends và cohort changes.
- Top qualitative themes.
- New/closed opportunities.
- Changes in support demand.
- Experiments and results.
- Unresolved questions.

### 26.3. Research owner và stakeholder

Có thể gồm:
- Platform product manager: research question/decision.
- Developer Experience researcher/designer: interview/observation.
- Analytics/data: metric quality/cohort.
- Platform engineers: technical root cause.
- Support/operations: support themes.
- Security/governance: privacy and guardrails.

Một người có thể đảm nhiệm nhiều vai trò ở team nhỏ, nhưng responsibilities cần rõ.

### 26.4. Feedback loop tới developer

Chia sẻ:
- Điều đã nghe.
- Điều đã xác minh.
- Điều sẽ thay đổi.
- Điều chưa thể làm và lý do.
- Khi nào sẽ đo lại.

Không hứa roadmap chỉ dựa trên một interview.

## 27. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ xem dashboard | Không hiểu nguyên nhân | Interview/observation có mục tiêu |
| Chỉ nghe vài champion | Sample bias | Purposeful/maximum variation sampling |
| Dùng quote làm prevalence | Khái quát quá mức | Survey/telemetry population |
| Survey thay cho observation | Không thấy workaround | Task-based research |
| Hỏi leading questions | Câu trả lời bị dẫn dắt | Hỏi về sự kiện cụ thể |
| Chỉ tuyển active users | Survivorship bias | Bao gồm non-adopters/incomplete journeys |
| Chỉ chọn case xấu nhất | Không hiểu typical experience | Typical + tail + negative cases |
| Chỉ tìm evidence ủng hộ | Confirmation bias | Ghi counterexamples |
| Ghép metric khác population | Kết luận sai | Align cohort/time/capability |
| Coi sentiment là outcome | Không chứng minh task success | Ghép satisfaction với behavior |
| Đếm quote như vote | Sai sample size | Count participants and teams |
| Coi ticket là toàn bộ support | Demand bị thiếu | Multi-channel themes/interventions |
| Dùng transcript làm dashboard | Privacy risk | Sanitized themes |
| Join event để deanonymize | Vi phạm purpose | Pseudonymous controlled linkage |
| Research không có quyết định | Tốn thời gian | Decision-linked research brief |
| Insight nhảy thẳng thành feature | Fix symptom sai | Problem/opportunity/hypothesis |
| Launch xong không đo lại | Không biết tác động | Follow-up metric + qualitative check |
| Before/after khẳng định nhân quả | Overclaim | Control/cohort/triangulation |
| Không lưu evidence trail | Khó audit/tiếp nối | Findings and decision log |
| Không phản hồi lại developer | Mất trust | Close feedback loop |

## 28. Bài thực hành: kết hợp telemetry và feedback tại Rental App

**Bối cảnh:** IDP của Rental App có 40 team và 500 developer. Trong quý:
- Team adoption tăng từ 55% lên 68%.
- Service creation completion tăng từ 62% lên 70%.
- Provisioning p90 giảm từ 32 xuống 24 phút.
- Support contacts per 100 journeys giảm từ 26 xuống 21.
- Nhưng developer satisfaction về policy clarity giảm từ 3,8 xuống 3,2 trên thang 5.
- Interview với 8 developer ở 5 team cho thấy một số người không hiểu vì sao request bị blocked.
- Observation 4 task cho thấy developer thường mở ticket để hỏi owner dù catalog có trường owner.
- 2 team automation dùng API trực tiếp và hầu như không dùng portal.

### 28.1. Nhiệm vụ A — Xây câu hỏi nghiên cứu

1. Viết một research question về policy clarity.
2. Xác định population và capability.
3. Nêu quyết định sản phẩm cần hỗ trợ.
4. Chọn quantitative signals cần phân tích.
5. Chọn qualitative method phù hợp.

### 28.2. Nhiệm vụ B — Triangulate

1. Vì sao support contacts giảm nhưng satisfaction policy clarity cũng giảm?
2. Observation về owner lookup gợi ý vấn đề gì?
3. Hai team API-first có làm portal adoption trở thành metric không phù hợp cho mọi persona?
4. Những negative cases nào cần tìm?
5. Data quality/coverage nào cần kiểm tra trước kết luận?

### 28.3. Nhiệm vụ C — Research design

1. Chọn explanatory, exploratory hay concurrent design.
2. Lập purposeful sample gồm active, non-adopter, assisted và API-first teams.
3. Viết 6 câu interview trung lập.
4. Viết 4 survey items có lựa chọn Not applicable.
5. Xây codebook sơ bộ cho policy clarity, ownership và support route.

### 28.4. Nhiệm vụ D — Opportunity và evaluation

1. Tạo hai opportunity từ evidence.
2. Viết hypothesis cho policy error message.
3. Chọn primary metric và guardrails.
4. Đề xuất staged rollout/experiment unit.
5. Thiết kế follow-up interview/observation.
6. Nêu privacy controls và feedback loop.

### 28.5. Đáp án định hướng

- Một câu hỏi phù hợp: “Trong các service creation và provisioning journeys của developer mới onboard, điều gì khiến policy block khó hiểu và làm họ không biết next action?”
- Explanatory sequential phù hợp vì telemetry cho thấy satisfaction giảm trong khi support rate giảm; tiếp tục phỏng vấn/quan sát các case blocked và non-contact để giải thích.
- Support contacts giảm không chứng minh friction giảm: developer có thể tránh support, tự workaround hoặc không biết kênh trợ giúp. Cần kiểm tra abandonment, repeat attempts, pending age và support channel coverage.
- Owner lookup friction cho thấy catalog owner metadata có thể không hiển thị ở đúng điểm trong journey hoặc không đáng tin/cập nhật.
- API-first teams cần metric adoption theo API/capability; portal usage không đại diện toàn bộ IDP adoption.
- Negative cases: team có policy clarity cao dù cùng policy; request bị blocked nhưng developer tự giải quyết; team có owner field đầy đủ nhưng vẫn hỏi support.
- Opportunity 1: hiển thị policy reason, evidence thiếu và next action ngay tại request. Opportunity 2: surface owner/support route trong context catalog/template.
- Primary metric có thể là blocked-to-resolved rate hoặc policy-related support contacts per 100 eligible journeys; guardrails gồm policy bypass, incorrect approvals, security findings và abandonment.
- Đơn vị rollout có thể là team nếu workflow/docs được chia sẻ; follow-up quan sát task và interview để xác nhận mental model.
- Dùng participant codes, sanitized quotes, aggregate reports, access-limited raw notes và không dùng dữ liệu để xếp hạng cá nhân.

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Telemetry thường trả lời câu hỏi nào?  
**Đáp án:** Điều gì xảy ra, bao nhiêu, ở đâu và thay đổi ra sao.

**Câu 2.** Interview thường giúp trả lời điều gì?  
**Đáp án:** Vì sao, như thế nào và trong ngữ cảnh nào hành vi xảy ra.

**Câu 3.** Có thể suy ra prevalence từ 5 interview?  
**Đáp án:** Không. Interview cho chiều sâu, không tự đại diện thống kê.

**Câu 4.** Funnel drop-off chứng minh nguyên nhân?  
**Đáp án:** Không. Nó chỉ ra điểm cần điều tra.

**Câu 5.** Explanatory sequential bắt đầu bằng gì?  
**Đáp án:** Phân tích định lượng rồi nghiên cứu định tính để giải thích pattern.

**Câu 6.** Exploratory sequential bắt đầu bằng gì?  
**Đáp án:** Nghiên cứu định tính để khám phá themes rồi đo rộng hơn.

**Câu 7.** Vì sao cần tuyển non-adopters?  
**Đáp án:** Để tránh survivorship bias và hiểu lý do chưa sử dụng.

**Câu 8.** Vì sao hỏi về lần gần nhất thay vì “bạn có thích portal”?  
**Đáp án:** Hành vi cụ thể ít phụ thuộc vào đánh giá chung và recall mơ hồ.

**Câu 9.** Observation và interpretation khác nhau thế nào?  
**Đáp án:** Observation là điều nhìn thấy; interpretation là giải thích cần kiểm chứng.

**Câu 10.** Có nên ingest raw chat transcript vào analytics?  
**Đáp án:** Không mặc định; dùng metadata/reason codes tối thiểu và quyền hạn chế.

**Câu 11.** Triangulation có nghĩa mọi nguồn phải giống nhau?  
**Đáp án:** Không. Nguồn có thể đồng thuận, bổ sung hoặc mâu thuẫn.

**Câu 12.** Nếu dashboard tốt nhưng interview tiêu cực thì sao?  
**Đáp án:** Kiểm tra metric contract, population, attribution và workaround.

**Câu 13.** Survey score cao chứng minh task success?  
**Đáp án:** Không. Cần ghép với hành vi/task completion.

**Câu 14.** Vì sao cần negative cases?  
**Đáp án:** Để thử thách giả thuyết và tránh confirmation bias.

**Câu 15.** Có nên đếm quote như phiếu bầu?  
**Đáp án:** Không. Ghi participant/team count và context.

**Câu 16.** Một theme cần evidence trail nào?  
**Đáp án:** Source, participant/context, metric link, counterexample và confidence.

**Câu 17.** Research insight có nên nhảy thẳng thành feature?  
**Đáp án:** Không. Xác định problem, opportunity và hypothesis trước.

**Câu 18.** Làm sao đánh giá cải tiến sau launch?  
**Đáp án:** Baseline, primary metric, guardrails, cohort/experiment và qualitative follow-up.

**Câu 19.** Có nên dùng research để xếp hạng developer?  
**Đáp án:** Không. Dùng để cải thiện hệ thống và trải nghiệm.

**Câu 20.** Vì sao cần đóng feedback loop?  
**Đáp án:** Để developer biết phản hồi đã được hiểu, quyết định và xử lý ra sao.

## 30. Checklist kết hợp dữ liệu sử dụng và phản hồi định tính

- [ ] Research question gắn với một quyết định sản phẩm cụ thể.
- [ ] Quantitative và qualitative methods được chọn theo câu hỏi.
- [ ] Population, capability, cohort và time window được xác định.
- [ ] Metric definitions/denominator/data quality đã được kiểm tra.
- [ ] Có cả active users, non-adopters, incomplete và assisted journeys khi phù hợp.
- [ ] Sampling có chủ đích và đủ đa dạng persona/team maturity.
- [ ] Negative cases được tìm kiếm.
- [ ] Interview guide hỏi về sự kiện gần nhất và dùng probe trung lập.
- [ ] Survey tránh leading/double-barrelled questions và có Not applicable.
- [ ] Observation ghi tách fact và interpretation.
- [ ] Support themes không bị coi là toàn bộ support demand.
- [ ] Qualitative coding có codebook, theme và evidence trail.
- [ ] Findings có participant/context count, confidence và counterexamples.
- [ ] Triangulation ghi rõ đồng thuận, bổ sung và mâu thuẫn.
- [ ] Journey/cohort linkage dùng pseudonymous IDs và đúng purpose.
- [ ] Insight được chuyển thành problem/opportunity/hypothesis.
- [ ] Primary metrics và guardrails được xác định trước experiment.
- [ ] Follow-up research kiểm tra hành vi sau thay đổi.
- [ ] Privacy, consent, minimization, access và retention được thực hiện.
- [ ] Research report không xếp hạng cá nhân hoặc trích dẫn có thể nhận diện.
- [ ] Findings/decision log có owner và trạng thái.
- [ ] Feedback loop được đóng với developer/team.
- [ ] Kết luận phân biệt evidence, interpretation và assumption.
- [ ] STEP 4/readback không đồng nghĩa research đã triển khai hoặc QA học thuật.

## 31. Tổng kết

**Kết hợp dữ liệu sử dụng với phản hồi định tính của nhóm phát triển** giúp IDP team hiểu đồng thời kết quả và trải nghiệm tạo ra kết quả đó. Telemetry đo adoption, funnel, completion, time-to-usable, retries và support signals. Interview, observation, survey và support themes giải thích mental model, kỳ vọng, workaround, policy clarity và nguyên nhân khiến developer cần trợ giúp.

Phương pháp hiệu quả bắt đầu từ câu hỏi nghiên cứu gắn với quyết định. Chọn design phù hợp: số liệu trước để tìm pattern, lắng nghe trước để khám phá nhu cầu, hoặc thu thập song song để đối chiếu. Tuyển cả active users, non-adopters, assisted journeys và negative cases. Phân tích qualitative data có codebook/evidence trail; triangulate khi các nguồn đồng thuận, bổ sung hoặc mâu thuẫn. Không suy ra prevalence từ vài quote và không xem dashboard là bằng chứng nhân quả.

Insight chỉ có giá trị khi chuyển thành opportunity, hypothesis, owner, primary metric và guardrails. Sau khi cải tiến, đo lại bằng cohort/experiment phù hợp và quay lại với developer để kiểm tra trải nghiệm. Bảo vệ privacy, dùng dữ liệu ở mức cần thiết và không biến research thành công cụ đánh giá cá nhân.

Khi service catalog, template, self-service API và các workflow phát ra telemetry có ý nghĩa; platform team lắng nghe developer trong đúng ngữ cảnh; analytics kiểm tra được cohort và data quality; còn research chuyển themes thành hành động có thể kiểm chứng, **Internal Developer Platform trở thành sản phẩm nội bộ được cải tiến dựa trên cả hành vi thực tế lẫn trải nghiệm của những người sử dụng nó**.
