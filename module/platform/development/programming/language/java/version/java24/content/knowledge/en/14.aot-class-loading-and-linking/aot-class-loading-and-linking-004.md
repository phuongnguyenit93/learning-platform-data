# Tạo AOT cache bằng `-XX:AOTMode=create` và `-XX:AOTCache`

> **Chương:** Nạp và liên kết lớp AOT  
> **Module học:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng Java 24 còn hữu ích trên JDK mới, phân biệt tính năng chuẩn với cơ chế phụ thuộc phiên bản và lựa chọn cách xây dựng, kiểm thử, nâng cấp phù hợp.  
> **Mốc cập nhật:** 29/11/2026. JEP 483 đưa **Ahead-of-Time Class Loading & Linking** vào JDK 24 dưới dạng khả năng JVM thông thường, **không phải Java preview language/API**. Trình tự `record → create → sử dụng cache` vẫn áp dụng trên JDK 27; từ JDK 25, [JEP 514](https://openjdk.org/jeps/514) còn cung cấp cách tạo cache tiện hơn bằng `-XX:AOTCacheOutput`. Bài này tập trung giải thích chính xác **`-XX:AOTMode=create` và `-XX:AOTCache`**, đồng thời cập nhật đường vận hành nên dùng trên JDK hiện hành.

## 1. Vì sao JVM cần AOT cache?

Khi một ứng dụng Java khởi động, JVM thường phải tìm class trong JAR/module path, đọc và phân tích bytecode, xác minh, nạp, liên kết và thực hiện những bước chuẩn bị ban đầu. Với ứng dụng có nhiều thư viện, framework, proxy hoặc dependency injection, phần việc này có thể chiếm tỷ lệ đáng kể của **startup** và giai đoạn **warm-up**.

**AOT cache** của HotSpot chuyển một phần công việc có thể làm trước sang giai đoạn chuẩn bị artifact. Sau một lần chạy **training**, JVM tạo cache chứa dữ liệu có thể tái sử dụng khi chạy lại **cùng ứng dụng trong môi trường tương thích**. JEP 483 mở rộng nền tảng Class Data Sharing (CDS) để lưu các class đã được nạp và liên kết từ trước; trên các JDK tiếp theo, AOT cache còn được mở rộng về phương thức tối ưu và dạng đối tượng được lưu.

Điểm cần ghi nhớ:

- **Không phải** công cụ biến Java thành file thực thi native độc lập; ứng dụng vẫn chạy trên JVM với các class, thư viện và cấu hình cần thiết.
- **Không phải** một dạng “tự động cache mọi class có trên classpath”. Training phải đi qua những nhánh hoạt động đại diện; những class chưa gặp vẫn có thể cần xử lý bình thường ở runtime.
- **Không phải** cơ chế thay thế các bài kiểm thử hiệu năng hoặc tính đúng. Tăng tốc, kích thước cache và tiêu thụ bộ nhớ phụ thuộc ứng dụng, JDK, GC và hệ điều hành.
- **Không cần** `--enable-preview` để dùng các cờ AOT trên JDK 24+ hỗ trợ tính năng.

### 1.1. Ba giai đoạn có ý nghĩa khác nhau

```mermaid
flowchart LR
    A["Training / record
Chạy ứng dụng thật"] -->|"app.aotconfig"| B["Assembly / create
Không chạy main"]
    B -->|"app.aot"| C["Production / run
JVM dùng cache"]
    D["Classpath, module path,
JDK, OS/CPU tương thích"] -.-> B
    D -.-> C
```

| Giai đoạn | Có thực thi mã nghiệp vụ `main` không? | Input chủ yếu | Output hoặc tác động |
|---|---|---|---|
| **Training / record** | **Có.** Chạy workload đại diện. | Cùng ứng dụng, các tùy chọn JVM và môi trường gần production. | `.aotconfig` ghi thông tin để tạo cache. |
| **Assembly / create** | **Không.** JVM lắp ráp artifact AOT. | File cấu hình training, ứng dụng/classpath tương ứng và JVM phù hợp. | File cache `.aot`. |
| **Production / consume** | **Có.** Chạy ứng dụng phục vụ công việc. | Artifact ứng dụng, JVM/OS phù hợp, file `.aot`. | JVM cố nạp AOT cache nhằm giảm chi phí startup/warm-up. |

Đừng hiểu `AOTMode=create` là một lệnh “chạy ứng dụng rồi cache lúc thoát”. **`create` là bước lắp ráp riêng**; thao tác chạy để thu thập thông tin xảy ra ở `record`. Từ JDK 25, lệnh `AOTCacheOutput` tự kết hợp hai bước phía sau training, nhưng ngữ nghĩa training và assembly vẫn tồn tại.

## 2. Từ JDK 24 đến JDK 27: tính năng nào vẫn nên dùng?

| JDK | Thay đổi liên quan | Cách vận hành nên hiểu hôm nay |
|---|---|---|
| **24** | [JEP 483](https://openjdk.org/jeps/483) — AOT Class Loading & Linking, định dạng cache và các cờ `AOTMode=record/create`, `AOTConfiguration`, `AOTCache`. | Quy trình **ba giai đoạn** là đường cơ bản để hiểu và kiểm tra. |
| **25** | [JEP 514](https://openjdk.org/jeps/514) — Ahead-of-Time Command-Line Ergonomics; [JEP 515](https://openjdk.org/jeps/515) — Ahead-of-Time Method Profiling. | Có thể tạo cache bằng **một lệnh training** `-XX:AOTCacheOutput=file.aot`; cache giúp JVM tận dụng profile đã ghi nhận để warm-up tốt hơn. |
| **26** | [JEP 516](https://openjdk.org/jeps/516) — AOT Object Caching with Any GC. | Cơ chế cache object được mở rộng cho mọi GC, gồm cả ZGC; vẫn cần kiểm thử theo runtime/GC đích. |
| **27** | AOT cache tiếp tục được hỗ trợ; chế độ `-XX:AOTMode=required` là cách đặt tên rõ ràng cho fail-fast. | **`auto`** phù hợp production vì có thể chạy tiếp khi cache không dùng được; **`required`** phù hợp kiểm tra độ tương thích và pipeline chặt chẽ. Không khuyến nghị tên alias `on` cho cấu hình mới. |

**Lưu ý về phiên bản:** File cache được tạo theo **một bản JDK phát hành cụ thể**, kiến trúc/OS và ứng dụng; **không copy `app.aot` từ JDK 24 sang JDK 27 để tái sử dụng**. Việc tính năng được duy trì trên JDK mới không làm artifact `.aot` trở thành định dạng chuyển giao độc lập với JVM.

## 3. Ý nghĩa chính xác của bốn cờ quan trọng

| Cờ | Dùng ở bước nào? | Ý nghĩa |
|---|---|---|
| `-XX:AOTMode=record` | Training | JVM **chạy ứng dụng**, ghi nhận những đặc điểm cần cho cache. Trên JDK 24 cần kết hợp `AOTConfiguration`; trên JDK 25+ có thể dùng `AOTCacheOutput`. |
| `-XX:AOTConfiguration=app.aotconfig` | `record` và `create` | Ở `record`: đường dẫn **ghi** file thông tin training; ở `create`: đường dẫn **đọc** file đó. |
| **`-XX:AOTMode=create`** | **Assembly** | Yêu cầu JVM **lắp ráp cache** từ thông tin đã record. Không chạy ứng dụng chính. |
| **`-XX:AOTCache=app.aot`** | **Assembly hoặc production** | Ở `create`: vị trí **ghi** cache. Ở `auto/required`: vị trí **đọc** cache. |
| `-XX:AOTCacheOutput=app.aot` | Training trên JDK 25+ | Vị trí **ghi** cache trong workflow gộp: JVM record và khởi động **một JVM thứ hai** để làm assembly. |
| `-XX:AOTMode=auto` | Production | Thử nạp cache tương thích; nếu không dùng được, JVM **tiếp tục chạy không có cache**. Mặc định khi không chỉ định `AOTMode`. |
| `-XX:AOTMode=required` | Kiểm tra/fail-fast trên JDK 27 | Bắt buộc có cache hợp lệ; nếu thiếu/không tương thích thì **dừng khởi động**. |
| `-XX:AOTMode=off` | Kiểm tra baseline | Chạy mà không dùng AOT cache; các tùy chọn AOT liên quan bị bỏ qua. |

### 3.1. Vì sao `AOTCache` lúc tạo lại khác lúc chạy?

Cùng một cờ `-XX:AOTCache=app.aot` có **vai trò tùy chế độ**:

```text
record:  -XX:AOTConfiguration=app.aotconfig   → ghi dữ liệu training
create:  -XX:AOTConfiguration=app.aotconfig
         -XX:AOTCache=app.aot                  → đọc config, ghi cache
run:     -XX:AOTCache=app.aot                  → đọc cache để tối ưu
```

Nếu chạy ngay `-XX:AOTMode=create -XX:AOTCache=app.aot` mà **chưa có `AOTConfiguration` đã record**, JVM không có dữ liệu đầu vào cần thiết cho assembly. Một file `.aotconfig` **không** phải cache sẵn để dùng với `-XX:AOTCache` ở production.

### 3.2. Đừng ghép tùy chọn ghi cache và đọc cache sai cách

Trên JDK 25–27, **`-XX:AOTCacheOutput` và `-XX:AOTCache` không được dùng đồng thời** trong cùng invocation. Chúng có mục đích khác nhau: một bên yêu cầu tạo artifact sau training, một bên chỉ định artifact cần dùng hoặc ghi ở `create` thủ công. Chọn một workflow:

- **Ba giai đoạn**: dùng `AOTConfiguration` khi record, `AOTConfiguration + AOTCache + AOTMode=create` khi assembly, `AOTCache` khi runtime.
- **Hai giai đoạn từ JDK 25**: dùng `AOTCacheOutput` để record và tự assembly, rồi dùng `AOTCache` cho runtime.

Không đặt `-XX:AOTMode=create` vào command start server ở production: bước đó **không khởi chạy ứng dụng**.

## 4. Bài thực hành đầy đủ: tạo cache ba giai đoạn

Ví dụ dưới đây dùng một chương trình Java không phụ thuộc framework, package hay thư viện ngoài. Nó tạo một lượng công việc vừa đủ để quan sát luồng startup/training; hiệu năng của ứng dụng nhỏ có thể không tăng đáng kể, vì overhead process/JVM và đo lường có thể lớn hơn lợi ích AOT.

### 4.1. Chuẩn bị chương trình

File `AotCacheDemo.java`:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class AotCacheDemo {
    static Map<Integer, Long> countByLength(List<String> names) {
        return names.stream()
                .collect(Collectors.groupingBy(
                        String::length, Collectors.counting()));
    }

    public static void main(String[] args) {
        var names = List.of("java", "aot", "cache", "class", "linking");
        var counts = countByLength(names);
        System.out.println("today=" + LocalDate.now());
        System.out.println("lengths=" + counts);
    }
}
```

Biên dịch với JDK 24+:

```bash
java --version
javac --version
javac --release 24 -d classes AotCacheDemo.java
```

Chạy baseline **không dùng AOT cache**:

```bash
java -XX:AOTMode=off -cp classes AotCacheDemo
```

Kết quả minh họa gồm ngày chạy hiện hành và số tên theo độ dài; ngày và thứ tự hiển thị entries của `Map` không nên bị dùng như chỉ số đo tính đúng của AOT:

```text
today=2026-11-29
lengths={3=1, 4=1, 5=2, 7=1}
```

**Lưu ý:** Giá trị ngày phụ thuộc thời điểm/hệ thống thực tế; số liệu trong ví dụ xuất phát từ chuỗi trong mã. Lệnh `--release 24` tạo bytecode target Java 24; không phải lựa chọn phù hợp nếu sản phẩm cần chạy JVM 21. Không cần `--enable-preview` vì code ví dụ và AOT flags không dùng tính năng preview.

### 4.2. Bước 1 — `record`: thu thập cấu hình

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=demo.aotconfig -cp classes AotCacheDemo
```

**Điều diễn ra:** JVM chạy `AotCacheDemo.main(...)`, thu thập thông tin từ các class, thao tác liên kết và một phần hoạt động có thể tối ưu AOT. Khi training hoàn tất bình thường và ghi dữ liệu thành công, có file `demo.aotconfig`.

Đối với web service, *record* không nên chỉ chạy một request rỗng hoặc khởi tạo container rồi thoát. Hãy chạy workload representative (API endpoints, dependency injection, JSON serialization, JDBC startup, những nhánh nóng), sau đó cho ứng dụng dừng sạch. Nếu dùng service không tự thoát, cần có quy trình kết thúc training có kiểm soát, thay vì kill process ngay khi chưa ghi xong.

### 4.3. Bước 2 — **`create`: tạo `demo.aot` từ cấu hình**

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=demo.aotconfig -XX:AOTCache=demo.aot -cp classes
```

**Bước này là trọng tâm bài học.** Nó đọc `demo.aotconfig` của bước 1, sử dụng định nghĩa class trên classpath hiện tại để **tạo artifact `demo.aot`**, nhưng **không gọi `main()`**. Vì vậy lệnh mẫu kết thúc ở `-cp classes`; không cần cung cấp `AotCacheDemo` làm main class ở bước create.

Những điều kiện thiết yếu:

1. File `demo.aotconfig` **đã tồn tại và đọc được**, đúng dữ liệu từ bản ứng dụng đã training.
2. Cùng JDK release, OS/CPU architecture, cách đóng gói và dependencies liên quan phải được duy trì.
3. Đường dẫn `classes` phải tham chiếu tới cùng classfile tương ứng với giai đoạn record; **không recompile/thay JAR giữa hai bước** mà không đánh giá lại.
4. Có quyền **ghi** file `demo.aot` và đủ dung lượng đĩa/tài nguyên cho JVM assembly.
5. Nếu ứng dụng dùng `-jar`, `--module-path` hoặc JVM flags ảnh hưởng module graph/class linking, hãy giữ command line nhất quán giữa record/create/runtime.

Kết quả mong đợi là file nhị phân `demo.aot`. **Không mở hoặc sửa file này thủ công**; nó không phải tệp cấu hình text và không phải một file JAR.

### 4.4. Bước 3 — chạy ứng dụng với cache

```bash
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

Ở JDK 24 và 27, khi có `-XX:AOTCache` mà không đặt `-XX:AOTMode`, chế độ phù hợp là **`auto`**. JVM cố sử dụng cache; nếu cache không phù hợp, chế độ auto cho phép chạy tiếp mà không dựa vào artifact đó. Để xác minh cache thực sự được nhận, dùng logging/kiểm tra bắt buộc được nêu ở phần sau.

**Đừng chỉ so output để chứng minh AOT được dùng:** kết quả nghiệp vụ của ứng dụng phải giống nhau **cả khi có và không có cache**. Cách đo việc cache được dùng là xem log AOT và số liệu startup/warm-up.

## 5. Quy trình rút gọn cho JDK 25–27: `-XX:AOTCacheOutput`

JEP 514 bổ sung cách tạo cache tiện hơn. Một invocation thực hiện **training**, và khi kết thúc JVM khởi động **một JVM thứ hai** để hoàn tất assembly:

```bash
# Chạy bằng JDK 25+ thực sự, thay "classes" bằng artifact ứng dụng thực:
java -XX:AOTCacheOutput=demo.aot -cp classes AotCacheDemo

# Khi quá trình training + assembly hoàn tất, dùng cache ở runtime:
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

Trong cách này không phải tự quản lý file trung gian `.aotconfig`. **Tuy vậy, `AOTMode=create` không mất đi**: nó vẫn là giai đoạn assembly về mặt chức năng, chỉ được JVM điều phối giúp.

| Quy trình | Số invocation do người vận hành gọi | Ưu điểm | Khi nào chọn? |
|---|---:|---|---|
| **Ba giai đoạn `record → create → run`** | 3 | Có thể tách training và assembly, lưu `.aotconfig` để kiểm tra, chủ động cấp tài nguyên riêng cho bước create. | Khi cần CI rõ từng bước, tuning memory, tái hiện artifact hoặc train trên máy giới hạn tài nguyên. |
| **Hai giai đoạn `AOTCacheOutput → run`** | 2 | Đơn giản hơn, ít file và ít thao tác người vận hành. | Phù hợp ứng dụng tương thích JDK 25–27, môi trường training đủ tài nguyên cho JVM assembly. |

### 5.1. Chi phí của JVM con khi dùng `AOTCacheOutput`

Lệnh gộp **không đồng nghĩa một JVM là đủ tài nguyên**. Trong thời điểm assembly, JDK có thể khởi tạo JVM phụ với các thiết lập heap liên quan; theo hướng dẫn của nhóm Java, trên máy/container bị giới hạn RAM, ngân sách cần thiết có thể lớn hơn nhiều so với chạy một JVM application thông thường. Đặc biệt khi có `-Xms/-Xmx` lớn, cần tính đến peak memory của quá trình tạo cache.

Hệ quả thực tế: nếu training chạy trong container nhỏ còn assembly cần RAM/CPU đáng kể, **quy trình ba giai đoạn** vẫn có giá trị trên JDK hiện hành. Có thể sử dụng `JDK_AOT_VM_OPTIONS` để truyền tùy chọn cho JVM assembly thứ hai, theo tài liệu `java` của JDK đang dùng; không thay đổi tùy tiện các tùy chọn có ảnh hưởng tới tính tương thích.

## 6. Chế độ `auto` và `required`: bảo đảm thế nào về việc nạp cache?

### 6.1. Production: ưu tiên `auto` với log

```bash
# JDK 27, ứng dụng vẫn chạy khi cache không thể sử dụng:
java -XX:AOTMode=auto -XX:AOTCache=demo.aot -Xlog:aot -cp classes AotCacheDemo
```

Nếu cache bị thiếu, hỏng hoặc không tương thích, **`auto` tiếp tục chạy không có cache**. Điều này thích hợp vận hành vì JVM flags có thể bị ảnh hưởng bởi launcher, container, monitoring agent hoặc môi trường triển khai. Nhưng fallback âm thầm làm **mất lợi ích hiệu năng**, nên logging/metrics phải phát hiện sớm.

### 6.2. CI/debug trên JDK 27: dùng `required` để fail-fast

```bash
# Nếu cache không nạp được, JVM dừng thay vì âm thầm bỏ qua:
java -XX:AOTMode=required -XX:AOTCache=demo.aot -Xlog:aot -cp classes AotCacheDemo
```

Trong JDK 27, `required` là tên được khuyến nghị thay cho alias **`on`** cũ. **Không khuyên dùng `AOTMode=on` trong cấu hình mới** vì alias này có thể bị deprecate hoặc gỡ ở bản sau. Nếu phải kiểm tra môi trường **JDK 24**, tài liệu bản đó dùng `AOTMode=on` cho fail-fast — chỉ giữ tên này khi đọc hoặc di chuyển launcher lịch sử.

**Không mặc định đặt `required` cho production:** một cờ monitoring/JVMTI được tiêm vào runtime, hoặc thay đổi classpath, có thể khiến ứng dụng **không khởi động được**. Dùng `required` cho CI compatibility gate hoặc môi trường được kiểm soát chặt, còn production thường ưu tiên `auto` kèm alert khi cache bị bỏ qua.

### 6.3. Lệnh chẩn đoán theo JDK

```bash
# JDK 27: xem AOT logs
java -XX:AOTMode=auto -XX:AOTCache=demo.aot -Xlog:aot -cp classes AotCacheDemo

# Đo baseline không dùng cache
java -XX:AOTMode=off -cp classes AotCacheDemo
```

JDK 24 mô tả `-Xlog:cds` như một cách xem chi tiết khi AOT cache không dùng được, còn tài liệu JDK 27 khuyên `-Xlog:aot`. **Không sao chép nguyên bộ tag logging giữa các JDK mà không kiểm tra hỗ trợ**; xem `java -Xlog:help` trên đúng JVM khi cần mức `debug/trace` sâu hơn.

## 7. Tính tương thích: cache gắn với artifact và môi trường

Theo hướng dẫn `java` của JDK 24–27, AOT cache **đặc thù cho một ứng dụng**, **một JDK release**, **một OS/CPU architecture**. Ngoài những điều kiện này, một số JVM flags và thao tác thay đổi class/linking có thể làm cache không sử dụng được.

### 7.1. Ma trận thay đổi và quyết định tái tạo

| Thay đổi | Hành động đề xuất | Giải thích |
|---|---|---|
| Thay JDK 24 thành 25, 26 hoặc 27 | **Tạo cache mới** bằng JDK đích. | Cache không phải artifact dùng xuyên các JDK release. |
| Thay build JAR/classfile hoặc dependency | **Record/create lại**. | Classpath, nội dung class và đồ thị liên kết đã thay đổi. |
| Thay `-cp`, `-jar`, `--module-path` | **Đánh giá lại và tạo cache mới**. | Cache phụ thuộc cách biểu diễn ứng dụng và đường tìm class. |
| Chuyển Windows sang Linux, x64 sang AArch64 | **Tạo trên môi trường tương thích**. | Phụ thuộc OS và CPU architecture. |
| Thay module graph (ví dụ `--add-modules`) | **Kiểm tra cache và tạo lại nếu cần**. | Class/linking phụ thuộc trạng thái module. |
| Thêm agent có JVMTI class-file-load hook hoặc rewrite bytecode | **Kiểm chứng nghiêm ngặt**, có thể phải bỏ AOT hoặc đổi thiết kế. | Một số agent/tùy chọn tương tác không tương thích với AOT class linking. |
| Thay GC ở JDK 24/25 sang ZGC | **Benchmark và kiểm tra khả năng object cache**; xem cải tiến JDK 26. | JEP 516 mở rộng cache đối tượng cho mọi GC từ JDK 26. |
| Thay database URL hoặc secret tại runtime | Không phải lý do duy nhất để rebuild class cache, nhưng **kiểm tra khởi tạo/cấu hình**. | Không được dựa vào thông tin môi trường nhạy cảm hoặc side effect từ training. |
| Chỉ thay mức log ngoài JVM hoặc dữ liệu request | Thường không thay đổi classpath; vẫn kiểm thử startup. | Tác động phụ thuộc library, agent và startup paths thực tế. |

Đừng chia sẻ một `.aot` như “thư viện chung” cho nhiều microservice khác nhau, ngay cả khi chúng dùng cùng bộ JAR frameworks. Việc cache ứng dụng A chạy được cho B không được API bảo đảm.

### 7.2. `-XX:+AOTClassLinking` và các cờ JPMS

`-XX:+AOTClassLinking` cho phép tối ưu sâu hơn như giải quyết một số liên kết `invokedynamic` sớm, nhưng các cache đã liên kết AOT có **ràng buộc tương thích chặt hơn**. Khi chỉ định `-XX:AOTMode=...`, JDK mặc định bật AOT class linking; nếu thật sự cần tắt để kiểm tra, có `-XX:-AOTClassLinking`.

Các tình huống cần thận trọng gồm `--patch-module`, `--upgrade-module-path`, `--limit-modules`, thay đổi các module roots, JVMTI và những agent can thiệp class loading. Nhiều tùy chọn này có thể làm CDS/AOT không khả dụng hoặc giảm mức tối ưu. Cần đối chiếu **log thực tế** thay vì cố ép AOT bằng nhiều JVM flags cho đến khi không còn lỗi.

Không dùng `--add-exports`/`--add-opens` hoặc internal APIs chỉ nhằm “bật được cache”: mở quyền package là một quyết định bảo mật và đóng gói độc lập với AOT.

## 8. Training đại diện: lấy dữ liệu gì để tạo cache hữu ích?

Một AOT cache chỉ có giá trị lớn khi training **đi qua những lớp thật sự được dùng sớm** trong production. Với web service, training quá ngắn hoặc chạy một CLI “Hello World” riêng rồi dùng cache cho HTTP server thường cho lợi ích hạn chế hoặc không tương thích.

### 8.1. Checklist một buổi training

1. **Giữ artifact tương ứng deployment**: JAR, dependencies, packaging (đặc biệt ứng dụng dùng nested/fat JAR), module path và phiên bản JDK.
2. **Khởi động đúng entrypoint** của ứng dụng hoặc training entrypoint được framework hỗ trợ, tránh tự tạo classloader khác không đại diện production.
3. **Đi qua những thao tác khởi động chính**: DI/container initialization, JSON codecs, security filters, reflection, định tuyến, serialization, các thư viện được nạp sớm.
4. **Cho ứng dụng kết thúc gọn** sau khi đủ thông tin, bảo đảm `.aotconfig`/cache được ghi hoàn tất. Với dịch vụ chạy lâu, cần tín hiệu shutdown hoặc cơ chế kết thúc training phù hợp.
5. **Không đưa dữ liệu nhạy cảm** (token, password, private key) vào workload/log/metadata của pipeline build; xem cache là artifact nội bộ phải quản lý quyền truy cập.
6. **Kiểm tra cache thực sự được tạo** và khởi chạy được trong chế độ kiểm tra bắt buộc/ghi log trên JVM đích.
7. **Thử lại với workload khác** nếu những đường khởi động có tính điều kiện (feature flags, tenant, region, configuration).

**Quan trọng:** Giai đoạn training **chạy code thật**. Nếu code đọc database, gửi email, thực hiện migration hoặc gọi API ghi dữ liệu, side effects cũng có thể xảy ra. Cần dùng sandbox/staging và cấu hình an toàn, không chỉ “bật AOT rồi thử trên production”.

### 8.2. Framework packaging có thể ảnh hưởng class loading

Ứng dụng đóng gói bằng một launcher đặc biệt (ví dụ executable/fat JAR có nested JARs) có thể khác ứng dụng dùng classpath thông thường về class loader và cách tìm class. Khi framework có hướng dẫn AOT/cache chính thức, nên tuân thủ cách extract/packaging đó. **Giữ cùng cách chạy ở training và production**; không tự động coi `java -cp classes ...` từ bài thực hành là mẫu chuẩn để triển khai mọi Spring Boot executable JAR.

## 9. Đánh giá hiệu năng đúng cách

Mục tiêu của AOT cache thường là giảm **startup time** và cải thiện **warm-up**, không phải tăng throughput ổn định trong mọi bài toán.

### 9.1. Nên đo gì?

| Metric | Cách đánh giá | Lưu ý |
|---|---|---|
| **Time to main / first response** | So sánh thời gian khởi chạy đến mốc có ý nghĩa với service. | Tránh dùng riêng thông báo `main()` nếu framework còn khởi tạo sau đó. |
| **Readiness latency** | Đo thời gian đến khi endpoint sẵn sàng phục vụ request, lặp nhiều lần. | Một health endpoint trả sớm có thể chưa phản ánh service đã warm-up. |
| **Warm-up latency** | Đo p50/p95/p99 của những request đầu tiên hoặc throughput ban đầu. | JEP 515 (JDK 25) giúp JVM tận dụng method profiling được ghi lại; lợi ích tùy workload. |
| **Peak RSS/heap và đĩa** | Đo khi tạo và dùng cache, kích thước `.aot` và file `.aotconfig`. | Cache cũng tiêu thụ disk/memory; workflow gộp có thể cần JVM assembly phụ. |
| **Functional equivalence** | Chạy cùng smoke/integration tests có và không có cache. | Output khác nhau là lỗi cần điều tra, không phải “AOT giúp chạy nhanh hơn”. |
| **Cache hit / fallback** | Kiểm tra `-Xlog:aot` hoặc chế độ `required` ở môi trường kiểm soát. | Một ứng dụng chạy thành công không chứng minh cache đã được nạp. |

### 9.2. Quy trình benchmark tối thiểu

1. Dùng **một bộ artifact** và cùng cấu hình môi trường, JVM vendor, container limits, GC, classpath/module path.
2. Chạy nhiều lần **không cache** với `-XX:AOTMode=off`, thu thập startup/readiness, p95 latency và memory.
3. Tạo cache bằng training đại diện, xác nhận cache dùng được trên bản runtime đích.
4. Chạy nhiều lần **có cache** với `-XX:AOTCache=...`, kiểm tra log AOT để chắc chắn không fallback.
5. So sánh phân phối các lần đo, không lấy một giá trị nhanh nhất hoặc số liệu của máy khác làm SLA của hệ thống.
6. Chạy lại khi cập nhật JDK, dependency, OS/architecture hoặc GC; các tối ưu JVM có thể thay đổi theo release.

Không đánh đồng AOT cache với **GraalVM Native Image** hoặc một công cụ compile toàn bộ bytecode thành native executable. Hai hướng có trade-offs, packaging và vòng đời khác nhau; JEP 483 chủ yếu chuyển công việc nạp/liên kết class sang giai đoạn chuẩn bị, còn JIT trên JVM vẫn là thành phần của vận hành.

## 10. Triển khai trong CI/CD và container

### 10.1. Pipeline minh họa (ba giai đoạn)

```mermaid
flowchart TD
    A["Build và test JAR ứng dụng"] --> B["Chạy training / record trên artifact cố định"]
    B --> C["Lưu app.aotconfig"]
    C --> D["Assembly create → app.aot"]
    D --> E["Smoke test: required + đúng JVM đích"]
    E --> F{"Pass?"}
    F -->|"Không"| X["Fail build / điều tra / rebuild"]
    F -->|"Có"| G["Đóng gói app + app.aot"]
    G --> H["Production: auto + AOT logs"]
    H --> I["Theo dõi startup và cache fallback"]
```

Ví dụ khi build tạo được `app.jar` có Main-Class hợp lệ:

```bash
# 1. Training
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar

# 2. Assembly: không thực thi ứng dụng
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar

# 3. Smoke test và triển khai; JDK 27 trở lên:
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
```

**Chú thích:** Các lệnh là mẫu cho một ứng dụng được đóng gói thông thường. Nếu ứng dụng là server không tự thoát, bước training phải có cơ chế dừng để ghi cấu hình; không gọi production request trên pipeline build nếu có side effects. Một số frameworks cần layout/launcher riêng để AOT xử lý classpath đúng.

### 10.2. Đóng gói cache như một artifact đi cùng ứng dụng

- Gắn version/tag của `app.aot` theo build artifact, JDK release, kiến trúc, hệ điều hành (và khi cần theo GC/options). Không tái sử dụng tên file cố định mà không bảo đảm cache được tạo từ source/package mới nhất.
- Tạo artifact trong build pipeline hoặc môi trường training được bảo vệ; kiểm tra checksum và quyền file, giữ khả năng rollback về **chạy không cache**.
- Bảo đảm container image có đủ `app.jar`, dependencies và `app.aot` với đường dẫn ổn định; JVM runtime trong image phải tương thích với JVM dùng khi tạo cache.
- Dùng `auto` để không chặn việc phục vụ nếu có cache mismatch ngoài dự kiến, nhưng có cảnh báo cho AOT fallback để phát hiện mất tối ưu.
- Tách cache theo CPU architecture với multi-arch Docker image; không sao chép cache x64 sang arm64.
- Giới hạn nguồn lực khi dùng `AOTCacheOutput`; JVM assembly phụ có thể làm build vượt container memory limit dù training riêng vẫn thành công.

## 11. Phân tích tình huống thường gặp

### Tình huống A — Tạo cache thất bại ngay ở bước `create`

**Triệu chứng:** `record` chạy xong, nhưng `create` báo lỗi về file `.aotconfig`, classpath hoặc quyền ghi.

**Kiểm tra theo thứ tự:** Xác nhận file training đã ghi hoàn tất, đường dẫn cấu hình đúng; dùng **cùng release JVM**, application artifacts, classpath và module settings như record; kiểm tra quyền ghi và dung lượng đĩa. **Không** chạy lại `create` bằng một app JAR đã được rebuild nhưng vẫn dùng config cũ.

### Tình huống B — Ứng dụng chạy nhưng không tăng tốc

**Triệu chứng:** `java -XX:AOTCache=app.aot -jar app.jar` vẫn chạy thành công nhưng startup không đổi.

**Điều tra:** Dùng logging AOT để kiểm tra có fallback `auto` không; đo overhead thực sự của application, mức bao phủ của training, tỷ lệ class loaded/linked và tài nguyên I/O. Một ứng dụng nhỏ, startup bị chặn bởi network/DNS/database hoặc chờ I/O ngoài JVM có thể ít hưởng lợi từ AOT.

### Tình huống C — Agent observability khiến cache không còn dùng được

**Triệu chứng:** Bản chạy staging không có agent dùng cache tốt, nhưng production bật APM agent thì AOT bị từ chối hoặc fallback.

**Điều tra:** Kiểm tra `javaagent`/JVMTI class-file-load hooks, options và class loader. Tạo và xác minh cache theo **đúng điều kiện runtime mục tiêu** nếu agent tương thích; nếu không, chấp nhận chạy không cache hoặc thay đổi cách instrumentation. Không tắt monitoring quan trọng chỉ để cưỡng ép AOT.

### Tình huống D — Container đổi nền tảng hoặc nâng JDK

**Triệu chứng:** Cache tạo trên builder x64/JDK 25 nhưng image arm64/JDK 27 không sử dụng được.

**Giải pháp:** Rebuild cache cho từng JDK release và mỗi nền tảng đích; gắn cache vào manifest/artifact tương ứng. Không dùng lại `.aot` chỉ vì cùng một tên ứng dụng hoặc cùng Java source.

### Tình huống E — Training quá ngắn hoặc gây side effects

**Triệu chứng:** Cache nhỏ, ít cải thiện hoặc quá trình record gửi thông báo/ghi database không mong muốn.

**Giải pháp:** Dùng workload representative trong staging, bật những đường khởi động quan trọng mà không thực hiện side effects nguy hiểm. Với framework có startup hook, dùng cơ chế kết thúc training chính thức và kiểm thử việc shutdown sạch; không gắn training vào production traffic thực.

## 12. Bảng lỗi và cách khắc phục

| Thông báo / dấu hiệu | Nguyên nhân có khả năng | Hướng xử lý |
|---|---|---|
| `AOTMode=create` không tạo cache | Thiếu `AOTConfiguration` hợp lệ hoặc không có đường dẫn cache output. | Record trước rồi chạy `create` có đủ `-XX:AOTConfiguration` và `-XX:AOTCache` (hoặc output tương ứng ở JDK mới). |
| `AOTConfiguration file not found` hoặc không đọc được | Sai thư mục làm việc, file chưa ghi, lỗi quyền truy cập. | Dùng đường dẫn rõ ràng, xác minh file sau training, kiểm tra permissions. |
| `.aot` không tồn tại sau `record` Java 24 | `record` chỉ ghi `.aotconfig`; chưa chạy assembly. | Tiếp tục `-XX:AOTMode=create`. Trên JDK 25+ có thể chọn `AOTCacheOutput`. |
| JVM start thành công nhưng không dùng cache | `auto` fallback khi cache thiếu/không tương thích. | Xem `-Xlog:aot` (JDK 27), dùng `required` khi test trong môi trường kiểm soát. |
| `required` làm JVM dừng | Cache không tồn tại, không phù hợp hoặc JVM flags không tương thích. | Tạo lại cache đúng môi trường, xem log, chuyển production về `auto` khi cần. |
| `AOTMode=on` xuất hiện trong config Java 27 | Alias cũ, được khuyến cáo chuyển sang `required`. | Đổi sang `required` cho fail-fast hoặc `auto` cho production. |
| JVM từ chối `AOTCacheOutput` cùng `AOTCache` | Dùng đồng thời option ghi và đọc artifact trong một invocation. | Chọn workflow gộp **hoặc** ba giai đoạn, không trộn cờ. |
| Cache không dùng sau nâng JDK hoặc đổi OS/CPU | Artifact không dùng xuyên release/nền tảng. | Re-record và re-create bằng JDK/môi trường đích. |
| `javaagent` làm mất khả năng dùng cache | JVMTI / class file transformation gây incompatibility. | Xem JVM/agent options, test với cấu hình monitoring thực tế. |
| Startup không cải thiện | Workload training không đại diện, ứng dụng nhỏ hoặc bottleneck ngoài class loading. | Đo startup stages, làm training representative, không kỳ vọng tăng tốc tuyệt đối. |
| Build một-lệnh `AOTCacheOutput` hết RAM | JVM assembly phụ có thêm nhu cầu heap/CPU. | Dùng ba giai đoạn và cấp tài nguyên riêng cho assembly hoặc điều chỉnh môi trường build. |
| Training không kết thúc | Server chạy vô hạn; chưa có quy trình stop record. | Dùng hook/shutdown sạch hoặc cơ chế quản trị theo JDK, đợi file ghi hoàn tất. |
| Cache không tương thích khi đổi module flags | Module graph, class linking hoặc cách đóng gói khác training. | Đồng bộ launcher, regenerate cache, kiểm tra các flags JPMS và CDS restrictions. |

## 13. Lệnh kiểm tra và câu hỏi tự luyện

### Bài 1 — Quy trình ba giai đoạn

Cho `AotCacheDemo.java` trong mục 4, hãy giải thích vai trò của:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=demo.aotconfig -cp classes AotCacheDemo
java -XX:AOTMode=create -XX:AOTConfiguration=demo.aotconfig -XX:AOTCache=demo.aot -cp classes
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

**Gợi ý:** Lệnh đầu chạy ứng dụng và ghi cấu hình; lệnh thứ hai **không chạy `main`** mà tạo cache; lệnh thứ ba sử dụng cache khi chạy ứng dụng.

### Bài 2 — Sai thứ tự và thiếu input

Thử suy luận điều gì xảy ra khi gọi `-XX:AOTMode=create -XX:AOTCache=demo.aot` trước khi record, hoặc đổi classpath sang một thư mục không còn chứa classes đã training. **Gợi ý:** Create phải có thông tin cấu hình đúng và ứng dụng tương thích; không thể tạo từ một cache file name trống.

### Bài 3 — Cache fallback

Trên JDK 27, chạy cùng ứng dụng với `-XX:AOTMode=auto` rồi `-XX:AOTMode=required` trong khi cố ý dùng đường dẫn cache không tồn tại **trong môi trường thử nghiệm**. Hãy mô tả khác biệt. **Gợi ý:** auto tiếp tục không cache; required dừng để phát hiện sai cấu hình.

### Bài 4 — Đổi phiên bản JDK

Một cache được tạo bằng JDK 24, nhưng ứng dụng đã nâng lên JDK 27. Cần giữ nguyên file `.aot` hay tạo lại? **Gợi ý:** Tạo cache mới từ artifact và JVM đích; dữ liệu cache phụ thuộc JDK release và nền tảng.

### Bài 5 — Quy trình JDK 25+

Thay ba giai đoạn bằng:

```bash
java -XX:AOTCacheOutput=demo.aot -cp classes AotCacheDemo
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

Hãy giải thích sự khác biệt về việc quản lý file trung gian và vì sao workflow gộp vẫn có JVM assembly phụ. **Gợi ý:** Xem JEP 514 và mục 5 của bài.

### Bài 6 — Triển khai có agent

Một ứng dụng dùng `-javaagent` để quan sát class loading. CI tạo cache không có agent, còn production có agent. Hãy lập checklist về tương thích, logging, smoke tests và phương án fallback. **Gợi ý:** Không cho phép `required` chặn một dịch vụ production nếu môi trường không bảo đảm tương thích.

### Bài 7 — Benchmark

Đo ít nhất 20 lần startup của một ứng dụng có framework với và không có cache; ghi p50/p95 thời gian đến readiness, kích thước cache và peak RSS. Ghi lại phiên bản JDK, CPU, hệ điều hành, heap, GC và cách training. **Gợi ý:** Một bài benchmark thiếu các thông tin này khó được sử dụng để quyết định rollout.

## 14. Kết luận áp dụng đến JDK 27

Để **tạo AOT cache bằng `-XX:AOTMode=create`**, trước tiên phải **chạy training** bằng `-XX:AOTMode=record -XX:AOTConfiguration=...`. Sau đó gọi **`-XX:AOTMode=create -XX:AOTConfiguration=... -XX:AOTCache=...`**; JVM đọc cấu hình và lắp ráp file `.aot` **mà không chạy ứng dụng**. Cuối cùng chạy với **`-XX:AOTCache=...`** để JVM thử tái sử dụng cache, giảm công việc startup/warm-up.

Ở JDK 25–27, `-XX:AOTCacheOutput=...` cung cấp workflow gọn hơn và phù hợp nhiều dự án, nhưng quy trình ba giai đoạn vẫn có ích khi cần tách tài nguyên training/assembly hoặc điều tra cache. JDK 27 ưu tiên `auto` ở production (có fallback và monitoring), `required` khi xác minh chặt trong CI; tránh khuyến nghị alias `on` đang được thay thế.

Cache chỉ có giá trị cho **đúng ứng dụng, đúng JVM release và nền tảng tương thích**, với cấu hình class loading/linking phù hợp. Không giữ cache cũ khi nâng JDK 24 lên 27; tạo lại, kiểm tra tính đúng, hiệu năng, tương tác JVMTI/agent và khả năng rollback. Cơ chế này vẫn là một phần có giá trị của Project Leyden, nhưng không thay thế native image, không làm mất yêu cầu test startup/warm-up và không bảo đảm tăng tốc theo một con số cố định.

## 15. Nguồn chính thức và hướng đọc tiếp

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — nền tảng AOT cache từ JDK 24, cache tính nhất quán và giới hạn AOT class linking.
2. [Oracle JDK 24 — `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — các cờ `AOTMode=record/create`, `AOTConfiguration`, `AOTCache` và đường ba giai đoạn gốc.
3. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — workflow gộp `AOTCacheOutput` trong JDK 25.
4. [Oracle JDK 25 — `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — thay đổi cờ và khả năng record/assembly tự động.
5. [OpenJDK — JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — mở rộng AOT để cải thiện warm-up trong JDK 25.
6. [OpenJDK — JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — cải tiến cho GC (gồm ZGC) từ JDK 26.
7. [Oracle JDK 26 — Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — xác nhận phạm vi JEP 516 và các thay đổi môi trường GC.
8. [Oracle JDK 27 — `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `AOTMode=auto/required`, `AOTCacheOutput`, assembly và logging.
9. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `AOTMode=required` là alias rõ nghĩa cho `on` và tên `on` không nên dùng trong cấu hình mới.
10. [Inside.java — Run Into the New Year with Java's AOT Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/) — ví dụ ba giai đoạn, workflow gộp và lưu ý chi phí bộ nhớ của JVM assembly phụ.
11. [Oracle JDK 27 — `HotSpotAOTCacheMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html) — tùy chọn kết thúc training đang chạy qua quản trị JVM ở những bản hỗ trợ.
12. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html) — lưu ý đóng gói và cách áp dụng cache cho ứng dụng framework.

> **Giới hạn bài học:** Các lệnh mẫu phải chạy trên đúng JDK hỗ trợ; JVM options, đường dẫn, package layout và tính tương thích giữa training/assembly/runtime cần được kiểm tra theo artifact thực tế. Bài này hoàn thành ở bước viết nội dung STEP 4, chưa thực hiện vòng kiểm định chuyên môn STEP 6 hoặc benchmark trên hệ thống sản phẩm.
