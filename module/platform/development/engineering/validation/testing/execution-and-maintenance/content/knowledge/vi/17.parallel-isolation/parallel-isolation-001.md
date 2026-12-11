# Phân biệt song song theo tiến trình, lớp và phương thức

Chạy test song song giúp rút ngắn thời gian feedback và tăng thông lượng CI/CD. Tuy nhiên, có ba tầng cần phân biệt: nhiều process/JVM độc lập, nhiều test class chạy đồng thời và nhiều test method chạy đồng thời trong cùng class. Mỗi tầng có phạm vi chia sẻ bộ nhớ, vòng đời và tài nguyên khác nhau.

## 1. Ba tầng song song

| Tầng | Đơn vị chạy đồng thời | Phạm vi bộ nhớ |
| --- | --- | --- |
| Process-level | Nhiều process/JVM | Mỗi process có heap, static field và thread riêng |
| Class-level | Nhiều test class trong cùng runtime | Cùng JVM; static state và tài nguyên ngoài có thể dùng chung |
| Method-level | Nhiều test method, có thể trong cùng class | Có thể chia sẻ static state, resource class-scoped và test instance |

Process-level tạo ranh giới bộ nhớ mạnh hơn. Class-level và method-level thường dùng nhiều thread trong cùng JVM. Dù chạy nhiều process, chúng vẫn có thể cùng ghi database, file, port, queue hoặc service bên ngoài.

## 2. Process-level parallelism

Trong Java test, build tool thường tạo nhiều JVM fork. Mỗi JVM có heap, garbage collector, static field, classloader và thread riêng. Một process bị crash thường không làm mất trực tiếp heap của process khác.

Maven Surefire dùng forkCount để giới hạn số JVM fork. Gradle dùng maxParallelForks để giới hạn worker process. CI có thể chia suite thành nhiều job hoặc shard trên runner riêng.

Ưu điểm là cô lập static state và giới hạn tác động của crash. Giới hạn là mỗi process tiêu thụ thêm RAM/CPU; database, file, port, queue và service bên ngoài vẫn có thể xung đột. Test data cố định và report path dùng chung cũng có thể bị ghi đè.

## 3. Maven và Gradle

Ví dụ Maven Surefire:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
~~~

Ví dụ Gradle:

~~~kotlin
tasks.test {
    maxParallelForks = 2
}
~~~

forkCount và maxParallelForks điều khiển process-level parallelism, không phải số method chạy đồng thời bên trong JVM. JUnit Platform có thể tiếp tục điều khiển concurrency nội bộ nếu được bật.

## 4. Class-level parallelism

Class-level parallelism chạy nhiều test class cùng lúc trong một JVM. Các class có thể dùng chung static field, singleton, Spring application context, cache, database/schema, queue, file, port, browser grid và system properties.

Tầng này phù hợp khi class độc lập về dữ liệu/tài nguyên và setup không thay đổi trạng thái toàn cục. Cần thận trọng nếu nhiều class dùng chung test account, record ID cố định, cùng reset database hoặc bind một port cố định. Khi bật class-level parallelism, không giả định BeforeAll của mọi class chạy tuần tự.

## 5. Method-level parallelism

Method-level parallelism chạy nhiều test method đồng thời. JUnit Jupiter mặc định thường dùng PER_METHOD, tạo instance riêng cho mỗi method. Tuy vậy, static field, singleton và external resource vẫn có thể được chia sẻ. Với PER_CLASS, các method dùng chung một instance và field mutable có thể bị truy cập đồng thời.

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class ShoppingCartTest {
    private final List<String> items = new ArrayList<>();

    @Test
    void addsBook() {
        items.add("book");
        assertEquals(1, items.size());
    }
}
~~~

Tạo fixture cục bộ hoặc instance riêng cho mỗi method nếu state không cần chia sẻ. Chỉ dùng synchronization khi việc chia sẻ thật sự thuộc yêu cầu.

## 6. Cấu hình JUnit 5

JUnit Jupiter parallel execution cần được bật tường minh. Ví dụ junit-platform.properties:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

Cấu hình trên thiên về class-level concurrency. Để chạy method đồng thời, có thể đặt mode.default thành concurrent hoặc dùng Execution annotation phù hợp. Không giả định parallelism bằng bốn sẽ giới hạn tổng operation nếu build tool còn tạo nhiều fork/JVM.

## 7. Annotation điều khiển

Execution(CONCURRENT) cho phép node chạy đồng thời khi parallel execution đã bật. Execution(SAME_THREAD) giữ node trên cùng thread với node cha trong execution context của JUnit. Isolated tách một class khỏi các test khác trong cùng JUnit execution context. ResourceLock khóa một resource logic giữa các test trong cùng engine.

Các cơ chế này không phải distributed lock và không bảo vệ resource giữa nhiều JVM hoặc CI runner.

## 8. Test instance lifecycle

| Cơ chế | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| PER_METHOD | Instance mới cho mỗi method | Không cô lập static/external state |
| PER_CLASS | Một instance cho cả class | Field mutable có thể được nhiều method truy cập đồng thời |
| SAME_THREAD | Cùng thread theo node hierarchy | Không bảo vệ process khác |
| CONCURRENT | Cho phép node chạy đồng thời | Cần thread-safe state |

## 9. Cô lập dữ liệu và tài nguyên

- Database/schema riêng cho mỗi process hoặc worker.
- Tenant/namespace riêng theo run ID và worker ID.
- ID duy nhất cho mỗi test invocation.
- Fixture riêng, cleanup theo ownership.
- Browser session, profile và download directory riêng.
- Port động thay vì port cố định.
- Queue/topic hoặc test account riêng khi cần.

Transaction rollback chỉ cô lập dữ liệu nếu mọi thao tác thực sự nằm trong transaction đó. Không để teardown của một test xóa tài nguyên mà test khác vẫn đang sử dụng.

## 10. Chọn tầng theo loại test

| Loại test | Tầng phù hợp | Điều kiện |
| --- | --- | --- |
| Unit test thuần | Class hoặc method | Fixture độc lập |
| Database integration | Process/worker hoặc class | DB/schema được cô lập |
| Browser UI | Process/worker | Browser session riêng |
| Migration test | Process/schema riêng, tuần tự trong schema | Không có worker khác đổi schema |
| Test thay đổi system property | Process hoặc isolated class | Có cơ chế khóa/cô lập |
| End-to-end | Shard/process | Account và dữ liệu riêng |

## 11. Tính concurrency tổng thể

Concurrency có thể nhân lên giữa CI jobs, build forks và JUnit workers. Ví dụ ba CI jobs, mỗi job hai JVM fork và mỗi JVM có parallelism bốn tạo ra mức tải lý thuyết tối đa khoảng 24 test workers. Đây là ước lượng, không phải cam kết scheduler luôn chạy đủ số đó.

Cần theo dõi CPU, RAM, GC, database connection, lock wait, browser Grid queue, timeout, retry và flaky rate. Tăng worker có thể làm suite nhanh hơn nhưng cũng làm database hoặc service phụ thuộc quá tải.

## 12. Chiến lược bật parallel an toàn

1. Chạy tuần tự và xác nhận suite ổn định.
2. Bật process-level với số fork nhỏ.
3. Cô lập dữ liệu và artifact theo worker.
4. Bật class-level cho các class không chia sẻ state.
5. Chỉ bật method-level khi fixture và resource an toàn.
6. Đo thời gian, tài nguyên và failure rate.
7. Tăng dần concurrency và giữ baseline để so sánh.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Pass tuần tự, fail song song | Shared state hoặc race | Cô lập fixture, kiểm tra thread safety |
| Hai fork ghi đè file | Output path cố định | Thêm worker ID vào artifact path |
| Port đã được sử dụng | Nhiều process bind cùng port | Dùng port động |
| Database duplicate key | ID cố định giữa worker | Namespace theo run/worker/test |
| Browser thao tác nhầm tab | WebDriver dùng chung | Session riêng cho mỗi test/worker |
| Pool cạn | Tổng connection vượt capacity | Tính tổng concurrency và giới hạn pool |
| Migration xung đột | Nhiều worker đổi cùng schema | Schema riêng hoặc migration tuần tự |

## 14. Checklist

- [ ] Đã xác định tầng song song: process, class hay method.
- [ ] Đã tính tổng concurrency qua CI jobs, forks và JUnit workers.
- [ ] Test chạy tuần tự ổn định.
- [ ] Không có dependency ngầm vào thứ tự test.
- [ ] Static state, singleton và test instance đã được đánh giá thread safety.
- [ ] Browser, database, file, port, queue và account được cô lập.
- [ ] Setup/teardown có ownership và cleanup rõ ràng.
- [ ] PER_CLASS không chia sẻ mutable state không an toàn.
- [ ] Process worker có namespace dữ liệu và artifact riêng.
- [ ] Pool, database và Grid đủ capacity cho tổng tải.
- [ ] Report lưu process/fork/worker/shard ID và test attempt.
- [ ] Đã đo duration, resource usage, timeout và flaky rate sau khi bật parallel.

Process-level, class-level và method-level parallelism là ba cơ chế khác nhau và có thể được kết hợp. Process tạo ranh giới heap/JVM; class concurrency chia sẻ runtime giữa các class; method concurrency có thể làm nhiều test trong cùng class truy cập state đồng thời. Khi chọn đúng tầng, cô lập dữ liệu và resource, quản lý setup/teardown, tính tổng tải và đo cả tốc độ lẫn độ ổn định, nhóm có thể rút ngắn thời gian test mà vẫn giữ kết quả có thể tái lập và truy vết trong CI/CD.
