# Trường, phương thức và lớp được khai báo ngầm trong simple source file

> **Chương:** Tệp nguồn đơn giản — `JAVA_VERSION_JAVA24`. Bài này đi sâu vào cách Java hiểu **field (trường)**, **method (phương thức)** và **implicitly declared class (lớp được khai báo ngầm)** khi tệp mã nguồn không có khai báo `class` bao ngoài. Nội dung thuộc nền tảng ngôn ngữ để học và thử nghiệm Java 24, trước khi áp dụng các khả năng khác của JDK mới như Stream Gatherers, Class-File API hay virtual threads.

**Mốc phiên bản phải phân biệt:** Trong **JDK 24**, tính năng có tên *Simple Source Files and Instance Main Methods*, thuộc **JEP 495 — Fourth Preview**. Từ **Java 25**, tính năng đã **chuẩn hóa** theo **JEP 512**, với tên *Compact Source Files and Instance Main Methods*. Cấu trúc trường, phương thức và lớp ngầm được mô tả dưới đây vẫn áp dụng cho Java hiện đại; khác biệt về cờ chạy và thư viện `IO` được ghi rõ để tránh phụ thuộc cú pháp chỉ đúng ở bản preview.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Nhận biết một `simple source file` và giải thích vì sao Java vẫn có lớp dù mã nguồn không chứa khai báo `class`.
2. Khai báo, khởi tạo và sử dụng **trường instance**, **trường static**, **phương thức instance**, **phương thức static** trực tiếp trong tệp.
3. Hiểu quan hệ giữa `void main()`, đối tượng do launcher tạo, từ khóa `this` và vòng đời trạng thái.
4. Phân biệt **thành viên của lớp ngầm** với **biến cục bộ trong phương thức**.
5. Nêu đúng các giới hạn của lớp ngầm, nhận diện lỗi thường gặp và chuyển ví dụ sang lớp có tên khi dự án phát triển.
6. Chạy ví dụ với **JDK 24 có bật preview** và với **JDK 25 trở lên đã chuẩn hóa**.

**Kiến thức trước đó:** Cần biết biến, kiểu dữ liệu, phương thức, cách chạy tệp `.java` trong terminal. Không cần tạo package, module, công cụ build hay IDE.

## 2. Một tệp không ghi class vẫn được biên dịch thành class

Xét tệp `Greeting.java` dưới đây:

~~~java
String greeting = "Xin chào";

String message(String name) {
    return greeting + ", " + name + "!";
}

void main() {
    System.out.println(message("Java"));
}
~~~

Không có `public class Greeting { ... }`, nhưng chương trình vẫn có cấu trúc của một đối tượng:

- `greeting` là **trường instance**, lưu dữ liệu của đối tượng.
- `message(String name)` là **phương thức instance**, sử dụng trường `greeting`.
- `main()` cũng là **phương thức instance**, được Java launcher chọn để bắt đầu chương trình.
- Trình biên dịch **khai báo ngầm một lớp** chứa cả ba thành viên.

Kết quả khi chạy:

~~~text
Xin chào, Java!
~~~

Có thể hình dung *tương đương về ý tưởng* với lớp tường minh sau (tên `GreetingConcept` chỉ phục vụ minh họa):

~~~java
final class GreetingConcept {
    String greeting = "Xin chào";

    String message(String name) {
        return greeting + ", " + name + "!";
    }

    void main() {
        System.out.println(message("Java"));
    }
}
~~~

Đoạn tương đương này **không phải mã do trình biên dịch tạo ra nguyên văn** và không được dùng như một API thực tế. Tên của lớp ngầm được hệ thống xác định, không thể tham chiếu tên đó trong mã nguồn Java của simple source file, ngay cả khi file `.class` được lưu với tên dựa trên tệp nguồn.

~~~mermaid
flowchart TD
    A["Greeting.java<br/>Trường + các phương thức"] --> B["Trình biên dịch<br/>tạo lớp ngầm"]
    B --> C["Lớp final<br/>thuộc unnamed package"]
    C --> D["Java launcher<br/>tạo một instance"]
    D --> E["Gọi instance main()"]
    E --> F["message() đọc<br/>trường greeting"]
~~~

### Cách chạy theo phiên bản

Xác minh JDK đang hoạt động:

~~~shell
java --version
javac --version
~~~

Nếu dùng **đúng JDK 24**, hãy chạy từ thư mục chứa `Greeting.java`:

~~~shell
java --enable-preview --source 24 Greeting.java
~~~

`--enable-preview` bật JEP 495 và `--source 24` xác định mức ngôn ngữ phù hợp. Nếu muốn biên dịch tách biệt, dùng:

~~~shell
javac --enable-preview --release 24 Greeting.java
~~~

Khi chạy class file biên dịch từ preview, JVM cùng phiên bản cũng phải được bật `--enable-preview`. Để học từ mã nguồn, nên ưu tiên cách chạy trực tiếp `Greeting.java` phía trên vì không phải dựa vào tên triển khai của lớp ngầm.

Nếu dùng **JDK 25 trở lên**, cú pháp này đã là tính năng chuẩn:

~~~shell
java Greeting.java
~~~

**Đừng nhầm hai khái niệm:** `java Something.java` (*source-file mode*) đã tồn tại từ Java 11 và hoạt động cả với các lớp có tên thông thường. Khả năng viết **trường và phương thức mà không có khai báo lớp bao ngoài** mới là tính năng preview trong JDK 24, sau đó được chuẩn hóa ở JDK 25.

## 3. Khai báo trường: dữ liệu được giữ trong đối tượng

Trường được khai báo ngoài các phương thức nhưng vẫn nằm trong lớp ngầm. Chúng có quy tắc tương tự trường của lớp Java tường minh:

| Cách viết | Loại thành viên | Phạm vi và đặc điểm |
|---|---|---|
| `int total = 0;` | Trường instance | Mỗi instance có một bản dữ liệu của riêng nó. |
| `private String label = "Java";` | Trường instance `private` | Chỉ mã bên trong lớp ngầm có thể trực tiếp truy cập. |
| `static int shared = 0;` | Trường static | Thuộc về lớp ngầm, không gắn riêng với từng instance. |
| `private static final int MAX = 10;` | Trường static cố định | Khai báo hằng thường dùng làm cấu hình cho các phương thức. |
| `int count;` | Trường instance không khởi tạo tường minh | Java đặt giá trị mặc định của `int` là `0`. |

**Không viết `class` không có nghĩa là mọi biến biến thành biến cục bộ.** Chỉ những biến được khai báo *trong thân phương thức* mới là biến cục bộ.

Ví dụ:

~~~java
int count = 0; // Trường instance, duy trì trong suốt đời đối tượng

void increase() {
    int step = 2; // Biến cục bộ, chỉ tồn tại trong lần gọi phương thức
    count += step;
}

void main() {
    increase();
    increase();
    System.out.println(count);
}
~~~

Đầu ra:

~~~text
4
~~~

Hai lần gọi `increase()` tác động lên **cùng trường `count`** của đối tượng mà launcher đã tạo. Trái lại, `step` được khởi tạo lại khi mỗi lần gọi `increase()` bắt đầu.

**Phạm vi truy cập:** Không ghi `public`/`private` cho trường hoặc phương thức nghĩa là thành viên có mức truy cập *package-private* theo mặc định. Có thể thêm `private`, `public` hoặc `static` cho các thành viên khi thích hợp; nhưng lớp ngầm **không có tên để các lớp khác gọi qua tên lớp** như một API công khai. Vì thế, `public` ở đây không biến simple source file thành kiểu thư viện dễ tái sử dụng.

## 4. Phương thức instance và phương thức static

Vì các phương thức trực tiếp trong simple source file là **thành viên của lớp ngầm**, quy tắc `static` vẫn áp dụng bình thường.

~~~java
private static final int MULTIPLIER = 2;
int current = 3;

static int doubleOf(int value) {
    return value * MULTIPLIER;
}

int calculate() {
    return doubleOf(current);
}

void main() {
    System.out.println(calculate());
}
~~~

Đầu ra:

~~~text
6
~~~

- `doubleOf` là phương thức `static`, dùng dữ liệu truyền vào và trường `static` `MULTIPLIER`.
- `calculate` là phương thức **instance**, đọc trường `current` của đối tượng hiện tại.
- `main()` cũng là phương thức **instance**, vì thế có thể gọi `calculate()` mà không cần tự tạo đối tượng.
- Từ khóa `this` vẫn hợp lệ trong phương thức instance; viết `this.current` giúp nhấn mạnh dữ liệu đang thuộc đối tượng đang chạy.

### Lỗi khi trộn static với instance

Ví dụ **không hợp lệ**:

~~~java
int total = 5;

static void main() {
    System.out.println(total); // Lỗi: tham chiếu trường instance từ static
}
~~~

`static main()` không có đối tượng hiện tại (không có `this`), nên không thể đọc trực tiếp `total` là trường instance. Với bài toán cần giữ trạng thái trong lớp ngầm, cách sửa tự nhiên là đổi thành `void main()`:

~~~java
int total = 5;

void main() {
    System.out.println(total);
}
~~~

Không nên sửa bằng cách gắn `static` vào mọi trường và phương thức chỉ để vượt qua lỗi: điều đó làm thay đổi ý nghĩa của trạng thái và có thể khiến mã khó mở rộng về sau.

## 5. Bài thực hành hoàn chỉnh: bảng điểm có trạng thái

Tạo tệp `ScoreReport.java`:

~~~java
private static final int MAX_SCORE = 10;

private int count = 0;
private int sum = 0;

private void addScore(int score) {
    if (score < 0 || score > MAX_SCORE) {
        throw new IllegalArgumentException("Điểm phải từ 0 đến 10");
    }

    count++;
    this.sum += score;
}

private double average() {
    return count == 0 ? 0.0 : (double) sum / count;
}

void main() {
    addScore(8);
    addScore(10);

    System.out.println("Số điểm: " + count);
    System.out.println("Tổng điểm: " + sum);
    System.out.println("Trung bình: " + average());
}
~~~

Chạy trên **JDK 24**:

~~~shell
java --enable-preview --source 24 ScoreReport.java
~~~

Hoặc trên **JDK 25+**:

~~~shell
java ScoreReport.java
~~~

Kết quả:

~~~text
Số điểm: 2
Tổng điểm: 18
Trung bình: 9.0
~~~

Diễn giải theo vòng đời:

1. Launcher nạp lớp ngầm và chọn `main()` hợp lệ.
2. Do `main()` là phương thức instance, launcher tạo một instance bằng **constructor mặc định không tham số**.
3. Các trường instance `count`, `sum` được khởi tạo thành `0`; trường `static final MAX_SCORE` có giá trị `10`.
4. `main()` gọi `addScore` hai lần trên cùng đối tượng, nên các trường instance cộng dồn.
5. `average()` đọc trạng thái hiện tại; ép kiểu `(double)` giúp tránh phép chia nguyên.

Mỗi lần chạy lại bằng một lệnh `java ...` là một lượt khởi chạy mới với trạng thái mới; **trường instance không tự ghi dữ liệu xuống đĩa và không được giữ lại giữa các lần chạy chương trình**.

### Thực hành mở rộng

Hãy thử thay điểm thứ hai bằng `11`. Chương trình ném `IllegalArgumentException` do kiểm tra giá trị đầu vào. Sau đó sửa `void main()` thành `void main(String[] args)` và lấy điểm đầu tiên từ `args[0]`:

~~~java
void main(String[] args) {
    int first = args.length > 0 ? Integer.parseInt(args[0]) : 8;
    addScore(first);
    addScore(10);
    System.out.println("Trung bình: " + average());
}
~~~

Đoạn này thay thế **chỉ phương thức `main`** trong `ScoreReport.java`, giữ nguyên các trường và phương thức khác. Chạy:

~~~shell
# JDK 24
java --enable-preview --source 24 ScoreReport.java 6
~~~

~~~shell
# JDK 25+
java ScoreReport.java 6
~~~

Đầu ra sẽ là `Trung bình: 8.0`. Nếu đối số không phải số nguyên, `Integer.parseInt` ném `NumberFormatException`; một ứng dụng thực tế cần hướng dẫn lại người dùng hoặc xử lý lỗi nhập liệu.

## 6. Lớp được khai báo ngầm có những đặc điểm nào?

Tệp có phương thức không nằm trong một khai báo lớp tường minh được xem là simple source file ở JDK 24. Compiler tạo **một lớp top-level ngầm** theo các quy tắc sau:

| Tính chất | Hành vi |
|---|---|
| Tên lớp | Được môi trường triển khai xác định; không thể tham chiếu bằng tên từ chính mã nguồn Java. |
| Kiểu lớp | Là lớp top-level, mặc định **`final`**, không trừu tượng. |
| Vị trí | Nằm trong **unnamed package** và **unnamed module**. |
| Kế thừa | Kế thừa trực tiếp `java.lang.Object`, không khai báo `extends`/`implements` riêng cho lớp ngầm. |
| Khởi tạo | Có constructor mặc định không tham số; không được khai báo thêm constructor tường minh. |
| Thành viên | Các trường, phương thức, lớp/kiểu lồng và interface khai báo trong tệp là thành viên của lớp ngầm. |
| Điểm vào | Phải có phương thức `main` hợp lệ để chạy. |
| Khối khởi tạo | Không khai báo trực tiếp `static { ... }` hoặc `{ ... }` như khối khởi tạo của lớp; vẫn có thể khởi tạo trường bằng biểu thức. |

**Hệ quả thực tế:** Không thể viết `new ScoreReport()` trong tệp simple source chỉ vì tệp có tên `ScoreReport.java`. Tên tệp dùng để lưu và chạy; tên lớp ngầm không phải tên khai báo có thể dùng trong biểu thức Java. `this` vẫn dùng được bên trong phương thức instance vì launcher đã tạo đối tượng.

### Vẫn được khai báo kiểu lồng có tên

Một simple source file có thể chứa một khai báo `record` như một **kiểu thành viên của lớp ngầm**. Ví dụ tệp `RecordExample.java`:

~~~java
record Course(String name, int score) {}

void main() {
    Course course = new Course("Java", 9);
    System.out.println(course.name() + ": " + course.score());
}
~~~

Kết quả:

~~~text
Java: 9
~~~

Ở đây `Course` là kiểu **được khai báo tường minh và có tên**, được phép gọi `new Course(...)`. Còn lớp bao ngoài được khai báo ngầm thì không thể được tham chiếu theo tên. `record` là cú pháp Java đã chuẩn hóa từ trước JDK 24; chỉ cách đặt một khai báo kiểu thành viên trong simple source file mới thuộc phạm vi JEP 495 của JDK 24.

## 7. Java launcher chọn phương thức main thế nào?

JDK 24 cho phép `main` hợp lệ ở nhiều hình thức hơn cú pháp truyền thống. Với bài học này, cần biết:

- `void main()`: instance, không tham số — **hợp lệ**.
- `void main(String[] args)`: instance, nhận đối số — **hợp lệ**.
- `static void main()`: static, không tham số — **hợp lệ**.
- `public static void main(String[] args)`: cú pháp truyền thống — **hợp lệ**.
- `private void main()`: **không được chọn làm điểm vào**; nếu không có `main` hợp lệ khác, compiler báo lỗi.

Nếu tồn tại cả `main(String[] args)` và `main()` hợp lệ, launcher **ưu tiên bản có tham số `String[]`**, kể cả khi không có đối số nào được truyền. Ví dụ:

~~~java
void main() {
    System.out.println("Không tham số");
}

void main(String[] args) {
    System.out.println("Có mảng args, số phần tử = " + args.length);
}
~~~

Chạy source file này với tùy chọn đúng phiên bản sẽ in:

~~~text
Có mảng args, số phần tử = 0
~~~

Một chương trình nhỏ thông thường nên chỉ khai báo **một** phương thức `main` rõ ràng để giảm nhầm lẫn.

## 8. Các lỗi thường gặp

| Mã hoặc hiện tượng | Giải thích | Cách xử lý |
|---|---|---|
| JDK 24 báo preview feature disabled | Đã dùng lớp ngầm nhưng chưa bật preview | Dùng `java --enable-preview --source 24 File.java` hoặc `javac --enable-preview --release 24 File.java`. |
| `int x = 1;` nằm độc lập trong tệp, không có bất kỳ phương thức nào | Simple source file phải chứa ít nhất một phương thức và có `main` có thể chạy | Thêm phương thức `void main()` hợp lệ. |
| Có lệnh `System.out.println("Hi");` trực tiếp ngoài phương thức | Đó là **statement**, không phải khai báo thành viên | Đưa statement vào `main()` hoặc một phương thức thích hợp. |
| `static void main()` dùng trực tiếp trường instance | Ngữ cảnh static không có `this` | Dùng instance `main()` hoặc thiết kế lại việc truyền dữ liệu. |
| Viết constructor theo tên tệp nguồn | Lớp ngầm không có tên sử dụng được trong mã | Dùng constructor mặc định do launcher gọi; cần constructor riêng thì chuyển sang lớp tường minh. |
| Viết `package demo;` đầu simple source file | Loại compilation unit này thuộc unnamed package | Chuyển các thành viên vào lớp có tên và tạo cấu trúc package thực sự. |
| `private void main()` là phương thức `main` duy nhất | `private` không phải mức truy cập cho launchable main | Bỏ `private` khỏi `main`. |
| Dùng `println("Hi")` trên JDK 25+ rồi lỗi không tìm thấy phương thức | Cơ chế import tĩnh tự động `java.io.IO` của JDK 24 đã thay đổi khi chuẩn hóa | Dùng `System.out.println("Hi")` hoặc `IO.println("Hi")` trên JDK 25+. |
| Chạy preview `.class` biên dịch từ JDK 24 trên JVM đời khác | Bytecode preview phụ thuộc phiên bản phát hành | Biên dịch lại trên JDK đích; không coi class file preview là artifact tương thích lâu dài. |

## 9. Thay đổi quan trọng từ Java 24 sang Java 25 trở lên

Do module này nghiên cứu các cơ chế của **Java 24**, bạn cần hiểu lịch sử tính năng nhưng viết mã theo hướng còn hữu ích hiện nay.

| Nội dung | JDK 24 — JEP 495 | JDK 25+ — JEP 512 |
|---|---|---|
| Tên chính thức | *Simple Source Files and Instance Main Methods* | *Compact Source Files and Instance Main Methods* |
| Tình trạng | **Fourth Preview** | **Tính năng chuẩn** |
| Chạy tệp với `void main()` | `java --enable-preview --source 24 File.java` | `java File.java` |
| Trường/phương thức nằm ngoài khai báo `class` | Thuộc lớp ngầm | Vẫn thuộc lớp ngầm |
| Import các kiểu từ `java.base` | Tự động trong simple source file | Tiếp tục tự động trong compact source file |
| Hàm xuất console ngắn gọn | Có `println(...)` được import tĩnh tự động từ `java.io.IO` | `IO` chuyển sang `java.lang.IO`; phải viết `IO.println(...)` hoặc tự import tĩnh |
| `System.out.println(...)` | Hợp lệ | Hợp lệ |

Ví dụ **chỉ nên dùng để hiểu JDK 24 preview**:

~~~java
void main() {
    println("Xin chào"); // JDK 24: static import ngầm java.io.IO
}
~~~

Cách viết tương đương **trên Java 25 trở lên**:

~~~java
void main() {
    IO.println("Xin chào"); // java.lang.IO; không import các static method ngầm
}
~~~

Cách viết dễ chuyển giữa các phiên bản là:

~~~java
void main() {
    System.out.println("Xin chào");
}
~~~

Chính vì thế, các ví dụ chính trong bài dùng `System.out.println`. Chúng tránh phụ thuộc vào thay đổi riêng của `IO` trong quá trình chuẩn hóa. Khi phát triển dự án mới, nên ưu tiên **JDK còn được hỗ trợ** và cú pháp đã chuẩn hóa; JDK 24 phù hợp khi bạn cần tìm hiểu hoặc kiểm tra hành vi theo phiên bản đó.

## 10. Khi nào chuyển sang lớp có tên?

Simple/compact source file tiện cho bài tập, script, minh họa thuật toán và chương trình một tệp. Khi cần API được các lớp khác dùng, package tường minh, constructor có tham số, interface, mô hình đối tượng nhiều lớp hoặc hệ thống build phức tạp, nên chuyển các thành viên thành **lớp có tên**.

Ví dụ chuyển bài `ScoreReport` thành mã Java tường minh, chạy được cả trên các JDK cũ phổ biến hỗ trợ cú pháp này:

~~~java
public class ScoreReport {
    private int count = 0;
    private int sum = 0;

    private void addScore(int score) {
        count++;
        sum += score;
    }

    private double average() {
        return count == 0 ? 0.0 : (double) sum / count;
    }

    public static void main(String[] args) {
        ScoreReport report = new ScoreReport();
        report.addScore(8);
        report.addScore(10);
        System.out.println("Trung bình: " + report.average());
    }
}
~~~

Vì lớp giờ được khai báo tường minh là `ScoreReport` nên có thể gọi `new ScoreReport()`. `main` truyền thống `public static void main(String[] args)` phù hợp khi cần tương thích với nhiều môi trường Java và công cụ hơn.

Chạy:

~~~shell
javac ScoreReport.java
java ScoreReport
~~~

Đây là quy trình `javac` → `java` thông dụng cho chương trình có lớp đặt tên, **không cần cờ preview** của simple source file.

## 11. Bài tập tự đánh giá

1. **Trường và biến cục bộ:** Viết tệp `Visits.java` có trường `int visits = 0;` và phương thức `visit()` tăng `visits`. Gọi ba lần trong `main()`; giải thích vì sao kết quả bằng `3`.
2. **Static và instance:** Thêm `static final int LIMIT = 5;` và phương thức instance `boolean canVisit()` trả về `visits < LIMIT`. Chỉ ra thành viên nào dùng `this` được.
3. **Phân biệt lớp ngầm:** Tạo `record Item(String name) {}` trong cùng tệp, khởi tạo `new Item("Sách")` ở `main`, rồi giải thích tại sao không thể khởi tạo lớp ngầm theo tên tệp.
4. **Kiểm tra điểm vào:** Định nghĩa cả `void main()` lẫn `void main(String[] args)` rồi quan sát phương thức được gọi.
5. **Di chuyển phiên bản:** Dùng `System.out.println` để chương trình có cùng mã nguồn trên JDK 24 preview và JDK 25+ chuẩn; đổi chỉ **cách khởi chạy**, đối chiếu kết quả.
6. **Chuyển thành lớp tường minh:** Đặt các trường và phương thức của `Visits.java` vào `class Visits`, tạo `public static void main(String[] args)` rồi chạy bằng `javac` và `java`.

Bạn nắm vững bài khi có thể xác định **mỗi khai báo thuộc về đối tượng, lớp hay phương thức**, giải thích nguồn gốc của lớp ngầm, và biết phiên bản nào cần bật preview mà không đánh đồng mọi cú pháp ngắn gọn với một tính năng đã ổn định trên JDK 24.

## Tài liệu tham khảo

1. Oracle, [Simple Source Files and Instance Main Methods — Java 24](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html) — mô tả lớp ngầm, trường/phương thức, `main` và `java.io.IO` trong bản preview.
2. Oracle, [Java 24 — Preview JLS: Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/docs/specs/simple-source-files-instance-main-methods-jls.html) — đặc tả về compilation unit và lớp được khai báo ngầm.
3. Oracle, [Preview Features — Java 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — cờ `--enable-preview`, `--release`/`--source`.
4. Oracle, [Compact Source Files and Instance Main Methods — Java 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — dạng tính năng chuẩn và cách sử dụng `java.lang.IO`.
5. Oracle, [Java Language Changes by Release — Java 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận JEP 512 được chuẩn hóa, so sánh thay đổi từ JDK 24.
