# Phân biệt đọc snapshot với thao tác lấy và xóa dữ liệu startup đã thu

Endpoint `startup` của Spring Boot Actuator có hai cách lấy dữ liệu cùng một timeline: **GET để đọc snapshot** và **POST để lấy ra đồng thời loại các sự kiện đã lấy khỏi buffer**. Hai request có thể trả JSON cùng cấu trúc, nhưng tác động lên bằng chứng chẩn đoán khác nhau.

Trong chương **Vòng đời vận hành**, sự khác biệt này quan trọng khi nhiều người cùng điều tra startup chậm, khi script tự động thu thập dữ liệu hoặc khi cần bảo toàn timeline trước khi ứng dụng khởi động lại.

Bài học dùng Spring Boot 3.5 làm mốc cấu hình. Các ví dụ gọi endpoint dành cho môi trường thực hành đã được cấp quyền; cần đối chiếu cổng, đường dẫn và chính sách bảo mật của ứng dụng thực tế.

## 1. Hai thao tác, hai mục đích

| Đặc điểm | GET /actuator/startup | POST /actuator/startup |
|---|---|---|
| Mục đích | Xem những sự kiện hiện có | Lấy ra các sự kiện và dọn khỏi buffer |
| Cách gọi thường dùng | Snapshot | Drain |
| Có loại dữ liệu đã trả khỏi buffer không? | Không | Có |
| Phù hợp cho | Quan sát, phân tích, lưu bản sao | Người thu thập chủ động quản lý buffer |
| Gọi lại có chắc nhận cùng dữ liệu không? | Không nếu nguồn dữ liệu đang thay đổi | Không; dữ liệu trước đã có thể bị lấy ra |
| Người đọc khác có bị ảnh hưởng không? | Không tiêu thụ sự kiện của họ | Có thể không còn thấy các sự kiện vừa bị drain |

Quy ước HTTP chính thức của endpoint nằm trong [Spring Boot Startup endpoint API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/startup.html).

GET không ghi một bản sao xuống ổ đĩa giúp người gọi. POST cũng không tự lưu dữ liệu vào kho chẩn đoán. Client phải tự tiếp nhận và bảo quản response nếu muốn giữ lại.

“Lấy và xóa” ở đây nghĩa là xóa các sự kiện khỏi **buffer startup trong tiến trình**, không xóa bean, không rollback khởi tạo, không xóa log và không shutdown ứng dụng.

## 2. Dữ liệu này đến từ đâu?

Spring Boot có thể dùng `BufferingApplicationStartup` để giữ các StartupStep đã được ghi trong bộ nhớ. Actuator StartupEndpoint đọc đúng bộ thu đó.

Ví dụ cấu hình main class:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));
        application.run(args);
    }
}
```

Cần đặt bộ thu trước khi gọi run để ghi các bước trong quá trình khởi động. Chỉ thêm endpoint startup vào exposure sau khi ứng dụng đã chạy không tạo lại những bước chưa từng được ghi.

Một dependency thông dụng:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Ví dụ giả định dự án đã là ứng dụng web và dùng dependency management của Boot. Endpoint startup yêu cầu loại ApplicationStartup phù hợp; một triển khai khác như ghi JFR không tự biến thành cùng buffer HTTP. Xem [SpringApplication: Application Startup tracking](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.startup-tracking).

### Buffer có dung lượng hữu hạn

Số 2048 là sức chứa cấu hình, không phải thời gian lưu 2.048 giây. Khi giới hạn bị chạm, các bước mới không còn được ghi theo cơ chế bộ thu.

Đây không phải cam kết giữ mọi sự kiện startup hoặc tự xoay vòng để luôn giữ các sự kiện mới nhất. Có thể dùng filter, tăng sức chứa có cân nhắc hoặc drain theo thiết kế. Những sự kiện đã bị bỏ qua trước đó không xuất hiện trở lại chỉ vì sau này có chỗ trống.

Hợp đồng về sức chứa, filter, snapshot và drain được mô tả trong [BufferingApplicationStartup API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html).

## 3. Exposure và quyền đọc/ghi là những lớp khác nhau

Cấu hình cho phép truy cập endpoint qua web:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
```

Khi không đổi cổng hoặc base path, URL là /actuator/startup trên cổng ứng dụng. Nếu có management server riêng hoặc context path, cần tính lại URL.

Expose startup không có nghĩa mọi người được phép drain. Một thiết kế quan sát thông thường có thể chỉ cho phép đọc:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
  endpoint:
    startup:
      access: read-only
```

Trong Spring Boot 3.5, access read-only chỉ cho các read operation của endpoint, nên thao tác drain dạng write không được cung cấp theo quyền này. Không hứa một mã lỗi HTTP cố định cho mọi triển khai: route, access và security filter có thể xử lý request ở các lớp khác nhau.

Nếu một người thu thập được giao nhiệm vụ drain, endpoint cần cho phép write operation, đồng thời lớp HTTP security phải giới hạn đúng danh tính và phương thức. Global max-permitted hoặc chính sách khác có thể tiếp tục giới hạn nó.

Các lớp access, exposure và security được giải thích trong [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html). Read-only của Actuator không thay thế xác thực và firewall; dữ liệu snapshot vẫn có thể chứa tên bean, class và thông tin nội bộ.

## 4. GET snapshot thực sự làm gì?

Trong StartupEndpoint của Boot 3.5, read operation gọi `getBufferedTimeline()`. Kết quả là một bản mô tả các sự kiện đang nằm trong buffer mà không lấy chúng ra.

Mô hình đơn giản với buffer đã ổn định:

```text
Buffer ban đầu: [A, B, C]

GET lần 1 trả: [A, B, C]
Buffer còn:   [A, B, C]

GET lần 2 trả: [A, B, C]
Buffer còn:   [A, B, C]
```

Điều này phù hợp khi một kỹ sư xem timeline trong khi một kỹ sư khác cũng cần đọc cùng bằng chứng.

Tuy nhiên GET không “đóng băng” nguồn:

- Một bước đang chạy có thể kết thúc và được ghi sau lần đọc trước.
- Lazy initialization hoặc instrumentation tùy biến có thể tạo bước muộn.
- Một client khác có thể drain.
- Request tiếp theo có thể đi tới replica khác.
- Tiến trình có thể đã khởi động lại.

Vì vậy hai GET có số event khác nhau không tự chứng minh GET đã xóa dữ liệu. Phải kiểm tra cùng instance và cùng vòng đời tiến trình.

Snapshot cũng có chi phí tạo response, serialize và truyền dữ liệu. Không dùng polling dày như một metric scrape định kỳ nếu không có nhu cầu rõ ràng.

## 5. POST drain thực sự làm gì?

Write operation gọi `drainBufferedTimeline()`: trả về những sự kiện được lấy ra khỏi buffer.

Mô hình tuần tự, không có bước mới:

```text
Buffer ban đầu: [A, B, C]

POST trả:       [A, B, C]
Buffer còn:     []

GET sau đó trả: []
POST sau đó:    []
```

Nếu sau lần drain có D và E được ghi:

```text
Buffer mới:     [D, E]
POST tiếp trả:  [D, E]
Buffer còn:     []
```

Drain tạo điều kiện giải phóng chỗ cho những sự kiện được ghi về sau. Nó không chạy lại A, B, C, không tái khởi động ứng dụng và không tạo lại lịch sử đã bỏ lỡ.

Cặp method và annotation read/write có thể kiểm tra tại [StartupEndpoint API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/startup/StartupEndpoint.html). Cách endpoint nối tới snapshot hoặc drain được thể hiện trong [mã nguồn StartupEndpoint của Boot 3.5](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/startup/StartupEndpoint.java).

## 6. Cùng JSON không có nghĩa cùng tác động

Response minh họa, đã rút gọn:

```json
{
  "springBootVersion": "3.5.x",
  "timeline": {
    "startTime": "2026-12-05T02:00:00Z",
    "events": [
      {
        "startTime": "2026-12-05T02:00:01Z",
        "endTime": "2026-12-05T02:00:01.120Z",
        "duration": "PT0.12S",
        "startupStep": {
          "id": 12,
          "parentId": 4,
          "name": "spring.beans.instantiate",
          "tags": [
            {
              "key": "beanName",
              "value": "pricingService"
            }
          ]
        }
      }
    ]
  }
}
```

Các trường thường dùng khi phân tích:

| Trường | Dùng để |
|---|---|
| springBootVersion | Nhận diện phiên bản response |
| timeline.startTime | Mốc bắt đầu timeline của lần ghi |
| events | Các sự kiện hiện có trong lần trả về |
| startTime/endTime | Đặt sự kiện vào trục thời gian |
| duration | Thời gian của bước |
| startupStep.id/parentId | Liên hệ bước và bước cha |
| name/tags | Hiểu công việc được đo |

Thứ tự trường JSON không phải hợp đồng để phân biệt snapshot và drain. Một tệp dữ liệu đã lưu nên đi cùng thông tin **HTTP method, thời điểm lấy, instance và bản phát hành** để người phân tích hiểu cách nó được thu.

ID bước không phải định danh toàn cục giữa các replica hoặc mọi lần restart. Không nối hai bộ dữ liệu chỉ bằng step ID.

Một duration lớn cũng chưa đủ chứng minh bước đó gây toàn bộ thời gian startup: bước cha có thể bao gồm bước con, các sự kiện có thể chồng nhau. Không cộng mọi duration để suy ra tổng thời gian khởi động.

## 7. Thực hành đọc snapshot bằng PowerShell

Ví dụ endpoint cục bộ đã được phép đọc:

```powershell
$startupUri = 'http://localhost:8080/actuator/startup'

$snapshot1 = Invoke-RestMethod -Method Get -Uri $startupUri
$snapshot2 = Invoke-RestMethod -Method Get -Uri $startupUri

[pscustomobject]@{
    FirstCount  = @($snapshot1.timeline.events).Count
    SecondCount = @($snapshot2.timeline.events).Count
}
```

Trong môi trường một instance, startup đã ổn định và không ai drain, số event thường giữ nguyên. Không viết một assertion count phải luôn bằng nhau cho mọi ứng dụng đang vận hành; điều kiện kiểm soát của thí nghiệm mới tạo kỳ vọng đó.

Nếu dùng xác thực, bổ sung cơ chế được môi trường cấp. Không đưa mật khẩu thật vào script được chia sẻ.

### Lưu nguyên response để phân tích

Dùng đường dẫn mới trong thư mục chẩn đoán đã chọn:

```powershell
$startupUri = 'http://localhost:8080/actuator/startup'
$artifactPath = 'C:\diagnostics\orders-local-1-startup-get.json'

$response = Invoke-WebRequest -Method Get -Uri $startupUri

if (Test-Path -LiteralPath $artifactPath) {
    throw 'Tệp đích đã tồn tại; chọn tên mới để giữ bản thu trước.'
}

[System.IO.File]::WriteAllText(
    $artifactPath,
    $response.Content,
    [System.Text.UTF8Encoding]::new($false)
)

$saved = [System.IO.File]::ReadAllText(
    $artifactPath,
    [System.Text.Encoding]::UTF8
)

$parsed = $saved | ConvertFrom-Json
@($parsed.timeline.events).Count
```

Thư mục ví dụ phải tồn tại và được phép ghi. Giữ body gốc tránh mất trường do chuyển đối tượng sang JSON với độ sâu không đủ. Ghi thêm metadata thu thập ở nơi quản lý artifact của nhóm theo quy trình hiện có.

Đọc GET trước là lựa chọn phù hợp cho tác vụ điều tra không được giao quyền tiêu thụ buffer.

## 8. Thực hành drain có chủ đích

Chỉ thực hiện phần này trong môi trường kiểm thử hoặc khi vai trò vận hành đã được giao quyền drain.

Một thí nghiệm tuần tự:

```powershell
$startupUri = 'http://localhost:8080/actuator/startup'

$before = Invoke-RestMethod -Method Get -Uri $startupUri
$drained = Invoke-RestMethod -Method Post -Uri $startupUri
$after = Invoke-RestMethod -Method Get -Uri $startupUri

[pscustomobject]@{
    BeforeCount  = @($before.timeline.events).Count
    DrainedCount = @($drained.timeline.events).Count
    AfterCount   = @($after.timeline.events).Count
}
```

Kỳ vọng đơn giản khi buffer ổn định và không có client khác:

- BeforeCount lớn hơn 0.
- DrainedCount bằng lượng dữ liệu đã có.
- AfterCount bằng 0.

Trong thực tế có cạnh tranh hoặc bước mới, ba số không nhất thiết tuân theo quan hệ trên. GET trước rồi POST sau không phải một giao dịch nguyên tử lấy đúng cùng tập sự kiện.

Đối tượng drained tồn tại trong bộ nhớ của PowerShell chưa phải artifact bền vững. Nếu đóng cửa sổ hoặc script lỗi trước khi lưu, bằng chứng vừa lấy có thể không còn ở ứng dụng.

### CSRF khi gọi POST

Một GET thành công nhưng POST bị 403 có thể liên quan tới CSRF hoặc quyền write. Không đổi toàn ứng dụng sang bỏ CSRF chỉ để làm thử endpoint.

Xác định lớp nào chặn: Actuator access, quyền HTTP, CSRF, proxy hoặc mạng. Nếu hệ thống dùng token CSRF, client phải theo quy trình được ứng dụng thiết kế. Nếu dùng một cơ chế bảo vệ khác cho API quản trị, cấu hình phải giới hạn đúng phạm vi.

## 9. Vì sao retry POST có thể làm mất bằng chứng?

Xét trình tự:

```mermaid
sequenceDiagram
    participant Client as Công cụ thu thập
    participant App as Startup endpoint
    participant Buffer as Buffer
    Client->>App: POST startup
    App->>Buffer: Drain các sự kiện
    Buffer-->>App: A, B, C
    App--xClient: Response bị mất do mạng
    Client->>App: Retry POST
    App->>Buffer: Drain lần nữa
    Buffer-->>App: Rỗng hoặc chỉ có sự kiện mới
    App-->>Client: Không có A, B, C
```

Từ phía client, timeout không chứng minh server chưa thực hiện request. Server có thể đã loại dữ liệu khỏi buffer trước khi client nhận được body.

Endpoint không cung cấp hợp đồng “đọc lại response của lần POST trước bằng request ID”. Retry không tái tạo các sự kiện đã lấy ra. Nếu có sự kiện mới, lần retry còn có thể tiêu thụ thêm dữ liệu.

Cách giảm rủi ro:

1. Lấy và lưu snapshot trước nếu cần bảo toàn bằng chứng đang có.
2. Xác minh bản lưu đọc được.
3. Chỉ để một người thu thập được chỉ định thực hiện drain.
4. Ghi nhận thời gian, target và kết quả request.
5. Khi request thất bại không rõ trạng thái, điều tra trước khi retry tự động.
6. Không mô tả quy trình GET rồi POST là bảo đảm exactly-once.

Snapshot trước cũng có giới hạn: sự kiện sinh giữa GET và POST có thể chưa nằm trong bản lưu. Muốn lưu trữ startup tin cậy cao cần thiết kế đường thu thập phù hợp, không xem buffer HTTP là hàng đợi bền vững có ack.

## 10. Nhiều người đọc cùng một buffer

Giả sử hai công cụ A và B cùng trỏ vào một instance:

| Thứ tự | Công cụ A | Công cụ B | Buffer |
|---|---|---|---|
| 1 |  |  | A, B, C |
| 2 | GET thấy A, B, C |  | A, B, C |
| 3 |  | POST lấy A, B, C | Rỗng |
| 4 | GET thấy rỗng |  | Rỗng |

Người dùng A có thể tưởng lần GET trước đã “đọc mất” dữ liệu, nhưng nguyên nhân là B drain.

Một thiết kế cộng tác đơn giản:

- Dashboard và người điều tra dùng GET.
- Người thu thập buffer dùng POST khi thực sự cần quản lý việc tiêu thụ.
- Quyền POST được cấp hẹp.
- Có nơi lưu artifact dùng chung, thay vì mỗi công cụ tự drain.
- Có log truy cập để biết method nào đã được gọi vào instance nào.

Không dựa vào việc hai POST chạy đồng thời sẽ nhận những tập sự kiện độc lập và đầy đủ theo một quy tắc hàng đợi tiêu thụ. Buffer này không được công bố như message broker nhiều consumer.

Snapshot và drain dùng cấu trúc concurrent để vận hành trong tiến trình, nhưng không vì thế có hợp đồng transaction phân tán hay replay. Chi tiết triển khai có thể đối chiếu trong [BufferingApplicationStartup của Boot 3.5](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.java).

## 11. Chọn đúng instance khi có nhiều replica

Dữ liệu startup là dữ liệu cục bộ của tiến trình. Một load balancer có thể đưa:

- GET trước tới replica 1.
- POST tới replica 2.
- GET sau tới replica 3.

Kết quả không thể dùng để chứng minh semantics snapshot/drain của cùng một buffer.

Khi điều tra:

1. Chọn một target quản trị cụ thể theo cơ chế nền tảng cho phép.
2. Ghi lại instance/pod và thời điểm khởi động.
3. Đối chiếu bản phát hành và cấu hình.
4. Thu từng instance riêng nếu cần so sánh.
5. Không gộp các step ID của nhiều instance vào một cây duy nhất.

Đổi target sau khi pod bị thay thế cũng có thể làm buffer xuất hiện trở lại với các event khác. Đó là startup của tiến trình mới, không phải dữ liệu cũ tự phục hồi sau drain.

## 12. Tại sao snapshot hoặc drain trả ít dữ liệu?

Một mảng events rỗng hoặc ít phần tử có nhiều cách giải thích:

| Tình huống | Ý nghĩa |
|---|---|
| Đã có POST drain trước đó | Các sự kiện cũ đã bị lấy ra |
| Đang gọi nhầm replica | Đang xem buffer khác |
| Tiến trình vừa restart | Vòng đời dữ liệu đã thay đổi |
| Filter loại nhiều step | Chỉ một phần bước được lưu |
| Buffer chạm sức chứa | Các bước mới có thể chưa được ghi |
| Chưa tới lúc step kết thúc | Sự kiện hoàn tất chưa có trong timeline |
| Dữ liệu đã ổn định sau drain | Không có bước mới để ghi thêm |
| Sai cấu hình ApplicationStartup | Có thể endpoint không khả dụng thay vì có timeline mong đợi |

Không kết luận “startup không có gì đáng chú ý” chỉ từ mảng rỗng.

Nếu parentId trỏ tới một event không nằm trong response, có thể do filter, giới hạn dữ liệu hoặc các đợt drain khác nhau. Đừng tự sửa parentId để tạo cây có vẻ đầy đủ.

Buffer không phải hồ sơ lịch sử của mọi lần startup. Khi tiến trình mất, dữ liệu chỉ nằm trong bộ nhớ cũng mất nếu chưa được lưu ra ngoài.

## 13. Snapshot và drain không thay đổi readiness

Đọc hoặc drain timeline không làm ứng dụng sẵn sàng hay không sẵn sàng. Chúng phục vụ chẩn đoán, còn readiness/health là các tín hiệu khác.

Không dùng POST startup làm:

- Lệnh khởi động lại ứng dụng.
- Cách chạy lại bean initialization.
- Cách reset counter metrics.
- Cách xóa log để “bắt đầu đo lại”.
- Lệnh xác nhận ứng dụng đã sẵn sàng nhận lưu lượng.

Nếu cần tái hiện một lần startup chậm, thường phải tạo một lần chạy mới trong điều kiện được kiểm soát. Drain lịch sử hiện tại không tái tạo cùng điều kiện cache, kết nối hay tài nguyên.

Dữ liệu startup giúp đặt giả thuyết về giai đoạn khởi tạo. Kết luận sự cố cần kết hợp log, tài nguyên, trace/JFR hoặc dữ liệu triển khai tùy vấn đề.

## 14. Quy trình vận hành đề xuất

### Trường hợp chỉ điều tra

1. Xác định instance và bản phát hành.
2. Dùng GET.
3. Lưu body gốc và metadata thu thập.
4. Xác minh JSON và các trường cần thiết.
5. Phân tích trên bản lưu.
6. Giữ quyền endpoint ở mức đọc phù hợp.

Không cần drain để xem một snapshot hoặc để có bản sao local.

### Trường hợp một collector quản lý buffer

1. Xác định chủ sở hữu thao tác POST.
2. Quy định thời điểm lấy và đích lưu.
3. Hạn chế thu đồng thời từ nhiều collector.
4. Có chiến lược xử lý request kết quả không rõ ràng.
5. Kiểm tra dữ liệu còn mới sau drain theo đúng mục đích.
6. Theo dõi sức chứa, overhead và vòng đời tiến trình.
7. Không hứa phục hồi các bước chưa từng được ghi hoặc response bị mất.

Hai quy trình khác nhau ở quyền tiêu thụ dữ liệu, không chỉ ở một tham số của cùng script.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng POST như một lệnh “xem” | Mất dữ liệu ở buffer cho người khác | Mặc định dùng GET khi điều tra |
| Lặp POST tự động khi timeout | Không lấy lại được response trước | Điều tra trạng thái, không giả định replay |
| Gọi qua load balancer | So sánh các buffer khác nhau | Ghim đúng instance |
| Expose startup nhưng chưa cấu hình bộ thu | Không có endpoint/dữ liệu mong đợi | Đặt BufferingApplicationStartup trước run |
| Chỉ lưu count của events | Mất nội dung để phân tích | Lưu body gốc cùng metadata |
| ConvertTo-Json thiếu depth | JSON bị rút gọn cấu trúc sâu | Giữ response gốc hoặc cấu hình độ sâu phù hợp |
| Cộng mọi duration | Đếm lặp bước lồng nhau | Phân tích quan hệ cha-con và thời gian |
| Coi buffer là nhật ký bền vững | Mất bằng chứng khi restart | Lưu ra ngoài theo quy trình |
| Tắt bảo mật để POST hoạt động | Mở quyền quản trị quá rộng | Xử lý đúng access, role và CSRF |
| Tăng capacity không giới hạn | Tăng bộ nhớ và payload | Chọn theo dữ liệu, filter và nhu cầu |

## 16. Bài thực hành

Trên một instance kiểm thử duy nhất:

1. Cấu hình BufferingApplicationStartup với sức chứa phù hợp và expose startup.
2. Chờ ứng dụng ổn định.
3. Gọi GET hai lần, ghi count và lưu một response gốc.
4. Xác minh tệp lưu đọc được và nhận diện đúng instance.
5. Nếu được cấp quyền, gọi POST một lần.
6. Gọi GET để quan sát buffer sau drain.
7. Gọi POST lần nữa khi không có bước mới và so sánh response.
8. Khởi động lại ứng dụng trong phòng thử, xem timeline thuộc vòng đời mới.
9. Bật cấu hình read-only và kiểm tra GET còn khả dụng trong khi write operation bị giới hạn.
10. Mô tả bằng lời tình huống server drain thành công nhưng client mất response.

Kết quả cần giải thích được:

- Vì sao GET và POST cùng trả events nhưng khác tác động?
- Vì sao GET lần sau có thể khác GET lần trước?
- Vì sao POST thành công không đồng nghĩa dữ liệu đã được lưu bền vững?
- Vì sao retry không khôi phục được một response drain đã mất?
- Vì sao phải nhận diện instance trước khi so sánh?
- Vì sao drain không tái chạy startup hoặc thay đổi readiness?
- Dữ liệu nào có thể mất khi chạm capacity hoặc restart?

Đọc snapshot phù hợp cho việc quan sát và bảo toàn quyền xem của những người khác. Drain là thao tác quản lý dữ liệu đã thu, cần người sở hữu rõ ràng và quy trình lưu kết quả. Phân biệt hai mục đích này giúp khai thác startup endpoint mà vẫn giữ được bằng chứng cần cho chẩn đoán vận hành.
