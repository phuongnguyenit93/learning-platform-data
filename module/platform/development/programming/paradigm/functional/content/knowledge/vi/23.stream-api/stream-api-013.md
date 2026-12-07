# Giới hạn dùng lại Stream và quản lý nguồn tài nguyên cần đóng

Trong Java, `Stream<T>` cung cấp một cách diễn đạt pipeline biến đổi dữ liệu: chọn phần tử bằng `filter`, đổi giá trị bằng `map`, giới hạn bằng `limit`, rồi thu kết quả qua `toList`, `collect` hoặc `reduce`. Nhưng Stream **không phải một collection có thể duyệt lại tùy ý**. Nó được thiết kế như **một luồng xử lý chỉ dùng một lần**.

Một nhầm lẫn khác còn nguy hiểm hơn: nhiều Stream lấy dữ liệu từ `List` hoặc mảng không nắm giữ tài nguyên phải đóng, nhưng Stream trả về từ `Files.lines`, `Files.list` hoặc `Files.walk` có thể giữ **tệp hoặc thư mục đang mở**. Gọi một terminal operation như `findFirst` hoặc `count` **không thay thế cho việc đóng** tài nguyên ấy. Nếu hàm trả một Stream ra ngoài rồi đóng nguồn quá sớm, phép duyệt lười về sau có thể thất bại. Nếu không ai đóng, ứng dụng có nguy cơ rò file descriptor và cạn tài nguyên.

Bài thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Nội dung liên hệ trực tiếp với *lazy evaluation*, hợp thành hàm, dữ liệu bất biến và việc kiểm soát tác dụng phụ ở ranh giới hệ thống. Sau bài, bạn cần giải thích được vòng đời Stream, phân biệt **dùng lại nguồn dữ liệu** với **dùng lại chính đối tượng Stream**, viết được `try-with-resources` đúng chỗ và thiết kế API có quyền sở hữu tài nguyên rõ ràng.

> **Hai quy tắc trung tâm:** (1) Một đối tượng Stream thường chỉ được tạo thành **một pipeline và tiêu thụ một lần**. (2) Nếu Stream giữ tài nguyên cần đóng, **người sở hữu nó phải bảo đảm gọi `close()`**, ngay cả khi pipeline dừng sớm, gặp lỗi hoặc không được tiêu thụ.

## 1. Stream là pipeline, không phải bộ sưu tập

Một `List<T>` là cấu trúc dữ liệu lưu các phần tử. Một `Stream<T>` đại diện cho một pipeline xử lý các phần tử đến từ một nguồn. Nó có thể làm việc trên collection, mảng, file, generator hay những nguồn khác.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> source = List.of(1, 2, 3, 4);

Stream<Integer> pipeline = source.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10);

List<Integer> output = pipeline.toList();

System.out.println(output); // [20, 40]
~~~

Ở đây:

- `source` là **dữ liệu nguồn**. Ta có thể dùng danh sách này cho nhiều phép tính.
- `pipeline` là **một đối tượng Stream** đã gắn các phép biến đổi.
- `toList()` là **terminal operation**, yêu cầu kết quả và kết thúc quá trình sử dụng pipeline đó.

Các thao tác trung gian như `map` thường lười: chúng mô tả cách xử lý nhưng chưa nhất thiết duyệt từng phần tử khi được gọi. Tuy vậy, chính đối tượng Stream có **vòng đời sử dụng** và không được xem là một công thức có thể chạy lại mãi mãi.

### Một sơ đồ quan hệ

~~~text
                 List bất biến (nguồn dùng lại được)
                              |
               +--------------+--------------+
               |                             |
               v                             v
         source.stream()               source.stream()
               |                             |
          filter -> map                 filter -> count
               |                             |
               v                             v
           toList()                     count()
        [Stream đã dùng]             [Stream đã dùng]
~~~

Điều có thể tái sử dụng ở đây là **`List`**, không phải đối tượng Stream đang hoặc đã được tiêu thụ.

## 2. Vì sao không thể gọi hai terminal operations trên cùng một Stream?

Xét đoạn mã:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> names =
        List.of("An", "Bình", "Chi").stream();

long count = names.count(); // 3

// KHÔNG HỢP LỆ:
// var first = names.findFirst();
// Có thể ném IllegalStateException tại runtime.
~~~

Lần gọi `count()` đã tiêu thụ Stream. `findFirst()` không được phép bắt đầu một lần duyệt thứ hai trên cùng đối tượng.

Một terminal operation khác cũng có thể khiến Stream không được sử dụng tiếp:

~~~java
Stream<Integer> values = Stream.of(2, 4, 6);
boolean allEven = values.allMatch(n -> n % 2 == 0);

// Không dùng tiếp values.toList().
// Dù allMatch có thể dừng sớm, Stream vẫn đã được tiêu thụ.
~~~

**Short-circuit không làm Stream “còn dùng được một phần”.** Sau `findFirst`, `anyMatch`, `limit(...).findFirst()` hoặc terminal operation bất kỳ, đừng cố dùng phần tử chưa đọc bằng cách gọi terminal operation lần nữa trên cùng Stream.

### Giới hạn bắt đầu ngay từ cách nối pipeline

Về nguyên tắc, cùng một Stream không được phân nhánh để tạo hai pipeline độc lập:

~~~java
Stream<Integer> base = Stream.of(1, 2, 3);

Stream<Integer> doubled = base.map(n -> n * 2);

// KHÔNG NÊN:
// Stream<Integer> tripled = base.map(n -> n * 3);
// base đã được gắn vào một pipeline khác.
~~~

Java có thể phát hiện một số dạng sử dụng sai **ngay khi nối thao tác trung gian**, hoặc chỉ tại lúc tiêu thụ. Không nên phụ thuộc vào thời điểm cụ thể xảy ra `IllegalStateException`: quy tắc của API vẫn là **không tái sử dụng một đối tượng Stream đã được thao tác hoặc đã đóng**.

## 3. Vòng đời logic: tạo nguồn, nối stage, tiêu thụ và đóng

Có thể hình dung hai trục vòng đời liên quan nhưng khác nhau:

~~~text
Trục xử lý pipeline
  Tạo Stream -> nối intermediate operations -> terminal operation
                                               |
                                               v
                                         đã tiêu thụ

Trục tài nguyên
  Mở nguồn (nếu có) -> sử dụng nguồn -> close()
                                         |
                                         v
                                  đã giải phóng tài nguyên
~~~

Không phải mọi Stream đều có tài nguyên ngoài bộ nhớ cần đóng. Nhưng khi có, **“đã tiêu thụ” và “đã đóng nguồn” là hai sự kiện khác nhau**.

Một ví dụ ngắn:

~~~java
Stream<Integer> s = Stream.of(1, 2, 3);

long numberOfItems = s.count(); // Tiêu thụ Stream.
// s.close() không phải điều kiện để count() trả về.

// Không gọi thêm terminal operation trên s.
~~~

Đối với nguồn trong bộ nhớ này, việc không gọi `close()` thường không gây rò tài nguyên ngoài. Nhưng với Stream xuất phát từ file, **terminal operation không tự đảm bảo đóng tệp**. Đó là lý do phải thiết kế vòng đời tài nguyên ngay khi chọn nguồn.

### Không có `reset()` hay `rewind()`

Stream API không cung cấp phép đặt lại con trỏ duyệt để quay về đầu và chạy lại. Nếu cần kết quả một lần nữa, bạn phải **tạo Stream mới từ nguồn có thể tái duyệt**, hoặc **lưu kết quả đã tính vào dữ liệu có thể sử dụng lại**.

## 4. Dùng lại nguồn dữ liệu bằng cách tạo Stream mới

Một danh sách bất biến có thể làm nguồn cho nhiều pipeline:

~~~java
import java.util.List;

List<String> names =
        List.of("An", "Bình", "Chi", "Minh");

long count = names.stream().count();

List<String> longNames = names.stream()
        .filter(name -> name.length() >= 4)
        .toList();

boolean hasAn = names.stream()
        .anyMatch("An"::equals);

System.out.println(count);     // 4
System.out.println(longNames); // [Bình, Minh] nếu đếm ký tự Java theo String.length
System.out.println(hasAn);     // true
~~~

Mỗi lời gọi `names.stream()` tạo một **đối tượng Stream mới**. Tuy nhiên, nếu nguồn là collection mutable được nhiều nơi sửa, việc tạo Stream mới không tự làm dữ liệu bất biến hoặc chống sửa đồng thời. Muốn phép tính lặp lại có kết quả ổn định, nên dùng snapshot phù hợp:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>();
mutable.add("An");
mutable.add("Bình");

// Snapshot danh sách không sửa được qua API:
List<String> snapshot = List.copyOf(mutable);

long firstCount = snapshot.stream().count();
long secondCount = snapshot.stream().count();

System.out.println(firstCount == secondCount); // true
~~~

`List.copyOf` chỉ bảo đảm danh sách không sửa được qua giao diện và không giữ trực tiếp một danh sách mutable chưa an toàn; nếu phần tử là **đối tượng có thể sửa**, snapshot đó chưa tự bất biến sâu. Trong ví dụ, `String` bất biến nên tình huống đơn giản hơn.

## 5. Dùng `Supplier<Stream<T>>` khi cần tạo pipeline mới mỗi lần

Nếu một phần mã cần **tái chạy cùng cách xây pipeline**, hãy lưu **factory tạo Stream**, chứ không lưu đối tượng Stream đã tạo.

~~~java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Stream;

List<Integer> numbers = List.of(1, 2, 3, 4, 5);

Supplier<Stream<Integer>> positiveSquares = () ->
        numbers.stream()
               .filter(n -> n > 0)
               .map(n -> n * n);

long count = positiveSquares.get().count();

List<Integer> values = positiveSquares.get().toList();

System.out.println(count);  // 5
System.out.println(values); // [1, 4, 9, 16, 25]
~~~

Mỗi `get()` ở trên tạo một Stream mới. Sơ đồ:

~~~text
Supplier<Stream<T>>
      |
      +-- get() -> Stream #1 -> count()  -> kết thúc #1
      |
      '-- get() -> Stream #2 -> toList() -> kết thúc #2
~~~

**Đây là hợp đồng về factory**, không phải bản thân `Supplier` có phép thuật làm mới Stream. Một cài đặt sai có thể trả cùng đối tượng cũ:

~~~java
Stream<Integer> shared = Stream.of(1, 2, 3);

// Phản ví dụ: cả hai get() trả cùng một Stream.
Supplier<Stream<Integer>> broken = () -> shared;

long size = broken.get().count();

// broken.get().toList(); // Không hợp lệ: Stream cũ đã dùng.
~~~

Vì vậy, nếu API cần khả năng mở luồng mới, hãy ghi rõ **mỗi lần gọi factory trả một Stream chưa dùng**, và nếu Stream giữ tài nguyên cần đóng thì **ai chịu trách nhiệm đóng mỗi lần mở**.

### Factory không đồng nghĩa memoization

`Supplier<Stream<T>>` đúng nghĩa tạo Stream mới; memoize nó thành một Stream duy nhất lại **phá yêu cầu dùng một lần**. Nếu cần cache, hãy cache **dữ liệu đã vật chất hóa** hoặc một mô hình snapshot, không cache đối tượng Stream để chạy nhiều terminal operations.

## 6. Lưu kết quả với `toList` khi cần đọc nhiều lần

Đôi khi một pipeline tính toán tốn thời gian và kết quả không thay đổi. Thay vì chạy lại nguồn, có thể vật chất hóa kết quả:

~~~java
import java.util.List;

List<Integer> calculated = List.of(1, 2, 3, 4).stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .toList();

System.out.println(calculated.size());    // 2
System.out.println(calculated.get(0));   // 4

long sum = calculated.stream()
        .mapToLong(Integer::longValue)
        .sum();                          // 20
~~~

`Stream.toList()` có từ Java 16 và trả một **danh sách không sửa được**. Dữ liệu trong `calculated` có thể dùng lại vì nó là một `List`, không phải một Stream.

Đánh đổi:

| Cách làm | Lợi ích | Chi phí / giới hạn |
| --- | --- | --- |
| Tạo Stream mới từ List mỗi lần | Không cần giữ kết quả trung gian | Tính lại pipeline |
| `Supplier<Stream<T>>` | Diễn đạt được cách mở pipeline mới | Phải bảo đảm factory mới thật; nguồn I/O có chi phí mở |
| `toList()` rồi dùng List | Dùng lại kết quả, dễ kiểm tra | Giữ toàn bộ kết quả trong bộ nhớ |
| Giữ một Stream để đọc lại | Không được hỗ trợ | Vi phạm vòng đời một lần |

Với nguồn rất lớn hoặc vô hạn, không thể mặc định `toList()` là lựa chọn tốt: nó có thể tiêu thụ nhiều bộ nhớ hoặc không kết thúc nếu nguồn vô hạn.

## 7. `BaseStream.close()` và vì sao không phải Stream nào cũng cần đóng

Các giao diện Stream của Java kế thừa `BaseStream`, và `BaseStream` triển khai `AutoCloseable`. Do đó, Stream có phương thức `close()` và có thể đặt trong `try-with-resources`.

Nhưng **có thể đóng** không đồng nghĩa **luôn cần đóng**:

~~~java
import java.util.List;
import java.util.stream.Stream;

// Với nguồn List trong bộ nhớ, thường không có tài nguyên ngoài cần đóng.
List<Integer> values = List.of(1, 2, 3).stream()
        .map(n -> n * 2)
        .toList();

System.out.println(values); // [2, 4, 6]
~~~

Đối với Stream từ `List` hoặc mảng, việc gọi `close()` thường không có công việc đặc biệt nếu không gắn close handler. Trong khi đó, Stream dựa trên file/thư mục có thể nắm giữ handle hệ điều hành.

**Quy tắc thực dụng:**

- Nguồn trong bộ nhớ không có tài nguyên ngoài: thường không bắt buộc `try-with-resources`.
- Nguồn file, thư mục, socket hoặc tài nguyên có vòng đời: **đóng Stream hoặc chủ sở hữu tài nguyên được chỉ định rõ**.
- Không thể suy ra an toàn chỉ từ kiểu `Stream<T>` vì chữ ký này **không cho biết nguồn có cần đóng hay không**.

Vì vậy, một API trả Stream nên có tài liệu nêu **có phải đóng và ai chịu trách nhiệm đóng**.

## 8. `Files.lines`: mở nguồn và đọc dòng là hai thời điểm khác nhau

`Files.lines(path)` trả Stream đọc các dòng từ tệp. Phép gọi có thể **mở tệp** ngay; các dòng được lấy dần khi pipeline thực sự tiêu thụ.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlank(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank())
                .count();
    }
}
~~~

Hàm này sử dụng `try-with-resources` để đóng nguồn ngay khi tính xong hoặc thoát do lỗi. Trình tự:

~~~text
Files.lines(path)
  |
  | Có thể mở file -> IOException nếu mở thất bại
  v
Stream<String>
  |
  | filter(...) chỉ xây pipeline
  v
count()
  |
  | Đọc dòng; lỗi I/O lúc duyệt có thể được bọc
  v
Kết quả hoặc lỗi
  |
  v
Thoát try-with-resources -> close()
~~~

Hai nhóm ngoại lệ cần phân biệt:

1. **Khi mở:** `Files.lines` có thể ném checked `IOException`.
2. **Khi tiêu thụ:** một lỗi I/O xảy ra khi đọc các dòng trong pipeline lười có thể xuất hiện dưới dạng `UncheckedIOException`.

Bọc nguồn trong `try-with-resources` **không biến lỗi đọc thành thành công**; nó giải quyết trách nhiệm đóng tài nguyên ở cả đường đi thành công và thất bại. Ứng dụng vẫn cần chính sách báo lỗi và xử lý ngoài hàm này.

### Lấy vài dòng vẫn phải đóng tệp

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> firstUsefulLines(
        Path path,
        long maximum
) throws IOException {
    if (maximum < 0) {
        throw new IllegalArgumentException("maximum phải không âm");
    }

    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank())
                .limit(maximum)
                .toList();
    }
}
~~~

`limit(maximum)` cho phép dừng việc lấy kết quả sau số dòng mong muốn, nhưng **không tự gọi close**. Việc đóng xảy ra do `try-with-resources`.

Với một số file rất lớn, việc chỉ lấy vài dòng có thể tránh đọc toàn bộ nội dung. Tuy nhiên, một pipeline có `sorted` hoặc thao tác khác cần đệm nhiều phần tử vẫn có thể phải đọc nhiều dữ liệu trước khi trả đầu ra.

## 9. Short-circuit kết thúc việc duyệt, không tự giải phóng mọi tài nguyên

Các terminal operations như `findFirst`, `findAny`, `anyMatch`, `noneMatch` hoặc `allMatch` có thể dừng khi đã đủ thông tin. Điều đó chỉ nói về **nhu cầu phần tử**, không nói về chính sách đóng nguồn.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

static Optional<String> firstErrorLine(
        Path path
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> s.startsWith("ERROR:"))
                .findFirst();
    }
}
~~~

Dù tìm được một dòng đầu tiên rất sớm, chương trình vẫn rời khỏi khối `try` và gọi `close()` để giải phóng tài nguyên.

Không nên viết:

~~~java
// Phản ví dụ: thiếu quản lý tài nguyên.
//
// static Optional<String> unsafe(Path path) throws IOException {
//     return Files.lines(path)
//             .filter(s -> s.startsWith("ERROR:"))
//             .findFirst();
// }
~~~

Phản ví dụ này có thể để file còn mở lâu hơn cần thiết. Đừng dựa vào garbage collector hay thời điểm JVM dọn object để giải phóng tài nguyên có vòng đời rõ ràng.

**Chú ý:** nếu trong pipeline đã khởi chạy một tác dụng phụ ngoài, chẳng hạn ghi database hoặc gọi mạng, thì dừng sớm cũng **không tự hoàn nguyên** tác dụng phụ ấy. Đây là vấn đề điều phối hiệu ứng, khác với việc đóng Stream.

## 10. Đóng sớm và đóng đúng lúc: bài toán ownership

Một lỗi ngược lại với quên đóng là **đóng nguồn trước khi nơi dùng cần đọc nó**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

// Sai: Stream lười bị trả ra sau khi khối try đã close.
//
// static Stream<String> broken(Path path) throws IOException {
//     try (Stream<String> lines = Files.lines(path)) {
//         return lines.filter(s -> !s.isBlank());
//     }
// }
~~~

Khi `return` một Stream trung gian, thao tác `filter` chưa nhất thiết lấy các dòng. Khối `try` kết thúc ngay sau đó, khiến nguồn bị đóng. Người gọi về sau chạy `toList()` hoặc `count()` trên một pipeline không còn nguồn hợp lệ.

Đây là vấn đề **quyền sở hữu tài nguyên** (*resource ownership*). Ta cần trả lời ba câu hỏi:

- **Ai mở nguồn?** Hàm nào gọi `Files.lines`, `Files.list` hoặc một API tương đương?
- **Ai được phép tiêu thụ?** Hàm mở tự chạy terminal operation, hay trao Stream cho người gọi?
- **Ai có nghĩa vụ đóng?** Hàm mở, người gọi, hay một abstraction quản lý vòng đời?

Quy tắc nhất quán là: **bên nào chịu trách nhiệm toàn bộ phạm vi sử dụng Stream thì bên đó phải bảo đảm đóng nguồn theo hợp đồng**.

### Mô hình A: giữ Stream bên trong hàm

~~~java
static List<String> loadUsefulLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank()).toList();
    }
}
~~~

Hàm mở nguồn, tiêu thụ Stream, đóng nguồn rồi trả **dữ liệu đã vật chất hóa**. Người gọi không phải quan tâm chuyện đóng file.

### Mô hình B: trao quyền sở hữu Stream cho người gọi

~~~java
static Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path);
}

// Phía gọi:
try (Stream<String> lines = openLines(path)) {
    long count = lines.count();
    System.out.println(count);
}
~~~

Đoạn trên minh họa cú pháp trong một phương thức có sẵn biến `path` và xử lý `IOException`. Hàm `openLines` **trả Stream còn mở**; tài liệu API phải yêu cầu người gọi đóng. Đây là hợp đồng có thể dùng được, nhưng người gọi phải tuân thủ.

## 11. Viết API nhận hàm xử lý để giới hạn vòng đời Stream

Một thiết kế khác giúp **bảo đảm vùng tài nguyên** là không trả Stream trực tiếp, mà nhận một hàm sử dụng Stream và trả kết quả **đã tính xong**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;
import java.util.stream.Stream;

static <R> R withLines(
        Path path,
        Function<Stream<String>, R> use
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return use.apply(lines);
    }
}
~~~

Một lời gọi đúng:

~~~java
long count = withLines(
        path,
        lines -> lines.filter(s -> s.contains("ERROR")).count()
);
~~~

`withLines` quản lý mở/đóng, còn callback xác định phép tính trên các dòng. Điều này gần với mẫu *bracket* hoặc *scoped resource* trong lập trình hàm: **acquire → use → release**.

**Giới hạn quan trọng:** chữ ký generic `Function<Stream<String>, R>` của Java **không cấm** callback trả chính Stream, một Iterator hoặc một object giữ tham chiếu tới Stream để dùng sau. Ví dụ sau **sai về vòng đời**:

~~~java
// Không làm thế này:
// Stream<String> leaked = withLines(path, lines -> lines);
// leaked.count(); // Nguồn đã đóng khi withLines trả về.
~~~

Vì vậy, khi thiết kế API này, phải quy định rõ callback **chỉ trả kết quả đã vật chất hóa**, không trả một tính toán lười còn phụ thuộc tài nguyên. Nếu ứng dụng cần bảo đảm mạnh hơn, có thể chọn API đặc thù trả `List`, `long`, `Result` hoặc kết quả miền thay vì generic callback.

### Khi xử lý callback cũng có thể ném checked exception

`Function.apply` không khai báo checked exception. Nếu callback cần ném `IOException` riêng, một giao diện `ThrowingFunction<T,R,E>` và chính sách lan truyền lỗi tường minh có thể phù hợp. Đừng bắt mọi `Exception` rồi nuốt lỗi hoặc chỉ trả một chuỗi rỗng để “làm cho API dễ dùng”.

## 12. Nguồn thư mục: `Files.list`, `Files.walk` và `Files.find`

Không chỉ `Files.lines` mới cần đóng. Những thao tác duyệt hệ thống tệp như `Files.list`, `Files.walk` và `Files.find` cũng trả Stream có thể giữ **tài nguyên thư mục** mở trong quá trình duyệt.

### Liệt kê các mục trực tiếp trong thư mục

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<Path> directChildren(Path folder) throws IOException {
    try (Stream<Path> entries = Files.list(folder)) {
        return entries.toList();
    }
}
~~~

Ở đây, `Files.list` chỉ liệt kê một cấp con trực tiếp. Stream được đóng sau khi `toList` hoàn tất.

### Duyệt sâu theo giới hạn

~~~java
static List<Path> regularFiles(
        Path root,
        int maxDepth
) throws IOException {
    if (maxDepth < 0) {
        throw new IllegalArgumentException("maxDepth phải không âm");
    }

    try (Stream<Path> paths = Files.walk(root, maxDepth)) {
        return paths.filter(Files::isRegularFile)
                .toList();
    }
}
~~~

`Files.walk` có thể đọc các thư mục theo nhu cầu khi pipeline được tiêu thụ. Một số lỗi khi truy cập phát sinh **trong lúc duyệt** có thể được bọc trong `UncheckedIOException`. Ngoài ra, cây thư mục có thể thay đổi khi đang duyệt, nên kết quả không nên được xem mặc nhiên là snapshot nhất quán trước những thay đổi đồng thời.

### So sánh với `Files.readAllLines`

~~~java
List<String> lines = Files.readAllLines(path);
// Sau khi phương thức trả về thành công, kết quả là List<String>.
// Người gọi không phải giữ Stream đọc file còn mở.
~~~

`Files.readAllLines` phù hợp với tệp đủ nhỏ và nhu cầu có toàn bộ dữ liệu; nó có thể dùng bộ nhớ tỷ lệ với nội dung tệp. Ngược lại, `Files.lines` cho phép tiêu thụ từng dòng và có thể dừng sớm, đổi lại cần quản lý vòng đời tài nguyên trong khi duyệt.

**Tính lười không có nghĩa lúc nào cũng tốt hơn:** chọn cách đọc dựa trên kích thước, nhu cầu xử lý, độ rõ ràng và nghĩa vụ đóng nguồn.

## 13. `BufferedReader.lines()`: phân biệt ai sở hữu Reader

`BufferedReader.lines()` trả một Stream các dòng từ `BufferedReader`. Nhưng cần nhớ: **bản thân `BufferedReader` là tài nguyên được mở và phải đóng**. Không nên giả định chỉ đóng Stream từ `reader.lines()` sẽ luôn thay cho việc đóng Reader nếu API không thiết lập trách nhiệm đó.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> readWithReader(Path path)
        throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.lines()
                .filter(s -> !s.isBlank())
                .limit(10)
                .toList();
    }
}
~~~

Khối `try` quản lý trực tiếp `reader`, là đối tượng thực sự nắm giữ tài nguyên tệp trong ví dụ. Stream được tạo từ Reader chỉ được tiêu thụ **trong phạm vi Reader còn mở**.

Nếu muốn quản lý cả hai đối tượng tường minh:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path);
     Stream<String> lines = reader.lines()) {
    List<String> result = lines.limit(10).toList();
}
~~~

`reader` vẫn được đóng khi rời khối. Không nên trả `reader.lines()` ra ngoài `try` khi Reader đã đóng; đó là lỗi vòng đời tương tự mục 10.

## 14. `onClose`: gắn hành vi khi Stream được đóng

Stream API cho phép đăng ký close handler qua `onClose(Runnable)`. Handler chạy **khi `close()` được gọi**, không phải cứ terminal operation hoàn tất thì tự chạy.

~~~java
import java.util.stream.Stream;

Stream<String> words = Stream.of("a", "b", "c")
        .onClose(() -> System.out.println("Đóng Stream"));

long count = words.count();
System.out.println(count); // 3

// Dòng "Đóng Stream" chưa bắt buộc xuất hiện sau count().

words.close(); // Gọi close handler.
~~~

Đây là khác biệt quan trọng giữa **tiêu thụ** và **đóng**.

### Dùng `try-with-resources` để chạy close handler

~~~java
try (Stream<Integer> stream = Stream.of(1, 2, 3)
        .onClose(() -> System.out.println("Đã đóng"))) {

    System.out.println(stream.findFirst()); // Optional[1]
}

// Rời try -> close handler được chạy.
~~~

Nếu có nhiều close handlers, Java gọi chúng theo **thứ tự đăng ký**. Các handler còn lại vẫn được thử chạy ngay cả khi một handler ném exception; những exception tiếp theo có thể được giữ ở dạng *suppressed exceptions* theo hợp đồng của Stream.

Ví dụ minh họa thứ tự:

~~~java
Stream<String> stream = Stream.of("x")
        .onClose(() -> System.out.println("A"))
        .onClose(() -> System.out.println("B"));

stream.close();
// In A rồi B.
~~~

**Không lạm dụng `onClose` để gửi email, thu tiền hoặc thay đổi nghiệp vụ**. Close handler phù hợp nhất với trách nhiệm dọn dẹp tài nguyên và quan sát vòng đời. Với một hiệu ứng cần thực hiện đúng một lần ở mức nghiệp vụ, phải có cơ chế điều phối/transaction riêng thay vì trông chờ việc đóng Stream.

### Exception trong close handler

Nếu cleanup có thể thất bại, cần có chính sách ghi nhận lỗi và không làm mất nguyên nhân của lỗi chính. `try-with-resources` của Java có cơ chế *suppressed exception* khi cả thân `try` và thao tác đóng cùng phát sinh exception. Đừng tự viết một `finally` luôn ném lỗi mới che khuất lỗi gốc nếu có thể dùng `try-with-resources`.

## 15. `flatMap`, nguồn lồng nhau và vòng đời Stream con

Trong lập trình hàm, `flatMap` cho phép một phần tử nguồn tạo một Stream các phần tử con:

~~~java
import java.util.List;

var characters = List.of("ab", "cd").stream()
        .flatMap(word -> word.chars()
                .mapToObj(codePoint -> (char) codePoint))
        .toList();

System.out.println(characters); // [a, b, c, d]
~~~

Nếu callback của `flatMap` trả những Stream con có tài nguyên, cần hiểu thêm **hợp đồng đóng Stream con**. Stream `flatMap` của Java đóng mỗi Stream được ánh xạ sau khi các phần tử của nó được đưa vào quá trình xử lý theo hợp đồng API. Tuy vậy:

- Hàm tạo Stream con vẫn có thể gặp checked exception khi mở nguồn.
- Short-circuit và xử lý song song làm thời điểm thực thi khó quan sát hơn.
- Nếu code tạo/giữ các Stream con bên ngoài `flatMap`, chúng vẫn phải được quản lý đúng nơi sở hữu.
- Một lỗi khi mở Stream con cần được lan truyền/biểu diễn rõ, không nên bị nuốt.

Nếu chỉ cần đọc nhiều file nhỏ và lỗi phải được báo cho từng file, đôi khi **vòng lặp có `try-with-resources` riêng cho mỗi file** sẽ dễ kiểm soát hơn một pipeline lồng nhiều nguồn I/O.

Không suy ra rằng `map(path -> Files.lines(path))` tự quản lý tài nguyên: `map` chỉ tạo ra các **đối tượng Stream con** làm giá trị, không có trách nhiệm chung bắt buộc đóng chúng. Chọn đúng `flatMap` hoặc thiết kế vòng đời tường minh khi cần mở nhiều nguồn.

## 16. Một Stream đang dùng không nên chia sẻ giữa nhiều luồng

`parallelStream()` cho phép runtime chia công việc trên một Stream theo cơ chế song song được thiết kế. Nó **khác** việc lưu một đối tượng Stream rồi để hai thread tự ý gọi terminal operation trên cùng đối tượng ấy.

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> shared = List.of(1, 2, 3).stream();

// Không thiết kế hai task đồng thời cùng gọi:
// taskA: shared.count()
// taskB: shared.toList()
//
// Đây là dùng sai hợp đồng vòng đời một lần.
~~~

Một Stream không phải hàng đợi thread-safe có thể cho nhiều consumer độc lập đọc lại cùng phần tử. Nếu hai tác vụ cần xử lý cùng dữ liệu, mỗi tác vụ nên tạo **Stream riêng** từ một nguồn hỗ trợ truy cập phù hợp hoặc nhận một snapshot dữ liệu đã được tạo đúng cách.

Ngay cả khi dùng `parallel()`, callback cũng nên tránh sửa trạng thái mutable chia sẻ:

~~~java
List<Integer> doubled = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(doubled); // [2, 4, 6, 8]
~~~

`map` thuần giúp kết quả không phụ thuộc việc các phần tử được xử lý trên thread nào. Nhưng tính an toàn còn phụ thuộc chính nguồn và các đối tượng trong pipeline; `parallel()` không tự khiến mọi callback có I/O hoặc mutation trở nên an toàn.

## 17. Quản lý lỗi trong lúc duyệt và lúc đóng

Có thể gặp hai nhóm thất bại liên quan đến Stream có tài nguyên:

**Lỗi khi tiêu thụ:** đọc file hỏng, quyền truy cập thay đổi, thư mục biến mất, callback ném unchecked exception, v.v.

**Lỗi khi đóng:** đóng Reader hoặc close handler phát sinh exception.

`try-with-resources` đảm bảo nỗ lực gọi close kể cả khi thân `try` kết thúc bất thường. Nếu cả thân và close đều thất bại, Java giữ ngoại lệ chính và có thể gắn ngoại lệ đóng dưới dạng suppressed.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.count();
    }
}
~~~

Chữ ký `throws IOException` phản ánh lỗi mở nguồn. Nó **không bao phủ bằng kiểm tra tĩnh** mọi `UncheckedIOException` có thể xảy ra trong lúc duyệt. Khi API yêu cầu trả lỗi như dữ liệu, có thể chuyển các loại lỗi dự kiến tại ranh giới thành `Result<Long, ReadError>`, nhưng cần giữ nguyên nhân gốc và không bỏ qua nghĩa vụ đóng nguồn.

### Đừng dùng Stream để che hoàn toàn vòng đời tài nguyên

Một `Function<Path, Stream<String>>` có thể trông đơn giản, nhưng khi trả Stream trực tiếp, người gọi phải hiểu cả **khả năng lỗi khi mở, lỗi khi duyệt và trách nhiệm đóng**. Nếu điều đó quá khó sử dụng đúng, hãy thiết kế API mức cao hơn như `readMatchingLines(path)`, `countErrors(path)` hoặc `withLines(path, action)`.

## 18. Chọn giữa Stream lười và dữ liệu đã vật chất hóa

Không có một lựa chọn tốt nhất cho mọi trường hợp.

| Câu hỏi | Ưu tiên Stream lười | Ưu tiên dữ liệu đã vật chất hóa |
| --- | --- | --- |
| Dữ liệu rất lớn? | Có thể xử lý từng phần, tránh lưu toàn bộ | Cần kiểm soát bộ nhớ cẩn thận |
| Chỉ cần vài phần tử đầu? | `limit`, `findFirst` hữu ích | Phải tải trước dữ liệu không cần thiết |
| Kết quả cần đọc lại nhiều lần? | Phải tạo Stream mới và có thể đọc nguồn lại | `List` hoặc snapshot thường đơn giản hơn |
| Nguồn có thể thay đổi giữa hai lần đọc? | Hai pipeline có thể thấy hai thời điểm khác nhau | Snapshot có thể cung cấp đầu vào ổn định hơn |
| Có tài nguyên phải đóng? | Cần `try-with-resources` và ownership rõ | Tài nguyên có thể đóng trước khi trả dữ liệu |
| Kết quả quá lớn để giữ trong RAM? | Xử lý tăng dần thường phù hợp | Không phù hợp để chứa tất cả |
| Cần cache một kết quả ổn định? | Cache Stream là sai mô hình | Cache snapshot / giá trị phù hợp hơn |
| Có nhiều tác dụng phụ phải bảo đảm đúng một lần? | Stream trung gian không phải bộ điều phối thích hợp | Dùng quy trình I/O có hợp đồng riêng |

**Một điểm tinh tế:** dùng Stream lười không bảo đảm bộ nhớ O(1). `sorted`, `distinct`, `toList` và các thao tác stateful khác có thể lưu dữ liệu; hiệu năng thực tế cần xem toàn bộ pipeline chứ không chỉ kiểu `Stream<T>`.

## 19. Quy trình thiết kế API Stream an toàn

Khi viết một hàm trả Stream hoặc nhận Stream, hãy kiểm tra theo thứ tự:

1. **Xác định loại nguồn.** Nguồn là List, mảng, generator, file, thư mục hay một kết nối hạ tầng?
2. **Xác định tính tái tạo.** Có thể gọi `source.stream()` lần nữa không? Nếu chỉ có một nguồn one-shot như I/O hoặc generator có trạng thái, kết quả lần sau có giống lần trước không?
3. **Không tái sử dụng Stream.** Mỗi pipeline có một terminal operation phù hợp; muốn xử lý tiếp hãy tạo Stream mới hoặc lưu kết quả.
4. **Xác định ai mở và ai đóng.** Nếu nguồn có tài nguyên, tài liệu hóa ownership. Ưu tiên `try-with-resources` bao toàn bộ giai đoạn tiêu thụ.
5. **Kiểm tra sự lười của callback.** Hàm có trả Stream để dùng sau khi vùng tài nguyên đã đóng không? Có thao tác I/O nào khởi chạy ngay lúc tạo nguồn?
6. **Không trông chờ terminal tự close.** `findFirst`, `limit`, `count` hay `toList` không thay thế cleanup.
7. **Xử lý lỗi theo đúng giai đoạn.** Lỗi mở có thể checked; lỗi duyệt có thể unchecked; lỗi close cần giữ nguyên nhân.
8. **Tách tác dụng phụ khỏi phép biến đổi thuần.** Đừng đưa nghiệp vụ có hiệu ứng bắt buộc vào `peek` hoặc những callback có thể bị bỏ qua/tái sắp lịch.
9. **Cân nhắc trả kết quả đã vật chất hóa.** Nếu caller không cần xử lý lười, `List`, `Optional`, `long` hoặc giá trị miền thường có hợp đồng dễ dùng hơn.
10. **Kiểm tra hiệu năng và quyền sở hữu trong thử nghiệm.** Đo CPU/bộ nhớ, theo dõi file descriptor và thử cả đường lỗi hoặc short-circuit.

## 20. Kiểm thử vòng đời và sự tiêu thụ một lần

Khi test một API có Stream, đừng chỉ kiểm tra danh sách kết quả. Cần kiểm tra **nó có đóng khi thành công, khi lỗi và khi dừng sớm** hay không.

Có thể gắn một close handler để quan sát vòng đời trong một bài kiểm thử nhỏ:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger closes = new AtomicInteger();

try (Stream<Integer> s = Stream.of(1, 2, 3)
        .onClose(() -> closes.incrementAndGet())) {

    System.out.println(s.findFirst()); // Optional[1]
    System.out.println(closes.get());   // 0: chưa rời try.
}

System.out.println(closes.get());       // 1: close đã được gọi.
~~~

Điều này chứng minh cách `try-with-resources` kích hoạt close handler trên Stream thử nghiệm. Nó **không tự chứng minh** mọi implementation nguồn ngoài đã đóng đúng file hay kết nối; với nguồn thực, cần kiểm thử tích hợp và/hoặc cơ chế quan sát tài nguyên.

### Bộ tình huống nên kiểm tra

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Gọi hai terminal operations trên một Stream | Bị từ chối; không đưa vào logic sản phẩm |
| Tạo hai Stream từ cùng List | Mỗi lần tính được trên Stream mới |
| `findFirst` trên Stream có nguồn file | Dừng sớm nhưng vẫn close khi thoát phạm vi |
| Callback ném exception | Cleanup vẫn được thực hiện |
| Hàm trả Stream từ trong `try` đã đóng | Phải bị phát hiện là lỗi vòng đời |
| `Supplier<Stream<T>>` | Mỗi `get()` trả Stream mới theo hợp đồng |
| `onClose` | Chạy khi close, không mặc định sau terminal |
| `Files.walk` hoặc `Files.list` | Không rò handle thư mục |
| Nguồn Reader/Stream lồng nhau | Chủ sở hữu thực tế được đóng đúng |
| Parallel Stream | Không cùng tiêu thụ một Stream từ nhiều nơi; không mutation chia sẻ |

Nếu dùng một test kiểm tra số lần close, phải phân biệt **có gọi close** với **tài nguyên thực sự đã được giải phóng thành công**. Một close handler cũng có thể ném lỗi, nên kiểm thử đường thất bại phải có kỳ vọng tương ứng.

## 21. Các lỗi thiết kế thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Stream là collection có thể duyệt lại.” | Stream biểu diễn pipeline dùng một lần; tạo Stream mới từ collection nếu cần. |
| “Gọi `count()` xong vẫn có thể gọi `findFirst()`.” | Không trên cùng Stream. |
| “`findFirst()` chỉ đọc một phần nên còn một Stream sử dụng được.” | Dù short-circuit, pipeline đã kết thúc. |
| “Tất cả Stream đều phải close như file.” | Stream từ nguồn bộ nhớ thường không nắm tài nguyên ngoài; nguồn I/O cần quản lý đóng. |
| “Terminal operation tự đóng file.” | Không có bảo đảm chung; dùng `try-with-resources`. |
| “Stream luôn chưa động đến file trước terminal.” | Việc mở file có thể xảy ra khi tạo nguồn Stream. |
| “Trả Stream ra ngoài `try` sẽ giúp caller duyệt sau.” | Nguồn đã đóng; phải giữ vòng đời mở tới khi tiêu thụ xong. |
| “`Supplier<Stream<T>>` mặc định trả Stream mới.” | Phụ thuộc cài đặt factory; có thể trả sai cùng Stream cũ. |
| “Memoize Stream tiết kiệm thời gian tính.” | Cache Stream phá vòng đời một lần; cache kết quả hoặc tạo lại pipeline. |
| “`List.copyOf` và `toList()` bảo đảm bất biến sâu.” | Chúng không đóng băng các phần tử mutable. |
| “Đóng Stream kết thúc mọi tác dụng phụ đã khởi chạy.” | Close không tự hủy I/O nền hoặc hoàn nguyên giao dịch. |
| “Có `onClose` thì handler tự chạy sau `count()`.” | Chỉ chạy khi close được gọi. |
| “`parallelStream` cho nhiều người cùng đọc một Stream.” | Parallel là cơ chế xử lý một pipeline, không phải tái sử dụng Stream. |
| “Stream lười luôn tiết kiệm bộ nhớ.” | Stateful operations và terminal có thể phải giữ nhiều dữ liệu. |

## 22. Bài tập vận dụng

**Bài 1 — một Stream, hai terminal operations.** Tạo `Stream<Integer> s = List.of(1,2,3).stream()`. Sau `s.count()`, có thể gọi `s.findFirst()` không? Hãy viết hai cách sửa: tạo Stream mới từ List và vật chất hóa kết quả rồi dùng List nhiều lần.

**Bài 2 — factory đúng và sai.** So sánh `Supplier<Stream<Integer>> good = () -> numbers.stream()` với `Supplier<Stream<Integer>> bad = () -> sharedStream`. Vì sao chỉ một cách có thể dùng để tạo nhiều pipeline độc lập?

**Bài 3 — nguồn file.** Viết hàm đếm các dòng có chứa `"ERROR"` từ `Files.lines(path)`. Dùng `try-with-resources` và giải thích ngoại lệ nào có thể xảy ra khi mở, ngoại lệ nào có thể xảy ra lúc tiêu thụ.

**Bài 4 — short-circuit.** Một hàm dùng `Files.lines(path).filter(...).findFirst()`. Vì sao việc tìm thấy dòng ngay đầu file **không** miễn trách nhiệm đóng Stream?

**Bài 5 — lỗi đóng quá sớm.** Phân tích hàm `try (Stream<String> s = Files.lines(path)) { return s.filter(...); }`. Sau khi trả về, Stream có còn nguồn hợp lệ để duyệt không? Nêu hai mẫu thiết kế đúng.

**Bài 6 — `onClose`.** Tạo một Stream trong bộ nhớ có close handler tăng `AtomicInteger`. Kiểm tra giá trị trước/sau `count()`, sau đó trước/sau `close()`. Suy ra khác biệt giữa **tiêu thụ** và **đóng**.

**Bài 7 — duyệt thư mục.** Viết hàm lấy danh sách các tệp thường trong thư mục bằng `Files.list` hoặc `Files.walk`. Vì sao cần đóng Stream dù kết quả cuối đã là `List<Path>`?

**Bài 8 — BufferedReader.** Dùng `BufferedReader.lines()` để đọc năm dòng đầu. Đối tượng nào thực sự nắm giữ file? Vì sao cần bao `BufferedReader` trong `try-with-resources`?

**Bài 9 — một phép tính, nhiều lần đọc.** Một pipeline xử lý danh sách một triệu phần tử mất nhiều CPU, sau đó kết quả cần truy cập mười lần. Khi nào nên tạo lại Stream, khi nào nên lưu `toList()`? Nêu đánh đổi bộ nhớ và CPU.

**Bài 10 — Stream lồng nhau.** Một pipeline `map(path -> Files.lines(path))` có tạo các Stream con cần đóng không? `map` có tự đảm bảo đóng chúng không? Khi nào có thể dùng `flatMap` và khi nào vòng lặp `try-with-resources` rõ nghĩa hơn?

**Bài 11 — API có ownership.** Thiết kế `withLines(Path, Function<Stream<String>,R>)`. Tại sao callback không nên trả lại chính Stream để dùng sau khi hàm `withLines` kết thúc? Kiểu Java có tự cấm callback như vậy không?

**Bài 12 — song song.** Có nên dùng cùng một `Stream<Integer>` trong hai thread, một thread gọi `count()`, thread kia gọi `toList()`? Nếu hai luồng công việc cần dữ liệu giống nhau, cách chia sẻ nguồn an toàn hơn là gì?

**Bài 13 — vòng đời và lỗi.** Một terminal operation ném exception trong khi close handler cũng ném exception. `try-with-resources` quản lý các exception ấy ra sao? Vì sao không nên viết `finally` ném lỗi mới rồi che khuất lỗi chính?

**Bài 14 — short-circuit không hủy I/O.** Một `parallelStream` gọi dịch vụ thanh toán trong `map`, rồi `anyMatch` để tìm giao dịch thành công. Vì sao không thể kết luận chỉ một giao dịch đã được gửi? Hãy đề xuất ranh giới điều phối đáng tin cậy hơn.

**Gợi ý đối chiếu:** Bài 1: không; dùng `numbers.stream()` ở mỗi lần hoặc `List` đã tính. Bài 2: factory đúng tạo Stream mới, factory sai trả đối tượng đã dùng. Bài 3: checked `IOException` khi mở, `UncheckedIOException` có thể xảy ra lúc duyệt; `try` đóng nguồn. Bài 4: dừng duyệt không tự close. Bài 5: nguồn đóng quá sớm; trả kết quả đã vật chất hóa hoặc chuyển quyền sở hữu Stream còn mở cho caller. Bài 6: terminal không tự chạy `onClose`; `close()` mới chạy. Bài 7: nguồn duyệt thư mục có handle cần đóng. Bài 8: Reader nắm tài nguyên, đóng Reader. Bài 9: lưu kết quả khi kích thước hợp lý và được đọc lại nhiều lần. Bài 10: `map` không tự quản lý các Stream con, `flatMap` có hợp đồng đóng mapped stream nhưng phải xử lý lỗi mở; vòng lặp dễ rõ quyền sở hữu. Bài 11: callback trả Stream lười vượt vùng sử dụng tài nguyên; Java generic không ngăn. Bài 12: không chia sẻ Stream để chạy hai terminal; tạo Stream mới từ snapshot có thể đọc lại. Bài 13: lỗi đóng có thể thành suppressed. Bài 14: nhiều tác vụ có thể đã bắt đầu; tách quyết định thuần và bước I/O với transaction/idempotency.

---

**Ghi nhớ:** Một đối tượng Java `Stream<T>` **không phải collection có thể duyệt lại**: sau khi đã gắn vào pipeline hoặc tiêu thụ bằng terminal operation, không được tái sử dụng tùy ý. Nếu cần chạy lại, hãy tạo **Stream mới từ một nguồn phù hợp** hoặc **lưu kết quả vào cấu trúc dữ liệu**. Với Stream dựa trên file, thư mục hoặc tài nguyên ngoài, **tiêu thụ xong không đồng nghĩa đã đóng**: dùng `try-with-resources`, giữ đúng phạm vi tài nguyên và xác định rõ ai mở, ai dùng, ai đóng. Tính lười, short-circuit và parallelism làm cách đánh giá linh hoạt hơn, nhưng **không tự quản lý trách nhiệm I/O hoặc tác dụng phụ**.
