# Khả năng độc lập nền tảng và các giới hạn tương thích

## 1. “Viết một lần, chạy ở mọi nơi” thực sự có nghĩa gì?

Java thường được giới thiệu bằng nguyên tắc **Write Once, Run Anywhere (WORA)** — viết chương trình một lần và có thể chạy trên nhiều hệ điều hành, kiến trúc phần cứng. Nguyên tắc này xuất phát từ cách Java tách mã nguồn khỏi mã máy của từng nền tảng.

Khi biên dịch một chương trình Java, `javac` tạo ra bytecode trong các tệp `.class`. Bytecode tuân theo định dạng và tập lệnh được mô tả trong Java Virtual Machine Specification (JVMS). Mỗi nền tảng có một bản triển khai JVM phù hợp với hệ điều hành và kiến trúc CPU của nó. JVM nạp, kiểm tra và thực thi bytecode bằng interpreter, JIT compiler hoặc kết hợp cả hai.

```mermaid
flowchart TD
    A["Mã nguồn Java (.java)"] --> B["javac"]
    B --> C["Bytecode (.class / JAR)"]
    C --> D["JVM trên Windows"]
    C --> E["JVM trên Linux"]
    C --> F["JVM trên macOS"]
    D --> G["Mã máy và dịch vụ Windows"]
    E --> H["Mã máy và dịch vụ Linux"]
    F --> I["Mã máy và dịch vụ macOS"]
    G --> J["CPU / phần cứng đích"]
    H --> K["CPU / phần cứng đích"]
    I --> L["CPU / phần cứng đích"]
```

Bytecode không chứa trực tiếp tập lệnh máy riêng của Intel, AMD hay ARM. Nó mô tả thao tác ở mức máy ảo, chẳng hạn tải giá trị lên operand stack, gọi method, tạo object và nhảy đến nhánh lệnh. JVM trên từng nền tảng chịu trách nhiệm thực hiện các thao tác đó bằng cách phù hợp với môi trường của nó.

Ví dụ, cùng một tệp `Greeting.class` có thể được đóng gói trong JAR và chuyển sang máy Linux hoặc Windows. Nếu máy đích có JVM tương thích với phiên bản class file và chương trình chỉ dùng các API, thư viện cùng tài nguyên khả dụng ở máy đích, chương trình có thể chạy mà không cần biên dịch lại mã nguồn.

Điều này không có nghĩa là một tệp Java có thể chạy trên mọi máy bất kể môi trường. WORA là khả năng **di động có điều kiện**: nền tảng đích phải cung cấp môi trường Java tương thích và chương trình phải tránh những giả định riêng của hệ điều hành, CPU hoặc cấu hình triển khai.

## 2. Những lớp tạo nên tính độc lập nền tảng

Có thể nhìn tính di động của Java qua bốn lớp.

### 2.1. Ngôn ngữ Java và trình biên dịch

Java Language Specification (JLS) định nghĩa cú pháp, kiểu dữ liệu, quy tắc chuyển kiểu, xử lý ngoại lệ, biểu thức và ngữ nghĩa của ngôn ngữ. Trình biên dịch chuyển mã nguồn hợp lệ thành bytecode.

Mã nguồn Java không được biên dịch trực tiếp thành cùng một tệp mã máy cho mọi CPU. Trình biên dịch tạo ra định dạng trung gian để các JVM tương thích có thể hiểu.

### 2.2. Bytecode và hợp đồng của JVM

JVMS quy định định dạng class file, tập lệnh bytecode, cách nạp và liên kết lớp, kiểm tra bytecode, mô hình thực thi và một số hành vi của máy ảo.

Ví dụ, lệnh bytecode `invokevirtual` biểu diễn một lời gọi method theo cơ chế dispatch động. JVM có thể diễn giải lệnh đó hoặc biên dịch nó thành một chuỗi lệnh máy tối ưu cho CPU hiện tại. Chương trình Java không cần biết chuỗi lệnh máy cụ thể là gì.

Tính di động được duy trì khi class file tuân theo định dạng mà JVM đích hỗ trợ và bytecode có thể được thực thi theo ngữ nghĩa của JVMS.

### 2.3. Java Platform API

Một ứng dụng thường không chỉ dùng cú pháp ngôn ngữ mà còn gọi các API như:

- `java.lang` cho object, string, exception và các thành phần nền tảng.
- `java.util` cho collection, locale và tiện ích.
- `java.nio.file` cho thao tác đường dẫn và tệp.
- `java.time` cho ngày giờ và múi giờ.
- `java.net` cho kết nối mạng.
- `java.util.concurrent` cho đồng bộ và thực thi tác vụ.

Các API thuộc Java SE được đặc tả để ứng dụng có thể dựa vào hợp đồng chung. Tuy vậy, hợp đồng chung không bắt buộc mọi hệ điều hành phải có cùng cấu hình, cùng tài nguyên hoặc cùng kết quả ở những phần phụ thuộc môi trường, chẳng hạn múi giờ mặc định, quyền truy cập tệp hay chứng thư tin cậy.

### 2.4. JVM và hệ điều hành

JVM che giấu nhiều khác biệt phần cứng và hệ điều hành, đồng thời sử dụng dịch vụ của nền tảng bên dưới. Những dịch vụ này bao gồm cấp phát bộ nhớ, tạo luồng, I/O, đồng hồ hệ thống, mạng, tín hiệu và nạp thư viện native.

Các bản JVM có thể khác nhau về interpreter, JIT compiler, garbage collector, cách quản lý bộ nhớ, cờ khởi chạy và công cụ chẩn đoán. Chúng phải tôn trọng các hợp đồng Java tương ứng, nhưng không nhất thiết có hiệu năng hay cách vận hành nội bộ giống hệt nhau.

## 3. Những điều kiện cần có để một chương trình Java chạy được trên nền tảng khác

Một ứng dụng có khả năng di động tốt khi đáp ứng đồng thời các điều kiện sau:

1. **Có JVM tương thích:** hệ điều hành và kiến trúc CPU đích có bản JVM phù hợp.
2. **Phiên bản runtime đủ mới:** JVM hiểu phiên bản class file và các tính năng mà chương trình sử dụng.
3. **API có mặt:** các lớp và method mà chương trình gọi tồn tại trong Java platform hoặc thư viện đi kèm.
4. **Phụ thuộc tương thích:** các JAR, module, native library và plugin đều có thể được nạp trong môi trường đích.
5. **Không giả định sai về hệ điều hành:** đường dẫn, quyền truy cập, shell, tên tệp, charset và các hành vi phụ thuộc môi trường được xử lý phù hợp.
6. **Có tài nguyên cần thiết:** cấu hình, chứng thư, font, thư mục dữ liệu, cổng mạng và quyền của tiến trình được chuẩn bị.

Nếu một điều kiện không thỏa, bytecode vẫn có thể hoàn toàn hợp lệ nhưng ứng dụng không khởi động được hoặc có hành vi khác dự kiến.

## 4. Những giới hạn thường gặp của tính độc lập nền tảng

### 4.1. Khác biệt hệ điều hành và hệ thống tệp

Các hệ điều hành có quy tắc khác nhau về đường dẫn, tên tệp, quyền truy cập và thao tác tiến trình.

Ví dụ:

- Windows thường dùng dấu gạch chéo ngược trong cách biểu diễn đường dẫn, trong khi Linux và macOS thường dùng dấu gạch chéo xuôi.
- Hệ thống tệp có thể phân biệt chữ hoa và chữ thường. `Config.json` và `config.json` có thể là hai tệp khác nhau trên một hệ thống nhưng trỏ đến cùng một tên trên hệ thống khác.
- Quyền truy cập tệp, khóa tệp, quyền thực thi và cách xóa tệp đang mở không giống nhau ở mọi nền tảng.
- Lệnh shell như `dir`, `ls`, `copy`, `cp` hoặc `rm` không có cùng cú pháp và không tồn tại trên mọi máy.
- Cách truyền biến môi trường, tạo tiến trình con và gửi tín hiệu dừng tiến trình phụ thuộc hệ điều hành.

Đoạn mã sau dễ hỏng khi chuyển nền tảng:

```java
File config = new File("C:\\app\\config\\settings.json");
```

Nó chứa một đường dẫn Windows cố định. Hãy dùng API đường dẫn của Java để hệ thống chọn quy tắc phân tách phù hợp:

```java
import java.nio.file.Files;
import java.nio.file.Path;

public class ConfigLocation {
    public static void main(String[] args) throws Exception {
        Path config = Path.of(
            System.getProperty("user.home"),
            "app",
            "config",
            "settings.json"
        );

        if (Files.exists(config)) {
            System.out.println("Found: " + config.toAbsolutePath());
        }
    }
}
```

`Path` và `Files` giúp tránh tự ghép dấu phân cách. Tuy nhiên, chúng không thể đảm bảo thư mục luôn tồn tại hoặc tiến trình luôn có quyền đọc tệp. Ứng dụng vẫn phải xử lý `IOException`, kiểm tra quyền và xác định rõ nơi lưu dữ liệu.

Ví dụ này dùng `Path.of`, có từ Java 11. Nếu ứng dụng cần hỗ trợ Java 8, có thể dùng `Paths.get` để tạo đường dẫn.

### 4.2. Charset, locale và múi giờ

Một chương trình có thể chạy trên mọi JVM nhưng vẫn đọc hoặc ghi dữ liệu sai nếu phụ thuộc vào charset mặc định.

Ví dụ, cùng một chuỗi tiếng Việt có thể bị lỗi ký tự khi một máy dùng UTF-8 còn máy khác dùng charset mặc định khác. Với dữ liệu trao đổi, nên chỉ rõ charset:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String message = "Xin chào JVM";
Files.writeString(
    Path.of("message.txt"),
    message,
    StandardCharsets.UTF_8
);

String restored = Files.readString(
    Path.of("message.txt"),
    StandardCharsets.UTF_8
);
```

`Files.writeString` và `Files.readString` cũng có từ Java 11. Với baseline Java 8, có thể dùng `Files.write` và `Files.readAllBytes`, đồng thời chuyển đổi byte bằng charset được chỉ định rõ.

Locale mặc định cũng có thể làm thay đổi định dạng số, ngày tháng và cách so sánh chữ. Nếu dữ liệu cần định dạng ổn định cho giao thức hoặc log máy đọc, hãy chỉ định locale phù hợp:

```java
import java.util.Locale;

double amount = 1234.5;
String stable = String.format(Locale.ROOT, "%.2f", amount);
System.out.println(stable); // 1234.50
```

Nếu hiển thị cho người dùng, hãy dùng locale người dùng đã chọn thay vì ép mọi nơi về `Locale.ROOT`.

Múi giờ mặc định của máy cũng có thể khác nhau. Khi lưu thời điểm của một sự kiện, thường nên lưu một thời điểm tuyệt đối như `Instant`, rồi chuyển sang múi giờ hiển thị một cách tường minh:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant recordedAt = Instant.now();
ZonedDateTime inVietnam =
    recordedAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
```

Không nên giả định `ZoneId.systemDefault()` giống nhau ở môi trường phát triển, máy chủ, container và máy của người dùng.

### 4.3. Khác biệt về kiến trúc CPU và thư viện native

Bytecode Java độc lập với tập lệnh CPU, nhưng thư viện native thì không nhất thiết như vậy. Một tệp thư viện được biên dịch cho Windows x64 không thể được nạp như thể nó là thư viện Linux ARM64.

Java Native Interface (JNI) cho phép mã Java gọi mã native. Ứng dụng dùng JNI có thể cần nhiều bản thư viện theo hệ điều hành và kiến trúc:

```java
public final class NativeCodec {
    static {
        System.loadLibrary("nativecodec");
    }

    public native byte[] encode(byte[] input);
}
```

Lệnh `System.loadLibrary` yêu cầu JVM tìm thư viện native theo quy tắc của nền tảng. Nếu thư viện không có, sai kiến trúc, thiếu thư viện phụ thuộc hoặc không tương thích ABI, ứng dụng có thể gặp `UnsatisfiedLinkError` hoặc lỗi nạp thư viện.

Khi dùng JNI hoặc API truy cập native, cần:

- Xây dựng và phân phối đúng binary cho từng hệ điều hành/kiến trúc được hỗ trợ.
- Kiểm tra kiến trúc của tiến trình JVM và kiến trúc thư viện.
- Kiểm tra các thư viện native phụ thuộc và đường dẫn tìm kiếm thư viện.
- Cô lập mã native sau một lớp API Java để phần còn lại của ứng dụng không phụ thuộc chi tiết nền tảng.

Các API truy cập native hiện đại của Java cũng không xóa bỏ sự phụ thuộc vào ABI, địa chỉ bộ nhớ, thư viện hệ điều hành và kiến trúc máy. Chúng thay đổi cách Java biểu diễn và kiểm soát tương tác đó.

### 4.4. Khác biệt về dữ liệu nhị phân và thứ tự byte

Java định nghĩa rõ kích thước và ngữ nghĩa của các kiểu nguyên thủy, giúp mã xử lý số không phụ thuộc trực tiếp vào cách CPU biểu diễn một số kiểu dữ liệu. Tuy nhiên, khi đọc hoặc ghi định dạng nhị phân, chương trình phải tuân theo thứ tự byte của định dạng đó.

Ví dụ, `ByteBuffer` mặc định dùng big-endian. Nếu một giao thức quy định little-endian, cần đặt rõ:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer packet = ByteBuffer.allocate(4)
    .order(ByteOrder.LITTLE_ENDIAN);

packet.putInt(0x12345678);
byte[] bytes = packet.array();
```

Không nên dùng `ByteOrder.nativeOrder()` cho định dạng tệp hoặc giao thức cần ổn định giữa các máy, trừ khi định dạng đó thực sự được định nghĩa theo thứ tự byte native. Hãy để đặc tả dữ liệu quyết định thứ tự byte.

### 4.5. Phụ thuộc vào hành vi riêng của JVM hoặc JDK

Không phải mọi lớp có sẵn trong một JDK đều là API công khai, ổn định của Java SE. Ứng dụng sử dụng package nội bộ như `sun.*` hoặc `com.sun.*` có thể chạy trên một JDK rồi thất bại sau khi nâng cấp hoặc đổi nhà cung cấp.

Các rủi ro khác gồm:

- Dựa vào cờ JVM chỉ có ở một bản triển khai.
- Dựa vào cấu trúc heap, layout object hoặc hành vi JIT chưa được đặc tả.
- Dựa vào thông điệp exception, thứ tự luồng hoặc thời điểm GC cụ thể.
- Dùng reflection để truy cập thành viên nội bộ mà module không mở.
- Giả định một garbage collector, thuật toán JIT hoặc cách nạp lớp tồn tại trên mọi JVM.

Hãy ưu tiên API công khai được đặc tả. Nếu phải dùng tính năng riêng của một JVM, cần ghi rõ runtime được hỗ trợ, đóng gói điều kiện đó và kiểm tra khi nâng cấp.

## 5. Tương thích phiên bản Java

Tính độc lập nền tảng và tính tương thích phiên bản là hai vấn đề liên quan nhưng khác nhau. Một chương trình có thể chạy trên nhiều hệ điều hành nhưng chỉ chạy được trên một số phiên bản Java nhất định.

### 5.1. Phiên bản class file

Mỗi phiên bản Java có phiên bản class file tương ứng. JVM kiểm tra phiên bản này khi nạp lớp. Nếu class file mới hơn khả năng hỗ trợ của runtime, JVM thường báo `UnsupportedClassVersionError`.

Một số mốc phổ biến:

| Phiên bản Java | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

Ví dụ, mã được biên dịch bằng JDK 21 với class file major version 65 không thể mặc định chạy trên Java 17, vốn hỗ trợ đến major version 61.

Có thể kiểm tra phiên bản runtime:

```bash
java -version
```

Kiểm tra phiên bản class file:

```bash
javap -verbose -classpath out com.acme.Main
```

Trong kết quả, tìm dòng `major version`. Lệnh này giúp phân biệt lỗi không tương thích phiên bản bytecode với lỗi thiếu class hoặc lỗi phụ thuộc.

### 5.2. Biên dịch nhắm tới phiên bản Java thấp hơn

Khi dùng JDK mới nhưng cần phát hành ứng dụng chạy trên một phiên bản Java cũ hơn, nên dùng tùy chọn `--release`:

```bash
javac --release 17 -d out src/com/acme/Main.java
```

Tùy chọn `--release 17` yêu cầu compiler áp dụng quy tắc ngôn ngữ, định dạng class file và API Java SE tương ứng với bản phát hành 17 (trong phạm vi mà JDK hiện tại hỗ trợ). Nhờ đó, mã nguồn ít có nguy cơ vô tình gọi một API chỉ xuất hiện ở JDK mới hơn.

Ba tùy chọn thường bị nhầm lẫn:

| Tùy chọn | Ý nghĩa |
|---|---|
| `--source N` | Phiên bản cú pháp/ngôn ngữ được chấp nhận |
| `--target N` | Phiên bản class file được tạo |
| `--release N` | Kết hợp mức ngôn ngữ, class file và API Java SE của bản phát hành N |

Chỉ đặt `-target` không đảm bảo mã nguồn không gọi API mới hơn. Vì vậy, với các bản JDK hiện đại, `--release` thường là lựa chọn rõ ràng hơn khi cần kiểm soát baseline.

### 5.3. Preview features và module

Một số phiên bản Java cung cấp preview features để thử nghiệm tính năng ngôn ngữ hoặc VM. Bytecode dùng preview feature thường cần runtime cùng bản phát hành và tùy chọn `--enable-preview`. Không nên xem bytecode preview là định dạng phát hành tương thích lâu dài.

Ứng dụng modular còn phụ thuộc vào module descriptor, module graph và các API module có sẵn ở runtime. Khi triển khai trên runtime image tùy chỉnh, cần bảo đảm mọi module bắt buộc và service provider đều được đưa vào image.

### 5.4. Tương thích thư viện và phụ thuộc

Ứng dụng có thể được biên dịch đúng phiên bản nhưng vẫn thất bại khi thư viện phụ thuộc yêu cầu JDK mới hơn, dùng native library không tương thích hoặc có thay đổi API.

Cần kiểm tra cả:

- Phiên bản Java tối thiểu của ứng dụng.
- Phiên bản Java tối thiểu của từng thư viện.
- Phiên bản bytecode của các lớp được đóng gói.
- API bị loại bỏ, thay đổi hoặc đóng gói lại qua các bản JDK.
- Module name, package export và yêu cầu reflection.
- Phụ thuộc native, plugin và công cụ được gọi từ tiến trình.

Không thể suy ra toàn bộ khả năng tương thích chỉ từ phiên bản class file của lớp chính.

## 6. Phân biệt các loại tương thích

Khi nói một ứng dụng “tương thích Java”, cần xác định loại tương thích đang được đánh giá.

| Loại tương thích | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Tương thích mã nguồn (source compatibility) | Mã nguồn có biên dịch với compiler/bản Java đích không? | Cú pháp hoặc API không tồn tại ở bản đích |
| Tương thích nhị phân (binary compatibility) | Class file đã biên dịch có liên kết và chạy với thư viện/runtime đích không? | `NoSuchMethodError`, `NoClassDefFoundError` |
| Tương thích hành vi (behavioral compatibility) | Chương trình có giữ đúng kết quả và quy tắc nghiệp vụ không? | Khác biệt locale, múi giờ, quyền tệp hoặc thứ tự xử lý |
| Tương thích vận hành (operational compatibility) | Ứng dụng có khởi động, quan sát và quản lý được trong môi trường triển khai không? | Thiếu chứng thư, biến môi trường, native library hoặc quyền hệ thống |
| Tương thích hiệu năng (performance compatibility) | Tài nguyên và độ trễ có đáp ứng mục tiêu trên nền tảng mới không? | Thời gian khởi động, GC pause hoặc throughput thay đổi |

Một thay đổi có thể giữ tương thích nhị phân nhưng phá vỡ hành vi. Ví dụ, method vẫn tồn tại và chương trình vẫn liên kết được, nhưng múi giờ mặc định của máy chủ thay đổi khiến báo cáo ngày tháng khác trước.

Tương tự, chương trình có thể chạy đúng trên hai JVM nhưng có thời gian khởi động hoặc độ trễ khác nhau vì JIT, GC, CPU, bộ nhớ và tải hệ thống khác nhau.

## 7. JVM bảo đảm điều gì và không bảo đảm điều gì?

JVM specification và Java platform specifications xác định các hợp đồng quan trọng: ngữ nghĩa bytecode, kiểm tra kiểu, xử lý ngoại lệ, mô hình bộ nhớ Java và hành vi API được đặc tả. Một triển khai tương thích phải tuân thủ các hợp đồng áp dụng cho nó.

Tuy nhiên, đặc tả không yêu cầu mọi JVM phải:

- Sinh ra cùng một mã máy sau JIT.
- Dùng cùng một thuật toán hoặc cấu hình garbage collector.
- Có cùng mức tiêu thụ RAM, CPU hoặc thời gian khởi động.
- Lên lịch thread theo cùng một thứ tự.
- Có cùng thời điểm chạy GC hoặc cùng thời lượng pause.
- Cung cấp cùng các cờ riêng của nhà cung cấp.
- Có sẵn cùng thiết bị, thư mục, chứng thư hoặc dịch vụ của hệ điều hành.

Ví dụ, Java Memory Model xác định quan hệ đồng bộ và các hành vi mà chương trình đa luồng được phép quan sát. Nó không đảm bảo thread A luôn chạy trước thread B. Nếu mã dựa vào thứ tự ngẫu nhiên do scheduler tạo ra, kết quả có thể thay đổi giữa các máy.

GC cũng là một phần của runtime. Một collector có thể tối ưu throughput, collector khác ưu tiên độ trễ hoặc giới hạn bộ nhớ. Các lựa chọn này ảnh hưởng đến hiệu năng và đặc tính vận hành nhưng không được phép làm thay đổi ngữ nghĩa Java mà chương trình quan sát được theo hợp đồng của nền tảng.

Vì vậy, tính di động của bytecode không đồng nghĩa với tính đồng nhất của hiệu năng. Những hệ thống có yêu cầu latency, throughput hoặc memory footprint cần đo trên đúng kiến trúc và runtime dự kiến triển khai.

## 8. Thiết kế ứng dụng để tăng tính di động

### 8.1. Ưu tiên API Java được đặc tả

Dùng API công khai của Java SE cho tệp, thời gian, mạng, collection, concurrency và mã hóa. Tránh truy cập package nội bộ của JDK hoặc dựa vào cấu trúc triển khai chưa được cam kết.

### 8.2. Đưa giả định môi trường thành cấu hình

Không mã hóa cứng đường dẫn, hostname, cổng, thư mục dữ liệu, charset hoặc múi giờ. Đọc các giá trị đó từ cấu hình triển khai và xác thực ngay khi khởi động.

Ví dụ, thay vì giả định thư mục dữ liệu luôn là `C:\\app\\data`, hãy nhận đường dẫn từ cấu hình, chuyển thành `Path`, kiểm tra quyền và tạo thư mục nếu chính sách ứng dụng cho phép.

### 8.3. Quy định rõ định dạng dữ liệu

Đối với dữ liệu trao đổi, quy định rõ:

- Charset, thường là UTF-8.
- Thứ tự byte cho dữ liệu nhị phân.
- Định dạng thời gian và múi giờ.
- Quy tắc dấu thập phân và dấu phân cách.
- Chuẩn xuống dòng nếu định dạng yêu cầu.
- Cách chuẩn hóa tên và so sánh dữ liệu.

Không dùng giá trị mặc định của máy làm một phần ngầm định của giao thức.

### 8.4. Cô lập phần phụ thuộc nền tảng

Nếu ứng dụng phải gọi chương trình ngoài, dùng JNI hoặc thao tác đặc thù hệ điều hành, hãy đặt phần đó sau một interface Java. Có thể cung cấp implementation khác nhau cho Windows, Linux hoặc macOS, trong khi phần nghiệp vụ chỉ gọi interface chung.

Ví dụ:

```java
public interface NativeCompressor {
    byte[] compress(byte[] input);
}
```

Các implementation có thể được chọn theo cấu hình triển khai hoặc cơ chế service provider. Phần còn lại của ứng dụng không cần biết thư viện native nằm ở đâu hoặc được đóng gói theo định dạng nào.

### 8.5. Chọn và ghi rõ baseline Java

Xác định phiên bản Java thấp nhất được hỗ trợ, dùng `--release` khi biên dịch và kiểm tra phiên bản của các dependency. Không dựa vào việc máy phát triển có JDK mới nhất để kết luận ứng dụng tương thích với môi trường sản xuất.

### 8.6. Kiểm thử trên ma trận môi trường thực tế

Một ma trận kiểm thử nên phản ánh những môi trường người dùng hoặc hệ thống sẽ triển khai:

| Trục kiểm thử | Ví dụ lựa chọn |
|---|---|
| Hệ điều hành | Windows, Linux, macOS |
| Kiến trúc | x86-64, ARM64 |
| Phiên bản Java | Phiên bản baseline và các phiên bản được hỗ trợ |
| Nhà cung cấp runtime | Các JDK distribution được tổ chức chấp nhận |
| Locale và timezone | Locale cần hỗ trợ; UTC và múi giờ nghiệp vụ |
| Filesystem | Hệ thống phân biệt chữ hoa/thường và hệ thống không phân biệt |
| Triển khai | Máy vật lý, VM hoặc container |

Không nhất thiết phải kiểm thử mọi tổ hợp nếu số lượng quá lớn. Hãy chọn tổ hợp đại diện, ưu tiên môi trường có khác biệt rủi ro cao, và kiểm thử đầy đủ các nền tảng mà sản phẩm cam kết hỗ trợ.

## 9. Quy trình điều tra khi ứng dụng chạy được ở máy này nhưng lỗi ở máy khác

Khi một ứng dụng Java chỉ lỗi trên một môi trường, hãy điều tra theo từng lớp thay vì kết luận ngay rằng JVM không tương thích.

### Bước 1: Ghi nhận runtime và nền tảng

Thu thập thông tin phiên bản Java và thuộc tính môi trường:

```bash
java -version
java -XshowSettings:properties -version
```

Chú ý các thuộc tính như:

- `java.version`
- `java.vendor`
- `java.vm.name`
- `os.name`
- `os.arch`
- `file.encoding`
- `user.language`
- `user.timezone`

Các giá trị này giúp so sánh môi trường, nhưng không thay thế việc kiểm tra cấu hình triển khai thực tế.

### Bước 2: Kiểm tra class file và dependency

Nếu gặp `UnsupportedClassVersionError`, kiểm tra phiên bản runtime và major version của lớp bằng `javap -verbose`. Nếu gặp `NoSuchMethodError` hoặc `NoClassDefFoundError`, kiểm tra phiên bản thư viện, classpath/module path và thứ tự nạp lớp.

### Bước 3: Kiểm tra tài nguyên và giả định hệ điều hành

Nếu gặp `NoSuchFileException`, `AccessDeniedException` hoặc lỗi đọc cấu hình, kiểm tra đường dẫn tuyệt đối, working directory, quyền người dùng chạy tiến trình, tên tệp và chữ hoa/chữ thường.

Nếu dữ liệu văn bản sai ký tự, kiểm tra charset ở cả phía đọc và ghi. Nếu thời điểm hiển thị sai, kiểm tra timezone và locale.

### Bước 4: Kiểm tra native library

Nếu gặp `UnsatisfiedLinkError`, xác định thư viện cần nạp, vị trí tìm kiếm, kiến trúc JVM, kiến trúc thư viện và các thư viện native phụ thuộc. Đừng chỉ kiểm tra xem tên tệp thư viện có tồn tại hay không.

### Bước 5: Kiểm tra khác biệt vận hành và hiệu năng

Nếu ứng dụng khởi động nhưng chậm hoặc có GC pause khác biệt, thu thập dữ liệu runtime tương ứng: GC log, thread dump, heap dump hoặc Java Flight Recorder. So sánh cùng kịch bản tải và cùng cấu hình mục tiêu.

Trong module runtime JVM, các công cụ này giúp phân biệt lỗi tính đúng đắn với khác biệt về JIT, GC, lập lịch thread, cấp phát bộ nhớ hoặc tài nguyên hệ thống.

## 10. Ví dụ tổng hợp: chuyển một ứng dụng sang Linux ARM64

Giả sử ứng dụng được phát triển trên Windows x86-64 và chạy tốt ở đó. Khi triển khai sang Linux ARM64, ứng dụng gặp lỗi lúc khởi động.

Cách phân tích:

1. **Bytecode:** kiểm tra class file có nằm trong phiên bản Java mà JVM Linux ARM64 hỗ trợ không. Bytecode Java thông thường không cần biên dịch riêng theo CPU.
2. **Runtime:** xác minh đã cài đúng JDK/JVM cho Linux ARM64 và phiên bản đáp ứng baseline của ứng dụng.
3. **Native library:** tìm các JNI library hoặc dependency native. Binary Windows x86-64 không dùng được trực tiếp trên Linux ARM64.
4. **Đường dẫn:** loại bỏ đường dẫn Windows được mã hóa cứng; kiểm tra working directory và quyền đọc/ghi.
5. **Tên tệp:** kiểm tra sự khác biệt chữ hoa/chữ thường của tên package, tài nguyên và tệp cấu hình.
6. **Charset và timezone:** xác định cấu hình locale, encoding và múi giờ của máy chủ.
7. **Hiệu năng:** nếu ứng dụng chạy nhưng có độ trễ khác, đo JIT, GC, thread và I/O trên tải đại diện.

Kết quả có thể là phần lớn ứng dụng Java chạy nguyên bytecode, trong khi một module native cần được biên dịch lại, cấu hình đường dẫn cần sửa và bộ kiểm thử cần bổ sung trường hợp Linux.

Đây là ví dụ điển hình về giới hạn của WORA: JVM mang lại tính di động cho bytecode và API chuẩn, còn các thành phần gắn với hệ điều hành, kiến trúc hoặc cấu hình vẫn cần được xử lý riêng.

## 11. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “Có bytecode thì chạy trên mọi máy.” | Máy đích cần JVM tương thích, phiên bản class file phù hợp, API và dependency đầy đủ. |
| “Java không phụ thuộc hệ điều hành.” | JVM trừu tượng hóa nhiều chi tiết, nhưng API và ứng dụng vẫn tương tác với filesystem, process, network, locale và dịch vụ hệ điều hành. |
| “Cùng bytecode thì hiệu năng giống nhau.” | JIT, GC, CPU, bộ nhớ, I/O và scheduler có thể tạo khác biệt đáng kể. |
| “Biên dịch bằng JDK mới rồi dùng `-target` là đủ.” | Cần kiểm soát cả API được phép sử dụng; `--release` thường phù hợp hơn. |
| “JAR nào cũng độc lập nền tảng.” | JAR có thể chứa native library hoặc mã phụ thuộc nền tảng. |
| “Hai JVM chạy cùng phiên bản Java phải có cờ và công cụ giống nhau.” | API chuẩn có hợp đồng chung; tùy chọn, collector và công cụ riêng của nhà cung cấp có thể khác. |

## 12. Ghi nhớ

Java đạt được tính độc lập nền tảng nhờ bytecode và hợp đồng của JVM. Trình biên dịch tạo ra class file trung gian; JVM trên mỗi hệ điều hành và kiến trúc thực thi class file đó bằng interpreter hoặc JIT, đồng thời cung cấp các dịch vụ runtime như quản lý bộ nhớ, GC, luồng và I/O.

Tính di động chỉ được giữ khi môi trường đích có JVM, phiên bản Java, API và dependency tương thích, đồng thời chương trình không dựa vào giả định không được bảo đảm về hệ điều hành, native library, locale, timezone hoặc cấu hình máy.

Khi thiết kế và vận hành ứng dụng, hãy xác định rõ baseline Java, dùng API chuẩn, quy định định dạng dữ liệu, cô lập phần phụ thuộc nền tảng và kiểm thử trên các hệ điều hành/kiến trúc được hỗ trợ. Khi có lỗi, đối chiếu runtime, class file, dependency, tài nguyên hệ thống và dữ liệu quan sát JVM trước khi quy nguyên nhân cho tính tương thích của Java.
