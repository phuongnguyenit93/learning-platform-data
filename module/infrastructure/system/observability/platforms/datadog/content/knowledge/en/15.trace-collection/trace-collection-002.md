# Phân biệt instrumentation tự động và thủ công

Một trace có thể cho thấy API gọi cơ sở dữ liệu trong 200 ms nhưng chưa giải thích thời gian còn lại dùng để kiểm tra đơn hàng, tính ưu đãi hay chờ một bước nội bộ. Instrumentation tự động thường cung cấp những ranh giới kỹ thuật quen thuộc. Instrumentation thủ công bổ sung các thao tác có ý nghĩa với ứng dụng mà công cụ chưa thể tự suy ra.

Hai cách bổ sung cho nhau. Chọn đúng phạm vi giúp trace đủ rõ để điều tra lỗi và độ trễ, đồng thời tránh tạo quá nhiều spans, lặp cùng một thao tác hoặc ghi dữ liệu nhạy cảm.

Bài học dùng Datadog APM và ứng dụng backend để minh họa. Cách khởi tạo, tên API cùng phạm vi hỗ trợ phụ thuộc ngôn ngữ, tracer, framework và phiên bản. Những đoạn mã có nhãn mã giả thể hiện vòng đời thao tác, không phải API có thể chép nguyên để chạy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích instrumentation tạo dữ liệu gì và khác Agent thu nhận traces ra sao.
- Phân biệt tự động tích hợp tracer với tự động quan sát thao tác.
- Chọn thao tác nên giữ tự động và thao tác cần bổ sung thủ công.
- Thiết kế ranh giới, tên, thuộc tính và vòng đời span.
- Giữ đúng context ở luồng đồng bộ và bất đồng bộ.
- Tránh duplicate spans khi dùng nhiều cơ chế instrumentation.
- Kiểm tra trace thực tế cùng overhead, dữ liệu và các chính sách thu thập.

Bạn nên biết một trace gồm nhiều span có quan hệ, còn một request có thể đi qua nhiều dịch vụ. Không cần sửa ứng dụng production để làm bài tập.

## 2. Instrumentation là gì?

Instrumentation là việc gắn cơ chế quan sát vào hoạt động ứng dụng để tạo dữ liệu telemetry. Trong phạm vi tracing, nó ghi nhận các thao tác bằng span, gồm những thông tin như:

- Thời điểm bắt đầu và kết thúc.
- Danh tính service cùng ngữ cảnh môi trường, phiên bản.
- Loại thao tác và resource theo mô hình instrumentation.
- Quan hệ với span khác.
- Thuộc tính, trạng thái lỗi hoặc thông tin liên quan theo cách được hỗ trợ.

Có thể nhìn đường dữ liệu:

```mermaid
flowchart LR
    A[Công việc ứng dụng] --> B[Instrumentation tạo và kết thúc spans]
    B --> C[Tracer / SDK xử lý và xuất dữ liệu]
    C --> D[Agent hoặc bộ thu nhận theo triển khai]
    D --> E[Datadog APM]
```

Agent có đầu vào APM đang chạy không tự biết mọi hàm nội bộ ứng dụng đã làm gì. Nếu thao tác chưa được instrument ở nguồn hoặc qua cơ chế quan sát phù hợp, Agent không thể tự khôi phục toàn bộ cấu trúc từ một request đã hoàn tất.

### Trace không mặc nhiên ghi mọi thứ

Chỉ phần được instrument, được xuất và được giữ theo chính sách mới có thể được tìm. Sampling, xử lý dữ liệu và thời gian lưu còn ảnh hưởng tập trace nhìn thấy.

Không thấy một span chưa đủ để kết luận thao tác chưa xảy ra. Cần xác định nó có nằm trong phạm vi instrumentation và đường dữ liệu đã được kiểm tra không.

## 3. Instrumentation tự động hoạt động ở ranh giới được hỗ trợ

Instrumentation tự động dùng cơ chế tracer hoặc integration để quan sát những thư viện, framework và thao tác đã được hỗ trợ. Tùy ngôn ngữ, nó có thể tham gia lúc khởi động runtime, nạp mã hoặc qua một cách tích hợp cụ thể.

Các ranh giới thường cần kiểm tra hỗ trợ gồm:

| Ranh giới kỹ thuật | Loại thông tin có thể có theo integration |
| --- | --- |
| HTTP server | Thao tác nhận và xử lý request |
| HTTP client | Lời gọi dịch vụ phụ thuộc |
| Database client | Thao tác truy vấn theo khả năng instrumentation |
| Messaging client | Gửi hoặc nhận công việc theo mô hình hỗ trợ |
| Cache client | Thao tác với cache |

Bảng không cam kết mọi thư viện trong các nhóm này đều được hỗ trợ. Cần đối chiếu tên thư viện, phiên bản và cách sử dụng thực tế.

### Giá trị của tự động

- Tạo một baseline quan sát với ít sửa mã nghiệp vụ hơn.
- Dùng quy tắc tương đối nhất quán cho các thư viện được hỗ trợ.
- Có thể xử lý context propagation ở những ranh giới tương thích.
- Giúp bắt đầu từ HTTP, phụ thuộc và những thao tác phổ biến.

### Giới hạn

Công cụ chưa chắc biết một đoạn mã là “tính ưu đãi cho đơn hàng” hay “kiểm tra hạn mức”. Một thư viện không được hỗ trợ, một cách gọi đặc biệt hoặc một ranh giới bất đồng bộ có thể chưa có span hay chưa truyền context đúng.

Tự động có nghĩa dựa trên những quy tắc instrumentation sẵn có, không có nghĩa bao phủ mọi dòng mã.

## 4. Tự động triển khai không đồng nghĩa tự động instrument mọi công việc

Có thể có cơ chế tự đưa tracer hoặc cấu hình vào workload. Đó là cách phân phối instrumentation, khác câu hỏi thư viện và thao tác nào được quan sát.

Ví dụ các lớp cần tách:

```text
Triển khai tracer:
Làm sao tracer được nạp vào tiến trình?

Instrumentation hỗ trợ:
Những framework, thư viện và thao tác nào được tạo span?

Dữ liệu cuối:
Những span nào được xuất, tiếp nhận và giữ lại?
```

Một tiến trình có tracer được nạp chưa chứng minh mọi dependency đã có span. Một pod có metadata chuẩn cũng chưa chứng minh tracer đã vào đúng container ứng dụng.

### Ví dụ JVM

Trong một mô hình Java được hỗ trợ, tracer có thể được nạp bằng tùy chọn JVM:

```text
-javaagent:/path/to/dd-java-agent.jar
```

Đường dẫn là minh họa. JVM phải nhận tùy chọn đúng lúc và JAR phải tương thích với môi trường. Những integration tự động sau đó vẫn cần được kiểm tra với framework và thư viện thực tế.

Một cơ chế attach hoặc cấu hình lúc chạy, nếu có, có điều kiện riêng. Không giả định mọi phiên bản runtime cho cùng hành vi như khởi tạo từ đầu.

## 5. Instrumentation thủ công bổ sung ngữ nghĩa ứng dụng

Instrumentation thủ công dùng API, annotation hoặc cơ chế cấu hình được hỗ trợ để đánh dấu một thao tác cụ thể. Nó có thể gồm:

- Tạo span cho một bước nghiệp vụ có ranh giới rõ.
- Bổ sung thuộc tính cần điều tra lên span hiện có.
- Ghi nhận exception hoặc trạng thái lỗi phù hợp.
- Truyền hoặc nối context qua ranh giới chưa được hỗ trợ tự động.
- Điều chỉnh tên theo cơ chế và hợp đồng được tracer hỗ trợ.

Không phải mọi bổ sung thủ công đều cần một span mới. Nếu chỉ cần một thuộc tính kết quả trên thao tác HTTP đã có, bổ sung vào span phù hợp có thể rõ hơn tạo một span cực ngắn chỉ chứa thuộc tính đó.

### Khi đáng bổ sung span

Một thao tác thường có giá trị nếu:

- Chiếm thời gian đáng kể cần tách khỏi handler tổng.
- Có lỗi hoặc trạng thái riêng cần kiểm tra.
- Là một giai đoạn nghiệp vụ ổn định.
- Giúp phân biệt những giả thuyết đang cạnh tranh.
- Có ranh giới bắt đầu và kết thúc xác định được.

Ví dụ `validate-order`, `calculate-discount`, `reserve-stock` có thể hữu ích. Không nhất thiết instrument từng phép cộng, getter hoặc vòng lặp chỉ vì có thể.

## 6. Hai cách nhìn trên cùng một request checkout

Baseline tự động minh họa:

```text
checkout-api: HTTP request
├─ database client: đọc giỏ hàng
├─ HTTP client: gọi thanh toán
└─ database client: lưu đơn hàng
```

Sau khi bổ sung những bước thủ công có mục đích:

```text
checkout-api: HTTP request
├─ validate-order
│  └─ database client: đọc giỏ hàng
├─ calculate-discount
├─ charge-payment
│  └─ HTTP client: gọi thanh toán
└─ persist-order
   └─ database client: lưu đơn hàng
```

Đây là mô hình ngữ nghĩa, không phải tên operation mặc định của một tracer cụ thể.

Các span tự động của database hoặc HTTP client vẫn có giá trị. Span thủ công biểu diễn giai đoạn rộng hơn khi thực sự cần góc nhìn đó.

### Span lồng nhau không phải thời gian độc lập để cộng

Nếu `charge-payment` bao gồm lời gọi HTTP, cộng thời lượng cả span cha và con sẽ tính phần thời gian đó nhiều lần.

Một span cha dài hơn span con có thể chứa xử lý, chờ hoặc các khoảng chưa được instrument. Chênh lệch không tự chứng minh một nguyên nhân cụ thể; cần hiểu ranh giới cùng dữ liệu bổ sung.

## 7. So sánh trách nhiệm và đánh đổi

| Khía cạnh | Tự động | Thủ công |
| --- | --- | --- |
| Nguồn quy tắc | Tracer và integrations được hỗ trợ | Thiết kế của ứng dụng trên API/cơ chế hỗ trợ |
| Mức sửa mã | Có thể ít ở baseline, tùy cách tích hợp | Thường cần sửa mã hoặc cấu hình thao tác |
| Ngữ nghĩa | Ranh giới kỹ thuật phổ biến | Bước nghiệp vụ hoặc phần còn thiếu |
| Context | Có thể tự xử lý ở ranh giới hỗ trợ | Người triển khai phải giữ đúng ở phần bổ sung |
| Vòng đời span | Do integration quản lý theo hành vi được hỗ trợ | Phải bảo đảm bắt đầu, kết thúc và scope đúng |
| Bảo trì | Kiểm tra tương thích và thay đổi tracer | Kiểm tra khi mã cùng workflow đổi |
| Rủi ro dữ liệu | Thuộc tính tự động cần được đánh giá | Có thể vô tình thêm ID hoặc payload không phù hợp |
| Overhead | Phụ thuộc workload và cấu hình | Có thể tăng nhanh nếu chọn phạm vi quá chi tiết |

Không có một tỷ lệ overhead chung cho mọi ứng dụng hoặc một cách luôn tốt hơn. Chọn baseline tự động rồi bổ sung có mục đích là một quy trình thường dễ kiểm chứng, nhưng ứng dụng cụ thể vẫn cần đánh giá riêng.

## 8. Thiết kế vòng đời span đồng bộ

Một span thủ công thường cần được tạo trong ngữ cảnh request đang xử lý, hoạt động trong scope phù hợp và kết thúc dù thành công hay lỗi.

Mã giả sau mô tả ý định, không phải API Datadog hoặc OpenTelemetry có thể chạy nguyên dạng:

```text
function calculateDiscount(order):
    span = tracer.startSpan(
        name = "order.step",
        resource = "calculate-discount",
        parent = currentContext()
    )
    scope = tracer.activate(span)

    try:
        result = calculateUsingBusinessRules(order)
        span.setAttribute("discount.rule_group", result.ruleGroup)
        return result
    catch error:
        span.recordException(error)
        span.setErrorAccordingToContract(error)
        throw error
    finally:
        scope.close()
        span.end()
```

### Những trách nhiệm được minh họa

- Span có quan hệ với context hiện tại, không tự tạo một trace tách rời khi mục tiêu là bước con.
- Chỉ giữ thuộc tính nhóm quy tắc hữu hạn, không đưa toàn bộ đơn hàng vào span.
- Exception tiếp tục được xử lý theo hành vi ứng dụng, không bị instrumentation nuốt mất.
- Scope được đóng để không rò ngữ cảnh sang công việc khác.
- Span được kết thúc theo cơ chế API ngay cả khi có lỗi.

Thứ tự thao tác và cấu trúc đóng tài nguyên phải theo API tracer thực tế. Dùng cơ chế scope hoặc tài nguyên của thư viện thay vì tự đặt một biến toàn cục để nhớ span hiện hành.

## 9. Annotation và tracing phương thức cũng là lựa chọn có phạm vi

Một tracer có thể hỗ trợ annotation hoặc cấu hình tracing một phương thức. Cách này giúp đánh dấu ranh giới mà không phải viết đầy đủ mọi thao tác quản lý span.

Tuy nhiên, cần xác nhận:

- Phương thức nào thực sự được instrument?
- Tracer đã được nạp và annotation có được xử lý không?
- Có tạo span mỗi lần gọi, kể cả trong vòng lặp lớn không?
- Span có ngữ nghĩa HTTP, messaging hay chỉ là method span?
- Phương thức trả kết quả bất đồng bộ thì span kết thúc lúc nào?

Annotation không phải một chế độ tự hiểu mọi nghiệp vụ. Nó vẫn là lựa chọn instrumentation do người viết xác định và cần kiểm chứng vòng đời thực tế.

### Cấu hình không sửa mã vẫn cần bảo trì

Tracing phương thức theo tên class hoặc method có thể mất hiệu lực khi refactor. Overload, proxy hoặc cách gọi cũng có thể ảnh hưởng tùy cơ chế.

Ghi hợp đồng cùng phép thử đại diện. Đừng coi một danh sách tên phương thức là mãi đúng chỉ vì không nằm trong source code ứng dụng.

## 10. Bất đồng bộ: kết thúc hàm chưa chắc công việc đã xong

Một handler có thể gửi công việc tới executor rồi trả về một future. Nếu span kết thúc ngay khi hàm trả future, nó chỉ đo thời gian lên lịch, không phải thời gian xử lý hoàn tất.

Mã giả cho ý định quan sát công việc nền:

```text
parentContext = captureContextAtSubmission()

submitAsync(function():
    span = tracer.startSpan("order.background-step", parentContext)
    scope = tracer.activate(span)
    try:
        executeWork()
    catch error:
        recordErrorAccordingToContract(span, error)
        throw error
    finally:
        scope.close()
        span.end()
)
```

Đoạn này chưa mô tả đầy đủ hủy, timeout, submit thất bại hoặc mô hình future của một ngôn ngữ. Những đường đó phải được thiết kế theo API thực tế.

### Context không phải span dùng chung tùy ý

Capture và kích hoạt context cần dùng cơ chế hỗ trợ. Không tự lưu một active scope rồi chia sẻ cùng lúc cho nhiều thread nếu API không quy định như vậy.

Nếu instrumentation tự động đã xử lý executor hoặc framework bất đồng bộ, bổ sung context thủ công không đúng có thể tạo quan hệ thừa hoặc sai. Kiểm tra baseline trước khi sửa.

### Xác định quan hệ công việc

Một công việc tách rời, nhiều đầu vào hoặc xử lý lâu qua queue có thể cần mô hình quan hệ khác một span con đơn giản. Cơ chế liên kết và propagation phải theo tracer, protocol cùng mục tiêu quan sát.

Không ép mọi job nhiều giờ thành một HTTP request kéo dài nếu ngữ nghĩa workflow không phù hợp.

## 11. Propagation giữa dịch vụ là một điều kiện riêng

Có span trong hai dịch vụ chưa đủ để chúng thuộc cùng một trace. Context cần được truyền qua ranh giới và được bên nhận diễn giải theo những format tương thích được cấu hình.

Instrumentation tự động của HTTP hoặc messaging client/server có thể làm điều này trong những integration được hỗ trợ. Một client tùy chỉnh có thể cần bổ sung thủ công.

Cần kiểm tra:

- Bên gửi có inject context ở đúng chỗ không?
- Bên nhận có extract và dùng đúng context không?
- Có proxy hoặc middleware làm mất hay đổi metadata không?
- Những format propagation có tương thích không?
- Có khởi tạo một root span mới ngoài ý định không?

### Tránh sửa ID trực tiếp

Không tự tạo hoặc đổi trace ID để ép hai tập dữ liệu trông như liên quan. Sử dụng API context được hỗ trợ và kiểm tra quan hệ trên một request lab có thể nhận diện.

Thông tin propagation từ bên ngoài cũng cần được xử lý theo mô hình tin cậy của hệ thống. Không nhét secret hoặc toàn bộ trạng thái người dùng vào metadata truyền ngữ cảnh.

## 12. Tránh span trùng khi kết hợp nhiều cơ chế

Một HTTP handler có thể đã được tracer instrument tự động. Nếu thêm một span thủ công cũng mang ý nghĩa toàn bộ HTTP request, trace có thể xuất hiện hai lớp gần giống nhau.

Các trường hợp cần xem xét:

- Tự động HTTP client và wrapper thủ công cùng biểu diễn một lần gọi.
- Annotation cùng API tạo span trên cùng method.
- Cấu hình tracing method trùng annotation đã có.
- Nhiều agent hoặc SDK cùng hook một thư viện.
- Hai bridge hoặc exporter cùng gửi một loại spans theo cấu hình chồng.

Không mặc định thêm một SDK khác sẽ chỉ bổ sung phần thiếu mà không trùng. Khả năng tương tác Datadog, OpenTelemetry hoặc bridge cần được thiết kế theo mô hình được hỗ trợ.

### Span cha nghiệp vụ không nhất thiết là span trùng

`charge-payment` có thể bao gồm chuẩn bị request, nhiều lần thử và xử lý kết quả. Span HTTP client bên trong đo một lần gọi cụ thể. Nếu hai ranh giới khác nhau và có mục đích, cả hai có thể có ích.

Điểm phân biệt là hợp đồng thời gian cùng câu hỏi điều tra, không chỉ việc duration gần giống.

### Cách kiểm tra

Xem trace baseline, ghi các span đang có, rồi thêm một phần thủ công ở lab. So số lượng, quan hệ cha con, tên, duration và dữ liệu lỗi. Chỉ tắt instrumentation tự động theo phạm vi được hỗ trợ khi có lý do cùng bằng chứng rõ.

## 13. Tên và thuộc tính cần ổn định

Một thao tác thủ công nên có tên mô tả loại công việc, còn các thuộc tính mô tả ngữ cảnh cần dùng.

```text
Tên hoặc resource có ý nghĩa:
calculate-discount
reserve-stock
process-order-batch

Tên dễ chia vụn dữ liệu:
calculate-discount-for-user-123
reserve-order-987654
```

Service nên ổn định qua instance cùng phiên bản. `env`, `service`, `version` cần nhất quán với quy ước triển khai để đối chiếu metrics và logs.

### Thuộc tính có giá trị điều tra

Ví dụ những tập hữu hạn có thể cần theo nhu cầu:

```text
order.channel: web / mobile / partner
result.category: success / rejected / dependency_error
discount.rule_group: standard / promotion
```

Không tự thêm mọi thuộc tính trên vào mọi span. Với ID chi tiết, cần mục đích, quyền cùng chính sách dữ liệu; cũng không mặc định biến chúng thành tag của custom metrics hay metric sinh từ traces.

Tránh token, password, nội dung thanh toán hoặc payload cá nhân không cần thiết. Thông điệp exception và URL cũng có thể chứa dữ liệu nhạy cảm.

## 14. Lỗi kỹ thuật, phản hồi và kết quả nghiệp vụ

Một thao tác có thể trả kết quả “không đủ hàng” mà không ném exception. Đó có thể là kết quả nghiệp vụ dự kiến. Một exception lại có thể được xử lý bằng fallback và người dùng cuối vẫn nhận kết quả phù hợp.

Cần định nghĩa:

- Span nào chịu trách nhiệm ghi lỗi kỹ thuật?
- Một lần gọi phụ thuộc lỗi nhưng retry thành công được phản ánh thế nào?
- Kết quả nghiệp vụ nào là thuộc tính phân loại, không tự là lỗi hệ thống?
- Mã HTTP, error status của span và log severity có quan hệ gì trong integration?

Không đánh dấu mọi nhánh không thành công nghiệp vụ là exception chỉ để APM có màu đỏ. Cũng không xóa lỗi phụ thuộc chỉ vì một bước cha đã fallback thành công.

### Instrumentation không được đổi hành vi ứng dụng ngoài mục đích

Mã ghi nhận lỗi không nên nuốt exception, trả kết quả khác hoặc giữ tài nguyên lâu hơn một cách ngoài thiết kế.

Nếu thu thập thất bại, hành vi của API instrumentation cùng client cần được hiểu để tránh telemetry làm hỏng đường nghiệp vụ. Không giả định mọi client có cùng chính sách xử lý lỗi hoặc queue.

## 15. Kiểm tra độ đầy đủ trong phạm vi được chọn

Một tập kiểm thử có thể gồm:

| Tình huống | Bằng chứng cần xác nhận |
| --- | --- |
| Request bình thường | Baseline tự động và bước thủ công có quan hệ đúng |
| Exception trong bước thủ công | Span kết thúc, có thông tin lỗi theo hợp đồng |
| Kết quả nghiệp vụ từ chối | Phân loại đúng, không gắn lỗi ngoài ý định |
| Request chậm | Thao tác được chọn có duration đúng phạm vi |
| Async hoàn tất muộn | Span kết thúc ở mốc mong muốn, context không rò |
| Async bị hủy hoặc submit lỗi | Vòng đời được xử lý, không để span treo |
| Nhiều request đồng thời | Không lẫn context hoặc thuộc tính giữa request |
| Qua một phụ thuộc | Propagation đúng theo mô hình hỗ trợ |
| Sau khi nâng tracer | Không mất coverage hoặc sinh spans trùng ngoài ý định |

Không cần instrument mọi nhánh để hoàn thành một bài thử. Chọn những ranh giới đã được quyết định và ghi phần chưa có bằng chứng.

### Dữ liệu được nhìn thấy là một tập có chính sách

Khi không thấy span, kiểm tra cả sampling và đường export. Một bộ thử yêu cầu nhìn thấy từng trace cần một cách thu thập lab phù hợp, có giới hạn theo quyền và ngân sách.

Không bật thu mọi trace production chỉ để kiểm tra một method nhỏ. Dùng nguồn cùng tải thử riêng, rồi trả cấu hình tạm về trạng thái đã thiết kế khi kết thúc.

## 16. Kiểm chứng từ tiến trình tới Datadog

Một trình tự hữu ích:

1. Xác nhận tracer đúng phiên bản đã được nạp vào đúng tiến trình.
2. Xác nhận service, env, version và địa chỉ bộ thu nhận có hiệu lực.
3. Tạo một request lab có mốc thời gian rõ.
4. Xem lỗi instrumentation hoặc export liên quan, không in secret.
5. Xác nhận Agent hoặc bộ thu nhận nhận và chuyển tiếp theo pipeline.
6. Tìm trace trong đúng organization, site cùng khoảng thời gian.
7. Đọc cấu trúc span, thuộc tính, lỗi và duration.
8. Đối chiếu với mã cùng kịch bản thực thi đã biết.

Một HTTP 200 chỉ xác nhận phản hồi request, không xác nhận trace đã đi hết đường. Một Agent nhận traces từ dịch vụ khác cũng chưa chứng minh dịch vụ đang thử đã được instrument.

Khi dùng logs để đối chiếu, cùng service/env giúp khoanh vùng. Correlation một request còn cần context hoặc ID tương thích cùng dữ liệu còn được giữ.

## 17. Overhead và chi phí phải đo cùng độ bao phủ

Cả tự động lẫn thủ công đều sử dụng tài nguyên để tạo, xử lý và xuất spans. Phạm vi quá chi tiết có thể tăng:

- Số span mỗi request.
- CPU cùng bộ nhớ trong tracer.
- Dữ liệu chờ xuất và áp lực Agent.
- Khối lượng dữ liệu gửi.
- Mức sử dụng theo sản phẩm và chính sách giữ.

Không có một con số overhead đúng cho mọi runtime, workload hoặc cấu hình. Đo latency, throughput, lỗi, CPU và bộ nhớ trên điều kiện đại diện.

So sánh trước/sau với cùng tải và cùng ranh giới công việc. Nếu bản sau ít dữ liệu hơn vì instrumentation không chạy, mức tài nguyên thấp không chứng minh đã tối ưu tốt.

### Giảm chi tiết có chủ đích

Ưu tiên các bước giúp phân biệt giả thuyết. Đừng tạo span từng phần tử trong một vòng lặp lớn nếu một span batch cùng thuộc tính số lượng hữu hạn đã trả lời câu hỏi cần thiết.

Tối ưu nguồn spans và tag khác quyết định sampling. Sampling làm thay đổi những trace hoặc dữ liệu được giữ theo cơ chế áp dụng, không tự sửa mọi chi phí tạo span tại nguồn.

## 18. Bảo trì instrumentation như một phần hợp đồng ứng dụng

Khi đổi framework, thư viện, tracer hoặc workflow, kiểm tra:

- Integration tự động còn hỗ trợ không?
- Tên span hoặc resource có thay đổi không?
- Bước thủ công còn bao quanh đúng công việc không?
- Một thao tác mới có đi vòng qua ranh giới cũ không?
- Async hoặc propagation có thay đổi không?
- Dashboard cùng monitor dựa trên những tên hoặc thuộc tính nào?

Một method được đổi tên có thể làm cấu hình tracing theo method mất hiệu lực. Một refactor chuyển việc sang async có thể làm span cũ chỉ đo enqueue.

Ghi mốc thay đổi và kiểm chứng dữ liệu mới. Lịch sử không tự có thêm span cho phần trước đây chưa được instrument.

## 19. Mẫu quyết định bổ sung instrumentation

```text
Dịch vụ / runtime / framework:
Tracer và phiên bản:
Service / env / version:
Đường gửi tracing:

Baseline tự động đã có:
Câu hỏi điều tra còn thiếu:
Thao tác cần bổ sung:
Ranh giới bắt đầu và kết thúc:
Tên operation / resource theo cơ chế hỗ trợ:
Quan hệ context dự kiến:

Đồng bộ / async / propagation:
Thành công, lỗi, hủy và timeout:
Thuộc tính cần giữ và tập giá trị:
Dữ liệu không được ghi:
Nguy cơ trùng với instrumentation hiện có:

Kịch bản thử:
Bằng chứng trace đầu cuối:
Tác động tài nguyên và mức sử dụng:
Downstream phụ thuộc:
Người phụ trách và điều kiện kiểm tra lại:
```

Mẫu không phải cấu hình tracer. Không điền credential hoặc dữ liệu người dùng vào hồ sơ thử.

## 20. Bài tập thực hành tư duy

Một API đã có span HTTP server và HTTP client tự động. Nhóm thêm annotation vào toàn handler, tạo thêm một span thủ công cho cùng lời gọi HTTP, đặt request ID vào resource name và kết thúc span xử lý nền ngay khi trả future.

Hãy đề xuất:

1. Những span nào có nguy cơ trùng về ranh giới?
2. Phần nghiệp vụ nào có thể đáng thêm riêng, nếu câu hỏi điều tra yêu cầu?
3. Vì sao request ID không nên làm resource name cho mọi lần xử lý?
4. Span xử lý nền đang đo điều gì, và cần xác định lại mốc nào?
5. Cần kiểm tra context trên các luồng ra sao?
6. Khi dependency lỗi rồi retry thành công, cần phân biệt kết quả nào?
7. Phép thử nào xác nhận không rò context giữa hai request đồng thời?
8. Cần đo những yếu tố nào trước khi đưa cấu hình mới vào phạm vi rộng?

Bài làm đạt yêu cầu khi giữ các span có ranh giới khác nhau có chủ đích, bỏ phần lặp ngoài thiết kế và kiểm chứng async cùng dữ liệu đầu cuối.

## 21. Tự kiểm tra

1. Instrumentation tạo spans khác Agent nhận traces ở trách nhiệm nào?
2. Tự động triển khai tracer khác tự động instrument thư viện ra sao?
3. Những câu hỏi nào giúp chọn một bước nghiệp vụ để instrument thủ công?
4. Khi nào nên thêm thuộc tính lên span hiện có thay vì tạo span mới?
5. Scope, context và kết thúc span cần được quản lý để tránh lỗi gì?
6. Async khiến ranh giới hàm và công việc khác nhau thế nào?
7. Vì sao có spans ở hai dịch vụ chưa chứng minh propagation đúng?
8. Span lồng nhau khác span trùng ngoài ý định ra sao?
9. Những bằng chứng nào xác nhận coverage, ngữ nghĩa cùng overhead sau thay đổi?

Hãy trả lời bằng một request, baseline tự động và một thao tác còn thiếu. Instrumentation tốt làm rõ hành vi cần điều tra, giữ đúng quan hệ công việc và tạo lượng dữ liệu tương xứng với câu hỏi vận hành.
