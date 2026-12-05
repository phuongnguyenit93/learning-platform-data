# insert, delete, deleteCharAt và replace

## 1. Bốn thao tác chỉnh sửa nội dung StringBuilder

`StringBuilder` là chuỗi ký tự có thể thay đổi nội dung. Khác với `String` bất biến, một instance `StringBuilder` cho phép chèn, xóa hoặc thay thế một vùng ký tự ngay trên cùng đối tượng. Điều này hữu ích khi tạo văn bản theo từng bước, xây dựng báo cáo, thông báo hoặc xử lý một đoạn văn bản cần chỉnh sửa nhiều lần.

Bốn phương thức thường dùng:

- `insert(offset, value)` chèn dữ liệu tại một vị trí.
- `delete(start, end)` xóa một vùng ký tự.
- `deleteCharAt(index)` xóa ký tự tại một vị trí.
- `replace(start, end, text)` thay thế một vùng bằng chuỗi mới.

Các phương thức này thay đổi chính builder và trả về tham chiếu đến builder đó, nên có thể nối chuỗi lời gọi. Chúng dùng chỉ số theo đơn vị `char` của Java (UTF-16 code unit), với quy tắc biên khác nhau giữa offset, index và range.

Bài thuộc chương **StringBuilder** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào hợp đồng của từng phương thức, overload thực dụng, phạm vi chỉ số, xử lý null, lỗi biên, Unicode, cách nối các thao tác và những tình huống nên dùng API chuẩn trong Java hiện đại. `StringBuilder` được đưa vào từ Java 5 và vẫn là lựa chọn phù hợp cho việc dựng chuỗi trong một luồng thực thi.

## 2. StringBuilder thay đổi tại chỗ và trả về chính nó

Ví dụ:

~~~java
StringBuilder text = new StringBuilder("Java");

text.insert(4, " SE");
text.delete(4, 7);
text.append(" 5");

System.out.println(text); // Java 5
~~~

Các lời gọi `insert`, `delete` và `append` sửa nội dung builder. Không cần tạo một biến mới cho từng kết quả.

Các phương thức chỉnh sửa trả về chính instance đang được thay đổi:

~~~java
StringBuilder text = new StringBuilder("Hello");

StringBuilder same = text.insert(5, " Java");

System.out.println(same == text); // true
~~~

Điều này cho phép method chaining:

~~~java
StringBuilder message = new StringBuilder()
    .append("Order")
    .append(' ')
    .insert(6, "#")
    .append("-2026");
~~~

Kết quả:

~~~text
Order #-2026
~~~

Ví dụ chaining chỉ nhằm minh họa việc trả về cùng builder; trong ứng dụng, hãy chọn vị trí chèn sao cho nội dung đúng với yêu cầu. Khi cần một chuỗi bất biến để trả ra ngoài, gọi `toString()` sau khi hoàn tất chỉnh sửa.

## 3. Quy tắc chỉ số và vùng [start, end)

Trước khi dùng bốn phương thức, cần hiểu cách đánh chỉ số:

- Chỉ số ký tự bắt đầu từ `0`.
- `length()` là số đơn vị `char` hiện có.
- Offset chèn nằm trong khoảng từ `0` đến `length()`, bao gồm cả cuối chuỗi.
- Range xóa/thay thế dùng biên đầu `start` và biên cuối `end` không bao gồm (end-exclusive).
- Chỉ số của `deleteCharAt` phải trỏ tới một vị trí ký tự đang tồn tại, nên nhỏ hơn `length()`.

Ví dụ chuỗi `ABCDE`:

~~~text
Ký tự:    A   B   C   D   E
Index:    0   1   2   3   4
Boundary: 0   1   2   3   4   5
~~~

Range `[1, 4)` bao gồm `B`, `C`, `D` và không bao gồm `E`.

~~~java
StringBuilder text = new StringBuilder("ABCDE");

text.delete(1, 4);

System.out.println(text); // AE
~~~

Hãy phân biệt index của ký tự với boundary giữa các ký tự. `insert` nhận boundary, trong khi `deleteCharAt` nhận index của một ký tự. `delete` và `replace` nhận hai boundary tạo thành một range.

## 4. insert(offset, value): chèn tại một boundary

`insert` chèn dữ liệu ngay trước ký tự ở `offset`. Nếu `offset == length()`, dữ liệu được nối vào cuối. Nếu `offset == 0`, dữ liệu được chèn vào đầu.

~~~java
StringBuilder text = new StringBuilder("Java");

text.insert(0, "Learn ");
text.insert(text.length(), " SE");

System.out.println(text); // Learn Java SE
~~~

Với nội dung ban đầu `Java`:

- `insert(0, "Learn ")` tạo `Learn Java`.
- `insert(length(), " SE")` nối ` SE` vào cuối.

Offset hợp lệ từ `0` đến `length()`:

| Offset | Vị trí chèn |
|---:|---|
| `0` | Trước ký tự đầu tiên |
| `1` | Giữa ký tự thứ nhất và thứ hai |
| `length() - 1` | Trước ký tự cuối |
| `length()` | Sau ký tự cuối |

Offset âm hoặc lớn hơn `length()` sẽ gây `IndexOutOfBoundsException`.

### Chèn vào giữa chuỗi

~~~java
StringBuilder path = new StringBuilder("/api/users");

path.insert(4, "/v2");

System.out.println(path); // /api/v2/users
~~~

Không cần tạo substring rồi nối hai phía. Chèn trực tiếp thể hiện ý định sửa tại vị trí rõ ràng hơn.

## 5. Các overload insert thường dùng

`StringBuilder` có nhiều overload để chèn kiểu dữ liệu và vùng ký tự khác nhau:

| Dạng phương thức | Công dụng |
|---|---|
| `insert(int, String)` | Chèn chuỗi |
| `insert(int, CharSequence)` | Chèn một chuỗi ký tự tổng quát |
| `insert(int, CharSequence, int, int)` | Chèn một range của CharSequence |
| `insert(int, char[])` | Chèn toàn bộ mảng ký tự |
| `insert(int, char[], int, int)` | Chèn một đoạn của mảng ký tự |
| `insert(int, char)` | Chèn một ký tự |
| `insert(int, boolean)` | Chèn biểu diễn boolean |
| `insert(int, int)` / `insert(int, long)` | Chèn số nguyên |
| `insert(int, float)` / `insert(int, double)` | Chèn số thực |
| `insert(int, Object)` | Chèn biểu diễn chuỗi của object |

Ví dụ:

~~~java
StringBuilder text = new StringBuilder("ID:");

text.insert(text.length(), ' ');
text.insert(text.length(), 105);
text.insert(text.length(), " active");

System.out.println(text); // ID: 105 active
~~~

Các overload số chuyển giá trị sang dạng văn bản theo quy tắc tương ứng. Nếu cần format số theo locale, độ rộng hoặc precision, hãy định dạng riêng bằng Formatter rồi chèn chuỗi kết quả.

### Chèn một đoạn CharSequence

~~~java
StringBuilder text = new StringBuilder("Java");
StringBuilder suffix = new StringBuilder(" concurrency");

text.insert(text.length(), suffix, 2, 9);

System.out.println(text); // Javaoncurre
~~~

Range nguồn của overload này cũng có biên `start` inclusive và `end` exclusive. Cần kiểm tra range trên CharSequence nguồn, độc lập với offset đích của builder.

## 6. insert với null và mảng ký tự

Một số overload biểu diễn null thành chữ `null`, nhưng overload nhận mảng ký tự có quy tắc khác:

- `insert(offset, (String) null)` chèn bốn ký tự `null`.
- `insert(offset, (Object) null)` chèn biểu diễn `null`.
- `insert(offset, (CharSequence) null)` chèn biểu diễn `null`.
- `insert(offset, (char[]) null)` ném `NullPointerException`.

Ví dụ ép kiểu để thể hiện rõ overload:

~~~java
StringBuilder text = new StringBuilder("value=");

text.insert(text.length(), (String) null);

System.out.println(text); // value=null
~~~

Literal `null` có thể làm lời gọi overload trở nên mơ hồ vì nhiều overload nhận kiểu tham chiếu. Khi muốn biểu diễn một loại cụ thể, hãy ép kiểu tường minh.

Đối với dữ liệu nghiệp vụ, đừng mặc định chuỗi `null` là cách hiển thị thân thiện. Hãy quyết định trước liệu null có hợp lệ hay cần placeholder như `(chưa có)`.

## 7. delete(start, end): xóa một range

`delete(start, end)` xóa các ký tự từ `start` đến trước `end`.

~~~java
StringBuilder text = new StringBuilder("Hello World");

text.delete(5, 6);

System.out.println(text); // HelloWorld
~~~

Range `[5, 6)` chỉ chứa dấu cách tại index `5`.

Ví dụ xóa phần mở đầu:

~~~java
StringBuilder text = new StringBuilder("DEBUG: request accepted");

text.delete(0, 7);

System.out.println(text); // request accepted
~~~

`delete` hữu ích khi cần bỏ một đoạn đã biết vị trí, như prefix, suffix hoặc phần nội dung nằm giữa hai boundary.

### Range rỗng

Nếu `start == end`, range không chứa ký tự nào nên nội dung không thay đổi:

~~~java
StringBuilder text = new StringBuilder("Java");

text.delete(2, 2);

System.out.println(text); // Java
~~~

### Biên cuối vượt length

Theo hợp đồng của `StringBuilder.delete`, nếu `end` lớn hơn `length()`, phần cuối được giới hạn về `length()`. Điều này cho phép xóa đến hết chuỗi mà không cần tự tính boundary cuối, miễn `start` vẫn hợp lệ.

~~~java
StringBuilder text = new StringBuilder("Java");

text.delete(2, 100);

System.out.println(text); // Ja
~~~

`start` âm, `start` lớn hơn `length()` hoặc `start > end` sẽ gây `StringIndexOutOfBoundsException` (là một dạng `IndexOutOfBoundsException`). Không dựa vào việc `end` được giới hạn để bỏ qua validation của `start`.

## 8. deleteCharAt(index): xóa ký tự tại một vị trí

`deleteCharAt(index)` xóa ký tự tại index được chỉ định:

~~~java
StringBuilder text = new StringBuilder("Javva");

text.deleteCharAt(3);

System.out.println(text); // Java
~~~

Index hợp lệ từ `0` đến `length() - 1`. Gọi với index âm hoặc index bằng `length()` sẽ gây `IndexOutOfBoundsException`.

Phân biệt:

- `delete(start, end)` xóa một range, có thể xóa nhiều ký tự hoặc không xóa ký tự nào.
- `deleteCharAt(index)` xóa ký tự tại một vị trí cụ thể.

Ví dụ xóa dấu phân cách cuối nếu có:

~~~java
StringBuilder tags = new StringBuilder("java,concurrency,");

if (tags.length() > 0
        && tags.charAt(tags.length() - 1) == ',') {
    tags.deleteCharAt(tags.length() - 1);
}

System.out.println(tags); // java,concurrency
~~~

Điều kiện kiểm tra length trước giúp tránh truy cập index `-1` khi builder rỗng.

## 9. replace(start, end, str): thay thế một range

`replace(start, end, str)` xóa range `[start, end)` rồi chèn chuỗi `str` vào vị trí `start`.

~~~java
StringBuilder text = new StringBuilder("Hello Java");

text.replace(6, 10, "World");

System.out.println(text); // Hello World
~~~

Độ dài chuỗi thay thế không cần bằng độ dài range cũ:

~~~java
StringBuilder text = new StringBuilder("status=OLD");

text.replace(7, 10, "ACTIVE");

System.out.println(text); // status=ACTIVE
~~~

`replace` phù hợp khi đã biết chính xác boundary cần thay. Nó không tìm kiếm mọi lần xuất hiện của một chuỗi con và không hỗ trợ biểu thức chính quy. Nếu cần thay mọi occurrence theo pattern, hãy dùng API tìm kiếm/thay thế phù hợp trên `String` hoặc thư viện xử lý văn bản.

### Range rỗng và thay ở cuối

Nếu `start == end`, `replace` chèn chuỗi mới tại boundary đó:

~~~java
StringBuilder text = new StringBuilder("Java");

text.replace(4, 4, " SE");

System.out.println(text); // Java SE
~~~

Có thể dùng `insert` để diễn đạt ý định chèn rõ hơn; ví dụ này cho thấy quan hệ giữa hai thao tác.

Nếu `end` lớn hơn `length()`, range được giới hạn đến cuối chuỗi, tương tự `delete`. `start` phải nằm trong `[0, length()]` và không được lớn hơn `end`.

## 10. replace với null

Nếu `str` truyền vào `replace` là null, `StringBuilder` chèn biểu diễn chuỗi `null` vào range:

~~~java
StringBuilder text = new StringBuilder("name=unknown");

text.replace(5, text.length(), null);

System.out.println(text); // name=null
~~~

Đây là quy tắc chuyển đổi giá trị null thành chuỗi, không phải cách xử lý null theo nghiệp vụ. Nếu field bắt buộc phải có giá trị, hãy validate trước khi gọi `replace`.

Để code rõ ràng hơn, có thể chuẩn hóa giá trị thay thế:

~~~java
String displayName = null;

String replacement = displayName == null
    ? "(chưa cập nhật)"
    : displayName;

StringBuilder text = new StringBuilder("name=unknown");
text.replace(5, text.length(), replacement);
~~~

Khi đó nội dung kết quả thể hiện đúng ý nghĩa nghiệp vụ thay vì để chữ `null` xuất hiện ngoài dự kiến.

## 11. Kết hợp insert, delete, deleteCharAt và replace

Bốn phương thức có thể phối hợp để chỉnh sửa một văn bản theo từng bước. Ví dụ chuẩn hóa một nhãn:

~~~java
StringBuilder label = new StringBuilder("user:  alice  ");

label.delete(5, 7);       // bỏ hai dấu cách sau dấu :
label.delete(label.length() - 2, label.length()); // bỏ hai dấu cách cuối
label.replace(5, 10, "Alice");
label.insert(0, "[").append("]");

System.out.println(label); // [user:Alice]
~~~

Mỗi thao tác thay đổi length, vì vậy các index tính từ nội dung cũ có thể không còn đúng sau thao tác trước. Cần tính boundary từ trạng thái hiện tại của builder hoặc thực hiện chỉnh sửa từ phải sang trái khi có nhiều range độc lập dựa trên cùng một chuỗi ban đầu.

### Chỉnh sửa nhiều range từ phải sang trái

Nếu có danh sách các range trong chuỗi gốc và việc xóa range bên trái làm dịch index của range bên phải, cách dễ kiểm soát là xử lý range có index lớn trước:

~~~java
StringBuilder text = new StringBuilder("A--B--C--D");

// Xóa dấu phân cách từ phải sang trái.
text.delete(7, 9);
text.delete(4, 6);
text.delete(1, 3);

System.out.println(text); // ABCD
~~~

Khi xóa từ phải sang trái, các vị trí ở bên trái chưa bị dịch bởi thao tác xóa bên phải. Nếu xử lý từ trái sang phải, phải cập nhật lại các index sau mỗi lần chỉnh sửa.

## 12. Chọn insert, delete, deleteCharAt hay replace?

| Nhu cầu | Phương thức | Lý do |
|---|---|---|
| Chèn prefix/suffix hoặc nội dung giữa chuỗi | `insert` | Nhận một boundary và dữ liệu mới |
| Xóa một đoạn theo hai boundary | `delete` | Biểu đạt range `[start, end)` |
| Xóa một ký tự tại index đã biết | `deleteCharAt` | Diễn đạt thao tác một vị trí |
| Thay một đoạn bằng nội dung mới | `replace` | Kết hợp xóa range và chèn replacement |
| Thay mọi occurrence theo pattern | API tìm/thay thế khác | `StringBuilder.replace` không phải regex replacement |
| Dựng chuỗi mới từ các phần | `append` | Nối ở cuối đơn giản hơn |

Không dùng `replace` để tìm một từ theo nội dung. Trước tiên phải xác định index của đoạn cần thay bằng thao tác tìm kiếm, sau đó mới gọi `replace`.

Ví dụ tìm rồi thay một occurrence đầu tiên:

~~~java
StringBuilder text = new StringBuilder("Java is old; Java is useful");

int index = text.indexOf("old");

if (index >= 0) {
    text.replace(index, index + "old".length(), "modern");
}

System.out.println(text);
~~~

`indexOf` trả về `-1` nếu không tìm thấy; cần kiểm tra trước khi tạo range.

## 13. Index UTF-16 và ký tự Unicode bổ sung

Các index của `StringBuilder` dựa trên đơn vị `char` UTF-16, không phải số code point hoặc số grapheme mà người dùng nhìn thấy. Một ký tự Unicode ngoài Basic Multilingual Plane có thể được biểu diễn bằng một cặp surrogate gồm hai `char`.

Ví dụ:

~~~java
String emoji = "\uD83D\uDE00";
StringBuilder text = new StringBuilder("A" + emoji + "B");

System.out.println(text.length()); // 4 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
~~~

Độ dài là 4 `char`: `A`, high surrogate, low surrogate, `B`; nhưng có 3 code point.

Khi tính index để chèn hoặc thay thế:

- Không nhầm số code point với index `StringBuilder`.
- Không cắt đôi một cặp surrogate nếu mục tiêu là giữ nguyên ký tự Unicode bổ sung.
- Nếu cần di chuyển theo code point, dùng `offsetByCodePoints`.
- Nếu xử lý văn bản theo grapheme cluster (ví dụ một ký tự hiển thị gồm base character và combining mark), cần thư viện/logic Unicode phù hợp; một code point vẫn có thể chưa tương ứng một ký tự người dùng nhìn thấy.

Theo hợp đồng API, nếu index của `deleteCharAt` trỏ tới high surrogate mở đầu một cặp surrogate hợp lệ, phương thức xóa cả hai `char` tạo nên supplementary character đó. Dù vậy, các index vẫn là UTF-16 code unit; khi thao tác theo range bằng `delete` hoặc `replace`, hãy chọn boundary không cắt đôi cặp surrogate nếu muốn giữ nguyên ký tự Unicode bổ sung. Không dùng index lấy từ số ký tự hiển thị trong giao diện để truyền thẳng vào builder nếu chưa chuyển đổi đúng hệ chỉ số.

## 14. Lỗi biên và cách phòng tránh

Các phương thức chỉnh sửa có thể ném `IndexOutOfBoundsException` hoặc lớp con cụ thể khi index/range không hợp lệ.

Các tình huống cần kiểm tra:

| Phương thức | Điều kiện cần bảo đảm |
|---|---|
| `insert(offset, value)` | `0 <= offset <= length()` |
| `delete(start, end)` | `0 <= start <= length()` và `start <= end`; end lớn hơn length được giới hạn |
| `deleteCharAt(index)` | `0 <= index < length()` |
| `replace(start, end, str)` | `0 <= start <= length()` và `start <= end`; end lớn hơn length được giới hạn |

Ví dụ helper xóa một range có kiểm tra:

~~~java
static void removeRange(
        StringBuilder text,
        int start,
        int end) {

    if (start < 0 || start > text.length()
            || end < start) {
        throw new IllegalArgumentException(
            "Range không hợp lệ"
        );
    }

    text.delete(start, end);
}
~~~

Helper này chủ động từ chối `end < start` và `start` ngoài phạm vi. `StringBuilder.delete` vẫn xử lý việc giới hạn `end` lớn hơn length theo hợp đồng của nó.

Không nên bắt `IndexOutOfBoundsException` rồi bỏ qua trong mọi trường hợp. Nếu index được tính từ dữ liệu nghiệp vụ, lỗi thường cho thấy logic tính vị trí cần được sửa. Validate ở ranh giới nơi index được tạo giúp lỗi dễ chẩn đoán hơn.

## 15. Hiệu năng và cách tránh tính index cũ

`StringBuilder` được thiết kế để sửa nội dung mà không tạo một chuỗi mới sau mỗi thao tác. Tuy nhiên, mỗi lần chèn hoặc xóa ở giữa có thể phải dịch chuyển phần ký tự phía sau vị trí đó. Chèn/xóa nhiều lần ở đầu chuỗi lớn có thể tốn chi phí đáng kể.

Một số cách làm:

- Nếu chỉ nối vào cuối, dùng `append` thay vì `insert(length(), value)` để thể hiện ý định.
- Nếu biết kích thước dự kiến, cân nhắc constructor có capacity hoặc `ensureCapacity`.
- Khi chỉnh sửa nhiều range theo index gốc, xử lý từ phải sang trái.
- Tránh gọi `toString()` sau mỗi lần chỉnh sửa trong vòng lặp nếu chưa cần kết quả bất biến.
- Tính index từ builder hiện tại sau các thao tác làm thay đổi length.
- Đo hiệu năng bằng workload thực tế trước khi tối ưu.

Không mặc định `insert` hoặc `delete` luôn nhanh hơn nối chuỗi. Hiệu quả phụ thuộc vị trí chỉnh sửa, độ dài dữ liệu và số lần dịch chuyển nội dung.

## 16. StringBuilder có an toàn khi nhiều thread cùng sửa không?

`StringBuilder` không thread-safe. Hai thread cùng gọi `insert`, `delete` hoặc `replace` trên một instance mà không đồng bộ có thể làm nội dung sai hoặc quan sát trạng thái không nhất quán.

Nếu builder chỉ được một thread sở hữu trong suốt quá trình dựng chuỗi, không cần thêm khóa. Đây là cách dùng thông thường và hiệu quả.

Nếu nhiều thread cần cập nhật chung:

- Ưu tiên mỗi thread dựng nội dung riêng rồi ghép kết quả sau.
- Nếu thật sự cần một buffer mutable được nhiều thread truy cập, đồng bộ toàn bộ chuỗi thao tác liên quan.
- `StringBuffer` là lựa chọn đồng bộ hóa ở mức phương thức, nhưng không tự làm một chuỗi nhiều lời gọi trở thành giao dịch nguyên tử.
- Với dữ liệu chia sẻ phức tạp, thiết kế ownership và điểm công bố kết quả rõ ràng.

Không chỉ đồng bộ từng lời gọi `insert` mà bỏ qua quan hệ giữa việc tính index, đọc nội dung và cập nhật tiếp theo. Một thao tác nghiệp vụ gồm nhiều bước cần một vùng đồng bộ chung nếu các bước phải nhất quán với nhau.

## 17. Ví dụ thực hành: dựng và chỉnh sửa đường dẫn API

Ví dụ tạo một đường dẫn từ các phần rồi chèn phiên bản, xóa dấu `/` thừa và thay tên tài nguyên:

~~~java
public final class ApiPathBuilder {

    public static String build(
            String resource,
            String id) {

        if (resource == null || resource.length() == 0) {
            throw new IllegalArgumentException(
                "resource là bắt buộc"
            );
        }

        StringBuilder path = new StringBuilder("/api/");
        path.append(resource);

        if (id != null && id.length() > 0) {
            path.insert(path.length(), "/");
            path.append(id);
        }

        path.insert(5, "v2/");

        if (path.length() > 1
                && path.charAt(path.length() - 1) == '/') {
            path.deleteCharAt(path.length() - 1);
        }

        int usersIndex = path.indexOf("users");
        if (usersIndex >= 0) {
            path.replace(
                usersIndex,
                usersIndex + "users".length(),
                "accounts"
            );
        }

        return path.toString();
    }

    public static void main(String[] args) {
        System.out.println(build("users", "42"));
    }
}
~~~

Kết quả:

~~~text
/api/v2/accounts/42
~~~

Ví dụ cho thấy:

- `append` nối resource và ID ở cuối.
- `insert` thêm version tại một boundary.
- `deleteCharAt` xóa dấu phân cách cuối nếu có.
- `replace` thay một range đã được tìm bằng `indexOf`.
- `toString` tạo kết quả bất biến để trả về caller.

Trong ứng dụng thật, đường dẫn URL nên được tạo bằng API URI/URL hoặc router phù hợp nếu cần encode từng segment. Ví dụ này tập trung vào thao tác chuỗi; nó không thay thế quy tắc encode của URL.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng offset bằng `length() + 1` | `IndexOutOfBoundsException` | Offset chèn tối đa bằng length |
| Nhầm index ký tự với boundary | Chèn lệch một vị trí | Xác định rõ vị trí trước/sau ký tự |
| Nghĩ `end` được tính inclusive | Xóa/thay thừa một ký tự | Range là `[start, end)` |
| Gọi `deleteCharAt(length())` | Index không tồn tại | Kiểm tra `index < length()` |
| Nghĩ `replace` tìm mọi occurrence | Chỉ thay range đã chỉ định | Tìm index trước hoặc dùng API phù hợp |
| Dùng index cũ sau khi chèn/xóa | Chỉnh sửa nhầm vùng | Tính lại index hoặc xử lý phải sang trái |
| Nhầm null với chuỗi rỗng | Hiển thị `null` ngoài ý muốn | Chuẩn hóa null theo domain |
| Truyền literal null khi overload mơ hồ | Chọn overload không như ý hoặc lỗi biên dịch | Ép kiểu tham chiếu cụ thể |
| Dùng index code point như index char | Cắt sai vị trí Unicode | Chuyển bằng `offsetByCodePoints` |
| Chia sẻ builder cho nhiều thread | Race condition | Một owner hoặc đồng bộ toàn thao tác |
| Gọi `toString()` liên tục trong vòng sửa | Tạo nhiều String trung gian | Chỉ materialize khi cần |
| Dùng StringBuilder để sửa URL mà bỏ encode | Segment có ký tự đặc biệt gây URL sai | Dùng API URI/router để encode |

## 19. Bài tập tự kiểm tra

### Bài 1 — Boundary của insert

Một builder có nội dung `Java`, length bằng 4. Offset nào chèn được vào cuối chuỗi?

**Đáp án:** Offset `4`, bằng `length()`. Offset chèn cho phép cả boundary cuối.

### Bài 2 — Range end-exclusive

`new StringBuilder("ABCDE").delete(1, 4)` tạo kết quả gì?

**Đáp án:** `AE`. Range `[1, 4)` gồm B, C, D; không gồm E.

### Bài 3 — Range rỗng

`replace(2, 2, "X")` có xóa ký tự nào không?

**Đáp án:** Không. Range rỗng nên thao tác chèn `X` tại boundary 2.

### Bài 4 — deleteCharAt

Với builder length bằng 5, gọi `deleteCharAt(5)` có hợp lệ không?

**Đáp án:** Không. Index hợp lệ tối đa là `length() - 1`, tức 4.

### Bài 5 — Null replacement

`StringBuilder("name=x").replace(5, 6, null)` thay `x` bằng gì?

**Đáp án:** Chuỗi `null`, theo quy tắc chuyển null thành biểu diễn chuỗi của overload này.

### Bài 6 — Thay một occurrence

`StringBuilder.replace(start, end, text)` có thay mọi chuỗi con giống nhau không?

**Đáp án:** Không. Nó chỉ thay range `[start, end)` đã được chỉ định. Muốn thay nhiều occurrence phải tìm từng vị trí hoặc dùng API phù hợp.

### Bài 7 — Index Unicode

Vì sao không thể luôn dùng số code point làm offset cho StringBuilder?

**Đáp án:** StringBuilder đánh index theo UTF-16 code unit. Một code point bổ sung có thể chiếm hai `char`; cần chuyển đổi bằng `offsetByCodePoints` khi làm việc theo code point.

### Bài 8 — Thread safety

Hai thread cùng gọi `insert` và `delete` trên một builder chung có an toàn không?

**Đáp án:** Không. StringBuilder không thread-safe. Hãy dùng ownership một thread hoặc đồng bộ toàn bộ thao tác liên quan.

## 20. Ghi nhớ khi áp dụng trong Java hiện đại

**`insert` chèn tại boundary, `delete` xóa range, `deleteCharAt` xóa tại index và `replace` thay một range bằng chuỗi mới.** Range dùng biên cuối không bao gồm; offset chèn có thể bằng `length()`, còn index xóa một ký tự phải nhỏ hơn `length()`. Các phương thức chỉnh sửa trả về chính builder để hỗ trợ chaining.

Hãy tính lại index sau mỗi thao tác thay đổi length. Với nhiều range dựa trên chuỗi gốc, xử lý từ phải sang trái giúp giữ các vị trí bên trái ổn định. Nhớ rằng index dựa trên UTF-16 code unit; nếu nghiệp vụ làm việc theo code point hoặc grapheme, cần chuyển đổi boundary phù hợp. Null được chuyển thành chữ `null` ở một số overload, nên hãy xác định chính sách null theo domain trước khi sửa chuỗi.

`StringBuilder` phù hợp khi một luồng cần dựng và chỉnh sửa văn bản nhiều lần. Nó không thread-safe; hãy quản lý ownership hoặc đồng bộ toàn bộ chuỗi thao tác. Dùng `append` cho nối cuối, bốn phương thức chỉnh sửa cho vị trí/range cụ thể, và API URI hoặc serializer chuyên biệt khi văn bản thuộc một giao thức có quy tắc encoding riêng.
