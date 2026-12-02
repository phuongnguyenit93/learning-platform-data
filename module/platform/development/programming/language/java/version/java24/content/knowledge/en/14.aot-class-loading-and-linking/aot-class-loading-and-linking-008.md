# Đo thời gian startup và xây dựng quy trình tái tạo cache

> **Chương:** Nạp và liên kết lớp AOT — **JAVA_VERSION_JAVA24**. Bài học xây dựng một quy trình có thể lặp lại để tạo **Ahead-of-Time (AOT) cache**, xác minh JVM thực sự sử dụng cache và đo chênh lệch thời gian khởi động. Trọng tâm là **JEP 483: Ahead-of-Time Class Loading & Linking**, được phát hành như một khả năng chính thức của HotSpot trong **JDK 24**, đồng thời cập nhật thay đổi của JDK 25–27 để tránh dùng quy trình cũ một cách máy móc.

**Nguyên tắc cập nhật:** JDK 24 dùng hai lượt riêng để **record** và **create** cache; từ **JDK 25, JEP 514** bổ sung `-XX:AOTCacheOutput=...` để đơn giản hóa việc tạo cache. **JEP 515 (JDK 25)** mở rộng tối ưu AOT với phương thức profiling; **JEP 516 (JDK 26)** cải thiện khả năng lưu đối tượng AOT với các garbage collector khác nhau. Trên **JDK 27**, `-XX:AOTMode=required` là tên rõ nghĩa hơn cho chế độ kiểm tra cache bắt buộc, thay cho `on`. Những phần phụ thuộc phiên bản được tách riêng trong bài.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao class loading và linking tác động đến **startup** và AOT cache hỗ trợ giảm công việc phải làm lúc khởi chạy.
2. Phân biệt **training**, **assembly/cache creation** và **production**; không nhầm AOT cache với native image.
3. Tạo ứng dụng JAR mẫu, thực hiện ba giai đoạn bằng lệnh **JDK 24** chính xác.
4. Đo **wall-clock time** của chương trình hoàn chỉnh; phân biệt thời gian từ khởi động process đến **ready-to-serve** của server.
5. Biết lấy mẫu nhiều lần, báo cáo median/P95 và tránh suy luận tăng tốc từ một kết quả đơn lẻ.
6. Xác minh cache đã được dùng bằng `-Xlog:cds` (JDK 24), `-Xlog:aot` (JDK mới) và chế độ fail-fast phù hợp.
7. Thiết kế quy trình CI/CD **tái tạo cache** khi mã ứng dụng, JAR, JDK, OS/CPU hoặc tùy chọn chạy thay đổi.
8. Hiểu giới hạn, fallback, tác dụng của workload training và các khác biệt khi nâng cấp từ Java 24 lên Java 25+.

**Chuẩn bị:** JDK 24 hoặc mới hơn có HotSpot AOT support; quyền chạy `java`, `javac`, `jar`. Ví dụ dùng terminal và một ứng dụng Java nhỏ, không cần Gradle/Maven, hệ thống mạng hoặc thư viện bên thứ ba.

## 2. AOT cache đang tối ưu công việc gì?

Trong khởi động thông thường, JVM thực hiện nhiều công việc trước và trong lúc ứng dụng sẵn sàng:

- Khởi tạo runtime và mô-đun nền tảng.
- Tìm, đọc, kiểm tra và phân tích nội dung các class.
- Nạp và liên kết những lớp mà ứng dụng chạm tới.
- Khởi tạo framework, cấu hình, tài nguyên của ứng dụng.
- Sau đó mới xử lý tác vụ thực tế hoặc nhận request.

**JEP 483** sử dụng một lần chạy **training** để quan sát các class được ứng dụng dùng, rồi chuẩn bị trước nhiều kết quả của việc **nạp và liên kết**. Cache chứa các cấu trúc đã chuẩn bị để JVM ở lượt production có thể tái sử dụng. Về bản chất, đây là bước mở rộng hướng Class Data Sharing (CDS) của HotSpot.

~~~mermaid
flowchart LR
    A["JAR + JDK + workload mẫu"] --> B["Training<br/>AOTMode=record"]
    B --> C["app.aotconf"]
    C --> D["Assembly<br/>AOTMode=create"]
    D --> E["app.aot"]
    E --> F["Production<br/>-XX:AOTCache=app.aot"]
    F --> G["Bớt công việc load/link<br/>khi khởi động"]
~~~

**AOT cache không phải native image:**

| Khía cạnh | HotSpot AOT cache (JEP 483) | Native image (một cơ chế khác) |
|---|---|---|
| Đầu ra triển khai | `.aot` dùng cùng JVM và ứng dụng | Chương trình được biên dịch thành binary native theo công cụ liên quan |
| Cách chạy | Vẫn dùng `java -jar app.jar` | Chạy executable riêng |
| Phụ thuộc JDK/runtime | **Có**: cache được tạo cho một bản JDK và cấu hình tương thích | Tùy công cụ native image |
| Trọng tâm của JDK 24 | Nạp và liên kết lớp trước khi chạy thật | Không phải mục tiêu của JEP 483 |
| Hiệu quả | Phụ thuộc lượng công việc startup có thể cache | Có mô hình và đánh đổi khác |

**Không có bảo đảm tăng tốc cố định.** Một ứng dụng chỉ có vài lớp có thể không có lợi ích lớn; framework phải đọc nhiều class thường có tiềm năng hơn. Nếu thời gian chủ yếu nằm ở network, database migration hoặc việc chờ dịch vụ bên ngoài, AOT cache không xóa được những khoảng chờ đó.

## 3. Định nghĩa chính xác “thời gian startup”

Trước khi đo, hãy chọn **mốc bắt đầu và mốc kết thúc**:

| Chỉ số | Bắt đầu | Kết thúc | Dùng khi nào |
|---|---|---|---|
| **Process elapsed / wall-clock** | Công cụ đo bắt đầu chạy lệnh `java` | Process Java thoát | Chương trình CLI chạy ngắn, batch job |
| **Time-to-ready (TTR)** | Bắt đầu tạo process Java | Server sẵn sàng đáp ứng health/readiness và xử lý request | Microservice, web service |
| **Time-to-first-successful-request** | Bắt đầu tạo process | Một request chuẩn nhận phản hồi thành công | Quan sát hành vi end-to-end của ứng dụng |
| **Warm-up** | Ứng dụng vừa sẵn sàng | Thông lượng/độ trễ đạt trạng thái mục tiêu | Server có JIT/profile, hệ thống chịu tải |
| **Thời gian tạo cache** | Bắt đầu training | `app.aot` được tạo và xác minh | Chi phí build/deployment, **không phải** runtime startup |

**Hai lỗi đo phổ biến:**

- Đặt `long start = System.nanoTime();` ngay trong `main` rồi báo đó là “JVM startup”: phép đo này **bỏ sót** thời gian launcher/JVM khởi tạo **trước `main`**. `nanoTime` hữu ích để đo một đoạn code, nhưng không đủ để xác định thời gian startup từ lúc tạo process.
- Dùng thời gian `java -XX:AOTMode=record ...` để so với thời gian production: **training được thiết kế để thu thập dữ liệu**, không phải điều kiện đo tốc độ khởi động thông thường.

Trong phần thực hành, chương trình chạy và kết thúc ngay nên **wall-clock duration** là phép đo rõ ràng. Với một HTTP server chạy liên tục, hãy dùng công cụ ngoài tiến trình đo thời gian đến lúc **health check thành công**, rồi tách riêng phép đo warm-up/throughput.

## 4. Tạo một JAR mẫu đủ để huấn luyện và đo

Không nên đo source-file mode (`java StartupProbe.java`), vì việc biên dịch mã nguồn có thể làm nhiễu phép đo. Cũng không nên dùng classpath là **thư mục class không rỗng** trong bài thực hành AOT cache: CDS/AOT có các giới hạn về vị trí class và độ ổn định classpath. Ta sẽ đóng gói thành **JAR**, giữ tên và đường dẫn JAR nhất quán trong cả ba giai đoạn.

Tạo tệp **`StartupProbe.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.regex.Pattern;

public class StartupProbe {
    private static final Pattern DIGITS = Pattern.compile("\\d+");
    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ofPattern("yyyy-MM-dd");

    static long calculate() {
        return List.of("10", "20", "bad", "30")
                .stream()
                .filter(s -> DIGITS.matcher(s).matches())
                .mapToLong(Long::parseLong)
                .sum();
    }

    public static void main(String[] args) {
        long result = calculate();
        String date = LocalDate.of(2026, 11, 29).format(FORMAT);

        System.out.println("READY sum=" + result + " day=" + date);
    }
}
~~~

Đầu ra cố định:

~~~text
READY sum=60 day=2026-11-29
~~~

Ví dụ tải một số lớp từ `java.util.regex`, `java.time` và `java.util.stream` để minh họa việc JVM thực thi công việc khởi động. **Nó không phải một benchmark đại diện cho mọi ứng dụng thực tế.** Không suy luận rằng kết quả của ứng dụng nhỏ sẽ giống một server nhiều framework.

Biên dịch và đóng JAR:

~~~shell
javac -encoding UTF-8 -d classes StartupProbe.java
jar --create --file app.jar --main-class StartupProbe -C classes .
java -jar app.jar
~~~

Ở đây:

- `javac -d classes` sinh `StartupProbe.class` trong thư mục build tạm.
- `jar --create ... --main-class` đóng class và thông tin entrypoint vào `app.jar`.
- Khi đo và tạo cache, **chỉ chạy `-jar app.jar`**, không chạy từ thư mục `classes`.
- Tệp `app.jar` cần được giữ **nguyên vẹn** trong suốt lượt training, tạo cache và đo; không biên dịch lại giữa các lượt.

Trên Windows PowerShell, lệnh `jar` và `javac` có cú pháp như trên. Tùy thuộc quyền hệ thống, thư mục `classes` có thể được tạo tự động bởi `javac`; nếu không, tạo thư mục trước.

## 5. JDK 24: quy trình ba giai đoạn chính thức

Đầu tiên kiểm tra **đúng JDK 24**:

~~~shell
java --version
javac --version
~~~

Trên máy có nhiều bản Java, `java` và `javac` phải đến cùng JDK. Tất cả lệnh sau chạy trong thư mục chứa **`app.jar`**.

### Bước 1 — Training: thu thập mô tả AOT

~~~shell
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconf \
     -jar app.jar
~~~

Dùng **một dòng** trên Windows:

~~~powershell
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconf -jar app.jar
~~~

JVM **thực thi ứng dụng** trong training, quan sát những lớp/hành vi thích hợp và ghi **`app.aotconf`**. Với ví dụ trên bạn vẫn nhìn thấy dòng `READY ...`. Tệp cấu hình AOT này được tạo để máy ảo sử dụng trong bước tiếp theo; **không chỉnh sửa thủ công**.

**Với server:** Phải khởi động tới readiness và cho đi qua các đường request có ý nghĩa (có thể là health check, một vài request điển hình), sau đó tắt ứng dụng **có kiểm soát** để training kết thúc và lưu cấu hình. Nếu chỉ khởi tạo process nhưng chưa kích hoạt các thành phần quan trọng, cache có thể bỏ lỡ những class cần thiết.

### Bước 2 — Assembly: tạo `app.aot`

~~~shell
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconf \
     -XX:AOTCache=app.aot \
     -jar app.jar
~~~

Trên Windows cũng dùng lệnh một dòng như trên.

Bước này **không chạy lại `main` như một lượt xử lý nghiệp vụ**; JVM đọc mô tả từ `app.aotconf` và tạo cache nhị phân **`app.aot`**. Kiểm tra tệp đã thực sự được tạo và có dung lượng khác 0 trước khi sử dụng.

### Bước 3 — Production: khởi chạy với cache

~~~shell
java -XX:AOTCache=app.aot -jar app.jar
~~~

Đầu ra ứng dụng vẫn phải là:

~~~text
READY sum=60 day=2026-11-29
~~~

Nếu mọi điều kiện tương thích thỏa mãn, HotSpot tải `app.aot` và tận dụng các phần đã nạp/liên kết trước. **Cache không thay đổi thuật toán `calculate()` hay giá trị đầu ra**.

### Toàn bộ quy trình tóm tắt

~~~mermaid
flowchart TD
    A["Đóng JAR: app.jar"] --> B["Record<br/>-XX:AOTMode=record"]
    B --> C{"app.aotconf<br/>có hợp lệ?"}
    C -->|"Không"| F["Dừng build, điều tra lỗi"]
    C -->|"Có"| D["Create<br/>-XX:AOTMode=create"]
    D --> E{"app.aot<br/>có tồn tại?"}
    E -->|"Không"| F
    E -->|"Có"| G["Smoke test với cache"]
    G --> H{"Output đúng và cache load?"}
    H -->|"Không"| F
    H -->|"Có"| I["Đóng gói ứng dụng + cache"]
    I --> J["Đo startup rồi triển khai"]
~~~

**Quan trọng:** Mỗi bước phải dùng **cùng artifact và cấu hình ứng dụng tương thích**. Không thay `-jar app.jar` bằng `-cp classes StartupProbe` ở giữa quy trình rồi kỳ vọng JVM vẫn dùng cache.

## 6. JDK 25 trở lên: quy trình tạo cache đã gọn hơn

**JEP 514 (JDK 25)** đưa ra `-XX:AOTCacheOutput=app.aot`. Chạy ứng dụng ở chế độ training với tùy chọn này có thể tự động kích hoạt **một JVM thứ hai để assembly** khi training hoàn tất, giúp người vận hành không phải tự chạy lệnh `create` riêng.

~~~shell
# JDK 25+ (một lệnh training và tự động assembly)
java -XX:AOTCacheOutput=app.aot -jar app.jar

# Lượt chạy production
java -XX:AOTCache=app.aot -jar app.jar
~~~

**Không sao chép `-XX:AOTCacheOutput` vào lệnh JDK 24.** Tùy chọn này là cải tiến được giới thiệu từ JDK 25. Quy trình record/create thủ công vẫn hữu ích khi cần kiểm soát và lưu trữ cấu hình trung gian.

| Khía cạnh | JDK 24 | JDK 25–27 |
|---|---|---|
| Tính năng gốc | JEP 483: AOT Class Loading & Linking | Tiếp tục có AOT cache |
| Tạo cache theo các bước | `AOTMode=record` → `AOTMode=create` | Vẫn có thể dùng record/create |
| Tạo cache một lệnh | **Chưa có** `AOTCacheOutput` theo JEP 514 | Có `-XX:AOTCacheOutput=...` |
| Dữ liệu tối ưu trong cache | Chủ yếu class và đối tượng liên quan | JEP 515 thêm **AOT method profiling** từ Java 25 |
| GC tương thích với object caching | Có giới hạn, đặc biệt đối với ZGC | **JEP 516 (JDK 26)** cải thiện object caching với mọi GC |
| Kiểm tra bắt buộc cache | `-XX:AOTMode=on` | Java 25/26: `on`; Java 27: nên dùng `required` |

**Điểm cần tránh:** Không mô tả JEP 483 như biên dịch ứng dụng thành native executable, và không khẳng định JDK 24 đã lưu trước các method profile của JEP 515. Đó là bước mở rộng **từ JDK 25**.

### Vì sao JDK 26 khác?

**JEP 516** chuyển cách lưu những đối tượng cache theo hướng không phụ thuộc định dạng của garbage collector cụ thể, hỗ trợ cả các collector độ trễ thấp như ZGC. Điều này ảnh hưởng tới **khả năng áp dụng tối ưu object caching và cách đánh giá hiệu năng**. Nhưng cache vẫn không trở thành một artifact dùng chung vô điều kiện giữa các JDK, kiến trúc CPU hay phiên bản ứng dụng.

Nếu chọn GC khác nhau giữa training và production, hãy kiểm tra release notes và tính tương thích của đúng JDK đang dùng. Tránh kết luận “đã có JEP 516 thì mọi tùy chọn GC/JVM đều tương thích với mọi AOT cache”.

## 7. Đo startup: baseline và ứng dụng có cache

### 7.1. Đo đúng hai cấu hình có thể so sánh

**Baseline (JVM mặc định, không có cache AOT riêng của ứng dụng):**

~~~shell
java -jar app.jar
~~~

**Biến thể AOT (cùng JAR/JDK):**

~~~shell
java -XX:AOTCache=app.aot -jar app.jar
~~~

Cả hai phải dùng **cùng bản `app.jar`**, cùng JVM, cùng input và điều kiện máy tương đương. Trước khi benchmark, xác minh cấu hình AOT **thực sự đã tải cache** (phần 8). Không đo khi đang có quá trình tạo cache cùng lúc.

**Không mặc định baseline là `-XX:AOTMode=off`.** Tùy chọn `off` tắt AOT cache của JVM nói chung, bao gồm một số tối ưu chia sẻ lớp mặc định; đó là một **cấu hình phụ khác**, không tương đương với việc chạy lệnh `java -jar app.jar` như người dùng bình thường.

### 7.2. Đo nhanh bằng công cụ hệ điều hành

Trên Linux dùng công cụ `/usr/bin/time` khi có:

~~~bash
/usr/bin/time -f "elapsed=%e sec" java -jar app.jar
/usr/bin/time -f "elapsed=%e sec" \
  java -XX:AOTCache=app.aot -jar app.jar
~~~

Trên macOS, phiên bản `time` có tùy chọn khác:

~~~bash
/usr/bin/time -p java -jar app.jar
/usr/bin/time -p java -XX:AOTCache=app.aot -jar app.jar
~~~

Trên Windows PowerShell:

~~~powershell
Measure-Command { & java -jar app.jar | Out-Null }
Measure-Command { & java -XX:AOTCache=app.aot -jar app.jar | Out-Null }
~~~

**Các lệnh trên chỉ là smoke measurement**, không đủ để kết luận hiệu năng. PowerShell bổ sung overhead của shell/pipeline, còn cache của hệ điều hành, hoạt động nền và cơ chế power management ảnh hưởng lớn khi chương trình chỉ chạy vài chục hoặc vài trăm mili giây.

### 7.3. Đo lặp lại bằng một harness

Nếu môi trường đã cài **hyperfine** (công cụ benchmark CLI bên ngoài JDK), có thể chạy:

~~~shell
hyperfine --warmup 5 --runs 30 --export-json aot-benchmark.json \
  'java -jar app.jar' \
  'java -XX:AOTCache=app.aot -jar app.jar'
~~~

Trong PowerShell, đặt toàn bộ lệnh trên một dòng:

~~~powershell
hyperfine --warmup 5 --runs 30 --export-json aot-benchmark.json 'java -jar app.jar' 'java -XX:AOTCache=app.aot -jar app.jar'
~~~

`hyperfine` **không đi kèm JDK**; nếu không có, dùng công cụ đo tiến trình của hệ điều hành và lặp ít nhất vài chục lần với cùng nguyên tắc đo. Trong bài này **không bắt buộc cài thêm phần mềm** để hiểu hoặc tạo AOT cache.

### 7.4. Cách trình bày kết quả

| Cấu hình | Số mẫu hợp lệ | Median (ms) | P95 (ms) | Ghi chú |
|---|---:|---:|---:|---|
| `java -jar app.jar` | Ghi sau khi đo | Ghi sau khi đo | Ghi sau khi đo | JVM mặc định, không cache ứng dụng riêng |
| `java -XX:AOTCache=app.aot -jar app.jar` | Ghi sau khi đo | Ghi sau khi đo | Ghi sau khi đo | Đã xác minh cache thực sự load |

Phần trăm cải thiện median:

~~~text
improvement(%) = 100 × (median_baseline - median_AOT) / median_baseline
~~~

Nếu số dương, cấu hình AOT nhanh hơn về median; nếu bằng 0, kết quả tương đương ở mức đo; nếu âm, **AOT chậm hơn** trong thí nghiệm đó. Không điền sẵn những con số tăng tốc chưa đo.

Đối với server, thêm hai cột hoặc bảng riêng cho **time-to-ready** và **time-to-first-successful-request**, và bảo đảm mỗi thử nghiệm có process khởi động mới, readiness check nhất quán, dữ liệu/port/test environment được cô lập.

### 7.5. Điều kiện giúp số đo đáng tin

- Đo **cùng JDK build, OS/CPU, số CPU được cấp, bộ nhớ, GC, JVM flags**.
- Đảm bảo cache có sẵn và đúng; kiểm tra hash JAR và cache tương ứng.
- Chạy warm-up của **harness** rồi đo các lượt **khởi động JVM mới**; không “warm up” bằng một JVM chạy liên tục nếu mục tiêu là cold-start.
- Phân biệt **cold page cache** của OS và **warm filesystem cache**; ghi rõ trạng thái đo.
- Hạn chế tác vụ nền, máy đang compile/build, biến động clock/thermal throttling.
- Không bật logging chi tiết `-Xlog:class+load` hoặc JFR sampling nặng trong **chính các lượt đo** nếu baseline không bật tương đương.
- Chạy kiểm tra đầu ra/exit code: một lượt process chết sớm vì lỗi **không phải** startup nhanh hợp lệ.
- So sánh median, P95, độ phân tán; không rút kết luận từ một lần chạy nhanh nhất.

## 8. Xác minh JVM thực sự sử dụng cache

**Chỉ thấy tệp `app.aot` tồn tại chưa đủ**. JVM có thể không dùng tệp đó do classpath/JAR đã thay đổi, Java khác phiên bản, kiến trúc khác hoặc JVM flags không tương thích.

### JDK 24: bật logging phù hợp

~~~shell
java -Xlog:cds -XX:AOTCache=app.aot -jar app.jar
~~~

Trên JDK 24, tài liệu `java` hướng dẫn dùng **`-Xlog:cds`** để biết vì sao AOT cache được chấp nhận hoặc bị từ chối. Có thể dùng logging class-loading khi cần điều tra chi tiết:

~~~shell
java -Xlog:class+load=info \
  -XX:AOTCache=app.aot -jar app.jar
~~~

Những lớp sử dụng lại từ archive thường có thông tin nguồn dạng **shared objects file**. Khối lượng log có thể lớn, nên chỉ dùng để chẩn đoán, không bật trong benchmark thông thường.

### JDK 25 trở lên: logging AOT

~~~shell
java -Xlog:aot -XX:AOTCache=app.aot -jar app.jar
~~~

Từ JDK 25, tài liệu `java` sử dụng tag `aot` cho chẩn đoán những điều kiện không tương thích. Hãy xem log về việc nạp archive/cache và những cảnh báo bỏ qua trước khi dùng kết quả benchmark.

### Chế độ fail-fast theo phiên bản

Trên **JDK 24**:

~~~shell
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
~~~

Trên **JDK 27**:

~~~shell
java -XX:AOTMode=required -XX:AOTCache=app.aot -jar app.jar
~~~

`required` trong JDK 27 là tên mới, rõ hơn của `on`; **không dùng `required` như một tùy chọn được bảo đảm tồn tại trên JDK 24**. Trong JDK 25–26 vẫn dùng `on` để kiểm tra nghiêm ngặt. Ở chế độ bắt buộc, nếu cache không load được, JVM **dừng với lỗi** thay vì âm thầm chạy tiếp.

Ở môi trường production, chế độ **`auto`** (mặc định khi chỉ cung cấp `-XX:AOTCache`) thường an toàn về tính sẵn sàng hơn: nếu cache không tương thích, JVM có thể **fallback** chạy mà không dùng cache. Nhưng **fallback âm thầm là rủi ro quan sát hiệu năng**; nên phát hiện qua log/metric trong CI và theo dõi khi phát hành.

## 9. Xây dựng quy trình tái tạo cache khi phát hành

Một quy trình chuẩn cần xác định **cache được tạo từ những đầu vào nào**, tạo lại ở thời điểm nào, cách kiểm tra tính đúng và cách phát hành cache gắn với đúng ứng dụng.

### 9.1. Các đầu vào cần gắn với một cache

| Nhóm | Thông tin cần ghi trong metadata của bản phát hành | Khi thay đổi |
|---|---|---|
| Ứng dụng | SHA-256 của `app.jar`, dependency JARs, thứ tự classpath hoặc đường dẫn `-jar` | **Tạo lại cache** |
| JVM | Vendor/distribution, `java --version`, mức release/update, kiến trúc HotSpot | **Tạo lại cache**, không tái sử dụng file từ JDK khác |
| Nền tảng | OS, CPU architecture, container image/base image liên quan | **Tạo lại cache** cho đích |
| JVM flags | Các tùy chọn GC, module-path, classpath, agents, `--add-modules`, thiết lập liên quan class loading | **Kiểm tra tương thích và thường cần tạo lại** |
| Training | Lệnh training, khối lượng/đường code đã chạy, thời gian và exit code | **Đánh giá lại** khi workload startup thay đổi |
| Đầu ra | Hash và kích thước `app.aot`, JDK phát hành, build ID, đường dẫn runtime | Giúp đối chiếu và truy xuất |

Mô hình một **cache key logic**:

~~~text
cache-key = hash(
    app-artifact-hash,
    dependency-artifact-hashes-in-order,
    jdk-vendor-and-exact-version,
    os-and-cpu-architecture,
    launch-command-and-compatible-jvm-flags,
    training-profile-revision
)
~~~

Đây là **thiết kế khóa của hệ thống CI**, không phải khóa do JDK tự tạo. Không khẳng định hai file `.aot` tạo từ cùng đầu vào luôn **giống nhau từng byte**; mục tiêu tái tạo là **artifact tương thích, đã kiểm thử, có thể truy nguyên đầu vào**.

### 9.2. Sơ đồ CI/CD khuyến nghị

~~~mermaid
flowchart TD
    A["Build JAR + lock dependencies"] --> B["Lấy JDK/container image<br/>đúng môi trường đích"]
    B --> C["Tạo AOT cache:<br/>record/create (24)<br/>hoặc AOTCacheOutput (25+)"]
    C --> D{"Cache có dung lượng<br/>và training thành công?"}
    D -->|"Không"| E["Fail pipeline<br/>giữ logs"]
    D -->|"Có"| F["Smoke test:<br/>AOTMode=on/required"]
    F --> G{"Output và cache load đúng?"}
    G -->|"Không"| E
    G -->|"Có"| H["Benchmark baseline/AOT"]
    H --> I["Đóng gói JAR + AOT + metadata"]
    I --> J["Publish cùng release ID"]
    J --> K["Deploy cùng JVM/OS/arch"]
    K --> L["Giám sát startup & fallback"]
~~~

**Tính tái tạo ở đây gồm cả validation:** một cache được tạo thành công nhưng không load được ở staging **không được đánh dấu là cache production hợp lệ**.

### 9.3. Các bước triển khai theo phiên bản

**Với JDK 24**, trong môi trường build đã có `app.jar`:

~~~shell
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconf -jar app.jar
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconf -XX:AOTCache=app.aot -jar app.jar
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
~~~

**Với JDK 25–26**, dùng đường gọn hơn:

~~~shell
java -XX:AOTCacheOutput=app.aot -jar app.jar
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
~~~

**Với JDK 27**, dùng đường tạo cache tương tự, nhưng xác minh bằng `required`:

~~~shell
java -XX:AOTCacheOutput=app.aot -jar app.jar
java -XX:AOTMode=required -XX:AOTCache=app.aot -jar app.jar
~~~

Sau khi smoke test đạt, đính kèm `app.aot` **cùng phiên bản `app.jar`** và metadata; đưa vào release/container image/artefact repository. Đừng để application mới vô tình dùng cache của release trước vì tên file vẫn là `app.aot`.

### 9.4. Cách phát hành an toàn và khôi phục

- Tạo cache trong khu vực build/staging **không ghi đè cache đang được production dùng**.
- Tạo metadata rõ ràng rồi kiểm tra hash/size và smoke test.
- Khi dùng một đường dẫn ổn định trên server, chỉ **chuyển đổi/swap sang file cache mới sau khi đã hoàn tất**; dùng chiến lược atomic rename hoặc versioned release directory trên cùng filesystem nếu phù hợp.
- Giữ cả JAR và cache của release trước cho **rollback đồng bộ**.
- Nếu cache hỏng/mất mà vận hành vẫn chấp nhận tăng thời gian startup, cấu hình `auto` cho phép ứng dụng tiếp tục chạy. Đặt cảnh báo để không bỏ qua hiệu năng đã suy giảm.
- Nếu cache là yêu cầu bắt buộc của một thử nghiệm/benchmark, dùng `on`/`required` để **fail-fast**; không dùng fail-fast một cách mù quáng nếu nó có thể gây downtime không cần thiết.
- Không tái sử dụng một `.aot` tạo trên kiến trúc CPU khác hoặc container/JDK khác chỉ vì tên file giống nhau.

### 9.5. Bảo mật và an toàn khi training

**Training thực sự chạy mã ứng dụng**. Vì thế:

- Chỉ dùng dữ liệu thử nghiệm hoặc bản sao phù hợp, tránh thực hiện thanh toán, gửi email thật, xóa dữ liệu hay chạy migration nguy hiểm.
- Cung cấp cấu hình và kết nối phù hợp môi trường huấn luyện, không cần sao chép bí mật production để cache hoạt động.
- Với server, chuẩn bị endpoint kết thúc quá trình training sạch sẽ, thời hạn tối đa và cơ chế kiểm soát lỗi.
- Giới hạn quyền truy cập tệp cache và log của quy trình build; không đăng tải vô tình những artifact/metadata có thể chứa thông tin môi trường.
- Đảm bảo thư viện/agent dùng trong training phù hợp với những gì được dùng trong production. Các agents instrument/chỉnh class động có thể khiến AOT linking/cache bị vô hiệu hóa hoặc không tương thích.

## 10. Chọn workload training có tính đại diện

Một cache chỉ được tối ưu cho những lớp đã xuất hiện hoặc được JDK xác định trong training. Vì vậy, quy trình cần **định nghĩa trước workload**.

Ví dụ với một HTTP service:

| Pha training | Tác vụ | Mục tiêu |
|---|---|---|
| Khởi động | Start service, load cấu hình, tạo server, đợi readiness | Bắt các lớp dùng trong startup |
| Warm request | Gửi một request đọc an toàn tới endpoint quan trọng | Nạp các lớp chỉ xuất hiện khi request đầu tiên đến |
| Các nhánh chính | Thử truy vấn đọc, serialize JSON, xác thực thử nghiệm | Thu thập lớp trên đường code điển hình |
| Kết thúc | Shutdown graceful, đợi process thoát | Bảo đảm tệp cấu hình/cache được ghi xong |

Không nhất thiết phải train mọi endpoint. **Tập đường code đại diện** quan trọng hơn việc chạy lâu mà chỉ lặp lại cùng một luồng xử lý. Khi hệ thống có plugin, dynamic class generation hoặc classpath biến đổi theo tenant, bạn cần đo xem tối ưu thực tế có giảm hay không; không cố ép các lớp bất định vào một cache chung.

**Đừng nhầm training với load test:** Tạo cache là để khám phá tập class và hiện vật có thể dùng lại. Benchmark throughput, GC và độ trễ dưới tải vẫn là một quy trình độc lập.

## 11. Kiểm tra tính tương thích: vì sao cache bị bỏ qua?

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| `app.aot` không được tạo | Training thất bại, chưa chạy assembly, thiếu quyền ghi | Kiểm tra exit code, log, tệp `app.aotconf` và lệnh `create`. |
| JVM chạy nhưng không dùng cache | `AOTMode=auto` fallback khi cache không tương thích | Dùng `-Xlog:cds` (24), `-Xlog:aot` (25+), thử fail-fast. |
| `AOTMode=required` không được nhận trên JDK 24 | Tên mới xuất hiện ở JDK 27 | Dùng `-XX:AOTMode=on` để kiểm tra trên JDK 24. |
| `Unrecognized VM option AOTCacheOutput` trên JDK 24 | Tùy chọn JEP 514 bắt đầu từ JDK 25 | Dùng record/create hai giai đoạn trong Java 24. |
| Startup không nhanh hơn dù cache load | Quá ít class, thời gian do I/O bên ngoài, page cache, ứng dụng quá nhỏ | Xem phân bố thời gian, tăng tính đại diện training, đo đúng ready-to-serve. |
| Cache chỉ hoạt động ở máy build | Khác OS/CPU/JDK, classpath, đường dẫn JAR, metadata hoặc JVM flags | Tái tạo cache trên môi trường tương đương đích; khóa version cụ thể. |
| Sau sửa JAR, cache không còn hợp lệ | Nội dung JAR hoặc timestamp/đường dẫn đã thay đổi | Tạo cache mới **sau bước đóng gói cuối cùng**; không thay JAR sau training. |
| Một số lớp vẫn load từ JAR | Những lớp không có trong training hoặc không phù hợp cache | Đối chiếu `-Xlog:class+load=info`, kiểm tra workload và hạn chế của API. |
| Bật JVMTI/agent làm cache không load | Instrumentation/biến đổi class có thể xung đột AOT linking | So sánh cấu hình training/production; kiểm tra JEP 483 và log cụ thể. |
| Chỉ số startup biến động lớn | Nhiễu OS, CPU scaling, warm filesystem cache, tác vụ nền | Dùng nhiều mẫu, kiểm soát môi trường và thống kê median/P95. |

**Lưu ý về classpath:** Các tài liệu CDS/AOT khuyến nghị dùng các JAR cụ thể, giữ thứ tự và trạng thái file ổn định. Classpath chứa thư mục class không rỗng hoặc wildcard `*` có thể làm các lớp không được đưa vào cache hoặc làm giảm tính tái lập. Với ứng dụng Spring Boot có executable JAR chứa nested JARs, nên dùng **hướng dẫn AOT cache theo cách đóng gói của framework** thay vì giả định mọi lệnh `-jar` đều cho kết quả giống JAR đơn giản trong bài.

## 12. Kịch bản kiểm thử chấp nhận trước khi phát hành

### 12.1. Kiểm thử chức năng

- Chạy **baseline** và **cached** cùng input, so sánh exit code, stdout và các tác dụng phụ được phép.
- Khi sản phẩm có server, chạy một smoke test gồm health check và request phản hồi đúng; kiểm tra output/log phù hợp.
- Đảm bảo không có chênh lệch chức năng khi áp dụng AOT linking với agent/module flags thực tế.

### 12.2. Kiểm thử cache có thực sự dùng được

- Trong CI, dùng `AOTMode=on` (JDK 24–26) hoặc `AOTMode=required` (JDK 27) để nhận lỗi thay vì fallback.
- Ghi log chẩn đoán `-Xlog:cds` hoặc `-Xlog:aot` trong riêng bước xác minh.
- Xác nhận version, hash, đường dẫn ứng dụng và JDK vẫn khớp metadata.

### 12.3. Kiểm thử hiệu năng

- Đo baseline và AOT theo **cùng một quy trình đo process/ready**.
- Ít nhất 5 lượt warm-up cho benchmark harness nếu phù hợp và khoảng 20–30 lượt đo thực.
- Lưu phân bố độ trễ, median, P95 cùng hardware/software metadata.
- So sánh kết quả giữa các JDK bằng **cache mới tạo cho từng JDK**, không dùng một `.aot` từ JDK 24 trên JDK 25 hoặc 27.
- Nếu sử dụng JDK 25+ với JEP 515, cân nhắc đo riêng **warm-up đến mục tiêu throughput**, không chỉ thời gian startup.

### 12.4. Kiểm thử tình huống lỗi

- Chạy tạm với đường cache **không tồn tại** và quan sát `auto` fallback; bảo đảm ứng dụng vẫn đúng, đồng thời phát cảnh báo.
- Thử chế độ fail-fast trong môi trường thử nghiệm để chứng minh pipeline phát hiện cache không dùng được.
- Kiểm tra rollback: phiên bản cũ phải sử dụng **cặp JAR/cache cũ** trên JDK tương thích, không lấy cache mới để ghép với JAR cũ.
- Kiểm tra giới hạn bộ nhớ, kích thước cache, thời gian tạo cache và khả năng hết dung lượng đĩa.

**Tiêu chí chấp nhận:** cache đúng application/JDK/OS/architecture, thử fail-fast thành công, output nghiệp vụ không đổi, phép đo ghi rõ phương pháp và có cải thiện đủ lớn để bù chi phí vận hành cache. **Không bắt buộc chấp nhận AOT nếu benchmark không thể hiện lợi ích thực tế.**

## 13. Bài tập tự luyện

1. **Ba giai đoạn:** Viết lại ba lệnh record/create/production cho `app.jar` trên JDK 24, và giải thích tệp `app.aotconf` khác `app.aot` thế nào.
2. **Đo đúng:** Giải thích vì sao `System.nanoTime()` đầu `main` không đo được toàn bộ JVM startup; nêu một phép đo phù hợp hơn với CLI và một phép đo cho HTTP service.
3. **Baseline công bằng:** So sánh `java -jar app.jar` với `java -XX:AOTMode=off -jar app.jar`. Vì sao hai cấu hình này không nhất thiết cùng điều kiện tối ưu JVM?
4. **Kết quả sai:** Nếu lệnh có cache thoát ngay do lỗi nhưng `hyperfine` báo rất nhanh, phải làm gì trước khi dùng số đo?
5. **Khởi tạo server:** Một request đầu tiên làm tải thêm hàng trăm class. Hãy mô tả workload training đại diện và thời điểm tắt server để tạo cache.
6. **Tạo khóa cache:** Xây dựng một cache key chứa hash JAR, version JDK, kiến trúc CPU, OS và cấu hình JVM; liệt kê các sự kiện buộc phải tạo lại cache.
7. **Kiểm tra fallback:** Giả lập cache không dùng được và so sánh chế độ `auto` với `on`/`required`. Trường hợp nào phù hợp CI, trường hợp nào phù hợp production?
8. **Chuyển từ JDK 24 sang 25:** Thay hai bước record/create bằng `-XX:AOTCacheOutput`. Giải thích vì sao vẫn phải đo lại startup và warm-up.
9. **JDK 26:** Nêu đóng góp của JEP 516 với GC và vì sao nó không biến cache thành artifact dùng chung trên mọi JDK/CPU.
10. **Dùng framework:** Một ứng dụng đóng gói nhiều nested JARs và được instrument bởi javaagent. Liệt kê những kiểm tra cần làm trước khi kết luận cache không có tác dụng.

**Bạn hoàn thành bài khi** có thể tự tạo AOT cache bằng đúng JDK, xác minh cache được JVM nạp, đo startup bằng phương pháp lặp lại được và giải thích rõ khi nào phải tạo lại cache trong quy trình phát hành.

## 14. Tài liệu tham khảo chính thức và thực hành

1. OpenJDK, [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — tính năng được đưa vào JDK 24 và các giới hạn tương thích của việc chuẩn bị lớp trước.
2. Oracle, [`java` Command — JDK 24, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache) — các tùy chọn `AOTMode=record/create/auto/on`, `AOTConfiguration`, `AOTCache`, `-Xlog:cds`.
3. Oracle, [`java` Command — JDK 25, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache) — `-XX:AOTCacheOutput`, `-Xlog:aot` và quy trình training/assembly gọn hơn.
4. Oracle, [`java` Command — JDK 27, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache) — `AOTMode=required` và các quy tắc compatibility/fallback hiện hành.
5. OpenJDK, [JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — cải tiến dòng lệnh từ JDK 25.
6. OpenJDK, [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — cải thiện thời gian warm-up từ JDK 25.
7. OpenJDK, [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — cải tiến tương thích garbage collector từ JDK 26.
8. Oracle, [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — thay đổi `-XX:AOTMode=required` so với `on`.
9. Spring Framework, [JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html) — yêu cầu classpath/JAR ổn định, logging và tính tương thích thực tế khi triển khai framework.

> **Tóm tắt kỹ thuật:** **JDK 24:** `record → create → production`. **JDK 25+:** có thể dùng `AOTCacheOutput → production`. **Mọi phiên bản:** kiểm tra việc cache thực sự được dùng, đo bằng các lần khởi động JVM mới và tái tạo cache khi ứng dụng, JDK hoặc môi trường triển khai thay đổi. Quy trình đáng tin cậy quan trọng hơn một con số tăng tốc quảng cáo.
