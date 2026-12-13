# Ràng buộc trong một bản ghi và ràng buộc giữa nhiều bản ghi

Một hệ thống có thể nhận các bản ghi **đúng kiểu** nhưng dữ liệu tổng thể vẫn **sai nghiệp vụ**. Một lượt hoàn thành bài học có thể có mã học viên, mã bài học, điểm số và thời gian hợp lệ; tuy nhiên, lượt đó có thể trỏ đến bài học không tồn tại, trùng với một lượt hoàn thành đã lưu hoặc khiến bảng thống kê bị cộng hai lần.

Đây là lý do chương **Hợp đồng dữ liệu** của *Data Oriented Programming (DOP)* phải phân biệt hai cấp độ ràng buộc:

- **Ràng buộc trong một bản ghi** (*intra-record constraints*) xác định liệu một bản ghi độc lập có hợp lệ hay không, bao gồm quan hệ giữa các trường ngay trong bản ghi đó.
- **Ràng buộc giữa nhiều bản ghi** (*inter-record constraints*) xác định liệu một tập bản ghi hoặc trạng thái dữ liệu chung có nhất quán hay không, bao gồm trùng lặp, tham chiếu, thứ tự, tổng hợp và quy tắc theo thời gian.

DOP hướng đến biểu diễn hợp đồng minh bạch, hạn chế trạng thái biến đổi chia sẻ và tách xử lý khỏi mô hình dữ liệu. Vì vậy, ta sẽ xem xét **ràng buộc được phát biểu ở đâu, kiểm tra khi nào, dùng cấu trúc dữ liệu nào để kiểm tra, và làm thế nào giữ ràng buộc đúng khi có nhiều tác vụ chạy đồng thời**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kiểm tra kiểu, ràng buộc trên một trường, ràng buộc giữa các trường trong cùng bản ghi và ràng buộc giữa nhiều bản ghi.
2. Biểu diễn ràng buộc dưới dạng điều kiện có thể kiểm tra được, thay vì chỉ mô tả mơ hồ trong tài liệu.
3. Thiết kế dữ liệu đầu vào có kiểu rõ ràng và tách xác thực cục bộ khỏi kiểm tra trên tập dữ liệu.
4. Sử dụng `Map` và `Set` để kiểm tra tham chiếu, khóa duy nhất và các quan hệ trên nhiều bản ghi một cách hiệu quả.
5. Giải thích vì sao kiểm tra ứng dụng theo kiểu “đọc trước, ghi sau” chưa đủ để đảm bảo tính nhất quán dưới truy cập đồng thời.
6. Chọn vị trí thích hợp để thực thi ràng buộc: constructor, bộ kiểm định dữ liệu, cơ sở dữ liệu, giao dịch hay tác vụ đối soát.

## 2. Phân loại ràng buộc theo phạm vi

Giả sử nền tảng học tập có:

- `Lesson(id, courseId, position)`: bài học thuộc một khóa học, có vị trí trong khóa.
- `Completion(learnerId, lessonId, completedAt, score)`: lượt ghi nhận hoàn thành bài học của một học viên.

| Cấp độ | Ví dụ | Cần quan sát dữ liệu nào? |
| --- | --- | --- |
| Kiểu và cấu trúc | `score` là số nguyên, `completedAt` là thời điểm | Kiểu/định dạng của từng trường |
| Một trường | `0 <= score <= 100`, mã ID không rỗng | Giá trị một trường |
| Nhiều trường trong **cùng** bản ghi | `endAt >= startAt` trong một khoảng thời gian | Các trường của **một** bản ghi |
| Hai bản ghi trở lên | Hai bài trong cùng khóa không có cùng `position` | Nhiều bản ghi `Lesson` |
| Quan hệ giữa các tập bản ghi | Mỗi `Completion.lessonId` phải tham chiếu một `Lesson.id` hiện hữu | Cả `Completion` lẫn `Lesson` |
| Tổng hợp trên một tập | Khóa được đánh dấu hoàn tất khi đủ số bài bắt buộc | Nhiều `Lesson`, `Completion` và quy tắc tổng hợp |
| Theo thời gian/trạng thái | Không đăng ký chồng lấn hai buổi học cùng phòng | Các bản ghi đã tồn tại và bản ghi mới theo trục thời gian |

**Điểm quan trọng:** so sánh hai trường `startAt` và `endAt` vẫn là **ràng buộc trong một bản ghi**, dù nó liên quan tới nhiều trường. Chỉ khi phải nhìn thêm bản ghi khác hoặc trạng thái lưu trữ bên ngoài, ta mới cần kiểm định liên bản ghi.

### 2.1. Mô tả bằng logic

Gọi `r` là một bản ghi và `D` là tập bản ghi hiện có.

- Ràng buộc cục bộ có dạng `P(r)`, ví dụ: `0 <= r.score <= 100`.
- Ràng buộc trên toàn tập có dạng `Q(D)`, ví dụ: với mỗi cặp bài học khác nhau `a` và `b`, nếu `a.courseId == b.courseId` thì `a.position != b.position`.
- Ràng buộc tham chiếu có dạng: với mọi `completion c` trong `D`, tồn tại `lesson l` có `l.id == c.lessonId`.
- Một lệnh ghi mới `w` hợp lệ nếu dữ liệu sau khi áp dụng, ký hiệu `apply(D, w)`, tiếp tục thỏa `Q`.

Viết ràng buộc dưới dạng điều kiện giúp người phát triển trả lời rõ: **cần đầu vào gì để kiểm tra**, **kiểm tra ở giai đoạn nào**, và **ai có thẩm quyền quyết định trạng thái dữ liệu cuối cùng**.

## 3. Ràng buộc trong một bản ghi

Ràng buộc cục bộ có lợi thế lớn: kết quả kiểm tra chỉ phụ thuộc vào chính bản ghi đó. Ta có thể áp dụng khi tạo giá trị, khi giải mã JSON, trước khi ghi dữ liệu hoặc trong một hàm độc lập.

Ví dụ Java 17 với `record`:

~~~java
// Lesson.java
import java.util.Objects;

public record Lesson(String id, String courseId, int position) {
    public Lesson {
        id = requireText(id, "id");
        courseId = requireText(courseId, "courseId");
        if (position <= 0) {
            throw new IllegalArgumentException("position phải lớn hơn 0");
        }
    }

    private static String requireText(String text, String field) {
        Objects.requireNonNull(text, field);
        String normalized = text.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " không được rỗng");
        }
        return normalized;
    }
}
~~~

~~~java
// Completion.java
import java.time.Instant;
import java.util.Objects;

public record Completion(
        String learnerId,
        String lessonId,
        Instant completedAt,
        int score
) {
    public Completion {
        Objects.requireNonNull(learnerId, "learnerId");
        Objects.requireNonNull(lessonId, "lessonId");
        Objects.requireNonNull(completedAt, "completedAt");

        learnerId = learnerId.strip();
        lessonId = lessonId.strip();
        if (learnerId.isEmpty() || lessonId.isEmpty()) {
            throw new IllegalArgumentException("ID không được rỗng");
        }
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("score phải từ 0 đến 100");
        }
    }
}
~~~

Hai constructor nói trên kiểm tra được dữ liệu **tại thời điểm tạo**. `Lesson` không thể có `position` âm; `Completion` không thể có `score` ngoài phạm vi. Mã ID được chuẩn hóa trước khi lưu vào các trường của record.

> Điều kiện này chỉ bảo đảm những bất biến được viết trong constructor và đối với đối tượng được tạo qua đường xây dựng hợp lệ. Nó **không** chứng minh rằng `lessonId` có thật trong hệ thống; constructor chưa có dữ liệu về các bài học khác.

### 3.1. Kiểu tĩnh và giá trị hợp lệ là hai chuyện khác nhau

Một trường `int score` có kiểu đúng nhưng vẫn có thể nhận `-5` hoặc `120`. Kiểu `Instant` giúp biểu diễn thời điểm, nhưng quy tắc “không được hoàn thành trước khi bài học được mở” cần thêm thời điểm mở của bài học khác.

Tương tự, `String learnerId` cho biết biểu diễn là chuỗi, không tự kiểm tra được quy tắc định danh như độ dài, mã quốc gia, tiền tố hoặc phân biệt chữ hoa/thường.

Một hợp đồng dữ liệu đầy đủ thường có ba lớp:

1. **Hình dạng dữ liệu:** tên trường, kiểu, trường bắt buộc, trường tùy chọn.
2. **Ràng buộc cục bộ:** phạm vi số, định dạng ID, khoảng thời gian, quan hệ giữa các trường cùng bản ghi.
3. **Ràng buộc toàn cục:** duy nhất, tham chiếu, tổng hợp, trạng thái và điều kiện phụ thuộc các bản ghi khác.

Việc viết lớp 1 bằng record hay JSON Schema không tự động thực thi lớp 3.

### 3.2. Ràng buộc giữa hai trường của cùng bản ghi

Ví dụ về khoảng thời gian:

~~~java
import java.time.Instant;
import java.util.Objects;

public record StudyWindow(Instant startInclusive, Instant endExclusive) {
    public StudyWindow {
        Objects.requireNonNull(startInclusive, "startInclusive");
        Objects.requireNonNull(endExclusive, "endExclusive");

        if (endExclusive.isBefore(startInclusive)) {
            throw new IllegalArgumentException(
                    "Thời điểm kết thúc phải >= bắt đầu"
            );
        }
    }
}
~~~

Kiểm tra trên cần **hai trường**, nhưng chỉ một đối tượng `StudyWindow`. Khoảng rỗng được cho phép do `endExclusive == startInclusive` không bị loại. Đây là lựa chọn hợp đồng, cần nêu rõ vì có bài toán yêu cầu khoảng phải có độ dài dương.

### 3.3. Bất biến nông và dữ liệu lồng nhau

Khai báo record không tự làm đối tượng tham chiếu thành bất biến sâu. Ví dụ, `record Batch(List<Completion> items) {}` vẫn có thể quan sát danh sách bị sửa nếu bên gọi truyền `ArrayList` rồi tiếp tục chỉnh sửa.

Nếu muốn một snapshot của danh sách chứa các `Completion` an toàn:

~~~java
import java.util.List;
import java.util.Objects;

public record CompletionBatch(List<Completion> items) {
    public CompletionBatch {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
~~~

`List.copyOf` ngăn sửa cấu trúc danh sách qua API được trả về và tách dữ liệu khỏi thay đổi cấu trúc của danh sách nguồn. Nó chỉ sao chép nông; nếu các phần tử chứa tham chiếu mutable thì cần xem xét sâu hơn. Ở ví dụ này, `Completion` chỉ chứa `String`, `Instant` và `int`, nên mô hình snapshot tương đối dễ kiểm soát.

## 4. Ràng buộc giữa nhiều bản ghi

Ràng buộc liên bản ghi thường xuất hiện khi một hệ thống chuyển từ “từng object hợp lệ” sang “cả bộ dữ liệu hợp lệ”. Bốn nhóm quan trọng là **tính duy nhất**, **toàn vẹn tham chiếu**, **quy tắc tổng hợp**, và **ràng buộc quan hệ/thời gian**.

### 4.1. Tính duy nhất

Nếu một bài học trong cùng khóa có một vị trí riêng, cặp khóa `(courseId, position)` phải duy nhất trong bảng `Lesson`.

~~~text
Lesson
+--------+----------+----------+
| id     | courseId | position |
+--------+----------+----------+
| JAVA-1 | JAVA     | 1        |
| JAVA-2 | JAVA     | 2        |
| SQL-1  | SQL      | 1        |  <- Hợp lệ: courseId khác
| JAVA-3 | JAVA     | 2        |  <- Không hợp lệ: (JAVA, 2) trùng
+--------+----------+----------+
~~~

Một bản ghi `Lesson("JAVA-3", "JAVA", 2)` là hợp lệ khi kiểm tra đơn lẻ. Nó chỉ trở nên không hợp lệ nếu tồn tại bản ghi `("JAVA", 2)` khác.

Tương tự, nếu nghiệp vụ chỉ ghi **một lần hoàn thành cho mỗi cặp học viên/bài học**, cặp `(learnerId, lessonId)` phải duy nhất.

Quy tắc này là lựa chọn của mô hình. Nếu học viên có thể làm lại bài nhiều lần, ta không thể áp dụng duy nhất trên cặp đó; cần mô hình **lượt làm** với `attemptId` riêng, rồi xác định “bản ghi điểm cuối cùng” theo chính sách cụ thể.

### 4.2. Toàn vẹn tham chiếu

Một `Completion` chỉ có ý nghĩa nếu bài học được nhắc đến tồn tại. Đây là **tham chiếu khóa ngoại** ở cấp cơ sở dữ liệu hoặc phép kiểm tra liên tập ở cấp ứng dụng.

~~~text
Lesson:     JAVA-1, JAVA-2
Completion: (L01, JAVA-2)  -> hợp lệ
Completion: (L01, JAVA-9)  -> thiếu Lesson tương ứng
~~~

Cần làm rõ chính sách xóa: nếu xóa `JAVA-2`, hệ thống sẽ ngăn xóa, xóa dây chuyền các completion hay lưu completion với snapshot thông tin lịch sử? Mỗi lựa chọn cho một ý nghĩa nghiệp vụ khác nhau.

### 4.3. Ràng buộc tổng hợp

“Khóa học được hoàn tất khi học viên đã hoàn thành mọi bài học bắt buộc” là điều kiện xét **nhiều `Lesson` và nhiều `Completion`**.

Có hai hướng biểu diễn:

- **Trạng thái dẫn xuất:** tính `courseCompleted` từ tập bài bắt buộc và tập completion. Điều này tránh lưu hai nguồn sự thật có thể mâu thuẫn.
- **Trạng thái đã lưu/cache:** cập nhật bảng tiến độ để truy vấn nhanh. Cần cơ chế đồng bộ khi bài học mới được thêm, completion bị sửa/xóa hoặc quy tắc chương trình thay đổi.

Tổng hợp còn có thể là “tổng thời lượng không vượt hạn mức”, “số chỗ đã đặt không quá sức chứa” hoặc “tổng tỉ trọng bằng 100%”. Các quy tắc này thường không thể quyết định từ một bản ghi đơn lẻ.

### 4.4. Quan hệ theo thời gian

Ví dụ, hai lịch sử dụng cùng một phòng không được chồng lấn:

~~~text
Phòng A: 09:00 -------- 10:00
Phòng A:          09:30 -------- 10:30  <- Chồng lấn
Phòng A: 10:00 -------- 11:00           <- Có thể hợp lệ
~~~

Với khoảng nửa kín `[start, end)`, hai khoảng `[aStart, aEnd)` và `[bStart, bEnd)` chồng lấn nếu:

~~~text
aStart < bEnd AND bStart < aEnd
~~~

Nếu quy tắc chỉ cấm các khoảng **có độ dài dương**, cần xử lý khoảng rỗng phù hợp. Bản thân mỗi lịch có thể thỏa `start < end`, nhưng cặp lịch vẫn vi phạm ràng buộc liên bản ghi.

## 5. Kiểm tra trên cả một lô dữ liệu bằng Java

Phương pháp dễ hiểu là: **mỗi phần tử đã qua kiểm tra cục bộ, sau đó một hàm độc lập kiểm tra quan hệ giữa chúng**. Ta dùng `Map` để tra bài học theo mã, `Set` để kiểm tra khóa duy nhất, rồi trả về các lỗi có cấu trúc.

Đoạn dưới đây giả định đã có hai record `Lesson` và `Completion` ở mục 3. Hàm kiểm tra là phần xử lý thuần theo dữ liệu đầu vào: nó không truy vấn mạng hoặc ghi cơ sở dữ liệu.

~~~java
// BatchContractValidator.java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class BatchContractValidator {
    private BatchContractValidator() {}

    public record Violation(
            String code,
            String location,
            String message
    ) {}

    private record PositionKey(String courseId, int position) {}

    private record CompletionKey(String learnerId, String lessonId) {}

    public static List<Violation> validate(
            List<Lesson> lessons,
            List<Completion> completions
    ) {
        Objects.requireNonNull(lessons, "lessons");
        Objects.requireNonNull(completions, "completions");

        List<Violation> issues = new ArrayList<>();
        Map<String, Lesson> lessonById = new HashMap<>();
        Set<PositionKey> occupiedPositions = new HashSet<>();
        Set<CompletionKey> seenCompletions = new HashSet<>();

        for (int i = 0; i < lessons.size(); i++) {
            Lesson lesson = Objects.requireNonNull(
                    lessons.get(i), "lessons[" + i + "]"
            );

            Lesson earlier = lessonById.putIfAbsent(
                    lesson.id(), lesson
            );
            if (earlier != null) {
                issues.add(new Violation(
                        "DUPLICATE_LESSON_ID",
                        "lessons[" + i + "].id",
                        "ID bài học xuất hiện nhiều lần"
                ));
            }

            var slot = new PositionKey(
                    lesson.courseId(), lesson.position()
            );
            if (!occupiedPositions.add(slot)) {
                issues.add(new Violation(
                        "DUPLICATE_POSITION",
                        "lessons[" + i + "].position",
                        "Vị trí trong cùng khóa học bị trùng"
                ));
            }
        }

        for (int i = 0; i < completions.size(); i++) {
            Completion completion = Objects.requireNonNull(
                    completions.get(i), "completions[" + i + "]"
            );

            if (!lessonById.containsKey(completion.lessonId())) {
                issues.add(new Violation(
                        "UNKNOWN_LESSON",
                        "completions[" + i + "].lessonId",
                        "Bài học được tham chiếu không tồn tại"
                ));
            }

            var key = new CompletionKey(
                    completion.learnerId(), completion.lessonId()
            );
            if (!seenCompletions.add(key)) {
                issues.add(new Violation(
                        "DUPLICATE_COMPLETION",
                        "completions[" + i + "]",
                        "Một học viên hoàn thành cùng bài nhiều lần"
                ));
            }
        }

        return List.copyOf(issues);
    }
}
~~~

Ví dụ sử dụng:

~~~java
import java.time.Instant;
import java.util.List;

var lessons = List.of(
        new Lesson("JAVA-1", "JAVA", 1),
        new Lesson("JAVA-2", "JAVA", 2)
);

var completions = List.of(
        new Completion(
                "L01", "JAVA-1",
                Instant.parse("2026-06-01T08:00:00Z"), 90
        ),
        new Completion(
                "L01", "JAVA-1",
                Instant.parse("2026-06-01T09:00:00Z"), 95
        ),
        new Completion(
                "L02", "JAVA-9",
                Instant.parse("2026-06-01T10:00:00Z"), 80
        )
);

var errors = BatchContractValidator.validate(lessons, completions);
errors.forEach(System.out::println);
// Có DUPLICATE_COMPLETION và UNKNOWN_LESSON.
~~~

Trong đoạn này, mọi record đều **hợp lệ cục bộ**. Lỗi chỉ xuất hiện khi xét quan hệ trong lô.

### 5.1. Đặc điểm và giới hạn của bộ kiểm định

- Vòng đầu xây chỉ mục `lessonById` và kiểm tra vị trí duy nhất. Vòng sau dùng chỉ mục để kiểm tra tham chiếu và `Set` để phát hiện completion trùng.
- Với hành vi băm thông thường, độ phức tạp thời gian kỳ vọng là **O(L + C)** cho `L` bài học và `C` completion; chi phí bộ nhớ bổ sung cũng có thể tăng theo số khóa khác nhau.
- Việc dùng `Map`/`Set` dựa vào ngữ nghĩa `equals`/`hashCode` ổn định của khóa. Vì các khóa ở đây gồm `String` và `int`, chúng phù hợp với mục đích này.
- Các danh sách đầu vào phải chứa record đã được tạo hợp lệ, không có phần tử `null` và không bị sửa đồng thời trong khi kiểm tra; ví dụ sẽ từ chối `null` bằng ngoại lệ.
- Bộ kiểm định **chỉ biết những bản ghi được truyền vào**. Nếu `JAVA-9` thực ra đang tồn tại trong cơ sở dữ liệu nhưng không có trong danh sách `lessons`, hàm sẽ báo thiếu. Ngược lại, completion có thể trùng với bản ghi **đã lưu** dù không trùng trong lô.
- Khi `lessons` chứa nhiều bản ghi cùng `id`, hàm báo trùng nhưng vẫn dùng bản ghi đầu tiên để xác định có hay không khóa tham chiếu. Toàn bộ lô phải được **từ chối** nếu danh sách `issues` không rỗng, tránh tiếp tục xử lý bằng một trạng thái mơ hồ.

Bộ kiểm định lô chỉ là **một bước trước khi ghi**, chưa phải cơ chế bảo đảm ràng buộc toàn cục trên kho dữ liệu có nhiều người truy cập.

## 6. Quy trình kiểm tra hợp đồng theo từng ranh giới

Một luồng dữ liệu có thể tách thành các giai đoạn sau:

~~~mermaid
flowchart TD
    A["Dữ liệu bên ngoài: JSON / tệp / message"] --> B["Giải mã và kiểm tra cấu trúc"]
    B --> C["Chuẩn hóa và tạo record hợp lệ cục bộ"]
    C --> D["Kiểm tra quan hệ trong lô"]
    D --> E["Đối chiếu với trạng thái có thẩm quyền"]
    E --> F["Ghi nguyên tử bằng giao dịch / constraint DB"]
    F --> G["Cập nhật view / báo cáo dẫn xuất"]
    B --> X["Lỗi dữ liệu: thông tin rõ trường và nguyên nhân"]
    C --> X
    D --> X
    E --> X
    F --> Y["Xung đột/ràng buộc DB: trả lỗi hoặc xử lý theo chính sách"]
~~~

Ở từng bước, quyền sở hữu và trách nhiệm nên rõ ràng:

| Giai đoạn | Cần biết | Dạng kết quả mong muốn |
| --- | --- | --- |
| Giải mã | Schema và phiên bản hợp đồng | Giá trị chưa tin cậy hoặc lỗi parsing |
| Kiểm tra cục bộ | Một bản ghi | Record hợp lệ hoặc danh sách lỗi |
| Kiểm tra trong lô | Các bản ghi cùng lô, khóa quan hệ | Lô được chấp nhận hoặc danh sách vi phạm |
| Kiểm tra trạng thái chung | Bản ghi đã lưu, các thay đổi có thể đồng thời | Quyết định tại nguồn dữ liệu có thẩm quyền |
| Ghi dữ liệu | Giao dịch, khóa, constraint | Trạng thái bền vững hoặc lỗi giao dịch |
| Báo cáo | Dữ liệu đã được chấp nhận | Projection, chỉ số hoặc snapshot dễ đọc |

**Nguyên tắc thiết kế:** để mỗi hàm kiểm tra nhận **dữ liệu cần thiết** và trả **kết quả có cấu trúc**. Chức năng kiểm tra cục bộ không nên tự gọi mạng để xác minh khóa ngoại; một lớp orchestration có thể chuẩn bị dữ liệu và gọi bộ kiểm định liên bản ghi sau.

### 6.1. Báo lỗi như dữ liệu

Thay vì chỉ ghi log “invalid data”, hãy trả kết quả có `code`, `location` và `message`. Mã lỗi ổn định giúp phía gọi phân loại, trong khi `location` giúp đánh dấu đúng hàng/thuộc tính. Ví dụ:

~~~json
[
  {
    "code": "DUPLICATE_COMPLETION",
    "location": "completions[1]",
    "message": "Một học viên hoàn thành cùng bài nhiều lần"
  },
  {
    "code": "UNKNOWN_LESSON",
    "location": "completions[2].lessonId",
    "message": "Bài học được tham chiếu không tồn tại"
  }
]
~~~

Với API có dữ liệu nhạy cảm, không nên gửi toàn bộ bản ghi hoặc giá trị định danh riêng tư vào thông báo lỗi/log. `code` và vị trí thường đủ để hỗ trợ chẩn đoán mà không làm lộ nội dung.

## 7. Cơ sở dữ liệu là nơi thực thi nhiều ràng buộc toàn cục

Khi nhiều tác vụ cùng tạo và sửa dữ liệu, kho dữ liệu trung tâm thường là nơi thực thi quy tắc chung có thẩm quyền. Ví dụ dưới đây dùng cú pháp SQL gần PostgreSQL để minh họa các loại constraint phổ biến; cú pháp và hành vi chi tiết có thể khác giữa các hệ quản trị.

~~~sql
CREATE TABLE course (
    course_id TEXT PRIMARY KEY
);

CREATE TABLE learner (
    learner_id TEXT PRIMARY KEY
);

CREATE TABLE lesson (
    lesson_id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL REFERENCES course(course_id),
    position INTEGER NOT NULL CHECK (position > 0),
    UNIQUE (course_id, position)
);

CREATE TABLE completion (
    learner_id TEXT NOT NULL REFERENCES learner(learner_id),
    lesson_id TEXT NOT NULL REFERENCES lesson(lesson_id),
    completed_at TIMESTAMPTZ NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

Các constraint tương ứng với những loại ràng buộc sau:

| Constraint | Tác dụng | Phạm vi |
| --- | --- | --- |
| `NOT NULL` | Không chấp nhận giá trị `NULL` ở trường bắt buộc | Một bản ghi |
| `CHECK (score BETWEEN 0 AND 100)` | Điểm số phải thuộc khoảng | Một bản ghi |
| `PRIMARY KEY (lesson_id)` | Định danh bài học duy nhất, không `NULL` | Giữa các bản ghi trong bảng |
| `UNIQUE (course_id, position)` | Không có hai bài cùng vị trí trong một khóa | Giữa các bản ghi trong bảng |
| `FOREIGN KEY` / `REFERENCES` | Completion không trỏ đến bài học hoặc học viên không tồn tại | Giữa các bảng |
| `PRIMARY KEY (learner_id, lesson_id)` | Chỉ một completion cho một học viên/bài học | Giữa các bản ghi trong bảng |

Nếu quy tắc là “mỗi lần làm bài tạo một bản ghi riêng”, khóa chính trong bảng `completion` phải được thiết kế khác: ví dụ thêm `attempt_id`, đồng thời quy định cách lấy kết quả sau cùng và xử lý các lần làm lại.

**Chú ý về `NULL`:** các hệ SQL thường có quy tắc đặc biệt cho `NULL` và `UNIQUE`; không nên cho rằng `UNIQUE(a, b)` luôn cấm mọi biến thể có `NULL`. Nếu một phần khóa được dùng làm định danh bắt buộc, hãy khai báo `NOT NULL` hoặc dùng `PRIMARY KEY` theo nhu cầu.

### 7.1. `CHECK` không phù hợp để nhìn khắp cả bảng

Một constraint kiểm tra nội bộ bản ghi như `CHECK(score >= 0)` là tự nhiên. Nhưng quy tắc “tổng điểm của mọi bản ghi không quá hạn mức” thường **không thể** được mô tả bằng `CHECK` đơn giản vì cần tổng hợp hoặc truy vấn các hàng khác.

Tùy nhu cầu, nên dùng:

- **Bảng dữ liệu chuẩn hóa + tính dẫn xuất:** giảm số trạng thái phải đồng bộ.
- **Khóa duy nhất, khóa ngoại, constraint chuyên dụng:** nếu cơ sở dữ liệu có sẵn cơ chế diễn đạt quy tắc.
- **Giao dịch nguyên tử và chiến lược khóa hoặc mức cô lập thích hợp:** khi nhiều bản ghi cùng tham gia quyết định.
- **Đối soát sau ghi:** dành cho yêu cầu cho phép nhất quán cuối cùng, hoặc để phát hiện dữ liệu lệch do nhập/báo cáo; đối soát **không thay thế** ràng buộc cần bảo đảm tức thì.

Trong hệ có nhiều dịch vụ hoặc nhiều kho dữ liệu, không phải mọi ràng buộc đều có thể đặt trong cùng một giao dịch; khi đó cần công khai chính sách nhất quán, phiên bản dữ liệu và cách khôi phục nếu một phần tác vụ thất bại.

## 8. Kiểm tra ứng dụng không đủ khi có truy cập đồng thời

Hãy xét hai yêu cầu cùng thêm completion cho cặp `(L01, JAVA-1)`:

~~~text
Thời điểm   Yêu cầu A                    Yêu cầu B
---------   --------------------------   --------------------------
t1          SELECT: chưa có bản ghi
t2                                       SELECT: chưa có bản ghi
t3          Quyết định INSERT
t4                                       Quyết định INSERT
t5          Ghi dữ liệu
t6                                       Ghi dữ liệu
~~~

Cả hai yêu cầu đều có thể vượt qua kiểm tra “chưa có completion” tại tầng ứng dụng. Nếu cơ sở dữ liệu không bảo đảm ràng buộc duy nhất, hệ thống có nguy cơ ghi hai bản ghi trùng.

Trong ví dụ SQL ở trên, **`PRIMARY KEY(learner_id, lesson_id)`** bảo vệ dữ liệu: hai lệnh chèn xung đột không thể cùng được chấp nhận như hai hàng hợp lệ. Ứng dụng phải xử lý kết quả xung đột theo chính sách: trả `409 Conflict`, coi yêu cầu gửi lại là đã hoàn thành, hoặc áp dụng ngữ nghĩa cập nhật có kiểm soát.

Ví dụ PostgreSQL cho nghiệp vụ **chấp nhận yêu cầu gửi lại mà không tạo thêm completion**:

~~~sql
INSERT INTO completion (
    learner_id, lesson_id, completed_at, score
) VALUES (
    'L01', 'JAVA-1', '2026-06-01T08:00:00Z', 90
)
ON CONFLICT (learner_id, lesson_id) DO NOTHING;
~~~

**Không phải lúc nào `DO NOTHING` cũng đúng.** Nếu yêu cầu gửi lại có điểm khác, việc im lặng bỏ qua có thể che giấu xung đột nghiệp vụ. Cần xác định rõ liệu thao tác là “tạo đúng một lần”, “cập nhật điểm cao nhất” hay “lưu mọi lượt làm”.

### 8.1. Ràng buộc tổng hợp và thao tác nguyên tử

Ví dụ học viên có hạn mức 1.000 giây cho một loại hoạt động. Hai tác vụ đều thấy đã dùng 900 giây và cùng muốn cộng thêm 80. Nếu cả hai kiểm tra trên bản sao 900 và ghi riêng, tổng có thể vượt hạn mức hoặc một cập nhật làm mất cập nhật còn lại.

Một cách giải quyết là thiết kế bản ghi hạn mức có điều kiện cập nhật **ngay trong thao tác ghi**; ví dụ PostgreSQL:

~~~sql
-- Giả sử seconds_to_add đã được kiểm tra là số nguyên không âm.
UPDATE learner_quota
SET used_seconds = used_seconds + :seconds_to_add
WHERE learner_id = :learner_id
  AND used_seconds <= max_seconds - :seconds_to_add
RETURNING used_seconds;
~~~

Ký hiệu `:seconds_to_add` và `:learner_id` là **tham số của tầng truy cập dữ liệu** trong ví dụ, cần được gắn giá trị bằng cơ chế parameter binding của thư viện đang dùng. Khi chạy trực tiếp SQL chuẩn bị từ PostgreSQL, ký hiệu tham số có thể có dạng `$1`, `$2`; không chèn thẳng chuỗi dữ liệu đầu vào vào câu lệnh SQL.

Đây là minh họa cách gắn điều kiện vào lệnh cập nhật: khi hai tác vụ cùng tranh chấp một hàng, cơ chế cập nhật/khóa hàng của hệ quản trị giúp điều kiện được đánh giá theo trạng thái thích hợp. Nếu không có hàng nào được trả về, ứng dụng phải xử lý trường hợp không tồn tại học viên hoặc đã vượt hạn mức.

Khi lệnh cập nhật còn gắn với việc tạo sự kiện, **đưa cả hai thao tác vào cùng giao dịch** và hủy giao dịch nếu bất kỳ bước nào thất bại. Không nên tự suy ra rằng “đã kiểm tra trong code Java” đủ để giữ hợp đồng giữa các bản ghi.

Tùy bài toán, có thể cần chiến lược khóa, khóa phiên bản/optimistic concurrency, mức cô lập `SERIALIZABLE` hoặc cơ chế giao dịch đặc biệt. Chọn cách nào phải dựa vào ràng buộc cần giữ và hành vi của hệ lưu trữ đang dùng.

## 9. Nguyên tắc “một nguồn sự thật” và dữ liệu dẫn xuất

Giả sử nền tảng lưu:

~~~text
completion: L01 hoàn thành JAVA-1
completion: L01 hoàn thành JAVA-2
learner_course_progress: L01, JAVA, completedLessons = 1
~~~

Nếu `completedLessons` có thể tính từ bảng `completion`, thì lưu riêng một bản đếm mà không kiểm soát cập nhật tạo ra **hai nguồn dữ liệu có thể mâu thuẫn**. Đây là lỗi liên bản ghi thường gặp.

Có hai hướng hợp lệ:

**Tính lại khi cần:** xây dựng view/truy vấn tổng hợp từ completion. Giảm nguy cơ lệch trạng thái, phù hợp khi lưu lượng đọc vừa phải và chi phí tổng hợp hợp lý.

**Lưu bản tổng hợp:** tăng tốc đọc nhưng phải công khai cơ chế đồng bộ, ví dụ cập nhật completion và bộ đếm trong cùng giao dịch, cập nhật theo sự kiện có khóa idempotency hoặc đối soát định kỳ. Hướng này phù hợp khi số lượng đọc lớn và độ trễ cho phép có thể được xác định.

Trong DOP, các bản ghi được chuẩn hóa và các kết quả dẫn xuất là những **biểu diễn khác nhau cho những mục đích xử lý khác nhau**. Không nên buộc một cấu trúc dữ liệu vừa là nguồn sự thật bất biến, vừa là cache luôn thay đổi, vừa là báo cáo API mà không làm rõ quyền sở hữu.

## 10. Khi nào kiểm tra toàn tập, khi nào dựa vào chỉ mục?

Kiểm tra ngây thơ mỗi completion bằng cách quét toàn bộ danh sách lesson:

~~~java
for (Completion c : completions) {
    boolean found = lessons.stream()
            .anyMatch(l -> l.id().equals(c.lessonId()));
    // ...
}
~~~

Độ phức tạp trong tình huống xấu có thể tăng gần **O(L × C)** vì mỗi completion lại quét nhiều lesson.

Xây chỉ mục trước bằng `Map<String, Lesson>`, rồi tra theo khóa, thường cho thời gian kỳ vọng khoảng **O(L + C)**. Đây là một ví dụ nhỏ về cách DOP lựa chọn biểu diễn theo **mẫu truy cập thực tế**:

- Dữ liệu gốc: danh sách record giúp biểu diễn rõ bài học và completion.
- Dữ liệu trung gian: `Map` và `Set` giúp truy vấn khóa hiệu quả.
- Kết quả: danh sách `Violation` giúp các tầng khác trình bày lỗi và quyết định chấp nhận/từ chối.

Điều đó không có nghĩa mọi hệ thống phải xây bản sao toàn bộ dữ liệu trong RAM. Với tập lớn hoặc dữ liệu đến liên tục, việc kiểm tra thường kết hợp các chỉ mục của cơ sở dữ liệu, phân lô và khóa toàn cục.

### 10.1. Phân lô có thể bỏ sót ràng buộc toàn cục

Giả sử một triệu completion được chia thành 100 lô nhỏ. Mỗi lô không có cặp `(learnerId, lessonId)` trùng, nhưng một khóa có thể xuất hiện ở **hai lô khác nhau**.

Do đó:

> “Mọi lô đều hợp lệ” **không suy ra** “hợp tất cả lô đều hợp lệ” khi ràng buộc xét trên toàn tập.

Có thể giải quyết bằng chỉ mục khóa chung, constraint duy nhất ở kho dữ liệu, thuật toán sắp xếp và duyệt theo khóa, hoặc bộ kiểm định toàn cục có lưu trạng thái. Phân vùng theo khóa hợp lý cũng giúp kiểm tra cục bộ trong phân vùng, nhưng cần chứng minh cùng một khóa luôn được đưa vào cùng phân vùng.

### 10.2. Liên hệ với bộ nhớ, batch, ECS và SIMD

Không phải mọi ràng buộc cần cùng một chiến lược:

- Ràng buộc cục bộ như `score` trong khoảng cho phép có thể kiểm tra tuần tự trên cột số, thuận lợi cho xử lý theo lô và đôi khi SIMD.
- Ràng buộc duy nhất thường cần tra cứu/sắp xếp khóa; hiệu năng chịu ảnh hưởng của `HashSet`/`Map`, index và locality.
- Ràng buộc tham chiếu gần với thao tác join hoặc tra bảng theo khóa.
- Ràng buộc tổng hợp có thể sử dụng phép cộng dồn theo nhóm hoặc các bảng dẫn xuất.
- Trong ECS, hệ thống có thể kiểm tra một quy tắc trên một nhóm component theo batch; nhưng quan hệ giữa nhiều entity vẫn cần cấu trúc truy vấn và nguồn dữ liệu chung.

Kiểu dữ liệu và cách bố trí bộ nhớ **không tự bảo đảm tính đúng đắn**. SoA, SIMD hoặc vectorization chỉ có ích khi ràng buộc và lượng dữ liệu thực sự phù hợp với chúng. Hiệu quả cần được đo bằng thời gian xử lý, bộ nhớ, chi phí chỉ mục, cấp phát và chi phí đồng bộ.

## 11. Những quyết định hợp đồng cần ghi rõ

Trước khi lập trình bộ kiểm định, hãy thống nhất các câu hỏi có ảnh hưởng trực tiếp đến kết quả:

| Quyết định | Ví dụ |
| --- | --- |
| Khóa so sánh có chuẩn hóa không? | `"java-1"` và `"JAVA-1"` có phải cùng lesson? |
| Phạm vi duy nhất là gì? | Duy nhất theo `lessonId`, theo `(courseId, position)` hay theo `(learnerId, lessonId)`? |
| Xử lý thiếu tham chiếu thế nào? | Từ chối, chờ dữ liệu đến sau hay dùng mã dự phòng? |
| Bản ghi trùng có được coi là retry không? | Bỏ qua có kiểm tra payload, trả lỗi hoặc tạo `attemptId` mới? |
| Kiểm tra tại thời điểm nào? | Khi nhận lô, trước ghi, trong giao dịch hay sau ghi? |
| Bản ghi bị xóa có ảnh hưởng đến lịch sử không? | Cấm xóa, xóa dây chuyền hay lưu snapshot tham chiếu? |
| Quy tắc tổng hợp có cần nhất quán tức thì không? | Đồng bộ giao dịch hay chấp nhận trễ vài giây? |
| Ai có quyền sửa dữ liệu? | Record chỉ đọc, service riêng, giao dịch DB, nguồn sự thật nào? |
| Thông tin lỗi gồm gì? | Mã, vị trí, nguyên nhân, hành động khắc phục; tránh lộ dữ liệu nhạy cảm |

Một tài liệu hợp đồng nên mô tả các lựa chọn này dưới dạng **quy tắc kiểm chứng được**. Chỉ viết “dữ liệu phải hợp lệ và không trùng” là chưa đủ để hai đội độc lập triển khai giống nhau.

## 12. Lỗi thường gặp

**Nhầm ràng buộc trên nhiều trường với ràng buộc trên nhiều bản ghi.** Điều kiện `startAt < endAt` trong một lịch là cục bộ; “không có hai lịch trùng nhau” mới là liên bản ghi. Phân biệt đúng giúp đặt logic ở vị trí phù hợp.

**Chỉ dựa vào type hoặc constructor.** Kiểu tĩnh và constructor bảo vệ hợp đồng cục bộ của object. Chúng không thể xác minh bảng lesson có khóa tham chiếu, hoặc có completion đã lưu từ yêu cầu trước.

**Chỉ kiểm tra trùng trong lô mới.** Lô có thể không trùng nội bộ nhưng trùng với dữ liệu đã tồn tại. Phải có ràng buộc ở nguồn dữ liệu có thẩm quyền.

**Kiểm tra rồi ghi qua hai thao tác không đồng bộ.** Hai tác vụ có thể cùng nhìn thấy trạng thái cũ. Hãy dùng constraint và giao dịch phù hợp để giải quyết cạnh tranh.

**Lưu nhiều bản sao của cùng một sự thật mà không đồng bộ.** Bộ đếm tiến độ có thể lệch so với completion. Tính dẫn xuất hoặc có cơ chế cập nhật nhất quán.

**Giữ ràng buộc nhưng không giải thích chính sách trùng.** “Một completion cho một bài” khác với “mỗi lần làm tạo một attempt”. Chọn sai khóa duy nhất sẽ làm mất dữ liệu hợp lệ hoặc cho phép dữ liệu không mong muốn.

**Dùng vòng lặp lồng nhau cho mọi quan hệ.** Với tập dữ liệu lớn, cách làm này tốn thời gian. Chọn chỉ mục `Map`/`Set`, join cơ sở dữ liệu hoặc cấu trúc phù hợp với tải thực tế.

**Quên trạng thái lịch sử.** Một bản ghi có thể hợp lệ lúc tạo nhưng trở nên “không còn phù hợp” với quy tắc mới. Cần thiết kế phiên bản hợp đồng, chiến lược migration và chính sách giữ dữ liệu lịch sử.

## 13. Bài tập ứng dụng: kiểm tra dữ liệu nhập khóa học

Hệ thống nhận hai tập:

~~~json
{
  "lessons": [
    {"id": "L1", "courseId": "C1", "position": 1},
    {"id": "L2", "courseId": "C1", "position": 2},
    {"id": "L3", "courseId": "C1", "position": 2}
  ],
  "completions": [
    {"learnerId": "U1", "lessonId": "L1", "completedAt": "2026-06-01T08:00:00Z", "score": 90},
    {"learnerId": "U1", "lessonId": "L1", "completedAt": "2026-06-01T08:30:00Z", "score": 95},
    {"learnerId": "U2", "lessonId": "L9", "completedAt": "2026-06-01T09:00:00Z", "score": 70}
  ]
}
~~~

**Yêu cầu:**

1. Phân loại các quy tắc: `position > 0`, `score` trong khoảng `[0,100]`, `(courseId, position)` duy nhất, `lessonId` tồn tại, `(learnerId, lessonId)` duy nhất.
2. Chỉ ra bản ghi vi phạm và cấp độ ràng buộc tương ứng.
3. Đề xuất cấu trúc dữ liệu cho kiểm tra một lô có hàng trăm nghìn bản ghi.
4. Nếu bảng completion đã có `(U1, L1)` từ trước, cần bảo vệ điều kiện nào khi ghi dữ liệu mới?
5. Nếu quy tắc thay đổi để cho phép học lại không giới hạn, khóa chính và truy vấn “kết quả mới nhất” cần đổi như thế nào?

**Gợi ý lời giải:**

- `position > 0` và phạm vi `score`: ràng buộc cục bộ. Ba quy tắc còn lại cần xét nhiều bản ghi hoặc nhiều bảng.
- `L3` trùng vị trí 2 với `L2` trong `C1`; completion thứ hai của `U1` trùng cặp khóa với completion đầu; `U2` tham chiếu `L9` không có trong tập lesson đã cho.
- Dùng `Map<lessonId, Lesson>` và `Set<(courseId,position)>` cho lesson; dùng `Set<(learnerId,lessonId)>` cho completion. Nếu dữ liệu lớn hơn khả năng RAM, dựa vào index DB, phân lô/sắp xếp hoặc cấu trúc lưu tạm thích hợp.
- Phải kiểm tra với trạng thái **đã lưu** và có constraint duy nhất tại DB để ngăn hai lệnh ghi đồng thời phá quy tắc.
- Có thể thêm `attemptId` làm định danh mỗi lượt làm, lưu `(learnerId, lessonId, attemptedAt, attemptId)`. Để lấy lượt mới nhất, cần thứ tự xác định: sắp theo thời điểm, kèm `attemptId` hoặc số thứ tự đơn điệu để giải quyết trường hợp trùng timestamp. Chính sách điểm số cuối cùng hay cao nhất phải được diễn đạt riêng.

### Bài tập mở rộng

Thiết kế một hệ thống đặt lịch phòng học với record `Booking(roomId, start, end)`. Viết ràng buộc cục bộ `start < end`; sau đó xây hàm kiểm tra nhiều booking không chồng lấn trong từng phòng. Thử hai cách:

- So sánh từng cặp lịch theo công thức chồng lấn.
- Nhóm theo `roomId`, sắp xếp theo `start`, rồi duyệt các khoảng liền kề để phát hiện vi phạm.

Phân tích độ phức tạp: cách so sánh từng cặp có thể `O(n²)`; nhóm và sắp xếp thường khoảng `O(n log n)`, còn bước kiểm tra sau sắp xếp là tuyến tính. Sau cùng, trả lời vì sao cả hai cách vẫn cần cơ chế giao dịch khi **hai yêu cầu đặt phòng cùng được gửi đồng thời**.

## 14. Câu hỏi tự kiểm tra

1. Kiểm tra hai trường trong cùng record khác gì kiểm tra giữa hai record?
2. Vì sao `record`, generic hoặc kiểu tĩnh không thể tự bảo đảm khóa ngoại hợp lệ?
3. Khi nào nên trả danh sách `Violation` thay vì ném ngoại lệ ngay ở lỗi đầu tiên?
4. Tại sao một `Set` giúp kiểm tra cặp khóa duy nhất mà không cần duyệt các cặp bản ghi?
5. Bộ kiểm định lô có thể bỏ sót trùng lặp nào so với dữ liệu đã lưu?
6. Tại sao `SELECT` rồi `INSERT` trong hai thao tác riêng không bảo đảm tính duy nhất dưới đồng thời?
7. Trường hợp nào nên dùng `UNIQUE`, `FOREIGN KEY` và `CHECK` trong cơ sở dữ liệu?
8. Lưu bộ đếm dẫn xuất có rủi ro gì và làm thế nào giảm rủi ro đó?
9. Tại sao thay đổi yêu cầu “một completion” thành “nhiều attempts” cần thay đổi khóa dữ liệu?
10. Tính cục bộ bộ nhớ, batch và SIMD có quan hệ thế nào với hiệu năng kiểm định, và vì sao chúng không thay thế hợp đồng đúng?

## 15. Tổng kết

**Ràng buộc trong một bản ghi** là điều kiện có thể đánh giá từ chính bản ghi: kiểu, tính bắt buộc, phạm vi giá trị và quan hệ giữa các trường. **Ràng buộc giữa nhiều bản ghi** là điều kiện phải xét thêm tập dữ liệu hoặc trạng thái khác: tính duy nhất, tham chiếu, thứ tự, tổng hợp và tính nhất quán theo thời gian.

Trong Data Oriented Programming, nên biểu diễn dữ liệu rõ ràng, kiểm tra theo ranh giới trách nhiệm, dùng hàm độc lập để xác thực quan hệ, chọn `Map`/`Set`/chỉ mục theo mẫu truy cập, rồi dựa vào cơ sở dữ liệu và giao dịch để bảo đảm những điều kiện cần giữ dưới truy cập đồng thời. **Một bản ghi hợp lệ chưa đủ: trạng thái tổng thể phải tiếp tục hợp lệ sau mọi thao tác được chấp nhận.**
