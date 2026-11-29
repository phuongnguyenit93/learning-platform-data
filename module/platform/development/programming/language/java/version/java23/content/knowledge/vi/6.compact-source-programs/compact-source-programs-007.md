# Chạy tệp nguồn trực tiếp và biên dịch thành class file

> **Chuyên đề “Chương trình gọn” · Java 23 — cập nhật ngày 29/11/2026.** Hướng viết chương trình Java không cần khai báo lớp tường minh được thử nghiệm tại **Java 23 (JEP 477, third preview)**, tiếp tục ở **Java 24 (JEP 495, fourth preview)** và trở thành **Compact Source Files and Instance Main Methods — tính năng chính thức trong Java 25 (JEP 512)**. Bài học thực hành bằng **JDK 25 LTS hoặc JDK 27**, không yêu cầu `--enable-preview`. Cần phân biệt rõ hai thao tác: **`java Hello.java` biên dịch trong bộ nhớ rồi chạy ngay**, còn **`javac Hello.java` sinh `Hello.class` có thể chạy lại bằng `java Hello`**. Đây là hai chế độ sử dụng cùng một source Java chứ không phải hai ngôn ngữ khác nhau.

## 1. Mục tiêu, tiền đề và kết quả cần đạt

Sau khi hoàn thành bài, bạn có thể:

1. Tạo một **compact source file** với `void main()`, sử dụng `IO.println` chuẩn của **`java.lang.IO`** và chạy trực tiếp bằng `java Hello.java`.
2. Biên dịch chính tệp đó bằng `javac --release 25`; xác nhận **`Hello.class`** được tạo và chạy lại bằng `java Hello` hoặc `java -cp out Hello`.
3. Phân biệt **source-file mode** của launcher với **class-file mode**, kể cả khi trong thư mục có **`Hello.java` và `Hello.class` cùng lúc**.
4. Hiểu **implicit class** do compiler tạo (tên thực thi dựa trên tên tệp theo implementation, không phải tên type để tham chiếu trong Java source).
5. Dùng `void main(String[] args)` nhận command-line arguments, kiểm tra input và nhận biết cách launcher chọn `main` khi có nhiều overload.
6. Biết vì sao compact source mặc định import public types trong các packages do **`java.base` export**, nhưng **không import static methods của `IO`**.
7. Dùng `-d` để tách output `.class` khỏi source, xem class-file metadata qua `javap`, hiểu target Java 25 tương ứng **major version 69**.
8. Phân loại lỗi phiên bản JDK, vị trí file, cú pháp, thiếu `main`, argument lỗi, classpath và binary không tương thích.
9. Chọn **chạy trực tiếp** khi thử ý tưởng nhanh và **biên dịch artifact** khi cần kiểm thử lặp lại, phân phối, CI hoặc vận hành.

### Chuẩn bị môi trường

Dùng một **JDK 25 trở lên** (không chỉ Java Runtime), xác nhận công cụ `java`, `javac` và `javap` thuộc toolchain đúng:

```bash
java -version
javac -version
javap -version
```

**Lưu ý:** `javap -version` hiển thị thông tin release của công cụ. Dùng `java -version` cùng cấu hình toolchain để đối chiếu JDK thực sự đang chạy. **Không** chạy `javac --release 25` bằng JDK 21; compiler cũ không nhận source level mới.

| Mốc | Trạng thái compact source / instance main | Cách học phù hợp năm 2026 |
|---|---|---|
| JDK 21/22 | Những bước preview trước Java 23, API/console I/O có thể khác. | Chỉ tham khảo lịch sử; không lấy code preview cũ làm ví dụ hiện hành. |
| **JDK 23** | **JEP 477 — third preview**, tên thời điểm đó là *Implicitly Declared Classes and Instance Main Methods*. | Hiểu nguồn gốc ý tưởng; không hướng dẫn chạy production Java 23. |
| **JDK 24** | **JEP 495 — fourth preview**, tên *Simple Source Files and Instance Main Methods*. | Giai đoạn thiết kế tiếp theo; không trộn `--enable-preview` của 24 vào JDK 25. |
| **JDK 25 LTS** | **JEP 512 — final**, tên *Compact Source Files and Instance Main Methods*. | **Baseline thực hành khuyến nghị**: biên dịch/chạy không cần preview. |
| **JDK 26/27** | Kế thừa cú pháp **chính thức** của JDK 25. | Có thể dùng `--release 25` để build classfile target 25 khi công cụ hỗ trợ. |

### Phạm vi bài tập

Toàn bộ lệnh bên dưới được người học thực hiện trong **thư mục thí nghiệm riêng** có các file như `Hello.java`, `ArgsDemo.java` và `ReportCli.java`. **Không phải lệnh Worker chạy trên repository của nền tảng học**. Các chương trình là source độc lập, trừ chỗ được ghi rõ là trích đoạn/cố ý lỗi. Với Windows, dùng **PowerShell**; với Linux/macOS, dùng shell tương thích Bash.

## 2. Mô hình tư duy: một source, hai con đường thực thi

```text
                       Hello.java
             (compact compilation unit)
                           |
            +--------------+---------------+
            |                              |
            v                              v
    java Hello.java                 javac --release 25
     SOURCE-FILE MODE                     Hello.java
            |                              |
       javac nội bộ                        v
       trong bộ nhớ                    Hello.class
            |                         (lưu trên đĩa)
            v                              |
        JVM chạy                           v
     chương trình ngay                 java Hello
            |                         CLASS-FILE MODE
            v                              |
      In output, kết thúc                  v
      KHÔNG xuất .class                  JVM nạp class
                                      từ classpath
```

Đừng gộp hai đường đi này vào một mô tả mơ hồ “`java` chạy mã nguồn nên Java không biên dịch”. **Java vẫn cần biên dịch thành dạng executable cho JVM**. Trong **source-file mode**, `java` tổ chức việc biên dịch **trong bộ nhớ**, sau đó chạy kết quả; trong đường **`javac` tường minh**, sản phẩm `.class` tồn tại trên đĩa và có thể được đóng gói/kiểm tra/chạy lại.

### So sánh trực tiếp

| Tiêu chí | `java Hello.java` | `javac Hello.java` rồi `java Hello` |
|---|---|---|
| Mục đích | Thử/ chạy nhanh một source-file program. | Build bytecode reusable cho chạy/kiểm thử/đóng gói. |
| Biên dịch ở đâu? | `java` kích hoạt compiler **trong bộ nhớ**. | `javac` biên dịch tường minh. |
| Tệp `Hello.class` tồn tại sau lệnh? | **Không do source-file mode tạo ra**. | **Có** khi compile thành công. |
| Đầu vào launcher | **Đường dẫn `.java`**. | **Tên class launchable** trong classpath/module path. |
| Khi sửa source | Lần `java Hello.java` tiếp theo dùng source mới. | **Phải chạy lại `javac`** nếu muốn `.class` chứa thay đổi. |
| Khi source lỗi | Compiler báo lỗi ngay trong bước launch. | `javac` báo lỗi; class cũ có thể còn tồn tại nếu không dọn build. |
| Phụ thuộc JDK | JDK phải hiểu cú pháp/API source. | JDK compiler hiểu source; runtime cần hiểu classfile và APIs của bản build. |
| Có thể xem bytecode file? | Không có output `.class` mặc định để xem. | Có, dùng `javap`, `jar` và công cụ phân tích class file. |
| Có cần preview ở Java 25+? | **Không.** | **Không.** |

**Điểm dễ bỏ sót:** nếu trong thư mục đã có `Hello.class` từ lần build trước, chạy `java Hello.java` vẫn **ưu tiên chế độ source-file** vì argument là file `.java`; chạy `java Hello` sẽ tìm **class đã biên dịch**, có thể là **phiên bản cũ**. Đây là cách tạo lỗi “sửa code mà output không đổi” phổ biến.

## 3. Ví dụ tối giản: chạy trực tiếp `Hello.java`

Tạo file tên đúng **`Hello.java`**, encoding UTF-8, với nội dung:

```java
void main() {
    IO.println("Xin chào từ compact source Java 25!");
}
```

**Không** có `package`, không có `class Hello` tường minh, không có `public static`. Đây vẫn là **một chương trình Java hợp lệ** trên JDK 25+. Compiler tạo một **implicitly declared class** để chứa `main`.

Đứng tại thư mục đang chứa file, chạy:

```bash
java Hello.java
```

Kết quả:

```text
Xin chào từ compact source Java 25!
```

### 3.1. Các bước JVM/launcher thực hiện

1. Launcher nhận đối số đầu tiên (không phải option) là **`Hello.java`**.
2. Vì đó là file có đuôi `.java` tồn tại, launcher vào **source-file mode**.
3. Java compiler hiểu `void main()` ở **compact compilation unit** và lớp được khai báo ngầm.
4. Compiler tạo representation class **trong bộ nhớ**, không ghi `Hello.class` vào source directory như một output của lần gọi này.
5. Launcher chọn `void main()` có thể khởi chạy, tạo instance của implicit class và gọi method.
6. JVM thực thi `IO.println` và kết thúc tiến trình.

**Quan trọng:** `IO` trong ví dụ là **`java.lang.IO` được chính thức hóa ở JDK 25**, không phải một helper tùy ý và không nên dùng đường dẫn `java.io.IO` từ một số tài liệu preview Java 23. `IO.println(Object)` là static method gọi qua **tên class `IO`**; JDK 25 **không tự import static methods của `IO`**. Viết `println("...");` không có static import tương ứng có thể khiến compiler báo `cannot find symbol`.

### 3.2. Thử cố định phiên bản source khi đang dùng JDK 27

Nếu máy đang chạy **JDK 27** nhưng project muốn dùng hợp đồng Java 25:

```bash
java --source 25 Hello.java
```

`--source 25` trong **source-file mode** yêu cầu compiler dùng nguồn/API tương ứng **Java 25** (về thực chất áp dụng ràng buộc tương đương `--release 25` cho compile của launcher). Nó **không buộc JVM đang chạy trở thành JDK 25**: bạn vẫn đang thực thi trên JDK 27. Để kiểm chứng runtime Java 25 thực sự, hãy chạy trong **JDK 25** hoặc CI job có runtime đó.

**Không dùng `java --release 25 Hello.java`**: `--release` là lựa chọn của **`javac`**, còn `java` source-file launcher nhận **`--source 25`**.

### 3.3. Hai kiểu chạy đều không cần preview

```bash
# Đúng với JDK 25/27:
java Hello.java
java --source 25 Hello.java

# Không cần bật chỉ cho compact source:
# java --enable-preview Hello.java
```

Nếu tài liệu cũ yêu cầu `java --enable-preview Hello.java` vì cú pháp đang preview trong Java 23/24, hãy cập nhật bài thực hành sang **JDK 25+**, thay vì tiếp tục phát hành một preview-dependent example.

## 4. Biên dịch tường minh thành `Hello.class` và chạy lại

Dùng **chính file `Hello.java`** ở mục 3, không cần thêm `class`.

### 4.1. Cách đơn giản nhất: xuất class cạnh source

```bash
javac --release 25 Hello.java
java Hello
```

Sau lệnh `javac` thành công, trong implementation JDK 25/27 thường có:

```text
practice/
  Hello.java
  Hello.class
```

Đầu ra của `java Hello`:

```text
Xin chào từ compact source Java 25!
```

**Đừng chạy `java Hello.class`.** Ở **class-file mode**, tham số chính là **binary name của class**, không phải đường dẫn filename `.class`. Còn `java Hello.java` lại chọn source-file mode, biên dịch source ngay trước khi chạy. Đuôi file trong command có ý nghĩa.

### 4.2. Cách khuyến nghị cho bài tập có nhiều file: tách `out/`

Tạo thư mục output **bằng lệnh phù hợp hệ điều hành**:

**Bash (Linux/macOS):**

```bash
mkdir -p out
javac --release 25 -d out Hello.java
java -cp out Hello
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
javac --release 25 -d out Hello.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
java -cp out Hello
if ($LASTEXITCODE -ne 0) { throw "java failed" }
```

Kiểm tra:

```text
practice/
  Hello.java
  out/
    Hello.class
```

`-d out` yêu cầu `javac` xuất file đã biên dịch vào thư mục đã chuẩn bị. `-cp out` bảo JVM tìm binary trong **out**; nếu file ở thư mục khác, chọn classpath phù hợp. Dùng `-d` giúp **không trộn `.class` với `.java`** và giảm nguy cơ chạy nhầm bản binary cũ.

### 4.3. Tên `Hello.class` là chi tiết thực thi, không phải API type dùng tùy ý

Oracle mô tả compiler thường chọn **`Hello`** từ tên file `Hello.java` làm **tên implicit class để chạy**, nhưng quyết định đặt tên của implicitly declared class do **host system/implementation** xác định. Vì vậy:

- Trong hướng dẫn dùng javac/JDK 25, **`Hello.class`** và lệnh **`java Hello`** là **hành vi thông dụng, được Oracle mô tả và hỗ trợ**.
- Trong **Java source**, bạn **không thể dùng `new Hello()`, `Hello.class` hay khai báo `Hello x;` để tham chiếu implicit class theo tên** như một class bạn tự định nghĩa; JLS không cho tên implicit class là tham chiếu tường minh của source.
- Đừng biến cái tên binary do compiler chọn thành **public library API** hoặc thiết kế package/module architecture dựa trên đó.
- Khi muốn viết API reuse từ các source khác, dùng **explicit named classes, packages, tests** theo kiến trúc Java thông thường.

### 4.4. Nhận diện output đã bị cũ

Thử trong môi trường riêng:

1. Biên dịch `javac --release 25 Hello.java`.
2. Sửa literal từ `"Java 25!"` thành `"Java mới!"` và **lưu file**.
3. Chạy **`java Hello.java`**: thấy câu mới vì compiler xử lý source mới.
4. Chạy **`java Hello`**: vẫn có thể thấy câu cũ vì `Hello.class` chưa được biên dịch lại.
5. Chạy lại `javac --release 25 Hello.java`, rồi `java Hello`: giờ cả hai khớp.

Đây là thí nghiệm về **tính mới của artifact**, không phải Java caches “tự sai”. Dùng build tool/CI có quy trình biên dịch rõ để không phân phối output đã stale.

## 5. Dùng `javap` xem class file được sinh ra

Khi `javac` biên dịch compact source, kết quả vẫn là **class file tuân theo JVM class-file format**. Bạn có thể kiểm tra điều đó thay vì tin vào suy đoán rằng compact source được JVM thông dịch trực tiếp.

### 5.1. Biên dịch trước khi soi

```bash
# Chạy trong thư mục đã có Hello.java.
javac --release 25 Hello.java
javap -p -c Hello
```

Tùy compiler, output có thể bao gồm:

```text
final class Hello {
  Hello();
  void main();
  ...
}
```

**Đây là trích xuất minh họa**, không chép nguyên toàn bộ bytecode instruction: tên, flags, thứ tự method và hướng tối ưu của compiler có thể khác theo JDK. Thông tin quan trọng:

- Có một **class thực** được sinh ra, thường là **`Hello`** trên JDK đang dùng.
- Class có **default zero-argument constructor** do compiler cung cấp.
- `main` có thể là **instance method**; JVM launcher có cơ chế chọn và gọi nó.
- `javap` phân tích file đã biên dịch, **không tự sửa** source hay class.

### 5.2. Xem class-file version

```bash
javap -verbose Hello
```

Trong output verbose, tìm:

```text
major version: 69
```

**69** là **major version tương ứng Java 25**. Nếu biên dịch lại bằng **JDK 27** với `javac --release 25` thì target vẫn là Java 25, nên classfile major vẫn là **69** (nếu compiler hỗ trợ). Nếu biên dịch target Java 27 bằng `javac --release 27`, classfile major là **71**. Các số này giúp nhận diện lỗi binary/runtime mismatch, không phải “mức độ hiện đại” của thuật toán bên trong.

| Target | Lệnh compiler | Major class file | Runtime yêu cầu |
|---|---|---|---|
| JDK 25 | `javac --release 25 Hello.java` | **69** | Java 25+ tương thích. |
| JDK 27 | `javac --release 27 Hello.java` | **71** | Java 27+ tương thích. |
| Build target 25 trên JDK 27 | `javac --release 25 Hello.java` | **69** | Java 25+ tương thích, vẫn cần runtime tests. |

**Không dùng `javac --release 23`** cho chương trình compact source **final** ở đây. Ở Java 23, loại source này còn preview, và một compiler JDK 25/27 **không bật lại cú pháp preview của bản quá khứ** bằng `--release 23`.

### 5.3. Kiểm tra file nằm ở đâu khi có `-d out`

```bash
# Sau khi đã tạo thư mục out và biên dịch:
javap -classpath out -p -c Hello
javap -classpath out -verbose Hello
```

`javap -classpath out` đọc `Hello.class` từ thư mục output, không từ source. Nếu để quên `-classpath out`, công cụ có thể:

- Không tìm được class nếu thư mục hiện tại không chứa output.
- Đọc **một `Hello.class` cũ khác** ở classpath mặc định, cho kết quả sai kỳ vọng.

Vì vậy hãy **cấp đúng classpath** cho công cụ inspection, giống như khi dùng `java -cp out Hello`.

### 5.4. Không nhầm binary name với Java source-level name

Người học đôi khi nghĩ:

```java
// CỐ Ý SAI trong source Java khác:
// Hello demo = new Hello();
// System.out.println(Hello.class);
```

Implicitly declared class không cho người viết **tham chiếu trực tiếp tới nó bằng tên trong source**, dù `javap` có thể hiển thị tên binary `Hello`. Nó sinh ra để có một chương trình chạy được, **không trở thành public API mà các class khác có thể import**. Khi muốn một class reuse, hãy tạo explicit named class.

## 6. Nhận tham số dòng lệnh với `void main(String[] args)`

Compact source files không giới hạn ở `void main()`. **Instance main method có tham số `String[]`** cũng là một entry point hợp lệ trên JDK 25+.

### 6.1. Mã hoàn chỉnh: `ArgsDemo.java`

Tạo file:

```java
void main(String[] args) {
    if (args.length != 2) {
        System.err.println(
                "Usage: java ArgsDemo.java <label> <count>");
        System.exit(2);
        return;
    }

    String label = args[0];
    int count;
    try {
        count = Integer.parseInt(args[1]);
    } catch (NumberFormatException badNumber) {
        System.err.println("count must be an integer");
        System.exit(2);
        return;
    }

    if (label.isBlank() || count < 1 || count > 5) {
        System.err.println("label must be nonblank; count must be 1..5");
        System.exit(2);
        return;
    }

    for (int index = 1; index <= count; index++) {
        IO.println(index + ": " + label);
    }
}
```

**Chạy trực tiếp:**

```bash
java ArgsDemo.java Java 3
```

Output:

```text
1: Java
2: Java
3: Java
```

**Biên dịch tường minh rồi chạy cùng args:**

```bash
javac --release 25 ArgsDemo.java
java ArgsDemo Java 3
```

Output vẫn là ba dòng phía trên. Ở class-file mode, tên `ArgsDemo` là **binary launch target**; hai chuỗi `Java` và `3` vẫn được truyền vào `String[] args` của instance `main`.

### 6.2. Đặt arguments phía sau tên source file

```bash
java ArgsDemo.java "Hello World" 2
java --source 25 ArgsDemo.java "Hello World" 2
```

Hai lệnh chuyển cho chương trình **hai arguments**: `"Hello World"` và `"2"`. Dấu quote là của shell, không phải ký tự nằm trong `args[0]`. Output:

```text
1: Hello World
2: Hello World
```

**Đặt options JVM trước source file**:

```bash
java -Xmx256m ArgsDemo.java Java 2
```

`-Xmx256m` là **JVM option**; sau `ArgsDemo.java`, phần `Java 2` được coi là **program arguments**. Nếu bạn viết `java ArgsDemo.java -Xmx256m` thì `-Xmx256m` là **argument của chương trình**, không còn là cấu hình heap JVM.

### 6.3. Input validation vẫn cần thiết

Thử các lệnh:

```bash
java ArgsDemo.java
java ArgsDemo.java Java not-a-number
java ArgsDemo.java Java 1000000000
java ArgsDemo.java "" 1
```

Đây là **negative tests**: ví dụ xử lý input lỗi có chủ đích, in thông báo vào **stderr** và thoát với **exit code 2**. Trong Bash, có thể kiểm tra `echo $?` ngay sau lệnh; trong PowerShell, kiểm tra `$LASTEXITCODE`. Không copy các lệnh có dữ liệu nhạy cảm vào console logs; trong sản phẩm thật cần sanitize arguments và log policy.

**Cẩn trọng:** `Integer.parseInt` có thể ném `NumberFormatException` khi input không phải số hoặc nằm ngoài range `int`. Bài đã bắt lỗi đó. Không tự xem command-line args là đáng tin cậy chỉ vì source ngắn.

### 6.4. Vì sao không chọn `void main()` khi cần `args`?

Với `void main()`, method **không có tham số**, nên không nhận `String[] args` từ launcher. Nếu chương trình cần input từ CLI, khai báo **`void main(String[] args)`** là đường trực tiếp, rõ ràng. Đừng dựa vào API nội bộ hoặc biến toàn cục để lấy những arguments mà launcher vốn đã có khả năng truyền.

## 7. Quy tắc chọn `main` của Java 25+: tránh lỗi tưởng là chạy nhầm class

Java 25 mở rộng **launch protocol**. `main` không buộc phải viết `public static void main(String[] args)` như tutorial Java cũ. Một method **có thể khởi chạy** khi có tên `main`, trả `void`, visibility phù hợp và nhận **một `String[]`** hoặc **không tham số**; có thể là **static hoặc instance**.

### 7.1. Nếu có cả hai `main`, bản có `String[]` được chọn

Tạo file **`MainChoice.java`**:

```java
void main() {
    IO.println("MAIN no args");
}

void main(String[] args) {
    IO.println("MAIN with String[]: " + args.length);
}
```

Chạy:

```bash
java MainChoice.java
java MainChoice.java a b
```

Output:

```text
MAIN with String[]: 0
MAIN with String[]: 2
```

**Giải thích:** Nếu tồn tại một `main(String[] args)` **có thể khởi chạy**, launcher **ưu tiên nó**, ngay cả khi số arguments thực tế bằng 0. `void main()` chỉ được chọn khi **không có `main(String[])` phù hợp**.

### 7.2. Instance hay static?

```java
// Hai cách đều có thể launch trong các source/class phù hợp:
void main() {
    IO.println("instance");
}
```

```java
static void main() {
    IO.println("static");
}
```

Hai đoạn là **hai ví dụ riêng**, không ghép vào cùng một file vì sẽ trùng chữ ký `main()`. Với instance method, launcher tạo instance hợp lệ rồi gọi method; với static method, không cần instance để gọi method.

**Không nên dùng `private void main()` như entry point.** Quy tắc Java 25 cho các phương thức launchable yêu cầu visibility **public/protected/package access**, không phải `private`. Đừng suy từ khả năng class tự gọi method private rằng launcher cũng được phép.

### 7.3. Các chữ ký cần tránh trong chương trình gọn

| Khai báo | Launchable? | Vì sao |
|---|---|---|
| `void main()` | **Có** | Instance main không tham số, chuẩn JDK 25+. |
| `void main(String[] args)` | **Có** | Instance main nhận arguments. |
| `static void main(String[] args)` | **Có** | Static main nhận arguments. |
| `public static void main(String... args)` | **Có** | Varargs tương đương array parameter về chữ ký. |
| `int main()` | **Không** | Kết quả phải `void`. |
| `void main(int value)` | **Không** | Chỉ chấp nhận no-args hoặc `String[]`. |
| `private void main()` | **Không** | Visibility không phù hợp launch protocol. |
| `void start()` | **Không** | Tên entry method phải là `main`. |

**Mẹo kiểm tra:** với lỗi “no main method” hoặc compiler từ chối compact source, đối chiếu **signature và visibility** trước khi tìm lỗi classpath hoặc JVM.

## 8. Imports ngầm, phương thức phụ và trạng thái instance

Compact source của Java 25 cho phép khai báo **fields, methods, nested classes và interfaces** trực tiếp ngoài một explicit top-level class; compiler xem chúng là **members của implicit class**. Điều này rất phù hợp cho bài script/CLI ngắn mà không cần mọi helper method đều `static`.

### 8.1. File hoàn chỉnh `WordsReport.java` — không có dòng `import`

```java
String title = "Thống kê từ";

Map<String, Long> countWords(List<String> words) {
    return words.stream().collect(Collectors.groupingBy(
            Function.identity(),
            TreeMap::new,
            Collectors.counting()));
}

void main() {
    List<String> words = List.of("java", "compact", "java");
    Map<String, Long> counts = countWords(words);

    IO.println(title);
    IO.println(counts);

    if (!counts.equals(Map.of("compact", 1L, "java", 2L))) {
        throw new AssertionError("Wrong counts");
    }
}
```

Chạy:

```bash
java WordsReport.java
```

Output:

```text
Thống kê từ
{compact=1, java=2}
```

**Vì sao `List`, `Map`, `TreeMap`, `Function` và `Collectors` không cần import?** JDK 25 áp dụng **implicit module import `import module java.base;`** cho mỗi **compact compilation unit**; những public types được export từ các packages của `java.base` được đưa vào on-demand import scope. Ordinary class **không tự nhận toàn bộ implicit module import đó**.

### 8.2. `java.lang.IO` là class chuẩn, không phải static import

```java
void main() {
    IO.println("Đúng cú pháp JDK 25+");
    // println("Không có implicit static import"); // CỐ Ý SAI.
}
```

Đặt tên `IO.` rõ ràng là lựa chọn hiện hành. Nếu người dùng muốn gọi `println(...)` không qualifier, có thể **tự viết**:

```java
import static java.lang.IO.println;

void main() {
    println("Đã import static rõ ràng");
}
```

**Không coi `println(...)` tự được import là đặc tính final của compact source.** Các bản preview trước đây có thể có cơ chế console I/O khác, nhưng hướng dẫn Java 25/27 hiện hành dùng **`java.lang.IO`**; source-file mode chỉ là cách launch, **không tự bật một static import tùy tiện**.

### 8.3. Muốn truy cập API ngoài `java.base` vẫn phải import/configure

`java.sql.Date` thuộc **module `java.sql`**, không thuộc `java.base`. Ví dụ:

```java
import java.sql.Date;

void main() {
    Date date = Date.valueOf("2025-09-16");
    IO.println(date.toLocalDate());
}
```

Chạy trực tiếp với JDK 25 đầy đủ:

```bash
java SqlDateDemo.java
```

**Điều kiện:** nguồn trên được lưu dưới tên `SqlDateDemo.java`. `import java.sql.Date;` là **single-type import**, giúp chọn `java.sql.Date` rõ ràng và tránh trùng với `java.util.Date` được implicit module import từ `java.base`. Nếu dùng thư viện/module không nằm trong default module roots hoặc runtime image bị tối giản, phải cấu hình classpath/module path và module resolution tương ứng; `import` không tự thêm module vào runtime image.

### 8.4. Giới hạn của implicit class

Theo JEP 512 và Java Language Specification, implicitly declared class:

- Là một **final top-level class** trong **unnamed package**, thuộc **unnamed module**, với access không public.
- **Extends `Object`**, không khai báo interfaces bổ sung cho chính implicit class.
- Có **default zero-parameter constructor** được sinh ngầm; bạn **không được khai báo constructor riêng** cho implicit class.
- Có thể chứa **fields, methods, nested declarations** theo quy tắc class-member hợp lệ; **không** cho bạn viết một package declaration để gán implicit class vào named package.
- Phải có **ít nhất một launchable `main`**.
- Không thể được tham chiếu trực tiếp bằng source-level type name, cho nên thích hợp làm **program entry point**, không phải shared public type.

**Lưu ý về side effects:** instance field initialization vẫn chạy khi launcher tạo instance để gọi `main`. Đừng đặt network calls, ghi file hoặc truy cập secrets bất ngờ vào initializer chỉ vì chương trình ngắn. Các hàm helper cần rõ side effects, testable và sử dụng permission model phù hợp.

## 9. Đọc dữ liệu nhập bằng `java.lang.IO` và xử lý EOF

Trong những bài nhập môn, đôi khi input đến từ **bàn phím/standard input** thay vì command-line args. JDK 25 bổ sung class chuẩn **`java.lang.IO`** với các static methods:

| Method | Tác dụng | Chú ý |
|---|---|---|
| `IO.print(Object)` | In giá trị không tự xuống dòng. | Chỉ phục vụ console output đơn giản. |
| `IO.println(Object)` | In giá trị rồi xuống dòng. | Không thay hệ thống structured logging. |
| `IO.println()` | In dòng trống. | Tương tự thao tác console. |
| `IO.readln()` | Đọc một dòng từ `System.in`. | Trả `null` khi EOF đến mà không có dữ liệu. |
| `IO.readln(String prompt)` | In prompt rồi đọc một dòng. | Không tự xác thực input; có thể chờ vô hạn nếu người dùng không nhập. |

### 9.1. File hoàn chỉnh `AskName.java`

```java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null) {
        System.err.println("Đã hết dữ liệu nhập (EOF).");
        return;
    }

    name = name.strip();
    if (name.isEmpty()) {
        System.err.println("Tên không được để trống.");
        return;
    }

    IO.println("Xin chào, " + name + "!");
}
```

**Chạy tương tác:**

```bash
java AskName.java
```

Khi chương trình yêu cầu, nhập ví dụ `An` rồi nhấn Enter:

```text
Tên của bạn: An
Xin chào, An!
```

**Chạy không tương tác** (chuỗi ASCII nên an toàn với shell demo):

```bash
echo An | java AskName.java
```

Với input chuẩn, output có thể khác về cách terminal hiển thị prompt và dòng gõ, nhưng kết quả xử lý tên vẫn là `Xin chào, An!`. Lệnh `echo` hoạt động trên Bash và PowerShell cho ví dụ ASCII đơn giản; với dữ liệu Unicode/phức tạp trong CI, cần kiểm tra encoding của shell và nguồn dữ liệu.

### 9.2. Không trộn nhiều cơ chế đọc cùng `System.in`

Javadoc `java.lang.IO` cảnh báo: các method `readln` có thể **buffer nhiều bytes hơn mức cần cho dòng hiện tại**. Sau khi gọi `IO.readln`, việc tiếp tục dùng những cơ chế đọc khác trên `System.in` có **hành vi không được xác định rõ** theo contract này.

**Không viết:**

```java
// Không khuyến nghị trộn các readers trên cùng System.in:
// String first = IO.readln();
// Scanner scanner = new Scanner(System.in);
// String second = scanner.nextLine();
```

**Nên chọn một cơ chế đọc** và sử dụng nhất quán cho suốt vòng đời chương trình. Với parser phức tạp/cần stream dữ liệu, có thể dùng `BufferedReader` hoặc API thích hợp thay cho `IO`, nhưng đừng trộn với `IO.readln` trên cùng input source.

### 9.3. Chú ý đến EOF và đầu vào nhạy cảm

`IO.readln` có thể trả **`null`**, không phải luôn trả chuỗi rỗng. Chương trình cần kiểm tra `null` **trước khi gọi `strip()`/`isBlank()`**. Không dùng `IO.readln("Mật khẩu: ")` để thu mật khẩu thật rồi xem đó là input an toàn: terminal có thể hiển thị ký tự, logs có thể ghi lại, và dữ liệu vẫn cần được bảo vệ. Nếu nhập secrets tương tác, dùng cơ chế console phù hợp, quản lý retention và tránh hiển thị/echo thông tin.

## 10. Bài tập tổng hợp: `ReportCli.java` chạy được bằng cả hai chế độ

**Mục đích:** có một ví dụ lớn hơn `Hello` nhưng vẫn phù hợp compact source: đọc command-line arguments, kiểm tra dữ liệu, tính toán chính xác bằng `BigDecimal`, in kết quả deterministic và xác nhận compiled class chạy giống source-file mode. Đây là **bài tính tiền minh họa**, không phải hệ thống hóa đơn/tài chính production.

### 10.1. Đề bài

CLI nhận ba tham số:

```text
<sku> <quantity> <unit-price>
```

Ví dụ: `ITEM-1 3 19.50`. Business rule:

- `sku` không rỗng hoặc toàn khoảng trắng.
- `quantity` là integer từ **1 đến 1000**.
- `unit-price` là số thập phân **không âm**, tối đa hai chữ số sau dấu thập phân.
- `total = quantity × unit-price`, in hai chữ số thập phân.
- Khi input sai: in thông báo vào **stderr**, trả về **exit code 2**.

### 10.2. Mã nguồn hoàn chỉnh `ReportCli.java`

```java
record Receipt(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) { }

Receipt calculate(
        String sku, int quantity, BigDecimal unitPrice) {
    if (sku == null || sku.isBlank()) {
        throw new IllegalArgumentException("SKU is blank");
    }
    if (quantity < 1 || quantity > 1000) {
        throw new IllegalArgumentException("Quantity must be 1..1000");
    }
    if (unitPrice.signum() < 0 || unitPrice.scale() > 2) {
        throw new IllegalArgumentException(
                "Unit price must be nonnegative with at most 2 decimals");
    }

    BigDecimal normalized = unitPrice.setScale(2);
    BigDecimal total = normalized
            .multiply(BigDecimal.valueOf(quantity))
            .setScale(2);

    return new Receipt(sku.strip(), quantity, normalized, total);
}

void main(String[] args) {
    if (args.length != 3) {
        System.err.println(
                "Usage: java ReportCli.java <sku> <quantity> <price>");
        System.exit(2);
        return;
    }

    try {
        int quantity = Integer.parseInt(args[1]);
        BigDecimal unitPrice = new BigDecimal(args[2]);
        Receipt report = calculate(args[0], quantity, unitPrice);

        IO.println("SKU: " + report.sku());
        IO.println("Quantity: " + report.quantity());
        IO.println("Unit price: " + report.unitPrice());
        IO.println("Total: " + report.total());
    } catch (IllegalArgumentException error) {
        System.err.println("Invalid input: " + error.getMessage());
        System.exit(2);
    }
}
```

**Chú ý:** `NumberFormatException` **kế thừa `IllegalArgumentException`**, nên đoạn `catch (IllegalArgumentException error)` trong chương trình đầy đủ đã bắt được **cả lỗi chuyển chuỗi thành số lẫn lỗi validation nghiệp vụ**. Không viết `catch (NumberFormatException | IllegalArgumentException)` vì multi-catch không được chứa hai alternatives có quan hệ cha–con. **Source ở trên đã dùng `catch` hợp lệ và có thể copy trực tiếp.**

### 10.3. Chạy trực tiếp (source-file mode)

Đứng trong thư mục chứa `ReportCli.java`:

```bash
java ReportCli.java ITEM-1 3 19.50
```

Đầu ra:

```text
SKU: ITEM-1
Quantity: 3
Unit price: 19.50
Total: 58.50
```

### 10.4. Biên dịch tường minh và chạy classfile

**Bash:**

```bash
mkdir -p out
javac --release 25 -d out ReportCli.java
java -cp out ReportCli ITEM-1 3 19.50
```

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
javac --release 25 -d out ReportCli.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
java -cp out ReportCli ITEM-1 3 19.50
if ($LASTEXITCODE -ne 0) { throw "java failed" }
```

Đầu ra giống mục 10.3, vì **cùng một source và business logic**. Output `out/` thường gồm:

```text
out/
  ReportCli.class
  ReportCli$Receipt.class
```

Vì sao có **hai class files**? `Receipt` là một **nested record declaration** ở cấp member của implicitly declared class; nó cũng cần representation JVM riêng. Compiler có thể tạo các file hỗ trợ khác tùy implementation; điều cần hiểu là **một source không nhất thiết chỉ tạo một `.class`**, nhất là khi có nested types.

### 10.5. So sánh âm tính: input không hợp lệ

```bash
java ReportCli.java ITEM-1 0 19.50
java ReportCli.java ITEM-1 3 -1.00
java ReportCli.java ITEM-1 3 19.999
java ReportCli.java ITEM-1 not-int 19.50
java ReportCli.java "" 3 19.50
```

Mỗi dòng là **negative test** và nên nhận **exit code 2** cùng thông báo phù hợp. Đổi sang class-file mode bằng:

```bash
java -cp out ReportCli ITEM-1 0 19.50
```

và kiểm tra lỗi **tương đương**. Đừng so byte-for-byte toàn bộ stderr của từng JDK nếu error message phụ thuộc version/JVM; hãy assert **exit code, error category và business response**.

### 10.6. Kiến thức rút ra

- Dù không khai báo top-level class, source vẫn có **helper method `calculate`**, record `Receipt` và input validation đầy đủ.
- `BigDecimal` và `List`/`String` đến từ `java.base` nên usable nhờ implicit module import.
- Số tiền được tạo từ **chuỗi `"19.50"`**, không đi qua `double` gây sai số nhị phân không cần thiết.
- Chỉ nhận số thập phân có scale tối đa hai chữ số; nghiệp vụ tiền tệ thật còn cần **currency, rounding, tax, overflow/range, authorization và audit**.
- Chạy source mode và compiled mode **phải cho cùng kết quả ứng dụng**, nhưng artifact/lifecycle khác nhau.

## 11. Từ một file script tới ứng dụng có cấu trúc

Compact source files hỗ trợ **learning/programming in the small**: một entry point ngắn, helper methods, fields và nested types, không cần khai báo class ở dòng đầu tiên. Khi nhu cầu phát triển, việc dùng **explicit named classes/packages/modules** thường giúp quản lý code và testing tốt hơn.

### 11.1. Viết lại `Hello.java` thành ordinary class

**Bản compact:**

```java
String greeting() {
    return "Xin chào!";
}

void main() {
    IO.println(greeting());
}
```

**Bản ordinary class `HelloApp.java`:**

```java
public final class HelloApp {
    String greeting() {
        return "Xin chào!";
    }

    void main() {
        IO.println(greeting());
    }
}
```

Từ JDK 25, **instance main method** vẫn có thể là entry point của **ordinary class**, không riêng compact source. Chạy:

```bash
javac --release 25 HelloApp.java
java HelloApp
```

Điều thay đổi là bạn **có explicit type `HelloApp`** để tổ chức source, thêm package, tests hoặc các hợp đồng khác. Mã không trở thành “một ngôn ngữ Java khác” khi chuyển từ compact sang ordinary.

### 11.2. Biên dịch class thành thư mục theo package

Khi cần package:

```java
package example.app;

public final class HelloApp {
    public static void main(String[] args) {
        System.out.println("Hello app");
    }
}
```

Lưu dưới **`src/example/app/HelloApp.java`** và chạy:

```bash
mkdir -p out
javac --release 25 -d out src/example/app/HelloApp.java
java -cp out example.app.HelloApp
```

Đây là **ordinary source** có named package; dùng **fully qualified class name** `example.app.HelloApp` khi launch compiled binary. Khác với implicitly declared class của compact source, kiểu `HelloApp` trong package `example.app` giờ có **source-level name dùng được** bởi mã khác có quyền truy cập.

**Đừng thêm dòng `package example.app;` vào chính compact file `Hello.java` rồi mong nó vẫn là implicit-class compact compilation unit.** Compact compilation units thuộc unnamed package theo JLS; khi cần package, viết ordinary class.

### 11.3. Khi nào nên chuyển cấu trúc?

| Tình huống | Compact source | Ordinary class/package/module |
|---|---|---|
| Demo 10–100 dòng, ví dụ sách học, thử API | **Rất phù hợp**. | Có thể quá nhiều boilerplate. |
| CLI cá nhân dùng vài helpers | **Phù hợp** nếu hiểu args, I/O và lỗi. | Dùng nếu cần nhiều file và tests rộng. |
| Thư viện public/API có `javadoc` và binary compatibility | **Không phù hợp làm public type**. | **Ưu tiên** explicit types/packages và API contract. |
| Service có DI, bảo mật, build multi-module, deployments | Chỉ hợp cho prototype/một số entry point rất nhỏ. | **Ưu tiên** kiến trúc rõ và lifecycle tests. |
| Artifact cần main class stable trong manifest/package | Dùng được khi đã kiểm thử toolchain, nhưng implicit class name là implementation detail. | **Ưu tiên** explicit class để giảm mơ hồ. |
| Bài Java 25 giới thiệu `List` mà chưa cần packages | **Có**, implicit module import `java.base`. | Ordinary source phải import `List` tường minh/module import. |

**Nguyên tắc:** chuyển từ compact source sang ordinary class khi **mức phức tạp của hệ thống** đòi hỏi, không vì compact source là “đồ chơi” hay vì class syntax luôn tốt hơn. Đối tượng được chia sẻ, cấu hình module, bảo mật/authorization và testability mới là lý do thực sự.

## 12. Bảng lỗi thường gặp khi chạy source và classfile

| Triệu chứng / lệnh | Nguyên nhân | Cách sửa |
|---|---|---|
| `java Hello.java` báo file không tồn tại | CWD sai, file đặt ở thư mục khác hoặc đuôi thực là `.txt`. | `cd` tới đúng thư mục, dùng đúng path và `.java`. |
| `javac --release 25` báo invalid/unsupported source release | `javac` thuộc JDK cũ. | Nâng đúng **JDK 25+**, kiểm tra `javac -version`. |
| `void main()` ở JDK 21 bị từ chối | Cú pháp compact source chưa final/không được hỗ trợ ở baseline cũ. | Học bằng JDK 25+, hoặc dùng ordinary `public static void main` nếu phải giữ Java 21. |
| `IO.println` không tìm được `IO` | Runtime/compiler quá cũ hoặc source target cũ hơn Java 25. | Dùng `java.lang.IO` của JDK 25+, hoặc `System.out.println` ở Java cũ. |
| Gọi `println(...)` không có `IO.` bị lỗi | Static methods của `IO` **không** được implicit static-import. | `IO.println(...)` hoặc `import static java.lang.IO.println;`. |
| `javac` thành công nhưng `java Hello` báo không tìm được class | File `Hello.class` không nằm trong classpath. | Dùng `java -cp out Hello` nếu build với `-d out`. |
| `java Hello.class` báo lỗi | Launcher cần **class name**, không phải file `.class`. | Viết `java Hello` hoặc `java -cp out Hello`. |
| `java Hello` in output cũ sau khi sửa `Hello.java` | `Hello.class` **chưa biên dịch lại**. | Chạy `javac` mới hoặc `java Hello.java` cho source mới. |
| `java Hello.java` không tạo file `Hello.class` | Source-file mode biên dịch **trong memory**, không xuất classfile mặc định. | Dùng `javac Hello.java` nếu cần file artifact. |
| `java -cp out Hello` thất bại dù `Hello.java` tồn tại | `out/` không có compiled class hoặc không đúng tên. | Biên dịch `javac --release 25 -d out Hello.java`, kiểm tra output. |
| `java --release 25 Hello.java` báo unknown option | `java` launcher dùng `--source`, `javac` dùng `--release`. | `java --source 25 Hello.java` hoặc `javac --release 25`. |
| Chạy `ArgsDemo.java` thiếu tham số | Code index `args` nhưng CLI không truyền đủ. | Kiểm tra `args.length` và usage message trước khi truy cập. |
| `Integer.parseInt` ném lỗi | Input không phải integer hoặc out of range. | Bắt `NumberFormatException` và trả exit code phù hợp. |
| `IO.readln()` trả `null` | Standard input đến EOF. | Kiểm tra `null` trước khi thao tác chuỗi. |
| Classfile target Java 25 không chạy trên JDK 21 | Classfile major **69** không được JVM cũ hỗ trợ. | Chọn runtime tối thiểu 25 hoặc giữ source/API tương thích JDK 21. |
| Thêm `package` vào compact source rồi bị lỗi | Compact compilation unit thuộc unnamed package. | Dùng ordinary named class nếu cần package. |
| Tham chiếu `new Hello()` từ Java source khác thất bại | Implicitly declared class không có source-level name có thể tham chiếu. | Tạo explicit named class để chia sẻ. |
| `javadoc` không xuất public docs cho implicit class | Implicit class không định nghĩa public reusable API. | Dùng ordinary explicit class khi cần public API docs. |
| `java Hello.java` không chạy annotation processor như build Gradle | Source-file mode **không thay đầy đủ build pipeline**, annotation processing bị vô hiệu theo launcher contract. | Build thông qua `javac`/Maven/Gradle nếu cần processors và generated sources. |

### Phân biệt lỗi theo giai đoạn

```text
java Hello.java                 javac Hello.java && java Hello
     |                                  |
     v                                  v
Source-file mode                      Compile step
  parse/source/API errors  <--------- compiler diagnostics
     |                                  |
     v                                  v
  in-memory class                  persistent Hello.class
     |                                  |
     v                                  v
  JVM execute                       JVM class loading
     |                                  |
 runtime exceptions              classpath/version/errors
```

Với bất kỳ lỗi nào, ghi lại **command đầy đủ**, `java -version`/`javac -version`, thư mục làm việc, nội dung args đã được **ẩn secrets**, output path và stderr. Không tắt kiểm tra JDK/loại bỏ lỗi bằng cờ “magic” rồi bỏ qua nguyên nhân.

## 13. Tích hợp kiểm thử source-file mode và compiled mode

Một dự án dùng compact source trong CI không nên chỉ kiểm tra “file `Hello.java` in ra đúng”. Cần kiểm tra **mỗi bước của pipeline**: cú pháp/API, input/output, binary target, phiên bản runtime và khả năng chạy lại artifact mà không cần source.

### 13.1. Ma trận nghiệm thu

| Test | Lệnh trọng tâm | Điều kiện đạt |
|---|---|---|
| **S1: chạy source** | `java Hello.java` | In đúng câu chào; không cần bước `javac` tường minh. |
| **S2: không xuất class** | Chạy S1 trong thư mục **mới, sạch** rồi kiểm tra filesystem. | Source-file mode không tạo `Hello.class` ở đĩa như sản phẩm `javac`. |
| **C1: build bytecode** | `javac --release 25 Hello.java` | Có `Hello.class` và exit code 0. |
| **C2: chạy binary** | `java Hello` | Cùng behavior với source-file mode. |
| **C3: tách build output** | `javac --release 25 -d out Hello.java`, `java -cp out Hello` | Chạy đúng khi classpath trỏ vào `out`. |
| **C4: class-file major** | `javap -classpath out -verbose Hello` | Target 25 tạo major **69**. |
| **A1: CLI arguments** | `java ArgsDemo.java Java 3` và `java ArgsDemo Java 3` | Ba dòng output giống nhau; binary đã được biên dịch trước. |
| **A2: CLI invalid input** | `java ArgsDemo.java Java xxx` | Stderr rõ và **exit code 2**. |
| **M1: overload `main`** | `java MainChoice.java a b` và không args | Launcher ưu tiên `main(String[])` ở cả hai trường hợp. |
| **I1: implicit imports** | `java WordsReport.java` | `List/Map/Collectors` dùng được từ `java.base` mà không explicit import. |
| **I2: `IO` class** | `java AskName.java` | Đọc input line, xử lý EOF và blank name đúng. |
| **R1: báo cáo** | `java ReportCli.java ITEM-1 3 19.50` | Tổng **58.50**, in đúng SKU/quantity/price. |
| **R2: binary báo cáo** | `javac --release 25 -d out ReportCli.java` rồi `java -cp out ReportCli ...` | Cùng kết quả với R1; nested record có classfile riêng. |
| **V1: JDK 27 target 25** | Dùng `javac` JDK 27 với `--release 25` | Source hợp lệ, bytecode major **69**. |
| **V2: runtime 25** | Chạy classfile target 25 trên JDK 25 thật | Không phụ thuộc vô tình vào API JDK 27. |
| **N1: no main** | File compact thiếu launchable `main` | Compiler từ chối hoặc launcher báo lỗi phù hợp. |
| **N2: wrong classpath** | Chạy `java -cp missing Hello` | Lỗi class loading rõ, phân biệt với compiler. |
| **N3: stale class** | Sửa source rồi chỉ chạy `java Hello` | Xác định artifact chưa được build lại; `java Hello.java` dùng nội dung mới. |

### 13.2. So sánh output giữa hai đường thực thi

**Bash**, sau khi có `Hello.java`:

```bash
mkdir -p out
java Hello.java > direct.txt
javac --release 25 -d out Hello.java
java -cp out Hello > compiled.txt
diff -u direct.txt compiled.txt
```

Nếu `diff` không có khác biệt, stdout hai đường đi là giống nhau. Trong **CI thực**, kiểm tra exit codes của từng lệnh, không chỉ diff. Các file `direct.txt` và `compiled.txt` là **artifacts mà người học tạo trong thư mục thực hành**, không phải tệp Worker lưu vào module Knowledge.

**PowerShell**:

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
$direct = & java Hello.java
if ($LASTEXITCODE -ne 0) { throw "direct run failed" }

javac --release 25 -d out Hello.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

$compiled = & java -cp out Hello
if ($LASTEXITCODE -ne 0) { throw "compiled run failed" }

if (($direct -join [Environment]::NewLine) -ne
        ($compiled -join [Environment]::NewLine)) {
    throw "Different stdout between direct and compiled modes"
}
Write-Output "PASS: direct output equals compiled output"
```

**Lưu ý:** `Hello` chỉ in một dòng nên phép so sánh trên đủ đơn giản. Với CLI lớn, cần kiểm tra stderr, exit codes, locale/encoding, dòng trống và nhiều arguments. Không so timestamp, random UUID hoặc các kết quả không xác định bằng string equality nếu hai lần chạy độc lập.

### 13.3. Positive và negative tests phải tách nhau

Không đưa `BadMain.java`, `MissingMain.java` hoặc các file cố ý lỗi vào glob `javac *.java` của build chính, nếu không mọi bài thực hành đúng đều bị chặn. Có thể tách:

```text
practice/
  positive/
    Hello.java
    ArgsDemo.java
    WordsReport.java
    ReportCli.java
  negative/
    MissingMain.java
    BadSignature.java
  out/
```

Đây là cấu trúc gợi ý. **Negative compiler tests** đạt khi compiler từ chối **đúng nguyên nhân**, không phải chỉ vì lệnh shell không tìm thấy file.

### 13.4. Source-file mode không thay thế toàn bộ build tool

Theo tài liệu launcher JDK 27, source-file mode:

- Biên dịch source **trong bộ nhớ**, thuận tiện để chạy trực tiếp.
- Xử lý lựa chọn environment như classpath/module path từ command trước tên file.
- **Không vận hành đầy đủ annotation processing** như bước build với `javac`/Maven/Gradle; quy trình source-file mode **tắt annotation processing** theo launcher contract.
- Không thay thế **unit/integration tests, resource packaging, code generation, dependency locking, SBOM, signing, vulnerability scanning**.

Với dự án cần artifacts chạy lại trên máy khác, **biên dịch tường minh**, kiểm tra runtime version và đóng gói bằng công cụ có thể tái lập. `java Hello.java` là công cụ nhanh và đúng về mặt ngôn ngữ, nhưng không tự là hệ thống phân phối production.

## 14. Bảo mật, hiệu năng và vận hành

### 14.1. Chạy source là thực thi code, không phải sandbox

Một file `.java` có thể **đọc file, gọi network, chạy process, truy cập biến môi trường**, tùy quyền của tiến trình Java. Lệnh `java unknown.java` **không cô lập nội dung không tin cậy** chỉ vì compiler chạy trong memory:

- Không chạy `.java` từ website/email/gist chưa kiểm chứng.
- Không chạy demo không tin cậy với quyền administrator/root hoặc môi trường chứa secrets.
- Dùng môi trường cô lập với filesystem/network/tài nguyên bị giới hạn theo chính sách tổ chức.
- Kiểm tra third-party dependencies và native libraries nếu app dùng classpath/module path bên ngoài.

**Compact source giảm boilerplate, không làm code tự an toàn hơn.**

### 14.2. CLI arguments và thông tin nhạy cảm

Arguments có thể lộ trong **process listings, shell history hoặc CI logs** tùy OS/công cụ. Không đặt mật khẩu, API token hoặc private key trực tiếp trong command-line args; dùng secret management phù hợp và không in secrets vào stdout/stderr. `ReportCli.java` chỉ nhận dữ liệu giả lập.

### 14.3. Không suy hiệu năng từ hình thức chạy

| Nhận định | Đúng/sai? | Lý do |
|---|---|---|
| “`java Hello.java` không biên dịch.” | **Sai.** | Compiler chạy trong source-file mode. |
| “`javac` trước thì mọi lần chạy đều nhanh hơn đáng kể.” | **Không đủ căn cứ.** | Loại compile lúc launch, nhưng startup/JIT/workload vẫn chi phối. |
| “Compact source làm thuật toán chạy nhanh hơn.” | **Sai.** | Chủ yếu giảm boilerplate trong source. |
| “`-d out` làm chương trình nhanh hơn.” | **Sai về nguyên nhân.** | Chỉ thay thư mục xuất class files. |
| “Một lần đo `Hello` đủ kết luận tốc độ hai chế độ.” | **Không.** | Cần nhiều mẫu, tách compile, startup và thời gian chạy. |

Nếu CLI được chạy nhiều lần liên tục, biên dịch một lần thành `.class` có thể tránh chi phí compile lặp lại. Tuy nhiên không công bố hệ số tăng tốc cố định nếu chưa đo trong điều kiện đại diện.

### 14.4. Encoding, locale và tài nguyên

Với source chứa tiếng Việt, nên lưu UTF-8 và có thể compile:

```bash
javac -encoding UTF-8 --release 25 Hello.java
```

Terminal/font/OS code page cũng có thể ảnh hưởng output Unicode, kể cả khi source đúng. Nếu hiển thị ký tự lạ, kiểm tra encoding ở cả input, output và console.

Với CLI có file/network I/O, vẫn cần **timeouts, size limits, input validation, try-with-resources, exit codes, observability và resource cleanup**. Một file ngắn có thể gây leaks/side effects như chương trình lớn.

### 14.5. API public nên có explicit named types

Implicit class **không được đặt tên trong Java source** và không phù hợp để export như public reusable API. Javadoc JDK 25 cũng nêu rằng implicit class không định nghĩa API công khai như explicit classes. Khi cần library/SDK, dùng named packages/classes, public contracts và binary compatibility tests, thay vì phát hành tên binary của compact source như một cam kết lâu dài.

## 15. Bài tập luyện tay, ma trận chấm điểm và câu hỏi ôn tập

### 15.1. Bài A — Chạy file source rồi tạo classfile

Tạo `Hello.java` như mục 3. Ghi lại kết quả từng bước:

1. Kiểm tra thư mục thực hành **chưa có `Hello.class`**.
2. Chạy `java Hello.java`, xác minh đúng dòng xin chào.
3. Kiểm tra **chưa có classfile do lần chạy source-file mode tạo**.
4. Chạy `javac --release 25 Hello.java`.
5. Xác minh có `Hello.class`.
6. Chạy `java Hello`, so sánh output với bước 2.
7. Chạy `javap -verbose Hello`, tìm **major version 69**.

**Đạt:** giải thích được vì sao **`java Hello.java` và `java Hello` không đồng nghĩa**, dù ban đầu output giống nhau.

### 15.2. Bài B — Chạy từ output directory

Biên dịch:

```bash
# Tạo out trước khi chạy -d.
javac --release 25 -d out Hello.java
java -cp out Hello
```

**Yêu cầu:** thử bỏ `-cp out` trong một thư mục **không có `Hello.class` cũ**, rồi giải thích lỗi. Thêm lại `-cp out`, dùng `javap -classpath out -p -c Hello` và mô tả **default constructor** cùng instance `main`.

**Đạt:** biết classpath là một input của launcher/`javap`, không phải “JVM tự biết thư mục output”.

### 15.3. Bài C — Dự đoán khi thay đổi source

Sau khi biên dịch `Hello.java`, sửa chuỗi output trong `Hello.java` thành nội dung mới **nhưng chưa biên dịch lại**.

| Lệnh | Nội dung chạy? |
|---|---|
| `java Hello.java` | **Source vừa sửa**. |
| `java Hello` | **Binary từ lần biên dịch trước**. |
| `javac --release 25 Hello.java` rồi `java Hello` | **Binary mới**, phản ánh source vừa sửa. |

**Đạt:** không nhầm vấn đề stale artifacts với cache JVM hay lỗi JDK.

### 15.4. Bài D — Dùng tham số dòng lệnh

Từ `ArgsDemo.java` ở mục 6:

1. Chạy `java ArgsDemo.java Java 3`, phải có ba dòng.
2. Chạy `java ArgsDemo.java "Hello World" 2`, phải có hai dòng.
3. Chạy `java ArgsDemo.java Java 0` và `java ArgsDemo.java Java x`, phải lỗi có kiểm soát.
4. Biên dịch `javac --release 25 ArgsDemo.java` và chạy lại với `java ArgsDemo ...`.
5. Kiểm tra exit code và stderr; không chỉ nhìn stdout.

**Đạt:** giải thích được arguments đặt **sau** tên file/tên class, còn JVM options đặt **trước** target.

### 15.5. Bài E — Chọn `main` theo chữ ký

Tạo `MainChoice.java` trong mục 7. Giải thích vì sao **`void main(String[] args)` được chọn** ngay cả khi không truyền tham số. Thay cả hai `main` bằng **chỉ `void main()`**, chạy lại và so sánh. Sau đó thử thay `void main()` bằng `int main()` trong một file thí nghiệm riêng và dự đoán compiler/launcher báo lỗi gì.

**Đạt:** biết quy tắc **ưu tiên `main(String[])`**, không nhầm “có zero command-line arguments” với “chọn zero-parameter main”.

### 15.6. Bài F — Input line và EOF

Từ `AskName.java`:

1. Chạy tương tác, nhập tên hợp lệ.
2. Thử một dòng trống.
3. Chuyển EOF (trong shell phù hợp) và xem code xử lý `null`.
4. Giải thích vì sao không nên mở thêm `Scanner(System.in)` sau lần gọi `IO.readln`.
5. Viết một phiên bản dùng chỉ `BufferedReader` thay cho `IO` và so semantics.

**Đạt:** không gây `NullPointerException` khi EOF, không trộn hai readers trên một nguồn input.

### 15.7. Bài G — Tính tiền và kiểm tra dữ liệu

Chạy `ReportCli.java` ở mục 10 với:

```text
ITEM-1 3 19.50     -> Total: 58.50
ITEM-2 5 0         -> Total: 0.00
ITEM-3 1 0.99      -> Total: 0.99
ITEM-4 0 19.50     -> Error, exit code 2
ITEM-5 2 19.999    -> Error, exit code 2
ITEM-6 x 19.50     -> Error, exit code 2
```

Hãy so sánh kết quả **source mode** với **compiled mode**, rồi dùng `javap` kiểm tra các file `ReportCli.class` và `ReportCli$Receipt.class` nếu compiler JDK hiện tại sinh theo tên đó.

**Đạt:** hiểu một compact source có thể tạo **nhiều class files** khi khai báo nested record; kiểm thử exit code và dữ liệu thay vì chỉ kiểm tra có text output.

### 15.8. Bài H — Chuyển chương trình gọn thành ordinary class

Chuyển `WordsReport.java` thành:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class WordsReportApp {
    // Đưa field, helper và main từ compact source vào đây.
    // Có thể giữ instance main trên JDK 25+.
}
```

Đây là **khung bài tập**, không phải source chạy độc lập. Mục tiêu:

- Ghi imports rõ ràng vì ordinary class không được implicit module import toàn `java.base`.
- Giữ phép kiểm tra count map và output như cũ.
- Biên dịch `javac --release 25 WordsReportApp.java`, chạy `java WordsReportApp`.
- Nếu cần package, chuyển sang `src/example/app/WordsReportApp.java` và launch bằng **fully qualified name**.

**Đạt:** không phụ thuộc tên implicit class khi bắt đầu phát triển API/phân phối lớn hơn.

### 15.9. Câu hỏi tự đánh giá

1. `java Hello.java` vào **source-file mode** hay class-file mode?
2. Source-file mode có biên dịch Java không? Output classfile có được ghi ra đĩa mặc định không?
3. `javac --release 25 Hello.java` có tạo artifact nào?
4. Vì sao `java Hello.class` không tương đương `java Hello`?
5. Sau `javac --release 25 -d out Hello.java`, launcher nào đúng để chạy?
6. Sửa `Hello.java` rồi chạy `java Hello` mà thấy output cũ thì nguyên nhân thường là gì?
7. Compact source ở Java 23 là final hay preview? Khi nào trở thành final?
8. Có cần `--enable-preview` để chạy `void main()` trong compact source ở JDK 25/27 không?
9. `IO.println` thuộc package nào trên JDK 25? Có thể viết `println(...)` không qualifier mặc định không?
10. Vì sao trong compact source dùng `List`/`Map` mà không khai báo imports?
11. Ordinary class ở JDK 25 có tự import toàn module `java.base` như compact source không?
12. `void main(String[] args)` có phải `static` hoặc `public` không?
13. Nếu tồn tại cả `main()` và `main(String[])`, method nào được ưu tiên?
14. Tại sao launcher có thể chạy instance method `main`?
15. Tên `Hello` trong `Hello.class` có phải Java source-level name hợp lệ để class khác `new Hello()` không?
16. Một file compact có nested `record Receipt` sẽ tạo một hay nhiều `.class`?
17. `javap -verbose` giúp phân biệt major **69** và **71** ra sao?
18. Vì sao `java --source 25 Hello.java` trên JDK 27 vẫn không có nghĩa “chạy bằng JVM 25”?
19. `java --release 25 Hello.java` có phải đúng launcher syntax không?
20. `IO.readln` có thể trả `null` trong trường hợp nào?
21. Vì sao không nên dùng `IO.readln` rồi đọc tiếp `System.in` qua một reader khác?
22. Vì sao chạy source không được xem là sandbox cho code tải từ Internet?
23. Chạy file `.java` trực tiếp có thay Maven/Gradle annotation processing và dependency management không?
24. Khi cần public reusable library API, nên dùng compact implicit class hay ordinary named class?

### 15.10. Đáp án định hướng

| Câu | Trả lời trọng tâm |
|---|---|
| **1–3** | Source-file mode biên dịch **trong bộ nhớ**; `javac` tạo `.class` persistent. |
| **4–6** | Launcher class mode nhận **binary class name**; `-cp out` khi build với `-d out`; stale class cần compile lại. |
| **7–9** | Java 23 preview JEP 477, final JDK 25 JEP 512; không preview flag; `java.lang.IO`, static methods không implicit static-import. |
| **10–11** | Compact source implicit `import module java.base;`; ordinary class không tự có module import đó. |
| **12–14** | Instance main được hỗ trợ; nếu có cả hai, chọn `main(String[])`, launcher tạo instance cho nonstatic method. |
| **15–16** | Implicit class name do host/compiler quyết định, không là source-level type để tham chiếu; nested record có classfile riêng. |
| **17–19** | 69 = Java 25, 71 = Java 27; `--source` thuộc launcher, `--release` thuộc `javac`; target source không đổi JVM. |
| **20–21** | EOF → `null`; reader có thể buffer nhiều bytes, không trộn cùng `System.in`. |
| **22–24** | Source execution có quyền tiến trình, không sandbox/build pipeline; public API nên dùng explicit named classes. |

### 15.11. Tiêu chí đánh giá bài học

| Tiêu chí | Chưa đạt | Đạt | Tốt |
|---|---|---|---|
| **Hai chế độ chạy** | Không phân biệt `java Hello.java`/`java Hello`. | Chạy cả hai và giải thích khác output artifact. | Chỉ ra lỗi stale class và classpath. |
| **Class file** | Không biết vị trí `.class`. | Dùng `javac -d` và `javap`. | Giải thích major version/implicit name/nested record. |
| **Input** | Không kiểm tra args/EOF. | Có error path, exit code, validation. | Tách stdout/stderr, không log secrets, có negative tests. |
| **Phiên bản JDK** | Dùng preview cũ ở JDK 25. | Biết JEP 512 final, không cần preview. | Build `--release 25` trên JDK 27 và test runtime 25 thật. |
| **Thiết kế** | Dùng implicit class như public API. | Chọn compact cho chương trình nhỏ. | Biết thời điểm chuyển sang named packages/modules. |

## 16. Nguồn chính thức và tổng kết

### 16.1. Lộ trình phát triển tính năng

- [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): **JDK 23**, nguồn gốc những ví dụ compact/implicit class.
- [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): **JDK 24**, tiếp tục thử nghiệm ngôn ngữ.
- [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): **JDK 25**, chính thức hóa cú pháp và quy tắc launchable main.
- [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): **JDK 25**, căn cứ cho implicit module import `java.base` trong compact source files.

### 16.2. Hướng dẫn Java và đặc tả ngôn ngữ

- [Oracle — Compact Source Files and Instance Main Methods, JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): ví dụ **`java HelloWorld.java`**, **`javac HelloWorld.java; java HelloWorld`**, quy tắc chọn main, implicit class và `IO`.
- [Oracle — Compact Source Files and Instance Main Methods, JDK 27](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html): xác nhận tính năng final tiếp tục được hỗ trợ trong JDK hiện hành.
- [JLS Java SE 25 — `7.3 Compilation Units`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): compact compilation unit và implicit import `java.base`.
- [JLS Java SE 25 — `8.1.8 Implicitly Declared Classes`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8): final class, unnamed package, implicit constructor, source naming restrictions.
- [JLS Java SE 25 — `12.1.4 Invoke a main Method`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): lựa chọn launchable instance/static `main`, ưu tiên `String[]`.
- [Oracle — `java.lang.IO` API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): `print`, `println`, `readln`, EOF và cảnh báo không trộn `System.in` readers.

### 16.3. Các công cụ biên dịch và quan sát

- [Oracle — `java` Launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `java Hello.java` chọn **source-file mode**, `--source`, arguments và compiler in-memory.
- [Oracle — `java` Launcher, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): source-file mode hiện hành, classpath/module path options, annotations processing và launcher behavior.
- [Oracle — `javac` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `-encoding`, `-d` và class-file outputs.
- [Oracle — `javap` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): `-p`, `-c`, `-verbose` và `-classpath` để inspect compiled classes.
- [Oracle — JVM Class File Format, Java SE 25](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): cấu trúc `.class` và major/minor versions.
- [Oracle — Java Language Changes JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): mốc compact source files/instance main không còn preview.

### 16.4. Bốn nguyên tắc cần ghi nhớ

**Một — Java vẫn biên dịch:** `java Hello.java` sử dụng compiler **trong bộ nhớ** rồi chạy; `javac Hello.java` sinh **`Hello.class` trên đĩa**. Hai cách có thể cho cùng output, nhưng **artifact và quy trình build** khác nhau.

**Hai — Tên launch không phải public type:** JDK thường chọn `Hello` từ tên file làm implicit binary name, nhưng **Java source không được tham chiếu implicit class bằng tên đó**. Khi xây thư viện/API công khai, chuyển sang explicit named class.

**Ba — Tính năng hiện hành đã final:** compact source files, instance main methods và `java.lang.IO` chính thức từ **JDK 25**. Không sao chép tutorial preview JDK 23/24, không thêm `--enable-preview` vô cớ và không dùng cú pháp `java.io.IO`/`println` không qualifier kiểu preview cũ.

**Bốn — Kiểm chứng cả hai đường:** dùng **source-file mode** cho thử nghiệm nhanh, **`javac --release 25` + classpath** cho artifact có thể tái sử dụng; kiểm tra **`javap`, arguments, EOF, exit code, binary version và stale build** trước khi chuyển lên CI/production.

**Kết luận:** Chương trình gọn cho phép học và viết Java hiện đại với ít ceremony hơn, nhưng **không làm mất cơ chế classfile/JVM của Java**. Biết chính xác khi nào launcher biên dịch ngầm, khi nào compiler ghi `.class` và làm sao chạy đúng artifact là nền tảng để chuyển từ demo nhỏ sang ứng dụng có thể kiểm thử, bảo trì và triển khai tin cậy.
