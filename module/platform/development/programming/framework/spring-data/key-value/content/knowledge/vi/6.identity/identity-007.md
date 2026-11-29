# Đối chiếu ID truyền vào với ID trên đối tượng

Trong Spring Data KeyValue, **ID của entity xác định key dùng để định vị bản ghi trong keyspace**. Khi ứng dụng nhận một ID từ URL, message hoặc tham số service, ID đó phải chỉ tới đúng entity mà ứng dụng định cập nhật. Nếu request truyền ID là `SKU-01` nhưng object mang `SKU-02`, thao tác dựa trên hai giá trị khác nhau có thể đọc hoặc ghi nhầm bản ghi.

Bài học này tập trung vào cách kiểm tra tính nhất quán giữa ID bên ngoài và ID trên entity trước khi thực hiện thao tác. Việc đối chiếu thường thuộc trách nhiệm của service hoặc lớp xử lý request. KeyValueTemplate có thể lấy ID từ metadata của entity để truy cập kho dữ liệu, nhưng nó không biết ý nghĩa của ID trên URL hay quy tắc nghiệp vụ giữa URL và payload.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của `@Id` trong việc định vị entity.
- Phân biệt ID được truyền vào thao tác với ID nằm trên object Java.
- Đối chiếu ID từ request, ID dùng để đọc và ID của entity.
- Phát hiện trường hợp request muốn cập nhật một bản ghi nhưng payload mang ID khác.
- So sánh ID theo đúng kiểu dữ liệu và quy tắc chuẩn hóa.
- Hiểu vì sao thay đổi ID là thay đổi địa chỉ lưu trữ, không đơn thuần là sửa một thuộc tính mô tả.

## 1. ID của entity là địa chỉ logic trong keyspace

Một entity KeyValue thường có hai phần thông tin quan trọng:

- **Keyspace:** vùng tên logic của loại entity.
- **ID:** key xác định một entity trong keyspace đó.

Ví dụ:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private final String id;

    private String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        this.name = name;
    }
}
~~~

Với object:

~~~java
Product product = new Product("SKU-01", "Bàn phím");
~~~

metadata cho biết keyspace là `products` và ID là `SKU-01`. Địa chỉ logic của entity là:

\[
(\text{keyspace}, \text{ID}) = (\text{products}, \text{SKU-01})
\]

Một entity `Customer` có thể dùng cùng chuỗi ID `SKU-01` trong keyspace `customers`; hai địa chỉ vẫn khác nhau vì keyspace khác nhau.

### ID và thuộc tính thông thường

ID có vai trò định vị bản ghi. Các thuộc tính như `name`, `price` hoặc `description` mô tả trạng thái của entity. Sửa tên sản phẩm không làm thay đổi địa chỉ lưu trữ; sửa ID có thể làm thay đổi key mà adapter sử dụng.

Vì vậy, hãy chọn ID ổn định và tránh cho phép request cập nhật một cách tùy tiện.

## 2. ID truyền vào và ID trên object là hai giá trị khác nhau

Một thao tác có thể nhận ID từ một nguồn bên ngoài, trong khi entity có ID riêng:

| Giá trị | Nguồn | Ý nghĩa |
|---|---|---|
| `requestedId` | URL, message hoặc tham số service | Bản ghi mà caller muốn thao tác |
| `entity.getId()` | Thuộc tính được đánh dấu `@Id` | Địa chỉ logic được gắn với object |
| ID truyền vào `findById` | Tham số của thao tác đọc | Key dùng để tìm trong keyspace của kiểu entity |
| ID được template lấy khi ghi | Metadata của entity | Key dùng cho thao tác ghi entity |

Trong một request cập nhật sản phẩm, ví dụ:

~~~http
PUT /products/SKU-01
Content-Type: application/json

{
  "id": "SKU-02",
  "name": "Bàn phím cơ"
}
~~~

Caller yêu cầu cập nhật `SKU-01`, nhưng payload lại mô tả object có ID `SKU-02`. Đây là dữ liệu không nhất quán. Nếu service đọc theo ID trên URL rồi thay ID hoặc tạo entity theo ID trong body, thao tác có thể ảnh hưởng tới địa chỉ khác với địa chỉ caller yêu cầu.

Không nên âm thầm chọn một trong hai ID mà không có quy tắc rõ ràng. Hãy xác định nguồn ID có thẩm quyền và từ chối request không nhất quán theo hợp đồng API của ứng dụng.

## 3. KeyValueTemplate sử dụng ID như thế nào?

Với các thao tác đọc, ID được truyền trực tiếp cùng kiểu entity:

~~~java
Product product = operations.findById("SKU-01", Product.class);
~~~

Template dùng kiểu `Product.class` để lấy metadata, xác định keyspace `products`, rồi tìm value theo key `SKU-01`.

Với thao tác ghi hoặc cập nhật entity, template có thể lấy ID từ metadata của chính object:

~~~java
operations.insert(product);
operations.update(product);
~~~

Ở các lời gọi này, caller truyền object. Template đọc keyspace và ID từ metadata entity để định vị bản ghi. Vì vậy, nếu một service có thêm ID từ URL hoặc message, service cần tự kiểm tra mối quan hệ giữa ID đó và ID trên object trước khi gọi thao tác.

KeyValueTemplate không thể tự suy ra rằng ID trên URL phải khớp ID trong body. Đó là quy tắc thuộc về luồng nghiệp vụ của ứng dụng.

## 4. Đối chiếu ID trước khi cập nhật

Giả sử API nhận ID qua URL và payload cũng chứa ID. Một service nên kiểm tra hai giá trị trước khi đọc hoặc thay đổi entity.

~~~java
import java.util.Objects;

public record ProductUpdateRequest(String id, String name) {
}
~~~

Service:

~~~java
import java.util.Objects;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations operations;

    public ProductService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product update(
            String requestedId,
            ProductUpdateRequest request) {

        if (!Objects.equals(requestedId, request.id())) {
            throw new IllegalArgumentException(
                "ID trong payload không khớp ID trên URL"
            );
        }

        Product current =
            operations.findById(requestedId, Product.class);

        if (current == null) {
            throw new IllegalArgumentException(
                "Không tìm thấy sản phẩm: " + requestedId
            );
        }

        if (!Objects.equals(requestedId, current.getId())) {
            throw new IllegalStateException(
                "ID của entity không khớp key được tra cứu"
            );
        }

        current.rename(request.name());

        return operations.update(current);
    }
}
~~~

Có ba lần kiểm tra hoặc sử dụng ID theo mục đích riêng:

1. **ID trên URL và ID trong payload:** xác nhận caller đang nói về cùng một sản phẩm.
2. **ID truyền vào `findById` và ID trả về trên entity:** xác nhận dữ liệu đọc được mang định danh mong đợi.
3. **ID trên entity khi gọi `update`:** template dùng metadata entity để xác định key cho thao tác ghi.

Sau khi xác minh, ví dụ chỉ thay đổi tên trên entity đã tìm thấy. ID không cần được gán lại từ payload, nhờ vậy địa chỉ bản ghi giữ nguyên.

Nếu hợp đồng API không yêu cầu ID trong payload, có thể bỏ trường đó khỏi request DTO. Khi ấy ID trên URL là nguồn định danh duy nhất; service tải entity bằng ID này rồi cập nhật các thuộc tính được phép.

## 5. So sánh ID đúng cách

### Dùng equality của kiểu ID

Với ID kiểu `String`, có thể dùng:

~~~java
Objects.equals(requestedId, entity.getId())
~~~

Cách này xử lý được trường hợp một hoặc cả hai giá trị là `null`. Nếu hai giá trị đều `null`, kết quả là bằng nhau, nhưng ID rỗng hoặc null vẫn nên bị từ chối bằng bước kiểm tra hợp lệ riêng.

Không dùng:

~~~java
requestedId == entity.getId()
~~~

Toán tử `==` với object kiểm tra hai biến có trỏ cùng object hay không. Hai chuỗi có nội dung bằng nhau vẫn có thể là hai object String khác nhau. So sánh ID cần kiểm tra giá trị, không kiểm tra identity của object tham chiếu.

### Chuyển về cùng kiểu trước khi so sánh

Giả sử entity dùng ID kiểu `Long`, còn ID trên URL luôn là chuỗi:

~~~java
Long requestedId = Long.valueOf(rawId);
Long entityId = product.getId();

if (!Objects.equals(requestedId, entityId)) {
    throw new IllegalArgumentException("ID không khớp");
}
~~~

Đừng so sánh trực tiếp `"42"` với `42L` hoặc chuyển mọi ID sang chuỗi một cách tùy tiện. Hãy parse và kiểm tra định dạng trước, sau đó so sánh hai giá trị cùng kiểu.

### Chuẩn hóa có quy tắc

Nếu ID là chuỗi, ứng dụng cần quyết định rõ chữ hoa/chữ thường, khoảng trắng và định dạng. Ví dụ, nếu mã sản phẩm không phân biệt chữ hoa chữ thường, có thể chuẩn hóa ở một ranh giới thống nhất trước khi lưu và tra cứu. Nếu ID có phân biệt chữ hoa chữ thường, không được tự ý chuyển đổi.

Với UUID, hãy parse thành `UUID` rồi so sánh giá trị UUID. Với ID số, parse thành kiểu số tương ứng. Chuẩn hóa phải là một phần của hợp đồng định danh, không phải một thao tác tùy hứng ở từng service.

## 6. Điều gì xảy ra nếu ID không khớp?

Hãy xét tình huống:

- URL chỉ tới `SKU-01`.
- Object trong payload mang ID `SKU-02`.
- Service gọi `operations.update(object)`.

Template lấy ID từ object để thực hiện thao tác ghi. Vì vậy, thao tác ghi được định vị bằng ID trên object, không phải tự động bằng ID ở URL. Tùy adapter, dữ liệu tại key cũ có thể vẫn còn; không nên giả định việc đổi ID tự động xóa hoặc di chuyển bản ghi cũ.

Các rủi ro thường gặp:

| Lỗi | Hệ quả có thể xảy ra |
|---|---|
| Không so sánh ID URL với ID payload | Caller yêu cầu sửa một bản ghi nhưng service ghi theo ID khác. |
| Gán ID payload lên entity đã đọc | Entity có thể được ghi dưới một key mới. |
| Sửa ID của entity sau khi lưu | Địa chỉ logic thay đổi; bản ghi dưới key cũ có thể còn tồn tại. |
| Dùng `==` để so sánh String ID | Hai ID có nội dung giống nhau vẫn có thể bị xem là khác. |
| So sánh chuỗi thô với ID số hoặc UUID | Kiểm tra sai do khác kiểu hoặc định dạng. |
| Chỉ kiểm tra ID payload mà không kiểm tra entity đọc được | Có thể bỏ qua dữ liệu không nhất quán trong kho hoặc adapter tùy biến. |

Nếu phát hiện ID không khớp, hãy dừng thao tác ghi và trả lỗi validation phù hợp với hợp đồng API. Không tự sửa ID để làm cho request có vẻ hợp lệ.

## 7. Thay đổi ID là một quy trình đổi địa chỉ

Đổi tên sản phẩm là thay đổi thuộc tính. Đổi ID từ `SKU-01` sang `SKU-NEW` là thay đổi địa chỉ logic của entity.

Nếu nghiệp vụ thật sự cần đổi ID, hãy thực hiện một quy trình có chủ đích:

1. Đọc entity hiện tại bằng ID cũ.
2. Xác minh entity tồn tại và ID trên object khớp ID cũ.
3. Kiểm tra ID mới chưa được sử dụng trong cùng keyspace.
4. Tạo hoặc cập nhật entity theo ID mới bằng thao tác phù hợp với adapter.
5. Xác minh bản ghi mới đã được ghi thành công.
6. Xóa bản ghi theo ID cũ sau khi chính sách di chuyển dữ liệu cho phép.

Thứ tự và tính nguyên tử của quy trình phụ thuộc khả năng của adapter. Map adapter trong bộ nhớ không cung cấp mọi bảo đảm giao dịch như một cơ sở dữ liệu; nếu quy trình đổi ID phải chịu lỗi giữa chừng, ứng dụng cần thiết kế cách phục hồi phù hợp.

Nếu ID là định danh ổn định của entity, lựa chọn tốt hơn thường là giữ ID và thay đổi các thuộc tính nghiệp vụ có thể chỉnh sửa.

## 8. Kiểm tra ở các ranh giới ứng dụng

Đối chiếu ID nên diễn ra ở nơi ứng dụng nhận dữ liệu từ một nguồn bên ngoài:

- **REST controller:** so sánh ID trên path với ID trong body nếu cả hai cùng được gửi.
- **Message consumer:** so sánh aggregate ID trong header hoặc key của message với ID của payload.
- **Service:** kiểm tra ID trước khi gọi thao tác cập nhật, xóa hoặc chuyển trạng thái.
- **Adapter tùy biến:** bảo đảm ID được truyền để lưu khớp ID trên entity nếu API adapter nhận cả hai giá trị riêng biệt.

Không cần lặp lại cùng một phép kiểm tra ở mọi dòng mã. Hãy đặt quy tắc tại ranh giới nơi có hai nguồn ID độc lập, rồi truyền tiếp entity đã được xác minh.

Đối với thao tác xóa, cũng cần bảo đảm ID dùng trong `delete(id, Product.class)` chính là ID mà caller được phép xóa. Đối với thao tác đọc, nếu object trả về mang ID không khớp key được yêu cầu, hãy xem đó là dấu hiệu dữ liệu không nhất quán và điều tra trước khi tiếp tục cập nhật.

## 9. Tự kiểm tra

1. Một request gửi `PUT /products/SKU-01` nhưng payload có `id = SKU-02`. Service nên làm gì trước khi cập nhật?
2. Vì sao `operations.update(product)` sử dụng ID trên entity thay vì ID trên URL?
3. Vì sao `Objects.equals(idFromPath, product.getId())` phù hợp hơn `idFromPath == product.getId()` khi ID là String?
4. Nếu entity có ID kiểu UUID còn URL chứa String, cần làm gì trước khi so sánh?
5. Thay đổi `@Id` sau khi lưu có giống thay đổi thuộc tính `name` không?
6. Khi nào cần kiểm tra ID truyền vào `findById` với ID trên object được trả về?

**Gợi ý trả lời:** từ chối request không nhất quán; template lấy ID từ metadata entity khi ghi; `Objects.equals` so sánh giá trị; parse chuỗi thành UUID trước khi so sánh; đổi ID làm thay đổi địa chỉ logic; kiểm tra entity đọc được khi cần bảo vệ tính toàn vẹn dữ liệu hoặc adapter có thể lưu key và object không khớp.

## Kết luận

ID truyền vào và ID trên object phải cùng chỉ tới một entity trước khi ứng dụng thực hiện cập nhật hoặc xóa. Trong Spring Data KeyValue, `findById(id, Type.class)` dùng ID được truyền để tra cứu trong keyspace của kiểu entity, còn thao tác ghi entity dựa vào ID trong metadata của object. Hãy so sánh ID theo giá trị và đúng kiểu dữ liệu, kiểm tra ở ranh giới request, giữ ID ổn định và xử lý việc đổi ID như một quy trình di chuyển địa chỉ có chủ đích.

