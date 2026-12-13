# Rủi ro tạo trừu tượng sai chỉ để giảm chỉ số

Chỉ số duplication giúp nhóm nhận ra những đoạn mã có cấu trúc giống nhau và có thể đang lặp lại logic. Tuy nhiên, giảm tỷ lệ duplication không phải mục tiêu độc lập. Nếu developer gom các đoạn mã giống nhau vào một abstraction chỉ để làm dashboard đẹp hơn, abstraction đó có thể kết hợp những quy tắc nghiệp vụ khác nhau, tạo coupling, làm API khó hiểu và khiến thay đổi nhỏ ở một nơi ảnh hưởng đến nhiều nơi khác.

Một đoạn mã giống nhau về cú pháp chưa chắc giống nhau về ý nghĩa. Hai quy trình có thể cùng kiểm tra một giá trị rỗng nhưng một bên đang thực thi chính sách hoàn tiền, bên kia đang xác thực dữ liệu nhập. Hôm nay hai đoạn có cùng vài dòng; ngày mai quy tắc của chúng có thể thay đổi theo hai hướng. Nếu buộc chúng dùng chung một hàm chỉ vì analyzer đánh dấu duplication, nhóm đã biến sự giống nhau tình cờ thành phụ thuộc lâu dài.

Trong continuous inspection, duplication là tín hiệu để review, không phải mệnh lệnh phải tạo abstraction. Quyết định tốt cần xem xét ngữ nghĩa, lý do thay đổi, bất biến nghiệp vụ, ranh giới module, mức độ coupling, khả năng kiểm thử và chi phí bảo trì. Bài học này trình bày cách nhận diện trừu tượng hóa sai, khi nào nên giữ duplication có chủ đích, khi nào nên tạo abstraction và cách dùng duplication metric trong quality profile/gate mà không khuyến khích refactor hình thức.

## 1. Duplication metric đang đo điều gì?

Công cụ phân tích thường tìm các đoạn mã có cấu trúc hoặc token tương tự nhau theo thuật toán và ngưỡng riêng. Kết quả có thể gồm:
- Số block bị trùng.
- Số dòng trùng lặp.
- Tỷ lệ duplication trên phạm vi được phân tích.
- Các file hoặc module có clone tương ứng.
- Duplication mới trong mã thay đổi.
- Xu hướng duplication theo thời gian.

Metric này giúp chỉ ra nơi có thể có chi phí bảo trì do logic được sao chép. Nhưng metric không hiểu đầy đủ ý nghĩa nghiệp vụ của từng đoạn mã.

### 1.1. Trùng lặp cú pháp và trùng lặp ngữ nghĩa

**Trùng lặp cú pháp** xảy ra khi các đoạn mã có cấu trúc, token hoặc câu lệnh tương tự nhau.

**Trùng lặp ngữ nghĩa** xảy ra khi các đoạn mã thực hiện cùng một quy tắc hoặc cùng một ý định nghiệp vụ, dù cách viết có thể khác nhau.

Hai khái niệm có thể giao nhau nhưng không đồng nhất:

| Tình huống | Cú pháp | Ngữ nghĩa |
|---|---|---|
| Hai hàm cùng kiểm tra null nhưng áp dụng cho hai chính sách khác nhau | Giống | Khác |
| Hai hàm tính cùng một khoản phí nhưng viết khác nhau | Khác | Có thể giống |
| Hai đoạn mapping cùng dùng một quy tắc chuyển đổi | Giống | Giống |
| Hai đoạn validate cùng kiểm tra định dạng nhưng một bên là mã quốc gia, bên kia là mã nội bộ | Có thể giống | Khác |
| Hai đoạn xử lý retry giống nhau nhưng khác yêu cầu idempotency | Giống | Khác |

Analyzer thường nhận diện cấu trúc dễ hơn ngữ nghĩa. Developer cần dùng hiểu biết domain để quyết định liệu duplication có thực sự biểu hiện một quy tắc chung hay chỉ là sự giống nhau bề mặt.

### 1.2. Duplication không luôn là lỗi

Một đoạn mã lặp lại có thể là:
- Logic giống nhau cần được gom lại.
- Boilerplate do framework yêu cầu.
- Code generated.
- Cùng cấu trúc nhưng khác chính sách.
- Một phần của hai bounded context độc lập.
- Sự lặp lại nhỏ, dễ hiểu và ít thay đổi hơn một abstraction dùng chung.

Do đó, duplication metric nên tạo câu hỏi review: “Các đoạn này có cùng lý do thay đổi và cùng một hợp đồng không?” thay vì mặc định: “Phải xóa một đoạn.”

## 2. Trừu tượng hóa có mục đích gì?

Abstraction gom những chi tiết có cùng ý nghĩa hoặc cùng trách nhiệm vào một khái niệm có tên và hợp đồng rõ ràng. Mục tiêu là làm cho hệ thống dễ hiểu, dễ thay đổi và dễ kiểm thử hơn.

Một abstraction tốt thường:
- Đại diện cho một khái niệm có ý nghĩa trong domain hoặc thiết kế.
- Có hợp đồng rõ ràng.
- Ẩn chi tiết biến động phía sau API ổn định.
- Gom những phần có cùng lý do thay đổi.
- Giảm coupling tổng thể.
- Giúp caller diễn đạt ý định thay vì lặp chi tiết.
- Không tạo nhiều tham số hoặc cờ cấu hình khó hiểu.

Một abstraction kém có thể giảm số dòng trùng nhưng làm người đọc phải hiểu thêm một lớp gián tiếp, nhiều tham số hoặc nhiều nhánh đặc biệt.

### 2.1. Không tạo abstraction chỉ vì hai đoạn giống nhau

Giả sử hai đoạn code đều có ba bước:
1. Kiểm tra đầu vào.
2. Ghi audit.
3. Trả kết quả.

Điều đó chưa chứng minh chúng cần dùng chung một hàm. Một quy trình là phê duyệt hoàn tiền, quy trình kia là khóa tài khoản. Quy tắc kiểm tra, quyền hạn và yêu cầu audit có thể khác nhau. Một hàm chung với nhiều boolean flag có thể khiến hợp đồng khó hiểu hơn.

### 2.2. Abstraction nên đặt tên được bằng ngôn ngữ domain

Nếu nhóm không thể đặt tên cho abstraction mà không dùng một tên quá chung như processData, handleCommon hoặc doValidation, có thể chưa hiểu rõ khái niệm chung.

Tên abstraction tốt mô tả mục đích:
- RefundEligibilityPolicy.
- TenantAccessGuard.
- InvoiceNumberParser.
- RetryPolicy.
- MoneyRoundingRule.

Tên tốt không bảo đảm abstraction đúng, nhưng buộc nhóm diễn đạt ý định và giúp phát hiện khi hai đoạn code thực ra không cùng ý nghĩa.

## 3. Rủi ro của abstraction sai

Tạo abstraction sai có thể làm chi phí bảo trì cao hơn phần duplication ban đầu.

### 3.1. Coupling ngoài ý muốn

Hai module độc lập bị nối với nhau qua một helper chung. Khi một module thay đổi, module còn lại phải kiểm tra tác động dù nghiệp vụ không liên quan.

### 3.2. Conditional complexity

Abstraction chung dần tích lũy cờ và nhánh để phục vụ các trường hợp khác nhau:

~~~java
validate(input, true, false, true, mode);
~~~

Người đọc khó biết các tham số boolean có ý nghĩa gì. Hàm có thể chứa nhiều nhánh đặc thù và cuối cùng phức tạp hơn hai đoạn code ban đầu.

### 3.3. Thay đổi một nơi làm hỏng nơi khác

Một sửa đổi nhằm đáp ứng chính sách của module A vô tình thay đổi hành vi module B. Lỗi có thể khó truy nguyên vì caller không thể hiện rõ sự phụ thuộc.

### 3.4. Ranh giới domain bị phá vỡ

Hai bounded context có thể dùng cùng thuật ngữ nhưng định nghĩa khác nhau. Gom chúng vào một model chung có thể buộc một domain phụ thuộc vào ngôn ngữ hoặc chính sách của domain kia.

### 3.5. Khó kiểm thử và khó review

Một helper tổng quát có nhiều tham số, nhiều caller và nhiều nhánh cần test tổ hợp lớn. Reviewer phải hiểu mọi cách dùng để đánh giá một thay đổi nhỏ.

### 3.6. Abstraction leakage

Caller vẫn phải biết chi tiết nội bộ hoặc truyền nhiều thông tin để abstraction hoạt động. Khi đó, abstraction không thực sự ẩn complexity mà chỉ chuyển nó sang nơi khác.

### 3.7. Chi phí điều phối thay đổi tăng

Một logic nhỏ trước đây có thể sửa độc lập ở một module. Sau khi gom vào thư viện chung, thay đổi cần:
- Thảo luận với nhiều team.
- Giữ tương thích API.
- Version và publish package.
- Nâng dependency ở nhiều repository.
- Chạy test tích hợp rộng hơn.
- Điều phối release.

Giảm vài dòng duplication có thể tạo ra chi phí thay đổi lớn hơn nhiều.

## 4. Dùng lý do thay đổi để đánh giá abstraction

Một câu hỏi hữu ích là: “Các đoạn mã này có thay đổi vì cùng một lý do không?”

Nếu hai đoạn luôn thay đổi cùng nhau để đáp ứng cùng một quy tắc, abstraction có thể hợp lý. Nếu chúng thay đổi độc lập theo yêu cầu của hai domain khác nhau, giữ riêng có thể an toàn hơn.

### 4.1. Change vector

Change vector là hướng hoặc loại thay đổi mà một phần mã thường phải đáp ứng. Ví dụ:
- Chính sách thuế thay đổi.
- Quy định phân quyền thay đổi.
- Định dạng dữ liệu bên ngoài thay đổi.
- Cách tính phí thay đổi.
- Cách ghi audit thay đổi.

Hai đoạn có thể trông giống nhau nhưng phục vụ các change vector khác nhau.

### 4.2. Co-change evidence

Lịch sử Git có thể cho thấy các file thường thay đổi cùng nhau hay độc lập. Đây là một nguồn bằng chứng, không phải kết luận tự động.

Cần xem:
- Commit nào sửa cả hai đoạn?
- Lý do thay đổi có cùng một yêu cầu không?
- Các lần sửa riêng có xảy ra thường xuyên không?
- Một thay đổi ở helper chung có tạo regression ở caller khác không?
- Có team/domain khác nhau sở hữu các đoạn đó không?

Tần suất co-change cao có thể gợi ý quan hệ, nhưng cũng có thể do một đợt refactor hoặc thay đổi cross-cutting. Phải đọc nội dung commit và bối cảnh.

### 4.3. Ownership và ranh giới module

Nếu hai đoạn thuộc hai team và hai domain khác nhau, abstraction chung sẽ tạo phụ thuộc ownership. Một shared library có thể cần quy trình release, versioning và compatibility mà pilot không dự tính.

Không nên gom logic chỉ để đạt metric nếu ranh giới tổ chức và kỹ thuật cho thấy chúng cần tiến hóa độc lập.

## 5. Ví dụ: hai đoạn giống cú pháp nhưng khác chính sách

Giả sử hệ thống có hai luồng:
- Đăng ký tài khoản khách hàng.
- Tạo hồ sơ nhà cung cấp.

Cả hai đều kiểm tra email không rỗng và có ký tự @.

~~~java
void registerCustomer(String email) {
    if (email == null || email.isBlank() || !email.contains("@")) {
        throw new InvalidCustomerEmail();
    }
    customerRepository.save(new Customer(email));
}

void createSupplier(String email) {
    if (email == null || email.isBlank() || !email.contains("@")) {
        throw new InvalidSupplierContact();
    }
    supplierRepository.save(new Supplier(email));
}
~~~

Analyzer có thể báo hai điều kiện giống nhau. Nhưng hai quy trình có thể có chính sách khác:
- Customer có thể chấp nhận email đã xác minh sau bước đăng ký.
- Supplier có thể yêu cầu domain doanh nghiệp được duyệt.
- Exception và audit event có thể khác.
- Quy trình xử lý lỗi có thể thuộc team khác nhau.

Nếu gom ngay thành một hàm chung:

~~~java
boolean isValidEmail(String email) {
    return email != null && !email.isBlank() && email.contains("@");
}
~~~

thì có thể vẫn hợp lý nếu đây chỉ là một phép kiểm tra cú pháp email thực sự dùng chung và không mang chính sách domain. Tuy nhiên, không nên để hàm này mang tên hoặc trách nhiệm như validateCustomerRegistration hay validateSupplierOnboarding nếu nó không thực thi các chính sách đó.

Điểm quan trọng là phân biệt **primitive validation** dùng chung với **business policy** riêng. Có thể chia sẻ phần kiểm tra kỹ thuật nhỏ, trong khi giữ nguyên logic domain ở từng module.

## 6. Ví dụ: một quy tắc nghiệp vụ giống nhau nên được gom

Giả sử nhiều module cùng tính ngày hết hạn theo một chính sách hợp đồng thống nhất:
- Ngày bắt đầu được lấy từ hợp đồng đã xác nhận.
- Thời hạn tính theo số ngày lịch.
- Nếu rơi vào ngày không làm việc, chuyển đến ngày làm việc kế tiếp.
- Quy tắc do một nhóm domain owner quản lý.

Nếu các đoạn mã sao chép đang thực hiện đúng cùng một quy tắc, và thay đổi chính sách phải áp dụng đồng nhất, một abstraction như ContractExpiryPolicy có thể hữu ích.

~~~java
public interface ContractExpiryPolicy {
    LocalDate calculateExpiry(
        LocalDate effectiveDate,
        int termDays
    );
}
~~~

Một implementation có thể chứa logic tính ngày và sử dụng lịch làm việc được tiêm vào. Caller diễn đạt rõ ý định bằng tên policy.

Trước khi gom, vẫn cần xác nhận:
- Các module có cùng định nghĩa ngày bắt đầu không?
- “Ngày làm việc” có cùng lịch vùng miền không?
- Có cùng cách xử lý ngày lễ không?
- Ai sở hữu thay đổi chính sách?
- Versioning và compatibility được quản lý thế nào?

Nếu câu trả lời khác nhau, có thể dùng interface chung nhưng giữ implementation riêng, hoặc không tạo abstraction chung.

## 7. Abstraction tổng quát với nhiều cờ là dấu hiệu cảnh báo

Một dấu hiệu phổ biến của abstraction sai là hàm chung phải nhận nhiều tham số để mô tả các biến thể.

Ví dụ:

~~~java
processPayment(
    payment,
    true,   // allowPartial
    false,  // requireApproval
    true,   // recordAudit
    "legacy"
);
~~~

Caller không thể hiểu hợp đồng nếu không mở định nghĩa hoặc tìm tài liệu. Khi số flag tăng, hàm có thể trở thành một tập hợp nhiều workflow khác nhau.

### 7.1. Dùng kiểu dữ liệu diễn đạt ý định

Nếu các biến thể thực sự thuộc cùng một abstraction, có thể dùng kiểu hoặc policy rõ nghĩa thay vì boolean:

~~~java
PaymentPolicy policy = PaymentPolicy.standard();
paymentProcessor.process(payment, policy);
~~~

Nhưng việc thay boolean bằng object không tự động làm abstraction đúng. Nếu PaymentPolicy chứa nhiều nhánh không liên quan, abstraction vẫn có thể quá rộng.

### 7.2. Tách theo hành vi thay vì gom theo cú pháp

Có thể giữ một interface nhỏ cho hợp đồng ổn định và để từng domain cung cấp implementation riêng. Điều này giúp tái sử dụng orchestration mà không ép mọi module dùng cùng chính sách.

### 7.3. Kiểm tra số biến thể

Nếu helper chung cần nhiều mode, flag, callback hoặc hook, hãy hỏi:
- Có bao nhiêu cách dùng thực tế?
- Mỗi cách dùng có cùng invariant không?
- Một thay đổi có cần cập nhật nhiều caller không?
- Có thể tách thành các hàm có tên rõ không?
- Có nên giữ logic riêng để giảm coupling?

Không có ngưỡng số tham số tuyệt đối, nhưng complexity và cách caller sử dụng là bằng chứng quan trọng.

## 8. Duplication trong cùng module và giữa các bounded context

Vị trí của duplication ảnh hưởng đến quyết định.

### 8.1. Trong cùng module

Hai đoạn trong cùng một module, cùng owner và cùng domain thường có khả năng chia sẻ logic cao hơn. Tuy vậy, vẫn cần xem chúng có cùng lý do thay đổi và cùng hợp đồng không.

### 8.2. Giữa các module trong cùng domain

Có thể tạo abstraction ở tầng domain hoặc shared component nếu:
- Có quy tắc thống nhất.
- Có owner rõ.
- Có API ổn định.
- Có cách kiểm thử và phát hành phù hợp.
- Các module cần cùng một thay đổi.

### 8.3. Giữa các bounded context khác nhau

Không nên tạo shared domain abstraction chỉ vì hai đoạn có tên hoặc cấu trúc giống nhau. Mỗi bounded context có thể có:
- Khái niệm riêng.
- Invariant riêng.
- Lifecycle riêng.
- Tốc độ thay đổi riêng.
- Owner riêng.

Có thể chia sẻ thư viện kỹ thuật thuần túy như parser hoặc date utility nếu semantics thực sự giống nhau. Nhưng không nên chia sẻ domain policy nếu mỗi context có định nghĩa riêng.

### 8.4. Giữa các repository

Một shared library giữa nhiều repository có chi phí cao hơn:
- Versioning.
- Compatibility.
- Publishing.
- Dependency update.
- Release coordination.
- Incident ownership.

Trước khi tạo library, hãy so sánh chi phí duy trì dependency với chi phí giữ một lượng duplication nhỏ, ổn định.

## 9. Khi nào nên chấp nhận duplication có chủ đích?

Duplication có thể là lựa chọn tốt nếu abstraction chung tạo coupling lớn hơn lợi ích.

Các trường hợp thường gặp:
- Hai domain có chính sách tương tự nhưng khác lý do thay đổi.
- Logic nhỏ và ít biến động.
- Tách module quan trọng hơn việc giảm vài dòng trùng.
- Shared component sẽ kéo theo dependency không cần thiết.
- Caller cần giữ quyền quyết định riêng.
- Một abstraction chung cần quá nhiều mode hoặc flag.
- Code được sinh tự động và không nên chỉnh sửa trực tiếp.
- Hai bản sao là adapter cho hai API bên ngoài khác nhau.

### 9.1. Duplication có giới hạn và có chủ đích

Chấp nhận duplication không có nghĩa bỏ mặc mọi bản sao. Nên ghi:
- Vì sao giữ riêng.
- Hai đoạn thuộc domain hoặc policy nào.
- Điều kiện nào sẽ khiến nhóm xem xét lại.
- Ai sở hữu.
- Có cần theo dõi finding hay suppression không.

Nếu analyzer tạo finding nhưng nhóm quyết định giữ duplication, cần dùng disposition hoặc exception theo chính sách và có lý do rõ. Không nên tắt toàn bộ rule.

### 9.2. Copy-paste có thể tốt hơn abstraction sai

Một lượng code nhỏ được sao chép có thể dễ hiểu và dễ sửa độc lập hơn một helper tổng quát. Đây không phải lời khuyến khích copy-paste tùy tiện; đó là nhắc nhở rằng chi phí coupling cũng cần được tính.

## 10. Khi nào nên tạo abstraction?

Abstraction có cơ sở khi có bằng chứng rằng các đoạn mã thực sự đại diện cho cùng một khái niệm.

Các tín hiệu tích cực:
- Cùng ý nghĩa nghiệp vụ hoặc kỹ thuật.
- Cùng invariant và precondition.
- Cùng lý do thay đổi.
- Cùng owner hoặc owner đồng thuận.
- Cùng lifecycle và compatibility expectation.
- Caller có thể dùng API ngắn, rõ.
- Abstraction giảm tổng coupling và duplication.
- Có test cho hợp đồng chung và các boundary case.
- Thay đổi trong tương lai dự kiến cần áp dụng đồng nhất.

### 10.1. Một số hình thức abstraction

- Hàm/helper nhỏ cho thuật toán thuần túy.
- Value object cho khái niệm dữ liệu có invariant.
- Policy/strategy cho quy tắc có thể thay đổi.
- Adapter cho API bên ngoài.
- Component dùng chung trong cùng module.
- Library dùng chung giữa module khi có owner và versioning rõ.

Không phải mọi duplication cần cùng một kỹ thuật. Chọn hình thức theo bản chất logic và ranh giới kiến trúc.

### 10.2. Abstraction cần có hợp đồng

Mô tả:
- Input và output.
- Precondition.
- Postcondition.
- Error behavior.
- Side effects.
- Thread/concurrency behavior nếu liên quan.
- Ownership.
- Compatibility expectation.

Hợp đồng rõ giúp caller hiểu được điều gì được bảo đảm và điều gì không.

## 11. Phương pháp quyết định: so sánh chi phí toàn vòng đời

Đừng so sánh chỉ số duplication trước và sau. Hãy so sánh chi phí bảo trì dự kiến.

Có thể xem xét:
- Chi phí sửa nhiều bản sao khi policy thay đổi.
- Chi phí duy trì abstraction.
- Chi phí coupling giữa caller.
- Chi phí test và debug.
- Chi phí release/versioning.
- Chi phí điều phối nhiều team.
- Rủi ro regression.
- Khả năng thay đổi độc lập.

Một abstraction đáng tạo khi lợi ích đồng bộ hóa logic và giảm lỗi vượt chi phí phụ thuộc mà nó tạo ra.

### 11.1. Ma trận quyết định

| Bằng chứng | Xu hướng quyết định |
|---|---|
| Cùng semantics, cùng invariant, cùng lý do thay đổi | Nghiêng về abstraction |
| Cùng cú pháp nhưng khác business policy | Giữ riêng hoặc chỉ chia sẻ primitive thuần kỹ thuật |
| Cùng domain, cùng owner, thay đổi thường đồng thời | Có thể gom nếu hợp đồng rõ |
| Khác bounded context và khác owner | Nghiêng về giữ độc lập |
| Helper cần nhiều boolean/mode | Xem lại abstraction boundary |
| Logic nhỏ, ổn định, ít được sửa | Duplication có thể chấp nhận |
| Nhiều bản sao gây drift và bug thực tế | Tìm abstraction có ý nghĩa |
| Shared library tạo release coupling lớn | So sánh với duplication có chủ đích |

### 11.2. Câu hỏi trước khi refactor

1. Hai đoạn đang biểu diễn cùng một khái niệm nào?
2. Chúng có cùng precondition và invariant không?
3. Chúng thay đổi vì cùng lý do không?
4. Ai sở hữu abstraction?
5. Nếu một bên cần thay đổi riêng, API có hỗ trợ không?
6. Có cần thêm flag hoặc mode không?
7. Abstraction nằm ở tầng nào để tránh dependency ngược?
8. Có test chứng minh hành vi của từng caller không?
9. Chi phí release và migration là bao nhiêu?
10. Lợi ích có lớn hơn coupling và chi phí vận hành không?

Nếu nhóm không trả lời được, nên trì hoãn abstraction và thu thập thêm bằng chứng.

## 12. Đánh giá duplication metric đúng cách

Metric nên được dùng để tìm vùng đáng review, không phải tối ưu trực tiếp bằng cách giảm con số.

### 12.1. Xem scope và thuật toán

Cần biết:
- Analyzer đếm token hay dòng.
- Ngưỡng block/line tối thiểu.
- Có bỏ qua comment hoặc whitespace không.
- Generated code có được tính không.
- Test source có được tính không.
- File nào bị exclude.
- Duplication được tính toàn repository hay trên mã mới.
- Cách mapping clone giữa các branch.

Hai công cụ có thể cho tỷ lệ khác nhau vì định nghĩa và phạm vi khác nhau. Không nên so sánh số liệu mà không chuẩn hóa.

### 12.2. Đọc finding cùng ngữ cảnh

Khi analyzer chỉ ra clone:
- Đọc cả hai đoạn.
- Xem caller và domain.
- Xem lịch sử thay đổi nếu cần.
- Xem test và invariant.
- Xác định có cùng policy không.
- Xem abstraction hiện có.
- Ước tính coupling nếu gom lại.

Không nên refactor chỉ dựa vào đoạn snippet mà chưa đọc các nơi sử dụng.

### 12.3. Phân biệt duplication mới và legacy duplication

Một dự án legacy có thể đã có nhiều clone. Gate nên cân nhắc:
- Baseline cho duplication cũ.
- Duplication mới trong PR.
- Mức tăng trên module thay đổi.
- Finding được xác nhận là có thể gom.
- Exception có lý do cho duplication có chủ đích.

Điều này giúp kiểm soát nợ mới mà không buộc mọi PR phải giải quyết toàn bộ lịch sử.

## 13. Không đặt quality gate chỉ theo tỷ lệ duplication

Nếu gate yêu cầu tỷ lệ duplication phải giảm trong mọi PR, developer có thể bị khuyến khích:
- Tạo abstraction quá sớm.
- Gộp các domain khác nhau.
- Thêm cấu hình hoặc flag phức tạp.
- Loại file khỏi scope.
- Chuyển code sang generated file.
- Viết lại code theo cách analyzer không nhận diện clone nhưng khó đọc hơn.

Gate nên phản ánh mục tiêu chất lượng, không tạo động lực tối ưu một metric riêng lẻ.

### 13.1. Gate cho mã mới

Có thể:
- Ngăn duplication mới vượt ngưỡng hợp lý.
- Yêu cầu review khi duplication tăng đáng kể.
- Cho phép exception có lý do.
- Đánh giá cùng maintainability, complexity và testability.
- Không yêu cầu tỷ lệ duplication toàn repository giảm trong mọi PR.

### 13.2. Metric không phải mục tiêu thưởng/phạt cá nhân

Không dùng số dòng duplication được xóa làm KPI cá nhân. Điều đó khuyến khích refactor hình thức. Đánh giá kết quả theo chất lượng thay đổi, mức giảm rủi ro, khả năng bảo trì và bằng chứng test.

## 14. Ví dụ: refactor sai làm tăng coupling

Giả sử hai module Shipping và Billing đều có đoạn kiểm tra trạng thái đơn hàng. Một developer tạo CommonOrderValidator với nhiều cờ để giảm clone:

~~~java
validateOrder(order, true, false, false);
validateOrder(order, false, true, true);
~~~

Ban đầu số dòng duplication giảm. Nhưng:
- Shipping chỉ cần kiểm tra trạng thái có thể giao.
- Billing cần kiểm tra trạng thái được phép lập hóa đơn.
- Một số trạng thái hợp lệ cho giao hàng nhưng chưa hợp lệ để lập hóa đơn.
- Helper chung phải biết cả hai policy.
- Mỗi thay đổi domain cần sửa helper và test cả hai module.

Abstraction đã kết hợp hai quyết định nghiệp vụ độc lập. Một thiết kế tốt hơn có thể là hai policy có tên riêng, chỉ chia sẻ primitive hoặc value object thực sự chung.

~~~java
shippingPolicy.assertShippable(order);
billingPolicy.assertBillable(order);
~~~

Hai policy có thể dùng chung một số hàm đọc trạng thái, nhưng giữ hợp đồng nghiệp vụ riêng. Metric duplication có thể không giảm tối đa, nhưng kiến trúc rõ hơn và thay đổi độc lập hơn.

## 15. Ví dụ: abstraction đúng làm giảm drift

Hai module cùng parse mã quốc gia từ request theo một chuẩn thống nhất. Qua thời gian, một module trim whitespace, module kia không; một bên chấp nhận chữ thường, bên kia từ chối. Các lỗi phát sinh do logic drift.

Nếu hai module thực sự phải tuân theo cùng một chuẩn và cùng owner, một CountryCode value object có thể hợp lý:
- Chuẩn hóa input.
- Kiểm tra định dạng.
- Biểu diễn giá trị hợp lệ.
- Không chứa policy riêng của một module.

Abstraction có tên rõ, invariant rõ và test dùng chung. Đây là trường hợp giảm duplication đồng thời giảm rủi ro không nhất quán.

## 16. Quy trình review finding duplication

Một workflow có thể gồm:

~~~mermaid
flowchart TD
    A[Analyzer phát hiện clone] --> B[Đọc hai đoạn và caller]
    B --> C{Cùng semantics và invariant?}
    C -- Không --> D[Giữ riêng hoặc chia sẻ primitive]
    C -- Chưa rõ --> E[Trao đổi domain owner và xem lịch sử]
    C -- Có --> F[Đánh giá change vector và ownership]
    F --> G{Abstraction giảm tổng coupling?}
    G -- Không --> D
    G -- Có --> H[Thiết kế API/hợp đồng]
    H --> I[Refactor và thêm test]
    I --> J[Review impact và chạy analysis]
    D --> K[Ghi rationale nếu cần]
    E --> F
    J --> L[So sánh maintainability và behavior]
~~~

### 16.1. Ghi quyết định

Một quyết định giữ duplication hoặc tạo abstraction nên ghi:
- Finding ID hoặc vị trí clone.
- Các đoạn mã liên quan.
- Semantics và invariant.
- Change vector.
- Lý do chọn giữ/gom.
- Owner.
- Test và rủi ro.
- Điều kiện xem xét lại.

Điều này giúp lần review sau không phải bắt đầu lại từ đầu.

## 17. Kiểm thử sau khi tạo abstraction

Refactor để giảm duplication vẫn có thể làm thay đổi behavior. Cần xác minh:

- Unit test cho abstraction.
- Test cho từng caller.
- Boundary cases.
- Error handling.
- Side effects.
- Compatibility.
- Integration tests nếu có shared state hoặc external dependency.
- Behavior trước/sau với input đại diện.

Nếu có thể, dùng characterization tests để ghi nhận behavior hiện tại trước khi refactor. Không chỉ kiểm tra coverage tăng; cần kiểm tra assertion có bảo vệ đúng hợp đồng.

### 17.1. Tránh test chỉ cho happy path

Abstraction chung thường phải xử lý nhiều caller. Test cần bao phủ:
- Input hợp lệ.
- Input biên.
- Input không hợp lệ.
- Khác biệt policy giữa caller.
- Exception.
- Timezone/locale nếu liên quan.
- Null/empty và giá trị mặc định.
- Side effect và retry nếu có.

Không nên gom hai implementation rồi chỉ chạy một test cho trường hợp đơn giản.

## 18. Theo dõi sau refactor

Sau khi merge, theo dõi:
- Finding duplication có giảm trong scope liên quan không.
- Complexity của abstraction có tăng không.
- Số caller và dependency mới.
- Số thay đổi phải điều phối qua abstraction.
- Regression hoặc bug phát sinh.
- Thời gian review và test.
- Sự thay đổi ownership.
- Khả năng thay đổi độc lập của các module.

Nếu abstraction trở nên quá tổng quát hoặc có nhiều mode mới, cần xem lại thiết kế. Refactor không phải quyết định bất biến.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi mọi clone là lỗi | Gom cả logic khác domain | Review semantics và invariant |
| Tạo helper chỉ để giảm metric | Tăng coupling, giảm rõ nghĩa | Yêu cầu lý do abstraction |
| Dùng nhiều boolean flag | API khó hiểu, nhiều nhánh | Dùng policy có tên hoặc tách hành vi |
| Gom code giữa bounded context | Domain phụ thuộc lẫn nhau | Giữ boundary hoặc chia sẻ primitive |
| Tạo shared library quá sớm | Tăng release/version coordination | Đợi có bằng chứng cùng change vector |
| Refactor không có test | Regression khó phát hiện | Characterization và caller tests |
| Chỉ nhìn tỷ lệ duplication | Bỏ qua complexity và coupling | Đọc nhiều chiều chất lượng |
| Tắt rule toàn cục vì noise | Mất khả năng quan sát | Exception hẹp và có rationale |
| Dùng metric làm KPI cá nhân | Khuyến khích giảm số hình thức | Đo outcome và maintainability |
| Không ghi lý do giữ duplication | Finding lặp lại qua nhiều review | Lưu disposition và owner |

## 20. Checklist trước khi tạo abstraction để giảm duplication

- [ ] Đã đọc toàn bộ các đoạn clone và caller liên quan.
- [ ] Đã phân biệt trùng lặp cú pháp với trùng lặp ngữ nghĩa.
- [ ] Các đoạn có cùng invariant và hợp đồng không?
- [ ] Chúng có cùng lý do và hướng thay đổi không?
- [ ] Có thuộc cùng domain hoặc bounded context không?
- [ ] Owner của abstraction đã rõ chưa?
- [ ] Abstraction có tên mô tả đúng ý nghĩa không?
- [ ] API có tránh boolean flag và mode khó hiểu không?
- [ ] Có làm tăng coupling giữa module/team không?
- [ ] Có tạo dependency hoặc release coordination mới không?
- [ ] Chi phí duy trì abstraction thấp hơn chi phí duplication không?
- [ ] Có test cho abstraction và từng caller không?
- [ ] Có kiểm tra boundary case và behavior hiện tại không?
- [ ] Duplication metric được hiểu đúng scope và định nghĩa không?
- [ ] Gate có khuyến khích chất lượng thay vì tối ưu con số không?
- [ ] Nếu giữ duplication, có rationale và owner không?
- [ ] Sau refactor có theo dõi complexity, coupling và regression không?

Duplication metric giúp tìm những đoạn mã đáng được xem xét, nhưng không quyết định thay developer rằng chúng phải được gom lại. Abstraction chỉ có ích khi các đoạn chia sẻ cùng ý nghĩa, invariant và lý do thay đổi, đồng thời ranh giới mới làm giảm tổng chi phí bảo trì. Khi chỉ tạo abstraction để giảm một tỷ lệ, nhóm có thể đổi duplication dễ nhìn thấy thành coupling, conditional complexity và release coordination khó nhìn thấy hơn. Hãy dùng metric để đặt câu hỏi, dùng hiểu biết domain và bằng chứng thay đổi để quyết định, rồi xác minh refactor bằng test và đánh giá tác động lên toàn bộ thiết kế.

