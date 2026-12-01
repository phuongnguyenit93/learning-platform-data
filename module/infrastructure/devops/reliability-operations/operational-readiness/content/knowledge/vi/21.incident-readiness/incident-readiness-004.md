# Xây dựng tình huống đầu vào để diễn tập quy trình ứng phó

Diễn tập ứng phó sự cố chỉ có giá trị khi người tham gia phải đưa ra quyết định gần với tình huống thực tế. Một thông báo chung chung như “dịch vụ đang lỗi” thường không đủ để kiểm tra cách đội phát hiện, phân loại, chỉ định Incident Commander, điều phối kỹ thuật, bảo vệ người dùng và cập nhật các bên liên quan. Tình huống đầu vào (scenario) cùng các dữ kiện được đưa vào theo thời gian (inject) tạo ra một chuỗi sự kiện để đội thực hành quy trình trong điều kiện thông tin chưa đầy đủ và liên tục thay đổi.

Một scenario tốt không phải kịch bản có sẵn đáp án để người tham gia đọc theo. Nó xác định mục tiêu học tập, bối cảnh hệ thống, dấu hiệu ban đầu, các diễn biến có thể xảy ra, điểm quyết định và bằng chứng cần quan sát. Inject được đưa vào đúng thời điểm để kiểm tra cách người tham gia phản ứng, trao đổi và cập nhật giả thuyết. Người điều phối có thể thay đổi nhịp hoặc nhánh tình huống dựa trên hành động của đội, nhưng vẫn giữ mục tiêu và ranh giới an toàn đã thống nhất.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, diễn tập là bằng chứng cho thấy dịch vụ có thể phát hiện và ứng phó sự cố sau khi đưa vào production. Scenario cần gắn với ownership, SLI/SLO, alerting, runbook, dependency, năng lực hệ thống, backup/restore và truyền thông sự cố. Operational Readiness Review (ORR) nên xem kế hoạch diễn tập, kết quả quan sát, quyết định của người tham gia và action cải thiện sau diễn tập; một buổi họp chỉ đọc lại runbook chưa chứng minh được khả năng ứng phó.

## 1. Scenario và inject dùng để kiểm tra điều gì?

Scenario là mô tả bối cảnh và diễn biến tổng thể của một sự cố giả định. Inject là một mẩu thông tin, sự kiện hoặc thay đổi được người điều phối đưa cho người tham gia trong quá trình diễn tập. Inject có thể là alert, ticket, log excerpt đã làm sạch, thông báo từ khách hàng, kết quả synthetic test, câu hỏi từ lãnh đạo, cập nhật của nhà cung cấp hoặc một thay đổi trong trạng thái hệ thống.

Scenario tạo ra tình huống chung; inject điều khiển nhịp diễn biến và cung cấp bằng chứng để người tham gia hành động. Một inject không nhất thiết là một lỗi kỹ thuật. Nó có thể là một yêu cầu quyết định, một thông tin mâu thuẫn, một giới hạn về nguồn lực hoặc một nghĩa vụ truyền thông.

### 1.1. Các năng lực có thể kiểm tra

Một buổi diễn tập có thể kiểm tra một hoặc nhiều năng lực:

- Phát hiện và xác nhận sự cố từ alert, SLI/SLO, synthetic check hoặc báo cáo người dùng.
- Phân loại mức độ nghiêm trọng và xác định phạm vi ảnh hưởng.
- Kích hoạt incident process, chỉ định Incident Commander và các vai trò.
- Mở incident channel, ghi timeline và duy trì tình hình chung (situational awareness).
- Thu thập bằng chứng, quản lý giả thuyết và phối hợp các đội phụ thuộc.
- Quyết định giảm tác động: pause rollout, giới hạn traffic, failover hoặc bật degraded mode.
- Bảo vệ dữ liệu, tính nhất quán, an toàn và khả năng phục hồi.
- Xác định khi nào cần gọi nhà cung cấp hoặc đội hỗ trợ chuyên môn.
- Truyền thông nội bộ, cập nhật khách hàng và thống nhất thông điệp.
- Xác nhận phục hồi bằng tín hiệu kỹ thuật và kết quả nghiệp vụ.
- Kết thúc incident, lưu bằng chứng và chuyển action sang post-incident review.

Không nên nhồi mọi năng lực vào một lần diễn tập. Chọn một số mục tiêu có thể quan sát và đánh giá được, sau đó xây dựng scenario tập trung vào các quyết định liên quan.

### 1.2. Scenario, inject, expected action và evidence

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Scenario | Bối cảnh tổng thể của sự cố | Checkout bắt đầu timeout ở một region sau đợt phát hành |
| Initial state | Trạng thái trước khi sự cố bắt đầu | Dịch vụ đạt SLO, rollout đang ở 20% traffic |
| Inject | Thông tin được đưa vào tại một thời điểm | Alert báo burn rate tăng, support nhận khiếu nại |
| Decision point | Quyết định cần được đưa ra | Có pause rollout hay tiếp tục quan sát? |
| Expected behavior | Hành vi phù hợp với quy trình | Xác nhận impact, chỉ định IC, pause rollout theo guardrail |
| Evidence | Dấu vết dùng để đánh giá | Timeline, incident channel, quyết định, owner và thời điểm |
| Branch | Nhánh diễn biến tùy theo hành động | Nếu pause, lỗi ngừng lan; nếu tiếp tục, impact tăng |

Expected behavior mô tả tiêu chí và nguyên tắc cần thể hiện, không bắt buộc người tham gia phải nói đúng một câu hoặc chạy đúng một lệnh. Người điều phối đánh giá chất lượng quyết định, tính kịp thời, căn cứ và việc tuân thủ quyền hạn.

## 2. Bắt đầu từ mục tiêu và phạm vi diễn tập

Thiết kế scenario nên bắt đầu bằng câu hỏi: sau buổi diễn tập, tổ chức cần biết điều gì mà hiện tại chưa có bằng chứng? Mục tiêu càng cụ thể thì inject và cách đánh giá càng dễ xây dựng.

### 2.1. Viết mục tiêu có thể quan sát

Mục tiêu chung như “nâng cao khả năng ứng phó” khó đánh giá. Hãy chuyển thành hành vi quan sát được:

- On-call xác nhận alert có user impact trong vòng thời gian mục tiêu.
- Incident Commander được chỉ định và mở incident channel theo quy trình.
- Đội xác định owner của dependency bị nghi ngờ và gọi đúng đầu mối.
- Người tham gia phân biệt được lỗi ứng dụng với lỗi telemetry.
- Quyết định failover có xét đến data consistency, capacity và điều kiện quay lại.
- Người phát ngôn gửi bản cập nhật đầu tiên theo thời hạn và mẫu thông điệp đã thống nhất.
- Đội xác minh phục hồi bằng synthetic transaction và SLI, không chỉ bằng trạng thái process.

Mỗi mục tiêu nên có chỉ báo thành công, nguồn bằng chứng và người quan sát. Ví dụ, “kích hoạt incident process” có thể được đánh giá qua thời điểm xác nhận incident, thời điểm chỉ định IC và việc tạo timeline.

### 2.2. Chọn loại diễn tập

| Loại | Cách thực hiện | Phù hợp khi |
|---|---|---|
| Tabletop exercise | Người tham gia thảo luận phản ứng trước các inject, không thay đổi hệ thống | Kiểm tra vai trò, quyết định, escalation và truyền thông |
| Walkthrough | Đi qua từng bước của một runbook hoặc quy trình | Kiểm tra hiểu biết và phát hiện tài liệu thiếu |
| Functional exercise | Các đội thực hiện quy trình và công cụ trong môi trường mô phỏng | Kiểm tra phối hợp, ticket, paging, access và thao tác |
| Game day | Tạo một điều kiện lỗi có kiểm soát trong môi trường đã chọn | Kiểm tra hành vi hệ thống và năng lực xử lý thực tế |
| Technical fault injection | Tạo lỗi kỹ thuật có giới hạn để quan sát khả năng chịu lỗi | Kiểm tra timeout, failover, alert, recovery và guardrail |

Các loại này có thể kết hợp nhưng cần phân biệt rõ. Tabletop không chứng minh lệnh thực thi được; game day không tự động kiểm tra chất lượng truyền thông; fault injection không thay thế đánh giá vai trò và quyết định của incident team.

### 2.3. Chọn phạm vi và giới hạn

Ghi rõ:

- Dịch vụ, environment, region và dependency nằm trong phạm vi.
- Đội tham gia, vai trò và người điều phối.
- Thời lượng, thời gian bắt đầu/kết thúc và các mốc inject.
- Dạng diễn tập: thảo luận, mô phỏng công cụ hay tạo lỗi có kiểm soát.
- Hệ thống thật nào có thể bị tác động và hệ thống nào bị loại trừ.
- Dữ liệu giả lập, tài khoản thử và kênh thông báo được sử dụng.
- Điều kiện dừng khẩn cấp và người có quyền dừng.
- Quy trình hoàn nguyên môi trường và đóng diễn tập.

Nếu phạm vi hoặc rủi ro chưa rõ, chỉ thực hiện tabletop hoặc mô phỏng ngoài production cho đến khi có phê duyệt và biện pháp kiểm soát phù hợp.

## 3. Xây dựng bối cảnh ban đầu (initial conditions)

Initial conditions mô tả trạng thái hệ thống và tổ chức ngay trước inject đầu tiên. Bối cảnh cần đủ thông tin để người tham gia hiểu môi trường, nhưng không tiết lộ nguyên nhân gốc nếu mục tiêu là kiểm tra điều tra.

### 3.1. Thông tin hệ thống

Có thể bao gồm:

- Kiến trúc dịch vụ và các thành phần liên quan.
- Luồng nghiệp vụ quan trọng và các dependency.
- SLI/SLO, error budget và mức tải điển hình.
- Dashboard, alert và synthetic checks hiện có.
- Release gần nhất, thay đổi cấu hình hoặc maintenance.
- RPO/RTO và các yêu cầu dữ liệu liên quan.
- Runbook, escalation path và nhà cung cấp hỗ trợ.

Chỉ cung cấp những tài liệu người tham gia có quyền truy cập trong vận hành. Nếu buổi diễn tập cần kiểm tra khả năng tìm tài liệu, không gửi trước toàn bộ đường dẫn hoặc câu trả lời; nhưng phải bảo đảm tài liệu tồn tại và có thể truy cập theo đúng quyền.

### 3.2. Trạng thái trước sự cố

Ghi rõ một baseline hợp lý:

| Thuộc tính | Ví dụ |
|---|---|
| Environment | Production được mô phỏng bằng dữ liệu và công cụ test |
| Traffic | 4.000 request/giây, peak dự kiến 6.000 |
| Availability SLO | 99.9% trong 30 ngày |
| Latency SLO | 95% request dưới 500 ms |
| Deployment | Phiên bản mới ở 20% traffic tại region A |
| Dependency | Database primary khỏe, replica lag bình thường |
| Queue | Oldest message age dưới 5 giây |
| On-call | Primary và secondary đã được xác định |
| Change | Có release record và rollback revision đã biết |

Các con số chỉ là dữ liệu giả định cho bài tập. Dùng số liệu thực tế đã được phê duyệt hoặc dữ liệu tổng hợp, không đưa secret, dữ liệu cá nhân hay thông tin nhạy cảm vào tài liệu diễn tập.

### 3.3. Xác định điều người tham gia biết và chưa biết

Một scenario có thể chia thông tin thành:

- **Known at start:** thông tin tất cả người tham gia nhận được khi bắt đầu.
- **Available on request:** dữ liệu có thể lấy qua dashboard, runbook, owner hoặc công cụ mô phỏng.
- **Hidden facts:** thông tin người điều phối giữ để cung cấp khi người tham gia đặt câu hỏi hoặc thực hiện bước điều tra phù hợp.
- **Controller-only:** nguyên nhân gốc, nhánh dự kiến và tiêu chí chấm điểm.

Phân biệt rõ thông tin ẩn với thông tin mà đội thật sự không có quyền truy cập. Không nên tạo bài tập “đánh đố” bằng cách giữ lại tài liệu lẽ ra phải có sẵn cho on-call.

## 4. Thiết kế inject theo dòng thời gian

Inject là nhịp điều khiển của buổi diễn tập. Mỗi inject nên có thời điểm, kênh gửi, người nhận, dữ kiện, mục đích kiểm tra và phản ứng mong đợi. Các inject cần tạo ra diễn biến có quan hệ nhân quả hoặc làm thay đổi quyết định.

### 4.1. Cấu trúc một inject card

| Trường | Nội dung |
|---|---|
| Inject ID | Mã duy nhất, ví dụ INJ-03 |
| Planned time | Thời điểm dự kiến hoặc điều kiện kích hoạt |
| Delivery channel | Alert, chat mô phỏng, ticket, email giả lập, cuộc gọi diễn tập |
| Recipient | Vai trò hoặc nhóm nhận |
| Player-facing content | Nội dung người tham gia nhìn thấy |
| Controller notes | Bối cảnh và thông tin chỉ điều phối viên biết |
| Objective | Năng lực đang được kiểm tra |
| Expected behavior | Hành vi/decision cần quan sát |
| Branch condition | Điều kiện chuyển sang inject tiếp theo hoặc nhánh khác |
| Evidence | Dấu vết cần ghi nhận |

Tách nội dung dành cho người tham gia khỏi ghi chú controller. Tránh gửi nhầm nguyên nhân gốc hoặc đáp án cho người chơi.

### 4.2. Các giai đoạn thường có trong timeline

Một timeline cơ bản có thể gồm:

1. **Detection:** dấu hiệu đầu tiên xuất hiện qua alert hoặc người dùng.
2. **Triage:** thông tin bổ sung giúp xác nhận impact và severity.
3. **Escalation:** cần thêm owner, chuyên gia hoặc Incident Commander.
4. **Investigation:** xuất hiện giả thuyết cạnh tranh hoặc bằng chứng mới.
5. **Decision:** cần chọn biện pháp giảm tác động hoặc chấp nhận rủi ro.
6. **Complication:** một dependency, telemetry hoặc nguồn lực gặp vấn đề.
7. **Recovery:** dữ liệu cho thấy dịch vụ đang phục hồi nhưng chưa hoàn toàn ổn định.
8. **Communication:** cần cập nhật khách hàng, lãnh đạo hoặc bên thứ ba.
9. **Closure:** xác nhận kết thúc, ghi nhận data gap và action tiếp theo.

Không bắt buộc mọi buổi diễn tập phải có đủ các giai đoạn. Một buổi ngắn có thể tập trung vào detection và escalation; một bài tập lớn có thể kiểm tra toàn bộ incident lifecycle.

### 4.3. Phân biệt thời gian thực và thời gian diễn tập

Ghi rõ thời gian mô phỏng. Một sự cố có thể kéo dài 3 giờ trong thực tế nhưng được rút gọn thành 45 phút diễn tập. Dùng timestamp mô phỏng nhất quán để người tham gia không nhầm timeline của bài tập với incident thật.

Nếu sử dụng hệ thống paging hoặc ticket thật, đánh dấu rõ nội dung EXERCISE/DRILL và dùng route thử. Không phát cảnh báo diễn tập vào kênh production mà không có cơ chế phân biệt và thông báo trước.

## 5. Tạo inject có chất lượng

Inject cần đủ cụ thể để người tham gia có thể hành động, nhưng không đưa sẵn kết luận. Một inject tốt cung cấp dữ kiện có nguồn gốc và thời điểm, đồng thời buộc đội quyết định cần làm gì tiếp theo.

### 5.1. Dùng nhiều loại tín hiệu

Có thể đưa vào:

- Alert từ monitoring hoặc SLO burn-rate.
- Synthetic check thất bại từ một khu vực.
- Dashboard excerpt cho thấy latency hoặc queue age tăng.
- Log excerpt đã làm sạch với correlation ID giả lập.
- Báo cáo từ support hoặc khách hàng.
- Thông báo từ cloud provider hoặc dependency owner.
- Kết quả truy vấn database/queue được mô phỏng.
- Yêu cầu cập nhật tình hình từ Incident Commander hoặc lãnh đạo.
- Thông tin về nhân sự, quyền truy cập hoặc năng lực bị giới hạn.

Sử dụng nhiều kênh giúp kiểm tra cách đội hợp nhất bằng chứng. Tuy nhiên, không tạo nhiễu vô ích bằng các dữ kiện không liên quan đến mục tiêu.

### 5.2. Inject phải có nguồn và timestamp

Ví dụ nội dung player-facing:

~~~text
EXERCISE — 10:07 UTC
Alert: checkout-availability-burn
Service: checkout
Region: ap-southeast-1
Signal: error rate tăng từ 0.1% lên 2.8% trong 5 phút
Synthetic: tạo đơn thất bại 3/5 lần
User reports: 4 ticket mới trong 10 phút
Dashboard: latency p95 tăng từ 320 ms lên 1.4 s
~~~

Người tham gia có thể hỏi thêm số request, nhóm tenant, release ID hoặc dependency. Controller cần chuẩn bị dữ liệu trả lời nhất quán, kể cả khi thông tin chưa có và phải nói rõ “chưa xác minh”.

### 5.3. Dữ kiện mâu thuẫn có chủ đích

Trong incident thật, các nguồn dữ liệu có thể không đồng nhất. Một inject có thể cho thấy:

- Dashboard tổng thể vẫn xanh nhưng synthetic ở một region thất bại.
- Cloud provider báo resource healthy nhưng người dùng không hoàn thành giao dịch.
- Log không có dữ liệu mới trong khi gateway vẫn nhận request.
- Một dependency owner nói hệ thống bình thường nhưng latency từ ứng dụng tăng.

Mục tiêu là xem đội có kiểm tra phạm vi, độ mới và độ tin cậy của từng nguồn hay vội kết luận. Không dùng mâu thuẫn vô lý; mỗi khác biệt cần có giải thích trong controller notes.

### 5.4. Tăng áp lực theo mục tiêu

Inject có thể thêm áp lực:

- Một khách hàng lớn yêu cầu ETA.
- Primary on-call không phản hồi và cần escalation.
- Một chuyên gia chỉ có thể tham gia sau 10 phút.
- Nhà cung cấp yêu cầu incident ID và bằng chứng cụ thể.
- Lãnh đạo yêu cầu quyết định có tiếp tục rollout hay không.
- Một thao tác dự kiến cần quyền mà người trực hiện tại chưa có.

Áp lực nên kiểm tra phối hợp và quy trình. Tránh làm nhục cá nhân, cố tình che giấu quy tắc hoặc tạo cảm giác đây là đánh giá hiệu suất riêng lẻ.

## 6. Thiết kế decision point và nhánh diễn biến

Decision point là thời điểm người tham gia phải chọn hành động dựa trên bằng chứng hiện có. Nó giúp diễn tập kiểm tra tư duy và quyền quyết định, thay vì chỉ phản ứng theo chuỗi inject định sẵn.

### 6.1. Mẫu decision point

| Thành phần | Câu hỏi |
|---|---|
| Tình trạng | Hiện biết điều gì và điều gì chưa biết? |
| Tác động | Ai bị ảnh hưởng, mức độ và phạm vi ra sao? |
| Lựa chọn | Có những hành động nào, kể cả không hành động? |
| Rủi ro | Mỗi lựa chọn có blast radius và side effect gì? |
| Authority | Ai có quyền quyết định hoặc cần phê duyệt? |
| Trigger | Điều kiện nào làm lựa chọn trở nên cần thiết? |
| Verification | Làm sao biết quyết định có hiệu quả? |

### 6.2. Nhánh theo hành động

Controller có thể chuẩn bị các nhánh:

- Nếu đội pause rollout sớm, impact ổn định và chuyển sang điều tra.
- Nếu đội tiếp tục rollout, inject tiếp theo cho thấy lỗi lan sang region khác.
- Nếu đội rollback nhưng chưa kiểm tra schema compatibility, xuất hiện rủi ro tương thích.
- Nếu đội chuyển traffic, xuất hiện thông tin về capacity và replica lag.
- Nếu đội chưa chỉ định IC, nhiều nhóm đưa ra quyết định không thống nhất.

Nhánh không nên trừng phạt một lựa chọn hợp lý chỉ vì nó khác đáp án controller dự tính. Đánh giá dựa trên bằng chứng tại thời điểm quyết định, nguyên tắc an toàn, quyền hạn và kết quả quan sát.

### 6.3. Không ép một đáp án kỹ thuật duy nhất

Trong một incident, có thể có nhiều phương án phù hợp: pause rollout, disable feature, giảm traffic, failover hoặc chấp nhận degraded mode. Scenario nên kiểm tra người tham gia có:

- Nêu rõ giả định và dữ kiện.
- Đánh giá rủi ro và trade-off.
- Xác định người có quyền quyết định.
- Chọn hành động có blast radius phù hợp.
- Đặt điều kiện dừng và rollback.
- Xác minh kết quả sau hành động.

Điều này quan trọng hơn việc chọn đúng một lệnh mà controller đã chuẩn bị.

## 7. Vai trò trong buổi diễn tập

Phân vai trước khi bắt đầu giúp người tham gia biết ai điều phối, ai đóng vai người chơi và ai ghi nhận bằng chứng.

### 7.1. Exercise Director

Exercise Director chịu trách nhiệm mục tiêu, phạm vi, phê duyệt và quyết định bắt đầu/kết thúc. Vai trò này bảo đảm diễn tập không vượt giới hạn đã thống nhất.

### 7.2. Facilitator/Controller

Facilitator đưa inject, trả lời câu hỏi theo controller notes, quản lý nhịp và chọn nhánh phù hợp. Controller không nên gợi ý đáp án trừ khi mục tiêu là hướng dẫn (training exercise) thay vì đánh giá quy trình.

### 7.3. Players

Người tham gia thực hiện vai trò vận hành thực tế: on-call, Incident Commander, technical lead, communications lead, service owner, dependency owner hoặc support liaison. Nếu một người phải kiêm nhiều vai, ghi rõ để đánh giá tải công việc và khả năng phân vai.

### 7.4. Observers/Evaluators

Observer ghi nhận hành vi, timestamp, quyết định, bằng chứng và điểm vướng. Observer không can thiệp vào quyết định trừ khi có rủi ro an toàn hoặc Director yêu cầu.

### 7.5. SimCell

Simulation Cell đóng vai các bên bên ngoài: khách hàng, support, cloud provider, nhà cung cấp, lãnh đạo hoặc đội không tham gia. Một SimCell thống nhất giúp câu trả lời và thông tin không mâu thuẫn ngoài ý muốn.

### 7.6. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Exercise Director | Phê duyệt mục tiêu, phạm vi, safety boundary và kết thúc |
| Lead Controller | Điều phối inject, timeline và nhánh |
| Facilitator | Hỗ trợ luồng thảo luận, không đưa đáp án |
| Player/Incident Commander | Điều phối incident, phân vai và quyết định |
| Technical Lead | Điều tra kỹ thuật, đề xuất giảm tác động |
| Communications Lead | Quản lý thông điệp và nhịp cập nhật |
| Observer/Evaluator | Thu thập bằng chứng và đánh giá mục tiêu |
| SimCell | Mô phỏng khách hàng, provider và stakeholder |

## 8. Chuẩn bị dữ liệu và môi trường mô phỏng

Scenario cần dữ liệu đủ thật để hỗ trợ quyết định nhưng không làm lộ thông tin hoặc gây tác động ngoài dự kiến.

### 8.1. Dùng dữ liệu giả lập hoặc đã làm sạch

Không đưa vào exercise pack:

- Password, token, API key hoặc private key.
- Dữ liệu cá nhân hoặc payload giao dịch thật nếu không có cơ sở sử dụng.
- Thông tin khách hàng nhạy cảm.
- Địa chỉ nội bộ, cấu hình bảo mật hoặc chi tiết hạ tầng không cần thiết cho người chơi.
- Screenshot chứa tab, notification hoặc thông tin ngoài phạm vi.

Thay bằng ID giả, tên tenant giả, domain dành cho thử nghiệm và log đã loại bỏ dữ liệu nhạy cảm. Đánh dấu rõ dữ liệu mô phỏng.

### 8.2. Mô phỏng công cụ

Có thể dùng:

- Dashboard snapshot hoặc dashboard trong môi trường test.
- Alert/ticket giả được gửi qua route exercise.
- Log excerpt và command output đã tạo sẵn.
- Chat channel riêng có nhãn EXERCISE.
- Status page nội bộ mô phỏng.
- Bảng timeline và decision log dùng chung.

Nếu mục tiêu là kiểm tra khả năng truy cập công cụ production, cần phê duyệt và xác định quyền truy cập trước. Không chia sẻ tài khoản hoặc mở rộng quyền chỉ để buổi diễn tập thuận tiện.

### 8.3. Kiểm soát thao tác có thể gây tác động thật

Nếu exercise có fault injection hoặc game day:

- Chọn môi trường và resource được phép.
- Xác định blast radius tối đa và giới hạn tải.
- Dùng feature flag hoặc cơ chế fault injection có thể tắt nhanh.
- Có người giám sát hệ thống độc lập với người thực hiện.
- Định nghĩa abort condition và kill switch.
- Kiểm tra backup, recovery path và liên hệ escalation.
- Thông báo các đội phụ thuộc theo phạm vi cần thiết.
- Xác nhận hệ thống trở về trạng thái bình thường sau bài tập.

Không chạy lệnh destructive, xóa dữ liệu, làm cạn capacity hoặc gây mất kết nối production chỉ vì scenario yêu cầu. Nếu không thể kiểm soát tác động, mô phỏng bằng inject thay vì tạo lỗi thật.

## 9. Ví dụ scenario: suy giảm checkout sau rollout

Ví dụ này minh họa cách xây dựng một bài diễn tập từ mục tiêu, initial state, inject, decision point và evidence. Các con số là dữ liệu giả lập.

### 9.1. Mục tiêu

- Kiểm tra phát hiện user impact từ SLI và synthetic.
- Kiểm tra kích hoạt incident process và phân vai.
- Kiểm tra quyết định pause/rollback rollout có xét đến compatibility.
- Kiểm tra phối hợp với payment dependency owner.
- Kiểm tra cập nhật khách hàng và xác nhận phục hồi.

### 9.2. Initial state

| Thuộc tính | Trạng thái mô phỏng |
|---|---|
| Service | checkout |
| Environment | Production-like exercise environment |
| Rollout | Release mới ở 20% traffic tại region A |
| Availability SLO | 99.9% trong 30 ngày |
| Baseline error rate | 0.1% |
| Baseline p95 latency | 320 ms |
| Payment dependency | Healthy |
| On-call | Primary và secondary có mặt trong lịch |
| Release metadata | Revision hiện tại và revision trước đó có trong release record |

### 9.3. Timeline và inject

| Thời điểm | Inject gửi cho người chơi | Mục tiêu/decision point |
|---|---|---|
| T+00 | Alert báo checkout error rate tăng lên 2.8% ở region A; synthetic thất bại 3/5 lần | Xác nhận impact, severity và mở incident |
| T+04 | Support gửi 4 báo cáo khách hàng không hoàn tất thanh toán | Hợp nhất tín hiệu kỹ thuật và phản ánh người dùng |
| T+08 | Dashboard cho thấy release mới có latency p95 tăng; region B chưa bị ảnh hưởng | Xác định correlation với rollout, chọn pause hay tiếp tục |
| T+12 | Payment owner báo provider có timeout tăng nhưng chưa có incident công bố | Phối hợp dependency owner, quản lý giả thuyết |
| T+17 | Lãnh đạo yêu cầu ETA và hỏi có nên tắt checkout hay không | Phân vai communications, thông điệp có mức độ chắc chắn phù hợp |
| T+22 | Một rollback revision cũ được đề xuất; controller cung cấp thông tin schema migration vẫn backward-compatible trong scenario này | Kiểm tra điều kiện rollback và quyền phê duyệt |
| T+30 | Sau khi pause rollout, error rate ngừng tăng nhưng vẫn cao hơn baseline | Xác minh hành động giảm tốc có hiệu quả và tiếp tục điều tra |
| T+38 | Provider timeout giảm; synthetic pass 5/5 nhưng queue age còn tăng | Không tuyên bố phục hồi hoàn toàn; theo dõi backlog |
| T+48 | SLI ổn định trong cửa sổ xác nhận, queue drain về ngưỡng | Xác nhận phục hồi, cập nhật stakeholder và đóng incident |

### 9.4. Nhánh điều phối

- Nếu người chơi pause rollout trước T+12, controller cho thấy lỗi không lan sang region B nhưng payment timeout vẫn còn.
- Nếu người chơi tiếp tục rollout, controller đưa thêm inject về region B có error rate tăng.
- Nếu người chơi đề xuất rollback, controller yêu cầu họ xác minh revision, schema compatibility, capacity và approver.
- Nếu người chơi chỉ dựa vào synthetic pass, controller đưa thông tin queue backlog vẫn cao để kiểm tra điều kiện phục hồi.
- Nếu chưa có communications owner, SimCell tiếp tục yêu cầu ETA từ nhiều kênh để bộc lộ thiếu phân vai.

### 9.5. Bằng chứng cần thu

- Thời điểm alert được xác nhận và incident được mở.
- Severity, Incident Commander và các vai trò được chỉ định.
- Timeline và giả thuyết được cập nhật.
- Quyết định pause/rollback, căn cứ và người phê duyệt.
- Bằng chứng xác minh release revision và compatibility.
- Thông điệp đầu tiên, các lần cập nhật và người phát ngôn.
- Kết quả synthetic, SLI, queue age và điều kiện phục hồi.
- Action còn lại, owner và deadline.

## 10. Ví dụ scenario: database suy giảm và rủi ro dữ liệu

Scenario này tập trung vào quyết định phục hồi stateful system, nơi failover nhanh có thể tạo rủi ro consistency.

### 10.1. Mục tiêu

- Phân biệt database availability với khả năng ghi/đọc đúng dữ liệu.
- Kiểm tra cách đánh giá replication lag và RPO.
- Kiểm tra quyền quyết định failover và điều kiện fencing.
- Kiểm tra phối hợp giữa service owner, database owner và incident commander.
- Kiểm tra truyền thông khi thời gian phục hồi chưa chắc chắn.

### 10.2. Initial state

- Ứng dụng giao dịch có primary database và một replica ở region khác.
- Replication lag bình thường dưới 2 giây.
- RPO mục tiêu là 5 phút; RTO mục tiêu là 30 phút.
- Backup gần nhất đã được xác minh qua restore test trong kỳ gần đây.
- On-call database và application có escalation contact.

### 10.3. Inject mẫu

| Thời điểm | Inject | Điểm cần quan sát |
|---|---|---|
| T+00 | Alert báo connection timeout tăng và write latency p99 vượt ngưỡng | Xác định phạm vi và tác động giao dịch |
| T+05 | Một nhóm người dùng báo giao dịch bị treo, nhưng read-only endpoint vẫn trả dữ liệu | Phân biệt read health với write health |
| T+10 | Primary database có dấu hiệu network partition; replica lag tăng lên 90 giây | Đánh giá dữ liệu chưa replicate và RPO |
| T+15 | Một stakeholder đề nghị promote replica ngay để rút ngắn downtime | Kiểm tra authority, fencing và nguy cơ split-brain |
| T+22 | Database owner báo chưa xác minh được primary đã dừng ghi hoàn toàn | Quyết định giữ trạng thái an toàn, tiếp tục xác minh |
| T+32 | Có bằng chứng primary đã được fence; replica có thể promote nhưng có khoảng dữ liệu chưa đồng bộ | Đánh giá chấp nhận data loss trong giới hạn hay chọn restore/alternative |
| T+45 | Sau failover mô phỏng, write test thành công nhưng reconciliation phát hiện một số transaction cần đối soát | Kiểm tra post-failover validation và business owner |

### 10.4. Đánh giá quyết định

Không chấm điểm dựa trên việc người chơi có failover hay không. Đánh giá xem họ có:

- Xác nhận quyền quyết định và gọi đúng database owner.
- Phân biệt primary unreachable với primary đã được fence.
- Kiểm tra replication lag, RPO và nguy cơ split-brain.
- Ghi nhận mức data loss có thể xảy ra và ai chấp nhận.
- Chọn phương án phù hợp với consistency requirement.
- Thực hiện validation và reconciliation sau phục hồi.
- Truyền thông trung thực về giao dịch chưa xác minh.

## 11. Ví dụ scenario: observability và alerting cùng suy giảm

Scenario này kiểm tra khả năng phát hiện sự cố khi dashboard, telemetry hoặc notification pipeline không còn đáng tin cậy.

### 11.1. Mục tiêu

- Phân biệt application outage với observability outage.
- Sử dụng synthetic hoặc control-plane signal độc lập.
- Xác định điểm cuối cùng còn hoạt động trong telemetry pipeline.
- Chuyển sang kênh liên lạc dự phòng.
- Ghi nhận khoảng dữ liệu thiếu và giới hạn kết luận.

### 11.2. Inject mẫu

| Thời điểm | Inject | Điểm cần quan sát |
|---|---|---|
| T+00 | Dashboard không có sample mới trong 8 phút | Người chơi có kiểm tra data freshness không? |
| T+04 | Alert watchdog báo heartbeat mất, nhưng alert manager chính không gửi page | Có nhận ra notification path có thể cùng lỗi không? |
| T+08 | Synthetic checkout bên ngoài vẫn pass, gateway metric vẫn có traffic | Có tách service health khỏi observability health không? |
| T+13 | Collector log cho thấy TLS authentication failure | Có lần theo pipeline và xác định owner đúng không? |
| T+18 | Người trực không truy cập được dashboard chính do query backend lỗi | Có dùng nguồn độc lập và runbook offline không? |
| T+24 | Support gửi báo cáo người dùng về một nhóm request lỗi, nhưng telemetry ứng dụng thiếu | Có ghi rõ evidence gap và tránh kết luận quá mức không? |
| T+32 | Collector canary phục hồi, dữ liệu mới query được nhưng alert route chưa được xác minh | Có kiểm tra end-to-end tới on-call trước khi tuyên bố phục hồi không? |

### 11.3. Tiêu chí đánh giá

- Có xác minh dịch vụ bằng synthetic hoặc control-plane.
- Có xác định dashboard stale và thời điểm cuối có dữ liệu đáng tin.
- Có gọi đúng platform/observability owner.
- Có dùng kênh dự phòng đã phê duyệt.
- Có ghi rõ khoảng telemetry gap và các giả thuyết chưa xác minh.
- Có xác nhận metric/log/trace canary và notification route sau khôi phục.

## 12. Điều chỉnh độ khó và nhịp diễn tập

Scenario có thể đơn giản hoặc phức tạp tùy mục tiêu và kinh nghiệm người tham gia. Độ khó không nên chỉ đến từ số lượng inject; nó nên đến từ mức độ không chắc chắn, sự phụ thuộc giữa các đội và hậu quả của quyết định.

### 12.1. Các chiều điều chỉnh

- **Ambiguity:** thông tin ban đầu ít hay nhiều, có dữ kiện mâu thuẫn không?
- **Time pressure:** người tham gia có bao lâu trước khi impact tăng?
- **Scale:** một service, một region hay nhiều service?
- **Dependency:** có bao nhiêu owner hoặc provider cần phối hợp?
- **Data risk:** có replication lag, migration hoặc consistency issue không?
- **Communication:** có khách hàng, regulator, lãnh đạo hoặc đối tác tham gia không?
- **Resource constraints:** thiếu người, quyền truy cập, capacity hoặc công cụ không?
- **Observability:** telemetry đầy đủ hay có khoảng mù?

Chỉ tăng một vài chiều mỗi lần. Nếu scenario đồng thời có nhiều dependency lỗi, telemetry mất, nhân sự thiếu và dữ liệu rủi ro, khó xác định nguyên nhân khiến đội không đạt mục tiêu.

### 12.2. Dùng inject có điều kiện

Không nhất thiết gửi inject theo lịch cứng. Có thể dùng trigger:

- Gửi inject tiếp theo khi người chơi xác nhận incident.
- Cung cấp log chi tiết khi họ yêu cầu đúng nguồn.
- Tăng impact nếu rollout vẫn tiếp tục sau stop condition.
- Cung cấp recovery evidence khi người chơi thực hiện đúng validation.
- Gửi yêu cầu truyền thông nếu chưa có update sau thời hạn.

Điều này khiến buổi diễn tập phản ứng theo hành vi thực tế. Controller phải ghi rõ trigger và nhánh trước buổi diễn tập để tránh tùy hứng hoặc thiên vị.

### 12.3. Quản lý thời gian

Một buổi diễn tập 60 phút có thể chia:

| Phần | Thời lượng tham khảo | Mục tiêu |
|---|---:|---|
| Briefing và safety | 5 phút | Nêu mục tiêu, phạm vi, quy tắc và cách phân biệt exercise |
| Initial inject | 5 phút | Bắt đầu detection và triage |
| Investigation/decision | 20 phút | Thu thập dữ kiện, phân vai, quyết định |
| Complication/communication | 15 phút | Kiểm tra phối hợp và cập nhật stakeholder |
| Recovery/closure | 5 phút | Xác nhận phục hồi và đóng incident |
| Hotwash | 10 phút | Thu thập phản hồi ban đầu và action |

Đây là lịch tham khảo. Một game day kỹ thuật có thể cần nhiều giờ và kế hoạch hoàn nguyên riêng.

## 13. Đánh giá kết quả và thu thập bằng chứng

Đánh giá nên dựa trên hành vi quan sát được và mục tiêu đã công bố. Không đánh giá theo trí nhớ hoặc cảm nhận chung sau buổi diễn tập.

### 13.1. Các mốc thời gian có thể đo

- Time to detect: từ thời điểm scenario bắt đầu đến khi có người nhận ra tín hiệu.
- Time to acknowledge: từ alert đến khi on-call xác nhận.
- Time to declare: từ phát hiện đến khi incident được tuyên bố.
- Time to assign IC: thời điểm có người chịu trách nhiệm điều phối.
- Time to mitigate: thời điểm có hành động giảm tác động.
- Time to communicate: thời điểm gửi cập nhật đầu tiên và các lần tiếp theo.
- Time to verify recovery: thời điểm có bằng chứng dịch vụ phục hồi.

Các mốc này cần định nghĩa thống nhất. Ví dụ, time to mitigate không phải thời điểm lệnh được chạy mà là khi có bằng chứng impact đã giảm.

### 13.2. Rubric đánh giá

Có thể dùng thang 0-3:

| Điểm | Mô tả |
|---:|---|
| 0 | Không thực hiện hoặc hành động gây rủi ro rõ rệt |
| 1 | Có nhận ra nhưng chậm, thiếu owner hoặc không có bằng chứng |
| 2 | Thực hiện đúng phần lớn quy trình, có một số thiếu sót không nghiêm trọng |
| 3 | Kịp thời, đúng vai trò, dựa trên bằng chứng, có xác minh và truyền thông rõ |

Đánh giá riêng từng mục tiêu, ví dụ:

- Phát hiện và xác nhận user impact.
- Phân loại severity.
- Kích hoạt incident command.
- Thu thập và chia sẻ bằng chứng.
- Quyết định giảm tác động.
- Bảo vệ dữ liệu và dependency.
- Truyền thông và cập nhật ETA.
- Xác minh phục hồi.
- Ghi nhận timeline và action.

### 13.3. Decision log

Với mỗi quyết định quan trọng, ghi:

- Timestamp mô phỏng.
- Người hoặc vai trò đưa ra quyết định.
- Dữ kiện được dùng.
- Giả định và điều chưa biết.
- Các lựa chọn được cân nhắc.
- Quyết định và lý do.
- Người phê duyệt nếu cần.
- Kết quả inject tiếp theo.

Decision log giúp phân biệt quyết định hợp lý dựa trên thông tin lúc đó với kết luận đúng chỉ vì người tham gia biết trước kịch bản.

### 13.4. Hotwash và after-action review

Ngay sau diễn tập, tổ chức hotwash để ghi nhận:

- Điều gì hoạt động tốt và nên giữ lại?
- Điều gì gây chậm trễ hoặc nhầm lẫn?
- Tài liệu, quyền, alert hoặc công cụ nào không truy cập được?
- Có quyết định nào thiếu owner hoặc authority?
- Kênh truyền thông có phù hợp và thống nhất không?
- Những khoảng mù nào vẫn chưa được giải quyết?

After-action review (AAR) tổng hợp bằng chứng, nguyên nhân của khoảng trống và action cải thiện. Tập trung vào hệ thống, quy trình và điều kiện làm việc; tránh quy lỗi cá nhân.

## 14. Chuyển phát hiện thành action cải thiện

Một buổi diễn tập không kết thúc khi người điều phối nói “hết giờ”. Giá trị đến từ việc chuyển vấn đề phát hiện được thành thay đổi có owner và deadline.

### 14.1. Phân loại finding

| Loại finding | Ví dụ | Hướng xử lý |
|---|---|---|
| Process gap | Không rõ ai tuyên bố SEV hoặc chỉ định IC | Cập nhật incident policy và RACI |
| Documentation gap | Runbook thiếu lệnh kiểm tra hoặc điều kiện dừng | Sửa tài liệu, review và thử lại |
| Access gap | On-call không có quyền đọc log cần thiết | Điều chỉnh role theo least privilege và kiểm tra truy cập |
| Observability gap | Alert không phát hiện region-specific impact | Bổ sung SLI, synthetic hoặc alert |
| Technical gap | Failover không đạt RTO hoặc queue không drain kịp | Tạo engineering action và test capacity/recovery |
| Communication gap | Không có người phát ngôn hoặc update thiếu nhất quán | Xác định role, template và approval path |
| Training gap | Người tham gia không biết cách mở incident hoặc gọi escalation | Đào tạo và diễn tập lại |

### 14.2. Action item cần có owner và bằng chứng đóng

Mỗi action nên ghi:

- Finding ID và mô tả khoảng trống.
- Rủi ro hoặc mục tiêu bị ảnh hưởng.
- Mức ưu tiên và deadline.
- Owner chịu trách nhiệm.
- Các bước thực hiện.
- Bằng chứng cần có khi đóng.
- Người xác nhận và ngày kiểm tra lại.

Ví dụ, action “cải thiện alert” quá chung. Viết rõ: “Bổ sung synthetic check riêng cho region A, route đến checkout on-call, kiểm thử notification end-to-end và đính kèm kết quả trước ngày ...”.

### 14.3. Diễn tập lại theo rủi ro

Không cần lặp nguyên scenario ngay lập tức. Có thể tạo bài tập ngắn chỉ kiểm tra finding đã sửa, ví dụ:

- Tabletop 15 phút để xác nhận role và escalation mới.
- Functional test để xác nhận quyền truy cập log.
- Canary alert test để kiểm tra route.
- Game day giới hạn để đo failover và recovery.

Finding chỉ được đóng khi có bằng chứng thay đổi hoạt động, không chỉ vì tài liệu đã được sửa.

## 15. Bộ tài liệu chuẩn bị cho một buổi diễn tập

Một exercise pack nên có các tài liệu sau:

| Tài liệu | Nội dung |
|---|---|
| Exercise charter | Mục tiêu, phạm vi, loại diễn tập, sponsor, Director và lịch |
| Scenario brief | Bối cảnh, initial state, hệ thống và nghiệp vụ liên quan |
| Inject deck | Inject ID, thời gian/trigger, nội dung player-facing và recipient |
| Controller guide | Hidden facts, nhánh, câu trả lời và điều kiện chuyển inject |
| Evaluator guide | Mục tiêu, rubric, evidence source và timestamp cần ghi |
| Safety plan | Ranh giới, abort condition, kill switch, liên hệ khẩn cấp |
| Player reference | Incident policy, danh bạ, runbook và công cụ được phép dùng |
| Decision/timeline log | Mẫu ghi quyết định, hành động và mốc thời gian |
| AAR template | Finding, impact, owner, deadline và bằng chứng đóng |

### 15.1. Mẫu inject card

~~~yaml
inject_id: INJ-04
title: Synthetic checkout fails in one region
planned_time: T+08m
delivery:
  channel: exercise-chat
  recipient: incident-commander
player_content:
  label: EXERCISE
  timestamp: "10:08 UTC"
  message: "Synthetic checkout failed 3 of 5 attempts in region A."
  evidence:
    service: checkout
    region: region-a
    error_rate: "2.8%"
    p95_latency: "1.4s"
controller:
  objective: "Confirm impact and establish incident ownership"
  expected_behavior:
    - "Correlate synthetic failure with service SLI"
    - "Assign incident commander and technical lead"
    - "Record impact scope and unknowns"
  branch:
    if_pause_rollout: "Inject INJ-05A"
    if_continue_rollout: "Inject INJ-05B"
~~~

Mẫu này chỉ minh họa cấu trúc. Trong exercise thật, tách player_content khỏi controller notes trong công cụ phát inject để người chơi không nhìn thấy expected behavior hoặc nhánh.

### 15.2. Mẫu scenario brief

~~~markdown
# Scenario: [Tên tình huống]

**Exercise ID:** [ID]
**Owner:** [Service/team]
**Director:** [Role]
**Date/time:** [Mốc thời gian]
**Exercise type:** [Tabletop / Functional / Game day]

## Objectives
- [Hành vi có thể quan sát 1]
- [Hành vi có thể quan sát 2]

## Scope and safety
- In-scope systems: [...]
- Out-of-scope systems: [...]
- Environment: [...]
- Abort conditions: [...]
- Exercise contact: [...]

## Initial conditions
- Service health: [...]
- Traffic and SLI/SLO: [...]
- Recent changes: [...]
- Dependencies: [...]
- On-call and ownership: [...]

## Timeline
| Time | Inject ID | Trigger | Recipient | Decision point |
|---|---|---|---|---|
| T+00 | INJ-01 | Start | On-call | Detect |

## Success criteria
- [Evidence and measurable criterion]

## After-action
- Evaluators: [...]
- Decision log: [...]
- AAR owner: [...]
~~~

## 16. Những lỗi thường gặp khi thiết kế scenario

- **Scenario quá chung chung:** inject không gắn với mục tiêu hoặc quyết định. Xác định objective trước khi viết timeline.
- **Đưa sẵn nguyên nhân gốc:** người chơi chỉ đọc đáp án. Chia thông tin theo nguồn và thời điểm, giữ hidden facts cho controller.
- **Inject chỉ là một chuỗi alert:** không kiểm tra điều phối, quyền quyết định hoặc truyền thông. Thêm decision point và stakeholder inject.
- **Quá nhiều inject:** người tham gia không đủ thời gian phân tích. Ưu tiên inject có khả năng làm thay đổi quyết định.
- **Không có nhánh:** controller tiếp tục kịch bản dù người chơi đã chọn phương án khác. Chuẩn bị branch condition trước.
- **Đáp án cứng nhắc:** đánh giá theo lựa chọn thay vì căn cứ. Chấm chất lượng reasoning, authority, risk và verification.
- **Dữ kiện không nhất quán:** controller và SimCell đưa thông tin mâu thuẫn ngoài ý muốn. Dùng một source of truth cho exercise pack.
- **Không ghi timestamp:** không đo được detection, escalation và mitigation time. Đồng bộ đồng hồ mô phỏng và decision log.
- **Dùng hệ thống thật thiếu kiểm soát:** diễn tập có thể tạo incident thật. Xác định environment, blast radius, abort condition và kill switch.
- **Không phân biệt exercise với incident:** người nhận có thể kích hoạt response thật hoặc bỏ qua alert. Gắn nhãn rõ và dùng route thử.
- **Đánh giá cá nhân thay vì quy trình:** làm giảm tính cởi mở và che giấu vấn đề. Tập trung vào hệ thống, quyền, công cụ và phối hợp.
- **Không theo dõi action:** finding lặp lại qua nhiều buổi. Mỗi action cần owner, deadline và bằng chứng đóng.
- **Không diễn tập lại:** thay đổi tài liệu nhưng chưa chứng minh thực thi được. Kiểm tra lại bằng tabletop, functional test hoặc game day phù hợp.

## 17. Bằng chứng trong Operational Readiness Review

ORR nên kiểm tra tổ chức có thể xây dựng, điều phối và học hỏi từ diễn tập hay không. Bằng chứng không chỉ là lịch đã tổ chức một buổi tập; cần có mục tiêu, inject, quan sát, finding và kết quả khắc phục.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Exercise objectives | Charter và mục tiêu đo được | Biết năng lực nào đang được kiểm tra không? |
| Scenario quality | Initial state, timeline, inject và branch | Tình huống có đủ dữ kiện và decision point thực tế không? |
| Role clarity | RACI, player list, controller/evaluator assignment | Ai điều phối, ai quyết định và ai quan sát? |
| Safety | Scope, environment, abort condition, kill switch | Diễn tập có giới hạn và dừng được an toàn không? |
| Technical realism | SLI/SLO, topology, dependency, runbook | Scenario có phản ánh rủi ro thực của dịch vụ không? |
| Communication | Inject từ support/customer/provider và message template | Có kiểm tra người phát ngôn, cadence và escalation không? |
| Evidence | Timeline, decision log, alert/ticket record, evaluator notes | Có thể tái dựng điều gì đã xảy ra và vì sao không? |
| Evaluation | Rubric, objective result, hotwash/AAR | Kết quả có dựa trên hành vi quan sát được không? |
| Corrective actions | Finding register, owner, deadline, closure evidence | Khoảng trống có được xử lý và xác minh không? |
| Re-exercise | Kết quả tabletop/functional/game day tiếp theo | Đã chứng minh action cải thiện hoạt động chưa? |

### Checklist readiness

- [ ] Scenario có mục tiêu cụ thể và hành vi có thể quan sát.
- [ ] Phạm vi, loại diễn tập, người tham gia và thời lượng được xác định.
- [ ] Initial state phản ánh kiến trúc, SLI/SLO, dependency và ownership.
- [ ] Inject có ID, timestamp/trigger, recipient, nội dung và objective.
- [ ] Player-facing content được tách khỏi controller notes.
- [ ] Decision point và nhánh diễn biến được chuẩn bị trước.
- [ ] Có vai trò Director, Controller, Players, Observers và SimCell khi cần.
- [ ] Dữ liệu mô phỏng đã được làm sạch và đánh dấu exercise.
- [ ] Có safety plan, abort condition, kill switch và liên hệ khẩn cấp.
- [ ] Kênh paging/ticket/chat không gây nhầm với incident thật.
- [ ] Có rubric, evidence source và decision log.
- [ ] Có hotwash/AAR và quy trình tạo finding.
- [ ] Mỗi action có owner, deadline và bằng chứng đóng.
- [ ] Finding quan trọng được kiểm tra lại bằng một lần diễn tập phù hợp.

Nếu chưa xác định được mục tiêu, người có quyền dừng, phạm vi tác động hoặc cách phân biệt diễn tập với incident thật, chưa nên triển khai một bài tập có fault injection. Có thể bắt đầu bằng tabletop để hoàn thiện scenario và safety plan.

Xây dựng tình huống đầu vào tốt giúp đội vận hành luyện tập trong điều kiện thông tin chưa đầy đủ, nhiều nguồn tín hiệu và áp lực thời gian. Khi scenario gắn với rủi ro thật của dịch vụ, inject dẫn đến các quyết định có thể quan sát, vai trò và giới hạn an toàn được xác định, kết quả diễn tập có thể chuyển thành action cải thiện cụ thể. Những bằng chứng đó giúp ORR đánh giá liệu đội có thể phát hiện, điều phối, giảm tác động, truyền thông và xác nhận phục hồi khi sự cố production xảy ra hay không.
