# Quan hệ giữa hoạt động phát triển và hoạt động kiểm thử

Một nhóm phát triển ứng dụng đặt vé có thể hoàn thành giao diện chọn chỗ, API giữ ghế và dịch vụ thanh toán theo đúng kế hoạch. Nhưng nếu đến cuối dự án mới bắt đầu kiểm thử, nhóm có thể phát hiện rằng hai khách hàng cùng giữ được một ghế, callback thanh toán đến muộn làm đơn hàng sai trạng thái hoặc giờ khởi hành hiển thị nhầm múi giờ. Những vấn đề này không chỉ nằm ở một dòng mã: chúng có thể bắt nguồn từ yêu cầu, thiết kế, hợp đồng giữa các dịch vụ, dữ liệu, cấu hình và cách vận hành.

Vì vậy, **hoạt động kiểm thử cần được liên kết với hoạt động phát triển trong suốt vòng đời phát triển phần mềm (Software Development Life Cycle – SDLC)**. Khi nhóm làm rõ nhu cầu, người kiểm thử có thể tìm điểm mơ hồ; khi thiết kế kiến trúc, nhóm có thể đánh giá khả năng kiểm thử và rủi ro tích hợp; khi lập trình, review và unit test cung cấp phản hồi sớm; khi triển khai, smoke test và giám sát kiểm tra hành vi trong môi trường sử dụng.

Bài học thuộc chương **Kiểm thử trong SDLC** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Trọng tâm là mối quan hệ giữa từng hoạt động phát triển và hoạt động kiểm thử tương ứng, cách phối hợp theo mô hình vòng đời, cách duy trì phản hồi liên tục và cách dùng bằng chứng để quản lý chất lượng theo rủi ro.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích SDLC và vai trò của kiểm thử trong toàn bộ vòng đời phát triển.
2. Ghép các hoạt động phát triển như phân tích yêu cầu, thiết kế, lập trình, tích hợp, triển khai và vận hành với hoạt động kiểm thử phù hợp.
3. Phân biệt **giai đoạn SDLC**, **hoạt động kiểm thử** và **cấp độ kiểm thử**.
4. Mô tả mối liên hệ giữa phát triển và kiểm thử trong mô hình tuần tự, V-model, lặp/tăng trưởng, Agile và DevOps.
5. Giải thích cách áp dụng shift-left và shift-right mà vẫn duy trì kiểm soát chất lượng.
6. Xác định vai trò, sản phẩm công việc, điểm bàn giao và vòng phản hồi giữa developer, tester, product, operations và các bên liên quan.
7. Thiết lập truy vết, tiêu chí bắt đầu/kết thúc và bằng chứng kiểm thử cho từng phần việc.
8. Phân tích ví dụ xuyên suốt để đề xuất hoạt động kiểm thử phù hợp ở từng thời điểm của dự án.

## 2. SDLC là gì và kiểm thử nằm ở đâu?

**SDLC** là cách tổ chức các hoạt động để tạo, thay đổi, phát hành và duy trì một hệ thống phần mềm. Tùy tổ chức và mô hình, các hoạt động có thể gồm:

- Khám phá vấn đề, nhu cầu và tính khả thi.
- Thu thập, phân tích và quản lý yêu cầu.
- Thiết kế kiến trúc, giao diện, dữ liệu và thành phần.
- Lập trình và kiểm tra các thay đổi.
- Tích hợp các thành phần và dịch vụ.
- Kiểm thử hệ thống và đánh giá mức chấp nhận.
- Đóng gói, triển khai và phát hành.
- Vận hành, giám sát, hỗ trợ, sửa lỗi và cải tiến.

**Kiểm thử phần mềm** tạo bằng chứng về chất lượng và giúp phát hiện sai lệch so với yêu cầu, tiêu chí hoặc mục đích sử dụng. Kiểm thử bao gồm phân tích, thiết kế, chuẩn bị, thực thi, đánh giá kết quả và báo cáo; không chỉ là thao tác chạy chương trình.

Một quan niệm dễ gây vấn đề là coi kiểm thử như một công đoạn chỉ bắt đầu sau khi lập trình hoàn tất. Cách tổ chức đó làm phản hồi đến muộn: khi phát hiện yêu cầu mơ hồ hoặc thiết kế khó kiểm thử, nhiều phần phụ thuộc có thể đã được xây dựng. Thực tế, nhóm có thể kiểm thử hoặc đánh giá sản phẩm công việc **ngay khi sản phẩm đó được tạo ra**: yêu cầu có thể được review, thiết kế có thể được phân tích, mã có thể được kiểm tra tĩnh và thực thi bằng unit test.

### 2.1. Phát triển và kiểm thử cùng tạo ra bằng chứng

| Hoạt động phát triển | Câu hỏi chất lượng | Hoạt động kiểm thử/đánh giá phù hợp |
|---|---|---|
| Khám phá nhu cầu | Giải pháp có giải quyết đúng vấn đề không? | Phỏng vấn, quan sát, thử prototype, validation nhu cầu |
| Phân tích yêu cầu | Yêu cầu có rõ, đủ, nhất quán và kiểm chứng được không? | Review yêu cầu, phân tích rủi ro, tạo acceptance criteria |
| Thiết kế | Kiến trúc và luồng dữ liệu có đáp ứng yêu cầu không? | Review thiết kế, phân tích giao diện, threat modeling, thiết kế test |
| Lập trình | Mã có triển khai đúng logic và quy chuẩn không? | Review code, phân tích tĩnh, unit/component test |
| Tích hợp | Các thành phần trao đổi dữ liệu và phối hợp đúng không? | Integration test, contract test, kiểm tra lỗi phụ thuộc |
| Xây dựng hệ thống | Hành vi tổng thể có đáp ứng yêu cầu không? | System test, end-to-end, kiểm thử phi chức năng |
| Nghiệm thu | Sản phẩm có phù hợp nhu cầu và tiêu chí chấp nhận không? | Acceptance test, UAT, operational acceptance |
| Triển khai/vận hành | Bản phát hành có hoạt động an toàn trong môi trường thật không? | Smoke test, canary verification, giám sát, kiểm thử phục hồi theo kế hoạch |

Các hoạt động không nhất thiết diễn ra theo một đường thẳng hoặc do những người khác nhau thực hiện. Developer có thể viết unit test; tester có thể review yêu cầu; product owner có thể tham gia acceptance test; operations có thể cung cấp kịch bản phục hồi. Điều quan trọng là **trách nhiệm và bằng chứng được xác định**, không phải chức danh nào độc quyền thực hiện kiểm thử.

### 2.2. Sản phẩm công việc nào cũng có thể được đánh giá

Sản phẩm công việc (work product) không chỉ là phần mềm chạy được. Nó có thể là:

- User story, yêu cầu, acceptance criteria.
- Sơ đồ kiến trúc, thiết kế API, mô hình dữ liệu.
- Mã nguồn, cấu hình, script triển khai.
- Bộ test, test data, test script và tài liệu vận hành.
- Gói cài đặt, container image, bản phát hành.
- Dashboard, runbook và hướng dẫn xử lý sự cố.

Ví dụ, nếu API contract định nghĩa trường amount là số nguyên theo đơn vị đồng nhưng thiết kế client hiểu amount là số thập phân theo đơn vị nghìn đồng, nhóm có thể phát hiện sai lệch khi review contract **trước khi hai bên hoàn tất tích hợp**.

## 3. Liên kết từng hoạt động phát triển với kiểm thử

### 3.1. Khám phá nhu cầu và xác định phạm vi

Ở giai đoạn khám phá, nhóm tìm hiểu người dùng, vấn đề, mục tiêu, giới hạn và giá trị cần tạo ra.

Hoạt động kiểm thử/đánh giá phù hợp:

- Phỏng vấn và quan sát người dùng trong bối cảnh thực tế.
- Thử prototype hoặc mô hình quy trình để phát hiện hiểu nhầm sớm.
- Xác định tác vụ quan trọng và tiêu chí thành công của người dùng.
- Đánh giá rủi ro ban đầu: tiền, dữ liệu cá nhân, an toàn, gián đoạn và tuân thủ.
- Kiểm tra tính khả thi của các mục tiêu chất lượng.

**Đầu ra liên kết:** giả thuyết nhu cầu, nhóm người dùng, hành trình sử dụng, tiêu chí validation, danh sách rủi ro và các câu hỏi mở. Những đầu ra này trở thành căn cứ cho yêu cầu và kế hoạch kiểm thử.

Ví dụ, người dùng đặt vé cần biết **giờ địa phương tại ga khởi hành**, chứ không chỉ cần một timestamp hợp lệ. Phát hiện này có thể làm thay đổi yêu cầu hiển thị thời gian và kịch bản kiểm thử múi giờ.

### 3.2. Phân tích và đặc tả yêu cầu

Nhóm phân tích chức năng, quy tắc nghiệp vụ, dữ liệu, giao diện, hiệu năng, bảo mật và các ràng buộc khác.

Hoạt động kiểm thử phù hợp:

- Review yêu cầu về tính rõ ràng, đầy đủ, nhất quán và khả kiểm.
- Tách yêu cầu lớn thành test condition và acceptance criteria.
- Xác định test oracle, actor, tiền điều kiện, kết quả và ngoại lệ.
- Phân tích rủi ro để ưu tiên các điều kiện quan trọng.
- Thiết kế sớm test case, dữ liệu và phương pháp kiểm tra.
- Làm rõ những từ mơ hồ như “nhanh”, “an toàn”, “dễ dùng”, “ngay lập tức”.

**Đầu ra liên kết:** yêu cầu được review, câu hỏi đã giải quyết, acceptance criteria, ma trận truy vết ban đầu, test condition và danh sách rủi ro.

Nếu quy tắc giữ ghế ghi “ghế được giữ trong 10 phút” nhưng không nói tại đúng thời điểm 10 phút có được xác nhận hay không, review yêu cầu có thể phát hiện vấn đề trước khi code. Nhóm cần chốt ranh giới rồi mới viết expected cho ca kiểm thử.

### 3.3. Thiết kế kiến trúc và chi tiết

Hoạt động thiết kế xác định thành phần, giao diện, dữ liệu, trạng thái, bảo mật và cách các dịch vụ phối hợp.

Hoạt động kiểm thử/đánh giá phù hợp:

- Review sơ đồ kiến trúc, luồng dữ liệu và mô hình trạng thái.
- Kiểm tra API contract, kiểu dữ liệu, timeout, retry và xử lý lỗi.
- Phân tích khả năng kiểm thử: có thể quan sát trạng thái, tạo dữ liệu, điều khiển thời gian và reset môi trường không?
- Threat modeling và review phân quyền.
- Thiết kế integration test, system test và kiểm thử phi chức năng từ các phụ thuộc đã xác định.
- Xây dựng mock/stub hoặc test harness khi cần cô lập thành phần.

**Đầu ra liên kết:** quyết định thiết kế, interface contract, sơ đồ trạng thái, rủi ro kiến trúc, kế hoạch kiểm thử tích hợp và các ca thử dự kiến.

Ví dụ, thiết kế phải bảo đảm hai khách không thể xác nhận bán cùng một ghế. Nếu chỉ có thao tác “đọc ghế còn trống rồi ghi booking” mà không có cơ chế bảo vệ đồng thời, review kiến trúc có thể yêu cầu làm rõ ràng buộc dữ liệu hoặc giao dịch trước khi triển khai.

### 3.4. Lập trình và kiểm tra thành phần

Developer hiện thực thiết kế thành mã nguồn và cấu hình.

Hoạt động kiểm thử phù hợp:

- Review code theo yêu cầu, coding standard và rủi ro.
- Phân tích tĩnh, lint, kiểm tra kiểu và quét lỗi phù hợp.
- Unit test cho hàm/quy tắc logic.
- Component test với phụ thuộc giả lập hoặc test double.
- Kiểm tra lỗi, ngoại lệ, dữ liệu biên và nhánh điều kiện.
- Chạy test tự động trong CI khi thay đổi được gửi lên.

**Đầu ra liên kết:** mã đã review, kết quả phân tích tĩnh, unit/component test report, build và defect được ghi nhận.

Ví dụ, công thức giá vé có thể được kiểm tra ở unit level với các giá trị dưới, đúng và trên ngưỡng khuyến mãi. Test ở cấp thấp chạy nhanh và giúp định vị sai lệch gần với đoạn logic gây ra nó.

### 3.5. Tích hợp thành phần và dịch vụ

Sau khi thành phần riêng lẻ được tạo, nhóm kết nối API, cơ sở dữ liệu, hàng đợi, dịch vụ bên ngoài và các hệ thống phụ thuộc.

Hoạt động kiểm thử phù hợp:

- Integration test giữa các thành phần.
- Contract test để kiểm tra cấu trúc và kỳ vọng trao đổi dữ liệu.
- Kiểm tra mapping, đơn vị, định dạng, quyền và trạng thái.
- Mô phỏng timeout, lỗi mạng, retry, thông điệp lặp hoặc đến sai thứ tự.
- Kiểm thử giao dịch, tính nhất quán và xử lý đồng thời.

**Đầu ra liên kết:** kết quả contract/integration test, log/trace, bằng chứng trạng thái dữ liệu và danh sách defect tích hợp.

Một hàm thanh toán có thể pass unit test nhưng vẫn lỗi khi nhận callback hai lần từ cổng thanh toán. Chỉ kiểm thử tích hợp mới quan sát được cách dịch vụ thanh toán, đơn hàng và inventory phối hợp trong điều kiện đó.

### 3.6. Kiểm thử hệ thống

Khi các thành phần đã được tích hợp thành hệ thống, nhóm đánh giá hành vi tổng thể trong môi trường và cấu hình xác định.

Hoạt động kiểm thử phù hợp:

- Kiểm thử chức năng theo yêu cầu và luồng người dùng.
- Kiểm thử end-to-end qua các thành phần.
- Kiểm thử hiệu năng, tải, sức chịu đựng và khả năng phục hồi theo yêu cầu.
- Kiểm thử bảo mật, phân quyền, tương thích, usability và accessibility.
- Kiểm thử hồi quy theo tác động thay đổi.
- Kiểm tra dữ liệu, log, trạng thái và thông báo xuyên suốt luồng.

**Đầu ra liên kết:** system test report, kết quả đo phi chức năng, defect, RTM và đánh giá rủi ro còn lại.

System test cần môi trường phù hợp với mục tiêu. Ví dụ, kiểm thử hiệu năng trên máy local không chứng minh hệ thống đáp ứng tải production; kết luận phải gắn với cấu hình, dữ liệu, tải và phương pháp đo đã ghi.

### 3.7. Nghiệm thu và xác nhận sử dụng

Nghiệm thu đánh giá sản phẩm theo tiêu chí chấp nhận và mục đích nghiệp vụ. Người tham gia có thể là product owner, chuyên gia nghiệp vụ, người dùng đại diện hoặc operations.

Hoạt động phù hợp:

- Acceptance test theo tiêu chí đã duyệt.
- User Acceptance Testing (UAT) trong bối cảnh tác vụ nghiệp vụ.
- Operational acceptance: backup, monitoring, quyền, runbook, khôi phục và hỗ trợ.
- Kiểm tra yêu cầu hợp đồng hoặc quy định chuyên ngành nếu có.
- Thu phản hồi, quan sát tác vụ và đánh giá giới hạn chưa được xác minh.

**Đầu ra liên kết:** biên bản nghiệm thu, kết quả UAT, quyết định chấp nhận/rủi ro và danh sách điều kiện còn mở.

UAT không thay thế kiểm thử kỹ thuật. Người dùng có thể hoàn tất một giao dịch mẫu nhưng không thể từ đó chứng minh hệ thống không có race condition hoặc đáp ứng tải cao.

### 3.8. Triển khai, phát hành và vận hành

Sau khi phát hành, sản phẩm hoạt động trong môi trường thật với dữ liệu, tải, người dùng và phụ thuộc thực tế.

Hoạt động kiểm thử/đánh giá phù hợp:

- Kiểm tra deployment, cấu hình và smoke test sau phát hành.
- Canary hoặc progressive delivery với tiêu chí quan sát đã xác định.
- Synthetic monitoring và kiểm tra hành trình quan trọng theo lịch.
- Theo dõi log, metric, trace, lỗi, latency và hành vi người dùng.
- Kiểm thử backup/restore, failover và khôi phục theo kế hoạch được phê duyệt.
- Phân tích sự cố, post-incident review và bổ sung test hồi quy.

**Đầu ra liên kết:** release verification, dashboard, cảnh báo, incident report, dữ liệu vận hành và test case mới từ sự cố.

Giám sát production không có nghĩa tùy tiện thử các thao tác phá hoại trên dữ liệu thật. Kiểm thử vận hành phải có phạm vi, quyền, kế hoạch khôi phục và điều kiện an toàn phù hợp.

## 4. Bản đồ phát triển–kiểm thử trong toàn SDLC

| Hoạt động phát triển | Sản phẩm công việc | Hoạt động kiểm thử/đánh giá song hành | Bằng chứng/đầu ra |
|---|---|---|---|
| Khám phá nhu cầu | Problem statement, user journey, prototype | Nghiên cứu người dùng, thử tác vụ, phân tích rủi ro | Nhu cầu đã xác nhận, vấn đề UX, rủi ro |
| Phân tích yêu cầu | Requirement, user story, acceptance criteria | Review yêu cầu, kiểm tra tính khả kiểm, test analysis | Requirement review, câu hỏi được giải quyết, test condition |
| Thiết kế | Architecture, API/schema, state model | Design review, threat modeling, test design | Review findings, contract test design, risk assessment |
| Lập trình | Source code, configuration | Code review, static analysis, unit/component test | Review approval, analysis report, test result |
| Tích hợp | Integrated services, database, messaging | Integration/contract test, fault injection | Integration report, trace/log, defect |
| Xây dựng hệ thống | Build có thể triển khai | System, end-to-end, non-functional, regression test | System report, performance/security evidence |
| Nghiệm thu | Release candidate, tài liệu người dùng | Acceptance/UAT/operational acceptance | Sign-off, open risks, acceptance record |
| Phát hành | Release package, deployment config | Deployment check, smoke/canary verification | Release evidence, rollback readiness |
| Vận hành | Logs, metrics, incident, user feedback | Monitoring, synthetic test, recovery test, incident learning | SLO/operational report, post-incident action |

Một số hoạt động có thể lặp lại ở nhiều hàng. Ví dụ regression test được chạy sau sửa lỗi ở component, integration, system hoặc sau một bản phát hành. Bảng mô tả mối liên hệ phổ biến, không phải lịch trình cứng cho mọi dự án.

## 5. Mô hình V: liên kết hoạt động phát triển với kiểm thử

**V-model** minh họa mối liên hệ giữa các hoạt động đặc tả/thiết kế ở nhánh phát triển và các cấp độ kiểm thử ở nhánh xác minh/đánh giá. Ý tưởng quan trọng là **nghĩ về cách kiểm tra từ khi định nghĩa yêu cầu và thiết kế**, thay vì chờ đến lúc có code.

~~~mermaid
flowchart TB
    A["Nhu cầu và yêu cầu người dùng"] --> B["Yêu cầu hệ thống"]
    B --> C["Thiết kế kiến trúc"]
    C --> D["Thiết kế thành phần"]
    D --> E["Lập trình"]
    E --> F["Unit / Component test"]
    F --> G["Integration test"]
    G --> H["System test"]
    H --> I["Acceptance test / UAT"]
    I --> J["Nghiệm thu và phát hành"]
    A -. "Xác nhận nhu cầu" .-> I
    B -. "Tiêu chí hệ thống" .-> H
    C -. "Giao diện và tương tác" .-> G
    D -. "Logic thành phần" .-> F
~~~

Mối ghép thường được mô tả:

| Hoạt động phía phát triển | Hoạt động kiểm thử tương ứng thường gặp | Câu hỏi chính |
|---|---|---|
| Nhu cầu và yêu cầu người dùng | Acceptance test/UAT | Sản phẩm có phục vụ đúng mục đích sử dụng? |
| Yêu cầu hệ thống | System test | Hệ thống hoàn chỉnh có đáp ứng yêu cầu đã chỉ định? |
| Thiết kế kiến trúc | Integration test | Các thành phần có phối hợp đúng qua giao diện? |
| Thiết kế thành phần/chi tiết | Unit/component test | Logic của thành phần có đáp ứng thiết kế? |
| Mã nguồn | Review, phân tích tĩnh và test phù hợp | Mã có lỗi cấu trúc/logic nào có thể phát hiện sớm? |

**V-model là mô hình khái niệm, không phải quy tắc ghép một-một tuyệt đối.** UAT có thể kiểm tra cả yêu cầu hệ thống và nhu cầu nghiệp vụ; integration test có thể bắt đầu ngay khi có hai thành phần; unit test có thể được viết trước code theo TDD. Nhiều dự án hiện đại kết hợp cách tư duy V-model với vòng lặp ngắn và tự động hóa.

### 5.1. Lợi ích của việc thiết kế test sớm

- Phát hiện yêu cầu mơ hồ khi chi phí làm rõ còn thấp.
- Tạo test oracle và dữ liệu trước khi triển khai.
- Thiết kế kiến trúc có điểm quan sát và khả năng kiểm thử.
- Xác định sớm phụ thuộc môi trường, tài khoản, dữ liệu và dịch vụ ngoài.
- Giảm nguy cơ phát hiện lỗi tích hợp quá muộn.
- Có tiêu chí rõ để quyết định mức sẵn sàng của từng phần việc.

Thiết kế test sớm không có nghĩa phải viết hết mọi script trước khi code. Có thể bắt đầu bằng review, test condition, acceptance criteria và kế hoạch dữ liệu; chi tiết hóa khi hiểu biết về giải pháp tăng lên.

## 6. Kiểm thử trong các mô hình SDLC

Mối quan hệ giữa phát triển và kiểm thử thay đổi theo cách tổ chức vòng đời. Dù mô hình nào, kiểm thử vẫn cần có mục tiêu, bằng chứng và phản hồi.

### 6.1. Mô hình tuần tự (Waterfall)

Trong cách tiếp cận tuần tự, các giai đoạn thường được tổ chức thành các bước lớn: yêu cầu → thiết kế → xây dựng → kiểm thử → triển khai.

Kiểm thử có thể tham gia từ sớm qua review yêu cầu và thiết kế test, nhưng việc thực thi system test thường diễn ra sau khi phần mềm được xây dựng/tích hợp.

**Ưu điểm:** mốc, tài liệu và bàn giao có thể rõ; phù hợp khi yêu cầu tương đối ổn định và quy trình cần phê duyệt theo giai đoạn.

**Rủi ro:** nếu nhóm chỉ xem kiểm thử là giai đoạn cuối, sai lệch yêu cầu/thiết kế có thể được phát hiện muộn; thay đổi lớn sau đó tốn công sửa và kiểm tra lại.

### 6.2. V-model

V-model nhấn mạnh việc lập kế hoạch/thiết kế kiểm thử song hành với phân tích và thiết kế. Các cấp độ kiểm thử ở nhánh phải cung cấp bằng chứng cho các sản phẩm công việc ở nhánh trái.

**Phù hợp khi:** cần truy vết chặt, tiêu chí và hồ sơ rõ, có yêu cầu kiểm soát hoặc nghiệm thu theo mốc.

**Giới hạn:** nếu áp dụng máy móc, nhóm có thể tạo nhiều tài liệu nhưng ít phản hồi thực tế; cần cập nhật khi yêu cầu và kiến trúc thay đổi.

### 6.3. Mô hình lặp và tăng trưởng (Iterative/Incremental)

Sản phẩm được phát triển qua nhiều vòng lặp hoặc phần tăng trưởng. Mỗi vòng có thể gồm phân tích, thiết kế, code, kiểm thử và phản hồi.

Ví dụ, vòng đầu cung cấp tìm chuyến; vòng tiếp theo bổ sung chọn ghế; vòng sau thêm thanh toán và vé điện tử. Mỗi phần cần kiểm thử trong phạm vi riêng và hồi quy những chức năng đã có.

**Lợi ích:** nhận phản hồi sớm, điều chỉnh yêu cầu và kiểm thử từng phần có thể bàn giao.

**Thách thức:** tích lũy nợ kiểm thử, hồi quy rộng, dữ liệu dùng chung và phụ thuộc giữa các increment. Cần giữ test suite và truy vết qua các vòng.

### 6.4. Agile và Scrum

Trong Agile, nhóm làm việc theo vòng lặp ngắn, ưu tiên phần có giá trị, trao đổi thường xuyên và thích ứng với thay đổi. Kiểm thử diễn ra trong từng backlog item/sprint, không phải chờ đến một “sprint kiểm thử” tách biệt ở cuối.

Các hoạt động thường gặp:

- Refinement: review story, acceptance criteria và testability.
- Planning: xác định rủi ro, test effort, môi trường và tiêu chí hoàn thành.
- Trong sprint: developer viết unit test, tester phân tích và kiểm thử, nhóm review tích hợp.
- Definition of Done (DoD): xác định bằng chứng tối thiểu để coi một hạng mục hoàn tất.
- Sprint review: product owner/người liên quan đánh giá increment.
- Retrospective: cải tiến quy trình dựa trên defect, blocked test và phản hồi.

**Agile không có nghĩa bỏ tài liệu hoặc kiểm thử.** Tài liệu có thể gọn và sống cùng sản phẩm; những yêu cầu có rủi ro cao, hợp đồng hoặc tuân thủ vẫn cần hồ sơ và bằng chứng tương xứng.

### 6.5. DevOps và phân phối liên tục

DevOps tăng cường hợp tác giữa phát triển và vận hành, tự động hóa luồng xây dựng–kiểm tra–phát hành–giám sát.

Một pipeline có thể gồm:

~~~text
Commit / Pull Request
        |
        v
Build + lint + static analysis
        |
        v
Unit / component tests
        |
        v
Integration / contract tests
        |
        v
Package + security checks
        |
        v
Deploy to test / staging
        |
        v
System smoke + selected regression
        |
        v
Approval / release policy
        |
        v
Canary / production rollout
        |
        v
Monitoring + feedback + incident learning
~~~

Pipeline thực tế có thể song song hóa, phân tầng theo thời gian và rủi ro, hoặc có bước phê duyệt thủ công. Không nên đưa tất cả test end-to-end nặng vào mọi commit nếu chúng quá chậm/không ổn định; cần thiết kế tầng kiểm tra phù hợp và có cơ chế chạy test sâu hơn trước release.

### 6.6. So sánh cách kiểm thử theo mô hình

| Mô hình | Nhịp phát triển | Cách kiểm thử thường gặp | Điểm cần quản lý |
|---|---|---|---|
| Waterfall | Giai đoạn lớn, tuần tự | Review sớm, test plan, system/UAT theo mốc | Rủi ro phát hiện muộn, quản lý thay đổi |
| V-model | Đặc tả/thiết kế có liên kết với cấp độ test | Test được thiết kế song hành với từng lớp đặc tả | Truy vết, tiêu chí và bằng chứng |
| Iterative/Incremental | Nhiều vòng, mỗi vòng bổ sung chức năng | Test trong mỗi increment, regression liên tục | Tích hợp dần, nợ hồi quy |
| Agile/Scrum | Sprint ngắn, backlog thay đổi | Test trong từng story, DoD, review và retrospective | Phối hợp đa chức năng, testability, hồi quy |
| DevOps/Continuous Delivery | Pipeline và phát hành thường xuyên | Tự động hóa nhiều lớp, canary, monitoring | Độ tin cậy pipeline, vận hành và phản hồi production |

Không có mô hình nào tự động bảo đảm chất lượng. Kết quả phụ thuộc cách nhóm áp dụng, mức phù hợp với rủi ro, năng lực, công cụ và tính kỷ luật của hoạt động kiểm thử.

## 7. Shift-left và shift-right

### 7.1. Shift-left: đưa hoạt động kiểm thử sớm hơn

**Shift-left** là xu hướng đưa các hoạt động phát hiện/phòng ngừa lỗi về sớm hơn trong vòng đời:

- Review yêu cầu trước khi thiết kế.
- Thiết kế acceptance criteria và test condition trong refinement.
- Review kiến trúc, API và threat model trước khi tích hợp.
- Code review, phân tích tĩnh và unit test trong lúc phát triển.
- Chạy kiểm tra tự động ngay trong CI.

Lợi ích là phản hồi nhanh và giảm khoảng cách giữa nơi sai lệch được tạo ra với nơi nó được phát hiện. Tuy nhiên, shift-left không có nghĩa mọi vấn đề đều có thể tìm thấy trước khi chạy hệ thống; một số lỗi chỉ bộc lộ trong tích hợp, tải thực tế hoặc hành vi người dùng.

### 7.2. Shift-right: thu bằng chứng sau triển khai

**Shift-right** đưa kiểm tra/đánh giá vào môi trường gần thực tế hoặc production có kiểm soát:

- Monitoring và synthetic transaction.
- Canary release và theo dõi chỉ số trước khi mở rộng rollout.
- Feature flag để bật/tắt phạm vi chức năng.
- Kiểm tra phục hồi, failover hoặc resilience theo kế hoạch an toàn.
- Phân tích feedback, support ticket và incident.

Shift-right giúp phát hiện điều kiện không thể mô phỏng đầy đủ ở staging, nhưng phải có kiểm soát rủi ro, quyền, bảo vệ dữ liệu, rollback và kế hoạch xử lý sự cố. Không dùng khách hàng thật làm đối tượng thử nghiệm không kiểm soát.

### 7.3. Hai hướng bổ sung cho nhau

| Shift-left | Shift-right |
|---|---|
| Tập trung ngăn ngừa/phát hiện sớm | Tập trung quan sát hành vi trong vận hành |
| Review yêu cầu, thiết kế, code, unit/integration test | Monitoring, canary, synthetic, incident learning |
| Phản hồi gần thời điểm tạo thay đổi | Phản hồi từ điều kiện sử dụng thực |
| Có thể thiếu dữ liệu và độ phức tạp production | Có rủi ro tác động người dùng và dữ liệu thật |

Một chiến lược tốt kết hợp cả hai: giảm rủi ro trước phát hành và học từ bằng chứng vận hành để cải tiến yêu cầu, thiết kế và test suite.

## 8. Hoạt động kiểm thử xuyên suốt vòng đời

Kiểm thử thường được tổ chức thành các hoạt động liên kết. Chúng có thể lặp lại trong mỗi sprint hoặc increment:

1. **Test planning:** xác định mục tiêu, phạm vi, phương pháp, nguồn lực, lịch, rủi ro và tiêu chí.
2. **Test monitoring and control:** theo dõi tiến độ, kết quả, rủi ro, thay đổi và điều chỉnh kế hoạch.
3. **Test analysis:** xem test basis để xác định test condition và ưu tiên.
4. **Test design:** chuyển condition thành test case, test data, oracle và expected result.
5. **Test implementation:** chuẩn bị procedure, script, fixture, môi trường và dữ liệu.
6. **Test execution:** thực hiện, ghi actual, so sánh expected, phân loại kết quả và ghi defect.
7. **Test completion:** tổng hợp bằng chứng, báo cáo kết quả, lưu tài sản kiểm thử và bài học kinh nghiệm.

Không phải dự án nào cũng có bảy bước tuần tự tách biệt. Ví dụ trong sprint ngắn, analysis và design có thể diễn ra cùng refinement; execution chạy tự động nhiều lần; completion của một story không đồng nghĩa kiểm thử toàn bộ sản phẩm đã kết thúc.

### 8.1. Vòng phản hồi giữa development và testing

~~~mermaid
flowchart LR
    A["Yêu cầu / thay đổi"] --> B["Review và phân tích test"]
    B --> C["Thiết kế và lập trình"]
    C --> D["Unit / static checks"]
    D --> E["Tích hợp và system test"]
    E --> F["Đánh giá bằng chứng"]
    F --> G["Sửa lỗi / điều chỉnh yêu cầu"]
    G --> B
    F --> H["Phát hành có kiểm soát"]
    H --> I["Monitoring / feedback"]
    I --> G
~~~

Vòng phản hồi không chỉ chạy từ tester về developer. Defect có thể làm lộ yêu cầu mơ hồ cần product/BA giải quyết; vấn đề production có thể làm operations và kiến trúc sư thay đổi thiết kế; test không thể tái hiện có thể yêu cầu cải thiện logging hoặc khả năng quan sát.

### 8.2. Phân biệt hoạt động, cấp độ và loại kiểm thử

Ba cách phân loại thường bị nhầm:

- **Hoạt động trong quy trình kiểm thử:** planning, analysis, design, implementation, execution, completion.
- **Cấp độ kiểm thử:** component/unit, integration, system, acceptance.
- **Loại/đặc tính kiểm thử:** functional, performance, security, usability, compatibility, regression, exploratory, confirmation...

Ví dụ, một integration test về hiệu năng vẫn là kiểm thử ở **cấp integration**, có **loại phi chức năng (performance)**, và được thực hiện trong hoạt động **test execution**. Không nên xem ba nhóm thuật ngữ là các giai đoạn thay thế nhau.

## 9. Vai trò và phối hợp trong nhóm

Chất lượng là trách nhiệm chung. Phân công có thể khác theo tổ chức, nhưng cần rõ ai cung cấp căn cứ, ai thực hiện và ai ra quyết định.

| Vai trò | Đóng góp trong phát triển | Đóng góp vào kiểm thử/chất lượng |
|---|---|---|
| Product Owner/Product Manager | Làm rõ mục tiêu, phạm vi và thứ tự ưu tiên | Xác nhận acceptance criteria, tham gia validation và quyết định nghiệp vụ |
| Business Analyst | Phân tích quy tắc và yêu cầu | Review tính khả kiểm, làm rõ expected, duy trì truy vết |
| Architect/Designer | Thiết kế kiến trúc, giao diện và dữ liệu | Review khả năng kiểm thử, rủi ro tích hợp, bảo mật và phục hồi |
| Developer | Hiện thực code, cấu hình và sửa defect | Code review, static analysis, unit/component test, hỗ trợ điều tra |
| Tester/QA | Phân tích rủi ro và góc nhìn chất lượng | Thiết kế, thực thi, đánh giá, báo cáo và tư vấn phạm vi |
| Operations/SRE | Triển khai, vận hành, giám sát | Operational acceptance, monitoring, resilience và incident learning |
| Security/Domain specialist | Xác định yêu cầu chuyên môn | Review threat/risk, kiểm tra chuyên biệt và xác nhận tiêu chí |
| Người dùng đại diện | Cung cấp bối cảnh và nhu cầu | Thử tác vụ, UAT/usability và phản hồi |

Tester không phải người duy nhất “chịu trách nhiệm chất lượng”, cũng không phải người nhận một sản phẩm hoàn chỉnh rồi mới tìm lỗi. Developer có trách nhiệm kiểm tra thay đổi của mình; product cần làm rõ nhu cầu; operations cần phản hồi về điều kiện vận hành.

### 9.1. Bàn giao cần kèm thông tin gì?

Khi một phần việc chuyển từ thiết kế sang phát triển, hoặc từ phát triển sang kiểm thử, nên có:

- Requirement/issue ID và phiên bản có hiệu lực.
- Phạm vi thay đổi và thành phần bị ảnh hưởng.
- Acceptance criteria và câu hỏi đã giải quyết.
- Build/commit, cấu hình, feature flag.
- Hướng dẫn thiết lập dữ liệu và môi trường.
- Test đã chạy, kết quả và giới hạn đã biết.
- Defect còn mở, workaround và rủi ro.

Bàn giao chỉ bằng câu “đã xong, bạn test đi” thường thiếu bối cảnh để tester biết expected và chọn phạm vi phù hợp.

## 10. Ví dụ xuyên suốt: phát triển tính năng đặt vé tàu

Giả sử nhóm xây tính năng tìm chuyến, chọn ghế, giữ chỗ, thanh toán và nhận vé điện tử. Hệ thống có web/mobile, dịch vụ inventory, booking, payment và notification. Các yêu cầu sau là **giả định dùng trong bài học**, không phải chính sách chung cho mọi hệ thống đặt vé.

### 10.1. Yêu cầu và rủi ro chính

| ID | Yêu cầu giả định | Rủi ro nếu sai |
|---|---|---|
| R-01 | Ghế được giữ trong 10 phút; tại hoặc sau thời điểm hết hạn, booking chưa thanh toán không được xác nhận ghế | Giữ ghế quá hạn, khách khác không mua được hoặc xác nhận ghế không hợp lệ |
| R-02 | Một ghế trên một chuyến không thể được bán thành công cho hai booking | Bán trùng ghế |
| R-03 | Retry cùng khóa idempotency không tạo lần thu tiền/vé thứ hai | Thu tiền trùng hoặc phát hành vé trùng |
| R-04 | Giá vé 450.000đ, phí dịch vụ 20.000đ; SAVE10 giảm 10% trên giá vé, tối đa 30.000đ | Tính sai số tiền |
| R-05 | Khách chỉ xem được vé thuộc tài khoản mình, trừ vai trò được cấp quyền rõ | Lộ dữ liệu hành khách |
| R-06 | Tìm chuyến đạt p95 ≤ 2 giây ở tải 100 request/giây trong 10 phút trên môi trường đã thống nhất | Trải nghiệm chậm, không đáp ứng tải |
| R-07 | Giờ khởi hành được hiển thị đúng theo múi giờ địa phương đã xác định | Khách hiểu sai giờ và lỡ chuyến |

R-01 đến R-07 cần được đưa vào test basis, risk register và ma trận truy vết. Nếu chủ sở hữu thay đổi thời hạn giữ chỗ, cách tính tiền hoặc ngưỡng tải, các test liên quan phải được đánh giá tác động.

### 10.2. Mỗi hoạt động phát triển kéo theo hoạt động kiểm thử nào?

| Thời điểm phát triển | Việc nhóm thực hiện | Việc kiểm thử/đánh giá song hành | Kết quả cần giữ |
|---|---|---|---|
| Khám phá | Phỏng vấn khách, xác định hành trình mua vé | Thử prototype, quan sát cách hiểu giờ và giá | Vấn đề UX, tiêu chí tác vụ, rủi ro |
| Yêu cầu | Chốt R-01…R-07 | Review điều kiện hết hạn, retry, quyền, p95 | Acceptance criteria, open questions |
| Thiết kế | Chọn cách phối hợp inventory/payment | Review state model, API contract, concurrency và idempotency | Sơ đồ, contract, test design |
| Code | Viết hàm tính giá, kiểm tra hạn giữ | Unit test, code review, static analysis | Test report, review findings |
| Tích hợp | Nối booking với inventory và payment | Integration/contract test, callback lặp, timeout | Log/trace, trạng thái cuối, defect |
| System | Hoàn tất luồng mua vé | E2E, security, performance, timezone, regression | System test report, bằng chứng đo |
| Acceptance | Chuẩn bị release candidate | UAT và operational acceptance | Biên bản, rủi ro còn lại |
| Release | Triển khai từng phần | Smoke/canary, theo dõi lỗi và latency | Release verification |
| Vận hành | Hỗ trợ khách và xử lý sự cố | Monitoring, synthetic, post-incident test | Incident learning và test hồi quy mới |

### 10.3. Phát hiện sai lệch ngay từ yêu cầu

Trong yêu cầu R-01, nếu câu “giữ trong 10 phút” chưa quy định tại đúng thời điểm hết hạn, tester ghi câu hỏi:

**Q-01:** Nếu giữ lúc 10:00:00 UTC, thao tác xác nhận lúc 10:10:00 UTC có được chấp nhận không?

Chủ sở hữu nghiệp vụ xác nhận: tại đúng mốc hết hạn, giữ chỗ đã hết hiệu lực. Nhóm cập nhật acceptance criteria và thiết kế:

| Test ID | Thời điểm xác nhận | Expected |
|---|---|---|
| TC-HOLD-01 | 10:09:59 UTC | Có thể tiếp tục xác nhận nếu các điều kiện khác đúng |
| TC-HOLD-02 | 10:10:00 UTC | Không được xác nhận ghế đã hết hạn |
| TC-HOLD-03 | 10:10:01 UTC | Không được xác nhận |

Nhóm có thể review điều kiện thời gian trước khi code; developer viết unit test với fake clock; integration test xác minh inventory trả ghế về khả dụng. Đây là ví dụ một yêu cầu được kiểm tra ở nhiều thời điểm/cấp độ.

### 10.4. Phát hiện vấn đề ở thiết kế và tích hợp

Trong design review, tester/architect hỏi: “Nếu hai khách cùng đọc trạng thái ghế là available trước khi một người ghi booking thì sao?”. Nhóm nhận ra kiểm tra trạng thái ở tầng ứng dụng chưa đủ. Thiết kế cần cơ chế bảo đảm chỉ một giao dịch xác nhận thành công cho cùng ghế/chuyến.

Khi tích hợp, test gửi hai request gần như đồng thời và kiểm tra:

- Tối đa một booking được xác nhận cho ghế đó.
- Không có hai vé có hiệu lực cho cùng ghế/chuyến.
- Request còn lại nhận phản hồi đúng contract.
- Trạng thái inventory và booking nhất quán.

Unit test cho hàm kiểm tra ghế còn trống không thể thay thế phép thử đồng thời ở cấp tích hợp.

### 10.5. Phát hiện vấn đề khi vận hành

Sau phát hành, dashboard cho thấy latency tìm chuyến tăng cao vào giờ cao điểm. Nhóm điều tra dữ liệu metric, trace và cấu hình; sau khi khắc phục, bổ sung test hiệu năng và điều kiện cảnh báo vào pipeline/monitoring. Nếu sự cố liên quan cache hoặc dữ liệu thực tế, test data và môi trường staging cũng cần được xem xét để tăng tính đại diện.

Vòng đời kiểm thử không dừng ở sign-off. **Bằng chứng vận hành trở lại làm đầu vào cho phân tích yêu cầu, thiết kế, test case và quyết định phát hành tiếp theo.**

## 11. Môi trường, dữ liệu và công cụ xuyên SDLC

### 11.1. Môi trường phát triển và kiểm thử

Các môi trường thường gặp:

- **Local/developer:** chạy unit/component test và kiểm tra nhanh thay đổi.
- **CI:** môi trường tự động cho build, static checks và test lặp lại.
- **Integration:** kết nối các thành phần hoặc dịch vụ thử nghiệm.
- **Staging/pre-production:** cấu hình gần production để kiểm tra hệ thống và release candidate.
- **Production:** môi trường thật; kiểm tra/giám sát theo quyền, phạm vi và kiểm soát an toàn.

Không phải mọi dự án đều có đủ các môi trường này hoặc đặt tên giống nhau. Điều quan trọng là ghi rõ **môi trường nào đại diện cho điều kiện nào** và giới hạn của kết luận.

### 11.2. Quản lý test data

Dữ liệu cần phù hợp với test condition:

- Dữ liệu hợp lệ điển hình để kiểm tra luồng chính.
- Dữ liệu biên và không hợp lệ để kiểm tra ràng buộc.
- Trạng thái trước/sau để kiểm tra chuyển trạng thái.
- Tài khoản và vai trò khác nhau để kiểm tra quyền.
- Dữ liệu đồng thời/lặp để kiểm tra race condition và idempotency.
- Dữ liệu có kích thước và phân phối đại diện cho test hiệu năng.

Cần có cách seed/reset, cô lập test, kiểm soát dữ liệu dùng chung và bảo vệ dữ liệu nhạy cảm. Nếu test thất bại vì fixture sai hoặc dữ liệu đã bị test khác thay đổi, đó có thể là lỗi môi trường/test artifact chứ chưa chắc là defect sản phẩm.

### 11.3. Công cụ nên hỗ trợ quy trình, không thay thế tư duy

Một nhóm có thể dùng:

- Công cụ quản lý yêu cầu, backlog và truy vết.
- Hệ thống quản lý test case/test run.
- Công cụ review code, static analysis và kiểm tra bảo mật.
- Framework unit, API, integration, UI và performance test.
- CI/CD pipeline để chạy kiểm tra theo sự kiện.
- Log, metric, trace và dashboard để điều tra sau phát hành.

Công cụ giúp lặp lại, lưu bằng chứng và chia sẻ trạng thái. Chúng không tự xác định yêu cầu đúng, expected đáng tin hay rủi ro nào quan trọng nhất. Các quyết định đó cần người có hiểu biết nghiệp vụ và kỹ thuật.

## 12. Tiêu chí bắt đầu và kết thúc hoạt động kiểm thử

### 12.1. Entry criteria

Trước khi bắt đầu một hoạt động kiểm thử, cần xác định điều kiện tối thiểu phù hợp với phạm vi, chẳng hạn:

- Test basis và acceptance criteria đã có phiên bản rõ.
- Build/commit đúng được cung cấp.
- Môi trường, quyền và dịch vụ phụ thuộc sẵn sàng.
- Dữ liệu thử được chuẩn bị và có thể reset.
- Test procedure, oracle và công cụ đo đã sẵn sàng.
- Các defect/blocker khiến phép thử vô nghĩa đã được xử lý hoặc ghi nhận.

Entry criteria không phải lý do trì hoãn vô hạn. Nếu một điều kiện chưa đạt, đánh giá mức ảnh hưởng và quyết định có thể chạy phần độc lập nào, phần nào phải BLOCKED.

### 12.2. Exit criteria

Điều kiện kết thúc cần dựa trên mục tiêu và rủi ro:

- Các test ưu tiên cao đã thực thi hoặc có quyết định xử lý rõ.
- Kết quả pass/fail/blocked/not run được báo cáo đầy đủ.
- Defect nghiêm trọng được xử lý hoặc rủi ro được người có thẩm quyền chấp nhận.
- Yêu cầu quan trọng có bằng chứng truy vết.
- Kết quả phi chức năng được đo trong điều kiện đã thống nhất.
- Có đánh giá rủi ro còn lại, phương án rollback/giám sát khi phát hành.

Không nên đặt tiêu chí “không còn bất kỳ defect nào” như một bảo đảm tuyệt đối. Nhóm cần nêu defect đã biết, ảnh hưởng, workaround, người quyết định và điều kiện theo dõi.

### 12.3. Definition of Done trong nhóm Agile

Definition of Done (DoD) là tập tiêu chí chung để xác định một increment hoặc hạng mục đã hoàn tất theo mức chất lượng thống nhất. Một DoD minh họa có thể gồm:

- Acceptance criteria được review và xác minh.
- Code review hoàn tất.
- Unit/component test liên quan pass.
- Integration test phù hợp đã chạy.
- Không còn defect nghiêm trọng chưa có quyết định xử lý.
- Tài liệu/API/schema và logging được cập nhật.
- Yêu cầu bảo mật và accessibility áp dụng đã được kiểm tra.

DoD phải phù hợp với sản phẩm và tổ chức. Với rủi ro cao, có thể cần bằng chứng bổ sung; không nên sao chép một DoD chung mà bỏ qua nghĩa vụ chuyên ngành.

## 13. Đo lường và phản hồi chất lượng

Chỉ số cần giúp nhóm ra quyết định và cải tiến, không chỉ tạo báo cáo đẹp.

| Chỉ số | Có thể cho biết | Cần thận trọng |
|---|---|---|
| Tỷ lệ test pass | Phần ca đã chạy đạt trong một tập xác định | Không nói gì về test chưa chạy hoặc oracle sai |
| Thời gian phản hồi test/CI | Tốc độ nhận phản hồi | Pipeline nhanh nhưng bỏ test quan trọng không phải cải tiến chất lượng |
| Defect leakage | Defect được phát hiện muộn hoặc sau phát hành theo định nghĩa nhóm | Phụ thuộc mức sử dụng và cách ghi nhận |
| Defect reopen rate | Vấn đề bị mở lại sau khi sửa | Cần hiểu nguyên nhân và độ phức tạp, không chỉ nhìn phần trăm |
| Thời gian từ phát hiện đến khắc phục | Khả năng phản ứng và xử lý | Cần phân biệt thời gian chờ, điều tra và sửa |
| Flaky test rate | Mức không ổn định của test suite | Có thể do test, môi trường hoặc sản phẩm; cần phân loại |
| SLO/production signals | Hành vi hệ thống trong vận hành | Phải hiểu phạm vi, mẫu, điều kiện và nguồn metric |

Không dùng số bug để đánh giá cá nhân theo cách khiến nhóm che giấu lỗi. Không dùng tỷ lệ pass đơn lẻ để quyết định phát hành. Kết hợp **bằng chứng kiểm thử, mức rủi ro, trạng thái defect và tín hiệu vận hành**.

## 14. Những sai lầm khi liên kết phát triển và kiểm thử

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ bắt đầu test sau khi code xong | Yêu cầu/thiết kế sai được phát hiện muộn | Review và thiết kế test song hành với yêu cầu, kiến trúc |
| Xem tester là người duy nhất chịu trách nhiệm chất lượng | Developer/product/operations không chủ động kiểm tra phần việc của mình | Phân vai rõ và chia sẻ trách nhiệm |
| Nhầm cấp độ test với giai đoạn SDLC | Bỏ sót test phù hợp hoặc tổ chức cứng nhắc | Phân biệt hoạt động, cấp độ và loại kiểm thử |
| Chỉ dùng unit test | Bỏ sót lỗi giao tiếp, trạng thái và vận hành | Bổ sung integration/system/acceptance theo rủi ro |
| Chỉ dùng end-to-end test | Test chậm, khó chẩn đoán, dễ phụ thuộc môi trường | Kết hợp test ở nhiều cấp độ |
| Tự động hóa mọi thứ mà không có oracle | Script chạy nhưng không chứng minh yêu cầu | Làm rõ test basis, expected và lợi ích bảo trì |
| Không kiểm thử thay đổi yêu cầu | Test cũ không còn phù hợp hoặc thiếu hồi quy | Impact analysis và cập nhật RTM/test suite |
| Coi staging giống production tuyệt đối | Bỏ qua khác biệt tải, dữ liệu, quyền và cấu hình | Ghi giới hạn môi trường và dùng monitoring/canary |
| Coi monitoring là thay thế test trước phát hành | Người dùng có thể gặp lỗi có thể phát hiện sớm | Kết hợp shift-left với shift-right |
| Không học từ incident | Cùng defect tái diễn | RCA, bổ sung test và cải tiến quy trình |

## 15. Bài tập thực hành

### Bài 1 – Ghép hoạt động phát triển và kiểm thử

Ghép mỗi hoạt động với cách đánh giá phù hợp:

1. Viết yêu cầu “API phải phản hồi nhanh”.
2. Thiết kế hai dịch vụ booking và payment.
3. Viết hàm tính giảm giá.
4. Kết nối booking với cổng thanh toán.
5. Phát hành bản mới cho một phần người dùng.

**Gợi ý:**

- (1) Review tính khả kiểm, làm rõ tải/ngưỡng/percentile và thiết kế performance test.
- (2) Review kiến trúc/contract, phân tích timeout, retry, idempotency và thiết kế integration test.
- (3) Code review, static analysis, unit test với oracle độc lập và giá trị biên.
- (4) Contract/integration test, mô phỏng callback lặp và timeout.
- (5) Smoke/canary verification, theo dõi metric và tiêu chí rollback.

### Bài 2 – Xác định hoạt động kiểm thử sớm

Yêu cầu: “Ghế được giữ trong 10 phút.” Hãy nêu ba câu hỏi cần được trả lời trong giai đoạn yêu cầu và hai hoạt động có thể làm trước khi code.

**Gợi ý:** Hỏi tại đúng 10 phút có còn hiệu lực không, đồng hồ/múi giờ nào được dùng, xử lý thanh toán đang chờ ra sao. Hoạt động sớm: review yêu cầu/acceptance criteria và xây state model/test condition với các mốc trước–đúng–sau hạn.

### Bài 3 – Chọn cấp độ kiểm thử

Một test xác minh hai khách không thể mua cùng một ghế. Hãy giải thích vì sao unit test một hàm kiểm tra ghế trống chưa đủ và đề xuất cấp độ phù hợp.

**Gợi ý:** Race condition có thể xuất hiện giữa hai request và lúc ghi dữ liệu. Cần integration/concurrency test với hai phiên độc lập, quan sát trạng thái booking/inventory cuối cùng và bảo đảm tối đa một giao dịch thành công.

### Bài 4 – Phân biệt V-model và Agile

Một nhóm dùng sprint hai tuần nhưng vẫn review yêu cầu, thiết kế test trước khi code, chạy unit test trong CI và UAT theo increment. Cách làm này có mâu thuẫn với tư duy V-model không?

**Gợi ý:** Không nhất thiết. V-model mô tả liên kết giữa sản phẩm đặc tả/thiết kế và hoạt động kiểm thử tương ứng; Agile tổ chức công việc theo vòng lặp và phản hồi ngắn. Có thể dùng tư duy truy vết của V-model trong một quy trình Agile.

### Bài 5 – Shift-left hay shift-right?

Phân loại hoạt động:

1. Review API contract trước khi triển khai.
2. Chạy unit test trong pull request.
3. Theo dõi latency sau canary release.
4. Phân tích incident và bổ sung regression test.
5. Thử prototype với người dùng trước khi xây giao diện thật.

**Đáp án tham khảo:** (1), (2), (5) là các hoạt động đưa đánh giá sớm/shift-left; (3) là shift-right; (4) dùng bằng chứng vận hành để cải tiến và có thể tạo test chạy ở các vòng phát triển tiếp theo.

### Bài 6 – Đánh giá bàn giao

Developer gửi tin: “Feature xong rồi, tester test giúp.” Hãy nêu ít nhất sáu thông tin nên có trong bàn giao để tester thực hiện hiệu quả.

**Gợi ý:** Requirement/issue ID, acceptance criteria, phạm vi thay đổi, build/commit, môi trường/cấu hình, dữ liệu và tài khoản, test đã chạy, defect đã biết, phụ thuộc và giới hạn còn lại.

## 16. Checklist liên kết phát triển và kiểm thử

- [ ] Nhu cầu và người dùng mục tiêu được làm rõ trước khi chốt giải pháp.
- [ ] Yêu cầu có tiêu chí chấp nhận, nguồn và phiên bản; điểm mơ hồ được theo dõi.
- [ ] Review thiết kế xem xét giao diện, dữ liệu, bảo mật, trạng thái và khả năng kiểm thử.
- [ ] Developer thực hiện review code, phân tích tĩnh và unit/component test phù hợp.
- [ ] Integration test kiểm tra contract, retry, timeout, đồng thời và tính nhất quán theo rủi ro.
- [ ] System test bao phủ hành trình và thuộc tính chất lượng quan trọng.
- [ ] Acceptance/UAT đánh giá tiêu chí nghiệp vụ và mục đích sử dụng.
- [ ] Release có smoke/canary check, monitoring và phương án xử lý sự cố.
- [ ] Test basis, dữ liệu, môi trường, build và kết quả có thể truy vết.
- [ ] Có entry/exit criteria và cách phân loại PASS/FAIL/BLOCKED/NOT RUN.
- [ ] Defect và incident tạo phản hồi để cập nhật yêu cầu, thiết kế và test suite.
- [ ] Rủi ro còn lại được báo cáo và người có thẩm quyền quyết định chấp nhận.

## 17. Ghi nhớ

Hoạt động phát triển và hoạt động kiểm thử **liên kết với nhau trong suốt SDLC**. Khi nhu cầu được khám phá, nhóm đánh giá tính phù hợp; khi yêu cầu được viết, nhóm review tính khả kiểm và thiết kế test; khi kiến trúc được tạo, nhóm xem xét giao diện và rủi ro; khi code được viết, nhóm review, phân tích tĩnh và chạy unit test; khi tích hợp và triển khai, nhóm kiểm tra hành vi xuyên thành phần và trong môi trường thực tế; khi vận hành, monitoring và incident cung cấp bài học cho vòng phát triển tiếp theo.

V-model nhấn mạnh liên kết giữa đặc tả/thiết kế với các cấp độ kiểm thử; Agile tổ chức phản hồi trong vòng lặp ngắn; DevOps mở rộng tự động hóa và phản hồi tới triển khai/vận hành. Shift-left và shift-right bổ sung cho nhau: phát hiện sớm và học từ điều kiện sử dụng thực tế.

Một quy trình tốt không chỉ hỏi **“đã test ở cuối chưa?”** mà hỏi **“mỗi sản phẩm công việc được đánh giá bằng cách nào, bằng chứng ở đâu, ai phản hồi, rủi ro nào còn lại và kết quả vận hành quay lại cải tiến ra sao?”**. Đó là cách biến kiểm thử thành một phần liên tục của phát triển và duy trì phần mềm.
