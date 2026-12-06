# Kết hợp nhiều registry và nhận diện vai trò của global registry

Một ứng dụng có thể cần xuất cùng những phép đo tới Prometheus để vận hành nội bộ và một backend khác để phục vụ tổ chức. Micrometer hỗ trợ tình huống này bằng cách cho một lớp instrumentation làm việc với nhiều registry. Tuy nhiên, ứng dụng cũng có thể đồng thời gặp `MeterRegistry` được Spring inject, một `CompositeMeterRegistry` và `Metrics.globalRegistry`, khiến người viết mã khó biết sự kiện đang đi về đâu.

Trong Spring Boot Actuator, cần phân biệt rõ registry được container quản lý, registry làm nhiệm vụ phân phối tới các registry con và registry toàn cục dạng static. Ba khái niệm này có thể liên kết với nhau, nhưng không phải cùng một đối tượng hoặc cùng một trách nhiệm trong mọi ứng dụng.

## 1. MeterRegistry là nơi đăng ký và quản lý meter

`MeterRegistry` là điểm làm việc với các meter như `Counter`, `Timer`, `Gauge` và `DistributionSummary`. Registry quyết định cách những meter này được triển khai, đặt tên và xuất sang hệ thống đích.

Ví dụ:

```java
Counter accepted = registry.counter(
        "orders.accepted",
        "channel", "web");

accepted.increment();
```

Mã nghiệp vụ không cần biết backend cuối cùng dùng Prometheus, OTLP hay một dịch vụ khác để thực hiện thao tác tăng counter. Nhưng registry được truyền vào quyết định dữ liệu có thực sự đi tới những backend nào.

Các registry có vai trò khác nhau:

| Loại | Vai trò |
|---|---|
| Registry cho backend cụ thể | Chuyển mô hình Micrometer thành dữ liệu cho một hệ thống đích. |
| `SimpleMeterRegistry` | Giữ phép đo trong bộ nhớ, hữu ích cho phát triển hoặc kiểm thử; không tự là một đường xuất tới backend ngoài. |
| `CompositeMeterRegistry` | Phối hợp các registry con để cùng nhận thao tác ghi meter. |
| `Metrics.globalRegistry` | Một composite registry static được Micrometer cung cấp cho những lời gọi qua lớp `Metrics`. |

Có một đối tượng registry không đồng nghĩa dữ liệu đã được lưu ở bên ngoài. Registry có thể chỉ ở trong bộ nhớ, không có registry con hoặc có exporter đang lỗi.

## 2. CompositeMeterRegistry: một điểm ghi, nhiều đích

Một composite có thể được hình dung như sau:

```text
Mã ứng dụng
    |
    v
CompositeMeterRegistry
    |
    +--> Prometheus registry --> endpoint scrape --> Prometheus
    |
    +--> Registry push -------> receiver ---------> backend khác
```

Ứng dụng đăng ký meter và ghi sự kiện ở composite. Composite liên kết thao tác tương ứng tới các meter trong những registry con.

### 2.1. Composite không phải backend lưu trữ hợp nhất

Composite không tự trở thành một kho dữ liệu lịch sử. Nó cũng không nhận số liệu từ hai backend rồi cộng thành một metric mới. Vai trò chính là phối hợp thao tác đăng ký và ghi nhận ở các registry con.

Ví dụ, một sự kiện đơn hàng được ghi một lần qua composite có thể làm counter tương ứng ở registry A và B cùng tăng. Điều này biểu thị **hai bản xuất của cùng phép đo**, không phải hai đơn hàng khác nhau.

Nếu sau đó đưa cả hai bản xuất vào cùng một nơi rồi cộng chúng, bạn có thể đếm trùng. Vấn đề nằm ở thiết kế hội tụ dữ liệu, không phải ở việc composite cần nhân đôi sự kiện nghiệp vụ.

### 2.2. Cùng sự kiện không có nghĩa cùng biểu diễn

Registry con có thể khác nhau về:

- Naming convention và hậu tố tên metric.
- Đơn vị cơ sở khi xuất.
- Label hoặc tag được chuẩn hóa.
- Cách lọc hoặc ánh xạ meter.
- Histogram, percentile và max được hỗ trợ.
- Cumulative, delta hoặc step aggregation.
- Lịch scrape hay lịch publish.

Vì vậy, cùng một timer ghi qua composite không bảo đảm response của hai backend giống nhau từng ký tự hoặc có cùng ngữ nghĩa thời gian. Khi đối chiếu, phải so sánh cùng tập quan sát và đơn vị, đồng thời hiểu registry ở từng nhánh.

## 3. Ví dụ độc lập với Spring để thấy cơ chế fan-out

Ví dụ sau dùng hai `SimpleMeterRegistry` để quan sát cơ chế, không thực hiện xuất dữ liệu qua mạng:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class CompositeExample {

    public static void main(String[] args) {
        CompositeMeterRegistry composite = new CompositeMeterRegistry();
        SimpleMeterRegistry first = new SimpleMeterRegistry();
        SimpleMeterRegistry second = new SimpleMeterRegistry();

        try {
            composite.add(first);
            composite.add(second);

            Counter accepted = composite.counter(
                    "orders.accepted",
                    "channel", "web");

            accepted.increment();
            accepted.increment(2);

            System.out.println(first.get("orders.accepted")
                    .tag("channel", "web")
                    .counter()
                    .count());

            System.out.println(second.get("orders.accepted")
                    .tag("channel", "web")
                    .counter()
                    .count());
        } finally {
            composite.close();
        }
    }
}
```

Hai registry con đều nhận tổng mức tăng là 3. Không cần gọi `increment()` thêm một lần cho từng backend.

Ví dụ tạo và sở hữu toàn bộ registry bên trong chương trình nên có trách nhiệm đóng chúng khi kết thúc. Trong ứng dụng Spring, không sao chép cách tự đóng registry được container inject vào một service nghiệp vụ; vòng đời của chúng thuộc hạ tầng ứng dụng.

### Đọc từ composite không phải cộng các bản sao

Không dùng giá trị đọc từ composite với kỳ vọng đó là tổng của cùng meter ở mọi registry con. Các phương thức đọc của composite meter không có ý nghĩa “cộng hai backend”, và có thể dựa vào một registry con đại diện tùy triển khai.

Muốn chẩn đoán một nhánh, đọc đúng registry con hoặc dữ liệu nhánh đó thực sự xuất. Không cộng count của hai registry chỉ để kiểm tra một sự kiện đã được ghi bao nhiêu lần về mặt nghiệp vụ.

## 4. Composite rỗng và việc thêm registry muộn

Một composite có thể tồn tại trước khi có registry con. Meter được đăng ký trên composite không có nghĩa đã có nơi nhận dữ liệu.

Xét trình tự:

```text
1. Tạo composite chưa có registry con.
2. Đăng ký counter orders.accepted.
3. Tăng counter một lần.
4. Thêm registry A.
5. Tăng counter một lần nữa.
```

Thao tác tăng ở bước 3 không được giữ như lịch sử để tự phát lại cho A sau này. Sau bước 5, A nhận phần ghi khi nó đã tham gia composite, không nhận lại toàn bộ sự kiện từng xảy ra khi composite rỗng.

Tương tự:

```text
A đã nhận 100 sự kiện
thêm B vào composite
ghi tiếp 5 sự kiện

A có thể thấy 105
B có thể thấy 5
```

Ví dụ giả định counter và registry tích lũy đơn giản, không có reset hoặc filter. Nó minh họa nguyên tắc **không backfill lịch sử** khi thêm registry.

Điều này quan trọng trong khởi động ứng dụng và việc dùng API static quá sớm. Một thư viện ghi metric trước lúc registry thực tế được gắn không thể mặc định rằng mọi sự kiện ban đầu sẽ được xuất sau đó.

Composite cũng không phải queue lưu bền khi backend lỗi. Nếu registry con đã nhận thao tác nhưng không gửi được dữ liệu, việc retry hoặc giữ dữ liệu thuộc cơ chế registry đó, không phải một bảo đảm chung của composite.

## 5. Spring Boot phối hợp nhiều registry như thế nào?

Spring Boot có hạ tầng tự cấu hình metrics qua Actuator. Những registry backend được hỗ trợ có thể được tạo từ dependency và cấu hình tương ứng. Khi cần phối hợp nhiều registry, ứng dụng có thể làm việc qua composite do hạ tầng quản lý.

Một luồng điển hình:

```text
Dependency và cấu hình registry
              |
              v
Spring tạo những registry backend phù hợp
              |
              v
Hạ tầng metrics phối hợp các registry
              |
              v
Service nhận MeterRegistry qua dependency injection
```

Chi tiết bean và điều kiện auto-configuration phụ thuộc phiên bản, registry hiện có và những bean do ứng dụng tự định nghĩa. Không nên suy ra chính xác topology chỉ bằng số dependency trong build file.

Các câu hỏi cần trả lời khi có nhiều backend:

1. Những `MeterRegistry` bean nào thực sự đang tồn tại?
2. Registry nào được inject vào service đang ghi metric?
3. Có composite không, và các registry con là gì?
4. Mỗi registry con có đường xuất hoạt động không?
5. Có registry nào được tạo thủ công ngoài container không?
6. Có đường static global nào được dùng bên cạnh đường inject không?

Một `new SimpleMeterRegistry()` được tạo trong mã ngoài container không tự trở thành registry của Spring Boot. Nếu mã ghi vào đối tượng riêng này, dashboard ngoài ứng dụng có thể không thấy dữ liệu dù các meter đọc được trong bộ nhớ của đối tượng đó.

## 6. Ưu tiên inject MeterRegistry trong mã ứng dụng

Ví dụ service ghi một counter qua registry được cung cấp:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {

    private final Counter accepted;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.accepted")
                .description("Số đơn hàng được chấp nhận")
                .tag("channel", "web")
                .register(registry);
    }

    public void accepted() {
        accepted.increment();
    }
}
```

Ở đây, service chỉ cần một nơi ghi phép đo. Nếu hạ tầng đổi từ một backend sang nhiều backend, service không cần tự thêm vòng lặp qua từng exporter.

Cách này có những lợi ích thực tế:

- Phụ thuộc registry được thể hiện rõ qua constructor.
- Có thể dùng registry cục bộ khi kiểm tra lớp.
- Ít phụ thuộc trạng thái static giữa những test hoặc application context.
- Cấu hình xuất dữ liệu tập trung ở hạ tầng.

Không tạo một registry mới trong mỗi service hoặc trong mỗi request. Registry và meter có vòng đời dài hơn một thao tác nghiệp vụ; tạo chúng lặp lại dễ gây thất lạc dữ liệu hoặc tăng trạng thái không cần thiết.

## 7. Metrics.globalRegistry thực chất là gì?

Micrometer cung cấp lớp tiện ích `Metrics` với một composite registry static:

```java
Metrics.globalRegistry
```

Các lời gọi như:

```java
Metrics.counter("orders.accepted", "channel", "web")
        .increment();
```

đăng ký và ghi qua registry toàn cục này.

Có thể minh họa:

```text
Mã dùng Metrics.counter(...)
              |
              v
Metrics.globalRegistry
              |
              +--> những registry đã được gắn vào global
```

### 7.1. Global theo trạng thái static, không phải service toàn tổ chức

Từ “global” ở đây không có nghĩa một registry dùng chung cho mọi máy, pod hay microservice. Nó là trạng thái static trong phạm vi runtime Java và classloader liên quan.

Hai pod không tự chia sẻ cùng một `Metrics.globalRegistry`. Muốn có góc nhìn toàn dịch vụ, vẫn cần xuất dữ liệu, gắn danh tính instance và tổng hợp đúng trên backend.

Trong một JVM có nhiều application context hoặc các test chạy cùng tiến trình, trạng thái static có thể sống qua ranh giới mà lập trình viên mong đợi. Đây là lý do cần thận trọng khi dùng global registry trong mã ứng dụng và kiểm thử.

### 7.2. Global không tự có backend

Nếu không có registry con phù hợp, lời gọi static có thể chỉ tạo meter trong composite rỗng mà không có đường xuất dữ liệu hữu ích. Nó không tự biết URL của Prometheus, collector hoặc backend thương mại.

Việc dùng API static vì thế không thay thế cấu hình registry. Cần biết registry nào đã được gắn vào global và chúng đang xuất tới đâu.

## 8. Quan hệ giữa Spring Boot và global registry

Spring Boot có cấu hình cho phép những registry được tự cấu hình tham gia registry static của Micrometer. Thuộc tính liên quan là:

```yaml
management:
  metrics:
    use-global-registry: false
```

Khi tắt cơ chế này, Spring Boot không tự gắn các registry theo cơ chế global tương ứng của nó. Service vẫn có thể ghi qua `MeterRegistry` được inject theo cấu hình ứng dụng.

Cần hiểu những giới hạn:

- Thuộc tính không xóa đối tượng `Metrics.globalRegistry` khỏi Micrometer.
- Nó không vô hiệu hóa mọi lời gọi `Metrics.counter(...)` trong thư viện.
- Nó không bảo đảm loại bỏ những registry mà mã khác đã tự gắn vào global.
- Những metric chỉ được ghi qua đường static có thể không tới backend nếu global không còn registry con.

Trước khi tắt, kiểm tra những thư viện hoặc đoạn mã đang phụ thuộc API static. Một thay đổi được kỳ vọng là “tách trạng thái global” có thể làm một nhóm metric biến mất nếu chưa chuyển đường instrumentation.

Không giả định `registry == Metrics.globalRegistry` chỉ vì ứng dụng dùng Spring Boot. Registry được inject có thể là composite hoặc registry khác; quan hệ giữa chúng là topology cấu hình, không phải sự đồng nhất bắt buộc.

## 9. Một sự kiện chỉ nên có một đường ghi chủ đích

Xét mã sau:

```java
public void recordAccepted() {
    injectedCounter.increment();
    Metrics.counter("orders.accepted", "channel", "web").increment();
}
```

Nếu hai đường cùng đi tới một registry backend và cùng meter ID, một sự kiện nghiệp vụ có thể làm counter backend tăng hai lần. Nguyên nhân là mã đã thực hiện hai thao tác ghi, không phải vì có hai backend thì phải ghi hai lần.

Quy tắc thực hành:

- Mã nghiệp vụ ghi một lần qua điểm vào được chọn.
- Composite chịu trách nhiệm fan-out tới các backend.
- Không tự lặp qua registry con để ghi cùng sự kiện nếu đã ghi qua composite.
- Không kết hợp static và injected API cho cùng sự kiện chỉ để “chắc chắn metrics được gửi”.

### Đăng ký trùng không đồng nghĩa ghi trùng

Hai lần lấy counter cùng tên và cùng tag trong một registry thường cùng trỏ tới meter đã được đăng ký theo ID đó. Chỉ gọi phương thức lấy counter hai lần không tự tạo hai sự kiện.

Nhưng nếu cả hai nơi đều gọi `increment()` cho cùng một sự kiện nghiệp vụ, mức tăng sẽ phản ánh hai thao tác ghi. Cần phân biệt việc tạo hoặc lấy meter với việc ghi phép đo.

Không dùng sự trùng ID như cơ chế tự chống instrumentation kép. Trách nhiệm xác định sự kiện nào được ghi và ghi bao nhiêu lần vẫn thuộc thiết kế mã.

## 10. Cấu hình chung và cấu hình riêng cho từng registry

### 10.1. Những chính sách thường cần thống nhất

Các registry có thể cùng xuất một bộ phép đo nhưng cần chung các thông tin định danh:

```yaml
management:
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Tên label cuối cùng và cách metadata được biểu diễn vẫn có thể khác theo backend. Mục tiêu là duy trì cùng ý nghĩa logic, không bắt mọi định dạng phải giống hệt nhau.

Những chính sách chung khác gồm giới hạn cardinality, quy ước tên và phạm vi các meter được phép ghi. Chúng nên được áp dụng trước khi các meter liên quan được đăng ký.

### 10.2. Những chính sách có thể khác theo backend

Ví dụ:

- Prometheus cần histogram để tính percentile trên nhiều instance.
- Backend khác có thể sử dụng một dạng distribution riêng.
- Một registry có thể cần ít bucket hơn vì chi phí series.
- Một nhánh chỉ nhận nhóm metric được chọn.
- Lịch push có thể khác scrape interval của nhánh pull.

Không ép mọi registry có cùng cấu hình histogram nếu khả năng và chi phí của chúng khác nhau. Đồng thời, phải mô tả sự khác biệt để người xem không so sánh hai số p95 có cửa sổ hoặc phạm vi khác nhau như thể chúng bắt buộc bằng nhau.

### 10.3. Filter có thể làm một nhánh không có metric

Một meter tồn tại trong ứng dụng nhưng không xuất ở backend B có thể do filter, không nhất thiết do lỗi mạng. Registry con có thể từ chối meter hoặc ánh xạ tag theo chính sách riêng.

Khi chẩn đoán, xem cả cấu hình meter và dữ liệu thực tế của từng nhánh. Việc đọc được một meter qua Actuator không chứng minh mọi registry con đều đã xuất meter đó thành công.

## 11. Không tạo topology vòng hoặc đường đi mơ hồ

Các registry và composite hình thành một đồ thị phối hợp. Thiết kế nên đơn giản, với chủ sở hữu vòng đời rõ ràng:

```text
Điểm ghi của ứng dụng
        |
        v
Composite do hạ tầng quản lý
        |
        +--> registry A
        +--> registry B
```

Tránh những thao tác tùy tiện như:

- Thêm một composite vào chính nó.
- Gắn global vào injected composite trong khi đường ngược lại đã tồn tại.
- Tự thêm cùng các registry ở nhiều lớp mà không biết hạ tầng đã gắn chúng ở đâu.
- Tạo registry backend mới chỉ để sửa một lời gọi static đang không có dữ liệu.

Không dựa vào việc implementation có phát hiện chu trình hoặc chống trùng một số trường hợp để thay thế thiết kế topology. Hãy biết điểm vào chính, những registry lá và đường xuất của từng lá.

Nếu cần tích hợp một thư viện dùng static API, chọn một cách nối được quản lý và ghi rõ trách nhiệm. Không vá bằng nhiều lời gọi `addRegistry` ở các lớp nghiệp vụ khác nhau.

## 12. Kiểm thử và trạng thái static bị rò giữa các lần chạy

Một test dùng `SimpleMeterRegistry` được tạo cục bộ thường dễ cô lập hơn:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
try {
    OrderMetrics metrics = new OrderMetrics(registry);
    metrics.accepted();

    double count = registry.get("orders.accepted")
            .tag("channel", "web")
            .counter()
            .count();

    // Trong tình huống này count được kỳ vọng là 1.
} finally {
    registry.close();
}
```

Đoạn mã minh họa cách quan sát một lớp bằng registry riêng. Không cần backend ngoài hoặc global registry để kiểm tra hợp đồng ghi sự kiện của lớp đó.

Nếu một test bắt buộc gắn registry vào `Metrics.globalRegistry`, phải quản lý phần trạng thái do test sở hữu. Gắn trong giai đoạn thiết lập và tháo trong giai đoạn dọn dẹp, kể cả khi test lỗi. Chỉ xóa meter hoặc registry mà test biết chắc thuộc quyền sở hữu của nó.

Không xóa toàn bộ global registry một cách tùy tiện trong một bộ test dùng chung JVM, vì có thể ảnh hưởng application context hoặc test khác đang hoạt động. Test song song dùng global cần thiết kế cô lập rõ ràng thay vì chỉ dựa vào tên method.

Việc tháo một registry khỏi composite và việc đóng tài nguyên của registry là những trách nhiệm cần được xác định riêng. Không mặc định thao tác remove đã giải quyết toàn bộ lifecycle, cũng không đóng registry dùng chung trong một test chỉ sử dụng tạm thời.

## 13. Chi phí khi xuất cùng phép đo tới nhiều backend

Composite giúp giảm việc viết instrumentation lặp, nhưng không làm chi phí của các nhánh biến mất. Mỗi registry có thể cần:

- Cấu trúc meter và histogram riêng.
- Bộ đệm hoặc trạng thái tổng hợp.
- CPU để cập nhật và định dạng dữ liệu.
- Tác vụ publish hoặc HTTP endpoint phục vụ scrape.
- Kết nối, credentials và dung lượng ingest của backend.

Một meter có nhiều tổ hợp tag có thể nhân chi phí trên từng registry. Nếu mỗi timer có histogram và hàng nghìn tổ hợp tag, thêm backend thứ hai có thể làm chi phí phân phối trong JVM tăng đáng kể, tùy triển khai.

Do đó:

- Chỉ giữ các backend có mục đích sử dụng rõ ràng.
- Giới hạn cardinality ngay từ thiết kế meter.
- Cân nhắc filter theo registry nếu một backend không cần toàn bộ bộ đo.
- Theo dõi lỗi exporter, thời gian scrape hoặc queue của từng đường xuất.
- Khi kết thúc giai đoạn chạy song song để chuyển đổi backend, loại bỏ nhánh không còn dùng theo kế hoạch.

Không đánh giá thành công chỉ bằng việc ứng dụng khởi động được. Cần biết mỗi nhánh đang nhận gì và chi phí vận hành của nó.

## 14. Quy trình chẩn đoán metric không tới đúng backend

Khi một metric chỉ xuất hiện ở một trong hai backend, có thể đi theo trình tự:

1. **Xác định điểm ghi:** mã đang dùng registry inject, static `Metrics` hay registry tự tạo?
2. **Xác định meter ID:** tên, loại meter và toàn bộ tag có đúng với thứ đang tìm không?
3. **Xem topology:** điểm ghi đó có đi tới registry backend mong muốn không?
4. **Kiểm tra thời điểm:** registry đã tham gia trước khi sự kiện được ghi chưa? Không kỳ vọng backfill khi thêm muộn.
5. **Xem filter và naming:** meter có bị loại hoặc đổi tên, tag, đơn vị không?
6. **Xem cơ chế xuất:** endpoint pull có được scrape, hoặc publisher có gửi thành công không?
7. **Xem backend cuối:** dữ liệu có bị đổi label, rơi vào tenant khác hoặc bị truy vấn sai phạm vi không?
8. **Kiểm tra ghi kép:** nếu count lớn hơn mong đợi, có hai lớp instrumentation ghi cùng sự kiện không?

Khi metric chỉ biến mất sau khi tắt global registry, ưu tiên tìm những đoạn gọi `Metrics.*` hoặc thư viện phụ thuộc đường static. Khi metric vẫn đọc được ở một `SimpleMeterRegistry` nhưng không ở backend ngoài, kiểm tra đối tượng đó có thực sự thuộc topology xuất hay chỉ là một registry cục bộ.

## 15. Tình huống áp dụng

Ứng dụng `orders-api` đang xuất Prometheus. Đội vận hành muốn chạy song song một backend push trong hai tuần để đánh giá.

Một thiết kế phù hợp là:

- Giữ instrumentation nghiệp vụ ghi một lần qua `MeterRegistry` được inject.
- Cấu hình hai registry backend và xác nhận điểm vào ứng dụng phân phối tới cả hai.
- Giữ cùng ý nghĩa service, môi trường và instance; kiểm tra cách từng nhánh biểu diễn metadata.
- Cấu hình histogram hoặc distribution theo khả năng backend, không tự giả định hai dạng p95 là tương đương.
- Đối chiếu cùng cửa sổ, tập request và đơn vị khi đánh giá.
- Giám sát từng đường xuất và tránh gộp hai bản sao vào cùng phép tổng hợp nghiệp vụ.
- Gỡ nhánh không được chọn khi kết thúc đánh giá, với vòng đời do hạ tầng quản lý.

Không cần sửa mỗi service thành hai lời gọi counter. Đó là công việc mà composite hoặc hạ tầng registry phối hợp cần đảm nhận.

## 16. Tự kiểm tra cách hiểu

**Composite có hai registry con. Một sự kiện cần gọi increment bao nhiêu lần trong mã nghiệp vụ?**

Thông thường một lần qua điểm vào composite hoặc registry hạ tầng cung cấp. Các registry con nhận thao tác tương ứng theo cấu hình.

**Đăng ký meter khi composite rỗng rồi thêm backend sau có tự xuất lại những sự kiện trước đó không?**

Không. Không nên coi composite là bộ đệm lịch sử hoặc cơ chế backfill.

**Metrics.globalRegistry có được chia sẻ giữa mọi pod của service không?**

Không. Nó là trạng thái static trong phạm vi runtime Java liên quan. Tổng hợp nhiều pod vẫn thuộc pipeline xuất và backend.

**Tắt use-global-registry có bảo đảm không còn metric nào dùng API static không?**

Không. Mã hoặc thư viện vẫn có thể gọi `Metrics.*`, và thành phần khác có thể tự gắn registry vào global. Thuộc tính điều khiển cơ chế tích hợp của Spring Boot tương ứng, không xóa API static.

**Vì sao đọc thấy meter trong Actuator nhưng backend B không có?**

Có thể điểm ghi không đi tới B, B có filter, tên xuất khác, registry được thêm muộn hoặc đường gửi của B đang lỗi. Phải kiểm tra từng chặng thay vì kết luận meter đã tồn tại thì mọi backend đều có dữ liệu.

**Hai backend cùng thấy count bằng 100 có nghĩa service đã xử lý 200 sự kiện không?**

Không. Đó có thể là hai bản xuất của cùng 100 sự kiện. Chỉ gộp khi hiểu nguồn gốc và bảo đảm các tập quan sát không bị đếm trùng.

Một cấu trúc metrics dễ vận hành cần có điểm ghi rõ ràng, topology registry đơn giản và vòng đời được quản lý. Composite phân phối phép đo; global cung cấp một điểm vào static; Spring Boot phối hợp chúng theo cấu hình. Giữ đúng vai trò của từng thành phần giúp mở rộng backend mà không làm mã nghiệp vụ ghi thừa hoặc làm mất đường quan sát.