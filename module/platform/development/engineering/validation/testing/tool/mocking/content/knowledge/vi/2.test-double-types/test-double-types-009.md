# Rủi ro khi test double không còn phản ánh hợp đồng của phụ thuộc

## 1. Test double phải giữ đúng những cam kết mà đơn vị đang dựa vào

Trong unit test Java, **test double** là đối tượng thay thế một phụ thuộc thật để test kiểm soát được dữ liệu và tình huống. Mockito có thể tạo mock, thiết lập stubbing và xác minh tương tác; một fake có thể cung cấp cài đặt đơn giản chạy trong bộ nhớ. Các kỹ thuật này giúp cô lập đơn vị đang kiểm thử, nhưng chỉ hữu ích khi hành vi được dựng lên vẫn phù hợp với **hợp đồng của phụ thuộc**.

Hợp đồng của một phụ thuộc không chỉ là chữ ký phương thức trong interface. Nó còn gồm:

- **Đầu vào hợp lệ:** giá trị nào được chấp nhận, điều kiện nào phải bị từ chối, cách xử lý `null`, số âm hoặc dữ liệu ngoài miền.
- **Kết quả:** giá trị trả về biểu thị điều gì; khi không tìm thấy dữ liệu thì trả `Optional.empty()`, trả `null`, hay báo lỗi?
- **Lỗi:** trường hợp nào trả về kết quả thất bại, trường hợp nào ném exception, và loại lỗi nào có thể được bên gọi xử lý?
- **Tác động:** thao tác có ghi dữ liệu, trừ tồn kho, phát sự kiện hoặc gửi request không?
- **Tính chất vận hành:** thứ tự, tính nguyên tử, idempotency, timeout, retry và mức nhất quán nếu chúng là một phần cam kết của cổng tích hợp.

Một mock có thể biên dịch hoàn toàn dù nó mô phỏng sai hợp đồng. Điều này nguy hiểm vì test vẫn xanh, tạo cảm giác hệ thống đã được kiểm tra trong khi test đang dựa trên một thế giới không tồn tại ở môi trường thật.

## 2. Hợp đồng bị lệch theo những cách nào?

Contract drift (sự lệch hợp đồng) thường xuất hiện khi mã sản xuất hoặc phụ thuộc thay đổi nhưng test double không được cập nhật tương ứng. Một số trường hợp phổ biến:

| Nguồn gây lệch | Test double có thể làm gì sai? | Hệ quả |
| --- | --- | --- |
| Quy tắc đầu vào thay đổi | Stub trả thành công cho mọi đối số, kể cả dữ liệu không hợp lệ. | Test bỏ sót lỗi kiểm tra dữ liệu hoặc truyền tham số sai. |
| Ngữ nghĩa kết quả thay đổi | Fake trả `null` trong khi adapter mới trả `Optional.empty()`, hoặc coi `false` tương đương với exception. | Nhánh xử lý trong test khác với nhánh chạy thật. |
| Cách báo lỗi thay đổi | Mock chỉ stub trường hợp thành công, không mô phỏng timeout, lỗi xác thực hoặc tài nguyên không tồn tại. | Test không kiểm tra cách đơn vị phục hồi hoặc truyền lỗi. |
| Tác động phụ thay đổi | Fake chỉ cập nhật một map nhưng adapter thật còn phát sự kiện hoặc ghi audit. | Test bỏ sót tác động cần thiết hoặc khẳng định sai trạng thái. |
| Đặc tính lưu trữ thay đổi | Fake không mô phỏng transaction, ràng buộc duy nhất, thứ tự kết quả hoặc đồng thời. | Test xanh dù tích hợp với database có thể lỗi. |
| Hợp đồng bị thu hẹp hoặc mở rộng | Stub cũ cho phép đầu vào rộng hơn hợp đồng mới, hoặc fake không hỗ trợ hành vi mới. | Test có thể cho kết quả dương tính giả hoặc âm tính giả. |

Có hai dạng sai lệch cần nhận diện:

- **Dương tính giả (false positive):** test pass vì mock/fake cho phép một hành vi mà phụ thuộc thật sẽ từ chối.
- **Âm tính giả (false negative):** test fail vì mock/fake đòi hỏi một chi tiết cũ, dù hành vi mới vẫn đáp ứng hợp đồng.

Không phải mọi thay đổi ở implementation đều là thay đổi hợp đồng. Một phụ thuộc có thể được tối ưu nội bộ mà không đổi cam kết bên ngoài. Test nên theo hợp đồng mà đơn vị sử dụng, không khóa vào mọi chi tiết triển khai.

## 3. Ví dụ: mock kho hàng trả lời quá dễ dãi

Giả sử ứng dụng có cổng tồn kho. Hợp đồng của cổng quy định:

1. Mã SKU phải tồn tại; SKU không tồn tại làm phát sinh `UnknownSkuException`.
2. Số lượng đặt phải lớn hơn 0; giá trị không hợp lệ làm phát sinh `IllegalArgumentException`.
3. Nếu đủ hàng, `reserve` giữ đúng số lượng và trả về `accepted = true`.
4. Nếu không đủ hàng, `reserve` trả về `accepted = false` và không giữ một phần số lượng.

Khai báo tối giản:

~~~java
record Reservation(boolean accepted, int remaining) {}

interface InventoryPort {
    Reservation reserve(String sku, int quantity);
}

class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String sku) {
        super("Không tìm thấy SKU: " + sku);
    }
}
~~~

Các ví dụ dùng `record` (Java 16 trở lên). Với phiên bản Java cũ hơn, thay `record` bằng lớp dữ liệu có constructor và accessor tương ứng.

Một service sử dụng cổng này:

~~~java
interface OrderRepository {
    void save(Order order);
}

record Order(String sku, int quantity) {}

class OrderService {
    private final InventoryPort inventory;
    private final OrderRepository orders;

    OrderService(InventoryPort inventory, OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    void placeOrder(String sku, int quantity) {
        Reservation reservation = inventory.reserve(sku, quantity);
        if (!reservation.accepted()) {
            throw new IllegalStateException("Không đủ hàng");
        }
        orders.save(new Order(sku, quantity));
    }
}
~~~

Giả sử test chỉ cần đi qua nhánh thành công và viết stub quá rộng:

~~~java
when(inventory.reserve(anyString(), anyInt()))
    .thenReturn(new Reservation(true, 10));

service.placeOrder("SKU-KHONG-TON-TAI", 1);

verify(orders).save(any(Order.class));
~~~

Test trên có thể pass dù SKU không tồn tại. `anyString()` và `anyInt()` cho phép nhiều đầu vào; mock luôn trả kết quả thành công. Phụ thuộc thật theo hợp đồng phải ném `UnknownSkuException`, nhưng test double đã xóa mất khác biệt đó. Test đang chứng minh “service lưu đơn nếu phụ thuộc báo thành công”, chứ không chứng minh phụ thuộc thật sẽ báo thành công trong tình huống này.

Một test đúng mục đích hơn sẽ mô phỏng lỗi theo hợp đồng và kiểm tra service không lưu đơn:

~~~java
when(inventory.reserve("SKU-KHONG-TON-TAI", 1))
    .thenThrow(new UnknownSkuException("SKU-KHONG-TON-TAI"));

assertThrows(UnknownSkuException.class,
    () -> service.placeOrder("SKU-KHONG-TON-TAI", 1));

verifyNoInteractions(orders);
~~~

Test này xác nhận cách `OrderService` phản ứng khi cổng tồn kho báo SKU không tồn tại. Nó vẫn chưa chứng minh adapter kết nối database hay dịch vụ kho hàng thực sự tuân thủ hợp đồng. Việc đó cần một test riêng chạy qua adapter thật.

## 4. Stubbing và matcher: kiểm soát phạm vi tình huống

Stubbing rộng không phải lúc nào cũng sai. Nếu một test chỉ quan tâm service xử lý một kết quả thành công bất kể dữ liệu cụ thể, `any()` có thể làm test ngắn gọn. Nhưng nếu đối số mang ý nghĩa nghiệp vụ, matcher rộng có thể che lỗi truyền tham số.

### Stub theo đầu vào có ý nghĩa

Khi test phụ thuộc vào một SKU và số lượng cụ thể, dùng giá trị chính xác hoặc matcher giới hạn:

~~~java
when(inventory.reserve(eq("BOOK-001"), eq(2)))
    .thenReturn(new Reservation(true, 8));

service.placeOrder("BOOK-001", 2);

verify(inventory).reserve(eq("BOOK-001"), eq(2));
~~~

Mockito yêu cầu dùng matcher cho tất cả đối số trong cùng một lời gọi nếu đã dùng matcher cho một đối số. Vì vậy, không trộn `eq("BOOK-001")` với số `2` thuần trong cùng lời gọi `when` hoặc `verify`.

### Capture tham số để kiểm tra dữ liệu đã truyền

Khi đối tượng được lưu hoặc gửi đi có nhiều thuộc tính cần kiểm tra, `ArgumentCaptor` giúp xem chính xác dữ liệu service đã chuyển cho phụ thuộc:

~~~java
ArgumentCaptor<Order> orderCaptor =
    ArgumentCaptor.forClass(Order.class);

verify(orders).save(orderCaptor.capture());

Order saved = orderCaptor.getValue();
assertEquals("BOOK-001", saved.sku());
assertEquals(2, saved.quantity());
~~~

Captor hữu ích khi cần kiểm tra nhiều thuộc tính của một đối tượng. Nếu chỉ cần khẳng định một điều kiện đơn giản, `argThat(...)` có thể ngắn gọn hơn. Đừng dùng captor chỉ để lặp lại những gì đã được xác nhận rõ qua kết quả trả về của đơn vị.

### Mô phỏng cả các kết quả và lỗi được cam kết

Nếu hợp đồng cho phép nhiều kết quả, test nên chọn những trường hợp ảnh hưởng đến quyết định của đơn vị:

~~~java
when(inventory.reserve("BOOK-001", 2))
    .thenReturn(new Reservation(false, 1));

assertThrows(IllegalStateException.class,
    () -> service.placeOrder("BOOK-001", 2));

verify(orders, never()).save(any(Order.class));
~~~

Ở đây, mock mô phỏng kết quả “không đủ hàng” theo hợp đồng. Nếu hợp đồng thực tế quy định trường hợp này ném một exception chuyên biệt thay vì trả `accepted = false`, test phải mô phỏng exception tương ứng. Không nên tự chọn cách báo lỗi chỉ vì nó tiện viết test.

## 5. Fake có thể lệch hợp đồng dù không dùng Mockito

Fake thường có logic thật ở mức đơn giản. Ví dụ, một `InMemoryInventory` dùng `Map<String, Integer>` có thể phù hợp cho unit test cần trạng thái tồn kho. Tuy nhiên, fake phải duy trì những quy tắc quan trọng giống cổng thật:

- Từ chối SKU không tồn tại.
- Từ chối số lượng không hợp lệ.
- Chỉ trừ kho khi đủ hàng.
- Không để một yêu cầu thất bại làm thay đổi tồn kho.

Một fake chỉ thực hiện `stock.put(sku, stock.get(sku) - quantity)` sẽ có thể tạo tồn kho âm hoặc lỗi null khi SKU chưa tồn tại. Nếu adapter thật từ chối những tình huống đó, fake đang mô phỏng một hợp đồng khác.

Ngay cả fake được viết cẩn thận cũng không tự động tương đương với hệ thống lưu trữ thật. `HashMap` không chứng minh được transaction, isolation, unique constraint, collation, thứ tự truy vấn, pagination hay xử lý đồng thời của database. Hãy dùng fake cho logic mà nó mô phỏng đúng; dùng integration test cho các đặc tính cần database thật.

## 6. Giữ test double đồng bộ với hợp đồng

Có thể giảm contract drift bằng một số thói quen cụ thể:

1. **Đặt hợp đồng ở ranh giới rõ ràng.** Tạo interface/port cho phần ứng dụng phụ thuộc vào database, HTTP, message broker hoặc dịch vụ bên ngoài. Ghi rõ đầu vào, kết quả, lỗi và tác động được cam kết.
2. **Cập nhật test cùng thay đổi hợp đồng.** Khi thay đổi kiểu trả về, điều kiện đầu vào, semantics của lỗi hoặc tác động phụ, tìm các stub và fake liên quan để điều chỉnh.
3. **Giữ stub hẹp khi đối số có ý nghĩa.** Dùng `eq(...)`, `argThat(...)` hoặc `ArgumentCaptor` để phát hiện truyền sai dữ liệu. Chỉ dùng matcher rộng khi mọi giá trị khớp đều hợp lệ cho mục đích test.
4. **Dùng strict stubbing của Mockito.** `MockitoExtension` với JUnit 5 mặc định kiểm tra các stub không được sử dụng và một số trường hợp stubbing không khớp. Điều này giúp phát hiện stub cũ hoặc sai đối số, nhưng không chứng minh mock tuân thủ toàn bộ hợp đồng.
5. **Không che cảnh báo bằng `lenient()` tùy tiện.** Chỉ dùng lenient khi có lý do cụ thể, chẳng hạn stub dùng chung có chủ đích cho một số test. Nếu nhiều stub không được dùng, xem lại fixture và phạm vi setup.
6. **Viết contract test cho fake và adapter.** Chạy cùng bộ hành vi cốt lõi trên fake trong bộ nhớ và adapter thật (ví dụ adapter database chạy với database kiểm thử). Khi hợp đồng đổi, một bộ test chung giúp phát hiện nơi chưa cập nhật.
7. **Bổ sung integration test cho đặc tính môi trường thật.** Dùng database, HTTP client hoặc broker thật trong môi trường thử nghiệm khi cần xác minh mapping, giao thức, transaction, timeout hay cấu hình.

## 7. Contract test: kiểm tra nhiều cách triển khai theo cùng cam kết

Với một cổng có nhiều cách triển khai, có thể viết bộ test hợp đồng dùng lại. Ví dụ, `InventoryPort` có implementation trong bộ nhớ và implementation kết nối database. Mỗi implementation cung cấp một cổng đã được chuẩn bị với SKU `BOOK-001` có ba đơn vị hàng.

~~~java
abstract class InventoryPortContractTest {
    protected abstract InventoryPort createWithThreeBooks();

    @Test
    void rejectsNonPositiveQuantity() {
        InventoryPort port = createWithThreeBooks();

        assertThrows(IllegalArgumentException.class,
            () -> port.reserve("BOOK-001", 0));
    }

    @Test
    void reportsUnknownSku() {
        InventoryPort port = createWithThreeBooks();

        assertThrows(UnknownSkuException.class,
            () -> port.reserve("UNKNOWN", 1));
    }

    @Test
    void insufficientStockDoesNotPartiallyReserve() {
        InventoryPort port = createWithThreeBooks();

        Reservation tooMany = port.reserve("BOOK-001", 4);
        assertFalse(tooMany.accepted());

        Reservation allAvailable = port.reserve("BOOK-001", 3);
        assertTrue(allAvailable.accepted());
    }
}
~~~

Các lớp test cụ thể kế thừa bộ test này và cài đặt hai factory bằng fake hoặc adapter thật. Với adapter database, factory phải tạo dữ liệu thử nghiệm trong database và dọn dẹp giữa các test bằng transaction hoặc cơ chế fixture phù hợp. JUnit Jupiter hỗ trợ các phương thức `@Test` kế thừa từ lớp cha trừu tượng.

Ví dụ trên kiểm tra ba phần của hợp đồng: đầu vào không hợp lệ, SKU không tồn tại và thao tác thất bại không làm mất số lượng có thể đặt. Nếu hệ thống cần đảm bảo tính nguyên tử khi nhiều yêu cầu đồng thời, phải bổ sung test cạnh tranh trên adapter và database thật; fake tuần tự trong bộ nhớ không đủ bằng chứng cho thuộc tính đó.

Contract test không thay thế unit test. Unit test dùng mock để kiểm tra một đơn vị phản ứng đúng với các kết quả phụ thuộc được kiểm soát. Contract test kiểm tra từng implementation của cổng có giữ các cam kết đã công bố hay không. Integration test kiểm tra các thành phần thật kết nối và vận hành đúng tại ranh giới tích hợp.

## 8. Đừng để kiểm chứng tương tác biến thành khóa chặt implementation

Khi phát hiện contract drift, phản xạ thêm nhiều `verify(...)` có thể khiến test khó bảo trì. Chỉ xác minh tương tác mang ý nghĩa trong hợp đồng:

- Nên xác nhận service gọi `reserve` với đúng SKU và số lượng vì đây là dữ liệu quyết định việc giữ hàng.
- Nên xác nhận không lưu đơn khi cổng báo không đủ hàng vì đây là tác động nghiệp vụ quan trọng.
- Không nhất thiết xác nhận số lần gọi một helper nội bộ, thứ tự gọi các phương thức không thuộc hợp đồng hoặc mọi lời gọi getter.

`verifyNoMoreInteractions(...)` và kiểm tra thứ tự bằng `InOrder` chỉ nên dùng khi không có tương tác thừa hoặc thứ tự thực sự là một cam kết. Nếu dùng chúng cho mọi mock, refactor nội bộ có thể làm test hỏng dù hành vi bên ngoài không đổi.

Với spy, cần nhớ các phương thức thật vẫn có thể chạy. Spy một adapter hoặc đối tượng có trạng thái có thể vô tình gọi database, mạng hoặc thay đổi dữ liệu thật. Nếu phải stub spy, cân nhắc `doReturn(...).when(spy)...` hoặc `doThrow(...).when(spy)...` để tránh gọi phương thức thật ngay trong lúc thiết lập stub; nhưng trước hết hãy xem liệu có thể tách phụ thuộc qua interface rõ ràng hơn không.

## 9. Checklist khi sửa test double sau một thay đổi

Khi phụ thuộc thay đổi, hãy rà soát theo thứ tự:

1. **Chữ ký:** tên phương thức, kiểu tham số, kiểu trả về và generic có thay đổi không?
2. **Ngữ nghĩa:** `null`, empty, `false`, exception hoặc kết quả một phần hiện có ý nghĩa gì?
3. **Điều kiện:** dữ liệu biên, số âm, SKU lạ, giá trị trùng hoặc request lặp được xử lý ra sao?
4. **Tác động:** thành công và thất bại có ghi dữ liệu, phát sự kiện hoặc gọi dịch vụ ngoài không?
5. **Tính chất vận hành:** transaction, idempotency, thứ tự, timeout và retry có thuộc hợp đồng không?
6. **Bằng chứng:** unit test nào cần stub lại, fake nào cần cập nhật, contract test nào cần bổ sung và integration test nào phải chạy?

Một test double tốt không cần mô phỏng toàn bộ hệ thống thật. Nó cần mô phỏng **đúng phần hợp đồng mà đơn vị đang dựa vào**, đồng thời làm rõ những giả định mà unit test chưa thể chứng minh. Khi hợp đồng thay đổi, cập nhật test double và kiểm tra adapter tương ứng để test xanh tiếp tục mang ý nghĩa thực tế.
