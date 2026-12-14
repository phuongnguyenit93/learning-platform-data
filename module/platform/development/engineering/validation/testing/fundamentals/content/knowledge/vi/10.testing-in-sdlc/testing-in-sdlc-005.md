# Dịch chuyển phản hồi sớm (shift left) và những việc có thể làm trước khi chạy mã

> **Kiểm thử trong SDLC** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Dịch chuyển phản hồi sớm (*shift left*) là cách đưa tư duy chất lượng và hoạt động kiểm thử vào những thời điểm sớm hơn trong vòng đời phát triển phần mềm. Nhóm có thể xem xét yêu cầu, phân tích rủi ro, kiểm tra thiết kế, tạo tiêu chí chấp nhận, chuẩn bị dữ liệu và môi trường ngay cả khi chưa có mã thực thi. Mục tiêu là phát hiện sự mơ hồ và vấn đề sớm, giảm chi phí làm lại và chuẩn bị tốt hơn cho kiểm thử động về sau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của **shift left** trong vòng đời phát triển phần mềm (SDLC) và lý do phản hồi sớm có giá trị.
2. Phân biệt kiểm thử tĩnh, kiểm thử động và các hoạt động bảo đảm chất lượng có thể thực hiện trước khi chạy mã.
3. Nêu những việc có thể làm từ giai đoạn ý tưởng, yêu cầu, thiết kế đến trước khi có bản build.
4. Thực hiện review yêu cầu, phân tích rủi ro, làm rõ khả năng kiểm thử và xây dựng tiêu chí chấp nhận.
5. Chuyển yêu cầu thành điều kiện kiểm thử, test case sơ bộ, dữ liệu, môi trường và chiến lược kiểm thử.
6. Phối hợp giữa product, developer, tester, UX, vận hành và bảo mật để xử lý vấn đề sớm.
7. Nhận diện giới hạn của shift left và tránh hiểu nhầm rằng kiểm thử trước khi chạy mã có thể thay thế kiểm thử động.
8. Lập một kế hoạch phản hồi sớm phù hợp với quy mô, rủi ro và mô hình phát triển.

## 1. Tình huống mở đầu: phát hiện sai yêu cầu trước khi viết mã

Một nhóm phát triển ứng dụng thương mại điện tử nhận yêu cầu:

> “Đơn hàng từ 1.000.000 đồng trở lên được miễn phí vận chuyển.”

Lập trình viên chuẩn bị triển khai và dự kiến dùng điều kiện so sánh tổng tiền. Người kiểm thử tham gia buổi refinement và đặt câu hỏi:

- Tổng tiền được tính trước hay sau giảm giá?
- Phí vận chuyển được xét theo tổng tiền hàng hay tổng thanh toán?
- Đơn đúng 1.000.000 đồng có được miễn phí không?
- Quy tắc có áp dụng cho mọi khu vực giao hàng không?
- Khi người dùng đổi số lượng hoặc mã giảm giá ở màn hình thanh toán, phí có được tính lại không?

Nhờ câu hỏi này, nhóm nhận ra tài liệu chưa định nghĩa tổng tiền dùng để xét ngưỡng. Chủ sản phẩm xác nhận: tổng tiền hàng sau giảm giá, trước phí vận chuyển; giá trị bằng hoặc lớn hơn 1.000.000 đồng được miễn phí trong các khu vực đủ điều kiện.

Nhóm bổ sung tiêu chí chấp nhận và ví dụ dữ liệu trước khi viết mã. Tester có thể thiết kế sớm các trường hợp dưới ngưỡng, đúng ngưỡng và trên ngưỡng. Developer hiểu quy tắc rõ hơn, còn nhóm có cơ sở để kiểm tra sau khi có bản chạy.

Nếu đợi đến khi hoàn thành giao diện và backend mới hỏi những câu này, thay đổi có thể kéo theo sửa logic, API, dữ liệu, giao diện và test case. **Phản hồi sớm giúp giải quyết vấn đề khi nó còn nhỏ và ít phụ thuộc hơn.**

## 2. Shift left là gì?

**Shift left** là cách tiếp cận đưa các hoạt động kiểm thử, đánh giá chất lượng và phản hồi về các thời điểm sớm hơn trong SDLC, thay vì chỉ tập trung kiểm thử sau khi phát triển hoàn tất.

Trong sơ đồ vòng đời thường được vẽ từ trái sang phải, các hoạt động có thể đi từ:

`Ý tưởng → Yêu cầu → Thiết kế → Phát triển → Tích hợp → Kiểm thử hệ thống → Phát hành`

“Dịch chuyển sang trái” có nghĩa là bắt đầu đặt câu hỏi về chất lượng ngay ở các bước đầu, đồng thời chuẩn bị để kiểm tra hiệu quả ở những bước sau.

### 2.1. Shift left không chỉ là chạy test sớm

Một cách hiểu hẹp là chạy unit test ngay khi lập trình. Đó là một phần hữu ích, nhưng shift left rộng hơn:

- Review yêu cầu trước khi chốt.
- Phân tích rủi ro trước khi chọn giải pháp.
- Đánh giá khả năng kiểm thử của kiến trúc và thiết kế.
- Xây dựng tiêu chí chấp nhận và ví dụ trước khi code.
- Review tài liệu, sơ đồ, mô hình dữ liệu và hợp đồng API.
- Chuẩn bị test case, dữ liệu, môi trường và công cụ.
- Tự động hóa kiểm tra phù hợp trong quá trình tích hợp liên tục.
- Tham gia sớm của tester, bảo mật, vận hành và người dùng đại diện.

Những hoạt động này giúp phát hiện lỗi trong yêu cầu, thiết kế, giả định và kế hoạch trước khi chúng biến thành failure khi chạy phần mềm.

### 2.2. Vì sao gọi là “dịch chuyển”?

Trong cách làm truyền thống, một số nhóm chỉ bắt đầu kiểm thử sau khi nhận được bản build. Khi đó, lỗi trong yêu cầu hoặc thiết kế có thể đã lan sang nhiều phần của sản phẩm.

Shift left đưa hoạt động đánh giá lên sớm hơn trên trục thời gian:

~~~mermaid
flowchart LR
    A["Ý tưởng"] --> B["Yêu cầu"] --> C["Thiết kế"] --> D["Phát triển"] --> E["Tích hợp"] --> F["Phát hành"]
    A1["Đánh giá mục tiêu<br/>và nhu cầu"] -.-> A
    B1["Review yêu cầu<br/>và tiêu chí chấp nhận"] -.-> B
    C1["Review thiết kế<br/>và rủi ro"] -.-> C
    D1["Static analysis<br/>unit test"] -.-> D
    E1["Integration test<br/>regression"] -.-> E
    F1["System / acceptance<br/>và giám sát"] -.-> F
~~~

Sơ đồ minh họa các hoạt động có thể được đưa vào từng thời điểm. Trong thực tế, chúng lặp lại và có thể chạy song song; không phải mỗi hoạt động chỉ xảy ra một lần ở một giai đoạn.

### 2.3. Shift left không có nghĩa bỏ kiểm thử về sau

Có những vấn đề chỉ xuất hiện khi phần mềm thực thi hoặc khi nhiều thành phần tương tác:

- Race condition và xử lý đồng thời.
- Tích hợp với dịch vụ bên ngoài.
- Hiệu năng trong tải thực tế.
- Khác biệt giữa trình duyệt, thiết bị và môi trường.
- Hành vi phụ thuộc cấu hình, dữ liệu hoặc thời gian.
- Trải nghiệm thực tế của người dùng.

Review yêu cầu không thể chứng minh API đã hoạt động; unit test không chứng minh toàn bộ hệ thống tích hợp đúng. Shift left **bổ sung phản hồi sớm**, không thay thế kiểm thử động, kiểm thử hệ thống, acceptance test hay theo dõi sau phát hành.

## 3. Lợi ích của phản hồi sớm

### 3.1. Phát hiện mơ hồ trước khi thành mã

Một câu yêu cầu có thể được hiểu theo nhiều cách. Khi nhiều người đọc và review trước khi triển khai, nhóm có cơ hội thống nhất định nghĩa, dữ liệu, điều kiện biên và ngoại lệ.

Ví dụ, “người dùng có thể hủy đơn” cần làm rõ:

- Hủy ở trạng thái nào?
- Có giới hạn thời gian không?
- Nếu đơn đã thanh toán hoặc đã giao cho vận chuyển thì sao?
- Tiền được hoàn như thế nào?
- Người dùng nhận thông báo gì?

Càng làm rõ sớm, càng ít khả năng các thành phần triển khai những cách hiểu không tương thích.

### 3.2. Giảm chi phí làm lại

Khi vấn đề được phát hiện ở yêu cầu, nhóm có thể sửa câu chữ, ví dụ hoặc tiêu chí chấp nhận. Nếu phát hiện sau khi đã viết mã, xây API, cập nhật database, viết test và tích hợp, việc sửa có thể lan rộng.

Chi phí sửa lỗi phụ thuộc dự án, kiến trúc, quy trình và thời điểm; không có một tỷ lệ cố định đúng cho mọi tổ chức. Tuy nhiên, **phát hiện sớm thường giúp hạn chế số thành phần và sản phẩm công việc cần sửa**.

### 3.3. Tăng khả năng kiểm thử

Tester tham gia sớm có thể phát hiện yêu cầu không thể kiểm chứng:

- “Ứng dụng phải nhanh” nhưng không có ngưỡng thời gian.
- “Dữ liệu phải an toàn” nhưng không nêu vai trò, dữ liệu hoặc điều kiện bảo vệ.
- “Hệ thống hỗ trợ nhiều người dùng” nhưng không có mức tải mục tiêu.
- “Thông báo phải kịp thời” nhưng không định nghĩa thời gian hoặc điều kiện.

Nhóm có thể bổ sung tiêu chí quan sát/đo được, điều kiện môi trường và nguồn dữ liệu cần thiết.

### 3.4. Tạo sự thống nhất giữa các vai trò

Product, UX, developer, tester, security và operations có thể nhìn cùng một yêu cầu từ các góc độ khác nhau. Trao đổi sớm giúp lộ ra các giả định chưa được thống nhất:

- Product hiểu quy tắc nghiệp vụ.
- UX hiểu hành trình và trở ngại của người dùng.
- Developer hiểu giới hạn kỹ thuật và phụ thuộc.
- Tester hiểu khả năng kiểm chứng và các tình huống failure.
- Security xem xét lạm dụng, quyền và dữ liệu.
- Operations xem xét triển khai, giám sát và khôi phục.

Kết quả là nhóm có một căn cứ chung trước khi xây dựng.

### 3.5. Chuẩn bị kiểm thử liên tục

Khi test case, dữ liệu, môi trường và công cụ được chuẩn bị song song với phát triển, nhóm có thể thực thi sớm ngay khi thành phần sẵn sàng. Điều này giảm thời gian chờ ở cuối chu kỳ và hỗ trợ CI/CD.

## 4. Những hoạt động có thể làm trước khi chạy mã

Không phải mọi hoạt động trước khi chạy mã đều là kiểm thử theo cùng một nghĩa. Một số là **kiểm thử tĩnh**; một số là phân tích, thiết kế, chuẩn bị hoặc bảo đảm chất lượng giúp kiểm thử về sau hiệu quả hơn.

### 4.1. Làm rõ mục tiêu, người dùng và nhu cầu

Trước khi bàn về test case, nhóm cần biết sản phẩm đang giải quyết vấn đề gì.

Có thể thực hiện:

- Xác định người dùng mục tiêu và bên liên quan.
- Viết user journey hoặc use case.
- Quan sát quy trình hiện tại và các điểm khó khăn.
- Xác định mục tiêu kinh doanh và tiêu chí thành công.
- Ghi nhận giả định, ràng buộc và câu hỏi chưa có đáp án.
- Kiểm tra xem yêu cầu có phù hợp nhu cầu thật hay chỉ mô tả giải pháp đã chọn.

**Đầu ra có thể có:** problem statement, persona hoặc nhóm người dùng, journey map, use case, danh sách giả định và mục tiêu có thể đánh giá.

### 4.2. Review yêu cầu và user story

Review yêu cầu là một hoạt động kiểm thử tĩnh quan trọng. Người tham gia đọc và đánh giá tài liệu mà không cần chạy phần mềm.

Một yêu cầu tốt nên được xem xét theo các tiêu chí:

- **Đúng:** phản ánh nhu cầu hoặc quy tắc đã được xác nhận.
- **Rõ ràng:** tránh từ mơ hồ như “nhanh”, “thân thiện”, “dễ dàng” nếu không có cách diễn giải.
- **Đầy đủ:** có điều kiện, ngoại lệ, trạng thái và vai trò quan trọng.
- **Nhất quán:** không mâu thuẫn với yêu cầu khác.
- **Có thể kiểm chứng:** có thể xác định bằng chứng và kết quả mong đợi.
- **Có thể truy vết:** liên kết với mục tiêu, thiết kế và test.
- **Có thể thực hiện:** khả thi trong giới hạn kỹ thuật và tổ chức đã biết.

Ví dụ yêu cầu ban đầu:

> Hệ thống phải gửi email xác nhận nhanh chóng sau khi thanh toán.

Các câu hỏi review:

- “Nhanh chóng” là bao lâu trong điều kiện nào?
- Email được gửi khi giao dịch ở trạng thái nào?
- Nếu dịch vụ email tạm thời không khả dụng thì sao?
- Có gửi lại không, tối đa bao nhiêu lần?
- Người dùng có thể xem xác nhận trong ứng dụng trước khi email đến không?
- Email chứa thông tin nào và có dữ liệu nhạy cảm không?

Sau khi làm rõ, một tiêu chí có thể được viết:

> Khi giao dịch chuyển sang trạng thái “Đã thanh toán”, hệ thống tạo yêu cầu gửi email xác nhận trong vòng 60 giây trong điều kiện dịch vụ email hoạt động bình thường. Nếu gửi thất bại, sự kiện được ghi nhận để thử lại theo chính sách đã thống nhất.

Con số 60 giây chỉ là ví dụ; dự án thật cần chủ sản phẩm và các bên liên quan xác nhận.

### 4.3. Review acceptance criteria và ví dụ nghiệp vụ

Tiêu chí chấp nhận giúp thống nhất khi nào một user story được coi là đáp ứng.

Có thể dùng ví dụ theo cấu trúc Given–When–Then:

~~~gherkin
Feature: Mien phi van chuyen

  Scenario: Don hang dat dung nguong
    Given khu vuc giao hang duoc ap dung chinh sach
    And tong tien hang sau giam gia la 1000000 VND
    When khach xem tong tien thanh toan
    Then phi van chuyen bang 0 VND

  Scenario: Don hang thap hon nguong
    Given khu vuc giao hang duoc ap dung chinh sach
    And tong tien hang sau giam gia la 999999 VND
    When khach xem tong tien thanh toan
    Then phi van chuyen bang 30000 VND
~~~

Ví dụ này làm rõ hai trường hợp trước khi có mã. Nó cũng giúp developer và tester phát hiện nếu họ hiểu khác nhau về tổng tiền hoặc ngưỡng.

**Lưu ý:** Gherkin là cách diễn đạt tiêu chí/kịch bản, không phải bằng chứng hệ thống đã chạy đúng. Kịch bản cần được thực thi sau khi có đối tượng kiểm thử thích hợp.

### 4.4. Phân tích rủi ro sản phẩm sớm

Trước khi xây dựng, nhóm có thể hỏi điều gì có thể sai và hậu quả là gì:

- Sai số tiền hoặc trạng thái giao dịch.
- Người không có quyền truy cập dữ liệu.
- Mất dữ liệu khi cập nhật.
- Hệ thống không đáp ứng tải dự kiến.
- Người dùng không hoàn thành được tác vụ.
- Phụ thuộc ngoài không phản hồi.
- Cấu hình sai khi triển khai.

Với mỗi rủi ro, ghi khả năng xảy ra, tác động, mức ưu tiên, biện pháp giảm thiểu và bằng chứng cần có. Phân tích này giúp nhóm chọn thiết kế, test và nguồn lực phù hợp.

### 4.5. Review thiết kế và kiến trúc

Khi có sơ đồ hoặc bản thiết kế, nhóm có thể đánh giá:

- Ranh giới thành phần và trách nhiệm.
- Luồng dữ liệu và chuyển trạng thái.
- Giao diện giữa các dịch vụ.
- Xử lý timeout, retry, lỗi và phục hồi.
- Quyền truy cập và ranh giới tin cậy.
- Khả năng ghi log, quan sát và truy vết.
- Khả năng cấu hình, triển khai và rollback.
- Khả năng kiểm thử độc lập từng thành phần.

Ví dụ, trong thiết kế thanh toán, nếu không có mã giao dịch duy nhất hoặc cơ chế idempotency, việc ngăn thu tiền trùng sẽ khó khăn. Review kiến trúc sớm giúp nhóm cân nhắc giải pháp trước khi phụ thuộc vào nhiều thành phần.

### 4.6. Review mô hình dữ liệu và hợp đồng API

Trước khi API được triển khai, nhóm có thể kiểm tra schema và contract:

- Trường bắt buộc/tùy chọn.
- Kiểu dữ liệu, định dạng, giới hạn và quy tắc validation.
- Mã phản hồi thành công và lỗi.
- Cơ chế xác thực và phân quyền.
- Quy tắc tương thích phiên bản.
- Xử lý request lặp, timeout và dữ liệu không hợp lệ.

Một hợp đồng API rõ giúp các nhóm frontend/backend làm song song và tạo contract test khi có implementation. Tuy nhiên, contract đúng trên tài liệu chưa chứng minh dịch vụ thực tế tuân thủ nó; vẫn cần kiểm thử động.

### 4.7. Review giao diện và prototype

Prototype có thể được dùng để thử luồng người dùng trước khi hoàn thiện frontend:

- Người dùng có hiểu nhãn, thông báo và trạng thái không?
- Có biết bước tiếp theo là gì không?
- Luồng có quá nhiều bước hoặc yêu cầu thông tin không cần thiết không?
- Người dùng có thể thao tác bằng bàn phím hoặc công nghệ hỗ trợ không?
- Trên màn hình nhỏ, thông tin quan trọng có hiển thị được không?
- Khi xảy ra lỗi, thông báo có giúp người dùng phục hồi không?

Thử prototype là cách thu thập bằng chứng về trải nghiệm và validation. Nó không thay thế kiểm thử giao diện thật trên trình duyệt, thiết bị và dữ liệu thực tế.

### 4.8. Chuẩn bị chiến lược kiểm thử và test case sơ bộ

Ngay khi yêu cầu đủ rõ, tester có thể:

- Xác định đối tượng và phạm vi kiểm thử.
- Chọn cấp độ và loại kiểm thử.
- Xác định điều kiện, dữ liệu và expected result.
- Áp dụng phân vùng tương đương, giá trị biên, bảng quyết định hoặc chuyển trạng thái.
- Xác định test nào có thể tự động hóa.
- Liên kết test với yêu cầu và rủi ro.
- Xác định testware cần tạo và tiêu chí bắt đầu/kết thúc.

Test case có thể được cập nhật khi thiết kế và implementation thay đổi. Không nên coi bản test đầu tiên là bất biến nếu căn cứ đã đổi.

### 4.9. Chuẩn bị dữ liệu và môi trường

Dù chưa có mã, nhóm có thể xác định trước:

- Loại tài khoản và vai trò cần có.
- Bộ dữ liệu hợp lệ, biên, bất thường và dữ liệu lớn.
- Dữ liệu giả lập hay dữ liệu ẩn danh.
- Dịch vụ bên ngoài cần sandbox/mock.
- Cấu hình môi trường và phiên bản cần kiểm tra.
- Quy trình reset, seed và cleanup dữ liệu.
- Quyền truy cập, secret và cách bảo vệ thông tin.
- Công cụ log, trace và giám sát cần bật.

Chuẩn bị sớm không có nghĩa dữ liệu phải tạo ngay khi yêu cầu còn thay đổi. Có thể định nghĩa schema và quy tắc tạo dữ liệu trước, sau đó sinh dữ liệu khi build và môi trường sẵn sàng.

### 4.10. Chuẩn bị tự động hóa và pipeline

Trước khi tính năng hoàn thiện, nhóm có thể:

- Chọn framework và cấu trúc dự án test.
- Tạo skeleton test hoặc helper dùng chung.
- Xác định quy tắc naming, tagging và quản lý test.
- Chuẩn bị môi trường runner và quyền.
- Xác định kiểm tra nào chạy khi commit, khi merge và khi phát hành.
- Chuẩn bị báo cáo kết quả, lưu log và artifact.
- Thiết kế cách xử lý test không ổn định (flaky tests).

Không nên viết script tự động hóa dựa trên giao diện hoặc API chưa ổn định mà không tính đến chi phí bảo trì. Có thể bắt đầu bằng contract, test data và cấu trúc, rồi hoàn thiện khi implementation sẵn sàng.

## 5. Kiểm thử tĩnh và các hoạt động trước khi thực thi

**Kiểm thử tĩnh (static testing)** đánh giá sản phẩm công việc mà không cần thực thi phần mềm đang xét. Các kỹ thuật thường gặp gồm review và phân tích tĩnh.

### 5.1. Review

Review là việc một hoặc nhiều người kiểm tra sản phẩm công việc để tìm vấn đề, cải thiện chất lượng hoặc xác nhận tính phù hợp.

Sản phẩm có thể được review:

- Yêu cầu và user story.
- Acceptance criteria.
- Thiết kế kiến trúc, sơ đồ luồng và mô hình dữ liệu.
- Hợp đồng API.
- Kế hoạch kiểm thử và test case.
- Mã nguồn và cấu hình.
- Tài liệu hướng dẫn, quy trình vận hành.

Review có thể chính thức hoặc không chính thức. Mức độ hình thức phụ thuộc rủi ro, yêu cầu tuân thủ và chính sách tổ chức.

### 5.2. Phân tích tĩnh

Phân tích tĩnh dùng công cụ để xem xét mã nguồn hoặc sản phẩm công việc mà không chạy chương trình theo cách thực thi thông thường. Ví dụ:

- Lint và kiểm tra quy tắc coding.
- Phát hiện biến không dùng, cấu trúc đáng ngờ.
- Phân tích luồng dữ liệu và một số lỗi tiềm ẩn.
- Kiểm tra dependency hoặc cấu hình theo chính sách.
- Phát hiện một số vấn đề bảo mật trong mã.

Công cụ có thể tạo false positive hoặc bỏ sót vấn đề. Kết quả cần được xem xét theo ngữ cảnh và mức độ tin cậy.

### 5.3. Review và phân tích tĩnh khác nhau thế nào?

| Hoạt động | Cách thực hiện | Ví dụ |
| --- | --- | --- |
| Review | Con người đọc, thảo luận hoặc kiểm tra theo checklist | Review yêu cầu “thanh toán nhanh” để làm rõ ngưỡng thời gian |
| Static analysis | Công cụ phân tích cấu trúc hoặc quy tắc của sản phẩm công việc | Linter phát hiện biến chưa dùng hoặc quy tắc code không tuân thủ |
| Dynamic testing | Chạy phần mềm và quan sát hành vi | Gửi thanh toán sandbox và xác nhận trạng thái giao dịch |

Ba hoạt động bổ sung cho nhau. Review yêu cầu có thể phát hiện thiếu tiêu chí; static analysis có thể tìm vấn đề trong mã; dynamic testing quan sát hành vi khi chương trình thực thi.

## 6. Dịch chuyển phản hồi theo từng giai đoạn SDLC

### 6.1. Giai đoạn ý tưởng và khám phá

Câu hỏi trọng tâm: **Có đang giải quyết đúng vấn đề không?**

Việc có thể làm:

- Xác định nhóm người dùng và mục tiêu.
- Quan sát hành trình hiện tại.
- Phỏng vấn và thu thập phản hồi.
- Kiểm tra giả định về nhu cầu.
- Xác định rủi ro sản phẩm, an toàn, quyền riêng tư và vận hành.
- Thử prototype hoặc mô hình quy trình.

Đầu ra: problem statement, giả thuyết, user journey, rủi ro ban đầu và mục tiêu thành công.

### 6.2. Giai đoạn yêu cầu và phân tích

Câu hỏi trọng tâm: **Yêu cầu có rõ, đúng, nhất quán và kiểm chứng được không?**

Việc có thể làm:

- Review requirement/user story.
- Làm rõ điều kiện, ngoại lệ, vai trò và trạng thái.
- Viết acceptance criteria và ví dụ.
- Xác định test condition và truy vết.
- Phân tích rủi ro và ưu tiên.
- Làm rõ yêu cầu phi chức năng.

Đầu ra: yêu cầu được thống nhất, tiêu chí chấp nhận, test condition, risk list và câu hỏi đã xử lý.

### 6.3. Giai đoạn thiết kế

Câu hỏi trọng tâm: **Thiết kế có hỗ trợ mục tiêu và có thể kiểm thử được không?**

Việc có thể làm:

- Review kiến trúc và ranh giới thành phần.
- Kiểm tra luồng dữ liệu, trạng thái và xử lý lỗi.
- Review API contract, schema và mô hình dữ liệu.
- Đánh giá quyền, bảo mật, khả năng quan sát và phục hồi.
- Chuẩn bị test case, dữ liệu và môi trường.
- Thử prototype về khả dụng.

Đầu ra: thiết kế được review, câu hỏi/risks, test design, contract và kế hoạch tích hợp.

### 6.4. Giai đoạn phát triển

Câu hỏi trọng tâm: **Mỗi thay đổi có được kiểm tra ngay ở mức phù hợp không?**

Việc có thể làm:

- Code review.
- Static analysis và lint.
- Unit test.
- Component test.
- Contract test khi có implementation.
- Kiểm tra tự động trong CI.
- Chuẩn bị regression suite và test data.

Đầu ra: kết quả kiểm tra thành phần, log pipeline, defect và bằng chứng tích hợp ban đầu.

### 6.5. Giai đoạn tích hợp và kiểm thử hệ thống

Câu hỏi trọng tâm: **Các thành phần có phối hợp đúng trong hành vi đầu cuối không?**

Việc có thể làm:

- Integration test và system test.
- Kiểm thử chức năng và phi chức năng.
- Kiểm thử trên thiết bị, trình duyệt và môi trường đại diện.
- Kiểm thử lỗi, timeout, retry, đồng thời và phục hồi.
- Regression test.
- Acceptance test với bên liên quan.

Đầu ra: kết quả thực thi, defect report, mức bao phủ, đánh giá rủi ro và báo cáo kiểm thử.

### 6.6. Phát hành và vận hành

Câu hỏi trọng tâm: **Phiên bản triển khai thực tế có hoạt động đúng và có thể quan sát/khôi phục không?**

Việc có thể làm:

- Kiểm tra cấu hình triển khai và migration.
- Smoke test sau deploy.
- Kiểm tra health check, log, metric và alert.
- Theo dõi lỗi thực tế, phản hồi và hành vi người dùng.
- Kiểm tra rollback hoặc khôi phục theo kế hoạch.
- Cập nhật test basis và regression từ sự cố thực tế.

Đầu ra: xác nhận triển khai, số liệu vận hành, sự cố, bài học và cập nhật test.

~~~mermaid
flowchart TD
    A["Khám phá<br/>Mục tiêu, người dùng, giả thuyết"] --> B["Yêu cầu<br/>Review, tiêu chí, rủi ro"]
    B --> C["Thiết kế<br/>Architecture, API, prototype"]
    C --> D["Phát triển<br/>Review mã, static analysis, unit test"]
    D --> E["Tích hợp / hệ thống<br/>Integration, system, regression"]
    E --> F["Phát hành / vận hành<br/>Smoke, monitoring, feedback"]
    F -. "Sự cố và phản hồi" .-> A
    E -. "Failure hoặc thay đổi" .-> B
    D -. "Kết quả test" .-> C
~~~

Sơ đồ cho thấy phản hồi có thể quay lại nhiều giai đoạn. Một failure ở production có thể dẫn tới thay đổi yêu cầu, thiết kế, test case và quy trình, chứ không chỉ một bản sửa mã.

## 7. Ví dụ xuyên suốt: chuẩn bị kiểm thử tính năng thanh toán

### 7.1. Bối cảnh

Một website bán hàng bổ sung thanh toán trực tuyến. Yêu cầu ban đầu:

- Khách có thể thanh toán đơn hàng bằng thẻ.
- Khi thanh toán thành công, đơn được ghi nhận đã thanh toán.
- Khi thanh toán thất bại, đơn không được ghi nhận đã thanh toán.

Nếu chỉ đợi có bản build, nhóm có thể bắt đầu kiểm tra ba trường hợp cơ bản. Shift left khuyến khích làm rõ các điều kiện quan trọng trước đó.

### 7.2. Review yêu cầu

Nhóm đặt câu hỏi:

- Có trạng thái “đang xử lý” không?
- Nếu cổng thanh toán timeout thì trạng thái đơn là gì?
- Nếu cổng đã thu tiền nhưng phản hồi bị mất, hệ thống xử lý thế nào?
- Gửi lại yêu cầu có thể tạo giao dịch thứ hai không?
- Ai được xem thông tin giao dịch?
- Có lưu mã tham chiếu giao dịch không?

Sau khi thống nhất, nhóm bổ sung quy tắc: mỗi yêu cầu thanh toán có mã định danh duy nhất; thao tác lặp với cùng mã không được tạo thêm lần thu tiền; timeout được biểu diễn ở trạng thái chưa xác định cho đến khi đối soát.

Quy tắc cụ thể cần được chủ sản phẩm và kỹ thuật phê duyệt; đây là ví dụ minh họa, không phải chính sách bắt buộc cho mọi hệ thống.

### 7.3. Phân tích rủi ro trước khi code

| Rủi ro | Hậu quả | Phản hồi sớm |
| --- | --- | --- |
| Gửi yêu cầu lặp tạo giao dịch trùng | Khách bị thu tiền hai lần | Review thiết kế idempotency; xác định test case retry |
| Timeout nhưng giao dịch đã thành công | Trạng thái đơn và giao dịch không nhất quán | Làm rõ trạng thái trung gian, callback và đối soát |
| Người dùng xem giao dịch của người khác | Lộ dữ liệu | Review quyền và ranh giới truy cập; chuẩn bị test role |
| Số tiền gửi sang cổng khác tổng đơn | Thu sai tiền | Thống nhất nguồn dữ liệu tính tiền và kiểm tra contract |
| Callback giả mạo | Ghi nhận thanh toán sai | Review xác thực callback và kiểm tra chữ ký |

### 7.4. Thiết kế test trước khi có implementation

Có thể chuẩn bị các điều kiện:

1. Thanh toán thành công với dữ liệu hợp lệ.
2. Thanh toán bị từ chối.
3. Timeout khi chưa biết kết quả giao dịch.
4. Callback thành công đến trễ.
5. Gửi lặp cùng mã yêu cầu.
6. Gửi cùng mã yêu cầu với nội dung khác.
7. Người dùng không có quyền truy cập giao dịch.
8. Số tiền request khác số tiền đơn hàng.

Test case sơ bộ có thể mô tả tiền điều kiện, dữ liệu, bước và expected result dựa trên quy tắc đã phê duyệt. Các phần phụ thuộc contract/API có thể được hoàn thiện khi thiết kế được chốt.

### 7.5. Chuẩn bị môi trường và dữ liệu

Trước khi build sẵn sàng, nhóm có thể xác định:

- Tài khoản test và vai trò.
- Dữ liệu đơn hàng, tiền tệ, số tiền biên.
- Sandbox và cơ chế giả lập timeout/response.
- Callback URL, secret thử nghiệm và cách bảo vệ.
- Log, trace ID và correlation ID.
- Quy trình reset trạng thái đơn và giao dịch.
- Bộ test tự động cho các luồng ổn định.

Khi có build, nhóm chỉ cần xác minh môi trường và hoàn thiện test còn phụ thuộc implementation, thay vì bắt đầu chuẩn bị từ đầu.

## 8. Phối hợp giữa các vai trò khi shift left

Shift left hoạt động tốt khi kiểm thử không bị xem là công việc riêng của một bộ phận.

| Vai trò | Đóng góp trước khi có mã | Đóng góp khi có mã |
| --- | --- | --- |
| Product owner / nghiệp vụ | Làm rõ nhu cầu, quy tắc và ưu tiên | Xác nhận hành vi và acceptance criteria |
| Business analyst | Phân tích luồng, trạng thái và ngoại lệ | Làm rõ thay đổi, hỗ trợ truy vết |
| UX / designer | Prototype, review hành trình và khả dụng | Kiểm tra giao diện triển khai với thiết kế và người dùng |
| Developer / architect | Review khả thi, kiến trúc, contract và khả năng kiểm thử | Code review, unit/integration test, debug và sửa lỗi |
| Tester / QA | Review yêu cầu, phân tích rủi ro, thiết kế test và chuẩn bị | Thực thi, exploratory test, báo cáo và regression |
| Security specialist | Threat modeling, review quyền và dữ liệu | Kiểm tra bảo mật kỹ thuật và cấu hình |
| Operations / DevOps | Review triển khai, giám sát, khôi phục và môi trường | Pipeline, deploy, health check và monitoring |

Không phải dự án nào cũng cần đủ vai trò riêng biệt. Một người có thể đảm nhận nhiều trách nhiệm, nhưng các góc nhìn và quyết định cần thiết vẫn phải được xem xét.

### 8.1. Ba cách phối hợp hữu ích

**Three Amigos:** đại diện nghiệp vụ, phát triển và kiểm thử cùng trao đổi một user story để thống nhất hành vi, ví dụ và tiêu chí chấp nhận trước khi triển khai.

**Example Mapping:** dùng thẻ hoặc bảng để phân tách quy tắc, ví dụ, câu hỏi và giả định. Khi còn câu hỏi quan trọng, nhóm làm rõ trước khi coi story sẵn sàng.

**Review chéo:** người khác đọc yêu cầu, thiết kế, test case hoặc mã để phát hiện giả định và mâu thuẫn. Có thể thực hiện không chính thức trong nhóm hoặc theo quy trình review chính thức tùy rủi ro.

## 9. Shift left và tự động hóa

Tự động hóa có thể giúp phản hồi nhanh, nhưng cần chọn đúng lớp và thời điểm.

### 9.1. Những thứ có thể chuẩn bị sớm

- Framework và cấu trúc dự án test.
- Quy ước đặt tên, tag và phân nhóm.
- Cấu hình runner và pipeline.
- Test data factory hoặc seed script.
- Mock/stub cho phụ thuộc.
- Bộ kiểm tra contract.
- Báo cáo và lưu artifact.
- Cách quản lý secret, token và quyền.
- Chính sách retry, timeout và xử lý flaky test.

### 9.2. Chọn test phù hợp để tự động hóa

Có thể ưu tiên:

- Unit test cho logic nhỏ, ổn định.
- Contract test cho API và schema.
- Integration test cho tương tác quan trọng.
- Regression test lặp lại thường xuyên.
- Smoke test sau build/deploy.

Những việc cần phán đoán con người như khám phá trải nghiệm, review yêu cầu, đánh giá nội dung, quan sát người dùng và phân tích rủi ro không thể được thay thế hoàn toàn bằng script.

### 9.3. Kiểm tra sớm trong CI

Một pipeline minh họa:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Lint và static analysis"]
    B --> C["Unit tests"]
    C --> D["Build artifact"]
    D --> E["Contract / integration tests"]
    E --> F["Smoke test môi trường thử"]
    F --> G["Review kết quả và quyết định bước tiếp"]
~~~

Pipeline thực tế có thể chạy song song hoặc có thêm kiểm tra bảo mật, dependency, container và migration. Không nên coi pipeline xanh là bằng chứng duy nhất cho chất lượng toàn hệ thống; phạm vi test, môi trường và rủi ro còn lại vẫn cần được xem xét.

## 10. Giới hạn và hiểu lầm về shift left

### 10.1. “Kiểm thử sớm thì không cần kiểm thử muộn”

Sai. Review yêu cầu không phát hiện được race condition chỉ xuất hiện khi chạy đồng thời. Unit test không chứng minh tích hợp giữa nhiều dịch vụ. Prototype không chứng minh giao diện thật hoạt động trên mọi trình duyệt.

Cần kiểm thử phù hợp ở nhiều thời điểm và cấp độ.

### 10.2. “Càng nhiều tài liệu review càng tốt”

Không hẳn. Review hình thức quá nặng có thể làm chậm dự án và tạo tài liệu ít được dùng. Hãy chọn mức độ review theo rủi ro và mục đích. Một buổi trao đổi ngắn với ví dụ cụ thể đôi khi hiệu quả hơn một biểu mẫu dài.

### 10.3. “Tester phải tham gia mọi cuộc họp từ đầu”

Tester cần tham gia những cuộc trao đổi có liên quan đến rủi ro, khả năng kiểm thử và hành vi sản phẩm. Không cần tham dự mọi cuộc họp nếu không có đóng góp rõ ràng. Quan trọng là thông tin cần thiết được chia sẻ đúng lúc và tester có cơ hội làm rõ căn cứ.

### 10.4. “Viết test case trước code là đủ”

Test case sơ bộ có thể thay đổi khi thiết kế và yêu cầu được làm rõ. Nếu viết quá sớm trên căn cứ chưa ổn định, nhóm sẽ tạo nhiều testware phải sửa. Cần ghi giả định, phiên bản căn cứ và trạng thái chưa xác nhận.

### 10.5. “Shift left chỉ là trách nhiệm của QA”

Mỗi vai trò có thể góp phần:

- Product làm rõ giá trị và quy tắc.
- Developer xem xét tính khả thi và test ở mức đơn vị.
- Tester đặt câu hỏi và thiết kế đánh giá.
- UX kiểm tra hành trình.
- Security xem xét nguy cơ lạm dụng.
- Operations xem xét khả năng triển khai và phục hồi.

Chất lượng được xây dựng từ nhiều quyết định, không chỉ từ giai đoạn thực thi test.

### 10.6. “Không tìm thấy vấn đề trước khi code nghĩa là thiết kế an toàn”

Không. Review có giới hạn và phụ thuộc kỹ năng, thông tin và thời gian. Những phát hiện tĩnh cần được xác nhận bằng kiểm thử động khi có thể, cùng theo dõi trong vận hành.

## 11. Cách triển khai shift left trong một nhóm

Một nhóm không cần thay đổi toàn bộ quy trình cùng lúc. Có thể bắt đầu từ một vài thực hành có tác động rõ.

### Bước 1. Chọn điểm đau hiện tại

Xem defect nào thường được phát hiện muộn, yêu cầu nào hay phải sửa, test nào thường bị blocked hoặc tích hợp nào thường thất bại.

Ví dụ: nhiều lỗi do acceptance criteria thiếu trường hợp biên.

### Bước 2. Chọn một hoạt động sớm có thể cải thiện

Bắt đầu bằng review user story trước khi sprint, Three Amigos hoặc checklist testability. Không cần áp dụng đồng thời mọi kỹ thuật.

### Bước 3. Đặt tiêu chí rõ

Ví dụ một story chỉ được coi là sẵn sàng khi:

- Có mục tiêu và người dùng liên quan.
- Có quy tắc nghiệp vụ và điều kiện chính.
- Có acceptance criteria có thể kiểm chứng.
- Các câu hỏi rủi ro cao đã có người phụ trách.
- Phụ thuộc kỹ thuật đã được nhận diện.

Đây là ví dụ Definition of Ready; mỗi nhóm cần điều chỉnh theo cách làm và không dùng nó như thủ tục cứng gây trì hoãn vô lý.

### Bước 4. Chuẩn bị test song song

Trong lúc developer thiết kế hoặc xây dựng, tester có thể hoàn thiện test condition, test data, test environment và test procedure. Developer có thể bổ sung unit test và contract test.

### Bước 5. Đo hiệu quả bằng nhiều bằng chứng

Theo dõi:

- Số vấn đề yêu cầu/thiết kế phát hiện trước khi code.
- Tỷ lệ story phải làm rõ hoặc thay đổi sau khi phát triển.
- Thời gian từ khi phát hiện đến khi xử lý.
- Defect lọt sang môi trường sau.
- Tỷ lệ test bị blocked do môi trường/dữ liệu.
- Thời gian phản hồi của pipeline.
- Chất lượng và mức bao phủ rủi ro.

Không nên dùng một chỉ số như số bug tìm thấy sớm để đánh giá cá nhân hoặc kết luận toàn bộ quy trình tốt hơn. Số bug tăng có thể do nhóm review tốt hơn hoặc phạm vi rộng hơn.

### Bước 6. Cải tiến liên tục

Sau mỗi iteration hoặc release, xem hoạt động nào giúp phát hiện vấn đề sớm, hoạt động nào tốn công nhưng ít giá trị, và rủi ro nào vẫn lọt. Điều chỉnh checklist, tiêu chí, testware và cách phối hợp.

## 12. Bài thực hành: dịch chuyển phản hồi cho tính năng đặt lại mật khẩu

### Bối cảnh

Một sản phẩm bổ sung tính năng đặt lại mật khẩu bằng mã xác nhận gửi qua email. Yêu cầu ban đầu:

- Người dùng nhập địa chỉ email đã đăng ký.
- Hệ thống gửi mã xác nhận gồm 6 chữ số.
- Mã có hiệu lực trong 10 phút.
- Chỉ mã hợp lệ mới cho phép đặt mật khẩu mới.

Nhóm chuẩn bị bắt đầu phát triển.

### Nhiệm vụ

1. Nêu ít nhất sáu câu hỏi cần làm rõ trước khi code.
2. Đề xuất các review hoặc hoạt động tĩnh có thể thực hiện.
3. Viết ba tiêu chí chấp nhận có thể kiểm chứng.
4. Xác định năm điều kiện kiểm thử và dữ liệu sơ bộ.
5. Nêu dữ liệu/môi trường cần chuẩn bị trước khi build.
6. Chọn những test có thể tự động hóa và những việc cần con người đánh giá.
7. Giải thích các kiểm tra động vẫn cần thực hiện sau khi có mã.

### Gợi ý phân tích

**1. Câu hỏi cần làm rõ**

- Mã có thể được sử dụng một lần hay nhiều lần?
- Mã mới có vô hiệu mã cũ không?
- Mốc 10 phút tính từ thời điểm nào và theo đồng hồ nào?
- Hệ thống phản hồi thế nào khi email không tồn tại?
- Có giới hạn số lần yêu cầu hoặc nhập sai không?
- Mật khẩu mới phải đáp ứng chính sách gì?
- Nếu email đến trễ hoặc dịch vụ gửi email lỗi thì sao?
- Mã có gắn với đúng tài khoản và đúng phiên yêu cầu không?

Những quy tắc chưa có trong đề bài cần được người có thẩm quyền xác nhận; không tự đặt expected result.

**2. Review tĩnh**

- Review yêu cầu để phát hiện mơ hồ về thời hạn, số lần dùng và chính sách mật khẩu.
- Review luồng đặt lại và mô hình trạng thái của mã.
- Review thiết kế API, quyền và cách gắn mã với tài khoản.
- Review threat model cho việc dò mã, lạm dụng gửi email và chiếm quyền.
- Review thông báo để tránh tiết lộ email có tồn tại hay không nếu chính sách yêu cầu chống dò tài khoản.

**3. Tiêu chí chấp nhận minh họa**

- Mã gồm đúng 6 chữ số được phát hành cho yêu cầu hợp lệ theo chính sách.
- Mã hợp lệ còn hiệu lực và gắn đúng tài khoản cho phép người dùng đặt mật khẩu mới.
- Mã sai hoặc đã hết hạn bị từ chối và không thay đổi mật khẩu.

Cần thống nhất thời điểm biên đúng 10 phút, cách xử lý dùng lại mã và các chính sách khác trước khi viết test chi tiết.

**4. Điều kiện kiểm thử**

- Mã đúng và còn hiệu lực.
- Mã sai.
- Mã có ít hơn hoặc nhiều hơn 6 chữ số.
- Mã đã hết hạn.
- Mã thuộc yêu cầu/tài khoản khác.
- Hai yêu cầu đặt lại được tạo liên tiếp.
- Mã được nhập đồng thời hoặc gửi lặp.

**5. Dữ liệu và môi trường**

- Tài khoản test với email được kiểm soát.
- Hộp thư sandbox hoặc mail catcher.
- Dữ liệu mã xác nhận có thể seed/reset an toàn.
- Đồng hồ/thời gian có thể kiểm soát trong môi trường test.
- API và log để kiểm tra mã, thời điểm và tài khoản liên quan.
- Cơ chế dọn dẹp dữ liệu và giới hạn gửi email.

**6. Tự động hóa và đánh giá thủ công**

Có thể tự động hóa kiểm tra định dạng mã, thời hạn, liên kết tài khoản, từ chối mã sai và regression của API. Con người cần review thông báo, khả năng hiểu luồng, trải nghiệm trên thiết bị và các câu hỏi nghiệp vụ chưa rõ.

**7. Kiểm thử động sau khi có mã**

Cần chạy API/system test, kiểm tra tích hợp email, kiểm thử thời gian thực tế, thử đồng thời, xác minh bảo mật và khả năng phục hồi khi dịch vụ email không hoạt động. Review tĩnh trước đó không thể chứng minh các hành vi thực thi này.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Shift left là gì?

**Đáp án:** Là đưa hoạt động kiểm thử, đánh giá chất lượng và phản hồi về các thời điểm sớm hơn trong SDLC để phát hiện vấn đề trước khi chúng lan rộng.

**Câu 2.** Review yêu cầu trước khi có mã có phải là kiểm thử không?

**Đáp án:** Có thể được xem là kiểm thử tĩnh vì nhóm đánh giá sản phẩm công việc mà không cần thực thi phần mềm. Nó cũng hỗ trợ bảo đảm chất lượng và chuẩn bị cho kiểm thử về sau.

**Câu 3.** Nếu nhóm đã review thiết kế kỹ, có cần integration test không?

**Đáp án:** Có. Review thiết kế không chứng minh các thành phần thực tế tương tác đúng khi chạy. Integration test vẫn cần thiết theo phạm vi và rủi ro.

**Câu 4.** Viết Gherkin trước khi code có chứng minh chức năng đã đạt không?

**Đáp án:** Không. Gherkin diễn đạt kịch bản và expected behavior. Cần thực thi trên phần mềm hoặc đối tượng phù hợp để có bằng chứng.

**Câu 5.** Tại sao tester cần tham gia refinement?

**Đáp án:** Để đặt câu hỏi về khả năng kiểm chứng, trường hợp biên, rủi ro và dữ liệu; giúp làm rõ tiêu chí trước khi triển khai.

**Câu 6.** Shift left có nghĩa mọi kiểm thử phải thực hiện ở giai đoạn yêu cầu không?

**Đáp án:** Không. Một số hoạt động có thể thực hiện sớm, nhưng nhiều hành vi chỉ xác nhận được khi có mã, tích hợp hoặc môi trường thực tế.

**Câu 7.** Một nhóm review rất nhiều nhưng vẫn có failure production. Điều đó có nghĩa shift left vô ích?

**Đáp án:** Không. Review có giới hạn; cần xem loại failure, căn cứ, phạm vi và bằng chứng. Kết hợp phản hồi sớm với kiểm thử động, giám sát và cải tiến sau sự cố.

## 14. Tổng kết

**Shift left** đưa tư duy kiểm thử và chất lượng vào sớm hơn trong vòng đời phát triển, để nhóm phát hiện mơ hồ, rủi ro và vấn đề thiết kế trước khi chúng trở nên tốn kém hơn.

Những việc có thể làm trước khi chạy mã gồm:

- Xác định người dùng, nhu cầu và mục tiêu.
- Review yêu cầu, user story và tiêu chí chấp nhận.
- Làm rõ quy tắc, ngoại lệ và điều kiện biên.
- Phân tích rủi ro và khả năng kiểm thử.
- Review kiến trúc, thiết kế, mô hình dữ liệu và API contract.
- Đánh giá prototype, hành trình và khả dụng.
- Thiết kế test condition, test case sơ bộ, dữ liệu và môi trường.
- Chuẩn bị công cụ, framework, pipeline và tự động hóa.
- Phối hợp sớm giữa product, developer, tester, UX, security và operations.

Các hoạt động này giúp giảm làm lại, tăng khả năng kiểm thử và chuẩn bị phản hồi nhanh. Tuy nhiên, review và phân tích tĩnh không thay thế kiểm thử động; các vấn đề về tích hợp, đồng thời, hiệu năng, môi trường và hành vi thực tế vẫn cần được kiểm tra khi có hệ thống chạy được.

**Nguyên tắc thực hành:** hãy đặt câu hỏi về chất lượng sớm nhất có thể, biến câu trả lời thành căn cứ và tiêu chí có thể kiểm chứng, rồi tiếp tục xác nhận bằng kiểm thử ở các cấp độ phù hợp. Shift left hiệu quả khi nó tạo ra phản hồi sớm và đáng tin, không phải khi chỉ làm tăng số lượng tài liệu hoặc cuộc họp.
