# Object layout và các yếu tố phụ thuộc cấu hình JVM

> **Chương:** Java và JVM  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Chủ đề:** Từ object Java ở mức ngôn ngữ đến biểu diễn trong heap: header, trường dữ liệu, tham chiếu, căn chỉnh, khoảng đệm, mảng, compressed references và những khác biệt theo JVM, bản phát hành và cấu hình.  
> **Nguyên tắc xuyên suốt:** Không biến một kích thước object quan sát được trên một máy thành cam kết của Java trên mọi máy.

Trong Java, định nghĩa một lớp có vẻ đơn giản:

```java
final class Particle {
    int id;
    float x;
    float y;
    float vx;
    float vy;
    boolean active;
}
```

Từ góc nhìn nghiệp vụ, mỗi `Particle` có một mã, bốn số thực và một cờ. Nếu cộng kích thước dữ liệu nguyên thủy quen thuộc, ta có \(4+4\times4+1=21\) byte cho các trường. Có thể kết luận một triệu `Particle` chiếm khoảng 21 MB không?

**Không.** Một instance của class Java thông thường trên heap còn có metadata phục vụ runtime, quy tắc căn chỉnh, khoảng đệm, và có thể được truy cập qua một hoặc nhiều **tham chiếu** nằm ở những object khác. Một `Particle[]` không tự là một dãy các `Particle` inline: nó thường là **mảng các tham chiếu** đến những instance riêng. Chỉ riêng cách chọn representation này đã ảnh hưởng tới lưu lượng bộ nhớ, việc quét cache, áp lực cấp phát và GC.

Tuy nhiên, con số cho object header hoặc tham chiếu **không cố định trong Java Language Specification**. Chúng có thể thay đổi theo triển khai JVM (ví dụ HotSpot so với JVM khác), kiến trúc 32/64-bit, cấu hình compressed object pointers và class pointers, độ căn chỉnh, định dạng header, chế độ GC hoặc cơ chế tối ưu JIT. Có những JVM/bản phát hành hỗ trợ **compact object headers**, khiến các sơ đồ bố trí kinh điển 8-byte mark + 4-byte class pointer không còn là công thức chung.

Bài học này giúp bạn **mô hình hóa chi phí**, **đo trên runtime thật**, và **quyết định khi nào nên giữ object model dễ hiểu, khi nào chuyển một kernel nóng sang primitive arrays/SoA, chunks hoặc batch**. Mục tiêu của **Data-Oriented Programming (DOP)** không phải cấm object, mà là chọn biểu diễn rõ hợp đồng, có vòng đời, quyền sở hữu và chi phí phù hợp với workload.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị logic**, **object instance**, **object reference**, **array object** và **payload nguyên thủy** trong Java.
2. Giải thích vai trò của **object header**, các trường instance, field offset, **padding** và object alignment.
3. Mô tả các cấu hình HotSpot thường gặp: 32-bit/64-bit, **compressed ordinary object pointers (compressed oops)**, **compressed class pointers**, **compact headers** và độ căn chỉnh.
4. Dùng mô hình giả định `alignUp(header + field bytes + padding, alignment)` để **ước lượng**, đồng thời nêu giới hạn của mô hình.
5. Phân biệt **shallow size**, **reachable graph footprint**, **retained size**, dung lượng mảng, allocation rate và heap committed.
6. So sánh `Particle[]` / `ArrayList<Particle>` với các primitive arrays kiểu **SoA**, kể cả chi phí mapping ID, cập nhật đồng bộ và GC.
7. Nhận diện overhead của boxing, collections, `String`, object graph, mảng lồng và vùng nhớ native/off-heap.
8. Hiểu tại sao **escape analysis, scalar replacement, JIT và GC** có thể khiến số object được cấp phát thực tế khác số lần viết `new` trong source.
9. Sử dụng **Java Object Layout (JOL)** và công cụ profiling trên JVM đích để kiểm tra thay vì đoán.
10. Lựa chọn representation dựa trên correctness, tính cục bộ, khả năng vector hóa, chi phí chuyển đổi và benchmark end-to-end.

## 2. Object Java là một khái niệm ngôn ngữ, không phải một struct C cố định

Java quy định ý nghĩa của class, field, reference, array và vòng đời truy cập. Java **không cam kết** rằng hai field sẽ nằm cạnh nhau theo thứ tự khai báo hoặc instance luôn chiếm một số byte cụ thể.

Xét:

```java
final class Coordinate {
    int x;
    int y;
}

Coordinate point = new Coordinate();
point.x = 10;
point.y = 20;
```

Ở mức ngôn ngữ:

- `point` là một **tham chiếu** đến một instance `Coordinate`, hoặc có thể là `null`.
- `x` và `y` là hai trường kiểu `int` thuộc instance.
- Hai biến khác có thể trỏ cùng instance; sửa qua một tham chiếu sẽ được quan sát qua tham chiếu kia nếu không có vấn đề đồng bộ.
- Garbage collector quản lý những object có thể truy cập theo đồ thị tham chiếu khi chúng không còn cần thiết, tùy triển khai.

Ở mức runtime, JVM có thể dùng một vùng heap chứa header và trường, cộng padding. Nhưng nó cũng có quyền tối ưu cấp phát hoặc biểu diễn nội bộ miễn giữ đúng ngữ nghĩa quan sát được của chương trình.

### 2.1. Mô hình tư duy về một instance thông thường

```text
Một object Java thông thường, sơ đồ KHÁI NIỆM:

+-------------------------------+
| Header/runtime metadata       |
+-------------------------------+
| Trường dữ liệu instance        |
| (có thể reorder/pack/pad)       |
+-------------------------------+
| Khoảng đệm để căn chỉnh        |
+-------------------------------+

Đối tượng khác giữ reference:
+-----------+
| Reference | ───────────→ instance ở trên
+-----------+
```

Các ô trong sơ đồ **không đại diện số byte được chuẩn hóa**. Header có thể gồm nhiều thành phần, có thể nén, và cách runtime quản lý metadata không nhất thiết như các hình minh họa trên mạng.

### 2.2. Những thành phần KHÔNG được cộng máy móc

- **Local variable** chứa tham chiếu không phải một field luôn nằm trong object; JIT có thể đặt nó trong register hoặc stack theo cách triển khai.
- **Static field** gắn với class, không nằm trong từng instance theo mô hình Java.
- **Method bytecode/vtable/metadata class** không được copy toàn bộ vào mỗi instance.
- **Reference tới object khác** chỉ lưu giá trị tham chiếu trong instance; payload của object được tham chiếu nằm ở object riêng.
- **Giá trị identity hash code** không có nghĩa mỗi object cần thêm một field Java do người lập trình nhìn thấy.

## 3. Object header dùng để làm gì?

Trong một số cấu hình HotSpot truyền thống, header của object thông thường có thể được mô tả bằng hai phần khái niệm:

1. Một **mark word** chứa trạng thái runtime liên quan đến identity/locking/GC hoặc những thông tin tương ứng tùy cơ chế.
2. Thông tin cho biết **class/type metadata** của instance, thường được gọi là **klass pointer** trong tài liệu HotSpot.

Ví dụ minh họa về một HotSpot 64-bit với compressed class pointer và header cổ điển:

```text
Offset giả định:
  0..7    mark word:      8 byte
  8..11   klass pointer:  4 byte (compressed)
  12..    instance fields
```

Trong điều kiện cụ thể đó, **12 byte header** thường là giả định hữu ích để bắt đầu tính toán. Nhưng **không dùng nó làm chân lý cho mọi JVM**.

### 3.1. Các biến thể header

Header có thể khác vì:

- JVM/VM implementation khác nhau.
- Header thường so với **compact object header** được hỗ trợ/bật ở runtime tương ứng.
- Class pointer nén hoặc không nén.
- Kiến trúc và quy tắc alignment.
- Các thay đổi của runtime, locking hoặc collector giữa các bản phát hành.

Một runtime có thể tích hợp thông tin class và trạng thái trong layout header khác, khiến công thức “mark 8 + klass 4” không còn áp dụng.

### 3.2. Metadata class khác payload instance

Hai triệu `Particle` cùng class không đồng nghĩa có hai triệu bản sao mô tả tất cả method và bytecode của `Particle`. JVM dùng metadata về class riêng và instance mang thông tin đủ để xác định kiểu theo cơ chế runtime.

Điều này quan trọng khi tính overhead: **header per object** có thể nhân theo \(N\), nhưng **metadata class** không được nhân như một bảng method đầy đủ cho mỗi object.

### 3.3. Không dùng `System.identityHashCode()` để suy layout

`System.identityHashCode(object)` là giá trị identity hash theo hợp đồng Java, không phải địa chỉ heap chuẩn hóa hay offset field. HotSpot/GC có thể có cách quản lý identity hash khác nhau. Dùng hash này để suy “object đang nằm ở đâu trong RAM” là không đúng.

## 4. Primitive fields: kích thước giá trị không đủ để suy kích thước instance

Các kiểu nguyên thủy có ngữ nghĩa giá trị:

| Kiểu Java | Độ rộng ngữ nghĩa thường dùng | Ghi chú về layout |
| --- | ---: | --- |
| `byte` | 8 bit | Một giá trị; field có thể kèm padding ở vùng chứa |
| `short` | 16 bit | Có yêu cầu layout của runtime |
| `char` | 16 bit | Đơn vị UTF-16 code unit, không đồng nghĩa ký tự Unicode hoàn chỉnh |
| `int` | 32 bit | Dữ liệu 4 byte |
| `long` | 64 bit | Dữ liệu 8 byte |
| `float` | 32 bit | IEEE 754 single-precision |
| `double` | 64 bit | IEEE 754 double-precision |
| `boolean` | Chỉ có `true/false` theo Java | Kích thước field/array trong heap là chi tiết triển khai, không dùng “1 bit” làm công thức chung |

Bảng là **độ rộng giá trị**, không phải kích thước mọi object chứa kiểu ấy. Một instance có một `boolean` có thể lớn hơn đáng kể so với một byte do header và alignment.

### 4.1. Field ordering và padding

Giả sử:

```java
final class Example {
    byte flag;
    long timestamp;
    int count;
}
```

Không nên viết công thức duy nhất:

```text
header + byte + long + int
= header + 13 byte
```

và cho đó là object size thực tế. Runtime có thể sắp offset để đảm bảo alignment cho `long`, lấp khoảng trống bằng trường khác hoặc thay đổi quy tắc bố trí giữa các phiên bản.

**Field declaration order không phải hợp đồng offset của Java.** Chỉ có thể biết layout cụ thể bằng thông tin của **đúng runtime đang chạy**, và ngay cả output của công cụ layout là quan sát về triển khai chứ không biến thành tiêu chuẩn cross-JVM.

### 4.2. Inheritance cũng ảnh hưởng layout

```java
class Base {
    long id;
}

final class Derived extends Base {
    byte state;
    int counter;
}
```

Một `Derived` chứa trạng thái instance kế thừa và trạng thái khai báo tại class con. HotSpot có những quy tắc sắp xếp/padding liên quan các field được kế thừa, song không thể suy offset portable chỉ từ source.

Ngoài ra, **đổi cấu trúc class** có thể làm layout thay đổi. Đó là lý do không dùng field offset làm API hoặc định danh bền vững.

## 5. Alignment và padding: vì sao tổng byte lẻ thường được làm tròn?

Một object heap thường có yêu cầu căn chỉnh theo đơn vị nhất định. Gọi:

- \(H\): số byte header theo cấu hình đang xét.
- \(D\): payload field, bao gồm mọi khoảng trống do bố trí field.
- \(A\): object alignment theo byte.
- \(\operatorname{alignUp}(n,A)\): làm tròn \(n\) lên bội của \(A\).

Mô hình ước lượng:

\[
\operatorname{size}_{\mathrm{object}}
\approx \operatorname{alignUp}(H+D,A)
\]

với:

\[
\operatorname{alignUp}(n,A)
=
A\cdot\left\lceil\frac{n}{A}\right\rceil.
\]

Chữ **“xấp xỉ”** có chủ ý: phải xác định layout field thực, định dạng header, alignment và các điều kiện đặc biệt của runtime. Đây không phải cách Java định nghĩa `sizeof`.

### 5.1. Ví dụ giả định 8-byte alignment

Giả sử **chỉ cho phép tính minh họa**:

- Header \(H=12\) byte.
- Có 21 byte payload field đã được sắp theo layout giả định, không phát sinh lỗ field bổ sung.
- Object alignment \(A=8\) byte.

Khi đó:

\[
12+21=33\ \text{byte}
\]

\[
\operatorname{alignUp}(33,8)=40\ \text{byte}.
\]

**40 byte là kết quả của giả định**, không phải kết luận mọi HotSpot đều lưu `Particle` ở 40 byte.

Nếu \(A=16\) nhưng các yếu tố khác không đổi:

\[
\operatorname{alignUp}(33,16)=48\ \text{byte}.
\]

Với một triệu instance, chỉ thay độ làm tròn này tạo chênh lệch payload instance giả định từ 40 MB lên 48 MB.

### 5.2. Đừng suy “alignment càng lớn càng nhanh”

Alignment lớn có thể hữu ích cho một số chiến lược addressing/CPU nhưng cũng làm tăng padding của object nhỏ. Nó còn tương tác với compressed references và dung lượng heap có thể biểu diễn.

**Cần đo tổng hiệu quả** trên workload thật; tăng alignment một cách mù quáng có thể gây mất RAM và cache locality.

## 6. 32-bit, 64-bit và kích thước tham chiếu

Một JVM chạy trên môi trường 64-bit **không bắt buộc dùng tham chiếu Java 8 byte trong mọi cấu hình**. Một số HotSpot 64-bit có thể lưu **compressed ordinary object pointers**, thường gọi là **compressed oops**, giúp nhiều reference field hoặc slot của `Object[]` có độ rộng nhỏ hơn pointer native 64-bit.

Sơ đồ khái niệm:

```text
Trường reference trong một object / phần tử Object[]:

Cấu hình A:
  [reference 4 byte (compressed)]

Cấu hình B:
  [reference 8 byte (uncompressed)]
```

Compressed oop là **biểu diễn địa chỉ có mã hóa/giải mã theo quy tắc runtime**, không phải biến object thành vùng inline. Nó vẫn tham chiếu đến một object riêng.

### 6.1. Heap size và object alignment ảnh hưởng quyết định nén

Khả năng dùng compressed oops có thể phụ thuộc:

- Giới hạn heap và vùng địa chỉ mà JVM chọn.
- Độ căn chỉnh object và số bit dùng cho địa chỉ mã hóa.
- Phiên bản HotSpot và cách quản lý heap.
- Flags/runtime ergonomics.
- Collector và các điều kiện triển khai tương ứng.

Một số tài liệu thường dùng **khoảng 32 GiB** như mốc minh họa phổ biến cho tổ hợp nén địa chỉ và alignment nhất định, nhưng **không được coi đây là ngưỡng cố định toàn bộ JVM và mọi bản phát hành**. Điều kiện thực tế có thể khác.

### 6.2. Compressed class pointers khác compressed oops

- **Compressed oops:** nói về reference thông thường đến object trong object fields hoặc các ô mảng tham chiếu.
- **Compressed class pointers:** nói về biểu diễn thông tin trỏ đến class metadata trong header ở những chế độ tương ứng.

Hai khái niệm không đồng nhất, có thể chịu cấu hình/điều kiện hỗ trợ khác nhau. Một số định dạng **compact header** còn tổ chức thông tin type theo cách không thể mô tả đơn giản bằng một compressed klass pointer 4-byte tách rời.

### 6.3. Kiểu `long` không thay đổi vì compressed oops

`long` vẫn là giá trị nguyên 64-bit; compressed oop không làm `long` thành 32 bit. Tương tự, một `int[]` có phần tử nguyên thủy, không phải “compressed object references”. Khi tính footprint phải tách **primitive payload** khỏi **reference slots**.

## 7. Compact object headers và tính phụ thuộc phiên bản

Những sơ đồ JVM kinh điển thường lấy header 12 hoặc 16 byte làm ví dụ cho một số cấu hình HotSpot 64-bit. Nhưng một số dòng JVM/bản phát hành mới hỗ trợ **compact object headers**, có thể giảm byte header cho nhiều object bằng cách thay đổi cách mã hóa metadata.

Điều quan trọng là:

1. **Compact headers không phải cam kết của ngôn ngữ Java**.
2. Khả năng hỗ trợ, trạng thái mặc định, flags điều khiển và định dạng có thể khác giữa các phiên bản hoặc bản phân phối JDK.
3. Có thể cần xem compiler/JIT, locking, GC và yêu cầu runtime nào tương thích.
4. Kết quả phụ thuộc **chế độ thực tế của tiến trình**, không chỉ người dùng đã cài phiên bản JDK nào trên máy.
5. Các công thức object size từ tài liệu cũ cần được kiểm lại trên runtime đích.

Không nên dựa vào một flag cụ thể của một bản phát hành mà khẳng định “mọi JDK hiện đại” đều có hoặc bật tính năng ấy. **Cách làm đúng là ghi nhận cả phiên bản JVM và các flag hiệu lực khi đo**.

## 8. Mảng Java là object và có header riêng

Mảng nguyên thủy như `int[]` là một **array object**, thường chứa:

- Header và thông tin kiểu theo runtime.
- **Độ dài mảng** (`length`) theo cơ chế biểu diễn.
- Phần tử nguyên thủy nằm trong một vùng liên tiếp logic của array storage.
- Padding/alignment có thể có.

Ví dụ:

```java
int[] ids = new int[1_000_000];
long[] timestamps = new long[1_000_000];
boolean[] active = new boolean[1_000_000];
```

Về mặt payload ngữ nghĩa:

- `ids`: \(N\times4\) byte giá trị `int`.
- `timestamps`: \(N\times8\) byte giá trị `long`.
- `active`: một tập \(N\) giá trị boolean; cách lưu trong mảng là implementation detail, một số HotSpot dùng khoảng 1 byte/giá trị chứ không phải 1 bit.

Cả ba còn có **header mảng và padding**. Với mảng rất lớn, overhead cố định của header thường nhỏ so với \(N\) phần tử; với hàng triệu mảng vài phần tử, overhead có thể là thành phần đáng kể.

### 8.1. Ví dụ giả định array header 16 byte

Trong **một cấu hình minh họa** với array header 16 byte và alignment 8 byte:

\[
\operatorname{size}(\texttt{int[N]})
\approx
\operatorname{alignUp}(16+4N,8).
\]

Với \(N=10\):

\[
16+4\times 10=56\ \text{byte}.
\]

Với \(N=11\):

\[
16+4\times11=60
\Rightarrow
\operatorname{alignUp}(60,8)=64\ \text{byte}.
\]

Đây chỉ là mô hình cần đối chiếu bằng JOL/measurement của runtime đích.

### 8.2. `Object[]` chứa reference, không chứa instance inline

```java
Coordinate[] points = new Coordinate[3];
points[0] = new Coordinate();
points[1] = new Coordinate();
points[2] = new Coordinate();
```

Sơ đồ:

```text
Coordinate[] array:
+---------+------+------+------+
| header  | ref0 | ref1 | ref2 |
+---------+--+---+--+---+--+---+
             |      |      |
             v      v      v
           [C0]   [C1]   [C2]
            ^       ^      ^
       instance heap object riêng
```

Một `Coordinate[]` có thể có các phần tử `null`; ô reference vẫn thuộc mảng. Nếu các phần tử trỏ cùng object, payload object đó **không được nhân lên** chỉ vì xuất hiện nhiều reference.

### 8.3. Mảng đa chiều Java là mảng của mảng

```java
int[][] matrix = new int[1000][1000];
```

Đây không nhất thiết là một allocation liên tiếp duy nhất chứa đúng một triệu `int`. Java biểu diễn `int[][]` là mảng các tham chiếu tới những mảng `int[]` hàng, có thể có chiều dài khác nhau:

```java
int[][] ragged = new int[3][];
ragged[0] = new int[2];
ragged[1] = new int[0];
ragged[2] = new int[7];
```

Nếu kernel đọc tuần tự cả ma trận, một `int[]` phẳng với chỉ số `row * width + col` có thể giảm số object/header và truy cập gián tiếp. Nhưng nó cũng cần hợp đồng về stride, kích thước, overflow chỉ số, thứ tự hàng/cột và cách xử lý biên.

## 9. Shallow size, graph footprint và retained size không giống nhau

Đây là ba khái niệm dễ bị trộn lẫn khi bàn về object layout.

### 9.1. Shallow size

**Shallow size** là kích thước của chính một object instance theo JVM/measurement, **không cộng payload của object được tham chiếu**.

```java
final class Customer {
    long id;
    String name;
}
```

Shallow size của `Customer` bao gồm header và các field `id`, `name` (reference). Nó **không cộng toàn bộ char/byte backing array của String** hoặc những object reachable khác.

### 9.2. Reachable graph footprint

**Graph footprint** của một root là tổng các object khác nhau có thể truy cập từ root theo một quy tắc đo cụ thể. Với `Customer`, graph có thể gồm Customer, String và backing storage của String. Với hai Customer trỏ cùng String, object String chỉ nên được đếm **một lần** khi tính union graph.

### 9.3. Retained size

**Retained size** trong heap analysis thường biểu thị lượng bộ nhớ sẽ trở thành có thể thu hồi nếu một object hoặc một nhóm root không còn giữ đồ thị con, xét quan hệ giữ sống/dominator. Một object có thể reachable từ nhiều nơi, nên **graph footprint không nhất thiết bằng retained size**.

Ví dụ:

```text
Root A ──→ Customer 1 ──→ SharedString
Root B ──→ Customer 2 ──→ SharedString
```

Bỏ Customer 1 không làm SharedString chắc chắn được GC thu hồi, vì Customer 2 còn giữ nó.

### 9.4. Heap used, committed và RSS

- **Heap used:** lượng heap JVM đang được xem là có sử dụng tại thời điểm quan sát, tùy công cụ.
- **Heap committed:** phần vùng heap đã được JVM cam kết/cấp trong giới hạn runtime; thường lớn hơn hoặc bằng used.
- **Maximum heap:** giới hạn cấu hình/ergonomic, không có nghĩa toàn bộ được cấp và chạm tới.
- **RSS/process memory:** gồm nhiều vùng ngoài Java heap như code cache, stacks, native allocations, metaspace và buffer tùy triển khai.

Không dùng `Runtime.totalMemory() - Runtime.freeMemory()` để kết luận kích thước chính xác của một object nhỏ vì GC timing, TLAB, JIT và các allocation khác làm chênh lệch quan sát.

## 10. Tại sao một triệu object nhỏ có thể tốn RAM và cache?

Với một triệu `Particle`, giả sử mỗi object có shallow size **40 byte** trong một cấu hình cụ thể, và `Particle[]` dùng slot reference **4 byte**:

- Instance payload/headers/padding: \(1{,}000{,}000\times40=40\,000\,000\) byte.
- Reference slots trong mảng: \(1{,}000{,}000\times4=4\,000\,000\) byte.
- Array header và các chi phí khác: cộng thêm.

Tổng sơ bộ **44 MB thập phân**, chưa kể `ArrayList` wrapper, capacity dư, metadata GC, các field tham chiếu tới object khác, phân mảnh hoặc những object khác.

Con số này **không phải kết quả quan sát trên mọi JVM**. Nó giúp thấy vì sao overhead 19 byte/object so với payload 21 byte có thể đáng kể khi \(N\) lớn.

### 10.1. Có đủ RAM không có nghĩa cache hiệu quả

`Particle[]` giữ các reference liên tiếp, nhưng các instance có thể được cấp ở những vị trí khác nhau trong heap:

```text
Particle[]: [ref0][ref1][ref2][ref3] ...
               |     |     |     |
               v     v     v     v
Heap:         P0     P3   ...    P1    P2
```

Một system chỉ đọc `x` và `vx` phải:

1. Đọc slot reference từ mảng.
2. Định vị object qua reference.
3. Đọc các field trong instance, có thể kéo thêm header và field không dùng vào cache.

Nếu nhiều object ở gần nhau, CPU có thể prefetch tốt; nếu chúng phân tán, cache/TLB miss có thể tăng. **Không nên khẳng định mọi `Particle[]` luôn phân tán hoặc chậm**; phải đo thực tế.

### 10.2. GC cũng có công việc liên quan đến đồ thị

Một triệu object là nhiều đơn vị để GC theo dõi/traverse/di chuyển tùy collector và khả năng tối ưu. Primitive arrays thường giảm số node object trong đồ thị, nhưng một mảng lớn cũng có chính sách GC khác nhau. Không suy rằng “mảng lớn luôn giúp GC” trong mọi collector.

## 11. Data-Oriented layout: từ Array of Objects sang Structure of Arrays

Ta dùng cùng dữ liệu logic:

```text
Particle:
  id: int
  x, y, vx, vy: float
  active: boolean
```

### 11.1. Array of Objects (AoO, gần ý tưởng AoS nhưng không inline)

```java
final class Particle {
    final int id;
    float x;
    float y;
    final float vx;
    final float vy;
    final boolean active;

    Particle(
        int id,
        float x,
        float y,
        float vx,
        float vy,
        boolean active
    ) {
        this.id = id;
        this.x = x;
        this.y = y;
        this.vx = vx;
        this.vy = vy;
        this.active = active;
    }
}

static void stepObjects(
    Particle[] particles,
    float dt
) {
    for (Particle p : particles) {
        if (!p.active) continue;

        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}
```

Một `Particle[]` là **array of references to objects**, không giống một C struct array có toàn bộ record inline. Nhiều tài liệu về DOP gọi nó là **AoS** ở mức logic; khi bàn về heap Java, nên nói cụ thể là **Array of Objects** để tránh suy vật lý sai.

### 11.2. Structure of Arrays (SoA) với primitive arrays

```java
final class ParticleColumns {
    final int size;
    final int[] id;
    final float[] x;
    final float[] y;
    final float[] vx;
    final float[] vy;
    final boolean[] active;

    ParticleColumns(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("size");
        }

        this.size = size;
        this.id = new int[size];
        this.x = new float[size];
        this.y = new float[size];
        this.vx = new float[size];
        this.vy = new float[size];
        this.active = new boolean[size];
    }

    void assertValid() {
        if (
            id.length != size ||
            x.length != size ||
            y.length != size ||
            vx.length != size ||
            vy.length != size ||
            active.length != size
        ) {
            throw new IllegalStateException(
                "Độ dài các cột không khớp"
            );
        }
    }
}

static void stepColumns(
    ParticleColumns p,
    float dt
) {
    p.assertValid();

    for (int i = 0; i < p.size; i++) {
        if (!p.active[i]) continue;

        p.x[i] += p.vx[i] * dt;
        p.y[i] += p.vy[i] * dt;
    }
}
```

Đây là **một biểu diễn authoritative gồm nhiều cột cùng hàng**, không phải sáu bản copy độc lập của cùng một đối tượng. Tại mỗi index `i`, `id[i]`, `x[i]`, `vx[i]` và `active[i]` phải thuộc **cùng particle logic**.

### 11.3. Ước lượng payload SoA

Với \(N=1{,}000{,}000\):

| Cột | Byte/giá trị trong mô hình | Payload |
| --- | ---: | ---: |
| `id[]` | 4 | 4 MB |
| `x[]` | 4 | 4 MB |
| `y[]` | 4 | 4 MB |
| `vx[]` | 4 | 4 MB |
| `vy[]` | 4 | 4 MB |
| `active[]` | Giả định 1 byte/ô ở runtime đang xét | 1 MB |
| **Tổng payload** |  | **21 MB** |

Cần cộng thêm **sáu array headers**, object `ParticleColumns` và các reference field của nó, padding/alignment và các vùng runtime khác.

So với giả định AoO 44 MB, chênh lệch sơ bộ khoảng 23 MB payload/overhead trên một triệu phần tử, nhưng **không phải kết luận tốc độ gấp đôi**. SoA còn có chi phí quản lý cột và có thể tốn hơn nếu workload chủ yếu truy cập toàn bộ field của một record qua nhiều đối tượng nhỏ.

### 11.4. Lợi ích chỉ xuất hiện khi dùng đúng

Một kernel chỉ cập nhật vị trí cần đọc `x, y, vx, vy`; SoA có thể quét các cột tương ứng bằng địa chỉ tuyến tính. Nếu system chỉ dùng `x` để lọc, nó không phải chạm vào `id, active, y, vx, vy` trừ khi thuật toán cần.

Khi cùng kernel lặp nhiều lần, SoA có thể thuận lợi cho prefetch và vectorization. Nhưng không có bảo đảm JVM luôn auto-vectorize mỗi đoạn code; aliasing, layout, JIT và CPU cũng ảnh hưởng.

## 12. Kiểm thử hai biểu diễn không làm lệch dữ liệu

Đo tốc độ hai phiên bản trước khi kiểm tra kết quả là một lỗi phương pháp.

```java
import java.util.Arrays;

public class LayoutEquivalence {
    static Particle[] newObjects(int n) {
        Particle[] a = new Particle[n];

        for (int i = 0; i < n; i++) {
            a[i] = new Particle(
                i,
                i * 0.5f,
                i * 0.25f,
                (i % 11) - 5,
                (i % 7) - 3,
                i % 4 != 0
            );
        }
        return a;
    }

    static ParticleColumns newColumns(int n) {
        ParticleColumns p = new ParticleColumns(n);

        for (int i = 0; i < n; i++) {
            p.id[i] = i;
            p.x[i] = i * 0.5f;
            p.y[i] = i * 0.25f;
            p.vx[i] = (i % 11) - 5;
            p.vy[i] = (i % 7) - 3;
            p.active[i] = i % 4 != 0;
        }
        return p;
    }

    static void check(
        Particle[] objects,
        ParticleColumns columns
    ) {
        if (objects.length != columns.size) {
            throw new AssertionError("Size khác nhau");
        }

        for (int i = 0; i < objects.length; i++) {
            Particle o = objects[i];

            if (
                o.id != columns.id[i] ||
                o.active != columns.active[i] ||
                Float.floatToIntBits(o.x) !=
                    Float.floatToIntBits(columns.x[i]) ||
                Float.floatToIntBits(o.y) !=
                    Float.floatToIntBits(columns.y[i])
            ) {
                throw new AssertionError(
                    "Khác tại particle " + i
                );
            }
        }
    }

    public static void main(String[] args) {
        int n = 10_003;
        Particle[] objects = newObjects(n);
        ParticleColumns columns = newColumns(n);

        for (int frame = 0; frame < 20; frame++) {
            stepObjects(objects, 0.125f);
            stepColumns(columns, 0.125f);
            check(objects, columns);
        }

        System.out.println("PASS");
    }
}
```

**Cách tổ chức mã:** `Particle`, `ParticleColumns`, `stepObjects` và `stepColumns` ở phần 11 là các định nghĩa được tái sử dụng. Để chạy thành một chương trình hoàn chỉnh, đặt các phương thức static tương ứng trong class `LayoutEquivalence` và khai báo hai class dữ liệu cùng package. Đoạn test không tự chứa đủ các định nghĩa khi copy riêng lẻ.

Phép so dùng `Float.floatToIntBits` để so biểu diễn bit của kết quả float, với lưu ý nó chuẩn hóa các giá trị NaN theo API. Với kernel số học khác hoặc khác runtime/JIT tối ưu, hợp đồng có thể chấp nhận sai số có giới hạn thay vì bit-for-bit. Test ở đây tập trung vào **cùng dữ liệu logic, cùng thứ tự phép toán và mapping ID**.

### 12.1. Khi SoA compact/swap, index không phải identity

Nếu một entity bị xóa bằng swap-and-pop, `id[last]` và **tất cả cột khác** phải được chuyển đến hàng bị xóa; bảng `id → index` phải cập nhật cho entity bị swap. Nếu không, sau vài lần thêm/xóa, chương trình có thể cập nhật vị trí sai entity dù các mảng vẫn có cùng độ dài.

Trong ECS, có thể lưu entity handle với generation và áp dụng structural changes tại barrier. Đừng gửi `row` của SoA ra API như một định danh bền vững.

## 13. Record, immutable và final không đồng nghĩa inline layout

Một `record` Java thường mang tính chất **data carrier** rõ ràng:

```java
record Point(float x, float y) {}

Point p = new Point(1.5f, 2.5f);
```

Nhưng một `Point[]` gồm các **reference đến record instances** theo mô hình class/record thông thường, không tự chuyển thành hai cột float hay một value array inline.

Những hiểu lầm phổ biến:

- **`record` không tự loại bỏ object header** khi runtime thực sự materialize instance thông thường.
- **`final` không bảo đảm object nằm trên stack**, không làm object trở thành C struct.
- **Immutability không tự đảm bảo layout liên tiếp**. Một graph immutable gồm hàng triệu object vẫn có thể tốn header và reference.
- **Record không bất biến sâu** nếu chứa tham chiếu tới object mutable như `List` hoặc array.

### 13.1. Escape analysis có thể tối ưu object tạm

Một JVM/JIT có thể xác định một object không **escape** khỏi phạm vi tối ưu, rồi loại bỏ một số allocation nhờ **scalar replacement** hoặc kỹ thuật liên quan:

```java
static int squaredLength(int x, int y) {
    PointInt p = new PointInt(x, y);
    return p.x * p.x + p.y * p.y;
}

static final class PointInt {
    final int x;
    final int y;

    PointInt(int x, int y) {
        this.x = x;
        this.y = y;
    }
}
```

Trong một ngữ cảnh được JIT tối ưu tốt, `new PointInt(...)` có thể **không tạo heap object thật**. Nhưng điều đó phụ thuộc JIT, escape, inlining, profiling và đường thực thi. Không nên tuyên bố “final class luôn được scalar replace” hoặc “new luôn tốn một object heap”.

### 13.2. Value/inline types là một chủ đề triển khai riêng

Những hướng phát triển JVM cho **value classes/inline representation** có thể thay đổi tradeoff giữa identity object và dữ liệu inline trong một số ngữ cảnh. Nhưng không nên tự coi chúng đã có sẵn, được bật và có cùng semantics trên mọi JDK.

Khi quyết định kiến trúc hiện tại, dựa trên những kiểu và tính năng **được môi trường triển khai thật sự hỗ trợ**. Nếu chỉ có Java class/record thông thường, hãy đo layout mà runtime hiện tại sử dụng thay vì suy từ lộ trình tính năng tương lai.

## 14. Boxing: từ `long` thành `Long` thay đổi đồ thị cấp phát

Xét:

```java
long[] primitive = new long[1_000_000];

Long[] boxed = new Long[1_000_000];

for (int i = 0; i < boxed.length; i++) {
    boxed[i] = Long.valueOf(
        1_000_000_000L + i
    );
}
```

`long[]` chứa một triệu giá trị nguyên thủy 64-bit trong array object. `Long[]` lại chứa **một triệu reference slots** trỏ đến các wrapper `Long` (trong ví dụ cụ thể, những giá trị khác nhau và nằm ngoài các vùng cache wrapper phổ biến).

Mô hình giả định **HotSpot 64-bit, header thông thường 12 byte, alignment 8 byte, compressed reference 4 byte**:

- Mỗi `Long` wrapper có `long value` 8 byte; \(12+8=20\), làm tròn 8 thành **24 byte**.
- Mỗi `Long[]` reference slot khoảng **4 byte**.
- Tổng sơ bộ \(24+4=28\) byte/giá trị, chưa kể array header, metadata và khả năng tối ưu.
- `long[]` chỉ cần khoảng **8 byte/giá trị**, cộng một array header.

Đây là khoảng **3,5 lần** payload+instance footprint giả định cho ví dụ này, không phải cam kết cho mọi JVM.

### 14.1. Đừng suy mỗi boxing luôn tạo mới một wrapper

`Long.valueOf` và các wrapper khác có thể dùng cache cho một số giá trị. JIT còn có thể loại bỏ allocation tạm khi không escape. Trong một số cấu hình, các wrapper đang tồn tại có thể được chia sẻ giữa nhiều reference.

Để đo overhead, phải mô tả **cách tạo dữ liệu, miền giá trị và vòng đời**. Một phép đo dùng một triệu ô cùng trỏ tới một cached wrapper không tương đương một triệu wrapper riêng.

### 14.2. Collections tổng quát dùng wrapper cho primitive

`ArrayList<Long>` chứa object wrapper `Long`, không chứa primitive `long` inline ở các slot của backing array. Với dữ liệu khối lượng lớn, `long[]` hoặc các primitive collections chuyên dụng (nếu phù hợp và được cho phép trong dự án) có thể đáng cân nhắc.

Nhưng `List<Long>` có semantics thư viện, `null`, iterator, generic APIs và khả năng biểu đạt khác. **Không bỏ những hợp đồng đó chỉ vì một phép tính byte.**

## 15. `ArrayList<Particle>` và capacity

Một `ArrayList<Particle>` thường có:

- Object wrapper `ArrayList` với các field quản lý.
- Một backing array chứa các reference tới `Particle`.
- Các object `Particle` thật sự được thêm vào.
- Có thể có **capacity lớn hơn size**, tùy quá trình tăng trưởng.

```java
ArrayList<Particle> particles = new ArrayList<>();
```

Khi thêm phần tử, backing array có thể được cấp lại và copy references tùy thực hiện của thư viện và quy mô.

### 15.1. Capacity và size khác nhau

Giả sử list giữ \(N=1\,000\,000\) entity nhưng capacity backing array lớn hơn. Mỗi ô capacity dư vẫn có thể chiếm một reference slot trong array, dù `size()` không bao gồm phần tử đó.

Không tính ArrayList footprint bằng `N * shallowSize(Particle)` rồi quên wrapper/backing refs; đồng thời không khẳng định toàn bộ capacity luôn bằng đúng một tỷ lệ tăng cụ thể ở mọi bản JDK.

### 15.2. List chứa object null và alias

Hai vị trí trong List có thể tham chiếu **cùng instance**. List còn có thể chứa `null` khi API cho phép. Vì thế, `GraphLayout` của toàn list không thể được tính chính xác bằng “số phần tử × size một object” nếu có alias, cache, object graph hoặc null.

## 16. String và compact strings: biểu diễn thay đổi theo runtime

`String` là kiểu bất biến theo hợp đồng Java, nhưng **biểu diễn nội bộ không được Java API chuẩn hóa**.

Một số HotSpot từ các dòng JDK hiện đại có tối ưu **compact strings**, lưu nội dung bằng `byte[]` cộng thông tin mã hóa nội bộ, thay vì luôn dùng mảng `char[]` cho từng code unit. Chuỗi chỉ cần miền ký tự phù hợp có thể dùng biểu diễn gọn hơn; chuỗi khác có thể cần dữ liệu UTF-16.

### 16.1. Không lấy `length() * 2` làm kích thước heap của String

`String.length()` trả về số **UTF-16 code units**, không phải số ký tự Unicode theo cách người dùng nhìn, và cũng không trực tiếp bằng số byte heap của nội dung.

Kích thước một String có thể bao gồm:

- Shallow size của object String.
- Reference và những field metadata của triển khai.
- Backing array và header của nó.
- Capacity/encoding nội bộ nếu có.
- Việc chia sẻ hoặc deduplicate dữ liệu giữa những chuỗi.
- Khả năng String được intern hoặc tối ưu cấp phát.

**Không tự đọc field private của String bằng reflection để xây tính năng sản phẩm**; biểu diễn ấy có thể thay đổi và chịu cơ chế encapsulation của Java Platform Module System.

### 16.2. String deduplication và interning

Một số GC/runtime hỗ trợ **String deduplication** hoặc các cơ chế chia sẻ backing data phù hợp. `String.intern()` có semantics về chuỗi canonical trong pool nhưng mang tradeoff riêng về quản lý vòng đời, memory và lookup.

Khi đo heap của hàng triệu bản ghi có cùng nhãn, tỷ lệ lặp lại, thời điểm GC và chính sách dedup có thể tạo chênh lệch đáng kể. Không khẳng định “mỗi String trong List luôn có một byte array độc lập” hay “mọi String trùng nhau tự dùng chung buffer”.

## 17. Các object graph phức tạp: map, node, wrapper và nested arrays

Một payload JSON nhỏ khi chuyển thành Java object graph có thể chứa nhiều cấp:

```text
Order
 ├── id: String
 ├── customer: Customer
 │    └── name: String
 └── items: ArrayList<Item>
      ├── Item
      │    ├── sku: String
      │    └── price: Money
      └── Item
           ├── sku: String
           └── price: Money
```

Mỗi node có thể là một object với header và padding; các field reference liên kết graph. Nếu cùng SKU hoặc Currency được chia sẻ, graph footprint có thể thấp hơn tổng naïve theo từng record.

### 17.1. HashMap có chi phí ngoài key/value

`HashMap<K,V>` có thể gồm bảng bucket, entry/nodes, key/value objects, hash metadata và capacity dự phòng. Số object/byte phụ thuộc implementation, load factor, kích thước bảng, va chạm, key/value và các tối ưu/runtime khác.

Không dùng một công thức cố định như “HashMap entry luôn X byte” cho mọi JDK và workload.

### 17.2. Thiết kế DOP: hot và cold data

Một pipeline xử lý hàng triệu bản ghi có thể tách:

- **Hot columns:** `priceMinor[], quantity[], statusCode[]` được quét cho tính toán.
- **Cold metadata:** tên khách, ghi chú, SKU text và graph mô tả chỉ dùng khi hiển thị.
- **Stable ID mapping:** ID nghiệp vụ hoặc handle bảo đảm kết nối giữa hai miền.

Việc chuyển từ object graph sang hot columns có thể được thực hiện **một lần tại biên tính toán**, rồi trả kết quả bằng DTO có hợp đồng. Không nên vừa giữ object graph có thể sửa vừa giữ SoA mutable không có quy tắc nguồn sự thật.

## 18. GC, allocation rate và tính cục bộ bộ nhớ

Kích thước object chỉ là một phần của câu chuyện. Một hệ thống có:

- 200 MB dữ liệu sống nhưng tạo 2 GB object tạm mỗi giây.
- 2 GB dữ liệu sống ổn định và gần như không tạo object mới.

Hai workload có thể có **đặc điểm GC và latency rất khác nhau** dù một thời điểm heap used tương tự.

### 18.1. Allocation rate

`Allocation rate` là số byte được cấp phát trong một khoảng thời gian, không phải tổng bộ nhớ đang sống.

Ví dụ:

```java
for (int i = 0; i < n; i++) {
    Particle p = new Particle(i, 0f, 0f, 1f, 1f, true);
    consume(p);
}
```

Nếu object escape, vòng lặp có thể tạo nhiều allocation và áp lực GC. Nếu JIT inline `consume` và chứng minh object không escape, một phần allocation có thể được loại bỏ. Cần **profiling trên runtime/đường chạy thật**, không dự đoán chỉ từ `new`.

### 18.2. TLAB và cấp phát nhanh

Nhiều HotSpot có cơ chế **Thread-Local Allocation Buffer (TLAB)** cho allocation thông thường. Việc tạo object nhỏ có thể rất nhanh trong đường nóng, nên nói “mỗi `new` là một syscall malloc” là sai.

Dù cấp phát nhanh, **nhiều object sống** vẫn có thể tăng footprint, graph traversal và cache pressure. Tối ưu representation phải đo cả allocation/GC và thời gian quét.

### 18.3. GC moving/compacting và layout

Collector có thể di chuyển object để thu hồi hoặc compact heap. Địa chỉ vật lý một object không phải API Java. Vị trí các instance trong heap có thể thay đổi theo thời gian; việc hai object từng nằm cạnh nhau không phải một hợp đồng lâu dài.

Array storage của dữ liệu primitive cho phép các phần tử được duyệt theo index trong một mảng, nhưng **không có cam kết layout CPU cache-line cố định**, địa chỉ heap không đổi hoặc tất cả array chunk luôn ở cùng NUMA node.

### 18.4. Những object rất lớn và collector

Một số collector có xử lý riêng với object hoặc array rất lớn, khiến allocation hoặc fragmentation khác với hàng loạt object nhỏ. Quy tắc và ngưỡng cụ thể tùy collector/phiên bản/cấu hình; không nên mặc định một array khổng lồ luôn tốt hơn mọi cách chunking.

Chunking thành nhiều primitive arrays có thể giúp quản lý working set và song song, nhưng tạo thêm headers và logic mapping. Cần đo.

## 19. Java heap, direct buffers và vùng nhớ ngoài heap

Một câu hỏi thường xuất hiện là: “Nếu heap object tốn header, chuyển mọi thứ sang direct memory có tốt hơn không?”

Câu trả lời không đơn giản.

### 19.1. Primitive array trong Java heap

```java
float[] values = new float[1_000_000];
```

`values` là array object được JVM/GC quản lý. Nó có header và các phần tử nguyên thủy. Vùng phần tử trong mảng có tổ chức phù hợp với truy cập theo index, nhưng địa chỉ object không phải API ổn định cho mã Java thông thường.

### 19.2. DirectByteBuffer

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer buffer = ByteBuffer
    .allocateDirect(4 * 1_000_000)
    .order(ByteOrder.nativeOrder());

for (int i = 0; i < 1_000_000; i++) {
    buffer.putFloat(i * 4, i * 0.5f);
}

float first = buffer.getFloat(0);
```

Một direct buffer thường dùng vùng nhớ native hoặc cơ chế ngoài heap tương ứng, nhưng vẫn có **một object Java đại diện cho buffer**, metadata/lifecycle và chi phí quản lý native memory.

**Điều cần xác nhận:**

- Địa chỉ, alignment và lifetime được quản lý bằng cơ chế runtime nào?
- Có giới hạn direct memory riêng không?
- Các phép đọc/ghi có tốn bounds checks hoặc overhead nào?
- Byte order đã được quy định chưa?
- Có worker/native library nào còn giữ view khi buffer được đóng/thu hồi không?
- Có cần copy dữ liệu qua biên JNI/network không?
- Công cụ đo heap Java có nhìn thấy phần native payload không?

Không nên nói “direct buffer không có overhead” hoặc “GC không liên quan đến lifetime direct buffer” một cách tuyệt đối. Vòng đời wrapper/cơ chế cleanup vẫn có thể tương tác với GC hoặc API resource scope.

### 19.3. ByteBuffer không tự có field layout type-safe

Nếu tự lưu một record `Particle` trong một `ByteBuffer`, bạn phải xác định **stride, offset, byte order và alignment**:

```text
Mỗi record 24 byte, ví dụ tùy thiết kế:

offset  0: id       int32
offset  4: x        float32
offset  8: y        float32
offset 12: vx       float32
offset 16: vy       float32
offset 20: flags    int32

stride = 24 byte
```

Đây là **hợp đồng nhị phân do ứng dụng tự định nghĩa**. Khác với layout của một Java object thông thường, bạn có thể kiểm soát offset, nhưng phải tự kiểm soát overflow, biên, version schema và quyền sở hữu.

### 19.4. Những API memory mới

Một số JDK có API quản lý vùng memory segment/arena với quy tắc lifecycle rõ hơn so với việc tự thao tác pointer native. Khả năng hỗ trợ và API chính xác phụ thuộc phiên bản Java của dự án. Không tự đưa API ấy vào code portable mà chưa xác nhận phiên bản mục tiêu.

Câu hỏi đúng không phải **heap hay off-heap luôn nhanh hơn**, mà là **biên nào cần dữ liệu có layout nhị phân chủ động và lifetime nào được chứng minh an toàn**.

## 20. Đo object layout bằng JOL

**JOL (Java Object Layout)** là công cụ thư viện thường được dùng để quan sát bố trí object trong JVM, ví dụ object header, field offset, alignment và graph footprint.

JOL **không phải một class nằm sẵn trong Java SE API**. Muốn chạy ví dụ cần thêm dependency JOL phù hợp với JDK và môi trường của dự án. Những chi tiết quyền truy cập module/instrumentation cũng có thể khác nhau giữa bản phát hành và cấu hình runtime.

### 20.1. Một chương trình thăm dò layout

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;
import org.openjdk.jol.vm.VM;

public class LayoutProbe {
    static final class Tiny {
        byte flag;
    }

    static final class Coordinates {
        int x;
        long timestamp;
        boolean valid;
    }

    public static void main(String[] args) {
        System.out.println(VM.current().details());

        System.out.println(
            ClassLayout.parseClass(Tiny.class).toPrintable()
        );

        System.out.println(
            ClassLayout.parseClass(Coordinates.class).toPrintable()
        );

        Coordinates c = new Coordinates();
        c.x = 10;
        c.timestamp = 123456789L;
        c.valid = true;

        System.out.println(
            ClassLayout.parseInstance(c).toPrintable()
        );

        Object[] graph = new Object[3];
        graph[0] = c;
        graph[1] = new Tiny();
        graph[2] = c; // Cùng instance được tham chiếu hai lần.

        System.out.println(
            GraphLayout.parseInstance((Object) graph).toFootprint()
        );
    }
}
```

Cần đọc output theo đúng mục đích:

- `ClassLayout`: một mô hình/quan sát về field offsets, header và kích thước instance theo runtime/cơ chế JOL đang dùng.
- `GraphLayout`: footprint của đồ thị reachable từ root được cung cấp, không phải phép đo **retained size của object trong toàn ứng dụng**.
- `VM.current().details()`: thông tin mô tả VM và các giả định layout có liên quan.

`(Object) graph` cố ý tránh việc truyền array như nhiều phần tử của varargs; mục tiêu là dùng cả array làm **một root**.

### 20.2. Đo ba lớp có cùng payload logic

Hãy so:

```java
final class OneFlag {
    boolean flag;
}

final class OneLong {
    long value;
}

final class ThreeFields {
    boolean flag;
    long timestamp;
    int count;
}
```

Câu hỏi cần trả lời từ JOL:

1. Header có bao nhiêu byte ở runtime này?
2. `boolean` có offset nào và có padding không?
3. `long` được đặt ở offset nào?
4. Field declaration order có giống offset order không?
5. Object alignment cuối instance là bao nhiêu?
6. Kết quả có thay đổi khi đổi flags, JDK hoặc architecture không?

Đừng lấy layout của `ThreeFields` trên một máy rồi dùng offset trong ứng dụng nghiệp vụ như một **API bất biến**.

### 20.3. JOL không thay thế profiling runtime

Một class layout “40 byte/instance” không cho biết:

- Object ấy có thực sự được materialize trong kernel nóng không?
- Mỗi giây bao nhiêu instance được cấp phát?
- Bao nhiêu instance còn sống sau GC?
- Object có nằm gần nhau trong heap thực tế không?
- Hot fields gây bao nhiêu cache misses?
- GC pause, CPU time và end-to-end latency thế nào?

JOL giúp trả lời **câu hỏi cấu trúc**, không phải toàn bộ bài toán hiệu năng.

## 21. `Instrumentation.getObjectSize` và giới hạn đo shallow

Java có một API dành cho Java agent:

```java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(
        String args,
        Instrumentation inst
    ) {
        instrumentation = inst;
    }

    public static long shallowSize(Object object) {
        if (instrumentation == null) {
            throw new IllegalStateException(
                "Chưa khởi chạy Java agent"
            );
        }
        return instrumentation.getObjectSize(object);
    }
}
```

Để sử dụng đúng, ứng dụng phải khởi động với Java agent được đóng gói và khai báo manifest phù hợp. Đoạn code trên **chưa phải một chương trình chạy được độc lập** vì chưa có jar agent và cài đặt runtime.

**Điểm quan trọng:** `Instrumentation.getObjectSize` cho kích thước lưu trữ của **một object** dưới dạng **ước lượng phụ thuộc triển khai** và **không cộng các object tham chiếu tới**. Kết quả không phải `sizeof` portable, không phản ánh retained heap hay tổng chi phí GC.

### 21.1. Đối chiếu JOL với instrumentation

Một quy trình nghiên cứu tốt:

1. Chạy trên **đúng JDK build** ứng dụng dùng.
2. Ghi các JVM flags liên quan.
3. Quan sát layout và instance size bằng JOL.
4. Nếu có agent, đối chiếu shallow size.
5. Dùng heap dump/profiler để kiểm tra graph/retained sizes.
6. Dùng allocation/JFR profiler để kiểm tra sự thật lúc thực thi.

Nếu công cụ báo khác nhau, **đừng chọn tùy tiện con số nhỏ hơn**. Phân tích phạm vi đo, khả năng đoán layout, quyền truy cập nội bộ và những đường JIT đã tối ưu.

## 22. Xác nhận cấu hình JVM trước khi đưa ra con số

Khi cùng một mã chạy trên máy dev, CI và production, kết quả object layout có thể khác. Vì thế, mỗi báo cáo kích thước hoặc benchmark nên đi kèm một **bản ghi cấu hình môi trường**.

### 22.1. Những thông tin tối thiểu

| Nhóm | Thông tin cần ghi |
| --- | --- |
| JDK | Vendor/distribution, version, build |
| JVM | HotSpot hay implementation khác, 32/64-bit |
| Heap | `-Xms`, `-Xmx`, giới hạn container/process |
| Reference | Trạng thái compressed oops và class pointers nếu runtime hỗ trợ |
| Header | Chế độ header, gồm compact nếu có |
| Alignment | `ObjectAlignmentInBytes` hoặc cơ chế tương ứng |
| GC | Collector được chọn và mode quan trọng |
| JIT | Tiered compilation hoặc chế độ chạy ảnh hưởng benchmark |
| Workload | N, kiểu dữ liệu, phần trăm active, số lần tái sử dụng |
| Tooling | Phiên bản JOL/JFR/profiler và cách đo |

### 22.2. Một số lệnh chẩn đoán trên HotSpot

```text
java -version

java -XshowSettings:vm -version

java -XX:+PrintFlagsFinal -version

jcmd <pid> VM.flags

jcmd <pid> VM.info

jcmd <pid> GC.heap_info
```

**Lưu ý:** tính sẵn có, output, tên flag, khả năng attach và quyền thực thi có thể khác nhau theo JDK/JVM, hệ điều hành, container và chính sách bảo mật. Các lệnh là **ví dụ chẩn đoán** để người học thử trên môi trường được phép, không phải hướng dẫn tự động sửa JVM flags production.

Các flag HotSpot liên quan thường gặp có thể mang tên:

```text
UseCompressedOops
UseCompressedClassPointers
ObjectAlignmentInBytes
```

Sự tồn tại và trạng thái hiệu lực phải kiểm tra **trên đúng runtime**. Một số flags/tính năng header khác có thể chỉ xuất hiện ở những bản phát hành nhất định; không nên cho phép source code phụ thuộc vào một tên flag cụ thể.

### 22.3. Đừng nhầm lệnh với kết quả

Không chạy công cụ mà đoán output, chẳng hạn “bản HotSpot nào cũng bật compressed oops” hay “có -Xmx lớn thì chắc chắn tắt nén”. Cấu hình ergonomics và giới hạn có nhiều điều kiện. Đưa ra nhận định hiệu năng phải dựa trên **kết quả VM flags thực nhận**.

## 23. Thử nghiệm giả định: một thay đổi header không luôn tăng đúng số byte

Xét class rất nhỏ:

```java
final class Tiny {
    byte value;
}
```

Giả sử payload field 1 byte và alignment 8 byte.

| Header giả định | Trước làm tròn | Instance size giả định |
| --- | ---: | ---: |
| 8 byte | \(8+1=9\) | 16 byte |
| 12 byte | \(12+1=13\) | 16 byte |
| 16 byte | \(16+1=17\) | 24 byte |

Kết luận quan trọng:

- Giảm header từ 12 xuống 8 **không nhất thiết** làm `Tiny` nhỏ hơn, vì cả hai đều làm tròn thành 16.
- Tăng header 12 lên 16 có thể đưa một object vượt ranh giới alignment, làm size tăng từ 16 lên 24.
- Với lớp khác, số byte tiết kiệm có thể khác.

Do đó không thể suy **“header giảm 4 byte → mọi instance tiết kiệm đúng 4 byte”**. Cần xét alignment và field layout.

### 23.1. Thay alignment cũng có thể tăng padding

Giả sử object có tổng header + field = 33 byte:

| Alignment | Kết quả làm tròn |
| --- | ---: |
| 8 | 40 byte |
| 16 | 48 byte |
| 32 | 64 byte |

Ví dụ là toán học thuần, không có nghĩa tất cả những giá trị alignment đều được hỗ trợ hoặc hiệu quả trên mọi JVM.

### 23.2. Thay độ rộng reference có thể ảnh hưởng đồ thị hơn object riêng lẻ

Nếu `Object[]` có một triệu ô:

- Reference 4 byte: payload khoảng 4 MB.
- Reference 8 byte: payload khoảng 8 MB.

Mức khác biệt khoảng 4 MB chỉ từ array slots, **chưa kể** object mà các slot trỏ tới. Nếu instance còn có nhiều reference fields, tác động có thể tăng. Ngược lại, class chỉ chứa các primitive fields có thể ít nhạy hơn với độ rộng ordinary references, mặc dù header vẫn có thể thay.

## 24. Bitset và packing flags: tiết kiệm byte kèm tradeoff

Một triệu giá trị `boolean` trong một số cấu hình HotSpot có thể được biểu diễn bằng khoảng một triệu byte payload cho `boolean[]`. Nếu mỗi cờ chỉ cần một bit và có thể truy cập bằng bitmap, mức payload lý tưởng:

\[
\left\lceil \frac{N}{8} \right\rceil\text{ byte}.
\]

Với \(N=1{,}000{,}000\), khoảng 125.000 byte thay vì khoảng 1.000.000 byte, **nếu** runtime dùng một byte cho mỗi giá trị boolean và không tính headers/capacity.

### 24.1. Một bitmap đơn giản bằng `long[]`

```java
final class ActiveBits {
    private final long[] words;
    private final int size;

    ActiveBits(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("size");
        }
        this.size = size;
        this.words = new long[
            (int) ((size + 63L) / 64L)
        ];
    }

    void set(int index, boolean active) {
        check(index);
        int word = index >>> 6;
        long mask = 1L << (index & 63);

        if (active) words[word] |= mask;
        else words[word] &= ~mask;
    }

    boolean get(int index) {
        check(index);
        int word = index >>> 6;
        return (words[word] & (1L << (index & 63))) != 0;
    }

    private void check(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException();
        }
    }
}
```

Đoạn code muốn nhấn mạnh việc **index → word + bit**; trong sản phẩm, có thể dùng `java.util.BitSet` hoặc cấu trúc khác phù hợp. Với kích thước cực lớn, phải tính chỉ số bằng kiểu đủ rộng và xử lý giới hạn array size rõ ràng.

### 24.2. Vì sao bitset không luôn nhanh hơn?

- Truy cập một cờ cần tính chỉ số word và mask.
- Cập nhật hai bit khác nhau trong cùng word từ hai worker có thể tạo **tranh chấp read–modify–write**, dù về logic là hai entity khác nhau.
- Nếu muốn atomic update trên word chia sẻ, cần cơ chế phù hợp.
- Một kernel đọc/ghi mọi cờ tuần tự có thể nhanh với `boolean[]` hoặc `byte[]` vì code đơn giản, tùy JIT.
- Nếu cần count/scan active bits, bitset lại có thể tận dụng các thao tác word-level như popcount.

**Bài toán này đặc biệt liên quan concurrency:** nén hai cờ của hai worker vào cùng một word có thể phá giả định “mỗi worker ghi một ô độc lập”. Ownership phải được xét theo **đơn vị truy cập thật**, không chỉ entity ID.

### 24.3. Ghi chú về ví dụ allocator bitset

Biểu thức cấp phát trong ví dụ nên được hiểu là **một minh họa giới hạn array Java**, không phải bộ cấp phát cho mọi quy mô. Một phiên bản giản lược, dễ kiểm tra hơn cho workload được chặn trước:

```java
static long[] newWordsFor(int size) {
    if (size < 0) {
        throw new IllegalArgumentException("size");
    }
    int wordCount = (int) ((size + 63L) / 64L);
    return new long[wordCount];
}
```

Vì `size` là `int` không âm, phép tính dùng `long` trước khi chia tránh overflow cộng `63` trên `int`. Cấp phát thật vẫn có thể thất bại vì memory limit hoặc array limit của JVM. **Nên dùng biến thể minh bạch này** khi triển khai bitmap tối giản.

## 25. Cache locality, false sharing và `@Contended`

Một layout object có thể ảnh hưởng hai vấn đề khác nhau:

- **Spatial locality:** dữ liệu thường dùng có nằm gần nhau để một cache line tải được nhiều giá trị hữu ích không?
- **False sharing:** hai thread ghi các vị trí logic khác nhau nhưng cùng cache line, gây coherence traffic.

### 25.1. Ví dụ counter theo worker

```java
final class Counters {
    volatile long count0;
    volatile long count1;
}
```

Nếu hai worker liên tục cập nhật hai field riêng, chúng có thể gây false sharing **trong một số layout/cache configuration**, dù không cùng ghi một field. Nhưng không thể khẳng định hai field chắc chắn nằm cùng cache line chỉ từ source.

### 25.2. `@Contended` là giải pháp đặc thù triển khai

Một số HotSpot hỗ trợ cơ chế padding liên quan annotation `@Contended` và những options kiểm soát. Đó **không phải một annotation portable trong Java SE API mà ứng dụng nên dùng tùy tiện**. Quyền sử dụng, package nội bộ, flag hạn chế và kích thước padding khác nhau theo runtime.

Cách thường dễ quản lý hơn:

- Mỗi worker giữ counter cục bộ, merge sau join.
- Dùng `LongAdder` khi cần throughput cao cho một số dạng counter và chấp nhận semantics đọc tổng phù hợp.
- Phân vùng theo chunk/buffer với ownership rõ.
- Chỉ dùng padding khi profiler chỉ ra đúng hot cache line.

**Không “padding tất cả mọi object”** vì sẽ tăng heap footprint và có thể làm locality xấu đi.

### 25.3. Cache line không phải object alignment

Ví dụ một CPU dùng cache line 64 byte và JVM dùng object alignment 8 byte. **Hai đơn vị này hoàn toàn khác nhau**. Một object có thể nhỏ hơn hoặc lớn hơn một cache line, nhiều object có thể cùng line, và reference không cho biết address alignment chính xác của mọi object.

## 26. Object layout và Java Memory Model: không nhầm byte offset với quyền đồng thời

Biết `x` nằm ở offset nào trong một object không trả lời câu hỏi có thể đọc/ghi `x` từ nhiều thread hay không.

`final` giúp một số quy tắc khởi tạo và quan sát theo Java Memory Model nếu object được xây và công bố đúng. `volatile` cung cấp semantics visibility/ordering cho field phù hợp. `synchronized`/locks/atomics tạo cơ chế đồng bộ. **Không yếu tố nào có thể bị thay bằng “đặt hai field cách nhau 64 byte”**.

### 26.1. Ví dụ snapshot bất biến

```java
record FrameConfig(float dt, float damping) {}

FrameConfig cfg = new FrameConfig(0.016f, 0.98f);
```

Nhiều worker có thể dùng cấu hình ổn định này như dữ liệu chỉ đọc, với điều kiện **reference tới object được công bố an toàn** và không có mutable nested state làm phá hợp đồng.

Việc một record có thể bị JIT tối ưu layout/allocation không thay đổi yêu cầu về **safe publication** của một trạng thái chia sẻ giữa thread.

### 26.2. SoA và quyền ghi độc quyền theo chunk

```text
ParticleColumns:
  x[], y[], vx[], vy[]

Worker 0:
  ghi x[0..999], y[0..999]

Worker 1:
  ghi x[1000..1999], y[1000..1999]

Cả hai chỉ đọc vx[], vy[] ổn định.
```

Nếu các dải không chồng, buffer còn sống, không ai đồng thời compact/reallocate và có điểm join trước khi publish, **không cần mutex cho từng phép cập nhật vị trí**. Điều này là lợi ích của phân quyền dữ liệu, không phải do JVM object header nhỏ hay lớn.

Nếu hai worker cập nhật hai bit trong cùng một `long` bitmap bằng các phép non-atomic, phân chia theo entity ID **không đủ**; đơn vị cập nhật thực là cùng một word.

## 27. Đo benchmark Java đúng cách: JMH, warm-up và allocation

Một lỗi rất thường gặp:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    PointInt p = new PointInt(i, i + 1);
}
long elapsed = System.nanoTime() - start;
```

Đây **không phải phép đo object allocation đáng tin**. JIT có thể loại bỏ toàn bộ object và vòng lặp vì không có kết quả quan sát. Kể cả khi phép đo có thời gian khác 0, JVM có warm-up, tiered compilation, GC, frequency scaling và nhiều biến khác.

### 27.1. Dùng JMH cho microbenchmark

**JMH (Java Microbenchmark Harness)** là framework hỗ trợ warm-up, fork, đo lặp lại và tổ chức benchmark JVM. Nó cần dependency/plugin phù hợp với dự án, không tự có trong Java SE.

Ví dụ sử dụng `Particle` và `ParticleColumns` ở phần 11:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class LayoutReadBenchmark {
    @Param({"1000", "100000"})
    public int n;

    private Particle[] objects;
    private ParticleColumns columns;

    @Setup(Level.Trial)
    public void setup() {
        objects = new Particle[n];
        columns = new ParticleColumns(n);

        for (int i = 0; i < n; i++) {
            objects[i] = new Particle(
                i, i * 0.5f, i * 0.25f,
                1f, 2f, true
            );

            columns.id[i] = i;
            columns.x[i] = i * 0.5f;
            columns.y[i] = i * 0.25f;
            columns.vx[i] = 1f;
            columns.vy[i] = 2f;
            columns.active[i] = true;
        }
    }

    @Benchmark
    public float sumObjectX() {
        float total = 0f;
        for (Particle p : objects) {
            total += p.x;
        }
        return total;
    }

    @Benchmark
    public float sumColumnX() {
        float total = 0f;
        for (int i = 0; i < columns.size; i++) {
            total += columns.x[i];
        }
        return total;
    }
}
```

JMH đọc giá trị trả về nên giảm rủi ro dead-code elimination quá đơn giản. Nhưng vẫn cần xem xét JIT inlining, escape analysis, hiệu ứng cache, kiểu truy cập và tổng khối lượng công việc thật.

### 27.2. Tại sao phép đo này không quyết định toàn hệ thống?

Benchmark trên **chỉ một cột x** có thể rất thuận lợi cho SoA. Ứng dụng thực có thể phải:

- Parse DTO, validate dữ liệu và phân quyền.
- Chuyển từ object graph sang SoA.
- Tính nhiều kernel, một số cần toàn bộ record.
- Xử lý thêm/xóa entity và giữ mapping ID.
- Serialize kết quả về DTO.
- Lưu database và thực hiện I/O.
- Chạy trong nhiều request đồng thời.

Phải đo **end-to-end** hoặc một benchmark pha đủ đại diện. Khi chuyển đổi tốn 30 ms nhưng kernel tiết kiệm 1 ms cho một lần xử lý, thiết kế có thể tệ hơn nếu không tái sử dụng layout.

### 27.3. Những đối chứng cần giữ

- Cùng JVM vendor/build và flags.
- Cùng dữ liệu đầu vào và kết quả.
- Cùng kích thước \(N\), tỷ lệ active và phân bố ID.
- Đã warm-up, chạy nhiều fork/iteration.
- Chỉ định có tính chi phí cấp phát/khởi tạo hay không.
- Không thay kiểu số (`float` sang `double`) mà không ghi nhận khác biệt.
- Không so AoO với SoA trong khi một phiên bản làm nhiều phép tính hơn.
- Kiểm tra allocation rate, GC pause và peak heap khi workload có object churn.

## 28. JFR, heap dump và quan sát thực tế

Ngoài JOL và JMH, khi cần hiểu **object sống thật và allocation tại runtime**, có thể dùng các công cụ chẩn đoán.

### 28.1. Java Flight Recorder (JFR)

JFR hỗ trợ thu thập một số sự kiện liên quan allocation, GC, CPU và runtime, tùy cấu hình và sự kiện được bật.

Ví dụ lệnh thường gặp với JVM hỗ trợ:

```text
java -XX:StartFlightRecording=filename=layout.jfr,duration=30s -jar app.jar
```

Lệnh là ví dụ để chạy trong môi trường thử nghiệm được phép, **không phải một phép đo đã được thực hiện ở đây**. Event sampling/allocation recording có giới hạn độ chính xác và overhead; cần hiểu cấu hình thu thập.

### 28.2. Heap dump và dominator tree

Heap dump giúp quan sát những object **đang còn sống/có thể truy cập** tại thời điểm chụp. Công cụ heap analysis có thể cung cấp:

- Số instance theo class.
- Shallow heap và retained heap ước lượng.
- Các đường GC roots giữ object sống.
- Nhiều object wrapper/array/string bất thường.
- Dominator tree để tìm vùng bộ nhớ bị giữ bởi một root.

Chụp heap dump có thể tốn RAM, I/O và tác động latency, đồng thời chứa dữ liệu nhạy cảm. Không bật chụp tùy tiện trong production khi chưa có kế hoạch vận hành và bảo mật.

### 28.3. Native memory tracking và direct memory

Nếu ứng dụng dùng direct buffers, JNI hoặc runtime code caches, chỉ nhìn Java heap có thể bỏ sót phần lớn footprint. Một số HotSpot có **Native Memory Tracking (NMT)** và công cụ liên quan để phân nhóm native allocation.

Tính sẵn có và độ chi tiết phụ thuộc cấu hình; NMT có overhead và không thay thế mọi công cụ đo RSS của hệ điều hành.

### 28.4. Kết hợp công cụ theo câu hỏi

| Câu hỏi | Công cụ/kỹ thuật có thể phù hợp |
| --- | --- |
| Field ở offset nào trên JVM này? | JOL, runtime layout inspection |
| Một object nông chiếm bao nhiêu? | JOL / Instrumentation |
| Đồ thị object từ root lớn cỡ nào? | Graph footprint, heap analysis |
| Ai giữ object sống? | Heap dump + dominator |
| Class nào đang cấp phát nhiều? | JFR/allocation profiler |
| GC có làm tăng latency? | JFR/GC logs, profiler |
| SoA có quét nhanh hơn không? | JMH + correctness tests |
| CPU cache có là nút thắt? | Hardware counters/perf profiler thích hợp |
| RSS lớn hơn heap vì sao? | Native memory/process tools |
| Cấu hình nén và alignment thật? | JVM flags + JOL VM details |

Đừng dùng một phép đo `Runtime.freeMemory()` duy nhất để thay tất cả những câu hỏi trên.

## 29. Chuyển biểu diễn: tính chi phí hoàn vốn trước khi tối ưu

Một service nhận 100.000 DTO và chuyển sang SoA để tính toán.

Đặt:

- \(C\): thời gian chuyển object graph sang các primitive arrays.
- \(T_o\): thời gian một lượt tính trực tiếp trên object graph.
- \(T_s\): thời gian một lượt tính trên SoA đã chuẩn bị.
- \(F\): số lượt xử lý trên cùng representation.
- \(P\): chi phí projection/serialize thêm nếu cần trả về object DTO.

Mô hình đơn giản:

\[
T_{\mathrm{objects}}=F\cdot T_o
\]

\[
T_{\mathrm{SoA}}=C+F\cdot T_s+P.
\]

SoA có lợi về thời gian trong mô hình khi:

\[
C+P < F(T_o-T_s).
\]

### 29.1. Ví dụ số học giả định

Giả sử đo được trên một workload minh họa:

- Chuyển đổi \(C=20\) ms.
- Trả kết quả \(P=5\) ms.
- Object kernel \(T_o=8\) ms/lượt.
- SoA kernel \(T_s=5\) ms/lượt.

Với \(F=5\):

\[
T_{\mathrm{objects}}=40\text{ ms}
\]

\[
T_{\mathrm{SoA}}=20+25+5=50\text{ ms}.
\]

SoA **chậm hơn** cho tác vụ này. Với \(F=20\):

\[
T_{\mathrm{objects}}=160\text{ ms}
\]

\[
T_{\mathrm{SoA}}=20+100+5=125\text{ ms}.
\]

SoA **nhanh hơn** theo số liệu giả định. Những con số này không phải benchmark có thật; bài tập nhấn mạnh **số lần tái sử dụng layout**.

### 29.2. Tối ưu footprint không luôn tối ưu CPU

Có thể SoA giúp giảm memory peak đủ để tránh GC pressure/OOM nhưng không cải thiện throughput cho kernel ngắn. Ngược lại, một object layout có locality kém vẫn có thể đủ nhanh nếu số entity nhỏ và I/O chiếm phần lớn thời gian.

Đặt mục tiêu đo cụ thể:

- Giảm peak live heap?
- Giảm allocation rate/GC pauses?
- Giảm latency p95/p99?
- Tăng entity updates/giây?
- Giảm native RSS?
- Giảm chi phí chuyển DTO ↔ kernel?

Không có một chỉ số duy nhất gọi là “hiệu năng DOP”.

## 30. Quyền sở hữu, định danh và tính đúng đắn khi tối ưu layout

Chuyển từ `List<Particle>` sang `ParticleColumns` tạo ra một thay đổi sâu hơn việc tiết kiệm object header. Nó đặt ra các ràng buộc:

### 30.1. Nguồn sự thật

Nếu vừa giữ `Particle` mutable cho UI, vừa giữ `ParticleColumns` mutable cho simulation, phải quy định:

- Bản nào chứa giá trị mới nhất?
- Thay đổi từ UI chuyển qua command nào?
- Khi nào cập nhật snapshot/DTO?
- Có được phép một worker sửa cùng entity ở hai representation không?
- Nếu cập nhật dở dang, rollback ở biên nào?

Một giải pháp thường dễ suy luận là **một nguồn sự thật trong mỗi pha**:

```mermaid
flowchart TD
    A["Request DTO / input chưa tin cậy"] --> B["Parse + validate"]
    B --> C["Domain data đã có hợp đồng"]
    C --> D["Chuyển một lần sang workspace SoA nếu cần"]
    D --> E["Batch/chunk kernel có owner rõ"]
    E --> F["Kiểm tra bất biến và hoàn tất pha"]
    F --> G["Snapshot + output DTO"]
    G --> H["Serialize/public API"]
```

Bước chuyển đổi ở ranh giới API/validation có thể là **bắt buộc** để bảo vệ hợp đồng; không nên xóa chỉ vì muốn ít copy hơn.

### 30.2. ID khác array index

Nếu SoA xóa phần tử ở index 10 bằng swap-and-pop, phần tử cuối có thể được chuyển lên index 10. Khóa nghiệp vụ hoặc entity handle **không thể đơn giản là vị trí index hiện tại** nếu các consumer giữ nó qua mutation.

Cần mapping `id → denseIndex` hoặc handle có generation, đặc biệt trong ECS.

### 30.3. Một hàng tương ứng một entity

Với các cột:

```text
id:     [E1, E2, E3]
x:      [x1, x2, x3]
vx:     [v1, v2, v3]
active: [1,  1,  0]
```

Thêm/xóa/compact phải cập nhật **mọi cột**. Lệch chỉ một cột có thể làm engine tính vận tốc của E3 cho E2. Một lần chạy nhanh hơn không có giá trị nếu mapping ID sai.

### 30.4. Không truy cập dữ liệu dở dang

Một chunk SoA đang được worker ghi không phải snapshot an toàn để GUI hoặc request khác đọc. Cần ownership và structural barrier/double buffering/transaction tùy ngữ cảnh. DOP ưu tiên **giới hạn trạng thái biến đổi có thể quan sát** chứ không cấm mutation cục bộ.

## 31. Những ngộ nhận phổ biến

**“Mọi object Java có header đúng 12 byte.”** Sai. Đây chỉ là một giả định của một số cấu hình HotSpot header truyền thống; JVM/phiên bản/chế độ compact có thể khác.

**“JVM 64-bit thì mọi reference 8 byte.”** Sai trong môi trường có compressed oops. Phải kiểm tra runtime.

**“Compressed class pointers và compressed oops là cùng một flag.”** Không. Chúng nói về hai loại thông tin tham chiếu khác nhau, với điều kiện hỗ trợ riêng.

**“Tổng kích thước các field bằng instance size.”** Sai. Có header, field padding và object alignment.

**“Field luôn nằm theo thứ tự khai báo.”** Không có cam kết portable về offset.

**“Dùng `record` thì object thành inline struct.”** Không với record thông thường theo mô hình class; record không tự loại header và reference indirection.

**“Có `new` trong Java source thì chắc chắn một heap object được cấp mỗi lần.”** Không. JIT có thể scalar replace allocation không escape.

**“Một `Particle[]` là dãy Particle structs liên tiếp.”** Không. Nó là array của reference đến object instances.

**“Một `int[][]` là một khối 2D contiguous.”** Không; đó là mảng của các mảng với header/reference riêng.

**“`String.length()*2` là heap payload của mọi String.”** Sai. Compact strings, encoding, backing arrays và sharing làm thay đổi footprint.

**“`Long.valueOf` luôn cấp wrapper mới.”** Không. Caching và JIT có thể thay đổi hành vi allocation quan sát được.

**“JOL đo retained size của tất cả object trong ứng dụng.”** Không. ClassLayout/shallow size/graph footprint có phạm vi khác nhau; retained size cần phân tích reachability và dominance.

**“`Runtime.totalMemory()-freeMemory()` đo size một object chính xác.”** Không. GC, TLAB và các allocation khác làm phép đo đó không đáng tin cho object nhỏ.

**“Dùng direct buffer sẽ xóa mọi overhead và mọi rủi ro GC.”** Không. Có wrapper, native memory management, lifetime và quyền sở hữu riêng.

**“SoA luôn nhanh hơn AoO.”** Không. Nó thuận lợi khi quét vài cột nóng, nhưng có chi phí chuyển representation, quản lý ID và khả năng mất locality khi access cả record.

**“Đổi alignment lớn hơn luôn nhanh hơn.”** Không. Padding, heap và compressed reference encoding có thể làm lợi bất cập hại.

**“Dùng boolean bitset giúp giảm memory mà không ảnh hưởng concurrency.”** Không. Hai bit khác entity có thể nằm trong cùng word; cập nhật cần xét đơn vị atomic/ownership.

**“Tối ưu object layout đồng nghĩa hết cần GC tuning.”** Không. Allocation rate, lifetime, collector, heap size, pause goals và workload đều quan trọng.

**“Một benchmark đã chứng minh kích thước/hiệu năng cho mọi Java runtime.”** Không. Cần ghi rõ JDK build, flags, workload, độ tin cậy phép đo và môi trường phần cứng.

## 32. Checklist khi đánh giá object layout trên JVM

| Câu hỏi | Cần ghi nhận hoặc kiểm chứng |
| --- | --- |
| **Phạm vi** | Cần đo shallow object, graph footprint, retained heap hay allocation rate? |
| **Runtime** | Vendor, JDK version/build, JVM implementation và kiến trúc? |
| **Header** | Header truyền thống hay compact; chế độ thực tế? |
| **References** | Compressed oops/class pointers có hiệu lực? |
| **Alignment** | Object alignment và layout field có padding thế nào? |
| **Object graph** | Có bao nhiêu instance thật, có sharing/alias/null không? |
| **Arrays** | Primitive array hay reference array; capacity có dư không? |
| **Strings** | Encoding, dedup/intern, backing storage có ảnh hưởng? |
| **Boxing** | Có wrapper allocation/caching/escape analysis? |
| **GC** | Dữ liệu sống bao lâu; allocation rate và pause như thế nào? |
| **Native memory** | Có direct buffers/JNI/FFM/metaspace/code cache đáng kể? |
| **Layout lựa chọn** | AoO/AoS, SoA, chunked SoA, bitmap hay hybrid? |
| **Correctness** | ID, field mapping, ownership, precision và order có giữ không? |
| **Workload** | Đọc field nào, bao nhiêu pass, tần suất thêm/xóa entity? |
| **Tooling** | JOL/JFR/JMH/heap profiler đang đo cái gì? |
| **Kết luận** | Đã so end-to-end thay vì chỉ một vòng quét nóng? |

Chỉ cần thiếu một giả định lớn (chẳng hạn compressed references bị tắt hoặc object header ở chế độ khác), **con số tính từ sơ đồ có thể sai đáng kể**.

## 33. Bài tập thực hành

### Bài tập 1: Header và alignment

Giả sử header 12 byte, field payload + padding nội bộ 21 byte, alignment 8 byte.

**Yêu cầu:** Tính instance size theo `alignUp`. Nếu alignment chuyển thành 16 byte mà mọi yếu tố khác giữ nguyên, kích thước là bao nhiêu?

**Gợi ý:** \(12+21=33\). Làm tròn theo 8 thành 40; theo 16 thành 48. Đây là bài toán **giả định**, không phải khẳng định mọi `Particle` thực tế.

### Bài tập 2: Object array và primitive columns

Một triệu entity có instance shallow 40 byte và mảng reference 4 byte/slot.

**Yêu cầu:** Ước lượng footprint cơ bản của `Entity[]` + instances, bỏ qua header mảng và những object khác. So với dữ liệu SoA gồm một `int`, bốn `float` và một cờ 1-byte mỗi entity.

**Gợi ý:** AoO khoảng 44 MB; SoA khoảng 21 MB payload + array headers. Chênh lệch mô hình khoảng 23 MB; phải đo trên JVM thật.

### Bài tập 3: Nén tham chiếu

Với một triệu reference slots, giả sử các slot rộng 4 hoặc 8 byte.

**Yêu cầu:** Tính payload mỗi mảng và mức chênh; giải thích vì sao kết quả không tự cho biết kích thước của những object được tham chiếu.

**Gợi ý:** 4 MB so với 8 MB, chênh 4 MB; payload referent nằm ngoài array.

### Bài tập 4: Một thay đổi header có tiết kiệm mọi object không?

Class có một field `byte`, alignment 8 byte. So header 8, 12 và 16 byte.

**Yêu cầu:** Tính size theo mô hình và rút ra điều kiện khi giảm header không giảm shallow size do padding.

**Gợi ý:** 8+1→16, 12+1→16, 16+1→24.

### Bài tập 5: Mảng của mảng

```java
int[][] grid = new int[1000][1000];
```

**Yêu cầu:** Vẽ sơ đồ object graph của `grid`, đếm số array objects theo mô hình khởi tạo này, so với `int[] flat = new int[1_000_000]`.

**Gợi ý:** Một outer reference array và một nghìn `int[]` hàng: tổng 1001 array objects. Một flat array chỉ có một array object, nhưng cần tự tính index.

### Bài tập 6: Boxing và cached wrapper

So `long[]` với `Long[]` gồm một triệu số khác nhau ngoài miền cache phổ biến.

**Yêu cầu:** Dùng giả định wrapper 24 byte và reference 4 byte để tính footprint sơ bộ mỗi giá trị; nêu ít nhất ba lý do không thể áp kết quả cho mọi runtime.

**Gợi ý:** Long[] khoảng 28 byte/giá trị, long[] khoảng 8; caching, JIT allocation elimination, layout/heap settings và sharing đều có thể ảnh hưởng.

### Bài tập 7: Shallow, graph và retained

`Customer1` và `Customer2` cùng tham chiếu một `String sharedName`; cả hai Customer có root khác nhau.

**Yêu cầu:** Vì sao graph footprint tính theo từng root không được cộng ngây thơ thành tổng bộ nhớ duy nhất? Vì sao bỏ Customer1 chưa chắc giải phóng sharedName?

**Gợi ý:** SharedString là object chung; retained size phụ thuộc còn reference từ Customer2.

### Bài tập 8: Đọc kết quả JOL

Chạy JOL trên class `Tiny`, `Coordinates` và một `int[11]` của JDK đang được dự án dùng.

**Yêu cầu:** Ghi lại vendor/build, VM details, header, field offsets, object alignment, actual size; so với công thức giả định. Nếu khác, giải thích bằng layout runtime thay vì khẳng định công cụ sai.

**Gợi ý:** Giữ log JVM flags và không chỉ chụp bảng size mà thiếu bối cảnh.

### Bài tập 9: String footprint

Có một triệu bản ghi, 80% dùng cùng tên trạng thái `"PAID"`, còn lại dùng chuỗi dài.

**Yêu cầu:** Liệt kê những yếu tố có thể khiến footprint String nhỏ/lớn hơn `records * (header + length*2)`.

**Gợi ý:** Compact strings, intern/dedup, shared references, backing arrays và miền ký tự.

### Bài tập 10: Kiểm thử SoA

Cho ba entity `E1,E2,E3` với các cột ID, Position, Velocity và Active. Xóa E2 bằng swap-and-pop.

**Yêu cầu:** Viết lại tất cả các cột và `idToIndex`, giải thích vì sao không được swap mỗi `id[]`.

**Gợi ý:** E3 di chuyển từ cuối lên vị trí E2; mọi field phải đi theo E3.

### Bài tập 11: Tính điểm hoàn vốn chuyển SoA

Giả sử chuyển đổi tốn 20 ms, serialize/projection thêm 5 ms; mỗi pass AoO tốn 8 ms, SoA tốn 5 ms.

**Yêu cầu:** Tính số pass nguyên tối thiểu để SoA có tổng thời gian nhỏ hơn AoO trong mô hình.

**Gợi ý:** \(25+5F<8F\Rightarrow F>25/3\); ít nhất 9 lượt.

### Bài tập 12: Chọn công cụ đo

Một ứng dụng có RSS tăng nhanh nhưng Java heap used ổn định; ứng dụng dùng direct buffers lớn.

**Yêu cầu:** JOL có giải thích được toàn bộ vấn đề không? Đề xuất công cụ đo Java heap và native memory, kèm lưu ý vận hành.

**Gợi ý:** JOL chỉ về object layout, JFR/heap profiler cho heap, NMT/process tools cho native; đo trực tiếp trên runtime được phép.

### Bài tập 13: False sharing và bitset

Hai worker cập nhật cờ của hai entity khác nhau, nhưng hai cờ thuộc cùng một word `long` trong bitmap.

**Yêu cầu:** Giải thích vì sao phân vùng theo entity chưa đủ nếu update dùng read–modify–write trên word; đề xuất cách phân vùng đúng.

**Gợi ý:** Phân quyền ghi theo **word**, hoặc dùng atomic bit update thích hợp, hoặc gộp các thay đổi sau barrier.

### Bài tập 14: GC và allocation rate

Hai dịch vụ cùng dùng 300 MB heap live. A cấp phát 5 GB object tạm mỗi giây; B chỉ cấp vài MB/giây.

**Yêu cầu:** Vì sao hai dịch vụ có thể khác GC pause/CPU dù heap live tương tự? Nêu những chỉ số phải profiling.

**Gợi ý:** Allocation rate, lifetime distribution, collection frequency, pause durations, collector config và escaped objects.

### Bài tập 15: Thay đổi JDK và giả định layout

Đội phát triển nâng JDK hoặc đổi runtime container; một benchmark footprint cho object nhỏ thay đổi.

**Yêu cầu:** Đề xuất quy trình xác nhận sự khác biệt trước khi thay code từ AoO sang SoA.

**Gợi ý:** Ghi lại JVM build/flags, compressed references, header mode, alignment, JOL sizes, heap graph và benchmark cùng workload; tách sự thay đổi layout khỏi sự thay đổi GC/JIT.

## 34. Ghi nhớ

**Object layout là chi tiết triển khai JVM, không phải hợp đồng byte-level cố định của Java.** Muốn hiểu footprint của một object, phải phân biệt header, field storage, padding, alignment và reference indirection. Muốn hiểu footprint của một tập dữ liệu, phải tính cả array/list wrappers, object graph, sharing, capacity, boxing, strings và vòng đời allocation.

Những ý quan trọng nhất:

- **Đừng tuyệt đối hóa một con số:** Header 12 byte, reference 4 byte và alignment 8 byte là các giả định có thể đúng với một số HotSpot, không phải định luật Java.
- **Runtime quyết định representation:** 32/64-bit, compressed oops, compressed class pointers, compact headers, alignment, JVM build và GC có thể tác động footprint.
- **Object array khác primitive array:** `Particle[]` chứa tham chiếu tới instances riêng; `float[]` chứa giá trị primitive. SoA có thể giảm object count và truy cập gián tiếp cho các kernel quét cột nóng.
- **Immutability khác inline layout:** `record` và `final` giúp hợp đồng dữ liệu, nhưng không tự biến object thành inline struct; JIT có thể loại cấp phát trong một số ngữ cảnh nhưng không được trông chờ vô điều kiện.
- **Đo đúng phạm vi:** Shallow size, graph footprint, retained size, allocation rate, heap committed và RSS là các chỉ số khác nhau. JOL, JFR, JMH và heap/native profilers phục vụ các câu hỏi khác nhau.
- **Không đánh đổi tính đúng đắn lấy vài byte:** Các cột SoA phải đồng bộ theo ID, quyền sở hữu buffer phải rõ, thay đổi cấu trúc cần cập nhật mapping, và ranh giới validation/API cần được giữ.
- **Tối ưu end-to-end theo workload:** Chuyển object graph sang SoA chỉ đáng khi lợi ích của locality, batch/SIMD và giảm GC bù được chi phí chuyển đổi, mapping, publish và bảo trì.

Đối với **DATA_ORIENTED_PROGRAMMING**, hiểu object layout không phải để tránh dùng class bằng mọi giá. Nó giúp ta phân biệt **mô hình nghiệp vụ dễ hiểu** với **biểu diễn lưu trữ phù hợp cho pha tính toán**: giữ dữ liệu và hợp đồng rõ ràng ở biên, giảm trạng thái mutable chia sẻ, chỉ chuyển representation tại những ranh giới có giá trị, rồi kiểm chứng bằng số đo trên **đúng JVM và cấu hình vận hành thực tế**.


