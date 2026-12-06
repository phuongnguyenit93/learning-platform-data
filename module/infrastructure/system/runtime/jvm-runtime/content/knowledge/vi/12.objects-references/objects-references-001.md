# Cấu trúc header, dữ liệu trường và phần đệm của đối tượng HotSpot

Trong Java, ta thường hình dung một đối tượng là tập hợp các trường được khai báo trong một lớp. Khi JVM cấp phát đối tượng, HotSpot phải lưu thêm thông tin để nhận diện lớp, hỗ trợ đồng bộ hóa, quản lý vòng đời và cho phép bộ thu gom rác di chuyển hoặc theo dõi đối tượng. Vì vậy, vùng nhớ của một đối tượng thường gồm **header**, **dữ liệu các trường instance** và **phần đệm căn chỉnh**.

Hiểu bố cục này giúp giải thích vì sao hai lớp có cùng số trường vẫn có thể chiếm dung lượng khác nhau, vì sao một tham chiếu Java không nhất thiết có kích thước bằng con trỏ máy, và vì sao số byte thực tế của một đối tượng phải được đo trên đúng JVM đang chạy.

## Mục tiêu

Sau bài học, bạn có thể:

- Mô tả các thành phần chính trong header của một đối tượng HotSpot.
- Phân biệt Mark Word, con trỏ lớp, tham chiếu đối tượng và dữ liệu trường.
- Giải thích cách kiểu dữ liệu, kế thừa và cơ chế nén tham chiếu ảnh hưởng đến bố cục instance.
- Phân biệt khoảng trống bên trong dữ liệu trường với phần đệm ở cuối đối tượng.
- Đo kích thước đối tượng trên JVM thực tế và diễn giải kết quả mà không dựa vào giả định cố định.

## 1. Một đối tượng trong heap gồm những gì?

Biến tham chiếu trong Java giữ một giá trị dùng để truy cập đối tượng. Bản thân tham chiếu không chứa toàn bộ dữ liệu của đối tượng. Khi cấp phát một instance, HotSpot dành một vùng nhớ trong heap và tổ chức vùng nhớ đó theo quy tắc của VM.

Với bố cục HotSpot phổ biến trên máy 64-bit, có thể hình dung một instance thông thường như sau:

~~~text
Địa chỉ bắt đầu của đối tượng
┌────────────────────────────────────────────┐
│ Mark Word                                  │  Header
├────────────────────────────────────────────┤
│ Klass Word / con trỏ metadata của lớp     │  Header
├────────────────────────────────────────────┤
│ Các trường instance của lớp cha và lớp con │
├────────────────────────────────────────────┤
│ Padding để đạt ObjectAlignmentInBytes      │
└────────────────────────────────────────────┘
Địa chỉ kết thúc của vùng cấp phát
~~~

Đây là sơ đồ khái quát, không phải cam kết về offset hoặc số byte cho mọi phiên bản HotSpot. Bố cục cụ thể phụ thuộc vào phiên bản JDK, kiến trúc CPU, cấu hình VM, chế độ nén con trỏ và một số lựa chọn triển khai khác.

Một mảng có thêm trường độ dài vì JVM cần biết số phần tử của mảng:

~~~text
┌────────────────────────────────────┐
│ Mark Word                          │
├────────────────────────────────────┤
│ Klass Word                         │
├────────────────────────────────────┤
│ Array length                       │
├────────────────────────────────────┤
│ Dữ liệu các phần tử                │
├────────────────────────────────────┤
│ Padding căn chỉnh                  │
└────────────────────────────────────┘
~~~

Các phần tử của mảng kiểu nguyên thủy được lưu trực tiếp trong vùng dữ liệu mảng. Với mảng kiểu tham chiếu, mỗi phần tử là một tham chiếu đến một đối tượng khác; các đối tượng được tham chiếu thường nằm ở những vùng cấp phát riêng.

## 2. Header của đối tượng

Header chứa thông tin mà HotSpot cần để quản lý đối tượng. Trong bố cục phổ biến, header của instance có hai thành phần chính: Mark Word và Klass Word.

### 2.1. Mark Word

Mark Word là một vùng thông tin có cách diễn giải thay đổi theo trạng thái của đối tượng và cơ chế nội bộ của HotSpot. Tùy phiên bản và cấu hình, các bit trong vùng này có thể được dùng cho những thông tin như:

- **Trạng thái khóa:** cho biết trạng thái liên quan đến locking; trong một số trạng thái, vùng này có thể mã hóa thông tin khóa hoặc tham chiếu đến monitor khi khóa được inflate.
- **Identity hash code:** mã băm nhận dạng của đối tượng khi được tính. Mã này không phải kết quả của mọi lời gọi **hashCode()** nếu lớp đã ghi đè phương thức đó; identity hash code gắn với cơ chế **System.identityHashCode()**.
- **Tuổi đối tượng:** một số bit có thể ghi nhận tuổi phục vụ cơ chế thu gom rác thế hệ, chẳng hạn quyết định đối tượng có tiếp tục ở young generation hay được promote.
- **Thông tin phục vụ GC hoặc VM:** một số collector và trạng thái thực thi có thể cần cách diễn giải riêng đối với header.

Không nên học Mark Word như một sơ đồ bit cố định. Cách phân chia bit và cách mã hóa trạng thái khóa đã thay đổi qua các đời HotSpot. Ví dụ, biased locking là một cơ chế lịch sử và không nên được xem là trạng thái mặc định của các JDK hiện đại. Khi phân tích dump hoặc kết quả JOL, hãy đối chiếu với phiên bản JVM và collector đang dùng.

Mark Word cũng giải thích vì sao header không chỉ là “phần tên lớp” của đối tượng. Nó tham gia vào các hoạt động runtime như đồng bộ hóa, nhận dạng đối tượng và quản lý bộ nhớ.

### 2.2. Klass Word

Klass Word chứa thông tin để HotSpot xác định lớp của đối tượng. Về mặt triển khai, nó trỏ đến cấu trúc metadata lớp của HotSpot, thường được gọi là **Klass**, nằm trong vùng metadata (Metaspace).

Thông tin lớp cho phép VM biết đối tượng có kiểu nào, có bố cục trường ra sao và phương thức nào liên quan đến kiểu đó. Klass Word không phải toàn bộ đối tượng **java.lang.Class** mà chương trình Java có thể truy cập bằng **SomeType.class**; đối tượng **Class** là class mirror ở phía Java, còn **Klass** là metadata nội bộ của VM.

Trên JVM 64-bit, Klass Word có thể được lưu dưới dạng con trỏ đầy đủ hoặc con trỏ lớp nén (compressed class pointer). Vì vậy, kích thước header quan sát được có thể khác nhau giữa các cấu hình.

### 2.3. Header của mảng

Ngoài các thành phần header cơ bản, mảng cần lưu độ dài phần tử. Độ dài này cho phép JVM kiểm tra biên khi truy cập mảng và hỗ trợ các thao tác runtime. Phần tử mảng bắt đầu sau header mảng; vị trí cụ thể vẫn chịu ảnh hưởng của căn chỉnh và bố cục VM.

## 3. Dữ liệu trường instance được bố trí như thế nào?

Sau header là vùng lưu các trường instance. Vùng này có thể chứa trường nguyên thủy và trường tham chiếu.

### 3.1. Kích thước thông dụng của kiểu trường

Bảng dưới đây mô tả kích thước dữ liệu thường gặp trong bố cục trường của HotSpot. Đây là thông tin về cách triển khai phổ biến, không phải quy định về offset đối tượng của đặc tả Java.

| Kiểu trường | Kích thước dữ liệu thường gặp |
|---|---:|
| byte, boolean | 1 byte |
| short, char | 2 byte |
| int, float | 4 byte |
| long, double | 8 byte |
| Tham chiếu đối tượng | 4 hoặc 8 byte, tùy cấu hình |

Một điểm cần nhớ là kích thước của tham chiếu không giống kích thước của đối tượng được tham chiếu. Ví dụ, trường **String name** trong một instance chỉ giữ một tham chiếu; dữ liệu của đối tượng **String** và các đối tượng mà nó sử dụng không được tính vào kích thước nông (shallow size) của instance đang chứa trường đó.

### 3.2. Tham chiếu nén và con trỏ lớp nén

Trên JVM 64-bit, địa chỉ máy thường rộng 64 bit. Nếu mọi tham chiếu Java đều dùng đủ 8 byte, các ứng dụng có rất nhiều đối tượng sẽ tốn thêm đáng kể bộ nhớ cho các trường tham chiếu và phần tử mảng tham chiếu.

HotSpot có thể dùng **Compressed Ordinary Object Pointers (Compressed Oops)** để biểu diễn một tham chiếu bằng một giá trị hẹp hơn, thường là 32 bit. Khi cần truy cập đối tượng, JVM giải mã giá trị này thành địa chỉ phù hợp dựa trên các tham số như heap base và độ dịch (shift). Do đó, một tham chiếu nén không đơn giản là địa chỉ 32 bit độc lập có thể dùng trực tiếp như con trỏ máy.

**Compressed Class Pointers** là cơ chế riêng để nén con trỏ đến metadata lớp. Hai cơ chế này có liên quan nhưng là hai lựa chọn khác nhau:

- **UseCompressedOops** điều khiển việc nén các tham chiếu đối tượng.
- **UseCompressedClassPointers** điều khiển việc nén con trỏ lớp trong header.

Trong nhiều cấu hình HotSpot 64-bit, JVM có thể bật các cơ chế nén này theo ergonomics, nhưng kết quả phụ thuộc vào heap và cấu hình khởi chạy. Không nên mặc định mọi JVM 64-bit đều có tham chiếu 4 byte.

Với bố cục phổ biến có Mark Word 8 byte và Klass Word 4 byte khi con trỏ lớp được nén, header instance thường được mô tả là 12 byte. Nếu Klass Word dùng con trỏ 8 byte, header tương ứng thường là 16 byte. Đây chỉ là các mốc minh họa cho một bố cục phổ biến; các phiên bản hoặc chế độ header khác có thể cho kết quả khác.

### 3.3. Kế thừa và trường tĩnh

Một instance của lớp con phải chứa trạng thái instance được kế thừa từ lớp cha cùng với các trường instance do lớp con khai báo. Vì vậy, khi tính kích thước đối tượng, không thể chỉ đếm các trường xuất hiện trực tiếp trong phần khai báo của lớp con.

HotSpot quyết định vị trí trường theo quy tắc bố trí nội bộ. VM có thể sắp xếp các trường để đáp ứng yêu cầu căn chỉnh và sử dụng vùng nhớ hiệu quả; không nên suy ra offset thực tế chỉ từ thứ tự khai báo trong mã nguồn. Quan hệ kế thừa và các ràng buộc của VM cũng ảnh hưởng đến bố cục cuối cùng.

Trường **static** thuộc về lớp, không được nhân bản trong mỗi instance. Metadata lớp lưu thông tin về trường và offset liên quan; giá trị trường tĩnh được lưu trong vùng lưu trữ cấp lớp gắn với class mirror. Do đó, khi đo một instance, không cộng kích thước tất cả trường static vào kích thước của instance đó.

## 4. Padding và căn chỉnh bộ nhớ

CPU và VM thường truy cập dữ liệu hiệu quả hơn khi dữ liệu nằm ở địa chỉ đáp ứng yêu cầu căn chỉnh. HotSpot vì thế có thể chèn các byte trống giữa các trường hoặc ở cuối đối tượng.

Có hai dạng khoảng trống cần phân biệt:

- **Padding bên trong:** khoảng trống nằm giữa các trường, thường xuất hiện khi trường tiếp theo cần bắt đầu tại một biên căn chỉnh phù hợp.
- **Padding cuối đối tượng:** khoảng trống được thêm sau trường cuối cùng để tổng kích thước đối tượng là bội số của mức căn chỉnh đối tượng.

HotSpot có tùy chọn **ObjectAlignmentInBytes** để xác định mức căn chỉnh đối tượng. Giá trị thường gặp là 8 byte, nhưng có thể được cấu hình khác trong phạm vi VM hỗ trợ. Khi mức căn chỉnh là 8 byte, tổng kích thước cấp phát của một đối tượng thường được làm tròn lên bội số tiếp theo của 8.

Có thể mô tả phép tính khái quát như sau:

~~~text
rawSize = headerSize + fieldDataSize + internalPadding
objectSize = alignUp(rawSize, ObjectAlignmentInBytes)
~~~

Trong đó **alignUp(x, a)** là làm tròn **x** lên bội số kế tiếp của **a**. Công thức giúp hiểu các thành phần, nhưng không thay thế việc đo layout thực tế vì **fieldDataSize**, **internalPadding** và **headerSize** do cấu hình VM quyết định.

### Ví dụ tính phần đệm

Giả sử một cấu hình minh họa có:

- Header: 12 byte.
- Dữ liệu trường: 13 byte.
- Padding bên trong: 3 byte.
- Căn chỉnh đối tượng: 8 byte.

Khi đó:

~~~text
rawSize = 12 + 13 + 3 = 28 byte
objectSize = alignUp(28, 8) = 32 byte
~~~

Đối tượng cần 32 byte trong vùng heap theo giả định trên. Bốn byte cuối là padding căn chỉnh. Đây là ví dụ số học để minh họa cách làm tròn, không phải kết quả cố định cho một lớp Java cụ thể.

### Vì sao thứ tự trường có thể làm thay đổi kích thước?

Xét một lớp có các trường kiểu **byte**, **int** và **long**. Tổng kích thước dữ liệu thô của các trường là 13 byte. Tuy nhiên, nếu vị trí của trường long không đáp ứng căn chỉnh mà VM sử dụng, có thể xuất hiện khoảng trống trước trường đó. Sau đó, đối tượng còn có thể cần padding cuối để đạt **ObjectAlignmentInBytes**.

HotSpot có thể lựa chọn bố cục trường khác với thứ tự trong mã nguồn nhằm giảm khoảng trống. Vì vậy, không thể kết luận một lớp chiếm bao nhiêu byte chỉ bằng cách cộng kích thước kiểu dữ liệu.

## 5. Ví dụ Java và cách đo bố cục thực tế

Xét hai lớp sau:

~~~java
class AuditedEntity {
    long createdAt;
    boolean active;
}

class Invoice extends AuditedEntity {
    int itemCount;
    Object owner;
    byte state;
}
~~~

Một instance của **Invoice** có trạng thái kế thừa từ **AuditedEntity** và các trường do **Invoice** khai báo. Ngoài dữ liệu trường, instance còn có header và padding. Trường **owner** là một tham chiếu; kích thước của nó phụ thuộc vào việc JVM có bật Compressed Oops hay không. Các trường nguyên thủy có kích thước dữ liệu thường gặp như bảng ở trên, nhưng offset cuối cùng còn phụ thuộc vào thuật toán bố trí trường và căn chỉnh.

Để xem bố cục thật của một instance, có thể dùng **Java Object Layout (JOL)**. Thư viện này đọc thông tin từ JVM đang chạy và hiển thị offset, kích thước trường, header cùng padding.

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;
import org.openjdk.jol.vm.VM;

public class LayoutExample {
    public static void main(String[] args) {
        Invoice invoice = new Invoice();
        invoice.itemCount = 3;
        invoice.owner = new Object();
        invoice.state = 1;

        System.out.println(VM.current().details());
        System.out.println(ClassLayout.parseInstance(invoice).toPrintable());
        System.out.println(GraphLayout.parseInstance(invoice).toFootprint());
    }
}
~~~

Ba kết quả trên trả lời các câu hỏi khác nhau:

- **VM.current().details()** cung cấp thông tin về môi trường VM và các giả định layout mà JOL nhận diện được.
- **ClassLayout.parseInstance(invoice).toPrintable()** hiển thị bố cục nông của chính instance **invoice**, gồm header, trường và khoảng trống.
- **GraphLayout.parseInstance(invoice).toFootprint()** xem đồ thị các đối tượng có thể truy cập từ instance và tổng hợp footprint của đồ thị đó. Kết quả này có thể bao gồm **owner** và các đối tượng liên quan, nên không đồng nghĩa với shallow size của riêng **invoice**.

Khi so sánh kết quả, hãy chạy cùng phiên bản JOL trên đúng JDK, cùng kiến trúc và cùng các tùy chọn JVM mà ứng dụng sử dụng. Kết quả từ một chương trình thử nghiệm với cấu hình khác có thể không đại diện cho tiến trình production.

### Kiểm tra các tùy chọn JVM liên quan

Có thể xem các cờ VM sau khi khởi chạy JVM:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Tìm các cờ **UseCompressedOops**, **UseCompressedClassPointers** và **ObjectAlignmentInBytes** trong kết quả. Nếu đang phân tích một tiến trình đã chạy, có thể dùng:

~~~bash
jcmd <pid> VM.flags
~~~

**PID** là mã tiến trình Java cần kiểm tra. Lệnh này giúp xác định các cờ thực tế của tiến trình, tránh nhầm với cấu hình của một lần chạy khác.

## 6. Shallow size và kích thước đồ thị đối tượng

Khi đọc số liệu bộ nhớ, cần xác định đang nói đến loại kích thước nào:

| Khái niệm | Ý nghĩa |
|---|---|
| Shallow size | Kích thước vùng cấp phát của chính một đối tượng, gồm header, trường instance và padding |
| Referenced object | Đối tượng được một trường tham chiếu trỏ tới; vùng nhớ của nó được cấp phát riêng |
| Object graph footprint | Tổng hợp kích thước các đối tượng có thể đi tới từ một gốc theo cách công cụ đo xác định |
| Retained size | Lượng bộ nhớ có thể được giải phóng nếu một đối tượng hoặc tập đối tượng không còn được giữ sống, theo phân tích dominator của heap graph |

Ví dụ, một đối tượng **Invoice** có trường **owner** trỏ đến một đối tượng khác. Shallow size của **Invoice** chỉ tính vùng nhớ của chính nó và ô tham chiếu **owner**. Nó không cộng toàn bộ vùng nhớ của đối tượng owner. Nếu cần hiểu mức tiêu thụ bộ nhớ của cả cụm đối tượng, phải xem object graph hoặc phân tích heap dump.

Phân biệt các khái niệm này đặc biệt hữu ích khi điều tra ứng dụng tạo nhiều đối tượng nhỏ. Một instance riêng lẻ có thể có shallow size nhỏ, nhưng số lượng lớn instance và các đối tượng được tham chiếu có thể tạo ra footprint đáng kể.

## 7. Ý nghĩa đối với hiệu năng và sử dụng bộ nhớ

Header và padding là chi phí bộ nhớ ngoài dữ liệu nghiệp vụ. Với một đối tượng lớn, phần chi phí này có thể không đáng kể. Với hàng triệu đối tượng nhỏ, header và padding có thể chiếm tỷ lệ đáng kể trong heap.

Một số hệ quả thực tế:

- **Nhiều wrapper tạo nhiều đối tượng:** một collection chứa nhiều đối tượng **Integer** có thể tốn thêm header, tham chiếu trong collection và padding so với một cấu trúc lưu các giá trị nguyên thủy trực tiếp. Các cơ chế tối ưu hoặc cache của thư viện có thể làm thay đổi chi tiết, nên cần đo workload thực tế.
- **Mảng nguyên thủy và mảng tham chiếu có bố cục khác nhau:** **int[]** lưu trực tiếp các giá trị int; **Integer[]** lưu các tham chiếu, còn mỗi Integer được cấp phát riêng nếu có đối tượng tương ứng.
- **Nén tham chiếu có thể giảm footprint:** Compressed Oops giảm kích thước các ô tham chiếu trong object và array, nhưng khả năng bật và lợi ích thực tế phụ thuộc cấu hình heap, VM và workload.
- **Padding có thể tích lũy:** chênh lệch vài byte trên mỗi instance có thể trở thành mức tiêu thụ đáng kể khi số lượng instance rất lớn.
- **Giảm số lượng đối tượng thường đáng xem xét:** trong một số workload, giảm số object hoặc dùng cấu trúc dữ liệu phù hợp có thể đem lại tác động lớn hơn việc tối ưu vài byte trong một instance đơn lẻ.

Không nên thay đổi thứ tự trường hoặc thiết kế lớp chỉ dựa trên một sơ đồ layout được giả định. Trước tiên hãy đo bằng JOL hoặc công cụ phân tích heap trên đúng môi trường, sau đó kiểm tra tác động bằng workload đại diện.

## 8. Những nhầm lẫn thường gặp

1. **“Java quy định mọi object có header 12 byte.”** Không đúng. Kích thước header phụ thuộc triển khai HotSpot, kiến trúc, phiên bản và cấu hình. Con số 12 byte chỉ mô tả một bố cục phổ biến với Mark Word 8 byte và Klass Word nén 4 byte.
2. **“JVM 64-bit nghĩa là mọi reference đều 8 byte.”** Không đúng. HotSpot có thể dùng Compressed Oops để biểu diễn tham chiếu bằng 4 byte.
3. **“Klass Word chính là đối tượng Class.”** Không đúng. Klass Word trỏ đến metadata lớp nội bộ của HotSpot; class mirror là đối tượng Java có thể truy cập trong chương trình.
4. **“Cộng kích thước các trường là ra kích thước object.”** Chưa đủ. Cần tính header, các khoảng trống do căn chỉnh và padding cuối đối tượng.
5. **“Thứ tự khai báo trường chính là thứ tự trong heap.”** Không thể giả định như vậy. HotSpot áp dụng thuật toán bố trí trường riêng.
6. **“Kích thước object bao gồm các object mà nó tham chiếu.”** Không đúng với shallow size. Các object được tham chiếu có vùng cấp phát riêng.
7. **“Trường static nằm trong từng instance.”** Không đúng. Trường static thuộc về lớp và dùng vùng lưu trữ cấp lớp.

## 9. Quy trình phân tích một lớp tốn bộ nhớ

Khi cần giải thích vì sao một lớp hoặc nhóm đối tượng chiếm nhiều heap, có thể làm theo trình tự sau:

1. Xác định JDK, kiến trúc, collector và các cờ VM của tiến trình.
2. Dùng JOL để xem shallow layout của một instance đại diện; ghi nhận header, kích thước trường và padding.
3. Xác định các trường tham chiếu và các object graph mà chúng giữ sống.
4. Dùng histogram hoặc heap dump khi cần xác định số lượng instance, kích thước nông và quan hệ tham chiếu trong ứng dụng.
5. Đối chiếu số lượng đối tượng với footprint thực tế, sau đó thử thay đổi cấu trúc dữ liệu trên workload đại diện.

Kết quả đo chỉ có ý nghĩa khi gắn với môi trường cụ thể. Nếu JDK, cờ VM hoặc cách cấp phát thay đổi, hãy đo lại thay vì dùng nguyên các con số cũ.

## Kết luận

Một đối tượng HotSpot thường gồm header, dữ liệu trường instance và padding căn chỉnh. Mark Word hỗ trợ các trạng thái runtime như locking, identity hash code và tuổi đối tượng; Klass Word giúp VM tìm metadata của lớp. Kích thước tham chiếu có thể thay đổi nhờ Compressed Oops, còn kế thừa, thuật toán bố trí trường và căn chỉnh quyết định vị trí cũng như kích thước cuối cùng của instance.

Để biết một lớp thực sự chiếm bao nhiêu byte, hãy đo trên đúng JVM bằng JOL và phân biệt shallow size với footprint của đồ thị đối tượng. Cách tiếp cận này tạo cơ sở đáng tin cậy khi đọc heap dump, giải thích áp lực bộ nhớ và tối ưu runtime.
