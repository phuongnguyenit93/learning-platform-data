# Phân biệt HotSpot JIT với GraalVM Native Image

HotSpot JIT và GraalVM Native Image đều có thể biến Java bytecode thành mã máy, nhưng chúng làm việc ở hai thời điểm và theo hai mô hình triển khai khác nhau. HotSpot chạy chương trình trên một JVM đầy đủ: code thường bắt đầu ở interpreter, được runtime thu thập profile rồi biên dịch khi đủ nóng. Native Image phân tích code có thể reachable trong lúc build và tạo executable native trước khi triển khai.

Một điểm dễ nhầm là GraalVM có cả Graal JIT compiler và Native Image. Graal JIT có thể chạy bên trong HotSpot thông qua JVM Compiler Interface (JVMCI); khi đó ứng dụng vẫn là ứng dụng JVM có class loading, runtime profiling, JIT warmup và deoptimization. GraalVM Native Image là công nghệ AOT riêng: executable tiêu chuẩn không khởi chạy HotSpot và không dựa vào tiered JIT của HotSpot khi chạy.

Bài học này so sánh vòng đời build/run, startup, steady-state performance, memory, dynamic features, diagnostics và vận hành. Mục tiêu là chọn đúng mô hình theo workload, đo công bằng và nhận ra những thay đổi cần thiết khi chuyển một ứng dụng JVM sang native executable.

## 1. Làm rõ bốn khái niệm

### 1.1 HotSpot JVM

HotSpot là một implementation của Java Virtual Machine. Nó nạp class, xác minh và liên kết bytecode, khởi tạo class, quản lý thread, heap, garbage collection, runtime services và thực thi bytecode.

HotSpot có interpreter và các compiler tối ưu. Trong cấu hình phổ biến, tiered compilation phối hợp compiler C1 và C2:

- Interpreter bắt đầu thực thi bytecode và thu thập một phần thông tin runtime.
- C1 biên dịch nhanh, có thể tạo code với các mức profiling khác nhau.
- C2 thực hiện tối ưu sâu hơn cho code nóng, dựa trên profile đã thu thập.
- On-Stack Replacement (OSR) có thể chuyển một vòng lặp đang chạy sang phiên bản compiled code.
- Deoptimization đưa execution về dạng ít tối ưu hơn khi một giả định speculative không còn đúng.

Việc một method đã được biên dịch không có nghĩa nó không thể được biên dịch lại hoặc deoptimize. Runtime tiếp tục điều chỉnh theo hành vi thực tế của ứng dụng.

### 1.2 JIT compilation

Just-In-Time compilation là biên dịch trong lúc chương trình đang chạy. JIT có thể dùng profile về kiểu receiver, nhánh điều kiện, call frequency, loop và hành vi runtime để tối ưu code phù hợp với workload hiện tại.

JIT có chi phí:

- Thu thập profile và quản lý compilation queue.
- Tiêu thụ CPU khi compiler chạy.
- Dùng code cache để lưu mã máy đã biên dịch.
- Có thể gây thay đổi latency trong giai đoạn warmup hoặc khi code được biên dịch lại.

Đổi lại, JIT có thể thích nghi với kiểu dữ liệu, branch behavior và call patterns thực tế mà build-time compiler chưa biết.

### 1.3 GraalVM và Graal JIT

GraalVM là một bộ công nghệ/runtime cho Java và các ngôn ngữ khác. Trong chế độ JVM, Graal compiler có thể đóng vai trò optimizing JIT compiler thay cho C2 trên các cấu hình được hỗ trợ. Graal JIT dùng JVMCI để tích hợp với HotSpot.

Khi dùng Graal JIT trên HotSpot:

- Vẫn có JVM process và Java heap.
- Class loading và dynamic class loading vẫn theo mô hình JVM.
- Runtime profiling và warmup vẫn tồn tại.
- Có compilation, code cache và deoptimization.
- Các API quản trị JVM như `jcmd`, JFR và thread dump vẫn thuộc mô hình vận hành JVM, tùy phiên bản/cấu hình.

Vì vậy, “Graal JIT” không đồng nghĩa với “Native Image”. Graal JIT thay compiler trong một JVM; Native Image thay cách đóng gói và thực thi ứng dụng.

### 1.4 GraalVM Native Image

Native Image phân tích ứng dụng trong build time, xác định code và metadata có thể reachable từ các entry point, sau đó biên dịch phần cần thiết thành executable native. Executable mang theo runtime support của Native Image, thường được gọi là SubstrateVM.

Trong mô hình AOT tiêu chuẩn:

- Không khởi chạy HotSpot JVM đầy đủ.
- Không có HotSpot tiered JIT warmup khi ứng dụng bắt đầu chạy.
- Phần code reachable đã được biên dịch trước khi triển khai.
- Phạm vi class, reflection, resource, proxy và JNI cần được xác định đủ trong build metadata hoặc qua các cơ chế hỗ trợ.
- Có thể đạt startup nhanh và footprint nhỏ hơn trong một số workload, nhưng steady-state throughput có thể khác JVM JIT.

Native Image vẫn là runtime cho ứng dụng Java: nó vẫn cần quản lý object, thread, synchronization, exceptions và garbage collection. “Native” không có nghĩa ứng dụng tự động trở thành C/C++ thuần hoặc không còn runtime.

## 2. Hai pipeline khác nhau

### 2.1 HotSpot JIT pipeline

```mermaid
flowchart TD
    A[Java source] --> B[javac: bytecode .class]
    B --> C[Deploy JAR / modules]
    C --> D[HotSpot startup]
    D --> E[Class loading, verification, initialization]
    E --> F[Interpreter + runtime profiling]
    F --> G{Code đủ nóng?}
    G -- Chưa --> F
    G -- Rồi --> H[C1 / C2 hoặc Graal JIT]
    H --> I[Compiled machine code trong code cache]
    I --> J[Steady-state execution]
    J --> K{Giả định còn đúng?}
    K -- Có --> J
    K -- Không --> L[Deoptimization / recompilation]
    L --> F
```

Compiler làm việc trong runtime và có thể tận dụng profile thu được sau khi ứng dụng đã nhận workload.

### 2.2 Native Image AOT pipeline

```mermaid
flowchart TD
    A[Java source + dependencies] --> B[javac / build tool]
    B --> C[Bytecode + resources + metadata]
    C --> D[Native Image analysis]
    D --> E[Reachability analysis / closed-world model]
    E --> F[Graal compiler AOT]
    F --> G[Native executable + runtime support]
    G --> H[Deploy executable]
    H --> I[Process startup]
    I --> J[Runtime initialization + application]
    J --> K[Native Image runtime GC / threads / services]
```

Native Image chuyển nhiều công việc sang build time. Điều này làm build phức tạp hơn và đòi hỏi metadata chính xác, nhưng executable có thể bắt đầu chạy mà không cần chờ HotSpot profiling rồi JIT compile code nóng.

### 2.3 Bảng đối chiếu nhanh

| Khía cạnh | HotSpot JIT | GraalVM Native Image AOT |
|---|---|---|
| Thời điểm biên dịch | Trong runtime | Chủ yếu ở build time |
| Artifact triển khai | JAR/module + JDK/JRE phù hợp | Executable native theo OS/architecture |
| Startup | Có khởi tạo JVM, nạp class và runtime services | Thường nhanh hơn cho process ngắn, tùy ứng dụng |
| Warmup | Có thể cần để đạt peak performance | Không có HotSpot JIT warmup; vẫn có cache/runtime effects |
| Tối ưu theo profile runtime | Có, qua profiling và recompilation | Không tự JIT theo profile runtime trong mô hình AOT tiêu chuẩn; có thể dùng PGO ở build time |
| Dynamic class loading | Mạnh và linh hoạt | Bị giới hạn bởi closed-world analysis và code đã đưa vào image |
| Reflection/resources | Runtime discovery thường hoạt động theo JVM model | Cần reachability metadata hoặc tracing/configuration phù hợp |
| Runtime | HotSpot JVM | Native Image runtime/SubstrateVM |
| GC | Collector của HotSpot | Collector/runtime support của Native Image, tùy version và cấu hình |
| Debug/monitoring | Hệ sinh thái JVM trưởng thành | Có công cụ native/OS; một số JVM tools/events có hỗ trợ giới hạn theo phiên bản |
| Build | Thường đơn giản và nhanh hơn | Có thể tốn CPU, RAM và thời gian build đáng kể |
| Portability | Bytecode chạy trên các JVM tương thích | Binary phụ thuộc OS, CPU architecture và native libraries |

## 3. HotSpot tối ưu trong runtime như thế nào?

### 3.1 Interpreter và profiling

Khi class được nạp và method được gọi, HotSpot có thể bắt đầu thực thi bytecode bằng interpreter. Runtime thu thập thông tin như số lần gọi, loop back-edge, kiểu object đi qua call site và nhánh thường được chọn.

Profile này không chỉ dùng để quyết định method nào nên compile. Nó còn giúp compiler giả định một số pattern thường gặp để tạo machine code nhanh hơn.

### 3.2 Tiered compilation

Trong HotSpot phổ biến, tiered compilation phối hợp các mức biên dịch để cân bằng tốc độ compile và chất lượng code. C1 có thể compile nhanh để giảm chi phí interpreter; C2 (hoặc Graal JIT khi được cấu hình) tối ưu sâu hơn cho hot methods.

Ví dụ, một method xử lý interface call ban đầu có thể thấy một kiểu implementation chủ yếu. JIT có thể inline method cụ thể và loại bỏ một số dispatch overhead. Nếu sau đó workload xuất hiện nhiều implementation khác, giả định ban đầu có thể không còn đúng và runtime cần deoptimize hoặc compile lại.

### 3.3 Các tối ưu phổ biến

- **Inlining:** đưa thân method được gọi vào caller để mở thêm cơ hội tối ưu.
- **Escape analysis:** xác định object có thoát khỏi phạm vi thread/method hay không; trong một số trường hợp có thể loại bỏ allocation hoặc thay object bằng scalar values.
- **Dead-code elimination:** bỏ computation không tạo kết quả quan sát được.
- **Constant folding:** tính trước biểu thức có toán hạng hằng.
- **Loop optimizations:** hoist invariant, unroll hoặc vectorize khi phù hợp.
- **Speculative optimization:** dựa trên profile để tối ưu theo pattern phổ biến và deoptimize nếu giả định bị phá vỡ.

Các tối ưu này phụ thuộc JDK, compiler, flags, CPU và profile. Không nên giả định một method luôn được inline hoặc một allocation luôn bị loại bỏ.

### 3.4 Warmup và peak performance

Ứng dụng server chạy lâu có thể trải qua nhiều giai đoạn: class loading, interpreter, C1, compiler tối ưu hơn và steady state. Benchmark chỉ đo vài request đầu sẽ đo startup/warmup, không đo peak throughput.

Ngược lại, nếu người dùng quan tâm command-line tool chạy 100 ms rồi thoát, thời gian warmup có thể chiếm phần lớn thời gian thực thi. Với workload đó, giảm startup có thể quan trọng hơn peak throughput sau vài phút.

### 3.5 Deoptimization và code cache

Compiled code dựa trên assumptions từ profile. Khi class hierarchy thay đổi, receiver type mới xuất hiện hoặc một speculative assumption không còn đúng, JVM có thể deoptimize frame đang chạy rồi quay về interpreter hoặc compiled tier khác. Sau đó compiler có thể tạo phiên bản mới.

Machine code được lưu trong code cache. Nếu code cache thiếu chỗ hoặc compilation pressure quá cao, khả năng compile method mới có thể bị ảnh hưởng. Đây là một vấn đề runtime cần quan sát bằng compiler/code-cache diagnostics, không phải bằng heap histogram đơn thuần.

## 4. Native Image hoạt động như thế nào?

### 4.1 Reachability analysis và closed-world assumption

Native Image cần biết những class, method, field và resource nào có thể được sử dụng. Build process bắt đầu từ entry points như `main`, framework entry points hoặc các thành phần được khai báo, sau đó lần theo các tham chiếu tĩnh để xác định reachable code.

Phần code không reachable có thể bị loại khỏi executable. Đây là một lý do native executable có thể nhỏ hơn một runtime đầy đủ cộng với toàn bộ classpath.

Closed-world assumption có nghĩa build cần nhìn thấy phạm vi code sẽ chạy. Nếu ứng dụng nạp một class name từ database, tải plugin JAR mới sau khi executable đã build hoặc tìm resource theo tên chỉ xuất hiện trong config runtime, static analysis có thể không biết thành phần đó cần được giữ lại.

### 4.2 Reflection và metadata

Reflection cho phép tìm class/method/constructor bằng tên hoặc metadata runtime. Vì tên class và member có thể được tạo động, Native Image không thể luôn suy ra mọi reflection access từ bytecode tĩnh.

Các trường hợp cần chú ý:

- `Class.forName(name)` với `name` lấy từ config hoặc database.
- `getDeclaredMethods()` hoặc `getDeclaredConstructors()` trên type được tìm động.
- Framework dùng annotation scanning hoặc reflection để tạo dependency injection graph.
- Serialization/deserialization cần constructor/field metadata.
- Dynamic proxy hoặc service provider được phát hiện lúc runtime.

Khi cần, khai báo reachability metadata để Native Image giữ đúng type/member. Một dạng metadata reflection minh họa:

```json
{
  "reflection": [
    {
      "type": "com.example.PluginConfig",
      "allDeclaredConstructors": true,
      "allDeclaredMethods": true
    }
  ]
}
```

Đây là ví dụ khái niệm; schema, vị trí metadata và mức hỗ trợ phụ thuộc GraalVM/Native Image version. Ưu tiên metadata chính thức do thư viện cung cấp hoặc reachability metadata repository phù hợp phiên bản.

### 4.3 Resources, proxies, JNI và serialization

Native Image cần biết những resource nào phải đóng gói, proxy interface nào cần tạo và native method nào cần liên kết. Các dependency có thể cần khai báo cho:

- File trong classpath như properties, XML, template hoặc certificate bundle.
- Dynamic proxy được tạo từ interface list.
- JNI/native library và method binding.
- Reflection-based serializer/deserializer.
- ServiceLoader provider và framework plugin registry.

Nếu một resource không được đưa vào image, code tìm resource đó có thể chạy trên JVM nhưng thất bại trong native executable. Nếu reflection metadata thiếu, lỗi có thể chỉ xuất hiện khi code path hiếm được gọi.

### 4.4 Tracing agent

Native Image cung cấp tracing agent trong các bản GraalVM hỗ trợ. Agent quan sát ứng dụng chạy trên JVM và ghi nhận một số dynamic access như reflection, resource, proxy hoặc JNI để tạo metadata gợi ý cho native build.

Agent chỉ ghi nhận code path đã chạy trong quá trình quan sát. Nếu test không đi qua một plugin, locale, serializer hoặc nhánh cấu hình nào đó, metadata có thể thiếu. Tracing agent không thay thế kiểm thử đầy đủ và review metadata.

### 4.5 Build-time initialization và runtime initialization

Native Image có thể khởi tạo một số class trong build time rồi lưu trạng thái phù hợp vào image heap. Class khác được khởi tạo khi executable chạy.

Build-time initialization có thể giảm startup, nhưng static state được tạo lúc build có thể mang theo giá trị không phù hợp với môi trường triển khai:

- Timestamp hoặc giá trị phụ thuộc thời điểm build.
- Random seed hoặc trạng thái generator được khởi tạo sớm.
- Đường dẫn, locale, timezone hoặc environment variable của máy build.
- Socket, thread, executor hoặc resource không thể dùng lại sau khi process bắt đầu.
- Secret hoặc credential vô tình được đọc và đóng gói vào image.

Nếu class cần khởi tạo theo môi trường runtime, cấu hình runtime initialization theo cú pháp được hỗ trợ bởi phiên bản Native Image. Đừng ép tất cả class sang build-time initialization chỉ để rút ngắn startup.

### 4.6 Runtime support và garbage collection

Native Image executable vẫn có runtime để quản lý heap, threads, exceptions, synchronization, safepoints hoặc các cơ chế tương ứng của implementation. Tuy nhiên, collector, metrics, memory layout và tuning flags không nhất thiết giống HotSpot.

Hãy kiểm tra tài liệu của đúng GraalVM distribution, edition, version và target platform trước khi dùng GC flags. Không sao chép một cấu hình G1 HotSpot sang Native Image rồi giả định ý nghĩa và hiệu quả tương đương.

## 5. Graal JIT và Native Image không phải một lựa chọn compiler đơn giản

Graal compiler có thể xuất hiện trong hai mô hình khác nhau:

| Câu hỏi | Graal JIT trên HotSpot | GraalVM Native Image |
|---|---|---|
| Graal compiler chạy khi nào? | Khi JVM đang chạy và method đủ điều kiện compile. | Trong native-image build process. |
| Có HotSpot không? | Có. | Không trong executable AOT tiêu chuẩn. |
| Có runtime profile để quyết định compile lại không? | Có. | Không theo mô hình HotSpot JIT; build có thể dùng PGO profile được thu trước. |
| Có deoptimization kiểu HotSpot không? | Có thể có, theo runtime compiler/JVM behavior. | Không có cùng mô hình deoptimization của HotSpot tiered JIT. |
| Có thể nạp plugin classpath mới tùy ý? | Thường có, theo quyền và class loader của ứng dụng. | Bị giới hạn bởi code/metadata đã đưa vào image và khả năng hỗ trợ cụ thể. |
| Đầu ra build | Bytecode/JAR và runtime compiler. | Native executable. |

Một số bản GraalVM cung cấp thêm chế độ hoặc tính năng tối ưu khác theo phiên bản. Trong bài này, “Native Image” chỉ executable AOT tiêu chuẩn; luôn kiểm tra tài liệu đúng phiên bản trước khi suy rộng sang chế độ mới.

## 6. Ví dụ cùng một ứng dụng chạy trên hai mô hình

### 6.1 Source Java

Tạo `src/com/example/HelloService.java`:

```java
package com.example;

public final class HelloService {
    public static void main(String[] args) {
        int rounds = args.length == 0 ? 5_000_000 : Integer.parseInt(args[0]);
        long checksum = 0;
        long started = System.nanoTime();

        for (int i = 0; i < rounds; i++) {
            checksum += transform(i);
        }

        long elapsed = System.nanoTime() - started;
        System.out.printf("checksum=%d elapsedMs=%.3f%n",
                checksum, elapsed / 1_000_000.0);
    }

    private static int transform(int value) {
        int mixed = value * 31 + 17;
        return Integer.rotateLeft(mixed, 7) ^ (mixed >>> 3);
    }
}
```

Đây là ví dụ tính toán đơn giản để minh họa cùng source có thể được chạy trên JVM hoặc biên dịch thành native executable. Nó không phải benchmark hiệu năng đủ tin cậy: một vòng lặp đơn không đại diện cho ứng dụng thực, và kết quả phụ thuộc JIT, CPU, process state cùng cách đo.

### 6.2 Biên dịch bytecode và chạy HotSpot

```bash
mkdir -p out
javac -d out src/com/example/HelloService.java
jar --create --file hello.jar --main-class com.example.HelloService -C out .
java -jar hello.jar
```

HotSpot nạp class từ JAR, thực thi bytecode và có thể biên dịch method nóng trong runtime. Để quan sát compilation trên HotSpot, có thể dùng:

```bash
java -XX:+PrintCompilation -jar hello.jar
```

Flag và output phụ thuộc JDK; với Unified Logging có thể dùng tag compilation được runtime hỗ trợ. Kiểm tra `java -Xlog:help` nếu cần chọn tag chính xác.

### 6.3 Build Native Image

Trên GraalVM đã cài Native Image:

```bash
native-image -jar hello.jar
```

Lệnh tạo executable theo tên ứng dụng/JAR trên hệ điều hành hiện tại. Trên Linux/macOS thường chạy bằng `./hello`; trên Windows là file `.exe` tương ứng.

Native Image build là bước riêng, có thể mất thời gian và RAM đáng kể hơn `javac`. Executable được tạo cho OS/architecture và native libraries phù hợp với môi trường build; không giả định một binary chạy được trên mọi hệ điều hành.

### 6.4 Điều gì thay đổi?

Source Java và logic nghiệp vụ có thể giữ nguyên, nhưng:

- JVM mode cần JDK/JRE tương thích ở môi trường triển khai.
- Native mode cần executable phù hợp nền tảng và metadata đầy đủ.
- HotSpot có runtime JIT warmup; Native Image AOT không có giai đoạn đó.
- Native Image build có thể thất bại nếu reachability hoặc initialization assumptions chưa rõ.
- Diagnostics, GC behavior và memory profile cần được đo lại trên runtime thực tế.

## 7. Profile-Guided Optimization cho Native Image

Native Image AOT không có profile runtime để tự biên dịch lại method như HotSpot JIT tiêu chuẩn. Tuy vậy, một số phiên bản Native Image hỗ trợ Profile-Guided Optimization (PGO): chạy executable được instrument để thu profile từ workload đại diện, rồi dùng profile đó trong lần AOT build tiếp theo.

Quy trình khái niệm:

1. Tạo instrumented native executable.
2. Chạy workload đại diện trên executable đó.
3. Thu profile output.
4. Build lại native executable với profile.
5. Đo lại trên workload giữ nguyên.

Ví dụ CLI trên các phiên bản hỗ trợ PGO:

```bash
native-image --pgo-instrument -jar hello.jar
./hello 5000000
native-image --pgo=default.iprof -jar hello.jar
```

Tên file profile, output executable và option có thể khác theo phiên bản/build workflow. Kiểm tra `native-image --help` và tài liệu của bản đang dùng. PGO là profile được dùng ở build time; nó không biến executable thành HotSpot JVM có JIT tự thích nghi liên tục khi chạy production.

PGO chỉ hữu ích nếu workload tạo profile đại diện. Profile từ một request hiếm hoặc dữ liệu quá đơn giản có thể khiến tối ưu không phù hợp với production.

## 8. So sánh startup, throughput và memory đúng cách

### 8.1 Startup latency

HotSpot startup bao gồm process launch, JVM initialization, class loading, framework initialization và các request đầu. Native Image thường giảm một phần chi phí khởi động runtime/class loading, nhưng framework initialization và I/O nghiệp vụ vẫn tồn tại.

Đo riêng:

- Process start đến khi ứng dụng sẵn sàng nhận request.
- First-request latency.
- Thời gian xử lý các request tiếp theo.
- Thời gian shutdown nếu đây là CLI/job ngắn.

Không gộp tất cả thành một con số nếu cần biết phần nào thực sự được cải thiện.

### 8.2 Throughput và latency sau warmup

HotSpot có thể cần thời gian để đạt peak performance; sau khi profile và JIT ổn định, throughput có thể rất cao. Native Image tránh JIT warmup nhưng code AOT không có cùng mức thích nghi theo profile runtime. Kết quả có thể nhanh hơn hoặc chậm hơn tùy workload, compiler, CPU và build options.

Với service chạy nhiều giờ, đo steady-state throughput và p95/p99 sau warmup. Với serverless hoặc CLI ngắn, đo cả cold start và tổng thời gian hoàn thành một invocation.

### 8.3 Memory footprint

Native Image thường được chọn để giảm footprint hoặc startup trong một số workload, nhưng không có bảo đảm rằng RSS luôn thấp hơn. So sánh cần tính:

- RSS/PSS của toàn process.
- Java heap hoặc Native Image managed heap.
- Metaspace/code cache trong HotSpot.
- Native runtime, code pages, stacks, direct buffers và shared libraries.
- Memory khi idle và khi đạt steady-state load.

HotSpot có thể giữ committed heap/code cache để tái sử dụng; Native Image có code và runtime data riêng. Đừng so sánh chỉ một trường `heap used` với RSS của process khác.

### 8.4 GC và allocation

Native Image vẫn có GC, nhưng collector và runtime integration có thể khác HotSpot. Object allocation rate, live set, pause behavior và GC tuning cần được đo lại. Một ứng dụng tạo quá nhiều object hoặc giữ object không cần thiết vẫn có thể gặp memory pressure trong Native Image.

### 8.5 Build cost và artifact

Native Image build có thể tốn nhiều CPU/RAM và thời gian, nhất là với framework lớn hoặc metadata phức tạp. CI cần cache dependency hợp lý, build matrix theo target OS/architecture và kiểm thử binary trong môi trường gần production.

## 9. Khả năng tương thích và giới hạn cần đánh giá

### 9.1 Dynamic class loading và plugin

Ứng dụng JVM có thể thêm JAR vào classpath hoặc dùng custom class loader để nạp class khi runtime. Native Image closed-world model cần biết code sẽ có trong executable. Plugin được phát triển và triển khai độc lập sau khi binary đã build là một bài toán khó hơn và có thể không phù hợp với mô hình AOT tiêu chuẩn.

Nếu sản phẩm cần plugin động:

- Giữ plugin trong process JVM riêng.
- Chuyển plugin thành service/process độc lập giao tiếp qua API.
- Hoặc thiết kế tập plugin đóng gói trước vào image và chỉ bật/tắt phần đã được include.

Không giả định thêm một JAR vào thư mục cạnh executable là Native Image sẽ tự nạp được như JVM.

### 9.2 Reflection và framework

Framework dùng reflection, annotation scanning, proxy hoặc serialization có thể chạy tốt trên HotSpot nhưng cần metadata trong Native Image. Kiểm tra hướng dẫn Native Image của framework và phiên bản; nhiều framework hiện đại cung cấp build plugin hoặc metadata được duy trì sẵn.

### 9.3 JNI và native libraries

Native Image có thể liên kết với native code, nhưng cần kiểm tra JNI configuration, ABI, library availability và target platform. Một thư viện JNI hoạt động trên JVM không có nghĩa native executable sẽ tự tìm đúng library ở mọi môi trường.

### 9.4 Build-time initialization

Static initializer chạy trong build time có thể đọc file/config trên máy build hoặc khởi tạo state không nên chia sẻ sang runtime. Kiểm tra mọi class có side effect, random state, clock, locale, timezone, thread hoặc resource acquisition trong static initializer.

### 9.5 Platform dependency

Native executable phụ thuộc OS, architecture, libc/runtime libraries và native dependencies. Build trên Linux x86-64 không tạo binary Windows ARM64. Cần build hoặc cross-compile theo các target được hỗ trợ và kiểm tra runtime image trong container/host thực tế.

## 10. Quan sát và chẩn đoán

### 10.1 HotSpot JIT

Với HotSpot, kết hợp:

- `-XX:+PrintCompilation` hoặc Unified Logging compilation tags được JDK hỗ trợ.
- `jcmd <pid> Compiler.queue` để xem compilation queue khi command có sẵn.
- `jcmd <pid> Compiler.codecache` hoặc diagnostic tương ứng để xem code cache.
- JFR compilation/deoptimization events nếu recording profile và JDK cung cấp.
- CPU profiler để tìm hot methods và xác định code nào tiêu thụ CPU.

Ví dụ:

```bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jfr summary recording.jfr
```

Các diagnostic command và JFR event phụ thuộc JDK/vendor. Xem `jcmd <pid> help` và `jfr metadata` trên đúng runtime.

### 10.2 Native Image

Trong Native Image, một số vấn đề xuất hiện ở build time thay vì runtime:

- Reachability metadata thiếu.
- Class initialization bị chạy sai thời điểm.
- JNI/native library không tìm thấy hoặc không tương thích.
- Resource không được đóng gói.
- Build target không khớp deployment target.

Sử dụng `native-image --verbose` và các build diagnostics được tài liệu phiên bản hỗ trợ để xem quá trình phân tích/biên dịch. Ở runtime, kết hợp OS tools, profiler native và GC/runtime logging mà bản Native Image cung cấp. JFR hoặc monitoring support có thể cần bật khi build và không phải mọi event/command của HotSpot đều có mặt.

### 10.3 Đọc lỗi theo giai đoạn

| Giai đoạn | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Native build | Class/method không reachable hoặc reflection access thiếu | Metadata, tracing agent, framework configuration. |
| Image initialization | Build-time initializer có side effect | Chuyển class sang runtime initialization hoặc sửa initializer. |
| Native startup | Resource/library/config không có | Resource metadata, library path, environment. |
| Native runtime | GC, allocation hoặc native memory pressure | Runtime metrics, OS profiler, heap/GC diagnostics có hỗ trợ. |
| HotSpot warmup | First requests chậm, compilation xuất hiện | JIT compilation, class loading, initialization, workload warmup. |
| HotSpot steady state | CPU hot methods hoặc deoptimization | JFR, compiler logs, profile và code cache. |

## 11. Chọn mô hình theo workload

### 11.1 Khi HotSpot JIT thường phù hợp

- Service chạy lâu, workload ổn định và cần peak throughput.
- Ứng dụng phụ thuộc dynamic class loading hoặc plugin ecosystem.
- Framework/dependency dùng reflection và runtime discovery sâu.
- Cần đầy đủ hệ sinh thái JVM monitoring, debugging và operational tooling.
- Workload thay đổi theo thời gian và hưởng lợi từ profile-guided runtime optimization.

HotSpot vẫn có thể được đóng gói thành container image nhỏ gọn và tối ưu startup bằng CDS, class data sharing, framework AOT processing hoặc các kỹ thuật khác; Native Image không phải cách duy nhất cải thiện startup.

### 11.2 Khi Native Image đáng cân nhắc

- CLI tool hoặc job chạy ngắn, cần process startup nhanh.
- Serverless/function workload nhạy với cold start.
- Microservice có footprint mục tiêu nhỏ và dependency tương thích.
- Ứng dụng có classpath tương đối tĩnh, entry points và resource có thể xác định.
- Build pipeline có thể quản lý native binary theo từng target platform.

Native Image phù hợp nhất khi lợi ích startup/footprint đã được đo và chi phí build/metadata/compatibility được chấp nhận.

### 11.3 Khi cần giữ kiến trúc lai

Một hệ thống có thể dùng HotSpot cho host/plugin runtime dài hạn, đồng thời dùng Native Image cho CLI, sidecar hoặc worker ngắn hạn. Không nhất thiết mọi thành phần phải dùng cùng một execution model.

Nếu plugin không tin cậy hoặc cần lifecycle độc lập, tách process/service có thể tạo boundary tốt hơn cả hai lựa chọn compiler. Quyết định kiến trúc cần tính cả bảo mật, vận hành và resource isolation.

## 12. Quy trình đánh giá trước khi chuyển Native Image

1. **Ghi câu hỏi kinh doanh:** cold start, memory footprint, throughput, cost/instance hay deployment simplicity?
2. **Lập baseline HotSpot:** JDK/vendor, flags, CPU/memory limit, startup, first request, steady-state throughput và p99 latency.
3. **Kiểm kê dynamic features:** reflection, resources, proxies, serialization, JNI, ServiceLoader, custom class loaders và plugin.
4. **Kiểm tra framework support:** dùng plugin/build integration và metadata chính thức của phiên bản đang triển khai.
5. **Build thử Native Image:** ghi build time, peak build RAM, binary size và các metadata cần bổ sung.
6. **Chạy test chức năng:** bao gồm error path, locale, config, serialization, dynamic access và các plugin/resource quan trọng.
7. **Đo cold start:** từ process launch đến readiness, đồng thời đo first request.
8. **Đo steady state:** giữ workload, concurrency, payload, CPU quota và memory limit tương đương.
9. **Đo memory:** RSS/PSS, heap/runtime memory, native allocations và memory sau warmup/steady state.
10. **Kiểm tra vận hành:** logging, metrics, JFR/profiling support, crash diagnostics, shutdown và container compatibility.
11. **Thử PGO nếu phù hợp:** dùng workload đại diện, build lại và đo lợi ích so với binary không PGO.
12. **Ra quyết định theo SLO:** chỉ chuyển khi lợi ích vượt chi phí build, compatibility và vận hành.

## 13. Benchmark công bằng

Không so sánh một lần chạy native executable với một lần chạy HotSpot rồi kết luận. Hãy xác định workload mục tiêu và chạy nhiều lần trong điều kiện tương đương.

### 13.1 Tách cold và warm

| Phép đo | HotSpot | Native Image |
|---|---|---|
| Cold process start | JVM initialization + class loading + application init | Native process/runtime init + application init |
| First request | Có thể chịu interpreter/JIT/class loading | Không có HotSpot JIT warmup, nhưng vẫn có init/cache/I/O |
| Steady state | Đo sau khi JIT/profile ổn định | Đo sau khi runtime/cache/workload ổn định |
| Short-lived total time | Startup và warmup có thể chi phối | Startup thấp có thể là lợi thế |

### 13.2 Kiểm soát biến số

- Cùng CPU architecture, core allocation và power policy.
- Cùng container CPU/memory limits.
- Cùng JDK/GraalVM version được ghi nhận và dependency versions.
- Cùng input, request mix, concurrency và duration.
- Không để một binary chạy trên host rảnh còn binary kia chạy khi CPU bị tranh chấp.
- Đo nhiều lần, báo median và tail/variance phù hợp.
- Lưu raw results, build flags và artifact hash.

### 13.3 Đừng bỏ qua chi phí build

Nếu native executable cần hàng phút build và metadata thủ công, lợi ích cold start có thể không bù được chi phí CI/developer iteration trong một công cụ thay đổi liên tục. Ngược lại, với hàng nghìn invocation ngắn, build một lần có thể giảm đáng kể tổng thời gian và resource tiêu thụ khi chạy.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| GraalVM luôn có nghĩa Native Image. | GraalVM có thể chạy ứng dụng JVM với Graal JIT; Native Image là mô hình AOT riêng. |
| Graal JIT không dùng HotSpot. | Graal JIT trên JVM dùng HotSpot và tích hợp qua JVMCI trong cấu hình được hỗ trợ. |
| Native Image chỉ là JAR được đóng gói thành một file. | Nó phân tích reachability và biên dịch thành executable native với runtime support riêng. |
| Native Image không còn GC. | Native Image vẫn quản lý heap/object và có GC runtime. |
| Native Image luôn nhanh hơn. | Nó thường có lợi thế startup trong nhiều trường hợp; steady-state performance phụ thuộc workload. |
| Native Image luôn dùng ít RAM hơn. | Phải đo RSS/PSS và runtime memory trên workload thực. |
| Không cần reflection metadata cho bất kỳ framework nào. | Reflection/dynamic access cần metadata hoặc integration hỗ trợ phù hợp. |
| Tracing agent đảm bảo metadata đầy đủ. | Agent chỉ thấy code path đã chạy trong quá trình quan sát. |
| `close()` hoặc build thành binary làm plugin động tự hoạt động. | Native Image closed-world model giới hạn việc nạp code tùy ý sau build. |
| PGO biến Native Image thành JIT. | PGO đưa profile vào lần AOT build; không phải runtime JIT thích nghi liên tục. |
| Binary native chạy trên mọi OS/CPU. | Artifact phụ thuộc target OS, architecture và native libraries. |
| Tăng `-Xmx`/đổi GC HotSpot sẽ áp dụng y hệt cho Native Image. | Runtime và collector support khác nhau; phải kiểm tra flags theo đúng bản Native Image. |

## 15. Checklist quyết định và triển khai

### Chọn mô hình

- [ ] Workload quan trọng cold start hay steady-state throughput?
- [ ] Process sống vài giây, vài phút hay nhiều ngày?
- [ ] Có dynamic plugin/class loading không?
- [ ] Framework có reflection/resource metadata được hỗ trợ không?
- [ ] Có JNI hoặc native dependencies không?
- [ ] Cần đầy đủ JFR/jcmd/debugger behavior nào?

### Build Native Image

- [ ] Đã xác nhận OS/architecture/libc target.
- [ ] Đã kiểm tra reflection, resource, proxy, JNI và serialization metadata.
- [ ] Đã rà soát build-time class initialization và static state.
- [ ] Đã chạy tracing agent qua workload đủ đại diện nếu cần.
- [ ] Đã đo build time, peak RAM và executable size.
- [ ] Đã test error paths và các tính năng hiếm.

### Đo và vận hành

- [ ] Có baseline HotSpot và Native Image với cùng workload.
- [ ] Đã đo cold start, first request và steady-state riêng.
- [ ] Đã đo RSS/PSS và GC/runtime memory.
- [ ] Đã xác minh logging, metrics, profiling và crash diagnostics.
- [ ] Đã kiểm thử container/host production-like.
- [ ] Đã ghi rõ lợi ích, trade-off và cách rollback.

## 16. Những điểm cần ghi nhớ

- HotSpot JIT biên dịch code trong runtime sau khi thu thập profile; warmup và deoptimization là một phần của execution model.
- Graal JIT có thể thay C2 trong HotSpot qua JVMCI; ứng dụng vẫn là JVM application.
- GraalVM Native Image AOT phân tích reachability và tạo native executable trong build time; executable tiêu chuẩn không chạy HotSpot tiered JIT.
- Native Image vẫn có runtime support, managed heap, threads và garbage collection.
- Closed-world analysis yêu cầu xác định đủ code, reflection, resource, proxy, serialization và JNI access.
- Tracing agent chỉ quan sát code path đã chạy; metadata cần được kiểm thử và review.
- Build-time initialization có thể đóng gói static state của máy build; class phụ thuộc môi trường phải khởi tạo ở runtime.
- PGO có thể hướng dẫn AOT compiler bằng profile thu trước; đó không phải runtime JIT.
- Native Image thường đáng cân nhắc cho CLI, job ngắn hoặc cold-start-sensitive workload; HotSpot JIT thường phù hợp với service dài hạn, dynamic code và peak throughput.
- So sánh phải tách cold start, first request, steady state, RSS/PSS và build cost trong cùng điều kiện.
- Native binary phụ thuộc target platform; diagnostics và GC flags cần được xác minh theo đúng GraalVM version.

Hãy bắt đầu từ workload và SLO thay vì chọn công nghệ theo tên. Nếu cần runtime thích nghi với profile và nạp code động, HotSpot JIT — có thể dùng Graal JIT — thường là lựa chọn tự nhiên. Nếu cần executable khởi động nhanh, classpath tương đối tĩnh và có thể quản lý metadata/build theo target, Native Image đáng được thử nghiệm. Quyết định cuối cùng phải dựa trên benchmark cold/warm, footprint thực tế, compatibility test và chi phí vận hành.

## 17. Tài liệu tham khảo

- [GraalVM Native Image — Reference Manual](https://www.graalvm.org/latest/reference-manual/native-image/) — mô hình build, reachability và runtime.
- [GraalVM Native Image — Reachability Metadata](https://www.graalvm.org/latest/reference-manual/native-image/metadata/) — reflection, resources, proxies và JNI metadata.
- [GraalVM Native Image — Tracing Agent](https://www.graalvm.org/latest/reference-manual/native-image/metadata/AutomaticMetadataCollection/) — thu thập metadata từ các code path quan sát được.
- [JEP 243: Java-Level JVM Compiler Interface](https://openjdk.org/jeps/243) — giao diện tích hợp compiler như Graal với JVM.
- [JDK Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — recording và event data trong JVM.
