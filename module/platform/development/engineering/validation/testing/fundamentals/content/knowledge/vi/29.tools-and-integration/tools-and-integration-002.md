# Từ một phép kiểm chứng Java nhỏ đến phép kiểm thử dùng JUnit

## 1. Từ việc tự chạy một kiểm tra đến một test có thể quản lý

Giả sử Booking API cần kiểm tra khoảng thời gian đặt phòng. Một khoảng hợp lệ phải có thời điểm kết thúc sau thời điểm bắt đầu. Nhóm có thể viết một chương trình Java nhỏ, gọi hàm kiểm tra với vài giá trị rồi in kết quả. Cách này giúp xác nhận nhanh một giả thuyết, nhưng khi số trường hợp tăng lên, nhóm cần một cơ chế có thể phát hiện test, chạy lặp lại, báo rõ expected và actual, quản lý dữ liệu trước/sau test và tích hợp với build.

JUnit là framework kiểm thử cho Java. Với JUnit Jupiter, người viết khai báo test bằng annotation như @Test và dùng assertion để xác minh kết quả. Test runner tìm các test đã khai báo, thực thi chúng và tổng hợp kết quả cho người phát triển hoặc CI.

Bài học đi theo một tiến trình có thể làm lại:

1. Viết một phép kiểm chứng Java thủ công tối thiểu.
2. Nhận ra giới hạn của chương trình kiểm tra tự viết.
3. Chuyển cùng hành vi sang JUnit Jupiter.
4. Dùng assertion để diễn đạt expected rõ ràng.
5. Tổ chức setup và teardown theo vòng đời test.
6. Hiểu test discovery, quy tắc đặt tên và báo cáo failure.
7. Làm test deterministic để kết quả có thể tái hiện.
8. Chạy test qua Maven hoặc Gradle và tích hợp vào quy trình build.

Sau bài học, bạn có thể viết và chạy một kiểm tra Java không cần framework; chuyển kiểm tra đó thành test JUnit Jupiter; chọn assertion phù hợp; giải thích Arrange–Act–Assert và vòng đời test; tổ chức test class để runner phát hiện đúng; đọc failure output; đặt tên theo hành vi; làm test deterministic; và chạy test bằng build tool.

Ví dụ xuyên suốt dùng Java 17, JUnit Jupiter 5 và một lớp kiểm tra khoảng thời gian đặt phòng. Các phiên bản trong cấu hình là ví dụ ổn định để minh họa; dự án thực tế cần tuân theo version đã được nhóm quản lý.

## 2. Chuẩn bị ví dụ Java nhỏ

### 2.1. Xác định hành vi cần kiểm tra

Quy tắc nghiệp vụ giả định:

- Thời điểm bắt đầu và kết thúc phải có giá trị.
- Thời điểm kết thúc phải sau thời điểm bắt đầu.
- Hai mốc bằng nhau hoặc kết thúc trước khi bắt đầu là không hợp lệ.

Đây là một hàm thuần: kết quả chỉ phụ thuộc vào hai đầu vào, không đọc file, gọi mạng, truy vấn database hay phụ thuộc đồng hồ hệ thống. Vì vậy nó phù hợp để bắt đầu bằng một unit test nhỏ.

### 2.2. Viết lớp cần kiểm tra

Tạo file BookingTimeValidator.java:

~~~java
package com.example.booking;

import java.time.Instant;

public final class BookingTimeValidator {

    public boolean isValid(Instant start, Instant end) {
        return start != null
                && end != null
                && end.isAfter(start);
    }
}
~~~

Hàm trả về true khi cả hai mốc tồn tại và end nằm sau start. Hàm không tự ném exception cho đầu vào null; quy tắc hiện tại xem các trường hợp đó là không hợp lệ.

### 2.3. Viết chương trình kiểm tra thủ công

Tạo file BookingTimeValidatorManualCheck.java:

~~~java
package com.example.booking;

import java.time.Instant;

public final class BookingTimeValidatorManualCheck {

    public static void main(String[] args) {
        BookingTimeValidator validator = new BookingTimeValidator();

        Instant start = Instant.parse("2026-05-10T09:00:00Z");
        Instant later = Instant.parse("2026-05-10T10:00:00Z");
        Instant same = Instant.parse("2026-05-10T09:00:00Z");
        Instant earlier = Instant.parse("2026-05-10T08:00:00Z");

        check(true, validator.isValid(start, later), "later end");
        check(false, validator.isValid(start, same), "same end");
        check(false, validator.isValid(start, earlier), "earlier end");
        check(false, validator.isValid(null, later), "null start");
        check(false, validator.isValid(start, null), "null end");

        System.out.println("All manual checks passed.");
    }

    private static void check(
            boolean expected,
            boolean actual,
            String scenario
    ) {
        if (expected != actual) {
            throw new AssertionError(
                    scenario
                            + ": expected " + expected
                            + " but was " + actual
            );
        }
    }
}
~~~

Phương thức check so sánh expected với actual. Nếu khác nhau, nó ném AssertionError và chương trình kết thúc với lỗi. Nếu tất cả đều đúng, dòng xác nhận cuối cùng được in ra.

### 2.4. Biên dịch và chạy

Từ thư mục gốc của ví dụ, biên dịch hai file vào thư mục out:

~~~shell
javac -d out src/main/java/com/example/booking/BookingTimeValidator.java src/test/java/com/example/booking/BookingTimeValidatorManualCheck.java
~~~

Sau đó chạy lớp có main:

~~~shell
java -cp out com.example.booking.BookingTimeValidatorManualCheck
~~~

Kết quả mong đợi:

~~~text
All manual checks passed.
~~~

Nếu sửa expected hoặc implementation để một trường hợp sai, chương trình sẽ ném AssertionError. Stack trace chỉ ra vị trí lỗi và thông điệp do check tạo ra.

### 2.5. Phép kiểm chứng thủ công đã làm được gì?

Cách làm này có giá trị:

- Có thể chạy ngay bằng JDK.
- Cho thấy rõ input, expected và actual.
- Không cần phụ thuộc framework.
- Hữu ích khi thử một hàm nhỏ hoặc điều tra nhanh.

Tuy nhiên, người viết phải tự xây dựng mọi thứ: cách nhóm test, cách phát hiện, cách ghi nhận nhiều failure, setup/teardown, báo cáo, lọc test và tích hợp build. Khi dự án lớn lên, phần hạ tầng tự viết dễ trở thành một framework nhỏ thiếu nhất quán.

## 3. Vì sao cần JUnit?

### 3.1. Framework chuẩn hóa cách khai báo test

JUnit cung cấp annotation để đánh dấu test và lifecycle method; assertion có expected/actual; test runner và test discovery; setup/teardown theo từng test hoặc cả class; test grouping, filtering và parameterized tests; report cho IDE và build tool; extension để mở rộng khi cần.

Người viết tập trung vào hành vi cần kiểm chứng thay vì tự quản lý vòng lặp và báo cáo.

### 3.2. Unit test và vai trò của JUnit

JUnit là framework chạy test; nó không tự quyết định test thuộc cấp độ nào. Một test JUnit có thể là unit test, integration test hoặc dạng kiểm thử khác tùy phạm vi và dependency mà nó sử dụng.

BookingTimeValidator chỉ xử lý hai giá trị Instant, không cần network hay database. Test cho lớp này là unit test vì kiểm tra một đơn vị nhỏ trong isolation.

### 3.3. JUnit Jupiter và JUnit Platform

Trong hệ sinh thái JUnit 5:

- JUnit Platform cung cấp nền tảng launch và discovery test.
- JUnit Jupiter cung cấp programming model và API cho test JUnit 5.
- JUnit Vintage hỗ trợ chạy test JUnit 3/4 cũ trên Platform khi dự án cần tương thích.

Khi tạo test mới trong bài học này, ta dùng JUnit Jupiter. Không nhầm annotation của JUnit 4 với JUnit Jupiter vì hai API có package khác nhau.

## 4. Chuyển phép kiểm chứng thủ công thành JUnit

### 4.1. Cấu trúc thư mục

Một dự án Maven thường có dạng:

~~~text
booking-validator/
  pom.xml
  src/
    main/
      java/
        com/example/booking/
          BookingTimeValidator.java
    test/
      java/
        com/example/booking/
          BookingTimeValidatorTest.java
~~~

Mã sản phẩm nằm trong src/main/java. Test nằm trong src/test/java. Build tool dùng quy ước này để biên dịch và chạy riêng phần test.

### 4.2. Tạo test class đầu tiên

Tạo BookingTimeValidatorTest.java:

~~~java
package com.example.booking;

import java.time.Instant;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BookingTimeValidatorTest {

    @Test
    void returnsTrueWhenEndIsAfterStart() {
        BookingTimeValidator validator = new BookingTimeValidator();
        Instant start = Instant.parse("2026-05-10T09:00:00Z");
        Instant end = Instant.parse("2026-05-10T10:00:00Z");

        boolean actual = validator.isValid(start, end);

        assertTrue(actual);
    }

    @Test
    void returnsFalseWhenEndEqualsStart() {
        BookingTimeValidator validator = new BookingTimeValidator();
        Instant start = Instant.parse("2026-05-10T09:00:00Z");

        boolean actual = validator.isValid(start, start);

        assertFalse(actual);
    }
}
~~~

JUnit phát hiện các method có @Test và chạy chúng. Nếu assertion đúng, test Pass. Nếu assertion không đúng, JUnit ghi nhận test Fail và tiếp tục chạy các test còn lại theo engine và cấu hình.

### 4.3. Điều gì đã thay đổi so với main thủ công?

Không cần tự viết vòng lặp gọi từng scenario; không cần tự bắt AssertionError để đếm kết quả; test runner quản lý trạng thái từng test; mỗi test có tên và vị trí failure riêng; build tool có thể phát hiện và chạy test tự động; report có thể được dùng trong CI.

JUnit không làm expected trở nên đúng một cách tự động. Người viết vẫn phải chọn test basis, dữ liệu và assertion có ý nghĩa.

## 5. Cấu trúc Arrange–Act–Assert

### 5.1. Arrange — chuẩn bị

Arrange thiết lập đối tượng, dữ liệu và trạng thái ban đầu:

~~~java
BookingTimeValidator validator = new BookingTimeValidator();
Instant start = Instant.parse("2026-05-10T09:00:00Z");
Instant end = Instant.parse("2026-05-10T10:00:00Z");
~~~

Dữ liệu nên cụ thể, dễ đọc và liên quan trực tiếp đến scenario.

### 5.2. Act — thực hiện hành động

Act gọi hành vi đang kiểm tra:

~~~java
boolean actual = validator.isValid(start, end);
~~~

Một test thường nên có một hành động chính. Nếu test gọi nhiều thao tác độc lập, khi Fail sẽ khó xác định hành vi nào gây lỗi.

### 5.3. Assert — xác minh kết quả

Assert so sánh actual với expected:

~~~java
assertTrue(actual, "A range ending later should be valid");
~~~

Thông điệp nên giải thích ý nghĩa nghiệp vụ. Tránh thông điệp chỉ lặp lại tên biến hoặc ghi “failed”.

### 5.4. Một test hoàn chỉnh theo AAA

~~~java
@Test
void returnsFalseWhenEndIsBeforeStart() {
    // Arrange
    BookingTimeValidator validator = new BookingTimeValidator();
    Instant start = Instant.parse("2026-05-10T10:00:00Z");
    Instant end = Instant.parse("2026-05-10T09:00:00Z");

    // Act
    boolean actual = validator.isValid(start, end);

    // Assert
    assertFalse(actual, "An end before start must be rejected");
}
~~~

AAA không phải cú pháp bắt buộc của JUnit. Đây là quy ước giúp test dễ đọc và review. Có thể dùng tên Given–When–Then thay thế nếu nhóm đã thống nhất.

## 6. Chọn assertion phù hợp

### 6.1. Assertion cho boolean

~~~java
assertTrue(validator.isValid(start, end));
assertFalse(validator.isValid(start, start));
~~~

Dùng assertTrue hoặc assertFalse khi hành vi được biểu diễn bằng điều kiện đúng/sai.

### 6.2. Assertion cho giá trị

~~~java
assertEquals(60, actualDurationMinutes);
assertNotEquals("Pending", actualStatus);
~~~

assertEquals thường nhận expected trước, actual sau. Đặt đúng thứ tự giúp failure output dễ hiểu.

### 6.3. Assertion cho null và identity

~~~java
assertNotNull(bookingId);
assertNull(optionalValue);
assertSame(expectedInstance, actualInstance);
assertNotSame(firstInstance, secondInstance);
~~~

Chỉ dùng assertion identity khi yêu cầu thực sự nói về cùng một object reference. Đối với dữ liệu nghiệp vụ, so sánh giá trị thường phù hợp hơn.

### 6.4. Assertion cho exception

Nếu contract yêu cầu một input gây exception, dùng assertThrows:

~~~java
IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> validator.parseRange("invalid")
);

assertEquals("Invalid range", error.getMessage());
~~~

Ví dụ này giả định lớp có phương thức parseRange. Nếu API thực tế trả false thay vì ném exception, test phải kiểm tra false. Không áp đặt kiểu xử lý lỗi chỉ vì assertion đó thuận tiện.

assertThrows chấp nhận exception thuộc đúng type hoặc subtype. Nếu cần chính xác một lớp exception cụ thể, cân nhắc API assertion phù hợp và xác minh semantics của phiên bản JUnit đang dùng.

### 6.5. Gom nhiều assertion có liên quan

~~~java
assertAll(
        "booking range",
        () -> assertTrue(validator.isValid(start, end)),
        () -> assertFalse(validator.isValid(end, start)),
        () -> assertFalse(validator.isValid(start, start))
);
~~~

assertAll chạy các assertion trong nhóm và báo các failure thu thập được. Dùng khi các kiểm tra cùng mô tả một nhóm kết quả liên quan. Không gom quá nhiều hành vi khác nhau khiến failure report khó định vị.

### 6.6. Thông điệp assertion

~~~java
assertEquals(
        "Confirmed",
        actualStatus,
        "A valid booking should be confirmed"
);
~~~

Thông điệp nên giúp người đọc hiểu claim. Không đưa secret hoặc dữ liệu cá nhân vào message vì report có thể được lưu hoặc chia sẻ.

### 6.7. Đừng nhầm Java assert với JUnit assertions

Java có keyword assert, nhưng việc kiểm tra bằng keyword này phụ thuộc cờ bật assertions của JVM, thường là -ea. Nếu không bật, biểu thức assertion có thể không được thực thi.

JUnit assertions như assertEquals và assertTrue là lời gọi API của JUnit và được thực hiện khi test chạy. Trong dự án JUnit, dùng API assertion của framework để có report nhất quán.

## 7. Setup và teardown theo vòng đời test

### 7.1. Vì sao cần lifecycle?

Một test có thể cần khởi tạo object hoặc fixture, chuẩn bị test data, mở kết nối hoặc tài nguyên, cố định clock hoặc random seed, dọn dữ liệu sau test và đóng file/socket/client. Nếu setup và cleanup không được tổ chức, test dễ phụ thuộc vào trạng thái còn sót lại từ lần chạy trước.

### 7.2. @BeforeEach và @AfterEach

Ví dụ:

~~~java
package com.example.booking;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class BookingTimeValidatorTest {

    private BookingTimeValidator validator;

    @BeforeEach
    void setUp() {
        validator = new BookingTimeValidator();
    }

    @AfterEach
    void tearDown() {
        validator = null;
    }

    @Test
    void acceptsAnIncreasingRange() {
        var start = java.time.Instant.parse("2026-05-10T09:00:00Z");
        var end = java.time.Instant.parse("2026-05-10T10:00:00Z");

        boolean actual = validator.isValid(start, end);

        assertTrue(actual);
    }
}
~~~

@BeforeEach chạy trước mỗi test method. @AfterEach chạy sau mỗi test method trong lifecycle thông thường, kể cả khi assertion thất bại.

Ví dụ trên chỉ minh họa vòng đời cho một object nhẹ. Không cần tạo teardown chỉ để đặt một field về null nếu việc đó không mang giá trị thực tế. Với file, database, container hoặc client, teardown phải giải phóng tài nguyên đúng cách.

### 7.3. @BeforeAll và @AfterAll

@BeforeAll chạy một lần trước các test trong class; @AfterAll chạy sau cùng. Với lifecycle mặc định PER_METHOD, các method này thường phải static. Có thể dùng @TestInstance(TestInstance.Lifecycle.PER_CLASS) để dùng method instance, nhưng cần hiểu rõ việc chia sẻ instance và state giữa test.

Không đặt mutable state dùng chung trong BeforeAll nếu các test có thể làm thay đổi nó và ảnh hưởng lẫn nhau.

### 7.4. Dọn tài nguyên ngay cả khi test Fail

Nếu test mở tài nguyên, dùng cấu trúc đảm bảo đóng:

~~~java
try (var stream = java.nio.file.Files.newInputStream(path)) {
    // Read test data.
}
~~~

Với resource do test quản lý, teardown nên idempotent: gọi nhiều lần không gây hỏng trạng thái. Dọn dữ liệu theo ID của test/run, không xóa theo điều kiện rộng có thể ảnh hưởng test khác.

### 7.5. @TempDir

JUnit Jupiter hỗ trợ thư mục tạm cho test:

~~~java
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportFileTest {

    @TempDir
    Path tempDir;

    @Test
    void writesOutputIntoTemporaryDirectory() {
        Path output = tempDir.resolve("result.txt");
        // Call the exporter and assert the file content.
    }
}
~~~

JUnit quản lý vòng đời thư mục tạm. Đây là lựa chọn tốt hơn khi test cần file tạm, thay vì ghi vào một thư mục dùng chung trong repository.

## 8. Test discovery — JUnit tìm test như thế nào?

### 8.1. Test phải được đặt trong test source set

Với Maven, source test mặc định nằm trong src/test/java. Với Gradle Java plugin, test source mặc định cũng nằm trong src/test/java.

Một file đặt nhầm trong src/main/java có thể được biên dịch như mã sản phẩm và không được chạy như test theo cấu hình mặc định.

### 8.2. Annotation và engine

JUnit Jupiter nhận diện test method thông qua @Test và các annotation liên quan. Dependency JUnit Jupiter cần có trên test classpath để compile và chạy test.

Nếu chỉ có API mà thiếu engine hoặc cấu hình Platform phù hợp, IDE hoặc build tool có thể không thực thi test như mong muốn.

### 8.3. Tên class và quy tắc discovery của Maven

Maven Surefire có các quy ước include mặc định phổ biến như:

- Test*.java
- *Test.java
- *Tests.java
- *TestCase.java

Vì vậy tên BookingTimeValidatorTest.java phù hợp. Nếu đặt tên khác, cần kiểm tra cấu hình include/exclude của plugin.

Tên class đúng chưa đủ: test vẫn cần annotation, engine và cấu hình build phù hợp.

### 8.4. Visibility của JUnit Jupiter

JUnit Jupiter cho phép test class và test method có package-private visibility. Không cần khai báo public cho mọi class/method như một số hướng dẫn JUnit cũ.

Tuy vậy, constructor, nested test, parameterized test và extension có các quy tắc riêng; khi test không được phát hiện, kiểm tra tài liệu phiên bản đang dùng và report discovery.

### 8.5. Test bị bỏ qua hoặc không được phát hiện

Các nguyên nhân thường gặp:

- File ở sai source directory.
- Tên class không khớp include pattern.
- Thiếu @Test hoặc import sai.
- Dùng annotation JUnit 4 nhưng chỉ cấu hình Jupiter.
- Thiếu JUnit engine.
- Test bị disable hoặc condition không thỏa.
- Build profile loại test khỏi execution.
- IDE dùng classpath khác build tool.

Luôn xem số lượng test được tìm thấy và số test bị skipped. Một build xanh nhưng chạy zero test không chứng minh chất lượng.

## 9. Đọc failure output

### 9.1. Assertion failure

Giả sử test mong đợi khoảng kết thúc sau start là hợp lệ nhưng actual trả false. JUnit có thể báo:

~~~text
org.opentest4j.AssertionFailedError:
A range ending later should be valid ==> expected: <true> but was: <false>
    at com.example.booking.BookingTimeValidatorTest
       .returnsTrueWhenEndIsAfterStart(BookingTimeValidatorTest.java:24)
~~~

Cần đọc tên test method, expected, actual, message và dòng source gây failure. Đây là bằng chứng assertion không đạt expected. Tiếp theo kiểm tra test basis, input, implementation và actual.

### 9.2. Error trong quá trình thực thi

Một test có thể Error do exception không được xử lý, ví dụ NullPointerException khi setup hoặc gọi method. Đây khác với assertion failure: test chưa hoàn tất được các kiểm tra dự kiến.

Cần đọc stack trace từ điểm phát sinh và lần ngược tới dòng code liên quan. Không sửa assertion để che một exception ngoài dự kiến.

### 9.3. Failure không đồng nghĩa luôn là product defect

Test có thể Fail vì expected sai hoặc lỗi thời, test data không đúng, setup thất bại, test dùng nhầm timezone, dependency test không khả dụng hoặc sản phẩm vi phạm requirement.

Phải phân loại nguyên nhân bằng evidence. JUnit chỉ báo test execution result; nó không tự xác định ownership của defect.

### 9.4. Báo cáo Maven và Gradle

Maven Surefire thường ghi report trong target/surefire-reports. Gradle thường tạo report HTML trong build/reports/tests/test và kết quả XML theo cấu hình.

Khi CI Fail, lưu report, log, build ID và test data cần thiết. Không chỉ chụp dòng tổng kết vì chi tiết failure thường nằm trong report riêng.

### 9.5. Đọc số liệu tổng kết

Ví dụ summary:

~~~text
Tests run: 5, Failures: 1, Errors: 0, Skipped: 0
~~~

- Tests run: số test được thực thi.
- Failures: test có assertion không đạt.
- Errors: test gặp lỗi thực thi ngoài assertion thông thường.
- Skipped: test bị bỏ qua theo annotation hoặc condition.

Ý nghĩa chi tiết có thể khác đôi chút giữa runner/report provider; hãy đọc report gốc khi cần phân loại.

## 10. Đặt tên test để người đọc hiểu hành vi

### 10.1. Tên test nên mô tả điều kiện và kết quả

Tên như test1, checkBooking hoặc shouldWork không cho biết test đang bảo vệ quy tắc nào.

Tên tốt hơn:

- returnsTrueWhenEndIsAfterStart
- returnsFalseWhenStartEqualsEnd
- returnsFalseWhenStartIsNull
- rejectsRangeWhenEndIsBeforeStart

Tên giúp người review hiểu test mà chưa cần đọc toàn bộ body.

### 10.2. Một vài quy ước phổ biến

Có thể chọn một trong các dạng:

~~~text
methodName_condition_expectedResult
returnsFalseWhenEndEqualsStart
shouldRejectAnEmptyTimeRange
givenEqualEndpoints_whenValidated_thenReturnsFalse
~~~

Không trộn nhiều kiểu trong cùng suite nếu không có lý do. Điều quan trọng là nhất quán và dễ tìm.

### 10.3. @DisplayName

JUnit hỗ trợ tên hiển thị:

~~~java
@Test
@org.junit.jupiter.api.DisplayName(
        "Rejects a range when the end equals the start"
)
void returnsFalseWhenEndEqualsStart() {
    // Arrange, Act, Assert.
}
~~~

DisplayName có thể thân thiện với người đọc report, còn method name vẫn nên ổn định cho code review và tìm kiếm.

### 10.4. Tránh tên gắn với implementation

Tên test nên mô tả behavior, không mô tả private method hoặc thuật toán nội bộ nếu đó không phải contract. Khi refactor implementation nhưng giữ behavior, test name vẫn nên đúng.

## 11. Làm test deterministic và độc lập

### 11.1. Deterministic test là gì?

Một test deterministic tạo kết quả nhất quán khi input, test basis, build và điều kiện liên quan không đổi. Deterministic không có nghĩa hệ thống không bao giờ có lỗi ngắt quãng; nó có nghĩa bản thân phép thử có tín hiệu có thể giải thích và tái hiện trong phạm vi điều kiện đã kiểm soát.

### 11.2. Tránh phụ thuộc đồng hồ hiện tại

Không viết test dựa vào thời điểm chạy thực tế nếu không cần thiết:

~~~java
Instant start = Instant.now();
Instant end = Instant.now().plusSeconds(3600);
~~~

Thời gian có thể thay đổi giữa hai lần chạy, qua ranh giới ngày hoặc timezone. Với logic thời gian, dùng mốc cố định:

~~~java
Instant start = Instant.parse("2026-05-10T09:00:00Z");
Instant end = Instant.parse("2026-05-10T10:00:00Z");
~~~

Nếu production code phải đọc thời gian hiện tại, inject java.time.Clock để test có thể dùng Clock.fixed. Không mock toàn bộ thời gian nếu chỉ cần truyền một Clock cụ thể.

### 11.3. Kiểm soát randomness

Nếu test dùng random, ghi seed; dùng seed cố định trong regression; lưu input thực tế khi failure; không dùng dữ liệu random khiến expected không xác định; thu nhỏ case gây lỗi nếu property-based test hỗ trợ shrinking.

Random exploration có ích nhưng failure phải tái hiện được.

### 11.4. Tránh shared mutable state

Test độc lập cần tự thiết lập precondition và không sửa dữ liệu test khác. Tránh static mutable field dùng chung, cùng file output, cùng booking ID, cùng user account với state bị thay đổi, cleanup xóa dữ liệu theo phạm vi quá rộng và phụ thuộc test chạy trước.

Dùng ID riêng theo run/test và cleanup theo đúng resource đó.

### 11.5. Không dùng sleep cố định để chờ hệ thống

Thread.sleep(1000) không đảm bảo dependency đã hoàn tất. Nó có thể quá ngắn trên CI và quá dài khi hệ thống phản hồi nhanh.

Với integration test bất đồng bộ, chờ điều kiện nghiệp vụ có giới hạn, có timeout theo contract và lưu trạng thái cuối khi timeout. Unit test thuần như ví dụ validator không cần sleep hay polling.

### 11.6. Không phụ thuộc thứ tự chạy

Mỗi test phải chạy được độc lập. Thử chạy riêng, chạy cả class và chạy toàn suite. Nếu kết quả đổi theo thứ tự, điều tra setup/teardown, shared data, static state và resource dùng chung.

### 11.7. Cô lập dependency đúng cấp độ

Unit test có thể dùng fake hoặc stub cho dependency để tập trung vào logic. Integration test cần xác minh tương tác với dependency thật hoặc môi trường test phù hợp. Ghi rõ phần nào được thay thế để không suy rộng kết luận.

## 12. Mở rộng test với parameterized tests

### 12.1. Khi nhiều input kiểm tra cùng một quy tắc

Thay vì copy nhiều method gần giống nhau, JUnit hỗ trợ @ParameterizedTest với nguồn dữ liệu.

~~~java
import java.time.Instant;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class BookingTimeValidatorParameterizedTest {

    static Stream<org.junit.jupiter.params.provider.Arguments>
    invalidRanges() {
        Instant start = Instant.parse("2026-05-10T09:00:00Z");

        return Stream.of(
                org.junit.jupiter.params.provider.Arguments.of(
                        start, start
                ),
                org.junit.jupiter.params.provider.Arguments.of(
                        start,
                        Instant.parse("2026-05-10T08:00:00Z")
                ),
                org.junit.jupiter.params.provider.Arguments.of(
                        null,
                        Instant.parse("2026-05-10T10:00:00Z")
                )
        );
    }

    @ParameterizedTest
    @MethodSource("invalidRanges")
    void rejectsInvalidRanges(Instant start, Instant end) {
        BookingTimeValidator validator = new BookingTimeValidator();

        assertFalse(validator.isValid(start, end));
    }
}
~~~

Mỗi bộ argument tạo một invocation riêng của parameterized test. Khi một bộ dữ liệu Fail, report có thể chỉ ra invocation hoặc arguments tương ứng.

### 12.2. Khi nào nên dùng?

Dùng parameterized test khi nhiều input kiểm tra cùng một rule, expected có thể diễn đạt gọn, dữ liệu không che mất ý nghĩa scenario và mỗi invocation có setup/cleanup tương đương.

Nếu từng trường hợp có mục tiêu hoặc quy trình khác nhau, test method riêng thường dễ đọc hơn.

### 12.3. Dependency bổ sung

Parameterized test thuộc module JUnit Jupiter Params. Với Maven, cần thêm junit-jupiter-params hoặc dùng aggregate junit-jupiter dependency để có đủ API Jupiter theo cấu hình phù hợp. Ví dụ dependency aggregate được trình bày ở phần build.

## 13. Cấu hình Maven để chạy JUnit

### 13.1. Dependency và plugin

Ví dụ pom.xml tối thiểu:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>booking-validator</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Dependency có scope test nên JUnit không trở thành dependency runtime của ứng dụng. Surefire kết nối test execution trong Maven test phase với JUnit Platform.

### 13.2. Chạy toàn bộ test

Từ thư mục chứa pom.xml:

~~~shell
mvn test
~~~

Maven thực hiện các phase cần thiết trước test, biên dịch source và test source, sau đó gọi test runner theo cấu hình.

### 13.3. Chạy một test class

~~~shell
mvn -Dtest=BookingTimeValidatorTest test
~~~

Cách này hữu ích khi đang phát triển một test class hoặc điều tra failure cụ thể.

### 13.4. Xem report

Sau khi chạy, kiểm tra:

~~~text
target/surefire-reports/
~~~

Đọc report text/XML để xem test được chạy, failure, error, skipped và stack trace. CI có thể lưu report như artifact để nhóm xem lại sau.

### 13.5. Khi Maven báo không có test

Kiểm tra file nằm trong src/test/java; tên class khớp include pattern; method có @Test đúng package Jupiter; JUnit dependency có trên test classpath; Surefire version hỗ trợ JUnit Platform; không có profile hoặc plugin config loại test; build log ghi số test được phát hiện.

Không xem build thành công với zero test là bằng chứng kiểm thử Pass.

## 14. Cấu hình Gradle để chạy JUnit

### 14.1. Kotlin DSL

Ví dụ build.gradle.kts:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
~~~

useJUnitPlatform yêu cầu Gradle test task chạy thông qua JUnit Platform. Nếu thiếu cấu hình này trong một dự án cần JUnit 5, test discovery có thể không hoạt động như mong đợi.

### 14.2. Chạy test

Linux/macOS:

~~~shell
./gradlew test
~~~

Windows:

~~~shell
.\gradlew.bat test
~~~

Chạy một class:

~~~shell
./gradlew test --tests "com.example.booking.BookingTimeValidatorTest"
~~~

### 14.3. Report Gradle

Gradle thường tạo HTML report dưới:

~~~text
build/reports/tests/test/
~~~

Có thể mở report để xem tổng số test, thời gian, failure và stack trace. Đường dẫn cụ thể có thể thay đổi theo task hoặc cấu hình dự án.

### 14.4. Không trộn cấu hình Maven và Gradle tùy tiện

Một dự án có thể chọn một build tool làm nguồn chuẩn. Nếu repository dùng Gradle, không thêm pom.xml chỉ để chạy một test nhỏ. Theo convention hiện có của dự án và dùng wrapper đã được commit để giữ version build nhất quán.

## 15. Từ test cục bộ đến CI

### 15.1. Chạy test trước khi commit

Quy trình cơ bản:

1. Biên dịch production code.
2. Biên dịch test code.
3. Chạy test liên quan.
4. Chạy toàn bộ suite cần thiết.
5. Xem report và xử lý failure.
6. Commit cùng thay đổi có liên quan.

Chạy một test class giúp feedback nhanh; chạy suite giúp phát hiện ảnh hưởng chéo và regression.

### 15.2. CI phải chạy đúng test suite

Pipeline nên dùng JDK và build tool version đã pin; dùng Maven/Gradle wrapper khi repository cung cấp; chạy test task rõ ràng; trả exit code thất bại khi test bắt buộc Fail; lưu test report và artifact chẩn đoán; hiển thị số test được phát hiện, chạy, skipped và failed.

### 15.3. Phân biệt build success với test coverage

Build xanh chỉ có ý nghĩa nếu test thực sự được phát hiện và chạy. Nó không chứng minh mọi requirement đều đã được kiểm thử hoặc không còn defect.

Báo cáo cần giữ phạm vi: test class nào chạy, build nào, môi trường nào và assertion nào đã được thực thi.

### 15.4. Không bỏ qua failure bằng cách tắt test

Nếu test flaky, điều tra nguyên nhân và quản lý quarantine theo policy có owner/thời hạn. Không xóa assertion hoặc disable test để pipeline xanh mà không ghi nhận rủi ro.

## 16. Những lỗi phổ biến khi mới dùng JUnit

| Vấn đề | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Test không được phát hiện | Sai source directory hoặc tên class | Kiểm tra test discovery và include pattern |
| Annotation không được nhận | Import JUnit 4 thay vì Jupiter | Kiểm tra package import |
| No tests found | Thiếu engine hoặc Platform config | Kiểm tra dependency và runner |
| Test Pass nhưng không kiểm tra gì | Thiếu assertion | Xác định claim và expected |
| Test phụ thuộc test trước | Shared mutable state | Chạy riêng, đảo thứ tự, kiểm tra cleanup |
| Test lúc Pass lúc Fail | Timing, data, concurrency, environment | Lưu evidence từng attempt |
| Test chậm bất thường | Setup lặp hoặc external dependency | Đo thời gian từng phase |
| Assertion message khó hiểu | Expected/actual hoặc message không rõ | Viết assertion theo behavior |
| Failure bị che | Catch exception hoặc retry không lưu lịch sử | Xem runner config và report |
| Build xanh nhưng zero test | Discovery/filtering sai | Kiểm tra số test được chạy |

### 16.1. Import nhầm JUnit 4

JUnit Jupiter:

~~~java
import org.junit.jupiter.api.Test;
~~~

JUnit 4:

~~~java
import org.junit.Test;
~~~

Hai annotation có package khác nhau. Nếu dự án dùng Jupiter nhưng class import nhầm JUnit 4, test có thể không được Jupiter engine phát hiện.

### 16.2. Thiếu static import assertion

Có thể gọi đầy đủ Assertions.assertEquals, hoặc dùng static import:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
~~~

Nếu IDE không tìm thấy assertEquals, kiểm tra dependency và import trước khi thay đổi logic test.

### 16.3. Catch exception rồi tiếp tục

Không viết test kiểu:

~~~java
try {
    service.performAction();
} catch (Exception ignored) {
    // Test continues and may pass.
}
~~~

Nếu exception là expected, dùng assertThrows. Nếu không expected, để test runner ghi nhận Error để không che failure.

## 17. Bài thực hành: chuyển kiểm tra thủ công sang JUnit

### 17.1. Yêu cầu

Bạn nhận một lớp kiểm tra khoảng thời gian đặt phòng:

- start và end không được null.
- end phải sau start.
- Hai mốc bằng nhau là không hợp lệ.
- end trước start là không hợp lệ.

Nhiệm vụ:

1. Viết BookingTimeValidator với một method isValid.
2. Viết chương trình ManualCheck có main và tự so sánh expected/actual.
3. Biên dịch và chạy chương trình bằng javac/java.
4. Tạo BookingTimeValidatorTest dùng JUnit Jupiter.
5. Viết test cho khoảng hợp lệ, bằng nhau, đảo ngược, null start và null end.
6. Tổ chức mỗi test theo Arrange–Act–Assert.
7. Thêm setup/teardown nếu fixture cần quản lý; giải thích trường hợp nào không cần teardown.
8. Đặt tên test thể hiện điều kiện và kết quả.
9. Chạy riêng test class và toàn bộ suite bằng Maven hoặc Gradle.
10. Tạo một failure có chủ đích bằng cách đổi expected, đọc report rồi khôi phục expected đúng.
11. Giải thích vì sao một test chạy xanh không chứng minh toàn bộ module booking không có defect.
12. Kiểm tra test có phụ thuộc thời gian hiện tại, random, shared state hoặc thứ tự chạy không.

### 17.2. Khung test gợi ý

~~~java
@Test
void returnsFalseWhenEndEqualsStart() {
    // Arrange
    BookingTimeValidator validator = new BookingTimeValidator();
    Instant start = Instant.parse("2026-05-10T09:00:00Z");

    // Act
    boolean actual = validator.isValid(start, start);

    // Assert
    assertFalse(actual);
}
~~~

Tạo các method riêng cho những điều kiện có ý nghĩa khác nhau. Nếu nhiều bộ input cùng kiểm tra một rule và có cấu trúc giống nhau, cân nhắc parameterized test.

### 17.3. Tiêu chí tự đánh giá

Bài làm đạt khi manual check chạy được và thất bại với exit code khác 0 khi expected sai; JUnit test được runner phát hiện; mỗi test có assertion phản ánh một claim; failure report chỉ ra method và expected/actual; setup/teardown không để lại shared state; test dùng thời gian cố định và dữ liệu tái tạo được; build command và report được ghi lại; không có test bị bỏ qua ngoài chủ đích.

## 18. Mẫu hồ sơ cho dự án

### 18.1. Test case record

~~~text
Test ID:
Class / method:
Behavior / requirement:
Precondition:
Input:
Expected:
Actual:
Assertions:
Test data / fixture:
Environment:
Build / commit:
Result:
Evidence / report:
~~~

### 18.2. Test review checklist

- [ ] Test có tên mô tả behavior và condition.
- [ ] Test nằm trong test source set.
- [ ] JUnit annotation/import đúng phiên bản.
- [ ] Arrange–Act–Assert dễ phân biệt.
- [ ] Expected độc lập với actual.
- [ ] Assertion kiểm tra đúng claim.
- [ ] Setup tạo precondition cần thiết.
- [ ] Teardown giải phóng tài nguyên.
- [ ] Không phụ thuộc test order.
- [ ] Không dùng clock/random không kiểm soát.
- [ ] Không có sleep cố định để che timing.
- [ ] Test được build tool discovery.
- [ ] Failure report đủ thông tin.
- [ ] CI chạy test và lưu report.

### 18.3. Kết quả build record

~~~text
Build tool and version:
JDK version:
Command:
Commit / build:
Environment:
Tests discovered:
Tests executed:
Passed:
Failed:
Errors:
Skipped:
Report location:
Failure IDs:
Known limitations:
~~~

## 19. Ghi nhớ

Một phép kiểm chứng Java thủ công là điểm khởi đầu tốt: xác định input, expected, actual và báo khi kết quả sai. Khi số lượng test tăng, JUnit cung cấp cách khai báo test thống nhất, assertion có thông tin, lifecycle, discovery và report để nhóm duy trì bộ kiểm thử.

Hãy giữ các nguyên tắc:

1. **Bắt đầu từ hành vi:** viết một ví dụ nhỏ có expected rõ trước khi chọn framework.
2. **Chuyển sang JUnit có chủ đích:** dùng annotation, assertion và runner thay cho cơ chế tự quản lý.
3. **Tách Arrange–Act–Assert:** để precondition, hành động và kết luận dễ review.
4. **Quản lý lifecycle:** setup dữ liệu cần thiết và teardown tài nguyên an toàn.
5. **Hiểu test discovery:** kiểm tra class, source directory, dependency, engine và build configuration.
6. **Đọc failure output:** phân biệt assertion failure với error trong quá trình thực thi.
7. **Giữ test deterministic:** kiểm soát thời gian, random, dữ liệu, dependency và thứ tự chạy.
8. **Chạy qua build tool:** ghi command, số test được phát hiện, report và build tương ứng.

JUnit giúp tự động thực thi và báo cáo test, nhưng chất lượng kết luận vẫn phụ thuộc vào test basis, expected, dữ liệu và assertion do nhóm thiết kế. **Một test nhỏ, độc lập, có tên rõ và kết quả tái hiện được là nền tảng tốt để mở rộng thành một suite đáng tin cậy.**
