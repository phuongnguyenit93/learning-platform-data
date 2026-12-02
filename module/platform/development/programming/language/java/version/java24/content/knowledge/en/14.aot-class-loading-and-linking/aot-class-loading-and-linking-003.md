# Ghi nhận workload với `-XX:AOTMode=record` và `-XX:AOTConfiguration`

## 1. Mục tiêu: huấn luyện AOT bằng hành vi thực tế của ứng dụng

Trong JDK 24, **JEP 483 — Ahead-of-Time Class Loading & Linking** đưa **AOT cache** vào HotSpot để chuyển một phần công việc nạp và liên kết lớp từ lúc khởi động ứng dụng sang một quy trình **chuẩn bị trước**. Muốn JVM biết những lớp và đường thực thi nào đáng chuẩn bị, ta cần cho ứng dụng chạy với một **workload đại diện**, ghi lại thông tin bằng:

```text
-XX:AOTMode=record
-XX:AOTConfiguration=app.aotconfig
```

Đây là nội dung của bài **“Ghi nhận workload với `-XX:AOTMode=record` và `-XX:AOTConfiguration`”** trong chương **Nạp và liên kết lớp AOT** của module **JAVA_VERSION_JAVA24**. Trọng tâm là thiết kế training run, sử dụng đúng hai tùy chọn, hiểu tệp đầu ra và bảo đảm tính nhất quán cho các lần tạo/sử dụng cache.

**Trạng thái cần biết đến ngày 29/11/2026:**

- **JDK 24 (JEP 483):** quy trình **record → create → production**, trong đó `record` ghi cấu hình `.aotconfig` và `create` dùng cấu hình để tạo `.aot`. Đây là cơ chế HotSpot **chính thức**, không phải tính năng ngôn ngữ preview.
- **JDK 25 (JEP 514):** bổ sung `-XX:AOTCacheOutput=app.aot`, cho phép **một lệnh training** tự khởi chạy bước assembly để tạo cache; quy trình ba giai đoạn vẫn có giá trị khi cần tách training khỏi assembly. **JEP 515** còn cho phép lưu thông tin **AOT method profiling** để cải thiện warmup.
- **JDK 26 (JEP 516):** mở rộng khả năng sử dụng cache chứa đối tượng với nhiều garbage collector, gồm những cấu hình GC trước đây bị hạn chế. Phải xem tài liệu đúng bản JDK và GC thực tế.
- **JDK 27:** `-XX:AOTMode=record` cùng `-XX:AOTConfiguration` **vẫn được tài liệu hỗ trợ**; trong triển khai mới có thể chọn cách đơn giản hơn với `-XX:AOTCacheOutput`. Để kiểm tra cache bắt buộc có thể dùng `-XX:AOTMode=required`; `on` là alias cũ được khuyến cáo hạn chế trên JDK 27.

**Thông điệp thực tế:** Đừng coi quy trình ghi cấu hình của Java 24 là tính năng đã bị xóa. Nó **vẫn hữu ích** khi tách môi trường huấn luyện khỏi nơi tạo cache, kiểm soát tài nguyên hoặc cần điều tra sai lệch. Nhưng cũng đừng mặc định đó là cách **duy nhất** để tạo cache trên JDK hiện nay.

Sau bài học, bạn có thể:

1. Phân biệt **training configuration (`.aotconfig`)** và **AOT cache (`.aot`)**, cũng như công việc của các giai đoạn `record`, `create`, production.
2. Chạy quy trình ba giai đoạn đúng trên JDK 24, biết đặt JVM flags trước main class hoặc `-jar`.
3. Xây dựng workload đại diện cho đường khởi động và các lớp được dùng thường xuyên, tránh huấn luyện bằng bài test không liên quan.
4. Hiểu vì sao phải giữ ổn định JDK, JAR/classpath, hệ điều hành, CPU và JVM options để tái sử dụng cache.
5. Đối chiếu lựa chọn hiện hành ở JDK 25–27, đo hiệu năng thật và xử lý khi cache không được nạp.

Các nguồn nền tảng: [JEP 483](https://openjdk.org/jeps/483), [Oracle JDK 24 — `java` command / Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache), [Inside Java — AOT Cache Optimizations (09/01/2026)](https://inside.java/2026/01/09/run-aot-cache/).

## 2. AOT cache giúp gì, và không giúp gì?

Trong một lần chạy Java truyền thống, JVM phải đọc các class files, xác minh/chuẩn bị metadata, liên kết lớp và thực hiện công việc khởi động khi các thành phần được sử dụng. **AOT class loading & linking** cho phép JVM sử dụng kết quả chuẩn bị trước của một số lớp trong **cache gắn với chính ứng dụng đó**, qua đó có cơ hội giảm thời gian khởi động và warmup.

Tuy nhiên, cần phân biệt chính xác các khái niệm:

| Khái niệm | Vai trò | Không nên hiểu nhầm |
| --- | --- | --- |
| `record` / **Training** | Quan sát ứng dụng chạy workload, tạo **cấu hình ghi nhận** | **Không** tạo ngay executable native hoặc cache hoàn chỉnh trên JDK 24 |
| `.aotconfig` | Dữ liệu trung gian mô tả những điều JVM đã quan sát và cần chuẩn bị | **Không** phải file cấu hình JSON để chỉnh sửa thủ công hay truyền trực tiếp cho production |
| `create` / **Assembly** | Đọc `.aotconfig` và tạo `.aot` | **Không chạy business logic** của ứng dụng như một phiên phục vụ người dùng |
| `.aot` / **AOT cache** | Dữ liệu JVM chuẩn bị trước để giảm một phần công việc runtime | Không phải native executable, không thay thế JAR/JVM hay đảm bảo mọi class đều có trong cache |
| **Production run** | JVM cố nạp `.aot` phù hợp rồi chạy ứng dụng | Vẫn cần code/JAR, dependency, JVM, cấu hình và các kết nối bên ngoài bình thường |

```mermaid
flowchart LR
    A[Application JAR + workload đại diện] -->|java -XX:AOTMode=record| B[Training run thực sự]
    B --> C[app.aotconfig]
    C -->|java -XX:AOTMode=create| D[Assembly phase]
    D --> E[app.aot]
    E -->|java -XX:AOTCache=app.aot| F[Production JVM]
    G[Ứng dụng và dependencies đúng phiên bản] --> F
```

AOT cache của HotSpot không đồng nghĩa với **GraalVM Native Image**. Với AOT cache, ứng dụng **vẫn** khởi động bằng lệnh `java` và có thể dùng JIT trong quá trình chạy. JDK 24 tập trung vào class loading/linking; từ JDK 25, method profiling trong cache có thể giúp JIT bắt đầu tối ưu sớm hơn. Không dùng thuật ngữ “JDK 24 biên dịch toàn bộ Java code thành native machine code” để giải thích JEP 483.

## 3. Giai đoạn `record`: hai flags làm việc cùng nhau

Trên **JDK 24**, lệnh có dạng:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.Main training-args
```

Ở đây `training-args` đại diện cho đối số ứng dụng thực tế. **Dấu `\` ở cuối dòng** là cách xuống dòng trên shell Unix; trên Windows PowerShell hoặc CMD, dùng cùng các tùy chọn trên **một dòng** hoặc cách nối dòng riêng của shell.

Hai flags có nhiệm vụ khác nhau:

- **`-XX:AOTMode=record`:** chọn **training phase**, JVM thực sự chạy `main` và ghi nhận dữ liệu phục vụ AOT. Nếu ứng dụng đi qua một nhánh trong training, JVM có cơ hội thu thập dữ liệu từ các lớp/đường đi của nhánh đó.
- **`-XX:AOTConfiguration=app.aotconfig`:** chỉ định nơi ghi **AOT configuration file**. Đuôi được hướng dẫn là `.aotconfig` nhưng đường dẫn/tên file có thể do nhóm vận hành chọn.

**Trên JDK 24, `record` cần `-XX:AOTConfiguration`**. Lệnh chỉ có `-XX:AOTMode=record` mà không có đường dẫn cấu hình là thiếu thông tin đầu ra. Không dùng `-XX:AOTCache=app.aot` với kỳ vọng file cache lập tức được sinh trong bước `record` của Java 24: tùy chọn đó dành cho giai đoạn `create` và lần chạy production.

### 3.1. Cấu hình được tạo lúc nào?

Đừng nhầm việc **chạy ứng dụng trong training** với việc **tạo cache để chạy production**. Khi training hoàn tất theo quy trình JVM hỗ trợ, các thống kê được ghi ra `app.aotconfig`. Cấu hình sẽ là đầu vào của một JVM invocation **khác** ở bước `create`. Trong hệ thống thật, nên cho training kết thúc bình thường và xác nhận file tồn tại, có kích thước hợp lý, không bị lỗi trước khi tạo cache.

Không giả định một quá trình bị `kill -9`, crash, hết ổ đĩa hoặc chết container đột ngột đã tạo được cấu hình hoàn chỉnh. Đưa các lỗi và exit code của training vào pipeline CI/CD.

### 3.2. Ghi nhận những gì?

Theo JEP 483 và tài liệu HotSpot, training ghi những thông tin JVM cần để quyết định **lớp nào và phần nào có thể chuẩn bị trước**. Nó phản ánh **hành vi thực sự được quan sát** — không phải kết quả phân tích tĩnh mọi JAR trong classpath. Vì vậy:

- **Có chạy code nhưng không tải class liên quan?** Một số class/đường đi sẽ chưa xuất hiện trong training.
- **Ứng dụng dùng reflection, `ServiceLoader`, dynamic proxy hoặc framework DI?** Phải kích hoạt những đường đi quan trọng trong training nếu muốn hưởng lợi từ chúng.
- **Chỉ chạy “Hello World” thay vì khởi tạo ứng dụng thật?** File `.aotconfig` có thể được tạo nhưng lợi ích startup của dịch vụ thực tế sẽ kém.
- **Gọi thử mọi tính năng admin/debug không dùng trong production?** Cache có thể phình to không cần thiết; chưa chắc giúp latency.

Ghi nhận là bước **đầu tư công sức vào một profile tối ưu**, không phải lời bảo đảm tất cả class files, bytecode hoặc mọi method nóng đều được tối ưu giống nhau trên tất cả JDK.

## 4. Thực hành đủ ba giai đoạn bằng ứng dụng Java đơn giản

Ví dụ tự chứa này giúp kiểm chứng đúng chức năng của `record`, `create` và production trên **JDK 24**. Đối với sản phẩm lớn, cần thay workload đơn giản bằng chuỗi hành vi đại diện hơn, được mô tả ở mục 5.

### 4.1. Tạo ứng dụng thử nghiệm

Tạo file `AotCatalogApp.java`:

```java
import java.util.Locale;
import java.util.Map;

public class AotCatalogApp {
    public static void main(String[] args) {
        String[] requested = args.length == 0
                ? new String[]{"java"} : args;

        for (String sku : requested) {
            System.out.println(CatalogService.quote(sku));
        }
    }
}

final class CatalogService {
    private static final Map<String, Integer> PRICES =
            Map.of("java", 120, "jvm", 90, "aot", 75);

    static String quote(String sku) {
        int price = PRICES.getOrDefault(
                sku.toLowerCase(Locale.ROOT), 50);
        return sku.toUpperCase(Locale.ROOT) + ":" + price;
    }
}
```

Kiểm tra cùng **JDK 24**:

```bash
java --version
javac --version
mkdir classes
javac --release 24 -d classes AotCatalogApp.java
jar --create --file catalog.jar -C classes .
java -cp catalog.jar AotCatalogApp java
```

Kết quả:

```text
JAVA:120
```

**Vì sao đóng gói thành JAR?** Tài liệu AOT yêu cầu classpath hợp lý và ổn định; khi muốn archive các lớp của ứng dụng, nên dùng các **JAR cụ thể** thay vì `-cp classes`, thư mục tùy biến, wildcard `lib/*` hoặc JAR lồng nhau có loader đặc thù. Nhiều framework cần giải nén ứng dụng thành cấu trúc JAR thích hợp trước khi training. Dùng `catalog.jar` trong ví dụ để tránh ngộ nhận rằng môi trường build directory phản ánh AOT production đúng cách.

> `mkdir classes` là lệnh setup ban đầu, chạy trong thư mục mới hoặc tự kiểm tra đường dẫn trước khi tạo. Trên PowerShell có thể dùng `New-Item -ItemType Directory -Force classes` khi thư mục đã tồn tại. Không đổi/repack JAR giữa record, create và production.

### 4.2. Bước 1 — Training bằng `record`

Trên JDK 24:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=catalog.aotconfig -cp catalog.jar AotCatalogApp java jvm aot
```

Kết quả ứng dụng mẫu:

```text
JAVA:120
JVM:90
AOT:75
```

Ứng dụng chạy thật, JVM ghi nhận các lớp và hành vi của lần gọi này. Sau khi kết thúc bình thường, xác nhận có **`catalog.aotconfig`**. Đây là **artifact training**, không phải `catalog.aot`; bạn không đưa file cấu hình đó vào lệnh production.

Trong hệ thống dịch vụ, `record` có thể được sử dụng trong một environment dành riêng cho training: khởi động service, gửi một tập request được thiết kế trước, gọi các endpoint hoặc kịch bản nghiệp vụ trọng tâm, rồi cho service dừng bình thường để kết thúc thu thập. Tránh gọi vào dữ liệu sản xuất thật nếu kịch bản training có thể ghi dữ liệu, gửi email hoặc phát sinh giao dịch.

### 4.3. Bước 2 — Assembly bằng `create`

Trên JDK 24:

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=catalog.aotconfig -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp
```

Đây là một **JVM invocation riêng**. Nó đọc `catalog.aotconfig` và xây dựng **`catalog.aot`** theo AOT recipe của JVM, **không thực thi business `main()` như lần training**. Vì thế không kỳ vọng dòng `JAVA:120` được in khi tạo cache.

**Cần phân biệt hai đầu ra:**

| File | Sinh ở giai đoạn | Dùng ở giai đoạn | Thời gian tồn tại |
| --- | --- | --- | --- |
| `catalog.aotconfig` | `record` | `create` | Có thể lưu tạm trong build pipeline; không phải input cho production |
| `catalog.aot` | `create` | production | Phải được phân phối cùng đúng phiên bản ứng dụng/JDK/platform |

Nếu assembly gặp lỗi thiếu file hoặc không tương thích app/JAR/JDK, **dừng pipeline**, không phân phối một tệp `.aot` cũ còn nằm trong output directory. Nên tạo cache ở đường dẫn/phiên bản mới, kiểm tra exit code và chỉ publish sau khi xác minh thành công.

### 4.4. Bước 3 — Chạy production với AOT cache

Trên cùng **JDK 24** và JAR tương thích:

```bash
java -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Kết quả nghiệp vụ **vẫn là**:

```text
JAVA:120
```

Mục tiêu của cache là giảm công việc chuẩn bị JVM, **không đổi kết quả tính giá**. Với `-XX:AOTCache=...` và không chỉ định chế độ, JDK 24 dùng hành vi mặc định `auto`: JVM **thử** dùng cache và có thể **fallback** nếu cache không thể nạp. Thành công của chương trình **không tự chứng minh cache đã được dùng**.

Để **kiểm tra fail-fast** xem cache có được chấp nhận trên đúng **JDK 24** hay không:

```bash
java -XX:AOTMode=on -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Trong Java 24, `on` khiến JVM báo lỗi/thoát nếu không dùng được cache, thay vì bỏ qua. Trên **JDK 27**, tài liệu khuyến nghị dùng **`-XX:AOTMode=required`** thay cho alias `on`. **Không** bật chế độ fail-fast trong mọi production environment mà chưa cân nhắc độ sẵn sàng: có những hệ thống muốn fallback và ghi metric thay vì không khởi động được.

## 5. Chọn workload ghi nhận đủ đại diện

Hiệu quả AOT phụ thuộc rất lớn vào **chất lượng training run**. Đối với web service, những hoạt động “có mặt” trong training nên gần với hoạt động thường gặp ở production:

| Mảng cần kích hoạt | Ví dụ workload training | Vì sao quan trọng |
| --- | --- | --- |
| **Khởi động framework** | Boot Spring/DI, nạp config, khởi tạo logging, security filters | Nhiều lớp và phụ thuộc được nạp ngay khi start |
| **Đường request phổ biến** | HTTP health/readiness, đọc đối tượng, list/search, serialize JSON | Kích hoạt routing, validation, Jackson/serializer, business code |
| **Kết nối và bảo mật** | Gọi stub TLS/HTTP hoặc DB test, authentication hợp lệ | Nạp các lớp và provider sử dụng khi xử lý thực tế |
| **Các nhánh runtime đáng kể** | Truy vấn có/không có kết quả, cache hit/miss, một loại message phổ biến | Tránh chỉ học một nhánh quá hẹp |
| **Kết thúc đúng quy trình** | Graceful shutdown sau khi hoàn tất requests | Đảm bảo recording có cơ hội được ghi và pipeline nhận exit code |

**Chỉ dùng dữ liệu vô hại:** Training có thể thật sự gọi network, ghi database, gửi email hoặc thực hiện tác vụ theo lịch. Hãy cô lập endpoint, dùng sandbox/mock phù hợp và đặt cờ disable các side effects không muốn có. Đừng “thu thập profile” bằng cách kích hoạt thanh toán hay gửi thông báo tới khách hàng thật.

### 5.1. Dữ liệu quan sát được phải tương tự production, không phải giống từng request

Training không nhất thiết lặp lại từng byte dữ liệu của production. Điều cần đồng nhất là **cấu trúc ứng dụng, những nhóm lớp quan trọng và đường chạy tiêu biểu**. Một bộ test quá nặng vào edge case hiếm có thể tạo cache lớn mà không đem lại lợi ích ở P95/P99 startup thông thường.

Không cần giữ training chạy hàng giờ chỉ để có số lượng request lớn. AOT class loading/linking chủ yếu hưởng lợi từ các đường nạp lớp và quá trình khởi tạo. Với phương án AOT method profiling của JDK 25+, độ dài và cấu trúc của training còn ảnh hưởng chất lượng hồ sơ phương thức. Cần **đo để quyết định**, thay vì đặt thời gian training theo cảm tính.

### 5.2. Workload khác với `.aotconfig`

Một **workload** là tập hoạt động/tham số/luồng request thực sự được chạy. `.aotconfig` là **artifact sinh từ kết quả quan sát**. Không chép một file `.aotconfig` từ ứng dụng khác rồi gọi đó là “huấn luyện thành công”; cũng không đọc nội dung file trung gian như một hợp đồng dữ liệu ổn định để sửa tay.

Một thử nghiệm hữu ích là chạy **hai training workloads** khác nhau rồi đánh giá file cache và **latency thực tế trên cùng production-style workload**. So sánh kết quả thay vì suy luận “file to hơn tức là tốt hơn”.

## 6. Quy tắc nhất quán giữa record, create và production

AOT cache **không phải tài nguyên có thể tái sử dụng tùy ý** giữa phiên bản ứng dụng hoặc nhiều JDK. Theo [Oracle java manual JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache) và [hướng dẫn Inside Java 2026](https://inside.java/2026/01/09/run-aot-cache/), cần giữ đúng các điều kiện sau:

| Điều kiện | Hành động nên làm |
| --- | --- |
| **Application artifacts** | Giữ nguyên nội dung/JAR cần archive, tên/đường dẫn/classpath hợp lệ và thứ tự classpath; tránh repack/rebuild giữa ba pha |
| **JAR metadata** | Giữ timestamp của JAR và cấu trúc entry nếu môi trường kiểm tra tính nhất quán yêu cầu; không copy theo cách thay đổi metadata quan trọng |
| **JDK** | Dùng JDK release/build được hỗ trợ cho cùng cache; tốt nhất record/create/production với cùng JDK image đã pin |
| **OS và CPU architecture** | Tạo và dùng cache trên platform tương thích; đừng phân phối cache Linux x86_64 sang Windows hoặc ARM rồi giả định dùng được |
| **JVM options** | Các tùy chọn tác động tới class loading/module graph/instrumentation cần nhất quán; tránh agents hoặc tính năng sửa class động không tương thích |
| **Classpath** | Ưu tiên **danh sách JAR tường minh**, tránh directory, wildcard và nested JAR loader không được AOT caching hỗ trợ như mong đợi |
| **Environment/config** | Giữ các cấu hình có thể thay đổi lớp được nạp (profiles, feature flags, dependency versions); không đưa secret vào artifacts |
| **Nguồn dữ liệu** | Chỉ huấn luyện đường đi giống production mà không gây side effects hoặc vi phạm chính sách dữ liệu |

**Nếu rebuild ứng dụng, cập nhật thư viện hay nâng JDK, hãy tạo AOT cache mới.** Không dùng cache cũ để “tiết kiệm một lần training” khi nó không còn phản ánh ứng dụng. Nếu hệ thống dùng immutable container images, có thể tạo **`app.jar + app.aot` cùng nhau** trong pipeline cho một image/revision cụ thể.

### 6.1. Thay đổi classpath: “superset” không có nghĩa mọi thay đổi đều an toàn

Trong một số điều kiện, classpath production có thể thêm JAR **phía sau** những JAR đã được ghi nhận và JVM vẫn tận dụng được phần cache tương thích. Tuy nhiên, **đổi thứ tự, thay nội dung hoặc chèn JAR mới ở đầu** có thể thay đổi class resolution. Với các hệ thống phức tạp, hãy coi classpath sau training **không đổi** là baseline an toàn; chỉ nới ràng buộc khi tài liệu JDK và kiểm thử thực tế xác nhận.

### 6.2. Debug/agent và class loading động

JVMTI agents có thể sửa class bytes hoặc search path sau khi JVM đã lên; classpath instrumentation của APM/testing khác nhau giữa record và production có thể khiến cache không tương thích. Đặc biệt chú ý instrumentation agents, `--patch-module`, `--upgrade-module-path`, `--limit-modules`, dynamic attach và những cơ chế sinh class động. Không kết luận tất cả Java agents đều bị cấm; phải đối chiếu tùy chọn cụ thể với **JEP 483 / `java` manual** và logs của bản JDK đang dùng.

## 7. Gỡ lỗi: cache được tạo nhưng không thực sự được dùng

Các trường hợp thường gặp:

| Triệu chứng | Nguyên nhân có thể có | Cách chẩn đoán/sửa |
| --- | --- | --- |
| Không thấy `catalog.aotconfig` | Thiếu `-XX:AOTConfiguration`, sai path, không có quyền ghi, training kết thúc bất thường | Xem exit code/stderr, xác nhận mode `record` và đường dẫn |
| Có `.aotconfig` nhưng chưa có `.aot` | Mới thực hiện **record**, chưa thực hiện **create** | Chạy JVM invocation `-XX:AOTMode=create` với cả `AOTConfiguration` và `AOTCache` |
| `create` thất bại | Cấu hình không đọc được, JAR/JDK/VM options sai hoặc thiếu tài nguyên | Đối chiếu đúng lệnh ba giai đoạn; kiểm tra stderr, file permissions và disk |
| Production chạy bình thường dù cache bị xóa | Chế độ `auto` đã **fallback** | Bật logs, thử `AOTMode=on` JDK 24 hoặc `required` JDK 27 trong môi trường test |
| Cache không nạp sau nâng JDK | Khác release/build hoặc platform | Regenerate cache trên đúng JDK/OS/CPU mục tiêu |
| Cache có nhưng phần lớn lớp vẫn tải từ JAR | Training quá hẹp, dynamic class loading hoặc classpath không phù hợp | Thiết kế lại workload, xem source class loading, xác nhận JAR layout |
| Startup không cải thiện | Ứng dụng nhỏ, startup bị chi phối bởi DB/network, cache không dùng hoặc training không đại diện | Đo theo phase, so sánh với baseline và kiểm tra logs |
| Cache chạy test nhưng lỗi trên production | Thay library, JVM flags, profile config, instrumentation hoặc khác runtime | Khóa artifact, so sánh chính xác môi trường, không chỉ xem file tồn tại |
| Cache tăng kích thước liên tục khi thêm training | Workload gọi quá nhiều lớp ít sử dụng | Tập trung đường đi chính, đo lợi ích thay vì tối đa số lớp đã ghi nhận |

### 7.1. Logs có ích hơn việc kiểm tra file tồn tại

Với JDK 24:

```bash
java -Xlog:cds=info -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Để kiểm tra một lớp được nạp từ đâu, có thể sử dụng:

```bash
java -Xlog:class+load=info -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Tìm các bản ghi nguồn lớp từ archive/shared objects file phù hợp với bản JDK. **Log format và tag chi tiết thay đổi giữa các release**; có thể dùng `java -Xlog:help` để xem tag được JVM thực tế hỗ trợ. Nếu cần fail-fast trong test trên JDK 24, thêm `-XX:AOTMode=on`. Trên JDK 27, ưu tiên `-XX:AOTMode=required` thay vì tiếp tục dạy `on` như cú pháp mới nên dùng.

### 7.2. Có thể benchmark những gì?

Một kế hoạch so sánh thận trọng:

1. **Baseline:** chạy cùng JDK và cùng ứng dụng **không nạp cache ứng dụng**.
2. **AOT:** chạy với `-XX:AOTCache=...`, xác minh cache thực sự được dùng bằng logs.
3. **Lặp nhiều tiến trình khởi động mới**, không chỉ gọi đi gọi lại trong cùng JVM.
4. Đo **time to first response**, readiness/startup time, **RSS/bộ nhớ**, CPU tiêu thụ khi khởi động và **warmup throughput** (đặc biệt JDK 25+).
5. Giữ ổn định data, số request, cấu hình JVM, giới hạn CPU/RAM, mạng và các dependency; báo median/percentiles kèm số lần đo.
6. Nếu hiệu năng tệ hơn, thử workload training khác và so sánh logs để tìm lý do. **Không** giả định JEP 483 cho lợi ích giống nhau với mọi ứng dụng.

`-XX:AOTMode=off` có thể hữu ích để kiểm thử “không dùng AOT”, nhưng nó còn ảnh hưởng khả năng dùng default AOT/CDS, nên cần ghi rõ cấu hình baseline. **Không đưa ra phần trăm cải thiện không có dữ liệu thực nghiệm.**

## 8. Cách làm trên JDK 25–27: giữ ba pha hay dùng lệnh mới?

Tính tới ngày viết, JVM hiện đại vẫn giữ `record` và `AOTConfiguration`, nhưng **JEP 514 — Ahead-of-Time Command-Line Ergonomics** bổ sung cách đơn giản hơn từ JDK 25:

```bash
# JDK 25+ : một lệnh làm training rồi kích hoạt JVM thứ hai để assembly
java -XX:AOTCacheOutput=catalog.aot -cp catalog.jar AotCatalogApp java jvm aot

# Lần chạy production dùng cache vừa tạo
java -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Đây là **hai lần gọi lệnh** (training+assembly kết hợp, rồi production), chứ **không** có nghĩa ứng dụng chỉ chạy một JVM trong cả giai đoạn tạo cache. JVM training khởi chạy **một JVM thứ hai** để thực hiện assembly; do đó môi trường CI/container cần đủ tài nguyên CPU/RAM và quyền tạo subprocess. [Inside Java (09/01/2026)](https://inside.java/2026/01/09/run-aot-cache/) nêu trường hợp heap lớn có thể cần tổng bộ nhớ đáng kể cho hai tiến trình trong quy trình này.

### Khi nào quy trình ba giai đoạn vẫn phù hợp?

- **Training chạy ở môi trường gần production**, assembly chạy ở build agent nhiều RAM/CPU; hai bước cần được chuyển giao qua `.aotconfig` và khớp JDK/platform.
- **Muốn kiểm tra hoặc lưu artifact training** trước khi tạo cache, phục vụ tái lập build và điều tra classpath mismatch.
- **Container training không đủ tài nguyên** cho một JVM assembly bổ sung.
- **Pipeline cần tách quyền** chạy workload khỏi quyền publish image/artifact AOT.

Với JDK 27, `java` manual vẫn mô tả:

```bash
# Tách rõ training
java -XX:AOTMode=record -XX:AOTConfiguration=catalog.aotconfig -cp catalog.jar AotCatalogApp java

# Tạo cache từ recording
java -XX:AOTMode=create -XX:AOTConfiguration=catalog.aotconfig -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp

# Runtime với cache bắt buộc trong kiểm thử tính tương thích
java -XX:AOTMode=required -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Không đem cache **được tạo bởi JDK 24** sang JVM **JDK 27**: phải tạo lại trong cùng môi trường release phù hợp. JDK 25 có thêm **AOT method profiling** (JEP 515), còn JDK 26 mở rộng khả năng cache đối tượng với các GC (JEP 516). Những điểm đó cải thiện cơ hội tối ưu, **không** bãi bỏ yêu cầu về workload đại diện và nhất quán artifacts.

### Phân biệt `AOTCacheOutput` và `AOTCache`

Trên JDK 25+:

- `-XX:AOTCacheOutput=target.aot`: **đường dẫn ghi** cache trong quá trình tạo AOT (training+assembly tự động hoặc `create` phù hợp).
- `-XX:AOTCache=target.aot`: **đường dẫn đọc** cache ở production, hoặc tùy chọn đích ghi trong legacy `create`; không thể dùng chung với `AOTCacheOutput` trong một lệnh.
- `-XX:AOTConfiguration=...`: đường dẫn dữ liệu trung gian cho workflow chia pha; **không phải yêu cầu bắt buộc** khi dùng lệnh một bước `AOTCacheOutput`.

Giữ quy tắc **flags JVM phải đứng trước tên main class / `-jar`**. Nếu đặt chúng sau đối số ứng dụng, chúng sẽ trở thành args của `main` chứ không kích hoạt AOT.

## 9. Thiết kế pipeline AOT an toàn và tái lập

Một pipeline có thể có các bước logic:

```text
Build JAR bất biến
  ├─ checksum/SBOM/dependency lock
  ├─ Training environment, synthetic workload, no side effects
  │     └─ app.aotconfig
  ├─ Assembly environment tương thích
  │     └─ app.aot
  ├─ Validation: đúng app/JDK/platform và cache thực sự nạp
  ├─ Benchmark: baseline vs cache, có số liệu
  └─ Publish app.jar + app.aot cùng revision
```

**Yêu cầu an toàn:** Cache AOT và tệp cấu hình là artifacts sinh từ quá trình thực thi JVM. Không tự xem chúng là file vô hại để chia sẻ công khai: tùy loại dữ liệu được archive và quyền đọc môi trường, chúng có thể mang thông tin nhạy cảm liên quan quá trình chạy training. Đặt quyền truy cập, retention, artifact signing và kiểm soát nguồn đầu vào phù hợp như đối với artifacts build khác. Đồng thời **không** chạy workload training có side effects trên môi trường sản xuất chỉ để tạo cache.

**Yêu cầu vận hành:** Giữ cache và ứng dụng **cùng revision**; khi rollback, rollback cả JAR, cấu hình và AOT cache. Tách rõ cache được JVM sử dụng thành công khỏi cache chỉ tồn tại trên disk. Mặc định dùng `auto` cho môi trường muốn fallback; dùng `required`/`on` trong validation để bắt lỗi tương thích sớm.

## 10. Checklist áp dụng và nâng cấp

1. Xác nhận **JDK thật** bằng `java --version`, `javac --version`, version của container image và ma trận JDK/OS/architecture.
2. Với **JDK 24**, dùng `-XX:AOTMode=record -XX:AOTConfiguration=...` ở training, rồi `-XX:AOTMode=create -XX:AOTConfiguration=... -XX:AOTCache=...`, cuối cùng production với `-XX:AOTCache=...`.
3. Chạy **workload đại diện** cho startup và đường thực thi chính; bảo đảm training kết thúc bình thường và `.aotconfig` được tạo.
4. Dùng classpath/JAR **cụ thể và nhất quán**, tránh thay đường dẫn, thứ tự, timestamps, dependencies và options giữa các pha.
5. Kiểm tra assembly exit code, file `.aot`, JVM logs và khả năng nạp cache; dùng fail-fast mode **của đúng release** khi test.
6. So sánh **latency/CPU/RSS/warmup** giữa baseline và cache trên môi trường tương đồng; không đoán lợi ích từ kích thước `.aot`.
7. Nếu nâng JDK hoặc cập nhật ứng dụng, **regenerate AOT cache**, không tái sử dụng cache lệch release/platform.
8. Với **JDK 25–27**, cân nhắc `-XX:AOTCacheOutput` cho quy trình đơn giản; giữ `record + AOTConfiguration` khi cần chia training và assembly.
9. Với GC và tùy chọn JVM đặc thù, kiểm tra hạn chế **theo release**; không sao chép cảnh báo ZGC của Java 24 sang Java 26+ khi JEP 516 đã thay đổi mức hỗ trợ.
10. Không nhầm AOT cache với **native image**, không dùng `--enable-preview` chỉ để chạy JEP 483; các tính năng Java 24 khác như Stream Gatherers, Class-File API, virtual threads và mật mã hậu lượng tử cần đánh giá độc lập.

## 11. Nguồn chính thức và tài liệu cập nhật

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): thiết kế AOT cache trong Java 24, điều kiện nhất quán giữa training và production.
2. [Oracle Java 24 — `java` command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): định nghĩa chính xác `AOTMode=record/create/auto/on`, `AOTConfiguration`, `AOTCache` và `AOTClassLinking` ở JDK 24.
3. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận AOT class loading/linking thuộc các thay đổi HotSpot của Java 24.
4. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` giúp đơn giản hóa workflow từ Java 25.
5. [OpenJDK — JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): bổ sung hồ sơ phương thức vào AOT cache từ Java 25.
6. [OpenJDK — JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): mở rộng khả năng dùng AOT caching trong Java 26.
7. [Oracle Java 27 — `java` command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache): xác nhận `record`/`AOTConfiguration` còn dùng, `AOTCacheOutput` và `AOTMode=required`.
8. [Inside Java, 09/01/2026 — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): hướng dẫn workflow ba pha và quy trình rút gọn, consistency, memory và benchmark từ các bản JDK mới.
9. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): kinh nghiệm triển khai với JAR/classpath, ghi logs và kiểm tra tính tương thích trong ứng dụng có framework.
