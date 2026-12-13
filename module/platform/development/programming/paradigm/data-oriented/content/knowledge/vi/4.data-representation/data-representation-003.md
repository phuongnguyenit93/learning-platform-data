# Java record: biểu diễn giá trị và giới hạn của tính bất biến nông

Trong **Data Oriented Programming (DOP)**, thiết kế thường bắt đầu từ hình dạng dữ liệu, hợp đồng hợp lệ và cách dữ liệu đi qua các phép biến đổi. Java `record` là công cụ hữu ích cho hướng tiếp cận này: khai báo ngắn gọn một nhóm giá trị có tên, có kiểu, được gắn với nhau và được truy cập thông qua API rõ ràng.

Tuy nhiên, **`record` không đồng nghĩa với bất biến sâu**. Các trường của record không thể được gán lại sau khi khởi tạo, nhưng đối tượng mà trường tham chiếu đến vẫn có thể thay đổi. Hiểu giới hạn ấy là điều kiện để xây dựng mã dễ kiểm tra, giảm trạng thái biến đổi ngoài ý muốn và lựa chọn biểu diễn phù hợp khi ứng dụng cần hiệu năng cao.

Bài học thuộc chương **Biểu diễn dữ liệu**, tập trung vào cú pháp Java record, hợp đồng giá trị, quy tắc bình đẳng, sao chép phòng vệ, giới hạn hiệu năng và cách đặt record vào một luồng xử lý dữ liệu. Ví dụ sử dụng **Java 16 trở lên**, thời điểm record trở thành tính năng chính thức của ngôn ngữ.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Khai báo record và giải thích constructor, accessor, `equals`, `hashCode`, `toString` được tạo tự động.
2. Phân biệt **trường không thể gán lại**, **đối tượng tham chiếu có thể thay đổi**, và **bất biến sâu**.
3. Viết compact constructor để kiểm tra và chuẩn hóa dữ liệu ngay khi khởi tạo.
4. Sao chép phòng vệ đúng hướng khi record chứa `List`, mảng hoặc đối tượng mutable.
5. Nhận diện bẫy về `equals`/`hashCode` của record chứa mảng hoặc thành phần có trạng thái biến đổi.
6. Dùng record làm hợp đồng dữ liệu đầu vào/đầu ra, tách phép xử lý khỏi trạng thái của bản ghi và biết khi nào nên chọn cấu trúc khác.

## 2. Record là gì?

Một **record class** là dạng lớp được Java hỗ trợ để biểu diễn một tập thành phần dữ liệu cố định. Ví dụ, một sự kiện học tập gồm mã học viên, mã khóa học, số giây đã học và kết quả:

~~~java
// LearningEvent.java
import java.util.Objects;

public record LearningEvent(
        String learnerId,
        String courseId,
        long secondsSpent,
        Outcome outcome
) {
    public enum Outcome {
        STARTED, COMPLETED
    }

    public LearningEvent {
        learnerId = Objects.requireNonNull(learnerId, "learnerId").strip();
        courseId = Objects.requireNonNull(courseId, "courseId").strip();
        Objects.requireNonNull(outcome, "outcome");

        if (learnerId.isEmpty() || courseId.isEmpty()) {
            throw new IllegalArgumentException("Mã định danh không được rỗng");
        }
        if (secondsSpent < 0) {
            throw new IllegalArgumentException("Số giây không được âm");
        }
    }
}
~~~

Record khai báo bốn **component**. Java tạo ra các thành phần cơ bản tương ứng:

| Thành phần | Với `LearningEvent` | Ý nghĩa |
| --- | --- | --- |
| Trường instance | `private final String learnerId`, v.v. | Không thể gán lại tham chiếu/giá trị trường sau xây dựng |
| Constructor chính thức (canonical constructor) | Nhận bốn tham số đúng thứ tự component | Khởi tạo đầy đủ trạng thái record |
| Accessor | `learnerId()`, `courseId()`, `secondsSpent()`, `outcome()` | Đọc giá trị component; không phải `getLearnerId()` |
| `equals(Object)` | So sánh record cùng kiểu theo các component | Định nghĩa bình đẳng dựa trên thành phần |
| `hashCode()` | Tính mã băm từ các component | Dùng trong `HashMap`/`HashSet` |
| `toString()` | Chuỗi mô tả kiểu và giá trị component | Hữu ích khi ghi log, gỡ lỗi; không phải định dạng dữ liệu chính thức |

Ở ví dụ này, `public LearningEvent { ... }` là **compact canonical constructor**: ta kiểm tra và chuẩn hóa các tham số; trình biên dịch tự gán các trường từ giá trị tham số *sau khi* phần thân constructor kết thúc.

~~~java
var a = new LearningEvent(
        " L01 ", "C02", 180, LearningEvent.Outcome.COMPLETED
);
var b = new LearningEvent(
        "L01", "C02", 180, LearningEvent.Outcome.COMPLETED
);

System.out.println(a.learnerId()); // L01 (đã loại khoảng trắng hai đầu)
System.out.println(a.equals(b));   // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

Ở đây, bình đẳng theo component đúng với điều ta mong đợi, vì `String`, `long` và `enum` đều có ngữ nghĩa phù hợp cho một giá trị sự kiện.

### 2.1. Record rút gọn mã lặp, nhưng vẫn là một lớp Java

Record không phải một bản ghi thụ động chỉ có cú pháp đặc biệt. Nó có thể có:

- Phương thức instance và phương thức `static`.
- Constructor phụ, nhưng constructor phụ phải ủy quyền đến canonical constructor bằng `this(...)`.
- Khối kiểm tra và chuẩn hóa trong compact constructor.
- Triển khai interface (`implements`), kể cả interface mà các thành phần khác trong hệ thống dùng chung.

Đổi lại, record có một số giới hạn có chủ đích:

- Record ngầm định là `final` và kế thừa `java.lang.Record`; không thể kế thừa một lớp khác hay được lớp khác kế thừa.
- Không thể khai báo thêm trường **instance** ngoài các component; có thể có trường `static`.
- Không có cơ chế setter tự sinh và không thể gán lại các trường component đã khởi tạo.
- Record biểu lộ công khai cấu trúc dữ liệu qua tên và kiểu component. Vì vậy, thay đổi component có thể là thay đổi hợp đồng API với bên gọi.

> Mẫu thiết kế phù hợp: dùng record để biểu diễn **“một giá trị gồm những thành phần nào”**. Đặt hoạt động biến đổi dài hạn, giao tiếp I/O hoặc orchestration ở các hàm và service có trách nhiệm rõ ràng.

### 2.2. So với lớp Java thông thường

Một lớp `final` viết thủ công cũng có thể bất biến và có `equals`/`hashCode` đúng. Record không sở hữu độc quyền các đặc tính đó; ưu thế của record là **làm rõ ý định biểu diễn dữ liệu** và giảm mã lặp.

| Tiêu chí | Record | Lớp thường |
| --- | --- | --- |
| Khai báo thành phần dữ liệu | Ngắn gọn, component là một phần công khai của hợp đồng | Chủ động chọn trường, constructor, getter |
| `equals`/`hashCode`/`toString` | Có bản sinh tự động | Tự viết hoặc dùng công cụ sinh |
| Gán lại trường instance | Component field là `final` | Có thể chọn `final` hoặc mutable |
| Che giấu biểu diễn nội bộ | Hạn chế vì component và accessor là phần API | Có thể ẩn biểu diễn linh hoạt hơn |
| Kế thừa lớp | Không | Có thể, tùy thiết kế |
| Điều khiển layout bộ nhớ | Không bảo đảm layout liên tục | Cũng không tự bảo đảm; phụ thuộc biểu diễn và JVM |

## 3. Ba khái niệm bất biến cần phân biệt

**Bất biến của liên kết trường (field immutability):** sau khi tạo record, ta không thể đổi trường `final` sang tham chiếu khác hoặc gán giá trị primitive mới.

**Bất biến nông (shallow immutability):** bản thân record không cho thay các liên kết component, nhưng đối tượng đang được tham chiếu có thể tiếp tục biến đổi.

**Bất biến sâu (deep immutability):** cả trạng thái quan sát được của record *và toàn bộ các đối tượng có thể đi tới thông qua nó* đều không thể thay đổi qua những tham chiếu có sẵn trong hệ thống. Muốn đạt điều này cần xem xét từng tầng dữ liệu, quyền sở hữu và các đường truy cập.

Record **bảo đảm mức thứ nhất** đối với các trường component; mức thứ hai thường là kết quả trực tiếp khi component là tham chiếu; mức thứ ba không tự có.

### 3.1. Ví dụ: record chứa danh sách có thể bị sửa

~~~java
import java.util.ArrayList;
import java.util.List;

record CourseTags(String courseId, List<String> tags) {}

var source = new ArrayList<>(List.of("java", "dop"));
var course = new CourseTags("C02", source);

source.add("new-topic");
System.out.println(course.tags()); // [java, dop, new-topic]

course.tags().clear();
System.out.println(source); // []
~~~

Không có dòng `course.tags = ...` nào ở đây. Nhưng `source` và `course.tags()` đều trỏ tới **cùng một đối tượng `ArrayList`**. Record không tự tạo bản sao và accessor mặc định trả về đúng tham chiếu đang giữ.

~~~text
source -----------------------+
                              |
                              v
                      [ArrayList mutable]
                              ^
                              |
CourseTags.tags --------------+
       (final reference)
~~~

Từ khóa `final` bảo vệ **mũi tên tham chiếu** trong record; nó không khóa trạng thái của đối tượng ở đầu mũi tên.

Điều này có thể làm chương trình lỗi khó tái hiện: một phần mã tin rằng đã lưu “giá trị phiên bản cũ”, trong khi nơi khác vẫn nắm tham chiếu và chỉnh sửa nội dung bên trong.

### 3.2. Bất biến không có nghĩa là không bao giờ tính lại giá trị

Nếu cần một phiên bản với dữ liệu khác, hãy tạo **record mới**:

~~~java
record Progress(String learnerId, long completedLessons) {}

static Progress completeOneLesson(Progress oldProgress) {
    return new Progress(
            oldProgress.learnerId(),
            Math.addExact(oldProgress.completedLessons(), 1)
    );
}

// Trong ngữ cảnh một method hoặc JShell:
var before = new Progress("L01", 2);
var after = completeOneLesson(before);

System.out.println(before.completedLessons()); // 2
System.out.println(after.completedLessons());  // 3
~~~

Phương thức `completeOneLesson` minh họa phép biến đổi dữ liệu: đọc giá trị cũ, tạo giá trị mới. `Math.addExact` giúp phát hiện tràn số nguyên `long` thay vì lặng lẽ vượt giới hạn.

Đoạn mã phương thức `static` cần được đặt trong một lớp khi viết thành tệp Java; ở đây nó được trình bày riêng để nhấn mạnh quy tắc biến đổi.

## 4. Sao chép phòng vệ với collection

Cách phổ biến để lưu tập hợp phần tử bất biến là sao chép danh sách ngay tại constructor:

~~~java
// SafeCourseTags.java
import java.util.List;
import java.util.Objects;

public record SafeCourseTags(String courseId, List<String> tags) {
    public SafeCourseTags {
        courseId = Objects.requireNonNull(courseId, "courseId").strip();
        if (courseId.isEmpty()) {
            throw new IllegalArgumentException("courseId rỗng");
        }

        // Tạo danh sách không cho sửa, tách khỏi source mutable.
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

~~~java
import java.util.ArrayList;
import java.util.List;

var source = new ArrayList<>(List.of("java", "dop"));
var safe = new SafeCourseTags("C02", source);

source.add("new-topic");
System.out.println(safe.tags()); // [java, dop]

// safe.tags().add("khác"); // UnsupportedOperationException
~~~

`List.copyOf` tạo **danh sách không thể chỉnh sửa qua API `List`**, có nội dung được lấy từ nguồn lúc tạo và không còn lệ thuộc vào thay đổi cấu trúc của danh sách mutable ban đầu. Phương thức cũng không chấp nhận phần tử `null`; điều này nên phù hợp với hợp đồng dữ liệu đã định nghĩa.

Vì danh sách đã không cho sửa, accessor mặc định `tags()` thường đủ cho nhu cầu đọc. Đây là trường hợp nên ưu tiên record có component là collection chỉ chứa **phần tử thực sự bất biến**, chẳng hạn `String`, `UUID`, `LocalDate` hoặc một record khác cũng được thiết kế với các component an toàn.

### 4.1. `List.copyOf` chỉ bảo vệ tầng danh sách

Xét phần tử mutable:

~~~java
import java.util.List;

final class MutableNote {
    private String text;

    MutableNote(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    void rename(String newText) {
        text = newText;
    }
}

record Notes(List<MutableNote> items) {
    Notes {
        items = List.copyOf(items);
    }
}

var note = new MutableNote("Bản đầu");
var notes = new Notes(List.of(note));

note.rename("Đã đổi");
System.out.println(notes.items().get(0).text()); // Đã đổi
~~~

Bản sao danh sách vẫn chứa **cùng tham chiếu tới `MutableNote`**. Nếu muốn kết quả thật sự ổn định, cần chuyển từng phần tử sang dạng bất biến, sao chép sâu theo cấu trúc có thể truy cập hoặc tách dữ liệu cần lưu ra thành component bất biến.

Ví dụ, nếu chỉ cần tên ghi chú, mô hình đơn giản hơn là:

~~~java
record NoteNames(List<String> names) {
    NoteNames {
        names = List.copyOf(names);
    }
}
~~~

Không nên tự động sao chép sâu mọi đối tượng: bản sao sâu có thể tốn chi phí, không phù hợp với các đối tượng chia sẻ theo chủ ý, hoặc khó xác định khi cấu trúc có vòng tham chiếu. Cần xác định rõ **ai sở hữu dữ liệu** và **có được phép quan sát sự thay đổi sau khi khởi tạo không**.

### 4.2. `Collections.unmodifiableList` khác với bản sao độc lập

Một lớp vỏ chỉ cho đọc như `Collections.unmodifiableList(source)` vẫn có thể phản ánh các thay đổi đối với `source` bên dưới. Nó **chặn thao tác sửa qua lớp vỏ**, nhưng không có nghĩa là đã chụp lại nội dung độc lập.

Để có snapshot của các phần tử trong danh sách tại thời điểm tạo record, `List.copyOf(source)` thường thích hợp hơn. Dù vậy, với phần tử mutable, snapshot này vẫn là **sao chép nông**.

## 5. Record chứa mảng: hai lớp rủi ro

Mảng Java là mutable. Nếu một record lưu mảng nguyên gốc, bên ngoài có thể sửa mảng qua tham chiếu ban đầu hoặc accessor.

~~~java
record Readings(double[] values) {}

double[] raw = {1.0, 2.0};
var readings = new Readings(raw);

raw[0] = 99.0;
readings.values()[1] = 88.0;

// Record quan sát được: [99.0, 88.0]
~~~

### 5.1. Sao chép cả khi nhận lẫn khi trả ra

~~~java
// SampleBatch.java
import java.util.Objects;

public record SampleBatch(double[] values) {
    public SampleBatch {
        Objects.requireNonNull(values, "values");
        values = values.clone(); // Bảo vệ trước thay đổi từ mảng đầu vào.
    }

    @Override
    public double[] values() {
        return values.clone(); // Không lộ mảng nội bộ qua accessor.
    }

    public int size() {
        return values.length;
    }

    public double at(int index) {
        return values[index];
    }
}
~~~

~~~java
double[] original = {1.0, 2.0};
var batch = new SampleBatch(original);

original[0] = 99.0;
double[] exposed = batch.values();
exposed[1] = 88.0;

System.out.println(batch.at(0)); // 1.0
System.out.println(batch.at(1)); // 2.0
~~~

Sao chép **ở đầu vào** ngăn bên gọi sửa mảng đã lưu thông qua `original`. Sao chép **ở đầu ra** ngăn sửa mảng nội bộ thông qua accessor. Với mảng một chiều chứa primitive, `clone()` sao chép các giá trị phần tử. Với mảng phần tử là object hoặc mảng nhiều chiều, `clone()` chỉ sao chép tầng mảng ngoài; cần xét sâu hơn nếu phần tử vẫn mutable.

Đổi lại, mỗi lần gọi `values()` tạo mảng mới, làm tăng chi phí cấp phát và sao chép. Vì thế `size()` và `at(i)` là ví dụ API đọc từng phần tử mà không cần lấy cả mảng.

### 5.2. Bẫy bình đẳng: mảng không so sánh nội dung theo mặc định

Record tự sinh `equals`/`hashCode` dựa trên component. Nhưng **component là mảng** vẫn tuân theo ngữ nghĩa bình đẳng của mảng Java: các mảng khác nhau không bằng nhau chỉ vì phần tử bằng nhau.

~~~java
import java.util.Arrays;

var x = new SampleBatch(new double[]{1.0, 2.0});
var y = new SampleBatch(new double[]{1.0, 2.0});

System.out.println(x.equals(y)); // false
System.out.println(Arrays.equals(x.values(), y.values())); // true
~~~

Hai record đang chứa hai đối tượng mảng khác nhau. Record không tự áp dụng `Arrays.equals` và `Arrays.hashCode` cho mảng. Điều này xảy ra **kể cả khi đã sao chép phòng vệ đúng cả hai chiều**.

Nếu yêu cầu của miền là “hai batch bằng nhau khi toàn bộ số liệu bằng nhau”, có các lựa chọn:

1. Dùng một biểu diễn thành phần có ngữ nghĩa bình đẳng theo nội dung, ví dụ `List<Double>`, nếu chi phí boxing và cấp phát chấp nhận được.
2. Viết **cả** `equals` và `hashCode` nhất quán dựa trên `Arrays.equals` / `Arrays.hashCode`; vẫn phải giải quyết sao chép và quyền sở hữu mảng.
3. Dùng lớp chuyên biệt khi dữ liệu số rất lớn, cần API truy cập chặt chẽ hoặc quy tắc bình đẳng đặc thù.

Không được chỉ sửa `equals` mà quên `hashCode`. Nếu hai đối tượng bằng nhau, mã băm phải bằng nhau để cấu trúc như `HashMap` và `HashSet` hoạt động đúng.

## 6. Bình đẳng và hash code khi thành phần bị thay đổi

Với component là một đối tượng mutable có `equals`/`hashCode` phụ thuộc vào trạng thái bên trong, thay đổi sau khi khởi tạo có thể khiến **kết quả so sánh và mã băm của record thay đổi theo thời gian**.

Tình huống này đặc biệt nguy hiểm nếu record là khóa của `HashMap` hoặc phần tử trong `HashSet`: cấu trúc băm dựa vào mã băm tại thời điểm chèn để xác định vị trí lưu. Nếu mã băm của khóa về sau thay đổi, việc tìm lại có thể thất bại.

Để dùng record làm khóa ổn định:

- Ưu tiên component là giá trị bất biến: `String`, số primitive, `enum`, `UUID`, `LocalDate`, `BigDecimal` nếu ngữ nghĩa so sánh của chúng phù hợp với miền.
- Với collection, tạo bản sao phòng vệ và bảo đảm các phần tử dùng trong so sánh không thể thay đổi trạng thái.
- Với mảng, quyết định rõ có cần bình đẳng theo nội dung không, rồi triển khai đồng bộ với `hashCode`.
- Không dựa vào `toString()` làm định dạng lưu trữ, khóa định danh hoặc hợp đồng trao đổi dữ liệu.

Lưu ý: “bất biến” và “bình đẳng” là hai điều kiện khác nhau. Một `List` không sửa được vẫn cần xem xét **ngữ nghĩa bình đẳng của từng phần tử**; ngược lại, một đối tượng có `equals` đúng tại một thời điểm vẫn có thể bị thay đổi về sau.

## 7. Compact constructor: đặt bất biến nghiệp vụ ở ranh giới tạo giá trị

Record đặc biệt hữu ích để ngăn dữ liệu không hợp lệ xuất hiện ngay khi khởi tạo.

~~~java
// TimeRange.java
public record TimeRange(long startInclusive, long endExclusive) {
    public TimeRange {
        if (startInclusive < 0 || endExclusive < startInclusive) {
            throw new IllegalArgumentException("Khoảng thời gian không hợp lệ");
        }
    }

    public long length() {
        return Math.subtractExact(endExclusive, startInclusive);
    }
}
~~~

Bất biến được áp dụng cho mọi lần gọi `new TimeRange(...)`:

- Không có mốc bắt đầu âm.
- Mốc kết thúc không đứng trước mốc bắt đầu.
- Khoảng rỗng được cho phép khi hai mốc bằng nhau.
- Bên gọi không cần nhớ thực hiện lại quy tắc ở nhiều nơi.

Trong compact constructor, các tên `startInclusive` và `endExclusive` là tham số constructor; Java sẽ gán chúng vào các trường sau khi kiểm tra. Không cần viết `this.startInclusive = startInclusive` trong loại constructor này.

### 7.1. Phân biệt xác thực tại constructor và xác thực nguồn dữ liệu

Có record **không có nghĩa là dữ liệu từ API hoặc JSON đã tự được kiểm tra**. Dữ liệu bên ngoài cần được parse, xác thực đúng kiểu và chuyển thành các tham số phù hợp trước khi xây dựng record, hoặc chuyển lỗi constructor thành phản hồi có ý nghĩa.

Ví dụ luồng xử lý:

~~~text
JSON / HTTP / database
          |
          v
  Đọc và kiểm tra kiểu,
  quy tắc định dạng, giới hạn
          |
          v
  new LearningEvent(...)
  (constructor kiểm tra bất biến)
          |
          v
  Bản ghi có hợp đồng rõ ràng
          |
          v
  Biến đổi / tổng hợp / lưu trữ
~~~

Constructor giữ các bất biến **nội tại của giá trị**, ví dụ khoảng thời gian hợp lệ. Những quy tắc cần truy vấn hệ thống ngoài, chẳng hạn “courseId có tồn tại trong cơ sở dữ liệu không”, thường thuộc tầng kiểm tra nghiệp vụ hoặc service vì phụ thuộc trạng thái ở bên ngoài record.

Không nên lạm dụng constructor để gọi API, ghi database hoặc thay đổi biến toàn cục: những tác động phụ đó khiến việc tạo một giá trị trở nên khó dự đoán.

## 8. DOP: tách bản ghi dữ liệu khỏi hàm xử lý

Một trong những lợi ích lớn của record là phần khai báo dữ liệu rõ ràng, nhờ vậy có thể xây dựng luồng xử lý theo kiểu **dữ liệu đầu vào → thuật toán → dữ liệu đầu ra**.

Giả sử hệ thống cần đếm lượt hoàn thành và tổng số giây học theo khóa học. `LearningEvent` đã mô tả đầu vào; đầu ra cũng có thể là record:

~~~java
// CourseSummary.java
public record CourseSummary(
        String courseId,
        long completedEvents,
        long totalSeconds
) {}
~~~

Lớp xử lý sau dùng bộ đếm mutable **chỉ bên trong** quá trình tổng hợp, rồi trả về danh sách record:

~~~java
// CourseReports.java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CourseReports {
    private CourseReports() {}

    private static final class Totals {
        long completed;
        long seconds;
    }

    public static List<CourseSummary> summarize(
            List<LearningEvent> events
    ) {
        Objects.requireNonNull(events, "events");
        Map<String, Totals> byCourse = new HashMap<>();

        for (LearningEvent event : events) {
            Objects.requireNonNull(event, "event");

            Totals totals = byCourse.computeIfAbsent(
                    event.courseId(), ignored -> new Totals()
            );

            totals.seconds = Math.addExact(
                    totals.seconds, event.secondsSpent()
            );
            if (event.outcome() == LearningEvent.Outcome.COMPLETED) {
                totals.completed = Math.addExact(totals.completed, 1);
            }
        }

        List<CourseSummary> result = new ArrayList<>();
        for (Map.Entry<String, Totals> entry : byCourse.entrySet()) {
            result.add(new CourseSummary(
                    entry.getKey(),
                    entry.getValue().completed,
                    entry.getValue().seconds
            ));
        }

        result.sort(Comparator.comparing(CourseSummary::courseId));
        return List.copyOf(result);
    }
}
~~~

Điểm đáng chú ý:

- **Hợp đồng đầu vào:** `List<LearningEvent>`; hàm chỉ đọc từng record.
- **Trạng thái tạm:** `Map<String, Totals>` và `Totals` được tạo trong hàm, không thoát ra ngoài.
- **Hợp đồng đầu ra:** danh sách `CourseSummary` không cho sửa cấu trúc; các summary chứa `String` và `long` ổn định.
- **Xử lý độc lập:** thuật toán nằm trong `CourseReports`, không cần nhét một phương thức quản lý báo cáo vào từng `LearningEvent`.
- **Dự đoán được:** với cùng một danh sách dữ liệu đầu vào hợp lệ và không bị thay đổi trong lúc xử lý, ta nhận cùng nội dung thống kê; kết quả được sắp theo `courseId` để tránh phụ thuộc vào thứ tự duyệt của `HashMap`.

Ví dụ sử dụng:

~~~java
import java.util.List;

var events = List.of(
        new LearningEvent(
                "L01", "C02", 180, LearningEvent.Outcome.COMPLETED
        ),
        new LearningEvent(
                "L02", "C02", 60, LearningEvent.Outcome.STARTED
        ),
        new LearningEvent(
                "L03", "C03", 120, LearningEvent.Outcome.COMPLETED
        )
);

var summaries = CourseReports.summarize(events);

// [CourseSummary[courseId=C02, completedEvents=1, totalSeconds=240],
//  CourseSummary[courseId=C03, completedEvents=1, totalSeconds=120]]
System.out.println(summaries);
~~~

Trong DOP, **giảm trạng thái biến đổi chia sẻ** không bắt buộc phải cấm mọi biến mutable. Bộ đếm cục bộ có vòng đời ngắn là lựa chọn hợp lý cho phép tổng hợp theo lô, trong khi giao diện bên ngoài vẫn rõ ràng. Với dữ liệu rất lớn, kỹ thuật này có thể giảm số đối tượng tạm được tạo so với chuỗi biến đổi tạo nhiều collection trung gian.

## 9. Record không tự làm dữ liệu nhanh hơn hay nằm liên tục trong bộ nhớ

Cần phân biệt **hợp đồng kiểu** với **bố trí bộ nhớ**.

~~~java
record Point(double x, double y) {}

List<Point> points = List.of(
        new Point(1, 2),
        new Point(3, 4)
);
~~~

`Point` có cú pháp giống một cấu trúc chứa hai số. Tuy nhiên, `List<Point>` trong Java thông thường vẫn chứa các **tham chiếu đến đối tượng `Point`**. Không được suy ra rằng mọi cặp `x` và `y` được đặt liền nhau như một mảng struct C, hoặc rằng JVM luôn bỏ qua cấp phát đối tượng chỉ vì dùng `record`.

So sánh về mặt **mẫu truy cập logic**:

~~~text
Danh sách record (gần với AoS về mặt logic):
  Point0(x, y)    Point1(x, y)    Point2(x, y)
      ^               ^               ^
      |               |               |
  [reference0,    reference1,    reference2]

Hai mảng primitive (SoA):
  xs = [x0, x1, x2, ...]
  ys = [y0, y1, y2, ...]
~~~

Nếu cần duyệt hàng triệu `Point` và chỉ cộng dồn một trường `x`, biểu diễn theo mảng primitive có thể giảm chi phí truy cập gián tiếp hoặc tăng tính cục bộ bộ nhớ. Nếu cần trao đổi một tọa độ có ý nghĩa đầy đủ qua API, record `Point` thường dễ hiểu hơn.

Ví dụ hệ xử lý theo cột:

~~~java
static void move(
        double[] xs, double[] ys,
        double[] vxs, double[] vys,
        double dt
) {
    int n = xs.length;
    if (ys.length != n || vxs.length != n || vys.length != n) {
        throw new IllegalArgumentException("Các mảng khác độ dài");
    }
    if (!Double.isFinite(dt) || dt < 0) {
        throw new IllegalArgumentException("dt không hợp lệ");
    }

    for (int i = 0; i < n; i++) {
        xs[i] += vxs[i] * dt;
        ys[i] += vys[i] * dt;
    }
}
~~~

Đoạn `move` là phương thức đặt trong một lớp xử lý. Nó biểu diễn batch processing và SoA bằng mảng số; nó có đột biến chủ đích ngay trên các mảng đầu vào. Để dùng an toàn, cần xác định **ai sở hữu các mảng** và ai có quyền sửa chúng. Ngoài ra, khi dùng các cột `xs[i]` và `ys[i]` cho cùng một thực thể, phải bảo đảm tất cả mảng đồng bộ chỉ số.

### 9.1. Record và ECS

Trong mô hình **Entity–Component–System (ECS)**, component thường là dữ liệu như vị trí, vận tốc, sức khỏe; system là logic xử lý tập thực thể có các component cần thiết. Một record bất biến có thể phù hợp để mô tả thông điệp hoặc snapshot của component. Tuy nhiên, nếu hàng triệu component cần thay đổi mỗi khung hình, việc tạo record mới liên tục có thể gây chi phí không mong muốn.

Một ECS có thể chọn mảng theo cột hoặc bố trí theo nhóm component để phục vụ truy cập hàng loạt; nó **không bắt buộc** mọi component phải là record, và dùng record cũng **không tự tạo thành ECS**.

### 9.2. SIMD và JVM

**SIMD** cho phép xử lý nhiều phần tử bằng một lệnh phần cứng phù hợp. Mảng primitive liên tục và phép tính đồng dạng thường thuận lợi hơn cho việc vector hóa so với duyệt cấu trúc đối tượng phức tạp. Nhưng việc dùng record, mảng hoặc vòng lặp **không bảo đảm** JVM sẽ tự phát sinh SIMD: quyết định còn phụ thuộc kiểu dữ liệu, phụ thuộc giữa các vòng lặp, HotSpot/JIT, phần cứng và môi trường chạy.

Khi tối ưu, nên đo **toàn bộ luồng xử lý**: thời gian tạo dữ liệu, GC, bộ nhớ cực đại, chi phí đổi từ record sang mảng, phép tính và chuyển về kiểu dữ liệu đầu ra. Không nên tối ưu theo hình thức cú pháp.

## 10. Khi nào chọn record, khi nào chọn lớp hoặc cấu trúc khác?

| Tình huống | Lựa chọn thường hợp lý | Điều cần kiểm tra |
| --- | --- | --- |
| Thông điệp giữa các tầng, snapshot, tọa độ, kết quả tính toán | `record` với component bất biến | Component có bảo toàn hợp đồng giá trị không? |
| Sự kiện nhập từ API có quy tắc rõ ràng | `record` + xác thực, chuẩn hóa ở ranh giới | Dữ liệu ngoài đã được parse/kiểm tra chưa? |
| Collection các giá trị nhỏ, chỉ đọc sau khi tạo | `record` + `List.copyOf` | Phần tử bên trong có mutable không? |
| Khối số lớn, xử lý lặp theo lô | Mảng primitive, cấu trúc theo cột hoặc biểu diễn chuyên biệt | Chi phí chuyển đổi, bố trí bộ nhớ, GC, độ chính xác |
| Thực thể có vòng đời dài, trạng thái thay đổi liên tục, API che giấu nhiều thuộc tính | Lớp thông thường, hoặc mô hình component/system | Có cần định danh và cập nhật tại chỗ không? |
| Đối tượng cần kế thừa một lớp framework, có field instance không nằm trong hợp đồng public | Lớp thông thường | Record bị giới hạn về kế thừa và field instance |
| Giá trị chứa mảng nhưng phải so sánh theo nội dung | Lớp/record có `equals` và `hashCode` tự định nghĩa, hoặc biểu diễn khác | Quy tắc sao chép, mã băm và chi phí thực thi |

Một record có thể hoàn toàn đúng về mô hình dữ liệu nhưng không thuận tiện với một framework đòi constructor không tham số hoặc setter. Khi tích hợp, cần kiểm tra hỗ trợ record của phiên bản framework cụ thể thay vì suy đoán từ khả năng biên dịch Java.

## 11. Lỗi phổ biến và cách khắc phục

**Lỗi 1 — Nhầm `final` với bất biến sâu.** Trường `List` là `final` nhưng danh sách vẫn có thể sửa. Dùng bản sao phòng vệ và xem xét phần tử.

**Lỗi 2 — Chỉ sao chép mảng lúc khởi tạo.** Accessor mặc định vẫn trả ra mảng nội bộ. Cần kiểm soát cả đầu ra, hoặc chỉ cung cấp API đọc có giới hạn.

**Lỗi 3 — Giả định record chứa mảng bằng nhau theo nội dung.** `equals` sinh mặc định không dùng `Arrays.equals`. Nếu cần, viết lại đồng bộ `equals` và `hashCode` hoặc chọn kiểu component khác.

**Lỗi 4 — Dùng record làm khóa băm trong khi component có thể đổi.** Nếu `equals`/`hashCode` phụ thuộc trạng thái mutable, khóa có thể trở nên khó tìm. Hãy dùng giá trị có mã băm ổn định.

**Lỗi 5 — Đặt I/O và trạng thái toàn cục vào constructor.** Việc xây dựng giá trị mất tính dự đoán, khó kiểm thử. Giữ constructor tập trung vào hợp đồng nội tại, tách I/O ra tầng xử lý.

**Lỗi 6 — Cho rằng record luôn giảm cấp phát hoặc cải thiện cache.** Một danh sách record vẫn có thể tạo rất nhiều đối tượng Java. Benchmark trên workload thực tế trước khi thay thế bằng mảng primitive hoặc SoA.

**Lỗi 7 — Dùng record cho mọi đối tượng chỉ vì cú pháp ngắn.** Những mô hình cần danh tính riêng, trạng thái sống lâu, setter hoặc kế thừa lớp có thể phù hợp với lớp thường hơn.

## 12. Bài tập thực hành

**Bối cảnh:** nền tảng học tập nhận danh sách bài học đã hoàn thành và tổng thời lượng của một học viên. Nhóm phát triển muốn dùng record để tạo snapshot tiến độ có thể truyền giữa các tầng.

Mô hình đầu tiên:

~~~java
record LearnerProgress(
        String learnerId,
        List<String> completedLessonIds,
        long secondsSpent
) {}
~~~

Hãy trả lời:

1. Một `ArrayList` truyền vào constructor có thể thay đổi `completedLessonIds` của record sau khi khởi tạo không? Vì sao?
2. Làm thế nào để bảo vệ danh sách khỏi thay đổi cấu trúc ở cả đầu vào và đầu ra?
3. Nếu `completedLessonIds` đổi thành `List<MutableLesson>`, bản sao ở câu 2 đã đủ chưa?
4. Nên đặt quy tắc “`secondsSpent` không âm” ở đâu?
5. Nếu mỗi giây cần cập nhật tiến độ của hàng triệu học viên, có nên tạo snapshot record ở mọi phép cộng hay thử cấu trúc xử lý khác?

**Gợi ý triển khai:**

~~~java
import java.util.List;
import java.util.Objects;

record LearnerProgress(
        String learnerId,
        List<String> completedLessonIds,
        long secondsSpent
) {
    LearnerProgress {
        learnerId = Objects.requireNonNull(learnerId, "learnerId").strip();
        if (learnerId.isEmpty()) {
            throw new IllegalArgumentException("learnerId rỗng");
        }
        completedLessonIds = List.copyOf(
                Objects.requireNonNull(completedLessonIds, "completedLessonIds")
        );
        if (secondsSpent < 0) {
            throw new IllegalArgumentException("secondsSpent âm");
        }
    }
}
~~~

Với `List<String>`, sao chép danh sách và dùng phần tử `String` bất biến bảo vệ tốt trạng thái quan sát được của snapshot. Nếu đổi sang phần tử mutable, phải kiểm soát hoặc sao chép từng phần tử. Với workload cập nhật cực lớn, có thể tổng hợp vào bộ đếm nội bộ rồi tạo `LearnerProgress` tại **ranh giới xuất kết quả**, thay vì sinh snapshot mới cho từng phép cộng.

**Bài tập mở rộng:** thay `List<String>` bằng `String[]`. Hãy viết constructor và accessor phòng vệ, sau đó thử so sánh hai record được tạo bằng hai mảng có nội dung giống nhau. Giải thích tại sao kết quả `equals` có thể khác kỳ vọng và đề xuất giải pháp.

## 13. Câu hỏi tự kiểm tra

1. Record khác gì so với lớp `final` có getter và `equals` tự viết?
2. Tại sao `record R(List<String> values) {}` không đảm bảo giá trị không đổi?
3. Có phải `List.copyOf` làm bất biến toàn bộ đồ thị đối tượng hay không?
4. Khi thiết kế record chứa `int[]`, cần kiểm soát những đường truy cập nào?
5. Vì sao phải xem xét đồng thời `equals` và `hashCode` nếu dùng record làm khóa băm?
6. Compact constructor hỗ trợ hợp đồng dữ liệu như thế nào?
7. Vì sao `List<PointRecord>` chưa chắc có bố trí bộ nhớ như một mảng struct liên tục?
8. Trong xử lý nhiều triệu bản ghi, khi nào chọn record làm hợp đồng đầu/ra và dùng mảng primitive cho phần tính toán ở giữa?

### Ghi nhớ

**Java record là cách diễn đạt dữ liệu theo hợp đồng giá trị**, giúp mã ngắn gọn và giảm khả năng gán lại trường. Tính bất biến của record chỉ được bảo đảm ở mức liên kết trường; đối tượng mutable ở bên trong vẫn có thể bị thay đổi nếu không có quy tắc sở hữu và sao chép phù hợp. Trong DOP, hãy dùng record cho dữ liệu có ý nghĩa rõ ràng, kiểm tra hợp đồng khi tạo, tách xử lý khỏi mô hình dữ liệu, giữ trạng thái mutable trong ranh giới có chủ đích và lựa chọn AoS/SoA, ECS, batch hay SIMD theo phép đo trên ứng dụng thực tế.
