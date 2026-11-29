# Đối chiếu phiên bản JDK, framework và môi trường trước khi triển khai

## 1. Vì sao phải kiểm tra tương thích trước khi phát hành?

Trong module **DATA_PROCESSING**, một pipeline Java có thể đọc dữ liệu từ tệp, cơ sở dữ liệu hoặc message broker; chuẩn hóa, lọc, biến đổi, nhóm, join rồi tổng hợp kết quả. Pipeline có thể chạy đúng trên máy lập trình viên nhưng lỗi ở môi trường kiểm thử hoặc production dù không hề thay đổi mã nguồn. Nguyên nhân thường nằm ở sự khác nhau giữa **JDK dùng để biên dịch**, **framework/thư viện được đóng gói** và **môi trường thực thi**.

Ví dụ, một chương trình dùng Java Stream API để nhóm đơn hàng chạy được trên JDK 21 của máy phát triển nhưng production chỉ có Java 17. Hoặc một tác vụ batch vượt qua unit test nhưng thất bại khi kết nối Kafka, JDBC, hệ thống tệp hoặc checkpoint store vì phiên bản connector và cấu hình môi trường khác nhau. Vì vậy, đối chiếu phiên bản là **cổng kiểm soát trước khi triển khai**, không phải thao tác kiểm tra `java -version` đơn lẻ.

Sau bài này, người học có thể:

- Lập danh mục phiên bản của JDK, công cụ build, framework, thư viện và dịch vụ phụ thuộc.
- Phân biệt JDK biên dịch, mức Java được phép sử dụng và JVM thực thi.
- Kiểm chứng tương thích từ bytecode đến thư viện, connector, hệ điều hành, kiến trúc CPU và container.
- Thiết kế quy trình kiểm tra lặp lại được cho batch, streaming và pipeline xử lý dữ liệu có trạng thái.
- Đưa ra quyết định **triển khai / chặn triển khai** dựa trên bằng chứng đo được.

## 2. Ba lớp tương thích cần đối chiếu

| Lớp | Câu hỏi cần trả lời | Ví dụ nguyên nhân lỗi |
| --- | --- | --- |
| **Build và ngôn ngữ Java** | Build chạy bằng JDK nào? Biên dịch ra bytecode cho phiên bản nào? API Java tối thiểu là gì? | Biên dịch bằng Java 21, phát hành class file cho Java 21 nhưng server chỉ chạy Java 17. |
| **Framework và thư viện** | Framework có hỗ trợ Java đích? Phiên bản Spring, Gradle/Maven, JDBC driver, Kafka client, Spark/Flink, serializer và các thư viện phụ thuộc có tương thích? | Hai thư viện dùng hai phiên bản API khác nhau gây `NoSuchMethodError`. |
| **Runtime và hạ tầng dữ liệu** | JVM thực tế trong image/server là gì? CPU, OS, bộ nhớ, DNS, TLS, timezone, broker, database và kho checkpoint có phù hợp? | Batch chạy được ở local nhưng OOM trong container hoặc sai mốc thời gian do timezone. |

Ba lớp này có quan hệ nối tiếp. Thành công ở lớp build chưa chứng minh framework chạy được; framework khởi động được cũng chưa chứng minh pipeline tạo ra dữ liệu đúng khi xử lý tải và khôi phục trạng thái.

```mermaid
flowchart LR
    A[Chốt phiên bản và cấu hình] --> B[Build có kiểm soát]
    B --> C[Kiểm tra phụ thuộc và bytecode]
    C --> D[Kiểm thử trên runtime đích]
    D --> E[Kiểm thử pipeline và dịch vụ thật]
    E --> F{Đủ bằng chứng?}
    F -- Có --> G[Triển khai theo đợt và giám sát]
    F -- Không --> H[Chặn phát hành, sửa và chạy lại]
    H --> B
```

## 3. Chụp trạng thái phiên bản trước khi thay đổi

Hãy lập một **compatibility inventory** cho đúng commit và artifact chuẩn bị phát hành. Cần ghi ít nhất:

| Nhóm | Thông tin cần thu thập | Nguồn bằng chứng |
| --- | --- | --- |
| Java phát triển và CI | JDK vendor, feature version, bản vá, `JAVA_HOME`, JVM mà build tool đang dùng | `java -version`, `javac -version`, `./gradlew --version` hoặc `mvn -version` |
| Mức Java của ứng dụng | Toolchain, `--release`/`maven.compiler.release`, class-file major version | File cấu hình build, kiểm tra artifact |
| Framework/build plugins | Phiên bản framework, BOM, Gradle wrapper/Maven, plugin biên dịch, annotation processor | Dependency tree, lockfile, cấu hình build, ma trận chính thức của nhà cung cấp |
| Thư viện xử lý dữ liệu | JDBC driver, Kafka client, serializer, Avro/Parquet, SDK, Spark/Flink connector nếu dùng | Dependency tree và tài liệu tương thích theo từng phiên bản |
| Runtime triển khai | Java của container/host, OS, CPU `amd64`/`arm64`, libc, giới hạn CPU/RAM, biến môi trường | Thông tin image và lệnh chạy **trong môi trường triển khai** |
| Dịch vụ bên ngoài | Broker/database phiên bản nào; endpoint, TLS, quyền truy cập, định dạng schema | Manifest triển khai và kiểm thử kết nối thực tế |
| Semantics dữ liệu | Timezone, locale, encoding, quy ước timestamp, schema version, partitioning, thứ tự, checkpoint | Hợp đồng dữ liệu và bộ dữ liệu kiểm thử chuẩn |

Ví dụ các lệnh thu thập (chọn theo hệ thống đang sử dụng):

```bash
# Linux/macOS, chạy cả ở máy phát triển, CI và trong image đích
java -version
javac -version                       # Chỉ có khi cài JDK, không bắt buộc với image JRE
printf '%s\n' "$JAVA_HOME"
./gradlew --version                   # Dự án Gradle
mvn -version                          # Dự án Maven
uname -m                              # Kiến trúc CPU

# Chạy trong container đã build để biết JVM thực sự được dùng
docker run --rm <ten-image>:<tag> java -version
```

Với PowerShell trên Windows, dùng `java -version`, `javac -version`, `$env:JAVA_HOME` và `.\gradlew.bat --version`. Các lệnh Gradle/Maven chỉ áp dụng khi dự án có tool tương ứng; image chỉ chứa JRE thường không có `javac`. Không ghi mật khẩu, token, connection string hoặc toàn bộ biến môi trường vào log kiểm tra.

**Lưu ý:** `java -version` chạy trên máy build không đại diện cho JVM ở container production. Một `Dockerfile` dùng base image khác, một Kubernetes manifest cũ hoặc một server có nhiều Java installation đều có thể làm runtime thực tế lệch khỏi dự kiến. Hãy thu thập bằng chứng từ artifact/image **sẽ được triển khai**.

## 4. Phân biệt JDK build, `--release` và JVM chạy

Java có ba khái niệm dễ nhầm:

1. **Build JDK:** bộ JDK thực thi compiler và công cụ build, ví dụ JDK 21 trên CI.
2. **Target release/API:** phiên bản Java tối thiểu mà mã ứng dụng được phép dùng, ví dụ Java 17.
3. **Runtime JDK/JRE:** JVM thực thi class file, ví dụ Java 17 bên trong container.

Một JDK mới thường biên dịch được chương trình cho Java cũ hơn khi dùng `javac --release N` trong phạm vi release mà compiler hỗ trợ. Cờ này giới hạn đồng thời cú pháp, bytecode và API chuẩn của Java đích. Chỉ dùng `-source N -target N` có thể vẫn vô tình tham chiếu API chỉ tồn tại trên JDK mới, dẫn tới lỗi ở runtime cũ.

Ví dụ dưới đây sử dụng API xuất hiện ở Java 21:

```java
public class ReleaseTrap {
    public static void main(String[] args) {
        Thread.ofVirtual().start(() -> System.out.println("Processing started"));
    }
}
```

Khi biên dịch trên JDK 21, `javac --release 17 ReleaseTrap.java` sẽ báo lỗi vì `Thread.ofVirtual()` không thuộc API Java 17. Đây là hành vi cần thiết nếu production chạy Java 17. Dùng `--release` còn giúp phát hiện vấn đề sớm trong CI.

Một vài class-file major version thường gặp:

| Java | Major version của `.class` |
| --- | ---: |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |
| 25 | 69 |

Nếu JVM Java 17 nhận một class file major 65, nó không thể tải lớp đó và thường ném `UnsupportedClassVersionError`. Cùng lỗi có thể đến từ **thư viện phụ thuộc** được build cho Java mới hơn, ngay cả khi class của ứng dụng đã dùng `--release 17`.

### Cấu hình mẫu với Gradle

Trong `build.gradle` (Groovy DSL), nếu Java 17 là mức hỗ trợ tối thiểu:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

Gradle **toolchain** giúp chọn Java để biên dịch; `options.release` xác định API và bytecode đích. Ngoài ra phải chọn **Gradle wrapper và plugin** có khả năng chạy trên JVM dùng để khởi động Gradle; hỗ trợ JDK của Gradle, toolchain và plugin là những ma trận khác nhau. Khi thay JDK hoặc Gradle, hãy đối chiếu tài liệu của đúng phiên bản đang dùng.

### Cấu hình mẫu với Maven

Trong `pom.xml`, khi dự án đã cấu hình Maven Compiler Plugin hỗ trợ `release`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Nên cố định phiên bản Maven Compiler Plugin và các build plugin theo phiên bản đã kiểm chứng, dùng Maven Toolchains hoặc cấu hình JDK của CI khi môi trường có nhiều JDK. `mvn -version` cho biết **Java đang chạy Maven**, chưa đủ để khẳng định compiler/JDK được chọn trong cấu hình toolchain. Cũng cần kiểm tra framework và dependency yêu cầu Java tối thiểu nào.

### Kiểm tra bytecode thật sau build

```bash
# Ví dụ khi bản build sinh class dưới build/classes/java/main
javap -verbose build/classes/java/main/com/example/processing/Job.class

# Quan sát dòng: major version: 61 (Java 17)
```

Thay đường dẫn class theo artifact thực tế. Kiểm tra một class chỉ là bước khảo sát: muốn đủ chắc chắn phải xét thêm các JAR phụ thuộc đóng gói/chạy kèm, các JAR multi-release và những thành phần được nạp động. Không suy ra toàn bộ artifact tương thích chỉ từ class chính.

## 5. Đối chiếu framework, dependency và connector

Mỗi framework có **ma trận hỗ trợ chính thức** giữa phiên bản framework, Java, thư viện và nền tảng chạy. Tại thời điểm phát hành, tra đúng tài liệu của bản framework đang sử dụng; không giả định rằng mọi phiên bản Spring, Spark, Flink, Kafka client hoặc JDBC đều hỗ trợ mọi bản Java LTS.

### Những điểm đối chiếu quan trọng

| Thành phần | Điều phải xác minh | Nguy cơ thường gặp |
| --- | --- | --- |
| Spring Boot/Spring Framework hoặc framework khác | Phiên bản framework hỗ trợ Java đích; plugin build, auto configuration và starter khớp nhau | Framework khởi động lỗi, thiếu method/class hoặc thay đổi namespace. |
| Java Collections và Stream API | API Java dùng trong `Stream`, `Collectors`, `CompletableFuture` có thuộc release đích | Mã biên dịch ở JDK mới nhưng lỗi trên JVM cũ. |
| JDBC/ORM | Driver hỗ trợ JDK và phiên bản database; kiểu ngày/giờ, transaction, connection pool | Lỗi kết nối, sai ánh xạ kiểu dữ liệu hoặc transaction. |
| Kafka client/serializer | Client, broker, schema registry và serializer tương thích; hỗ trợ cơ chế bảo mật đang cấu hình | Không đọc được message, lỗi deserialization, consumer rebalance liên tục. |
| Spark/Flink nếu sử dụng | Phiên bản engine, JDK, Scala binary version, connector và format library phù hợp | `ClassNotFoundException`, serialization lỗi, checkpoint không restore được. |
| JSON/Avro/Parquet | Phiên bản library và schema có tương thích với dữ liệu đang lưu/đẩy đi | Lỗi parse hoặc thay đổi ý nghĩa cột mà build vẫn PASS. |
| Thư viện native | OS, CPU, libc và native binary có đúng môi trường không | `UnsatisfiedLinkError`, crash hoặc sai kết quả nén/giải nén. |

Quy trình thực hiện:

1. Xác định framework/runtime **thực tế** của ứng dụng: Java thuần, Spring Batch, ứng dụng Kafka Streams, job Spark/Flink hay tổ hợp của chúng.
2. Tra tài liệu hỗ trợ của từng thành phần với **đúng phiên bản**, gồm Java tối thiểu/tối đa, engine/broker/database và plugin.
3. Xuất cây dependency bằng công cụ build để tìm phiên bản thực tế được giải quyết sau khi áp dụng BOM và các dependency transitively imported.
4. Đối chiếu những thay đổi phá vỡ tương thích: `javax.*` sang `jakarta.*`, thay đổi signature, serialization format, module access/reflective access, SLF4J/logging binding, API bị loại bỏ.
5. Khóa phiên bản cần thiết bằng dependency locking/lockfile hoặc cơ chế tương đương; tái build đúng commit để kiểm chứng.

```bash
# Chọn lệnh theo dự án
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency kafka-clients --configuration runtimeClasspath
mvn dependency:tree
```

Không chỉ kiểm tra direct dependencies: thư viện tải transitively có thể đưa vào classpath một phiên bản API khác kỳ vọng của framework. `NoSuchMethodError` hoặc `NoClassDefFoundError` khi runtime thường là tín hiệu cần đối chiếu resolved dependencies, classpath/module path và nội dung artifact.

**Riêng pipeline phân tán:** xác minh version engine và connector ở cả phía client lẫn cluster; kiểm tra classloader isolation, định dạng state/checkpoint và quy trình nâng cấp theo tài liệu của engine. Với connector có native library, thử chạy trên đúng OS/CPU của worker node.

## 6. Môi trường chạy ảnh hưởng trực tiếp đến kết quả dữ liệu

Ngay cả khi mã và thư viện đã tương thích, pipeline vẫn có thể sai kết quả hoặc ngưng hoạt động do thông số môi trường. Cần kiểm tra cả khả năng **chạy** lẫn **tính đúng đắn của dữ liệu**.

| Nhóm môi trường | Kiểm tra trước triển khai | Ảnh hưởng đến pipeline |
| --- | --- | --- |
| Container và CPU | Base image/JDK vendor, kiến trúc `amd64` hoặc `arm64`, libc; image digest và provenance | Native codec/driver không nạp được; runtime khác CI. |
| Bộ nhớ và CPU | Giới hạn container, heap, off-heap/direct memory, thread pool, GC, kích thước lô | OOM, GC pause, batch chậm, streaming tụt nhịp hoặc backpressure. |
| Mạng và TLS | DNS, route, cổng, CA certificate, TLS, IAM/credentials, certificate rotation | Kafka/JDBC/storage không kết nối hoặc hết quyền. |
| Timezone và locale | `user.timezone`, locale, charset, chuẩn `Instant`/`OffsetDateTime`, múi giờ nghiệp vụ | Windowing lệch ranh giới ngày, join sai thời điểm, lỗi parse số/ngày. |
| File và storage | Encoding UTF-8, separator, đường dẫn, quyền đọc/ghi, dung lượng, retention | Mất dữ liệu trung gian, checkpoint không lưu, lỗi nhập CSV. |
| Schema và hợp đồng dữ liệu | Tương thích ngược/thuận của schema, nullability, precision, thứ tự cột, key | Sai số tổng hợp, lỗi deserialize hoặc join thiếu dòng. |
| Trạng thái và phục hồi | Vị trí checkpoint, format state, checkpoint interval, idempotency, offset/commit strategy | Duplicate, bỏ sót bản ghi, mất state khi restart. |
| Tải và điều tiết | Input rate, partition count, concurrency, timeout, retry, backoff, queue size | Backpressure, tràn hàng đợi, tạo tải lặp vào hệ thống nguồn. |

### Ví dụ: lỗi timezone không làm chương trình crash

Giả sử báo cáo doanh thu phải nhóm theo **ngày kinh doanh tại Việt Nam**. Nếu nơi phát triển dùng `Asia/Ho_Chi_Minh` nhưng container lại chạy theo UTC, biểu thức chuyển timestamp thành `LocalDate` bằng timezone mặc định có thể đưa giao dịch sát nửa đêm vào sai ngày. Không có exception nào xuất hiện, nhưng tổng doanh thu từng ngày không còn đúng.

Với dữ liệu timestamp, hãy lưu thời điểm tuyệt đối bằng `Instant` khi thích hợp, quy định timezone nghiệp vụ trong hợp đồng dữ liệu và truyền `ZoneId` rõ ràng:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public class BusinessDate {
    private static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    public static LocalDate fromEventTime(Instant eventTime) {
        return eventTime.atZone(BUSINESS_ZONE).toLocalDate();
    }
}
```

Đoạn code này dùng API Java ổn định và tránh phụ thuộc vào timezone mặc định của host. Với streaming window, còn phải định nghĩa **event time hay processing time**, watermark, lateness và cách xử lý dữ liệu đến muộn; việc hai môi trường cùng JDK không bảo đảm cửa sổ cho ra cùng kết quả khi cấu hình những yếu tố này khác nhau.

### Ví dụ: lỗi giới hạn bộ nhớ

Một batch đọc toàn bộ tệp 5 GB vào `List` rồi mới dùng `stream().collect(...)` có thể vượt giới hạn RAM container dù máy cá nhân có đủ bộ nhớ. Kiểm tra heap, bộ nhớ ngoài heap, số worker, kích thước batch và độ lớn cấu trúc trung gian. Nếu dữ liệu lớn, cân nhắc đọc theo lô, xử lý streaming, đẩy aggregation xuống nơi lưu trữ hoặc dùng engine phân tán. Chạy load test với **giới hạn thực của container**, theo dõi peak RSS, heap, GC, throughput, latency và backlog.

## 7. Thiết kế ma trận tương thích có thể kiểm chứng

Không nhất thiết thử mọi tổ hợp phiên bản; hãy kiểm tra những cấu hình **được hỗ trợ và dự định triển khai**. Ví dụ minh họa cho một pipeline đọc JDBC, chuẩn hóa và gom nhóm bằng Java Stream API:

| Cấu hình | JDK build | Java release | JVM chạy | Framework/driver | Kết luận sơ bộ |
| --- | --- | --- | --- | --- | --- |
| A — môi trường đích | 17 | 17 | 17 | Theo ma trận chính thức, đã khóa version | **Ứng viên hợp lệ**, phải chạy kiểm thử tích hợp. |
| B — CI dùng JDK mới | 21 | 17 | 17 | Phụ thuộc đều hỗ trợ Java 17 | **Có thể hợp lệ** nếu build dùng `--release 17` và toàn bộ JAR chạy trên Java 17. |
| C — bytecode quá mới | 21 | 21 | 17 | Bất kỳ | **Chặn**: Java 17 không chạy được class file Java 21. |
| D — driver không phù hợp | 17 | 17 | 17 | Driver không hỗ trợ phiên bản database đích | **Chặn** đến khi chọn driver hoặc database tương thích. |
| E — sai cấu hình dữ liệu | 17 | 17 | 17 | Tương thích | **Chặn** nếu timezone/schema làm kết quả nghiệp vụ sai. |

Các hàng trên là **tình huống giả định**, không phải bảng cam kết hỗ trợ của một bản framework, JDBC driver hoặc database cụ thể. Kết luận cuối cùng phải dựa trên phiên bản đã chọn, tài liệu chính thức và kết quả kiểm thử thực tế.

Mỗi ô kiểm tra nên có: `component`, `expectedVersion`, `actualVersion`, `sourceOfTruth`, `testResult`, `owner` và `timestamp`. Lưu inventory cùng build ID, commit SHA, digest của image và báo cáo kiểm thử để người vận hành truy được những gì đã phát hành.

## 8. Quy trình kiểm tra trước khi triển khai

### Bước 1 — Chốt baseline

Ghi nhận Java release tối thiểu, framework, Gradle/Maven wrapper, BOM, phiên bản connector, engine/broker/database và base image. Kiểm tra các thay đổi phiên bản giữa release hiện tại và release sắp triển khai. Nếu nâng đồng thời JDK, framework và connector, cần có lộ trình kiểm thử đủ để khoanh vùng lỗi.

### Bước 2 — Build sạch và kiểm tra artifact

Chạy build từ cùng commit, dùng wrapper và dependency resolution đã kiểm soát. Xác nhận `--release`, class-file versions, manifest, các JAR thư viện và tài nguyên đóng gói. Với ứng dụng sử dụng reflection, annotation processor hoặc native codec, bổ sung smoke test vì chỉ kiểm tra major version chưa phát hiện được các lỗi đó.

### Bước 3 — Kiểm thử trên đúng runtime đích

Chạy chính artifact/image sắp phát hành bằng JDK, hệ điều hành, kiến trúc CPU và giới hạn tài nguyên tương đương production. Kiểm tra startup, health/readiness, SSL handshake, JDBC/Kafka/storage connectivity, phân giải DNS và việc đọc cấu hình. Không cần chạy production trực tiếp để xác minh, nhưng môi trường kiểm thử phải đại diện cho các thuộc tính ảnh hưởng đến hành vi.

### Bước 4 — Kiểm thử đúng kết quả pipeline

Tạo bộ dữ liệu vàng có đầu vào và đầu ra kỳ vọng, bao gồm:

- Bản ghi hợp lệ, rỗng, trùng khóa, sai schema, sai encoding và bị lỗi parse.
- Timestamp trước/sau nửa đêm, ngày chuyển tháng, event trễ, dữ liệu lệch thứ tự.
- Join thiếu khóa, `null`, group/aggregation với số lượng lớn, overflow và làm tròn số.
- Restart giữa chừng; retry; lỗi nguồn/đích; duplicate; phục hồi checkpoint và offset.
- Batch lớn hoặc streaming tải tăng đột biến để xem backlog, backpressure và memory.

So sánh output theo **giá trị nghiệp vụ** (tổng, count, key set, checksum có quy ước, sai số số thực nếu được phép), không dựa vào thứ tự phần tử khi nguồn dữ liệu không cam kết thứ tự. Kiểm chứng cả các invariant như `input = accepted + rejected` trong trường hợp pipeline có đầy đủ phân loại, hoặc tổng tiền trước/sau bước chuẩn hóa phải bằng nhau nếu nghiệp vụ yêu cầu.

### Bước 5 — Kiểm thử nâng cấp và quay lui

Nếu pipeline có trạng thái hoặc thay đổi schema, phải thử restore checkpoint từ release trước, đọc dữ liệu cũ, xử lý event mới và quay lui đúng quy trình. Không mặc định checkpoint hay state format luôn tương thích giữa các phiên bản engine. Với batch phải xác định chiến lược chạy lại an toàn, cơ chế idempotency và dấu mốc xử lý để tránh ghi trùng.

### Bước 6 — Phát hành có quan sát

Phát hành theo đợt/canary khi phù hợp; theo dõi error rate, data-quality alerts, throughput, end-to-end latency, consumer lag, CPU/RAM, GC, số retry, checkpoint success và thời gian khôi phục. Quy định trước ngưỡng dừng, rollback và cách xử lý bản ghi đã phát sinh trong lúc rollout. Sự cố dữ liệu có thể xuất hiện **sau** khi ứng dụng báo healthy.

## 9. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Kiểm tra đầu tiên | Hành động điển hình |
| --- | --- | --- |
| `UnsupportedClassVersionError` | So sánh major version của class/JAR và JVM đích | Biên dịch bằng `--release` phù hợp hoặc nâng JVM theo ma trận đã xác nhận. |
| `NoSuchMethodError`, `NoClassDefFoundError` | Dependency tree, BOM, JAR trong runtime, classpath | Gỡ xung đột phiên bản, khóa lại cây phụ thuộc và build lại. |
| `InaccessibleObjectException` | Framework/library dùng reflection trên JDK mới; module access | Nâng thư viện/framework tương thích; xem giải pháp mở module chỉ khi đã đánh giá. |
| `SSLHandshakeException` | Truststore/CA, TLS protocol, hostname, thời hạn certificate | Sửa trust chain/cấu hình TLS đúng môi trường. |
| `UnsatisfiedLinkError` | Native library, OS, libc, CPU architecture | Dùng binary/image phù hợp và thử trực tiếp trên runtime đích. |
| OOM hoặc consumer lag tăng | Heap + off-heap, giới hạn container, batch size, concurrency, backpressure | Điều chỉnh tài nguyên và chiến lược xử lý, chạy lại load test. |
| Output lệch nhưng không lỗi | Timezone, schema, thứ tự, null, độ chính xác, watermark, retry | Chạy golden dataset, so sánh kết quả và hợp đồng dữ liệu. |
| Không restore được checkpoint | Engine version, định dạng state, cấu hình serializer, đường dẫn và quyền | Dùng quy trình nâng cấp state/checkpoint được engine hỗ trợ, thử rollback. |

**Nguyên tắc điều tra:** chụp lại Java thực tế, resolved dependencies, image digest và cấu hình đang chạy trước khi thay đổi. Tách bạch lỗi nạp class, lỗi kết nối, lỗi tài nguyên và lỗi logic dữ liệu; chúng có dấu hiệu và cách khắc phục khác nhau.

## 10. Checklist quyết định phát hành

Trước khi chuyển trạng thái từ *ready for test* sang *ready for deployment*, kiểm tra từng cổng sau:

| Cổng | Điều kiện PASS | Bằng chứng tối thiểu |
| --- | --- | --- |
| **JDK/bytecode** | JVM đích đọc được toàn bộ bytecode và API ứng dụng sử dụng | Build log, cấu hình `--release`, kiểm tra artifact trên runtime đích. |
| **Framework/connector** | Đúng tổ hợp được nhà cung cấp hỗ trợ; không có xung đột dependency | Ma trận chính thức, BOM/lockfile, dependency report. |
| **Runtime** | Image/host có đúng Java, CPU, cấu hình bộ nhớ và hệ điều hành | Image digest, `java -version` thực tế, manifest tài nguyên. |
| **Tích hợp** | Kết nối được tới database/broker/storage qua TLS và quyền chuẩn | Kết quả smoke/integration test không lộ secrets. |
| **Data correctness** | Bộ dữ liệu vàng, edge cases, kiểm tra invariant đều PASS | Báo cáo so sánh input/output và chỉ số chất lượng dữ liệu. |
| **Chịu tải/khôi phục** | Đạt mục tiêu tải, xử lý lỗi, retry, restart và checkpoint theo yêu cầu | Load test, failover/restore test, quan sát memory và lag. |
| **Rollout/rollback** | Có ngưỡng giám sát, người chịu trách nhiệm và quy trình phục hồi đã thử | Kế hoạch phát hành và biên bản thử rollback. |

Chỉ khi toàn bộ cổng bắt buộc đạt, release mới đủ điều kiện triển khai. Nếu chưa có dữ liệu cho một cổng quan trọng, trạng thái là **chưa xác minh**, không được mặc định là PASS.

## 11. Bài thực hành tự kiểm tra

**Tình huống:** Nhóm phát triển một pipeline xử lý đơn hàng bằng Java Stream API. CI dùng JDK 21, ứng dụng đặt `--release 17`, runtime production dùng Java 17. Sau khi nâng một thư viện serialization, ứng dụng khởi động bình thường nhưng gặp `UnsupportedClassVersionError` khi lần đầu đọc message; trong một lần chạy khác, tổng doanh thu theo ngày bị lệch dù không có exception.

Hãy thực hiện các việc sau:

1. Kiểm tra version thực tế của JVM trong image production và major version của class thuộc JAR serialization bị lỗi.
2. Xuất dependency tree để xác định JAR nào và đường phụ thuộc nào đã đưa phiên bản mới vào runtime.
3. Tra ma trận hỗ trợ của thư viện serialization với Java 17; chọn phiên bản tương thích hoặc đề xuất nâng JVM sau khi đánh giá toàn bộ framework.
4. Lập golden dataset gồm sự kiện sát 00:00 theo `Asia/Ho_Chi_Minh`, xác định dùng event time hay processing time và đối chiếu với kết quả kỳ vọng.
5. Chạy lại integration test trong image đích, kiểm thử rollback/đọc lại dữ liệu, lưu bằng chứng vào biên bản phát hành.

**Hướng phân tích:** `--release 17` chỉ bảo vệ mã **được biên dịch với cấu hình đó**; nó không tự chuyển đổi bytecode của JAR phụ thuộc. `UnsupportedClassVersionError` ở thời điểm nạp một lớp trong thư viện gợi ý dependency có thể yêu cầu JVM mới hơn. Sai số doanh thu theo ngày lại cần kiểm tra timezone, timestamp, event-time window và hợp đồng dữ liệu, không thể kết luận chỉ từ phiên bản JDK.

## 12. Ghi nhớ

Đối chiếu tương thích cho hệ thống xử lý dữ liệu phải trả lời đồng thời ba câu hỏi: **artifact có chạy được trên JVM đích không; framework/connector có hoạt động với dịch vụ phụ thuộc không; kết quả pipeline có đúng và khôi phục được dưới cấu hình production không?** Bảng phiên bản chỉ là điểm bắt đầu. Quyết định phát hành đáng tin cậy cần build tái lập được, ma trận hỗ trợ đã xác minh, kiểm thử trên môi trường đại diện và bằng chứng về chất lượng dữ liệu.
