# Tổ chức mã nguồn, tài nguyên, dữ liệu mẫu và lệnh chạy

> **Chương:** Môi trường thực hành — module **JAVA_VERSION_JAVA23**. Bài học thiết lập một dự án Java có cấu trúc rõ ràng: tách mã nguồn, tài nguyên, dữ liệu kiểm thử, kết quả biên dịch và tệp JAR. Trọng tâm là các công cụ Java 23 và những quy ước vẫn dùng tốt trên các JDK mới, đặc biệt `javac --release`, classpath, Javadoc Markdown và quy trình chạy/đóng gói.

**Tính cập nhật (29/11/2026):** Những API/công cụ được thực hành đã **ổn định và vẫn áp dụng trên JDK 23–27**; Javadoc Markdown kiểu `///` được chuẩn hóa từ Java 23 (JEP 467). Bài không sử dụng các tính năng preview hoặc API đã legacy. Khi xây ứng dụng mới, ưu tiên JDK được vendor hỗ trợ; đặt `--release 23` **chỉ khi thực sự cần giữ mức ngôn ngữ và API Java 23**. Không dùng JDK 23 đã hết chu kỳ cập nhật công khai như một lựa chọn production mặc định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Java source, compiled classes, main resources, test sources, test fixtures và build artifacts.
2. Tạo dự án theo quy ước `src/main/java`, `src/main/resources`, `src/test/java`, `src/test/resources`.
3. Tổ chức Java package tương ứng đường dẫn file và chạy class bằng tên đầy đủ.
4. Biên dịch bằng `javac --release 23 -d ...` và kiểm tra class-file version.
5. Chạy ứng dụng bằng `java -cp ...` trên Linux/macOS và Windows với dấu phân tách classpath đúng.
6. Đọc UTF-8 CSV trong classpath và JAR bằng `Class.getResourceAsStream`.
7. Xây dựng dữ liệu mẫu, kiểm tra schema và thông báo lỗi khi thiếu tài nguyên.
8. Viết smoke test không phụ thuộc thư viện ngoài, dùng fixture khác dữ liệu sản phẩm.
9. Đóng gói executable JAR có main class và resource cần thiết, không đóng test fixtures.
10. Sinh Javadoc Markdown bằng `javadoc` JDK 23+.
11. Phân biệt chạy trực tiếp một file source với việc build một dự án nhiều file.
12. Thiết kế CI, xác minh runtime tối thiểu và xử lý lỗi classpath, encoding, JDK version.

**Điều kiện:** JDK 23 hoặc mới hơn, có `java`, `javac`, `jar` và `javadoc`; shell Bash hoặc PowerShell. Ví dụ dùng API đã final trên Java 23, không yêu cầu `--enable-preview` hoặc dependencies bên thứ ba.

## 2. Source, resource và dữ liệu ngoài JAR khác nhau như thế nào?

| Thành phần | Đường dẫn ví dụ | Ý nghĩa |
|---|---|---|
| Production source | `src/main/java/lab/Main.java` | Mã Java thực, biên dịch thành `.class` |
| Main resource | `src/main/resources/data/orders.csv` | Được thêm vào classpath/JAR để chương trình đọc |
| Test source | `src/test/java/lab/SmokeTest.java` | Code kiểm thử, không phát hành cùng sản phẩm |
| Test resource | `src/test/resources/data/orders-small.csv` | Fixture chỉ dùng ở CI/test |
| Build output | `build/classes/main`, `build/classes/test` | Tệp có thể sinh lại, không commit |
| Executable JAR | `build/java23-lab.jar` | Artifact có manifest, code và main resources |
| External input | File upload, dữ liệu từ mount hoặc database | Có vòng đời và quyền truy cập ngoài JAR |

Một lỗi điển hình là `new File("src/main/resources/data/orders.csv")` chạy được ở IDE nhưng không chạy được khi phát hành JAR: working directory có thể khác và source tree không còn. Với dữ liệu đóng trong JAR, dùng **resource stream**, không dùng filesystem path giả định.

~~~mermaid
flowchart TD
    A["src/main/java"] --> B["javac --release 23 -d"]
    B --> C["build/classes/main"]
    R["src/main/resources"] --> D["Classpath / JAR"]
    C --> D
    D --> E["java -cp hoặc java -jar"]
    T["src/test/java"] --> U["build/classes/test"]
    V["src/test/resources"] --> W["Test classpath"]
    U --> W
    C --> W
    W --> X["lab.SmokeTest"]
~~~

## 3. Cây thư mục thực hành

~~~text
java23-lab/
├── README.md
├── .gitignore
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── lab/
│   │   │       └── Main.java
│   │   └── resources/
│   │       └── data/
│   │           └── orders.csv
│   └── test/
│       ├── java/
│       │   └── lab/
│       │       └── SmokeTest.java
│       └── resources/
│           └── data/
│               └── orders-small.csv
└── build/                     # Kết quả sinh khi build
    ├── classes/
    │   ├── main/
    │   └── test/
    ├── docs/
    └── java23-lab.jar
~~~

Đây là quy ước phổ biến của Maven/Gradle, nhưng vẫn phù hợp nếu học bằng `javac` thuần. File `src/main/java/lab/Main.java` có dòng `package lab;`; kết quả là `build/classes/main/lab/Main.class` và khi chạy gọi tên **`lab.Main`**.

**Không gộp test fixtures với main resources.** Dữ liệu test chỉ cần trong test runtime classpath, trong khi sản phẩm chỉ cần những resource thật sự được đóng gói. Thư mục `build` nên có thể xóa và tạo lại.

### Lưu ý về package

Trong dự án thật, có thể tách thành `lab.model`, `lab.service`, `lab.io` khi cần. Không tạo nhiều lớp/package rỗng chỉ để có cấu trúc đẹp. Package name ảnh hưởng cách Java tìm class; resource lookup có quy tắc riêng, giải thích ở mục 6.

## 4. Đề bài end-to-end: đọc đơn hàng từ CSV

Tạo một chương trình in số lượng đơn hàng và tổng giá trị những đơn có trạng thái `PAID`. Dữ liệu là giả lập; sử dụng `BigDecimal` để cộng số thập phân chính xác.

| ID | Amount | Status |
|---|---:|---|
| O-1001 | 125.50 | PAID |
| O-1002 | 20.00 | PENDING |
| O-1003 | 49.25 | PAID |
| O-1004 | 231.00 | PAID |

Kết quả mong đợi:

~~~text
records=4
paid=3
paid_total=405.75
~~~

Cấu trúc luồng dữ liệu:

~~~mermaid
flowchart LR
    A["orders.csv"] --> B["getResourceAsStream"]
    B --> C["UTF-8 BufferedReader"]
    C --> D["Schema validation"]
    D --> E["Order record"]
    E --> F["Filter PAID"]
    F --> G["BigDecimal total"]
~~~

**Giới hạn có chủ đích:** CSV ở đây có ba cột đơn giản và không có quoted fields chứa dấu phẩy. Parser dùng `split(",", -1)` để tập trung vào môi trường Java. Với CSV phức tạp, cần thư viện parser phù hợp và test quoting/escaping/newlines.

## 5. Main resource: src/main/resources/data/orders.csv

Tạo file UTF-8 không BOM:

~~~csv
order_id,amount,status
O-1001,125.50,PAID
O-1002,20.00,PENDING
O-1003,49.25,PAID
O-1004,231.00,PAID
~~~

Hợp đồng:

- Header phải đúng `order_id,amount,status`.
- `order_id` không được rỗng.
- `amount` parse thành `BigDecimal`, không âm và dùng dấu thập phân `.`.
- `status` là `PAID` hoặc `PENDING`.
- Dòng rỗng được bỏ qua; sai số cột hoặc sai dữ liệu gây `IOException` có số dòng.
- Tệp được lưu UTF-8; không dựa vào encoding mặc định của hệ điều hành.
- Không commit dữ liệu nhạy cảm hoặc secrets vào resources vì người nhận JAR có thể trích xuất chúng.

## 6. Mã đầy đủ: src/main/java/lab/Main.java

~~~java
package lab;

import java.io.BufferedReader;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/// Ứng dụng thực hành **Java 23**.
///
/// - Đọc CSV từ *classpath*.
/// - Kiểm tra schema.
/// - Tính tổng bằng BigDecimal.
public final class Main {

    private Main() {
    }

    enum Status {
        PAID, PENDING
    }

    record Order(String id, BigDecimal amount, Status status) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(status, "status");
            if (id.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid order id or amount");
            }
        }
    }

    /// Đọc resource UTF-8 từ gốc classpath.
    ///
    /// @param resource tên tài nguyên bắt đầu bằng dấu gạch chéo
    /// @return các đơn hàng đã được kiểm tra
    /// @throws IOException nếu thiếu resource hoặc dữ liệu sai
    static List<Order> readOrders(String resource) throws IOException {
        if (resource == null || !resource.startsWith("/")) {
            throw new IllegalArgumentException(
                    "Resource must start with /");
        }

        InputStream input = Main.class.getResourceAsStream(resource);
        if (input == null) {
            throw new FileNotFoundException(
                    "Missing classpath resource: " + resource);
        }

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {

            if (!"order_id,amount,status".equals(reader.readLine())) {
                throw new IOException(
                        "Unexpected CSV header in " + resource);
            }

            List<Order> orders = new ArrayList<>();
            String line;
            int lineNumber = 1;

            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue;
                }

                String[] cells = line.split(",", -1);
                if (cells.length != 3) {
                    throw new IOException(
                            "Expected three columns at line " + lineNumber);
                }

                try {
                    orders.add(new Order(
                            cells[0].strip(),
                            new BigDecimal(cells[1].strip()),
                            Status.valueOf(cells[2].strip())));
                } catch (IllegalArgumentException ex) {
                    throw new IOException(
                            "Invalid CSV data at line " + lineNumber, ex);
                }
            }

            return List.copyOf(orders);
        }
    }

    static BigDecimal paidTotal(List<Order> orders) {
        return orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .map(Order::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) throws IOException {
        List<Order> orders = readOrders("/data/orders.csv");
        long paid = orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .count();

        System.out.println("records=" + orders.size());
        System.out.println("paid=" + paid);
        System.out.println("paid_total="
                + paidTotal(orders).toPlainString());
    }
}
~~~

### Những điểm cần hiểu

1. `package lab` quyết định tên class `lab.Main` và thư mục `lab/` trong output.
2. `record` đã chuẩn từ Java 16, `BigDecimal` và `try-with-resources` là API ổn định.
3. `Class.getResourceAsStream("/data/orders.csv")` tìm từ classpath root, không từ working directory.
4. API trả `null` nếu thiếu resource; code chuyển thành `FileNotFoundException` dễ chẩn đoán.
5. `StandardCharsets.UTF_8` chỉ định mã hóa file CSV; `javac -encoding UTF-8` chỉ định encoding source Java.
6. Reader được đóng bởi try-with-resources dù parsing gặp ngoại lệ.
7. `List.copyOf` trả danh sách không thay đổi để tránh làm hỏng dữ liệu sau parse.
8. `///` là cú pháp Javadoc Markdown **đã chuẩn hóa từ Java 23** (JEP 467).
9. Không có tính năng preview trong ví dụ, vì vậy không cần `--enable-preview`.

**Không xem parser này là hệ thống thanh toán.** Dữ liệu production cần thêm kiểm tra uniqueness, decimal scale/rounding, số lượng dòng tối đa, kiểm tra tiền tệ và chính sách dữ liệu sai.

## 7. Tên resource và đường dẫn filesystem không giống nhau

~~~text
Trong repository:
src/main/resources/data/orders.csv

Tên trên classpath:
data/orders.csv

Khi đọc qua Class:
Main.class.getResourceAsStream("/data/orders.csv")
~~~

| Cách truy cập | Ý nghĩa |
|---|---|
| `Main.class.getResourceAsStream("/data/orders.csv")` | Tìm từ classpath root |
| `Main.class.getResourceAsStream("data/orders.csv")` | Tìm tương đối theo package: `lab/data/orders.csv` |
| `new File("src/main/resources/data/orders.csv")` | Đọc đường dẫn tương đối **working directory**, không an toàn khi đóng JAR |
| `Files.newBufferedReader(Path, UTF_8)` | Đọc file bên ngoài JAR |

Khi resource nằm trong JAR, URL của nó có thể bắt đầu bằng `jar:`. Không giả định `Path.of(url.toURI())` sẽ biến nó thành một file OS bình thường. **Đọc bằng InputStream** nếu đó là bundled resource.

Trong **named module**, resource lookup chịu thêm quy tắc đóng gói module/encapsulation. Ví dụ này cố ý dùng **classpath (unnamed module)** để tập trung vào môi trường đầu tiên.

## 8. Dữ liệu kiểm thử: src/test/resources/data/orders-small.csv

Tạo file:

~~~csv
order_id,amount,status
T-001,10.00,PAID
T-002,2.50,PENDING
~~~

Kết quả kỳ vọng: **2 bản ghi**, trong đó **1 PAID**, tổng PAID là **10.00**. Dữ liệu test khác resource sản phẩm để dễ phát hiện test classpath bị cấu hình sai.

Không copy dữ liệu người dùng thật hoặc thông tin nhạy cảm vào fixture. Với hệ thống thật, bổ sung các fixture cho header sai, amount âm, status sai, BOM, Unicode và file quá lớn.

## 9. Mã test: src/test/java/lab/SmokeTest.java

Đây là test độc lập dùng `main` và `AssertionError`, không cần JUnit:

~~~java
package lab;

import java.io.FileNotFoundException;
import java.io.IOException;
import java.math.BigDecimal;
import java.util.List;

public final class SmokeTest {
    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws IOException {
        List<Main.Order> orders =
                Main.readOrders("/data/orders-small.csv");

        check(orders.size() == 2, "Expected two orders");
        check(orders.getFirst().id().equals("T-001"),
                "Unexpected first test order");
        check(Main.paidTotal(orders)
                        .compareTo(new BigDecimal("10.00")) == 0,
                "Expected paid total 10.00");

        try {
            Main.readOrders("/data/missing.csv");
            throw new AssertionError(
                    "Missing resource must fail");
        } catch (FileNotFoundException expected) {
            check(expected.getMessage()
                            .contains("Missing classpath resource"),
                    "Missing-resource message not useful");
        }

        System.out.println("SMOKE TEST PASSED");
    }
}
~~~

Kết quả:

~~~text
SMOKE TEST PASSED
~~~

`Main.readOrders`, `Main.paidTotal` và `Main.Order` là package-private; test cùng `package lab` nên gọi được. Khi dự án mở rộng, có thể tách parser vào một service class và sử dụng testing framework.

**Không dùng `assert` làm kiểm tra duy nhất** nếu không chắc bật JVM `-ea`. Từ khóa `assert` bị tắt mặc định; `throw new AssertionError` như ví dụ trên luôn thực hiện kiểm tra.

## 10. Lệnh build và chạy trên Bash/Linux/macOS

Từ thư mục `java23-lab/`:

~~~bash
java --version
javac --version
javac --help

mkdir -p build/classes/main build/classes/test
~~~

### Biên dịch production source

~~~bash
javac --release 23 -encoding UTF-8 \
  -d build/classes/main \
  src/main/java/lab/Main.java
~~~

`javac -d` tạo class files theo package nhưng **không tự copy CSV** từ `src/main/resources`. Vì vậy lúc chạy phải thêm resource root vào classpath.

### Chạy ứng dụng

~~~bash
java -cp "build/classes/main:src/main/resources" lab.Main
~~~

Kỳ vọng:

~~~text
records=4
paid=3
paid_total=405.75
~~~

Dấu `:` dùng để phân tách classpath entries trên Linux/macOS.

### Biên dịch và chạy smoke test

~~~bash
javac --release 23 -encoding UTF-8 \
  -cp "build/classes/main:src/main/resources" \
  -d build/classes/test \
  src/test/java/lab/SmokeTest.java

java -cp "build/classes/test:build/classes/main:src/test/resources:src/main/resources" \
  lab.SmokeTest
~~~

`src/test/resources` chỉ có trong test runtime classpath. Mỗi `Stream`, resource reader và file handler của chương trình có vòng đời riêng; không copy fixture vào main JAR.

## 11. Lệnh tương ứng trên Windows PowerShell

Trên Windows, classpath entries dùng dấu **`;`**, không dùng `:`.

~~~powershell
java --version
javac --version

New-Item -ItemType Directory -Force -Path "build/classes/main","build/classes/test" | Out-Null

javac --release 23 -encoding UTF-8 -d build/classes/main src/main/java/lab/Main.java
if ($LASTEXITCODE -ne 0) { throw "Main compile failed" }

java -cp "build/classes/main;src/main/resources" lab.Main
if ($LASTEXITCODE -ne 0) { throw "Main execution failed" }

javac --release 23 -encoding UTF-8 -cp "build/classes/main;src/main/resources" -d build/classes/test src/test/java/lab/SmokeTest.java
if ($LASTEXITCODE -ne 0) { throw "Test compile failed" }

java -cp "build/classes/test;build/classes/main;src/test/resources;src/main/resources" lab.SmokeTest
if ($LASTEXITCODE -ne 0) { throw "Smoke test failed" }
~~~

Các lệnh viết một dòng để tránh lỗi cú pháp nối dòng của PowerShell. Phần `$LASTEXITCODE` kiểm tra exit status của công cụ Java bên ngoài shell; khi mã test ném `AssertionError`, lệnh sẽ trả nonzero để CI dừng.

## 12. Đóng gói executable JAR có tài nguyên

Khi chạy từ compiled class, ví dụ sử dụng `src/main/resources` trực tiếp trên classpath. Nhưng khi phát hành, ta cần một artifact chứa **cả bytecode lẫn dữ liệu mặc định** để không phụ thuộc source tree.

### 12.1. Tạo JAR

Trên Bash:

~~~bash
jar --create --file build/java23-lab.jar --main-class lab.Main \
  -C build/classes/main . \
  -C src/main/resources .
~~~

Trên PowerShell (một dòng):

~~~powershell
jar --create --file build/java23-lab.jar --main-class lab.Main -C build/classes/main . -C src/main/resources .
~~~

Các tùy chọn:

| Thành phần | Vai trò |
|---|---|
| `--create` | Tạo JAR mới |
| `--file build/java23-lab.jar` | Chọn đường dẫn output |
| `--main-class lab.Main` | Tạo manifest với entry point |
| `-C build/classes/main .` | Đưa toàn bộ compiled main classes vào JAR |
| `-C src/main/resources .` | Đưa resources vào **gốc** archive |
| Không có test path | Không đóng test classes/fixtures vào production JAR |

**Không đóng mỗi `Main.class`:** `Main.java` có nested record và enum, nên compiler còn tạo `Main$Order.class` và `Main$Status.class`. Đóng cả thư mục build/classes/main sẽ giữ đủ dependencies nội bộ.

### 12.2. Kiểm chứng archive

~~~shell
jar --list --file build/java23-lab.jar
~~~

Các entry cần xuất hiện (thứ tự không nhất thiết giống):

~~~text
META-INF/
META-INF/MANIFEST.MF
lab/
lab/Main.class
lab/Main$Order.class
lab/Main$Status.class
data/
data/orders.csv
~~~

**Không** mong đợi `data/orders-small.csv` hoặc `lab/SmokeTest.class` có trong production JAR. Nếu có, quy trình build đã đưa test input vào artifact sai phạm vi.

### 12.3. Chạy sản phẩm

~~~shell
java -jar build/java23-lab.jar
~~~

Kết quả kỳ vọng:

~~~text
records=4
paid=3
paid_total=405.75
~~~

Giờ chương trình đọc `data/orders.csv` **bên trong JAR** bằng `getResourceAsStream`. Không cần giữ `src/main/resources` khi copy JAR sang môi trường triển khai.

### 12.4. Khác biệt giữa -jar và -cp

| Lệnh | Ý nghĩa |
|---|---|
| `java -cp "build/classes/main:src/main/resources" lab.Main` | Đọc classes/resources từ hai directories, trên Linux/macOS |
| `java -cp "build/classes/main;src/main/resources" lab.Main` | Tương đương trên Windows |
| `java -jar build/java23-lab.jar` | Launcher tìm entry point trong manifest JAR |
| `java lab.Main` | Chỉ chạy được nếu default classpath tình cờ chứa `lab/Main.class` |

Khi dùng `-jar`, launcher dùng JAR đã chỉ định làm nguồn user classes; không giả định `java -cp helper.jar -jar app.jar` tự thêm dependency ngoài vào classpath của ứng dụng. Nếu dự án có thư viện ngoài, hãy dùng cơ chế distribution/manifest/build packaging phù hợp và kiểm thử JAR **thật**.

## 13. Chạy từ working directory khác

Một lợi ích của bundled resource là **classpath lookup không phụ thuộc thư mục hiện tại**.

Ví dụ thao tác từ thư mục khác (đường dẫn chỉ để minh họa):

~~~text
java -jar /home/developer/java23-lab/build/java23-lab.jar
~~~

Chương trình vẫn đọc được `/data/orders.csv` trong archive. Nhưng file mà ứng dụng tự mở bằng `Path.of("orders.csv")` vẫn phụ thuộc working directory; không được đánh đồng hai kiểu truy cập.

### Xử lý resource trùng tên

Nếu hai classpath entries cùng chứa `data/orders.csv`, việc lookup có thể lấy phiên bản nằm **trước** trong thứ tự tìm kiếm. Giảm nguy cơ:

- Dùng namespace tách biệt như `data/orders.csv` và `fixtures/orders-small.csv`.
- Không đưa `src/test/resources` vào production classpath.
- Kiểm tra nội dung JAR bằng `jar --list`.
- Khi chẩn đoán, có thể dùng `Main.class.getResource("/data/orders.csv")` để xác nhận URL đang trỏ tới đâu, nhưng không đưa URL/tên file nhạy cảm vào log công khai.

### Không thể ghi ngược vào tài nguyên trong JAR

JAR resource nên được coi là **read-only input** tại runtime. Nếu nghiệp vụ cần ghi, cập nhật hoặc lưu trạng thái, dùng directory ngoài JAR, database hoặc object storage. Đừng lấy `src/main/resources` làm thư mục mutable để ghi khi deploy.

## 14. Đọc external file bằng Files, không bằng classpath

Nếu file CSV đến từ người vận hành hoặc được mount vào container, nó **không phải bundled resource**.

Ví dụ một đoạn mã đặt trong method nhận `String fileName`:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of(fileName).toAbsolutePath().normalize();

try (BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String header = reader.readLine();
    System.out.println("Header=" + header);
}
~~~

Đoạn mã này **không biên dịch độc lập** khi đặt ngoài class/method; mục đích là minh họa cách đọc external input.

| Dữ liệu | Dùng API | Đặc điểm |
|---|---|---|
| Resource trong JAR | `Class.getResourceAsStream` | Đóng cùng ứng dụng, classpath name |
| File trên OS | `Files.newBufferedReader(Path, UTF_8)` | Quyền OS, absolute/relative path |
| Dữ liệu upload của user | Storage API có validation | Không được tin file name/contents |
| Database/queue | Client/API chuyên dụng | Có connection, transaction và timeout |

**Lưu ý bảo mật:** `Path.normalize()` không tự chặn symlink hoặc traversal ra ngoài thư mục cho phép. Với input không tin cậy cần giới hạn root path, xác thực quyền, đặt quotas và kiểm tra kiểu dữ liệu. Không đưa secrets, private keys, tokens hay thông tin cá nhân thật vào `src/main/resources` hoặc fixtures.

## 15. Source-file mode: hữu ích nhưng không thay thế project build

JDK cho phép chạy một file nguồn nhỏ trực tiếp. Tạo file `Hello.java`:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println(
                "Java feature=" + Runtime.version().feature());
    }
}
~~~

Chạy:

~~~shell
java Hello.java
~~~

Đây là cách thử nhanh được hỗ trợ, không cần tự gọi `javac` trước. Tuy nhiên:

- Cần phân biệt **source-file launch** với chạy compiled class `java lab.Main`.
- Không suy ra source-file mode tự đóng gói resources/test fixtures hoặc xuất JAR.
- Khi nhiều package, dependencies và annotation processors, quy trình build cần điều phối rõ.
- Không mặc định `java src/main/java/lab/Main.java` tự thấy `src/main/resources` khi classpath chưa có root tài nguyên.
- Các cải tiến mới của source-file mode ở JDK sau Java 23 không nên được áp vào giả định khi chạy JDK 23.

**Quy tắc:** `java Hello.java` phù hợp một ví dụ nhỏ; `javac -d` + `java -cp` + `jar` phù hợp bài tổ chức source/resources/test và artifact.

## 16. Javadoc Markdown: tính năng ổn định từ Java 23

**JEP 467** đưa cú pháp bình luận tài liệu ba dấu gạch chéo vào công cụ Javadoc:

~~~java
/// Chuẩn hóa chuỗi theo **quy tắc đơn giản**.
///
/// - Xóa khoảng trắng ở đầu.
/// - Xóa khoảng trắng ở cuối.
///
/// @param value chuỗi cần chuẩn hóa
/// @return chuỗi sau chuẩn hóa
public static String normalize(String value) {
    return value.strip();
}
~~~

Đây là một method minh họa cần đặt trong class, không phải tệp chạy độc lập.

Trong `Main.java`, các comment `///` được viết trước class và method. Dùng **JDK 23 trở lên** để render:

~~~bash
javadoc -encoding UTF-8 -d build/docs -sourcepath src/main/java lab
~~~

PowerShell dùng cùng lệnh một dòng:

~~~powershell
javadoc -encoding UTF-8 -d build/docs -sourcepath src/main/java lab
~~~

Kết quả là HTML trong `build/docs`, **không phải classpath resource**. Javadoc Markdown hỗ trợ CommonMark trong documentation comments; đây không phải tính năng preview và không yêu cầu `--enable-preview`.

### Javadoc output không phải runtime resource

| Loại | Ví dụ | Vai trò |
|---|---|---|
| Javadoc Markdown | `///` trong source | API docs |
| README | `README.md` | Hướng dẫn dùng/build |
| Generated docs | `build/docs` | HTML để xem/công bố |
| Bundle resource | `src/main/resources/data/orders.csv` | File được app đọc khi chạy |
| Test fixture | `src/test/resources/data/orders-small.csv` | Input cho test |

Nếu dùng file `package-info.java` hoặc `doc-files/*.md` để mở rộng tài liệu package, phải theo quy tắc của Javadoc tool, không trộn nhầm vào runtime resources.

### --release khác version của javadoc

`javac --release 23` giới hạn cú pháp/classfile/API Java 23 khi biên dịch. Nó **không tự thay thế** phiên bản `javadoc` dùng để render. Nếu một build chạy compiler JDK 25 và doclet cũ, kết quả tài liệu có thể khác kỳ vọng; hãy kiểm tra cả `javac --version` và `javadoc --version`.

## 17. Maven và Gradle: tự động hóa khi dự án mở rộng

Các build tools thường sử dụng cấu trúc `src/main/java`, `src/main/resources`, `src/test/java`, `src/test/resources` tương tự ví dụ.

| Công việc | Làm bằng JDK thuần | Maven/Gradle |
|---|---|---|
| Biên dịch | `javac --release -d` | Compiler plugin/task |
| Sao chép resources | Thêm root vào classpath/JAR | Process resources |
| Test | Tạo test classpath thủ công | Test framework/tasks |
| Đóng gói JAR | `jar --create` | Packaging task/plugin |
| Javadoc | `javadoc -d` | Documentation task |
| Dependencies | Tự khai báo classpath JARs | Dependency management |

### Maven

Một fragment trong `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Theo Maven Standard Directory Layout, resources được build lifecycle xử lý theo convention. Nhưng `mvn package` **không tự bảo đảm** JAR chứa tất cả transitive dependencies hoặc đã có manifest `Main-Class` để chạy bằng `java -jar`. Phải thiết lập packaging thích hợp rồi thử artifact thực tế.

### Gradle Kotlin DSL

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.encoding = "UTF-8"
}
~~~

Ở đây **compiler toolchain JDK 25** biên dịch cho **Java 23**. `options.release` chọn language/API/class target, không quyết định JDK mà test/prod dùng để chạy. Nếu ứng dụng mới chỉ hỗ trợ JDK 25 LTS, có thể đặt target 25. Không giữ release 23 chỉ vì tên môn học.

## 18. Tái lập môi trường: README và .gitignore

README nên nêu:

1. JDK tối thiểu, JDK compiler và cách kiểm tra versions.
2. Cây thư mục source/resources/test và entry point `lab.Main`.
3. Lệnh Bash/PowerShell để compile, main run, smoke test, JAR package.
4. Kết quả kỳ vọng: `records=4`, `paid_total=405.75`, `SMOKE TEST PASSED`.
5. Giới hạn parser CSV và cách đặt resource paths.
6. Quy tắc không đưa secrets/production data vào JAR.
7. Cách kiểm tra archive entries, Javadoc và runtime version.
8. Lưu ý Java 23 Javadoc Markdown là **final**, không bật preview.

Gợi ý `.gitignore`:

~~~gitignore
/build/
/target/
/.gradle/
*.class
*.log
.DS_Store
~~~

**Không ignore `src/main/resources` hoặc `src/test/resources`**: chúng chứa inputs cần version-control để mọi máy và CI có cùng dữ liệu thử nghiệm. Tránh xóa nhầm source khi dọn build output: xác minh working directory và phạm vi xóa, hoặc dùng task `clean` của build tool.

## 19. Ma trận kiểm tra tương thích Java 23–27

~~~shell
java --version
javac --version
javac --help
javap -verbose build/classes/main/lab/Main.class
~~~

Khi biên dịch bằng `--release 23`, metadata của `Main.class` phải có:

~~~text
major version: 67
~~~

| Java target | Class-file major |
|---|---:|
| Java 17 | 61 |
| Java 21 | 65 |
| **Java 23** | **67** |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 27 | 71 |

**Điều `--release` làm:** giới hạn ngôn ngữ, classfile và Java platform API mà source được phép dùng. **Điều nó không làm:** tự bảo đảm các dependencies bên thứ ba, JNI/native libraries, runtime images, reflection và security providers hoạt động trên JDK tối thiểu.

Một dự án phải chạy trên JDK 21 thì nên đặt `--release 21`; nếu chỉ chạy trên JDK 25 hoặc 27, chọn tương ứng với compatibility floor thật sự. Khi hướng tới triển khai production năm 2026, tránh cam kết hỗ trợ JDK 23 nếu không còn khả năng cập nhật và kiểm thử phiên bản đó.

## 20. CI: từ source đến artifact có thể kiểm chứng

~~~mermaid
flowchart TD
    A["Checkout đúng commit"] --> B["Chọn và kiểm tra JDK"]
    B --> C["Compile main --release 23"]
    C --> D["Run main + resource root"]
    D --> E["Compile/run SmokeTest + fixture"]
    E --> F["Đóng JAR có main resources"]
    F --> G["jar --list và java -jar"]
    G --> H["Kiểm exit code, output, artifact"]
    H --> I["Test trên runtime đã cam kết hỗ trợ"]
    I --> J["Publish nếu tất cả gate đạt"]
~~~

| Gate | Điều phải xác nhận |
|---|---|
| Compilation | `javac --release 23` thành công và class-file major phù hợp |
| Main smoke | Output `records=4`, `paid=3`, `paid_total=405.75` |
| Test smoke | `SMOKE TEST PASSED`; thiếu resource bị phát hiện |
| Packaging | Manifest có main class, `data/orders.csv` tồn tại trong JAR |
| Test isolation | `orders-small.csv` và `SmokeTest.class` không nằm trong JAR sản phẩm |
| Artifact smoke | `java -jar` chạy tốt khi không có source tree |
| Runtime compatibility | Artifact và dependencies chạy được trên các JDK thật sự hỗ trợ |
| Security | Không đóng secrets, PII, logs nhạy cảm hoặc test credentials trong archive |

**Không chỉ chạy `java -cp` rồi tuyên bố JAR đúng.** Lỗi resource bị bỏ sót thường chỉ xuất hiện ở `java -jar`, vì IDE và lệnh phát triển đã thêm `src/main/resources` vào classpath.

Khi lưu báo cáo CI, ghi **JDK vendor/build**, OS, architecture, target `--release`, checksum/provenance của artifact, test status. Không in toàn bộ environment nếu có token hoặc mật khẩu.

## 21. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `error: release version 23 not supported` | Compiler cũ hơn Java 23 hoặc không hỗ trợ target | Dùng `javac --version` và `javac --help` để chọn toolchain |
| `Could not find or load main class lab.Main` | Sai classpath, package hoặc chưa compile | Dùng `-d` và tên đầy đủ `lab.Main` |
| `ClassNotFoundException` | Class hoặc dependency không có trên classpath | Kiểm directory/JAR và command |
| `Missing classpath resource: /data/orders.csv` | Bỏ quên root `src/main/resources` | Thêm root vào classpath hoặc đóng resource vào JAR |
| Main chạy ở IDE nhưng JAR lỗi | IDE tự thêm resource path, JAR không chứa file | Chạy `jar --list`, sửa lệnh `-C` |
| `no main manifest attribute` | JAR thiếu entry point | Tạo bằng `--main-class lab.Main` |
| `NoClassDefFoundError: Main$Order` | JAR thiếu nested record class | Đóng toàn bộ `build/classes/main` |
| Test không tìm thấy `orders-small.csv` | Thiếu test resource root trên classpath | Thêm `src/test/resources` |
| CSV header không hợp lệ dù nhìn giống nhau | BOM, encoding hoặc whitespace ẩn | Dùng UTF-8 không BOM và schema chính xác |
| `Invalid CSV data at line ...` | Amount/status không đúng hợp đồng | Kiểm row được báo, sửa fixture hoặc parser |
| `NoSuchMethodError` khi chạy bản JDK thấp | API/dependency không tương thích runtime | Kiểm `--release` và dependencies |
| `UnsupportedClassVersionError` | Bytecode mới hơn JVM | Biên dịch target thấp hơn hoặc nâng JVM |
| Dấu `:` trong classpath Windows | Separator sai hệ điều hành | Dùng dấu `;` |
| Dấu `;` trong classpath Unix | Separator sai hệ điều hành | Dùng dấu `:` |
| Resource bị đọc nhầm bản | Các classpath entries có file cùng tên | Tránh collisions, kiểm URL lookup |
| `javadoc` không hiểu `///` | Javadoc tool quá cũ | Dùng JDK 23+ |
| File hoạt động local nhưng lỗi server | Dùng đường dẫn tương đối tới `src` | Dùng classpath resource hoặc external file được cấu hình đúng |
| Dữ liệu trong JAR không thay đổi | JAR resource là bản đóng gói bất biến | Dùng external storage cho dữ liệu mutable |

## 22. Bài tập thực hành

1. **Tái tạo cây thư mục** ở mục 3 và giải thích vì sao main/test resources tách biệt.
2. **Đổi package** `lab` thành `demo.orders`, sửa đường dẫn và tên class khi chạy.
3. **Thay đổi dataset:** thêm một đơn `PAID`, tính lại số lượng/tổng trước khi chạy.
4. **Kiểm schema:** cố ý đổi header CSV, đọc lỗi và trả về thông báo dễ hiểu.
5. **Validation:** thêm amount âm, status lạ và dòng thiếu cột; test số dòng báo lỗi.
6. **Unicode:** dùng ID có ký tự tiếng Việt, lưu UTF-8 và giải thích sự khác biệt giữa source/data encodings.
7. **Classpath:** chạy main thiếu resource root; xác định tại sao class vẫn load được mà CSV không tìm thấy.
8. **Cross-OS:** viết lệnh `java -cp` đúng trên Bash và PowerShell.
9. **Test fixture:** tăng dữ liệu `orders-small.csv`, sửa assertions và tránh dùng dữ liệu thật.
10. **Đóng gói:** tạo JAR thiếu main resources, chạy lỗi rồi sửa và xác nhận `data/orders.csv`.
11. **Nested class:** kiểm `Main$Order.class` và `Main$Status.class` có trong JAR.
12. **Không đóng test:** chứng minh `orders-small.csv` và `SmokeTest.class` không xuất hiện trong production archive.
13. **Đổi working directory:** chạy JAR bằng absolute path, giải thích vì sao resource lookup vẫn đúng.
14. **Resource collision:** tạo hai resource trùng path trong test và mô tả nguy cơ classpath order.
15. **Javadoc:** thêm một comment `///` Markdown, sinh HTML bằng `javadoc` JDK 23+.
16. **Source-file mode:** chạy `java Hello.java`, so với quy trình compile + package.
17. **External input:** viết method đọc `Path` có giới hạn allowed root và encoding UTF-8.
18. **Maven:** dùng `maven.compiler.release=23` để tái lập structure và kiểm output resources.
19. **Gradle:** chọn JDK toolchain hiện hành và `options.release=23`, chứng minh compile target khác runtime.
20. **Classfile:** dùng `javap -verbose` xác minh major 67 của Java 23.
21. **CI:** tạo pipeline kiểm compile, main, test, JAR contents và chạy artifact độc lập.
22. **Bảo mật:** phân tích vì sao không commit secrets/PII và vì sao `Path.normalize()` chưa đủ để chặn symlink traversal.
23. **Tính cập nhật:** phân loại Javadoc Markdown (final từ 23) và các Java 23 preview features; giải thích vì sao bài này không cần `--enable-preview`.

**Tiêu chí hoàn thành:** Bạn có một dự án Java 23 tách source/resources/fixtures, biên dịch bằng `--release 23`, chạy đúng ở `java -cp` và `java -jar`, kiểm tra JAR chỉ chứa main classes/resources, xác minh kết quả fixture và hiểu Javadoc Markdown là tính năng đã ổn định.

## 23. Tài liệu tham khảo chính thức và còn giá trị

1. Oracle, [`javac` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `-d`, `--class-path`.
2. Oracle, [`javac` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — công cụ vẫn hỗ trợ biên dịch cho các release trước theo giới hạn compiler.
3. Oracle, [`java` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — `-cp`, `-jar` và source-file mode.
4. Oracle, [`java` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — classpath separator theo OS và launcher.
5. Oracle, [`jar` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/jar.html) — `--create`, `--main-class`, `--list` và `-C`.
6. Oracle, [`Class.getResourceAsStream` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/Class.html) — resource lookup tương đối/tuyệt đối.
7. Oracle, [`Module.getResourceAsStream` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/Module.html) — giới hạn resource khi dùng named modules.
8. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — Javadoc Markdown final từ JDK 23.
9. Oracle, [Markdown in Documentation Comments — JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — cú pháp `///` và CommonMark.
10. Oracle, [`javadoc` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — sinh HTML API docs.
11. Apache Maven, [Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout) — cấu trúc `src/main/java`, `src/main/resources`, `src/test/java`, `src/test/resources`.
12. OpenJDK, [JEP 247: Compile for Older Platform Versions](https://openjdk.org/jeps/247) — nguyên lý `--release`.
13. Oracle, [`BigDecimal` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/math/BigDecimal.html) — số học thập phân.
14. Oracle, [`Files` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/nio/file/Files.html) — đọc external files với encoding rõ.
15. Oracle, [`javap` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javap.html) — kiểm class-file version.

> **Ghi nhớ:** Java source nằm ở `src/main/java`; resource cần chạy ở `src/main/resources`; tests/fixtures ở `src/test/java` và `src/test/resources`. `javac -d` **chỉ tạo class files**, không tự sao chép CSV. Khi chạy phải có **classes root và resource root** trên classpath, hoặc đóng cả hai vào executable JAR bằng `jar -C`. `Class.getResourceAsStream` giúp đọc tài nguyên ngay cả khi đã đóng trong JAR. **Javadoc Markdown kiểu `///` là tính năng chuẩn từ Java 23**, vẫn áp dụng trên JDK hiện hành.
