# length, capacity và ensureCapacity

## 1. StringBuilder quản lý nội dung có thể thay đổi

`StringBuilder` là một chuỗi ký tự có thể thay đổi nội dung. Khi cần nối nhiều mảnh văn bản trong vòng lặp, tạo thông báo theo từng bước hoặc dựng nội dung từ nhiều trường dữ liệu, builder cho phép cập nhật cùng một đối tượng thay vì tạo ra một chuỗi mới sau mỗi phép nối.

Ba phương thức cần hiểu rõ:

- `length()` trả về số đơn vị mã UTF-16 hiện có trong nội dung.
- `capacity()` trả về dung lượng hiện tại mà builder có thể chứa trước khi cần tăng bộ đệm.
- `ensureCapacity(minimumCapacity)` yêu cầu builder bảo đảm dung lượng ít nhất bằng giá trị chỉ định.

Các API này có từ Java 5 và vẫn thiết thực trong Java hiện đại. Bài học tập trung vào cách đọc và quản lý hai đại lượng length/capacity, dự đoán nhu cầu dung lượng và dùng ensureCapacity đúng lúc. Không phụ thuộc vào thuật toán tăng bộ đệm nội bộ vì chi tiết đó không phải hợp đồng cố định của API.

Sau bài học, bạn có thể:

- Phân biệt số ký tự hiện có với dung lượng được cấp.
- Hiểu vì sao length có thể nhỏ hơn capacity.
- Chọn constructor với capacity ban đầu phù hợp.
- Dùng ensureCapacity trước khi thêm lượng nội dung đã ước lượng.
- Hiểu điều gì xảy ra khi append, delete hoặc setLength.
- Tránh nhầm đơn vị UTF-16 với code point hay số byte.
- Nhận biết khi nào tối ưu capacity hữu ích và khi nào chỉ làm mã phức tạp.
- Viết code Java tương thích cú pháp Java 5.

## 2. length và capacity trả lời hai câu hỏi khác nhau

| Phương thức | Câu hỏi | Ý nghĩa |
| --- | --- | --- |
| `length()` | Hiện có bao nhiêu đơn vị mã trong nội dung? | Độ dài nội dung đang lưu |
| `capacity()` | Builder hiện có thể chứa bao nhiêu đơn vị trước khi cần mở rộng? | Dung lượng bộ đệm hiện tại |
| `ensureCapacity(n)` | Làm sao bảo đảm có thể chứa ít nhất n đơn vị? | Yêu cầu tăng dung lượng nếu hiện tại chưa đủ |

Ví dụ một builder có thể có length bằng 12 và capacity bằng 32. Điều đó có nghĩa nội dung đang dùng 12 đơn vị UTF-16, còn builder có dung lượng cho ít nhất 32 đơn vị trước khi cần tăng thêm.

Capacity không phải độ dài nội dung. Nó cũng không phải số byte chính xác mà object chiếm trong heap. Java API biểu diễn capacity theo số đơn vị char có thể chứa; chi phí bộ nhớ thực tế còn phụ thuộc implementation, object header, căn chỉnh và cách runtime lưu trữ chuỗi.

~~~java
StringBuilder builder = new StringBuilder();

System.out.println(builder.length());   // 0
System.out.println(builder.capacity()); // 16

builder.append("Java");

System.out.println(builder.length());   // 4
System.out.println(builder.capacity()); // vẫn ít nhất 16
~~~

Constructor không tham số khởi tạo capacity mặc định là 16. Khi append nội dung ngắn hơn capacity, length tăng nhưng capacity thường giữ nguyên.

## 3. Nội dung thay đổi làm length thay đổi

Các thao tác sửa nội dung tác động đến length:

- `append(...)` thêm nội dung vào cuối.
- `insert(...)` chèn nội dung tại vị trí chỉ định.
- `delete(...)` xóa một đoạn.
- `deleteCharAt(...)` xóa một đơn vị char.
- `replace(...)` thay một đoạn bằng nội dung khác.
- `setLength(n)` đặt độ dài nội dung thành n.

Ví dụ:

~~~java
StringBuilder builder = new StringBuilder("Java");

System.out.println(builder.length()); // 4

builder.append(" 5");
System.out.println(builder.length()); // 6

builder.delete(4, 6);
System.out.println(builder.length()); // 4

builder.append(" SE");
System.out.println(builder.length()); // 7
~~~

Các chỉ số của StringBuilder dựa trên đơn vị char UTF-16 và có điểm cuối không bao gồm trong các thao tác như delete(start, end). Khi xóa hoặc chèn, length thay đổi theo số đơn vị UTF-16 được thêm hoặc bỏ.

Capacity không nhất thiết giảm khi xóa nội dung. Builder thường giữ lại dung lượng đã có để các lần append tiếp theo có thể tái sử dụng bộ đệm. Vì vậy, sau khi xóa gần hết nội dung, length có thể rất nhỏ trong khi capacity vẫn lớn.

## 4. Constructor với capacity ban đầu

Có thể chọn dung lượng ban đầu khi tạo builder:

~~~java
StringBuilder defaultBuilder = new StringBuilder();
StringBuilder sizedBuilder = new StringBuilder(128);
StringBuilder textBuilder = new StringBuilder("Java");
~~~

Ý nghĩa:

| Constructor | Nội dung ban đầu | Capacity ban đầu |
| --- | --- | --- |
| `new StringBuilder()` | Rỗng | 16 |
| `new StringBuilder(n)` | Rỗng | n |
| `new StringBuilder(str)` | Nội dung str | Độ dài str cộng 16 |

Chọn constructor có capacity khi đã có ước lượng hợp lý về kích thước đầu ra. Ví dụ, nếu dựng một dòng báo cáo thường dài khoảng 100 đơn vị UTF-16, có thể bắt đầu với capacity 128 để giảm khả năng phải mở rộng trong quá trình nối.

Không cần cấp một capacity quá lớn chỉ vì muốn tránh mọi lần mở rộng. Bộ đệm lớn không cần thiết làm tăng lượng bộ nhớ giữ lại. Hãy ước lượng từ dữ liệu thực tế và đo hiệu năng nếu đây là điểm nóng.

## 5. ensureCapacity bảo đảm dung lượng tối thiểu

`ensureCapacity(minimumCapacity)` bảo đảm capacity của builder ít nhất bằng minimumCapacity. Nếu capacity hiện tại đã đủ, lời gọi không cần tăng dung lượng. Nếu chưa đủ, builder mở rộng bộ đệm để đáp ứng mức tối thiểu.

~~~java
StringBuilder builder = new StringBuilder();

System.out.println(builder.capacity()); // 16

builder.ensureCapacity(40);

System.out.println(builder.capacity()); // ít nhất 40
~~~

Điểm quan trọng:

- Tham số là capacity tối thiểu cần có, không phải số ký tự muốn append thêm.
- Gọi ensureCapacity không làm thay đổi nội dung.
- Gọi ensureCapacity không làm thay đổi length.
- Nếu capacity hiện tại đã đủ, builder không cần mở rộng.
- API không cam kết capacity sau lời gọi phải đúng bằng minimumCapacity.
- Cách tăng dung lượng cụ thể là chi tiết implementation, không nên dựa vào một công thức cố định.

Nếu builder hiện có length 20 và bạn dự kiến thêm 30 đơn vị UTF-16, hãy yêu cầu capacity tối thiểu khoảng 50, không phải 30:

~~~java
StringBuilder builder = new StringBuilder();
builder.append("some existing text");

int expectedAdditional = 30;
builder.ensureCapacity(builder.length() + expectedAdditional);
~~~

Cách tính này thể hiện rõ nhu cầu tổng cộng: nội dung hiện tại cộng phần dự kiến thêm.

## 6. ensureCapacity không đặt trước số lượng phần tử

Một nhầm lẫn phổ biến là gọi ensureCapacity(100) rồi nghĩ builder đã có 100 ký tự. Thực tế, method chỉ bảo đảm vùng chứa có thể giữ ít nhất 100 đơn vị UTF-16; nội dung vẫn giữ nguyên.

~~~java
StringBuilder builder = new StringBuilder("Hi");

builder.ensureCapacity(100);

System.out.println(builder.length());   // 2
System.out.println(builder.capacity()); // ít nhất 100
System.out.println(builder.toString()); // Hi
~~~

Nếu muốn thay đổi length, dùng append/insert hoặc setLength. Nếu chỉ muốn chuẩn bị dung lượng trước khi thêm dữ liệu, dùng ensureCapacity.

Cũng không nên dùng ensureCapacity như cách tạo một chuỗi có sẵn các ký tự trống. Capacity là dung lượng lưu trữ, không phải nội dung. Những vị trí chưa thuộc length không thể được truy cập như ký tự hợp lệ của builder.

## 7. Ví dụ: dựng dòng báo cáo với capacity ước lượng

Giả sử chương trình tạo một dòng thông tin từ tên người dùng, trạng thái và mã nhóm. Ta có thể ước lượng độ dài đầu ra rồi bảo đảm capacity trước khi append.

~~~java
public final class ReportLine {
    public static String build(
            String user,
            boolean active,
            int groupId) {

        int userLength = user == null ? 4 : user.length();
        int expectedLength =
                "user=".length() + userLength
                + ", active=".length() + String.valueOf(active).length()
                + ", group=".length() + String.valueOf(groupId).length();

        StringBuilder builder = new StringBuilder();
        builder.ensureCapacity(expectedLength);

        builder.append("user=");
        builder.append(user);
        builder.append(", active=");
        builder.append(active);
        builder.append(", group=");
        builder.append(groupId);

        return builder.toString();
    }

    public static void main(String[] args) {
        System.out.println(build("Lan", true, 12));
    }
}
~~~

Đây là ước lượng đơn giản để minh họa. Nếu dữ liệu có thể rất dài hoặc không tin cậy, cần giới hạn kích thước đầu vào và kiểm tra phép cộng để tránh yêu cầu dung lượng bất hợp lý.

Không nhất thiết phải gọi ensureCapacity trong mọi method dựng chuỗi. Nếu builder chỉ nối vài mảnh nhỏ, capacity mặc định thường đủ và lời gọi thêm không tạo lợi ích đáng kể. Ước lượng trước hữu ích hơn trong vòng lặp lớn hoặc khi kích thước kết quả đã biết tương đối rõ.

## 8. Cách tăng capacity là chi tiết implementation

Khi nội dung vượt capacity hiện tại, StringBuilder phải có đủ chỗ để tiếp tục append hoặc insert. API bảo đảm builder đáp ứng nhu cầu, nhưng không quy định một công thức tăng capacity cố định cho mọi phiên bản JVM.

Một số implementation có thể tăng theo công thức dựa trên capacity cũ và nhu cầu mới; implementation khác có thể thay đổi theo cách lưu trữ nội bộ. Vì vậy:

- Không viết logic phụ thuộc capacity tăng gấp đôi.
- Không giả định ensureCapacity(40) làm capacity đúng bằng 40.
- Không dùng capacity để suy ra số byte chính xác trong heap.
- Chỉ dựa vào hợp đồng: sau khi gọi thành công, capacity đáp ứng mức tối thiểu đã yêu cầu.

Nếu cần biết builder đã đáp ứng được một mức chứa hay chưa, đọc capacity sau lời gọi. Không cần quan sát capacity trong từng lần append của code nghiệp vụ.

## 9. setLength thay đổi nội dung, không chỉ thay đổi dung lượng

`setLength(newLength)` đặt độ dài nội dung. Nếu newLength nhỏ hơn length hiện tại, phần cuối bị cắt. Nếu newLength lớn hơn, builder được nối thêm các ký tự NUL có giá trị số 0 cho đến độ dài mới.

~~~java
StringBuilder builder = new StringBuilder("Java");

builder.setLength(2);
System.out.println(builder.toString()); // Ja

builder.setLength(5);
System.out.println(builder.length());   // 5
System.out.println((int) builder.charAt(4)); // 0
~~~

`setLength()` có thể làm length tăng nhưng không phải cách thay thế cho ensureCapacity. Khi tăng length, builder cũng cần có capacity đủ; implementation sẽ bảo đảm điều đó. Nếu muốn chỉ chuẩn bị chỗ trống mà chưa thay đổi nội dung, dùng ensureCapacity.

Không dùng setLength để tạo khoảng trống rồi giả định các vị trí mới đã chứa dữ liệu hợp lệ. Các vị trí mở rộng chứa ký tự NUL; nếu muốn nội dung khác, hãy ghi đè bằng setCharAt hoặc append/insert theo thiết kế.

## 10. Xóa nội dung không nhất thiết thu hồi capacity

Khi xóa một đoạn, length giảm. Capacity có thể giữ nguyên để tái sử dụng trong lần dựng nội dung kế tiếp.

~~~java
StringBuilder builder = new StringBuilder(128);
builder.append("a long temporary report");

builder.setLength(0);

System.out.println(builder.length());   // 0
System.out.println(builder.capacity()); // vẫn có thể là 128
~~~

Đặt length về 0 là cách tái sử dụng builder trong cùng một luồng xử lý khi phù hợp. Nó không đồng nghĩa bộ đệm được thu nhỏ hoặc bộ nhớ được trả ngay cho JVM.

Nếu một builder từng chứa dữ liệu rất lớn rồi được giữ lâu dài, capacity lớn có thể khiến nó tiếp tục giữ vùng lưu trữ đó. Cân nhắc bỏ tham chiếu builder hoặc dùng `trimToSize()` khi thật sự cần giảm dung lượng. Việc thu nhỏ có thể cần cấp phát và sao chép; không gọi trimToSize trong vòng lặp nóng sau mỗi lần xóa.

## 11. trimToSize và ensureCapacity phục vụ hai mục tiêu ngược nhau

`ensureCapacity(n)` bảo đảm có đủ chỗ cho nội dung dự kiến. `trimToSize()` đề nghị thu gọn phần lưu trữ dư; API không cam kết capacity mới phải bằng chính xác length.

| API | Mục tiêu | Khi cân nhắc |
| --- | --- | --- |
| `ensureCapacity(n)` | Chuẩn bị dung lượng ít nhất n | Trước khi nối một lượng dữ liệu lớn đã ước lượng |
| `trimToSize()` | Đề nghị thu gọn dung lượng dư | Sau giai đoạn dựng dữ liệu lớn, khi builder sẽ được giữ lâu |
| `setLength(0)` | Xóa nội dung logic | Tái sử dụng builder mà không cần tạo object mới |

Không nên gọi ensureCapacity và trimToSize liên tục xen kẽ. Nếu mỗi vòng đều thu nhỏ rồi lại tăng, chương trình có thể tạo thêm cấp phát và sao chép không cần thiết.

Đối với builder cục bộ chỉ tồn tại trong một method rồi chuyển thành String, thường không cần trimToSize. Hãy để vòng đời object kết thúc tự nhiên sau khi hoàn thành công việc.

## 12. length và capacity tính theo đơn vị UTF-16

StringBuilder lưu nội dung theo mô hình chuỗi Java. length và capacity được biểu diễn theo số đơn vị char UTF-16, không phải số Unicode code point, grapheme cluster hay byte.

Một ký tự nằm ngoài Basic Multilingual Plane thường cần hai đơn vị char (một cặp surrogate). Vì vậy, một ký tự người dùng nhìn thấy có thể làm length tăng 2.

~~~java
StringBuilder builder = new StringBuilder();
builder.appendCodePoint(0x1F600);

System.out.println(builder.length()); // 2 đơn vị UTF-16
System.out.println(Character.codePointCount(
        builder, 0, builder.length())); // 1 code point
~~~

`appendCodePoint(int)` và `Character.codePointCount(...)` có từ Java 5. Ví dụ minh họa sự khác nhau giữa đơn vị UTF-16 và code point. Nó không có nghĩa capacity là số byte vật lý của bộ đệm; cách lưu trữ nội bộ có thể thay đổi giữa các phiên bản JDK.

Nếu yêu cầu nghiệp vụ giới hạn số ký tự người dùng nhìn thấy, không dùng length làm thước đo trực tiếp. Hãy đếm code point hoặc grapheme cluster theo đúng yêu cầu hiển thị.

## 13. Ước lượng capacity từ dữ liệu đầu vào

Có thể tính trước dung lượng cần thiết khi biết các thành phần sẽ nối:

~~~java
String prefix = "user=";
String user = "linh";
String separator = ", active=";
String state = "true";

int expectedLength =
        prefix.length()
        + user.length()
        + separator.length()
        + state.length();

StringBuilder builder = new StringBuilder(expectedLength);
builder.append(prefix);
builder.append(user);
builder.append(separator);
builder.append(state);

System.out.println(builder.length() == expectedLength); // true
~~~

Ước lượng từ length của từng thành phần giúp tránh tính thiếu do dấu phân cách hoặc tiền tố. Nếu có phần nội dung được sinh ra động, có thể cộng thêm một mức dự phòng hợp lý.

Với đầu vào bên ngoài, cần đặt giới hạn kích thước để tránh cấp phát quá lớn. Nếu cộng các length có nguy cơ tràn số nguyên trong dữ liệu rất lớn, kiểm tra giới hạn trước khi tạo builder. Không dùng dữ liệu người dùng để yêu cầu một capacity khổng lồ mà không có chính sách giới hạn.

## 14. Dùng ensureCapacity trong vòng lặp

Nếu biết số phần tử và độ dài trung bình, có thể ước lượng kích thước đầu ra trước khi lặp:

~~~java
String[] names = { "An", "Binh", "Chi", "Dung" };

StringBuilder builder = new StringBuilder();
builder.ensureCapacity(names.length * 12);

for (int i = 0; i < names.length; i++) {
    if (i > 0) {
        builder.append(", ");
    }
    builder.append(names[i]);
}

System.out.println(builder.toString());
~~~

Ước lượng ở ví dụ dựa trên giả định mỗi tên không dài quá khoảng 10 đơn vị UTF-16 và thêm dấu phân cách. Nếu dữ liệu thực tế dài hơn, builder vẫn tự tăng capacity khi cần; ensureCapacity chỉ giảm khả năng phải mở rộng sớm.

Không nhất thiết phải tính chính xác tuyệt đối. Một ước lượng hợp lý thường đủ; tối ưu quá mức khiến code khó đọc và vẫn không bảo đảm tránh mọi lần mở rộng nếu dữ liệu vượt dự đoán.

## 15. Khi nào nên dùng StringBuilder và khi nào không cần tối ưu capacity?

StringBuilder phù hợp khi:

- Nối nhiều mảnh trong vòng lặp.
- Dựng văn bản qua nhiều bước.
- Nội dung thay đổi sau khi tạo.
- Muốn tái sử dụng một builder trong phạm vi xử lý có vòng đời rõ.
- Có thể ước lượng trước kích thước đầu ra để gọi constructor capacity hoặc ensureCapacity.

Không cần tối ưu capacity khi:

- Chỉ nối một vài chuỗi ngắn.
- Builder chỉ chứa một lượng dữ liệu nhỏ.
- Chưa có bằng chứng việc mở rộng bộ đệm là nút thắt.
- Việc tính capacity phức tạp hơn chi phí cấp phát có thể tiết kiệm.

Trong Java hiện đại, compiler và runtime có thể tối ưu một số biểu thức nối chuỗi bằng toán tử +. Vì vậy, không kết luận StringBuilder luôn nhanh hơn trong mọi tình huống. Với vòng lặp nối chuỗi lặp lại, builder thường là lựa chọn rõ ràng; với biểu thức nối ngắn, dùng + thường dễ đọc và có thể được compiler tối ưu.

## 16. StringBuilder không đồng bộ hóa giữa các thread

StringBuilder là mutable và không đồng bộ hóa các thao tác của nó. Không chia sẻ một instance giữa nhiều thread cùng sửa nội dung nếu không có cơ chế bảo vệ phù hợp.

Mẫu đơn giản là tạo builder cục bộ trong method:

~~~java
public String createMessage(String user) {
    StringBuilder builder = new StringBuilder(64);
    builder.append("Hello, ");
    builder.append(user);
    builder.append("!");
    return builder.toString();
}
~~~

Mỗi lời gọi có builder riêng nên không có nhiều thread cùng sửa một buffer. Nếu cần chia sẻ dữ liệu, thường nên chuyển kết quả thành String bất biến rồi công bố qua cơ chế đồng bộ thích hợp.

Không dùng ensureCapacity như một biện pháp thread-safety. Nó chỉ quản lý dung lượng; nó không khóa builder và không bảo đảm các thao tác append/insert đồng thời là an toàn.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách hiểu đúng |
| --- | --- | --- |
| Nghĩ length bằng capacity | Nhầm nội dung với dung lượng | length là nội dung; capacity là mức chứa hiện tại |
| Gọi ensureCapacity rồi mong length tăng | Nội dung không thay đổi | Dùng append, insert hoặc setLength để đổi length |
| Truyền số phần tử muốn thêm thay cho capacity tổng | Dự trù thiếu chỗ | Tính length hiện tại cộng phần dự kiến thêm |
| Giả định capacity sau ensureCapacity bằng đúng tham số | Phụ thuộc implementation | Chỉ dựa vào bảo đảm capacity ít nhất |
| Dựa vào công thức tăng buffer cụ thể | Có thể sai trên JDK khác | Thuật toán tăng không phải hợp đồng API |
| Nghĩ capacity là số byte | Ước lượng bộ nhớ sai | API tính theo đơn vị char UTF-16 |
| Nghĩ length là số ký tự hiển thị | Sai với surrogate pair và tổ hợp Unicode | Dùng code point/grapheme khi phù hợp |
| Xóa nội dung và mong capacity tự giảm | Builder vẫn giữ dung lượng đã cấp | Dùng trimToSize có cân nhắc hoặc bỏ object |
| Gọi trimToSize liên tục | Tăng cấp phát và sao chép | Chỉ thu nhỏ khi có lý do về vòng đời/bộ nhớ |
| Dùng setLength để đặt chỗ trống | Nội dung mới là NUL, không phải dữ liệu mong muốn | Dùng ensureCapacity để đặt trước dung lượng |
| Chia sẻ builder mutable giữa thread | Race condition và nội dung hỏng | Dùng builder riêng hoặc đồng bộ hóa |
| Cho đầu vào tùy ý quyết định capacity | Có thể cấp phát quá lớn | Giới hạn đầu vào và kiểm tra kích thước |

## 18. Bài tập thực hành

Một dịch vụ tạo chuỗi mô tả đơn hàng từ mã đơn, tên khách hàng, số mặt hàng và trạng thái. Kết quả có dạng:

`order=OD-102, customer=Lan, items=3, active=true`

**Câu hỏi:**

1. Viết code tạo kết quả bằng StringBuilder.
2. Sau khi append tiền tố `order=`, length thay đổi thế nào?
3. Nếu builder có length 20 và capacity 32, gọi ensureCapacity(40) có làm nội dung thay đổi không?
4. Nếu dự kiến nối thêm 50 đơn vị UTF-16 vào builder có length 20, nên yêu cầu capacity tối thiểu bao nhiêu?
5. Vì sao ensureCapacity(50) có thể chưa đủ trong tình huống câu 4?
6. Nếu gọi setLength(5) trên builder dài 20, điều gì xảy ra?
7. Nếu gọi setLength(25) trên builder dài 20, các vị trí mới chứa gì?
8. Nếu append một code point cần cặp surrogate, length tăng bao nhiêu?
9. Vì sao capacity không thể dùng để tính chính xác số byte của object?
10. Khi nào trimToSize có thể hữu ích và vì sao không nên gọi sau mỗi lần xóa?

### Đáp án định hướng

1. Tạo builder, append từng nhãn và giá trị, rồi gọi toString.
2. Length tăng bằng số đơn vị UTF-16 trong chuỗi tiền tố.
3. Không. ensureCapacity chỉ bảo đảm dung lượng ít nhất 40; length và nội dung giữ nguyên.
4. Ít nhất 70 đơn vị UTF-16.
5. Vì 50 là dung lượng tổng, trong khi nội dung sau khi nối cần 20 + 50 = 70.
6. Nội dung bị cắt còn 5 đơn vị UTF-16.
7. Năm vị trí mới được điền bằng ký tự NUL.
8. Hai đơn vị char UTF-16.
9. Capacity là đơn vị char theo hợp đồng API; bố cục object và cách lưu nội bộ phụ thuộc JVM/JDK.
10. Khi builder đã giữ capacity lớn và sẽ sống lâu; thu nhỏ có thể cấp phát/sao chép nên không nên lặp thường xuyên.

## 19. Checklist quản lý length và capacity

Trước khi tối ưu một đoạn dựng chuỗi, hãy kiểm tra:

1. **Nội dung:** length hiện tại và lượng dữ liệu sẽ thêm là bao nhiêu?
2. **Capacity ban đầu:** constructor mặc định có đủ cho trường hợp phổ biến không?
3. **Ước lượng:** có thể tính hoặc ước lượng kích thước tổng không?
4. **ensureCapacity:** tham số có phải capacity tổng tối thiểu không?
5. **Growth:** code có tránh phụ thuộc công thức tăng nội bộ không?
6. **Mutation:** thao tác nào thực sự thay đổi length?
7. **setLength:** có chủ ý với ký tự NUL khi mở rộng không?
8. **Unicode:** yêu cầu đang tính UTF-16 unit, code point hay grapheme cluster?
9. **Memory:** builder có giữ capacity lớn lâu hơn cần thiết không?
10. **trim:** có bằng chứng cần thu nhỏ và có tránh gọi lặp không?
11. **Concurrency:** builder có bị chia sẻ giữa các thread không?
12. **Input limits:** dữ liệu bên ngoài có thể khiến cấp phát quá lớn không?
13. **Performance:** đã đo trước khi thêm tối ưu capacity chưa?
14. **Tests:** kiểm tra chuỗi rỗng, nội dung dài, Unicode, xóa, setLength và capacity chưa?

`length()` cho biết số đơn vị UTF-16 đang có; `capacity()` cho biết dung lượng hiện tại; `ensureCapacity(n)` bảo đảm builder chứa được ít nhất n đơn vị mà không tự thêm nội dung. Hãy ước lượng dung lượng tổng từ nội dung hiện tại và phần dự kiến thêm, tránh phụ thuộc thuật toán tăng buffer, và chỉ tối ưu khi có lý do thực tế. Những nguyên tắc này vẫn áp dụng cho StringBuilder trong Java hiện đại.
