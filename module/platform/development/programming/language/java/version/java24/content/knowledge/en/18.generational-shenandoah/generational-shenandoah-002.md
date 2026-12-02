# Thiết kế phân thế hệ và giả thuyết phần lớn đối tượng có tuổi thọ ngắn

## 1. Mục tiêu và tình trạng Generational Shenandoah hiện hành

Sau bài học, bạn có thể:

1. Giải thích **giả thuyết thế hệ** (*weak generational hypothesis*): trong nhiều ứng dụng, phần lớn đối tượng mới được cấp phát trở thành rác sau thời gian ngắn.
2. Phân biệt **young generation** và **old generation**, hiểu quá trình thu gom young, sống sót (*survival*), thăng thế hệ (*promotion*) và thu hồi old.
3. Giải thích vì sao **old-to-young references** phải được theo dõi khi GC chỉ quét young; nhận biết vai trò remembered set và card table.
4. Mô tả cách **Generational Shenandoah** kết hợp phân thế hệ với các công việc GC chạy đồng thời để giảm tổng chi phí thu gom, nhưng vẫn phải bảo vệ độ trễ.
5. Chọn đúng tùy chọn JVM trên **JDK 24** so với **JDK 25–27**, phân biệt một tính năng GC **experimental** với chế độ **product** và với **mặc định JVM**.
6. Thiết kế thí nghiệm dùng GC logging/JFR để so sánh hoạt động thực tế; biết khi nào giả thuyết tuổi thọ ngắn không đủ và khi nào nên chọn GC khác.

> **Trạng thái đến 29/11/2026:** JDK 24 giới thiệu **JEP 404 — Generational Shenandoah (Experimental)**, nên ở bản này phải bật `-XX:+UnlockExperimentalVMOptions` trước khi chọn `-XX:ShenandoahGCMode=generational`. **JDK 25 chuẩn hóa chế độ sản phẩm của HotSpot theo JEP 521 — Generational Shenandoah**, không còn yêu cầu unlock experimental chỉ để chọn chế độ đó. Trên **JDK 26 và 27**, tài liệu `java` vẫn nêu Shenandoah **mặc định dùng `satb` một thế hệ**; chỉ chạy chế độ phân thế hệ khi **chủ động** chọn `-XX:ShenandoahGCMode=generational`. **JEP 535** đề xuất chuyển mặc định trong **JDK 28 (chưa phát hành tại thời điểm bài viết)**: không lấy mục tiêu của JDK tương lai làm hành vi thực tế của JDK 27.

Các lựa chọn GC là tính năng JVM runtime, **không phải preview của ngôn ngữ Java**, không dùng `--enable-preview`. Khả năng hỗ trợ Shenandoah tùy JDK build/vendor/platform. JDK 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường; dự án triển khai mới cần chọn JDK còn được hỗ trợ, kiểm tra collector của **chính runtime** và đo với tải thật.

Bài này thuộc chương **Generational Shenandoah** của module `JAVA_VERSION_JAVA24`. Những API như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử có thể làm thay đổi mô hình cấp phát của chương trình, nhưng **không tự bật Generational Shenandoah**. Chọn collector dựa trên allocation pattern, heap, throughput và tail latency đo được, không dựa vào việc ứng dụng có dùng một API Java 24 cụ thể hay không.

## 2. Giả thuyết “phần lớn đối tượng sống ngắn” nghĩa là gì?

Một ứng dụng thường tạo đối tượng tạm:

- String builders, mảng bytes, record hoặc DTO trung gian cho **một HTTP request**.
- Đối tượng tạm trong pipeline xử lý dữ liệu, parse/serialize JSON, batch processing.
- Node của cấu trúc dữ liệu chỉ tồn tại trong một thao tác nghiệp vụ.
- Nhiều buffers nhỏ phục vụ một lần đọc/ghi.

Ngược lại, một số đối tượng phải tồn tại lâu: cache, bảng định tuyến, bean singleton, hàng đợi, state machine, hoặc metadata được giữ tới khi ứng dụng dừng.

**Weak generational hypothesis** quan sát rằng, trong **nhiều workload**, tỷ lệ lớn đối tượng **chết khi còn trẻ**; nhóm nhỏ sống sót có xu hướng tiếp tục tồn tại thêm một thời gian. Đây là quan sát thống kê thường hữu ích cho GC, **không phải định luật** áp dụng cho tất cả chương trình.

```text
Tạo mới nhiều đối tượng:
   request A: DTO, StringBuilder, byte[] ---> hết request ---> trở thành rác
   request B: DTO, StringBuilder, byte[] ---> hết request ---> trở thành rác
   request C: DTO, StringBuilder, byte[] ---> hết request ---> trở thành rác

Dữ liệu có thể sống lâu:
   cache, configuration, shared index ------> còn được truy cập trong nhiều phút/giờ

                         (vòng đời, không phải thứ tự địa chỉ bộ nhớ)
thời gian  ----------------------------------------------------------->
nhiều đối tượng:     [sống ngắn]
một số đối tượng:    [------------------------ sống lâu ----------------]
```

Điều quyết định thời điểm GC có thể thu hồi **không phải tên biến, `new` hay method trả về**, mà là **reachability**: còn hay không còn đường tham chiếu hợp lệ từ GC roots. Một đối tượng có thể thoát khỏi method nhưng vẫn được giữ qua static field, lambda, queue hoặc cache. Một đối tượng không còn được tham chiếu có thể chưa được GC thu hồi ngay; thời gian thu hồi do collector và áp lực bộ nhớ quyết định.

### Ví dụ trực giác

Giả sử một đợt xử lý cấp phát một triệu đối tượng:

- 990.000 đối tượng chỉ dùng trong một request rồi trở thành rác.
- 10.000 đối tượng được giữ lại trong cache hoặc cấu trúc state lâu hơn.

Đây là **ví dụ minh họa**, không phải số liệu tỷ lệ mặc định của Java. Nếu cố quét toàn bộ heap như một khối mỗi lần cần lấy lại dung lượng, GC có thể tốn công xem xét cả rất nhiều đối tượng sống lâu không thay đổi. Phân thế hệ tận dụng **chênh lệch tỷ lệ sống** bằng cách thu gom nơi rác mới phát sinh nhiều nhất.

**Số lượng đối tượng và số byte là hai cách nhìn khác nhau.** Một triệu đối tượng nhỏ có thể chiếm ít byte hơn một vài mảng lớn. Thuật toán GC phải quản lý cả số lượng, kích thước, tốc độ cấp phát, tỷ lệ sống sót và chi phí ghi tham chiếu.

## 3. Young, old, survival và promotion

Với **Generational Shenandoah**, heap được tổ chức logic thành hai thế hệ:

| Young generation | Old generation |
|---|---|
| Chứa phần lớn các đối tượng mới được cấp phát | Chứa các đối tượng đã sống qua quá trình thu gom/thăng thế hệ |
| Nhiều đối tượng chết nhanh, nên thường có nhiều dung lượng rác có thể lấy lại | Tỷ lệ sống thường cao hơn; thu gom có thể cần công việc marking phức tạp hơn |
| Thu gom young thường xuyên để giải phóng các allocations tạm | Thu gom old theo nhu cầu và áp lực dung lượng |
| Đối tượng sống sót có thể ở lại young hoặc được **promote** sang old | Một khi nằm ở old, thường được quản lý bằng các hoạt động GC dành cho old/mixed/global |

Sơ đồ khái niệm:

```text
                 Cấp phát (allocation)
                          |
                          v
                +------------------+
                |  YOUNG           |
                |  mới, sống ngắn   |
                +------------------+
                       |      |
          không còn     |      | vẫn sống sau GC,
          tham chiếu    |      | đủ điều kiện promote
                       v      v
                   THU HỒI   +------------------+
                             |  OLD             |
                             |  sống lâu hơn     |
                             +------------------+
                                     |
                           khi không còn reachable
                                     |
                                     v
                           old/mixed/global GC
```

Một điều cần tránh: **không đồng nhất Shenandoah phân thế hệ với bố cục `Eden + S0 + S1` cố định mà sách cũ thường dùng để mô tả Serial/Parallel/G1**. Generational Shenandoah làm việc với các **heap regions**, có cơ chế động phân chia dung lượng giữa thế hệ trẻ và già, sử dụng marking/evacuation đồng thời và các cách promotion phù hợp với thiết kế riêng. Mô hình Eden/survivor là trực giác hữu ích về tuổi đối tượng, không phải sơ đồ triển khai chính xác của mọi collector.

### Promotion không chỉ phụ thuộc thời gian đồng hồ

“Già” trong GC không đơn thuần có nghĩa đã tồn tại 10 giây hay 5 phút. Độ tuổi thường dựa trên **các lần sống sót qua quá trình GC**, chính sách của collector và tình trạng heap. Đối tượng có thể được copy/promote hoặc cả region được xử lý theo chính sách của Shenandoah; chương trình không được dựa vào một tuổi hoặc ngưỡng promotion cố định để đảm bảo ngữ nghĩa.

Ví dụ: nếu một request giữ buffer 3 giây nhưng trong 3 giây ấy không xảy ra young GC, GC chưa chắc đã xem buffer như một đối tượng đã sống qua nhiều lần thu gom. Ngược lại, khi allocation rate rất cao, một đối tượng sống vài trăm mili giây có thể đi qua nhiều chu kỳ GC.

## 4. Tại sao phân thế hệ giảm tổng công việc thu gom?

**Shenandoah truyền thống (`satb` một thế hệ)** được thiết kế để làm nhiều công việc mark/evacuate/update concurrently, nhằm giữ pause time thấp. Nhưng nếu cứ phải xử lý một phạm vi heap rộng khi phần lớn rác chỉ nằm ở các đối tượng trẻ, collector có thể tốn CPU/băng thông bộ nhớ hơn mức cần thiết.

**Generational Shenandoah** bổ sung sự khác biệt giữa young và old:

1. **Young collection** tập trung thu hồi đối tượng mới chết, thay vì thường xuyên đánh dấu lại toàn bộ old generation.
2. **Old generation** được thu gom riêng phù hợp với tốc độ lấp đầy và tỷ lệ sống của các đối tượng lâu đời.
3. **Mixed collection** có thể xử lý vùng young cùng các **old regions** đã xác định có lợi để thu hồi, sau khi quá trình đánh dấu old xác định ứng viên.
4. **Global collection** vẫn có thể cần khi điều kiện/áp lực heap yêu cầu đánh giá rộng hơn.
5. Bộ điều khiển **adaptive** điều chỉnh cân bằng giữa hai thế hệ dựa trên đặc điểm allocation/survival và bộ nhớ còn khả dụng.

Đây là cách giảm **chi phí GC trên mỗi byte rác thu được** trong các workload phù hợp. Nó **không làm giảm số byte ứng dụng phải cấp phát** và **không biến mọi lần GC thành miễn phí**. GC phân thế hệ còn thêm chi phí quản lý thế hệ và theo dõi tham chiếu chéo.

### So sánh khái niệm

| Đặc điểm | Shenandoah `satb` một thế hệ | Generational Shenandoah |
|---|---|---|
| Phân young/old | Không | Có |
| Young collection tập trung phần lớn rác mới | Không theo một thế hệ riêng | Có |
| Old marking / thu hồi riêng | Không theo old generation | Có |
| Remembered set giữa old và young | Không cần với mục đích giới hạn young roots như collector phân thế hệ | **Cần** để bảo toàn tính đúng khi chỉ quét young |
| Chính sách thu gom | Concurrent GC, heuristics của mode | Concurrent GC **kèm cân bằng thế hệ**, `adaptive` |
| Dự kiến phù hợp | Workload muốn pause thấp, profile cần đo | Nhiều allocation ngắn hạn, old live set lớn, cần giảm công GC |
| Kết luận hiệu năng | Không thể khẳng định tốt/xấu chung | **Không bảo đảm luôn nhanh hơn**; phải đo throughput/latency/RSS/CPU |

Trong cả hai mode, Shenandoah vẫn ưu tiên **pause thấp** bằng concurrent work. Tuy nhiên, GC hoạt động cùng ứng dụng nên **cạnh tranh CPU và băng thông bộ nhớ**; khi GC không kịp tốc độ cấp phát, có thể xảy ra những tình huống degenerated/full GC tốn pause hơn. Tính “concurrent” **không phải cam kết mọi pause luôn bằng 0**.

## 5. Bài toán quan trọng: tham chiếu từ old sang young

Giả sử một đối tượng `Cache` đã nằm ở old generation, nhưng trường của nó trỏ tới một `RequestState` mới nằm ở young:

```text
GC roots
   |
   v
OLD: Cache  ----------------------->  YOUNG: RequestState
         reference                           ^ vẫn sống vì old trỏ tới
```

Nếu young GC **chỉ quét các đối tượng young** mà không biết có tham chiếu từ old, nó có thể nhầm `RequestState` là rác, dẫn tới hành vi sai. Vì vậy, collector phân thế hệ phải có cách nhớ và xử lý **old-to-young references**.

**Remembered set / card table** là cơ chế để theo dõi các vùng bộ nhớ old có thể chứa tham chiếu tới young:

- Khi ứng dụng sửa một reference field, **write barrier** của JVM có thể ghi nhận vùng chứa thao tác.
- Thông tin được tổ chức thành **cards/remembered sets**, giúp young collector tìm các reference quan trọng mà không phải quét mọi đối tượng old ở mỗi young cycle.
- Khi thu gom young, GC phối hợp roots thông thường với thông tin tham chiếu old → young để xác định đối tượng trẻ vẫn reachable.
- Khi region hoặc tham chiếu thay đổi sau marking/evacuation, các cơ chế barrier/update phù hợp giữ heap nhất quán.

**Nhớ điểm đánh đổi:** giảm chi phí quét old thường xuyên đồng nghĩa có thêm **write barrier, cập nhật card table, quét remembered set và metadata**. Một workload liên tục thay đổi graph tham chiếu giữa old và young có thể phải trả chi phí đáng kể; lợi ích generational không phải hiển nhiên.

### Ví dụ minh họa tham chiếu chéo

```java
final class Holder {
    Object current;
}

Holder holder = new Holder();    // giả sử đã tồn tại lâu và ở old

// Lặp qua nhiều request:
holder.current = new byte[1024]; // đối tượng mới có thể ở young
```

Đây là **đoạn minh họa trong method**, không thể ép Java source quyết định đối tượng nằm ở thế hệ nào. Nếu `holder` thực tế ở old, `current` là reference old → young và GC **phải biết** reference ấy. Thay thế `holder.current` bằng mảng mới có thể khiến mảng trước trở thành rác, nếu không còn đường tham chiếu khác.

## 6. Thu gom young, old, mixed và global

Trong Generational Shenandoah, hãy phân biệt loại công việc GC thay vì gom hết thành “một lần Full GC”:

| Thuật ngữ | Ý nghĩa | Điều nên tìm trong log |
|---|---|---|
| **Young GC** | Ưu tiên vùng young; lấy lại nhiều rác ngắn hạn, xử lý promotion | Tần suất young cycles, số byte được thu hồi, lượng promote, duration |
| **Old marking** | Đánh dấu sống/chết ở old để tìm ứng viên có thể thu hồi | Thời gian concurrent old work, CPU và áp lực old |
| **Mixed collection** | Thu gom young cùng một số old regions đã chuẩn bị | Tỷ lệ old reclaim, mức CPU/concurrent work, số region |
| **Global collection** | Xét phạm vi rộng hơn khi nhu cầu heap/collector đòi hỏi | Sự kiện toàn heap, áp lực memory, latency |
| **Degenerated/Full GC** | Đường xử lý khẩn cấp khi concurrent work không theo kịp hoặc xảy ra các tình huống đặc biệt | Các pause bất thường, allocation failure, áp lực heap, khả năng cần tăng headroom |

Việc “old marking” và “old evacuation” có thể không diễn ra như một chuỗi độc lập hoàn toàn khỏi young GC; các hoạt động có thể phối hợp/đan xen. Các chi tiết pha, tên log và chính sách vùng có thể thay đổi qua JDK, vì vậy **đọc log thực tế của bản JDK** thay vì dựa vào một sơ đồ bất biến.

### Dung lượng young và old không phải số cố định do lập trình viên áp đặt

Trong mode generational hiện hành, **`ShenandoahGCHeuristics=adaptive` là lựa chọn được hỗ trợ**. Collector có thể tự điều chỉnh phân bổ thế hệ và thời điểm thu gom để cân bằng:

- Tốc độ cấp phát (*allocation rate*) và tỷ lệ sống sót (*survival rate*).
- Dung lượng old hiện dùng, lượng nhớ cần dành cho promotion.
- Lượng không gian dự trữ cho các bước copy/evacuation và mixed collections.
- Thời gian/CPU để hoàn thành GC song song với ứng dụng.
- Giới hạn `-Xmx` và áp lực memory thực tế.

Do đó, đừng tự áp dụng một “tỷ lệ young phải luôn đúng 1/3 heap” vào Generational Shenandoah. Đặt kích thước thế hệ thủ công theo hướng dẫn của G1/Serial có thể không phù hợp với implementation và các tùy chọn được hỗ trợ.

## 7. Cấu hình đúng qua các phiên bản JDK

### 7.1. Trên JDK 24 — **experimental**

Theo **JEP 404**, khi bản JDK **có** Shenandoah:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc* \
     -jar app.jar
```

Trong Windows PowerShell/CMD, nhập một dòng:

```text
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms256m -Xmx256m -Xlog:gc* -jar app.jar
```

**JDK 24 chỉ dùng ở đây như phiên bản bài học cần khảo sát**, không khuyến nghị tiếp tục triển khai một JDK non-LTS đã qua giai đoạn cập nhật thông thường cho hệ thống mới. `-XX:+UnlockExperimentalVMOptions` dành cho **tùy chọn VM thử nghiệm của JDK 24**, không phải `--enable-preview` và không phải tên riêng của GC.

### 7.2. Trên JDK 25–27 — **product mode, opt-in**

JEP 521 chuyển Generational Shenandoah từ experimental thành một mode product ở JDK 25. Trên bản JDK có Shenandoah:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc* \
     -jar app.jar
```

**Không cần `-XX:+UnlockExperimentalVMOptions`** cho mode generational trong JDK 25+. Đồng thời **không được hiểu JDK 25+ đã chọn generational làm mặc định khi chỉ bật Shenandoah**.

Cụ thể trên JDK 27:

```bash
# Shenandoah nhưng dùng mặc định SATB một thế hệ:
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version

# Shenandoah phân thế hệ (opt-in):
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info -version
```

Tài liệu launcher JDK 27 ghi `ShenandoahGCMode=satb` là **default**; vì vậy `-XX:+UseShenandoahGC` **chưa đủ để bật generational**. Khi chạy mode phân thế hệ, chỉ `adaptive` là `ShenandoahGCHeuristics` được hỗ trợ; đừng lấy các heuristics `static`/`compact` của Shenandoah một thế hệ rồi tự áp vào generational.

**JEP 535** nhắm chuyển Shenandoah mặc định thành generational ở **JDK 28** và deprecate SATB. Đến ngày bài viết, JDK 28 **chưa phải release ổn định**, vì thế bài học không áp dụng hành vi tương lai này cho JDK 24–27; khi nâng cấp sau này, cần kiểm tra lại mặc định từ chính runtime.

### 7.3. Kiểm tra bản JDK/vendor có hỗ trợ Shenandoah

Không phải mọi bản JDK đều đóng gói Shenandoah. Xác minh:

```bash
java --version
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
```

Nếu JVM báo **“Option -XX:+UseShenandoahGC not supported”** hoặc lỗi khởi tạo tương tự, đây là vấn đề **capability của bản JDK**, không phải mã nguồn Java sai. Chọn bản OpenJDK distribution/OS/architecture có collector hoặc dùng GC khác. Trên JDK 24, cần thêm `-XX:+UnlockExperimentalVMOptions` khi chọn chế độ generational để tránh lỗi tùy chọn experimental.

Xem các flags hiệu lực:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal -version
```

Trên JDK 25+ dùng flags trên; lọc `ShenandoahGCMode`, `UseShenandoahGC`, `ShenandoahGCHeuristics`. Trên JDK 24 thêm `-XX:+UnlockExperimentalVMOptions` vào đầu lệnh. Dùng PowerShell `Select-String` hoặc POSIX `grep` tùy hệ điều hành khi cần lọc output. **Không kết luận chỉ từ command line**: xem startup GC log để xác nhận JVM đã bật đúng mode.

## 8. Thực hành: đối tượng ngắn hạn và đối tượng sống lâu

### 8.1. Chương trình mô phỏng có thể chạy được

Tạo `ObjectLifetimeDemo.java`:

```java
import java.util.Arrays;

public class ObjectLifetimeDemo {
    // Các đối tượng còn reachable suốt vòng đời bài thử:
    private static final byte[][] LONG_LIVED = new byte[256][];

    // Giữ các đối tượng ngắn hạn vừa được cấp phát.
    // Các slot bị ghi đè, nên phần lớn object cũ sẽ thành rác.
    private static final Object[] RECENT = new Object[64];

    public static void main(String[] args) throws Exception {
        for (int i = 0; i < LONG_LIVED.length; i++) {
            LONG_LIVED[i] = new byte[16 * 1024]; // 4 MiB retained
        }

        long start = System.nanoTime();

        for (int i = 0; i < 250_000; i++) {
            // ~488 MiB payload được cấp phát dần; chỉ 64 mảng gần nhất còn tham chiếu.
            RECENT[i % RECENT.length] = new byte[2048];

            // Thỉnh thoảng giữ thêm một mảng mới trong tập sống lâu.
            // Giả lập cache có cập nhật và tạo các ref từ vùng sống lâu.
            if (i > 0 && i % 10_000 == 0) {
                LONG_LIVED[(i / 10_000) % LONG_LIVED.length] =
                        new byte[16 * 1024];
                Thread.sleep(2);
            }
        }

        long elapsedMs = (System.nanoTime() - start) / 1_000_000;
        long checksum = 0;
        for (byte[] a : LONG_LIVED) {
            if (a != null) checksum += a.length;
        }
        System.out.println("retained bytes=" + checksum);
        System.out.println("elapsed ms=" + elapsedMs);
        System.out.println("last recent array=" + RECENT[0].getClass().getName());
    }
}
```

**Vì sao ví dụ này có ý nghĩa?**

- `LONG_LIVED` giữ nhiều mảng reachable trong suốt bài thử, tạo một **long-lived live set** đủ rõ.
- `RECENT` chỉ giữ 64 mảng gần nhất. Sau khi bị thay thế, hầu hết mảng trước đó **không còn tham chiếu từ chương trình**, nên có thể được GC thu hồi.
- Việc gán mảng mới vào một mảng tĩnh giúp object không bị giả định là thuần “phép tính tạm” để benchmark; tuy nhiên đây vẫn là **mô phỏng**, JIT/GC còn có nhiều tối ưu tùy phiên bản.
- `Thread.sleep(2)` định kỳ không làm đối tượng “già” theo một ngưỡng thời gian cụ thể; nó chỉ cho GC thêm cơ hội chạy đồng thời.
- Chương trình không có `System.gc()`, tránh làm nhiễu thí nghiệm bằng yêu cầu GC cưỡng bức.

**Không suy ra tỷ lệ sống thực từ code mà không đo**. Một mảng `LONG_LIVED` không đương nhiên đã ở old ngay khi gán; việc promote còn tùy lần thu gom và chính sách JVM. Không dựa vào địa chỉ vùng nhớ hoặc số lần lặp để khẳng định một object nhất định đã chuyển thế hệ.

### 8.2. Chạy đối chiếu trên JDK 24

Biên dịch bằng JDK 24:

```bash
java --version
javac --version
javac ObjectLifetimeDemo.java
```

**Mode SATB một thế hệ:**

```bash
java -XX:+UseShenandoahGC \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

**Mode generational thử nghiệm:**

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen24.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

Những lệnh trên dùng **POSIX shell** và bản JDK 24 **có Shenandoah**. Trên PowerShell, viết mỗi câu lệnh thành một dòng, không dùng dấu `\` để nối dòng. Nếu máy không hỗ trợ Shenandoah, thí nghiệm này **không khả dụng với bản JDK đó**, và không nên thay GC flags ngẫu nhiên để làm lỗi biến mất.

### 8.3. Trên JDK 25–27

Biên dịch `ObjectLifetimeDemo.java` bằng đúng JDK mục tiêu. Cùng chương trình Java (không dùng API preview) có thể được chạy:

```bash
# SATB một thế hệ:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     ObjectLifetimeDemo

# Generational product mode:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

Ở đây **không cần `-XX:+UnlockExperimentalVMOptions`** cho Generational Shenandoah trong JDK 25+. Nếu dùng JDK 27, tùy chọn explicit `ShenandoahGCMode=satb` giúp so sánh rõ với generational mà không phụ thuộc hành vi mặc định.

Thử benchmark nghiêm túc cần chạy nhiều lần, warm-up, thứ tự chạy cân bằng, workload đại diện (không chỉ demo này) và nhiều kích thước heap. **Không đưa ra trước số lượng GC, thời lượng pause hay độ nhanh hơn**: chúng thay đổi theo máy, phiên bản JDK, CPU, heap và tối ưu JIT.

## 9. Đọc GC log: chứng minh cơ chế đang chạy

### 9.1. Xem mode và dạng GC

Trong file `shen-gen.log`, kiểm tra các dòng startup liên quan đến:

- **Collector:** `Using Shenandoah` hoặc thông tin tương đương.
- **Mode:** `Generational` hoặc thông tin startup liên quan.
- **GC cycles:** hoạt động có tên Young/Old/Mixed/Global tùy bản JDK và mức log.
- **Các pha concurrent:** marking, evacuation, update references.
- **Fallback:** Degenerated GC, Full GC, allocation failure hoặc các cảnh báo áp lực bộ nhớ.

`-Xlog:gc*=info` có thể tạo nhiều dòng; nếu cần ngữ cảnh chi tiết và log của version hỗ trợ, thử tăng verbosity theo mục tiêu:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*=debug:file=shen-gen-debug.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

**Lệnh debug minh họa dành cho JDK 25+**; JDK 24 thêm flag unlock experimental. `-Xlog` là hệ thống Unified Logging, không cần một thư viện Java hoặc bật preview. Khối lượng log có thể lớn và ảnh hưởng đến performance, nên dùng cấu hình debug ở môi trường chẩn đoán.

### 9.2. Những gì phải đo

| Chỉ số | Tại sao quan trọng |
|---|---|
| **Allocation rate** (MB/s) | Biết workload có tạo rác nhanh không; không chỉ đếm số object |
| **Young survival/promotion** | Phần lớn allocations có chết sớm không; promotion có tạo áp lực old không |
| **Old live set** | Có nhiều dữ liệu sống lâu khiến một thế hệ phải xử lý lại thường xuyên không |
| **GC CPU time / số core dùng** | Collector chạy concurrent nhưng vẫn dùng CPU/bandwidth của ứng dụng |
| **Pause time p50/p95/p99/max** | Kiểm tra latency mục tiêu, không chỉ average |
| **Throughput & request p99** | Tối ưu GC có thực sự cải thiện SLA của ứng dụng không |
| **Heap occupancy, RSS, memory headroom** | Không tăng memory quá mức hoặc gần allocation failure |
| **Degenerated/Full GC** | Phát hiện collector không theo kịp application allocation rate |
| **Old→Young writes / remembered-set overhead** | Giải thích chi phí khi ứng dụng cập nhật nhiều tham chiếu chéo thế hệ |

Đừng tính throughput của một vòng lặp nhỏ rồi quy luôn cho performance hệ thống. Ví dụ đây chỉ giúp **nhìn thấy hiện tượng**, còn quyết định production nên dựa trên tải HTTP/queue/batch thật, cùng `-Xmx`, CPU, instance type, dependencies và JDK.

### 9.3. JFR bổ sung góc nhìn so với GC log

Java Flight Recorder (JFR) hỗ trợ ghi các sự kiện GC, pauses, allocation và CPU trong khi ứng dụng chạy. Ví dụ trên JDK có JFR:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     ObjectLifetimeDemo
```

Đối với **JDK 24**, thêm `-XX:+UnlockExperimentalVMOptions`. Sau khi hoàn tất:

```bash
jfr summary shenandoah.jfr
jfr print --events jdk.GarbageCollection shenandoah.jfr
```

Tên event và mức độ chi tiết phụ thuộc JDK, profile và recording configuration. Nếu không thấy một event cụ thể, kiểm tra metadata JFR và cấu hình recording trước khi cho rằng GC không diễn ra. JFR và GC logs có thể chứa thông tin nội bộ ứng dụng, cần xử lý theo chính sách quan sát/bảo mật của tổ chức.

## 10. Khi nào giả thuyết thế hệ không mang lại lợi ích lớn?

Không phải workload nào cũng đầy rác trẻ. Một số trường hợp cần thận trọng:

| Workload | Vì sao lợi ích phân thế hệ có thể giảm |
|---|---|
| **Cache lớn, ít thay đổi** | Lượng object sống lâu áp đảo; nếu allocation rate thấp, young collections tiết kiệm ít |
| **Streaming giữ nhiều buffers lâu** | Đối tượng tưởng tạm nhưng bị queue/backpressure giữ qua nhiều GC, dễ promote |
| **Nhiều objects rất lớn/humongous** | Chi phí quản lý vùng/copy khác đồ thị đối tượng nhỏ thông thường |
| **Old ↔ young references thay đổi liên tục** | Remembered-set/write-barrier overhead có thể đáng kể |
| **Heap quá nhỏ so với live set** | GC concurrent không đủ headroom, dẫn tới degenerated/full collections |
| **Workload CPU-bound ít cấp phát** | GC không phải nút thắt; khác biệt collector thường rất nhỏ |
| **Ứng dụng có memory leak thực** | Phân thế hệ **không sửa leak**; reachable objects tiếp tục được giữ trong heap |

### Nguyên tắc lựa chọn GC

- **G1** là collector mặc định ở nhiều bản HotSpot, cân bằng throughput và latency; có generational collection.
- **Generational ZGC** là lựa chọn khác cho mục tiêu độ trễ thấp trên JDK hỗ trợ; không đánh đồng cờ và kiến trúc với Shenandoah.
- **Shenandoah `satb`** giữ mode một thế hệ để có baseline đối chiếu, nhưng có thể tốn thêm GC work trong ứng dụng nhiều đối tượng trẻ.
- **Generational Shenandoah** thích hợp để thử trên workload có nhiều allocation ngắn hạn, cần pause thấp, quan tâm throughput/heap footprint và có JDK vendor hỗ trợ collector.

**Không có collector “tốt nhất cho mọi ứng dụng”**. Cần so sánh cùng workload, heap, CPU, JDK và mục tiêu SLA. Nếu yêu cầu security updates lâu dài, chọn JDK đang được hỗ trợ, không giữ Java 24 chỉ vì có mode experimental.

## 11. Trách nhiệm kiểm thử và nâng cấp

### Một quy trình thử nghiệm có thể lặp lại

1. Chọn **JDK cụ thể** (vendor, full version/build, OS/architecture) có Shenandoah; lưu `java --version`.
2. Chạy **baseline** bằng collector hiện tại của production, sau đó Shenandoah `satb` và Generational Shenandoah khi khả dụng. Cố định `-Xms`/`-Xmx`, CPU và dữ liệu.
3. Thu **GC logs** (ít nhất mode, cycle, pause), JFR (nếu cần), allocation rate, throughput, request latency và RSS.
4. Chạy đủ warm-up để JIT và heap đạt trạng thái gần steady state; gồm cả giai đoạn startup/load spike mà nghiệp vụ quan tâm.
5. Phân tích các object sống lâu, sự kiện promotion, remembered-set overhead, GC CPU, degenerated/full GC.
6. Chỉ điều chỉnh các GC options có tài liệu **đúng version**; mode generational hiện chỉ hỗ trợ **heuristics `adaptive`**, không sao chép tuning cũ từ mode `satb`.
7. Lặp nhiều lần, so sánh các phân vị thay vì một lần đo và chỉ triển khai canary nếu đạt tiêu chí rõ ràng.
8. Khi nâng JDK/collector, **kiểm tra mặc định và flags lại**; giữ khả năng rollback cấu hình nếu xuất hiện hồi quy throughput/latency.

### Vì sao cần kiểm tra lại cả default?

Các thay đổi qua releases là ví dụ điển hình:

| Phiên bản | Trạng thái Generational Shenandoah | Cách bật |
|---|---|---|
| **JDK 24** | **Experimental, JEP 404** | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 25** | **Product mode, JEP 521** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 26** | Product mode, **không phải mặc định** của Shenandoah | Explicit `generational` |
| **JDK 27** | Product mode, **Shenandoah mặc định vẫn `satb`** | Explicit `generational` |
| **JDK 28 (tương lai)** | **JEP 535 nhắm chuyển mặc định**; chưa xem là hành vi release ổn định | Khi đến lúc nâng cấp, kiểm tra release notes và startup log thực tế |

Điều này là lý do `SPECIAL_NOTE` của module yêu cầu kiến thức vẫn còn áp dụng: hướng dẫn từ JDK 24 nhấn mạnh experimental là **đúng cho JDK 24**, nhưng **không còn đúng cho JDK 25+**; và thông tin JDK 28 chưa được phép áp dụng như mặc định đã có trên JDK 27.

## 12. Những nhầm lẫn phổ biến

| Nhận định / vấn đề | Cách hiểu đúng |
|---|---|
| “Mọi đối tượng Java đều sống ngắn.” | Đây là giả thuyết thống kê của nhiều workload; cache, object graph và buffers có thể sống rất lâu. |
| “Young GC không cần nhìn old, nên có thể bỏ mọi tham chiếu old→young.” | **Sai**; remembered set/card table/barriers giúp bảo toàn tính đúng của các object trẻ reachable từ old. |
| “Young = Eden và hai Survivor spaces cố định như sách cũ.” | Shenandoah dùng heap regions và chính sách generational riêng; không áp đặt sơ đồ G1/Serial cho collector này. |
| “Cứ giữ đối tượng 1 giây là nó tự promote.” | Promotion không phụ thuộc duy nhất thời gian đồng hồ; liên quan số chu kỳ GC và chính sách. |
| “Generational nghĩa là không phải Full GC.” | **Sai**; có thể xảy ra degenerated/full GC khi thiếu headroom hoặc collector không theo kịp. |
| “Shenandoah luôn phân thế hệ từ Java 24.” | **Sai**; JDK 24 mode là experimental, JDK 25–27 phải chọn `ShenandoahGCMode=generational`. |
| “Từ Java 25 đã mặc định generational.” | **Sai** trong phạm vi JDK 25–27: mặc định `satb` cho Shenandoah theo `java` docs; còn cần chọn collector bằng `UseShenandoahGC`. |
| “JEP 535 đã bật mặc định ở Java 27.” | **Sai**; JEP 535 nhắm JDK 28 tương lai, không áp dụng ngược. |
| “Chọn generational là cần `--enable-preview`.” | **Sai**; Java 24 dùng experimental **VM flag**, Java 25+ là mode product. |
| “Ứng dụng có throughput tăng thì pause chắc cũng giảm.” | Không suy ra trực tiếp; cần đo các phân vị pause, request p99, CPU, memory đồng thời. |
| “Memory leak sẽ được giải quyết nhờ chia young và old.” | Reachable objects vẫn không được thu hồi; cần sửa logic giữ tham chiếu và sizing. |
| “Có GC concurrent nên không cần memory headroom.” | GC phải có chỗ để evacuation, promotion và chịu allocation spikes; thiếu headroom có thể dẫn tới fallback/pause lớn. |

## 13. Bài tập và checklist

### Bài tập

1. Với 100.000 DTO sống 50 ms và 2.000 cache entries sống vài giờ, giải thích vì sao phân thế hệ có thể giảm GC work. Cần đo thêm thông số nào trước khi kết luận?
2. Vẽ object graph `root → old Cache → young Payload`. Vì sao young collector cần remembered set?
3. Trong một ứng dụng streaming, buffer tồn tại 3 giây nhưng GC chạy mỗi 50 ms: vì sao buffer có thể được promote dù thời gian “3 giây” nghe có vẻ ngắn?
4. Dùng `ObjectLifetimeDemo` với heap 256 MiB, chạy mode `satb` và generational bằng **một JDK 25+ có Shenandoah**. Thu log và đếm young/old/mixed cycles; đừng đoán số lần thu gom trước khi chạy.
5. Thử cùng workload với tỷ lệ dữ liệu sống lâu tăng lên; dự đoán thay đổi old occupancy, số promotion và áp lực GC.
6. Trên JDK 24, giải thích vai trò của `-XX:+UnlockExperimentalVMOptions`. Vì sao trên JDK 25+ không cần cờ này cho generational mode?
7. Trên JDK 27, chạy riêng `-XX:+UseShenandoahGC` và thêm `-XX:ShenandoahGCMode=generational`. Đối chiếu log mode; tại sao **không nên tin vào một bài viết tuyên bố đã mặc định generational ở JDK 27**?
8. Thiết kế test production nhỏ: cố định JDK/CPU/heap, đo allocation rate, GC CPU, pause p99, throughput, RSS, số Full GC và latency ứng dụng. Lập tiêu chí rollout/rollback.

### Checklist hoàn thành

- [ ] Hiểu giả thuyết phần lớn đối tượng chết khi còn trẻ, nhưng đây không phải quy luật cho mọi workload.
- [ ] Phân biệt young, old, survival, promotion, remembered sets và cross-generation references.
- [ ] Giải thích tại sao thu gom young có thể ít tốn chi phí hơn xử lý mọi old objects mỗi lần.
- [ ] Nhận biết Generational Shenandoah dùng **concurrent GC** và **heap regions**, không phải mô hình Eden/survivor cố định.
- [ ] Phân biệt young, old/mixed/global và degenerated/full GC.
- [ ] Biết **Java 24 = JEP 404 experimental**, **Java 25+ = JEP 521 product**.
- [ ] Biết **Java 27 Shenandoah mặc định vẫn `satb`**, phải opt-in `generational`.
- [ ] Không nhầm VM experimental flags với language preview flags.
- [ ] Thu được GC log và biết kết hợp JFR; đánh giá allocation/promotion, pause và CPU.
- [ ] Không đưa ra kết luận hiệu năng chung khi chưa kiểm thử với workload thật.
- [ ] Chọn JDK còn được hỗ trợ và kiểm tra collector thực tế theo vendor/platform.

## Tài liệu tham khảo chính thức và hiện hành

1. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) — thiết kế và trạng thái thử nghiệm JDK 24, mục tiêu giảm GC overhead và cải thiện throughput/heap utilization.
2. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — chuyển chế độ phân thế hệ sang trạng thái product JDK 25.
3. [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — xác nhận JEP 404 của Java 24.
4. [Inside Java — What's New in Java 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) — xác nhận JEP 521 và cờ sử dụng của JDK 25.
5. [Red Hat — OpenJDK 25 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features) — so sánh cờ experimental Java 24 và product Java 25.
6. [Oracle JDK 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseShenandoahGC`, `ShenandoahGCMode=satb|generational`, `ShenandoahGCHeuristics=adaptive` và mặc định.
7. [Oracle JDK 26 — `java` launcher](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — xác nhận mode generational và mặc định `satb` trên JDK 26.
8. [Oracle Java 24 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html) — các khái niệm young/old, allocation và generational hypothesis nói chung.
9. [OpenJDK — JEP 535: Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535) — kế hoạch JDK 28 **trong tương lai**, không phải mặc định của JDK 27.
10. [Oracle Java 27 — GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/) — cơ sở so sánh collector và tuning theo JDK hiện hành.
