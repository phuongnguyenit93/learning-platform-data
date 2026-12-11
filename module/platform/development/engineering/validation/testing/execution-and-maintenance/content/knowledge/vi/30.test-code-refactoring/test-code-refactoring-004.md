# Loại bỏ trùng lặp mà không tạo abstraction khó đọc

Mã kiểm thử thường lặp lại cách tạo dữ liệu, khởi tạo service, gọi API, đăng nhập UI hoặc kiểm tra kết quả. Một phần lặp lại khiến test dài và khó bảo trì; nhưng loại bỏ mọi dòng giống nhau bằng một helper tổng quát có thể khiến test khó hiểu hơn. Khi chi tiết quan trọng bị ẩn sau nhiều lớp factory, builder, base class và test DSL, người đọc phải lần theo nhiều file mới biết test thực sự đang kiểm tra điều gì.

**Loại bỏ trùng lặp mà không tạo abstraction khó đọc** là refactor để gom phần thực sự ổn định và có cùng ý nghĩa vào một nơi, đồng thời giữ các khác biệt có ý nghĩa ngay tại test case. Mục tiêu là giảm chi phí thay đổi mà vẫn giữ được câu chuyện kiểm thử: điều kiện đầu vào, hành động, expected result và lý do test tồn tại.

Bài học này trình bày cách nhận diện duplication có giá trị, phân biệt invariant với variation, chọn helper/fixture/builder/assertion phù hợp, và dừng đúng lúc trước khi abstraction trở nên khó hiểu. Các ví dụ trước/sau giúp đánh giá refactor bằng khả năng đọc test, mức độ tái sử dụng và độ dễ chẩn đoán khi failure.

Sau bài học, người học có thể:

- Nhận diện duplication trong setup, data, action, assertion và cleanup.
- Phân biệt duplication thực sự với những dòng giống nhau nhưng có ý nghĩa khác nhau.
- Tách invariant khỏi variation trước khi tạo abstraction.
- Chọn giữa helper function, fixture, factory, builder, parameterized test và assertion helper.
- Giữ dữ liệu và expected behavior quan trọng hiển thị trong test.
- Tránh base class, helper tổng quát và test DSL không cần thiết.
- Refactor từng bước mà không đổi behavior hoặc giảm độ bao phủ.
- Đánh giá abstraction qua tên gọi, số tham số, side effect và thông tin failure.
- Viết test dễ đọc, dễ sửa và dễ điều tra khi CI thất bại.

## 1. Vì sao cần loại bỏ duplication trong test code?

Test code cũng là code sản phẩm nội bộ: nó cần được đọc, sửa, chạy lại và điều tra trong thời gian dài. Duplication khiến một thay đổi phải sửa ở nhiều nơi, dễ tạo ra các test có setup hoặc assertion không đồng nhất.

Ví dụ, mười test đều tạo một customer bằng cùng một đoạn SQL. Khi schema đổi, nhóm phải sửa mười vị trí. Nếu bỏ sót một vị trí, test đó có thể fail vì setup cũ hoặc kiểm tra một behavior khác với phần còn lại.

### 1.1. Chi phí của duplication

- **Chi phí thay đổi:** cùng một quy tắc được cập nhật ở nhiều file.
- **Drift:** các bản sao dần khác nhau mà không có chủ ý.
- **Nhiễu trong test:** phần setup dài che khuất behavior đang được kiểm tra.
- **Sửa lỗi không đồng bộ:** một test dùng fixture mới, test khác vẫn dùng dữ liệu cũ.
- **Khó review:** reviewer phải đọc nhiều đoạn giống nhau để tìm khác biệt thực sự.

### 1.2. Chi phí của abstraction quá mức

Abstraction không phù hợp có thể gây ra chi phí ngược lại:

- Người đọc phải mở nhiều helper để hiểu một test.
- Tên hàm chung chung che khuất hành động thực.
- Tham số boolean làm thay đổi nhiều nhánh ẩn.
- Default ngầm khiến test phụ thuộc vào cấu hình không nhìn thấy.
- Base class tạo side effect trước mỗi test.
- Một thay đổi nhỏ làm hỏng nhiều suite không liên quan.

Mục tiêu không phải giảm số dòng bằng mọi giá. Mục tiêu là làm cho một thay đổi có một nơi chịu trách nhiệm rõ ràng mà test vẫn dễ hiểu tại nơi sử dụng.

### 1.3. Test tốt cần cho thấy câu chuyện

Một test dễ đọc thường cho biết:

1. Điều kiện ban đầu là gì?
2. Hành động nào đang được thực hiện?
3. Kết quả nào được mong đợi?
4. Điều gì khiến test này khác các test khác?

Nếu abstraction làm mất các thông tin đó, nó đã làm giảm chất lượng test dù code ngắn hơn.

## 2. Nhận diện các loại duplication

Không phải mọi đoạn giống nhau đều cần refactor theo cùng một cách.

### 2.1. Duplication trong setup

Nhiều test lặp lại việc tạo object, seed database, khởi động server, đăng nhập hoặc cấu hình mock.

Dấu hiệu phù hợp để gom:

- Các bước có cùng mục đích.
- Thứ tự và semantics ổn định.
- Thay đổi cùng một lý do.
- Không che khuất điều kiện quan trọng của từng test.

### 2.2. Duplication trong test data

Nhiều test lặp lại dữ liệu mặc định như customer, address, product hoặc token giả lập.

Có thể gom dữ liệu mặc định vào fixture hoặc factory, nhưng dữ liệu quyết định behavior nên vẫn được thể hiện tại test.

Ví dụ, một test kiểm tra customer bị khóa cần thể hiện rõ trạng thái `locked`; không nên để trạng thái đó bị ẩn trong một factory có tên chung chung.

### 2.3. Duplication trong action

Các test có thể lặp lại thao tác như gửi request, submit form hoặc publish event.

Helper action phù hợp khi nó đại diện cho một hành động nghiệp vụ ổn định. Nếu helper chỉ bọc một dòng code mà không thêm ý nghĩa, việc gọi trực tiếp thường dễ đọc hơn.

### 2.4. Duplication trong assertion

Nhiều test có thể cùng xác minh cấu trúc response, trạng thái order hoặc lỗi validation.

Assertion helper có ích khi nó diễn đạt một contract có ý nghĩa và tạo failure message rõ. Tránh helper chỉ gom nhiều assertion nhưng không nói chúng đang xác minh điều gì.

### 2.5. Duplication trong cleanup

Các test lặp lại việc đóng client, xóa namespace hoặc dừng container. Fixture teardown/finally phù hợp khi cleanup luôn cần thiết và có ownership rõ.

Không gom cleanup nếu các test có phạm vi tài nguyên khác nhau và helper có thể xóa nhầm dữ liệu dùng chung.

### 2.6. Duplication do cấu trúc test framework

Một số lặp lại đến từ lifecycle hoặc convention của framework: annotation, setup hook, parameter provider, extension hoặc listener. Hãy dùng cơ chế framework khi semantics rõ; không xây một framework thứ hai để thay thế cơ chế đã có.

## 3. Phân biệt duplication thật với repetition có chủ ý

Hai đoạn code có thể trông giống nhau nhưng biểu đạt hai yêu cầu khác nhau.

Ví dụ, hai test đều tạo một account:

- Test A tạo account active để kiểm tra login thành công.
- Test B tạo account suspended để kiểm tra login bị từ chối.

Việc cùng gọi factory không có nghĩa hai test nên dùng chung toàn bộ scenario hoặc assertion.

### 3.1. Khi repetition là hữu ích

Giữ lặp lại khi:

- Khác biệt là trọng tâm của test.
- Đoạn code ngắn và dễ hiểu.
- Việc gom cần nhiều tham số hoặc điều kiện.
- Hai đoạn có thể thay đổi độc lập trong tương lai.
- Abstraction sẽ tạo dependency giữa các test không liên quan.

### 3.2. Khi duplication đáng refactor

Nên xem xét refactor khi:

- Cùng một quy tắc xuất hiện ở nhiều nơi.
- Các bản sao cần được cập nhật đồng thời.
- Setup chiếm nhiều dòng hơn behavior.
- Cùng một bug trong test helper đã được sửa lặp lại nhiều lần.
- Test có cùng invariant nhưng khác một vài input rõ ràng.

### 3.3. Quy tắc ba lần lặp

Quy tắc thực dụng là quan sát một pattern qua vài lần sử dụng trước khi tạo abstraction. Hai đoạn giống nhau có thể chỉ là trùng hợp. Khi pattern thứ ba xuất hiện, có thêm bằng chứng rằng chúng chia sẻ cùng một quy tắc.

Đây không phải luật cứng. Nếu duplication chứa rủi ro bảo mật, cleanup hoặc data setup dễ drift, có thể refactor sớm. Ngược lại, ba đoạn giống nhau nhưng phục vụ ba domain khác nhau vẫn có thể nên để riêng.

### 3.4. Hỏi về lý do thay đổi

Trước khi gom, hãy hỏi: nếu quy tắc này thay đổi, các vị trí có cần thay đổi cùng lúc không?

- Nếu có, chúng có thể chia sẻ một abstraction.
- Nếu không, sự giống nhau có thể chỉ là hình thức.

Đây là cách tránh gom các đoạn code chỉ vì chúng có cùng cú pháp.

## 4. Tách invariant và variation

Đây là bước quan trọng nhất trước khi tạo helper.

- **Invariant:** phần luôn giống nhau về mục đích và behavior.
- **Variation:** phần thay đổi giữa các test và có ý nghĩa với scenario.

Ví dụ, tạo customer cho test checkout:

- Invariant: customer cần tồn tại, có email giả lập và địa chỉ hợp lệ.
- Variation: customer có membership tier nào, account active hay locked, địa chỉ thuộc quốc gia nào.

Factory có thể cung cấp customer mặc định. Test nên chỉ rõ các variation ảnh hưởng tới behavior.

### 4.1. Bảng phân tích

| Phần | Có thể gom? | Lý do |
|---|---|---|
| Tạo customer hợp lệ mặc định | Có | Cùng invariant |
| Chọn membership tier để test discount | Không ẩn | Đây là variation quan trọng |
| Sinh email unique cho mỗi test | Có | Hạ tầng test dùng chung |
| Chọn expected discount rate | Không ẩn | Là expected behavior |
| Đăng nhập bằng user role mặc định | Có thể | Nếu role không phải biến kiểm tra |
| Chọn role admin để test permission | Hiển thị | Role là trọng tâm test |

### 4.2. Đưa variation thành tham số có tên

Nếu variation có ít giá trị và tên rõ, dùng tham số có tên:

~~~java
Customer customer = customers.create(
    CustomerStatus.SUSPENDED,
    MembershipTier.STANDARD
);
~~~

Đọc lời gọi vẫn thấy trạng thái quan trọng.

### 4.3. Không gom các variation thành boolean

Lời gọi như `createCustomer(true, false, true)` không cho biết từng boolean có nghĩa gì.

Thay bằng enum, named method hoặc object cấu hình:

~~~java
Customer customer = customers.suspendedStandardCustomer();
~~~

Hoặc:

~~~java
Customer customer = customers.create(
    CustomerOptions.builder()
        .status(CustomerStatus.SUSPENDED)
        .tier(MembershipTier.STANDARD)
        .build()
);
~~~

Chọn cách đơn giản nhất phù hợp với số variation thực tế.

## 5. Refactor an toàn theo từng bước

Refactor test code cần giữ nguyên ý nghĩa kiểm thử. Không nên đồng thời thay setup, assertion, test data và framework vì sẽ khó xác định thay đổi nào làm test behavior khác đi.

### 5.1. Ghi lại baseline

Trước khi sửa:

- Chạy test liên quan.
- Ghi kết quả và thời gian.
- Xác nhận test đang kiểm tra behavior nào.
- Lưu report hoặc failure hiện tại nếu test đã flaky.
- Kiểm tra test có side effect hoặc dependency shared state không.

Nếu test đang fail trước refactor, ghi nhận baseline failure để không quy nhầm cho thay đổi cấu trúc.

### 5.2. Nhóm theo behavior, không chỉ theo cú pháp

Tìm các đoạn lặp và nhóm chúng theo mục đích: tạo customer, khởi tạo API client, seed order, xác minh response. Không gom tất cả các đoạn có cùng số dòng vào một helper tổng quát.

### 5.3. Tạo abstraction nhỏ nhất

Bắt đầu bằng một helper có tên mô tả hành động hoặc domain. Chuyển một nhóm test, đọc lại lời gọi tại test và kiểm tra xem behavior có còn rõ không.

### 5.4. Chạy test sau mỗi thay đổi có ý nghĩa

Sau khi tạo helper hoặc fixture:

- Chạy nhóm test đã chuyển.
- Kiểm tra expected/actual.
- Kiểm tra isolation và cleanup.
- Kiểm tra report/failure message.
- Chạy regression liên quan nếu helper được dùng rộng.

### 5.5. Xóa bản sao sau khi xác minh

Chỉ xóa đoạn cũ sau khi test mới qua và lời gọi helper thể hiện cùng behavior. Không giữ song song hai cách setup lâu dài vì sẽ tạo thêm duplication.

### 5.6. Dừng khi abstraction không còn giúp đọc

Nếu helper cần nhiều tham số, nhiều cờ hoặc nhiều lớp chuyển tiếp, hãy xem xét giữ repetition hoặc tạo hai helper nhỏ có mục đích riêng.

## 6. Helper function: gom hành động có ý nghĩa

Helper function phù hợp với một thao tác có tên miền rõ ràng và được dùng lặp lại.

### 6.1. Helper tốt

Một helper tốt thường:

- Có tên mô tả hành động hoặc kết quả.
- Nhận ít tham số cần thiết.
- Có side effect rõ hoặc không có side effect.
- Không ẩn expected value quan trọng.
- Có thể hiểu từ nơi gọi mà không phải mở nhiều file.

Ví dụ:

~~~java
Order order = orderFixtures.createUnpaidOrder(customer);
paymentClient.capture(order.id());
assertThat(orderRepository.findById(order.id()).orElseThrow().status())
    .isEqualTo(OrderStatus.PAID);
~~~

`createUnpaidOrder` nói rõ trạng thái ban đầu; action capture và expected state vẫn nằm trong test.

### 6.2. Helper không có ý nghĩa

Một hàm như `doSetup()` hoặc `prepare()` không cho biết nó tạo dữ liệu, đăng nhập, xóa cache hay khởi động server. Nếu phải mở helper mới biết nó làm gì, tên chưa đủ tốt.

### 6.3. Tránh helper một dòng không thêm ý nghĩa

Không cần tạo helper chỉ để đổi tên một API rõ ràng:

~~~java
private void clickSubmitButton() {
    page.getByRole(AriaRole.BUTTON, new Page.GetByRoleOptions().setName("Submit")).click();
}
~~~

Nếu helper chỉ được dùng một lần và không biểu đạt domain behavior, lời gọi trực tiếp có thể dễ đọc hơn. Nếu thao tác được dùng rộng và có logic ổn định, helper có thể hợp lý.

### 6.4. Không tạo helper tổng quát quá sớm

Một hàm `executeScenario(action, expected, options, mode, retry, cleanup)` có thể trở thành mini-framework. Người đọc phải hiểu nhiều tham số và nhánh nội bộ trước khi biết test làm gì.

Tách helper theo trách nhiệm cụ thể thay vì xây một hàm điều khiển mọi scenario.

## 7. Fixture và lifecycle: gom setup mà không giấu state

Fixture phù hợp với tài nguyên hoặc trạng thái cần chuẩn bị trước test và thu hồi sau test.

### 7.1. Fixture nên quản lý một phạm vi rõ

Ví dụ:

- Database transaction cho một test.
- Browser context cho một test.
- Test server dùng chung cho một class.
- Temporary directory riêng cho một test.
- Container/service dependency có lifecycle xác định.

Mỗi fixture cần scope, owner và cleanup rõ ràng.

### 7.2. Scope quá rộng tạo coupling

Fixture session/global có thể tiết kiệm thời gian nhưng dễ làm test phụ thuộc thứ tự. Dùng scope rộng khi tài nguyên thực sự an toàn để chia sẻ và test không sửa state chung.

### 7.3. Setup ẩn làm test khó đọc

Nếu fixture tự tạo account admin, bật feature flag, seed 20 bảng và đăng nhập, test chỉ còn một dòng. Khi failure xảy ra, khó biết điều kiện nào đã được thiết lập.

Giải pháp:

- Dùng fixture có tên cụ thể.
- Tách fixture theo trách nhiệm.
- Đưa các điều kiện ảnh hưởng behavior vào test.
- Cho phép override rõ ràng khi scenario cần khác mặc định.

### 7.4. Teardown phải an toàn

Cleanup nên:

- Chỉ xóa resource do test sở hữu.
- Có thể chạy nhiều lần.
- Không xóa dữ liệu shared.
- Có timeout và log.
- Chạy kể cả khi assertion fail nếu framework hỗ trợ teardown guarantee.

Không đặt business assertion trong teardown vì failure sẽ khó gắn với test step chính.

## 8. Factory và builder cho test data

Factory và builder hữu ích khi tạo object hoặc graph dữ liệu phức tạp. Dùng chúng để giảm noise, nhưng giữ variation quan trọng tại test.

### 8.1. Factory cho default hợp lệ

Factory nên tạo object hợp lệ với default dễ hiểu:

~~~java
Customer customer = customerFactory.validCustomer();
~~~

Tên cho biết trạng thái. Nếu test cần account suspended, dùng method hoặc option nêu rõ trạng thái đó.

### 8.2. Builder khi có nhiều field tùy chọn

Builder phù hợp khi object có nhiều thuộc tính và mỗi test chỉ cần thay một số field:

~~~java
Order order = orderFactory.create(
    OrderOptions.builder()
        .status(OrderStatus.PENDING)
        .currency(Currency.VND)
        .total(new BigDecimal("250000"))
        .build()
);
~~~

Các giá trị quan trọng vẫn hiển thị trong test.

### 8.3. Object Mother và fixture catalog

Object Mother cung cấp các object theo scenario phổ biến như `validCustomer`, `suspendedCustomer` hoặc `orderWithExpiredCoupon`. Danh sách scenario nên nhỏ và có ý nghĩa nghiệp vụ.

Nếu catalog có hàng trăm method chỉ khác một field, chuyển sang factory/builder có tham số rõ hoặc giữ dữ liệu ngay trong test.

### 8.4. Default phải dễ đoán

Không nên có factory tạo dữ liệu với random status, random role hoặc random amount nếu test không kiểm soát seed. Default phải ổn định và documented bằng tên hoặc cấu hình.

### 8.5. Tránh builder che expected

Không đưa expected result vào builder của input. Ví dụ builder không nên vừa tạo order vừa định nghĩa expected status mà assertion lấy lại chính giá trị đó; như vậy test có thể so sánh dữ liệu với chính nó.

## 9. Parameterized test: gom cấu trúc, giữ rõ scenario

Parameterized test giúp tránh copy-paste khi cùng một logic cần chạy trên nhiều input. Nhưng một bảng dữ liệu quá phức tạp có thể che ý nghĩa của từng trường hợp.

### 9.1. Khi nên dùng

- Cùng một behavior được kiểm tra trên nhiều input.
- Expected logic giống nhau.
- Mỗi row có thể đọc như một case độc lập.
- Failure report nhận diện được input gây lỗi.

### 9.2. Khi không nên dùng

- Mỗi case có setup/action khác nhau đáng kể.
- Expected behavior không cùng một quy tắc.
- Bảng dữ liệu cần nhiều cột boolean.
- Tên invocation không cho biết scenario.
- Failure message khó xác định row gây lỗi.

### 9.3. Ví dụ rõ ràng

~~~java
static Stream<Arguments> invalidEmails() {
    return Stream.of(
        Arguments.of("missing-at", "alice.example.com"),
        Arguments.of("missing-domain", "alice@"),
        Arguments.of("empty-local-part", "@example.com")
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("invalidEmails")
void rejectsInvalidEmail(String scenario, String email) {
    assertThat(emailValidator.isValid(email)).isFalse();
}
~~~

Tên scenario giúp report nói rõ case nào fail. Nếu chỉ dùng index 0, 1, 2, người điều tra phải mở source để hiểu dữ liệu.

### 9.4. Không parameterize test có behavior khác nhau

Nếu case A cần kiểm tra HTTP 400, case B cần kiểm tra database rollback và case C cần kiểm tra notification, hãy cân nhắc tách thành test riêng. Việc dùng chung một method không làm behavior trở nên đồng nhất.

## 10. Assertion helper: tái sử dụng contract, không che kết quả

Assertion helper nên diễn đạt một contract có ý nghĩa.

### 10.1. Helper có tên theo domain

Ví dụ:

~~~java
assertOrderIsPaid(orderId);
assertCustomerCannotAccessOtherTenant(orderId, otherTenant);
assertValidationError(response, "email", "invalid_format");
~~~

Tên nói rõ behavior được xác minh.

### 10.2. Failure message phải đủ ngữ cảnh

Helper nên báo expected/actual và identifier liên quan. Không chỉ ném `AssertionError("not valid")`.

Ví dụ:

~~~java
assertThat(response.statusCode())
    .as("creating an order with an expired coupon")
    .isEqualTo(422);
~~~

### 10.3. Tránh assertion helper tổng quát

Một helper như `assertResponse(response, 200, true, false, "x")` khó hiểu. Dùng object expectation có field có tên hoặc assertion trực tiếp.

### 10.4. Không tạo expected từ actual

Đảm bảo expected value được xác định độc lập. Nếu helper lấy actual response để tạo expected object, test có thể trở thành kiểm tra tautology.

## 11. Chọn abstraction theo mức độ ổn định

Không có một kiểu abstraction phù hợp cho mọi duplication.

| Vấn đề lặp | Abstraction thường phù hợp | Khi nên giữ trực tiếp |
|---|---|---|
| Tạo ID/email unique | Utility nhỏ | Khi giá trị là input trọng tâm |
| Tạo entity hợp lệ mặc định | Factory | Khi setup chỉ một dòng |
| Object nhiều field tùy chọn | Builder | Khi chỉ có 2-3 field rõ ràng |
| Tài nguyên có lifecycle | Fixture | Khi setup/cleanup riêng cho scenario |
| Cùng assertion domain | Assertion helper | Khi assertion đơn giản, dễ đọc |
| Cùng input/expected pattern | Parameterized test | Khi behavior từng case khác nhau |
| HTTP client config | Test client fixture | Khi test cần kiểm tra cấu hình client |
| Chuỗi thao tác nghiệp vụ ổn định | Domain helper | Khi helper che step quan trọng |
| Mock server setup | Fixture hoặc factory | Khi dependency chỉ dùng trong một test |

### 11.1. Chọn abstraction nhỏ nhất có thể

Bắt đầu bằng function hoặc fixture nhỏ. Chỉ thêm interface, inheritance hoặc builder khi có nhiều implementation/variation thực sự.

### 11.2. Tôn trọng ranh giới module

Helper dùng chung nên thuộc nơi có ownership phù hợp. Không tạo một thư mục `common` chứa mọi thứ chỉ vì nhiều test cần dùng. Nhóm helper theo domain hoặc test layer giúp tránh dependency ngược và tên mơ hồ.

### 11.3. Shared helper cần contract ổn định

Nếu helper được nhiều module sử dụng, thay đổi của nó có thể ảnh hưởng nhiều suite. Document input, default, side effect và cleanup; chạy test của consumer liên quan khi sửa.

## 12. Ví dụ trước và sau: gom setup lặp lại

### 12.1. Trước refactor

~~~java
@Test
void createsOrderForActiveCustomer() {
    Customer customer = new Customer();
    customer.setEmail("active-01@example.test");
    customer.setStatus(CustomerStatus.ACTIVE);
    customerRepository.save(customer);

    Product product = new Product();
    product.setSku("SKU-100");
    product.setPrice(new BigDecimal("120000"));
    productRepository.save(product);

    Order order = orderService.create(customer.getId(), product.getSku());

    assertThat(order.getStatus()).isEqualTo(OrderStatus.CREATED);
}

@Test
void rejectsOrderForSuspendedCustomer() {
    Customer customer = new Customer();
    customer.setEmail("suspended-01@example.test");
    customer.setStatus(CustomerStatus.SUSPENDED);
    customerRepository.save(customer);

    Product product = new Product();
    product.setSku("SKU-101");
    product.setPrice(new BigDecimal("120000"));
    productRepository.save(product);

    assertThatThrownBy(
        () -> orderService.create(customer.getId(), product.getSku())
    ).isInstanceOf(CustomerSuspendedException.class);
}
~~~

Hai test lặp lại phần lưu customer và product. Trạng thái customer và SKU là variation quan trọng.

### 12.2. Sau refactor

~~~java
@Test
void createsOrderForActiveCustomer() {
    Customer customer = customers.activeCustomer();
    Product product = products.withSkuAndPrice(
        "SKU-100",
        new BigDecimal("120000")
    );

    Order order = orderService.create(customer.getId(), product.getSku());

    assertThat(order.getStatus()).isEqualTo(OrderStatus.CREATED);
}

@Test
void rejectsOrderForSuspendedCustomer() {
    Customer customer = customers.suspendedCustomer();
    Product product = products.withSkuAndPrice(
        "SKU-101",
        new BigDecimal("120000")
    );

    assertThatThrownBy(
        () -> orderService.create(customer.getId(), product.getSku())
    ).isInstanceOf(CustomerSuspendedException.class);
}
~~~

Test ngắn hơn, nhưng trạng thái customer và product vẫn hiện rõ. Factory quản lý cách tạo entity hợp lệ và lưu repository; test vẫn thể hiện action và expected behavior.

### 12.3. Khi factory trở nên quá tổng quát

Một API như `customers.create(status, tier, region, verified, locked, enabled, premium, ...)` sẽ nhanh chóng khó đọc. Khi có vài scenario thường dùng, tạo named factory method; khi nhiều variation thực sự độc lập, dùng options object có field đặt tên rõ.

## 13. Ví dụ pytest: fixture nhỏ và rõ scope

### 13.1. Setup lặp lại trong nhiều test

~~~python
def test_customer_can_login(client, db):
    customer = Customer(
        email="active@example.test",
        status="active",
        password_hash=hash_password("test-password"),
    )
    db.add(customer)
    db.commit()

    response = client.post(
        "/login",
        json={"email": customer.email, "password": "test-password"},
    )

    assert response.status_code == 200


def test_suspended_customer_cannot_login(client, db):
    customer = Customer(
        email="suspended@example.test",
        status="suspended",
        password_hash=hash_password("test-password"),
    )
    db.add(customer)
    db.commit()

    response = client.post(
        "/login",
        json={"email": customer.email, "password": "test-password"},
    )

    assert response.status_code == 403
~~~

### 13.2. Fixture cho invariant

~~~python
@pytest.fixture
def create_customer(db):
    def create(*, email, status="active"):
        customer = Customer(
            email=email,
            status=status,
            password_hash=hash_password("test-password"),
        )
        db.add(customer)
        db.commit()
        return customer

    return create


def test_customer_can_login(client, create_customer):
    customer = create_customer(email="active@example.test")

    response = client.post(
        "/login",
        json={"email": customer.email, "password": "test-password"},
    )

    assert response.status_code == 200


def test_suspended_customer_cannot_login(client, create_customer):
    customer = create_customer(
        email="suspended@example.test",
        status="suspended",
    )

    response = client.post(
        "/login",
        json={"email": customer.email, "password": "test-password"},
    )

    assert response.status_code == 403
~~~

Fixture gom cách tạo và lưu customer. Trạng thái `suspended` vẫn hiển thị ở test vì đó là điều kiện kiểm tra. Nếu fixture tự chọn status ngẫu nhiên hoặc tự login, test sẽ khó hiểu hơn.

### 13.3. Fixture không nên tạo quá nhiều thứ

Tránh một fixture `application_context` vừa tạo user, product, order, payment, queue message và bật feature flag cho mọi test. Hãy tạo fixture nhỏ theo tài nguyên hoặc dependency mà test thực sự cần.

## 14. Ví dụ API test: helper không che request quan trọng

Một API suite có thể lặp lại header và base URL. Đây là cấu hình client ổn định nên có thể gom vào fixture. Request body và expected status nên để tại test.

~~~python
@pytest.fixture
def api_client(base_url, auth_token):
    return ApiClient(
        base_url=base_url,
        headers={"Authorization": f"Bearer {auth_token}"},
    )


def test_create_order_returns_created(api_client):
    response = api_client.post(
        "/orders",
        json={
            "sku": "SKU-100",
            "quantity": 2,
            "currency": "VND",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "CREATED"
~~~

Không nên viết một helper `run_api_test(name, path, body, status, response_fields, cleanup, retry)` cho mọi API scenario. Helper đó biến test thành một cấu hình khó đọc và có thể che khác biệt trong contract.

## 15. Ví dụ UI test: chỉ trừu tượng hóa thao tác ổn định

Một số thao tác UI lặp lại có thể gom như mở trang hoặc tạo session. Tuy nhiên, action mà test đang kiểm tra nên vẫn hiện tại nơi gọi.

~~~typescript
async function signInAs(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("suspended user sees an access message", async ({ page }) => {
  await signInAs(page, "suspended@example.test");

  await expect(page.getByRole("alert"))
    .toHaveText("Your account is suspended");
});
~~~

Nếu test đang xác minh validation của form login, không gọi `signInAs` vì helper sẽ thực hiện submit và che action cần kiểm tra. Hãy giữ các thao tác nhập sai và assertion ngay trong test.

## 16. Base class và inheritance: dùng thận trọng

Base test class thường được tạo để gom setup/teardown. Nhưng inheritance làm behavior của test phụ thuộc vào lifecycle và field được kế thừa.

### 16.1. Dấu hiệu base class khó hiểu

- Base class có nhiều hook setup.
- Hook gọi tiếp hook ở nhiều tầng.
- Subclass override một phần setup nhưng không rõ thứ tự.
- Test dùng field được khởi tạo ngầm.
- Một thay đổi trong base class làm ảnh hưởng nhiều suite.
- Tên base class chung như `BaseTest`, `AbstractTest` nhưng chứa nhiều domain behavior.

### 16.2. Ưu tiên composition

Thay vì kế thừa một base class lớn, inject fixture hoặc helper cụ thể:

~~~java
class OrderApiTest {
    private final OrderFixtures orders;
    private final ApiTestClient client;

    OrderApiTest(OrderFixtures orders, ApiTestClient client) {
        this.orders = orders;
        this.client = client;
    }
}
~~~

Ví dụ trên chỉ phù hợp nếu framework hỗ trợ constructor injection hoặc test extension tương ứng. Với JUnit thông thường, có thể dùng extension/parameter resolver hoặc khởi tạo fixture rõ trong setup.

### 16.3. Khi inheritance hợp lý

Inheritance có thể phù hợp khi có contract lifecycle ổn định, nhiều implementation thực sự và framework yêu cầu extension point. Giữ base class nhỏ, tránh nhồi nhiều domain fixture không liên quan.

## 17. Test DSL: làm rõ ngôn ngữ hay che logic?

Một test DSL có thể giúp người đọc hiểu scenario bằng ngôn ngữ domain. Nhưng nếu DSL có nhiều lệnh riêng, nhiều default và nhiều trạng thái ẩn, nó trở thành framework khó bảo trì.

### 17.1. DSL có ích khi

- Domain có vocabulary ổn định.
- Nhiều test diễn đạt cùng workflow.
- Các bước có semantics rõ.
- Failure chỉ ra step cụ thể.
- DSL giảm boilerplate mà không giấu expected.

Ví dụ:

~~~java
checkout
    .withCustomer(activeCustomer)
    .withItem(product, 2)
    .submit();
~~~

Cách này có thể đọc tốt nếu mỗi bước có side effect rõ và test vẫn tự assert kết quả.

### 17.2. DSL gây hại khi

- Mỗi test cần nhiều method để cấu hình một scenario đơn giản.
- Method name quá trừu tượng như `given`, `perform`, `verify`.
- Thứ tự gọi ảnh hưởng state nhưng không được thể hiện.
- Có hidden default hoặc global mutable context.
- Người đọc phải học DSL trước khi hiểu behavior.

### 17.3. Đừng tạo DSL chỉ để tránh vài dòng

Nếu test chỉ có 5-8 dòng rõ ràng, giữ code trực tiếp thường tốt hơn một API riêng. DSL nên giải quyết một vấn đề lặp lại đủ lớn và ổn định.

## 18. Những anti-pattern abstraction thường gặp

| Anti-pattern | Vì sao khó đọc | Cách xử lý |
|---|---|---|
| God helper | Một helper làm setup, action, assertion và cleanup | Tách theo trách nhiệm |
| Boolean flags | Không rõ ý nghĩa từng giá trị | Dùng enum/named option |
| Magic defaults | Test không thấy dữ liệu và config thực tế | Đưa variation quan trọng ra lời gọi |
| Base class lớn | Lifecycle và side effect ẩn | Composition hoặc fixture nhỏ |
| Generic test runner | Test trở thành cấu hình dữ liệu khó hiểu | Giữ scenario riêng |
| Fixture monolith | Mỗi test nhận nhiều tài nguyên không cần thiết | Fixture theo scope |
| Deep helper chain | Phải mở nhiều file mới hiểu behavior | Giảm tầng gọi |
| Over-parameterization | Một method chứa nhiều behavior khác nhau | Tách test theo intent |
| Shared mutable context | Test phụ thuộc thứ tự hoặc chạy song song | State riêng theo test |
| Assertion wrapper mơ hồ | Failure message mất expected/actual | Assertion theo domain |
| Utility dumping ground | Ownership và domain không rõ | Chia package theo trách nhiệm |
| Duplicate abstraction | Nhiều helper khác nhau cho cùng một invariant | Hợp nhất sau khi xác minh semantics |

## 19. Đánh giá abstraction có đáng giữ không?

Một abstraction tốt cần được đánh giá tại cả nơi định nghĩa và nơi sử dụng.

### 19.1. Các câu hỏi review

- Tên helper có nói rõ mục đích không?
- Lời gọi có thể hiểu mà không mở implementation không?
- Các tham số có tên và type diễn đạt ý nghĩa không?
- Có boolean hoặc string mode khó hiểu không?
- Default có làm thay đổi behavior quan trọng không?
- Side effect có rõ không?
- Helper có cleanup resource mà caller không biết không?
- Failure message có giữ expected/actual không?
- Helper có được dùng ở nhiều nơi cùng semantics không?
- Nếu requirement thay đổi, có đúng một nơi cần sửa không?

### 19.2. Độ sâu gọi hàm

Nếu một test gọi helper A, A gọi B, B gọi C và C mới tạo dữ liệu, người đọc phải lần theo nhiều tầng. Không có con số tuyệt đối, nhưng với test đơn giản, giữ call path ngắn và đặt tên domain rõ thường dễ đọc hơn.

### 19.3. Số tham số

Nhiều tham số thường báo hiệu abstraction đang đại diện quá nhiều variation. Nếu phải truyền nhiều boolean/string mode, hãy xem xét tách helper hoặc dùng options object có field đặt tên.

### 19.4. Tính cục bộ của thay đổi

Một helper tốt làm thay đổi tập trung. Nhưng nếu thay đổi một default làm ảnh hưởng hàng trăm test không liên quan, abstraction có thể có scope quá rộng hoặc default không an toàn.

## 20. Refactor theo nhóm test và giữ behavior

Refactor test code nên diễn ra theo từng lát nhỏ.

### 20.1. Chọn một cụm test

Bắt đầu với một nhóm test cùng domain hoặc cùng setup. Không refactor toàn bộ test suite cùng lúc nếu chưa có baseline ổn định.

### 20.2. Ghi lại invariant và variation

Viết ra phần nào thực sự giống nhau, phần nào là input/expected quan trọng. Dùng bảng nhỏ nếu có nhiều scenario.

### 20.3. Tạo abstraction rồi đọc lại test

Đọc test như một reviewer chưa biết helper. Nếu phải hỏi “hàm này làm gì?” hoặc “status lấy từ đâu?”, sửa tên/API hoặc giảm abstraction.

### 20.4. So sánh behavior trước và sau

Kiểm tra:

- Cùng test IDs được chạy.
- Expected/actual không đổi.
- Fixture và data state tương đương.
- Cleanup vẫn đúng.
- Parallel isolation không bị ảnh hưởng.
- Failure message vẫn hữu ích.
- Duration không tăng bất thường.

### 20.5. Mở rộng sau khi pattern được chứng minh

Khi helper đã được dùng ổn định ở một nhóm test, có thể chuyển thêm consumer. Không tạo abstraction rộng trước khi hiểu variation của các nhóm khác.

## 21. Checklist review test refactoring

### Mục đích và phạm vi

- [ ] Duplication được xác định theo cùng một lý do thay đổi.
- [ ] Invariant và variation được phân biệt.
- [ ] Test intent vẫn rõ tại nơi gọi.
- [ ] Repetition có chủ ý được giữ lại khi giúp hiểu scenario.

### Chất lượng abstraction

- [ ] Helper có tên theo hành động/domain.
- [ ] Không có boolean flag hoặc mode khó hiểu.
- [ ] Tham số chỉ đại diện variation cần thiết.
- [ ] Default ổn định và dễ nhận biết.
- [ ] Side effect và cleanup được thể hiện.
- [ ] Call chain không quá sâu.
- [ ] Không tạo base class/DSL không cần thiết.

### Test data và assertion

- [ ] Expected value quan trọng vẫn hiển thị.
- [ ] Factory không tạo random behavior ngoài kiểm soát.
- [ ] Parameterized case có tên hoặc ID rõ.
- [ ] Assertion helper giữ expected/actual và failure context.
- [ ] Test không so sánh actual với expected được tạo từ chính actual.

### An toàn refactor

- [ ] Baseline test result đã được ghi.
- [ ] Test liên quan chạy lại sau refactor.
- [ ] Isolation, order và parallel behavior không đổi.
- [ ] Cleanup vẫn an toàn khi assertion fail.
- [ ] Report/failure message vẫn đủ thông tin.
- [ ] Thay đổi được thực hiện theo từng nhóm nhỏ.

## 22. Chỉ số theo dõi khả năng bảo trì test code

Không nên dùng số dòng giảm được làm thước đo duy nhất. Một refactor giảm 30% dòng nhưng làm test khó hiểu hơn không phải cải thiện.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Duplication hotspots | Nhóm code lặp theo domain/setup | Xác định nơi có chi phí thay đổi cao |
| Helper reuse with same semantics | Số consumer dùng helper cùng mục đích | Đánh giá abstraction có thực sự dùng chung |
| Helper fan-out | Số test phụ thuộc vào helper | Nhận diện thay đổi có blast radius lớn |
| Abstraction depth | Số tầng gọi từ test tới behavior | Phát hiện helper chain quá sâu |
| Setup-to-assertion ratio | Tỷ lệ setup so với phần kiểm tra | Tìm test bị setup che khuất |
| Test change failure rate | Tỷ lệ thay đổi helper làm test không liên quan fail | Đánh giá coupling |
| Flaky rate after refactor | Tỷ lệ flaky trước/sau | Phát hiện shared state hoặc lifecycle regression |
| Time to diagnose | Thời gian tìm nguyên nhân test fail | Đánh giá readability và evidence |
| Test maintenance lead time | Thời gian cập nhật test khi behavior đổi | Đo chi phí bảo trì |
| Review comprehension feedback | Vấn đề reviewer gặp khi hiểu test | Bổ sung đánh giá định tính |

Các metric cần được đọc cùng code review và failure history. Không đặt mục tiêu giảm helper count hoặc line count một cách máy móc.

## 23. Nguyên tắc vận hành cần ghi nhớ

- Loại bỏ duplication có cùng semantics và cùng lý do thay đổi.
- Không gom code chỉ vì cú pháp giống nhau.
- Tách invariant khỏi variation trước khi tạo helper.
- Giữ điều kiện và expected behavior quan trọng tại test case.
- Dùng helper nhỏ, tên rõ và side effect có thể dự đoán.
- Dùng fixture cho lifecycle, factory/builder cho test data phức tạp.
- Parameterize khi các case cùng behavior và khác input.
- Assertion helper phải giữ expected, actual và context.
- Hạn chế base class lớn, boolean flags và generic test DSL.
- Giữ repetition khi abstraction làm test khó hiểu hơn.
- Refactor từng bước và xác minh behavior sau mỗi thay đổi.
- Đánh giá thành công bằng khả năng đọc, sửa và điều tra, không chỉ số dòng giảm.

Một test suite dễ bảo trì không phải là suite có ít dòng lặp nhất. Đó là suite mà người đọc nhận ra behavior ngay tại test, quy tắc dùng chung có một nơi sở hữu rõ ràng và mỗi thay đổi đều có phạm vi ảnh hưởng dễ dự đoán.
