# Mark word, thông tin lớp và thay đổi theo cấu hình, phiên bản

Mỗi object Java được JVM quản lý với một cấu trúc runtime gồm phần header và dữ liệu của object. Trong HotSpot, header thường chứa **mark word** và một con trỏ tới metadata của lớp (Klass pointer); object dạng mảng còn có trường độ dài. Header giúp JVM nhận diện kiểu object, quản lý trạng thái đồng bộ, lưu identity hash code và hỗ trợ một số hoạt động của garbage collector.

Tuy nhiên, cấu trúc header không được Java Language Specification hay JVM Specification quy định thành một bố cục byte cố định. Mark word, độ rộng con trỏ lớp, compressed oops, cách căn chỉnh object và vị trí field là chi tiết triển khai. Chúng có thể thay đổi theo JVM, kiến trúc CPU, phiên bản JDK, kích thước heap và các cờ khởi chạy.

Vì vậy, khi đo kích thước object hoặc điều tra hiệu năng bộ nhớ, cần phân biệt mô hình logic của Java với bố cục vật lý của một JVM cụ thể. Bài học này tập trung vào HotSpot, giải thích các thành phần thường gặp trong object header, các trạng thái mà mark word có thể biểu diễn, các cấu hình làm thay đổi layout và cách kiểm chứng bằng công cụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích object header và vai trò của mark word trong HotSpot.
2. Phân biệt mark word, Klass pointer, array length và dữ liệu instance.
3. Mô tả thông tin có thể được lưu trong mark word như lock state, identity hash code và GC age.
4. Giải thích vì sao trạng thái khóa và việc tính identity hash code có thể làm thay đổi mark word.
5. Phân biệt compressed ordinary object pointers (compressed oops) với compressed class pointers.
6. Tính và ước lượng kích thước object có xét đến header, field và alignment.
7. Nhận diện tác động của kiến trúc, heap size, collector, JVM flags và phiên bản JDK.
8. Dùng Java Object Layout (JOL), jcmd và JVM flags để đo layout thực tế.
9. Tránh phụ thuộc vào bố cục object nội bộ trong code ứng dụng.

## 1. Object header và bố cục object

### 1.1. Java không quy định object phải có header như thế nào

Java định nghĩa hành vi quan sát được của object: kiểu dữ liệu, field, identity, đồng bộ, truy cập và vòng đời. Đặc tả không yêu cầu mọi JVM phải dùng cùng số byte header hoặc cùng vị trí bit cho từng thông tin.

HotSpot cần một số metadata và trạng thái runtime để quản lý object. Một bố cục phổ biến có thể được hình dung như sau:

~~~text
Object thông thường trong HotSpot (mô hình khái quát)

+---------------------------------------+
| Mark word                             |
| - lock / monitor state                 |
| - identity hash code (khi đã có)       |
| - GC age hoặc thông tin runtime khác   |
+---------------------------------------+
| Klass pointer                         |
| - tham chiếu tới metadata kiểu trong   |
|   Metaspace                            |
+---------------------------------------+
| Instance fields                       |
| - field kế thừa và field của lớp       |
+---------------------------------------+
| Alignment padding                     |
+---------------------------------------+
~~~

Đây là sơ đồ khái niệm, không phải hợp đồng byte layout cho mọi HotSpot. Với object mảng, header thường có thêm trường lưu độ dài mảng trước phần tử đầu tiên. Một số bản HotSpot và cấu hình đặc biệt có thể dùng bố cục compact object header khác.

### 1.2. Các thành phần thường gặp

| Thành phần | Vai trò | Có phải dữ liệu Java field không? |
|---|---|---|
| Mark word | Trạng thái khóa, identity hash, age và thông tin quản lý object | Không |
| Klass pointer | Liên kết object với metadata của class trong JVM | Không |
| Array length | Lưu số phần tử của array | Không phải field khai báo trong source |
| Instance fields | Dữ liệu của object như int, long, reference | Có |
| Padding | Bù byte để object đáp ứng alignment | Không |

Mark word và Klass pointer thuộc object header. Field instance là dữ liệu do class khai báo hoặc kế thừa. Padding được thêm theo yêu cầu căn chỉnh, không đại diện cho một biến Java.

### 1.3. Object thường và array

Một object thường không cần lưu độ dài riêng. JVM biết layout field từ metadata lớp.

Array cần lưu độ dài vì số phần tử là một phần trạng thái của chính array. Bố cục khái quát:

~~~text
Object array hoặc primitive array

+---------------------------------------+
| Mark word                             |
+---------------------------------------+
| Klass pointer                         |
+---------------------------------------+
| Array length                          |
+---------------------------------------+
| Element 0                              |
| Element 1                              |
| ...                                    |
| Element n - 1                          |
+---------------------------------------+
| Alignment padding                     |
+---------------------------------------+
~~~

Với object array, mỗi phần tử là một reference. Với primitive array, phần tử là dữ liệu primitive tương ứng. Kích thước phần tử phụ thuộc kiểu và cấu hình reference của JVM.

### 1.4. Header không phải Java object có thể truy cập trực tiếp

Code Java thông thường không có API tiêu chuẩn để đọc mark word hoặc Klass pointer. Các thao tác như getClass(), hashCode(), synchronized và GC sử dụng hành vi runtime được JVM cung cấp; chúng không cho phép ứng dụng dựa vào offset nội bộ của header.

Các công cụ như JOL có thể đo và hiển thị bố cục của một JVM cụ thể. Unsafe, debugger hoặc công cụ phân tích heap có thể tiếp cận thông tin thấp hơn, nhưng đó là công cụ chẩn đoán hoặc API nội bộ, không phải giao diện portable để ứng dụng thao tác header.

## 2. Mark word lưu thông tin gì?

### 2.1. Mark word là vùng trạng thái linh hoạt

Trong HotSpot truyền thống, mark word là một word trong header dùng để lưu một số trạng thái thay đổi theo vòng đời object. Những thông tin thường được nhắc đến gồm:

- Trạng thái đồng bộ hoặc khóa object.
- Identity hash code nếu đã được tính.
- GC age trong các cấu hình/collector có dùng trường age trong header.
- Thông tin liên quan biased locking ở các phiên bản cũ từng hỗ trợ cơ chế này.
- Một số trạng thái hoặc giá trị thay thế khi object được khóa hoặc monitor được inflate.

Không phải tất cả thông tin này cùng tồn tại như các trường độc lập trong mọi thời điểm. Một số bit được diễn giải khác nhau tùy lock state. Khi object bị khóa hoặc monitor được inflate, mark word có thể được dùng để tham chiếu tới lock record hoặc monitor structure thay vì chứa toàn bộ thông tin như trạng thái unlocked.

### 2.2. Bit layout phụ thuộc phiên bản và cấu hình

Trong các sơ đồ HotSpot cũ, người ta thường mô tả mark word 64-bit với các bit dành cho lock state, biased-lock flag, age và hash code. Đây là mô hình lịch sử hữu ích để hiểu ý tưởng, nhưng không nên dùng như một sơ đồ bit cố định cho mọi JDK.

Cách diễn giải cụ thể có thể thay đổi theo:

- Phiên bản HotSpot.
- Kiến trúc 32-bit hoặc 64-bit.
- Cơ chế locking đang được bật.
- Object đang unlocked, locked hay monitor-inflated.
- Object đã có identity hash code hay chưa.
- Garbage collector và trạng thái GC.
- Cấu hình compact object headers nếu bản JVM hỗ trợ.

Vì vậy, tài liệu phân tích header cần ghi lại ít nhất phiên bản JVM, vendor/build, kiến trúc và các flags liên quan. Không nên lấy một hình mark word trên blog cũ rồi suy ra offset bit của production runtime hiện tại.

### 2.3. Lock state

Khi một object được dùng làm monitor, JVM cần theo dõi trạng thái đồng bộ. Ví dụ:

~~~java
final class Counter {
    private int value;

    void increment() {
        synchronized (this) {
            value++;
        }
    }
}
~~~

Khối synchronized yêu cầu thread sở hữu monitor của object trước khi thực thi vùng được bảo vệ. HotSpot có thể dùng các đường khóa nhanh khi contention thấp, rồi chuyển sang cấu trúc monitor phù hợp khi cần.

Trong các triển khai HotSpot, mark word có thể mã hóa trạng thái khóa hoặc chứa một giá trị tham chiếu tới cấu trúc khóa/monitor. Khi monitor bị inflate, thông tin đồng bộ được quản lý trong cấu trúc monitor riêng và header có thể giữ dấu hiệu hoặc tham chiếu tương ứng.

Không nên giả định mỗi lần đi vào synchronized luôn cấp phát một monitor nặng. JVM có nhiều chiến lược tối ưu cho trường hợp uncontended hoặc contention thấp; chiến lược cụ thể thay đổi theo phiên bản.

### 2.4. Lightweight locking và monitor inflation

Có thể hình dung các trạng thái theo cách đơn giản:

~~~mermaid
flowchart TD
    A["Object chưa bị khóa"] --> B["Thread đi vào synchronized"]
    B --> C["Đường khóa nhanh / lightweight"]
    C --> D{"Có contention hoặc cần monitor đầy đủ?"}
    D -->|Không| E["Thực thi critical section"]
    E --> F["Thoát vùng khóa"]
    F --> A
    D -->|Có| G["Inflate monitor"]
    G --> H["Đồng bộ qua monitor structure"]
    H --> I["Release monitor"]
    I --> A
~~~

Đây là mô hình khái quát. HotSpot đã thay đổi cách biểu diễn và triển khai locking qua các phiên bản; có bản dùng stack locking, lightweight locking hoặc các cơ chế tối ưu khác. Sơ đồ chỉ diễn tả ý tưởng chuyển từ đường khóa nhẹ sang monitor có cấu trúc đầy đủ khi cần.

Monitor inflation có thể xảy ra khi contention, wait/notify hoặc yêu cầu runtime khác cần monitor state. Khi monitor đã inflate, nó không nhất thiết lập tức quay về dạng nhẹ sau khi critical section kết thúc; việc deflation phụ thuộc cơ chế runtime và thời điểm phù hợp.

### 2.5. Biased locking là cơ chế lịch sử

Một số phiên bản HotSpot cũ hỗ trợ biased locking, cho phép object thiên về một thread để giảm chi phí đồng bộ khi phần lớn thời gian chỉ một thread sử dụng monitor.

Biased locking được deprecated và tắt mặc định từ JDK 15 theo thay đổi của JEP 374. Tình trạng hỗ trợ và các flags liên quan phụ thuộc phiên bản; không nên dùng nó làm mô hình mặc định khi giải thích locking trên JDK hiện đại.

Khi đọc tài liệu cũ có các bit biased-lock hoặc tùy chọn UseBiasedLocking, hãy kiểm tra phiên bản JDK đang dùng trước khi áp dụng. Một sơ đồ mark word có biased-lock bit không mô tả đầy đủ header của mọi JVM mới.

## 3. Identity hash code và mark word

### 3.1. Phân biệt hashCode với identity hash code

Object có thể ghi đè hashCode():

~~~java
final class Customer {
    private final String id;

    Customer(String id) {
        this.id = id;
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

Trong ví dụ, hashCode() trả về hash dựa trên id. Nó không nhất thiết là identity hash code do JVM quản lý.

System.identityHashCode(object) trả về identity hash code theo hành vi của Object, ngay cả khi class override hashCode(). Giá trị này gắn với identity của object trong thời gian sống của object theo hợp đồng API, nhưng không được bảo đảm duy nhất giữa mọi object.

~~~java
Customer customer = new Customer("C-42");

int logicalHash = customer.hashCode();
int identityHash = System.identityHashCode(customer);
~~~

Hai giá trị có thể khác nhau.

### 3.2. Identity hash có thể được lưu trong mark word

Trong HotSpot truyền thống, khi identity hash code được yêu cầu lần đầu, JVM có thể tính và lưu giá trị đó trong mark word. Việc gọi:

~~~java
int hash = System.identityHashCode(object);
~~~

có thể làm thay đổi trạng thái header của object.

Giá trị hash không nhất thiết được tính ngay khi object được tạo. Một object chưa từng cần identity hash có thể chưa có giá trị này trong header.

Nếu object đang bị khóa hoặc monitor đã inflate, mark word có thể đang được dùng để biểu diễn trạng thái khóa. Khi đó JVM phải giữ hoặc lưu thông tin hash theo cơ chế phù hợp, ví dụ trong displaced header hoặc monitor metadata. Chi tiết phụ thuộc implementation.

### 3.3. Tại sao identity hash và locking có thể tương tác?

Mark word có dung lượng hữu hạn và được dùng cho nhiều trạng thái. Khi identity hash code được tạo trong lúc object đang locked, JVM phải bảo toàn cả trạng thái khóa và identity hash. Điều này có thể khiến JVM dùng đường lưu trữ khác hoặc ảnh hưởng đến việc tối ưu locking.

Không nên biến nhận định này thành quy tắc rằng gọi identityHashCode luôn làm monitor inflate hoặc luôn làm synchronized chậm. Tác động phụ thuộc trạng thái object, phiên bản HotSpot và cơ chế locking.

Khi điều tra hiệu năng, hãy benchmark workload thực tế và so sánh các trường hợp có/không gọi identityHashCode trước khi kết luận.

### 3.4. Identity hash không phải địa chỉ object

Không được coi System.identityHashCode(object) là địa chỉ bộ nhớ hoặc offset của object. GC có thể di chuyển object trong heap; identity hash vẫn cần giữ hành vi ổn định theo hợp đồng Java.

Một giá trị identity hash có thể trùng giữa hai object khác nhau. Nó cũng không cung cấp thông tin về vị trí object trong heap.

## 4. GC age và thông tin quản lý object

### 4.1. Age trong generational garbage collection

Một số garbage collector chia heap thành các vùng hoặc thế hệ theo tuổi object. Object sống sót qua các lần thu gom young generation có thể được xem là già hơn và được cân nhắc promote sang vùng/già hơn.

Trong HotSpot truyền thống, mark word có thể chứa một trường age nhỏ để biểu diễn tuổi của object theo chu kỳ thu gom. Giá trị này được dùng bởi chính sách promotion/tenuring của collector.

~~~text
Object mới
    |
    v
Young generation
    |
    | sống sót qua collection
    v
Age tăng theo chính sách collector
    |
    +---- đạt ngưỡng tenuring ----> Old generation
    |
    +---- chưa đạt ngưỡng --------> tiếp tục young
~~~

Sơ đồ là mô hình generational điển hình. Không phải mọi collector hoặc mọi phiên bản dùng chính xác cùng cách lưu age trong mark word. G1, Parallel GC, Serial GC và các collector khác có chính sách quản lý object khác nhau; một số collector có thể dùng thông tin phụ trợ hoặc cách biểu diễn khác.

### 4.2. Age không phải tuổi theo thời gian

Age của object trong GC không phải số giây object đã tồn tại. Nó thường phản ánh số lần sống sót qua các chu kỳ thu gom liên quan hoặc một thước đo nội bộ tương tự.

Một object mới tạo nhưng tồn tại lâu mà chưa trải qua young collection có thể có age thấp. Một object được giữ qua nhiều chu kỳ collection có thể có age cao dù thời gian thực ngắn hơn.

### 4.3. Tuning tenuring không nên dựa vào mark word đơn lẻ

Các tùy chọn như MaxTenuringThreshold có thể ảnh hưởng ngưỡng tuổi promotion ở một số collector. Tuy nhiên, collector có thể điều chỉnh ngưỡng động hoặc áp dụng chính sách riêng.

Khi điều tra allocation và promotion, hãy kết hợp:

- GC log.
- JFR allocation và GC events.
- Heap occupancy trước/sau collection.
- Thống kê survivor/tenuring nếu collector cung cấp.
- Các JVM flags thực tế.

Không nên đọc vài bit mark word rồi suy ra toàn bộ lịch sử GC của object.

## 5. Klass pointer và thông tin lớp

### 5.1. Klass pointer là gì?

Trong HotSpot, object header thường có một con trỏ tới metadata nội bộ mô tả lớp của object. Metadata này thường được gọi là Klass. Nó lưu thông tin cần cho JVM để hiểu object thuộc kiểu nào, layout field ra sao, method dispatch hoạt động thế nào và các thuộc tính runtime khác.

~~~text
Object reference
      |
      v
+----------------------------+
| Object header              |
|                            |
| Mark word                  |
| Klass pointer -------------+------+
+----------------------------+      |
| Instance fields            |      |
+----------------------------+      |
                                      v
                             +----------------------+
                             | Klass metadata       |
                             | - class identity     |
                             | - field layout       |
                             | - method metadata    |
                             | - superclass         |
                             | - interfaces         |
                             +----------------------+
                                      |
                                      v
                                  Metaspace
~~~

Klass pointer không phải con trỏ tới đối tượng java.lang.Class mirror. Nó trỏ tới metadata nội bộ của HotSpot. Đối tượng Class mà Java reflection trả về là một object Java đại diện cho kiểu trong runtime và có liên kết với metadata đó.

### 5.2. Metadata lớp nằm ở đâu?

Trong HotSpot hiện đại, metadata class được quản lý trong Metaspace. Metaspace là vùng native memory dành cho metadata lớp, không phải Java heap thông thường.

Một số dữ liệu liên quan class có thể tồn tại ở nhiều nơi:

- Klass metadata và method metadata trong Metaspace.
- Class mirror như đối tượng java.lang.Class trong heap.
- Static field được truy cập thông qua class mirror hoặc cơ chế VM tùy phiên bản.
- Constant pool runtime và cấu trúc liên kết trong vùng metadata/runtime phù hợp.

Không nên mô tả toàn bộ dữ liệu class như một khối duy nhất nằm trong heap hoặc trong Metaspace. Cách tổ chức chính xác là chi tiết triển khai.

### 5.3. Klass pointer giúp JVM làm gì?

Khi JVM xử lý một object, metadata lớp giúp thực hiện:

- Kiểm tra kiểu và cast.
- Dispatch method theo kiểu runtime.
- Tìm field và offset field.
- Xác định superclass/interface.
- Xử lý reflection.
- Hỗ trợ GC quét tham chiếu theo layout của object.
- Tạo thông tin cho JIT và runtime.

Đây là lý do mỗi object cần được liên kết với metadata mô tả kiểu của nó.

### 5.4. Hai object cùng class dùng chung metadata

Hai instance của cùng một định nghĩa class thường trỏ tới cùng metadata Klass:

~~~text
Object A ----+
             |
             +----> Klass metadata: com.example.Order
             |
Object B ----+
~~~

Mỗi object có mark word và dữ liệu instance riêng. Metadata class được chia sẻ giữa các instance do cùng defining class loader tạo ra.

Nếu hai class loader định nghĩa hai class cùng tên nhị phân, chúng có hai định nghĩa lớp và metadata runtime khác nhau. Vì vậy, object từ hai loader không nhất thiết có thể cast qua lại dù tên lớp giống nhau.

## 6. Compressed pointers: compressed oops và compressed class pointers

### 6.1. Vì sao cần nén con trỏ?

Trên JVM 64-bit, địa chỉ/reference thường có thể cần 64 bit. Nếu mọi object reference đều dùng 8 byte, các object có nhiều field tham chiếu hoặc array object lớn có thể tiêu thụ nhiều heap hơn.

HotSpot có thể dùng compressed ordinary object pointers (compressed oops), biểu diễn reference heap bằng một giá trị hẹp hơn, thường 32 bit, rồi giải mã thành địa chỉ khi cần.

Lợi ích thường gặp:

- Giảm kích thước field reference.
- Giảm kích thước object array.
- Giảm footprint heap và áp lực cache.
- Có thể cho phép nhiều object nằm trong cùng dung lượng heap.

Cơ chế nén dựa trên heap base và shift/alignment phù hợp. Không nên coi giá trị 32-bit lưu trong object là địa chỉ tuyệt đối; nó thường cần được giải mã.

### 6.2. Compressed oops khác compressed class pointers

Hai cờ thường được nhắc tới:

- UseCompressedOops: nén ordinary object pointers, tức reference tới object trong heap.
- UseCompressedClassPointers: nén con trỏ tới class metadata/Klass trong header.

Chúng phục vụ hai loại con trỏ khác nhau.

| Loại | Trỏ tới | Ảnh hưởng thường thấy |
|---|---|---|
| Compressed oops | Object trong heap | Kích thước field reference và phần tử object array |
| Compressed class pointers | Klass metadata | Kích thước phần class pointer trong object header |

Một JVM có thể hỗ trợ cả hai, thường bật tự động theo điều kiện heap/platform, nhưng không nên giả định chúng luôn cùng trạng thái. Kiểm tra flags runtime thực tế.

### 6.3. Bố cục object 64-bit điển hình

Một ví dụ phổ biến trên HotSpot 64-bit có compressed class pointers:

~~~text
Object header (ví dụ phổ biến, không phải chuẩn JVM)

Offset 0:  8 bytes  Mark word
Offset 8:  4 bytes  Compressed Klass pointer
Offset 12: ...      Instance fields
             ...    Alignment padding
~~~

Nếu compressed class pointers bị tắt, Klass pointer có thể chiếm 8 byte:

~~~text
Object header (minh họa khi class pointer rộng 64-bit)

Offset 0:  8 bytes  Mark word
Offset 8:  8 bytes  Klass pointer
Offset 16: ...     Instance fields
             ...   Alignment padding
~~~

Khi object layout thay đổi, offset field và tổng kích thước object cũng có thể thay đổi. Không được ghi cứng offset từ một cấu hình rồi dùng trên máy khác.

### 6.4. Heap size ảnh hưởng compressed oops

Compressed oops chỉ có thể biểu diễn phạm vi địa chỉ nhất định sau khi giải mã. HotSpot chọn chế độ nén và cách giải mã dựa trên heap range, alignment và kiến trúc.

Khi heap vượt một ngưỡng phù hợp với chế độ nén, JVM có thể tắt compressed oops hoặc chọn chế độ khác. Ngưỡng cụ thể phụ thuộc cấu hình và implementation; không nên ghi nhớ một con số cố định rồi áp dụng cho mọi máy.

Một heap lớn hơn có thể làm giảm tỷ lệ nén hoặc tăng kích thước reference, từ đó tăng footprint của object graph. Nhưng heap lớn cũng có thể giảm áp lực GC. Cần đo cả footprint, throughput và latency.

### 6.5. Không đồng nhất compressed oops với pointer compression của CPU

Compressed oops là kỹ thuật biểu diễn reference do JVM quản lý. Nó không phải việc CPU tự động nén mọi địa chỉ 64-bit trong ứng dụng. JVM giải mã hoặc mã hóa reference theo quy tắc của runtime và có thể tối ưu phép toán đó trong mã máy.

## 7. Alignment, padding và kích thước object

### 7.1. Object thường được căn chỉnh

HotSpot thường căn chỉnh object theo một mức byte nhất định, phổ biến là 8 byte. Một object có kích thước logic 13 byte có thể cần được làm tròn lên 16 byte để đáp ứng alignment.

Căn chỉnh giúp truy cập bộ nhớ và một số thao tác runtime hiệu quả hơn, đồng thời hỗ trợ các giả định của collector và pointer compression.

Tùy chọn HotSpot như ObjectAlignmentInBytes có thể thay đổi mức căn chỉnh trong phạm vi JVM hỗ trợ. Thay đổi alignment có thể ảnh hưởng kích thước object, khả năng nén con trỏ và footprint toàn heap.

### 7.2. Ví dụ ước lượng object

Giả sử một class đơn giản:

~~~java
class Point {
    int x;
    int y;
}
~~~

Trong một cấu hình HotSpot 64-bit phổ biến với compressed class pointers và object alignment 8 byte, một layout minh họa:

~~~text
Mark word                    8 bytes
Compressed Klass pointer     4 bytes
int x                        4 bytes
int y                        4 bytes
------------------------------------
Tổng trước alignment        20 bytes
Làm tròn alignment          24 bytes
~~~

Con số 24 byte chỉ là ví dụ layout minh họa. Kết quả thực tế có thể khác do compact object headers, field layout, VM version, flags và alignment.

Một class có field reference cũng chịu ảnh hưởng của compressed oops:

~~~java
class Node {
    Object value;
    Node next;
    int flags;
}
~~~

Nếu reference là 4 byte, tổng layout có thể nhỏ hơn đáng kể so với trường hợp reference 8 byte. Tuy nhiên, padding và thứ tự field có thể làm thay đổi kích thước cuối cùng.

### 7.3. Field layout không được bảo đảm theo thứ tự source

Không nên giả định field luôn nằm trong object theo đúng thứ tự khai báo trong mã nguồn. JVM có thể sắp xếp field theo quy tắc triển khai nhằm căn chỉnh, giảm padding hoặc đáp ứng yêu cầu tương thích.

Field kế thừa cũng ảnh hưởng layout. HotSpot có thể đặt field của superclass và subclass theo một chiến lược nội bộ; offset thực tế cần được đo thay vì suy luận bằng mắt từ source.

Một số annotation hoặc tùy chọn đặc biệt, chẳng hạn @Contended trong các môi trường hỗ trợ, có thể thêm padding để giảm false sharing. Đây là chủ đề tối ưu bộ nhớ cache và không nên dùng tùy tiện vì tăng footprint.

### 7.4. Static field không nằm trong mỗi instance

Ví dụ:

~~~java
class Session {
    static int activeCount;
    long createdAt;
    Object owner;
}
~~~

activeCount là static field, dùng chung ở cấp lớp, không được nhân bản trong từng object Session như createdAt và owner.

Object header không lưu toàn bộ static state. Metadata lớp và cơ chế lưu static field thuộc quản lý class runtime, không phải phần instance data của mỗi object.

### 7.5. Array có thêm length

Với array, ngoài header thường có trường length. Ví dụ một int[10] cần vùng chứa 10 phần tử int cùng header và padding.

Kích thước có thể ước lượng theo:

~~~text
Array size ≈ aligned(
    object header
    + array length field
    + element count × element size
)
~~~

Với Object[], element size phụ thuộc compressed oops. Với long[], mỗi phần tử long chiếm 8 byte theo mô hình Java. Đây là công thức ước lượng; layout chính xác cần đo trên JVM đang chạy.

## 8. Compact Object Headers và thay đổi theo phiên bản

### 8.1. Vì sao HotSpot thay đổi object header?

Object header là overhead trên mỗi object. Trong ứng dụng tạo hàng triệu hoặc hàng tỷ object nhỏ, vài byte thêm trên mỗi object có thể tạo khác biệt đáng kể về heap footprint.

Các hướng tối ưu gồm:

- Nén class pointer.
- Nén object reference.
- Thay đổi cách biểu diễn lock state/hash/age.
- Giảm kích thước header bằng compact object headers.
- Thay đổi alignment hoặc field packing.

Các tối ưu này phải giữ đúng ngữ nghĩa Java: identity, synchronization, type checking, GC và reflection vẫn hoạt động như đặc tả.

### 8.2. Compact Object Headers

Một số bản HotSpot mới cung cấp hoặc thử nghiệm cơ chế Compact Object Headers, nhằm giảm overhead header bằng cách kết hợp hoặc nén thông tin trạng thái và class metadata hiệu quả hơn.

Trạng thái tính năng, tên flag và mức hỗ trợ phụ thuộc bản phát hành JDK. Ở những bản có hỗ trợ thử nghiệm, có thể gặp tùy chọn dạng:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
~~~

Không phải mọi bản JDK đều chấp nhận tùy chọn này. Hãy kiểm tra flags của đúng runtime trước khi thử:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
~~~

Compact headers có thể làm thay đổi cách diễn giải mark word, offset Klass metadata và kích thước object. Các sơ đồ header truyền thống có thể không còn đúng khi tính năng được bật.

Không nên bật tính năng thử nghiệm trong production chỉ vì giảm được vài byte theo một phép đo đơn lẻ. Cần kiểm tra tính ổn định, hỗ trợ vendor, giới hạn cấu hình và hiệu năng trên workload thực tế.

### 8.3. Biased locking và locking hiện đại

Tài liệu về HotSpot cũ có thể mô tả mark word với biased-lock bit. Biased locking được deprecated và tắt mặc định từ JDK 15. Các bản phát hành sau đó tiếp tục thay đổi chiến lược locking; không nên suy ra trạng thái hiện tại chỉ từ tài liệu của JDK 8 hoặc JDK 11.

Khi so sánh hai bản JDK, cần kiểm tra:

- Cơ chế locking mặc định của từng bản.
- Các flags locking có còn tồn tại hay đã bị loại bỏ.
- Cấu trúc mark word theo implementation.
- Kết quả JOL ở cùng kiến trúc và alignment.
- JFR hoặc benchmark về contention trên workload tương tự.

### 8.4. Vendor JVM và collector cũng có thể khác

HotSpot là một implementation JVM phổ biến, nhưng không phải mọi JVM đều dùng cùng object header. OpenJ9, GraalVM distribution hoặc các VM khác có thể có layout và cách quản lý object riêng.

Ngay trong HotSpot, collector và phiên bản có thể ảnh hưởng thông tin nội bộ được giữ trong header hoặc cấu trúc phụ trợ. Vì vậy, không nên coi kích thước object do JOL báo trên một vendor là giá trị chung cho Java.

## 9. Đo object layout bằng JOL

### 9.1. JOL là gì?

Java Object Layout (JOL) là bộ công cụ trong OpenJDK ecosystem giúp quan sát layout object, class và footprint trên JVM đang chạy.

JOL hữu ích để trả lời:

- Header chiếm bao nhiêu byte?
- Klass pointer có compressed không?
- Field nằm ở offset nào?
- Object có padding không?
- Array có header và length như thế nào?
- Một object graph tiêu thụ bao nhiêu bộ nhớ theo layout JVM hiện tại?

JOL phản ánh implementation và cấu hình hiện tại; nó không biến layout đó thành chuẩn Java portable.

### 9.2. Ví dụ dùng ClassLayout

Thêm dependency JOL Core vào dự án theo hướng dẫn phiên bản đang dùng. Ví dụ:

~~~java
import org.openjdk.jol.info.ClassLayout;

class Point {
    int x;
    int y;
}

public class LayoutDemo {
    public static void main(String[] args) {
        Point point = new Point();

        System.out.println(
            ClassLayout.parseInstance(point).toPrintable()
        );
    }
}
~~~

JOL có thể in ra offset, size và nội dung từng phần của object. Kết quả thường cho thấy mark word, class pointer, field và padding.

Với class chưa có instance hoặc muốn xem layout class:

~~~java
System.out.println(ClassLayout.parseClass(Point.class).toPrintable());
~~~

### 9.3. Đo graph và footprint

Một object có thể giữ nhiều object khác qua reference. Để xem footprint của object graph:

~~~java
import org.openjdk.jol.info.GraphLayout;

System.out.println(
    GraphLayout.parseInstance(root).toFootprint()
);
~~~

GraphLayout giúp ước lượng kích thước các object reachable từ root theo cách JOL duyệt graph. Nó không thay thế heap dump hoặc retained-size analysis của profiler: object có thể được chia sẻ giữa nhiều root, có reference yếu hoặc có các chi tiết GC/runtime không phản ánh bằng một phép đếm đơn giản.

### 9.4. Xác minh JOL có nhận diện được VM layout

JOL cần khả năng quan sát layout của JVM. Nếu môi trường chặn attach, thiếu quyền hoặc dùng implementation không được hỗ trợ đầy đủ, JOL có thể cảnh báo hoặc không xác định được một số thông tin.

Đọc cảnh báo của JOL thay vì chỉ lấy con số cuối. So sánh kết quả trên đúng JDK, vendor, kiến trúc và flags đang điều tra.

## 10. Kiểm tra JVM flags và cấu hình thực tế

### 10.1. Xem flags hiệu lực

Có thể in flags:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Tập trung vào các flags liên quan:

- UseCompressedOops.
- UseCompressedClassPointers.
- ObjectAlignmentInBytes.
- UseBiasedLocking trên những JDK cũ còn hỗ trợ.
- Các flag liên quan compact object headers nếu runtime có cung cấp.
- Các flag heap như InitialHeapSize và MaxHeapSize.

Tên và trạng thái flags phụ thuộc phiên bản/vendor. Một flag có thể là ergonomic, experimental, deprecated hoặc không còn tồn tại.

### 10.2. Xem flags của tiến trình đang chạy bằng jcmd

Với tiến trình Java đang chạy:

~~~bash
jcmd PID VM.flags
jcmd PID VM.flags -all
jcmd PID VM.info
~~~

Thay PID bằng process ID thực tế. VM.flags cho biết flags của tiến trình; VM.info cung cấp thêm thông tin JVM và môi trường. Lệnh có sẵn và mức chi tiết phụ thuộc JDK.

Không nên chỉ chạy java -XX:+PrintFlagsFinal trên shell rồi giả định đó là cấu hình của service. Service có thể dùng JDK khác, wrapper khác hoặc flags được truyền qua biến môi trường/launcher.

### 10.3. So sánh hai cấu hình

Để đánh giá tác động compressed oops hoặc class pointers, có thể tạo chương trình nhỏ và chạy trong hai cấu hình kiểm soát:

~~~bash
java -XX:+UseCompressedOops -cp app.jar LayoutDemo
java -XX:-UseCompressedOops -cp app.jar LayoutDemo
~~~

Chỉ thử các flags được runtime hiện tại hỗ trợ. Với compressed class pointers, có thể thử tương tự nếu JVM cho phép:

~~~bash
java -XX:-UseCompressedClassPointers -cp app.jar LayoutDemo
~~~

Không thay đổi nhiều flags cùng lúc nếu mục tiêu là xác định nguyên nhân. Ghi lại phiên bản JDK, heap size, object alignment, collector và kết quả JOL cho từng lần chạy.

## 11. Đọc object layout và suy luận bộ nhớ

### 11.1. Đừng chỉ cộng kích thước field

Giả sử class có:

~~~java
class Record {
    byte state;
    long timestamp;
    Object payload;
    int count;
}
~~~

Không thể lấy 1 + 8 + 4 + 4 rồi kết luận object chiếm 17 byte. Cần tính thêm:

- Mark word.
- Klass pointer.
- Alignment của từng field theo layout VM.
- Reference size theo compressed oops.
- Padding giữa field hoặc cuối object.
- Field kế thừa nếu có.
- Cấu hình compact header/alignment.

Dùng JOL để xác nhận thay vì dự đoán.

### 11.2. Object nhỏ có thể chịu overhead header lớn

Một object chỉ có một boolean vẫn cần header, và kích thước cuối cùng có thể lớn hơn nhiều so với một byte dữ liệu. Nếu ứng dụng tạo hàng triệu wrapper hoặc object nhỏ, header và padding có thể chiếm phần đáng kể.

Điều này không có nghĩa nên thay mọi object bằng primitive array hoặc cấu trúc phức tạp. Object model đem lại tính đóng gói, khả năng mở rộng và API dễ dùng. Tối ưu cần dựa trên profile và workload.

### 11.3. Reference size ảnh hưởng object graph

Nếu một node có nhiều reference, compressed oops có thể giảm đáng kể kích thước field reference. Nhưng lợi ích thực tế phụ thuộc tỷ lệ reference trong object graph.

Ví dụ:

~~~java
class TreeNode {
    TreeNode parent;
    TreeNode left;
    TreeNode right;
    Object value;
    int flags;
}
~~~

Bốn reference có thể chiếm 16 byte khi compressed oops dùng 4 byte mỗi reference, hoặc 32 byte khi mỗi reference chiếm 8 byte, chưa tính header, field và padding. Đây chỉ là phép so sánh phần reference; layout cuối cùng cần đo.

### 11.4. Alignment lớn hơn có thể tăng padding

Tăng ObjectAlignmentInBytes có thể giúp một số chế độ pointer compression hoặc truy cập bộ nhớ, nhưng cũng có thể tăng padding của nhiều object nhỏ.

Nếu mỗi object tăng thêm 8 byte và ứng dụng có hàng chục triệu object, phần overhead cộng dồn có thể lớn. Không nên thay alignment chỉ dựa trên một microbenchmark; cần đo heap footprint và GC behavior của ứng dụng thực.

## 12. Liên hệ với GC, heap dump và JFR

### 12.1. Heap dump cho thấy object và đường tham chiếu

Heap dump có thể giúp phân tích:

- Số lượng object theo class.
- Shallow size của từng object.
- Retained size của object graph.
- GC roots và đường tham chiếu giữ object sống.
- Các cấu trúc dữ liệu hoặc cache tiêu thụ heap.

Header thường được tính trong shallow size theo layout/format của công cụ, nhưng heap dump không nhất thiết trình bày trực tiếp từng bit mark word. Nếu cần layout byte cụ thể, dùng JOL hoặc công cụ phù hợp với JVM.

### 12.2. JFR giúp quan sát allocation và GC

Java Flight Recorder có thể ghi:

- Allocation theo class và stack trace.
- Garbage collection events.
- Object count/size trong một số loại sự kiện hoặc profile.
- Thread contention và monitor events.
- Thời gian và tải CPU liên quan tới workload.

JFR không phải công cụ đọc trực tiếp mark word của mọi object. Nó giúp hiểu allocation rate, object lifetime và GC pressure để xác định liệu tối ưu layout có ý nghĩa.

### 12.3. Kết hợp các công cụ

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Object cụ thể có layout byte như thế nào? | JOL ClassLayout |
| Object graph có footprint ra sao? | JOL GraphLayout, heap dump analyzer |
| Class nào tạo nhiều object? | JFR allocation events, profiler |
| Object nào giữ heap sống? | Heap dump, dominator tree, GC root path |
| JVM có bật compressed oops không? | jcmd VM.flags, PrintFlagsFinal |
| Object alignment hiện tại là bao nhiêu? | JVM flags |
| Class metadata tăng bất thường? | Metaspace metrics, GC log, jcmd VM.metaspace nếu hỗ trợ |
| Lock contention có đáng kể không? | JFR monitor/lock events, thread dump |

Không công cụ nào trả lời mọi câu hỏi. JOL giải thích layout, JFR giải thích hoạt động runtime theo thời gian, heap dump giải thích object graph đang sống và jcmd cho biết cấu hình JVM.

## 13. Tình huống thực tế

### 13.1. Heap tăng sau khi nâng cấp JDK

Ứng dụng sau khi nâng JDK có heap footprint cao hơn dù số lượng object gần như không đổi.

Các khả năng cần kiểm tra:

- Compressed oops hoặc compressed class pointers thay đổi trạng thái.
- Object alignment khác.
- Header layout thay đổi.
- Field layout thay đổi do compiler/VM.
- Dependency mới thêm field hoặc object trung gian.
- GC hoặc workload thay đổi làm object sống lâu hơn.

Quy trình:

1. Ghi lại JDK vendor/version và flags của tiến trình cũ/mới.
2. Dùng cùng workload và cùng heap constraints.
3. Đo các class tiêu biểu bằng JOL.
4. So sánh object count, shallow size và retained size trong heap dump.
5. Dùng JFR để kiểm tra allocation rate và lifetime.
6. Xác định chênh lệch do layout hay do object graph thay đổi.

### 13.2. Nhiều object nhỏ làm heap tiêu thụ lớn

Một ứng dụng lưu hàng triệu object wrapper hoặc node có ít field. Shallow size của từng object có thể lớn hơn dữ liệu hữu ích vì header và padding.

Các hướng xem xét:

- Dùng primitive collection nếu workload và API phù hợp.
- Gộp các object nhỏ vào cấu trúc compact hơn.
- Tránh tạo object tạm không cần thiết trong hot path.
- Dùng object pooling chỉ khi đo được lợi ích và quản lý lifecycle an toàn.
- Giữ thiết kế object rõ ràng nếu chi phí không phải bottleneck.

Trước khi thay đổi mô hình dữ liệu, đo tỷ lệ header/padding trên các class thực tế bằng JOL và kiểm tra allocation profile.

### 13.3. Synchronized chậm sau khi tính identity hash

Một ứng dụng gọi System.identityHashCode() cho object được dùng làm monitor. Sau một thay đổi, contention hoặc throughput có vẻ khác.

Cần kiểm tra:

- Object có thường xuyên bị khóa đồng thời không?
- Identity hash được tính trước hay trong lúc object đang locked?
- Monitor inflation và contention có tăng không?
- JDK đã thay đổi locking implementation chưa?
- Có thể dùng khóa riêng (private lock object) để tách identity hash của domain object khỏi monitor không?

Không kết luận identity hash là nguyên nhân chỉ từ tương quan. Dùng JFR lock events, benchmark và kiểm tra các thay đổi workload.

### 13.4. Tắt compressed oops làm heap tăng

Nếu tắt compressed oops, mỗi reference có thể rộng hơn. Các object chứa nhiều reference và object array có thể tăng kích thước.

Điều này có thể làm:

- Heap occupancy tăng.
- Cache locality giảm.
- GC phải quét nhiều byte hơn.
- Số object vừa heap có thể chứa giảm.

Tuy nhiên, cấu hình không nén có thể phù hợp trong một số môi trường heap rất lớn hoặc ràng buộc địa chỉ cụ thể. Chỉ quyết định sau khi đo throughput, latency và footprint.

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng JVM Specification quy định mark word.** Mark word là chi tiết triển khai của HotSpot, không phải bố cục bắt buộc của mọi JVM.
2. **Cho rằng mark word luôn chứa đồng thời hash, lock và age.** Các bit có thể được diễn giải khác nhau tùy trạng thái và phiên bản.
3. **Cho rằng Klass pointer trỏ tới java.lang.Class object.** Nó liên kết object với metadata Klass nội bộ; Class mirror là object Java riêng.
4. **Cho rằng compressed oops và compressed class pointers là một.** Một loại nén reference tới object heap, loại kia nén con trỏ metadata lớp.
5. **Cho rằng identity hash code là địa chỉ object.** Hash không phải địa chỉ và không được bảo đảm duy nhất.
6. **Cho rằng gọi hashCode() luôn ghi identity hash vào mark word.** Class có thể override hashCode; System.identityHashCode mới yêu cầu identity hash theo API.
7. **Cho rằng mỗi synchronized đều tạo monitor nặng.** HotSpot có đường khóa nhanh và chiến lược locking thay đổi theo phiên bản.
8. **Cho rằng biased locking là mặc định trên JDK hiện đại.** Cơ chế này đã deprecated và tắt mặc định từ JDK 15; cần kiểm tra runtime cụ thể.
9. **Cho rằng GC age là tuổi theo giây.** Age là thông tin nội bộ liên quan chu kỳ thu gom/promotion, không phải thời gian tồn tại.
10. **Cho rằng field nằm đúng thứ tự source.** VM có thể sắp xếp field và thêm padding.
11. **Cho rằng static field nằm trong từng object.** Static state thuộc phạm vi class, không được nhân bản trong mỗi instance.
12. **Cho rằng kích thước object chỉ bằng tổng field.** Cần tính header, alignment, padding và reference width.
13. **Cho rằng JOL cho một con số portable.** JOL đo layout của JVM/configuration đang chạy.
14. **Cho rằng tăng heap luôn làm object nhỏ hơn hoặc lớn hơn theo một quy tắc cố định.** Heap size có thể ảnh hưởng compressed pointers, nhưng kết quả phụ thuộc runtime.
15. **Cho rằng tắt compressed oops luôn cải thiện hiệu năng.** Reference rộng hơn có thể tăng memory traffic và footprint.
16. **Cho rằng compact object headers có mặt ở mọi JDK.** Tính năng và flags phụ thuộc phiên bản/vendor, có thể là thử nghiệm.
17. **Cho rằng có thể dựa vào offset header trong code ứng dụng.** Offset nội bộ không phải API ổn định và có thể thay đổi giữa build.

## Kết luận

Trong HotSpot, object header thường chứa mark word và Klass pointer; array còn có trường length. Mark word là vùng trạng thái linh hoạt, có thể liên quan tới locking, identity hash code và GC age. Klass pointer kết nối object với metadata lớp, trong khi instance fields chứa dữ liệu riêng của object. Compressed oops và compressed class pointers giảm kích thước hai loại reference khác nhau; alignment và padding tiếp tục ảnh hưởng tổng footprint.

Bố cục cụ thể thay đổi theo JVM implementation, kiến trúc, phiên bản JDK, heap size và flags. Hãy dùng JOL để đo layout, jcmd để xác nhận cấu hình, JFR để hiểu allocation/GC/locking và heap dump để phân tích object graph. Dùng các con số đó để đưa ra quyết định tối ưu có kiểm chứng, không đưa giả định về mark word hoặc object offset vào logic ứng dụng.
