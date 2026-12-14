# Xác định bằng chứng còn thiếu khi phép kiểm thử dùng thành phần thay thế

Test double giúp kiểm thử một thành phần mà không cần gọi mọi hệ thống phụ thuộc thật. Một mock có thể xác nhận dịch vụ đã gửi đúng lệnh; một stub có thể trả về lỗi thanh toán đã định trước; một fake repository có thể lưu dữ liệu trong bộ nhớ để test chạy nhanh và ổn định. Những cách này rất hữu ích, nhưng chúng chỉ cung cấp bằng chứng về phần hành vi mà test double mô phỏng hoặc quan sát được.

Nếu một test gọi mock payment gateway và nhận kết quả thành công, điều đó không chứng minh cổng thanh toán thật đã thu tiền. Nếu một fake repository chấp nhận bản ghi, điều đó không chứng minh database thật có constraint, transaction hay kiểu dữ liệu tương đương. Nếu stub của dịch vụ đối tác trả đúng JSON mong đợi, điều đó không chứng minh hai hệ thống thực sự tương thích khi tích hợp.

Vì vậy, khi đọc kết quả kiểm thử có dùng thành phần thay thế, người kiểm thử cần hỏi: **test đã tạo ra bằng chứng gì, bằng chứng đó áp dụng cho phạm vi nào, và còn thiếu bằng chứng nào trước khi có thể tin vào hành vi của hệ thống thật?**

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách đánh giá giới hạn bằng chứng khi dùng mock, stub, fake hoặc các test double khác, rồi xác định lớp kiểm thử bổ sung cần thiết.

Sau bài học, người học có thể:

- Giải thích test double và phân biệt dummy, stub, fake, spy, mock.
- Xác định chính xác hành vi nào đang được kiểm tra thật và hành vi nào được mô phỏng.
- Phân biệt bằng chứng về logic của thành phần đang kiểm thử với bằng chứng về tích hợp, hạ tầng và hệ thống bên ngoài.
- Nhận diện rủi ro false confidence khi test double quá đơn giản hoặc không còn giống hợp đồng thật.
- Lập ma trận claim–evidence để chỉ ra khoảng trống bằng chứng.
- Chọn contract test, integration test, component test hoặc end-to-end test để bổ sung bằng chứng.
- Thiết kế test double có phạm vi rõ, tránh mock quá mức và tránh kiểm tra implementation detail không ổn định.
- Ghi nhận giới hạn của test run trong báo cáo chất lượng và đánh giá rủi ro phát hành.

## 1. Test double là gì?

**Test double** là một đối tượng hoặc thành phần thay thế được dùng trong kiểm thử để đóng vai trò của một dependency. Dependency có thể là database, API bên ngoài, message broker, hệ thống email, đồng hồ, file system, dịch vụ thanh toán hoặc một module khác.

Test double giúp kiểm soát điều kiện kiểm thử. Người kiểm thử có thể yêu cầu dependency trả về một kết quả xác định, tạo lỗi có thể lặp lại, ghi nhận lời gọi hoặc thay thế một dịch vụ tốn kém. Nhờ đó, test tập trung vào logic của thành phần đang được kiểm tra.

Ví dụ, một dịch vụ đặt hàng cần gọi payment gateway. Trong unit test, nhóm có thể thay gateway bằng một test double để mô phỏng:

- Thanh toán thành công.
- Thẻ bị từ chối.
- Request timeout.
- Gateway trả response không hợp lệ.
- Người dùng gửi lại cùng yêu cầu.

Những tình huống này có thể được kiểm tra nhanh mà không tạo giao dịch thật. Tuy nhiên, test double không chứng minh gateway thật sẽ phản hồi đúng như mô phỏng hoặc hệ thống có thể kết nối gateway trong môi trường triển khai.

### 1.1. Vì sao dùng test double?

Các lý do thường gặp:

- **Tốc độ:** tránh gọi dịch vụ mạng hoặc database chậm trong từng unit test.
- **Tính ổn định:** không phụ thuộc mạng, dữ liệu dùng chung hoặc hệ thống bên ngoài.
- **Khả năng điều khiển:** tạo lỗi hiếm, timeout hoặc trạng thái khó tái hiện.
- **Cô lập:** xác định lỗi thuộc logic của thành phần đang kiểm thử hay dependency.
- **Chi phí:** tránh tạo giao dịch, gửi thông báo hoặc sử dụng tài nguyên thật.
- **Bảo mật và an toàn dữ liệu:** không gửi dữ liệu kiểm thử tới hệ thống thật khi không cần.

Đây là các lợi ích về cách tổ chức kiểm thử. Chúng không tự động làm tăng bằng chứng về tính đúng của dependency đã bị thay thế.

### 1.2. Thành phần đang kiểm thử và dependency

Giả sử dịch vụ Order Service gọi Payment Gateway và Order Repository:

~~~text
Client
  |
  v
Order Service  <--- thành phần đang kiểm thử
  |       |
  v       v
Payment   Order Repository
Gateway   / Database
~~~

Trong unit test, Payment Gateway và Order Repository có thể được thay bằng test double. Test tập trung xác minh Order Service quyết định đúng khi nhận các kết quả đã định trước.

Khi đó, bằng chứng chủ yếu áp dụng cho:

- Quy tắc của Order Service.
- Cách Order Service phản ứng với kết quả dependency đã mô phỏng.
- Các lời gọi mà test quan sát được.

Bằng chứng chưa tự động áp dụng cho:

- Khả năng kết nối Payment Gateway thật.
- Cấu trúc request/response thực tế của gateway.
- Transaction và constraint của database thật.
- Mạng, xác thực, timeout và retry giữa các hệ thống.
- Hành vi đầu cuối của toàn bộ luồng đặt hàng.

## 2. Các loại test double và loại bằng chứng chúng cung cấp

Các thuật ngữ có thể được dùng hơi khác giữa sách, framework và nhóm phát triển. Điều quan trọng là hiểu vai trò của từng loại trong test cụ thể.

| Loại | Vai trò chính | Bằng chứng thường thu được |
| --- | --- | --- |
| **Dummy** | Được truyền vào để thỏa giao diện nhưng không được dùng trong test. | Thành phần có thể được khởi tạo hoặc gọi trong cấu hình test; dummy thường không cung cấp bằng chứng hành vi đáng kể. |
| **Stub** | Trả về dữ liệu hoặc lỗi đã định trước. | Thành phần đang kiểm thử phản ứng đúng với các kết quả dependency được mô phỏng. |
| **Fake** | Có triển khai đơn giản nhưng hoạt động được trong phạm vi nhất định. | Logic có thể tương tác với một mô hình thay thế, ví dụ repository trong bộ nhớ. |
| **Spy** | Ghi lại lời gọi, đối số hoặc số lần tương tác. | Thành phần đã thực hiện tương tác được quan sát theo điều kiện test. |
| **Mock** | Định nghĩa kỳ vọng tương tác và làm test thất bại nếu kỳ vọng không đạt. | Thành phần đã gọi dependency theo hợp đồng tương tác mà test thiết lập. |

### 2.1. Dummy

Dummy là giá trị thay thế được truyền vào nhưng không tham gia hành vi mà test đang xác minh. Ví dụ, một constructor cần đối tượng Logger nhưng test không kiểm tra log, có thể truyền một dummy logger.

Dummy không chứng minh logging hoạt động. Nếu logging là yêu cầu quan trọng, cần một test khác kiểm tra cấu hình và đầu ra log.

### 2.2. Stub

Stub trả kết quả được định trước khi được gọi. Ví dụ, stub của Payment Gateway luôn trả về trạng thái **APPROVED**.

Test có thể chứng minh Order Service xử lý đúng kết quả **APPROVED** theo quy tắc đã viết. Nó không chứng minh gateway thật sẽ phê duyệt giao dịch, response có đúng schema hay request được gửi qua mạng thành công.

### 2.3. Fake

Fake là một triển khai đơn giản có thể thực hiện một phần hành vi của dependency thật. Ví dụ, in-memory repository lưu object trong map thay vì database quan hệ.

Fake có thể hữu ích để kiểm tra logic truy xuất hoặc quy trình của ứng dụng. Tuy nhiên, nó có thể không mô phỏng đầy đủ:

- Transaction và isolation level.
- Constraint, index và collation.
- SQL query và cách ORM dịch biểu thức.
- Khóa, deadlock và cạnh tranh cập nhật.
- Kiểu dữ liệu, null semantics và migration.
- Hiệu năng khi dữ liệu lớn.

### 2.4. Spy

Spy ghi lại những gì đã xảy ra, chẳng hạn số lần gọi, đối số, thứ tự hoặc dữ liệu được gửi. Spy hữu ích khi cần xác minh một tương tác mà không áp đặt quá nhiều kỳ vọng.

Ví dụ, spy có thể ghi nhận dịch vụ gửi một sự kiện **OrderConfirmed** với đúng mã đơn hàng. Điều đó chứng minh sự kiện đã được gửi tới spy trong test. Nó chưa chứng minh broker thật đã nhận, lưu bền vững hoặc chuyển sự kiện tới consumer.

### 2.5. Mock

Mock thường định nghĩa kỳ vọng cụ thể: phương thức nào phải được gọi, với đối số nào, bao nhiêu lần và có được gọi theo thứ tự nào không.

Mock có thể chứng minh thành phần đang kiểm thử tuân theo hợp đồng tương tác mà test đã cấu hình. Nếu kỳ vọng được viết sai hoặc chỉ phản ánh implementation hiện tại, test vẫn có thể Pass trong khi hành vi nghiệp vụ sai.

Ví dụ, test yêu cầu mock gửi email được gọi đúng một lần sau khi đơn xác nhận. Điều đó không chứng minh email đã tới hộp thư người nhận, nội dung hiển thị đúng trong mọi client hoặc dịch vụ email không đưa thư vào spam.

## 3. Bằng chứng kiểm thử và phạm vi của một kết luận

Một kết luận kiểm thử cần gắn với bằng chứng cụ thể. Không nên suy rộng từ “test Pass” thành “toàn bộ hệ thống đã hoạt động đúng”.

### 3.1. Claim – điều muốn khẳng định

Claim là một phát biểu về hành vi mà nhóm muốn có bằng chứng. Ví dụ:

- Order Service không xác nhận đơn nếu thanh toán bị từ chối.
- Request gửi tới Payment Gateway có đúng amount và currency.
- Database không cho phép hai đăng ký trùng cho cùng học viên và khóa học.
- Event được lưu bền vững trước khi worker xử lý.
- Người dùng không thể đọc đơn hàng của người khác.

Một claim tốt có phạm vi cụ thể: thành phần nào, điều kiện nào, môi trường nào và hành vi nào.

### 3.2. Evidence – bằng chứng quan sát được

Evidence có thể là:

- Kết quả assertion của unit test.
- Request và response đã ghi lại.
- Trạng thái database sau thao tác.
- Event được đọc từ broker hoặc outbox.
- Log, trace và correlation ID.
- Kết quả contract test.
- Kết quả integration test với dependency thật hoặc môi trường tương thích.
- Bằng chứng thao tác đầu cuối trên hệ thống đã triển khai.

Bằng chứng phải đủ để liên kết với claim. Một ảnh chụp giao diện có thể chứng minh thông báo xuất hiện, nhưng không chứng minh dữ liệu đã được commit đúng trong database.

### 3.3. Scope – phạm vi bằng chứng

Phạm vi cho biết test đã thực sự bao phủ phần nào. Ví dụ:

> Unit test Order Service với stub Payment Gateway xác nhận rằng khi stub trả trạng thái DECLINED, service giữ đơn ở trạng thái PAYMENT_FAILED và không phát OrderConfirmed.

Đây là kết luận hợp lý trong phạm vi unit test. Không thể đổi thành:

> Thanh toán thật luôn bị từ chối đúng và không có giao dịch nào được thu tiền.

Kết luận thứ hai đòi hỏi bằng chứng về gateway thật, tích hợp, trạng thái giao dịch và các đường xử lý bất đồng bộ.

### 3.4. Tách các lớp bằng chứng

Một luồng nghiệp vụ thường cần nhiều lớp bằng chứng:

| Lớp | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Unit | Logic của một thành phần có đúng với dependency được kiểm soát không? | Order Service xử lý response DECLINED. |
| Component | Thành phần có hoạt động đúng với các adapter và cấu hình thuộc phạm vi không? | Order API dùng serializer, validation và adapter thật trong component boundary. |
| Contract | Hai bên có thống nhất về cấu trúc và ngữ nghĩa giao tiếp không? | Request/response Payment Gateway tuân theo schema và quy tắc đã thỏa thuận. |
| Integration | Các thành phần thật có phối hợp đúng không? | Order Service ghi đơn vào database và gửi event qua broker thử nghiệm. |
| System / End-to-end | Luồng nghiệp vụ qua các thành phần có tạo kết quả mong đợi không? | Khách đặt đơn, thanh toán sandbox, nhận xác nhận và xem lịch sử. |

Không phải mọi claim đều cần tất cả các lớp. Hãy chọn lớp phù hợp với rủi ro và mức độ tin cậy cần có.

## 4. Khoảng trống bằng chứng là gì?

**Khoảng trống bằng chứng (evidence gap)** là phần claim chưa được xác minh bởi test hiện có. Khoảng trống xuất hiện khi test thay thế một dependency nhưng kết luận lại phụ thuộc vào hành vi của dependency đó hoặc của đường tích hợp.

Ví dụ, unit test có mock repository và xác nhận phương thức **save** được gọi. Khoảng trống có thể gồm:

- Dữ liệu có thực sự được lưu bền vững không?
- Constraint duy nhất có được thực thi không?
- Transaction rollback khi một bước sau thất bại không?
- Truy vấn thực tế có trả dữ liệu đúng không?
- Migration trên database triển khai có tương thích không?

### 4.1. Dấu hiệu có khoảng trống

- Test chỉ kiểm tra một mock được gọi mà không có test cho adapter thật.
- Fake có hành vi đơn giản hơn đáng kể so với dependency thật.
- Stub response được viết thủ công nhưng không dựa trên schema hoặc ví dụ thật.
- Không có contract test giữa consumer và provider.
- Không có integration test cho transaction, serialization hoặc message delivery.
- Test không bao gồm xác thực, phân quyền, timeout, retry hoặc lỗi mạng dù đây là rủi ro của dependency.
- Báo cáo dùng từ “đã xác minh tích hợp” trong khi toàn bộ dependency đã bị thay thế.

### 4.2. Không phải mọi test double đều tạo khoảng trống cần lấp ngay

Một unit test có mục tiêu kiểm tra logic nội bộ không cần chứng minh lại database hoặc dịch vụ bên ngoài trong cùng test. Khoảng trống chỉ trở thành vấn đề khi claim, rủi ro hoặc tiêu chí phát hành yêu cầu bằng chứng ở phạm vi rộng hơn.

Ví dụ, test một hàm tính phí với đầu vào cố định có thể dùng dummy logger mà không cần test logging. Nhưng nếu claim là “mọi giao dịch đã thu tiền đều có audit log”, dummy logger không cung cấp bằng chứng cho claim đó.

Điều cần làm là phân biệt **giới hạn có chủ đích** với **bằng chứng còn thiếu so với yêu cầu**.

## 5. Rủi ro false confidence

**False confidence** xảy ra khi kết quả test tạo cảm giác tin cậy lớn hơn mức bằng chứng thực sự hỗ trợ.

Test double làm tăng nguy cơ này nếu nhóm:

- Dùng mock cho hầu hết dependency nhưng không có test tích hợp tương ứng.
- Viết stub theo đúng response mà code hiện tại mong đợi.
- Fake bỏ qua các quy tắc quan trọng của dependency thật.
- Chỉ kiểm tra lời gọi hàm thay vì kết quả nghiệp vụ.
- Dùng mock quá chi tiết khiến test kiểm tra cách code được viết, không phải hành vi cần có.
- Báo cáo số lượng unit test lớn như bằng chứng đầy đủ cho khả năng hoạt động đầu cuối.

### 5.1. Ví dụ: mock thanh toán

Test thiết lập mock Payment Gateway:

~~~text
given: mock gateway trả APPROVED
when: Order Service xử lý yêu cầu thanh toán
then: Order Service gọi gateway với amount = 500000
      và cập nhật đơn thành PAID
~~~

Test này có thể chứng minh:

- Service tạo request với số tiền mà assertion kiểm tra.
- Service xử lý response APPROVED.
- Logic cập nhật trạng thái được thực hiện trong phạm vi test.

Test này chưa chứng minh:

- Gateway thật chấp nhận request schema đó.
- Chữ ký hoặc token xác thực được tạo đúng.
- Currency và đơn vị tiền tệ được hiểu giống nhau ở hai bên.
- Gateway thật trả response đúng như stub.
- Callback hoặc webhook được xác thực và xử lý đúng.
- Giao dịch được đối soát hoặc hoàn tiền đúng.

Nếu sản phẩm phụ thuộc các hành vi này, cần bổ sung contract và integration test phù hợp.

### 5.2. Ví dụ: fake repository

Một fake repository lưu dữ liệu trong bộ nhớ có thể trả về object vừa lưu. Unit test Pass khi gọi **save** rồi **findById**.

Điều đó chưa chứng minh:

- ORM ánh xạ đúng trường và kiểu dữ liệu.
- Database constraint được áp dụng.
- Transaction bảo vệ nhiều thao tác.
- Truy vấn phân trang hoặc lọc hoạt động đúng.
- Dữ liệu vẫn tồn tại sau khi tiến trình khởi động lại.

Một repository integration test với database cùng loại hoặc môi trường tương thích sẽ cung cấp bằng chứng mạnh hơn cho các claim này.

## 6. Đánh giá độ trung thực của test double

Test double không cần mô phỏng mọi chi tiết của dependency thật. Nó cần mô phỏng đúng những khía cạnh liên quan đến claim của test. Độ trung thực (fidelity) phải được đánh giá theo phạm vi.

### 6.1. Những khía cạnh cần so sánh

- **Interface:** tên, kiểu, tham số, giá trị trả về và lỗi.
- **Schema:** trường bắt buộc, kiểu, enum, nullability và cấu trúc lồng nhau.
- **Semantics:** ý nghĩa nghiệp vụ của trạng thái và mã kết quả.
- **Timing:** độ trễ, timeout, thứ tự và thời điểm callback.
- **Failure modes:** lỗi mạng, lỗi xác thực, giới hạn tốc độ, retry và lỗi từng phần.
- **State:** dữ liệu có tồn tại qua nhiều lần gọi hay không.
- **Concurrency:** khóa, tranh chấp, tính duy nhất và thứ tự xử lý.
- **Security:** xác thực, phân quyền, che dữ liệu và quản lý bí mật.
- **Operational behavior:** giới hạn dung lượng, kết nối, retry và khả năng phục hồi.

Một fake có thể đủ trung thực cho kiểm thử logic tìm kiếm nhưng không đủ cho kiểm thử concurrency. Một stub có thể đủ để thử nhánh xử lý lỗi nhưng không đủ để chứng minh hợp đồng giao tiếp.

### 6.2. Câu hỏi đánh giá fake hoặc stub

- Hành vi nào được mô phỏng và hành vi nào bị bỏ qua?
- Có quy tắc nào của dependency thật mà double không thực hiện?
- Dữ liệu và response mẫu được lấy từ đâu?
- Khi hợp đồng thay đổi, ai cập nhật double?
- Có test nào xác minh double vẫn phù hợp với hợp đồng hiện tại?
- Double có thể vô tình chấp nhận dữ liệu mà dependency thật sẽ từ chối không?
- Double có thể tạo kết quả không thể xảy ra trong hệ thống thật không?

### 6.3. Fake không phải bản sao hoàn chỉnh

Một fake database trong bộ nhớ thường tối giản hơn database thật. Không nên cố biến fake thành một bản sao toàn diện của hệ thống thật nếu chi phí cao và dễ sai. Thay vào đó:

1. Dùng fake cho logic cần tốc độ và cô lập.
2. Dùng integration test để kiểm tra hành vi phụ thuộc database thật.
3. Ghi rõ phần không được fake mô phỏng.
4. Bổ sung bằng chứng theo rủi ro.

## 7. Ma trận claim–evidence–gap

Ma trận giúp biến câu hỏi “còn thiếu bằng chứng gì?” thành công việc cụ thể. Với mỗi claim, ghi test hiện có, phần được chứng minh, phần chưa được chứng minh và cách bổ sung.

### 7.1. Cấu trúc ma trận

| Claim | Test hiện có | Bằng chứng đã có | Khoảng trống | Bằng chứng bổ sung |
| --- | --- | --- | --- | --- |
| Service không xác nhận đơn khi thanh toán bị từ chối | Unit test với stub | Logic xử lý DECLINED | Gateway thật và callback | Contract test, integration test sandbox |
| Đơn được lưu đúng | Unit test với fake repository | Logic gọi save và xử lý object | Mapping, constraint, transaction | Repository integration test |
| Event được gửi sau commit | Unit test với mock publisher | Thứ tự gọi theo mock | Broker, outbox, delivery | Integration test với broker |
| Email xác nhận có nội dung đúng | Unit test với spy mailer | Template data được chuyển tới mailer | Render thực tế và delivery | Template test, provider sandbox test |
| Người dùng chỉ xem đơn của mình | Unit test với fake authorization | Nhánh logic phân quyền | Token, policy, query filter thực | API security integration test |

### 7.2. Cách điền ma trận

1. Viết claim bằng câu có thể kiểm chứng.
2. Xác định thành phần và dependency liên quan.
3. Ghi test hiện có và loại test double được dùng.
4. Ghi chính xác assertion hoặc bằng chứng quan sát.
5. Liệt kê các hành vi bị thay thế hoặc chưa được kiểm tra.
6. Đánh giá hậu quả nếu phần đó sai.
7. Chọn loại test bổ sung và tiêu chí Pass.
8. Ghi môi trường, dữ liệu và giới hạn của bằng chứng mới.

### 7.3. Không dùng số lượng test làm đại diện cho bằng chứng

Một trăm unit test dùng cùng fake repository có thể vẫn không chứng minh database thật hoạt động đúng. Ngược lại, một integration test được thiết kế tốt có thể cung cấp bằng chứng quan trọng về transaction hoặc constraint.

Đánh giá nên dựa trên claim và rủi ro, không chỉ số lượng test hoặc tỷ lệ code coverage.

## 8. Chọn test bổ sung để lấp khoảng trống

Không phải khoảng trống nào cũng cần một end-to-end test. Chọn loại test nhỏ nhất có thể tạo bằng chứng đáng tin cậy cho claim.

### 8.1. Contract test

Contract test kiểm tra các bên giao tiếp có tuân theo hợp đồng đã thống nhất hay không. Hợp đồng có thể mô tả:

- Endpoint, method và headers.
- Schema request/response.
- Trường bắt buộc, kiểu và enum.
- Mã lỗi và ý nghĩa trạng thái.
- Quy tắc idempotency.
- Cấu trúc event và version.
- Các điều kiện ngữ nghĩa mà hai bên dựa vào.

Contract test hữu ích khi unit test dùng stub nhưng nhóm cần bằng chứng consumer và provider hiểu cùng một giao diện. Tuy nhiên, contract test không tự chứng minh toàn bộ hạ tầng hoặc luồng đầu cuối hoạt động trong production.

### 8.2. Integration test

Integration test kiểm tra các thành phần thực phối hợp qua ranh giới của chúng. Ví dụ:

- Repository thật kết nối database thử nghiệm.
- Service gửi message tới broker thử nghiệm.
- Adapter gọi dịch vụ sandbox.
- Serializer tạo và đọc payload theo cấu hình thật.

Integration test giúp phát hiện lỗi mapping, cấu hình, transaction, serialization, authentication và giao tiếp mà unit test với mock có thể bỏ sót.

### 8.3. Component test

Component test kiểm tra một thành phần qua giao diện công khai của nó, có thể dùng các dependency thật trong một boundary hoặc các dependency thay thế được kiểm soát. Cần ghi rõ boundary để người đọc hiểu phần nào được bao gồm.

Ví dụ, kiểm thử Order API cùng database test và broker giả lập có thể xác minh nhiều hành vi bên trong component, nhưng chưa chứng minh Payment Provider thật.

### 8.4. End-to-end test

End-to-end test đi qua một luồng nghiệp vụ lớn hơn, thường bao gồm nhiều thành phần và giao diện. Nó có thể chứng minh một kịch bản cụ thể hoạt động trong môi trường được chọn.

E2E thường chậm, tốn chi phí và dễ chịu ảnh hưởng môi trường. Không nên dùng E2E cho mọi tổ hợp. Hãy giữ các kịch bản đại diện có rủi ro cao, còn phần lớn nhánh logic nên được kiểm tra ở unit, component, contract hoặc integration test.

### 8.5. Chọn theo câu hỏi cần trả lời

| Câu hỏi còn thiếu | Loại bằng chứng thường phù hợp |
| --- | --- |
| Service phản ứng đúng với response đã biết chưa? | Unit test với stub |
| Consumer gửi đúng request theo hợp đồng chưa? | Unit test kiểm tra request và contract test |
| Provider có chấp nhận schema và semantics không? | Provider contract test hoặc sandbox integration |
| Database thực thi constraint và transaction không? | Repository/database integration test |
| Broker nhận và chuyển event đúng không? | Messaging integration test |
| Các bước nghiệp vụ phối hợp đúng trong môi trường gần thật không? | Component hoặc end-to-end test |
| Hệ thống xử lý timeout, retry và lỗi từng phần không? | Integration/resilience test với fault injection có kiểm soát |

## 9. Ví dụ: từ unit test thanh toán đến bằng chứng tích hợp

Giả sử Checkout Service thực hiện quy trình:

1. Nhận yêu cầu thanh toán.
2. Gọi Payment Gateway.
3. Cập nhật trạng thái đơn.
4. Ghi giao dịch.
5. Phát event để hệ thống giao hàng xử lý.

### 9.1. Bằng chứng từ unit test

Unit test có thể dùng stub gateway và mock event publisher để kiểm tra:

- Khi gateway trả **APPROVED**, service chuyển đơn sang trạng thái đã thanh toán.
- Khi gateway trả **DECLINED**, service không phát event giao hàng.
- Khi gateway timeout, service giữ trạng thái chờ hoặc đánh dấu kết quả chưa xác định theo chính sách.
- Request có amount, currency và order ID đúng theo logic.

Đây là bằng chứng có giá trị về logic của Checkout Service.

### 9.2. Khoảng trống cần xem xét

| Khu vực | Câu hỏi |
| --- | --- |
| Request | Adapter có serialize amount và currency đúng định dạng provider yêu cầu không? |
| Authentication | Token, chữ ký hoặc credential có được gửi đúng không? |
| Response | Provider thật trả schema và mã trạng thái nào? |
| Timeout | Client timeout có thể xảy ra sau khi provider đã thu tiền không? |
| Idempotency | Retry có tạo giao dịch trùng không? |
| Persistence | Trạng thái và giao dịch có được commit nhất quán không? |
| Event | Event chỉ được phát sau khi transaction cần thiết đã commit chưa? |
| Webhook | Callback có xác minh chữ ký và chống xử lý trùng không? |

### 9.3. Bộ test bổ sung

- Contract test xác minh request/response theo hợp đồng provider.
- Adapter integration test với sandbox xác minh cấu hình, authentication và serialization.
- Database integration test xác minh transaction, constraint và truy vấn giao dịch.
- Messaging integration test xác minh event được ghi hoặc chuyển theo thiết kế.
- Webhook integration test xác minh chữ ký, retry và event trùng.
- Một E2E test đại diện xác minh luồng checkout trong môi trường tích hợp.

Không cần một E2E test cho mọi mã lỗi của provider. Các nhánh logic có thể tiếp tục được kiểm tra nhanh bằng unit test; lớp tích hợp tập trung vào ranh giới có rủi ro.

## 10. Ví dụ: fake repository và bằng chứng database

Một service đăng ký khóa học dùng repository để lưu đăng ký. Unit test với fake repository có thể xác minh:

- Service kiểm tra điều kiện tiên quyết.
- Service không tạo đăng ký nếu học viên không đủ điều kiện.
- Service yêu cầu lưu đúng student ID và course ID.
- Service phản ứng khi fake báo đã có đăng ký.

Nhưng nếu yêu cầu là “mỗi học viên chỉ có tối đa một đăng ký hiệu lực cho một khóa học”, cần thêm bằng chứng về tính duy nhất khi có nhiều request.

### 10.1. Những gì fake có thể bỏ sót

- Unique constraint trong database.
- Hai transaction đồng thời cùng đọc thấy chưa có bản ghi.
- Isolation level và locking.
- Race giữa thao tác kiểm tra và thao tác insert.
- Rollback khi một bước sau insert thất bại.
- Cách database xử lý null trong khóa kết hợp.

### 10.2. Integration test phù hợp

1. Chuẩn bị database thử nghiệm cùng loại hoặc tương thích với database triển khai.
2. Tạo học viên và khóa học hợp lệ.
3. Gửi hai request đăng ký cùng tổ hợp gần như đồng thời.
4. Chờ transaction hoàn tất.
5. Truy vấn database và xác minh chỉ có một đăng ký hiệu lực.
6. Xác minh request còn lại nhận kết quả theo hợp đồng.
7. Kiểm tra không có reservation hoặc event trùng.

Test này cung cấp bằng chứng mạnh hơn cho constraint và concurrency trong database thực tế của môi trường thử nghiệm. Nó vẫn không chứng minh mọi tải production hoặc mọi cấu hình database đều giống hệt; báo cáo cần nêu môi trường.

## 11. Mock quá mức và kiểm tra implementation detail

Mock quá mức (over-mocking) xảy ra khi test thay thế quá nhiều thành phần hoặc xác minh quá chi tiết cách code tương tác nội bộ. Điều này có thể khiến test dễ vỡ khi refactor mà không phát hiện được lỗi hành vi.

### 11.1. Dấu hiệu over-mocking

- Test có nhiều kỳ vọng về thứ tự gọi nội bộ không được yêu cầu.
- Một thay đổi refactor làm nhiều test fail dù hành vi công khai không đổi.
- Test xác minh từng getter, helper hoặc lời gọi private qua mock.
- Mock được dùng thay cho dependency thật ngay cả khi integration test cần thiết và chi phí thấp.
- Test Pass dù kết quả nghiệp vụ cuối không được kiểm tra.

### 11.2. Kiểm tra hành vi thay vì chi tiết triển khai

Ưu tiên xác minh:

- Trạng thái nghiệp vụ cuối.
- Dữ liệu được lưu hoặc không được lưu.
- Kết quả trả về cho caller.
- Sự kiện hoặc side effect theo hợp đồng.
- Các bất biến cần duy trì.

Chỉ kiểm tra lời gọi cụ thể khi tương tác đó là một phần của hợp đồng hoặc là rủi ro cần kiểm soát, chẳng hạn không được gửi yêu cầu thu tiền hai lần.

### 11.3. Khi nào mock vẫn phù hợp?

Mock phù hợp khi cần xác minh một tương tác quan trọng, chẳng hạn:

- Không gọi dịch vụ thu tiền khi dữ liệu đơn không hợp lệ.
- Gửi đúng idempotency key.
- Không phát event xác nhận khi giao dịch rollback.
- Không gọi dịch vụ bên ngoài khi người dùng không đủ quyền.

Kỳ vọng cần phản ánh hành vi có ý nghĩa, không chỉ cấu trúc hiện tại của code.

## 12. Quản lý hợp đồng và đồng bộ test double

Test double có thể trở nên lỗi thời khi API hoặc provider thay đổi. Nếu stub vẫn trả schema cũ, unit test có thể tiếp tục Pass dù tích hợp thật đã hỏng.

### 12.1. Nguồn chuẩn cho response mẫu

Response mẫu nên xuất phát từ:

- OpenAPI hoặc schema được quản lý phiên bản.
- Contract do consumer/provider thống nhất.
- Ví dụ request/response đã được provider xác nhận.
- Fixture đã được kiểm chứng bằng integration test.

Không nên sao chép response ngẫu nhiên từ log rồi xem nó là hợp đồng chính thức.

### 12.2. Phát hiện drift

Drift là sự lệch giữa test double và dependency thật. Có thể giảm rủi ro bằng cách:

- Chạy contract test trong CI của consumer và provider.
- Version hóa fixture và schema.
- Review thay đổi API/event có ảnh hưởng.
- Dùng contract verification để kiểm tra response thật trong môi trường provider.
- Có integration test định kỳ với sandbox hoặc môi trường tương thích.
- Loại bỏ fixture không còn được sử dụng.

### 12.3. Khi provider không có sandbox

Nếu không có sandbox hoặc môi trường thử nghiệm:

- Dùng contract/schema test để kiểm tra cấu trúc và quy tắc có thể xác minh.
- Dùng test double cho logic xử lý nhánh.
- Dùng kiểm thử adapter với HTTP server mô phỏng để xác minh serialization và protocol ở mức đã kiểm soát.
- Thu thập bằng chứng vận hành hoặc xác nhận từ provider theo quy trình được phép.
- Ghi rõ phần chưa thể kiểm chứng trực tiếp và rủi ro còn lại.

Không được mô tả HTTP server mô phỏng như provider thật. Nó kiểm tra client adapter theo kịch bản được thiết lập, không chứng minh hành vi thực tế của nhà cung cấp.

## 13. Quy trình xác định bằng chứng còn thiếu

Có thể dùng quy trình sau khi review một bộ test đang dùng test double.

### Bước 1: Đọc claim của test

Xác định test đang cố chứng minh điều gì. Nếu tên test là “payment integration works” nhưng gateway đã bị mock, claim có thể đang rộng hơn bằng chứng.

### Bước 2: Vẽ ranh giới thay thế

Ghi rõ thành phần nào là thật, thành phần nào bị thay bằng double và loại double được dùng.

~~~text
Checkout Service (real)
  |
  +-- Payment Adapter (real)
  |      |
  |      +-- Payment Provider (stubbed)
  |
  +-- Order Repository (fake)
  |
  +-- Event Publisher (mock)
~~~

### Bước 3: Liệt kê hành vi bị thay thế

Với từng dependency, ghi các hành vi test double mô phỏng và các hành vi không mô phỏng. Ví dụ, stub provider có thể mô phỏng trạng thái approved/declined nhưng không mô phỏng xác thực chữ ký, độ trễ, retry hay callback.

### Bước 4: So sánh với claim và rủi ro

Hỏi phần bị thay thế có nằm trong đường đi quan trọng của claim không. Nếu dependency có thể làm thay đổi kết quả nghiệp vụ, bảo mật, tiền hoặc dữ liệu, cần xem xét bằng chứng bổ sung.

### Bước 5: Chọn test nhỏ nhất có thể lấp gap

Chọn contract, adapter integration, database integration, messaging integration hoặc E2E theo câu hỏi. Tránh dùng E2E cho một quy tắc thuần logic có thể được kiểm tra ở unit test.

### Bước 6: Ghi lại giới hạn

Ghi môi trường, dependency thật hay sandbox, phần được mô phỏng, phần chưa được kiểm chứng và rủi ro tồn dư.

## 14. Mẫu ma trận đánh giá bằng chứng

Có thể dùng mẫu sau trong review test plan hoặc đánh giá readiness:

| Thành phần/claim | Test double | Bằng chứng hiện có | Gap cần đánh giá | Bước bổ sung |
| --- | --- | --- | --- | --- |
| Logic xử lý thanh toán | Stub gateway | Nhánh approved/declined/timeout | Request thật, authentication, provider semantics | Contract + adapter integration |
| Lưu đơn hàng | Fake repository | Service gọi save đúng dữ liệu | Mapping, transaction, constraint | Database integration |
| Phát sự kiện | Mock publisher | Event payload được tạo đúng | Commit ordering, broker delivery, duplicate | Outbox/messaging integration |
| Gửi email | Spy mailer | Template data và recipient được truyền | Render, provider delivery, bounce | Template + provider sandbox |
| Phân quyền | Fake authorization | Nhánh quyết định access | Token, policy, query filter | API security integration |

Trạng thái gap có thể được ghi:

- **Covered:** đã có bằng chứng phù hợp với claim.
- **Partially covered:** có bằng chứng cho một phần, còn điều kiện hoặc môi trường chưa được kiểm tra.
- **Not covered:** chưa có test hoặc bằng chứng phù hợp.
- **Not applicable:** claim không áp dụng cho phạm vi đã xác định, kèm lý do.
- **Blocked:** chưa thể thu thập bằng chứng do dependency, môi trường hoặc quyền truy cập.

Không dùng trạng thái **Covered** chỉ vì một unit test có mock đã Pass. Phải xem phạm vi claim và loại bằng chứng thực tế.

## 15. Báo cáo kết quả và giới hạn

Một báo cáo kiểm thử tốt cần giúp người đọc hiểu điều gì đã được xác minh và điều gì vẫn chưa được xác minh.

### 15.1. Thông tin cần ghi

- Claim hoặc yêu cầu được kiểm tra.
- Test level và test case ID.
- Dependency thật và dependency được thay thế.
- Loại test double và hành vi được cấu hình.
- Môi trường, build, schema hoặc contract version.
- Assertion và bằng chứng quan sát.
- Khoảng trống còn lại.
- Test bổ sung đã chạy hoặc chưa chạy.
- Rủi ro tồn dư và lý do chấp nhận nếu có.

### 15.2. Ví dụ câu báo cáo chính xác

**Cách diễn đạt phù hợp:**

> Unit test xác nhận Checkout Service không phát OrderConfirmed khi stub Payment Gateway trả DECLINED. Chưa có bằng chứng về callback và xác thực chữ ký của provider thật; phần này cần adapter integration test với sandbox.

**Cách diễn đạt quá rộng:**

> Tích hợp thanh toán đã được kiểm thử đầy đủ vì toàn bộ unit test đều Pass.

### 15.3. Không che giấu giới hạn bằng phần trăm

Code coverage cao hoặc số lượng test lớn không chứng minh dependency thật đã được kiểm tra. Báo cáo nên ghi rõ test level, dependency bị thay thế và claim được hỗ trợ.

## 16. Những sai lầm thường gặp

- **Xem mock là dependency thật:** suy ra hệ thống bên ngoài hoạt động đúng từ response được lập trình sẵn.
- **Dùng fake làm bằng chứng database:** bỏ qua constraint, transaction, query và concurrency.
- **Chỉ kiểm tra lời gọi:** không xác minh trạng thái hoặc kết quả nghiệp vụ.
- **Stub theo implementation hiện tại:** test double và code cùng giả định sai về hợp đồng.
- **Không kiểm tra contract drift:** API provider thay đổi nhưng fixture vẫn cũ.
- **Mock quá mức:** test phụ thuộc chi tiết nội bộ và dễ vỡ khi refactor.
- **Không có integration test:** các ranh giới quan trọng chưa được kiểm chứng.
- **Dùng E2E cho mọi thứ:** test chậm, khó chẩn đoán và tốn chi phí.
- **Báo cáo claim rộng hơn scope:** tạo false confidence cho quyết định phát hành.
- **Không ghi dependency bị thay thế:** người đọc không hiểu test thực sự đã chạy với thành phần nào.
- **Không lưu bằng chứng của môi trường:** không thể biết test dùng schema, build hoặc cấu hình nào.
- **Không đánh giá rủi ro tồn dư:** phần chưa kiểm tra bị bỏ quên trong quyết định phát hành.

## 17. Checklist review test dùng test double

### Phạm vi và claim

- [ ] Claim của test được viết rõ và có thể kiểm chứng.
- [ ] Thành phần đang kiểm thử và các dependency được xác định.
- [ ] Ranh giới giữa thành phần thật và thành phần thay thế được ghi lại.
- [ ] Test double được phân loại và mô tả hành vi mô phỏng.

### Chất lượng bằng chứng

- [ ] Assertion kiểm tra kết quả nghiệp vụ phù hợp.
- [ ] Các lời gọi mock chỉ được kiểm tra khi chúng có ý nghĩa theo hợp đồng.
- [ ] Fake/stub có độ trung thực phù hợp với claim.
- [ ] Schema và fixture có nguồn chuẩn, có phiên bản.
- [ ] Các hành vi bị bỏ qua được liệt kê.

### Khoảng trống và test bổ sung

- [ ] Đã đánh giá contract, authentication, serialization và protocol.
- [ ] Đã đánh giá persistence, transaction và constraint.
- [ ] Đã đánh giá timeout, retry, concurrency và duplicate nếu liên quan.
- [ ] Đã chọn contract/integration/component/E2E theo rủi ro.
- [ ] Không dùng unit test Pass để tuyên bố tích hợp thật đã được xác minh.

### Báo cáo

- [ ] Ghi test level, build, môi trường và dependency thật/giả lập.
- [ ] Bằng chứng được liên kết với claim cụ thể.
- [ ] Gap còn lại có trạng thái và người/nhóm theo dõi.
- [ ] Rủi ro tồn dư được nêu trong quyết định chất lượng.

## Kết luận

Test double giúp kiểm soát dependency và kiểm tra logic nhanh, nhưng bằng chứng của nó có phạm vi giới hạn. Stub chứng minh phản ứng với kết quả đã định trước; fake chứng minh hành vi trong mô hình thay thế; spy và mock chứng minh những tương tác được quan sát hoặc kỳ vọng trong test. Chúng không tự chứng minh hệ thống bên ngoài, database, broker hay đường tích hợp thật hoạt động đúng. Để xác định phần còn thiếu, hãy viết rõ claim, đánh dấu ranh giới thay thế, liệt kê hành vi chưa được mô phỏng, đánh giá rủi ro và chọn contract, integration, component hoặc end-to-end test phù hợp. Báo cáo cần nói chính xác test đã chứng minh điều gì và giới hạn nào vẫn còn, để kết quả Pass không tạo cảm giác tin cậy vượt quá bằng chứng.
