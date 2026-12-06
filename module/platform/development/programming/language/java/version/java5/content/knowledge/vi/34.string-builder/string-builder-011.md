# Phạm vi sử dụng trong một luồng và rủi ro chia sẻ

`StringBuilder` được thiết kế cho thao tác tích lũy và chỉnh sửa văn bản hiệu quả trong một luồng xử lý. Các method như `append()`, `insert()`, `delete()` và `toString()` không tự đồng bộ hóa để nhiều thread cùng truy cập an toàn. Nếu một thread sửa builder trong khi thread khác đọc hoặc sửa cùng object mà không có cơ chế phối hợp, chương trình có thể gặp data race, kết quả không nhất quán và lỗi khó tái hiện.

Thiết kế phù hợp thường là **mỗi task sở hữu builder riêng**, hoàn tất nội dung rồi chuyển một `String` bất biến qua ranh giới thread. Chỉ dùng builder dùng chung khi có nhu cầu thực sự và mọi thao tác đọc/ghi liên quan đều được bảo vệ bởi cùng một cơ chế đồng bộ. Cần phân biệt safe publication của tham chiếu với an toàn của các lần sửa nội dung sau đó.

Bài thuộc chương **StringBuilder** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 vẫn còn áp dụng trong Java hiện đại; bài tập trung vào thread confinement, Java Memory Model, executor, queue và cách quản lý vùng đệm trong ứng dụng nhiều luồng.

## 1. StringBuilder không thread-safe

`StringBuilder` là mutable object và không đồng bộ hóa các thao tác của nó. Nếu nhiều thread cùng gọi method trên cùng instance mà không có phối hợp, ứng dụng không có bảo đảm về kết quả.

Ví dụ có race condition:

```java
StringBuilder shared = new StringBuilder();

Thread first = new Thread(() -> shared.append("A"));
Thread second = new Thread(() -> shared.append("B"));

first.start();
second.start();
```

Hai thread cùng sửa một vùng đệm. Không có hợp đồng bảo đảm thứ tự hoặc kết quả cuối cùng cho chương trình này. Không nên dựa vào việc thử vài lần thấy chuỗi đúng để kết luận an toàn.

Ngay cả khi chỉ có một thread ghi và một thread đọc, việc đọc đồng thời với ghi vẫn là chia sẻ không được đồng bộ. Các method đọc như `length()`, `charAt()` và `toString()` cũng cần nằm trong một giao thức an toàn nếu builder đang được sửa ở thread khác.

## 2. Thread confinement là gì?

Thread confinement nghĩa là một mutable object chỉ được một thread sở hữu và thao tác trong một khoảng thời gian xác định. Với `StringBuilder`, đây thường là cách đơn giản nhất:

```java
String buildMessage(String user, int count) {
    StringBuilder builder = new StringBuilder();
    builder.append("user=").append(user);
    builder.append(", count=").append(count);
    return builder.toString();
}
```

Mỗi lần gọi method tạo builder riêng trên stack của luồng thực thi. Nếu method được gọi đồng thời bởi nhiều thread, mỗi lời gọi có instance riêng; các thread không cùng sửa một builder.

Lưu ý: object không tự trở thành thread-confined chỉ vì biến tham chiếu được khai báo local. Nếu builder bị đưa ra ngoài qua field, callback, closure hoặc trả về cho caller, quyền sở hữu có thể bị chia sẻ. Cần kiểm soát nơi tham chiếu thoát khỏi phạm vi tạo ra nó.

## 3. Dùng builder cục bộ trong từng task

Trong executor, tạo builder bên trong task để mỗi lần thực thi có vùng đệm riêng:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

List<Future<String>> futures = new ArrayList<>();
for (int i = 0; i < 10; i++) {
    final int taskId = i;
    futures.add(executor.submit(() -> {
        StringBuilder builder = new StringBuilder();
        builder.append("task=").append(taskId);
        builder.append(", state=done");
        return builder.toString();
    }));
}

for (Future<String> future : futures) {
    System.out.println(future.get());
}

executor.shutdown();
```

Builder chỉ sống trong lúc task xây dựng kết quả. Task trả về `String`; caller không nhận tham chiếu tới mutable builder. `Future.get()` lấy kết quả sau khi task hoàn tất và có memory consistency guarantee giữa hành động trong task với hành động sau lần get tương ứng.

Trong code production, cần quản lý shutdown và xử lý `InterruptedException`/`ExecutionException` theo vòng đời ứng dụng. Ví dụ trên tập trung vào quyền sở hữu builder.

## 4. Chuyển kết quả qua ranh giới thread bằng String

`String` immutable nên phù hợp làm kết quả sau khi hoàn tất việc xây dựng:

```java
StringBuilder builder = new StringBuilder();
builder.append("order=").append(orderId);
builder.append(", status=accepted");

String result = builder.toString();
resultQueue.put(result);
```

Thread nhận lấy `String` từ queue và không thể sửa nội dung chuỗi đó. `BlockingQueue` cung cấp memory consistency guarantee: hành động trước khi đặt phần tử vào queue happens-before hành động sau khi thread khác truy cập hoặc lấy phần tử đó.

Immutable không tự động có nghĩa mọi cách truyền tham chiếu đều an toàn. Cần một cơ chế safe publication như `BlockingQueue`, `Future.get()`, volatile reference, final-field construction đúng cách hoặc lock để thread nhận nhìn thấy object đã được tạo đầy đủ.

## 5. toString() không làm thao tác đọc đồng thời trở nên an toàn

Khi builder không bị thread khác sửa, `toString()` tạo `String` đại diện cho nội dung tại thời điểm gọi. Nhưng nếu một thread đang append trong khi thread khác gọi `toString()`, việc chuyển sang String không tự đồng bộ hóa hai thread.

Không dùng mẫu:

```java
// Thread A
shared.append("more");

// Thread B
String snapshot = shared.toString();
```

nếu không có cơ chế đồng bộ chung. Việc gọi `toString()` không phải thao tác snapshot nguyên tử được bảo đảm đối với một builder đang bị sửa đồng thời.

Nếu cần snapshot của builder dùng chung, hãy lấy snapshot trong cùng critical section với các thao tác sửa:

```java
String snapshot;
synchronized (lock) {
    snapshot = shared.toString();
}
publish(snapshot);
```

Mọi writer phải dùng đúng `lock` đó khi sửa builder. Chỉ khóa phía reader không đủ. Thực hiện publish hoặc callback bên ngoài critical section nếu không cần giữ lock trong lúc đó; tránh giữ lock khi gọi code bên ngoài có thể block hoặc gọi ngược vào lớp sở hữu.

## 6. Safe publication khác với thread safety

Safe publication bảo đảm thread nhận có thể nhìn thấy trạng thái khởi tạo đã được công bố. Nó không biến một mutable object thành thread-safe sau khi công bố.

Ví dụ, ghi tham chiếu builder vào field volatile có thể công bố object đã khởi tạo:

```java
private volatile StringBuilder published;

void createAndPublish() {
    StringBuilder builder = new StringBuilder("ready");
    published = builder;
}
```

Thread khác đọc `published` sẽ có cơ chế nhìn thấy việc công bố theo semantics của volatile. Nhưng nếu thread đó và thread tạo tiếp tục cùng sửa builder sau khi công bố, các thao tác sửa vẫn cần đồng bộ riêng. Volatile trên tham chiếu không làm các method `append()` trở thành atomic hay thread-safe.

Tương tự, đặt builder trong field `final` của một object được khởi tạo đúng cách hỗ trợ an toàn khi công bố trạng thái ban đầu, nhưng không bảo vệ các mutation sau constructor.

## 7. Java Memory Model và data race

Data race xuất hiện khi hai thread truy cập cùng một biến, ít nhất một truy cập là ghi, và các truy cập đó không được sắp thứ tự bởi quan hệ happens-before.

Với một `StringBuilder` dùng chung:

- `append()` và `insert()` ghi vào trạng thái mutable của builder.
- `length()`, `charAt()` hoặc `toString()` đọc trạng thái đó.
- Không có đồng bộ chung thì các truy cập có thể cạnh tranh.

Kết quả không chỉ là hai chuỗi bị nối sai thứ tự. Thread đọc có thể quan sát trạng thái không nhất quán; chương trình không có cơ sở để dựa vào hành vi cụ thể của lần chạy.

Các cơ chế tạo happens-before phổ biến gồm:

| Cơ chế | Quan hệ đồng bộ liên quan |
| --- | --- |
| `synchronized` | Unlock monitor happens-before lần lock tiếp theo trên cùng monitor |
| `Lock` | Unlock thành công happens-before lần lock thành công tiếp theo trên cùng lock |
| `volatile` | Ghi volatile happens-before lần đọc volatile tương ứng sau đó |
| `BlockingQueue` | Hành động trước khi đặt phần tử happens-before hành động sau khi thread khác lấy/truy cập phần tử |
| `ExecutorService` | Hành động trước khi submit task happens-before hành động trong task; task happens-before kết quả lấy qua `Future.get()` |

Chọn cơ chế đồng bộ dựa trên invariant cần bảo vệ, không chỉ dựa trên việc muốn “đọc thấy một field”.

## 8. Khi thực sự cần builder dùng chung: khóa toàn bộ giao thức

Nếu nhiều thread phải ghi vào cùng một vùng đệm, có thể bảo vệ builder bằng một lock riêng:

```java
final class SharedReport {
    private final Object lock = new Object();
    private final StringBuilder builder = new StringBuilder();

    void appendLine(String line) {
        synchronized (lock) {
            builder.append(line).append('\n');
        }
    }

    String snapshot() {
        synchronized (lock) {
            return builder.toString();
        }
    }
}
```

Ở đây cả writer và reader dùng cùng `lock`. Method `snapshot()` chỉ tạo String khi không có writer đang sửa builder dưới cùng lock.

Giữ lock private để code bên ngoài không thể tùy ý khóa nhầm hoặc tạo deadlock qua cùng monitor. Không trả builder trực tiếp ra ngoài; nếu làm vậy, caller có thể sửa nó mà không giữ lock.

## 9. Bảo vệ thao tác tổng hợp, không chỉ từng method

Một invariant có thể cần nhiều thao tác liên tiếp. Nếu chỉ khóa riêng từng lần append, một dòng log hoặc bản ghi có thể bị thread khác chen vào giữa:

```java
// Không bảo vệ toàn bộ bản ghi:
synchronized (lock) {
    builder.append("id=").append(id);
}
synchronized (lock) {
    builder.append(", state=").append(state).append('\n');
}
```

Hai khối synchronized tách rời cho phép thread khác ghi giữa hai phần. Nếu cần mỗi bản ghi liền nhau, bảo vệ toàn bộ thao tác:

```java
synchronized (lock) {
    builder.append("id=").append(id);
    builder.append(", state=").append(state).append('\n');
}
```

Phạm vi lock phải bao trọn invariant mà ứng dụng muốn duy trì. Nếu nội dung được tạo từ dữ liệu bên ngoài hoặc có thể gọi code chậm, hãy cân nhắc dựng một String cục bộ trước rồi chỉ khóa trong thời gian append kết quả cuối.

## 10. Dựng cục bộ rồi ghi kết quả trong critical section ngắn

Một cách giảm thời gian giữ lock là định dạng phần nội dung riêng trước:

```java
void appendRecord(long id, String state) {
    String line = new StringBuilder()
        .append("id=").append(id)
        .append(", state=").append(state)
        .toString();

    synchronized (lock) {
        shared.append(line).append('\n');
    }
}
```

Builder cục bộ không cần lock. Critical section chỉ ghi một String đã hoàn tất vào builder dùng chung. Cách này giảm thời gian giữ lock nếu phần xây dựng có nhiều phép tính hoặc xử lý dữ liệu.

Nếu thứ tự dòng phải phản ánh thứ tự sự kiện, lock ở bước append chỉ tạo thứ tự theo lúc thread lấy được lock. Nó không tự bảo đảm thứ tự theo thời điểm task được tạo hoặc theo ID. Khi cần thứ tự nghiệp vụ, hãy gắn sequence number hoặc dùng một consumer duy nhất sắp xếp theo khóa thứ tự rõ ràng.

## 11. Không trả tham chiếu mutable ra khỏi lớp sở hữu

Một lớp có builder dùng chung nên giữ builder private và chỉ cung cấp các thao tác có hợp đồng rõ ràng:

```java
final class MessageBuffer {
    private final StringBuilder builder = new StringBuilder();

    synchronized void append(String part) {
        builder.append(part);
    }

    synchronized String value() {
        return builder.toString();
    }
}
```

Các method synchronized trên cùng instance dùng cùng monitor. Ví dụ này bảo vệ thao tác append và đọc snapshot. Không cung cấp method trả `StringBuilder` để caller tự thao tác bên ngoài monitor.

Nếu caller cần một vùng đệm riêng để tiếp tục chỉnh sửa, trả về String snapshot rồi tạo builder mới từ String đó:

```java
String copy = messageBuffer.value();
StringBuilder editable = new StringBuilder(copy);
```

## 12. Rủi ro khi builder thoát qua callback hoặc lambda

Biến local không còn được confinement nếu tham chiếu được capture và gửi sang thread khác:

```java
StringBuilder builder = new StringBuilder();

executor.submit(() -> builder.append("worker"));
builder.append("main");
```

Task và thread gọi cùng sửa một builder. Việc builder được khai báo local không thay đổi thực tế rằng hai thread cùng truy cập object.

Thay bằng việc tạo builder bên trong task:

```java
Future<String> future = executor.submit(() -> {
    StringBuilder local = new StringBuilder();
    local.append("worker");
    return local.toString();
});
```

Khi truyền builder vào callback, listener hoặc API nhận lambda, hãy xác định callback chạy đồng bộ hay có thể được thực thi bất đồng bộ. Nếu không kiểm soát được vòng đời callback, đừng đưa mutable builder vào đó; truyền String snapshot hoặc dữ liệu immutable.

## 13. Cẩn thận với append(CharSequence) và append(Object)

Builder có overload nhận `CharSequence` và `Object`. Việc gọi append có thể đọc trạng thái của object được truyền:

- `append(CharSequence)` đọc nội dung chuỗi ký tự từ đối tượng nguồn.
- `append(Object)` tạo biểu diễn bằng `String.valueOf(object)`, có thể gọi `toString()` của object.

Nếu object nguồn cũng mutable và đang bị thread khác sửa, việc append không tạo ra snapshot đồng bộ cho object nguồn. Hãy dùng immutable input, hoặc lấy bản sao dưới cơ chế đồng bộ của chính object đó trước khi append.

Ví dụ với dữ liệu đã được snapshot:

```java
String stablePart;
synchronized (sourceLock) {
    stablePart = mutableSource.toString();
}

StringBuilder local = new StringBuilder();
local.append(stablePart);
```

Đồng bộ builder không tự bảo vệ object nguồn; mỗi object mutable cần có giao thức sở hữu và đồng bộ riêng.

## 14. Dùng ThreadLocal<StringBuilder> có chọn lọc

`ThreadLocal` có thể giữ một builder riêng cho mỗi thread:

```java
private static final ThreadLocal<StringBuilder> LOCAL =
    ThreadLocal.withInitial(StringBuilder::new);

String render(String value) {
    StringBuilder builder = LOCAL.get();
    builder.setLength(0);
    builder.append("value=").append(value);
    return builder.toString();
}
```

Mẫu này có thể tái sử dụng vùng đệm trong một thread, nhưng không nên mặc định dùng cho mọi ứng dụng:

- Thread pool tái sử dụng worker; giá trị ThreadLocal có thể tồn tại qua nhiều task.
- Builder có thể giữ capacity lớn sau một task tạo output bất thường dài.
- Dữ liệu request hoặc tenant có thể còn trong vùng đệm nếu logic reset không đầy đủ.
- Nếu thread sống lâu, ThreadLocal cũng có thể giữ object lâu hơn dự kiến.

Nếu dùng ThreadLocal trong worker pool, luôn reset nội dung trước khi dùng và cân nhắc `remove()` trong `finally` khi vòng đời yêu cầu. Nếu cần giải phóng cả vùng đệm lớn, reset length về 0 không làm giảm capacity; có thể bỏ giá trị ThreadLocal hoặc dùng chính sách giới hạn dung lượng.

Với đa số task, builder local đơn giản hơn và dễ kiểm soát vòng đời hơn. Chỉ dùng ThreadLocal sau khi profiling cho thấy tái sử dụng builder mang lại lợi ích thực tế.

## 15. Xây kết quả song song mà không chia sẻ builder

Nếu nhiều task tạo nhiều phần kết quả, để mỗi task trả về String riêng rồi ghép ở một thread điều phối:

```java
List<Future<String>> parts = new ArrayList<>();

for (Input input : inputs) {
    parts.add(executor.submit(() -> {
        StringBuilder local = new StringBuilder();
        local.append(input.id()).append(':').append(input.value());
        return local.toString();
    }));
}

StringBuilder result = new StringBuilder();
for (Future<String> part : parts) {
    result.append(part.get()).append('\n');
}
```

Thread điều phối là chủ sở hữu duy nhất của builder tổng hợp. Danh sách Future giữ thứ tự submit; đọc Future theo thứ tự đó giúp kết quả theo thứ tự đầu vào, dù task hoàn tất theo thứ tự khác.

Nếu thứ tự hoàn tất là yêu cầu, cần một cơ chế thu thập completion phù hợp. Không dựa vào lịch chạy thread để tạo thứ tự output ổn định.

## 16. String.join() và Collectors.joining() cho kết quả tổng hợp

Nếu chỉ cần ghép các chuỗi đã hoàn tất bằng delimiter, không cần tự quản lý builder:

```java
List<String> values = List.of("A", "B", "C");
String result = String.join(", ", values);
```

Với stream:

```java
String result = values.stream()
    .collect(Collectors.joining(", "));
```

Các phần tử nguồn phải được đọc theo hợp đồng an toàn của collection/stream. `Collectors.joining()` không làm một collection mutable được nhiều thread sửa đồng thời trở nên thread-safe. Với parallel stream, collector chuẩn quản lý quá trình tích lũy theo hợp đồng của stream, nhưng side effect bên ngoài pipeline vẫn cần được thiết kế riêng.

## 17. Kiểm thử và đo hiệu năng trong môi trường nhiều luồng

Một test chạy một lần và nhận được chuỗi đúng không chứng minh builder dùng chung là an toàn. Race condition phụ thuộc lịch scheduler và có thể chỉ xuất hiện khi tải cao.

Khi kiểm tra thiết kế:

1. Xác định rõ thread nào sở hữu builder tại mỗi thời điểm.
2. Liệt kê mọi đường tham chiếu thoát khỏi phạm vi local.
3. Xác nhận mọi truy cập vào builder dùng chung đi qua cùng lock hoặc cơ chế đồng bộ.
4. Kiểm tra cả reader và writer, không chỉ hai writer.
5. Kiểm tra snapshot có được tạo trong cùng critical section với mutation hay không.
6. Kiểm tra kết quả có giữ đúng thứ tự nghiệp vụ hay chỉ thứ tự lấy lock.
7. Đo hiệu năng bằng workload đồng thời thực tế; không suy ra lợi ích chỉ từ số lượng thread.

Nếu cần benchmark vi mô cho nối chuỗi, dùng công cụ benchmark phù hợp như JMH và tách riêng chi phí tạo builder, cấp phát, chuyển thành String và tranh chấp lock. Không dùng vòng lặp đo thời gian thủ công làm bằng chứng hiệu năng đáng tin cậy.

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng một builder static cho mọi request | Các request cùng sửa một vùng đệm | Tạo builder theo task hoặc đồng bộ toàn bộ giao thức |
| Nghĩ biến local luôn thread-confined | Lambda/callback có thể capture rồi chạy ở thread khác | Theo dõi việc escape của tham chiếu |
| Dùng volatile reference để bảo vệ append | Chỉ công bố tham chiếu, không đồng bộ mutation | Dùng lock hoặc mỗi thread sở hữu builder riêng |
| Chỉ khóa writer, không khóa reader | toString()/length() có thể chạy đồng thời với mutation | Bảo vệ mọi truy cập bằng cùng lock |
| Khóa từng append riêng lẻ | Một bản ghi nhiều phần có thể bị xen kẽ | Khóa toàn bộ thao tác tạo invariant |
| Gọi toString() khi builder đang bị sửa | Không có snapshot đồng bộ được bảo đảm | Tạo snapshot dưới cùng lock hoặc sau khi task hoàn tất |
| Trả builder nội bộ cho caller | Caller có thể sửa ngoài lock | Giữ builder private, trả String |
| Capture builder trong task executor | Thread gọi và worker cùng sửa object | Tạo builder bên trong task |
| Dùng ThreadLocal mà không reset | Nội dung task trước có thể còn lại | Reset trong mỗi lần dùng và quản lý remove |
| Chỉ reset length sau output rất lớn | Capacity lớn vẫn được giữ lại | Áp dụng chính sách dung lượng và loại bỏ ThreadLocal khi cần |
| Dựa vào thứ tự scheduler | Output thay đổi theo lần chạy | Dùng sequence number hoặc ghép theo thứ tự Future |

## 19. Bài thực hành

### Bài 1: Builder local nhưng bị chia sẻ

```java
StringBuilder builder = new StringBuilder();
executor.submit(() -> builder.append("A"));
builder.append("B");
```

**Câu hỏi:** Vì sao builder không còn thread-confined?

**Đáp án:** Lambda capture tham chiếu builder và task có thể chạy ở worker trong khi thread gọi cũng sửa cùng object. Hãy tạo builder bên trong task hoặc chỉ truyền String immutable.

### Bài 2: Volatile reference

Một field `volatile StringBuilder current` được dùng để publish builder. Sau khi publish, hai thread cùng gọi append.

**Câu hỏi:** Volatile có làm append an toàn không?

**Đáp án:** Không. Volatile bảo đảm visibility/order cho việc đọc ghi tham chiếu; nó không đồng bộ trạng thái mutable bên trong builder.

### Bài 3: Snapshot

Một thread gọi `toString()` trong khi thread khác append vào cùng builder mà không lock.

**Đáp án:** Không có bảo đảm snapshot nguyên tử. Dùng cùng lock cho writer và reader hoặc chờ task hoàn tất rồi lấy String.

### Bài 4: Ghép kết quả theo thứ tự input

Mười task hoàn tất theo thứ tự bất kỳ, nhưng báo cáo phải theo thứ tự input.

**Gợi ý:** Giữ Future theo thứ tự submit và lấy kết quả theo thứ tự đó; mỗi task dùng builder riêng rồi trả String.

### Bài 5: ThreadLocal trong pool

Một worker xử lý request có output rất lớn, sau đó được tái sử dụng cho request nhỏ.

**Câu hỏi:** Vì sao `setLength(0)` chưa chắc giải phóng bộ nhớ vùng đệm?

**Đáp án:** Nó xóa nội dung logic nhưng capacity có thể vẫn lớn. Cần chính sách loại bỏ hoặc thay builder khi capacity vượt ngưỡng; đồng thời tránh giữ dữ liệu request giữa các task.

## 20. Quy tắc áp dụng trong Java hiện đại

1. Ưu tiên thread confinement: mỗi task hoặc method sở hữu builder riêng.
2. Chuyển kết quả qua thread bằng String immutable sau khi xây dựng hoàn tất.
3. Phân biệt safe publication của tham chiếu với thread safety của mutation sau publication.
4. Không dùng volatile reference hoặc AtomicReference như một cách thay thế lock cho builder mutable.
5. Nếu builder dùng chung, bảo vệ cả reader và writer bằng cùng lock; khóa toàn bộ invariant cần giữ.
6. Không trả tham chiếu builder nội bộ ra ngoài lớp sở hữu.
7. Tránh capture builder trong lambda hoặc callback có thể chạy bất đồng bộ.
8. Dùng ThreadLocal có chọn lọc; reset dữ liệu, quản lý capacity và vòng đời thread pool.
9. Dùng Future, BlockingQueue hoặc collector chuẩn để chuyển và ghép kết quả theo thứ tự được xác định.
10. Kiểm thử quyền sở hữu, visibility và thứ tự; dùng benchmark phù hợp trước khi tối ưu.

`StringBuilder` phù hợp nhất khi một luồng sở hữu vùng đệm trong suốt quá trình xây dựng. Trong hệ thống nhiều luồng, tạo builder riêng cho từng task và trao đổi String hoàn chỉnh thường giúp giảm tranh chấp, làm rõ quyền sở hữu và giữ kết quả dễ dự đoán. Chỉ chia sẻ builder khi có một giao thức đồng bộ cụ thể bao phủ mọi thao tác đọc và ghi.
