# Đánh giá SoftReference và WeakReference theo nhu cầu quản lý bộ nhớ

Java cung cấp `SoftReference` và `WeakReference` để một object có thể được tham chiếu mà không bị giữ sống giống như tham chiếu mạnh thông thường. Hai loại reference này hữu ích trong một số tình huống quản lý cache, metadata hoặc liên kết phụ trợ, nhưng chúng có ngữ nghĩa khác nhau và không thay thế cho việc thiết kế ownership, giới hạn dung lượng hay vòng đời dữ liệu.

`SoftReference` cho phép JVM giữ object thêm một thời gian và có thể xóa tham chiếu khi cần bộ nhớ. `WeakReference` cho phép GC xóa tham chiếu khi object không còn được giữ bởi tham chiếu mạnh hoặc mềm. Cả hai đều không bảo đảm object tồn tại đến một thời điểm cụ thể. Vì vậy, code phải luôn xử lý trường hợp `get()` trả về `null`.

Trong quản lý tài nguyên runtime, cần chọn loại reference theo mục đích thực tế: dữ liệu cache có thể nạp lại, metadata phụ thuộc vòng đời object, hay liên kết mà publisher không sở hữu listener. Cần cân nhắc thêm chi phí GC, khả năng object biến mất bất ngờ, ReferenceQueue và độ phức tạp khi dọn metadata.

## 1. Tham chiếu mạnh, mềm và yếu

Một biến Java thông thường giữ object bằng tham chiếu mạnh (*strong reference*). Khi object còn đường đi từ GC roots thông qua các tham chiếu mạnh, GC phải coi object là reachable và không được thu hồi nó.

`SoftReference` và `WeakReference` tạo ra hai mức reachability yếu hơn:

- **Strongly reachable:** có đường tham chiếu mạnh từ GC roots tới object. GC không được thu hồi object đó.
- **Softly reachable:** object không còn strongly reachable nhưng vẫn có thể được truy cập thông qua một hoặc nhiều `SoftReference`.
- **Weakly reachable:** object không còn strongly reachable hoặc softly reachable, nhưng vẫn có thể được truy cập qua `WeakReference`.
- **Phantom reachable:** object đã qua các giai đoạn reachability trước đó và có phantom reference phù hợp; cơ chế này dùng cho xử lý sau khi object không còn được truy cập thông thường.

```mermaid
flowchart TD
    A[GC roots] -->|strong reference| B[Object]
    C[SoftReference] -.->|soft reference| D[Object softly reachable]
    E[WeakReference] -.->|weak reference| F[Object weakly reachable]
```

Sơ đồ minh họa ba kiểu liên kết. Trong chương trình thực tế, cùng một object có thể có nhiều đường tham chiếu; chỉ cần còn một đường mạnh thì object vẫn strongly reachable, dù có thêm soft hoặc weak reference.

### 1.1. Reference object và referent

`SoftReference<T>` và `WeakReference<T>` là các object riêng biệt. Chúng giữ một liên kết đặc biệt tới *referent* (object được tham chiếu). Bản thân reference object có thể vẫn sống trong map hoặc collection, trong khi referent đã bị GC xóa khỏi reference.

Phương thức `get()` trả về referent nếu nó vẫn còn được giữ qua reference đó; nếu reference đã bị clear thì trả về `null`. Khi `get()` trả về object khác `null`, biến nhận kết quả là tham chiếu mạnh và giữ object sống trong phạm vi sử dụng của biến đó.

```java
WeakReference<Report> reference = new WeakReference<>(report);

Report current = reference.get();
if (current != null) {
    current.render();
} else {
    // Report đã không còn được giữ qua weak reference.
    reloadReport();
}
```

Nên gọi `get()` một lần rồi lưu kết quả vào biến cục bộ. Nếu gọi `get()` nhiều lần trong các biểu thức khác nhau, referent có thể bị clear giữa các lần gọi; code sẽ khó xử lý nhất quán hơn.

## 2. SoftReference: giữ dữ liệu có thể tái tạo cho tới khi JVM cần bộ nhớ

### 2.1. Ngữ nghĩa

`SoftReference<T>` giữ referent ở trạng thái softly reachable. JVM có quyền clear soft reference để thu hồi bộ nhớ khi cần. Đặc tả bảo đảm các soft reference tới softly reachable object sẽ được clear trước khi JVM ném `OutOfMemoryError` do thiếu bộ nhớ heap; tuy nhiên, thời điểm clear cụ thể không được ứng dụng kiểm soát.

JVM có thể xem xét thời điểm truy cập gần nhất khi quyết định giữ hay xóa soft reference, nhưng chính sách và thời điểm thu hồi phụ thuộc implementation. Ứng dụng không thể dựa vào một khoảng thời gian sống chính xác, chẳng hạn “object được giữ ít nhất 30 giây” hoặc “chỉ xóa khi heap đạt 90%”.

### 2.2. Khi nào có thể cân nhắc?

Soft reference có thể được cân nhắc cho dữ liệu phụ trợ:

- Có thể tính toán hoặc tải lại khi referent bị clear.
- Không phải dữ liệu bắt buộc để bảo đảm tính đúng đắn nghiệp vụ.
- Việc object biến mất ở bất kỳ thời điểm nào không làm hỏng transaction hoặc trạng thái hệ thống.
- Chi phí tạo lại có thể chấp nhận được.

Ví dụ đơn giản:

```java
SoftReference<ParsedTemplate> cached =
        new SoftReference<>(parseTemplate(templateText));

ParsedTemplate template = cached.get();
if (template == null) {
    template = parseTemplate(templateText);
    cached = new SoftReference<>(template);
}

render(template, model);
```

Biến `template` giữ tham chiếu mạnh trong lúc render. Nếu soft reference bị clear trước khi gọi `get()`, code tạo lại template. Ví dụ này chỉ minh họa cách xử lý `null`; một cache dùng chung còn cần quản lý key, concurrency, số entry và chính sách eviction.

### 2.3. Vì sao SoftReference không phải cache có giới hạn?

Soft reference không cung cấp:

- Giới hạn số entry hoặc tổng dung lượng cache.
- TTL hoặc thời điểm eviction xác định.
- Chính sách admission, refresh hoặc eviction theo tần suất truy cập.
- Bảo đảm dữ liệu còn trong cache tới lần truy cập tiếp theo.
- Kiểm soát trực tiếp việc nhiều object bị clear cùng lúc khi JVM chịu áp lực bộ nhớ.

Nếu ứng dụng cần cache có hành vi dự đoán được, nên dùng cache có giới hạn size/weight, TTL và eviction policy rõ ràng. Soft reference có thể khiến cache giữ nhiều dữ liệu khi heap còn dư rồi clear một lượng lớn khi bộ nhớ căng; ứng dụng sau đó phải tải hoặc tính toán lại, tạo thêm CPU, I/O và latency đúng lúc hệ thống đang chịu áp lực.

Một cache chỉ giữ soft reference nhưng dùng map có key mạnh không tự giải quyết memory retention. Key, reference object, metadata và cấu trúc map vẫn chiếm bộ nhớ; map không giới hạn có thể tăng mãi ngay cả khi referent đã bị clear.

### 2.4. Rủi ro khi dùng SoftReference

- **Cache miss khó dự báo:** GC có thể clear referent trước lần truy cập kế tiếp.
- **Tái tạo đồng loạt:** nhiều referent bị clear trong giai đoạn memory pressure làm tăng tải database, filesystem hoặc CPU.
- **Latency dao động:** request phải parse/tải/tính lại object thay vì lấy cache.
- **Khó lập ngân sách:** ứng dụng không biết chắc cache chiếm bao nhiêu heap ở thời điểm tương lai.
- **Không xử lý được leak:** object còn strongly reachable vẫn không bị clear chỉ vì có thêm một soft reference.

Không dùng `SoftReference` làm cách chữa OOM hoặc thay thế việc giới hạn cache. Trước khi áp dụng, phải chứng minh dữ liệu có thể tái tạo an toàn và đo được chi phí cache miss.

## 3. WeakReference: không giữ referent sống khi không còn đường mạnh/mềm

### 3.1. Ngữ nghĩa

`WeakReference<T>` không giữ referent sống khi object không còn strongly reachable hoặc softly reachable. Khi GC xác định object weakly reachable, nó clear các weak reference liên quan theo quy tắc của Java và có thể đưa reference object vào `ReferenceQueue` đã đăng ký.

Khác với soft reference, weak reference không được thiết kế để JVM giữ object lại nhằm tận dụng heap còn dư. Nếu object chỉ còn được giữ bởi weak reference, nó có thể bị clear ở chu kỳ GC phù hợp tiếp theo. Tuy nhiên, ứng dụng vẫn không được giả định việc clear xảy ra ngay lập tức hoặc tại một thời điểm chính xác.

### 3.2. Khi nào phù hợp?

Weak reference phù hợp với liên kết phụ trợ mà không nên kéo dài vòng đời của object chính:

- Metadata gắn với object nhưng không được phép làm object sống lâu hơn.
- Bảng liên kết phụ thuộc vòng đời của key object.
- Theo dõi object hoặc listener theo cách không sở hữu nó.
- Một số cấu trúc canonicalization hoặc registry đặc biệt có chính sách quản lý tham chiếu rõ ràng.

Weak reference không phù hợp để giữ dữ liệu bắt buộc. Nếu object biến mất, code phải có cách hoạt động khi `get()` trả về `null`, hoặc phải giữ một tham chiếu mạnh ở nơi có ownership phù hợp.

### 3.3. Ví dụ metadata không giữ object chính

Giả sử một công cụ chẩn đoán cần lưu nhãn phụ cho object đang được quan sát. Metadata không nên làm object nghiệp vụ sống lâu hơn:

```java
WeakReference<ConnectionContext> observed =
        new WeakReference<>(context);

ConnectionContext current = observed.get();
if (current != null) {
    recordDiagnostic(current.id());
}
```

Nếu không còn thành phần nào giữ `context` bằng tham chiếu mạnh hoặc mềm, GC có thể clear weak reference. Công cụ chẩn đoán phải chấp nhận việc không còn truy cập được object và không dùng weak reference để thay thế ownership của connection hoặc session.

### 3.4. Listener và callback

Publisher có thể lưu weak reference tới listener để tránh publisher giữ listener sống vô thời hạn. Nhưng cách này thay đổi hợp đồng đăng ký: nếu caller không còn giữ listener bằng tham chiếu mạnh, listener có thể biến mất dù publisher vẫn đang hoạt động.

Với listener bắt buộc phải nhận mọi event, nên dùng đăng ký rõ ràng và yêu cầu caller gọi `unregister()`/`close()` hoặc trả về registration handle. Weak listener chỉ phù hợp khi việc listener biến mất tự nhiên là hành vi được chấp nhận và publisher có cơ chế dọn các reference đã clear.

## 4. ReferenceQueue: nhận biết reference đã bị clear

`ReferenceQueue<T>` cho phép ứng dụng nhận thông báo khi một `Reference` đã được clear theo quy tắc GC và được enqueue. Queue không giữ referent sống; nó chứa reference object để ứng dụng có thể dọn metadata liên quan.

Có thể đăng ký `WeakReference` với queue:

```java
ReferenceQueue<Session> collected = new ReferenceQueue<>();
Set<WeakReference<Session>> observed = ConcurrentHashMap.newKeySet();

void observe(Session session) {
    observed.add(new WeakReference<>(session, collected));
}

void removeClearedReferences() {
    Reference<? extends Session> cleared;
    while ((cleared = collected.poll()) != null) {
        observed.remove(cleared);
    }
}
```

Trong ví dụ, `observed` giữ các reference object nhưng không giữ `Session` referent sống. Khi reference được clear và enqueue, vòng lặp loại reference object khỏi tập. Caller vẫn cần một tham chiếu mạnh tới `Session` trong thời gian object phải hoạt động.

### 4.1. Polling và xử lý nền

- `poll()` trả về reference đã enqueue nếu có; nếu chưa có thì trả về `null` và không chờ.
- `remove()` chờ cho tới khi có reference được enqueue; overload có timeout cho phép giới hạn thời gian chờ.
- Có thể chạy cleanup định kỳ hoặc dùng một worker riêng nếu khối lượng reference lớn.

Không nên thực hiện cleanup nặng ngay trong thread xử lý request chỉ vì vừa phát hiện một reference. Queue có thể tích lũy nhiều entry sau một đợt GC; hãy giới hạn số entry xử lý mỗi lượt hoặc chuyển công việc nặng sang worker có giới hạn.

### 4.2. Dùng metadata trong reference object

Khi cần xóa entry khỏi một registry, có thể tạo subclass của `WeakReference` để mang metadata như ID hoặc key độc lập:

```java
final class TrackedReference<T> extends WeakReference<T> {
    final String id;

    TrackedReference(T referent, ReferenceQueue<? super T> queue, String id) {
        super(referent, queue);
        this.id = id;
    }
}
```

Metadata trong reference object không được giữ ngược referent. Nếu `TrackedReference` lưu một field mạnh trỏ tới chính object được theo dõi, đường tham chiếu đó sẽ vô hiệu hóa mục tiêu của weak reference.

Nếu registry có thể thay entry cùng ID trong lúc cleanup đang diễn ra, thao tác xóa nên xác nhận đúng reference object cũ trước khi loại entry mới. Ví dụ với map hỗ trợ `remove(key, value)`, dùng cả ID và reference đã enqueue để tránh xóa nhầm registration mới.

## 5. WeakHashMap và giới hạn của weak key

`WeakHashMap<K,V>` lưu key bằng weak reference. Khi key không còn được giữ mạnh ở nơi khác, GC có thể clear weak reference của key; entry tương ứng sau đó được loại khỏi map trong quá trình map xử lý queue nội bộ.

Ví dụ:

```java
Map<ClassLoader, String> labels = new WeakHashMap<>();

void register(ClassLoader loader, String label) {
    labels.put(loader, label);
}
```

Nếu không còn tham chiếu mạnh nào khác tới `loader`, key có thể được thu hồi và entry biến mất. Giá trị `String` không giữ lại key nên ví dụ này không tạo đường tham chiếu ngược.

### 5.1. Giá trị có thể vô tình giữ key sống

WeakHashMap chỉ làm yếu key; value vẫn được giữ mạnh. Nếu value tham chiếu trực tiếp hoặc gián tiếp tới key, map có đường tham chiếu mạnh quay lại key:

```java
final class Metadata {
    final ClassLoader owner;

    Metadata(ClassLoader owner) {
        this.owner = owner;
    }
}

Map<ClassLoader, Metadata> metadata = new WeakHashMap<>();
metadata.put(loader, new Metadata(loader));
```

Đường tham chiếu lúc này là:

```text
WeakHashMap
  -> Entry
    -> value (Metadata, strong)
      -> owner (ClassLoader, strong)
```

Value giữ key sống, nên key không còn weakly reachable. Entry có thể tồn tại lâu hơn dự kiến và mục đích weak key bị mất.

Giải pháp là không để value giữ key, hoặc thiết kế value chỉ giữ metadata độc lập. Nếu thật sự cần tham chiếu ngược, phải xem xét lại ownership và có thể dùng một weak reference riêng cho field đó; việc này vẫn cần xử lý `null` và cleanup.

### 5.2. WeakHashMap không phải cache hoàn chỉnh

- Key có thể biến mất khi không còn tham chiếu mạnh, kể cả khi ứng dụng muốn giữ entry lâu hơn.
- Value vẫn được giữ mạnh cho tới khi entry được loại.
- Việc dọn entry diễn ra theo hoạt động nội bộ của map, không phải callback tức thời có deadline.
- `WeakHashMap` không thread-safe; cần đồng bộ nếu nhiều thread truy cập đồng thời.
- Không cung cấp maximum size, TTL, weight hoặc eviction theo hit rate.

Dùng WeakHashMap khi semantics “entry sống theo vòng đời của key object” đúng với mô hình dữ liệu. Không dùng nó như một cache tổng quát chỉ vì muốn tránh OOM.

## 6. So sánh SoftReference và WeakReference

| Tiêu chí | SoftReference | WeakReference |
|---|---|---|
| Mức reachability | Softly reachable | Weakly reachable |
| Điều kiện GC clear | JVM có thể clear khi cần bộ nhớ; thời điểm phụ thuộc implementation | Có thể clear khi object không còn strong/soft path |
| Mục tiêu thường gặp | Dữ liệu phụ trợ có thể tái tạo, từng được cân nhắc cho cache | Metadata/liên kết không được giữ object sống |
| Khả năng giữ object | Có thể tồn tại lâu hơn khi chưa có memory pressure | Không được dùng với kỳ vọng giữ object tới lần truy cập sau |
| Tính dự đoán | Không bảo đảm TTL hoặc thời điểm eviction | Không bảo đảm thời điểm clear chính xác |
| Rủi ro chính | Cache miss hàng loạt và tải tái tạo khi memory pressure | Object biến mất trong khi code vẫn cần nó; cleanup metadata bị trì hoãn |
| Cách xử lý `get()` | Luôn kiểm tra `null`, nạp/tạo lại nếu hợp lệ | Luôn kiểm tra `null`, bỏ qua hoặc tái tạo nếu hợp lệ |

Lựa chọn theo mục tiêu:

- Nếu object phải sống trong toàn bộ thao tác, dùng tham chiếu mạnh và quản lý scope rõ ràng.
- Nếu dữ liệu có thể bị bỏ và tạo lại khi JVM cần bộ nhớ, có thể cân nhắc soft reference sau khi đo rủi ro.
- Nếu chỉ muốn theo dõi object mà không kéo dài vòng đời của nó, cân nhắc weak reference.
- Nếu cần thông báo để dọn metadata sau khi referent bị clear, đăng ký `ReferenceQueue`.
- Nếu cần cache có giới hạn và eviction có thể dự đoán, dùng cache quản lý size/weight/TTL rõ ràng.

## 7. So sánh với PhantomReference và Cleaner

`PhantomReference` phục vụ một mục đích khác: nhận biết object đã tới trạng thái phantom reachable để thực hiện cleanup ngoài heap hoặc xử lý tài nguyên đặc biệt. `get()` của phantom reference luôn trả về `null`; nó không dùng để truy cập lại referent.

`Cleaner` cung cấp cơ chế đăng ký hành động cleanup khi object được xác định không còn reachable, nhưng thời điểm thực thi vẫn không xác định và hành động cleanup phải được thiết kế cẩn thận. Với tài nguyên cần giải phóng đúng hạn như file, socket, connection hoặc lock, vẫn phải ưu tiên `try-with-resources`, `close()` hoặc lifecycle manager tường minh. Cleaner chỉ nên là lớp bảo vệ bổ sung, không phải cơ chế quản lý vòng đời chính.

SoftReference và WeakReference cũng không thay thế explicit cleanup cho direct buffer, native handle hoặc tài nguyên hệ điều hành. Tham chiếu yếu tới một wrapper không bảo đảm native resource được giải phóng đúng thời điểm theo yêu cầu nghiệp vụ.

## 8. Những lỗi thiết kế thường gặp

- **Dùng SoftReference như cache có TTL.** JVM không bảo đảm thời gian giữ referent.
- **Dùng SoftReference để chữa memory leak.** Strong path vẫn giữ object sống; soft reference không cắt đường tham chiếu mạnh.
- **Không kiểm tra `get()` trả về `null`.** Code có thể gặp `NullPointerException` hoặc bỏ qua trường hợp dữ liệu đã biến mất.
- **Gọi `get()` nhiều lần trong cùng thao tác.** Referent có thể bị clear giữa các lần; hãy giữ kết quả trong biến cục bộ.
- **Dùng WeakReference cho dữ liệu bắt buộc.** Object có thể biến mất trong lúc hệ thống vẫn cần nó.
- **Quên dọn reference object đã clear.** Map/set chứa reference wrapper vẫn có thể tăng dù referent đã bị thu hồi.
- **Để metadata giữ mạnh referent.** Field phụ trong subclass hoặc value của map có thể vô hiệu hóa weak reference.
- **Cho value của WeakHashMap tham chiếu lại key.** Đường tham chiếu mạnh từ map qua value giữ key sống.
- **Giả định ReferenceQueue enqueue ngay lập tức.** GC và enqueue không cung cấp deadline cho cleanup.
- **Dùng weak listener cho event bắt buộc.** Listener có thể biến mất nếu caller không giữ strong reference.
- **Coi reference yếu là giải pháp cho mọi tài nguyên.** File/socket/connection/native handle cần lifecycle và cleanup tường minh.

## 9. Quy trình quyết định trước khi dùng reference yếu

### Bước 1: Xác định object có được phép biến mất không

Hỏi liệu ứng dụng có thể tiếp tục đúng khi `get()` trả về `null`. Nếu object chứa trạng thái nghiệp vụ duy nhất, transaction đang chạy hoặc dữ liệu không thể tái tạo, không dùng soft/weak reference làm owner.

### Bước 2: Xác định mục đích là cache hay liên kết phụ trợ

Cache cần hit rate, dung lượng tối đa, TTL và eviction có thể dự đoán. Metadata theo vòng đời object có thể phù hợp với weak key/reference. Đừng chọn reference type trước khi xác định semantics cần có.

### Bước 3: Kiểm tra toàn bộ đồ thị tham chiếu

Tìm đường strong reference từ map, static field, listener, thread-local hoặc value quay lại referent. Với WeakHashMap, kiểm tra cả value và các object mà value giữ.

### Bước 4: Thiết kế xử lý khi referent bị clear

Quy định hành vi khi `get()` trả về `null`: tải lại, tính lại, bỏ qua, tạo registration mới hoặc báo lỗi nghiệp vụ. Không để nhánh này trở thành tình huống bất ngờ.

### Bước 5: Thiết kế cleanup metadata

Nếu reference object được giữ trong registry, dùng `ReferenceQueue` để phát hiện reference đã clear và loại metadata tương ứng. Cleanup phải có giới hạn công việc và tránh xóa nhầm entry mới thay thế entry cũ.

### Bước 6: Đo tác động trong workload thật

Theo dõi heap occupancy, GC frequency/CPU, cache hit/miss, số reference đã clear, queue depth, chi phí tải lại và latency. Với soft reference, chú ý giai đoạn memory pressure; với weak reference, chú ý tốc độ entry bị clear và chi phí tái tạo metadata.

## 10. Ví dụ chọn đúng cơ chế

### Tình huống A: Template có thể parse lại

Ứng dụng giữ template đã parse để tăng tốc render. Template có thể tái tạo từ file cấu hình. SoftReference có thể được thử nghiệm nếu cache miss không làm hệ thống quá tải, nhưng cache production thường nên có giới hạn size/weight và TTL rõ ràng. Cần đo hit rate, parse CPU, file I/O và hành vi khi GC clear nhiều entry.

### Tình huống B: Metadata đi theo vòng đời ClassLoader

Một công cụ chẩn đoán gắn nhãn với `ClassLoader` để phân tích plugin. Khi plugin và ClassLoader không còn được sử dụng, metadata không nên giữ ClassLoader sống. WeakHashMap có thể phù hợp nếu value không tham chiếu ngược tới ClassLoader. Nếu cần cleanup phụ trợ chính xác hơn, dùng WeakReference cùng ReferenceQueue và metadata độc lập.

### Tình huống C: Listener phải nhận mọi sự kiện

Một publisher phát event nghiệp vụ mà listener phải nhận đầy đủ. WeakReference không phù hợp làm cơ chế đăng ký duy nhất vì listener có thể bị GC nếu caller không giữ tham chiếu mạnh. Hãy dùng registration handle và yêu cầu unregister/close khi kết thúc vòng đời.

### Tình huống D: Buffer hoặc connection cần đóng đúng hạn

Direct buffer, socket và connection có quy tắc giải phóng riêng. Soft/weak reference không bảo đảm cleanup đúng thời điểm. Dùng API ownership, `close()`, pool hoặc lifecycle manager; reference yếu chỉ có thể hỗ trợ metadata theo dõi nếu có lý do rõ ràng.

## 11. Checklist vận hành

- [ ] Đã xác định object có thể bị clear mà không làm sai nghiệp vụ.
- [ ] Đã phân biệt mục tiêu cache với metadata/liên kết phụ trợ.
- [ ] Đã hiểu khác biệt reachability của strong, soft và weak reference.
- [ ] Mọi lần `get()` đều xử lý trường hợp `null`.
- [ ] Kết quả `get()` được giữ trong biến mạnh trong lúc sử dụng.
- [ ] SoftReference không được dùng như TTL hoặc giới hạn cache.
- [ ] WeakReference/WeakHashMap không có đường tham chiếu mạnh ngược về referent/key.
- [ ] ReferenceQueue được xử lý nếu registry cần dọn reference object/metadata.
- [ ] Cleanup queue có giới hạn và tránh xóa nhầm entry mới.
- [ ] Listener và dữ liệu bắt buộc vẫn có ownership tường minh.
- [ ] File, socket, connection và native resource vẫn được đóng theo lifecycle riêng.
- [ ] Đã đo GC, heap, cache hit/miss, tải tái tạo và latency dưới memory pressure.

SoftReference và WeakReference là công cụ điều chỉnh reachability, không phải cơ chế quản lý bộ nhớ tự động cho toàn ứng dụng. SoftReference có thể giữ dữ liệu có thể tái tạo cho tới khi JVM cần bộ nhớ, nhưng thời điểm clear không xác định và không tạo ra cache có giới hạn. WeakReference phù hợp với metadata hoặc liên kết không được phép giữ object sống; ReferenceQueue giúp dọn cấu trúc phụ trợ sau khi reference bị clear. Hãy chọn theo semantics của dữ liệu, kiểm tra toàn bộ đồ thị tham chiếu và đo hành vi GC/tải lại trước khi đưa vào runtime.
