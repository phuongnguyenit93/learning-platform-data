# Fake: phiên bản đơn giản có hành vi hoạt động thực sự

Trong mô-đun **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập phụ thuộc khi viết unit test Java; đồng thời phân biệt stub, fake, mock, spy, biết khi nào cần `verify` hoặc `ArgumentCaptor` và tránh làm test dễ vỡ khi refactor. Bài này thuộc chương **Các loại test double**, tập trung vào **Fake**: một phiên bản rút gọn của phụ thuộc nhưng **thực sự thực hiện hành vi đã cam kết**.

## 1. Fake là gì?

**Fake** là một implementation có thể chạy được của cùng interface/contract với phụ thuộc thật, nhưng sử dụng cơ chế đơn giản hơn để phù hợp với kiểm thử. Ví dụ:

- Trong production, `CartRepository` đọc và ghi vào PostgreSQL; trong unit test, `InMemoryCartRepository` đọc và ghi vào `HashMap`.
- Trong production, một hệ thống quản lý tệp dùng object storage; fake có thể lưu nội dung tệp vào một `Map<String, byte[]>`.
- Trong production, dịch vụ lịch hẹn trao đổi với hệ thống đặt lịch ngoài; fake có thể quản lý các khung giờ còn trống trong bộ nhớ theo cùng quy tắc nghiệp vụ đã được định nghĩa.

Điểm quyết định không nằm ở việc dùng bộ nhớ, mà ở **hành vi có thật**: gọi `save` rồi `findById` phải quan sát được dữ liệu đã lưu; cập nhật dữ liệu phải phản ánh trong lần đọc sau. Fake có thể có trạng thái, kiểm tra điều kiện và xử lý các thao tác liên tiếp mà không cần cấu hình trước kết quả cho từng lời gọi.

Fake vẫn là *test double*: nó thay thế một phụ thuộc ở ranh giới của đối tượng đang kiểm thử (*system under test* — SUT), chứ không thay thế bản thân logic cần kiểm thử.

### Fake khác các test double còn lại thế nào?

| Loại | Cách hoạt động thường gặp | Chọn khi |
| --- | --- | --- |
| **Dummy** | Được truyền vào cho đủ tham số, không được SUT sử dụng. | Một nhánh kiểm thử không cần phụ thuộc đó. |
| **Stub** | Trả dữ liệu định trước theo lời gọi, ví dụ `when(...).thenReturn(...)`. | Test chỉ cần vài câu trả lời cố định. |
| **Fake** | Thực thi phiên bản đơn giản của contract, thường có trạng thái. | Test cần chuỗi thao tác có ý nghĩa như lưu → đọc → cập nhật. |
| **Mock** | Cho phép thiết lập câu trả lời và quan sát tương tác; Mockito hỗ trợ `verify`. | Chính việc gọi một cộng tác viên là hành vi cần xác nhận. |
| **Spy** | Bao quanh một đối tượng thật để theo dõi hoặc thay đổi một phần hành vi. | Cần quan sát/chặn một phần trên implementation đang chạy, có cân nhắc tác dụng phụ. |

Các tên này nói về **vai trò trong test**, không nhất thiết nói về thư viện: một đối tượng Mockito có thể đồng thời được stub và verify; còn fake thường là lớp Java viết thủ công, không cần Mockito.

## 2. Ví dụ đầy đủ: fake repository cho giỏ hàng

Giả sử yêu cầu nghiệp vụ là: thêm sản phẩm vào giỏ hàng, có thể thêm nhiều lần, và những lần đọc sau phải thấy các sản phẩm đã thêm. `CartService` chỉ phụ thuộc vào contract `CartRepository`; nó không cần biết dữ liệu được giữ ở PostgreSQL hay trong bộ nhớ.

```mermaid
flowchart TD
    T["JUnit test"] --> S["CartService (SUT)"]
    S --> I["CartRepository (interface)"]
    I -. "trong unit test" .-> F["InMemoryCartRepository (Fake)"]
    I -. "trong production" .-> P["Repository dùng cơ sở dữ liệu"]
```

Ví dụ dưới đây dùng **Java 17+** (record) và **JUnit Jupiter 5**. Mã được gom trong một file để dễ chạy thử; trong dự án thực tế, interface và service nằm ở `src/main/java`, còn fake và test nằm ở `src/test/java`.

```java
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CartServiceFakeTest {

    record Cart(String id, List<String> products) {
        Cart {
            // Lưu một bản bất biến để không làm thay đổi dữ liệu từ bên ngoài.
            products = List.copyOf(products);
        }
    }

    // Contract dùng chung cho production repository và fake.
    interface CartRepository {
        Optional<Cart> findById(String id);
        void save(Cart cart);
    }

    // Fake: thực sự lưu và truy xuất trạng thái, không trả kết quả cố định.
    static final class InMemoryCartRepository implements CartRepository {
        private final Map<String, Cart> carts = new HashMap<>();

        @Override
        public Optional<Cart> findById(String id) {
            return Optional.ofNullable(carts.get(id));
        }

        @Override
        public void save(Cart cart) {
            carts.put(cart.id(), cart);
        }
    }

    // Đối tượng cần kiểm thử.
    static final class CartService {
        private final CartRepository repository;

        CartService(CartRepository repository) {
            this.repository = repository;
        }

        void addProduct(String cartId, String productId) {
            if (productId == null || productId.isBlank()) {
                throw new IllegalArgumentException("productId must not be blank");
            }

            Cart current = repository.findById(cartId)
                    .orElseGet(() -> new Cart(cartId, List.of()));

            List<String> updated = new ArrayList<>(current.products());
            updated.add(productId);
            repository.save(new Cart(cartId, updated));
        }

        List<String> productsIn(String cartId) {
            return repository.findById(cartId)
                    .map(Cart::products)
                    .orElse(List.of());
        }
    }

    @Test
    void addingTwicePreservesTheFirstWrite() {
        var fake = new InMemoryCartRepository();
        var service = new CartService(fake);

        service.addProduct("cart-1", "book");
        service.addProduct("cart-1", "pen");

        assertEquals(List.of("book", "pen"), service.productsIn("cart-1"));
    }

    @Test
    void eachCartHasItsOwnState() {
        var service = new CartService(new InMemoryCartRepository());

        service.addProduct("cart-1", "book");
        service.addProduct("cart-2", "pen");

        assertEquals(List.of("book"), service.productsIn("cart-1"));
        assertEquals(List.of("pen"), service.productsIn("cart-2"));
    }

    @Test
    void invalidInputDoesNotChangeStoredCart() {
        var service = new CartService(new InMemoryCartRepository());
        service.addProduct("cart-1", "book");

        assertThrows(IllegalArgumentException.class,
                () -> service.addProduct("cart-1", " "));

        assertEquals(List.of("book"), service.productsIn("cart-1"));
    }
}
```

**Điều cần quan sát:**

1. `CartService` nhận một `CartRepository` qua constructor (*dependency injection*), nên có thể đổi implementation mà không sửa mã service.
2. Fake lưu `Cart` dưới khóa `id`; lần gọi `findById` tiếp theo trả về đúng giá trị vừa được `save`. Đây là hành vi thật của fake, không phải kết quả được lập trình sẵn cho một lời gọi.
3. Test đầu gọi `addProduct` hai lần. Lần thứ hai phải đọc được kết quả của lần thứ nhất; nếu fake chỉ trả giỏ hàng trống cố định, test sẽ phát hiện lỗi.
4. Mỗi test tạo một fake mới. Trạng thái của test trước không lọt sang test sau. `List.copyOf` giúp tránh sửa lén dữ liệu thông qua reference của danh sách sản phẩm.
5. Các assertion kiểm tra **kết quả nhìn thấy được của service**. Test không phụ thuộc vào việc service gọi `findById` bao nhiêu lần, nên ít bị ảnh hưởng khi refactor cách hiện thực.

Đây là unit test của `CartService` vì database được thay bằng fake; nó **không chứng minh** SQL, schema, transaction hoặc cấu hình kết nối production hoạt động đúng.

## 3. So sánh với stubbing và verify trong Mockito

Nếu test chỉ kiểm tra rằng một thao tác tạo mới gọi `save` với dữ liệu đúng, một Mockito mock có thể đủ. Trong ví dụ sau, hai dòng `import` đặt ở đầu file, những dòng còn lại đặt **bên trong phương thức test**; `CartRepository` và `CartService` được lấy từ phần trước:

```java
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.argThat;

// Bên trong @Test:
CartRepository repository = mock(CartRepository.class);
when(repository.findById("cart-1")).thenReturn(Optional.empty());

CartService service = new CartService(repository);
service.addProduct("cart-1", "book");

verify(repository).save(argThat(cart ->
        cart.id().equals("cart-1")
                && cart.products().equals(List.of("book"))
));
```

Ở đây `when(...).thenReturn(...)` tạo **stubbed response**, còn `verify(...)` kiểm tra **tương tác**. Mockito không tự làm cho `save` ghi dữ liệu thật vào `findById`. Nếu gọi `addProduct` lần thứ hai mà vẫn trả `Optional.empty()`, logic service sẽ tưởng giỏ hàng chưa tồn tại. Để mô phỏng chuỗi lưu rồi đọc, ta phải khai báo nhiều câu trả lời hoặc tự viết `Answer` có trạng thái; khi đó fake thường dễ hiểu hơn.

`ArgumentCaptor<Cart>` cũng có thể lấy đối số của `save` để assertion, nhưng chỉ nên dùng khi nội dung lời gọi chính là yêu cầu quan trọng. Với ví dụ giỏ hàng, xác nhận `productsIn("cart-1")` trả về đúng danh sách sẽ thể hiện hành vi nghiệp vụ rõ hơn và bớt phụ thuộc vào cách service tổ chức lời gọi nội bộ.

**Quy tắc chọn nhanh:** test theo *trạng thái/kết quả* sau một chuỗi thao tác thì cân nhắc fake; test theo *tương tác bắt buộc* (ví dụ phải gửi đúng một sự kiện sang cổng thông báo) thì cân nhắc mock/`verify`; chỉ cần một giá trị trả về thì dùng stub.

## 4. Thiết kế Fake đúng contract

Fake nhỏ gọn vẫn phải **trung thành với những phần contract mà unit test dựa vào**.

| Khía cạnh | Fake trong ví dụ | Cần kiểm tra với implementation thật |
| --- | --- | --- |
| Không tìm thấy ID | `Optional.empty()` | Repository thật cũng dùng cùng quy ước. |
| Lưu rồi đọc | `save` làm thay đổi kết quả `findById`. | Dữ liệu thật có thể được ghi và đọc theo cùng contract. |
| Lưu lại cùng ID | `Map.put` thay giá trị cũ. | Cách xử lý update/upsert phải tương ứng. |
| Tách trạng thái | Mỗi instance có một `Map` riêng. | Không được giả định database production luôn cô lập theo cách này. |
| Sao chép dữ liệu | `Cart` chứa danh sách bất biến. | Contract về đối tượng trả về/mutable state phải nhất quán. |

Một fake dễ gây **dương tính giả** nếu nó đơn giản hóa sai contract. Chẳng hạn, fake bỏ qua ràng buộc unique trong khi database thật từ chối email trùng; test sẽ xanh nhưng luồng production có thể thất bại. Tương tự, fake dùng `HashMap` không thể đại diện cho transaction, isolation, khóa đồng thời, thứ tự truy vấn SQL, timeout hay lỗi mạng.

Khi những điều đó ảnh hưởng đến chức năng, hãy làm rõ contract và bổ sung **integration test** với phụ thuộc thật. Với repository, có thể xây dựng bộ *contract test* chung cho các hành vi như “không tìm thấy”, “ghi rồi đọc”, “ghi đè theo ID” và chạy bộ đó với cả fake lẫn implementation thật (cấu hình test tương ứng). Đây là cách phát hiện khi fake lệch khỏi thực tế.

## 5. Lỗi thường gặp khi dùng Fake

- **Fake chỉ giả vờ chạy:** `save` là hàm rỗng, `findById` luôn trả một hằng số. Nó không đáp ứng quy tắc ghi → đọc; đây thường chỉ là stub chưa đủ cho kịch bản.
- **Fake chứa logic nghiệp vụ thay service:** nếu fake tự kiểm tra quy tắc thêm sản phẩm, service có thể sai mà test vẫn xanh. Fake nên hiện thực contract của *phụ thuộc*, còn logic cần đánh giá phải ở SUT.
- **Dùng trạng thái dùng chung giữa các test:** `static Map` hoặc fake singleton dễ gây test phụ thuộc thứ tự chạy. Khởi tạo fake mới trong `@BeforeEach` hoặc từng test; chỉ dùng shared state nếu đã kiểm soát chủ đích.
- **Fake phức tạp bằng production:** nếu phải mô phỏng SQL engine, retry, queue hoặc distributed lock, chi phí bảo trì sẽ vượt lợi ích. Chuyển phần cần xác thực đó sang integration/contract test.
- **Assert chi tiết cài đặt:** `verify(repository, times(2)).findById("cart-1")` hoặc kiểm tra cấu trúc nội bộ của fake khiến test vỡ khi refactor dù kết quả không đổi. Ưu tiên assertion theo hành vi quan sát được, chỉ verify tương tác có ý nghĩa nghiệp vụ.
- **Không diễn tả rõ khác biệt:** nêu công khai fake không có persistence qua process, không bảo đảm thread safety và không tự tái hiện lỗi hạ tầng. Khi cần mô phỏng lỗi, có thể thêm cơ chế điều khiển lỗi có tên rõ ràng, nhưng tránh biến fake thành một framework lớn.

## 6. Thực hành và tự kiểm tra

Hãy mở rộng `CartService` với `removeProduct(cartId, productId)`. Định nghĩa hành vi trước khi viết test: xóa đúng một lần xuất hiện hay xóa toàn bộ? Giữ nguyên giỏ hàng khi sản phẩm không tồn tại? Sau đó viết các test với **fake mới cho từng test**:

1. Thêm `book`, thêm `pen`, xóa `book`; đọc lại chỉ còn `pen`.
2. Thay đổi `cart-1` không làm thay đổi `cart-2`.
3. Thử xóa một sản phẩm không tồn tại và assert kết quả theo contract đã chọn.

Tự hỏi: nếu chỉ dùng `when(findById(...)).thenReturn(...)` thì phải chuẩn bị bao nhiêu trạng thái trung gian? Fake giúp mô tả chuỗi nghiệp vụ gọn hơn ở điểm nào? Kết quả nào vẫn cần integration test với database thực?

**Ghi nhớ:** Fake là một implementation đơn giản **có hành vi hoạt động**, hữu ích khi kiểm thử cần đọc, ghi và quan sát thay đổi trạng thái qua nhiều bước. Dùng fake để cô lập phụ thuộc và giữ test tập trung vào kết quả; dùng Mockito mock/spy, stubbing, argument matcher, `verify` và `ArgumentCaptor` khi vai trò tương ứng thật sự cần thiết.
