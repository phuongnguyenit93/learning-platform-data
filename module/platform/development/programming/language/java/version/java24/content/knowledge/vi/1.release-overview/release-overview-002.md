# Phân biệt Java SE 24, JDK 24, OpenJDK và bản phân phối JDK

> **Phạm vi bài học — Tổng quan Java 24.** Bài học phân biệt **đặc tả nền tảng**, **bộ công cụ phát triển**, **dự án mã nguồn mở** và **gói JDK do nhà cung cấp phát hành**. Thông tin về vòng đời được đặt trong bối cảnh **29/11/2026** để tránh chọn bản JDK đã ngừng cập nhật cho dự án mới.

## 1. Vì sao cần phân biệt bốn khái niệm?

Một nhóm phát triển có thể nói: “Dự án dùng Java 24”, “Cài OpenJDK 24” hoặc “Chuyển sang Temurin 24”. Ba câu đó không cung cấp cùng một mức thông tin:

- **Java 24** thường nói về mức phiên bản của ngôn ngữ/nền tảng mà ứng dụng hướng tới.
- **JDK 24** nói về bộ công cụ và môi trường chạy mang phiên bản tính năng (*feature release*) 24.
- **OpenJDK** chỉ dự án phát triển mã nguồn mở của JDK; trong ngữ cảnh tải xuống, từ này cũng có thể chỉ một bản JDK được xây dựng từ mã nguồn OpenJDK.
- **Temurin 24**, **Oracle JDK 24** hay một bản JDK 24 khác nói thêm **ai đóng gói và phân phối**, kèm điều khoản cấp phép, nền tảng hỗ trợ, lịch cập nhật.

Để chọn đúng công cụ, cần trả lời riêng bốn câu hỏi: **ứng dụng cần chuẩn Java nào, dùng JDK nào để biên dịch, chạy trên bản phân phối nào và bản đó còn nhận bản vá hay không?**

## 2. Java SE 24: đặc tả nền tảng

**Java Platform, Standard Edition 24 (Java SE 24)** là **bộ đặc tả** quy định các thành phần và hành vi tương thích của nền tảng Java SE phiên bản 24. Đặc tả được chuẩn hóa theo **JSR 399**, bao gồm các yêu cầu liên quan đến ngôn ngữ Java, Java Virtual Machine (JVM) và các thư viện/API Java SE.

Vì là **chuẩn**, Java SE 24 không phải một trình cài đặt và cũng không phải tên nhà cung cấp. Ví dụ:

- Cú pháp ngôn ngữ được định nghĩa trong *Java Language Specification*.
- Định dạng tệp `.class`, mô hình thực thi bytecode và nhiều quy tắc của JVM được định nghĩa trong *Java Virtual Machine Specification*.
- Các API chuẩn, chẳng hạn `java.lang`, `java.util`, `java.util.stream`, được mô tả trong Java SE API Specification.

Một bản JDK muốn được xác nhận tương thích Java SE 24 phải đáp ứng các yêu cầu tương ứng; quy trình kiểm tra tương thích sử dụng **Java Compatibility Kit (JCK)**, thường được gọi là **TCK** của Java SE. Không nên coi mọi sản phẩm ghi “Java 24” đều đã được kiểm tra giống nhau; cần đọc công bố tương thích của nhà cung cấp.

**Phân biệt quan trọng:** “API có trong một bản JDK” không tự động có nghĩa “API thuộc đặc tả Java SE”. JDK còn cung cấp các công cụ, API và tùy chọn triển khai bên ngoài phần API Java SE chuẩn.

## 3. JDK 24: môi trường để phát triển và chạy Java 24

**Java Development Kit 24 (JDK 24)** là bộ phần mềm gồm **môi trường chạy Java** và **các công cụ phát triển**. JSR 399 xác định **JDK phiên bản 24** là *reference implementation* (hiện thực tham chiếu) của Java SE 24; dự án JDK trong cộng đồng OpenJDK phát triển mã nguồn của hiện thực này.

Các thành phần thường dùng trong một bản JDK 24:

| Công cụ/thành phần | Vai trò thực tế |
| --- | --- |
| `java` và JVM | Khởi chạy ứng dụng, thực thi bytecode theo mô hình Java |
| `javac` | Biên dịch mã nguồn `.java` thành tệp `.class` |
| Thư viện Java SE | Cung cấp các API tiêu chuẩn cho ứng dụng |
| `jar` | Đóng gói và thao tác với tệp JAR |
| `jlink` | Tạo ảnh runtime tùy biến theo các module cần thiết |
| `jpackage` | Tạo gói cài ứng dụng theo nền tảng được hỗ trợ |
| `jdeps`, `jcmd`, `jfr` | Phân tích phụ thuộc, chẩn đoán và theo dõi hành vi runtime |

Vì vậy, khi phát triển ứng dụng Java trên JDK hiện đại, **cài JDK là đủ để biên dịch và chạy chương trình cơ bản**. Khi phân phối ứng dụng, nhóm có thể cung cấp một ảnh runtime rút gọn bằng `jlink` hoặc một gói ứng dụng tạo bằng `jpackage`; không cần mặc định yêu cầu người dùng cài một JRE độc lập.

Tên “JDK 24” mới xác định **dòng phiên bản tính năng**, chưa xác định chính xác nhà cung cấp, số bản vá, kiến trúc CPU hay chính sách hỗ trợ. Một bản phát hành cụ thể có thể mang phiên bản như `24.0.2`.

## 4. OpenJDK: dự án và mã nguồn, không đồng nghĩa một nhà cung cấp duy nhất

**OpenJDK** là cộng đồng/dự án mã nguồn mở nơi mã nguồn JDK được phát triển và duy trì. Nhiều công ty, cộng tác viên và dự án có thể dùng mã nguồn này để tạo ra các bản JDK chạy được trên hệ điều hành, kiến trúc và môi trường triển khai khác nhau.

Các phần lớn của mã nguồn OpenJDK được phát hành theo **GPL phiên bản 2 với Classpath Exception** (và các điều khoản áp dụng cho từng thành phần). Điều này **không có nghĩa mọi gói JDK do mọi nhà cung cấp phát hành đều mang cùng một giấy phép**: giấy phép của *mã nguồn*, *gói nhị phân* và *dịch vụ hỗ trợ thương mại* cần được xem riêng.

Trong tài liệu kỹ thuật, “OpenJDK 24” có thể mang một trong hai ý:

1. **Mã nguồn / dự án JDK 24** thuộc OpenJDK.
2. **Bản nhị phân xây dựng từ OpenJDK 24**, do một bên cụ thể cung cấp.

Vì vậy, câu “chúng ta sử dụng OpenJDK” vẫn **chưa đủ để xác định chính xác artifact triển khai**. Cần ghi thêm **nhà phân phối, phiên bản đầy đủ, nền tảng và nguồn tải**.

### Quan hệ giữa bốn khái niệm

```mermaid
flowchart TD
    A["Java SE 24<br/>Đặc tả JSR 399"]
    B["JDK 24<br/>Bộ runtime và công cụ<br/>(có hiện thực tham chiếu)"]
    C["OpenJDK<br/>Dự án và mã nguồn JDK"]
    D["Các bản phân phối JDK 24<br/>Oracle JDK, Temurin, ..."]
    A -->|"Quy định hành vi tương thích"| B
    C -->|"Cung cấp mã nguồn để xây dựng"| B
    C -->|"Được dùng làm cơ sở build và đóng gói"| D
    D -.->|"Có thể được kiểm tra tương thích JCK/TCK"| A
```

Sơ đồ cho thấy **“chuẩn” khác với “sản phẩm cài đặt”**: ứng dụng dựa vào hành vi Java SE; nhóm phát triển chọn một JDK và một bản phân phối cụ thể để biên dịch, kiểm thử, triển khai.

## 5. Bản phân phối JDK là gì? Chọn khác nhau ở đâu?

**Bản phân phối JDK** (*JDK distribution*) là bộ nhị phân đã được xây dựng, kiểm thử và đóng gói bởi nhà cung cấp cho một hoặc nhiều hệ điều hành, CPU và phương thức cài đặt. Các bản phân phối có thể cùng dựa trên OpenJDK và cùng nhắm đến một phiên bản Java SE, nhưng **không nhất thiết giống nhau từng bit hoặc giống chính sách hỗ trợ**.

| Ví dụ | Cách hiểu đúng | Điều cần kiểm tra |
| --- | --- | --- |
| **Oracle JDK** | Bản JDK do Oracle phát hành | Giấy phép áp dụng **cho đúng dòng và bản cập nhật**; lộ trình hỗ trợ |
| **Oracle OpenJDK builds** | Các bản nhị phân OpenJDK do Oracle phát hành theo giấy phép mã nguồn mở | Phiên bản đang được cộng đồng duy trì và thời hạn cung cấp cập nhật |
| **Eclipse Temurin (Adoptium)** | Bản JDK xây dựng từ OpenJDK, qua kiểm thử tương thích và AQAvit | Phiên bản và OS/CPU được phát hành, lịch kết thúc bảo trì |
| **Amazon Corretto, Azul Zulu, BellSoft Liberica, ...** | Những dòng JDK khác được các nhà cung cấp đóng gói và bảo trì | Hệ điều hành, chứng nhận tương thích, JVM/cấu hình, giấy phép, hỗ trợ và cập nhật bảo mật |

*Đây là ví dụ về các dòng sản phẩm JDK, không có nghĩa mỗi nhà cung cấp vẫn phát hành hoặc hỗ trợ JDK 24 tại thời điểm đọc bài.*

Các yếu tố **không được suy ra chỉ từ số “24”**:

- **Bản vá bảo mật:** `24` và `24.0.2` không phải cùng mức cập nhật; gói cũ có thể có lỗ hổng đã được sửa ở gói khác.
- **Vòng đời:** bản không LTS thường có thời gian nhận bản vá ngắn; lịch hỗ trợ của từng vendor khác nhau.
- **Giấy phép và phân phối lại:** ví dụ, Oracle JDK 24 thuộc **Oracle No-Fee Terms and Conditions (NFTC)**; các bản Oracle OpenJDK thuộc GPLv2 với Classpath Exception. Cần đọc điều khoản gắn với gói thực tế.
- **Nền tảng và runtime:** hệ điều hành/kiến trúc, chứng chỉ CA, trình cung cấp mật mã, thiết lập mặc định, công cụ đóng gói và hỗ trợ kỹ thuật có thể khác nhau.
- **Tùy chọn JVM:** các cờ `-X`/`-XX` và API nội bộ thường là chi tiết của runtime, không phải lời hứa ổn định của Java SE.

**Tương thích Java SE** là điều kiện để mã Java chuẩn có hành vi dự đoán được; nó không thay thế việc **kiểm thử ứng dụng thật** trên đúng bản phân phối JDK sẽ chạy trong production.

## 6. Kiểm tra JDK thực sự được dùng trên máy

Giả sử máy có nhiều JDK cùng được cài đặt. Lệnh `java` và `javac` có thể được lấy từ **hai thư mục khác nhau** do `PATH` hoặc cấu hình IDE/build tool. Vì vậy cần kiểm tra cả **runtime**, **compiler** và **nhà cung cấp**.

### Bước 1 — Xem phiên bản runtime và compiler

```sh
java --version
javac --version
```

Với JDK 24, cả hai nên có **phiên bản tính năng 24** nếu bạn chủ đích biên dịch và chạy bằng JDK 24. Dòng đầu của `java --version` có thể kèm thông tin build/vendor, nhưng **định dạng hiển thị khác nhau** giữa các bản phân phối.

### Bước 2 — Xem thuộc tính runtime

```sh
java -XshowSettings:properties -version
```

Trong kết quả, tìm các thuộc tính:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `java.version` | Phiên bản Java runtime, gồm số cập nhật nếu có |
| `java.vendor` | Nhà cung cấp runtime |
| `java.home` | Thư mục cài đặt runtime đang chạy |
| `java.vm.name` | Tên triển khai JVM |
| `java.vm.vendor` | Nhà cung cấp của JVM |
| `os.arch` | Kiến trúc mà runtime nhận diện |

Các thuộc tính này trả lời **đang chạy gói nào**, còn việc chứng minh **gói đó có được hỗ trợ hay không** vẫn cần kiểm tra trang nhà cung cấp.

### Bước 3 — Kiểm tra vị trí lệnh và cấu hình build

```sh
# Linux/macOS
command -v java
command -v javac

# Windows (PowerShell hoặc Command Prompt)
where.exe java
where.exe javac
```

Với IDE, Gradle hoặc Maven, kiểm tra thêm **JDK của project**, **JDK dùng chạy build** và **JDK của môi trường deploy**. `JAVA_HOME` có thể giúp chọn JDK, nhưng **không bảo đảm mọi công cụ đều dùng cùng đường dẫn** nếu có cấu hình ghi đè.

### Bước 4 — Chạy mã Java để xác nhận runtime

Lưu tệp `JdkIdentity.java`:

```java
public final class JdkIdentity {
    public static void main(String[] args) {
        System.out.println("Java feature = " + Runtime.version().feature());
        System.out.println("Runtime version = " + Runtime.version());
        System.out.println("Vendor = " + System.getProperty("java.vendor"));
        System.out.println("VM = " + System.getProperty("java.vm.name"));
        System.out.println("Java home = " + System.getProperty("java.home"));
    }
}
```

Biên dịch và chạy với JDK đang được chọn:

```sh
javac JdkIdentity.java
java JdkIdentity
```

Nếu chạy bằng JDK 24, `Java feature = 24`. Giá trị `Vendor` phụ thuộc bản phân phối thực tế; **không nên hard-code tên vendor để xác định mức tương thích Java SE**.

## 7. Phân biệt phiên bản biên dịch với phiên bản chạy

Ví dụ: đội phát triển **cài JDK 24** nhưng ứng dụng phải **chạy trên JDK 21**.

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Biên dịch bằng `javac` của JDK 24, nhưng giới hạn ngôn ngữ, bytecode và API theo Java 21:

```sh
javac --release 21 Hello.java
```

Cờ `--release 21` phù hợp hơn việc chỉ hạ `-source` và `-target` vì nó đồng thời giới hạn **các API chuẩn có thể dùng**. Sau khi biên dịch, hãy **chạy kiểm thử trên chính JDK 21 của môi trường đích**; cờ `--release` không thể kiểm tra thay các thư viện ngoài, JNI, cấu hình bảo mật hoặc khác biệt vận hành.

Ngược lại, nếu biên dịch mặc định trên JDK 24, tệp class có thể dùng **class-file major version 68**, tương ứng Java 24; JDK 21 sẽ không thể tải class phiên bản này. Điều đó giải thích vì sao câu “biên dịch thành công trên JDK 24” **không đủ để kết luận ứng dụng chạy được trên runtime cũ**.

## 8. Java 24 có tính năng nào thuộc chuẩn, tính năng nào phụ thuộc JDK?

Trong phạm vi Java 24, **cần xem từng tính năng ở đúng trạng thái phát hành**, thay vì gộp mọi JEP thành “API Java SE ổn định”:

| Nhóm | Ví dụ trong JDK 24 | Cách đánh giá khi dùng |
| --- | --- | --- |
| **API được chuẩn hóa** | **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)** | Có thể dùng theo API chính thức của phiên bản đã chuẩn hóa; kiểm tra khi đặt `--release` thấp hơn |
| **Cải tiến runtime/JVM** | Giảm tình trạng *pinning* của virtual threads khi dùng `synchronized` (**JEP 491**) | Đo hiệu năng và hành vi trên bản JDK/JVM thực tế; không coi chi tiết nội bộ JVM là một API Java SE |
| **Khả năng/công cụ gắn với JDK** | AOT Class Loading & Linking (**JEP 483**) | Cần kiểm tra tùy chọn, quy trình tạo cache và mức hỗ trợ ở bản JDK đang triển khai; các JDK sau có thể thay đổi quy trình |
| **Thuật toán mật mã và provider** | ML-KEM (**JEP 496**), ML-DSA (**JEP 497**) | Kiểm tra thuật toán/provider thực tế, cấu hình an ninh, khả năng liên thông với các hệ thống ngoài |
| **Preview/incubator** | Những API/tính năng được ghi rõ trạng thái *preview* hoặc *incubator* trong tài liệu phát hành | Không mặc định coi là API cuối cùng; điều kiện biên dịch/chạy và khả năng thay đổi khác tính năng đã ổn định |

Điều quan trọng là **phân biệt nguồn gốc tính năng**:

- **Đặc tả Java SE 24** xác định phần tiêu chuẩn cần tuân thủ.
- **JDK/OpenJDK 24** cung cấp hiện thực cụ thể và nhiều công cụ vận hành.
- **Bản phân phối JDK** quyết định các gói, bản vá, lịch hỗ trợ và chi tiết môi trường bạn đang sử dụng.

Một API hoàn thiện trong Java 24 không vì vậy trở thành “không dùng được” khi Java 24 hết vòng hỗ trợ. Thông thường, có thể dùng API ấy trong **dòng Java mới hơn vẫn được bảo trì**, sau khi xác minh tính tương thích và trạng thái tính năng ở phiên bản đích.

## 9. Tình trạng hỗ trợ Java 24 và lựa chọn hiện nay

**Java 24 ra mắt ngày 18/03/2025 và là bản không LTS (*non-LTS*).** Vòng cập nhật thông thường của dòng Java 24 kết thúc vào khoảng **tháng 09/2025** theo lộ trình Oracle; **Eclipse Temurin 24** cũng đã được Adoptium đánh dấu **EOSL** (ngừng bảo trì, không dự kiến thêm bản build). Điều này vẫn đúng tại thời điểm **29/11/2026**.

Vì vậy:

- **Để nghiên cứu API và hành vi từng xuất hiện ở Java 24:** có thể dùng JDK 24 trong môi trường thử nghiệm được cô lập, hiểu rằng nhánh này đã cũ và cần kiểm soát nguồn tải.
- **Để xây dựng dịch vụ dài hạn:** ưu tiên **dòng JDK LTS còn nhận bản vá**, ví dụ **Java 25 LTS** tại thời điểm biên soạn, và chọn nhà cung cấp có cam kết phù hợp với hệ điều hành, kiến trúc, chính sách bảo mật và triển khai của tổ chức.
- **Nếu bắt buộc giữ Java 24:** phải xác nhận độc lập có nhà cung cấp nào còn cung cấp **bản vá và hỗ trợ theo hợp đồng cụ thể**; không suy từ việc vẫn tải được bản cũ rằng nó còn được bảo trì.

Vòng đời **dòng Java** và vòng đời **gói của nhà cung cấp** là hai thông tin khác nhau; hãy ghi cả hai trong hồ sơ vận hành.

## 10. Ba tình huống chọn đúng khái niệm

**Tình huống A — “Dự án yêu cầu Java SE 24”.** Đây là ràng buộc về **phiên bản nền tảng/API**. Hãy xác định code cần tính năng nào của Java 24, chọn bộ JDK thực thi tương thích, sau đó cân nhắc chạy trên một JDK mới hơn được hỗ trợ nếu ứng dụng và thư viện cho phép.

**Tình huống B — “Cả dev và production đều đã cài JDK 24”.** Vẫn có thể tồn tại khác biệt về vendor, số bản vá, cấu hình JVM và bộ chứng chỉ. Cần kiểm tra **chuỗi phiên bản đầy đủ, vendor, OS/CPU, khóa cấu hình bảo mật và bản vá**; chạy test tích hợp trên image sẽ triển khai thật.

**Tình huống C — “Đổi từ Oracle JDK sang Temurin cùng phiên bản 24”.** Không có nghĩa phải viết lại mã chỉ vì đổi vendor khi dùng API tiêu chuẩn, nhưng vẫn cần **test tương thích, hiệu năng, TLS/mật mã, native libraries, cờ JVM và điều kiện cấp phép**. Đồng thời phải xử lý vấn đề quan trọng hơn: **JDK 24 đã ra khỏi vòng bảo trì thông thường**, nên kế hoạch nâng sang phiên bản được hỗ trợ cần được ưu tiên.

## 11. Checklist cho một lựa chọn JDK có thể tái lập

Trước khi khóa cấu hình phát triển hoặc production, ghi lại:

1. **Mức Java đích:** version để biên dịch (ví dụ `--release 21`), các API bắt buộc, có dùng preview/incubator hay không.
2. **Nhà cung cấp và artifact:** tên bản phân phối, JDK đầy đủ đến patch/build, hệ điều hành, CPU, checksum/signature và nguồn tải chính thức.
3. **Hỗ trợ:** dòng LTS hay non-LTS, ngày kết thúc cập nhật, phạm vi bản vá bảo mật và quyền hỗ trợ từ nhà cung cấp.
4. **Tuân thủ và pháp lý:** công bố Java SE compatibility/JCK và **điều khoản cấp phép của đúng bản nhị phân**.
5. **Kiểm thử:** đơn vị/tích hợp, startup, GC, virtual threads, TLS/provider mật mã, JNI, container và các cờ JVM có sử dụng.
6. **Khả năng tái lập:** đồng bộ JDK của IDE, CI, build và production; ghim artifact/container theo phiên bản, có quy trình cập nhật và rollback.

Khi báo cáo kỹ thuật, cách mô tả rõ ràng hơn “dùng Java 24” là:

> “Mã nguồn biên dịch với `--release 21`; CI sử dụng JDK 25 LTS của nhà cung cấp X ở phiên bản build Y; production chạy cùng dòng build đã kiểm thử trên nền tảng Z.”

Đây là **mẫu cách ghi thông tin**; X/Y/Z phải là dữ liệu thực tế của hệ thống, không phải giá trị mặc định.

## Tài liệu tham khảo chính thức

- [JSR 399 — Java SE 24](https://jcp.org/en/jsr/detail?id=399): phạm vi đặc tả và hiện thực tham chiếu JDK 24.
- [Oracle — JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/): thành phần và cài đặt JDK 24.
- [Oracle — `javac` trong JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): tùy chọn `--release` và biên dịch tương thích.
- [Oracle — `java` trong JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): runtime, tùy chọn `-XshowSettings` và sự khác biệt giữa tùy chọn chuẩn/triển khai.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): lộ trình hỗ trợ LTS/non-LTS.
- [Oracle — JDK Licensing FAQs](https://www.oracle.com/java/technologies/javase/jdk-faqs.html): phân biệt giấy phép Oracle JDK và Oracle OpenJDK theo phiên bản.
- [Eclipse Adoptium — Temurin Support](https://adoptium.net/support/): lịch phát hành, trạng thái EOSL và các dòng còn được duy trì.
- [Eclipse Adoptium — Secure Software Development Practices](https://adoptium.net/docs/secure-software): kiểm thử Java compatibility/JCK và AQAvit.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): trạng thái tính năng và khác biệt giữa API cuối cùng, preview, incubator.
