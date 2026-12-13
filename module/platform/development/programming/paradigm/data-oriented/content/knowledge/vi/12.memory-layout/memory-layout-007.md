# Căn chỉnh, phần đệm và giới hạn kiểm soát bố trí trên JVM

Trong **Data-Oriented Programming (DOP)**, cấu trúc dữ liệu là một phần của hợp đồng xử lý: trường nào mang ý nghĩa gì, ai sở hữu giá trị, ai được phép thay đổi, và phép biến đổi nào nhận/trả những giá trị đó. Nhưng khi một pipeline xử lý hàng triệu bản ghi, biểu diễn logic giống nhau chưa chắc có **chi phí bộ nhớ và truy cập CPU giống nhau**. Hai lớp chứa cùng các trường có thể mang theo header, tham chiếu và khoảng trống do căn chỉnh; hai luồng ghi hai giá trị độc lập vẫn có thể tranh chấp cùng cache line.

Bài học thuộc chương **Bố trí bộ nhớ** của module `DATA_ORIENTED_PROGRAMMING`. Ta sẽ tìm hiểu **căn chỉnh** (*alignment*), **phần đệm** (*padding*), bố trí object/array trên **JVM**, rủi ro *false sharing*, và nhất là **giới hạn những gì Java thực sự cho phép kiểm soát**. Sau đó liên hệ với cấu trúc theo cột (SoA), ECS, xử lý theo lô và SIMD, nhưng không đánh đổi tính đúng đắn lấy những giả định không được ngôn ngữ hoặc JVM bảo đảm.

Sau bài này, bạn có thể:

1. Phân biệt kích thước dữ liệu nghiệp vụ với kích thước object trong heap, gồm header, tham chiếu và padding.
2. Giải thích vì sao thứ tự khai báo field không đồng nghĩa thứ tự byte vật lý được cam kết.
3. Nhận biết padding nội bộ/cuối object và *false sharing* giữa nhiều luồng.
4. Phân biệt hợp đồng của Java với chi tiết triển khai của HotSpot hoặc một phiên bản JVM cụ thể.
5. Thiết kế lõi tính toán trên mảng nguyên thủy có quyền sở hữu rõ, không phụ thuộc vào layout object nội bộ.
6. Sử dụng công cụ đo layout và benchmark đúng phạm vi, tránh suy diễn “tối ưu chắc chắn nhanh hơn”.

## 1. Căn chỉnh và phần đệm là gì?

**Căn chỉnh bộ nhớ** là quy tắc hoặc đặc tính một giá trị được đặt ở địa chỉ phù hợp với một ranh giới byte nhất định. Ví dụ, “căn chỉnh 8 byte” nói rằng địa chỉ bắt đầu là bội số của 8. Một số kiến trúc/lệnh truy cập hiệu quả hơn khi dữ liệu căn chỉnh phù hợp; với một số cách truy cập khác, đọc lệch ranh giới có thể cần thêm công việc hoặc bị hạn chế.

**Phần đệm** là số byte không trực tiếp mang giá trị trường nghiệp vụ nhưng tồn tại để đáp ứng căn chỉnh, metadata hoặc chính sách bố trí. Nó có thể xuất hiện:

- **Giữa các trường:** để trường tiếp theo bắt đầu ở vị trí thích hợp.
- **Cuối object:** để tổng kích thước object thỏa yêu cầu căn chỉnh/bố trí.
- **Trong cấu trúc được padding chủ đích:** để cách xa các trường bị nhiều luồng ghi hoặc tách vùng dữ liệu theo cache line.
- **Ở cấp mảng/buffer:** do header, phần đầu và phần cuối, hoặc sức chứa đã cấp phát lớn hơn dữ liệu đang sử dụng.

### 1.1. Mô hình byte để hiểu padding

Giả sử một cấu trúc giả định chứa `byte flag`, `long counter` và `int status`, và *giả sử riêng cho sơ đồ* `long` cần bắt đầu tại bội số của 8:

```text
Byte offset:  0       1 ... 7   8 ... 15     16 ... 19   20 ... 23
             +------+---------+------------+-----------+----------+
Nội dung:    | flag | padding |  counter   |  status   | padding  |
             +------+---------+------------+-----------+----------+
Kích thước trường: 1 + 8 + 4 = 13 byte.
Kích thước phần sơ đồ: 24 byte vì có 11 byte padding.
```

**Cực kỳ quan trọng:** đây là **một sơ đồ minh họa**, không phải kết quả mà JVM buộc phải tạo cho class Java có ba trường ấy. Object Java còn có header; HotSpot có thể bố trí lại field, dùng quy tắc căn chỉnh khác hoặc tối ưu việc cấp phát. Không suy ra “mọi object loại này dài 24 byte” từ sơ đồ.

### 1.2. Java chỉ định chiều rộng kiểu nguyên thủy, không cam kết mọi địa chỉ

Java xác định miền giá trị và độ rộng cơ bản cho các kiểu số như `byte` (8 bit), `short`/`char` (16 bit), `int`/`float` (32 bit) và `long`/`double` (64 bit). Tuy nhiên, **tổng kích thước object Java không bằng tổng chiều rộng trường**, và đặc tả ngôn ngữ không cung cấp một hàm tiêu chuẩn “địa chỉ field thứ k là bao nhiêu”.

Đặc biệt, `boolean` là kiểu logic chỉ mang `true/false`; không được lấy “1 bit trong chương trình” để khẳng định `boolean[]` hoặc trường `boolean` luôn tốn đúng một bit hay một byte trên mọi JVM.

## 2. Phía sau một object Java

Một object thông thường trên một JVM điển hình có:

1. **Metadata của object**, thường gọi là *object header*: thông tin phục vụ runtime như nhận diện lớp và quản lý trạng thái object; cách mã hóa phụ thuộc JVM.
2. **Các trường dữ liệu** kiểu nguyên thủy hoặc ô tham chiếu tới object khác.
3. **Khoảng padding/căn chỉnh**, nếu cần theo chính sách triển khai.

Với object mảng, runtime còn phải quản lý **độ dài mảng**; phần tử mảng kiểu nguyên thủy không phải object bao riêng lẻ. Dưới đây là hình dung khái niệm:

```mermaid
flowchart LR
    subgraph A["Object thông thường"]
      H["Header JVM"] --> F1["Field nguyên thủy"]
      F1 --> R["Ô tham chiếu"]
      R --> PAD["Padding có thể có"]
    end
    R -. "trỏ tới" .-> OTHER["Object khác trong heap"]
    subgraph B["int[]"]
      AH["Header + độ dài"] --> V["Vùng phần tử int"]
      V --> AP["Căn chỉnh cuối nếu cần"]
    end
```

Các ô trên sơ đồ **không thể hiện thứ tự offset được Java bảo đảm**. GC có thể di chuyển object trong những thời điểm nhất định, JVM có thể sử dụng các định dạng header khác nhau, và JIT có thể loại bỏ cấp phát một object trung gian khi chứng minh nó không cần tồn tại vật lý.

### 2.1. HotSpot 64-bit, compressed references và object header

Trên một số cấu hình HotSpot 64-bit phổ biến, **compressed ordinary object pointers** (*compressed oops*) giúp ô tham chiếu chiếm ít byte hơn một con trỏ 64-bit nguyên vẹn. Có cấu hình dùng tham chiếu 4 byte thay vì 8 byte; việc có dùng hay không phụ thuộc phiên bản JVM, kích thước heap, chính sách khởi động và kiến trúc.

Tương tự, kích thước/định dạng object header và cách mã hóa thông tin lớp có thể thay đổi theo JDK và cấu hình (kể cả các thử nghiệm tối ưu header ở những bản JVM mới). Vì vậy, con số “header object luôn 12 byte” hoặc “tham chiếu Java luôn 8 byte” đều **không phải hợp đồng di động**.

Một ví dụ mô phỏng thường dùng để phát hiện sai lầm trong ước lượng:

```java
final class Reading {
    byte quality;
    long timestampMillis;
    int count;
}
```

Tổng payload kiểu số là `1 + 8 + 4 = 13` byte. Nhưng nếu tạo một triệu `Reading`, lượng heap thực tế còn có metadata, căn chỉnh, bảng tham chiếu nếu lưu bằng `Reading[]`, và chi phí hệ thống quản lý bộ nhớ. **Không** được nhân thẳng `13 × 1_000_000` rồi coi đó là kích thước toàn bộ đồ thị object.

### 2.2. Thứ tự khai báo field không phải một ABI nhị phân

Ví dụ:

```java
final class Packet {
    byte type;
    long requestId;
    int payloadLength;
    boolean valid;
}
```

Ta có thể đọc thứ tự khai báo trong nguồn, nhưng **không được dùng thứ tự đó để tự suy ra offset thực tế** hoặc gửi thẳng object Java dưới dạng byte của một giao thức mạng. JVM có thể bố trí các field khác nhau để giảm phần đệm; class cha/con và các chiến lược tối ưu khác cũng có thể ảnh hưởng.

Nếu nghiệp vụ yêu cầu dữ liệu nhị phân có layout chính xác trên đĩa hoặc mạng, hãy **định nghĩa định dạng serialize tường minh** (byte order, độ rộng, offset, version, padding nếu có) rồi mã hóa/giải mã bằng API phù hợp, chẳng hạn `ByteBuffer`. Đừng xem một Java object như một `struct` C có ABI ổn định.

### 2.3. `record` không tự biến thành struct inline

Java `record` hữu ích để mô tả dữ liệu và tạo hợp đồng dễ đọc:

```java
record Position(float x, float y) {}
Position[] positions = new Position[100_000];
```

Với Java 17 thông thường, `positions` là **mảng tham chiếu đến các object `Position`**, không phải một khối liên tục chứa trực tiếp từng cặp `float`. Tính cô đọng của cú pháp `record` không phải bảo đảm về cách các phần tử của object array được pack trong heap.

Nếu cần luồng `x`, `y` thực sự là mảng primitive liên tiếp để xử lý số học, có thể dùng `float[] x` và `float[] y`. Đây là lựa chọn **bố trí dữ liệu chủ động ở cấp cấu trúc**, không phải yêu cầu JVM công bố offset trường của một record.

## 3. Padding ảnh hưởng bộ nhớ và cache như thế nào?

Padding không phải lúc nào cũng xấu: nó có thể là cái giá cần thiết để CPU hoặc runtime xử lý object an toàn và hiệu quả. Nhưng với hàng triệu phần tử nhỏ, **overhead trên mỗi object** có thể trở thành phần lớn working set.

| Vùng chi phí | Khi nào xuất hiện | Tác động khả dĩ |
| --- | --- | --- |
| Header object | Nhiều object nhỏ | Bộ nhớ cao hơn payload; áp lực GC. |
| Ô tham chiếu | Mảng `Reading[]` hoặc `List<Reading>` | Cần đọc tham chiếu trước khi đọc trường của object. |
| Padding giữa/cuối field | Căn chỉnh theo chính sách triển khai | Kích thước object có thể lớn hơn tổng các trường. |
| Sức chứa dư | `ArrayList` và cấu trúc có khả năng mở rộng | Dung lượng đã cấp phát có thể cao hơn số phần tử logic. |
| Cấu trúc heap rải rác | Object được cấp phát nhiều thời điểm | Giảm tính cục bộ khi duyệt các giá trị cùng loại. |
| Padding chủ động chống tranh chấp | Cấu trúc đồng thời | Thêm RAM để giảm trao đổi quyền sở hữu cache line. |

### 3.1. Mảng nguyên thủy là cách giảm overhead *trên mỗi phần tử*

Với `int[]` gồm `N` phần tử, payload số có kích thước `4N` byte, cộng header/căn chỉnh của **một object mảng**. Với `long[]`, payload là `8N` byte. Đây là cách tính phần dữ liệu, không phải lời hứa về tổng `getObjectSize` ở mọi JVM.

Với `Integer[]`, mỗi ô chứa tham chiếu; object `Integer` nằm ở nơi khác nếu tồn tại vật lý. Giá trị wrapper được cache hoặc tối ưu JIT có thể thay đổi lượng cấp phát. Nhưng khi dữ liệu dài hạn gồm nhiều object phân biệt, mảng primitive thường tránh được đáng kể header và pointer chasing.

**Ví dụ cỡ lớn:** một triệu `int` có payload khoảng **4 MB** thập phân (xấp xỉ **3,81 MiB**). Nếu còn có một triệu `long`, payload của hai cột là **12 MB** trước khi tính header và cấu trúc quản lý. Đừng cộng thêm một “con số header chuẩn” lấy từ máy khác mà không đo cấu hình đang chạy.

### 3.2. Căn chỉnh và bố trí vật lý không phải lúc nào cùng tối ưu

Một struct với nhiều field có thể giảm padding bằng cách đổi thứ tự, nhưng trên JVM **người viết Java không kiểm soát được việc đó một cách di động**. Ngay cả khi một thủ thuật bố trí có vẻ giảm số byte, thuật toán vẫn có thể chậm hơn nếu:

- Thao tác chính cần đọc nhiều trường rải trong heap.
- Có nhiều chuyển đổi AoS ↔ SoA giữa các tầng xử lý.
- Các luồng ghi vào cùng cache line gây tranh chấp.
- Working set vừa cache nên overhead tối ưu nhỏ hơn chi phí code phức tạp.

Điều cần đo là **thông lượng, độ trễ và số byte cấp phát của toàn pipeline**, không chỉ kích thước lý thuyết của một class.

## 4. Cache line và false sharing

Một **cache line** là đơn vị dữ liệu thường được trao đổi giữa các cấp cache và dùng trong cơ chế coherence của nhiều CPU. Kích thước **64 byte** là phổ biến, nhưng không phải bất biến phần cứng. Có thể xuất hiện vấn đề ngay cả khi hai biến **không cùng object** nhưng nằm gần nhau trong cùng vùng cache line.

### 4.1. True sharing và false sharing khác nhau

- **True sharing:** nhiều luồng thực sự cùng truy cập một giá trị được chia sẻ, đặc biệt có thao tác ghi. Đồng bộ và cache coherence là cần thiết theo ý nghĩa chương trình.
- **False sharing:** nhiều luồng ghi **những vị trí dữ liệu độc lập về mặt logic** nhưng các vị trí đó lại cùng một cache line. CPU có thể phải chuyển quyền sở hữu line qua lại, dù không hề có tranh chấp trên cùng một biến nghiệp vụ.

```text
Cache line minh họa (64 byte)
+--------------------------------------------------------------+
| counterA | counterB | ... padding/field khác ...              |
+--------------------------------------------------------------+
  Thread A     Thread B
  chỉ ghi A    chỉ ghi B

Hai địa chỉ khác nhau nhưng có thể cùng một đơn vị coherence.
```

Nếu thread A và B liên tục cập nhật hai counter nằm trên cùng line, cache line có thể bị trao đổi giữa các lõi. Đây là **chi phí chia sẻ giả**; nó không nhất thiết xuất hiện với cùng mức độ trên mọi CPU/JVM và cần đo.

### 4.2. Ví dụ Java: hai counter độc lập

```java
final class Counters {
    volatile long requestsA;
    volatile long requestsB;
}

// Giả sử chỉ thread A ghi requestsA, chỉ thread B ghi requestsB.
// Đây là mô hình giải thích, không phải một benchmark.
```

Hai trường `volatile` thể hiện giá trị được đọc/ghi với các quy tắc visibility/order của Java Memory Model. Chúng **không bảo đảm hai trường nằm cùng cache line**; điều đó cần đo/kiểm tra ở JVM mục tiêu. Ngược lại, `volatile` **không biến `requestsA++` thành phép tăng nguyên tử** nếu nhiều writer cùng tăng cùng một trường.

Nếu mỗi trường chỉ có một writer, ví dụ có thể mô phỏng tác động của bố trí. Nếu nhiều writer cập nhật một counter, cần giải pháp về **tính nguyên tử** như `AtomicLong`, khóa, hoặc bộ đếm phân tán `LongAdder` tùy yêu cầu; padding **không** thay thế cho cơ chế đồng bộ.

### 4.3. `@Contended`, padding thủ công và `LongAdder`

Trên HotSpot có annotation nội bộ mang ý tưởng `@Contended` nhằm hỗ trợ tách một số vùng dữ liệu để giảm false sharing. Nhưng:

- Nó **không thuộc API Java SE di động**, có thể đòi cấu hình JVM/quyền truy cập module riêng và chịu giới hạn sử dụng tùy phiên bản.
- Nó không bảo đảm lời giải hiệu năng cho mọi bố trí, CPU hoặc workload.
- Tự chèn nhiều field giả `long p1, p2, ...` cũng **không phải cam kết** JVM sẽ giữ nguyên thứ tự, offset hoặc khoảng cách giữa các trường quan trọng.

Với bài toán nhiều luồng tăng một bộ đếm tổng, có thể cân nhắc `LongAdder` của thư viện chuẩn:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder completed = new LongAdder();
// Nhiều thread có thể gọi completed.increment().
completed.increment();
long approximateNow = completed.sum();
```

`LongAdder` phân tán tranh chấp trên các ô nội bộ khi cần và thường có lợi ở kịch bản cập nhật đồng thời cao. Nhưng `sum()` **không phải một snapshot nguyên tử** khi các thread vẫn đang cập nhật. Không dùng nó thay cho số dư giao dịch hoặc bộ đếm đòi kiểm soát chính xác theo transaction. Hãy chọn cấu trúc dựa trên **ngữ nghĩa và mức contention**.

## 5. Những giới hạn Java/JVM phải hiểu trước khi “tinh chỉnh layout”

### 5.1. Điều Java bảo đảm và điều JVM có thể thay đổi

| Chủ đề | Có thể dựa vào trong mã Java | Không nên giả định di động |
| --- | --- | --- |
| Kiểu nguyên thủy | Miền giá trị và toán tử theo đặc tả | Object chứa kiểu đó luôn có offset cụ thể. |
| `int[]` | Chỉ số liên tiếp về mặt logic, độ dài cố định, giá trị mặc định 0 | Địa chỉ byte của phần tử đầu luôn là cùng một offset header trên mọi JVM. |
| `Object` / `record` | Trường và hành vi truy cập đúng theo ngôn ngữ | Thứ tự khai báo bằng thứ tự vật lý; record là struct inline. |
| `Integer[]` | Các phần tử là tham chiếu hoặc `null` | Mỗi wrapper nằm ngay cạnh ô tham chiếu hoặc có kích thước cố định toàn JVM. |
| `volatile` | Quy tắc visibility/order của Java Memory Model | Padding tự động, atomic increment hoặc không false sharing. |
| `synchronized` / `AtomicLong` | Đồng bộ/atomic semantics theo API | Khóa sẽ rẻ, không tranh chấp hoặc object layout cố định. |
| `ByteBuffer` | Ghi/đọc byte theo vị trí và byte order được chọn | Byte order mặc định giống wire format; heap object field tương ứng offset byte. |
| JVM GC/JIT | Hành vi Java vẫn phải đúng theo ngôn ngữ | Đối tượng nhất định luôn tồn tại vật lý ở cùng địa chỉ suốt chương trình. |

Đặc tả Java định nghĩa **hành vi có thể quan sát được**, còn layout là quyền triển khai trong giới hạn giữ nguyên hành vi ấy. Một kết quả đo trên HotSpot 64-bit của máy phát triển là dữ liệu hữu ích, **không phải ABI mà các phiên bản JVM khác phải tuân theo**.

### 5.2. Vì sao phản chiếu (*reflection*) không trả được offset chuẩn?

Reflection cho phép đọc metadata như tên field và kiểu field, nhưng không có API Java SE tổng quát để biến “field `counter`” thành một địa chỉ cố định đáng tin trên mọi JVM. `VarHandle` giúp truy cập biến theo những chế độ memory ordering cụ thể; nó cũng **không phải API thiết kế layout object tùy ý**.

Các cơ chế nội bộ kiểu `Unsafe` có thể cung cấp primitive truy cập offset trên một số JVM, nhưng phải chịu ràng buộc version/module, khả năng bị hạn chế, rủi ro an toàn bộ nhớ và thay đổi triển khai. Chúng không biến object layout thành hợp đồng di động; không nên dùng chỉ để tối ưu một class nghiệp vụ.

### 5.3. Direct buffer có cho phép kiểm soát nhiều hơn không?

`ByteBuffer.allocateDirect` tạo buffer phục vụ truy cập byte ở vùng nhớ trực tiếp, có thể phù hợp khi giao tiếp native/I/O. Nó cho phép sử dụng **offset do ứng dụng định nghĩa** để serialize dữ liệu, độc lập với thứ tự field của object Java.

Trong Java 17 có thể dùng `alignedSlice(unitSize)` trên `ByteBuffer` để tạo view bắt đầu ở một địa chỉ phù hợp với ranh giới căn chỉnh yêu cầu, nếu điều kiện API và bộ nhớ cho phép:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer raw = ByteBuffer.allocateDirect(96);
ByteBuffer aligned = raw.alignedSlice(Long.BYTES)
    .order(ByteOrder.LITTLE_ENDIAN);

if (aligned.capacity() < 2 * Long.BYTES) {
    throw new IllegalStateException("Không đủ vùng đệm đã căn chỉnh");
}
aligned.putLong(0, 123456L);
aligned.putLong(Long.BYTES, 789L);

System.out.println(aligned.getLong(0)); // 123456.
System.out.println(aligned.alignmentOffset(0, Long.BYTES)); // 0.
```

Giải thích hợp đồng:

- `alignedSlice(8)` yêu cầu một slice có địa chỉ đầu tương ứng bội số của 8 khi được hỗ trợ; phần đầu/cuối của buffer gốc có thể bị bỏ qua. Không nên suy từ đó rằng mọi object Java trong heap cũng căn chỉnh như vậy.
- `ByteOrder.LITTLE_ENDIAN` được đặt **tường minh** để chương trình không phụ thuộc mặc định của `ByteBuffer`; mã hóa file/network phải nêu byte order.
- `raw` và `aligned` **chia sẻ vùng nhớ**; đây không phải deep copy. Không sửa qua một view trong khi view khác đang được dùng mà thiếu hợp đồng quyền sở hữu.
- Vùng direct có vòng đời/quản lý riêng; không cấp phát một direct buffer lớn cho mỗi bản ghi nhỏ mà không quản lý tài nguyên. Một số khả năng căn chỉnh hoặc giới hạn unit size tùy implementation, nên xử lý exception và kiểm thử ở nền tảng đích.

**Đừng đánh đồng địa chỉ căn chỉnh với tính đúng của giao thức nhị phân.** Byte order, độ rộng số, phiên bản định dạng, giới hạn buffer và validation vẫn phải được định nghĩa.

### 5.4. Native memory và các API mới hơn

Các API quản lý vùng nhớ ngoài heap hoặc foreign memory trên những JDK mới có thể hỗ trợ segment, phạm vi vòng đời và bố trí dữ liệu tường minh hơn so với object Java thông thường. **Khả năng sử dụng và cú pháp phải kiểm tra theo phiên bản JDK mục tiêu**, không nên chèn một ví dụ API mới vào ứng dụng Java 17 rồi giả định nó có sẵn. Việc quản lý native memory cũng cần quan tâm đến ownership, bounds và đồng bộ, không chỉ alignment.

## 6. Thiết kế thay vì ép field offset: AoS và SoA

Để giảm sự phụ thuộc vào layout object, cách thực dụng là đổi **đơn vị dữ liệu được lưu** ở lõi tính toán, giữ nguyên hợp đồng tại ranh giới.

### 6.1. AoS ở mức object Java

```java
record Sample(int sensorId, long epochMillis, Integer count) {}

Sample[] samples = {
    new Sample(11, 1700000000000L, 12),
    new Sample(11, 1700000001000L, null),
    new Sample(12, 1700000001000L, 0),
};
```

Các `Sample` là object được tham chiếu bởi mảng `Sample[]`. `Integer count` cho phép trạng thái thiếu, nhưng có thể kéo theo wrapper và unboxing; giá trị `null` khác `0`. Khi duyệt mảng, CPU có thể cần theo các tham chiếu tới object rồi tới wrapper.

Ưu điểm là biểu diễn bản ghi dễ đọc, dễ truyền qua API hoặc lớp domain. Nhược điểm ở vùng dữ liệu lớn là khả năng có nhiều header, tham chiếu và bước tải bộ nhớ.

### 6.2. SoA bằng mảng nguyên thủy và validity bitmap

Thay vì mỗi object mang mọi field, đặt các cột song song:

```text
sensorIds[]     = [11, 11, 12]
epochMillis[]   = [t0, t1, t1]
counts[]        = [12,  0,  0]
presentBits     = [ 1,  0,  1]
```

Vị trí `counts[1] = 0` **không phải phép đo 0** vì `presentBits[1] = 0`. Nhưng `counts[2] = 0` là kết quả thật, vì bit hiện diện bằng 1. SoA giúp các vòng lặp chỉ quan tâm đến `counts[]` tránh phải đọc `sensorIds[]` và `epochMillis[]` nếu không cần.

**Điều kiện bắt buộc:** mọi cột và bitmap phải dùng **cùng chỉ số dòng**. Nếu xóa, lọc hoặc hoán vị một cột mà không thực hiện tương ứng trên các cột khác, số lượng sẽ bị ghép nhầm sang cảm biến khác. Đây là lỗi hợp đồng dữ liệu, không chỉ là lỗi tối ưu.

## 7. Ví dụ Java 17 đầy đủ: snapshot theo cột, không phụ thuộc offset object

Ví dụ này nhận danh sách `Sample` ở ranh giới nghiệp vụ, xác thực và chụp snapshot vào mảng nguyên thủy. Nó không cố áp một kích thước object hoặc field offset cố định.

**Hợp đồng dữ liệu:**

1. `sensorId` và `epochMillis` không âm, có kiểu lần lượt là `int` và `long`.
2. `count` có thể là `null` (chưa có dữ liệu) hoặc số nguyên không âm; **0 là một phép đo hợp lệ**.
3. Đầu vào không bị nơi khác thay đổi **trong lúc snapshot đang đọc**. Điều này không tự được bảo đảm bằng `List`; adapter hoặc người sở hữu nguồn phải bảo đảm.
4. Snapshot tự sở hữu các mảng `sensorIds`, `timestamps`, `counts` và một `BitSet` đánh dấu hiện diện.
5. Không trả trực tiếp buffer nội bộ; lời gọi chỉ đọc hoặc trả bản sao.
6. Phép tính tổng sử dụng `long` và kiểm tra tràn; nó chỉ tính các phần tử thật sự hiện diện.

### 7.1. Mã Java có thể chạy độc lập

```java
import java.util.ArrayList;
import java.util.BitSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalInt;

public final class LayoutAwareBatchDemo {
    record Sample(int sensorId, long epochMillis, Integer count) {}

    static final class Batch {
        private final int[] sensorIds;
        private final long[] timestamps;
        private final int[] counts;
        private final BitSet present;

        private Batch(int[] ids, long[] times, int[] values, BitSet bits) {
            sensorIds = ids;
            timestamps = times;
            counts = values;
            present = bits;
        }

        static Batch snapshot(List<Sample> source) {
            Objects.requireNonNull(source, "source");
            int size = source.size();
            int[] ids = new int[size];
            long[] times = new long[size];
            int[] values = new int[size];
            BitSet bits = new BitSet(size);

            for (int i = 0; i < size; i++) {
                Sample row = Objects.requireNonNull(
                    source.get(i), "sample[" + i + "]");
                if (row.sensorId() < 0 || row.epochMillis() < 0) {
                    throw new IllegalArgumentException(
                        "Mã cảm biến/thời gian không hợp lệ ở " + i);
                }
                ids[i] = row.sensorId();
                times[i] = row.epochMillis();

                Integer number = row.count();
                if (number != null) {
                    if (number < 0) {
                        throw new IllegalArgumentException(
                            "Số lượng âm ở dòng " + i);
                    }
                    values[i] = number; // Unbox sau khi kiểm tra null.
                    bits.set(i);
                }
            }
            return new Batch(ids, times, values, bits);
        }

        int size() {
            return counts.length;
        }

        OptionalInt countAt(int index) {
            Objects.checkIndex(index, size());
            return present.get(index)
                ? OptionalInt.of(counts[index])
                : OptionalInt.empty();
        }

        int presentCount() {
            return present.cardinality();
        }

        long sumPresent() {
            long total = 0L;
            for (int i = 0; i < counts.length; i++) {
                if (present.get(i)) {
                    total = Math.addExact(total, (long) counts[i]);
                }
            }
            return total;
        }

        int[] sensorIdsCopy() {
            return sensorIds.clone();
        }

        long[] timestampsCopy() {
            return timestamps.clone();
        }
    }

    public static void main(String[] args) {
        List<Sample> input = new ArrayList<>(List.of(
            new Sample(11, 1700000000000L, 12),
            new Sample(11, 1700000001000L, null),
            new Sample(12, 1700000001000L, 0),
            new Sample(12, 1700000002000L, 7)
        ));

        Batch batch = Batch.snapshot(input);
        input.set(0, new Sample(11, 1700000000000L, 999));

        System.out.println(batch.size());         // 4.
        System.out.println(batch.presentCount()); // 3.
        System.out.println(batch.sumPresent());    // 19.
        System.out.println(batch.countAt(0));     // OptionalInt[12].
        System.out.println(batch.countAt(1));     // OptionalInt.empty.
        System.out.println(batch.countAt(2));     // OptionalInt[0].

        int[] copiedIds = batch.sensorIdsCopy();
        copiedIds[0] = -1; // Không thay đổi snapshot nội bộ.
        System.out.println(batch.sensorIdsCopy()[0]); // 11.
    }
}
```

Đây là **lựa chọn tổ chức cấu trúc ở cấp ứng dụng**: thay vì phụ thuộc padding của từng `Sample`, dữ liệu dùng cho lõi xử lý được đưa vào các mảng primitive do `Batch` sở hữu. Các mảng vẫn là object Java có header/căn chỉnh, nhưng **overhead không còn lặp lại theo từng bản ghi như một đồ thị object riêng**.

### 7.2. Ước lượng payload, không giả định object layout

Với `N` dòng của `Batch`:

- `sensorIds`: `4N` byte payload.
- `timestamps`: `8N` byte payload.
- `counts`: `4N` byte payload.
- Bitmap hiện diện: tối thiểu khoảng `N/8` byte payload bit nếu phân bố/dung lượng được quản lý gọn, cộng phần metadata/sức chứa thực tế của `BitSet`.

Như vậy **payload dữ liệu cốt lõi** gần `16N + N/8` byte, chưa tính object header của các mảng, `BitSet`, và những cấu trúc khác. Nếu `N = 1.000.000` thì ước lượng khoảng **16,125 MB** thập phân cho phần payload và bit hiện diện. Đây không phải số đo heap chính xác; `BitSet` và các mảng có overhead, giá trị thiếu ở cuối có thể ảnh hưởng sức chứa, và input `List<Sample>` còn chiếm bộ nhớ nếu vẫn tồn tại.

So sánh chính xác hơn cần đo cả **peak heap**, không chỉ snapshot sau khi đã giải phóng danh sách nguồn: trong giai đoạn chuyển đổi, có thể có một thời điểm **cả AoS và SoA đều cùng tồn tại**.

### 7.3. Khi nào ví dụ này không nên được dùng nguyên xi?

- Nếu batch chỉ có vài chục phần tử, sự đơn giản của `List<Sample>` có thể đáng giá hơn một cấu trúc nhiều cột.
- Nếu nghiệp vụ cần nhiều thao tác cập nhật từng record và không quét theo cột, SoA có thể làm tăng độ phức tạp.
- Nếu dữ liệu đến liên tục, tạo một snapshot mới toàn bộ mỗi lần có thể gây áp lực cấp phát; cân nhắc batch có giới hạn, tái sử dụng buffer thuộc quyền sở hữu độc quyền hoặc cấu trúc bất biến chia sẻ phần.
- Nếu cần xử lý đa luồng, không được để hai thread ghi hai cột cùng một dòng tùy tiện chỉ vì hai mảng độc lập; vẫn cần mô hình sở hữu, công bố và đồng bộ.
- Nếu cần ghi ra format nhị phân có layout cố định, hãy serialize tường minh; các mảng trong `Batch` không tự biến thành một block byte liên tục có schema mạng.

## 8. Liên hệ ECS, batch, SIMD và quyền sở hữu

### 8.1. ECS: căn chỉnh dữ liệu theo thứ system thực sự đọc

Trong **Entity Component System (ECS)**, một system cập nhật vị trí có thể chỉ cần `Position` và `Velocity`. Nếu các component được lưu ở các cột hoặc chunk dày đặc, vòng lặp có thể truy cập tuần tự hơn so với việc đi qua một object graph lớn.

Nhưng “ECS = mọi dữ liệu tự căn chỉnh và tối ưu” là sai. Cần xác định:

- Mỗi chunk chứa những component nào và kích thước/độ dày bao nhiêu?
- Entity di chuyển giữa các archetype ra sao, có làm mất tính đồng bộ chỉ số không?
- Có phải truy cập entity khác theo ID ngẫu nhiên trong vòng nóng không?
- Hai system nào đọc và ghi cùng component, có lịch chạy hay buffer kép không?
- Phần dữ liệu nào cần là snapshot để bảo vệ hợp đồng giữa các frame?

Nếu system ghi theo nhóm, có thể tận dụng cache và giảm rải rác bộ nhớ. Nhưng không có **cam kết căn chỉnh cụ thể** cho mảng Java chỉ vì ta đặt tên nó là ECS.

### 8.2. Batch giúp giảm phân mảnh công việc, nhưng không tự bảo đảm alignment

Xử lý theo lô cho phép:

1. Chuẩn hóa/kiểm tra dữ liệu ở ranh giới, phát hiện lỗi trước khi công bố kết quả.
2. Gom những trường cần thiết thành cột hoặc nhóm chunk.
3. Duyệt liên tục, hạn chế boxing và truy cập object không cần thiết.
4. Giữ working set phù hợp và giảm overhead I/O hay điều phối mỗi phần tử.
5. Quản lý buffer riêng từng batch, không để luồng khác ghi ngầm vào dữ liệu đang đọc.

Batch rất lớn có thể tăng đỉnh bộ nhớ, độ trễ và áp lực GC. Tốc độ đọc tuần tự cao không đồng nghĩa toàn pipeline nhanh nếu phải sao chép nhiều lần hoặc giữ quá nhiều dữ liệu chờ xử lý.

### 8.3. SIMD và căn chỉnh có liên quan, nhưng không đồng nghĩa

**SIMD** sử dụng thao tác vector để xử lý nhiều phần tử bằng một nhóm lệnh khi phần cứng và JIT hỗ trợ. Dữ liệu primitive liên tục thường giúp CPU đọc theo mẫu đơn giản, nhưng:

- Tùy kiến trúc, lệnh vector có thể hỗ trợ hoặc không hỗ trợ truy cập lệch căn chỉnh với cùng chi phí.
- Mã Java viết vòng lặp trên `float[]` **không bảo đảm** JIT sẽ vector hóa.
- Nhánh kiểm tra dữ liệu thiếu, gather/scatter hoặc phép toán có phụ thuộc có thể giới hạn vectorization.
- Chuyển dữ liệu sang `float` chỉ để dễ vector hóa có thể phá độ chính xác của tiền tệ hoặc phép tính khác.

Vì vậy, căn chỉnh là **một điều kiện hiệu năng cần xem xét**, không phải lời hứa “dùng SoA sẽ nhanh X lần”. Hãy benchmark từng cấu hình CPU/JDK và so với chi phí sao chép, kiểm tra, GC của toàn pipeline.

## 9. Đo bố trí object và hiệu năng trên JVM

### 9.1. Đo layout: JOL, instrumentation và giới hạn

**Java Object Layout (JOL)** là công cụ/thư viện thường được dùng để quan sát layout trên một JVM cụ thể. Nó có thể hiển thị vị trí field, header, padding và đặc điểm một đồ thị object theo phương pháp của công cụ. Đây là **chẩn đoán hiện trạng**, không làm các offset quan sát được trở thành tiêu chuẩn Java.

Những câu hỏi cần ghi kèm kết quả JOL:

- JDK, bản build JVM, kiến trúc 32/64-bit và cấu hình GC là gì?
- Có bật compressed references/class pointers hay các biến thể header không?
- Chính sách căn chỉnh object hiện tại là gì?
- Đang đo **một object riêng** (*shallow size*) hay cả các object có thể đến được từ nó (*retained/graph size*)?
- Object có thể bị JIT tối ưu hóa hoặc dữ liệu đã được cache/chia sẻ không?

`Instrumentation.getObjectSize` có thể cung cấp một **ước lượng shallow size theo triển khai** khi ứng dụng được trang bị instrumentation phù hợp; nó không đo tự động toàn bộ object graph hay dữ liệu native/direct. `Runtime.totalMemory() - freeMemory()` trước/sau một phép cấp phát nhỏ cũng dễ bị nhiễu bởi GC, TLAB và các cấp phát khác, nên không nên coi là “sizeof” chuẩn.

**Không cần thực thi JOL ngay trong bài:** khi thực hành, cấu hình JOL theo hướng dẫn của thư viện trong project phù hợp và ghi lại chính xác version/JVM. Không có API Java SE `sizeof` chung để thay thế mọi trường hợp.

### 9.2. Đo tốc độ: JMH và profiler

Một benchmark tốt phải so sánh **cùng nghiệp vụ**, chẳng hạn cùng tổng số lượng trên 1.000.000 dòng, chứ không so sánh một bản có validation với một bản đã loại validation.

| Điều cần đo | Công cụ/cách đo | Lưu ý |
| --- | --- | --- |
| Thông lượng vòng lặp và độ trễ | JMH với warmup, nhiều iteration/fork | Tránh JIT loại bỏ kết quả và đặt setup ngoài vùng đo khi phù hợp. |
| Số byte cấp phát, số object | JFR, allocation profiler, JMH GC profiler | Phân biệt cấp phát lúc chuyển đổi và lúc xử lý. |
| Kích thước object/field padding | JOL hoặc thông tin runtime tương ứng | Gắn với JDK, JVM và cờ cấu hình cụ thể. |
| Cache miss/false sharing | Hardware performance counters khi được hỗ trợ | Counter khác nhau theo CPU, OS; cần thí nghiệm kiểm soát. |
| GC pause, heap peak | GC logs, JFR, quan sát tải thực | Không tối ưu một chỉ số rồi làm độ trễ hệ thống tệ hơn. |
| Nội dung dữ liệu đúng sau tối ưu | Unit/integration/property tests | Kiểm tra null, số 0, khóa dòng, overflow và quyền sở hữu. |

### 9.3. Cách thiết kế thí nghiệm false sharing

Nếu nghi hai bộ đếm đang tranh chấp cache line:

1. Tạo hai luồng, mỗi luồng **chỉ ghi counter của mình**, số lần thao tác và workload rõ ràng.
2. So sánh biến thể lưu trữ có bố trí hiện tại với biến thể được tách ô/chia shard phù hợp.
3. Dùng JMH group benchmark hoặc phép đo tương đương, lặp lại trên JVM/CPU đích.
4. Quan sát thông lượng và, nếu có thể, cache coherence traffic.
5. Kiểm tra lại tính đúng của bộ đếm; nếu hai luồng cùng ghi một biến, vấn đề chính là đồng bộ, không còn là false sharing thuần túy.

**Không khẳng định chỉ cần thêm vài trường đệm là cải thiện chắc chắn.** JIT, CPU scheduler, cache layout thực tế và bộ nhớ ảnh hưởng kết quả. Với một biến có nhiều writer, có thể thử `LongAdder`/sharding thay vì chỉ ép alignment.

### 9.4. Nên tối ưu khi nào?

Ưu tiên sửa **mô hình dữ liệu sai hoặc có bí danh mutable không kiểm soát** trước khi chỉnh layout. Chỉ cân nhắc thay đổi cấu trúc nếu có bằng chứng:

- Tập dữ liệu đủ lớn để overhead per-object thực sự đáng kể.
- Vòng nóng chủ yếu đọc một vài trường của rất nhiều bản ghi.
- Allocation/GC hoặc cache miss đang chiếm đáng kể chi phí.
- Có thể định nghĩa ownership và mối quan hệ giữa các cột mà không gây lỗi.
- Cải thiện end-to-end lớn hơn chi phí chuyển đổi, sao chép và bảo trì mã.

## 10. Sai lầm phổ biến về alignment và padding

| Quan niệm sai | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Class có ba trường tổng 13 byte thì object dùng 13 byte.” | Bỏ header, padding và tham chiếu. | Đo layout thực tế; 13 byte chỉ là payload theo kiểu đã chọn. |
| “Field được đặt theo thứ tự tôi khai báo.” | Java không cam kết offset vật lý. | Không dùng thứ tự field làm binary ABI. |
| “Mọi HotSpot 64-bit có header và pointer giống nhau.” | Cấu hình compressed references/header thay đổi. | Gắn số đo với version và flags cụ thể. |
| “Java record là struct inline trong object array.” | `Record[]` trên Java 17 chứa tham chiếu. | Dùng primitive columns khi cần stream dữ liệu liên tục. |
| “`volatile` tự động chống false sharing.” | Visibility/order khác bố trí cache line. | Đo layout và contention; đồng bộ vấn đề dữ liệu riêng. |
| “Padding thủ công luôn giữ nguyên vị trí.” | JVM có thể sắp xếp field và thay chiến lược. | Không coi các field giả là công cụ căn chỉnh chuẩn. |
| “Dùng `@Contended` là portable Java.” | Annotation nội bộ, phụ thuộc JVM/cấu hình. | Cân nhắc giải pháp chuẩn trước; kiểm tra bản JVM. |
| “Direct buffer = object Java có offset ổn định.” | Native byte buffer khác object heap. | Dùng byte offset và định dạng serialize tường minh. |
| “Mảng số liệu tự động dùng SIMD.” | JIT và phần cứng mới quyết định. | Benchmark, xem giới hạn vectorization và độ chính xác. |
| “Tăng padding luôn giảm memory stall.” | Có thể tăng working set, bandwidth và cache miss. | Đo cả RAM, GC và tốc độ trong workload thực. |
| “Chỉ số mảng là ID thực thể ổn định.” | Xóa/hoán vị làm index đổi. | Dùng ID/handle và bảng ánh xạ khi cần. |
| “Một kết quả JOL là hợp đồng cho mọi JDK.” | Layout là chi tiết triển khai. | Lưu version/config và đo lại khi nâng cấp. |

## 11. Kiểm thử các bất biến khi thay đổi bố trí bộ nhớ

Tối ưu layout dễ tạo lỗi vì dữ liệu không còn được nhóm theo object. Cần kiểm thử **trước và sau** chuyển đổi:

1. Cùng tập đầu vào, phép tính AoS và SoA cho kết quả tương đương theo giá trị.
2. `null` khác số `0`; validity bitmap giữ nguyên sau chuyển đổi và lọc.
3. Tất cả cột có cùng số hàng và cùng quy tắc ánh xạ chỉ số.
4. Sắp xếp/lọc theo khóa áp dụng cùng phép hoán vị cho mọi cột liên quan.
5. Thay đổi danh sách nguồn sau khi chụp snapshot không làm biến đổi kết quả đã công bố.
6. Getter không làm lộ mảng, buffer hoặc `BitSet` mutable nếu hợp đồng là chỉ đọc.
7. Giá trị biên, số âm không hợp lệ, overflow, kích thước mảng 0 và input `null` được xử lý theo hợp đồng.
8. Hai system hoặc worker không ghi cùng vùng dữ liệu ngoài lịch truy cập đã xác định.
9. Nếu dùng `ByteBuffer`, kiểm tra byte order, dung lượng, bounds, độ căn chỉnh được yêu cầu và thời gian sống của bộ nhớ.
10. Khi thay JDK/JVM flags, code vẫn đúng nghiệp vụ dù header hoặc offset thực tế thay đổi.

### 11.1. Thuộc tính cần luôn đúng

```text
Số dòng đầu ra == số dòng đầu vào hợp lệ theo chính sách.
Mỗi dòng i có sensorId, timestamp và count cùng thuộc một bản ghi nguồn.
present[i] = false => vị trí i chưa có dữ liệu, không được coi là count = 0.
present[i] = true  => counts[i] là giá trị thật, kể cả bằng 0.
Mọi phép tính có đơn vị đo rõ ràng và kiểm soát tràn.
Không có tham chiếu ghi được từ bên ngoài vào buffer snapshot nội bộ.
Khi thay bố trí, các kết quả logic không đổi theo quy tắc kiểm thử.
```

Các bất biến trên là yêu cầu **có thể kiểm tra độc lập với layout**. Chúng vẫn phải đúng dù JIT đổi chiến lược, GC di chuyển object hoặc JDK áp dụng cách căn chỉnh khác.

## 12. Mẫu quyết định về layout trên JVM

Trước khi tối ưu, hãy điền:

```text
Giá trị nghiệp vụ và đơn vị đo:
Các bất biến/kiểu dữ liệu, null và khoảng giá trị hợp lệ:
Cấu trúc hiện tại: object graph, list, array, AoS, SoA hay buffer:
Những trường thực sự được đọc/ghi trong vòng lặp nóng:
Kích thước dữ liệu/working set và số object hiện có:
Chi phí header, references, padding ước lượng hay đã đo:
JDK/JVM/kiến trúc/flags được dùng khi đo:
Giới hạn của phép đo shallow size so với toàn object graph:
Mức truy cập tuần tự, cache line, TLB và khả năng false sharing:
Ai sở hữu, khi nào snapshot, có thể xuất hiện bí danh ghi không:
Liệu cần layout nhị phân cố định cho I/O hay chỉ cần tối ưu heap:
Chi phí chuyển đổi AoS <-> SoA, cấp phát/GC và peak heap:
Có cần đồng bộ, AtomicLong/LongAdder hoặc chia shard không:
SIMD/ECS/batch có thật sự phù hợp với phép tính chính không:
Thí nghiệm JMH/JFR/JOL và chỉ số end-to-end sẽ kiểm tra:
Ca kiểm thử để chứng minh tính đúng sau khi thay bố trí:
Điều kiện phải đo lại sau khi nâng cấp JVM hoặc thay phần cứng:
```

**Bài tập thực hành.** Một hệ thống telemetry tiếp nhận mỗi phút một triệu bản ghi `{deviceId, timestampMillis, count?}`, trong đó `count?` có thể thiếu nhưng giá trị 0 là hợp lệ. Hãy:

1. Thiết kế hai biểu diễn: `List<Sample>` và ba cột primitive kèm validity bitmap. Nêu hợp đồng giữ `deviceId`, timestamp và giá trị cùng một hàng.
2. Ước lượng payload của các cột theo kiểu dữ liệu đã chọn, ghi rõ những chi phí **không thể kết luận chính xác nếu chưa biết JVM**.
3. Dùng công cụ quan sát layout để kiểm tra một class ví dụ trên JVM đích; so sánh với ước lượng, nhưng **không biến offset quan sát được thành API**.
4. Giả sử hai thread liên tục ghi hai bộ đếm độc lập, giải thích khi nào xảy ra false sharing; đề xuất phép đo phân biệt contention thật và false sharing.
5. Thiết kế codec nhị phân qua `ByteBuffer` có byte order/offset/version tường minh. Phân biệt việc này với “đọc raw bytes của một object Java”.
6. Nếu chuyển sang SoA hoặc ECS, lập các ca thử chứng minh thứ tự và quan hệ dòng không bị hỏng, đo cả thời gian chuyển đổi và peak heap.

**Kết luận:** Căn chỉnh và phần đệm giúp giải thích vì sao **kích thước logic không bằng chi phí vật lý** và vì sao hai giá trị độc lập vẫn có thể tranh chấp cùng cache line. Nhưng trên JVM, field offset, header và nhiều chi tiết layout là **quyết định triển khai, không phải hợp đồng Java di động**. Thiết kế DOP hiệu quả giữ dữ liệu và quyền sở hữu minh bạch, sau đó chọn mảng nguyên thủy, SoA, ECS, batch hoặc buffer có định dạng tường minh ở những nơi phù hợp. Hãy kiểm tra tính đúng trước, đo hiệu năng trên JVM thực tế sau, và chỉ tối ưu khi lợi ích toàn hệ thống vượt chi phí bộ nhớ, chuyển đổi và độ phức tạp.
