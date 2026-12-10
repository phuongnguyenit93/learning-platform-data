# Ánh xạ Given, When, Then sang cấu trúc test thực thi

## Mục tiêu học tập

Sau bài học, bạn có thể chuyển quy tắc nghiệp vụ thành kịch bản Given–When–Then có thể chạy; xác định trạng thái tiền điều kiện, hành động và kết quả quan sát được; tổ chức step definition, fixture, test context và assertion; chọn cách ánh xạ cho unit, API, UI và kiểm thử bất đồng bộ; sử dụng Scenario Outline, Examples và Data Table; đồng thời truy vết từ yêu cầu tới kịch bản, mã kiểm thử và kết quả chạy.

## 1. Given–When–Then là cầu nối từ hành vi tới mã kiểm thử

Given–When–Then (GWT) mô tả một tình huống kiểm thử theo ba phần:

- **Given**: trạng thái ban đầu và các điều kiện cần có.
- **When**: sự kiện hoặc hành động được kiểm tra.
- **Then**: kết quả có thể quan sát và xác minh.

GWT thường được viết bằng Gherkin và thực thi qua framework như Cucumber. Giá trị của cách viết này là giúp người viết test, người phát triển và người hiểu nghiệp vụ thống nhất về điều kiện, hành động và kết quả trước khi chọn cách triển khai.

Ví dụ: khách hàng đủ điều kiện sử dụng coupon giảm 10% khi giỏ hàng đạt ngưỡng:

~~~gherkin
Scenario: Áp dụng coupon hợp lệ cho giỏ hàng đủ điều kiện
  Given khách hàng là người mua lần đầu
  And coupon "NEW10" đang hoạt động với mức giảm 10%
  And giỏ hàng có sản phẩm đủ điều kiện trị giá 600000 VND
  When khách hàng áp dụng coupon "NEW10"
  Then số tiền giảm là 60000 VND
  And tổng tiền phải trả là 540000 VND
  And đơn hàng chưa được gửi đi
~~~

Kịch bản xác định trạng thái trước hành động, hành vi được kích hoạt, kết quả mong đợi và một điều kiện âm cần bảo vệ: áp dụng coupon không tự động gửi đơn hàng.

Cùng một quy tắc có thể được kiểm tra trong unit test, API integration test hoặc UI end-to-end test. Điều cần giữ nhất quán là ý nghĩa của Given, When và Then.

## 2. Phân rã quy tắc nghiệp vụ thành ba phần

Trước khi viết Gherkin hoặc code, hãy xác định điều kiện, hành động và kết quả.

### 2.1. Given: trạng thái ban đầu

Given mô tả những điều kiện phải đúng trước khi hành động xảy ra:
- Người dùng, vai trò hoặc quyền truy cập.
- Dữ liệu hiện có và trạng thái đối tượng.
- Cấu hình hoặc feature flag.
- Thời gian, múi giờ hoặc deadline.
- Trạng thái dịch vụ phụ thuộc.
- Các điều kiện biên của dữ liệu đầu vào.

Given nên mô tả trạng thái nghiệp vụ, không biến thành danh sách thao tác giao diện.

Ví dụ tốt:

~~~gherkin
Given tài khoản của khách hàng đang hoạt động
And khách hàng có số dư khả dụng là 100000 VND
~~~

Ví dụ kém:

~~~gherkin
Given tôi mở trình duyệt
And tôi nhấn vào menu tài khoản
And tôi nhập số dư vào ô văn bản
~~~

Ví dụ thứ hai mô tả thao tác chuẩn bị UI thay vì điều kiện nghiệp vụ. Các thao tác giao diện có thể cần trong UI test, nhưng nên được giữ trong helper hoặc page object nếu chúng không phải hành vi đang kiểm tra.

### 2.2. When: hành động hoặc sự kiện kích hoạt

When mô tả hành động làm hệ thống chuyển từ trạng thái ban đầu sang trạng thái cần kiểm tra:
- Gửi request.
- Nhấn xác nhận.
- Áp dụng coupon.
- Chuyển trạng thái đơn.
- Nhận message.
- Đến thời điểm deadline.
- Dependency trả về kết quả.

Kịch bản thường nên có một hành động nghiệp vụ chính. Khi có nhiều hành động độc lập, tách thành các kịch bản để xác định rõ nguyên nhân của kết quả. Một chuỗi thao tác chỉ nên nằm trong When khi nó là một hành vi nghiệp vụ thống nhất hoặc một quy trình mà test cần kiểm tra như một đơn vị.

Ví dụ:

~~~gherkin
When khách hàng áp dụng coupon "NEW10"
~~~

Câu này nêu hành động ở ngôn ngữ nghiệp vụ. Cách gửi HTTP request hoặc click nút thuộc lớp triển khai step definition.

### 2.3. Then: kết quả có thể quan sát

Then mô tả điều mà người dùng, API client hoặc hệ thống liên quan có thể quan sát:
- Giá trị trả về.
- Trạng thái hiển thị.
- Bản ghi được tạo hoặc cập nhật.
- Event được phát.
- Tác động không được phép xảy ra.
- Lỗi hoặc thông báo theo hợp đồng.

Then phải có kỳ vọng cụ thể. “Hệ thống hoạt động đúng” hoặc “xử lý thành công” không đủ để làm assertion.

~~~gherkin
Then số tiền giảm là 60000 VND
And tổng tiền phải trả là 540000 VND
And đơn hàng chưa được gửi đi
~~~

Các assertion này kiểm tra kết quả nghiệp vụ, không phụ thuộc cách code bên trong tính chiết khấu.

## 3. Quy trình ánh xạ từ yêu cầu sang test thực thi

Một luồng làm việc có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu và quy tắc nghiệp vụ"] --> B["Xác định điều kiện Given"]
    B --> C["Xác định hành động When"]
    C --> D["Xác định kết quả Then"]
    D --> E["Viết kịch bản Gherkin"]
    E --> F["Ánh xạ sang step definitions"]
    F --> G["Chuẩn bị fixture và test context"]
    G --> H["Thực thi qua interface phù hợp"]
    H --> I["Assertion và báo cáo"]
    I --> J["Truy vết tới requirement"]
~~~

Các bước:

1. **Làm rõ quy tắc:** xác định điều kiện, ngoại lệ, giá trị biên và trạng thái liên quan.
2. **Chọn tình huống:** viết một kịch bản cho một kết quả nghiệp vụ có ý nghĩa.
3. **Viết GWT:** giữ ngôn ngữ dễ hiểu, không gắn với chi tiết triển khai.
4. **Tạo ánh xạ:** mỗi câu Gherkin liên kết với step definition có trách nhiệm rõ ràng.
5. **Chuẩn bị dữ liệu:** dùng fixture hoặc builder để tạo trạng thái Given.
6. **Thực thi hành động:** gọi public API, application service hoặc giao diện thực tế phù hợp với tầng test.
7. **Xác minh kết quả:** Then kiểm tra kết quả và invariant liên quan.
8. **Lưu truy vết:** liên kết scenario, test ID, requirement và kết quả chạy.

Không nên bắt đầu bằng việc viết nhiều step definition rồi mới tìm quy tắc nghiệp vụ để lấp vào. Hãy xác định kỳ vọng trước để tránh test chỉ kiểm tra rằng code đã được gọi.

## 4. Ánh xạ GWT sang Arrange–Act–Assert

Arrange–Act–Assert (AAA) là cấu trúc phổ biến của một test tự động:

| GWT | AAA | Trách nhiệm |
|---|---|---|
| Given | Arrange | Chuẩn bị trạng thái, dữ liệu và dependency |
| When | Act | Thực hiện hành động đang kiểm tra |
| Then | Assert | Kiểm tra kết quả và invariant |

Ví dụ unit test cùng quy tắc coupon:

~~~java
@Test
void appliesTenPercentDiscountToEligibleFirstOrder() {
    // Arrange / Given
    Customer customer = Customer.firstTimeCustomer();
    Cart cart = Cart.withEligibleSubtotal(new BigDecimal("600000"));
    Coupon coupon = Coupon.activePercentage("NEW10", 10);

    // Act / When
    CheckoutResult result = checkout.applyCoupon(customer, cart, coupon);

    // Assert / Then
    assertEquals(
        0,
        new BigDecimal("60000").compareTo(result.discountAmount())
    );
    assertEquals(
        0,
        new BigDecimal("540000").compareTo(result.totalPayable())
    );
    assertFalse(result.orderSubmitted());
}
~~~

AAA phù hợp với unit test vì không cần lớp mô tả Gherkin ở giữa. GWT hữu ích khi cần diễn đạt hành vi theo ngôn ngữ chung hoặc dùng chung kịch bản với nhiều stakeholder. Hai cách bổ trợ nhau: GWT là lớp mô tả bên ngoài, còn step definition gọi helper được tổ chức theo AAA.

### 4.1. Một Then có thể cần nhiều assertion

Một hành vi có thể tạo ra nhiều hậu điều kiện. Ví dụ, khi hoàn tiền:
- Trạng thái payment chuyển sang REFUNDED.
- Refund record được liên kết với payment gốc.
- Số tiền refund không vượt số tiền đã capture.
- Event refund được ghi vào outbox.
- Không tạo thêm một capture mới.

Có thể dùng nhiều Then/And để biểu đạt các hậu điều kiện độc lập. Assertion nên kiểm tra cùng một kết quả nghiệp vụ và tránh kiểm tra chi tiết không liên quan.

### 4.2. Given có thể có nhiều điều kiện

Một scenario thường có nhiều Given vì trạng thái ban đầu gồm nhiều yếu tố. Mỗi điều kiện nên có ý nghĩa độc lập và có thể tái sử dụng. Không gom nhiều điều kiện không liên quan vào một câu dài; các bước riêng giúp xác định fixture nào gây lỗi khi setup thất bại.

## 5. Tổ chức Feature, Scenario và Step Definition

Trong Cucumber, file .feature chứa Feature, Rule, Background, Scenario, Scenario Outline, Examples và các bước Gherkin. Mã glue code chứa các step definition khớp với câu bước.

Ví dụ cấu trúc thư mục:

~~~text
src/test/
  resources/
    features/
      checkout/
        coupon.feature
  java/
    steps/
      checkout/
        CouponSteps.java
    support/
      CheckoutWorld.java
      CheckoutFixtures.java
    clients/
      CheckoutApiClient.java
    assertions/
      CheckoutAssertions.java
~~~

Tên thư mục chỉ là một cách tổ chức. Dự án có thể dùng cấu trúc khác, miễn là trách nhiệm rõ và step definition được framework phát hiện.

### 5.1. Feature file

Feature nên đặt tên theo năng lực hoặc quy tắc người dùng nhận được:

~~~gherkin
Feature: Áp dụng coupon khi thanh toán

  Rule: Coupon chỉ áp dụng cho khách hàng và giỏ hàng đủ điều kiện

    Scenario: Áp dụng coupon hợp lệ cho giỏ hàng đủ điều kiện
      Given khách hàng là người mua lần đầu
      And coupon "NEW10" đang hoạt động với mức giảm 10%
      And giỏ hàng có sản phẩm đủ điều kiện trị giá 600000 VND
      When khách hàng áp dụng coupon "NEW10"
      Then số tiền giảm là 60000 VND
      And tổng tiền phải trả là 540000 VND
      And đơn hàng chưa được gửi đi
~~~

Feature mô tả khả năng; Rule mô tả quy tắc; Scenario mô tả một ví dụ cụ thể. Không cần thêm Rule nếu feature chỉ có một quy tắc đơn giản.

### 5.2. Step definition

Step definition nhận tham số từ câu Gherkin, gọi fixture hoặc hành động của hệ thống và lưu kết quả cần thiết cho bước tiếp theo.

Ví dụ Java với Cucumber:

~~~java
public final class CouponSteps {
    private final CheckoutWorld world;

    public CouponSteps(CheckoutWorld world) {
        this.world = world;
    }

    @Given("khách hàng là người mua lần đầu")
    public void firstTimeCustomer() {
        world.customer = world.fixtures.createFirstTimeCustomer();
    }

    @Given("coupon {string} đang hoạt động với mức giảm {int}%")
    public void activeCoupon(String code, int percentage) {
        world.fixtures.createActivePercentageCoupon(code, percentage);
    }

    @Given("giỏ hàng có sản phẩm đủ điều kiện trị giá {int} VND")
    public void eligibleCart(int amount) {
        world.cart = world.fixtures.createEligibleCart(
            world.customer,
            BigDecimal.valueOf(amount)
        );
    }

    @When("khách hàng áp dụng coupon {string}")
    public void applyCoupon(String code) {
        world.result = world.checkout.applyCoupon(
            world.customer.id(),
            world.cart.id(),
            code
        );
    }

    @Then("số tiền giảm là {int} VND")
    public void discountIs(int expectedAmount) {
        assertEquals(
            0,
            BigDecimal.valueOf(expectedAmount)
                .compareTo(world.result.discountAmount())
        );
    }

    @Then("tổng tiền phải trả là {int} VND")
    public void totalPayableIs(int expectedAmount) {
        assertEquals(
            0,
            BigDecimal.valueOf(expectedAmount)
                .compareTo(world.result.totalPayable())
        );
    }

    @Then("đơn hàng chưa được gửi đi")
    public void orderHasNotBeenSubmitted() {
        assertFalse(world.orders.existsForCart(world.cart.id()));
    }
}
~~~

Đoạn mã giả định các fixture và application service đã được cấu hình trong test container. CheckoutWorld giữ trạng thái của một scenario, còn CheckoutFixtures tạo dữ liệu. Các dependency được tiêm qua constructor.

### 5.3. Scenario-scoped context

Các step trong cùng một scenario thường cần chia sẻ dữ liệu: customer ID, cart ID, response hoặc event ID. Có thể dùng một object context được tạo mới cho mỗi scenario.

~~~java
public final class CheckoutWorld {
    Customer customer;
    Cart cart;
    CheckoutResult result;

    final CheckoutFixtures fixtures;
    final CheckoutService checkout;
    final OrderRepository orders;

    public CheckoutWorld(
        CheckoutFixtures fixtures,
        CheckoutService checkout,
        OrderRepository orders
    ) {
        this.fixtures = fixtures;
        this.checkout = checkout;
        this.orders = orders;
    }
}
~~~

Với Cucumber PicoContainer, object được inject theo vòng đời scenario. Cần xác minh cấu hình DI thực tế của dự án; không dùng static mutable context dùng chung cho mọi scenario.

Lợi ích của context theo scenario:
- Không rò dữ liệu giữa các scenario.
- Có một nơi lưu kết quả của When.
- Step definition ngắn và tập trung.
- Có thể chạy scenario song song nếu dependency và fixture được cô lập.

Không nên đưa mọi helper và toàn bộ trạng thái ứng dụng vào một world object khổng lồ. Chỉ giữ dữ liệu mà các step thực sự cần chia sẻ.

## 6. Phân chia trách nhiệm giữa các lớp

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| Feature/Scenario | Diễn đạt hành vi nghiệp vụ | Chứa selector CSS hoặc SQL |
| Step definition | Chuyển câu Gherkin thành lời gọi helper | Chứa toàn bộ logic nghiệp vụ |
| Scenario context | Giữ dữ liệu của scenario hiện tại | Lưu trạng thái dùng chung giữa test |
| Fixture/Builder | Tạo dữ liệu và trạng thái ban đầu | Thực hiện hành vi đang được kiểm tra |
| API client/Page object | Giao tiếp với interface cần kiểm tra | Quyết định expected business result |
| Assertion helper | Kiểm tra kết quả theo hợp đồng | Tạo dữ liệu ẩn hoặc sửa trạng thái |
| Hook | Khởi tạo và dọn tài nguyên theo vòng đời | Thay thế các bước nghiệp vụ cần nhìn thấy |

### 6.1. Step definition nên mỏng

Một step definition tốt thường:
1. Nhận tham số.
2. Gọi fixture, client hoặc application service.
3. Lưu kết quả vào context nếu cần.
4. Để assertion nằm ở Then hoặc assertion helper.

Không nên viết truy vấn SQL phức tạp, tính lại quy tắc chiết khấu hoặc điều khiển nhiều trang UI ngay trong một method step.

### 6.2. Fixture không được làm thay hành vi đang kiểm tra

Giả sử test kiểm tra chức năng áp dụng coupon. Fixture có thể tạo customer, cart và coupon ở trạng thái ban đầu. Fixture không được tự tính discount rồi ghi kết quả đã giảm vào database. Nếu làm vậy, test chỉ xác minh dữ liệu setup, không kiểm tra hành vi áp dụng coupon.

Fixture cần tạo **precondition**, còn When phải gọi đúng hành vi cần kiểm tra.

### 6.3. Page object và API client

Nếu When là thao tác trên UI, step definition có thể gọi page object:

~~~java
@When("khách hàng áp dụng coupon {string}")
public void applyCouponOnPage(String code) {
    world.checkoutPage.applyCoupon(code);
}
~~~

Page object quản lý selector, thao tác và trạng thái trang. Step definition vẫn giữ ngôn ngữ nghiệp vụ.

Nếu When là API request:

~~~java
@When("client áp dụng coupon {string} cho giỏ hàng")
public void applyCouponThroughApi(String code) {
    world.response = world.checkoutApi.applyCoupon(
        world.cart.id(),
        code
    );
}
~~~

API client quản lý HTTP method, header, serialization và response. Then kiểm tra status, response body và tác động nghiệp vụ phù hợp.

Hai đoạn UI và API trên là các biến thể của step. Khi triển khai, page object hoặc API client phải được inject trực tiếp hoặc được khai báo trong scenario context tương ứng.

## 7. Ánh xạ GWT theo từng tầng kiểm thử

Không phải mọi GWT scenario đều cần chạy qua trình duyệt. Chọn interface thấp nhất có thể chứng minh quy tắc cần kiểm tra, trừ khi hành vi ở tầng cao chính là mục tiêu.

| Tầng test | Given | When | Then |
|---|---|---|---|
| Unit | Tạo object và dependency giả | Gọi method hoặc domain service | Kiểm tra kết quả và invariant |
| Component | Khởi tạo component với dependency được kiểm soát | Gọi interface của component | Kiểm tra response, event hoặc state |
| API integration | Seed dữ liệu qua fixture/API | Gửi HTTP request | Kiểm tra status, body và persistence |
| UI end-to-end | Chuẩn bị user, dữ liệu và trạng thái trang | Thực hiện thao tác người dùng | Kiểm tra UI và kết quả nghiệp vụ |
| Contract | Đặt provider state hoặc mock contract | Gửi request theo contract | Kiểm tra schema và semantics response |
| Async/event | Chuẩn bị consumer và message | Publish event hoặc kích hoạt job | Chờ điều kiện và kiểm tra side effect |

### 7.1. Given trong unit test

Tạo dữ liệu trực tiếp bằng builder hoặc constructor. Không cần Gherkin nếu scenario chỉ phục vụ kiểm tra một method.

### 7.2. Given trong API test

Dùng fixture hoặc endpoint hỗ trợ test để tạo trạng thái ban đầu. Tránh gọi nhiều API công khai chỉ để setup nếu điều đó khiến test chậm và phụ thuộc vào nhiều quy trình ngoài phạm vi.

### 7.3. Given trong UI test

Có thể tạo user và dữ liệu qua API hoặc database fixture, sau đó mở trang cần kiểm tra. Nếu luồng đăng ký hoặc tạo đơn là hành vi đang test, phải thực hiện nó qua UI thay vì bypass bằng fixture.

### 7.4. Then trong UI test

Kiểm tra những gì người dùng có thể quan sát như thông báo, số tiền, trạng thái nút hoặc danh sách đơn hàng. Với invariant quan trọng như “chỉ có một order được tạo”, có thể kiểm tra thêm qua API hoặc database read-only sau hành động.

Không để UI test phụ thuộc vào class name hoặc cấu trúc DOM nội bộ nếu có thể dùng role, label hoặc accessible name ổn định.

## 8. Background, Hooks và dữ liệu dùng chung

### 8.1. Background

Background chứa các Given thật sự chung cho mọi scenario trong cùng một Rule hoặc Feature.

~~~gherkin
Feature: Quản lý giỏ hàng

  Background:
    Given khách hàng đã đăng nhập
    And giỏ hàng đang mở

  Scenario: Thêm sản phẩm vào giỏ
    When khách hàng thêm sản phẩm "SKU-01"
    Then giỏ hàng có sản phẩm "SKU-01"

  Scenario: Xóa sản phẩm khỏi giỏ
    Given giỏ hàng có sản phẩm "SKU-01"
    When khách hàng xóa sản phẩm "SKU-01"
    Then giỏ hàng không còn sản phẩm "SKU-01"
~~~

Dùng Background khi các điều kiện chung giúp người đọc hiểu bối cảnh. Nếu Background dài hoặc chứa quá nhiều điều kiện không cần cho từng scenario, hãy chuyển một phần sang fixture hoặc tách Feature.

### 8.2. Hooks

Hooks như Before và After phục vụ vòng đời kỹ thuật:
- Tạo context.
- Khởi tạo browser hoặc API client.
- Cấp namespace dữ liệu riêng.
- Chụp screenshot khi thất bại.
- Dọn tài nguyên tạm.
- Đóng connection hoặc browser.

Không giấu điều kiện nghiệp vụ quan trọng trong hook. Nếu scenario cần khách hàng VIP hoặc coupon hết hạn, hãy thể hiện điều kiện đó trong Given để người đọc hiểu test.

### 8.3. Cleanup

Cleanup phải an toàn ngay cả khi scenario thất bại giữa chừng. Dùng ID duy nhất theo scenario để chỉ dọn dữ liệu thuộc test đó. Không xóa dữ liệu dùng chung của các test khác.

Với external side effect, cleanup có thể không thể hoàn tác hoàn toàn. Dùng sandbox provider, fake dependency hoặc tài khoản test chuyên dụng; ghi nhận và xử lý tác động còn lại theo chính sách.

## 9. Scenario Outline và Examples

Khi cùng một hành vi cần kiểm tra với nhiều bộ dữ liệu, dùng Scenario Outline và Examples.

~~~gherkin
Scenario Outline: Từ chối coupon không đủ điều kiện
  Given khách hàng là người mua lần đầu
  And coupon "<code>" có trạng thái "<status>"
  And giỏ hàng có sản phẩm đủ điều kiện trị giá <subtotal> VND
  When khách hàng áp dụng coupon "<code>"
  Then coupon bị từ chối với lý do "<reason>"
  And tổng tiền phải trả vẫn là <subtotal> VND

  Examples:
    | code     | status   | subtotal | reason          |
    | EXPIRED  | expired  | 600000   | coupon_expired  |
    | DISABLED | inactive | 600000   | coupon_inactive |
    | MIN500   | active   | 499999   | minimum_not_met |
~~~

Framework thực thi scenario một lần cho mỗi dòng Examples. Điều này hữu ích cho các trường hợp cùng cấu trúc nhưng khác dữ liệu.

Lưu ý:
- Tên cột phải thể hiện ý nghĩa.
- Mỗi dòng nên đại diện cho một trường hợp có expected result rõ.
- Không nhồi nhiều biến không liên quan vào một Outline.
- Nếu expected result khác nhau đáng kể hoặc có luồng setup khác, hãy tách scenario.
- Chọn dữ liệu đại diện cho lớp tương đương và giá trị biên, tránh tạo bảng khổng lồ chỉ để tăng số lượng dòng.

### 9.1. Dùng Scenario Outline cho giá trị biên

Nếu điều kiện là subtotal phải lớn hơn hoặc bằng 500000 VND, hãy kiểm tra:
- 499999: dưới ngưỡng.
- 500000: đúng ngưỡng.
- 500001: trên ngưỡng.

~~~gherkin
Scenario Outline: Kiểm tra ngưỡng tối thiểu của coupon
  Given coupon "MIN500" đang hoạt động
  And giỏ hàng có subtotal <subtotal> VND
  When khách hàng áp dụng coupon "MIN500"
  Then kết quả áp dụng coupon là "<result>"

  Examples:
    | subtotal | result   |
    | 499999   | rejected |
    | 500000   | accepted |
    | 500001   | accepted |
~~~

Kết quả test gắn trực tiếp với quy tắc biên, giúp phát hiện lỗi dùng toán tử lớn hơn thay cho lớn hơn hoặc bằng.

## 10. Data Table và Doc String

Dùng Data Table khi một Given cần danh sách dữ liệu có cấu trúc, ví dụ các dòng hàng trong giỏ:

~~~gherkin
Given giỏ hàng chứa các sản phẩm:
  | sku    | quantity | unitPrice |
  | SKU-01 | 2        | 100000    |
  | SKU-02 | 1        | 300000    |
~~~

Step definition nhận bảng dữ liệu và chuyển thành input cho fixture:

~~~java
@Given("giỏ hàng chứa các sản phẩm:")
public void cartContainsItems(DataTable table) {
    List<CartLineInput> lines = table.asMaps(String.class, String.class)
        .stream()
        .map(row -> new CartLineInput(
            row.get("sku"),
            Integer.parseInt(row.get("quantity")),
            new BigDecimal(row.get("unitPrice"))
        ))
        .collect(Collectors.toList());
    world.cart = world.fixtures.createCart(world.customer, lines);
}
~~~

Cách ánh xạ DataTable phụ thuộc vào thư viện và phiên bản Cucumber đang dùng. Với bảng nhiều cột, chuyển từ map sang object tường minh giúp kiểm soát kiểu số và tên cột; cần import BigDecimal, Collectors và các kiểu dữ liệu tương ứng.

Doc String phù hợp với payload hoặc nội dung dài:

~~~gherkin
Given API nhận payload:
  """
  {
    "couponCode": "NEW10",
    "cartId": "CART-100"
  }
  """
~~~

Không dùng Data Table hoặc Doc String để che giấu một quy tắc nghiệp vụ phức tạp. Hãy đặt tên step sao cho người đọc hiểu dữ liệu đó đại diện cho điều gì.

## 11. Viết step definition ổn định và dễ tái sử dụng

Một step nên mô tả một hành động hoặc điều kiện có ý nghĩa. Các câu sau quá phụ thuộc vào cách triển khai:

~~~gherkin
When tôi click vào nút có id "apply-coupon"
Then phần tử ".discount-value" hiển thị "60000"
~~~

Chúng dễ hỏng khi UI thay đổi và không thể dùng lại cho API hoặc unit test.

Có thể viết:

~~~gherkin
When khách hàng áp dụng coupon "NEW10"
Then số tiền giảm là 60000 VND
~~~

Trong page object, chi tiết selector được giữ ở một nơi. Trong API client, hành động được thực hiện qua endpoint. Scenario vẫn mô tả cùng một hành vi nghiệp vụ.

### 11.1. Tránh step quá tổng quát

~~~gherkin
When người dùng thực hiện hành động
Then kết quả thành công
~~~

Step quá tổng quát khiến người đọc không biết test đang kiểm tra gì. Tên step nên nêu đối tượng và hành động cụ thể.

### 11.2. Tránh step quá chuyên biệt

Không cần tạo một step riêng cho mọi ID hoặc con số nếu các trường hợp có cùng semantics. Tham số hóa:

~~~gherkin
Given tài khoản có số dư <balance> VND
~~~

thay vì tạo các câu riêng cho từng số dư. Tuy nhiên, đừng tham số hóa đến mức câu step khó đọc hoặc cho phép tổ hợp dữ liệu vô nghĩa.

### 11.3. Tránh step definition trùng khớp

Nếu nhiều step definition khớp cùng một câu Gherkin, framework có thể báo ambiguous step. Dùng từ vựng nhất quán, expression rõ ràng và tìm kiếm step hiện có trước khi thêm step mới.

Một thư viện step dùng chung cần có quy ước tên và ownership để tránh nhiều nhóm tạo các biến thể gần giống nhau.

## 12. Assertion trong Then: kiểm tra kết quả nghiệp vụ

Then nên kiểm tra giá trị kỳ vọng và các invariant quan trọng.

Với ví dụ coupon:
- Discount amount đúng.
- Total payable đúng.
- Coupon được ghi nhận là đã áp dụng.
- Order chưa được submit nếu hành động chỉ là preview.
- Không có side effect ngoài phạm vi.

Không chỉ assert rằng HTTP status là 200 hoặc button đã đổi màu. Status 200 có thể đi kèm kết quả nghiệp vụ sai; UI cập nhật có thể chưa được lưu.

### 12.1. Kiểm tra cả kết quả dương và âm

Kết quả dương: coupon hợp lệ được áp dụng.

Kết quả âm: coupon không hợp lệ bị từ chối và không thay đổi giá trị thanh toán.

~~~gherkin
Then coupon bị từ chối với lý do "coupon_expired"
And tổng tiền phải trả vẫn là 600000 VND
And không có coupon nào được ghi nhận trên đơn
~~~

Điều kiện “không có tác động” thường quan trọng như kết quả thành công.

### 12.2. Tránh assertion trùng lặp

Không cần kiểm tra cùng một giá trị ở mọi tầng trong cùng một scenario nếu assertion đó không bổ sung bằng chứng. Hãy phân chia:
- Unit test kiểm tra quy tắc tính toán.
- API test kiểm tra hợp đồng request/response và persistence.
- UI test kiểm tra luồng người dùng và trạng thái hiển thị.

### 12.3. Không assert chi tiết nội bộ không ổn định

Tránh kiểm tra:
- Tên private method.
- Thứ tự gọi helper nội bộ không thuộc hợp đồng.
- Số lần một hàm thuần được gọi nếu không phải yêu cầu hiệu năng hoặc đồng bộ.
- Cấu trúc object nội bộ có thể thay đổi mà không ảnh hưởng hành vi.

Hãy assert qua public contract hoặc observable behavior.

## 13. Kiểm thử bất đồng bộ trong GWT

Với queue, event, callback hoặc background job, When có thể chỉ phát tín hiệu và kết quả xuất hiện sau đó. Then cần chờ điều kiện với timeout hữu hạn.

~~~gherkin
When hệ thống nhận event "OrderPaid"
Then đơn hàng chuyển sang trạng thái "READY_TO_SHIP"
And có một shipment request được tạo
~~~

Trong implementation, dùng polling theo điều kiện:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> {
        assertEquals(
            OrderStatus.READY_TO_SHIP,
            orderRepository.findById(orderId).status()
        );
    });
~~~

Đây là ví dụ dùng thư viện Awaitility. Có thể dùng cơ chế chờ tương đương trong framework khác.

Không dùng Thread.sleep cố định rồi giả định công việc đã xong. Polling theo điều kiện giúp test kết thúc ngay khi đạt kết quả và thất bại rõ khi hết timeout.

Để test ổn định:
- Dùng correlation ID hoặc message ID riêng.
- Chờ đúng đối tượng của scenario.
- Có timeout và thông báo lỗi hữu ích.
- Dọn queue hoặc namespace sau test.
- Không dùng một điều kiện tổng quát có thể bị thỏa bởi dữ liệu của scenario khác.

## 14. Dữ liệu, thời gian và tính cô lập

### 14.1. Dữ liệu độc lập theo scenario

Mỗi scenario nên có dữ liệu riêng:
- Customer ID riêng.
- Cart ID riêng.
- Coupon code riêng hoặc namespace riêng.
- Correlation ID riêng.
- External reference riêng.

Không dựa vào thứ tự chạy test. Scenario B không được cần Scenario A chạy trước để tạo dữ liệu.

### 14.2. Đồng hồ và thời gian

Với coupon hết hạn, subscription hoặc deadline, không phụ thuộc thời gian thực của máy chạy test. Inject clock hoặc cố định thời điểm trong fixture.

Ví dụ:
- Given thời điểm hiện tại là 2026-12-10T10:00:00Z.
- Given coupon hết hạn lúc 09:59:59Z.
- When áp dụng coupon.
- Then coupon bị từ chối vì đã hết hạn.

Đồng bộ múi giờ và định dạng thời gian. Kiểm tra cả thời điểm đúng ranh giới nếu quy tắc dùng expiresAt >= now hoặc expiresAt > now.

### 14.3. Dọn dữ liệu và transaction rollback

Transaction rollback có thể hữu ích với test chạy trong một database transaction duy nhất. Nhưng nó không tự dọn:
- Message đã publish.
- Email đã gửi.
- Request tới provider.
- Job chạy ở process khác.
- Dữ liệu ở database khác.

Hãy dùng sandbox, fake server, test namespace hoặc cleanup có định danh. Đừng giả định rollback cục bộ hoàn tác mọi side effect.

## 15. Truy vết từ yêu cầu tới scenario và mã test

Một scenario có giá trị khi người xem có thể biết nó kiểm tra quy tắc nào và bằng chứng nằm ở đâu.

Có thể quản lý:
- Requirement ID hoặc rule ID.
- Feature file và scenario name.
- Test ID trong hệ thống báo cáo.
- Step definition hoặc test method.
- Test layer và environment.
- Dữ liệu fixture hoặc dataset.
- Kết quả chạy và build/commit tương ứng.
- Defect liên quan nếu test thất bại.

Ví dụ bảng truy vết:

| Requirement | Scenario/Test ID | Tầng | Kết quả cần chứng minh |
|---|---|---|---|
| REQ-COUPON-01: coupon hợp lệ giảm 10% | CP-01 | API integration | Discount và total chính xác |
| REQ-COUPON-02: coupon hết hạn bị từ chối | CP-02 | API integration | Không áp dụng coupon |
| REQ-COUPON-03: subtotal tối thiểu 500000 | CP-03 đến CP-05 | Unit/API | Đúng dưới, tại và trên biên |
| REQ-COUPON-04: preview không submit đơn | CP-06 | UI/API | Không phát sinh order |

Nếu hệ thống hỗ trợ tag, có thể dùng tag theo requirement, tầng hoặc nhóm chạy:

~~~gherkin
@REQ-COUPON-01 @api @smoke
Scenario: Áp dụng coupon hợp lệ cho giỏ hàng đủ điều kiện
  ...
~~~

Tag nên có quy ước rõ và được dùng trong pipeline hoặc báo cáo. Không tạo tag tùy tiện mà không có người quản lý.

## 16. Phân loại test và tổ chức bộ scenario

Không phải mọi scenario đều nên chạy ở mỗi lần build.

Có thể chia:
- **Smoke:** các hành vi cốt lõi, thời gian chạy ngắn.
- **Regression:** các quy tắc nghiệp vụ đã ổn định và các lỗi từng gặp.
- **Boundary:** giá trị biên và lớp tương đương.
- **Integration:** kiểm tra tương tác database, queue hoặc provider sandbox.
- **End-to-end:** một số luồng người dùng quan trọng từ đầu tới cuối.
- **Negative/security:** quyền truy cập, dữ liệu sai và hành vi bị cấm.

Dùng tag hoặc test suite để chọn nhóm chạy. Đừng để một Feature lớn chứa hàng trăm scenario UI chậm nếu nhiều quy tắc có thể được kiểm tra ở unit hoặc API layer.

## 17. Ví dụ mở rộng: coupon hợp lệ và không hợp lệ

Giả sử quy tắc:
- Coupon phải active và chưa hết hạn.
- Khách hàng phải là người mua lần đầu.
- Giỏ hàng phải có sản phẩm đủ điều kiện.
- Subtotal phải từ 500000 VND trở lên.
- Coupon giảm 10%, không vượt giới hạn tối đa nếu có.
- Áp dụng coupon chỉ cập nhật bản preview; chưa gửi đơn hàng.

Một bộ scenario có thể gồm:

~~~gherkin
Feature: Áp dụng coupon khi thanh toán

  Rule: Coupon chỉ áp dụng khi khách hàng và giỏ hàng đủ điều kiện

    Scenario: Áp dụng coupon hợp lệ
      Given khách hàng là người mua lần đầu
      And coupon "NEW10" đang hoạt động với mức giảm 10%
      And giỏ hàng có sản phẩm đủ điều kiện trị giá 600000 VND
      When khách hàng áp dụng coupon "NEW10"
      Then số tiền giảm là 60000 VND
      And tổng tiền phải trả là 540000 VND
      And đơn hàng chưa được gửi đi

    Scenario: Từ chối coupon khi khách hàng đã mua trước đó
      Given khách hàng đã có một đơn hàng hoàn tất
      And coupon "NEW10" đang hoạt động
      And giỏ hàng có sản phẩm đủ điều kiện trị giá 600000 VND
      When khách hàng áp dụng coupon "NEW10"
      Then coupon bị từ chối với lý do "first_order_only"
      And tổng tiền phải trả vẫn là 600000 VND

    Scenario Outline: Kiểm tra ngưỡng tối thiểu
      Given khách hàng là người mua lần đầu
      And coupon "MIN500" đang hoạt động
      And giỏ hàng có subtotal <subtotal> VND
      When khách hàng áp dụng coupon "MIN500"
      Then kết quả áp dụng coupon là "<result>"

      Examples:
        | subtotal | result   |
        | 499999   | rejected |
        | 500000   | accepted |
        | 500001   | accepted |
~~~

Kịch bản đầu kiểm tra đường thành công. Kịch bản thứ hai kiểm tra điều kiện khách hàng. Outline kiểm tra giá trị biên. Mỗi scenario có một lý do rõ để tồn tại và có thể liên kết với requirement tương ứng.

## 18. Các lỗi thiết kế thường gặp

- **Given chứa hành động cần kiểm tra:** fixture thực hiện luôn nghiệp vụ. Khi chạy When, test không còn kiểm tra được hành vi. Hãy giữ Given ở trạng thái tiền điều kiện.
- **When chứa nhiều hành động độc lập:** không xác định được hành động nào tạo ra lỗi. Tách thành scenario riêng hoặc mô hình hóa một workflow có chủ đích.
- **Then quá mơ hồ:** “thành công” không chỉ ra kỳ vọng. Assert giá trị, trạng thái hoặc side effect cụ thể.
- **Step definition chứa toàn bộ logic:** khó tái sử dụng và khó tìm nguyên nhân lỗi. Chia fixture, client, page object và assertion helper.
- **Step phụ thuộc selector UI:** thay đổi DOM làm hỏng scenario dù quy tắc nghiệp vụ không đổi. Giữ selector trong page object.
- **Static context dùng chung:** scenario chạy song song có thể ghi đè dữ liệu của nhau. Dùng context theo scenario.
- **Dùng Background quá dài:** người đọc khó thấy điều kiện riêng. Chỉ giữ setup chung thực sự cần thiết.
- **Hook che giấu nghiệp vụ:** người đọc không biết trạng thái ban đầu đến từ đâu. Thể hiện điều kiện quan trọng trong Given.
- **Scenario Outline quá rộng:** tổ hợp dữ liệu không hợp lệ làm test khó hiểu. Chia theo nhóm quy tắc có cùng expected behavior.
- **Dùng sleep cho async:** test flaky và chậm. Chờ điều kiện có timeout.
- **Assertion chỉ kiểm tra HTTP 200:** status thành công không chứng minh nghiệp vụ đúng. Kiểm tra body, persistence và invariant.
- **Chỉ kiểm tra đường thành công:** lỗi và điều kiện không hợp lệ có thể bị bỏ sót. Thêm negative và boundary scenarios.
- **Dữ liệu phụ thuộc thứ tự chạy:** test không độc lập. Tạo fixture riêng và ID duy nhất.
- **Cleanup không đầy đủ:** queue hoặc provider còn side effect từ lần trước. Dùng sandbox và cleanup theo namespace.
- **Không có truy vết:** không biết scenario bảo vệ yêu cầu nào. Liên kết requirement ID với test ID và báo cáo.

## 19. Checklist ánh xạ GWT sang test thực thi

### Trước khi viết scenario
- Quy tắc nghiệp vụ và nguồn expected result đã rõ.
- Given mô tả trạng thái ban đầu.
- When xác định một hành động hoặc sự kiện chính.
- Then mô tả kết quả quan sát được.
- Có tình huống âm và giá trị biên khi phù hợp.
- Scenario có thể liên kết với requirement ID.

### Khi viết Gherkin
- Feature và Scenario có tên theo hành vi.
- Step dùng ngôn ngữ nghiệp vụ rõ ràng.
- Không chứa selector, SQL hoặc chi tiết code.
- Background chỉ chứa điều kiện chung.
- Scenario Outline chỉ gom các trường hợp có cùng cấu trúc.
- Data Table/Doc String dùng đúng loại dữ liệu.

### Khi triển khai
- Step definition mỏng và không trùng khớp.
- Context có vòng đời theo scenario.
- Fixture chỉ chuẩn bị precondition.
- When gọi đúng interface của tầng test.
- Then kiểm tra outcome và invariant.
- Async wait có timeout.
- Clock, random và external dependency được kiểm soát khi cần.
- Cleanup an toàn và không ảnh hưởng test khác.

### Khi chạy và bàn giao
- Scenario chạy độc lập và có thể chạy song song nếu được thiết kế.
- Báo cáo chỉ ra scenario và step thất bại.
- Test ID liên kết requirement.
- Lưu build/commit và environment cần thiết để tái hiện.
- Không có dữ liệu hoặc side effect rò giữa các lần chạy.

## 20. Nguyên tắc thực hành

Hãy bắt đầu từ quy tắc nghiệp vụ và xác định trạng thái ban đầu, hành động kích hoạt và kết quả cần quan sát. Viết GWT sao cho người đọc hiểu được tình huống trước khi xem code. Sau đó ánh xạ mỗi step sang fixture, application service, API client hoặc page object phù hợp với tầng kiểm thử.

Giữ step definition mỏng, context độc lập theo scenario và assertion tập trung vào hợp đồng có thể quan sát. Dùng Scenario Outline cho các bộ dữ liệu cùng cấu trúc, Data Table cho dữ liệu dạng bảng và cơ chế chờ theo điều kiện cho công việc bất đồng bộ. Cuối cùng, liên kết scenario với requirement và test report để biết quy tắc nào đã được bảo vệ và bằng chứng chạy nằm ở đâu.

GWT chỉ có giá trị khi ba phần phản ánh đúng cùng một quy tắc: Given tạo đúng tiền điều kiện, When kích hoạt đúng hành vi, và Then chứng minh kết quả cùng các invariant quan trọng.
