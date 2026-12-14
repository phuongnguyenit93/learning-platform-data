# Phát hiện và phản hồi sớm trong vòng đời phát triển

Một lỗi tính hạn nộp bài có thể được phát hiện khi người phân tích đọc yêu cầu, khi kỹ sư xem thiết kế, lúc chạy unit test, trong buổi nghiệm thu hoặc sau khi hàng nghìn học viên bị từ chối bài nộp. **Cùng một vấn đề, thời điểm phát hiện khác nhau dẫn tới hậu quả và công sức xử lý khác nhau.** Khi phát hiện từ sớm, nhóm có cơ hội làm rõ quy tắc, sửa thiết kế hoặc sửa một phần mã nhỏ trước khi những quyết định sai lan rộng sang giao diện, API, dữ liệu và tài liệu hướng dẫn.

Nguyên tắc **phát hiện và phản hồi sớm** (*early testing and early feedback*) khuyến khích đưa hoạt động kiểm chứng, trao đổi về rủi ro và phản hồi chất lượng vào **mọi giai đoạn có sản phẩm công việc để đánh giá**, thay vì chờ đến lúc chức năng hoàn thành mới bàn giao cho người kiểm thử. Giá trị cốt lõi không phải là “kiểm thử càng nhiều và càng sớm càng tốt”, mà là **đặt đúng câu hỏi sớm đủ để người tạo ra quyết định còn có thể điều chỉnh hiệu quả**, đồng thời tiếp tục kiểm tra ở những giai đoạn sau khi đã có bằng chứng thực thi và sử dụng thực tế.

Bài thuộc chương **Nguyên tắc kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Tư duy phát hiện và phản hồi sớm kết nối các kiến thức nền tảng về **error – defect – failure, verification – validation, cấp độ và loại kiểm thử, thiết kế test case, dữ liệu và môi trường, kiểm thử thủ công/tự động, ghi nhận lỗi và bao phủ dựa trên rủi ro**. Đây là nguyên tắc xuyên suốt hoạt động kỹ thuật và sản phẩm, không chỉ là nhiệm vụ của một vai trò tên “tester”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **vì sao phát hiện sớm** thường hạn chế lan truyền khiếm khuyết, công sức làm lại và rủi ro, đồng thời nhận biết những giới hạn của nhận định này.
2. Phân biệt **phòng ngừa**, **phát hiện**, **phản hồi** và **khắc phục**; chỉ ra sản phẩm công việc, người nhận phản hồi và bằng chứng cần có trong từng giai đoạn.
3. Lựa chọn hoạt động **review tĩnh, phân tích yêu cầu, phân tích thiết kế, kiểm thử động, tự động hóa liên tục và validation** phù hợp với thời điểm.
4. Thiết kế ví dụ test case, dữ liệu biên, oracle và phép kiểm tra hợp đồng ngay từ lúc yêu cầu còn đang được thảo luận.
5. Tổ chức vòng phản hồi ngắn có tín hiệu tin cậy, thông tin tái hiện được, chủ sở hữu rõ ràng và quyết định xử lý cụ thể.
6. Đo chất lượng phản hồi bằng những chỉ số phù hợp, tránh nhầm số test PASS với mức an toàn của sản phẩm.
7. Áp dụng nguyên tắc vào một luồng phát triển từ yêu cầu tới vận hành mà vẫn ưu tiên theo **khả năng xảy ra và tác động của rủi ro**.

## 1. Phát hiện sớm là phát hiện điều gì?

Đừng chỉ hình dung kiểm thử là nhấn nút trong một ứng dụng đã chạy. Một sản phẩm phần mềm được tạo qua nhiều **sản phẩm công việc**: giả thuyết nhu cầu, user story, tiêu chí chấp nhận, mô hình dữ liệu, sơ đồ trạng thái, mã nguồn, hợp đồng API, script triển khai và cấu hình. **Khiếm khuyết (defect)** có thể xuất hiện ở bất kỳ sản phẩm công việc nào trong số đó.

Ví dụ một tài liệu ghi “học viên có thể nộp bài trước hạn”, nhưng không nói rõ **hạn theo múi giờ nào**, **mốc nộp hợp lệ là khi thiết bị gửi hay khi máy chủ nhận** hoặc **đúng thời điểm hạn có được chấp nhận không**. Ngay cả khi chưa viết code, đây đã là một **khoảng trống yêu cầu** có thể dẫn đến nhiều cách triển khai và kiểm thử không nhất quán.

### 1.1. Phân biệt error, defect và failure theo dòng thời gian

| Khái niệm | Khi nào có thể nhận biết? | Ví dụ trong tính năng nộp bài |
| --- | --- | --- |
| **Error – sai sót con người** | Trong phân tích, thiết kế, lập trình, thao tác cấu hình hoặc vận hành | Người thiết kế giả định mọi thiết bị đều dùng cùng múi giờ với máy chủ |
| **Defect – khiếm khuyết trong sản phẩm công việc** | Có thể phát hiện từ review tĩnh hoặc khi kiểm thử động | Thiết kế so thời gian thiết bị với hạn lưu dưới dạng UTC mà không chuyển đổi đúng |
| **Failure – hành vi sai khi thực thi** | Xuất hiện khi điều kiện kích hoạt xảy ra trong hoạt động thực tế | Bài nộp trước hạn theo quy tắc nghiệp vụ bị từ chối trên một thiết bị ở múi giờ khác |

Không phải mọi error đều trở thành defect; không phải mọi defect đều bộc lộ failure trong mỗi lần chạy. **Một test case FAIL cũng chưa xác nhận nguyên nhân**: điều kiện thử, test script hay môi trường có thể sai. Phản hồi sớm có giá trị khi ghi rõ **điều đã quan sát**, **chuẩn đối chiếu** và **giả thuyết cần kiểm chứng**.

~~~mermaid
flowchart LR
    A["Quyết định / sản phẩm công việc"] --> B["Review, ví dụ, phép kiểm tra"]
    B --> C{"Có điểm chưa phù hợp?"}
    C -- "Có" --> D["Phản hồi có bằng chứng"]
    D --> E["Làm rõ hoặc sửa"]
    E --> F["Xác minh lại"]
    F --> A
    C -- "Chưa thấy" --> G["Tiếp tục phát triển và kiểm chứng ở mức tiếp theo"]
~~~

### 1.2. Phòng ngừa, phát hiện, phản hồi, khắc phục là bốn việc khác nhau

| Hoạt động | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Phòng ngừa** | Giảm khả năng đưa defect vào sản phẩm công việc | Mẫu yêu cầu buộc ghi múi giờ và quy tắc tính hạn; quy ước code review |
| **Phát hiện** | Tìm điểm sai, thiếu hoặc mâu thuẫn hiện có | Reviewer nhận ra chưa định nghĩa thế nào là “nộp đúng hạn” |
| **Phản hồi** | Chuyển phát hiện thành thông tin để người có thẩm quyền quyết định | QA nêu hai diễn giải cạnh tranh, hậu quả và câu hỏi cần product trả lời |
| **Khắc phục/cải tiến** | Sửa điều sai và tránh lặp lại | Product chốt quy tắc, dev sửa thiết kế/code, nhóm thêm test hồi quy |

**Phát hiện mà không có phản hồi hữu ích** dễ tạo một danh sách vấn đề bị bỏ quên. **Phản hồi mà không được xác minh sau sửa** có thể chỉ tạo cảm giác đã giải quyết. Vì vậy, vòng phản hồi hoàn chỉnh phải có **người nhận – quyết định – hành động – kiểm chứng – cập nhật kiến thức dùng chung**.

### 1.3. Vì sao phát hiện sớm thường có lợi?

Khi một giả định sai còn nằm trong user story, có thể chỉ cần một cuộc trao đổi và một chỉnh sửa tiêu chí chấp nhận. Nếu giả định ấy đã được đưa vào schema, API, giao diện, test script và dữ liệu, việc sửa có thể đòi hỏi thay đổi nhiều thành phần, migration và kiểm tra tương thích. Nếu đã phát hành, còn phải tính tới hỗ trợ người dùng, hoàn tác và khôi phục dữ liệu.

Tuy nhiên, **không có tỉ lệ chi phí cố định** như “sửa sau phát hành luôn tốn gấp 100 lần”. Công sức thực tế phụ thuộc bản chất lỗi, kiến trúc, tự động hóa, khả năng phát hiện, cách triển khai và phạm vi ảnh hưởng. Có lỗi chỉ biểu hiện dưới tải hoặc thiết bị thật, không thể nhận diện chắc chắn trong review ban đầu. Nguyên tắc đúng là: **đưa ra phép kiểm chứng sớm nhất mà ta có thể tạo bằng chứng đáng tin và hành động được**.

## 2. Thời điểm phát hiện phù hợp với từng sản phẩm công việc

Phát triển thường lặp qua những bước khám phá, đặc tả, thiết kế, hiện thực, tích hợp, phát hành và vận hành. Trong mô hình tuần tự hay Agile, tên giai đoạn có thể khác nhau; điều quan trọng là **không phải đợi “giai đoạn test” mới nói tới chất lượng**.

| Thời điểm/sản phẩm công việc | Câu hỏi kiểm chứng sớm | Hoạt động cụ thể | Phản hồi cho ai? |
| --- | --- | --- | --- |
| **Khám phá nhu cầu** – vấn đề, hành trình người dùng | Có đang giải quyết đúng vấn đề, cho đúng nhóm người dùng? | Phỏng vấn, quan sát công việc, prototype, đánh giá giả thuyết | Product, thiết kế, người đại diện nghiệp vụ |
| **Yêu cầu** – user story, acceptance criteria | Quy tắc có rõ, nhất quán và kiểm chứng được không? | Review, ví dụ phản chứng, bảng quyết định, phân tích giá trị biên | Product, BA, QA, dev |
| **Thiết kế** – mô hình trạng thái, API, dữ liệu | Có xử lý đồng thời, quyền, lỗi phụ thuộc và tính nhất quán không? | Review sơ đồ, threat modeling, xét bất biến, kiểm tra hợp đồng | Tech lead, kiến trúc, dev, QA |
| **Mã nguồn** – hàm, lớp, component | Code có thực thi đúng quy tắc, không tạo sai sót dễ thấy? | Code review, static analysis, lint/type check, unit test | Tác giả code và reviewer |
| **Tích hợp liên tục** – build, dịch vụ kết nối | Các thành phần có cùng hiểu hợp đồng và dữ liệu không? | Contract test, integration test, kiểm tra schema và quyền | Nhóm dịch vụ liên quan |
| **Môi trường gần thực tế** – ứng dụng hoàn chỉnh | Luồng đầu cuối, cấu hình, hiệu năng và khả dụng có phù hợp không? | E2E, bảo mật, hiệu năng, khả năng tiếp cận, UAT | Nhóm sản phẩm, vận hành, bên chấp nhận |
| **Phát hành và vận hành** – bản chạy thực tế | Có failure ngoài điều kiện đã mô phỏng không? Rủi ro còn lại thế nào? | Canary, theo dõi chỉ số, cảnh báo, phản hồi hỗ trợ, phân tích sự cố | Dev, QA, SRE/vận hành, product |

Đây là **các điểm kiểm chứng bổ sung nhau**. Một review yêu cầu tốt không thay cho việc đo hệ thống thực; E2E PASS không thay cho việc xác nhận nhu cầu người dùng. Mỗi bằng chứng chỉ có giá trị trong **phạm vi, bản build và điều kiện đã xét**.

### 2.1. Dịch kiểm chứng về sớm (*shift-left*)

**Shift-left** nghĩa là đưa các hoạt động phân tích chất lượng và phát hiện defect vào thời điểm sớm hơn trong dòng phát triển khi phù hợp. Ví dụ viết acceptance criteria kèm ví dụ biên **trước khi code**, review thiết kế xử lý timeout **trước khi tạo API**, chạy unit test **trong mỗi lần sửa mã**.

Shift-left không có nghĩa mọi kiểm thử đều thực hiện được từ đầu. Trước khi có mã, ta có thể phát hiện yêu cầu mơ hồ nhưng chưa đo được hiệu năng thực tế. Khi hệ thống chưa tích hợp, unit test không thể chứng minh truy cập phân quyền qua API hay dữ liệu cuối cùng nhất quán giữa các dịch vụ. Vì vậy cần **phát hiện sớm và tiếp tục lấy bằng chứng sâu hơn**.

### 2.2. Kiểm chứng trong vận hành (*shift-right*) là phần bổ sung

Sau phát hành, nhóm có thể gặp người dùng, tải, thời gian, thiết bị và dữ liệu không tồn tại ở môi trường thử. Theo dõi lỗi và hành vi thực tế giúp phát hiện các tình huống này. Việc **thử nghiệm trong production** phải phù hợp chính sách, quyền và cơ chế bảo vệ: triển khai từng phần, canary/feature flag, giám sát, rollback và dữ liệu an toàn nếu cần. Không chủ động tạo giao dịch thật, tiết lộ dữ liệu hoặc gây gián đoạn để “thử cho đủ”.

Một tổ chức trưởng thành kết hợp hai chiều: **làm rõ và kiểm chứng từ sớm** để hạn chế defect lan truyền, đồng thời **theo dõi và học sau phát hành** để nhận ra giả định chưa được thử.

## 3. Phản hồi sớm ở bước yêu cầu: làm rõ trước khi lập trình

Yêu cầu mơ hồ là nơi lý tưởng để bắt đầu vì chi phí kiểm chứng có thể chỉ là **một ví dụ cụ thể và một câu hỏi đúng**.

### 3.1. Từ câu chuyện mơ hồ tới tiêu chí kiểm thử được

User story ban đầu:

> “Là học viên, tôi muốn nộp bài trước hạn để giảng viên chấm được.”

Câu này cho biết ý định, nhưng chưa đủ để thiết kế test case:

- “Trước hạn” theo múi giờ khóa học hay của người dùng? Có chấp nhận **đúng thời điểm hạn** không?
- Dấu thời gian nào quyết định: lúc bấm gửi, lúc server nhận hết tệp hay lúc server ghi nhận bản nộp?
- Tệp nộp được phép loại gì, kích thước tối đa bao nhiêu?
- Nếu mạng ngắt hoặc client gửi hai lần thì có tạo hai bản nộp không?
- Học viên có thể nộp thay, sửa hoặc xem bài của tài khoản khác không?
- “Nộp thành công” phải tương ứng với trạng thái lưu nào? Giảng viên có nhìn thấy không?

Người kiểm thử có thể đặt các câu hỏi này cùng product, BA và dev **trong refinement**, không cần đợi UI hoàn thiện.

### 3.2. Ví dụ quy tắc được chốt cho bài học

Giả sử đại diện nghiệp vụ thống nhất **bộ quy tắc minh họa**:

1. Hạn của bài tập là **23:59:59 ngày 15/01/2027 theo UTC+07:00**. Bài chỉ hợp lệ khi **thời điểm máy chủ ghi nhận bản nộp** không muộn hơn mốc này. Đúng mốc hạn vẫn được chấp nhận.
2. Học viên có quyền được nộp **tệp PDF có kích thước không vượt 20 MiB**, tức **20 × 1.024 × 1.024 = 20.971.520 byte**.
3. Server chỉ trả trạng thái **SUBMITTED** và ID bản nộp sau khi dữ liệu đã được lưu thành công.
4. Với **cùng khóa yêu cầu** được hệ thống hỗ trợ, gửi lại sau mất phản hồi không tạo thêm bản nộp trùng. Cách xử lý với tệp khác nhưng cùng khóa phải được mô tả trong hợp đồng riêng.
5. Chỉ người sở hữu bài nộp và người có vai trò được cho phép mới có thể xem nội dung theo chính sách phân quyền.

Các quy tắc là **giả định giảng dạy**, không mặc định cho mọi nền tảng. Việc chốt chúng tạo ra oracle để biết phần mềm đúng hay sai.

### 3.3. Ví dụ phản chứng phát hiện lỗi đặc tả sớm

| Câu hỏi/đầu vào | Kỳ vọng cần xác nhận | Vấn đề có thể phát hiện trước code |
| --- | --- | --- |
| Máy học viên hiển thị 23:58 nhưng server đã qua hạn | Theo quy tắc ví dụ, mốc ghi nhận của server quyết định | Không được dựa vào đồng hồ client để quyết định |
| Server ghi nhận **đúng** 23:59:59 | Được chấp nhận | Phân biệt toán tử nhỏ hơn với nhỏ hơn hoặc bằng |
| Server ghi nhận 00:00:00 ngày 16/01 | Bị từ chối là nộp muộn | Phân biệt ngày/tháng và mốc múi giờ |
| PDF đúng **20.971.520 byte** | Hợp lệ về kích thước | Thiết kế giới hạn dùng bao gồm giá trị biên |
| PDF **20.971.521 byte** | Không hợp lệ về kích thước | Tránh cách hiểu 20 MB thập phân và 20 MiB nhị phân |
| Client nhận timeout sau khi server đã lưu rồi gửi lại | Không tạo bản nộp trùng cùng khóa | Cần định nghĩa idempotency và khả năng truy vấn kết quả |
| Học viên A đoán ID của B | Không được trả nội dung của B trái quyền | Quy tắc phân quyền bắt buộc ở API |

Đây là **kiểm thử ý tưởng và đặc tả bằng ví dụ**. Nó giúp phát hiện những chỗ hiểu khác nhau trước khi nhiều nhóm xây dựng các tầng riêng biệt.

### 3.4. Thảo luận ba bên và ví dụ Given–When–Then

Một cách thực hành là đưa **đại diện nghiệp vụ, người triển khai và người kiểm thử** vào cùng một cuộc trao đổi ngắn, thường gọi là *Three Amigos*. Mỗi bên mang một góc nhìn: giá trị nghiệp vụ, khả năng hiện thực và tình huống gây sai lệch.

Ví dụ tiêu chí chấp nhận:

~~~gherkin
Feature: Nộp bài đúng hạn

Scenario: Chấp nhận bài nộp tại đúng thời điểm hạn
  Given học viên có quyền nộp và bài tập còn được phép nhận bài
  And tệp là PDF hợp lệ với dung lượng không vượt quá 20 MiB
  When máy chủ ghi nhận thành công bản nộp tại 23:59:59 UTC+07:00 ngày 15/01/2027
  Then bản nộp có trạng thái SUBMITTED và ID hợp lệ
  And bản ghi có thể được truy xuất theo chính sách quyền

Scenario: Không xác nhận thành công khi dữ liệu chưa được lưu
  Given học viên đủ điều kiện và tệp hợp lệ
  When thao tác lưu dữ liệu thất bại
  Then hệ thống không báo SUBMITTED cho bản nộp chưa được ghi nhận
  And có phản hồi lỗi hoặc trạng thái tiếp tục phù hợp hợp đồng đã chốt
~~~

Điểm đáng chú ý: ví dụ này đủ cụ thể để người phát triển, người kiểm thử và nghiệp vụ nhận ra khác biệt. Không nên dùng Given–When–Then chỉ như cách viết lại nút bấm; **kết quả và ràng buộc nghiệp vụ** mới là nội dung cần trao đổi.

## 4. Phản hồi ở bước thiết kế: phát hiện rủi ro trước khi ghép hệ thống

Thiết kế tạo ra cách quản lý trạng thái, dữ liệu, đồng thời và ranh giới dịch vụ. Một luồng thành công đơn giản không chứng minh thiết kế đáp ứng các điều kiện lỗi và tương tác thực.

### 4.1. Kiểm tra trạng thái và bất biến

Giả sử quá trình nộp bài có các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> UPLOADING: bắt đầu gửi
    UPLOADING --> SUBMITTED: server lưu thành công
    UPLOADING --> FAILED: lưu thất bại hoặc không thể hoàn tất
    FAILED --> UPLOADING: thử lại hợp lệ
    SUBMITTED --> [*]
~~~

Sơ đồ đơn giản này có thể giúp review:

- **Bất biến 1:** khi chưa có bản ghi đã lưu thành công, giao diện không được khẳng định trạng thái SUBMITTED.
- **Bất biến 2:** gửi lại cùng khóa idempotency hợp lệ không tạo nhiều bản ghi nộp cho một ý định nộp.
- **Bất biến 3:** tài khoản không có quyền không được đọc tệp, dù biết ID.
- **Bất biến 4:** việc đánh giá hạn nộp dựa trên mốc được quy định, không dựa vào đồng hồ thiết bị do người dùng chỉnh.

Nếu thiết kế không có cách truy vấn trạng thái sau timeout, người dùng có thể không biết lần gửi đầu đã lưu hay chưa. Đây là vấn đề có thể nhận diện khi **review sequence diagram**, trước khi code API.

### 4.2. Đặt câu hỏi khi phụ thuộc không hoạt động như mong đợi

| Kịch bản | Câu hỏi dành cho thiết kế | Bằng chứng cần tạo về sau |
| --- | --- | --- |
| Tải lên chậm | Có thời hạn chờ, hủy, tiếp tục và trạng thái giữa chừng thế nào? | Kiểm thử mạng chậm/timeout trong môi trường giả lập |
| Lưu xong nhưng response bị mất | Client có biết cách hỏi lại kết quả theo ID/khóa không? | Test retry không tạo bản ghi trùng |
| Gửi hai yêu cầu đồng thời | Trạng thái và khóa định danh có được xử lý nguyên tử không? | Integration test đồng thời, so bản ghi cuối |
| File không hợp lệ | Kiểm tra loại/kích thước ở đâu, có dựa vào client không? | API negative test, tệp vượt biên |
| User đổi quyền trong khi upload | Kiểm tra quyền ở ranh giới nào và vào thời điểm nào? | Security test theo hợp đồng phân quyền |
| Dịch vụ lưu trữ lỗi | Có thể báo thành công giả, mất bản nộp hoặc để rác không? | Test lỗi phụ thuộc và kiểm tra tính nhất quán |
| Giảng viên tải bài | Dữ liệu và quyền có tương ứng bản nộp đã lưu không? | API/E2E test với hai vai trò |

Sơ đồ trạng thái, sequence diagram, mô hình dữ liệu, hợp đồng API và threat model là **đối tượng kiểm thử tĩnh**. Khi review thấy một lỗ hổng, hãy ghi lại giả thuyết và hành động, không chờ tới lúc có failure.

### 4.3. Sử dụng hợp đồng làm điểm kiểm tra trước tích hợp

Hai nhóm có thể triển khai đồng thời UI và backend từ một **hợp đồng được thống nhất**: trường dữ liệu, định dạng thời gian, mã lỗi, trạng thái, quyền và tính chất gửi lại. Consumer-driven contract test hoặc kiểm tra schema giúp phát hiện thay đổi không tương thích trước khi ghép toàn hệ thống.

Không nên mặc định rằng contract test đủ chứng minh mục đích sử dụng hoặc mọi tác động phụ. Nó xác nhận **giao diện và kỳ vọng hợp đồng trong phạm vi đã mô hình hóa**. Với nghiệp vụ nộp bài, cần bổ sung kiểm tra bản ghi, quyền và khả năng hoàn tất tác vụ.

## 5. Phản hồi trong lập trình: phép thử nhỏ, nhanh và tin cậy

Khi code xuất hiện, có thể phát hiện defect ở phạm vi hẹp trước khi cần hệ thống hoàn chỉnh. Điểm quan trọng là **test phản ánh oracle độc lập và chạy được ngay khi có thay đổi liên quan**.

### 5.1. Test biên từ yêu cầu đã chốt

Với quy tắc kích thước tối đa 20 MiB:

~~~python
# Mã giả Python minh họa logic, không phải mã của dự án hiện có.
MAX_PDF_BYTES = 20 * 1024 * 1024

def size_allowed(size_bytes: int) -> bool:
    return 0 < size_bytes <= MAX_PDF_BYTES

def test_size_boundary():
    assert size_allowed(1) is True
    assert size_allowed(20_971_519) is True
    assert size_allowed(20_971_520) is True
    assert size_allowed(20_971_521) is False
    assert size_allowed(0) is False
~~~

Trong ví dụ, điều kiện **tệp không rỗng** được giả định thêm để minh họa biên dưới; nếu nghiệp vụ cho phép PDF rỗng về dung lượng lý thuyết hoặc yêu cầu kiểm tra cấu trúc nội dung, cần chốt oracle độc lập. Test dung lượng **không thay thế kiểm tra loại tệp, nội dung PDF hay an toàn tải lên**.

Một defect điển hình là dùng toán tử **nhỏ hơn** thay vì **nhỏ hơn hoặc bằng**, khiến tệp đúng 20 MiB bị từ chối. Unit test biên giúp đưa tín hiệu sai lệch ngay gần điểm lập trình, với thời gian chạy ngắn và nguyên nhân dễ khoanh vùng hơn một E2E test dài.

### 5.2. Chuẩn thời gian và đồng hồ kiểm thử

Với hạn nộp, hạn chế dùng đồng hồ hệ điều hành thật hoặc “đợi đến nửa đêm” trong unit test. Hãy **truyền đồng hồ/thời điểm vào** hàm hoặc dùng clock giả phù hợp kiến trúc, so sánh các mốc thời gian có múi giờ rõ ràng.

~~~python
# Ví dụ hàm thuần: nhận thời điểm đã quy đổi về UTC, không tự đọc đồng hồ.
from datetime import datetime, timezone

deadline_utc = datetime(2027, 1, 15, 16, 59, 59, tzinfo=timezone.utc)

def submitted_on_time(recorded_at_utc: datetime) -> bool:
    return recorded_at_utc <= deadline_utc

assert submitted_on_time(datetime(2027, 1, 15, 16, 59, 59, tzinfo=timezone.utc))
assert not submitted_on_time(datetime(2027, 1, 15, 17, 0, 0, tzinfo=timezone.utc))
~~~

Hạn **23:59:59 UTC+07:00 ngày 15/01/2027** tương ứng **16:59:59 UTC cùng ngày**. Trong hệ thống thật, cần quyết định độ chính xác đến giây hay mili/vi giây, quy tắc nhận bản nộp và cách đồng bộ đồng hồ. Mã ví dụ dùng mốc tới giây theo quy tắc minh họa, không tự giả định cách xử lý các phân số giây.

### 5.3. Các kiểm tra sớm hỗ trợ nhau

- **Review code:** phát hiện sai quy tắc, thiếu kiểm tra quyền, cách xử lý exception và giả định vô căn cứ.
- **Kiểm tra tĩnh:** lint, type check, phân tích cấu trúc hoặc một số mẫu lỗi/bảo mật mà chưa cần chạy chương trình.
- **Unit/component test:** đối chiếu logic ở phạm vi hẹp với trường hợp đúng, sai và biên.
- **Test theo tính chất bất biến (property/invariant):** xác nhận các tính chất áp dụng cho nhiều đầu vào, chẳng hạn không bao giờ xác nhận một bản nộp chưa lưu.
- **Kiểm tra mutation có chọn lọc:** đánh giá liệu bộ test có phát hiện được những thay đổi lỗi đơn giản trong logic quan trọng, nếu chi phí phù hợp.
- **Pair review hoặc TDD khi thích hợp:** làm rõ kỳ vọng trước lúc code hoặc trong vòng code–test ngắn.

Không phải dự án nào cũng cần tất cả kỹ thuật. Lựa chọn dựa trên rủi ro, khả năng bảo trì, tính ổn định của yêu cầu và độ đáng tin của phép đo. **Số lượng assertion nhiều không có nghĩa oracle tốt** nếu mọi expected đều sao chép từ cùng một logic sản phẩm có defect.

## 6. Phản hồi tự động qua CI: tín hiệu nhanh đủ để hành động

**Continuous Integration (CI)** thường thực thi tập kiểm tra sau khi code được đẩy lên nhánh/PR. Một pipeline có ích nên sắp xếp sao cho **lỗi rẻ, dễ khoanh vùng được phát hiện sớm**, trong khi phép thử chậm và phụ thuộc môi trường được chạy ở thời điểm hợp lý.

Ví dụ một luồng kiểm chứng:

~~~mermaid
flowchart LR
    A["Thay đổi code / PR"] --> B["Lint, type check, static checks"]
    B --> C["Unit/component tests"]
    C --> D["Build và contract tests"]
    D --> E["Integration/API tests"]
    E --> F["E2E, bảo mật, hiệu năng theo mức rủi ro"]
    F --> G["Đánh giá và quyết định phát hành"]
~~~

Đây là sơ đồ **thứ tự logic minh họa**; trong hệ thống thật các bước độc lập có thể chạy song song, một số bài E2E/performance được đặt theo lịch hoặc chạy trước release, và các bài kiểm tra quan trọng có thể chặn merge ngay tại PR. Mục tiêu là **tín hiệu đủ nhanh, đủ tin cậy và gắn với loại quyết định cần ra**.

### 6.1. Chọn phép thử theo độ nhanh, độ tin cậy và giá trị phát hiện

| Lớp kiểm tra | Tín hiệu chính | Giá trị phản hồi | Giới hạn |
| --- | --- | --- | --- |
| Lint, type check | Mẫu sai, kiểu, cấu trúc | Rất nhanh và dễ chỉ ra vị trí | Không chứng minh hành vi nghiệp vụ đúng |
| Unit/component | Logic, điều kiện, giá trị biên | Nhanh, lỗi dễ cô lập | Không quan sát hệ thống tích hợp |
| Contract/API | Thỏa thuận đầu vào/đầu ra, quyền, trạng thái | Phát hiện lệch giữa nhóm sớm | Hợp đồng sai vẫn có thể cho PASS |
| Integration | Giao tiếp thật hoặc mô phỏng kiểm soát, dữ liệu lưu, timeout | Tìm lỗi ranh giới dịch vụ | Setup phức tạp hơn, có phụ thuộc |
| End-to-end | Luồng người dùng và trạng thái cuối | Bắt lỗi xuyên tầng | Chậm, dễ nhiễu do môi trường, khó khoanh vùng |
| Bảo mật/hiệu năng chuyên biệt | Quyền, tải, độ trễ, phục hồi | Đánh vào rủi ro có tác động cao | Cần công cụ, quy tắc và môi trường đại diện |

Một pipeline “xanh” chỉ có nghĩa **các kiểm tra được chạy theo cấu hình hiện tại đã không báo thất bại**. Không có nghĩa không còn defect, đáp ứng mọi nhu cầu người dùng hoặc đủ điều kiện phát hành bất kể rủi ro.

### 6.2. Tránh tín hiệu giả khiến phản hồi chậm đi

Kiểm thử tự động **flaky** là bài kiểm tra cho kết quả khác nhau dù code và điều kiện có ý nghĩa không đổi; nguyên nhân có thể là thời gian, tranh chấp dữ liệu, đồng bộ bất đồng bộ hoặc phụ thuộc không ổn định.

Nhóm nên:

1. Ghi **seed/dữ liệu, môi trường, build và phiên bản phụ thuộc** để tái hiện.
2. Dùng **điều kiện chờ có ý nghĩa** (ví dụ tới khi lưu hoàn tất), tránh chờ một số giây cố định tùy ý.
3. Cô lập tài khoản, bản ghi và khóa thử để tránh can nhiễu giữa các bài chạy song song.
4. Khảo sát khi có thất bại lặp lại; chỉ đánh dấu bài thử không ổn định sau khi có căn cứ, không gắn nhãn “flaky” để bỏ qua failure nghiêm trọng.
5. Nếu cần cách ly tạm một test, phải có **người phụ trách, hạn xử lý, cách quan sát rủi ro** và không tuyên bố vùng chức năng ấy đã được kiểm chứng.

Một hệ thống báo lỗi liên tục nhưng không đáng tin sẽ khiến đội ngũ mất niềm tin và giảm tốc độ phản hồi. **Tốc độ phản hồi hữu ích = phát hiện đúng + định vị được + hành động được**, chứ không chỉ số phút pipeline chạy.

### 6.3. Phản hồi trước merge và sau merge

Các kiểm tra liên quan trực tiếp thay đổi, ít phụ thuộc, nên chạy **trước merge** để người viết code nhận tín hiệu trong ngữ cảnh còn mới. Kiểm tra nhiều dịch vụ, dữ liệu lớn hoặc tải cao có thể chạy trên môi trường tích hợp hoặc theo lịch, miễn là **kết quả được liên kết lại với bản build/commit** và có quy trình chặn phát hành khi rủi ro quan trọng chưa được đánh giá.

Phản hồi chậm từ một bài kiểm tra sau merge vẫn có giá trị nếu nhóm biết chính xác phiên bản nào bị ảnh hưởng, có chủ sở hữu điều tra và tránh đưa bản chưa được chấp thuận ra diện rộng.

## 7. Chạy thử ở môi trường gần thực tế để kiểm tra những giả định còn thiếu

Các bài kiểm tra sớm thường dùng stub/mock và điều kiện nhân tạo để chạy nhanh. Đến bước tích hợp, staging hoặc thử nghiệm có kiểm soát, cần kiểm chứng **những giả định không thể xác minh chỉ bằng hàm đơn lẻ**.

### 7.1. Kiểm tra cấu hình và đường đi dữ liệu thực

Ví dụ hàm chuyển đổi múi giờ PASS ở unit, nhưng server triển khai sai timezone, database lưu thời gian không có offset hoặc client dùng đồng hồ thiết bị. Muốn phát hiện, cần quan sát:

- Yêu cầu HTTP thực tế, định dạng thời gian và trường dữ liệu.
- Thời điểm **server ghi nhận bản nộp**, không chỉ lúc client hiển thị loading.
- Dữ liệu persist và ID bản nộp được đọc lại từ nơi có thẩm quyền.
- Giá trị cấu hình và feature flag của **bản build đang chạy**.
- Tính nhất quán của phản hồi và dữ liệu sau retry.

Một smoke test sau triển khai có thể phát hiện endpoint sai, thiếu cấu hình hoặc không kết nối được lưu trữ. Tuy nhiên smoke PASS không thay thế kiểm thử biên, phân quyền, đồng thời và khả năng sử dụng.

### 7.2. Validation: phản hồi sớm về việc có giải quyết đúng nhu cầu không

Trước khi code, prototype có thể giúp xác nhận luồng nộp có dễ hiểu; khi tính năng đủ dùng, UAT hoặc usability test có thể xác nhận học viên hoàn thành nhiệm vụ. Nếu nhóm chỉ đo API lưu được PDF nhưng học viên không biết bài có nộp thành công hay chưa, **verification có thể PASS nhưng validation vẫn phát hiện khoảng trống sản phẩm**.

Hãy hỏi:

- Người dùng mục tiêu có nhận ra đúng trạng thái nộp?
- Có thể hoàn tất nhiệm vụ trên thiết bị/kết nối thường dùng?
- Khi lỗi xảy ra, họ có biết cách thử lại mà không tạo nhầm bản nộp?
- Giảng viên có truy xuất được đúng bản theo quyền?
- Nếu yêu cầu kỹ thuật PASS nhưng kết quả công việc của người dùng không đạt, cần sửa yêu cầu hay trải nghiệm gì?

Không nên dùng một nhóm nhân viên đã quen sản phẩm để suy rộng cho mọi học viên. Ghi rõ số người, đặc điểm liên quan, thiết bị, mạng, thời gian và giới hạn của kết luận.

### 7.3. Khi nào phải bổ sung kiểm tra sâu?

Với luồng nộp bài, nếu rủi ro **mất bài/hết hạn** có tác động cao, phải ưu tiên kiểm tra trạng thái, thời gian và phục hồi. Nếu rủi ro **lộ bài của học viên khác** là nghiêm trọng, cần kiểm thử phân quyền ở API và rà soát thiết kế, không chỉ xác nhận giao diện đã ẩn nút. Với tải cao gần hạn, cần phép thử tải trên cấu hình đủ đại diện.

Lựa chọn mức kiểm thử không theo công thức cố định “mọi thay đổi phải có đúng N test E2E”. Phải giải thích **rủi ro nào cần phát hiện, bằng chứng nào đủ và còn khoảng trống gì**.

## 8. Ví dụ thực hành xuyên suốt: phát hiện sớm trong một tính năng nộp bài

Giả sử đội phát triển nhận yêu cầu thêm tính năng nộp PDF ở cuối kỳ. Ban đầu chỉ có câu “Học viên nộp bài trước hạn; hệ thống thông báo thành công”. Nếu đợi tới cuối sprint để kiểm tra UI, có thể phát hiện muộn những bất đồng về thời điểm nhận, kích thước tệp và trạng thái sau timeout.

Ta đi theo chuỗi kiểm chứng tăng dần:

### 8.1. Bước 1 – Review yêu cầu trước khi làm

**Phát hiện:** “trước hạn” mơ hồ; tệp tối đa “20 MB” chưa có đơn vị; “thành công” chưa gắn với trạng thái lưu.

**Phản hồi:** người kiểm thử nêu trường hợp đúng tại hạn, client chậm mạng, server lưu rồi mất phản hồi; product chốt quy tắc ví dụ ở mục 3.2. Kết quả là **tài liệu và acceptance criteria được cập nhật**, chưa cần code.

**Bằng chứng:** phiên bản tiêu chí chấp nhận, các ví dụ biên, người phê duyệt và câu hỏi đã giải quyết. Nếu còn câu hỏi về tệp khác nhưng dùng lại khóa idempotency, giữ nó ở danh sách cần làm rõ thay vì tự đặt quy tắc.

### 8.2. Bước 2 – Review thiết kế trước khi ghép dịch vụ

**Phát hiện:** sequence diagram cho thấy UI chuyển SUBMITTED khi bắt đầu nhận HTTP 200, trong khi API có thể trả trạng thái xử lý bất đồng bộ; chưa có đường truy vấn bản nộp sau timeout.

**Phản hồi:** nhóm thống nhất trạng thái nào chứng minh đã persist, API trả ID nào, cơ chế truy vấn/retry và ranh giới phân quyền. Thiết kế được sửa, tạo danh sách integration test tương ứng.

**Bằng chứng:** sơ đồ trạng thái và hợp đồng API đã review, các bất biến, checklist trường hợp lỗi/đồng thời.

### 8.3. Bước 3 – Kiểm tra code gần thời điểm viết

**Phát hiện:** unit test với tệp đúng 20 MiB FAIL vì điều kiện dùng nhỏ hơn giới hạn. Test thời gian với mốc đúng hạn cũng FAIL vì toán tử so sánh nghiêm ngặt.

**Phản hồi:** người viết code sửa hàm, chạy lại các ca dưới/đúng/vượt biên và giải thích vì sao oracle là “không vượt” và “không muộn hơn”. Reviewer xem xét logic và phương pháp chuyển đổi thời gian.

**Bằng chứng:** commit sửa, test case liên kết yêu cầu, kết quả CI ở đúng build.

### 8.4. Bước 4 – Kiểm tra tương tác và môi trường

**Phát hiện:** trên staging, API trả 200 trước khi thao tác lưu hoàn tất; khi dịch vụ lưu trữ timeout, UI vẫn hiển thị SUBMITTED nhưng không tra được ID. Unit test các hàm riêng lẻ vẫn PASS.

**Phản hồi:** tạo defect có request ID, expected/actual và logs; nhóm sửa hợp đồng/trình tự ghi nhận. Integration test tiêm lỗi lưu trữ và E2E test kiểm tra bản ghi sau xác nhận được bổ sung.

**Bằng chứng:** response, timestamp, trạng thái thực sự trong kho dữ liệu, build, cấu hình, kết quả chạy lại.

### 8.5. Bước 5 – Đánh giá với người dùng và theo dõi khi phát hành

**Phát hiện giả định:** học viên sử dụng điện thoại không nhận ra phải kiểm tra lịch sử nộp sau gián đoạn mạng; một số người gửi lại nhiều lần. Dù API đã xử lý lặp an toàn, luồng sử dụng còn khó hiểu.

**Phản hồi:** nhóm product điều chỉnh thông báo/hướng dẫn và kiểm chứng lại với người dùng đại diện; chuẩn bị giám sát số lần gửi lại, lỗi lưu trữ và tỉ lệ tác vụ hoàn tất trong pilot. Nếu cần, giới hạn rollout và có khả năng quay lại phiên bản trước.

**Bằng chứng:** ghi chép người dùng, kết quả tác vụ, ID bản nộp, chỉ số vận hành đã định nghĩa và giới hạn của mẫu.

### 8.6. Bảng truy vết “phát hiện – phản hồi – kiểm chứng”

| ID | Rủi ro hoặc vấn đề | Phép phát hiện sớm | Ai cần phản hồi? | Phép xác nhận về sau |
| --- | --- | --- | --- | --- |
| **R-01** | Sai hạn do múi giờ, mốc nhận hoặc toán tử biên | Review yêu cầu, bảng ví dụ thời gian | Product/BA, dev, QA | Unit thời gian + API trên môi trường đúng timezone |
| **R-02** | Tệp đúng giới hạn bị từ chối | Phân tích biên trước code, unit test | Dev, reviewer | API test với tệp tại giới hạn 20 MiB |
| **R-03** | Báo nộp thành công nhưng server không lưu | Review trạng thái và bất biến | Dev backend/frontend, kiến trúc | Integration với lỗi lưu, E2E kiểm tra ID |
| **R-04** | Gửi lại tạo bản nộp trùng | Review hợp đồng retry/idempotency | Dev API, QA, product | Integration lặp/đồng thời và kiểm tra dữ liệu |
| **R-05** | Người khác xem được bài nộp | Threat modeling và review quyền | Dev, bảo mật, product | API negative test hai tài khoản |
| **R-06** | Học viên không biết đã nộp hay chưa | Prototype/usability test sớm | Product, UX, QA | Validation trên thiết bị/bối cảnh mục tiêu |

Bảng cho thấy **phản hồi sớm không phải một phép thử duy nhất**: mỗi rủi ro có tín hiệu phát hiện hợp lý ở nhiều điểm, với mục đích tăng độ tin cậy dần theo vòng đời phát triển.

## 9. Thiết kế test case từ sớm và chuẩn bị bằng chứng có thể tái hiện

Ngay khi có yêu cầu kiểm chứng được, người kiểm thử có thể viết **bản thiết kế test case** mà chưa cần script chạy được. Sau đó từng test được hiện thực ở cấp độ phù hợp.

### 9.1. Một test case mẫu

**ID:** TC-SUB-BOUNDARY-01  
**Mục tiêu:** nhận bản nộp có thời điểm server ghi nhận **đúng tại hạn**.  
**Nguồn oracle:** quy tắc được phê duyệt: thời điểm ghi nhận không muộn hơn 23:59:59 ngày 15/01/2027, UTC+07:00.

| Thành phần | Nội dung |
| --- | --- |
| **Đối tượng** | Quy tắc xác định nộp đúng hạn của dịch vụ nộp bài |
| **Tiền điều kiện** | Tài khoản học viên thử có quyền, bài tập còn cho phép nộp, tệp PDF hợp lệ, không có yêu cầu khác làm nhiễu |
| **Dữ liệu** | Mốc server ghi nhận bằng đúng deadline; fixture tệp hợp lệ nằm trong giới hạn |
| **Thao tác** | Thiết lập đồng hồ kiểm thử hoặc truyền mốc thời gian qua cơ chế thử được hỗ trợ; gửi yêu cầu và kiểm tra kết quả |
| **Oracle** | Đúng tại hạn được chấp nhận; ID được tạo chỉ khi bản nộp đã lưu thành công |
| **Quan sát** | Trạng thái, ID, timestamp server và dữ liệu đã lưu |
| **Kết luận** | PASS nếu tất cả tiêu chí phù hợp; FAIL nếu sai lệch xác minh được; BLOCKED nếu không tạo được điều kiện; INCONCLUSIVE nếu oracle/quan sát chưa đủ |

**Quan trọng:** không được sửa đồng hồ production hoặc tạo hành vi gian lận về hạn nộp. Trong unit/integration test nên dùng đồng hồ tiêm phụ thuộc hoặc môi trường thử được phép. Nếu thời điểm ghi nhận gắn với giao dịch lưu bất đồng bộ, phải định nghĩa rõ nguồn timestamp có thẩm quyền.

### 9.2. Xây tập dữ liệu theo rủi ro

| Rủi ro | Điều kiện dữ liệu cần chọn | Lý do |
| --- | --- | --- |
| Sai biên thời gian | Ngay trước hạn, đúng hạn, ngay sau hạn | Tìm sai điều kiện so sánh và quy đổi |
| Sai kích thước | 20 MiB − 1 byte, đúng 20 MiB, 20 MiB + 1 byte | Tìm nhầm đơn vị và off-by-one |
| Sai quyền | Người sở hữu và tài khoản khác không có quyền | Kiểm tra server không lộ dữ liệu |
| Sai xử lý retry | Response thất lạc sau lưu; gửi lại cùng khóa | Tìm tạo bản nộp trùng |
| Sai trạng thái sau lỗi | Lưu thất bại hoặc timeout giả lập | Tìm xác nhận thành công giả |
| Không phù hợp với thiết bị | Smartphone được hỗ trợ, kết nối yếu | Kiểm chứng mục đích sử dụng và khả năng phục hồi |

Việc chọn dữ liệu phải tuân theo **bản yêu cầu hiệu lực**, tránh tự thêm oracle chưa có. Ví dụ nếu chưa có quy định về độ chính xác mili giây, cần chốt trước khi chấm PASS/FAIL cho mốc sát deadline ở cấp mili giây.

### 9.3. Tạo test data và môi trường có thể lặp lại

Phản hồi chỉ nhanh khi phép thử có thể tái hiện:

- Dữ liệu thử có thể tạo lại bằng fixture/seed, không dùng bản ghi thay đổi ngẫu nhiên.
- Người dùng thử và quyền được xác định; không sử dụng tài khoản thật không được phép.
- Mốc thời gian, múi giờ, phiên bản build, API và cấu hình cần thiết được ghi rõ.
- Mock/stub được xác định công khai trong kết quả: PASS trên mock không chứng minh phụ thuộc thật hoạt động.
- Thời điểm quan sát theo **trạng thái nghiệp vụ đã hoàn tất**, tránh sleep tùy ý.
- Tệp/thông tin cá nhân, token hoặc secret không xuất hiện trong log và bug report công khai.

## 10. Một phản hồi tốt phải đúng, nhanh, cụ thể và có người xử lý

Một thông báo “test fail” mà không có tình huống, expected/actual hoặc build sẽ làm cả nhóm tốn thời gian tìm lại vấn đề. Hãy mô tả phát hiện sao cho người nhận hiểu **việc gì cần quyết định**.

### 10.1. Mẫu phản hồi ngắn tại các giai đoạn

| Giai đoạn | Câu phản hồi yếu | Phản hồi có thể hành động |
| --- | --- | --- |
| Yêu cầu | “Yêu cầu chưa rõ” | “Hạn 23:59 có tính mốc 23:59:59 không, và lấy timestamp client hay server? Cần chốt để xây oracle biên.” |
| Thiết kế | “Retry có vấn đề” | “Nếu server đã lưu nhưng response bị mất, client gửi lại cùng khóa: cơ chế nào tránh tạo hai bản nộp và truy vấn kết quả cũ?” |
| Code | “Unit test đỏ” | “TC-SUB-BOUNDARY-01 FAIL ở đúng deadline; hàm đang dùng điều kiện nhỏ hơn; yêu cầu chấp nhận đúng hạn.” |
| Integration | “Upload bị lỗi” | “Staging build B, sau timeout lưu trữ, API trả SUBMITTED nhưng không có bản ghi cho request ID X; vi phạm oracle xác nhận sau lưu.” |
| Validation | “UI khó dùng” | “Trong vòng thử N người với smartphone, M người hiểu nhầm trạng thái sau ngắt mạng; cần đánh giá lại cách báo tiến độ và xác nhận.” |

### 10.2. Bug report từ failure đã xác minh

~~~text
ID: BUG-SUB-022
Tiêu đề: Hiển thị SUBMITTED dù ghi bản nộp không thành công sau timeout lưu trữ
Môi trường: staging, build B, cấu hình dịch vụ lưu trữ sandbox
Điều kiện: học viên thử có quyền; PDF hợp lệ; bài tập còn hạn
Các bước:
  1. Tạo yêu cầu nộp tệp với ID truy vết được ghi nhận.
  2. Dùng cơ chế giả lập khiến dịch vụ lưu trữ trả timeout.
  3. Đọc response và truy vấn bản ghi theo ID.
Expected: Không trả trạng thái SUBMITTED khi chưa persist thành công.
Actual: API/UI báo SUBMITTED nhưng không tìm thấy bản nộp.
Evidence: request ID, response, timestamp, trạng thái lưu và bản build.
Impact: học viên có thể tin đã nộp và bỏ lỡ hạn.
Giả thuyết nguyên nhân: cần xác minh luồng xử lý timeout và trạng thái.
~~~

Đừng tự kết luận “file X bị lỗi” chỉ vì nơi failure xuất hiện. Cần phân tích xem vấn đề bắt nguồn từ yêu cầu, thiết kế, code, cấu hình, dữ liệu hay bản thân phép thử. Phản hồi hiệu quả **tách kết quả quan sát khỏi suy đoán**, dùng cùng nguồn oracle và ghi tình huống có thể tái hiện.

### 10.3. Vòng phản hồi có đóng vòng hay không?

Một vòng có thể được xem là đóng khi:

1. Phát hiện được ghi với bằng chứng và phạm vi.
2. Người phụ trách xác nhận, bác bỏ có lý do hoặc yêu cầu thêm thông tin.
3. Có quyết định: làm rõ yêu cầu, sửa, chấp nhận rủi ro theo thẩm quyền hoặc thay đổi phạm vi.
4. Thay đổi được kiểm chứng bằng phép thử thích hợp; có regression ở những vùng liên quan.
5. Yêu cầu, test case, tài liệu, cấu hình hay biện pháp phòng ngừa được cập nhật để tránh hiểu sai lặp lại.

Một issue được gắn “resolved” nhưng chưa kiểm tra bản sửa trong điều kiện từng gây failure **chưa đủ bằng chứng** rằng hành vi đã đúng. Ngược lại, yêu cầu mơ hồ đã được chốt và truyền tới các nhóm có thể được giải quyết mà không cần tạo bug runtime.

## 11. Đo tốc độ và hiệu quả phản hồi mà không chạy theo chỉ số bề nổi

Các chỉ số chỉ có ích nếu **định nghĩa thống nhất, không khuyến khích che giấu vấn đề và được phân tích trong bối cảnh**.

| Chỉ số / tín hiệu | Định nghĩa thực hành | Cách diễn giải đúng | Ngộ nhận cần tránh |
| --- | --- | --- | --- |
| **Thời gian tới phản hồi hữu ích** | Từ khi thay đổi/yêu cầu sẵn sàng xem xét đến khi có tín hiệu đủ để hành động | Đánh giá tốc độ vòng học hỏi | Không phải pipeline chạy nhanh là mọi tín hiệu đều hữu ích |
| **Thời gian xử lý phát hiện** | Từ ghi nhận đến quyết định/sửa và xác minh theo quy trình | Thấy điểm nghẽn triage, review hoặc môi trường | Không ép đóng bug sớm bằng cách bỏ xác minh |
| **Defect escape/leakage** | Defect chỉ được phát hiện ở giai đoạn muộn hơn mục tiêu đã định; cần thống nhất cách tính | Nhận diện khoảng trống kiểm chứng | Không suy ra chỉ số bằng 0 nghĩa là không có defect |
| **Tỷ lệ test không ổn định** | Số bài có kết quả biến động do điều kiện đo/test | Đo độ tin cậy của tín hiệu | Không tự động xóa những test khó chạy |
| **Tỷ lệ bao phủ yêu cầu/rủi ro** | Những yêu cầu/rủi ro quan trọng có oracle, bài test, bằng chứng ra sao | Tập trung nguồn lực vào hậu quả chính | Không coi 100% liên kết là bảo đảm chất lượng |
| **Kết quả sự cố ngoài vận hành** | Incident, lỗi theo nhóm người dùng, khôi phục, sai lệch bảo mật | Kiểm chứng giả định của quá trình trước phát hành | Không chỉ dùng số lượng incident; cần xét mức tác động và cơ hội phát hiện |

Ví dụ báo cáo một sprint:

> “Các thay đổi về hạn nộp được review bằng ví dụ biên trước khi code. Unit/API test bao phủ mốc đúng hạn và ngay sau hạn. Một trường hợp timeout còn BLOCKED do môi trường chưa mô phỏng được, và đường retry đồng thời chưa được kiểm chứng; hai rủi ro này vẫn mở. CI cho phản hồi đủ để định vị lỗi biên trong cùng lượt thay đổi, nhưng chưa đủ cơ sở kết luận luồng nộp bài hoạt động ổn ở mọi điều kiện mạng.”

Thông tin này giúp ra quyết định hơn câu “đã có 125 test và 98% PASS”.

### 11.1. Tránh tối ưu thời gian bằng cách bỏ chất lượng

Nếu đặt mục tiêu “mọi PR phải xanh trong 3 phút” mà không xét rủi ro, đội có thể tắt các bài kiểm tra chậm nhưng quan trọng. Nếu đặt mục tiêu “càng ít bug càng tốt”, người thực hiện có thể ngại báo defect. Vì vậy, **cân bằng các tín hiệu**: thời gian phản hồi, độ đáng tin, khả năng tái hiện, vùng rủi ro được bảo vệ, chi phí và hậu quả ngoài thực tế.

Một bài kiểm tra tích hợp kéo dài có thể đáng giữ nếu nó phát hiện nguy cơ mất dữ liệu mà unit test không thể quan sát. Có thể tối ưu cách thiết lập môi trường, chạy chọn lọc hoặc theo lịch, nhưng **không ngầm suy ra rằng rủi ro đã được kiểm chứng** khi bài thử bị bỏ.

## 12. Vai trò của các bên trong vòng phản hồi sớm

Phản hồi sớm là trách nhiệm phối hợp, dù một nhóm có thể chịu trách nhiệm chính về điều phối chất lượng.

| Vai trò | Đóng góp sớm | Cần nhận loại phản hồi nào? |
| --- | --- | --- |
| **Product/Business Analyst** | Nêu nhu cầu, quy tắc, tiêu chí và ưu tiên rủi ro | Các chỗ mơ hồ, ví dụ trái mục tiêu, khoảng trống chấp nhận |
| **UX/nghiên cứu người dùng** | Làm rõ hành trình, bối cảnh, khả năng sử dụng | Điểm người dùng khó hiểu, thao tác sai, nhu cầu chưa đáp ứng |
| **Developer** | Review giải pháp, tự kiểm thử logic và tích hợp | Sai lệch có tái hiện được, hợp đồng, điều kiện biên, tín hiệu CI |
| **Tester/QA** | Đặt câu hỏi phản chứng, thiết kế oracle, chọn kiểm thử theo rủi ro | Quyết định yêu cầu, thay đổi thiết kế, build và dữ liệu hợp lệ |
| **Tech lead/kiến trúc** | Xác minh bất biến, ranh giới dịch vụ, khả năng phục hồi | Rủi ro đồng thời, dữ liệu, quyền và hiệu năng |
| **Security/operations** | Đánh giá quyền, cấu hình, tín hiệu vận hành và triển khai | Lỗ hổng, phụ thuộc, sai config, sự cố và phương án kiểm soát |
| **Người chấp nhận/đại diện người dùng** | Xác nhận sản phẩm phù hợp mục đích sử dụng | Bằng chứng thực tế, các giới hạn và rủi ro còn lại |

Ví dụ **Three Amigos** không phải nghi thức bắt buộc hay cuộc họp dài; đó là cách giúp ba góc nhìn nghiệp vụ, triển khai và kiểm thử cùng xử lý bất đồng sớm. Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò nhưng vẫn cần **đúng câu hỏi và đúng thẩm quyền phê duyệt**.

## 13. Ưu tiên phát hiện sớm theo rủi ro

Không phải mọi thiếu sót đều có cùng hậu quả. Nhóm nên kết hợp **khả năng xảy ra và mức độ tác động**, cân nhắc độ không chắc chắn, để chọn việc cần phản hồi sớm nhất.

| Rủi ro | Hậu quả | Phát hiện sớm hữu ích | Kiểm chứng bổ sung cần thiết |
| --- | --- | --- | --- |
| Xác nhận “đã nộp” khi dữ liệu chưa lưu | Học viên có thể mất bài/lỡ hạn | Review bất biến trạng thái và hợp đồng API | Integration timeout + quan sát bản ghi |
| Rò rỉ bài của học viên khác | Lộ thông tin riêng tư | Review phân quyền, threat modeling | API test trái quyền và kiểm thử bảo mật phù hợp |
| Sai mốc giờ nộp | Từ chối sai bài hợp lệ hoặc chấp nhận bài muộn trái quy định | Review múi giờ, mốc server và các ví dụ biên | Unit/API/E2E có thời gian được kiểm soát |
| Tệp vừa đúng giới hạn bị từ chối | Bất tiện, có thể cản trở nộp gần hạn | Bảng giá trị biên trước khi code | Unit/API test với byte chính xác |
| Thông báo trạng thái khó hiểu | Người dùng nộp lại hoặc bỏ cuộc | Prototype/usability test từ sớm | Validation với nhóm/bối cảnh mục tiêu |
| Biểu tượng trang trí lệch nhẹ | Chủ yếu ảnh hưởng trình bày nếu không tác động chức năng | Review UI theo tiêu chí | Kiểm tra trên thiết bị liên quan theo mức ưu tiên |

Với sự cố có **mức tác động tới hạn** (an toàn, quyền riêng tư, dữ liệu không thể khôi phục), không được bỏ qua chỉ vì ước lượng khả năng xảy ra thấp. Nếu thiếu bằng chứng về một rủi ro quan trọng, báo cáo **chưa đủ kiểm chứng** cùng người phụ trách và hành động cần hoàn tất.

### 13.1. Kiểm tra sớm vừa đủ để giảm bất định

Khi một yêu cầu chưa rõ, một ví dụ nghiệp vụ có thể tạo giá trị hơn 100 test tự động. Khi một thuật toán vừa thay đổi, vài unit test ở biên và review có thể tốt hơn một vòng E2E chậm. Khi sự cố chỉ xảy ra dưới tải hoặc trên thiết bị thật, cần chọn phép thử bổ sung đại diện thay vì cố ép mọi bài kiểm chứng về giai đoạn code.

Mục tiêu của từng vòng là **giảm sự không chắc chắn quan trọng nhất tiếp theo**:

1. Ta chưa biết **phải xây điều gì**? → xác nhận nhu cầu và làm rõ yêu cầu.
2. Ta chưa biết **giải pháp có thể giữ các bất biến không**? → review thiết kế.
3. Ta chưa biết **code thực thi đúng quy tắc không**? → unit/component test.
4. Ta chưa biết **các tầng có phối hợp đúng không**? → contract/integration test.
5. Ta chưa biết **người dùng hoàn thành mục tiêu trong môi trường thực không**? → validation và đánh giá hệ thống.
6. Ta chưa biết **vận hành có phát sinh tình huống mới không**? → quan sát, phản hồi sự cố và cải tiến.

## 14. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao không chính xác | Cách hành động đúng |
| --- | --- | --- |
| “Chỉ QA mới chịu trách nhiệm phát hiện lỗi” | Error/defect có thể xuất hiện ngay khi ra quyết định sản phẩm/thiết kế | Mời nhiều góc nhìn kiểm chứng trong từng điểm quyết định |
| “Cứ có thêm nhiều test sớm sẽ tốt” | Test kém oracle hoặc không liên quan rủi ro tạo chi phí và nhiễu | Chọn phép thử đúng hành vi, đúng cấp độ, có thể bảo trì |
| “Phát hiện sớm luôn rẻ hơn đúng một hệ số” | Chi phí phụ thuộc nhiều yếu tố; không có tỷ lệ cố định | Ước lượng theo phạm vi tác động và công việc phải làm lại |
| “Review yêu cầu tốt thì khỏi cần E2E” | Review không đo tương tác thật, dữ liệu và config triển khai | Kết hợp tĩnh và động theo rủi ro |
| “CI xanh chứng minh tính năng an toàn” | CI chỉ đánh giá những điều đã định nghĩa và chạy | Công bố rõ kiểm tra có, thiếu và residual risk |
| “Thấy lỗi trên UI thì chắc lỗi frontend” | Failure có thể bắt nguồn từ API, thiết kế, dữ liệu hoặc config | Điều tra từ expected/actual và bằng chứng xuyên tầng |
| “Flaky test chỉ cần retry đến khi xanh” | Retry có thể che failure và làm giảm độ tin của tín hiệu | Xác định nguyên nhân, cô lập dữ liệu/đồng bộ, ghi vấn đề |
| “Test sớm nghĩa là không cần quan sát sau phát hành” | Môi trường thật và nhu cầu có thể khác giả định | Giám sát an toàn, học từ incident và cải thiện test sớm |
| “Một lần PASS nghĩa là hết rủi ro” | Không thể thử mọi dữ liệu, trạng thái và điều kiện | Nêu phạm vi, mức chắc chắn và rủi ro còn lại |

## 15. Bài tập thực hành: xây vòng phản hồi cho tính năng đăng ký khóa học

Một nền tảng có chức năng đăng ký khóa học với quy tắc nghiệp vụ **giả định đã chốt**:

- Mỗi lớp có giới hạn **30 học viên đang đăng ký hợp lệ**.
- Khi còn chỗ, người đủ quyền được đăng ký; nếu hai người tranh chỗ cuối, **tối đa một người** có thể được xác nhận.
- Khi đăng ký được ghi thành công, hệ thống trả ID đăng ký; cùng một yêu cầu được gửi lại theo khóa hỗ trợ không tạo bản ghi trùng.
- Học viên chỉ được xem thông tin đăng ký của mình trừ khi được cấp vai trò khác.

Nhóm phát triển có các quan sát:

**A.** User story ban đầu chỉ ghi “không được quá số chỗ” và không giải thích có tính đăng ký đang chờ xác nhận hay không.

**B.** Thiết kế cho phép hai yêu cầu đồng thời đọc “còn một chỗ” rồi ghi đăng ký ở hai transaction riêng mà không kiểm soát xung đột.

**C.** Unit test của hàm xác nhận số lượng vẫn PASS vì chỉ đưa các yêu cầu lần lượt.

**D.** Khi tích hợp, server trả thành công ngay trước lúc dữ liệu đăng ký được ghi bền vững; kho lưu trữ có lúc không phản hồi.

**E.** Trong một vòng thử với người dùng mới, nhiều người không phân biệt được trạng thái “đang chờ” và “đã đăng ký”, dù các giá trị trạng thái đúng hợp đồng API.

### Yêu cầu

1. Với A–E, hãy chỉ ra **điểm phát hiện sớm nhất có thể** và **ai cần nhận phản hồi**.
2. Viết **một bất biến** và **một test case đồng thời** để kiểm chứng giới hạn 30.
3. Giải thích tại sao C không chứng minh an toàn trước B.
4. Phân biệt trường hợp D có thể là **failure theo hợp đồng** với E có thể là **khoảng trống validation**, cần căn cứ gì để kết luận.
5. Đề xuất một chuỗi kiểm tra ở PR, integration và trước phát hành; nêu tối thiểu hai giới hạn chưa thể bảo đảm chỉ với chuỗi đó.

### Lời giải định hướng

**1. Điểm phát hiện và người nhận:**

| Mục | Thời điểm phù hợp | Phản hồi chính |
| --- | --- | --- |
| **A** | Refinement/review yêu cầu, trước thiết kế | Product/BA chốt định nghĩa “đã đăng ký”, “đang chờ”, tác động tới sức chứa |
| **B** | Review thiết kế, sơ đồ sequence và bất biến đồng thời | Tech lead/dev đề xuất cơ chế cập nhật nguyên tử/kiểm soát cạnh tranh |
| **C** | Trong thiết kế unit test và code review | QA/dev nhận ra thiếu trường hợp đồng thời, chọn phép thử tích hợp bổ sung |
| **D** | Review hợp đồng trạng thái trước code; integration test với lỗi phụ thuộc | Dev API/storage sửa thời điểm xác nhận và xử lý timeout |
| **E** | Prototype/usability test sớm; tiếp tục validation trước rollout | Product/UX làm rõ cách hiển thị trạng thái, thử lại với người dùng đại diện |

**2. Bất biến** trong ngữ cảnh các đăng ký được tính vào sức chứa:

~~~text
0 <= so_dang_ky_chiem_cho_hop_le <= 30
~~~

Nếu nghiệp vụ tính trạng thái đang chờ vào sức chứa thì phải định nghĩa rõ trạng thái nào là “chiếm chỗ” trước khi dùng bất biến.

**Test case đồng thời:** chuẩn bị lớp có 29 chỗ đã được chiếm hợp lệ, hai tài khoản thử được phép đăng ký, dữ liệu không có bản đăng ký cũ gây nhiễu. Gửi **hai yêu cầu đăng ký một chỗ cuối gần như đồng thời** qua API thật trong môi trường kiểm thử; quan sát response, ID, trạng thái và số bản ghi cuối. Kỳ vọng **tối đa một yêu cầu được xác nhận**, không vượt 30 chỗ; nếu cả hai được xác nhận và tổng thành 31 thì FAIL. Nếu môi trường không thể tạo điều kiện hoặc không quan sát được trạng thái cuối, ghi BLOCKED/INCONCLUSIVE phù hợp.

**3. Về C:** unit test tuần tự chỉ đánh giá logic trong một thứ tự thao tác. Race condition phụ thuộc nhiều thao tác đọc/ghi xen kẽ; cần review bất biến và phép thử thực thi đồng thời với trạng thái dữ liệu dùng chung. Thử đồng thời nhiều lần giúp tăng cơ hội phát hiện nhưng **không chứng minh tuyệt đối** mọi lịch xen kẽ đều an toàn.

**4. D và E:** với D, nếu hợp đồng quy định chỉ báo đăng ký thành công sau khi dữ liệu đã được ghi bền vững, việc trả success khi không có bản ghi là failure có thể xác minh bằng phản hồi và kho dữ liệu. Với E, nếu trạng thái kỹ thuật đúng nhưng người dùng thực không hiểu mình đã có chỗ chưa, có thể cần cải thiện cách truyền đạt và **điều chỉnh yêu cầu trải nghiệm**; cần bằng chứng quan sát, mục đích sử dụng và tiêu chí thành công. Không nên tự gọi đó là defect code nếu chưa có sai lệch theo yêu cầu hiện hành.

**5. Chuỗi gợi ý:** PR chạy lint/type check, unit test giới hạn và review cơ chế đăng ký; integration chạy test đồng thời, retry và lỗi lưu; trước phát hành chạy E2E, kiểm tra phân quyền và usability/UAT với người dùng mục tiêu. Còn giới hạn như **độ đại diện của môi trường tải**, **thiết bị/mạng thật**, **những lịch đồng thời chưa kích hoạt**, **oracle chưa chốt** và **rủi ro cấu hình sau rollout**. Vì vậy cần ghi rủi ro còn lại và theo dõi vận hành.

## 16. Checklist áp dụng nguyên tắc phát hiện và phản hồi sớm

- [ ] **Nhu cầu/giá trị** đã được xem xét với người liên quan trước khi khóa giải pháp?
- [ ] **Yêu cầu** rõ dữ liệu, ranh giới, quyền, thời gian, điều kiện âm và tiêu chí chấp nhận?
- [ ] **Ví dụ phản chứng** và giá trị biên được thảo luận trước khi hiện thực?
- [ ] **Thiết kế** có sơ đồ trạng thái, bất biến, xử lý lỗi, retry, đồng thời và ranh giới phân quyền phù hợp?
- [ ] **Oracle** được chốt từ nguồn đáng tin, không đơn giản sao chép kết quả từ phần mềm cần kiểm tra?
- [ ] **Code** có review, static checks và unit/component tests tập trung rủi ro?
- [ ] **CI** trả phản hồi hữu ích, đáng tin với người phụ trách và liên kết bản build cụ thể?
- [ ] **Integration** kiểm tra hợp đồng thật, trạng thái cuối, quyền và phụ thuộc trong môi trường có ý nghĩa?
- [ ] **E2E/validation** được thực hiện cho nhiệm vụ người dùng và rủi ro không thể chứng minh ở unit?
- [ ] **Dữ liệu/môi trường** có thể tái hiện và không làm lộ thông tin nhạy cảm?
- [ ] **Phát hiện** có expected/actual, tiền điều kiện, bằng chứng, tác động và người nhận rõ ràng?
- [ ] **Phản hồi** đã dẫn tới quyết định, sửa/làm rõ và kiểm chứng lại bằng regression thích hợp?
- [ ] **Rủi ro chưa kiểm chứng** được công bố trước quyết định phát hành?
- [ ] **Vận hành** có tín hiệu giám sát và vòng học hỏi để cải tiến những phép kiểm tra sớm của lần phát triển tiếp theo?

**Ghi nhớ:** phát hiện và phản hồi sớm là nguyên tắc xây dựng **vòng học hỏi ngắn, đáng tin và hướng vào rủi ro**. Hãy kiểm chứng nhu cầu khi còn là giả thuyết, kiểm chứng quy tắc khi còn là yêu cầu, kiểm chứng bất biến khi còn là thiết kế, kiểm chứng logic khi còn là code, kiểm chứng tương tác khi tích hợp và kiểm chứng mục đích sử dụng khi sản phẩm tới tay người dùng. Mỗi phát hiện chỉ tạo giá trị khi **được chuyển thành hành động và kiểm chứng lại**; mỗi lần PASS chỉ có ý nghĩa trong **phạm vi bằng chứng đã thu được**.
