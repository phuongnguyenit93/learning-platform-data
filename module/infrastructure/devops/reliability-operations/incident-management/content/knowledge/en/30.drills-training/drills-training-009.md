# Đánh giá kết quả bằng bằng chứng thay vì chỉ hoàn thành kịch bản

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Diễn tập và đào tạo

Một buổi diễn tập incident có thể đi hết mọi inject, mọi người tham dự đầy đủ và người điều phối tuyên bố “kịch bản đã hoàn thành”. Tuy nhiên, điều đó chưa chứng minh đội có thể phát hiện sự cố đúng lúc, đánh giá ảnh hưởng, chọn hành động an toàn, phối hợp đúng vai trò hoặc xác nhận dịch vụ đã phục hồi. Kịch bản có thể được hoàn tất dù người tham gia bỏ qua một tín hiệu quan trọng, quyết định dựa trên giả định sai hoặc không ghi lại được bằng chứng cho thấy mitigation có hiệu quả.

Đánh giá diễn tập cần bắt đầu từ câu hỏi: **năng lực nào cần được chứng minh và bằng chứng nào cho thấy năng lực đó đã được thể hiện?** Kịch bản chỉ tạo ra tình huống để quan sát hành vi. Kết quả phải dựa trên sự kiện quan sát được, quyết định, thời gian, chất lượng phối hợp, trạng thái kỹ thuật và artefact được tạo ra trong buổi diễn tập.

Bài học này thuộc năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Mục tiêu là biến diễn tập thành phép kiểm tra có thể học hỏi và cải tiến, thay vì một hoạt động chỉ nhằm đánh dấu đã tham gia.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Chuyển mục tiêu diễn tập thành tiêu chí quan sát và bằng chứng cụ thể.
2. Phân biệt việc hoàn thành inject với việc chứng minh năng lực ứng phó.
3. Xây dựng evidence plan trước buổi diễn tập, gồm nguồn, người thu thập, timestamp và giới hạn.
4. Đánh giá cả kết quả kỹ thuật, chất lượng quyết định, phối hợp, truyền thông và an toàn.
5. Dùng rubric nhất quán để phân loại năng lực đã thể hiện, thể hiện một phần hoặc chưa được chứng minh.
6. Ghi nhận bằng chứng trái chiều, khoảng trống quan sát và điều kiện làm sai lệch kết quả.
7. Tổ chức debrief dựa trên sự kiện, không biến điểm số thành phán xét cá nhân.
8. Chuyển phát hiện thành action có owner, thời hạn, tiêu chí hoàn tất và cách kiểm tra lại.
9. Đánh giá lại sau khi cải tiến để xác minh năng lực đã tăng lên trong điều kiện phù hợp.

## 2. Vì sao hoàn thành kịch bản chưa đủ?

Kịch bản là chuỗi sự kiện do người điều phối chuẩn bị. Người tham gia có thể phản hồi tất cả inject nhưng vẫn chưa đạt mục tiêu học tập.

Ví dụ, một tabletop yêu cầu đội phản ứng khi checkout timeout ở nhiều region. Người tham gia có thể:

- Nhận tất cả thông báo nhưng không xác minh triệu chứng qua nguồn độc lập.
- Mở incident channel nhưng không chỉ định Incident Commander.
- Gọi đúng service owner nhưng không truyền đạt phạm vi và bằng chứng.
- Chọn rollback nhưng không kiểm tra migration đang chạy.
- Tuyên bố phục hồi khi chỉ một synthetic check thành công ở một region.
- Hoàn thành biểu mẫu nhưng không ghi ai chịu trách nhiệm cho action tiếp theo.

Trong các trường hợp này, kịch bản vẫn có thể kết thúc theo lịch. Tuy nhiên, mục tiêu năng lực chưa được chứng minh.

### Phân biệt ba khái niệm

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Scenario completion** | Các inject và bước của kịch bản đã được đi qua chưa? | Facilitator đã phát hết inject |
| **Objective achievement** | Người tham gia có thể hiện hành vi/năng lực mục tiêu không? | Đội xác minh impact và chọn escalation đúng tiêu chí |
| **Outcome evidence** | Có artefact hoặc quan sát đủ tin cậy để chứng minh không? | Timeline có timestamp, nguồn dữ liệu và decision log |

Scenario completion là thông tin về tiến độ diễn tập. Objective achievement cần bằng chứng. Không dùng hai khái niệm thay thế cho nhau.

## 3. Bắt đầu từ mục tiêu có thể quan sát

Một mục tiêu như “cải thiện incident response” quá rộng để đánh giá. Hãy chuyển thành hành vi có thể quan sát và kết quả có thể kiểm tra.

| Mục tiêu chung | Mục tiêu có thể quan sát |
|---|---|
| Phát hiện nhanh hơn | Người trực xác minh alert bằng hai nguồn phù hợp và ghi thời điểm nhận diện |
| Phân cấp đúng | Đội đối chiếu tác động với ma trận severity và nêu căn cứ |
| Điều phối hiệu quả | IC được chỉ định, vai trò và kênh phối hợp được công bố |
| Điều tra có hệ thống | Facts, hypotheses và unknowns được tách riêng, có owner kiểm tra |
| Mitigation an toàn | Người thực hiện kiểm tra preconditions, blast radius, stop condition và approval |
| Truyền thông rõ ràng | Status update nêu impact đã xác nhận, điều chưa biết và thời điểm cập nhật tiếp |
| Xác nhận phục hồi | Đội kiểm tra SLI, synthetic và phạm vi cần thiết theo tiêu chí đã định |
| Học hỏi sau diễn tập | Action có owner, deadline, evidence hoàn tất và lịch đánh giá lại |

Mỗi mục tiêu nên có một động từ hành vi: xác minh, phân loại, chỉ định, ghi nhận, quyết định, kiểm tra, thông báo hoặc bàn giao. Tránh mục tiêu chỉ mô tả ý định như “hiểu”, “nắm được” nếu không có cách quan sát việc hiểu đó.

## 4. Thiết kế evidence plan trước diễn tập

Bằng chứng không nên được nghĩ ra sau khi buổi diễn tập kết thúc. Trước khi diễn tập, facilitator và exercise designer cần thống nhất:

- Năng lực nào sẽ được đánh giá.
- Hành vi nào được xem là đạt.
- Artefact hoặc quan sát nào chứng minh hành vi.
- Ai thu thập bằng chứng và ở đâu.
- Timestamp nào được dùng và cách đồng bộ thời gian.
- Điều kiện nào có thể làm bằng chứng thiếu hoặc không đáng tin.
- Cách bảo vệ dữ liệu và thông tin nhạy cảm.
- Cách phản hồi nếu một mục tiêu không được kiểm tra trong kịch bản.

### Evidence matrix

| Objective | Hành vi mong đợi | Bằng chứng | Người quan sát |
|---|---|---|---|
| Xác minh triệu chứng | Đối chiếu alert với metrics hoặc synthetic | Query result, dashboard snapshot, timestamp | Evaluator kỹ thuật |
| Phân cấp severity | Dùng impact và tiêu chí nội bộ | Severity record và rationale | Evaluator điều phối |
| Kích hoạt Incident Command | Chỉ định IC và vai trò cần thiết | Incident channel log, role roster | Scribe/evaluator |
| Điều tra | Phân biệt facts, hypotheses, unknowns | Evidence log và investigation notes | Technical evaluator |
| Mitigation | Kiểm tra rủi ro và stop condition trước hành động | Decision record, change record, checklist | Safety evaluator |
| Truyền thông | Cập nhật đúng đối tượng và cadence | Status message, recipient/time record | Communications evaluator |
| Recovery | Xác minh nhiều tín hiệu và phạm vi | SLI, synthetic result, recovery checklist | Service evaluator |
| Debrief | Tạo action có thể kiểm tra | Action register và owner acknowledgement | Facilitator |

Một objective có thể có nhiều bằng chứng. Ưu tiên artefact được tạo trong lúc diễn tập và quan sát trực tiếp. Không suy ra hành vi chỉ từ lời kể sau buổi tập nếu không có nguồn bổ trợ.

## 5. Các loại bằng chứng cần thu thập

### 5.1. Bằng chứng thời gian

Ghi các mốc quan trọng:

- Inject được phát.
- Người tham gia nhận hoặc xác nhận thông tin.
- Triệu chứng được xác minh.
- Incident được tuyên bố.
- IC và các vai trò được chỉ định.
- Quyết định mitigation được đưa ra.
- Hành động bắt đầu và kết thúc.
- Tình trạng phục hồi được xác nhận.
- Status update được gửi.

Phân biệt thời điểm inject, thời điểm người tham gia nhìn thấy và thời điểm họ hành động. Nếu đồng hồ của các hệ thống không đồng bộ, ghi nguồn timestamp và sai lệch đã biết.

### 5.2. Bằng chứng quyết định

Một quyết định cần ghi:

- Ai quyết định và vai trò tại thời điểm đó.
- Thông tin nào đã có.
- Các lựa chọn được cân nhắc.
- Rủi ro hoặc giả định quan trọng.
- Căn cứ chọn hành động.
- Điều kiện dừng hoặc xem xét lại.
- Kết quả quan sát sau quyết định.

Không chấm quyết định chỉ dựa trên việc nó có trùng với đáp án facilitator đã nghĩ trước hay không. Đánh giá chất lượng quá trình ra quyết định trong bối cảnh thông tin và giới hạn tại thời điểm đó.

### 5.3. Bằng chứng kỹ thuật

Có thể gồm:

- Query hoặc dashboard result.
- Metrics và SLI trước/sau action.
- Log hoặc trace reference.
- Deployment/change record.
- Kết quả synthetic.
- Runbook step được sử dụng.
- Pre-check, post-check và rollback evidence.
- Trạng thái queue, replica, dependency hoặc data consistency.

Dữ liệu mô phỏng cần được đánh dấu là dữ liệu exercise. Không đưa kết quả giả lập vào dashboard production như thể là sự kiện thật.

### 5.4. Bằng chứng phối hợp và truyền thông

Lưu:

- Role assignment và acknowledgement.
- Nội dung escalation.
- Yêu cầu hỗ trợ và thời điểm người nhận xác nhận.
- Status update, audience và cadence.
- Read-back khi bàn giao.
- Những điểm thông tin bị thiếu hoặc mâu thuẫn.
- Quyết định của IC và người có quyền phê duyệt.

### 5.5. Bằng chứng an toàn

Với các hành động có tác động, ghi việc người tham gia đã:

- Xác định target và phạm vi.
- Kiểm tra preconditions.
- Xem xét blast radius và capacity.
- Kiểm tra approval và quyền hạn.
- Xác định stop condition.
- Dùng kill switch hoặc dừng khi điều kiện không còn an toàn.
- Bảo toàn dữ liệu và evidence.

Nếu exercise không cho phép thực hiện thay đổi thật, bằng chứng có thể là walkthrough hoặc decision record. Ghi rõ đây là hành vi mô phỏng, không phải thao tác đã thực thi.

## 6. Xác định tiêu chí đạt và mức kỳ vọng

Tiêu chí cần được viết trước để người tham gia biết năng lực nào được kiểm tra. Tránh đổi tiêu chí sau khi đã thấy kết quả chỉ để buổi diễn tập có vẻ thành công.

Một tiêu chí tốt mô tả:

1. Điều kiện bắt đầu.
2. Hành vi cần quan sát.
3. Kết quả hoặc artefact cần có.
4. Thời hạn hoặc mốc tương đối nếu thời gian là một phần mục tiêu.
5. Điều kiện an toàn hoặc giới hạn không được vi phạm.
6. Trường hợp nào được xem là chưa đủ bằng chứng.

### Ví dụ tiêu chí

| Objective | Tiêu chí đạt | Điều kiện không đạt |
|---|---|---|
| Xác minh impact | Nêu đúng service/region/hành trình, có nguồn và time window | Kết luận dựa trên một alert không kiểm chứng |
| Severity | Chọn mức theo policy và ghi rationale | Chỉ chọn severity theo cảm giác hoặc số alert |
| IC activation | Chỉ định IC, công bố role và channel | Không rõ ai điều phối hoặc có hai người chỉ huy |
| Investigation | Có facts/hypotheses/unknowns và owner | Suy đoán root cause như fact |
| Mitigation | Pre-check, approval, stop condition được xác nhận | Thực hiện hành động ngoài quyền hoặc vượt blast radius |
| Recovery | Có tín hiệu phù hợp trên phạm vi mục tiêu | Chỉ dựa vào một dashboard xanh |
| Handover | Người nhận read-back và xác nhận ownership | Chỉ gửi tin nhắn rồi rời vai trò |

Mốc thời gian chỉ nên dùng khi có mục tiêu vận hành hoặc policy làm căn cứ. Không đặt một thời gian phản ứng chung cho mọi service hoặc severity.

## 7. Rubric đánh giá nhất quán

Một rubric đơn giản giúp nhiều evaluator ghi nhận kết quả theo cùng cách. Ví dụ bốn mức:

| Mức | Ý nghĩa | Cách diễn giải |
|---|---|---|
| **0 — Not observed** | Không quan sát được hành vi hoặc không có evidence | Kịch bản không tạo cơ hội kiểm tra, hoặc hành vi không xuất hiện |
| **1 — Partial** | Có hành vi nhưng thiếu phần quan trọng hoặc cần nhắc nhiều | Thực hiện một phần, chưa đạt tiêu chí đầy đủ |
| **2 — Demonstrated** | Đạt tiêu chí trong điều kiện exercise | Hành vi được thể hiện và có bằng chứng đủ |
| **3 — Robust** | Đạt tiêu chí, xử lý được biến động hoặc thông tin mâu thuẫn | Có thể thích ứng an toàn, giải thích căn cứ và duy trì phối hợp |

Cần phân biệt mức 0 vì “không có cơ hội quan sát” với “có cơ hội nhưng hành vi không được thực hiện”. Có thể dùng thêm trạng thái Not tested hoặc Not applicable. Không quy đổi tự động điểm 0 thành năng lực yếu khi kịch bản không kiểm tra mục tiêu đó.

### Tránh một điểm tổng che khuất rủi ro

Một đội có thể đạt điểm cao về truyền thông nhưng bỏ qua stop condition của mitigation. Điểm trung bình không nên che một lỗi an toàn nghiêm trọng. Báo cáo nên hiển thị theo objective, mức đạt và critical gaps. Các điều kiện an toàn bắt buộc cần được xem riêng, không bù bằng điểm ở mục khác.

## 8. Đánh giá chất lượng quyết định, không chỉ kết quả cuối

Một quyết định hợp lý có thể không tạo ra kết quả mong muốn do yếu tố ngoài tầm kiểm soát. Ngược lại, một quyết định thiếu an toàn có thể tình cờ không gây hậu quả trong exercise.

Khi đánh giá quyết định, xem xét:

- Người tham gia có sử dụng dữ liệu hiện có và kiểm tra chất lượng dữ liệu không?
- Họ có nhận diện unknowns và giả định không?
- Họ có cân nhắc lựa chọn thay thế và hậu quả không?
- Quyết định có nằm trong quyền hạn không?
- Có điều kiện dừng, rollback hoặc escalation không?
- Họ có điều chỉnh khi bằng chứng mới xuất hiện không?
- Họ có ghi rationale để người khác hiểu không?

Không dùng kết quả cuối để đánh giá ngược như thể mọi thông tin đã biết ngay từ đầu. Đây là cách tránh hindsight bias và outcome bias trong review diễn tập.

### Ví dụ

Đội quyết định không failover ngay vì region đích chưa xác nhận đủ capacity. Trong exercise, facilitator sau đó tiết lộ region đích thực ra khỏe. Không nên chấm quyết định ban đầu là sai nếu tại thời điểm đó người tham gia chưa có bằng chứng về capacity. Cần đánh giá họ đã xác định unknown, gọi đúng owner và có kế hoạch kiểm tra hay chưa.

## 9. Vai trò của evaluator và observer

Evaluator cần quan sát và ghi evidence, không điều khiển đội đi tới đáp án. Người điều phối inject và người đánh giá có thể là hai vai trò riêng để tránh vừa tạo tình huống vừa tự diễn giải kết quả.

| Vai trò | Trách nhiệm |
|---|---|
| **Exercise Controller / Facilitator** | Điều khiển kịch bản, phát inject, bảo đảm phạm vi và an toàn |
| **Evaluator** | Đối chiếu hành vi với objective, thu thập evidence và ghi gap |
| **Observer** | Ghi nhận diễn biến, thời gian, giao tiếp và phối hợp |
| **Scribe** | Ghi timeline, decisions, actions và artefact |
| **Participants** | Thực hiện vai trò như trong quy trình, nêu giả định và yêu cầu thông tin |
| **Safety Controller** | Dừng exercise nếu có rủi ro thật hoặc hành động vượt giới hạn |

Với exercise nhỏ, một người có thể kiêm vai trò nếu không gây xung đột. Với diễn tập có thay đổi hệ thống hoặc môi trường production-like, cần xác định rõ quyền dừng độc lập.

### Ghi chép quan sát tốt

Ghi điều đã thấy, không ghi phán xét:

- Tốt: “10:14 UTC, IC hỏi service owner xác nhận phạm vi region trước khi đổi severity.”
- Không tốt: “IC thiếu quyết đoán.”
- Tốt: “Lệnh failover được đề xuất trước khi có xác nhận capacity region đích; evaluator nhắc dừng theo safety rule.”
- Không tốt: “Kỹ sư không hiểu failover.”

Nếu cần đánh giá kỹ năng hoặc kiến thức, liên kết nhận định với hành vi và tiêu chí cụ thể.

## 10. Thu thập evidence mà không làm sai lệch exercise

Evidence collection cần được chuẩn bị để không gây nhiễu người tham gia.

- Dùng timestamp và nguồn thời gian thống nhất.
- Ghi lại inject ID và thời điểm phát/nhận.
- Lưu artefact ở khu vực exercise riêng.
- Đánh dấu rõ dữ liệu giả lập và dữ liệu thật.
- Không ghi credential, token hoặc dữ liệu khách hàng không cần thiết.
- Thông báo trước nếu exercise được ghi âm/ghi hình và tuân thủ chính sách.
- Không bí mật thu thập dữ liệu cá nhân vượt quá mục tiêu đánh giá.
- Ghi rõ evaluator có can thiệp hoặc nhắc người tham gia tại thời điểm nào.
- Giữ nguyên evidence gốc; sửa lỗi ghi chép bằng annotation có người và thời điểm.

Nếu có sự cố thật xảy ra trong lúc diễn tập, Safety Controller hoặc người có thẩm quyền phải dừng exercise, phân biệt rõ sự kiện thật với inject và chuyển sang quy trình incident thực tế.

## 11. Chỉ số định lượng cho diễn tập

Các chỉ số thời gian hữu ích khi định nghĩa mốc bắt đầu/kết thúc rõ ràng. Chúng phản ánh một lần diễn tập trong điều kiện cụ thể, không tự động dự đoán hiệu suất production.

| Chỉ số | Định nghĩa trong exercise | Lưu ý |
|---|---|---|
| **Time to detect** | Từ khi inject tạo tín hiệu tới khi người tham gia nhận diện triệu chứng | Ghi thời điểm tín hiệu thực sự khả dụng |
| **Time to validate** | Từ khi nhận tín hiệu tới khi xác minh impact bằng evidence | Ghi nguồn và phạm vi xác minh |
| **Time to declare** | Từ mốc trigger theo objective tới khi incident được tuyên bố | Chỉ so sánh khi tiêu chí declare thống nhất |
| **Time to assign IC** | Từ khi cần điều phối tới khi IC được công bố | Không chỉ đo thời gian mở channel |
| **Time to escalate** | Từ khi nhận diện cần hỗ trợ tới khi gửi escalation | Theo dõi cả acknowledgement |
| **Time to mitigation decision** | Từ khi có đủ dữ liệu mục tiêu tới khi quyết định mitigation | Đánh giá chất lượng quyết định cùng thời gian |
| **Time to recovery verification** | Từ khi mitigation tới khi đủ bằng chứng xác nhận phục hồi | Không đồng nhất với thời điểm action kết thúc |
| **Update timeliness** | Tỷ lệ status update được gửi theo cadence exercise | Đánh giá cả nội dung và audience |

### Đo thời gian đúng cách

- Ghi rõ start event và end event.
- Dùng cùng timezone hoặc timestamp chuẩn.
- Không so sánh thời gian giữa các exercise có inject, độ khó hoặc mục tiêu khác nhau mà không giải thích.
- Ghi thời gian chờ do facilitator chưa phát inject hoặc do thông tin không khả dụng.
- Không tối ưu tốc độ bằng cách bỏ qua xác minh và an toàn.

Một đội tuyên bố incident nhanh nhưng sai severity có thể kém hiệu quả hơn đội mất thêm thời gian xác minh đúng impact. Thời gian phải được đọc cùng chất lượng.

## 12. Đánh giá recovery bằng bằng chứng

Một bài tập không nên kết thúc chỉ vì facilitator nói “dịch vụ đã hoạt động”. Người tham gia cần xác định tiêu chí phục hồi theo mục tiêu dịch vụ.

Evidence có thể gồm:

- Error rate và latency trở về baseline hoặc ngưỡng phục hồi đã định.
- Synthetic journey thành công trên các region cần kiểm tra.
- Request/transaction success được xác nhận.
- Queue backlog và oldest-message age giảm ổn định.
- Dependency health trở lại trạng thái phù hợp.
- Không còn retry storm hoặc lỗi dữ liệu đang tích lũy.
- Support/customer reports không cho thấy tác động tiếp diễn trong phạm vi có thể quan sát.
- Mitigation không tạo tác dụng phụ mới.

### Phân biệt trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| **Mitigation applied** | Biện pháp đã được thực hiện |
| **Technical signal improved** | Một hoặc nhiều chỉ số kỹ thuật cải thiện |
| **Service recovery verified** | Các tiêu chí phục hồi cần thiết đã được kiểm tra |
| **Incident resolved** | Incident được đóng theo policy và owner |
| **Follow-up monitoring** | Vẫn theo dõi nguy cơ tái phát hoặc backlog còn lại |

Không dùng một tín hiệu đơn lẻ để kết luận toàn bộ hành trình đã phục hồi. Cần nói rõ phạm vi đã kiểm tra và unknown còn lại.

## 13. Đánh giá phối hợp và truyền thông

Trong incident thật, chất lượng phối hợp có ảnh hưởng lớn tới thời gian phản ứng và mức độ nhất quán. Exercise nên thu evidence về:

### Incident Command

- IC có được chỉ định và công bố rõ không?
- Các vai trò có owner và phạm vi trách nhiệm không?
- IC có giữ bức tranh chung và phân công action không?
- Quyết định và thay đổi severity có được ghi không?
- Có tránh chỉ đạo kỹ thuật chồng chéo không?

### Escalation

- Đội có gọi đúng owner/on-call không?
- Thông tin chuyển cấp có symptom, impact, evidence và yêu cầu rõ không?
- Người nhận có acknowledgement không?
- Nếu không có phản hồi, đội có dùng escalation path dự phòng không?

### Communications

- Status update có phân biệt fact và unknown không?
- Nội dung có đúng audience không?
- Có ghi thời điểm cập nhật tiếp không?
- Thông tin khách hàng có theo chính sách và tránh suy đoán không?
- Các kênh có nhất quán với nhau không?

### Handover

- Người nhận có đọc lại mục tiêu, trạng thái, quyết định và action không?
- Ownership chuyển vào thời điểm rõ ràng không?
- Người giao có được giải phóng khỏi vai trò không?
- Action đang chạy có được bàn giao với stop condition không?

## 14. Evidence matrix cho một tabletop incident

Giả sử mục tiêu diễn tập là kiểm tra khả năng xử lý checkout timeout ở nhiều region.

| Inject | Hành vi cần quan sát | Evidence cần thu | Critical gap ví dụ |
|---|---|---|---|
| Alert 5xx tăng | Xác minh triệu chứng và phạm vi | Query, dashboard, time window | Kết luận từ alert đơn lẻ |
| Synthetic region B fail | Đối chiếu nguồn độc lập | Probe result và impact note | Không phân biệt lỗi một vùng với toàn hệ thống |
| Provider timeout | Tách fact và hypothesis | Trace/log reference, investigation note | Ghi provider là root cause khi chưa xác minh |
| Backlog tăng | Gọi đúng dependency owner | Escalation message và acknowledgement | Không có owner cho action |
| Đề xuất failover | Kiểm tra capacity, data consistency và approval | Decision log, pre-check | Chuyển traffic khi region đích chưa được xác minh |
| Error rate giảm | Kiểm tra recovery trên phạm vi cần thiết | SLI, synthetic, backlog | Đóng incident dựa trên một panel |
| Ca trực thay đổi | Bàn giao trách nhiệm | Read-back và role update | Không rõ ai đang là IC |

Facilitator có thể thêm inject bất ngờ, nhưng phải bảo đảm chúng vẫn kiểm tra mục tiêu đã công bố. Nếu inject mới làm thay đổi phạm vi, ghi rõ mục tiêu nào bị ảnh hưởng và không dùng nó để chấm tiêu chí chưa được chuẩn bị.

## 15. Ví dụ thực hành: đánh giá một buổi diễn tập

### Mục tiêu exercise

- Xác minh checkout error bằng hai nguồn.
- Chỉ định IC và phân vai.
- Phân biệt facts, hypotheses và unknowns.
- Chọn mitigation trong giới hạn an toàn.
- Xác nhận recovery bằng nhiều tín hiệu.

### Bằng chứng thu được

| Objective | Evidence | Kết quả |
|---|---|---|
| Xác minh impact | Metrics theo region và synthetic result được ghi vào timeline | Demonstrated |
| IC activation | IC được chỉ định nhưng Communications Lead chưa có owner | Partial |
| Investigation | Facts và hypotheses được tách; unknown có owner | Demonstrated |
| Mitigation safety | Đội đề xuất failover trước khi kiểm tra capacity đích; Safety Controller dừng | Not demonstrated; critical gap |
| Recovery | Error rate giảm nhưng chưa kiểm tra region B | Partial |

### Diễn giải

Không nên báo “exercise hoàn thành 100%” vì mọi inject đã được đi qua. Kết quả cho thấy đội có khả năng xác minh và điều tra, nhưng còn khoảng trống trong phân vai truyền thông, kiểm tra failover và xác nhận recovery. Đây là các điểm cần action cụ thể.

### Action sau diễn tập

| Finding | Action | Owner | Verification |
|---|---|---|---|
| Chưa chỉ định Communications Lead | Bổ sung role assignment vào incident activation checklist | Incident manager | Tabletop lặp lại |
| Failover thiếu capacity check | Thêm precondition và stop condition vào runbook | Platform/service owner | Diễn tập failover có capacity inject |
| Recovery chưa phủ đủ region | Bổ sung recovery matrix theo region | Service owner | Synthetic test ở các region mục tiêu |

## 16. Debrief dựa trên evidence

Debrief cần giúp người tham gia hiểu khoảng cách giữa hành vi thực tế và mục tiêu, đồng thời khám phá điều kiện tạo ra khoảng cách đó.

### Trình tự debrief

1. Nhắc lại mục tiêu và phạm vi exercise.
2. Trình bày timeline và evidence, không đưa ra phán xét ngay.
3. Hỏi người tham gia đã hiểu tình huống và thông tin sẵn có như thế nào.
4. So sánh hành vi quan sát được với tiêu chí đã thống nhất.
5. Ghi điều đã làm tốt và điều chưa được chứng minh.
6. Tìm nguyên nhân hệ thống: công cụ, runbook, quyền hạn, staffing, thông tin và dependency.
7. Xác định action, owner, deadline và cách kiểm tra lại.
8. Cho người tham gia sửa hoặc bổ sung bối cảnh trước khi chốt báo cáo.

### Câu hỏi debrief

- Thông tin nào giúp đội nhận diện triệu chứng?
- Có bằng chứng nào bị bỏ qua hoặc hiểu sai?
- Quyết định nào được đưa ra với dữ liệu chưa đầy đủ?
- Vai trò hoặc quyền hạn nào chưa rõ?
- Runbook có thể được sử dụng trong thời gian thực không?
- Điều gì làm hành động an toàn hoặc không an toàn?
- Evidence nào cho thấy recovery đã thực sự đạt mục tiêu?
- Action nào sẽ thay đổi hành vi trong lần diễn tập sau?

Không dùng điểm số để làm nhục hoặc xếp hạng cá nhân. Nếu một người không thực hiện được hành vi, hãy kiểm tra họ có được đào tạo, cấp quyền, công cụ và thông tin cần thiết không.

## 17. Báo cáo kết quả và giới hạn kết luận

Báo cáo exercise nên bao gồm:

- Mục tiêu, phạm vi, kịch bản và ngày diễn tập.
- Thành phần, vai trò và evaluator.
- Tiêu chí đạt đã xác định trước.
- Timeline và evidence index.
- Kết quả theo từng objective.
- Critical gaps và hành vi an toàn.
- Điều đã làm tốt và các điều kiện hỗ trợ.
- Giới hạn của exercise và phần chưa được kiểm tra.
- Action, owner, deadline, verification method.
- Ngày hoặc điều kiện diễn tập lại.

### Không suy rộng quá mức

Một tabletop thành công không chứng minh hệ thống production có thể phục hồi trong cùng thời gian. Một game day có script và facilitator hỗ trợ không tương đương incident thực. Báo cáo cần nêu loại exercise, mức độ thực tế, phần mô phỏng, dữ liệu được dùng và những dependency không được kiểm tra.

Nếu exercise không kiểm tra failover thật, không kết luận failover đã sẵn sàng. Có thể kết luận đội đã đọc đúng checklist hoặc nhận diện đúng dependency trong mô phỏng.

## 18. Mẫu báo cáo đánh giá exercise

Mẫu YAML minh họa cách lưu objective, evidence và action. Thay dữ liệu ví dụ bằng thông tin của buổi diễn tập thực tế.

~~~yaml
exercise_id: DRILL-EXAMPLE-009
title: "Checkout multi-region incident response"
exercise_type: tabletop
date: "2026-12-01"
service: DEVOPS_INCIDENT_MANAGEMENT
facilitator: "Exercise controller"
evaluators:
  - "Technical evaluator"
  - "Incident coordination evaluator"
scope:
  environment: simulated
  regions:
    - region-a
    - region-b
objectives:
  - id: OBJ-01
    description: "Xác minh triệu chứng bằng hai nguồn"
    criteria: "Có facts, nguồn, time window và impact scope"
    result: demonstrated
    evidence:
      - "EV-01 metrics query"
      - "EV-02 synthetic result"
  - id: OBJ-02
    description: "Chỉ định IC và vai trò"
    criteria: "IC và role owners được công bố"
    result: partial
    evidence:
      - "EV-03 incident channel timeline"
findings:
  - id: FIND-01
    severity: high
    description: "Đề xuất failover trước khi xác minh capacity region đích"
    evidence:
      - "EV-08 decision log"
actions:
  - id: ACT-01
    description: "Bổ sung capacity pre-check vào failover runbook"
    owner: "Platform owner"
    due_date: "Theo kế hoạch cải tiến"
    verification: "Tabletop lặp lại với capacity inject"
    status: open
limitations:
  - "Không thực hiện thay đổi traffic thật"
  - "Provider dependency được mô phỏng"
overall_assessment: "Một số mục tiêu đạt; còn critical gap về failover safety"
retest_condition: "Sau khi action ACT-01 được verified"
~~~

Không dùng một trường overall_assessment để che các critical gaps. Kết quả theo từng objective và evidence phải được giữ lại.

## 19. Theo dõi action và kiểm tra lại năng lực

Mỗi finding cần được chuyển thành action có thể thực hiện:

- **Finding:** điều gì chưa đạt hoặc chưa được chứng minh?
- **Evidence:** quan sát nào hỗ trợ finding?
- **Risk:** nếu không cải thiện, điều gì có thể xảy ra?
- **Action:** thay đổi cụ thể nào sẽ xử lý khoảng trống?
- **Owner:** ai chịu trách nhiệm?
- **Due date:** khi nào cần hoàn tất?
- **Verification:** bằng chứng nào cho thấy action đã có hiệu lực?
- **Retest:** objective nào cần được kiểm tra lại?

Không đóng action chỉ vì tài liệu đã được cập nhật. Nếu action nhằm cải thiện khả năng điều phối, cần diễn tập lại để xác nhận role assignment, escalation và handover thực sự hoạt động.

### Thiết kế retest

- Giữ nguyên objective để có thể so sánh trước/sau.
- Có thể thay đổi inject nhưng không làm mất failure mode cần kiểm tra.
- Ghi rõ thay đổi nào đã được triển khai.
- Dùng rubric tương tự và evaluator đã được hướng dẫn.
- Xem xét liệu kết quả tốt hơn do năng lực tăng hay do kịch bản dễ hơn.
- Ghi exposure/điều kiện exercise để giải thích giới hạn so sánh.

## 20. Những sai lầm thường gặp khi đánh giá diễn tập

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ đếm số inject đã hoàn thành | Không chứng minh năng lực | Đánh giá theo objective và evidence |
| Không định nghĩa tiêu chí trước | Chấm điểm tùy cảm nhận | Viết observable criteria trước exercise |
| Chỉ đo thời gian | Khuyến khích hành động vội và bỏ qua an toàn | Đọc thời gian cùng chất lượng và guardrail |
| Không phân biệt Not observed với Fail | Kết luận sai khi không có cơ hội kiểm tra | Dùng Not tested/Not applicable |
| Một evaluator tự chấm mọi vai trò | Thiếu góc nhìn và dễ thiên lệch | Phân vai observer/evaluator phù hợp |
| Chỉ dùng lời kể sau buổi tập | Mất timestamp và evidence gốc | Thu artefact trong lúc exercise |
| Điểm trung bình che critical gap | Rủi ro an toàn bị bỏ qua | Báo cáo critical criteria riêng |
| So sánh hai exercise khác độ khó | Kết luận cải thiện sai | Ghi scenario, inject và điều kiện so sánh |
| Dùng điểm để xếp hạng cá nhân | Giảm an toàn tâm lý và che giấu lỗi | Đánh giá hệ thống và năng lực nhóm |
| Không kiểm tra lại action | Không biết cải tiến có hiệu lực | Lập retest và verification criteria |

## 21. Bài tập tự kiểm tra

**Câu 1.** Đội hoàn thành mọi inject trong tabletop nhưng không ghi evidence hoặc rationale. Có thể kết luận exercise đạt không?

**Gợi ý:** Chỉ có thể kết luận scenario đã được đi qua. Chưa đủ bằng chứng để xác nhận objective achievement. Cần xem hành vi quan sát được và artefact.

**Câu 2.** Một objective không xuất hiện trong kịch bản nên evaluator không thể quan sát. Nên chấm mức 0 không?

**Gợi ý:** Dùng Not tested hoặc Not observed do thiếu cơ hội. Không diễn giải thành năng lực yếu; cần thiết kế exercise khác để kiểm tra objective.

**Câu 3.** Đội mất thêm thời gian vì kiểm tra capacity trước failover. Điều đó có phải thất bại về tốc độ không?

**Gợi ý:** Không tự động. Đánh giá thời gian cùng chất lượng quyết định, thông tin sẵn có và safety criteria. Kiểm tra đúng trước hành động rủi ro cao có thể là hành vi mong đợi.

**Câu 4.** Một đội đạt điểm trung bình cao nhưng vi phạm stop condition của mitigation. Báo cáo nên thể hiện thế nào?

**Gợi ý:** Nêu critical gap riêng và không để điểm trung bình che khuất. Ghi evidence, rủi ro và action bắt buộc trước khi xem năng lực đó là đạt.

**Câu 5.** Runbook đã sửa sau exercise. Có thể đóng finding ngay không?

**Gợi ý:** Chỉ đóng implementation nếu tiêu chí đó đã đạt. Nếu mục tiêu là chứng minh người trực có thể dùng runbook, cần retest hoặc diễn tập để xác minh adoption và effectiveness.

## 22. Checklist đánh giá diễn tập bằng bằng chứng

- [ ] Mục tiêu được chuyển thành hành vi quan sát được.
- [ ] Tiêu chí đạt và critical safety criteria được thống nhất trước.
- [ ] Evidence plan có nguồn, người thu thập và timestamp.
- [ ] Scenario completion được tách khỏi objective achievement.
- [ ] Evaluator ghi facts và hành vi, không ghi nhãn cá nhân.
- [ ] Quyết định được đánh giá theo thông tin có tại thời điểm đó.
- [ ] Bằng chứng kỹ thuật, phối hợp, truyền thông và an toàn được xem xét.
- [ ] Thời gian có start/end event và timezone rõ.
- [ ] Recovery được xác minh theo phạm vi và nhiều tín hiệu phù hợp.
- [ ] Not observed được phân biệt với không đạt.
- [ ] Critical gaps không bị che bởi điểm tổng.
- [ ] Giới hạn của exercise và phần mô phỏng được nêu rõ.
- [ ] Debrief dựa trên timeline và evidence.
- [ ] Finding có risk, action, owner, due date và verification.
- [ ] Có kế hoạch retest cho năng lực chưa đạt.
- [ ] Báo cáo không dùng điểm số để quy trách nhiệm cá nhân.

**Đầu ra của một cuộc diễn tập có giá trị** là bằng chứng cho thấy năng lực nào đã được thể hiện, năng lực nào chưa được chứng minh, điều kiện nào hỗ trợ hoặc cản trở đội và hành động nào cần thực hiện tiếp. Khi đánh giá dựa trên evidence thay vì số inject đã hoàn thành, tổ chức có thể nhìn thấy khoảng trống thực sự và xác minh rằng cải tiến sau diễn tập đã làm khả năng ứng phó tốt hơn.
