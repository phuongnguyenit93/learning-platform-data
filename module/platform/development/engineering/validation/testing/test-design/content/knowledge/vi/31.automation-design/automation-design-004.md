# Tham số hóa test mà vẫn giữ tên và kết quả dễ hiểu

Tham số hóa test (parameterized testing) cho phép chạy cùng một cấu trúc kiểm thử với nhiều bộ dữ liệu khác nhau. Cách làm này hữu ích khi một quy tắc nghiệp vụ cần được xác minh trên nhiều giá trị: số lượng bằng 0, số lượng ở biên, vai trò hợp lệ, trạng thái không hợp lệ, mã lỗi hoặc tổ hợp điều kiện. Thay vì sao chép nhiều test gần giống nhau, nhóm có thể định nghĩa dữ liệu thành các trường hợp và dùng một test chung để thực thi.

Tuy nhiên, gom dữ liệu vào một bảng không tự động làm test dễ hiểu. Nếu báo cáo chỉ hiển thị “test case 17 failed”, nếu tên test là “should work”, hoặc nếu dữ liệu được mô tả bằng các cột như a, b, expected, người đọc vẫn phải mở code để hiểu tình huống. Một bộ test được tham số hóa tốt cần giữ được mối liên hệ giữa **trường hợp nghiệp vụ, đầu vào, kết quả mong đợi, tên test và bằng chứng khi thất bại**.

Mục tiêu của bài học là thiết kế tham số hóa sao cho giảm lặp code nhưng không làm mất ý nghĩa của từng test case. Mỗi hàng dữ liệu cần có lý do tồn tại, tên có thể đọc trong báo cáo, đầu vào và kỳ vọng rõ ràng, đồng thời truy vết được đến quy tắc nguồn. Bài học cũng hướng dẫn chọn tập dữ liệu, tránh tổ hợp bùng nổ, xử lý dữ liệu bất thường, và cân bằng giữa test dùng chung với test có tên riêng cho hành vi đặc biệt.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích khi nào nên dùng parameterized test và khi nào nên viết test riêng.
- Thiết kế cấu trúc dữ liệu test có tên, ID, mục đích, đầu vào và kết quả mong đợi.
- Đặt tên từng trường hợp để báo cáo thất bại tự giải thích.
- Truy vết mỗi trường hợp đến yêu cầu, quy tắc hoặc rủi ro.
- Dùng data table, data provider hoặc test case object phù hợp với framework.
- Chọn dữ liệu đại diện cho lớp tương đương, giá trị biên và điều kiện nghiệp vụ.
- Tránh sao chép dữ liệu, assertion mơ hồ và tên test chỉ có số thứ tự.
- Phân biệt test độc lập với test phụ thuộc trạng thái hoặc thứ tự chạy.
- Kiểm soát số lượng tổ hợp bằng phân tích rủi ro và pairwise testing.
- Tổ chức dữ liệu dùng chung mà vẫn giữ ý nghĩa của từng trường hợp.
- Thiết kế thông báo lỗi và báo cáo dễ điều tra.
- Duy trì bộ dữ liệu khi hợp đồng hoặc quy tắc nghiệp vụ thay đổi.

## 1. Parameterized test là gì?

Parameterized test là một test được định nghĩa một lần nhưng chạy nhiều lần với các bộ tham số khác nhau. Mỗi bộ tham số đại diện cho một trường hợp kiểm thử.

Ví dụ, quy tắc tính phí khóa học có thể cần kiểm tra:

- Khóa học miễn phí.
- Khóa học có phí thông thường.
- Khóa học có giảm giá.
- Mức giảm giá bằng 0.
- Mức giảm giá bằng toàn bộ giá gốc.
- Giá trị giảm giá vượt quá giá gốc.

Nếu tất cả trường hợp đều gọi cùng một hàm và có cấu trúc assertion tương tự, parameterized test giúp tránh lặp lại phần thiết lập và thực thi.

### 1.1. Ví dụ không tham số hóa

~~~typescript
it("returns zero for a free course", () => {
  expect(calculatePrice(0, 0)).toBe(0);
});

it("returns the original price without discount", () => {
  expect(calculatePrice(100, 0)).toBe(100);
});

it("subtracts a discount", () => {
  expect(calculatePrice(100, 20)).toBe(80);
});
~~~

Các test này dễ đọc, nhưng phần gọi hàm và assertion lặp lại.

### 1.2. Cùng các trường hợp dưới dạng bảng

~~~typescript
it.each([
  { name: "free course", price: 0, discount: 0, expected: 0 },
  { name: "no discount", price: 100, discount: 0, expected: 100 },
  { name: "regular discount", price: 100, discount: 20, expected: 80 }
])("calculates price for $name", ({ price, discount, expected }) => {
  expect(calculatePrice(price, discount)).toBe(expected);
});
~~~

Test được viết một lần nhưng chạy ba trường hợp. Tên từng lần chạy có chứa tình huống, giúp báo cáo dễ đọc hơn.

### 1.3. Mỗi hàng vẫn là một test case

Một hàng dữ liệu không phải chỉ là một giá trị phụ cho test. Nó đại diện cho một trường hợp có:

- Mục tiêu hoặc quy tắc cần xác minh.
- Tiền điều kiện.
- Đầu vào.
- Hành động.
- Kết quả mong đợi.
- Tên hoặc mã định danh.
- Bằng chứng khi thất bại.

Nếu hai hàng có mục đích khác nhau, tên và mô tả cần phản ánh được khác biệt đó. Không nên chỉ đặt tên case 1, case 2 rồi bắt người đọc tra bảng để biết ý nghĩa.

## 2. Khi nào nên tham số hóa?

Parameterized test phù hợp khi các trường hợp chia sẻ cùng một hành vi cần kiểm tra và chỉ khác nhau ở dữ liệu hoặc kết quả.

Nên cân nhắc tham số hóa khi:

- Cùng một hàm được kiểm tra với nhiều giá trị đầu vào.
- Nhiều lớp tương đương có cùng cấu trúc thực thi.
- Cùng một quy tắc biên cần kiểm tra nhiều điểm.
- Nhiều mã lỗi được ánh xạ theo cùng một quy tắc.
- Nhiều vai trò cần xác minh cùng một chính sách truy cập.
- Nhiều trạng thái cần kiểm tra cùng một phép chuyển trạng thái.
- Có một tập ví dụ chuẩn cần chạy trên nhiều phiên bản hoặc implementation.

### 2.1. Dấu hiệu không nên tham số hóa

Hãy viết test riêng khi:

- Mỗi trường hợp có quy trình thiết lập rất khác nhau.
- Các assertion khác nhau về bản chất.
- Một trường hợp cần nhiều bước hoặc nhiều dependency riêng.
- Tên chung khiến báo cáo che khuất ý nghĩa.
- Một trường hợp có rủi ro cao cần mô tả, bằng chứng và chẩn đoán riêng.
- Logic test bắt đầu chứa nhiều nhánh theo loại case.

Nếu test dùng chung có dạng:

~~~typescript
if (caseType === "timeout") {
  // setup timeout
} else if (caseType === "permission") {
  // setup user permission
} else if (caseType === "payment") {
  // setup payment provider
}
~~~

và mỗi nhánh có assertion khác nhau, có thể cấu trúc này đã gom các bài kiểm thử không cùng mục tiêu. Hãy tách test hoặc tách các nhóm tham số theo hành vi.

### 2.2. Không tham số hóa chỉ để giảm số dòng

Số dòng code ít hơn không đồng nghĩa chất lượng tốt hơn. Một test riêng có tên rõ ràng đôi khi dễ đọc và điều tra hơn một bảng dữ liệu lớn. Tiêu chí chọn là tính nhất quán của hành vi và khả năng hiểu kết quả.

## 3. Cấu trúc một test case có thể đọc được

Một trường hợp tham số hóa nên mang đủ ngữ cảnh để người đọc hiểu nó đang chứng minh điều gì.

| Trường | Mục đích | Ví dụ |
|---|---|---|
| id | Định danh ổn định | ENR-BOUND-003 |
| name | Tên ngắn xuất hiện trong báo cáo | rejects enrollment when no seats remain |
| requirement | Quy tắc hoặc yêu cầu nguồn | ENR-RULE-04 |
| purpose | Lý do chọn trường hợp | Kiểm tra biên số chỗ bằng 0 |
| arrange | Tiền điều kiện hoặc dữ liệu nền | Khóa học đang mở, còn 0 chỗ |
| input | Đầu vào của hành động | Người học learner-17 |
| expected | Kết quả mong đợi | Từ chối với COURSE_FULL |
| assertions | Các quan sát cần kiểm tra | Không tạo enrollment, không phát event |
| tags | Phân loại hoặc lọc | boundary, enrollment |

Không phải framework nào cũng yêu cầu toàn bộ trường này. Đây là mô hình thiết kế; hãy chọn các trường có ích cho báo cáo, truy vết và bảo trì.

### 3.1. ID và tên có vai trò khác nhau

- ID ổn định để liên kết với yêu cầu, báo cáo, defect hoặc test management.
- Tên diễn đạt tình huống cho con người.

Không dùng tên làm ID nếu tên có thể thay đổi theo cách biên tập. Cũng không dùng ID làm tên hiển thị duy nhất vì mã như TC-017 không giải thích hành vi.

### 3.2. Tên cần mô tả điều kiện và kết quả

Một mẫu tên dễ đọc:

~~~text
<action> when <condition> -> <expected outcome>
~~~

Ví dụ:

- allows enrollment when the course is open and seats remain
- rejects enrollment when the course is full
- rejects inactive learner even when seats remain
- returns validation error when discount exceeds course price

Tên không cần kể lại toàn bộ đầu vào. Hãy đưa vào điều kiện làm cho trường hợp khác biệt.

### 3.3. Tránh tên không có ý nghĩa

Các tên sau không đủ tốt:

- works correctly
- valid input
- invalid case
- test 1
- scenario A
- should return expected

Khi test thất bại, các tên này không cho biết điều kiện nào đã gây lỗi.

## 4. Thiết kế bảng dữ liệu rõ nghĩa

Một bảng dữ liệu tốt giúp người đọc hiểu từng trường hợp mà không phải lần theo vị trí cột hoặc đoán quy ước.

### 4.1. Dùng tên cột có ngữ nghĩa

Không nên:

~~~typescript
[
  [100, 20, 80],
  [0, 0, 0],
  [100, 100, 0]
]
~~~

Người đọc phải nhớ số đầu là giá, số thứ hai là giảm giá và số cuối là kết quả.

Nên:

~~~typescript
[
  {
    name: "regular discount",
    originalPrice: 100,
    discountAmount: 20,
    expectedPrice: 80
  },
  {
    name: "free course",
    originalPrice: 0,
    discountAmount: 0,
    expectedPrice: 0
  },
  {
    name: "full discount",
    originalPrice: 100,
    discountAmount: 100,
    expectedPrice: 0
  }
]
~~~

### 4.2. Đặt tên rõ cho dữ liệu đặc biệt

Nếu một giá trị được chọn vì nó nằm đúng biên, hãy nói rõ:

- exactly at minimum quantity
- one below allowed age
- maximum supported file size
- empty search phrase
- unknown role

Tên này giúp phân biệt giá trị được chọn ngẫu nhiên với giá trị được chọn có chủ đích.

### 4.3. Không nhồi nhiều ý nghĩa vào một cột

Tránh cột input chứa chuỗi tự do kiểu:

~~~text
user active learner course open 0 seats
~~~

Nếu test cần các thuộc tính riêng, mô hình hóa thành object có cấu trúc. Chuỗi mô tả có thể dùng cho name hoặc purpose, còn dữ liệu thực cần có kiểu và trường rõ.

### 4.4. Dùng kiểu dữ liệu phù hợp

- Số lượng dùng integer nếu nghiệp vụ không chấp nhận phần lẻ.
- Tiền dùng kiểu decimal hoặc đơn vị nhỏ nhất theo hợp đồng.
- Ngày giờ dùng kiểu có timezone hoặc giá trị chuẩn hóa.
- Trạng thái dùng enum hoặc union type.
- Giá trị thiếu, null và rỗng cần được phân biệt.

Không dùng một chuỗi "null" để đại diện cho cả null, thiếu trường và chuỗi rỗng.

## 5. Đặt tên test động

Nhiều framework cho phép tạo tên test từ dữ liệu tham số. Tên cần chứa phần khác biệt có ý nghĩa nhưng không nên quá dài.

### 5.1. Mẫu tên

~~~typescript
it.each(cases)(
  "$id: $name",
  ({ input, expected }) => {
    expect(validate(input)).toEqual(expected);
  }
);
~~~

Báo cáo có thể hiển thị:

~~~text
ENR-BOUND-003: rejects enrollment when no seats remain
ENR-ROLE-002: rejects instructor account from learner enrollment
ENR-STATE-004: rejects enrollment when registration is closed
~~~

### 5.2. Tên không nên phụ thuộc thứ tự hàng

Nếu tên là case 1, khi chèn thêm một hàng ở đầu bảng, mọi số thứ tự thay đổi. Báo cáo lịch sử và liên kết defect có thể trở nên khó hiểu.

Dùng ID hoặc tên mô tả ổn định. Nếu framework tự thêm index, hãy bổ sung ID rõ ràng vào display name.

### 5.3. Tránh tên quá dài hoặc chứa dữ liệu nhạy cảm

Không đưa toàn bộ payload, email thật, token, số tài khoản hoặc dữ liệu cá nhân vào tên test. Tên nên mô tả lớp tình huống, còn dữ liệu chi tiết ở fixture hoặc báo cáo đã kiểm soát quyền.

### 5.4. Tránh tên trùng

Hai case có tên giống nhau có thể làm báo cáo khó xác định lần chạy nào thất bại. Mỗi case cần tên hiển thị duy nhất trong phạm vi suite hoặc có ID đi kèm.

## 6. Ví dụ tham số hóa theo quy tắc ghi danh

Giả sử dịch vụ ghi danh phải thỏa:

- Tài khoản hoạt động.
- Vai trò là người học.
- Đăng ký khóa học đang mở.
- Khóa học còn chỗ.

Hàm kiểm tra:

~~~typescript
type Learner = {
  active: boolean;
  role: "learner" | "instructor" | "admin";
};

type Course = {
  registrationOpen: boolean;
  remainingSeats: number;
};

function canEnroll(user: Learner, course: Course): boolean {
  return user.active
    && user.role === "learner"
    && course.registrationOpen
    && course.remainingSeats > 0;
}
~~~

### 6.1. Bảng test

~~~typescript
const enrollmentCases = [
  {
    id: "ENR-001",
    name: "allows active learner when registration is open and seats remain",
    user: { active: true, role: "learner" },
    course: { registrationOpen: true, remainingSeats: 1 },
    expected: true
  },
  {
    id: "ENR-002",
    name: "rejects inactive learner",
    user: { active: false, role: "learner" },
    course: { registrationOpen: true, remainingSeats: 1 },
    expected: false
  },
  {
    id: "ENR-003",
    name: "rejects instructor account",
    user: { active: true, role: "instructor" },
    course: { registrationOpen: true, remainingSeats: 1 },
    expected: false
  },
  {
    id: "ENR-004",
    name: "rejects when registration is closed",
    user: { active: true, role: "learner" },
    course: { registrationOpen: false, remainingSeats: 1 },
    expected: false
  },
  {
    id: "ENR-005",
    name: "rejects when no seats remain",
    user: { active: true, role: "learner" },
    course: { registrationOpen: true, remainingSeats: 0 },
    expected: false
  }
];
~~~

### 6.2. Test thực thi

~~~typescript
it.each(enrollmentCases)(
  "$id: $name",
  ({ user, course, expected }) => {
    expect(canEnroll(user, course)).toBe(expected);
  }
);
~~~

Mỗi case được báo cáo riêng. Khi ENR-005 thất bại, tên cho biết ngay quy tắc về số chỗ bằng 0 đang gặp vấn đề.

### 6.3. Không gộp các assertion khác mục tiêu

Hàm trên chỉ trả Boolean, nên một assertion là phù hợp. Nếu kiểm thử service thật, các trường hợp có thể cần kiểm tra khác nhau:

- Không gọi PaymentGateway khi tài khoản không hoạt động.
- Không tạo Enrollment khi khóa học đóng.
- Không phát EnrollmentConfirmed khi hết chỗ.

Nếu các assertion đó có cấu trúc giống nhau, có thể thêm trường expectedEffects. Nếu mỗi tình huống cần quy trình khác nhau, tách test để tên và bằng chứng rõ ràng.

## 7. Kết hợp phân lớp tương đương và giá trị biên

Parameterized test là cách biểu diễn dữ liệu; nó không tự quyết định dữ liệu nào cần có. Tập dữ liệu phải đến từ kỹ thuật thiết kế test.

### 7.1. Phân lớp tương đương

Với số chỗ còn lại:

- Lớp hợp lệ: số nguyên lớn hơn 0.
- Lớp hết chỗ: bằng 0.
- Lớp không hợp lệ: số âm nếu dữ liệu âm không được phép.
- Lớp sai kiểu: chuỗi hoặc null nếu hợp đồng có thể nhận những giá trị này.

Mỗi lớp cần ít nhất một đại diện phù hợp. Không cần liệt kê mọi số dương nếu hành vi giống nhau và không có rủi ro bổ sung.

### 7.2. Giá trị biên

Nếu sức chứa còn lại phải lớn hơn 0, các điểm đáng chú ý:

| Case ID | Giá trị | Lý do |
|---|---:|---|
| SEAT-001 | -1 | Dưới miền hợp lệ |
| SEAT-002 | 0 | Đúng biên hết chỗ |
| SEAT-003 | 1 | Giá trị hợp lệ nhỏ nhất |
| SEAT-004 | 2 | Giá trị hợp lệ kế tiếp |

Tên test nên phản ánh vai trò của từng giá trị, không chỉ ghi remainingSeats=0.

### 7.3. Dữ liệu có ý nghĩa hơn số lượng dữ liệu

Một bảng 100 số ngẫu nhiên không nhất thiết tốt hơn bốn trường hợp được chọn có chủ đích. Hãy giải thích vì sao mỗi hàng tồn tại:

- Bao phủ một lớp.
- Kiểm tra một biên.
- Tái hiện lỗi đã biết.
- Kiểm tra một nhánh nghiệp vụ.
- Kiểm tra một giá trị đặc biệt như null hoặc enum chưa biết.

### 7.4. Đánh dấu mục đích của case

Có thể thêm category hoặc tags:

~~~typescript
{
  id: "SEAT-002",
  name: "rejects exactly zero remaining seats",
  category: "boundary",
  requirement: "ENR-RULE-04",
  remainingSeats: 0,
  expected: "COURSE_FULL"
}
~~~

Nhờ đó có thể lọc báo cáo theo boundary, equivalence, regression hoặc security.

## 8. Kết quả mong đợi phải đủ cụ thể

Một trường expected=false đôi khi chưa đủ. Nếu test chỉ kiểm tra Boolean của hàm thuần, nó có thể phù hợp. Nhưng với service có tác dụng phụ, kết quả cần mô tả nhiều hơn.

### 8.1. Kết quả có cấu trúc

~~~typescript
{
  id: "ENR-005",
  name: "rejects enrollment when course is full",
  input: {
    learnerId: "learner-17",
    courseId: "course-10"
  },
  expected: {
    outcome: "rejected",
    errorCode: "COURSE_FULL",
    enrollmentCreated: false,
    paymentRequested: false,
    confirmationEventPublished: false
  }
}
~~~

### 8.2. Assertion tương ứng

~~~typescript
expect(result.outcome).toBe(testCase.expected.outcome);
expect(result.errorCode).toBe(testCase.expected.errorCode);
expect(repository.savedEnrollments).toHaveLength(0);
expect(paymentGateway.chargeCalls).toHaveLength(0);
expect(eventPublisher.events).toHaveLength(0);
~~~

Nếu tất cả case đều có cùng các assertion, có thể dùng một test chung. Nếu có case không liên quan đến thanh toán hoặc event, mô hình hóa expected effects rõ ràng thay vì bỏ qua assertion tùy tiện.

### 8.3. Phân biệt không kiểm tra với mong đợi rỗng

Không nên dùng null vừa có nghĩa “không có kết quả” vừa có nghĩa “không kiểm tra trường này”. Hãy dùng cấu trúc rõ:

- expectedError: null nghĩa là không mong đợi lỗi.
- expectedEvent: [] nghĩa là không mong đợi event.
- assertEvent: false nghĩa là test không đánh giá event.

Chọn một quy ước nhất quán và ghi rõ. Tránh dùng giá trị mặc định khiến test âm thầm bỏ qua assertion.

## 9. Data provider và fixture

Data provider là nơi tạo hoặc cung cấp các bộ tham số cho test. Fixture là dữ liệu chuẩn bị để test dùng lại.

### 9.1. Dữ liệu tĩnh

Dùng bảng tĩnh khi:

- Tập case nhỏ và ổn định.
- Mỗi hàng có thể đọc ngay trong file test.
- Không cần gọi hệ thống ngoài để tạo dữ liệu.
- Tên và kỳ vọng cần được review cùng code.

### 9.2. Provider riêng

Đưa provider ra hàm hoặc file riêng khi:

- Nhiều test suite dùng chung tập case.
- Dữ liệu dài hoặc có nhiều cấu trúc.
- Có logic tạo dữ liệu có thể kiểm tra độc lập.
- Cần phân tách dữ liệu theo phiên bản hoặc locale.

Ví dụ:

~~~typescript
function invalidEnrollmentCases() {
  return [
    {
      id: "ENR-002",
      name: "inactive learner",
      user: { active: false, role: "learner" },
      course: { registrationOpen: true, remainingSeats: 1 },
      expectedError: "LEARNER_INACTIVE"
    },
    {
      id: "ENR-004",
      name: "closed registration",
      user: { active: true, role: "learner" },
      course: { registrationOpen: false, remainingSeats: 1 },
      expectedError: "REGISTRATION_CLOSED"
    }
  ];
}
~~~

### 9.3. Không tạo dữ liệu ngầm khó hiểu

Provider không nên âm thầm:

- Đọc file không được khai báo.
- Gọi API ngoài để lấy dữ liệu biến động.
- Dùng thời gian hiện tại làm đầu vào.
- Sinh ID ngẫu nhiên nhưng không lưu lại.
- Dựa vào thứ tự thực thi test khác.

Nếu dữ liệu được sinh động, hãy dùng seed hoặc factory xác định, ghi lại ID và bảo đảm có thể tái lập.

### 9.4. Fixture phải độc lập

Không chia sẻ cùng một object mutable cho nhiều case nếu test có thể thay đổi nó. Mỗi lần chạy nên nhận dữ liệu riêng hoặc bản sao sâu phù hợp.

Ví dụ rủi ro:

~~~typescript
const sharedUser = { active: true, roles: ["learner"] };

it.each(cases)("...", () => {
  sharedUser.roles.push("admin");
  // Case tiếp theo có thể nhận trạng thái đã bị sửa.
});
~~~

Tạo fixture mới cho mỗi case hoặc dùng dữ liệu bất biến.

## 10. Giữ test độc lập và tái lập

Parameterized test thường chạy từng hàng như test riêng. Mỗi lần chạy cần độc lập về trạng thái và không phụ thuộc thứ tự.

### 10.1. Thiết lập và dọn dẹp

Với mỗi case:

1. Tạo fixture mới.
2. Thiết lập database hoặc fake state riêng.
3. Thực thi đúng một hành động.
4. Kiểm tra kết quả và tác dụng phụ.
5. Dọn dữ liệu, listener, timer và resource.

Nếu test dùng chung database, dùng namespace hoặc ID duy nhất có kiểm soát và cleanup chắc chắn.

### 10.2. Không phụ thuộc thứ tự hàng

Chạy test theo thứ tự ngẫu nhiên hoặc chạy song song có thể làm lộ phụ thuộc trạng thái. Bảng dữ liệu không nên cần case trước chạy xong mới có dữ liệu cho case sau, trừ khi đang kiểm tra một quy trình nhiều bước có chủ đích.

### 10.3. Không bắt lỗi setup thành kết quả mong đợi

Nếu fixture không tạo được, test phải báo lỗi setup. Không chuyển mọi exception thành kết quả invalid input để case vẫn PASS.

### 10.4. Clock và random

Nếu case phụ thuộc thời gian, inject clock hoặc dùng fake timer. Nếu case phụ thuộc random, truyền seed. Không dùng thời gian hệ thống hoặc random toàn cục mà không kiểm soát khi chúng ảnh hưởng đến expected result.

## 11. Tránh tổ hợp bùng nổ

Nếu có nhiều tham số, số tổ hợp tăng rất nhanh.

Ví dụ một API có:

- 4 vai trò.
- 3 trạng thái tài khoản.
- 3 trạng thái khóa học.
- 4 mức số chỗ.
- 3 loại thanh toán.

Tổng tổ hợp đầy đủ:

\[
4 \times 3 \times 3 \times 4 \times 3 = 432
\]

Không phải tất cả tổ hợp đều hợp lệ hoặc có giá trị. Chạy hết có thể tốn thời gian và làm báo cáo khó tập trung.

### 11.1. Chọn theo rủi ro

Ưu tiên:

- Các điều kiện có tác động lớn.
- Giá trị biên.
- Các cặp điều kiện có tương tác.
- Tổ hợp từng gây lỗi.
- Tổ hợp có thể cấp quyền hoặc tạo tác dụng phụ nguy hiểm.
- Tổ hợp mà quy tắc nghiệp vụ quy định rõ.

### 11.2. Pairwise testing

Pairwise testing chọn tập test sao cho mọi cặp giá trị của hai tham số đều xuất hiện ít nhất một lần. Nó có thể giảm số lượng case khi lỗi thường xuất hiện do tương tác giữa hai tham số.

Pairwise không thay thế:

- Test cho tổ hợp ba hoặc nhiều điều kiện có rủi ro.
- Test state transition.
- Test invariant.
- Test security.
- Test giá trị biên.

Nếu có quy tắc đặc biệt liên quan đồng thời đến vai trò, trạng thái tài khoản và quyền sở hữu, cần thêm test riêng cho tổ hợp đó.

### 11.3. Phân nhóm trước khi kết hợp

Thay vì tạo một bảng khổng lồ, chia theo mục tiêu:

- Bảng điều kiện tài khoản.
- Bảng điều kiện khóa học.
- Bảng điều kiện sức chứa.
- Bảng điều kiện thanh toán.
- Bảng tương tác giữa các điều kiện rủi ro cao.

Các bảng này vẫn cần tên suite rõ ràng và truy vết đến quy tắc nguồn.

### 11.4. Bỏ tổ hợp không hợp lệ có giải thích

Nếu vai trò guest không thể gọi API ghi danh vì không có session, tổ hợp guest + payment declined có thể không có ý nghĩa ở tầng service. Ghi rõ lý do loại trừ hoặc kiểm tra ở tầng phù hợp. Đừng âm thầm bỏ tổ hợp mà không có căn cứ.

## 12. Tham số hóa test lỗi và exception

Nhiều test kiểm tra cùng một cách ánh xạ lỗi từ dependency sang kết quả nghiệp vụ.

Ví dụ:

~~~typescript
const errorCases = [
  {
    id: "PAY-ERR-01",
    name: "maps provider decline to payment declined",
    providerError: new ProviderDeclined(),
    expectedCode: "PAYMENT_DECLINED"
  },
  {
    id: "PAY-ERR-02",
    name: "maps provider timeout to payment pending",
    providerError: new ProviderTimeout(),
    expectedCode: "PAYMENT_PENDING"
  },
  {
    id: "PAY-ERR-03",
    name: "maps unknown provider failure to payment unavailable",
    providerError: new Error("provider unavailable"),
    expectedCode: "PAYMENT_UNAVAILABLE"
  }
];
~~~

### 12.1. Mỗi lỗi có thể có tác dụng phụ khác nhau

Timeout có thể không biết provider đã thu tiền hay chưa; decline có thể xác nhận chưa thu; lỗi xác thực có thể không retry. Nếu expected side effects khác nhau, đưa chúng vào case hoặc tách test theo hành vi.

### 12.2. Không so sánh thông báo lỗi không ổn định

Nếu message chứa timestamp, ID ngẫu nhiên hoặc thông tin runtime, nên kiểm tra error code, loại lỗi và trường ổn định theo hợp đồng. Chỉ kiểm tra nguyên văn message khi nội dung đó là giao diện được cam kết.

### 12.3. Không nuốt exception

Test phải thất bại nếu hàm không ném lỗi khi được yêu cầu, hoặc ném sai loại lỗi. Dùng assertion của framework để xác minh rejection/exception thay vì try/catch rộng rồi không kiểm tra.

## 13. Kiểm tra nhiều implementation hoặc nhiều phiên bản bằng cùng dữ liệu

Parameterized test có thể chạy cùng bộ case trên nhiều implementation:

- In-memory fake và database adapter.
- Parser cũ và parser mới.
- API v1 và API v2.
- Các cấu hình hoặc locale được hỗ trợ.

Ví dụ:

~~~typescript
const implementations = [
  { name: "in-memory repository", create: createInMemoryRepository },
  { name: "SQL repository", create: createSqlRepository }
];

for (const implementation of implementations) {
  describe("repository contract: " + implementation.name, () => {
    it.each(repositoryCases)(
      "$id: $name",
      async testCase => {
        const repository = implementation.create();
        await runRepositoryCase(repository, testCase);
      }
    );
  });
}
~~~

Tên báo cáo cần cho biết cả implementation và case. Nếu SQL repository / returns saved enrollment thất bại, người đọc biết chính xác adapter nào bị ảnh hưởng.

### 13.1. Không giả định mọi implementation có cùng môi trường

SQL repository có thể cần transaction và cleanup; fake có thể chạy trong bộ nhớ. Tập case chung chỉ nên bao gồm hợp đồng chung. Các đặc tính riêng của implementation cần test riêng.

## 14. Tên test, ID và truy vết

Tên test hiển thị cho người đọc. ID liên kết test với yêu cầu và kết quả. Hai phần này cần ổn định qua các lần chỉnh sửa.

### 14.1. Quy ước ID

Có thể dùng dạng:

~~~text
<AREA>-<RULE>-<SEQUENCE>
~~~

Ví dụ:

- ENR-ROLE-001
- ENR-BOUND-002
- PAY-RETRY-003
- SUB-STATE-004

Quy ước cụ thể tùy nhóm. Điều quan trọng là ID không trùng trong phạm vi quản lý và không bị tái sử dụng cho mục đích khác.

### 14.2. Truy vết nhiều chiều

Một test case có thể liên kết đến:

- Requirement ID.
- Business rule ID.
- Risk ID.
- Defect ID nếu là regression.
- API/contract version.
- Automation suite.

Ví dụ:

| Test ID | Tên | Nguồn | Kỹ thuật | Tag |
|---|---|---|---|---|
| ENR-001 | allows eligible learner with one seat | ENR-RULE-01 | Equivalence | smoke |
| ENR-005 | rejects when seats are exactly zero | ENR-RULE-04 | Boundary | regression |
| ENR-008 | rejects instructor role | ENR-RULE-02 | Decision table | authorization |

### 14.3. Case ID không thay thế mô tả

ID giúp truy vết nhưng không giải thích tình huống. Tên test vẫn cần mô tả điều kiện và kết quả. Ngược lại, tên dễ đọc không thay thế mã yêu cầu nếu cần báo cáo coverage.

### 14.4. Duy trì ID khi sửa dữ liệu

Nếu chỉ sửa cách diễn đạt tên mà mục tiêu và quy tắc vẫn giữ nguyên, có thể giữ ID. Nếu case đổi mục tiêu, nguồn hoặc hành vi cần chứng minh, hãy xem xét tạo ID mới và giữ liên kết lịch sử thay vì âm thầm đổi nghĩa.

## 15. Báo cáo thất bại dễ điều tra

Một báo cáo hữu ích cần trả lời:

- Case nào thất bại?
- Nó kiểm tra quy tắc gì?
- Đầu vào quan trọng là gì?
- Kết quả mong đợi và thực tế khác nhau ở đâu?
- Tiền điều kiện có được thiết lập thành công không?
- Có log, request ID hoặc dữ liệu nào hỗ trợ điều tra?

### 15.1. Ví dụ báo cáo yếu

~~~text
FAIL: test case 12
Expected false, received true
~~~

### 15.2. Ví dụ báo cáo tốt hơn

~~~text
FAIL: ENR-005 - rejects when no seats remain
Requirement: ENR-RULE-04
Input: remainingSeats=0, registrationOpen=true,
       learner.active=true, learner.role=learner
Expected: COURSE_FULL; no enrollment; no confirmation event
Actual: enrollment created and confirmation event published
~~~

Báo cáo này giúp khoanh vùng điều kiện và tác dụng phụ sai mà không cần mở ngay toàn bộ test code.

### 15.3. Giữ dữ liệu nhạy cảm ngoài báo cáo

Không đưa mật khẩu, token, thông tin thanh toán hoặc dữ liệu cá nhân thật vào test name hay failure message. Dùng ID giả lập và dữ liệu đã được làm sạch.

### 15.4. Phân biệt setup failure với assertion failure

Nếu fixture không tạo được, báo cáo cần nói setup thất bại. Không báo sai thành expected course full. Nếu assertion thất bại, lưu expected và actual. Nếu test timeout, ghi điều kiện đang chờ và trạng thái cuối.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Tên test chỉ là index | Không hiểu case nào thất bại | Dùng ID và tên mô tả |
| Cột dữ liệu đặt tên a, b, c | Khó hiểu đầu vào | Dùng tên có ngữ nghĩa |
| Nhiều hành vi khác nhau trong một test | Assertion và setup đầy nhánh | Chia theo mục tiêu |
| Dữ liệu không có lý do | Bảng lớn nhưng coverage thấp | Ghi purpose hoặc category |
| Kết quả mong đợi chỉ là Boolean | Bỏ qua tác dụng phụ | Kiểm tra state và effects khi cần |
| Dùng null cho nhiều ý nghĩa | Bỏ qua assertion ngoài ý muốn | Phân biệt missing, null, empty và not asserted |
| Provider sinh dữ liệu ngẫu nhiên không seed | Khó tái lập | Dùng seed và lưu dữ liệu thất bại |
| Chia sẻ object mutable | Case ảnh hưởng lẫn nhau | Tạo fixture riêng hoặc bất biến |
| Case phụ thuộc thứ tự | Chạy song song gây lỗi | Cô lập trạng thái |
| Tổ hợp đầy đủ không theo rủi ro | Suite chậm và khó bảo trì | Equivalence, boundary, pairwise và risk |
| Assertion kiểm tra message không ổn định | Flaky theo runtime | Kiểm tra mã lỗi và hợp đồng ổn định |
| ID thay đổi tùy tiện | Mất liên kết lịch sử | Duy trì ID ổn định |
| Chỉ báo tổng số test PASS | Không biết case nào chưa chạy | Báo theo ID, tên, tag và nguồn |

## 17. Quy trình thiết kế parameterized test

1. Xác định quy tắc hoặc hành vi cần kiểm tra.
2. Xác định các lớp tương đương, giá trị biên và điều kiện rủi ro.
3. Chọn các trường hợp có mục đích rõ ràng.
4. Xác định đầu vào, tiền điều kiện và expected result cho từng case.
5. Gán ID ổn định và tên mô tả.
6. Nhóm các case có cùng cấu trúc hành động và assertion.
7. Chọn data table, provider hoặc case object.
8. Thiết kế tên hiển thị từ ID và mô tả.
9. Bảo đảm fixture độc lập và tái lập.
10. Viết assertion về kết quả và tác dụng phụ cần thiết.
11. Kiểm tra báo cáo khi cố ý tạo một case thất bại.
12. Rà soát số lượng tổ hợp và loại trừ có căn cứ.
13. Liên kết case với yêu cầu, rủi ro và regression defect.
14. Cập nhật dữ liệu khi hợp đồng hoặc quy tắc thay đổi.

## 18. Checklist rà soát

- [ ] Các case được tham số hóa có cùng mục tiêu và cấu trúc kiểm tra.
- [ ] Case cần quy trình hoặc assertion khác biệt đã được tách phù hợp.
- [ ] Mỗi hàng có ID hoặc tên ổn định, không phụ thuộc thứ tự.
- [ ] Tên test mô tả điều kiện và kết quả có ý nghĩa.
- [ ] Tên cột và kiểu dữ liệu rõ ràng.
- [ ] Đầu vào phân biệt được missing, null, empty và giá trị hợp lệ.
- [ ] Mỗi case có lý do hoặc kỹ thuật thiết kế test tương ứng.
- [ ] Expected result đủ cụ thể với hành vi cần xác minh.
- [ ] Tác dụng phụ quan trọng được kiểm tra.
- [ ] Setup failure được phân biệt với assertion failure.
- [ ] Fixture được tạo riêng hoặc bất biến giữa các lần chạy.
- [ ] Không phụ thuộc thứ tự thực thi hoặc dữ liệu test khác.
- [ ] Random và clock được kiểm soát khi ảnh hưởng kết quả.
- [ ] Tổ hợp tham số được chọn theo rủi ro, không chỉ theo số lượng.
- [ ] Pairwise không thay thế các tổ hợp nghiệp vụ quan trọng.
- [ ] Báo cáo hiển thị ID, tên, đầu vào quan trọng và expected/actual.
- [ ] Không đưa dữ liệu nhạy cảm vào tên hoặc thông báo lỗi.
- [ ] Case truy vết được đến yêu cầu, quy tắc hoặc rủi ro.
- [ ] ID được duy trì khi chỉnh sửa không làm đổi mục tiêu.
- [ ] Provider và fixture được cập nhật khi hợp đồng thay đổi.

## Kết luận

Tham số hóa giúp chạy nhiều trường hợp trên cùng một cấu trúc test, nhưng chỉ có giá trị khi từng hàng vẫn giữ được ý nghĩa. Hãy bắt đầu từ quy tắc và kỹ thuật thiết kế test, sau đó tạo case có ID, tên mô tả, đầu vào, kỳ vọng và mục đích rõ ràng. Dùng data table hoặc provider cho các trường hợp cùng hành vi; tách test khi setup và assertion khác nhau về bản chất. Tên test cần giúp người đọc hiểu ngay điều kiện thất bại, còn ID và liên kết nguồn hỗ trợ truy vết. Chọn tập dữ liệu theo lớp tương đương, giá trị biên và rủi ro; kiểm soát tổ hợp, trạng thái và dữ liệu sinh động. Một bộ test tham số hóa tốt giảm lặp code mà vẫn giữ báo cáo dễ đọc, kết quả dễ điều tra và coverage có ý nghĩa.
