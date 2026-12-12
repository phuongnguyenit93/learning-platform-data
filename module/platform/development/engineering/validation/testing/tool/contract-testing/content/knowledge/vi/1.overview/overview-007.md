# Phân biệt hợp đồng tích hợp với Design by Contract trong lập trình

Trong phát triển phần mềm, từ *contract* có thể chỉ những loại cam kết khác nhau. Hai khái niệm thường bị nhầm lẫn là **hợp đồng tích hợp (integration contract)** giữa các dịch vụ và **Design by Contract (DbC)** bên trong chương trình. Cả hai đều mô tả điều kiện mà một bên phải tuân thủ, nhưng chúng nằm ở những ranh giới khác nhau và giải quyết những rủi ro khác nhau.

Trong kiểm thử hợp đồng bằng Java/Spring, hợp đồng tích hợp giúp xác minh rằng consumer và provider vẫn giao tiếp đúng như đã thỏa thuận khi mỗi dịch vụ được phát triển hoặc triển khai độc lập. DbC giúp xác định điều kiện đầu vào, kết quả đầu ra và trạng thái hợp lệ của phương thức hoặc đối tượng. Một hệ thống có thể cần cả hai lớp bảo vệ.

## 1. Hợp đồng tích hợp là cam kết giữa các thành phần độc lập

Hợp đồng tích hợp mô tả cách một thành phần sử dụng một thành phần khác qua ranh giới giao tiếp. Hai vai trò phổ biến là:

- **Consumer**: dịch vụ hoặc ứng dụng gửi yêu cầu và phụ thuộc vào kết quả, chẳng hạn `web-checkout` gọi `order-service`.
- **Provider**: dịch vụ cung cấp API hoặc thông điệp mà consumer sử dụng, chẳng hạn `order-service` nhận yêu cầu tạo đơn hàng.

Hợp đồng ghi lại những điều consumer thực sự cần ở provider. Với REST API, nội dung thường gồm HTTP method, đường dẫn, header, cấu trúc request, mã trạng thái, header và cấu trúc response. Với giao tiếp bất đồng bộ, hợp đồng có thể mô tả tên message, cấu trúc payload và các thuộc tính mà bên nhận dựa vào.

Ví dụ, checkout cần tạo đơn hàng bằng yêu cầu:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "C-123",
  "total": 125.50
}
```

Và cần nhận phản hồi:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "CREATED"
}
```

Đây là ví dụ rút gọn về nội dung tương tác, không phải định dạng tệp Pact. Điểm quan trọng là checkout phụ thuộc vào `201`, `orderId` và `status`. Nếu provider đổi tên `orderId` thành `id`, hoặc đổi `CREATED` thành một giá trị mà consumer không xử lý, việc tích hợp có thể hỏng dù từng dịch vụ vẫn chạy độc lập.

### Kiểm thử hợp đồng consumer-driven với Pact

Với consumer-driven contract testing, consumer xác định các tương tác mà nó cần và kiểm tra mã consumer bằng một provider giả lập. Công cụ tạo một hợp đồng từ những tương tác đó. Provider sau đó chạy xác minh hợp đồng trên chính ứng dụng provider để chứng minh rằng triển khai hiện tại đáp ứng các kỳ vọng đã công bố.

Luồng điển hình khi dùng Pact và Pact Broker:

1. **Consumer viết test tương tác.** Test mô tả request mà consumer gửi và response mà consumer mong đợi. Provider giả lập trả response theo tương tác để consumer test có thể chạy độc lập.
2. **Tạo và công bố Pact.** Kết quả hợp đồng được gắn với phiên bản consumer rồi publish lên Pact Broker. Hợp đồng có thể được lưu cùng thông tin nhánh hoặc môi trường theo quy ước của nhóm.
3. **Provider xác minh hợp đồng.** Pipeline của provider lấy các hợp đồng liên quan từ Broker, chuẩn bị trạng thái dữ liệu cần thiết cho từng tương tác, rồi gửi request đến ứng dụng provider đang chạy để so sánh response thực tế với kỳ vọng.
4. **Công bố kết quả xác minh.** Provider gửi kết quả cùng phiên bản provider lên Broker. Broker lưu quan hệ giữa phiên bản consumer, phiên bản provider và kết quả xác minh.
5. **Kiểm tra khả năng triển khai.** Trước khi triển khai, pipeline có thể dùng thông tin tương thích trên Broker, chẳng hạn qua `can-i-deploy`, để kiểm tra các phiên bản dự kiến triển khai đã được xác minh với nhau hay chưa.

Pact Broker là nơi quản lý và chia sẻ hợp đồng, phiên bản cùng kết quả xác minh. Broker không đứng giữa các request ở thời gian chạy và không tự sửa lỗi tương thích; nó cung cấp dữ liệu để pipeline đưa ra quyết định triển khai.

Ở phía provider, một test Pact JVM với JUnit 5 thường có cấu trúc như sau. Đây là bộ khung minh họa; dự án cần cấu hình địa chỉ ứng dụng, thông tin truy cập Broker và trạng thái dữ liệu phù hợp:

```java
@Provider("order-service")
@PactBroker
class OrderProviderContractTest {

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("customer C-123 is eligible")
    void prepareEligibleCustomer() {
        // Tạo hoặc nạp dữ liệu khách hàng phục vụ tương tác.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`@State` chuẩn bị trạng thái mà tương tác yêu cầu, ví dụ khách hàng tồn tại và đủ điều kiện đặt hàng. Mỗi tương tác được xác minh trên provider đang chạy. Trong dự án thực tế, phần chuẩn bị trạng thái phải tạo dữ liệu ổn định, có thể lặp lại và được dọn dẹp khi cần; không nên phụ thuộc vào dữ liệu ngẫu nhiên hoặc môi trường dùng chung không kiểm soát.

### Spring Cloud Contract

Spring Cloud Contract cũng hỗ trợ kiểm thử hợp đồng giữa các dịch vụ Spring, nhưng cách tổ chức thường bắt đầu từ các định nghĩa hợp đồng do phía provider quản lý. Từ định nghĩa đó, công cụ có thể sinh test để xác minh provider và sinh stub để consumer dùng trong test của mình.

Một quy trình phổ biến là:

- Nhóm provider định nghĩa request và response được hỗ trợ trong contract DSL.
- Build của provider sinh test xác minh ứng dụng thực hiện đúng định nghĩa đó.
- Build xuất bản stub tương ứng để consumer có thể kiểm thử tích hợp mà không cần khởi động provider thật.
- Khi hợp đồng thay đổi, provider và consumer cập nhật test, stub và phiên bản phụ thuộc theo quy trình phát hành.

Pact thường được dùng theo hướng consumer công bố những tương tác mình cần, sau đó provider xác minh các hợp đồng đó qua Broker. Spring Cloud Contract thường được dùng theo hướng provider quản lý định nghĩa hợp đồng và cung cấp test cùng stub được sinh ra. Cả hai đều nhằm phát hiện sai lệch tại ranh giới tích hợp; lựa chọn phụ thuộc vào cách nhóm sở hữu hợp đồng, hệ sinh thái và quy trình build hiện có.

## 2. Design by Contract mô tả cam kết bên trong chương trình

**Design by Contract** là cách thiết kế phương thức và kiểu dữ liệu bằng cách nêu rõ điều kiện mà bên gọi phải đáp ứng, điều mà phương thức cam kết sau khi chạy và những điều luôn phải đúng đối với đối tượng.

DbC thường được trình bày qua ba thành phần:

| Thành phần | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Preconditions (điều kiện tiên quyết) | Điều kiện caller phải thỏa mãn trước khi gọi | Đầu vào nào được phép? |
| Postconditions (điều kiện hậu nghiệm) | Kết quả callee cam kết sau khi thực hiện thành công | Sau lời gọi, điều gì phải đúng? |
| Invariants (bất biến) | Điều kiện phải luôn đúng ở những trạng thái quan sát được của đối tượng | Đối tượng có luôn ở trạng thái hợp lệ không? |

Ví dụ, một phương thức tạo đơn hàng có thể quy định:

- Preconditions: mã khách hàng không rỗng; tổng tiền phải khác `null` và lớn hơn 0.
- Postconditions: phương thức trả về đơn hàng đã có mã định danh và trạng thái ban đầu là `PENDING`.
- Invariant: tổng tiền của đơn hàng luôn dương; đơn hàng đã hủy không thể chuyển thẳng sang trạng thái đã giao.

Trong Java, nhóm phát triển có thể diễn đạt các điều kiện bằng kiểm tra đầu vào, ngoại lệ, kiểm tra trạng thái trong domain object, annotation validation hoặc công cụ chuyên dụng. Ví dụ đơn giản:

```java
public Order createOrder(String customerId, BigDecimal total) {
    // Preconditions: caller phải cung cấp dữ liệu hợp lệ.
    Objects.requireNonNull(customerId, "customerId");
    Objects.requireNonNull(total, "total");

    if (customerId.isBlank()) {
        throw new IllegalArgumentException("customerId must not be blank");
    }
    if (total.signum() <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }

    Order order = repository.save(new Order(customerId, total));

    // Postcondition: kết quả lưu thành công phải có định danh.
    if (order.getId() == null) {
        throw new IllegalStateException("saved order must have an id");
    }
    return order;
}
```

Đối tượng `Order` cũng có thể bảo vệ invariant trong constructor hoặc các thao tác thay đổi trạng thái. Khi đó mọi đường tạo và cập nhật đối tượng đều phải duy trì các quy tắc miền nghiệp vụ, thay vì chỉ dựa vào một controller cụ thể.

Ví dụ dùng `Objects.requireNonNull` và ngoại lệ tường minh phù hợp với kiểm tra đầu vào ở runtime. Từ khóa `assert` của Java có thể hữu ích cho các giả định nội bộ khi phát triển, nhưng assertion thường bị tắt nếu JVM không bật `-ea`; vì vậy không nên dùng `assert` làm cơ chế duy nhất để kiểm tra dữ liệu request hoặc bảo vệ API công khai.

## 3. Hai loại hợp đồng khác nhau ở đâu?

| Tiêu chí | Hợp đồng tích hợp | Design by Contract |
|---|---|---|
| Ranh giới | Giữa các dịch vụ hoặc thành phần giao tiếp qua API/message | Giữa caller và callee, hoặc giữa các trạng thái của một đối tượng |
| Các bên liên quan | Consumer và provider, thường do nhóm khác nhau sở hữu | Mã gọi phương thức và mã thực thi phương thức; thường nằm trong cùng ứng dụng hoặc thư viện |
| Nội dung | Request, response, message, schema, status, header và các quy tắc tương tác | Preconditions, postconditions và invariants |
| Mục tiêu | Phát hiện thay đổi làm hỏng khả năng giao tiếp giữa các thành phần | Ngăn phương thức được gọi sai và giữ đối tượng ở trạng thái hợp lệ |
| Cách kiểm chứng | Consumer test, provider verification, Pact Broker, Spring Cloud Contract và stub | Kiểm tra đầu vào/đầu ra, validation, assertion phù hợp, unit test và kiểm tra domain model |
| Lỗi thường phát hiện | Provider đổi field hoặc status mà consumer đang sử dụng; request không còn được chấp nhận | Caller truyền dữ liệu sai; phương thức không giữ cam kết; đối tượng vi phạm invariant |
| Kết quả | Bằng chứng về tính tương thích của các phiên bản dịch vụ tại ranh giới giao tiếp | Quy tắc rõ ràng về cách sử dụng phương thức và trạng thái hợp lệ của chương trình |

Điểm phân biệt cốt lõi là **phạm vi của cam kết**. Hợp đồng tích hợp trả lời: “Dịch vụ này có giao tiếp với dịch vụ kia theo cách consumer cần không?”. DbC trả lời: “Lời gọi phương thức này có hợp lệ không, và phương thức phải bảo đảm điều gì khi hoàn tất?”.

## 4. Một nghiệp vụ có thể cần cả hai

Xét luồng checkout gọi `order-service` để tạo đơn hàng. Có thể đặt hai lớp hợp đồng ở hai ranh giới:

**Ở bên trong `order-service`, dùng DbC:**

- Phương thức `createOrder` từ chối `customerId` rỗng và `total` không dương.
- Domain object bảo đảm tổng tiền hợp lệ và các chuyển đổi trạng thái tuân theo quy tắc nghiệp vụ.
- Unit test kiểm tra các điều kiện đầu vào, kết quả và invariant.

**Ở ranh giới giữa checkout và `order-service`, dùng hợp đồng tích hợp:**

- Consumer test xác minh checkout gửi đúng `POST /orders` với payload mà provider chấp nhận.
- Hợp đồng xác định response mà checkout cần, ví dụ mã `201` cùng các trường `orderId` và `status`.
- Provider verification xác minh ứng dụng Spring đang chạy trả về response tương thích với hợp đồng đã publish.
- Pipeline tra cứu kết quả trên Pact Broker hoặc dùng stub được sinh từ Spring Cloud Contract để kiểm tra tương thích trong quá trình build và triển khai.

Giả sử một lập trình viên đổi tên trường response từ `orderId` thành `id`. Unit test của `order-service` vẫn có thể thành công, và các invariant của `Order` vẫn được giữ. Tuy nhiên, provider verification sẽ phát hiện response không còn khớp hợp đồng mà checkout đã công bố. Ngược lại, nếu API vẫn trả đúng JSON nhưng một nhánh nội bộ cho phép tạo đơn với tổng tiền bằng 0, hợp đồng tích hợp có thể vẫn qua; kiểm tra DbC và unit test cần phát hiện lỗi nghiệp vụ đó.

Vì vậy, hai cách tiếp cận bổ sung cho nhau. Hợp đồng tích hợp không thay thế validation và quy tắc miền nghiệp vụ. DbC cũng không chứng minh rằng JSON được serialize đúng, HTTP status đúng hoặc một phiên bản consumer tương thích với provider đang triển khai.

## 5. Quản lý hợp đồng tích hợp để tránh sai lệch phiên bản

Kiểm thử hợp đồng chỉ hữu ích khi kết quả gắn với đúng phiên bản phần mềm. Khi áp dụng Pact Broker hoặc Spring Cloud Contract trong CI/CD, cần chú ý một số nguyên tắc:

1. **Phiên bản hóa hợp đồng cùng mã nguồn.** Gắn Pact với phiên bản consumer cụ thể; ghi nhận phiên bản provider đã chạy xác minh. Tránh ghi đè một hợp đồng đã công bố bằng nội dung không thể truy nguyên.
2. **Chỉ mô tả điều consumer thực sự phụ thuộc.** Nếu consumer không dùng một trường response, không nên buộc provider giữ nguyên mọi chi tiết nội bộ không cần thiết. Với giá trị biến đổi như mã định danh, thời gian hoặc số tiền, dùng matcher phù hợp thay vì cố định một giá trị mẫu nếu hành vi cho phép.
3. **Chuẩn bị provider state có thể lặp lại.** Mỗi tương tác phải có dữ liệu đầu vào xác định và độc lập. Test không nên phụ thuộc thứ tự chạy hoặc dữ liệu còn sót lại từ lần trước.
4. **Kiểm tra cả trường hợp lỗi quan trọng.** Ngoài luồng thành công, cân nhắc các response như dữ liệu không hợp lệ, không tìm thấy tài nguyên hoặc không đủ quyền nếu consumer có xử lý những trường hợp đó.
5. **Dùng kết quả tương thích trong pipeline.** Chạy consumer test khi thay đổi consumer, provider verification khi thay đổi provider và kiểm tra khả năng triển khai dựa trên các phiên bản sẽ thực sự được đưa lên môi trường.
6. **Thay đổi API theo hướng tương thích khi có thể.** Có thể thêm trường tùy chọn trước, cập nhật consumer, theo dõi phiên bản đã xác minh rồi mới loại bỏ trường cũ. Với thay đổi phá vỡ tương thích, cần có kế hoạch phối hợp phát hành hoặc duy trì phiên bản API song song.

Hợp đồng không thể bao phủ mọi khía cạnh của hệ thống. Contract test tập trung vào các tương tác đã mô tả; nó không tự chứng minh hiệu năng, bảo mật, khả năng chịu tải, tính đúng đắn của mọi quy tắc nghiệp vụ hay toàn bộ hành trình người dùng. Các lớp test và kiểm soát khác vẫn cần thiết.

## 6. Khi nào nên dùng khái niệm nào?

- Nếu cần quy định một phương thức nhận đầu vào nào, trả về kết quả gì và đối tượng phải giữ trạng thái nào, hãy mô hình hóa bằng **Design by Contract**.
- Nếu cần xác minh hai dịch vụ triển khai độc lập vẫn hiểu request, response hoặc message của nhau, hãy dùng **hợp đồng tích hợp** và contract testing.
- Nếu một quy tắc miền nghiệp vụ vừa ảnh hưởng đến cách phương thức hoạt động vừa được biểu diễn qua API, hãy kiểm tra ở cả hai ranh giới: DbC bảo vệ logic nội bộ, contract test bảo vệ giao tiếp bên ngoài.

Không nên xem tài liệu OpenAPI, JSON Schema hay một DTO Java là bằng chứng đầy đủ rằng hai dịch vụ tương thích. Chúng có thể mô tả cấu trúc hoặc hình dạng API, trong khi contract test xác minh các tương tác cụ thể trên triển khai thực tế. Tương tự, việc một phương thức có precondition rõ ràng không tự động tạo ra hợp đồng Pact hay xác minh provider.

Khi phân tích một lỗi tích hợp, hãy xác định nơi cam kết bị vi phạm trước: dữ liệu hoặc trạng thái nội bộ của phương thức sai thì xem lại DbC và domain test; request/response giữa hai dịch vụ sai thì xem lại hợp đồng tích hợp, provider verification và kết quả phiên bản trên Broker. Cách phân định này giúp chọn đúng loại test và đặt kiểm tra ở nơi có thể phát hiện lỗi sớm nhất.
