# Xác định kích thước đồ thị đối tượng và retained size

## Mục tiêu

Khi heap của JVM tăng, việc biết lớp nào có nhiều instance chỉ là bước đầu. Một object có thể nhỏ nhưng giữ tham chiếu tới một mảng lớn, cache hoặc cả một đồ thị object. Ngược lại, một object có thể nhìn thấy rất nhiều object khác thông qua các tham chiếu nhưng không phải là thành phần duy nhất giữ chúng sống. Muốn tìm đúng nơi giữ bộ nhớ, cần hiểu cấu trúc đồ thị đối tượng và phân biệt kích thước trực tiếp với lượng bộ nhớ được giữ lại.

Trong module quản lý tài nguyên runtime, heap là vùng bộ nhớ chứa các object và array do ứng dụng tạo. Cách các object tham chiếu lẫn nhau quyết định khả năng thu hồi của garbage collector, quy mô live set và nguy cơ memory leak. Sau bài học, người học có thể:

- Mô hình hóa object graph từ các GC roots.
- Phân biệt shallow size, reachable graph size và retained size.
- Giải thích dominator tree và vai trò của đường tham chiếu dùng chung.
- Ước lượng kích thước object/collection bằng layout của JVM và công cụ JOL.
- Thu thập heap dump và phân tích retained heap bằng Eclipse Memory Analyzer (MAT).
- Tìm đường tham chiếu khiến object tiếp tục sống và xác minh giả thuyết leak.

## 1. Object graph hình thành như thế nào?

Trong Java, object có thể tham chiếu tới object khác thông qua field, phần tử mảng, collection hoặc cấu trúc nội bộ của thư viện. Tập hợp object và các quan hệ tham chiếu này tạo thành **object graph**.

Có thể biểu diễn:

- **Node** là một object hoặc array cụ thể trong heap.
- **Edge** là một tham chiếu từ node này sang node khác.
- **Root** là một tham chiếu bắt đầu từ vùng mà garbage collector xem là nguồn sống, chẳng hạn stack của thread, static field hoặc JNI handle.

Ví dụ:

~~~text
GC Root
  |
  v
ApplicationContext
  |
  +----> UserCache
  |         |
  |         +----> User A
  |         |        |
  |         |        +----> Profile A
  |         |
  |         +----> User B
  |                  |
  |                  +----> Profile B
  |
  +----> SharedConfig
~~~

Garbage collector xác định khả năng sống của object dựa trên khả năng đi tới object từ các GC roots theo quy tắc reachability của JVM. Object không còn reachable có thể được thu hồi ở một chu kỳ GC thích hợp. Việc một biến Java rời khỏi block không tự động có nghĩa object đã mất mọi tham chiếu; object vẫn có thể được giữ bởi field, collection, callback, thread hoặc một root khác.

### Các loại tham chiếu bắt đầu từ root

Những nguồn tham chiếu thường gặp gồm:

- Biến cục bộ hoặc tham số còn được giữ trong stack frame của thread đang chạy.
- Static field của class còn được class loader tương ứng giữ sống.
- Thread đang hoạt động và các đối tượng gắn với thread.
- JNI global reference hoặc handle do native code quản lý.
- Một số cấu trúc nội bộ của JVM và class loader.

Danh sách chi tiết và cách biểu diễn root phụ thuộc JVM và công cụ tạo heap dump. Khi phân tích, hãy dùng thông tin GC roots do MAT hoặc công cụ tương đương cung cấp, rồi lần ngược tới thành phần ứng dụng có thể kiểm soát.

### Object graph có thể có chu trình

Hai object có thể tham chiếu lẫn nhau:

~~~text
A ----> B
^       |
|       v
+-------+
~~~

Chu trình tham chiếu không tự làm object sống mãi. Nếu không có đường đi từ bất kỳ GC root nào tới chu trình, toàn bộ nhóm object vẫn có thể được thu hồi. Vì vậy, đếm số tham chiếu hoặc tìm chu trình không đủ để kết luận có memory leak; cần xem khả năng đi tới từ root.

## 2. Ba khái niệm kích thước cần phân biệt

Khi đọc báo cáo heap, ba khái niệm sau trả lời ba câu hỏi khác nhau.

| Khái niệm | Ý nghĩa | Trả lời câu hỏi |
| --- | --- | --- |
| Shallow size | Bộ nhớ trực tiếp của chính object hoặc array | Bản thân object này chiếm bao nhiêu byte? |
| Reachable graph size | Tổng shallow size của các object khác nhau có thể đi tới từ object gốc | Nếu duyệt các tham chiếu từ object này, có thể đi tới tổng cộng bao nhiêu byte? |
| Retained size | Tổng bộ nhớ của object và các object mà nó đang giữ độc quyền theo quan hệ dominator | Nếu object này không còn reachable, có bao nhiêu byte có thể mất khả năng reachable theo đồ thị hiện tại? |

Các công cụ có thể dùng thuật ngữ và cách trình bày hơi khác nhau. Khi so sánh kết quả, cần kiểm tra chính xác cột hoặc phép đo mà công cụ đang hiển thị.

## 3. Shallow size: kích thước trực tiếp của object

**Shallow size** là kích thước của object ngay tại vị trí của nó trong heap. Nó bao gồm object header, các field instance và phần padding cần thiết theo layout của JVM. Với array, shallow size gồm header của array và vùng chứa các phần tử.

Shallow size không cộng kích thước của object khác được tham chiếu qua field. Ví dụ, một ArrayList chỉ chứa các field như size và tham chiếu tới mảng backing array. Kích thước của các phần tử trong mảng và object mà phần tử tham chiếu tới không nằm trong shallow size của ArrayList.

### Vì sao kích thước phụ thuộc JVM?

Kích thước object thực tế phụ thuộc vào:

- Kiến trúc tiến trình, thường là 32-bit hoặc 64-bit.
- Kích thước object header và class pointer.
- Compressed ordinary object pointers (compressed oops) và compressed class pointers nếu JVM sử dụng.
- Kiểu dữ liệu của các field, thứ tự bố trí field và căn chỉnh.
- Object alignment và quy tắc layout của phiên bản JVM.
- Loại array và số lượng phần tử.

Trên JVM 64-bit, tham chiếu object có thể được nén để dùng ít byte hơn trong một số cấu hình. Không nên mặc định mọi tham chiếu luôn dài 4 byte hoặc 8 byte. Cũng không nên suy ra kích thước object chỉ bằng cách cộng kiểu field trong source code vì còn header và padding.

### Ví dụ về String

Một String có thể giữ một mảng dữ liệu ký tự hoặc byte tùy phiên bản JDK và cách triển khai. Shallow size của String không bao gồm mảng dữ liệu được tham chiếu. Nếu cần tính lượng bộ nhớ mà String giữ, phải xem cả String, mảng backing và các object khác có thể được giữ từ nó.

### Ví dụ về ArrayList

Một ArrayList chứa một tham chiếu tới backing array và một số field quản lý kích thước. Shallow size của ArrayList không bằng tổng dung lượng phần tử.

~~~text
ArrayList
  |
  v
Object[] backing array
  |       |       |
  v       v       v
Item A  Item B  Item C
~~~

Kích thước reachable graph từ ArrayList có thể bao gồm ArrayList, backing array và tất cả object phần tử có thể đi tới từ các phần tử đó. Retained size lại phụ thuộc xem các object ấy có được tham chiếu từ nơi khác hay không.

## 4. Reachable graph size: tổng object đi tới được

Reachable graph size là tổng shallow size của các object duy nhất có thể đi tới từ một object gốc theo các tham chiếu được công cụ duyệt. Mỗi object identity chỉ được tính một lần trong một phép duyệt, kể cả khi có nhiều đường tham chiếu tới cùng object.

Ví dụ:

~~~text
Root A
  |
  v
Object X ------> SharedConfig <------ Object Y
~~~

Từ Root A, phép duyệt có thể nhìn thấy Object X và SharedConfig. Từ Root B giữ Object Y, phép duyệt cũng có thể nhìn thấy SharedConfig. Nếu tính riêng từng graph, SharedConfig xuất hiện trong cả hai kết quả; khi cộng hai kết quả lại, có thể đếm trùng cùng một object.

Reachable graph size hữu ích để hiểu phạm vi dữ liệu một object có thể truy cập. Tuy nhiên, nó không trả lời object đó có phải là chủ thể duy nhất giữ các object phía dưới sống hay không. Vì vậy, không dùng reachable graph size thay cho retained size khi tìm nguyên nhân giữ heap.

## 5. Retained size và retained set

**Retained set** của một object là tập object sẽ mất khả năng reachable nếu object đó không còn được giữ, theo object graph và tập GC roots của heap dump đang phân tích. **Retained size** là tổng shallow size của object trong tập này.

Một object có retained size lớn thường là một ứng viên quan trọng để điều tra vì nó đang giữ một lượng lớn bộ nhớ. Nhưng retained size lớn không tự động chứng minh có leak. Cache có giới hạn, registry hoặc dữ liệu phiên đang hoạt động có thể giữ lượng bộ nhớ lớn một cách có chủ đích.

### Ví dụ object giữ độc quyền

~~~text
GC Root
  |
  v
ReportCache
  |
  v
Report
  |
  v
byte[20 MB]
~~~

Nếu không có đường tham chiếu khác từ root tới Report hoặc mảng byte, ReportCache có thể dominate Report và mảng byte. Khi ReportCache không còn reachable, các object phía dưới cũng mất khả năng reachable. Retained size của ReportCache có thể xấp xỉ tổng kích thước của cả nhóm, bao gồm chính cache.

### Ví dụ object được chia sẻ

~~~text
GC Root 1             GC Root 2
   |                     |
   v                     v
User A                User B
   |                     |
   +-------> SharedConfig <-------+
~~~

User A có thể đi tới SharedConfig, nhưng User B cũng có thể đi tới object đó. Nếu bỏ User A, SharedConfig vẫn reachable qua User B. Vì vậy SharedConfig không nằm trong retained set riêng của User A.

Đây là điểm khác biệt quan trọng giữa reachable và retained: một object có thể nhìn thấy nhiều dữ liệu nhưng chỉ giữ độc quyền một phần trong số đó.

## 6. Dominator tree: hiểu ai đang giữ ai

Trong đồ thị có hướng bắt đầu từ các GC roots, object A **dominate** object B nếu mọi đường đi từ bất kỳ GC root nào tới B đều phải đi qua A. Nếu A không còn reachable, B cũng không còn đường đi từ root và sẽ mất khả năng reachable.

Dominator tree là cách biểu diễn quan hệ này thành cây để công cụ phân tích có thể tính retained set và retained size. Mỗi node có một immediate dominator là node gần nhất dominate nó.

~~~text
GC Root
  |
  v
ApplicationContext
  |
  +----> UserCache
  |         |
  |         +----> User A
  |         |        |
  |         |        +----> Profile A
  |         |
  |         +----> User B
  |
  +----> SharedConfig
~~~

Đây là đồ thị tham chiếu minh họa; dominator tree được công cụ tính từ tất cả đường đi thực tế. Nếu một object có đường tham chiếu từ nhiều nhánh, nó có thể không bị dominate bởi object ở một nhánh đơn lẻ.

### Đọc dominator tree

Khi mở dominator tree trong MAT:

1. Sắp xếp theo retained heap giảm dần để tìm các node giữ nhiều bộ nhớ.
2. Mở node lớn để xem các nhóm object con mà nó dominate.
3. Kiểm tra class, số instance và shallow heap để hiểu loại object chiếm bộ nhớ.
4. Dùng đường dẫn tới GC roots để tìm thành phần ứng dụng đang giữ node.
5. Đối chiếu với yêu cầu nghiệp vụ: object còn cần thiết hay đã quá hạn?

Retained size của node cha thường bao gồm retained set của các node con trong cây dominator. Không cộng retained size của cha với retained size của con để tính tổng heap, vì như vậy sẽ đếm trùng.

### Dominator không đồng nghĩa với owner nghiệp vụ

Dominator là quan hệ toán học trên object graph tại thời điểm heap dump. Nó không tự nói lớp nào là owner theo thiết kế ứng dụng. Một static field hoặc thread local có thể dominate một object dù về mặt nghiệp vụ cache hoặc request context mới là nơi cần sửa. Hãy lần theo đường tham chiếu và hiểu code tạo, cập nhật, xóa tham chiếu.

## 7. Ước lượng object layout bằng JOL

Java Object Layout (JOL) là công cụ giúp quan sát layout và footprint của object trên JVM đang chạy. JOL hữu ích khi cần kiểm tra giả định về header, field, alignment và kích thước collection.

Thêm dependency JOL Core theo hệ thống build của dự án, rồi dùng:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

public class ObjectSizeExample {
    public static void main(String[] args) {
        String value = new String("runtime");

        System.out.println(
            ClassLayout.parseInstance(value).toPrintable()
        );

        System.out.println(
            GraphLayout.parseInstance(value).toFootprint()
        );

        System.out.println(
            "Reachable bytes = "
                + GraphLayout.parseInstance(value).totalSize()
        );
    }
}
~~~

Các phép đo có ý nghĩa khác nhau:

- ClassLayout.parseInstance(value) hiển thị layout và shallow size của instance đó.
- GraphLayout.parseInstance(value) duyệt object graph reachable từ root object và tổng hợp footprint.
- totalSize() là tổng kích thước các object duy nhất trong graph được duyệt, không phải retained size.

JOL không thay thế heap dump và dominator analysis. Một object graph có thể bao gồm các object được chia sẻ với nhiều root; JOL không xác định riêng retained set như MAT.

### Đo collection

Ví dụ:

~~~java
List<String> names = new ArrayList<String>();
names.add("alpha");
names.add("beta");
names.add("gamma");

System.out.println(
    ClassLayout.parseInstance(names).toPrintable()
);
System.out.println(
    GraphLayout.parseInstance(names).toFootprint()
);
~~~

Kết quả phụ thuộc JDK, kích thước backing array, số phần tử và các tham chiếu chia sẻ. Một String literal có thể được intern và chia sẻ; phép đo graph có thể nhìn thấy object đã tồn tại ngoài phạm vi list. Hãy dùng object test được tạo theo cách kiểm soát nếu muốn cô lập chi phí của một cấu trúc dữ liệu.

### Khi nào dùng JOL?

- Kiểm tra shallow size của class hoặc array.
- So sánh layout giữa các phiên bản JDK hoặc cấu hình JVM.
- Ước lượng chi phí của collection với capacity và số phần tử cụ thể.
- Xác minh tác động của compressed oops và object alignment.

JOL thường cần quyền hoặc khả năng attach/đọc layout phù hợp với JVM. Kết quả mô tả môi trường đã đo; không coi một con số từ laptop là hằng số cho mọi JVM production.

## 8. Thu thập heap dump bằng jcmd

Heap dump là ảnh chụp các object trong heap tại một thời điểm. Nó là đầu vào chính cho retained heap và dominator analysis.

Trước khi thu thập, xác định đúng PID và JDK có thể attach:

~~~bash
jcmd -l
~~~

Kiểm tra trợ giúp của lệnh trên đúng JDK:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Sau đó tạo heap dump:

~~~bash
jcmd <pid> GC.heap_dump C:\temp\runtime-heap.hprof
~~~

Đường dẫn chỉ là ví dụ cho Windows; trên Linux hoặc macOS, dùng đường dẫn hợp lệ và có quyền ghi. Cú pháp tùy chọn có thể khác theo JDK, vì vậy cần dựa vào phần help đã kiểm tra.

Việc tạo heap dump có thể gây pause đáng kể, kích hoạt garbage collection tùy tùy chọn và tạo file rất lớn. Nên thu thập trong cửa sổ vận hành phù hợp, bảo đảm dung lượng đĩa và tránh capture liên tục trên hệ thống nhạy cảm về latency. Nếu ứng dụng chạy trong container, file thường được ghi vào filesystem của container hoặc volume được mount; hãy xác nhận nơi lưu và giới hạn dung lượng.

### Heap dump có thể chứa dữ liệu nhạy cảm

Heap dump có thể chứa token, mật khẩu, dữ liệu cá nhân, nội dung request, key material hoặc thông tin nội bộ khác còn nằm trong heap. Hãy lưu ở nơi có quyền truy cập phù hợp, mã hóa khi cần, chỉ chia sẻ với người được phép và tuân thủ thời hạn lưu giữ. Không tải heap dump production lên dịch vụ bên ngoài nếu chưa được phê duyệt.

### Class histogram không thay thế heap dump

Có thể lấy histogram theo lớp:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram thường giúp thấy số instance và shallow bytes theo class. Nó hữu ích để tìm lớp có số lượng hoặc tổng shallow size lớn. Tuy nhiên, histogram không cho biết đường tham chiếu giữ object và không tính retained size của từng instance. Dùng nó để khoanh vùng ban đầu, sau đó tạo heap dump khi cần phân tích object graph.

Các lệnh quan sát heap có thể ảnh hưởng đến ứng dụng, đặc biệt khi heap lớn hoặc cần duyệt nhiều object. Hãy kiểm tra tài liệu JDK và đánh giá tác động trước khi chạy trên production.

## 9. Phân tích heap dump bằng Eclipse MAT

Eclipse Memory Analyzer (MAT) có thể mở heap dump định dạng HPROF và cung cấp các góc nhìn như Histogram, Dominator Tree, Top Consumers và Paths to GC Roots.

Quy trình phân tích đề xuất:

1. Mở file HPROF trong MAT và chờ công cụ lập chỉ mục.
2. Xem tổng quan heap, số object và class histogram.
3. Mở Dominator Tree, sắp xếp theo Retained Heap.
4. Chọn một node có retained size lớn và xem retained set.
5. Mở Paths to GC Roots để tìm đường tham chiếu giữ node.
6. Kiểm tra loại root và chuỗi field dẫn tới object.
7. Đối chiếu với code, lifecycle và yêu cầu nghiệp vụ.
8. So sánh heap dump ở các thời điểm hoặc sau các chu kỳ tải tương đương.

### Histogram

Histogram nhóm object theo class và thường hiển thị:

- Class name.
- Số instance.
- Shallow heap hoặc tổng shallow size.
- Retained heap, nếu công cụ đang tính và hiển thị cột này theo góc nhìn tương ứng.

Một class có hàng triệu instance nhỏ có thể tiêu thụ nhiều heap. Một class chỉ có một vài instance nhưng mỗi instance giữ mảng lớn cũng có thể là nguyên nhân chính. Hãy xem cả số lượng lẫn retained heap, không chỉ chọn class có instance count cao nhất.

### Dominator Tree

Dominator Tree cho biết object hoặc nhóm object đang dominate phần lớn heap. Sắp xếp theo retained heap giảm dần để tìm các node giữ nhiều bộ nhớ nhất.

Các câu hỏi cần đặt ra:

- Node lớn là cache, session, queue, listener hay object nghiệp vụ?
- Có mảng hoặc collection lớn nào nằm trong retained set?
- Số lượng phần tử có phù hợp với tải và thời gian sống dự kiến không?
- Object có được xóa khi request/session kết thúc không?
- Có root bất ngờ như static field, thread local hoặc class loader giữ nó không?

### Paths to GC Roots

Chức năng này lần ngược các đường tham chiếu từ object tới GC roots. Nó giúp xác định vì sao object chưa được thu hồi.

Khi xem path:

- Bắt đầu từ object có retained size hoặc kích thước đáng chú ý.
- Chọn đường tham chiếu ngắn và có ý nghĩa nhất để tìm owner tiềm năng.
- Kiểm tra static field, ThreadLocal, listener, executor queue hoặc cache.
- Xem object có còn cần thiết theo nghiệp vụ hay chỉ bị giữ do cleanup thiếu.
- Không loại bỏ một đường tham chiếu chỉ vì tên class trông giống framework; cần hiểu lifecycle của nó.

MAT có thể cung cấp tùy chọn bỏ qua một số weak/soft/phantom references hoặc hiển thị nhiều đường dẫn khác nhau. Hãy xem loại reference và cấu hình phân tích trước khi kết luận object chắc chắn được giữ mạnh.

## 10. Ví dụ phân tích một retained size lớn

Giả sử heap dump cho thấy một CacheManager có retained heap 600 MB. Khi mở dominator tree, thấy một ConcurrentHashMap giữ hàng trăm nghìn entry. Mỗi entry giữ một DTO, và DTO tham chiếu tới byte array chứa nội dung đã parse.

~~~text
GC Root
  |
  v
ApplicationContext
  |
  v
CacheManager
  |
  v
ConcurrentHashMap
  |
  +----> Entry 1 -> DTO 1 -> byte[]
  +----> Entry 2 -> DTO 2 -> byte[]
  +----> Entry 3 -> DTO 3 -> byte[]
  ...
~~~

Để đánh giá đây có phải leak hay không:

1. Xem cache có giới hạn số entry hoặc dung lượng hay không.
2. Kiểm tra TTL và chính sách eviction.
3. Đối chiếu số entry với lưu lượng và số key duy nhất dự kiến.
4. Kiểm tra key có chứa timestamp hoặc giá trị duy nhất khiến cache không tái sử dụng entry không.
5. So sánh retained heap sau nhiều chu kỳ tải tương đương.
6. Xác định cache có được xóa hoặc đóng khi tenant/session hết hạn không.

Nếu cache được thiết kế giữ tối đa 10.000 entry và heap ổn định quanh mức dự kiến, retained size lớn có thể là hành vi hợp lệ. Nếu số entry tiếp tục tăng sau khi tải kết thúc, key không bao giờ được eviction hoặc dữ liệu request còn bị giữ, cần sửa lifecycle hoặc giới hạn cache.

### Trường hợp retained size nhỏ nhưng reachable graph lớn

Một request object có thể tham chiếu tới một service singleton lớn, nhưng service đó cũng được ApplicationContext hoặc nhiều request khác tham chiếu. Request nhìn thấy service và nhiều object bên dưới, song nếu bỏ request thì service vẫn sống qua root khác. Vì vậy reachable graph size từ request có thể lớn trong khi retained size của request nhỏ.

Không dùng tổng kích thước graph có thể duyệt từ một request để kết luận request đang giữ toàn bộ service singleton.

## 11. Ước lượng kích thước collection

Khi ước lượng bộ nhớ của một collection, cần tách:

1. Shallow size của collection object.
2. Shallow size của backing array hoặc node nội bộ.
3. Shallow size của các phần tử được tạo riêng.
4. Các object con mà phần tử tham chiếu tới.
5. Phần dữ liệu được chia sẻ với object khác.

### ArrayList

Với ArrayList, bộ nhớ thường gồm object ArrayList, backing Object array có capacity và các object phần tử. Capacity có thể lớn hơn size hiện tại, vì vậy số phần tử đang dùng không phản ánh đầy đủ dung lượng backing array.

~~~text
ArrayList object
  |
  v
Object[capacity]
  |       |       |       |
  v       v       v       v
Item 1  Item 2  Item 3  null
~~~

Nếu phần tử là String hoặc DTO, shallow size của mảng chỉ chứa các tham chiếu. Bộ nhớ của String/DTO nằm ở object riêng. Nếu phần tử được chia sẻ ở nơi khác, retained size của ArrayList có thể không bao gồm chúng.

### HashMap

HashMap thường có table array và các node/entry lưu key, value, hash và liên kết. Tùy implementation, tree bin hoặc cấu trúc khác có thể xuất hiện khi collision. Vì vậy chi phí trên mỗi entry không chỉ là kích thước key/value mà còn gồm node và phần capacity chưa dùng của table.

Không dùng một con số cố định cho mọi HashMap. Load factor, capacity, collision, loại key/value và JDK đều ảnh hưởng layout. Dùng JOL và heap dump trên cấu hình thực tế để đo.

### Array và primitive

Primitive array như byte[] hoặc long[] chứa dữ liệu trực tiếp trong vùng phần tử của array; nó không tạo một object riêng cho từng primitive. Object array như Object[] chứa tham chiếu, còn object được tham chiếu nằm ở vị trí heap khác.

Đây là lý do một byte[] lớn có thể có shallow size lớn và dễ nhìn thấy trong histogram, trong khi một Object[] có shallow size phản ánh số slot tham chiếu chứ không bao gồm toàn bộ object phía sau.

## 12. So sánh heap dump qua thời gian

Một heap dump chỉ là ảnh chụp tại một thời điểm. Để xác định xu hướng giữ bộ nhớ, nên so sánh nhiều lần trong điều kiện tương đương:

- Cùng phiên bản ứng dụng và JDK.
- Cùng giới hạn heap và cấu hình GC.
- Cùng workload, concurrency và thời lượng tải.
- Cùng thời điểm trong lifecycle, ví dụ sau khi request hoàn tất và hệ thống đã ổn định.
- Ghi rõ có thực hiện GC trước khi dump hay không và công cụ dùng tùy chọn nào.

So sánh số lượng instance, shallow heap, retained heap và đường dẫn tới GC roots. Nếu retained heap của một nhóm cache hoặc listener tăng sau mỗi chu kỳ mà không trở về mức nền, đó là dấu hiệu cần điều tra.

Không so sánh trực tiếp hai heap dump có điều kiện GC, tải hoặc cấu hình khác nhau rồi kết luận có leak. Object tạm thời, cache warming và dữ liệu đang được xử lý có thể làm snapshot khác nhau.

### Retained size không phải bộ nhớ toàn tiến trình

Heap dump chủ yếu mô tả heap object. Tổng bộ nhớ tiến trình còn có thể bao gồm:

- Metaspace và class metadata.
- Thread stack.
- Direct buffer và native allocation.
- Code cache và JIT.
- Native library, allocator và vùng nhớ do hệ điều hành quản lý.
- Memory mapping và các vùng runtime khác.

Vì vậy, tổng retained heap trong MAT không bằng RSS của process hoặc memory usage của container. Nếu container tăng memory nhưng heap ổn định, cần kiểm tra off-heap/native memory và các giới hạn ngoài heap.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Coi shallow size là toàn bộ bộ nhớ object giữ | Bỏ qua object được tham chiếu | Xem reachable graph và retained size riêng biệt |
| Cộng retained size của cha và con | Retained set của node cha có thể chứa retained set của node con | Dùng dominator tree và không cộng chồng các cấp |
| Coi reachable graph size là retained size | Object con có thể được chia sẻ qua root khác | Phân tích dominator và paths to GC roots |
| Dùng class histogram để kết luận object nào giữ heap | Histogram không cho đường tham chiếu | Dùng heap dump và dominator tree |
| Cho rằng chu trình tham chiếu gây leak | GC có thể thu hồi chu trình không còn reachable | Kiểm tra đường đi từ GC roots |
| Cho rằng object có retained size lớn chắc chắn là leak | Cache hoặc dữ liệu nghiệp vụ có thể được giữ có chủ đích | So với giới hạn, TTL và lifecycle dự kiến |
| Dùng kích thước object cố định giữa mọi JDK | Header, alignment và compressed references có thể khác | Đo trên JVM mục tiêu bằng JOL |
| Xem heap dump là ảnh chụp không ảnh hưởng runtime | Dump có thể gây pause, GC và I/O lớn | Chọn thời điểm, dung lượng và phương án thu thập phù hợp |
| Coi heap dump là toàn bộ memory process | Native/off-heap và metaspace không nằm trong retained heap thông thường | Đối chiếu với Native Memory Tracking và metric container |

## 14. Quy trình điều tra object đang giữ heap

Có thể áp dụng quy trình sau khi heap hoặc live set tăng bất thường:

1. **Xác định triệu chứng**: heap used tăng, GC thường xuyên, Full GC không giảm live set hoặc container tăng memory.
2. **Ghi baseline**: JDK, heap limit, GC, tải, concurrency và thời điểm trong lifecycle.
3. **Lấy histogram**: tìm class có nhiều instance hoặc shallow bytes lớn để khoanh vùng.
4. **Tạo heap dump**: dùng jcmd trong cửa sổ vận hành phù hợp và lưu file an toàn.
5. **Mở trong MAT**: kiểm tra Histogram và Dominator Tree.
6. **Chọn node có retained heap lớn**: xác định nhóm object và collection phía dưới.
7. **Lần tới GC roots**: tìm static, thread, queue, cache, listener hoặc classloader giữ object.
8. **Đối chiếu nghiệp vụ**: xác định object còn cần thiết hay đã quá hạn.
9. **Sửa nguyên nhân**: thêm giới hạn, eviction, remove listener, clear ThreadLocal hoặc kết thúc task đúng lifecycle.
10. **Đo lại**: lặp workload và so sánh retained heap sau các chu kỳ tương đương.

Khi nghi ngờ classloader leak, kiểm tra class loader nào đang giữ class, static field hoặc thread context class loader. Khi nghi ngờ ThreadLocal leak, tìm đường từ thread tới ThreadLocalMap và value; việc request kết thúc không tự xóa mọi value nếu code không remove hoặc thread còn sống.

## 15. Checklist đọc object graph và retained size

- [ ] Đã xác định GC roots và hiểu đường tham chiếu dẫn tới object.
- [ ] Đã phân biệt shallow size với reachable graph size.
- [ ] Đã dùng retained size để tìm object đang dominate nhiều heap.
- [ ] Đã kiểm tra shared references trước khi kết luận object giữ độc quyền.
- [ ] Đã đọc dominator tree và không cộng chồng retained size.
- [ ] Đã lần Paths to GC Roots để xác định nơi giữ object.
- [ ] Đã kiểm tra cache, queue, listener, ThreadLocal và classloader.
- [ ] Đã dùng JOL trên đúng JDK khi cần xác minh object layout.
- [ ] Đã hiểu histogram chỉ cho biết thống kê theo class, không cho biết retained size của từng instance.
- [ ] Đã ghi nhận điều kiện GC, tải và cấu hình khi tạo heap dump.
- [ ] Đã bảo vệ heap dump như dữ liệu có thể chứa thông tin nhạy cảm.
- [ ] Đã đối chiếu heap với off-heap/native memory nếu RSS hoặc container memory vẫn cao.
- [ ] Đã xác minh xu hướng bằng các snapshot trong điều kiện tương đương.

Shallow size cho biết object trực tiếp chiếm bao nhiêu byte; reachable graph size cho biết có thể đi tới những object nào; retained size và dominator tree cho biết object nào đang giữ độc quyền một phần heap. Kết hợp heap dump, MAT, JOL và hiểu biết về lifecycle giúp tìm đúng tham chiếu cần loại bỏ hoặc giới hạn để kiểm soát bộ nhớ runtime.
