# Sử dụng ParameterizedTypeReference cho kiểu tổng quát

Đầu ra có cấu trúc thường được chuyển thành DTO để ứng dụng xử lý bằng kiểu Java. Với kiểu đơn giản như `ProductDto`, có thể truyền `ProductDto.class` cho `ChatClient.entity(...)`. Nhưng khi kết quả là `List<ProductDto>`, `Map<String, ProductDto>` hoặc một wrapper tổng quát như `PageResult<ProductDto>`, `Class<T>` không thể biểu diễn đầy đủ kiểu phần tử bên trong.

`ParameterizedTypeReference<T>` của Spring Core giúp giữ thông tin kiểu tổng quát tại runtime. Spring AI có thể nhận type reference này qua `.entity(...)` để chuyển nội dung model sinh ra thành cấu trúc Java có cả kiểu generic lồng nhau. Cách này tránh việc ứng dụng phải nhận một `List` không rõ kiểu rồi tự ép kiểu từng phần tử.

## 1. Vì sao Class không đủ cho kiểu tổng quát?

Java sử dụng type erasure: phần lớn thông tin generic như `List<ProductDto>` bị xóa khỏi kiểu runtime sau khi biên dịch. Vì vậy, hai biểu thức sau có cùng đối tượng `Class`:

```java
import java.util.ArrayList;
import java.util.List;

List<ProductDto> products = new ArrayList<>();
Class<?> rawListType = List.class;
```

`List.class` chỉ cho biết đích là một danh sách. Nó không nói rằng mỗi phần tử phải là `ProductDto`. Nếu chuyển dữ liệu JSON vào một kiểu raw, converter không có đủ thông tin kiểu đích để chuyển đổi từng phần tử một cách an toàn.

Với một DTO không generic, `Class<T>` vẫn phù hợp:

```java
ProductDto product = chatClient.prompt()
        .user("Tạo thông tin sản phẩm mẫu theo yêu cầu: ...")
        .call()
        .entity(ProductDto.class);
```

Khi kiểu đích có tham số generic, hãy cung cấp toàn bộ kiểu thông qua `ParameterizedTypeReference`.

## 2. ParameterizedTypeReference giữ kiểu như thế nào?

`ParameterizedTypeReference<T>` tạo một type token bằng cách khai báo lớp con ẩn danh. Kiểu generic cụ thể được giữ trong metadata của lớp con để thư viện có thể đọc ở runtime.

Ví dụ:

```java
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<ProductDto>> productListType =
        new ParameterizedTypeReference<List<ProductDto>>() {};
```

Phần `{}` tạo lớp con ẩn danh. Spring Core đọc kiểu generic được khai báo trên lớp con đó và giữ lại `List<ProductDto>` thay vì chỉ còn `List`.

Có thể dùng cú pháp diamond với Java hỗ trợ suy luận kiểu cho lớp con ẩn danh:

```java
ParameterizedTypeReference<List<ProductDto>> productListType =
        new ParameterizedTypeReference<>() {};
```

Type reference là mô tả kiểu đích, không phải dữ liệu kết quả và cũng không tự xác thực nội dung do model sinh ra.

## 3. Chuyển kết quả thành List<DTO>

Ví dụ phổ biến là yêu cầu model trả về danh sách sản phẩm. Khai báo DTO:

```java
import java.math.BigDecimal;

record ProductDto(String sku, String name, BigDecimal price) {}
```

Tạo type reference cho danh sách và dùng với `ChatClient`:

```java
import java.util.List;

import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<ProductDto>> productListType =
        new ParameterizedTypeReference<>() {};

List<ProductDto> products = chatClient.prompt()
        .system("Trả về danh sách sản phẩm theo cấu trúc yêu cầu. Giá phải là số không âm.")
        .user("Tạo ba sản phẩm mẫu thuộc nhóm phụ kiện máy tính.")
        .call()
        .entity(productListType);
```

`entity(productListType)` yêu cầu chuyển kết quả thành `List<ProductDto>`. Converter có thông tin kiểu phần tử nên có thể ánh xạ các object trong danh sách sang `ProductDto`.

Kết quả vẫn phải được kiểm tra. Model có thể trả danh sách rỗng, thiếu trường, giá trị sai hoặc dữ liệu không phù hợp với nghiệp vụ. Hãy xác thực từng phần tử trước khi lưu hoặc hiển thị.

## 4. Chuyển kiểu generic lồng nhau

`ParameterizedTypeReference` cũng mô tả được các kiểu lồng nhau. Ví dụ, ứng dụng muốn nhóm sản phẩm theo danh mục:

```java
import java.util.List;
import java.util.Map;

ParameterizedTypeReference<Map<String, List<ProductDto>>> groupedProductsType =
        new ParameterizedTypeReference<>() {};

Map<String, List<ProductDto>> groupedProducts = chatClient.prompt()
        .user("Nhóm các sản phẩm mẫu theo danh mục và trả về dữ liệu có cấu trúc.")
        .call()
        .entity(groupedProductsType);
```

Kiểu đích mô tả rõ:

- Key của map là `String`, ví dụ tên danh mục.
- Value của map là `List<ProductDto>`.
- Mỗi phần tử trong danh sách là một DTO sản phẩm.

Việc mô tả đầy đủ kiểu giúp converter biết cấu trúc mong muốn ở từng cấp. Tuy nhiên, khả năng chuyển đổi vẫn phụ thuộc output converter, kiểu dữ liệu và provider/model đang dùng.

## 5. Dùng generic wrapper

Nhiều API nghiệp vụ bọc dữ liệu trong một đối tượng có metadata như tổng số bản ghi, trang hiện tại hoặc trạng thái xử lý. Có thể khai báo generic record:

```java
import java.util.List;

record PageResult<T>(List<T> items, int total, int page) {}
```

Khi cần `PageResult<ProductDto>`, truyền toàn bộ kiểu wrapper:

```java
ParameterizedTypeReference<PageResult<ProductDto>> pageType =
        new ParameterizedTypeReference<>() {};

PageResult<ProductDto> page = chatClient.prompt()
        .system("Trả về items, total và page theo đúng cấu trúc được yêu cầu.")
        .user("Tạo dữ liệu mẫu cho trang đầu tiên gồm ba sản phẩm.")
        .call()
        .entity(pageType);
```

Converter có thể nhìn thấy cả kiểu `PageResult` lẫn kiểu phần tử `ProductDto`. Sau khi nhận kết quả, ứng dụng cần kiểm tra `items` không null, `total` không âm, `page` nằm trong miền hợp lệ và các phần tử trong danh sách đáp ứng quy tắc sản phẩm.

## 6. So sánh Class và ParameterizedTypeReference

| Kiểu đích | Cách truyền phù hợp | Ví dụ |
| --- | --- | --- |
| DTO cụ thể | `Class<T>` | `ProductDto.class` |
| Danh sách DTO | `ParameterizedTypeReference<T>` | `new ParameterizedTypeReference<List<ProductDto>>() {}` |
| Map có value generic | `ParameterizedTypeReference<T>` | `new ParameterizedTypeReference<Map<String, List<ProductDto>>>() {}` |
| Wrapper generic | `ParameterizedTypeReference<T>` | `new ParameterizedTypeReference<PageResult<ProductDto>>() {}` |

Không nên dùng raw `List.class` rồi ép kiểu như sau:

```java
// Không nên: kiểu phần tử không được mô tả.
List rawProducts = chatClient.prompt()
        .user("Tạo danh sách sản phẩm.")
        .call()
        .entity(List.class);

// Ép kiểu này không xác thực rằng phần tử thực sự là ProductDto.
```

Ép kiểu danh sách không biến các phần tử bên trong thành DTO. Lỗi có thể chỉ xuất hiện sau đó khi ứng dụng đọc phần tử hoặc ép kiểu ở một vị trí khác.

## 7. Tái sử dụng type reference

Nếu cùng một kiểu đích được dùng ở nhiều nơi, có thể khai báo type reference thành hằng số:

```java
final class OutputTypes {

    private OutputTypes() {}

    static final ParameterizedTypeReference<List<ProductDto>> PRODUCT_LIST =
            new ParameterizedTypeReference<>() {};

    static final ParameterizedTypeReference<PageResult<ProductDto>> PRODUCT_PAGE =
            new ParameterizedTypeReference<>() {};
}
```

Service có thể dùng lại:

```java
List<ProductDto> products = chatClient.prompt()
        .user("Tạo danh sách sản phẩm mẫu.")
        .call()
        .entity(OutputTypes.PRODUCT_LIST);
```

Type reference chỉ mô tả kiểu và phù hợp để tái sử dụng như hằng số bất biến. Không tạo type reference mới cho mọi request nếu kiểu đích không thay đổi; cũng không cần lưu kết quả model vào một biến dùng chung.

## 8. Truyền type reference vào hàm generic

Một service dùng chung có thể nhận type reference từ nơi gọi:

```java
import org.springframework.core.ParameterizedTypeReference;

<T> T generate(String instruction, ParameterizedTypeReference<T> targetType) {
    return chatClient.prompt()
            .user(instruction)
            .call()
            .entity(targetType);
}
```

Gọi hàm với kiểu cụ thể:

```java
List<ProductDto> products = generate(
        "Tạo danh sách sản phẩm mẫu.",
        new ParameterizedTypeReference<List<ProductDto>>() {}
);
```

Điểm quan trọng là caller tạo type token tại nơi vẫn biết kiểu generic cụ thể. Không nên tạo `new ParameterizedTypeReference<T>() {}` bên trong một phương thức generic rồi kỳ vọng nó tự khôi phục kiểu `T`; do type erasure, `T` có thể không còn thông tin cụ thể ở runtime. Hãy nhận type reference đã được caller tạo làm tham số.

## 9. Structured output không đồng nghĩa dữ liệu luôn đúng

`ParameterizedTypeReference` cho converter biết kiểu Java mong muốn. Nó không bảo đảm model luôn sinh JSON hợp lệ hoặc giá trị đúng nghiệp vụ. Cần phân biệt ba bước:

1. **Hướng dẫn định dạng:** Spring AI/output converter có thể bổ sung chỉ dẫn định dạng để model tạo cấu trúc phù hợp; khả năng ràng buộc native schema phụ thuộc provider và model.
2. **Chuyển đổi:** converter phân tích nội dung và ánh xạ sang kiểu Java được mô tả bởi `Class` hoặc `ParameterizedTypeReference`.
3. **Xác thực nghiệp vụ:** ứng dụng kiểm tra dữ liệu sau chuyển đổi, bao gồm trường bắt buộc, miền giá trị, quyền, tham chiếu và tính nhất quán.

Ví dụ, `ProductDto` có thể được tạo thành công nhưng `price` âm hoặc `sku` không tồn tại trong hệ thống. Việc parse thành DTO chỉ xác nhận chuyển đổi kỹ thuật thành công; service vẫn phải xác minh dữ liệu trước khi ghi vào cơ sở dữ liệu.

## 10. Xử lý lỗi và trường hợp biên

| Tình huống | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không parse được output | Model trả văn bản ngoài cấu trúc hoặc JSON không hợp lệ | Kiểm tra prompt/format converter; xử lý lỗi chuyển đổi và thử lại có giới hạn nếu phù hợp |
| Thiếu trường DTO | Model bỏ qua thuộc tính hoặc dữ liệu không đủ | Validation sau chuyển đổi; yêu cầu bổ sung hoặc đánh dấu kết quả không hợp lệ |
| Sai kiểu dữ liệu | Số được trả dưới dạng chuỗi không tương thích, object sai cấu trúc | Điều chỉnh schema/DTO và xác thực kiểu |
| Danh sách có phần tử sai | Kiểu generic không được truyền đầy đủ hoặc nội dung không đồng nhất | Dùng `ParameterizedTypeReference<List<...>>` và kiểm tra từng phần tử |
| `items` null hoặc danh sách rỗng | Model không tìm thấy dữ liệu hoặc trả cấu trúc thiếu | Phân biệt “không có kết quả” với “đầu ra không hợp lệ” theo hợp đồng API |
| Response bị cắt | Giới hạn token hoặc lỗi giữa luồng | Kiểm tra finish reason/trạng thái hoàn tất trước khi chuyển đổi và sử dụng |
| Provider không hỗ trợ định dạng cần thiết | Khác biệt capability giữa model/provider | Kiểm tra khả năng của provider; chọn converter hoặc model phù hợp |

Không nên bắt mọi exception rồi trả một danh sách rỗng. Danh sách rỗng có thể là kết quả hợp lệ, trong khi lỗi parse hoặc lỗi provider là tình huống khác. Hãy giữ sự khác biệt trong kiểu kết quả hoặc lỗi nghiệp vụ để caller quyết định đúng.

## 11. Kiểm thử kiểu tổng quát

Unit test nên xác minh service truyền đúng type reference và xử lý đúng kết quả chuyển đổi. Có thể mock ranh giới `ChatClient`/`ChatModel` hoặc kiểm thử riêng converter với các mẫu JSON cố định.

Các trường hợp nên kiểm tra:

1. `List<ProductDto>` được chuyển thành danh sách có đúng kiểu phần tử.
2. `Map<String, List<ProductDto>>` giữ đúng kiểu key, value và phần tử lồng nhau.
3. `PageResult<ProductDto>` giữ đúng kiểu generic của `items`.
4. Output thiếu trường, sai kiểu hoặc chứa giá trị ngoài miền bị phát hiện.
5. Output rỗng, danh sách rỗng và trường hợp parse thất bại được phân biệt.
6. Response bị cắt hoặc provider trả lỗi không bị coi là dữ liệu hợp lệ.

Integration test với model thật cần giới hạn chi phí và đánh giá trên nhiều lần chạy. Vì model có tính không tất định, ưu tiên kiểm tra schema, kiểu, miền giá trị và quy tắc nghiệp vụ thay vì yêu cầu toàn bộ nội dung giống hệt một chuỗi mẫu.

## 12. Tự kiểm tra

1. Vì sao `List.class` không mô tả được `List<ProductDto>`?
2. `ParameterizedTypeReference` giữ thông tin generic ở runtime bằng cách nào?
3. Khi nào nên dùng `Class<T>` và khi nào nên dùng `ParameterizedTypeReference<T>`?
4. Làm thế nào mô tả kiểu `Map<String, List<ProductDto>>` hoặc `PageResult<ProductDto>`?
5. Vì sao một phương thức generic nên nhận type reference từ caller thay vì tự tạo type token cho `T` bên trong?
6. Chuyển đổi thành DTO có bảo đảm dữ liệu hợp lệ về nghiệp vụ không?

Khi đầu ra của Spring AI là kiểu generic, hãy truyền đầy đủ kiểu đích bằng `ParameterizedTypeReference`, để converter biết cấu trúc lồng nhau cần tạo. Sau khi chuyển đổi, vẫn phải xác thực từng trường và áp dụng quy tắc nghiệp vụ trước khi sử dụng dữ liệu.
