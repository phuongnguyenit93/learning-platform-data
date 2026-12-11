# Giảm phụ thuộc vào chi tiết triển khai không thuộc hợp đồng

Test tốt bảo vệ hành vi mà hệ thống cam kết với người dùng và các thành phần phụ thuộc. Test brittle lại khóa chặt vào cách code đang thực hiện hành vi đó: tên private method, thứ tự gọi helper, cấu trúc DOM, câu SQL cụ thể hoặc số lần một mock nội bộ được gọi. Khi nhóm tái cấu trúc code mà không đổi hành vi, những test này vẫn fail và buộc nhóm sửa test theo implementation mới. Điều đó làm giảm niềm tin vào bộ kiểm thử và khiến việc cải tiến code trở nên tốn kém.

Giảm phụ thuộc vào chi tiết triển khai không có nghĩa là bỏ qua các kiểm tra kỹ thuật. Nhóm vẫn phải xác minh API, schema, event, persistence, bảo mật, hiệu năng và các side effect nếu chúng thuộc hợp đồng của hệ thống. Việc cần làm là xác định ranh giới nào được cam kết, sau đó viết test quan sát hành vi qua ranh giới đó. Những lựa chọn nội bộ có thể thay đổi mà không ảnh hưởng hợp đồng thì không nên trở thành điều kiện pass/fail của test.

## 1. Hợp đồng và chi tiết triển khai

Hợp đồng là tập hợp hành vi hoặc đặc tính mà một thành phần cam kết cung cấp cho caller, người dùng hoặc hệ thống phụ thuộc. Hợp đồng có thể được mô tả trong requirement, API specification, event schema, business rule, compatibility policy, service-level objective hoặc giao diện công khai của một module.

Chi tiết triển khai là cách thành phần hiện thực hóa hợp đồng. Ví dụ: tên method private, class helper, cấu trúc vòng lặp, thứ tự gọi các hàm nội bộ, loại collection, cách chia file, câu SQL được ORM sinh ra hoặc class CSS dùng để bố trí giao diện.

| Thuộc tính | Thuộc hợp đồng khi... | Thường là chi tiết triển khai khi... |
| --- | --- | --- |
| HTTP status và response | API specification cam kết status, field hoặc semantics cụ thể | Test kiểm tra header nội bộ không được công bố |
| Event/message schema | Consumer phụ thuộc vào tên field, version và semantics | Test khóa chặt tên class producer hoặc helper serialize |
| Database | Schema/migration hoặc durability là cam kết cần tương thích | Test đòi một câu SQL cụ thể dù kết quả lưu trữ giống nhau |
| UI | Accessible name, role, thao tác và nội dung là hành vi người dùng | Test phụ thuộc vào DOM nesting hoặc class layout riêng |
| Thứ tự thao tác | Thứ tự có ý nghĩa nghiệp vụ, bảo mật hoặc consistency | Test ép thứ tự các helper nội bộ không quan sát được |
| Hiệu năng | Latency/throughput là SLO hoặc yêu cầu đã thống nhất | Test đòi số lần gọi private cache method |
| Logging | Log/audit record là yêu cầu vận hành hoặc tuân thủ | Test so khớp toàn bộ câu log debug không được cam kết |

Một thuộc tính không tự động là hợp đồng chỉ vì nó đang xuất hiện trong code. Ngược lại, một chi tiết kỹ thuật có thể trở thành hợp đồng nếu hệ thống khác phụ thuộc vào nó hoặc tổ chức đã cam kết duy trì nó. Ví dụ, schema database nội bộ thường không phải public API, nhưng có thể là hợp đồng giữa hai service cùng đọc một database hoặc giữa ứng dụng và quy trình migration.

## 2. Vì sao test phụ thuộc implementation gây khó khăn?

Khi test kiểm tra chi tiết không thuộc hợp đồng, nó tạo ra false alarm: test fail dù hành vi bên ngoài vẫn đúng. Nhóm mất thời gian cập nhật test sau mỗi lần đổi cấu trúc, và có thể ngại refactor vì sợ phá hàng loạt test.

Các hệ quả phổ biến:

- Refactor đổi cấu trúc nhưng không đổi behavior vẫn làm test fail.
- Test mô tả cách code được viết thay vì điều hệ thống phải làm.
- Mock và spy được đặt quá sâu trong implementation.
- Test phụ thuộc vào thứ tự gọi hàm nội bộ, số lần gọi hoặc tên helper.
- Thay đổi framework, ORM, UI component hoặc thuật toán kéo theo nhiều test phải sửa.
- Test fail tạo nhiễu, khiến defect thật khó được chú ý.
- Người bảo trì mất niềm tin và có xu hướng bỏ qua hoặc disable test.

Test brittle cũng có thể tạo ra cảm giác an toàn giả. Một test xác nhận controller gọi đúng private collaborator không chứng minh response của API đúng hoặc dữ liệu được lưu đúng. Test có thể pass trong khi người dùng vẫn nhận kết quả sai.

## 3. Nhận diện dấu hiệu test khóa chặt vào chi tiết nội bộ

Hãy xem xét test khi có một hoặc nhiều dấu hiệu sau:

1. Test gọi trực tiếp private method, dùng reflection hoặc truy cập field nội bộ.
2. Test kiểm tra tên class, tên helper hoặc cấu trúc package không phải API công khai.
3. Test yêu cầu các collaborator được gọi theo một thứ tự nội bộ cụ thể dù thứ tự đó không ảnh hưởng kết quả.
4. Test kiểm tra số lần gọi mock chính xác dù số lần gọi không phải cam kết.
5. Test so khớp toàn bộ câu SQL hoặc cấu trúc truy vấn sinh bởi ORM.
6. Test UI phụ thuộc vào class CSS, vị trí phần tử hoặc DOM nesting.
7. Test kiểm tra một chuỗi log debug đầy đủ thay vì event/log field có ý nghĩa vận hành.
8. Test fail sau khi đổi thuật toán hoặc thay thư viện dù output và side effect vẫn đúng.
9. Một thay đổi nhỏ trong cách tổ chức code làm hàng loạt test không liên quan cùng fail.
10. Test mock phần lớn collaborator nội bộ đến mức không còn kiểm tra được hành vi tích hợp.

Các dấu hiệu này không phải quy tắc xóa test tự động. Cần hỏi thuộc tính được kiểm tra có nằm trong hợp đồng, requirement hoặc risk nào không. Nếu thứ tự gọi là bắt buộc để bảo đảm giao dịch, bảo mật hoặc idempotency, nó có thể cần được kiểm tra ở đúng ranh giới.

## 4. Xác định ranh giới hợp đồng trước khi viết test

Trước khi sửa test, viết rõ bốn điều:

- Actor/caller nào sử dụng thành phần?
- Input và precondition nào được chấp nhận?
- Output, state change hoặc side effect nào được cam kết?
- Điều kiện lỗi, retry, timeout và compatibility nào phải được duy trì?

Ví dụ, hợp đồng của chức năng đặt hàng có thể gồm:

- Caller gửi mã sản phẩm và số lượng hợp lệ.
- Hệ thống trả về mã đơn, tổng tiền và trạng thái ban đầu.
- Tồn kho được giữ hoặc giảm theo quy tắc đã công bố.
- Nếu tồn kho không đủ, yêu cầu bị từ chối và không tạo đơn hợp lệ.
- Việc gửi thông báo có thể bất đồng bộ, nhưng event phải tuân thủ schema đã công bố.

Hợp đồng không cần nói hệ thống dùng ba class service, một repository hay một queue cụ thể, trừ khi các thành phần đó được công bố như interface mà caller phụ thuộc.

## 5. Ưu tiên kiểm tra hành vi quan sát được

Một test hướng behavior thiết lập trạng thái đầu vào, gọi interface mà caller thực sự sử dụng, sau đó quan sát kết quả có ý nghĩa.

Mẫu chung:

~~~text
Given: trạng thái ban đầu và dữ liệu xác định
When: gọi hành động qua ranh giới công khai
Then: kiểm tra kết quả, state change và side effect thuộc hợp đồng
~~~

Ví dụ Java minh họa một test service đặt hàng:

~~~java
@Test
void placesOrderWhenStockIsAvailable() {
    Catalog catalog = new InMemoryCatalog(
        new Product("P-10", 250_000, 5)
    );
    OrderStore orders = new InMemoryOrderStore();
    OrderService service = new OrderService(catalog, orders);

    OrderReceipt receipt = service.placeOrder(
        new PlaceOrderCommand("P-10", 2)
    );

    assertEquals("P-10", receipt.productId());
    assertEquals(500_000, receipt.totalAmount());
    assertEquals(OrderStatus.ACCEPTED, receipt.status());
    assertEquals(1, orders.findAll().size());
}
~~~

Test này tập trung vào kết quả mà caller quan tâm. Nó không yêu cầu OrderService phải gọi một helper cụ thể, dùng vòng lặp nào hoặc lưu qua class repository nào. In-memory adapter phù hợp nếu mục tiêu là kiểm tra logic service; một integration test riêng sẽ xác minh adapter database và mapping persistence.

## 6. State-based testing và interaction-based testing

State-based testing kiểm tra trạng thái hoặc kết quả sau hành động. Interaction-based testing kiểm tra tương tác với collaborator, thường bằng mock, spy hoặc fake.

| Cách kiểm tra | Phù hợp khi | Rủi ro nếu lạm dụng |
| --- | --- | --- |
| State-based | Hợp đồng thể hiện ở output, persisted state hoặc trạng thái nghiệp vụ | Có thể bỏ sót side effect bắt buộc nếu không quan sát |
| Interaction-based | Tương tác là hợp đồng, ví dụ gửi event, gọi payment gateway hoặc không gửi khi bị từ chối | Khóa chặt số lần gọi/thứ tự nội bộ không có ý nghĩa |
| Contract test | Hai thành phần cần thống nhất schema và semantics | Chỉ kiểm tra schema mà bỏ qua behavior |
| End-to-end | Cần xác minh luồng người dùng qua nhiều ranh giới | Chậm, khó chẩn đoán nếu dùng cho mọi chi tiết |

Không cần cấm mock hoặc verify. Hãy dùng chúng tại ranh giới có ý nghĩa. Ví dụ, việc hệ thống gửi một payment request đúng amount tới cổng thanh toán có thể là side effect thuộc hợp đồng. Nhưng việc OrderService gọi method calculateTax() đúng một lần không nhất thiết là hợp đồng.

Ví dụ interaction test có ý nghĩa:

~~~java
@Test
void requestsPaymentForAcceptedOrder() {
    PaymentGateway gateway = new RecordingPaymentGateway();
    OrderService service = serviceWithStock(3, gateway);

    service.placeOrder(new PlaceOrderCommand("P-10", 1));

    assertEquals(1, gateway.requests().size());
    assertEquals(250_000, gateway.requests().get(0).amount());
}
~~~

Ở đây request tới payment gateway là tương tác ngoài ranh giới service. Nếu implementation chuyển từ một helper sang helper khác nhưng vẫn gửi đúng một payment request với số tiền đúng, test không bị ảnh hưởng.

## 7. Mock đúng ranh giới

Mock giúp kiểm soát dependency và tạo điều kiện lỗi, nhưng mock quá sâu sẽ làm test mô phỏng lại implementation thay vì xác minh behavior.

Nên cân nhắc:

- Mock hệ thống bên ngoài hoặc adapter có chi phí, độ trễ hay trạng thái khó kiểm soát.
- Dùng fake/in-memory implementation khi cần trạng thái đơn giản và xác định.
- Dùng stub để cung cấp câu trả lời cố định khi tương tác không phải điều cần kiểm tra.
- Dùng spy chỉ khi có lý do rõ ràng; tránh spy để kiểm tra private method.
- Giữ một số integration test xác minh adapter thật hoạt động với database, broker hoặc HTTP stack.
- Không mock chính thành phần mà test cần xác minh.
- Không dùng mock expectation để tái tạo từng bước thuật toán nội bộ.

Một test service có thể dùng fake repository để xác minh state được lưu. Một test repository riêng dùng database test để xác minh mapping, transaction và constraint. Hai test ở hai tầng khác nhau, mỗi test kiểm tra một hợp đồng khác nhau.

## 8. Giảm phụ thuộc vào chi tiết triển khai trong API test

API test nên tập trung vào contract mà consumer nhìn thấy:

- HTTP method, route và status code đã cam kết.
- Field bắt buộc, kiểu dữ liệu và semantics của response.
- Validation và error representation.
- Authentication, authorization và tenant boundary.
- Idempotency, pagination, sorting hoặc filtering nếu thuộc API contract.
- Event hoặc side effect được phát ra theo quy tắc đã công bố.

Tránh khóa test vào:

- Tên controller hoặc service class.
- Cấu trúc package hoặc cách dependency injection được cấu hình.
- Thứ tự field trong JSON nếu JSON contract không yêu cầu thứ tự.
- Header ngẫu nhiên hoặc header nội bộ không được công bố.
- Câu SQL hoặc số query của ORM nếu không phải yêu cầu hiệu năng.
- Số lần gọi private collaborator.

Ví dụ, thay vì so sánh nguyên văn toàn bộ JSON khi chỉ ba field thuộc contract, hãy parse response và assert ba field đó. Nếu API cam kết không có field ngoài allowlist vì lý do bảo mật hoặc schema strict, khi đó kiểm tra field thừa là hợp lệ và cần được ghi rõ trong contract.

## 9. Giảm phụ thuộc vào chi tiết triển khai trong UI test

UI test cần mô phỏng cách người dùng tương tác và quan sát nội dung có ý nghĩa:

- Tìm điều khiển theo role, accessible name hoặc label.
- Thao tác bằng click, keyboard và form input tương tự người dùng.
- Kiểm tra nội dung, trạng thái, thông báo và điều hướng được cam kết.
- Xác minh quyền và khả năng truy cập.
- Chỉ dùng test ID ổn định khi không có locator ngữ nghĩa phù hợp.

Ví dụ Playwright:

~~~typescript
await page.getByRole("button", { name: "Place order" }).click();
await expect(page.getByRole("status")).toHaveText("Order accepted");
await expect(page.getByText("Total: 500,000")).toBeVisible();
~~~

Locator theo role và accessible name ít phụ thuộc DOM hơn selector như div:nth-child(3) hoặc class layout. Tuy vậy, nếu một test chuyên kiểm tra responsive layout hoặc component structure, việc quan sát cấu trúc có thể là mục tiêu hợp lệ. Hãy đặt test đó ở đúng tầng và nêu rõ hợp đồng giao diện mà nó bảo vệ.

Không thay mọi selector bằng test ID một cách máy móc. Test ID ổn định giúp automation, nhưng role/label thường diễn tả tốt hơn khả năng người dùng thực sự sử dụng giao diện.

## 10. Giảm phụ thuộc vào chi tiết triển khai trong database test

Database test cần kiểm tra các thuộc tính persistence thuộc hợp đồng:

- Dữ liệu được lưu và đọc lại chính xác.
- Transaction commit hoặc rollback đúng.
- Constraint và uniqueness được bảo vệ.
- Quan hệ và cascade behavior đúng theo yêu cầu.
- Migration duy trì tương thích trong cửa sổ hỗ trợ.
- Dữ liệu nhạy cảm được mã hóa hoặc che giấu nếu có cam kết.

Tránh test chỉ vì implementation hiện tại sinh ra một câu SQL cụ thể hoặc ORM gọi một bảng trung gian nhất định. Nếu schema là nội bộ và có thể đổi mà không ảnh hưởng caller, test nghiệp vụ nên đi qua repository/service interface. Nếu schema được chia sẻ giữa service hoặc được cam kết cho consumer, schema contract cần được kiểm tra trực tiếp bằng contract/schema migration tests.

Một integration test dùng database thật hoặc container test nên xác minh transaction, constraint và mapping. Test unit không cần mô phỏng chi tiết SQL để chứng minh business rule.

## 11. Giảm phụ thuộc vào chi tiết triển khai trong xử lý bất đồng bộ

Với queue, event và background job, test nên xác minh contract message và kết quả cuối cùng, không giả định worker nội bộ phải chạy đúng thứ tự thread hoặc handler.

Nên kiểm tra:

- Event được phát ra khi điều kiện nghiệp vụ thỏa mãn.
- Schema, version, key và semantics của event đúng.
- Consumer xử lý event tạo ra state mong đợi.
- Retry, duplicate delivery và idempotency đáp ứng policy.
- Dead-letter hoặc error handling hoạt động theo hợp đồng vận hành.
- Eventual consistency đạt trạng thái mong đợi trong deadline xác định.

Không dùng sleep cố định dài để chờ. Dùng polling có deadline và điều kiện rõ ràng để chờ trạng thái cuối. Không assert số lần poll hoặc số vòng lặp nội bộ.

Ví dụ:

~~~java
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertEquals(OrderStatus.CONFIRMED,
               orderStore.find(orderId).status())
       );
~~~

Nếu thứ tự event là một phần của contract, hãy kiểm tra sequence hoặc version ở ranh giới message. Nếu chỉ là thứ tự callback nội bộ, không nên biến nó thành điều kiện test.

## 12. Khi nào chi tiết kỹ thuật thực sự là hợp đồng?

Có những trường hợp cần kiểm tra một đặc tính kỹ thuật cụ thể:

- API public phải giữ tương thích ngược.
- Event schema được consumer khác sử dụng.
- Database schema được nhiều service chia sẻ.
- Transaction isolation hoặc locking bảo đảm tính đúng đắn.
- Idempotency key ngăn thao tác bị thực hiện nhiều lần.
- Rate limit, timeout hoặc latency là SLO.
- Audit log là yêu cầu pháp lý hoặc vận hành.
- Accessible role/name là một phần yêu cầu accessibility.
- File format, CLI exit code hoặc protocol được công cụ khác tiêu thụ.

Khi đó, hãy ghi rõ nguồn hợp đồng và kiểm tra ở boundary tương ứng. Không gọi một thuộc tính là “implementation detail” chỉ vì nó kỹ thuật. Tiêu chí là có consumer hoặc cam kết nào phụ thuộc vào nó hay không.

## 13. Refactor test theo từng bước

Quy trình an toàn để giảm coupling:

1. Chọn test đang thường xuyên fail sau refactor hoặc test có nhiều mock expectation.
2. Xác định requirement, contract và behavior mà test được giao bảo vệ.
3. Liệt kê setup, action, assertion và các dependency đang bị quan sát.
4. Đánh dấu assertion thuộc hợp đồng và assertion chỉ phản ánh implementation.
5. Kiểm tra có test ở tầng khác đang bảo vệ adapter hoặc protocol đó không.
6. Thay private access bằng public API hoặc boundary phù hợp.
7. Thay mock nội bộ bằng fake/stub hoặc integration test khi phù hợp.
8. Viết assertion dựa trên output, state và side effect được cam kết.
9. Giữ test failure message đủ rõ để xác định input và expected/actual.
10. Chạy test trên implementation hiện tại.
11. Thực hiện một thay đổi cấu trúc không đổi behavior hoặc dùng mutation/characterization test để kiểm tra độ nhạy.
12. Chạy regression suite liên quan và so sánh kết quả trước/sau.
13. Xóa assertion cũ chỉ sau khi assertion mới chứng minh cùng hoặc tốt hơn coverage.
14. Cập nhật test documentation và owner nếu ranh giới hợp đồng thay đổi.

Không refactor đồng thời cả production code và test design trên diện rộng nếu chưa có baseline đáng tin cậy. Thay đổi từng bước giúp xác định nguyên nhân khi test mới fail.

## 14. Characterization test khi làm việc với legacy code

Trong legacy code, hợp đồng có thể chưa được ghi thành tài liệu. Characterization test ghi lại hành vi hiện tại để nhóm hiểu hệ thống trước khi thay đổi.

Cần phân biệt hai việc:

- Ghi nhận hành vi hiện tại để tránh thay đổi ngoài ý muốn.
- Xác nhận hành vi đó có đúng với requirement và hợp đồng được mong đợi không.

Không nên biến mọi hành vi hiện tại thành hợp đồng lâu dài. Legacy system có thể chứa bug, hành vi ngẫu nhiên hoặc side effect không mong muốn. Khi tìm thấy khác biệt giữa behavior hiện tại và requirement, ghi rõ quyết định: giữ tương thích, sửa bug hoặc thay đổi contract có kiểm soát.

Characterization test nên ưu tiên output và state quan sát được. Nếu cần ghi nhận một protocol hoặc file format hiện hữu vì consumer phụ thuộc, test có thể kiểm tra cấu trúc đó trực tiếp.

## 15. Giữ test đủ nhạy sau khi giảm coupling

Một test ít phụ thuộc implementation vẫn phải có khả năng phát hiện defect. Tránh làm test quá tổng quát đến mức mọi output đều pass.

Các kỹ thuật tăng độ nhạy:

- Dùng input đại diện cho boundary và equivalence partition.
- Assert business invariant và error semantics.
- Kiểm tra side effect quan trọng qua boundary.
- Dùng negative case để xác minh hệ thống từ chối input không hợp lệ.
- Dùng mutation testing để phát hiện assertion yếu.
- Dùng contract test cho consumer/provider.
- Giữ integration test cho persistence, protocol và adapter quan trọng.
- Kiểm tra security property như authorization và tenant isolation.

Ví dụ, API test chỉ assert status 200 có thể bỏ sót response chứa sai tổng tiền. Test cần assert giá trị hoặc invariant theo contract. Nhưng nó không cần assert tên private calculator được gọi để tạo ra tổng tiền đó.

## 16. Ví dụ trước và sau khi refactor test

Test cũ phụ thuộc vào cách service nội bộ phối hợp:

~~~java
@Test
void calculatesAndStoresOrderUsingInternalCollaborators() {
    OrderService service = spy(serviceWithMocks());

    service.placeOrder(command);

    verify(service).validate(command);
    verify(service).calculateTotal(command);
    verify(repository).save(any(Order.class));
    verify(notificationHelper).send(any());
}
~~~

Test này có thể fail nếu nhóm gộp validate và calculate, đổi helper hoặc chuyển notification sang event publisher, dù hợp đồng đặt hàng vẫn được giữ.

Một test theo behavior có thể là:

~~~java
@Test
void acceptedOrderHasExpectedTotalAndCanBeRetrieved() {
    OrderService service = serviceWithInMemoryAdapters();

    OrderReceipt receipt = service.placeOrder(
        new PlaceOrderCommand("P-10", 2)
    );

    assertEquals(OrderStatus.ACCEPTED, receipt.status());
    assertEquals(500_000, receipt.totalAmount());

    Order saved = service.findOrder(receipt.orderId());
    assertEquals(receipt.orderId(), saved.id());
    assertEquals(500_000, saved.totalAmount());
}
~~~

Test mới vẫn kiểm tra hành vi đặt hàng và khả năng truy xuất đơn. Một integration test riêng có thể xác minh notification event được phát theo schema và policy. Việc tách test theo boundary giúp mỗi test có mục tiêu rõ ràng, đồng thời cho phép service thay đổi cấu trúc nội bộ.

## 17. Đánh giá chất lượng test sau refactor

Sau khi giảm coupling, đánh giá cả độ ổn định và sức mạnh kiểm tra:

| Chỉ số/quan sát | Điều cần theo dõi |
| --- | --- |
| Refactor sensitivity | Test có fail khi chỉ đổi cấu trúc nội bộ nhưng giữ behavior không? |
| Defect sensitivity | Test có fail khi tạo lỗi đại diện trong behavior không? |
| Flaky rate | Kết quả có ổn định giữa các lần chạy tương đương không? |
| Diagnostic quality | Failure có chỉ ra input, expected, actual và boundary liên quan không? |
| Runtime | Thời gian chạy có tăng đáng kể do chuyển quá nhiều test sang E2E không? |
| Mock density | Test có đang mock quá sâu hoặc phụ thuộc nhiều internal call không? |
| Contract traceability | Test có liên kết với requirement/API/event/risk mà nó bảo vệ không? |

Không nên đặt mục tiêu giảm mọi mock hoặc tăng mọi test lên end-to-end. Hãy chọn tầng rẻ nhất có thể kiểm tra hợp đồng một cách đáng tin cậy, rồi bổ sung integration/contract/E2E cho các ranh giới cần thiết.

## 18. Tích hợp vào CI/CD và bảo trì lâu dài

Để tránh test quay lại phụ thuộc implementation:

- Review test diff cùng production diff.
- Yêu cầu mô tả behavior hoặc contract mà test bảo vệ.
- Cảnh báo test sử dụng reflection/private access nếu không có lý do được ghi nhận.
- Theo dõi test fail sau refactor nhưng không có thay đổi behavior.
- Giữ test catalog liên kết test ID, owner, requirement và boundary.
- Phân biệt unit, integration, contract và E2E trong report.
- Lưu environment fingerprint và test data version để kết quả tái lập.
- Theo dõi flaky rate, retry và thời gian chẩn đoán.
- Chạy regression theo vùng ảnh hưởng và toàn bộ gate bắt buộc.
- Đưa thay đổi contract qua review/versioning phù hợp.

Khi một test fail sau refactor, người xử lý nên phân loại trước: behavior thực sự đổi, contract đổi có chủ đích, test đang khóa vào implementation, hay môi trường/test data không tương đồng. Phân loại này giúp sửa đúng lớp và tránh vô tình làm yếu assertion.

## 19. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xóa mọi interaction verification | Bỏ sót side effect thuộc hợp đồng | Giữ verify ở boundary có ý nghĩa |
| Assert quá tổng quát | Test pass dù business output sai | Assert invariant và field quan trọng |
| Mock toàn bộ dependency | Không kiểm tra được integration behavior | Bổ sung fake hoặc integration test |
| Dùng private method để test logic | Khóa test vào cấu trúc nội bộ | Test qua public behavior hoặc tách domain logic có API phù hợp |
| Assert chính xác thứ tự mọi lời gọi | Refactor an toàn cũng làm test fail | Chỉ assert order khi có ý nghĩa nghiệp vụ |
| Assert toàn bộ JSON không cần thiết | Test vỡ khi thêm field không ảnh hưởng consumer | Assert contract fields; strict schema chỉ khi được yêu cầu |
| Dùng CSS selector mong manh | UI refactor làm test fail | Ưu tiên role, label, accessible name |
| Chuyển tất cả test lên E2E | Suite chậm và khó chẩn đoán | Kiểm tra ở tầng thấp nhất phù hợp |
| Xóa test cũ trước khi test mới đủ nhạy | Mất coverage | Chạy song song và chứng minh tương đương trước khi bỏ |
| Coi behavior hiện tại luôn là contract | Khóa bug legacy thành cam kết | Đối chiếu requirement và quyết định có chủ đích |

## 20. Checklist giảm phụ thuộc vào chi tiết triển khai

- [ ] Xác định actor, input, output, state change và side effect thuộc hợp đồng.
- [ ] Mỗi test liên kết với requirement, API, event, risk hoặc hành vi cần bảo vệ.
- [ ] Không truy cập private method/field nếu không có mục tiêu kiểm tra phù hợp.
- [ ] Assertion tập trung vào kết quả quan sát được và invariant.
- [ ] Mock/fake/stub đặt tại ranh giới phù hợp.
- [ ] Interaction verification chỉ dùng cho side effect hoặc protocol có ý nghĩa.
- [ ] API test không khóa vào controller, package, SQL hoặc field không thuộc contract.
- [ ] UI test ưu tiên role, label và accessible name.
- [ ] Database test kiểm tra durability, transaction và constraint ở tầng thích hợp.
- [ ] Async test kiểm tra message contract và trạng thái cuối trong deadline.
- [ ] Chi tiết kỹ thuật được kiểm tra trực tiếp khi có consumer hoặc cam kết phụ thuộc.
- [ ] Characterization test phân biệt behavior hiện tại với behavior được mong đợi.
- [ ] Test mới vẫn phát hiện được defect đại diện và có failure message rõ.
- [ ] Regression suite được chạy sau refactor.
- [ ] Kết quả, môi trường, test data và artifact có thể truy vết.

Giảm phụ thuộc vào chi tiết triển khai là quá trình đưa test về đúng ranh giới của hợp đồng. Test cần đủ cụ thể để phát hiện hành vi sai, nhưng không nên ép implementation giữ nguyên những lựa chọn nội bộ có thể thay đổi an toàn. Khi phân biệt state và interaction, đặt test doubles ở boundary, kiểm tra API/UI/database/async theo contract và xác minh độ nhạy sau refactor, nhóm có thể cải tiến cấu trúc code mà vẫn duy trì khả năng phát hiện defect và kết quả CI có thể tái lập.
