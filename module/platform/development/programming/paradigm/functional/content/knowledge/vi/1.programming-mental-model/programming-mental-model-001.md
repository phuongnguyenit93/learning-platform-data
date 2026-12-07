# Lập trình hàm là gì và tổ chức chương trình quanh ý tưởng nào?

## Mục tiêu

Sau bài học, bạn có thể giải thích lập trình hàm (functional programming, FP) theo góc nhìn **biến đổi dữ liệu bằng hàm**, phân biệt giữa kết quả và tác dụng phụ, nhận diện các nguyên tắc thường gặp và đánh giá khi nào phong cách này hữu ích trong ứng dụng thực tế.

## 1. Ý tưởng trung tâm

Lập trình hàm là phong cách xây dựng chương trình bằng cách kết hợp các hàm để tính toán giá trị. Thay vì mô tả một chuỗi thao tác làm thay đổi trạng thái dùng chung, ta cố gắng diễn đạt **đầu vào được biến đổi thành đầu ra như thế nào**. Một hàm có thể được truyền cho hàm khác, trả về như một kết quả hoặc ghép với các hàm khác để tạo phép biến đổi lớn hơn.

Ví dụ, bài toán tính tổng tiền các đơn hàng đã thanh toán có thể được mô tả thành ba phép biến đổi: lọc đơn hợp lệ → lấy số tiền → cộng dồn. Mỗi phép biến đổi có thể kiểm tra độc lập.

```java
record Order(boolean paid, long amount) {}

long totalPaid(List<Order> orders) {
    return orders.stream()
            .filter(Order::paid)
            .mapToLong(Order::amount)
            .sum();
}
```

`totalPaid` không sửa danh sách đầu vào, chỉ tính kết quả từ những giá trị nhận được. Tuy nhiên, việc dùng `stream()` tự nó **không bảo đảm** toàn bộ chương trình là thuần hàm: một lambda gọi API bên ngoài hoặc sửa biến dùng chung vẫn có tác dụng phụ.

## 2. Các nguyên tắc tạo nên phong cách hàm

| Nguyên tắc | Cách hiểu | Lợi ích điển hình |
| --- | --- | --- |
| Hàm thuần (*pure function*) | Cùng đầu vào cho cùng đầu ra và không gây tác dụng phụ có thể quan sát | Dễ kiểm thử, suy luận và tái sử dụng |
| Dữ liệu bất biến (*immutability*) | Không thay đổi giá trị hiện có; tạo giá trị mới khi cần | Giảm lỗi do trạng thái dùng chung |
| Hàm bậc cao | Hàm nhận hàm hoặc trả về hàm | Tách logic điều phối khỏi quy tắc nghiệp vụ |
| Hợp thành hàm | Ghép các phép biến đổi nhỏ | Dễ đọc và mở rộng luồng xử lý |
| Biểu thức và khai báo | Chú trọng giá trị của phép tính | Bộc lộ ý định của thuật toán |

Các nguyên tắc hỗ trợ nhau nhưng không phải điều kiện nhị phân để dán nhãn một ngôn ngữ. Java, JavaScript hay Python đều có thể áp dụng phong cách hàm dù không phải ngôn ngữ thuần hàm. Haskell tiến xa hơn trong việc biểu diễn và kiểm soát các tác dụng phụ bằng hệ thống kiểu.

## 3. Tổ chức chương trình thành lõi tính toán và ranh giới tác dụng phụ

Một kiến trúc thực tế thường tách hai trách nhiệm:

1. **Lõi tính toán:** các hàm nhận dữ liệu, áp dụng quy tắc nghiệp vụ và trả kết quả. Cố gắng giữ lõi này thuần và dễ kiểm thử.
2. **Ranh giới tương tác:** đọc cơ sở dữ liệu, gọi HTTP, lấy thời gian hiện tại, ghi log hay gửi thông báo. Những thao tác này vốn có tác dụng phụ và cần được quản lý rõ ràng.

Ví dụ, hàm tính chiết khấu có thể được kiểm thử mà không cần khởi chạy máy chủ hay cơ sở dữ liệu:

```java
long discountedPrice(long original, int percent) {
    if (original < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid price or percent");
    }
    return original * (100 - percent) / 100;
}
```

Hàm này giả định số tiền và tỷ lệ nằm trong giới hạn tránh tràn số `long` khi nhân; hệ thống tiền tệ thực tế nên có chính sách làm tròn và kiểu số phù hợp như `BigDecimal`. Việc nêu rõ giả định là một phần quan trọng của tư duy hàm: kết quả có thể hiểu được từ dữ liệu và quy tắc mà không phải truy tìm trạng thái ẩn.

## 4. Đối chiếu với cách viết thay đổi trạng thái

```java
// Cách viết dựa trên biến tích lũy cục bộ
long total = 0;
for (Order order : orders) {
    if (order.paid()) total += order.amount();
}

// Cách mô tả chuỗi biến đổi
long totalFunctional = orders.stream()
        .filter(Order::paid)
        .mapToLong(Order::amount)
        .sum();
```

Cả hai cách có thể đúng và dễ đọc tùy ngữ cảnh. Biến `total` cục bộ không nhất thiết nguy hiểm; rủi ro lớn hơn thường đến từ **trạng thái chia sẻ có thể thay đổi** hoặc hiệu ứng ẩn. FP đưa ra công cụ để kiểm soát những phụ thuộc này, nhưng không bắt buộc mọi vòng lặp phải chuyển thành pipeline.

## 5. Giới hạn và đánh đổi

Không phải phép biến đổi nào cũng nên tạo bản sao dữ liệu lớn. Một chuỗi `map` và `filter` quá dài có thể khó debug; đệ quy không được tối ưu đuôi có thể gây tràn stack; lazy evaluation có thể khiến thời điểm thực thi khó thấy hơn. Trong Java, các tác dụng phụ trong stream song song đặc biệt dễ gây lỗi. Cần cân nhắc độ rõ ràng, hiệu năng, tài nguyên và kỹ năng của nhóm thay vì xem FP là một tập luật tuyệt đối.

Ở các bài sau, ta sẽ đi sâu vào pure function, bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, Functor và Monad. Các khái niệm trừu tượng như Functor/Monad nên được hiểu qua quy tắc hợp thành và cách chúng biểu diễn ngữ cảnh tính toán, chứ không chỉ qua tên gọi.

## 6. Tự kiểm tra

1. Một hàm gọi `System.currentTimeMillis()` mà không nhận thời gian qua tham số có thuần không? Vì sao?
2. Nếu một pipeline stream có `peek` để sửa đối tượng đầu vào, điều gì làm việc suy luận và chạy song song khó hơn?
3. Hãy chia quy trình “đọc đơn hàng → tính giá → lưu hóa đơn” thành lõi tính toán và ranh giới tác dụng phụ.

**Gợi ý:** Hàm thuần cần đầu ra xác định bởi đầu vào và không tạo tác dụng phụ có thể quan sát. Dòng thời gian hệ thống và cập nhật đối tượng bên ngoài là các phụ thuộc cần thể hiện hoặc kiểm soát rõ ràng.
