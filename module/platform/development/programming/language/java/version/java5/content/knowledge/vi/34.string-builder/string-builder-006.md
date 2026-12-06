# setLength và nội dung được mở rộng

## 1. Bối cảnh và mục tiêu

`StringBuilder` là chuỗi có thể thay đổi nội dung, được đưa vào Java 5 để xây dựng và chỉnh sửa văn bản mà không phải tạo một object `String` mới sau mỗi thao tác nối. Ngoài `append`, `insert`, `delete` và `replace`, phương thức `setLength(int)` cho phép thay đổi độ dài logic của buffer.

`setLength` có hai hành vi:

- Nếu độ dài mới nhỏ hơn độ dài hiện tại, phần ký tự ở cuối bị loại bỏ.
- Nếu độ dài mới lớn hơn độ dài hiện tại, buffer được mở rộng bằng ký tự NUL (U+0000, giá trị char bằng 0).

Điểm dễ nhầm là phần được thêm không phải dấu cách, không phải chuỗi chữ `"null"` và cũng không phải ký tự kết thúc chuỗi kiểu C. Đây là các ký tự thực sự nằm trong nội dung `StringBuilder`; `length()` tính chúng như các ký tự bình thường.

Sau bài học, bạn có thể:

- Dùng `setLength` để cắt, xóa toàn bộ hoặc mở rộng buffer.
- Phân biệt `length` với `capacity`.
- Đọc và thay các ký tự NUL được thêm khi mở rộng.
- Dùng `setLength(0)` để tái sử dụng builder và hiểu hệ quả giữ capacity.
- Tránh đưa NUL ngoài ý muốn vào log, file hoặc giao thức văn bản.
- Xử lý đúng UTF-16 khi cắt chuỗi có surrogate pair.

## 2. Cú pháp và hợp đồng của setLength

Chữ ký:

~~~java
void setLength(int newLength)
~~~

`newLength` là độ dài logic mới của chuỗi. Giá trị phải không âm; nếu truyền số âm, phương thức ném `IndexOutOfBoundsException`.

Ví dụ:

~~~java
StringBuilder builder = new StringBuilder("JavaBuilder");

builder.setLength(4);
System.out.println(builder);        // Java
System.out.println(builder.length()); // 4

builder.setLength(7);
System.out.println(builder.length()); // 7
~~~

Sau lần gọi đầu, các ký tự từ index 4 trở đi bị loại bỏ. Sau lần gọi thứ hai, builder có độ dài 7; ba vị trí mới được điền bằng ký tự NUL.

Phương thức không trả về builder. Nó sửa trực tiếp object hiện tại, vì vậy có thể nối tiếp các thao tác trên cùng instance.

## 3. Thu ngắn: loại bỏ phần cuối

Khi `newLength` nhỏ hơn `length()`, `setLength` giữ lại các ký tự ở chỉ số từ 0 đến `newLength - 1` và loại bỏ phần còn lại.

~~~java
StringBuilder message = new StringBuilder("Order-2026-READY");

message.setLength(10);

System.out.println(message);        // Order-2026
System.out.println(message.length()); // 10
~~~

Đây là cách cắt phần cuối đơn giản khi vị trí cắt đã được xác định. Nếu cần xóa một đoạn ở giữa, dùng `delete(start, end)`; nếu cần thay đoạn, dùng `replace(start, end, text)`.

### 3.1. Xóa toàn bộ nội dung nhưng giữ builder

`setLength(0)` đặt độ dài logic về 0:

~~~java
StringBuilder buffer = new StringBuilder(128);
buffer.append("request payload");

buffer.setLength(0);

System.out.println(buffer.length()); // 0
buffer.append("next request");
~~~

Cách này hữu ích khi một worker tuần tự xử lý nhiều bản ghi và muốn tái sử dụng builder. Nó không tạo một builder mới ở mỗi vòng lặp.

## 4. Mở rộng: các vị trí mới chứa ký tự NUL

Khi `newLength` lớn hơn độ dài hiện tại, `StringBuilder` mở rộng nội dung bằng ký tự NUL. Có thể quan sát bằng cách đọc từng ký tự:

~~~java
StringBuilder builder = new StringBuilder("AB");
builder.setLength(5);

System.out.println(builder.length()); // 5
System.out.println((int) builder.charAt(0)); // 65 ('A')
System.out.println((int) builder.charAt(1)); // 66 ('B')
System.out.println((int) builder.charAt(2)); // 0
System.out.println((int) builder.charAt(3)); // 0
System.out.println((int) builder.charAt(4)); // 0
~~~

Hai ký tự đầu vẫn là `A` và `B`. Ba vị trí được mở rộng có giá trị char bằng 0.

Có thể kiểm tra NUL bằng:

~~~java
if (builder.charAt(2) == (char) 0) {
    System.out.println("position 2 is NUL");
}
~~~

Không nên chỉ in builder rồi nhìn output để xác định nội dung đã mở rộng. NUL thường không hiển thị như một ký tự có hình dạng; một số terminal hoặc công cụ log có thể bỏ qua, hiển thị ký hiệu thay thế hoặc xử lý đặc biệt. Hãy kiểm tra `length()` và giá trị ký tự.

### 4.1. NUL không phải chuỗi "null"

Hai nội dung sau hoàn toàn khác nhau:

~~~java
StringBuilder nul = new StringBuilder("A");
nul.setLength(3); // A + U+0000 + U+0000

StringBuilder word = new StringBuilder("Anull");
~~~

Builder đầu có ba ký tự: `A` và hai ký tự NUL. Builder thứ hai có năm ký tự hiển thị: `A`, `n`, `u`, `l`, `l`.

NUL cũng không kết thúc nội dung của `StringBuilder`. Java lưu độ dài riêng; các ký tự sau NUL vẫn có thể được đọc và thay đổi bằng chỉ số.

### 4.2. NUL được giữ trong String tạo ra

`toString()` tạo một `String` chứa đúng nội dung hiện tại, kể cả ký tự NUL:

~~~java
StringBuilder builder = new StringBuilder("A");
builder.setLength(3);

String value = builder.toString();
System.out.println(value.length());       // 3
System.out.println(value.charAt(1) == 0); // true
System.out.println(value.indexOf("A"));   // 0
~~~

Nếu chuyển kết quả sang file, log, JSON, CSV hoặc giao thức text, NUL có thể làm dữ liệu khó đọc hoặc không hợp lệ theo quy ước của hệ thống đích. Chỉ mở rộng bằng `setLength` khi thực sự muốn có các code unit NUL; nếu muốn padding, hãy ghi rõ ký tự padding.

## 5. Điền các vị trí vừa mở rộng

Một cách dùng có chủ đích là cấp trước độ dài rồi gán giá trị cho từng vị trí bằng `setCharAt`:

~~~java
StringBuilder code = new StringBuilder("AB");
int oldLength = code.length();
int targetLength = 5;

code.setLength(targetLength);
for (int i = oldLength; i < targetLength; i++) {
    code.setCharAt(i, '0');
}

System.out.println(code); // AB000
~~~

Ở đây `setLength` tạo ba vị trí NUL, sau đó vòng lặp ghi đè từng vị trí bằng ký tự `'0'`. Kết quả không còn NUL.

Nếu mục tiêu là nối padding, cách rõ ràng hơn thường là append trực tiếp:

~~~java
StringBuilder code = new StringBuilder("AB");
while (code.length() < 5) {
    code.append('0');
}
~~~

Chọn `setLength` khi cần chuẩn bị một vùng có chỉ số cố định để ghi vào; chọn `append` khi chỉ cần nối thêm ký tự.

### 5.1. setCharAt chỉ ghi trong độ dài hiện tại

`setCharAt(index, ch)` yêu cầu `0 <= index < length()`. Không thể gọi `setCharAt` ở vị trí nằm ngoài độ dài hiện tại chỉ vì capacity còn dư.

~~~java
StringBuilder builder = new StringBuilder(20);
builder.setCharAt(0, 'X'); // Lỗi: length vẫn bằng 0

builder.setLength(1);
builder.setCharAt(0, 'X'); // Hợp lệ
~~~

Capacity là vùng chứa có thể cấp phát; nó không tự biến các index ngoài length thành ký tự có thể truy cập.

## 6. length và capacity là hai khái niệm khác nhau

- `length()` là số ký tự logic hiện có trong builder.
- `capacity()` là số ký tự builder có thể chứa trước khi cần mở rộng vùng lưu trữ nội bộ.

Ví dụ:

~~~java
StringBuilder builder = new StringBuilder(32);
builder.append("ABC");

System.out.println(builder.length());   // 3
System.out.println(builder.capacity()); // ít nhất 32

builder.setLength(10);
System.out.println(builder.length());   // 10
System.out.println(builder.capacity()); // vẫn ít nhất 32
~~~

Nếu đặt `newLength` lớn hơn capacity hiện tại, builder sẽ tự tăng capacity để chứa nội dung mới. Quy tắc tăng cụ thể là chi tiết triển khai; không dựa vào một công thức tăng cố định. Sau mọi thao tác, capacity luôn đủ chứa length.

`ensureCapacity(minimumCapacity)` chỉ yêu cầu vùng lưu trữ đủ lớn; nó không thay đổi length và không thêm ký tự NUL:

~~~java
StringBuilder builder = new StringBuilder();
builder.ensureCapacity(100);

System.out.println(builder.length()); // 0
~~~

Phân biệt:

| Phương thức | Thay đổi length? | Thay đổi nội dung logic? |
| --- | --- | --- |
| `setLength(n)` | Có | Có; cắt hoặc thêm NUL. |
| `ensureCapacity(n)` | Không | Không. |
| `append(value)` | Có | Nối giá trị vào cuối. |
| `setCharAt(i, ch)` | Không | Thay một ký tự trong phạm vi length. |

## 7. Mẫu dùng thực tế

### 7.1. Tái sử dụng buffer khi tạo nhiều dòng

Một worker có thể dùng một builder để tạo nhiều dòng đầu ra:

~~~java
StringBuilder line = new StringBuilder(128);

for (int i = 1; i <= 3; i++) {
    line.setLength(0);
    line.append("item-");
    line.append(i);
    line.append(",status=READY");

    writeLine(line.toString());
}
~~~

`setLength(0)` xóa nội dung logic trước khi tạo dòng tiếp theo. Nếu buffer đã có capacity phù hợp, builder có thể tái sử dụng vùng lưu trữ mà không cần cấp phát buffer mới cho từng vòng. Tuy vậy, `toString()` vẫn tạo một `String` kết quả độc lập.

### 7.2. Tạo vùng ký tự có độ dài cố định

Một số định dạng nội bộ cần vùng ký tự cố định để điền theo index:

~~~java
StringBuilder record = new StringBuilder();
record.setLength(8);

for (int i = 0; i < record.length(); i++) {
    record.setCharAt(i, ' ');
}

record.setCharAt(0, 'A');
record.setCharAt(1, 'B');
record.setCharAt(7, 'Z');
~~~

Sau vòng lặp, toàn bộ vị trí đã được thay NUL bằng dấu cách trước khi ghi các field. Nếu bỏ bước điền, các vị trí chưa gán vẫn chứa NUL.

Với dữ liệu truyền qua mạng hoặc file có layout byte cố định, `StringBuilder` không thay thế buffer byte/charset encoder. Độ dài ký tự không đồng nghĩa độ dài byte sau khi encode UTF-8 hoặc charset khác.

## 8. Cẩn thận với Unicode và surrogate pair

`StringBuilder` lưu nội dung theo UTF-16. `length()` và `setLength(int)` làm việc trên số code unit `char`, không phải số Unicode code point hay số ký tự người dùng nhìn thấy.

Một ký tự ngoài Basic Multilingual Plane được biểu diễn bằng một cặp surrogate gồm hai code unit. Nếu cắt giữa cặp, chuỗi có thể còn surrogate đơn lẻ:

~~~java
StringBuilder text = new StringBuilder("A😀B");
System.out.println(text.length()); // 4 code units

text.setLength(2); // Giữ A và high surrogate, cắt low surrogate
~~~

Kết quả không còn một cặp surrogate hợp lệ cho emoji ban đầu. Nếu cần cắt theo số code point, tính vị trí UTF-16 bằng `offsetByCodePoints` trước:

~~~java
StringBuilder text = new StringBuilder("A😀B");
int codePointsToKeep = 2;
int end = text.offsetByCodePoints(0, codePointsToKeep);
text.setLength(end);
~~~

Trong ví dụ, hai code point đầu là `A` và emoji; `offsetByCodePoints` trả vị trí UTF-16 ngay sau cặp surrogate đó. Với thao tác cắt theo grapheme cluster (ví dụ chữ có dấu kết hợp hoặc emoji ghép), code point vẫn chưa đủ; cần thư viện xử lý grapheme phù hợp.

## 9. Lỗi đầu vào và các giới hạn index

Không thể đặt length âm:

~~~java
StringBuilder builder = new StringBuilder("data");
builder.setLength(-1); // Ném IndexOutOfBoundsException
~~~

Ngoài ra:

- `charAt(index)` chỉ hợp lệ khi index nằm trong `[0, length())`.
- `setCharAt(index, ch)` có cùng giới hạn index.
- `getChars(srcBegin, srcEnd, dst, dstBegin)` yêu cầu khoảng nguồn nằm trong length và vùng đích đủ chỗ.
- `setLength(0)` hợp lệ và để lại builder rỗng.
- Mở rộng length không tự điền dấu cách hay giá trị mặc định nghiệp vụ; nó điền NUL.

Nếu length được tính từ dữ liệu bên ngoài, hãy kiểm tra giới hạn nghiệp vụ trước khi gọi `setLength`. Một giá trị lớn bất thường có thể buộc builder cấp phát vùng nhớ lớn và gây áp lực bộ nhớ.

## 10. Thread safety và quyền sở hữu builder

`StringBuilder` không thread-safe. `setLength`, `append` và `setCharAt` đều thay đổi cùng trạng thái nội bộ; nếu nhiều thread thao tác một instance đồng thời, nội dung và length có thể không còn như mong đợi.

Quy tắc thiết kế đơn giản:

- Tạo builder cục bộ trong phương thức hoặc cho từng tác vụ.
- Không đưa builder đang được sửa cho thread khác đọc.
- Chỉ công bố `toString()` sau khi hoàn tất việc xây dựng.
- Nếu thật sự cần chia sẻ một buffer mutable, phải đồng bộ toàn bộ chuỗi thao tác; thông thường nên tránh chia sẻ.

`StringBuffer` có đồng bộ hóa các phương thức và vẫn là API Java hợp lệ, nhưng không nên chuyển sang nó chỉ theo thói quen nếu builder có thể thuộc sở hữu riêng của một thread. Chọn cấu trúc theo mô hình chia sẻ thực tế.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Mở rộng length thêm dấu cách. | `setLength` điền ký tự NUL (U+0000). |
| NUL giống chuỗi chữ `"null"`. | NUL là một code unit có giá trị 0; chuỗi `"null"` có bốn ký tự thường. |
| NUL kết thúc nội dung builder. | Builder lưu length riêng; ký tự sau NUL vẫn tồn tại và có thể truy cập. |
| Capacity bằng length. | Capacity là sức chứa; length là số ký tự logic. |
| ensureCapacity làm tăng length. | Nó chỉ yêu cầu vùng lưu trữ, không thêm nội dung. |
| setCharAt có thể ghi vào mọi index nhỏ hơn capacity. | Index phải nằm trong phạm vi length hiện tại. |
| setLength(0) giải phóng toàn bộ buffer. | Nó đặt length về 0; capacity có thể vẫn được giữ để tái sử dụng. |
| Cắt theo length luôn giữ nguyên ký tự Unicode. | length tính UTF-16 code unit; có thể cắt giữa surrogate pair. |
| Có thể dùng nội dung vừa mở rộng làm payload text an toàn. | NUL có thể không phù hợp log, file hoặc giao thức đích; cần chủ động xử lý. |
| StringBuilder an toàn khi chia sẻ giữa nhiều thread. | StringBuilder mutable và không thread-safe. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Builder có nội dung `"HELLO"`. Gọi `setLength(2)` thì kết quả là gì?

**Đáp án:** Nội dung logic còn `"HE"` và length bằng 2.

**Câu 2.** Builder có nội dung `"AB"`. Gọi `setLength(4)` thì hai vị trí mới chứa gì?

**Đáp án:** Hai ký tự NUL (U+0000), không phải dấu cách hoặc chữ `"null"`.

**Câu 3.** Làm thế nào kiểm tra vị trí mở rộng có phải NUL?

**Đáp án:** Đọc bằng `charAt(index)` và so sánh với `(char) 0`.

**Câu 4.** `setLength(0)` có đặt capacity về 0 không?

**Đáp án:** Không. Nó đặt length về 0; capacity hiện có thường vẫn được giữ.

**Câu 5.** `ensureCapacity(100)` có làm builder chứa 100 ký tự không?

**Đáp án:** Không. Nó chỉ yêu cầu capacity tối thiểu; length và nội dung không đổi.

**Câu 6.** Vì sao không nên cắt emoji bằng cách giảm length tùy ý một code unit?

**Đáp án:** Emoji ngoài BMP dùng surrogate pair; cắt giữa cặp tạo surrogate không ghép đôi. Dùng `offsetByCodePoints` nếu cần cắt theo code point.

**Câu 7.** Có nên dùng chung một StringBuilder cho nhiều worker?

**Đáp án:** Không nếu không có đồng bộ rõ ràng. Nên cấp builder riêng cho từng tác vụ hoặc thread.

## Ghi nhớ

`StringBuilder.setLength(n)` thay đổi độ dài logic: cắt phần cuối nếu n nhỏ hơn length, hoặc thêm ký tự NUL (U+0000) nếu n lớn hơn. NUL là nội dung thật, không phải dấu cách, chữ `"null"` hay ký tự kết thúc chuỗi. `setLength(0)` hữu ích để tái sử dụng builder nhưng không tự giải phóng capacity; `ensureCapacity` chỉ dự trữ sức chứa mà không tăng length. Các index của `setCharAt` phải nằm trong length. Vì StringBuilder làm việc theo UTF-16 code unit, hãy tránh cắt giữa surrogate pair và không chia sẻ một instance mutable giữa nhiều thread.

### Tài liệu tham khảo

- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): hợp đồng `setLength`, `length`, `capacity` và thao tác ký tự.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): UTF-16, surrogate và thao tác theo code point.
