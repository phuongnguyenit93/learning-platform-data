# Rà soát yêu cầu, thiết kế, mã nguồn và ca kiểm thử

Một lỗi tính tiền có thể bắt đầu từ nhiều nơi: yêu cầu ghi không rõ phí giao hàng có được giảm hay không; thiết kế đặt công thức ở sai thành phần; mã nguồn cộng cả phí giao vào cơ sở tính giảm; hoặc test case dùng dữ liệu phí giao bằng 0 nên không phát hiện sai lệch. Nếu nhóm chỉ đợi chạy ứng dụng rồi mới tìm lỗi, những sai sót đã xuất hiện từ tài liệu hoặc thiết kế có thể lan qua nhiều công đoạn.

**Rà soát (review)** là hoạt động kiểm tra sản phẩm công việc bằng cách đọc, phân tích và trao đổi có cấu trúc để phát hiện vấn đề trước hoặc ngoài lúc thực thi phần mềm. Đối tượng có thể là yêu cầu, acceptance criteria, thiết kế, API contract, mã nguồn, cấu hình, test case, test data và tài liệu vận hành. Rà soát là một hình thức **kiểm thử tĩnh**: người tham gia đánh giá sản phẩm công việc mà không cần chạy phần mềm đang được xem xét.

Bài học thuộc chương **Kiểm thử tĩnh và động** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Trọng tâm là cách tổ chức review có mục tiêu, phân biệt các loại review, xác định vai trò, sử dụng checklist phù hợp với từng loại tài liệu, ghi nhận và theo dõi phát hiện, đồng thời hiểu cách review phối hợp với phân tích tĩnh bằng công cụ và kiểm thử động.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích review là gì và vì sao review thuộc hoạt động kiểm thử tĩnh.
2. Phân biệt review, static analysis và kiểm thử động.
3. Chọn hình thức review phù hợp với mục tiêu, rủi ro, loại sản phẩm công việc và thời gian.
4. Mô tả các bước chuẩn bị, review cá nhân, trao đổi phát hiện, sửa và theo dõi.
5. Nhận diện vai trò của tác giả, reviewer, moderator/facilitator, người ghi nhận và người quản lý.
6. Áp dụng checklist để rà soát yêu cầu, thiết kế, mã nguồn và test case.
7. Phân loại phát hiện, ghi bằng chứng và theo dõi xử lý mà không vội kết luận mọi nhận xét đều là defect.
8. Đánh giá giới hạn của review và kết hợp nó với static analysis, unit test, integration test và system test.

## 2. Review và kiểm thử tĩnh là gì?

**Review** là việc đánh giá một sản phẩm công việc bởi một hoặc nhiều người để tìm sai lệch, điểm thiếu, rủi ro, sự không nhất quán hoặc cơ hội cải thiện. Người tham gia có thể đọc độc lập, đặt câu hỏi, kiểm tra theo checklist và trao đổi về phát hiện.

**Kiểm thử tĩnh (static testing)** là hoạt động kiểm thử trên sản phẩm công việc mà không thực thi phần mềm. Review là một phương pháp quan trọng của kiểm thử tĩnh. Ngoài review do con người thực hiện, kiểm thử tĩnh còn có thể dùng công cụ để phân tích mã, cấu hình hoặc tài liệu có cấu trúc.

Ví dụ:

- Đọc yêu cầu và phát hiện câu “phản hồi nhanh” chưa có ngưỡng đo.
- Rà soát sơ đồ trạng thái và nhận ra đơn hàng có thể chuyển từ CANCELLED sang PAID mà chưa có quy tắc.
- Review code và phát hiện điều kiện dùng sai dấu so sánh.
- Rà soát test case và thấy expected result được sao chép từ actual result của ứng dụng.

Trong các ví dụ này, người review có thể phát hiện vấn đề mà không cần chạy ứng dụng.

### 2.1. Phân biệt review, static analysis và dynamic testing

| Hoạt động | Đối tượng/cách thực hiện | Ví dụ | Loại bằng chứng |
|---|---|---|---|
| **Review** | Con người đọc và đánh giá sản phẩm công việc theo mục tiêu/checklist | Review yêu cầu, thiết kế, code, test case | Review comment, finding, biên bản và quyết định |
| **Static analysis** | Công cụ hoặc phân tích có hệ thống kiểm tra sản phẩm mà không chạy chức năng đang được đánh giá | Lint, type checking, phát hiện biến chưa dùng, luồng dữ liệu nguy hiểm | Báo cáo phân tích, rule ID, vị trí phát hiện |
| **Dynamic testing** | Thực thi phần mềm hoặc thành phần trong điều kiện cụ thể và so actual với expected | Unit test, API test, system test | Test run, log, response, actual result |

Ba hoạt động bổ sung cho nhau. Công cụ có thể phát hiện một số lỗi cú pháp hoặc mẫu code nguy hiểm nhưng không hiểu đầy đủ ý nghĩa nghiệp vụ. Reviewer có thể nhận ra yêu cầu thiếu quy tắc nhưng không chứng minh được hành vi lúc chạy. Dynamic test cho thấy hành vi trong điều kiện thử nhưng không bảo đảm đã bao phủ mọi nhánh.

### 2.2. Vì sao review có giá trị?

Review có thể:

- Phát hiện lỗi trước khi chúng được triển khai hoặc tích hợp.
- Giảm chi phí sửa sai bằng cách xử lý vấn đề gần nơi nó được tạo ra.
- Làm rõ cách hiểu giữa product, BA, architect, developer, tester và operations.
- Phát hiện mâu thuẫn giữa yêu cầu, thiết kế, mã và test.
- Chia sẻ kiến thức miền, tiêu chuẩn và quy tắc trong nhóm.
- Cải thiện khả năng bảo trì, khả năng kiểm thử và tài liệu.
- Tạo bằng chứng về việc sản phẩm công việc đã được đánh giá.

Review không chỉ là tìm lỗi của tác giả. Một review tốt giúp nhóm hiểu sản phẩm rõ hơn, đưa ra quyết định có căn cứ và cải thiện chất lượng chung.

### 2.3. Review không bảo đảm sản phẩm không có lỗi

Review có giới hạn:

- Người review có thể không hiểu đầy đủ miền nghiệp vụ.
- Checklist có thể thiếu tình huống quan trọng.
- Tài liệu có thể đúng về mặt nội dung nhưng phần mềm thực thi khác.
- Một số lỗi chỉ xuất hiện khi chạy, khi có tải, khi tranh chấp đồng thời hoặc khi phụ thuộc bên ngoài gặp sự cố.
- Review quá dài hoặc thiếu mục tiêu có thể khiến người tham gia bỏ sót phát hiện.

Vì vậy, kết quả review cần được kết hợp với phân tích tĩnh, kiểm thử động, kiểm thử theo rủi ro và bằng chứng vận hành phù hợp.

## 3. Khi nào nên tổ chức review?

Review hữu ích khi có một sản phẩm công việc đủ ổn định để đánh giá, đặc biệt trước một quyết định tiếp theo như duyệt yêu cầu, chốt thiết kế, merge code, phát hành test case hoặc triển khai.

| Thời điểm | Sản phẩm công việc | Mục tiêu review |
|---|---|---|
| Khám phá nhu cầu | Problem statement, user journey, prototype | Nhu cầu có rõ và giải pháp có phù hợp người dùng mục tiêu không? |
| Phân tích yêu cầu | Requirement, user story, acceptance criteria | Có rõ, đủ, nhất quán, ưu tiên và kiểm chứng được không? |
| Thiết kế | Architecture, sequence/state diagram, API contract | Luồng dữ liệu, quyền, trạng thái, lỗi và khả năng phục hồi có hợp lý không? |
| Lập trình | Source code, migration, configuration | Logic có đúng, dễ hiểu, an toàn và tuân theo quy ước không? |
| Thiết kế kiểm thử | Test condition, test case, test data, oracle | Ca thử có kiểm tra đúng rủi ro và expected có căn cứ không? |
| Chuẩn bị phát hành | Release note, runbook, deployment config | Có thể triển khai, giám sát và khôi phục theo kế hoạch không? |
| Sau sự cố | Incident report, root cause analysis, corrective action | Nguyên nhân và hành động phòng ngừa có đủ bằng chứng không? |

Không phải mọi thay đổi đều cần một cuộc họp review chính thức. Một sửa đổi nhỏ có thể được review trong pull request; yêu cầu có ảnh hưởng lớn đến tiền, quyền truy cập hoặc dữ liệu có thể cần review đa chuyên môn với biên bản và quyết định rõ.

## 4. Các hình thức review phổ biến

Các tổ chức có thể đặt tên hoặc điều chỉnh quy trình khác nhau. Những hình thức dưới đây mô tả các mức độ tổ chức thường gặp.

### 4.1. Informal review – Rà soát không chính thức

Đây là hình thức nhẹ, ít thủ tục, ví dụ đồng nghiệp đọc tài liệu, hỏi tác giả về một đoạn code hoặc để lại comment trên pull request.

**Phù hợp khi:**

- Thay đổi nhỏ, rủi ro thấp hoặc cần phản hồi nhanh.
- Nhóm cần làm rõ cách hiểu trước khi tổ chức review chính thức.
- Sản phẩm công việc còn đang phát triển và sẽ được cập nhật liên tục.

**Cần lưu ý:** dù không chính thức, phát hiện quan trọng vẫn nên được ghi lại và xử lý. Không nên dùng một comment miệng làm bằng chứng duy nhất cho quyết định có ảnh hưởng cao.

### 4.2. Walkthrough – Hướng dẫn/đi qua sản phẩm

Tác giả trình bày sản phẩm công việc, giải thích mục tiêu, luồng xử lý và các quyết định; người tham gia đặt câu hỏi, đưa nhận xét và tìm điểm chưa rõ.

**Phù hợp khi:**

- Cần truyền đạt kiến thức hoặc bối cảnh cho nhóm.
- Tài liệu/thiết kế phức tạp và người tham gia cần nghe tác giả giải thích.
- Muốn thu thập nhiều góc nhìn trong buổi trao đổi.

**Điểm mạnh:** giúp chia sẻ kiến thức và làm lộ các giả định khác nhau.

**Rủi ro:** nếu người tham gia chỉ nghe tác giả trình bày, họ có thể ít tự kiểm tra. Nên gửi tài liệu trước, yêu cầu người tham gia chuẩn bị câu hỏi và dành thời gian cho phát hiện cụ thể.

### 4.3. Technical review – Review kỹ thuật

Những người có chuyên môn liên quan đánh giá sản phẩm công việc để xác định tính phù hợp với yêu cầu, tiêu chuẩn, kiến trúc hoặc giải pháp kỹ thuật. Tác giả có thể tham gia giải thích và phản hồi.

**Phù hợp khi:**

- Review kiến trúc, API contract, thiết kế dữ liệu hoặc cơ chế bảo mật.
- Có quyết định kỹ thuật ảnh hưởng nhiều thành phần.
- Cần thống nhất trade-off, tiêu chuẩn hoặc phương án xử lý lỗi.

Review kỹ thuật cần có tiêu chí và phạm vi rõ. Không nên biến buổi review thành cuộc tranh luận sở thích cá nhân nếu không có căn cứ về yêu cầu, rủi ro hoặc tiêu chuẩn.

### 4.4. Inspection – Kiểm tra chính thức

Inspection là hình thức review có cấu trúc và mức chính thức cao. Thường có vai trò rõ, tiêu chí vào/ra, chuẩn bị cá nhân, ghi nhận phát hiện, phân loại và theo dõi sửa chữa.

**Phù hợp khi:**

- Sản phẩm công việc quan trọng hoặc có rủi ro cao.
- Cần hồ sơ review và truy vết chặt.
- Tổ chức cần quy trình kiểm soát chính thức theo tiêu chuẩn/nội bộ.

Inspection không có nghĩa mọi người cùng đọc tài liệu lần đầu trong một cuộc họp dài. Phần đọc và tìm phát hiện độc lập trước buổi trao đổi giúp thời gian họp tập trung vào vấn đề.

### 4.5. So sánh hình thức review

| Hình thức | Mức chính thức | Vai trò/chuẩn bị | Trọng tâm | Khi phù hợp |
|---|---|---|---|---|
| Informal review | Thấp | Linh hoạt, có thể không có vai trò riêng | Phản hồi nhanh | Thay đổi nhỏ, làm rõ sớm |
| Walkthrough | Trung bình | Tác giả dẫn dắt, người tham gia chuẩn bị câu hỏi | Hiểu sản phẩm, chia sẻ kiến thức | Luồng nghiệp vụ/thiết kế cần giải thích |
| Technical review | Trung bình đến cao | Người có chuyên môn, tiêu chí kỹ thuật | Tính phù hợp và quyết định kỹ thuật | Kiến trúc, contract, bảo mật, tích hợp |
| Inspection | Cao | Vai trò, quy trình, checklist và hồ sơ rõ | Phát hiện có hệ thống, theo dõi sửa | Sản phẩm quan trọng/rủi ro cao |

Không nên mặc định inspection luôn tốt hơn informal review. Hình thức phù hợp phụ thuộc mục tiêu, rủi ro, độ trưởng thành quy trình và chi phí cần bỏ ra.

## 5. Quy trình review có cấu trúc

Một quy trình review phổ biến có thể gồm sáu bước. Dự án có thể điều chỉnh số bước nhưng cần giữ các hoạt động cốt lõi: chuẩn bị, đánh giá, ghi nhận, xử lý và theo dõi.

### Bước 1 – Planning: lập kế hoạch

Xác định:

- Sản phẩm công việc và phiên bản cần review.
- Mục tiêu, phạm vi và tiêu chí đánh giá.
- Hình thức review và mức chính thức.
- Người tham gia, chuyên môn cần có và vai trò.
- Thời gian chuẩn bị, thời lượng review và hạn xử lý.
- Cách ghi nhận, phân loại và theo dõi phát hiện.

Ví dụ, review API thanh toán cần người hiểu nghiệp vụ, kiến trúc tích hợp, bảo mật và người phụ trách contract. Chỉ mời người biết cú pháp code có thể bỏ sót quy tắc giao dịch.

### Bước 2 – Initiation: khởi động

Tác giả hoặc người điều phối cung cấp:

- Tài liệu/đường dẫn đúng phiên bản.
- Bối cảnh, mục tiêu và phần nằm ngoài phạm vi.
- Test basis/tiêu chuẩn/checklist áp dụng.
- Cách ghi comment hoặc finding.
- Tiền điều kiện để review có hiệu quả.

Nếu tài liệu thiếu, chưa hoàn chỉnh hoặc không đúng phiên bản, có thể hoãn review hoặc giới hạn kết luận. Không nên review một bản đã cũ rồi dùng kết quả cho bản mới mà không xác nhận khác biệt.

### Bước 3 – Individual review: đọc và đánh giá cá nhân

Mỗi reviewer tự đọc sản phẩm công việc trước buổi trao đổi. Họ có thể:

- Đối chiếu với yêu cầu hoặc tiêu chuẩn.
- Dùng checklist để kiểm tra các điểm dễ bỏ sót.
- Đặt câu hỏi về dữ liệu, trạng thái, ngoại lệ và quyền.
- Đánh dấu vị trí và mô tả phát hiện cụ thể.
- Phân biệt lỗi có bằng chứng với câu hỏi cần làm rõ hoặc gợi ý cải tiến.

Đọc độc lập giúp giảm việc cả nhóm bị ảnh hưởng bởi cách giải thích ban đầu của tác giả.

### Bước 4 – Communication and analysis: trao đổi và phân tích

Nhóm xem xét các phát hiện:

- Xác định phát hiện có liên quan đến mục tiêu review không.
- Làm rõ bằng chứng, điều kiện và hậu quả.
- Phân loại finding: defect/anomaly, câu hỏi, vấn đề quy trình hoặc đề xuất cải tiến.
- Thống nhất mức độ nghiêm trọng và người xử lý khi có đủ căn cứ.
- Ghi quyết định, điểm còn bất đồng và việc cần điều tra thêm.

Mục tiêu là hiểu và xử lý vấn đề, không phải tranh luận để thắng hoặc quy lỗi cho tác giả.

### Bước 5 – Fix and rework: sửa chữa

Tác giả hoặc người được giao:

- Sửa sản phẩm công việc theo quyết định.
- Trả lời câu hỏi hoặc bổ sung căn cứ.
- Cập nhật tài liệu liên quan nếu thay đổi có tác động.
- Ghi lại phần đã sửa và liên kết finding.

Với thay đổi lớn, cần review lại phần sửa và các thành phần bị ảnh hưởng. Không tự đóng finding chỉ vì đã có commit; phải xác nhận sửa đáp ứng tiêu chí.

### Bước 6 – Follow-up and closure: theo dõi và kết thúc

Người điều phối hoặc người được giao kiểm tra:

- Finding đã được xử lý hoặc có quyết định chấp nhận rõ.
- Bằng chứng sửa chữa/review lại đã được lưu.
- Các câu hỏi mở có chủ sở hữu và hạn xử lý.
- Điều kiện kết thúc review đã đạt.
- Bài học hoặc vấn đề quy trình được ghi nhận nếu cần.

Kết thúc review không có nghĩa sản phẩm không còn lỗi. Nó nghĩa là **hoạt động review trong phạm vi đã định đã hoàn tất theo tiêu chí**, với phát hiện và rủi ro còn lại được báo cáo.

### 5.1. Sơ đồ luồng review

~~~mermaid
flowchart TD
    A["Chọn sản phẩm và mục tiêu review"] --> B["Chuẩn bị tài liệu, tiêu chí và reviewer"]
    B --> C{"Sẵn sàng review?"}
    C -- "Chưa" --> B
    C -- "Có" --> D["Reviewer đọc độc lập"]
    D --> E["Ghi finding và câu hỏi"]
    E --> F["Trao đổi, phân loại và quyết định"]
    F --> G["Tác giả sửa / bổ sung"]
    G --> H{"Đã đáp ứng tiêu chí?"}
    H -- "Chưa" --> D
    H -- "Rồi" --> I["Theo dõi, lưu bằng chứng và đóng review"]
~~~

## 6. Vai trò trong review

Một người có thể đảm nhận nhiều vai trò trong review nhẹ; với inspection chính thức, việc phân vai rõ giúp hoạt động công bằng và hiệu quả.

| Vai trò | Trách nhiệm |
|---|---|
| **Author/Producer (tác giả)** | Tạo sản phẩm công việc, cung cấp bối cảnh, trả lời câu hỏi và thực hiện sửa chữa |
| **Review leader/moderator** | Lập kế hoạch, chọn người tham gia, giữ phạm vi và điều phối review |
| **Reviewer** | Đọc độc lập, đối chiếu tiêu chí, ghi phát hiện có căn cứ |
| **Scribe/Recorder** | Ghi finding, câu hỏi, quyết định, người xử lý và trạng thái |
| **Manager/Owner** | Bố trí nguồn lực, quyết định chấp nhận rủi ro hoặc phê duyệt theo thẩm quyền |
| **Domain/Technical expert** | Cung cấp chuyên môn nghiệp vụ/kỹ thuật cần thiết |

### 6.1. Reviewer cần có kỹ năng gì?

- Hiểu sản phẩm công việc và mục tiêu review.
- Biết yêu cầu, tiêu chuẩn hoặc quy tắc làm căn cứ.
- Có kiến thức phù hợp với miền hoặc công nghệ liên quan.
- Có khả năng đọc độc lập, đặt câu hỏi và giải thích phát hiện.
- Phân biệt vấn đề thực tế với sở thích cá nhân.
- Giao tiếp tôn trọng, tập trung vào sản phẩm và rủi ro.

Một reviewer không nhất thiết phải biết mọi thứ. Khi gặp vấn đề ngoài chuyên môn, nên ghi câu hỏi và mời đúng chuyên gia thay vì phỏng đoán.

### 6.2. Tác giả và reviewer có cùng mục tiêu

Tác giả hiểu ý định và bối cảnh của sản phẩm; reviewer đem đến góc nhìn độc lập. Cả hai cùng hướng tới sản phẩm rõ ràng, đúng yêu cầu và dễ duy trì. Tác giả không nên xem comment là đánh giá cá nhân; reviewer không nên dùng review để áp đặt phong cách riêng khi không có căn cứ.

## 7. Checklist rà soát yêu cầu và acceptance criteria

Yêu cầu thường là nơi defect xuất hiện trước khi có code. Checklist giúp người review hỏi có hệ thống thay vì chỉ đọc xem câu chữ có dễ hiểu hay không.

### 7.1. Tính rõ ràng và đầy đủ

- [ ] Mỗi yêu cầu có ID, nguồn, chủ sở hữu và phiên bản.
- [ ] Tác nhân, sự kiện kích hoạt và tiền điều kiện đã rõ.
- [ ] Đầu vào có kiểu, đơn vị, miền giá trị và quy tắc bắt buộc/tùy chọn.
- [ ] Hành vi và kết quả quan sát được được mô tả cụ thể.
- [ ] Trạng thái sau xử lý và tác động phụ quan trọng được xác định.
- [ ] Các nhánh lỗi, timeout, retry, hủy và dữ liệu không hợp lệ được xem xét.
- [ ] Từ mơ hồ như “nhanh”, “an toàn”, “dễ dùng” có tiêu chí đánh giá phù hợp.
- [ ] Không có mâu thuẫn với yêu cầu khác hoặc mâu thuẫn đã có quyết định.

### 7.2. Tính kiểm chứng và truy vết

- [ ] Có acceptance criteria hoặc nguồn expected result đáng tin cậy.
- [ ] Có thể xác định test condition và thiết kế test case.
- [ ] Yêu cầu phi chức năng có điều kiện đo, tải, môi trường và ngưỡng.
- [ ] Có liên kết đến nhu cầu/rủi ro mà yêu cầu giải quyết.
- [ ] Có thể truy vết đến thiết kế, test và quyết định nghiệm thu.
- [ ] Các giả định và câu hỏi chưa giải quyết được ghi lại với người phụ trách.

### 7.3. Ví dụ phát hiện khi review yêu cầu

Yêu cầu ban đầu:

> Hệ thống phải xử lý thanh toán nhanh và không bị trùng.

Finding:

| Mục | Nội dung |
|---|---|
| Vị trí | Yêu cầu thanh toán |
| Vấn đề | “Nhanh” không có ngưỡng; “không bị trùng” chưa định nghĩa giao dịch trùng và tình huống retry |
| Rủi ro | Không thể xác định expected cho timeout/retry hoặc tiêu chí hiệu năng |
| Câu hỏi | Đo thời gian từ lúc nào đến lúc nào? Cùng khóa idempotency xử lý ra sao? Callback lặp có tạo giao dịch mới không? |
| Hành động đề xuất | Chủ sở hữu nghiệp vụ/kiến trúc chốt ngưỡng và quy tắc idempotency; cập nhật acceptance criteria |

Không nên tự đặt một ngưỡng “2 giây” hoặc một chính sách retry nếu chưa có người có thẩm quyền xác nhận.

## 8. Checklist rà soát thiết kế và kiến trúc

Thiết kế quyết định cách các thành phần tương tác và nơi lỗi có thể phát sinh. Review nên xem xét cả luồng bình thường lẫn điều kiện lỗi.

### 8.1. Kiến trúc và ranh giới thành phần

- [ ] Trách nhiệm của từng thành phần rõ, không có logic nghiệp vụ quan trọng bị đặt sai nơi.
- [ ] Ranh giới tin cậy, xác thực và phân quyền được xác định.
- [ ] Các phụ thuộc bên ngoài và giả định về khả dụng được ghi nhận.
- [ ] Luồng dữ liệu nhạy cảm và nơi lưu trữ được kiểm soát.
- [ ] Có cơ chế quan sát trạng thái qua log/metric/trace phù hợp.
- [ ] Thiết kế có thể kiểm thử: tạo dữ liệu, điều khiển thời gian, cô lập phụ thuộc và reset trạng thái.

### 8.2. API contract và dữ liệu

- [ ] Tên trường, kiểu, đơn vị, format và nullability thống nhất.
- [ ] Quy tắc tương thích phiên bản và thay đổi schema rõ.
- [ ] Mã trạng thái và cấu trúc lỗi có ý nghĩa nhất quán.
- [ ] Timeout, retry, idempotency và thứ tự thông điệp được định nghĩa.
- [ ] Quy tắc làm tròn, múi giờ, encoding và giới hạn dữ liệu rõ.
- [ ] Có xử lý khi dịch vụ phụ thuộc không sẵn sàng hoặc trả dữ liệu không hợp lệ.

### 8.3. Trạng thái, đồng thời và phục hồi

- [ ] Các trạng thái hợp lệ và chuyển trạng thái bị cấm được mô tả.
- [ ] Điều kiện cạnh tranh và thứ tự cập nhật dữ liệu được xem xét.
- [ ] Có cơ chế ngăn giao dịch trùng hoặc cập nhật mất dữ liệu khi cần.
- [ ] Hành vi sau timeout/callback lặp/partial failure được xác định.
- [ ] Có cách phục hồi, đối soát hoặc bù trừ khi nhiều thành phần không cùng thành công.

### 8.4. Ví dụ review thiết kế

Giả sử thiết kế đặt vé gồm bước đọc ghế còn trống, sau đó tạo booking. Reviewer đặt câu hỏi: **hai request đồng thời có thể cùng đọc thấy ghế trống không?** Nếu có, thiết kế phải nêu cơ chế đảm bảo chỉ một booking được xác nhận, ví dụ ràng buộc duy nhất/giao dịch nguyên tử hoặc cơ chế khóa phù hợp.

Finding không nên chỉ viết “thiết kế có race condition”. Hãy ghi vị trí, điều kiện kích hoạt, hậu quả có thể xảy ra và câu hỏi/đề xuất cần xác nhận. Sau khi cập nhật thiết kế, bổ sung test condition cho concurrency test và kiểm tra trạng thái cuối.

## 9. Checklist review mã nguồn

Code review thường được tích hợp trong pull request hoặc quy trình merge. Mục tiêu là kiểm tra logic, độ an toàn, tính dễ hiểu và khả năng bảo trì; không chỉ xem code có chạy hay không.

### 9.1. Tính đúng và logic

- [ ] Mã triển khai đúng yêu cầu và acceptance criteria có liên quan.
- [ ] Điều kiện biên dùng đúng toán tử và đơn vị.
- [ ] Các nhánh lỗi/ngoại lệ được xử lý.
- [ ] Không có nhánh không thể đạt hoặc logic trùng lặp gây lệch hành vi.
- [ ] Trạng thái được cập nhật đúng thứ tự và không mất dữ liệu.
- [ ] Kiểu dữ liệu, null, overflow và phép tính được xử lý phù hợp.

### 9.2. Bảo mật và dữ liệu

- [ ] Quyền được kiểm tra ở phía có thẩm quyền, không tin dữ liệu do client tự gửi.
- [ ] Truy vấn dùng tham số hóa hoặc cơ chế an toàn phù hợp.
- [ ] Đầu ra được encode theo ngữ cảnh khi cần.
- [ ] Bí mật không bị ghi vào log hoặc commit.
- [ ] Dữ liệu nhạy cảm được bảo vệ và chỉ truy cập trong phạm vi cần thiết.
- [ ] Lỗi không làm lộ stack trace, token hoặc thông tin nội bộ cho người dùng.

### 9.3. Khả năng bảo trì và kiểm thử

- [ ] Tên biến/hàm mô tả đúng ý nghĩa.
- [ ] Hàm có trách nhiệm rõ và độ phức tạp hợp lý.
- [ ] Logic nghiệp vụ có thể kiểm thử độc lập khi phù hợp.
- [ ] Có unit/component test cho nhánh và biên quan trọng.
- [ ] Test không phụ thuộc thứ tự hoặc dữ liệu dùng chung ngoài ý muốn.
- [ ] Log/metric đủ hỗ trợ điều tra nhưng không chứa dữ liệu nhạy cảm.
- [ ] Thay đổi có cập nhật tài liệu/API contract và migration liên quan.

### 9.4. Ví dụ: review điều kiện tính giảm giá

Giả sử đặc tả quy định mã giảm 10% trên tiền hàng, tối đa 100.000đ; phí giao hàng cộng sau giảm. Đoạn code sau có defect:

~~~python
def total_after_discount(item_amount: int, shipping_fee: int) -> int:
    # Lỗi: phí giao hàng bị đưa vào cơ sở tính giảm.
    discount = min((item_amount + shipping_fee) * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee
~~~

Reviewer có thể phát hiện bằng cách đối chiếu công thức với đặc tả. Với tiền hàng 800.000đ và phí giao 30.000đ, code trên giảm 83.000đ và trả 747.000đ, trong khi expected là giảm 80.000đ và trả 750.000đ.

Phiên bản sửa theo giả định đặc tả:

~~~python
def total_after_discount(item_amount: int, shipping_fee: int) -> int:
    discount = min(item_amount * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee
~~~

Review code giúp phát hiện sai logic, nhưng cần unit test với phí giao dương và dữ liệu dưới mức trần để xác nhận hành vi. Nếu chỉ thử phí giao bằng 0, hai công thức có thể cho cùng kết quả và defect bị bỏ sót.

## 10. Checklist rà soát test case và test data

Review test case giúp tránh việc test suite có nhiều ca nhưng expected sai, dữ liệu không phân biệt được hành vi hoặc rủi ro quan trọng chưa được kiểm tra.

### 10.1. Căn cứ và mục tiêu

- [ ] Test case liên kết đúng requirement/risk ID và phiên bản test basis.
- [ ] Mục tiêu kiểm tra rõ, có thể hiểu trong một câu.
- [ ] Test condition phản ánh hành vi, nhánh hoặc rủi ro cụ thể.
- [ ] Expected result có oracle đáng tin, không lấy từ actual của sản phẩm.
- [ ] Các giả định hoặc câu hỏi mở được ghi rõ.

### 10.2. Tiền điều kiện, dữ liệu và bước thực hiện

- [ ] Tiền điều kiện thiết lập đúng trạng thái cần kiểm tra.
- [ ] Dữ liệu có giá trị đại diện, biên và không hợp lệ theo phạm vi.
- [ ] Dữ liệu thực sự phân biệt hành vi đúng và cách triển khai sai có thể xảy ra.
- [ ] Các bước cụ thể, tuần tự và có thể lặp lại.
- [ ] Môi trường, build, tài khoản, quyền và phụ thuộc được xác định.
- [ ] Có cleanup/reset để tránh ảnh hưởng test khác.

### 10.3. Expected, actual và bằng chứng

- [ ] Expected ghi rõ giá trị, đơn vị, trạng thái, thông báo và tác động liên quan.
- [ ] Actual có thể ghi nhận bằng response, log, database, ảnh hoặc số đo.
- [ ] Test có thể phân biệt PASS, FAIL, BLOCKED và NOT RUN.
- [ ] Có bằng chứng đủ để tái hiện và điều tra.
- [ ] Test không chỉ kiểm tra UI nếu yêu cầu còn liên quan trạng thái hoặc giao dịch.
- [ ] Mức ưu tiên phản ánh hậu quả nếu defect bị bỏ sót.

### 10.4. Ví dụ finding trong review test case

Test case ban đầu:

> Nhập SAVE10, nhấn áp dụng, kiểm tra tổng tiền đúng.

Finding:

| Mục | Nội dung |
|---|---|
| Vấn đề | Thiếu tiền hàng, phí giao, trạng thái mã và expected cụ thể |
| Rủi ro | Không thể lặp lại; dữ liệu có thể không phát hiện lỗi giảm nhầm phí |
| Cải thiện | Dùng tiền hàng 800.000đ, phí 30.000đ, mã hợp lệ; expected giảm 80.000đ, tổng 750.000đ |
| Bổ sung | Thêm test vượt trần, làm tròn, mã hết hạn và phí bằng 0 |

Review không chỉ sửa câu chữ. Nó đánh giá liệu test có khả năng phát hiện sai lệch thực tế hay không.

## 11. Ghi nhận và phân loại phát hiện

Không phải mọi comment đều là defect. Phân loại giúp nhóm biết việc nào cần sửa, việc nào cần quyết định và việc nào chỉ là gợi ý.

| Loại phát hiện | Ý nghĩa | Ví dụ |
|---|---|---|
| **Defect/anomaly** | Sản phẩm công việc không đáp ứng yêu cầu, tiêu chuẩn hoặc quy tắc áp dụng | Công thức giảm giá tính cả phí giao |
| **Question/clarification** | Thiếu thông tin hoặc có điểm cần người có thẩm quyền giải thích | Không rõ mã hết hạn tại đúng thời điểm nào |
| **Inconsistency** | Hai phần tài liệu/thiết kế/mã mô tả hoặc thực hiện khác nhau | API contract nói amount là đồng, client hiểu là nghìn đồng |
| **Risk/concern** | Có điều kiện có thể dẫn đến vấn đề nhưng cần điều tra thêm | Retry chưa có giới hạn và chưa rõ tác động |
| **Improvement suggestion** | Đề xuất cải thiện nhưng chưa chắc là sai lệch bắt buộc | Đổi tên hàm để dễ hiểu hơn |
| **Process issue** | Vấn đề trong cách tạo, review hoặc quản lý sản phẩm công việc | Không có người sở hữu quyết định cho acceptance criteria |

Một finding nên mô tả:

1. **Vị trí:** file, section, dòng, sơ đồ hoặc test ID.
2. **Điều kiện/bối cảnh:** khi nào vấn đề xuất hiện hoặc vì sao có rủi ro.
3. **Bằng chứng:** câu chữ, luồng, đoạn code hoặc kết quả phân tích.
4. **Tiêu chí đối chiếu:** requirement, rule, standard hoặc checklist nào.
5. **Ảnh hưởng:** điều gì có thể xảy ra nếu không xử lý.
6. **Hành động:** sửa, làm rõ, điều tra, chấp nhận hoặc ghi nhận cải tiến.
7. **Người xử lý và trạng thái:** owner, thời hạn và kết quả theo dõi.

### 11.1. Mẫu finding

| Trường | Ví dụ |
|---|---|
| Finding ID | REV-PRICE-004 |
| Review artifact | pricing_service.py, phiên bản commit đã xác định |
| Vị trí | Hàm total_after_discount |
| Loại | Defect/anomaly |
| Tiêu chí | REQ-PRICE-01: không giảm phí giao hàng |
| Mô tả | Công thức sử dụng item_amount + shipping_fee làm cơ sở tính giảm |
| Bằng chứng | Với 800.000đ và 30.000đ, công thức cho giảm 83.000đ thay vì 80.000đ |
| Ảnh hưởng | Tổng tiền thấp hơn đặc tả, sai đối soát |
| Hành động | Sửa công thức; bổ sung unit test với phí giao dương |
| Owner/status | Người được giao xử lý; Open → Fixed → Verified |

Các giá trị trong mẫu là minh họa. Không ghi token, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân thô trong finding.

### 11.2. Severity và priority

- **Severity (mức nghiêm trọng)** mô tả mức tác động nếu vấn đề xảy ra.
- **Priority (mức ưu tiên)** mô tả thứ tự xử lý trong bối cảnh nguồn lực, thời hạn và rủi ro hiện tại.

Một finding có thể severity cao nhưng priority xử lý phụ thuộc điều kiện phát hành, khả năng khai thác và biện pháp giảm thiểu. Không nên gán mức chỉ theo cảm giác; dùng tiêu chí phân loại của dự án và ghi lý do.

## 12. Điều phối cuộc review hiệu quả

### 12.1. Giới hạn phạm vi và thời lượng

Review một tài liệu quá dài trong một phiên có thể làm giảm khả năng tập trung. Có thể chia theo:

- Module/thành phần hoặc section.
- Luồng nghiệp vụ.
- Rủi ro hoặc yêu cầu.
- Thay đổi trong một pull request.
- Loại sản phẩm công việc.

Gửi tài liệu trước, giới hạn lượng nội dung cần review và nêu rõ tiêu chí. Nếu phát hiện một vấn đề cấu trúc lớn, có thể tạm dừng và yêu cầu sửa nền tảng trước khi review chi tiết.

### 12.2. Tập trung vào sản phẩm, không đánh giá con người

Ngôn ngữ review nên mô tả hành vi hoặc bằng chứng:

- Nên viết: “Điều kiện này không xử lý trường hợp timestamp bằng thời điểm hết hạn; yêu cầu R-01 quy định tại mốc đó phải từ chối.”
- Tránh viết: “Bạn viết logic thời gian rất cẩu thả.”

Comment tốt chỉ ra vị trí, căn cứ và tác động. Nếu chưa chắc, đặt câu hỏi thay vì khẳng định.

### 12.3. Khi nào nên dừng review?

Có thể kết thúc hoặc tạm dừng khi:

- Phạm vi đã được xem xét theo tiêu chí.
- Các finding được ghi nhận và có owner.
- Các vấn đề blocker được chuyển xử lý.
- Tài liệu cần sửa lớn và review chi tiết tiếp theo chưa có ý nghĩa.
- Thời lượng đã hết; phần còn lại được lập lịch hoặc ghi rõ chưa review.

Không đánh dấu toàn bộ sản phẩm “đã review” nếu mới xem một phần. Ghi phạm vi và giới hạn thực tế.

## 13. Chỉ số và cải tiến hoạt động review

Đo lường giúp nhóm tìm điểm nghẽn và cải thiện cách review, không dùng để xếp hạng cá nhân một cách máy móc.

| Chỉ số | Cách hiểu | Câu hỏi khi diễn giải |
|---|---|---|
| **Review coverage** | Phần sản phẩm công việc/rủi ro trong phạm vi đã được review | Có phần quan trọng nào chưa có reviewer phù hợp? |
| **Finding density** | Số finding trên đơn vị nội dung/độ lớn sản phẩm | Finding tập trung ở loại artifact hoặc quy trình nào? |
| **Defect removal effectiveness** | Tỷ lệ vấn đề được phát hiện trước khi đi sang giai đoạn sau hoặc trước phát hành theo định nghĩa nhóm | Có defect nào thường chỉ xuất hiện sau tích hợp/production? |
| **Review turnaround time** | Thời gian từ khi yêu cầu review đến khi hoàn tất | Review chậm do phạm vi lớn, thiếu người hay thiếu tài liệu? |
| **Rework rate** | Phần công việc phải sửa sau review | Yêu cầu, tiêu chuẩn hoặc hướng dẫn nào cần cải thiện? |
| **Review participation** | Mức tham gia của reviewer phù hợp | Có thiếu góc nhìn nghiệp vụ, bảo mật hoặc vận hành không? |

Các chỉ số cần định nghĩa cách tính, mẫu và thời gian đo. Finding density cao không nhất thiết nghĩa reviewer giỏi hơn; có thể sản phẩm có chất lượng đầu vào thấp hoặc review scope khác nhau. Finding ít cũng không chứng minh sản phẩm tốt nếu checklist nghèo hoặc reviewer thiếu chuyên môn.

## 14. Review phối hợp với kiểm thử động và quy trình phát triển

Review và dynamic testing trả lời những câu hỏi khác nhau:

| Review/static testing có thể phát hiện | Dynamic testing cần bổ sung để xác nhận |
|---|---|
| Yêu cầu thiếu quy tắc hết hạn | Chạy các mốc trước, đúng và sau thời điểm hết hạn sau khi oracle được chốt |
| Thiết kế thiếu xử lý tranh chấp ghế | Gửi hai request đồng thời, kiểm tra trạng thái cuối trong inventory/booking |
| Code tính sai cơ sở giảm giá | Unit/integration test với phí giao dương và dữ liệu dưới trần |
| Test case không có expected cụ thể | Thực thi ca sau khi oracle và dữ liệu được hoàn thiện |
| API contract thiếu quy tắc retry | Kiểm thử timeout/callback lặp trên môi trường tích hợp |
| Cấu hình quyền có nguy cơ quá rộng | Kiểm thử truy cập với các vai trò/tài khoản thực tế trong môi trường được phép |

### 14.1. Một vòng làm việc phối hợp

~~~mermaid
flowchart LR
    A["Yêu cầu"] --> B["Review yêu cầu"]
    B --> C["Thiết kế và review thiết kế"]
    C --> D["Code + review + static analysis"]
    D --> E["Unit / component test"]
    E --> F["Integration / system test"]
    F --> G["Đánh giá bằng chứng"]
    G --> H["Sửa và review lại"]
    H --> D
~~~

Vòng này có thể lặp ở từng story hoặc thay đổi. Review giúp ngăn lỗi sớm; dynamic test xác nhận hành vi trong điều kiện chạy; kết quả test lại tạo thông tin để cải tiến yêu cầu, thiết kế và checklist.

### 14.2. Ví dụ phát hiện từ review đến test

1. Review yêu cầu phát hiện chưa định nghĩa phí giao có được giảm không.
2. Product/BA xác nhận phí giao không được giảm và cập nhật acceptance criteria.
3. Review thiết kế xác định dịch vụ pricing phải tính discount trên item amount.
4. Review code phát hiện hàm cộng shipping fee vào cơ sở tính discount.
5. Unit test với item amount 800.000đ và shipping 30.000đ xác nhận expected discount 80.000đ.
6. Integration test kiểm tra API, giỏ hàng và báo giá nhất quán.
7. Regression test các ngưỡng, mã hết hạn và trường hợp không có phí giao.

Mỗi bước có một loại bằng chứng khác nhau. Không nên bỏ bước review chỉ vì đã có unit test; cũng không nên kết luận code đúng chỉ vì review không tìm thấy comment.

## 15. Bài tập thực hành

### Bài 1 – Chọn hình thức review

Một tài liệu API mới định nghĩa luồng thanh toán, callback, timeout và retry. Hình thức review nào phù hợp? Ai nên tham gia và vì sao?

**Gợi ý:** technical review có thể phù hợp, với architect, developer phụ trách payment, tester/integration, security và người hiểu nghiệp vụ. Nếu hệ thống có rủi ro cao hoặc cần hồ sơ chính thức, có thể áp dụng inspection cho phần contract/thiết kế quan trọng. Walkthrough có thể bổ sung để tác giả giải thích luồng.

### Bài 2 – Tìm finding trong yêu cầu

Yêu cầu: “Hệ thống gửi thông báo ngay lập tức khi đơn hàng thay đổi.”

Hãy ghi ít nhất bốn câu hỏi hoặc finding.

**Gợi ý:** “ngay lập tức” là bao lâu; trạng thái nào kích hoạt; kênh nào; người nhận nào; nếu dịch vụ thông báo lỗi thì retry ra sao; có chống gửi trùng không; đo sent, delivered hay read; người dùng tắt thông báo thì xử lý thế nào?

### Bài 3 – Review đoạn code

Đặc tả quy định số lượng từ 1 đến 99. Review điều kiện sau:

~~~python
def valid_quantity(quantity):
    return quantity >= 1 or quantity <= 99
~~~

**Đáp án:** Dùng OR khiến nhiều giá trị ngoài miền vẫn được chấp nhận. Cần AND:

~~~python
def valid_quantity(quantity):
    return 1 <= quantity <= 99
~~~

Trong hệ thống thực tế, cần kiểm tra thêm kiểu dữ liệu, boolean, null và contract đầu vào. Unit test nên có 0, 1, 2, 98, 99, 100 và sai kiểu.

### Bài 4 – Review test case

Test case ghi: “Nhập mã giảm giá, nhấn áp dụng, kiểm tra tổng tiền đúng.” Nêu ba thiếu sót quan trọng và cách sửa.

**Gợi ý:** Thiếu tiền điều kiện/trạng thái mã, dữ liệu tiền hàng/phí giao, expected cụ thể và oracle. Bổ sung giỏ hợp lệ, mã còn hạn, tiền hàng 800.000đ, phí 30.000đ, expected giảm 80.000đ và tổng 750.000đ theo đặc tả đã duyệt.

### Bài 5 – Phân loại phát hiện

Phân loại các comment:

1. “Không rõ timestamp hết hạn tính theo UTC hay giờ địa phương.”
2. “Hàm tính discount cộng cả shipping fee, trái REQ-PRICE-01.”
3. “Tên biến này có thể đổi cho dễ đọc hơn.”
4. “API contract nói amount là đồng, UI đang diễn giải là nghìn đồng.”

**Đáp án tham khảo:** (1) Question/clarification; (2) Defect/anomaly; (3) Improvement suggestion nếu chưa vi phạm quy ước; (4) Inconsistency, có thể là defect cần điều tra và sửa.

### Bài 6 – Review và dynamic testing

Review code không phát hiện lỗi trong hàm giữ ghế. Vì sao vẫn cần integration/concurrency test?

**Gợi ý:** Lỗi tranh chấp có thể phụ thuộc thời điểm hai request cùng đọc/ghi dữ liệu và cơ chế transaction/database. Đọc code không thay thế việc quan sát trạng thái cuối dưới tải đồng thời.

## 16. Checklist tổng hợp tổ chức review

- [ ] Sản phẩm công việc, phiên bản, mục tiêu và phạm vi review rõ.
- [ ] Có test basis/tiêu chuẩn/checklist phù hợp với loại artifact.
- [ ] Người tham gia có chuyên môn cần thiết và vai trò rõ.
- [ ] Tài liệu được gửi trước để reviewer đọc độc lập.
- [ ] Review tập trung vào bằng chứng, yêu cầu, rủi ro và chất lượng sản phẩm.
- [ ] Finding có vị trí, mô tả, căn cứ, ảnh hưởng và hành động.
- [ ] Phân biệt defect, câu hỏi, rủi ro, inconsistency và gợi ý cải tiến.
- [ ] Có owner, thời hạn và trạng thái theo dõi.
- [ ] Sửa chữa được xác nhận; review lại phần thay đổi khi cần.
- [ ] Có tiêu chí kết thúc và ghi phạm vi chưa được xem xét.
- [ ] Kết quả review được liên kết với test, defect và quyết định phát hành.
- [ ] Review được kết hợp với static analysis và dynamic testing phù hợp.

## 17. Ghi nhớ

**Review là kiểm thử tĩnh bằng cách đọc và đánh giá sản phẩm công việc mà không thực thi phần mềm.** Review có thể áp dụng cho yêu cầu, thiết kế, mã nguồn, test case và tài liệu vận hành. Các hình thức phổ biến gồm informal review, walkthrough, technical review và inspection; chọn hình thức theo mục tiêu, rủi ro và mức chính thức cần thiết.

Một quy trình review hiệu quả có chuẩn bị, đọc độc lập, trao đổi phát hiện, phân loại, sửa và theo dõi. Checklist nên phù hợp với artifact: yêu cầu cần rõ và kiểm chứng được; thiết kế cần nhất quán về luồng, dữ liệu, trạng thái và phụ thuộc; code cần đúng logic, an toàn và dễ bảo trì; test case cần có oracle, dữ liệu, expected và khả năng tái hiện.

Review không thay thế phân tích tĩnh bằng công cụ hoặc kiểm thử động. Hãy kết hợp các cách tiếp cận để phát hiện vấn đề ở nhiều thời điểm, ghi bằng chứng và đưa phản hồi trở lại hoạt động phát triển. Mục tiêu là cải thiện sản phẩm và giảm rủi ro, không phải tìm người để quy lỗi.
