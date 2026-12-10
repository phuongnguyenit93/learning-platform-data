# Đánh giá chi phí mapping, allocation và số lớp trung gian bằng số liệu thực tế

Clean Architecture tạo ra các boundary rõ ràng giữa domain, use case và adapter. Khi dữ liệu đi qua những boundary này, hệ thống có thể phải chuyển đổi DTO, tạo object trung gian hoặc gọi thêm các lớp ánh xạ. Những thao tác đó có chi phí CPU và bộ nhớ, nhưng bản thân số lượng lớp hoặc câu lệnh `new` chưa cho biết ứng dụng chậm đến mức nào. Cần đo trên workload đại diện, xác định phần chi phí thực sự nằm trên đường chạy nóng, rồi mới quyết định có nên thay đổi cách ánh xạ hay không.

Mục tiêu là giữ các chính sách nghiệp vụ độc lập với giao diện, cơ sở dữ liệu và framework, đồng thời tránh tạo công việc không cần thiết. `SERVICE_NAME` xác định phạm vi bài học là Clean Architecture; trong phạm vi đó, việc đo hiệu năng giúp lựa chọn cách triển khai boundary có căn cứ thay vì loại bỏ boundary theo cảm tính.

## 1. Hiểu các loại chi phí

Khi một đối tượng đi từ persistence adapter qua use case rồi tới presenter, có thể phát sinh nhiều loại chi phí:

| Thành phần | Chi phí cần quan sát | Câu hỏi cần trả lời |
| --- | --- | --- |
| Mapping | CPU để đọc, kiểm tra và chuyển trường | Có chuyển đổi nào lặp lại hoặc không cần thiết không? |
| Allocation | Số byte và số object được cấp phát | Object trung gian có thực sự được cấp phát sau tối ưu của JVM không? |
| Sao chép dữ liệu | Copy collection, object lồng nhau hoặc chuỗi | Có đang sao chép cả đồ thị object trong khi chỉ cần vài trường? |
| Lớp trung gian | Lời gọi hàm, dispatch và xử lý phụ | Lớp đó có thêm chính sách, kiểm soát hoặc khả năng thay thế có giá trị không? |
| Garbage collection | Tần suất và thời gian thu gom | Allocation tăng có gây áp lực lên GC hoặc độ trễ không? |

Phân biệt **số lớp trong mã nguồn** với **chi phí trên mỗi request**. Một interface hoặc adapter được tạo một lần khi khởi động thường không tạo object mới cho mỗi request. Ngược lại, mapper tạo một danh sách lớn hoặc sao chép một đồ thị object có thể gây allocation đáng kể. JIT của JVM còn có thể inline lời gọi và loại bỏ một số object không thoát khỏi phạm vi sử dụng (escape analysis, scalar replacement). Vì vậy, đếm `new` bằng mắt không thay thế được phép đo allocation thực tế.

## 2. Đo trên workload đại diện

Trước khi đo, xác định thao tác cần cải thiện và thu thập đường cơ sở. Với một API, các chỉ số hữu ích thường gồm:

- Thông lượng (request/giây) và độ trễ p50, p95, p99.
- CPU trên mỗi thao tác hoặc tỷ lệ CPU của tiến trình.
- Allocation (byte/request hoặc byte/operation), số lần GC và thời gian pause.
- Kích thước payload, số phần tử trong collection và mức đồng thời.

Đo với dữ liệu có kích thước và phân bố gần với production. Tách các tình huống như payload nhỏ/lớn, collection ít/nhiều phần tử, cache nóng/lạnh và mức đồng thời khác nhau khi chúng ảnh hưởng đáng kể tới đường chạy. Ghi lại phiên bản runtime, cấu hình máy, dữ liệu đầu vào và cấu hình benchmark để có thể lặp lại kết quả.

Đo end-to-end trước để biết người dùng có gặp vấn đề hay không. Nếu thời gian chủ yếu nằm ở truy vấn cơ sở dữ liệu hoặc gọi dịch vụ ngoài, tiết kiệm vài microsecond mapping có thể không tạo ra thay đổi đáng kể. Khi cần tìm nguyên nhân, dùng profiler để xác định method tiêu tốn CPU và nơi cấp phát object; Java Flight Recorder (JFR) hoặc allocation profiler có thể giúp tìm các kiểu object được tạo nhiều.

## 3. So sánh hai cách mapping có cùng kết quả

Ví dụ dưới đây mô phỏng một luồng chuyển dữ liệu từ bản ghi lưu trữ sang domain model, output model và response DTO. Cách thứ hai tạo response trực tiếp để làm mốc so sánh chi phí thuần của các bước chuyển trường:

```java
import java.math.BigDecimal;

record OrderRow(long id, String status, BigDecimal total) {}
record Order(long id, String status, BigDecimal total) {}
record OrderOutput(long id, String status, BigDecimal total) {}
record OrderResponse(long id, String status, BigDecimal total) {}

final class OrderMappings {
    static OrderResponse throughBoundaries(OrderRow row) {
        Order order = new Order(row.id(), row.status(), row.total());
        OrderOutput output = new OrderOutput(
            order.id(), order.status(), order.total()
        );
        return new OrderResponse(
            output.id(), output.status(), output.total()
        );
    }

    static OrderResponse directProjection(OrderRow row) {
        return new OrderResponse(row.id(), row.status(), row.total());
    }
}
```

Đây là ví dụ đo lường, không phải kết luận rằng ứng dụng nên bỏ qua domain hoặc use case. `directProjection` chỉ có thể được xem là tương đương nếu các bước bị gộp thực sự chỉ sao chép trường và không thực hiện chuyển đổi giá trị, kiểm tra bất biến hay chính sách nghiệp vụ. Trong ứng dụng thực, các trách nhiệm đó vẫn phải nằm ở lớp sở hữu chúng.

Có thể dùng JMH để so sánh hai cách triển khai trong cùng môi trường JVM:

```java
import java.math.BigDecimal;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class MappingBenchmark {
    private OrderRow row;

    @Setup
    public void setup() {
        row = new OrderRow(42L, "PAID", new BigDecimal("125.50"));
    }

    @Benchmark
    public OrderResponse throughBoundaries() {
        return OrderMappings.throughBoundaries(row);
    }

    @Benchmark
    public OrderResponse directProjection() {
        return OrderMappings.directProjection(row);
    }
}
```

Chạy benchmark đã đóng gói bằng JMH và bật GC profiler:

```bash
java -jar target/benchmarks.jar MappingBenchmark -prof gc
```

Đọc cả thời gian trung bình và `gc.alloc.rate.norm` (byte cấp phát trên mỗi operation). Không chỉ nhìn một con số thời gian: nếu hai cách có thời gian tương tự và allocation gần như bằng nhau, JVM có thể đã tối ưu object trung gian. Nếu cách nhiều bước cấp phát nhiều hơn nhưng không ảnh hưởng latency hoặc GC trong workload thực, lợi ích của việc gộp bước có thể không đáng với phần phức tạp tăng thêm.

JMH cần warmup, nhiều iteration và nhiều fork để giảm ảnh hưởng của khởi động JVM, JIT và nhiễu môi trường. Benchmark phải trả về kết quả hoặc tiêu thụ kết quả qua `Blackhole` để tránh dead-code elimination. Không dùng một vòng lặp `System.nanoTime()` tự viết làm bằng chứng duy nhất cho một tối ưu nhỏ.

## 4. Kiểm thử tính tương đương trước khi tối ưu

Đo hiệu năng không chứng minh hai cách mapping giữ nguyên ý nghĩa nghiệp vụ. Hãy kiểm thử kết quả và các trường hợp biên trước khi thay đổi implementation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;

class OrderMappingsTest {
    @Test
    void both_mappings_produce_the_same_response() {
        var row = new OrderRow(42L, "PAID", new BigDecimal("125.50"));

        assertEquals(
            OrderMappings.throughBoundaries(row),
            OrderMappings.directProjection(row)
        );
    }
}
```

Trong bài toán thật, bổ sung dữ liệu null hoặc thiếu trường nếu hợp đồng cho phép, giá trị biên, enum không nhận diện được, collection rỗng và quy tắc làm tròn hoặc chuyển đổi tiền tệ. Kiểm tra cả việc response không để lộ trường nội bộ. Nếu một bước mapping thực hiện chuẩn hóa hay áp dụng chính sách, test phải xác nhận hành vi đó vẫn được giữ.

Sau thay đổi, chạy lại cùng benchmark với cùng dữ liệu và cấu hình. So sánh nhiều lần chạy, ghi lại chênh lệch cùng độ biến thiên; tránh đặt ngưỡng CI quá sát mức nhiễu của máy chạy. Kiểm thử hiệu năng ở mức tích hợp nên dùng môi trường ổn định và theo dõi xu hướng theo thời gian.

## 5. Quyết định có nên giảm mapping hoặc lớp trung gian

Chỉ tối ưu khi số liệu cho thấy chi phí nằm trên đường chạy quan trọng và mức cải thiện có ý nghĩa với mục tiêu của hệ thống. Một số hướng thường đáng thử:

- Chỉ ánh xạ các trường use case hoặc response thực sự cần; tránh tải và copy cả đồ thị object lớn.
- Tránh chuyển đổi lặp lại cùng một giá trị qua nhiều DTO khi các bước đó không tạo thêm ý nghĩa.
- Dùng projection hoặc truy vấn chỉ lấy các cột cần thiết nếu việc tải entity đầy đủ là nguồn chi phí đã được xác nhận.
- Tránh tạo collection trung gian hoặc deep copy không cần thiết trong vòng lặp xử lý nhiều phần tử.
- Cân nhắc mapper sinh mã hoặc mapping tường minh nếu profiler chỉ ra mapper phản chiếu đang chiếm chi phí đáng kể.
- Giữ interface và adapter khi chúng bảo vệ dependency direction, cho phép thay thế hạ tầng hoặc giúp kiểm thử; số lượng lớp tự nó không phải chỉ số hiệu năng.

Không gộp các lớp chỉ để giảm số dòng hoặc số lần gọi hàm. Nếu một lớp giữ quy tắc nghiệp vụ, kiểm soát quyền truy cập, chuyển đổi ngữ nghĩa hoặc cô lập framework, chi phí của nó có thể là cần thiết. Nếu lớp chỉ chuyển tiếp dữ liệu mà không có trách nhiệm rõ ràng, hãy xem xét loại bỏ sau khi kiểm tra caller và test.

## 6. Checklist đánh giá

Trước khi chấp nhận một tối ưu mapping, xác nhận:

1. Đã đo baseline bằng workload và payload đại diện.
2. Đã xác định chi phí CPU, allocation hoặc GC bằng profiler hay benchmark phù hợp.
3. Hai implementation được so sánh tạo ra cùng kết quả và giữ nguyên quy tắc nghiệp vụ.
4. Đã đo lại sau thay đổi trong cùng điều kiện và xem xét độ biến thiên.
5. Dependency Rule, boundary và khả năng kiểm thử vẫn được bảo toàn.
6. Mức cải thiện quan sát được có tác động tới latency, throughput hoặc tài nguyên của hệ thống.

Đánh giá mapping trong Clean Architecture là một quyết định dựa trên bằng chứng. Đo chi phí thực tế giúp phân biệt abstraction có giá trị với công việc dư thừa, đồng thời giữ được các boundary cần thiết để hệ thống dễ thay đổi và kiểm thử.
