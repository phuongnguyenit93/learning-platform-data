# Quan hệ giữa AOT cache, CDS, JIT và quá trình khởi động

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Nạp và liên kết lớp AOT.
>
> **Mục tiêu:** giải thích AOT cache của JEP 483 xây dựng trên Class Data Sharing (CDS) như thế nào, phần việc còn lại của JVM/JIT trong lúc chạy, cách tạo và kiểm chứng cache trên JDK 24, và cách chọn quy trình mới trên JDK 25–27 mà không dùng hướng dẫn đã lỗi thời.

**Thông tin phiên bản (29/11/2026):** **JEP 483 — Ahead-of-Time Class Loading & Linking** là tính năng HotSpot chính thức được đưa vào **JDK 24**. AOT cache của JEP 483 lưu thông tin về **lớp đã nạp và liên kết**, cùng một số **đối tượng heap có thể lưu trước**, giúp giảm công việc trong lúc khởi động. **Nó không phải Native Image và không thay thế JIT compiler.** JDK 25 bổ sung **JEP 514** (tạo cache bằng lệnh đơn giản hơn) và **JEP 515** (lưu profile method để JIT tối ưu sớm hơn). JDK 26 có **JEP 516**, mở rộng AOT object caching cho mọi garbage collector, gồm ZGC. Các điểm cốt lõi này vẫn phù hợp khi sử dụng JDK mới hiện nay.

## 1. Bốn hoạt động dễ bị gọi chung là “AOT”

| Khái niệm | Thực hiện khi nào? | Kết quả chính | Điều không nên suy diễn |
| --- | --- | --- | --- |
| **Nạp, liên kết lớp bình thường** | JVM đang chạy | Đọc bytecode, tạo metadata, verify/prepare/resolve khi phù hợp | Không phải mọi lớp đều được nạp trước `main` |
| **CDS — Class Data Sharing** | Tạo archive trước rồi dùng lại lúc JVM chạy | Chia sẻ thông tin lớp đã được xử lý từ trước trong archive; giảm chi phí nạp và một phần bộ nhớ | Không có nghĩa mọi dependency của ứng dụng đã được link sẵn |
| **AOT cache của JEP 483** | Training → tạo cache → chạy bằng cache | Dựa trên nền tảng CDS và bổ sung **loaded/linked class state** từ lần training | Không phải mã máy native đã được compile hoàn toàn |
| **JIT — Just-in-Time compiler** | Khi JVM vận hành và có dữ liệu thực thi | Biên dịch/tối ưu các method thành mã máy phù hợp tải đang chạy | Không mất đi chỉ vì có AOT cache |
| **Native-image AOT compiler** | Build riêng thành native executable (công cụ khác) | Executable mã máy và mô hình runtime riêng | Không phải cơ chế `-XX:AOTCache` của HotSpot JDK 24 |

**Điểm tựa:** trong HotSpot của JDK 24, “AOT” ở JEP 483 nghĩa là **đưa một số công việc khởi động lớp về trước lúc triển khai**, không có nghĩa biên dịch Java source thành một binary không cần JVM.

Một pipeline thời gian đơn giản:

```text
Trước production                           Trong production
────────────────────────────────────────    ─────────────────────────────────────
Build .class/.jar                            Bắt đầu java process
       │                                             │
       ├─ Training run: nạp và chạy app             │
       │          │                                  │
       │          └─ tạo AOT configuration          │
       │                                             │
       ├─ Assembly: tạo file .aot                    │
       │          │                                  │
       └───────── .aot ─────────────── deploy ──────┤
                                                     │
                                    JVM đọc AOT cache tương thích
                                                     │
                                      Metadata lớp đã có sẵn
                                                     │
                                       Khởi tạo cần thiết, main
                                                     │
                                  Thực hiện bytecode / chạy JIT
                                                     │
                                     Xử lý request và warmup
```

Sơ đồ không bảo đảm **mọi lớp** hay **mọi thao tác** được tải từ cache. Cache chỉ chứa những phần được ghi nhận và được phép tái sử dụng; JVM vẫn có thể nạp, liên kết và tối ưu phần còn lại theo cách bình thường.

## 2. Phân biệt “loading”, “linking”, “initialization” và “compilation”

Một class Java không chuyển từ file `.class` thành “sẵn sàng” trong một bước duy nhất.

1. **Loading:** tìm bytecode và tạo biểu diễn `Class` trong JVM cho class loader tương ứng.
2. **Linking:** gồm **verification** (kiểm tra định dạng/tính an toàn), **preparation** (chuẩn bị trạng thái tĩnh ban đầu) và **resolution** của các symbolic references khi thích hợp; một số resolution có thể trì hoãn cho đến khi thực sự cần.
3. **Initialization:** thực thi class initialization logic, như các static field initializers và `static { ... }`, theo đúng điều kiện/kỷ luật khởi tạo của ngôn ngữ.
4. **Execution / JIT compilation:** JVM chạy bytecode hoặc mã máy đã được JIT biên dịch và tiếp tục tối ưu dựa trên đặc điểm thực tế.

AOT cache của JEP 483 tập trung giảm công việc **loading và linking** vốn lặp lại giữa những lần khởi động có cùng cấu hình. Nó **không cho phép tùy tiện thực thi trước các static initializer có side effect** rồi bỏ qua side effect ở production.

```java
class Config {
    static final String VALUE = loadFromEnvironment();

    static String loadFromEnvironment() {
        // Hành vi phụ thuộc môi trường của process đang chạy.
        return System.getenv().getOrDefault("MODE", "default");
    }
}
```

Đừng giả định `Config.VALUE` sẽ được “đóng băng” theo biến môi trường của training run trong cache. Điều JVM có thể lưu an toàn phụ thuộc cơ chế và quy tắc tương thích; **phải kiểm thử class initialization và cấu hình ở runtime thật**. AOT cache là tối ưu khả năng khởi động, không phải cách đóng gói cấu hình hoặc snapshot mọi heap object của ứng dụng.

### 2.1. Phân biệt loaded/linked class và “đã chạy main”

`-XX:AOTMode=record` là **một lần chạy ứng dụng thật** để quan sát những lớp/code path được đụng đến. `-XX:AOTMode=create` trong JDK 24 **chỉ lắp ráp cache**, không chạy `main` của ứng dụng lần nữa. Khi production khởi động với cache, ứng dụng **vẫn chạy lại bình thường** từ `main` và thực hiện hành vi nghiệp vụ của lần chạy đó.

Điều này tránh hai nhầm lẫn lớn:

- “Đã training thì production không còn chạy constructor/static logic”: **sai**.
- “Chỉ cần đưa JAR vào cache mà không chạy đường khởi động cần tối ưu”: **không đủ**, vì training có tính quan sát.

## 3. CDS là nền tảng kỹ thuật của AOT cache

**Class Data Sharing (CDS)** đã tồn tại trước JDK 24: HotSpot có thể dùng archive chứa thông tin lớp đã được xử lý trước, giảm việc phân tích/cấu trúc lớp lặp lại và có thể chia sẻ một số trang memory giữa JVM processes. **Application CDS (AppCDS)** mở rộng ý tưởng tới lớp ứng dụng.

JEP 483 **phát triển trên hạ tầng CDS**, đưa thêm kết quả của việc **linking** và các tối ưu khởi động khác vào **AOT cache**. Vì vậy khi xem log và hướng dẫn JDK 24 có thể gặp cùng những khái niệm “CDS”, “shared archive”, “archived heap objects” và “AOT cache”. Chúng liên quan nhưng không nên coi là các tên đồng nghĩa tuyệt đối.

| Hạng mục | CDS truyền thống | AOT cache JDK 24 (JEP 483) |
| --- | --- | --- |
| Tư tưởng chính | Lưu và chia sẻ metadata đã xử lý từ trước | Nâng mức xử lý trước: nạp/liên kết những lớp ứng dụng được ghi nhận |
| Dữ liệu vào | Archive và tập lớp theo phương thức CDS | **Training run** của cùng ứng dụng, sau đó lắp ráp cache |
| File thường gặp | `.jsa` | Configuration `.aotconfig`, cache `.aot` |
| Cách dùng | Tùy chọn `-Xshare`, `SharedArchiveFile`... | `-XX:AOTMode`, `-XX:AOTConfiguration`, `-XX:AOTCache` |
| Ứng dụng còn chạy JIT? | Có | Có |
| Tối ưu hóa luôn chắc chắn tăng tốc? | Không | Không; phụ thuộc workload, cache hit và chi phí |
| Dùng cache không khớp app/JDK/OS? | Bị hạn chế bởi hợp đồng archive | **Phải tạo lại** theo tập ràng buộc AOT |

**Khuyến nghị hiện hành:** trên JDK 24+ khi mục tiêu là AOT class loading/linking của Leyden, hãy bắt đầu với **quy trình AOT cache chính thức**. Không cần viết một workflow mới dựa trên các cờ CDS cũ như `-XX:DumpLoadedClassList`, `-Xshare:dump`, `-XX:ArchiveClassesAtExit` để mô phỏng JEP 483. Các cờ CDS vẫn có phạm vi dùng riêng, nhưng **không thay thế đầy đủ AOT class linking**.

## 4. JIT tiếp tục làm việc sau khi dùng AOT cache

Trong cùng một lần chạy production:

```text
     JVM startup
        │
        ├── AOT cache: giảm nạp/liên kết lớp đã ghi nhận
        │
        ├── Interpreter / JVM thực thi code được yêu cầu
        │
        ├── JIT xem dữ liệu thực thi và quyết định tối ưu method
        │
        └── Warmup → ổn định throughput/latency
```

JIT compiler (ví dụ C1/C2 trong HotSpot) còn có vai trò chọn cách tối ưu dựa trên **profile và điều kiện tải thực**: nhánh thường đi, các loại object gặp nhiều, khả năng inline, v.v. AOT class loading/linking **không tự cung cấp mã máy tối ưu cho mọi method** và không loại bỏ nhu cầu warmup.

Sự khác biệt theo JDK:

| JDK | Khả năng AOT chính | Quan hệ với JIT |
| --- | --- | --- |
| **24 — JEP 483** | Class loading/linking và một số cached heap objects | JIT tiếp tục thu thập profile và biên dịch lúc chạy |
| **25 — JEP 514** | Câu lệnh tạo cache một bước thuận tiện hơn | Không tự biến AOT cache thành native image |
| **25 — JEP 515** | **Method-execution profiles** được ghi trong cache từ training | JIT có thể bắt đầu tối ưu sớm hơn nhờ profile đã thu thập |
| **26 — JEP 516** | Cached objects dùng được với **mọi GC**, kể cả ZGC | Cải thiện phạm vi dùng cache; JIT vẫn tồn tại |
| **27** | Kế thừa các cơ chế AOT hiện hành, kiểm tra lệnh JDK 27 | Vẫn phải đo startup/warmup riêng; không giả định mọi method đã AOT-compile |

**Tránh nhầm “AOT method profiling” với “AOT native code compilation”.** JEP 515 dùng profile **để JIT biên dịch sớm hơn**, không có nghĩa mọi method đã được chuyển thành mã máy trong file cache từ JDK 25. Các đề xuất lưu native compiled methods thuộc giai đoạn phát triển khác và phải được kiểm chứng theo **release đã phát hành**, không gán nhầm cho JEP 483.

## 5. Quy trình chuẩn **JDK 24**: training → assembly → production

Để tránh phụ thuộc framework, dùng chương trình tự chứa `StartupDemo.java`:

```java
public class StartupDemo {
    static final class Parser {
        static int parse(String input) {
            return Integer.parseInt(input);
        }
    }

    static final class Reporter {
        static String report(int n) {
            return "Result = " + (n * 2);
        }
    }

    public static void main(String[] args) {
        System.out.println(Reporter.report(Parser.parse("21")));
    }
}
```

Tạo file Java này trong thư mục thực hành tùy chọn. **Các lệnh sau chạy bằng JDK 24**, với working directory chứa `StartupDemo.class`:

```bash
java --version
javac --release 24 StartupDemo.java
```

### 5.1. Pha 1 — `record`: chạy ứng dụng để ghi nhận lớp

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=demo.aotconfig \
     -cp . StartupDemo
```

Trong pha này:

- Ứng dụng **thực sự chạy** và in `Result = 42`.
- JVM ghi dữ liệu lớp/đường khởi động quan sát được vào `demo.aotconfig`.
- File `.aotconfig` là **đầu vào cho bước lắp ráp**, không phải cache đã sẵn sàng để production dùng.
- Những class chỉ được dùng trong các nhánh không đi qua ở training **có thể không được đưa vào cache**. Điều này thường gây giảm lợi ích, không làm thay đổi việc code đó vẫn phải hoạt động khi production cần.

Đối với server chạy vô hạn, cần thiết kế **đường training có thể kết thúc**: khởi động, đi qua những request/route quan trọng, sau đó shutdown sạch. Nếu app không kết thúc thì bước tạo file configuration chưa hoàn tất như mong muốn. Không chạy “training trên traffic production” mà không kiểm soát dữ liệu nhạy cảm, quyền truy cập và tác động của side effect.

### 5.2. Pha 2 — `create`: lắp ráp file `.aot`

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=demo.aotconfig \
     -XX:AOTCache=demo.aot \
     -cp . StartupDemo
```

Pha `create` dùng configuration đã tạo để xây `demo.aot`; **không thực thi chương trình như một lượt `main` bình thường**. Cần giữ đúng classpath, main class, module settings và phần cấu hình JVM tương ứng để lắp ráp cache hợp lệ.

Sau khi tạo thành công, `demo.aot` là **artifact có thể triển khai** cùng ứng dụng thích hợp. Không giả định file `.aotconfig` trung gian phải được đóng gói vào production image.

### 5.3. Pha 3 — chạy production bằng cache

```bash
java -XX:AOTCache=demo.aot -cp . StartupDemo
```

JVM cố đọc `demo.aot` để dùng những thông tin khởi động sẵn có. Chương trình vẫn in:

```text
Result = 42
```

Để thấy thông tin archive/cache trên **JDK 24**, bật Unified Logging cho CDS:

```bash
java -Xlog:cds -XX:AOTCache=demo.aot -cp . StartupDemo
```

`-Xlog:cds` giúp xác minh runtime thực sự sử dụng AOT/CDS archive hay phải fallback. **Một kết quả `Result = 42` không chứng minh cache đã được tải**, vì ứng dụng cũng chạy được khi không có cache.

### 5.4. `auto` và `on` có ý nghĩa khác nhau

**Theo tài liệu `java` JDK 24:**

- Khi chỉ đặt `-XX:AOTCache=demo.aot`, mode mặc định là **`auto`**.
- `auto`: nếu cache không dùng được do thiếu file, sai phiên bản, không khớp options..., JVM tiếp tục chạy **không dùng cache**. Đây là lựa chọn thân thiện cho nhiều môi trường production.
- `on`: yêu cầu cache hợp lệ; nếu không load được thì JVM báo lỗi và **dừng khởi động**, hữu ích cho kiểm thử “fail fast”.
- `off`: tắt sử dụng AOT cache; dùng để đối chứng khi đo.

```bash
# Kiểm tra cache hợp lệ một cách nghiêm ngặt trong môi trường thử nghiệm JDK 24.
java -XX:AOTMode=on -XX:AOTCache=demo.aot -cp . StartupDemo

# Đối chứng không dùng cache.
java -XX:AOTMode=off -cp . StartupDemo
```

Không bật chế độ bắt buộc tải cache trên production mà chưa thiết kế phương án fallback: một flag giám sát, Java agent, JDK update hoặc sự thay đổi classpath có thể khiến quá trình khởi động thất bại. **Tên và giá trị `AOTMode` có thể thay đổi ở JDK về sau**; trên JDK đích dùng `java -XX:+PrintFlagsFinal` hoặc tài liệu `java` tương ứng, không áp đặt cách diễn đạt của bản 24 cho mọi bản sau.

## 6. Từ **JDK 25**: lệnh tạo cache thuận tiện hơn

**JEP 514 — Ahead-of-Time Command-Line Ergonomics** đưa vào `-XX:AOTCacheOutput=...`. Với JDK 25+, có thể tạo cache bằng **một lệnh** thay vì trực tiếp điều khiển `record` rồi `create`:

```bash
# Dùng JDK 25 hoặc mới hơn có hỗ trợ option này.
java -XX:AOTCacheOutput=demo.aot -cp . StartupDemo

# Ở lần chạy production:
java -XX:AOTCache=demo.aot -cp . StartupDemo
```

**Không chạy lệnh `-XX:AOTCacheOutput` trên JDK 24**; tùy chọn này được thêm **từ JDK 25**, nên nếu muốn thực hành đúng Java 24 vẫn dùng ba pha ở mục 5.

Lệnh một bước **không làm mất các điều kiện kỹ thuật**. Bên trong, JVM/launcher vẫn phải thực hiện công việc ghi nhận và tạo artifact, và training vẫn phải đi qua đường ứng dụng có tính đại diện. Cách tạo cache hai lệnh của JDK 24 **tiếp tục được hỗ trợ ở JDK 25**, hữu ích khi môi trường cần kiểm soát riêng training workload, checkpoint, shutdown hoặc build pipeline.

### 6.1. Lợi ích của AOT profile trong JDK 25

Với **JEP 515**, lần training có thể ghi lại **method execution profiles** vào cache. Ở những lần khởi động sau, JIT đã có gợi ý hữu ích và có thể biên dịch các method nóng sớm hơn so với phải chờ thu thập hoàn toàn từ đầu.

Cần phân biệt hai chỉ số:

- **Startup:** thời gian bắt đầu process đến lúc dịch vụ có thể nhận request/đến output đầu tiên; thường chịu ảnh hưởng đáng kể của class loading/linking.
- **Warmup:** thời gian sau startup để throughput hoặc p95/p99 latency đạt vùng ổn định; chịu ảnh hưởng JIT, cache CPU, connection pools, GC và workload.

JEP 483 chủ yếu giảm việc nạp/liên kết lớp ở startup; JEP 515 giúp thêm phần warmup bằng dữ liệu profile. Cả hai **không bảo đảm một tỷ lệ phần trăm cải thiện cố định** cho mọi ứng dụng.

## 7. JDK 26: thay đổi về cached heap objects và garbage collector

**JEP 516 — Ahead-of-Time Object Caching with Any GC** của JDK 26 khắc phục hạn chế mà một số tối ưu cached objects trước đó không tương thích đầy đủ với **ZGC** do cách biểu diễn đối tượng trong memory và cơ chế ánh xạ archive.

Từ JDK 26, cơ chế lưu/khôi phục đối tượng được mở rộng để dùng với **mọi garbage collector**, giúp ứng dụng chạy ZGC cũng có thể hưởng lợi đầy đủ hơn từ AOT object caching. Khác biệt này là **cải tiến cách lưu/khôi phục đối tượng**, không biến AOT class cache thành một cơ chế GC mới.

| Trường hợp | Ý nghĩa khi chọn JDK |
| --- | --- |
| Dùng JDK 24, GC mặc định hoặc GC tương thích | Thử JEP 483 và đo lợi ích với cấu hình thật |
| Dùng JDK 24/25 cùng ZGC | Không giả định mọi optimizations cached objects hoạt động đầy đủ; xem tài liệu đúng release |
| Dùng **JDK 26+** và ZGC | JEP 516 mở rộng khả năng dùng cached objects; cần benchmark lại |
| Nâng GC hoặc đổi tham số heap | Đối chiếu cấu hình training/cache và thử lại khả năng load, startup, memory footprint |

Không lấy một artifact `.aot` tạo trên JDK 24 rồi dùng nguyên trên JDK 26 để tận hưởng JEP 516. **Cache ràng buộc theo JDK release và môi trường tương ứng; phải tạo lại.**

## 8. Điều kiện cache hợp lệ: cùng ứng dụng, JDK và nền tảng

Một cache AOT **không phải file dùng chung cho mọi bản phát hành**. Tài liệu `java` nêu cache đặc thù cho tổ hợp:

- Ứng dụng: `-classpath`, `-jar`, `--module-path` và các tài nguyên/lớp dùng thực tế.
- **JDK release** đang dùng, cả các ràng buộc VM liên quan.
- **Operating system và CPU architecture**.

Trong quy trình triển khai an toàn, nên xem `.aot` là **build artifact cần sinh lại cho mỗi phiên bản ứng dụng và runtime image đã chọn**. Các thay đổi về JVM vendor/build, dependency, flags hoặc runtime instrumentation cũng có thể khiến cache không hợp lệ hoặc lợi ích giảm.

| Thay đổi | Hành động ưu tiên |
| --- | --- |
| Thay JAR, classpath hoặc dependency version | **Tạo lại cache** |
| Thay JDK 24 → 25/26/27 | **Tạo lại cache**; dùng option đúng JDK đích |
| Đổi OS hoặc kiến trúc CPU (ví dụ x86_64 → aarch64) | **Tạo lại cache** |
| Đổi module path, `--add-modules`, `--patch-module` | Xem tương thích; thường cần tạo lại hoặc cache có thể bị vô hiệu |
| Bật Java agent hoặc JVMTI class-file transform/redefinition | Xác minh; có thể không dùng được cache hoặc hạn chế AOT linking |
| Thay GC/heap options quan trọng | Kiểm tra tính tương thích trên release đó; đo lại kết quả |
| Training không đi qua một route mới | Cache có thể không có class của route đó; cân nhắc bổ sung training và tạo lại |

### 8.1. Vì sao `AOTClassLinking` quan trọng?

`-XX:+AOTClassLinking` cho phép những tối ưu liên kết trước sâu hơn, như resolution của một số `invokedynamic` instructions, nhưng có thêm **ràng buộc tương thích**. Theo tài liệu JDK 24, khi sử dụng `-XX:AOTMode` một cách tường minh, `AOTClassLinking` mặc định được bật. Có thể tắt bằng `-XX:-AOTClassLinking` khi điều kiện tích hợp buộc phải làm vậy, nhưng phải đánh đổi lợi ích tối ưu.

```bash
# Ví dụ chỉ để minh họa một cờ điều chỉnh advanced linking.
# Việc tắt AOTClassLinking không thay thế kiểm thử compatibility.
java -XX:AOTMode=record -XX:-AOTClassLinking \
     -XX:AOTConfiguration=demo-basic.aotconfig -cp . StartupDemo
```

**Không** coi đây là flag cần thêm vào mọi lệnh production. Trước khi thay đổi, phải đọc `java` manual của JDK tương ứng và xác nhận hậu quả lên cache tại pha assembly/deploy. Đừng dùng flag để “ép tương thích” với một dependency đã thay code ở runtime nếu không có kiểm thử.

### 8.2. Custom class loaders và đường code phát sinh muộn

Framework thường tạo hoặc tải class động qua reflection, bytecode generation, proxy, ServiceLoader, custom class loaders. Các class chỉ xuất hiện **sau khi hệ thống nhận request thật** sẽ không nhất thiết có trong cache được tạo từ một lần training chỉ gọi `main`.

Trường hợp đó:

1. Ứng dụng **vẫn có thể chạy đúng** bằng cách nạp/link những class chưa cached theo đường bình thường.
2. Lợi ích startup có thể thấp nếu training bỏ qua phần khởi tạo nặng nhất.
3. Java agent và class transformers đôi khi còn ảnh hưởng **khả năng dùng** AOT cache, không chỉ mức cache hit.
4. Nên thiết kế training **đại diện nhưng có kiểm soát**, không cố ép mọi class/plugin phải nạp bằng mọi giá.

## 9. Training workload: cần đại diện, nhất quán và không làm lộ dữ liệu

Một lần `record` chất lượng nên mô phỏng đường khởi động và các request thường gặp, không nhất thiết chạy nhiều giờ. Mục tiêu là ghi đúng **các lớp và các profile có giá trị** cho lần production sau, không phải tạo lượng truy cập lớn nhất.

**Quy trình ứng dụng server:**

1. Dùng image/application JAR giống bản sẽ deploy; cố định dependency và JVM launch args.
2. Chạy training trên môi trường cô lập, với cấu hình và quyền tương ứng nhưng không sử dụng credentials production.
3. Khởi động server và đi qua những route cần tối ưu, ví dụ health/readiness, xác thực ở chế độ test, kết nối được mô phỏng hoặc backend staging.
4. Kết thúc server sạch để training tạo đủ configuration.
5. Lắp ráp cache và thử trên runtime cùng JDK/OS/CPU, có log xác nhận cache thực sự được nạp.

**Vì sao không dùng bí mật production?** Training là **một lần chạy ứng dụng thật**: nó có thể gửi request, đọc DB, ghi file, gọi API bên ngoài, phát log và tạo side effect. Dữ liệu nhạy cảm cũng có thể bị kéo vào các artifact/logs nếu ứng dụng hoặc công cụ cấu hình sai. Hãy thực hiện data minimization và quản lý quyền truy cập vào cache theo chính sách bảo mật của tổ chức.

Một chiến lược khác là **training trong CI trên dữ liệu mẫu**, sau đó dùng `.aot` đã tạo để kiểm thử integration trên image ứng dụng cuối trước khi deploy. Hãy ghi metadata về JDK vendor/build, OS/arch, checksum JAR, git revision, VM flags và thời điểm tạo cache để dễ truy tìm khi cache không còn tương thích.

## 10. Tại sao JVM có thể không dùng cache nhưng chương trình vẫn chạy?

Trong JDK 24, `AOTMode=auto` **cho phép fallback** khi không thể nạp archive: ví dụ file không tồn tại, quyền truy cập không đủ, OS/CPU/JDK khác hoặc flags không tương thích. Chương trình có thể khởi động thành công **mà không được hưởng lợi AOT**.

Để phân biệt:

```bash
# Baseline
java -XX:AOTMode=off -cp . StartupDemo

# Cố load; có log CDS cho JDK 24
java -Xlog:cds -XX:AOTCache=demo.aot -cp . StartupDemo

# Chẩn đoán fail fast trên JDK 24
java -XX:AOTMode=on -XX:AOTCache=demo.aot -cp . StartupDemo
```

Từ **JDK mới hơn**, xem manual của đúng bản; ví dụ tài liệu JDK 27 mô tả logging AOT bằng `-Xlog:aot`:

```bash
# Dành cho JDK mới có log tag AOT tương ứng; kiểm tra java -Xlog:help.
java -Xlog:aot -XX:AOTCache=demo.aot -cp . StartupDemo
```

**Không khẳng định `-Xlog:aot` là log tag phù hợp cho mọi bản Java 24**; `-Xlog:cds` là chỉ dẫn trực tiếp từ tài liệu `java` JDK 24. Tránh dùng log tag/cờ từ JDK 27 mà không kiểm tra trên JVM JDK 24.

Nếu cache không sử dụng được:

- Xác minh tồn tại file, quyền đọc và version tương ứng với `java --version`.
- Kiểm tra `-cp`/module path, JAR và các launch options so với training/assembly.
- Kiểm tra Java agent, JVMTI instrumentation, flags module và đặc tính runtime image.
- Tạo lại cache trong môi trường **trùng với production**, thay vì sao chép archive cũ.
- Giữ cơ chế `auto` để ứng dụng không bị chặn khởi động nếu policy cho phép; dùng kiểm thử riêng để phát hiện cache miss.

## 11. Đo hiệu quả startup và warmup một cách đúng đắn

**Không đo bằng một lần `time java ...` rồi khẳng định “AOT nhanh hơn X%”.** Độ dao động do filesystem page cache, JIT, GC, antivirus, CPU boost, container pressure, kernel scheduler và I/O có thể lớn hơn lợi ích thật.

Định nghĩa các thước đo:

| Metric | Giải thích | Nên thu thập |
| --- | --- | --- |
| **Process start → ready** | Từ khởi động JVM đến readiness endpoint phục vụ được | Startup latency p50/p95 qua nhiều lần |
| **Time to first useful response** | Tác vụ/request đầu tiên hoàn thành đúng | Cold path latency |
| **Warmup throughput** | Số request/giây ở những phút đầu sau startup | Đường cong throughput theo thời gian |
| **p95/p99 latency** | Độ trễ đuôi, nhất là giai đoạn đầu | So sánh khi tải có ý nghĩa |
| **CPU và GC** | Thời gian/chu kỳ CPU và GC trong startup | So sánh resource cost |
| **RSS / memory footprint** | Bộ nhớ vật lý và vùng mapped archive | Kiểm tra ảnh hưởng footprint và chia sẻ trang |
| **AOT archive size & logs** | Kích thước `.aot` và xác nhận nạp thành công | Không dùng file size như chỉ số tốc độ |

Một thiết kế benchmark:

1. Chọn **cùng một JDK build, cùng JAR và cùng CPU/OS** cho baseline và AOT.
2. Baseline dùng `-XX:AOTMode=off` ở JDK 24; phiên bản AOT dùng cache đúng.
3. Chạy đủ số lần và đảo xen kẽ thứ tự để giảm lệch do môi trường.
4. Giữ warm/cold filesystem cache có chủ đích, ghi rõ điều kiện đo; tránh so cold với warm một cách vô ý.
5. Đo **hai giai đoạn startup và warmup** tách biệt. Thay đổi tốt ở startup không chứng minh throughput steady-state sẽ tăng.
6. Quan sát `-Xlog:cds` trên JDK 24 hay `-Xlog:aot` trên JDK có hỗ trợ, để chắc chắn không benchmark một lần **silent fallback**.
7. Với JDK 25+, cân nhắc rằng method profiling có thể làm ấm JIT sớm hơn, nên kết quả không chỉ phản ánh class linking.
8. Lặp lại đo sau khi nâng JDK hoặc đổi GC; cache cần tạo lại tương ứng.

Đối với một service sống nhiều tuần, giảm 100–300 ms startup có thể ít quan trọng hơn throughput hoặc latency ổn định. Ngược lại, CLI ngắn hạn, serverless và hệ thống scale-to-zero thường nhạy cảm với cold start. **Chọn tối ưu dựa trên chi phí thời gian thực của ứng dụng.**

## 12. CI/CD và đóng gói AOT cache

Một quy trình có thể kiểm toán:

```text
Build JAR
   │
   ├─ Test bình thường, không cache
   │
   ├─ Training bằng đúng JDK + workload mô phỏng
   │
   ├─ Create .aot (JDK 24) hoặc AOTCacheOutput (JDK 25+)
   │
   ├─ Smoke test với cache và xác nhận log load
   │
   ├─ Performance regression test
   │
   └─ Đóng gói app.jar + app.aot + JDK runtime phù hợp
                   │
                   └─ Deploy & monitor cache hit / startup
```

**Cần lưu trong manifest nội bộ** ít nhất bản JDK chính xác, checksum application, OS/architecture, build image, cách training và checksum cache. Không nên dùng một file AOT cache được tạo từ build khác chỉ vì tên file giống nhau.

Trong container, nên tạo cache trên môi trường tương thích với image chạy thật. Nếu pipeline build trên x86_64 nhưng deploy lên aarch64, không mang `.aot` qua; phải có artifact riêng cho mỗi target. Khi dùng multi-arch container image, cần build và kiểm thử cache theo từng kiến trúc.

**Quy tắc rollback:** dù cache giúp tăng tốc, vẫn cần đường chạy không cache hoạt động đúng và có số đo; một artifact tối ưu hỏng không nên đồng nghĩa dịch vụ hoàn toàn không thể deploy.

## 13. Những nhận định sai thường gặp

| Nhận định | Vì sao không đúng | Cách hiểu đúng |
| --- | --- | --- |
| “JEP 483 nghĩa là Java đã biên dịch trước mọi method thành native code.” | JDK 24 AOT cache chủ yếu chứa class/heap state | JIT vẫn biên dịch/tối ưu code lúc chạy |
| “CDS và AOT cache là hai công nghệ không liên quan.” | AOT cache xây trên nền tảng CDS | CDS là cơ sở; AOT bổ sung pre-linking và dữ liệu khác |
| “Có cache thì mọi class đều đã link trước.” | Training chỉ quan sát một tập class/code path | Unseen classes vẫn load/link bình thường |
| “`record` và `create` cùng chạy ứng dụng.” | Pha assembly JDK 24 không chạy `main` | Training chạy app; assembly tạo artifact |
| “Dùng `-XX:AOTCacheOutput` trên JDK 24.” | Cờ thêm ở JDK 25 | JDK 24 dùng `record` + `create` |
| “JIT trở nên vô dụng khi đã có AOT cache.” | JIT tiếp tục tối ưu method theo runtime profile | Từ JDK 25, AOT method profiles còn hỗ trợ JIT |
| “`.aot` chạy mọi JDK và CPU.” | Cache đặc thù theo app/JDK/OS/CPU | Tạo lại cache khi thay đổi môi trường |
| “Chương trình chạy thành công chứng minh cache đã dùng.” | `auto` có thể fallback im lặng | Xem CDS/AOT logs và thử fail-fast |
| “Bật `ReentrantLock`/virtual threads thay đổi hiệu quả AOT liên kết lớp.” | Đây là cơ chế khác (đồng bộ/lập lịch) | Đo từng tối ưu riêng trong đúng hệ thống |
| “JDK 26 thay JIT bằng ZGC-AOT.” | JEP 516 chỉ mở rộng object caching với mọi GC | GC và JIT vẫn có vai trò riêng |
| “Cache giảm startup nên chắc chắn giảm p99 mọi request.” | Lợi ích phụ thuộc warmup, CPU, I/O và tải | Đo p95/p99 và throughput trên workload thật |

## 14. Bài tập thực hành

**Bài 1 — tách các giai đoạn.** Vẽ đường đi từ `.class` đến `main`, chỉ ra điểm JVM loading/linking, class initialization, CDS/AOT cache, interpreter và JIT. Giải thích vì sao AOT cache JDK 24 không phải native executable.

**Bài 2 — thực hiện ba pha trên JDK 24.** Với `StartupDemo.java`, chạy `record`, `create`, `-XX:AOTCache`; kiểm tra `.aotconfig` và `.aot` xuất hiện sau pha nào. Dùng `-Xlog:cds` để quan sát cache load.

**Bài 3 — so sánh cache hợp lệ và sai.** Sau khi tạo cache, đổi classpath hoặc xây lại class chứa hành vi khác. Thử ở môi trường test với `auto` rồi `on`, xác định khi nào JVM fallback và khi nào từ chối chạy.

**Bài 4 — giới hạn training.** Thêm một method chỉ được gọi nếu có tham số `extra`. Training không đi qua branch đó, sau đó production gọi branch. Dự đoán liệu chương trình có chạy đúng, phần class nào có thể không được cached, và cách cải thiện training.

**Bài 5 — nâng từ 24 lên 25.** Viết lại pipeline dùng `-XX:AOTCacheOutput` thay cho hai lệnh `record/create`. Giải thích vì sao file `.aot` tạo từ JDK 24 **không** được triển khai nguyên sang JDK 25.

**Bài 6 — đánh giá JIT.** Chạy một workload có vòng lặp tính toán trên JDK 25 với và không có cache đã training phù hợp. Quan sát startup, warmup và steady-state; nêu lý do không được coi profile lưu trước là mã máy được AOT-compile.

**Bài 7 — nhiều GC.** Trên JDK 26+, thử ứng dụng dùng ZGC với và không có cache tương ứng. Xác nhận lợi ích/cost bằng logs và benchmark; trình bày vai trò JEP 516.

**Bài 8 — xây chiến lược production.** Một đội triển khai hai loại container (x86_64 và arm64), hai bản JDK vendor và ba profile workload. Đề xuất cách sinh/cache artifacts, gắn version, kiểm thử compatibility và rollback khi AOT cache không hợp lệ.

## 15. Câu hỏi tự kiểm tra

1. CDS giúp gì cho startup? AOT class loading/linking của JDK 24 bổ sung gì so với CDS truyền thống?
2. `AOTMode=record` và `AOTMode=create` khác nhau thế nào về việc có chạy ứng dụng thật không?
3. Tại sao `-XX:AOTCache=app.aot` có thể không tăng tốc dù ứng dụng vẫn khởi động?
4. Vì sao phải tạo lại cache khi thay JDK release, OS/CPU architecture hoặc JAR?
5. JIT compiler còn làm gì sau khi class metadata được load từ AOT cache?
6. JEP 514 và JEP 515 ở JDK 25 bổ sung hai thứ **khác nhau** nào?
7. JEP 516 của JDK 26 giải quyết hạn chế gì đối với ZGC?
8. Khi benchmark, tại sao phải đo startup và warmup riêng, đồng thời kiểm tra log cache hit?
9. Khi nào cache AOT không nên được coi là bắt buộc cho deployment?
10. Vì sao chạy một training với toàn dữ liệu production là rủi ro dù mục tiêu chỉ là tối ưu startup?

## 16. Nguồn chính thức và cách tra cứu trên JDK mới

1. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): mục tiêu AOT class loading/linking, liên hệ CDS, training và giới hạn consistency.
2. [Oracle JDK 24 — `java` command, mục Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): định nghĩa `AOTCache`, `AOTConfiguration`, các mode `record/create/auto/on/off`, và `-XX:+AOTClassLinking`.
3. [Oracle JDK 24 — `java` command, mục Application Class Data Sharing](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#application-class-data-sharing): CDS/AppCDS và shared archive.
4. [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): bổ sung `-XX:AOTCacheOutput` trên JDK 25.
5. [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles hỗ trợ JIT/warmup từ JDK 25.
6. [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): diễn giải cải tiến startup/warmup của JEP 514 và JEP 515.
7. [OpenJDK JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) và [Oracle JDK 26 Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): cập nhật tương thích với mọi GC.
8. [Oracle JDK 27 — `java` command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache): đối chiếu các cờ/giới hạn/cache logging hiện hành trước khi dùng JDK 27.
9. [Oracle JDK 26 — JDK Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.pdf): mốc tổng hợp các thay đổi AOT class linking, method profiling và GC theo release.

**Ghi nhớ:** **CDS** là nền tảng chia sẻ lớp; **AOT cache JDK 24** nâng mức xử lý trước sang nạp/liên kết lớp; **JIT** vẫn tiếp tục biên dịch và tối ưu method khi JVM chạy; **JDK 25** bổ sung profile giúp JIT warmup sớm hơn và lệnh tạo cache ngắn hơn; **JDK 26** mở rộng cached objects cho mọi GC. Một cache chỉ có giá trị với **đúng ứng dụng, đúng JDK và đúng môi trường**. Hãy xác minh cache thực sự được nạp và đo hiệu quả trên workload thật trước khi đưa vào production.
