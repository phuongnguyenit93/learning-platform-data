# Mutation operator và lỗi giả lập trong mã

Một bộ test có thể đạt độ bao phủ câu lệnh và nhánh cao nhưng vẫn không phát hiện được lỗi. Có thể test đã chạy qua mã nhưng assertion quá yếu, dữ liệu không chạm đến điều kiện quan trọng hoặc kết quả sai vẫn được chấp nhận. **Kiểm thử đột biến (mutation testing)** đánh giá sức phát hiện lỗi của bộ test bằng cách tạo các phiên bản mã có thay đổi nhỏ, có chủ đích, rồi kiểm tra test hiện tại có phát hiện được những thay đổi đó hay không.

Thay đổi có chủ đích được tạo bởi một **mutation operator**. Operator xác định kiểu chỉnh sửa, chẳng hạn đổi toán tử so sánh, thay AND bằng OR, xóa một câu lệnh, thay hằng số hoặc làm lệch giới hạn vòng lặp. Mỗi phiên bản mã sau khi áp dụng một thay đổi được gọi là **mutant**. Nếu test thất bại vì quan sát được hành vi khác, mutant được xem là đã bị tiêu diệt (killed). Nếu test vẫn PASS, mutant còn sống (survived) và cần được phân tích.

Mutation operator là cách mô phỏng một nhóm lỗi lập trình có thể xảy ra. Nó không đại diện cho mọi lỗi thực tế, cũng không chứng minh hệ thống đúng tuyệt đối. Giá trị của kỹ thuật nằm ở việc đặt câu hỏi cụ thể: “Nếu mã bị thay đổi theo kiểu lỗi này, bộ test có nhận ra không?”. Bài học này hướng dẫn cách hiểu operator, đọc các lỗi giả lập trong mã, thiết kế test để phát hiện chúng và phân tích mutant còn sống.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích mutation operator, mutant, killed mutant và survived mutant.
- Phân biệt mutation testing với fault injection, fuzz testing và kiểm thử dựa trên độ bao phủ.
- Nhận diện các nhóm mutation operator phổ biến trong mã nguồn.
- Dự đoán hành vi thay đổi khi một operator được áp dụng.
- Thiết kế dữ liệu và assertion có thể phát hiện mutant.
- Đọc kết quả mutation testing và hiểu mẫu số của mutation score.
- Phân tích mutant còn sống, mutant tương đương và mutant không hợp lệ.
- Chọn operator phù hợp với rủi ro và ngôn ngữ lập trình.
- Dùng mutation testing để cải thiện chất lượng test mà không chạy theo một tỷ lệ máy móc.
- Truy vết operator, mutant, test và quy tắc nghiệp vụ liên quan.

## 1. Mutation testing là gì?

Mutation testing tạo một hoặc nhiều phiên bản thay đổi nhỏ của chương trình. Mỗi thay đổi được thiết kế để mô phỏng một lỗi lập trình cụ thể. Bộ test được chạy trên từng phiên bản để xem nó có phát hiện sự khác biệt hay không.

Một vòng kiểm thử đột biến thường có các thành phần:

1. **Chương trình gốc:** phiên bản mã cần đánh giá.
2. **Mutation operator:** quy tắc tạo một thay đổi có chủ đích.
3. **Mutant:** phiên bản mã sau khi áp dụng operator.
4. **Test suite:** bộ test dùng để kiểm tra chương trình gốc và các mutant.
5. **Kết quả:** mutant bị tiêu diệt, còn sống, không biên dịch, timeout hoặc được phân loại theo trạng thái khác của công cụ.

Ví dụ, chương trình có điều kiện:

~~~javascript
if (remainingSeats <= 0) {
  return false;
}
~~~

Một operator thay toán tử nhỏ hơn hoặc bằng thành nhỏ hơn:

~~~javascript
if (remainingSeats < 0) {
  return false;
}
~~~

Mutant mới chấp nhận trường hợp còn đúng 0 chỗ. Nếu bộ test có trường hợp remainingSeats bằng 0 và kiểm tra kết quả phải từ chối, mutant sẽ bị tiêu diệt. Nếu test chỉ thử số chỗ bằng 1 và -1, mutant có thể còn sống.

### 1.1. Mutation operator và mutant

**Mutation operator** mô tả kiểu thay đổi. **Mutant** là kết quả cụ thể khi operator được áp dụng vào một vị trí trong mã.

Ví dụ:

| Thành phần | Ví dụ |
|---|---|
| Operator | Thay toán tử so sánh nhỏ hơn hoặc bằng bằng nhỏ hơn |
| Vị trí | Điều kiện kiểm tra số chỗ còn lại |
| Mã gốc | remainingSeats <= 0 |
| Mã mutant | remainingSeats < 0 |
| Lỗi được mô phỏng | Vẫn cho phép ghi danh khi số chỗ bằng 0 |
| Test có thể tiêu diệt | Ghi danh với remainingSeats = 0, kỳ vọng bị từ chối |

Một operator có thể được áp dụng ở nhiều vị trí, tạo ra nhiều mutant khác nhau. Khi báo cáo, cần biết mutant nào được tạo từ vị trí nào và test nào đã tiêu diệt nó.

### 1.2. Mutant bị tiêu diệt

Mutant bị tiêu diệt khi ít nhất một test phát hiện hành vi khác với kỳ vọng và làm test thất bại. Ví dụ:

- Kết quả trả về sai.
- Trạng thái dữ liệu không đúng.
- Tác dụng phụ xuất hiện hoặc bị thiếu.
- Exception không đúng hợp đồng.
- Một bất biến bị vi phạm.

Không nên kết luận mutant đã bị tiêu diệt chỉ vì tiến trình test thoát với mã lỗi bất kỳ. Cần xác định lỗi thực sự đến từ assertion hoặc hành vi được kiểm tra, không phải do môi trường, dữ liệu test hỏng hoặc lỗi hạ tầng.

### 1.3. Mutant còn sống

Mutant còn sống khi bộ test chạy xong mà không phát hiện khác biệt. Đây là tín hiệu để điều tra:

- Thiếu test cho trường hợp bị thay đổi.
- Có test nhưng dữ liệu không kích hoạt khác biệt.
- Assertion không kiểm tra hành vi bị sai.
- Mã mutant không được thực thi.
- Mutant không làm thay đổi hành vi quan sát được trong miền hợp lệ.
- Mutant tương đương với chương trình gốc theo hợp đồng.

Mutant còn sống không tự động chứng minh test suite kém. Cần phân tích từng trường hợp trước khi quyết định bổ sung test hoặc loại mutant khỏi mẫu số.

## 2. Vì sao cần mutation operator?

Statement coverage cho biết câu lệnh nào đã được chạy. Branch coverage cho biết các nhánh nào đã được đi qua. Cả hai đều không cho biết test có phát hiện được một thay đổi sai trong mã hay không.

Ví dụ:

~~~javascript
function isEligible(user) {
  if (user.active && user.role === "learner") {
    return true;
  }
  return false;
}
~~~

Một test chỉ kiểm tra tài khoản hoạt động và có vai trò người học sẽ đi qua nhánh true. Test đó có thể đạt một phần coverage nhưng chưa kiểm tra điều kiện tài khoản bị khóa hoặc vai trò không hợp lệ.

Nếu operator xóa điều kiện vai trò:

~~~javascript
if (user.active) {
  return true;
}
~~~

Test hiện tại vẫn PASS. Mutant còn sống cho thấy bộ test chưa chứng minh điều kiện vai trò thực sự được áp dụng. Cần thêm test tài khoản hoạt động nhưng vai trò không phải người học.

Mutation testing vì vậy giúp đánh giá độ nhạy của test trước các lỗi cụ thể. Nó thường bổ sung cho coverage, review mã và kiểm thử theo yêu cầu.

## 3. Các nhóm mutation operator phổ biến

Operator có thể khác nhau theo ngôn ngữ, công cụ và framework. Những nhóm dưới đây thường gặp trong mã ứng dụng.

### 3.1. Thay toán tử số học

Operator thay một phép toán bằng phép toán khác:

| Mã gốc | Mutant có thể tạo | Lỗi được mô phỏng |
|---|---|---|
| a + b | a - b | Cộng thành trừ |
| a - b | a + b | Trừ thành cộng |
| a * b | a / b | Nhân thành chia |
| a / b | a * b | Chia thành nhân |
| a % b | a / b | Lấy dư thành chia |

Ví dụ:

~~~javascript
function totalPrice(unitPrice, quantity) {
  return unitPrice * quantity;
}
~~~

Mutant:

~~~javascript
function totalPrice(unitPrice, quantity) {
  return unitPrice + quantity;
}
~~~

Test cần dùng dữ liệu mà hai phép toán cho kết quả khác nhau, ví dụ đơn giá 20 và số lượng 3. Kỳ vọng tổng là 60. Nếu chỉ dùng đơn giá 1 và số lượng 1, cả hai biểu thức đều trả 1 nên mutant có thể sống sót.

### 3.2. Thay toán tử quan hệ

Operator thay các phép so sánh:

| Mã gốc | Mutant có thể tạo |
|---|---|
| a < b | a <= b |
| a <= b | a < b |
| a > b | a >= b |
| a >= b | a > b |
| a === b | a !== b |
| a !== b | a === b |

Nhóm này thường mô phỏng lỗi tại biên, điều kiện quyền, giới hạn, ngày hết hạn hoặc số lượng.

Ví dụ:

~~~javascript
if (age >= 18) {
  allow();
}
~~~

Mutant đổi >= thành >. Test chỉ thử tuổi 20 và 16 có thể không phát hiện. Test tại đúng biên 18 mới phân biệt hai biểu thức.

### 3.3. Thay toán tử logic

Operator thay AND, OR hoặc phủ định:

| Mã gốc | Mutant có thể tạo |
|---|---|
| A && B | A || B |
| A || B | A && B |
| !A | A |
| A | !A |

Ví dụ:

~~~javascript
if (user.active && user.hasPermission) {
  allowAccess();
}
~~~

Mutant:

~~~javascript
if (user.active || user.hasPermission) {
  allowAccess();
}
~~~

Test cần có trường hợp chỉ một điều kiện đúng. Nếu tài khoản hoạt động nhưng không có quyền, mã gốc từ chối còn mutant cho phép. Assertion cần kiểm tra quyền truy cập thực tế, không chỉ kiểm tra hàm trả về một Boolean nếu hành vi cần xác minh là truy cập tài nguyên.

### 3.4. Xóa hoặc đảo điều kiện

Operator có thể:

- Xóa một điều kiện khỏi biểu thức.
- Đảo kết quả điều kiện.
- Bỏ toàn bộ điều kiện kiểm tra.
- Thay điều kiện bằng true hoặc false.

Ví dụ:

~~~javascript
if (course.registrationOpen && course.remainingSeats > 0) {
  enroll();
}
~~~

Mutant bỏ điều kiện registrationOpen:

~~~javascript
if (course.remainingSeats > 0) {
  enroll();
}
~~~

Test cần khóa học đã đóng nhưng vẫn còn chỗ. Nếu không có dữ liệu này, mutant có thể còn sống.

### 3.5. Thay hằng số

Operator thay một giá trị cố định bằng giá trị khác:

- 0 thành 1.
- 1 thành 0.
- 10 thành 9 hoặc 11.
- Chuỗi trạng thái thành một chuỗi khác.
- Boolean true thành false.

Ví dụ:

~~~javascript
const MAX_UPLOAD_MB = 25;
if (file.sizeMb > MAX_UPLOAD_MB) {
  reject();
}
~~~

Mutant đổi 25 thành 20. Test chỉ dùng tệp 5 MB không phát hiện. Test ở 20, 21, 25 và 26 MB có thể phân biệt chính sách và mutant.

### 3.6. Thay giá trị trả về

Operator thay return value:

- true thành false.
- Một số thành 0 hoặc 1.
- null thành một đối tượng.
- Kết quả tính toán thành hằng số.
- Giá trị thành công thành lỗi hoặc ngược lại.

Ví dụ:

~~~javascript
function isAvailable(course) {
  return course.remainingSeats > 0;
}
~~~

Mutant:

~~~javascript
function isAvailable(course) {
  return true;
}
~~~

Test cần bao gồm khóa học đã hết chỗ và xác minh không tạo reservation hoặc ghi danh.

### 3.7. Thay biến hoặc toán hạng

Operator thay biến trong biểu thức bằng một biến khác:

~~~javascript
return order.discountAmount <= order.totalAmount;
~~~

Mutant:

~~~javascript
return order.discountAmount <= order.taxAmount;
~~~

Loại mutant này mô phỏng nhầm trường dữ liệu, nhầm biến cùng kiểu hoặc copy/paste sai. Test cần chọn dữ liệu mà các trường có giá trị khác nhau; nếu tất cả đều bằng 0 hoặc cùng một số, lỗi có thể bị che khuất.

### 3.8. Thay giới hạn vòng lặp và chỉ số

Operator có thể thay:

- i < length thành i <= length.
- i++ thành i-- hoặc tăng bước khác.
- Bắt đầu từ 0 thành 1.
- Bỏ qua phần tử đầu hoặc cuối.
- Đổi break thành continue hoặc ngược lại.

Ví dụ:

~~~javascript
for (let i = 0; i < items.length; i++) {
  process(items[i]);
}
~~~

Mutant:

~~~javascript
for (let i = 0; i <= items.length; i++) {
  process(items[i]);
}
~~~

Test cần danh sách rỗng, một phần tử và nhiều phần tử, đồng thời xác minh không truy cập chỉ số ngoài phạm vi và mỗi phần tử được xử lý đúng số lần.

### 3.9. Thay đổi câu lệnh và tác dụng phụ

Operator có thể xóa hoặc thay một câu lệnh:

- Bỏ cập nhật trạng thái.
- Bỏ ghi dữ liệu.
- Bỏ lời gọi kiểm tra quyền.
- Bỏ thao tác ghi audit.
- Bỏ phát sự kiện.
- Bỏ bước giải phóng reservation.

Ví dụ:

~~~javascript
await repository.save(enrollment);
await eventBus.publish("EnrollmentConfirmed", enrollment);
~~~

Mutant xóa lời gọi publish. Nếu test chỉ kiểm tra bản ghi đã lưu, mutant vẫn sống. Cần xác minh sự kiện được phát đúng nội dung và đúng số lần khi hợp đồng yêu cầu.

Không phải mọi câu lệnh đều nên được kiểm tra bằng mock expectation. Hãy xác minh tác dụng phụ ở ranh giới phù hợp và tập trung vào hành vi có ý nghĩa.

### 3.10. Thay đổi exception và xử lý lỗi

Operator có thể:

- Xóa câu lệnh throw.
- Thay loại exception.
- Bắt exception rộng hơn.
- Nuốt exception mà không ném lại.
- Bỏ cleanup trong finally.
- Thay lỗi thành kết quả thành công.

Ví dụ:

~~~javascript
try {
  await paymentGateway.charge(order);
} catch (error) {
  throw new PaymentFailed(error);
}
~~~

Mutant nuốt lỗi:

~~~javascript
try {
  await paymentGateway.charge(order);
} catch (error) {
  return { success: true };
}
~~~

Test cần mô phỏng cổng thanh toán thất bại và xác minh hệ thống không báo thành công, không xác nhận ghi danh và vẫn thực hiện cleanup hoặc bù trừ theo hợp đồng.

## 4. Ví dụ xuyên suốt: kiểm tra điều kiện ghi danh

Giả sử quy tắc ghi danh quy định:

- Tài khoản phải hoạt động.
- Vai trò phải là người học.
- Đăng ký phải đang mở.
- Khóa học phải còn chỗ.

Mã gốc:

~~~javascript
function canEnroll(user, course) {
  if (!user.active) return false;
  if (user.role !== "learner") return false;
  if (!course.registrationOpen) return false;
  if (course.remainingSeats <= 0) return false;
  return true;
}
~~~

### 4.1. Danh sách mutant đại diện

| Mutant | Thay đổi | Lỗi được mô phỏng |
|---|---|---|
| M-01 | Bỏ kiểm tra user.active | Tài khoản bị khóa vẫn được ghi danh |
| M-02 | Đổi role !== learner thành role === learner | Điều kiện vai trò bị đảo |
| M-03 | Bỏ kiểm tra registrationOpen | Khóa học đóng vẫn nhận ghi danh |
| M-04 | Đổi remainingSeats <= 0 thành < 0 | Chấp nhận khi hết chỗ |
| M-05a | Đổi return false thành return true tại nhánh tài khoản | Tài khoản bị khóa vẫn được cho phép |
| M-05b | Đổi return false thành return true tại nhánh vai trò | Vai trò không hợp lệ vẫn được cho phép |
| M-05c | Đổi return false thành return true tại nhánh đăng ký | Khóa học đã đóng vẫn được cho phép |
| M-05d | Đổi return false thành return true tại nhánh sức chứa | Khóa học hết chỗ vẫn được cho phép |
| M-06 | Đổi return true cuối hàm thành false | Người đủ điều kiện bị từ chối |

### 4.2. Dữ liệu để tiêu diệt mutant

| Test | Tài khoản | Vai trò | Đăng ký mở | Số chỗ | Kết quả mong đợi |
|---|---|---|---|---:|---|
| TC-01 | Hoạt động | Người học | Có | 1 | Cho phép |
| TC-02 | Bị khóa | Người học | Có | 1 | Từ chối |
| TC-03 | Hoạt động | Giảng viên | Có | 1 | Từ chối |
| TC-04 | Hoạt động | Người học | Không | 1 | Từ chối |
| TC-05 | Hoạt động | Người học | Có | 0 | Từ chối |
| TC-06 | Hoạt động | Người học | Có | 2 | Cho phép |

Các test cần thiết lập dữ liệu để thực sự tới điều kiện đang kiểm tra. Ví dụ TC-04 phải dùng tài khoản hoạt động và vai trò người học, nếu không hàm sẽ return sớm trước khi kiểm tra trạng thái đăng ký.

### 4.3. Ma trận mutant và test

| Mutant | Test tiêu diệt | Lý do |
|---|---|---|
| M-01: bỏ kiểm tra tài khoản | TC-02 | Tài khoản bị khóa vẫn được phép |
| M-02: đảo điều kiện vai trò | TC-03 | Vai trò giảng viên bị xem là hợp lệ |
| M-03: bỏ kiểm tra đăng ký mở | TC-04 | Khóa học đã đóng vẫn được phép |
| M-04: đổi <= thành < | TC-05 | Số chỗ bằng 0 vẫn được phép |
| M-05a: đảo nhánh tài khoản | TC-02 | Nhánh từ chối tài khoản bị đảo |
| M-05b: đảo nhánh vai trò | TC-03 | Nhánh từ chối vai trò bị đảo |
| M-05c: đảo nhánh đăng ký | TC-04 | Nhánh từ chối đăng ký bị đảo |
| M-05d: đảo nhánh sức chứa | TC-05 | Nhánh từ chối sức chứa bị đảo |
| M-06: đổi kết quả cuối | TC-01 hoặc TC-06 | Người đủ điều kiện bị từ chối |

Ma trận là minh họa cho các mutant cụ thể. Kết quả thực tế phụ thuộc vị trí operator được áp dụng và assertion trong test. Một test chỉ tiêu diệt mutant nếu nó đi qua vị trí bị thay đổi và quan sát được khác biệt.

### 4.4. Assertion cần có

Với TC-05, không chỉ kiểm tra canEnroll trả false nếu mục tiêu thực tế là dịch vụ ghi danh. Cần xác minh:

- Không tạo bản ghi ghi danh.
- Không giảm số chỗ thêm lần nữa.
- Không phát sự kiện EnrollmentConfirmed.
- Phản hồi nêu lý do hết chỗ theo hợp đồng.

Assertion này giúp tiêu diệt mutant ở lớp service hoặc tác dụng phụ nếu chúng được đưa vào phạm vi mutation.

## 5. Các trạng thái của mutant

Không phải mọi mutant đều có kết quả đơn giản là killed hoặc survived. Công cụ có thể báo nhiều trạng thái.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Killed | Một test phát hiện khác biệt và thất bại đúng nguyên nhân | Giữ bằng chứng test đã phát hiện |
| Survived | Test chạy mà không phát hiện khác biệt | Phân tích test, dữ liệu, assertion và khả năng tương đương |
| No coverage | Test không thực thi vị trí bị thay đổi | Bổ sung đường đi nếu vị trí thuộc phạm vi |
| Compile error | Mutant không biên dịch hoặc không thể tạo artifact | Kiểm tra operator và cấu trúc mã; thường không tính như mutant bị test tiêu diệt |
| Timeout | Thực thi vượt giới hạn | Xác định mutant gây vòng lặp hoặc timeout thật hay hạ tầng không ổn định |
| Equivalent | Không có đầu vào hợp lệ nào làm mutant khác hành vi theo hợp đồng | Ghi căn cứ và loại khỏi mẫu số nếu quy tắc báo cáo cho phép |
| Not run / skipped | Mutant không được chạy do cấu hình hoặc giới hạn | Không coi là killed; cần báo rõ |

Tên trạng thái có thể khác nhau giữa các công cụ. Hãy đọc quy tắc phân loại và mẫu số của công cụ đang dùng trước khi báo cáo.

### 5.1. Mutant tương đương

Mutant tương đương là phiên bản mã thay đổi nhưng không làm thay đổi hành vi quan sát được trong miền hợp lệ theo hợp đồng. Ví dụ, thay một biểu thức bằng biểu thức tương đương về logic có thể tạo ra mã khác nhưng kết quả không đổi.

Một mutant còn sống chưa chắc tương đương. Chỉ kết luận tương đương sau khi phân tích:

- Miền đầu vào hợp lệ.
- Điều kiện tiền đề.
- Tất cả đường đi có thể đạt tới.
- Kết quả và tác dụng phụ thuộc hợp đồng.
- Ngữ nghĩa của ngôn ngữ và runtime.

Nếu chưa đủ bằng chứng, giữ trạng thái chưa phân loại thay vì tùy tiện loại khỏi mẫu số.

### 5.2. Mutant không thể đạt tới

Một operator có thể tạo thay đổi ở đoạn mã không thể được thực thi trong cấu hình test hoặc trong mọi trạng thái hợp lệ. Trước tiên cần xác định:

- Mã có thật sự không thể đạt tới không?
- Test setup có thiếu tiền điều kiện không?
- Nhánh có chỉ xuất hiện trong cấu hình hoặc feature flag khác không?
- Mã có phải mã chết hoặc phần triển khai không còn dùng không?

Nếu mã thuộc phạm vi và có thể đạt tới trong môi trường được hỗ trợ, cần tạo test thích hợp. Nếu mã thực sự không thể đạt tới, ghi nhận lý do và xử lý theo quy trình quản lý mã.

## 6. Mutation score và cách đọc báo cáo

Mutation score thường biểu thị tỷ lệ mutant hợp lệ bị test tiêu diệt trong số mutant được tính.

\[
\text{Mutation Score} =
\frac{\text{Mutant bị tiêu diệt}}
{\text{Mutant được tính trong mẫu số}}
\times 100\%
\]

Một cách tính phổ biến loại mutant tương đương và mutant không hợp lệ khỏi mẫu số:

\[
\text{Mutation Score} =
\frac{K}{M - E - I}
\times 100\%
\]

Trong đó:

- K: số mutant bị tiêu diệt.
- M: tổng mutant được tạo.
- E: số mutant tương đương được xác nhận.
- I: số mutant không hợp lệ hoặc bị loại theo quy tắc đã công bố.

Các công cụ có thể định nghĩa mẫu số khác nhau. Cần báo cáo rõ trạng thái nào được tính, trạng thái nào bị loại và lý do.

### 6.1. Ví dụ tính score

Giả sử công cụ tạo 120 mutant:

- 78 mutant bị tiêu diệt.
- 30 mutant còn sống.
- 8 mutant được xác nhận tương đương.
- 4 mutant không hợp lệ do không biên dịch.

Nếu loại 8 mutant tương đương và 4 mutant không hợp lệ:

\[
\frac{78}{120 - 8 - 4} \times 100\% \approx 72.22\%
\]

Không được tự loại các mutant còn sống chỉ vì chúng làm score thấp. Mỗi mutant bị loại cần có lý do và bằng chứng.

### 6.2. Score cao không đồng nghĩa chất lượng tuyệt đối

Mutation score phụ thuộc:

- Operator và loại mutant mà công cụ tạo.
- Phạm vi mã được đo.
- Chất lượng và độ đa dạng của test.
- Chất lượng assertion.
- Cách loại mutant tương đương.
- Cấu hình, seed và phiên bản công cụ.

Một bộ test có score cao vẫn có thể bỏ sót lỗi nghiệp vụ mà operator không mô phỏng. Một bộ test có score thấp có thể đang đo một vùng mã mới hoặc có nhiều mutant tương đương chưa được phân loại.

### 6.3. Đọc chi tiết thay vì chỉ nhìn một con số

Báo cáo nên có:

- Số mutant theo từng operator.
- Số killed, survived, no coverage, compile error, timeout và equivalent.
- Vị trí mã bị thay đổi.
- Test nào tiêu diệt mutant.
- Thời gian chạy và mutant chưa chạy.
- Phạm vi mã và bộ test được sử dụng.
- Quy tắc tính mẫu số.

Thông tin theo operator giúp phát hiện vùng thiếu test. Ví dụ, score thấp chủ yếu ở toán tử biên có thể chỉ ra thiếu dữ liệu tại ngưỡng; score thấp ở xóa lời gọi có thể cho thấy thiếu assertion về tác dụng phụ.

## 7. Phân tích mutant còn sống

Khi một mutant còn sống, không nên lập tức thêm assertion vào test gần nhất. Trước tiên cần hiểu vì sao thay đổi không được phát hiện.

### 7.1. Thiếu đường đi

Test không đi qua câu lệnh hoặc nhánh đã bị thay đổi.

**Cách xử lý:** thiết kế test kích hoạt điều kiện tiền đề và đi tới vị trí đó. Nếu vị trí không thể đạt tới trong miền hợp lệ, kiểm tra mã chết hoặc phạm vi cấu hình.

### 7.2. Dữ liệu không phân biệt được mã gốc và mutant

Ví dụ, operator thay phép nhân bằng phép cộng nhưng test chỉ dùng 1 và 1. Cả hai biểu thức cho cùng kết quả.

**Cách xử lý:** chọn dữ liệu mà hai cách tính cho kết quả khác nhau; ưu tiên giá trị biên và trường hợp đại diện.

### 7.3. Assertion quá yếu

Test gọi hàm nhưng chỉ xác minh không có exception, hoặc chỉ kiểm tra HTTP status mà không kiểm tra trạng thái dữ liệu.

**Cách xử lý:** xác định quy tắc nghiệp vụ bị ảnh hưởng và bổ sung assertion vào kết quả, trạng thái hoặc tác dụng phụ.

### 7.4. Oracle sai hoặc dùng chung logic

Test và sản phẩm có thể cùng dùng một helper hoặc cùng tính expected bằng thuật toán đang được kiểm tra.

**Cách xử lý:** lấy kỳ vọng từ hợp đồng, bất biến, ví dụ chuẩn hoặc mô hình tham chiếu độc lập.

### 7.5. Mutant tương đương hoặc không liên quan

Thay đổi có thể không tạo khác biệt trong miền đầu vào hợp lệ hoặc không ảnh hưởng hành vi thuộc phạm vi.

**Cách xử lý:** chứng minh tính tương đương hoặc lý do loại trừ; không viết test vô nghĩa chỉ để tiêu diệt mutant.

### 7.6. Test flaky hoặc môi trường không ổn định

Mutant có thể làm thay đổi thời gian, thứ tự sự kiện hoặc concurrency. Test thất bại ngẫu nhiên không chứng minh được khác biệt một cách đáng tin cậy.

**Cách xử lý:** cô lập trạng thái, kiểm soát clock, seed và đồng bộ; chạy lại để xác định tính tái lập; tránh coi timeout do hạ tầng là kill hợp lệ.

## 8. Từ mutant đến test case có chất lượng

Mỗi mutant có thể được xem như một giả thuyết lỗi. Test cần được thiết kế để phân biệt hành vi gốc với hành vi mutant.

Một test case hữu ích có:

| Trường | Nội dung |
|---|---|
| Test ID | Mã định danh |
| Quy tắc nguồn | Yêu cầu hoặc bất biến liên quan |
| Mutant ID | Operator và vị trí mã |
| Tiền điều kiện | Trạng thái và dữ liệu cần thiết |
| Đầu vào | Giá trị phân biệt mã gốc và mutant |
| Thực hiện | Gọi chức năng hoặc thao tác |
| Oracle | Kết quả đúng theo hợp đồng |
| Assertion | Điều quan sát được để phát hiện sai khác |
| Kết quả | PASS trên mã gốc; KILL trên mutant |
| Bằng chứng | Log, response, trạng thái dữ liệu hoặc event |

Không nên viết assertion phụ thuộc chi tiết cài đặt nếu hợp đồng không yêu cầu. Ví dụ, test cần chứng minh một sự kiện nghiệp vụ được phát; không nhất thiết phải kiểm tra hàm nội bộ cụ thể nào đã gọi event bus.

## 9. Chọn mutation operator theo loại rủi ro

Không phải mọi operator đều có giá trị như nhau cho mọi module. Hãy chọn theo ngôn ngữ, cấu trúc mã và lỗi có hậu quả.

| Vùng chức năng | Operator nên chú ý | Rủi ro được mô phỏng |
|---|---|---|
| Tính giá, thuế, phí | Toán tử số học, hằng số, làm tròn | Sai tiền, sai số lượng |
| Quyền truy cập | Logic, phủ định, xóa điều kiện | Cho phép truy cập trái quyền |
| Giới hạn và ngưỡng | Toán tử quan hệ, chỉ số | Vượt giới hạn hoặc từ chối sai tại biên |
| Trạng thái nghiệp vụ | Thay hằng số, xóa nhánh, thay return | Chuyển trạng thái sai |
| Tải tệp và dữ liệu | Điều kiện kích thước, xóa validation, thay biến | Chấp nhận dữ liệu không hợp lệ |
| Tích hợp và sự kiện | Xóa lời gọi, nuốt exception | Thiếu tác dụng phụ hoặc mất lỗi |
| Vòng lặp và tập hợp | Giới hạn vòng lặp, index, xóa phần tử | Bỏ sót hoặc lặp phần tử |
| Cleanup và transaction | Xóa close, rollback hoặc finally | Rò rỉ tài nguyên, dữ liệu dở dang |

### 9.1. Ưu tiên theo tác động

Ưu tiên operator có thể mô phỏng lỗi gây:

- Truy cập trái phép.
- Thu tiền sai hoặc tạo giao dịch trùng.
- Vượt sức chứa hoặc làm mất dữ liệu.
- Xác nhận thao tác khi điều kiện chưa đủ.
- Bỏ qua kiểm tra đầu vào.
- Không rollback hoặc không cleanup sau lỗi.
- Mất sự kiện cần thiết cho các dịch vụ phụ thuộc.

Một operator có thể tạo nhiều mutant không quan trọng. Hãy ưu tiên vùng mã có ý nghĩa nghiệp vụ và rủi ro thực tế thay vì chạy mọi biến thể chỉ để tăng số lượng.

## 10. Quy trình thực hiện mutation testing

Một quy trình thực hành:

1. **Chọn phạm vi.** Xác định module, lớp hoặc hàm cần đánh giá và yêu cầu liên quan.
2. **Chọn test suite nền.** Chạy test trên mã gốc, xác nhận trạng thái sạch và ổn định.
3. **Chọn operator.** Chọn loại thay đổi phù hợp ngôn ngữ và rủi ro.
4. **Tạo mutant.** Công cụ tạo phiên bản mã riêng cho từng thay đổi.
5. **Biên dịch hoặc chuẩn bị thực thi.** Phân loại mutant không hợp lệ nếu không thể tạo artifact.
6. **Chạy test.** Dùng cùng bộ test và cấu hình so sánh được.
7. **Phân loại kết quả.** Killed, survived, no coverage, timeout, compile error hoặc trạng thái tương đương.
8. **Điều tra mutant còn sống.** Tìm thiếu đường đi, dữ liệu, assertion hoặc oracle.
9. **Bổ sung test có mục tiêu.** Chỉ thêm test khi có quy tắc hoặc hành vi cần chứng minh.
10. **Chạy lại.** Xác nhận test mới tiêu diệt mutant và vẫn PASS trên mã gốc.
11. **Lưu bằng chứng.** Ghi operator, vị trí, test tiêu diệt, lý do loại và phiên bản.
12. **Rà soát score và rủi ro còn lại.** Không dùng score làm tiêu chí duy nhất để chấp nhận phát hành.

### 10.1. Kiểm tra test suite trên mã gốc trước

Nếu test suite đang đỏ trên mã gốc, kết quả mutation khó diễn giải. Trước khi chạy:

- Xác nhận test suite PASS theo cấu hình chuẩn.
- Kiểm tra test flaky.
- Xác minh fixture và dữ liệu được reset.
- Xác nhận test không phụ thuộc thứ tự ngoài chủ đích.
- Ghi phiên bản mã, dependency và cấu hình.

### 10.2. Chạy mutation theo phạm vi nhỏ trước

Mutation testing có thể tốn thời gian vì mỗi mutant có thể cần chạy lại nhiều test. Có thể bắt đầu ở một module hoặc thay đổi mới, sau đó mở rộng khi cần.

Một số cách giảm chi phí:

- Chỉ chạy test liên quan đến vùng mã bị thay đổi nếu công cụ hỗ trợ an toàn.
- Ưu tiên operator rủi ro cao.
- Chạy song song trong giới hạn tài nguyên.
- Dừng sớm khi mutant đã bị tiêu diệt.
- Lưu kết quả để không chạy lại các mutant không thay đổi.
- Chạy full mutation định kỳ thay vì trên mọi lần commit nếu chi phí lớn.

Không được tối ưu tốc độ bằng cách bỏ qua test cần thiết hoặc làm thay đổi điều kiện đánh giá giữa mã gốc và mutant.

## 11. First-order và higher-order mutants

**First-order mutant** chứa một thay đổi duy nhất. Đây là dạng dễ phân tích và thường được dùng làm nền tảng cho mutation testing.

**Higher-order mutant** chứa nhiều thay đổi cùng lúc. Ví dụ, vừa đổi toán tử so sánh vừa xóa một điều kiện.

Higher-order mutant có thể mô phỏng lỗi kết hợp nhưng khó diễn giải:

- Hai thay đổi có thể triệt tiêu tác động của nhau.
- Một thay đổi có thể làm thay đổi đường đi khiến thay đổi kia không được thực thi.
- Mutant có thể khó tiêu diệt hơn dù từng thay đổi riêng lẻ dễ phát hiện.
- Phản ví dụ khó chỉ ra nguyên nhân cụ thể.

Nên bắt đầu với first-order mutant để tìm khoảng trống rõ ràng. Chỉ dùng higher-order khi có lý do, chẳng hạn muốn mô phỏng một nhóm lỗi phối hợp đã từng xảy ra.

## 12. Phân biệt mutation testing với kỹ thuật khác

| Kỹ thuật | Cách tạo tình huống | Mục tiêu chính |
|---|---|---|
| Mutation testing | Thay đổi mã nguồn có chủ đích theo operator | Đánh giá test có phát hiện lỗi mã giả lập không |
| Fault injection | Gây lỗi ở môi trường hoặc ranh giới như mạng, DB, timeout | Đánh giá khả năng chịu lỗi và phục hồi |
| Fuzz testing | Sinh đầu vào đa dạng, thường có nhiều dữ liệu bất thường | Tìm crash, lỗi phân tích và hành vi không mong đợi |
| Property-based testing | Sinh dữ liệu và kiểm tra thuộc tính | Kiểm tra quy tắc trên nhiều đầu vào |
| Code coverage | Đo câu lệnh, nhánh hoặc điều kiện đã chạy | Đo phạm vi thực thi |
| Review mã | Con người đọc và phân tích mã | Phát hiện lỗi logic, thiết kế và bảo trì |

Các kỹ thuật có thể bổ sung cho nhau. Ví dụ, mutation testing có thể cho thấy test chưa phát hiện lỗi khi bỏ một lời gọi cleanup; fault injection kiểm tra cleanup khi kết nối thực sự bị lỗi; coverage xác nhận nhánh finally đã được thực thi.

## 13. Giới hạn và cách dùng mutation testing có trách nhiệm

Mutation testing là một phép đánh giá dựa trên mô hình lỗi. Nếu operator không mô phỏng được nhóm lỗi quan trọng, score có thể cao nhưng rủi ro vẫn còn.

Các giới hạn:

- Không thể liệt kê mọi lỗi có thể xảy ra trong phần mềm.
- Operator có thể tạo mutant không hợp lệ hoặc tương đương.
- Một số thay đổi chỉ khác hành vi trong điều kiện hiếm.
- Bộ test lớn có thể làm thời gian chạy và chi phí bảo trì tăng.
- Assertion có thể bị viết quá chặt để giết mutant nhưng không phản ánh hợp đồng.
- Mutant có thể bị giết bởi lỗi test setup hoặc môi trường thay vì lỗi được mô phỏng.

### 13.1. Không chạy theo 100%

Mục tiêu không phải tiêu diệt mọi mutant bằng mọi giá. Một số mutant tương đương; một số không thuộc miền hợp lệ; một số mô phỏng hành vi không có ý nghĩa nghiệp vụ.

Khi mutant sống sót:

- Nếu nó mô phỏng lỗi quan trọng, bổ sung test.
- Nếu nó tương đương, ghi bằng chứng và phân loại.
- Nếu nó không thể đạt tới, kiểm tra phạm vi và mã.
- Nếu operator tạo mã không hợp lệ, cấu hình hoặc loại operator.
- Nếu chưa rõ, giữ trạng thái cần điều tra.

### 13.2. Tránh test phụ thuộc implementation detail

Một test chỉ kiểm tra số lần gọi một hàm nội bộ có thể giết mutant xóa lời gọi đó, nhưng nếu hợp đồng không yêu cầu cách triển khai ấy thì test có thể khóa chặt cấu trúc mã.

Hãy ưu tiên quan sát:

- Kết quả nghiệp vụ.
- Trạng thái dữ liệu.
- Sự kiện hoặc tác dụng phụ theo hợp đồng.
- Quyền truy cập.
- Tài nguyên được giải phóng.
- Exception và mã lỗi ổn định.

Chỉ kiểm tra lời gọi nội bộ khi nó là ranh giới có ý nghĩa hoặc cách gọi đó chính là một phần hợp đồng cần bảo vệ.

## 14. Ví dụ phân tích mutant còn sống

Giả sử mutant M-04 đổi điều kiện số chỗ từ nhỏ hơn hoặc bằng 0 thành nhỏ hơn 0, nhưng vẫn sống.

Quy trình điều tra:

1. Mở báo cáo để xác định vị trí mã bị thay.
2. Kiểm tra test nào thực thi hàm canEnroll.
3. Xem dữ liệu test có remainingSeats bằng 0 không.
4. Nếu không có, bổ sung trường hợp đúng 0 vì đây là giá trị biên.
5. Nếu đã có, kiểm tra test có thực sự gọi đúng phiên bản mutant không.
6. Kiểm tra assertion có xác minh kết quả từ chối không.
7. Chạy lại mã gốc và mutant.
8. Xác nhận mã gốc PASS, mutant FAIL.
9. Lưu test và liên kết với quy tắc sức chứa.

Nếu mã gốc và mutant đều PASS, có thể test không đi qua điều kiện hoặc test đang dùng fixture khác với dự kiến. Nếu cả hai đều FAIL, test suite nền hoặc dữ liệu thiết lập có vấn đề; không được tính là mutant đã bị tiêu diệt hợp lệ.

## 15. Truy vết operator, mutant và test

Một bảng truy vết giúp giải thích vì sao mutant được tạo và test nào chứng minh quy tắc.

| Trường | Nội dung |
|---|---|
| Operator ID | Loại thay đổi |
| Mutant ID | Định danh phiên bản mã thay đổi |
| File/vị trí | Module, file, dòng hoặc biểu thức |
| Quy tắc nguồn | Yêu cầu, bất biến hoặc điều kiện nghiệp vụ |
| Hành vi sai mô phỏng | Mô tả lỗi nếu mutant được triển khai |
| Test tiêu diệt | Test ID hoặc trạng thái còn sống |
| Assertion | Bằng chứng quan sát sự khác biệt |
| Trạng thái mutant | Killed, survived, equivalent, invalid, timeout... |
| Lý do loại trừ | Căn cứ nếu không tính mẫu số |
| Phiên bản | Commit, cấu hình công cụ và thời điểm chạy |

Khi yêu cầu thay đổi, xem xét lại các operator và mutant có liên quan. Một mutant từng được xem là tương đương có thể không còn tương đương khi miền dữ liệu hoặc hợp đồng mở rộng.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Cho rằng coverage cao đồng nghĩa test mạnh | Test có thể chạy mã nhưng không phát hiện thay đổi sai | Dùng mutation testing để kiểm tra sức phát hiện |
| Dùng dữ liệu không phân biệt mã gốc và mutant | Mutant sống dù operator có lỗi rõ | Chọn dữ liệu ở biên hoặc làm kết quả khác nhau |
| Coi mọi mutant còn sống là test yếu | Có thể là mutant tương đương hoặc không thể đạt tới | Phân tích từng mutant |
| Coi compile error là killed | Score bị thổi phồng | Phân loại invalid riêng theo quy tắc |
| Loại mutant sống sót không có bằng chứng | Mẫu số và score mất tin cậy | Ghi lý do và bằng chứng loại trừ |
| Chỉ nhìn mutation score tổng | Không biết nhóm operator nào còn yếu | Phân tích theo loại operator và vị trí mã |
| Viết assertion để kiểm tra cấu trúc nội bộ | Test dễ gãy khi refactor | Kiểm tra hành vi và hợp đồng |
| Chạy mutant khi mã gốc đang lỗi | Kết quả khó diễn giải | Xác nhận test suite nền PASS |
| Bỏ qua test flaky | Kết quả killed/survived không ổn định | Cô lập trạng thái và điều tra tính tái lập |
| Chạy mọi operator không theo rủi ro | Tốn chi phí nhưng ít giá trị | Ưu tiên operator theo hậu quả và lịch sử lỗi |

## 17. Checklist thiết kế và rà soát mutation testing

- [ ] Phạm vi mã và yêu cầu liên quan đã được xác định.
- [ ] Test suite gốc PASS và có thể tái lập.
- [ ] Operator phù hợp với ngôn ngữ và loại rủi ro.
- [ ] Mỗi mutant mô phỏng một thay đổi có thể giải thích.
- [ ] Test có dữ liệu phân biệt mã gốc và mutant.
- [ ] Assertion kiểm tra hành vi theo hợp đồng.
- [ ] Mutant killed có bằng chứng test thất bại đúng nguyên nhân.
- [ ] Mutant survived được phân tích về đường đi, dữ liệu và assertion.
- [ ] Mutant tương đương có căn cứ rõ ràng.
- [ ] Compile error, timeout và skipped được phân loại riêng.
- [ ] Mutation score nêu rõ mẫu số và quy tắc loại trừ.
- [ ] Báo cáo có phân tích theo operator và vị trí mã.
- [ ] Test mới PASS trên mã gốc và KILL mutant mục tiêu.
- [ ] Không thêm assertion chỉ để khóa implementation detail.
- [ ] Kết quả, seed, phiên bản và cấu hình được lưu.
- [ ] Rủi ro còn lại được ghi nhận thay vì chỉ dựa vào score.

## Kết luận

Mutation operator tạo ra các thay đổi mã có chủ đích để mô phỏng lỗi như sai toán tử, sai ngưỡng, thiếu điều kiện, thay hằng số, bỏ câu lệnh hoặc xử lý exception không đúng. Mutant bị tiêu diệt khi test phát hiện được hành vi sai; mutant còn sống cần được điều tra để phân biệt thiếu test với mutant tương đương, không thể đạt tới hoặc lỗi thiết lập. Mutation score chỉ có ý nghĩa khi mẫu số và các trường hợp loại trừ được công bố rõ. Hãy chọn operator theo rủi ro, thiết kế dữ liệu phân biệt, kiểm tra assertion theo hợp đồng và lưu truy vết. Cách làm này giúp đánh giá sức phát hiện lỗi của bộ test thay vì chỉ đếm số dòng mã đã chạy.
