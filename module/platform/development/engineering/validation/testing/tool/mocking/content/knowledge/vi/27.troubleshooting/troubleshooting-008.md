# PotentialStubbingProblem và khai báo hành vi không khớp tham số

## 1. Bài toán: mock được stub cho một tham số, SUT gọi tham số khác

Một unit test Java muốn kiểm tra dịch vụ báo giá khai báo:

~~~java
when(prices.priceFor("book-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

Nhưng service thật chuẩn hóa SKU trước khi gọi phụ thuộc:

~~~java
String sku = rawSku.trim().toUpperCase(Locale.ROOT);
BigDecimal unitPrice = prices.priceFor(sku);
~~~

Với đầu vào `" book-1 "`, lời gọi thực tế là `prices.priceFor("BOOK-1")`. Trong cấu hình strict stubbing phù hợp, Mockito có thể báo:

~~~text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch. Please check:
 - this invocation of 'priceFor' method:
    prices.priceFor("BOOK-1");
 - has following stubbing(s) with different arguments:
    prices.priceFor("book-1");
~~~

Một lỗi nhỏ trong fixture có thể trở thành lỗi khó hiểu nếu người học chỉ tìm `verify` ở cuối test. `PotentialStubbingProblem` thường được ném **khi một invocation đáng nghi xảy ra**, không phải do kết quả của một phép assert sau đó.

Bài thuộc chương **Chẩn đoán lỗi** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Phạm vi module là thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy và tránh những test dễ vỡ khi refactor. Trọng tâm là **PotentialStubbingProblem và khai báo hành vi không khớp tham số**.

Sau bài, bạn sẽ biết:

1. Strict-stubbing argument mismatch là gì và lúc nào Mockito báo `PotentialStubbingProblem`.
2. Phân biệt **actual invocation**, **stub declaration**, **verification** và default answer.
3. Đọc stack trace, tìm dòng test stub sai và đường tạo đối số trong SUT.
4. Nhận diện mismatch do normalize, `equals`, `BigDecimal`, `null`, matcher, overloading và fixture cũ.
5. Phân biệt `PotentialStubbingProblem` với `UnnecessaryStubbingException`, `InvalidUseOfMatchersException` và lỗi verify.
6. Sửa stub hay SUT dựa theo **hợp đồng nghiệp vụ**, không tùy tiện tắt strictness.
7. Sử dụng `doReturn` / `BDDMockito.willReturn` cho nhiều stub cùng method khi gặp va chạm trong pha cấu hình.
8. Biết khi nào `lenient()` có thể chấp nhận được và tác hại của lạm dụng.
9. Viết test Java 17/JUnit 5/Mockito có fixture độc lập, stubbing tối thiểu và assertion rõ.

## 2. Ba khái niệm: stubbing, invocation và verification

**Stubbing** trong pha Arrange mô tả mock sẽ phản hồi gì:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

**Invocation** là lời gọi thật từ SUT đến mock:

~~~java
BigDecimal value = prices.priceFor("BOOK-1");
~~~

**Verification** trong pha Assert kiểm tra lời gọi đã xảy ra:

~~~java
verify(prices).priceFor("BOOK-1");
~~~

| Khâu | Ai thực hiện? | Mục đích | Câu hỏi khi nghi ngờ |
| --- | --- | --- | --- |
| Stubbing | Test setup | Cung cấp response hoặc exception | Khai báo argument nào, ở dòng nào? |
| Invocation | SUT / code sử dụng mock | Chạy nghiệp vụ với dependency giả lập | Mock nhận argument nào thực tế? |
| Verification | Test sau Act | Bảo vệ tương tác có ý nghĩa | Có lời gọi như hợp đồng hay không? |

**Nguyên nhân `PotentialStubbingProblem` nằm ở sự khác biệt stubbing–invocation trong một ngữ cảnh strict**, không phải mọi lỗi “wanted but not invoked” đều là loại exception này.

### 2.1. Ví dụ một verify không bao giờ được chạy tới

~~~java
when(prices.priceFor("book-1"))
        .thenReturn(new BigDecimal("50.00"));

Quote quote = service.quote(" book-1 ", 2);

// Trong ngữ cảnh bị strict phát hiện mismatch,
// execution có thể dừng trước dòng verify này.
verify(prices).priceFor("BOOK-1");
~~~

Nếu test dừng tại `service.quote(...)`, thay `verify` cuối cùng thường không chữa được nguyên nhân. So sánh **argument trong stubbing** với **argument mà SUT đã tạo**.

### 2.2. Không phải mọi lời gọi chưa stub đều ném PotentialStubbingProblem

Mockito phát hiện mismatch bằng các **điều kiện và heuristic** trong cơ chế strict stubbing, một phần để tránh báo false positive khi test đang tự khai báo nhiều stub. Một lời gọi không có stub khớp không mặc nhiên phải ném `PotentialStubbingProblem`.

Khi **không hề có stub** cho một method, mock sẽ dùng default answer. Với kiểu trả về reference thông thường, kết quả có thể là `null`, sau đó SUT tự ném exception khác hoặc tiếp tục theo nhánh không mong muốn. Với stub không được dùng, lỗi có thể xuất hiện **lúc kết thúc test** dưới dạng `UnnecessaryStubbingException`.

Vì thế hãy đọc **exception thực tế và stack trace**; không chẩn đoán theo cảm tính “cứ khác đối số là chắc chắn PotentialStubbingProblem”.

## 3. Strict stubbing bảo vệ điều gì?

Mockito có các mức `Strictness`; ví dụ:

- `Strictness.STRICT_STUBS`: cố gắng phát hiện stub thừa và argument mismatch sớm, giúp test minh bạch hơn.
- `Strictness.WARN`: một số kiểm tra được đưa ra dưới dạng cảnh báo trong những đường tích hợp hỗ trợ.
- `Strictness.LENIENT`: giảm kiểm tra liên quan strict stubbing, có thể che dữ liệu fixture sai.

Trong JUnit Jupiter, dùng `MockitoExtension` và cấu hình tường minh:

~~~java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PriceQuoteServiceTest {
    // ...
}
~~~

`MockitoExtension` ở các phiên bản Mockito hiện đại thường dùng strict stubbing; chỉ định tường minh làm chủ đích của ví dụ dễ theo dõi. `Strictness` **không đổi quy tắc so sánh Java** của `String.equals`, `BigDecimal.equals` hoặc logic matcher.

### 3.1. Phát hiện mismatch khác phát hiện stub thừa

**Mismatch:** code thực thi gọi method với argument không giống stub đã khai báo trong ngữ cảnh mà Mockito đánh giá là đáng nghi.

**Unused stubbing:** test tạo một stub nhưng trong kịch bản nó không được dùng, ví dụ request sai nên service dừng trước khi gọi gateway.

Hai hiện tượng khác nhau đòi hỏi hai cách sửa khác nhau. Không dùng `lenient()` cho cả class để dập tất cả warning trong khi chưa hiểu vì sao.

### 3.2. Vì sao nên giữ strict stubbing?

Strict stubbing có thể phát hiện sớm:

- Test khai báo sai SKU, order ID, currency hoặc tenant.
- Test đã refactor đầu vào nhưng quên sửa stub.
- Service tự biến đổi đối số theo một quy tắc không được test dự đoán.
- Setup quá rộng, nhiều stub không dùng.
- Mock trả giá trị mặc định khiến một assertion yếu vẫn có thể pass.

Nó không thay thế `assertEquals` hay `verify`, nhưng bổ sung tín hiệu chẩn đoán hữu ích.

## 4. Đọc thông báo và stack trace theo trình tự

Ví dụ rút gọn:

~~~text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch. Please check:
  - this invocation of 'priceFor' method:
     prices.priceFor("BOOK-1");
     -> at PriceQuoteService.quote(PriceQuoteService.java:31)

  - has following stubbing(s) with different arguments:
     prices.priceFor("book-1");
     -> at PriceQuoteServiceTest.someTest(...)
~~~

Số dòng và định dạng có thể thay đổi theo phiên bản Mockito; **không assert nguyên văn output lỗi**.

Cách đọc:

1. **Loại lỗi:** xác nhận đúng `PotentialStubbingProblem`, không chỉ thấy chữ “argument”.
2. **Actual invocation:** method bị gọi, đối số được truyền, vị trí source của SUT.
3. **Candidate stubbing:** method cùng tên được stub với đối số nào, vị trí source của test.
4. **Nguồn tạo đối số:** liệu SUT có trim, uppercase, map DTO, đổi kiểu hoặc lấy ID khác?
5. **Hợp đồng nghiệp vụ:** cổng phải nhận đối số đã normalize hay nguyên bản?
6. **Hướng sửa:** stub sai, SUT sai, hay kịch bản cố ý dùng nhiều đối số?
7. **Kiểm tra lại:** chạy test, assert kết quả và các tác động ngoài liên quan.

~~~mermaid
flowchart TD
    A["PotentialStubbingProblem"] --> B["Đọc actual invocation"]
    B --> C["Đọc stubbing candidates"]
    C --> D{"Vì sao argument khác?"}
    D --> E["Normalize / equals / null / type / fixture"]
    E --> F{"Đối chiếu hợp đồng"}
    F -- "Stub sai" --> G["Sửa stub chính xác"]
    F -- "SUT sai" --> H["Sửa logic SUT"]
    F -- "Nhiều stub chủ ý" --> I["doReturn / willReturn"]
    F -- "Ngoại lệ hiếm" --> J["lenient tại một stub"]
    G --> K["Chạy lại + assert/verify"]
    H --> K
    I --> K
    J --> K
~~~

### 4.1. Không sửa ngược SUT chỉ để match stub

Nếu domain quy định SKU gửi cho catalog phải uppercase, **không bỏ normalization trong SUT** chỉ để `when(priceFor("book-1"))` hết lỗi. Sửa stub thành `"BOOK-1"`, sau đó `verify` rằng SUT thực sự gửi đúng mã.

Ngược lại, nếu catalog **phân biệt chữ hoa/thường** và có hợp đồng nhận đúng mã thô, normalization là bug; test phải bảo vệ hành vi đúng từ domain.

## 5. Mismatch String và chuẩn hóa tham số

SUT:

~~~java
String normalized =
        rawSku.trim().toUpperCase(Locale.ROOT);

BigDecimal price = prices.priceFor(normalized);
~~~

Dữ liệu:

~~~text
rawSku     = " book-1 "
normalized = "BOOK-1"
~~~

Stub không khớp:

~~~java
when(prices.priceFor("book-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

Stub khớp:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

Nếu normalize là một quy tắc nghiệp vụ, test nên kiểm tra **output** và **đối số gửi ra dependency**:

~~~java
Quote result = service.quote(" book-1 ", 2);

assertEquals(new BigDecimal("100.00"), result.total());
verify(prices).priceFor("BOOK-1");
~~~

### 5.1. Đừng dùng anyString chỉ để test chuyển xanh

~~~java
when(prices.priceFor(anyString()))
        .thenReturn(new BigDecimal("50.00"));
~~~

có thể tránh mismatch nhưng cũng có thể **giấu lỗi gửi sai SKU**. Nếu test cần xác minh mã uppercase, literal chính xác là giải pháp tốt. Chỉ dùng matcher rộng khi mọi chuỗi hợp lệ thật sự tương đương cho mục tiêu của test, và có assertion riêng bảo vệ giá trị quan trọng.

### 5.2. Locale có thể là nguyên nhân nondeterminism

`String.toUpperCase()` không truyền locale sử dụng default locale. Với mã định danh được quy định theo phép đổi chữ ổn định, `toUpperCase(Locale.ROOT)` thường phù hợp hơn.

Nếu domain dùng mã có dấu hoặc Unicode phức tạp, phải có chính sách canonicalization cụ thể; không tự suy luận rằng trim + uppercase là đủ cho mọi hệ thống.

### 5.3. Khác ở khoảng trắng hoặc ký tự vô hình

Dù log hiển thị hai chuỗi “gần giống”, vẫn có thể có space, tab, ký tự Unicode hoặc encoding khác. Khi điều tra, có thể kiểm tra **độ dài/ký tự ở fixture local** mà không in dữ liệu nhạy cảm lên CI. Với production data, không log toàn bộ token hoặc identifier chỉ để debug mock.

## 6. Khác kiểu, equals, BigDecimal và object mutable

Mockito đối chiếu argument theo matcher đã chọn; khi dùng giá trị cụ thể, ngữ nghĩa so sánh thường dựa trên `equals`. Hãy kiểm tra **kiểu** và **ý nghĩa bằng nhau** chứ không chỉ nhìn chuỗi in ra.

### 6.1. BigDecimal bằng giá trị số nhưng khác scale

~~~java
BigDecimal first = new BigDecimal("10.0");
BigDecimal second = new BigDecimal("10.00");

assertEquals(0, first.compareTo(second));
assertFalse(first.equals(second));
~~~

Trong một API thanh toán:

~~~java
when(payments.charge(
        "ORD-7", new BigDecimal("10.0")))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

khác với invocation:

~~~java
payments.charge(
        "ORD-7", new BigDecimal("10.00"));
~~~

Nếu contract bắt buộc scale 2, chuẩn hóa amount và stub chính xác. Nếu chỉ quan tâm giá trị số, dùng matcher có ý nghĩa:

~~~java
when(payments.charge(
        eq("ORD-7"),
        argThat(amount ->
                amount != null
                && amount.compareTo(
                        new BigDecimal("10.00")) == 0)))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

Đây là đoạn minh họa một `PaymentGateway` khác, không nằm trong hai file bài thực hành chính. Không làm matcher lỏng hơn nếu scale thật sự là một phần hợp đồng.

### 6.2. Java record và value object

~~~java
record OrderKey(String tenant, String orderId) {}
~~~

Hai instance record có field như nhau được so sánh theo các thành phần. Nhưng `new OrderKey("A", "7")` khác `new OrderKey("B", "7")`. Nếu tenant khác là lỗi phân quyền, mismatch chính là tín hiệu quan trọng.

Một class tự viết **không override equals/hashCode** có thể dùng identity equality, khiến hai object trông giống nhau lại không khớp. Cân nhắc value object immutable hoặc matcher `argThat(...)` phản ánh đúng điều kiện hợp đồng.

### 6.3. Mảng, collection và argument mutable

Với một mảng hoặc collection, cần kiểm tra matcher có bảo vệ đúng nội dung/thứ tự không. `anyList()` có thể che việc SUT gửi sai SKU; `argThat(list -> list.contains("BOOK-1"))` chỉ kiểm tra có phần tử, không kiểm tra thứ tự hoặc tập phần tử đầy đủ.

Khi test dữ liệu được SUT tạo, `ArgumentCaptor` có thể giúp quan sát argument sau invocation. Tuy nhiên captor giữ tham chiếu đối với object mutable, không tự chụp snapshot ở thời điểm gọi; nếu SUT sửa object về sau, cân nhắc immutable DTO hoặc `doAnswer` lưu snapshot khi invocation xảy ra.

### 6.4. null, anyString, any(Class) và nullable

Trong Mockito hiện đại:

- `anyString()` khớp chuỗi **không null**.
- `any(Foo.class)` đòi giá trị thuộc kiểu Foo **không null**.
- `isNull()` dành cho argument null.
- `nullable(Foo.class)` cho phép Foo hoặc null theo API.

Đừng viết `when(api.lookup(anyString()))` rồi mong nó khớp lời gọi `api.lookup(null)`. Nếu null **không được phép** theo hợp đồng, sửa validation ở SUT; đừng nới matcher để che bug.

### 6.5. Overload và primitive

Kiểm tra đúng chữ ký thực:

~~~java
void save(int id);
void save(String id);
~~~

Mockito xử lý các overload khác nhau theo Java method resolution. Matcher `anyInt()` chỉ phù hợp overload nhận `int`/wrapper tương ứng; `anyString()` cho String. Nếu test stub method khác overload mà SUT gọi, sửa stub đúng chữ ký. Trộn matcher primitive với dữ liệu `null` có thể gây lỗi unboxing riêng, không nhất thiết là `PotentialStubbingProblem`.

## 7. Matcher quá hẹp, quá rộng hoặc trộn sai

### 7.1. Matcher quá hẹp

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

là đúng cho một kịch bản BOOK-1. Nhưng nếu một test dự kiến gọi cả BOOK-1 và PEN-2, chỉ stub BOOK-1 là không đủ. Dùng hai stub chính xác hoặc một `Answer` theo key.

### 7.2. Matcher quá rộng

~~~java
when(prices.priceFor(anyString()))
        .thenReturn(new BigDecimal("50.00"));
~~~

có thể làm lỗi SKU bị truyền nhầm không lộ ra. Dùng matcher rộng khi đó là **đặc tả fixture**, không chỉ là cách chữa exception.

### 7.3. Matcher theo tiền tố có ý nghĩa

~~~java
when(prices.priceFor(argThat(
        sku -> sku != null && sku.startsWith("BOOK-"))))
        .thenReturn(new BigDecimal("50.00"));
~~~

cho biết mock nhận mọi SKU bắt đầu bằng BOOK-. Nếu test cần đúng `BOOK-1`, literal ngắn hơn và rõ hơn.

### 7.4. Không trộn raw argument và matcher

Đúng:

~~~java
when(payments.charge(
        eq("ORD-7"), any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

Sai:

~~~java
// Một argument raw, một matcher.
when(payments.charge(
        "ORD-7", any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-9"));
~~~

Trường hợp sai có thể báo `InvalidUseOfMatchersException` — không nên nhầm với `PotentialStubbingProblem`. Khi một tham số đã dùng matcher, các tham số cùng invocation cũng phải được chỉ định bằng matcher, ví dụ `eq("ORD-7")`.

## 8. Phân biệt PotentialStubbingProblem với các lỗi gần giống

| Trường hợp | Biểu hiện thường gặp | Cách sửa đầu tiên |
| --- | --- | --- |
| Có stub cho method nhưng SUT gọi với argument khác trong điều kiện strict phát hiện | `PotentialStubbingProblem` | So actual invocation với stub |
| Stub tồn tại nhưng nhánh test không gọi method | `UnnecessaryStubbingException` lúc test teardown | Bỏ stub thừa |
| Chưa stub method, mock dùng default Answer | Giá trị mặc định, exception từ SUT hoặc output sai | Xác định cần stub hay không |
| Đã gọi BOOK-1, verify PEN-2 | `WantedButNotInvoked` hoặc thông báo verify khác | Sửa verification/SUT theo contract |
| Trộn raw value với matcher | `InvalidUseOfMatchersException` | Dùng `eq`/matcher nhất quán |
| Dùng matcher primitive với null/unboxing | NPE hoặc lỗi do chữ ký | Chọn matcher theo kiểu thực |
| Spy thực thi method thật trong pha stubbing | Side effect/exception từ spy | Dùng `doReturn` khi stub spy có chủ đích |
| SUT xử lý sai response đúng của mock | Assertion failure hoặc exception SUT | Sửa nghiệp vụ, không đổi Mockito |

### 8.1. UnnecessaryStubbingException trong test validation

~~~java
@Test
void rejectsInvalidRequest() {
    when(prices.priceFor("BOOK-1"))
            .thenReturn(new BigDecimal("50.00"));

    assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2));
}
~~~

SUT dừng trước dependency, nên stub **không được dùng**. Khi strict stubbing phát hiện, giải pháp là **xóa stub**, không phải nới matcher. Đặt stubbing ở test thực sự cần nó thay vì `@BeforeEach` chung cho mọi nhánh.

### 8.2. WantedButNotInvoked sau khi Act

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

service.quote("book-1", 2);

verify(prices).priceFor("PEN-2");
~~~

Trong trường hợp này lời gọi thực là BOOK-1 còn verify kỳ vọng PEN-2. Đây là **verification mismatch**, không phải một stub sai để phản hồi. Việc sửa cũng phải xuất phát từ yêu cầu: test verify sai hay SUT tạo đối số sai?

### 8.3. Một stub thiếu hoàn toàn không tự phát sinh PotentialStubbingProblem

Nếu không gọi `when(prices.priceFor(...))` và service thực hiện lookup, Mockito có thể trả `null`. Code nghiệp vụ có thể ném `PriceUnavailableException`. Không được gọi đây là strict argument mismatch khi **chưa có một stubbing khác làm mốc so sánh**.

## 9. Khai báo nhiều stub cùng method: doReturn và willReturn

Giả sử test cần hai SKU:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

when(prices.priceFor("PEN-2"))
        .thenReturn(new BigDecimal("12.00"));
~~~

Biểu thức `when(mock.method(...))` có đánh giá method trên mock trong pha khai báo stub. Trong **một số ngữ cảnh**, khi đã có stub cho BOOK-1, việc đánh giá PEN-2 để thêm stub có thể bị heuristic strict stubbing nhận nhầm là invocation không khớp.

Mockito có cơ chế phân biệt phần lớn trường hợp test setup với invocation trong SUT, nên **không khẳng định mọi ví dụ trên đều thất bại**. Nhưng nếu đúng là false positive khi đang khai báo nhiều stub, cách chữa ưu tiên là đổi cú pháp khai báo:

~~~java
doReturn(new BigDecimal("50.00"))
        .when(prices).priceFor("BOOK-1");

doReturn(new BigDecimal("12.00"))
        .when(prices).priceFor("PEN-2");
~~~

Hoặc biến thể BDD:

~~~java
willReturn(new BigDecimal("50.00"))
        .given(prices).priceFor("BOOK-1");

willReturn(new BigDecimal("12.00"))
        .given(prices).priceFor("PEN-2");
~~~

Cần static import `org.mockito.BDDMockito.willReturn` cho ví dụ BDD. `doReturn(...).when(...)` và `willReturn(...).given(...)` phù hợp khi **đang thêm nhiều behavior cho cùng method**, không phải giấy phép bỏ qua contract.

### 9.1. given(mock.method()).willReturn vẫn đánh giá method

~~~java
given(prices.priceFor("PEN-2"))
        .willReturn(new BigDecimal("12.00"));
~~~

dùng style BDD nhưng vẫn đánh giá `prices.priceFor("PEN-2")` như biểu thức trong `when(...)`. Nếu vấn đề là stubbing-time call, dùng **`willReturn(...).given(mock).method(...)`**.

### 9.2. Sequential stubbing không phải nhiều argument

Nếu **cùng SKU**, lần gọi đầu cần giá 50.00, lần sau 55.00:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(
                new BigDecimal("50.00"),
                new BigDecimal("55.00"));
~~~

Đây là sequential stubbing theo **lần gọi**, không phải theo SKU. Nó chỉ hợp lý khi số lượt được domain yêu cầu, chẳng hạn refresh sau một thay đổi. Không viết chuỗi phụ thuộc thứ tự invocation nội bộ khi chỉ cần một giá trị ổn định.

### 9.3. Không dùng reset để chặn heuristic

`Mockito.reset(prices)` xóa stubbing và lịch sử invocation, khiến test mất bằng chứng. Nó không phải giải pháp đúng cho việc khai báo hai stub. Dùng `doReturn`, cấu trúc test hợp lý hoặc fake map theo key.

## 10. Khi lỗi xuất hiện, sửa stub hay sửa SUT?

Với sự khác biệt `"book-1"` và `"BOOK-1"`, có bốn cách hiểu:

**Trường hợp A — SUT đúng, stub sai.** Catalog yêu cầu mã chuẩn hóa uppercase. Hãy stub:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

**Trường hợp B — SUT sai, stub đúng.** Nếu catalog phân biệt hoa/thường và phải nhận mã nguyên bản, phép uppercase trong SUT là bug. Sửa logic production theo contract, không uốn test để hợp thức hóa thay đổi sai.

**Trường hợp C — Chủ ý nhiều giá trị đầu vào.** Test cần giá cho BOOK-1 và PEN-2. Dùng nhiều stub chính xác bằng `doReturn` hoặc một `Answer`/fake catalog có map theo SKU. Không giả định một literal bao quát được tất cả.

**Trường hợp D — Stub thừa.** Kịch bản validation dừng trước gateway; bỏ stub ra khỏi setup. Không cần `lenient`.

### 10.1. Câu hỏi ra quyết định

> Nếu tôi nới matcher để test hết lỗi, liệu test có còn phát hiện được việc SUT gửi sai order ID, tenant, SKU, currency hoặc amount không?

Nếu **không**, test đã mất một phần ràng buộc nghiệp vụ quan trọng. Trước khi nới matcher, xác định có cần một `verify` với đối số chính xác hoặc assertion payload không.

### 10.2. Không bỏ qua lỗi chỉ vì kết quả cuối có vẻ đúng

Một service có thể gọi đúng method với **sai argument**, nhưng mock được stub quá rộng nên trả cùng dữ liệu và output vẫn như mong muốn. Test chỉ assert total có thể pass, nhưng production sẽ truy xuất nhầm SKU.

Khi argument là một ranh giới đáng bảo vệ, nên có assertion:

~~~java
verify(prices).priceFor("BOOK-1");
~~~

hoặc dùng `ArgumentCaptor` nếu SUT dựng đối số phức tạp. Tuy nhiên không cần verify mọi helper, log, mapper và số lượt đọc cache nếu chúng không thuộc contract.

## 11. Ví dụ xuyên suốt: PriceQuoteService chuẩn hóa SKU

Ta xây một unit test với hai collaborator:

- `PriceCatalog`: cổng ngoài lấy đơn giá theo SKU. Mockito mock được dùng để trả giá hoặc ném exception.
- `QuoteAudit`: cổng ghi nhận báo giá thành công. Mockito mock được dùng để verify tác động.
- `PriceQuoteService`: **SUT thật**, có validation, chuẩn hóa SKU, tính tiền và ghi audit.

Quy tắc của ví dụ:

1. Reject `null`/blank SKU hoặc quantity không dương **trước** khi chạm dependency.
2. Chuẩn hóa bằng `trim().toUpperCase(Locale.ROOT)`.
3. Gọi `prices.priceFor(normalizedSku)`.
4. Nếu giá null, ném `PriceUnavailableException` với mã chuẩn hóa.
5. Nếu giá không dương, ném `IllegalStateException`.
6. Nếu hợp lệ, trả một `Quote` immutable với tổng tiền đúng.
7. Yêu cầu audit ghi `Quote` đúng một lần trong đường thành công.

~~~mermaid
flowchart TD
    A["quote(rawSku, quantity)"] --> B{"Input hợp lệ?"}
    B -- "Không" --> X["IllegalArgumentException"]
    B -- "Có" --> C["trim / uppercase Locale.ROOT"]
    C --> D["PriceCatalog.priceFor(sku)"]
    D --> E{"Mock có stub khớp?"}
    E -- "Có" --> F["Giá hoặc exception từ stub"]
    E -- "Strict phát hiện mismatch" --> G["PotentialStubbingProblem"]
    E -- "Không có stub khớp" --> H["Default Answer, ví dụ null"]
    H --> I["SUT xử lý không có giá"]
    F --> J{"Giá hợp lệ?"}
    J -- "Không" --> I
    J -- "Có" --> K["Tính Quote"]
    K --> L["QuoteAudit.record"]
    L --> M["Trả Quote"]
~~~

Sơ đồ minh họa các đường xử lý cần phân biệt, không có ý nói mọi lời gọi chưa stub sẽ luôn bị Mockito ném exception nghiêm ngặt.

### 11.1. Tại sao không mock SUT?

Sai mục đích:

~~~java
PriceQuoteService service =
        mock(PriceQuoteService.class);

when(service.quote(" book-1 ", 2))
        .thenReturn(expected);
~~~

Test đó chỉ chứng minh Mockito trả object `expected`, không chạy normalization hoặc logic. Đúng hơn:

~~~java
PriceQuoteService service =
        new PriceQuoteService(prices, audit);
~~~

với `prices` và `audit` là mock; cả hai đều là phụ thuộc có khả năng gây I/O trong production.

## 12. Mã production Java 17

Tạo file `src/main/java/com/example/pricing/PriceQuoteService.java`:

~~~java
package com.example.pricing;

import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

public final class PriceQuoteService {
    private final PriceCatalog prices;
    private final QuoteAudit audit;

    public PriceQuoteService(
            PriceCatalog prices,
            QuoteAudit audit) {
        this.prices = Objects.requireNonNull(prices);
        this.audit = Objects.requireNonNull(audit);
    }

    public Quote quote(String rawSku, int quantity) {
        if (rawSku == null || rawSku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote request");
        }

        String sku =
                rawSku.trim().toUpperCase(Locale.ROOT);

        BigDecimal unitPrice = prices.priceFor(sku);

        if (unitPrice == null) {
            throw new PriceUnavailableException(
                    "No price for " + sku);
        }

        if (unitPrice.signum() <= 0) {
            throw new IllegalStateException(
                    "Unit price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(quantity));

        Quote quote = new Quote(
                sku, quantity, unitPrice, total);

        audit.record(quote);
        return quote;
    }
}

record Quote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface PriceCatalog {
    BigDecimal priceFor(String sku);
}

interface QuoteAudit {
    void record(Quote quote);
}

final class PriceUnavailableException
        extends RuntimeException {
    PriceUnavailableException(String message) {
        super(message);
    }
}
~~~

Class public và các interface/record/exception package-private có thể nằm trong một file Java 17 như trên. Khi triển khai dự án lớn, có thể tách chúng thành những file riêng theo cấu trúc package.

### 12.1. Nơi phát sinh sự khác biệt tham số

~~~java
String sku =
        rawSku.trim().toUpperCase(Locale.ROOT);

BigDecimal unitPrice = prices.priceFor(sku);
~~~

Nếu test stub với `"book-1"` và chạy SUT với `" book-1 "`, bạn cần kiểm tra **chính dòng tạo giá trị `sku`**.

### 12.2. Thứ tự validation và dependency

SUT reject input trước khi gọi catalog. Vì vậy một test validation không cần stubbing, và có thể assert:

~~~java
verifyNoInteractions(prices, audit);
~~~

Nếu luôn khai báo stub trong `@BeforeEach`, test validation sẽ có stubbing thừa; bật strict stubbing giúp lộ ra vấn đề fixture.

### 12.3. Trả null và stub không khớp là hai câu chuyện

Nếu `prices.priceFor` thực sự trả null (do stub trả null hoặc default answer), SUT ném `PriceUnavailableException`. Nếu Mockito báo `PotentialStubbingProblem` ở invocation, code SUT có thể **chưa đi đến nhánh kiểm tra null**.

Đừng viết `assertThrows(PriceUnavailableException.class)` cho một test dùng stub khác argument rồi kết luận SUT sai khi thấy PotentialStubbingProblem. Hãy sửa Arrange để diễn tả đúng kịch bản muốn test.

## 13. Gradle, JUnit Jupiter và Mockito 5

Ví dụ `build.gradle` (Groovy DSL), dùng Java 17:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Các version này **chỉ là ví dụ có khóa phiên bản**, không tuyên bố bản mới nhất. Nếu dự án dùng Spring Boot BOM hoặc quản lý dependency tập trung, hãy chọn tổ hợp đã được dự án kiểm chứng.

Cấu trúc:

~~~text
src/
├── main/java/com/example/pricing/
│   └── PriceQuoteService.java
└── test/java/com/example/pricing/
    └── PriceQuoteServiceTest.java
~~~

Chạy đúng lớp test:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.pricing.PriceQuoteServiceTest"
~~~

~~~bash
# Linux/macOS
./gradlew test --tests 'com.example.pricing.PriceQuoteServiceTest'
~~~

Các test chỉ chạy mock và logic Java thật trong cùng JVM, không mở database hoặc kết nối catalog bên ngoài.

## 14. Bộ test JUnit 5: strict stubbing nhưng vẫn xanh

Tạo `src/test/java/com/example/pricing/PriceQuoteServiceTest.java`:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PriceQuoteServiceTest {
    @Mock PriceCatalog prices;
    @Mock QuoteAudit audit;

    private PriceQuoteService service;

    @BeforeEach
    void setUp() {
        service = new PriceQuoteService(prices, audit);
    }

    @Test
    void normalizedSkuMatchesExactStub() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote result = service.quote(" book-1 ", 2);

        Quote expected = new Quote(
                "BOOK-1",
                2,
                new BigDecimal("50.00"),
                new BigDecimal("100.00"));

        assertEquals(expected, result);
        verify(prices).priceFor("BOOK-1");
        verify(audit).record(expected);
    }

    @Test
    void twoDifferentArgumentsUseTwoDoReturnStubs() {
        doReturn(new BigDecimal("50.00"))
                .when(prices).priceFor("BOOK-1");

        doReturn(new BigDecimal("12.00"))
                .when(prices).priceFor("PEN-2");

        Quote book = service.quote(" book-1 ", 2);
        Quote pen = service.quote("pen-2", 3);

        assertEquals(
                new BigDecimal("100.00"),
                book.total());

        assertEquals(
                new BigDecimal("36.00"),
                pen.total());

        verify(prices).priceFor("BOOK-1");
        verify(prices).priceFor("PEN-2");
        verify(audit).record(book);
        verify(audit).record(pen);
    }

    @Test
    void exactThrowingStubPropagatesDependencyError() {
        PriceUnavailableException failure =
                new PriceUnavailableException("Catalog offline");

        when(prices.priceFor("BOOK-1"))
                .thenThrow(failure);

        PriceUnavailableException observed = assertThrows(
                PriceUnavailableException.class,
                () -> service.quote("book-1", 2));

        assertSame(failure, observed);
        verify(prices).priceFor("BOOK-1");
        verifyNoInteractions(audit);
    }

    @Test
    void matchingNullStubActivatesNoPriceBranch() {
        when(prices.priceFor("MISSING"))
                .thenReturn(null);

        PriceUnavailableException error = assertThrows(
                PriceUnavailableException.class,
                () -> service.quote("missing", 1));

        assertEquals("No price for MISSING",
                error.getMessage());

        verify(prices).priceFor("MISSING");
        verifyNoInteractions(audit);
    }

    @Test
    void noStubUsesDefaultAnswerNotArgumentMismatch() {
        // Không có stubbing khác cho priceFor.
        PriceUnavailableException error = assertThrows(
                PriceUnavailableException.class,
                () -> service.quote("book-1", 1));

        assertEquals("No price for BOOK-1",
                error.getMessage());

        verify(prices).priceFor("BOOK-1");
        verifyNoInteractions(audit);
    }

    @Test
    void nonPositivePriceIsRejectedAfterMatchingStub() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(BigDecimal.ZERO);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.quote("book-1", 2));

        assertEquals("Unit price must be positive",
                error.getMessage());

        verify(prices).priceFor("BOOK-1");
        verifyNoInteractions(audit);
    }

    @Test
    void invalidInputStopsBeforeDependencies() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(" ", 2));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(null, 2));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote("BOOK-1", 0));

        verifyNoInteractions(prices, audit);
    }

    @Test
    void captorShowsWhatSutActuallySent() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote result = service.quote(" book-1 ", 2);

        ArgumentCaptor<String> skuCaptor =
                ArgumentCaptor.forClass(String.class);

        verify(prices).priceFor(skuCaptor.capture());

        assertEquals("BOOK-1", skuCaptor.getValue());
        assertEquals(
                new BigDecimal("100.00"),
                result.total());

        verify(audit).record(result);
    }

    @Test
    void dynamicAnswerCanHandleMultipleKnownSkus() {
        when(prices.priceFor(anyString()))
                .thenAnswer(invocation -> {
                    String sku =
                            invocation.getArgument(0, String.class);

                    return switch (sku) {
                        case "BOOK-1" -> new BigDecimal("50.00");
                        case "PEN-2" -> new BigDecimal("12.00");
                        default -> throw new IllegalArgumentException(
                                "Unexpected SKU in fixture");
                    };
                });

        Quote book = service.quote("book-1", 2);
        Quote pen = service.quote("pen-2", 3);

        assertEquals(
                new BigDecimal("100.00"),
                book.total());
        assertEquals(
                new BigDecimal("36.00"),
                pen.total());

        verify(prices).priceFor("BOOK-1");
        verify(prices).priceFor("PEN-2");
    }
}
~~~

**Chín test trên có chủ đích chạy xanh** khi code SUT và stub khớp nhau. Test lỗi cố ý sẽ được trình bày riêng ở mục tiếp theo để tránh đưa một test đang được thiết kế để fail vào ví dụ chạy bình thường.

### 14.1. Test đầu là cách sửa đúng, không phải né lỗi

`normalizedSkuMatchesExactStub` đã có một expected cụ thể về SKU uppercase, total và audit record. Nó không chỉ làm `PotentialStubbingProblem` biến mất; nó **bảo vệ hợp đồng chuẩn hóa**.

### 14.2. Test có hai SKU dùng doReturn

Hai stubbings sử dụng `doReturn(...).when(...)`. Chúng được tiêu thụ bởi hai lời gọi nghiệp vụ khác nhau, nên cũng không gây unused stubbing. Dạng này giúp giảm nguy cơ va chạm heuristic khi khai báo nhiều argument cho cùng một method.

### 14.3. Test không stub minh họa default Answer

`noStubUsesDefaultAnswerNotArgumentMismatch` không cấu hình một stub nào trên `PriceCatalog`. Với method trả `BigDecimal`, default answer trả `null`; SUT ném `PriceUnavailableException`.

Test này minh họa sự khác biệt giữa **không có stub** và **có stub khác argument đang bị strict phát hiện mismatch**.

### 14.4. Test validation không stub chung

`invalidInputStopsBeforeDependencies` gọi ba đầu vào sai và assert không chạm mock. Nếu đặt một `when(prices.priceFor(...))` chung trong `@BeforeEach`, test này có thể bị strictness báo unused stub. Setup chỉ tạo SUT; mỗi test khai báo stub riêng khi cần.

### 14.5. Captor là kính hiển vi để hiểu argument

`ArgumentCaptor<String>` cho biết `PriceQuoteService` đã gửi chuỗi `"BOOK-1"`. Nó hữu ích khi argument được dựng qua nhiều bước. Nhưng `ArgumentCaptor` **không phải giải pháp để sửa stub sai**; nó chỉ cung cấp bằng chứng, sau đó ta phải điều chỉnh SUT hoặc stub.

### 14.6. Answer dùng map/switch không thay cho assertion

`dynamicAnswerCanHandleMultipleKnownSkus` dùng `anyString()` để bắt tất cả SKU không-null rồi `switch` theo key, ném lỗi khi gặp SKU ngoài fixture. Đây là một cách mô phỏng catalog động, **không phải wildcard luôn trả cùng giá**.

Nếu test chỉ cần hai literal, hai stub cụ thể có thể đơn giản hơn. Nếu có nhiều lần tra giá với quy tắc nhất quán, một fake `Map<String, BigDecimal>` cũng có thể dễ đọc hơn nhiều `when` liên tiếp.

## 15. Bài test cố ý đỏ để học chẩn đoán

Đoạn dưới **không thuộc bộ chín test chạy xanh**. Khi luyện tập, có thể tạm thêm vào cùng `PriceQuoteServiceTest` một test cố ý sai:

~~~java
@Test
void demonstrationOfWrongStubArgument() {
    // Cố ý sai: SUT sẽ truyền "BOOK-1".
    when(prices.priceFor("book-1"))
            .thenReturn(new BigDecimal("50.00"));

    service.quote(" book-1 ", 2);
}
~~~

Với `MockitoExtension` và `STRICT_STUBS` trong một bối cảnh phù hợp, Mockito có thể ném `PotentialStubbingProblem` tại lời gọi `prices.priceFor("BOOK-1")` vì stubbing chứa `"book-1"`.

**Bài tập sửa:** chỉ đổi stubbing thành `"BOOK-1"`, sau đó thêm assertion Quote và verify đối số đúng như test đầu ở mục 14.

### 15.1. Nếu exception quan sát được khác dự đoán

Vì phát hiện strict mismatch có heuristic, không phải mọi setup hay phiên bản cho ra cùng đường báo lỗi. Nếu nhận `PriceUnavailableException` do default answer rồi tiếp theo là `UnnecessaryStubbingException` ở teardown:

- Kiểm tra Mockito version và `MockitoExtension`/strictness đang hoạt động.
- Xác nhận SUT thật được gọi với đối số khác stub.
- Đọc stack trace và actual invocation.
- **Vẫn sửa stub sai theo contract**; đừng thay test chỉ để ép đúng exception chẩn đoán.

Không biến một test “cố tình sai” thành test chính thức phụ thuộc chi tiết heuristic của Mockito. Test chính thức nên bảo vệ **hành vi nghiệp vụ**, không bảo vệ format/loại thông báo nội bộ của framework.

### 15.2. Vì sao không dùng assertThrows(PotentialStubbingProblem.class) để kiểm tra nghiệp vụ?

Một bài test:

~~~java
assertThrows(
        PotentialStubbingProblem.class,
        () -> service.quote(" book-1 ", 2));
~~~

chỉ kiểm tra rằng **cấu hình stub đang sai theo một cơ chế strict hiện tại**. Nó không xác minh báo giá đúng. Khi lỗi stub được sửa, test ấy sẽ đỏ mặc dù sản phẩm **tốt hơn**. Hãy dùng ca này làm thí nghiệm chẩn đoán tạm thời, không làm regression test cho logic báo giá.

## 16. Lenient(): ngoại lệ có kiểm soát, không phải cách sửa mặc định

Mockito có API đánh dấu **một stubbing** là lenient:

~~~java
lenient()
    .when(prices.priceFor("LEGACY"))
    .thenReturn(new BigDecimal("10.00"));
~~~

Stub lenient được miễn một số kiểm tra strict stubbing như **unused stubbing** và **argument mismatch liên quan stub đó**. Nó có thể hữu ích trong những fixture tùy chọn hiếm gặp, nhưng không sửa được dữ liệu sai.

### 16.1. Lenient không khiến argument sai được khớp

~~~java
lenient()
    .when(prices.priceFor("book-1"))
    .thenReturn(new BigDecimal("50.00"));

Quote result = service.quote(" book-1 ", 2);
~~~

Nếu SUT gửi `"BOOK-1"`, literal trong stub vẫn là `"book-1"`. Mockito có thể không còn báo strict mismatch liên quan stub lenient, **nhưng lời gọi thực vẫn không nhận giá 50.00 từ stub ấy**. Mock có thể dùng default answer, và SUT ném `PriceUnavailableException`.

**Giải pháp đúng** khi normalize là contract: stub `"BOOK-1"`. Đừng bật lenient chỉ để làm exception chẩn đoán biến mất.

### 16.2. Khi nào một lenient stub có thể chấp nhận?

Một bộ fixture dùng chung qua nhiều nhánh thật sự cần một stubbing tùy chọn, và không thể tách hợp lý ngay trong một giai đoạn migration ngắn. Khi đó:

- Đánh dấu **đúng một stub**, không chuyển cả class sang `LENIENT`.
- Ghi lý do và giới hạn sử dụng.
- Vẫn assert kết quả/ngoại lệ và side effect quan trọng.
- Ưu tiên sau đó chuyển stub vào từng test hoặc thay bằng fake rõ hành vi.

Một test có thể pass với `lenient()` nhưng vẫn không kiểm tra đúng dữ liệu đầu vào. Hãy rà lại mục tiêu trước khi chấp nhận.

### 16.3. Không bật LENIENT toàn class vì một stub

~~~java
@MockitoSettings(strictness = Strictness.LENIENT)
~~~

có thể che cả những stubbing không dùng và những invocation khác argument đang là bug thật. Giữ `STRICT_STUBS` làm mặc định, chỉ giảm đúng chỗ có nguyên nhân được xác nhận.

## 17. Khi nhiều SKU làm fixture lớn: cân nhắc fake tự viết

Hai SKU có thể được stub rõ bằng `doReturn`. Nhưng với cả một bảng giá nhiều key và quy tắc lookup đơn giản, một fake tự viết có thể dễ đọc hơn hàng chục dòng `when`:

~~~java
final class InMemoryPriceCatalog implements PriceCatalog {
    private final Map<String, BigDecimal> values;

    InMemoryPriceCatalog(Map<String, BigDecimal> values) {
        this.values = Map.copyOf(values);
    }

    @Override
    public BigDecimal priceFor(String sku) {
        return values.get(sku);
    }
}
~~~

Dùng trong một test rời:

~~~java
PriceCatalog catalog = new InMemoryPriceCatalog(
        Map.of(
                "BOOK-1", new BigDecimal("50.00"),
                "PEN-2", new BigDecimal("12.00")));

QuoteAudit audit = mock(QuoteAudit.class);
PriceQuoteService service =
        new PriceQuoteService(catalog, audit);

Quote result = service.quote("pen-2", 3);

assertEquals(new BigDecimal("36.00"),
        result.total());

verify(audit).record(result);
~~~

Đây là ví dụ bổ sung; khi copy cần import `java.util.Map`, `java.math.BigDecimal`, Mockito và JUnit. Không phải thêm fake vào hai file ví dụ chính đã có ở mục 12–14.

**Ưu điểm:** fake giữ quy tắc lookup dữ liệu theo key tự nhiên, không cần `STRICT_STUBS` để chẩn đoán các dòng stub riêng của catalog. Nhưng fake cũng phải phản ánh **đúng contract**: nếu SUT có trách nhiệm normalize, fake không được tự uppercase giúp SUT vì có thể che bug.

### 17.1. Fake không thay được integration test

Một `Map` trong JVM không chứng minh adapter HTTP, query SQL, serialization hoặc cache production chính xác. Unit test với fake kiểm tra **logic SUT**, còn test hợp đồng/tích hợp kiểm tra adapter thật.

### 17.2. Fixture và vòng đời fake

Nếu fake có state mutable, tạo một instance mới cho từng test, tránh static singleton. `Map.copyOf` phù hợp với catalog chỉ đọc; fake repository/stock có ghi cần quản lý state cẩn thận hơn.

## 18. Spy và sự cố do gọi method thật trong pha stubbing

Một lỗi gần giống về **thời điểm thất bại** nhưng khác nguyên nhân:

~~~java
List<String> real = new ArrayList<>();
List<String> spyList = spy(real);

// Method thật có thể được thực thi lúc stubbing.
when(spyList.get(0)).thenReturn("A");
~~~

Vì list rỗng, `get(0)` có thể ném `IndexOutOfBoundsException` ngay trong Arrange. Đây không phải `PotentialStubbingProblem`: vấn đề là **spy gọi logic thật lúc setup**.

Cách tránh gọi method thật khi stubbing spy:

~~~java
doReturn("A").when(spyList).get(0);
~~~

Nhưng spy vẫn chạy những method thật khác chưa được stub. Spy của database/HTTP client có thể vô tình làm I/O thật, nên với phụ thuộc ngoài, ưu tiên mock **port** được inject.

### 18.1. Hai lý do khác nhau để dùng doReturn

- Spy: tránh thực thi method thật khi khai báo stub.
- Nhiều stubs cùng method: tránh vấn đề **stubbing-time invocation** có thể bị strict heuristic hiểu nhầm.

Cả hai dùng `doReturn`, nhưng **không cùng nguyên nhân**. Với một mock bình thường chỉ có một stub, `when(...).thenReturn(...)` thường đơn giản, rõ và giữ lợi ích type checking hơn.

## 19. MockitoExtension, @BeforeEach và fixture thừa

Một test class dễ gặp vấn đề:

~~~java
@ExtendWith(MockitoExtension.class)
class PriceQuoteTest {
    @Mock PriceCatalog prices;
    @Mock QuoteAudit audit;
    PriceQuoteService service;

    @BeforeEach
    void setUp() {
        service = new PriceQuoteService(prices, audit);
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
    }
}
~~~

Mọi test đều có stub BOOK-1, kể cả test cho input sai, test PEN-2 hoặc trường hợp không truy vấn catalog. Điều này gây:

- `UnnecessaryStubbingException` khi stub không được dùng.
- Mismatch với argument ở nhánh khác khi strict mode đánh giá là đáng nghi.
- Test khó hiểu vì setup chung che kịch bản của test riêng.

Cách tổ chức tốt hơn:

~~~java
@BeforeEach
void setUp() {
    service = new PriceQuoteService(prices, audit);
}

@Test
void knownBookIsQuoted() {
    when(prices.priceFor("BOOK-1"))
            .thenReturn(new BigDecimal("50.00"));

    Quote quote = service.quote("book-1", 2);

    assertEquals(
            new BigDecimal("100.00"),
            quote.total());
}
~~~

### 19.1. Kiểm tra đúng mock instance

Nếu test stub `mockA` nhưng SUT được inject `mockB`, stubbing của A không được sử dụng. SUT có thể nhận default value của B, gây một lỗi khác. Constructor injection tường minh giúp đối chiếu instance dễ hơn những cơ chế injection ngầm khi đang debug.

### 19.2. Đừng reset để chữa shared state

`Mockito.reset(mock)` xóa stubbing và lịch sử invocation của mock, nhưng không tự đặt lại `Map`, `AtomicInteger` hay `Answer` có state bạn tự tạo. Tạo mock/fake/Answer mới theo test là cách đơn giản và an toàn hơn.

### 19.3. Thận trọng với fixture chạy song song

Một test instance mặc định của JUnit Jupiter được tạo riêng cho mỗi method, nhưng static mutable state, `@TestInstance(PER_CLASS)` hoặc một fixture dùng chung qua extension có thể vẫn dẫn tới contamination. Đặc biệt, việc re-stub một mock trong khi worker thread đang sử dụng nó làm test khó xác định.

## 20. Callback và đa luồng: phân biệt mismatch với chưa hoàn tất

Trong ứng dụng async, SUT có thể gọi catalog trên worker thread. Một test verify quá sớm:

~~~java
service.startQuote("book-1");
verify(prices).priceFor("BOOK-1");
~~~

có thể fail vì worker chưa được lên lịch, chứ không hẳn vì SUT tạo sai SKU.

Nếu SUT có `CompletableFuture<Quote>`:

~~~java
CompletableFuture<Quote> future =
        service.quoteAsync("book-1", 2);

Quote result = future.get(1, TimeUnit.SECONDS);

assertEquals(expected, result);
verify(prices).priceFor("BOOK-1");
~~~

`quoteAsync` là một **API giả định để giải thích synchronization**, không nằm trong `PriceQuoteService` đồng bộ của mục 12. Trong project thật, dùng future, callback latch hoặc test executor do API thực cung cấp.

**Không dùng `Thread.sleep` để chữa mọi lỗi verify.** Đợi completion signal có giới hạn, rồi mới kiểm tra interaction. `STRICT_STUBS` không tự xử lý race hoặc làm một cấu trúc mutable trở thành thread-safe.

## 21. Quy trình debug chín bước khi gặp PotentialStubbingProblem

1. **Xác nhận loại exception.** Có đúng `PotentialStubbingProblem` hay là `UnnecessaryStubbingException`, `InvalidUseOfMatchersException` hoặc lỗi SUT?
2. **Tìm actual invocation.** Method nào được gọi và argument gì? Dòng source nào truyền tham số?
3. **Tìm stub candidate.** `when`/`doReturn` nào đã cấu hình cùng method và argument nào?
4. **Lần theo phép biến đổi.** Có `trim`, uppercase, parse, value object, BigDecimal scale hoặc mapping tenant không?
5. **Đối chiếu hợp đồng.** Test stub sai hay SUT tạo argument sai theo nghiệp vụ?
6. **Kiểm tra pha xảy ra lỗi.** Có lỗi ngay lúc gọi `when(mock.method(B))` khi đang thêm stub B không? Nếu vậy xem `doReturn/willReturn`.
7. **Giữ strictness tối đa.** Không bật LENIENT toàn lớp; chỉ cân nhắc một stub khi có lý do được xác nhận.
8. **Assert và verify sau khi sửa.** Output đúng, exception đúng, gateway nhận dữ liệu đúng và không phát side effect bị cấm?
9. **Chạy lại test liên quan.** Kiểm tra fixture dùng chung, strict teardown, khác biệt IDE/CI, luồng bất đồng bộ.

~~~mermaid
flowchart TD
    A["Test đỏ"] --> B{"Loại lỗi?"}
    B -- "PotentialStubbingProblem" --> C["Actual invocation so với stub"]
    B -- "UnnecessaryStubbingException" --> D["Xóa stub không dùng"]
    B -- "InvalidUseOfMatchersException" --> E["Sửa matcher nhất quán"]
    B -- "WantedButNotInvoked" --> F["Kiểm tra verify hoặc nhánh SUT"]
    B -- "Exception trong SUT" --> G["Kiểm tra default response và business logic"]
    C --> H{"Theo contract, phía nào sai?"}
    H -- "Stub" --> I["Sửa stubbing"]
    H -- "SUT" --> J["Sửa logic tạo argument"]
    I --> K["Assert kết quả + verify"]
    J --> K
    D --> K
    E --> K
    F --> K
    G --> K
~~~

## 22. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Stub `book-1`, actual `BOOK-1` | SUT normalize | Stub mã chuẩn theo contract |
| Stub amount 10.0, actual 10.00 | `BigDecimal.equals` xét scale | Dùng biểu diễn chuẩn, hoặc matcher numeric đúng yêu cầu |
| `anyString` không khớp null | Matcher không nhận null | `isNull`/`nullable` nếu null hợp lệ, nếu không sửa validation |
| Stub BOOK-1 nhưng test chạy PEN-2 | Fixture không đúng kịch bản | Stub PEN-2 hoặc tách test |
| Lỗi khi khai báo stub B sau A | Stubbing-time invocation bị hiểu nhầm | Thử `doReturn`/`willReturn` |
| Test validation unused stub | Setup chung quá rộng | Chuyển stub vào test cần dùng |
| Verification không tìm lời gọi | Code không đi qua nhánh hoặc test đòi sai | Đọc invocation thực, kiểm tra contract |
| Mock không stub trả null | Default Answer | Stub đúng đường đi hoặc assert nhánh thiếu dữ liệu |
| Matcher rộng làm test pass sai | Không bảo vệ ID/SKU | Dùng literal, `eq` hoặc captor |
| Mockito báo matcher misuse | Trộn matcher với raw value | Dùng matcher cho toàn bộ argument cùng invocation |
| Spy gọi DB trong setup | `when(spy.method())` chạy thật | Dùng doReturn hoặc tách adapter |
| Lỗi sau `Mockito.reset` | Mất stubbing cũ | Bỏ reset, dùng fixture riêng |
| Test riêng xanh, suite đỏ | Shared state/counter/fake | Test double mới theo test |
| Chỉ CI lỗi | Locale/timezone/async khác | `Locale.ROOT`, `Clock`, completion signal |
| Stub mock A, SUT dùng mock B | Sai wiring | Constructor injection tường minh |
| Mock cả SUT | Không chạy logic thật | Mock dependency, SUT thật |
| Bật LENIENT toàn class | Che triệu chứng | Khôi phục strict, sửa từng test |
| SUT đổi hành vi sau refactor | Contract mới hoặc bug | So sánh yêu cầu, không sửa stub tùy ý |

### 22.1. Khi nào cần MockingDetails?

Mockito có API `Mockito.mockingDetails(prices).getInvocations()` để điều tra invocation sau Act. Có thể dùng tạm để xem SUT đã gọi gì. `printInvocations()` cung cấp chuỗi debug nhưng có thể chứa argument, format và thông tin nguồn; tránh đưa secrets/PII vào CI log và không assert nguyên văn output.

### 22.2. Mismatch đúng là tín hiệu một bug có thật

Nếu payment được stub cho `orderId = "ORD-7"` nhưng SUT gửi `"ORD-8"`, đổi stub thành ORD-8 chỉ để test xanh có thể hợp thức hóa thu tiền sai đơn. Hãy đối chiếu mapping order ID trước khi quyết định sửa bên nào.

## 23. Những anti-pattern cần tránh

**Anti-pattern A — Tắt strictness toàn suite.** Một lỗi cụ thể không phải lý do để bật `Strictness.LENIENT` mọi nơi.

**Anti-pattern B — Đổi mọi stub sang `any()`.** Nó có thể che lỗi normalize, tenant, order ID hoặc amount sai.

**Anti-pattern C — Chỉnh code nghiệp vụ để thỏa mãn fixture cũ.** Contract mới là nguồn quyết định, không phải literal `when` đã tồn tại lâu năm.

**Anti-pattern D — Thêm `verifyNoMoreInteractions` vô điều kiện.** Nó làm test khóa từng chi tiết gọi method và dễ vỡ khi refactor.

**Anti-pattern E — Dùng reset để xóa bằng chứng.** `reset` có thể khiến test mất stub/historical call mà không xử lý nguyên nhân sai.

**Anti-pattern F — Bỏ hết stub rồi tin default value.** Không còn exception strict không có nghĩa response của dependency đã hợp lệ.

**Anti-pattern G — Dùng `assertThrows(PotentialStubbingProblem.class)` làm test nghiệp vụ dài hạn.** Khi fixture được sửa, test đó có thể đỏ mặc dù phần mềm đúng hơn.

**Anti-pattern H — Cho rằng tất cả lỗi là lỗi thư viện Mockito.** `BigDecimal.equals`, locale, dữ liệu mutable và bất đồng bộ đều là ngữ nghĩa Java hoặc hợp đồng domain mà Mockito chỉ làm lộ ra.

## 24. Bài tập thực hành

### Bài 1 — Đọc stack trace

Cho actual invocation `priceFor("BOOK-1")` và stubbing `priceFor("book-1")`. Chỉ ra source của SUT và test, giải thích nguyên nhân có thể.

### Bài 2 — Sửa đúng normalize

Thêm test cố ý stub lowercase rồi gọi `service.quote(" book-1 ", 2)`. Đổi stub sang uppercase, assert total `100.00` và verify catalog nhận đúng SKU.

### Bài 3 — Stub sai hay SUT sai?

Giả sử catalog thật phân biệt chữ hoa/thường và contract yêu cầu gửi raw SKU. Phải sửa SUT hay stub? Viết test bảo vệ lập luận.

### Bài 4 — UnnecessaryStubbingException

Đặt một stub vào `@BeforeEach` rồi viết test input null không gọi catalog. Quan sát strict teardown và chuyển stub vào test thực sự cần.

### Bài 5 — Không có stub

Bỏ mọi stub trên PriceCatalog, gọi `quote("book-1", 1)`, xác định default response và exception từ SUT. Vì sao không nhất thiết là PotentialStubbingProblem?

### Bài 6 — Hai SKU, hai doReturn

Định nghĩa BOOK-1 = 50.00, PEN-2 = 12.00 bằng `doReturn(...).when(...)`. Gọi cả hai và kiểm tra total.

### Bài 7 — willReturn theo BDD

Chuyển hai stubbing sang `willReturn(...).given(mock).method(...)`. So sánh với `given(mock.method(...)).willReturn(...)` ở pha stubbing.

### Bài 8 — BigDecimal scale

So sánh `new BigDecimal("10.0")` và `new BigDecimal("10.00")` bằng `equals` và `compareTo`, rồi chọn matcher theo hợp đồng thanh toán.

### Bài 9 — Null matcher

Viết test cho cổng cho phép argument `null`. Thử `anyString()`, `isNull()`, `nullable(String.class)`. Khi nào SUT cần reject null trước dependency?

### Bài 10 — Matcher trộn sai

Cố ý viết `charge("ORD-7", any(BigDecimal.class))`, quan sát `InvalidUseOfMatchersException` rồi sửa thành `charge(eq("ORD-7"), any(BigDecimal.class))`.

### Bài 11 — Spy gọi code thật

Spy một `ArrayList` rỗng. Thử `when(spy.get(0)).thenReturn("A")`, sau đó sửa với `doReturn`; giải thích vì sao không dùng spy cho network client.

### Bài 12 — Captor đọc actual argument

Dùng `ArgumentCaptor<String>` trên `prices.priceFor` và assert SKU đã normalize. So sánh với verify literal.

### Bài 13 — Matcher rộng che bug

Dùng `anyString()` trả một giá duy nhất. Cố tình bỏ uppercase ở SUT; phân tích test nào có thể pass sai và thêm verify thích hợp.

### Bài 14 — Fixture chung và lenient

Với lớp test có năm kịch bản nhưng chỉ hai kịch bản cần BOOK-1, so sánh setup chung `lenient`, stub riêng theo test và fake catalog.

### Bài 15 — Value object chứa tenant

Tạo record `OrderKey(tenant, orderId)`; stub tenant A nhưng SUT dùng tenant B. Giải thích vì sao đổi sang matcher `any()` có thể làm mất kiểm tra bảo mật.

### Bài 16 — Chẩn đoán async

Với một SUT gọi mock trên worker thread, thay `Thread.sleep` bằng future/latch và verify sau hoàn tất. Phân biệt synchronization failure với mismatch.

### Bài 17 — Ba exception khác nhau

Thiết kế ba test cố ý tạo `PotentialStubbingProblem`, `UnnecessaryStubbingException` và `InvalidUseOfMatchersException` trong ba tình huống riêng. Đọc nguyên nhân và sửa từng test mà không bật LENIENT toàn class.

### Bài 18 — Mutation test

Sau khi sửa test chuẩn hóa, cố tình bỏ `toUpperCase(Locale.ROOT)` trong SUT. Test nào phải đỏ, và điều đó bảo vệ quy tắc nghiệp vụ nào?

## 25. Checklist kết thúc bài

- [ ] Hiểu `PotentialStubbingProblem` liên quan mismatch trong strict stubbing.
- [ ] Phân biệt stubbing, invocation và verification.
- [ ] Đọc được actual invocation và stub candidate trong stack trace.
- [ ] Biết strict mismatch detection có heuristic, không phải mọi unstubbed call đều báo cùng lỗi.
- [ ] Phân biệt `UnnecessaryStubbingException` và `WantedButNotInvoked`.
- [ ] Biết sửa `InvalidUseOfMatchersException` bằng matcher nhất quán.
- [ ] Nhận diện khác biệt sau trim/uppercase và ảnh hưởng của locale.
- [ ] Hiểu `BigDecimal.equals` có xét scale.
- [ ] Hiểu equals của record/value object và tham số mutable.
- [ ] Biết `anyString`/`any(Class)` không tự khớp null.
- [ ] Biết khi nào dùng `isNull` và `nullable`.
- [ ] Không nới matcher để che dữ liệu quan trọng như tenant/order ID.
- [ ] Dùng `doReturn` hoặc `willReturn` khi khai báo nhiều stub cùng method bị va chạm.
- [ ] Phân biệt sequential stubbing theo lượt với stubbing theo argument.
- [ ] Biết `lenient()` không khiến literal sai thành đúng.
- [ ] Không bật `LENIENT` toàn class như cách chữa lỗi mặc định.
- [ ] Không dùng `reset` để che fixture sai.
- [ ] Biết spy có thể gọi method thật lúc stubbing.
- [ ] Stub riêng trong test cần nó thay vì setup chung quá rộng.
- [ ] Luôn chạy SUT thật, chỉ mock dependency thích hợp.
- [ ] Kết hợp assert kết quả, exception và side effect.
- [ ] Biết dùng `ArgumentCaptor` để quan sát đối số SUT tạo.
- [ ] Với async, đợi completion trước verify.
- [ ] Biết cân nhắc fake map nhỏ thay cho nhiều stub rời.
- [ ] Không dùng test phụ thuộc `PotentialStubbingProblem` như regression test nghiệp vụ.
- [ ] Chạy lại lớp test và kiểm tra test isolation sau khi sửa.
- [ ] Test phải xanh khi refactor đúng và đỏ khi dữ liệu nghiệp vụ bị gửi sai.

## 26. Tóm tắt

`PotentialStubbingProblem` là một **tín hiệu chẩn đoán của Mockito strict stubbing**: có thể tồn tại sự khác biệt giữa **hành vi mock đã được khai báo** và **đối số mà SUT thực sự gửi tới dependency**.

Khi gặp lỗi, hãy:

1. Đọc đúng exception và stack trace.
2. So actual invocation với stub đã khai báo.
3. Lần theo nơi tạo argument, đối chiếu hợp đồng nghiệp vụ.
4. Sửa stub hoặc SUT tại nguyên nhân thật.
5. Nếu lỗi do khai báo nhiều stub cùng method, cân nhắc `doReturn`/`willReturn`.
6. Chỉ dùng `lenient()` cho ngoại lệ có lý do rõ, không nới toàn suite.
7. Giữ assertion kết quả/exception và verify interaction quan trọng.
8. Chạy lại test liên quan, kiểm tra không còn fixture thừa hay state bleed.

**Ghi nhớ:** mục tiêu không phải xóa mọi cảnh báo bằng cách làm mock dễ tính, mà là **để test mô tả đúng hợp đồng của dependency và phát hiện được dữ liệu sai tại ranh giới**. Strict stubbing, fixture gọn, SUT thật và verification vừa đủ giúp kiểm thử Java/Mockito rõ ràng, ổn định và bền vững hơn qua refactor.





