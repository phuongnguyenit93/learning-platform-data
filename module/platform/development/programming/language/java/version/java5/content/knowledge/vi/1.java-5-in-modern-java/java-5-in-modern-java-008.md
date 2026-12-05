# Biên dịch và thực hành các kiến thức Java 5 trên JDK còn được hỗ trợ

> **Chương:** Java 5 trong Java hiện đại  
> **Phạm vi:** Bài thực hành các tính năng xuất hiện từ Java 5 và tiếp tục hữu ích khi phát triển Java hiện nay: generics, enum, annotation, for-each, autoboxing/unboxing, varargs, Collections, Executor/Future, lock, atomic và Java Memory Model.  
> **Nguyên tắc:** Dùng JDK đang được duy trì; chỉ học cú pháp, API và cách làm vẫn phù hợp. Không cần cài hoặc chạy JDK 5.

## 1. Mục tiêu và môi trường

Sau bài học, bạn có thể:

1. Kiểm tra phiên bản JDK thực sự được dùng để biên dịch và chạy.
2. Phân biệt **phiên bản JDK đang chạy**, **mức tương thích khi biên dịch** và **thời điểm một tính năng được giới thiệu**.
3. Biên dịch, chạy hai chương trình hoàn chỉnh dùng các kiến thức nền tảng từ Java 5.
4. Đọc cảnh báo trình biên dịch và tránh các lỗi thường gặp với generic, boxing, varargs và lập trình đa luồng.
5. Hiểu vì sao `volatile`, `AtomicInteger`, `ReentrantLock` và `Future.get()` phục vụ các nhu cầu đồng bộ khác nhau.

### Chọn JDK

Tại thời điểm biên soạn (tháng 12/2026), **JDK 21 LTS** hoặc **JDK 25 LTS** là những lựa chọn phù hợp để thực hành, với điều kiện dùng bản phân phối còn được nhà cung cấp cập nhật bản vá. Ví dụ bên dưới dùng các API tiêu chuẩn hiện diện trên cả hai phiên bản. Chu kỳ hỗ trợ, điều khoản phân phối và thời hạn cập nhật có thể khác nhau theo nhà cung cấp; kiểm tra lại trước khi triển khai sản phẩm.

Mở Terminal, PowerShell hoặc Command Prompt:

```text
java -version
javac -version
```

Cả hai phải thực thi được và nên trỏ đến **cùng bộ JDK chủ đích**. Nếu máy có nhiều bản Java, kiểm tra `JAVA_HOME` và `PATH`; riêng Windows có thể dùng `where java` và `where javac`, còn macOS/Linux dùng `which java` và `which javac`.

**Điểm phân biệt quan trọng:**

| Khái niệm | Ý nghĩa trong bài |
| --- | --- |
| Java 5 | Mốc lịch sử của các tính năng/API đang học; không phải JDK cần cài. |
| JDK 21/25 | Bộ công cụ hiện đại dùng để `javac` và `java` thực thi. |
| `--release 8` | Yêu cầu trình biên dịch dùng cú pháp, API chuẩn và định dạng class tương thích Java 8; bài tập chủ ý chỉ dùng các tính năng có từ Java 5. |
| `--release 5` | Không phải mục tiêu hợp lệ trên JDK hiện đại được chọn; đừng dùng nó để thử học Java 5. |

`javac --release` hỗ trợ một tập phiên bản cũ có giới hạn, được công bố bằng `javac --help` của JDK đang cài. Trên JDK 21/25, `--release 8` là mốc thực hành hữu dụng vì Java 8 vẫn bao gồm các tính năng Java 5. **Biên dịch được với `--release 8` không có nghĩa đã kiểm thử trên JVM Java 8**, và càng không có nghĩa chương trình có thể chạy trên JVM Java 5.

## 2. Bài thực hành A: cú pháp Java 5 vẫn dùng hằng ngày

Tạo tệp **`Java5Essentials.java`** (UTF-8) với nội dung hoàn chỉnh sau:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.ArrayList;
import java.util.List;

public class Java5Essentials {

    enum Level {
        BASIC, ADVANCED
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface ExerciseNote {
        String value();
    }

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }

        @Override
        public String toString() {
            return "Box[" + value + "]";
        }
    }

    @ExerciseNote("Tong cac so")
    static int sum(int... numbers) {
        int total = 0;
        for (int number : numbers) {
            total += number;
        }
        return total;
    }

    public static void main(String[] args) throws NoSuchMethodException {
        List<Integer> scores = new ArrayList<Integer>();
        scores.add(10);                 // int -> Integer: autoboxing
        scores.add(20);
        Integer boxed = 30;             // autoboxing
        scores.add(boxed);

        int total = 0;
        for (Integer score : scores) {  // for-each trên collection
            total += score;             // Integer -> int: unboxing
        }

        Box<Level> selection = new Box<Level>(Level.ADVANCED);
        int unboxed = boxed;            // unboxing

        ExerciseNote note = Java5Essentials.class
                .getDeclaredMethod("sum", int[].class)
                .getAnnotation(ExerciseNote.class);

        System.out.println("Tong (for-each) = " + total);
        System.out.println("Tong (varargs) = " + sum(10, 20, 30));
        System.out.println("Gia tri Box<Level> = " + selection);
        System.out.println("Unboxing = " + unboxed);
        System.out.println("Annotation = " + note.value());
    }
}
```

### Phân tích theo tính năng

| Tính năng từ Java 5 | Chỗ xuất hiện trong bài | Lợi ích và quy tắc hiện nay |
| --- | --- | --- |
| **Generics** | `Box<T>`, `Box<Level>`, `List<Integer>` | Trình biên dịch kiểm tra kiểu, giảm ép kiểu khi lấy dữ liệu. Tránh dùng *raw type* như `List` không có tham số kiểu. |
| **Enum** | `Level.BASIC`, `Level.ADVANCED` | Biểu diễn một tập giá trị cố định an toàn kiểu. Không dùng `ordinal()` làm mã lưu trữ lâu dài vì thứ tự khai báo có thể thay đổi. |
| **Annotation** | `@Override`, `@ExerciseNote` | Gắn thông tin cho trình biên dịch, công cụ hoặc runtime. Chỉ annotation có `@Retention(RUNTIME)` mới có thể được truy vấn qua reflection lúc chạy. |
| **Enhanced for** | `for (Integer score : scores)` | Duyệt phần tử của mảng hoặc `Iterable` ngắn gọn; không tự ý thay đổi cấu trúc `ArrayList` đang duyệt. |
| **Autoboxing/unboxing** | `scores.add(10)`, `int unboxed = boxed` | Tự chuyển `int` và `Integer` khi cần; vẫn có thể phát sinh `NullPointerException` khi unbox một `Integer` bằng `null`. |
| **Varargs** | `sum(int... numbers)` | Gọi `sum(10, 20, 30)`; trong thân hàm, `numbers` là một mảng `int[]`. |

Trong ví dụ, `Box<T>` là một kiểu generic *do bài tập tự định nghĩa*. Generics Java sử dụng **type erasure**: `Box<String>` và `Box<Integer>` không biến thành hai lớp runtime riêng; vì vậy không thể kiểm tra `instanceof List<String>`. Để viết phương thức chấp nhận nhiều kiểu, dùng tham số kiểu hoặc wildcard có ràng buộc thích hợp, thay vì ép kiểu không kiểm soát.

`Integer` có thể bằng `null`, còn `int` thì không. Khi cần so sánh **giá trị** của hai đối tượng `Integer`, dùng `equals()` hoặc unbox có kiểm tra `null`; đừng dựa vào `==` giữa các wrapper. Với varargs chứa kiểu generic, cần quan tâm cảnh báo *heap pollution*; bài tập dùng `int...` để không tạo trường hợp đó.

## 3. Bài thực hành B: Executor, Future, lock và atomic

Java 5 cung cấp nhiều API của `java.util.concurrent` vẫn dùng trong phần mềm hiện đại. Bài sau gửi các công việc tính bình phương vào một thread pool, đồng thời đếm số công việc hoàn thành bằng hai cơ chế độc lập: `AtomicInteger` và `ReentrantLock`.

Tạo tệp **`Java5ConcurrencyLab.java`** trong cùng thư mục:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.ReentrantLock;

public class Java5ConcurrencyLab {

    static final class LockedCounter {
        private final ReentrantLock lock = new ReentrantLock();
        private int value;

        void increment() {
            lock.lock();
            try {
                value++;
            } finally {
                lock.unlock();
            }
        }

        int get() {
            lock.lock();
            try {
                return value;
            } finally {
                lock.unlock();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final AtomicInteger atomicCount = new AtomicInteger();
        final LockedCounter lockedCount = new LockedCounter();

        ExecutorService pool = Executors.newFixedThreadPool(3);
        List<Future<Integer>> results = new ArrayList<Future<Integer>>();

        try {
            for (int i = 1; i <= 6; i++) {
                final int number = i;

                Future<Integer> result = pool.submit(new Callable<Integer>() {
                    @Override
                    public Integer call() {
                        atomicCount.incrementAndGet();
                        lockedCount.increment();
                        return number * number;
                    }
                });

                results.add(result);
            }

            int sumOfSquares = 0;
            for (Future<Integer> result : results) {
                sumOfSquares += result.get();
            }

            System.out.println("Tong binh phuong = " + sumOfSquares);
            System.out.println("Atomic counter = " + atomicCount.get());
            System.out.println("Locked counter = " + lockedCount.get());
        } finally {
            pool.shutdown();
        }
    }
}
```

**Vì sao kết quả không phụ thuộc thứ tự các luồng?** Mỗi công việc tính bình phương của một số cố định; vòng lặp tổng hợp kết quả theo danh sách `Future`, bất kể công việc nào hoàn tất trước. Cả hai bộ đếm sử dụng đồng bộ đúng nên cùng tăng đúng sáu lần. `Future.get()` đợi công việc hoàn thành và chuyển giá trị trả về hoặc lỗi sang luồng gọi.

`ExecutorService` quản lý công việc và vòng đời các luồng. `submit(Callable<T>)` trả về `Future<T>`; `get()` có thể chặn, ném `ExecutionException` khi công việc lỗi, hoặc `InterruptedException` khi luồng chờ bị ngắt. Đối với hệ thống thực tế, cân nhắc `get(timeout, unit)`, xử lý hủy công việc, bảo toàn cờ ngắt khi bắt `InterruptedException` và đóng executor trong mọi nhánh. Ở đây `finally` luôn gọi `shutdown()`; cách này ngừng nhận công việc mới, **không đợi** các công việc đang chạy kết thúc. Bài tập đã gọi `get()` cho từng công việc trước khi in kết quả.

Khi xử lý tải lớn, thread pool và hàng đợi cần giới hạn, có chính sách từ chối và theo dõi tài nguyên phù hợp. `Executors.newFixedThreadPool(...)` thuận tiện để học, nhưng sử dụng hàng đợi không giới hạn kích thước; không nên mặc định dùng cấu hình này cho mọi hệ thống sản xuất.

### Phân biệt các cơ chế đồng bộ

| Công cụ | Đảm bảo chính | Dùng khi |
| --- | --- | --- |
| `volatile` | Hiển thị giá trị giữa các luồng và thiết lập quan hệ *happens-before* theo quy tắc Java Memory Model. | Cờ trạng thái đơn giản được đọc/ghi độc lập. |
| `AtomicInteger` | Các phép như `incrementAndGet()` cập nhật nguyên tử, không làm mất lượt tăng vì tranh chấp. | Bộ đếm hoặc trạng thái đơn giản được hỗ trợ bởi thao tác atomic. |
| `ReentrantLock` | Loại trừ tương hỗ cho một **khối thao tác**, kèm bảo đảm hiển thị bộ nhớ khi lock/unlock. | Phải bảo vệ nhiều bước và bất biến chung. Luôn giải phóng trong `finally`. |
| `Future<T>` | Đại diện kết quả tác vụ, hỗ trợ chờ, kiểm tra trạng thái và hủy. | Lấy kết quả hoặc lỗi của tác vụ bất đồng bộ. |
| `ConcurrentHashMap` / `BlockingQueue` | Cấu trúc dữ liệu đồng thời chuyên dụng. | Chia sẻ dữ liệu hoặc truyền công việc giữa luồng thay vì tự khóa `HashMap`/`ArrayList` tùy tiện. |

Ví dụ một cờ dừng có khả năng quan sát giữa các luồng:

```java
final class StopSignal {
    private volatile boolean stopRequested;

    void requestStop() {
        stopRequested = true;
    }

    boolean isStopRequested() {
        return stopRequested;
    }
}
```

Đây là **cờ tín hiệu**, không phải bộ đếm. `volatile int count` với `count++` vẫn không an toàn: phép tăng gồm đọc, tính và ghi nên hai luồng có thể ghi đè kết quả của nhau. Dùng `AtomicInteger.incrementAndGet()` hoặc khóa phù hợp. Với một luồng thực sự đang chờ tác vụ, các cơ chế như ngắt, `Future.cancel(true)` hoặc primitive đồng bộ thường phù hợp hơn vòng lặp kiểm tra cờ liên tục.

### Java Memory Model còn quan trọng ra sao?

Các quy tắc được củng cố từ Java 5 (JSR 133) tiếp tục quyết định khi nào một luồng nhìn thấy thay đổi của luồng khác. Quan hệ **happens-before** biểu đạt thứ tự và khả năng quan sát được đảm bảo, không đồng nghĩa mọi tác vụ chạy theo một lịch cố định:

- Ghi vào trường `volatile` xảy ra *happens-before* thao tác đọc tiếp theo trên chính trường đó theo quy tắc mô hình bộ nhớ.
- Nhả khóa (`unlock`) xảy ra *happens-before* lần lấy thành công cùng khóa về sau.
- Các thao tác trước khi gửi một công việc vào `ExecutorService` được nhìn thấy bởi công việc đó theo bảo đảm API; các thao tác trong công việc xảy ra *happens-before* những thao tác sau `Future.get()` thành công tại luồng nhận.

Vì thế, không cần thêm `volatile` cho hai bộ đếm trong bài thực hành: `AtomicInteger` và `ReentrantLock` đã cung cấp đồng bộ phù hợp.

## 4. Biên dịch và chạy trên JDK hiện đại

Đặt **hai tệp `.java`** ở cùng một thư mục và chạy các lệnh từ thư mục đó. Các lệnh bên dưới có thể dùng trong PowerShell, Command Prompt và shell trên macOS/Linux.

```shell
mkdir out
javac -encoding UTF-8 --release 8 -Xlint:all -d out Java5Essentials.java Java5ConcurrencyLab.java
java -cp out Java5Essentials
java -cp out Java5ConcurrencyLab
```

Nếu thư mục `out` đã tồn tại, bỏ qua lệnh `mkdir out`. Tùy cấu hình terminal, hiển thị tiếng Việt có dấu có thể cần đặt mã hóa UTF-8 cho giao diện; các chuỗi in ra trong hai ví dụ chỉ dùng ASCII để dễ đối chiếu.

**Kết quả dự kiến của bài A:**

```text
Tong (for-each) = 60
Tong (varargs) = 60
Gia tri Box<Level> = Box[ADVANCED]
Unboxing = 30
Annotation = Tong cac so
```

**Kết quả dự kiến của bài B:**

```text
Tong binh phuong = 91
Atomic counter = 6
Locked counter = 6
```

Thứ tự thực thi *bên trong* thread pool có thể khác nhau, nhưng các dòng và giá trị trên vẫn cố định theo cách chương trình tập hợp kết quả.

### Đọc đầu ra của trình biên dịch

- `-encoding UTF-8`: đọc source ở mã hóa UTF-8 để tránh lỗi ký tự trên máy có cấu hình khác.
- `--release 8`: biên dịch theo API/cú pháp Java 8 và sinh class tương ứng, dù `javac` đang chạy trên JDK 21/25. Vì chương trình chỉ dùng cú pháp và API cốt lõi từ Java 5, đây là cách kiểm tra có tính thực dụng trên JDK đang được duy trì.
- `-Xlint:all`: hiện cảnh báo có ích như dùng raw generic, ép kiểu không kiểm tra, API đã bị deprecate hoặc vấn đề varargs. Không tắt cảnh báo hàng loạt để tạo bản build “sạch”.
- `-d out`: đưa tệp `.class` vào thư mục `out`.
- `-cp out`: cho JVM tìm thấy lớp đã biên dịch khi chạy.

Có thể kiểm tra cấp bytecode của chương trình:

```shell
javap -verbose -classpath out Java5Essentials
```

Trong đầu ra tìm `major version: 52`, tương ứng **Java 8 class file**. Tính năng `enum`, generic hay annotation có nguồn gốc Java 5 vẫn hoạt động ở định dạng class mới hơn. Nếu ứng dụng chỉ chạy trên JDK hiện tại, có thể bỏ `--release 8` để biên dịch theo mức mặc định của JDK đó; còn nếu phải hỗ trợ một runtime cụ thể, chọn `--release` tương ứng và kiểm thử trực tiếp trên runtime ấy.

### Lỗi thường gặp và hướng xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy `javac` | Mới có runtime hoặc `PATH` chưa trỏ đúng JDK. | Cài JDK được duy trì; sửa `JAVA_HOME`/`PATH` rồi kiểm tra lại phiên bản. |
| `error: release version 5 not supported` | JDK hiện tại không còn biên dịch nhắm tới Java 5. | Dùng `--release 8` cho bài tập hoặc mức hỗ trợ phù hợp với runtime sản phẩm; không quay lại dùng JDK 5. |
| `UnsupportedClassVersionError` | Runtime chạy cũ hơn định dạng class được tạo. | Kiểm tra `java -version` và cấu hình `--release`; dùng runtime tương thích. |
| `unchecked` hoặc `rawtypes` | Raw generic, cast thiếu bảo đảm kiểu. | Khai báo đầy đủ kiểu; xem lại API và nguồn dữ liệu trước khi cân nhắc `@SuppressWarnings` phạm vi hẹp. |
| `NullPointerException` ở chỗ dùng `Integer` | Tự unbox giá trị `null` thành `int`. | Kiểm tra `null` hoặc thiết kế kiểu dữ liệu có giá trị hợp lệ rõ ràng. |
| Chương trình không kết thúc sau khi dùng thread pool | Quên quản lý vòng đời `ExecutorService`. | Gọi `shutdown()`/`awaitTermination(...)`, xử lý timeout, ngắt và hủy tùy yêu cầu. |
| Tổng đếm sai khi chạy đa luồng | Dùng `count++` trên biến chia sẻ thiếu đồng bộ. | Dùng `AtomicInteger`, khóa, hoặc cấu trúc đồng thời phù hợp. |

## 5. Bài tập tự làm và tiêu chí kiểm tra

1. Thêm `Level.INTERMEDIATE` rồi tạo `Box<Level>` mới. Kiểm tra rằng không thể gán `Box<Level>` vào biến `Box<String>`.
2. Viết phương thức `average(int... values)` có xử lý rõ ràng khi mảng rỗng; thử với 0, 1 và nhiều tham số.
3. Đổi bài B thành tính **tổng lập phương của 1 đến 6**; giữ hai bộ đếm cùng giá trị 6. Kết quả tổng cần là **441**.
4. Thêm `get(5, TimeUnit.SECONDS)` cho `Future` và xác định cần xử lý những ngoại lệ nào khi timeout, công việc thất bại hoặc luồng bị ngắt.
5. Chủ động tạo một ví dụ `Integer nullable = null; int value = nullable;` để quan sát lỗi unboxing, sau đó sửa bằng cách kiểm tra giá trị hoặc tránh cho wrapper ở trạng thái `null`.

Bạn hoàn thành bài khi: hai lớp biên dịch bằng JDK 21/25 với `--release 8`; kết quả khớp phần 4; giải thích được vì sao `--release 8` khác “dùng JDK 8”; phân biệt được `volatile` với cập nhật nguyên tử; và hiểu tại sao `ExecutorService` cần được đóng dù tác vụ đã gửi xong.

## 6. Áp dụng kiến thức Java 5 trong dự án hôm nay

Hãy **giữ** generics, enum, annotation, for-each, boxing có kiểm soát, varargs với kiểu an toàn, cùng `java.util.concurrent` và Java Memory Model như kiến thức nền. Trong code hiện đại, các tiện ích ra đời sau Java 5 như diamond operator, lambda, streams, records, virtual threads hoặc try-with-resources có thể làm code ngắn và phù hợp hơn khi dự án cho phép; riêng bài này chủ ý dùng những API/cú pháp có nguồn gốc Java 5 để thấy nền tảng vẫn còn giá trị.

Đừng chọn JDK 5, API cũ bị ngừng duy trì hoặc cơ chế triển khai đã lỗi thời chỉ để tái tạo môi trường quá khứ. Khi đánh giá một API cho dự án thực tế, luôn đối chiếu tài liệu của **phiên bản JDK đang sử dụng**, trạng thái deprecation và khuyến nghị hiện hành.

### Tài liệu chính thức để tra cứu

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — xác minh dòng JDK và thời hạn hỗ trợ theo chính sách Oracle; không suy diễn chính sách này cho mọi nhà cung cấp.
- [`javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `-Xlint`, `-d` và giới hạn mức biên dịch.
- [`java.util.concurrent` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — các đảm bảo *happens-before* và các công cụ đồng thời.
- [`ExecutorService` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — `submit`, `Future`, `shutdown`, `awaitTermination` và vòng đời executor.
- [Java Language Specification, chương 17](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html) — luồng, đồng bộ và Java Memory Model.
