# Chọn đơn vị hành vi và ranh giới của mỗi test

Một test tốt bắt đầu từ câu hỏi rõ ràng: **hành vi nào cần được xác minh, và phần nào của hệ thống phải tham gia để chứng minh hành vi đó?** Nếu đơn vị kiểm thử quá nhỏ, test có thể chỉ xác minh một chi tiết triển khai mà không nói được quy tắc nghiệp vụ có đúng hay không. Nếu phạm vi quá rộng, test có thể chậm, khó chẩn đoán và phụ thuộc vào nhiều dịch vụ hoặc dữ liệu bên ngoài. Chọn đúng đơn vị hành vi và ranh giới giúp test vừa có ý nghĩa, vừa ổn định và dễ bảo trì.

Trong thiết kế test, “đơn vị” không nhất thiết là một phương thức, một lớp hay một tệp mã nguồn. Đơn vị hữu ích thường là **một hành vi có thể quan sát và có kết quả mong đợi rõ ràng**. Hành vi đó có thể được thực hiện bởi một hàm thuần, một đối tượng cộng tác với vài thành phần, một API hoặc một luồng nghiệp vụ đi qua nhiều hệ thống. Ranh giới test xác định phần nào được chạy thật, phần nào được thay thế bằng test double và những tương tác nào cần được kiểm tra.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học này hướng dẫn chọn phạm vi test từ yêu cầu và quy tắc nghiệp vụ, xác định System Under Test (SUT), cộng tác viên và ranh giới phụ thuộc, rồi quyết định khi nào dùng dữ liệu thật, stub, mock, fake hoặc spy. Mục tiêu là tạo test case có đầu vào, kết quả mong đợi, mức cô lập phù hợp và khả năng truy vết tới hành vi cần bảo vệ.

## 1. Đơn vị kiểm thử là một hành vi cần xác minh

Một đơn vị kiểm thử (*test unit*) là phạm vi mà một test chịu trách nhiệm xác minh. Khi chọn phạm vi, hãy bắt đầu từ hành vi quan sát được thay vì cấu trúc mã hiện tại.

Ví dụ yêu cầu: “Khách hàng có mã giảm giá còn hiệu lực được giảm 10% trên phần hàng hóa đủ điều kiện; phí giao hàng không được giảm.” Hành vi cần xác minh là cách hệ thống tính tổng tiền theo quy tắc này. Hành vi có thể được thực hiện bởi một phương thức `calculateTotal`, nhưng cũng có thể trải qua `Order`, `DiscountPolicy` và `Money`. Điều quan trọng là test chứng minh được tổng tiền và các bất biến liên quan.

Một test có thể bao gồm nhiều phương thức hoặc nhiều đối tượng nếu chúng cùng tạo nên một hành vi có ý nghĩa. Ngược lại, một phương thức có thể chứa nhiều hành vi độc lập và cần nhiều test để xác minh từng quy tắc.

### Phân biệt đơn vị mã và đơn vị hành vi

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Đơn vị mã | Đoạn mã nào đang được gọi? | Một phương thức `calculateTotal()` |
| Đơn vị hành vi | Quy tắc nào cần được xác minh? | Phí giao hàng không được áp dụng giảm giá |
| Đơn vị test | Một test đang chứng minh điều gì? | Với mã giảm giá hợp lệ, giảm đúng phần hàng đủ điều kiện |
| Ranh giới test | Phần nào chạy thật và phần nào được thay thế? | Tính toán chạy thật, cổng thanh toán không tham gia |

Nếu một test chỉ khẳng định `calculateTotal()` đã được gọi, nó chưa xác minh quy tắc tính tiền. Nếu test kiểm tra tổng tiền đúng với một đầu vào xác định, nó đã xác minh một kết quả hành vi có thể quan sát.

### Khi nào một hành vi nên có test riêng?

Hãy cân nhắc tách thành test riêng khi:

- Quy tắc có kết quả mong đợi khác nhau.
- Có một điều kiện hoặc lớp tương đương độc lập.
- Lỗi ở hành vi đó cần được chẩn đoán riêng.
- Hành vi có thể được kiểm tra với tiền điều kiện đơn giản hơn.
- Một test hiện tại đang kiểm tra nhiều quy tắc không liên quan và thất bại khó xác định nguyên nhân.

Không cần tạo một test riêng cho từng dòng mã hoặc từng getter nếu chúng không đại diện cho một hành vi có rủi ro hay hợp đồng độc lập.

## 2. Bắt đầu từ yêu cầu và kết quả có thể quan sát

Để chọn đơn vị hành vi, hãy viết quy tắc theo cấu trúc:

- **Given:** trạng thái và dữ liệu ban đầu.
- **When:** hành động hoặc sự kiện kích hoạt.
- **Then:** kết quả hoặc tác động phải quan sát được.

Ví dụ:

```text
Given: Đơn hàng có hai mặt hàng đủ điều kiện và phí giao hàng 30.000 đồng.
       Mã SAVE10 còn hiệu lực, giảm 10% hàng hóa.
When:  Khách hàng áp dụng mã giảm giá.
Then:  Tổng tiền hàng giảm 10%; phí giao hàng giữ nguyên.
```

Từ ví dụ này, test cần xác minh ít nhất hai kết quả: phần hàng hóa được giảm đúng và phí giao hàng không bị giảm. Có thể đặt cả hai assertion trong cùng test nếu chúng là hai mặt của một quy tắc giảm giá. Nếu có thêm quy tắc mã hết hạn hoặc mã không áp dụng cho một nhóm hàng, đó là các hành vi riêng cần test tương ứng.

### Chọn kết quả quan sát được

Kết quả quan sát được có thể là:

- Giá trị trả về.
- Trạng thái đối tượng hoặc aggregate sau hành động.
- Bản ghi được lưu hoặc không được lưu.
- Sự kiện được phát ra.
- Phản hồi API, mã lỗi và payload.
- Một lời gọi tới hệ thống ngoài khi lời gọi đó là một phần của hợp đồng.
- Tài nguyên được tạo, giải phóng hoặc không bị thay đổi.

Ưu tiên kiểm tra kết quả có ý nghĩa với người dùng hoặc hợp đồng của thành phần. Tránh gắn test với biến private, thứ tự gọi nội bộ hoặc tên phương thức phụ nếu những chi tiết đó không phải cam kết cần bảo vệ.

## 3. Xác định SUT và các cộng tác viên

**System Under Test (SUT)** là phần hệ thống mà test đang đánh giá. SUT có thể là hàm, đối tượng, module, endpoint hoặc một luồng lớn hơn. Các thành phần mà SUT sử dụng được gọi là cộng tác viên (*collaborators*).

Ví dụ một dịch vụ tạo đơn hàng:

```text
CheckoutService (SUT)
  ├── CartRepository
  ├── PricingPolicy
  ├── InventoryGateway
  ├── PaymentGateway
  └── Clock
```

Khi kiểm tra quy tắc tính tổng, `CheckoutService` hoặc `PricingPolicy` có thể là SUT, tùy hành vi cần bảo vệ. `PaymentGateway` có thể nằm ngoài phạm vi. Khi kiểm tra việc tạo đơn chỉ sau khi thanh toán thành công, SUT có thể là `CheckoutService`; khi đó phản hồi của cổng thanh toán là một đầu vào cộng tác cần kiểm soát.

### Không nhất thiết chỉ có một lớp SUT

Một hành vi có thể trải qua nhiều lớp trong cùng module. Ví dụ, test `Order` có thể gọi `OrderLine` và `Money` thật để xác minh tổng tiền. Đây vẫn có thể là một unit test theo hành vi domain, dù nhiều đối tượng được thực thi.

Một test tích hợp có thể coi một adapter và database là phần SUT rộng hơn. Điều quan trọng là ghi rõ phạm vi và hợp đồng được kiểm tra.

### Bản đồ phụ thuộc trước khi chọn ranh giới

Với mỗi hành vi, liệt kê:

1. Thành phần nhận hành động.
2. Các đối tượng nội bộ cần thiết để thực hiện quy tắc.
3. Dịch vụ hoặc hệ thống ngoài được gọi.
4. Nguồn thời gian, ngẫu nhiên, cấu hình hoặc trạng thái dùng chung.
5. Tác động có thể quan sát sau hành động.

Bản đồ này giúp xác định phụ thuộc nào nên chạy thật, phụ thuộc nào cần stub/fake và phụ thuộc nào phải được kiểm tra bằng test tích hợp hoặc contract test.

## 4. Ranh giới test là phạm vi thực thi và cô lập

Ranh giới test (*test boundary*) xác định thành phần nào được thực thi thật trong một test và thành phần nào được thay thế hoặc kiểm soát. Ranh giới có thể nằm ở:

- Giữa hàm nghiệp vụ và collaborator.
- Giữa module và adapter.
- Giữa ứng dụng và database.
- Giữa ứng dụng và dịch vụ ngoài qua HTTP/message broker.
- Giữa tiến trình ứng dụng và hệ thống tệp, đồng hồ hoặc nguồn ngẫu nhiên.
- Giữa một dịch vụ và toàn bộ hành trình người dùng.

Một test có thể cô lập SUT khỏi mạng nhưng vẫn dùng nhiều đối tượng domain thật. Một test khác có thể chạy ứng dụng, database và message broker trong môi trường kiểm thử để xác minh tích hợp. Cả hai đều hợp lệ nếu ranh giới phù hợp câu hỏi.

### Ranh giới không đồng nghĩa với ranh giới lớp

Một lớp có thể chứa nhiều trách nhiệm, còn một hành vi có thể trải qua nhiều lớp. Nếu chia test theo từng lớp mà bỏ qua hành vi, bộ test có thể có nhiều test nhỏ nhưng vẫn thiếu bằng chứng về quy tắc nghiệp vụ.

Ngược lại, không phải mọi hành vi đều cần chạy qua toàn bộ ứng dụng. Nếu quy tắc có thể được xác minh tại domain service với dữ liệu rõ ràng, không cần khởi động web server và database chỉ để kiểm tra một phép tính.

## 5. Các mức ranh giới thường gặp

Không có một hệ phân cấp duy nhất áp dụng cho mọi tổ chức, nhưng có thể dùng các mức sau để mô tả phạm vi.

| Mức test | Phạm vi thường chạy thật | Phụ thuộc thường được kiểm soát | Câu hỏi chính |
|---|---|---|---|
| Unit/domain | Hàm, object hoặc nhóm object nhỏ | I/O, thời gian, dịch vụ ngoài | Quy tắc cục bộ có đúng không? |
| Component/module | Một module hoặc component cùng collaborator chính | Hệ thống ngoài không thuộc component | Component có thực hiện đúng hợp đồng của nó không? |
| Integration | Hai hay nhiều thành phần cùng tích hợp, có thể gồm database hoặc broker | Dịch vụ ngoài không liên quan | Các thành phần có trao đổi đúng không? |
| Contract | Provider hoặc consumer ở một ranh giới giao tiếp | Đầu còn lại được mô phỏng theo contract | Hai phía có cùng hiểu hợp đồng không? |
| End-to-end/system | Hành trình qua nhiều lớp và dịch vụ | Ít phụ thuộc được thay thế; thường chỉ cô lập dữ liệu và môi trường | Luồng người dùng thực tế có hoạt động không? |

Các tên gọi và phạm vi có thể khác giữa dự án. Hãy ghi rõ thành phần thật và giả trong từng test thay vì chỉ ghi nhãn “unit” hoặc “integration”.

### Chọn mức nhỏ nhất vẫn chứng minh được hành vi

Một nguyên tắc thực dụng là chọn phạm vi nhỏ nhất có thể xác minh đầy đủ hành vi và các tác động quan trọng. Phạm vi nhỏ thường giúp test chạy nhanh và lỗi dễ định vị. Tuy nhiên, nếu một quy tắc phụ thuộc vào transaction, mapping dữ liệu hoặc giao tiếp thật giữa hai thành phần, test quá nhỏ có thể không chứng minh được điều đó.

Ví dụ:

- Quy tắc tính thuế theo khu vực: có thể kiểm tra ở domain/service với policy thật.
- Mapping entity và truy vấn database: cần test repository với database thật hoặc tương đương.
- Định dạng HTTP request và response: cần test adapter/API hoặc contract test.
- Luồng đặt hàng, giữ kho, thu tiền và phát sự kiện: cần test tích hợp và một số test end-to-end.

## 6. Cô lập hay cộng tác thật?

Test cô lập (*solitary test*) thay thế hầu hết collaborator để chỉ kiểm tra SUT. Test cộng tác (*sociable test*) cho phép các đối tượng trong phạm vi cùng chạy thật, chỉ thay thế những phụ thuộc nằm ngoài ranh giới đã chọn.

Hai cách tiếp cận có trade-off:

| Tiêu chí | Test cô lập | Test cộng tác |
|---|---|---|
| Tốc độ | Thường nhanh | Có thể chậm hơn khi nhiều thành phần chạy thật |
| Chẩn đoán | Dễ xác định collaborator gây ra kết quả giả lập | Có thể cần phân tích nhiều thành phần |
| Độ tin cậy của tương tác | Phụ thuộc vào độ chính xác của mock/stub | Xác minh được tương tác giữa các thành phần thật trong phạm vi |
| Chi phí bảo trì | Có thể cao nếu mock gắn chặt cấu trúc nội bộ | Thường ít mock hơn nhưng setup có thể phức tạp |
| Phát hiện lỗi tích hợp | Hạn chế | Tốt hơn trong phạm vi được chạy thật |

Không cần ép toàn bộ test suite theo một phong cách. Chọn cách cô lập theo câu hỏi và rủi ro. Với logic domain thuần, test cộng tác với object thật thường đơn giản. Với lời gọi thanh toán hoặc email bên ngoài, stub/fake giúp kiểm soát phản hồi và tránh tác động thật.

## 7. Test double là gì?

**Test double** là một đối tượng thay thế được dùng trong test để đứng vào vị trí của collaborator thật. Mục đích có thể là cung cấp dữ liệu, mô phỏng hành vi, ghi nhận tương tác hoặc kiểm soát phản hồi.

Các loại thường gặp:

- **Dummy:** đối tượng được truyền vào chỉ để lấp tham số, không được sử dụng trong test.
- **Stub:** trả về dữ liệu hoặc phản hồi đã định trước.
- **Spy:** ghi nhận cách đối tượng được gọi để test có thể kiểm tra tương tác.
- **Mock:** đối tượng có kỳ vọng tương tác được khai báo trước và xác minh trong test.
- **Fake:** triển khai đơn giản nhưng hoạt động được, thường thay thế một thành phần thật như repository trong bộ nhớ.

Trong thực tế, một thư viện có thể cung cấp mock, stub và spy qua cùng một API. Tên gọi mô tả vai trò trong test, không nhất thiết là một loại lớp riêng biệt.

### Dummy

Dummy hữu ích khi API yêu cầu tham số nhưng hành vi đang kiểm tra không dùng tới tham số đó. Nếu dummy bất ngờ được sử dụng, test có thể phát hiện qua việc cấu hình nó ném lỗi hoặc không cung cấp chức năng. Không nên tạo dummy phức tạp nếu có thể thiết kế API gọn hơn.

### Stub

Stub cung cấp phản hồi đã định trước để SUT đi qua một nhánh cụ thể.

Ví dụ: `InventoryGateway` trả về còn hàng để test quy tắc tạo đơn. Test tập trung vào hành vi của `CheckoutService`, không cần kiểm tra thuật toán tồn kho trong cùng test.

### Spy

Spy cho phép quan sát tương tác thật hoặc tương tác được ghi nhận. Ví dụ kiểm tra một sự kiện `OrderCreated` được phát đúng một lần khi đơn được tạo thành công.

Hãy dùng spy khi số lần hoặc dữ liệu tương tác là một phần của hợp đồng. Tránh xác minh mọi lời gọi nội bộ vì điều đó làm test phụ thuộc vào thứ tự triển khai.

### Mock

Mock thường được cấu hình với kỳ vọng như “gọi `charge` đúng một lần với số tiền X”. Nó phù hợp khi tương tác là hành vi cần bảo vệ, ví dụ không được gửi thanh toán nếu đơn không hợp lệ.

Nếu test chỉ cần kết quả trả về từ collaborator, stub thường đủ. Dùng mock cho mọi collaborator có thể biến test thành bản sao của thuật toán triển khai.

### Fake

Fake có logic đơn giản và có thể dùng được trong test. Ví dụ `InMemoryOrderRepository` lưu đơn trong map để kiểm tra hành vi đọc/ghi ở mức component. Fake cần giữ những đặc tính liên quan của hợp đồng, nhưng không nhất thiết tái hiện mọi chi tiết của database thật.

Một fake repository không chứng minh SQL, transaction, index hay mapping ORM đúng. Những điều đó cần test tích hợp với database phù hợp.

## 8. Chọn loại test double theo câu hỏi cần trả lời

| Câu hỏi | Loại thường phù hợp | Ví dụ |
|---|---|---|
| Cần một tham số không dùng tới? | Dummy | `AuditContext` trong test không đi qua nhánh audit |
| Cần SUT nhận một phản hồi cụ thể? | Stub | Kho trả về `OUT_OF_STOCK` |
| Cần kiểm tra một tương tác đã xảy ra? | Spy | Sự kiện được phát sau khi tạo đơn |
| Cần bảo đảm một lệnh ngoài được gọi đúng theo hợp đồng? | Mock | Chỉ thu tiền khi đơn hợp lệ |
| Cần một collaborator có hành vi đủ thực tế nhưng nhẹ? | Fake | Repository trong bộ nhớ |
| Cần xác minh giao tiếp thật giữa hai thành phần? | Thành phần thật/contract test | Adapter gọi API theo schema đã thỏa thuận |

Chọn test double sau khi đã xác định hành vi. Không nên bắt đầu bằng câu hỏi “mock lớp nào?” rồi mới tìm assertion.

### Một test có thể không cần test double

Nếu SUT chỉ phụ thuộc vào các object domain thuần, hãy dùng object thật. Việc mock `Money`, `OrderLine` hoặc một value object đơn giản thường không đem lại lợi ích và có thể bỏ qua logic thật mà test cần xác minh.

### Một test có thể cần nhiều loại test double

Một component có thể dùng stub cho cổng thanh toán, fake cho repository và spy cho event publisher. Tuy nhiên, mỗi test double nên phục vụ một mục tiêu rõ ràng. Nếu setup trở nên phức tạp hơn logic đang kiểm tra, hãy xem lại ranh giới hoặc chia hành vi thành các test nhỏ hơn.

## 9. Ví dụ Java: chọn ranh giới cho hành vi checkout

Giả sử yêu cầu:

1. Không tạo đơn nếu giỏ hàng rỗng.
2. Không tạo đơn nếu tồn kho không đủ.
3. Chỉ thu tiền khi đơn hợp lệ và tồn kho đã được xác nhận.
4. Khi thanh toán thành công, đơn chuyển sang `PAID` và phát sự kiện tạo đơn.
5. Khi thanh toán thất bại, đơn không được ghi nhận là đã thanh toán.

Có thể mô hình hóa các cổng phụ thuộc:

```java
interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

interface OrderRepository {
    void save(Order order);
}

interface EventPublisher {
    void publish(OrderCreated event);
}
```

`CheckoutService` có thể là SUT cho hành vi điều phối checkout. `Order`, `Money` và quy tắc tổng tiền có thể là object thật; các cổng inventory/payment/repository/event có thể được thay thế trong unit/component test để kiểm soát tình huống.

### Test quy tắc giỏ hàng rỗng

Đơn vị hành vi: giỏ rỗng bị từ chối và không gây tác động bên ngoài.

Expected result:

- Trả lỗi `EMPTY_CART` hoặc kết quả tương đương theo hợp đồng.
- Không gọi kiểm tra tồn kho.
- Không gọi cổng thanh toán.
- Không lưu đơn.
- Không phát sự kiện tạo đơn.

Ở đây, kiểm tra tương tác với cổng ngoài là hợp lý vì yêu cầu bảo đảm không có tác động khi giỏ rỗng. Không cần xác minh mọi phương thức nội bộ của `CheckoutService`.

### Test thanh toán thành công

Đơn vị hành vi: đơn hợp lệ được thanh toán và ghi nhận trạng thái đúng.

Setup:

- Giỏ có một mặt hàng hợp lệ.
- Inventory stub trả về còn hàng.
- Payment stub trả về thành công.
- Repository fake lưu đơn trong bộ nhớ.
- Event publisher spy ghi nhận sự kiện.

Expected result:

- Kết quả checkout thành công.
- Đơn được lưu với trạng thái `PAID`.
- Số tiền gửi sang cổng thanh toán bằng tổng tiền theo quy tắc.
- Một sự kiện `OrderCreated` được phát với đúng order ID.

### Test thanh toán thất bại

Đơn vị hành vi: khi cổng thanh toán từ chối, hệ thống không ghi nhận đơn là đã thanh toán.

Expected result phụ thuộc chính sách nghiệp vụ: có thể lưu đơn ở trạng thái `PAYMENT_FAILED` hoặc không lưu đơn, nhưng phải được xác định rõ. Test cần kiểm tra trạng thái và tác động thực tế, không suy ra từ tên phương thức nội bộ.

## 10. Ví dụ test với stub và fake

Ví dụ đơn giản về cách một fake repository lưu trạng thái:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

Fake này phù hợp để kiểm tra logic component cần lưu và đọc đơn trong cùng test. Nó không mô phỏng concurrency, transaction hoặc truy vấn database thật.

Một stub payment có thể được viết trực tiếp:

```java
final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        return result;
    }
}
```

Stub này cho phép test kiểm soát phản hồi thanh toán thành công hoặc thất bại. Nếu cần kiểm tra số tiền hoặc số lần gọi, có thể thêm ghi nhận hoặc dùng mock/spy của thư viện. Không nên thêm bộ đếm vào mọi stub nếu test không cần xác minh tương tác đó.

## 11. Kiểm tra trạng thái hay kiểm tra tương tác?

Hai cách xác minh thường gặp:

- **State verification:** kiểm tra trạng thái hoặc kết quả sau hành động.
- **Behavior/interaction verification:** kiểm tra tương tác với collaborator.

State verification thường bền vững hơn khi mục tiêu là kết quả nghiệp vụ. Interaction verification phù hợp khi tương tác là một phần của hợp đồng hoặc khi không có trạng thái trực tiếp để quan sát.

| Tình huống | Nên ưu tiên | Lý do |
|---|---|---|
| Hàm tính tổng | State/result | Giá trị tổng là kết quả nghiệp vụ |
| Đơn sau checkout | State | Trạng thái và dữ liệu đơn cần đúng |
| Không được thu tiền khi đơn sai | Interaction | Không gọi cổng thanh toán là điều kiện quan trọng |
| Phát sự kiện tích hợp | Interaction hoặc message state | Sự kiện là tác động được công bố ra ngoài |
| Gọi helper nội bộ | Thường không kiểm tra | Chi tiết triển khai có thể thay đổi |
| Retry dịch vụ ngoài tối đa N lần | Interaction | Số lần thử là một phần của chính sách retry |

### Tránh xác minh quá mức

Test như “gọi `validateCart`, rồi `calculateTax`, rồi `calculateShipping`, rồi `persist` theo đúng thứ tự” có thể thất bại khi nhóm tái cấu trúc nhưng hành vi không đổi. Chỉ kiểm tra thứ tự khi thứ tự đó ảnh hưởng kết quả hoặc là cam kết của giao thức.

Ví dụ, “xác nhận tồn kho trước khi thu tiền” là quy tắc quan trọng vì thu tiền trước rồi mới phát hiện hết hàng có thể tạo tác động không mong muốn. Ngược lại, thứ tự gọi hai hàm thuần độc lập có thể không cần kiểm tra.

## 12. Đặt test double tại ranh giới ổn định

Một ranh giới tốt thường là nơi hệ thống trao đổi với môi trường hoặc một collaborator có hợp đồng rõ:

- Interface tới cổng thanh toán.
- Client HTTP hoặc message producer.
- Repository hoặc adapter database.
- Clock hoặc nguồn thời gian.
- File system hoặc object storage.
- Dịch vụ gửi email, SMS hoặc thông báo.

Thay thế ở ranh giới ổn định giúp test không phụ thuộc cách một module được chia thành các lớp private. Ví dụ mock `PaymentGateway` thường bền vững hơn mock một lớp `PaymentRequestBuilder` nội bộ chỉ tồn tại để hỗ trợ triển khai hiện tại.

### Ports and Adapters

Trong kiến trúc Ports and Adapters (Hexagonal Architecture), ứng dụng phụ thuộc vào port (interface) mô tả khả năng cần dùng; adapter kết nối port đó với HTTP, database hoặc nhà cung cấp ngoài. Test có thể thay adapter thật bằng fake hoặc stub ở port.

Không cần áp dụng kiến trúc này một cách hình thức cho mọi ứng dụng. Ý tưởng cốt lõi là có một điểm giao tiếp rõ ràng để kiểm soát phụ thuộc và kiểm tra hợp đồng.

### Không tạo interface chỉ để mock

Không phải mọi lớp đều cần interface. Nếu một lớp domain thuần không có phụ thuộc ngoài và có thể được tạo trực tiếp, dùng object thật thường đơn giản hơn. Tạo interface chỉ để mock có thể làm kiến trúc phức tạp mà không cải thiện khả năng kiểm thử.

## 13. Khi nào nên dùng phụ thuộc thật?

Dùng collaborator thật khi:

- Nó là logic domain nhỏ, xác định và nhanh.
- Hành vi của nó là một phần của quy tắc đang kiểm tra.
- Việc thay thế sẽ làm test bỏ qua logic quan trọng.
- Không có I/O hoặc trạng thái dùng chung khó kiểm soát.
- Setup thật đơn giản và kết quả có thể tái hiện.

Ví dụ, `Money`, `TaxRate`, `OrderLine` hoặc một policy thuần thường nên chạy thật khi test tổng tiền. Mock các object này có thể làm test khẳng định kết quả do chính test tự cung cấp thay vì tính toán thật.

Dùng phụ thuộc thật cũng có thể phù hợp ở integration test: database thật trong container, broker thử nghiệm hoặc HTTP server giả lập theo contract. Điều cần tránh là gọi dịch vụ production hoặc hệ thống ngoài không kiểm soát trong test tự động.

## 14. Khi nào nên thay thế phụ thuộc?

Thay thế collaborator khi nó:

- Gọi mạng hoặc dịch vụ ngoài tốn thời gian.
- Tạo tác động không thể đảo ngược như thu tiền hoặc gửi thông báo thật.
- Phụ thuộc thời gian, ngẫu nhiên hoặc môi trường khó kiểm soát.
- Có trạng thái dùng chung khiến test không ổn định.
- Không liên quan tới câu hỏi đang kiểm tra.
- Cần tạo tình huống lỗi hiếm hoặc khó tái hiện từ dịch vụ thật.

Ví dụ, test quy tắc hết hạn mã giảm giá nên dùng clock cố định thay vì phụ thuộc đồng hồ hệ thống. Test thanh toán bị từ chối nên dùng stub trả về trạng thái từ chối thay vì gửi giao dịch thật tới cổng thanh toán.

### Cẩn trọng khi thay thế database

Fake repository có thể kiểm tra logic điều phối nhưng không chứng minh:

- SQL hoặc query ORM đúng.
- Transaction và rollback hoạt động.
- Constraint, index hoặc isolation level đúng.
- Mapping kiểu dữ liệu và timezone đúng.
- Migration tương thích schema.

Những hành vi này cần integration test với database phù hợp. Không nên dùng fake repository để kết luận toàn bộ persistence layer đã đúng.

## 15. Ranh giới cho thời gian, ngẫu nhiên và cấu hình

Clock, random generator, ID generator và feature flag là các phụ thuộc có thể khiến test khó tái hiện.

### Clock

Thay vì gọi trực tiếp `Instant.now()` trong logic cần kiểm tra thời hạn, có thể truyền `Clock` hoặc một abstraction thời gian. Test dùng clock cố định để kiểm tra trước, đúng tại và sau thời điểm hết hạn.

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);
```

Đồng hồ cố định giúp test không thay đổi theo ngày chạy. Nếu cần kiểm tra thời gian trôi, dùng clock giả lập có thể điều khiển thay vì `sleep`.

### Nguồn ngẫu nhiên

Nếu logic dùng random để chọn mẫu hoặc tạo ID, hãy kiểm soát seed hoặc truyền nguồn random có thể thay thế. Tuy nhiên, không nên làm mất tính ngẫu nhiên của sản phẩm trong test tích hợp nếu chính phân phối ngẫu nhiên là hành vi cần đánh giá.

### Cấu hình

Feature flag và biến môi trường nên được thiết lập rõ trong test. Một test không nên phụ thuộc vào cấu hình máy cá nhân hoặc giá trị mặc định không được ghi lại.

## 16. Ranh giới với database và transaction

Khi hành vi cần xác minh liên quan đến lưu dữ liệu, hãy chọn rõ mục tiêu:

- Kiểm tra quy tắc domain trước khi lưu: có thể dùng repository fake.
- Kiểm tra adapter ánh xạ object sang bản ghi: cần database/test container hoặc database tương thích.
- Kiểm tra transaction nhiều thao tác: cần test trên hệ thống transaction thật hoặc môi trường tương đương.
- Kiểm tra rollback khi một bước thất bại: cần gây lỗi tại đúng điểm và xác minh dữ liệu sau rollback.
- Kiểm tra tính duy nhất hoặc cạnh tranh cập nhật: cần integration/concurrency test với database thật.

Một fake trong bộ nhớ thường không có semantics giống database về isolation, khóa, constraint hoặc transaction. Nó hữu ích cho một phạm vi hẹp nhưng không thể thay thế mọi integration test.

### Dữ liệu test và dọn dẹp

Integration test cần có chiến lược dữ liệu:

- Tạo dữ liệu riêng cho mỗi test hoặc mỗi worker.
- Dùng transaction rollback nếu phù hợp với cách ứng dụng truy cập dữ liệu.
- Xóa dữ liệu theo ID/namespace test.
- Tránh phụ thuộc thứ tự chạy.
- Không dùng dữ liệu thật có thông tin nhạy cảm.
- Xác minh cleanup sau cả trường hợp thành công và thất bại.

Nếu test chạy song song, tên dữ liệu hoặc schema có thể cần namespace riêng để tránh xung đột.

## 17. Ranh giới với HTTP, message broker và dịch vụ ngoài

Các giao tiếp ngoài cần được kiểm tra ở nhiều mức.

### Unit/component test

Thay HTTP client hoặc message producer bằng stub/fake để kiểm tra quy tắc điều phối và xử lý phản hồi. Ví dụ service nhận HTTP 503 và thực hiện retry theo chính sách.

### Contract test

Kiểm tra consumer tạo request đúng và xử lý response theo hợp đồng; hoặc provider trả schema, header, mã trạng thái và semantics phù hợp. Contract test giúp phát hiện hai phía thay đổi không tương thích mà không cần chạy toàn bộ hệ thống production.

### Integration test

Chạy adapter thật với server giả lập hoặc dịch vụ sandbox để kiểm tra serialization, header, timeout, retry, authentication và xử lý lỗi giao thức.

### End-to-end test

Chọn một số hành trình quan trọng đi qua nhiều dịch vụ thật hoặc môi trường gần production. Số lượng nên được kiểm soát vì test loại này thường chậm và dễ phụ thuộc môi trường.

Không có một test đơn lẻ thay thế tất cả các mức. Unit test chứng minh quy tắc cục bộ; contract/integration test chứng minh giao tiếp; end-to-end test chứng minh một số luồng tổng thể.

## 18. Kiểm tra bất đồng bộ và sự kiện

Khi SUT phát message hoặc sự kiện, test cần xác định điểm xác minh:

- Sự kiện đã được tạo trong bộ nhớ.
- Sự kiện đã được đưa vào outbox.
- Message đã được publish tới broker.
- Consumer đã xử lý và cập nhật trạng thái.

Các mốc này không tương đương. Một unit test có thể kiểm tra event object được tạo. Một integration test có thể kiểm tra outbox hoặc broker. Một test component consumer có thể xác minh message làm trạng thái thay đổi.

### Tránh chờ bằng sleep

Không nên dùng `Thread.sleep()` với thời gian tùy ý để đợi sự kiện. Hãy dùng cơ chế chờ có timeout, polling có điều kiện hoặc đồng bộ hóa mà test framework hỗ trợ. Timeout phải có thông điệp chẩn đoán và không để worker tiếp tục chạy sau khi test đã thất bại.

### Xác minh đúng một lần hay ít nhất một lần

Broker có thể cung cấp semantics giao nhận ít nhất một lần. Nếu consumer có thể nhận message trùng, test nên xác minh xử lý idempotent hoặc deduplication theo hợp đồng. Đừng mock broker rồi kết luận semantics giao nhận thật đã được kiểm tra.

## 19. Chọn ranh giới theo rủi ro và chi phí lỗi

Không phải mọi hành vi đều cần cùng một mức test. Ưu tiên dựa trên:

- Mức độ ảnh hưởng nếu hành vi sai.
- Khả năng xảy ra lỗi.
- Độ phức tạp của logic.
- Số hệ thống hoặc nhóm sở hữu liên quan.
- Mức độ khó tái hiện lỗi production.
- Chi phí của test và thời gian phản hồi mong muốn.

Ví dụ:

| Hành vi | Rủi ro | Ranh giới nên cân nhắc |
|---|---|---|
| Tính tổng tiền và thuế | Cao | Unit/domain với policy thật; thêm test biên |
| Áp dụng quyền truy cập | Cao | Unit/component cho quy tắc; integration ở middleware/API |
| Ghi đơn và transaction | Cao | Unit cho quy tắc; integration với database |
| Gửi email xác nhận | Trung bình | Unit với stub; integration adapter; không gửi email thật trong test thường |
| Hiển thị định dạng ngày | Thấp đến trung bình | Unit với clock/locale cố định |
| Luồng checkout xuyên nhiều dịch vụ | Cao | Một số end-to-end cùng nhiều unit/contract/integration test |

### Tách test theo loại bằng chứng

Một quy tắc quan trọng có thể cần nhiều test ở các ranh giới khác nhau:

1. Unit test xác minh tính toán hoặc quyết định.
2. Component test xác minh phối hợp trong module.
3. Contract test xác minh request/response hoặc message schema.
4. Integration test xác minh database hoặc adapter.
5. End-to-end test xác minh hành trình quan trọng.

Các test này không trùng mục tiêu nếu mỗi test có câu hỏi và bằng chứng riêng. Chúng trở nên dư thừa khi nhiều test chỉ xác minh cùng một kết quả mà không bổ sung độ tin cậy.

## 20. Tránh các test quá mong manh

Test mong manh (*brittle test*) thường thất bại khi cấu trúc nội bộ thay đổi dù hành vi vẫn đúng.

Nguyên nhân thường gặp:

- Mock quá nhiều lớp nội bộ.
- Xác minh thứ tự mọi lời gọi phương thức.
- Kiểm tra chi tiết private hoặc số lần gọi helper không phải hợp đồng.
- Dùng fixture lớn và khó hiểu.
- Phụ thuộc vào thời gian, random, thứ tự test hoặc dữ liệu dùng chung.
- Dùng snapshot quá rộng mà không phân biệt trường có ý nghĩa.

### Kiểm tra hợp đồng thay vì sơ đồ gọi nội bộ

Thay vì yêu cầu “phương thức A gọi B rồi C”, hãy hỏi:

- Khi đầu vào hợp lệ, kết quả nào phải xuất hiện?
- Khi collaborator từ chối, trạng thái nào phải được giữ?
- Có tác động ngoài nào bị cấm không?
- Có thứ tự nào thực sự cần thiết để bảo đảm tính đúng không?

Nếu thứ tự gọi là quy tắc, hãy kiểm tra đúng mức cần thiết. Ví dụ xác minh “không charge trước khi inventory được xác nhận” là hợp lý; xác minh “gọi helper `buildPaymentPayload` trước `mapOrder`” thường là chi tiết triển khai.

## 21. Chọn phạm vi khi một test đang quá lớn

Một test có thể đang kiểm tra quá nhiều nếu:

- Setup cần nhiều dịch vụ và trạng thái không liên quan.
- Một test thất bại có thể do nhiều quy tắc khác nhau.
- Có nhiều assertion không cùng một hành vi.
- Test cần nhiều mock chỉ để đi tới một nhánh nhỏ.
- Thời gian chạy lớn nhưng phần lớn thời gian dành cho khởi động môi trường không liên quan.

### Cách chia test

1. Nhóm assertion theo quy tắc hoặc kết quả hành vi.
2. Xác định phần tiền điều kiện dùng chung.
3. Tách test khi có thể tạo đầu vào và kết quả mong đợi độc lập.
4. Giữ test tích hợp rộng nếu nó chứng minh một hợp đồng xuyên thành phần quan trọng.
5. Tránh chia nhỏ đến mức mỗi test chỉ xác minh một chi tiết không có ý nghĩa.

Ví dụ một test checkout khổng lồ có thể được chia thành:

- Giỏ rỗng bị từ chối.
- Hết hàng không thu tiền.
- Thanh toán bị từ chối giữ trạng thái phù hợp.
- Thanh toán thành công tạo đơn `PAID`.
- Sự kiện được phát sau khi đơn được xác nhận.

Một số hành vi có thể vẫn cần test tích hợp để xác minh transaction và outbox cùng nhau.

## 22. Chọn phạm vi khi một test quá nhỏ

Test có thể quá nhỏ nếu:

- Chỉ xác minh một phương thức được gọi.
- Mock toàn bộ collaborator nên không có logic thực tế nào tạo ra kết quả.
- Không kiểm tra đầu ra hoặc trạng thái có ý nghĩa.
- Test chỉ bảo đảm một setter lưu đúng giá trị do test truyền vào.
- Các test nhỏ đều pass nhưng module vẫn có thể tích hợp sai.

Khi đó, mở rộng phạm vi để bao gồm một hành vi domain hoặc component hoàn chỉnh. Có thể dùng các đối tượng thật trong cùng module và chỉ thay thế phụ thuộc bên ngoài.

## 23. Tạo dữ liệu và fixture theo ranh giới

Fixture là dữ liệu và trạng thái chuẩn bị cho test. Fixture tốt làm rõ điều kiện của hành vi; fixture xấu che giấu điều kiện trong nhiều lớp helper.

### Fixture tối thiểu có ý nghĩa

- Chỉ tạo dữ liệu cần thiết cho hành vi.
- Dùng giá trị có ý nghĩa nghiệp vụ thay vì chuỗi tùy ý như `foo1` nếu có thể.
- Nêu rõ trạng thái quan trọng trong tên builder hoặc test.
- Tránh phụ thuộc vào mặc định ẩn.
- Không dùng chung mutable fixture giữa các test nếu có thể gây rò trạng thái.

Ví dụ tên builder dễ hiểu:

```java
Order anOrderWithEligibleItems();
Order anOrderWithExpiredCoupon();
Order anOrderWithoutAvailableStock();
```

Các builder nên tạo dữ liệu hợp lệ theo mặc định. Nếu cần dữ liệu không hợp lệ, tên phương thức nên thể hiện điều đó.

### Fixture không thay thế assertion

Một builder tên `paidOrder()` không chứng minh SUT đã chuyển đơn sang trạng thái `PAID`. Test cần kiểm tra trạng thái sau hành động, không chỉ tin vào tên fixture.

## 24. Ghi rõ ranh giới và test double trong test case

Để người khác hiểu test đang chứng minh điều gì, có thể ghi các trường sau:

| Trường | Nội dung |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement/Rule ID | Yêu cầu hoặc quy tắc nghiệp vụ |
| Behavior | Hành vi quan sát được cần xác minh |
| SUT | Hàm, object, component hoặc API được kiểm tra |
| Boundary | Phạm vi thực thi thật của test |
| Real collaborators | Các thành phần chạy thật |
| Test doubles | Dummy/stub/spy/mock/fake và lý do dùng |
| Preconditions | Dữ liệu và trạng thái ban đầu |
| Action | Thao tác hoặc sự kiện kích hoạt |
| Expected result | Giá trị, trạng thái hoặc tương tác cần quan sát |
| Side effects | Tác động ngoài được phép hoặc bị cấm |
| Evidence | Assertion, response, event, database state hoặc log |

### Ví dụ ghi phạm vi

```text
Test ID: CHK-EMPTY-01
Requirement: CHECKOUT-RULE-01
Behavior: Giỏ rỗng bị từ chối và không phát sinh thanh toán.
SUT: CheckoutService
Real: Cart, Order validation, domain value objects
Stub: InventoryGateway không được gọi
Mock/Spy: PaymentGateway, OrderRepository, EventPublisher
Precondition: Giỏ không có dòng hàng
Action: Gọi checkout
Expected: EMPTY_CART; không charge, không save, không publish
Boundary: Component test, không kết nối dịch vụ ngoài hoặc database thật
```

Ví dụ này cho biết rõ test nào đang được kiểm tra, điều gì được chạy thật và vì sao các cổng ngoài được thay thế.

## 25. Ma trận lựa chọn ranh giới

Khi có nhiều hành vi, dùng ma trận để tránh mọi test bị đặt ở cùng một mức.

| Hành vi | Unit/domain | Component | Contract | Integration | End-to-end |
|---|---|---|---|---|---|
| Tính giá và giảm giá | Chính | Có thể | Không thường xuyên | Không thường xuyên | Một số luồng |
| Xác thực quyền | Chính | Có | API contract | Middleware/identity | Luồng quan trọng |
| Lưu đơn và transaction | Domain rule | Có | Không thường xuyên | Chính | Một số luồng |
| Giao tiếp cổng thanh toán | Xử lý phản hồi | Có | Chính | Sandbox/adapter | Một số luồng |
| Phát và nhận sự kiện | Tạo event | Có | Schema/message | Broker/outbox | Một số luồng |

“Chính” nghĩa là mức nên cung cấp bằng chứng chủ đạo. “Có thể” nghĩa là bổ sung nếu rủi ro hoặc kiến trúc cần. Ma trận phải được điều chỉnh theo sản phẩm thực tế.

## 26. Quy trình chọn đơn vị hành vi và ranh giới test

1. **Đọc yêu cầu.** Xác định quy tắc, điều kiện, ngoại lệ và kết quả mong đợi.
2. **Viết hành vi quan sát được.** Dùng Given/When/Then hoặc cấu trúc tương đương.
3. **Chọn SUT.** Xác định hàm, object, component, API hoặc luồng cần đánh giá.
4. **Liệt kê collaborator.** Phân biệt domain object, I/O, dịch vụ ngoài, clock, random và cấu hình.
5. **Xác định ranh giới.** Chọn thành phần chạy thật và điểm thay thế phụ thuộc.
6. **Đánh giá rủi ro.** Xác định hành vi nào cần unit, component, contract, integration hoặc end-to-end evidence.
7. **Chọn test double nếu cần.** Dùng dummy, stub, spy, mock hoặc fake theo mục đích cụ thể.
8. **Xác định oracle.** Ưu tiên kết quả và trạng thái; kiểm tra tương tác khi tương tác là hợp đồng.
9. **Chuẩn bị fixture.** Dữ liệu tối thiểu, trạng thái rõ, không phụ thuộc mặc định ẩn.
10. **Viết test case.** Ghi ID, yêu cầu, tiền điều kiện, hành động, expected result và ranh giới.
11. **Kiểm tra độ bền.** Đánh giá test có phụ thuộc chi tiết triển khai, thời gian hoặc trạng thái dùng chung không.
12. **Bổ sung bằng chứng ở mức khác.** Nếu test nhỏ không xác minh được giao tiếp hoặc transaction, thêm contract/integration test phù hợp.

## 27. Sai lầm thường gặp

- **Đồng nhất một phương thức với một đơn vị test.** Bỏ qua hành vi có thể trải qua nhiều object hoặc nhiều phương thức.
- **Đồng nhất một lớp với một đơn vị test.** Có thể kiểm tra quá nhiều chi tiết cấu trúc hoặc bỏ sót hành vi thực.
- **Chỉ kiểm tra lời gọi phương thức.** Không chứng minh kết quả nghiệp vụ.
- **Mock mọi collaborator.** Test có thể chỉ kiểm tra cách mock được cấu hình.
- **Dùng mock cho value object thuần.** Bỏ qua logic thật và làm setup phức tạp.
- **Dùng fake repository để kết luận SQL đúng.** Fake không tái hiện đầy đủ semantics database.
- **Kiểm tra mọi thứ qua end-to-end.** Test chậm và khó xác định nguyên nhân.
- **Chỉ có unit test.** Bỏ sót mapping, transaction, contract và tích hợp.
- **Mock chi tiết nội bộ.** Refactor không đổi hành vi vẫn làm test thất bại.
- **Xác minh thứ tự tương tác không có ý nghĩa.** Tạo coupling không cần thiết.
- **Không kiểm soát clock hoặc random.** Test khó tái hiện theo thời gian.
- **Dùng sleep cho bất đồng bộ.** Tạo test chậm và chập chờn.
- **Fixture quá lớn hoặc ẩn điều kiện.** Người đọc không hiểu vì sao test đi vào nhánh.
- **Không ghi ranh giới.** Người đọc nhầm test mock là test tích hợp hoặc ngược lại.
- **Không liên kết test với yêu cầu.** Khó biết test nào cần sửa khi quy tắc thay đổi.

## 28. Checklist trước khi chấp nhận một test

- Hành vi cần xác minh được mô tả bằng kết quả quan sát được.
- Test có một mục tiêu chính và tên phản ánh mục tiêu đó.
- SUT được xác định rõ.
- Ranh giới test nêu rõ thành phần thật và thành phần thay thế.
- Mỗi test double có lý do cụ thể.
- Logic domain quan trọng không bị mock bỏ qua.
- Assertion kiểm tra kết quả hoặc tác động có ý nghĩa.
- Tương tác chỉ được xác minh khi nó là một phần của hợp đồng.
- Không kiểm tra chi tiết nội bộ dễ thay đổi nếu không cần thiết.
- Clock, random, cấu hình và trạng thái dùng chung được kiểm soát khi cần.
- Test không gây tác động tới dịch vụ production hoặc dữ liệu thật.
- Nếu có database, broker hoặc HTTP, mức integration/contract phù hợp đã được xác định.
- Test có tiền điều kiện, dữ liệu và expected result tái hiện được.
- Có liên kết tới yêu cầu hoặc quy tắc nghiệp vụ.
- Khi hành vi quan trọng xuyên nhiều ranh giới, có đủ bằng chứng ở các mức phù hợp.

Chọn đúng đơn vị hành vi giúp mỗi test trả lời một câu hỏi có ý nghĩa. Chọn đúng ranh giới giúp kiểm soát những phụ thuộc cần thiết mà vẫn giữ logic quan trọng chạy thật. Khi test double được dùng có mục đích và kết quả được kiểm tra theo hợp đồng, bộ test sẽ dễ đọc, ít mong manh và cung cấp bằng chứng đáng tin cậy hơn cho các quy tắc nghiệp vụ.
