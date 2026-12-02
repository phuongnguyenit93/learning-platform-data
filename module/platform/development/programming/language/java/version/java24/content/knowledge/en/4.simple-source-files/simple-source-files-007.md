# Chuyển chương trình nhỏ thành lớp tường minh có package

## 1. Vì sao cần chuyển từ simple/compact source file?

Java hỗ trợ viết chương trình rất ngắn mà không phải khai báo lớp tường minh. Ví dụ, một tệp nguồn có thể chứa trực tiếp phương thức `void main()`, các trường dữ liệu và phương thức trợ giúp. Trình biên dịch tạo một **lớp khai báo ngầm** (*implicitly declared class*) cho toàn bộ nội dung đó. Cách viết này phù hợp để học Java, trình diễn thuật toán, làm công cụ thử nghiệm hoặc viết tiện ích nhỏ.

Khi chương trình bắt đầu có nhiều tệp, cần được gọi từ ứng dụng khác, cần public API, tổ chức kiểm thử hoặc đóng gói thành JAR/service, ta thường muốn chuyển thành **lớp có tên tường minh trong một named package**. Đây là thay đổi về cấu trúc mã nguồn; phép tính và kết quả nghiệp vụ cần được giữ nguyên.

**Phải phân biệt mốc phiên bản:**

| Mốc JDK | Tên tính năng | Trạng thái và cách dùng |
| --- | --- | --- |
| **Java 24** | *Simple Source Files and Instance Main Methods*, [JEP 495](https://openjdk.org/jeps/495) | **Preview lần thứ tư**. Tệp dùng cú pháp khai báo lớp ngầm cần bật `--enable-preview` khi biên dịch/chạy bằng JDK 24. |
| **Java 25 LTS** | *Compact Source Files and Instance Main Methods*, [JEP 512](https://openjdk.org/jeps/512) | **Đã final**, không cần `--enable-preview`. Đây là tên và trạng thái phù hợp khi mô tả chương trình nhỏ trên JDK hiện hành. |
| **Java 26–27** | *Compact Source Files and Instance Main Methods* | Tiếp tục là cú pháp chuẩn, có thể dùng bình thường. Các ví dụ dùng tính năng final của JDK 25 áp dụng được trên JDK mới hơn. |

**Mốc cập nhật: 29/11/2026.** Bài học nằm trong module `JAVA_VERSION_JAVA24`, nhưng ưu tiên kết quả chuyển đổi có thể dùng trên **JDK 25 LTS hoặc JDK 27**, thay vì buộc ứng dụng mới phụ thuộc vào preview lịch sử của Java 24. Nếu chỉ cần một `main` chuẩn và các API có từ trước, lớp sau chuyển đổi thậm chí có thể biên dịch với `--release 21` để chạy trên JDK 21 LTS.

### Mục tiêu học tập

Sau bài này, bạn sẽ:

1. Hiểu vì sao lớp khai báo ngầm không thể được đặt trực tiếp vào named package bằng cách chỉ thêm dòng `package`.
2. Chuyển các trường, phương thức trợ giúp và `main` sang lớp tường minh mà vẫn giữ nguyên hành vi.
3. Bổ sung `import` vốn được tệp compact cung cấp tự động, xử lý khác biệt về `IO` giữa JDK 24 và JDK 25.
4. Tổ chức thư mục theo package, biên dịch, chạy, đóng gói JAR và kiểm tra chương trình sau refactor.
5. Chọn khi nào vẫn giữ compact source file và khi nào nên dùng lớp/package tường minh.

## 2. Nhận diện hạn chế của lớp khai báo ngầm

Một compact source file có thể viết như sau trên **JDK 25+**:

```java
// QuickTasks.java — compact source file, JDK 25+
List<String> tasks = List.of("Phân tích", "Kiểm thử", "Bàn giao");

void printTasks() {
    for (String task : tasks) {
        System.out.println("- " + task);
    }
}

void main(String[] args) {
    String title = args.length == 0 ? "Sprint" : args[0];
    System.out.println("Công việc " + title + " - " + LocalDate.now());
    printTasks();
}
```

Lưu mã trên tại `QuickTasks.java`, sau đó chạy bằng **JDK 25 trở lên**:

```bash
java QuickTasks.java "Kế hoạch A"
```

Ví dụ trên dùng `List` (`java.util`) và `LocalDate` (`java.time`) **không có câu lệnh `import`**. Điều này hợp lệ trong compact source file vì các public top-level type trong những package được `java.base` xuất ra được nhập tự động, tương đương hiệu ứng `import module java.base;`. Lớp khai báo ngầm cũng được tạo tự động, và `void main(String[] args)` là phương thức instance được trình khởi chạy gọi sau khi tạo đối tượng.

Trên **đúng JDK 24**, cú pháp này là preview. Nếu cần chạy lại ví dụ với JDK 24:

```bash
java --enable-preview --source 24 QuickTasks.java "Kế hoạch A"
```

Đây là lệnh để **tái hiện hành vi JDK 24**. Với JDK 25+, không cần `--enable-preview` cho compact source files.

Lớp khai báo ngầm có các đặc điểm cần nhớ:

- Nó là một lớp top-level `final` trong **unnamed package**, không có tên để mã nguồn Java khác tham chiếu trực tiếp như một lớp API thông thường.
- Các trường/phương thức không nằm trong một lớp tường minh vẫn trở thành **thành viên** của lớp ngầm; trường và phương thức không ghi `static` là thành viên instance.
- Nó có constructor không tham số được tạo ngầm, nhưng không cho phép tự khai báo constructor hoặc kế thừa/gắn `implements` cho chính lớp ngầm.
- Nó phải có một phương thức `main` có thể khởi chạy; trong ứng dụng nhiều thành phần, cần có tên lớp và đường dẫn package rõ ràng để tích hợp thuận tiện.

**Không thể biến một compact source file thành tệp trong package có tên chỉ bằng cách thêm `package com.example;` lên đầu**: theo đặc tả, lớp khai báo ngầm thuộc unnamed package. Trước tiên phải **bọc các thành viên vào một khai báo `class` tường minh**, sau đó mới đặt package.

## 3. Quy trình refactor: từ tệp nhỏ đến lớp tường minh

Giả sử ta muốn chuyển `QuickTasks.java` ở trên thành class `com.example.tasks.TaskApp`. Thực hiện lần lượt:

1. **Đặt tên trách nhiệm:** chọn `TaskApp` làm tên lớp và `com.example.tasks` làm namespace. Đây là quyết định của dự án, không phải tên bắt buộc của JDK.
2. **Đưa các thành viên vào lớp:** giữ trường `tasks` và phương thức `printTasks()` như thành viên instance. Không tự động đổi mọi trường thành `static`, vì điều đó thay đổi cách quản lý trạng thái.
3. **Tạo điểm vào tường minh:** dùng `public static void main(String[] args)` gọi `new TaskApp().run(args)`; chuyển logic cũ trong instance `main` sang `run`. Cách này dùng cú pháp Java ổn định từ lâu, không lệ thuộc instance-main feature của JDK 25.
4. **Thêm imports:** `List` và `LocalDate` phải được nhập tường minh trong ordinary source file nếu muốn dùng tên ngắn mà không khai báo `import module java.base;`.
5. **Thêm dòng `package` ở đầu** và đặt tệp trong thư mục khớp tên package.
6. **Biên dịch/chạy bằng tên đầy đủ**, kiểm tra đầu ra và đối số dòng lệnh; sau đó mới cập nhật lệnh build, test, CI và tài liệu.

### 3.1. Mã sau chuyển đổi

Tạo tệp `src/main/java/com/example/tasks/TaskApp.java`:

```java
package com.example.tasks;

import java.time.LocalDate;
import java.util.List;

public final class TaskApp {
    private final List<String> tasks =
            List.of("Phân tích", "Kiểm thử", "Bàn giao");

    public static void main(String[] args) {
        new TaskApp().run(args);
    }

    private void run(String[] args) {
        String title = args.length == 0 ? "Sprint" : args[0];
        System.out.println("Công việc " + title + " - " + LocalDate.now());
        printTasks();
    }

    private void printTasks() {
        for (String task : tasks) {
            System.out.println("- " + task);
        }
    }
}
```

Điểm cần quan sát:

- `TaskApp` có **tên Java hợp lệ**, nằm trong package `com.example.tasks`, nên các lớp khác có thể tham chiếu khi class được đưa vào classpath/module graph và truy cập cho phép.
- `public final class TaskApp` giữ tính chất `final` của lớp ngầm nếu ta muốn bảo toàn ý định thiết kế; `final` **không bắt buộc** khi viết lớp tường minh.
- Phương thức `main` chuẩn là `static`; nó tạo một đối tượng `TaskApp`. Các trường và trợ giúp giữ tính chất instance như trước.
- Logic nghiệp vụ được chuyển vào `run(args)`, không thay nội dung điều kiện hay phép tính. Việc khởi tạo đối tượng xảy ra trước khi gọi `run`, tương tự trường hợp launcher tạo đối tượng cho instance `main` của lớp ngầm.
- `private` chỉ là lựa chọn đóng gói hợp lý trong ví dụ. Nếu một phương thức cần được gọi từ lớp khác, phải thiết kế mức truy cập thích hợp; không máy móc biến tất cả thành `private`.

### 3.2. Sơ đồ trước và sau

```mermaid
flowchart LR
    A["QuickTasks.java<br/>compact source file<br/>unnamed package"] --> B["Bọc class và khai báo package"]
    B --> C["com.example.tasks.TaskApp<br/>ordinary source file"]
    C --> D["public static main(args)"]
    D --> E["new TaskApp().run(args)"]
    E --> F["Trường tasks + printTasks()"]
```

### 3.3. Phân biệt chuyển cấu trúc với đổi logic

| Thành phần ở tệp compact | Trong lớp tường minh | Vì sao |
| --- | --- | --- |
| Trường `List<String> tasks` | `private final List<String> tasks` | Giữ trạng thái của mỗi instance; `final` phù hợp vì không gán lại tham chiếu trong ví dụ. |
| Phương thức `void printTasks()` | `private void printTasks()` | Vẫn được gọi trong cùng đối tượng. |
| `void main(String[] args)` instance | `public static void main(String[] args)` + `run(args)` instance | Tạo launcher entry point truyền thống, tương thích cả các JDK được hỗ trợ lâu dài. |
| `List`, `LocalDate` được nhập tự động | `import java.util.List;`, `import java.time.LocalDate;` | Ordinary source file không có implicit module import như compact source file. |
| Unnamed package | `package com.example.tasks;` | Định danh lớp ổn định và cho phép dùng từ named package khác theo quy tắc truy cập. |
| `java QuickTasks.java ...` | `java -cp build/classes com.example.tasks.TaskApp ...` | Chạy class đã biên dịch qua fully qualified name và classpath root. |

## 4. Tổ chức thư mục, biên dịch và chạy đúng package

Cấu trúc tối thiểu:

```text
task-app/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── tasks/
                        └── TaskApp.java
```

Thư mục `src/main/java` là nguồn Java theo quy ước thường gặp ở Maven/Gradle; một dự án `javac` thuần không bắt buộc chọn đúng tên `src/main/java`. **Điều quan trọng** là cấu trúc package và classpath root được quản lý nhất quán.

Tại thư mục gốc `task-app`, chạy:

```bash
# Biên dịch lớp thành tệp .class trong build/classes.
javac -d build/classes src/main/java/com/example/tasks/TaskApp.java

# Chạy bằng tên lớp có package, không thêm đuôi .java.
java -cp build/classes com.example.tasks.TaskApp "Kế hoạch A"
```

Kết quả có dạng (ngày phụ thuộc thời điểm chạy):

```text
Công việc Kế hoạch A - 2026-11-29
- Phân tích
- Kiểm thử
- Bàn giao
```

Các dấu mốc về dữ liệu cần được giữ: cùng tiêu đề, đúng ba dòng công việc, đúng thứ tự và cùng ngày hệ thống trong cùng lần chạy. Đây là bằng chứng đơn giản cho thấy việc thêm package không làm đổi hành vi. Khi chạy vào ngày khác, phần `LocalDate.now()` đương nhiên đổi theo thời gian thực.

**Khi nhắm tới JDK 21 LTS** mà mã nguồn chỉ sử dụng API tương thích Java 21:

```bash
# Biên dịch bằng JDK 25/27 nhưng tạo bytecode/API target Java 21.
javac --release 21 -d build/classes src/main/java/com/example/tasks/TaskApp.java
java -cp build/classes com.example.tasks.TaskApp "Kế hoạch A"
```

Lệnh thứ hai phải chạy trên runtime **JDK 21 trở lên**. Ví dụ này dùng `List.of`, `LocalDate`, vòng lặp for-each và classic `main`, nên có thể chọn target 21. Nếu chương trình dùng API chỉ xuất hiện từ JDK 24 như **Stream Gatherers** hoặc **Class-File API**, phải đặt baseline tương ứng; thêm package không khiến API JDK 24 chạy được trên JDK 21.

Không cần `--enable-preview` khi biên dịch/chạy **lớp đã chuyển đổi ở trên**, ngay cả với JDK 24, bởi nó dùng ordinary class và classic `main`. Cờ preview chỉ còn cần nếu các phần mã khác vẫn thực sự dùng preview của JDK đang chạy.

### 4.1. Đóng gói thành executable JAR

Sau khi biên dịch, có thể tạo JAR với main class đã có tên đầy đủ:

```bash
jar --create --file build/task-app.jar \
    --main-class com.example.tasks.TaskApp \
    -C build/classes .

java -jar build/task-app.jar "Kế hoạch A"
```

Dấu `\` trong lệnh minh họa có tác dụng nối dòng trên shell POSIX; trên **PowerShell/Windows**, hãy viết lệnh `jar` thành **một dòng** hoặc dùng cú pháp nối dòng phù hợp với shell. Lệnh `java -jar` sẽ đọc `Main-Class` từ manifest do `jar --main-class` tạo ra.

Với ứng dụng phức tạp, JAR cần chứa hoặc khai báo đủ dependency. Ví dụ này chỉ dùng `java.base`, nên không cần thư viện ngoài.

## 5. Khi nào có thể giữ `void main()` trong lớp tường minh?

Từ **JDK 25**, **instance main methods cũng đã final**. Vì thế, nếu project chỉ chạy JDK 25+ và muốn giữ cấu trúc gần với chương trình nhỏ ban đầu, có thể bọc class và giữ `void main`:

```java
package com.example.demo;

public final class GreetingApp {
    void main() {
        System.out.println("Xin chào!");
    }
}
```

Biên dịch/chạy trên JDK 25+:

```bash
javac -d build/classes src/main/java/com/example/demo/GreetingApp.java
java -cp build/classes com.example.demo.GreetingApp
```

Đây là **cách dùng hợp lệ và hiện hành** trên JDK 25+, không phải kỹ thuật lỗi thời. Tuy nhiên, **nếu cần chạy trên JDK 21 hoặc không muốn phụ thuộc vào giao thức launcher mới**, hãy chọn `public static void main(String[] args)`. Với **JDK 24**, instance-main vẫn là preview, dù đã bọc nó trong một lớp có package; việc chuyển class không tự biến instance-main thành cú pháp đã final của JDK 24.

Khi mã có nhiều trường instance, có thể chọn classic `main` tĩnh chỉ làm điểm vào, còn phần nghiệp vụ nằm ở phương thức instance (`run`, `execute`, `start`...). Cách đó giảm nhu cầu biến hàng loạt trường thành `static`.

## 6. Bẫy tương thích giữa JDK 24 preview và JDK 25 final

Một thay đổi đáng chú ý **không nên mang nguyên từ hướng dẫn Java 24 cũ sang JDK hiện hành** là API console I/O.

Trong JDK 24, simple source files có implicit static import các phương thức của **`java.io.IO`** (preview), nên có thể viết:

```java
// Chỉ minh họa cú pháp preview trên JDK 24.
void main() {
    println("Xin chào!");
}
```

Từ JDK 25, tính năng đã final nhưng:

- Lớp hỗ trợ I/O cơ bản được chuyển sang **`java.lang.IO`** (không còn là `java.io.IO`).
- Các phương thức `IO.println`, `IO.print`, `IO.readln` **không còn được tự động static-import** vào compact source file.
- Vì vậy, trên JDK 25+, viết rõ `IO.println("Xin chào!");` hoặc `System.out.println("Xin chào!");` thay vì phụ thuộc vào `println(...)` không có qualifier.
- Khi chuyển thành **ordinary source file có package**, vẫn cần xem lại các tên được implicit import trong compact file, kể cả những lớp từ `java.util`, `java.time`, `java.io` và `java.nio.file`.

Ví dụ tương đương cho JDK 25+:

```java
// Compact source file hiện hành trên JDK 25+.
void main() {
    IO.println("Xin chào!");
}
```

Khi chuyển thành lớp tường minh và muốn tương thích Java 21+, hãy chọn `System.out.println` như ở ví dụ chính; nó không dựa vào `IO` mới. Nếu cần I/O tương tác của `IO.readln` mà baseline là Java 21, hãy thiết kế phần nhập bằng các API đã có trong phiên bản đích (chẳng hạn `BufferedReader` hoặc `Scanner`) và kiểm thử lại việc xử lý đầu vào/EOF. Không đổi API theo kiểu thay tên package một cách máy móc mà bỏ qua hành vi.

### Vì sao cần import lại?

Trong tệp compact, trình biên dịch tự áp dụng hiệu ứng `import module java.base;`. Sau khi chuyển sang ordinary class, **chỉ `java.lang.*` vẫn được implicit import như Java thông thường**. Muốn dùng `List` và `LocalDate` bằng tên ngắn, bạn phải:

- thêm các câu lệnh `import java.util.List;`, `import java.time.LocalDate;` (khuyến nghị khi muốn phụ thuộc rõ ràng và target JDK 21); hoặc
- viết tên đầy đủ, ví dụ `java.util.List`; hoặc
- nếu project yêu cầu JDK 25+, cân nhắc `import module java.base;` (đã final từ JDK 25 theo JEP 511), nhưng không cần thiết cho ví dụ này.

**Không dùng `--enable-preview` như một giải pháp tổng quát cho lỗi thiếu `import`**. Thiếu tên kiểu trong ordinary class là vấn đề phạm vi tên hoặc module/classpath, khác với việc bật tính năng preview.

## 7. Chuyển nhiều tệp sang package và tổ chức mã để mở rộng

Tệp compact là lựa chọn hợp lý cho một chương trình độc lập. Khi đã có nhiều loại trách nhiệm, package cho phép chia code thành các lớp và API có tên rõ ràng.

Ví dụ tổ chức:

```text
src/main/java/
└── com/example/tasks/
    ├── TaskApp.java
    ├── TaskService.java
    └── TaskReport.java
```

Một lớp xử lý nghiệp vụ độc lập:

```java
package com.example.tasks;

import java.util.List;

public final class TaskReport {
    public long countTasks(List<String> tasks) {
        return tasks.size();
    }
}
```

`TaskApp` có thể tạo `TaskReport` để dùng chức năng đó; module khác cũng có thể sử dụng khi classpath/module path và quyền truy cập phù hợp. Đây là lợi ích của **tên lớp công khai, package và hợp đồng API rõ ràng**. Nếu muốn quản lý truy cập ở mức module (JPMS), có thể thêm `module-info.java` và `exports`/ `requires` theo kiến trúc dự án; **package có tên không đồng nghĩa ứng dụng đã là named module**, và bài chuyển đổi này không đòi hỏi JPMS.

Khi chuyển tệp sang package:

- Giữ tên file trùng với **public top-level class**, ví dụ `TaskApp.java` chứa `public class TaskApp`.
- Đặt `package` trước các `import`, còn `import` trước khai báo class.
- Dùng `public` cho những class thực sự cần API công khai; dùng package-private hoặc `private` cho các chi tiết nội bộ có phạm vi thích hợp.
- Đổi đường dẫn nhập tài nguyên cẩn thận: `Class.getResourceAsStream("config.txt")` tìm theo **package của class hiện tại**, vì vậy kết quả có thể thay đổi sau khi thêm package. Với tài nguyên cố định, cân nhắc đường dẫn tuyệt đối theo classpath như `/com/example/tasks/config.txt` và thêm test.
- `Path.of("data.csv")` lấy đường dẫn theo **working directory của tiến trình**, không tự động theo package. Nếu thay cách khởi chạy/working directory, cần xác nhận dữ liệu vẫn được tìm đúng.
- Cập nhật mọi script, IDE run configuration, service entrypoint và test nào đang gọi tên class cũ hoặc giả định mã nằm ở unnamed package.

## 8. Kiểm tra tính đúng sau chuyển đổi

Một kế hoạch kiểm tra nhỏ nhưng có ý nghĩa:

| Kiểm tra | Trước chuyển đổi | Sau chuyển đổi | Kỳ vọng |
| --- | --- | --- | --- |
| Không truyền đối số | `java QuickTasks.java` trên JDK 25+ | `java -cp build/classes com.example.tasks.TaskApp` | Tiêu đề mặc định là `Sprint`. |
| Truyền một đối số | `java QuickTasks.java "Kế hoạch A"` | `java -cp build/classes com.example.tasks.TaskApp "Kế hoạch A"` | Tiêu đề được giữ nguyên, kể cả dấu cách khi được quote. |
| Dữ liệu danh sách | Các phần tử `Phân tích`, `Kiểm thử`, `Bàn giao` | Cùng giá trị, cùng thứ tự | Đầu ra có đủ ba dòng; không phát sinh mục trùng/mất. |
| Ngày hiện tại | `LocalDate.now()` | `LocalDate.now()` | Cùng ngày nếu chạy trong cùng bối cảnh múi giờ/thời điểm; đừng hardcode ngày trong test lâu dài. |
| Tương thích phiên bản | JDK 24 cần preview, JDK 25+ final | `public static main` không cần preview | Build và chạy không cần flag preview nếu không còn tính năng preview khác. |
| Tích hợp project | Không gọi trực tiếp được lớp ngầm bằng tên từ source khác | Có `com.example.tasks.TaskApp` và các class liên quan | Code khác truy cập được public API khi được cấu hình classpath/module đúng. |

Nếu dự án cần kiểm thử tự động, nên tách logic tính toán khỏi `main` và I/O, rồi kiểm tra bằng unit test trên class/method phù hợp. Test thời gian nên dùng `Clock` có thể truyền vào (với phần logic phát triển thêm) để so sánh kết quả xác định, thay vì phụ thuộc `LocalDate.now()` trong test.

### Lỗi thường gặp

| Lỗi/triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| `class, interface, enum, or record expected` | Di chuyển `void main` hoặc trường ra ngoài class trong ordinary source file. | Đưa toàn bộ thành viên vào cặp ngoặc của class tường minh. |
| `cannot find symbol: class List` / `LocalDate` | Còn dựa vào import tự động dành riêng cho compact source file. | Thêm `import java.util.List;` và `import java.time.LocalDate;`. |
| `non-static method ... cannot be referenced from a static context` | `public static main` gọi trực tiếp phương thức instance. | Tạo đối tượng `new TaskApp().run(args)` hoặc thiết kế lại nếu thật sự muốn static. |
| `class TaskApp is public, should be declared in a file named TaskApp.java` | Không đổi tên file theo public class. | Đổi thành `TaskApp.java`. |
| `Could not find or load main class TaskApp` | Chạy bằng tên ngắn sau khi thêm package hoặc đặt classpath root sai. | Dùng `-cp build/classes com.example.tasks.TaskApp`. |
| `NoClassDefFoundError` hoặc lỗi không tìm lớp khi chạy JAR | Thiếu dependency hoặc đóng gói sai, không phải do bản thân câu lệnh package. | Kiểm tra classpath, cấu trúc JAR, manifest và các thư viện. |
| `UnsupportedClassVersionError` | Biên dịch bằng release cao hơn runtime triển khai. | Chọn `--release` thích hợp và kiểm tra API đang dùng. |
| `cannot find symbol: method println(...)` sau nâng JDK | Mã cũ dựa vào implicit static import từ `java.io.IO` preview trong JDK 24. | Dùng `IO.println` trên JDK 25+ hoặc `System.out.println` nếu cần tương thích rộng. |
| Chạy được nhưng không tìm thấy file cấu hình | Resource lookup theo package hoặc working directory thay đổi. | Kiểm tra `getResourceAsStream`, `Path.of` và cách đóng gói resource. |

## 9. Khi nào giữ compact source file, khi nào chuyển?

| Giữ compact source file (JDK 25+) | Chuyển sang ordinary class có package |
| --- | --- |
| Bài tập, ví dụ học tập, script một tệp, ứng dụng không cần API bên ngoài. | Dự án nhiều file, cần namespace, công khai API, chia trách nhiệm, CI/test, build pipeline. |
| Muốn gõ ít cú pháp; chương trình độc lập và không có nhu cầu tái sử dụng lớp ngầm từ nơi khác. | Cần lớp có tên để tham chiếu, cấu hình launcher cố định, tạo JAR/service hoặc tích hợp framework. |
| Có thể sử dụng Java 25+ nơi tính năng đã final, hoặc đang cố ý dạy preview Java 24. | Cần baseline rộng hơn như Java 21, hoặc muốn loại bỏ phần phụ thuộc cú pháp instance-main. |

Không có yêu cầu phải **luôn** chuyển mọi compact source file sang class dài. Compact source file đã là tính năng chuẩn từ JDK 25 và vẫn phù hợp cho chương trình nhỏ. Việc chuyển đổi có giá trị khi **nhu cầu tổ chức, tái sử dụng, kiểm thử, phát hành hoặc tương thích** đủ lớn.

### Bài tập thực hành

1. Chuyển chương trình `void main()` chỉ in lời chào sang `public class GreetingApp` trong `package com.example.demo;` và chạy bằng fully qualified name.
2. Thêm một trường đếm số công việc và một phương thức instance `countTasks()`; refactor sao cho không phải đổi trường thành `static`.
3. Dùng `List`, `Map`, `LocalDate` trong compact source file JDK 25, rồi bọc thành ordinary class và bổ sung các imports cần thiết.
4. Nếu có ví dụ JDK 24 dùng `println(...)` không qualifier, chuyển sang `System.out.println(...)`, sau đó thử biên dịch bản tường minh cho Java 21.
5. Tạo JAR với `--main-class com.example.tasks.TaskApp`, chạy với hai giá trị đối số và đối chiếu kết quả với bản compact ban đầu.

## 10. Tài liệu đối chiếu hiện hành

- [OpenJDK JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): trạng thái, cú pháp và phạm vi **riêng cho JDK 24**.
- [Oracle Java 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): đặc tả preview và cơ chế import tự động của JDK 24.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): tính năng **final từ JDK 25** và mục tiêu hỗ trợ chương trình nhỏ.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): hướng dẫn chính thức về implicit class, instance main, import module và cách mở rộng chương trình thành ordinary class.
- [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): xác nhận việc chuyển `IO` sang `java.lang.IO` và bỏ implicit static imports.
- [Oracle Java 27 — Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): đối chiếu trạng thái final của Compact Source Files trên những JDK mới hơn.
- [Oracle Java 25 — The `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) và [The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): cú pháp `--release`, `-d`, classpath và cách khởi chạy.

**Ghi nhớ:** **Chuyển một chương trình nhỏ sang lớp tường minh có package** gồm bọc thành viên vào `class`, khai báo `package`, viết lại imports, xác định `main` phù hợp và cập nhật đường dẫn biên dịch/chạy. Nếu cần tương thích rộng và dễ tích hợp, `public static void main(String[] args)` gọi logic instance là cách chọn vững chắc. Còn compact source files là **tính năng chuẩn từ JDK 25**, nên vẫn có thể giữ nguyên khi ứng dụng thực sự chỉ cần một tệp nhỏ.
