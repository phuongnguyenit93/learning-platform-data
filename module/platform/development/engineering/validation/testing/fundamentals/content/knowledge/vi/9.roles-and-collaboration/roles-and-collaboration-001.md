# Trách nhiệm kiểm thử của lập trình viên, tester và các bên nghiệp vụ

> **Chương: Vai trò và phối hợp** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Chất lượng phần mềm không được tạo ra bởi một cá nhân hoặc một nhóm kiểm thử ở cuối dự án. Lập trình viên hiểu và kiểm tra hiện thực; tester thiết kế hoạt động kiểm thử độc lập và khám phá rủi ro; các bên nghiệp vụ xác nhận quy tắc và giá trị sử dụng; chủ sản phẩm quyết định ưu tiên; vận hành, bảo mật và các bên liên quan đóng góp góc nhìn chuyên môn. Bài học này giải thích **ai chịu trách nhiệm cho việc gì, phối hợp ở thời điểm nào và chuyển giao bằng chứng ra sao** để tránh khoảng trống hoặc chồng chéo trách nhiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao chất lượng là trách nhiệm chung, nhưng từng vai trò vẫn có **trách nhiệm và quyền quyết định cụ thể**.
2. Phân biệt trách nhiệm kiểm thử của **lập trình viên, tester/QA, chủ sản phẩm, chuyên gia nghiệp vụ, người dùng đại diện và vận hành**.
3. Chọn đúng người cần tham gia làm rõ yêu cầu, thiết kế test, chuẩn bị dữ liệu, phân tích defect và chấp nhận rủi ro.
4. Phối hợp từ lúc refinement đến bàn giao, không đợi đến cuối dự án mới chuyển phần mềm cho tester.
5. Sử dụng ví dụ, tiêu chí chấp nhận, ma trận trách nhiệm và luồng xử lý defect để làm rõ điểm bàn giao.
6. Nhận diện các anti-pattern như “tester chịu hết chất lượng”, “developer tự xác nhận nghiệp vụ” hoặc “nghiệm thu chỉ dựa trên demo”.

## 2. Chất lượng là trách nhiệm chung, không có nghĩa trách nhiệm của ai cũng giống nhau

Một sản phẩm có thể thất bại dù từng cá nhân đã hoàn thành phần việc riêng:

- Lập trình viên viết mã đúng với yêu cầu được giao, nhưng yêu cầu đó bỏ sót tình huống người dùng thường gặp.
- Tester chạy toàn bộ test case đã được duyệt, nhưng không có test cho một rủi ro quan trọng chưa được nhận diện.
- Chủ sản phẩm ưu tiên phát hành sớm, nhưng chưa được cung cấp thông tin về defect còn mở và tác động.
- Nhân viên vận hành nhận artifact mà không có cấu hình, hướng dẫn triển khai hoặc phương án khôi phục.

Vì vậy, **chất lượng là kết quả của cách các vai trò phối hợp**, không phải một khâu kiểm tra đơn lẻ. Tuy nhiên, “mọi người cùng chịu trách nhiệm” không có nghĩa ai cũng có thể tự quyết mọi việc. Cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Trách nhiệm thực hiện (responsibility)** | Công việc một vai trò trực tiếp làm, chuẩn bị hoặc duy trì |
| **Trách nhiệm giải trình/quyết định (accountability)** | Vai trò có quyền đưa ra quyết định cuối cùng trong phạm vi được giao và chịu trách nhiệm về quyết định đó |
| **Tham vấn (consulted)** | Người có chuyên môn hoặc thông tin cần được hỏi trước khi quyết định |
| **Được thông báo (informed)** | Người cần biết kết quả, thay đổi hoặc quyết định để phối hợp công việc |

Ví dụ, tester có thể phát hiện rằng chính sách hoàn tiền chưa rõ và đưa ra các tình huống rủi ro. **Chủ nghiệp vụ** quyết định quy tắc hoàn tiền; **developer** phân tích khả năng hiện thực; **tester** chuyển quy tắc đã thống nhất thành kiểm thử. Tester không nên tự quyết chính sách thay nghiệp vụ, nhưng cũng không nên im lặng khi phát hiện khoảng trống.

## 3. Các vai trò chính trong hoạt động kiểm thử

Tên gọi và cơ cấu tổ chức có thể khác nhau giữa các dự án. Một người có thể đảm nhiệm nhiều vai trò, nhưng **trách nhiệm cần được xác định theo công việc và quyền quyết định**, không chỉ theo chức danh.

### 3.1. Lập trình viên (developer)

Lập trình viên chịu trách nhiệm về chất lượng của phần hiện thực mình xây dựng và những thành phần mình thay đổi. Công việc kiểm thử của developer thường bắt đầu trước khi có bản build hoàn chỉnh:

- Đọc và phản hồi yêu cầu, thiết kế; nêu điều kiện chưa rõ, ràng buộc kỹ thuật và rủi ro ở thành phần phụ thuộc.
- Viết **unit test** cho logic, quy tắc và các nhánh quan trọng; bổ sung test cho dữ liệu biên và lỗi đã từng xảy ra.
- Chạy kiểm tra tĩnh, phân tích mã, formatter/linter và các kiểm tra bảo mật phù hợp.
- Kiểm tra tích hợp tại ranh giới mình sở hữu, xử lý lỗi khi API, cơ sở dữ liệu hoặc dịch vụ ngoài phối hợp.
- Review code, xem xét test của đồng nghiệp và đánh giá tác động hồi quy trước khi hợp nhất.
- Cung cấp thông tin build, cấu hình, migration, feature flag và giới hạn kỹ thuật cho người kiểm thử.
- Điều tra defect, xác định nguyên nhân gốc, sửa mã và cung cấp bằng chứng kiểm tra sau sửa.

Developer cần hiểu **kết quả mong đợi đến từ yêu cầu nào**. Không nên chỉ viết test khớp với cách mình vừa lập trình, vì test và code cùng dựa trên một hiểu nhầm có thể cùng sai.

### 3.2. Tester / QA (kiểm thử và đảm bảo chất lượng)

Tester tập trung vào việc đánh giá sản phẩm từ góc nhìn yêu cầu, rủi ro và cách sử dụng; cung cấp bằng chứng đủ rõ để nhóm ra quyết định:

- Review yêu cầu, tiêu chí chấp nhận và thiết kế để tìm mơ hồ, thiếu điều kiện, mâu thuẫn.
- Phân tích rủi ro và xây dựng chiến lược kiểm thử theo phạm vi, mức độ ảnh hưởng và nguồn lực.
- Thiết kế test case, test data, test oracle và điều kiện môi trường; liên kết test với yêu cầu.
- Thực hiện kiểm thử thủ công, khám phá và tự động hóa phù hợp; kiểm tra chức năng, tích hợp, hệ thống và thuộc tính chất lượng liên quan.
- Ghi nhận actual behavior, đối chiếu expected result có căn cứ, thu thập log, ảnh, trace và thông tin tái hiện.
- Phân loại, theo dõi defect; xác minh bản sửa và chọn regression test theo ảnh hưởng.
- Báo cáo kết quả, giới hạn coverage, defect còn mở và rủi ro chưa được kiểm chứng.
- Hỗ trợ validation/UAT bằng cách chuẩn bị kịch bản và quan sát nhiệm vụ, nhưng không tự thay người có thẩm quyền phê duyệt nghiệp vụ.

Tester không phải người duy nhất “chịu trách nhiệm chất lượng”. Vai trò này **độc lập trong việc đánh giá và nêu rủi ro**, nhưng cần hợp tác với developer, chủ sản phẩm và người dùng để có test basis và bằng chứng phù hợp.

### 3.3. Chủ sản phẩm / Product Owner (PO)

PO hoặc người đại diện có quyền quyết định sản phẩm chịu trách nhiệm về **giá trị, phạm vi và ưu tiên**:

- Xác định mục tiêu, người dùng, vấn đề cần giải quyết và ưu tiên tính năng.
- Làm rõ yêu cầu nghiệp vụ, quyết định các lựa chọn khi có nhiều cách hiểu hoặc quy tắc xung đột.
- Phê duyệt acceptance criteria hoặc bảo đảm người có thẩm quyền nghiệp vụ phê duyệt.
- Cân nhắc rủi ro còn lại, chi phí sửa lỗi và lợi ích của việc phát hành.
- Quyết định phạm vi phát hành và chấp nhận rủi ro trong quyền hạn được giao, đồng thời xin ý kiến chuyên môn khi cần.
- Phản hồi khi kết quả validation cho thấy giải pháp không đáp ứng nhu cầu.

PO không nên chỉ tham gia ở buổi demo cuối cùng. Nếu tiêu chí chấp nhận được làm rõ cùng developer và tester từ đầu, nhóm giảm khả năng xây đúng một giải pháp cho vấn đề đã hiểu sai.

### 3.4. Chuyên gia nghiệp vụ (SME / Business Analyst)

Chuyên gia nghiệp vụ (SME) hiểu quy trình, thuật ngữ, quy định và các trường hợp ngoại lệ. Business Analyst (BA), nếu có, hỗ trợ phân tích và mô hình hóa yêu cầu. Tùy tổ chức, PO, BA và SME có thể là một hoặc nhiều người:

- Giải thích quy tắc nghiệp vụ, đơn vị, ngưỡng, điều kiện, vai trò và ngoại lệ.
- Cung cấp ví dụ dữ liệu thực tế đã được phép sử dụng hoặc dữ liệu giả lập đại diện.
- Review quy trình, mô hình trạng thái, bảng quyết định và acceptance criteria.
- Xác nhận expected result cho các tình huống nghiệp vụ khó hoặc tranh cãi.
- Tham gia phân loại mức ảnh hưởng của defect tới nghiệp vụ.
- Xác nhận thay đổi chính sách có hiệu lực từ khi nào và tác động tới dữ liệu cũ ra sao.

SME/BA không nhất thiết quyết định kiến trúc kỹ thuật hoặc mọi rủi ro phát hành. Cần biết **phạm vi thẩm quyền** của người cung cấp câu trả lời.

### 3.5. Người dùng đại diện / khách hàng nghiệm thu

Người dùng đại diện giúp nhóm xác nhận giải pháp có thể dùng được trong bối cảnh thật:

- Cung cấp tình huống, dữ liệu và cách làm việc thực tế.
- Tham gia thử nguyên mẫu, usability test, pilot hoặc UAT.
- Thực hiện nhiệm vụ theo kịch bản và phản hồi điểm khó hiểu, thiếu thông tin hoặc bước dư thừa.
- Xác nhận kết quả đáp ứng mục tiêu nghiệp vụ trong phạm vi vai trò của họ.

Người dùng có thể đánh giá **khả năng hoàn thành nhiệm vụ**, nhưng không nên bị yêu cầu tự đánh giá các khía cạnh kỹ thuật như tính toàn vẹn giao dịch, bảo mật API hoặc khả năng khôi phục dữ liệu nếu họ không có chuyên môn. UAT cũng cần kịch bản, dữ liệu, quyền và tiêu chí rõ; một lời “trông ổn” không thay thế bằng chứng.

### 3.6. Vận hành, SRE và quản trị hệ thống

Đội vận hành hoặc Site Reliability Engineering (SRE) tập trung vào khả năng triển khai, giám sát và duy trì dịch vụ:

- Cung cấp môi trường, cấu hình, quyền truy cập và dữ liệu test phù hợp.
- Xác định yêu cầu vận hành: logging, monitoring, alerting, backup, restore, capacity, rollback.
- Review các thay đổi hạ tầng, migration, secret/configuration và phụ thuộc ngoài.
- Kiểm tra readiness, khả năng quan sát và hướng xử lý khi dịch vụ suy giảm.
- Hỗ trợ kiểm thử hiệu năng, tải, phục hồi và sự cố ở môi trường được phép.
- Xác nhận artifact, cấu hình và quy trình triển khai có thể vận hành.

Một tính năng có thể pass ở môi trường test nhưng thất bại khi triển khai nếu thiếu quyền, cấu hình hoặc tài nguyên. Vận hành cần tham gia đủ sớm để những yêu cầu này được tính vào thiết kế và test.

### 3.7. Bảo mật, quyền riêng tư và chuyên gia chuyên môn khác

Khi sản phẩm xử lý dữ liệu cá nhân, tiền, hồ sơ nhạy cảm hoặc hệ thống quan trọng, cần tham gia các chuyên gia phù hợp:

- **Security:** mô hình đe dọa, xác thực, phân quyền, quản lý bí mật, kiểm thử lỗ hổng và xử lý phát hiện.
- **Privacy / pháp chế / tuân thủ:** mục đích sử dụng dữ liệu, cơ sở xử lý, lưu giữ, xóa, quyền truy cập và yêu cầu pháp lý.
- **Chuyên gia hiệu năng/khả năng tiếp cận:** tiêu chí đo, phương pháp đánh giá và bằng chứng theo chuẩn áp dụng.
- **Nhà cung cấp hoặc nhóm sở hữu dịch vụ phụ thuộc:** hợp đồng tích hợp, giới hạn API, môi trường sandbox và xử lý lỗi.

Những người này không cần tham gia mọi cuộc họp. Họ cần được đưa vào **khi quyết định hoặc rủi ro thuộc chuyên môn của họ**, đặc biệt trước khi thay đổi được chốt hoặc phát hành.

## 4. Trách nhiệm theo hoạt động trong vòng đời phát triển

Bảng sau mô tả một cách phân công tham khảo. Tổ chức có thể điều chỉnh, nhưng cần xác định rõ ai làm, ai quyết định, ai tham vấn và ai nhận thông tin.

| Hoạt động | Developer | Tester / QA | PO / nghiệp vụ | Người dùng đại diện | Vận hành / chuyên gia |
| --- | --- | --- | --- | --- | --- |
| Xác định mục tiêu và ưu tiên | Tham vấn | Tham vấn về rủi ro | **Quyết định** | Cung cấp nhu cầu | Tham vấn nếu liên quan |
| Làm rõ yêu cầu và quy tắc | Phân tích khả thi | Tạo tình huống, chỉ ra lỗ hổng | **Phê duyệt nội dung nghiệp vụ** | Cung cấp ngữ cảnh | Tham vấn về ràng buộc |
| Thiết kế giải pháp | **Thiết kế kỹ thuật** | Review khả năng kiểm thử | Phê duyệt phạm vi/giá trị | Review trải nghiệm khi phù hợp | Review vận hành/bảo mật |
| Unit test và kiểm tra mã | **Thực hiện chính** | Tư vấn rủi ro/testability | Nhận thông tin | — | Tham gia nếu cần |
| Test tích hợp/hệ thống | Hỗ trợ, sửa lỗi | **Thiết kế và điều phối** | Làm rõ kết quả nghiệp vụ | — | Cung cấp môi trường/phụ thuộc |
| Validation / UAT | Hỗ trợ sửa | Chuẩn bị kịch bản, bằng chứng | Điều phối/phê duyệt trong phạm vi | **Thực hiện nhiệm vụ, phản hồi** | Tham gia nếu ngữ cảnh vận hành |
| Triage defect | Phân tích nguyên nhân/ước lượng | **Mô tả, bằng chứng, mức ảnh hưởng** | Ưu tiên nghiệp vụ | Cung cấp tác động sử dụng | Đánh giá rủi ro vận hành/chuyên môn |
| Quyết định phát hành | Cung cấp trạng thái kỹ thuật | Báo cáo kết quả và giới hạn | **Quyết định trong quyền hạn** | Có thể xác nhận UAT | Xác nhận readiness thuộc phạm vi |
| Giám sát sau phát hành | Sửa lỗi | Theo dõi chất lượng/test hồi quy | Đánh giá giá trị và phản hồi | Báo vấn đề sử dụng | **Vận hành và giám sát** |

Không nên dùng bảng này như một hợp đồng RACI bất biến. Ví dụ, trong sản phẩm chịu quy định nghiêm ngặt, phê duyệt an toàn hoặc tuân thủ có thể thuộc một vai trò chuyên trách, không phải PO. **Người quyết định phải phù hợp với quyền hạn thực tế và quy định tổ chức.**

## 5. Phối hợp ngay từ đầu: từ refinement tới test basis

Một luồng làm việc hiệu quả không bắt đầu bằng việc developer giao xong code rồi tester mới nhận. Nhóm có thể cùng thực hiện refinement:

```mermaid
flowchart TD
    A["PO / nghiệp vụ: mục tiêu, yêu cầu, ví dụ"] --> B["Refinement chung"]
    C["Tester: câu hỏi, rủi ro, testability"] --> B
    D["Developer: khả thi, dữ liệu, phụ thuộc"] --> B
    E["Vận hành / security: ràng buộc khi cần"] --> B
    B --> F{"Yêu cầu đủ rõ để bắt đầu?"}
    F -->|"Chưa"| G["Ghi câu hỏi, người quyết định, thời hạn"]
    G --> B
    F -->|"Đủ trong phạm vi"| H["Acceptance criteria & test basis"]
    H --> I["Thiết kế, code, unit test"]
    I --> J["Integration/system test"]
    J --> K["UAT / validation theo nhiệm vụ"]
    K --> L["Triage, sửa, hồi quy"]
    L --> M["Bằng chứng & quyết định bàn giao"]
```

### 5.1. Tester tham gia refinement bằng câu hỏi kiểm thử

Ví dụ yêu cầu:

> “Người dùng có thể hủy đơn trước khi giao.”

Tester có thể hỏi:

- “Trước khi giao” bao gồm trạng thái **đã đóng gói**, **đang bàn giao cho đơn vị vận chuyển** hay chỉ trạng thái **chưa xử lý**?
- Ai có quyền hủy: người mua, nhân viên hỗ trợ hay quản trị viên?
- Nếu đã thanh toán, hoàn tiền diễn ra ngay hay chuyển sang trạng thái chờ?
- Nếu hai yêu cầu hủy đến đồng thời, chỉ một thao tác có hiệu lực hay cả hai đều trả thành công?
- Sau khi hủy, tồn kho, thông báo, phí và lịch sử đơn thay đổi thế nào?

Developer có thể chỉ ra rằng cổng vận chuyển không hỗ trợ thu hồi khi kiện hàng đã bàn giao. SME/PO xác nhận quy tắc và ngoại lệ. Vận hành nêu cách theo dõi trạng thái đồng bộ. Cùng nhau, nhóm chuyển câu hỏi thành tiêu chí kiểm chứng.

### 5.2. Một ví dụ acceptance criteria được cả nhóm hiểu giống nhau

Sau khi nghiệp vụ phê duyệt quy tắc minh họa:

```gherkin
Feature: Hủy đơn hàng

  Scenario: Người mua hủy đơn đã thanh toán nhưng chưa bàn giao vận chuyển
    Given người mua đã đăng nhập và sở hữu đơn hàng
    And đơn ở trạng thái PAID
    And đơn chưa được bàn giao cho đơn vị vận chuyển
    When người mua gửi yêu cầu hủy
    Then hệ thống ghi nhận yêu cầu hủy theo chính sách
    And đơn chuyển sang trạng thái CANCELLED hoặc REFUND_PENDING
    And trạng thái thanh toán được cập nhật theo quy tắc hoàn tiền đã duyệt
    And không tạo yêu cầu giao hàng mới

  Scenario: Người mua hủy đơn đã bàn giao vận chuyển
    Given người mua sở hữu đơn ở trạng thái HANDED_OVER
    When người mua gửi yêu cầu hủy
    Then hệ thống từ chối hủy trực tiếp
    And hiển thị hướng dẫn liên hệ hỗ trợ theo quy trình
```

Ví dụ này vẫn cần đặc tả chi tiết cho trạng thái hoàn tiền, thông báo và mã phản hồi. Giá trị của việc refinement là các bên nhận ra **điểm cần quyết định trước khi viết test**, không phải cố làm một đoạn Gherkin trông hoàn chỉnh bằng cách tự bịa chính sách.

## 6. Ai chịu trách nhiệm cho test ở từng cấp độ?

Không có quy tắc “developer chỉ viết unit test, tester chỉ viết end-to-end”. Cách phân chia phù hợp phụ thuộc kiến trúc, kỹ năng và quy trình; tuy vậy, các trách nhiệm điển hình như sau:

| Cấp độ / hoạt động | Developer | Tester / QA | Nghiệp vụ / PO |
| --- | --- | --- | --- |
| **Static review / phân tích mã** | Viết, review và sửa mã; xử lý cảnh báo | Review testability, rủi ro, yêu cầu; phân tích hiện vật | Làm rõ quy tắc và ưu tiên rủi ro |
| **Unit test** | Chủ động viết và duy trì test cho logic mình sở hữu | Gợi ý giá trị biên, điều kiện ngoại lệ, test oracle | Cung cấp quy tắc và ví dụ nghiệp vụ |
| **Component / service test** | Kiểm tra hành vi của thành phần và hợp đồng | Thiết kế trường hợp độc lập, kiểm tra dữ liệu và lỗi | Xác nhận hành vi mong đợi |
| **Integration test** | Hỗ trợ thiết lập phụ thuộc, mock/stub, xử lý lỗi tích hợp | Điều phối kịch bản xuyên ranh giới, kiểm tra hậu điều kiện | Làm rõ quy tắc giữa các hệ thống |
| **System / end-to-end** | Hỗ trợ điều tra và sửa | Thiết kế luồng, dữ liệu, thiết bị, kết quả quan sát | Cung cấp quy trình sử dụng |
| **Acceptance / UAT** | Sửa defect và giải thích giới hạn kỹ thuật | Chuẩn bị kịch bản, ghi nhận bằng chứng, hỗ trợ | Xác nhận nghiệp vụ trong quyền hạn; người dùng thực hiện tác vụ |
| **Performance / security / recovery** | Sửa vấn đề trong thành phần | Thiết kế/điều phối kiểm thử hoặc phối hợp chuyên gia | Định nghĩa mức chấp nhận rủi ro nghiệp vụ | 

Một tổ chức có thể có chuyên gia kiểm thử hiệu năng hoặc bảo mật riêng. Nếu không có, nhóm vẫn phải **chỉ định người đủ năng lực** và xác định phạm vi kiểm tra; không được mặc định rằng một bộ unit test có thể thay thế các kiểm thử chuyên môn.

## 7. Phối hợp chuẩn bị dữ liệu và môi trường

Test thất bại hoặc pass không đáng tin cậy nếu dữ liệu, quyền và môi trường không được kiểm soát. Trách nhiệm thường chia như sau:

- **Nghiệp vụ/PO:** giải thích dữ liệu có ý nghĩa gì, trạng thái hợp lệ và quy tắc nghiệp vụ.
- **Developer:** cung cấp script/factory/fixture, migration, API seed và cách reset trạng thái ở môi trường test.
- **Tester:** xác định tập dữ liệu đại diện, giá trị biên, dữ liệu bất hợp lệ và hậu điều kiện cần quan sát.
- **Vận hành:** cung cấp môi trường, cấu hình, quyền, log/monitoring và xử lý phụ thuộc.
- **Security/privacy:** quy định dữ liệu nào được phép sử dụng, cách ẩn danh, phân quyền và lưu giữ bằng chứng.

### 7.1. Ví dụ bộ dữ liệu kiểm thử cho hủy đơn

| Dữ liệu | Mục đích | Vai trò cần phối hợp |
| --- | --- | --- |
| Đơn PAID, chưa bàn giao | Kiểm tra đường hủy hợp lệ | Nghiệp vụ xác nhận trạng thái; developer tạo fixture; tester kiểm tra |
| Đơn HANDED_OVER | Kiểm tra từ chối hủy trực tiếp | Nghiệp vụ xác nhận chính sách; tester kiểm tra thông báo |
| Đơn của tài khoản khác | Kiểm tra quyền sở hữu | Security/nghiệp vụ xác định quyền; developer hỗ trợ dữ liệu; tester xác minh |
| Đơn có hoàn tiền đang chờ | Kiểm tra trạng thái trung gian | Nghiệp vụ/finance xác định quy tắc; developer mô phỏng trạng thái; tester kiểm tra |
| Hai request hủy đồng thời | Kiểm tra tính nhất quán | Developer và tester thiết kế đồng bộ; vận hành cung cấp môi trường đại diện |

### 7.2. Dữ liệu nhạy cảm và trách nhiệm bảo vệ

Không nên sao chép dữ liệu khách hàng thật vào môi trường test chỉ vì tiện. Cần thống nhất:

- Dùng dữ liệu giả lập, ẩn danh hoặc đã được phê duyệt theo chính sách.
- Chỉ cấp quyền cần thiết cho người thực hiện test.
- Không ghi token, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân vào log/ảnh chụp không được bảo vệ.
- Có cách reset/xóa dữ liệu test và thời hạn lưu giữ.
- Xác định ai được quyền trích xuất bằng chứng và chia sẻ defect.

Tester cần phát hiện và báo nguy cơ dữ liệu; developer xây cơ chế phù hợp; vận hành quản lý quyền/môi trường; chuyên gia privacy/security xác nhận yêu cầu áp dụng.

## 8. Phối hợp ghi nhận, phân loại và xử lý defect

Một defect tốt là **một vấn đề có thể hiểu, tái hiện, đánh giá và xử lý**, không phải câu kết luận chung “chức năng sai”.

### 8.1. Trách nhiệm khi phát hiện lỗi

1. **Người phát hiện (tester, developer, người dùng hoặc vận hành)** ghi lại điều đã quan sát và điều kiện phát sinh.
2. **Tester/QA** bổ sung test ID, requirement ID, bước tái hiện, expected/actual có căn cứ, môi trường, build và bằng chứng.
3. **Developer** phân tích nguyên nhân, phạm vi mã/dữ liệu bị ảnh hưởng, đề xuất cách sửa và ước lượng.
4. **PO/nghiệp vụ** đánh giá tác động kinh doanh, ưu tiên và chấp nhận thay đổi nếu chính sách cần điều chỉnh.
5. **Security/vận hành/chuyên gia** tham gia nếu lỗi liên quan tới quyền, dữ liệu, hạ tầng hoặc rủi ro thuộc phạm vi của họ.
6. **Tester** xác minh bản sửa trên đúng build, chạy regression theo ảnh hưởng và cập nhật trạng thái.
7. **Người quyết định phát hành** xem defect còn mở, bằng chứng và rủi ro còn lại trước khi phê duyệt phạm vi bàn giao.

Không phải mọi defect cần một cuộc họp đông người. Nhóm nên có quy tắc phân loại, triage và đường nâng cấp theo mức ảnh hưởng; sự cố nghiêm trọng cần được thông báo đúng kênh và đúng người có thẩm quyền.

### 8.2. Ví dụ defect đủ thông tin

**DEF-ORDER-042 — Đơn đã bàn giao vận chuyển vẫn được hủy trực tiếp qua API**

| Trường | Nội dung |
| --- | --- |
| Requirement | REQ-ORDER-CANCEL-03 |
| Test case | TC-CANCEL-07 |
| Môi trường/build | Staging, build cụ thể, phiên bản API và cấu hình |
| Tiền điều kiện | Tài khoản người mua sở hữu đơn; đơn ở trạng thái HANDED_OVER |
| Bước tái hiện | Gửi yêu cầu hủy qua endpoint theo hợp đồng |
| Expected | Từ chối hủy trực tiếp; giữ trạng thái HANDED_OVER; không gửi yêu cầu hủy giao hàng |
| Actual | API trả thành công và đổi đơn sang CANCELLED |
| Bằng chứng | Request/response đã loại bỏ bí mật, bản ghi trạng thái, trace ID và thời điểm |
| Tác động | Trạng thái đơn không khớp với đơn vị vận chuyển; có thể ảnh hưởng hoàn tiền và hỗ trợ |
| Người xử lý | Developer phụ trách API; nghiệp vụ/vận hành đánh giá hệ quả |

**Lưu ý:** mã ID và nội dung này là ví dụ. Một defect report trong dự án thật cần dùng ID, đường dẫn, build và dữ liệu thực tế của dự án; không dùng tên giả định để tạo ticket thật.

### 8.3. Triage không phải cuộc thi tranh luận ai đúng

Khi developer nói “đó là behavior theo thiết kế”, tester nói “đây là bug”, nhóm cần quay lại:

- Yêu cầu và phiên bản nào đang có hiệu lực?
- Tình huống có nằm trong phạm vi của yêu cầu không?
- Expected result có nguồn và người phê duyệt không?
- Actual result có tái hiện trên build/môi trường được ghi không?
- Có defect kỹ thuật, khoảng trống yêu cầu hay thay đổi chính sách?
- Mức ảnh hưởng và phương án xử lý nào được chấp nhận?

Nếu yêu cầu mơ hồ, có thể tạo **clarification issue** thay vì ép kết luận defect. Nếu actual trái với yêu cầu rõ ràng, cần ghi defect ngay cả khi developer nghĩ hành vi đó “hợp lý”. Bất đồng nên được giải quyết bằng **bằng chứng và quyết định có thẩm quyền**, không bằng chức danh hoặc quan điểm cá nhân.

## 9. Quyết định phát hành: ai cung cấp bằng chứng, ai chấp nhận rủi ro?

Tester cung cấp kết quả kiểm thử và giới hạn; developer cung cấp tình trạng hiện thực, sửa lỗi và rủi ro kỹ thuật; PO/nghiệp vụ cân nhắc giá trị và tác động; vận hành xác nhận readiness; security/privacy đưa ra yêu cầu bắt buộc trong phạm vi chuyên môn.

Một quyết định phát hành nên xem xét:

| Bằng chứng | Người cung cấp điển hình | Câu hỏi quyết định |
| --- | --- | --- |
| Test pass/fail, coverage, phạm vi chưa thử | Tester/QA và developer | Những yêu cầu/rủi ro quan trọng nào đã có bằng chứng? |
| Defect và nguyên nhân, bản sửa, regression | Developer và tester | Lỗi còn mở có tác động gì? Bản sửa đã được xác minh chưa? |
| Quy tắc nghiệp vụ, UAT, phản hồi người dùng | PO/SME/người dùng đại diện | Sản phẩm có đáp ứng mục tiêu và tiêu chí nghiệp vụ không? |
| Hiệu năng, khả dụng, log/monitoring, rollback | Vận hành/SRE | Có thể triển khai, quan sát và khôi phục không? |
| Quyền truy cập, dữ liệu, bảo mật/tuân thủ | Security/privacy/chủ dữ liệu | Có rủi ro hoặc điều kiện bắt buộc nào chưa đáp ứng? |
| Phạm vi và mức rủi ro chấp nhận | Người được tổ chức ủy quyền | Có phát hành trong phạm vi này không, với điều kiện nào? |

**Tester không tự mình “cho phép phát hành”** trừ khi quy trình tổ chức giao rõ quyền đó. Tester phải báo cáo trung thực, không che giấu failure hoặc hạ mức nghiêm trọng để đạt tiến độ. Ngược lại, người ra quyết định cũng không nên yêu cầu tester đổi kết quả test thành pass khi rủi ro chưa được giải quyết.

### 9.1. Ví dụ quyết định có điều kiện

Giả sử bản phát hành có:

- 120 test trong phạm vi đã chạy, 117 pass, 3 fail.
- Một failure ở luồng báo cáo ít dùng, hai failure ở luồng hoàn tiền.
- UAT của nhân viên hỗ trợ đạt cho các tác vụ chính.
- Chưa hoàn tất kiểm thử tải ở cấu hình production-like.

Không thể chỉ nhìn **117/120 = 97,5%** rồi quyết định. Cần biết:

- Hai failure hoàn tiền có thể gây mất tiền hoặc sai số dư không?
- Có biện pháp tạm thời đã được nghiệp vụ và vận hành chấp thuận không?
- Tải là yêu cầu bắt buộc trước phát hành hay có thể kiểm tra trong pilot giới hạn?
- Ba failure có liên quan cùng nguyên nhân hoặc ảnh hưởng chung không?
- Ai có quyền chấp nhận rủi ro và điều kiện giám sát/rollback là gì?

Nếu failure hoàn tiền ảnh hưởng trực tiếp giao dịch, việc phát hành có thể không được chấp nhận dù tỷ lệ pass cao. Đây là quyết định dựa trên **mức tác động và bằng chứng**, không phải số test xanh đơn thuần.

## 10. Ma trận RACI tham khảo

RACI giúp phân biệt bốn loại tham gia:

- **R — Responsible:** người trực tiếp thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng/quyết định cho đầu việc; mỗi đầu việc nên có một A rõ ràng.
- **C — Consulted:** người được tham vấn hai chiều.
- **I — Informed:** người được thông báo.

Bảng sau là **mẫu tham khảo** cho một nhóm sản phẩm có PO, developer, tester, SME và vận hành. Vai trò Security/Privacy được tham gia theo phạm vi. Cơ cấu thực tế có thể khác:

| Đầu việc | PO | SME / BA | Developer | Tester / QA | Ops / SRE | Security / Privacy |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Xác định mục tiêu và ưu tiên | **A** | R/C | C | C | I | I/C |
| Phê duyệt quy tắc nghiệp vụ | **A** | R | C | C | I | C khi liên quan |
| Thiết kế kiến trúc và hiện thực | C | C | **A/R** | C | C | C |
| Unit test và review code | I | C | **A/R** | C | I | C |
| Chiến lược và kế hoạch kiểm thử | C | C | C | **A/R** | C | C |
| Chuẩn bị môi trường kiểm thử | I | I | R | C | **A/R** | C |
| Chuẩn bị dữ liệu nghiệp vụ | A/C | R | C | R | C | C |
| Test hệ thống / regression | I | C | R/C | **A/R** | C | C |
| UAT / xác nhận nghiệp vụ | **A** | R | C | R hỗ trợ | I/C | C khi liên quan |
| Phân loại và ưu tiên defect | **A** về ưu tiên sản phẩm | C | R phân tích | R cung cấp bằng chứng | C | C theo rủi ro |
| Readiness vận hành | I | I | R | C | **A/R** | C |
| Quyết định phát hành | **A** theo quyền sản phẩm | C | C | C/cung cấp báo cáo | C hoặc A cho readiness vận hành | C hoặc A cho phê duyệt chuyên môn |

RACI không thay thế quy định tổ chức. Nếu một phát hành có **nhiều cổng phê duyệt bắt buộc**, có thể có A riêng cho từng quyết định (sản phẩm, vận hành, bảo mật) ở các đầu việc khác nhau. Không nên gộp thành một “A” chung nếu quyền quyết định thực tế thuộc nhiều chủ thể.

## 11. Phối hợp thủ công và tự động hóa

Tự động hóa là công cụ để tăng tốc và lặp lại kiểm tra; nó không thay thế trao đổi giữa các vai trò.

### 11.1. Ai làm gì với automation?

| Hoạt động | Developer | Tester / QA | PO / nghiệp vụ |
| --- | --- | --- | --- |
| Chọn logic cần unit test | Xác định theo mã và rủi ro kỹ thuật | Gợi ý trường hợp biên/ngoại lệ | Cung cấp quy tắc |
| Thiết kế API/system test | Cung cấp endpoint, fixture, contract | Xây kịch bản, oracle, dữ liệu | Xác nhận kết quả nghiệp vụ |
| Tạo test data | Factory, seed, migration, cleanup | Xác định tập đại diện và điều kiện | Xác nhận dữ liệu có ý nghĩa |
| Duy trì pipeline | Quản lý build và kiểm tra code | Quản lý suite, kết quả và phân loại lỗi test | Theo dõi readiness qua báo cáo |
| Điều tra test flaky | Kiểm tra ứng dụng/phụ thuộc | Kiểm tra oracle, đồng bộ, dữ liệu, môi trường | Hỗ trợ xác định hành vi đúng |

Một test tự động có thể thất bại do defect, dữ liệu cũ, phụ thuộc không sẵn sàng hoặc chính test không ổn định. **Không nên tự động coi mọi test fail là defect ứng dụng**, nhưng cũng không nên gắn nhãn flaky để bỏ qua một failure khó tái hiện mà chưa điều tra.

### 11.2. Thủ công và tự động bổ trợ nhau

- Dùng **automation** cho phép tính, API contract, regression lặp lại, phân quyền có kịch bản ổn định và kiểm tra hậu điều kiện.
- Dùng **manual/exploratory testing** để quan sát trải nghiệm, thử luồng mới, tìm tương tác chưa mô hình hóa và đặt câu hỏi khi hành vi bất ngờ xuất hiện.
- Dùng **UAT/pilot** để người dùng đại diện kiểm tra nhiệm vụ trong bối cảnh công việc; kết quả cần được ghi nhận có phương pháp.
- Dùng **review** để phát hiện yêu cầu mơ hồ hoặc lỗi thiết kế trước khi tốn chi phí thực thi.

Nhóm nên chọn công cụ dựa trên rủi ro và chi phí duy trì. Không cần tự động hóa một kịch bản thay đổi liên tục nếu chưa có oracle ổn định; cũng không nên lặp lại hàng trăm phép kiểm tra thủ công có thể tự động hóa đáng tin cậy.

## 12. Giao tiếp và bàn giao giữa các vai trò

Một handoff tốt cần **đủ thông tin để người tiếp theo hành động**, không chỉ chuyển một file hoặc một câu “đã xong”.

### 12.1. Developer bàn giao build cho tester

Thông tin nên có:

- Build/commit/artifact và thay đổi chính.
- Requirement/issue được triển khai, acceptance criteria liên quan.
- Migration, feature flag, cấu hình và dependency.
- Hướng dẫn khởi tạo/reset dữ liệu, tài khoản và quyền thử.
- Unit/integration test đã chạy, kết quả và giới hạn đã biết.
- Các khu vực rủi ro cao cần tester tập trung.

### 12.2. Tester bàn giao kết quả cho nhóm

Thông tin nên có:

- Phạm vi và phiên bản đã kiểm tra.
- Test case/run, môi trường, dữ liệu và kết quả.
- Defect mới, defect đã xác minh, defect còn mở.
- Coverage theo yêu cầu/rủi ro và các tình huống chưa được thử.
- Vấn đề yêu cầu chưa được quyết định hoặc test bị blocked.
- Khuyến nghị kiểm thử tiếp theo và tác động nếu chưa xử lý.

### 12.3. PO/nghiệp vụ bàn giao quyết định cho nhóm kỹ thuật

Thông tin nên có:

- Quyết định cụ thể và tình huống áp dụng.
- Người phê duyệt, ngày hiệu lực và phiên bản.
- Ngoại lệ, ưu tiên khi nhiều quy tắc cùng áp dụng.
- Tiêu chí chấp nhận và mức rủi ro có thể chấp nhận.
- Người dùng hoặc quy trình bị ảnh hưởng khi thay đổi.

### 12.4. Vận hành bàn giao trạng thái readiness

Thông tin nên có:

- Cấu hình triển khai, secret/permission theo quy trình an toàn.
- Health check, logging, monitoring và alert.
- Backup/restore, rollback và người trực xử lý.
- Giới hạn tải, phụ thuộc, sự cố đã biết.
- Hướng dẫn hỗ trợ và dấu hiệu cần nâng cấp sự cố.

## 13. Những cách phối hợp dễ làm giảm chất lượng

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| **“QA chịu trách nhiệm chất lượng cuối cùng”** | Developer và nghiệp vụ ít tham gia; defect bị phát hiện muộn | Xác định trách nhiệm chất lượng ở từng bước và vai trò quyết định |
| **Tester chỉ nhận build vào cuối dự án** | Thiếu thời gian làm rõ yêu cầu, dữ liệu và rủi ro | Tester tham gia refinement và review sớm |
| **Developer chỉ test theo code mình viết** | Test có thể lặp lại cùng giả định sai của hiện thực | Đối chiếu test với yêu cầu độc lập; review chéo |
| **PO chỉ demo và nói “được rồi”** | Không có tiêu chí hoặc bằng chứng nhiệm vụ | Dùng acceptance criteria, UAT và mục tiêu đo được |
| **BA/SME trả lời miệng, không ghi quyết định** | Các thành viên nhớ khác nhau; test không truy vết được | Lưu quyết định, phiên bản và người phê duyệt |
| **Test fail bị bỏ qua để kịp phát hành** | Rủi ro không được đánh giá | Triage, nêu tác động và yêu cầu chấp nhận rủi ro đúng thẩm quyền |
| **Mọi lỗi đều gán cho developer** | Bỏ qua thiếu yêu cầu, dữ liệu, môi trường hoặc oracle | Điều tra nguyên nhân xuyên suốt |
| **Mọi test fail đều bị coi là bug ứng dụng** | Tốn thời gian sửa nhầm; test flaky tồn tại lâu | Phân loại defect ứng dụng, test, môi trường và yêu cầu |
| **UAT là buổi trình diễn có hướng dẫn** | Người dùng chỉ xem luồng đẹp, không thực hiện công việc | Giao nhiệm vụ, để người dùng thao tác, quan sát và ghi kết quả |
| **Không ai nhận trách nhiệm khi nhiều nhóm cùng tham gia** | Công việc bị bỏ trống hoặc quyết định trì hoãn | Chỉ định owner/accountable cho từng đầu việc |

## 14. Ví dụ phối hợp hoàn chỉnh: thay đổi quy tắc hủy đơn

Giả sử sản phẩm muốn cho phép người mua hủy đơn **đã thanh toán nhưng chưa bàn giao vận chuyển**. Đây là một thay đổi có ảnh hưởng tới nghiệp vụ, thanh toán, tồn kho, thông báo và vận chuyển.

### 14.1. Refinement

- **PO** nêu mục tiêu: giảm cuộc gọi hỗ trợ khi người mua đặt nhầm.
- **SME/Finance** làm rõ thời điểm hoàn tiền, phí và trường hợp khuyến mãi.
- **Vận hành/đối tác vận chuyển** xác định trạng thái nào đã được bàn giao và cách nhận biết.
- **Developer** phân tích API, giao dịch, tích hợp vận chuyển và khả năng rollback.
- **Tester** đưa các tình huống: đơn chưa thanh toán, đã thanh toán, đang đóng gói, đã bàn giao, hủy lặp, hai request đồng thời, mất kết nối giữa các bước.

Kết quả là một bộ acceptance criteria có nguồn quyết định và trạng thái rõ.

### 14.2. Thiết kế và hiện thực

- **Developer** thiết kế chuyển trạng thái, kiểm soát quyền, cập nhật kho và xử lý giao dịch/ngoại lệ; viết unit test cho logic.
- **Tester** review testability, chuẩn bị ma trận trạng thái và dữ liệu, xác định hậu điều kiện cần kiểm tra.
- **SME/PO** xác nhận expected result cho hoàn tiền, phí và thông báo.
- **Vận hành** chuẩn bị môi trường tích hợp, log và cách theo dõi trạng thái bên vận chuyển.

### 14.3. Thực thi và triage

Tester phát hiện rằng API trả “hủy thành công” nhưng dịch vụ vận chuyển vẫn giữ yêu cầu giao hàng. Nhóm phối hợp:

1. Tester cung cấp request/response, trạng thái đơn, trace ID và bước tái hiện.
2. Developer xác định event hủy chưa được đồng bộ tới dịch vụ vận chuyển khi một callback đến trễ.
3. Vận hành kiểm tra queue, retry và log phụ thuộc.
4. SME xác nhận quy tắc nghiệp vụ nếu giao dịch vận chuyển đã vượt điểm không thể thu hồi.
5. Developer sửa cơ chế và bổ sung test; tester chạy test tái hiện và regression các trạng thái liên quan.

### 14.4. Quyết định bàn giao

Nhóm cung cấp:

- Kết quả test trên build phát hành.
- Defect đã đóng và còn mở, ảnh hưởng.
- Bằng chứng UAT của nhân viên hỗ trợ.
- Trạng thái tích hợp vận chuyển và khả năng theo dõi/khôi phục.
- Giới hạn, phương án xử lý khi hủy không thể hoàn tất tự động.

**PO hoặc người được ủy quyền** quyết định phạm vi sản phẩm; **vận hành** xác nhận readiness thuộc phạm vi vận hành; chuyên gia liên quan xác nhận rủi ro chuyên môn. Không nên coi “tester đã pass” là thay thế mọi phê duyệt này.

## 15. Thực hành phối hợp trong một nhóm nhỏ

Ngay cả nhóm chỉ có một PO, hai developer và một tester vẫn có thể áp dụng cách làm rõ trách nhiệm:

1. Chọn một người chịu trách nhiệm cuối cùng cho từng quyết định sản phẩm và từng đầu việc kỹ thuật.
2. Mời tester và developer cùng review yêu cầu trước khi bắt đầu; ghi câu hỏi chưa giải quyết.
3. Developer viết unit test cùng thay đổi; tester thiết kế test độc lập từ acceptance criteria và rủi ro.
4. Chuẩn bị dữ liệu/môi trường có owner, hướng dẫn reset và quyền truy cập.
5. Dùng cùng một định danh yêu cầu/test/defect để truy vết.
6. Triage defect theo tác động và bằng chứng, không theo người phát hiện hoặc người viết mã.
7. Trước phát hành, tổng hợp test run, giới hạn, defect, UAT và readiness; chỉ người có thẩm quyền quyết định chấp nhận rủi ro.

Không cần lập thêm cuộc họp cho mọi việc. Có thể review qua pull request, ticket, test report hoặc buổi trao đổi ngắn; quan trọng là **quyết định và bằng chứng được lưu ở nơi nhóm cùng truy cập**.

## 16. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Ai cần quyết định?

Yêu cầu: “Nhân viên hỗ trợ có thể xem đơn của khách qua số điện thoại.”

**Câu hỏi:** Những vai trò nào cần tham gia và ai quyết định các khía cạnh khác nhau?

**Đáp án gợi ý:**

- PO/chủ nghiệp vụ quyết định mục tiêu và phạm vi tìm kiếm.
- Chủ dữ liệu/security/privacy xác nhận điều kiện xác minh, phân quyền và dữ liệu được hiển thị.
- Developer phân tích API, chuẩn hóa dữ liệu và cách giới hạn truy cập.
- Tester đưa tình huống một số có nhiều đơn, số dùng chung, người không đủ quyền, request trực tiếp và log.
- Người dùng đại diện xác nhận quy trình có giúp tìm đúng đơn trong cuộc gọi.

Không một vai trò đơn lẻ nên tự quyết tất cả các khía cạnh.

### Bài tập 2 — Phân công kiểm thử

Một hàm tính phí giao hàng có ngưỡng 500.000 VND sau giảm giá.

**Câu hỏi:** Developer, tester và SME đóng góp gì?

**Đáp án gợi ý:** SME xác nhận công thức, đơn vị, thời điểm tính và biên có bao gồm; developer hiện thực và viết unit test cho dưới/bằng/trên ngưỡng, giảm giá và dữ liệu sai; tester review yêu cầu, thiết kế test độc lập, kiểm tra API/đơn lưu và regression. PO ưu tiên phạm vi nếu có nhiều quy tắc cần quyết định.

### Bài tập 3 — Phân loại defect và nguồn nguyên nhân

Tester ghi nhận API trả thành công nhưng đơn không được lưu. Developer nói “database đôi khi chậm”. PO hỏi liệu có thể bỏ qua không.

**Câu hỏi:** Nhóm nên làm gì trước khi quyết định?

**Đáp án gợi ý:** Tester cung cấp build, dữ liệu, thời điểm, trace và hậu điều kiện; developer điều tra transaction, timeout và lỗi ghi; vận hành kiểm tra DB/connection/monitoring; nghiệp vụ đánh giá tác động. Nhóm xác định failure, nguyên nhân và khả năng tái hiện, rồi mới đánh giá mức độ và phương án. Không bỏ qua chỉ vì tần suất thấp.

### Bài tập 4 — Ai chấp nhận rủi ro?

Một test bảo mật quan trọng chưa chạy vì môi trường chưa sẵn sàng. Tester báo blocked, developer nói code đã review, PO muốn phát hành.

**Câu hỏi:** Ai cần cung cấp thông tin và ai có thể chấp nhận rủi ro?

**Đáp án gợi ý:** Tester nêu phạm vi chưa kiểm chứng và rủi ro; developer cung cấp bằng chứng review/unit/integration liên quan; vận hành chuẩn bị môi trường và đánh giá điều kiện; security đánh giá tính bắt buộc và tác động. Người có quyền phát hành theo quy định quyết định, nhưng không thể tự biến test chưa chạy thành pass. Nếu rủi ro thuộc điều kiện bắt buộc của tổ chức/pháp luật, cần tuân thủ cổng phê duyệt tương ứng.

### Bài tập 5 — RACI cho UAT

Một nhóm muốn người dùng đại diện thực hiện UAT cho chức năng báo cáo.

**Nhiệm vụ:** Xác định ai chuẩn bị kịch bản, ai thực hiện, ai phê duyệt tiêu chí nghiệp vụ và ai hỗ trợ sửa lỗi.

**Đáp án gợi ý:** Tester/QA phối hợp BA chuẩn bị kịch bản, dữ liệu và hướng dẫn; người dùng đại diện thực hiện nhiệm vụ; PO/chủ nghiệp vụ phê duyệt tiêu chí và kết quả trong phạm vi quyền; developer hỗ trợ điều tra/sửa defect; vận hành hỗ trợ môi trường nếu cần. Nhóm cần chỉ định rõ một A cho đầu việc UAT theo cơ cấu thật.

### Bài tập 6 — Phát hiện anti-pattern

Một dự án có quy định: “Tester chịu trách nhiệm toàn bộ chất lượng. Developer chỉ cần hoàn thành code. PO sẽ xem demo trước phát hành.”

**Câu hỏi:** Có ít nhất ba rủi ro nào và nên cải thiện ra sao?

**Đáp án gợi ý:** Developer có thể thiếu unit test và trách nhiệm review; tester tham gia quá muộn; PO không cung cấp tiêu chí/expected result; UAT chỉ là demo; vận hành/security không tham gia. Cải thiện bằng refinement chung, unit test của developer, chiến lược test của QA, acceptance criteria được phê duyệt và readiness review theo rủi ro.

## 17. Checklist phối hợp trước khi bàn giao

- [ ] Mỗi yêu cầu quan trọng có **owner, nguồn và tiêu chí chấp nhận** rõ ràng.
- [ ] Developer và tester đã review yêu cầu/testability trước khi hoàn thành code.
- [ ] Developer đã chạy unit test và kiểm tra mã phù hợp với thay đổi.
- [ ] Tester có test case, dữ liệu, oracle, môi trường và liên kết requirement.
- [ ] SME/PO đã xác nhận các quy tắc nghiệp vụ và ngoại lệ quan trọng.
- [ ] Dữ liệu test và quyền truy cập được chuẩn bị an toàn, có thể reset.
- [ ] Defect có bước tái hiện, expected/actual, build và bằng chứng.
- [ ] Bản sửa đã được xác minh và regression theo ảnh hưởng.
- [ ] UAT/validation được thực hiện khi tính phù hợp với công việc người dùng cần xác nhận.
- [ ] Vận hành/security/privacy đã tham gia các cổng readiness thuộc phạm vi.
- [ ] Báo cáo nêu rõ test đã chạy, test chưa chạy, defect còn mở và rủi ro.
- [ ] Người có thẩm quyền đã đưa ra quyết định phát hành/chấp nhận rủi ro theo quy trình.

---

## Ghi nhớ

**Developer** chịu trách nhiệm chất lượng của phần hiện thực, unit test, review và sửa lỗi. **Tester/QA** thiết kế và thực hiện kiểm thử dựa trên yêu cầu, rủi ro và bằng chứng độc lập; phát hiện khoảng trống, báo defect và xác minh bản sửa. **PO/SME** xác định mục tiêu, quy tắc, tiêu chí chấp nhận và ưu tiên; **người dùng đại diện** xác nhận nhiệm vụ trong bối cảnh thực tế; **vận hành, security và chuyên gia khác** bảo đảm các yêu cầu thuộc phạm vi của họ được xem xét. Chất lượng là trách nhiệm chung, nhưng mỗi quyết định cần **đúng người có thẩm quyền, đúng bằng chứng và điểm bàn giao rõ ràng**. Phối hợp từ sớm giúp giảm hiểu sai, phát hiện rủi ro trước phát hành và đưa ra quyết định bàn giao đáng tin cậy.
