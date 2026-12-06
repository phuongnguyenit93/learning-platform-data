# Cấu hình BufferingApplicationStartup và giới hạn bộ đệm bước khởi động

Một ứng dụng Spring Boot khởi động chậm có thể đang dành thời gian tạo bean, xử lý cấu hình hoặc nạp dữ liệu nghiệp vụ. Tổng thời gian trong log cho biết mức độ chậm, nhưng chưa cho biết giai đoạn nào cần điều tra.

`BufferingApplicationStartup` ghi lại các bước khởi động được instrument vào một bộ đệm trong tiến trình. Spring Boot Actuator có thể công bố timeline đó qua endpoint `startup`, giúp đối chiếu tên bước, thời lượng, quan hệ cha–con và tags.

Bộ đệm cần đủ chỗ cho dữ liệu hữu ích, đồng thời có giới hạn tài nguyên rõ ràng. Bài học này tập trung vào cách cài đặt recorder trước khi khởi động, chọn capacity, lọc bước và đọc dữ liệu mà không vô tình làm mất timeline cần điều tra.

## 1. BufferingApplicationStartup ghi lại điều gì?

Spring cung cấp abstraction `ApplicationStartup` để instrumentation bắt đầu và kết thúc một `StartupStep`. Spring Boot và Spring Framework có các điểm instrumentation trong quá trình khởi tạo; ứng dụng cũng có thể bổ sung bước riêng.

`BufferingApplicationStartup` là một implementation giữ các bước cùng thông tin thời gian trong bộ nhớ. Constructor nhận capacity và bắt đầu ghi nhận. Khi đạt giới hạn, bước mới không tiếp tục được lưu vào bộ đệm. Đây là giới hạn số bước được giữ, không phải số mili giây được phép khởi động. [API BufferingApplicationStartup của Spring Boot](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html)

| Thông tin | Có thể dùng để làm gì? |
|---|---|
| Tên step | Xác định nhóm hoạt động được đo |
| ID và parent ID | Liên hệ các bước lồng nhau |
| Thời gian bắt đầu/kết thúc | Đặt hoạt động lên timeline |
| Duration | Tìm hoạt động kéo dài |
| Tags | Bổ sung ngữ cảnh, chẳng hạn tên bean hoặc loại dữ liệu |

Recorder không tự biến mọi lời gọi Java, truy vấn SQL hay lần mở file thành một step. Phần chưa được instrument không có một mục riêng chỉ vì đã bật recorder.

Timeline cũng không phải hồ sơ CPU hoàn chỉnh. Một step dài có thể đang chờ database, đọc mạng, tranh chấp khóa hoặc thực hiện tính toán. Dữ liệu này giúp xác định vùng cần điều tra tiếp bằng log, profiling hoặc công cụ quan sát phù hợp.

## 2. Cài đặt trước khi gọi run

Đặt recorder trên `SpringApplication` trước khi chạy ứng dụng:

```java
package com.example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(CheckoutApplication.class);

        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));

        application.run(args);
    }
}
```

Ở đây `2048` là lựa chọn capacity của ứng dụng minh họa, không phải một giá trị tối ưu cho mọi dự án. Việc gắn implementation trước `run` cho phép các giai đoạn khởi tạo sử dụng nó. Spring Boot mô tả cách cấu hình `ApplicationStartup` và khả năng công bố dữ liệu qua Actuator trong phần hướng dẫn khởi động ứng dụng. [Hướng dẫn SpringApplication](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

Nếu tạo một recorder mới sau khi context đã khởi tạo rồi đọc nó, recorder đó không có khả năng khôi phục những bước đã xảy ra trước đó. Khai báo một bean muộn cũng không tương đương với việc cài recorder vào quá trình bootstrap ngay từ đầu.

Không cần gọi `startRecording()` thêm trong ví dụ trên. Không sử dụng phương thức này như lệnh xóa dữ liệu hoặc như một cách khởi động lại bản ghi sau mỗi lần xem endpoint.

## 3. Công bố endpoint startup có kiểm soát

Dự án cần Actuator, chẳng hạn với Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
```

Cấu hình exposure cho môi trường cần chẩn đoán:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,startup"
```

Đường dẫn mặc định thường là `/actuator/startup`. Management port, base path và security có thể làm URL hoặc quyền truy cập thực tế khác đi. Chỉ thêm tên endpoint cần dùng vào cấu hình hiện hữu; nếu còn dùng Prometheus, giữ endpoint đó trong cùng danh sách phù hợp.

Endpoint cần dữ liệu từ `BufferingApplicationStartup` đã gắn vào ứng dụng. Bật exposure không tự thay recorder mặc định bằng implementation buffering.

Timeline có thể chứa tên bean, tên lớp và ngữ cảnh nội bộ. Cho phép truy cập theo vai trò chẩn đoán hoặc mạng quản trị phù hợp; không đưa bí mật, nội dung payload hay dữ liệu cá nhân vào tags của step.

Khi ứng dụng thất bại trước lúc web server phục vụ request, endpoint có thể không truy cập được. Khi đó cần log startup, thông tin lỗi và công cụ profiling tương ứng; không coi endpoint là nguồn chẩn đoán duy nhất cho mọi lần khởi động thất bại.

## 4. Phân biệt snapshot với drain

Hai thao tác phục vụ những mục đích khác nhau:

| Thao tác HTTP | Mục đích | Tác động tới dữ liệu đã giữ |
|---|---|---|
| `GET /actuator/startup` | Lấy snapshot hiện có | Giữ nguyên dữ liệu trong bộ đệm |
| `POST /actuator/startup` | Lấy và drain các bước hiện có | Lấy các bước ra khỏi bộ đệm |

Các thao tác này được mô tả trong API REST của Actuator. Ở phía Java, các phương thức tương ứng là `getBufferedTimeline()` và `drainBufferedTimeline()`. [API endpoint startup](https://docs.spring.io/spring-boot/api/rest/actuator/startup.html), [API bộ đệm](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html)

Ví dụ PowerShell để xem snapshot local qua đường truy cập được phép:

```powershell
$snapshot = Invoke-RestMethod `
    -Method Get `
    -Uri 'http://localhost:8080/actuator/startup'

@($snapshot.timeline.events).Count
```

Để minh họa một thao tác drain có chủ đích trong môi trường thử nghiệm:

```powershell
$drained = Invoke-RestMethod `
    -Method Post `
    -Uri 'http://localhost:8080/actuator/startup'
```

Nếu endpoint được bảo vệ, dùng cơ chế xác thực được môi trường cho phép. Một lỗi `403` ở thao tác POST có thể liên quan tới quyền hoặc chính sách CSRF; cần kiểm tra cấu hình bảo mật trước khi kết luận dữ liệu startup bị lỗi.

Sau drain, một lần đọc tiếp theo có thể rỗng nếu không có bước mới được ghi. Nếu ứng dụng tiếp tục sinh step, nó có thể trả dữ liệu mới. Drain không có nghĩa ứng dụng khởi động lại hoặc tự phát lại toàn bộ timeline trước đó.

Đừng cho nhiều công cụ cùng drain mà không có nơi sở hữu dữ liệu rõ ràng. Công cụ đọc sau có thể không còn thấy các bước mà công cụ đọc trước đã lấy ra.

## 5. Capacity là số bước, không phải một ngân sách byte cố định

Với cấu hình:

```java
new BufferingApplicationStartup(2048)
```

Capacity giới hạn số step được giữ trong bộ đệm. Nó không có nghĩa:

- Bộ đệm chiếm đúng `2048 byte` hoặc `2048 KiB`.
- Ứng dụng có đúng `2048 bean`.
- Khởi động được phép kéo dài `2048 ms`.
- Khi đầy, bước cũ nhất tự bị thay bằng bước mới nhất như một bộ đệm vòng.
- Mọi thao tác của JVM đều đã được ghi lại.

Một bean có thể liên quan đến nhiều bước. Bước riêng của ứng dụng, bước framework và các hoạt động lồng nhau cùng ảnh hưởng tới số lượng ghi nhận.

Mức sử dụng bộ nhớ còn phụ thuộc số event, nội dung tags, chuỗi và chi tiết implementation. Có thể dùng mô hình định tính:

```text
Chi phí giữ timeline
≈ số event đã giữ × chi phí trung bình của một event
  + cấu trúc quản lý và ngữ cảnh liên quan
```

Không lấy công thức này để suy ra một số byte chính xác. Muốn có ngân sách bộ nhớ, đo trên workload và cấu hình thực tế.

Việc giữ snapshot và serialize JSON cũng có thể tạo cấp phát tạm thời. Tăng capacity rất lớn rồi gọi endpoint liên tục có thể tăng chi phí quan sát dù khởi động đã hoàn tất.

## 6. Điều gì xảy ra khi bộ đệm đầy?

Giả sử capacity là `500`, nhưng một lần khởi động tạo nhiều hơn số bước có thể giữ. Timeline trả về không còn bảo đảm chứa toàn bộ giai đoạn cần phân tích.

Điều này dễ dẫn tới kết luận sai: “không thấy bước nạp dữ liệu, chắc chắn nó không chạy”. Thực tế bước đó có thể đã bị bỏ khỏi bản ghi do giới hạn hoặc filter.

Đặc biệt với bước lồng nhau, thứ tự bắt đầu và thứ tự kết thúc khác nhau. Một bước cha bắt đầu sớm nhưng kết thúc sau nhiều bước con. Vì vậy không nên mô tả một timeline bị giới hạn như bản ghi đầy đủ của đúng một đoạn thời gian đầu liên tục.

Các dấu hiệu cần điều tra:

- Số event quan sát được chạm capacity đã cấu hình.
- Những bước cuối dự kiến không xuất hiện.
- Tăng capacity trong một lần chạy mới làm xuất hiện thêm nhiều event.
- Kết quả giữa các lần chạy khác nhau dù cấu hình nghiệp vụ tương tự.

Chạm capacity là tín hiệu cần kiểm tra, không phải một bộ đếm chính xác số event đã bị bỏ. Nếu endpoint không cung cấp bộ đếm dropped event trong phiên bản đang dùng, không tự suy ra con số đó từ ID hoặc số lượng event đã lưu.

Tăng capacity sau khi đã bỏ lỡ dữ liệu không khôi phục được bước cũ. Cần một lần khởi động mới với chính sách phù hợp để thu lại chúng.

## 7. Chọn capacity bằng số liệu thực tế

Một quy trình thực dụng:

1. Chọn một cấu hình ban đầu có giới hạn rõ ràng, chẳng hạn `2048` cho lần khảo sát.
2. Khởi động trong môi trường đại diện về profile, cấu hình và số lượng bean.
3. Chờ ứng dụng đi qua các giai đoạn startup cần phân tích rồi lấy snapshot bằng GET.
4. Ghi lại số event và các bước quan trọng có mặt hay vắng mặt.
5. Nếu chạm giới hạn, tăng capacity cho lần khởi động tiếp theo hoặc lọc bớt nhóm không phục vụ mục tiêu.
6. Khi timeline đã đủ, đặt một phần dư cho tăng trưởng và đo chi phí bộ nhớ/phản hồi.
7. Kiểm tra lại khi thêm module, thay profile hoặc nâng framework.

Ví dụ giả định, không phải khuyến nghị định mức:

| Capacity | Event thấy được | Quan sát | Quyết định |
|---:|---:|---|---|
| 512 | 512 | Thiếu bước cuối dự kiến | Chạy lại với capacity lớn hơn |
| 2048 | 1.420 | Có đủ các mốc cần xem | Đánh giá dung lượng và dư địa |
| 4096 | 1.420 | Không thêm thông tin hữu ích | Không cần tăng tiếp chỉ vì có thể |

Không có quy tắc “mỗi bean cần đúng một slot”. Cùng mã nguồn nhưng profile khác có thể tạo số bước khác nhau. Lazy initialization cũng làm một phần hoạt động khởi tạo chuyển sang thời điểm khác, ảnh hưởng cách đọc timeline.

Không dựa vào một lần chạy quá nhỏ ở máy phát triển để chốt capacity cho một profile production phức tạp.

## 8. Cho phép cấu hình capacity từ tham số bootstrap

Nếu cần thay capacity giữa các lần triển khai mà không sửa mã, có thể tự đọc một JVM system property trước `run`:

```java
package com.example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class CheckoutApplication {
    public static void main(String[] args) {
        int capacity = Integer.parseInt(System.getProperty(
                "app.startup.buffer-capacity", "2048"));

        if (capacity < 1) {
            throw new IllegalArgumentException(
                    "app.startup.buffer-capacity must be positive");
        }

        SpringApplication application =
                new SpringApplication(CheckoutApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(capacity));
        application.run(args);
    }
}
```

Cách chạy minh họa:

```text
java -Dapp.startup.buffer-capacity=4096 -jar checkout-service.jar
```

`app.startup.buffer-capacity` là thuộc tính **tự định nghĩa trong ví dụ**, được đọc bằng `System.getProperty`. Đặt cùng tên vào `application.yml` không tự làm đoạn mã này đọc được nó. Cũng không đổi `-D` thành đối số `--...` rồi kỳ vọng hai cơ chế truyền tham số giống nhau.

Một hệ thống có thể chọn biến môi trường hoặc cách bootstrap khác. Yêu cầu cần giữ là giá trị có mặt trước khi recorder được gắn vào ứng dụng, có kiểm tra đầu vào và có nơi quản lý giới hạn phù hợp.

## 9. Lọc bước để dành bộ đệm cho câu hỏi cần trả lời

Nếu chỉ điều tra một nhóm hoạt động, có thể thêm predicate trước khi chạy:

```java
BufferingApplicationStartup startup =
        new BufferingApplicationStartup(2048);

startup.addFilter(step ->
        step.getName().startsWith("spring.beans.")
        || step.getName().startsWith("app."));

application.setApplicationStartup(startup);
application.run(args);
```

Các tên `spring.beans.` và `app.` minh họa hai nhóm quan tâm. Đối chiếu tên thực tế của framework và bước tự định nghĩa trước khi chọn tiền tố.

Khi có nhiều filter, step phải thỏa tất cả chúng. Nếu muốn nhận nhóm A **hoặc** nhóm B, biểu diễn điều kiện OR trong cùng predicate như ví dụ trên. Hai lần `addFilter` cho hai tiền tố loại trừ nhau sẽ không tạo ra phép hợp của chúng. [Quy tắc addFilter](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html)

Filter nên ngắn, không chặn và không thực hiện gọi mạng hoặc I/O nặng. Đừng thêm một tác vụ tốn thời gian ngay trong cơ chế đang dùng để quan sát startup.

Đánh đổi khi lọc:

- Giảm lượng dữ liệu được giữ.
- Có thể mất bối cảnh của nhóm bị loại.
- Bước còn lại có thể tham chiếu tới parent không nằm trong timeline đã lọc.
- Không thể dùng timeline đã lọc để khẳng định toàn bộ startup không có vấn đề khác.

Thêm filter sau khi các bước đã được lưu không phải thao tác lọc hồi tố mọi event cũ. Để so sánh chính sách ghi nhận, áp dụng trước startup và chạy lại.

## 10. Bổ sung bước nghiệp vụ có ý nghĩa

Ví dụ một thao tác nạp dữ liệu tham chiếu trong runner có thể được đo riêng:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.metrics.StartupStep;

@Configuration(proxyBeanMethods = false)
public class ReferenceDataStartupConfiguration {
    @Bean
    ApplicationRunner loadReferenceData(
            BufferingApplicationStartup startup,
            ReferenceDataLoader loader) {
        return args -> {
            StartupStep step = startup.start("app.reference-data.load");
            step.tag("dataset", "catalog");
            try {
                loader.load();
            }
            finally {
                step.end();
            }
        };
    }
}
```

`ReferenceDataLoader` là dịch vụ của ứng dụng, cần có implementation/bean thực hiện công việc tương ứng. Ví dụ giả định ứng dụng đã được cấu hình bằng `BufferingApplicationStartup` ở bootstrap.

`finally` bảo đảm kết thúc step cả khi `loader.load()` ném exception. Nó không nuốt lỗi hoặc biến lần khởi động thất bại thành thành công.

Chọn tên step ổn định và tags gọn, có ý nghĩa. Không tạo một step cho từng bản ghi dữ liệu nếu hàng trăm nghìn bản ghi không giúp trả lời câu hỏi chẩn đoán; có thể đo từng pha như tải, kiểm tra và xây index thay vì từng phần tử.

Bước startup không thay thế `Timer` cho công việc chạy liên tục sau khi ứng dụng sẵn sàng. Với nghiệp vụ runtime, dùng metrics/tracing theo nhu cầu thay vì coi bộ đệm startup là kho sự kiện dài hạn.

## 11. Đọc timeline mà không cộng trùng thời gian

Một event tự định nghĩa có thể xuất hiện trong phần JSON dạng trích lược:

```json
{
  "timeline": {
    "events": [
      {
        "duration": "PT0.120S",
        "startupStep": {
          "name": "app.reference-data.load",
          "id": 42,
          "parentId": 12,
          "tags": [
            {"key": "dataset", "value": "catalog"}
          ]
        }
      }
    ]
  }
}
```

JSON thật còn có các trường khác. Duration theo biểu diễn ISO-8601 như `PT0.120S` nghĩa là `120 ms`; không sắp xếp chuỗi duration theo thứ tự chữ cái để tìm bước dài nhất.

Khi phân tích:

1. Xác định bước dài và ngữ cảnh tags.
2. Xem parent/child để hiểu hoạt động được bao quanh.
3. Đối chiếu thời điểm với log hoặc tín hiệu chẩn đoán khác.
4. Chỉ so sánh các lần chạy có điều kiện tương đương.

Nếu một bước cha kéo dài `1 s` và các bước con chiếm `800 ms` trong khoảng đó, cộng cha với con không cho tổng startup `1.8 s`. Các khoảng thời gian lồng nhau hoặc chồng lấn cần được diễn giải trên timeline.

Tổng duration của mọi event cũng không mặc nhiên bằng thời gian từ lúc tiến trình được tạo đến lúc ứng dụng sẵn sàng nhận lưu lượng. Một phần JVM bootstrap, hoạt động ngoài instrumentation hoặc công việc sau mốc đó có thể nằm ngoài phạm vi đang xem.

## 12. Phân biệt startup timeline, readiness và profiling

| Công cụ/tín hiệu | Câu hỏi chính |
|---|---|
| Startup timeline | Những bước được instrument đã tiêu tốn thời gian ra sao? |
| Readiness | Instance có nên nhận lưu lượng theo chính sách hiện tại không? |
| Liveness | Instance có đang ở trạng thái cần được khởi động lại theo chính sách không? |
| Metrics runtime | Lưu lượng, lỗi, độ trễ và tài nguyên thay đổi thế nào theo thời gian? |
| JVM profiling/JFR | CPU, cấp phát, GC, class loading hoặc hoạt động JVM liên quan ra sao? |

Tăng capacity không làm ứng dụng khởi động nhanh hơn và không thay readiness probe. Timeline là dữ liệu hỗ trợ điều tra, không phải cơ chế điều phối lưu lượng.

Khi cần liên hệ bước Spring với sự kiện JVM, có thể đánh giá `FlightRecorderApplicationStartup` cùng bản ghi JFR. Đây là một implementation khác của `ApplicationStartup`; không thay nó vào rồi kỳ vọng endpoint buffering vẫn có cùng dữ liệu. Chọn cơ chế theo mục đích thu thập. [Các implementation quan sát startup](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

## 13. Quy trình vận hành một lần thu thập

1. Xác định câu hỏi, profile và bản triển khai cần điều tra.
2. Chọn capacity và filter; cài recorder trước `run`.
3. Khởi động trong điều kiện đại diện, ghi nhận có cold cache hay warm cache.
4. Chờ mốc cần khảo sát, lấy GET snapshot và lưu kết quả theo quy trình chẩn đoán của đội.
5. Đối chiếu event count với capacity; kiểm tra các bước quan trọng trước khi kết luận.
6. Phân tích nhóm chậm, chọn giả thuyết cần kiểm tra tiếp.
7. Thay đổi từng yếu tố có chủ đích và đo lại trong điều kiện tương đương.
8. Chỉ drain khi đã xác định bên sở hữu việc thu thập và dữ liệu cần giữ.
9. Thu hẹp exposure hoặc chính sách ghi nhận sau giai đoạn chẩn đoán nếu đó là thiết kế môi trường.

Dữ liệu nằm trong bộ nhớ tiến trình. Restart hoặc mất tiến trình có thể làm mất timeline chưa được lấy ra; bộ đệm không phải kho lưu trữ bền vững.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Startup endpoint không tồn tại | Chưa có Actuator, exposure hoặc recorder phù hợp | Kiểm tra cấu hình đúng môi trường và lifecycle bootstrap |
| Timeline rỗng sau lần đọc trước | Một bên đã drain hoặc filter loại hết | Xác định thao tác GET/POST và chính sách filter |
| Event count luôn bằng capacity | Timeline có thể chạm giới hạn | Chạy lại với capacity phù hợp hoặc giảm phạm vi ghi |
| Thiếu bước nạp dữ liệu | Chưa instrument, bị lọc, bị giới hạn hoặc chưa chạy | Đối chiếu từng nguyên nhân, không kết luận chỉ từ sự vắng mặt |
| Tăng capacity nhưng dữ liệu cũ vẫn thiếu | Bước bị bỏ trước đó không được phát lại | Khởi động lại để thu một lần mới |
| Không nhóm nào qua hai filter | Hai điều kiện đang kết hợp AND | Gộp OR trong predicate nếu cần nhận cả hai nhóm |
| Tổng duration lớn hơn thời gian startup | Đã cộng cả bước cha và con | Đọc khoảng thời gian cùng quan hệ lồng nhau |
| GET hoạt động nhưng POST bị từ chối | Quyền hoặc chính sách bảo mật cho thao tác ghi | Kiểm tra authorization/CSRF theo thiết kế |
| Đặt thuộc tính YAML nhưng capacity không đổi | Mã bootstrap không đọc nguồn đó | Kiểm tra cơ chế lấy cấu hình trước `run` |
| Đọc recorder tự tạo nhưng không có bước Spring | Đó không phải instance đã gắn vào SpringApplication | Dùng đúng recorder được quản lý |

## 15. Bài thực hành

Trong một ứng dụng thử nghiệm có Actuator:

1. Gắn `BufferingApplicationStartup(128)` trước `run`.
2. Công bố endpoint startup theo đường quản trị được phép và lấy GET snapshot.
3. Ghi số event, tên các bước đầu/cuối đang thấy và sự hiện diện của các mốc quan trọng.
4. Chạy lại với capacity lớn hơn, chẳng hạn `2048`, rồi so sánh dữ liệu thu được.
5. Thêm một bước `app.reference-data.load` có `finally` kết thúc step.
6. Thử filter chỉ nhận tên bắt đầu bằng `app.`; giải thích vì sao các bước framework không còn có trong kết quả.
7. Ở lần chạy thử riêng, lấy GET hai lần rồi POST drain; đọc GET lần nữa và giải thích khác biệt.
8. So sánh timeline với log startup và readiness, chỉ ra ba tín hiệu này trả lời những câu hỏi khác nhau.

Không yêu cầu mọi ứng dụng phải sinh hơn `128` bước. Nếu không chạm giới hạn, kết quả đó vẫn có ý nghĩa; có thể chọn một capacity nhỏ hơn trong môi trường thử để quan sát tác động có kiểm soát.

## 16. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Cài đúng recorder trước khi SpringApplication chạy.
- Giải thích capacity theo số bước và tác động khi đạt giới hạn.
- Chọn capacity từ một timeline đại diện, có dư địa và ngân sách tài nguyên.
- Phân biệt snapshot với drain và quản lý bên tiêu thụ dữ liệu.
- Dùng filter có chủ đích, hiểu điều kiện AND và việc mất bối cảnh.
- Bổ sung bước nghiệp vụ với điểm kết thúc được bảo đảm.
- Đọc timeline mà không cộng trùng khoảng cha–con hoặc nhầm với readiness.

Một bộ đệm được cấu hình tốt giữ đủ bằng chứng để đặt giả thuyết về startup chậm. Giá trị của nó nằm ở timeline có thể giải thích và thu thập lặp lại, thay vì một capacity rất lớn nhưng không rõ dữ liệu có đầy đủ hay không.