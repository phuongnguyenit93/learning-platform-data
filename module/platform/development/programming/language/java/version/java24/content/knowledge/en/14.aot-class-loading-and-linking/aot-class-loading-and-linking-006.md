# Ràng buộc nhất quán về JDK, classpath, hệ điều hành và kiến trúc khi dùng AOT cache

## 1. Mục tiêu và phạm vi bài học

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích vì sao **AOT cache không phải một artifact Java “build once, run anywhere”** như JAR thông thường.
2. Xác định các ràng buộc giữa **training → tạo cache → production**: cùng ứng dụng, classpath/module path, JDK và môi trường hệ điều hành/CPU.
3. Tạo AOT cache bằng đúng **quy trình ba giai đoạn trên JDK 24**, thử nghiệm cache tương thích và không tương thích.
4. Phân biệt hành vi **fallback** khi cache không dùng được với chế độ **fail-fast** phục vụ chẩn đoán.
5. Tổ chức pipeline CI/CD, container, rolling deployment và chiến lược cache invalidation phù hợp.
6. Nhận diện **JEP 514 của JDK 25+** đơn giản hóa cú pháp, nhưng **không xóa bỏ yêu cầu nhất quán** của cache.

> **Tình trạng cập nhật đến tháng 11/2026:** **JEP 483 — Ahead-of-Time Class Loading & Linking** đã đưa cơ chế AOT cache vào **JDK 24**; đây là tính năng runtime đã được triển khai, **không phải một preview language feature**. Các nguyên tắc về tính tương thích ứng dụng, bản JDK, hệ điều hành và kiến trúc CPU tiếp tục áp dụng trên các JDK mới, gồm JDK 25–27. JDK 25 có **JEP 514 — Ahead-of-Time Command-Line Ergonomics**, bổ sung `-XX:AOTCacheOutput` để kết hợp thao tác training và tạo cache. JDK 24 là non-LTS đã qua chu kỳ cập nhật thông thường; với hệ thống mới, hãy chọn bản JDK còn được nhà cung cấp hỗ trợ (chẳng hạn JDK 25 LTS) và thực hiện thao tác theo đúng tài liệu bản phát hành đó.

Bài thuộc chương **Nạp và liên kết lớp AOT** của module `JAVA_VERSION_JAVA24`. Cùng với Stream Gatherers, Class-File API, virtual threads và mật mã hậu lượng tử, AOT là một khả năng đáng khảo sát khi nâng cấp JDK, nhưng **AOT cache chỉ tối ưu quá trình khởi động/warm-up JVM**, không tự thay đổi tính năng ngôn ngữ, luồng xử lý nghiệp vụ hay mã bảo mật của ứng dụng.

## 2. AOT cache là gì và không phải là gì?

Khi khởi chạy ứng dụng Java thông thường, JVM phải nạp, phân tích và liên kết nhiều class. Với ứng dụng có framework lớn, việc lặp lại các công việc này qua nhiều lần khởi động có thể tốn thời gian.

**JEP 483** cho phép thực hiện trước một phần công việc nạp và liên kết class, dựa trên một lần chạy *training*, rồi lưu kết quả thành **AOT cache**. Ở lần chạy production tương thích, JVM có thể tái sử dụng thông tin đó thay vì làm lại toàn bộ công việc.

```text
                  TRAINING                  ASSEMBLY                 PRODUCTION

  JDK + app.jar + workload mẫu
         |
         v
  Chạy app với AOTMode=record
         |
         v
  app.aotconf (dữ liệu cấu hình)
         |
         v
  Cùng JDK và app, AOTMode=create ----> app.aot (AOT cache)
                                           |
                                           v
                             Cùng tập điều kiện tương thích
                                           |
                                           v
                             java -XX:AOTCache=app.aot -jar app.jar
```

Trong JDK 24, cache có thể chứa dữ liệu class và các đối tượng heap thích hợp được chuẩn bị trước. Trên những bản JDK mới, nội dung cache có thể tiếp tục mở rộng; **không tự coi `.aot` chỉ là tập `.class` hoặc là mã máy native**.

### Đừng nhầm với các công nghệ khác

| Công nghệ | Tạo ra gì? | Mức độ di động và mục đích |
|---|---|---|
| `javac` / JAR | Class files và ứng dụng Java | Bytecode có thể chạy trên những JVM hỗ trợ class-file version tương ứng, trong giới hạn API và phụ thuộc. |
| **AOT cache JEP 483** | File `.aot` chứa artifact tối ưu của JVM | **Gắn với ứng dụng, bản JDK, OS/CPU architecture**; giảm công việc khởi động và warm-up. |
| CDS / AppCDS | Archive chia sẻ dữ liệu class | Cơ chế nền tảng có liên quan; JEP 483 xây dựng trên những khả năng tương tự nhưng bổ sung class loading/linking trước. |
| GraalVM Native Image | Binary native | Một mô hình build/triển khai khác, không phải file `.aot` dùng với JVM thông thường. |
| JIT | Mã tối ưu sinh trong quá trình chạy | Tối ưu theo thực thi runtime; AOT cache của JDK 24 **không có nghĩa toàn bộ ứng dụng đã được biên dịch native**. |

**Hệ quả cốt lõi:** có thể phân phối cùng một JAR tới nhiều nơi nếu class version và môi trường phù hợp, nhưng **không được mặc định phân phối cùng một `.aot` tới Linux/Windows/macOS, x64/AArch64 hoặc các JDK khác nhau**.

## 3. Bốn nhóm điều kiện nhất quán quan trọng

Theo hướng dẫn của Oracle cho `java` trên JDK 24 và JDK 27, AOT cache gắn với **một ứng dụng cụ thể**, **một bản JDK**, **một hệ điều hành** và **một kiến trúc CPU**. Nếu một yếu tố thay đổi, hãy **tạo lại cache**.

| Nhóm điều kiện | Ví dụ biến động | Hướng xử lý đúng |
|---|---|---|
| **JDK / runtime image** | Đổi JDK 24 sang JDK 25; nâng bản JDK cung cấp trong container; đổi vendor/build | **Tạo lại AOT cache bằng runtime thực sự sẽ triển khai**; không giả định tương thích xuyên release, update hoặc vendor nếu chưa được công bố hỗ trợ. |
| **Ứng dụng / classpath** | Đổi `app.jar`, cập nhật dependency, đổi thứ tự JAR trong `-cp`, thêm plugin, đổi launcher | Xây cache **cùng bộ artifact và cấu hình launch**; rebuild mỗi khi có bản phát hành ứng dụng mới. |
| **Module path / module graph** | Thay `--module-path`, `--module`, `--add-modules`, các tùy chọn cấu hình module | Giữ cấu hình module nhất quán trong các giai đoạn; thay đổi đáng kể thì tạo lại và xác minh cache. |
| **Hệ điều hành** | Build cache trên Windows nhưng deploy sang Linux; thay base OS image | Sinh cache trong môi trường có **OS phù hợp với production**, ưu tiên chính base image. |
| **Kiến trúc CPU** | Build trên Linux x86-64, deploy Linux AArch64; phân phối image đa kiến trúc | Tạo **cache riêng theo architecture**, build/test theo platform đích. |
| **JVM options ảnh hưởng lớp** | Bật JVMTI agent, instrumentation, `--patch-module`, `--upgrade-module-path` hoặc tùy chọn không tương thích | Kiểm tra compatibility theo JEP 483; cache có thể bị từ chối hoặc chỉ một phần tính năng chia sẻ được dùng. |
| **Dữ liệu training** | Training chỉ đi qua endpoint đơn giản, production đi qua code path khác | Cache có thể vẫn dùng được nhưng **hiệu quả ít hơn** vì không bao phủ đủ classes; training nên đại diện workload khởi động thực tế. |

**Không có nghĩa toàn bộ tùy chọn JVM và mọi biến môi trường phải giống hệt từng byte.** Ràng buộc quan trọng là **các yếu tố JVM kiểm tra để bảo đảm dữ liệu nạp/liên kết có thể tái sử dụng an toàn**. Ví dụ, một số option về module hoặc instrumentation có thể làm cache không tương thích; một số option thuần điều chỉnh kích thước heap không nhất thiết làm mất toàn bộ khả năng dùng cache. Khi không chắc, hãy dựa vào **log `-Xlog:cds`/`-Xlog:aot` và kiểm thử bản JDK thực tế**, không suy đoán.

### 3.1. JDK giống nhau là gì?

Một cache được tạo trên **JDK 24** không được tái sử dụng như thể tương thích với JDK 25/26/27, dù chương trình Java chạy được trên tất cả các phiên bản đó. **Class-file compatibility** và **AOT-cache compatibility** là hai chuyện khác nhau.

Thực hành an toàn:

- Ghi nhận `java -version`, vendor/build, `java.home` và JDK image dùng tại các bước training, assembly và production.
- Khóa JDK bằng digest của container image hoặc một artifact JDK bất biến trong pipeline.
- Khi đổi JDK release, bản phân phối, cập nhật security patch hoặc runtime image, **rebuild cache và kiểm tra lại**; không ngầm giả định các update được phép dùng chung.
- Đừng tạo cache bằng JDK của **máy CI bất kỳ** rồi áp dụng cho runtime tối giản `jlink` hoặc container image khác nếu chưa xác minh tương thích.

Lệnh ghi nhận môi trường:

```bash
java -version
java -XshowSettings:properties -version
```

Trong output thứ hai, các trường `java.home`, `java.vendor`, `java.version`, `os.name`, `os.arch` là dữ liệu hữu ích để đối chiếu. Đây là **thông tin chẩn đoán** chứ không phải “khóa cache” chính thức đầy đủ — JVM còn kiểm tra điều kiện khác.

### 3.2. Classpath và module path giống nhau đến mức nào?

AOT cache phụ thuộc vào **ứng dụng như được chỉ ra bởi `-classpath`, `-jar` hoặc `--module-path`**. Các lớp thực tế mà JVM đọc phải tương ứng với artifact đã dùng để tạo cache.

Những thay đổi cần đặc biệt thận trọng:

1. **Thay byte của một JAR**, kể cả khi tên vẫn là `app.jar` hoặc version trên filename giữ nguyên.
2. **Thay thành phần/thứ tự classpath**: ví dụ `-cp app.jar:lib/a.jar:lib/b.jar` chuyển thành tập JAR khác.
3. **Thay module graph**: thêm/bỏ module, đổi `--add-modules`, `--module-path`, dùng tùy chọn patch/upgrade/limit module.
4. **Dùng class loader đặc biệt** hoặc framework tự thay đổi nội dung/lộ trình nạp lớp giữa training và production.
5. **Thay agent instrumentation** có class-file load hooks, ví dụ một số JVMTI/profiler/observability agents.

Với các quy tắc CDS nền tảng, Oracle tài liệu hóa những trường hợp classpath khi tạo archive có thể là **prefix** của classpath runtime và hạn chế với non-empty directories, exploded modules. Nhưng **không nên lấy một ngoại lệ CDS cho mọi chế độ làm bảo đảm rằng AOT-linked cache có thể tùy ý thay đổi classpath**. Vì AOT class linking có thêm điều kiện, cách triển khai đơn giản và đáng tin nhất là **giữ cùng JAR và cùng cấu hình launcher** giữa các giai đoạn.

Đối với đường dẫn, mục tiêu là cùng **cấu trúc artifact và cách JVM nhìn thấy chúng**, không phải lời khẳng định rằng mọi cache đều bắt buộc tên thư mục tuyệt đối giống nhau trên mọi máy. Trong container, chọn đường dẫn ổn định (ví dụ `/app/app.jar`) ở cả lúc tạo và sử dụng cache để tránh sai khác không cần thiết; nếu phải di chuyển, hãy thực nghiệm compatibility và đọc log của JVM đích.

### 3.3. OS và CPU architecture

Một file `.aot` không phải blob cấu hình trung lập như JSON. Nó chứa dữ liệu tối ưu có liên hệ chặt với cách JVM/OS/CPU lưu trữ và truy cập dữ liệu. Oracle nêu rõ **OS và CPU architecture là một phần của định danh cache**.

| Môi trường tạo cache | Môi trường sử dụng | Kết luận |
|---|---|---|
| Linux x86-64 | Linux x86-64, cùng JDK/app | **Có khả năng phù hợp**; vẫn phải xác minh build/runtime flags và cache thực sự được nạp. |
| Linux x86-64 | Linux AArch64 | **Không dùng chung cache**; tạo cache cho arm64. |
| Windows x86-64 | Linux x86-64 | **Không dùng chung cache** dù đều 64-bit. |
| macOS AArch64 | Linux AArch64 | **Không dùng chung cache** vì OS khác. |
| Linux x86-64, JDK 24 | Linux x86-64, JDK 25 | **Không dùng chung cache** vì JDK release khác. |
| Linux x86-64, JDK 24, app v1 | Linux x86-64, JDK 24, app v2 | **Tạo lại cache** nếu JAR/dependency/module config đổi. |

Ngay cả khi OS và architecture giống nhau, các khác biệt về khả năng CPU, image JDK, JVM flags và library loader vẫn có thể ảnh hưởng hiệu năng/khả năng dùng cache. **Cùng tên architecture là điều kiện cần, không phải bảo đảm đủ**.

## 4. Quy trình tạo AOT cache đúng trên JDK 24

### 4.1. Tạo ứng dụng mẫu dạng JAR

Tạo `AotDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;

public class AotDemo {
    static String report() {
        String day = LocalDate.now().format(DateTimeFormatter.ISO_LOCAL_DATE);
        List<String> parts = List.of("JDK", "AOT", day);
        return String.join(" / ", parts);
    }

    public static void main(String[] args) {
        System.out.println(report());
    }
}
```

Chạy trong thư mục riêng; đảm bảo cả `java` và `javac` là **JDK 24**, sau đó:

```bash
java -version
javac -version
javac -d classes AotDemo.java
jar --create --file app.jar --main-class AotDemo -C classes .
java -jar app.jar
```

Đầu ra có dạng `JDK / AOT / 2026-11-29` (ngày thực tế phụ thuộc hệ thống).

Chọn **JAR thay vì classpath chỉ chứa directory** để giảm khác biệt giữa training và deploy. Khi dùng CDS/AOT class linking, classpath từ các thư mục chứa lớp đã giải nén có các hạn chế trong tài liệu Oracle; JAR là đường đi dễ tái hiện hơn.

### 4.2. Giai đoạn 1 — Training (record)

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconf \
     -jar app.jar
```

Đây là cách xuống dòng của shell POSIX. Nếu dùng **Windows PowerShell hoặc CMD**, nhập thành một dòng:

```text
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconf -jar app.jar
```

Ứng dụng **thực sự được chạy**, trong lúc JVM ghi thông tin các classes được nạp và dữ liệu phục vụ cache vào `app.aotconf`. Với dịch vụ có HTTP endpoints, training cần khởi chạy rồi gửi một workload đại diện, sau đó dừng **có kiểm soát** để lưu đầy đủ dữ liệu; không chỉ gọi `main` và thoát ngay nếu điều đó không kích hoạt những code paths chính.

**Không coi `.aotconf` là file cấu hình để tự viết/sửa thủ công.** Nó do JVM tạo cho mục đích AOT assembly, nên phải lưu trữ cùng bộ artifact/JDK cần thiết.

### 4.3. Giai đoạn 2 — Assembly (create)

Vẫn dùng **đúng JDK 24** và cùng launcher/configuration của ứng dụng:

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconf \
     -XX:AOTCache=app.aot \
     -jar app.jar
```

Lệnh này **không thực thi nghiệp vụ `main`** như training; nó đọc file cấu hình rồi tạo `app.aot`. Theo tài liệu JDK 24, `-XX:AOTMode=create`, `-XX:AOTConfiguration` và `-XX:AOTCache` phải đi cùng để định nghĩa output.

**Không dùng lệnh mới `-XX:AOTCacheOutput=...` như thể nó đã có trên JDK 24.** Đó là cải tiến xuất hiện từ JDK 25. Khác biệt này quan trọng khi đọc tutorial viết cho JDK mới.

### 4.4. Giai đoạn 3 — Production (reuse)

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

Khi dùng đúng ứng dụng/JDK/OS/architecture và option tương thích, JVM có thể nạp AOT cache và giảm phần việc startup/warm-up. Chế độ mặc định `auto` phù hợp cho đa số production vì khi cache không tương thích, JVM có thể tiếp tục chạy **mà không dùng cache**.

Muốn kiểm chứng bằng log trên JDK 24:

```bash
java -Xlog:cds -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Muốn thử **fail-fast** (JDK 24):

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

Trong mode `on` của JDK 24, nếu cache không thể dùng thì JVM **thoát với lỗi** thay vì âm thầm chạy không cache. Chế độ này nên dùng trong CI hoặc phiên debug; trên production nên ưu tiên `auto` khi không kiểm soát hoàn toàn JVM options do nền tảng thêm vào.

**Lưu ý:** Bước chạy `AotDemo` chỉ để minh họa vòng đời; một chương trình nhỏ như vậy có thể không có cải thiện đáng kể. Cache có lợi hơn khi ứng dụng phải nạp và liên kết nhiều class lúc startup. Không gán một con số tăng tốc cố định.

## 5. Vì sao bất nhất có thể làm cache bị từ chối?

Với JDK 24, `-XX:AOTMode=...` tự động bật **AOT class linking** trừ khi chủ động dùng `-XX:-AOTClassLinking`. Điều này cho JVM lưu thêm kết quả liên kết lớp, chẳng hạn một số kết quả liên quan đến `invokedynamic`, nhưng kéo theo **quy tắc compatibility nghiêm ngặt hơn** so với nhiều tình huống CDS thuần túy.

Ví dụ cách suy luận an toàn:

| Khác biệt phát sinh | Tại sao đáng lo | Cách giải quyết |
|---|---|---|
| `app.jar` thay nội dung | Bytecode/resources/dependencies không còn tương ứng với dữ liệu trong cache | Tạo cache mới cùng bản release. |
| Training bằng `-cp app.jar:lib/a.jar` nhưng chạy `-cp lib/a.jar:app.jar` | Đổi thứ tự tìm lớp, có thể làm khác resolved classes | Giữ classpath được sinh từ build pipeline nhất quán. |
| Thêm `--add-modules` ở production | Module graph khác với lúc ghi cache | Tạo lại với đúng tùy chọn module của production, xem log về module options. |
| Bật profiler/agent có JVMTI class-file load hook | Agent có thể làm thay đổi bytecode khi nạp | Kiểm tra compatibility; tách profile không cần AOT nếu cần, hoặc dùng fallback. |
| Thay `--patch-module`, `--upgrade-module-path`, `--limit-modules` | Các lựa chọn này tác động cách resolve/loading module; tài liệu CDS nêu hạn chế mạnh | Không giả định AOT-linked cache hoạt động khi thêm tùy chọn; xác minh và điều chỉnh cấu hình. |
| Đổi JDK distribution/update | AOT artifacts có thể phụ thuộc triển khai JVM | Rebuild với JDK deploy, không vận chuyển cache cũ không kiểm tra. |
| Đổi OS/container/architecture | Cache có thành phần phụ thuộc nền tảng | Tạo cache theo từng target OS+architecture. |

Một phần cache hoặc optimization có thể bị bỏ qua khi điều kiện không khớp. **Ứng dụng khởi động thành công không đồng nghĩa cache đã được sử dụng**. Cần xem log và so sánh startup/warm-up trên workload đại diện. Khi mode `auto` fallback, ứng dụng vẫn có thể chạy đúng mà chậm hơn, khiến lỗi cấu hình không lộ ra nếu không có quan sát.

## 6. Thay đổi từ Java 25 trở đi: đơn giản hóa lệnh, không đơn giản hóa ràng buộc

**JEP 514 — Ahead-of-Time Command-Line Ergonomics** của **JDK 25** bổ sung `-XX:AOTCacheOutput=`. Bạn có thể chạy training và tạo cache bằng một câu lệnh launcher, dù về bản chất vẫn có bước ghi thông tin và bước assembly:

```bash
# JDK 25+: chuỗi công việc record + create được điều phối từ một lệnh.
java -XX:AOTCacheOutput=app.aot -jar app.jar

# Production (JDK 25+):
java -XX:AOTCache=app.aot -jar app.jar
```

Trình launcher khởi tạo quá trình tạo cache sau training, với các yêu cầu tài nguyên bổ sung. Với môi trường build bị giới hạn memory/CPU, quy trình hai lệnh **record → create** vẫn có ý nghĩa và có thể dễ kiểm soát hơn.

**Các điểm không thay đổi:**

- Cache vẫn gắn với **ứng dụng/JDK/OS/architecture**, không tự trở nên đa nền tảng.
- Thay JAR, module graph, JDK hoặc target OS/CPU vẫn phải **rebuild cache**.
- Training phải đại diện đường đi thực tế của ứng dụng.
- Cần xác minh cache **được nạp** trong môi trường chạy.
- `-XX:AOTCache=` vẫn là cách chỉ định file cache cho production.

**Khác biệt trong chế độ debug:** Tài liệu JDK 24 dùng `-XX:AOTMode=on` làm *fail-fast*. Các bản mới có chế độ `required` (JDK 27 coi `on` là alias cũ, không nên dùng cho hướng dẫn tương lai). Với JDK 27 có thể xác minh như sau:

```bash
java -Xlog:aot -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar

# Chỉ dùng trong test/CI để buộc phát hiện bất tương thích:
java -XX:AOTMode=required -XX:AOTCache=app.aot -jar app.jar
```

Đối với quy trình nâng cấp, **không lấy cache `.aot` của Java 24 đem sang Java 25 hoặc 27**. Hãy nâng JDK, build lại ứng dụng theo JDK mục tiêu, rồi training và tạo cache bằng JDK mới, kiểm thử ứng dụng có và không có cache. Không cần bật `--enable-preview` chỉ cho AOT class loading/linking.

## 7. Thiết kế CI/CD và container có khả năng tái lập

Bài toán triển khai thường gặp: cùng một ứng dụng phải chạy ở nhiều môi trường như staging/prod, Linux x86-64 và Linux arm64. Nếu dùng AOT cache, hãy coi nó là **artifact tối ưu phát sinh từ một bộ khóa định danh**, không phải tài nguyên bất biến dùng chung toàn hệ thống.

### Cấu trúc artifact đề xuất

```text
release-2026.11/
  app.jar
  runtime/             # JDK/runtime image đã khóa phiên bản
  aot/
    linux-amd64/
      app.aot
    linux-arm64/
      app.aot
  manifest/
    app-sha256.txt
    runtime-build.txt
    aot-origin.txt
```

Đây là ví dụ **quy ước tổ chức**, không phải layout bắt buộc của JVM. Các manifest được dùng bởi CI/CD để đối chiếu provenance:

| Metadata nên ghi | Tại sao? |
|---|---|
| SHA-256 của `app.jar` và các dependency | Phát hiện thay đổi bytecode/nguồn class mà filename không đổi. |
| `java -version` và thông tin runtime image | Ràng buộc AOT cache với JDK thực tế. |
| OS, architecture và container image digest | Đảm bảo artifact cache đúng target platform. |
| Lệnh/cấu hình classpath và module path | Giữ module resolution/class loading nhất quán. |
| JVM flags quan trọng (`-XX:AOTMode`, agents, module options) | Phát hiện option không tương thích làm fallback. |
| Thông tin workload training | Đánh giá mức độ bao phủ classes và tái tạo lần sau. |

### Vận hành theo từng nền tảng

1. **Build `app.jar` một lần** nếu dự án cho phép cùng bytecode hoạt động trên các JDK target.
2. **Tạo AOT cache riêng** trong từng job có JDK + OS + architecture như production (ví dụ Linux/amd64 và Linux/arm64).
3. Dùng **image JDK/runtime bất biến** ở các giai đoạn tạo cache và chạy. Có thể thực hiện trong cùng pipeline/container tương thích để tránh thay đổi đường dẫn và môi trường.
4. Đóng gói/đính kèm cache đúng biến thể trong image/artifact phù hợp; tránh lẫn `linux-amd64/app.aot` vào image arm64.
5. Trước rollout, kiểm tra cache file hiện diện và JVM thực sự sử dụng. Dùng `on` trên JDK 24 hoặc `required` trên JDK 27 trong **pipeline kiểm định**, không buộc fail-fast cho mọi production node nếu option do nền tảng kiểm soát không ổn định.
6. Với rolling deployment, cache của **release v1** theo v1 và cache của **v2** theo v2; không ghi đè cache chung khi cả hai phiên bản cùng phục vụ traffic.
7. Cài đặt **fallback**: khi cache không phù hợp, ứng dụng có thể chạy không cache; theo dõi số lần fallback, startup latency và bộ nhớ để nhận ra regression.

**Ví dụ cần tránh:** Build image multi-arch từ một Docker layer đã chứa `app.aot` tạo trên x64 rồi dùng nguyên layer đó cho ARM. Về bytecode `app.jar` có thể giống nhau, nhưng file AOT cache **không thỏa điều kiện kiến trúc**.

### Có thể tạo cache trên môi trường CI khác production không?

Phụ thuộc cụ thể vào JDK/OS/architecture và cách cấu hình lớp/agent. Để giảm rủi ro, **nên tạo cache trên cùng loại môi trường với production**. Nếu dùng emulator/cross-architecture build, đừng suy rằng một job CI chạy thành công trên host x64 đồng nghĩa cache thuộc ARM; xác minh `os.arch` **bên trong JVM tạo cache** và test bằng runtime đích.

## 8. Cách phát hiện cache không tương thích

### Cách 1: Kiểm tra ở mức JVM

Trên **JDK 24**, dùng:

```bash
# Xem cache có được nạp và log class-data-sharing/AOT:
java -Xlog:cds -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar

# Buộc lỗi nếu không dùng được cache:
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

Trên **JDK 25+ / 27** có thể dùng log `aot`:

```bash
java -Xlog:aot -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Nếu log chỉ ra cache bị từ chối, cần tìm nguyên nhân **trước khi benchmark**. Không đo “hiệu năng AOT” trên một lần chạy đã fallback về cách khởi động thông thường.

### Cách 2: Thử một thay đổi có kiểm soát

Tạo cache bằng `app.jar` v1. Sau đó **giữ file cache và tạo một `app.jar` v2 khác nội dung** bằng cách sửa output của chương trình, biên dịch/đóng gói lại. Thử:

```bash
java -Xlog:cds -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Sau đó chạy kiểm tra fail-fast trên JDK 24:

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

Tùy mức độ thay đổi và kiểm tra của JVM, log có thể cho biết cache không phù hợp, một phần cơ chế chia sẻ bị bỏ qua hoặc mode `on` từ chối chạy. **Không dựa vào một chuỗi lỗi cụ thể** cho mọi JDK. Bài học chính là: đổi application artifact → **tạo cache mới**.

Khôi phục `app.jar` v1 hoặc tạo cache mới cho v2 trước khi đo hiệu năng. Không chép `app.aot` lên máy khác để cố tình thực hành cross-OS nếu không có môi trường sandbox phù hợp; chỉ cần nắm quy tắc tương thích là đủ.

### Cách 3: So sánh với baseline không cache

```bash
java -XX:AOTMode=off -jar app.jar
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Đo nhiều lần trên cùng máy và tải tương ứng. Với Java 24, có thể thêm `-Xlog:cds` cho lần dùng cache. So sánh **startup time**, thời gian sẵn sàng nhận request, **warm-up latency**, RSS/heap và throughput, vì cache có thể ảnh hưởng nhiều hơn một chỉ số. Không kết luận từ một lần chạy hoặc từ việc JVM không báo lỗi.

## 9. Các tình huống dễ gây nhầm

| Triệu chứng hoặc giả định | Phân tích đúng | Hành động |
|---|---|---|
| “JAR chạy được trên Linux và Windows, cache chắc cũng chạy được.” | JAR và AOT cache khác nhau về ràng buộc. | Cache riêng theo OS/architecture. |
| “Chỉ đổi JDK 24 → 25, app không đổi nên cache dùng được.” | Cache ràng buộc bản JDK. | Rebuild cache trên JDK 25. |
| “Dùng cùng tên `app.jar` nghĩa là cache vẫn hợp lệ.” | Tên file không chứng minh bytes và dependency giống nhau. | Pin checksum, đóng gói immutable, regenerate khi build đổi. |
| “Tạo trên x64, copy sang ARM64 rồi JVM sẽ tự dịch cache.” | Không có cam kết cross-architecture như thế. | Train/create riêng theo ARM64. |
| “Chạy thành công là cache đã được áp dụng.” | `auto` có thể fallback không cache. | Xem `-Xlog:cds`/`-Xlog:aot` và đo lường. |
| “`on` và `required` là giống nhau trên mọi JDK.” | JDK 24 dùng `on`; JDK 27 ưu tiên `required`, `on` chỉ alias. | Dùng option đúng **phiên bản**. |
| “`-XX:AOTCacheOutput` có trên Java 24.” | JEP 514 bổ sung từ **JDK 25**. | Java 24 dùng `record` + `create`. |
| “Training tải được vài class là tối ưu toàn bộ production.” | Cache thường bao phủ những code paths đã được chạy trong training. | Dùng workload representative, đánh giá coverage. |
| “Cache bất tương thích là ứng dụng phải hỏng.” | `auto` có thể chạy bình thường không cache. | Log fallback và duy trì phương án không cache. |
| “Thêm agent vào production không ảnh hưởng AOT.” | Một số JVMTI/class-file load hooks có thể phá điều kiện AOT linking. | Xem JEP 483, thử cùng agent trong môi trường kiểm định. |
| “Đã có AOT cache thì không cần JIT.” | AOT cache JDK 24 tập trung nạp/liên kết class trước; JIT vẫn quan trọng. | Benchmark đúng tiêu chí startup/warm-up và runtime. |
| “`-cp classes` và `-jar app.jar` tương đương cho cache.” | Launcher/classpath khác, một số tùy chọn CDS/AOT có hạn chế thư mục. | Giữ hình thức launch đồng nhất, ưu tiên JAR. |

## 10. Bài tập thực hành và checklist

### Bài tập

1. Trên JDK 24, tạo JAR từ `AotDemo.java`, chạy đủ **`record → create → production`**, ghi lại 2 file `.aotconf` và `.aot` cùng ý nghĩa của chúng.
2. Với cùng file cache, chạy `-XX:AOTMode=auto` và `-XX:AOTMode=on`. Nếu cache phù hợp, hai lệnh khác nhau thế nào **khi xảy ra lỗi**?
3. Cập nhật bytecode của `app.jar` nhưng giữ nguyên tên file. Quan sát log AOT và giải thích vì sao phải tạo lại cache.
4. Tạo bảng matrix cho 2 JDK releases (24, 25) × 2 architectures (`amd64`, `arm64`) × 2 ứng dụng (v1, v2). Có **bao nhiêu biến thể cache** phải quản lý nếu mọi tổ hợp được triển khai? Giải thích câu trả lời (8 biến thể).
5. So sánh hai pipeline: một pipeline build cache trên macOS/arm64 và deploy Linux/arm64; pipeline còn lại tạo cache ngay trong Linux/arm64. Pipeline nào tuân thủ ràng buộc OS?
6. Trên JDK 25+, thử `-XX:AOTCacheOutput=app.aot` và giải thích tại sao vẫn cần chạy test riêng trên OS/architecture đích.
7. Viết checklist release để bảo đảm: cùng JDK/runtime image, JAR checksum, module options, OS/arch, agent config, training workload, verification và fallback.

### Checklist

- [ ] Phân biệt bytecode/JAR với AOT cache.
- [ ] Biết JEP 483 là một cải tiến runtime trong JDK 24, không phải preview syntax.
- [ ] Biết AOT cache **gắn với ứng dụng, bản JDK, OS và kiến trúc CPU**.
- [ ] Hiểu classpath/module path, dependencies, module options và agent instrumentation có thể ảnh hưởng compatibility.
- [ ] Tạo được cache bằng ba giai đoạn **record/create/run trên JDK 24**.
- [ ] Không sử dụng `-XX:AOTCacheOutput` cho JDK 24; biết đây là cải tiến **JDK 25+**.
- [ ] Hiểu `auto` fallback và `on`/`required` fail-fast theo release.
- [ ] Biết dùng log JDK 24 `-Xlog:cds` và JDK mới `-Xlog:aot` để xác minh.
- [ ] Có chính sách rebuild cache khi thay JDK, app, OS/arch và cấu hình JVM quan trọng.
- [ ] Thiết kế cache riêng cho từng platform và release; đo hiệu năng trên workload thực tế.

## Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — cơ sở thiết kế JDK 24, kiểm tra nhất quán giữa training và production.
2. [Oracle JDK 24 — `java` launcher, mục Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache) — ba giai đoạn, mode `record/create/auto/on`, JDK/app/OS/arch và xử lý lỗi.
3. [Oracle JDK 24 — `java` launcher, Restrictions on Class Path and Module Path](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#restrictions-on-class-path-and-module-path) — ràng buộc CDS/classpath, module paths và các tuỳ chọn ảnh hưởng chia sẻ.
4. [Oracle JDK 25 — `java` launcher, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache) — JEP 514, `AOTCacheOutput`, cách tạo cache đơn giản hơn.
5. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — thay đổi từ JDK 25.
6. [Oracle JDK 27 — `java` launcher, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache) — xác nhận các ràng buộc vẫn áp dụng, `AOTMode=required` và log `-Xlog:aot`.
7. [Oracle JDK 24 — Unified Logging, `-Xlog`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework) — cách thu log chẩn đoán việc nạp cache.
8. [Spring Boot Reference — Class Data Sharing / AOT Cache](https://docs.spring.io/spring-boot/3.4/reference/packaging/class-data-sharing.html) — ví dụ ứng dụng/framework dùng lệnh record, create, run (cần đối chiếu với version Spring Boot thực tế).
