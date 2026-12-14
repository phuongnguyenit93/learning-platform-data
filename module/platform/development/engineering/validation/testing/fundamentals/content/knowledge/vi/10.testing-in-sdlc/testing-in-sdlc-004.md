# Kiểm thử trong Agile và vai trò của vòng phản hồi ngắn

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích kiểm thử trong Agile là hoạt động xuyên suốt quá trình phát triển, không phải một cổng kiểm tra đặt riêng ở cuối; (2) mô tả các vòng phản hồi từ vài giây đến nhiều sprint và chọn loại bằng chứng phù hợp; (3) phân định trách nhiệm chất lượng giữa Product Owner, developer, tester, UX, vận hành và các bên liên quan; (4) đưa hoạt động kiểm thử vào refinement, planning, development, review và retrospective; (5) tổ chức test automation và CI để nhận tín hiệu nhanh, đáng tin; (6) áp dụng cách chia lát mỏng, Definition of Done và kiểm thử theo rủi ro; và (7) đánh giá hiệu quả phản hồi bằng chỉ số có ngữ cảnh thay vì chạy theo số lượng test hoặc tốc độ đơn thuần.

Bài thuộc chương **Kiểm thử trong SDLC** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Trong bối cảnh Agile, những kỹ năng này được sử dụng liên tục trong từng vòng phát triển. Câu hỏi trung tâm của bài là: **Làm thế nào để nhóm nhận ra sai lệch đủ sớm, hiểu đúng nguyên nhân và điều chỉnh sản phẩm khi thay đổi vẫn còn ít tốn kém?**

## 1. Tình huống mở đầu: phát hiện vấn đề vào cuối sprint

Một nhóm phát triển tính năng áp mã giảm giá cho cửa hàng trực tuyến. Trong sprint hai tuần:

- Product Owner (PO) viết user story: “Khách hàng có thể sử dụng mã giảm giá cho đơn hàng đủ điều kiện”.
- Developer triển khai giao diện và API.
- Tester đợi tính năng hoàn chỉnh rồi mới bắt đầu kiểm thử.
- Đến ngày cuối sprint, tester phát hiện hệ thống không áp dụng mã cho đơn hàng đúng ngưỡng tối thiểu.
- PO cho biết quy tắc “từ 500.000 đồng trở lên” bao gồm cả đơn đúng 500.000 đồng.
- Developer hiểu “trên 500.000 đồng”, đã viết điều kiện lớn hơn.
- Nhóm còn phát hiện chưa thống nhất thời hạn coupon, giới hạn lượt dùng và cách xử lý retry.

Lỗi có thể chỉ là một toán tử trong mã, nhưng nhóm phải làm rõ yêu cầu, sửa logic, bổ sung test, chạy regression, kiểm tra tích hợp và đánh giá ảnh hưởng đến lịch phát hành. Nếu nhóm trao đổi về ví dụ biên ngay khi refinement, sự khác biệt cách hiểu có thể được phát hiện trước khi code hoàn tất.

Đây là lý do **vòng phản hồi ngắn** có giá trị: thông tin về sai lệch quay lại người có thể hành động khi phạm vi thay đổi còn nhỏ. Phản hồi có thể là test fail, review comment, prototype, phản hồi người dùng, cảnh báo CI, metric vận hành hoặc kết quả UAT.

## 2. Kiểm thử trong Agile là hoạt động xuyên suốt

Agile tổ chức công việc theo các vòng lặp ngắn, thường xuyên tạo ra phần sản phẩm có thể đánh giá và điều chỉnh. Kiểm thử vì vậy diễn ra trong suốt quá trình:

- Khi làm rõ backlog: phát hiện yêu cầu mơ hồ, thiếu ví dụ và rủi ro.
- Khi thiết kế: review luồng, trạng thái, dữ liệu, hợp đồng và khả năng kiểm chứng.
- Khi phát triển: unit test, component test, code review và phân tích tĩnh.
- Khi tích hợp: contract, API, integration và regression test.
- Khi có phần chức năng chạy được: exploratory, usability, system và acceptance test.
- Khi phát hành và vận hành: monitoring, kiểm tra hành vi thật, xử lý incident và học từ dữ liệu production.

**Agile testing không có nghĩa là bỏ quy trình, tài liệu hoặc kiểm thử chuyên sâu.** Nó thay đổi cách phối hợp và thời điểm nhận phản hồi: hoạt động kiểm thử được đưa vào công việc hằng ngày, gắn với thay đổi nhỏ và mục tiêu của từng increment.

### 2.1. Phân biệt mô hình “test ở cuối” với cách làm xuyên suốt

| Khía cạnh | Kiểm thử tách ở cuối | Kiểm thử xuyên suốt trong Agile |
|---|---|---|
| Thời điểm tham gia | Sau khi phát triển xong phần lớn chức năng | Từ lúc làm rõ yêu cầu đến sau phát hành |
| Người chịu trách nhiệm | Tester/QA thường nhận sản phẩm để kiểm | Cả nhóm cùng chịu trách nhiệm chất lượng; QA dẫn dắt chuyên môn kiểm thử |
| Phát hiện mơ hồ | Thường khi thực thi test hoặc UAT | Có thể phát hiện trong refinement, ví dụ nghiệp vụ và review |
| Kích thước thay đổi | Có thể gom nhiều thay đổi vào một đợt | Khuyến khích thay đổi nhỏ, tích hợp thường xuyên |
| Phản hồi | Dồn vào cuối, khó khoanh vùng | Đến từ review, test, CI, người dùng và vận hành ở nhiều thời điểm |
| Xử lý defect | Dễ tạo hàng đợi bug cuối sprint | Phòng ngừa, phát hiện, sửa và kiểm chứng trong dòng công việc |
| Rủi ro | Lỗi muộn, thiếu thời gian regression, áp lực release | Vẫn có rủi ro nếu automation yếu, môi trường không ổn định hoặc nhóm bỏ qua chất lượng |

Không phải dự án nào cũng có thể phát hành production mỗi sprint. Một số hệ thống cần phê duyệt, kiểm toán, tích hợp đối tác hoặc kiểm thử chuyên biệt dài hơn. Tuy vậy, nhóm vẫn có thể tích hợp thường xuyên, kiểm thử từng phần và tạo bằng chứng sớm trong môi trường phù hợp.

### 2.2. Agile không đồng nghĩa với “không cần tài liệu”

Tài liệu nên vừa đủ để phối hợp và truy vết:

- Acceptance criteria và ví dụ được thống nhất.
- Test case/charter cho rủi ro trọng yếu.
- Test data và môi trường cần thiết.
- Bug report có bằng chứng.
- Kết quả kiểm thử, giới hạn và rủi ro còn lại.
- Quyết định chấp nhận hoặc release theo thẩm quyền.

Nhóm có thể lưu những thông tin này trong backlog, pull request, test management, pipeline và dashboard. Giá trị nằm ở việc thông tin **chính xác, cập nhật, có người sử dụng**, không phải số trang tài liệu.

## 3. Vòng phản hồi ngắn là gì?

**Feedback loop – vòng phản hồi** là chu trình tạo ra thông tin về kết quả của một hành động, chuyển thông tin tới người có thể đánh giá và điều chỉnh hành động tiếp theo.

Một vòng phản hồi thường có bốn bước:

1. **Thực hiện:** thay đổi yêu cầu, mã, cấu hình hoặc hành vi sản phẩm.
2. **Quan sát:** review, test, đo lường hoặc lấy phản hồi.
3. **Đánh giá:** so sánh actual với expected, mục tiêu hoặc rủi ro.
4. **Điều chỉnh:** sửa, làm rõ, thay đổi thiết kế, bổ sung kiểm soát hoặc cập nhật kế hoạch.

~~~mermaid
flowchart LR
  A["Thay đổi nhỏ"] --> B["Kiểm tra / quan sát"]
  B --> C["Phản hồi có bằng chứng"]
  C --> D["Đánh giá cùng người liên quan"]
  D --> E["Điều chỉnh"]
  E --> A
~~~

Vòng phản hồi ngắn có ba lợi ích:

- **Giảm độ trễ phát hiện:** vấn đề được nhận ra gần thời điểm tạo ra thay đổi.
- **Giảm phạm vi điều tra:** ít thay đổi liên quan hơn giúp khoanh vùng nguyên nhân.
- **Tăng tốc học hỏi:** nhóm hiểu rõ hơn nhu cầu, kỹ thuật và cách sử dụng qua từng lần thử.

Vòng phản hồi ngắn không chỉ là chạy test nhanh. Nếu test trả kết quả trong vài giây nhưng sai oracle, flaky hoặc không được ai xem xét, nhóm không nhận được phản hồi có ích.

### 3.1. Các vòng phản hồi ở nhiều quy mô thời gian

| Vòng phản hồi | Thời gian thường gặp | Nguồn phản hồi | Ví dụ |
|---|---|---|---|
| **Trong lúc viết mã** | Giây đến vài phút | Compiler, linter, type checker, unit test | Phát hiện hàm tính giảm giá sai ở giá trị biên. |
| **Trong pull request** | Vài phút đến vài giờ | Code review, CI, security/static analysis | Reviewer phát hiện thiếu kiểm tra quyền. |
| **Trong tích hợp** | Vài phút đến vài giờ | Contract, integration, component test | API order và payment không thống nhất trạng thái. |
| **Trong sprint** | Vài giờ đến vài ngày | Exploratory, demo, acceptance, daily collaboration | PO xem hành trình thật và làm rõ tiêu chí còn thiếu. |
| **Giữa các increment** | Vài ngày đến vài sprint | Sprint review, phản hồi người dùng, đo sản phẩm | Nhóm thay đổi luồng checkout vì người dùng không hiểu trạng thái. |
| **Sau phát hành** | Giờ đến nhiều ngày | Monitoring, support, incident, analytics | Tỷ lệ giao dịch pending tăng sau release. |

Không có một ngưỡng thời gian cố định cho mọi vòng. Một hệ thống xử lý giao dịch cần cảnh báo gần thời gian thực; một đánh giá trải nghiệm người dùng có thể cần tuyển người tham gia và thực hiện trong nhiều ngày. Mục tiêu là giảm độ trễ **phù hợp với mức rủi ro và quyết định**.

### 3.2. Phản hồi nhanh và phản hồi đáng tin

Một tín hiệu có ích cần:

- Gắn với build, phiên bản, dữ liệu và môi trường cụ thể.
- Có expected hoặc tiêu chí diễn giải rõ.
- Có thể tái hiện hoặc truy vết khi cần.
- Phân biệt defect sản phẩm với test code, dữ liệu và môi trường.
- Đến được người có quyền xử lý.
- Có hành động tiếp theo: sửa, điều tra, chấp nhận rủi ro hoặc cập nhật yêu cầu.

**Tốc độ không bù được độ tin cậy.** Pipeline chạy rất nhanh nhưng báo động giả liên tục sẽ khiến nhóm bỏ qua cảnh báo thật. Ngược lại, một kiểm thử chuyên sâu mất nhiều giờ vẫn có giá trị nếu nó kiểm rủi ro cao mà test nhanh không thể bao phủ.

## 4. Chất lượng là trách nhiệm của cả nhóm

Agile thường nhấn mạnh cách làm việc liên chức năng. Chất lượng không thể được chuyển giao hoàn toàn cho một cá nhân hoặc một bộ phận ở cuối quy trình.

### 4.1. Vai trò và đóng góp

| Vai trò | Đóng góp vào kiểm thử và phản hồi |
|---|---|
| **Product Owner/Product Manager** | Làm rõ giá trị, ưu tiên backlog, chốt acceptance criteria và quyết định trong phạm vi thẩm quyền. |
| **Business Analyst/chuyên gia nghiệp vụ** | Làm rõ quy tắc, ngoại lệ, bảng quyết định và ví dụ đúng/sai. |
| **Developer** | Viết unit/component test, review code, thiết kế để dễ kiểm thử, hỗ trợ triage và sửa defect. |
| **Tester/QA** | Phân tích rủi ro, thiết kế test, exploratory, automation strategy, đánh giá bằng chứng và tư vấn chất lượng. |
| **UX/Design** | Kiểm tra prototype, khả năng sử dụng, nội dung, accessibility và phản hồi hành vi người dùng. |
| **DevOps/SRE/Operations** | Hỗ trợ CI/CD, môi trường, observability, triển khai, rollback và phản hồi production. |
| **Người dùng/khách hàng đại diện** | Xác nhận tác vụ, bối cảnh và kết quả có đáp ứng nhu cầu thực tế. |
| **Bảo mật/tuân thủ/chuyên gia chuyên môn** | Đưa ra tiêu chí và bằng chứng chuyên biệt khi rủi ro hoặc nghĩa vụ yêu cầu. |

Một nhóm có thể có QA chuyên trách hoặc không. **Whole-team quality không có nghĩa mọi người đều làm mọi việc như nhau.** QA vẫn đóng góp chuyên môn sâu về chiến lược kiểm thử, phân tích rủi ro, testability, exploratory và chất lượng bằng chứng; developer vẫn chịu trách nhiệm kiểm tra mã mình xây.

### 4.2. Ba trách nhiệm cần phân biệt

- **Tạo chất lượng:** thiết kế và triển khai đúng, làm rõ yêu cầu, ngăn sai sót.
- **Đánh giá chất lượng:** kiểm tra, review, đo lường và thu bằng chứng.
- **Quyết định chấp nhận rủi ro:** người được phân quyền xem bằng chứng và quyết định có chấp nhận kết quả hay không.

Không nên mặc định tester là người chịu trách nhiệm duy nhất cho chất lượng, hoặc tester có quyền một mình quyết định mọi rủi ro kinh doanh. Vai trò và quyền hạn cần được thống nhất.

## 5. Đưa kiểm thử vào từng hoạt động của sprint

Một sprint không nên có “ngày kiểm thử” duy nhất. Các hoạt động kiểm thử có thể được lồng vào từng sự kiện và công việc.

### 5.1. Backlog refinement – làm rõ trước khi phát triển

Trong refinement, PO/BA, developer và tester cùng xem user story để phát hiện thiếu sót trước khi nhóm cam kết thực hiện.

Các câu hỏi hữu ích:

- Ai là người dùng và mục tiêu cần đạt là gì?
- Điều kiện trước, đầu vào, kết quả mong đợi và ngoại lệ nào?
- Quy tắc biên, quyền, dữ liệu, trạng thái và phụ thuộc nào quan trọng?
- Có tiêu chí phi chức năng hoặc nghĩa vụ bảo mật nào không?
- Có thể chia story thành phần nhỏ hơn mà vẫn tạo giá trị?
- Cần môi trường, dữ liệu hoặc chuyên gia nào?
- Điều gì sẽ chứng minh story hoàn tất?

Ví dụ user story “Khách dùng coupon khi đặt hàng” nên được làm rõ: ngưỡng tối thiểu có bao gồm đúng giá trị biên không, coupon hết hạn ra sao, đã dùng hết lượt thì phản hồi gì, khi retry có áp dụng hai lần không.

**Đầu ra:** story có phạm vi đủ hiểu, acceptance criteria, rủi ro ban đầu, ví dụ và phụ thuộc được nhận diện.

### 5.2. Sprint planning – lập kế hoạch với chất lượng nằm trong công việc

Khi chọn story cho sprint, nhóm xem xét cả việc xây và việc kiểm chứng:

- Test design và review acceptance criteria.
- Unit/API/contract test.
- Automation cần thêm hoặc cập nhật.
- Exploratory và UAT nếu phù hợp.
- Chuẩn bị dữ liệu, môi trường, quyền.
- Triage, fix, retest và regression.
- Bằng chứng cần có cho Definition of Done.

Không ước lượng story chỉ bằng thời gian code. Nếu tính năng phụ thuộc sandbox hoặc cần chuyên gia security, nhóm phải đưa dependency và năng lực đó vào kế hoạch.

### 5.3. Trong development – kiểm tra gần thay đổi

Developer và tester có thể phối hợp theo các cách:

- Developer viết unit test cùng logic mới.
- Tester phân tích các trường hợp biên và negative case.
- Pairing để tạo test cho hành vi khó tái hiện.
- Review test oracle và test data trước khi automation.
- Chạy test nhanh tại máy và trong CI.
- Tích hợp từng phần nhỏ thay vì chờ một nhánh lớn.

Nếu tester tham gia sớm, họ có thể hỏi về testability: có thể kiểm trạng thái cuối bằng API nào, có correlation ID không, clock có thể điều khiển trong test không, dependency có sandbox không.

### 5.4. Daily collaboration – đồng bộ và gỡ chặn

Daily Scrum hoặc trao đổi hằng ngày nên tập trung vào tiến độ hướng tới mục tiêu sprint, vướng mắc và phối hợp. Đây không nhất thiết là cuộc họp báo cáo từng test case.

Ví dụ thông tin có giá trị:

- “Contract test đang fail vì API payment đổi schema; developer và QA sẽ xác nhận phiên bản contract.”
- “Sandbox chưa cấp quyền callback; đây là dependency có thể ảnh hưởng test retry ngày mai.”
- “Story checkout đã có unit/API test; còn exploratory cho timeout và hỗ trợ đang được chuẩn bị.”
- “Có defect High ở trạng thái giao dịch; nhóm cần triage và điều chỉnh ưu tiên.”

### 5.5. Sprint review – phản hồi về increment

Sprint Review là cơ hội xem increment và trao đổi với stakeholder về kết quả, thay đổi và bước tiếp theo. Demo không thay thế kiểm thử. Một màn trình diễn thành công không chứng minh mọi ngoại lệ, quyền truy cập hoặc điều kiện tải đã đạt.

Nên trình bày:

- Mục tiêu/story nào đã hoàn thành theo Definition of Done?
- Hành vi nào đã được chứng minh bằng test?
- Rủi ro hoặc giới hạn nào còn lại?
- Phản hồi người dùng/nghiệp vụ có làm thay đổi backlog không?
- Có cần thử nghiệm tiếp theo trước khi mở rộng phát hành?

### 5.6. Retrospective – cải tiến cách tạo và nhận phản hồi

Retrospective tập trung cải thiện cách nhóm làm việc, không phải phiên tìm người có lỗi. Có thể hỏi:

- Vòng phản hồi nào quá chậm hoặc thiếu tin cậy?
- Test nào thường flaky hoặc khó triage?
- Yêu cầu nào được làm rõ quá muộn?
- Môi trường/dữ liệu nào thường chặn kiểm thử?
- Defect nào lặp lại vì thiếu regression hoặc review?
- Cần thay đổi quy trình nào để lần sau nhận tín hiệu sớm hơn?

Đầu ra tốt là một hoặc hai hành động cải tiến có owner và cách kiểm tra hiệu quả ở sprint tiếp theo.

## 6. Acceptance criteria và Definition of Done

Hai khái niệm này thường bị nhầm.

### 6.1. Acceptance criteria – tiêu chí chấp nhận của một story

Acceptance criteria mô tả điều kiện một tính năng cần đáp ứng để được xem là chấp nhận theo nhu cầu và quy tắc đã thống nhất.

Ví dụ story coupon:

- Đơn từ 500.000 đồng trở lên đủ điều kiện áp mã.
- Đơn dưới ngưỡng bị từ chối với lý do phù hợp.
- Coupon hết hạn hoặc hết lượt không được áp dụng.
- Tổng tiền sau giảm đúng quy tắc và giới hạn.
- Retry không tạo hai lần áp dụng hoặc hai khoản thu trái quy tắc.

Các tiêu chí phải được xác nhận với PO/nghiệp vụ và có thể chuyển thành test condition, test case.

### 6.2. Definition of Done – tiêu chuẩn hoàn tất chung

**Definition of Done (DoD)** là tiêu chuẩn chất lượng chung mà nhóm áp dụng cho increment hoặc công việc được tuyên bố hoàn tất. DoD có thể bao gồm:

- Code đã review theo quy trình.
- Unit test phù hợp được thêm/cập nhật và đạt.
- Integration/contract test liên quan đã chạy.
- Không còn defect vượt ngưỡng được quy định.
- Tài liệu, log hoặc cấu hình cần thiết được cập nhật.
- Security/accessibility/performance checks được thực hiện khi thuộc phạm vi.
- Bằng chứng và trạng thái test được lưu.
- Không còn việc chưa hoàn tất được che dưới nhãn “done”.

DoD cần phản ánh bối cảnh sản phẩm và năng lực nhóm; không phải danh sách bất biến giống nhau cho mọi đội.

### 6.3. Story đạt acceptance criteria nhưng chưa Done?

Có thể xảy ra nếu hành vi nghiệp vụ đạt nhưng thiếu review, regression, tài liệu vận hành hoặc kiểm soát bắt buộc theo DoD. Ngược lại, code có thể đáp ứng DoD kỹ thuật chung nhưng acceptance criteria của story chưa đạt.

| Acceptance criteria | Definition of Done |
|---|---|
| Gắn với kết quả cụ thể của story/tính năng. | Áp dụng chung cho increment hoặc loại công việc. |
| Trả lời “tính năng cần làm gì để được chấp nhận?”. | Trả lời “nhóm cần hoàn thành những tiêu chuẩn chất lượng nào để gọi là xong?”. |
| Thường được xác nhận cùng PO/nghiệp vụ. | Được nhóm và tổ chức thống nhất, tùy mô hình quản trị. |
| Có thể khác nhau giữa các story. | Thường ổn định hơn, có thể có phần bổ sung theo rủi ro. |

Không nên hạ DoD để biến công việc chưa đạt chất lượng thành “Done” chỉ nhằm giữ biểu đồ sprint đẹp.

## 7. Chia nhỏ công việc để kiểm thử và phản hồi sớm

Một story quá lớn khiến nhóm chỉ có thể tích hợp và kiểm thử khi gần hết sprint. Chia lát mỏng (*vertical slicing*) giúp tạo phần hành vi chạy được và có thể đánh giá sớm.

### 7.1. Chia theo giá trị người dùng thay vì chia theo tầng kỹ thuật

Ví dụ story lớn: “Xây toàn bộ chức năng thanh toán”.

Chia theo tầng kỹ thuật có thể tạo:
- Sprint A: chỉ xây database.
- Sprint B: chỉ xây API.
- Sprint C: chỉ xây UI.
- Sprint D: mới tích hợp toàn bộ.

Cách chia này có thể kéo dài thời gian trước khi có một hành trình có thể kiểm chứng.

Chia theo lát dọc có thể là:

1. Thanh toán sandbox cho một phương thức, một loại đơn, có trạng thái thành công.
2. Bổ sung trạng thái thất bại và hướng dẫn thử lại.
3. Bổ sung timeout và tra cứu trạng thái chưa xác định.
4. Bổ sung retry/idempotency và đối soát.
5. Mở rộng phương thức, quyền và trường hợp ngoại lệ.

Mỗi lát có thể gồm UI/API/database/test cần thiết để tạo một phần hành vi hoàn chỉnh trong phạm vi nhỏ.

### 7.2. Một lát nhỏ vẫn phải giữ chất lượng

Không nên chia nhỏ bằng cách tạm bỏ security, logging hoặc test quan trọng rồi hứa “sẽ làm sau” nếu các kiểm soát đó cần cho chính lát đang xây.

Một lát có giá trị nên có:

- Một mục tiêu người dùng hoặc nghiệp vụ rõ.
- Acceptance criteria vừa đủ.
- Test basis và expected.
- Cách quan sát output/state/side effect.
- Điều kiện an toàn để demo hoặc phát hành.
- Giới hạn được ghi rõ nếu chỉ chạy trong môi trường thử.

### 7.3. Ví dụ chuỗi lát cho coupon

| Lát | Giá trị có thể kiểm chứng | Phản hồi cần có |
|---|---|---|
| 1 | Khách áp mã hợp lệ cho một đơn đơn giản | Unit/API test, nghiệp vụ xác nhận phép tính |
| 2 | Xử lý ngưỡng, coupon hết hạn và hết lượt | Boundary/negative test, bảng quyết định |
| 3 | Không áp dụng trùng khi retry hoặc gửi đồng thời | Integration/concurrency test |
| 4 | Thông báo và trạng thái dễ hiểu khi bị từ chối | Exploratory/usability test |
| 5 | Đối soát, monitoring và phục hồi khi dịch vụ coupon lỗi | Operational/reliability test |

Mỗi lát đều tạo cơ hội học hỏi và cập nhật backlog. Không cần chờ toàn bộ chức năng hoàn tất mới có thể xác nhận những phần quan trọng.

## 8. Automation và CI tạo vòng phản hồi kỹ thuật nhanh

**Continuous Integration (CI)** là thực hành tích hợp thay đổi thường xuyên vào nhánh chung, tự động kiểm tra để phát hiện sớm vấn đề tích hợp. CI hiệu quả khi test đáng tin, build tái lập và nhóm xử lý phản hồi nhanh.

### 8.1. Một pipeline tham khảo

~~~mermaid
flowchart TD
  A["Commit / Pull Request"] --> B["Format, lint, static analysis"]
  B --> C["Build"]
  C --> D["Unit tests"]
  D --> E["Component / contract tests"]
  E --> F["Integration tests"]
  F --> G["Deploy test environment"]
  G --> H["Smoke / API / E2E subset"]
  H --> I["Publish result and evidence"]
  I --> J["Review / merge / next action"]
~~~

Không phải mọi pipeline cần đúng thứ tự hoặc mọi loại test ở mọi pull request. Một pipeline tốt thường có các tầng:

- **Nhanh và thường xuyên:** format, lint, type check, unit test.
- **Theo thay đổi/phụ thuộc:** component, contract, integration test.
- **Ở nhánh chính hoặc trước release:** system/E2E, security, performance và regression rộng hơn.
- **Thủ công có chủ đích:** exploratory, usability, UAT và review chuyên môn.

### 8.2. Test pyramid và phân bổ chi phí phản hồi

Một mô hình phổ biến là test pyramid:

- Nhiều unit test nhỏ, nhanh, ổn định.
- Một lượng vừa phải component/integration/API test.
- Ít hơn các E2E/UI test rộng, chậm và phụ thuộc môi trường.

~~~text
                 /\
                /  \
               / E2E\          Ít hơn, phạm vi rộng
              /------\
             / API /  \
            /Integration\      Trung bình, kiểm ranh giới
           /--------------\
          /   Unit tests   \    Nhiều hơn, phản hồi nhanh
         /__________________\
~~~

Đây là định hướng, không phải tỷ lệ bắt buộc. Hệ thống có thể cần nhiều contract test hoặc kiểm thử chuyên biệt. Cần tối ưu **độ tin cậy và giá trị phát hiện lỗi**, không chạy theo hình tam giác cho đẹp.

### 8.3. Tối ưu thời gian phản hồi của CI

- Chạy test nhanh trước để chặn lỗi rõ ràng.
- Chạy song song khi test độc lập và môi trường đủ năng lực.
- Chỉ chạy phạm vi phù hợp với thay đổi khi có cơ chế xác định đáng tin.
- Dùng cache/build incremental khi không làm sai kết quả.
- Giữ test data cô lập và có cleanup.
- Thu log, trace, artifact và test report ngay khi fail.
- Phân loại lỗi test code, môi trường và sản phẩm.
- Theo dõi thời gian chờ pipeline, không chỉ thời gian thực thi.

Nếu pipeline kéo dài, nhóm có thể tách feedback nhanh và kiểm tra sâu theo mốc, nhưng không được vô tình bỏ qua rủi ro quan trọng.

### 8.4. Flaky test phá hỏng vòng phản hồi

Một test flaky có kết quả không ổn định giữa các lần chạy trong điều kiện được cho là tương đương. Nguyên nhân có thể là timing, dữ liệu dùng chung, thứ tự chạy, mạng, phụ thuộc hoặc race condition sản phẩm.

Cách xử lý:

1. Giữ bằng chứng lần fail và build/môi trường.
2. Tái hiện có kiểm soát; thay một biến mỗi lần.
3. Xác minh test setup, clock, dữ liệu và đồng bộ.
4. Kiểm tra khả năng race ở sản phẩm; không mặc định là lỗi test.
5. Sửa nguyên nhân, thêm quan sát và chạy lại.
6. Nếu phải quarantine, ghi owner, lý do, rủi ro và hạn xử lý.

Retry cho pass không phải cách sửa triệt để. Một pipeline xanh nhờ bỏ qua test không đáng tin không đồng nghĩa sản phẩm đã an toàn.

## 9. Kiểm thử liên tục không có nghĩa là tự động hóa tất cả

Có những hoạt động cần con người:

- **Exploratory testing:** người kiểm thử học về sản phẩm trong khi thiết kế và thực hiện test, điều chỉnh hướng theo tín hiệu quan sát.
- **Usability testing:** quan sát người dùng thực hiện tác vụ và tìm khó khăn.
- **Acceptance/UAT:** nghiệp vụ xác nhận quy tắc và kết quả.
- **Review yêu cầu/thiết kế:** làm rõ giả định trước khi có mã.
- **Security review và threat modeling:** chuyên gia phân tích mối đe dọa và thiết kế kiểm soát.
- **Incident review:** con người tổng hợp bối cảnh, nguyên nhân và cải tiến.

Automation có giá trị khi phép kiểm lặp lại, oracle rõ, dữ liệu có thể tái lập và chi phí bảo trì hợp lý. Manual/exploratory có giá trị khi cần khám phá không gian chưa biết hoặc đánh giá trải nghiệm.

### 9.1. Automation hỗ trợ con người ở đâu?

| Hoạt động | Automation hỗ trợ | Con người vẫn cần làm |
|---|---|---|
| Regression | Chạy lại nhiều trường hợp nhất quán | Chọn rủi ro, review oracle và trường hợp mới |
| API/contract | Kiểm schema, trạng thái và điều kiện | Xác nhận ý nghĩa nghiệp vụ và phiên bản contract |
| Performance | Tạo tải, thu metric, so sánh | Thiết kế mô hình tải đại diện, diễn giải tác động |
| Security scanning | Tìm mẫu lỗ hổng đã biết | Đánh giá exploitability, logic nghiệp vụ và false positive |
| Visual/UI | So sánh ảnh và trạng thái | Đánh giá nội dung, khả năng sử dụng và accessibility thực tế |
| Monitoring | Cảnh báo bất thường | Điều tra, quyết định ứng phó và chấp nhận rủi ro |

## 10. Feedback loop sau phát hành: kết nối Agile với vận hành

Agile không dừng ở lúc nhóm demo increment. Phản hồi từ production giúp kiểm tra giả định và hiểu hành vi người dùng thực.

### 10.1. Shift-left và shift-right

- **Shift-left:** đưa hoạt động làm rõ, review, kiểm thử và phân tích rủi ro sớm hơn trong vòng đời.
- **Shift-right:** quan sát, kiểm chứng và học từ hành vi hệ thống trong môi trường thật sau phát hành, với kiểm soát phù hợp.

Hai hướng bổ sung nhau. Shift-left không thể dự đoán mọi điều kiện production; shift-right không nên thay thế kiểm thử trước release.

Ví dụ:
- Trước release: test timeout, retry, phân quyền và migration trên staging.
- Sau release: theo dõi tỷ lệ giao dịch pending, lỗi callback, thời gian hoàn tất và ticket hỗ trợ.
- Khi có tín hiệu bất thường: giới hạn rollout, rollback/disable feature flag theo runbook, điều tra và bổ sung regression.

### 10.2. Canary, feature flag và rollout có kiểm soát

Một số kỹ thuật giúp giới hạn phạm vi khi triển khai:

- **Feature flag:** bật/tắt tính năng theo nhóm hoặc điều kiện.
- **Canary release:** triển khai cho một phần nhỏ lưu lượng/đối tượng rồi quan sát.
- **Progressive rollout:** tăng dần phạm vi khi các chỉ số và điều kiện đạt.
- **Rollback/roll-forward:** quay lại hoặc sửa tiếp theo quy trình đã chuẩn bị.

Các kỹ thuật này không tự động làm sản phẩm an toàn. Nhóm phải xác định metric, ngưỡng dừng, người trực, khả năng rollback, tác động dữ liệu và cách xử lý giao dịch đang dở dang.

### 10.3. Telemetry là một phần của khả năng nhận phản hồi

Một hệ thống khó quan sát sẽ làm vòng phản hồi chậm. Tùy rủi ro, cần:

- Log có cấu trúc và correlation ID.
- Metric về kết quả nghiệp vụ, không chỉ CPU/memory.
- Trace qua các dịch vụ.
- Cảnh báo có owner và runbook.
- Dashboard phân biệt lỗi thực, từ chối hợp lệ và traffic bất thường.
- Chính sách bảo vệ dữ liệu nhạy cảm và thời hạn lưu trữ.

Ví dụ, chỉ theo dõi HTTP 5xx sẽ bỏ sót trường hợp API trả 200 nhưng order vẫn pending lâu bất thường. Cần metric nghiệp vụ như **thời gian từ PaymentRequested đến trạng thái cuối**, tỷ lệ giao dịch chưa đối soát và số giao dịch bị lặp.

## 11. Đo hiệu quả của vòng phản hồi

Không có một chỉ số duy nhất thể hiện chất lượng Agile testing. Cần kết hợp thời gian, độ tin cậy, rủi ro và kết quả sản phẩm.

| Chỉ số | Ý nghĩa | Cần đọc cùng |
|---|---|---|
| **Feedback latency** | Thời gian từ thay đổi đến tín hiệu kiểm thử có ích | Loại test, mức độ rủi ro và thời gian triage |
| **Build/CI duration** | Thời gian pipeline cung cấp kết quả | Queue time, tỷ lệ flaky, phạm vi test |
| **Change failure rate** | Tỷ lệ thay đổi triển khai gây cần rollback/hotfix/incident theo định nghĩa nhóm | Quy mô thay đổi, mức độ phát hiện, cửa sổ đo |
| **Defect escape** | Defect được phát hiện sau khi phát hành | Severity, mức sử dụng, telemetry và cách báo cáo |
| **Lead time for change** | Thời gian từ thay đổi được đưa vào dòng phát triển đến khi triển khai theo định nghĩa | Approval, dependency, batch size |
| **Flaky test rate** | Tỷ lệ test có kết quả không ổn định | Nguyên nhân, mức ảnh hưởng CI, rủi ro sản phẩm |
| **Risk coverage** | Rủi ro trọng yếu có bằng chứng kiểm chứng phù hợp | Trọng số, tiêu chí bắt buộc, phần chưa kiểm |
| **MTTR/restore time** | Thời gian phục hồi dịch vụ theo định nghĩa vận hành | Severity, loại incident, mức tự động hóa |
| **Rework** | Công việc phải làm lại do sai lệch hoặc thiếu thông tin | Loại nguyên nhân, thay đổi scope và độ phức tạp |

### 11.1. Ví dụ đo feedback latency

Giả sử nhóm ghi nhận:
- Commit được tạo lúc 09:10.
- CI bắt đầu lúc 09:12.
- Unit/contract test kết thúc lúc 09:16.
- Kết quả fail được thông báo lúc 09:17.
- Developer xác định nguyên nhân lúc 09:25.

Có thể đo:
- Queue time: 2 phút.
- Execution time: 4 phút.
- Notification delay: 1 phút.
- Thời gian đến chẩn đoán: 15 phút từ commit.

Những số liệu này giúp xác định nút thắt: runner thiếu tài nguyên, test chạy chậm hay triage thiếu log. Không nên tối ưu execution time nếu queue time hoặc thời gian tìm nguyên nhân mới là vấn đề lớn.

### 11.2. Không biến metric thành mục tiêu sai lệch

Các chỉ số có thể bị “chơi” nếu dùng đơn lẻ:

- **Số test pass:** có thể tăng bằng cách viết assertion yếu.
- **Số bug tìm được:** có thể tăng bằng cách tách ticket nhỏ hoặc ghi cả lỗi test.
- **Coverage code:** không chứng minh assertion kiểm hành vi quan trọng.
- **Tốc độ release:** có thể tăng nếu bỏ kiểm thử rủi ro.
- **Tỷ lệ defect thấp:** có thể do thiếu telemetry hoặc ít người dùng báo lỗi.
- **Thời gian CI thấp:** có thể do bỏ test sâu khỏi pipeline.

Dùng metric để đặt câu hỏi và cải thiện hệ thống, không dùng nó làm thước đo năng suất cá nhân hoặc bằng chứng chất lượng duy nhất.

## 12. Ví dụ xuyên suốt: một sprint phát triển chức năng coupon

### 12.1. Mục tiêu sprint

Nhóm muốn khách hàng áp mã coupon cho đơn đủ điều kiện, hiểu rõ lý do khi mã bị từ chối và không bị áp dụng trùng khi gửi lại request.

Acceptance criteria minh họa:

- Đơn từ 500.000 đồng trở lên được giảm 10% nếu coupon còn hạn và khách còn lượt.
- Đơn dưới ngưỡng bị từ chối với thông báo phù hợp.
- Coupon hết hạn/hết lượt không được áp dụng.
- Retry cùng ý định không tạo thay đổi hoặc giao dịch trùng.
- Tổng tiền và trạng thái đơn nhất quán theo quy tắc đã duyệt.

### 12.2. Các vòng phản hồi trong sprint

| Thời điểm | Hoạt động | Phản hồi | Điều chỉnh có thể xảy ra |
|---|---|---|---|
| Refinement | BA/PO/QA viết ví dụ 499.999, 500.000, 500.001 | Phát hiện mơ hồ về ngưỡng | Chốt quy tắc trước khi code |
| Planning | Chia story theo hành vi có thể hoàn tất | Phát hiện phụ thuộc coupon service | Đặt lịch sandbox, chuẩn bị mock |
| Development | Unit test cho tính giảm | Test biên fail | Sửa điều kiện trước khi PR |
| Pull request | Review + CI | Contract test phát hiện response thiếu error code | Cập nhật API contract và test |
| Integration | Test coupon hết hạn và retry | Callback trễ làm trạng thái chưa rõ | Bổ sung test state/timeout |
| Sprint review | Demo và người dùng thử thông báo | Người dùng không hiểu “coupon không khả dụng” | Điều chỉnh nội dung và hành vi UI |
| Retrospective | Xem thời gian chờ sandbox | Dependency làm chậm feedback | Tạo stub/contract test sớm, giữ slot sandbox |

Nhóm không đợi đến cuối sprint mới biết yêu cầu ngưỡng chưa rõ. Mỗi vòng tạo một loại bằng chứng và có người chịu trách nhiệm xử lý.

### 12.3. Một test case trọng yếu

**TC-COUPON-BOUNDARY-01 – Áp mã tại đúng ngưỡng**

| Trường | Nội dung |
|---|---|
| Tiền điều kiện | Coupon còn hạn, khách còn lượt, giỏ không có sản phẩm bị loại trừ. |
| Input | Tổng đủ điều kiện trước giảm = 500.000 VND; coupon giảm 10%. |
| Action | Gửi yêu cầu áp coupon và xác nhận tính lại đơn. |
| Expected output | Kết quả chấp nhận; giảm 50.000 VND theo quy tắc minh họa. |
| Expected state | Coupon usage được ghi theo đúng quy tắc; order total = 450.000 VND; không tạo trạng thái trùng. |
| Expected side effects | Event/notification theo contract đúng một lần; không capture tiền nếu luồng chưa tới bước thanh toán. |
| Bằng chứng | API response, order readback, coupon usage, event trace, correlation ID. |

Sau đó bổ sung test 499.999 VND và 500.001 VND để kiểm hai phía biên. Một test đơn lẻ ở đúng ngưỡng chưa đủ chứng minh toàn bộ phân vùng.

## 13. Khi vòng phản hồi bị nghẽn

### 13.1. Dấu hiệu thường gặp

- Tester chỉ nhận story sau khi developer tuyên bố code hoàn tất.
- PR tồn đọng lâu vì thiếu reviewer.
- CI thường xuyên đỏ do test flaky hoặc môi trường.
- Sandbox dùng chung, không có lịch hoặc dữ liệu bị xung đột.
- Bug được tìm thấy nhưng không có owner triage.
- UAT diễn ra sát release, không còn thời gian sửa và retest.
- Test report chỉ ghi pass/fail mà không có log/trace.
- Production có incident nhưng không cập nhật test hồi quy.

### 13.2. Tìm nút thắt trước khi thêm công cụ

Hãy đo thời gian theo từng đoạn:

1. Thời gian chờ trước khi bắt đầu review.
2. Thời gian từ commit đến CI start.
3. Thời gian pipeline chạy.
4. Thời gian từ fail đến khi có người triage.
5. Thời gian chờ môi trường/dữ liệu/đối tác.
6. Thời gian từ fix đến retest/regression.
7. Thời gian chờ quyết định nghiệp vụ hoặc release.

Nếu thời gian lớn nhất là **chờ sandbox**, mua thêm test runner không giải quyết được. Nếu nguyên nhân là **test thiếu oracle**, tối ưu pipeline không giúp expected đúng hơn. Nếu **không có người quyết định**, nhóm cần làm rõ quyền và trách nhiệm.

### 13.3. Cải thiện từng bước

- Chuẩn hóa acceptance criteria và ví dụ trước development.
- Chia story nhỏ, tích hợp thường xuyên.
- Tự động hóa test nhanh và đáng tin ở tầng phù hợp.
- Cô lập dữ liệu, cải thiện setup và cleanup.
- Tăng khả năng quan sát để triage nhanh.
- Đặt lịch và owner cho dependency bên ngoài.
- Giữ dung lượng sprint cho sửa lỗi và regression.
- Đưa incident/feedback production trở lại backlog và test basis.
- Đánh giá lại DoD khi defect lặp lại hoặc rủi ro thay đổi.

Không cần triển khai tất cả cùng lúc. Chọn nút thắt có tác động lớn, thử cải tiến trong một hoặc hai sprint, rồi đo xem vòng phản hồi có thực sự tốt hơn không.

## 14. Những ngộ nhận thường gặp về Agile testing

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Agile thì không cần test plan.” | Cần kế hoạch vừa đủ theo phạm vi, rủi ro, nguồn lực và quyết định. |
| “Tester phải kiểm tra sau khi developer xong.” | Tester có thể tham gia từ refinement, thiết kế và trong development. |
| “Whole team quality nghĩa là không cần QA chuyên môn.” | QA vẫn đóng góp kỹ năng kiểm thử chuyên sâu; trách nhiệm chất lượng được chia sẻ. |
| “Sprint ngắn nghĩa là test phải nông.” | Có thể kiểm thử sâu theo rủi ro, chia lát và dùng nhiều vòng phản hồi. |
| “CI xanh nghĩa là có thể release.” | CI chỉ chứng minh các kiểm tra đã cấu hình đạt trong phạm vi; còn UAT, security, operations và rủi ro khác. |
| “Mọi test phải tự động.” | Chọn automation theo tính lặp lại, oracle, chi phí và giá trị; exploratory vẫn cần con người. |
| “Không được ghi defect vào cuối sprint.” | Defect phải được ghi và ưu tiên minh bạch; nhóm quyết định xử lý trong sprint hay backlog tiếp theo theo rủi ro. |
| “Không release được mỗi sprint nghĩa là chưa Agile.” | Có thể tích hợp và kiểm thử liên tục dù release cần cổng kiểm soát riêng. |
| “Feedback càng nhanh càng tốt trong mọi trường hợp.” | Cần cân bằng tốc độ, độ tin cậy và mức rủi ro; kiểm thử chuyên sâu có thể cần nhiều thời gian. |
| “Definition of Done chỉ là checklist của QA.” | DoD là tiêu chuẩn chung của nhóm/tổ chức, gồm nhiều khía cạnh chất lượng và vận hành. |

## 15. Bài thực hành: rút ngắn vòng phản hồi cho nhóm đặt lịch

### Bối cảnh

Một nhóm phát triển ứng dụng đặt lịch khám theo sprint hai tuần. Hiện tại:

- PO viết story đầu sprint.
- Developer hoàn thành code vào ngày 8.
- Tester bắt đầu test từ ngày 9.
- Sandbox thanh toán chỉ được chuẩn bị ngày 10.
- UAT diễn ra ngày 11.
- Một lỗi callback được phát hiện ngày 12; không còn thời gian regression.
- CI chỉ chạy build và unit test; integration test được chạy thủ công.
- Nhóm thường xuyên mang story chưa hoàn tất sang sprint sau.

### 15.1. Nhiệm vụ

1. Chỉ ra ít nhất năm nguyên nhân khiến feedback đến muộn.
2. Thiết kế lại hoạt động refinement và planning để làm rõ test basis, rủi ro và dependency.
3. Đề xuất các vòng phản hồi ở cấp commit, PR, tích hợp, sprint và sau release.
4. Xác định trách nhiệm PO/BA, developer, QA, SRE và người dùng đại diện.
5. Đề xuất Definition of Done tối thiểu phù hợp cho story đặt lịch/thanh toán.
6. Nêu cách xử lý test flaky hoặc sandbox bị chặn.
7. Chọn ba chỉ số để đánh giá cải tiến trong hai sprint tiếp theo.
8. Giải thích vì sao chạy thêm E2E test vào ngày 9 chưa chắc giải quyết nút thắt.

### 15.2. Gợi ý đáp án

**Nguyên nhân feedback muộn:**

- Tester tham gia quá trễ.
- Acceptance criteria thiếu trường hợp callback/timeout.
- Sandbox và dữ liệu được chuẩn bị sát cuối sprint.
- CI thiếu integration/contract test.
- Story quá lớn, chỉ tích hợp khi gần hoàn tất.
- Không dành thời gian fix/retest/regression.
- UAT và dependency chưa được đặt lịch sớm.

**Cải tiến refinement/planning:**

- Viết ví dụ trạng thái đặt lịch và thanh toán, bao gồm timeout, retry, hủy.
- BA/PO xác nhận oracle và tiêu chí; QA tìm rủi ro và test condition.
- Developer làm rõ API/contract và khả năng quan sát.
- SRE chuẩn bị sandbox, callback, log và quyền từ đầu.
- Chia story thành lát dọc có thể demo/test.
- Đưa automation, exploratory, UAT và regression vào ước lượng.

**Các vòng phản hồi:**

- Commit: lint, unit test và static analysis.
- PR: review, contract test, security checks phù hợp.
- Tích hợp: integration test với sandbox/stub có kiểm soát.
- Sprint: exploratory, demo, UAT và triage hằng ngày.
- Sau release: theo dõi callback delay, lịch pending, lỗi trùng và hỗ trợ.

**DoD mẫu:** code review đạt; unit test phù hợp; contract/integration test trọng yếu đạt; acceptance criteria có bằng chứng; không còn defect nghiêm trọng chưa được xử lý/chấp nhận theo thẩm quyền; log/trace đủ; tài liệu hỗ trợ và rollback được cập nhật khi cần.

**Sandbox bị chặn:** giữ trạng thái blocked, ghi dependency và owner; dùng contract test/mock để kiểm phần có thể kiểm; không tuyên bố đã xác minh tích hợp thật; sắp lịch sandbox và đánh giá rủi ro còn lại trước quyết định.

**Ba chỉ số gợi ý:** feedback latency từ commit đến kết quả CI; thời gian chờ môi trường/sandbox; defect escape hoặc callback failure sau release. Có thể thêm flaky rate và thời gian triage. So sánh cùng định nghĩa qua hai sprint và ghi thay đổi traffic/scope.

**Vì sao thêm E2E ngày 9 chưa chắc giải quyết:** E2E có thể chỉ chạy sau khi code hoàn tất, vẫn thiếu sandbox, expected hoặc thời gian fix. Nút thắt nằm ở refinement, dependency và tích hợp muộn; cần rút ngắn phản hồi ở nhiều tầng.

### Câu hỏi tự kiểm tra

1. Kiểm thử trong Agile khác mô hình test ở cuối như thế nào?
2. Một vòng phản hồi gồm những bước nào?
3. Vì sao feedback nhanh nhưng flaky có thể làm chất lượng quyết định giảm?
4. Whole-team quality có nghĩa mọi người có cùng trách nhiệm chuyên môn không?
5. Acceptance criteria khác Definition of Done ở đâu?
6. Vì sao chia story theo lát dọc có thể giúp kiểm thử sớm?
7. CI xanh chứng minh điều gì và không chứng minh điều gì?
8. Khi nào exploratory/manual test có giá trị hơn automation?
9. Shift-left và shift-right bổ sung nhau thế nào?
10. Vì sao không nên dùng số lượng test pass làm chỉ số chất lượng duy nhất?
11. Nếu sandbox bị chặn, nhóm nên báo cáo và điều chỉnh ra sao?
12. Sprint Review và Retrospective tạo hai loại phản hồi khác nhau như thế nào?

**Định hướng trả lời:** (1) Hoạt động kiểm thử được đưa vào toàn bộ vòng phát triển, nhận phản hồi sớm và liên tục. (2) Thực hiện, quan sát, đánh giá, điều chỉnh. (3) Tín hiệu không đáng tin khiến nhóm mất thời gian triage hoặc bỏ qua lỗi thật. (4) Chất lượng được chia sẻ nhưng vai trò vẫn có chuyên môn và trách nhiệm riêng. (5) Acceptance criteria thuộc story; DoD là chuẩn hoàn tất chung. (6) Mỗi lát tạo hành vi có thể chạy, test và nhận phản hồi. (7) Chỉ các kiểm tra đã cấu hình đạt trên build/môi trường đó; không chứng minh mọi nhu cầu/rủi ro đã đạt. (8) Khi cần khám phá, đánh giá trải nghiệm hoặc oracle khó tự động hóa. (9) Shift-left phát hiện sớm; shift-right học từ hành vi thực và kiểm soát sau phát hành. (10) Assertion có thể yếu, test có thể trùng hoặc bỏ sót rủi ro. (11) Ghi blocked, dùng bằng chứng thay thế có giới hạn, đặt owner/deadline và đánh giá rủi ro. (12) Review nhận phản hồi về increment/sản phẩm; retrospective cải thiện cách làm của nhóm.

## 16. Checklist tổ chức kiểm thử trong một sprint

- [ ] Mục tiêu sprint và rủi ro sản phẩm được hiểu chung?
- [ ] Tester/QA tham gia refinement trước khi story được cam kết?
- [ ] Acceptance criteria có ví dụ, điều kiện biên và ngoại lệ?
- [ ] Story được chia đủ nhỏ để tích hợp và kiểm thử sớm?
- [ ] Test design, automation, exploratory và regression có trong kế hoạch?
- [ ] Developer có unit/component test phù hợp và review?
- [ ] CI cung cấp phản hồi nhanh, đáng tin và có bằng chứng?
- [ ] Test data, sandbox, quyền, môi trường và owner đã sẵn sàng?
- [ ] Flaky test, blocked test và defect có quy trình xử lý rõ?
- [ ] Definition of Done bao gồm tiêu chuẩn chất lượng phù hợp?
- [ ] Sprint Review có phản hồi từ stakeholder/người dùng phù hợp?
- [ ] Production feedback/monitoring được đưa trở lại backlog?
- [ ] Retrospective có hành động cải tiến vòng phản hồi với owner?
- [ ] Báo cáo phân biệt phạm vi đã kiểm, chưa kiểm và rủi ro còn lại?

---

**Ghi nhớ:** Trong Agile, kiểm thử là hoạt động liên tục của cả nhóm, bắt đầu từ làm rõ nhu cầu và kết thúc bằng việc học từ hành vi sản phẩm sau phát hành. **Vòng phản hồi ngắn** giúp phát hiện sai lệch gần thời điểm thay đổi, khoanh vùng nguyên nhân và điều chỉnh khi chi phí sửa còn thấp. Muốn vòng phản hồi có giá trị, nhóm cần tiêu chí rõ, test đáng tin, môi trường/dữ liệu sẵn sàng, phối hợp đúng vai trò và bằng chứng có thể hành động. Tốc độ chỉ có ý nghĩa khi đi cùng độ tin cậy và tập trung vào rủi ro quan trọng.
