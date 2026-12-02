# Dùng JFR và chẩn đoán runtime để ưu tiên lộ trình thay thế `sun.misc.Unsafe`

> **Chương:** Cảnh báo `sun.misc.Unsafe`  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát những khả năng Java 24 còn có giá trị khi phát triển trên JDK mới, phân biệt tính năng chuẩn với cơ chế phụ thuộc phiên bản và lựa chọn cách kiểm thử, nâng cấp phù hợp.  
> **Cập nhật:** 29/11/2026. [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) được triển khai trong **JDK 24**. Những memory-access methods của `sun.misc.Unsafe` đã bị **deprecated for removal** từ JDK 23 ([JEP 471](https://openjdk.org/jeps/471)); **JDK 27 vẫn có chúng nhưng cảnh báo mặc định khi gọi**. Trên JDK 27, `--sun-misc-unsafe-memory-access=warn` vẫn là mặc định, **chưa tự động chuyển sang `deny`**. Bài này ưu tiên **công cụ chẩn đoán và API thay thế đang được hỗ trợ**; các API `Unsafe` cũ chỉ được nhắc để tìm và loại bỏ, không khuyến nghị viết code mới dựa vào chúng.

## 1. Bài toán: ứng dụng không gọi Unsafe nhưng vẫn có cảnh báo

Một service có thể không nhập `sun.misc.Unsafe` ở bất cứ class nào do nhóm phát triển viết, nhưng khi nâng từ JDK 21/23 lên JDK 24–27 lại xuất hiện thông báo như:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::objectFieldOffset has been called by
         example.library.internal.AtomicHelper (file:/.../some-library.jar)
WARNING: Please consider reporting this to the maintainers of class
         example.library.internal.AtomicHelper
WARNING: sun.misc.Unsafe::objectFieldOffset will be removed in a future release
```

Đây là **đầu ra minh họa**, không phải log lấy từ một dependency thật. JEP 498 giúp các nhóm phát hiện code trực tiếp hoặc **thư viện bắc cầu** dùng những thao tác đọc/ghi bộ nhớ không được hỗ trợ lâu dài.

Các câu hỏi quan trọng không chỉ là “làm sao tắt warning?” mà là:

1. **Method `Unsafe` nào đã chạy?** Ví dụ `getInt`, `putObject`, `compareAndSwapObject`, `objectFieldOffset` hoặc `allocateMemory`.
2. **Code nào thực hiện lệnh gọi?** Source của ứng dụng, một dependency, agent, plugin hoặc code được sinh động.
3. **Nhánh chạy đó có quan trọng không?** Startup, authentication, database, đường request nóng, background jobs, chức năng hiếm dùng.
4. **Nếu JVM bắt đầu từ chối thao tác**, chức năng nào hỏng, mức độ ảnh hưởng và phạm vi khách hàng thế nào?
5. **Có API thay thế chuẩn không?** Thường là `VarHandle` cho field/array trong Java heap và `MemorySegment`/`Arena` từ FFM cho off-heap.
6. **Đã kiểm tra bằng runtime/JFR/CI chưa?** Một bản sửa source không chứng minh mọi transitively dependent JAR đã bỏ `Unsafe`.

**Mục tiêu của bài:** xây **danh mục call sites có bằng chứng**, gán mức ưu tiên phù hợp, cập nhật/thay thế dependency hoặc code, rồi chứng minh hệ thống chạy được với chính sách `deny` trong các luồng kiểm thử quan trọng.

### 1.1. Đừng nhầm cảnh báo với lỗi ngay lập tức

Mặc định JDK 24–27, JVM **cho phép** memory-access methods `Unsafe` được gọi nhưng **in cảnh báo lần đầu**. Vì vậy ứng dụng có thể vẫn chạy bình thường hôm nay. Tuy nhiên, Java đã thông báo hướng **từ chối trong tương lai, rồi loại bỏ**; code đang phụ thuộc vào chúng có rủi ro nâng JDK, bảo trì và an toàn bộ nhớ.

Đổi sang `--sun-misc-unsafe-memory-access=allow` chỉ **ẩn cảnh báo**, **không sửa dependency**. Đây không phải tín hiệu rằng code hiện đã an toàn hoặc hỗ trợ tương lai.

## 2. Các mốc JDK: biết chính xác cái gì còn áp dụng

| JDK / mốc | Trạng thái | Ý nghĩa khi chẩn đoán hiện nay |
|---|---|---|
| **JDK 9** | [JEP 193](https://openjdk.org/jeps/193) giới thiệu `VarHandle`. | **Thay thế chuẩn** cho nhiều thao tác biến/field/array và atomic memory ordering. |
| **JDK 22** | [JEP 454](https://openjdk.org/jeps/454) chuẩn hóa FFM; JFR có event **`jdk.DeprecatedInvocation`**. | Có công cụ thay thế off-heap và cơ chế quan sát lời gọi JDK APIs deprecated for removal. |
| **JDK 23** | [JEP 471](https://openjdk.org/jeps/471): memory-access methods `Unsafe` bị deprecated for removal. | Compiler có thể cảnh báo; bắt đầu lập inventory dependency. |
| **JDK 24** | [JEP 498](https://openjdk.org/jeps/498): cảnh báo runtime về lời gọi `Unsafe` memory-access. | Mặc định `warn`, có thể dùng `debug`/`deny` để xác định và thử mức độ phụ thuộc. |
| **JDK 25–27** | Cơ chế cảnh báo và cờ kiểm soát vẫn hiện diện; Oracle Migration Guide JDK 27 tiếp tục yêu cầu di trú. | **Không** khẳng định các methods đã bị xóa hoặc mặc định `deny` ở JDK 27. Hãy chạy audit và đặt CI gate chủ động. |
| **Bản JDK tương lai** | Lộ trình dự kiến có thể chuyển sang `deny` mặc định rồi loại bỏ methods. | **Không chốt release** khi chưa có JEP/release note cuối cùng; xử lý từ bây giờ để không bị bất ngờ. |

**Phạm vi bị tác động:** JEP 498 nhắm vào **những memory-access methods của `sun.misc.Unsafe`** đã được đánh dấu terminally deprecated. Không suy ra rằng **mọi** method trong class `Unsafe` sẽ tạo cùng cảnh báo, hoặc rằng toàn bộ JDK `Unsafe` class đã bị xóa ngay trong JDK 24–27. Tra danh sách phương thức trong [JEP 471](https://openjdk.org/jeps/471) và Javadoc/JDK đích.

**Không có preview flag:** `--enable-preview` không thay đổi cảnh báo này; `--release 24` chỉ điều khiển target compile của source, **không quyết định** runtime nào sẽ chạy dependency.

## 3. Bốn chế độ `--sun-misc-unsafe-memory-access`

Đây là công tắc runtime được [Oracle JDK 27 java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) mô tả:

| Chế độ | Hành vi | Ứng dụng chẩn đoán |
|---|---|---|
| **`warn`** | Cho phép thao tác; **tối đa một cảnh báo** về lần đầu dùng một memory-access method trong JVM. | **Mặc định JDK 24–27**. Cảnh báo ban đầu cho biết có vấn đề, nhưng không liệt kê hết call sites. |
| **`debug`** | Vẫn cho phép; **in một dòng cảnh báo và stack trace cho từng lần sử dụng**. | Dùng ở **staging/test có thời gian giới hạn** để xác định code path và dependency gây ra. Có thể tạo log rất lớn. |
| **`deny`** | **Từ chối mỗi lần dùng** memory-access method bằng `UnsupportedOperationException`. | Dùng trong **CI, integration tests và canary có kiểm soát** để phát hiện chức năng sẽ hỏng khi quyền bị thu hẹp. |
| **`allow`** | Cho phép mà không cảnh báo. | Chỉ là **workaround tạm có hạn sử dụng** khi chưa kịp sửa; không đưa vào chiến lược dài hạn. |

Ví dụ lệnh:

```bash
# Xác nhận mặc định/cảnh báo của JDK đang chạy:
java --sun-misc-unsafe-memory-access=warn -jar service.jar

# Lấy stack trace từng lần sử dụng ở staging:
java --sun-misc-unsafe-memory-access=debug -jar service.jar

# Kiểm thử tương lai: đường gọi cũ sẽ ném UnsupportedOperationException:
java --sun-misc-unsafe-memory-access=deny -jar service.jar
```

**Không chuyển production sang `deny` đột ngột** nếu hệ thống chưa có phương án kiểm thử/canary và rollback: nhiều thư viện có thể chạm `Unsafe` ở startup hoặc những luồng ít chạy, dẫn đến lỗi liên tiếp. Nhưng **không trì hoãn việc test `deny`**: sự khác biệt giữa “chỉ in cảnh báo” và “từ chối” chính là rủi ro cần đánh giá.

### 3.1. Vì sao `warn` chưa đủ để lập danh sách?

JVM chỉ phát **tối đa một cảnh báo** ở chế độ `warn`. Khi có nhiều dependencies cùng dùng `Unsafe`, cảnh báo đầu tiên **không đại diện** toàn bộ những đường gọi còn lại. Ngược lại, `debug` thường cho nhiều stack traces, nhưng chính vì tần suất cao, **log volume có thể gây nhiễu hoặc vượt dung lượng** khi service nhận traffic lớn.

Vì vậy nên phối hợp:

```mermaid
flowchart LR
    A["warn: nhận biết vấn đề"] --> B["JFR startup: tìm call sites"]
    B --> C["debug: stack trace khi cần"]
    C --> D["Static scan: tìm dependencies khác"]
    D --> E["deny test: kiểm tra còn phụ thuộc không"]
```

## 4. JFR: sự kiện `jdk.DeprecatedInvocation` giúp được gì?

**Java Flight Recorder (JFR)** ghi các sự kiện có cấu trúc về hoạt động JVM. Từ JDK 22, event **`jdk.DeprecatedInvocation`** giúp nhận diện những lời gọi tới **JDK methods bị deprecated**, đặc biệt các method **deprecated for removal**.

Đối với chủ đề này, lọc các event có:

- **`method`** thuộc `sun.misc.Unsafe` và nằm trong nhóm memory-access đang deprecated;
- **`forRemoval = true`**;
- **`invocationTime`**: thời điểm ghi nhận lời gọi tương ứng;
- **`stackTrace`**: thông tin về **call site/caller**, giúp tìm thư viện hoặc module sở hữu mã gọi.

Không phải event nào mang tên `DeprecatedInvocation` cũng liên quan `Unsafe`. Ví dụ, một API Java SE khác cũng đã deprecated for removal có thể sinh event cùng loại. **Luôn lọc theo tên method và class** khi tổng hợp cho kế hoạch thay thế `Unsafe`.

### 4.1. Hạn chế cực quan trọng: JFR event không phải bộ đếm mọi lần gọi

Kỹ sư JFR của OpenJDK giải thích rằng event này “đi nhờ” quá trình **method resolution**. Trong interpreter, nó có thể chỉ ghi nhận **call site đầu tiên của một caller class với method cụ thể**; đường gọi đã JIT compile có thể cho mức bao phủ call site khác. Event chỉ ghi **một frame caller hữu ích**, không phải full-stack trace nhiều tầng.

Vì vậy:

1. **Số event không bằng số lần gọi `Unsafe`** — tuyệt đối không chuyển “12 events” thành “12 lần truy cập bộ nhớ”.
2. **Không thấy event chưa chứng minh không có code phụ thuộc**: workload chưa đi qua nhánh đó, recording không cấu hình đúng hoặc method đã resolve trước thời điểm ghi.
3. **Top caller frame không nhất thiết là module nghiệp vụ**: nó có thể là helper trong một thư viện. Cần nối lại với dependency tree và `debug` stack khi tìm chủ sở hữu.
4. Chỉ nên dùng event để lập **danh sách method/call site có bằng chứng**, kết hợp các phép đo khác để đánh giá tần suất, critical path và mức độ ảnh hưởng.

### 4.2. Hạn chế lúc khởi động: phải yêu cầu JFR từ khi JVM start

Release notes chính thức của JDK 22 về **JDK-8211238** nêu rằng, để ghi `jdk.DeprecatedInvocation` đáng tin cậy, phải truyền **`-XX:StartFlightRecording` ngay trên dòng lệnh khởi động JVM**. Chỉ dùng `jcmd PID JFR.start` **sau khi** process đã chạy có thể **không ghi các event này**, kể cả khi phiên recording vẫn hoạt động với những event JFR khác.

**Lý do thực hành:** đường gọi có thể đã được resolve và đi qua trước khi bắt đầu recording; phần nhận diện deprecated invocation có ràng buộc thiết lập ở startup. Khi audit `Unsafe`, ưu tiên **chạy lại một process staging bằng JFR ngay từ đầu**; không kết luận sạch chỉ vì một JFR được attach muộn không có event.

> **Giới hạn nguồn:** Đây là hành vi được Oracle mô tả trong release notes JDK 22 và là lưu ý phòng ngừa còn có giá trị khi xây quy trình audit trên JDK 24–27. Nếu một bản JDK tương lai cải thiện cơ chế ghi nhận, hãy xác minh bằng một positive-control test, không tự giả định attach muộn đã thay thế được recording startup.

## 5. Quy trình thu JFR trên JDK 24–27

### 5.1. Bắt đầu recording cùng ứng dụng

Lệnh dưới đây **không yêu cầu thêm dependency**; cần chạy bằng **JDK có JFR** và ứng dụng JAR thật, trên môi trường được phép thu dữ liệu:

```bash
java \
  --sun-misc-unsafe-memory-access=warn \
  -XX:StartFlightRecording=filename=unsafe-audit.jfr,dumponexit=true,settings=profile \
  -jar service.jar
```

**Cách sử dụng:** cho ứng dụng khởi động, chạy những API endpoints, background jobs và plugin paths đại diện, rồi **dừng bình thường** để JFR flush ra file. Nếu service không tự thoát, có thể chạy một recording với `duration=...` hoặc dump recording đã khởi động từ JVM startup bằng `jcmd PID JFR.dump filename=...`, với quyền vận hành phù hợp.

**Ghi chú:** Với event đặc biệt này, JFR được bật **ngay khi start JVM**. Việc sử dụng `jcmd JFR.dump` để **lấy dữ liệu của recording đã khởi động sẵn** khác hoàn toàn việc chỉ gọi `jcmd JFR.start` muộn.

### 5.2. Bật event chủ đích và kiểm tra settings

Để chỉ rõ event và giới hạn terminal deprecations khi thử nghiệm, có thể cấu hình **trực tiếp khi khởi động JVM**:

```bash
java \
  --sun-misc-unsafe-memory-access=warn \
  -XX:StartFlightRecording=filename=unsafe-audit.jfr,dumponexit=true,settings=profile,jdk.DeprecatedInvocation#enabled=true,jdk.DeprecatedInvocation#level=forRemoval \
  -jar service.jar
```

Trên các JDK hiện đại, setting `level=forRemoval` tập trung vào những phương thức đã bị đánh dấu sẽ loại bỏ. Trước khi triển khai trên nhiều vendors, dùng `jfr metadata --events jdk.DeprecatedInvocation` và tài liệu `jfr configure` để kiểm tra event type/settings được bản JDK thực hỗ trợ. Một số templates `default.jfc`/`profile.jfc` đã bật event này; khai báo tường minh giúp audit dễ kiểm tra hơn.

**Không chỉnh sửa trực tiếp cấu hình JFR đi kèm JDK.** Nếu cần tùy biến ổn định, tạo một file `.jfc` riêng bằng `jfr configure`, quản lý version trong pipeline và ghi rõ settings; event mặc định có thể được thay đổi bởi profile/vendor.

### 5.3. Đọc tệp recording

```bash
# Xem recording có event này không:
jfr summary unsafe-audit.jfr

# Chỉ in những event liên quan deprecated invocation:
jfr print --events jdk.DeprecatedInvocation unsafe-audit.jfr

# Dùng JSON nếu cần chuyển cho một parser nội bộ:
jfr print --json --events jdk.DeprecatedInvocation unsafe-audit.jfr

# Xem metadata/fields của event type, kể cả khi chưa có recording:
jfr metadata --events jdk.DeprecatedInvocation
```

Kết quả dạng text có thể tương tự:

```text
jdk.DeprecatedInvocation {
    method = sun.misc.Unsafe.objectFieldOffset(Field)
    invocationTime = 00:00:01.234
    forRemoval = true
    stackTrace = [
      example.library.internal.AtomicHelper.init() line: 42
      ...
    ]
}
```

Các timestamp, method signatures và stack frames trên là **ví dụ minh họa**. JFR có thể chứa event về những method JDK deprecated khác; khi phân tích `Unsafe`, lọc `method.getType().getName() == "sun.misc.Unsafe"` trước khi tạo backlog.

### 5.4. Vì sao `jfr print --stack-depth=100` không tạo thêm call stack?

`jfr print` có thể in tối đa số frames theo `--stack-depth`, nhưng bản thân event `jdk.DeprecatedInvocation` đã giới hạn thông tin caller mà nó lưu lại. **Tăng độ sâu khi hiển thị không tạo dữ liệu vốn không được recording lưu**. Cần full-stack để biết đường đi từ controller tới helper thì dùng **`--sun-misc-unsafe-memory-access=debug` ở staging**, không kỳ vọng JFR tự chứa mọi frame.

## 6. Ví dụ code Java đọc JFR và tổng hợp bằng chứng

Đây là ví dụ **dùng API JFR được hỗ trợ**, không gọi bất kỳ `sun.misc.Unsafe` method nào. Nó đọc recording **đã có**, tìm event `jdk.DeprecatedInvocation` trỏ tới class `sun.misc.Unsafe` rồi in danh sách method/caller phát hiện được.

File `UnsafeJfrAudit.java` — chạy với JDK 24+:

```java
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedMethod;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

public final class UnsafeJfrAudit {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java UnsafeJfrAudit <recording.jfr>");
        }

        // Gộp các event cùng (Unsafe method, caller) thành một dòng inventory.
        // Count là số JFR EVENT QUAN SÁT, KHÔNG phải số lời gọi thực tế.
        Map<String, Long> observedSites = new TreeMap<>();

        for (RecordedEvent event :
                RecordingFile.readAllEvents(Path.of(args[0]))) {
            if (!"jdk.DeprecatedInvocation".equals(
                    event.getEventType().getName())) {
                continue;
            }

            RecordedMethod callee = event.getValue("method");
            if (callee == null || callee.getType() == null
                    || !"sun.misc.Unsafe".equals(
                            callee.getType().getName())) {
                continue;
            }

            String caller = "<unknown-caller>";
            RecordedStackTrace trace = event.getStackTrace();
            if (trace != null && !trace.getFrames().isEmpty()) {
                RecordedMethod frameMethod =
                        trace.getFrames().get(0).getMethod();
                if (frameMethod != null && frameMethod.getType() != null) {
                    caller = frameMethod.getType().getName()
                            + "#" + frameMethod.getName();
                }
            }

            String key = "sun.misc.Unsafe#" + callee.getName()
                    + " <- " + caller;
            observedSites.merge(key, 1L, Long::sum);
        }

        if (observedSites.isEmpty()) {
            System.out.println(
                "Không có Unsafe event trong recording; "
                + "KHÔNG đồng nghĩa ứng dụng không dùng Unsafe.");
        } else {
            for (var entry : observedSites.entrySet()) {
                System.out.printf("events=%d | %s%n",
                        entry.getValue(), entry.getKey());
            }
        }
    }
}
```

Biên dịch và chạy:

```bash
javac --release 24 UnsafeJfrAudit.java
java UnsafeJfrAudit unsafe-audit.jfr
```

**Cách diễn giải kết quả:** Mỗi dòng là **một nhóm bằng chứng** về lời gọi deprecated method và caller được quan sát. Cột `events` chỉ là số records JFR trùng key, **không phải số lần thực thi method**. Vì recording có thể không chứa đầy đủ các call sites, phải nối dữ liệu này với static scan, `debug` và coverage tests.

**Giới hạn bộ nhớ:** `RecordingFile.readAllEvents(...)` tải **toàn bộ events** của recording vào bộ nhớ. Chỉ dùng cách này cho file thử nghiệm vừa phải; khi xử lý recording nhiều GB, dùng API `RecordingFile` theo kiểu streaming (đọc từng event) hoặc pipeline phân tích chuyên dụng để không tạo áp lực heap.

### 6.1. JFR không tự gán severity hoặc “owner team”

Class `example.library.internal.AtomicHelper` chỉ cho thấy caller. Muốn biết dependency nào sở hữu class, hãy tra:

- code source/JAR trong JVM warning (nếu được in);
- thông tin `class+load` của JVM, dependency tree của Maven/Gradle, hoặc SBOM;
- đường dependency transitively kéo JAR vào deployment;
- phiên bản hiện tại và bản thư viện thay thế/đã cập nhật.

Không tự quy mọi lỗi cho application developer chỉ vì warnings xuất hiện trong process của họ: **gốc kỹ thuật** có thể nằm ở dependency, nhưng nhóm sở hữu service vẫn phải chịu trách nhiệm theo dõi và cập nhật dependency đó trước deadline.

## 7. Chẩn đoán chi tiết bằng `debug` và runtime logs

### 7.1. Khi nào bật `debug`?

Sử dụng khi JFR cho biết có một helper dùng `Unsafe` nhưng chưa biết **controller/request/job** nào dẫn đến helper đó, hoặc cần lập danh sách đường gọi mà chế độ `warn` đã che đi.

```bash
# Chỉ chạy trên staging/QA với traffic đại diện và log được bảo vệ.
java --sun-misc-unsafe-memory-access=debug \
     -jar service.jar
```

Ở chế độ này JVM tiếp tục cho phép lời gọi nhưng in **stack trace cho từng lần sử dụng memory-access method**. Lần đầu có thể rất hữu ích; sau đó lưu lượng log lớn có thể ảnh hưởng CPU, I/O, chi phí lưu trữ và làm lộ những tên class/đường dẫn nhạy cảm. Vì vậy:

1. Đặt thời gian **ngắn có kiểm soát**; tránh chạy nhiều giờ trên hot path có hàng triệu Unsafe calls.
2. Tạo workload theo kịch bản để có thể gắn stack traces với endpoints, jobs hoặc luồng xử lý.
3. Lưu logs trong phạm vi bảo mật của đội; **redact** paths, usernames và metadata nhạy cảm khi tạo ticket.
4. Sau khi tìm được call sites, **tắt debug** và chuyển sang kiểm thử `deny`/JFR nhẹ hơn.

### 7.2. Lấy thông tin class loading/JAR chứa caller

Nếu warning chỉ cho biết tên class hoặc ứng dụng có nhiều bản JAR tương tự:

```bash
java \
  --sun-misc-unsafe-memory-access=warn \
  -Xlog:class+load=info:file=classload.log:uptime,level,tags \
  -jar service.jar
```

`-Xlog:class+load=info` ghi nơi class được load (nếu JVM/loader cung cấp thông tin), giúp ánh xạ **caller class → artifact/JAR**. Với custom class loaders hoặc code generated, nguồn có thể phức tạp hơn; kiểm tra runtime artifact và module graph, không chỉ grep tên JAR trên ổ đĩa.

Thông tin `class+load` là **chẩn đoán**; không phải công cụ tự động loại bỏ `Unsafe`. Trên service lớn, log có thể rất nhiều dòng, nên cấu hình đường dẫn/rotation và thu có kiểm soát.

### 7.3. `jcmd` kiểm tra đúng JVM, nhưng không biến JFR attach muộn thành đầy đủ

```bash
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 JFR.check

# Chỉ dùng khi recording đã được khởi động từ launch:
jcmd 12345 JFR.dump filename=unsafe-audit-runtime.jfr
```

**Thay `12345` bằng PID thực**, có quyền attach hợp lệ và đúng namespace/container. `VM.command_line` có thể lộ credentials nếu ứng dụng đưa secrets vào system properties; che giấu trước khi chia sẻ.

Với event `DeprecatedInvocation`, **khuyến nghị chạy JFR từ launch**. Nếu process hiện tại chưa được khởi động bằng `-XX:StartFlightRecording`, `JFR.start` lúc này không đủ để kết luận có hoặc không có Unsafe; cần plan restart staging với recording tường minh hoặc dùng `debug` trên một lượt chạy được kiểm soát.

## 8. Quét tĩnh: bổ sung bằng chứng mà JFR có thể chưa thấy

JFR phụ thuộc **code paths thật sự chạy**; static analysis có thể tìm reference trong classfiles chưa bao giờ được load trong bài test.

### 8.1. `jdeps --jdk-internals` tìm tham chiếu JDK internals

```bash
# Ví dụ chạy bằng JDK 27, dùng cùng JARs và dependencies như deployment.
jdeps --jdk-internals --multi-release 27 \
      --class-path "lib/*" app.jar
```

`jdeps` có thể nêu class hoặc JAR có liên kết tới JDK internal APIs, bao gồm những trường hợp sử dụng `sun.misc.Unsafe`. Nó **không** cho bạn biết chính xác phương thức nào đã chạy hoặc tần suất tại runtime; tham chiếu có thể ở dead code. Nếu JAR bị shade hoặc reflection che giấu đường phụ thuộc, cần kiểm tra bổ sung.

**Lưu ý dùng cho JDK 24:** Không lấy bộ `jdeps` JDK 24 rồi yêu cầu `--multi-release 27` nếu công cụ không hỗ trợ target đó; dùng **JDK tương ứng với target release**. Đối với module-path application, kiểm tra options `--module-path`/`--add-modules` và artifact thật của build.

### 8.2. `jdeprscan` và `javac -Xlint:removal` có giới hạn riêng

```bash
# Phát hiện các API Java SE deprecated for removal trong JAR đã build.
jdeprscan --for-removal --release 27 app.jar

# Khi có source code do nhóm sở hữu:
javac -Xlint:removal -Xlint:deprecation \
      --release 24 -d out src/example/App.java
```

Các lệnh ở đây là **mẫu minh họa**; file source và thư mục phải tồn tại, dependencies phải được cung cấp đúng nếu code cần compile/scan. **Không dựa vào `jdeprscan` một mình để tìm `sun.misc.Unsafe`**: công cụ chủ yếu quét **API thuộc Java SE**, trong khi `sun.misc.Unsafe` nằm ở `jdk.unsupported` và thuộc nhóm internal/unsupported. Kết hợp `jdeps --jdk-internals`, JFR, warning và `debug` mới có bức tranh phù hợp.

`javac` chỉ kiểm soát **source hiện được biên dịch**, không quét mọi third-party bytecode đã đóng gói; nó có thể phát deprecation warning cho chỗ dùng Unsafe trong source, nhưng không bảo đảm dependency sạch.

### 8.3. Lập dependency tree và SBOM

Từ tên class/JAR, hãy xác định **đường kéo vào ứng dụng**:

```text
service-app
  └── core-framework
        └── transport-runtime
              └── legacy-unsafe-helper
                    └── sun.misc.Unsafe::objectFieldOffset
```

Đây là cấu trúc **giả định** để trình bày một *transitive dependency*, không mô tả thư viện có thật. Lập bảng **artifact coordinates, version, module, owner, call site, phiên bản sửa được đề xuất**. Nếu class đã bị shade vào một “fat JAR”, vị trí class thực tế có thể không trùng với dependency Maven/Gradle ban đầu; cần tra build manifest/SBOM.

**Không sửa binary JAR của vendor bằng hex patch** để loại warning: thay vì thế cập nhật upstream, cấu hình dùng implementation an toàn đã được provider hỗ trợ, hoặc thay thư viện có phương án bảo trì rõ ràng.

## 9. Lập danh mục bằng chứng: không biến số event thành mức độ ưu tiên

Sử dụng một hàng cho **một (JDK method, caller, dependency, đường chạy)**. Ví dụ:

| Trường cần ghi | Ví dụ minh họa | Mục đích |
|---|---|---|
| **Runtime** | HotSpot JDK 27, Linux x64, build cụ thể | Phân biệt lỗi JVM, nền tảng và behavior mặc định. |
| **Unsafe method** | `sun.misc.Unsafe::objectFieldOffset` | Biết loại API cần di trú. |
| **Caller + artifact** | `example.bridge.AtomicHelper`, `bridge-x.y.jar` | Xác định nơi cần sửa hoặc nâng version. |
| **Nguồn phát hiện** | JFR, `debug` stack, `jdeps`, CI `deny` | Đánh giá độ tin cậy và khả năng tái hiện. |
| **Đường chạy** | Startup, endpoint thanh toán, batch tối | Xác định ảnh hưởng và cách test. |
| **Reachability** | Luôn chạy / có feature flag / chưa quan sát | Không giả định static reference là code thường xuyên chạy. |
| **Failure impact nếu deny** | Không startup / mất một chức năng / lỗi recoverable | Làm cơ sở phân mức ưu tiên. |
| **Khả năng kiểm soát** | Source đội sở hữu / thư viện vendor / shaded transitively | Quyết định remediation path. |
| **API thay thế** | `VarHandle` / FFM / phiên bản thư viện mới | Đề xuất cụ thể, tránh thay sai semantics. |
| **Test hiện có** | Startup smoke, integration, concurrency, load test | Bằng chứng đủ để đóng issue. |
| **Owner + deadline** | Nhóm phụ trách, target sprint/JDK | Tránh backlog “đã biết nhưng không ai sửa”. |

### 9.1. Phân biệt “evidence” và “estimated frequency”

- **JFR event:** chứng minh **một call site đã được ghi nhận** trong khoảng quan sát; **không chứng minh số lần thực thi**.
- **Debug stack trace:** cho thấy đường gọi khi thực thi; số dòng log chỉ phản ánh điều kiện cấu hình, workload và thời gian capture, **không phải throughput chuẩn hóa**.
- **Static scan:** cho thấy khả năng phụ thuộc, chưa chắc reachable.
- **`deny` test:** chứng minh một đường chạy **sẽ thất bại** khi method bị từ chối, nếu test đi qua đường đó.
- **Application metrics/JFR CPU, allocation:** đo tần suất/ảnh hưởng thực tế ở mức subsystem hoặc endpoint, **không tự cho biết chi phí riêng của Unsafe call**.

Để quyết định thứ tự sửa, ưu tiên **business impact + khả năng runtime chạm đường đó + mức khó thay thế**. Không xếp hạng “chỉ dựa vào có bao nhiêu DeprecatedInvocation events”.

## 10. Ma trận ưu tiên P0–P3 cho lộ trình thay thế

| Mức | Điều kiện gợi ý | Hành động |
|---|---|---|
| **P0 — Chặn nâng cấp** | `deny` làm **startup fail** hoặc luồng bảo mật/dữ liệu trọng yếu fail; không có fallback an toàn. | Tạo issue blocker; cập nhật dependency hoặc code ngay, test lại trước nâng runtime. |
| **P1 — Rủi ro cao** | Runtime thường dùng trong đường request nóng hoặc dữ liệu liên quan an toàn bộ nhớ; dependency có bản thay thế khả dụng. | Ưu tiên sprint gần nhất, cân nhắc canary và benchmark trước khi triển khai. |
| **P2 — Có khả năng ảnh hưởng, cần bằng chứng thêm** | Static scan có tham chiếu nhưng chưa thấy runtime, hoặc chỉ chạy ở optional feature / batch ít dùng. | Thêm integration tests và JFR debug có kiểm soát, lên lịch nâng phiên bản. |
| **P3 — Ít ảnh hưởng hiện tại, vẫn phải theo dõi** | Test fixture không ship production, code path đã bị vô hiệu có bằng chứng, hoặc thư viện đang có kế hoạch release bản sửa. | Theo dõi version/upstream, đặt due date và guard rails để không tái phát. |

### 10.1. Hai tình huống dễ ưu tiên sai

**Tình huống A:** Event JFR xuất hiện một lần ngay startup, nhưng phương thức thuộc authentication library và đường kiểm tra danh tính chạy mỗi request. **Không được xếp P3 chỉ vì event ít**. Gán P0/P1 theo ảnh hưởng khi `deny`, số luồng nghiệp vụ phụ thuộc và mức độ dễ thay thế.

**Tình huống B:** `jdeps` báo một thư viện cũ có tham chiếu `Unsafe` nhưng class đó nằm trong plugin không được load trong production. Có thể xếp P2 để kiểm tra/cắt bỏ dependency; chưa nên công bố ứng dụng “đang gọi Unsafe mỗi request” nếu chưa có bằng chứng.

### 10.2. Bảng quyết định “fix code hay upgrade dependency?”

| Nguồn lỗi | Cách xử lý ưu tiên | Điều cần xác minh |
|---|---|---|
| Code ứng dụng do nhóm sở hữu | Viết lại bằng `VarHandle`/FFM hoặc API cao cấp tương đương. | Semantics atomic, ordering, bounds, lifetime và performance. |
| Dependency có bản stable mới đã bỏ Unsafe | **Upgrade** version; không fork nếu không cần. | Tests, release notes, ABI/API compatibility và license. |
| Dependency transitively kéo bản cũ | Điều chỉnh dependency management, loại version xung đột. | Effective dependency graph và shaded classes. |
| Vendor chưa sửa | Tạo issue với stack/JFR evidence, yêu cầu roadmap. | Có thể dùng implementation khác hoặc thay thư viện. |
| Optional feature chưa dùng | Cô lập/loại dependency khỏi runtime artifact nếu an toàn. | Startup, packaging, fallback và tests trước/sau. |
| Agent/native integration | Kiểm tra vendor support trên JDK mới, phân biệt JNI/FFM restrictions. | Đừng dùng `--enable-native-access` để che vấn đề `sun.misc.Unsafe`. |

## 11. API thay thế chuẩn theo kiểu truy cập

JEP 471/JEP 498 khuyến nghị hai nhóm API **được hỗ trợ lâu dài**:

1. **`VarHandle`** (chuẩn từ JDK 9): thao tác field/array/atomic trên **Java-managed memory** với memory ordering được mô tả rõ.
2. **Foreign Function & Memory API (FFM)** (chuẩn từ JDK 22): `MemorySegment`, `Arena`, `ValueLayout` và các cơ chế quản lý **off-heap memory** với boundaries/lifetime tường minh.

| Việc `Unsafe` cũ thường làm | Hướng thay thế được hỗ trợ | Cần kiểm chứng |
|---|---|---|
| Đọc/ghi field Java object bằng offset | `VarHandle.get/set/getVolatile/setRelease/...` | Truy cập field hợp lệ, access control, memory order tương đương. |
| CAS hoặc atomic add cho field | `VarHandle.compareAndSet/compareAndExchange/getAndAdd` | Semantics return, expected value, weak/strong, ordering. |
| Truy cập phần tử array bằng base+scale | Array-element `VarHandle` hoặc API array chuẩn. | Type, index, bounds checking và throughput. |
| Đọc/ghi off-heap bằng address số nguyên | `Arena.allocate` + `MemorySegment.get/set` + `ValueLayout`. | Lifetime, bounds, alignment, endianness, ownership và close. |
| Copy vùng nhớ ngoài heap | `MemorySegment.copy(...)` khi source/destination được biểu diễn bằng segments hợp lệ. | Overlap, kích thước byte và vùng nhớ còn sống. |
| Tạo native callback/hàm | FFM `Linker/SymbolLookup` nếu phù hợp, hoặc JNI có kiểm soát. | **Restricted native access** và ABI; quyền này là vấn đề khác `Unsafe`. |
| Thao tác đồng bộ phức tạp | `java.util.concurrent`, `Atomic*` hoặc locks/VarHandle. | Không cần tự viết lock-free data structure nếu thư viện chuẩn đã đủ. |

**Đừng thay cơ học từng tên method** rồi mặc định đúng: `getObjectVolatile`, CAS, release/acquire và opaque accesses có semantics khác nhau. Một lỗi về memory order có thể chỉ lộ ra dưới concurrent load; việc “biên dịch được và không còn cảnh báo” chưa đủ.

## 12. Ví dụ hiện hành 1: `VarHandle` thay vì offset/Unsafe CAS

Ví dụ này dùng **API chuẩn**, không lấy đối tượng `Unsafe` và không dựa vào field offset:

File `CounterWithVarHandle.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class CounterWithVarHandle {
    private volatile int count;

    private static final VarHandle COUNT;
    static {
        try {
            COUNT = MethodHandles.lookup()
                    .findVarHandle(CounterWithVarHandle.class,
                            "count", int.class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public int increment() {
        int previous = (int) COUNT.getAndAdd(this, 1);
        return previous + 1;
    }

    public int current() {
        return (int) COUNT.getVolatile(this);
    }

    public static void main(String[] args) {
        var counter = new CounterWithVarHandle();
        System.out.println(counter.increment()); // 1
        System.out.println(counter.increment()); // 2
        System.out.println(counter.current());   // 2
    }
}
```

Biên dịch:

```bash
javac --release 24 CounterWithVarHandle.java
java --sun-misc-unsafe-memory-access=deny CounterWithVarHandle
```

Kết quả mong đợi:

```text
1
2
2
```

**Giải thích:** `getAndAdd` là phép đọc-cộng-ghi atomic của một `VarHandle`; field `volatile` giúp người đọc hiểu đây là state đa luồng, và `getVolatile` duy trì semantics đọc volatile. Trên các JDK hiện hành, HotSpot có thể tối ưu thao tác này bằng intrinsic/machine instructions thích hợp mà không cần ứng dụng gọi `Unsafe`. Khi di trú một cấu trúc lock-free phức tạp, cần kiểm tra linearizability, overflow, visibility và contention thực tế.

**Cẩn trọng về access control:** Với field `private` của **class khác**, dùng `MethodHandles.privateLookupIn(...)` trong những điều kiện module access phù hợp hoặc thiết kế accessor API được cho phép. Không mở mọi package bằng `--add-opens` một cách vô điều kiện.

## 13. Ví dụ hiện hành 2: FFM thay thế off-heap memory access

File `OffHeapWithArena.java`, dùng FFM chuẩn từ JDK 22:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class OffHeapWithArena {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment =
                    arena.allocate(ValueLayout.JAVA_LONG);

            segment.set(ValueLayout.JAVA_LONG, 0, 42L);
            long value = segment.get(ValueLayout.JAVA_LONG, 0);
            System.out.println("value=" + value);
        } // arena.close(): kết thúc lifetime của vùng nhớ được cấp phát
    }
}
```

Biên dịch/chạy:

```bash
javac --release 24 OffHeapWithArena.java
java --sun-misc-unsafe-memory-access=deny OffHeapWithArena
```

Kết quả:

```text
value=42
```

**Lợi ích:** `MemorySegment` cung cấp thông tin size/lifetime; `Arena` kiểm soát cấp phát/đóng vùng nhớ, giúp tránh nhiều lỗi raw-pointer điển hình. Với confined arena, phải tuân thủ thread confinement và không dùng segment sau khi arena đóng; JVM sẽ kiểm tra bounds/lifetime theo API.

**Không nhầm hai chính sách:** Các thao tác như `arena.allocate` và `segment.get/set` trong ví dụ an toàn này **không cần `--enable-native-access`**. Nếu chuyển sang FFM **restricted methods** như `Linker.downcallHandle(...)`, `SymbolLookup.libraryLookup(...)` hoặc `MemorySegment.reinterpret(...)`, cần đánh giá **quyền native-access theo module** riêng theo [JEP 472](https://openjdk.org/jeps/472). Cờ `--enable-native-access` **không vô hiệu hóa** cảnh báo/deny của `sun.misc.Unsafe`, và cờ `--sun-misc-unsafe-memory-access` **không cấp** quyền native cho FFM/JNI.

## 14. Tạo pipeline CI/CD để chứng minh đã hết phụ thuộc

### 14.1. Giai đoạn 1 — khám phá và lập baseline

```text
Build artifact + dependency lock/SBOM
       ↓
jdeps --jdk-internals
       ↓
JFR startup: jdk.DeprecatedInvocation
       ↓
Chạy workload startup + API + batch + plugin
       ↓
Nếu chưa rõ caller: debug stack có thời hạn
       ↓
Danh mục evidence và owner của từng dependency
```

Ghi rõ:

- JDK major/patch, JVM vendor, hệ điều hành và kiến trúc;
- artifact/source commit, dependency versions, framework/agent version;
- các endpoints/jobs được kích hoạt, tập dữ liệu test và coverage;
- JFR settings và đường lưu logs;
- cách ánh xạ caller → source/JAR → owner;
- phương án API thay thế và các regression tests cần thiết.

### 14.2. Giai đoạn 2 — sửa trực tiếp và nâng dependencies

Theo thứ tự ưu tiên:

1. **P0:** direct/indirect usage ở startup hoặc critical path khiến `deny` thất bại.
2. **P1:** thư viện không còn được bảo trì, code có quyền truy cập off-heap nguy hiểm hoặc endpoint hot path.
3. **P2:** code path ít xảy ra nhưng vẫn thuộc artifact sản phẩm.
4. **P3:** fixtures/tooling không ship runtime hoặc vấn đề đã có bản nâng cấp lên lịch rõ.

Sau mỗi thay đổi, chạy **unit/integration/concurrency tests**; không chỉ nhìn warning biến mất trong một lần startup. Đặc biệt các cấu trúc lock-free cần stress tests, timeout hợp lý và kiểm tra tính đúng nhiều luồng.

### 14.3. Giai đoạn 3 — gate `deny` trên JVM đích

```bash
# Chạy bằng đúng JDK đích và artifact sau khi đã nâng dependencies:
java \
  --sun-misc-unsafe-memory-access=deny \
  -jar service.jar
```

CI gate phải đi qua **những chức năng có khả năng chạm Unsafe**. Nếu `UnsupportedOperationException` xảy ra trong một thư viện, ghi stack/log và sửa dependency đó. Một lần `deny` thất bại sớm có thể ngăn những nhánh khác chạy, nên **sửa rồi chạy lại** đến khi các kịch bản quan trọng hoàn tất.

**Đóng issue** chỉ khi có bằng chứng:

- không còn findings theo static scans của artifact thực tế (hoặc findings còn tồn tại có lý do, chủ sở hữu và kế hoạch rõ);
- workload đại diện được chạy với `deny` và các tests đạt;
- JFR/debug ở bản mới không tìm thêm call sites liên quan;
- performance/correctness không suy giảm không chấp nhận được;
- có kiểm tra tự động ngăn dependency cũ bị kéo trở lại trong lần release sau.

**Không tuyên bố “100% sạch Unsafe” chỉ vì một recording rỗng**. Một dynamic call site hoặc plugin chỉ hoạt động trong production có thể chưa xuất hiện trong môi trường test.

### 14.4. Giai đoạn 4 — canary và rollback

Với service lớn, sau khi CI PASS cần canary có observability: startup, p95/p99, throughput, memory, GC pauses, native memory, error rates và số chức năng chạy qua. Đặt điều kiện rollback rõ ràng. **Không dùng `allow` để che tất cả cảnh báo như một biện pháp rollback mặc định**; nếu buộc dùng tạm, phải có owner, ticket, thời hạn và kế hoạch nâng dependency.

## 15. Tránh nhầm lẫn giữa JEP 498 với các cảnh báo JDK khác

| Hiện tượng/cờ | Chủ đề thực | Có xử lý bằng `--sun-misc-unsafe-memory-access` không? |
|---|---|---|
| `WARNING ... sun.misc.Unsafe::getInt/putObject/...` | **JEP 498**: memory-access methods `sun.misc.Unsafe` deprecated for removal. | **Đúng**, dùng `warn/debug/deny` để khảo sát, không dùng `allow` làm phương án sửa. |
| `WARNING ... native access` | **JEP 472**: JNI hoặc restricted FFM operations thiếu native access. | **Không.** Cấp hẹp bằng `--enable-native-access=...` và kiểm thử `--illegal-native-access=deny`. |
| `--add-opens`/`InaccessibleObjectException` | Deep reflection/JPMS encapsulation. | **Không.** Cần sửa code/reflection hoặc mở đúng package có chủ đích; không thay thế di trú Unsafe. |
| `UnsupportedOperationException` ở `deny` | Unsafe memory method bị JVM từ chối. | **Đúng**, tìm caller và sửa trước khi deploy ở chế độ tương đương. |
| `IllegalCallerException` ở native `deny` | Restricted JNI/FFM thiếu privilege. | **Không.** Đây là chính sách native-access theo module. |
| `IllegalAccessError` khi dùng JDK internal APIs khác | Module exports/access rules hoặc incompatible linking. | **Không nhất thiết** liên quan `sun.misc.Unsafe` memory calls. |
| `NoSuchMethodError` sau upgrade | Method đã mất hoặc binary mismatch. | **Không giải quyết bằng `allow`**; kiểm tra phiên bản bytecode/JAR/API. |
| `jfr summary` không có `DeprecatedInvocation` | Chưa được capture, chưa chạy code path hoặc không có calls. | **Chưa đủ kết luận**; xem JFR startup caveat, settings và static scan. |

**Phân biệt chính sách:** Native code có thể nguy hiểm, nhưng **JEP 472 và JEP 498 giải quyết hai nhóm API khác nhau**. Một ứng dụng vừa dùng JNI vừa gọi `Unsafe` có thể cần **hai kế hoạch di trú độc lập**.

## 16. Bảng tình huống và cách xử lý

| Tình huống | Giải thích đúng | Hướng điều tra |
|---|---|---|
| Chỉ có một warning ở startup | `warn` giới hạn tối đa một warning; còn thể nhiều call sites. | Thu JFR từ startup, dùng `debug` ở staging, quét dependencies. |
| JFR có hai events nhưng log debug hàng nghìn lần | Event không phải frequency counter; `debug` phát theo lần dùng. | Dùng events làm inventory, đo hot path bằng profiler/APM riêng. |
| JFR rỗng sau khi `jcmd JFR.start` lúc ứng dụng đã chạy | `DeprecatedInvocation` có yêu cầu setup lúc startup. | Restart staging với `-XX:StartFlightRecording`. |
| JFR báo `Unsafe` nhưng không thấy JAR | Stack có thể chỉ một caller frame, generated code/custom loader. | Bật `debug`/`class+load`, tra SBOM và CodeSource. |
| `jdeps` báo Unsafe nhưng test `deny` PASS | Code path chưa chạy hoặc không thuộc package được triển khai thực. | Tăng coverage, xác minh dependency runtime và plugin activation. |
| `jdeprscan` không báo Unsafe | Công cụ tập trung Java SE deprecations, Unsafe ở `jdk.unsupported`. | Dùng JFR, `jdeps --jdk-internals`, warning/debug. |
| Thay Unsafe bằng `VarHandle` nhưng counter lỗi dưới tải | Semantics ordering/CAS không tương đương hoặc code có race. | Stress test đa luồng, kiểm tra expected/set/acquire/release. |
| Thay off-heap bằng FFM nhưng gọi sau arena close | Lifetime bị JVM chặn, logic quản lý memory chưa phù hợp. | Thiết kế ownership và lifetime, thêm tests. |
| Thay FFM nhưng xuất hiện native access warning | Gọi restricted FFM method/FFI; đây là chính sách khác. | Kiểm tra JEP 472, cấp đúng module hoặc tránh restricted API. |
| Upstream chưa có bản sửa | Dependency vẫn cần hỗ trợ JDK hiện hành. | Mở issue với evidence, đánh giá alternative library và deadline. |
| `-Xlog:class+load` quá nhiều dữ liệu | Logging mọi class trong startup phức tạp rất lớn. | Giới hạn thời gian, rotation, kiểm tra paths và redaction. |
| Bật `debug` làm hệ thống chậm | In stack cho mỗi Unsafe call có chi phí CPU/log I/O. | Chỉ dùng test/staging, sampling workload nhỏ, tắt sau phân tích. |
| CI chạy `deny` thành công nhưng production vẫn warn | Artifact/agent/plugin/runtime flags khác CI hoặc nhánh chưa được test. | Diff image digest, deps, traffic coverage, startup args và agents. |
| Mặc định JDK 27 còn `warn` | Đúng theo Oracle JDK 27 java launcher. | Vẫn chủ động `deny` để chuẩn bị cho lần siết sau, không đoán release. |

## 17. Checklist công việc có thể đưa vào PR

```text
[ ] Ghi JVM vendor, version, patch, OS/CPU và artifact digest thực tế.
[ ] Chạy JFR từ JVM startup, không chỉ attach JFR.start muộn.
[ ] Xác nhận event jdk.DeprecatedInvocation bật và có settings phù hợp.
[ ] Đọc JFR, lọc method thuộc sun.misc.Unsafe, không xem event count là calls.
[ ] Bổ sung debug stack và class+load có kiểm soát khi thiếu attribution.
[ ] Quét jdeps --jdk-internals, đối chiếu transitive deps/SBOM.
[ ] Biết giới hạn của jdeprscan và các static scans.
[ ] Lập danh mục method, caller, dependency, owner, critical path và tests.
[ ] Gán P0/P1/P2/P3 theo deny impact + reachability, không theo event count.
[ ] Ưu tiên upgrade dependency có bản sửa được hỗ trợ.
[ ] Với code tự sở hữu, dùng VarHandle/FFM hoặc concurrency APIs chuẩn.
[ ] Kiểm tra memory ordering, bounds, lifetime và concurrency correctness.
[ ] Chạy --sun-misc-unsafe-memory-access=deny trên CI/integration.
[ ] Lặp lại test sau mỗi fix để phát hiện nhánh bị che bởi lỗi trước.
[ ] Kiểm thử canary: p99, CPU, memory, throughput và business correctness.
[ ] Redact JFR/logs/JVM args trước khi chia sẻ, bảo vệ files artifact.
[ ] Có rollback và deadline cho ngoại lệ chưa sửa.
[ ] Ngăn dependency cũ tái xuất hiện trong những bản build sau.
```

### 17.1. Tiêu chí đóng ticket

Một ticket thay thế `Unsafe` được coi hoàn thành khi:

1. **Có owner và nguyên nhân**: tên class/call site, artifact/version, mã nguồn hoặc đường dependency.
2. **Có biện pháp sửa thật**: đổi sang API chuẩn, upgrade dependency, gỡ thư viện không dùng hoặc thay vendor.
3. **Có bằng chứng test `deny`** cho các luồng áp dụng; không tự động coi warning đã tắt là thành công.
4. **Không có regression** được ghi nhận ở tính đúng, concurrency, memory safety hoặc latency tại workload mục tiêu.
5. **Có guard rail** kiểm tra JDK/dependency changes, và các ngoại lệ còn lại được theo dõi có thời hạn.

## 18. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài 1 — Mặc định JDK 27:** Vì sao phát biểu “JDK 27 đã xóa `sun.misc.Unsafe`, không thể chạy code cũ” là sai? Hãy phân biệt **deprecated for removal**, **cảnh báo mặc định**, **`deny` tường minh** và **loại bỏ method trong tương lai**.

**Bài 2 — JFR khởi động:** Tạo lệnh chạy `service.jar` với `-XX:StartFlightRecording` và `--sun-misc-unsafe-memory-access=warn`. Vì sao chỉ gọi `jcmd JFR.start` sau 5 phút có thể cho kết quả thiếu?

**Bài 3 — Số event:** Một recording có 4 `jdk.DeprecatedInvocation` trỏ tới `sun.misc.Unsafe`, trong khi debugger ghi hàng nghìn lines. Tại sao không thể kết luận chỉ có 4 lần sử dụng Unsafe?

**Bài 4 — Gán owner:** JFR cho caller `example.transport.AtomicHelper`, `jdeps` cho thấy `transport-runtime.jar`, dependency tree chỉ ra một framework transitively kéo artifact này. Hãy xác định owner của việc nâng version, cách kiểm tra upstream đã sửa và acceptance criteria.

**Bài 5 — Phân loại ưu tiên:** Một thư viện có một event ở startup và `deny` làm cả service không khởi động. Xếp P0 hay P3? **Gợi ý:** tác động kinh doanh/khả năng chạy quan trọng hơn số event.

**Bài 6 — VarHandle:** Chạy `CounterWithVarHandle`, giải thích khác nhau giữa `getAndAdd` và một cặp `get`/`set` không atomic. Viết test nhiều threads và xem kết quả cuối.

**Bài 7 — FFM:** Chạy `OffHeapWithArena`, sau đó thử truy cập `segment` **sau khi arena đã đóng** trong một test riêng. Vì sao đó là cơ chế bảo vệ hữu ích hơn raw memory address?

**Bài 8 — Hai chính sách:** Một ứng dụng thay `Unsafe.allocateMemory` bằng FFM nhưng gọi `Linker.downcallHandle`. Vì sao có thể không còn Unsafe warning mà vẫn cần `--enable-native-access=<module>`?

**Bài 9 — CI âm tính giả:** `jdeps --jdk-internals` không tìm thấy gì và `deny` test PASS, nhưng production vẫn warning do plugin loader. Đề xuất cách kiểm thử dynamic plugins, startup flags, agent injection và có thể thu JFR/debug ở staging.

**Bài 10 — Kế hoạch migration:** Cho ba findings: (A) `Unsafe` trong auth library làm startup fail ở `deny`, (B) `Unsafe` trong async transport hot path, có bản dependency mới đã sửa, (C) tham chiếu tĩnh trong test-only fixture không ship production. Gán mức P0–P3, remediation, owner và bằng chứng test.

## 19. Kết luận: quy trình nên áp dụng đến JDK hiện nay

**JEP 498 không buộc người học tắt một cảnh báo để tiếp tục phát triển; nó báo trước một vấn đề tương thích phải giải quyết.** Trên **JDK 24–27**, `sun.misc.Unsafe` memory-access methods đã deprecated for removal và **mặc định cảnh báo** khi được sử dụng, chưa mặc định từ chối trên JDK 27. Để nâng cấp bền vững, phải biết **phương thức nào đang được gọi**, **dependency nào sở hữu call site**, và **tác động nếu `deny`**.

**JFR `jdk.DeprecatedInvocation`** là công cụ inventory có cấu trúc, đặc biệt khi **khởi động recording cùng JVM**; nó **không** thay thế full-stack `debug`, không phải tần suất gọi và có thể bỏ sót các nhánh chưa thực thi. Kết hợp nó với `jdeps --jdk-internals`, class-loading logs, SBOM và CI `--sun-misc-unsafe-memory-access=deny`. Ưu tiên P0/P1 theo startup, critical path, an toàn dữ liệu và khả năng nâng cấp, không theo số sự kiện.

**Hướng thay thế hiện hành** là `VarHandle` cho truy cập field/array/atomic, **FFM `MemorySegment`/`Arena`** cho off-heap và các APIs đồng thời tiêu chuẩn thay vì tự viết primitives bằng `Unsafe`. Chỉ coi việc sửa hoàn tất khi **đúng semantics, có test concurrency/lifetime và CI chạy `deny` qua các paths quan trọng**. `allow`, `--add-opens` hoặc quyền native access không phải biện pháp sửa lỗi `sun.misc.Unsafe`.

## 20. Nguồn chính thức và hướng đọc tiếp

1. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — cảnh báo từ JDK 24, flags `allow/warn/debug/deny` và mục tiêu nâng cấp.
2. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — danh sách phương thức, lý do loại bỏ và các API thay thế.
3. [Oracle — JDK 24 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — mốc cảnh báo runtime JDK 24.
4. [Oracle — Java SE 27: The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `--sun-misc-unsafe-memory-access` và mặc định `warn` còn hiệu lực.
5. [Oracle — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — kế hoạch bỏ `sun.misc.Unsafe`, khuyến nghị VarHandle/FFM.
6. [Oracle — JDK 22 Consolidated Release Notes, JDK-8211238](https://www.oracle.com/java/technologies/javase/22all-relnotes.html) — sự kiện `jdk.DeprecatedInvocation` và giới hạn recording phải được bật khi JVM startup.
7. [Erik Gahlin (OpenJDK JFR) — Deprecated Event](https://egahlin.github.io/2024/05/31/deprecated-event.html) — trường `method`/`forRemoval`/`stackTrace`, giới hạn chỉ một caller frame, interpreter/JIT call sites.
8. [Oracle — Java SE 27: jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — `jfr print --events`, `jfr metadata`, `jfr summary`.
9. [Oracle — Java SE 27: jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.command_line`, `VM.flags`, `JFR.check`, `JFR.dump`.
10. [Oracle — Java SE 27: JFR Configuration](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html) — `default.jfc`/`profile.jfc`, custom settings và overhead.
11. [OpenJDK — JEP 193: Variable Handles](https://openjdk.org/jeps/193) và [Oracle — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — replacement cho field/array/atomic accesses.
12. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM chuẩn từ JDK 22.
13. [Oracle — Arena (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) và [MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — quản lý foreign memory có bounds và lifetime.
14. [Oracle — Java SE 27: jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — tìm JDK internal dependencies.
15. [Oracle — Java SE 27: jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — quét deprecated Java SE APIs, giới hạn khi quét `sun.misc.Unsafe` trong `jdk.unsupported`.
16. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — native access permissions là cơ chế **khác** chính sách `Unsafe`.
17. [Inside.java — Peaceful and Bright Future of Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/) — quan hệ giữa cảnh báo Unsafe, JFR và việc chuyển sang các API hiện hành.

> **Phạm vi kiểm chứng:** Các lệnh dựa trên JVM/JDK cụ thể, cần chạy ở đúng môi trường được phép và bảo vệ JFR/log artifacts. Không suy ra production sạch chỉ từ một warning, một JFR rỗng hay một CI smoke test ngắn. Đây là bước **viết nội dung STEP 4**, chưa phải vòng Content QA chuyên môn STEP 6 hoặc benchmark trên hệ thống sản phẩm.
